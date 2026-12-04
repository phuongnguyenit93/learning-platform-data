# Chẩn đoán trường hợp terminal nhận cấu hình khác IDE hoặc dịch vụ

> **Chương:** Chẩn đoán
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một lệnh `python app.py` chạy thành công trong terminal nhưng báo `ModuleNotFoundError` khi bấm **Run** trong IDE. Một lệnh `node` chạy được trong terminal tích hợp nhưng không tìm thấy trong task tự động. Một dịch vụ Linux chạy sau khi đăng nhập bằng SSH nhưng khi được `systemd` khởi động thì không thấy `JAVA_HOME`. Trên Windows, PowerShell nhận được một biến môi trường mới nhưng service hoặc IDE đang mở từ trước vẫn sử dụng giá trị cũ. Những hiện tượng này thường không phải do “terminal đúng, IDE sai”, mà do **những tiến trình đang có các điều kiện khởi động khác nhau**.

Mỗi tiến trình có môi trường riêng: biến môi trường, đường dẫn thực thi, thư mục làm việc, danh tính/quyền, input/output streams, cấu hình launcher và cách shell (nếu có) được gọi. Ở những hệ thống thông dụng, một tiến trình con thường nhận **bản sao môi trường tại thời điểm được tạo** từ tiến trình cha, sau đó có thể được launcher điều chỉnh thêm. Việc sửa `PATH` trong một tab terminal **không cập nhật ngược** environment của IDE hoặc dịch vụ đã chạy từ trước.

Bài học hướng dẫn chẩn đoán theo **cây tiến trình và hợp đồng khởi động**: xác định chính xác command nào lỗi, được khởi tạo từ process nào, dùng shell/interpreter nào, user/cwd/env nào, rồi so sánh bằng **phép đo tối thiểu và không làm lộ bí mật**. Các ví dụ trải rộng POSIX sh/Bash/Zsh, PowerShell/CMD, IDE Run/Debug/tasks, Linux `systemd`, macOS GUI/`launchd`, Windows Services/Task Scheduler và container. Những lab được thiết kế vô hại, không yêu cầu thay cấu hình hệ thống, restart service sản xuất hoặc xuất toàn bộ environment có chứa secret.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích vì sao terminal, IDE và service có môi trường khác nhau dù cùng một tài khoản.
2. Phân biệt **process environment**, shell variables, configuration file và persistent settings.
3. Mô tả cơ chế **inheritance/snapshot** khi một process được tạo.
4. Vẽ process tree tối thiểu cho thao tác đang chẩn đoán.
5. Xác định command thực tế, shell/interpreter, cwd, identity và environment của **process bị lỗi**.
6. Phân biệt shell interactive, login và noninteractive.
7. Hiểu sự khác nhau giữa Bash `.bashrc`, `.bash_profile`, `BASH_ENV` và POSIX sh.
8. Hiểu các nhóm startup files của Zsh, và vì sao Fish không đọc file Bash.
9. Phân biệt terminal tích hợp của IDE với Run/Debug configuration và task runner.
10. Giải thích vì sao GUI-launched IDE khác với IDE chạy từ terminal.
11. Nhận diện `PATH`/`JAVA_HOME`/venv/Conda/Node version manager mismatch.
12. Phân biệt “không tìm thấy executable” với “tìm thấy executable nhưng khác version”.
13. Phân biệt shell startup, script runtime và application configuration `.env`.
14. Biết vì sao chỉnh profile không tự cập nhật service đang chạy.
15. Chẩn đoán `systemd` unit với `ExecStart`, `WorkingDirectory`, `User`, environment và permission.
16. Phân biệt system service và `systemd --user` context.
17. Nhận biết giới hạn của macOS GUI apps, `launchd` và login shell profiles.
18. Chẩn đoán Windows user/process environment, Explorer-launched IDE, Windows Service và Scheduled Task.
19. Phân biệt PowerShell profiles, CMD AutoRun và native-executable argument passing.
20. Kiểm tra interpreter/pip/package context trên Python, Node, Java và build tools.
21. Nhận diện vấn đề locale, timezone, proxy, TLS certificates, filesystem và stdin/TTY.
22. Lập bảng so sánh môi trường có cấu trúc mà **không dump secrets**.
23. Phân loại khác biệt cấu hình với lỗi thiếu quyền hoặc startup crash.
24. Phân biệt môi trường host/container, SSH interactive/remote command và CI runners.
25. Dùng một **minimal reproducible probe** đọc-only cho đúng process.
26. Chọn cách sửa ở **launcher/service/IDE configuration** thay vì sửa bừa shell profile.
27. Kiểm soát tác động của secret, credential providers và environment forwarding.
28. Thiết kế kiểm thử, chẩn đoán hồi quy và checklist vận hành đa nền tảng.

## 2. Nguyên tắc: môi trường thuộc về tiến trình

Một cách hình dung đơn giản:

```text
Desktop session / login manager
    ├── IDE (được mở từ desktop)
    │    ├── Integrated terminal → shell → command A
    │    ├── Run/Debug launcher → interpreter → program B
    │    └── Background language server / task runner
    ├── Terminal application → interactive shell → command C
    └── Other GUI applications

Service manager
    └── Service process D → child process E
```

A, B, C, D và E có thể có **PATH khác, cwd khác, user khác, shell startup khác**. Một terminal tích hợp còn có thể tự load shell configuration, vì thế nó khác với chương trình bấm Run **ngay trong cùng cửa sổ IDE**.

Không đặt câu hỏi “máy có cấu hình PATH đúng chưa?” trước khi trả lời “**tiến trình nào** đang chạy, do ai tạo và nhận giá trị gì?”.

## 3. Sơ đồ quyết định chẩn đoán

```mermaid
flowchart TD
    A["Một lệnh chạy ở terminal\nnhưng lỗi ở IDE/service"] --> B["Thu message, exit code,\nthời điểm và process bị lỗi"]
    B --> C["Vẽ launcher/parent và command thực tế"]
    C --> D["Đo interpreter, user, cwd,\nPATH, executable, env được cho phép"]
    D --> E{"Cùng executable/version?"}
    E -->|Không| F["Sửa PATH/interpreter pinning\nở launcher đúng"]
    E -->|Có| G{"Cùng cwd/inputs/config?"}
    G -->|Không| H["Chốt WorkingDirectory,\nrelative paths và config selection"]
    G -->|Có| I{"Cùng identity/rights/secrets?"}
    I -->|Không| J["Sửa service identity/permissions\nqua chính sách có kiểm soát"]
    I -->|Có| K["Kiểm startup mode, TTY,\nlocale, network, dependency"]
    F --> L["Chạy lại chính launcher bị lỗi"]
    H --> L
    J --> L
    K --> L
    L --> M["Xác minh output/status,\nchỉ giữ bản sửa tối thiểu"]
```

**Đừng chỉ “source `.bashrc`” khi chưa biết lỗi ở tầng nào.** Nó có thể che triệu chứng nhưng thêm side effects, output thừa hoặc logic chỉ dành cho terminal tương tác vào service.

## 4. Bốn lớp cấu hình dễ bị nhầm

| Lớp | Đối tượng | Ví dụ | Ai đọc? |
| --- | --- | --- | --- |
| **Persistent user/system settings** | Giá trị được lưu trong OS/configuration. | Windows User PATH, service unit environment. | Launcher hoặc process mới, tùy cơ chế cập nhật. |
| **Process environment** | Key/value của một process cụ thể. | `PATH`, `HOME`, `JAVA_HOME`, `TMPDIR`. | Process hiện tại và child theo cơ chế inheritance. |
| **Shell state** | Biến riêng, aliases, functions, options, cwd. | Bash `alias`, unexported `x=1`, `shopt`. | Shell đang chạy; không tự truyền nguyên vẹn cho process khác. |
| **Application configuration** | Settings do ứng dụng đọc. | `.env`, JSON/YAML config, IDE launch profile. | Ứng dụng/framework khi được lập trình để đọc. |

**Kết luận:** Một dòng trong `.bashrc` không tự trở thành Windows persistent environment; một key trong `.env` không tự trở thành process environment nếu app/launcher không load; một shell alias không trở thành executable cho `systemd`.

## 5. Environment inheritance: ảnh chụp lúc tạo child

Trên các OS thông dụng, một process được tạo thường nhận environment từ parent/launcher, có thể bị caller chỉnh hoặc lọc trước khi spawn.

```text
Process P PATH=/opt/tools/bin:/usr/bin
      |
      +-- spawn process C  → PATH nhận từ P ở thời điểm tạo
P đổi PATH=/new/bin:...
      |
      +-- spawn process D  → PATH mới
```

C đã chạy không tự thay PATH chỉ vì P thay sau đó. Một IDE được mở từ desktop trước lúc bạn cấu hình version manager trong terminal thường **không được cập nhật** theo terminal đó.

### Những điều cần xét

- Trên Unix, environment thường được truyền qua `execve`/process-launch APIs.
- Trên Windows, process thường nhận environment block từ parent hoặc một block riêng do launcher chỉ định.
- IDE/service manager có thể **ghi đè** một số giá trị.
- Shell startup files có thể thay environment **sau khi shell được tạo**.
- Một process đang chạy có thể tự tải lại config của ứng dụng, nhưng đó là cơ chế riêng, không phải tự đồng bộ shell env.

**Chẩn đoán phải đo tại chính tiến trình đang lỗi**, không đọc một cấu hình nơi khác rồi suy ra.

## 6. Shell variable khác exported environment variable

Trên POSIX-like shell:

```sh
LOCAL_ONLY=alpha
export EXPORTED_VALUE=beta

printf 'shell local=<%s>\n' "$LOCAL_ONLY"
printf 'exported=<%s>\n' "$EXPORTED_VALUE"
```

`LOCAL_ONLY` có thể tồn tại trong shell nhưng không được truyền thành environment entry cho native child; `EXPORTED_VALUE` được đánh dấu export.

### Thử trong một shell con

```sh
LOCAL_ONLY=alpha
EXPORTED_VALUE=beta
export EXPORTED_VALUE

sh -c 'printf "child local=<%s>\n" "${LOCAL_ONLY-}"'
sh -c 'printf "child exported=<%s>\n" "${EXPORTED_VALUE-}"'
```

**Kỳ vọng:** Trong điều kiện biến không được export trước đó từ môi trường, child có thể không thấy `LOCAL_ONLY`, nhưng thấy `EXPORTED_VALUE`. Nếu biến đã có thuộc tính export từ trước, phép gán lại có thể giữ thuộc tính ấy; dùng tên test riêng để tránh nhầm.

### Một bẫy khác

Aliases/functions của Bash hoặc Zsh **không tự truyền** vào non-shell native child. Các cơ chế export function đặc thù Bash có rủi ro/giới hạn khác, không phải nền tảng portability.

## 7. Đừng nhầm current shell với login shell

Trên Unix-like, `$SHELL` thường biểu thị login shell hoặc user preference:

```sh
printf 'SHELL env: %s\n' "${SHELL-<unset>}"
```

Nhưng một script được gọi bằng:

```sh
sh script.sh
```

vẫn do `sh` được gọi xử lý, ngay cả khi `$SHELL` chứa `/bin/zsh` hoặc `/bin/bash`.

### Khác biệt

- **Shell được cấu hình cho user:** một giá trị cấu hình.
- **Shell thực xử lý code:** interpreter mà launcher chạy.
- **Shell mode:** interactive/login/noninteractive.
- **Shell version:** ảnh hưởng syntax và startup rules.
- **Command được phân giải:** có thể là alias, function, builtin, executable.

Nếu cần Bash, shebang và launcher phải chọn Bash rõ; nếu cần portable sh, code phải tương thích shell target. Không đổi system default shell chỉ để chữa một IDE run configuration.

## 8. Ba trục Bash: interactive, login và invoked-as-sh

Bash có nhiều chế độ khởi động. Đừng coi “mở terminal” và “chạy script” là một chế độ.

| Tình huống thường gặp | Startup file trọng tâm | Nhận xét |
| --- | --- | --- |
| Bash **interactive login** | `/etc/profile` rồi file đầu tiên được tìm trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` theo luật Bash. | Có thể bổ sung logic riêng trong mỗi file. |
| Bash **interactive non-login** | `~/.bashrc` và tùy hệ thống `/etc/bash.bashrc` hoặc config tương ứng. | Phổ biến ở integrated terminal. |
| Bash **noninteractive** chạy script hoặc `bash -c` | Không mặc định đọc `~/.bashrc`; có cơ chế `BASH_ENV` theo luật Bash. | Startup behavior phụ thuộc invocation/environment. |
| Bash được gọi là `sh` | Chế độ tương thích/Startup rules khác. | Không lấy Bash mặc định làm tiêu chuẩn cho mọi `/bin/sh`. |
| Bash qua SSH/remote command | Có các điều kiện đặc biệt liên quan noninteractive remote shell. | Không suy cứng; xác minh đúng phiên và cấu hình. |

### Cảnh báo

Cơ chế startup có ngoại lệ theo OS, flags (`--noprofile`, `--norc`, `--login`), remote shell detection và tài liệu Bash version. Bảng là điểm xuất phát để **đặt giả thuyết**, không thay thử đúng invocation đang lỗi.

## 9. Xác định Bash hiện có interactive không

Trong Bash:

```bash
printf 'bash version: %s\n' "${BASH_VERSION-unknown}"
printf 'flags: %s\n' "$-"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi
```

### Phân biệt

- `$-` chứa shell option flags; `i` cho biết interactive trong Bash và nhiều POSIX shells.
- `shopt -q login_shell` là **Bash-specific**; không copy vào POSIX sh, Zsh, CMD hoặc PowerShell.
- Một process noninteractive vẫn có thể được cấp TTY, hoặc interactive mode mà stdin không phải một real terminal theo tình huống launcher.
- `$0` và `$SHELL` có ích để quan sát nhưng không tự bảo đảm identity/version khi được gán tùy ý.

Đừng dùng script này như cách đo environment của **IDE Run/Debug** nếu bạn chỉ chạy nó trong tab terminal của IDE.

## 10. `.bashrc` không phải file cấu hình chung của mọi process

Ví dụ người dùng đặt:

```sh
export JAVA_HOME="$HOME/.jdks/jdk-21"
export PATH="$JAVA_HOME/bin:$PATH"
```

trong `~/.bashrc`. Khi mở interactive Bash, `java` chạy đúng. Nhưng một IDE process khởi động từ GUI hoặc service có thể **không chạy Bash interactive**, nên không đọc các dòng trên.

### Sửa theo nguyên nhân

- Đối với IDE Run/Debug: cấu hình JDK/interpreter/environment trong đúng run configuration/project SDK.
- Đối với service: cấu hình environment/working directory ở service manager hoặc application configuration.
- Đối với terminal interactive: quản lý shell startup đúng loại.
- Đối với CI: khai báo toolchain/environment trong runner/job steps.
- Đối với hệ thống đa môi trường: pin version/toolchain và fail rõ nếu thiếu.

**Không ép service `source ~/.bashrc`** nếu file chứa aliases, prompts, interactive tools hoặc side effects không dành cho automation.

## 11. Shell startup có thể làm bẩn stdout

Một số profile có code:

```sh
printf 'Welcome!\n'
stty sane
read -r confirmation
```

Chúng có thể hợp lý trong một terminal có người tương tác, nhưng gây lỗi nếu được nạp vào noninteractive script:

- Dòng welcome làm bẩn output JSON/protocol của tool.
- `stty` fail khi không có terminal.
- `read` có thể block hoặc ăn stdin của child.
- Prompt chứa ANSI sequences làm CI parse sai.
- Một function thay `PATH` hoặc `cd` làm runtime khác kỳ vọng.

### Phương án

Chỉ chạy cấu hình tương tác trong môi trường tương tác **được xác nhận**; tránh in stdout từ startup file nếu shell được dùng cho toolchain automation. Trong POSIX shell, có thể kiểm `case $- in *i*) ...;; esac` khi thích hợp. Nhưng mọi startup file có semantics riêng, và điều kiện interactive vẫn cần xác minh.

## 12. Zsh đọc startup files theo luật khác Bash

Một số file Zsh thường gặp:

| File | Thời điểm chủ đạo |
| --- | --- |
| `~/.zshenv` | Nhiều lần khởi chạy Zsh, kể cả noninteractive; cần rất gọn và tránh output. |
| `~/.zprofile` | Login shell. |
| `~/.zshrc` | Interactive shell. |
| `~/.zlogin` | Login shell, sau các bước startup thích hợp. |
| `~/.zlogout` | Khi login shell thoát theo luật Zsh. |

Đây không phải tên thay thế 1:1 của các file Bash. Đặt một PATH quan trọng cho service trong `.zshrc` vẫn không chắc service sẽ nhìn thấy vì service có thể không dùng Zsh.

### Fish cũng khác

Fish có cấu hình riêng như `~/.config/fish/config.fish`, variable export syntax và cách startup không giống POSIX/Bash. Một snippet `export PATH=...` không tự là cú pháp Fish tương thích.

**Đừng đoán parser chỉ vì máy đang dùng macOS hoặc Linux.**

## 13. POSIX sh, dash, ash và shell script

Một script có:

```sh
#!/bin/sh
```

không nên dựa vào Bash arrays, `[[ ... ]]`, `source`, process substitution hoặc shell-specific startup files nếu target là POSIX sh trên nhiều hệ.

### Tình huống IDE

- Terminal tích hợp chạy Bash, bạn gõ `bash script.sh`: thành công.
- Run configuration gọi `sh script.sh`: lỗi parse.
- Service gọi script theo `ExecStart` với shebang `/bin/sh`: lỗi parse.
- CI job shell mặc định là `sh`: lỗi khác.

Giải pháp là **chốt interpreter contract**, không thêm quote vào một lệnh sai shell.

## 14. IDE không chỉ có một “môi trường”

Một IDE có thể chạy nhiều loại tiến trình:

1. **IDE application process** — được mở bởi desktop/launcher/terminal.
2. **Integrated terminal** — IDE spawn một shell theo profile của terminal.
3. **Run configuration** — IDE spawn executable/interpreter trực tiếp hoặc qua launcher riêng.
4. **Debug configuration** — có debug adapter, wrapper và biến riêng.
5. **Task runner** — có thể dùng shell khác Run/Debug và cwd khác.
6. **Build daemon** — có thể sống lâu và giữ trạng thái/version từ thời điểm khác.
7. **Extension/language server** — do IDE/plugin quản lý, không nhất thiết chung PATH.
8. **Remote development/container session** — chạy trong namespace và userland khác.

**“Trong IDE chạy đúng” chưa đủ thông tin.** Cần ghi rõ **tính năng và nút** nào: Terminal, Run, Debug, Test, Task, Gradle, Maven, Extension hay Remote Container.

## 15. Terminal tích hợp không đại diện Run/Debug

Ví dụ một IDE cho phép:

```text
Terminal panel:
  Shell: bash interactive
  PATH: /home/user/.local/bin:/usr/bin

Run:
  Interpreter: /usr/bin/python3
  Working directory: /project
  Environment: inherited from IDE process + run overrides
```

Từ terminal, `python` có thể là Python trong venv. Nhưng bấm Run có thể gọi `/usr/bin/python3` và thiếu dependencies.

### Điều nên đối chiếu

- Executable tuyệt đối của interpreter.
- Version/interpreter build.
- Working directory.
- Environment overrides.
- Arguments và quoting.
- `PYTHONPATH`/`sys.path` hoặc module resolution.
- Project/package lock và venv đang chọn.
- Cách launcher tạo process con.

Không sửa `pip install` toàn máy để chữa sự khác nhau giữa hai interpreters.

## 16. IDE mở từ desktop khác IDE mở từ shell

Trên Linux/macOS, IDE mở từ desktop icon/Dock thường kế thừa environment từ GUI session/launcher, **không phải từ một shell interactive bạn mở sau đó**.

Khi IDE được khởi động từ terminal bằng CLI của nó, có thể kế thừa environment của terminal **nếu một process mới thực sự được tạo**. Nhưng nhiều ứng dụng dùng **single-instance**: CLI có thể chuyển lệnh tới IDE đang chạy và không thay environment của process cũ.

### Chẩn đoán

- IDE được khởi động lúc nào?
- Có instance sẵn đang chạy trước khi PATH thay đổi không?
- CLI chỉ mở cửa sổ mới trong instance cũ hay tạo process mới?
- Settings/extension có override env không?
- CWD và interpreter có lấy từ workspace/run config riêng không?

**Không kết luận chỉ dựa vào cách mở một cửa sổ IDE mới**.

## 17. VS Code: môi trường terminal, task và debug là các lớp khác

Với VS Code hoặc công cụ tương tự, có những nhóm cấu hình như:

```text
terminal profile / default shell
terminal.integrated.env.<platform>
terminal.integrated.inheritEnv (nếu phiên bản hỗ trợ)
tasks.json: shell/process task options, cwd, env
launch.json: debug configuration, env, cwd, program/interpreter
Extensions: language server / runtime discovery
```

### Điểm quan trọng

- Integrated terminal có thể chạy shell **interactive**, load profile.
- Một process task có thể spawn executable trực tiếp, còn shell task đi qua shell.
- Debug adapter có thể quyết định interpreter và inject environment.
- Variables của IDE như `${workspaceFolder}` được thay theo quy tắc IDE, không phải Bash `$HOME`.
- Extensions có thể tự quản lý runtime và PATH.
- `terminal.integrated.env` không tự chứng minh Run/Debug cũng nhận cùng values.

Kiểm tra **tài liệu của version IDE/extension** và đo đúng launcher đang lỗi; đừng nghĩ có một thiết lập PATH giải quyết tất cả.

## 18. JetBrains và các IDE khác: Run Configuration có tính độc lập

Các IDE như IntelliJ IDEA, PyCharm hoặc WebStorm có thể có:

- Project SDK/interpreter.
- Run/Debug configuration environment.
- Working directory riêng cho từng configuration.
- Build tool settings hoặc external tool environment.
- Terminal shell path và shell integration settings.
- Remote/interpreter/container configuration.
- Background compiler hoặc daemon lâu sống.

### Một lỗi phổ biến

Terminal dùng `java` từ version manager nhưng Run/Debug dùng Project SDK đã chọn. **Cả hai có thể chạy đúng theo cấu hình của mình**, chỉ là khác version.

Giải pháp: chốt runtime version trong project/toolchain config, xác minh command trong đúng Run/Debug process và kiểm các daemons đã tồn tại.

## 19. IDE Run/Debug: bốn câu hỏi cần trả lời

Trước khi đổi bất kỳ file cấu hình nào:

1. **Executable nào thật sự chạy?** Absolute path, version và architecture.
2. **Nó bắt đầu từ đâu?** CWD, project root, source root, run directory.
3. **Nó nhận gì?** Args, env overrides, config file và secret provider.
4. **Nó chạy dưới ai?** User/account, permissions, sandbox/container/remote context.

Một màn hình IDE có thể hiển thị một field “Environment variables”, nhưng **nó chỉ mô tả một phần**: launch adapter, plugin, `.env` loader, language runtime hoặc shell wrapper có thể tiếp tục thay context sau đó.

## 20. CWD là nguyên nhân độc lập với PATH

Một terminal ở:

```text
/home/user/project
```

có thể chạy:

```sh
python3 scripts/check.py
```

và đọc `./config.yaml` theo cwd terminal.

IDE Run có thể đặt cwd là `/home/user/project/scripts`, còn service có thể có cwd không như project. Cùng interpreter và PATH, chương trình vẫn có thể lỗi “file not found”.

### Phân biệt hai loại path

- **Path của script/module**: nơi executable/source nằm.
- **Current working directory**: base cho relative paths của process.

Đừng mặc định chúng bằng nhau. Với ứng dụng, xác định config path bằng API phù hợp hoặc khai báo working directory rõ trong launcher/service.

## 21. `HOME`, `USERPROFILE`, config root và XDG

Ứng dụng có thể tìm config từ:

- Unix `$HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`.
- Windows `%USERPROFILE%`, `%APPDATA%`, `%LOCALAPPDATA%`.
- Java `user.home`, Python `Path.home()`, runtime-specific paths.
- Directory được truyền qua CLI arguments hoặc app config.
- Container service account home khác user terminal.

### Hệ quả

Cùng một executable có thể đọc **config file khác** khi home/config root khác. Một service chạy dưới account riêng thường không nên dựa vào dotfiles cá nhân.

Không đặt toàn bộ ứng dụng production config ở `~/.bashrc`; dùng config path quản lý bởi deployment và quyền truy cập tương ứng.

## 22. `PATH` không giống interpreter hoặc package search path

Ngay cả khi `PATH` đã được sửa, Python có thể vẫn lỗi import vì package nằm trong một environment khác.

| Khái niệm | Vai trò |
| --- | --- |
| `PATH` | Tìm **executable** theo các rules của process/OS/tool. |
| `PYTHONPATH`, `sys.path` | Python module import lookup, cùng installation/site-packages. |
| `VIRTUAL_ENV` | Thường mô tả venv activation, không phải cơ chế Python tự chuyển interpreter. |
| `JAVA_HOME` | Convention của nhiều Java tools; JVM cụ thể có thể do SDK/wrapper chọn. |
| `NODE_PATH` | Một cơ chế Node module lookup đặc thù, không thay mọi rules của `node_modules`. |
| `CLASSPATH`/classpath args | Java class resolution, khác với PATH. |
| `LD_LIBRARY_PATH`/platform loader config | Native library loading; có rủi ro bảo mật và policy riêng. |

**“Command not found”, “module not found” và “library load failed” là ba nhóm lỗi khác nhau.**

## 23. Python: kiểm interpreter và package context tại nơi lỗi

Dùng đoạn **đọc-only** trong đúng Run/Debug hoặc service process đang chẩn đoán:

```python
import os
import sys

print("python executable:", sys.executable)
print("python version:", sys.version.split()[0])
print("cwd:", os.getcwd())
print("sys.prefix:", sys.prefix)
print("base prefix:", sys.base_prefix)
print("sys.path entries:", len(sys.path))
print("PATH configured:", bool(os.environ.get("PATH")))
```

### Không cần dump environment

- `sys.executable` cho biết executable Python của process.
- `sys.prefix != sys.base_prefix` thường hữu ích để nhận biết venv.
- `sys.path` có thể phụ thuộc launcher, `-m`, cwd và site customization; chỉ in số lượng trong log chung, kiểm cụ thể ở môi trường được bảo vệ.
- Một interpreter đúng version vẫn có thể thiếu package.
- PATH đúng không chứng minh Python đang dùng package đúng.

Nếu cần chẩn đoán package cụ thể, dùng `importlib.util.find_spec()` hoặc metadata API phù hợp trong **chính interpreter bị lỗi**, không chạy `pip` bằng một Python khác.

## 24. `pip` và `python -m pip` có thể khác nhau

Trong terminal:

```sh
python3 -m pip --version
```

giúp gắn `pip` với `python3` đang được chọn. Gọi `pip` trực tiếp có thể dùng một executable từ venv hoặc một installation khác.

### Khi IDE báo thiếu package

1. Xác định `sys.executable` của IDE Run/Debug.
2. Kiểm package trong đúng interpreter.
3. Đối chiếu project lockfile/dependency management và venv.
4. Không cài package toàn hệ thống chỉ để làm lỗi biến mất.
5. Nếu IDE dùng remote/container interpreter, cài/test dependency trong **môi trường đó**, theo quy trình dự án.
6. Chạy lại đúng Run/Debug action thay vì chỉ kiểm một terminal mới.

**Python interpreter identity quan trọng hơn một dòng `pip list` không rõ nguồn.**

## 25. Venv, Conda và version managers thay đổi từng process

Các công cụ như venv, Conda, pyenv, asdf, mise, nvm, Volta, SDKMAN! có cách quản lý toolchains riêng. Một số sửa `PATH` trong shell, một số dùng shim, một số cấu hình trực tiếp executable hoặc project file.

### Tình huống thường gặp

```text
Terminal startup:
  nvm hook → node v22
IDE Run:
  node path cố định → node v20
Service:
  PATH tối thiểu → không có node
```

Cùng `node --version` gõ trong terminal **không chứng minh** version mà Run/Service chọn.

### Chẩn đoán theo thứ tự

1. Đo path executable/version trong đúng child process.
2. Đo PATH **được phép ghi log dưới dạng đã rút gọn**.
3. Xác định shim/version-manager initialization nằm ở đâu.
4. Đối chiếu project-level toolchain declaration.
5. Pin interpreter/runtime hoặc cấu hình environment trong launcher chính thức.
6. Kiểm tra process lâu sống có đang dùng version cũ.
7. Chạy test bằng chính đường khởi động bị lỗi.

Không “sửa” bằng cách source profile người dùng trong mỗi process nếu profile chứa interactive setup và code có side effects.

## 26. Node.js: runtime và package resolution

Trong chính Node process bị lỗi:

```javascript
const process = require("node:process");

console.log({
  executable: process.execPath,
  nodeVersion: process.version,
  cwd: process.cwd(),
  platform: process.platform,
  pathConfigured: Boolean(process.env.PATH)
});
```

### Phân tích

- `process.execPath` xác định binary Node đang chạy.
- `process.version` là runtime version, khác package manager version.
- `process.cwd()` ảnh hưởng đọc file tương đối và một số workflows.
- Node module resolution không chỉ dựa vào PATH; `node_modules`, package exports, ESM/CJS, working tree và bundler đều có thể ảnh hưởng.
- Package script có thể thêm `node_modules/.bin` vào PATH **cho subprocess**, khác terminal thông thường.
- Một tool gọi qua npm/pnpm/yarn script có môi trường được package manager điều chỉnh.

Đừng kết luận “Node đã cài” từ `node -v` trong terminal khi lỗi thực xảy ra ở một debug adapter hoặc child process khác.

## 27. Java, Gradle, Maven và daemon chạy lâu

Java workflows có thể chọn JDK theo:

- `JAVA_HOME`/PATH.
- Project SDK trong IDE.
- Build tool configuration.
- Toolchains do Gradle/Maven hoặc wrapper quản lý.
- Runtime riêng của IDE.
- Gradle daemon/build server đã được khởi động trước.

### Một kết quả có vẻ nghịch lý

```text
Terminal: java -version → JDK 21
IDE:      project SDK → JDK 17
Build:    Gradle toolchain → compiler JDK khác runtime daemon
```

**Compiler/toolchain JDK không nhất thiết trùng JDK chạy IDE hoặc Gradle daemon.**

### Khi chẩn đoán

Đọc cấu hình toolchain chính thức, xác định JVM đang chạy tiến trình bị lỗi, kiểm log của build/daemon và test bằng đúng build launcher. Nếu cần restart daemon, phải tuân policy và không tự dừng job sản xuất; trước tiên thu bằng chứng trạng thái/phiên bản.

## 28. Shell startup và script wrapper có thể thay executable

Một script `run.sh` có thể chứa:

```sh
#!/bin/sh

cd /opt/myapp || exit 1
exec /opt/myapp/bin/app --config /opt/myapp/config.json
```

Điểm tốt là nó chọn **cwd và executable rõ**. Nhưng vẫn còn các yêu cầu:

- `/opt/myapp` thực tồn tại và có quyền.
- Executable đúng version/architecture.
- Config file đúng quyền và format.
- Shell syntax tương thích `/bin/sh`.
- Args không được ghép thành string để `eval`.
- Environment/secrets được cấp từ service/launcher theo policy.

**Wrapper dùng để chuẩn hóa contract**, không phải nơi tự động source mọi file profile của operator.

## 29. Linux `systemd`: service không phải terminal đăng nhập

Một system service do `systemd` quản lý thường **không chạy qua interactive Bash** chỉ vì user quản trị đã SSH vào máy với Bash.

Các cấu hình thường liên quan:

```ini
[Service]
User=appuser
WorkingDirectory=/opt/myapp
Environment=APP_MODE=production
ExecStart=/opt/myapp/bin/app
```

**Đây là ví dụ minh họa nội dung unit, không phải yêu cầu tạo/sửa unit.**

### Các quyết định của systemd

- Cách chọn executable và arguments theo `ExecStart=` semantics của systemd; **không phải shell source tùy ý**.
- Identity từ `User=`/`Group=` và sandbox settings.
- Working directory từ `WorkingDirectory=` nếu cấu hình.
- Environment do manager/unit cung cấp, với các cơ chế như `Environment=`/`EnvironmentFile=` theo policy.
- `PATH` của terminal SSH không tự được service nhận.
- Unit isolation có thể giới hạn filesystem/network/capabilities.
- Service start time có thể trước phiên login của operator.

Đừng sửa `.bashrc` rồi mong service nhận một version manager tự động.

## 30. `ExecStart=` không tự là `bash -c`

Một lỗi phổ biến khi viết unit:

```ini
ExecStart=python app.py > output.log 2>&1
```

Trong service unit, cú pháp `ExecStart=` không đơn giản là câu lệnh đã được một shell tương tác phân tích. Shell redirections, pipelines, variables và quoting phải tuân **systemd exec syntax**, khác với Bash.

### Cách giải quyết

- Chọn executable được chỉ rõ và dùng logging mechanism của service manager khi phù hợp.
- Nếu thực sự cần shell logic, dùng script tin cậy có shebang rõ hoặc gọi shell một cách chủ đích.
- Không đưa dữ liệu tùy ý vào `sh -c` qua string interpolation.
- Không trông chờ aliases/functions từ `.bashrc`.
- Nếu binary được tìm qua search path, nắm đúng systemd version/manager environment; dùng absolute executable path khi cần kiểm soát.
- Kiểm chính xác unit đang áp dụng, không chỉ bản file bạn vừa sửa.

**Một unit đúng không nhất thiết giống lệnh copy-paste trong terminal.**

## 31. `WorkingDirectory=`: xử lý relative paths tại nguồn

Nếu service app mở:

```text
./config/settings.json
```

nó cần biết **cwd nào**. Trong terminal, operator có thể đang ở project root; service có cwd khác nếu không đặt rõ.

### Hướng tốt

- Đặt `WorkingDirectory=` theo deployment contract.
- Hoặc dùng absolute config path, được truyền qua command args/config.
- Đảm bảo service account có quyền vào directory và đọc file.
- Tránh cố `cd` trong shell startup file mà service không hề đọc.
- Không mặc định directory của executable là cwd.
- Nếu service bị sandbox/chroot/namespace, xem mapping path thực.

Trong nhiều hệ thống service manager, cwd không phải project root trừ khi bạn cấu hình hoặc app tự đặt nó.

## 32. `Environment=` và `EnvironmentFile=`: cấu hình cho đúng manager

`systemd` hỗ trợ nhiều cách gán environment cho service, ví dụ minh họa:

```ini
[Service]
Environment=APP_MODE=production
EnvironmentFile=/etc/myapp/runtime.env
ExecStart=/opt/myapp/bin/app
```

### Cần biết

- File `EnvironmentFile=` **không mặc nhiên dùng cú pháp Bash đầy đủ**; không source trực tiếp nó từ shell rồi kỳ vọng parsing giống nhau.
- Cấu hình unit và môi trường của service manager có precedence/escaping/variable rules riêng theo `systemd.exec`.
- Service có thể nhận thêm environment qua manager, unit drop-ins hoặc tool deployment.
- Secret trong unit properties/environment có thể lộ qua interfaces/logs/process inspection; **không nên dùng environment làm nơi giữ mọi loại credential nhạy cảm**.
- Đối với secrets, ưu tiên credential/secret mechanisms đã được tổ chức phê duyệt, ví dụ systemd credentials ở target hỗ trợ.
- Cần xác minh **giá trị hiệu lực của process** bằng log chẩn đoán tối thiểu, không dump mọi biến.

Không sửa `/etc` hoặc unit production trong các lab của bài học.

## 33. Cập nhật unit không cập nhật process cũ

Một quy trình thay service config có thể yêu cầu:

1. Cập nhật unit/drop-in hoặc deployment config theo thay đổi được duyệt.
2. Đảm bảo manager reload unit definitions khi cần (thường `daemon-reload` ở systemd).
3. Start/restart/recreate đúng service theo kế hoạch để có **process mới**.
4. Xác minh process mới nhận environment và executable đúng.
5. Kiểm log, health và hậu điều kiện.

### Điều không nên làm

- Thay `Environment=` rồi kết luận process đang chạy đã tự cập nhật.
- Chạy `systemctl restart` trên production chỉ để “xem còn lỗi không” khi chưa có quyền, kế hoạch và rollback.
- Coi `daemon-reload` tương đương restart running service.
- Bỏ qua unit drop-ins và generated units.
- Sửa profile operator thay cho unit config.

**Process environment snapshot giải thích vì sao thay settings không lập tức hiện trong service đang chạy.**

## 34. System unit và `systemd --user` là hai context khác

`systemd` có thể quản lý **system services** và **user services**. Các manager này có lifecycle, permissions và environment khác nhau.

Một user service không tự nhận mọi shell variable từ terminal bạn mới mở, kể cả khi cùng user account.

### Những câu hỏi cần xác định

- Unit đang thuộc **system manager hay user manager**?
- User manager khởi động khi nào và nhận môi trường từ đâu?
- Có session login/DBus environment forwarding được cấu hình không?
- `PATH`, `HOME`, `XDG_RUNTIME_DIR` và working directory lấy từ đâu?
- Unit có chạy trong linger/session conditions khác không?
- Sandbox/restrictions của manager có đang chặn resource không?

Không chạy một lệnh “import environment” đại trà cho user manager để sửa một biến mà chưa đánh giá secret exposure và tác động lên những user services khác.

## 35. Đọc trạng thái service mà không thay cấu hình

Trên máy Linux được phép quản trị, một số lệnh **chỉ quan sát**:

```sh
systemctl status --no-pager myapp.service
systemctl cat myapp.service
systemctl show myapp.service -p User -p Group -p WorkingDirectory -p ExecStart
```

### Giới hạn

- `myapp.service` là placeholder, không phải một service đã xác minh có trên máy.
- Quyền xem thông tin tùy policy/host.
- `systemctl cat` phản ánh unit files/drop-ins; một số property hiệu lực còn phụ thuộc manager/runtime.
- `systemctl show` không chứng minh đầy đủ environment của process và có thể chứa thông tin nhạy cảm nếu truy vấn quá rộng.
- Với `systemctl --user`, cần trỏ đúng user manager và session.
- Tham số `-p Environment` hoặc dump toàn unit đôi khi chứa secrets — tránh dán thẳng vào ticket/chat.
- Những lệnh này **không restart**, nhưng không được sử dụng trên host không có quyền.

Nếu chưa có quyền/host thật, đọc mẫu cấu hình trong bài là đủ để phân tích.

## 36. `journalctl` hữu ích nhưng log không phải bằng chứng env đầy đủ

Một lệnh quan sát trên máy được cấp quyền:

```sh
journalctl -u myapp.service --since '30 minutes ago' --no-pager
```

Có thể giúp phát hiện:

- Executable không tồn tại.
- Permission denied.
- Invalid working directory.
- Environment/config missing.
- Service exit status và restart loop.
- Port conflict hoặc network issues.

### Thận trọng

- Log có thể chứa secrets, paths và stack traces nhạy cảm.
- “Command not found” có thể đến từ script wrapper, không phải systemd trực tiếp.
- Thời điểm service thất bại có thể **trước** khi bạn thay config.
- Trong một restart loop, có thể có nhiều process với environments khác nhau.
- Chỉ có một dòng lỗi chưa chứng minh root cause.

Tương quan **timestamp, process ID, unit version và deployment revision** giúp tránh so nhầm môi trường của các lần chạy khác nhau.

## 37. macOS: GUI app và shell login đi qua hai hệ startup

Trên macOS, ứng dụng mở từ Dock/Finder thường được tạo trong GUI/login-session environment thông qua cơ chế launch services/`launchd`, **không phải một shell đang chạy `.zprofile` hoặc `.zshrc`**.

Một terminal macOS có thể khởi chạy Zsh login/interactive theo cấu hình ứng dụng terminal; sau đó `path_helper`, `.zprofile` và `.zshrc` có thể thay PATH.

### Hiện tượng

```text
Terminal:
  /opt/homebrew/bin:/usr/bin:...
IDE from Dock:
  environment được GUI launcher cung cấp, có thể khác
```

Nếu IDE Run không thấy `python3`, `java`, `node` hoặc tool cài ở Homebrew, hãy kiểm executable/run config và GUI launch context. Đừng lập tức chỉnh mọi profile file.

### Không suy quá mức

Các terminal apps, IDE versions và cơ chế shell environment loading có thể khác; **đo trên process bị lỗi** và xem tài liệu sản phẩm hiện hành.

## 38. `launchd` và environment không nên bị sửa tùy tiện

macOS có `LaunchAgents` và `LaunchDaemons` với context và policies khác. Một job do `launchd` chạy có thể không nhận shell login dotfiles.

### Phải phân biệt

- GUI app của user.
- LaunchAgent gắn với user/session.
- LaunchDaemon cấp hệ thống.
- Terminal shell của người vận hành.
- Process con do một app tự tạo.

`launchctl` có các lệnh làm việc với environment/manager, nhưng **đừng dùng `launchctl setenv` đại trà chỉ để sửa một app** nếu chưa hiểu scope, phiên đang chạy và ảnh hưởng bảo mật.

Cách bền vững là cấu hình environment/executable trong **job definition/launcher chính thức**, xác minh account, cwd và secrets, rồi chạy lại theo change process được cấp quyền.

## 39. Windows environment: Process, User, Machine

Windows có các nguồn cấu hình environment ở những scope khác nhau:

| Scope | Ý nghĩa thường gặp | Điều không được suy |
| --- | --- | --- |
| **Process** | Environment block của process hiện tại. | Không phải persistent cho mọi future processes. |
| **User** | Cấu hình persistent cho một user theo cơ chế Windows. | Không lập tức cập nhật tất cả processes đã chạy. |
| **Machine** | Cấu hình persistent ở cấp máy, thường cần quyền quản trị. | Không tự làm mọi service hiện nhận ngay. |

Trong PowerShell:

```powershell
$env:APP_MODE
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

### Cảnh báo

Các lệnh trên chỉ nên dùng cho **tên biến không nhạy cảm**. Giá trị User/Machine có thể chứa thông tin nội bộ; không dump toàn bộ registry environment trong ticket. Process env có thể bị launcher hoặc ứng dụng ghi đè theo session.

## 40. PowerShell `$env:` thay đổi trong process hiện tại

Một ví dụ vô hại:

```powershell
$env:LAB_PROFILE = 'from-this-process'
Write-Output $env:LAB_PROFILE
```

Giá trị này có thể được child process kế thừa khi được tạo theo API mặc định, nhưng:

- Không tự đổi User/Machine persistent environment.
- Không cập nhật IDE/service đã chạy trong process khác.
- Child launcher có thể override/filter environment.
- Nếu PS profile chạy trong một PowerShell **khác**, không cập nhật PowerShell hiện tại.
- Service thường chạy dưới identity khác.

**Chỉnh `$env:PATH` trong một terminal chỉ sửa phiên terminal/child của nó**, không phải toàn bộ Windows.

## 41. `setx` không phải lệnh cập nhật process hiện tại

Trên Windows, `setx` thường ghi persistent environment settings cho processes **được khởi động sau đó**, không tự sửa environment block của shell hiện tại.

### Rủi ro

- Người dùng tưởng PATH đã thay ngay trong terminal hiện tại.
- Nó có thể thay/ghi đè giá trị User/Machine không mong muốn.
- Có khác biệt về mở rộng biến/giới hạn giữa phiên bản công cụ.
- PATH dài hoặc có cấu trúc phức tạp có thể bị hỏng nếu thao tác sai.
- Service/IDE mở từ trước vẫn giữ environment cũ.
- Một service account có environment riêng không liên quan user vừa gọi `setx`.

**Không dùng `setx PATH ...` như lab chẩn đoán.** Hãy quan sát scopes và sửa nguồn cấu hình được quản lý khi thật sự cần.

## 42. Windows IDE mở từ Explorer và PATH cũ

Một ví dụ:

```text
08:00 Explorer/IDE started with PATH old
09:00 User changes PATH in Settings
09:05 Existing IDE Run still uses old inherited PATH
09:10 New terminal may have newer environment
```

Đây là một mô hình khả dĩ, không phải bảo đảm mọi Windows session hoặc launcher update giống nhau. Notifications, Explorer environment refresh và app lifecycle có thể ảnh hưởng.

### Cách xác nhận

- Đo PATH/executable **trong Run process của IDE**.
- Xem IDE đã tồn tại trước thay đổi hay chưa.
- Có single-instance process tái sử dụng không?
- Có Run configuration override PATH không?
- Có project interpreter được pin không?
- Khi quyết định restart IDE theo policy, so lại phiên **mới thật sự**.

Không suy từ cửa sổ IDE vừa xuất hiện rằng app process cũng vừa được tạo.

## 43. Windows Service: account và launch context riêng

Windows Service Control Manager khởi chạy service theo cấu hình service, thường dưới identity như LocalSystem, NetworkService hoặc service account chuyên dụng tùy thiết kế.

### Những khác biệt phổ biến

- Account không phải interactive user.
- User profile/home/config files khác.
- PATH và environment khác.
- Working directory có thể không phải directory chứa `.exe` (một số chương trình gặp `System32`; không suy như mặc định tuyệt đối).
- Network drives mapped trong desktop session có thể không tồn tại trong service session.
- Credential access và filesystem ACL khác.
- UI/interactive prompts có thể bị ngăn.
- Binary architecture và DLL search có thể khác.

**Sửa User PATH của người đăng nhập không chứng minh Windows service nhận PATH đó.**

## 44. Windows Task Scheduler: `Start in`, identity và session

Scheduled Task có những tham số như:

```text
Program/script
Add arguments
Start in (optional)
Run as account / logon conditions
Triggers
Conditions
Settings / retries
```

### Lỗi thường gặp

- `Start in` rỗng, script đọc `.\config.json` từ cwd bất ngờ.
- Tác vụ chạy dưới account khác, thiếu quyền file hoặc network.
- Task chạy khi user chưa đăng nhập, không có interactive desktop/TTY.
- Environment từ terminal user không được kế thừa.
- Executable được chỉ định qua PATH, nhưng task không thấy PATH đó.
- Arguments chứa spaces/quotes bị parser của launcher xử lý khác.
- Script xuất status 0 dù child command fail do batch/PowerShell wrapper.

### Hướng khắc phục

Dùng absolute paths, xác định working directory, account và env ở chính task/launcher, rồi chạy test an toàn bằng chính Scheduled Task context. Không dùng desktop-only mapped drive làm dependency nếu service context không có nó.

## 45. PowerShell profiles: không phải startup file cho mọi executable

PowerShell có nhiều profile paths, có thể kiểm:

```powershell
$PROFILE
$PROFILE | Get-Member -MemberType NoteProperty
```

Profiles phân biệt current user/all users, current host/all hosts tùy PowerShell edition và host.

### Đừng suy

- Một `pwsh` được gọi với `-NoProfile` đọc profile.
- Một native process do IDE spawn trực tiếp sẽ đọc PowerShell profile.
- Windows PowerShell 5.1 và PowerShell 7+ có cùng profile files.
- Terminal host và VS Code PowerShell host profile giống nhau.
- Một script noninteractive tự nhận aliases/functions chỉ vì profile chạy trong terminal trước đó.

Đo đúng **host, edition, flags và launcher**. Profile có thể chạy code tùy ý; không source một profile không tin cậy để sửa environment của service.

## 46. CMD `AutoRun`, `%VAR%` và `setlocal`

CMD có thể dùng `AutoRun` settings trong registry khi được khởi chạy theo cách cho phép; `cmd /d` có thể tắt AutoRun processing theo contract CMD.

### Hệ quả

- Một CMD interactive có environment đã được AutoRun sửa.
- Batch được một app gọi qua CMD với flags khác có thể không thấy thay đổi đó.
- `%PATH%` mở rộng ở CMD local trước khi child executable chạy.
- `setlocal`/`endlocal` giới hạn thay đổi environment trong batch scope.
- `call` có thể gây thêm lượt parse/expansion.
- `where.exe` là utility tìm trên PATH, còn `where` trong PowerShell có thể là alias `Where-Object`.

Không dùng raw CMD strings động để “fix” path có quotes/ampersands. Dùng direct process API hoặc launcher có args tách rời khi có thể.

## 47. Docker: host terminal không phải environment của container

Một Docker container có:

- Environment từ image và container creation configuration.
- `WORKDIR`/entrypoint/command riêng.
- UID/GID hoặc Windows container identity.
- Volumes/mounts và filesystem namespace.
- PATH/binaries/installed tools trong image.
- Networking/certificates/timezone settings khác host.
- Runtime overrides từ Compose/orchestrator.

### Ví dụ về nhầm lẫn

```text
Host:
  NODE_ENV=development
  node installed via nvm

Container:
  image node:... with own PATH
  NODE_ENV only present if passed through intended mechanism
```

Gán `NODE_ENV` trong host shell không bảo đảm container đã chạy nhận giá trị, đặc biệt khi container không được recreate. **Probe phải chạy trong container process** và xét Docker/Compose config đúng phiên bản.

## 48. Docker Compose `.env` khác `env_file` và `environment`

Trong các workflows Compose, `.env` thường tham gia **variable interpolation của Compose configuration**, còn `env_file`/`environment` liên quan container environment theo rules và precedence của Compose.

### Điều cần nhớ

- `.env` cạnh compose file không có nghĩa mọi biến tự xuất hiện trong app process.
- Values có thể bị override bởi Compose/service/CLI/environment.
- Thay một file `.env` không tự thay environment của container đã chạy.
- Container entrypoint/wrapper có thể tự thêm/sửa env.
- Secrets không nên được in nguyên vào debug logs.
- Nếu env cần được triển khai lại, thực hiện change theo policy và xác minh process mới.

**Đừng source một file Compose `.env` như Bash source** rồi kết luận hai parser tương đương; syntax, quoting và interpolation rules có thể khác.

## 49. Kubernetes: Pod environment là một khởi tạo có cấu hình

Trong Kubernetes, process container có thể nhận env từ Pod spec, ConfigMap/Secret references hoặc mechanisms khác, tùy setup.

### Một số khác biệt

- `env`/`envFrom` được xử lý khi Pod/container được tạo theo rules của platform.
- Việc thay ConfigMap/Secret không tự cập nhật tất cả environment variables của container đã chạy.
- Mounted configuration files có thể có cơ chế cập nhật khác env vars, với eventual timing/giới hạn.
- `command`/`args`, workingDir, serviceAccount và securityContext quyết định context.
- `kubectl exec` tạo một process mới trong container, không tự chứng minh toàn bộ runtime state của process PID 1.
- Shell có thể không được cài trong image.
- Pod lifecycle và rollout phải được kiểm đúng version/deployment controller.

Dùng health/probe đã được thiết kế trong app và kiểm deployment metadata; không dump all secrets của Pod trong ticket.

## 50. SSH interactive login khác remote command

Ví dụ:

```sh
ssh lab-host
```

và:

```sh
ssh lab-host 'command'
```

có thể dùng shell startup mode khác, environment khác, TTY khác và command parser khác.

### Một tình huống

- Đăng nhập SSH tương tác rồi `which python` thấy version từ profile.
- Chạy `ssh lab-host 'python --version'` báo command not found.
- Remote command noninteractive không nạp cùng profile hoặc PATH.
- SSH server có policy environment forwarding/forced command.
- Remote account có working directory và permissions riêng.

**Không copy PATH từ local sang remote command string tùy tiện.** Chẩn đoán shell/identity/context ở remote invocation thật, hoặc cấu hình ứng dụng/remote service đúng theo policy.

## 51. CI runners: job shell không nhất thiết là terminal bạn dùng

Một pipeline CI có thể:

- Gọi Bash với `--noprofile --norc` hoặc `/bin/sh` theo image/runner.
- Chạy các step trong process, container hoặc session riêng.
- Thêm tool cache và setup action vào PATH ở từng step.
- Có working directory khác terminal của developer.
- Inject environment/secret bằng CI engine, không qua `.bashrc`.
- Chạy dưới service account với permissions giới hạn.
- Không có terminal/interactive prompt.
- Có build daemon hoặc cache từ execution trước.

### Tình huống

Step 1:

```sh
export APP_MODE=test
```

Step 2 trong **process riêng**:

```sh
printf '%s\n' "${APP_MODE-<unset>}"
```

Không có bảo đảm biến được truyền sang step 2 nếu runner không có cơ chế truyền state chính thức. Các CI systems định nghĩa scopes và files/output contracts khác nhau.

**Sửa đúng:** cấu hình job/step environment và toolchain qua tính năng CI được hỗ trợ, không source profile và không ghi secret ra stdout.

## 52. Remote IDE, WSL và development containers

Một IDE trên Windows có thể chạy extension server hoặc debugger trên Linux trong WSL, SSH host hoặc dev container:

```text
IDE UI trên host
    └── Remote extension server trong container
         ├── terminal shell
         ├── language server
         ├── debugger
         └── background tools
```

Các process remote dùng filesystem, PATH, working directory và user khác UI host. Một path `C:\Users\...` không tự là `/workspace/...`; volume mapping cần được quy định.

### Hỏi trước khi sửa

- Process thật chạy trên host, container hay SSH server?
- Interpreter được chọn trong namespace nào?
- Project/config được mount vào đâu?
- Quyền đọc file ở remote account có đúng không?
- IDE terminal và Run có cùng remote extension process không?
- Có single-instance extension server/daemon còn giữ environment cũ không?

**Đừng chỉnh `.bashrc` của host khi lỗi thực nằm trong container.**

## 53. Command lookup và nhiều bản executable

Bash/POSIX shell:

```sh
command -v python3
command -v node
```

Bash có thể xem nhiều candidates:

```bash
type -a python3
type -a node
```

PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

### Giới hạn

- `command -v` có thể trả alias/function/builtin, không chỉ binary.
- `type -a` là Bash-specific, không phải portable sh requirement.
- `Get-Command` có PowerShell precedence và scope riêng.
- Trên PowerShell, `where` có thể là alias `Where-Object`; `where.exe` là tool khác.
- Có nhiều phiên bản không nhất thiết là lỗi; **đúng executable được process B chọn** mới quan trọng.
- Một path được tìm thấy không chứng minh binary đáng tin hoặc chạy được.

Không xóa tool/version khác chỉ vì thấy trùng tên.

## 54. Thu “dấu vân tay” tối thiểu

| Trường cần đo | Công dụng | Cách báo cáo |
| --- | --- | --- |
| Process role, PID, timestamp | Gắn log đúng lần chạy. | Theo policy. |
| Launcher/parent type | Tìm nguồn inheritance. | Không in raw command args chứa secret. |
| Runtime executable | Phát hiện chọn nhầm binary. | Path redact nếu nhạy cảm. |
| Runtime version | Phát hiện lệch toolchain. | Version hoặc build ID. |
| Working directory | Giải thích relative paths. | Redact project path khi cần. |
| Identity class | Phân biệt user/service account. | Không đăng raw user IDs công khai. |
| PATH resolution | Giải thích tìm lệnh. | Chỉ báo tool selected, không dump PATH. |
| Env keys liên quan | Phân biệt set/unset. | Redact values. |
| TTY/stdin | Giải thích prompt/interactive failure. | Boolean. |
| Exit status + error class | Phân loại nguyên nhân. | Giữ thông tin đã scrub. |
| Container/host/deployment | Tìm namespace/phiên bản. | ID rút gọn. |

**Tránh dump toàn bộ `env`, `printenv`, `set`, `ps eww` hoặc `Get-ChildItem Env:` vào issue.** Chúng có thể lộ token, credentials, database URLs và private paths.

## 55. Probe POSIX sh chỉ đọc và không lộ env value

Nếu được chạy trong chính launcher đang lỗi:

```sh
#!/bin/sh

printf 'shell flags: <%s>\n' "$-"
printf 'cwd available: '

if pwd >/dev/null 2>&1; then
    printf 'yes\n'
else
    printf 'no\n'
fi

if [ "${HOME+x}" = x ]; then
    printf 'HOME defined: yes\n'
else
    printf 'HOME defined: no\n'
fi

for tool in python3 java node; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf '%s resolves: yes\n' "$tool"
    else
        printf '%s resolves: no\n' "$tool"
    fi
done
```

### Cách dùng đúng

- Đo **process chạy probe**, không tự suy môi trường process khác.
- `command -v` không xác minh version, executable integrity hoặc permissions.
- `HOME` defined không bảo đảm thư mục có thật.
- Các lệnh dùng đúng shell dialect POSIX trong target.
- Nếu cần exact interpreter, log nó từ **ứng dụng** hoặc child được spawn.
- Không sửa config hoặc service để chạy probe nếu chưa có quyền.

## 56. Probe PowerShell hạn chế tiết lộ

Chạy trong đúng PowerShell session cần chẩn đoán:

```powershell
$python = Get-Command python -ErrorAction SilentlyContinue

[pscustomobject]@{
    PID             = $PID
    PSVersion       = $PSVersionTable.PSVersion.ToString()
    PSEdition       = $PSVersionTable.PSEdition
    PythonFound     = $null -ne $python
    JavaHomeDefined = -not [string]::IsNullOrEmpty($env:JAVA_HOME)
    PathDefined     = -not [string]::IsNullOrEmpty($env:PATH)
}
```

### Giới hạn

- Đo PowerShell, **không** đo native process IDE đã spawn trực tiếp.
- `$PID` không tự cho biết parent process.
- Biến định nghĩa không chứng minh path hữu hiệu.
- Host profile, edition, module và policies có thể khác.
- Không in `JAVA_HOME`/`PATH`/credential variables thô lên log công khai.

Nếu Run process là Python/Node, dùng runtime API trong process đó sẽ trực tiếp hơn.

## 57. So sánh A và B theo giả thuyết

Gọi **A = terminal thành công**, **B = IDE Run hoặc service thất bại**:

1. Gắn timestamp và deployment revision.
2. Xác định exact entrypoint/launcher của A và B.
3. So interpreter path/version.
4. So cwd và cách resolve relative config.
5. So 2–3 env keys thực sự liên quan, chỉ báo set/unset nếu nhạy cảm.
6. So user/permissions và sandbox/container identity.
7. So stdin/TTY nếu tool cần interactive input.
8. So exit code, stderr loại lỗi và output có cấu trúc.
9. Đề xuất **một** thay đổi ở đúng nguồn config.
10. Chạy lại **B**, không chỉ A; thu evidence kiểm hồi quy.

Nếu PATH A dài hơn B, **chưa thể kết luận** PATH là root cause; executable selection hay permission mới phải được kiểm.

## 58. Secret trong environment và log

Các nhóm biến có thể nhạy cảm:

```text
TOKEN / SECRET / PASSWORD / *_KEY
AWS-related, Azure-related, cloud service credentials
HTTP_PROXY, HTTPS_PROXY (có thể chứa account trong URL)
DATABASE_URL / REDIS_URL
SSH_AUTH_SOCK / credential helper configuration
CI provider tokens và service-specific credentials
```

Đây chỉ là ví dụ, không phải toàn bộ secret names.

### Báo cáo an toàn

```text
DATABASE_URL: set (redacted)
HTTP_PROXY: set/unset
APP_CONFIG_PATH: set, resolved in approved workspace
JAVA_HOME: set; executable selection checked separately
```

Nếu terminal có secret nhưng service không có, hướng sửa là **secret provider/identity cho service** theo policy. Không copy secret từ terminal sang `.bashrc`, unit file, Run configuration được commit hoặc chat log.

## 59. Phân loại lỗi theo lớp

| Triệu chứng | Nhóm khả dĩ | Cần đo ở B |
| --- | --- | --- |
| `command not found` | PATH/executable/launcher. | Resolved executable và shell. |
| `No such file or directory` | Cwd, shebang interpreter, loader, path. | Absolute path và dependencies. |
| `ModuleNotFoundError` | Python version/venv/imports. | `sys.executable`, `sys.prefix`, package metadata. |
| `ClassNotFoundException` | Java classpath/artifact. | JVM và classpath thật. |
| `UnsupportedClassVersionError` | Java class/runtime mismatch. | JVM version và target bytecode. |
| `ERR_MODULE_NOT_FOUND` | Node resolution/project layout. | `process.execPath`, cwd, dependencies. |
| `Permission denied` | Identity/ACL/sandbox. | Account, path permissions, mount. |
| `Connection refused` | Network/server endpoint. | Address và namespace thật. |
| `certificate verify failed` | Trust store/CA/proxy/time. | TLS setup của runtime B. |
| `not a TTY` | Noninteractive stdin. | TTY/input contract. |
| Config file missing | Relative path/cwd/config selection. | Config path resolved. |
| Chỉ lỗi khi đăng nhập khác | Shell profiles/session lifecycle. | Shell mode + parent chain. |
| Hết lỗi sau khi restart IDE | Process snapshot/daemon cache. | Creation time và instance identity. |
| Chỉ lỗi trong container | Image/userland/mount. | Probe trong container. |

Một dòng stderr không tự chứng minh root cause. So với actual launcher, môi trường và timestamp.

## 60. Không tìm thấy executable khác không chạy được

Trên nhiều POSIX shells, status `127` thường gắn với command không tìm thấy, còn `126` thường chỉ command được tìm nhưng không thể chạy. Wrappers/runtime/Windows có codes khác; không xem số là chứng cứ độc lập.

### Kiểm tiếp

- Exe path có thực không?
- Đúng architecture/loader/shared libraries không?
- Script shebang interpreter có tồn tại không?
- Path có executable permission/sandbox restriction không?
- PATH trỏ tới symlink hỏng không?
- Mount có `noexec` không?
- Caller có truyền args sai không?

Một script tồn tại nhưng trỏ tới interpreter không có cũng có thể bị báo giống “file not found”.

## 61. Identity và quyền filesystem

Terminal developer có thể truy cập home, project, SSH agent, network mounts và credentials. Service account thường có permission chặt hơn.

**Kiểm tra đúng process:**

- UID/GID hoặc Windows account/token, privileges.
- Read/execute permissions của config và thư mục cha.
- Working directory tồn tại và accessible.
- Certificate store/secret provider theo identity.
- Network share, mount và sandbox.
- Quota, read-only filesystem, `noexec` flags.

**Không tự dùng `sudo`, `chmod 777`, thay ACL hoặc admin token** để làm test pass. Thiếu quyền phải sửa ở deployment authorization, không phải bỏ cơ chế bảo vệ.

## 62. TTY, stdin, stdout và prompts

Terminal có thể có TTY và người tương tác. Service/CI/IDE Run thường không giống vậy:

- Stdin đóng hoặc nhận EOF.
- Không có tty cho `stty`, password prompt hoặc text UI.
- Buffering khác khi stdout là pipe/log.
- ANSI escape sequences gây lỗi parser.
- Parent process kỳ vọng JSON thuần trên stdout.
- CLI đợi confirmation dẫn đến timeout.
- stdout/stderr được redirect hoặc merge khác.

POSIX test vô hại:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

**Fix:** dùng chế độ noninteractive, explicit input/timeouts, structured output và credentials từ policy. Không tự giả lập TTY để vượt yêu cầu authentication.

## 63. Locale, encoding và timezone

Các keys và settings quan trọng:

```text
LANG
LC_ALL
LC_CTYPE
TZ
application locale / encoding
filesystem encoding and normalization
```

Một app có thể khác behavior vì:

- Regex/collation/sort theo locale khác.
- Parse thời gian trong timezone khác.
- Text UTF-8 bị debug adapter giải mã sai.
- Script ghi file names chứa Unicode và filesystem semantics khác.
- Java/Python/Node áp default encoding riêng.
- `LC_ALL=C` làm text processing lệch nghiệp vụ đa ngôn ngữ.

Đặt locale cố định **theo yêu cầu nghiệp vụ** và test một input fixture biết trước; không ép `LC_ALL=C` mọi nơi chỉ để hiện tượng biến mất.

## 64. Proxy, TLS và credentials

Terminal gọi API thành công nhưng service thất bại có thể do:

- Proxy-related environment set/unset.
- TLS CA/trust store khác theo runtime.
- SSH agent/credential helper không có trong service session.
- VPN/proxy chỉ bật trong desktop session.
- DNS/network namespace của container khác.
- System clock/certificate validity.
- Endpoint URL lấy từ config khác.
- Firewall/sandbox hoặc identity restrictions.

`curl` thành công trong terminal không chứng minh Java HTTP client hoặc service container dùng cùng proxy/trust store.

**Không tắt TLS verification hoặc SSH host-key checking** để chữa môi trường sai. Cần tìm chính xác trust/credential source ở B.

## 65. File `.env` không tự trở thành process environment

Một file `project/.env` chỉ có tác dụng khi launcher/framework/app:

- Đọc nó theo config.
- Parse đúng dialect/escaping.
- Inject values vào process.
- Áp precedence so với environment sẵn có.

### Các bẫy

- Run cwd khác nên tìm `.env` ở nơi khác.
- Production mode không load `.env`.
- Compose `.env` chỉ phục vụ interpolation theo cơ chế riêng, không đồng nghĩa toàn bộ container env.
- Values bị override theo policy.
- File thay nhưng process cũ không reload.
- File chứa secrets bị in ra logs.

**Không `source` một `.env` chưa tin cậy**; việc source sẽ thực thi file như shell code.

## 66. Process lâu sống có thể giữ state cũ

Một IDE, build daemon, language server hay service có thể đã chạy trước khi operator cập nhật PATH/config.

```text
14:00 IDE started → PATH=old
14:30 operator updates profile
14:35 new terminal → PATH=new
14:40 existing IDE → PATH=old
```

Nhưng ngoài environment, process có thể cache imported modules, class loaders, DNS, connections, credentials hoặc config objects.

**Restart có thể giải quyết snapshot cũ, nhưng không chứng minh sửa đúng source-of-truth.** Trước khi restart service production cần permission, impact assessment và rollback plan.

## 67. Đo process lifecycle, không chỉ env

Các trường giúp phân biệt “environment cũ” với “app state cũ”:

- Process start time/PID.
- Parent/launcher identity.
- Executable build hash/version.
- Deployment revision.
- Config load timestamp.
- Toolchain cache/daemon creation.
- Credential expiration/refresh.
- Open files/mount namespace.
- Runtime current cwd nếu app thay đổi nó.

Cẩn thận với process introspection: command lines/environment của các process khác có thể chứa secret. Không thu dữ liệu rộng hơn nhu cầu, và không truy cập process không có quyền.

## 68. Minimal reproduction đúng entrypoint

Không sửa global configuration ngay. Bắt đầu với một phép thử **read-only**:

```text
runtime executable/version
cwd, user identity class
one relevant env key: set/unset
one expected executable: resolvable yes/no
one nonsecret config fixture: readable yes/no
exit code + error category
```

Chạy qua terminal A, IDE Run B, service/test runner C theo quyền và deployment process. So output cùng revision/timestamp, thay **một điều kiện** rồi chạy lại B.

Nếu service cần diagnostic code để log, triển khai theo change process và dọn debug output sau điều tra. Đừng sửa production hay mở remote sessions ngoài quyền chỉ để chứng minh giả thuyết.

## 69. Nơi sửa đúng theo loại nguyên nhân

| Nguyên nhân đã xác nhận | Sửa ở | Không sửa bừa ở |
| --- | --- | --- |
| IDE chọn sai Python. | Project interpreter/Run config. | Global system Python/PATH. |
| IDE Terminal khác Debug. | Debug adapter/launch env. | Chỉ terminal profile. |
| Service thiếu Java path. | Service manager/toolchain config. | `.bashrc` operator. |
| Service đọc config sai. | `WorkingDirectory`/absolute config. | Alias `cd` tương tác. |
| Windows Task thiếu share access. | Task account/credential/UNC path. | Mapped drive desktop user. |
| CI step mất biến. | CI environment/output mechanism. | `export` ở step không cùng process. |
| Container thiếu tool. | Container image/entrypoint. | Cài ở host. |
| SSH remote command thiếu PATH. | Remote noninteractive env/tool path. | Local PATH. |
| TLS error. | Process CA/proxy/identity policy. | Tắt verification. |
| App dùng version cũ. | Lifecycle/daemon/version-pinning. | Sửa một file profile không được đọc. |

**Đúng tầng** nghĩa là sửa ở nguồn mà process thật sẽ sử dụng khi khởi chạy.

## 70. Xác minh và rollback sau thay đổi

1. Ghi lại triệu chứng và phép đo xác nhận root cause.
2. Xác định owner/source-of-truth của cấu hình.
3. Đề xuất thay đổi nhỏ, không đổi nhiều tầng cùng lúc.
4. Xem ảnh hưởng đến các process khác cùng launcher/account.
5. Nếu service cần restart/rollout, có kế hoạch downtime và rollback.
6. Chạy lại **đúng Run/Debug/task/service/CI entrypoint** đã lỗi.
7. Xem exit status, stdout/stderr và hậu điều kiện.
8. Loại/redact debug logs nhạy cảm sau khi kết thúc.
9. Ghi runtime/tool versions và quyết định sửa.
10. Nếu lỗi vẫn còn, tiếp tục phép đo tầng kế tiếp.

**Terminal vẫn chạy được không phải acceptance test cho service.** Tiêu chí thành công nằm trong chính context từng thất bại.

## 71. Lab 1 — Process con nhận bản sao environment

Lab POSIX-like shell, không ghi file và không thay persistent settings:

```sh
(
    LAB_CHILD_ENV=alpha
    export LAB_CHILD_ENV

    sh -c 'printf "child 1: %s\n" "${LAB_CHILD_ENV-<unset>}"'

    LAB_CHILD_ENV=beta

    sh -c 'printf "child 2: %s\n" "${LAB_CHILD_ENV-<unset>}"'
)
```

### Dự đoán

- Child 1 in `alpha`.
- Child 2 in `beta`.
- Toàn bộ thay đổi `LAB_CHILD_ENV` được đặt trong subshell `(...)`; shell cha không bị đổi bởi bài lab.

### Điều chứng minh

Mỗi child được tạo **sau** khi parent đặt giá trị sẽ nhận environment tương ứng. Nó không làm một child đã chạy cập nhật lại environment khi parent thay biến về sau.

**Câu hỏi:** Nếu IDE đã khởi động trước khi sửa PATH, điều gì cần kiểm?

**Đáp án:** IDE process có thể giữ snapshot cũ. Cần xác minh parent/launcher, instance lifecycle và path trong Run/Debug child; chỉ mở terminal mới không đủ.

## 72. Lab 2 — Shell interactive hay noninteractive

Trên một terminal Bash được cấp quyền:

```bash
printf 'current flags: %s\n' "$-"

case $- in
    *i*) printf 'current shell interactive\n' ;;
    *)   printf 'current shell noninteractive\n' ;;
esac

bash -c 'printf "child flags: %s\n" "$-"'
```

### Nhận xét

- Một terminal Bash thường interactive.
- `bash -c` thông thường chạy noninteractive nếu không được yêu cầu chế độ khác.
- `bash -c` có thể đọc `BASH_ENV` nếu biến đó được cấu hình; bài lab không nên đặt giá trị mới cho nó.
- Shell version/config có thể làm các file startup chạy theo rules đặc thù; không kết luận từ một lời gọi.
- `shopt -q login_shell` là phép quan sát riêng của Bash, không dùng như cú pháp POSIX sh.
- Không nên thử `bash -l` trên tài khoản production chỉ để so PATH nếu profile chưa được review, vì profile có thể chạy commands có side effects.

**Bài học:** Chọn mode/interpreter của **launcher thật**, không đồng nhất mọi shell là terminal login.

## 73. Lab 3 — Đo command resolution theo context

Trên POSIX-like shell, chỉ quan sát:

```sh
for tool in python3 node java; do
    if resolved=$(command -v "$tool" 2>/dev/null); then
        printf '%s: found\n' "$tool"
        : "$resolved"
    else
        printf '%s: not found\n' "$tool"
    fi
done
```

### Phân tích

- Không in raw PATH, không chạy binary chưa được xác minh.
- `command -v` có thể resolve builtin/function/alias; có mặt không chứng minh version đúng.
- Nếu terminal A tìm thấy nhưng Run/Debug B không tìm thấy, hãy kiểm path/interpreter/parent trong **B**.
- Nếu cả hai tìm thấy nhưng version khác, đo exact executable của child.
- Không sửa PATH toàn hệ thống chỉ để tất cả kết quả hiện “found”.

**Bài học:** “Có executable hay không” chỉ là bước đầu của chẩn đoán.

## 74. Lab 4 — Python fingerprint ở chính runtime

Đặt code thử vào một chương trình được phép chạy trong **terminal và IDE Run/Debug**, không cần đọc file hoặc network:

```python
import os
import sys

info = {
    "python_executable": sys.executable,
    "python_version": sys.version.split()[0],
    "cwd": os.getcwd(),
    "venv_likely": sys.prefix != sys.base_prefix,
    "PATH_defined": "PATH" in os.environ,
    "APP_MODE_defined": "APP_MODE" in os.environ,
}

for key, value in info.items():
    print(f"{key}={value}")
```

### Câu hỏi

Nếu terminal và IDE có `python_version` giống nhau nhưng `python_executable` khác thì sao?

**Đáp án:** Có thể là hai interpreter installations hoặc virtual environments khác nhau. Cần kiểm package installation trong **interpreter B**, không chỉ đối chiếu version string.

### Quy tắc log

`cwd` và `python_executable` có thể chứa tên user/project; redact nếu đưa ra môi trường công khai.

## 75. Lab 5 — CWD do launcher quyết định

Lab Python tạo một thư mục tạm và child process; không sửa project thực:

```python
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

probe = "import os; print(os.getcwd())"

with TemporaryDirectory(prefix="cwd-lab-") as directory:
    child = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )

    print("parent cwd unchanged:", os.getcwd())
    print("child used temporary cwd:", child.stdout.strip())
```

### Ý nghĩa

- Child có cwd được truyền rõ qua process API.
- Parent cwd không thay.
- Child không cần Bash, `cd` hoặc IDE terminal.
- Thư mục tạm do Python tạo được cleanup khi context kết thúc bình thường.
- `os.getcwd()` trong log có thể là thông tin nhạy cảm ngoài lab.

**Bài học:** Một Run/Debug configuration cần chọn cwd đúng, không chỉ chỉnh PATH.

## 76. Lab 6 — Scope environment trong PowerShell

Lab PowerShell chỉ **đọc một tên biến không bí mật**:

```powershell
$key = 'JAVA_HOME'

[pscustomobject]@{
    Name           = $key
    ProcessDefined = $null -ne [Environment]::GetEnvironmentVariable($key, 'Process')
    UserDefined    = $null -ne [Environment]::GetEnvironmentVariable($key, 'User')
    MachineDefined = $null -ne [Environment]::GetEnvironmentVariable($key, 'Machine')
}
```

### Phân tích

- Scope `User` có thể có value còn process hiện tại không có, hoặc ngược lại.
- Scope `Machine` có thể khác theo platform/permissions.
- Một service dưới account khác không tự thấy cùng User scope.
- Không dùng `setx`, Registry writes hoặc thay persistent PATH trong lab.
- Có biến không đồng nghĩa path thực tồn tại hoặc runtime sử dụng giá trị.

**Câu hỏi:** Vì sao `ProcessDefined=False` dù `UserDefined=True`?

**Đáp án:** Process có thể được tạo trước khi cấu hình được cập nhật, launcher có thể filter/override hoặc identity/context khác; cần đo exact process/launcher.

## 77. Lab 7 — Node runtime fingerprint

Nếu Node đã có sẵn và được phép chạy, dùng đoạn code vô hại:

```javascript
console.log({
  nodeVersion: process.version,
  executable: process.execPath,
  cwd: process.cwd(),
  pathDefined: Object.hasOwn(process.env, "PATH"),
  appModeDefined: Object.hasOwn(process.env, "APP_MODE")
});
```

### Chú ý

- `Object.hasOwn` cần JavaScript runtime tương thích; nếu Node quá cũ, thay bằng `Object.prototype.hasOwnProperty.call(...)`.
- Không đọc/gửi token, không in raw environment.
- `process.execPath` đáng tin hơn việc chỉ gõ `node --version` trong một terminal khác.
- Nếu package script thêm `node_modules/.bin` vào PATH, child npm script có thể khác Node IDE Debug.
- `cwd` có thể khác làm module/file lookup khác.

**Bài học:** Dùng runtime metadata của process đang lỗi.

## 78. Lab 8 — Phân biệt `.env` với environment thật

Giả sử project có file:

```text
APP_MODE=development
```

Tên file `.env` chỉ là **data trên disk** nếu không có loader.

### Phân tích trên giấy

A. `sh -c 'printf "%s\n" "${APP_MODE-<unset>}"'`

B. Chạy framework có chức năng load `.env` từ project cwd.

C. IDE Run configuration inject `APP_MODE=testing`.

D. `systemd` service có `Environment=APP_MODE=production`.

**Câu hỏi:** Bốn process có chắc cùng giá trị APP_MODE vì chung thư mục dự án?

**Đáp án:** Không. Giá trị phụ thuộc cơ chế **load/inject**, precedence, working directory và process creation; một `.env` không tự được shell đọc.

**Không source một `.env` chưa tin cậy để thử**, vì shell sẽ thực thi nội dung nó như script.

## 79. Lab 9 — Tình huống thiếu TTY

Tưởng tượng một CLI tương tác:

```text
Terminal: tool asks "Continue? [y/N]" and succeeds
IDE Run:  tool reads EOF, exits nonzero
Service:  tool waits for password prompt and times out
```

### Bài tập

1. Có nên giả tạo một terminal tương tác cho service?
2. Phép đo nào hữu ích?
3. Cách sửa mong muốn?

**Đáp án:** (1) Không nên coi TTY là cách xử lý mặc định, nhất là authentication. (2) Xác định stdin/TTY, exit code, prompt source và timeout. (3) Dùng chế độ noninteractive được tool hỗ trợ, truyền inputs/credentials qua kênh chính thức và fail rõ khi không được xác thực.

## 80. Lab 10 — Case study chọn đúng tầng sửa

**Tình huống:** `java -version` trong terminal báo JDK 21. IDE Run gọi application với JDK 17. Service Linux lỗi `JAVA_HOME not set`. Developer định sửa `~/.bashrc`, restart mọi service và cài JDK lại.

### Phân tích có hệ thống

| Context | Dữ liệu cần đo | Nơi sửa hợp lý |
| --- | --- | --- |
| Terminal | Tool được chọn, startup mode và PATH. | Shell profile nếu chỉ terminal sai. |
| IDE Run | Run configuration, project SDK/JDK. | IDE project/toolchain config. |
| systemd service | Unit, `ExecStart`, account, env, working dir. | Unit/deployment config hoặc wrapper được quản lý. |
| Build daemon | Process lifecycle và JVM thực. | Toolchain/daemon management theo policy. |

### Đáp án

Không nên sửa `.bashrc` rồi coi đã giải quyết mọi nơi. Chốt JDK requirement, xác minh executable của từng process, sửa ở đúng launcher và chạy lại entrypoint tương ứng. Không restart production services chưa được phê duyệt; không ghi secrets hoặc PATH thô vào ticket.

## 81. Bảng chẩn đoán nhanh

| Hiện tượng | Giả thuyết cần kiểm chứng | Phép đo ở process lỗi | Hướng sửa |
| --- | --- | --- | --- |
| Terminal Python chạy, IDE thiếu module. | Interpreter/venv khác. | `sys.executable`, `sys.prefix`. | Project interpreter/dependency config. |
| `node` không có trong IDE task. | PATH của task/launcher khác. | Task type, resolution, cwd. | Task/Run settings. |
| Service không thấy `JAVA_HOME`. | Unit không đọc login shell profile. | Unit env, actual service process. | Service manager config. |
| IDE JDK khác terminal JDK. | Project SDK/Gradle daemon. | Executable và version của từng JVM. | Pin project toolchain. |
| File config chỉ thiếu ở service. | CWD khác hoặc quyền thiếu. | Cwd, absolute path, identity. | WorkingDirectory/config path. |
| IDE lỗi khi mở từ Dock. | GUI launcher không load Zsh profile. | Parent, PATH, binary chọn. | GUI/run configuration. |
| Đổi PATH nhưng IDE vẫn cũ. | Process đã khởi động trước. | PID, start time, IDE instance. | Restart đúng process theo policy. |
| `ExecStart` xử lý `>` như argument. | Nhầm systemd syntax với shell. | Unit config và stderr. | Logging/launcher đúng. |
| Unit đổi, process vẫn dùng env cũ. | Process chưa được recreate. | PID/start time/unit version. | Controlled reload/restart. |
| User service khác system service. | Manager/identity khác. | Unit scope và account. | Cấu hình đúng manager. |
| Windows Task thiếu config file. | `Start in`/identity sai. | Task action, cwd, account. | Task settings. |
| `.env` tồn tại nhưng biến unset. | Loader không chạy hoặc precedence khác. | App env set/unset, loader path. | App config/launcher. |
| Bash script chạy với `sh` bị lỗi. | Interpreter dialect khác. | Shebang và invocation. | Chốt Bash hoặc sửa POSIX. |
| Startup làm bẩn stdout JSON. | Profile in banner/prompt. | Shell mode, startup output. | Tách interactive logic. |
| `stty` lỗi trong CI. | Không có TTY. | stdin/TTY state. | Bỏ terminal-only code. |
| CLI trong service chờ password. | Interactive prompt không hợp lệ. | Stdin, timeout, auth method. | Noninteractive credentials. |
| Terminal đọc file được, service denied. | Quyền của account khác. | UID/token và ACL/path. | Least-privilege access. |
| Kết nối DB nhầm endpoint. | Env/config precedence khác. | Endpoint class đã redact. | Chốt config source. |
| `curl` chạy nhưng Java TLS fail. | Trust store/proxy/runtime khác. | CA/proxy presence, JVM config. | Trust/credential policy. |
| Output tiếng Việt bị lỗi ở CI. | Encoding/locale khác. | LANG/LC, decode settings. | Explicit text encoding. |
| Giờ trong log lệch. | Timezone khác. | TZ và timestamp UTC. | Normalize time format. |
| Process mới đúng, daemon cũ sai. | Snapshot/cache cũ. | Creation time và runtime version. | Controlled lifecycle. |
| Container thiếu tool host có sẵn. | Image/userland khác. | In-container executable. | Image dependencies. |
| SSH login có tool, exec command không. | Remote startup mode/PATH khác. | Remote noninteractive context. | Pin remote executable/config. |
| CI mất env giữa các steps. | Step processes độc lập. | Runner step scope. | CI output/env mechanism. |
| “file not found” dù path có. | Missing interpreter/loader. | Shebang, binary, library deps. | Sửa runtime/dependencies. |
| Exit code ngoài ý muốn. | Wrapper/pipe che status. | Exit code tại call-site. | Thu status đúng lúc. |
| Debug được, Run lỗi. | Debug adapter khác launcher. | So run/debug configs. | Đồng bộ contract. |
| IDE tool tìm thấy nhưng version sai. | Alias/shim/absolute interpreter. | Executable từ app process. | Pin SDK/tool version. |
| Restart là hết nhưng tái phát. | Source config không ổn định. | Launcher, reload, revision. | Sửa source-of-truth. |

**Cách dùng:** Chọn một giả thuyết, đo ở **B – process lỗi** và kiểm đầu ra. Không tuyên bố nguyên nhân chỉ vì tên lỗi giống một hàng trong bảng.

## 82. Bài tập tự kiểm tra và đáp án

### Bài 1 — Process environment

**Hỏi:** Sửa PATH trong terminal có tự cập nhật IDE đang chạy không?

**Đáp án:** Không. IDE thường giữ environment snapshot do launcher cấp, khác với shell mới.

### Bài 2 — Process parent

**Hỏi:** Vì sao IDE mở từ desktop và mở từ terminal có thể khác env?

**Đáp án:** Parent/launcher cấp environment ban đầu khác nhau; app single-instance còn có thể tái sử dụng process cũ.

### Bài 3 — Integrated terminal

**Hỏi:** Shell trong IDE terminal có chắc là launcher của IDE Run không?

**Đáp án:** Không. Run/Debug có interpreter, cwd và env riêng.

### Bài 4 — Login shell

**Hỏi:** Bash interactive login và noninteractive có đọc cùng startup files không?

**Đáp án:** Không mặc định; rules phụ thuộc mode, flags và môi trường.

### Bài 5 — `.bashrc`

**Hỏi:** `export JAVA_HOME` trong `.bashrc` có đủ cho systemd service không?

**Đáp án:** Không. Service thường không đọc interactive Bash profile.

### Bài 6 — `$SHELL`

**Hỏi:** `$SHELL=/bin/bash` có chứng minh `sh script.sh` chạy dưới Bash không?

**Đáp án:** Không. Interpreter do launcher `sh` chọn.

### Bài 7 — Export

**Hỏi:** Unexported shell variable có thường truyền cho native child không?

**Đáp án:** Không; muốn truyền phải export hoặc cấp trong child env qua launcher.

### Bài 8 — PATH vs packages

**Hỏi:** PATH đúng có chứng minh Python import đủ package không?

**Đáp án:** Không. Interpreter/venv/site-packages và `sys.path` quyết định import.

### Bài 9 — `python -m pip`

**Hỏi:** Vì sao dùng `python -m pip` khi debug dependencies?

**Đáp án:** Nó gắn pip với interpreter đang được chọn.

### Bài 10 — Node

**Hỏi:** `process.execPath` khác gì `node -v` ở terminal khác?

**Đáp án:** Nó mô tả executable của process Node thật, không phải tool terminal đã chọn.

### Bài 11 — Java

**Hỏi:** IDE Run và Gradle daemon có thể dùng JVM khác nhau không?

**Đáp án:** Có; cần kiểm từng process và project toolchain.

### Bài 12 — CWD

**Hỏi:** Vì sao `./config.json` chỉ có ở terminal?

**Đáp án:** Relative path được resolve theo cwd process, không mặc định theo thư mục của script.

### Bài 13 — HOME

**Hỏi:** Cùng executable dưới hai accounts có thể đọc config khác nhau không?

**Đáp án:** Có. HOME/XDG/Windows profile, ACL và secret store có thể khác.

### Bài 14 — `ExecStart`

**Hỏi:** systemd có tự xử lý pipe/redirection như Bash source không?

**Đáp án:** Không. `ExecStart` có parser riêng; dùng service logging hoặc wrapper tĩnh phù hợp.

### Bài 15 — Working directory

**Hỏi:** Nơi sửa khi systemd service cần cwd rõ ràng là gì?

**Đáp án:** `WorkingDirectory`/deployment config hoặc absolute paths trong app.

### Bài 16 — EnvironmentFile

**Hỏi:** File `EnvironmentFile=` có bắt buộc hỗ trợ toàn bộ Bash syntax không?

**Đáp án:** Không. Nó có grammar do systemd quy định.

### Bài 17 — Reload

**Hỏi:** `daemon-reload` có thay env process service đang chạy không?

**Đáp án:** Không tự động; process cũ vẫn có environment riêng.

### Bài 18 — User service

**Hỏi:** User manager có tự nhận mọi biến mới export trong terminal không?

**Đáp án:** Không. Lifecycle/forwarding policy khác.

### Bài 19 — macOS GUI

**Hỏi:** IDE mở từ Dock có chắc đọc `.zprofile` không?

**Đáp án:** Không. GUI launch context thường không phải Zsh login shell.

### Bài 20 — Windows scopes

**Hỏi:** Thay User environment có tự cập nhật mọi running processes không?

**Đáp án:** Không; mỗi process có environment block riêng.

### Bài 21 — PowerShell

**Hỏi:** `$env:PATH=...` có sửa Machine PATH persistent không?

**Đáp án:** Không. Nó thay process environment hiện tại.

### Bài 22 — `setx`

**Hỏi:** Vì sao không dùng `setx PATH ...` làm lab thử nhanh?

**Đáp án:** Nó có tác động persistent cho future processes, không cập nhật shell hiện tại và có thể gây hỏng PATH nếu thao tác sai.

### Bài 23 — Task Scheduler

**Hỏi:** Hai thuộc tính quan trọng khi task không tìm thấy file tương đối là gì?

**Đáp án:** Program/script path và **Start in (working directory)**, cùng identity/permissions.

### Bài 24 — Container

**Hỏi:** Host có `node` thì container chắc cũng có?

**Đáp án:** Không. Container có image, PATH và userland riêng.

### Bài 25 — `.env`

**Hỏi:** File `.env` tự inject environment vào mọi process?

**Đáp án:** Không. Cần config loader/launcher/app đọc nó.

### Bài 26 — TTY

**Hỏi:** Vì sao CLI hỏi mật khẩu trong terminal nhưng timeout ở service?

**Đáp án:** Service có thể không có TTY/stdin; cần credential mechanism và noninteractive mode.

### Bài 27 — Locale

**Hỏi:** Cùng sort/date executable vẫn có thể cho kết quả khác vì sao?

**Đáp án:** Locale, timezone, encoding và input contract khác nhau.

### Bài 28 — TLS

**Hỏi:** Có nên tắt certificate verification khi service gặp lỗi nhưng terminal không lỗi không?

**Đáp án:** Không. Cần kiểm trust store/proxy/runtime context.

### Bài 29 — Logs

**Hỏi:** Có nên dump toàn bộ environment vào issue?

**Đáp án:** Không. Có thể lộ secret; chỉ báo tên biến liên quan và trạng thái set/unset hoặc giá trị đã redact.

### Bài 30 — Acceptance test

**Hỏi:** Sau khi sửa, kiểm thành công ở đâu?

**Đáp án:** Ở **đúng entrypoint từng lỗi** — IDE Run/Debug, task, CI hoặc service — với status và hậu điều kiện, không chỉ trong terminal.

## 83. Checklist chẩn đoán và xử lý

- [ ] Đã ghi message, exit status, stderr và thời điểm lỗi?
- [ ] Biết chính xác process nào lỗi và process nào thành công?
- [ ] Đã phân biệt IDE integrated terminal, Run, Debug, task và daemon?
- [ ] Đã ghi launcher/parent và creation time?
- [ ] Đã xác định executable/interpreter/version trong chính process lỗi?
- [ ] Đã đo cwd và đường dẫn config đã được resolve?
- [ ] Đã xác minh identity/account, ACL, sandbox, mounts?
- [ ] Đã phân biệt shell variable và exported environment?
- [ ] Có hiểu environment inheritance/snapshot?
- [ ] Không suy `$SHELL` là current interpreter?
- [ ] Có xem interactive/login/noninteractive shell mode?
- [ ] Với Bash, đã kiểm `.bashrc`, profile và `BASH_ENV` theo context?
- [ ] Với Zsh, đã xét `.zshenv`, `.zprofile`, `.zshrc`?
- [ ] Không source untrusted profile hoặc `.env` vào service?
- [ ] Không để shell startup in stdout làm hỏng structured output?
- [ ] IDE project SDK/venv/Run config đã được đối chiếu?
- [ ] Python `sys.executable` và dependencies được kiểm ở Run?
- [ ] Node `process.execPath` và cwd được kiểm ở process thật?
- [ ] JVM của IDE, build daemon và toolchain được phân biệt?
- [ ] Systemd system unit và user unit được nhận diện đúng?
- [ ] Đã xem unit `ExecStart`, `WorkingDirectory`, `User`, environment?
- [ ] Có kiểm unit drop-ins và manager lifecycle?
- [ ] Không tự restart production service ngoài quyền?
- [ ] macOS GUI/launchd context đã được phân biệt login shell?
- [ ] Windows Process/User/Machine env đã được phân biệt?
- [ ] Không dùng `setx PATH` như phép thử vô hại?
- [ ] Windows Service/Task đã kiểm account và Start in?
- [ ] PowerShell host/profile/edition/flags đã kiểm đúng?
- [ ] CMD AutoRun, `setlocal`, percent expansion đã được cân nhắc?
- [ ] CI steps có dùng mechanism truyền env giữa processes?
- [ ] Dev container/WSL/remote IDE được đo trong namespace thật?
- [ ] Docker/Compose `.env` và container `environment` đã phân biệt?
- [ ] Kubernetes Pod env/lifecycle được kiểm theo manifest thực?
- [ ] SSH interactive và remote noninteractive modes đã đối chiếu?
- [ ] PATH resolution/aliases/functions/shims được xem đúng context?
- [ ] Lỗi command missing và interpreter/library missing được phân biệt?
- [ ] Permissions, filesystem, quota và mounts đã được kiểm?
- [ ] TTY/stdin/stdout/stderr, prompts, buffering đã được kiểm?
- [ ] Locale/TZ/encoding đã được kiểm nếu ảnh hưởng?
- [ ] Proxy, TLS CA/trust store, credential provider đã được kiểm?
- [ ] Không tắt TLS/SSH security controls để che triệu chứng?
- [ ] Có kiểm `.env` loader và precedence?
- [ ] Log chỉ chứa dữ liệu cần thiết, secrets đã redact?
- [ ] Có minimal read-only reproduction đúng launcher?
- [ ] Mỗi lần chỉ sửa một nguồn khác biệt được chứng minh?
- [ ] Fix nằm trong **source-of-truth của process lỗi**?
- [ ] Có đánh giá impact/rollback trước rollout hoặc restart?
- [ ] Đã chạy lại đúng entrypoint B, xác minh stdout/stderr/status?
- [ ] Đã dọn debug logs và ghi root cause cho lần sau?

## 84. Tài liệu tham khảo

Cần kiểm tài liệu của **đúng phiên bản shell, IDE, service manager, OS và runtime**:

1. [GNU Bash — Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): interactive/login/noninteractive và `BASH_ENV`.
2. [Zsh — Startup/Shutdown Files](https://zsh.sourceforge.io/Doc/Release/Files.html): `.zshenv`, `.zprofile`, `.zshrc`.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): environment và command execution.
4. [Visual Studio Code — Terminal Profiles](https://code.visualstudio.com/docs/terminal/profiles): integrated terminal shell.
5. [Visual Studio Code — Tasks](https://code.visualstudio.com/docs/debugtest/tasks): task launcher/options.
6. [Visual Studio Code — Debugging](https://code.visualstudio.com/docs/debugtest/debugging): launch configurations.
7. [JetBrains — Run/Debug Configurations](https://www.jetbrains.com/help/idea/run-debug-configuration.html): SDK, cwd và env.
8. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): environment và service execution.
9. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): unit lifecycle và `ExecStart`.
10. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): manager/unit inspection và lifecycle.
11. [Apple launchd.plist manual](https://www.manpagez.com/man/5/launchd.plist/): job config theo bản macOS.
12. [Microsoft Learn — PowerShell Environment Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): process/user/machine scope.
13. [Microsoft Learn — PowerShell Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): host và profile behavior.
14. [Microsoft Learn — Windows Service Programs](https://learn.microsoft.com/en-us/windows/win32/services/service-programs): service context.
15. [Microsoft Learn — Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-start-page): Windows task launch.
16. [Docker Compose — Environment Variables](https://docs.docker.com/compose/how-tos/environment-variables/): interpolation và container env.
17. [Kubernetes — Define Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/): Pod process environment.
18. [Python — `sys`](https://docs.python.org/3/library/sys.html), [Python — `os`](https://docs.python.org/3/library/os.html), [Python — `subprocess`](https://docs.python.org/3/library/subprocess.html): interpreter, cwd, env.
19. [Node.js — Process](https://nodejs.org/api/process.html): runtime executable, cwd, environment.
20. [OpenSSH ssh manual](https://man.openbsd.org/ssh): remote command, sessions và environment policies.

**Giới hạn:** Startup behavior có ngoại lệ theo shell flags, remote sessions và platform. IDE extensions có thể bổ sung launch adapters; systemd/macOS/Windows/CI/container cung cấp nhiều cơ chế config/permission độc lập. Những lệnh đọc chỉ mô tả process **đang chạy chúng**, không tự cho biết environment của một process khác. Chẩn đoán chính xác đòi probe ở đúng entrypoint cùng timestamp/deployment revision, không chỉ sao chép output của terminal thành công.

## 85. Tổng kết

**Terminal, IDE và dịch vụ không bắt buộc chia sẻ cùng một môi trường.** Mỗi process được launcher khởi tạo với environment, cwd, identity và các tùy chọn riêng; shell startup sau đó có thể thay các giá trị cho interactive session, còn Run/Debug, service manager, task scheduler, CI hoặc container có cơ chế khác. Vì vậy, một tool chạy thành công từ terminal **không chứng minh** nó sẽ chạy dưới service account hay IDE Run.

Quy trình chẩn đoán đáng tin là **xác định process lỗi → vẽ parent/launcher → đo executable/version, cwd, env tối thiểu, quyền và startup mode → phân loại thông báo lỗi → sửa ở source-of-truth đúng tầng → chạy lại chính entrypoint đã lỗi**. Nếu hai process có PATH khác nhau, cần xác minh đó là nguyên nhân hay chỉ là dấu hiệu; Python packages, Java SDK, cwd, file permissions, stdin/TTY, locale, TLS/proxy và lifecycle cũng có thể gây lỗi tương tự.

Khi điều tra, hãy dùng **read-only probes và log đã redact**, không dump secrets, không source cấu hình không tin cậy, không tắt security controls hoặc restart production services không có kế hoạch. Một bản sửa được xác nhận khi **chính Run/Debug, task, service hoặc CI từng thất bại** trả status và kết quả nghiệp vụ đúng, chứ không phải vì terminal của người điều tra đã hoạt động bình thường.
