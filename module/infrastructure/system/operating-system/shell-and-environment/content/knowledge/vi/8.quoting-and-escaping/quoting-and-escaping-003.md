# Dấu gạch chéo ngược và nối dòng trong Bash

Trong Bash, dấu gạch chéo ngược `\` (*backslash*) thường dùng để **bảo vệ ký tự đứng ngay sau nó** khỏi cách diễn giải đặc biệt của shell. Khi `\` đứng **ngay trước ký tự xuống dòng**, nó còn có thể **nối hai dòng vật lý thành một phần của cùng câu lệnh**. Nhưng ý nghĩa của backslash phụ thuộc ngữ cảnh: ở ngoài dấu nháy, trong nháy đơn, trong nháy kép, trong chuỗi `$'...'` và trong *here-document*, quy tắc không giống nhau.

Bài học thuộc chương **Trích dẫn và ký tự** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nắm vững các quy tắc này giúp bạn dùng quoting, đường dẫn chứa khoảng trắng, biến môi trường, pipeline và script Bash một cách chính xác; đồng thời nhận diện khác biệt khi chuyển sang PowerShell.

> **Phạm vi:** Các quy tắc chính là của **Bash**, không mặc nhiên áp dụng cho PowerShell, Windows Command Prompt hay Python. Những ví dụ dùng `printf` để hiển thị kết quả vì `echo` có khác biệt về diễn giải tùy chọn và backslash giữa các môi trường.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích chức năng của `\` ngoài dấu nháy, trong nháy đơn và trong nháy kép.
- Phân biệt **escape ký tự**, **chuỗi escape như `\n`**, và **nối dòng bằng `\` + newline**.
- Viết lệnh nhiều dòng mà không vô tình thay đổi số đối số hoặc sinh thêm câu lệnh.
- Phát hiện lỗi do khoảng trắng sau `\` và tệp dùng xuống dòng **CRLF**.
- Phân biệt `$'...'`, cách giải mã của `printf` và các loại here-document.
- Truyền giá trị biến, tên file và ký tự đặc biệt đúng cách; tránh dùng `eval` với dữ liệu.
- So sánh quy tắc backslash của Bash với backtick của PowerShell và caret của `cmd.exe`.

## 2. Hai vai trò của backslash: escape và nối dòng

Ở mức cơ bản, `\` có hai vai trò:

1. **Escape ký tự kế tiếp:** làm cho ký tự đó được hiểu như dữ liệu literal thay vì một ký hiệu cú pháp shell khi quy tắc ngữ cảnh cho phép.
2. **Line continuation:** nếu ký tự ngay tiếp theo là **newline thật**, Bash có thể loại bỏ cả `\` lẫn newline, rồi đọc phần sau như đoạn tiếp nối của cùng dòng logic.

~~~mermaid
flowchart TD
    A["Bash gặp backslash"] --> B{"Backslash nằm trong loại quoting nào?"}
    B -->|"Ngoài dấu nháy"| C{"Ký tự kế tiếp là newline?"}
    C -->|Có| D["Loại bỏ backslash + newline"]
    C -->|Không| E["Escape ký tự kế tiếp"]
    B -->|"Nháy kép"| F{"Theo sau bởi $, backtick, nháy kép, backslash hoặc newline?"}
    F -->|Có| G["Áp dụng escape tương ứng"]
    F -->|Không| H["Giữ lại backslash"]
    B -->|"Nháy đơn"| I["Giữ nguyên backslash và nội dung literal"]
~~~

Quy tắc ở đây dành cho các dạng quoting **thông thường**. `$'...'` và here-document có cách xử lý riêng sẽ được trình bày sau.

**Không nên hiểu backslash là “escape mọi thứ cho đến hết dòng”.** Nó chủ yếu tác động đến **một ký tự tiếp theo**, hoặc tạo cặp `\` + newline có ý nghĩa nối dòng.

## 3. Backslash ngoài dấu nháy

Khi không nằm trong dấu nháy, một backslash đứng trước một ký tự không phải newline có thể bảo vệ ký tự đó.

### Dấu cách trở thành dữ liệu

~~~bash
printf '<%s>\n' hello\ world
printf '<%s>\n' hello world
~~~

Kết quả:

~~~text
<hello world>
<hello>
<world>
~~~

Lệnh đầu chuyển `hello world` thành **một đối số**, vì `\ ` bảo vệ khoảng trắng. Lệnh thứ hai có hai đối số, `hello` và `world`.

Tương đương với ví dụ đầu nhưng dễ đọc hơn:

~~~bash
printf '<%s>\n' "hello world"
~~~

Với đường dẫn dài, có nhiều ký tự đặc biệt hoặc được lấy từ biến, nên **quote toàn bộ giá trị** thay vì tự thêm backslash trước từng dấu cách.

### Bảo vệ ký tự đặc biệt của shell

~~~bash
printf '%s\n' \$HOME
printf '%s\n' \*
printf '%s\n' hello\;world
~~~

Ba đối số được in lần lượt là `$HOME`, `*` và `hello;world`:

- `\$` không cho Bash mở rộng `$HOME` thành đường dẫn thư mục home.
- `\*` giữ dấu sao literal thay vì áp dụng globbing.
- `\;` không để dấu `;` kết thúc một lệnh shell.

Nếu muốn đưa một backslash literal ra ngoài dấu nháy:

~~~bash
printf '%s\n' a\\b
~~~

Bash xử lý `\\` thành một backslash trong đối số `a\b`. `printf '%s\n'` in đối số ấy nguyên văn: nó **không** tự giải mã `\b` thành ký tự điều khiển chỉ vì đối số có backslash.

## 4. Nháy đơn: `\` là dữ liệu literal

Trong Bash, nháy đơn `'...'` giữ nguyên giá trị literal của mọi ký tự bên trong, kể cả backslash.

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' 'a\b'
printf '%s\n' 'first\nsecond'
~~~

Kết quả:

~~~text
$HOME
a\b
first\nsecond
~~~

Ở dòng cuối, `\n` là **hai ký tự backslash và chữ n**, không phải newline. Lệnh `printf` đang dùng định dạng `%s` nên không biến đổi chúng.

### Không thể dùng `\'` trong nháy đơn để giữ dấu nháy đơn

Đây không phải cú pháp đúng cho một chuỗi nháy đơn:

~~~bash
# Không thực thi ví dụ này: ký tự ' bên trong sẽ kết thúc quote.
# printf '%s\n' 'it's ok'
~~~

Có thể ghép những phần được quote sát nhau:

~~~bash
printf '%s\n' 'it'\''s ok'
~~~

Bash ghép `'it'`, `\'` (dấu nháy đơn được escape **ở ngoài** nháy đơn) và `'s ok'` thành **một đối số** `it's ok`. Nếu không cần giữ nguyên ký tự `$` và các phép mở rộng, dùng nháy kép đơn giản hơn:

~~~bash
printf '%s\n' "it's ok"
~~~

## 5. Nháy kép: chỉ một số ký tự làm backslash trở nên đặc biệt

Trong `"..."`, Bash vẫn cho phép mở rộng biến và một số phép mở rộng khác, nhưng giữ nguyên ranh giới đối số khi có dấu cách. Backslash chỉ đặc biệt khi đứng trước:

- `$` (dấu dollar): ngăn mở rộng biến.
- **Backtick** (ký tự ASCII U+0060): ngăn dùng nó làm cú pháp thay thế lệnh kiểu cũ.
- `"` (nháy kép): tạo dấu nháy kép literal bên trong chuỗi.
- `\` (backslash): tạo một backslash literal.
- **Newline**: `\` + newline bị loại theo quy tắc nối dòng.

Backslash trước các ký tự khác, ví dụ `\q` hoặc `\n`, thường **được giữ nguyên** trong nháy kép.

~~~bash
name=Lan

printf '%s\n' "$name"
printf '%s\n' "\$name"
printf '%s\n' "He said: \"hello\""
printf '%s\n' "C:\\Temp"
printf '%s\n' "a\qb"
~~~

Kết quả:

~~~text
Lan
$name
He said: "hello"
C:\Temp
a\qb
~~~

**Chú ý:** `"first\nsecond"` không tự có newline thật trong chuỗi. Phải phân biệt escape mà **Bash xử lý** với escape mà **`printf` hoặc một ngôn ngữ khác** sẽ giải mã sau này.

### Bảng so sánh nhanh

| Cách viết Bash | Giá trị chương trình nhận | Vì sao? |
| --- | --- | --- |
| `hello\ world` | `hello world` | Backslash escape dấu cách ngoài quotes |
| `"hello world"` | `hello world` | Nháy kép giữ một đối số |
| `'hello world'` | `hello world` | Nháy đơn giữ literal |
| `\$HOME` | `$HOME` | Ngăn mở rộng biến |
| `"\$HOME"` | `$HOME` | Escape đặc biệt trong nháy kép |
| `'$HOME'` | `$HOME` | Literal trong nháy đơn |
| `"$HOME"` | Giá trị của HOME | Mở rộng biến |
| `"a\qb"` | `a\qb` | Backslash trước `q` được giữ |
| `'a\nb'` | `a\nb` | Không giải mã `\n` |

## 6. Nối dòng: `\` phải đứng sát newline

Khi backslash được theo sau **ngay lập tức** bởi newline và không ở trong nháy đơn, Bash bỏ cả hai ký tự. Đây là cách chia một lệnh dài thành nhiều dòng vật lý.

~~~bash
printf '<%s>\n' first \
  second \
  third
~~~

Bash thực thi **một lệnh** `printf` với ba đối số `first`, `second` và `third`.

### Nối hai phần của cùng một từ

~~~bash
printf '<%s>\n' super\
long
~~~

Kết quả:

~~~text
<superlong>
~~~

Backslash + newline **không được thay bằng dấu cách**, nên `super` và `long` thành một từ. Tương tự trong nháy kép:

~~~bash
printf '<%s>\n' "super\
long"
~~~

Kết quả vẫn là `<superlong>`.

Ngược lại, trong **nháy đơn**:

~~~bash
printf '<%s>\n' 'super\
long'
~~~

Backslash và newline là **ký tự literal** của đối số. Nó sẽ chứa xuống dòng thật, nên kết quả hiển thị thành nhiều dòng, không giống hai ví dụ trên.

### Prompt chờ tiếp lệnh

Khi nhập một dòng kết thúc bằng `\` đúng quy tắc vào Bash tương tác, shell có thể hiển thị prompt tiếp tục `PS2` (thường trông như `>`). Đó là dấu hiệu câu lệnh còn thiếu phần tiếp theo, **không phải ký tự `>` được thêm vào đối số**. Người dùng nhập phần tiếp theo rồi Enter để hoàn thiện lệnh.

## 7. Lệnh nhiều dòng không nhất thiết cần backslash

Bash biết một số cấu trúc ngữ pháp **chưa hoàn chỉnh** dù có newline:

~~~bash
printf '%s\n' "alpha" |
  cat
~~~

Sau toán tử pipeline `|`, Bash cần một lệnh tiếp theo, nên tiếp tục đọc. Tương tự, nhiều cấu trúc như nhóm lệnh hoặc mảng có thể trải qua nhiều dòng mà không thêm `\` cuối mỗi dòng.

Ví dụ mảng Bash:

~~~bash
args=(
  --mode staging
  --input "/tmp/my reports/input.csv"
  --output "/tmp/my reports/output.json"
)

mytool "${args[@]}"
~~~

Mỗi phần tử mảng được truyền như **một đối số** khi dùng `"${args[@]}"`. `mytool` chỉ là tên ứng dụng minh họa, không phải lệnh có sẵn trên mọi máy.

Khi muốn dùng nối dòng để trình bày một CLI dài:

~~~bash
git \
  -C "/home/lan/my project" \
  status \
  --short
~~~

Hãy đảm bảo `\` là **ký tự cuối dòng**, không có khoảng trắng hay comment phía sau.

## 8. Trường hợp lỗi: dấu cách hoặc tab sau `\`

Quy tắc nối dòng đòi hỏi **`\` đứng liền trước newline**. Nếu có dấu cách hoặc tab ở giữa, Bash sẽ escape **dấu cách hoặc tab**, còn newline vẫn kết thúc lệnh.

Ký hiệu `␠` bên dưới đại diện cho dấu cách, `⇥` đại diện cho tab, `⏎` đại diện cho newline:

~~~text
Đúng:  command \⏎
Sai:   command \␠⏎
Sai:   command \⇥⏎
~~~

Đây là **ký hiệu giải thích**, không phải lệnh để sao chép.

Khi lệnh vô tình thành:

~~~text
printf '%s\n' "first" \␠
"second"
~~~

dòng đầu có thể nhận thêm một đối số chứa dấu cách; dòng thứ hai được Bash đọc như **một lệnh mới** tên `second`, gây lỗi `command not found`. Lỗi cụ thể phụ thuộc nội dung từng dòng.

**Khắc phục:** bật hiển thị trailing whitespace trong editor, loại dấu cách sau `\`, hoặc dùng mảng/nhóm lệnh nếu cú pháp tự cho phép viết nhiều dòng.

## 9. Kết thúc dòng CRLF và các vấn đề khi chuyển máy

Trên Unix, tệp shell thường có line ending **LF** (newline `\n`); trên Windows, tệp văn bản có thể dùng **CRLF** (carriage return + newline, `\r\n`).

Một dòng hiển thị trông như:

~~~text
command \␍⏎
  --option value
~~~

có ký tự **CR (`␍`) ngay sau backslash**. Khi đó Bash không gặp trực tiếp cặp `\` + LF mà bạn kỳ vọng; nó có thể xử lý CR như ký tự được escape và xem newline là điểm kết thúc câu lệnh.

Lỗi có thể xuất hiện ở vị trí khác nhau: chương trình nhận ký tự `\r` ngoài ý muốn, dòng sau thành lệnh mới, hoặc shell báo lỗi cú pháp.

Trên hệ Unix-like, có thể kiểm tra:

~~~bash
# ^M trong đầu ra thường gợi ý ký tự CR.
cat -v script.sh

# Nếu hệ có tiện ích file:
file script.sh
~~~

Chuyển line endings của **script mình kiểm soát** sang LF trong editor hoặc bằng công cụ phù hợp. Không chuyển hàng loạt tệp bên ngoài phạm vi công việc chỉ để sửa một script.

### Shebang cũng bị ảnh hưởng

Dòng đầu `#!/usr/bin/env bash` lưu với CRLF có thể khiến thành phần `bash` được xử lý kèm CR trong lúc khởi chạy trực tiếp trên Unix, gây lỗi không tìm thấy trình thông dịch/lệnh. Duy trì LF thống nhất cho Bash script triển khai trên Unix-like là thói quen tốt.

## 10. `\n` trong chuỗi khác với nối dòng

Có hai thao tác dễ bị nhầm:

- `\` ngay trước **newline thật** có thể **xóa newline khỏi văn bản lệnh**.
- Hai ký tự `\` và `n` trong dữ liệu có thể được một **ngữ pháp khác** diễn giải thành newline khi bạn yêu cầu, nhưng không tự được Bash giải nghĩa trong nháy kép thông thường.

### `printf` diễn giải escape trong chuỗi định dạng

~~~bash
printf 'first\nsecond\n'
~~~

`printf` giải nghĩa `\n` của **format string**, tạo hai dòng.

Nhưng:

~~~bash
printf '%s\n' 'first\nsecond'
~~~

in một dòng literal:

~~~text
first\nsecond
~~~

Vì `%s` in đối số như dữ liệu. Nếu **cố ý** muốn giải mã chuỗi escape trong đối số, Bash `printf` có `%b`:

~~~bash
printf '%b\n' 'first\nsecond'
~~~

Lệnh này in `first` rồi `second` trên hai dòng. Khi dữ liệu có nguồn không tin cậy, tránh `%b` nếu mong muốn in literal: những escape như `\n` có thể bị biến đổi ngoài ý muốn.

### ANSI-C quoting: `$'...'`

Bash hỗ trợ cú pháp chuỗi đặc biệt `$'...'` để giải nghĩa những escape:

~~~bash
message=$'first\nsecond'
printf '%s\n' "$message"
~~~

`message` ở đây đã chứa **một newline thật**, ngay trước khi gọi `printf`.

| Escape trong `$'...'` | Ý nghĩa |
| --- | --- |
| `\n` | Newline |
| `\t` | Tab |
| `\r` | Carriage return |
| `\\` | Backslash literal |
| `\'` | Dấu nháy đơn |
| `\xHH` | Ký tự từ mã hex theo quy tắc của Bash |

`$'\n'` là cách **tạo newline trong giá trị**, còn backslash đứng cuối một dòng lệnh thường nhằm **loại bỏ newline giữa các đoạn câu lệnh**.

## 11. Here-document: delimiter quote hay không rất quan trọng

Here-document chuyển một đoạn văn bản nhiều dòng tới stdin của một lệnh, thường bằng `<<WORD`. Khi delimiter được quote, các dòng nội dung được giữ nguyên theo quy tắc quoted here-document.

### Delimiter đã được quote

~~~bash
cat <<'EOF'
Home: $HOME
Escape: \n
Hai dòng: first\
second
EOF
~~~

Với `<<'EOF'`, Bash **không mở rộng `$HOME`**, không biến `\n` thành newline và **không nối** dòng `first\` với `second`. Ký tự backslash vẫn thuộc nội dung đầu vào của `cat`.

### Delimiter không được quote

~~~bash
cat <<EOF
Home: $HOME
Hai dòng được nối: first\
second
EOF
~~~

Khi `EOF` không quote, Bash thực hiện các phép mở rộng tương ứng, trong đó có tham số như `$HOME`; `\` + newline được xử lý đặc biệt và có thể làm `first\` cùng `second` thành `firstsecond`.

**Kết luận:** nếu muốn chèn nguyên văn script, mẫu JSON, văn bản chứa `$` hoặc backslash, dùng `<<'EOF'`. Nếu muốn shell mở rộng biến trong nội dung, dùng delimiter không quote và xem kỹ ký tự đặc biệt.

Bash còn có dạng `<<-EOF` để bỏ **tab đầu dòng** của nội dung và dòng delimiter; nó không tự bỏ khoảng trắng thông thường. Đây là tùy chọn canh lề here-document, không phải quy tắc escape chung.

## 12. Đường dẫn, biến và ranh giới đối số

Giả sử có một đường dẫn chứa khoảng trắng:

~~~bash
file='/tmp/my reports/report 2026.txt'
cat -- "$file"
~~~

Ở điểm sử dụng, `"$file"` giữ giá trị thành **một đối số**. Cách ghi trực tiếp sau cũng có thể đúng:

~~~bash
cat -- /tmp/my\ reports/report\ 2026.txt
~~~

Nhưng khi đường dẫn nằm trong biến, **không nên tự nhúng backslash vào chuỗi dữ liệu** để hy vọng Bash sẽ hiểu chúng như dấu escape khi biến được mở rộng.

Ví dụ dễ sai:

~~~bash
file='/tmp/my\ reports/report.txt'
cat -- $file
~~~

Biến `file` thực sự **chứa backslash**. Khi mở rộng `$file` không quote, Bash không phân tích lại những backslash phát sinh từ giá trị biến như một lớp quoting cú pháp mới; word splitting vẫn có thể tạo nhiều đối số.

Viết đúng:

~~~bash
file='/tmp/my reports/report.txt'
cat -- "$file"
~~~

### Ký tự globbing

~~~bash
pattern='*.log'

printf 'Literal: %s\n' "$pattern"
printf 'Theo glob: %s\n' *.log
~~~

Lệnh đầu in nguyên `*.log`. Lệnh thứ hai có thể khiến Bash mở rộng glob thành các tên tệp phù hợp, tùy thư mục và thiết lập `nullglob`/`failglob`. Đừng dùng globbing khi mục đích là truyền chuỗi literal.

### Không để dữ liệu thành mã shell

~~~bash
user_input='hello; whoami'

printf '%s\n' "$user_input"  # Chỉ in dữ liệu.

# Không dùng với dữ liệu không tin cậy:
# eval "$user_input"
# bash -c "$user_input"
~~~

Dấu chấm phẩy trong biến đã quote **không tự thành toán tử lệnh**. Nhưng `eval` hoặc `bash -c` yêu cầu Bash **phân tích lại dữ liệu như mã shell**, có nguy cơ thực thi câu lệnh không mong muốn.

Với CLI nhiều tham số, dùng mảng:

~~~bash
args=(--input "$file" --format json)
mytool "${args[@]}"
~~~

`"${args[@]}"` bảo toàn mỗi phần tử, kể cả phần tử chứa dấu cách hoặc rỗng.

## 13. Bash khác PowerShell và Windows Command Prompt

Các shell khác **không dùng cùng dấu escape**:

| Môi trường | Ký hiệu escape thường dùng | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| **Bash** | Backslash `\` | `hello\ world` | `\` + newline nối dòng |
| **PowerShell** | Backtick (U+0060) | Chuỗi nháy kép chứa backtick rồi chữ n | Tổ hợp này tạo newline trong chuỗi PowerShell |
| **cmd.exe** | Caret `^` | `echo hello^&world` | Quy tắc của Command Prompt |
| **Python** | Backslash trong string literal | `"hello\nworld"` | Diễn giải bởi trình phân tích cú pháp Python |

Trong PowerShell, backslash thường là **ký tự đường dẫn hoặc ký tự bình thường**. PowerShell có thể nối dòng bằng **backtick cuối dòng**:

~~~powershell
Get-ChildItem `
  -Path 'C:\Work\my files' `
  -File
~~~

Tuy nhiên backtick cuối dòng cũng dễ bị hỏng do trailing whitespace. Với lệnh dài, PowerShell thường có những cách tổ chức rõ ràng hơn bằng mảng, ngoặc và cú pháp pipeline.

### Đường dẫn kiểu Windows đi qua Bash

~~~bash
printf '%s\n' C:\Users\Lan\Documents
~~~

Khi không quote, Bash sẽ dùng backslash để escape ký tự ngay sau; chuỗi in ra có thể **mất dấu backslash**. Nếu chỉ muốn giữ chuỗi literal:

~~~bash
printf '%s\n' 'C:\Users\Lan\Documents'
~~~

Điều này **không biến** đường dẫn Windows thành đường dẫn hợp lệ trên Linux. Khi chạy WSL, MSYS2, Git Bash hoặc công cụ đa nền tảng, việc ánh xạ đường dẫn còn phụ thuộc môi trường cụ thể.

## 14. Chẩn đoán và công cụ kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dòng sau bị coi là lệnh mới | Dấu cách/tab sau `\`; hoặc CRLF | Kiểm tra ký tự cuối dòng và line endings |
| Hai phần từ bất ngờ dính vào nhau | `\` + newline bị xóa, không thêm dấu cách | Chèn khoảng trắng có chủ ý hoặc dùng mảng |
| In ra `\n` thay vì xuống dòng | Chuỗi literal trong nháy đơn/nháy kép | Dùng `printf` format, `%b` hoặc `$'...'` nếu cần |
| `$HOME` bị thay bằng đường dẫn | Đang ở ngữ cảnh có mở rộng biến | Dùng nháy đơn hoặc `\$HOME` |
| Backslash trong đường dẫn bị mất | Backslash ngoài quotes escape ký tự tiếp theo | Quote literal hoặc đúng cú pháp |
| Here-document bất ngờ mở rộng biến | Delimiter không quote | Dùng `<<'EOF'` |
| Đường dẫn có dấu cách thành nhiều tham số | Mở rộng biến không có quotes | Dùng `"$file"` |
| Text người dùng thành câu lệnh | `eval`, `bash -c` với nội dung không tin cậy | Truyền đối số riêng, không phân tích lại dữ liệu |

Với script được phép kiểm tra:

~~~bash
# Chỉ phân tích cú pháp; không chạy các lệnh trong script.
bash -n ./script.sh

# Hiển thị lệnh sau khi shell mở rộng: có thể lộ secrets!
bash -x ./script.sh
~~~

`bash -n` giúp phát hiện nhiều lỗi cú pháp, nhưng **không đảm bảo** số lượng đối số, kết quả công cụ hoặc môi trường chạy đúng. `bash -x` hữu ích khi gỡ lỗi, nhưng có thể **in bí mật ra stderr**; tránh bật trên job có mật khẩu/token.

Để kiểm tra số đối số mà `printf` nhận:

~~~bash
printf 'arg=<%s>\n' "one two" three
~~~

Đầu ra:

~~~text
arg=<one two>
arg=<three>
~~~

Đây là cách đơn giản để quan sát ranh giới đối số mà không cần một chương trình gỡ lỗi riêng.

## 15. Bài tập thực hành có đáp án

### Bài 1 — Một đối số hay hai?

~~~bash
printf '<%s>\n' a\ b
printf '<%s>\n' a b
printf '<%s>\n' "a b"
~~~

**Đáp án:** Lệnh thứ nhất và thứ ba đều in **một dòng** `<a b>`; lệnh thứ hai in `<a>` và `<b>` trên hai dòng.

### Bài 2 — Backslash trước ký tự thường

~~~bash
printf '<%s>\n' "a\qb"
printf '<%s>\n' "a\\b"
printf '<%s>\n' 'a\\b'
~~~

**Đáp án:** Lần lượt in `<a\qb>` (giữ `\q`), `<a\b>` (một backslash) và `<a\\b>` (hai backslash). Đây là khác biệt giữa nháy kép và nháy đơn.

### Bài 3 — Nối dòng không chèn khoảng trắng

~~~bash
printf '<%s>\n' hello\
world
~~~

**Đáp án:** `<helloworld>`. Nếu muốn hai đối số, hãy dùng dấu cách có chủ ý:

~~~bash
printf '<%s>\n' hello \
  world
~~~

Khi đó in `<hello>` và `<world>`.

### Bài 4 — Ba cách dùng `\n`

~~~bash
printf '%s\n' 'a\nb'
printf '%b\n' 'a\nb'
printf '%s\n' $'a\nb'
~~~

**Đáp án:** Lệnh thứ nhất in literal `a\nb`; hai lệnh sau in `a` và `b` trên hai dòng. `%b` giải mã escape trong đối số; `$'...'` tạo newline trong giá trị trước khi gọi `printf`.

### Bài 5 — Giữ nguyên dữ liệu here-document

~~~bash
cat <<'END'
$HOME
hello\
world
END
~~~

**Đáp án:** Vì delimiter đã quote, `$HOME` được giữ literal; dòng `hello\` và dòng `world` vẫn tách biệt và backslash được giữ.

### Bài 6 — Viết CLI nhiều dòng

Viết lại lệnh sau thành mảng Bash mà vẫn giữ đường dẫn chứa dấu cách:

~~~bash
mytool --input "/tmp/my file.csv" --output "/tmp/out file.json" --format json
~~~

**Đáp án tham khảo:**

~~~bash
args=(
  --input "/tmp/my file.csv"
  --output "/tmp/out file.json"
  --format json
)
mytool "${args[@]}"
~~~

Giải pháp không cần backslash cuối dòng và vẫn bảo toàn ranh giới từng đối số. `mytool` chỉ là CLI minh họa.

### Bài 7 — Phát hiện ký tự thừa cuối dòng

Một đồng nghiệp chèn khoảng trắng ngay sau `\` cuối dòng trong script. Vì sao câu lệnh không còn được nối?

**Đáp án:** Cặp cần thiết phải là `\` + **newline đứng liền kề**. Khi có khoảng trắng xen vào, backslash escape khoảng trắng thay vì newline; newline vẫn kết thúc lệnh. Cách xử lý là xóa trailing whitespace hoặc thay lệnh nhiều dòng bằng mảng/cấu trúc ngữ pháp phù hợp.

## 16. Ghi nhớ

**Ngoài dấu nháy**, backslash bảo vệ ký tự kế tiếp. **Trong nháy đơn**, backslash là dữ liệu literal. **Trong nháy kép**, nó chỉ escape một nhóm ký tự đặc biệt, gồm `$`, backtick, nháy kép, backslash và newline. Cặp `\` + newline liền kề **bị loại bỏ để nối dòng**, không chèn dấu cách và cũng không tạo newline trong đối số.

Khi viết script Bash, hãy quan sát **trailing whitespace**, **LF/CRLF**, sự khác nhau giữa `\n` literal và newline thật, cũng như quoting tại điểm mở rộng biến. Ưu tiên `"$value"` hoặc mảng `"${args[@]}"` để giữ đối số, sử dụng `printf '%s\n'` để in nguyên dữ liệu và tránh `eval` với input không tin cậy. Khi chuyển sang PowerShell hoặc `cmd.exe`, dùng quy tắc escape của **đúng shell** thay vì sao chép backslash của Bash.
