# Không phụ thuộc prompt, alias hoặc lịch sử phiên

## 1. Bài toán: chạy tốt trong terminal, thất bại trong automation

Một kỹ sư mở terminal, gõ `deploy staging` và thấy lệnh chạy. Sau đó họ đưa đúng dòng ấy vào CI hoặc Scheduled Task, nhưng hệ thống báo `command not found`. Nguyên nhân có thể là `deploy` không phải executable: nó chỉ là **alias hoặc function** được cấu hình trong phiên terminal tương tác. Một script khác đọc lịch sử lệnh để “lấy lại thao tác hôm qua”, nhưng CI không có lịch sử phiên. Một công cụ tự động hóa nữa chờ ký hiệu `$` hoặc `PS>` xuất hiện trước khi gửi lệnh tiếp theo, trong khi prompt bị tùy biến hoặc không tồn tại.

Các ví dụ có chung một sai lầm: **nhầm môi trường tương tác của con người với giao diện thực thi ổn định cho máy**.

Bài **“Không phụ thuộc prompt, alias hoặc lịch sử phiên”** thuộc chương **Tự động hóa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu chung của module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script và kiểm soát tiến trình, đồng thời phân biệt Bash với PowerShell để tự động hóa **an toàn, dễ kiểm tra**.

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **terminal**, **interactive shell**, **non-interactive shell** và **tiến trình được gọi trực tiếp**.
2. Phân biệt **prompt**, **alias**, **function**, **history**, **profile/startup script** và **executable thật**.
3. Dự đoán lý do lệnh chỉ chạy trong một phiên terminal nhưng thất bại trong cron, systemd, CI, Task Scheduler hoặc service.
4. Viết automation có **đầu vào tường minh**, tự kiểm tra dependencies, xác định PATH/cwd/encoding, không phụ thuộc lịch sử.
5. Thu **stdout, stderr và exit status** thay vì đoán trạng thái bằng ký hiệu prompt hoặc nội dung terminal.
6. Kiểm thử Bash/POSIX sh, PowerShell và CMD trong môi trường sạch/non-interactive, phát hiện sự phụ thuộc ngầm.

**Nguyên tắc tổng quát:** những yếu tố giúp con người thao tác nhanh (alias, lịch sử, prompt trang trí, completion, profile cá nhân) **không phải hợp đồng API**. Script phải nêu rõ yêu cầu môi trường và truyền dữ liệu qua arguments, file/config hoặc stdin có kiểm soát.

## 2. Sơ đồ các lớp: terminal, shell, process và tài nguyên phiên

```mermaid
flowchart TD
    H["Người dùng + terminal/console"] --> I["Shell tương tác"]
    I --> F["Prompt, alias, history, completion, profile"]
    I --> X["Command parser và process creation"]
    A["CI/cron/service/app"] --> N["Shell không tương tác hoặc process API"]
    N --> X
    X --> P["Executable, stdin/stdout/stderr, exit code"]
    F -. "Không mặc định tồn tại ở automation" .-> N
```

**Terminal** là giao diện vào/ra tương tác, có thể có pseudo-terminal (PTY), console buffer, terminal emulator và các cơ chế hiển thị. **Shell** là chương trình thông dịch lệnh; nó có thể chạy tương tác với prompt hoặc chạy script không cần terminal. **Process** là thực thể được OS thực thi với PID, cwd, environment, handles/file descriptors và exit status.

Khi một shell chạy một chương trình ngoài, chương trình thường **không được truy cập trực tiếp** vào alias table hay command history của shell cha. Nó có thể kế thừa những environment variables được xuất, file descriptors và working directory, nhưng **không thể giả định** những thứ như `PS1`, shell function, alias hay lịch sử lệnh tồn tại trong child.

### 2.1. Bốn lớp thông tin dễ bị lẫn

| Lớp | Ví dụ | Có nên là dependency của script? |
|---|---|---|
| **Giao diện tương tác** | Prompt, màu, completion, dòng trạng thái | **Không** |
| **Tùy biến shell phiên** | Alias, function nạp từ profile, key binding | **Không**, trừ khi được đóng gói thành code/dependency chính thức |
| **Trạng thái tiến trình** | cwd, environment, umask, locale, quyền chạy | **Có thể**, nhưng phải thiết lập hoặc xác minh rõ |
| **Giao diện chương trình** | Executable, argv, stdin, stdout/stderr, exit code | **Có**, khi hợp đồng được tài liệu hóa và kiểm thử |

### 2.2. Automation là một lần chạy có thể tái tạo

Một lần chạy tốt nên được mô tả bởi:

```text
Operation + versioned code + explicit input/config
  + declared executable dependencies
  + controlled identity/cwd/environment
  + stdin/stdout/stderr policy
  + timeout + exit status + observable artifacts
```

Không cần biết người vận hành đã gõ gì trong terminal vài giờ trước, đặt alias nào hay có màu prompt ra sao. Hai lần chạy với cùng input/phiên bản và dependency phù hợp có thể được **đối chiếu kết quả** theo hợp đồng; không có bảo đảm đầu ra luôn bit-for-bit giống nếu workflow cố ý dùng thời gian, mạng hoặc trạng thái bên ngoài.

## 3. Prompt là dấu nhắc giao diện, không phải tín hiệu hoàn thành

Trong Bash, prompt thường được dựng từ `PS1` (và các biến liên quan như `PS2` khi phù hợp). Người dùng có thể đặt ký hiệu `$`, `#`, đường dẫn, thời gian, màu ANSI hoặc kết quả một đoạn lệnh vào prompt. PowerShell có function `prompt` tạo text cho interactive host; CMD có biến môi trường `PROMPT` và cú pháp ký hiệu riêng.

**Không một prompt nào là giao thức xác nhận lệnh thành công.**

### 3.1. Cùng một máy có thể có prompt khác nhau

```text
user@host:~/app$                   # Bash interactive tùy cấu hình
PS C:\Work>                       # PowerShell prompt mặc định thường thấy
C:\Work>                          # CMD prompt
λ                                  # Prompt tùy biến
```

Những chuỗi trên chỉ là **hình minh họa**. Trong log non-interactive, prompt có thể **không xuất hiện**. Nếu script cố tìm `"$ "`, `"> "` hay `"PS"` để biết lúc nào command kết thúc, nó có thể treo, phát hiện sai hoặc đọc nhầm nội dung chương trình in ra thành prompt.

### 3.2. Prompt có thể xuất hiện cả khi lệnh thất bại

Sau một command trả exit code khác 0, interactive shell vẫn thường hiển thị prompt tiếp theo. Ngược lại, một chương trình thành công có thể không in bất cứ output nào. Do đó:

- **Thành công/thất bại:** xem exit status và hậu điều kiện, không dựa vào prompt.
- **Dữ liệu:** đọc stdout theo định dạng đã thống nhất.
- **Chẩn đoán:** thu stderr và log có giới hạn.
- **Tiếp tục tương tác:** nếu chương trình thực sự đòi terminal, dùng giao thức PTY/interactive được thiết kế rõ ràng.

### 3.3. Dò prompt bằng cách đọc output rất dễ nhầm

Một tool có thể in ký tự `$` hoặc `>` trong JSON, hướng dẫn hay một câu văn. ANSI color codes, control sequences, locale và kích thước terminal còn làm output thay đổi. Với automation, **đợi process exit** hoặc nhận **một marker do chính ứng dụng kiểm soát** qua protocol có escape và authentication phù hợp; đừng regex prompt của người dùng.

## 4. Interactive và non-interactive shell không tương đương

Bash có thể chạy:

```bash
# Ví dụ khi Bash có sẵn:
bash -c 'printf "noninteractive\\n"'
bash -i -c 'printf "interactive requested\\n"'
```

`-i` yêu cầu Bash interactive; `-c` đọc script từ chuỗi command. Nhưng interactive không nhất thiết có terminal thật: ép `-i` trong CI có thể gây lời cảnh báo job control, startup files, prompt hoặc các hành vi khác. **Không ép interactive chỉ để alias hoạt động**.

### 4.1. Bash kiểm tra interactive bằng shell flags

Trong Bash:

```bash
case $- in
  *i*) printf 'Interactive Bash\\n' ;;
  *)   printf 'Non-interactive Bash\\n' ;;
esac
```

Biến đặc biệt `$-` chứa các flags của shell đang chạy; ký tự `i` biểu thị interactive Bash. Đây là một cách quan sát, không phải cách “làm cho automation đúng”. Một script nên làm việc được trong **chế độ noninteractive dự kiến**.

### 4.2. Không có TTY khác với không tương tác

Một lệnh có thể nhận stdin từ file hoặc pipe dù chạy trong interactive shell; cũng có thể có PTY được cấp cho một shell đang thực thi script. Cần kiểm tra riêng:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\\n'
else
    printf 'stdin is not a terminal\\n'
fi
```

`test -t 0` kiểm tra fd 0 có là terminal hay không. Nó **không nói** process hiện tại có interactive shell flag, alias hay profile nào. Khi cần một kịch bản batch, hãy tránh phụ thuộc cả hai: không prompt và xử lý khi stdin không phải terminal.

### 4.3. Noninteractive script nên từ chối input thiếu

Một CLI dành cho người dùng có thể hỏi “Nhập tên tệp?” khi thiếu argument. Nhưng trong CI, lời hỏi ấy có thể treo vì stdin không có người trả lời. Với automation, tốt hơn:

```text
missing required --input
exit code: nonzero
usage emitted to stderr
```

Cho phép interactive prompt ở một lớp UI riêng nếu sản phẩm cần, nhưng **core automation** phải nhận input rõ ràng và không bất ngờ hỏi người dùng.

## 5. Alias: tiện cho thao tác tay, không phải dependency đáng tin của script

Alias thường ánh xạ một từ khóa ngắn thành chuỗi text được shell thay thế theo quy tắc riêng. Ví dụ trong Bash interactive:

```bash
alias ll='ls -lah'
alias gs='git status --short'
```

Những tên `ll` và `gs` ở đây không nhất thiết là file thực thi nằm trên PATH. Chúng có thể chỉ tồn tại trong **shell hiện tại**, được nạp từ `.bashrc` của một user hoặc chỉ vừa được nhập bằng tay.

### 5.1. Bash mặc định không mở rộng alias trong shell không tương tác

Bash thông thường chỉ thực hiện alias expansion trong interactive shell. Trong non-interactive Bash, option `expand_aliases` mặc định không bật; kể cả khi chủ động bật, **thời điểm parse và mở rộng alias** có thể khiến kết quả bất ngờ:

```bash
# Chạy trong Bash, chỉ để quan sát (không nên dùng trong job production).
shopt -s expand_aliases
alias hello_alias='printf "%s\n" "hello"'
hello_alias
```

Nếu Bash đọc alias definition và lời gọi **cùng một compound command hoặc cùng một chuỗi parse trước khi thực thi**, alias có thể không được mở rộng như người học mong đợi. Vì thế việc “bật expand_aliases để chữa script” không bảo đảm alias từ môi trường cá nhân được nạp đúng, và còn thêm dependency vào parser.

**Điểm tinh tế:** POSIX shell cũng có cơ chế alias trong ngôn ngữ shell, nhưng quy tắc ở những shell khác có thể khác Bash. Không nên khẳng định *mọi shell non-interactive đều cấm alias*; bài học là **automation phải khai báo logic thật thay vì trông đợi alias phiên làm việc**.

### 5.2. Alias và function khác nhau

Một shell function thực thi logic dưới một tên do shell quản lý, trong khi alias thường là **thay thế text tại lúc parse**. Ví dụ:

```bash
# Trong một file script Bash được quản lý:
show_status() {
    git status --short -- "$@"
}
show_status
```

Hàm trong **chính file script** là một dependency đã được ghi trong mã nguồn, khác với trông chờ một function có sẵn do `~/.bashrc` nạp. Tuy nhiên đoạn minh họa `git status --short -- "$@"` còn phụ thuộc syntax/version của Git và input semantics; nếu dùng trong production, phải kiểm tra arguments theo yêu cầu cụ thể.

Trong Bash, function có thể được export qua environment theo cơ chế riêng, nhưng không nên coi inherited functions là hợp đồng cross-shell/cross-platform, đặc biệt khi process có quyền cao hoặc môi trường không tin cậy.

### 5.3. Phân biệt alias, function, builtin và executable

Trên Bash:

```bash
type -a ls
type -a ll
type -a git
command -v git
```

`type -a` giúp quan sát nhiều cách shell hiện tại có thể phân giải một tên, gồm alias, function, builtin và executable. `command -v` có thể cho biết một tên **được shell biết**, nhưng **không nhất thiết chứng minh đó là một external executable** vì tên có thể là builtin/function/alias.

Để tìm executable trên PATH trong Bash:

```bash
git_executable=$(type -P git) || {
    printf 'ERROR: git executable not found on PATH\n' >&2
    exit 69
}
printf 'Git executable: %s\n' "$git_executable"
```

`type -P` là **Bash-specific**. Nó giúp tách tìm executable khỏi alias/function, nhưng vẫn cần PATH có nguồn đáng tin; với thao tác đặc quyền, executable phải nằm tại path do deployment kiểm soát và bảo vệ quyền sửa.

### 5.4. Các cách chạy tránh phụ thuộc alias

Một script nên:

- Gọi **executable thật** với tên/path được kiểm tra, ví dụ `git`, `grep`, `python3`, không gọi `gs` hay `ll` từ profile.
- Nếu cần logic reusable, đặt **function trong chính script** hoặc library được version-control và `source` theo đường dẫn kiểm soát.
- Viết **arguments đầy đủ**, không để alias của user âm thầm thêm `--force`, `--color` hoặc redirect.
- Tránh dùng lời gọi `eval` để thực hiện alias string được lưu trong biến.

Không nên “cứ `source ~/.bashrc` trước khi chạy CI” để import alias. File đó là **mã tùy biến của người dùng**, có thể thay PATH, bật option, in text lẫn stdout, chạy lệnh tương tác hoặc thoát script.

## 6. PowerShell: alias, function, cmdlet và application có thứ tự tra cứu

PowerShell có command discovery cho **Alias**, **Function**, **Cmdlet**, **ExternalScript** và **Application**. Các tên như `ls`, `dir`, `cat`, `?` hoặc `where` trong một PowerShell có thể là alias/cú pháp PowerShell, chứ không tương đương tuyệt đối với `ls.exe`, `dir` của CMD hay `/usr/bin/cat`.

### 6.1. Xem thứ tự lệnh được phân giải

```powershell
Get-Command -Name ls -All
Get-Command -Name Get-ChildItem -All
Get-Command -Name where -All
Get-Alias -Name ls -ErrorAction SilentlyContinue
```

Mỗi dòng chỉ **quan sát session hiện tại**, không tạo file hay thay alias. Kết quả có thể khác giữa Windows PowerShell 5.1, PowerShell 7, các module đã load, profile và OS.

### 6.2. `where` trong PowerShell có thể không phải `where.exe`

```powershell
# Liệt kê application thực:
Get-Command -Name where.exe -CommandType Application -All

# Gọi executable khi đã xác minh có mặt:
where.exe pwsh.exe
```

Lệnh `where.exe pwsh.exe` có thể trả nonzero nếu PowerShell 7 không cài; đó không phải bằng chứng alias hỏng. Một câu lệnh `where` **không có .exe** trong PowerShell có thể giải quyết sang `Where-Object` theo alias. Vì vậy, nếu thật sự muốn Windows utility, dùng tên `where.exe` hoặc path đầy đủ.

### 6.3. Tránh alias khi viết script PowerShell chính thức

Thay vì:

```powershell
# Dễ phụ thuộc phiên và khó đọc trong review:
ls | ? Name -like '*.log'
```

Nên dùng:

```powershell
Get-ChildItem -LiteralPath 'C:\Logs' -File -ErrorAction Stop |
    Where-Object { $_.Name -like '*.log' }
```

Cmdlets có tên đầy đủ, đường dẫn dùng `-LiteralPath` để không nhận wildcard trong path đầu vào. Dẫu vậy, tên `Get-ChildItem` vẫn có thể bị function/alias cùng tên override trong một session được tùy biến; khi công việc nhạy cảm, dùng **module-qualified command** hoặc môi trường shell sạch, ví dụ `Microsoft.PowerShell.Management\Get-ChildItem` trên môi trường tương ứng, và kiểm tra module tin cậy.

### 6.4. Alias có thể khác giữa các phiên hoặc module

`Set-Alias` hoặc `New-Alias` thay đổi **bảng alias trong session/scope** phù hợp; không tự ghi vào disk để mọi process tương lai dùng. Nếu profile load lại alias đó, nó phụ thuộc profile được chạy và quyền truy cập profile. Cùng một `.ps1` gọi từ editor, CI và `pwsh -NoProfile` có thể thấy **bảng alias khác nhau**.

Điều đúng đắn của script phải đến từ **mã của nó và dependency rõ**, không phải bảng alias của người khởi động.

## 7. CMD: DOSKEY macro và lịch sử command không phải batch script

Trong Windows Command Prompt, tiện ích `doskey` có thể định nghĩa **macro** để rút gọn việc gõ lệnh trong console tương tác:

```bat
doskey ll=dir /a
doskey /macros
doskey /history
```

Đây là những lệnh **minh họa dùng trong CMD tương tác**. Macro `ll` không tương đương một `ll.exe` trên PATH, và DOSKEY macros **không được mở rộng như lệnh trực tiếp trong batch files** theo cách chúng dùng trong CMD prompt. Lịch sử được DOSKEY quản lý cho môi trường console/phiên, không phải kho cấu hình ổn định cho task automation.

### 7.1. Những gì batch cần dùng thay macro

Thay vì trông đợi `ll`, gọi thẳng command đúng:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
dir /a "%CD%"
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
```

Mẫu trên chỉ liệt kê thư mục làm việc. Nó không yêu cầu DOSKEY macro, lịch sử hay prompt đã tùy biến. Tuy nhiên `%CD%` vẫn là **trạng thái cwd hiện tại**; trong task thực tế, nên chỉ định đường dẫn đầu vào được validate hoặc thư mục được cấu hình rõ thay vì mặc định cwd luôn đúng.

### 7.2. CMD prompt là biến trang trí

Trong CMD:

```bat
prompt $P$G
```

là ví dụ đặt prompt hiển thị path và dấu `>` trong phiên CMD, **không làm thay đổi nội dung và kết quả của batch**. Script không cần gọi `prompt`; batch không nên scan stdout để tìm prompt. Nếu bạn thấy `C:\Work>` trong transcript, đó là **giao diện console**, không nhất thiết là output của lệnh vừa chạy.

### 7.3. `cmd /d /c` làm rõ môi trường gọi batch

```bat
cmd /d /c "echo Batch-style command"
```

`/c` chạy command rồi kết thúc process CMD; `/d` tắt xử lý AutoRun commands từ registry cho invocation CMD ấy, giúp tránh một nguồn startup tùy biến. **Nó không xóa PATH, environment hay các side effects do process cha đã thiết lập**, không phải sandbox, cũng không thay thế quyền bảo vệ file batch và executable.

### 7.4. CMD `setlocal` cô lập thay đổi biến trong batch

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "RUN_MODE=batch"
echo RUN_MODE=%RUN_MODE%
endlocal
```

`setlocal` giới hạn phần lớn thay đổi environment ở scope batch tương ứng; `endlocal` trả lại environment trước đó. Nó **không** cô lập hệ thống file, process con hay network side effects. Với input không tin cậy, CMD percent expansion/delayed expansion vẫn là nguồn lỗi quoting; ưu tiên PowerShell/API trực tiếp khi path phức tạp.

## 8. Lịch sử phiên chỉ là tiện ích ghi nhớ, không phải nguồn dữ liệu

**Command history** giúp người vận hành tìm lại những lệnh đã gõ. Nhưng lịch sử không phải nhật ký giao dịch đầy đủ, không phải config, không phải nguồn “lệnh cuối cùng thành công”, cũng không phải API tương tác được bảo đảm.

### 8.1. Bash history không nhất thiết chứa mọi command

Bash interactive có builtin `history`, biến như `HISTFILE`, `HISTSIZE`, `HISTFILESIZE`, `HISTCONTROL` và chính sách đọc/ghi lịch sử. File thường gặp `~/.bash_history` có thể:

- Chưa chứa command vừa gõ vì session chưa flush.
- Thiếu một số command do policy bỏ qua (space prefix, duplicates, cấu hình cụ thể).
- Khác giữa nhiều terminal chạy song song.
- Bị vô hiệu hóa, xóa, giới hạn số dòng hoặc thay đường dẫn.
- Không có trong non-interactive Bash vì history không được bật theo cách tương tự.

```bash
# Chỉ quan sát trong Bash interactive:
history 5
printf 'HISTFILE=%s\n' "${HISTFILE-}"
```

`history 5` minh họa xem một phần lịch sử, **không** bảo đảm các lệnh hiển thị là toàn bộ lịch sử đã thực thi hay có kết quả thành công. `HISTFILE` có thể chứa thông tin cá nhân; không trích xuất/dump toàn bộ history vào log hỗ trợ nếu chưa xem xét bảo mật.

### 8.2. PowerShell `Get-History` và PSReadLine history là hai chuyện khác

```powershell
Get-History | Select-Object -Last 5
```

`Get-History` làm việc với history của session PowerShell theo engine, không có nghĩa một process PowerShell mới sẽ truy cập được toàn bộ history đó. Module PSReadLine có thể quản lý **lịch sử nhập lệnh** riêng và lưu ở file theo cấu hình, nhưng tính khả dụng phụ thuộc host, phiên bản, quyền, policy và môi trường.

Không trộn `Get-History` với PSReadLine history rồi viết automation đọc lịch sử để lấy input. Các loại history có **phạm vi, thời điểm ghi và retention khác nhau**.

### 8.3. CMD DOSKEY history cũng không ổn định giữa các lần chạy

`doskey /history` thường chỉ hiển thị command history của session/console tương ứng; batch chạy trong CI không được bảo đảm có những command đã gõ ở CMD tương tác hôm trước. Một task chạy dưới account khác, session khác hoặc Windows service cũng không thừa hưởng lịch sử gõ lệnh của người dùng.

### 8.4. History không phải secret store hoặc log audit

Command line trong lịch sử có thể chứa token, mật khẩu hoặc đường dẫn nhạy cảm; việc cố truy xuất history từ script có thể làm rò rỉ thông tin. Ngược lại, một lệnh quan trọng có thể bị bỏ qua khỏi history. Một hệ thống cần audit nên dùng **log sự kiện có thiết kế**: ai yêu cầu, operation, input ID, version, thời điểm, mã thoát và hậu điều kiện, với quyền truy cập/retention rõ.

### 8.5. Đừng dùng “lệnh trước đó” làm trạng thái nghiệp vụ

Thay vì:

```text
Đọc command cuối trong history
  -> đoán tên report và môi trường deploy
  -> chạy lại bằng quyền automation
```

nên:

```text
automation --environment staging --input manifest.json
  -> validate config và identity
  -> thực thi operation đã được định nghĩa
  -> ghi run ID, mã thoát và artifact ID
```

Input và trạng thái phải đến từ **tham số, config, state store hoặc artifact manifest** được quản lý; không lấy từ lịch sử cá nhân chỉ vì nó tiện khi thao tác tay.

## 9. Startup files và shell profiles: nguồn phụ thuộc ngầm thường bị bỏ quên

Một câu trả lời phổ biến cho lỗi “script không tìm thấy `ll`” là `source ~/.bashrc`. Cách này có thể khiến script chạy trên máy tác giả, nhưng biến nó thành phụ thuộc vào **một file chứa mã tùy biến**. File profile có thể được cập nhật vào ngày khác, in thông tin ra stdout, chạy `stty` khi không có TTY, thay PATH, định nghĩa hàm, thiết lập trap hoặc thoát shell.

**Không bắt đầu automation bằng cách nhập toàn bộ profile cá nhân.** Hãy khai báo riêng các dependency thực sự cần, dùng config được review và phân biệt loại shell.

### 9.1. Bash: login và interactive là hai trục

| Cách chạy Bash | Startup files phổ biến | Nguy cơ đối với automation |
|---|---|---|
| Interactive login shell | Profile hệ thống và profile login của user theo quy tắc Bash; có thể gián tiếp nạp `.bashrc` | PATH/alias/function từ user làm code chạy được “tại máy tôi” |
| Interactive non-login shell | Thường đọc `~/.bashrc` nếu phù hợp | Alias và PS1 có thể có; behavior không đại diện cron |
| Non-interactive Bash script | Thường không tự đọc `~/.bashrc`; có cơ chế `BASH_ENV` nếu được đặt | Script thất bại khi trông đợi alias; `BASH_ENV` có thể thêm mã khởi động |
| `bash --noprofile --norc` | Giảm đọc một số profile/rc tương ứng | Không mặc định xóa mọi environment, dependency và mọi cơ chế startup |
| Bash được gọi dưới tên `sh` | Có những quy tắc khác Bash thông thường, tùy mode | Không suy bashisms/profile luôn giống `bash` |

Các quy tắc cụ thể phụ thuộc **mode, cách Bash được gọi, môi trường, version**. `BASH_ENV` là điểm đáng chú ý: Bash không tương tác có thể đọc một file từ giá trị biến này, nên **không có prompt không có nghĩa startup tuyệt đối sạch**.

### 9.2. Một ví dụ kiểm tra cấu hình startup theo cách chỉ đọc

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell flags: %s\n' "$-"
printf 'BASH_ENV configured? %s\n' "$([[ -n ${BASH_ENV-} ]] && printf yes || printf no)"
printf 'PATH=%s\n' "$PATH"
```

Ví dụ Bash-specific. Nó chỉ kiểm tra **giá trị cấu hình hiện hành**, không cho biết shell có chắc đã load mọi startup file hay không. Khi log môi trường, tránh in secrets/credential-related variables; `PATH` cũng có thể tiết lộ cấu trúc hệ thống nên giới hạn nơi lưu.

### 9.3. POSIX sh và các shell khác

Không gộp `sh`, Bash, Zsh, Fish thành một cơ chế startup. POSIX sh có những quy tắc `ENV` cho interactive shell theo chuẩn, trong khi các shell cụ thể có rc/config riêng. Zsh có `.zshenv` được đọc trong những invocation rộng hơn interactive shell, nên gọi `zsh -c` cũng không bảo đảm không có startup effects. Fish có semantics config/interactive detection riêng, không phải Bash alias/PS1.

**Cách học đúng:** xem tài liệu startup của **shell và phiên bản cụ thể**, thử trong môi trường automation thực và giữ dependency thiết yếu trong **file script/config đã version-control**.

### 9.4. PowerShell profiles

PowerShell có nhiều profile theo **host/user scope**. Biến `$PROFILE` có thể cho biết các đường dẫn profile tương ứng trong session; nội dung chúng là **PowerShell code**, có thể set alias/function, import module và thay prompt.

```powershell
$PROFILE | Format-List *
Get-Command -Name Get-Date -All
```

Đây là thao tác chỉ đọc trong session. Không suy `$PROFILE` phải tồn tại trên mọi máy, hoặc được load khi automation chạy. Trong runner headless, có thể dùng:

```powershell
# Ví dụ lệnh khởi chạy từ process cha trên môi trường có pwsh:
# pwsh -NoLogo -NoProfile -NonInteractive -File ./job.ps1 -InputFile ./data.txt
```

- `-NoProfile`: không nạp PowerShell profile theo cơ chế PowerShell thông thường.
- `-NonInteractive`: các thao tác cần tương tác với user có thể thất bại thay vì đợi prompt.
- `-File`: yêu cầu chạy script từ file, thay vì dựng PowerShell code string với dữ liệu người dùng.

Những flag đó **không thay thế** chính sách module loading, PATH, environment, permission hay input validation. Windows PowerShell 5.1 thường gọi bằng `powershell.exe`; PowerShell 7+ thường dùng `pwsh`.

### 9.5. CMD AutoRun và process initialization

CMD có cơ chế AutoRun qua registry; một invocation `cmd /d /c ...` tắt AutoRun cho process CMD ấy. Điều đó hữu ích với automation cần môi trường ít tùy biến hơn, nhưng **không chặn** chính batch được gọi làm thay đổi môi trường hoặc thực hiện thao tác ngoài dự kiến.

Với chương trình Python/.NET/Node có API tạo process, nếu **không cần command interpreter** thì gọi executable trực tiếp; tránh mở CMD chỉ để set cwd hay environment, vì process API đã có các thuộc tính tương ứng.

## 10. PATH, executable và phiên bản: biến giả định thành dependency rõ

Một alias có thể che giấu sự thật rằng một command không tồn tại. Nhưng ngay cả khi không alias, việc script gọi `git`, `grep`, `tar`, `python` cũng còn phụ thuộc PATH, executable được cài đặt và phiên bản.

### 10.1. Kiểm tra dependencies trước khi làm việc

Trong POSIX shell:

```sh
require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'ERROR: required command missing: %s\n' "$1" >&2
        return 69
    fi
}

require_command git || exit $?
require_command grep || exit $?
```

Đây là **preflight**, không phải kiểm tra executable tuyệt đối tin cậy. `command -v` có thể trả một alias/function/builtin ở shell đang chạy. Nếu yêu cầu chắc chắn external executable, dùng cơ chế xác định path phù hợp shell/runtime (`type -P` trong Bash hoặc `Get-Command -CommandType Application` trong PowerShell), rồi **kiểm soát PATH và quyền sửa executable**.

### 10.2. PATH không phải danh sách tin cậy mặc định

```sh
printf 'PATH=%s\n' "$PATH"
```

Trong CI/cron, PATH có thể ngắn hơn ở terminal; trong interactive shell, package manager hoặc tool version manager có thể thêm `~/.local/bin` hay một thư mục do user sở hữu. Nếu root/service chạy với PATH bắt đầu bằng thư mục user-writable, một command cùng tên có thể bị **chọn sai executable**.

Với automation quan trọng:

1. Biết **version** và nguồn cài tool.
2. Dùng absolute path hoặc allowlisted PATH được deployment cấu hình.
3. Kiểm tra path đó và thư mục cha **không bị sửa bởi identity không có quyền**.
4. Không nhận arbitrary executable từ input chưa tin cậy.
5. Ghi version tool trong metadata để tái hiện khi cần.

### 10.3. Đừng lấy đường dẫn từ `which` rồi coi là toàn bộ sự thật

`which` có các implementation khác nhau, thường là external command và có thể không biết alias/function của shell hiện tại. `type`, `command -v`, `Get-Command` có ngữ nghĩa khác. Không dùng một câu lệnh `which tool` duy nhất làm chứng chỉ bảo mật cho executable.

### 10.4. Version manager và môi trường shell cá nhân

Nhiều nhà phát triển có Node/Python/Java qua version manager được nạp trong `.bashrc`, `.zshrc` hoặc PowerShell profile. Trong CI/headless, nếu profile không load, `node` có thể không tồn tại hoặc trỏ bản khác.

**Giải pháp:** đưa chọn version vào **toolchain manifest, image/container hoặc bước setup môi trường được version-control**, rồi xác nhận version bằng command có output/exit status rõ. Không dùng “khởi động login shell của user” như cách duy nhất xác định runtime.

## 11. Working directory và đường dẫn tương đối là trạng thái phiên

Một lệnh chạy ở terminal có thể dùng `./data.txt` vì user đang đứng ở thư mục dự án. Cron, Task Scheduler, systemd hoặc IDE có thể tạo process với cwd khác.

```text
Developer:
  cwd = /home/user/project
  command = ./job.sh ./data.txt

CI runner:
  cwd = /work/build-472
  command = ./job.sh ./data.txt

=> cùng chuỗi relative path, có thể là hai entry khác nhau hoặc không tồn tại.
```

### 11.1. Trong Bash, phân biệt cwd và thư mục chứa script

```bash
printf 'Process cwd: %s\n' "$PWD"
printf 'Script argument 0: %s\n' "$0"
```

`$PWD` phản ánh giá trị shell quản lý, có thể chịu ảnh hưởng environment/thao tác trước đó; khi cần đường dẫn vật lý trong môi trường hỗ trợ, `pwd -P` hữu ích. `$0` không luôn là absolute script path, đặc biệt khi được gọi qua PATH, symlink hoặc `bash -c`. Đừng tự viết quy tắc “dirname $0 luôn là thư mục script thật” mà không xét launch mode.

### 11.2. PowerShell: `$PSScriptRoot` và process cwd

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` đại diện thư mục chứa script/module trong ngữ cảnh thích hợp; ở interactive prompt có thể rỗng. Khi muốn đọc file resource đi cùng script, dùng `Join-Path -Path $PSScriptRoot -ChildPath 'config.json'` thay vì dựa vào cwd của launcher. Tuy nhiên đường dẫn đó vẫn cần quyền truy cập và kiểm tra nguồn config.

### 11.3. CMD batch: `%~dp0` và `%CD%`

Trong batch:

```bat
@echo off
echo CWD=%CD%
echo Batch directory=%~dp0
```

`%CD%` là current directory; `%~dp0` mở rộng drive/path của **batch file đang chạy** theo cơ chế batch parameter expansion. `%~dp0` không có ý nghĩa tương tự khi nhập trực tiếp trong CMD prompt. Đường dẫn UNC, symlink, quoting và thay cwd vẫn cần xử lý riêng.

### 11.4. Cấu hình cwd thay vì `cd` trong shell string

Python `subprocess.run(..., cwd=...)`, Node `spawn(..., {cwd: ...})` và .NET `ProcessStartInfo.WorkingDirectory` có thể đặt cwd của child. Không cần dựng `sh -c 'cd ... && ...'` hoặc `cmd /c "cd ... & tool"` chỉ để thực hiện việc mà process API đã hỗ trợ.

## 12. Biến môi trường, locale và cấu hình: điều gì được kế thừa?

Environment của process mới thường đến từ process cha hoặc từ biến được launcher cấp. **Không tự mặc định** rằng cron/systemd/Task Scheduler kế thừa biến môi trường của terminal tương tác đã mở từ trước.

### 12.1. Tách biến được export và biến chỉ có trong shell

Trong POSIX-like shell:

```sh
LOCAL_FLAG=example
export EXPORTED_FLAG=example
sh -c 'printf "Exported: %s\n" "$EXPORTED_FLAG"'
```

`LOCAL_FLAG` không được export nên child mới thường **không nhận** nó trong environment; `EXPORTED_FLAG` thì có. Shell function, alias, history, job table không tự chuyển thành environment variables. Một shell khác có thể có cơ chế export function riêng nhưng **không phải hợp đồng portable**.

Khi script cần config, nên nêu **tham số** hoặc file config thay vì trông chờ user đã chạy một lệnh `export` trước đó. Nếu dùng environment, coi biến đó là **input có validation**.

### 12.2. Tạo environment có chủ đích

Ví dụ khái niệm cho một worker không tương tác:

```text
APP_ENV=staging
LANG=C.UTF-8        (chỉ khi locale này thực sự có trên host)
PATH=/usr/bin:/bin   (khi đúng cho image/OS đích)
HOME=/var/lib/worker (chỉ khi account và quyền thư mục phù hợp)
```

Đây là các giá trị **minh họa**, không phải cấu hình chuẩn có thể copy sang mọi OS. Locale `C.UTF-8` không bắt buộc hiện diện trên mọi Unix; `PATH` và `HOME` phải phù hợp runtime cụ thể. Tự đặt PATH quá ngắn có thể khiến một chương trình ngoài không tìm thấy dependency; để PATH quá rộng lại có rủi ro command hijack.

### 12.3. `LANG`, `LC_ALL`, `TZ` có thể thay đổi kết quả

Một script parse ngày theo ngôn ngữ, sắp xếp text hoặc đọc số thập phân có thể chạy khác theo locale. Lệnh `sort` trên Unix chịu ảnh hưởng locale đối với thứ tự ký tự; công cụ format ngày có thể thay tên tháng; thời gian có thể biểu diễn theo timezone.

Nếu đầu ra là **machine-readable**, xác định định dạng ổn định như ISO 8601 kèm timezone, JSON với schema rõ hoặc định dạng byte được chuẩn hóa. Khi cần thứ tự sort theo byte, có thể dùng `LC_ALL=C` cho một lệnh, nhưng không áp dụng bừa cho xử lý Unicode người dùng; điều đó có thể thay semantics của công cụ.

### 12.4. `umask`, quyền và file mới

Automation tạo file cần xác định mode/ACL mới và ai được đọc. Trên Unix, `umask` có thể khác giữa shell cá nhân và service; trên Windows ACL có thể được kế thừa từ thư mục cha. Không đặt `umask 000` hoặc mở quyền cho mọi user chỉ để “job chạy được”. Cần thư mục output được provision đúng service identity.

### 12.5. Environment không phải secret store an toàn tuyệt đối

Secret trong biến môi trường có thể bị child kế thừa, xuất hiện trong debug/process inspection/crash dump khi quyền cho phép, hoặc bị in bởi `env`/`Get-ChildItem Env:`. Không dump toàn bộ environment vào log; dùng secret manager/identity có scope hẹp, inject vào đúng bước cần và tránh đưa credential vào command line/history.

## 13. Đầu vào automation phải tường minh, không hỏi hoặc đoán từ session

Thay vì một tác vụ đọc lệnh cuối cùng trong lịch sử rồi tự suy tên file, định nghĩa giao diện:

```text
report-job --input /work/data.txt --pattern READY
report-job --config /etc/report-job/config.json
```

Đường dẫn và options chỉ là minh họa. Với hệ thống thật, có thể dùng file manifest, thông điệp queue hoặc API request đã được xác thực/ủy quyền, miễn là **input được truyền và kiểm chứng**, không phải lấy từ prompt.

### 13.1. Command-line arguments có các ranh giới rõ

Trong POSIX shell:

```sh
# Chuyển hai arguments riêng, giữ nguyên khoảng trắng:
./report-job.sh "my data.txt" "READY TO SEND"
```

Shell mở rộng dấu quote nhưng process nhận **hai arguments**. Trong script, tham số `"$1"`, `"$2"` phải được quote khi dùng, không đưa vào `eval`. Với program host như Python/Node/.NET, nên truyền arguments qua **array/list API** thay vì dựng một command string có shell parsing.

### 13.2. Không dùng prompt làm fallback ẩn trong chế độ batch

Không nên:

```sh
# Anti-pattern trong automation:
# [ -z "$INPUT" ] && read -r -p "Input file: " INPUT
```

`read -p` là Bash-specific và có thể đòi terminal; khi stdin bị redirect từ pipe, nó có thể đọc dữ liệu *nhầm thành câu trả lời*. Nếu input không được cung cấp, in usage/diagnostic ra stderr rồi trả **nonzero**.

### 13.3. Secret không nên là command history

Đừng yêu cầu người vận hành gõ mật khẩu vào một command string rồi script tìm nó trong history. History có thể bị ghi ra disk hoặc đồng bộ không phù hợp, không bảo đảm đầy đủ, không phù hợp cho CI. Dùng cơ chế secret được quản lý; nếu công cụ bắt buộc nhập tương tác, thiết kế workflow có chủ đích cho người vận hành thay vì tự động hóa bằng cách scrape terminal.

### 13.4. Config phải được version-control hoặc quản lý theo policy

File config có thể chứa:

```yaml
environment: staging
input_directory: /work/inputs
report_format: json
max_seconds: 30
```

Nội dung minh họa. Tránh đưa mọi config vào shell profile cá nhân. Nếu config chứa command template hoặc path executable, nó có thể là **code-equivalent** và cần quyền sửa, review, validation chặt. Secret thường nên tham chiếu qua ID/secret store chứ không commit trực tiếp.

### 13.5. Thiết kế retry và idempotence không phụ thuộc chuyện “đã làm hôm qua”

Command history không cho biết một bước deploy đã hoàn tất, partial failure hay chưa. Nếu job có thể được chạy lại:

- Có **run ID** và input version/manifest.
- Viết output atomically hoặc dùng no-overwrite/deduplication key theo nghiệp vụ.
- Phân biệt kết quả đã tồn tại và lỗi permission.
- Có checkpoint hoặc transaction/rollback khi thao tác nhiều bước.
- Tránh xóa dữ liệu cũ chỉ vì người vận hành “thường chạy lệnh này trước”.

Một script có trạng thái bền vững phải lưu nó vào **state store/artifact/log có hợp đồng**, không vào terminal session hoặc history file.

## 14. Status, stdout, stderr: giao thức theo dõi thực tế

Trong automation, công cụ điều phối cần biết:

```text
START_FAILED        (chưa khởi chạy được child)
EXITED(0)           (thành công theo quy ước của tool)
EXITED(nonzero)     (kết quả khác hoặc lỗi; phân loại theo tool)
TIMED_OUT/CANCELED  (bị dừng hoặc quá hạn)
```

Đừng thay chúng bằng phép đoán “một dòng prompt mới đã xuất hiện” hoặc “lịch sử có thêm command này”.

### 14.1. Chỉ dùng stdout cho dữ liệu được máy đọc

```sh
printf '%s\n' '42'        # stdout: dữ liệu
printf '%s\n' 'INFO: done' >&2  # stderr: chẩn đoán/log
```

Khi caller parse stdout thành số/JSON, prompt, lời nhắc hay thông báo debug không được xen vào. Logging phải có format và nơi lưu rõ ràng; stderr cũng cần được giới hạn để không lộ secrets.

### 14.2. POSIX shell: kiểm tra exit status ở đúng thời điểm

```sh
if grep -F -- 'READY' 'input.txt' >/dev/null; then
    printf 'Found\n'
else
    rc=$?
    case "$rc" in
      1) printf 'Not found\n' ;;
      *) printf 'Search failed: %s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

Ví dụ giả định tiện ích `grep` có hợp đồng exit 0 match, 1 no match, lớn hơn 1 error và hỗ trợ `--`. Lưu status **ngay sau** lệnh cần xét. Đặc biệt, một pipeline có thể báo status của stage cuối, che lỗi producer; Bash có `pipefail`, nhưng POSIX sh/CMD không có cách tương đương chung.

### 14.3. PowerShell: `$LASTEXITCODE` và `$?` không thay thế nhau

```powershell
# Chỉ minh họa cách xử lý native executable trên Windows:
& $env:ComSpec /d /c "exit /b 7"
$nativeCode = $LASTEXITCODE
if ($nativeCode -ne 0) {
    [Console]::Error.WriteLine("Native command failed: $nativeCode")
    exit $nativeCode
}
```

`$LASTEXITCODE` là mã exit numeric từ native command gần nhất theo ngữ cảnh thích hợp, còn `$?` là Boolean về thành công của pipeline/command gần nhất. Với cmdlet `-ErrorAction Stop` và `try/catch` hữu ích cho lỗi PowerShell; native program nonzero cần chính sách phiên bản cụ thể và kiểm tra mã rõ.

### 14.4. CMD: `ERRORLEVEL` cần lưu trước lệnh khác

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" (
  1>&2 echo ERROR: child exited with nonzero status
  endlocal & exit /b 7
)
endlocal & exit /b 0
```

Lệnh `cmd /d /c exit /b 7` cố ý mô phỏng lỗi, không thay quyền hay xóa dữ liệu. Trong batch, `%ERRORLEVEL%` được mở rộng ở thời điểm parse; nếu viết cả command và lần đọc status vào cùng một nhóm ngoặc, bạn có thể nhận giá trị cũ. Mẫu lưu mã ngay sau lệnh trên **dòng riêng ngoài block** tránh bẫy thường gặp đó.

### 14.5. Đợi process kết thúc thay vì dựa vào prompt

Nếu một app tạo child bằng Python `subprocess.run`, Node `spawn` hoặc .NET `ProcessStartInfo`, cần đợi exit/cancel, đọc stdout/stderr, giới hạn output, timeout và xử lý cả process descendants nếu có. Process được tạo thành công **không có nghĩa công việc đã hoàn thành**.

## 15. Mẫu Bash hoàn chỉnh: không alias, không history, không prompt

**Nhiệm vụ:** nhận một file text và một chuỗi cần tìm, in **số dòng chứa chuỗi** lên stdout. Đầu vào là **hai arguments**, lỗi in stderr; script không hỏi người dùng, không đọc history, không cần `~/.bashrc`, không gọi alias của người dùng.

File ví dụ `count-lines.sh`:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    printf 'Usage: %s INPUT_FILE LITERAL_PATTERN\n' "$0" >&2
}

if (( $# != 2 )); then
    usage
    exit 64
fi

input_file=$1
pattern=$2

if [[ ! -f $input_file ]]; then
    printf 'ERROR: input is not a regular file\n' >&2
    exit 66
fi

# Chỉ tìm executable theo PATH đã được deployment kiểm soát.
# type -P là Bash builtin, bỏ qua alias/function khi tìm external command.
grep_path=$(type -P grep) || {
    printf 'ERROR: grep executable missing\n' >&2
    exit 69
}

if [[ -z $grep_path || ! -x $grep_path ]]; then
    printf 'ERROR: grep executable unavailable\n' >&2
    exit 69
fi

# LC_ALL=C: ví dụ khớp literal theo byte trên input text.
# Không dùng shell alias hoặc eval; pattern và path là arguments.
if count=$(LC_ALL=C "$grep_path" -F -c -- "$pattern" "$input_file"); then
    printf '%s\n' "$count"
else
    rc=$?
    case "$rc" in
      1) printf '0\n' ;; # grep không tìm thấy dòng khớp
      *)
        printf 'ERROR: grep failed (status=%s)\n' "$rc" >&2
        exit "$rc"
        ;;
    esac
fi
```

### 15.1. Vì sao mẫu độc lập với phiên shell?

- **Không alias:** `grep_path` lấy từ `type -P` của **Bash**, rồi gọi executable path thực.
- **Không prompt:** input thiếu dẫn tới usage ở stderr + mã 64, không `read` câu trả lời.
- **Không history:** dữ liệu đến từ `$1` và `$2` của lần chạy hiện tại.
- **Không mượn config từ phiên tác giả:** caller phải cung cấp path input; muốn xác định tuyệt đối nên dùng absolute path hoặc cwd đã cấu hình.
- **Tách log/dữ liệu:** stdout là một số khi thành công/không match; stderr là chẩn đoán.
- **Đúng mã thoát nghiệp vụ:** grep 1 nghĩa không match; mã khác được báo lỗi.
- **Không eval input:** `"$pattern"` và `"$input_file"` luôn được truyền theo argument boundaries.

### 15.2. Phạm vi và giới hạn

`grep -F -c` đếm **số dòng có khớp**, không đếm tổng số lần xuất hiện. `LC_ALL=C` chọn so khớp theo byte, không tự thực hiện Unicode normalization/case folding. GNU/BSD grep thông dụng hỗ trợ `-F`, `-c`, `--`, nhưng các hệ khác cần kiểm tra.

`type -P` vẫn phụ thuộc PATH của process. Nếu PATH không đáng tin, một executable giả có thể bị chọn; khi chạy với quyền cao, hãy dùng path/version do deployment provision và bảo vệ quyền sửa. Code này chưa giới hạn input size, timeout hoặc bảo đảm file không bị đổi giữa preflight và read.

### 15.3. Chạy trong môi trường hạn chế để kiểm tra

```bash
# Chỉ chạy sau khi bạn tạo script và file dữ liệu demo trong workspace riêng:
env -i PATH="/usr/bin:/bin" LC_ALL=C \
    /usr/bin/env bash ./count-lines.sh "./demo data.txt" "READY"
```

`env -i` tạo environment ít biến cho một invocation. Các path `/usr/bin/env`, Bash và grep chỉ là ví dụ Unix thông dụng, không bảo đảm tồn tại trên mọi host. Nếu tool cần `HOME`, `TMPDIR`, certificate store hoặc config khác, quá ít biến có thể khiến nó không chạy; nên bổ sung những biến **được cho phép có chủ đích**.

Không dùng `env -i` như sandbox bảo mật, không chạy script không tin cậy chỉ vì environment trống. Script vẫn thực hiện logic dưới identity của process.

## 16. Mẫu PowerShell: chạy không profile, không cần history

**Nhiệm vụ tương tự:** nhận path và literal pattern, đọc file UTF-8 theo dòng, in số dòng khớp. Đây là một file PowerShell script không cần alias/function profile.

File `Count-Lines.ps1`:

```powershell
param(
    [string]$InputFile,
    [string]$Pattern
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Không dùng Mandatory cho ví dụ batch: host tương tác có thể hỏi
# giá trị còn thiếu. Tự kiểm tra rồi báo lỗi có mã thoát.
if (-not $PSBoundParameters.ContainsKey('InputFile') -or
    [string]::IsNullOrEmpty($InputFile) -or
    -not $PSBoundParameters.ContainsKey('Pattern')) {
    [Console]::Error.WriteLine(
        'Usage: Count-Lines.ps1 -InputFile PATH -Pattern TEXT'
    )
    exit 64
}

try {
    if (-not (Test-Path -LiteralPath $InputFile -PathType Leaf)) {
        [Console]::Error.WriteLine('ERROR: input file is unavailable')
        exit 66
    }

    $count = 0
    Get-Content -LiteralPath $InputFile -Encoding UTF8 -ErrorAction Stop |
        ForEach-Object {
            if ($_.Contains($Pattern)) {
                $count++
            }
        }

    [Console]::Out.WriteLine($count)
    exit 0
}
catch {
    [Console]::Error.WriteLine('ERROR: unable to process the input')
    exit 70
}
```

### 16.1. Gọi từ runner bằng flags tường minh

```powershell
# Khi đã có script và file demo, gọi bằng PowerShell 7+:
# pwsh -NoLogo -NoProfile -NonInteractive -File ./Count-Lines.ps1 `
#     -InputFile './demo data.txt' -Pattern 'READY'
```

Nếu chỉ có Windows PowerShell 5.1, executable thường là `powershell.exe` thay vì `pwsh`. `-NoProfile` tránh profile cá nhân; `-NonInteractive` tránh prompt; `-File` chạy code từ file đã quản lý. Tên executable phải được cấu hình theo runtime đích.

### 16.2. Giới hạn và khác biệt với ví dụ Bash

- `Get-Content -Encoding UTF8` đọc text theo UTF-8; nếu file có encoding khác, dữ liệu có thể bị hiểu sai.
- `.Contains($Pattern)` trên .NET string là tìm substring có phân biệt hoa/thường, không đồng nghĩa grep ở mọi locale/Unicode normalization.
- Ví dụ cho phép `-Pattern ''` nếu truyền tường minh (chuỗi rỗng khớp mọi dòng); nếu nghiệp vụ không cho phép, cần validate thêm `Pattern.Length -gt 0`.
- Với file cực lớn, pipeline có overhead; production cần stream reader/resource limits.
- `Test-Path` chỉ là preflight, không ngăn race; thao tác `Get-Content` vẫn có thể lỗi.
- `[Console]::Out.WriteLine` và `[Console]::Error.WriteLine` minh họa kết quả số và chẩn đoán tách biệt. Khi script cần xuất PowerShell objects, phải thiết kế contract khác.
- Lỗi chi tiết cần được ghi trong log hạn chế quyền truy cập; không phát exception nhạy cảm vào stdout.

### 16.3. Nếu gọi native executable từ PowerShell

Khi thay `Get-Content` bằng native `.exe`, hãy kiểm tra `$LASTEXITCODE` ngay sau lời gọi và phân loại theo hợp đồng tool. `$?` hay `try/catch` của PowerShell có semantics khác với numeric exit code của native process, nhất là giữa Windows PowerShell 5.1 và PowerShell 7+.

## 17. Mẫu CMD: batch không phụ thuộc DOSKEY macro và history

CMD batch khác Bash và PowerShell: nó có cú pháp biến `%NAME%`, quy tắc mở rộng ở lúc parse và DOSKEY macros không được dùng như alias trong batch files.

Ví dụ `verify-git.cmd` chỉ kiểm tra công cụ Git và in version khi tìm được qua PATH do launcher provision:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

where.exe git.exe >nul 2>&1
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: git.exe is not available on PATH
    endlocal & exit /b 69
)

git.exe --version
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: git.exe returned an error
)
endlocal & exit /b %rc%
```

**Vì sao mẫu không cần phiên console trước đó:**

- `git.exe` là tên executable cần tìm, không phải `doskey git=...`.
- Không đọc `doskey /history`, không dùng `PROMPT`, không hỏi input.
- `where.exe` thực hiện kiểm tra dependency; có thể trả lỗi nếu công cụ không tìm thấy.
- Mã thoát của `git.exe` được lưu ngay trên dòng tiếp theo và trả về caller.
- `setlocal` cô lập thay đổi biến trong batch; **không** cô lập quyền truy cập hoặc filesystem side effects.

**Giới hạn:** cả `where.exe` lẫn `git.exe` cần tồn tại/được tìm đúng trong môi trường. `where.exe` có thể vắng mặt hoặc không nằm trên PATH của image hạn chế. PATH không đáng tin có thể dẫn tới executable giả, nên trong môi trường nhạy cảm phải dùng path đầy đủ đã provision và bảo vệ; mẫu minh họa sự độc lập khỏi DOSKEY, **không** chứng nhận bất kỳ executable tìm được nào là an toàn.

### 17.1. Gọi batch trong CMD mới

```bat
cmd /d /c "C:\Jobs\verify-git.cmd"
```

Đường dẫn là minh họa; file chỉ chạy nếu thực sự được tạo ở đó. `/d` bỏ CMD AutoRun cho invocation, `/c` chạy rồi thoát. Gọi batch từ một phiên CMD khác không bảo đảm có macro DOSKEY của phiên người vận hành.

### 17.2. CMD escaping vẫn là vấn đề riêng

Không dựng lệnh từ tên tệp do user nhập rồi dùng `cmd /c` chỉ vì sample hoạt động với filename đơn giản. Các ký tự `&`, `|`, `>`, `<`, `%`, `!` và quote có thể ảnh hưởng parser. Batch nhận đường dẫn không tin cậy cần policy/kiểm thử nghiêm; nếu được, gọi native executable trực tiếp hoặc dùng API nhận đường dẫn literal.

## 18. Chạy trong cron, systemd, CI và Task Scheduler

Một script độc lập với interactive session **không tự động portable sang mọi scheduler**. Mỗi scheduler có cwd, identity, environment, cách kết nối stdio và cách báo failure riêng. Phải kiểm tra cả phần **launcher**.

### 18.1. Cron: môi trường nhỏ, không chờ lịch sử

```text
# Mẫu crontab cho host Unix có đúng các paths/tool:
SHELL=/bin/sh
PATH=/usr/bin:/bin
15 2 * * * /usr/bin/env bash /srv/jobs/count-lines.sh /srv/data/events.txt READY
```

Ý nghĩa: theo cú pháp crontab thông thường, job chạy vào phút 15 của giờ 2 mỗi ngày theo timezone/config của cron. Đây **không phải** ví dụ để chèn trực tiếp nếu host có timezone, quyền hoặc path khác; `cron` không bảo đảm Bash, script path hay input tồn tại.

Đừng kỳ vọng `~/.bashrc` của user được nạp; `SHELL=/bin/sh` là shell dùng xử lý command của cron, còn `/usr/bin/env bash` là **cách gọi Bash riêng** cho script. Nếu cần tool version cố định, tốt hơn biết chính xác Bash path/installation, không dùng `env` với PATH bất định.

**Quan sát lỗi:** config cron/mail/log collector theo vận hành; không dựa vào prompt hoặc lịch sử command để biết job đã chạy. Nếu redirect log vào file, thư mục log phải được provision quyền đúng và có rotation.

### 18.2. systemd service: khai báo identity, cwd, environment và executable

```ini
# Ví dụ về cấu hình unit trong một hệ thống Linux phù hợp.
[Unit]
Description=Count matching lines in a report

[Service]
Type=oneshot
User=report-worker
WorkingDirectory=/srv/app
Environment=PATH=/usr/bin:/bin
ExecStart=/usr/bin/bash /srv/app/jobs/count-lines.sh /srv/data/events.txt READY
StandardOutput=journal
StandardError=journal
```

Unit mẫu giả định account `report-worker`, Bash path, script và input đã được quản trị provision. `ExecStart` là cấu hình process invocation theo cú pháp systemd, **không phải một interactive Bash command line**; đừng giả định các operator shell `|`/`>` hoạt động như trong script.

Trong một dịch vụ thật, có thể giới hạn quyền thêm bằng systemd sandbox settings; đó là bước cấu hình được quản trị phê duyệt. Exit code và nhật ký service manager mới là bằng chứng thực thi, không phải prompt. Một unit `Type=oneshot` không chạy định kỳ nếu thiếu timer/trigger phù hợp.

### 18.3. CI: chỉ định shell và dependencies

Ví dụ cấu trúc một job trên CI hỗ trợ cú pháp shell rõ ràng:

```yaml
steps:
  - name: Count READY lines
    shell: bash
    run: |
      bash ./jobs/count-lines.sh ./data/events.txt READY
```

Cú pháp là ví dụ phong cách workflow, cần điều chỉnh theo CI provider. **Không** giả định runner đã cài Bash, grep hoặc file input. Pipeline nên có bước checkout/setup toolchain, môi trường/working directory được khai báo, kiểm soát secret và kiểm tra return code.

### 18.4. Windows Task Scheduler: không có PowerShell profile của user

Một Task Scheduler task có thể cấu hình:

```text
Program/script:  pwsh.exe
Arguments:       -NoProfile -NonInteractive -File "C:\Jobs\Count-Lines.ps1" -InputFile "C:\Data\events.txt" -Pattern "READY"
Start in:        C:\Jobs
Principal:       service account đã được provision
```

Ký hiệu trên là **ví dụ trường cấu hình**, không phải lệnh terminal. Task phải được cấp quyền đọc script/input và ghi log phù hợp; `pwsh.exe` phải tồn tại trên host hoặc thay bằng executable PowerShell được xác minh. `Start in` tách khỏi script path: nếu không đặt, relative paths có thể resolve ở cwd khác.

Task Scheduler có trạng thái chạy và mã kết quả nhưng không tự chứng minh nghiệp vụ đã thành công; script cần exit code rõ và log/hậu kiểm. “Run with highest privileges” không phải lựa chọn mặc định an toàn.

### 18.5. Một bảng so sánh điều kiện nền

| Launcher | Shell mặc định | Profile/history/alias cá nhân | Cần thiết lập rõ |
|---|---|---|---|
| Terminal interactive Bash | Shell user chọn | Có thể có | Không dùng làm chuẩn cho automation |
| Cron | Shell theo cấu hình/implementation | Không mặc định có | PATH, SHELL, cwd, env, logs, timezone |
| systemd service | Trực tiếp executable theo `ExecStart` (trừ khi tự gọi shell) | Không mặc định có | User, WorkingDirectory, Environment, exit policy |
| CI runner | Theo job/provider cấu hình | Không bảo đảm | Image/tool versions, shell, cwd, env/secrets |
| Windows Task Scheduler | Process được action chỉ định | Không mặc định có | Program, Arguments, Start in, principal, logging |
| Ứng dụng qua process API | Không có shell nếu direct invocation | Không tự nhận alias/history | Executable, argv, cwd/env, streams/timeout |

## 19. An toàn: prompt, profile và history còn có thể trở thành bề mặt tấn công

Phụ thuộc vào trạng thái phiên không chỉ làm job khó tái hiện; nó còn có thể mở rộng quyền của người không được ủy quyền khi automation chạy bằng service account hoặc administrator.

### 19.1. Profile là code có thể thực thi

Ví dụ một scheduled task chạy script có quyền cao, nhưng trước đó luôn `source ~/.bashrc` từ home của một user khác. Nếu user ấy có quyền sửa `.bashrc`, họ có thể thay code hoặc PATH sẽ được chạy ở ngữ cảnh có quyền cao.

**Chính sách đúng:** executable/script/module được chạy bằng identity cao cần nằm tại location được bảo vệ, profile cá nhân không nên là nguồn dependency của privileged workflow. Với Bash, phải xét cả `BASH_ENV` và exported functions; với PowerShell, xét profile, module path và function/alias có khả năng shadow command.

### 19.2. Alias có thể làm thay đổi ý nghĩa command

Giả sử một phiên tương tác định nghĩa:

```bash
# Chỉ là ví dụ shadow command, không chạy trong job:
alias rm='rm -i'
```

Người dùng gõ `rm` có thể thường được hỏi xác nhận và quen với một lớp bảo vệ `-i`. Nhưng trong script noninteractive, Bash không mặc định mở rộng alias, nên `rm` thực tế **không có lớp `-i`**. Nếu script xóa file dựa vào kỳ vọng “alias của tôi sẽ hỏi trước”, nó có thể xóa không cần hỏi.

Automation phải đặt **behavior cần thiết** vào code/flags và quy trình review, không trông đợi alias ngẫu nhiên. Trong một tác vụ dọn dữ liệu, nên có phạm vi đích cố định, kiểm tra path, chính sách no-overwrite/delete và dry-run khi phù hợp.

### 19.3. Các function/cmdlet bị shadow trong PowerShell

Một function/alias có tên trùng command có thể được PowerShell chọn theo thứ tự phân giải. Do đó script quản trị không nên nạp profile tùy ý rồi gọi một tên ngắn không kiểm soát.

```powershell
Get-Command -Name Get-ChildItem -All |
    Select-Object Name, CommandType, Source
```

Mẫu chỉ đọc để xác định **các command candidates**. Module-qualified cmdlet và môi trường `-NoProfile` giảm rủi ro shadow, nhưng script vẫn phải kiểm soát module load paths và dependency integrity.

### 19.4. History có thể lộ bí mật, nhưng không chứng minh được tác vụ đã làm

Không tự động trích xuất `~/.bash_history`, PSReadLine history hoặc DOSKEY history cho log. Dữ liệu ấy có thể chứa thông tin cá nhân, tên host, đường dẫn, secrets và không đầy đủ. Một audit trail đúng phải được ghi bởi **ứng dụng hoặc hệ thống điều phối** khi thực thi, không nhặt lại từ những gì người dùng có thể đã gõ.

### 19.5. Dùng `eval` hoặc `Invoke-Expression` để tái hiện history là rủi ro

```text
# Anti-pattern:
last_command = read_last_line_from_history()
execute_as_admin(last_command)
```

Lịch sử có thể chứa code tùy ý, command bị cắt, quote/escape theo shell khác và secret. Đừng chạy lại text đó dưới một principal có quyền cao. Nếu cần “replay”, hãy lưu **operation + typed parameters + versioned command implementation** trong hệ thống job được quản lý.

### 19.6. Alias/helper do user định nghĩa không phải chính sách bảo mật

Những bí danh như `safe-rm`, `deploy` hay `kubectl-prod` có thể chỉ là wrapper cá nhân; chúng không được review/pin và có thể trỏ môi trường khác theo phiên. Khi tổ chức cần hành vi chuẩn, đóng gói chúng thành **executable, CLI hoặc script được version-control**, test với automation identity, và phân quyền cụ thể.

## 20. Nếu thực sự phải tương tác với terminal thì sao?

Một số công cụ cũ chỉ có giao diện nhập lệnh tương tác; chúng có thể in prompt và chờ câu trả lời. Trường hợp đó **không làm prompt trở thành API ổn định**. Thứ tự giải pháp nên là:

1. Tìm **API, batch mode hoặc non-interactive flags** chính thức của công cụ.
2. Nếu công cụ chỉ nhận stdin, dùng protocol/định dạng input có hợp đồng và kiểm tra exit status.
3. Nếu không thể tránh terminal, dùng **PTY/terminal automation** được thiết kế riêng, pin version, timeout và phân loại các trạng thái đã biết.
4. Không chỉ nhìn ký hiệu prompt để đoán thành công; xác minh bằng kết quả hoặc **operation-specific marker**.
5. Không tự động gửi mật khẩu vào prompt có thể bị giả mạo bởi output không tin cậy.

### 20.1. SSH không nhất thiết cần một terminal giả

Trong các workflow SSH không tương tác, thường có thể sử dụng một remote command và cơ chế xác thực noninteractive, ví dụ:

```sh
# Chỉ minh họa; hostname và quyền cần được cấu hình đúng.
# ssh -o BatchMode=yes -T trusted-host.example 'hostname'
```

`-T` yêu cầu không cấp pseudo-terminal; `BatchMode=yes` giúp tránh password/passphrase prompts trong các ngữ cảnh SSH hỗ trợ. Tuy nhiên cấu hình remote shell, startup files và các program đích vẫn có thể thay hành vi; SSH host key phải được xác minh theo policy. **Không** làm yếu xác minh host chỉ để job không hỏi.

### 20.2. Container: `-i` và `-t` không thay thế nhau

Trong các CLI container, một option thường giữ stdin mở, một option yêu cầu phân bổ TTY. Chạy container với PTY có thể thay line buffering, màu/ANSI output và cách stream được trình bày. Trong CI không có TTY, một lệnh yêu cầu interactive TTY có thể lỗi.

Đừng dùng `-it` theo thói quen nếu task chỉ cần chạy lệnh batch và thu stdout/stderr. Xác định **stdin policy** và **TTY requirement** từ hợp đồng ứng dụng.

### 20.3. “Expected prompt” chưa chứng minh readiness

Với một daemon/web service, dấu prompt shell hoàn toàn không liên quan đến **đã sẵn sàng phục vụ**. Cần health check, readiness endpoint, socket handshake hoặc log marker có contract chính thức. Với một interactive database CLI, lời nhắc xuất hiện có thể chỉ nói CLI đang đợi nhập lệnh, không khẳng định transaction trước đó đã commit.

### 20.4. Nếu dùng expect-style tool, giới hạn phạm vi

Terminal automation (chẳng hạn tool tương tác qua PTY) cần:

- Biết chính xác version chương trình và prompt/state transitions.
- Timeout cho mỗi trạng thái và tổng run.
- Xử lý input echo/ANSI/color và locale.
- Cách phát hiện EOF, prompt bất ngờ, authentication failure.
- Hạn chế credential exposure và tránh logging secret.
- Hậu kiểm từ API/state thay vì suy kết quả qua prompt.

Đó là **phương án bất đắc dĩ** cho legacy interactive programs; phần lớn script xử lý tệp, build, deploy và report nên hoạt động không tương tác.

## 21. Runbook chẩn đoán “chạy trong terminal nhưng không chạy trong job”

Khi một automation thất bại còn lệnh thủ công thành công, đi theo các bước:

### Bước 1 — Xác nhận command thực sự là gì

Trong Bash:

```bash
type -a toolname
command -v toolname
```

Trong PowerShell:

```powershell
Get-Command -Name toolname -All |
    Select-Object Name, CommandType, Source
```

Trong CMD:

```bat
where.exe toolname.exe
doskey /macros
```

Các tên `toolname` là placeholder. Xem command đang là alias/function/builtin hay external executable; **không chạy** một command chỉ vì nó xuất hiện trong history. Với CMD, DOSKEY macros chủ yếu có ý nghĩa trong console tương tác, không thay thế binary trong batch.

### Bước 2 — So sánh session và runner đúng mục tiêu

Ghi nhận (theo policy bảo mật):

- Shell executable **và version**.
- Interactive/non-interactive mode; có TTY hay stdin redirect.
- Account, groups/token/permissions của process.
- PATH và command resolution.
- Working directory và thư mục chứa script.
- Locale/encoding, timezone, umask và file permissions.
- Các biến config **không chứa secret** mà job cần.

Không cần dump toàn bộ environment hoặc profile vào log. Nếu command path khác nhau giữa hai môi trường, sửa **dependency resolution** thay vì bắt runner giả làm terminal cá nhân.

### Bước 3 — Chạy lại bằng chế độ job thật

Ví dụ:

```sh
# Mẫu trên host Unix có Bash, chỉ dùng với script demo bạn đã kiểm tra:
env -i PATH=/usr/bin:/bin /usr/bin/env bash ./count-lines.sh \
    ./data.txt READY
```

Hoặc từ launcher PowerShell: `pwsh -NoProfile -NonInteractive -File ...`. Với CMD: `cmd /d /c ...`. Môi trường càng giống job thật (identity, cwd, mounts, paths, image), kết quả càng có ích.

### Bước 4 — Phân loại lỗi chính xác

| Dấu hiệu | Nguyên nhân cần xem | Hành động |
|---|---|---|
| `command not found` trong CI | Alias/function cá nhân hoặc PATH khác | Gọi executable và setup toolchain rõ |
| Chạy khác khi `-NoProfile` | Profile định nghĩa dependency ngầm | Đưa dependency vào script/config đã review |
| Lệnh đợi mãi không có output | Prompt/TTY, stdin chưa EOF, deadlock | Dùng noninteractive flags, timeout, drain streams |
| Đường dẫn tương đối báo không tìm thấy | CWD khác terminal | Đặt cwd hoặc absolute path |
| Định dạng ngày/chuỗi khác | Locale/timezone/encoding | Định nghĩa format và locale phù hợp |
| Success 0 nhưng không có artifact | Sai path, status bị che, logic thiếu hậu kiểm | Kiểm tra file/output/state, thu exit status từng bước |
| Job có quyền khác user | Scheduled task/service principal | Provision permission đúng scope |
| Output thêm dòng `PS>`/ANSI | Chạy mode tương tác/profile in text | Không parse terminal; dùng stdout protocol rõ |
| Command chỉ tồn tại ở shell cũ | Version manager/profile | Cài/pin dependency cho job |
| Script đọc nhầm một dòng stdin | Prompt fallback trong batch | Yêu cầu argument/config, fail nếu thiếu |

### Bước 5 — Ghi một kết luận có thể kiểm tra lại

```text
Operation:
Executable and version:
Runner identity:
Shell and interactive mode:
CWD / PATH policy:
Required input/config:
stdin/stdout/stderr policy:
Exit status / timeout:
Artifact or postcondition:
Confirmed hidden dependency removed:
```

Đừng chỉ ghi “đã thêm source ~/.bashrc nên chạy được”. Báo cáo phải cho thấy **đã loại dependency phiên làm việc** và có một invocation tự chứa, có thể tái hiện.

## 22. Ma trận kiểm thử chống phụ thuộc phiên

Để chứng minh script hoạt động mà không dựa vào prompt/alias/history, **chỉ chạy thử ở terminal tác giả là chưa đủ**. Cần thực hiện positive tests và negative tests trong môi trường gần giống runner thật.

| Ca thử | Thiết lập | Kỳ vọng |
|---|---|---|
| Interactive terminal | Shell có alias và history | Kết quả vẫn theo code, không theo alias |
| Noninteractive Bash | `bash script.sh` | Không cần `PS1` hoặc history |
| Bash environment sạch | `env -i` với biến cần thiết | Dependency được khai báo đầy đủ |
| Alias không tồn tại | Không nạp `.bashrc` | Script vẫn tìm executable/path đúng |
| Alias cùng tên nhưng khác nghĩa | Alias `grep` hoặc `ls` trong parent | Script không bị alias của parent đổi behavior |
| Function cùng tên command | Session PowerShell/Bash có function shadow | Command được phân giải đúng |
| PowerShell `-NoProfile` | Không có profile aliases/functions | Script vẫn chạy hoặc báo thiếu dependency rõ |
| CMD `/d` | Không áp dụng CMD AutoRun | Batch độc lập AutoRun |
| DOSKEY không có macro | CMD process mới | Batch không dùng macro `ll` |
| History không có hoặc rỗng | Job account mới | Không cần đọc history để tìm input |
| CWD bất kỳ | Chạy từ thư mục khác | Chỉ dùng cwd/config đã chỉ định |
| PATH không đầy đủ | Thiếu executable | Fail sớm, báo dependency |
| PATH có tool khác version | Tool version không mong muốn | Version check hoặc path pin phát hiện |
| Locale/encoding khác | UTF-8 vs code page khác | Có định dạng input/output rõ |
| stdin là EOF | Không có TTY | Không hỏi prompt/hang vô hạn |
| Prompt tùy biến | `PS1`/PowerShell prompt khác | Không phân tích prompt từ output |
| stdout có text như prompt | Tool in `"> "` trong data | Không coi data là tín hiệu command xong |
| Lệnh trả nonzero | Tool lỗi thật | Runner nhận nonzero và log đúng |
| No-match là kết quả hợp lệ | grep status 1 | Script map thành kết quả “0 dòng” theo contract |
| stderr có nhiều log | Child in nhiều diagnostic | Không deadlock; log có hạn |
| Timeout/cancel | Child treo/chờ input | Runner hủy và dọn process đúng policy |
| Không đủ quyền output | Identity worker thiếu write | Fail có kiểm soát; không chmod 777/auto sudo |
| Secret không hiện diện | CI thiếu secret policy | Fail rõ, không tìm từ history |
| Chạy lần thứ hai | Cùng input/artifact | Idempotence/overwrite policy được kiểm thử |
| Hai job song song | Chung workspace/config | Không race, không dùng temporary filename cố định |

### 22.1. Đặt tiêu chí pass/fail cho từng ca

Một test tốt không chỉ ghi “script không crash” mà cần ít nhất:

1. **Mã exit** đúng theo contract.
2. **stdout** đúng schema (số, JSON hoặc artifact ID) và không lẫn prompt/debug.
3. **stderr** có chẩn đoán khi lỗi, không chứa secret.
4. **Đúng file/state** bị đọc/ghi, không lệ thuộc cwd tùy ý.
5. **Không có phụ thuộc** vào alias, profile, history hoặc thao tác tay trước đó.
6. **Không bị treo** khi stdin đóng, môi trường noninteractive hoặc tool trả lỗi.

### 22.2. Cách tạo test không tương tác trên Unix

Với một script demo đã được review:

```bash
env -i PATH=/usr/bin:/bin LC_ALL=C \
    /usr/bin/env bash ./count-lines.sh ./input-demo.txt READY
rc=$?
printf 'script exit status: %s\n' "$rc"
```

Ví dụ chỉ đọc file demo, không gọi alias/history. `env -i` không bảo đảm mọi dependency đều đủ; muốn test đúng production phải cấu hình identity, cwd, volume/mount, secrets và OS/tool version tương ứng. Khi job cần Bash, test Bash thật; không thay bằng `sh` rồi suy syntax tương đương.

### 22.3. Cách tạo test không profile trên PowerShell

```powershell
# Trong một môi trường PowerShell đã cài pwsh và có file demo:
# pwsh -NoProfile -NonInteractive -File ./Count-Lines.ps1 -InputFile ./input-demo.txt -Pattern READY
# $code = $LASTEXITCODE
# if ($code -ne 0) { throw "Job failed: $code" }
```

Trong PowerShell, việc xem `$LASTEXITCODE` ngay sau native process quan trọng; đừng chạy nhiều lệnh khác rồi dựa vào status đã bị cập nhật. Test cả Windows PowerShell 5.1 nếu hệ thống thực sự hỗ trợ nó, vì behavior của native argument passing, text encoding và module loading có thể khác PowerShell 7.

### 22.4. Dry-run, mock runner và integration test

**Unit test** có thể mock command runner để kiểm tra argument list, đường dẫn, exit code mapping và không prompt. **Integration test** phải chạy executable/shell thật để phát hiện alias shadowing, PATH behavior, encoding và permission. Cần cả hai: mock không chứng minh hệ điều hành nhận args đúng; chạy thực một lần ở terminal không chứng minh xử lý lỗi đầy đủ.

### 22.5. Kiểm thử một tình huống bị động thường bị bỏ sót

Một người vận hành mở terminal rồi chạy một số lệnh chuẩn bị: `cd project`, `export VAR=...`, `alias deploy=...`, `source .env`. Sau đó script chạy thành công. **Test quan trọng** là mở một process mới với cwd/environment xác định, không làm các bước chuẩn bị thủ công ấy, rồi chạy lại. Mọi thứ bắt buộc phải xuất hiện trong **lệnh gọi, deployment setup hoặc file config** do ứng dụng quản lý.

## 23. Bài tập thực hành có đáp án

### Bài A — Alias có phải executable không?

**Tình huống:** Trong Bash interactive có `alias gs='git status --short'`. Lệnh `gs` chạy tốt, nhưng CI báo `gs: command not found`.

**Đáp án:** `gs` chỉ là alias của session và Bash noninteractive không mặc định mở rộng alias. Viết `git status --short` (với executable/version đúng) trong script, thay vì tự nạp `.bashrc` để cố tái tạo phiên người dùng.

### Bài B — Có nên bật `expand_aliases` cho mọi script?

**Đáp án:** Không. Trong Bash, `shopt -s expand_aliases` cho phép alias expansion ở noninteractive mode, nhưng vẫn có ràng buộc **thời điểm parse** và nguồn alias. Nó khiến script phụ thuộc vào text replacement và config phiên; không phải giải pháp mặc định cho automation. Logic tái sử dụng nên là function/code được version-control.

### Bài C — Prompt trở lại có nghĩa bước deploy thành công?

**Đáp án:** Không. Shell có thể hiển thị prompt ngay cả khi lệnh trả nonzero. Phải xem **exit status, logs và hậu điều kiện**: artifact đúng version, service health/readiness hoặc trạng thái do API xác nhận. Prompt là giao diện tương tác, không phải kết quả nghiệp vụ.

### Bài D — `$-` và `test -t 0` khác gì?

**Đáp án:** Trong Bash, `$-` có flag `i` khi shell ở interactive mode. `test -t 0` kiểm tra stdin có nối terminal hay không. Chúng kiểm tra **hai thuộc tính khác nhau**; có terminal không chứng minh shell interactive, và không có terminal không chứng minh stdin luôn là EOF.

### Bài E — Vì sao script không được đợi `"$ "`?

**Đáp án:** Dấu prompt có thể bị thay, không được in ở noninteractive mode, hoặc xuất hiện trong **dữ liệu stdout**. Regex prompt sẽ dễ báo sai hoặc treo. Đợi process exit hoặc protocol marker được thiết kế rõ, kèm timeout.

### Bài F — `source ~/.bashrc` sửa lỗi thiếu PATH có phải giải pháp ổn định?

**Đáp án:** Không. `.bashrc` là code tùy biến, có thể đổi theo user/host, phụ thuộc TTY và chứa side effects. Tốt hơn đóng gói toolchain/version, setup PATH/env trong launcher/config được review rồi kiểm tra executable thật.

### Bài G — `BASH_ENV` có thể ảnh hưởng noninteractive Bash?

**Đáp án:** Có. Khi Bash chạy noninteractive trong những trường hợp hỗ trợ, nó có thể đọc startup file theo biến `BASH_ENV`. Do đó “không có prompt” không đồng nghĩa “không tải code khởi động”. Trên runner quan trọng cần quản lý **environment và startup behavior**.

### Bài H — `command -v` có xác nhận một executable thật?

**Đáp án:** Không nhất thiết. Tùy shell, nó có thể nhận biết alias, function hoặc builtin. Muốn external program trong Bash, `type -P` có thể tìm path; PowerShell dùng `Get-Command -CommandType Application`. Trong cả hai trường hợp vẫn phải kiểm soát PATH/ownership và version.

### Bài I — CMD DOSKEY macro có dùng được trong batch không?

**Tình huống:** Người dùng đặt `doskey ll=dir /a`, sau đó tạo file `job.cmd` chỉ chứa `ll`.

**Đáp án:** Không nên kỳ vọng macro được mở rộng trong batch; DOSKEY macros phục vụ CMD console tương tác. Batch phải gọi `dir /a` hoặc executable cụ thể, không dùng macro như API.

### Bài J — `cmd /d` có xóa hết environment không?

**Đáp án:** Không. `/d` tắt CMD AutoRun trong invocation tương ứng, nhưng không xóa PATH, biến môi trường kế thừa, file config hay quyền process. Nó giúp loại **một nguồn tùy biến**, không là sandbox.

### Bài K — `Get-History` có trả lịch sử của phiên PowerShell hôm qua?

**Đáp án:** Không được bảo đảm. `Get-History` gắn với history của session PowerShell hiện tại theo engine; PSReadLine có thể lưu một loại history riêng theo cấu hình. Process/job mới không có hợp đồng truy cập toàn bộ lệnh cũ. Hãy truyền input trực tiếp và ghi log nghiệp vụ.

### Bài L — Trong PowerShell `where` có phải `where.exe`?

**Đáp án:** Không nhất thiết. `where` có thể được phân giải thành alias `Where-Object`, trong khi `where.exe` là Windows executable. Dùng `Get-Command -All` để xem command discovery và gọi tên/path phù hợp.

### Bài M — Chạy `pwsh -NoProfile -NonInteractive` có nghĩa mọi dependency đều đầy đủ?

**Đáp án:** Không. Nó tránh profile và các lời hỏi tương tác theo cơ chế PowerShell, nhưng không tự cài executable, định nghĩa PATH/cwd, cấp quyền, set biến config hay sửa lỗi encoding. Script phải có **dependency preflight** và input validation.

### Bài N — `./data.txt` luôn trỏ cùng file?

**Đáp án:** Không. Relative path được resolve theo **working directory của process**, có thể khác giữa terminal, CI, cron và Task Scheduler. Cần cấu hình cwd hoặc chuyển file path thành absolute path có kiểm tra; đừng suy thư mục làm việc từ history.

### Bài O — Biến chỉ set mà không export có được child `sh -c` nhận?

**Đáp án:** Thông thường không. Trong POSIX-like shell, biến shell chưa export không xuất hiện trong environment của child được gọi bằng `exec`. Dùng `export` cho biến được phép hoặc truyền `env`/arguments theo hợp đồng. Alias và history còn ít phù hợp hơn để chia sẻ state.

### Bài P — Vì sao `Get-ChildItem Env:` không nên luôn được ghi vào log?

**Đáp án:** Environment có thể chứa token, URL nội bộ, credential hoặc dữ liệu nhạy cảm. Dump toàn bộ env chỉ để debug PATH là mở rộng rủi ro lộ bí mật. Chỉ ghi các biến **được phép**, redaction và metadata đủ dùng.

### Bài Q — Câu lệnh `important-tool | tee log` báo thành công?

**Tình huống:** `important-tool` lỗi, `tee` thành công và script trả 0.

**Đáp án:** Trạng thái pipeline trong shell thường có thể chỉ phản ánh stage cuối; lệnh log sau đó còn có thể ghi đè status. Trong Bash, `pipefail` và lưu status ngay giúp tránh một số bẫy; với job nghiêm túc có thể chạy các bước riêng để giữ mã của producer/consumer. CMD và POSIX sh không có chung cơ chế `PIPESTATUS`.

### Bài R — Thiếu file input thì hỏi user hay trả lỗi?

**Đáp án:** Với batch/automation nên **trả lỗi rõ + nonzero**, không bất ngờ `read`, `Read-Host` hoặc `set /p`. Prompt có thể treo hoặc đọc nhầm stdin pipeline. UI interactive có thể là một lớp riêng dùng cùng core logic.

### Bài S — Dùng command history để rollback?

**Tình huống:** Deploy lỗi, script định lấy “command trước” từ `.bash_history` rồi chạy ngược.

**Đáp án:** Không an toàn. History không đầy đủ, không lưu chính xác input/output/state và có thể chứa code tùy ý. Rollback cần **deployment manifest, artifact version, state/transaction journal và thao tác được ủy quyền** theo policy, không đánh giá lại command text từ history.

### Bài T — Thiết kế job CI độc lập với phiên làm việc

**Yêu cầu:** Nêu tối thiểu sáu yếu tố một job có thể chạy từ môi trường sạch cần khai báo.

**Đáp án:** (1) Shell/runtime và version; (2) executable/toolchain và PATH; (3) identity/quyền; (4) cwd và đường dẫn input/output; (5) arguments/config/secret scope; (6) locale/encoding/timezone phù hợp; (7) stdin và interactive policy; (8) stdout/stderr/exit code; (9) timeout/cancellation; (10) state/idempotence và hậu kiểm. Không dùng prompt, alias hay history làm nguồn bắt buộc cho bất kỳ yếu tố nào.

## 24. Checklist và kết luận

### 24.1. Checklist dành cho code review

- [ ] Script có **shebang/interpreter** hoặc lệnh gọi runtime rõ ràng.
- [ ] Có tất cả **tham số bắt buộc**, thiếu input thì fail với usage và nonzero.
- [ ] Không dùng `alias`, DOSKEY macro hoặc PowerShell alias cá nhân làm dependency.
- [ ] Các function/module cần thiết nằm trong script hoặc dependency được version-control/bảo vệ.
- [ ] Không `source ~/.bashrc` hoặc load PowerShell profile chỉ để khôi phục môi trường tương tác.
- [ ] Kiểm soát `BASH_ENV`, `ENV`, startup code và module paths khi threat model yêu cầu.
- [ ] Cài/pin **executable/version** và giải quyết PATH bằng chính sách phù hợp.
- [ ] Chỉ rõ cwd và quản lý relative paths.
- [ ] Environment, locale, timezone, encoding và quyền file mới được khai báo/kiểm chứng.
- [ ] stdout là dữ liệu theo schema; stderr là chẩn đoán, không in prompt vào output máy đọc.
- [ ] Không parse ký hiệu `$`, `#`, `PS>` hoặc ANSI color để xác định job thành công.
- [ ] Không phụ thuộc stdin/TTY tương tác; có timeout và chính sách hủy.
- [ ] Không lấy input, secret hoặc trạng thái đã làm từ command history.
- [ ] Có **exit status** và hậu kiểm; không che lỗi khi qua pipeline/log.
- [ ] Có idempotence/rollback hoặc policy chạy lại theo nghiệp vụ.
- [ ] Không log toàn bộ environment/history hay credential.
- [ ] Đã test với Bash noninteractive, PowerShell `-NoProfile -NonInteractive` hoặc CMD `/d` theo hệ đích.
- [ ] Đã test **không alias/profile/history**, PATH thiếu và cwd khác.
- [ ] Đã test bằng đúng **service account/runner identity**, không chỉ terminal của developer.

### 24.2. Tư duy thực hành: từ tiện ích phiên sang contract của chương trình

| Cách thao tác nhanh của con người | Cách thiết kế cho automation |
|---|---|
| Gõ alias `gs` | Gọi `git status --short` với version/tool path đã xác minh |
| Copy lệnh từ history | Lưu operation/input trong manifest hoặc job request |
| Chờ prompt `$` | Đợi exit code hoặc readiness API |
| `source ~/.bashrc` | Setup toolchain/env chính thức và test không profile |
| `cd project` bằng tay | Đặt cwd qua launcher hoặc path tuyệt đối |
| Nhập config khi được hỏi | Truyền arguments/config/secret manager rõ |
| Thấy dòng “Done” là xong | Kiểm tra exit status và hậu điều kiện |
| Chạy lại command hôm qua để rollback | Dùng artifact/state version và rollback plan có kiểm soát |

**Kết luận:** Prompt, alias và lịch sử phiên là những công cụ **tốt cho con người thao tác**, nhưng **không phải nền tảng đáng tin cho automation**. Một job bền vững phải gọi executable và script đã quản lý, nhận input có cấu trúc, xác định môi trường chạy, không hỏi tương tác bất ngờ, kiểm tra exit status và lưu state ở nơi có hợp đồng. Cách đó giúp cùng một công việc vận hành được trong Bash, PowerShell, CMD, CI, cron, systemd và Task Scheduler mà không lệ thuộc vào thói quen của người đang mở terminal.

### Tài liệu tham khảo kỹ thuật

- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html).
- [GNU Bash Manual — Aliases](https://www.gnu.org/software/bash/manual/html_node/Aliases.html).
- [GNU Bash Manual — Bash History Facilities](https://www.gnu.org/software/bash/manual/html_node/Bash-History-Facilities.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles).
- [Microsoft Learn — about_Command_Precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).
- [Microsoft Learn — about_History](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_history).
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — Doskey](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/doskey).
- [Microsoft Learn — Cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-start-page).
- [Linux man-pages — crontab(5)](https://man7.org/linux/man-pages/man5/crontab.5.html).
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).
