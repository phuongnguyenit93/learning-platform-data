# Gán giá trị và thời điểm mở rộng

## 1. Vì sao “gán biến” và “mở rộng biến” không phải cùng một việc?

Trong shell, dòng `name=An` hoặc `$name = 'An'` tạo/cập nhật giá trị; còn `"$name"` thường là **biểu thức đọc và mở rộng giá trị** tại một thời điểm thực thi. Khi hai thao tác xảy ra ở những thời điểm khác nhau, cùng một tên biến có thể tạo ra kết quả khác nhau:

```bash
name='An'
greeting="Xin chao $name"
name='Binh'
printf '%s\n' "$greeting"  # Xin chao An
printf 'Xin chao %s\n' "$name"  # Xin chao Binh
```

Ở phép gán `greeting="Xin chao $name"`, Bash **mở rộng** `$name` thành `An` ngay khi thực hiện dòng gán, rồi lưu chuỗi đã tạo. Thay đổi `name` sau đó không làm chuỗi `greeting` tự cập nhật.

Hiểu cách shell đọc, gán và mở rộng biến giúp giải quyết các lỗi như: dữ liệu chứa dấu cách bị tách thành nhiều đối số; `*.log` bất ngờ trở thành danh sách tên tệp; lệnh đọc giá trị cũ dù có phép gán “ngay trước tên lệnh”; kết quả của `$(...)` đã được tính quá sớm; biến trong script con không cập nhật shell cha.

Bài thuộc chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Kiến thức ở đây kết nối việc sử dụng shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và viết script Bash/PowerShell có kết quả ổn định, dễ kiểm tra.

## 2. Phân biệt giá trị, tên biến và biểu thức mở rộng

| Thành phần | Trong Bash | Trong PowerShell |
| --- | --- | --- |
| Gán giá trị | `name='An'` | `$name = 'An'` |
| Đọc giá trị biến | `"$name"`, `"${name}"` | `$name` |
| Mở rộng trong chuỗi | `"Xin chao $name"` | `"Xin chao $name"` |
| Chuỗi giữ nguyên ký tự `$` | `'Xin chao $name'` | `'Xin chao $name'` |
| Môi trường tiến trình | `export NAME=value` | `$env:NAME = 'value'` |
| Biểu thức tính khi thực thi | `$((2 + 3))`, `$(command)` | `(2 + 3)`, `$(expression)` |

“Mở rộng” ở đây nghĩa là shell **thay cú pháp đại diện bằng giá trị được tính** trong quá trình thực thi. Điều này khác với *đánh giá lại chuỗi như mã lệnh*. Nếu một biến chứa ký tự `$other`, việc đọc biến đó bình thường **không** tự mở rộng ký tự `$other` thêm một lần nữa.

Ví dụ Bash:

```bash
name='An'
template='Xin chao $name'
printf '%s\n' "$template"
# Xin chao $name
```

Lệnh `printf` nhận **chuỗi dữ liệu** `Xin chao $name`. Không dùng `eval` chỉ để “mở rộng lần hai”: `eval` diễn giải dữ liệu thành mã shell và có nguy cơ thực thi ngoài ý muốn nếu dữ liệu không hoàn toàn được kiểm soát.

## 3. Bash: mở rộng diễn ra vào lúc shell chuẩn bị chạy lệnh

Trong Bash, một lệnh không được thay biến ngay khi toàn bộ script được đọc vào bộ nhớ. Shell phân tích cấu trúc lệnh rồi thực hiện các phép mở rộng cần thiết **khi lệnh đó được thực thi**.

Ví dụ:

```bash
status='draft'
printf 'Lan 1: %s\n' "$status"
status='ready'
printf 'Lan 2: %s\n' "$status"
```

Kết quả là `Lan 1: draft` và `Lan 2: ready`. Hai lần tham chiếu `$status` được tính ở hai thời điểm khác nhau.

### 3.1. Trình tự mở rộng cơ bản của Bash

Ở mức khái quát, đối với các từ lệnh thông thường, Bash thực hiện những bước sau:

1. **Brace expansion** (nếu phù hợp), ví dụ `file-{a,b}.txt` tạo các từ `file-a.txt`, `file-b.txt`.
2. **Tilde expansion**, ví dụ `~/docs` dựa vào home của người dùng.
3. **Parameter expansion**, **arithmetic expansion**, **command substitution** và **process substitution** (khi được hỗ trợ); các cơ chế ở nhóm này được thực hiện theo quy tắc riêng của Bash, về cơ bản từ trái sang phải khi áp dụng.
4. **Word splitting** trên các phần mở rộng không được bảo vệ bằng quoting, theo quy tắc `IFS`.
5. **Filename expansion** (globbing) trên các mẫu ký tự phù hợp.
6. **Quote removal** để loại các ký tự trích dẫn dùng cho cú pháp.

Đây là mô hình quan trọng để dự đoán giá trị đầu vào của một chương trình. Không phải bước nào cũng diễn ra trong mọi ngữ cảnh: đặc biệt, **vế phải của phép gán biến dạng `name=value` trong Bash thông thường không trải qua word splitting và filename expansion** như đối số lệnh thông thường.

Ví dụ:

```bash
pattern='*.txt'
printf 'Du lieu goc: %s\n' "$pattern"
printf 'Khong quote: %s\n' $pattern
```

Dòng đầu luôn in chuỗi `*.txt`. Ở dòng sau, nếu CWD có các tệp khớp `*.txt`, Bash có thể thay mẫu thành **nhiều đối số tên tệp**. Nếu không có tệp phù hợp, cấu hình mặc định thường giữ nguyên mẫu, nhưng các tùy chọn như `nullglob` hoặc `failglob` có thể làm kết quả khác.

### 3.2. Thời điểm lưu giá trị tại phép gán

```bash
source_value='old'
snapshot="$source_value"
source_value='new'

printf 'snapshot=%s; source=%s\n' "$snapshot" "$source_value"
# snapshot=old; source=new
```

Bash lưu **kết quả đã mở rộng** ở thời điểm thực thi phép gán. Biến `snapshot` không lưu “liên kết trực tiếp” đến biến `source_value`.

Tương tự, `current_dir="$PWD"` lưu đường dẫn ngay lúc gán. Nếu script chạy `cd` sau đó, `current_dir` không tự đổi theo thư mục mới.

### 3.3. Vế phải phép gán khác đối số của lệnh

```bash
value='hai tu'
copy=$value
printf 'Mot doi so: <%s>\n' "$copy"
printf 'Nhieu doi so neu bo quote: <%s>\n' $copy
```

Ở `copy=$value`, nội dung gồm dấu cách được gán nguyên thành **một chuỗi**; Bash không tách nó thành hai biến hay nhiều từ lệnh. Ở `printf ... $copy` không quote, kết quả mở rộng có thể bị tách thành hai đối số `hai` và `tu`.

Một ví dụ khác:

```bash
pattern=*.md
printf 'Gia tri luu: %s\n' "$pattern"  # *.md
```

Dấu `*` ở vế phải phép gán thường được lưu như ký tự trong chuỗi. Khi **sử dụng** biến làm đối số không quote về sau, filename expansion mới có thể xảy ra.

## 4. Quoting quyết định phần nào được mở rộng

Quoting là cơ chế quyết định ký tự nào còn ý nghĩa cú pháp và kết quả mở rộng có thể bị tách hay không.

### 4.1. Dấu nháy đơn trong Bash

```bash
user='An'
printf '%s\n' 'Xin chao $user'
# Xin chao $user
```

Nháy đơn `'...'` giữ nội dung gần như nguyên văn. Trong chuỗi đó, `$user` không được mở rộng và dấu gạch chéo ngược không tự trở thành ký tự thoát.

### 4.2. Dấu nháy kép trong Bash

```bash
user='An'
printf '%s\n' "Xin chao $user"
# Xin chao An
```

Nháy kép `"..."` vẫn cho phép parameter expansion, command substitution, arithmetic expansion, nhưng giữ nội dung mở rộng thành một đối số trong phần lớn tình huống, không thực hiện word splitting và filename expansion trên nội dung đó.

Để chèn tên biến sát ký tự chữ, dùng dấu ngoặc nhọn:

```bash
prefix='build'
printf '%s\n' "${prefix}_output"
# build_output
```

Không viết `"$prefix_output"` nếu ý định là nối tên biến `prefix` với `_output`; Bash sẽ hiểu đó là tham chiếu đến **biến có tên `prefix_output`**.

### 4.3. Không quote: biến có thể trở thành nhiều đối số

```bash
file='bao cao.txt'
printf 'Co quote: <%s>\n' "$file"
printf 'Khong quote: <%s>\n' $file
```

Dòng có quote in một cặp ngoặc với `bao cao.txt`. Dòng không quote có thể in hai lần, một lần cho `bao` và một lần cho `cao.txt`. Trong script xử lý tệp, lệnh `cat $file` có nguy cơ vô tình yêu cầu đọc hai tệp khác nhau.

**Nguyên tắc thực hành:** quote kết quả mở rộng biến dạng chuỗi khi truyền làm đối số Bash, trừ khi chính bạn cố ý dùng cơ chế chia từ hoặc globbing và đã kiểm soát dữ liệu.

## 5. Mở rộng tham số trong Bash và giá trị mặc định

Bash cho phép viết biểu thức mở rộng tham số bên trong `${...}`. Những dạng sau có khác biệt quan trọng giữa **chưa gán** và **đã gán nhưng rỗng**:

| Biểu thức Bash | Khi biến chưa gán | Khi biến có giá trị rỗng | Tác động phụ |
| --- | --- | --- | --- |
| `"${x-default}"` | Dùng `default` | Giữ giá trị rỗng | Không gán `x` |
| `"${x:-default}"` | Dùng `default` | Dùng `default` | Không gán `x` |
| `"${x:=default}"` | Dùng và gán `default` | Dùng và gán `default` | Có thể làm đổi `x` |
| `"${x:+alternate}"` | Trả chuỗi rỗng | Trả chuỗi rỗng | Trả `alternate` khi `x` khác rỗng |

Ví dụ có thể chạy độc lập:

```bash
unset setting
printf 'Chua gan: %s\n' "${setting:-fallback}"

setting=''
printf 'Rong voi dau -: <%s>\n' "${setting-fallback}"
printf 'Rong voi dau :-: <%s>\n' "${setting:-fallback}"

printf 'Gan mac dinh: %s\n' "${setting:=fallback}"
printf 'Sau gan: %s\n' "$setting"
unset setting
```

Điểm cần nhớ: biểu thức `${setting:=fallback}` có **tác dụng gán biến khi chính biểu thức được mở rộng**. Ngay cả khi xuất hiện trong đối số của `printf`, nó vẫn có thể sửa trạng thái shell. Dùng nó khi muốn chủ động khởi tạo giá trị mặc định, tránh lạm dụng trong biểu thức khó đọc.

Nếu bật `set -u` (*nounset*) trong Bash, tham chiếu trực tiếp biến chưa khai báo có thể gây lỗi. Dạng `"${name:-fallback}"` thường là cách đọc an toàn khi biến có thể chưa được đặt. Không nên đặt `set -u` trong terminal tương tác chỉ để làm bài tập; hãy thử trong script riêng nếu cần.

## 6. Phép gán tạm thời trước lệnh: nhìn có vẻ gán trước nhưng đối số có thể dùng giá trị cũ

Bash cho phép đặt phép gán ở đầu một simple command:

```bash
MODE='old'
MODE='new' bash -c 'printf "Trong Bash con: %s\n" "$MODE"'
printf 'Trong Bash cha: %s\n' "$MODE"
```

Trong ví dụ, Bash con nhận `MODE=new` qua môi trường cho lần thực thi này, trong khi biến ở shell cha vẫn là `old`. Đây là cách truyền cấu hình **cho một lần gọi** chương trình, không cần thay đổi biến của cả phiên.

Nhưng xét:

```bash
MODE='old'
MODE='new' printf 'Doi so duoc mo rong: %s\n' "$MODE"
# Doi so duoc mo rong: old
```

Shell mở rộng đối số `"$MODE"` theo giá trị `old` khi chuẩn bị simple command. Phép gán tạm `MODE='new'` không khiến đối số đã mở rộng trước đó tự thay đổi. Lệnh được gọi có thể nhìn thấy môi trường tạm riêng, nhưng chuỗi đối số mà shell đã truyền vào vẫn là giá trị cũ.

Nếu muốn in giá trị tạm **bên trong một shell con**, cho shell con tự thực hiện phép mở rộng:

```bash
MODE='old'
MODE='new' bash -c 'printf "Mo rong trong con: %s\n" "$MODE"'
# Mo rong trong con: new
```

Lưu ý: các trường hợp đặc biệt như phép gán trước **special builtin**, hàm, hoặc shell ở chế độ POSIX có thể có quy tắc hiệu lực khác. Đối với ví dụ truyền biến cho chương trình ngoài, mô hình “giá trị tạm cho tiến trình được gọi” là cách hiểu thông dụng và an toàn.

## 7. Command substitution: tính giá trị khi thực thi phép mở rộng

Trong Bash, `$(command)` chạy một lệnh hoặc danh sách lệnh và thay biểu thức bằng **stdout** của lệnh đó:

```bash
result="$(printf 'line1\nline2\n')"
printf '%s\n' "$result"
```

Biểu thức `$(...)` được thực thi khi lệnh chứa nó được mở rộng; nó không được trì hoãn để chạy mỗi lần sử dụng `result`. Bash loại các ký tự xuống dòng ở **cuối** đầu ra của command substitution, nên `result` trong ví dụ không còn newline cuối.

### 7.1. Lưu kết quả ngay hay tính lại khi cần?

```bash
state='before'
snapshot="$(printf '%s' "$state")"
state='after'

printf 'Da luu: %s\n' "$snapshot"
printf 'Tinh bay gio: %s\n' "$(printf '%s' "$state")"
# Da luu: before
# Tinh bay gio: after
```

`snapshot` chứa chuỗi đã tính từ lúc gán; `$(printf ... "$state")` ở dòng cuối được tính ngay lúc dòng cuối thực thi.

Nếu cần tính động nhiều lần mà không muốn chép biểu thức, định nghĩa một hàm:

```bash
state='one'
show_state() { printf '%s\n' "$state"; }
show_state
state='two'
show_state
```

Hàm được gọi hai lần, và `"$state"` bên trong hàm được mở rộng tại **mỗi lần gọi**, khác với việc chỉ lưu một chuỗi kết quả từ trước.

### 7.2. Tác động lên biến trong command substitution

Trên Bash, command substitution thường chạy trong **môi trường subshell**. Vì vậy phép gán bên trong nó không cập nhật biến shell cha:

```bash
counter=0
captured="$(counter=99; printf 'ready')"
printf 'counter=%s; captured=%s\n' "$counter" "$captured"
# counter=0; captured=ready
```

Đây là khác biệt giữa “tính một biểu thức lấy kết quả” và “chạy trong ngữ cảnh biến của shell cha”. Nếu cần cập nhật biến cha, dùng phép gán ở shell cha hoặc giao tiếp qua stdout, tệp, hay cơ chế IPC rõ ràng.

### 7.3. Không để lẫn trạng thái lỗi khi gán

Một phép gán chứa command substitution có thể mang trạng thái của command substitution, nhưng bao nó bằng builtin khác có thể khiến trạng thái lỗi bị che khuất:

```bash
output="$(false)"
status=$?
printf 'Trang thai phep gan: %s\n' "$status"
# Trang thai phep gan: 1
```

Nếu cần cả `export` và kiểm tra lỗi, nên tách thành hai câu lệnh:

```bash
if output="$(some_command)"; then
    export output
else
    printf 'some_command that bai\n' >&2
    exit 1
fi
```

Ví dụ cuối dùng tên lệnh minh họa `some_command`; hãy thay bằng chương trình thực tế trong một script thử nghiệm. Khi đặt `export output="$(some_command)"` trong cùng câu lệnh, trạng thái thành công của `export` có thể che mã thoát khác 0 từ `some_command`.

## 8. Thời điểm mở rộng và chuyển hướng, here-document trong Bash

Vị trí đặt trích dẫn ảnh hưởng việc shell mở rộng cả dữ liệu đưa vào stdin.

Với here-document, nếu **delimiter có quoting**, nội dung thường không được mở rộng:

```bash
name='An'

cat <<'EOF'
Xin chao $name
EOF
# Xin chao $name
```

Nếu delimiter **không có quoting**, shell có thể mở rộng biến và command substitution trong nội dung theo quy tắc here-document:

```bash
name='An'

cat <<EOF
Xin chao $name
EOF
# Xin chao An
```

Đây là nguồn lỗi thường gặp khi sinh tệp cấu hình có ký tự `$`, đặc biệt với nội dung có thể chứa mật khẩu, template hoặc mã của một ngôn ngữ khác. Chọn delimiter có quote nếu muốn ghi đúng nguyên văn.

Một trường hợp khác là đường dẫn chuyển hướng:

```bash
target='./result file.txt'
printf 'OK\n' > "$target"
```

Dùng `"$target"` để giữ tên tệp có khoảng trắng thành một đường dẫn. Chuyển hướng `>` thường tạo hoặc ghi đè tệp đích; khi thử nghiệm, hãy chọn đường dẫn riêng để tránh mất dữ liệu cũ.

## 9. PowerShell: gán giá trị, chuỗi và thời điểm đánh giá

PowerShell có mô hình **biểu thức và đối tượng**. Biến như `$name` không cần `export` để được đọc trong cùng phiên PowerShell, nhưng biến PowerShell thông thường khác với biến môi trường `$env:NAME`. Không áp dụng trực tiếp quy tắc word splitting/globbing của Bash cho PowerShell.

### 9.1. Gán và đọc tại thời điểm gọi

```powershell
$name = 'An'
$message = "Xin chao $name"
$name = 'Binh'

Write-Output $message   # Xin chao An
Write-Output "Xin chao $name"  # Xin chao Binh
```

Tương tự Bash, `$message` chứa chuỗi đã được tạo ở lúc gán. Khi thực thi `Write-Output "Xin chao $name"` lần sau, PowerShell mở rộng lại `$name` với giá trị mới.

PowerShell cũng có chuỗi đơn và kép:

```powershell
$name = 'An'
'Xin chao $name'     # Giữ nguyên ký tự $
"Xin chao $name"     # Mo rong thanh Xin chao An
```

Trong chuỗi kép, tham chiếu biến đơn giản được mở rộng; **truy cập thuộc tính hoặc biểu thức phức tạp** nên dùng cú pháp `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'An'; Age = 20 }
"Ten: $($person.Name), tuoi: $($person.Age)"
# Ten: An, tuoi: 20
```

Nếu chỉ viết `"$person.Name"`, PowerShell không tự diễn giải toàn bộ chuỗi đó thành truy cập thuộc tính `Name` như ý định. Cú pháp `$($person.Name)` giúp truyền đạt rõ **phần nào phải được tính**.

### 9.2. Dấu nháy và chuỗi nhiều dòng trong PowerShell

PowerShell dùng here-string để lưu nội dung nhiều dòng:

```powershell
$name = 'An'

$literal = @'
Xin chao $name
'@

$expanded = @"
Xin chao $name
"@

Write-Output $literal
Write-Output $expanded
```

Here-string nháy đơn không mở rộng biến; here-string nháy kép có mở rộng. Khi lưu template hoặc sinh nội dung cấu hình, lựa chọn dấu quote ảnh hưởng ngay **thời điểm tạo chuỗi**. Chú ý dòng mở và đóng here-string phải tuân theo cú pháp PowerShell; trong ví dụ, hai dấu kết thúc `'@` và `"@` được đặt ở đầu dòng.

### 9.3. Thời điểm đánh giá `$(...)` và script block

Trong PowerShell, `$(expression)` là **subexpression operator**, không tự tạo một tiến trình shell con như `$(command)` của Bash. Nó cho phép đánh giá biểu thức hoặc lệnh trong ngữ cảnh PowerShell:

```powershell
$name = 'An'
$greeting = "Xin chao $($name.ToUpperInvariant())"
# $greeting la 'Xin chao AN'
```

Nếu muốn **trì hoãn** việc tính cho đến khi cần, có thể lưu **script block**:

```powershell
$mode = 'draft'
$showMode = { "Mode=$mode" }
$snapshot = "Mode=$mode"

$mode = 'ready'
& $showMode    # Mode=ready
$snapshot     # Mode=draft
```

Khi gán `$showMode = { ... }`, PowerShell tạo một đối tượng chứa mã; đoạn mã bên trong được đánh giá khi gọi `& $showMode`. Còn `$snapshot` là chuỗi đã mở rộng tại thời điểm gán.

Trong PowerShell, `& { ... }` thường thực thi script block trong scope con **của cùng tiến trình**; nếu cần cập nhật biến PowerShell ở scope gọi có thể dùng dot-sourcing `. { ... }` khi thích hợp. Đây là **quy tắc scope**, khác ranh giới tiến trình/subshell của Bash.

### 9.4. Biến môi trường PowerShell cũng được đọc tại thời điểm chạy

```powershell
$env:LESSON_MODE = 'staging'
$line = "Mode=$env:LESSON_MODE"
$env:LESSON_MODE = 'production'

Write-Output $line                   # Mode=staging
Write-Output "Mode=$env:LESSON_MODE" # Mode=production
Remove-Item Env:LESSON_MODE
```

Biến `$env:LESSON_MODE` nằm trong môi trường của tiến trình PowerShell. Các chương trình con khởi chạy sau khi biến được gán thường nhận môi trường tương ứng tại lúc tạo tiến trình. Việc chương trình con sửa môi trường riêng không làm môi trường của phiên PowerShell cha tự đổi.

## 10. Giá trị mặc định và sự khác nhau giữa PowerShell 5.1 và 7+

PowerShell 7 hỗ trợ toán tử null-coalescing `??`:

```powershell
# PowerShell 7+
$value = $null
$result = $value ?? 'mac dinh'
Write-Output $result   # mac dinh
```

Toán tử này chỉ dùng giá trị bên phải khi bên trái là **`$null`**. Nếu biến là chuỗi rỗng `''`, toán tử `??` vẫn giữ chuỗi rỗng. Vì vậy nó không tương đương hoàn toàn với `${value:-fallback}` của Bash, vốn cũng chọn giá trị mặc định khi biến rỗng.

Windows PowerShell 5.1 **không hỗ trợ** `??`. Có thể dùng `if` tương thích:

```powershell
$value = $null
if ($null -eq $value) {
    $result = 'mac dinh'
} else {
    $result = $value
}
Write-Output $result
```

Đối với dữ liệu từ môi trường, còn cần phân biệt chuỗi rỗng, biến không có, `$null` và quy tắc của phiên bản PowerShell/hệ điều hành. Tránh phụ thuộc vào một giả định mơ hồ về “biến rỗng” khi giá trị này quyết định nhánh script.

## 11. So sánh những lỗi hay gặp giữa Bash và PowerShell

| Hiện tượng | Vì sao xảy ra | Cách kiểm tra/sửa |
| --- | --- | --- |
| Bash in giá trị cũ với `X=new command "$X"` | Đối số `"$X"` được shell mở rộng trước khi lệnh gọi sử dụng phép gán tạm | Gán ở câu lệnh riêng nếu muốn thay đổi shell; hoặc để shell con tự mở rộng. |
| Bash truyền tên tệp có khoảng trắng thành hai đối số | `$path` không quote chịu word splitting | Dùng `"$path"` khi truyền một đường dẫn. |
| Bash thay `*.txt` bằng nhiều tên tệp | Mở rộng filename/glob từ từ lệnh không quote | Dùng quote khi cần ký tự nguyên văn; cân nhắc mảng nếu cần danh sách. |
| Biến trong chuỗi template không tự thay đổi | Chuỗi được mở rộng tại phép gán rồi lưu | Tính chuỗi mới khi cần; dùng hàm/script block nếu muốn trì hoãn. |
| Bash `$(...)` không sửa biến shell ngoài | Command substitution chạy trong môi trường subshell | Gán ở shell cha hoặc truyền dữ liệu kết quả rõ ràng. |
| PowerShell `"$obj.Prop"` cho kết quả lạ | Chỉ tên biến đơn giản được mở rộng trực tiếp | Dùng `"$($obj.Prop)"`. |
| Chuỗi PowerShell dùng quote đơn in nguyên `$name` | Quote đơn tạo chuỗi literal | Dùng quote kép nếu muốn mở rộng. |
| Dùng `??` trên Windows PowerShell 5.1 bị lỗi cú pháp | Toán tử chỉ có ở PowerShell 7+ | Dùng `if ($null -eq $value)` để tương thích. |
| Giá trị từ `$(command)` thiếu newline cuối | Bash loại các newline cuối ở command substitution | Đừng dùng command substitution để bảo toàn chính xác dữ liệu nhị phân hoặc newline cuối. |
| Script đọc giá trị biến ở môi trường khác kỳ vọng | Shell/tiến trình được khởi chạy với môi trường hoặc scope khác | In giá trị không nhạy cảm, xác minh shell, scope, CWD và thời điểm tạo tiến trình. |

Khi debug vấn đề mở rộng, hãy trả lời theo trình tự: **biến được gán ở đâu?** → **biểu thức được đánh giá lúc nào?** → **nó có nằm trong quote không?** → **lệnh thực thi trong shell/scope/tiến trình nào?**. Đây thường là cách nhanh nhất để xác định nguyên nhân thay vì chỉ nhìn giá trị in ra cuối cùng.

## 12. Thực hành tự kiểm tra

### Bài tập A — Chuỗi lưu sẵn và biến đang thay đổi

Dự đoán kết quả Bash:

```bash
word='one'
first="value=$word"
word='two'
printf '%s | %s\n' "$first" "value=$word"
```

**Đáp án:** `value=one | value=two`. Phép gán `first` đã lưu chuỗi với giá trị cũ; biểu thức thứ hai mở rộng tại lúc `printf` được thực thi.

### Bài tập B — Khác nhau giữa dấu quote

```bash
user='Lan'
printf '%s\n' 'Hello $user'
printf '%s\n' "Hello $user"
```

**Đáp án:** dòng đầu là `Hello $user`, dòng sau là `Hello Lan`. Nháy đơn bảo toàn ký tự; nháy kép cho phép parameter expansion.

### Bài tập C — Mở rộng trong cùng một lệnh với phép gán tạm

```bash
TAG='old'
TAG='new' printf '%s\n' "$TAG"
TAG='new' bash -c 'printf "%s\n" "$TAG"'
printf '%s\n' "$TAG"
```

**Đáp án:** lần lượt `old`, `new`, `old`. Lệnh `printf` đầu nhận đối số đã mở rộng theo môi trường ban đầu; Bash con mở rộng biến `TAG` trong môi trường tạm; shell cha không đổi giá trị `TAG`.

### Bài tập D — Giá trị mặc định có tác dụng phụ

```bash
unset option
printf 'Mot: %s\n' "${option:-safe}"
printf 'Hai: %s\n' "${option:=stored}"
printf 'Ba: %s\n' "$option"
unset option
```

**Đáp án:** `Mot: safe`, `Hai: stored`, `Ba: stored`. Biểu thức `:-` chỉ trả giá trị thay thế; `:=` đồng thời gán giá trị vào biến khi mở rộng.

### Bài tập E — PowerShell tính ngay hay trì hoãn?

```powershell
$count = 1
$saved = "count=$count"
$render = { "count=$count" }
$count = 2
Write-Output $saved
& $render
```

**Đáp án:** `count=1` rồi `count=2`. `$saved` là snapshot tại phép gán; `$render` chỉ đánh giá nội dung khi script block được gọi.

### Bài tập F — Hai dạng chuỗi nhiều dòng

Trong PowerShell:

```powershell
$name = 'Ha'
$a = @'
Hello $name
'@
$b = @"
Hello $name
"@
Write-Output $a
Write-Output $b
```

**Đáp án:** `$a` chứa nguyên văn `Hello $name`; `$b` chứa `Hello Ha`. Quote của here-string quyết định có mở rộng biến khi tạo chuỗi hay không.

## 13. Tổ chức script để việc mở rộng dễ kiểm soát

Một script rõ ràng nên phân biệt **đầu vào cấu hình**, **biến giữ kết quả tính tại một thời điểm**, và **hàm hoặc khối mã tính lại khi được gọi**. Hãy dùng tên biến phản ánh ý nghĩa: `config_path` là đường dẫn được chọn; `initial_mode` là bản chụp của trạng thái ban đầu; `get_current_mode` là hàm đọc trạng thái hiện tại.

Khi viết Bash, quote các giá trị dữ liệu được mở rộng và dùng mảng khi thật sự muốn truyền nhiều đối số. Khi viết PowerShell, ưu tiên biến/đối tượng và cú pháp `$()` cho truy cập thuộc tính trong chuỗi kép; tránh nhầm chuỗi kết quả với mã được giữ lại để thực thi. Đặc biệt không dùng `eval`, gọi shell bổ sung hoặc nối chuỗi tạo mã lệnh nếu dữ liệu chỉ cần được truyền như một đối số.

Mỗi lần nhìn thấy `$name`, `${name}`, `$(...)` hay `"$($object.Property)"`, hãy xác định **biểu thức đó được đánh giá lúc nào** và **kết quả trở thành dữ liệu gì**. Khi nắm được hai câu hỏi này, việc gán giá trị, đặt mặc định, mở rộng biến, cấu hình môi trường và kiểm soát luồng trong script sẽ dễ dự đoán hơn nhiều.
