# Tên chương trình, danh sách đối số và biến môi trường

Khi chạy `python3 app.py --mode production`, bạn không chỉ “gõ một câu lệnh”. Shell phải xác định chương trình nào được chạy, chuẩn bị **danh sách đối số** và cung cấp **môi trường thực thi** cho tiến trình. Đây là ba nhóm thông tin khác nhau. Nếu nhầm lẫn, script dễ chạy sai bản công cụ, tách nhầm đường dẫn có khoảng trắng, bỏ mất đối số rỗng hoặc đọc cấu hình không như kỳ vọng.

Trong chương **Tham số và đối số** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này phân tích ba kênh đầu vào từ góc nhìn Bash, PowerShell và chương trình được gọi. Hiểu chúng là nền tảng cho việc sử dụng shell, đường dẫn, quoting, biến môi trường, `PATH`, pipeline, mã thoát và quản lý tiến trình để tự động hóa an toàn, dễ kiểm chứng.

Sau bài học, bạn có thể:

- Phân biệt **tên lệnh đã nhập**, **tệp thực thi được chọn**, **danh sách đối số** và **các biến môi trường**.
- Hiểu đối số vị trí, cờ/tùy chọn, tham số script, `argc` và `argv`.
- Giữ nguyên ranh giới từng đối số, kể cả chuỗi rỗng, dấu cách và ký tự đại diện.
- Truyền và đọc cấu hình qua môi trường tiến trình trong Bash và PowerShell.
- Quan sát chương trình thực sự nhận gì, kiểm tra stdout/stderr và mã thoát.
- Nhận biết khác biệt giữa cơ chế khởi chạy trên Unix và Windows, cùng rủi ro bảo mật khi truyền dữ liệu.

## 1. Ba kênh đầu vào của chương trình

Ví dụ trong Bash:

```bash
APP_MODE=testing python3 ./app.py --port 8080 "Báo cáo tháng 12.txt"
```

Ta có thể phân loại:

| Thành phần | Loại dữ liệu | Vai trò |
| --- | --- | --- |
| `python3` | Tên lệnh | Được shell phân giải tới chương trình Python thích hợp |
| `./app.py` | Đối số của trình thông dịch | Python hiểu đây là tệp script cần chạy |
| `--port` | Đối số | Ứng dụng có thể diễn giải là tên tùy chọn |
| `8080` | Đối số | Ứng dụng có thể diễn giải là giá trị cho `--port` |
| `"Báo cáo tháng 12.txt"` | Một đối số | Đường dẫn dữ liệu; dấu nháy giữ nguyên khoảng trắng |
| `APP_MODE=testing` | Biến môi trường tạm | Bash cung cấp giá trị cho lời gọi chương trình ngoài |

Người viết `app.py` có thể nhận các đối số của script và đọc `APP_MODE` từ môi trường, nhưng nó **không** tự nhận văn bản nguyên gốc của dòng lệnh theo đúng cách người dùng đã gõ. Shell đã thực hiện các bước phân tích cú pháp trước đó.

Một mô hình khái quát:

```mermaid
flowchart TD
    A[Dòng lệnh người dùng nhập] --> B[Shell: quoting, biến, wildcard, toán tử]
    B --> C[Phân giải chương trình]
    B --> D[Chuẩn bị đối số]
    B --> E[Chuẩn bị môi trường]
    C --> F[Khởi chạy tiến trình]
    D --> F
    E --> F
    F --> G[Chương trình đọc args và env]
    G --> H[Chương trình xử lý và xuất kết quả]
```

Không phải mọi lệnh đều tạo tiến trình ngoài: `cd` thường là builtin của shell; PowerShell có cmdlet như `Get-Location`. Mô hình trên đặc biệt hữu ích khi chạy chương trình như `python`, `git` hoặc `node`.

## 2. Tên lệnh không nhất thiết là đường dẫn chương trình thực thi

Trong terminal, `git` có thể là tên chương trình ngoài tìm được qua `PATH`, nhưng một tên khác có thể là alias, function, builtin hoặc cmdlet.

Trong Bash:

```bash
type -a python3
type -a git
command -v python3
```

Trong PowerShell:

```powershell
Get-Command python -All
Get-Command git -All
```

`type -a` và `Get-Command -All` giúp quan sát các ứng viên cùng tên. `command -v` có thể in đường dẫn nhưng cũng có thể trả về một builtin hoặc function, tùy tên được hỏi.

Nếu chỉ định đường dẫn thực thi trực tiếp:

```bash
/usr/bin/python3 ./app.py
```

```powershell
& 'C:\Tools Folder\python.exe' '.\app.py'
```

thì bạn đã chỉ rõ tệp thực thi thay vì để shell tìm tên trần theo cách thông thường. Các đường dẫn này chỉ là ví dụ và phải được thay bằng vị trí tồn tại thật.

**`PATH` dùng để tìm chương trình, không phải để sửa đường dẫn tệp dữ liệu.** Trong `python3 ./app.py`, việc giải thích `./app.py` thường phụ thuộc vào thư mục làm việc hiện tại (CWD), không phụ thuộc `PATH`.

## 3. Phân biệt đối số, tham số và tùy chọn

Ba thuật ngữ thường xuất hiện cùng nhau:

- **Đối số (argument):** giá trị được truyền tại thời điểm gọi, ví dụ `report.txt`, `8080`, `--verbose`.
- **Tham số (parameter):** phần tử được chương trình/script khai báo để nhận dữ liệu, ví dụ `input_file` hoặc tham số có tên `--port`.
- **Tùy chọn/cờ (option/flag):** quy ước cú pháp CLI do ứng dụng định nghĩa, thường bắt đầu bằng `-` hoặc `--` trên nhiều công cụ Unix.

Xét:

```bash
tool --format json --output "kết quả cuối.json" input.csv
```

Shell có thể truyền năm đối số **sau tên chương trình**:

| Vị trí | Chuỗi đối số |
| --- | --- |
| 1 | `--format` |
| 2 | `json` |
| 3 | `--output` |
| 4 | `kết quả cuối.json` |
| 5 | `input.csv` |

Ứng dụng có thể hiểu `--format json` và `--output "kết quả cuối.json"` là hai cặp tùy chọn–giá trị; `input.csv` có thể là đối số vị trí. Nhưng **shell không biết** `--output` cần một giá trị: ứng dụng phải tự phân tích.

Một số công cụ chấp nhận `--option=value`, một số nhận `/option`, số khác chỉ dùng đối số vị trí. Luôn kiểm tra tài liệu của đúng công cụ thay vì mặc định mọi CLI đều theo một mẫu.

## 4. Danh sách đối số có ranh giới, không phải chuỗi tự tách

Trong Bash:

```bash
mytool "Báo cáo A.txt" "" '*.csv'
```

Sau khi shell xử lý, chương trình ngoài thường nhận ba phần tử sau tên chương trình:

```text
arg[1] = "Báo cáo A.txt"
arg[2] = ""
arg[3] = "*.csv"
```

Phần tử thứ nhất chứa dấu cách nhưng không bị tách. Phần tử thứ hai là **đối số rỗng**, khác với “không có đối số”. Phần tử thứ ba chứa ký tự `*` nguyên văn, vì mẫu được quote.

Nếu bỏ quoting:

```bash
mytool Báo cáo A.txt *.csv
```

Bash có thể chia `Báo cáo A.txt` thành ba từ và mở rộng `*.csv` thành một hay nhiều tên tệp tùy nội dung thư mục. **Số lượng đối số có thể thay đổi** ngay cả khi chương trình và thư mục làm việc không đổi.

Quoting là cách chỉ rõ ranh giới dữ liệu **ở tầng shell**. Sau khi nhận một chuỗi, ứng dụng vẫn có thể tiếp tục hiểu các ký tự như `*`, `?` hoặc dấu `:` theo quy tắc riêng.

## 5. Tạo chương trình quan sát đầu vào bằng Python

Hãy tạo tệp `inspect_inputs.py` trong thư mục thực hành. Chương trình này chỉ in đối số và một vài biến môi trường thử nghiệm:

```python
import os
import sys

print("Python executable:", repr(sys.executable))
print("Program/script label:", repr(sys.argv[0]))
print("Working directory:", repr(os.getcwd()))

arguments = sys.argv[1:]
print("Argument count:", len(arguments))
for index, value in enumerate(arguments, start=1):
    print(f"arg[{index}] = {value!r}")

for name in ("LESSON_MODE", "LESSON_PORT"):
    if name in os.environ:
        print(f"env[{name}] = {os.environ[name]!r}")
    else:
        print(f"env[{name}] = <unset>")
```

Giải thích:

- `sys.executable` thường cho biết đường dẫn trình thông dịch Python hiện chạy.
- `sys.argv[0]` là nhãn/tên đường dẫn script theo cách Python nhận diện; với các chế độ như `-c` hoặc `-m`, giá trị có thể có quy tắc riêng.
- `sys.argv[1:]` là danh sách các đối số được script Python nhìn thấy.
- `os.getcwd()` là thư mục làm việc hiện tại của tiến trình.
- `os.environ` là môi trường Python nhận được, không phải toàn bộ biến nội bộ của shell gọi.

**Đừng nhầm `sys.argv[0]` của script Python với tệp thực thi Python.** Trong lời gọi `python3 ./inspect_inputs.py`, Python interpreter là chương trình được shell khởi chạy còn `./inspect_inputs.py` là tệp script mà Python xử lý.

Chương trình thử không in tất cả biến môi trường, vì chúng có thể chứa thông tin nhạy cảm.

## 6. Thử nghiệm trong Bash: số đối số và hai biến môi trường

Trên Linux/macOS hoặc môi trường Bash phù hợp có Python:

```bash
LESSON_MODE=testing LESSON_PORT=8080 \
  python3 ./inspect_inputs.py --input "Báo cáo A.txt" "" '*.csv'
```

Các dòng quan trọng của đầu ra:

```text
Argument count: 4
arg[1] = '--input'
arg[2] = 'Báo cáo A.txt'
arg[3] = ''
arg[4] = '*.csv'
env[LESSON_MODE] = 'testing'
env[LESSON_PORT] = '8080'
```

Đường dẫn được in ở `Python executable` và `Working directory` tùy máy. Ví dụ này chứng minh:

1. `--input` là một chuỗi đối số; chương trình thử không tự hiểu hay loại bỏ nó.
2. `"Báo cáo A.txt"` tạo một đối số dù có khoảng trắng.
3. `""` vẫn chiếm một vị trí trong danh sách.
4. `'*.csv'` không bị Bash tự mở rộng thành danh sách tệp.
5. Hai phép gán `LESSON_MODE=...` và `LESSON_PORT=...` trước lệnh được cấp cho lời gọi chương trình ngoài.

Chương trình thử vẫn nhận chuỗi `Báo cáo A.txt` ngay cả khi **tệp ấy không tồn tại**. Truyền đối số chính xác là một vấn đề khác với kiểm tra khả năng mở tệp.

## 7. Thử nghiệm trong PowerShell

Trong PowerShell, có thể đặt biến môi trường của tiến trình rồi chạy Python:

```powershell
$env:LESSON_MODE = 'testing'
$env:LESSON_PORT = '8080'

python .\inspect_inputs.py --input 'Báo cáo A.txt' '' '*.csv'
```

Với PowerShell hiện đại và Python được cài, kết quả trọng tâm thường cũng là:

```text
Argument count: 4
arg[1] = '--input'
arg[2] = 'Báo cáo A.txt'
arg[3] = ''
arg[4] = '*.csv'
env[LESSON_MODE] = 'testing'
env[LESSON_PORT] = '8080'
```

**Cần chú ý phiên bản:** Windows PowerShell 5.1 và một số cơ chế truyền đối số native cũ có thể làm mất đối số rỗng hoặc xử lý dấu nháy nhúng khác PowerShell 7.3 trở lên. Vì vậy, nếu danh sách in ra khác dự kiến, hãy kiểm tra phiên bản PowerShell và giá trị chương trình **thật sự nhận**, không chỉ nhìn cú pháp lệnh.

Sau khi thử, có thể xóa hai biến riêng được tạo cho bài tập:

```powershell
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
Remove-Item Env:LESSON_PORT -ErrorAction SilentlyContinue
```

Chỉ xóa theo cách này nếu chúng không mang giá trị trước đó cần giữ. Trong script thực tế, nếu biến đã tồn tại, bạn nên lưu và khôi phục giá trị cũ.

## 8. Bash: biến shell và biến môi trường có phạm vi khác nhau

Một biến được gán trong Bash không nhất thiết được chuyển cho tiến trình con:

```bash
LESSON_MODE=local
printf 'Shell thấy: %s\n' "$LESSON_MODE"
python3 ./inspect_inputs.py
```

Trong phiên chưa có thuộc tính export cho `LESSON_MODE`, Python thường báo biến **chưa được đặt trong môi trường**. Để xuất biến:

```bash
export LESSON_MODE=development
python3 ./inspect_inputs.py
```

Để đặt riêng cho **một chương trình ngoài**:

```bash
LESSON_MODE=testing python3 ./inspect_inputs.py
```

Hoặc thông qua `env`:

```bash
env LESSON_MODE=testing python3 ./inspect_inputs.py
```

Muốn bỏ biến khỏi phiên Bash:

```bash
unset LESSON_MODE
```

**Biến rỗng khác biến vắng mặt.** `export LESSON_MODE=''` thường chuyển một biến tồn tại với giá trị rỗng, trong khi `unset LESSON_MODE` loại bỏ tên biến đó khỏi môi trường của các lệnh con sau này.

Khi đánh giá tính đúng đắn, cần phân biệt **giá trị nằm trong shell** với **giá trị mà tiến trình con nhận được**.

## 9. PowerShell: `$name` không phải `$env:NAME`

Trong PowerShell:

```powershell
$LESSON_MODE = 'local-only'
$env:LESSON_MODE = 'development'

Write-Output "PowerShell variable: $LESSON_MODE"
Write-Output "Environment variable: $env:LESSON_MODE"
```

Biến PowerShell thông thường không tự thành biến môi trường. Một chương trình native thường đọc môi trường thông qua các API của tiến trình chứ không đọc trực tiếp các biến PowerShell.

Để cấp một biến tạm rồi **khôi phục giá trị cũ**:

```powershell
$previous = [System.Environment]::GetEnvironmentVariable(
    'LESSON_MODE', 'Process'
)

try {
    $env:LESSON_MODE = 'testing'
    python .\inspect_inputs.py
}
finally {
    if ($null -eq $previous) {
        Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:LESSON_MODE = $previous
    }
}
```

Đây là một mẫu giúp cô lập thay đổi trong phiên PowerShell; quy tắc biểu diễn biến rỗng so với biến không tồn tại có thể khác giữa các phiên bản PowerShell/.NET. Trong mọi trường hợp, thay môi trường shell cha **sau khi** tiến trình con chạy không tự cập nhật môi trường con.

## 10. Tiến trình con nhận môi trường tại lúc khởi chạy

Ví dụ:

```bash
export LESSON_MODE=parent

LESSON_MODE=child python3 ./inspect_inputs.py

printf 'Shell cha: %s\n' "$LESSON_MODE"
```

Python in `env[LESSON_MODE] = 'child'`, còn shell cha vẫn in `parent`. Lệnh ngoài nhận môi trường do Bash cung cấp cho **chính lần chạy đó**.

Tiến trình con có thể tự sửa môi trường của nó và truyền môi trường mới cho tiến trình cháu, nhưng sửa đổi đó thường không truyền ngược lên shell cha. Hãy phân biệt điều này với `source` trong Bash hoặc dot-sourcing trong PowerShell: chúng thực thi code trong ngữ cảnh/phạm vi của phiên gọi theo những quy tắc riêng, không nhất thiết tạo một tiến trình hệ điều hành độc lập.

Điều này giải thích tại sao khi bạn đặt biến trong terminal tích hợp IDE, nút **Run/Debug** không được bảo đảm nhận biến đó: tác vụ Run/Debug có thể được IDE khởi chạy từ một nhánh tiến trình khác.

## 11. Tùy chọn là quy ước của chương trình nhận

Shell chỉ chuẩn bị các giá trị chuỗi. Chính chương trình quyết định `--verbose` là cờ, `--output` cần một giá trị hay `-x` là tên tệp.

Ví dụ:

```bash
tool --verbose --output result.txt
```

Với nhiều công cụ Unix, `--` có nghĩa kết thúc danh sách tùy chọn:

```bash
cat -- '-draft.txt'
```

Tại đây, `--` vẫn là một **đối số được truyền cho chương trình**; chính `cat` diễn giải ý nghĩa của nó. Nếu không dùng `--`:

```bash
cat '-draft.txt'
```

thì quoting giữ nguyên chuỗi nhưng không ngăn chương trình hiểu `-draft.txt` là tùy chọn.

Có thể chỉ rõ đường dẫn tương đối:

```bash
cat ./-draft.txt
```

Không phải mọi CLI hỗ trợ `--`. Trong PowerShell, `-LiteralPath` là tham số của **nhiều cmdlet**, không phải tùy chọn chung cho mọi ứng dụng ngoài.

## 12. Trong Bash, `"$@"` giúp chuyển tiếp đúng danh sách đối số

Một script Bash có thể đọc tham số vị trí bằng `$1`, `$2`...; `$#` đếm số đối số, còn `"$@"` mở rộng thành **từng phần tử riêng**.

Tạo tệp `show_args.sh`:

```bash
#!/usr/bin/env bash

printf 'Số đối số: %s\n' "$#"
index=1
for argument in "$@"; do
    printf 'arg[%s] = <%s>\n' "$index" "$argument"
    ((index += 1))
done
```

Chạy:

```bash
bash ./show_args.sh "file one.txt" "" '*.txt'
```

Kết quả:

```text
Số đối số: 3
arg[1] = <file one.txt>
arg[2] = <>
arg[3] = <*.txt>
```

Sự khác nhau giữa `"$@"` và `"$*"`:

- `"$@"` giữ **mỗi tham số vị trí là một đối số riêng**, kể cả phần tử rỗng.
- `"$*"` thường nối tất cả tham số thành **một chuỗi**, sử dụng ký tự đầu `IFS` để phân cách.

Khi viết wrapper truyền lại đối số cho chương trình khác:

```bash
some_program "$@"
```

Nếu cần xây dựng đối số động, dùng mảng:

```bash
arguments=(--input "Báo cáo A.txt" --verbose)
some_program "${arguments[@]}"
```

Mảng giữ ranh giới của từng phần tử. Đừng ghép tất cả đối số thành một chuỗi rồi yêu cầu shell tự tách lại; đường dẫn có khoảng trắng, glob và chuỗi rỗng sẽ khiến cách đó sai.

## 13. Trong PowerShell, script có `param` và `$args`

PowerShell hỗ trợ tham số script/cmdlet có khai báo và kiểu dữ liệu. Ví dụ tệp `receive.ps1`:

```powershell
param(
    [string]$InputFile,
    [int]$Port = 8080
)

Write-Output "InputFile=<$InputFile>"
Write-Output "Port=<$Port>"
```

Gọi:

```powershell
.\receive.ps1 -InputFile 'Báo cáo A.txt' -Port 9090
```

PowerShell bind dữ liệu vào hai tham số và cố chuyển `Port` thành số nguyên. Nếu truyền `-Port not-a-number`, quá trình bind có thể báo lỗi trước khi phần thân script hoạt động.

Trong một số function/script, biến tự động `$args` cung cấp các đối số chưa được bind vào tham số khai báo. Nó **không phải bản sao nguyên xi** của mảng `argv` theo quy ước C; đặc biệt, các tham số đã bind và cách xử lý named parameter có ý nghĩa riêng.

Nếu cần chuyển các chuỗi đối số thành danh sách cho **chương trình native** từ PowerShell:

```powershell
$arguments = @('--input', 'Báo cáo A.txt', '--port', '9090')
& 'C:\Tools\tool.exe' @arguments
```

Chương trình `C:\Tools\tool.exe` là ví dụ, phải tồn tại trên máy. Toán tử `&` gọi chương trình; cú pháp `@arguments` chuyển các phần tử của mảng thành đối số thích hợp, không phải ghép một câu lệnh để phân tích lại.

## 14. Toán tử shell không nhất thiết là đối số của chương trình

So sánh hai câu lệnh Bash:

```bash
python3 ./inspect_inputs.py --input report.txt > out.txt 2> err.txt

python3 ./inspect_inputs.py '--input' 'report.txt' '>' 'out.txt'
```

Trong lệnh đầu, `> out.txt` và `2> err.txt` là **cú pháp chuyển hướng** do Bash xử lý trước khi chạy Python. Python không nhận chúng như các giá trị đối số bình thường.

Trong lệnh thứ hai, dấu `>` nằm trong nháy đơn nên trở thành **dữ liệu đối số**. Chương trình thử sẽ in riêng `arg[3] = '>'` và `arg[4] = 'out.txt'`.

Tương tự:

```bash
producer | consumer
first_command ; second_command
```

`|` là toán tử pipeline và `;` ngăn cách lệnh; chúng không phải các phần tử argv do shell truyền thẳng vào chương trình.

PowerShell cũng có toán tử pipeline/chuyển hướng, nhưng pipeline giữa các cmdlet PowerShell thường truyền **đối tượng** thay vì dòng byte văn bản như pipeline của các chương trình Unix. Không nên coi mọi toán tử có hình dạng giống nhau là có cùng ngữ nghĩa giữa hai shell.

## 15. Kết quả của tiến trình khác với đầu vào của nó

Sau khi nhận đối số và môi trường, chương trình có thể đọc stdin, in stdout/stderr và trả **mã thoát**. Những dữ liệu này không phải danh sách đối số đầu vào.

Trong Bash:

```bash
python3 ./inspect_inputs.py --mode testing
status=$?
printf 'Exit status = %s\n' "$status"
```

`$?` biểu thị mã thoát của lệnh vừa chạy; cần đọc nó ngay trước khi một lệnh khác thay đổi giá trị. Thông thường `0` biểu thị thành công, giá trị khác `0` báo một tình trạng lỗi do chương trình định nghĩa.

Trong PowerShell:

```powershell
python .\inspect_inputs.py --mode testing
$nativeExitCode = $LASTEXITCODE
Write-Output "Native exit code = $nativeExitCode"
```

`$LASTEXITCODE` thường chứa mã thoát của chương trình native cuối cùng. Đối với cmdlet PowerShell, lỗi còn được biểu diễn theo cơ chế error record và `$?`, không có nghĩa mọi cmdlet đều cập nhật `$LASTEXITCODE` theo cùng cách.

Một lệnh có thể tạo stdout nhưng vẫn thất bại, hoặc trả `0` mà không in gì. **Đừng suy ra thành công từ việc chuỗi đầu ra có rỗng hay không.**

## 16. POSIX argv khác cơ chế command line của Windows

Trên các hệ kiểu POSIX, giao diện như `execve` truyền cho chương trình một **đường dẫn thực thi**, **mảng chuỗi đối số** và **mảng môi trường**. Trong ngôn ngữ C, người ta thường gọi danh sách đối số là `argv` với số phần tử là `argc`.

Theo quy ước, `argv[0]` thường chứa tên hoặc nhãn lời gọi của chương trình, nhưng **không phải bằng chứng đáng tin cậy về đường dẫn thực thi thật**: bên tạo tiến trình có thể quyết định nội dung chuỗi đó. Trong Python chạy script, `sys.argv[0]` thường là đường dẫn script và `sys.executable` mới thể hiện trình thông dịch.

Trên Windows, API `CreateProcess` sử dụng khái niệm ứng dụng, **chuỗi dòng lệnh** và khối môi trường. Nhiều runtime sẽ phân tích chuỗi dòng lệnh này thành danh sách đối số cho chương trình. Quy tắc phân tích dấu nháy và backslash có thể phụ thuộc runtime và cách chương trình được khởi chạy.

Những hệ quả quan trọng:

- Không khẳng định mọi ứng dụng native Windows đều nhận trực tiếp một mảng đối số đúng như `execve`.
- Windows PowerShell 5.1 và PowerShell 7.3 trở lên có thể khác cách giữ đối số rỗng và dấu nháy nhúng khi gọi ứng dụng native.
- Khi cần tính chính xác cao, hãy dùng API khởi chạy có **danh sách đối số** thay vì ghép một chuỗi command-line rồi tự escape.
- Kiểm chứng trên hệ điều hành và phiên bản shell thực sự được dùng; không chỉ kiểm thử trên máy phát triển.

Ở mức lập trình CLI, câu hỏi cuối cùng vẫn là: **chương trình đã nhận đúng số phần tử và đúng nội dung từng phần tử hay chưa?**

## 17. Môi trường tiến trình và sự khác biệt giữa Windows, Linux

Trên Linux/macOS, tên biến môi trường thường **phân biệt chữ hoa và chữ thường**. `LESSON_MODE` và `lesson_mode` có thể cùng tồn tại:

```bash
export LESSON_MODE=UPPER
export lesson_mode=lower

printenv LESSON_MODE
printenv lesson_mode
```

Trên Windows, API môi trường thông thường không phân biệt hoa/thường trong tên biến. Trong PowerShell trên Windows:

```powershell
$env:LESSON_MODE = 'UPPER'
$env:lesson_mode = 'lower'
```

Hai cách gán này thường tham chiếu cùng biến. Vì vậy, một script chạy được trên Windows có thể báo thiếu biến khi chuyển sang Linux, WSL hoặc container Linux nếu ứng dụng đọc đúng `LESSON_MODE` nhưng cấu hình chỉ đặt `lesson_mode`.

Hãy thống nhất **một tên chính thức** trên mọi nền tảng, thường dùng chữ hoa và dấu gạch dưới, ví dụ `APP_MODE`, `SERVICE_PORT`. Đừng cố ý dùng hai tên chỉ khác hoa/thường cho hai giá trị khác nhau nếu ứng dụng cần chạy đa nền tảng.

## 18. Tình huống thực tế: sai số đối số khi đường dẫn có khoảng trắng

**Vấn đề:** một tác vụ sao chép báo không tìm thấy tệp nguồn.

Phiên bản dễ lỗi trong Bash:

```bash
source_file='./Dữ liệu cuối kỳ.txt'
cp $source_file './Bản sao.txt'
```

Do biến không được quote, Bash có thể tách `source_file` thành nhiều từ rồi truyền thành nhiều đối số. Công cụ `cp` nhận cấu trúc không đúng dự định.

Sửa:

```bash
source_file='./Dữ liệu cuối kỳ.txt'
cp -- "$source_file" './Bản sao.txt'
```

Dấu nháy bảo toàn một đối số; `--` là quy ước kết thúc tùy chọn mà `cp` trên nhiều hệ hỗ trợ. Hai cơ chế khác nhau.

Trong PowerShell, khi dùng một cmdlet hỗ trợ `-LiteralPath`:

```powershell
$source = '.\Dữ liệu cuối kỳ.txt'
Copy-Item -LiteralPath $source -Destination '.\Bản sao.txt'
```

Tham số `-LiteralPath` còn giúp với tên chứa ký tự `[` và `]` mà `-Path` có thể coi là wildcard. Quoting và truyền đối số đúng vẫn không thay thế thao tác **kiểm tra tệp có thực sự tồn tại**.

## 19. Tình huống thực tế: Run/Debug không nhận biến đã đặt ở terminal

**Vấn đề:** trong Bash, bạn đặt:

```bash
export LESSON_MODE=development
python3 ./inspect_inputs.py
```

Chương trình in `env[LESSON_MODE] = 'development'`. Nhưng khi chạy bằng nút **Run** trong IDE, chương trình lại in `<unset>`.

Khả năng cao tác vụ Run/Debug không được khởi chạy từ **chính phiên terminal** nơi biến được export. IDE có thể tạo một tiến trình con trực tiếp từ cấu hình Run/Debug, với CWD, đối số và môi trường khác.

Hãy kiểm tra theo trình tự:

1. Xác định đường dẫn thực thi Python và CWD của tác vụ Run/Debug.
2. Quan sát `LESSON_MODE` từ **trong chính tiến trình Python** chạy bởi tác vụ ấy.
3. Đối chiếu danh sách đối số giữa terminal và Run/Debug.
4. Khai báo biến ở cấu hình môi trường của **đúng nhánh khởi chạy**.
5. Kiểm tra lại kết quả, stderr và mã thoát; tránh in token hay toàn bộ môi trường.

Nguyên tắc này cũng áp dụng cho CI/CD, container, dịch vụ nền và SSH: **biến tồn tại trong một terminal không có nghĩa mọi tiến trình trên máy đều nhận nó**.

## 20. Bảo mật: đối số và biến môi trường không phải két bí mật

Đối số dòng lệnh có thể bị ghi vào lịch sử shell, công cụ quản lý tiến trình và log của CI. Biến môi trường có thể được tiến trình con kế thừa hoặc bị công cụ có quyền phù hợp quan sát. Không nên xem một trong hai kênh là bí mật chỉ vì người dùng không thấy nó trên màn hình.

Ví dụ **không nên**:

```bash
# Đừng đưa mật khẩu thật trên command line
tool --password 'example-only-not-a-secret'

# Đừng biến dữ liệu thành chuỗi lệnh rồi đánh giá lại
command_text="tool --input $file"
# eval "$command_text"   # Tránh với dữ liệu chưa kiểm chứng
```

Trong PowerShell, `Invoke-Expression` cũng có nguy cơ diễn giải lại dữ liệu đầu vào thành mã lệnh. Thay vào đó, hãy gọi rõ chương trình và truyền **từng đối số** như dữ liệu. Với bí mật thật, sử dụng cơ chế quản lý bí mật của môi trường triển khai và giới hạn quyền truy cập.

Ngoài ra, việc thay đổi `PATH` có thể khiến tên `python` hay `git` được phân giải thành chương trình khác nếu thư mục không tin cậy nằm ở đầu. Khi cần độ tin cậy cao, hãy kiểm tra đường dẫn và nguồn gốc tệp thực thi.

## 21. Quy trình chẩn đoán khi CLI nhận sai đầu vào

Khi chương trình hoạt động không như kỳ vọng, kiểm tra theo các tầng:

1. **Shell và hệ điều hành:** Bash hay PowerShell; Windows trực tiếp, WSL hay container?
2. **Tên chương trình:** `type -a` hoặc `Get-Command -All` cho biết tên đang phân giải tới đâu?
3. **CWD và đường dẫn:** tiến trình đang đứng ở đâu; đường dẫn tương đối có được hiểu đúng không?
4. **Danh sách đối số thực tế:** có giữ được dấu cách, chuỗi rỗng và wildcard không?
5. **Quy tắc CLI của chương trình:** tùy chọn, cờ, đối số vị trí, `--` có được hỗ trợ không?
6. **Môi trường từ tiến trình thật:** biến đã export chưa; có chạy từ một terminal/nhánh IDE khác không?
7. **Cú pháp shell:** `>`, `|` và `;` đang là toán tử hay được quote để trở thành dữ liệu?
8. **Kết quả thực thi:** stdout, stderr và mã thoát nói gì?
9. **An toàn:** có in bí mật, dùng `eval`/`Invoke-Expression` hay chọn tệp thực thi không tin cậy không?

Cách kiểm tra này giúp phân loại đúng nguyên nhân: **tìm sai chương trình**, **truyền sai đối số**, **cấp sai môi trường**, hoặc **chương trình nhận đúng đầu vào nhưng xử lý thất bại**.

## 22. Bài tập thực hành

**Bài 1 — Phân loại dữ liệu.** Với `APP_MODE=dev python3 app.py --port 8080 "data final.csv"`, xác định tên chương trình, đối số của Python, đối số mà script nhìn thấy và biến môi trường được cấp trong Bash.

**Bài 2 — Ranh giới đối số.** Dùng `inspect_inputs.py` để so sánh `"a b"`, `""`, `'*.txt'` và các cách viết bỏ quote. Dự đoán số phần tử trước khi chạy.

**Bài 3 — Đối số rỗng.** So sánh `python3 ./inspect_inputs.py ""` với `python3 ./inspect_inputs.py`. Tại sao hai lời gọi có thể tạo hành vi ứng dụng khác nhau?

**Bài 4 — Export.** Trong Bash, đặt `LESSON_MODE=local` rồi chạy chương trình quan sát. Sau đó `export LESSON_MODE` và chạy lại. Phân biệt biến shell và môi trường tiến trình con.

**Bài 5 — PowerShell.** Đặt `$LESSON_MODE='local'` và `$env:LESSON_MODE='testing'`. Chạy Python quan sát. Giải thích vì sao chương trình con đọc biến môi trường mà không đọc biến PowerShell thông thường.

**Bài 6 — `"$@"`.** Viết script Bash in `$#` và từng phần tử `"$@"`. Dùng một đường dẫn có dấu cách, một đối số rỗng và một mẫu `*.csv` được quote. So sánh với `"$*"`.

**Bài 7 — Toán tử shell.** Với `python3 app.py --input data.csv > result.log 2> error.log`, xác định những token do shell xử lý và những token thành đối số.

**Bài 8 — CWD và `PATH`.** Một chương trình chạy bằng `./tool` nhưng không chạy khi chỉ gõ `tool`. Giải thích sự khác biệt giữa đường dẫn tương đối và cơ chế tìm tên lệnh.

**Bài 9 — Tên bắt đầu bằng dấu trừ.** Hãy nêu cách truyền tệp `-draft.txt` cho `cat` trên Unix. Vì sao chỉ quote tên tệp chưa đủ?

**Bài 10 — IDE.** Tác vụ Run/Debug không nhận `LESSON_MODE` dù terminal có giá trị. Đề xuất cách xác minh chương trình, đối số, CWD và môi trường của chính tác vụ.

**Bài 11 — Thiết kế một CLI.** Một công cụ cần tệp đầu vào, cổng mạng và mức log. Đề xuất thông tin nào thích hợp truyền qua đối số, thông tin nào có thể cấu hình qua biến môi trường. Nêu cách ứng dụng kiểm tra sự hiện diện và tính hợp lệ, tránh coi bất kỳ kênh nào là kho bí mật mặc định.

## 23. Ghi nhớ

- **Tên chương trình, danh sách đối số và biến môi trường là ba kênh khác nhau.**
- **Tên trần không luôn là đường dẫn thực thi.** Shell có thể ưu tiên alias, function, builtin hoặc cmdlet trước chương trình ngoài.
- **Đối số là các phần tử riêng biệt.** Quoting và cấu trúc mảng giúp giữ ranh giới, kể cả đối số rỗng và tên tệp có khoảng trắng.
- **Tùy chọn thuộc giao diện của chương trình.** Shell không tự hiểu `--port`, `--verbose` hay `--` theo cùng cách cho mọi ứng dụng.
- **Môi trường thuộc tiến trình.** Bash dùng `export` để chuyển biến cho tiến trình con; PowerShell dùng `$env:NAME`.
- **`PATH` tìm chương trình, CWD ảnh hưởng đường dẫn tương đối**, và chúng không tự thay thế nhau.
- **Stdout, stderr và mã thoát là kết quả**, không phải danh sách đối số đầu vào.
- **Windows và POSIX có cơ chế tạo tiến trình khác nhau**; kiểm tra giá trị thật khi xử lý đối số rỗng hoặc dấu nháy nhúng.
- **Đối số và môi trường không tự bảo vệ bí mật.** Tránh in token, ghép chuỗi lệnh để thực thi hoặc tin tên chương trình khi chưa xác minh.

Hiểu rõ ba kênh đầu vào giúp bạn xây dựng giao diện CLI rõ ràng, truy tìm lỗi đúng tầng và viết script Bash/PowerShell có thể kiểm chứng khi chuyển giữa terminal, IDE, CI/CD và container.
