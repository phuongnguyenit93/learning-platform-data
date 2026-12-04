# Gán môi trường riêng cho một lần chạy lệnh

Trong terminal, ta có thể cần chạy một ứng dụng với `APP_MODE=test`, một bộ cấu hình kết nối khác hoặc một `PATH` tạm thời mà **không thay đổi môi trường cho các lệnh tiếp theo**. Đây là bài toán **gán môi trường riêng cho một lần chạy lệnh** (*per-command environment*): chương trình nhận các giá trị được chỉ định, còn shell cha giữ cấu hình ban đầu.

Bài thuộc chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Các phần dưới đây kết nối kiến thức shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, kiểm soát tiến trình và viết script; trọng tâm là cú pháp Bash/POSIX sh, PowerShell và Windows `cmd.exe` để tự động hóa an toàn, dễ kiểm tra.

## 1. Chính xác “một lần chạy” nghĩa là gì?

**Môi trường của tiến trình** thường là tập cặp tên–giá trị dạng chuỗi mà tiến trình nhận lúc được tạo. Shell có thể cung cấp thêm hoặc ghi đè một số biến khi khởi chạy chương trình ngoài. Chương trình đó và các tiến trình con của nó có thể đọc những giá trị đã được cấp, nhưng thay đổi của chúng không tự cập nhật ngược vào shell cha.

Ví dụ, shell đang có `APP_MODE=development`. Khi chỉ một lần gọi chương trình `tool` cần chế độ `testing`, ta muốn kết quả:

```mermaid
flowchart TD
    A["Shell cha<br/>APP_MODE=development"] -->|"Tạo tiến trình với APP_MODE=testing"| B["Lệnh 1: tool<br/>APP_MODE=testing"]
    B --> C["Kết thúc, trả mã thoát"]
    C --> A
    A -->|"Tạo tiến trình bình thường"| D["Lệnh 2: tool<br/>APP_MODE=development"]
```

*Sơ đồ minh họa việc gọi chương trình bên ngoài. Với builtin, hàm và special builtin, quy tắc gán biến trong shell có thể khác.*

| Thao tác | Ý nghĩa | Thời gian tác động |
| --- | --- | --- |
| `APP_MODE=test` trong Bash | Gán biến của shell hiện tại. | Giữ cho đến khi thay đổi, hủy hoặc shell kết thúc. |
| `export APP_MODE=test` | Gán và đánh dấu biến để truyền cho tiến trình con. | Ảnh hưởng những lần khởi chạy con về sau từ shell đó. |
| `APP_MODE=test tool` | Cấp giá trị `test` cho lần gọi `tool`. | Chỉ lần gọi đó và các tiến trình nó khởi chạy có kế thừa môi trường. |
| `env APP_MODE=test tool` | Dùng chương trình `env` xây dựng môi trường cho `tool`. | Chỉ lần gọi `tool`. |

Hai ví dụ cuối là cú pháp Unix-like/Bash/POSIX; **PowerShell và cmd.exe có cách làm riêng**.

## 2. Bash/POSIX sh: `NAME=value command`

Trong Bash và nhiều shell tuân POSIX, viết một hay nhiều phép gán **ngay trước tên lệnh**:

```bash
LESSON_MODE=testing sh -c 'printf "Chương trình con nhận: %s\n" "$LESSON_MODE"'
```

Shell gọi nhận diện `LESSON_MODE=testing` là phép gán môi trường cho lời gọi `sh -c`. Shell con `sh` đọc biến và in `testing`. Cú pháp này không cần `export` ở shell cha.

Đặt nhiều biến cùng lúc:

```bash
LESSON_MODE=testing LESSON_REGION=local sh -c \
  'printf "Mode=%s; Region=%s\n" "$LESSON_MODE" "$LESSON_REGION"'
```

**Không chèn dấu cách quanh dấu `=`.** `LESSON_MODE = testing sh ...` là những từ tách biệt, nên không phải phép gán hợp lệ. Nếu giá trị có dấu cách, quote nó:

```bash
LESSON_NOTE='hello world' sh -c \
  'printf "NOTE=[%s]\n" "$LESSON_NOTE"'
```

Các ví dụ dùng `sh -c` để chứng minh môi trường được **chương trình con** nhận. Với executable khác như `git`, `python` hoặc công cụ build, cơ chế truyền môi trường có nguyên tắc tương tự.

### Shell cha có giữ nguyên biến không?

Đoạn sau đặt trong subshell `( ... )` để không làm thay đổi phiên hiện tại:

```bash
(
  export LESSON_MODE=normal

  LESSON_MODE=temporary sh -c \
    'printf "Trong con: %s\n" "$LESSON_MODE"'

  printf 'Sau lệnh, cha vẫn là: %s\n' "$LESSON_MODE"
)
```

Kết quả dự kiến:

```text
Trong con: temporary
Sau lệnh, cha vẫn là: normal
```

Vì `LESSON_MODE=temporary` chỉ thuộc môi trường lần gọi `sh`, lệnh tiếp theo vẫn nhận `normal` nếu không có phép gán mới.

Cũng có thể kiểm tra với một biến trước đó không tồn tại:

```bash
(
  unset LESSON_ONCE

  LESSON_ONCE=enabled sh -c \
    'printf "Con: [%s]\n" "$LESSON_ONCE"'

  printf 'Cha: [%s]\n' "$LESSON_ONCE"
)
```

Con in `enabled`, cha thường in cặp ngoặc vuông rỗng. `unset` trong subshell chỉ nhằm bảo đảm tên thử nghiệm bắt đầu ở trạng thái chưa được gán.

### Khi nào dùng `export`, khi nào dùng gán tạm?

- `export NAME=value` phù hợp nếu **nhiều lệnh tiếp theo** trong cùng phiên cần dùng một cấu hình.
- `NAME=value command` phù hợp khi **một chương trình** cần một giá trị riêng.
- `( export NAME=value; command1; command2 )` phù hợp khi **một nhóm lệnh** dùng môi trường riêng, còn shell cha vẫn giữ trạng thái.
- `env NAME=value command` giúp diễn đạt việc tạo môi trường cho một chương trình ngoài bằng một công cụ chuyên dụng.

Ví dụ nhóm lệnh:

```bash
(
  export LESSON_MODE=temporary
  sh -c 'printf "Con A: %s\n" "$LESSON_MODE"'
  sh -c 'printf "Con B: %s\n" "$LESSON_MODE"'
)
```

Cả hai con nhận `temporary`. Khi subshell kết thúc, biến đã export trong nó không tự thay đổi shell cha.

> **Ngoại lệ về ngữ nghĩa:** đối với shell function, builtin và POSIX *special builtin*, phép gán trước lệnh có thể tuân quy tắc phạm vi khác với chương trình ngoài. Trong POSIX `sh`, biến gán trước một special builtin có thể còn tồn tại sau lời gọi. Khi cần chứng minh hành vi “một chương trình con nhận môi trường riêng”, hãy thử với chương trình ngoài như `sh -c` hoặc `env`.

## 3. `env`: chỉ định, xóa hoặc làm sạch môi trường của lệnh

Trên Unix-like, `env` là tiện ích chuyên chạy chương trình với bộ biến môi trường được chỉ định:

```bash
env LESSON_MODE=demo LESSON_REGION=test sh -c \
  'printf "Mode=%s, Region=%s\n" "$LESSON_MODE" "$LESSON_REGION"'
```

Không cần `export LESSON_MODE` ở shell cha. Các cặp `NAME=value` ở đây là **đối số dành cho `env`**; `env` tạo môi trường cho chương trình tiếp theo.

| Cách gọi | Ý nghĩa |
| --- | --- |
| `env NAME=value tool` | Thêm/ghi đè tên trong môi trường của `tool`. |
| `env -i NAME=value tool` | Bắt đầu từ môi trường trống rồi thêm các biến chỉ định. |
| `env -u NAME tool` | Loại bỏ tên trong môi trường nếu bản `env` hỗ trợ tùy chọn `-u`. |
| `env tool` | Chạy `tool` với môi trường `env` đang nhận (nếu không có sửa đổi). |

Lưu ý `-u` không có mặt ở mọi triển khai `env`; nó phổ biến trên GNU/BSD nhưng cần kiểm tra hệ thống đích, đặc biệt trong image container tối giản.

### Loại bỏ một biến cho một lệnh

Ví dụ sau chỉ áp dụng nếu `env -u` được hỗ trợ:

```bash
(
  export LESSON_FLAG=enabled

  env -u LESSON_FLAG sh -c \
    'printf "Con nhận: [%s]\n" "$LESSON_FLAG"'

  printf 'Cha vẫn giữ: %s\n' "$LESSON_FLAG"
)
```

Shell con không nhận `LESSON_FLAG`; shell cha vẫn có `enabled`. Ta không cần `unset` trực tiếp rồi khôi phục giá trị cũ.

### Môi trường tối thiểu với `env -i`

```bash
env -i PATH="$PATH" HOME="$HOME" LESSON_MODE=isolated \
  sh -c 'printf "MODE=%s HOME=%s\n" "$LESSON_MODE" "$HOME"'
```

Tham số `-i` bắt đầu từ môi trường trống. Các giá trị `PATH`, `HOME` và `LESSON_MODE` được cung cấp rõ ràng. `"$PATH"` và `"$HOME"` được **shell cha mở rộng trước khi `env` chạy**, nên chương trình con nhận giá trị cụ thể từ cha tại thời điểm gọi.

Một ứng dụng có thể còn cần `LANG`, `TMPDIR`, biến proxy hoặc cấu hình khác. `env -i` **không phải sandbox bảo mật**: nó không giới hạn quyền đọc tệp, kết nối mạng hay thực thi chương trình của tiến trình. Chỉ sử dụng sau khi hiểu những biến mà ứng dụng cần.

## 4. Bẫy mở rộng biến ở shell cha

Biến trong đối số được shell gọi mở rộng trước khi chương trình bắt đầu. Vì vậy, hai biểu thức sau có thể cho kết quả khác nhau:

```bash
(
  export LESSON_MODE=old

  LESSON_MODE=new sh -c \
    'printf "Con tự đọc: %s\n" "$LESSON_MODE"'

  LESSON_MODE=new printf 'Cha mở rộng đối số: %s\n' "$LESSON_MODE"
)
```

Kết quả thông thường:

```text
Con tự đọc: new
Cha mở rộng đối số: old
```

Ở dòng thứ nhất, nháy đơn bảo vệ `$LESSON_MODE` khỏi mở rộng sớm; `sh` con mở rộng nó sau khi đã nhận môi trường `new`. Ở dòng thứ hai, `"$LESSON_MODE"` thuộc đối số của builtin `printf`, được **shell cha** mở rộng thành `old` trước lúc builtin chạy.

Quy tắc này quan trọng khi dùng `sh -c`, task runner, SSH hoặc script lồng nhau: cần biết **shell nào** sẽ thực hiện phép mở rộng. Nếu thay nháy đơn bằng nháy kép quanh toàn bộ đoạn lệnh của `sh -c`, shell cha có thể thay giá trị quá sớm.

### Quoting đường dẫn và giá trị chứa dấu cách

```bash
config_dir="$HOME/My Projects"
LESSON_CONFIG="$config_dir/settings.json" sh -c \
  'printf "Path=[%s]\n" "$LESSON_CONFIG"'
```

`"$config_dir/settings.json"` là **một giá trị** dù có khoảng trắng. Dùng nháy kép khi mở rộng biến trong đối số để tránh *word splitting* và globbing ngoài dự tính. Với giá trị nhận từ người dùng, không dùng `eval` để biến chuỗi thành lệnh shell.

## 5. Pipeline và mã thoát khi dùng môi trường tạm

Trong Bash, phép gán chỉ gắn với lệnh mà nó đứng trước:

```bash
LESSON_SIDE=left sh -c 'printf "alpha\nbeta\n"' | grep beta
```

Biến `LESSON_SIDE` được cấp cho tiến trình `sh` bên trái; không tự có nghĩa `grep` ở bên phải cũng nhận biến mới. Nếu muốn **cả pipeline** được chạy từ một môi trường riêng, bọc pipeline vào một shell con:

```bash
LESSON_MODE=shared sh -c \
  'printf "MODE=%s\n" "$LESSON_MODE" | grep MODE'
```

Chương trình `sh` con nhận `LESSON_MODE=shared` và các lệnh do nó khởi chạy kế thừa môi trường tương ứng.

Khi chạy một lệnh ngoài với biến tạm, mã thoát vẫn phản ánh kết quả chương trình:

```bash
LESSON_MODE=trial sh -c 'exit 7'
result=$?
printf 'Mã thoát: %s\n' "$result"
```

Giá trị `7` được lưu **ngay sau** lệnh cần kiểm tra. Lệnh tiếp theo sẽ thay đổi `$?`; khi dùng pipeline, mã thoát mặc định là mã của lệnh cuối trong Bash, có thể đổi quy tắc bằng `set -o pipefail`. Không giả định việc thêm `env` hoặc phép gán làm lỗi của chương trình tự biến mất.

## 6. PowerShell: môi trường riêng cho một tiến trình

PowerShell có hai loại tên biến cần phân biệt:

- `$name`: biến PowerShell, có thể mang đối tượng .NET và không tự trở thành biến môi trường.
- `$env:NAME`: biến môi trường của **tiến trình PowerShell hiện tại**.

Cú pháp `NAME=value command` của Bash **không hợp lệ như phép gán môi trường một lần trong PowerShell**. Nếu gõ `$env:LESSON_MODE = 'temporary'`, môi trường của chính PowerShell bị thay đổi; những chương trình ngoài gọi sau đó cũng có thể nhận giá trị này.

Có hai hướng triển khai: khởi chạy một tiến trình với bộ môi trường riêng, hoặc tạm sửa môi trường PowerShell rồi khôi phục. Ưu tiên phương pháp đầu khi cần ranh giới rõ.

### PowerShell 7.4+: `Start-Process -Environment`

Trong **PowerShell 7.4 trở lên trên Windows**, có thể sử dụng tham số `-Environment` của `Start-Process`:

```powershell
Start-Process -FilePath 'cmd.exe' -ArgumentList '/d /c set LESSON_MODE' -Environment @{ LESSON_MODE = 'child-only' } -NoNewWindow -Wait
```

Lệnh `cmd.exe` con in `LESSON_MODE=child-only`. Môi trường PowerShell cha không bị thay đổi bởi giá trị cung cấp qua tham số `-Environment`.

Kiểm tra giá trị ở cha:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')
```

Nếu biến chưa từng được đặt ở cha, kết quả tiếp tục là `null`; nếu cha có giá trị khác, giá trị đó không bị đổi. `-Wait` chờ tiến trình hoàn tất, còn `-NoNewWindow` dùng cửa sổ console hiện tại khi nền tảng hỗ trợ.

**Giới hạn phiên bản:** `-Environment` không có trong Windows PowerShell 5.1 và các bản PowerShell cũ hơn thời điểm tham số được bổ sung. Trên Windows, khi truyền `PATH` qua `-Environment`, PowerShell còn có cách xử lý đặc biệt với PATH của hệ thống/người dùng; phải kiểm tra `PATH` thực tế của tiến trình con khi cần kiểm soát vị trí chương trình.

### Tương thích Windows PowerShell 5.1: lưu, đặt tạm, khôi phục

Ví dụ **trên Windows**, dùng `try/finally`:

```powershell
$previous = [Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')

try {
    $env:LESSON_MODE = 'temporary'
    & cmd.exe /d /c 'set LESSON_MODE'
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_MODE', $previous, 'Process')
}
```

Phương thức `GetEnvironmentVariable(..., 'Process')` lấy giá trị cũ hoặc `null` nếu tên không tồn tại. Trong `finally`, `SetEnvironmentVariable` trả lại giá trị cũ (hoặc xóa tên nếu trước đó không tồn tại). Cách này chạy được với Windows PowerShell 5.1 và PowerShell mới hơn.

**Giới hạn quan trọng:** trong lúc lệnh con đang chạy, môi trường của **chính PowerShell cha** tạm mang giá trị mới. Nếu các runspace/đoạn mã khác trong cùng tiến trình khởi chạy chương trình đồng thời, chúng cũng có thể thấy giá trị tạm. `try/finally` giúp khôi phục khi khối kết thúc nhưng không biến môi trường thành vùng riêng cho từng luồng.

Trên PowerShell Linux/macOS có thể áp dụng ý tưởng tương tự, thay `cmd.exe` bằng chương trình native thích hợp như `printenv LESSON_MODE` nếu có cài.

### Tạo tiến trình với môi trường riêng bằng .NET

Nếu không có `Start-Process -Environment` nhưng vẫn muốn tránh tạm sửa môi trường PowerShell, có thể dùng `System.Diagnostics.ProcessStartInfo`. Ví dụ **Windows PowerShell 5.1 trên Windows**:

```powershell
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = 'cmd.exe'
$start.Arguments = '/d /c set LESSON_MODE'
$start.UseShellExecute = $false
$start.RedirectStandardOutput = $true
$start.EnvironmentVariables['LESSON_MODE'] = 'isolated-child'

$process = [System.Diagnostics.Process]::Start($start)
try {
    $output = $process.StandardOutput.ReadToEnd()
    $process.WaitForExit()
    Write-Output $output.TrimEnd()
    "Mã thoát: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
```

`ProcessStartInfo` tạo một tiến trình riêng có biến môi trường `LESSON_MODE` chỉ định mà không sửa môi trường của PowerShell cha. Ví dụ đọc một dòng stdout nên đơn giản; với ứng dụng in nhiều dữ liệu lên cả stdout và stderr, cần đọc các luồng hợp lý để tránh nghẽn pipe. `UseShellExecute=$false` là điều kiện cần cho cách thiết lập môi trường này.

### Script PowerShell và ranh giới tiến trình

Chạy `./script.ps1` thông thường vẫn ở trong **tiến trình PowerShell hiện tại**, dù script có *scope* biến riêng. Gán `$env:NAME` bên trong script có thể thay đổi môi trường của tiến trình cho các lệnh sau khi script kết thúc.

Để có một tiến trình PowerShell mới, phải chủ động gọi `pwsh -File script.ps1` hoặc `powershell.exe -File script.ps1` khi chương trình đó tồn tại. **Script scope không đồng nghĩa với một môi trường tiến trình độc lập.**

## 7. Windows cmd.exe: dùng tiến trình con hoặc batch

Trong `cmd.exe`, lệnh `set "NAME=value"` đặt biến vào môi trường của **phiên cmd hiện tại**. Nếu gõ:

```bat
set "LESSON_MODE=testing"
mytool.exe
```

thì `LESSON_MODE` tiếp tục có hiệu lực trong phiên sau lời gọi `mytool.exe`. Để chỉ một lần thực thi thấy biến mới, hãy đặt lệnh vào **một cmd con**.

Ví dụ chạy trong Command Prompt Windows:

```bat
cmd /d /c "set LESSON_MODE=once&set LESSON_MODE"
```

`cmd /c` tạo tiến trình cmd mới, chạy hai lệnh rồi kết thúc. Lệnh `set` thứ nhất đặt `LESSON_MODE`, lệnh `set` thứ hai in giá trị trong **cmd con**. Shell cha không bị đổi. `/d` ngăn thực hiện các lệnh AutoRun của cmd, giúp môi trường thực hành dễ đoán hơn.

Lưu ý: nếu tự tạo ví dụ `echo %LESSON_MODE%` trực tiếp trong chuỗi `cmd /c`, biến `%LESSON_MODE%` có thể bị **cmd cha mở rộng sớm** khi nhập từ Command Prompt. Dùng lệnh `set LESSON_MODE` ở ví dụ giúp tránh nhầm lẫn đó.

### Khi cần nhiều bước: `setlocal` và `endlocal` trong batch

Lưu đoạn sau vào tệp `lesson-run.cmd`:

```bat
@echo off
setlocal
set "LESSON_MODE=temporary"

rem Chay mot chuong trinh ngoai trong moi truong tam thoi
cmd /d /c set LESSON_MODE
set "lesson_rc=%ERRORLEVEL%"

endlocal & exit /b %lesson_rc%
```

Trong file batch, `setlocal` tạo phạm vi môi trường có thể hoàn tác. `endlocal` khôi phục môi trường trước phạm vi; `exit /b` trả mã thoát của lệnh ngoài được lưu vào `lesson_rc`. Cú pháp `endlocal & exit /b %lesson_rc%` tận dụng việc mở rộng biến trong dòng trước khi `endlocal` khôi phục môi trường.

**`setlocal` và `endlocal` dành cho tệp batch**, không phải để mô phỏng scope trực tiếp tại dấu nhắc cmd tương tác. Khi áp dụng cho chương trình thực, thay lệnh `cmd /d /c set LESSON_MODE` bằng lệnh chương trình mong muốn.

Không dùng `setx` cho tác vụ này. `setx` ghi cấu hình biến môi trường cấp người dùng/hệ thống cho các tiến trình trong tương lai, không phải biến tạm cho một lệnh; sử dụng tùy tiện với `PATH` có thể gây thay đổi ngoài ý muốn.

## 8. Bảng đối chiếu theo shell

| Nhu cầu | Bash / POSIX sh | PowerShell | cmd.exe |
| --- | --- | --- | --- |
| Gán môi trường cho một lệnh ngoài | `MODE=trial tool` hoặc `env MODE=trial tool` | PowerShell 7.4+: `Start-Process -Environment @{MODE='trial'}` | Tạo cmd con, `set` giá trị trong con trước khi chạy lệnh |
| Nhiều biến cho một lệnh | `A=1 B=2 tool` | Hashtable `-Environment @{A='1'; B='2'}` ở phiên bản hỗ trợ | Batch `setlocal`, nhiều lệnh `set` |
| Một nhóm lệnh trong môi trường riêng | `( export MODE=trial; cmd1; cmd2 )` | Tiến trình PowerShell mới, hoặc đặt tạm rồi khôi phục có kiểm soát | `setlocal`/`endlocal` trong batch |
| Bỏ một biến khỏi con | `env -u NAME tool` khi được hỗ trợ | Tạo môi trường con không có tên đó, hoặc tạm xóa và khôi phục | Xóa tên trong cmd con bằng `set "NAME="` |
| Bắt đầu từ môi trường trống | `env -i ... tool` | Dùng API tạo tiến trình và quản lý bộ biến | Cần công cụ/API xây dựng môi trường; `setlocal` không tự loại toàn bộ biến kế thừa |
| Đọc mã thoát | Lưu `$?` ngay sau lệnh | `$LASTEXITCODE` khi gọi native trực tiếp, hoặc `.ExitCode` của process | `%ERRORLEVEL%` |
| Sửa môi trường của cha? | Không với chương trình ngoài gọi bằng phép gán tạm/`env` | Không nếu tạo môi trường con; có tạm thay đổi khi sửa `$env:` rồi khôi phục | Không nếu mọi phép gán nằm trong cmd con hoặc được cô lập bằng batch |

Những ví dụ liên quan đến PowerShell và cmd.exe được ghi rõ phiên bản/nền tảng để tránh áp dụng nhầm. Không sao chép cú pháp `$env:NAME` của PowerShell sang Bash hoặc `NAME=value command` sang Windows cmd.exe.

## 9. Thay `PATH` cho một lệnh và ảnh hưởng đến phân giải chương trình

`PATH` là biến môi trường đặc biệt vì shell dùng nó để tìm executable khi người dùng chỉ nhập tên. Khi đổi `PATH` cho một lệnh, ta không chỉ truyền cấu hình đến ứng dụng mà còn có thể thay **chương trình nào được chọn** trong môi trường con.

Ví dụ Bash (không chạy `git`, chỉ kiểm tra đường dẫn sẽ được tìm):

```bash
tool_dir="$HOME/tools/bin"
PATH="$tool_dir:$PATH" sh -c 'command -v git'
```

`sh` con nhận `PATH` có thêm `tools/bin` ở đầu. `command -v git` kiểm tra lệnh `git` sẽ được giải quyết thế nào trong shell con. Nếu thư mục không tồn tại hoặc `git` không được tìm thấy, kết quả kiểm tra có thể rỗng và mã thoát không thành công.

Cú pháp tương đương bằng `env`:

```bash
env PATH="$HOME/tools/bin:$PATH" sh -c 'command -v git'
```

Cả hai cách không cập nhật `PATH` lâu dài của Bash cha. Đừng đặt thư mục do người khác ghi được hoặc thư mục làm việc không đáng tin cậy lên đầu `PATH`: một executable cùng tên có thể bị thay thế ngoài ý muốn.

Trên Unix-like, các thư mục `PATH` thường phân tách bằng dấu `:`; trên Windows là `;`. Với PowerShell, có thể lấy ký tự phân tách danh sách qua `[IO.Path]::PathSeparator`. Nếu dùng `Start-Process -Environment` để đặt `PATH` trên Windows, hãy kiểm tra `PATH` thực tế trong con vì tham số này có cách xử lý `PATH` riêng; khi cần kiểm soát chính xác, dùng API tạo tiến trình và xác minh kết quả trên hệ điều hành đích.

## 10. Lệnh trong Docker, SSH và CI có thể nhận biến ở tầng khác

### Docker: môi trường Docker CLI khác môi trường ứng dụng trong container

Hai biểu thức dưới đây khác nhau về nơi cấp biến:

```bash
APP_MODE=staging docker run --rm example-image:tag

docker run --rm --env APP_MODE=staging example-image:tag
```

Dòng thứ nhất chỉ cấp `APP_MODE` cho **tiến trình Docker CLI** tại máy đang gọi. Dòng thứ hai yêu cầu Docker cấp biến cho **tiến trình trong container**. `example-image:tag` chỉ là tên image minh họa, không cần thực sự có trên máy để hiểu cú pháp.

Việc Docker có chuyển một số cấu hình hay biến từ CLI sang container theo cách khác còn phụ thuộc tham số, image và runtime. Đừng giả định môi trường của client tự động bằng môi trường container.

### SSH: môi trường client không tự truyền đến server

```bash
LESSON_MODE=trial ssh server.example 'printf "%s\n" "$LESSON_MODE"'
```

Phép gán ở đầu dòng cấp `LESSON_MODE` cho **SSH client cục bộ**. Server SSH **không nhất thiết nhận biến đó**: chính sách truyền môi trường còn phụ thuộc cấu hình client và server. Hơn nữa, quoting quyết định biểu thức `$LESSON_MODE` được phân tích tại shell cục bộ hay shell từ xa.

Khi cần chỉ định cấu hình cho lệnh từ xa, sử dụng cơ chế môi trường mà hệ thống SSH/runner cho phép hoặc triển khai một lệnh từ xa được quote đúng. Tránh đưa dữ liệu không tin cậy vào chuỗi lệnh shell để ngăn lỗi quoting và chèn lệnh.

### CI: mỗi step có thể là tiến trình hoặc container mới

Một CI runner có thể tạo shell mới cho mỗi bước. `export` trong một bước không nhất thiết làm các bước khác thấy biến, vì chúng không cùng tiến trình hoặc môi trường. Nếu cần biến tồn tại cho toàn job, sử dụng cơ chế cấu hình môi trường chính thức của CI. Khi chỉ cần một lệnh nhận biến:

```bash
APP_MODE=test sh -c 'printf "MODE=%s\n" "$APP_MODE"'
```

Tác động của `APP_MODE=test` giới hạn trong lần gọi `sh` và những tiến trình do `sh` khởi chạy có kế thừa biến. Cách này tránh phụ thuộc cấu hình terminal cá nhân.

## 11. Giới hạn bảo mật và cách kiểm tra đáng tin cậy

Biến môi trường là một cơ chế cấu hình tiện lợi nhưng **không phải kho bí mật được bảo vệ tuyệt đối**. Chương trình con có thể đọc các giá trị được cấp; một số công cụ chẩn đoán hoặc cơ chế hiển thị tiến trình, tùy hệ điều hành và quyền, có thể làm lộ dữ liệu.

- Không viết secret thật dưới dạng `TOKEN=secret tool` hoặc `env TOKEN=secret tool` trong terminal chia sẻ: giá trị có thể xuất hiện trong lịch sử lệnh, đối số của `env` hoặc log thực thi.
- Tránh in toàn bộ `env` hoặc `Get-ChildItem Env:` vào log CI vì có thể chứa token, mật khẩu hoặc thông tin nhạy cảm. Chỉ in tên/giá trị thử nghiệm vô hại.
- `env -i` chỉ thay bộ biến môi trường, **không giới hạn quyền filesystem, network hoặc thực thi**. Muốn cô lập chương trình chưa tin cậy cần cơ chế bảo mật phù hợp khác.
- Biến như `PATH`, `HOME`, `LD_PRELOAD`, cấu hình proxy hoặc runtime có thể thay đổi đáng kể hành vi tiến trình. Chỉ truyền giá trị có nguồn tin cậy.
- Lệnh có thêm `sh -c`, `env`, `cmd /c` hoặc `Start-Process` phải kiểm tra **mã thoát của tầng thực thi phù hợp**; không kết luận thành công chỉ vì có stdout.
- Khi cần môi trường riêng cho chương trình trên PowerShell, ưu tiên cấp ngay trong thao tác tạo tiến trình để không có khoảng thời gian môi trường PowerShell cha bị đổi.

## 12. Quy trình chẩn đoán “đã đặt biến mà chương trình không nhận”

1. **Xác định đúng shell:** Bash/POSIX sh dùng `NAME=value command`, PowerShell có `$env:NAME` và cơ chế tạo tiến trình riêng, cmd.exe dùng `set`.
2. **Xác định tiến trình nhận biến:** lệnh nào đang được khởi chạy, có thêm shell con, Docker client, SSH client hoặc task runner hay không?
3. **Kiểm tra thời điểm mở rộng:** biến trong đối số được shell nào mở rộng? `sh -c` có được quote để con tự đọc biến không?
4. **Kiểm tra tên biến và định dạng:** sai hoa/thường trên Unix-like có thể tạo biến khác; dấu cách và quoting có thể khiến truyền sai giá trị.
5. **Kiểm tra cơ chế môi trường riêng:** `env -i` có loại bỏ biến hệ thống cần thiết không? `Start-Process -Environment` có được bản PowerShell hỗ trợ không?
6. **Kiểm tra chương trình được tìm qua PATH:** Bash dùng `type -a name`, PowerShell dùng `Get-Command name -All`. Một tên có thể trỏ sang chương trình khác.
7. **Đọc stderr và mã thoát:** việc truyền biến thành công không có nghĩa ứng dụng sẽ hiểu hoặc sử dụng đúng tên biến đó.
8. **Không in bí mật để kiểm tra:** thay bằng giá trị thử nghiệm không nhạy cảm hoặc chỉ kiểm tra biến đã tồn tại.

## 13. Thực hành có thể tự kiểm chứng

### Bài A — Gán một biến chỉ cho một lệnh trong Bash

```bash
(
  export LESSON_RUN_MODE=base
  LESSON_RUN_MODE=once sh -c 'printf "Con A: %s\n" "$LESSON_RUN_MODE"'
  sh -c 'printf "Con B: %s\n" "$LESSON_RUN_MODE"'
)
```

Giải thích vì sao Con A in `once`, Con B in `base`. Nếu bỏ `export` ở dòng đầu thì con B có tiếp tục nhận `base` không?

### Bài B — Dùng `env -i` và đối chiếu biến kế thừa

```bash
env LESSON_COLOR=blue sh -c 'printf "Color=%s\n" "$LESSON_COLOR"'

env -i PATH="$PATH" HOME="$HOME" LESSON_COLOR=green \
  sh -c 'printf "Color=%s\n" "$LESSON_COLOR"'
```

Cả hai ví dụ có thay `LESSON_COLOR` của shell cha không? `env -i` có làm mất các biến khác mà ứng dụng thực tế có thể cần không? Vì sao cung cấp lại `PATH`?

### Bài C — Quan sát mở rộng sớm trong Bash

```bash
(
  export LESSON_FLAG=old
  LESSON_FLAG=new sh -c 'printf "Con=%s\n" "$LESSON_FLAG"'
  LESSON_FLAG=new printf 'Cha truyen doi so=%s\n' "$LESSON_FLAG"
)
```

Vì sao cùng gán `LESSON_FLAG=new` nhưng dòng đầu in `new`, dòng sau in `old`? Tìm bước nào mở rộng tham số của câu lệnh.

### Bài D — PowerShell 7.4+ trên Windows

```powershell
Start-Process -FilePath 'cmd.exe' -ArgumentList '/d /c set LESSON_RUN_MODE' -Environment @{ LESSON_RUN_MODE = 'trial' } -NoNewWindow -Wait
[Environment]::GetEnvironmentVariable('LESSON_RUN_MODE', 'Process')
```

Vì sao `cmd.exe` nhận `trial` mà biến trong môi trường PowerShell cha không thay đổi? Trên Windows PowerShell 5.1, hãy nêu cách dùng `try/finally` hoặc `ProcessStartInfo`.

### Bài E — Batch và mã thoát

Lưu thành file `lesson-run.cmd` và chạy trên Windows:

```bat
@echo off
setlocal
set "LESSON_FLAG=trial"
cmd /d /c "set LESSON_FLAG&exit /b 7"
set "child_rc=%ERRORLEVEL%"
endlocal & exit /b %child_rc%
```

Giải thích `LESSON_FLAG` có được lưu vào cmd cha hay không và batch trả mã thoát nào. Tại sao phải lấy `%ERRORLEVEL%` trước `endlocal`?

**Kết quả cần đạt:** người học biết cấp môi trường chỉ cho **một chương trình ngoài**, phân biệt phạm vi của shell cha và con, kiểm soát quoting, `PATH` và mã thoát, đồng thời áp dụng đúng cú pháp Bash, PowerShell hoặc cmd.exe trong script tự động hóa.
