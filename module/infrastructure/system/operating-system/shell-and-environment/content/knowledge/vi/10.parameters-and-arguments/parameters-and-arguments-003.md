# Giữ ranh giới đối số với mảng

## 1. Vì sao danh sách đối số khác một chuỗi lệnh?

Giả sử bạn cần gọi một công cụ với ba giá trị: tùy chọn `--output`, đường dẫn `./kết quả cuối.txt` và tên file `báo cáo tháng 12.txt`. Nếu ghép tất cả thành chuỗi `tool --output ./kết quả cuối.txt báo cáo tháng 12.txt` rồi để shell chia lại theo dấu cách, công cụ có thể nhận **nhiều đối số sai**. Nếu đầu vào chứa dấu `*`, xuống dòng, dấu nháy hoặc ký tự điều khiển shell, rủi ro còn lớn hơn.

Cách làm bền vững là giữ **mỗi đối số thành một phần tử riêng từ đầu đến cuối**, thay vì giữ toàn bộ lời gọi dưới dạng một chuỗi chờ phân tích lại. Bash có mảng và tham số vị trí `"$@"`; PowerShell có mảng và *splatting*; nhiều API tạo tiến trình như Python `subprocess.run([...])` nhận danh sách đối số.

Bài thuộc chương **Tham số và đối số** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Kỹ thuật này kết nối trực tiếp với quoting, đường dẫn, biến môi trường, pipeline, mã thoát, script, quản lý tiến trình và sự khác biệt Bash/PowerShell trong tự động hóa an toàn, dễ kiểm tra.

**Mục tiêu học tập:**

- Phân biệt **chuỗi lệnh** với **danh sách argv có ranh giới**.
- Tạo, nối và truyền các đối số bằng mảng Bash, `"${args[@]}"` và `"$@"`.
- Bảo toàn tên có dấu cách/tab/LF, wildcard, dấu gạch ngang đầu và **đối số rỗng**.
- Dùng mảng PowerShell, array splatting và hashtable splatting đúng ngữ cảnh.
- Hiểu giới hạn khi PowerShell truyền đối số cho native executable, nhất là giữa Windows PowerShell 5.1 và PowerShell 7.3+.
- Tránh ghép chuỗi rồi dùng `eval`, `Invoke-Expression` hoặc `shell=True` với dữ liệu chưa tin cậy.
- Phân biệt giữ ranh giới đối số với **phân tích tùy chọn** và **kiểm tra tính hợp lệ của đối số**.

## 2. Mô hình argv: ranh giới có ý nghĩa độc lập với nội dung

Trên hệ POSIX, chương trình thường nhận một dãy chuỗi gọi là `argv`. `argv[0]` thường biểu diễn tên chương trình; những phần tử tiếp theo là các giá trị do người gọi truyền.

| Đối số của ứng dụng | Giá trị mong muốn | Điều cần giữ |
|---|---|---|
| 1 | `--output` | Tên tùy chọn |
| 2 | `./kết quả cuối.txt` | Một đường dẫn chứa khoảng trắng |
| 3 | `-notes.txt` | Một tên file bắt đầu bằng dấu `-` |
| 4 | `''` | **Một** đối số có độ dài bằng 0 |
| 5 | `a*b` | Dấu sao là dữ liệu literal |

Không thể dùng số khoảng trắng trong một chuỗi để suy ra các ranh giới trên. Dấu cách trong đối số 2 **không phải** dấu phân tách giữa các đối số; còn hai đối số 1–2 là hai phần tử dù người dùng thường viết chúng cạnh nhau.

```mermaid
flowchart TD
    A["Nguồn giá trị: output, input, pattern"] --> B{"Chọn biểu diễn"}
    B -->|"Mảng / danh sách"| C["Mỗi giá trị là một phần tử"]
    B -->|"Một chuỗi command line"| D["Phải phân tích lại để đoán ranh giới"]
    C --> E["Truyền từng đối số cho tiến trình"]
    D --> F["Có thể tách sai, glob hoặc tạo cú pháp lệnh"]
    E --> G["Chương trình đích tự phân tích option và dữ liệu"]
```

**Ba lớp cần tách biệt:** shell tạo các đối số; API tiến trình chuyển chúng tới chương trình; chương trình nhận được các đối số rồi quyết định đâu là tùy chọn. Một tên file `-notes.txt` có thể được bảo toàn hoàn hảo thành một phần tử nhưng **vẫn bị chương trình đích xem là option**.

Trên Windows, `CreateProcessW` nhận command-line string; nhiều runtime sau đó phân tích chuỗi này thành argv. Khi dùng PowerShell hoặc API tạo tiến trình, độ chính xác của cách chuyển ranh giới còn phụ thuộc phiên bản và chương trình đích. Không giả định mọi chương trình native có cùng một parser.

## 3. Bash: word splitting và globbing phá ranh giới thế nào?

```bash
filename='báo cáo 2026.txt'

# Không bảo toàn một đối số:
printf '<%s>\n' $filename

# Bảo toàn đúng một đối số:
printf '<%s>\n' "$filename"
```

Ở lệnh đầu, kết quả mở rộng biến không có dấu nháy có thể bị **word splitting** theo `IFS`. Bash còn có thể thực hiện **pathname expansion** sau đó khi kết quả chứa `*`, `?` hoặc `[...]`.

```bash
pattern='*.txt'

# Có thể mở rộng thành nhiều tên file trong thư mục hiện tại:
# printf '<%s>\n' $pattern

# Truyền đúng chuỗi literal *.txt:
printf '<%s>\n' "$pattern"
```

Việc đặt dấu nháy ngay lúc **gán** `filename='...'` chưa bảo đảm rằng tất cả các lần **sử dụng** về sau đều an toàn. Cần quote ở **điểm mở rộng biến thành đối số**.

## 4. Bash: tạo và thêm phần tử vào indexed array

```bash
args=(--format csv)
args+=(--output './kết quả cuối.txt')
args+=('báo cáo tháng 12.txt')
args+=('')
args+=('a*b')
```

Trong Bash, cú pháp `(...)` khởi tạo mảng; `+=(...)` nối thêm các phần tử. Mỗi chuỗi có dấu nháy là **một phần tử** dù chứa khoảng trắng. Phần tử `''` biểu diễn một đối số rỗng thực sự, không phải “không có đối số”.

Quan sát:

```bash
printf 'Số phần tử: %s\n' "${#args[@]}"

index=0
for arg in "${args[@]}"; do
  printf 'args[%d]=<%q>\n' "$index" "$arg"
  ((index+=1))
done
```

- `${#args[@]}` là số phần tử mảng đã được gán.
- `"${args[@]}"` tạo **một đối số cho mỗi phần tử**.
- `%q` in biểu diễn escape phù hợp Bash để quan sát những ký tự khó thấy.

`%q` là công cụ debug, không phải định dạng trao đổi dữ liệu với mọi hệ thống; đừng dùng `eval` để nạp lại output `%q` từ nguồn không tin cậy.

### Bốn cách mở rộng không tương đương

| Cách viết | Hiệu ứng thường gặp |
|---|---|
| `"${args[@]}"` | Mỗi phần tử thành một đối số riêng |
| `"${args[*]}"` | Ghép toàn bộ thành **một** đối số; ký tự đầu của `IFS` thường dùng làm dấu nối |
| `${args[@]}` không quote | Có thể bị word splitting và globbing |
| `"$args"` | Thường chỉ lấy phần tử chỉ số 0 của indexed array |

**Quy tắc làm việc:** nếu chương trình cần toàn bộ mảng thành những đối số độc lập, chọn `"${args[@]}"`.

## 5. Hàm hiển thị ranh giới để tự kiểm tra

Ví dụ không yêu cầu chương trình ngoài:

```bash
show_argv() {
  printf 'argc=%s\n' "$#"

  local i=1
  local item
  for item in "$@"; do
    printf 'argv[%d]=<%q>\n' "$i" "$item"
    ((i+=1))
  done
}

values=('a b' '' '-n' 'a*b' $'dòng 1\ndòng 2')
show_argv "${values[@]}"

unset -f show_argv
```

**Kỳ vọng:** `argc=5`. Đối số thứ hai tồn tại nhưng rỗng; dấu sao trong `a*b` không được glob; newline trong phần tử cuối không tạo thêm đối số. Kết quả biểu diễn `%q` có thể khác cách in dữ liệu thô, nhưng giá trị logic và số lượng phần tử phải giữ nguyên.

Nếu bỏ dấu nháy của `"${values[@]}"`, kết quả có thể bị tách từ và mở rộng mẫu. **Mảng chỉ giải quyết vấn đề khi nó được mở rộng đúng cách.**

## 6. Bash: không có đối số khác một đối số rỗng

```bash
no_args=()
one_empty=('')

printf 'no_args = %s\n' "${#no_args[@]}"   # 0
printf 'one_empty = %s\n' "${#one_empty[@]}" # 1

count_args() { printf 'argc=%s\n' "$#"; }
count_args "${no_args[@]}"     # argc=0
count_args "${one_empty[@]}"   # argc=1
unset -f count_args
```

Đừng chỉ dùng `printf '%s\n' "${no_args[@]}"` để kiểm tra số lượng: Bash `printf` có thể vẫn in dòng rỗng với format đó khi không có đối số dữ liệu. Phải kiểm tra `${#array[@]}` hoặc `$#` tại nơi nhận đối số.

Một chương trình có thể hiểu **không có file** là đọc stdin nhưng **file tên chuỗi rỗng** là lỗi. Vì thế bảo toàn ranh giới bao gồm cả việc phân biệt hai tình huống này.

## 7. Bash: chuyển tiếp tham số script bằng `"$@"`

Giả sử chạy một script:

```bash
bash ./wrapper.sh 'file có dấu cách.txt' '-draft' ''
```

Trong script:

| Ký hiệu | Ý nghĩa |
|---|---|
| `$0` | Tên/cách gọi script hoặc shell theo ngữ cảnh |
| `$1` | `file có dấu cách.txt` |
| `$2` | `-draft` |
| `$3` | Chuỗi rỗng |
| `$#` | `3` |
| `"$@"` | Ba đối số riêng, không gộp |

Ví dụ nội dung `wrapper.sh`:

```bash
#!/usr/bin/env bash

printf 'Số đối số: %s\n' "$#"
for arg in "$@"; do
  printf 'Đối số: <%q>\n' "$arg"
done
```

Dùng `"$@"` khi wrapper cần gọi tiếp một chương trình khác với các tham số giữ nguyên. Ngược lại, `"$*"` gộp các tham số thành một chuỗi, làm mất khả năng khôi phục chắc chắn ranh giới — đặc biệt khi có đối số rỗng.

### Ví dụ trong một hàm

```bash
relay() {
  printf 'Số đối số nhận: %s\n' "$#"
  for x in "$@"; do
    printf '<%q>\n' "$x"
  done
}

relay 'a b' '' '-x'
unset -f relay
```

Hàm có tập tham số vị trí riêng trong thời gian chạy. Chúng không nên bị ghép thành một chuỗi rồi phân tích lại để forward.

## 8. `set --` có thể tạo danh sách tham số vị trí

Trong Bash, `set --` thay các tham số vị trí của ngữ cảnh hiện tại. Để thực hành không ảnh hưởng shell cha, dùng subshell:

```bash
(
  set -- 'a b' '' '-n'
  printf 'argc=%s\n' "$#"
  for value in "$@"; do
    printf '<%q>\n' "$value"
  done
)
```

Có thể chuyển mảng thành tham số vị trí:

```bash
(
  arr=('file một.txt' '-n' '')
  set -- "${arr[@]}"
  printf 'argc=%s\n' "$#"
)
```

Nếu mảng có 0 phần tử, `set -- "${arr[@]}"` đặt số tham số vị trí về 0; nó không tạo một đối số rỗng. Với POSIX `sh`, cú pháp mảng `arr=(...)` không khả dụng nhưng **tham số vị trí và `"$@"` vẫn có**. Đây là lựa chọn quan trọng khi viết script portable không phụ thuộc Bash.

## 9. Dựng mảng lệnh động từ các tùy chọn có cấu trúc

Giả sử công cụ có cú pháp:

```text
tool --format FORMAT --output PATH [--verbose] INPUT
```

Dựng mảng:

```bash
format='json'
output='./kết quả cuối.json'
input='báo cáo tháng 12.txt'
verbose=false

args=(--format "$format" --output "$output")

if [[ $verbose == true ]]; then
  args+=(--verbose)
fi

args+=("--" "$input")

printf 'Số thành phần: %s\n' "${#args[@]}"
for arg in "${args[@]}"; do
  printf '  <%q>\n' "$arg"
done

# Chỉ gọi khi công cụ thực sự hỗ trợ các option và --:
# tool "${args[@]}"
```

Ở đây **option** và **giá trị option** có vị trí riêng. `--verbose` là cờ chỉ thêm khi được yêu cầu; không tự truyền `--verbose false` nếu parser công cụ không hiểu dạng đó.

Thành phần `--` được đặt trước input để bảo vệ tên file bắt đầu bằng dấu `-` trong những công cụ hỗ trợ dấu kết thúc option. Các option có chủ đích phải nằm **trước `--`**. Lời gọi mẫu vẫn cần đối chiếu tài liệu của đúng công cụ vì không phải CLI nào cũng hiểu `--`.

## 10. Bảo toàn argv không đồng nghĩa ngăn option injection

Khi viết:

```bash
filename='-notes.txt'
args=("$filename")
printf 'Tên file trong mảng: <%q>\n' "${args[0]}"
```

Bash đã bảo toàn giá trị `-notes.txt`. Nhưng `cat "${args[@]}"` hoặc `ls "${args[@]}"` có thể hiểu dấu `-` là đầu option thay vì đường dẫn.

Hai cách phổ biến khi công cụ cho phép:

```bash
ls -l -- -notes.txt
ls -l ./-notes.txt
```

- `--`: dấu kết thúc option của công cụ đích, **nếu được hỗ trợ**.
- `./-notes.txt`: biểu diễn đường dẫn tương đối mà đối số bắt đầu bằng `.` chứ không phải `-`.

Tên file đúng một ký tự `-` còn có thể được nhiều chương trình hiểu là stdin/stdout ngay cả sau `--`; khi cần file tên `-`, `./-` thường rõ nghĩa hơn.

Vì vậy, một lời gọi an toàn cần **ba kiểm tra tách biệt**: ranh giới argv, ngữ pháp option của chương trình, và tính hợp lệ/quyền của đường dẫn.

## 11. Không xây mảng bằng cách tách lại một chuỗi command line

Giả sử dữ liệu nhận được:

```bash
options='--output "kết quả cuối.txt" --format json'

# Không làm:
# args=($options)
```

Bash không coi dấu nháy **nằm trong giá trị biến** là cú pháp quoting mới. Khi mở rộng `$options` không quote, shell có thể tách tại dấu cách và để lại những ký tự dấu nháy như dữ liệu.

Cách đúng là tạo cấu trúc ngay ở lúc nhận dữ liệu:

```bash
args=(--output 'kết quả cuối.txt' --format json)
```

Nếu nhận một chuỗi cấu hình từ nguồn ngoài, hãy **định nghĩa định dạng được phép** (JSON array, tham số CLI được parse, file cấu hình có parser) thay vì tự giả định dấu cách là ranh giới. Không khắc phục bằng:

```bash
# Không an toàn với chuỗi do người khác cung cấp:
# eval "tool $options"
```

`eval` phân tích lại dữ liệu thành **mã shell**; các ký tự `;`, `|`, `>` hoặc `$()` có thể thay đổi luồng thực thi. Mảng và lời gọi trực tiếp không cần bước phân tích lại như vậy.

## 12. Mảng Bash không tự kế thừa như môi trường của tiến trình

```bash
args=('a b' '' '-x')
```

Mảng tồn tại trong Bash hiện tại. Nó không tự biến thành biến môi trường biểu diễn đủ ranh giới cho mọi chương trình con. Nhưng bạn có thể truyền các **phần tử làm tham số vị trí** cho Bash con:

```bash
bash -c '
  printf "argc=%s\n" "$#"
  for value in "$@"; do
    printf "value=<%s>\n" "$value"
  done
' _ "${args[@]}"
```

Trong `bash -c 'script' name arg1 ...`, token `name` được dùng làm `$0`. Ở ví dụ trên, `_` là placeholder để ba phần tử mảng tiếp tục đi vào `$1`, `$2`, `$3`.

Khi cần đưa danh sách qua một file hoặc giao thức khác, dùng biểu diễn có cấu trúc như JSON array hoặc định dạng phân cách đủ chặt theo miền dữ liệu. Không dùng một chuỗi nối bằng dấu cách để lưu danh sách tên file tùy ý.

## 13. Lấy danh sách file từ glob hoặc find mà không làm vỡ tên

Trên Unix, tên file có thể chứa space, tab và LF. Vì vậy không dùng:

```bash
# Sai với tên file tùy ý:
# files=($(ls))
```

`ls` xuất văn bản phục vụ người đọc; command substitution kết hợp word splitting có thể phá vỡ tên file.

Dùng glob trực tiếp:

```bash
files=(./*.txt)

for path in "${files[@]}"; do
  # Nếu glob chưa khớp và được giữ nguyên như văn bản, bỏ qua.
  [[ -e "$path" || -L "$path" ]] || continue
  printf 'File: <%q>\n' "$path"
done
```

Trong Bash mặc định, glob không có kết quả có thể được giữ nguyên dạng literal; khi bật `nullglob`/`failglob`, hành vi khác. Cần xử lý trường hợp không có kết quả phù hợp cho script thực tế.

Với duyệt đệ quy, có thể đọc **danh sách phân cách NUL**:

```bash
files=()

while IFS= read -r -d '' path; do
  files+=("$path")
done < <(find . -type f -name '*.txt' -print0)

printf 'Có %s tên file\n' "${#files[@]}"
for path in "${files[@]}"; do
  printf '  <%q>\n' "$path"
done
```

Tên file POSIX không thể chứa NUL; vì vậy `find -print0` và `read -d ''` giữ được ranh giới ngay cả khi tên có LF. `< <(...)` là process substitution của Bash, không phải `sh` portable. Trong workflow sản xuất còn cần kiểm tra lỗi của `find`, không chỉ tin vào số file thu được.

## 14. PowerShell: mảng đối tượng và các giá trị chuỗi

PowerShell dùng `@(...)` để tạo mảng, trong đó mỗi phần tử có thể là một đối tượng .NET:

```powershell
$values = @(
    'a b'
    ''
    '-n'
    'a*b'
)

Write-Output "Số phần tử: $($values.Count)"

for ($i = 0; $i -lt $values.Count; $i++) {
    $item = [string]$values[$i]
    Write-Output ("[{0}] len={1} value=<{2}>" -f $i, $item.Length, $item)
}
```

Bốn phần tử giữ bốn giá trị; chuỗi rỗng là phần tử có độ dài 0. Đối với **cmdlet PowerShell**, việc truyền mảng giá trị là vấn đề parameter binding của PowerShell; đối với **native executable**, phải chuyển mảng thành các đối số chuỗi theo cơ chế dành cho native command.

Nối thêm:

```powershell
$arguments = @('--format', 'json')
$arguments += @('--output', 'kết quả cuối.json')
```

`+=` trên mảng PowerShell thường tạo mảng mới, vì mảng .NET có kích thước cố định. Với số lượng phần tử rất lớn, cân nhắc `System.Collections.Generic.List[object]` và các phương thức `Add`/`AddRange` thích hợp.

## 15. PowerShell: array splatting truyền tham số vị trí

Trong PowerShell, **splatting** là cú pháp dùng `@tên_biến` ở vị trí đối số của lệnh.

```powershell
function Show-Three {
    param(
        [string]$First,
        [string]$Second,
        [string]$Third
    )

    Write-Output "First=<$First>"
    Write-Output "Second=<$Second>"
    Write-Output "Third=<$Third>"
}

$positional = @('a b', '', '-n')
Show-Three @positional
Remove-Item Function:Show-Three
```

Ở đây **array splatting** truyền ba phần tử mảng làm **ba đối số vị trí**; `a b` không bị tách. Cần phân biệt với trường hợp cmdlet/hàm có một tham số được khai báo là mảng:

```powershell
function Show-Array {
    param([string[]]$Values)
    Write-Output "Count: $($Values.Count)"
}

$values = @('a b', '', '-n')
Show-Array -Values $values
Remove-Item Function:Show-Array
```

Trong ví dụ thứ hai, `$values` chính là **giá trị kiểu mảng của một tham số**. Cả hai có thể đúng, tùy chữ ký của hàm được gọi. Không mặc định cứ có mảng là phải splat: chọn theo hợp đồng tham số của nơi nhận.

## 16. PowerShell: hashtable splatting cho tham số có tên

Nếu muốn chỉ rõ tên tham số của cmdlet, dùng **hashtable splatting**:

```powershell
$options = @{
    Format = 'yyyy-MM-dd'
}

Get-Date @options
```

Khóa `Format` được PowerShell ràng buộc vào tham số `-Format` của `Get-Date`, còn giá trị `yyyy-MM-dd` là dữ liệu. Điều này khác với việc truyền cả hashtable làm một đối tượng cho một tham số.

Ví dụ tạo option có điều kiện:

```powershell
$options = @{
    Format = 'yyyy-MM-dd HH:mm'
}

# Chỉ thêm những khóa mà cmdlet thực sự hỗ trợ.
Get-Date @options
```

Có thể dùng cả array splatting và hashtable splatting trong các lời gọi phù hợp, nhưng cần tránh truyền trùng một tham số hoặc chọn sai vị trí. Với những cmdlet có parameter set khác nhau, tra cứu `Get-Command TenLenh -Syntax` khi cần.

### `$args` trong PowerShell không phải “mảng chung” bắt buộc

`$args` là **automatic variable** chứa các đối số chưa được ràng buộc vào tham số được khai báo trong những ngữ cảnh thích hợp. Nó không luôn chứa **toàn bộ** tham số người gọi truyền.

```powershell
function Show-Unbound {
    foreach ($item in $args) {
        Write-Output "Unbound: <$item>"
    }
}

Show-Unbound 'a b' '-x'
Remove-Item Function:Show-Unbound
```

Trong wrapper có interface rõ ràng, ưu tiên khai báo `param(...)` hoặc cơ chế phù hợp với lời gọi, thay vì dựa mọi thứ vào `$args`. Khi tự xây mảng, dùng tên dễ hiểu như `$forwardArgs` để tránh nhầm với biến tự động.

## 17. PowerShell gọi executable native: chú ý phiên bản

PowerShell có quy tắc **native argument passing** riêng khi chuyển tham số sang executable ngoài:

| Môi trường | Điểm cần xác minh |
|---|---|
| **Windows PowerShell 5.1** | Cơ chế Legacy có thể ảnh hưởng dấu nháy, backslash và việc giữ đối số rỗng |
| **PowerShell 7.3+** | Có chế độ `$PSNativeCommandArgumentPassing` như `Standard`, `Windows` và `Legacy` |
| **Chế độ Windows trong PowerShell mới** | Một số target như batch/cmd có thể dùng nhánh tương thích Legacy theo quy tắc của PowerShell |
| **Linux/macOS** | Gọi tiến trình thường dựa trên argv của hệ POSIX, nhưng lời gọi vẫn đi qua cơ chế của PowerShell |
| **Ứng dụng native tự phân tích command line** | Có thể không theo những quy tắc argv chuẩn mà người gọi trông đợi |

Ví dụ khi máy có Python và lệnh `python` được tìm đúng:

```powershell
$forwardArgs = @('a b', '', '-n', 'a*b')
& python -c 'import sys; print(repr(sys.argv[1:]))' @forwardArgs
```

Trên một hệ PowerShell và Python hỗ trợ cơ chế chuyển argv hiện đại, Python sẽ in bốn giá trị, gồm một chuỗi rỗng. Trên Windows PowerShell 5.1, ví dụ có thể khác vì cách truyền đối số Legacy. Hãy kiểm tra với **chương trình thật** và phiên bản triển khai thay vì suy ra từ cách biểu diễn mảng ở phía PowerShell.

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

PowerShell `--%` là *stop-parsing token* với giới hạn nền tảng/ngữ cảnh, **không phải** cơ chế chung thay thế mảng và splatting. Không gọi qua `cmd.exe /c` chỉ để “sửa dấu nháy” nếu không cần, vì điều đó bổ sung một lớp phân tích command line.

## 18. Python subprocess: danh sách đối số rõ ràng hơn chuỗi

Trong Python, `subprocess.run` mặc định dùng `shell=False`. Truyền một list giúp biểu diễn giá trị độc lập:

```python
import subprocess
import sys

values = ["a b", "", "-n", "a*b", "dòng 1\ndòng 2"]

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(repr(sys.argv[1:]))",
        *values,
    ],
    capture_output=True,
    check=True,
    text=True,
)

print(result.stdout.strip())
```

Python con nhận năm đối số, kể cả chuỗi rỗng và chuỗi chứa LF. Ví dụ không cần shell phân tích lại một chuỗi lệnh.

Cách cần tránh với dữ liệu chưa tin cậy:

```python
# Không làm:
# subprocess.run("mytool --output " + filename, shell=True)
```

`shell=True` yêu cầu một shell xử lý chuỗi, tạo nguy cơ **shell injection** nếu dữ liệu bị biến thành cú pháp. `shell=False` và list giảm nguy cơ đó nhưng **không tự ngăn option injection**: filename `--help` vẫn có thể bị parser của chương trình đích hiểu thành option.

Trên Windows, Python phải mã hóa list thành command line cho API tạo tiến trình; một executable dùng parser không chuẩn có thể cho kết quả khác kỳ vọng. Với dữ liệu nhị phân chứa NUL, cần dùng file/pipe/stream vì argv không thể biểu diễn NUL như một byte bên trong đối số POSIX.

## 19. Viết parser tham số: giữ ranh giới chưa đủ để hợp lệ

Mảng chuyển được tham số nguyên vẹn nhưng **không tự xác thực**:

- `--output` có được phép và cần bao nhiêu giá trị?
- `--verbose` là flag không có giá trị hay nhận Boolean?
- Có cho phép lặp option không?
- Chuỗi rỗng có là tên file hợp lệ không?
- Đường dẫn có tồn tại, thuộc thư mục được phép và có quyền xử lý không?
- `--` có phải cú pháp kết thúc option của chính chương trình đó không?

Một ví dụ parser Bash đơn giản nhận `--label VALUE` rồi đúng một input:

```bash
parse_demo() {
  local label=''
  local input=''

  while (( $# > 0 )); do
    case $1 in
      --label)
        if (( $# < 2 )); then
          printf 'Thiếu giá trị cho --label\n' >&2
          return 2
        fi
        label=$2
        shift 2
        ;;
      --)
        shift
        break
        ;;
      -*)
        printf 'Option không được hỗ trợ: <%s>\n' "$1" >&2
        return 2
        ;;
      *)
        break
        ;;
    esac
  done

  if (( $# != 1 )); then
    printf 'Cần đúng một input\n' >&2
    return 2
  fi

  input=$1
  printf 'label=<%s>; input=<%s>\n' "$label" "$input"
}

parse_demo --label 'bản 1' -- '-input.csv'
unset -f parse_demo
```

`--` là ranh giới được **parser này hỗ trợ tường minh**. Ví dụ không mở file hoặc thay đổi dữ liệu; nó chỉ minh họa cách xử lý từng tham số mà không tách lại chuỗi.

Trong PowerShell, để tạo interface người dùng rõ ràng, thường dùng `param(...)`, các thuộc tính `[Parameter()]`, `[ValidateNotNullOrEmpty()]` và ràng buộc tham số có tên thay vì tự parse một dòng văn bản.

## 20. Ma trận lỗi và hướng kiểm tra

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Đường dẫn có dấu cách biến thành nhiều argv | Mở rộng Bash thiếu nháy | `"$file"` hoặc `"${args[@]}"` |
| `a*b` mở rộng thành nhiều tên file | Globbing sau mở rộng thiếu quote | Quote biến/mảng |
| Đối số rỗng bị mất | Ghép chuỗi hoặc parser native kiểu cũ | Kiểm tra số argv và runtime đích |
| `"${args[*]}"` chỉ tạo một argv | Dùng `*` thay `@` | `"${args[@]}"` |
| Wrapper làm mất cấu trúc tham số | Dùng `$*` hoặc `$@` không quote | Dùng `"$@"` |
| Tên file `-n` bị hiểu thành flag | Option parser của chương trình | `--` nếu hỗ trợ hoặc `./-n` |
| Tên file chứa LF bị tách thành hai | Parse danh sách theo newline | Globbing hoặc NUL-delimited stream |
| PowerShell splatting báo tham số không hợp lệ | Nhầm vị trí và tham số có tên | Dùng `@array`/`@hashtable` theo hợp đồng |
| Native tool không nhận được đối số rỗng | Legacy native quoting | Xem phiên bản PowerShell và test argv thực |
| Chuỗi người dùng thành cú pháp lệnh | `eval`, `Invoke-Expression`, `shell=True` | Gọi trực tiếp bằng dữ liệu có cấu trúc |
| Script chạy ở terminal nhưng lỗi trong CI | Shell/phiên bản, cwd hoặc PATH khác | Xác định runtime và log argv an toàn |

**Thứ tự chẩn đoán:** (1) số lượng và nội dung từng argv; (2) shell và cơ chế native argument passing; (3) ngữ pháp option của công cụ; (4) working directory, đường dẫn và quyền; (5) mã thoát và stderr. Đừng bỏ qua bước kiểm tra giá trị thực mà chương trình đích nhận.

## 21. Thực hành Bash: năm đối số khác năm từ được ngăn bằng dấu cách

```bash
print_args() {
  printf 'argc=%s\n' "$#"
  local i=1
  local value

  for value in "$@"; do
    printf '%d => <%q>\n' "$i" "$value"
    ((i+=1))
  done
}

data=('tên có dấu cách' '' '-n' '*.txt' $'dòng 1\ndòng 2')
print_args "${data[@]}"

unset -f print_args
```

**Kỳ vọng:** `argc=5`, chuỗi rỗng vẫn là đối số thứ hai, wildcard `*.txt` không được glob và LF không làm tăng số đối số. Thử đổi thành `"${data[*]}"` sẽ cho **một** đối số hợp nhất; đó là khác biệt cần ghi nhớ.

Bạn có thể tự thêm một phần tử chứa tab `$'a\tb'` vào mảng rồi kiểm tra số lượng. Mục tiêu không phải thuộc biểu diễn output của `%q` mà là xác nhận **ranh giới dữ liệu**.

## 22. Thực hành PowerShell: array và hashtable splatting

```powershell
function Show-Three {
    param(
        [string]$A,
        [string]$B,
        [string]$C
    )

    Write-Output ("A=<{0}> len={1}" -f $A, $A.Length)
    Write-Output ("B=<{0}> len={1}" -f $B, $B.Length)
    Write-Output ("C=<{0}> len={1}" -f $C, $C.Length)
}

$positional = @('a b', '', '-x')
Show-Three @positional
Remove-Item Function:Show-Three

$named = @{
    Format = 'yyyy-MM-dd'
}
Get-Date @named
```

**Kỳ vọng:** ba tham số lần lượt chứa `a b`, rỗng và `-x`; chuỗi rỗng có độ dài 0. Hashtable dùng khóa `Format` như một tham số có tên của `Get-Date`.

Khi làm việc với executable native, kết quả còn tùy cách chuyển đối số của phiên bản PowerShell và parser chương trình đích. Hãy kiểm tra bằng chương trình in argv như ví dụ Python nếu cần xác nhận chính xác.

## 23. Quy tắc bảo mật và tính tái hiện

1. **Xây argv từ dữ liệu có cấu trúc ngay từ đầu.** Đừng dùng chuỗi lệnh để biểu diễn một danh sách tùy ý.
2. **Bash:** dùng `"${array[@]}"` và `"$@"` ở điểm truyền đối số; không nhầm với `*`.
3. **PowerShell:** chọn array splatting cho tham số vị trí, hashtable splatting cho tham số có tên; biết kiểu dữ liệu nơi nhận.
4. **Native executable:** xác minh phiên bản PowerShell và cách chương trình đích nhận quote/empty khi cần tính chính xác cao.
5. **Giữ nguyên ranh giới không đồng nghĩa đã xác thực.** Cần kiểm tra option, giá trị, đường dẫn, quyền và phạm vi dữ liệu.
6. **Không phân tích lại dữ liệu thành mã.** Tránh `eval`, `Invoke-Expression` và gọi shell với chuỗi có nội dung người dùng.
7. **Không đặt secret vào argv nếu có phương án an toàn hơn.** Trên nhiều hệ, command line có thể bị công cụ quan sát tiến trình ghi nhận.
8. **Dùng test có đếm đối số.** Gồm ca zero args, một empty arg, khoảng trắng, wildcard, LF và tên bắt đầu `-`.
9. **Tôn trọng khác biệt shell.** POSIX `sh` không có mảng indexed kiểu Bash; PowerShell splatting không giống Bash expansion.
10. **Kiểm tra mã thoát đúng thời điểm.** Trong Bash dùng `$?`, trong PowerShell dùng `$?`/`$LASTEXITCODE` theo loại lệnh; lệnh debug tiếp theo có thể thay đổi trạng thái cần kiểm tra.

## 24. Tình huống và câu hỏi tự kiểm tra

Một tác vụ xuất báo cáo có dữ liệu:

```text
output = "./kết quả quý 4.csv"
inputs = ["-notes.csv", "báo cáo.csv", ""]
```

Bạn cần gọi công cụ theo thứ tự `--output`, giá trị output, dấu `--` (nếu công cụ hỗ trợ), sau đó các input. Mảng Bash hoặc danh sách đối số phải giữ cả ba input riêng; tuy nhiên **input rỗng có hợp lệ hay không phải do ứng dụng quyết định**. Không tự loại nó đi chỉ vì muốn lời gọi “trông gọn”.

**Tự trả lời các câu hỏi sau:**

1. Vì sao một chuỗi có dấu nháy viết sẵn không tương đương mảng argv?
2. `"${args[@]}"` khác `"${args[*]}"` thế nào?
3. Bash có thể áp dụng hai phép biến đổi nào khi mở rộng biến không quote?
4. Mảng rỗng và mảng một phần tử `''` khác nhau ở điểm gì?
5. Wrapper cần dùng `"$@"` hay `"$*"` để giữ ba đối số có một chuỗi rỗng?
6. `set --` tác động tới phạm vi tham số vị trí nào?
7. Vì sao không dùng `args=($options)` khi `options` là chuỗi được ghép sẵn?
8. Mảng có đảm bảo tên `-notes.txt` được chương trình đích hiểu là file không?
9. Vì sao `files=($(ls))` thất bại với tên file chứa LF?
10. Điều gì khiến NUL phù hợp làm delimiter tên file POSIX?
11. Array splatting và hashtable splatting của PowerShell khác nhau về ý định nào?
12. `$args` tự động của PowerShell có luôn giữ mọi tham số đã được ràng buộc không?
13. Vì sao native executable có thể nhận argv khác nhau giữa Windows PowerShell 5.1 và PowerShell 7.3+?
14. `subprocess.run([program, *values])` khác `shell=True` với chuỗi ở điểm nào?
15. Vì sao tránh shell injection vẫn chưa chắc tránh option injection?
16. Khi debug một chương trình ở CI, vì sao nên biết cả shell version và argv thực tế?

**Gợi ý:** (1) chuỗi cần được parse lại; (2) `@` giữ từng phần tử, `*` gộp một; (3) word splitting và pathname expansion; (4) 0 so với 1 phần tử; (5) `"$@"`; (6) phạm vi gọi hiện tại; (7) dấu nháy nằm trong dữ liệu không tự thành cú pháp; (8) không, còn option parser; (9) LF là ký tự hợp lệ trong tên file POSIX; (10) tên file không thể chứa NUL; (11) vị trí so với có tên; (12) không; (13) cơ chế native argument passing khác; (14) danh sách đã có ranh giới so với chuỗi shell phải phân tích; (15) là hai lớp parser khác nhau; (16) vì đường truyền đối số phụ thuộc môi trường.

**Ghi nhớ:** hãy giữ từng đối số ở dạng **phần tử riêng** từ lúc nhận dữ liệu đến lúc gọi lệnh. Bash sử dụng mảng và `"${array[@]}"`/`"$@"`; PowerShell dùng mảng và splatting; API tạo tiến trình dùng danh sách đối số. Quoting, dấu kết thúc option và xác thực đầu vào vẫn cần được xử lý **đúng ở lớp tương ứng** để script an toàn và có thể kiểm tra.
