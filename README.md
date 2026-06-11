# agent-werewolf 🐺

一个人也能开的狼人杀：**你是全场唯一的真人，其余 8 名玩家全部由 LLM agent 扮演**。在终端里发言、查验、投票，和一桌 AI 斗智斗勇。

基于开源项目 [Mai0313/LLMWereWolf](https://github.com/Mai0313/LLMWereWolf)（MIT License，pin 于上游 commit `4f7deec`），本仓库在其之上提供开箱即用的「1 真人 + 8 AI」中文对局配置。

## 玩法形态

- **9 人标准局**，角色自动分配：2 普狼 + 狼王 + 预言家 + 女巫 + 守卫 + 猎人 + 2 平民
- 随机发牌——你可能是好人，也可能抽到狼人或神职
- AI 玩家通过 Anthropic 的 OpenAI 兼容端点接 Claude，会推理、发言、隐藏身份、投票
- 终端 TUI 实时显示发言流，轮到你时输入发言 / 选择行动

## 快速开始

前置：Python 3.10+，[uv](https://docs.astral.sh/uv/)，一个 [Anthropic API Key](https://console.anthropic.com/settings/keys)。

```bash
# 1. 安装依赖
uv sync

# 2. 设置 API Key
export ANTHROPIC_API_KEY=sk-ant-...

# 3. 开局！
uv run llm-werewolf-tui configs/my-game.yaml
```

不想花 API 钱、先熟悉一下流程？用 demo 配置（AI 玩家随机行动，无需 Key）：

```bash
uv run llm-werewolf-tui configs/my-game-demo.yaml
```

也可以用 console 模式看纯文本日志（适合全 AI 观战局）：

```bash
uv run llm-werewolf configs/my-game.yaml
```

## 配置说明

对局配置就是一个 YAML 文件，见 [`configs/my-game.yaml`](configs/my-game.yaml)：

```yaml
language: zh-CN          # 支持 en-US / zh-TW / zh-CN

players:
  - name: 我
    model: human         # 真人玩家，终端输入

  - name: 阿尔法
    model: claude-opus-4-8
    base_url: https://api.anthropic.com/v1
    api_key_env: ANTHROPIC_API_KEY
```

- 玩家数量 6–20 人，角色板子按人数自动生成
- `model: human` 真人、`model: demo` 测试 bot，其余填任意 OpenAI 兼容模型名
- **控制费用**：把模型换成 `claude-sonnet-4-6` 或 `claude-haiku-4-5`；一局 9 人局多轮发言下来 token 消耗不小
- **混搭模型**：每个玩家可以配不同的 `model` / `base_url`（OpenAI、DeepSeek、本地 Ollama……），让桌上风格各异

引擎本身的完整文档（20+ 角色、规则细节、TUI 操作）见上游项目的 [README.zh-CN.md](README.zh-CN.md)。

## 开发

```bash
uv run --group test pytest   # 跑测试（125 个用例）
```

引擎源码在 `src/llm_werewolf/`，对上游未做功能性修改。

## License

MIT —— 见 [LICENSE](LICENSE)，版权归上游作者 Mai0313 及贡献者。
