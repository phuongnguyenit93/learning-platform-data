# Shell tương tác và shell dùng cho tự động hóa

## 1. Vì sao cần phân biệt hai cách sử dụng shell?

**Shell** là chương trình nhận lệnh, phân tích cú pháp và yêu cầu hệ điều hành chạy lệnh. Khi mở một cửa sổ Terminal để thử lệnh, người dùng thường làm việc với **shell tương tác** (*interactive shell*). Khi một công việc được chạy bởi lịch biểu, pipeline CI/CD hoặc một script đã chuẩn bị sẵn, shell thường hoạt động ở chế độ **không tương tác** (*non-interactive shell*).

Trong phạm vi học về môi trường dòng lệnh, việc phân biệt này giúp chúng ta hiểu vì sao cùng một lệnh có thể chạy tốt khi gõ tay nhưng thất bại khi đưa vào script: biến môi trường khác nhau, thư mục làm việc khác nhau, cấu hình khởi động không được nạp, chương trình yêu cầu nhập từ bàn phím hoặc lỗi không được báo về đúng mã thoát.

Sau bài này, bạn có thể:

- Phân biệt shell, terminal, phiên tương tác và tiến trình chạy script.
- Giải thích hai thuộc tính độc lập của Bash: **interactive/non-interactive** và **login/non-login**.
- Xác định nguồn cấu hình, thư mục làm việc, biến môi trường và PATH mà một script thực sự nhận được.
- Viết và gọi script Bash hoặc PowerShell theo cách có đầu vào, đầu ra, mã thoát và lỗi rõ ràng.
- Nhận diện các lỗi thường gặp khi chuyển một thao tác thủ công thành công việc tự động.

## 2. Shell tương tác là gì?

Một phiên shell tương tác được thiết kế để trao đổi trực tiếp với người dùng. Nó thường hiển thị dấu nhắc lệnh (*prompt*), hỗ trợ lịch sử lệnh, tự động hoàn thành, chỉnh sửa dòng lệnh và các tiện ích riêng của phiên làm việc.

Ví dụ trong Bash:

~~~bash
pwd
cd ~/projects
ls -la
history
~~~

Ví dụ trong PowerShell:

~~~powershell
Get-Location
Set-Location ~/projects
Get-ChildItem -Force
Get-History
~~~

Người sử dụng quan sát kết quả, sửa lệnh rồi chạy lại. Đây là mô hình phù hợp để khám phá hệ thống, kiểm tra đường dẫn, chẩn đoán sự cố và thử nhanh một thao tác.

**Terminal không phải shell.** Terminal hoặc terminal emulator cung cấp giao diện nhập/xuất và có thể cấp một thiết bị đầu cuối (*TTY*). Bash, Zsh hay PowerShell là các chương trình thông dịch lệnh chạy bên trong hoặc được gọi từ một môi trường khác. Một terminal có thể chạy một chương trình không phải shell; một shell cũng có thể chạy mà không có terminal.

### 2.1. Shell không tương tác

Shell không tương tác nhận lệnh từ file script, tham số dòng lệnh hoặc luồng đầu vào, thực thi rồi trả quyền điều khiển cho tiến trình gọi:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt
bash -c 'printf "Hello from script\n"'
~~~

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath ./data/input.txt -OutputPath ./out/report.txt
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Hello from script"'
~~~

Script có thể được gọi từ chính một terminal đang mở mà vẫn là **chương trình không tương tác**. Ngược lại, tùy cách khởi chạy, shell có thể bị ép vào chế độ tương tác ngay cả khi không có TTY. Vì thế, **có cửa sổ terminal**, **có TTY** và **shell chạy ở chế độ interactive** là ba khái niệm cần kiểm tra riêng.

| Khía cạnh | Shell tương tác | Shell phục vụ tự động hóa |
| --- | --- | --- |
| Người điều khiển | Người dùng nhập, đọc kết quả và điều chỉnh | Script, scheduler, CI runner hoặc chương trình gọi |
| Đầu vào | Lệnh gõ tay, đôi khi hỏi đáp | Tham số, file, stdin, biến môi trường đã quy định |
| Phụ thuộc thường gặp | Prompt, history, alias, profile cá nhân | Chương trình và cấu hình được khai báo rõ |
| Kết quả mong muốn | Dễ thao tác, dễ quan sát | Có thể lặp lại, kiểm tra được, chạy không cần người trực |
| Xử lý lỗi | Người dùng nhìn thông báo và quyết định | Script báo lỗi qua stderr và mã thoát; tiến trình gọi xử lý |
| Ví dụ | Mở Bash, gõ lệnh để kiểm tra log | Chạy script mỗi đêm, job CI kiểm tra dự án |

Không tương tác **không đồng nghĩa** với an toàn hoặc tự động hoàn toàn. Một script vẫn có thể gọi lệnh hỏi mật khẩu, chờ bàn phím hoặc mở trình soạn thảo. Các phụ thuộc đó cần được loại bỏ hoặc cấu hình trước khi chạy không có người giám sát.

## 3. Interactive và login là hai thuộc tính khác nhau

Đối với Bash, cần tách:

1. **Interactive hay non-interactive:** shell có đang tổ chức một phiên giao tiếp với người dùng hay đang thực thi danh sách lệnh/script.
2. **Login hay non-login:** shell có được khởi tạo như một phiên đăng nhập, từ đó quyết định tập file khởi động tương ứng.

| Chế độ Bash | Ví dụ gọi | File khởi động thường liên quan |
| --- | --- | --- |
| Interactive + login | <code>bash --login -i</code> | <code>/etc/profile</code>, sau đó file đầu tiên tồn tại trong <code>~/.bash_profile</code>, <code>~/.bash_login</code>, <code>~/.profile</code> |
| Interactive + non-login | <code>bash -i</code> | <code>~/.bashrc</code> |
| Non-interactive + non-login | <code>bash ./task.sh</code>, <code>bash -c '...'</code> | Thường không nạp các file trên; có thể nạp file do biến <code>BASH_ENV</code> chỉ định |
| Non-interactive + login | <code>bash --login ./task.sh</code> | Các file cấu hình login tương ứng |

Đây là cách Bash hoạt động trong điều kiện thông thường. Shell khác (Zsh, Dash, Fish), Bash được gọi dưới tên <code>sh</code> và một số tình huống khởi chạy từ xa có quy tắc riêng. Không áp dụng nguyên bảng này cho mọi shell.

Trong thực tế, <code>~/.bash_profile</code> đôi khi chủ động nạp <code>~/.bashrc</code>. Điều đó phụ thuộc **nội dung file cấu hình của người dùng**, không phải vì mọi login shell mặc nhiên nạp <code>~/.bashrc</code>.

Một lỗi phổ biến là đặt biến hoặc alias chỉ trong <code>~/.bashrc</code> rồi giả định rằng job chạy bằng <code>bash ./task.sh</code> sẽ thấy nó. Nếu script cần một cấu hình, hãy truyền cấu hình đó một cách tường minh hoặc nạp đúng file cấu hình của ứng dụng.

### 3.1. Tự kiểm tra trạng thái trong Bash

~~~bash
case $- in
  *i*) printf 'Bash dang o che do interactive\n' ;;
  *)   printf 'Bash dang o che do non-interactive\n' ;;
esac

if [[ -t 0 ]]; then
  printf 'stdin dang noi voi terminal\n'
else
  printf 'stdin khong noi voi terminal\n'
fi
~~~

Trong Bash, <code>$-</code> chứa các cờ đang bật; ký tự <code>i</code> biểu thị interactive. Điều kiện <code>[[ -t 0 ]]</code> chỉ kiểm tra **file descriptor 0 (stdin)** có là terminal hay không. Hai phép kiểm tra trả lời **hai câu hỏi khác nhau**.

Thử chạy:

~~~bash
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
bash -i -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
~~~

Lệnh đầu thường in <code>non-interactive</code>; lệnh sau in <code>interactive</code>. Nếu không có TTY, Bash có thể phát cảnh báo về job control ở lần gọi thứ hai; cảnh báo đó không thay đổi ý nghĩa của cờ interactive.

### 3.2. Profile trong PowerShell

PowerShell có hệ thống *profile* để cấu hình phiên làm việc, thường dùng cho prompt, hàm tiện ích, module hoặc alias cá nhân. Biến <code>$PROFILE</code> giúp tra cứu đường dẫn profile của phiên tương ứng. Phạm vi profile tùy máy, phiên bản PowerShell và host.

Đối với tác vụ tự động, cách gọi rõ ý định là:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./task.ps1
~~~

<code>-NoProfile</code> bỏ việc nạp profile khi khởi động; <code>-NonInteractive</code> yêu cầu không tương tác và khiến các thao tác cần hỏi người dùng không thể tiếp tục như một phiên nhập lệnh thông thường. Tùy chương trình con được gọi, vẫn cần cấu hình riêng để tránh prompt của chương trình con.

<code>pwsh</code> là trình chạy của PowerShell hiện đại, có trên Windows, Linux và macOS. Trên Windows còn có <code>powershell.exe</code> của Windows PowerShell 5.1; không mặc định coi mọi khác biệt giữa hai phiên bản là giống nhau.

## 4. Môi trường thực thi quyết định script có ổn định hay không

Mỗi tiến trình thường nhận một bản sao môi trường từ tiến trình cha. Shell còn có thư mục làm việc hiện hành, danh sách lệnh có thể tìm thấy trong PATH, quyền của tài khoản chạy và cách kết nối stdin/stdout/stderr.

### 4.1. Thư mục làm việc và đường dẫn

Một đường dẫn tương đối được giải quyết theo **thư mục làm việc hiện tại** (*current working directory*), không mặc nhiên theo thư mục chứa script.

~~~bash
pwd
bash ./scripts/report.sh ./data/log.txt ./out/report.txt
~~~

Nếu scheduler chạy từ thư mục khác, <code>./data/log.txt</code> có thể không tồn tại. Có thể giải quyết bằng đường dẫn tuyệt đối, truyền thư mục gốc rõ ràng hoặc chủ động thay đổi thư mục làm việc khi chạy.

Nếu script Bash cần truy cập file đặt cạnh chính nó, có thể xác định thư mục script trong trường hợp đường dẫn không đi qua symbolic link:

~~~bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
config_path="$script_dir/config.txt"
~~~

Với PowerShell, <code>$PSScriptRoot</code> là đường dẫn thư mục chứa file script đang chạy:

~~~powershell
$configPath = Join-Path $PSScriptRoot 'config.json'
~~~

Chọn một quy ước đường dẫn nhất quán; không để job phụ thuộc vào việc người chạy tình cờ đứng ở thư mục nào.

### 4.2. PATH và chương trình được gọi

PATH là danh sách thư mục mà hệ điều hành/shell dùng để tìm chương trình khi bạn chỉ ghi tên lệnh. Một lệnh có thể hoạt động trong terminal do profile đã thêm thư mục công cụ vào PATH, nhưng thất bại trong scheduler có PATH tối giản.

~~~bash
printf '%s\n' "$PATH"
command -v python3
~~~

~~~powershell
$env:PATH
Get-Command git
~~~

Các ví dụ trên chỉ minh họa cách kiểm tra; sự hiện diện của <code>python3</code> hoặc <code>git</code> tùy máy. Đối với job quan trọng, kiểm tra công cụ bắt buộc ở đầu script, chọn phiên bản phù hợp và cấu hình PATH ở nơi gọi job.

Đừng nhầm biến môi trường với biến chỉ tồn tại trong shell:

~~~bash
mode=local
export REPORT_MODE=ci
bash -c 'printf "REPORT_MODE=%s\n" "$REPORT_MODE"'
~~~

~~~powershell
$mode = 'local'
$env:REPORT_MODE = 'ci'
pwsh -NoProfile -NonInteractive -Command '$env:REPORT_MODE'
~~~

Trong Bash, <code>export</code> làm biến được truyền đến tiến trình con. Trong PowerShell, namespace <code>$env:</code> thao tác với biến môi trường mà tiến trình con kế thừa. Biến cục bộ như <code>mode</code> không tự trở thành biến môi trường. Việc sửa PATH hoặc biến môi trường trong một tiến trình con cũng không cập nhật ngược môi trường của tiến trình cha.

### 4.3. Quoting và truyền tham số

Đầu vào của job có thể chứa khoảng trắng, ký tự đại diện hoặc ký tự mang ý nghĩa đặc biệt đối với shell.

~~~bash
input_file='./du lieu/nhat ky.txt'
wc -l < "$input_file"
~~~

~~~powershell
$inputFile = '.\du lieu\nhat ky.txt'
Get-Content -LiteralPath $inputFile
~~~

Trong Bash, dấu ngoặc kép quanh tham chiếu biến giúp giữ đường dẫn là một đối số; khi phù hợp, dùng <code>--</code> để chấm dứt phần tùy chọn của các tiện ích hỗ trợ. Với PowerShell, <code>-LiteralPath</code> thường thích hợp khi đường dẫn do người dùng cung cấp có thể chứa <code>[</code>, <code>]</code> hoặc ký tự wildcard.

Không ghép dữ liệu bên ngoài thành một dòng lệnh rồi thực thi bằng <code>eval</code> (Bash) hoặc <code>Invoke-Expression</code> (PowerShell). Hãy truyền **giá trị qua tham số**; đó cũng là cách làm cho script dễ kiểm tra hơn.

## 5. Thiết kế script cho chạy tự động

Một công việc tự động nên có **hợp đồng thực thi** rõ ràng: cần những đầu vào nào, tạo kết quả ở đâu, ghi gì ra stdout/stderr và trả mã thoát nào khi thành công hoặc thất bại.

### 5.1. Ví dụ Bash: tạo báo cáo số dòng

Tạo file <code>report.sh</code>:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
  printf 'Cach dung: %s <input-file> <output-file>\n' "$0" >&2
  exit 2
fi

input_file=$1
output_file=$2

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'Khong the doc file: %s\n' "$input_file" >&2
  exit 2
fi

mkdir -p -- "$(dirname -- "$output_file")"
line_count=$(awk 'END { print NR + 0 }' "$input_file")
printf 'So dong: %s\n' "$line_count" > "$output_file"

printf 'Da tao bao cao: %s\n' "$output_file"
~~~

Chạy với Bash:

~~~bash
bash ./report.sh './data/nhat ky.txt' './out/bao cao.txt'
printf 'Ma thoat: %s\n' "$?"
~~~

Ý nghĩa các quyết định trong script:

- <code>#!/usr/bin/env bash</code> khai báo Bash khi script được chạy trực tiếp trong môi trường hỗ trợ shebang. Gọi bằng <code>bash ./report.sh</code> sẽ chỉ định trình thông dịch ngay từ lệnh gọi.
- <code>set -euo pipefail</code> giúp phát hiện nhiều lỗi sớm: dừng khi lệnh lỗi ở các ngữ cảnh được Bash quy định, báo biến chưa khai báo và phát hiện lỗi trong pipeline. Đây là công cụ hỗ trợ, **không thay thế xử lý lỗi tường minh**; hành vi <code>-e</code> có ngoại lệ trong điều kiện, pipeline và một số ngữ cảnh khác.
- <code>$#</code> kiểm tra số tham số; <code>$1</code> và <code>$2</code> chứa hai tham số đầu.
- Dấu ngoặc kép giữ đường dẫn có khoảng trắng thành một đối số.
- <code>printf ... >&2</code> ghi thông báo lỗi ra stderr; <code>exit 2</code> báo thất bại.
- <code>awk</code> đếm các bản ghi dòng, kể cả dòng cuối không kết thúc bằng ký tự xuống dòng; báo cáo được ghi vào file, còn stdout chứa thông báo trạng thái.

Tác vụ trên không yêu cầu alias, history hay người dùng trả lời câu hỏi. Nó vẫn phụ thuộc các tiện ích như <code>dirname</code>, <code>mkdir</code> và <code>awk</code>, nên môi trường đích phải có các công cụ phù hợp. Cú pháp <code>--</code> trong ví dụ phù hợp với công cụ GNU thông dụng trên Linux; kiểm tra khả năng tương thích nếu dùng hệ tiện ích khác.

### 5.2. Ví dụ PowerShell: cùng hợp đồng đầu vào/đầu ra

Tạo file <code>report.ps1</code>:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,

    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'

try {
    if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
        throw "Khong tim thay file: $InputPath"
    }

    $lineCount = 0
    Get-Content -LiteralPath $InputPath | ForEach-Object {
        $lineCount++
    }

    $parent = Split-Path -Path $OutputPath -Parent
    if ($parent) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }

    "So dong: $lineCount" |
        Set-Content -LiteralPath $OutputPath -Encoding utf8

    Write-Output "Da tao bao cao: $OutputPath"
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
~~~

Chạy bằng PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath './data/nhat ky.txt' -OutputPath './out/bao cao.txt'
$LASTEXITCODE
~~~

<code>param</code> mô tả tham số bắt buộc; <code>-LiteralPath</code> giúp xử lý đúng đường dẫn cung cấp; <code>$ErrorActionPreference = 'Stop'</code> biến nhiều lỗi của cmdlet thành lỗi có thể bắt bằng <code>catch</code>. Khối <code>catch</code> xuất thông báo ra stderr rồi kết thúc với mã 1.

Mã Bash dùng <code>awk</code>, còn mã PowerShell đọc từng dòng qua pipeline. Hai cách đều minh họa hợp đồng đầu vào/đầu ra; hiệu năng, quy tắc mã hóa văn bản và định nghĩa dòng có thể khác tùy công cụ/phiên bản. Khi cần kết quả tương đương tuyệt đối giữa nền tảng, hãy quy định rõ định dạng dữ liệu và kiểm thử với file rỗng, dòng trống, UTF-8 và dòng cuối không có ký tự xuống dòng.

> **Lưu ý:** Không cần đưa mọi lệnh tương tác thành script ngay. Cách làm hợp lý là thử thao tác trong terminal, sau đó xác định đầu vào/đầu ra, đưa vào script và kiểm tra bằng một lần chạy mới với tham số rõ ràng.

## 6. stdin, stdout, stderr và mã thoát

Một tiến trình dòng lệnh thường có ba luồng chuẩn:

| Luồng | File descriptor trên hệ Unix | Vai trò |
| --- | --- | --- |
| stdin | <code>0</code> | Dữ liệu vào, có thể từ bàn phím, file hoặc pipeline |
| stdout | <code>1</code> | Kết quả thông thường, có thể đưa vào lệnh tiếp theo |
| stderr | <code>2</code> | Thông báo lỗi/chẩn đoán, có thể ghi log riêng |

Ví dụ Bash:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt > ./run.log 2> ./error.log
result=$?
printf 'Exit code: %s\n' "$result"
~~~

<code>></code> chuyển stdout, còn <code>2></code> chuyển stderr. Mã thoát thường là 0 nếu thành công; khác 0 thể hiện thất bại theo quy ước của chương trình. Trong Bash, <code>$?</code> chứa mã thoát của **lệnh vừa thực thi**, nên cần đọc hoặc lưu ngay sau lệnh cần kiểm tra.

Trong PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./report.ps1 -InputPath ./data/input.txt -OutputPath ./out/report.txt
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    Write-Error "Job that bai voi ma thoat $exitCode"
}
~~~

<code>$LASTEXITCODE</code> là mã thoát của chương trình native/script được gọi theo cơ chế phù hợp; giá trị có thể còn từ lệnh native trước đó nếu chưa có lệnh nào cập nhật nó. Vì vậy hãy đọc ngay sau lệnh cần kiểm tra. Với cmdlet PowerShell, lỗi còn có cơ chế exception, <code>-ErrorAction</code> và <code>$?</code>; không dùng <code>$LASTEXITCODE</code> như chỉ báo chung cho mọi cmdlet.

### 6.1. Pipeline có thể che lỗi

Trong Bash, mặc định mã thoát của pipeline là mã của lệnh cuối:

~~~bash
false | cat
printf 'Khong co pipefail: %s\n' "$?"

set -o pipefail
false | cat
printf 'Co pipefail: %s\n' "$?"
~~~

Ở đây <code>false</code> thất bại còn <code>cat</code> thành công; khi chưa bật <code>pipefail</code>, pipeline thường báo 0. Với <code>pipefail</code>, lỗi từ phần tử bên trái được phản ánh vào mã thoát pipeline.

Trong PowerShell, pipeline thường truyền **đối tượng** giữa cmdlet thay vì chỉ truyền dòng văn bản. Lỗi cmdlet và mã thoát của chương trình native có các cơ chế khác nhau. Khi gọi một chương trình native quan trọng, hãy kiểm tra mã thoát của chính chương trình đó; khi gọi cmdlet, dùng cơ chế lỗi PowerShell và <code>-ErrorAction Stop</code> khi cần.

### 6.2. Khi một lệnh không tìm thấy dữ liệu

Không phải mọi mã khác 0 đều là lỗi hệ thống. Ví dụ, <code>grep</code> thường trả 0 khi tìm thấy khớp, 1 khi không có khớp và lớn hơn 1 khi lỗi. Với logic phân nhánh, cần xử lý các trường hợp đó theo ý nghĩa nghiệp vụ:

~~~bash
if grep -q 'ERROR' "$input_file"; then
  printf 'Co dong chua ERROR\n'
else
  code=$?
  if (( code == 1 )); then
    printf 'Khong co dong chua ERROR\n'
  else
    printf 'Loi khi tim kiem, ma %s\n' "$code" >&2
    exit "$code"
  fi
fi
~~~

Chạy thành công trong automation nghĩa là **chương trình thực hiện đúng quy ước đầu ra và mã thoát**, không chỉ là terminal không in ra chữ "error".

## 7. Những điều không nên để script tự động phụ thuộc

### 7.1. Prompt, nhập mật khẩu và chương trình toàn màn hình

Trong phiên tương tác, các lệnh yêu cầu xác nhận, gọi <code>read</code>/<code>Read-Host</code>, mở editor hoặc chạy pager như <code>less</code> có thể hữu ích. Trong CI hoặc scheduler, chúng có thể chờ vô thời hạn, thất bại vì thiếu TTY hoặc nhận EOF ở stdin.

Nếu hành động cần quyết định, cung cấp quyết định qua tham số và kiểm tra giá trị hợp lệ. Nếu cần bí mật, sử dụng cơ chế quản lý bí mật của môi trường chạy, truyền cho tiến trình theo cách được nền tảng hỗ trợ; không ghi trực tiếp mật khẩu vào script hay log.

### 7.2. Alias, hàm tiện ích và cấu hình riêng của máy

Alias như <code>ll</code> hoặc hàm tự định nghĩa trong <code>~/.bashrc</code>/<code>$PROFILE</code> có thể không tồn tại trong job. Tốt nhất gọi lệnh thực sự, tự định nghĩa hàm cần dùng trong script hoặc import module đã khai báo.

Tương tự, phiên bản công cụ, locale, timezone và encoding có thể làm kết quả khác nhau. Khi dữ liệu đầu ra cần được máy xử lý, ưu tiên định dạng ổn định (ví dụ JSON/CSV với quy ước mã hóa rõ ràng) thay vì phân tích văn bản hiển thị dành cho con người.

### 7.3. Thời gian chạy, tiến trình con và dọn dẹp

Khi job được hủy, hết thời gian hoặc nhận tín hiệu dừng, có thể còn file tạm hay tiến trình con. Với Bash, có thể đăng ký dọn dẹp tài nguyên tạm bằng <code>trap</code>:

~~~bash
tmp_file=$(mktemp)
trap 'rm -f -- "$tmp_file"' EXIT

printf 'du lieu tam\n' > "$tmp_file"
# Su dung tmp_file o day; khi Bash thoat, trap se don dep.
~~~

Với PowerShell, dùng <code>try</code>/<code>finally</code> để dọn dẹp tài nguyên trong những ngữ cảnh khối lệnh được thực thi bình thường và khi phát sinh exception. Không phương pháp nào thay thế hoàn toàn cơ chế quản lý tiến trình, timeout và dọn dẹp của hệ thống khi tiến trình bị chấm dứt cưỡng bức.

## 8. Chạy bằng tay, scheduler và CI khác nhau ở đâu?

~~~mermaid
flowchart TD
    A["Một tác vụ cần thực hiện"] --> B{"Có người điều khiển từng bước?"}
    B -->|Có| C["Shell tương tác: khám phá và chẩn đoán"]
    B -->|Không| D["Script với tham số và quy ước lỗi rõ ràng"]
    D --> E["Thiết lập thư mục làm việc, PATH, công cụ, biến môi trường"]
    E --> F["Chạy từ scheduler / CI / tiến trình gọi"]
    F --> G["Thu stdout, stderr, exit code và kết quả"]
~~~

Một số tình huống thường gặp:

| Nơi chạy | Khác biệt cần chú ý | Cách chuẩn bị |
| --- | --- | --- |
| Terminal của lập trình viên | Có profile, history, PATH riêng và thư mục làm việc đang chọn | Thử lệnh, ghi lại các phụ thuộc thực sự |
| Cron hoặc bộ lập lịch hệ điều hành | Môi trường tối giản; thư mục làm việc và tài khoản chạy có thể khác | Khai báo đường dẫn, quyền, biến và nơi ghi log |
| CI/CD runner | Có thể không có TTY; công cụ và phiên bản do runner quyết định | Chọn shell cụ thể, cố định công cụ, kiểm tra mã thoát |
| Chương trình khác gọi script | stdin/stdout/stderr có thể là pipe; có thể có timeout | Giao ước tham số/đầu ra/mã lỗi rõ ràng, tránh prompt |
| Container | Image có thể thiếu Bash hoặc tiện ích quen dùng | Kiểm tra shell và các dependency hiện diện trong image |

Ví dụ, pipeline gọi:

~~~bash
bash ./report.sh ./data/input.txt ./out/report.txt
~~~

khác với một người gõ:

~~~bash
cd ~/projects/my-app
source ./local-env.sh
bash ./report.sh ./data/input.txt ./out/report.txt
~~~

Lần chạy thủ công đã thay đổi thư mục và nạp biến trước khi chạy. Nếu pipeline cần những điều đó, phải khai báo chúng trong cấu hình job hoặc trong giao diện script thay vì dựa vào bước đã làm trước trong terminal.

## 9. Quy trình chuyển một thao tác tương tác thành automation

1. **Mô tả mục tiêu cụ thể:** từ dữ liệu đầu vào nào tạo ra kết quả nào, tiêu chí thành công là gì.
2. **Liệt kê phụ thuộc:** shell và phiên bản, chương trình ngoài, PATH, thư mục làm việc, quyền và biến môi trường.
3. **Thay đầu vào thủ công bằng tham số:** tránh prompt, hard-code đường dẫn máy cá nhân và alias khó thấy.
4. **Phân biệt dữ liệu và chẩn đoán:** stdout dành cho kết quả hoặc thông báo có quy ước; stderr dành cho lỗi; mã thoát biểu thị trạng thái.
5. **Xử lý trường hợp bất thường:** thiếu file, tham số sai, quyền không đủ, dữ liệu rỗng, lệnh trong pipeline thất bại.
6. **Chạy thử như môi trường đích:** dùng chính shell gọi job, bắt đầu từ thư mục khác, kiểm tra đường dẫn có khoảng trắng và đầu vào thiếu.
7. **Gắn vào công cụ tự động:** scheduler, CI hay chương trình gọi, kèm giới hạn thời gian và thu thập log cần thiết.

Một checklist nhỏ trước khi đưa job vào lịch:

- Lệnh chạy được khi không có phiên terminal đang mở.
- Mọi tham số và đường dẫn quan trọng đều được truyền hoặc cấu hình tường minh.
- Thất bại làm mã thoát khác 0 và có thông tin đủ chẩn đoán ở stderr/log.
- Script không đòi người dùng nhập, xác nhận hoặc tương tác với editor/pager.
- Có thể chạy lại và kiểm tra kết quả; biết rõ tác động nếu lần chạy trước chưa hoàn thành.

## 10. Thực hành

### Bài tập 1: Quan sát interactive và TTY

Trong terminal có Bash, lần lượt chạy:

~~~bash
case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
test -t 0
printf 'stdin la terminal? ma thoat=%s\n' "$?"
~~~

**Giải thích kỳ vọng:** câu lệnh đầu trong Bash tương tác thường in <code>interactive</code>; Bash được tạo bằng <code>-c</code> thường in <code>non-interactive</code>. <code>test -t 0</code> phụ thuộc cách stdin được kết nối, nên có thể thay đổi khi chạy qua pipe hoặc CI.

### Bài tập 2: Kiểm tra đường dẫn và quoting

Tạo một file đầu vào trong thư mục có khoảng trắng, chẳng hạn <code>./data thu/nhat ky.txt</code>, rồi chạy script ở mục 5:

~~~bash
bash ./report.sh './data thu/nhat ky.txt' './ket qua/bao cao.txt'
cat './ket qua/bao cao.txt'
~~~

Sau đó thử bỏ dấu ngoặc kép quanh tham số khi gọi lệnh để quan sát cách Bash chia một đường dẫn thành nhiều đối số. Khôi phục câu lệnh đúng sau khi thử.

### Bài tập 3: Tạo một lỗi có thể kiểm tra

Gọi script với file không tồn tại, chuyển luồng và lưu mã thoát:

~~~bash
bash ./report.sh './khong-ton-tai.txt' './out/report.txt' > ./stdout.log 2> ./stderr.log
code=$?
printf 'exit=%s\n' "$code"
cat ./stderr.log
~~~

**Kết quả cần thấy:** mã thoát khác 0, stderr giải thích không đọc được file và stdout không báo tạo báo cáo thành công. Thử tương tự với script PowerShell, dùng <code>$LASTEXITCODE</code> ngay sau khi gọi.

## 11. Câu hỏi tự kiểm tra

1. Một script được gọi từ terminal có luôn là shell tương tác không? **Không.** Bash chạy file script thường ở chế độ không tương tác, dù stdin có thể nối với TTY.
2. Tại sao biến đặt trong <code>~/.bashrc</code> đôi khi không có trong cron? **Vì job có cách khởi chạy và môi trường khác; Bash không tương tác thường không nạp file này.**
3. <code>bash -i</code> và <code>bash --login</code> có cùng ý nghĩa không? **Không.** Lệnh thứ nhất yêu cầu interactive; lệnh thứ hai yêu cầu login shell.
4. Vì sao cần kiểm tra mã thoát sau pipeline hoặc lệnh native? **Vì thông báo trên màn hình không đủ để xác định tác vụ đã thành công; pipeline và các kiểu lệnh có quy tắc trả trạng thái riêng.**
5. Làm sao giảm phụ thuộc vào máy cá nhân? **Khai báo tham số, đường dẫn, phiên bản công cụ, môi trường và cơ chế báo lỗi rõ ràng; chạy thử trong môi trường tương tự job thực tế.**

---

**Ghi nhớ:** Shell tương tác phù hợp cho khám phá và xử lý tình huống ngay lúc đó. Shell dùng cho tự động hóa cần đầu vào xác định, môi trường được kiểm soát, không phụ thuộc vào thao tác thủ công, luồng kết quả rõ ràng và mã thoát có thể được tiến trình khác kiểm tra. Khi chuyển từ Bash sang PowerShell hoặc ngược lại, hãy giữ nguyên hợp đồng của tác vụ nhưng áp dụng đúng cú pháp, cơ chế lỗi và cách truyền dữ liệu của từng shell.
