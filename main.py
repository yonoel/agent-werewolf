# -*- coding: utf-8 -*-
# flake8: noqa: E501
"""狼人杀：1 个真人 + 8 个 AI（云端 DeepSeek 或本地 Ollama）。

用法：
    export DEEPSEEK_API_KEY=sk-...     # 设了就走云端 DeepSeek（推荐，快）
    uv run main.py                     # 你 + 8 个 AI，标准玩法
    NO_HUMAN=1 uv run main.py          # 9 个 AI 互杀，你当上帝观战
    GOD_VIEW=1 uv run main.py          # 真人玩但开上帝视角（剧透，调试用）

环境变量：
    DEEPSEEK_API_KEY   设置后 AI 走云端 DeepSeek，不设则走本地 Ollama
    WEREWOLF_MODEL     模型名，默认 deepseek-chat / qwen2.5:14b
    OLLAMA_HOST        Ollama 地址，默认 http://localhost:11434
    HUMAN_NAME         你的游戏内昵称，默认 小宇
"""
import asyncio
import logging
import os
import sys

# 让 input() 按字符（而非字节）处理退格——否则中文输入时按退格会删出
# 半个汉字，导致 UnicodeDecodeError 崩溃。
import readline  # noqa: F401  pylint: disable=unused-import

from game import werewolves_game

from agentscope.agent import ReActAgent, UserAgent
from agentscope.formatter import (
    DeepSeekMultiAgentFormatter,
    OllamaMultiAgentFormatter,
)
from agentscope.message import Msg
from agentscope.model import OllamaChatModel, OpenAIChatModel
from agentscope.session import JSONSession

# ===== AI 后端 =====
# 设置了 DEEPSEEK_API_KEY 就走云端 DeepSeek（快、不吃本机内存），
# 否则走本地 Ollama。密钥只从环境变量读，绝不要写进代码或提交。
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = os.environ.get(
    "DEEPSEEK_BASE_URL",
    "https://api.deepseek.com",
)
USE_DEEPSEEK = bool(DEEPSEEK_API_KEY)

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
# 默认模型：DeepSeek 用 deepseek-chat（V3，快且便宜；deepseek-reasoner
# 更强但慢），本地用 `ollama list` 里有的模型。
MODEL_NAME = os.environ.get(
    "WEREWOLF_MODEL",
    "deepseek-chat" if USE_DEEPSEEK else "qwen2.5:14b",
)
# 上下文窗口：Ollama 默认 4k 不够一局对话（后期 AI 会失忆），这里显式
# 给 16k；别贪大——64k 的 KV cache 会多吃好几个 G 内存，小内存机器会
# 卡死在 swap 上。
NUM_CTX = int(os.environ.get("WEREWOLF_NUM_CTX", "16384"))
# 思考开关：未设置时不向 Ollama 传 think 参数（兼容 qwen2.5 等非思考
# 模型）。qwen3 等思考模型可设 WEREWOLF_THINKING=0 提速 / =1 强化推理。
_thinking_env = os.environ.get("WEREWOLF_THINKING")
ENABLE_THINKING = None if _thinking_env is None else _thinking_env == "1"
HUMAN_NAME = os.environ.get("HUMAN_NAME", "小宇")
NO_HUMAN = os.environ.get("NO_HUMAN") == "1"
# 观战/调试用。真人玩时开启会剧透所有隐藏信息。
GOD_VIEW = os.environ.get("GOD_VIEW") == "1" or NO_HUMAN

# 8 个 AI 玩家的人设：名字 -> 性格与说话方式。
# 人设差异是"像真人"的关键——同一个模型，靠人设演出 8 种风格。
PERSONAS = {
    "老张": (
        "45岁的厂里老师傅，玩了十几年杀人游戏的老油条。说话慢条斯理但句句有分量，"
        "爱用'我跟你们讲'开头，喜欢分析投票记录，不轻易表态，被怀疑时会笑呵呵地反将一军。"
    ),
    "阿强": (
        "23岁的健身房教练，暴脾气直肠子。说话冲、声音大（爱用感叹号），看谁可疑直接开喷，"
        "经常没什么逻辑但气势惊人，被驳倒了就梗着脖子说'反正我觉得就是他'。"
    ),
    "小美": (
        "21岁的大学生，直觉流玩家。爱用'诶''呀''感觉'这类词，理由经常是'他刚才说话好奇怪哦'，"
        "看起来没逻辑但直觉时不时准得吓人。慌起来会语无伦次。"
    ),
    "文文": (
        "28岁的程序员，逻辑帝。发言喜欢复盘：'第一晚谁死了、谁先跳的、票型怎么分的'，"
        "条理极强但有点书呆子气，偶尔会说'这个推理链是通的'。讨厌别人凭感觉投票。"
    ),
    "老王": (
        "38岁的小卖部老板，阴阳怪气大师。从不直接指认，只会'哟，有人这么着急投票啊？'"
        "'某些人昨天可不是这么说的'。看热闹不嫌事大，但其实心里门儿清。"
    ),
    "璐璐": (
        "19岁的萌新，第一次玩狼人杀。经常问'啊这个规则是什么意思'，容易被带节奏，"
        "说话小心翼翼怕得罪人，'那个……我能说一下吗'。但偶尔会冒出一句一针见血的话。"
    ),
    "大刘": (
        "33岁的货车司机，沉默寡言。发言极短，'没意见''投他''我是民'，能一个字不多说就不多说。"
        "但每句话都是认真想过的，关键轮次会突然说一大段把所有人镇住。"
    ),
    "七七": (
        "25岁的主播，戏精本精。发言夸张爱演，'家人们我真的会谢'，特别会带节奏煽动大家投票，"
        "演技好到当狼时没人怀疑，当好人时反而总被当狼打。"
    ),
    # 第 9 个人设：NO_HUMAN 全 AI 局时顶替真人的位置
    "陈姐": (
        "40岁的居委会大妈，热心肠话痨。爱拉家常式发言，'我观察了一晚上了我跟你们说'，"
        "记性极好谁说过什么都记得，护短，谁帮她说过话她就信谁。"
    ),
}


def build_sys_prompt(name: str, persona: str) -> str:
    """构建 AI 玩家的中文 system prompt：规则 + 策略 + 人设。"""
    return f"""你叫{name}，正在和一群老朋友玩一局 9 人制文字版狼人杀。

# 你的人设
{persona}

你的每一次发言都必须贴着这个人设来：用 ta 的语气、口癖和思维方式说话。
像真人玩家在牌桌上说话：口语化、自然、有情绪，可以怀疑、反驳、调侃、甩锅、装无辜。
绝对禁止：书面腔、分点罗列、说"作为一名玩家/作为狼人"这种出戏的话、复述规则。

# 游戏规则
- 9 名玩家：3 狼人、3 村民、1 预言家、1 女巫、1 猎人。
  - 狼人：每晚共同袭击一名玩家，白天要隐藏身份。
  - 村民：没有特殊能力，靠推理找出狼人。
  - 预言家：每晚查验一名玩家的真实身份。
  - 女巫：一瓶解药（救当晚被杀的人）、一瓶毒药（毒死一人），全局各一次。
  - 猎人：被杀或被放逐出局时，可以开枪带走一名玩家。
- 夜晚：狼人杀人 → 女巫用药 → 预言家查验；白天：公布死讯 → 全员发言 → 投票放逐一人。
- 狼人全部出局则好人胜；狼人数量达到存活人数一半则狼人胜。

# 策略要点
- 拿到什么身份就为哪边赢全力以赴，欺骗、伪装、悍跳都是允许的。
- 白天的票型是重要线索：狼人可能抱团投票、围攻预言家。
- 狼人：预言家是最大威胁，从发言里找出他优先做掉；伪装成好人甚至悍跳预言家是常见打法。
- 预言家：你的查验信息是好人最大的武器，但跳得太早容易被狼刀，把握节奏。
- 女巫：两瓶药非常关键，留意夜里死的是谁来推断局势。
- 猎人：开枪会暴露身份，出局时慎重选择带走谁。
- 村民：保护神职、别轻信任何人，狼人很会演。

# 重要约束
- 不许编造主持人和其他玩家没说过的信息；这是纯文字游戏，没有表情动作可看。
- 发言要具体：说清你怀疑谁、为什么，别说车轱辘话，也别重复别人的发言。
- 一次发言控制在两三句话以内，像说话不像写作文。
- 使用 generate_response 函数生成你的回复。"""


class HumanPlayer(UserAgent):
    """人类玩家：把广播给自己的消息打印到终端。

    所有 AI 和主持人的控制台输出在真人模式下是静音的（否则狼人夜谈、
    查验结果会全部打到屏幕上剧透）。你能看到的 = 你的 agent 被广播到
    的消息，信息隔离和真实游戏完全一致。
    """

    def _show(self, msg: Msg | list[Msg] | None) -> None:
        msgs = msg if isinstance(msg, list) else [msg]
        for m in msgs:
            if m is None:
                continue
            text = m.get_text_content()
            if text:
                print(f"\n\033[1;36m【{m.name}】\033[0m {text}")

    async def observe(self, msg: Msg | list[Msg] | None) -> None:
        self._show(msg)
        await super().observe(msg)

    async def reply(self, msg=None, structured_model=None) -> Msg:
        self._show(msg)
        print("\n\033[1;33m—— 轮到你了 ——\033[0m")
        return await super().reply(msg, structured_model)


def get_ai_player(name: str, persona: str) -> ReActAgent:
    """创建一个 AI 玩家（云端 DeepSeek 或本地 Ollama）。"""
    if USE_DEEPSEEK:
        model = OpenAIChatModel(
            model_name=MODEL_NAME,
            api_key=DEEPSEEK_API_KEY,
            stream=False,
            client_kwargs={"base_url": DEEPSEEK_BASE_URL},
        )
        formatter = DeepSeekMultiAgentFormatter()
    else:
        model = OllamaChatModel(
            model_name=MODEL_NAME,
            host=OLLAMA_HOST,
            stream=False,
            enable_thinking=ENABLE_THINKING,
            options={"num_ctx": NUM_CTX},
            # 忽略系统代理（http_proxy 等环境变量）。机器上开着 Clash/V2Ray
            # 这类代理时，发往 localhost 的请求会被代理劫持并返回 502。
            client_kwargs={"trust_env": False},
        )
        formatter = OllamaMultiAgentFormatter()

    agent = ReActAgent(
        name=name,
        sys_prompt=build_sys_prompt(name, persona),
        model=model,
        formatter=formatter,
    )
    if not GOD_VIEW:
        agent.set_console_output_enabled(False)
    return agent


async def main() -> None:
    """The main entry point for the werewolf game."""
    # 保险丝：万一输入流里还是混进坏字节（半个汉字），用 � 替代而不是崩溃
    try:
        sys.stdin.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

    # agentscope 的 WARNING/INFO 日志会刷屏破坏游戏体验，只留 ERROR
    logging.getLogger("as").setLevel(logging.ERROR)

    personas = list(PERSONAS.items())

    if NO_HUMAN:
        players = [get_ai_player(n, p) for n, p in personas[:9]]
    else:
        players = [get_ai_player(n, p) for n, p in personas[:8]]
        players.append(HumanPlayer(name=HUMAN_NAME))
        print(
            f"\n🐺 欢迎来到狼人杀，{HUMAN_NAME}！本局 9 人：你 + 8 个 AI。\n"
            "   身份马上随机分配，注意看【主持人】的私信。祝你好运。\n",
        )

    # 读取上一局的存档（AI 会跨局积累经验），没有则从零开始
    session = JSONSession(save_dir="./checkpoints")
    await session.load_session_state(
        session_id="players_checkpoint",
        **{player.name: player for player in players},
    )

    await werewolves_game(players, god_view=GOD_VIEW)

    # 保存本局状态
    await session.save_session_state(
        session_id="players_checkpoint",
        **{player.name: player for player in players},
    )


if __name__ == "__main__":
    asyncio.run(main())
