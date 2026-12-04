# Chuỗi, số, mảng và bảng ánh xạ theo khả năng shell

Khi tự động hóa công việc trên dòng lệnh, một biến có thể chứa tên tệp, số lần thử, danh sách tham số hoặc cấu hình dạng *tên → giá trị*. Nhưng khả năng biểu diễn dữ liệu của từng shell khác nhau rõ rệt: **Bash chủ yếu làm việc với chuỗi**, có số học nguyên và hai kiểu mảng; **PowerShell làm việc với đối tượng .NET**, có các kiểu số, mảng, danh sách và hashtable; **POSIX `sh` và CMD** có ít cấu trúc dữ liệu hơn. Chọn sai cấu trúc thường dẫn đến lỗi tách đối số, mất phần tử, ép kiểu ngoài ý muốn hoặc truyền biến sang tiến trình con không đúng.

Trong chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này trình bày cách lưu, truy cập và thay đổi **chuỗi, số, mảng và bảng ánh xạ** trong Bash và PowerShell, cùng các lựa chọn tương đương khi làm việc với `sh` và CMD. Các ví dụ hướng tới việc viết script, xử lý đường dẫn và quoting, cấu hình `PATH`, truyền tham số, kiểm tra trạng thái và tổ chức dữ liệu dễ bảo trì.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giá trị **chuỗi**, **số**, **danh sách có thứ tự** và **bảng ánh xạ khóa–giá trị**.
- Tạo và thao tác chuỗi, số nguyên, indexed array và associative array trong Bash; hiểu phiên bản Bash nào hỗ trợ từng tính năng.
- Dùng string, các kiểu số, array, hashtable và ordered dictionary trong PowerShell, đồng thời kiểm soát việc chuyển đổi kiểu.
- Giải thích **biến shell khác biến môi trường** và vì sao mảng/hashtable không tự truyền nguyên cấu trúc sang chương trình con.
- Chọn giải pháp phù hợp cho POSIX `sh` hoặc CMD khi không có mảng/bảng ánh xạ gốc.
- Nhận diện lỗi quoting, phần tử có khoảng trắng, khóa trùng, phạm vi biến, vòng lặp và kiểu dữ liệu.

## 2. Bốn nhu cầu dữ liệu và cách biểu diễn

| Nhu cầu | Giá trị ví dụ | Bash | PowerShell | POSIX `sh` / CMD |
| --- | --- | --- | --- | --- |
| **Chuỗi** | Tên file `báo cáo cuối.txt` | Biến scalar, thực chất lưu chuỗi | `[string]` | Biến shell / biến môi trường dạng chữ |
| **Số** | Số lần thử `3` | Chuỗi dùng trong ngữ cảnh số học nguyên `$(())` | `[int]`, `[long]`, `[double]`, `[decimal]`… | `sh` có số học nguyên theo triển khai; CMD có `set /a` |
| **Mảng** | `['build', 'test', 'deploy']` | Indexed array (cần Bash) | Array đối tượng, typed array, list .NET | POSIX `sh` có positional parameters; CMD không có mảng gốc |
| **Bảng ánh xạ** | `{dev: 8080, prod: 80}` | Associative array (Bash 4+) | Hashtable, ordered dictionary, dictionary .NET | Không có cấu trúc map gốc tiêu chuẩn |

Trong bảng trên, kiểu dữ liệu nói về **giá trị và thao tác**. Nó khác với **phạm vi**: biến được nhìn thấy ở đâu, tồn tại tới lúc nào và có được truyền cho tiến trình con hay không.

```text
                    DỮ LIỆU TRONG SCRIPT
                           │
                ┌──────────┴───────────┐
                ▼                      ▼
             Một giá trị         Nhiều giá trị
                │                      │
        ┌───────┴──────┐       ┌───────┴─────────┐
        ▼              ▼       ▼                 ▼
      Chuỗi         Số học   Mảng có thứ tự   Map: khóa → giá trị
```

Các shell thường nhận **văn bản do người dùng nhập** nhưng cách chúng lưu và trả kết quả có thể khác nhau. Vì vậy, một ví dụ chạy được trên Bash chưa chắc có cú pháp tương ứng trong PowerShell và ngược lại.

## 3. Bash: chuỗi là lựa chọn mặc định

### 3.1. Khai báo, nối và đọc biến

```bash
name='Lan'
folder='báo cáo cuối'
message="Xin chào, $name"
full_path="${folder}/kết quả.txt"

printf '%s\n' "$message"
printf 'Đường dẫn: <%s>\n' "$full_path"
```

Trong Bash:

- Phép gán `name=value` **không có khoảng trắng quanh dấu `=`**. Viết `name = value` khiến shell hiểu theo cú pháp gọi lệnh khác.
- Dấu nháy đơn `'...'` giữ nguyên nội dung, không mở rộng `$name`; dấu nháy kép `"..."` cho phép mở rộng biến nhưng vẫn giữ kết quả thành một đối số.
- `${name}` làm rõ ranh giới tên biến khi ghép chữ, ví dụ `"${name}_backup"`; không có dấu ngoặc thì `$name_backup` là **tên biến khác**.
- Biến có thể chứa ký tự xuống dòng và khoảng trắng; không thể lưu byte NUL (`\0`) trong biến shell theo cách thông thường.

So sánh:

```bash
file='báo cáo cuối.txt'

# Một đối số, kể cả khi chứa khoảng trắng
printf '<%s>\n' "$file"

# Bị tách theo IFS thành nhiều đối số; không dùng để truyền tên file
printf '<%s>\n' $file
```

Trong trường hợp thứ hai, Bash có thể tách giá trị thành ba đối số `báo`, `cáo` và `cuối.txt` theo ký tự phân cách. Nếu dữ liệu còn có `*`, mở rộng tên tệp (*globbing*) có thể diễn ra. **Quy tắc mặc định cho script là đặt `"$variable"` trong dấu nháy kép** khi muốn giữ một giá trị thành một đối số.

### 3.2. Thao tác chuỗi không nhất thiết cần chương trình ngoài

```bash
filename='report.final.txt'

printf 'Số ký tự: %s\n' "${#filename}"
printf 'Bỏ đuôi cuối: %s\n' "${filename%.*}"
printf 'Phần sau dấu chấm đầu: %s\n' "${filename#*.}"
printf 'Thay final bằng draft: %s\n' "${filename/final/draft}"
```

Đây là **parameter expansion** của Bash. Chúng xử lý chuỗi mà không cần khởi chạy `sed` hoặc `cut` cho mỗi thao tác đơn giản. Các cú pháp như `${filename%.*}` có quy tắc khớp mẫu riêng của shell; đừng coi chúng là biểu thức chính quy (*regex*).

## 4. Bash: số là phép tính trong ngữ cảnh số học

Bash thường lưu biến ở dạng chuỗi. Tuy nhiên, trong **ngữ cảnh số học nguyên**, bạn có thể tính toán:

```bash
count=2
count=$((count + 1))
remaining=$((10 - count))

printf 'Đã chạy: %d; còn lại: %d\n' "$count" "$remaining"
```

`$((...))` là **arithmetic expansion**, hỗ trợ cộng, trừ, nhân, chia nguyên, phần dư và nhiều toán tử khác. Phép gán `count=2` đơn thuần không tạo ra một kiểu số bất biến theo nghĩa của Python hay C#.

```bash
value='7'
printf 'Cộng 1: %s\n' "$((value + 1))"  # 8

text='7'
printf 'Nối chuỗi: %s\n' "${text}1"       # 71
```

### 4.1. Các điểm dễ sai khi tính số

| Tình huống | Điều cần nhớ |
| --- | --- |
| `7 / 2` trong `$(( ))` | Chia nguyên: kết quả `3`, không phải `3.5` |
| Số viết bắt đầu `0`, ví dụ `08` | Bash có quy tắc diễn giải cơ số; `08` có thể gây lỗi vì ký số `8` không hợp lệ trong hệ 8 |
| Số rất lớn | Số học nguyên có giới hạn theo triển khai/kiến trúc; có thể tràn |
| `((count++))` | Exit status là `1` nếu biểu thức đánh giá thành `0`, dù thao tác tăng biến đã xảy ra |
| Phép tính cần số thập phân chính xác | Bash không phải công cụ số học dấu phẩy động tổng quát; dùng PowerShell hoặc chương trình phù hợp |

Nếu đầu vào là số thập phân không có dấu được ghi dưới dạng chữ, chẳng hạn `08`, có thể chỉ rõ cơ số 10:

```bash
raw='08'
result=$((10#$raw + 1))
printf '%s\n' "$result"  # 9
```

Ví dụ chỉ phù hợp cho chuỗi chữ số **đã được xác minh**. Không đưa dữ liệu tùy ý vào biểu thức số học mà không kiểm tra định dạng và phạm vi; toán hạng và tên biến trong arithmetic expression có quy tắc riêng, khác với đọc một chuỗi vô hại.

Trong những script dùng `set -e`, cần đặc biệt thận trọng với exit status của `((...))`. Nếu mục tiêu chỉ là tăng số, phép gán `count=$((count + 1))` thường dễ dự đoán hơn `((count++))` vì giá trị biểu thức của toán tử post-increment có thể bằng `0`.

## 5. Bash: indexed array cho một danh sách đối số

Một **indexed array** dùng chỉ số nguyên, bắt đầu từ `0`:

```bash
steps=('build' 'test' 'deploy')

printf 'Phần tử đầu: %s\n' "${steps[0]}"
printf 'Phần tử thứ hai: %s\n' "${steps[1]}"
printf 'Số phần tử: %s\n' "${#steps[@]}"

steps+=('verify')

for step in "${steps[@]}"; do
  printf 'Bước: %s\n' "$step"
done
```

`"${steps[@]}"` là cách quan trọng nhất khi **muốn giữ đúng một đối số cho mỗi phần tử**. `steps` hoặc `"${steps[*]}"` không thay thế trực tiếp cho `"$@"` trong mọi tình huống:

| Cú pháp Bash | Tác dụng thường dùng |
| --- | --- |
| `"${items[0]}"` | Lấy phần tử chỉ số `0` |
| `"${items[@]}"` | Mở rộng thành **nhiều đối số riêng**, giữ nguyên dấu cách trong mỗi phần tử |
| `"${items[*]}"` | Ghép các phần tử thành **một chuỗi** theo ký tự đầu tiên của `IFS` |
| `"${#items[@]}"` | Số phần tử đã gán trong mảng |
| `"${!items[@]}"` | Danh sách chỉ số hiện có |
| `items+=("new")` | Thêm phần tử vào indexed array |

Mảng Bash có thể có **chỉ số thưa** khi xóa hoặc gán ở một chỉ số cao. Vì vậy, `${#items[@]}` là **số phần tử được gán**, không nhất thiết bằng chỉ số cuối cộng một.

### 5.1. Không ghép danh sách đối số thành chuỗi

```bash
target='báo cáo cuối.txt'
args=('--input' "$target" '--mode' 'safe')

# Minh họa số đối số và nội dung từng đối số, chưa gọi chương trình ngoài
printf 'arg=<%s>\n' "${args[@]}"
```

Kết quả có bốn dòng: `--input`, `báo cáo cuối.txt`, `--mode`, `safe`. Nếu thay bằng một chuỗi như `args="--input $target --mode safe"` và gọi `$args` không quote, tên file chứa dấu cách sẽ bị tách. Nếu quote toàn bộ `"$args"`, cả chuỗi lại thành **một đối số**. Mảng là cấu trúc phù hợp để giữ ranh giới.

### 5.2. `"$@"` là danh sách positional parameters

Trong hàm và script Bash, `"$@"` thể hiện các đối số được truyền vào:

```bash
show_args() {
  printf 'Số đối số: %s\n' "$#"
  printf '<%s>\n' "$@"
}

show_args 'một hai' 'ba'
```

Số đối số là `2`, và `một hai` được giữ thành một đối số. Đây cũng là cách di động trên POSIX `sh` để truyền tiếp danh sách tham số mà không cần indexed array.

## 6. Bash: associative array cho dữ liệu khóa → giá trị

Bash **4.0 trở lên** hỗ trợ **associative array**, dùng khóa dạng chuỗi:

```bash
declare -A endpoints=(
  [development]='localhost:3000'
  [staging]='staging.example.test:8080'
  [production]='prod.example.test:443'
)

printf 'Môi trường staging: %s\n' "${endpoints[staging]}"
printf 'Có %s mục cấu hình\n' "${#endpoints[@]}"

for key in "${!endpoints[@]}"; do
  printf 'Key=%s; Value=%s\n' "$key" "${endpoints[$key]}"
done
```

Không dựa vào **thứ tự** xuất hiện khi lặp associative array; bảng ánh xạ phục vụ tra cứu theo khóa, không cam kết giữ thứ tự khai báo.

Kiểm tra sự tồn tại của một khóa theo cách hỗ trợ trong Bash hiện đại:

```bash
if [[ -v 'endpoints[staging]' ]]; then
  printf 'Có cấu hình staging\n'
fi
```

`[[ -v 'endpoints[staging]' ]]` có trong các phiên bản Bash mới; cú pháp và hành vi với một số kiểu khóa có thể khác giữa các phiên bản. Để dạy tính di động, nên ghi rõ **yêu cầu phiên bản Bash** trong script và kiểm tra với chính phiên bản triển khai.

**Đừng nhầm với indexed array:** `declare -a` tạo mảng chỉ số số nguyên; `declare -A` tạo bảng khóa chuỗi. Các khóa `"dev"` và `"DEV"` của associative array là khác nhau theo quy tắc khóa Bash, ngay cả khi filesystem chứa script không phân biệt tên tệp theo hoa/thường.

### 6.1. Kiểm tra phiên bản Bash trước khi dùng map

```bash
printf 'Bash hiện tại: %s\n' "$BASH_VERSION"
printf 'Major: %s\n' "${BASH_VERSINFO[0]}"
```

Trên một số máy macOS, `/bin/bash` mặc định vẫn thuộc dòng **Bash 3.2**, nên **không hỗ trợ `declare -A`**. Nếu cần tương thích Bash 3.2, hãy dùng cặp danh sách riêng kèm hàm tra cứu hoặc chọn một định dạng dữ liệu/công cụ phù hợp khác; trong dự án được phép yêu cầu Bash 4+, hãy ghi rõ và kiểm tra interpreter.

## 7. Bash: phạm vi biến và biến môi trường không mang theo cấu trúc mảng

Biến shell được dùng trong phiên Bash. Có thể dùng `local` trong hàm để giới hạn phạm vi và `export` để đưa **biến môi trường dạng chuỗi** tới tiến trình con:

```bash
name='ngoài hàm'

demonstrate_scope() {
  local name='trong hàm'
  printf 'Bên trong: %s\n' "$name"
}

demonstrate_scope
printf 'Bên ngoài: %s\n' "$name"
```

Với chương trình con:

```bash
# Dùng subshell để không thay đổi biến môi trường phiên gốc
(
  export DEMO_MODE='safe'
  bash -c 'printf "Con nhận DEMO_MODE=%s\n" "$DEMO_MODE"'
)
```

Tiến trình con nhận giá trị **chuỗi** `safe`. Còn một mảng `items=(...)` hay `declare -A config=(...)` **không được chuyển nguyên kiểu dữ liệu** qua giao diện biến môi trường chuẩn của hệ điều hành. Nếu một tiến trình khác cần cả danh sách/map, bạn phải tự định nghĩa định dạng truyền dữ liệu, ví dụ đối số riêng biệt, JSON hoặc tệp cấu hình.

**Lưu ý:** `local` là cú pháp riêng của Bash và một số shell tương tự, không được POSIX `sh` đảm bảo. Trong một số tình huống Bash chạy pipeline hoặc subshell, thay đổi biến có thể chỉ tồn tại ở tiến trình con. Bài về phạm vi shell cần luôn đi cùng kiến thức về **tiến trình**.

## 8. PowerShell: chuỗi là một đối tượng .NET

PowerShell vẫn dùng chuỗi cho tên file, lệnh và thông báo, nhưng biến có thể giữ **đối tượng nhiều kiểu**:

```powershell
$name = 'Lan'
$pathText = 'báo cáo cuối.txt'
$message = "Xin chào, $name"

$name.GetType().FullName     # System.String
$message
$pathText.Length
```

Quoting PowerShell:

```powershell
$name = 'Lan'

'Xin chào $name'           # Literal: Xin chào $name
"Xin chào $name"           # Nội suy: Xin chào Lan
"Độ dài: $($name.Length)"  # Subexpression cho property
"${name}_report.txt"       # Phân định ranh giới biến
```

PowerShell dùng backtick (`` ` ``) làm escape trong ngữ cảnh PowerShell; không sao chép nguyên quy tắc backslash của Bash. Trong PowerShell, `"${name}"` vẫn là chuỗi nội suy; khi cần giữ nguyên dấu `$`, dùng single quote hoặc escape đúng ngữ cảnh.

### 8.1. Kiểu dữ liệu được xác định theo giá trị và ép kiểu

```powershell
$text = '12'       # Chuỗi
$number = 12       # Số nguyên

$text.GetType().Name
$number.GetType().Name

"$text + 3"                  # Chỉ là nội suy chuỗi và chữ
$number + 3                  # 15
[int]$text + 3               # 15
```

PowerShell có quy tắc chuyển kiểu khi toán tử được áp dụng. Ví dụ, một phép `+` có vế trái là chuỗi có thể nối chuỗi, trong khi hai số cộng theo số học:

```powershell
'12' + '3'   # '123'
12 + 3      # 15
```

Đừng dựa vào ép kiểu ngầm khi dữ liệu được đọc từ tham số, môi trường hoặc file. Nếu cần số, hãy kiểm tra/ép kiểu rõ ràng và xử lý trường hợp chuỗi không hợp lệ.

## 9. PowerShell: số nguyên, số thập phân và kiểu tường minh

```powershell
$count = 3
$count += 1

[int]$port = 8080
[long]$large = 3000000000
[double]$ratio = 7 / 2
[decimal]$price = 19.95

"Count=$count, Port=$port, Ratio=$ratio"
```

Khác Bash, PowerShell hỗ trợ số thập phân trực tiếp và nhiều kiểu số .NET. **Kiểu số** quyết định phạm vi giá trị và độ chính xác:

| Kiểu | Thường dùng cho | Lưu ý |
| --- | --- | --- |
| `[int]` (`Int32`) | Số đếm, cổng, số lần thử thông thường | Có giới hạn 32 bit; giá trị quá lớn không ép được |
| `[long]` (`Int64`) | Bộ đếm lớn | Có giới hạn 64 bit |
| `[double]` | Tính toán số thực thông dụng | Số dấu phẩy động nhị phân có sai số biểu diễn |
| `[decimal]` | Các giá trị cần độ chính xác thập phân thích hợp | Có phạm vi và giới hạn độ chính xác riêng |

Ví dụ số thập phân:

```powershell
[decimal]$a = 0.1
[decimal]$b = 0.2
$sum = $a + $b
$sum  # 0.3
```

Khi đọc số từ văn bản có dấu phân cách phụ thuộc ngôn ngữ, cần quan tâm tới **culture** và phương pháp parse; không nên giả định dấu `,` hoặc `.` có cùng nghĩa trong mọi đầu vào. Khi giá trị có thể không hợp lệ, dùng phương thức `TryParse` hoặc validation phù hợp thay vì để script thất bại ở một phép ép kiểu bất ngờ.

## 10. PowerShell: array và typed list

### 10.1. Array cơ bản

```powershell
$steps = @('build', 'test', 'deploy')

$steps[0]       # build
$steps.Count    # 3
$steps[-1]      # deploy (phần tử cuối)

foreach ($step in $steps) {
    "Bước: $step"
}
```

Array trong PowerShell có thể chứa **đối tượng nhiều kiểu**:

```powershell
$values = @(1, 'hai', $true)

foreach ($value in $values) {
    "{0} : {1}" -f $value, $value.GetType().Name
}
```

Nếu cần chỉ chứa chuỗi, dùng typed array:

```powershell
[string[]]$names = @('Lan', 'Mai')
$names[0]
```

### 10.2. Thêm phần tử: phân biệt array và list

```powershell
$steps = @('build', 'test')
$steps += 'deploy'
```

Lệnh `+=` tiện cho danh sách ngắn, nhưng **array .NET có kích thước cố định**; khi thêm vào array theo kiểu trên, PowerShell thường tạo array mới. Với vòng lặp dài, dùng generic list:

```powershell
$tasks = [System.Collections.Generic.List[string]]::new()
$tasks.Add('build')
$tasks.Add('test')
$tasks.Add('deploy')

$tasks.Count
$tasks[1]
```

`List[string]` giúp thêm phần tử linh hoạt và ràng buộc kiểu. Nếu script cần tính di động giữa các phiên bản PowerShell, kiểm tra phiên bản thực tế bằng `$PSVersionTable.PSVersion`.

### 10.3. Mảng và pipeline không giống một đối số

PowerShell thường **đẩy từng phần tử của collection vào pipeline** khi xuất kết quả:

```powershell
$items = @('a', 'b')
$items | ForEach-Object { "item=$_" }
```

Điều này hữu ích khi xử lý từng đối tượng, nhưng nếu một hàm thực sự muốn trả về **một đối tượng array**, cần hiểu quy tắc tự liệt kê của pipeline:

```powershell
function Get-DemoArray {
    $result = @('a', 'b')
    Write-Output -NoEnumerate $result
}

$received = Get-DemoArray
$received.GetType().Name
```

Trong PowerShell, nhiều câu lệnh hoặc method có thể tạo **một giá trị scalar khi chỉ có một kết quả**, trừ khi bạn chủ động dùng `@(...)` để bảo đảm dạng array:

```powershell
$names = @(
    'Lan' | Where-Object { $_.Length -gt 2 }
)

$names.Count  # 1, vẫn là array
```

Vì thế khi API/hàm cần danh sách ổn định, hãy xác định **muốn trả từng phần tử vào pipeline hay một đối tượng collection**. Đây là khác biệt quan trọng với mảng Bash `"${items[@]}"` phục vụ việc truyền *nhiều đối số string* cho chương trình.

## 11. PowerShell: hashtable và ordered dictionary

**Hashtable** có cú pháp `@{ key = value; ... }`, phù hợp cho cấu hình và tra cứu khóa:

```powershell
$settings = @{
    Environment = 'development'
    Retries     = 3
    Enabled     = $true
}

$settings['Environment']
$settings['Retries'] = 4
$settings['Timeout'] = 30

foreach ($key in $settings.Keys) {
    "{0} = {1}" -f $key, $settings[$key]
}
```

Khác Bash associative array (giá trị dạng chuỗi), giá trị trong PowerShell hashtable **có thể là số, Boolean, array, object hoặc hashtable lồng nhau**:

```powershell
$config = @{
    Name    = 'demo'
    Ports   = @(8080, 8081)
    Logging = @{
        Enabled = $true
        Level   = 'info'
    }
}

$config['Ports'][0]             # 8080
$config['Logging']['Enabled']  # True
```

### 11.1. Phân biệt chữ hoa/thường và thứ tự khóa

Hashtable tạo bằng `@{}` trong PowerShell thông thường **không phân biệt hoa/thường với khóa chuỗi**:

```powershell
$envMap = @{ Name = 'demo' }
$envMap['name']      # demo
```

Nếu dữ liệu của bạn cần phân biệt khóa `Name` và `name`, hãy dùng cấu trúc với comparer phân biệt hoa/thường phù hợp, thay vì mặc định dùng `@{}`. Đây là vấn đề của **cách so khớp khóa**, khác với quy tắc tên file của filesystem.

Hashtable thường không cam kết giữ thứ tự khai báo. Nếu thứ tự trình bày là quan trọng, dùng:

```powershell
$ordered = [ordered]@{
    First  = 'build'
    Second = 'test'
    Third  = 'deploy'
}

foreach ($key in $ordered.Keys) {
    $ordered[$key]
}
```

`[ordered]@{}` tạo một ordered dictionary, giữ thứ tự thêm khóa để duyệt và xuất dữ liệu có thứ tự ổn định. Tuy nhiên, nếu nhiệm vụ là một **danh sách các bước thực thi tuần tự**, array/list vẫn trực tiếp và rõ ràng hơn map.

### 11.2. Hashtable khác PSCustomObject

```powershell
$row = [pscustomobject]@{
    Name   = 'Lan'
    Status = 'Ready'
}

$row.Name
$row | Format-Table Name, Status
```

`PSCustomObject` hữu ích khi muốn trình bày **các trường dữ liệu dạng đối tượng** cho pipeline, bảng và export. Hashtable hữu ích khi cần tra cứu động bằng **khóa**. Không mặc định dùng `$map.Name` để truy cập mọi khóa: nếu khóa trùng tên thuộc tính/method của hashtable, cách truy cập bằng dấu chấm có thể gây nhầm; **`$map['Name']` rõ ràng hơn cho khóa tùy ý**.

## 12. Phạm vi biến trong PowerShell

PowerShell có các phạm vi như `Local`, `Script`, `Global`. Hàm có thể tạo biến cục bộ:

```powershell
$name = 'ngoài hàm'

function Show-DemoScope {
    $name = 'trong hàm'
    "Bên trong: $name"
}

Show-DemoScope
"Bên ngoài: $name"
```

Trong trường hợp thông thường, phép gán `$name` trong hàm tạo/cập nhật biến ở phạm vi của hàm, nên biến ngoài hàm vẫn là `ngoài hàm`. Có thể định danh rõ như `$script:variable` hoặc `$global:variable` khi thật sự muốn truy cập phạm vi khác; tránh lạm dụng vì gây tác dụng phụ khó theo dõi.

**Biến PowerShell và biến môi trường là hai nhóm riêng:**

```powershell
$name = 'chỉ là biến PowerShell'
$name

# Đọc biến môi trường thuộc tiến trình PowerShell hiện tại
$env:PATH
```

Phép gán như `$env:DEMO_MODE = 'safe'` làm thay đổi biến môi trường của **tiến trình PowerShell hiện tại** và thông thường được tiến trình con kế thừa. Nó không tự ghi vào cấu hình môi trường vĩnh viễn của máy, và không đổi môi trường của tiến trình cha đã khởi chạy PowerShell.

Nếu cần một ví dụ có sửa biến môi trường nhưng **khôi phục sau khi thử**, hãy lưu lại giá trị ban đầu và hoàn nguyên bằng `finally`:

```powershell
$previous = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
try {
    $env:DEMO_MODE = 'safe'
    "Trong phiên hiện tại: $env:DEMO_MODE"
}
finally {
    [Environment]::SetEnvironmentVariable('DEMO_MODE', $previous, 'Process')
}
```

**Lưu ý:** Script block gọi bằng `& { ... }` vẫn chạy trong **cùng tiến trình PowerShell**; đặt biến môi trường ở đó có thể **tiếp tục tồn tại sau khi script block kết thúc**. Nếu cần cô lập hoàn toàn, hãy dùng một tiến trình PowerShell riêng. Dù biến PowerShell thông thường có quy tắc scope, biến môi trường **không tự tuân phạm vi `local` giống vậy**.

Một array hoặc hashtable PowerShell không được chuyển nguyên đối tượng sang **biến môi trường**. Phần lớn biến môi trường ở ranh giới tiến trình là **cặp tên–chuỗi**. Khi cần trao đổi một cấu trúc nhiều trường với chương trình khác, hãy dùng format có thể biểu diễn kiểu dữ liệu, như JSON, và thống nhất cách encode/decode.

## 13. POSIX `sh`: chuỗi và positional parameters

**POSIX `sh`** có thể là Dash, Ash hoặc một shell khác. Mảng `arr=(...)`, `${arr[0]}` và `declare -A` của Bash **không phải cú pháp POSIX `sh`**.

```sh
name='Lan'
count=2
count=$((count + 1))

printf '%s: %s\n' "$name" "$count"
```

Để giữ một **danh sách tham số**, POSIX `sh` dùng positional parameters:

```sh
set -- 'báo cáo một.txt' 'báo cáo hai.txt' 'summary.txt'

printf 'Có %s đối số\n' "$#"
for file in "$@"; do
  printf 'File=<%s>\n' "$file"
done
```

`"$@"` giữ nguyên ranh giới phần tử, kể cả tên chứa khoảng trắng. Nhưng positional parameters **không phải cấu trúc map**, không cung cấp truy cập theo khóa chuỗi. Với dữ liệu phức tạp, nên dùng file định dạng rõ ràng hoặc chuyển phần xử lý sang công cụ/ngôn ngữ phù hợp thay vì cố mô phỏng hashtable bằng cách ghép chuỗi rồi tách lại.

Đối với POSIX `sh`, số học được đặc tả cho số nguyên có dấu; phạm vi và các hành vi chi tiết có thể khác theo shell. Nếu script dùng tính năng riêng Bash, phải khai báo interpreter Bash thay vì dùng `#!/bin/sh`.

## 14. CMD: biến dạng chữ, tính số bằng `set /a`

CMD dùng biến môi trường với cú pháp `%name%`; không có mảng hoặc map gốc như Bash và PowerShell:

```bat
@echo off
setlocal
set "name=Lan"
set "count=2"
set /a count=count+1 >nul

echo Name=%name%
echo Count=%count%
endlocal
```

`set "name=value"` là cách quen thuộc để tránh vô tình đưa khoảng trắng thừa vào cuối giá trị. `set /a` dùng để tính số học **nguyên** theo quy tắc CMD.

### 14.1. Lỗi thường gặp khi đọc biến trong khối ngoặc CMD

```bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo old=%count% new=!count!
)

endlocal
```

Trong khối `for (...)`, `%count%` có thể được mở rộng **khi CMD đọc cả khối**, nên in giá trị ban đầu. Khi bật **delayed expansion**, `!count!` lấy giá trị thay đổi trong lúc thực thi từng lượt. Cú pháp `%%i` là cho **batch file**; trong CMD tương tác dùng `%i`.

Delayed expansion có thể làm thay đổi chuỗi dữ liệu chứa `!`. Khi xử lý đường dẫn, mật khẩu hoặc chuỗi tùy ý, cần thiết kế phần đọc dữ liệu cẩn thận, không bật delayed expansion một cách máy móc.

CMD có thể mô phỏng một mảng bằng cách đặt biến `item[0]`, `item[1]` rồi truy cập tên biến động, nhưng cú pháp phức tạp, dễ lỗi quoting/expansion và **không phải mảng thật**. Với công việc cần nhiều dữ liệu cấu trúc, PowerShell hoặc một chương trình phù hợp thường dễ bảo trì hơn.

## 15. Bảng chọn cấu trúc theo mục đích

| Nhu cầu thực tế | Bash | PowerShell | Lý do |
| --- | --- | --- | --- |
| Một tên tệp, đường dẫn | Chuỗi `path='...'`, dùng `"$path"` | Chuỗi `$path = '...'`, dùng `-LiteralPath` khi phù hợp | Bảo vệ khoảng trắng và ký tự đặc biệt |
| Bộ đếm nhỏ | `count=$((count + 1))` | `[int]$count`, `$count++` | Kiểm soát số học và trạng thái lệnh |
| Tỉ lệ/số thập phân | Gọi công cụ tính phù hợp | `[double]` hoặc `[decimal]` | Bash không có số thực tổng quát |
| Danh sách tham số CLI | Indexed array + `"${args[@]}"` | Array/list + truyền đối số riêng | Giữ ranh giới giữa các đối số |
| Tra cấu hình theo tên | `declare -A` (Bash 4+) | `@{}` hoặc dictionary .NET | Tra cứu nhanh theo khóa |
| Cần thứ tự các bước | Indexed array | Array/list, hoặc `[ordered]@{}` khi cần map có thứ tự | Thứ tự thực thi quan trọng |
| Chia sẻ cấu hình cho process khác | Biến môi trường chuỗi, file, JSON | Biến môi trường chuỗi, JSON, đối số | Ranh giới process không tự mang theo array/map |
| Script phải chạy POSIX `sh` | Positional parameters `"$@"` | Không áp dụng | Tránh cú pháp chỉ có ở Bash |

Một quyết định thiết kế tốt là **chọn cấu trúc dữ liệu theo cách sử dụng sau đó**, không theo thói quen viết nhanh. Nếu cần danh sách đối số, dùng mảng; nếu cần truy vấn `key → value`, dùng map; nếu chỉ cần cờ cấu hình cho process con, dùng một chuỗi môi trường được định nghĩa rõ.

## 16. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Bash báo `syntax error near unexpected token '('` tại `items=(...)` | Chạy script bằng `sh` không hỗ trợ Bash array | Dùng Bash và khai báo interpreter phù hợp, hoặc viết theo POSIX |
| Bash báo `declare: -A: invalid option` | Bash cũ, thường gặp ở Bash 3.2 | Kiểm tra `$BASH_VERSION`; dùng Bash 4+ nếu cần associative array |
| Tên file `báo cáo cuối.txt` bị tách thành nhiều đối số | Mở rộng biến hoặc array không quote | Dùng `"$file"` hoặc `"${files[@]}"` |
| `08` gây lỗi số học Bash | Chuỗi số có số 0 đầu được hiểu theo cơ số khác | Xác thực đầu vào, chuyển sang cơ số 10 đúng cách |
| Mảng PowerShell sau pipeline có kiểu/độ dài bất ngờ | PowerShell liệt kê collection và có thể làm phẳng kết quả | Dùng `@(...)` hoặc chủ động kiểm soát collection qua pipeline |
| `+=` array PowerShell chậm trong vòng lặp lớn | Tạo lại array liên tục | Dùng generic `List[T]` |
| Hashtable PowerShell coi `Name` và `name` cùng một khóa | `@{}` thường dùng so khớp khóa chuỗi không phân biệt hoa/thường | Chọn comparer phân biệt hoa/thường khi cần |
| CMD in số cũ trong vòng `for` | `%var%` mở rộng khi đọc cả khối | Dùng delayed expansion có kiểm soát |
| Biến array/map không thấy trong process con | Biến môi trường không mang nguyên cấu trúc | Truyền đối số, file hoặc JSON theo giao thức rõ ràng |
| PowerShell biến `$env:NAME` còn sau khi gọi script block | Biến môi trường thuộc tiến trình, không tự rollback theo local scope | Chủ động khôi phục giá trị cũ hoặc thử trong process khác |

### 16.1. Lệnh kiểm tra nhanh

**Bash:**

```bash
printf 'Bash: %s\n' "$BASH_VERSION"
declare -p name 2>/dev/null
declare -p items 2>/dev/null
```

`declare -p` hiển thị cách Bash khai báo biến nếu nó tồn tại; nội dung có thể chứa dữ liệu nhạy cảm, vì vậy chỉ chạy trên biến thử nghiệm, không in hàng loạt biến môi trường khi đang chia sẻ log.

**PowerShell:**

```powershell
$PSVersionTable.PSVersion
Get-Variable -Name name -ErrorAction SilentlyContinue |
    Select-Object Name, Value
```

Với biến chứa object, có thể dùng `$value.GetType().FullName` khi biến **khác `$null`**. Để xem chi tiết cấu trúc, dùng `Get-Member`, nhưng nên tránh in trực tiếp những giá trị chứa thông tin nhạy cảm vào log.

## 17. Thực hành có lời giải

### Bài 1 — Chọn chuỗi hay indexed array trong Bash

Một script cần gọi công cụ với ba đối số: `--output`, tên tệp `báo cáo cuối.txt`, và `--force`. Hãy chọn một cấu trúc để **giữ đúng ba đối số**.

```bash
args=('--output' 'báo cáo cuối.txt' '--force')
printf '<%s>\n' "${args[@]}"
```

**Đáp án:** Indexed array. Dùng `"${args[@]}"` khi gọi chương trình thật, không ghép cả bộ tham số thành một chuỗi rồi mong shell tự tách chính xác.

### Bài 2 — Tính số và nối chuỗi

```bash
value=4
printf '%s\n' "${value}2"
printf '%s\n' "$((value + 2))"
```

**Câu hỏi:** Hai kết quả là gì? **Đáp án:** `42` (nối chuỗi) và `6` (cộng số nguyên).

### Bài 3 — Tra khóa khác kiểu trong PowerShell

```powershell
$data = @{
    Owner   = 'Lan'
    Retries = 3
    Enabled = $true
}

$data['owner']
$data['Retries'].GetType().Name
```

**Câu hỏi:** Kết quả hợp lý là gì? **Đáp án:** Truy cập `owner` thường trả về `Lan` dù khóa khai báo `Owner`, vì hashtable mặc định không phân biệt hoa/thường với khóa chuỗi. Giá trị `Retries` có kiểu số nguyên (`Int32`) thay vì buộc phải là chuỗi.

### Bài 4 — Phát hiện ranh giới môi trường

Trong Bash:

```bash
items=('a' 'b')
export DEMO_LABEL='example'
```

**Câu hỏi:** Process con có tự nhận được mảng `items` với hai phần tử không? Có nhận được `DEMO_LABEL` không?

**Đáp án:** Không có cơ chế mặc định để xuất nguyên một indexed array qua biến môi trường. Process con thông thường nhận biến môi trường chuỗi `DEMO_LABEL=example`. Nếu cần danh sách, phải truyền từng tham số hoặc serialize theo một định dạng chung.

### Bài 5 — So sánh `sh` và Bash

Một script có nội dung:

```sh
#!/bin/sh
steps=('build' 'test')
```

**Câu hỏi:** Tại sao có thể chạy trên Bash nhưng thất bại trên một máy dùng `dash` cho `/bin/sh`?

**Đáp án:** Cú pháp `(...)` để khởi tạo indexed array là tính năng Bash, không nằm trong cú pháp POSIX `sh`. Có thể chuyển dữ liệu sang positional parameters:

```sh
set -- 'build' 'test'
for step in "$@"; do
  printf '%s\n' "$step"
done
```

Hoặc đổi interpreter thành Bash nếu yêu cầu dự án cho phép.

### Bài 6 — Trạng thái biến trong hàm PowerShell

```powershell
$count = 1
function Show-Demo {
    $count = 9
    "Trong hàm: $count"
}

Show-Demo
"Ngoài hàm: $count"
```

**Câu hỏi:** Có nhất thiết `$count` bên ngoài trở thành `9` không? **Đáp án:** Không. Trong điều kiện thông thường, phép gán trong hàm tác động đến biến thuộc scope của hàm; biến ngoài hàm vẫn là `1`. Chỉ thay đổi scope ngoài khi chủ động dùng cơ chế chỉ định phạm vi.

## 18. Ghi nhớ

- **Bash:** Scalar là chuỗi; số học nguyên dùng `$(())`; indexed array lưu danh sách theo chỉ số; associative array lưu khóa–giá trị và cần **Bash 4+**. Khi truyền phần tử thành đối số, dùng `"$var"` và `"${array[@]}"`.
- **PowerShell:** Biến có thể lưu đối tượng nhiều kiểu, kể cả số thập phân, typed array, generic list, hashtable và ordered dictionary. Dữ liệu đi qua pipeline có quy tắc liệt kê riêng.
- **POSIX `sh` và CMD:** Có chuỗi và cơ chế số học hạn chế, nhưng không có array/map gốc tương đương; chọn cách truyền dữ liệu phù hợp thay vì áp cú pháp Bash hoặc PowerShell.
- **Biến môi trường** là giao diện truyền **chuỗi** cho process con. Mảng và map không tự giữ nguyên cấu trúc qua ranh giới tiến trình.
- Chọn cấu trúc theo nhiệm vụ: **chuỗi cho một giá trị, số cho phép tính, array cho danh sách có thứ tự, map cho tra cứu theo khóa**; kiểm tra phiên bản và phạm vi trước khi đưa script vào tự động hóa.
