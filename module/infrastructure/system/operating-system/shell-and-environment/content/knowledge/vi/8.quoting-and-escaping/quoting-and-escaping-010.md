# Phân biệt ký tự trích dẫn trong mã nguồn và trong dữ liệu

> **Chương:** Trích dẫn và ký tự  
> **Phạm vi:** Dấu nháy `'` và `"` có thể là **cú pháp** giúp shell hiểu một lệnh, hoặc là **ký tự dữ liệu thật** cần đi tới chương trình, file, JSON, CSV hay hệ thống khác. Bài tập trung vào POSIX sh/Bash và PowerShell, giải thích quoting, escaping, mở rộng biến, ranh giới đối số và cách tránh diễn giải nhầm dữ liệu thành mã lệnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **source quoting** (dấu nháy cú pháp), **literal quote** (ký tự dữ liệu), **biểu diễn hiển thị** và **ngữ pháp của ứng dụng nhận**.
2. Dự đoán khi nào dấu nháy bị loại trong quá trình shell xử lý, và khi nào nó vẫn thuộc giá trị được truyền.
3. Viết các chuỗi chứa khoảng trắng, dấu nháy đơn, dấu nháy kép, dấu `$`, backslash và ký tự điều khiển một cách rõ ràng trong POSIX sh/Bash.
4. Hiểu vì sao dấu nháy bên trong **biến** không tự trở thành dấu nháy cú pháp khi shell mở rộng biến thông thường.
5. Đối chiếu quy tắc quote, escape và nội suy của PowerShell với Bash; nhận diện các ngoại lệ khi gọi chương trình native.
6. Truyền chuỗi chứa dấu nháy thật đến file, JSON, CSV, regex và chương trình ngoài mà không thay đổi ranh giới đối số.
7. Tránh `eval` và `Invoke-Expression` khi dữ liệu không đáng tin; ưu tiên đối số và tham số có cấu trúc.
8. Tự thử nghiệm với `printf`, tham số vị trí, biến và script block để kiểm tra nhận định.

**Điều kiện đầu vào:** Biết cách mở shell, gán biến, dùng đường dẫn và lệnh cơ bản. Các ví dụ dùng dữ liệu giả, không cần quyền quản trị.

## 2. Ba lớp khác nhau trong một câu lệnh

Giả sử bạn gõ:

~~~sh
printf '[%s]\n' "hello world"
~~~

Quá trình xử lý có thể hình dung:

~~~text
LỚP 1: MÃ NGUỒN
        printf '[%s]\n' "hello world"
                          ^         ^
                        dấu nháy CÚ PHÁP
                    |
                    v
LỚP 2: GIÁ TRỊ CỦA CÁC ĐỐI SỐ
        format: [%s]\n
        data:   hello world
                không có dấu nháy ở hai đầu
                    |
                    v
LỚP 3: KẾT QUẢ CỦA CHƯƠNG TRÌNH
        [hello world]
~~~

Hai dấu nháy kép trong mã nguồn đã giúp shell giữ `hello world` thành **một word**. Chúng không phải ký tự nằm trong giá trị của word.

Đối chiếu:

~~~sh
printf '[%s]\n' '"hello world"'
~~~

Kết quả:

~~~text
["hello world"]
~~~

Ở câu lệnh thứ hai, **hai dấu nháy đơn** là cú pháp shell. **Hai dấu nháy kép bên trong** là dữ liệu, được truyền đến `printf` và hiện trong kết quả.

### 2.1. Bốn khái niệm rất dễ lẫn

| Khái niệm | Câu hỏi kiểm tra | Minh họa |
|---|---|---|
| **Dấu nháy mã nguồn** | Shell dùng dấu đó để nhóm word, ngăn splitting hoặc kiểm soát expansion? | `"a b"` giữ một đối số. |
| **Dấu nháy dữ liệu** | Giá trị sau khi shell xử lý có chứa dấu nháy thật không? | `'"a b"'` cho giá trị `"a b"`. |
| **Cách hiển thị đã escape** | Công cụ đang in dữ liệu thô hay in một biểu diễn dễ đọc? | Debugger có thể hiện `"a b"` để biểu diễn một chuỗi. |
| **Cú pháp ứng dụng nhận** | Dấu nháy có nghĩa với JSON, CSV hoặc parser khác không? | Dấu `"` trong `{"name":"Lan"}` là cú pháp JSON. |

**Ghi nhớ:** “Tôi nhìn thấy dấu nháy” chưa đủ để kết luận nó thuộc giá trị. Phải xác định đang quan sát **mã nguồn**, **giá trị đối số** hay **biểu diễn kết quả**.

## 3. POSIX sh/Bash: dấu nháy cú pháp được xử lý như thế nào?

### 3.1. Single quotes, double quotes và backslash

| Cách viết | Ý nghĩa chính | Kết quả dữ liệu |
|---|---|---|
| `'hello world'` | Bảo vệ nội dung nguyên văn, không mở rộng biến. | `hello world`. |
| `"hello world"` | Giữ một word, vẫn cho phép một số expansion. | `hello world`. |
| `hello\ world` | Backslash bảo vệ dấu cách. | `hello world`. |
| `'$HOME'` | Dấu `$` là dữ liệu vì nằm trong single quotes. | `$HOME`. |
| `"$HOME"` | Mở rộng giá trị biến trong double quotes. | Giá trị home của phiên, nếu có. |

~~~sh
name='Lan'
printf '<%s>\n' 'hello $name'
printf '<%s>\n' "hello $name"
printf '<%s>\n' hello\ world
~~~

Kết quả:

~~~text
<hello $name>
<hello Lan>
<hello world>
~~~

Trong ví dụ, dấu `<` và `>` là ký tự do format của `printf` in ra. Chúng không tự xuất hiện chỉ vì shell dùng quotes.

### 3.2. Quote removal không có nghĩa “xóa mọi dấu nháy”

Shell thực hiện những bước phân tích và mở rộng phù hợp, rồi loại các ký tự quote/escape đã được nhận diện **như cú pháp** (thường gọi là **quote removal**). Nó không tùy tiện xóa dấu nháy vốn là **dữ liệu**.

~~~sh
printf '[%s]\n' "hello world"
printf '[%s]\n' '"hello world"'
printf '[%s]\n' "'hello world'"
printf '[%s]\n' \"hello\ world\"
~~~

Kết quả:

~~~text
[hello world]
["hello world"]
['hello world']
["hello world"]
~~~

Phân tích:

1. `"hello world"`: hai dấu nháy kép bao word là cú pháp, nên không còn trong dữ liệu.
2. `'"hello world"'`: hai dấu nháy kép **ở trong** single quotes là ký tự dữ liệu thật.
3. `"'hello world'"`: hai dấu nháy đơn **ở trong** double quotes là ký tự dữ liệu thật.
4. `\"hello\ world\"`: các backslash bảo vệ hai dấu nháy kép và dấu cách; hai dấu nháy kép trở thành dữ liệu.

### 3.3. Hai đoạn quote liền kề có thể là một word

~~~sh
printf '[%s]\n' 'hello'"world"
printf '[%s]\n' 'hello' 'world'
~~~

Kết quả:

~~~text
[helloworld]
[hello]
[world]
~~~

Ở dòng đầu, hai đoạn đã quote **sát nhau** được ghép thành một word. Dòng hai có khoảng trắng **ngoài quotes**, nên tạo hai word. Dấu nháy không tự tạo ranh giới đối số.

### 3.4. Muốn đưa dấu nháy đơn vào giá trị

Trong POSIX shell, không thể viết dấu nháy đơn literal trực tiếp giữa cặp single quotes rồi kỳ vọng nó được giữ như dữ liệu. Có thể ghép ba phần:

~~~sh
printf '%s\n' 'It'\''s ready'
printf '%s\n' "It's ready"
~~~

Kết quả của cả hai:

~~~text
It's ready
~~~

Lệnh đầu có cấu trúc `'It'` + `\'` + `'s ready'`. Dấu `\` nằm **ngoài** single quotes để bảo vệ một dấu nháy đơn dữ liệu.

Để đưa dấu nháy kép literal vào dữ liệu:

~~~sh
printf '%s\n' 'He said "ready".'
printf '%s\n' "He said \"ready\"."
~~~

Hai cách đều in `He said "ready".`. Ưu tiên cách có ít escape và dễ đọc nhất.

## 4. Dấu nháy nằm trong biến không tự thành cú pháp

Đây là quy tắc thiết yếu khi xử lý văn bản từ tham số, file hoặc biến môi trường.

~~~sh
value='"two words"'
printf '<%s>\n' "$value"
~~~

Kết quả:

~~~text
<"two words">
~~~

`value` **chứa** dấu nháy kép ở hai đầu. Dấu nháy ở **mã nguồn** của `"$value"` bảo vệ expansion thành một đối số; dấu nháy **bên trong giá trị** được giữ như dữ liệu.

### 4.1. Cất dấu nháy vào biến không thay thế được quoting

~~~sh
value='"two words"'
printf '<%s>\n' $value
~~~

Với `IFS` thông thường, kết quả có thể là:

~~~text
<"two>
<words">
~~~

Lý do: `$value` không được quote, nên POSIX shell/Bash có thể **field splitting** theo khoảng trắng, rồi **pathname expansion** nếu thích hợp. Hai dấu `"` lấy từ dữ liệu **không được shell phân tích lại** thành dấu nháy nguồn.

**Quy tắc thực hành:** Nếu muốn truyền một giá trị biến như một đối số trong POSIX sh/Bash, hãy ưu tiên `"$value"`. Đừng làm `value='"some string"'` rồi hy vọng `$value` không quote sẽ tự nhóm đúng.

### 4.2. Ký tự trông như operator vẫn chỉ là dữ liệu

~~~sh
text='hello | cat'
printf '<%s>\n' "$text"
~~~

Kết quả:

~~~text
<hello | cat>
~~~

Dấu `|` nằm trong dữ liệu của biến không tự tạo pipeline. Tương tự, kết quả expansion chứa `;`, `>`, `"` hoặc chuỗi trông giống `$(...)` không tự biến thành cú pháp shell trong một lượt mở rộng thông thường.

**Đừng suy rộng quá mức:** Dù toán tử không được parse lại, việc dùng biến **không quote** vẫn có thể gây field splitting và pathname expansion, dẫn đến thay đổi số đối số hoặc chọn nhầm tên file.

### 4.3. Parse lần hai mới biến dữ liệu thành mã

Những cách như `eval` trong POSIX/Bash hoặc ghép một dòng lệnh rồi chuyển cho `sh -c` khác có thể gây **phân tích cú pháp lần thứ hai**.

~~~sh
# Không chạy với đầu vào không tin cậy:
# eval "some_tool $user_text"
~~~

Nếu `user_text` chứa ký tự đặc biệt, lần parse mới có thể hiểu chúng là code. Cách đúng là giữ cấu trúc lệnh cố định và truyền giá trị qua đối số, stdin hoặc giao diện dữ liệu.

## 5. Ranh giới đối số khác với cách hiển thị đối số

~~~sh
(
    set -- "first part" '"quoted part"' third
    printf 'count=%s\n' "$#"
    printf '[%s]\n' "$@"
)
~~~

Kết quả:

~~~text
count=3
[first part]
["quoted part"]
[third]
~~~

`"$@"` giữ mỗi tham số vị trí thành một đối số riêng, kể cả khi giá trị có dấu cách. Dấu nháy kép bao phép mở rộng tham số vị trí ở mã nguồn bảo vệ cách truyền; dấu nháy kép **bên trong tham số thứ hai** là dữ liệu.

### 5.1. Đối số không nhất thiết phải được in kèm dấu nháy

Một công cụ debug có thể in:

~~~text
args: ["first part", "second part"]
~~~

Các dấu nháy này có thể chỉ là **cách biểu diễn danh sách chuỗi**, không nằm trong các đối số thật. Muốn biết chuỗi có dấu nháy ở hai đầu hay không, cần biết format của công cụ hoặc kiểm tra dữ liệu bằng cách không mơ hồ.

Trong Bash, `printf '%q'` có thể hiển thị **một cách biểu diễn giá trị phù hợp cú pháp Bash**, nhưng không phải chuẩn POSIX và không phải bản in raw byte. Backslash/quote được công cụ thêm vào khi biểu diễn không nhất thiết có trong dữ liệu gốc.

### 5.2. Lệnh builtin và argv của process là hai lớp

`printf` trong nhiều shell là builtin, nên không nhất thiết tạo một process ngoài hay `argv` hệ điều hành. Trong bài này, ví dụ `printf` được dùng để chứng minh **số đối số logic và giá trị mà lệnh nhận**. Khi chạy một chương trình native, cách hệ điều hành và runtime chuyển dữ liệu thành argv có thể khác nhau giữa Unix và Windows.

## 6. JSON, CSV và regex có quy tắc quote riêng

### 6.1. Dấu nháy trong JSON là dữ liệu mà shell phải giữ

~~~sh
payload='{"name":"Lan Nguyen","active":true}'
printf '%s\n' "$payload"
~~~

Kết quả:

~~~json
{"name":"Lan Nguyen","active":true}
~~~

Hai dấu **single quotes bao quanh văn bản** là cú pháp shell. Các dấu **double quotes bên trong dấu ngoặc nhọn** thuộc giá trị và cũng thuộc **ngữ pháp JSON**.

Không tự ghép chuỗi JSON từ dữ liệu không tin cậy; khi xây payload thực tế, dùng serializer của ngôn ngữ hoặc công cụ tạo JSON tương thích.

### 6.2. Dấu nháy CSV không phải dấu nháy shell

~~~csv
name,description
Lan,"hello, world"
~~~

Trong CSV, hai dấu `"` biểu diễn một trường chứa dấu phẩy. Khi đưa cả dòng CSV cho shell, phải giữ được các ký tự này trong **giá trị**; quoting của shell không tự tạo cú pháp CSV đúng.

### 6.3. Quoting của shell không tắt regex

~~~sh
printf '%s\n' 'a.b' | grep -F 'a.b'
~~~

`-F` yêu cầu `grep` tìm chuỗi literal `a.b`. Nếu thay bằng `grep -E 'a.b'`, dấu chấm có nghĩa của **regular expression** và có thể khớp một ký tự bất kỳ. Việc quote pattern trong shell không đồng nghĩa escape regex.

Tương tự ở PowerShell, `Select-String -SimpleMatch` khác với việc chỉ đặt `-Pattern` trong dấu nháy.

### 6.4. Tên file thật sự có dấu nháy khác tên được quote

~~~sh
filename='report "final".txt'
printf 'filename=<%s>\n' "$filename"
~~~

Giá trị `filename` chứa dấu nháy kép **thật** như một phần tên file. Còn `"report final.txt"` trong mã nguồn chỉ dùng hai dấu nháy để nhóm một word, không tạo tên file có dấu nháy.

## 7. POSIX sh và các mở rộng riêng của Bash

### 7.1. Backslash trong double quotes có quy tắc riêng

Trong POSIX shell, backslash ngoài quotes thường bảo vệ ký tự kế tiếp. Trong double quotes, backslash chỉ được xử lý đặc biệt trước một số ký tự như `$`, `"`, backslash, backtick và newline theo quy tắc chuẩn.

~~~sh
printf '[%s]\n' a\ b
printf '[%s]\n' "a b"
printf '[%s]\n' "a\"b"
printf '[%s]\n' 'a"b'
~~~

Kết quả:

~~~text
[a b]
[a b]
[a"b]
[a"b]
~~~

Đừng áp dụng quy tắc “backslash luôn bị xóa” cho mọi vị trí. Ngoài ra, `printf` có quy tắc định dạng/escape của riêng nó; ví dụ `\n` trong chuỗi format không tương đương mọi cách viết `\n` bên trong đối số dữ liệu.

### 7.2. Glob có thể mở rộng khi biến không được quote

~~~sh
pattern='*.txt'
printf 'pattern=<%s>\n' "$pattern"
~~~

Lệnh trên in literal `*.txt`. Nhưng nếu dùng `$pattern` không quote, shell có thể đổi `*.txt` thành các tên file kết thúc bằng `.txt` trong CWD. Đây là xử lý glob, không phải dấu nháy trong giá trị trở thành mã.

### 7.3. Bash có ANSI-C quoting

~~~bash
printf '%s\n' $'line 1\nline 2'
~~~

Trong Bash, `$'...'` có thể biến escape `\n` thành newline. POSIX `sh` không bắt buộc hỗ trợ cú pháp này. Khi viết script portable, dùng `printf` với format thích hợp hoặc cách truyền dữ liệu khác.

### 7.4. Here-document: quote của delimiter khác quote trong body

~~~sh
name='Lan'

cat <<'DATA'
Hello $name
{"name":"Lan"}
DATA
~~~

Kết quả:

~~~text
Hello $name
{"name":"Lan"}
~~~

Dấu nháy quanh từ `DATA` trong dòng mở here-document **quy định có thực hiện expansion trong body hay không**; chúng không thuộc dữ liệu. Dấu nháy kép trong chuỗi JSON thuộc **dữ liệu body**.

Nếu viết `cat <<DATA` không quote delimiter, shell có thể thực hiện các expansion trong body theo quy tắc riêng. Cần xác định body là dữ liệu literal hay mẫu cần nội suy, thay vì đoán dựa vào những dấu nháy xuất hiện bên trong nội dung.

## 8. Gọi shell lồng nhau: có hai lần phân tích cú pháp

Lệnh `sh -c` khởi chạy một shell khác để phân tích **một đoạn mã nguồn mới**. Đây là tình huống cần phân biệt rõ quote của **shell cha**, quote của **shell con** và dấu nháy **trong dữ liệu**.

~~~sh
value='"two words"'
sh -c 'printf "<%s>\n" "$1"' _ "$value"
~~~

Kết quả:

~~~text
<"two words">
~~~

~~~text
Shell cha đọc:
  sh -c 'printf "<%s>\n" "$1"' _ "$value"
          |                         |
          | mã nguồn của shell con  +-- một đối số dữ liệu
          v
Shell con phân tích:
  printf "<%s>\n" "$1"
  $0 = _
  $1 = "two words"  (có hai dấu " dữ liệu)
~~~

Lớp single quotes bao mã nguồn `printf ...` do **shell cha** xử lý. Lớp double quotes bao `$1` nằm trong mã nguồn được **shell con** phân tích. Giá trị `value` có hai dấu nháy literal được đưa nguyên vẹn vào tham số thứ nhất.

**Mẫu thiết kế tốt:** Nếu cần `sh -c`, hãy giữ **mã nguồn con cố định** và truyền dữ liệu qua tham số vị trí như `$1`, `$2`. Đừng đưa dữ liệu không đáng tin vào chính **chuỗi mã nguồn** của lệnh con.

## 9. PowerShell: cú pháp quote và dữ liệu chuỗi

PowerShell có ngữ pháp khác POSIX/Bash: parser có chế độ biểu thức, chế độ đối số và một số hình thức nội suy/escape riêng.

### 9.1. Single quotes và double quotes

~~~powershell
$name = 'Lan'
Write-Output 'Hello $name'
Write-Output "Hello $name"
Write-Output '"hello world"'
Write-Output "'hello world'"
~~~

Kết quả:

~~~text
Hello $name
Hello Lan
"hello world"
'hello world'
~~~

Trong PowerShell, single quotes tạo chuỗi literal (ngoại trừ cú pháp nhân đôi dấu nháy đơn bên trong), còn double quotes cho phép nội suy biến hoặc biểu thức con. Dấu nháy **bao chuỗi nguồn** không thuộc dữ liệu; dấu nháy **trái loại nằm trong chuỗi** là ký tự dữ liệu.

### 9.2. Dấu nháy đơn literal trong chuỗi PowerShell

Trong single-quoted string của PowerShell, viết **hai dấu nháy đơn liên tiếp** để biểu diễn một dấu nháy đơn dữ liệu:

~~~powershell
$message = 'It''s ready'
Write-Output $message
~~~

Kết quả:

~~~text
It's ready
~~~

Quy tắc này **khác** POSIX sh/Bash, nơi ví dụ tương đương thường viết `'It'\''s ready'` hoặc `"It's ready"`.

### 9.3. Dấu nháy kép literal trong double-quoted string

PowerShell thường dùng ký tự **backtick** để escape trong ngữ cảnh phù hợp:

~~~powershell
$message = "He said `"ready`" today."
Write-Output $message
~~~

Kết quả:

~~~text
He said "ready" today.
~~~

Trong code trên, backtick đứng trước dấu nháy kép có vai trò cú pháp, còn dấu nháy kép được bảo vệ trở thành dữ liệu. **Đừng thay backtick bằng backslash theo thói quen Bash** khi viết chuỗi PowerShell.

### 9.4. Biểu thức nội suy không phải văn bản literal

~~~powershell
$name = 'Lan'
$count = 2
Write-Output "User=$name; total=$($count + 1)"
Write-Output 'User=$name; total=$($count + 1)'
~~~

Kết quả:

~~~text
User=Lan; total=3
User=$name; total=$($count + 1)
~~~

`$($count + 1)` nằm trong double-quoted string được PowerShell đánh giá như **biểu thức con**. Trong single-quoted string nó chỉ là dữ liệu.

### 9.5. Chuỗi từ biến không bị PowerShell tự phân tích lại thành lệnh

~~~powershell
$value = '"two words"'
$text = 'hello | Get-Date'

Write-Output $value
Write-Output "$value"
Write-Output $text
~~~

Kết quả:

~~~text
"two words"
"two words"
hello | Get-Date
~~~

Dấu nháy và toán tử `|` ở trong biến chỉ là dữ liệu ở ví dụ này. Khác với POSIX sh/Bash, PowerShell không tự thực hiện kiểu **field splitting theo IFS** cho một chuỗi biến chỉ vì bạn viết `$value` không quote.

Quoting của PowerShell vẫn quan trọng khi bạn viết literal trong mã nguồn, nội suy biến, chọn tham số cmdlet hoặc gọi chương trình native. Không thể lấy một công thức quoting của Bash và áp dụng nguyên văn cho PowerShell.

## 10. PowerShell: here-string và dữ liệu nhiều dòng

PowerShell có here-string literal và expandable:

~~~powershell
$name = 'Lan'

$literal = @'
Hello $name
{"name":"Lan"}
'@

$expanded = @"
Hello $name
{"name":"Lan"}
"@

Write-Output $literal
Write-Output $expanded
~~~

Kết quả:

~~~text
Hello $name
{"name":"Lan"}
Hello Lan
{"name":"Lan"}
~~~

Ở đây:

- Literal here-string dùng dấu mở @' và dấu đóng '@; đây là **cú pháp** chứ không thuộc giá trị, và phần thân không nội suy `$name`.
- Expandable here-string dùng dấu mở @" và dấu đóng "@; đây là **cú pháp** và cho phép nội suy biến.
- Các dấu nháy kép nằm trong JSON vẫn là **dữ liệu thật**, không phải dấu đóng here-string.

Here-string có quy tắc về vị trí dấu mở/đóng trên dòng và thay đổi nhỏ giữa các phiên bản PowerShell; khi viết script đa phiên bản, dùng hình thức chuẩn như ví dụ (dấu đóng trên dòng riêng).

## 11. PowerShell: dữ liệu ứng dụng và gọi chương trình ngoài

### 11.1. Quoting trong source không thay thế tham số literal

~~~powershell
$path = './report [final].txt'
Get-Content -LiteralPath $path
~~~

`-LiteralPath` yêu cầu **cmdlet** giải quyết tên file theo nghĩa literal, không diễn giải dấu ngoặc vuông làm wildcard. Nếu bạn chỉ đặt đường dẫn vào single quotes rồi đưa vào `-Path`, nhiều cmdlet vẫn có thể hiểu wildcard ở **tầng xử lý tham số**.

Ví dụ tìm văn bản:

~~~powershell
Select-String -LiteralPath './notes.txt' -SimpleMatch -Pattern 'a.b'
~~~

`-SimpleMatch` chọn khớp literal, không phải regex. Đặt `a.b` trong quotes chỉ bảo vệ chuỗi ở lớp PowerShell, chưa tự đổi ngữ nghĩa của `-Pattern`.

### 11.2. Native command có tầng truyền đối số riêng

Khi PowerShell gọi executable ngoài, dữ liệu được chuyển sang cơ chế truyền đối số của nền tảng và runtime chương trình đích. PowerShell 7.3+ có các cải tiến về truyền đối số native; Windows PowerShell 5.1 và các phiên bản cũ có thể hành xử khác khi giá trị chứa dấu nháy kép hoặc là chuỗi rỗng.

Để kiểm tra một trường hợp khó:

1. Xác định **đúng executable** đang được gọi.
2. Kiểm tra **phiên bản PowerShell** bằng `$PSVersionTable.PSVersion` và nền tảng.
3. Truyền từng đối số riêng, không xây chuỗi lệnh rồi đánh giá.
4. Dùng công cụ kiểm thử đối số hoặc chương trình đích để xác minh **giá trị thật mà nó nhận**, thay vì suy chỉ từ dấu nháy hiện trên terminal.

Không giả định parser argv của mọi ứng dụng Windows đều giống nhau. Một chuỗi PowerShell đã được tạo đúng chưa bảo đảm mọi ứng dụng native đều diễn giải nó như nhau.

### 11.3. Call operator khác đánh giá code chuỗi

~~~powershell
$tool = 'Get-Date'
& $tool

$path = './notes.txt'
Get-Content -LiteralPath $path
~~~

`&` gọi lệnh theo tên hoặc đường dẫn được cung cấp. Với đường dẫn chứa khoảng trắng, có thể dùng:

~~~powershell
$toolPath = 'C:\Program Files\Example\tool.exe'
# Chỉ chạy khi executable thực sự tồn tại:
# & $toolPath --version
~~~

Không dùng `Invoke-Expression` để biến chuỗi lệnh kết hợp dữ liệu không tin cậy thành mã PowerShell:

~~~powershell
# Không chạy với dữ liệu chưa đáng tin:
# Invoke-Expression "Get-Content $path"
~~~

**Quy tắc:** Lệnh/param là cấu trúc code; tên file, văn bản, token và đối số lấy từ người dùng là **dữ liệu**, không phải code mới cần parse.

## 12. Giữ ranh giới đối số động, không xây một chuỗi “lệnh”

### 12.1. POSIX sh: sử dụng tham số vị trí

~~~sh
(
    set -- --label '"two words"' --path './my notes.txt'
    printf '[%s]\n' "$@"
)
~~~

Kết quả:

~~~text
[--label]
["two words"]
[--path]
[./my notes.txt]
~~~

`"$@"` chuyển tiếp từng đối số riêng và giữ chính xác cả khoảng trắng lẫn dấu nháy dữ liệu. Đây là giải pháp portable khi đã có danh sách tham số vị trí trong POSIX sh.

### 12.2. Bash: dùng mảng khi cần danh sách đối số

~~~bash
label='"two words"'
path='./my notes.txt'

args=(--label "$label" --path "$path")
printf '[%s]\n' "${args[@]}"
~~~

Kết quả tương tự mẫu POSIX. Mảng và cú pháp `"${args[@]}"` là **Bash-specific**; mỗi phần tử trong mảng được đưa qua như một đối số riêng.

Không dùng cách ghép:

~~~sh
# Không làm như sau với dữ liệu bất kỳ:
# command_text='tool --label "two words" --path ...'
# eval "$command_text"
~~~

Chuỗi trên trộn cú pháp với dữ liệu, rồi cố gắng nhờ parser khôi phục ranh giới đối số. Quoting tự thêm vào chuỗi không đáng tin cậy bằng **danh sách đối số có cấu trúc**.

## 13. So sánh nhanh Bash/POSIX và PowerShell

| Mục tiêu | POSIX sh/Bash | PowerShell | Giá trị sau parse |
|---|---|---|---|
| Chuỗi có dấu cách **không có quote dữ liệu** | `"two words"` | `'two words'` | `two words` |
| Chuỗi **có** dấu `"` ở hai đầu | `'"two words"'` | `'"two words"'` | `"two words"` |
| Chuỗi **có** dấu `'` ở hai đầu | `"'two words'"` | `"'two words'"` | `'two words'` |
| Giữ nguyên ký tự `$` trong source | `'$HOME'` | `'$HOME'` | `$HOME` |
| Nội suy biến | `"$name"` | `"$name"` | Phụ thuộc giá trị và shell. |
| Dấu `'` nằm trong text | `'It'\''s'` | `'It''s'` | `It's` |
| Dấu `"` nằm trong text | `"He said \"hi\""` | PowerShell: dùng double-quoted string, escape dấu nháy literal bằng backtick | `He said "hi"` |
| Payload JSON | `'{"name":"Lan"}'` | `'{"name":"Lan"}'` | Dấu `"` thuộc dữ liệu JSON. |
| Biến trông như operator | `printf '%s\n' "$value"` | `Write-Output $value` | Không tự phân tích lại dữ liệu như lệnh. |
| Đường dẫn có wildcard literal | Quote đường dẫn và truyền đúng tùy chọn của công cụ. | Dùng `-LiteralPath` ở cmdlet hỗ trợ. | Tên file được diễn giải chính xác. |

Trong bảng, “giá trị sau parse” nói về **giá trị ở lớp shell**. Chương trình nhận vẫn có thể dùng JSON parser, CSV reader, regex, cmdlet binder hoặc native argv parser riêng. Đừng lấy cách quote của shell để thay thế escape/parameterization ở những tầng đó.

## 14. Chẩn đoán khi dấu nháy “biến mất” hoặc “xuất hiện”

| Hiện tượng | Cần kiểm tra tầng nào? | Nguyên nhân có thể |
|---|---|---|
| Gõ `"a b"` nhưng chương trình không nhận hai dấu `"`. | Cú pháp của shell. | Hai dấu quote chỉ dùng để nhóm một word và bị loại khi tạo giá trị. |
| Gõ `'"a b"'` và chương trình thấy dấu nháy. | Dữ liệu của đối số. | Dấu nháy kép nằm bên trong literal single-quoted word. |
| Gán `value='"a b"'` rồi dùng `$value` bị thành hai đối số. | Expansion của POSIX sh/Bash. | Quote từ dữ liệu không được parse lại; biến không quote bị field splitting. |
| File có khoảng trắng báo “not found”. | Ranh giới word và cách mở file. | Dùng biến không quote hoặc viết đường dẫn sai. |
| `grep -E 'a.b'` khớp cả `axb`. | Ngữ pháp regex. | Dấu `.` có nghĩa của regex; shell quoting không làm nó literal. |
| JSON thiếu dấu `"` quanh tên thuộc tính. | Cách tạo JSON payload. | Mới dùng quote để bảo vệ word của shell, chưa tạo quote thật trong dữ liệu JSON. |
| Công cụ debug in thêm backslash/quote. | Cách biểu diễn kết quả. | Công cụ in *escaped representation*, không phải dữ liệu raw. |
| Dữ liệu bị chạy như lệnh. | Parse lại chuỗi tại nơi khác. | Đã dùng `eval`, `Invoke-Expression` hoặc chuỗi lệnh con ghép động. |
| Bash và PowerShell cho kết quả khác. | Quy tắc của shell hoặc native argument passing. | Hai shell có escape/parameter binding khác nhau. |

### 14.1. Quy trình bốn bước

1. **Xác định shell** và, nếu có lệnh native, nền tảng/phiên bản shell.
2. **Gạch chân các dấu quote trong mã nguồn:** dấu nào mở/đóng chuỗi, dấu nào được escape, dấu nào chỉ là ký tự literal.
3. **Kiểm tra số lượng đối số và giá trị:** POSIX sh/Bash có thể dùng `set --` + `printf '[%s]\n' "$@"`; PowerShell có thể dùng ví dụ `Write-Output` với chuỗi rõ ràng.
4. **Kiểm tra ngữ pháp của ứng dụng nhận:** JSON serializer, CSV writer, regex literal mode, tham số cmdlet hoặc native argv parser. Chỉ sau đó mới sửa câu lệnh thực tế.

Không nên sửa bằng cách thêm tùy tiện nhiều lớp nháy. Việc đó có thể đổi số đối số hoặc thêm quote literal mà chương trình không mong đợi.

## 15. Bảo toàn dữ liệu nhưng không làm dữ liệu thành mã nguồn

### 15.1. Quoting của shell không thay thế kiểm tra dữ liệu ở tầng khác

Nếu ứng dụng dùng SQL, shell quoting chỉ giúp đưa đúng văn bản đến ứng dụng; nó **không** thay thế truy vấn có tham số. Nếu ứng dụng dùng JSON, cần serializer/escape JSON đúng. Nếu ứng dụng dùng đường dẫn, cần kiểm soát quyền và vị trí; nếu dùng regex, cần chế độ literal hoặc escape regex đúng mục tiêu.

### 15.2. Không tự tạo chuỗi lệnh để “chèn dấu nháy cho đúng”

Dữ liệu có thể chứa:

~~~text
; | > " ' $() [ ] *
~~~

Các ký tự này không tự trở thành toán tử shell trong một phép mở rộng biến thông thường được quote đúng. Nhưng nếu bạn ghép chúng vào một chuỗi rồi gọi parser thêm lần nữa, chúng có thể được xem là **cú pháp**. Giữ lệnh cố định và truyền dữ liệu bằng đối số, parameter binder, stdin hoặc file cấu hình đã được xử lý đúng định dạng.

### 15.3. Không in bí mật chỉ để kiểm tra quoting

Đừng dùng `set -x`, `export -p`, dump biến môi trường hoặc log nguyên đối số chứa token/mật khẩu để xem dấu nháy có còn hay không. Trace có thể tiết lộ giá trị sau expansion. Hãy dùng chuỗi mẫu có đặc tính giống dữ liệu thật (khoảng trắng, dấu nháy, dấu gạch chéo), sau đó áp dụng cách xử lý đã kiểm tra.

### 15.4. Quote đúng không bảo đảm đường dẫn an toàn

`"$path"` trong Bash và `-LiteralPath $path` trong PowerShell giúp bảo toàn cách hiểu cú pháp của đường dẫn. Tuy nhiên chúng **không** tự giới hạn file nào được đọc hoặc ghi. Với dữ liệu không đáng tin, cần kiểm tra phạm vi thư mục, quyền, symbolic link và tác động của thao tác.

## 16. Lab POSIX sh/Bash: kiểm tra dấu nháy nguồn và dấu nháy dữ liệu

**Mục tiêu:** quan sát trực tiếp dấu nháy bị loại vì là cú pháp và dấu nháy được giữ vì là dữ liệu. Không cần file hoặc quyền quản trị. Chạy toàn khối trong POSIX sh hoặc Bash; subshell bao ngoài tránh thay đổi tham số vị trí của phiên tương tác.

### 16.1. Quote có trong giá trị nào?

~~~sh
(
    printf '%s\n' '--- source quotes versus data quotes ---'
    printf '[%s]\n' "two words"
    printf '[%s]\n' '"two words"'
    printf '[%s]\n' "'two words'"
    printf '[%s]\n' \"two\ words\"

    printf '%s\n' '--- count arguments ---'
    set -- "two words" '"two words"'
    printf 'count=%s\n' "$#"
    printf '[%s]\n' "$@"

    printf '%s\n' '--- variable with quote characters ---'
    value='"two words"'
    printf '[%s]\n' "$value"
    printf '[%s]\n' $value
)
~~~

**Đáp án dự kiến** trong shell với `IFS` mặc định:

~~~text
--- source quotes versus data quotes ---
[two words]
["two words"]
['two words']
["two words"]
--- count arguments ---
count=2
[two words]
["two words"]
--- variable with quote characters ---
["two words"]
["two]
[words"]
~~~

Điểm phải giải thích được: phần cuối dùng `$value` không quote bị tách theo khoảng trắng; dấu nháy kép trong **giá trị** không được parser quay lại xem như dấu bao word. Nếu shell đã tùy chỉnh `IFS` hoặc thiết lập glob, nên thử trong phiên mới với cấu hình mặc định để đối chiếu.

### 16.2. Lab thư mục mẫu: glob khác một chuỗi literal

**Chuẩn bị:** chọn thư mục mà bạn được phép ghi và **chưa có** thư mục con `quote-data-lab`. Các lệnh chỉ tạo file trong thư mục lab; nếu `mkdir` thất bại vì trùng tên, đổi workspace thay vì xóa dữ liệu hiện có.

~~~sh
(
    mkdir './quote-data-lab' || exit 1
    cd './quote-data-lab' || exit 1
    : > 'a.txt'
    : > 'b.txt'

    pattern='*.txt'
    printf 'quoted: <%s>\n' "$pattern"
    printf 'unquoted: <%s>\n' $pattern

    filename='report "final".txt'
    printf 'filename data: <%s>\n' "$filename"

    payload='{"title":"a b","valid":true}'
    printf 'JSON data: %s\n' "$payload"
)
~~~

Kết quả cốt lõi:

~~~text
quoted: <*.txt>
unquoted: <a.txt>
unquoted: <b.txt>
filename data: <report "final".txt>
JSON data: {"title":"a b","valid":true}
~~~

Ở đây `pattern` không đổi giá trị, nhưng **cách dùng biến** đã khiến shell xử lý glob khác nhau. Hai dấu nháy kép trong `filename` là dữ liệu của tên file. Hai dấu nháy kép quanh tên thuộc tính JSON cũng là dữ liệu shell truyền đi.

### 16.3. Lab shell con: truyền dữ liệu bằng tham số

~~~sh
(
    value='"data with quotes"'
    sh -c 'printf "child got: <%s>\n" "$1"' _ "$value"
)
~~~

Kết quả:

~~~text
child got: <"data with quotes">
~~~

Bạn vừa dùng **cú pháp quote của hai shell** để giữ nguyên **giá trị có quote literal**, mà không cần `eval`.

## 17. Lab PowerShell: literal, nội suy và dấu nháy dữ liệu

**Mục tiêu:** đối chiếu cú pháp PowerShell với POSIX sh/Bash. Thử trong PowerShell với dữ liệu mẫu; dùng script block để hạn chế thay đổi biến trong scope caller.

~~~powershell
& {
    $name = 'Lan'
    $value = '"two words"'
    $singleQuote = 'It''s ready'

    Write-Output '--- source quotes ---'
    Write-Output "Hello $name"
    Write-Output 'Hello $name'
    Write-Output '"two words"'
    Write-Output "'two words'"

    Write-Output '--- data stored in variables ---'
    Write-Output $value
    Write-Output "$value"
    Write-Output $singleQuote

    Write-Output '--- JSON as data ---'
    $json = '{"name":"Lan Nguyen","active":true}'
    Write-Output $json

    Write-Output '--- data that looks like a pipeline ---'
    $text = 'hello | Get-Date'
    Write-Output $text
}
~~~

Kết quả dự kiến:

~~~text
--- source quotes ---
Hello Lan
Hello $name
"two words"
'two words'
--- data stored in variables ---
"two words"
"two words"
It's ready
--- JSON as data ---
{"name":"Lan Nguyen","active":true}
--- data that looks like a pipeline ---
hello | Get-Date
~~~

Bạn cần giải thích:

- Source double quotes nội suy `$name`, source single quotes giữ nguyên `$name`.
- Dấu nháy nằm trong `$value` được in ra vì là dữ liệu.
- Chuỗi chứa `| Get-Date` không tạo pipeline khi chỉ được truyền cho `Write-Output`.
- JSON giữ nguyên dấu nháy thuộc cú pháp JSON.

### 17.1. Đường dẫn là dữ liệu, không phải dấu bao word

~~~powershell
& {
    $filename = 'report "final".txt'
    $path = './report [draft].txt'
    Write-Output "Filename: $filename"
    Write-Output "Literal path value: $path"
}
~~~

Tên `report "final".txt` có hai dấu nháy kép thật trong dữ liệu, nếu file được tạo với tên đó. Còn `[` và `]` trong biến `$path` có thể bị cmdlet hiểu như wildcard nếu bạn dùng tham số `-Path`; `-LiteralPath` giúp chỉ rõ tên file nguyên văn. Đây là **hai lớp vấn đề riêng biệt**.

## 18. Câu hỏi tự kiểm tra

1. Trong POSIX shell, `printf '%s\n' "hello world"` có truyền hai dấu nháy kép cho `printf` không?
2. `printf '%s\n' '"hello world"'` khác câu 1 như thế nào?
3. Vì sao `'hello'"world"` là một word, còn `'hello' 'world'` là hai word?
4. Giá trị `value='"a b"'` có tự bảo vệ khoảng trắng khi dùng `$value` không quote không?
5. Vì sao `"$value"` thường tốt hơn `$value` khi cần truyền một chuỗi như một đối số trong Bash?
6. Dấu `|` lấy từ chuỗi biến có tự tạo pipeline trong một phép expansion thường không?
7. Dấu `"` trong văn bản `'{"name":"Lan"}'` thuộc lớp nào sau khi shell xử lý?
8. Vì sao `grep -E 'a.b'` không có cùng ngữ nghĩa với `grep -F 'a.b'`?
9. Trong PowerShell, `'It''s ready'` tạo giá trị gì?
10. Trong PowerShell, cách escape dấu nháy kép trong double-quoted string thông thường dùng ký tự nào?
11. Vì sao `Write-Output $value` với `$value = '"a b"'` vẫn in hai dấu nháy kép?
12. Khi gọi chương trình native từ PowerShell, cần xét những điều gì ngoài source quotes?
13. POSIX sh có bắt buộc hỗ trợ cú pháp Bash `$'...'` không?
14. Vì sao Bash array và `"${args[@]}"` tốt hơn ghép chuỗi rồi `eval`?
15. Vì sao dấu nháy xuất hiện trong output debugger không chứng minh nó nằm trong chuỗi gốc?
16. Nếu tên file thật có dấu nháy kép, bạn có được xóa các dấu đó khỏi giá trị filename trước khi mở file không?

### 18.1. Đáp án ngắn

1. Không. Hai dấu quote là cú pháp của shell.
2. Câu 2 có hai dấu nháy kép **dữ liệu** nằm trong giá trị được truyền.
3. Các đoạn đã quote liền kề ghép thành một word; khoảng trắng ở ngoài quotes tạo ranh giới word.
4. Không. Dấu nháy từ dữ liệu không tự quay lại thành cú pháp quote.
5. Double quotes giữ nguyên một giá trị, tránh field splitting và pathname expansion ngoài ý muốn.
6. Không; operator từ dữ liệu thông qua expansion không tự được parse như operator của shell.
7. Thuộc **giá trị JSON**; sau đó JSON parser dùng nó như cú pháp JSON.
8. `-E` diễn giải regex; `-F` tìm chuỗi literal.
9. `It's ready`.
10. **Backtick**, theo quy tắc escape của PowerShell.
11. Vì dấu nháy trong biến là ký tự dữ liệu, không phải dấu bao chuỗi mới của parser.
12. Phiên bản PowerShell, nền tảng, cách truyền argv native và parser của chương trình đích.
13. Không; đó là mở rộng của Bash và những shell có hỗ trợ.
14. Mảng giữ ranh giới đối số; `eval` làm parse lại dữ liệu như code và có nguy cơ injection.
15. Debugger có thể in một *representation* được escape/quote để giúp đọc dữ liệu.
16. Không. Khi dấu nháy thuộc tên file thật, bỏ chúng sẽ làm đổi tên file cần truy cập.

## 19. Checklist trước khi truyền dữ liệu cho một lệnh

| Câu hỏi | Cách xử lý |
|---|---|
| **Shell đang dùng là gì?** | Nhận diện POSIX sh, Bash, PowerShell hay cmd.exe; không trộn cú pháp escape. |
| **Dấu nháy này là cú pháp hay dữ liệu?** | Phân biệt dấu mở/đóng word với ký tự cần tồn tại sau parse. |
| **Giá trị cần bao nhiêu đối số?** | POSIX: ` "$@" `; Bash: mảng nếu cần; PowerShell: tham số/giá trị tường minh. |
| **Biến có khoảng trắng hoặc glob?** | POSIX/Bash: dùng `"$value"` để giữ một đối số. |
| **Ứng dụng nhận dữ liệu có ngữ pháp riêng?** | Dùng JSON serializer, CSV writer, literal regex mode, `-LiteralPath` hoặc API phù hợp. |
| **Có shell con hoặc parse lần hai?** | Giữ mã nguồn con cố định, truyền dữ liệu bằng tham số. |
| **Có gọi native command từ PowerShell?** | Kiểm tra phiên bản và giá trị argv thực tế nếu có dấu nháy/đối số rỗng. |
| **Có dữ liệu nhạy cảm?** | Kiểm thử bằng dữ liệu giả, không dùng trace/log để in secret thật. |
| **Có tác động đến file thật?** | Xác nhận đường dẫn, quyền và parser trước lệnh ghi/xóa. |

**Ghi nhớ cuối bài:** **Dấu nháy trong mã nguồn** giúp shell hiểu ranh giới word và kiểm soát expansion, nên thường bị loại khi tạo giá trị. **Dấu nháy trong dữ liệu** là ký tự thật cần giữ khi truyền, hiển thị hoặc lưu vào định dạng như JSON/CSV. Dấu nháy có sẵn bên trong biến không tự trở thành cú pháp mới khi expansion thông thường. Phân biệt rõ **mã nguồn → giá trị đối số → dữ liệu ứng dụng** sẽ giúp viết script Bash và PowerShell chính xác, dễ kiểm tra và an toàn.
