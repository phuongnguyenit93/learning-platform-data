# Quy tắc đặt tên và tham chiếu biến theo ngôn ngữ

Một kỹ sư có thể viết `PATH="$HOME/bin:$PATH"` trong Bash, `$env:PATH` trong PowerShell, `%PATH%` trong Command Prompt và `os.environ["PATH"]` trong Python để làm việc với biến môi trường. Các cách viết trông giống nhau về mục đích nhưng thuộc **những ngôn ngữ có cú pháp, quy tắc tên và phạm vi khác nhau**. Sao chép công thức từ shell này sang shell khác có thể gây lỗi cú pháp, mất giá trị biến hoặc truyền sai đối số cho chương trình CLI.

Bài học thuộc chương **Biến và phạm vi** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Trọng tâm là **đặt tên, gán giá trị, tham chiếu biến và phân biệt biến nội bộ với biến môi trường**; từ đó viết script Bash/PowerShell rõ ràng, dùng đường dẫn có quoting, cấu hình `PATH` và kiểm tra quá trình thực thi an toàn. Những ví dụ về `cmd.exe` và Python giúp nhận diện sự khác biệt khi chuyển qua môi trường khác.

> **Phạm vi:** Phần quy tắc Bash áp dụng cho Bash; phần PowerShell áp dụng cho cú pháp PowerShell hiện đại, trừ khi ghi chú khác. POSIX `sh`, Zsh, `cmd.exe` và Python có quy tắc riêng. Không có một cú pháp tham chiếu biến dùng chung cho tất cả các shell.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

- Đặt tên và gán biến đúng cú pháp trong Bash, PowerShell, `cmd.exe` và Python.
- Sử dụng cách tham chiếu thích hợp: `$name`, `${name}`, `$env:NAME`, `%NAME%` hoặc tên biến Python.
- Phân biệt **biến shell**, **biến môi trường**, **tham số script** và **biến tự động/đặc biệt**.
- Giải thích vì sao dấu nháy, dấu ngoặc nhọn, phân tách từ và nội suy ảnh hưởng đến giá trị khi truyền cho CLI.
- Nhận diện phạm vi biến trong hàm, script, subshell và tiến trình con; hiểu cách `export` hoặc `$env:` liên quan đến kế thừa môi trường.
- Tránh các lỗi phổ biến với đường dẫn chứa khoảng trắng, giá trị rỗng, tên trùng biến đặc biệt và các script chuyển giữa Bash/PowerShell.

## 2. Biến là gì, và vì sao cú pháp phụ thuộc ngôn ngữ?

**Biến** là một tên dùng để tham chiếu đến giá trị trong một ngữ cảnh thực thi. Đối với shell, giá trị có thể dùng để cấu hình lệnh, lưu đường dẫn, đếm lần thử hoặc chọn chế độ chạy script. Tuy nhiên:

- **Ngôn ngữ** quyết định một tên biến hợp lệ hay không và cú pháp dùng để gán/đọc tên đó.
- **Phạm vi (scope)** quyết định từ đâu có thể tham chiếu hoặc sửa biến.
- **Môi trường tiến trình (process environment)** quyết định biến nào được chuyển sang chương trình con; đây không phải toàn bộ biến nội bộ của shell.
- **Dòng lệnh/CLI** nhận các đối số sau khi shell xử lý biểu thức biến; CLI thường không biết người dùng đã viết dấu `$` hay dấu nháy nào.

Ví dụ cùng mục đích lưu tên một thư mục:

~~~bash
# Bash
project_dir="/home/lan/my project"
printf '%s\n' "$project_dir"
~~~

~~~powershell
# PowerShell
$projectDir = 'C:\Work\my project'
Write-Output $projectDir
~~~

~~~bat
:: cmd.exe — áp dụng cho file .bat hoặc .cmd
set "PROJECT_DIR=C:\Work\my project"
echo %PROJECT_DIR%
~~~

~~~python
# Python
project_dir = "/home/lan/my project"
print(project_dir)
~~~

Các đoạn trên lưu giá trị tương tự, nhưng **dấu `=`, dấu `$`, dấu `%` và cách đọc biến không tương đương**. Bash không viết `$` ở phía trái lệnh gán thông thường; PowerShell lại cần `$` để xác định biến. Python đọc trực tiếp bằng tên biến, không có ký hiệu đánh dấu biến chung như shell.

## 3. Bảng đối chiếu nhanh theo ngôn ngữ

| Tác vụ | Bash | PowerShell | `cmd.exe` | Python |
| --- | --- | --- | --- | --- |
| Tạo/gán biến | `name="Lan"` | `$name = "Lan"` | `set "name=Lan"` | `name = "Lan"` |
| Đọc giá trị | `"$name"` | `$name` | `%name%` | `name` |
| Phân định ranh giới tên | `"${name}_01"` | `"${name}_01"` | `%name%_01` | `f"${name}_01"` |
| Đọc PATH môi trường | `"$PATH"` | `$env:PATH` | `%PATH%` | `os.environ["PATH"]` |
| Phân biệt chữ hoa/thường | Có | Tên biến PowerShell thường không phân biệt | Tên môi trường Windows thường không phân biệt | Có |
| Tham số vị trí phổ biến | `"$1"`, `"$@"` | `param(...)`, `$args` | `%1`, `%*` | `sys.argv`, `argparse` |
| Phạm vi cục bộ trong hàm | `local name=...` (Bash) | Biến tạo trong phạm vi hàm, hoặc `$local:name` | Không có cơ chế giống Bash `local` | Biến cục bộ của hàm |

Bảng chỉ mô tả các mẫu thông dụng. Trong PowerShell, tên biến thường **không phân biệt hoa/thường**, nhưng **tên biến môi trường trên Unix-like có phân biệt** theo cách hệ điều hành quản lý. Trong Command Prompt, cú pháp mở rộng biến bên trong khối lệnh có thể khác theo **thời điểm mở rộng**.

## 4. Quy tắc đặt tên biến trong Bash

### Tên hợp lệ, dễ bảo trì

Để có tên Bash thông dụng và có tính di động tốt, dùng mẫu:

~~~text
[A-Za-z_][A-Za-z0-9_]*
~~~

Nghĩa là ký tự đầu tiên là chữ cái ASCII hoặc dấu gạch dưới `_`, các ký tự tiếp theo là chữ cái, chữ số hoặc `_`. Bash có thể xử lý một số ký tự chữ cái khác tùy locale; với script dùng chung, quy tắc ASCII trên dễ dự đoán nhất.

| Tên | Có nên dùng trong Bash? | Giải thích |
| --- | --- | --- |
| `user_name` | Có | Chữ thường và `_` rõ ràng |
| `MAX_RETRIES` | Có | Tên thường dùng cho hằng cấu hình / biến môi trường |
| `_cached_value` | Có | Bắt đầu bằng `_` |
| `item2` | Có | Chữ số xuất hiện sau ký tự đầu |
| `2item` | Không | Tên thông thường không được bắt đầu bằng số |
| `user-name` | Không | Dấu `-` không thuộc dạng tên biến Bash chuẩn |
| `user name` | Không | Khoảng trắng chia tách từ trong cú pháp shell |
| `PATH` và `path` | Là hai biến khác nhau | Bash phân biệt hoa/thường |

Bash phân biệt chữ hoa/thường:

~~~bash
name="Lan"
NAME="Minh"

printf '%s\n' "$name"  # Lan
printf '%s\n' "$NAME"  # Minh
~~~

**Quy ước dễ đọc:** dùng `snake_case` cho biến nội bộ (`repo_dir`, `retry_count`) và dùng chữ hoa cho biến môi trường hoặc giá trị cấu hình mà dự án quy ước (`APP_MODE`, `LOG_LEVEL`). Đây là **quy ước thiết kế**, không phải yêu cầu cú pháp của Bash. Không đặt tên tùy tiện trùng `PATH`, `HOME`, `IFS`, `SHELL` hoặc biến đặc biệt nếu không có chủ đích, vì có thể làm thay đổi hành vi shell và chương trình khác.

### Gán biến không có dấu cách quanh `=`

~~~bash
repo_dir="/tmp/my project"   # Đúng
retry_count=3                # Đúng
empty_value=                 # Đúng: chuỗi rỗng

# Sai mục đích nếu muốn gán biến:
# repo_dir = "/tmp/my project"
~~~

Với `repo_dir = "..."`, Bash coi `repo_dir` là **tên lệnh** và phần còn lại là đối số; đây không phải phép gán. Khi gán chuỗi thông thường, **không đặt `$` trước tên phía trái**:

~~~bash
name="Lan"    # Đúng
# $name="Lan"  # Sai cách viết phép gán thông thường
~~~

### Tham chiếu bằng `$name` và `${name}`

~~~bash
name="Lan"
printf 'Xin chao %s\n' "$name"
printf 'Tai khoan: %s\n' "${name}_dev"
~~~

Trong Bash, cả `$name` và `${name}` đều đọc biến `name`. Dùng `${name}` khi cần **phân tách tên biến với ký tự tiếp theo**:

~~~bash
prefix="app"

printf '%s\n' "$prefix.log"   # app.log
printf '%s\n' "${prefix}_log" # app_log
~~~

Nếu viết `"$prefix_log"`, Bash sẽ tìm **một biến khác** tên `prefix_log`. Vì vậy dấu ngoặc nhọn giúp tránh lỗi khi ghép tên tệp hoặc chuỗi.

Các dạng `${name:-default}` hay `${name:?message}` cũng là cú pháp **parameter expansion** của Bash, không chỉ dấu ngoặc trang trí. Chúng sẽ được sử dụng ở phần sau.

## 5. Tham chiếu biến Bash luôn gắn với quoting

Trong Bash, biến **không chứa sẵn dấu nháy của shell**. Dấu nháy là cú pháp đặt quanh biểu thức khi đọc biến hoặc tạo đối số.

~~~bash
file="/tmp/my logs/app.log"

# Một đối số: an toàn với khoảng trắng.
cat -- "$file"

# Có thể bị tách thành nhiều đối số do word splitting.
cat -- $file
~~~

Ở trường hợp thứ hai, giá trị có thể bị **word splitting** và **pathname expansion** sau khi mở rộng biến, làm CLI nhận sai số lượng đối số hoặc tên tệp. Giữ `"$file"` thành một đối số là nguyên tắc quan trọng khi xử lý đường dẫn và dữ liệu có nguồn gốc từ người dùng.

So sánh dấu nháy đơn và kép:

~~~bash
user_name="Lan"

printf '%s\n' "$user_name"  # Lan
printf '%s\n' '$user_name'  # $user_name
~~~

**Nháy kép** cho phép mở rộng biến trong Bash nhưng bảo vệ ranh giới đối số trong trường hợp thông thường. **Nháy đơn** giữ các ký tự bên trong nguyên văn (không mở rộng `$user_name`).

Dùng `printf` với chuỗi định dạng cố định khi xuất dữ liệu có thể chứa ký tự đặc biệt:

~~~bash
value="-n"
printf '%s\n' "$value"
~~~

Cách này tránh sự khác biệt của `echo` giữa các shell khi dữ liệu bắt đầu bằng `-n` hoặc có ký tự escape.

### Ranh giới giữa cú pháp shell và tham số CLI

~~~bash
grep -n -- "$pattern" "$file"
~~~

Ở đây:

- `"$pattern"` và `"$file"` được **Bash mở rộng** thành các đối số.
- `-n` và `--` được **grep hiểu** theo quy tắc CLI của grep.
- `--` giúp grep nhận mẫu bắt đầu bằng `-` như dữ liệu; không phải mọi CLI đều hỗ trợ quy ước này.
- Dấu nháy không chuyển nguyên vẹn vào giá trị đối số, trừ khi chính bạn tạo ký tự dấu nháy như một phần dữ liệu.

Đừng dùng `eval` để “mở rộng lại” biến chứa câu lệnh; việc xử lý dữ liệu thành mã shell lần nữa dễ làm sai quoting và có thể khiến đầu vào không tin cậy được thực thi như lệnh.

## 6. Giá trị chưa đặt, giá trị rỗng và cú pháp mở rộng Bash

Bash có sự khác biệt giữa **biến chưa được gán (unset)** và **biến đã được gán chuỗi rỗng**. Các toán tử mở rộng giúp viết script kiểm tra cấu hình rõ ràng.

Giả sử:

~~~bash
unset optional_name
empty_name=""
user_name="Lan"
~~~

| Cú pháp Bash | Khi nào dùng giá trị thay thế? | Với biến unset | Với biến được gán `""` |
| --- | --- | --- | --- |
| `${x-default}` | Chỉ khi `x` chưa được gán | `default` | Chuỗi rỗng |
| `${x:-default}` | Khi `x` chưa được gán **hoặc** rỗng | `default` | `default` |
| `${x+yes}` | Khi `x` đã được gán | Chuỗi rỗng | `yes` |
| `${x:+yes}` | Khi `x` đã được gán **và không rỗng** | Chuỗi rỗng | Chuỗi rỗng |
| `${x:?message}` | Báo lỗi nếu `x` unset hoặc rỗng | Báo lỗi | Báo lỗi |

Ví dụ:

~~~bash
log_level="${LOG_LEVEL:-info}"
printf 'Log level: %s\n' "$log_level"

: "${PROJECT_ROOT:?Hay thiet lap PROJECT_ROOT truoc khi chay}"
~~~

Lệnh `:` là builtin không làm gì; phần mở rộng `${PROJECT_ROOT:?…}` đảm bảo script dừng với thông báo nếu giá trị không có hoặc rỗng. Với các biến chưa đặt, dùng cơ chế thay thế tường minh này thường rõ ràng hơn dựa vào giả định môi trường luôn có sẵn.

Khi bật:

~~~bash
set -u
~~~

Bash có thể báo lỗi khi mở rộng một số biến chưa đặt; cần thiết kế biểu thức `${x:-default}`, `${x-}` hoặc kiểm tra trước khi đọc những giá trị tùy chọn. `set -u` giúp phát hiện lỗi chính tả tên biến, nhưng không tự xác nhận dữ liệu có hợp lệ cho CLI hay không.

## 7. Biến đặc biệt và tham số vị trí trong Bash

Một số biểu thức bắt đầu bằng `$` **không phải tên biến thông thường**:

| Biểu thức | Ý nghĩa trong Bash |
| --- | --- |
| `$0` | Tên được dùng để gọi shell/script theo ngữ cảnh |
| `$1`, `$2`, ... | Các tham số vị trí |
| `${10}` | Tham số vị trí số 10; cần dấu ngoặc nhọn để phân định |
| `$#` | Số tham số vị trí hiện có |
| `"$@"` | Mỗi tham số vị trí trở thành một đối số riêng |
| `"$*"` | Gộp các tham số thành một chuỗi bên trong dấu nháy kép |
| `$?` | Mã thoát của pipeline/lệnh gần nhất |
| `$$` | PID của shell theo quy tắc Bash; trong subshell có chi tiết cần phân biệt với `BASHPID` |
| `$!` | PID của job chạy nền gần nhất theo ngữ cảnh |
| `$-` | Cờ shell hiện hành; `i` thường biểu thị shell tương tác |

Ví dụ wrapper:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# < 1 )); then
  printf 'Cach dung: %s LENH [DOI_SO...]\n' "$0" >&2
  exit 2
fi

exec "$@"
~~~

Ở đây `"$@"` giữ nguyên **ranh giới từng đối số** từ người gọi. Ví dụ `bash wrapper.sh printf '%s\n' "hello world"` chuyển đúng chuỗi `hello world` thành một đối số. Với wrapper phải cho phép chạy chương trình được chỉ định từ bên ngoài, cần kiểm soát đầu vào và giới hạn chương trình được gọi theo mục đích sử dụng; ví dụ này chỉ dùng để minh họa kỹ thuật.

**Lưu ý:** `$?` trong Bash là **số mã thoát** (thường `0` cho thành công); ở PowerShell, `$?` là **Boolean**. Cùng một ký hiệu nhưng không cùng ngữ nghĩa.

## 8. Phạm vi biến trong Bash: global, local, export và subshell

Cần phân biệt **phạm vi trong cùng shell** với **kế thừa sang tiến trình con**.

### Biến shell và biến `local`

Mặc định, biến đặt ở mức shell có thể được tham chiếu trong các hàm của cùng tiến trình, trừ khi có biến cục bộ cùng tên che khuất nó.

~~~bash
mode="outside"

show_mode() {
  local mode="inside"
  printf 'Trong ham: %s\n' "$mode"
}

show_mode
printf 'Ben ngoai: %s\n' "$mode"
~~~

Kết quả:

~~~text
Trong ham: inside
Ben ngoai: outside
~~~

`local` là **builtin của Bash**, dùng trong hàm để tạo biến có phạm vi cục bộ. Cần lưu ý Bash có những đặc điểm **dynamic scoping** của biến cục bộ trong lời gọi hàm lồng nhau: hàm được gọi từ một hàm khác có thể truy cập biến `local` của hàm gọi khi không có biến cùng tên che khuất. Điều này khác với các ngôn ngữ dùng lexical scope như Python.

~~~bash
outer() {
  local task_id="A42"
  inner
}

inner() {
  printf 'task=%s\n' "$task_id"
}

outer  # task=A42 trong trường hợp minh họa này.
~~~

Để tránh phụ thuộc khó theo dõi, nên **truyền tham số cho hàm** nếu dữ liệu thuộc đầu vào của hàm:

~~~bash
inner() {
  local task_id=$1
  printf 'task=%s\n' "$task_id"
}

outer() {
  local task_id="A42"
  inner "$task_id"
}
~~~

### `export` không có nghĩa “biến toàn cục”

~~~bash
private_value="only-this-shell"
export shared_value="child-can-read"

bash -c 'printf "private=<%s> shared=<%s>\n" "$private_value" "$shared_value"'
~~~

Thông thường kết quả:

~~~text
private=<> shared=<child-can-read>
~~~

`private_value` tồn tại trong shell cha nhưng **chưa export**; Bash con không nhận nó dưới dạng biến môi trường. `shared_value` được đánh dấu export và chuyển vào **môi trường của tiến trình con**.

`export` điều khiển **kế thừa sang tiến trình con**, không thay thế `local`. Ví dụ một biến cục bộ trong hàm cũng có thể được export cho chương trình được gọi từ hàm ấy, theo phạm vi tồn tại của nó.

### Gán biến cho một lệnh

~~~bash
APP_MODE=test python3 app.py
~~~

Đây là cú pháp Bash/POSIX shell thông dụng để đưa `APP_MODE=test` vào môi trường của **lệnh cụ thể** mà không cần `export APP_MODE` vĩnh viễn trong shell cha. Phù hợp với chạy thử một CLI hoặc thay đổi cấu hình tạm thời.

### Subshell và script riêng

~~~bash
count=1
( count=2; printf 'Trong subshell: %s\n' "$count" )
printf 'Shell cha: %s\n' "$count"
~~~

Kết quả:

~~~text
Trong subshell: 2
Shell cha: 1
~~~

Dấu `( ... )` tạo **subshell environment**, nên gán biến bên trong không quay lại shell cha. Tương tự, gọi `bash child.sh` chạy một Bash riêng; còn `source child.sh` (hoặc `. child.sh`) thực thi mã **trong shell hiện tại**, có thể thay đổi biến cha. Chỉ source tệp đáng tin cậy vì mã của nó được thực thi với trạng thái và quyền của shell hiện tại.

### Sơ đồ từ biến shell đến biến môi trường

~~~mermaid
flowchart TD
    A["Shell cha: biến nội bộ"] --> B{"Có export?"}
    B -->|Không| C["Tiến trình con không nhận biến đó qua môi trường"]
    B -->|Có| D["Đưa tên và giá trị vào environment của tiến trình con"]
    D --> E["Tiến trình con bắt đầu"]
    E --> F["Con có bản môi trường của chính nó"]
    F --> G["Con sửa biến: không tự sửa môi trường của cha"]
~~~

Trên đa số môi trường, tiến trình con nhận các giá trị môi trường lúc khởi chạy. Thay đổi môi trường trong một tiến trình con **không tự quay về** sửa các biến môi trường của tiến trình cha.

## 9. Mảng và cú pháp tham chiếu Bash

Bash hỗ trợ **indexed array** và **associative array**, là những tính năng không nên áp dụng nguyên vào POSIX `sh`.

~~~bash
files=("a.log" "error log.txt" "c.log")

printf 'Phan tu dau: %s\n' "${files[0]}"
printf 'So phan tu: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

`"${files[@]}"` truyền **từng phần tử mảng thành một từ riêng**, kể cả phần tử chứa khoảng trắng. Dùng `"$files"` thường chỉ tham chiếu phần tử đầu tiên trong mảng indexed và không thay thế được mẫu trên.

Mảng kết hợp:

~~~bash
declare -A port_by_service=(
  [api]=8080
  [metrics]=9090
)

service=api
printf '%s\n' "${port_by_service[$service]}"
~~~

`declare -A` là cú pháp Bash hỗ trợ mảng kết hợp; phiên bản Bash và môi trường chạy cần tương thích. Nếu nội dung biến là **danh sách đối số CLI**, ưu tiên lưu các thành phần thành mảng:

~~~bash
args=(-C "/home/lan/my project" status --short)
git "${args[@]}"
~~~

Cách này giữ được khoảng trắng và ranh giới đối số tốt hơn việc tạo một chuỗi `args="..."` rồi cố phân tích lại.

## 10. Quy tắc đặt tên và tham chiếu biến trong PowerShell

Trong PowerShell, cách thông dụng nhất để gán/đọc biến là **dùng dấu `$` ở cả hai phía**:

~~~powershell
$userName = 'Lan'
$retryCount = 3

Write-Output $userName
Write-Output $retryCount
~~~

Các tên như `$userName`, `$retryCount`, `$project_dir` dễ đọc và phù hợp quy ước. PowerShell cho phép nhiều hình thức tên biến hơn Bash, bao gồm những tên phải dùng cú pháp `${...}` để phân định:

~~~powershell
${project-name} = 'demo'
Write-Output ${project-name}
~~~

Không khuyến khích đặt tên chứa dấu cách, dấu gạch nối hoặc ký tự đặc biệt nếu không cần thiết; chúng khiến cú pháp trở nên khó đọc và dễ nhầm khi chia sẻ ví dụ với Bash.

**PowerShell thường không phân biệt chữ hoa/thường ở tên biến:**

~~~powershell
$Project = 'Alpha'
Write-Output $project  # Alpha
~~~

Điều này khác Bash. Riêng **biến môi trường** được truy cập qua `Env:` tuân theo đặc điểm hệ điều hành: trên Unix-like, `PATH` và `Path` có thể là hai tên khác nhau; trên Windows, tên biến môi trường nhìn chung không phân biệt hoa/thường.

### Dấu ngoặc nhọn và biểu thức con khi nội suy

~~~powershell
$name = 'Lan'
Write-Output "Xin chao $name"
Write-Output 'Xin chao $name'
Write-Output "${name}_dev"
~~~

Trong PowerShell, chuỗi **nháy kép** cho phép nội suy biến, chuỗi **nháy đơn** giữ phần lớn nội dung nguyên văn. `${name}` giúp xác định rõ tên biến khi ghép chuỗi.

Khi cần nội suy **thuộc tính** hoặc biểu thức thay vì chỉ tên biến đơn giản, dùng `$(...)`:

~~~powershell
$user = [pscustomobject]@{ Name = 'Lan'; Role = 'Admin' }

Write-Output "Ten: $($user.Name)"
Write-Output "Vai tro: $($user.Role)"
~~~

Không mặc định `"$user.Name"` sẽ tự lấy thuộc tính `Name`; với chuỗi nội suy, PowerShell cần subexpression cho thao tác đọc thuộc tính/phép tính.

Một ví dụ dễ sai với dấu hai chấm:

~~~powershell
$hostName = 'server01'
Write-Output "May chu ${hostName}: da san sang"
~~~

Dấu ngoặc nhọn tránh mơ hồ giữa ranh giới tên biến và cú pháp scope/drive có dấu `:` trong PowerShell.

## 11. Scope trong PowerShell: local, script, global và biến môi trường

PowerShell có các **scope** trong cùng phiên PowerShell; trong ngữ cảnh thường gặp có:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `$local:name` | Tham chiếu tên ở scope hiện tại |
| `$script:name` | Tham chiếu tên ở script scope |
| `$global:name` | Tham chiếu tên ở global scope của session hiện tại |
| `$private:name` | Tên có tính chất private trong phạm vi, giới hạn tra cứu từ child scope |
| `$env:NAME` | Truy cập **biến môi trường**, qua Environment provider |
| `$using:name` | Tham chiếu giá trị từ ngữ cảnh gọi trong các cơ chế hỗ trợ, chẳng hạn remoting hoặc một số lệnh chạy song song |

**`$env:NAME` không phải scope của biến PowerShell thông thường.** Nó là cách truy cập biến môi trường của tiến trình. Tên thường như `$PATH` không tự động cho bạn giá trị `PATH` của môi trường; muốn đọc PATH hãy dùng `$env:PATH`.

### Gán trong hàm và phạm vi cha

~~~powershell
$count = 10

function Test-Count {
    $count = 20
    Write-Output "Trong ham: $count"
}

Test-Count
Write-Output "Ben ngoai: $count"
~~~

Thông thường bạn sẽ thấy:

~~~text
Trong ham: 20
Ben ngoai: 10
~~~

Khi gán `$count = 20` trong scope của hàm, PowerShell tạo/sửa biến ở phạm vi cục bộ của hàm thay vì tự thay đổi biến cùng tên của scope cha. Tuy vậy, tra cứu biến PowerShell có thể tìm trong **scope cha** khi biến chưa có trong scope hiện tại; đây là lý do cần chủ động truyền tham số và tránh phụ thuộc biến bên ngoài.

Nếu thật sự muốn cập nhật biến ở script scope:

~~~powershell
$script:attemptCount = 0

function Increment-AttemptCount {
    $script:attemptCount++
}

Increment-AttemptCount
Write-Output $script:attemptCount
~~~

Dùng `$global:` cẩn trọng vì biến có thể bị các đoạn script khác trong phiên sử dụng cùng tên. Trong module hoặc script có nhiều chức năng, chọn tham số/hàm trả giá trị thường dễ kiểm tra hơn sửa global state.

### Tham số của script và function

PowerShell ưu tiên khai báo tham số rõ ràng bằng `param`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,

    [int]$RetryCount = 3
)

Write-Output "Project: $ProjectRoot"
Write-Output "Retry: $RetryCount"
~~~

Nếu lưu thành `run.ps1` và gọi:

~~~powershell
./run.ps1 -ProjectRoot 'C:\Work\my project' -RetryCount 5
~~~

PowerShell tự ràng buộc tham số theo tên. `$args` có thể chứa những đối số vị trí không được ràng buộc qua tham số đã khai báo, nhưng không thay thế cho thiết kế `param` rõ ràng ở script/CLI cần bảo trì.

### Chạy script khác và dot-sourcing

~~~powershell
& ./setup.ps1   # Gọi script trong child scope theo cơ chế PowerShell.
. ./setup.ps1   # Dot-source, thực thi trong scope hiện tại.
~~~

Dot-sourcing giúp hàm, alias hoặc biến do script định nghĩa có thể ảnh hưởng scope gọi. Hãy chỉ dot-source tệp tin cậy. Ký hiệu `.` trong ví dụ là toán tử dot-source, **không phải** tham chiếu thư mục cha.

## 12. Biến môi trường trong PowerShell

Với môi trường tiến trình trong PowerShell:

~~~powershell
$env:APP_MODE = 'test'
Write-Output $env:APP_MODE
Write-Output $env:PATH
~~~

Giá trị `$env:APP_MODE` có thể được tiến trình con kế thừa:

~~~powershell
$env:APP_MODE = 'test'
& python --version
~~~

Lời gọi `python --version` chỉ minh họa cơ chế khởi chạy; bản thân Python không nhất thiết sử dụng `APP_MODE`. Với biến môi trường, **tiến trình con nhận giá trị tại thời điểm khởi chạy**; thay đổi biến trong tiến trình con không tự sửa biến của tiến trình PowerShell cha.

Để thay PATH tạm thời cho **một phiên PowerShell**, có thể dùng:

~~~powershell
$oldPath = $env:PATH

try {
    $env:PATH = 'C:\Tools;' + $env:PATH
    # Chay cong cu can PATH moi tai day.
}
finally {
    $env:PATH = $oldPath
}
~~~

Ví dụ trên dùng dấu `;` để phân tách PATH theo quy ước Windows. Trên Unix-like, dấu phân tách PATH thường là dấu `:`. Mã đa nền tảng có thể dùng:

~~~powershell
$separator = [System.IO.Path]::PathSeparator
$env:PATH = '/opt/tools' + $separator + $env:PATH
~~~

Đoạn này minh họa phép nối, nhưng chỉ hợp lý khi `/opt/tools` là đường dẫn hợp lệ trên hệ đang chạy. Khi cập nhật PATH, cần tránh ghi đè toàn bộ giá trị có sẵn hoặc thêm trùng nhiều lần.

**Không nhầm** `$env:PATH` (biến môi trường) với `$PATH` (biến PowerShell thường, nếu tồn tại).

## 13. Đối chiếu `cmd.exe`: dấu phần trăm và delayed expansion

Trong Windows Command Prompt, lệnh gán quen thuộc là:

~~~bat
set "PROJECT_ROOT=C:\Work\my project"
echo %PROJECT_ROOT%
~~~

Dấu nháy của `set "NAME=value"` bao quanh phép gán để tránh vô tình lưu khoảng trắng ở cuối giá trị. Tham chiếu `%PROJECT_ROOT%` dùng hai dấu phần trăm. Một tệp batch có các tham số như `%1` (tham số đầu) và `%*` (toàn bộ tham số của batch).

Khác biệt dễ gây lỗi: **`cmd.exe` có thể mở rộng biến dạng `%NAME%` ngay khi phân tích toàn bộ khối lệnh**, không nhất thiết sau từng lệnh bên trong khối:

~~~bat
@echo off
set "COUNT=1"
(
    set "COUNT=2"
    echo %COUNT%
)
~~~

Đầu ra có thể là `1` vì `%COUNT%` được mở rộng trước khi `set "COUNT=2"` trong khối được thực thi. Nếu bật *delayed expansion*:

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=1"
(
    set "COUNT=2"
    echo !COUNT!
)
endlocal
~~~

Khi đó `!COUNT!` được mở rộng theo cơ chế delayed expansion và cho giá trị `2` trong ví dụ. Dù vậy, khi delayed expansion được bật, dấu `!` trong dữ liệu có thể gây vấn đề nếu không xử lý đúng. Không kích hoạt cơ chế này cho dữ liệu không tin cậy chỉ vì muốn thay thế mọi cách truy cập biến.

`setlocal` và `endlocal` giới hạn thay đổi môi trường trong kịch bản batch theo cơ chế của `cmd.exe`. Đây **không phải** cú pháp Bash `local` hoặc PowerShell `$local:`.

## 14. Đối chiếu Python: tên biến và biến môi trường là hai hệ khác nhau

Python cho phép đặt tên định danh theo ngữ pháp của Python, trong đó có tên Unicode hợp lệ, nhưng trong dự án đa công cụ thường nên dùng tên ASCII rõ ràng và phân biệt chữ hoa/thường:

~~~python
project_root = "/home/lan/my project"
Project_Root = "/home/lan/other project"

print(project_root)
print(Project_Root)
~~~

Hai biến trên **khác nhau**. Python không tự nội suy biến vào chuỗi thường:

~~~python
user_name = "Lan"

print("Xin chao {user_name}")   # In nguyen van {user_name}
print(f"Xin chao {user_name}")  # Xin chao Lan
~~~

`f"..."` là cú pháp nội suy của **Python**, không phải cú pháp Bash `${name}` hoặc PowerShell `$name`.

Biến môi trường được đọc và gán thông qua `os.environ`:

~~~python
import os

project_root = os.environ.get("PROJECT_ROOT", "/tmp/project")
os.environ["APP_MODE"] = "test"

print(project_root)
print(os.environ["APP_MODE"])
~~~

Một biến Python thông thường **không tự trở thành biến môi trường**. Muốn cấu hình môi trường cho một chương trình con:

~~~python
import os
import subprocess

env = os.environ.copy()
env["APP_MODE"] = "test"

subprocess.run(
    ["git", "status", "--short"],
    env=env,
    check=True,
)
~~~

`subprocess.run` nhận danh sách đối số, giúp giữ ranh giới của các đối số chứa khoảng trắng. Lệnh Git trong ví dụ không sử dụng `APP_MODE`; giá trị này chỉ dùng để minh họa cách chuyển biến môi trường.

Python dùng **lexical scope** trong hàm, có cú pháp `global` và `nonlocal` khi cần cập nhật biến ở phạm vi tương ứng. Điều này khác các quy tắc biến cục bộ/dynamic scoping của Bash và scope của PowerShell.

## 15. Ví dụ xuyên ngôn ngữ: truyền đường dẫn và cấu hình PATH

Tình huống: cần chạy Git trong thư mục dự án có dấu cách, đồng thời có thể bổ sung thư mục chứa chương trình CLI vào PATH.

### Bash

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir="${1:?Hay truyen thu muc Git}"
export PATH="$HOME/.local/bin:$PATH"

git -C "$repo_dir" status --short
~~~

Chạy:

~~~bash
bash check-repo.sh "/home/lan/my project"
~~~

Ở đây:

- `repo_dir` là tên biến Bash, được đọc bằng `"$repo_dir"`.
- `${1:?...}` kiểm tra tham số vị trí thứ nhất.
- `export PATH=...` đánh dấu PATH để được đưa vào môi trường tiến trình con.
- `"$repo_dir"` giữ toàn bộ đường dẫn thành **một đối số**.

### PowerShell

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoDir
)

$toolDir = Join-Path -Path $HOME -ChildPath '.local/bin'
$env:PATH = $toolDir + [System.IO.Path]::PathSeparator + $env:PATH

& git -C $RepoDir status --short

if ($LASTEXITCODE -ne 0) {
    throw "Git that bai voi ma $LASTEXITCODE"
}
~~~

Chạy:

~~~powershell
./check-repo.ps1 -RepoDir '/home/lan/my project'
~~~

Ví dụ PowerShell dùng đường dẫn Unix-like minh họa khi có PowerShell và Git trên Linux/macOS; trên Windows thay bằng thư mục hợp lệ, chẳng hạn `C:\Work\my project`. Trong PowerShell, `$RepoDir` được sử dụng trực tiếp như một giá trị đối số cho CLI. Với những trường hợp có dấu nháy phức tạp trong đối số native, cần kiểm tra cơ chế truyền đối số của phiên bản PowerShell thực tế.

**Khác biệt lỗi:** trong Bash, `$?` chứa **mã thoát** của lệnh vừa chạy; trong PowerShell, `$LASTEXITCODE` mới là biến chứa mã thoát chương trình native gần nhất, còn `$?` biểu thị trạng thái thành công dạng Boolean.

## 16. Những lỗi thường gặp và cách tự chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Bash báo `command not found` sau dòng `name = value` | Đặt khoảng trắng quanh `=`, khiến shell coi `name` là lệnh | Viết `name=value` |
| Bash báo lỗi `unbound variable` | Biến chưa được gán khi bật `set -u` | Kiểm tra tên biến, dùng `${name:-default}` khi thích hợp |
| Chương trình nhận hai đối số thay vì một đường dẫn | Dùng `$path` không có dấu nháy trong Bash | Truyền `"$path"` |
| Tạo chuỗi `${prefix}_log` nhưng không lấy được giá trị | Đọc nhầm thành `$prefix_log` | Dùng ngoặc nhọn để phân định tên |
| PowerShell in `.Name` thay vì nội dung thuộc tính | Nội suy thuộc tính sai | Dùng `"$($obj.Name)"` |
| PowerShell không thấy PATH qua `$PATH` | PATH môi trường nằm trong `Env:` | Dùng `$env:PATH` |
| Bash con không thấy biến đã gán | Biến shell chưa `export` | `export NAME` hoặc `NAME=value command` |
| Script PowerShell không thay đổi biến của caller | Script chạy trong scope riêng | Trả giá trị, dùng tham số hoặc dot-source có chủ đích |
| Batch in giá trị cũ trong khối lệnh | `%VAR%` mở rộng khi parse cả khối | Xem quy tắc delayed expansion và `!VAR!` |
| Truyền giá trị bắt đầu bằng `-` khiến CLI hiểu thành tùy chọn | Cách CLI phân tích đối số | Dùng `--` nếu CLI hỗ trợ hoặc cú pháp đường dẫn thích hợp |

### Quy trình kiểm tra ngắn gọn

1. **Đang dùng ngôn ngữ nào?** Bash, PowerShell, `cmd.exe` hay Python.
2. **Biến thuộc loại gì?** Biến nội bộ, biến môi trường, tham số script hay biến đặc biệt.
3. **Tên có hợp lệ không?** Kiểm tra dấu gạch nối, khoảng trắng, chữ hoa/thường và tên đã được dùng cho chức năng đặc biệt.
4. **Cú pháp tham chiếu có đúng không?** `"$name"`, `$env:NAME`, `%NAME%` và `os.environ[...]` không thể thay thế trực tiếp cho nhau.
5. **Phạm vi có đúng không?** Gán trong hàm, subshell, script khác hoặc tiến trình con không mặc nhiên thay đổi caller.
6. **Đối số có giữ ranh giới không?** Với Bash, quote biến; với Python, dùng danh sách đối số; với PowerShell, kiểm tra lệnh native trên phiên bản đang triển khai.
7. **Mã thoát ra sao?** Phân biệt `$?` của Bash với `$?` và `$LASTEXITCODE` của PowerShell trước khi kết luận công việc thành công.

## 17. Bài tập thực hành có đáp án

### Bài 1 — Chọn tên biến đúng

Cho danh sách `my_file`, `2files`, `MY_FILE`, `my-file`, `_temp`. Tên nào phù hợp với quy tắc ASCII an toàn cho Bash?

**Đáp án:** `my_file`, `MY_FILE`, `_temp`. `2files` bắt đầu bằng chữ số; `my-file` có dấu gạch nối. Bash coi `my_file` và `MY_FILE` là hai tên khác nhau.

### Bài 2 — Đọc tham số thành một chuỗi

Bạn nhận tham số Bash có giá trị `my report 2026.csv`. Hãy viết một lệnh in đúng giá trị và một lệnh chuyển nó tới chương trình `wc` để đếm số dòng.

**Đáp án tham khảo:**

~~~bash
file=$1
printf '%s\n' "$file"
wc -l -- "$file"
~~~

Dấu nháy quanh `"$file"` giữ khoảng trắng. `--` của `wc` giúp phân biệt tùy chọn với tên tệp bắt đầu bằng `-` trong những bản `wc` hỗ trợ; không bỏ qua kiểm tra lỗi khi file không tồn tại.

### Bài 3 — Phạm vi sau khi gọi script

Giả sử shell cha đặt `APP_MODE=dev` nhưng chưa `export`. Một Bash con chạy qua `bash -c 'echo "$APP_MODE"'` sẽ nhận gì? Nếu cha chạy `export APP_MODE` trước thì sao?

**Đáp án:** Khi chưa export, Bash con thông thường không có biến môi trường `APP_MODE` nên tham chiếu cho chuỗi rỗng (trừ khi có cấu hình khác); sau khi export, Bash con nhận `APP_MODE=dev`. Điều này không có nghĩa mọi thay đổi của Bash con quay lại shell cha.

### Bài 4 — Nội suy thuộc tính PowerShell

Với:

~~~powershell
$user = [pscustomobject]@{ Name = 'Lan'; Role = 'Dev' }
~~~

Hãy tạo chuỗi `Lan (Dev)`.

**Đáp án:**

~~~powershell
"$($user.Name) ($($user.Role))"
~~~

Ở đây hai biểu thức `$(...)` truy cập thuộc tính. Trong PowerShell, không dùng cú pháp f-string của Python hoặc `${user.Name}` của Bash để thay thế.

### Bài 5 — Lựa chọn cách cấu hình theo bối cảnh

Một script CI phải truyền `PROJECT_ROOT` đến chương trình CLI, trong khi alias `ll` chỉ để dùng trong terminal. Bạn sẽ đặt gì ở đâu?

**Gợi ý đáp án:** Khai báo `PROJECT_ROOT` trong cấu hình job hoặc script và đưa nó vào môi trường tiến trình con khi cần; kiểm tra giá trị tồn tại trước khi gọi CLI. Đặt alias `ll` trong cấu hình shell tương tác tương ứng, thay vì yêu cầu CI nạp alias hoặc dotfile tương tác. Những công việc tự động nên gọi chương trình và tham số rõ ràng.

## 18. Ghi nhớ

Quy tắc đặt tên và tham chiếu biến là **một phần của ngôn ngữ**, không phải quy ước chung của terminal. Bash dùng `name=value` và `"$name"`/`"${name}"`; PowerShell dùng `$name = value`, `$name` và `$env:NAME`; `cmd.exe` dùng `set "NAME=value"` và `%NAME%`; Python dùng định danh ngôn ngữ và `os.environ` khi cần làm việc với môi trường.

Khi viết script, hãy phân biệt **scope nội bộ** với **môi trường được truyền sang tiến trình con**; dùng quoting và cấu trúc đối số phù hợp, tránh ghi đè `PATH` vô ý, kiểm tra các trường hợp biến rỗng/chưa đặt và theo dõi mã thoát đúng theo shell. Đây là nền tảng để tự động hóa công việc bằng Bash và PowerShell một cách nhất quán, an toàn và dễ kiểm tra.
