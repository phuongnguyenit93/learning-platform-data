# Thời điểm mở rộng biến và biểu thức

Trong terminal, câu lệnh bạn gõ **không nhất thiết được thực thi y nguyên như những ký tự nhìn thấy**. Shell đọc và phân tích cú pháp, mở rộng biến hoặc biểu thức tại thời điểm thích hợp, rồi mới gọi lệnh hoặc chương trình. Những bước này quyết định dấu cách có tách thành nhiều đối số hay không, ký tự `*` có khớp tên tệp hay không, biểu thức `$(...)` có được chạy hay không, và vì sao một biến trong vòng lặp đôi khi hiển thị giá trị cũ.

Trong chương **Thực thi lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích **thời điểm mở rộng biến và biểu thức** trong Bash và PowerShell, đồng thời làm rõ trường hợp đặc biệt của CMD trên Windows. Đây là kiến thức nền khi viết script, xử lý quoting và đường dẫn, truyền biến môi trường, chuyển hướng luồng vào ra, dùng pipeline và kiểm tra mã thoát.

## 1. Mục tiêu

Sau khi học, bạn có thể:

- Phân biệt **phân tích cú pháp (parsing)**, **mở rộng (expansion/evaluation)** và **thực thi (execution)**.
- Dự đoán khi nào Bash thay `$name`, `$((...))`, `$(...)` và ký tự đại diện `*`; khi nào việc quoting ngăn tách đối số.
- Dùng dấu nháy phù hợp trong Bash và PowerShell để kiểm soát biến và biểu thức.
- Giải thích vì sao `%name%` trong khối lệnh CMD có thể giữ giá trị cũ, còn `!name!` thay đổi theo từng lần lặp.
- Tránh đánh giá lại chuỗi lệnh không cần thiết; lưu giá trị và mã thoát tại đúng thời điểm.

## 2. Ba thời điểm cần phân biệt

Hình dung khi người dùng nhập:

```bash
name='Lan'
printf 'Xin chào, %s\n' "$name"
```

Shell xử lý theo ý tưởng sau:

```text
Nguồn lệnh / dòng nhập
          │
          ▼
Phân tích cú pháp
  ├─ Tìm ranh giới lệnh, dấu nháy, toán tử, cấu trúc điều khiển
  └─ Xác định vị trí có thể mở rộng
          │
          ▼
Mở rộng / đánh giá tại thời điểm cần dùng
  ├─ $name  → Lan
  ├─ Tạo danh sách đối số cho lệnh
  └─ Dấu nháy ảnh hưởng cách tách kết quả
          │
          ▼
Thực thi lệnh với đối số đã hình thành
          │
          ▼
Nhận đầu ra và trạng thái kết thúc
```

Đây là mô hình khái quát, **không có nghĩa Bash, PowerShell và CMD dùng cùng một bộ quy tắc**. Chẳng hạn, Bash thực hiện mở rộng tham số rồi có thể tách từ và khớp tên tệp; PowerShell đánh giá biểu thức và truyền đối tượng vào pipeline; CMD còn có cơ chế mở rộng `%var%` từ lúc đọc **cả một khối trong ngoặc**.

Điểm chung là: **một chuỗi được lưu trong biến không tự biến thành cú pháp shell mới mỗi khi đem ra dùng**. Nếu muốn chạy một command, cần dùng cú pháp gọi command rõ ràng; tuyệt đối không coi một giá trị đầu vào là lệnh hợp lệ chỉ vì nó có chứa ký tự giống lệnh.

## 3. Bash: mở rộng tại lúc câu lệnh được thực thi

### 3.1. Đọc giá trị lúc dùng, không phải lúc định nghĩa tên biến

```bash
name='Lan'
printf '%s\n' "$name"   # Lan

name='Mai'
printf '%s\n' "$name"   # Mai
```

`"$name"` được mở rộng khi câu lệnh `printf` tương ứng được xử lý để thực thi. Nếu bạn tạo **một giá trị mới dựa trên biến** thì phép gán đó lấy giá trị **ở thời điểm phép gán diễn ra**:

```bash
name='Lan'
message="Xin chào, $name"

name='Mai'
printf '%s\n' "$message"  # Xin chào, Lan
printf '%s\n' "$name"     # Mai
```

Biến `message` đã nhận chuỗi `Xin chào, Lan`; Bash không nhớ một biểu thức động để tự tính lại khi `name` đổi. Hãy phân biệt **tạo chuỗi một lần** và **dùng biến trong mỗi lượt lặp**:

```bash
count=0
for label in A B C; do
  count=$((count + 1))
  printf 'Lượt %s: %s\n' "$count" "$label"
done
```

Mỗi lượt lặp, Bash thực thi lại phần thân, đánh giá `$((count + 1))` với giá trị `count` tại lượt đó. Kết quả lần lượt là `1`, `2`, `3`.

### 3.2. Các loại mở rộng quan trọng trong Bash

Trong những ngữ cảnh cho phép, Bash thực hiện các loại mở rộng có thứ tự đại thể như sau:

| Loại | Ví dụ | Khi nào/cách nào được xử lý |
| --- | --- | --- |
| Mở rộng dấu ngoặc (brace expansion) | `a{1,2}.txt` | Tạo các chuỗi thay thế từ cú pháp trước khi mở rộng biến; không truy cập nội dung tệp |
| Mở rộng dấu `~` | `~/logs` | Có quy tắc riêng theo vị trí và quoting, thường khi bắt đầu một từ |
| Mở rộng tham số | `"$name"`, `"${HOME}"` | Lấy giá trị tham số khi lệnh/gán cần được đánh giá |
| Mở rộng số học | `$((count + 1))` | Tính biểu thức số nguyên tại thời điểm mở rộng |
| Thay thế lệnh (command substitution) | `$(date)` | Chạy câu lệnh ở bên trong, dùng đầu ra làm giá trị |
| Tách từ (word splitting) | `$value` không được quote | Trong các ngữ cảnh thích hợp, kết quả mở rộng không được quote bị tách theo `IFS` |
| Khớp tên tệp (pathname expansion/globbing) | `*.txt` | Các ký tự mẫu có thể khớp những tên tệp tại thư mục đang xét |
| Bỏ cú pháp quote (quote removal) | `"..."`, `\` | Dấu nháy phục vụ shell bị loại khỏi đối số cuối cùng |

Đây là thứ tự mô tả **cho các ngữ cảnh chung của Bash**; không phải mọi dạng đều chạy ở mọi vị trí. Chẳng hạn vế phải của phép gán `name="$value"` không bị tách từ và glob như một đối số không quote của câu lệnh thông thường. Mở rộng brace có cú pháp riêng, không tạo cấu trúc `if` hoặc pipeline mới từ nội dung biến.

### 3.3. Single quote, double quote và không quote

```bash
name='Lan'

printf '%s\n' '$name'   # In đúng chữ $name
printf '%s\n' "$name"   # In Lan
printf '%s\n' $name     # Có thể in Lan; dễ sai nếu giá trị có dấu cách hoặc *
```

| Cách viết trong Bash | Tham số/biểu thức có mở rộng? | Tách từ và glob từ kết quả? |
| --- | --- | --- |
| `'$name'` | Không | Không |
| `"$name"` | Có | Không (trừ những quy tắc đặc biệt của `"$@"`) |
| `$name` | Có | Có thể có |
| `\` để escape ký tự `$` | Ngăn mở rộng ký tự `$` được escape | Phụ thuộc phần còn lại của từ |

Ví dụ thường gây lỗi:

```bash
value='một hai'
printf '[%s]\n' "$value"
# [một hai]

printf '[%s]\n' $value
# [một]
# [hai]
```

Nếu giá trị còn chứa `*`, việc không quote có thể **đọc danh sách tệp trong thư mục hiện tại để glob**, nên đầu ra phụ thuộc vị trí chạy. Không cần thử mở rộng này trên thư mục có dữ liệu quan trọng: quy tắc an toàn cho script là **quote các biến khi truyền thành đối số**, trừ khi bạn thực sự muốn tách từ hoặc glob.

Với nhiều đối số, Bash có cấu trúc phù hợp hơn là **mảng**:

```bash
files=('báo cáo 1.txt' 'báo cáo 2.txt')
printf '<%s>\n' "${files[@]}"
```

`"${files[@]}"` tạo **một đối số cho mỗi phần tử**, giữ nguyên dấu cách bên trong tên tệp. Biến chuỗi duy nhất chứa danh sách đường dẫn ngăn cách bằng dấu cách không thể thay thế an toàn cho mảng.

### 3.4. Mở rộng tham số có điều kiện: nhánh chỉ được tính khi cần

```bash
name=''
printf '%s\n' "${name:-khách}"    # khách vì name rỗng

name='Lan'
printf '%s\n' "${name:-khách}"    # Lan
```

Những dạng hay gặp:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `${var:-fallback}` | Nếu `var` không có hoặc rỗng, dùng `fallback`, không gán lại |
| `${var:=fallback}` | Nếu `var` không có hoặc rỗng, gán rồi dùng `fallback` |
| `${var:?message}` | Nếu `var` không có hoặc rỗng, báo lỗi với `message` |
| `${var:+alternative}` | Nếu `var` có và khác rỗng, dùng `alternative` |

Khác biệt giữa dấu `:` và không có `:`: `${var-default}` chỉ dùng mặc định khi **chưa được đặt**, còn `${var:-default}` cũng dùng mặc định khi biến **rỗng**.

Phần `fallback`/`alternative` của các phép mở rộng này có thể chứa các mở rộng khác, và chỉ được đánh giá **khi nhánh đó được chọn**:

```bash
label='có sẵn'
printf '%s\n' "${label:-$(printf 'mặc định')}"
# Không cần thực thi command substitution của nhánh mặc định.
```

Điều này hữu ích để tránh tính toán hoặc thực hiện lệnh không cần thiết. Với script có `set -u`, dạng `${maybe_unset:-}` cũng là cách truy cập biến có thể chưa được đặt mà không gây lỗi vì biến thiếu.

### 3.5. Số học và thay thế lệnh: chúng thực sự chạy lúc mở rộng

```bash
a=2
b=3
sum=$((a + b))
printf 'Tổng: %s\n' "$sum"
```

`$((...))` thực hiện **mở rộng số học của Bash**, không phải chạy một tệp chương trình tên `((...))`. Giá trị số học được tính trước khi câu lệnh bên ngoài nhận đối số.

Với command substitution:

```bash
result="$(printf 'dòng một\n')"
printf '<%s>\n' "$result"
# <dòng một>
```

Bash **thực thi lệnh bên trong `$(...)` khi mở rộng**, thu đầu ra chuẩn (stdout) làm nội dung chuỗi và loại bỏ các ký tự xuống dòng liên tiếp ở **cuối** đầu ra. Mã thoát và stderr vẫn là các khái niệm riêng; `$(...)` không mặc định thu stderr. Các thay đổi như `cd` bên trong command substitution cũng không đổi trực tiếp thư mục làm việc của shell cha.

So sánh:

```bash
literal='$(printf "đang chạy")'
printf '%s\n' "$literal"
# In nguyên văn $(printf "đang chạy"); không chạy printf bên trong chuỗi.

value="$(printf 'đang chạy')"
printf '%s\n' "$value"
# In đang chạy; command substitution đã được thực thi khi gán value.
```

**Không dùng `eval` để buộc một chuỗi biến thành mã lệnh** chỉ vì bạn muốn nội suy biến lần nữa. `eval` phân tích lại dữ liệu thành cú pháp shell và có thể thực thi thao tác ngoài dự kiến. Nếu cần chọn chương trình và tham số, hãy giữ **tên lệnh/đối số dưới dạng thành phần riêng**, thường là mảng hoặc lời gọi hàm.

### 3.6. Thời điểm lưu mã thoát và thời điểm mở rộng đường dẫn chuyển hướng

Trong Bash, `$?` là mã thoát của lệnh hoặc pipeline gần nhất; hãy lưu ngay sau lệnh cần theo dõi:

```bash
printf 'Xin chào\n'
status=$?
printf 'Mã thoát printf là %s\n' "$status"
```

Trong lệnh có chuyển hướng:

```bash
log_file='run.log'
printf 'Một dòng dữ liệu\n' >> "$log_file"
```

`"$log_file"` được mở rộng khi Bash chuẩn bị thực thi lệnh có redirection, để xác định **tệp đích**. `>>` thêm vào tệp (hoặc tạo tệp nếu chưa có); `>` có thể ghi đè nội dung cũ. Vì vậy, hãy xác minh giá trị đường dẫn và dùng quote trước khi chuyển hướng, đặc biệt khi tệp đích đến từ biến môi trường.

## 4. PowerShell: giá trị được đánh giá khi biểu thức chạy

PowerShell phân tích đầu vào thành biểu thức, command và đối số, nhưng **không dùng quy trình tách từ/globbing của Bash theo cùng một cách**. PowerShell có hệ thống đối tượng, property, pipeline và quy tắc quoting riêng.

### 4.1. Đánh giá chuỗi tại thời điểm tạo chuỗi

```powershell
$name = 'Lan'
$message = "Xin chào, $name"

$name = 'Mai'
$message      # Xin chào, Lan
"Xin chào, $name"  # Xin chào, Mai
```

Khi tạo `$message`, PowerShell đánh giá chuỗi double-quoted ngay lập tức. Sau đó `$message` chỉ giữ giá trị chuỗi đã tạo; đổi `$name` không tự làm thay đổi `$message`.

PowerShell cũng phân biệt các loại string:

```powershell
$name = 'Lan'

'Xin chào, $name'  # In nguyên văn $name
"Xin chào, $name"  # Thay bằng Lan
```

| Cách viết | Kết quả |
| --- | --- |
| `'giá trị $name'` | Literal, không nội suy `$name` |
| `"giá trị $name"` | Chuỗi mở rộng, nội suy biến đơn giản |
| `"giá trị $($obj.Property)"` | Chạy subexpression để lấy property/biểu thức |
| ``"`$name"`` | Escape dấu `$` bằng backtick để in `$name` |

Trong PowerShell, ký tự escape thông dụng là **backtick** (`` ` ``), không phải backslash như cách escape `$` trong Bash. `'$name'` và `"$name"` là hai cách khai báo chuỗi với hành vi khác nhau.

### 4.2. Nội suy property phải dùng subexpression `$()`

```powershell
$user = [pscustomobject]@{ Name = 'Lan' }

"Xin chào, $($user.Name)"  # Xin chào, Lan
"Xin chào, $user.Name"     # Có thể in biểu diễn của $user kèm nguyên văn .Name
```

Trong chuỗi mở rộng, `$user.Name` không tự mang ngữ nghĩa truy cập property giống biểu thức `$user.Name` ở ngoài chuỗi. Dùng `$($user.Name)` để cho PowerShell tính biểu thức đúng cách rồi chèn kết quả.

Khi ký tự sát biến có thể bị hiểu là một phần tên biến, phân định ranh giới rõ ràng:

```powershell
$name = 'Lan'
"${name}_report.txt"     # Lan_report.txt
```

**Subexpression `$()` được thực thi tại thời điểm string chứa nó được đánh giá**, kể cả khi nó gọi hàm hoặc cmdlet:

```powershell
$x = 2
"Giá trị: $($x + 1)"  # Giá trị: 3

$x = 7
"Giá trị: $($x + 1)"  # Giá trị: 8
```

Nếu kết quả là một tập nhiều đối tượng, việc đưa vào chuỗi sẽ **chuyển thành chữ** theo quy tắc định dạng/nối của PowerShell. Với các lệnh xử lý tệp, script tự động hoặc pipeline cần giữ cấu trúc dữ liệu, hãy truyền đối tượng/array trực tiếp thay vì biến mọi thứ thành string.

### 4.3. Here-string và thời điểm thực thi script block

PowerShell hỗ trợ here-string trên nhiều dòng. Dạng double-quoted có nội suy:

```powershell
$name = 'Lan'
$greeting = @"
Xin chào, $name
"@

$greeting  # Xin chào, Lan
```

Ngược lại, dạng single-quoted giữ nguyên ký tự:

```powershell
$literal = @'
Xin chào, $name
'@

$literal  # In nguyên văn $name
```

Với cú pháp here-string tương thích Windows PowerShell 5.1, dấu bắt đầu `@"` / `@'` cần kết thúc dòng và dấu kết thúc `"@` / `'@` đặt đúng đầu dòng.

Một **script block** `{ ... }` lưu code để thực thi **khi được gọi**, thay vì thực thi ngay khi được tạo:

```powershell
$count = 1
$show = { "count = $count" }

$count = 2
& $show               # count = 2
```

Đối lập với cách tạo string `"count = $count"` trước đó, đoạn code trong script block đánh giá `$count` khi bạn dùng toán tử gọi `&`. Phạm vi biến (scope) và môi trường thực thi vẫn cần được xem xét nếu script block được truyền vào job/tiến trình từ xa.

### 4.4. Giá trị biến, lời gọi lệnh và toán tử `&`

PowerShell không coi chuỗi có dấu cách là một dòng lệnh cần phân tích lần nữa:

```powershell
$commandText = 'Write-Output Xin chào'

# & cần tên chương trình/hàm/script; đây không phải lời gọi hợp lệ tới
# Write-Output với hai đối số như ta có thể tưởng.
# & $commandText

$commandName = 'Write-Output'
& $commandName 'Xin chào'
```

Cách cuối truyền **tên lệnh** và **đối số** riêng biệt, dễ kiểm tra hơn so với đánh giá lại chuỗi bằng `Invoke-Expression`. Khi gọi ứng dụng ngoài, có thể kiểm tra việc truyền đối số theo phiên bản PowerShell và hệ điều hành; cách quote của Bash không tự áp dụng cho PowerShell.

### 4.5. Mã thoát và phạm vi đánh giá

```powershell
# Một lệnh PowerShell đơn giản
Write-Output 'hoàn thành'
$ok = $?                 # Lưu ngay cờ thành công của câu lệnh trước
"Thành công: $ok"
```

`$?` trong PowerShell mang giá trị Boolean báo thành công của lệnh/pipeline gần nhất, khác với mã thoát số nguyên `$?` của Bash. Sau chương trình ngoài (native command), đọc **`$LASTEXITCODE`** nếu cần mã thoát số nguyên; hãy chụp lại ngay tại điểm cần đánh giá. Đừng chạy thêm câu lệnh khác rồi mới suy đoán trạng thái của lệnh cũ.

## 5. CMD: `%var%` có thể mở rộng trước cả vòng lặp

**Command Prompt (cmd.exe)** của Windows có một điểm dễ gây nhầm: với khối lệnh đặt trong `(...)`, biến ở dạng **`%name%` có thể được thay thế ngay khi CMD đọc/phân tích toàn khối**, trước khi các lệnh bên trong lần lượt thực thi.

### 5.1. Ví dụ trong tệp `.bat` / `.cmd`

```bat
@echo off
setlocal
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo percent expansion: %count%
)

echo After loop: %count%
endlocal
```

Trong khối `for (...) do (...)`, cả ba lần `echo percent expansion: %count%` có thể in **`0`** vì `%count%` đã được thay bằng giá trị trước khi vòng lặp chạy. Dòng sau vòng lặp in **`3`**, vì đó là một lệnh được đọc sau khi vòng lặp kết thúc.

Đây là ví dụ **cho batch file**. Nếu gõ trực tiếp vào CMD tương tác, tham số vòng lặp dùng `%i` thay vì `%%i`.

### 5.2. Delayed expansion: `!name!` đọc giá trị đang thay đổi

```bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo percent: %count%, delayed: !count!
)

endlocal
```

Trong ví dụ này, `%count%` ở trong khối vẫn có thể in `0` mỗi lượt, còn `!count!` lần lượt in `1`, `2`, `3`, vì CMD thực hiện **delayed expansion** khi thực thi phần tương ứng. `setlocal` giúp giới hạn thay đổi môi trường cho batch hiện tại; `endlocal` kết thúc phạm vi đó.

**Cảnh báo khi xử lý dữ liệu có `!`:** Bật delayed expansion có thể khiến dấu chấm than trong dữ liệu đầu vào bị xử lý như cú pháp, làm thay đổi nội dung mong muốn. Khi dữ liệu là đường dẫn hoặc chuỗi tùy ý có `!`, cân nhắc tắt delayed expansion tại phần đọc dữ liệu, hoặc thiết kế lại cách truyền biến.

### 5.3. Đối chiếu cú pháp biến ở ba shell

| Ý định | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Đọc biến `PATH` | `"$PATH"` | `$env:PATH` | `%PATH%` |
| Đặt biến thông thường | `name='Lan'` | `$name = 'Lan'` | `set "name=Lan"` |
| Đọc biến trong chuỗi | `"Hi $name"` | `"Hi $name"` | `echo Hi %name%` |
| Giá trị mới mỗi lượt khối lặp | Mở rộng theo lần lệnh chạy | Đánh giá theo lần lệnh chạy | Thường cần `!name!` và delayed expansion |
| Ngăn nội suy theo cú pháp điển hình | `'$name'` | `'$name'` | Quoting không ngăn `%name%` được thay trong CMD |

**Không áp dụng quy tắc CMD sang PowerShell** chỉ vì cả hai đều chạy trên Windows. Chỉ lệnh nào thật sự được `cmd.exe` diễn giải mới tuân cơ chế `%var%` và delayed expansion của CMD.

## 6. Các bẫy thường gặp khi trộn dữ liệu và cú pháp

### 6.1. Nội dung biến không tự trở thành cú pháp mới

**Bash:**

```bash
text='$(printf KHÔNG_CHẠY)'
printf '%s\n' "$text"
```

Kết quả là nội dung nguyên văn `$(printf KHÔNG_CHẠY)`; không tự chạy command substitution trong chuỗi được lưu. Tương tự, một dấu `;` nằm trong **giá trị biến** không tự trở thành toán tử ngăn cách lệnh ở lượt mở rộng bình thường. Tuy vậy, việc không quote giá trị Bash vẫn có thể gây **tách đối số hoặc khớp tên tệp**, tạo lỗi khác.

**PowerShell:**

```powershell
$text = '$($x + 1)'
"Nội dung: $text"
```

Kết quả giữ nguyên `$($x + 1)` như nội dung biến `$text`, chứ không đánh giá phép cộng mới. Dù vậy, khi tự dùng `Invoke-Expression` hoặc `eval`, bạn chủ động yêu cầu phân tích lại cú pháp, có thể chạy lệnh ngoài ý muốn. Tránh thiết kế tự động hóa dựa trên đánh giá lại chuỗi đầu vào.

### 6.2. Thời điểm nội suy và thời điểm truyền vào lệnh có thể khác nhau

```bash
name='Lan'
early="Xin chào $name"

name='Mai'
printf '%s\n' "$early"        # Xin chào Lan
printf '%s\n' "Xin chào $name" # Xin chào Mai
```

Điểm khác nhau là **khi nào chuỗi được tạo**, không phải cú pháp `printf` có gì đặc biệt. Cùng nguyên tắc áp dụng cho PowerShell:

```powershell
$name = 'Lan'
$early = "Xin chào $name"
$name = 'Mai'
$early                  # Xin chào Lan
"Xin chào $name"        # Xin chào Mai
```

### 6.3. Mở rộng không đúng ngữ cảnh làm sai đường dẫn và danh sách đối số

```bash
target='báo cáo cuối.txt'

# Đúng: một đối số là toàn bộ đường dẫn
printf 'Tên tệp: <%s>\n' "$target"

# Sai khi muốn một đối số; có thể tách thành hai
printf 'Tên tệp: <%s>\n' $target
```

Trong PowerShell, sử dụng các tham số như `-LiteralPath` để tránh PowerShell giải nghĩa ký tự wildcard trong **đối số đường dẫn** khi cmdlet hỗ trợ. Ví dụ `Get-Item -LiteralPath $target` để tham chiếu chính xác một tên tệp có `[` hoặc `*` thay vì coi chúng là mẫu `-Path`. Cơ chế wildcard ở tham số cmdlet PowerShell khác **globbing trước khi gọi lệnh** của Bash.

### 6.4. Dấu nháy ảnh hưởng tại cả lúc lưu và lúc sử dụng

**Bash:**

```bash
name='Lan'
literal='$name'           # Lưu nguyên văn năm ký tự $name
expanded="$name"          # Lưu Lan

printf '%s\n' "$literal"  # $name
printf '%s\n' "$expanded" # Lan
```

**PowerShell:**

```powershell
$name = 'Lan'
$literal = '$name'
$expanded = "$name"

$literal                 # $name
$expanded                # Lan
```

Quoting tại lần tạo chuỗi quyết định có nội suy ở **lần đó** hay không. Quoting khi dùng biến sau này quyết định cách giá trị được truyền (đặc biệt với Bash), nhưng **không khiến nội dung chuỗi tự nội suy lại**.

## 7. Quy trình xác định thời điểm mở rộng khi đọc script

Khi gặp một đoạn lệnh khó đoán kết quả, hãy tự hỏi theo thứ tự:

1. **Shell nào đọc lệnh?** Bash, PowerShell, CMD hay một shell khác? Đừng suy từ tên ứng dụng terminal.
2. **Shell đang đọc một lệnh hay cả khối?** Trong CMD, dấu ngoặc `(...)` có thể quyết định thời điểm `%var%` được thay.
3. **Biến được đặt khi nào?** Đặt trước hay sau khi tạo chuỗi, trước hay trong vòng lặp? Có tạo string snapshot hay còn biểu thức sẽ đánh giá sau?
4. **Có quote không?** Với Bash, `'...'`, `"..."` và không quote rất khác nhau; với PowerShell, `'...'` và `"..."` quy định có nội suy chuỗi.
5. **Có biểu thức sẽ được thực thi không?** `$(...)` và `$((...))` trong Bash, `$()` trong PowerShell, hoặc `!var!` của CMD có delayed expansion.
6. **Kết quả dùng ở đâu?** Đối số, đường dẫn, đích redirection, thông điệp log hay điều kiện? Mỗi ngữ cảnh có quy tắc riêng.
7. **Mã thoát còn phản ánh lệnh cần kiểm tra không?** Lưu `$?` trong Bash, `$?` hoặc `$LASTEXITCODE` trong PowerShell ngay khi cần.

| Dấu hiệu | Lỗi thường gặp | Cách sửa |
| --- | --- | --- |
| Bash in `$name` nguyên văn | Dùng single quote `'...'` | Dùng double quote `"..."` nếu muốn mở rộng |
| Bash chia tên tệp có dấu cách | Dùng biến không quote | Dùng `"$path"` hoặc mảng `"${items[@]}"` |
| Bash chạy phép thay thế lệnh ngoài ý muốn | Dùng `$(...)` trong chuỗi double quote | Dùng single quote nếu muốn lưu nguyên văn |
| PowerShell in `.Name` sau một đối tượng | Viết `"$obj.Name"` | Dùng `"$($obj.Name)"` |
| PowerShell string giữ giá trị cũ | String đã nội suy khi gán | Tạo lại string sau khi cập nhật biến, hoặc dùng script block khi phù hợp |
| CMD in `0` trong mọi lượt lặp | `%count%` mở rộng khi đọc cả khối | Dùng `setlocal EnableDelayedExpansion` và `!count!` nếu dữ liệu phù hợp |
| CMD làm mất dấu `!` trong dữ liệu | Delayed expansion can thiệp chuỗi | Tắt delayed expansion lúc cần giữ nguyên dữ liệu |

## 8. Thực hành có lời giải

### Bài 1 — Dự đoán snapshot và giá trị mới trong Bash

```bash
x=4
snapshot="Giá trị $x"
x=9

printf '%s\n' "$snapshot"
printf 'Giá trị %s\n' "$x"
```

**Câu hỏi:** Hai dòng in gì? **Đáp án:** `Giá trị 4` rồi `Giá trị 9`. `snapshot` đã nhận chuỗi có số 4 lúc gán, trong khi câu lệnh cuối đọc `x` lúc thực thi.

### Bài 2 — Đoán số lượng đối số

```bash
text='một hai'
printf '<%s>\n' "$text"
printf '<%s>\n' $text
```

**Câu hỏi:** Hai lần `printf` khác gì? **Đáp án:** Lần đầu chỉ nhận một đối số `một hai`. Lần hai nhận hai đối số `một` và `hai` do word splitting; vì thế in hai dòng. Khi truyền tên tệp/chuỗi, nên dùng dạng quote.

### Bài 3 — Nội suy thuộc tính trong PowerShell

```powershell
$item = [pscustomobject]@{ Count = 3 }
"Số lượng: $($item.Count)"
```

**Câu hỏi:** Vì sao cần `$()`? **Đáp án:** Để PowerShell đánh giá biểu thức property `$item.Count` rồi đưa kết quả `3` vào chuỗi, thay vì chỉ nội suy biến `$item` và giữ `.Count` thành chữ.

### Bài 4 — Mở rộng biến trong khối batch

```bat
@echo off
setlocal EnableDelayedExpansion
set "n=10"
(
    set "n=20"
    echo A=%n%
    echo B=!n!
)
endlocal
```

**Câu hỏi:** `A` và `B` là bao nhiêu? **Đáp án:** `A=10`, `B=20`. CMD đọc và mở rộng `%n%` tại thời điểm đọc khối; `!n!` lấy giá trị sau phép `set` khi dòng được thực thi.

### Bài 5 — Chọn cách biểu diễn command và tham số

Bạn nhận một tên công cụ và một đường dẫn có dấu cách. Hãy chọn cách gọi không đánh giá lại chuỗi lệnh:

**Bash:**

```bash
tool='printf'
args=('%s\n' 'báo cáo cuối.txt')
"$tool" "${args[@]}"
```

**PowerShell:**

```powershell
$tool = 'Write-Output'
& $tool 'báo cáo cuối.txt'
```

**Giải thích:** Trong hai ví dụ, tên command và đối số được tách bạch. Không cần `eval`, `Invoke-Expression` hay nối chuỗi để shell phân tích lại. Trong Bash, một chương trình ngoài có thể nhận từng đối số riêng qua mảng; trong PowerShell, toán tử `&` gọi đúng command với tham số đã truyền.

## 9. Ghi nhớ

- **Giá trị biến thường được đọc khi biểu thức/lệnh tương ứng được đánh giá; giá trị chuỗi đã tạo trước đó không tự cập nhật.**
- **Bash:** Phân tích cú pháp khác mở rộng tham số; dấu nháy ảnh hưởng cách tạo đối số. `$(...)` thực thi lệnh, `$((...))` tính số học và biến không quote có thể bị tách từ, glob.
- **PowerShell:** Chuỗi single quote là literal, double quote có nội suy; dùng `$()` để đánh giá property/biểu thức trong chuỗi; script block được đánh giá khi gọi.
- **CMD:** `%var%` trong khối `(...)` có thể được mở rộng sớm; `!var!` cùng delayed expansion lấy giá trị trong quá trình thực thi, nhưng cần thận trọng với dữ liệu chứa dấu `!`.
- **Khi tự động hóa**, tách lệnh khỏi dữ liệu, quote đường dẫn đúng shell, lưu mã thoát ngay tại điểm cần, và tránh phân tích lại chuỗi do người dùng hoặc nguồn ngoài cung cấp.
