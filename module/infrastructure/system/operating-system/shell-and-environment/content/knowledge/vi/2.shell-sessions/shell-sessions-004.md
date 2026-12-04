# Phiên tương tác và phiên không tương tác

Một lệnh có thể được gõ trực tiếp trong cửa sổ terminal, được chạy từ tệp script, từ tác vụ CI/CD, hoặc từ trình lập lịch. Những trường hợp này có thể dùng cùng **Bash** hoặc **PowerShell**, nhưng cách shell nhận lệnh, nạp cấu hình, xử lý câu hỏi dành cho người dùng và báo lỗi có thể khác nhau. Phân biệt **phiên tương tác** (*interactive session*) với **phiên không tương tác** (*non-interactive session*) là nền tảng để viết script tự động hóa an toàn, lặp lại được và dễ kiểm tra.

Trong chương **Phiên làm việc** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào trạng thái tương tác của shell, mối liên hệ với terminal/TTY và phiên đăng nhập, cách nhận biết trong Bash và PowerShell, cùng các quy tắc chuyển một thao tác thủ công thành script có thể chạy ổn định.

## 1. Hai cách làm việc với shell

**Phiên shell tương tác** là phiên được thiết lập để người dùng trao đổi trực tiếp với shell: shell thường hiện dấu nhắc (*prompt*), đọc lệnh, thực thi rồi sẵn sàng nhận lệnh tiếp theo. Ví dụ: mở GNOME Terminal và nhập các lệnh trong Bash, hoặc mở Windows Terminal với một tab PowerShell.

**Phiên shell không tương tác** là phiên thực thi lệnh hay script theo đầu vào đã xác định mà không vận hành như một vòng lặp hỏi–đáp tại prompt. Ví dụ: `bash backup.sh`, `bash -c 'date'`, `pwsh -File ./build.ps1`, bước `run` trong CI/CD hoặc một tác vụ chạy theo lịch.

| Tiêu chí | Tương tác | Không tương tác |
| --- | --- | --- |
| Nguồn lệnh thường gặp | Người dùng nhập từng lệnh tại prompt | Đối số `-c`/`-Command`, tệp script, luồng lệnh hoặc chương trình gọi |
| Dấu nhắc shell | Thường có | Thường không có |
| Mục tiêu | Thăm dò, kiểm tra, thao tác linh hoạt | Thực hiện công việc đã mô tả, tái lập, tự động hóa |
| History, completion, chỉnh sửa dòng lệnh | Thường được hỗ trợ hoặc bật | Thường không được dùng |
| Hỏi người dùng | Có thể phù hợp | Thường gây treo hoặc lỗi nếu thiếu đầu vào |
| Kết quả quan trọng | Thông báo có thể đọc và phản hồi ngay | `stdout`, `stderr`, mã thoát, tệp đầu ra, log |
| Cấu hình khởi động | Thường nạp cấu hình dành cho người dùng tương tác | Có thể nạp bộ cấu hình khác hoặc không nạp cấu hình tương tác |
| Điều khiển tiến trình | Có thể có job control khi có terminal phù hợp | Thường chạy và kết thúc theo hợp đồng của script/công cụ gọi |

Đây là mô tả **hành vi điển hình**, không phải mọi hệ thống đều hoạt động giống hệt. Một shell tương tác có thể không có terminal đúng nghĩa, và một chương trình chạy không tương tác vẫn có thể nhận dữ liệu qua `stdin`.

## 2. Sơ đồ luồng thực thi

```text
                     CÙNG MỘT HỆ ĐIỀU HÀNH
                            │
             ┌──────────────┴──────────────┐
             ▼                             ▼
     Người dùng mở terminal       CI/CD / scheduler / chương trình
             │                             │
             ▼                             ▼
   Terminal emulator + PTY       Lệnh, script và tham số cố định
             │                             │
             ▼                             ▼
     Shell tương tác              Shell không tương tác
       hiện prompt                 chạy theo kịch bản
             │                             │
             └──────────────┬──────────────┘
                            ▼
             Lệnh nội bộ / chương trình con
                            │
                            ▼
             Kernel: tiến trình, tệp, I/O, quyền
```

Cả hai chế độ đều sử dụng cùng các cơ chế hệ điều hành để chạy chương trình, kiểm tra quyền, dùng biến môi trường và xử lý luồng dữ liệu. **Tính tương tác là đặc tính của cách shell được khởi chạy và vận hành**, không phải đặc tính riêng của kernel.

Ví dụ trên Bash:

```bash
# Gõ trực tiếp vào Bash tương tác: một lệnh trong phiên đang mở
pwd

# Chạy một Bash khác để thực thi một lệnh rồi kết thúc
bash -c 'pwd'

# Chạy nội dung từ tệp script bằng Bash mới, thông thường không tương tác
bash ./report.sh
```

Lệnh `pwd` có thể cho cùng kết quả nếu cùng thư mục làm việc, nhưng môi trường, tệp cấu hình đã nạp và trạng thái shell của ba trường hợp có thể khác nhau.

## 3. Terminal/TTY không đồng nghĩa với chế độ tương tác

Một **terminal** hay **pseudo-terminal (PTY)** là kênh vào/ra dành cho ứng dụng dòng lệnh. Trên hệ Unix, các file descriptor chuẩn thường là `0` (**stdin**), `1` (**stdout**) và `2` (**stderr**). Khi shell chạy từ cửa sổ terminal, những luồng này thường nối với PTY. Trong tác vụ nền hoặc CI, chúng thường nối với pipe, tệp hoặc dịch vụ thu thập log.

Tuy nhiên, có **hai câu hỏi độc lập**:

1. **Shell có chạy tương tác không?** Điều này do chế độ vận hành của shell quyết định.
2. **Một luồng có nối với terminal không?** Điều này do các file descriptor và môi trường tiến trình quyết định.

Trong Bash, kiểm tra riêng hai câu hỏi đó:

```bash
# Kiểm tra Bash hiện tại có bật chế độ tương tác hay không
case $- in
  *i*) printf 'Bash dang tuong tac\n' ;;
  *)   printf 'Bash dang khong tuong tac\n' ;;
esac

# Kiểm tra stdin (fd 0) và stdout (fd 1) có nối với terminal hay không
if [[ -t 0 ]]; then
  printf 'stdin la terminal\n'
else
  printf 'stdin khong phai terminal\n'
fi

if [[ -t 1 ]]; then
  printf 'stdout la terminal\n'
else
  printf 'stdout khong phai terminal\n'
fi
```

Trong Bash, ký tự `i` trong biến đặc biệt `$-` cho biết *tùy chọn interactive* đang bật. Biểu thức `[[ -t 0 ]]` chỉ kiểm tra **stdin có là terminal hay không**, vì vậy **không dùng `-t` làm cách duy nhất để kết luận shell có tương tác**.

| Tình huống | Bash tương tác? | `stdin` có thể là TTY? | Giải thích |
| --- | --- | --- | --- |
| Bash được mở bình thường trong terminal | Có | Có | Trường hợp tương tác phổ biến |
| `bash -c 'echo hello'` gọi từ terminal | Không | Có | Shell con không tương tác vẫn có thể kế thừa TTY |
| `bash -i -c 'echo hello'` | Có, do `-i` | Có hoặc không | Ép chế độ tương tác; có thể hiện cảnh báo job control nếu không có TTY |
| `bash ./task.sh < input.txt` | Không | Không, với fd 0 | Shell chạy script; stdin được chuyển từ tệp |
| Bash được chạy bởi một tác vụ CI | Thường không | Thường không | Đầu vào/đầu ra do runner thiết lập |

Lệnh `tty` trên Unix có thể cho biết terminal nối với **stdin** của tiến trình. Khi stdin không phải terminal, nó thường in `not a tty`. Kết quả đó cũng không chứng minh một shell đang chạy tương tác hay không. Đừng nhầm **“có cửa sổ terminal”** với **“đang có shell tương tác”**: trong một tab terminal, bạn vẫn có thể chạy những shell con không tương tác.

## 4. Phiên tương tác trong Bash

Khi khởi chạy Bash để nhận lệnh từ terminal, Bash thường bật chế độ tương tác, hiển thị prompt dựa trên cấu hình (`PS1`) và cho người dùng thực hiện nhiều lệnh nối tiếp:

```text
$ pwd
/home/lan/project
$ git status --short
$ echo 'Đang kiểm tra'
Đang kiểm tra
$ exit
```

Trong phiên như vậy, người dùng có thể sửa lệnh trước khi chạy, dùng history/completion (tùy cấu hình), đọc thông báo lỗi rồi quyết định bước kế tiếp. Tính năng **job control** của Bash có thể cho phép điều khiển tác vụ tiền cảnh và hậu cảnh (`Ctrl+Z`, `jobs`, `fg`, `bg`) khi môi trường terminal hỗ trợ; việc có tương tác không bảo đảm job control hoạt động nếu không có terminal phù hợp.

Bash nhận một số tùy chọn liên quan:

```bash
# Bash chạy lệnh rồi kết thúc: không tương tác theo mặc định
bash -c 'printf "done\n"'

# Buộc Bash chạy tương tác dù dùng -c
bash -i -c 'printf "interactive shell\n"'

# Chạy một shell tương tác lồng bên trong shell hiện tại
bash -i
```

Lệnh cuối cùng mở shell con, nên `exit` thường chỉ kết thúc shell con và quay về shell cha. Nếu ép `-i` khi không có TTY, Bash có thể cảnh báo như `cannot set terminal process group` hoặc `no job control in this shell`; điều đó không phủ nhận chế độ tương tác đã được yêu cầu.

## 5. Phiên không tương tác trong Bash

Bash thường chạy **không tương tác** khi được yêu cầu thực thi một tệp hoặc lệnh:

```bash
# Chạy tệp script
bash ./backup.sh

# Chạy một lệnh cụ thể
bash -c 'printf "build\n"'

# Cấp lệnh thông qua stdin của Bash
printf '%s\n' 'printf "stdin command\n"' | bash
```

Trong lệnh thứ ba, **stdin đang mang chính mã lệnh** cho Bash. Điều này khác với trường hợp `bash ./backup.sh < data.txt`: khi đã chọn script bằng đường dẫn, Bash đọc mã từ script và `stdin` vẫn có thể cấp **dữ liệu** cho lệnh `read` bên trong script. Phân biệt nguồn mã lệnh với đầu vào dữ liệu là điều cần thiết khi thiết kế script có pipeline hoặc redirection.

### Cách kiểm chứng chế độ chạy

Để thử ngay mà không tạo thêm tệp, sử dụng:

```bash
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
```

Kết quả thường là `non-interactive`, kể cả khi bạn gõ câu lệnh đó từ một cửa sổ terminal tương tác: **Bash con** chạy lệnh với `-c` và không có tùy chọn `-i`.

Lệnh đối chiếu:

```bash
bash -i -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
```

Lệnh thứ hai in `interactive`, đồng thời có thể phát sinh cảnh báo tùy trạng thái TTY/job control.

Trong công việc tự động hóa, tiến trình chạy script cần có **điểm kết thúc rõ ràng**, mã thoát thể hiện thành công/thất bại và không phụ thuộc vào việc người dùng đang ở trước màn hình.

## 6. Tương tác và đăng nhập là hai trục phân loại riêng

Một nhầm lẫn phổ biến là coi **interactive** và **login shell** là một. Thực tế chúng chỉ hai đặc tính khác nhau:

- **Interactive**: shell có đang chạy ở chế độ tương tác hay không.
- **Login shell**: shell có được khởi chạy theo quy ước phiên đăng nhập hay không. Trạng thái này chủ yếu ảnh hưởng đến tệp cấu hình khởi động và hành vi chuẩn bị môi trường.

Trong Bash có thể gặp cả bốn tổ hợp:

| Interactive? | Login? | Ví dụ minh họa | Kết quả cần hiểu |
| --- | --- | --- | --- |
| Có | Có | `bash --login -i` trong terminal | Shell nhận lệnh tương tác và dùng cơ chế cấu hình login |
| Có | Không | `bash -i` | Shell tương tác thông thường, không yêu cầu login |
| Không | Có | `bash --login -c 'echo ready'` | Chạy lệnh rồi thoát, vẫn yêu cầu chế độ login |
| Không | Không | `bash -c 'echo ready'` hoặc `bash script.sh` | Tổ hợp phổ biến cho script |

Một cửa sổ terminal emulator có thể cho phép chọn “run command as login shell”. SSH cũng có thể khởi tạo môi trường login tùy cách đăng nhập và cấu hình máy xa. Vì vậy, **không thể suy chế độ login chỉ từ việc có hay không có cửa sổ terminal**.

Đối với Bash, có thể kiểm tra trạng thái login bằng lệnh nội bộ:

```bash
if shopt -q login_shell; then
  printf 'Bash login shell\n'
else
  printf 'Bash non-login shell\n'
fi
```

Lệnh `shopt` ở đây dành cho **Bash**; không dùng nguyên xi để suy trạng thái của PowerShell, `cmd.exe` hay các shell khác.

## 7. Tại sao tệp cấu hình khởi động lại khác nhau?

Một script có thể chạy được khi bạn gõ trực tiếp nhưng lại lỗi `command not found` trong CI hoặc cron. Nguyên nhân thường là **môi trường khởi động khác nhau**: phiên tương tác có thể nạp alias, hàm, PATH bổ sung hoặc cấu hình SDK mà shell không tương tác không có.

Với Bash được gọi **bằng tên Bash thông thường**, quy tắc chính như sau (không bao quát mọi ngoại lệ như Bash hoạt động ở chế độ tương thích `sh`, cách khởi chạy qua SSH hoặc chính sách của hệ điều hành):

| Kiểu Bash | Tệp khởi động thường đọc |
| --- | --- |
| Interactive login | `/etc/profile`, sau đó tệp đầu tiên tồn tại và đọc được trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| Interactive non-login | `~/.bashrc` |
| Non-interactive thông thường | Không tự đọc `~/.bashrc`; có thể đọc tệp do biến `BASH_ENV` chỉ định |
| Non-interactive login | Có thể đọc các tệp cấu hình login vì dùng `--login`, và các quy tắc dành cho shell không tương tác cần được xét theo cách khởi chạy |

Những tệp đó có thể *source* lẫn nhau theo thiết lập của từng tài khoản. Chẳng hạn, `~/.bash_profile` thường gọi `~/.bashrc` để tái sử dụng cấu hình, nhưng đó là **nội dung do người dùng hoặc hệ thống quyết định**, không phải hành vi tự động của mọi bản Bash. Tương tự, `BASH_ENV` chỉ có tác dụng khi được đặt đúng trong môi trường của Bash không tương tác và đường dẫn có thể được đọc.

Ví dụ đặt alias chỉ dành cho việc gõ lệnh thủ công:

```bash
# Ví dụ một đoạn trong ~/.bashrc
alias ll='ls -alF'
```

Không nên giả định alias `ll` tồn tại khi `bash ./deploy.sh` được gọi từ CI. Script nên gọi chương trình thật (`ls`, `git`), không dựa vào alias tương tác. Việc sửa `~/.bashrc` để “chữa” CI có thể không hiệu quả nếu CI không hề đọc tệp này.

### Tổ chức cấu hình hợp lý

- Biến môi trường và đường dẫn cần thiết cho **script** nên được khai báo bằng cấu hình của runner/service hoặc truyền rõ ràng lúc chạy.
- Alias, prompt, màu sắc, history và phím tắt thuộc cấu hình **tương tác**; chỉ bật khi thích hợp.
- Script cần chương trình trong `PATH` phải kiểm tra hoặc khai báo đầu vào đó, thay vì dựa vào cấu hình không chắc đã được nạp.
- Không sao chép nguyên bộ cấu hình shell tương tác vào tác vụ chạy nền nếu chúng chứa lệnh chờ người dùng, thay đổi đầu ra hoặc tự khởi chạy chương trình.

Ví dụ một script Bash dùng chương trình `git` có thể kiểm tra điều kiện tiên quyết:

```bash
#!/usr/bin/env bash

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git is missing from PATH\n' >&2
  exit 127
fi

git --version
```

Kiểu kiểm tra này giúp lỗi được phát hiện sớm, rõ ràng trong log của phiên không tương tác.

## 8. Bash và PowerShell: giống nhau về mục đích, khác nhau về cú pháp

PowerShell cũng có thể chạy ở chế độ nhập lệnh trực tiếp hoặc thực thi script/lệnh từ chương trình gọi. Tuy nhiên, **PowerShell không dùng biến `$-` của Bash** và không áp dụng bảng tệp `~/.bashrc`/`~/.bash_profile`.

Ví dụ trong PowerShell:

```powershell
# Lệnh gõ tại prompt PowerShell
Get-Location

# Chạy một tệp script PowerShell
./build.ps1

# Từ PowerShell, gọi một tiến trình PowerShell mới chạy lệnh rồi kết thúc
pwsh -NoProfile -NonInteractive -Command 'Write-Output "build completed"'

# Chạy script trong một PowerShell mới với tham số rõ ràng
pwsh -NoProfile -NonInteractive -File ./build.ps1
```

Lệnh `pwsh` là chương trình PowerShell 7 trở lên nếu đã cài và có trong `PATH`. Trên hệ thống chỉ có **Windows PowerShell 5.1**, chương trình tương ứng là `powershell.exe`; không nên giả định mọi máy Windows đều có `pwsh`.

Các tham số thường dùng khi tự động hóa PowerShell:

| Tham số | Ý nghĩa thực tế |
| --- | --- |
| `-File` | Chạy tệp script được chỉ định (và nhận đối số script theo quy tắc của trình thực thi) |
| `-Command` | Thực thi lệnh được truyền vào |
| `-NoProfile` | Không nạp các tệp profile PowerShell cho phiên mới |
| `-NonInteractive` | Vận hành phiên dưới giả định không có người trả lời prompt; các thao tác yêu cầu nhập tương tác có thể thất bại |

PowerShell có tệp **profile** riêng, với vị trí có thể xem qua `$PROFILE`. Nội dung profile phụ thuộc người dùng, host PowerShell và cách khởi chạy. Khi muốn script tái lập được trong CI hoặc scheduler, `-NoProfile` làm giảm phụ thuộc vào cấu hình người dùng; đó là quyết định về **cấu hình**, độc lập với việc shell có vòng lặp prompt hay không.

Không có một phép kiểm tra phổ quát đơn giản trong PowerShell tương đương ký tự `i` của `$-` ở Bash. Các tín hiệu như `[Console]::IsInputRedirected`, `$Host.Name` hay `[Environment]::UserInteractive` có thể mô tả điều kiện I/O hoặc môi trường host, **không bảo đảm xác định chính xác trạng thái tương tác của mọi phiên PowerShell**. Với script tự động hóa, nên kiểm soát hành vi bằng tham số rõ ràng như `-NonInteractive`, `-NoProfile` và tùy chọn của chính script.

## 9. Tác động lên stdin, stdout, stderr và mã thoát

Một script không tương tác vẫn sử dụng các luồng chuẩn:

```text
        Đầu vào đã chuẩn bị
      tham số / tệp / stdin
               │
               ▼
      Shell + chương trình con
          │          │
       stdout      stderr
          │          │
          ▼          ▼
      Kết quả    Log lỗi / chẩn đoán
          │          │
          └────┬─────┘
               ▼
    CI runner / scheduler / caller
    kiểm tra mã thoát của tiến trình
```

- **`stdin`**: nguồn dữ liệu hoặc lệnh nếu chương trình được thiết kế để nhận; có thể không có dữ liệu và không có người trả lời.
- **`stdout`**: nơi gửi kết quả thường; có thể được chương trình gọi lưu lại để phân tích hoặc nối sang pipeline.
- **`stderr`**: nơi gửi thông báo lỗi/chẩn đoán; tách ra giúp máy nhận biết kết quả ngay cả khi log có nhiều thông tin.
- **Mã thoát (exit code)**: tín hiệu quan trọng cho tiến trình cha biết công việc thành công hay thất bại. Theo quy ước phổ biến trên Unix, `0` là thành công và giá trị khác `0` là thất bại; không nên giả định mọi chương trình có cùng ý nghĩa cho từng mã khác `0`.

Đây là một script Bash đơn giản cho tự động hóa:

```bash
#!/usr/bin/env bash

if [[ $# -ne 1 ]]; then
  printf 'Usage: %s <project-dir>\n' "$0" >&2
  exit 2
fi

project_dir=$1
if [[ ! -d $project_dir ]]; then
  printf 'ERROR: directory does not exist: %s\n' "$project_dir" >&2
  exit 3
fi

printf 'Project directory: %s\n' "$project_dir"
exit 0
```

Chạy từ terminal tương tác:

```bash
bash ./check-project.sh .
printf 'Exit code: %s\n' "$?"
```

Nếu thiếu tham số hoặc thư mục không tồn tại, script báo lỗi ở `stderr` và trả mã thoát khác `0`, giúp CI dễ đánh dấu bước thất bại. Nếu thư mục hợp lệ, script trả `0`. Ở đây `$?` là **mã thoát của lệnh ngay trước đó** trong Bash, nên cần đọc ngay trước khi chạy một lệnh khác làm thay đổi giá trị này.

Trong PowerShell, có thể báo lỗi dừng và đặt mã thoát rõ ràng cho phiên script:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $ProjectDir
)

if (-not (Test-Path -LiteralPath $ProjectDir -PathType Container)) {
    [Console]::Error.WriteLine("ERROR: directory does not exist: $ProjectDir")
    exit 3
}

Write-Output "Project directory: $ProjectDir"
exit 0
```

Lưu ví dụ này thành `check-project.ps1` và gọi:

```powershell
pwsh -NoProfile -NonInteractive -File ./check-project.ps1 -ProjectDir .
$LASTEXITCODE
```

Trong PowerShell, `$LASTEXITCODE` nhận mã thoát của chương trình native hoặc script PowerShell được khởi chạy theo các trường hợp phù hợp; không dùng nó thay thế mọi cơ chế báo lỗi của cmdlet. `$?` trong PowerShell là trạng thái thành công dạng Boolean của lệnh vừa chạy, **khác** `$?` dạng mã thoát số nguyên trong Bash. Với tự động hóa, cần xác định rõ chương trình gọi sẽ dựa vào **mã thoát của tiến trình** hay lỗi do cmdlet PowerShell phát sinh.

## 10. Vì sao lệnh hỏi người dùng dễ làm tự động hóa thất bại?

Trong phiên tương tác, các lệnh `read` (Bash) hoặc `Read-Host` (PowerShell) có thể hợp lý vì người dùng trực tiếp cung cấp thông tin. Trong CI, cron, service và tác vụ không có terminal, chương trình có thể chờ đầu vào mãi, đọc hết stdin hoặc lỗi ngay khi được yêu cầu nhập dữ liệu.

Ví dụ Bash **có tương tác**:

```bash
read -r -p 'Nhap ten du an: ' project
printf 'Project: %s\n' "$project"
```

Nếu script tương tự được gọi không tương tác mà `stdin` đóng hoặc đã hết dữ liệu, `read` có thể trả thất bại. Cách làm ổn định hơn là **nhận dữ liệu từ đối số**, đồng thời kiểm tra có đủ hay không:

```bash
#!/usr/bin/env bash

if [[ $# -ne 1 || -z $1 ]]; then
  printf 'Usage: %s <project-name>\n' "$0" >&2
  exit 2
fi

project=$1
printf 'Project: %s\n' "$project"
```

Trong PowerShell, `Read-Host` cũng không phù hợp với tác vụ chạy bằng `-NonInteractive`, vì những yêu cầu nhập tương tác sẽ không có người trả lời. Thay bằng `param(...)` và dữ liệu do công cụ gọi cung cấp. Cần lưu ý một tham số `Mandatory` có thể khiến PowerShell cố hỏi giá trị nếu thiếu; khi cần hành vi hoàn toàn không tương tác, script nên tự kiểm tra tình huống thiếu đầu vào hoặc để tiến trình thất bại rõ ràng theo chính sách gọi.

Đối với bí mật như mật khẩu/token, không ghi vào log, không đưa trực tiếp trong lệnh hiển thị trong lịch sử shell nếu có giải pháp bảo mật phù hợp. CI thường cung cấp kho bí mật và cơ chế tiêm biến môi trường hoặc tệp quyền hạn hạn chế; script nên nhận qua những kênh đã được thiết lập thay vì dừng để hỏi mật khẩu.

## 11. Ba tình huống vận hành thường gặp

### 11.1. Chạy tay được nhưng cron/CI báo `command not found`

**Triệu chứng:** gõ `mytool --version` trên terminal thành công; script chạy trong cron, CI hoặc dịch vụ lại không tìm thấy `mytool`.

**Khả năng thường gặp:** phiên tương tác đã thiết lập `PATH` qua profile hoặc một công cụ quản lý phiên bản; tác vụ tự động không kế thừa cùng môi trường. Những khác biệt khác gồm người dùng thực thi, thư mục làm việc và quyền truy cập.

**Cách kiểm tra:** từ chính môi trường chạy tác vụ, ghi lại đường dẫn làm việc, tập giá trị `PATH` cần thiết (tránh ghi bí mật) và kết quả `command -v mytool` trong Bash, hoặc `Get-Command mytool` trong PowerShell. Sau đó cấu hình môi trường của tác vụ rõ ràng và dùng đường dẫn đáng tin cậy khi cần.

### 11.2. Script dừng ở bước xác nhận

**Triệu chứng:** chạy tay có câu hỏi `Continue? [y/N]`; chạy CI không tiến triển hoặc thất bại.

**Nguyên nhân:** chương trình hoặc lệnh bên trong vẫn yêu cầu nhập tương tác. Không thể coi việc chạy trong terminal lần đầu là bằng chứng script sẽ tự động hóa thành công.

**Cách xử lý:** tìm tùy chọn không tương tác do công cụ hỗ trợ, ví dụ `--yes` hoặc `--non-interactive` **nếu công cụ thực sự có**, và xác định chính sách áp dụng trước khi dùng; hoặc đưa quyết định vào tham số cấu hình được kiểm soát. Không tùy tiện gửi `yes` cho mọi câu hỏi của một lệnh có thể thay đổi dữ liệu quan trọng.

### 11.3. SSH có terminal nhưng lệnh từ xa lại khác kỳ vọng

**Ví dụ:**

```bash
# Đăng nhập để làm việc trực tiếp với shell ở máy xa
ssh server.example

# Chạy một lệnh cụ thể trên máy xa rồi kết thúc
ssh server.example 'pwd'
```

Lệnh đầu thường mở phiên từ xa dành cho người dùng nhập lệnh; tùy cấu hình SSH, phiên có thể được cấp PTY. Lệnh thứ hai thường thực thi lệnh ở máy xa theo cách không tương tác, mặc định thường không cấp PTY. Việc shell nào được sử dụng, có nạp cấu hình nào và thư mục làm việc ra sao phụ thuộc vào máy xa và cấu hình tài khoản.

**Bài học:** terminal cục bộ, PTY từ xa, interactive shell, login shell và môi trường trên máy xa là những vấn đề cần được xác định độc lập. Một lệnh chạy từ SSH không mặc nhiên nhận cùng alias, `PATH` và biến môi trường như khi đăng nhập rồi gõ trực tiếp.

## 12. Quy tắc thiết kế script hoạt động ổn định ở cả hai chế độ

Một script có thể được người dùng chạy tay để kiểm tra và cũng được CI gọi tự động. Để đạt điều đó:

1. **Công khai đầu vào:** dùng tham số, file cấu hình và biến môi trường có tài liệu rõ; xác thực giá trị bắt buộc ngay khi bắt đầu.
2. **Kiểm soát thư mục làm việc:** không giả định lệnh luôn được gọi từ thư mục chứa script; xác định đường dẫn từ tham số hoặc thư mục của script khi cần.
3. **Dùng quoting đúng shell:** Bash ưu tiên `"$variable"` khi xử lý đường dẫn chứa khoảng trắng; PowerShell dùng cú pháp biến và biểu thức riêng.
4. **Kiểm soát phụ thuộc môi trường:** xác nhận các chương trình cần thiết có thể được tìm thấy, xác định phiên bản/đường dẫn khi quan trọng và khai báo `PATH` trong môi trường chạy.
5. **Tránh prompt trong nhánh tự động:** ưu tiên tham số rõ ràng; nếu thiếu dữ liệu thì dừng bằng thông báo và mã thoát phù hợp.
6. **Phân biệt đầu ra và lỗi:** đưa kết quả máy có thể đọc vào luồng thích hợp; log chẩn đoán nên có ngữ cảnh nhưng tránh tiết lộ dữ liệu nhạy cảm.
7. **Báo mã thoát có ý nghĩa:** đừng che lỗi của lệnh quan trọng; khi dùng pipeline cần hiểu shell trả mã thoát nào và quy tắc xử lý lỗi.
8. **Kiểm thử đúng môi trường đích:** ngoài chạy tay trong terminal, thử trong shell mới với profile bị tắt (nếu phù hợp), đầu vào chuyển hướng và điều kiện gần với CI/scheduler.

### Mẫu xử lý hai chế độ trong Bash

Một script có thể cho phép hỏi khi người dùng chạy tay, nhưng yêu cầu tham số khi chạy tự động. Ví dụ:

```bash
#!/usr/bin/env bash

project=${1:-}

if [[ -z $project ]]; then
  # Chỉ hỏi khi có kênh nhập/xuất terminal rõ ràng
  if [[ -t 0 && -t 1 ]]; then
    if ! read -r -p 'Nhap ten du an: ' project; then
      printf 'ERROR: cannot read project name\n' >&2
      exit 2
    fi
  else
    printf 'ERROR: provide a project name as argument\n' >&2
    exit 2
  fi
fi

if [[ -z $project ]]; then
  printf 'ERROR: project name cannot be empty\n' >&2
  exit 2
fi

printf 'Using project: %s\n' "$project"
```

Ở đây điều kiện `-t 0 && -t 1` chỉ xác nhận các luồng phù hợp để **hỏi trên terminal**; nó **không thay thế việc kiểm tra Bash interactive bằng `$-`**. Cách thiết kế này cố ý dựa vào **khả năng nhập liệu thực tế**, vì kể cả khi chạy từ một shell cha tương tác, `bash script.sh` vẫn là một Bash con không tương tác có thể kế thừa terminal. Đối với tác vụ luôn chạy tự động, thiết kế đơn giản hơn là yêu cầu tham số và không có nhánh hỏi.

## 13. Thực hành kiểm chứng

### Bài tập A — Chế độ shell và trạng thái stdin

Mở Bash trong terminal rồi chạy:

```bash
printf 'Parent options: %s\n' "$-"
bash -c 'printf "Child options: %s\n" "$-"; if [[ -t 0 ]]; then echo stdin-is-tty; else echo no-tty; fi'
```

**Dự kiến:** ở phiên Bash tương tác, `$-` thường có `i`. Shell con `bash -c` không có `i`, nhưng `stdin-is-tty` vẫn có thể xuất hiện nếu chạy từ terminal. Điều này xác nhận **trạng thái tương tác** và **trạng thái TTY** là hai điều kiện khác nhau.

### Bài tập B — Chuyển hướng stdin không tạo phiên tương tác

Trong Bash:

```bash
printf '%s\n' 'printf "Hello from piped script\n"' | bash
```

**Dự kiến:** Bash đọc và thực thi lệnh từ pipe, sau đó kết thúc; không hiện prompt để nhận thêm lệnh của người dùng. Kết quả được in ra stdout theo lệnh `printf` ở bên trong.

### Bài tập C — Tách kết quả và lỗi

Giả sử bạn lưu script `check-project.sh` ở phần 9, có thể chạy:

```bash
bash ./check-project.sh ./not-existing-directory > out.txt 2> err.txt
result=$?
printf 'Exit code: %s\n' "$result"
```

**Dự kiến:** `out.txt` rỗng; `err.txt` chứa thông báo lỗi về thư mục không tồn tại; mã thoát là `3`. Nếu đường dẫn đó tình cờ đã tồn tại, hãy dùng một tên thư mục chắc chắn chưa được tạo cho lần thử. Đọc `result` ngay sau lệnh chạy giúp giữ đúng mã thoát của script.

### Bài tập D — So sánh phiên PowerShell

Trong cửa sổ PowerShell có cài `pwsh`, chạy:

```powershell
Write-Output "Current session: $PID"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child session: $PID"'
```

**Dự kiến:** lệnh con tạo tiến trình PowerShell riêng, chạy xong rồi kết thúc. Số PID thường khác phiên cha. Không có lý do để tiến trình con hỏi người dùng nhập lệnh tại prompt.

## 14. Tự kiểm tra

1. **Chạy `bash -c 'echo hello'` từ terminal có làm Bash con tương tác không?** Không; `bash -c` mặc định chạy Bash con không tương tác dù có thể kế thừa TTY.
2. **`[[ -t 0 ]]` và ký tự `i` trong `$-` có kiểm tra cùng một điều không?** Không; một bên kiểm tra stdin gắn với terminal, bên kia là chế độ interactive của Bash.
3. **Interactive shell có bắt buộc là login shell không?** Không; đây là hai trục phân loại độc lập.
4. **Tại sao `~/.bashrc` có alias mà script CI vẫn không gọi được?** Vì Bash không tương tác thông thường không tự đọc `~/.bashrc`; alias còn có các quy tắc sử dụng riêng trong Bash.
5. **PowerShell có thể chạy script mới mà không nạp profile và không chờ prompt không?** Có thể dùng `pwsh -NoProfile -NonInteractive -File ./script.ps1`, với điều kiện PowerShell 7 đã được cài và script phù hợp chế độ tự động.
6. **Thông tin nào nên dùng để hệ thống CI quyết định bước thành công?** Mã thoát của tiến trình, kết hợp log/đầu ra có cấu trúc nếu cần; không dựa vào việc màn hình có hiển thị prompt hay không.

**Điểm cốt lõi:** *interactive/non-interactive* mô tả **cách shell vận hành**; *login/non-login* mô tả **kiểu khởi tạo phiên**; *TTY/non-TTY* mô tả **cách nối các luồng I/O**. Một script đáng tin cậy phải xử lý riêng ba khác biệt đó, nhận dữ liệu rõ ràng, không đòi người ngồi trước terminal và trả lỗi bằng tín hiệu mà chương trình gọi có thể kiểm tra.
