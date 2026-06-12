# agent-werewolf 🐺

一个人也能开的狼人杀：**你是全场唯一的真人，其余 8 名玩家全部由 LLM agent 扮演**。AI 后端二选一：云端 DeepSeek（快），或本地 Ollama（完全离线）。

基于 [AgentScope](https://github.com/agentscope-ai/agentscope) 多智能体框架与其官方[狼人杀样例](https://github.com/agentscope-ai/agentscope-samples/tree/main/games/game_werewolves)（Apache-2.0，pin 于 samples commit `c7f3174`）改造。

## 为什么用 AgentScope

- **MsgHub 共享会话**：一份游戏事件流，按频道广播——白天讨论走全员公共频道，狼人夜谈走狼人专属频道，预言家查验结果只进它自己的上下文。信息隔离天然正确。
- **ReActAgent**：每个玩家是一个会先思考再行动的 agent，不是问卷填空。
- **结构化输出**：投票、用药这类决策走 pydantic schema 校验（带重试），不会因为模型格式不严就退化成随机行为。
- **人设系统（本仓库添加）**：8 个 AI 各有独立的中文人设——老油条老张、暴脾气阿强、直觉流小美、逻辑帝文文、阴阳怪气老王、萌新璐璐、寡言大刘、戏精七七。同一个模型演出 8 种人。

## 玩法

9 人经典局：**3 狼人 + 3 村民 + 预言家 + 女巫 + 猎人**，随机发牌——你可能是好人也可能是狼。

你只能看到你该看到的信息：身份私发给你，你是狼才能看到狼人频道，你是预言家才能收到查验结果。AI 的内部信息在终端上全部静音。

## 快速开始

前置：Python 3.11+、[uv](https://docs.astral.sh/uv/)。

**方式 A：云端 DeepSeek（推荐——快、不吃本机内存）**

```bash
uv sync
export DEEPSEEK_API_KEY=sk-...   # 你的 DeepSeek 密钥，只放环境变量，别写进文件
uv run main.py
```

**方式 B：本地 Ollama（完全离线）**

```bash
uv sync
ollama pull qwen2.5:14b          # 默认模型；上下文由 WEREWOLF_NUM_CTX 控制，默认 16k
uv run main.py                   # 不设 DEEPSEEK_API_KEY 就自动走 Ollama
```

其他玩法：

```bash
NO_HUMAN=1 uv run main.py              # 9 个 AI 互杀，你开上帝视角观战
WEREWOLF_MODEL=deepseek-reasoner uv run main.py   # 换模型（推理更强但更慢更贵）
HUMAN_NAME=老钱 uv run main.py          # 改你的游戏内昵称
GOD_VIEW=1 uv run main.py              # 真人玩但开天眼（剧透，调试用）
OLLAMA_HOST=http://192.168.1.5:11434 uv run main.py   # Ollama 在别的机器
```

## 操作说明

- 轮到你发言时，终端会出现 `—— 轮到你了 ——`，直接打字回车。
- 投票/夜间行动会让你填结构化字段：布尔字段输入 `true` / `false`，选人字段输入玩家名字，可选字段直接回车跳过。
- AI 会跨局记忆：对局状态存在 `checkpoints/`，同一批 AI 连续玩会积累经验。删掉该目录即可重置。

## 项目结构

```
main.py              入口：模型/人设配置、人类玩家（终端视角）、AI 玩家工厂
game.py              游戏主流程：日夜循环、MsgHub 频道管理（改造自官方样例）
prompt.py            主持人台词（中/英文，底部一行切换）
structured_model.py  投票、用药等决策的结构化输出 schema
utils.py             计票、玩家状态管理、主持人 agent
```

相对官方样例的主要改动：本地 Ollama 接入、全中文化、人类玩家终端视角（含信息隔离）、8 个差异化人设、夜晚胜负广播修复、结构化输出失败的容错。

## License

Apache-2.0（继承自 agentscope-samples），见 [LICENSE](LICENSE)。
