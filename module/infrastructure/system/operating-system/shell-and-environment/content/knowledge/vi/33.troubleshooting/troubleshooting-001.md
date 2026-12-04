# Xác minh shell, phiên bản và chế độ khởi động

Một lệnh chạy đúng khi gõ trong terminal nhưng thất bại trên CI với thông báo `bad substitution`. Một script khác chạy tốt trong phiên PowerShell đang mở nhưng khi Task Scheduler gọi lại không có function và module mà người viết vẫn dùng. Người vận hành kiểm tra `$SHELL` thấy `/bin/bash`, kiểm tra `bash --version` thấy bản mới, rồi khẳng định "job chắc chắn chạy Bash mới". Kết luận đó có thể sai: **shell mặc định của tài khoản, executable có mặt trên máy và process đang thực thi một đoạn lệnh là ba đối tượng khác nhau**.

Trong thực tế, một chương trình dòng lệnh đi qua nhiều tầng: terminal/SSH/scheduler/CI/container quyết định tiến trình được khởi tạo; shell hoặc interpreter phân tích cú pháp; startup files và inherited environment thay đổi phiên; shell gọi công cụ native; rồi exit code, stdout/stderr được truyền ngược về caller. Khi chẩn đoán, cần xác minh đúng **process và invocation** thay vì suy đoán từ giao diện.

Bài thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Kiến thức về đường dẫn, quoting, biến môi trường, pipeline, mã thoát, script và điều khiển tiến trình được dùng để xây một phương pháp xác minh: **shell nào đang chạy, bản nào, ở mode nào, đọc startup file nào, dưới danh tính/working directory nào**. Bài bao gồm Bash, POSIX `sh`/dash/BusyBox, zsh, fish, PowerShell 5.1/7+, CMD, Windows Terminal, SSH, cron/systemd, CI và containers.

> **Nguyên tắc an toàn:** ví dụ thực hành chỉ đọc trạng thái hoặc tạo process con ngắn hạn. Không sửa `~/.bashrc`, `$PROFILE`, registry, PATH toàn máy, crontab, service hay shell mặc định chỉ để thử. Không bật tracing trên job có secrets. Một số lệnh `ps`/process inspection có thể hiển thị arguments chứa thông tin nhạy cảm: tránh đưa toàn bộ output vào log công khai.

## 1. Đặt đúng năm câu hỏi

Khi có sự cố shell, cần thu thập **bằng chứng ở từng tầng**:

1. **Process nào phân tích lệnh?** Bash, dash, zsh, fish, PowerShell, CMD, hoặc một interpreter khác?
2. **Phiên bản của chính process đó là gì?** Bản engine, edition, implementation và những tính năng có thật?
3. **Mode khởi động là gì?** Interactive/non-interactive, login/non-login, `-c`/`-File`, POSIX mode hay một mode đặc biệt?
4. **Startup và environment nào có hiệu lực?** Profile, `BASH_ENV`, `ENV`, `ZDOTDIR`, `PATH`, `PSModulePath`, current directory?
5. **Caller thực sự là ai?** Terminal, SSH, cron, systemd, CI runner, IDE, Docker/Kubernetes, Windows Task Scheduler?

```mermaid
flowchart TD
    A["Launcher: terminal / SSH / CI / scheduler"] --> B["Executable + argv + environment + cwd"]
    B --> C["Shell process thực sự"]
    C --> D["Startup files / mode / command resolution"]
    D --> E["Script hoặc native tool"]
    E --> F["Exit code + stdout/stderr + side effects"]
    G["Dấu hiệu lỗi"] --> H["Thu bằng chứng tại đúng tầng"]
    H --> B
    H --> C
    H --> D
```

Không đoán một lệnh thành công trong terminal nghĩa là cùng lệnh sẽ chạy trong non-interactive shell: **hai lần gọi có thể khác executable, mode, version, PATH, quyền và parser**.

## 2. Terminal khác shell, shell khác hệ điều hành

| Đối tượng | Vai trò | Ví dụ |
| --- | --- | --- |
| Terminal emulator | Cung cấp giao diện nhập/xuất, phím, PTY hoặc console. | Windows Terminal, GNOME Terminal, iTerm2. |
| Shell process | Phân tích cú pháp lệnh và chạy job. | `bash`, `zsh`, `pwsh`, `cmd.exe`. |
| Interpreter của file | Chương trình thực thi nội dung script. | `sh script.sh`, `python script.py`, `pwsh -File job.ps1`. |
| Login shell | Shell được đánh dấu login theo invocation/OS rules. | `bash -l`, zsh login mode. |
| Default shell | Shell tài khoản/launcher dùng mặc định trong một ngữ cảnh. | Mục shell trong account database trên Unix. |
| Host OS | Kernel và API cung cấp process, filesystem, permissions. | Linux, Windows, macOS. |
| Scheduler | Tạo process khi trigger hoặc lịch đến. | cron, systemd, Task Scheduler, CI runner. |

Một Windows Terminal tab có thể chạy PowerShell, CMD, WSL Bash hoặc một chương trình khác. Mở terminal mới không chứng minh rằng process trong tab là một loại shell cụ thể.

**Đặc biệt:** gọi `bash -c '...'` từ PowerShell tạo **Bash process con**. Tại thời điểm Bash phân tích `...`, PowerShell chỉ là **caller**, không phải shell phân tích nội dung giữa dấu nháy.

## 3. Vì sao `$SHELL` không xác định shell đang chạy?

Trên nhiều Unix-like systems, `$SHELL` là environment variable thường phản ánh **login shell của người dùng** hoặc lựa chọn của launcher.

```sh
# Ví dụ chẩn đoán chỉ đọc:
printf 'SHELL variable: %s\n' "${SHELL-<unset>}"
```

Bạn có thể có:

```text
SHELL=/bin/zsh
Process đang chạy: /bin/bash
```

vì đang ở trong Bash được gọi từ một zsh session. `$SHELL` có thể bị parent thay đổi, được truyền qua SSH/scheduler hoặc không tồn tại.

**Không dùng `echo "$SHELL"` để chứng minh Bash, zsh hay dash đang phân tích dòng lệnh hiện tại.**

### 3.1. `$0` cũng chỉ là một dấu hiệu

Trong POSIX-like shells:

```sh
printf 'argv0: %s\n' "$0"
```

`$0` liên quan **tên lệnh/argv0 của shell hoặc script** theo cách nó được khởi chạy; trong shell chạy file script, nó thường đại diện tên script. Nó có thể bị thay bởi wrapper, `exec -a` ở môi trường hỗ trợ, hoặc invocation mode.

Một tên chứa `bash` **không tự chứng minh** executable là bản Bash nào hoặc file đang chạy dưới Bash.

### 3.2. `ps` cho thấy process, nhưng vẫn là snapshot

Trên nhiều Linux/Unix-like systems:

```sh
ps -p "$$" -o pid=,ppid=,args=
```

- `$$` trong nhiều POSIX shells là PID của shell process hoặc một PID liên quan theo rules hiện hành.
- `ps` cho một **snapshot**; process có thể kết thúc hoặc exec sang chương trình khác sau đó.
- `args`/`comm` có thể bị launcher ảnh hưởng và không phải một chứng minh mật mã về binary.
- `ps` flags khác nhau giữa GNU/BSD implementations.

Khi dùng Bash subshell, còn có chi tiết `$$` có thể không đổi như người học kỳ vọng; xem phần riêng về `$BASHPID`.

## 4. Bảng phân loại mức tin cậy của dấu hiệu

| Bằng chứng | Hữu ích cho | Không tự chứng minh |
| --- | --- | --- |
| `$SHELL` | Shell mặc định hoặc giá trị parent truyền. | Shell process hiện tại. |
| `$0` | Tên gọi/invocation của shell/script. | Binary identity đáng tin cậy. |
| `bash --version` | Binary `bash` được tìm và chạy bởi lệnh đó. | Script lỗi đang chạy Bash ấy. |
| `$BASH_VERSION` | Bash runtime hiện tại trong Bash context. | Path và quyền của executable trên đĩa. |
| `$ZSH_VERSION` | zsh runtime hiện tại trong zsh context. | Mọi startup file đã được đọc. |
| `ps` / process API | PID, PPID, arguments tại thời điểm chụp. | Full history và security provenance. |
| `/proc/<pid>/exe` Linux | Liên kết tới executable kernel đang liên hệ với process. | Tập arguments, shell mode và mọi plugin. |
| `$PSVersionTable` | PowerShell engine/edition trong phiên. | Native tool hay OS subsystem có cùng version. |
| `$Host.Name` | PowerShell host abstraction. | PowerShell engine version hoặc desktop terminal. |
| `%ComSpec%` | Path command processor do environment đặt trong Windows context. | Cmd process hiện tại chắc chắn được gọi từ chính path đó. |
| `Get-Command` / `command -v` | Cách tên lệnh có thể được phân giải trong phiên. | Binary không thể bị thay hoặc script đang dùng cùng phiên. |

Cách chẩn đoán chắc chắn hơn: **lấy nhiều bằng chứng tương hỗ**, ghi nhận chúng trong **chính context bị lỗi** và phân biệt rõ mọi giả định.

## 5. Nhận diện Bash hiện tại

Nếu mã đang được Bash phân tích, Bash cung cấp các biến built-in:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'BASH=%s\n' "$BASH"
printf 'BASHPID=%s\n' "$BASHPID"
printf 'argv0=%s\n' "$0"
```

- `$BASH_VERSION`: version string của Bash hiện hành.
- `$BASH`: path Bash theo biến Bash quản lý, **không thay thế xác minh executable bằng OS**.
- `$BASHPID`: PID của Bash process đang thực thi ngữ cảnh hiện tại theo Bash semantics.
- `$0`: argv0 / tên gọi shell hoặc script.

Các biến này là **Bash-specific**. Đừng copy vào POSIX `/bin/sh` script rồi kỳ vọng chúng có cùng ý nghĩa khi `/bin/sh` là dash hoặc BusyBox ash.

### 5.1. `BASH_VERSINFO` cho kiểm tra version

Bash cung cấp array `BASH_VERSINFO`:

```bash
printf 'major=%s minor=%s patch=%s\n' \
  "${BASH_VERSINFO[0]}" \
  "${BASH_VERSINFO[1]}" \
  "${BASH_VERSINFO[2]}"
```

Khi script yêu cầu một tính năng có từ Bash phiên bản nào đó, hãy kiểm tra **feature/version thực tế** thay vì chỉ phân tích chuỗi `bash --version`.

### 5.2. `bash --version` có ích nhưng chưa đủ

```sh
bash --version
```

Lệnh này có thể tạo **một process Bash mới** bằng command lookup của shell đang gọi. Nếu script thực thi theo `#!/bin/sh` thì thông tin về một binary tên `bash` ở PATH không chứng minh script dùng Bash.

Một hệ có thể cài nhiều Bash versions, ví dụ bản hệ thống và bản do package manager cung cấp. Chẩn đoán phải ghi nhận **absolute executable path** và context chọn bản đó.

## 6. `$BASHPID`, `$$` và subshell

Trong Bash, sự khác biệt có thể quan sát bằng ví dụ chỉ in thông tin:

```bash
printf 'parent: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
```

Bash `$$` trong một subshell có thể vẫn biểu diễn PID của shell ban đầu theo Bash-defined behavior, trong khi `$BASHPID` phản ánh PID Bash process đang chạy phần đó.

### 6.1. Vì sao quan trọng?

Nếu chẩn đoán với:

```bash
ps -p "$$" -o args=
```

ở bên trong subshell, bạn có thể đang quan sát **shell gốc**, không phải process thực thi phần thân subshell mà bạn tưởng.

### 6.2. Command substitution và pipeline có process semantics riêng

```bash
result=$(printf 'hello')
```

Command substitution có thể tạo execution context khác, và Bash có những tối ưu/option ảnh hưởng subshell behavior trong pipelines. Không suy toàn cây PID chỉ từ `$$` tại một chỗ.

Để quản lý processes thật, dùng handles/PIDs được shell cung cấp ngay khi spawn (`$!` cho background child trong ngữ cảnh thích hợp) và kiểm tra ownership, không gửi signal đến PID thu thập từ log chẩn đoán cũ.

## 7. Xem executable của process trên Linux

Linux cung cấp procfs như `/proc`, với namespace/permissions khác nhau. Một phép quan sát hữu ích khi đã xác định đúng PID:

```sh
# Chỉ xem process của chính phiên demo trên Linux có procfs.
readlink "/proc/$$/exe"
```

Có thể dùng:

```sh
ps -p "$$" -o pid=,ppid=,comm=,args=
```

### 7.1. Những giới hạn

- `/proc` không phải một tính năng POSIX chung; macOS và Windows không có cùng giao diện.
- Container có thể mount procfs khác hoặc giới hạn quyền quan sát.
- Symlink `/proc/<pid>/exe` cho thông tin executable đang liên hệ với process; **không cho biết startup files** đã được nạp.
- Nếu đang ở Bash subshell, chọn đúng PID; không mặc định `$$` là PID của subshell.
- Process có thể đã `exec`, bị kill hoặc executable trên đĩa đã bị thay/xóa.
- Đừng đọc process khác nếu không có quyền hoặc lý do rõ.

### 7.2. `readlink -f` và `realpath` không hoàn toàn portable

GNU `readlink -f` tiện trên Linux, nhưng BSD/macOS có khác biệt về options và command availability. Trong bài chẩn đoán nhiều hệ, tách **khái niệm xác định symlink** khỏi **cú pháp utility cụ thể**.

## 8. Nhận diện POSIX `/bin/sh`: không giả định đó là Bash

Một file script có shebang:

```sh
#!/bin/sh
```

chỉ yêu cầu OS tìm interpreter ở `/bin/sh` khi hệ xử lý shebang. Trên các hệ khác nhau, `/bin/sh` có thể là:

- `dash` ở nhiều bản Debian/Ubuntu.
- `bash` trong mode tương thích `sh` ở một số hệ.
- `ash`/BusyBox ở những image tối giản.
- Một implementation POSIX shell khác.

### 8.1. Cú pháp có thật quan trọng hơn tên gọi

POSIX shell không bảo đảm có:

```bash
# Bash-only, KHÔNG dùng trong script cần POSIX sh:
# [[ -f "$file" ]]
# array=(a b)
# source ./helpers.sh
# shopt -q login_shell
```

Trong POSIX `sh`, dùng cú pháp theo standard tương ứng, ví dụ `test`/`[ ]` và dot command `.` khi phù hợp. `source` là builtin thường gặp ở Bash/zsh nhưng **không phải tên chuẩn POSIX của dot command**.

### 8.2. Vì sao `bash script.sh` và `sh script.sh` khác?

Lệnh:

```sh
bash script.sh
```

chủ động yêu cầu binary Bash (được tìm theo PATH) mở file. Lệnh:

```sh
sh script.sh
```

yêu cầu một shell mang tên `sh`. **Shebang trong `script.sh` không điều khiển interpreter** khi bạn đã gọi interpreter tường minh theo cách này.

### 8.3. Xác minh `/bin/sh` mà không sửa hệ thống

Trên Linux/Unix-like:

```sh
ls -l /bin/sh
```

Nếu path là symlink, có thể thấy target. Tuy nhiên, target có thể là một symlink khác, file trên đĩa có thể thay, và process đang chạy có thể là phiên bản khác. **Quan sát file `/bin/sh` không thay thế quan sát process thực**.

## 9. zsh, fish và shell không theo Bash semantics

Nếu shell hiện tại là zsh, có thể dùng biến phiên bản riêng của zsh:

```zsh
print -r -- "$ZSH_VERSION"
```

Trong một zsh session, `ZSH_VERSION` là một dấu hiệu mạnh hơn việc chỉ xem `$SHELL`.

Với fish, các lệnh quen thuộc có thể là:

```fish
fish --version
status is-interactive
status is-login
```

Hai subcommands `status` được thực thi trong **fish** để hỏi mode của fish hiện tại. Chúng không phải cú pháp Bash, PowerShell hoặc POSIX `sh`.

### 9.1. Đừng copy syntax qua các shell

| Ý định | Bash/POSIX-like | PowerShell | fish |
| --- | --- | --- | --- |
| Đọc biến environment | `$PATH` | `$env:PATH` | `$PATH` với kiểu/list semantics của fish. |
| Điều kiện | `if ...; then ...; fi` | `if (...) { ... }` | `if ...; ...; end` |
| Status cuối | `$?` trong shell phù hợp | `$?`, `$LASTEXITCODE` theo command type | `$status` |
| Đường tìm command | `command -v`, `type` tùy shell | `Get-Command` | `type`, `command` theo fish semantics. |
| Phiên bản shell hiện tại | `$BASH_VERSION` trong Bash | `$PSVersionTable` | `$version`/`fish --version` theo fish. |

Đọc một file `.sh` bằng fish hay PowerShell không có nghĩa nó được parse theo POSIX shell. Cần xác định **interpreter của file**.

## 10. Shell mode là một phần hợp đồng thực thi

Hai phiên cùng executable/version có thể nạp file khác nhau và chấp nhận những hành vi khác nhau vì mode.

Các trục thường độc lập:

- **Interactive vs non-interactive:** có prompt/đường tương tác shell theo invocation?
- **Login vs non-login:** phiên được đánh dấu login, kéo theo startup rules nào?
- **Command string vs script file vs stdin:** `-c`, file hoặc standard input?
- **Language compatibility mode:** Bash invoked as `sh`, POSIX mode, compatibility options?
- **Terminal/TTY presence:** stdin/stdout/stderr gắn TTY, PTY, pipe hay file?
- **Privilege/identity:** user/group, restricted shell, container namespace?
- **Profiles/RC loading:** có bị disable bởi flags/env/host config?

**Có TTY không quyết định tuyệt đối shell có interactive flag hay không**, và **interactive không đồng nghĩa login**.

## 11. Bash: kiểm tra interactive bằng `$-`

Trong Bash và nhiều POSIX-like shells, `$-` chứa các option flags hiện hành. Bash đặt chữ `i` khi ở interactive mode.

```bash
case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac
```

Đây là cách kiểm tra **Bash shell hiện tại** thay vì suy từ biến `$PS1` hoặc sự hiện diện của terminal.

### 11.1. `$PS1` không phải detector đáng tin

Một script có thể tự đặt `PS1`; một shell interactive có thể dùng prompt đặc biệt. Environment được parent truyền cũng có thể khiến `PS1` tồn tại trong một context khác.

Phân biệt **shell mode** với **prompt string**.

### 11.2. TTY là câu hỏi khác

Trong Bash hoặc POSIX `sh`:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

`[ -t 0 ]` kiểm tra FD 0 gắn terminal trong hệ hỗ trợ. Một shell có thể được ép interactive với `-i` nhưng stdin không được nối TTY; nó có thể hiện warnings hoặc hành vi khác khi job control không hoạt động.

### 11.3. Cẩn trọng với `tty` và job control

`tty` in tên terminal hoặc thông báo không có TTY theo implementation. Một CI job có pseudo-terminal không nhất thiết là login shell. Một remote command qua SSH có thể có hoặc không có PTY, tùy `ssh -t` và server policy.

## 12. Bash: xác minh login shell

Trong Bash, cách trực tiếp là:

```bash
if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi
```

`shopt` là Bash builtin, **không dùng cách này trong POSIX `sh`**.

### 12.1. Dấu `-` trước `$0` là một dấu hiệu, không phải chứng minh duy nhất

Theo convention, login shell có thể có argv0 bắt đầu bằng dấu `-`, ví dụ `-bash`. Nhưng Bash còn hỗ trợ `--login`/`-l` theo cách gọi, và argv0 có thể được launcher thay đổi.

Nếu đã biết chắc đang ở Bash, `shopt -q login_shell` phản ánh mode runtime cụ thể hơn so với chỉ nhìn `$0`.

### 12.2. Login không nhất thiết đồng nghĩa interactive

Một launcher có thể yêu cầu **login semantics** trong khi chạy command string non-interactively. Vì vậy cả hai chiều sau đều sai:

- "Có login mode thì chắc chắn prompt xuất hiện."
- "Không có TTY thì chắc chắn không đọc login startup files."

Khi chẩn đoán, ghi **cả hai cờ** chứ không suy một cờ từ cờ kia.

## 13. Bash: `-c`, `-i`, `-l`, `--noprofile`, `--norc`

| Cách gọi | Ý nghĩa chính | Điều không nên suy |
| --- | --- | --- |
| `bash -c '...'` | Chạy một command string bằng Bash. | Không tự là interactive/login. |
| `bash script.sh` | Bash đọc nội dung script file. | Shebang trong file không đổi interpreter đã chọn. |
| `bash -i` | Yêu cầu interactive mode. | Không có nghĩa có TTY hợp lệ. |
| `bash -l` hoặc `bash --login` | Yêu cầu login mode. | Không tự là interactive. |
| `bash --noprofile` | Không đọc login profile files theo option. | Không xóa mọi biến môi trường. |
| `bash --norc` | Không đọc `.bashrc` ở interactive mode theo option. | Không chứng minh `BASH_ENV` vô hiệu. |
| `bash --posix` | Yêu cầu POSIX mode với một số thay đổi semantics. | Không có nghĩa mọi Bash extension đều biến mất. |

Tùy chọn Bash thực tế còn có parsing rules và interactions giữa modes. Một lệnh được hỗ trợ trên một Bash version có thể khác trên shell mang tên `sh`.

### 13.1. `bash --version` tạo process khác

Khi chạy:

```bash
bash --version
```

ta thường khởi chạy một Bash process **mới** để in phiên bản; nếu PATH có Bash bản khác, thông tin không đại diện cho Bash parent. Trong một Bash session, dùng `$BASH_VERSION` để xác minh runtime phiên hiện tại.

### 13.2. Ghi lại argv của launcher khi có thể

Khi ứng dụng/scheduler gọi shell, cấu hình `Executable + argv` là nguồn chứng cứ chủ chốt:

```text
Executable = /bin/bash
Arguments  = ["--noprofile", "--norc", "-c", "..."]
```

Chỉ dựa vào kết quả `echo $SHELL` bên trong script không phản ánh các flags này.

## 14. Bảng startup files của Bash

Dưới đây là **mô hình thông dụng**, không bao phủ mọi distro, `bash` invoked as `sh`, SSH remote shell special cases hay POSIX mode.

| Loại Bash session | Tệp/nguồn Bash thường xem xét |
| --- | --- |
| Interactive login Bash | `/etc/profile` và file user đầu tiên tồn tại trong `~/.bash_profile`, `~/.bash_login`, `~/.profile`, trừ khi bị điều chỉnh bằng flags/policy. |
| Interactive non-login Bash | `~/.bashrc`, cùng system-wide hooks tùy distro. |
| Non-interactive Bash | Thường xét `BASH_ENV` nếu được đặt; không mặc định đọc `~/.bashrc`. |
| Bash invoked as `sh` | Quy tắc startup và POSIX compatibility khác, cần xem đúng mode/implementation. |
| Bash với `--noprofile` | Bỏ login profile files theo option. |
| Bash với `--norc` | Bỏ interactive `.bashrc` theo option. |

### 14.1. `.bash_profile` có thể tự nạp `.bashrc`

Một file login có thể chứa logic tương đương:

```bash
# Chỉ minh họa, KHÔNG sửa file thật.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

Khi đó interactive login Bash có thể gián tiếp chạy code trong `.bashrc`. Không thể nói "login shell chỉ đọc `.bash_profile`, không bao giờ `.bashrc`".

### 14.2. `BASH_ENV` cho non-interactive shell

Một Bash non-interactive session có thể nạp file được chỉ bởi biến môi trường `BASH_ENV` theo quy tắc Bash.

```text
Parent environment: BASH_ENV=/some/path/automation-init.sh
Launcher: bash -c '...'
```

Mã trong file đó có thể chạy trước command string. Không tự tin `--noprofile --norc` đã vô hiệu mọi startup source: cần xét **inherited environment** và cách Bash thực sự khởi tạo.

### 14.3. Startup code là code, không phải dữ liệu

Một profile có thể thay PATH, aliases/functions, in ra stdout hoặc chạy chương trình. Đừng `source` profile của người dùng không tin cậy để làm job "giống terminal". Thay vào đó, xác định environment dependencies tường minh.

## 15. Thí nghiệm Bash chỉ in hai cờ mode

Khi **đã chắc đây là Bash** và muốn chẩn đoán trong phiên đang chạy:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'argv0=%s\n' "$0"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

**Kết quả cần đọc riêng:**

- `interactive=yes` nói về Bash mode.
- `login=yes` nói về login mode.
- `stdin_tty=yes` nói về FD 0.
- `BASH_VERSION` nói về engine runtime.
- `argv0` nói về cách gọi được trình bày trong shell.

Không suy một trường từ trường khác. Ví dụ `bash -i -c ...` có thể interactive dù stdin không gắn terminal.

### 15.1. Không thực thi Bash snippet dưới `sh` khi không biết interpreter

`shopt` và `$BASH_VERSION` không được POSIX `sh` bảo đảm. Nếu đang debug sự cố "bad substitution", trước hết dùng câu lệnh POSIX đơn giản để thu `argv0`, `ps` hoặc kiểm tra shebang, rồi mới chạy Bash-specific probe trong Bash.

## 16. Thí nghiệm Bash: tạo child non-interactive không cần profile

Trên máy Linux hoặc macOS mà **đúng executable Bash đã được xác minh**, một thử nghiệm vô hại có thể gọi:

```bash
bash --noprofile --norc -c '
  printf "child version=%s\n" "$BASH_VERSION"
  case $- in
    *i*) printf "interactive=yes\n" ;;
    *)   printf "interactive=no\n" ;;
  esac
  if shopt -q login_shell; then
    printf "login=yes\n"
  else
    printf "login=no\n"
  fi
'
```

Đây là Bash child non-interactive bình thường; nhưng **`BASH_ENV` có thể được truyền từ parent**. Nếu cần kiểm thử một baseline environment sạch, người điều khiển thí nghiệm nên **loại biến startup này trước khi spawn**, không source profile lạ.

### 16.1. Phiên thử với environment tối giản

Trên một Linux test environment có `/usr/bin/env` và `/bin/bash`:

```sh
# Chỉ dành cho môi trường test có các executable này.
# /usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin \
#   /bin/bash --noprofile --norc -c 'printf "%s\n" "$BASH_VERSION"'
```

Các dòng comment cố ý **không khẳng định** đường dẫn tồn tại trên mọi distro/macOS. Trong test environment phù hợp, `env -i` loại hầu hết inherited variables, bao gồm `BASH_ENV`. Nó **không** thay account UID, filesystem trust, working directory hay OS policy.

### 16.2. Chú ý đối với CI

Không in toàn bộ `env` hoặc secrets chỉ để so môi trường. Chỉ ghi các trường **cần thiết đã che nhạy cảm**, và tạo test runner không có deploy secrets.

## 17. POSIX interactive mode và login semantics không đồng đều

POSIX shells có những quy tắc interactive mode và startup riêng; với `dash`/BusyBox ash, **không có một `shopt login_shell` portable**.

Một thí nghiệm tổng quát an toàn:

```sh
printf 'argv0=%s\n' "$0"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

Để xác định login behavior của một `sh` cụ thể, phải biết **implementation** và launcher invocation, không dựa vào một built-in chỉ có ở Bash.

### 17.1. Biến `ENV`

Trong một số POSIX-like interactive shell configurations, `ENV` có thể chỉ startup file. Cách áp dụng phụ thuộc implementation và mode. `ENV` không thể bị đồng nhất hoàn toàn với Bash `BASH_ENV`.

### 17.2. Cú pháp `"bad substitution"` là dấu hiệu, không phải chứng minh

Thông báo `bad substitution` có thể do script chứa cú pháp Bash/Zsh extension nhưng chạy qua `sh`, ví dụ một dạng parameter expansion không hỗ trợ. Tuy nhiên nó cũng có thể do lỗi quoting hoặc biến sai. Thu thập **tệp, dòng lỗi, interpreter thực và mode**, không sửa ngẫu nhiên bằng cách thay toàn bộ `sh` thành `bash`.

## 18. zsh: xác minh mode và startup thứ tự nào?

Trong zsh, biến `ZSH_VERSION` cho biết runtime zsh. Các startup files thường bao gồm:

| Mode zsh | Tệp thường được xét |
| --- | --- |
| Nhiều invocation zsh | System/user `.zshenv` theo rules và cấu hình. |
| Login zsh | `.zprofile` và `.zlogin` ở các thời điểm tương ứng. |
| Interactive zsh | `.zshrc`. |
| Non-interactive zsh | Không mặc định tương đương một interactive `.zshrc`. |

Các file system-level và biến `ZDOTDIR` có thể làm thay đổi đường dẫn hoặc thứ tự; `zsh -f` ảnh hưởng startup processing nhưng không nên coi như sandbox chống mọi system-level config.

### 18.1. Hỏi trực tiếp phiên hiện tại

Trong zsh:

```zsh
print -r -- "ZSH_VERSION=$ZSH_VERSION"

if [[ -o interactive ]]; then
  print -r -- 'interactive=yes'
else
  print -r -- 'interactive=no'
fi

if [[ -o login ]]; then
  print -r -- 'login=yes'
else
  print -r -- 'login=no'
fi
```

Cú pháp `[[ -o ... ]]` ở trên là **zsh-specific trong ví dụ**, không đưa vào một script POSIX `sh` mà không kiểm thử.

### 18.2. Shell mặc định của macOS không quyết định mọi script

Một người dùng macOS có zsh làm interactive shell nhưng một script `#!/bin/sh` vẫn do `/bin/sh` parse; một IDE task có thể gọi `bash -c`. Cần xem shebang/launcher cụ thể.

## 19. fish: hỏi mode bằng builtins riêng

Trong fish (nếu có cài):

```fish
echo "fish version: $version"
status is-interactive
echo "interactive check status: $status"
status is-login
echo "login check status: $status"
```

`status is-interactive`/`status is-login` trả status theo fish semantics, phù hợp dùng trong `if` của fish:

```fish
if status is-interactive
    echo interactive
else
    echo non-interactive
end
```

### 19.1. Không dùng Bash test để chẩn đoán fish

Fish không triển khai cú pháp POSIX shell như `if [ ... ]; then` và không có `$BASH_VERSION`. Trong một terminal fish, chạy `bash -c ...` vẫn tạo Bash child độc lập; kết quả của Bash child **không nói fish parent đang interactive hay login**.

## 20. Windows: CMD không có mô hình login shell giống Bash

CMD là Windows command interpreter; cần xác minh command processor, cách gọi `/C`, `/K`, `/D`, arguments và environment, không áp `login_shell` của Bash.

### 20.1. Một số phép chẩn đoán trong CMD

```bat
@echo off
echo COMSPEC=%ComSpec%
echo CMDLINE=%CMDCMDLINE%
echo CURRENT_DIR=%CD%
ver
```

- `%ComSpec%` thường là environment variable chỉ command processor, nhưng có thể do parent/launcher đặt.
- `%CMDCMDLINE%` là dynamic variable CMD cung cấp trong ngữ cảnh phù hợp, biểu thị command line dùng khởi tạo process.
- `%CD%` là current working directory.
- `ver` chủ yếu nói về **Windows OS version**, **không phải bản build riêng biệt của `cmd.exe`**.

### 20.2. CMD command-line options

| Option | Mục đích thường gặp |
| --- | --- |
| `/C` | Thực hiện command rồi kết thúc CMD process. |
| `/K` | Thực hiện command nhưng giữ CMD session. |
| `/D` | Bỏ thực thi AutoRun registry commands khi khởi tạo CMD. |
| `/Q` | Điều khiển echo theo CMD rules. |
| `/E:ON` / `/E:OFF` | Điều khiển command extensions. |
| `/V:ON` / `/V:OFF` | Điều khiển delayed environment expansion. |

Ví dụ chỉ để nhận biết cấu hình:

```bat
rem Không làm thay đổi registry/profile:
rem cmd.exe /D /C "echo child command completed"
```

`/D` **không xóa PATH, AutoRun của phần mềm khác hoặc environment do parent đã truyền**.

### 20.3. `%ComSpec%` không đủ xác nhận process thật

Nếu một job Windows bị gọi thông qua PowerShell hoặc một app khác, `%ComSpec%` có thể tồn tại trong environment nhưng command hiện tại **không hề được CMD phân tích**. Để xác nhận CMD, quan sát launcher action/parent process và test một builtin CMD trong đúng command context.

## 21. PowerShell: engine, edition và OS

Đối với PowerShell, bộ thông tin chuẩn trong **chính session đang chạy**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable
$PSHOME
```

- `$PSVersionTable.PSVersion`: phiên bản PowerShell engine/runtime.
- `$PSVersionTable.PSEdition`: edition, ví dụ `Desktop` hoặc `Core` tùy phiên bản.
- `$PSHOME`: directory của engine, **không phải home directory của user**.
- `$HOME`: biến PowerShell cho home directory người dùng.

### 21.1. Windows PowerShell 5.1 và PowerShell 7+ khác executable

| Loại | Executable thường gặp | Nền tảng |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Windows. |
| PowerShell 7+ | `pwsh.exe` trên Windows, `pwsh` trên Unix-like | Windows/Linux/macOS trong các phiên bản được hỗ trợ. |

Cài `pwsh` không tự thay `powershell.exe` trong Task Scheduler, shortcut hoặc Windows Terminal profile cũ.

### 21.2. Cách xác minh platform trong PowerShell 7+

```powershell
$IsWindows
$IsLinux
$IsMacOS
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
```

Các `$IsWindows`, `$IsLinux`, `$IsMacOS` **không phải automatic variables chuẩn của Windows PowerShell 5.1**. Nếu cần hỗ trợ 5.1, phải phân nhánh theo engine/version một cách có ý thức.

### 21.3. Phiên engine hiện tại khác binary tìm trong PATH

Trong PowerShell:

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
```

Kết quả có thể cho thấy các binary **có thể được tìm** từ phiên hiện tại, nhưng không thay `$PSVersionTable` để biết phiên đang parse script.

## 22. PowerShell `$Host` khác engine version

PowerShell host abstraction phản ánh host application cung cấp UI và runspace context.

```powershell
$Host.Name
$Host.Version
$PSVersionTable.PSVersion
```

`$Host.Version` không nên bị dùng như thay thế `$PSVersionTable.PSVersion`; chúng có thể thể hiện **hai thành phần khác nhau**.

Ví dụ terminal cá nhân, IDE-integrated console, remoting endpoint và hosted runspace có thể cung cấp host names/UI capabilities khác nhau dù dùng cùng engine.

### 22.1. `$PID` và process details

Trong PowerShell:

```powershell
$PID
Get-Process -Id $PID |
    Select-Object Id, ProcessName, Path
```

Kết quả `Path` có thể thiếu/không truy cập được ở một số OS/permission contexts. Nó giúp kiểm tra **process đang chạy**, còn `$PSVersionTable` mô tả **engine runtime**.

### 22.2. `$PSCommandPath` và `$PSScriptRoot`

Trong một script file:

```powershell
$PSCommandPath
$PSScriptRoot
Get-Location
```

- `$PSCommandPath`: path của script hiện tại trong ngữ cảnh hỗ trợ.
- `$PSScriptRoot`: directory chứa script.
- `Get-Location`: working directory của phiên.

Đừng nhầm directory chứa script với CWD. Trong interactive console, các biến script-specific có thể trống.

## 23. PowerShell: `-File`, `-Command`, `-NoProfile`, `-NonInteractive`

| Flag | Nghĩa | Điều không suy ra |
| --- | --- | --- |
| `-File` | Yêu cầu engine chạy một script file. | Không tự xác minh module/tool dependencies. |
| `-Command` | Phân tích và chạy command text theo PowerShell parser. | Không có nghĩa bash-like quoting trên mọi caller. |
| `-NoProfile` | Không nạp PowerShell profile scripts theo host semantics. | Không xóa inherited environment hoặc modules script tự import. |
| `-NonInteractive` | Dùng cho những context không yêu cầu prompt/interaction. | Không phải sandbox hạn chế filesystem/network. |
| `-NoLogo` | Giảm banner trong những context hỗ trợ. | Không tự loại mọi output khởi động. |
| `-ExecutionPolicy` | Áp dụng policy theo phiên Windows/context thích hợp. | Không là bảo đảm code đáng tin hay cross-platform policy. |

Với PowerShell 7+ đã được cài và command path đáng tin:

```powershell
# Chỉ minh họa invocation, không chạy script giả:
# pwsh -NoProfile -NonInteractive -File './job.ps1'
```

Nếu script yêu cầu PS7, gọi `powershell.exe` Windows 5.1 không tương đương.

### 23.1. `-Command` có thêm một parser boundary

Nếu parent là CMD, Bash hoặc một chương trình API, command string được **parent giải thích/quote** rồi **PowerShell parse lại**. Điều này khác việc gọi script file với arguments riêng.

Tránh ghép input chưa tin cậy vào `-Command` hoặc `Invoke-Expression`. Dùng `-File` và argument list được thiết kế rõ khi có thể.

### 23.2. Không thể suy PowerShell interactive chỉ từ `$Host.Name`

PowerShell không có một detector interactive đơn giản tương đương một cách hoàn hảo với Bash `$-` chữ `i`. Sự có mặt của host UI hoặc `$Host.Name` không chứng minh khả năng hỏi người dùng an toàn trong scheduler.

Để xác minh non-interactive invocation, xem **launcher arguments, host configuration và loại input/output**, sau đó test đường code cần interaction trong môi trường không có người dùng theo quy trình riêng. Đừng chạy `Read-Host` trên CI production chỉ để xem có prompt không: có thể treo job.

## 24. PowerShell profile: biết đúng file và host

PowerShell có các profile scopes như Current User/All Users và Current Host/All Hosts. Trong phiên:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Profile paths có thể khác giữa **Windows PowerShell 5.1 và PowerShell 7**, và giữa ConsoleHost/VS Code/host khác. File không tồn tại cũng là tình huống bình thường.

### 24.1. Đừng đọc/copy profile chỉ vì script thiếu PATH

Một profile có thể thay aliases/functions, PATH, module imports hoặc in output; phụ thuộc profile cá nhân làm automation khó tái tạo.

Khi dùng `-NoProfile`, cần chủ động cấu hình environment/job dependencies thay vì source nguyên profile để tái tạo máy developer.

### 24.2. Kiểm tra profile path không đồng nghĩa profile đã được chạy

`Test-Path $PROFILE` chỉ cho biết file tồn tại. Không thể suy profile đã được nạp nếu không biết host, flags, launcher và các dot-source/imports.

Trong điều tra, so sánh các phiên được **cấu hình có chủ đích** và thu timeline startup; không tự sửa file profile dùng chung để thêm log.

### 24.3. Bảo mật profile

Một profile script có thể thực thi mã trước prompt; vì vậy xác minh owner/permissions/trust của profile trước khi cho một account privileged hoặc CI agent nạp nó. `-NoProfile` chỉ giảm một nguồn tự nạp mã, không thay thế quyền tối thiểu.

## 25. CMD AutoRun và sự khác biệt với PowerShell profile

CMD có thể thực thi startup commands từ registry `Command Processor\AutoRun` trong những invocation phù hợp. Tùy chọn `/D` ngăn xử lý AutoRun cho CMD process đó.

PowerShell profile là **cơ chế riêng**. Một PowerShell job có thể được CMD gọi, do đó CMD AutoRun có thể chạy **trước khi PowerShell process được tạo** nếu launcher dùng CMD có AutoRun.

```text
Task Scheduler / CI launcher
          |
          +-- cmd.exe (có thể dùng AutoRun theo config)
                    |
                    +-- pwsh.exe -NoProfile -File job.ps1
```

`pwsh -NoProfile` không quay ngược thời gian để hoàn tác code mà CMD parent đã chạy. Khi chẩn đoán, xem **toàn bộ chain**, không chỉ process cuối.

## 26. Nhận diện launcher theo process tree, không chỉ một PID

Sơ đồ thường thấy:

```mermaid
flowchart TD
    A["CI Runner / Scheduler / SSHD"] --> B["Shell wrapper"]
    B --> C["Script interpreter"]
    C --> D["Native tool"]
```

Cùng một lệnh cuối có thể được thực thi sau nhiều tầng parser và environment:

```text
CI runner -> /bin/bash -e -c '...'
Terminal -> zsh -> bash script.sh
Task Scheduler -> cmd.exe /D /C -> pwsh -File
SSH server -> user shell -c -> script
Container runtime -> /bin/sh -c -> app
```

### 26.1. Dấu hiệu cần lấy ở từng cạnh

- Executable path, arguments và working directory.
- User/group/security token.
- Inherited environment, đặc biệt `PATH`, `BASH_ENV`, `PSModulePath`.
- Tín hiệu/TTY/console handles.
- Profile/startup file được nạp theo mode.
- Exit status và stdout/stderr ownership.

### 26.2. `ps -p "$PPID"` có giới hạn

Trong Bash/POSIX-like shell, `$PPID` có thể cho biết parent theo shell semantics, nhưng process cha có thể đã exit/reparent, hoặc PID namespace làm quan sát khác. Đừng dùng một parent PID snapshot để khẳng định toàn bộ launch history.

## 27. SSH: phiên login khác remote command

Một người có thể chạy:

```text
ssh remote-host
```

để có một phiên remote interactive; hoặc:

```text
ssh remote-host 'some-command'
```

để yêu cầu thực thi một remote command. Hai hình thức thường khác nhau về PTY, interactive mode, login mode, environment và startup files.

### 27.1. Đừng suy login/nonlogin từ chữ SSH

SSH server configuration, account shell, forced commands, `sshd` implementation, PAM, subsystem và các chính sách riêng có thể thay behavior. Bash còn có những special cases liên quan remote noninteractive shells trong môi trường xác định.

Bản chẩn đoán phải ghi **shell executable/version/mode thực ở remote**, không dùng mode của shell local để kết luận.

### 27.2. Thêm một lớp quoting

Khi local Bash gọi `ssh host "command with arguments"`, shell local parse command string trước, rồi remote shell parse lại theo cơ chế SSH server. Nếu lệnh chạy PowerShell từ remote shell, có thể thêm một parser nữa.

Tách code khỏi dữ liệu, tránh ghép input chưa tin cậy vào chuỗi lệnh remote; dùng các APIs/transport phù hợp và kiểm tra remote exit status.

### 27.3. SSH TTY không tự chứng minh login shell

`ssh -t` yêu cầu allocation pseudo-terminal theo context; nó không biến mọi remote command thành login shell hoặc không vô hiệu startup hooks.

## 28. Cron: thường non-interactive và environment tối giản

Một cron implementation có thể gọi command thông qua shell được cấu hình (thường `/bin/sh` nếu không thay) và cung cấp một tập environment tối giản. Vì vậy:

```cron
SHELL=/bin/sh
# Một dòng lịch/command chỉ mang tính mô tả, không cài crontab ở đây.
```

Nếu script dựa vào Bash arrays, `[[ ... ]]` hoặc Bash-specific substitutions mà cron dùng `/bin/sh`, lỗi có thể xuất hiện ngay cả khi người dùng mở Bash tương tác để thử.

### 28.1. Những điều phải xác minh

- Implementation cron và command shell thực.
- Account chạy cron.
- `SHELL`, `HOME`, `PATH`, locale/timezone được cron thiết lập.
- CWD thực của process.
- Script có shebang không và được gọi như thế nào.
- `BASH_ENV` có được truyền cho Bash child không.
- Log stdout/stderr và exit code.
- Thời điểm trigger so với thời điểm script thực bắt đầu.

### 28.2. Không “sửa” bằng cách source `.bashrc` tùy tiện

`.bashrc` có thể chứa code interactive, aliases, prompts hoặc PATH do user khác sửa. Dùng cấu hình job tường minh thay vì tự nạp toàn bộ profile để “cho giống terminal”.

## 29. systemd: service không nhất thiết chạy qua shell

Trong một service unit thông thường, `ExecStart` gọi executable theo syntax và rules của systemd. Nó **không mặc định** parse toàn bộ lệnh bằng `/bin/sh -c` như người quen dùng Bash có thể nghĩ.

Nếu unit có:

```ini
[Service]
ExecStart=/usr/local/bin/worker
```

thì không mặc định có Bash login, `.bashrc` hoặc Bash `BASH_ENV` ở giữa.

Nếu unit chủ động gọi:

```ini
[Service]
ExecStart=/bin/sh -c 'exec /usr/local/bin/worker'
```

mới xuất hiện một shell process với mode/phân giải tương ứng. Hai ví dụ chỉ minh họa cú pháp, **không là service hoàn chỉnh để triển khai**.

### 29.1. Điều cần chẩn đoán

- Exact `ExecStart` command line.
- `User`, `WorkingDirectory`, `Environment`/`EnvironmentFile`.
- Service manager là system hay user instance.
- Có `ExecStartPre`/wrapper không.
- Process thực đang chạy và các children.
- Journal/log, exit status và service type/restart policy.

**Đừng sửa systemd unit của dịch vụ thật chỉ để xem shell nào chạy.** Dùng công cụ chỉ đọc theo quyền được cấp hoặc cấu hình demo riêng trong môi trường thử.

### 29.2. `EnvironmentFile` không phải Bash `source`

Một `EnvironmentFile` của systemd có cú pháp/parsing riêng; không được coi nó tương đương chạy `. file` trong Bash. Nhầm lẫn này vừa tạo lỗi portability vừa có thể biến data thành code nếu người viết tự source file đó.

## 30. CI: shell được job runner chọn, không phải shell bạn quen

Trong CI, một bước `run` có thể được thực thi bởi shell do runner chọn và truyền thêm options, ví dụ đặt `-e` hoặc `-o pipefail` tùy provider/platform.

### 30.1. Cùng YAML, khác parser

Một job Linux có thể dùng Bash, một job Windows PowerShell, một job Windows CMD, và một job container lại dùng `/bin/sh` vì image không có Bash. Điều này phụ thuộc provider, action type và cấu hình `shell:` cụ thể.

Đừng suy các expression như `$VAR`, `$env:VAR`, `%VAR%` đều hợp lệ trong mọi CI steps.

### 30.2. Vấn đề profile và PATH

CI runner có thể dùng `--noprofile --norc`, `-NoProfile` hoặc một wrapper khác; không nên dựa vào profile của developer. PATH có thể thay khi activate virtualenv, tải toolchain hoặc chạy action.

### 30.3. Phân loại đúng lỗi

| Triệu chứng | Giả thuyết cần thử |
| --- | --- |
| `bad substitution` | Script Bash extension bị chạy dưới `sh`/shell khác. |
| `shopt: not found` | Không phải Bash hoặc lệnh chạy trong subshell khác. |
| `Get-Command: not found` | Đang ở Bash/CMD thay vì PowerShell. |
| `pwsh: command not found` | PowerShell 7 không có trên PATH của runner. |
| `powershell.exe` không có | Đang trên Unix hoặc image khác. |
| Profile function biến mất | CI không nạp profile hoặc host/edition khác. |
| File tồn tại nhưng không thực thi | Unix execute bit/shebang/permissions, mount options. |
| `no such file or directory` dù file có | Sai interpreter path, CRLF shebang hoặc loader dependency. |

Cần thu đúng executable/argv/mode trước khi thay toolchain.

## 31. Containers: PID 1, `ENTRYPOINT`, `CMD` và `docker exec`

Trong Linux container:

- `ENTRYPOINT` exec form có thể chạy executable trực tiếp.
- `ENTRYPOINT` shell form thường dùng `/bin/sh -c` theo Dockerfile semantics thông dụng.
- PID 1 trong container có thể là shell, init helper hoặc ứng dụng.
- `docker exec` tạo process **mới** trong container, không thay đổi process chính.

### 31.1. Vì sao `docker exec -it` không chứng minh entrypoint interactive?

Một lệnh chẩn đoán vào container bằng shell tương tác là **một process khác**. Nó có thể nạp startup files riêng, dùng TTY và environment khác process PID 1.

Do đó:

```text
docker exec -it my-container /bin/bash
```

nếu thành công, chỉ chứng minh Bash mới có thể chạy bên trong container; **không chứng minh PID 1 được khởi tạo bằng Bash**, không xác nhận version/mode của process chính.

Không chạy lệnh này trên container không thuộc quyền của bạn chỉ để thu thập bằng chứng.

### 31.2. Image tối giản không có shell

Distroless/scratch images có thể không chứa `/bin/sh`, Bash, `ps` hoặc `cat`. Không giải quyết bằng cách chỉnh image production ngay lập tức; hãy dùng image/debug environment có quyền và phạm vi phù hợp.

### 31.3. PID namespace và process identity

PID 1 trong container có thể là PID khác khi nhìn từ host. Nếu dùng `--pid=host` hoặc share PID namespace, quan sát lại có semantics khác. Không gửi signal tới PID đoán hoặc dừng container chỉ để xem mode.

## 32. WSL, Git Bash, MSYS2 và Windows Terminal

Trên Windows có thể có nhiều môi trường nhìn giống shell Unix:

| Môi trường | Shell thường gặp | Những điều cần xác minh |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Engine Desktop, host, startup profile. |
| PowerShell 7 trên Windows | `pwsh.exe` | Engine Core, Windows paths, profile. |
| CMD | `cmd.exe` | `/D`, `/C`, `/K`, AutoRun, PATH/PATHEXT. |
| WSL distribution | Bash/zsh/sh/pwsh **Linux process** | Distro, executable, Linux mounts, startup mode. |
| Git Bash/MSYS2 | Bash trong runtime tương thích trên Windows | Path conversion, toolchain, Bash version. |
| Windows Terminal | Terminal UI chạy một trong nhiều shells | Profile UI không chứng minh script interpreter. |

Một script Bash chạy qua Git Bash không đồng nghĩa chạy trong WSL Linux. Một `pwsh.exe` Windows được gọi từ WSL vẫn là process Windows, với environment/path translation boundaries riêng.

### 32.1. Kiểm tra đúng interpreter khi giao thoa

Nếu CI hoặc IDE dùng `bash`, hỏi:

1. `bash` được tìm ở đâu trong **launcher PATH**?
2. Bash là binary Linux trong WSL hay MSYS/Git Bash ở Windows?
3. Shell có interactive/login mode không?
4. `/bin/sh`, `/usr/bin/env` và filesystem paths được giải thích trong môi trường nào?
5. Child native tools có cùng runtime/OS view không?

Đừng dùng một câu trả lời như “terminal tên Bash” làm kết luận đầy đủ.

## 33. Shebang và invocation: ai thắng khi chọn interpreter?

Một script có dòng đầu:

```sh
#!/usr/bin/env bash
```

thường yêu cầu OS launcher qua `env` để tìm `bash` trong `PATH` tại runtime trên Unix-like systems.

Một script khác:

```sh
#!/bin/sh
```

yêu cầu `/bin/sh` khi được OS chạy trực tiếp theo shebang handling.

### 33.1. Các cách gọi khác nhau

| Invocation | Ai chọn interpreter? |
| --- | --- |
| `./script.sh` trên Unix | OS/shebang (nếu file executable, mount và format cho phép). |
| `bash script.sh` | Binary Bash được gọi; không dùng shebang để chọn interpreter. |
| `sh script.sh` | Binary `sh` được gọi. |
| `source script.sh` trong Bash | **Bash hiện tại** đọc/execute file trong scope hiện tại. |
| `. script.sh` trong POSIX shell | **Shell hiện tại** dot-source file theo shell semantics. |
| `pwsh -File script.ps1` | PowerShell engine được gọi đọc script. |
| `& ./script.ps1` trong PowerShell | PowerShell invocation theo engine/provider/policy. |

### 33.2. `#!/usr/bin/env bash` phụ thuộc PATH

Nếu PATH có Bash giả hoặc bản không mong muốn ở đầu, `/usr/bin/env` có thể tìm nhầm binary. Đây là tradeoff giữa portability và executable provenance. Với môi trường kiểm soát chặt, **pin trusted interpreter path** theo OS/image có thể phù hợp hơn.

### 33.3. BOM/CRLF có thể phá shebang Unix

Dòng đầu file có UTF-8 BOM hoặc CRLF có thể làm kernel/interpreter lookup không hiểu `#!` hay tên interpreter đúng, tùy platform. Một lỗi `bad interpreter` hoặc `not found` khi file vẫn tồn tại thường cần kiểm tra **bytes dòng đầu và line endings**, không chỉ chmod hoặc PATH.

Với PowerShell 7 đa nền tảng, UTF-8 không BOM + LF thường hữu ích cho `.ps1` có shebang; legacy Windows PowerShell 5.1 lại có khác biệt encoding cần test riêng.

## 34. Quyền thực thi không phải shell mode

Trên Unix-like:

- File có execute bit là một điều kiện để OS chạy file trực tiếp.
- `bash script.sh` thường chỉ cần Bash có quyền **đọc** nội dung file.
- `./script.sh` còn cần path/shebang/filesystem mount cho phép.
- Một file executable không đảm bảo shell ở login mode.
- File thiếu execute bit không làm Bash runtime đổi version.

Trên Windows, `.cmd`, `.bat`, `.exe` và `.ps1` có invocation/association/policy khác. Không dùng `chmod +x` như một cách sửa portable cho mọi platform.

## 35. PATH, alias và command hash khi chẩn đoán nhầm executable

Nếu job thực sự dùng Bash, kiểm tra:

```bash
type -a bash
type -a sh
command -v bash
```

Những phép trên giúp xem shell **hiện tại** có thể phân giải command names ra sao, nhưng không chứng minh interpreter của một process đã được tạo từ trước.

### 35.1. Bash có command hash table

Bash có thể ghi nhớ đường dẫn executable đã tìm. Khi PATH bị thay hoặc file chuyển, cache có thể làm chẩn đoán bất ngờ. `hash` và `hash -r` (Bash builtin) liên quan cơ chế này trong phiên hiện tại; chúng **không sửa binary** hay làm PATH an toàn.

### 35.2. PowerShell có thứ tự phân giải riêng

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

Kết quả có thể có aliases/functions/cmdlets/applications. Không nhầm native binary với tên function cùng chữ.

### 35.3. Tránh executable shadowing trong CI

Một PATH có repo-local bin hoặc `.` ở đầu có thể chọn executable do PR kiểm soát. Khi cần interpreter đáng tin cho privileged job, dùng binary được provision và xác minh; không tự chạy `bash` hoặc `pwsh` từ untrusted workspace.

## 36. Mode có thể thay environment và output

Một shell interactive thường có các hành vi chỉ phù hợp với người dùng:

- In prompt hoặc welcome/banner.
- Bật command history, completion, aliases.
- Nạp RC/profile, toolchain shims.
- Có TTY, job control hoặc terminal signals.
- Chuyển màu output.

Một shell non-interactive/automation cần:

- stdout/stderr ít noise, có contract rõ.
- Exit status đáng tin.
- Không hỏi `read`, `Read-Host` hoặc password prompt vô thời hạn.
- Không nạp code từ profile không tin cậy.
- Có PATH, CWD, locale và dependencies tường minh.

### 36.1. Profile output có thể phá JSON protocol

Nếu wrapper startup in:

```text
Welcome to my terminal!
```

trước khi script xuất JSON, một program khác đọc stdout có thể parse fail. Lý do không nằm ở JSON serializer mà ở **startup mode/profile side effects**.

### 36.2. Pipeline exit status khác nhau theo shell

Bash có `pipefail` tùy option; POSIX `sh` không bảo đảm có. PowerShell pipeline truyền objects với error streams riêng; native exit code cần `$LASTEXITCODE`. CMD có `ERRORLEVEL` và parser riêng.

Đổi shell có thể làm **cùng text** trả code khác, ngay cả khi output nhìn tương tự.

## 37. Exit code, failure và trace: lấy bằng chứng đúng

Trong Bash:

```bash
printf 'hello\n'
rc=$?
printf 'last exit status=%s\n' "$rc"
```

Trong PowerShell:

```powershell
$?
$LASTEXITCODE
```

Trong CMD:

```bat
echo Hello
echo ERRORLEVEL=%ERRORLEVEL%
```

**Giới hạn:**

- `$?` trên Bash là status của pipeline/command vừa hoàn tất, bị thay bởi lệnh tiếp theo; thu ngay nếu cần.
- `$LASTEXITCODE` trong PowerShell thường dành cho native commands/những invocation có semantics tương ứng, không phải exit status của mọi cmdlet.
- `%ERRORLEVEL%` trong CMD có thể bị ảnh hưởng bởi expansion timing, đặc biệt trong parenthesized blocks; khi cần trong batch, hiểu delayed expansion và `if errorlevel`.
- Không có một exit code mang cùng ý nghĩa hoàn toàn trên mọi shell/tool.

### 37.1. Tracing có thể làm lộ secrets

Bash `set -x`, PowerShell tracing hoặc logging mức debug có thể ghi đối số, environment values hay credential fragments. Không bật tracing trên job production đang mang secrets chỉ để xác định version/mode.

Tốt hơn bắt đầu bằng **fingerprint tối thiểu đã loại dữ liệu nhạy cảm**.

## 38. Fingerprint tối thiểu, an toàn cho Bash

Khi script chắc chắn được Bash chạy, có thể thêm đoạn **read-only** ở đầu, gửi diagnostics sang stderr để không làm bẩn stdout protocol:

```bash
printf 'shell=Bash version=%s\n' "$BASH_VERSION" >&2
printf 'pid=%s bashpid=%s\n' "$$" "$BASHPID" >&2
printf 'argv0=%s\n' "$0" >&2

case $- in
    *i*) interactive=yes ;;
    *)   interactive=no ;;
esac

if shopt -q login_shell; then
    login=yes
else
    login=no
fi

printf 'interactive=%s login=%s\n' "$interactive" "$login" >&2
printf 'stdin_tty=%s\n' "$([ -t 0 ] && printf yes || printf no)" >&2
```

### 38.1. Không dùng đoạn Bash fingerprint dưới POSIX `sh`

`$BASH_VERSION`, `$BASHPID` và `shopt` không portable. Nếu đặt trong file chỉ có shebang `/bin/sh`, probe có thể sinh thêm lỗi gây nhiễu. Hãy dùng một POSIX probe giản lược hoặc sửa rõ yêu cầu Bash.

### 38.2. Đừng log toàn bộ PATH với secrets context

PATH thường ít nhạy cảm hơn credentials nhưng có thể lộ usernames/đường dẫn nội bộ. Nếu cần đo PATH, báo hash/trạng thái relative entries hoặc log trong hệ bảo vệ phù hợp. Tuyệt đối không dùng `env` hoặc `printenv` toàn bộ làm diagnostic public trên CI có secrets.

## 39. Fingerprint tối thiểu cho PowerShell

Trong một script PowerShell đã biết engine:

```powershell
$engine = $PSVersionTable.PSVersion.ToString()
$edition = $PSVersionTable.PSEdition
$hostName = $Host.Name
$processId = $PID
$scriptPath = $PSCommandPath

[pscustomobject]@{
    EngineVersion = $engine
    Edition       = $edition
    HostName      = $hostName
    ProcessId     = $processId
    ScriptPath    = $scriptPath
    CurrentFolder = (Get-Location).Path
} | ConvertTo-Json -Compress
```

**Dữ liệu output:** không in arguments/secrets, không tự import module hoặc sửa profile. Kết quả từ `$PSVersionTable` trong phiên này đáng tin hơn việc gọi `pwsh --version` từ một binary khác trên PATH.

### 39.1. Không có `IsInteractive` tuyệt đối cho mọi host

PowerShell remoting, VS Code host, CI runspace và custom hosts có thể có UI khác nhau. Nếu cần phân biệt khả năng hỏi người dùng, thiết kế automation **không phụ thuộc prompt** và test invocation `-NonInteractive` cụ thể, thay vì suy từ `$Host.UI.RawUI`.

### 39.2. stdout có phải dành cho dữ liệu máy đọc?

Nếu script là một JSON API/CLI, fingerprint nên đi vào **stderr hoặc logger nội bộ**, không trộn một document diagnostic vào stdout làm parser thất bại. Mẫu trên in JSON vì là **ví dụ chẩn đoán**, không phải một library function gắn vào mọi pipeline.

## 40. Fingerprint tối thiểu cho CMD

Một batch script test có thể in:

```bat
@echo off
echo SHELL=CMD
echo PROCESS_CMDLINE=%CMDCMDLINE%
echo WORKDIR=%CD%
ver
```

Nếu batch nằm trong một parenthesized block và dùng environment variables thay đổi giữa các lệnh, cần hiểu CMD expansion timing; đây là ví dụ đơn giản không có block.

### 40.1. Giới hạn bảo mật

`%CMDCMDLINE%` có thể chứa command arguments nhạy cảm. Trong CI production, **không ghi nguyên command line vào log công khai**. Khi thu thập cho incident response, dùng logging đã kiểm soát quyền truy cập hoặc chỉ ghi launcher identifier/flags không nhạy cảm.

### 40.2. `ver` không thay executable provenance

`ver` trả thông tin Windows version; không chứng minh shell bị launch từ đường dẫn đáng tin hay CMD AutoRun không chạy trước đó. Cần đối chiếu launcher, process path, flags `/D` và environment.

## 41. Chẩn đoán khác nhau giữa terminal và scheduler

Giả sử câu lệnh chạy tốt trong terminal nhưng fail trong cron:

```text
Developer terminal:
    zsh interactive login
       └── bash script.sh

Cron:
    /bin/sh -c 'script.sh'
       └── interpreter do shebang hoặc invocation quyết định
```

Những khác biệt có thể là:

1. Cron không dùng Bash để parse command string.
2. Script được gọi trực tiếp hay thông qua `sh`?
3. PATH của cron thiếu executable hoặc chọn bản khác.
4. Chương trình cần config được nạp qua `.zprofile` hoặc `.bashrc`.
5. Home/CWD khác, file tương đối không tìm thấy.
6. Account không có quyền execute/read.
7. Locale/encoding khác làm parse dữ liệu sai.
8. Bash `BASH_ENV` chỉ có ở một context.
9. TTY/interactive mode khác.
10. Output/errors không được thu nên chẩn đoán sai.

**Sửa bằng cách chuyển job sang một interpreter xác định và khai báo environment cần thiết**, không chỉ gọi source profile cá nhân rồi hy vọng mọi thứ giống terminal.

## 42. Tình huống: `bad substitution` trên Ubuntu

**Triệu chứng:**

```text
script.sh: Bad substitution
```

Script dùng cú pháp Bash-only nhưng job gọi:

```text
sh script.sh
```

Trên hệ mà `/bin/sh` là dash, script có thể fail.

### 42.1. Trình tự kiểm tra

1. Xác nhận exact command line của scheduler/CI.
2. Kiểm tra script có Bash-specific syntax không.
3. Nếu script chỉ cần POSIX sh, sửa cú pháp theo POSIX và test dash/ash phù hợp.
4. Nếu script thật sự yêu cầu Bash, gọi interpreter Bash đáng tin và nêu `#!/usr/bin/env bash` hoặc path tường minh theo policy.
5. Kiểm tra executable/version và PATH.
6. Xác nhận CI sử dụng đúng shell setting, không chỉ sửa dòng shebang trong file khi job vẫn gọi `sh file`.

**Không kết luận** mọi `bad substitution` đều do dash; error text là điểm bắt đầu điều tra, cần chứng cứ parser.

## 43. Tình huống: script có Bash shebang nhưng vẫn chạy bằng `sh`

Một file:

```sh
#!/usr/bin/env bash
# ... Bash syntax ...
```

nhưng launcher dùng:

```text
sh ./job.sh
```

Interpreter `sh` đã được chọn **tường minh**. Shebang giờ chỉ là một comment ở đầu file theo shell parser; không được OS dùng để chọn Bash.

Sửa đúng tầng: chỉnh launcher để **chạy file trực tiếp** theo shebang khi quyền/mount cho phép, hoặc gọi **Bash executable** theo đường tin cậy và truyền script path.

## 44. Tình huống: PowerShell 7 có trên máy nhưng task vẫn chạy 5.1

**Triệu chứng:** script có cú pháp PS7 nhưng Scheduled Task chạy lỗi dù `pwsh --version` trong terminal cho thấy PS7.

Cần kiểm tra:

- Task Action gọi `powershell.exe` hay `pwsh.exe`?
- `Get-Process -Id $PID` và `$PSVersionTable` **trong chính job** cho kết quả gì?
- Task user và PATH có biết `pwsh` không?
- Script có `#requires -Version` phù hợp không?
- Module/assembly có yêu cầu edition/OS riêng không?
- Job có chạy `-NoProfile` và thiếu một dependency từ profile không?

Đổi PATH của terminal hiện tại **không tự sửa** Task Scheduler Action. Cần cấu hình executable/arguments tại task đã được chủ sở hữu phê duyệt.

## 45. Tình huống: SSH thấy PATH khác giữa đăng nhập và chạy lệnh từ xa

**Triệu chứng:** mở terminal qua SSH thấy `deploy-tool`, nhưng chạy remote command một dòng thì không thấy.

Các giả thuyết:

- Login vs non-login shell.
- Interactive vs non-interactive mode.
- `.profile`/`.bashrc`/`.zshenv` được nạp khác nhau.
- `BASH_ENV`/`ENV` hoặc login startup special cases.
- SSH server truyền environment khác.
- PATH trong profile chỉ được thêm ở interactive branch.
- Shell được gọi là `/bin/sh` thay vì Bash.
- Command được chạy bởi một SSH subsystem riêng.

Giải pháp là xác minh remote executable/version/mode và khai báo PATH/toolchain tại **remote job launcher**, không chỉ tự sửa `.bashrc`.

## 46. Tình huống: Docker container có Bash nhưng entrypoint là `sh`

Dockerfile:

```dockerfile
ENTRYPOINT myapp --serve
```

Với Linux Dockerfile thông dụng, shell form thường gọi `/bin/sh -c ...`. Một người `docker exec -it ... bash` rồi thấy `$BASH_VERSION` không chứng minh entrypoint chạy Bash.

Các bước:

1. Xem effective image/container entrypoint config bằng công cụ được phép.
2. Xác định shell form hay exec form.
3. Quan sát PID 1, arguments và executable trong namespace.
4. Kiểm tra ứng dụng/script có Bash-only syntax không.
5. Sửa invocation/exec form hoặc wrapper theo yêu cầu vận hành.
6. Test shutdown signals và exit status nếu shell nằm ở PID 1.

**Đổi shell có thể thay cả signal forwarding/lifecycle**, không chỉ parser. Không chỉnh entrypoint production chỉ để một Bash extension hoạt động.

## 47. Quy trình chẩn đoán theo thứ tự tối thiểu

```mermaid
flowchart TD
    A["Bắt đầu: lỗi chỉ xảy ra trong một context?"] --> B["Ghi launcher executable + argv + user + cwd"]
    B --> C["Xác minh engine thực trong process lỗi"]
    C --> D["Xác minh version và OS"]
    D --> E["Xác minh interactive/login/command mode"]
    E --> F["Xác minh startup/profile và environment"]
    F --> G["Xác minh interpreter của script + PATH"]
    G --> H["Lặp lại trên sandbox với cùng invocation"]
    H --> I["So sánh exit code, stdout/stderr và side effects"]
    I --> J["Sửa đúng tầng, đưa regression test vào CI"]
```

### 47.1. Không nên bắt đầu bằng thay hàng loạt cấu hình

Một số thao tác thường che nguyên nhân:

- `chmod -R 777` để hết lỗi execute.
- `export PATH=...` cho mọi users.
- `source ~/.bashrc` từ CI.
- `Set-ExecutionPolicy Bypass` toàn hệ.
- `exec bash` trong production service.
- Thay `/bin/sh` symlink hệ thống.
- Thêm `-i` để script nhìn như interactive.
- Gửi SIGKILL để dọn tiến trình bị nghi.

Các thao tác này có thể tạo tác dụng phụ bảo mật/vận hành lớn hơn lỗi ban đầu.

### 47.2. Kiểm tra giả thuyết nhỏ nhất có thể

Nếu nghi script Bash-only đang chạy trong dash, đầu tiên xác minh **exact launcher command** và chạy một child test bằng interpreter mong muốn trong môi trường cô lập. Không cần sửa `.profile`, shell mặc định hoặc system symlinks.

## 48. Bảng phân biệt những câu dễ trả lời sai

| Câu hỏi | Câu trả lời đúng mức |
| --- | --- |
| `$SHELL=/bin/bash` có chứng minh đang trong Bash? | **Không.** Thường là inherited/default shell information. |
| `bash --version` là version của shell cha? | **Không nhất thiết.** Có thể là Bash khác được tìm qua PATH. |
| Script có shebang Bash thì `sh script.sh` sẽ dùng Bash? | **Không.** `sh` đã được chỉ định tường minh. |
| Có TTY nghĩa là Bash interactive? | **Không nhất thiết.** Phải kiểm tra mode của shell. |
| Bash interactive luôn login? | **Không.** Hai trục khác nhau. |
| Bash non-interactive luôn không đọc startup files? | **Không.** Xét `BASH_ENV` và invocation specifics. |
| `shopt -q login_shell` dùng cho mọi `/bin/sh`? | **Không.** Là Bash builtin. |
| `ps -p $$` trong Bash subshell luôn xem subshell? | **Không.** `$$` có semantics riêng; xem `$BASHPID`. |
| `$Host.Version` là PowerShell engine version? | **Không mặc định.** Xem `$PSVersionTable.PSVersion`. |
| `pwsh -NoProfile` có loại mọi inherited config? | **Không.** Chỉ phạm vi PowerShell profile loading. |
| `cmd /D` xóa PATH/AutoRun của mọi phần mềm? | **Không.** Chỉ xử lý CMD AutoRun theo option. |
| `docker exec ... bash` xác nhận PID 1 là Bash? | **Không.** Đây là process mới. |
| systemd `ExecStart` luôn qua `/bin/sh -c`? | **Không.** Shell chỉ xuất hiện nếu được gọi phù hợp. |
| `ssh -t` biến remote shell thành login mode? | **Không có bảo đảm chung.** PTY và login mode là hai thứ. |

## 49. Checklist khi thu chứng cứ

- [ ] Xác định OS, container/namespace và host thực.
- [ ] Có launcher executable path và arguments không?
- [ ] Biết process nào **thực sự parse** command bị lỗi?
- [ ] Tách terminal emulator, shell, script interpreter và OS?
- [ ] Không dùng `$SHELL`/`ComSpec` làm bằng chứng duy nhất?
- [ ] Kiểm tra engine version trong **phiên đang bị lỗi**?
- [ ] Phân biệt Bash `$BASH_VERSION` với lệnh `bash --version`?
- [ ] Biết PID/PPID và giới hạn của process snapshot?
- [ ] Bash subshell có dùng `$BASHPID` khi phù hợp?
- [ ] Nếu `/bin/sh`, đã xác định implementation?
- [ ] Đã kiểm tra script invocation có override shebang?
- [ ] Đã phân biệt interactive, login và TTY?
- [ ] Với Bash có `case $-` và `shopt -q login_shell`?
- [ ] Với zsh có kiểm tra version/mode riêng?
- [ ] Với fish có dùng `status is-interactive/is-login`?
- [ ] Với PowerShell có `$PSVersionTable` và `$Host.Name`?
- [ ] Với PowerShell job có xác nhận `powershell.exe` vs `pwsh`?
- [ ] Với CMD có xác nhận `/C`, `/K`, `/D`, AutoRun context?
- [ ] Biết profile/startup files nào có thể được đọc?
- [ ] Đã xem `BASH_ENV`/`ENV`/`ZDOTDIR` khi liên quan?
- [ ] Không tự `source`/dot-source config chưa tin cậy?
- [ ] PATH/CWD/user/permissions của scheduler đã được xác minh?
- [ ] Phân biệt login SSH, remote command và remote subsystem?
- [ ] systemd `ExecStart` có gọi shell tường minh?
- [ ] Trong Docker, PID 1/ENTRYPOINT khác `docker exec`?
- [ ] Đã kiểm tra CRLF/BOM, shebang path và executable bit?
- [ ] Đã kiểm tra exit code và stdout/stderr đúng shell?
- [ ] Không log secrets/argv chưa che khi chẩn đoán?
- [ ] Reproduce được ở test context với invocation tương đương?
- [ ] Giải pháp chỉ sửa đúng tầng và có regression test?

## 50. Bài thực hành

### Bài A — Tách terminal và shell

Một người mở Windows Terminal và nói đang dùng "Windows Terminal shell". Hãy giải thích những process nào có thể được chạy trong tab và cách kiểm tra shell/engine thật.

### Bài B — `$SHELL` không đủ

Một process Bash có `$SHELL=/bin/zsh`. Vì sao không mâu thuẫn? Hãy đưa ra hai cách thu dấu hiệu Bash runtime tốt hơn.

### Bài C — `bash --version` khác `$BASH_VERSION`

Một job bị lỗi do Bash cũ, nhưng người dùng chạy `bash --version` trong terminal thấy Bash mới. Nêu ít nhất bốn lý do có thể dẫn tới khác biệt.

### Bài D — `$$` với `$BASHPID`

Trong Bash subshell, `$$` và `$BASHPID` có thể khác nhau thế nào? Nếu dùng `ps -p $$`, bạn có thể đang quan sát process nào?

### Bài E — POSIX `sh` thực là gì?

Trên Linux có `/bin/sh -> dash`, nhưng tài khoản login shell là Bash. Một script `#!/bin/sh` chạy trực tiếp nên được parse theo gì? Cách gọi `bash script.sh` thay đổi điều gì?

### Bài F — Shebang bị bypass

Script có `#!/usr/bin/env bash`, runner gọi `sh ./script.sh`. Vì sao shebang không chọn interpreter? Đưa ra cách sửa đúng launcher.

### Bài G — Interactive flag

Phân tích `case $- in *i*) ...` trong Bash. Vì sao chỉ có `$PS1` hoặc TTY không đủ xác định shell interactive mode?

### Bài H — Login shell

So sánh `bash -l`, `bash -i` và `bash -i -l`. Dùng Bash builtin nào để kiểm tra login mode? Có thể noninteractive login không?

### Bài I — Bash startup matrix

Liệt kê startup files thường dùng cho interactive login, interactive non-login và noninteractive Bash. Vì sao `.bash_profile` có thể làm `.bashrc` được đọc?

### Bài J — `BASH_ENV`

Một job CI gọi `bash --noprofile --norc -c '...'` nhưng parent có `BASH_ENV` trỏ vào workspace không tin cậy. Điều gì cần kiểm tra? Vì sao hai flags chưa phải sandbox?

### Bài K — Thí nghiệm Bash môi trường sạch

Thiết kế một child Bash test in version/mode, loại `BASH_ENV` bằng một launcher/environment allowlist trong sandbox. Nêu giới hạn vì sao môi trường sạch không thay đổi UID, PATH trust và filesystem permissions.

### Bài L — zsh modes

Trong zsh, dùng `ZSH_VERSION` và option flags để xác minh version, interactive/login. Vì sao shell mặc định macOS là zsh không có nghĩa script `#!/bin/sh` chạy zsh?

### Bài M — fish

Trong fish, `status is-interactive` và `status is-login` cho biết gì? Vì sao không dùng cú pháp POSIX `if [ ... ]; then` trong fish script?

### Bài N — CMD

Phân biệt CMD `/C`, `/K`, `/D`, `%ComSpec%`, `%CMDCMDLINE%`. Vì sao `ver` không tự xác minh executable `cmd.exe` đến từ path đáng tin?

### Bài O — PowerShell edition

Một máy Windows có `powershell.exe` và `pwsh.exe`. Script chạy bằng bản nào nếu Scheduled Task gọi `powershell.exe`? Dùng biến/command nào trong chính job để ghi nhận engine version và edition?

### Bài P — `$Host.Version` vs `$PSVersionTable`

So sánh hai giá trị và đưa ví dụ tại sao `$Host.Version` không nên được xem là PowerShell language engine version.

### Bài Q — PowerShell profile

Một script thiếu function do profile tạo khi chạy với `-NoProfile`. Tại sao không nên bỏ `-NoProfile` một cách mù quáng? Làm sao khai báo module/function dependency tường minh hơn?

### Bài R — PowerShell noninteractive

Vì sao `$Host.Name` hoặc khả năng gọi `Get-Host` không chứng minh job có người nhập liệu? Làm sao test script không phụ thuộc `Read-Host` trên CI?

### Bài S — CMD AutoRun và PowerShell

Một task khởi chạy `cmd.exe` rồi gọi `pwsh -NoProfile`. Nếu CMD có AutoRun, điều gì có thể đã xảy ra trước PowerShell startup? Option CMD nào cần biết để chẩn đoán?

### Bài T — SSH mode

Một lệnh tìm thấy `deploy-tool` khi `ssh host` mở terminal, nhưng không tìm thấy khi `ssh host deploy-tool`. Giải thích login/interactive/PTY/startup/PATH khác nhau và cách kiểm chứng an toàn.

### Bài U — Cron shell

Một crontab có `SHELL=/bin/sh`; script dùng `[[` và Bash arrays. Nêu các trường hợp script vẫn chạy hoặc bị lỗi tùy cách gọi, và sửa invocation thế nào.

### Bài V — systemd không gọi shell mặc định

So sánh `ExecStart=/usr/local/bin/worker` với `ExecStart=/bin/sh -c ...`. Dòng nào xuất hiện shell process, và vì sao không tự đọc `.bashrc`?

### Bài W — Container debug shell

Docker container PID 1 là `/bin/sh -c app`; bạn dùng `docker exec -it ... bash` và thấy Bash interactive. Vì sao không được kết luận app khởi động bằng Bash interactive?

### Bài X — Shebang và encoding

Một file Unix có execute bit, nhưng `./script.sh` báo interpreter not found. Nêu các giả thuyết về CRLF, BOM, path interpreter, `/usr/bin/env`, PATH và loader.

### Bài Y — Quan sát và bảo mật

Một kỹ sư muốn bật `set -x`, in `env`, dump tất cả process arguments lên CI logs để xem shell nào chạy. Liệt kê rủi ro lộ secret và thiết kế một fingerprint tối thiểu an toàn hơn.

### Bài Z — Case study tổng hợp

Hệ thống có laptop macOS với zsh, Linux CI container tối giản và Windows Task Scheduler. Script hiện chạy tốt trên laptop nhưng gặp lỗi cú pháp trong Linux CI, thiếu module trong Task Scheduler và đôi khi gặp PATH khác khi gọi SSH.

Hãy xây runbook gồm:

1. Xác định **launcher executable và argv** trong từng môi trường.
2. Tách default shell, terminal, interpreter của script.
3. Ghi engine version từ **runtime thực**.
4. Phân biệt interactive/login/TTY theo shell.
5. Xác định Bash/zsh/PowerShell/CMD startup files và flags.
6. Kiểm tra `BASH_ENV`, `$PROFILE`, CMD `/D` và dependency configuration.
7. Kiểm tra `PATH`, `PSModulePath`, working directory và quyền.
8. Xác minh shebang/encoding/line endings trên Unix.
9. Ghi exit status và stderr nhưng không lộ credentials.
10. Reproduce trong sandbox với cùng invocation.
11. Sửa đúng chỗ (CI shell setting, task action, SSH remote command).
12. Thêm matrix/regression tests cho các modes có hỗ trợ.

Giải thích vì sao **đổi shell mặc định của tài khoản**, **source tất cả profile** hoặc **nâng quyền cho cả pipeline** là những cách sửa không đủ căn cứ và có thể làm hệ thống kém an toàn.

**Kết quả cần đạt:** người học không còn nhầm terminal, shell mặc định, interpreter và process thực; biết xác minh chính **Bash/zsh/fish/PowerShell/CMD runtime** cùng version; phân biệt login/non-login, interactive/non-interactive, terminal/TTY, `-c`/`-File`, shebang; hiểu Bash startup files và `BASH_ENV`, PowerShell profile và host, CMD AutoRun; chẩn đoán khác biệt giữa terminal, SSH, cron, systemd, CI và container bằng chứng cứ tối thiểu an toàn; từ đó sửa lỗi đúng tầng, dễ kiểm thử và tránh thay đổi cấu hình toàn hệ không cần thiết.
