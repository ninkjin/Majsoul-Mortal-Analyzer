# 雀魂牌谱 Mortal 一键分析器

这是一个基于 [Mortal](https://github.com/Equim-chan/Mortal) 改造的本地雀魂牌谱分析工具。它的目标是把“复制雀魂分享链接 -> 获取牌谱 -> 运行 Mortal -> 打开复盘页面”这条流程做成一个简单的一键入口。

本项目保留了 Mortal 的核心 AI 推理能力，并增加了一个本地网页：

- 粘贴雀魂牌谱分享链接。
- 选择获取方式：`ninklang.tech 在线获取` 或 `tensoul 本地账号密码获取`。
- 选择分析玩家和 Mortal 模型。
- 自动生成复盘数据并打开本地复盘页面。
- 在复盘页里查看实际切牌、Mortal 推荐、P 值、差异标记和每局结算。

## 界面预览

<p align="center">
  <img src="docs/assets/screenshots/backend-architecture.png" alt="后端架构图" width="960">
</p>

<p align="center">
  <strong>后端架构与数据流</strong>
</p>

<p align="center">
  <img src="docs/assets/screenshots/analyzer-page.png" alt="雀魂牌谱一键分析入口" width="760">
</p>

<p align="center">
  <strong>牌谱输入与分析入口</strong>
</p>

<p align="center">
  <img src="docs/assets/screenshots/viewer-page.png" alt="Mortal 牌谱复盘页面" width="960">
</p>

<p align="center">
  <strong>Mortal 复盘页面</strong>
</p>

## 快速开始

### 普通用户

请到 GitHub Releases 下载 `mortal-paipu-analyzer-portable.zip`，不要直接下载 GitHub 页面里的源码 ZIP。Release 里的便携包包含 Python runtime、运行依赖和模型文件，解压后双击 `启动雀魂分析器.cmd` 即可。

### 开发者/源码运行

Windows 下最简单的启动方式：

```bat
启动雀魂分析器.cmd
```

启动脚本会先检查 `torch`、`mahjong`、`tensoul`、`numpy` 等运行依赖；如果缺失，会自动执行 `pip install -r requirements-runtime.txt`。首次运行需要保持网络连接。

浏览器会打开：

```text
http://127.0.0.1:8765/paipu-analyzer.html
```

如果你想手动启动服务：

```powershell
powershell -ExecutionPolicy Bypass -File .\start-paipu-server.ps1
```

## 软件内更新（从 2.2.1 正式发行版开始）

启动后会在后台检查 GitHub 正式发行版，本地服务运行期间每小时自动检查一次，不需要先分析牌谱。分析页每 30 秒读取本机更新状态，发现新版会提示，也可随时点击“检查更新”（为避免频繁请求，同一分钟内会复用最近检查结果）。即使关闭分析页，只要本地服务仍在运行，定期检查也会继续；退出本地服务则停止，不会额外安装系统常驻服务。

检测到带有效签名的新版后，空闲时直接点击“下载更新并重启”即可安装。后台检查与分析任务互不影响；只有安装时，若存在正在运行或排队的分析才需等待。断网或检查失败不影响正常分析，后台之后会再次检查；没有用户确认不会安装程序或重启服务。

更新包只覆盖允许的程序文件，不覆盖 `tmp/paipu_jobs` 历史、`viewer-data`、`mj_model`、`paipu-service.local.json`，也不直接改写 Python runtime。新增第三方依赖可随更新包携带离线 wheels，安装到独立依赖目录；安装失败或新版启动失败会恢复原程序。安装中断后重新运行启动脚本会检查恢复日志。`.updates` 保存恢复备份和可能正在使用的依赖，不要直接删除整个目录。

旧客户端不含更新器，首次需要升级到包含本功能的完整便携包。之后普通程序和依赖更新可以在软件内完成。更换 Python 版本/架构、Rust 原生扩展或基础运行环境时仍需完整便携包；版本不兼容会明确提示，不强行安装。带 `.git` 的开发目录不允许软件内覆盖更新，请继续通过 Git 管理代码。

### 维护者发布流程

源码提交不等于发布更新。先提交并测试准备发布的代码，再生成发行文件；发布工具默认拒绝未提交的源码，`--allow-dirty` 只用于本地测试。

```powershell
# 构建签名更新文件，不会上传 GitHub。版本应与准备发布的正式版本一致。
.\runtime\Scripts\python.exe -B .\scripts\build-update.py build --version 2.2.1 --output .\dist\updates\2.2.1 --notes "首次加入软件内更新"
# 构建供首次安装和旧用户升级使用的完整便携包。
powershell -NoProfile -File .\scripts\package-portable.ps1 -OutputDirectory .\dist\portable\2.2.1
```

完整包构建会将基础运行环境复制到独立输出目录，再仅在副本中补齐发布依赖；不会更改开发者正在使用的运行环境。已存在的输出会被保留，需要另选输出目录；也不会打包用户自选模型，只携带默认 `mortal.pth`。可使用 `-RuntimeSource` 指定独立 Python 运行环境、`-ReviewerPath` 指定转换器。

在 GitHub 创建对应的正式 Release（例如 `v2.2.1`），同时上传生成的 `mortal-update.json`、`mortal-update.sig`、`mortal-update-2.2.1.zip` 和完整便携包。客户端只接受本仓库、对应版本、有效期内的签名清单，并核对包及每个文件的 SHA-256。缺少签名的 Release 只提示手动下载，不能自动安装；清单有效期为 180 天，过期时应以新正式版本重新发布。

若更新引入新依赖，先用对应 Windows/Python 环境下载完整的离线 wheel 依赖集合，再在构建命令中加 `--wheels <目录>`；客户端不从任意远程脚本或安装源执行更新。必须验证该依赖集合与现有运行环境兼容。需要删除废弃程序文件时可传 `--delete <项目相对路径>`，受相同的文件允许名单和恢复机制约束。

`update-trust.json` 仅保存发布公钥。发布私钥不在项目中，默认由 Windows DPAPI 加密存放于 `%LOCALAPPDATA%\MortalAnalyzer\Publisher\update-signing-key.dpapi`。不要上传私钥，也不要重新生成公钥来替换已发给用户的公钥；否则旧客户端将不再信任新签名。DPAPI 文件与 Windows 用户环境绑定，仅复制该文件不等于跨机器可恢复备份。可用以下命令交互式导出加密备份，口令不要放在命令行或代码中：

```powershell
.\runtime\Scripts\python.exe -B .\scripts\build-update.py export-key --output E:\安全备份\mortal-update.private.pem
```

更新检查只读取公开发行信息，不上传雀魂账号密码或牌谱。发布工具不会自动创建 Release、推送 GitHub 或部署网站。

## 模型文件

Mortal 模型统一放在：

```text
mj_model/
```

仓库中保留了一个默认模型：

```text
mj_model/mortal.pth
```

如果要切换模型，把新的 Mortal 兼容 `.pth` 放进 `mj_model`，然后在“一键分析”页面的 `Mortal 模型` 下拉框里选择即可。

模型文件需要兼容 Mortal 的权重格式，至少包含：

```text
state['config']
state['mortal']
state['current_dqn']
```

## 牌谱获取方式

### ninklang.tech 在线获取

默认方式。它会把雀魂分享链接提交到自建的 [ninklang.tech](https://ninklang.tech/) 牌谱服务，等待后端获取并转换为 Tenhou 6 JSON，再交给本机 Mortal 分析。使用者不需要输入自己的雀魂账号密码。

公开版默认使用 ninklang.tech 的匿名桌面接口，不需要 API Key 或验证码，下载后可以直接使用。匿名请求受每 IP、未完成任务数和全局每日额度限制。

如果你是服务管理员并希望使用独立的受信任程序额度，可以复制示例配置并填写管理员后台创建的专用 API Key：

```powershell
Copy-Item .\paipu-service.example.json .\paipu-service.local.json
```

`paipu-service.local.json` 已被 Git 忽略，不会进入源码提交或便携包。也可以改用环境变量 `MORTAL_PAIPU_API_KEY` 和 `MORTAL_PAIPU_SERVICE_URL`。没有配置 Key 时会自动使用匿名桌面接口；API Key 只用于调用牌谱服务，不是雀魂账号凭据。

不要把真实 API Key 写入源码、示例文件或公开发布包。桌面客户端内置的共享密钥始终可以被提取；如果以后要向大量用户分发，应给它单独设置限流，并保留随时撤销、轮换的能力。

这条路径适合大多数分享链接，也是推荐的主路径。远程任务处于排队、获取或转换状态时，本地页面会持续显示对应进度。

### tensoul 本地账号密码获取

备用方式。它通过 [tensoul](https://pypi.org/project/tensoul/) 在本地获取雀魂牌谱，需要输入雀魂账号和密码。

本地获取分别从雀魂官方页面读取程序版本、从官方资源清单读取资源版本，再完成网关握手、登录和牌谱请求，tensoul 负责牌谱格式转换。登录的 `client_version.package` 使用程序版本，`client_version.resource` 和 `WebGL_2022-…` 标识使用资源版本，两者不能混用。资源版本通过 UnityPy 在本机解析官方元数据，不执行下载的脚本，也不把版本号固定为某次发布值。启动脚本和“检查环境.cmd”会检查这个依赖。

网关握手同时发送新版协议要求的 `platform=Web`（字段 6），并检查网关确实允许连接。旧版 ms-api 缺少这个字段，即使登录版本号正确仍可能返回 151；项目在本地兼容该字段，不修改第三方安装包，也不需要改用官方浏览器登录。

页面会显示版本检测、网关连接、登录、获取和转换阶段。单次获取流程设有总超时及连接关闭时限；登录拒绝（如 151）、限流（540）等会显示错误并结束任务，恢复操作按钮，不会一直停留在 20%。遇到 540 不自动重复拉取。账号真实登录是否可用，仍以雀魂当次返回为准。

账号密码只在本地服务运行时作为参数传入，不会写入历史记录或项目文件。错误信息里也会做脱敏处理。

## 分析玩家视角

手动选择的玩家 ID（0–3）优先。自动模式使用远程服务提供的目标座位，或按分享链接中的账号匹配本地牌谱的座位；本地获取在链接没有账号后缀时才尝试使用登录账号的座位。登录账号不在该场牌谱中时不会猜测。

无法确认时会明确提示四个玩家的编号和昵称，可手动选择 ID，或填写“备用玩家昵称”后重新分析。昵称重复或模糊匹配到多人时也必须手动选择，不再静默默认玩家 0。修改视角需要重新分析，单纯旋转复盘画面不会改变已生成的 AI 建议。

## 运行数据

分析过程中会生成两类本地数据：

```text
viewer-data/
tmp/paipu_jobs/
```

`viewer-data` 保存当前复盘页正在读取的数据。`tmp/paipu_jobs` 保存历史分析任务和中间文件。这些都是本地运行产物，不建议提交到 GitHub。

为避免多个 PyTorch 推理进程争抢 CPU、内存并互相覆盖当前复盘，本地服务会按提交顺序串行分析；除正在运行的任务外，最多保留 10 个待处理任务。队列已满时页面会提示稍后重试。

分析过程中刷新页面会恢复当前任务进度；连接暂时中断后可以点击“继续查询任务”，无需重新提交。本地服务重启后，未完成任务不会继续执行，可先检查历史记录，再重新分析。浏览器只保存用于恢复进度的任务编号，不保存账号密码。

复盘页在窗口变小时会整体等比缩放，牌、侧栏和间距保持相同比例；恢复最大化后回到原来的显示比例。

## 便携运行环境

如果不想依赖 Docker Desktop，可以用脚本检查并补齐本地 `.conda` 运行环境：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-runtime.ps1
```

打包便携版：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\package-portable.ps1
```

打包脚本会把本地 `.conda` 复制成发布包里的 `runtime`，便携包会包含 Python runtime、运行依赖、页面、脚本和 `mj_model` 下的模型文件。不要用普通 `python -m venv runtime` 生成发布包，venv 会记录本机路径，换到用户电脑后可能无法运行。

### 环境检查

双击 `检查环境.cmd` 可以手动检测 Python 依赖是否完整（torch、mahjong、tensoul、numpy 等）。如果有缺失会自动安装，全部通过则显示"环境检查通过"。正常情况下直接运行 `启动雀魂分析器.cmd` 即可；遇到启动报错时再单独运行检查脚本排查。

## 开发验证

提交代码前可以运行以下检查：

安装 Node.js 后，Python 测试还会执行前端 JavaScript 行为回归，覆盖杠牌、红五、动作比较、差异跳转、空状态和任务恢复。Node.js 仅用于开发测试，用户运行便携版不需要安装。

```powershell
python -m unittest discover -s .\tools\paipu_server -p "test_*.py"
python -m compileall -q .\tools .\mortal
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

验证便携包构建：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\package-portable.ps1
```

打包脚本会分别验证源 runtime 和 staging runtime，并从最终包中排除只在编译 `libriichi` 时使用的 `maturin` 构建工具。

## 项目结构

```text
tools/paipu_server/       本地分析服务和牌谱获取逻辑
tools/map_mortal_output.py Mortal 输出映射脚本
mortal-output-viewer.html  复盘页面
majsoul-paipu-fetcher.html 牌谱输入页面
paipu-service.example.json 远程牌谱服务配置示例（不含真实密钥）
mj_model/                 Mortal 模型目录
viewer-data/              当前复盘数据目录
scripts/                  runtime 安装和便携打包脚本
```

## 开源项目与致谢

这个项目建立在多个开源项目和公开服务之上，感谢这些作者和维护者：

- [Equim-chan/Mortal](https://github.com/Equim-chan/Mortal)：本项目的基础，提供日麻 AI、`libriichi`、mjai Bot 和核心推理代码。
- [Mortal 文档站](https://mortal.ekyu.moe/)：Mortal 的使用和模型说明。
- [MahjongRepository/mahjong](https://github.com/MahjongRepository/mahjong)：用于日麻和牌、役种、番符相关计算。
- [ninklang.tech](https://ninklang.tech/)：本项目配套的异步牌谱获取服务，负责使用后台专用账号获取并转换牌谱。
- [tensoul](https://pypi.org/project/tensoul/)：作为账号密码方式获取雀魂牌谱的备用路径。

本仓库是在 Mortal 的基础上做的本地工具化改造。请遵守上游项目和依赖库的许可证要求。

## 许可证

上游 Mortal 使用 AGPL-3.0-or-later。由于本项目基于 Mortal 改造，代码也应按 AGPL-3.0-or-later 使用和分发。

如果你替换或再分发其他模型权重，请自行确认对应模型权重的许可。
