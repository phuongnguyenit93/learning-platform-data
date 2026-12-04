# Giữ nguyên dấu đô la, dấu nháy và ký tự đại diện

Trong dòng lệnh, ký tự `$` thường mở đầu phép mở rộng biến, các dấu `'` và `"` có tác dụng trích dẫn, còn `*`, `?` và `[ ... ]` có thể là ký tự đại diện (*wildcard*). Nhưng đôi khi yêu cầu của công việc là **giữ nguyên chính những ký tự ấy** trong văn bản, đối số, tên file hoặc cấu hình, thay vì để shell xử lý chúng như cú pháp.

Bài học thuộc chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Khi viết script Bash hoặc PowerShell, hiểu đúng quoting và escaping giúp truyền nguyên vẹn đường dẫn, biến môi trường, tham số chương trình, dữ liệu đi qua pipeline và cấu hình `PATH`; đồng thời hạn chế sai lệch đối số và nguy cơ thực thi ngoài ý muốn.

Mục tiêu sau bài học:

- In đúng các chuỗi như `$HOME`, `"*.log"` và `It's $5`.
- Phân biệt single quote, double quote và backslash của Bash.
- Hiểu vì sao quote mẫu `*.log` cho `find` vẫn cho phép chính `find` sử dụng wildcard.
- Biết cách viết chuỗi literal trong PowerShell và dùng `-LiteralPath`.
- Tránh tái phân tích dữ liệu không tin cậy thành lệnh thông qua `eval` hoặc `Invoke-Expression`.

## 1. Ký tự dữ liệu và ký tự cú pháp

Giả sử chương trình cần in:

~~~text
$HOME
"report*.csv"
It's ready
~~~

Đoạn Bash sau trông gần đúng nhưng không đạt yêu cầu:

~~~bash
echo "$HOME"          # Mở rộng $HOME thành đường dẫn.
echo "report*.csv"    # Dấu " ngoài cùng bị shell loại bỏ.
# echo 'It's ready'  # Không thể có dấu ' trực tiếp trong single quote.
~~~

Cách viết dễ kiểm tra hơn:

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' '"report*.csv"'
printf '%s\n' "It's ready"
~~~

Kết quả:

~~~text
$HOME
"report*.csv"
It's ready
~~~

Có ba lớp cần phân biệt:

1. **Parser shell:** nhận chuỗi người dùng gõ và quyết định phần nào là cú pháp trích dẫn, mở rộng biến, điều khiển luồng.
2. **Danh sách đối số:** chương trình được gọi nhận một hay nhiều chuỗi sau khi shell phân tích. Dấu quote dùng làm cú pháp thường đã bị bỏ.
3. **Parser của chương trình:** một lệnh như `grep`, `find`, PowerShell cmdlet hoặc chương trình tự viết có thể tiếp tục hiểu regex, glob, JSON hay option.

Quoting đúng ở lớp shell **không tự vô hiệu** mọi quy tắc của chương trình nhận đối số.

## 2. Bash xử lý quote trước khi gọi lệnh

Bash có các bước như phân tích cú pháp, parameter/command/arithmetic expansion, word splitting, pathname expansion và quote removal theo ngữ cảnh. Điều quan trọng là **dữ liệu cuối cùng có thể khác văn bản xuất hiện trong câu lệnh**.

~~~bash
name='Mai'
printf '<%s>\n' "Xin chào $name"
~~~

Lệnh `printf` nhận đối số dữ liệu `Xin chào Mai`. Cặp nháy kép ngoài cùng là cú pháp Bash và không xuất hiện trong chuỗi truyền cho chương trình.

Với đường dẫn:

~~~bash
report='./reports/annual summary.csv'
printf '<%s>\n' "$report"
~~~

Dùng `"$report"` giữ đường dẫn thành **một đối số**, kể cả có khoảng trắng. Nếu dùng `$report` không quote, Bash có thể tách từ hoặc mở rộng wildcard trong giá trị biến.

Quy tắc trên áp dụng cho Bash/POSIX shell trong những trường hợp thông thường; một số cấu trúc như `case` và `[[ ... ]]` có cách xử lý pattern riêng.

## 3. So sánh single quote, double quote và backslash trong Bash

| Cách viết | Mở rộng `$name`? | Command substitution `$(...)`? | Globbing trong đoạn đã quote? | Cách dùng |
| --- | --- | --- | --- | --- |
| `'text'` | Không | Không | Không | Giữ nguyên đoạn literal |
| `"text"` | Có | Có | Không | Giữ một đối số nhưng vẫn nội suy |
| `\x` ngoài quote | Ngăn ý nghĩa đặc biệt của ký tự `x` | Tùy phần còn lại | Ký tự được escape không là glob | Escape một ký tự |
| Không quote | Có | Có | Có thể | Chỉ nên dùng khi muốn shell mở rộng theo ngữ nghĩa |

Thử:

~~~bash
user='An'
printf '%s\n' '$user'
printf '%s\n' "$user"
printf '%s\n' \$user
~~~

Kết quả:

~~~text
$user
An
$user
~~~

**Single quote** thường phù hợp nhất nếu toàn bộ đoạn cần giữ literal. **Double quote** phù hợp để truyền biến an toàn dưới dạng một đối số, nhưng không ngăn parameter expansion bên trong chính đoạn code double-quoted.

## 4. Giữ nguyên dấu đô la trong Bash

### 4.1. Single quote giữ nguyên toàn bộ biểu thức

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' '$PATH'
printf '%s\n' '$(date)'
printf '%s\n' 'Cost: $10'
~~~

Các dòng trên **không** mở rộng biến HOME/PATH và không chạy lệnh `date`. Đây là cách hữu ích khi sinh mẫu cấu hình hoặc tài liệu có placeholder cho bước xử lý sau.

~~~bash
template='User home: $HOME'
printf '%s\n' "$template"
~~~

Kết quả vẫn là `User home: $HOME`. **Bash không mở rộng lại** ký tự `$` nằm bên trong giá trị biến sau khi thay `"$template"`. Việc tái phân tích thường chỉ xảy ra khi người viết chủ động dùng công cụ như `eval`, một lần gọi `bash -c` với chuỗi lệnh được xây, hoặc một parser khác.

### 4.2. Backslash escape dấu đô la

~~~bash
printf '%s\n' \$HOME
printf '%s\n' "Literal: \$HOME"
printf '%s\n' "Price: \$10"
~~~

Kết quả:

~~~text
$HOME
Literal: $HOME
Price: $10
~~~

Trong double quote của Bash, `\$` tạo dấu đô la literal. Ngoài quote, `\$` cũng giữ `$` khỏi ý nghĩa mở rộng biến.

### 4.3. Nội suy một biến và giữ nguyên một biến khác

~~~bash
person='Lan'
printf '%s\n' "User: $person; placeholder: \$API_KEY"
~~~

Kết quả:

~~~text
User: Lan; placeholder: $API_KEY
~~~

Đây là trường hợp thường gặp khi sinh script triển khai: một biến dùng ở **bước tạo**, biến khác được giữ nguyên để **bước chạy sau** tự sử dụng.

## 5. Giữ nguyên dấu nháy kép trong Bash

Single quote có thể chứa dấu nháy kép:

~~~bash
printf '%s\n' '"Hello"'
printf '%s\n' 'He said "Hello, world"'
~~~

Khi muốn nội suy biến cùng với dấu nháy kép literal:

~~~bash
person='Lan'
printf '%s\n' "He said \"Hello, $person\""
~~~

Kết quả:

~~~text
He said "Hello, Lan"
~~~

Dấu quote ngoài cùng là cú pháp, còn `\"` bên trong tạo ký tự `"` thực. Có thể ghép nhiều đoạn quote liền nhau thành một đối số:

~~~bash
person='Lan'
printf '%s\n' 'He said "'"$person"'"'
~~~

Biến `person` vẫn nằm trong double quote nên có thể chứa dấu cách mà không bị tách thành nhiều đối số. Tránh kiểu ghép khiến dữ liệu biến nằm ngoài quote.

## 6. Giữ nguyên dấu nháy đơn trong Bash

Dấu nháy đơn **không thể được escape trực tiếp bằng backslash khi vẫn đang ở trong một single-quoted string**. Ví dụ viết `'It\'s ready'` theo ý tưởng của các ngôn ngữ khác là sai cú pháp Bash.

Có hai cách phù hợp:

~~~bash
printf '%s\n' "It's ready"
printf '%s\n' 'It'\''s ready'
~~~

Kết quả:

~~~text
It's ready
It's ready
~~~

Cách thứ hai có ba đoạn liền nhau:

~~~text
'It'      -> It
\'        -> '
's ready' -> s ready
---------------------
Kết quả   -> It's ready
~~~

Khi một chuỗi chứa đồng thời dấu đô la, dấu nháy và wildcard, việc ghép các đoạn quote có chủ đích dễ kiểm tra hơn việc liên tục thêm backslash mà không hiểu parser.

## 7. Giữ nguyên ký tự đại diện `*`, `?` và `[ ... ]`

Trong Bash, khi những ký tự này xuất hiện **không được quote** trong một shell word có thể pathname-expand, shell có thể tìm những file khớp glob.

Giả sử thư mục hiện tại có `a.log` và `b.log`:

~~~bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
printf '<%s>\n' \*.log
~~~

Kết quả minh họa:

~~~text
<a.log>
<b.log>
<*.log>
<*.log>
<*.log>
~~~

Nếu mẫu không khớp gì, Bash mặc định có thể giữ nguyên chuỗi; các tùy chọn như `nullglob` hoặc `failglob` thay đổi hành vi. zsh cũng có mặc định khác. Vì vậy không nên dùng kết quả từ một máy làm quy tắc cho mọi shell.

Dấu ngoặc vuông cũng có thể tham gia glob:

~~~bash
# Có thể khớp report1.csv hoặc report2.csv.
printf '%s\n' report[12].csv

# In đúng các ký tự ngoặc vuông.
printf '%s\n' 'report[12].csv'
~~~

Muốn giữ nguyên một tên file thực có ký tự đại diện:

~~~bash
filename='report*final?.txt'

printf 'Filename: <%s>\n' "$filename"

if [[ -e "$filename" ]]; then
    ls -ld -- "$filename"
fi
~~~

`"$filename"` bảo toàn **một đối số literal** cho chương trình. `--` được nhiều công cụ như `ls` hỗ trợ để chặn việc diễn giải tên file bắt đầu bằng `-` thành option; kiểm tra cú pháp của công cụ cụ thể khi cần tính di động.

## 8. Quote wildcard cho shell nhưng để chương trình nhận pattern

Một điểm rất quan trọng: nếu truyền pattern cho một công cụ **có parser pattern riêng**, bạn thường **phải quote để shell không mở rộng trước**, sau đó công cụ sẽ tự diễn giải pattern.

Ví dụ với `find`:

~~~bash
# Đúng: Bash gửi nguyên chuỗi *.log cho find.
find ./logs -type f -name '*.log' -print

# Có thể sai nếu Bash mở rộng *.log trong cwd:
# find ./logs -type f -name *.log -print
~~~

Tương tự với `grep`:

~~~bash
# Pattern regex: $ có ý nghĩa "cuối dòng".
grep -E 'error$' app.log

# Tìm chính các ký tự $HOME.
grep -F '$HOME' app.log

# Regex mở rộng muốn dấu $ literal:
grep -E '\$HOME' app.log
~~~

Trong hai ví dụ cuối, Bash chuyển nguyên pattern nhờ single quote. `grep` mới quyết định đây là **fixed string** (`-F`) hoặc **regex** (`-E`).

| Trường hợp | Ai xử lý `*` hoặc `$`? | Cách viết |
| --- | --- | --- |
| In literal `*.log` | Không cần glob | `printf '%s\n' '*.log'` |
| Liệt kê file khớp `*.log` | Bash | `printf '%s\n' *.log` |
| Tìm file tên `*.log` theo pattern | `find -name` | `find . -name '*.log'` |
| Tìm văn bản literal `a.*b` | `grep -F` | `grep -F 'a.*b' file` |
| Tìm regex `a.*b` | `grep -E` | `grep -E 'a.*b' file` |

**Shell quoting**, **globbing**, **regex** và **quy tắc wildcard của cmdlet PowerShell** là những lớp khác nhau; không được đánh đồng.

## 9. Double quote vẫn cho phép command substitution

Trong Bash:

~~~bash
# In literal: không chạy date.
printf '%s\n' '$(date)'

# Chạy date và nhận kết quả:
printf 'Today: %s\n' "$(date +%F)"
~~~

Với double quote, `$(...)` vẫn được Bash thực hiện. Single quote giữ nguyên nguyên dạng biểu thức.

Backslash bên trong double quote của Bash chủ yếu có ý nghĩa đặc biệt trước `$`, `"`, backslash, backtick và newline:

~~~bash
printf '%s\n' "Dollar: \$HOME"
printf '%s\n' "Quote: \"hello\""
printf '%s\n' "Backslash: \\"
~~~

Kết quả:

~~~text
Dollar: $HOME
Quote: "hello"
Backslash: \
~~~

Đừng nhầm dấu `\n` trong mọi chuỗi double-quoted thành newline: với Bash, `"a\nb"` thông thường vẫn chứa backslash và chữ `n`. Nếu cần ký tự điều khiển, hãy dùng `printf` hoặc cú pháp chuyên biệt.

## 10. ANSI-C quote `$'...'` không phải cách giữ mọi thứ literal

Bash hỗ trợ cú pháp `$'...'` để chuyển một số escape sequence:

~~~bash
printf '%s\n' $'first\nsecond'
~~~

Kết quả:

~~~text
first
second
~~~

Đây là lựa chọn phù hợp khi **muốn** newline thật. Nếu cần giữ nguyên hai ký tự `\` và `n`:

~~~bash
printf '%s\n' '\n'
~~~

Kết quả:

~~~text
\n
~~~

POSIX `sh` không bảo đảm hỗ trợ mọi cú pháp mở rộng Bash; khi viết script đa shell cần sử dụng những cú pháp thuộc chuẩn mục tiêu. Biến shell Bash cũng không thích hợp để giữ dữ liệu nhị phân chứa NUL.

## 11. Dùng printf khi cần in chính xác dữ liệu

`echo` có sự khác biệt giữa shell/triển khai đối với `-n` và backslash. Khi muốn in dữ liệu literal, dạng dễ kiểm tra nhất thường là:

~~~bash
printf '%s\n' '$HOME' '"hello"' '*.csv' 'a\b'
~~~

Kết quả:

~~~text
$HOME
"hello"
*.csv
a\b
~~~

Format `'%s\n'` là **cố định**, dữ liệu truyền ở các đối số sau. Tránh đưa dữ liệu không tin cậy vào vị trí format:

~~~bash
# Không nên:
# printf "$user_input"

# Nên:
printf '%s\n' "$user_input"
~~~

Để xem chương trình nhận mấy đối số, tạo hàm Bash:

~~~bash
show_args() {
    printf 'argc=%s\n' "$#"
    n=1
    for arg do
        printf 'arg[%s]=<%s>\n' "$n" "$arg"
        n=$((n + 1))
    done
}

show_args 'one two' '*.log' '$HOME' '"quoted"'
~~~

Ví dụ này nhận **bốn** đối số, không phải nhiều hơn do dấu cách hoặc wildcard. Nếu dữ liệu có newline/ký tự điều khiển, cách hiển thị bằng `<...>` chưa bảo toàn ranh giới bản ghi; dùng công cụ hiển thị byte/biểu diễn escape khi cần.

## 12. Here-document để giữ nguyên nhiều dòng

Trong Bash, một **here-document có delimiter được quote** ngăn các phép mở rộng trong nội dung:

~~~bash
cat <<'END_LITERAL'
$HOME
$(date)
"quoted"
It's ready
*.log
END_LITERAL
~~~

Kết quả:

~~~text
$HOME
$(date)
"quoted"
It's ready
*.log
~~~

Nếu delimiter **không được quote**, Bash thực hiện các phép mở rộng thích hợp:

~~~bash
cat <<END_EXPANDED
Home is $HOME
Today is $(date +%F)
END_EXPANDED
~~~

Nội dung here-document không được xử lý hoàn toàn giống đối số không quote thông thường; không suy rằng glob trong heredoc sẽ luôn tự thành danh sách file.

Quoted here-document rất hữu ích khi sinh **mẫu script, mẫu cấu hình hoặc nội dung nhiều dòng** có dấu đô la và quote. Khi chuyển hướng ra file, vẫn phải kiểm tra đường dẫn đích, quyền và khả năng ghi đè.

## 13. Bảo toàn dữ liệu chứa nhiều ký tự đặc biệt

Giả sử muốn lưu chính:

~~~text
"$HOME"/report*.csv
~~~

Cách đơn giản trong Bash:

~~~bash
pattern='"$HOME"/report*.csv'
printf '%s\n' "$pattern"
~~~

Kết quả:

~~~text
"$HOME"/report*.csv
~~~

Nếu cần dấu nháy đơn ở giữa:

~~~bash
pattern='It'\''s "$HOME"/*.txt'
printf '%s\n' "$pattern"
~~~

Kết quả:

~~~text
It's "$HOME"/*.txt
~~~

Khi giá trị biến đã chứa `$HOME` dưới dạng dữ liệu, Bash **không tự mở rộng lần hai** chỉ vì bạn dùng `"$pattern"`. Nguyên tắc là lưu chuỗi và chuyển nó như dữ liệu, không yêu cầu shell parse lại.

## 14. Ngoại lệ ngữ cảnh: case và [[ ]] trong Bash

Có những vị trí Bash diễn giải mẫu theo quy tắc khác pathname expansion của đối số.

### 14.1. Pattern trong case

~~~bash
filename='server.log'

case "$filename" in
    *.log) printf 'Log file\n' ;;
    *)     printf 'Other file\n' ;;
esac
~~~

`*.log` là **pattern của case**, không phải danh sách file lấy từ current directory.

### 14.2. So sánh trong [[ ]]

~~~bash
filename='server.log'
pattern='*.log'

# Vế phải không quote: so khớp shell pattern.
if [[ $filename == $pattern ]]; then
    printf 'Pattern match\n'
fi

# Vế phải quote: so với chuỗi literal "*.log".
if [[ $filename == "$pattern" ]]; then
    printf 'Exact literal match\n'
fi
~~~

Trong ví dụ, nhánh đầu in kết quả; nhánh sau không in. Như vậy, “luôn quote wildcard” là lời khuyên áp dụng khi **muốn truyền literal làm đối số**, còn trong cấu trúc cố ý dùng pattern thì quote có thể thay đổi ngữ nghĩa.

Với `[[ $text =~ regex ]]`, vế phải dùng regex và còn có luật riêng về quoted sections. Khi cần so khớp literal, dùng phép so sánh literal hoặc escape theo đúng ngôn ngữ regex thay vì đoán từ quy tắc glob.

## 15. PowerShell: ký tự escape khác Bash

PowerShell sử dụng **dấu nháy ngược (backtick, ký tự U+0060)** làm escape trong nhiều ngữ cảnh, còn backslash (`\`) thông thường là ký tự dữ liệu/đường dẫn, **không phải escape tổng quát** như Bash.

### 15.1. Single quote giữ nguyên dấu đô la

~~~powershell
$name = 'Lan'

'$HOME'
'Price: $5'
'Hello, $name'
~~~

Các chuỗi trên được in literal, không nội suy. Trong double quote:

~~~powershell
$name = 'Lan'
"Hello, $name"
"Home: $HOME"
~~~

PowerShell sẽ nội suy biến.

### 15.2. Escape dấu đô la trong double quote bằng backtick

~~~powershell
$name = 'Lan'

"Price: `$5; user: $name"
"Literal variable: `$HOME"
~~~

Kết quả:

~~~text
Price: $5; user: Lan
Literal variable: $HOME
~~~

Cú pháp Bash `\$` không phải cú pháp escape dấu đô la tương đương trong PowerShell.

### 15.3. Dấu nháy đơn và dấu nháy kép

PowerShell biểu diễn một dấu nháy đơn literal trong single-quoted string bằng **hai dấu nháy đơn liên tiếp**:

~~~powershell
'It''s ready'
~~~

Kết quả: `It's ready`. Trong Bash, cách tương ứng thường là `'It'\''s ready'`.

Với dấu nháy kép cần xuất hiện bên trong double-quoted PowerShell string:

~~~powershell
$name = 'Lan'
"He said `"Hello, $name`""
~~~

Kết quả:

~~~text
He said "Hello, Lan"
~~~

Nếu không cần nội suy, single quote thường đơn giản hơn:

~~~powershell
'He said "Hello"'
~~~

### 15.4. Here-string literal

~~~powershell
@'
$HOME
$(Get-Date)
"quoted"
It's ready
*.log
'@
~~~

Đây là **single-quoted here-string**; PowerShell giữ nguyên biến, dấu quote và wildcard. Double-quoted here-string có thể nội suy biểu thức. Marker mở/đóng phải theo cú pháp here-string của phiên bản PowerShell; ví dụ trên dùng dòng mở và đóng riêng.

## 16. PowerShell: quote không tự tắt wildcard của cmdlet

Trong PowerShell, một chuỗi được single quote vẫn có thể được cmdlet diễn giải thành wildcard **nếu truyền qua tham số `-Path`**.

Ví dụ file tên literal `report[final].txt`:

~~~powershell
# Đúng: tham số literal kiểm tra tên thật.
Get-Item -LiteralPath '.\report[final].txt'

# Có thể bị hiểu thành pattern bởi cmdlet:
# Get-Item -Path '.\report[final].txt'
~~~

Single quote chỉ kiểm soát **parser chuỗi PowerShell**. `-LiteralPath` kiểm soát **ngữ nghĩa wildcard của cmdlet**. Không phải mọi cmdlet đều hỗ trợ cùng bộ tham số; kiểm tra tài liệu cmdlet cụ thể.

~~~powershell
$filename = '.\report[final].txt'

if (Test-Path -LiteralPath $filename) {
    Get-Item -LiteralPath $filename
}
~~~

Tương tự, `Get-ChildItem -Filter '*.log'` sử dụng pattern theo quy tắc của provider/cmdlet, dù giá trị pattern có dấu nháy đơn. Trên Windows, tên file thường không cho phép `*` và `?` literal; trên Unix-like chúng có thể là ký tự hợp lệ, vì vậy ví dụ tên file đặc biệt cần xét nền tảng.

## 17. CMD trên Windows có quy tắc riêng

Trong `cmd.exe`, biến thường mở rộng bằng `%VAR%`, không giống `$VAR` của Bash hoặc `$env:VAR` của PowerShell.

~~~bat
@echo off
echo %PATH%
echo "quoted text"
~~~

CMD có quy tắc riêng cho các ký tự `&`, `|`, `<`, `>`, dấu caret (`^`), dấu phần trăm và dấu chấm than khi bật *delayed expansion*. Dấu nháy kép trong CMD còn có hành vi phụ thuộc lệnh và ngữ cảnh. Không chuyển máy móc `\$HOME` của Bash hoặc ``$HOME` của PowerShell vào CMD.

Trong file batch, ký tự `%` dùng cho tham số và mở rộng biến có các quy tắc khác lúc nhập lệnh tương tác; muốn giữ literal `%` thường phải xử lý phù hợp với ngữ cảnh batch. Nếu cần chạy đa nền tảng, hãy viết cú pháp riêng cho từng shell hoặc dùng chương trình nhận **mảng đối số** trực tiếp.

## 18. Rủi ro khi phân tích lại dữ liệu thành lệnh

Giả sử dữ liệu từ bên ngoài chứa:

~~~text
report; echo unexpected
~~~

Truyền như một đối số dữ liệu trong Bash:

~~~bash
filename='report; echo unexpected'
printf 'Selected: <%s>\n' "$filename"
~~~

Bash không tự chạy phần sau dấu `;` vì chuỗi đó nằm trong dữ liệu của biến đã quote.

Ngược lại:

~~~bash
# KHÔNG AN TOÀN với dữ liệu không tin cậy:
# eval "printf '%s\n' $filename"
~~~

`eval` phân tích chuỗi thành mã shell thêm một lần, có thể biến ký tự điều khiển và command substitution trong dữ liệu thành hành động ngoài dự kiến.

PowerShell có rủi ro tương tự khi dùng `Invoke-Expression` trên dữ liệu ngoài:

~~~powershell
# Tránh:
# Invoke-Expression $userInput

# Truyền dữ liệu như dữ liệu:
Write-Output $userInput
~~~

Với ngôn ngữ lập trình, dùng API truyền danh sách đối số:

~~~python
import subprocess

filename = 'report; echo unexpected'

subprocess.run(
    ["python3", "process_file.py", filename],
    check=True
)
~~~

Ví dụ giả định các chương trình có sẵn và `process_file.py` xử lý dữ liệu đúng cách. Danh sách argv ngăn việc chuỗi filename tự được shell phân tích lại, nhưng **không tự xác minh** đường dẫn, option hoặc quyền tác động của chương trình.

## 19. Các tình huống thực hành

### 19.1. Tên file có đô la, dấu cách và ngoặc vuông

Trên Unix-like, giả sử file tên `Invoice $2026 [final].txt`:

~~~bash
file='Invoice $2026 [final].txt'

if [[ -e "$file" ]]; then
    ls -ld -- "$file"
else
    printf 'No such file: %s\n' "$file"
fi
~~~

Ở phần gán, single quote giữ `$2026` và `[final]` như dữ liệu. Ở phần sử dụng, double quote giữ đúng một pathname; không có globbing.

### 19.2. Tìm literal có dấu đô la và dấu sao

~~~bash
grep -F '$HOME *.log' notes.txt
~~~

Single quote giữ ký tự cho Bash, `-F` giữ nghĩa literal trong `grep`. Nếu dùng regex của `grep -E`, phải escape theo regex thay vì chỉ quote cho shell.

### 19.3. Sinh mẫu script có placeholder chưa mở rộng

~~~bash
cat <<'CONFIG'
home="$APP_HOME"
pattern="*.json"
message="It's ready"
CONFIG
~~~

Output giữ nguyên `$APP_HOME`, dấu nháy và `*`. Nếu định ghi output vào file, cần kiểm tra đích và chính sách ghi đè trước khi thêm chuyển hướng `>`.

### 19.4. Kiểm tra đối số có dấu cách

~~~bash
# Giả định script được gọi với đúng một đối số file:
input_file=$1

if [[ ! -f "$input_file" ]]; then
    printf 'Input unavailable: <%s>\n' "$input_file" >&2
    exit 1
fi

python3 process_file.py "$input_file"
~~~

Với script hoàn chỉnh, cần xác minh số lượng đối số và mã thoát. Quoting chỉ bảo toàn ranh giới đối số; nó không tự xác minh file an toàn, hợp lệ hay thuộc đúng phạm vi.

## 20. Quy trình chẩn đoán lỗi quoting

Khi kết quả không giống mong đợi:

1. **Xác định shell:** Bash, `sh`, zsh, PowerShell hay CMD? Mỗi shell có luật escape khác.
2. **Xác định mục tiêu:** cần in ký tự literal hay chủ đích mở rộng biến?
3. **Phân biệt dấu quote cú pháp và dấu quote dữ liệu:** nếu muốn xuất hiện `"` trong output thì phải đưa nó vào giá trị thực.
4. **Kiểm tra lớp xử lý mẫu:** glob của shell, pattern của `find`, regex của `grep`, wildcard cmdlet PowerShell hay parser của chương trình khác?
5. **Quan sát ranh giới đối số:** dùng `printf`/`show_args`, bảo đảm đường dẫn có khoảng trắng vẫn là một đối số.
6. **Tìm bước parse lại:** `eval`, `sh -c`, `bash -c`, `Invoke-Expression`, mã JSON/SQL/regex hoặc command template tự xây.
7. **Kiểm tra trong môi trường thử nghiệm bằng lệnh chỉ đọc** trước khi thêm `rm`, `mv`, `Remove-Item` hoặc chuyển hướng ghi đè.
8. **Kiểm tra lỗi và mã thoát:** phân biệt lỗi cú pháp shell với chương trình đã chạy nhưng trả trạng thái thất bại.

Bash có `set -x` để theo dõi các bước shell xử lý câu lệnh, nhưng trace có thể in biến chứa token hoặc mật khẩu. Không bật trace với dữ liệu nhạy cảm mà chưa có biện pháp che giấu thông tin.

## 21. Bài tập và đáp án định hướng

### Bài tập A — In nguyên ký tự

Cần in:

~~~text
$PATH
"*.txt"
It's $5
~~~

Đáp án Bash:

~~~bash
printf '%s\n' '$PATH'
printf '%s\n' '"*.txt"'
printf '%s\n' "It's \$5"
~~~

### Bài tập B — Nội suy một phần

Đặt `name='Lan'`. Hãy in đúng:

~~~text
Lan said: "$HOME"
~~~

Đáp án:

~~~bash
name='Lan'
printf '%s\n' "$name said: \"\$HOME\""
~~~

### Bài tập C — Glob của Bash và find

Tại sao `find ./logs -name *.log` có thể lỗi khi current directory có nhiều file `.log`, trong khi `find ./logs -name '*.log'` truyền đúng mẫu?

**Định hướng:** ở lệnh đầu, Bash có thể mở rộng glob trước khi `find` nhận đối số; ở lệnh sau, `find` tự giải thích pattern.

### Bài tập D — LiteralPath trong PowerShell

File tên thật `report[approved].csv`. `Get-Item -Path 'report[approved].csv'` có nhất thiết nhắm đúng file không?

**Định hướng:** không. Quote kiểm soát PowerShell string; `-Path` vẫn có thể hỗ trợ wildcard. Dùng `-LiteralPath`.

### Bài tập E — Nháy đơn trong hai shell

In `It's $10` theo hai cách:

~~~bash
printf '%s\n' 'It'\''s $10'
~~~

~~~powershell
'It''s $10'
~~~

Giải thích vì sao Bash và PowerShell có quy tắc thoát dấu nháy đơn khác nhau.

### Bài tập F — Here-document nguyên văn

In:

~~~text
$(date)
$HOME/*.log
~~~

Đáp án:

~~~bash
cat <<'LITERAL'
$(date)
$HOME/*.log
LITERAL
~~~

### Bài tập G — Regex hay literal?

`grep -E 'a.*b'` có tìm duy nhất chuỗi literal `a.*b` không?

**Định hướng:** không; `.*` có nghĩa regex. Dùng `grep -F 'a.*b' file.txt`.

### Bài tập H — Tránh injection

Một script lấy pathname từ mạng rồi chạy `eval "cat $filename"`. Vì sao thêm vài dấu nháy thủ công chưa đủ?

**Định hướng:** `eval` parse lại dữ liệu thành lệnh; dữ liệu có thể chứa dấu điều khiển và phép mở rộng được shell thực thi. Truyền một đối số đã quote, kiểm tra phạm vi pathname và loại bỏ việc parse lại.

## 22. Checklist ghi nhớ

- [ ] Tôi đã xác định đúng **Bash/POSIX shell, PowerShell hoặc CMD**?
- [ ] Dấu `$` cần **được mở rộng** hay **giữ nguyên**?
- [ ] Dấu nháy là **cú pháp shell** hay **ký tự dữ liệu cần xuất hiện**?
- [ ] `*`, `?`, `[ ... ]` sẽ được ai hiểu là pattern?
- [ ] Đường dẫn/biến có được truyền thành **một đối số**?
- [ ] Tôi đã kiểm soát parser thứ hai như `find`, `grep` hoặc tham số `-LiteralPath`?
- [ ] Có chỗ nào **parse lại dữ liệu** bằng `eval` hoặc `Invoke-Expression` không?
- [ ] Đã kiểm tra đầu ra, danh sách đối số và mã thoát trước thao tác thay đổi dữ liệu?

**Nguyên tắc:** muốn giữ nguyên dấu đô la, dấu nháy và wildcard, hãy xác định **lớp diễn giải đang hoạt động**. Trong Bash, single quote giữ đoạn literal, double quote giữ ranh giới đối số nhưng cho phép mở rộng, còn backslash escape ký tự cụ thể. Trong PowerShell, single quote giữ literal, backtick dùng để escape trong double quote, và `-LiteralPath` giúp loại bỏ cách hiểu wildcard của nhiều cmdlet. Với dữ liệu từ bên ngoài, hãy truyền như đối số có cấu trúc thay vì ghép lại thành câu lệnh để shell phân tích thêm lần nữa.
