# Các họ shell: POSIX sh, Bash, Zsh, Fish, PowerShell và CMD

## 1. Shell là gì và vì sao phải phân biệt các họ shell?

**Shell** là chương trình tiếp nhận câu lệnh, diễn giải cú pháp và tổ chức việc chạy các chương trình khác. Shell có thể nhận lệnh trực tiếp từ người dùng (**tương tác**) hoặc đọc tệp để chạy lần lượt nhiều lệnh (**shell script**). Nó xử lý biến, quoting (dấu nháy), mở rộng biểu thức, chuyển hướng vào/ra, pipeline, điều kiện, vòng lặp và mã thoát.

Cần phân biệt **terminal** (cửa sổ nhập/hiển thị, như Windows Terminal, GNOME Terminal), **shell** (ngôn ngữ và bộ thông dịch lệnh, như Bash, Fish, PowerShell) và **hệ điều hành/chương trình ngoài** (quản lý tiến trình, tệp và cung cấp tiện ích như `git` hoặc `grep`). Một cửa sổ Windows Terminal có thể chạy CMD, PowerShell hay Bash qua WSL; một terminal Linux cũng có thể chạy Bash, Zsh hoặc Fish. Vì vậy, tên terminal không xác định shell.

Phân biệt đúng giúp tránh nhầm cú pháp khi đặt biến môi trường, xử lý đường dẫn chứa khoảng trắng, viết script di động, kiểm tra lỗi và tự động hóa an toàn.

## 2. Bản đồ sáu họ shell

| Shell | Môi trường thường gặp | Đặc điểm chính | Kiểu script |
|---|---|---|---|
| **POSIX sh** | Unix, Linux, container tối giản | Tập cú pháp shell được chuẩn hóa; ưu tiên tính di động | `#!/bin/sh`; là **chuẩn**, không chỉ một chương trình |
| **Bash** (Bourne Again SHell) | Linux, máy chủ, CI/CD, WSL | Gần với sh; có mảng, `[[ ]]`, tính năng bổ sung cho script | Script Bash cần interpreter Bash khi dùng cú pháp mở rộng |
| **Zsh** (Z shell) | macOS, máy trạm | Completion, history, glob và cấu hình tương tác | Cú pháp gần Bash nhưng có khác biệt cần chú ý |
| **Fish** (Friendly Interactive SHell) | Linux/macOS, terminal tương tác | Autosuggestion, completion, cú pháp đơn giản | Ngôn ngữ riêng, không chạy trực tiếp script Bash/sh |
| **PowerShell** | Windows, Linux, macOS | Cmdlet, pipeline đối tượng, quản trị hệ thống | Script `.ps1` |
| **CMD** (`cmd.exe`) | Windows, script cũ | Bộ thông dịch batch truyền thống | Tệp `.bat` hoặc `.cmd` |

**POSIX sh không đồng nghĩa Bash.** POSIX định nghĩa một tập cú pháp và hành vi shell có tính di động trên các hệ Unix. Tệp `/bin/sh` trên máy cụ thể có thể là `dash`, `ash` hoặc triển khai khác. Bash chạy được nhiều script sh nhưng không có nghĩa script dùng mảng Bash hoặc `[[ ... ]]` chạy được bằng `sh`.

Ví dụ cú pháp POSIX chung:

```sh
name='Lan'
if [ -n "$name" ]; then
    printf 'Xin chào, %s\n' "$name"
fi
```

Với tương tác, ưu tiên của người dùng có thể là history, completion và prompt (Zsh/Fish). Với tự động hóa, cần ưu tiên shell có sẵn trên máy chạy, cú pháp dự đoán được, mã thoát và phụ thuộc rõ ràng. Có thể dùng Fish hằng ngày nhưng viết script build bằng Bash hoặc POSIX sh.

## 3. POSIX sh: nền tảng script Unix di động

Cấu trúc thường gặp: gán `name=value`, đọc `"$name"`, thay thế lệnh `$(command)`, điều kiện `[ ... ]`, nhánh `if/then/fi`, vòng lặp `for/do/done` và các phép chuyển hướng `>`, `>>`, `2>`.

Ví dụ nhận thư mục ở đối số thứ nhất và tìm các tệp log có chuỗi `ERROR`:

```sh
#!/bin/sh
set -eu

log_dir=${1:-.}
if [ ! -d "$log_dir" ]; then
    printf 'Không tìm thấy thư mục: %s\n' "$log_dir" >&2
    exit 2
fi

for file in "$log_dir"/*.log; do
    [ -f "$file" ] || continue
    if grep -q 'ERROR' "$file"; then
        printf 'Có ERROR trong: %s\n' "$file"
    fi
done
```

Ở đây, `#!/bin/sh` khai báo trình thông dịch khi chạy tệp trực tiếp; `sh script.sh` cũng chọn trình thông dịch tường minh. Cú pháp `${1:-.}` lấy đối số đầu tiên hoặc giá trị mặc định `.`. `"$log_dir"` bảo vệ đường dẫn có dấu cách, còn phần `*.log` được phép mở rộng wildcard. `[ -f "$file" ] || continue` bỏ qua mẫu không khớp hoặc mục không phải tệp thường; `>&2` ghi stderr và `exit 2` trả lỗi.

`set -u` báo lỗi nếu dùng biến chưa gán. `set -e` khiến shell thoát trong nhiều trường hợp lệnh thất bại, nhưng có ngoại lệ ở điều kiện và pipeline; nên kiểm tra lỗi dự kiến một cách rõ ràng. **POSIX sh không bảo đảm** mảng Bash, `[[ ... ]]`, `source` hay `pipefail`. Để nạp tệp cấu hình dùng lệnh POSIX `. ./config.sh`.

## 4. Bash: tính năng mở rộng cho tự động hóa

Bash hữu ích khi máy chạy bảo đảm có Bash, thường gặp trong build và CI/CD. Bash có mảng, phép kiểm tra `[[ ... ]]`, vòng lặp kiểu C và nhiều phép mở rộng chuỗi:

```bash
#!/usr/bin/env bash
set -euo pipefail

files=('bao cao.txt' 'du lieu.csv')
for file in "${files[@]}"; do
    if [[ -f $file ]]; then
        printf 'Tệp tồn tại: %s\n' "$file"
    else
        printf 'Thiếu tệp: %s\n' "$file" >&2
    fi
done
```

`files=(...)` tạo **mảng**; `"${files[@]}"` mở rộng thành từng phần tử riêng và giữ dấu cách. `[[ -f $file ]]` là cú pháp mở rộng, **không thuộc POSIX sh**. `set -o pipefail` trả mã của lệnh thất bại nằm bên phải nhất trong pipeline khi có lỗi, thay cho chỉ xét lệnh cuối. `set -e` vẫn có ngoại lệ nên không thay cho `if` và kiểm tra trạng thái rõ ràng.

`#!/usr/bin/env bash` tìm Bash theo PATH (cần có tiện ích `env`). Nếu script dùng tính năng Bash, không gọi `sh script.sh`; hãy gọi `bash script.sh` hoặc chạy trực tiếp với shebang phù hợp.

## 5. Zsh: tương tác mạnh, cần lưu ý khác biệt

Zsh có completion, history, prompt tùy biến và glob nâng cao. Nó là shell đăng nhập mặc định trên nhiều phiên bản macOS hiện đại:

```zsh
# (N): mẫu không khớp trở thành danh sách rỗng
print -l -- *.md(N)

if [[ -d "$HOME/Documents" ]]; then
    print 'Có thư mục Documents'
fi
```

Zsh trông giống Bash nhưng không tương thích hoàn toàn: chỉ số mảng Zsh mặc định bắt đầu từ **1**, trong khi Bash từ **0**; cách tách từ và xử lý glob không khớp cũng khác nhau. `*.md(N)` là cú pháp đặc trưng Zsh, không có cùng nghĩa trong sh/Bash. Khi chủ ý dùng tính năng Zsh, khai báo `#!/usr/bin/env zsh` và kiểm tra trên Zsh.

## 6. Fish: ngôn ngữ riêng phục vụ công việc tương tác

Fish cung cấp autosuggestion, completion và cú pháp khối ít dấu:

```fish
#!/usr/bin/env fish

set -l files "bao cao.txt" "du lieu.csv"
for file in $files
    if test -f "$file"
        echo "Tệp tồn tại: $file"
    else
        echo "Thiếu tệp: $file" >&2
    end
end
```

Fish dùng `set` để gán biến, `end` để kết thúc khối, và danh sách có từng phần tử riêng. Trong vòng lặp trên, `$files` không có dấu nháy tạo lần lượt các phần tử, kể cả khi tên có dấu cách. Thay thế lệnh dùng `(command)`, ví dụ `set today (date +%F)`. Biến môi trường toàn cục trong phiên Fish dùng `set -gx APP_MODE dev`, công cụ `fish_add_path` giúp thêm PATH.

Không đưa nguyên `export VAR=value`, `if ...; then ...; fi` hoặc `$(command)` từ sh/Bash vào Fish. Khi đang ở Fish, script Bash vẫn cần chạy qua `bash script.sh`.

## 7. PowerShell: tự động hóa qua pipeline đối tượng

PowerShell là shell đồng thời là ngôn ngữ script. Cần phân biệt:

- **Windows PowerShell 5.1** gắn với Windows, thường chạy qua `powershell.exe`.
- **PowerShell hiện đại (7 trở lên)** dùng `pwsh`, có trên Windows, Linux và macOS.

Điểm khác biệt quan trọng là **pipeline giữa các cmdlet truyền đối tượng có thuộc tính**, thay vì mặc định chỉ truyền các dòng văn bản:

```powershell
# Lọc tệp .log rồi lấy tên và kích thước
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object Name, Length

# Gán biến môi trường cho tiến trình đang chạy và tiến trình con
$env:APP_MODE = 'dev'

# Bắt một lỗi đọc tệp cần xử lý
try {
    Get-Content -LiteralPath './config.txt' -ErrorAction Stop
} catch {
    Write-Error "Không đọc được config.txt: $_"
    exit 1
}
```

`Get-ChildItem` trả về đối tượng tệp. `Where-Object` dùng `$_.Extension` để xem thuộc tính của đối tượng hiện tại; `Select-Object` chọn các thuộc tính mà không cần cắt chuỗi đầu ra. Mặt khác, khi gọi chương trình bên ngoài như `git` hoặc `python`, các tiến trình vẫn giao tiếp chủ yếu qua luồng byte/văn bản; không phải mọi pipeline đều có đối tượng .NET từ đầu đến cuối.

Biến PowerShell có tiền tố `$`, biến môi trường viết `$env:NAME`. Dấu nháy đơn `'...'` là chuỗi literal; dấu nháy kép `"..."` hỗ trợ khai triển biến. Để thực thi đường dẫn lưu trong chuỗi, dùng toán tử gọi `&`, chẳng hạn `& './my tool.exe'`.

**Mã thoát:** `$?` là Boolean phản ánh thành công của thao tác vừa chạy theo PowerShell; `$LASTEXITCODE` là mã số của **chương trình native gần nhất** hoặc script có đặt `exit`. Cmdlet chạy sau đó không nhất thiết cập nhật `$LASTEXITCODE`, vì vậy phải đọc biến đúng hoàn cảnh. Nhiều lỗi cmdlet là *non-terminating error*; nếu muốn đưa lỗi vào `try/catch`, có thể thêm `-ErrorAction Stop`.

Script dùng phần mở rộng `.ps1`. Trên Windows, việc chạy script còn phụ thuộc **execution policy** và chính sách tổ chức; dùng `Get-ExecutionPolicy -List` để kiểm tra và tuân thủ quy định môi trường.

## 8. CMD: ngôn ngữ batch truyền thống của Windows

CMD được dùng trong tệp `.bat`/`.cmd`, chương trình cũ và nhiều quy trình Windows hiện hữu:

```bat
@echo off
setlocal
set "TARGET=notes.txt"

if not exist "%TARGET%" (
    echo Khong tim thay %TARGET% 1>&2
    exit /b 1
)

type "%TARGET%" | findstr /i "shell"
if errorlevel 1 (
    echo Khong tim thay chuoi shell 1>&2
    exit /b 1
)

endlocal
```

Trong CMD, `set "NAME=value"` tạo biến, `%NAME%` đọc biến, `setlocal` giới hạn thay đổi môi trường trong phạm vi batch. `if errorlevel 1` đúng khi mã lỗi **lớn hơn hoặc bằng 1**, không phải phép so sánh bằng đúng 1. `exit /b N` kết thúc ngữ cảnh batch với mã N; `exit` có thể đóng cả tiến trình CMD.

Vòng lặp `for` dùng `%%F` trong tệp batch nhưng dùng `%F` khi gõ trực tiếp ở CMD. Trong khối lệnh đặt giữa `( ... )`, CMD thường khai triển `%VAR%` khi phân tích cả khối, nên không thấy ngay giá trị mới gán ở một dòng trước đó trong khối. Khi cần, dùng `setlocal EnableDelayedExpansion` và `!VAR!` sau khi hiểu tác động của delayed expansion lên dữ liệu có dấu chấm than.

CMD không hỗ trợ trực tiếp `$HOME`, `$(...)` hay `[[ ... ]]` của shell Unix, cũng không có pipeline đối tượng như PowerShell. Một batch script không tự trở thành PowerShell chỉ vì được gọi trong Windows Terminal.

## 9. Tra cứu cú pháp nhanh theo công việc

| Thao tác | POSIX sh / Bash / Zsh | Fish | PowerShell | CMD |
|---|---|---|---|---|
| In thư mục hiện tại | `pwd` | `pwd` | `Get-Location` | `cd` |
| Liệt kê tệp, kể cả tệp ẩn | `ls -la` (lệnh ngoài) | `ls -la` (lệnh ngoài) | `Get-ChildItem -Force` | `dir /a` |
| Đọc PATH | `printf '%s\n' "$PATH"` | `printf '%s\n' $PATH` | `$env:PATH` | `echo %PATH%` |
| Đặt biến môi trường | `export APP_MODE=dev` | `set -gx APP_MODE dev` | `$env:APP_MODE = 'dev'` | `set "APP_MODE=dev"` |
| Tìm vị trí chương trình `git` | `command -v git` | `type -p git` | `Get-Command git` | `where git` |
| Xem trạng thái gần nhất | `echo "$?"` | `echo $status` | `$?` / `$LASTEXITCODE` | `echo %ERRORLEVEL%` |
| Gọi chương trình trong thư mục hiện tại | `./tool` | `./tool` | `.\tool.exe` (Windows) | `.\tool.exe` |
| Chuyển stderr vào tệp | `tool 2>errors.log` | `tool 2>errors.log` | `tool 2>errors.log` | `tool 2>errors.log` |

**Lưu ý:** các lệnh bên ngoài như `ls`, `grep`, `git` chỉ chạy khi được cài và có thể tìm thấy. `where` ở CMD là chương trình Windows; trong PowerShell, `where` thường là alias của `Where-Object`, vì vậy muốn dùng công cụ Windows thì gọi `where.exe`. Một số tên kiểu Unix như `ls` trong PowerShell có thể là alias cmdlet, có tham số và kiểu đầu ra khác tiện ích Unix.

### 9.1. Biến, quoting, thay thế lệnh

| Khái niệm | POSIX sh / Bash / Zsh | Fish | PowerShell | CMD |
|---|---|---|---|---|
| Gán biến thường | `name='A B'` | `set name 'A B'` | `$name = 'A B'` | `set "name=A B"` |
| Đọc biến | `"$name"` | `"$name"` | `$name` | `%name%` |
| Thay thế lệnh | `$(date)` | `(date)` | `$(Get-Date)` (biểu thức con) | Không có cú pháp tương đương trực tiếp; batch thường dùng `for /f` |
| Kết thúc khối `if` | `fi` | `end` | `}` | `)` khi dùng khối ngoặc |
| Wildcard tệp | Shell thường mở rộng `*.txt` | Fish có quy tắc glob riêng | Thường qua tham số `-Path`/`-Filter` | Wildcard thường do chương trình nhận và xử lý |

Trong sh/Bash, `"$file"` giữ đường dẫn có dấu cách thành **một đối số**; bỏ nháy có thể gây tách từ và mở rộng wildcard ngoài ý muốn. Trong Fish, biến danh sách có quy tắc phần tử khác; PowerShell có quy tắc trích dẫn riêng, nhất là khi gọi chương trình native; CMD khai triển `%VAR%` khác Bash. Vì vậy, quoting phải tuân theo shell thực tế, không sao chép máy móc.

### 9.2. stdin, stdout, stderr và pipeline

Tiến trình thông thường có **stdin (0)** để đọc dữ liệu, **stdout (1)** để ghi kết quả, **stderr (2)** để ghi lỗi. Trong POSIX sh/Bash:

```sh
grep 'ERROR' app.log > matches.txt 2> errors.txt
cat app.log | grep 'ERROR'
```

Lệnh đầu chuyển kết quả sang `matches.txt` và thông báo lỗi sang `errors.txt`. Lệnh thứ hai dùng `|` nối stdout với stdin. Mặc định, mã thoát của pipeline trong các shell truyền thống thường dựa vào lệnh cuối; lệnh trước có thể thất bại trong khi toàn pipeline vẫn báo thành công. Bash cung cấp `pipefail` để xử lý trường hợp này; POSIX sh không bảo đảm có tùy chọn đó.

Giữa các **cmdlet**, pipeline PowerShell truyền đối tượng với những thuộc tính như `Name` và `Length`; còn giữa các chương trình native, việc truyền dữ liệu vẫn chủ yếu qua luồng văn bản/byte. PowerShell cũng có các luồng warning, verbose và debug riêng, nên cần phân biệt khi chuyển hướng.

**Mã thoát:** quy ước phổ biến là 0 thành công, khác 0 thể hiện kết quả không thành công hoặc trạng thái đặc biệt. Ý nghĩa cụ thể do từng chương trình quy định: `grep` trả 1 nếu không có dòng khớp, điều này có thể là kết quả dự kiến. Đọc mã thoát ngay sau lệnh liên quan, trước khi lệnh khác thay đổi trạng thái.

## 10. PATH, hệ điều hành và cách gọi script

**PATH** là biến môi trường liệt kê các thư mục sẽ được tra cứu khi gọi chương trình bằng tên. Trên Unix, các phần tử thường phân cách bằng dấu hai chấm `:`; trên Windows dùng dấu chấm phẩy `;`. PowerShell đa nền tảng sử dụng dấu phân cách theo hệ điều hành đang chạy.

Ví dụ thêm thư mục vào PATH trong **phiên hiện tại**:

```sh
# POSIX sh / Bash / Zsh trên Unix
PATH="$HOME/.local/bin:$PATH"
export PATH
```

```fish
# Fish: chỉ thay đổi PATH trong phiên hiện tại
set -gx PATH "$HOME/.local/bin" $PATH
```

```powershell
# PowerShell: phù hợp dấu phân cách PATH của hệ điều hành
$env:PATH = "$HOME/bin$([IO.Path]::PathSeparator)$env:PATH"
```

```bat
rem CMD Windows
set "PATH=%USERPROFILE%\bin;%PATH%"
```

Biến môi trường của tiến trình được **truyền xuống tiến trình con**, không tự cập nhật tiến trình cha hoặc mọi cửa sổ mở sau đó. Thiết lập bền vững cần cấu hình shell, hồ sơ người dùng hoặc cơ chế do hệ điều hành/tổ chức quy định. Không thêm thư mục hiện tại `.` vào PATH tùy tiện, vì có thể gọi nhầm chương trình không đáng tin cậy.

Chạy script bằng interpreter tường minh:

```sh
sh ./portable.sh
bash ./build.bash
zsh ./helper.zsh
fish ./helper.fish

# Unix: nếu có shebang phù hợp và quyền thực thi
chmod +x ./portable.sh
./portable.sh
```

```powershell
pwsh -File ./report.ps1
./report.ps1
```

```bat
rem CMD Windows
cmd /c report.cmd
report.cmd
```

Trên Unix, **shebang** lựa chọn interpreter khi chạy trực tiếp một tệp có quyền thực thi. Nếu gọi `sh foo.sh` hay `bash foo.sh`, chính lệnh gọi quyết định interpreter, bất kể shebang bên trong. Windows dùng `.bat`/`.cmd` cho CMD và `.ps1` cho PowerShell. Trên Windows PowerShell thường gọi script bằng `.\script.ps1`; khác biệt CRLF/LF và encoding cũng cần xem xét khi chuyển script giữa hệ điều hành.

## 11. File cấu hình khởi động

| Shell | File/cơ chế thường gặp | Điều cần hiểu |
|---|---|---|
| POSIX sh | `ENV` cho một số trường hợp tương tác | Không có một `.shrc` chuẩn áp dụng cho mọi hệ |
| Bash | `~/.bashrc`, `~/.bash_profile`, `~/.profile` | Login shell và interactive non-login shell đọc cấu hình khác nhau; `.bash_profile` không tự nạp `.bashrc` nếu không được cấu hình |
| Zsh | `~/.zshenv`, `~/.zprofile`, `~/.zshrc` | `.zshrc` cho tương tác, `.zprofile` cho login |
| Fish | `~/.config/fish/config.fish` | Có thể dùng `status is-interactive` để giới hạn hành vi tương tác |
| PowerShell | `$PROFILE` | Hồ sơ có thể thay đổi theo người dùng, phiên bản và chương trình host |
| CMD | AutoRun hoặc tệp batch theo nhu cầu | Không có `rc` tương đương trực tiếp |

Đừng đưa lệnh in banner hay lệnh chỉ dành cho người dùng tương tác vào nơi mọi script không tương tác đều nạp, vì có thể làm hỏng đầu ra của CI hoặc chương trình điều khiển từ xa.

## 12. Chọn shell cho từng tình huống

```mermaid
flowchart TD
    A["Cần chạy lệnh hoặc script"] --> B{"Nền tảng / mục tiêu chính?"}
    B -->|"Unix; phải chạy nhiều hệ"| C["POSIX sh"]
    B -->|"Unix; đã bảo đảm Bash"| D["Bash"]
    B -->|"Quản trị Windows hay dữ liệu cấu trúc"| E["PowerShell"]
    B -->|"Duy trì batch Windows cũ"| F["CMD"]
    A --> G{"Chủ yếu tương tác?"}
    G -->|"Tùy biến, completion"| H["Zsh hoặc Fish"]
```

- **Khởi động container tối giản:** POSIX sh nếu môi trường chỉ cam kết `/bin/sh`.
- **Build Linux/CI có Bash:** Bash để dùng mảng, điều kiện nâng cao và `pipefail`; khai báo dependency rõ ràng.
- **Terminal cá nhân macOS:** Zsh phù hợp cho tương tác, nhưng script CI vẫn cần xác định interpreter riêng.
- **Tương tác với autosuggestion:** Fish, trong khi script Bash vẫn chạy bằng Bash.
- **Quản trị Windows, dịch vụ, JSON/CSV và đối tượng hệ thống:** PowerShell với cmdlet và pipeline đối tượng.
- **Bảo trì chương trình batch cũ:** CMD để giữ cú pháp `.cmd`/`.bat` đang phụ thuộc.
- **Windows có WSL:** Bash trong WSL chạy trong môi trường Linux; đường dẫn `/home/...` và executable Linux khác với `C:\...` và chương trình Windows dù tồn tại cơ chế tích hợp.

## 13. Những lỗi thường gặp và cách nhận biết

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `[[: not found` hoặc lỗi cú pháp `(` | Đưa cú pháp Bash vào `sh` | Gọi Bash đúng cách hoặc thay bằng cú pháp POSIX |
| `export: command not found` trong Fish | Sao chép lệnh sh/Bash | Dùng `set -gx NAME value` |
| `$env:PATH` hiện nguyên trong CMD | Dùng cú pháp PowerShell | Dùng `%PATH%` |
| `%PATH%` hiện nguyên trong PowerShell | Dùng cú pháp CMD | Dùng `$env:PATH` |
| Đường dẫn chứa dấu cách bị tách | Thiếu quoting hoặc dùng sai quy tắc mở rộng | Kiểm tra cú pháp trích dẫn của shell đang chạy |
| `command not found` dù nghĩ đã cài | PATH, tên lệnh hoặc môi trường thực thi khác | Kiểm tra `command -v`, `Get-Command` hoặc `where` |
| Pipeline báo thành công dù lệnh đầu thất bại | Mặc định chỉ xét trạng thái cuối pipeline | Kiểm tra từng lệnh; với Bash cân nhắc `pipefail` |
| Script chạy ở máy cá nhân nhưng lỗi trong CI | Shell mặc định, PATH hoặc chương trình ngoài khác | Ghi rõ interpreter và thử đúng môi trường chạy |

Trên Unix, `printf '%s\n' "$SHELL"` cho biết shell đăng nhập đã cấu hình trong nhiều môi trường, **không bảo đảm xác định shell đang chạy hiện tại** (có thể đã mở shell con). Trên PowerShell, dùng `$PSVersionTable.PSVersion` để xem phiên bản. Hãy xét cả cách gọi interpreter khi truy tìm lỗi.

## 14. Thực hành có hướng dẫn

**Thực hành A — Cùng một script POSIX trên sh và Bash.** Tạo `hello.sh`:

```sh
#!/bin/sh
name=${1:-"người học"}
printf 'Xin chào, %s\n' "$name"
```

Chạy `sh hello.sh "Nguyen Van A"`, nhận dòng `Xin chào, Nguyen Van A`. Bỏ đối số để nhận `Xin chào, người học`. Thử bằng `bash hello.sh` để thấy cú pháp POSIX vẫn dùng được trong Bash; chiều ngược lại không đúng với mọi tính năng.

**Thực hành B — Quan sát phạm vi biến môi trường.** Trong shell đang dùng, theo bảng mục 9 hãy đặt và đọc lại `APP_MODE=dev`. Mở một cửa sổ terminal độc lập mới rồi kiểm tra biến. Giải thích vì sao phép gán trong phiên cũ không tự lưu vĩnh viễn.

**Thực hành C — Mã thoát của lệnh lọc trên Unix.** Chạy lần lượt:

```sh
printf 'OK\nERROR\n' | grep 'ERROR'
printf 'OK\nERROR\n' | grep 'MISSING'
printf 'Mã thoát grep: %s\n' "$?"
```

Lần lọc đầu in `ERROR`. Lần thứ hai không có kết quả, `grep` trả mã 1; lệnh cuối in mã này. Trên PowerShell, thử `Get-ChildItem -File | Select-Object Name, Length` và quan sát cách thuộc tính đối tượng đi qua pipeline.

## 15. Nguyên tắc ghi nhớ

Khi gặp một lệnh shell, hãy xác định **(1) interpreter**, **(2) built-in/alias hay chương trình ngoài**, **(3) cách quoting, khai triển biến và PATH**, **(4) loại dữ liệu qua pipeline**, và **(5) cách kiểm tra lỗi/mã thoát**. Năm câu hỏi này giúp tránh phần lớn nhầm lẫn khi chuyển giữa POSIX sh, Bash, Zsh, Fish, PowerShell và CMD.
