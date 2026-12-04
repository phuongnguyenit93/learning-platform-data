# Tiến trình shell và tiến trình đã khởi chạy nó

Khi mở một terminal và thấy dấu nhắc lệnh, ta đang tương tác với một **shell**. Shell nhận lệnh, phân tích cú pháp và tổ chức việc thực thi; bản thân shell cũng thường là một **tiến trình** (process) do một tiến trình khác khởi chạy. Hiểu mối quan hệ này giúp giải thích vì sao một lệnh có thể làm thay đổi phiên shell hiện tại, lệnh khác chỉ tác động đến tiến trình con, và điều gì xảy ra khi terminal hoặc script kết thúc.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, đây là nền tảng để làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và kiểm soát tiến trình. Bài tập trung vào **tiến trình shell và tiến trình cha đã khởi chạy nó**, đồng thời chỉ ra các khác biệt quan trọng giữa Bash và PowerShell.

## 1. Phân biệt terminal, shell và tiến trình

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal/console** | Giao diện nhập lệnh, hiển thị kết quả và kết nối luồng vào/ra. | Windows Terminal, terminal của VS Code, GNOME Terminal, phiên SSH. |
| **Shell** | Đọc/diễn giải lệnh, mở rộng biến, xử lý quoting, chuyển hướng và khởi chạy chương trình. | `bash`, `zsh`, `pwsh`, `powershell.exe`. |
| **Tiến trình (process)** | Thực thể đang chạy do hệ điều hành quản lý; có PID, trạng thái, bộ nhớ và tài nguyên. | Tiến trình Bash, PowerShell, `git` hoặc `python`. |

Trong trường hợp phổ biến, terminal tạo hoặc yêu cầu tạo một tiến trình shell; shell tiếp tục khởi chạy tiến trình cho chương trình bên ngoài. Tuy nhiên, **terminal không nhất thiết là tiến trình cha trực tiếp của shell**: dịch vụ SSH, trình quản lý phiên, IDE, runtime container hay CI cũng có thể tạo shell.

Một shell tương tác (*interactive shell*) chờ người dùng nhập lệnh; shell không tương tác thường đọc lệnh từ script hoặc tham số `-c`. Bash còn phân biệt *login shell* và *non-login shell*. Hai đặc tính *interactive* và *login* độc lập và ảnh hưởng cách nạp cấu hình; chúng không làm thay đổi bản chất tiến trình.

> **Lưu ý thuật ngữ:** “Phiên làm việc shell” thường chỉ ngữ cảnh và trạng thái tương tác. “Session” trong quản lý tiến trình POSIX lại là tập hợp tiến trình có mã **SID**. Không đồng nhất hai khái niệm chỉ vì cùng được dịch là “phiên”.

## 2. Quan hệ cha – con trong cây tiến trình

Mỗi tiến trình thường có **PID** (*process identifier*) để nhận diện tại một thời điểm và **PPID** (*parent process identifier*) chỉ tiến trình cha. Khi shell yêu cầu chạy chương trình bên ngoài, hệ điều hành thường tạo một tiến trình riêng, với shell là tiến trình cha.

```mermaid
flowchart TD
    A["Terminal / SSH / IDE / CI<br/>(trình khởi chạy)"] --> B["Shell: bash hoặc pwsh<br/>PID 2400"]
    B --> C["Chương trình ngoài: git<br/>PID 2410"]
    B --> D["Shell con: bash -c ...<br/>PID 2411"]
    D --> E["Chương trình ngoài: python<br/>PID 2412"]
    B --> F["Lệnh nội tại: cd / Set-Location<br/>(chạy trong shell hiện tại)"]
```

*Sơ đồ mang tính minh họa; số PID và cấu trúc cây có thể khác trên máy thực tế.*

Trên hệ POSIX/Linux, tiến trình có thể tạo con qua `fork()` rồi dùng `exec()` để nạp chương trình mới. Shell hiện đại cũng có thể dùng `posix_spawn()` hoặc cơ chế tối ưu khác. Trên Windows, việc tạo tiến trình thường thực hiện qua `CreateProcess`, không theo mô hình `fork()` của Unix. Điều cần nhớ trong cả hai trường hợp là **chạy một chương trình ngoài thường tạo tiến trình mới**, còn các lệnh do shell thực hiện nội tại có thể không tạo tiến trình.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **PID** | Định danh tiến trình đang xét; hệ điều hành có thể tái sử dụng PID sau khi tiến trình cũ kết thúc. |
| **PPID** | Định danh cha hiện tại hoặc thông tin cha khi tiến trình được tạo, tùy hệ điều hành. |
| **PGID** (POSIX) | Định danh nhóm tiến trình, dùng trong quản lý job và tín hiệu cho pipeline. |
| **SID** (POSIX) | Định danh phiên tiến trình, có thể gắn với terminal điều khiển. |
| **TTY** (Unix-like) | Terminal điều khiển của tiến trình, nếu có. |

**Quan hệ cha/con không có nghĩa cha điều khiển con mãi mãi.** Cha có thể đợi, nhận trạng thái kết thúc hoặc gửi tín hiệu cho con. Khi cha kết thúc, con không nhất thiết chết theo: trên Unix-like, tiến trình mồ côi được một tiến trình hệ thống phù hợp nhận nuôi (`init` hoặc một *subreaper*); trên Windows, parent PID được ghi nhận lúc tạo không đồng nghĩa cha còn tồn tại.

## 3. Quan sát shell cha và con trong Bash

Trên Linux hoặc macOS, mở Bash và chạy:

```bash
printf 'Bash PID: %s\nParent PID: %s\n' "$$" "$PPID"
ps -o pid,ppid,pgid,sid,tty,comm -p "$$"
ps -o pid,ppid,comm -p "$PPID"
```

- `$$` thường là PID của shell Bash hiện tại; `$PPID` là PID tiến trình cha mà Bash ghi nhận.
- `ps` đọc thông tin tiến trình từ hệ điều hành. Tên tiến trình cha có thể là `sshd`, terminal, shell khác hoặc tiến trình của IDE.
- `PGID` và `SID` giúp phân biệt quan hệ sinh tiến trình với nhóm công việc và phiên tiến trình.

Thử tạo một Bash con:

```bash
bash -c 'printf "Bash con PID=%s; PPID=%s\n" "$BASHPID" "$PPID"'
printf 'Trở về Bash cha, PID=%s\n' "$BASHPID"
```

Bash con có PID riêng và thường nhận PID Bash gọi nó làm PPID. Sau khi con kết thúc, quyền điều khiển trở về Bash cha. Biến `BASHPID` chỉ PID của tiến trình Bash đang chạy, hữu ích vì trong một số *subshell*, `$$` vẫn mang giá trị của shell ban đầu:

```bash
echo "Shell chính: $BASHPID"
( echo "Trong subshell: $BASHPID" )
echo "Sau subshell: $BASHPID"
```

Cú pháp `( ... )` chạy lệnh trong ngữ cảnh subshell. Thay đổi biến hoặc thư mục bên trong đó không cập nhật trạng thái shell cha. `$( ... )` là *command substitution* để lấy đầu ra lệnh, cũng dùng ngữ cảnh subshell; những tối ưu cách chạy không làm mất ranh giới trạng thái này.

### Lệnh nội tại, chương trình bên ngoài và `exec`

| Cách gọi trong Bash | Cách chạy điển hình | Tác động đến shell gọi |
| --- | --- | --- |
| `cd /tmp` | Builtin chạy trong shell hiện tại. | Đổi thư mục làm việc của shell. |
| `export MODE=dev` | Builtin cập nhật biến môi trường cho các con về sau. | Thay đổi trạng thái shell hiện tại. |
| `python app.py` | Khởi chạy chương trình ngoài trong tiến trình khác. | Không trực tiếp sửa biến/thư mục của cha. |
| `bash script.sh` hoặc `./script.sh` có shebang Bash | Chạy script trong tiến trình shell riêng. | Thay đổi trong script không tự truyền ngược lên cha. |
| `source ./script.sh` hoặc `. ./script.sh` | Đọc và thực thi script trong shell hiện tại. | Có thể đổi biến, hàm, thư mục của shell hiện tại. |
| `exec python app.py` | Thay thế hình ảnh chương trình **của chính tiến trình shell** bằng `python`. | Không còn shell đó để quay về khi chương trình kết thúc. |

Trong trường hợp `exec` thành công, **PID giữ nguyên** nhưng chương trình đang chạy thay đổi. Cơ chế này hữu ích ở cuối script khởi động container, giúp chương trình ứng dụng nhận tín hiệu theo đúng PID của nó.

Để thấy ranh giới giữa cha và con:

```bash
printf 'Cha đang ở: %s\n' "$PWD"
bash -c 'cd /tmp; printf "Con đang ở: %s\n" "$PWD"'
printf 'Cha vẫn ở: %s\n' "$PWD"
```

Lệnh `cd` trong Bash con chỉ thay đổi thư mục con. Ngược lại, `source` thực thi nội dung file trong phiên hiện tại nên có thể đổi thư mục đang dùng; chỉ source script mà bạn tin cậy và hiểu tác động.

## 4. PowerShell: cmdlet có tạo tiến trình con không?

Trên Windows, PowerShell thường chạy trong tiến trình `powershell.exe` (Windows PowerShell) hoặc `pwsh.exe` (PowerShell 7+). Các **cmdlet** như `Get-Location`, `Set-Location`, `Get-Process` thông thường chạy trong tiến trình PowerShell hiện tại. Chạy ứng dụng native như `git.exe`, `cmd.exe`, `python.exe` thường tạo tiến trình riêng. PowerShell cũng có thể được nhúng dưới dạng *runspace* trong một tiến trình ứng dụng khác; khi đó tên tiến trình không nhất thiết là `pwsh.exe`.

Trên **PowerShell chạy Windows**, kiểm tra PID và tiến trình cha:

```powershell
"PowerShell PID: $PID"
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

`$PID` là biến tự động chứa PID của tiến trình host PowerShell. `Get-Process` xem tiến trình, còn `Get-CimInstance Win32_Process` đọc thuộc tính `ParentProcessId` từ Windows. `Win32_Process` là lớp dành cho Windows; dùng `ps` khi chạy PowerShell trên Linux/macOS.

Chạy một chương trình con trên Windows và nhận mã thoát:

```powershell
$child = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c exit /b 7' -Wait -PassThru -NoNewWindow
"PID tiến trình con: $($child.Id)"
"Mã thoát tiến trình con: $($child.ExitCode)"
```

Ở đây `cmd.exe` có PID riêng và trả mã thoát `7`. Tùy cách khởi chạy, cơ chế trung gian hoặc API được dùng, cây tiến trình thực tế có thể khác sơ đồ khái niệm.

### Khác biệt quan trọng khi chạy script

| Thao tác | Bash | PowerShell |
| --- | --- | --- |
| Chạy script thông thường | `bash script.sh`/`./script.sh` thường dùng Bash con. | `./script.ps1` thường chạy trong **cùng tiến trình PowerShell**, nhưng ở *script scope* riêng. |
| Nạp vào phạm vi hiện tại | `source ./script.sh` hoặc `. ./script.sh`. | `. ./script.ps1` (dấu chấm cách đường dẫn) là *dot-sourcing*. |
| Đổi thư mục phiên | `cd` là builtin. | `Set-Location`/`cd` là cmdlet/alias. |
| Chạy chương trình ngoài | Thường tạo tiến trình con. | Thường tạo tiến trình con. |
| Tạo shell mới để chạy file | `bash script.sh`. | `pwsh -File script.ps1` hoặc `powershell.exe -File script.ps1`. |

Trong PowerShell, *script scope* là quy tắc phạm vi biến, **không đồng nghĩa tiến trình con**. Một biến tạo bên trong `./script.ps1` có thể không tồn tại ở phạm vi người gọi dù PID PowerShell không đổi. Toán tử `&` thực thi lệnh/script nhưng tự nó không bắt buộc tạo tiến trình PowerShell mới.

## 5. Tiến trình con kế thừa những gì?

Khi tạo tiến trình con, hệ điều hành và shell chuẩn bị ngữ cảnh thực thi. Những phần cần kiểm tra gồm:

1. **Biến môi trường:** con thường nhận môi trường ban đầu từ cha. Con đổi môi trường của mình thì không thể tự cập nhật môi trường cha.
2. **Thư mục làm việc:** con thường khởi đầu tại thư mục làm việc của cha, trừ khi bên khởi chạy chỉ định khác.
3. **Đối số:** shell xử lý quoting và mở rộng biến theo cú pháp của mình trước khi khởi chạy; sai quoting có thể khiến chương trình nhận sai đối số.
4. **Luồng chuẩn:** stdin, stdout và stderr có thể gắn với terminal, file hoặc pipe do shell chuẩn bị.
5. **Quyền và giới hạn tài nguyên:** được quyết định bởi cơ chế bảo mật và tạo tiến trình của hệ điều hành; không thể mặc định mọi con đều có mọi quyền của cha.

Ví dụ Bash:

```bash
export APP_MODE=dev
bash -c 'printf "Con nhận APP_MODE=%s\n" "$APP_MODE"; APP_MODE=prod'
printf 'Cha vẫn giữ APP_MODE=%s\n' "$APP_MODE"
```

Bash con nhận `APP_MODE=dev`, nhưng thay đổi thành `prod` chỉ tác động tới con. Biến Bash không được `export` thường không tự trở thành biến môi trường của chương trình ngoài.

Trong PowerShell trên Windows:

```powershell
$env:APP_MODE = 'dev'
cmd.exe /c "echo %APP_MODE%"
```

`cmd.exe` được tạo từ PowerShell và nhận biến môi trường `APP_MODE`. Biến PowerShell thông thường như `$appMode` không mặc nhiên trở thành biến môi trường con.

**Liên hệ `PATH`:** shell và hệ điều hành dùng `PATH` cùng quy tắc tìm lệnh để xác định chương trình. Thay đổi `PATH` bên trong shell con không tự cập nhật `PATH` của shell cha hoặc của một tiến trình CI đang chạy sẵn. Đây là nguyên nhân thường gặp khi công cụ chạy được trong một terminal nhưng không chạy được trong terminal khác.

## 6. Pipeline, luồng vào/ra và mã thoát

Mỗi chương trình CLI thường sử dụng **stdin** (luồng vào chuẩn), **stdout** (luồng ra chuẩn) và **stderr** (luồng lỗi chuẩn). Shell có thể nối stdout của tiến trình này sang stdin của tiến trình khác, chuyển đầu ra tới file và chờ tiến trình kết thúc để lấy mã thoát.

Ví dụ Bash:

```bash
printf 'alpha\nbeta\n' | grep beta
printf 'Mã thoát pipeline: %s\n' "$?"
```

Các phần pipeline trong Bash thường chạy ở tiến trình riêng hoặc môi trường subshell; có ngoại lệ như tùy chọn `lastpipe`. Mặc định trạng thái `$?` sau pipeline là trạng thái lệnh cuối; bật `set -o pipefail` sẽ thay đổi cách xác định trạng thái khi thành phần trước thất bại. **Lưu `$?` ngay sau lệnh cần kiểm tra** vì lệnh tiếp theo sẽ cập nhật nó.

Chạy bất đồng bộ rồi chờ trong Bash:

```bash
sleep 2 &
child_pid=$!
printf 'Đã chạy sleep với PID=%s\n' "$child_pid"
wait "$child_pid"
result=$?
printf 'Tiến trình con kết thúc với mã=%s\n' "$result"
```

`&` đưa lệnh vào nền, `$!` lưu PID công việc nền gần nhất, `wait` chờ và nhận trạng thái kết thúc. Trong phiên Bash có job control, `jobs`, `fg` và `bg` giúp quản lý các công việc thuộc shell đó.

Trong PowerShell:

```powershell
cmd.exe /c "exit /b 7"
$nativeExitCode = $LASTEXITCODE
"Mã thoát cmd.exe: $nativeExitCode"
```

`$LASTEXITCODE` thường chứa mã thoát của chương trình native vừa chạy; `$?` thể hiện lệnh gần nhất có được PowerShell đánh giá là thành công hay không. Hai biến không đồng nghĩa, và chạy lệnh tiếp theo có thể thay đổi giá trị trạng thái. Với `Start-Process -PassThru -Wait`, có thể đọc `.ExitCode` của đối tượng tiến trình.

Trong CI, bước chạy script cần chuyển **mã thoát cuối cùng** cho bên gọi để đánh giá kết quả. Nếu script PowerShell chủ đích truyền mã thoát của chương trình native vừa chạy, có thể kết thúc bằng `exit $LASTEXITCODE`, sau khi đã lưu đúng giá trị cần truyền.

## 7. Đóng terminal và vòng đời tiến trình

Quan hệ cha/con mô tả **ai đã khởi chạy ai**; vòng đời còn phụ thuộc terminal điều khiển, nhóm tiến trình và hệ điều hành:

- Trong terminal Unix-like có job control, **Ctrl+C** thường làm terminal gửi `SIGINT` tới **nhóm tiến trình foreground**, không chỉ tới riêng shell.
- **Ctrl+Z** thường gửi `SIGTSTP` để tạm dừng nhóm foreground; `bg` có thể tiếp tục chạy nền và `fg` đưa job trở lại foreground.
- Đóng terminal hoặc ngắt SSH có thể gây `SIGHUP` hoặc làm mất luồng terminal, khiến một số tiến trình dừng. Tuy nhiên, **không có quy tắc mọi tiến trình con đều chết khi cha hoặc terminal đóng**. Cách xử lý tín hiệu, `nohup`, `disown`, `setsid` và dịch vụ hệ thống tạo ra kết quả khác nhau.
- Windows dùng sự kiện điều khiển console, *job object* và cách quản lý tiến trình riêng; không nên áp dụng nguyên xi quy tắc tín hiệu POSIX.

Đưa chương trình vào nền bằng `&` chỉ thay đổi cách shell đợi lệnh. Muốn một công việc tiếp tục đáng tin cậy sau khi đóng terminal, thường nên giao nó cho dịch vụ, hệ thống quản lý công việc hoặc môi trường thực thi có giám sát.

## 8. Chẩn đoán lỗi từ IDE, SSH hoặc CI

Giả sử script chạy tốt trong terminal cá nhân nhưng thất bại trong IDE/CI. Trước khi sửa code, kiểm tra **ngữ cảnh tiến trình đã khởi chạy shell**:

1. **Xác định shell và cha:** xem `$$`/`$PPID`/`ps` trong Bash, hoặc `$PID` và `ParentProcessId` trên PowerShell Windows. Xác định lệnh đang dùng Bash, `sh`, Windows PowerShell hay PowerShell 7.
2. **Xác định thư mục làm việc:** dùng `pwd`/`Get-Location`. Đường dẫn tương đối phụ thuộc thư mục hiện tại của tiến trình, không nhất thiết là thư mục chứa script.
3. **Kiểm tra môi trường và `PATH`:** dùng `printf '%s\n' "$PATH"` hoặc `$env:PATH`. Không in toàn bộ môi trường ra log vì có thể chứa bí mật.
4. **Xác định lệnh được gọi:** `command -v git` trong Bash hoặc `Get-Command git` trong PowerShell; alias, hàm và executable có thể trùng tên.
5. **Đọc stderr và mã thoát:** có stdout không có nghĩa bước chạy thành công. Với pipeline, kiểm tra trạng thái thành phần và quy tắc tính mã thoát.

Ví dụ: người dùng thêm thư mục cài công cụ vào `PATH` của terminal, nhưng CI báo “command not found”. CI chạy trong một shell **khác tiến trình**, với môi trường do dịch vụ CI cấp; thay đổi trong terminal không thể tự truyền tới tiến trình CI.

Ví dụ khác: script Bash gọi `cd` rồi người dùng kỳ vọng terminal đang mở chuyển thư mục. Nếu script chạy qua `bash script.sh`, `cd` chỉ tác động Bash con. Trước khi chọn `source` để thay đổi shell gọi, cần hiểu tác động của toàn bộ script vì lệnh của nó sẽ chạy ngay trong phiên hiện tại.

## 9. Thực hành kiểm chứng

Trên **Bash**, chạy:

```bash
printf 'Cha PID=%s, thư mục=%s\n' "$BASHPID" "$PWD"
bash -c 'printf "Con PID=%s; PPID=%s\n" "$BASHPID" "$PPID"; cd /tmp'
printf 'Sau khi con thoát: PID=%s, thư mục=%s\n' "$BASHPID" "$PWD"
```

Đối chiếu PID cha và con, rồi quan sát thư mục cha không đổi. Trên **PowerShell Windows**, chạy:

```powershell
"Shell PID=$PID, thư mục=$(Get-Location)"
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name
$env:APP_MODE = 'dev'
cmd.exe /c "echo APP_MODE=%APP_MODE%"
```

Từ kết quả, xác định **lệnh nào chạy trong shell hiện tại, lệnh nào tạo tiến trình con, trạng thái nào có thể truyền từ cha sang con nhưng không tự truyền ngược lại**. Khi chẩn đoán script thực tế, luôn xác định tiến trình thực thi, tiến trình khởi chạy, môi trường kế thừa và nơi thu nhận mã thoát: đó là cơ sở để xử lý shell session, PATH, quoting, pipeline và tự động hóa ổn định.
