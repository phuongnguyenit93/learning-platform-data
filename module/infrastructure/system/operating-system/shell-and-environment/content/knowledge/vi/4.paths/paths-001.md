# Đường dẫn tuyệt đối và đường dẫn tương đối

Khi làm việc với shell, một lệnh thường cần biết **đọc file ở đâu, ghi kết quả vào thư mục nào, hoặc chạy chương trình nào**. Ta cung cấp vị trí đó bằng *đường dẫn* (*path*). Hai cách biểu diễn phổ biến nhất là **đường dẫn tuyệt đối** (*absolute path*) và **đường dẫn tương đối** (*relative path*).

Khác biệt không chỉ nằm ở dấu `/` hay dấu `\`: đường dẫn tương đối phải được diễn giải từ một **điểm tham chiếu**, thường là *thư mục làm việc hiện tại* (*current working directory – CWD*); đường dẫn tuyệt đối có điểm bắt đầu được xác định bởi quy ước của hệ thống hoặc nhà cung cấp đường dẫn. Hiểu rõ điều này giúp bạn sử dụng `cd`, `pwd`, `PATH`, quoting, script, pipeline và mã thoát đúng cách trên Bash, PowerShell, Linux, macOS và Windows.

## 1. Đường dẫn mô tả vị trí như thế nào?

Giả sử có cây thư mục minh họa trên một hệ thống Unix-like:

~~~text
/home/lan/
├── projects/
│   └── shop/
│       ├── README.md
│       ├── data/
│       │   └── customers.csv
│       ├── scripts/
│       │   └── report.sh
│       └── reports/
└── downloads/
    └── import.csv
~~~

Nếu đang làm việc trong thư mục `/home/lan/projects/shop`, bạn có thể chỉ cùng một file bằng hai cách:

- **Tuyệt đối:** `/home/lan/projects/shop/data/customers.csv`.
- **Tương đối:** `data/customers.csv` hoặc `./data/customers.csv`.

Đường dẫn thứ nhất bắt đầu từ **gốc cây thư mục** `/`. Đường dẫn thứ hai được diễn giải từ **CWD** của tiến trình đang chạy lệnh. Trong ví dụ này, cả hai cùng chỉ đến file `customers.csv`.

Lưu ý: một chuỗi có hình thức đường dẫn **không bảo đảm** file tồn tại, có quyền truy cập, hoặc thực sự là file thay vì thư mục. Để xác minh, cần dùng công cụ kiểm tra và xem kết quả của thao tác.

## 2. Đường dẫn tuyệt đối (absolute path)

Trên Linux và nhiều hệ Unix-like, đường dẫn tuyệt đối thường **bắt đầu bằng `/`**:

~~~text
/etc/hosts
/var/log/app.log
/home/lan/projects/shop/data/customers.csv
~~~

Dấu `/` đầu tiên là **thư mục gốc** (*root directory*). Một đường dẫn tuyệt đối không cần dựa vào CWD để tìm vị trí trong cùng không gian tên filesystem; vì vậy, thay đổi CWD bằng `cd` không làm thay đổi ý nghĩa của đường dẫn đó.

Ví dụ trong Bash:

~~~bash
# Hai lệnh dưới đây cùng tham chiếu tới /etc/hosts,
# bất kể đang ở thư mục làm việc nào (trên hệ thống có file này).
cat /etc/hosts
cd /tmp
cat /etc/hosts
~~~

**Tuyệt đối không có nghĩa là bất biến giữa các máy.** `/home/lan/...` có thể chỉ tồn tại trên máy của Lan; container, WSL hoặc máy chủ SSH có cây thư mục khác. Đường dẫn tuyệt đối cũng có thể đi qua symbolic link, mount point hoặc volume được thay đổi; khái niệm “tuyệt đối” chỉ nói về điểm bắt đầu khi phân giải đường dẫn.

### Đường dẫn tuyệt đối trên Windows

Trên Windows, đường dẫn filesystem tuyệt đối thường có **ký tự ổ đĩa và dấu phân cách gốc**:

~~~text
C:\Users\Lan\Documents\report.txt
D:\work\project\data.csv
~~~

Một đường dẫn mạng có thể dùng dạng **UNC** (*Universal Naming Convention*):

~~~text
\\fileserver\shared\reports\2026.csv
~~~

Đây là những dạng đường dẫn có điểm bắt đầu đầy đủ. Windows có nhiều quy tắc về drive, UNC và đường dẫn thiết bị; không nên lấy mẫu `/home/...` của Linux rồi thay dấu `/` bằng `\` một cách máy móc.

Trong PowerShell, bạn cũng có thể làm việc với **PSDrive/provider** như filesystem, registry hoặc certificate store. Vì vậy, một đường dẫn PowerShell có thể tham chiếu tới **mục trong provider**, không chỉ tới file vật lý. Bài này tập trung vào **đường dẫn filesystem**; khi thao tác với provider khác cần áp dụng quy tắc tương ứng.

## 3. Đường dẫn tương đối (relative path)

Đường dẫn tương đối không xác định toàn bộ vị trí từ gốc; nó cần **thư mục cơ sở** để phân giải. Với đa số lệnh filesystem trong shell, cơ sở đó là **CWD của process thực thi lệnh**.

Giả sử Bash hiện ở `/home/lan/projects/shop`:

~~~bash
pwd
# /home/lan/projects/shop

cat data/customers.csv
cat ./data/customers.csv
cat ../shop/data/customers.csv
~~~

Trong cây thư mục ví dụ, cả ba lệnh `cat` tham chiếu tới cùng file. Nếu đổi CWD:

~~~bash
cd /home/lan
cat data/customers.csv
~~~

Lệnh cuối giờ tìm `/home/lan/data/customers.csv`, **không phải** `/home/lan/projects/shop/data/customers.csv`. Nếu file mới không tồn tại, `cat` sẽ báo lỗi và trả mã thoát khác 0.

### Dấu chấm `.` và hai dấu chấm `..`

| Ký hiệu | Ý nghĩa trong đường dẫn | Ví dụ với CWD `/home/lan/projects/shop` |
| --- | --- | --- |
| `.` | Thư mục hiện tại | `./README.md` → `/home/lan/projects/shop/README.md` |
| `..` | Thư mục cha | `../shop/README.md` → cùng file `README.md` |
| `./data` | Thư mục `data` dưới CWD | `/home/lan/projects/shop/data` |
| `../..` | Đi lên hai cấp | `/home/lan` |
| `../../downloads/import.csv` | Đi lên hai cấp rồi vào `downloads` | `/home/lan/downloads/import.csv` |

`.` và `..` là **thành phần đường dẫn**, không phải lệnh dành riêng cho Bash. Trong shell, `cd ..` là thao tác chuyển CWD lên thư mục cha; `./report.sh` lại là một đường dẫn tương đối chỉ chương trình ở thư mục hiện tại.

Chú ý: `..` được hệ điều hành phân giải theo thực tế filesystem và có thể bị ảnh hưởng bởi symbolic link, chính sách shell và trạng thái đường dẫn. Khi cần biết vị trí vật lý, dùng công cụ kiểm tra thay vì chỉ ghép và bỏ các đoạn `..` bằng chuỗi.

## 4. CWD: điểm mấu chốt của đường dẫn tương đối

Mỗi process thường có trạng thái thư mục làm việc riêng. Khi shell chạy một chương trình, chương trình đó thường **kế thừa CWD tại thời điểm được khởi chạy**. Thay đổi CWD ở một shell **không tự chuyển** CWD của tab shell khác đã mở.

Trong Bash:

~~~bash
pwd           # Xem CWD hiện tại.
cd /tmp       # Chuyển CWD của shell hiện tại.
pwd           # Thường in /tmp.
cd -          # Quay lại thư mục trước đó nếu OLDPWD đã được thiết lập.
~~~

Trong PowerShell:

~~~powershell
Get-Location
Set-Location -Path $HOME
Get-Location

# Có thể dùng alias pwd và cd, nhưng tên đầy đủ rõ ràng hơn trong script.
~~~

Trên các hệ dùng PowerShell provider, `Get-Location` là vị trí làm việc của PowerShell trong provider hiện tại. Khi chương trình native cần thư mục filesystem, cần lưu ý tương tác giữa PowerShell location và thư mục làm việc cấp process.

### Ví dụ: mở cùng lệnh tại hai nơi

Giả sử có file `data/customers.csv` ở bên trong project:

~~~bash
# Tab A
cd /home/lan/projects/shop
cat data/customers.csv

# Tab B (một shell khác)
cd /home/lan
cat data/customers.csv
~~~

Tab A có thể thành công, tab B có thể thất bại. **Câu lệnh giống nhau nhưng CWD khác nhau**, nên đường dẫn tương đối chỉ tới vị trí khác. Điều này giải thích nhiều lỗi kiểu “lệnh chạy ở terminal của tôi nhưng thất bại trong IDE hoặc CI”.

## 5. So sánh đường dẫn tuyệt đối và tương đối

| Tiêu chí | Tuyệt đối | Tương đối |
| --- | --- | --- |
| Điểm bắt đầu | Gốc filesystem, ổ đĩa/UNC hoặc gốc theo quy ước phù hợp | Thư mục cơ sở, thường là CWD |
| Phụ thuộc CWD | Không, trong cùng namespace filesystem | Có |
| Tính ngắn gọn | Có thể dài và gắn với môi trường | Thường ngắn khi thao tác trong project |
| Tái sử dụng giữa máy | Có thể kém nếu chứa tên user, mount point hoặc drive cụ thể | Tốt hơn khi neo vào vị trí project được xác định |
| Khả năng dự đoán | Dễ biết đích hơn nếu môi trường rõ ràng | Cần kiểm soát CWD trước khi chạy |
| Trường hợp hợp lý | Cấu hình đường dẫn hệ thống xác định, log, path đã được giải quyết | Script và tài liệu gắn với project, điều hướng file lân cận |

Không có lựa chọn nào luôn tốt hơn. Một script có thể dùng **đường dẫn tương đối trong project** nhưng chuyển nó thành đường dẫn tuyệt đối **từ thư mục gốc project đã xác định** trước khi gọi chương trình. Cách này vừa dễ di chuyển project, vừa tránh phụ thuộc vào nơi người dùng tình cờ đang đứng.

## 6. Bash: `~`, biến `HOME` và các dấu phân cách

Trong Bash, ký hiệu `~` ở đầu một từ không được quote có thể được shell mở rộng thành thư mục home người dùng:

~~~bash
cd ~
printf 'Home: %s\n' "$HOME"
cd ~/projects
~~~

`~` **không phải ký tự gốc filesystem**. Nó là cú pháp *tilde expansion* của shell. Chẳng hạn:

~~~bash
printf '%s\n' ~
printf '%s\n' "~"
~~~

Dòng đầu có thể in `/home/lan`, còn dòng thứ hai in ký tự `~` do đã quote, không xảy ra tilde expansion. Khi viết script, `"$HOME/projects"` thường biểu đạt rõ việc lấy thư mục home từ biến môi trường, với điều kiện `HOME` được đặt chính xác.

Một điểm cần phân biệt:

~~~bash
# Bash không coi dấu gạch chéo ngược là phân cách đường dẫn Unix.
cd ./data

# Backslash trong cú pháp Bash còn có vai trò escape ký tự tiếp theo.
# Vì thế không thể mặc định dùng ".\data" như trong PowerShell Windows.
~~~

Trên Unix-like, `/` là dấu phân cách đường dẫn. Dấu `\` có thể là một ký tự hợp lệ trong tên file, nhưng khi gõ lệnh shell không quote nó thường đóng vai trò escape.

## 7. Windows: ổ đĩa, đường dẫn theo ổ và UNC

Trên Windows, có những chuỗi **trông như tuyệt đối** nhưng vẫn cần ngữ cảnh để phân giải:

| Ví dụ | Loại | Ý nghĩa |
| --- | --- | --- |
| `C:\work\file.txt` | Tuyệt đối theo drive | Từ gốc ổ C |
| `D:\data\input.csv` | Tuyệt đối theo drive | Từ gốc ổ D |
| `\\server\share\file.txt` | UNC tuyệt đối | File trong network share |
| `.\data\input.csv` | Tương đối | Dưới thư mục làm việc hiện tại |
| `..\logs\app.log` | Tương đối | Đi lên thư mục cha rồi vào `logs` |
| `data\input.csv` | Tương đối | Dưới CWD |
| `C:work\file.txt` | **Drive-relative** trong ngữ nghĩa Win32 | Tương đối với thư mục hiện tại của ổ C, không đồng nghĩa `C:\work\file.txt` |
| `\work\file.txt` | **Rooted** theo drive hiện tại | Có gốc của drive nhưng thiếu tên drive; không luôn là đường dẫn hoàn toàn định danh |

PowerShell có thêm ngữ nghĩa **PSDrive**. Cách phân giải một chuỗi như `C:work` phụ thuộc ngữ cảnh PowerShell/provider và không nên được dùng khi bạn cần đường dẫn filesystem tuyệt đối chắc chắn. Đối với script chạy đa môi trường, ưu tiên nhận đường dẫn rõ ràng, xác nhận provider/drive và dựng path bằng công cụ thích hợp.

Ví dụ PowerShell:

~~~powershell
# Kiểm tra CWD.
Get-Location

# Tạo một đường dẫn con bằng cách ghép thành phần.
$inputPath = Join-Path -Path (Get-Location).Path -ChildPath 'data\input.csv'

# Chỉ thao tác khi file thực sự tồn tại.
if (Test-Path -LiteralPath $inputPath -PathType Leaf) {
    Get-Content -LiteralPath $inputPath
} else {
    Write-Error "Không thấy file: $inputPath"
}
~~~

`Join-Path` kết hợp thành phần theo quy tắc của provider. `-LiteralPath` khiến ký tự như `[` hoặc `]` trong tên được hiểu là ký tự thực, thay vì wildcard pattern.

Windows và PowerShell thường chấp nhận `/` ở nhiều tình huống filesystem, nhưng cách xử lý của từng chương trình native có thể khác. Hãy dùng dạng đường dẫn được hỗ trợ bởi **chính công cụ nhận tham số**, nhất là khi chuyển qua WSL, Git Bash hoặc container.

## 8. Đường dẫn tới script khác với CWD khi chạy script

Một lỗi rất thường gặp là giả định rằng chạy `/somewhere/run.sh` sẽ tự khiến CWD đổi thành thư mục chứa `run.sh`. **Điều đó không đúng trong trường hợp thông thường.**

Giả sử:

~~~text
/home/lan/projects/shop/
├── scripts/
│   └── report.sh
└── data/
    └── customers.csv
~~~

Nội dung giả định của `scripts/report.sh`:

~~~bash
#!/usr/bin/env bash
cat data/customers.csv
~~~

Nếu từ project root chạy:

~~~bash
cd /home/lan/projects/shop
bash scripts/report.sh
~~~

Thì `data/customers.csv` được tìm từ project root và có thể chạy được. Nhưng nếu từ thư mục khác gọi bằng đường dẫn tuyệt đối:

~~~bash
cd /tmp
bash /home/lan/projects/shop/scripts/report.sh
~~~

Shell con chạy script **kế thừa CWD là `/tmp`**; do đó `cat` tìm `/tmp/data/customers.csv`. Dùng đường dẫn tuyệt đối để **gọi script** không tự sửa những đường dẫn tương đối **bên trong script**.

### Hai chiến lược đúng

**Chiến lược A — Định nghĩa rõ CWD bắt buộc.** Ví dụ một công cụ build cần được gọi từ root project. Script phải kiểm tra điều kiện trước khi thao tác:

~~~bash
#!/usr/bin/env bash

if [ ! -f ./data/customers.csv ]; then
    printf 'Hãy chạy script từ thư mục gốc project.\n' >&2
    exit 2
fi

# Các lệnh còn lại có thể dùng đường dẫn tương đối với project root.
~~~

**Chiến lược B — Xác định đường dẫn theo vị trí script** khi script cần chạy từ bất cứ CWD nào. Trong Bash, có thể dùng `BASH_SOURCE` để tìm thư mục chứa file script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Bash-specific: lấy thư mục của file script rồi chuyển thành đường dẫn
# tuyệt đối vật lý; script_dir được tính trong subshell nên không đổi CWD
# của shell thực thi.
script_dir=$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
)

# Từ scripts/ đi lên một cấp để tới project root.
project_root=$(cd -- "$script_dir/.." && pwd -P)
input_file="$project_root/data/customers.csv"

if [ ! -f "$input_file" ]; then
    printf 'Thiếu file đầu vào: %s\n' "$input_file" >&2
    exit 2
fi

cat -- "$input_file"
~~~

Ví dụ này dùng **Bash**, không phải POSIX `sh`; công cụ `dirname` và `cat` phải có sẵn. Nếu chính file script là symbolic link, `BASH_SOURCE[0]` nói về đường dẫn dùng để tham chiếu script chứ chưa chắc là đường dẫn file đích; khi cần giải quyết symlink phức tạp phải có chiến lược riêng. Cách này giả định `dirname` trả về đường dẫn có thể truy cập từ CWD lúc bắt đầu, đồng thời cấu trúc project tương ứng với ví dụ.

Trong PowerShell script, biến tự động `$PSScriptRoot` thường là thư mục chứa script đang chạy và thích hợp để dựng file kèm theo script:

~~~powershell
# Trong script .ps1.
$projectRoot = Split-Path -Parent $PSScriptRoot
$inputFile = Join-Path -Path $projectRoot -ChildPath 'data\customers.csv'

if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) {
    throw "Thiếu file đầu vào: $inputFile"
}

Get-Content -LiteralPath $inputFile
~~~

`$PSScriptRoot` có ý nghĩa trong ngữ cảnh script/module, khác với gõ từng dòng ngay tại prompt tương tác. Trong PowerShell tương tác, `Get-Location` là cách trực tiếp hơn để hỏi CWD. Trên mọi nền tảng, đường dẫn tới file script và CWD là **hai nguồn thông tin độc lập** cần chọn đúng theo yêu cầu.

## 9. Quoting: giữ nguyên một đường dẫn có khoảng trắng

Shell phân tích cú pháp **trước khi chương trình nhận tham số**. Một đường dẫn có dấu cách, tab hoặc ký tự đặc biệt cần được truyền thành **một đối số**.

Trong Bash, giả sử thư mục tên `Dữ liệu khách hàng`:

~~~bash
# Đúng: quote cả chuỗi chứa khoảng trắng.
cat "./Dữ liệu khách hàng/khach hang.csv"

# Đúng: quote biến khi chuyển cho chương trình.
input_file="./Dữ liệu khách hàng/khach hang.csv"
cat -- "$input_file"
~~~

Nếu viết:

~~~bash
# Sai khi biến có khoảng trắng hoặc ký tự glob.
cat $input_file
~~~

Bash có thể *word splitting* và *pathname expansion*, khiến `cat` nhận nhiều đối số không mong muốn.

Trong PowerShell:

~~~powershell
$inputFile = '.\Dữ liệu khách hàng\khach hang.csv'
Get-Content -LiteralPath $inputFile
~~~

Khác biệt cần nhớ:

- Trong Bash, `"..."` vẫn cho phép nhiều loại mở rộng như `$variable`; `'...'` giữ nội dung literal (không mở rộng biến).
- Trong PowerShell, `"..."` cho phép nội suy `$variable`; `'...'` giữ chuỗi literal. PowerShell có quy tắc escape riêng với backtick.
- Quoting **không xác nhận file tồn tại** hay người dùng có quyền truy cập.
- Một số lệnh native diễn giải đối số bắt đầu bằng `-` thành option. Khi công cụ hỗ trợ, dùng `--` để tách option khỏi giá trị đường dẫn.

Ví dụ Bash:

~~~bash
# Không để file tên -report.txt bị hiểu nhầm thành option.
cat -- "./-report.txt"
~~~

Tránh ghép giá trị không tin cậy rồi gọi `eval` hoặc `sh -c`: đó là nguy cơ thực thi cú pháp shell ngoài dự kiến. Với đường dẫn từ người dùng, hãy truyền nó qua đối số được quote, kiểm tra quyền và phạm vi thao tác.

## 10. `PATH` không phải “đường dẫn đến file” của bạn

Cần phân biệt:

- **Path (đường dẫn):** chuỗi mô tả vị trí file/thư mục, ví dụ `./scripts/report.sh`.
- **`PATH` (biến môi trường):** danh sách thư mục mà shell hoặc cơ chế tra cứu lệnh sử dụng để tìm **tên chương trình** khi người dùng không cung cấp đường dẫn cụ thể.

Trong Bash:

~~~bash
printf '%s\n' "$PATH"
command -v python3
~~~

Với nhiều shell Unix-like, các thư mục trong `PATH` được phân cách bằng dấu **`:`**; trên Windows thường bằng dấu **`;`**. Quy tắc tra cứu còn phụ thuộc shell, builtin, function, alias, hash cache và môi trường.

So sánh:

~~~bash
./scripts/report.sh    # Chạy file ở đường dẫn tương đối chỉ rõ.
scripts/report.sh      # Cũng chứa dấu / nên shell coi là đường dẫn.
report.sh              # Tên lệnh trần: phụ thuộc PATH và tra cứu lệnh.
~~~

Cả hai dạng có dấu `/` đều chỉ địa chỉ dựa theo CWD, không tự tìm trong `PATH`. Dòng đầu còn thể hiện rõ chủ đích “file nằm dưới thư mục hiện tại”. Trên Linux/macOS, khi trực tiếp chạy script như chương trình, cần quyền thực thi và định dạng/shebang thích hợp; `bash scripts/report.sh` là trường hợp khác vì gọi trình thông dịch để đọc file.

Trong PowerShell:

~~~powershell
Get-Command git
$env:PATH

# Nếu muốn chạy script trong thư mục hiện tại, chỉ rõ đường dẫn.
.\build.ps1
~~~

PowerShell thường yêu cầu chỉ rõ `.\` khi gọi một chương trình trong thư mục hiện tại nếu thư mục ấy không nằm trong `PATH`; điều này giúp tránh vô tình chạy chương trình không dự định.

Sửa `PATH` không sửa vị trí của file đang có, mà thay đổi **những nơi shell tìm chương trình**. Thay đổi `PATH` trong một tab cũng không tự cập nhật tab khác đang chạy.

## 11. Chuẩn hóa và kiểm tra đường dẫn

Có ít nhất ba yêu cầu khác nhau:

1. **Ghép đường dẫn:** tạo chuỗi từ thư mục cơ sở và tên file.
2. **Chuyển sang dạng đầy đủ:** tìm đường dẫn tuyệt đối theo một điểm tham chiếu.
3. **Xác minh đích:** kiểm tra file/thư mục có tồn tại, loại đối tượng, quyền và symbolic link.

Không nên coi ba việc trên là một.

### Bash/Unix-like

~~~bash
# Xem đường dẫn CWD theo cách shell duy trì.
pwd

# Hỏi đường dẫn vật lý của CWD (giải quyết các thành phần symlink của CWD).
pwd -P

# Kiểm tra file.
if [ -f "./data/customers.csv" ]; then
    printf 'File tồn tại và là regular file.\n'
fi

# Kiểm tra thư mục.
if [ -d "./reports" ]; then
    printf 'Thư mục reports tồn tại.\n'
fi
~~~

Một số môi trường có tiện ích `realpath`:

~~~bash
realpath ./data/customers.csv
~~~

Tuy nhiên, `realpath` không có mặt và không có cùng tập option ở mọi hệ thống; chính sách đối với file không tồn tại cũng tùy phiên bản. `readlink -f` là một lựa chọn phổ biến ở GNU/Linux nhưng **không mặc định tương đương trên macOS/BSD**. Nếu yêu cầu đa nền tảng, hãy kiểm tra công cụ sẵn có hoặc dùng thư viện đường dẫn của ngôn ngữ lập trình.

### PowerShell

~~~powershell
# Tạo đường dẫn theo provider.
$target = Join-Path -Path (Get-Location).Path -ChildPath 'data\customers.csv'

# Kiểm tra file tồn tại.
Test-Path -LiteralPath $target -PathType Leaf

# Chuyển thành đường dẫn đầy đủ trong provider đối với mục tồn tại.
Resolve-Path -LiteralPath $target
~~~

`Resolve-Path` thông thường yêu cầu mục tồn tại và trả về đối tượng path tương ứng; không nên dùng nó như lời hứa rằng bất kỳ chuỗi đường dẫn nào cũng hợp lệ hoặc mọi symbolic link đã được giải quyết giống nhau trên các provider.

Khi một ứng dụng cần tạo file **chưa tồn tại**, hãy dựng đường dẫn dựa trên thư mục cha đã kiểm tra. Trên .NET có API `System.IO.Path` phục vụ đường dẫn filesystem, nhưng phải chú ý đường dẫn tương đối theo drive, working directory, quyền và quy tắc nền tảng.

### “Tuyệt đối” không loại bỏ rủi ro

Một path trông tuyệt đối vẫn có thể chứa symlink trỏ ra ngoài thư mục dự định. Nếu bạn kiểm tra một đường dẫn rồi mới thao tác, file/symlink có thể thay đổi giữa hai thời điểm (*time-of-check to time-of-use*, TOCTOU). Đối với tác vụ bảo mật cao, cần cơ chế truy cập filesystem và kiểm soát quyền phù hợp, không chỉ dựa vào kiểm tra chuỗi `..`.

## 12. Đường dẫn và luồng vào/ra trong pipeline

Chuyển hướng vào/ra cũng sử dụng đường dẫn:

~~~bash
# Đọc file bằng đường dẫn tương đối.
sort < "./data/names.txt" > "./reports/names-sorted.txt"

# Ghi lỗi ra một file trong thư mục logs.
some_command 2> "./logs/command.err"
~~~

Đường dẫn sau các toán tử `<`, `>` và `2>` được diễn giải dựa vào **CWD của shell thực hiện chuyển hướng**. Thư mục cha phải tồn tại và quyền truy cập phải cho phép thao tác. Toán tử `>` thường tạo mới hoặc **ghi đè nội dung** file đích; hãy thận trọng với path nhận từ bên ngoài.

Khi một lệnh kết hợp nhiều bước:

~~~bash
# Các đường dẫn được dùng ở mỗi bước đều dựa vào CWD tương ứng.
cd /home/lan/projects/shop &&
mkdir -p reports &&
grep -n 'ERROR' ./logs/app.log > ./reports/errors.txt
~~~

Vì `cd` xảy ra trước, các đường dẫn `./logs/...` và `./reports/...` được diễn giải từ project root. `&&` khiến lệnh kế tiếp chỉ chạy nếu lệnh trước trả trạng thái thành công; nhưng `grep` trả `1` khi không có dòng khớp (không nhất thiết là lỗi đọc file). Khi automation quan trọng, cần xác định trường hợp “không có dữ liệu” là kết quả hợp lệ hay thất bại nghiệp vụ.

PowerShell cũng dùng đường dẫn trong pipeline và chuyển hướng, nhưng cmdlet có tham số `-Path` (có thể hỗ trợ wildcard) và `-LiteralPath` (xử lý tên nguyên văn). Với dữ liệu người dùng có ký tự `[`, `]` hoặc `*`, nên ưu tiên `-LiteralPath` khi cmdlet hỗ trợ.

## 13. Đường dẫn trong Docker, WSL, SSH và CI

Một đường dẫn chỉ có ý nghĩa **trong filesystem namespace của môi trường đang xử lý nó**.

| Môi trường | Ví dụ đường dẫn | Điều cần kiểm tra |
| --- | --- | --- |
| Linux/macOS shell | `/home/lan/project/data.csv` | Home, mount, phân quyền, symlink |
| Windows PowerShell | `C:\Users\Lan\project\data.csv` | Drive, UNC, provider, quyền |
| WSL | `/home/lan/project` hoặc mount Windows như `/mnt/c/...` | Distro, cách mount drive, khác biệt newline/quyền |
| Docker/container | `/app/data.csv` | File đã copy/mount vào container chưa |
| SSH remote | `/srv/app/logs/app.log` | Đây là đường dẫn **trên máy từ xa** |
| CI runner | `./reports/output.txt` | Working directory của job và bước chạy |

Ví dụ:

~~~bash
# Trên máy cục bộ: đây là đường dẫn tương đối ở local.
cat ./config/app.yml

# Lệnh bên trong SSH diễn ra trên server, với CWD được server thiết lập.
ssh learner@server.example.com 'cat ./config/app.yml'
~~~

Hai chuỗi `./config/app.yml` nhìn giống nhau nhưng được diễn giải trên **hai máy và hai CWD khác nhau**. Nếu cần file từ local, phải truyền dữ liệu hoặc sao chép file bằng công cụ phù hợp; không thể giả định path local tồn tại trên remote.

Trong container, `/app/data.csv` là đường dẫn tuyệt đối **bên trong container**, không nhất thiết trùng `/app/data.csv` của host. Với CI, bước chạy có thể thay CWD (ví dụ thông qua thuộc tính `working-directory` hoặc lệnh `cd`), làm mọi relative path phía sau đổi nghĩa.

## 14. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `No such file or directory` | Relative path trỏ từ CWD khác dự kiến; file chưa tồn tại | In `pwd` / `Get-Location`, kiểm tra path và file |
| “Chạy ở terminal được, CI lỗi” | CWD, mount, user hoặc shell khác | Định nghĩa CWD rõ; dùng project root/biến cấu hình |
| `Permission denied` | File không có quyền đọc/chạy/ghi hoặc đường dẫn đi qua thư mục không có quyền | Kiểm tra quyền tại file và thư mục cha |
| File có khoảng trắng bị tách thành nhiều tham số | Không quote biến/đường dẫn trong Bash | Dùng `"$file"`; truyền đối số trực tiếp |
| PowerShell hiểu tên file có dấu ngoặc như pattern | `-Path` diễn giải wildcard | Dùng `-LiteralPath` |
| `script.sh: command not found` | Tên trần không có trong `PATH` | Chạy `./script.sh` hoặc cấu hình `PATH` đúng |
| File đích bị tạo nhầm tại thư mục khác | Chuyển hướng `>` dựa vào CWD | Dùng output path xác định rõ, kiểm tra thư mục cha |
| Đường dẫn Windows đưa vào Bash/WSL không chạy | Khác cú pháp path và namespace | Chuyển bằng cơ chế phù hợp từng môi trường |
| `Resolve-Path` báo không tìm thấy file | Mục chưa tồn tại hoặc provider không truy cập được | Dựng đường dẫn từ cha hợp lệ; kiểm tra quyền và tồn tại |
| Script chạy từ nơi khác báo thiếu data | Script giả định CWD = thư mục của script | Quy định working directory hoặc neo path theo script/project root |

Để chẩn đoán, hãy làm theo thứ tự: **(1) đang ở môi trường nào → (2) CWD là gì → (3) shell/parser có giữ nguyên chuỗi đường dẫn không → (4) đường dẫn cuối cùng trỏ tới đâu → (5) file, quyền và mã thoát có đúng không**.

## 15. Bài tập thực hành

### Bài 1 — Cùng file, hai cách viết

Giả sử CWD là `/home/lan/projects/shop` và cây thư mục như mục 1. Viết đường dẫn tuyệt đối và tương đối tới `downloads/import.csv`.

**Gợi ý đáp án:**

- Tuyệt đối: `/home/lan/downloads/import.csv`.
- Tương đối: `../../downloads/import.csv`.

Đi từ `shop` lên `projects` rồi lên `lan`, sau đó vào `downloads`.

### Bài 2 — Thay đổi CWD

Dự đoán file nào được mở:

~~~bash
cd /home/lan/projects/shop/scripts
cat ../data/customers.csv

cd /home/lan
cat projects/shop/data/customers.csv
~~~

**Kỳ vọng:** trong cấu trúc minh họa, cả hai lần `cat` đều mở `/home/lan/projects/shop/data/customers.csv`. Sau mỗi lệnh `cd`, điểm tham chiếu đã đổi; cú pháp tương đối cần thay theo.

### Bài 3 — Debug script chạy từ nơi khác

Một file `scripts/report.sh` đọc `data/customers.csv` nhưng chỉ chạy khi đứng tại project root. Hãy giải thích lỗi và đề xuất hai cách sửa.

**Định hướng:** (1) kiểm tra và yêu cầu người dùng chạy từ root project; hoặc (2) tính project root dựa trên vị trí file script, sau đó dựng đường dẫn tuyệt đối cho file dữ liệu. Hai cách phục vụ những hợp đồng chạy khác nhau.

### Bài 4 — Bash hay PowerShell?

Viết lệnh kiểm tra file tên `quarter [final].csv` trong thư mục `reports`:

~~~bash
# Bash: quote path có khoảng trắng và ký tự đặc biệt.
test -f './reports/quarter [final].csv'
~~~

~~~powershell
# PowerShell: dùng LiteralPath để tránh wildcard interpretation.
Test-Path -LiteralPath '.\reports\quarter [final].csv' -PathType Leaf
~~~

**Kỳ vọng:** cả hai kiểm tra theo tên file nguyên văn, không tách đối số vì dấu cách hay coi dấu ngoặc vuông là wildcard pattern.

### Bài 5 — Nhận diện dạng đường dẫn Windows

Phân loại: `C:\data\file.txt`, `C:data\file.txt`, `\data\file.txt`, `.\data\file.txt`, `\\server\share\file.txt`.

**Đáp án định hướng:** lần lượt là tuyệt đối theo drive, drive-relative, root-relative theo drive, tương đối theo CWD, và UNC tuyệt đối. Nếu ứng dụng cần path chắc chắn, hãy tránh nhầm `C:foo` với `C:\foo`.

### Bài 6 — Câu hỏi tự kiểm tra

1. Một đường dẫn có dạng `/var/log/app.log` có còn phụ thuộc vào `cd` không? **Không**, trong cùng filesystem namespace.
2. Vì sao `./run.sh` và `run.sh` có thể khác nhau? **Dạng thứ nhất chỉ file trong CWD; dạng thứ hai thường được tra cứu qua `PATH`**.
3. Tab A và tab B có thể cùng chạy `cat data/a.csv` mà nhận kết quả khác nhau không? **Có**, nếu CWD hoặc filesystem khác nhau.
4. Vì sao `~/project` không phải “đường dẫn tuyệt đối nguyên văn”? **Vì dấu `~` cần được shell mở rộng theo ngữ cảnh home**.
5. Dùng đường dẫn tuyệt đối có loại bỏ mọi lỗi chưa? **Không**; vẫn cần kiểm tra tồn tại, quyền, mount, symlink, môi trường và trạng thái lệnh.

## 16. Ghi nhớ

**Đường dẫn tuyệt đối** xác định vị trí từ gốc theo quy ước của môi trường và **không phụ thuộc CWD**. **Đường dẫn tương đối** phải được phân giải từ một thư mục cơ sở, thường là **CWD của process đang chạy**. Các thành phần `.` và `..` giúp điều hướng tương đối; dấu `~` là cú pháp home expansion của một số shell; `PATH` lại là biến dùng để tìm lệnh, không phải một đường dẫn file duy nhất.

Khi viết script và tự động hóa, hãy xác định **nơi chương trình sẽ được chạy**, chọn **điểm neo đường dẫn** ổn định (CWD được quy định, project root hoặc vị trí script), **quote đúng theo Bash/PowerShell**, kiểm tra file và quyền, rồi xử lý mã thoát rõ ràng. Nắm những quy tắc đó sẽ giúp lệnh chạy dự đoán được cả trong terminal tương tác, CI, WSL, container và SSH.
