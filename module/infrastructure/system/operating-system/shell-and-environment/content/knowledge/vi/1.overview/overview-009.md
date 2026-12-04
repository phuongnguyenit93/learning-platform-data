# Giới hạn của shell và khi nên dùng ngôn ngữ khác

Shell là công cụ rất mạnh để **điều khiển hệ điều hành và kết nối các chương trình**: chạy lệnh, chuyển dữ liệu qua luồng vào/ra, quản lý biến môi trường, tổ chức pipeline, kiểm tra mã thoát và tự động hóa công việc. Tuy nhiên, shell có những giới hạn về mô hình dữ liệu, độ phức tạp của chương trình, khả năng kiểm thử, tính di động và xử lý lỗi. Hiểu các giới hạn này giúp chọn đúng công cụ ngay từ đầu, thay vì cố biến một script shell thành một ứng dụng khó bảo trì.

Bài này đặt shell trong bức tranh rộng hơn của môi trường dòng lệnh: **Bash/POSIX shell**, **PowerShell** và các ngôn ngữ như **Python, JavaScript/TypeScript, Go, Rust**. Mục tiêu là biết **khi nào tiếp tục dùng shell, khi nào kết hợp công cụ chuyên dụng và khi nào chuyển phần xử lý sang ngôn ngữ khác**.

## 1. Shell giải quyết tốt vấn đề nào?

Shell được thiết kế chủ yếu để làm việc với **lệnh và tiến trình**. Trong Bash, các chương trình thường nhận tham số dòng lệnh, đọc `stdin`, ghi kết quả ra `stdout`, ghi chẩn đoán ra `stderr` và trả **mã thoát**. Shell có thể nối các chương trình bằng pipeline, chuyển hướng dữ liệu và đặt điều kiện dựa vào kết quả chạy.

Ví dụ Bash:

~~~bash
# Liệt kê các file .log rồi tìm dòng có từ ERROR.
find ./logs -type f -name '*.log' -exec grep -H 'ERROR' {} +
~~~

`find` chịu trách nhiệm chọn file; `grep` chịu trách nhiệm tìm dòng; shell kết nối hai khả năng đã có sẵn. Lệnh trên phù hợp khi cần tìm văn bản; không cần viết một ứng dụng chỉ để duyệt file và tìm chuỗi. Lưu ý rằng mã thoát của `grep` có thể là `1` khi không thấy kết quả; điều đó chưa chắc là lỗi nghiệp vụ.

Một script điều phối ngắn cũng là trường hợp hợp lý:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

source_dir=$1
output_file=$2

# Ví dụ: người gọi cung cấp thư mục nguồn và đường dẫn file nén.
tar -czf "$output_file" -C "$source_dir" .
printf 'Đã tạo %s\n' "$output_file"
~~~

Ví dụ trên minh họa **gọi công cụ với tham số được quote** và chỉ in thông báo sau khi `tar` thành công. Đây chưa phải script backup sản xuất: cần kiểm tra đủ đối số, xác nhận nguồn và đích hợp lệ, bảo đảm đích không nằm trong cây nguồn đang nén, và quy định xử lý file tồn tại. `set -euo pipefail` chỉ có trong các shell hỗ trợ tương ứng, không bảo đảm mọi trường hợp lỗi đều được xử lý như mong muốn.

**Quy tắc nền tảng:** nếu phần lớn công việc là *chọn và ghép các lệnh hệ điều hành*, shell thường phù hợp. Nếu phần lớn công việc là *thiết kế thuật toán, xử lý cấu trúc dữ liệu hoặc duy trì trạng thái ứng dụng*, nên cân nhắc ngôn ngữ khác.

## 2. Giới hạn về dữ liệu: văn bản không phải lúc nào cũng là cấu trúc

### 2.1. Bash truyền luồng byte/văn bản, không tự hiểu CSV, JSON hay XML

Bash có biến chuỗi, mảng chỉ số và mảng kết hợp, nhưng **pipeline giữa các chương trình bên ngoài không tự mang cấu trúc dữ liệu có kiểu**. Một chuỗi có dấu phẩy chưa chắc là CSV hợp lệ để tách bằng dấu phẩy; một chuỗi có dấu ngoặc nhọn chưa chắc có thể phân tích JSON bằng regex.

Ví dụ file `customers.csv`:

~~~csv
name,city
"Nguyễn, An",Hà Nội
"Bình",Đà Nẵng
~~~

Lệnh sau cho ra kết quả sai với tên có dấu phẩy:

~~~bash
cut -d, -f1 customers.csv
~~~

Kết quả hàng thứ hai chỉ là `"Nguyễn` thay vì `Nguyễn, An`. Lý do: `cut` chia trên dấu phẩy, còn định dạng CSV cho phép dấu phẩy nằm trong trường được đặt trong dấu nháy kép. CSV còn có thể chứa dấu xuống dòng bên trong trường, ký tự escape, cách biểu diễn encoding và giá trị thiếu.

Tương tự, đoạn sau **không phải bộ phân tích JSON đáng tin cậy**:

~~~bash
grep -o '"email":"[^"]*"' users.json
~~~

Nó phụ thuộc vào khoảng trắng, thứ tự trường, dấu escape và cách biểu diễn cụ thể của JSON. Dữ liệu JSON hợp lệ có thể khác cách trình bày mà regex này dự đoán.

Nếu chỉ cần **truy vấn JSON ngắn** trong pipeline, một công cụ chuyên dụng như `jq` thường rất phù hợp:

~~~bash
# In email của các user đang active, giả sử users.json có mảng "users".
jq -r '.users[] | select(.active == true) | .email' users.json
~~~

Nếu cần **xác thực schema, kết hợp nhiều nguồn, chuyển đổi phức tạp hoặc xử lý bản ghi theo nghiệp vụ**, thư viện JSON/CSV trong Python, JavaScript, Go… thường dễ kiểm tra và bảo trì hơn.

### 2.2. Tên file và dữ liệu đầu vào có thể chứa ký tự bất ngờ

Một tên file trên hệ thống giống Unix có thể chứa khoảng trắng, tab hoặc xuống dòng (nhưng không chứa byte NUL hay dấu `/`). Vì vậy, tách danh sách file theo khoảng trắng hoặc xuống dòng có thể làm hỏng dữ liệu:

~~~bash
# Dễ sai khi tên file có khoảng trắng hoặc xuống dòng.
for file in $(find ./logs -type f); do
    printf '%s\n' "$file"
done
~~~

Với Bash, nếu cần duyệt tên file an toàn, có thể truyền bản ghi phân tách bằng NUL:

~~~bash
# Bash: -print0 từ find và -d '' từ read.
while IFS= read -r -d '' file; do
    printf 'Đang xem: %s\n' "$file"
done < <(find ./logs -type f -print0)
~~~

Đây là cú pháp **Bash**, không phải POSIX `sh`. Cũng cần lưu ý: lỗi của lệnh `find` bên trong *process substitution* có thể không được phản ánh trực tiếp bằng mã thoát của vòng lặp. Khi bắt buộc báo lỗi đầy đủ, hãy thiết kế đường kiểm tra kết quả riêng hoặc dùng ngôn ngữ có API duyệt thư mục.

Các trường hợp cần xét tương tự gồm đường dẫn bắt đầu bằng dấu `-`, ký tự glob như `*` và `?`, chuỗi chứa backslash, Unicode và dữ liệu nhị phân. Shell rất tiện khi công cụ đã hỗ trợ những trường hợp này; việc tự xây bộ phân tích định dạng bằng nhiều đoạn `sed`, `awk`, `cut` thường trở nên mong manh.

### 2.3. PowerShell có lợi thế về object, nhưng vẫn có ranh giới

PowerShell khác Bash ở chỗ các **cmdlet PowerShell** truyền **đối tượng .NET** trong pipeline, nên có thể lọc thuộc tính mà không phải phân tích văn bản hiển thị:

~~~powershell
Get-ChildItem -Path .\logs -Filter *.log -File |
    Where-Object { $_.Length -gt 1MB } |
    Select-Object Name, Length
~~~

Trong ví dụ này, `Length` là thuộc tính kích thước file. Tuy nhiên, khi gọi **chương trình bên ngoài** như `git`, `curl.exe` hoặc một CLI khác, dữ liệu và mã thoát vẫn tuân theo giao diện tiến trình của chương trình đó; chúng không tự biến thành object có schema. PowerShell giúp giảm nhiều giới hạn của Bash đối với công việc quản trị Windows, nhưng không thay thế hoàn toàn một ngôn ngữ ứng dụng cho mọi bài toán.

## 3. Giới hạn về độ phức tạp, khả năng bảo trì và kiểm thử

Shell script vài chục dòng thường dễ đọc khi gồm các thao tác như kiểm tra tồn tại file, gọi lệnh, sao chép, nén và báo kết quả. Khi mở rộng thành hàng trăm dòng với nhiều vòng lặp, trạng thái, luật nghiệp vụ và nhiều nhánh xử lý ngoại lệ, chi phí bảo trì tăng nhanh.

Một số dấu hiệu cần cân nhắc chuyển phần xử lý:

- **Dữ liệu nhiều tầng:** liên tục mô phỏng object, danh sách bản ghi hoặc cấu trúc lồng nhau bằng biến chuỗi.
- **Nhiều quy tắc nghiệp vụ:** có các điều kiện phụ thuộc nhau, chuẩn hóa dữ liệu, tính toán và xử lý trường hợp biên.
- **Hợp đồng đầu vào/đầu ra phức tạp:** cần schema, kiểu dữ liệu, thông báo lỗi chi tiết hoặc API ổn định.
- **Kiểm thử nhiều mức:** cần unit test, mock dependency, test property, test dữ liệu biên và khả năng chạy lại độc lập.
- **Tái sử dụng nhiều module:** cần package, quản lý dependency, interface và tài liệu API.

Shell vẫn có function, thư viện, test framework và công cụ phân tích tĩnh. Chẳng hạn Bash có `ShellCheck` và `shfmt`, PowerShell có `Pester`. Không có ngưỡng dòng code tuyệt đối bắt buộc phải đổi ngôn ngữ. Quyết định nằm ở **mức độ phức tạp của bài toán**, chi phí xác minh tính đúng đắn và kỹ năng vận hành của nhóm.

Một cách kết hợp bền vững là giữ shell làm **lớp điều phối**, còn đưa xử lý dữ liệu vào chương trình có cấu trúc và bộ kiểm thử riêng.

## 4. Giới hạn trong xử lý lỗi và mã thoát

### 4.1. Mã thoát của pipeline không tự thể hiện mọi lỗi

Trong Bash, trạng thái của pipeline mặc định là mã thoát của **lệnh cuối**. Ví dụ:

~~~bash
false | cat
printf 'Exit code: %s\n' "$?"  # Thường in 0.

set -o pipefail
false | cat
printf 'Exit code: %s\n' "$?"  # In 1.
~~~

`pipefail` giúp phát hiện việc một lệnh trước đó thất bại, nhưng **không thuộc POSIX `sh`**; không nên giả định mọi shell đều hỗ trợ. Nếu lệnh như `grep` trả `1` vì *không có bản ghi khớp* thì cũng cần phân biệt với lỗi đọc file, không thể gộp mọi mã khác `0` thành cùng một sự cố nghiệp vụ.

`set -e` cũng có ngoại lệ ngữ nghĩa: hành vi tùy thuộc vị trí lệnh trong `if`, `while`, `&&`, `||`, pipeline và một số ngữ cảnh gọi function. Vì thế, nên **kiểm tra tường minh những lỗi có ý nghĩa với nghiệp vụ**, thiết kế đường rollback/cleanup và ghi log có ngữ cảnh.

Ví dụ khi cần phân biệt kết quả của `grep`:

~~~bash
# Không bật set -e trong ví dụ minh họa ba mã kết quả.
grep -n 'ERROR' app.log
code=$?

case "$code" in
    0) printf 'Có dòng ERROR.\n' ;;
    1) printf 'Không có dòng ERROR.\n' ;;
    *) printf 'grep không thể xử lý file (mã %s).\n' "$code" >&2; exit "$code" ;;
esac
~~~

Trong PowerShell, cần phân biệt **exception của cmdlet** với **mã thoát của native command**. `$?` cho biết trạng thái thành công của thao tác gần nhất trong ngữ cảnh PowerShell; `$LASTEXITCODE` ghi mã thoát của chương trình native được gọi gần nhất. Chính sách xử lý lỗi native và việc đánh giá `$?` có các khác biệt theo phiên bản và cách gọi; khi automation phụ thuộc mã thoát, hãy kiểm tra chúng ngay sau lệnh liên quan.

### 4.2. Khôi phục trạng thái và transaction khó hơn

Một chuỗi kiểu “tạo thư mục → đổi tên file → ghi cấu hình → khởi động dịch vụ” có thể dừng giữa chừng và để lại trạng thái không nhất quán. Shell không cung cấp transaction tự động cho nhiều lệnh hệ điều hành. Muốn an toàn hơn, cần thiết kế:

1. **Kiểm tra trước** yêu cầu, quyền và tài nguyên.
2. **Thao tác có thể chạy lại** (idempotent) nếu phù hợp.
3. **File tạm, đổi tên nguyên tử** trên cùng filesystem khi ứng dụng hỗ trợ.
4. **Cleanup/trap** và báo rõ bước nào đã thành công hay thất bại.
5. **Kế hoạch khôi phục** khi tác động nhiều hệ thống hoặc dịch vụ.

Ngôn ngữ khác cũng không tự tạo transaction cho toàn bộ hệ điều hành; lợi thế của chúng nằm ở abstraction, kiểu dữ liệu, thư viện và công cụ kiểm thử giúp tổ chức logic khôi phục rõ hơn.

## 5. Giới hạn về hiệu năng và quy mô

Không nên mặc định rằng “script shell chậm” hoặc “Python luôn nhanh hơn”. Hiệu năng phụ thuộc vào **công việc nào chạy ở đâu**:

| Tình huống | Điều thường xảy ra | Hướng xử lý |
| --- | --- | --- |
| Một pipeline nối vài công cụ xử lý luồng tối ưu | `grep`, `sort`, `awk`… có thể xử lý rất nhanh và tiết kiệm bộ nhớ | Giữ pipeline nếu dễ đọc và kết quả đúng |
| Vòng lặp chạy một tiến trình ngoài cho từng bản ghi nhỏ | Chi phí khởi tạo tiến trình lặp đi lặp lại | Gộp thao tác, xử lý theo lô hoặc dùng chương trình đọc dữ liệu một lần |
| Đọc toàn bộ file lớn vào biến hay mảng shell | Tốn bộ nhớ, khó quản lý ký tự đặc biệt | Dùng streaming hoặc thư viện phân tích dữ liệu |
| Nhiều tác vụ mạng, retry, timeout, rate limit | Shell bắt đầu tích lũy logic trạng thái khó kiểm soát | Dùng thư viện mạng và cơ chế concurrency phù hợp |
| Chương trình chạy lâu, phải theo dõi tài nguyên, hủy tác vụ | Quản lý tiến trình, signal và cleanup phức tạp hơn | Dùng ngôn ngữ/runtime phù hợp và bộ giám sát |

Ví dụ, một vòng lặp gọi `grep` một lần cho mỗi file có thể tạo nhiều tiến trình. Khi thích hợp, `find -exec ... {} +` gom nhiều đường dẫn vào mỗi lần gọi (trong giới hạn hệ thống):

~~~bash
# Ghép nhiều file vào một lần chạy grep nếu có thể.
find ./logs -type f -name '*.log' -exec grep -H 'ERROR' {} +
~~~

Ngược lại, chuyển sang Python rồi dùng `read()` để nạp cả file nhiều gigabyte vào RAM có thể còn tệ hơn. Nếu dùng Python, hãy cân nhắc duyệt từng dòng, parser theo luồng hoặc xử lý theo batch. Với tính toán nặng, lựa chọn có thể là thư viện tối ưu, cơ sở dữ liệu, Go/Rust, hoặc hệ thống xử lý phân tán tùy yêu cầu.

## 6. Giới hạn về tính di động giữa các môi trường

Tên “shell script” không đại diện cho một ngôn ngữ thống nhất:

| Môi trường | Đặc điểm | Điều cần chú ý |
| --- | --- | --- |
| POSIX `sh` | Cú pháp nền tảng cho nhiều hệ Unix-like | Không mặc định có array Bash, `[[ ... ]]` hay `pipefail` |
| Bash | Có mảng, `[[ ... ]]`, process substitution và nhiều tiện ích | Version Bash và bộ công cụ GNU/BSD có thể khác |
| zsh | Nhiều tính năng tương tác và mở rộng riêng | Globbing và thiết lập mặc định khác Bash |
| PowerShell | Pipeline object cho cmdlet, tích hợp .NET | Cú pháp, mô hình lỗi và giao tiếp native CLI khác Bash |
| Windows `cmd.exe` | Ngôn ngữ batch truyền thống | Quoting, biến môi trường và cấu trúc điều khiển khác đáng kể |

Ngay cả khi cùng dùng Bash, lệnh `sed`, `date`, `find` và các tham số công cụ có thể khác giữa GNU/Linux với macOS/BSD. Vì vậy, file chạy tốt trên một máy chưa chắc đúng trên container, CI hoặc Windows.

Khi cần chạy trên nhiều hệ điều hành, hãy xác định rõ **runtime được hỗ trợ** và viết kiểm thử trên môi trường đó. Một chương trình Python/Node.js/Go với thư viện đa nền tảng thường làm phần xử lý phức tạp dễ chuyển hơn, dù vẫn cần xử lý khác biệt filesystem, quyền, encoding, đường dẫn và phân phối runtime.

## 7. Giới hạn về an toàn khi ghép lệnh từ dữ liệu ngoài

Dữ liệu đến từ người dùng, biến môi trường, tên file và đầu ra chương trình khác có thể chứa ký tự đặc biệt. Nếu đưa dữ liệu này vào shell bằng cách ghép chuỗi rồi thực thi lại, nguy cơ **command injection** xuất hiện.

Ví dụ **không an toàn**:

~~~bash
# Không làm điều này với dữ liệu không tin cậy.
command_text="grep $pattern $input_file"
eval "$command_text"
~~~

Nếu `pattern` hoặc `input_file` chứa ký tự điều khiển shell, `eval` sẽ phân tích và thực thi thêm cú pháp ngoài dự kiến.

Với Bash, truyền tham số như **dữ liệu** thông qua đối số đã được quote:

~~~bash
# Khi dùng grep hỗ trợ --, -F chọn tìm chuỗi cố định.
grep -F -- "$pattern" "$input_file"
~~~

`"$pattern"` và `"$input_file"` ngăn word splitting và pathname expansion đối với hai giá trị này; `--` (nếu công cụ hỗ trợ) chặn việc diễn giải dữ liệu tiếp theo thành option. Quoting **không tự kiểm tra** đường dẫn hợp lệ, quyền truy cập, kích thước đầu vào hoặc tác động của lệnh. Với lệnh có khả năng xóa/sửa hàng loạt, cần xác thực đầu vào và kiểm tra phạm vi thao tác trước khi thực thi.

Trong PowerShell, hạn chế `Invoke-Expression` với chuỗi không tin cậy; ưu tiên gọi command với tham số rõ ràng. Với bất kỳ ngôn ngữ nào, khi gọi chương trình con, nên truyền **danh sách đối số** thông qua API subprocess thay vì xây chuỗi rồi nhờ một shell phân tích lại.

## 8. Khi nên dùng công cụ khác?

Sự lựa chọn không phải lúc nào cũng là “shell **hoặc** một ngôn ngữ lập trình”. Nhiều hệ thống tốt nhất khi mỗi công cụ đảm nhiệm một phần thích hợp.

| Công việc | Lựa chọn khởi đầu hợp lý | Lý do |
| --- | --- | --- |
| Chạy vài lệnh hệ thống, kết nối pipeline, kiểm tra file, gọi build/deploy | Bash hoặc PowerShell theo nền tảng | Ngắn gọn, tận dụng tốt lệnh đã có |
| Lọc file log dạng dòng hoặc thao tác text đơn giản | `grep`, `sed`, `awk`, PowerShell | Công cụ streaming hiệu quả khi cú pháp dữ liệu phù hợp |
| Trích lọc JSON rõ schema, yêu cầu ngắn | `jq` hoặc PowerShell object | Parser đúng định dạng, tránh regex tự phát |
| CSV có quoting, Unicode, nhiều luật kiểm tra | Python với `csv`/`pandas`, hoặc ngôn ngữ có CSV parser | Thư viện xử lý trường và quy tắc định dạng đúng |
| Gọi API nhiều bước, xác thực, retry, timeout, phân trang | Python, JavaScript/TypeScript, Go… | Thư viện HTTP, logging, test và xử lý lỗi tốt |
| CLI nhiều subcommand, configuration, state, test | Python, Go, Rust, Node.js… | Cấu trúc chương trình và khả năng đóng gói |
| Dịch vụ dài hạn, xử lý đồng thời cao, hiệu năng ổn định | Go, Rust, Java, .NET… tùy ràng buộc | Mô hình runtime/concurrency phù hợp hơn với dịch vụ |
| Quản trị Windows, Active Directory, Microsoft services | PowerShell | Có cmdlet và object model chuyên biệt |
| Truy vấn, tổng hợp nhiều dữ liệu dạng bảng lớn | SQL hoặc data engine phù hợp | Truy vấn khai báo, tối ưu hóa và xử lý tập dữ liệu |

Bảng này là **điểm xuất phát** chứ không phải quy tắc tuyệt đối. Python không mặc định tốt hơn shell trong một pipeline `grep` ngắn; Go không mặc định cần thiết cho mọi CLI; và PowerShell không chỉ dùng trên Windows. Hãy chọn theo dữ liệu, độ phức tạp, yêu cầu triển khai và khả năng bảo trì thực tế.

## 9. Ví dụ chuyển phần xử lý CSV sang Python, giữ shell để điều phối

Giả sử một tác vụ nhận file bán hàng `sales.csv` có các cột `name`, `region`, `amount`. Yêu cầu là tổng số tiền theo vùng. Tên khách hàng có thể chứa dấu phẩy hoặc xuống dòng; số tiền cần giữ độ chính xác thập phân.

Dữ liệu ví dụ:

~~~csv
name,region,amount
"Trần, An",Bắc,120.50
Bình,Nam,90
Chi,Bắc,30.25
~~~

Dùng `cut -d,` để lấy cột sẽ sai với trường `name` có dấu phẩy. Thay vào đó, đặt nghiệp vụ và parser vào `sum_sales.py`:

~~~python
import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

source = Path(sys.argv[1])
totals = defaultdict(lambda: Decimal("0"))

with source.open("r", encoding="utf-8-sig", newline="") as stream:
    reader = csv.DictReader(stream)

    required = {"name", "region", "amount"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError("CSV thiếu cột name, region hoặc amount")

    for row_number, row in enumerate(reader, start=2):
        try:
            region = row["region"]
            amount = Decimal(row["amount"])
            if not region:
                raise ValueError("Thiếu region")
            totals[region] += amount
        except (InvalidOperation, TypeError, KeyError, ValueError) as exc:
            raise ValueError(f"Dữ liệu sai ở bản ghi {row_number}") from exc

# Ghi Decimal thành chuỗi JSON để giữ chính xác thập phân.
result = {region: str(total) for region, total in sorted(totals.items())}
print(json.dumps(result, ensure_ascii=False, indent=2))
~~~

Lưu ý `row_number` trong đoạn code là **số thứ tự bản ghi dữ liệu giả định sau header**, không bảo đảm trùng số dòng vật lý nếu một trường CSV chứa xuống dòng. Nếu cần báo dòng vật lý, dùng thông tin vị trí từ CSV reader. Chương trình cũng giả định số tiền dùng dấu chấm thập phân và không có đơn vị tiền; dữ liệu thực tế cần quy ước và xác thực bổ sung.

Shell gọi chương trình với đường dẫn có khoảng trắng, xử lý chuyển hướng và đánh giá mã thoát:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

input_file=$1
output_file=$2

python3 sum_sales.py "$input_file" > "$output_file"
printf 'Đã ghi báo cáo vào %s\n' "$output_file"
~~~

Lệnh chạy:

~~~bash
bash export_report.sh "./data/sales 2026.csv" "./reports/summary.json"
~~~

Đầu ra dự kiến:

~~~json
{
  "Bắc": "150.75",
  "Nam": "90"
}
~~~

Với hệ thống thực tế, nên bổ sung kiểm tra tham số, thư mục đích, ghi file tạm rồi đổi tên khi thành công, test trường rỗng/âm/không hợp lệ, quy tắc encoding và cách báo lỗi. Ví dụ này cho thấy **ranh giới trách nhiệm**: shell làm tốt phần gọi chương trình và nối luồng; Python làm tốt phần đọc CSV, áp dụng quy tắc và tạo JSON hợp lệ.

## 10. Cây quyết định thực dụng

Khi chuẩn bị viết một script mới, trả lời theo thứ tự:

1. **Tác vụ chủ yếu là gọi lệnh hay xử lý dữ liệu?** Nếu là gọi lệnh với ít nhánh, bắt đầu bằng shell; nếu là xử lý nhiều bản ghi có schema, tìm parser/thư viện thích hợp.
2. **Dữ liệu có cấu trúc và có trường hợp biên không?** JSON, CSV, XML, Unicode, binary hoặc dữ liệu không tin cậy thường cần parser đúng định dạng.
3. **Cần xử lý lỗi, retry, phục hồi hoặc kiểm thử đến mức nào?** Càng nhiều trạng thái và nhánh lỗi, lợi thế của ngôn ngữ có cấu trúc càng lớn.
4. **Chạy trên môi trường nào?** Chốt rõ Bash version, POSIX `sh`, PowerShell version, GNU/BSD utilities, Windows/Linux/macOS và runtime cần cài.
5. **Nút thắt hiệu năng nằm ở đâu?** Đo trước khi đổi ngôn ngữ: số lần tạo process, I/O, bộ nhớ, mạng hay thuật toán.
6. **Ai sẽ duy trì trong sáu tháng tới?** Ưu tiên công cụ nhóm có thể đọc, kiểm thử và vận hành.

Nếu phần shell chỉ còn một lớp gọi CLI, ghi log và chuyển mã thoát, đó thường là kiến trúc hợp lý. Nếu một đoạn shell ngày càng dài chỉ để dựng object, tách chuỗi và vá trường hợp biên, nên trích phần đó sang một chương trình hoặc công cụ chuyên dụng.

## 11. Tình huống tự luyện

**Tình huống A — Dọn log hàng ngày.** Bạn cần chọn file `.log` cũ hơn một ngưỡng, hiển thị danh sách dự kiến xóa, sau đó xóa theo chính sách đã duyệt. Có thể bắt đầu với shell và công cụ filesystem, nhưng phải kiểm tra đường dẫn, loại file, độ tuổi, quyền, chế độ dry-run và kết quả từng thao tác. Tránh xây đường dẫn bằng cách tách output `ls`.

**Tình huống B — Nhập CSV từ đối tác.** File có cột chứa dấu phẩy, quote, newline, encoding khác nhau; cần kiểm tra schema, đối chiếu mã khách hàng và báo chi tiết lỗi từng bản ghi. Nên dùng CSV parser của Python hoặc ngôn ngữ ứng dụng phù hợp; shell có thể phụ trách chạy tác vụ theo lịch.

**Tình huống C — Tổng hợp log lớn.** Nếu log có một dòng trên mỗi sự kiện và chỉ cần đếm mẫu đơn giản, `awk`/`grep` có thể đủ. Nếu log là JSON Lines nhiều schema, cần join, thống kê theo cửa sổ thời gian và lưu trạng thái, nên dùng parser JSON và công cụ xử lý dữ liệu. Hãy đo dung lượng, thời gian và giới hạn RAM trước khi quyết định.

**Tình huống D — CLI triển khai chạy trên Windows và Linux.** Tác vụ có nhiều subcommand, retry, xác thực, tải file, rollback và cấu hình theo môi trường. Cân nhắc triển khai CLI bằng ngôn ngữ đa nền tảng, còn Bash/PowerShell chỉ là wrapper phù hợp từng hệ thống.

## 12. Ghi nhớ

Shell rất hiệu quả khi làm **chất kết dính giữa các chương trình** và thao tác trực tiếp với môi trường hệ điều hành. Điểm giới hạn lớn nhất xuất hiện khi dữ liệu cần parser thực thụ, logic nghiệp vụ dài, xử lý lỗi phức tạp, yêu cầu kiểm thử cao, triển khai đa nền tảng hoặc tác vụ chạy lâu. Lựa chọn tốt là xác định ranh giới: dùng shell cho **điều phối, đường dẫn, môi trường, pipeline, mã thoát**, và dùng công cụ/ngôn ngữ có cấu trúc cho **mô hình dữ liệu, thuật toán và trạng thái ứng dụng**.

Kỹ năng cốt lõi không phải viết mọi thứ bằng một shell, mà là biết shell đang làm tốt phần nào và chủ động giao phần còn lại cho công cụ phù hợp.
