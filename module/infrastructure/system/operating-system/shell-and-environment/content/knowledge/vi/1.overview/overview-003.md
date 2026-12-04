# Phân biệt dòng lệnh, chương trình CLI và ngôn ngữ script

Khi một người gõ `git status` vào terminal, gọi `git` từ một tệp `.sh`, hoặc viết một chương trình Python có tham số `--verbose`, cả ba đều liên quan đến môi trường dòng lệnh. Tuy nhiên, **dòng lệnh**, **chương trình CLI** và **ngôn ngữ script** mô tả ba khía cạnh khác nhau. Phân biệt chúng giúp bạn đọc đúng lỗi, chọn đúng công cụ, xử lý đường dẫn và biến môi trường, cũng như tự động hóa công việc an toàn bằng Bash hoặc PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **terminal**, **shell**, **dòng lệnh**, **CLI**, **ngôn ngữ script** và **tệp script**.
- Xác định phần nào trong một lệnh do **shell** phân tích, phần nào do **chương trình CLI** xử lý.
- Dùng script để phối hợp lệnh CLI, biến, điều kiện, vòng lặp, pipeline, luồng vào/ra và mã thoát.
- Nhận diện những điểm khác biệt trọng yếu giữa Bash và PowerShell để tránh sao chép cú pháp sai.

## 2. Ba khái niệm cốt lõi

| Khái niệm | Định nghĩa | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- | --- |
| **Dòng lệnh (command line)** | Dòng văn bản biểu diễn một yêu cầu thực thi: tên lệnh, đối số, có thể kèm cú pháp shell | `git status --short` | **Yêu cầu được nhập ra sao?** |
| **CLI (Command-Line Interface)** | Giao diện để điều khiển một chương trình bằng lệnh, tùy chọn và tham số | CLI của Git, Docker, Python, `curl` | **Chương trình hỗ trợ thao tác gì?** |
| **Ngôn ngữ script (scripting language)** | Ngôn ngữ biểu diễn nhiều thao tác và logic điều khiển: biến, nhánh, vòng lặp, hàm, xử lý lỗi | Bash, PowerShell, Python | **Làm thế nào tự động hóa quy trình?** |

**Ba khái niệm không loại trừ nhau.** Một script có thể tạo và thực thi nhiều dòng lệnh; mỗi dòng lệnh có thể gọi chương trình có CLI. Một CLI có thể được xây dựng bằng Python, Go, C hoặc Rust. Đồng thời, không phải mọi chương trình Python đều có CLI và không phải cứ gõ một lệnh là đã viết script.

### Những thành phần dễ bị gọi nhầm

- **Terminal** (hoặc trình giả lập terminal) là nơi hiển thị đầu ra và nhận thao tác nhập, ví dụ Windows Terminal, GNOME Terminal hoặc Terminal trên macOS. Terminal tự nó không định nghĩa cú pháp `if` của Bash.
- **Shell** là chương trình đọc, phân tích và chạy lệnh, ví dụ Bash, Zsh, PowerShell, `cmd.exe`. Shell thường cũng cung cấp một **ngôn ngữ scripting**.
- **Lệnh nội tại (shell builtin)** là lệnh do chính shell xử lý, ví dụ `cd` của Bash. Không phải mọi lệnh trông như tên chương trình đều là tệp thực thi bên ngoài.
- **Chương trình có CLI** là chương trình cung cấp giao diện dòng lệnh, ví dụ `git`. Nó có thể đồng thời cung cấp giao diện khác, như API hoặc GUI.
- **Script** là tệp hay đoạn văn bản chứa chỉ thị trong một ngôn ngữ script, ví dụ `check.sh`, `report.ps1` hoặc `report.py`.

Mô hình thực thi phổ biến:

~~~mermaid
flowchart TD
    A["Gõ yêu cầu trong terminal"] --> B["Shell đọc và phân tích"]
    H["Tệp script Bash hoặc PowerShell"] --> B
    B --> C{"Loại lệnh?"}
    C -->|Builtin / function| D["Shell tự thực thi"]
    C -->|Chương trình ngoài| E["Khởi chạy tiến trình CLI"]
    D --> F["Kết quả và trạng thái"]
    E --> G["stdout / stderr / exit code"]
    G --> F
~~~

Ứng dụng có thể khởi chạy tiến trình trực tiếp mà **không cần shell**. Trong trường hợp đó, toán tử `|`, chuyển hướng `>` và phép mở rộng biến của shell sẽ không tự hoạt động trừ khi ứng dụng triển khai hoặc yêu cầu shell xử lý chúng.

## 3. Phân tích một dòng lệnh cụ thể

Xét ví dụ Bash:

~~~bash
git -C "$project_dir" status --short > status.txt 2> errors.txt
~~~

| Thành phần | Đơn vị xử lý | Vai trò |
| --- | --- | --- |
| `git` | Shell tìm và khởi chạy chương trình Git | Tên lệnh/chương trình |
| `"$project_dir"` | Shell mở rộng biến, bỏ dấu nháy cú pháp | Đối số là một đường dẫn, kể cả khi có khoảng trắng |
| `-C` | Git | Tùy chọn chọn thư mục làm việc |
| `status`, `--short` | Git | Lệnh con và tùy chọn định dạng |
| `> status.txt` | Shell | Chuyển stdout đến tệp |
| `2> errors.txt` | Shell | Chuyển stderr đến tệp |

**Git không nhận nguyên văn cả chuỗi trên để tự phân tích `>` và dấu nháy.** Shell xử lý những thành phần cú pháp thuộc nó, cấu hình các luồng, sau đó truyền các đối số tương ứng cho Git.

Một dòng lệnh cũng có thể gọi nhiều CLI:

~~~bash
grep -i "error" app.log | sort | uniq -c
~~~

Trong pipeline này, `grep` chọn các dòng khớp, `sort` sắp xếp, `uniq -c` đếm dòng trùng liền kề. Dấu `|` do shell thiết lập để nối **stdout** của tiến trình trước sang **stdin** của tiến trình sau. Bản thân `grep` không biết cách điều khiển toàn bộ pipeline.

Các từ như `status`, `list`, `--short` không phải từ khóa chung của mọi shell. Chúng do **từng CLI** quy định:

~~~bash
git status --short
python -m pip list
docker container ls
~~~

Nhiều công cụ hỗ trợ `--help` hoặc `-h`, nhưng đó là **quy ước**, không phải yêu cầu bắt buộc cho mọi CLI. Muốn biết cú pháp chính xác của một chương trình, phải xem tài liệu hoặc phần trợ giúp của chính chương trình ấy.

## 4. Shell vừa nhận lệnh tương tác vừa thực thi script

Ví dụ hai lệnh tương tác:

~~~bash
pwd
git status --short
~~~

Khi cần kiểm tra đầu vào và lặp lại thao tác, chúng ta đưa logic vào script Bash `check-repo.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir=.
if [[ $# -gt 0 ]]; then
  repo_dir=$1
fi

if ! git -C "$repo_dir" rev-parse --is-inside-work-tree > /dev/null 2>&1; then
  printf 'Khong phai Git repository: %s\n' "$repo_dir" >&2
  exit 2
fi

printf 'Trang thai repo %s:\n' "$repo_dir"
git -C "$repo_dir" status --short
~~~

Thực thi:

~~~bash
bash check-repo.sh "/path/to/my repo"
# Trên Unix-like, sau khi cấp quyền thực thi:
chmod +x check-repo.sh
./check-repo.sh "/path/to/my repo"
~~~

Phân loại những thành phần trong script:

1. `#!/usr/bin/env bash` là *shebang*, được hệ điều hành Unix-like sử dụng khi chạy tệp trực tiếp.
2. `repo_dir`, `$1` và `$#` là **biến và tham số của Bash**.
3. `if`, `[[ ... ]]`, `exit` và `set -euo pipefail` là **cú pháp điều khiển Bash**.
4. `git -C ...` là lời gọi đến **chương trình CLI bên ngoài**.
5. `2>&1`, `> /dev/null`, `>&2` là **chuyển hướng luồng của shell**.
6. `printf` trong Bash thường là **builtin**, mặc dù một số hệ thống cũng có chương trình `printf` riêng.

`set -e` và `pipefail` giúp phát hiện một số lỗi khi script chạy, nhưng có ngoại lệ theo ngữ cảnh Bash; chúng không thay thế kiểm tra kết quả và xử lý lỗi chủ động. Đặc biệt, ở đoạn `if ! git ...`, thất bại của Git được kiểm tra có chủ ý thay vì để script dừng tại chỗ.

Script Bash chỉ chạy đúng khi có **trình thông dịch tương thích Bash**. Đổi đuôi `.sh` sang `.ps1` không chuyển đổi cú pháp thành PowerShell.

## 5. So sánh Bash và PowerShell qua cùng một bài toán

Giả sử cần liệt kê tất cả tệp `.log` trong một thư mục do người dùng cung cấp, kể cả các thư mục con.

### Script Bash

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  printf 'Cach dung: bash list-logs.sh THU_MUC\n' >&2
  exit 2
fi

directory=$1
if [[ ! -d "$directory" ]]; then
  printf 'Thu muc khong ton tai: %s\n' "$directory" >&2
  exit 2
fi

find "$directory" -type f -name '*.log' -print
~~~

Chạy: `bash list-logs.sh "./my logs"`. Dấu nháy kép bảo vệ đường dẫn chứa khoảng trắng; dấu nháy đơn quanh `'*.log'` giữ mẫu cho **find** xử lý thay vì cho shell mở rộng trước.

### Script PowerShell

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Directory
)

if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
    throw "Thu muc khong ton tai: $Directory"
}

Get-ChildItem -LiteralPath $Directory -Filter '*.log' -File -Recurse |
    Select-Object -ExpandProperty FullName
~~~

Lưu nội dung vào `list-logs.ps1`; trong PowerShell có thể gọi:

~~~powershell
./list-logs.ps1 -Directory "./my logs"
~~~

Ở đây `param` định nghĩa **tham số của script**. `Test-Path`, `Get-ChildItem`, `Select-Object` là các **cmdlet** PowerShell. Các cmdlet này nhận tham số đặt tên như `-LiteralPath` và truyền dữ liệu dạng đối tượng trong pipeline. `-LiteralPath` giúp giữ đường dẫn nguyên văn khi tên có ký tự wildcard như `[` và `]`.

| Khía cạnh | Bash | PowerShell |
| --- | --- | --- |
| Mô hình lệnh thường gặp | Chương trình và công cụ xử lý dòng văn bản/byte | Cmdlet truyền đối tượng .NET qua pipeline |
| Khai báo/đọc biến | `dir="logs"`, `"$dir"` | `$dir = "logs"`, `$dir` |
| Đọc biến môi trường PATH | `$PATH` | `$env:PATH` |
| Xem thư mục hiện tại | `pwd` | `Get-Location` |
| Đổi thư mục | `cd "my dir"` | `Set-Location -LiteralPath "my dir"` |
| Rẽ nhánh | `if [[ -d "$dir" ]]; then ... fi` | `if (Test-Path -LiteralPath $dir) { ... }` |
| Vòng lặp | `for x in ...; do ...; done` | `foreach ($x in $items) { ... }` |
| Mã thoát của chương trình ngoài | `$?` là số | `$LASTEXITCODE` là số; `$?` là Boolean |
| Đuôi tệp thường dùng | `.sh` | `.ps1` |

**Lưu ý về pipeline PowerShell:** pipeline **giữa các cmdlet** truyền đối tượng; còn khi gọi chương trình bên ngoài như `git`, dữ liệu qua standard streams vẫn chủ yếu là văn bản/byte. Không nên mặc định tất cả pipeline PowerShell đều mang đối tượng có cấu trúc.

## 6. Ngôn ngữ script không nhất thiết là shell

Python là ngôn ngữ đa mục đích thường được dùng để viết script, nhưng Python **không phải shell** theo nghĩa Bash và PowerShell. Script Python có thể tự xử lý dữ liệu:

~~~python
from pathlib import Path

for path in Path("logs").rglob("*.log"):
    print(path)
~~~

Nó không cần gọi CLI `find`. Python cũng có thể điều khiển một CLI bên ngoài:

~~~python
import subprocess

result = subprocess.run(
    ["git", "status", "--short"],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

`subprocess.run` nhận **danh sách đối số**; ví dụ trên không yêu cầu shell diễn giải toán tử `|` hay dấu nháy. Cách truyền các đối số tách rời giảm lỗi quoting và tránh vô tình ghép dữ liệu vào mã lệnh của shell.

Mặt khác, một script Python cũng có thể **cung cấp CLI riêng**:

~~~python
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--name", required=True)
args = parser.parse_args()

print(f"Xin chao, {args.name}!")
~~~

Chạy `python greet.py --name Lan`: script Python lúc này nhận tham số CLI qua `argparse`. Vì thế, **CLI là giao diện sử dụng**, còn **Python, Bash, PowerShell là ngôn ngữ triển khai logic**.

## 7. Standard streams và mã thoát: điểm nối giữa shell với CLI

Một chương trình thường giao tiếp qua ba luồng chuẩn và một mã trạng thái khi kết thúc:

| Thành phần | Ký hiệu | Chức năng |
| --- | --- | --- |
| Standard input | stdin, descriptor `0` | Dữ liệu đầu vào |
| Standard output | stdout, descriptor `1` | Dữ liệu kết quả thông thường |
| Standard error | stderr, descriptor `2` | Thông báo lỗi/chẩn đoán |
| Exit status | Mã thoát | Cho bên gọi biết kết quả thực thi |

Ví dụ Bash:

~~~bash
git status --short > status.txt 2> errors.txt
code=$?
printf 'Ma thoat Git: %s\n' "$code"
~~~

- `>` chuyển **stdout** đến `status.txt`; `2>` chuyển **stderr** đến `errors.txt`.
- `$?` chứa mã thoát của **lệnh vừa thực thi**: cần lưu ngay vì lệnh tiếp theo sẽ làm giá trị thay đổi.
- Theo quy ước, mã `0` biểu thị thành công, mã khác `0` biểu thị không thành công; ý nghĩa chính xác của từng mã do CLI quy định.

Với PowerShell, khi gọi một **chương trình ngoài**:

~~~powershell
git status --short
$exitCode = $LASTEXITCODE
Write-Output "Ma thoat Git: $exitCode"
~~~

`$LASTEXITCODE` không phải chỉ báo chung cho trạng thái của **cmdlet**. Cmdlet PowerShell có mô hình lỗi kết thúc và không kết thúc; khi cần dừng script vì lỗi cmdlet, sử dụng `-ErrorAction Stop` kết hợp `try/catch` theo nhu cầu.

**Bẫy pipeline Bash:** mặc định mã thoát của pipeline thường lấy từ **lệnh cuối**, khiến lỗi ở giai đoạn trước không luôn được phản ánh. Với Bash, `set -o pipefail` thay đổi quy tắc tính mã thoát pipeline. Nó vẫn không thay thế việc kiểm tra lỗi trong các nhánh điều kiện.

## 8. Quoting và PATH: hiểu shell làm gì

### Dấu nháy trong Bash

~~~bash
name="Lan Nguyen"
printf '%s\n' "$name"
printf '%s\n' '$name'
~~~

Dòng đầu in `Lan Nguyen`; dòng thứ hai in nguyên văn `$name`. Trong Bash, nháy kép cho phép mở rộng biến nhưng bảo vệ khoảng trắng trong giá trị, còn nháy đơn không mở rộng biến.

PowerShell cũng có nháy kép cho phép nội suy chuỗi và nháy đơn cho chuỗi nguyên văn:

~~~powershell
$name = 'Lan Nguyen'
Write-Output "Xin chao $name"
Write-Output 'Xin chao $name'
~~~

Tuy nhiên **cú pháp escape và truyền tham số cho chương trình ngoài khác nhau**. Bash thường dùng dấu gạch chéo ngược `\` để escape ở những ngữ cảnh thích hợp; PowerShell có ký tự escape là dấu backtick. Không sao chép những câu lệnh quoting phức tạp giữa hai shell mà chưa kiểm tra.

### PATH là cơ chế tìm chương trình

Khi gọi `git` bằng tên ngắn, môi trường phải xác định lệnh ấy là builtin, function, alias hay tệp thực thi. **PATH** là biến môi trường chứa các thư mục tìm kiếm chương trình, nhưng quy tắc ưu tiên còn phụ thuộc shell.

~~~bash
# Bash
printf '%s\n' "$PATH"
command -v git
type -a git
~~~

~~~powershell
# PowerShell
$env:PATH
Get-Command git
Get-Command cd
~~~

Khi gặp lỗi kiểu `command not found` hoặc `The term ... is not recognized`, hãy xác minh tên lệnh, đường dẫn đến chương trình, PATH và shell đang dùng. Chỉnh PATH chỉ ảnh hưởng cách tìm chương trình; nó **không** thay đổi ngữ pháp Bash thành PowerShell hay nội dung tùy chọn của Git.

### Quoting không đồng nghĩa với bảo đảm an toàn toàn diện

Ví dụ Bash:

~~~bash
# Đường dẫn có khoảng trắng vẫn được truyền dưới dạng một đối số.
git -C "$repo_dir" status --short

# Ký hiệu -- giúp grep hiểu mẫu bắt đầu bằng '-' là dữ liệu.
grep -n -- "$pattern" "$file"
~~~

Ví dụ PowerShell:

~~~powershell
Get-ChildItem -LiteralPath $directory
& git -C $repoDir status --short
~~~

Tránh ghép đầu vào không tin cậy thành chuỗi lệnh rồi chạy qua `eval`, `bash -c` hoặc `Invoke-Expression`. Một CLI có thể hiểu đối số bắt đầu bằng `-` như tùy chọn dù shell đã truyền nó thành một đối số duy nhất. Với CLI hỗ trợ, dùng `--` để kết thúc phần tùy chọn.

## 9. Cách phân loại khi đọc một lệnh lạ

Khi gặp câu lệnh hoặc file thực thi không quen, hãy kiểm tra theo thứ tự:

1. **Đang ở shell nào?** Bash, PowerShell hay cmd có ngữ pháp khác nhau.
2. **Tên lệnh thuộc loại gì?** Dùng `type -a ten_lenh` (Bash), `Get-Command ten_lenh` (PowerShell) để phân biệt builtin, alias, function, chương trình ngoài.
3. **Đâu là toán tử của shell?** Dấu `|`, `>`, phép mở rộng biến và cách dùng dấu nháy thường được shell xử lý.
4. **Đâu là cú pháp của CLI?** Xem hướng dẫn của chương trình để hiểu tham số, tùy chọn, lệnh con và mã thoát.
5. **Có nhiều bước và điều kiện không?** Khi đó nên viết script có kiểm tra đầu vào và xử lý lỗi thay vì thao tác thủ công lặp đi lặp lại.

| Tình huống | Phân loại | Tại sao? |
| --- | --- | --- |
| Gõ `git log --oneline -3` | Dòng lệnh gọi CLI | Shell gọi Git; Git hiểu tùy chọn |
| Gõ `cd` trong Bash | Dòng lệnh gọi builtin | Bash đổi thư mục của chính phiên shell |
| Dùng vòng lặp `for` gọi Git nhiều lần | Ngôn ngữ script + CLI | Shell lập lịch thao tác, Git thực hiện công việc |
| Viết Python đọc CSV | Script Python | Xử lý dữ liệu không nhất thiết gọi CLI |
| Viết Python dùng `argparse` | Script cung cấp CLI | Chương trình tự quy định tham số cho người gọi |
| Gọi `Get-Process \| Where-Object ...` | Pipeline PowerShell | Cmdlet truyền đối tượng |

## 10. Thực hành củng cố

**Bài A — xác định chủ sở hữu cú pháp.** Cho lệnh Bash:

~~~bash
grep -n -- "$keyword" "$input_file" > matches.txt
~~~

Hãy tìm chương trình CLI, tùy chọn thuộc CLI, phần mở rộng biến và phần chuyển hướng. Đáp án: `grep` là CLI; `-n` và `--` do `grep` hiểu; `"$keyword"` và `"$input_file"` được Bash mở rộng thành đối số; `> matches.txt` do Bash thiết lập chuyển hướng stdout.

**Bài B — nhận diện builtin.** Thử `type -a cd`, `type -a git` trong Bash, rồi `Get-Command cd` và `Get-Command git` trong PowerShell. Quan sát loại lệnh; kết quả có thể phụ thuộc máy và cấu hình. Từ đó giải thích vì sao `cd` có khả năng đổi thư mục của phiên shell đang chạy.

**Bài C — đường dẫn và mã thoát.** Tạo thư mục có khoảng trắng trong tên và chạy script liệt kê log ở mục 5 với đường dẫn được trích dẫn đúng. Thử gọi chương trình CLI với tham số không hợp lệ và lưu mã thoát **ngay sau khi chạy**: dùng `$?` trên Bash hoặc `$LASTEXITCODE` sau chương trình ngoài trên PowerShell. Không giả định mọi chương trình đều dùng mã lỗi `1`.

### Những ngộ nhận phổ biến

- **“Terminal chính là Bash.”** Sai: terminal cung cấp môi trường tương tác; Bash là một shell có thể chạy bên trong đó.
- **“Mọi lệnh trong shell là một chương trình CLI độc lập.”** Sai: còn có builtin, alias và function.
- **“Shell script đồng nghĩa với CLI.”** Sai: script diễn tả logic; CLI là giao diện của chương trình, dù script có thể tự triển khai CLI.
- **“PowerShell là Bash trên Windows.”** Sai: PowerShell có ngữ pháp, cmdlet và pipeline đối tượng riêng.
- **“Đã đặt dấu nháy thì đầu vào nào cũng an toàn.”** Sai: cần xét cả cách shell phân tích và cách CLI hiểu tham số, đặc biệt các giá trị bắt đầu bằng dấu `-`.

## 11. Ghi nhớ

**Terminal** hiển thị và nhận tương tác; **shell** phân tích và thực thi dòng lệnh; **CLI** quyết định các thao tác một chương trình hỗ trợ; **ngôn ngữ script** giúp biểu diễn điều kiện, vòng lặp và tự động hóa. Khi một lệnh thất bại, phân loại lỗi theo **cú pháp shell**, **đối số CLI** hay **logic script** sẽ giúp bạn tìm đúng tài liệu, sửa vấn đề nhanh hơn và chuyển công việc giữa Bash/PowerShell có chủ đích.
