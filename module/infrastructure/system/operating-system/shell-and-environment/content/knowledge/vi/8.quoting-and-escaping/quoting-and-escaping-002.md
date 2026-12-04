# Nháy đơn và nháy kép trong shell kiểu POSIX

> **Chương:** Trích dẫn và ký tự
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Trong shell kiểu POSIX, `'$HOME'` và `"$HOME"` mang hai ý nghĩa khác nhau: biểu thức đầu là văn bản chứa ký tự đô la và tên biến, còn biểu thức sau **mở rộng** biến thành giá trị thực tế. Với đường dẫn có khoảng trắng hoặc ký tự `*`, việc đặt dấu nháy còn quyết định dữ liệu được truyền nguyên thành **một đối số** hay có thể bị tách thành nhiều đối số hoặc tên tệp.

**Quoting** không chỉ là cách trình bày chuỗi: nó xác định ranh giới giữa **cú pháp shell** và **dữ liệu**. Bài này tập trung vào quy tắc của POSIX `sh` để ứng dụng an toàn cho đường dẫn, biến môi trường, pipeline, script và các lệnh được gọi từ shell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt nháy đơn (`'...'`), nháy kép (`"..."`), backslash (`\`) và trường hợp không đặt nháy.
2. Dự đoán khi nào `$name`, `$(command)` và `$((expression))` được mở rộng.
3. Nhận biết *field splitting* (tách trường) và *pathname expansion* (glob) khi mở rộng không có nháy.
4. Truyền đúng một đối số chứa khoảng trắng, dấu chấm phẩy, dấu sao, dấu nháy hoặc chuỗi rỗng.
5. Chuyển tiếp danh sách tham số của script bằng `"$@"`.
6. Dùng quoting đúng trong gán biến, đường dẫn, chuyển hướng, command substitution và here-document.
7. Phân biệt cú pháp POSIX `sh` với Bash và PowerShell, đồng thời tránh đánh giá lại dữ liệu không tin cậy như mã lệnh.

## 2. Shell xử lý vùng trích dẫn như thế nào?

Về mặt khái niệm, shell nhận biết cấu trúc lệnh và vùng được quote trước, rồi thực hiện các phép mở rộng phù hợp. Kết quả có thể được tách trường và glob trong những ngữ cảnh cho phép. Cuối cùng, các dấu nháy **đóng vai trò cú pháp** được bỏ đi trước khi chương trình nhận đối số.

```mermaid
flowchart TD
    A["Shell đọc dòng lệnh"] --> B["Nhận biết từ, toán tử, vùng quoted"]
    B --> C["Thực hiện những mở rộng được phép"]
    C --> D["Tách trường và glob khi ngữ cảnh cho phép"]
    D --> E["Bỏ dấu nháy cú pháp; tạo đối số"]
    E --> F["Chạy builtin, function hoặc chương trình"]
```

Sơ đồ chỉ là mô hình học tập; đặc tả POSIX có thêm quy tắc chi tiết cho phép gán biến, redirection và các phép mở rộng khác nhau.

| Cách viết | Ý nghĩa | Kết quả thường gặp |
| --- | --- | --- |
| `'$name'` | Giữ nguyên literal. | Một đối số chứa `$name`. |
| `"$name"` | Mở rộng biến và giữ kết quả thành một đối số thông thường. | Giá trị có dấu cách vẫn là một đối số. |
| `$name` | Mở rộng biến không quote. | Có thể tách trường và glob. |
| `'*.txt'` | Dấu `*` literal. | Chuỗi `*.txt`. |
| `"*.txt"` | Dấu `*` literal. | Chuỗi `*.txt`. |
| `*.txt` | Mẫu tên tệp không quote. | Có thể thành nhiều tên tệp khớp. |
| `''` hoặc `""` | Chuỗi rỗng có quote. | Một đối số rỗng. |

**Nguyên tắc:** Các dấu nháy dùng làm cú pháp thường không được chuyển thành ký tự của đối số. Muốn truyền dấu nháy *thật* trong dữ liệu, bạn cần biểu diễn nó một cách tường minh.

## 3. Nháy đơn: `'...'` giữ nội dung literal

Trong POSIX `sh`, gần như mọi ký tự giữa hai dấu nháy đơn được giữ nguyên. `$` không kích hoạt mở rộng biến, `*` không kích hoạt glob và dấu `;` không phân tách câu lệnh.

```sh
name='Lan'

printf '<%s>\n' '$name'
printf '<%s>\n' '*.log'
printf '<%s>\n' 'a;b|c & d'
```

Kết quả:

```text
<$name>
<*.log>
<a;b|c & d>
```

### 3.1. Backslash bên trong nháy đơn là ký tự thường

```sh
printf '%s\n' 'C:\Tools\bin'
printf '%s\n' 'a\nb'
```

Hai chuỗi được in nguyên vẹn vì `\` trong nháy đơn không escape ký tự tiếp theo. Định dạng `%s` cũng không giải mã các escape trong **dữ liệu**. Nếu chương trình khác hoặc định dạng `%b` của `printf` xử lý escape, đó là quy tắc của **chương trình nhận dữ liệu**, không phải của nháy đơn trong shell.

### 3.2. Không thể đặt trực tiếp dấu `'` trong vùng `'...'`

Ví dụ sau không tạo ra chuỗi như ý định:

```text
'It's ready'
```

Dấu `'` trong `It's` kết thúc vùng nháy đơn. Có thể sử dụng nháy kép hoặc ghép ba phần trích dẫn sát nhau:

```sh
printf '%s\n' "It's ready"
printf '%s\n' 'It'"'"'s ready'
```

Cả hai dòng in `It's ready`. Trong cách thứ hai, các phần `'It'`, `"'"` và `'s ready'` ghép thành **cùng một từ**, không phải ba đối số.

**Khi dùng:** Nháy đơn phù hợp với văn bản literal không cần mở rộng biến hoặc chạy lệnh.

## 4. Nháy kép: `"..."` vẫn cho phép mở rộng

Nháy kép **không** đồng nghĩa với literal hoàn toàn. Những biểu thức như `$var`, `${var}`, `$(command)` và `$((expression))` vẫn hoạt động trong nháy kép. Sự khác biệt chủ yếu là kết quả của biến scalar được bảo vệ khỏi việc tự tách theo khoảng trắng hoặc glob.

```sh
name='Lan Nguyen'
pattern='*.txt'

printf 'Name: <%s>\n' "$name"
printf 'Literal: <%s>\n' '$name'
printf 'Pattern: <%s>\n' "$pattern"
printf 'Command: <%s>\n' "$(printf hello)"
printf 'Arithmetic: <%s>\n' "$((2 + 3))"
```

Kết quả:

```text
Name: <Lan Nguyen>
Literal: <$name>
Pattern: <*.txt>
Command: <hello>
Arithmetic: <5>
```

Với `"$name"`, chương trình nhận **một** đối số `Lan Nguyen`. Nếu dùng `$name` không quote trong ngữ cảnh đối số thông thường, shell có thể tách thành hai đối số `Lan` và `Nguyen`.

### 4.1. Backslash có tác dụng hạn chế trong nháy kép

Trong nháy kép POSIX, backslash có vai trò đặc biệt chủ yếu khi đứng trước `$`, dấu backtick, `"`, `\` hoặc newline. Nó không escape mọi ký tự bất kỳ.

```sh
name='Lan'

printf '%s\n' "Value: $name"
printf '%s\n' "Literal variable: \$name"
printf '%s\n' "He said \"hello\""
printf '%s\n' "Backslash: \\"
printf '%s\n' "a\nb"
```

Kết quả:

```text
Value: Lan
Literal variable: $name
He said "hello"
Backslash: \
a\nb
```

Ở dòng cuối, `\n` không tự trở thành newline khi shell xử lý nháy kép. Trong `printf '%s\n'`, newline đến từ **chuỗi định dạng** `'%s\n'`; dữ liệu `"a\nb"` vẫn giữ cặp ký tự `\` và `n`.

### 4.2. Nháy kép vẫn cho phép command substitution

```sh
printf '<%s>\n' 'Today: $(date)'
printf '<%s>\n' "Today: $(date)"
```

Dòng đầu in nguyên chuỗi `$(date)`. Dòng sau thực thi command substitution và in kết quả từ `date` trên máy đang chạy. Vì vậy nếu không muốn shell thực thi biểu thức, dùng nháy đơn là cách rõ ràng hơn.

## 5. Không quote: field splitting và globbing

Khi biến được mở rộng ở vị trí đối số mà không đặt nháy, kết quả thường có thể trải qua hai bước:

1. **Field splitting:** tách các trường theo `IFS` (*Internal Field Separator*); giá trị mặc định thường chứa dấu cách, tab và newline.
2. **Pathname expansion:** mở rộng các trường còn ký tự mẫu như `*`, `?`, `[...]` thành tên tệp khớp khi có thể.

Thử đếm đối số bằng một function có cú pháp POSIX:

```sh
show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf '<%s>\n' "$item"
    done
}

value='hello world'
show_args "$value"
show_args $value
```

Với `IFS` mặc định, kết quả:

```text
Count=1
<hello world>
Count=2
<hello>
<world>
```

Cú pháp `for item do ... done` duyệt các đối số vị trí của function và hợp lệ trong POSIX `sh`.

### Globbing phụ thuộc nội dung thư mục

```sh
pattern='*.md'
printf '<%s>\n' "$pattern"
printf '<%s>\n' $pattern
```

Dòng đầu in `<*.md>` bất kể thư mục hiện tại có tệp `.md` hay không. Dòng sau có thể in nhiều tên tệp nếu mẫu khớp; nếu không khớp, POSIX shell thường giữ mẫu literal. Kết quả của phần mở rộng không quote **có thể phụ thuộc dữ liệu hệ thống tệp**, không chỉ chuỗi biến.

**Cần phân biệt:** Giá trị biến có dấu `;` hoặc `|` không tự tạo toán tử shell mới sau khi mở rộng:

```sh
value='a;b|c'
printf '<%s>\n' "$value"
```

Đây chỉ là dữ liệu. Nguy cơ thực thi mã lệnh xuất hiện khi script chủ động đưa một chuỗi trở lại trình phân tích cú pháp bằng `eval` hoặc `sh -c` với mã được ghép không an toàn.

## 6. Giá trị rỗng và không có đối số

Nháy đơn rỗng `''` và nháy kép rỗng `""` tạo ra **một đối số rỗng có chủ đích**.

```sh
show_count() {
    printf 'Count=%s\n' "$#"
}

show_count ''
show_count ""
show_count
```

Ba kết quả lần lượt là `1`, `1` và `0`. Số lượng đối số là thông tin quan trọng: nhiều chương trình phân biệt rõ “người dùng đã cung cấp chuỗi rỗng” với “người dùng không cung cấp đối số”.

Khi biến chưa được gán:

```sh
unset optional
show_count "$optional"
show_count $optional
```

Trong POSIX shell ở chế độ thông thường, dòng đầu tạo một đối số rỗng; dòng sau có thể tạo không đối số. Nếu bật `set -u`, việc đọc trực tiếp biến chưa gán có thể gây lỗi. Với biến tùy chọn, có thể dùng `"${optional-}"` để cung cấp chuỗi rỗng thay thế.

## 7. `"$@"`: ngoại lệ quan trọng của nháy kép

`"$@"` mở rộng thành **mỗi tham số vị trí riêng**, giữ nguyên nội dung từng tham số, kể cả tham số rỗng. Đây là công cụ quan trọng nhất khi viết wrapper script.

```sh
set -- 'one two' '' '*.txt'

show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf 'Arg=<%s>\n' "$item"
    done
}

show_args "$@"
```

Kết quả:

```text
Count=3
Arg=<one two>
Arg=<>
Arg=<*.txt>
```

| Cách viết | Điều xảy ra |
| --- | --- |
| `"$@"` | Giữ nguyên từng đối số, không gộp hoặc làm mất đối số rỗng. |
| `$@` không quote | Có thể bị tách trường và glob. |
| `"$*"` | Ghép tất cả thành **một** chuỗi, dùng ký tự đầu của `IFS` làm dấu nối khi phù hợp. |
| `$*` không quote | Có thể tách trường và glob, không bảo toàn ranh giới đối số. |
| `"$1"` | Chỉ tham số đầu tiên, không phải toàn bộ danh sách. |

Mẫu wrapper:

```sh
#!/bin/sh
exec some-command "$@"
```

`some-command` là tên chương trình minh họa. Nếu chạy được, `exec` thay thế tiến trình shell hiện tại bằng chương trình đích và `"$@"` chuyển tiếp danh sách tham số chính xác. Khi không có tham số, `"$@"` mở rộng thành **không đối số**, thay vì một đối số rỗng.

## 8. Ghép các vùng quoted và phân định tên biến

POSIX shell ghép các phần nằm sát nhau thành cùng một từ, kể cả khi chúng được quote theo nhiều cách khác nhau:

```sh
name='Mai'
ext='.txt'

printf '<%s>\n' 'user-'"$name""$ext"
printf '<%s>\n' "prefix-${name}-suffix"
printf '<%s>\n' 'literal $HOME; name='"$name"
```

Kết quả:

```text
<user-Mai.txt>
<prefix-Mai-suffix>
<literal $HOME; name=Mai>
```

Trong ví dụ đầu, `'user-'`, `"$name"` và `"$ext"` không bị tách thành ba đối số vì chúng nằm liền nhau.

Cú pháp `"${name}_server"` giúp shell hiểu tên biến là `name`, rồi ghép `_server`. Nếu viết `"$name_server"`, shell sẽ tìm biến có tên `name_server` thay vì biến `name`.

## 9. Backslash ngoài vùng trích dẫn

Khi không ở trong nháy, backslash có thể bảo vệ ký tự theo sau khỏi cách diễn giải đặc biệt của shell:

```sh
printf '<%s>\n' one\ word
printf '<%s>\n' a\;b
printf '<%s>\n' a\*b
```

Kết quả:

```text
<one word>
<a;b>
<a*b>
```

- `one\ word` chứa một dấu cách thật trong một đối số.
- `a\;b` không tạo hai câu lệnh ngăn bằng dấu `;`.
- `a\*b` không glob; dấu `*` trở thành dữ liệu.

Backslash ngay trước newline có thể nối dòng lệnh:

```sh
printf '%s\n' \
  'hello world'
```

Không có khoảng trắng sau dấu `\` nối dòng, vì backslash phải ở ngay trước newline. Dùng `"$variable"` thường dễ đọc hơn so với cố escape từng ký tự của một biến có nội dung phức tạp.

## 10. Phép gán biến và giá trị mặc định

Một phép gán biến đơn giản trong POSIX shell có quy tắc mở rộng khác với một đối số lệnh thông thường. Ví dụ:

```sh
name='Lan Nguyen'
copy=$name

printf 'Copy=<%s>\n' "$copy"
```

Kết quả là `Copy=<Lan Nguyen>`. Phép gán `copy=$name` không gây field splitting như `some-command $name` trong ngữ cảnh đối số. Dù vậy, viết `copy="$name"` thường thể hiện ý định rõ hơn cho người đọc.

Dùng mở rộng tham số để xử lý giá trị thiếu và rỗng:

```sh
unset mode
printf '<%s>\n' "${mode-development}"
printf '<%s>\n' "${mode:-development}"

mode=''
printf '<%s>\n' "${mode-development}"
printf '<%s>\n' "${mode:-development}"
```

Kết quả:

```text
<development>
<development>
<>
<development>
```

- `${mode-default}` chỉ dùng mặc định khi biến **chưa được gán**.
- `${mode:-default}` dùng mặc định khi biến **chưa gán hoặc rỗng**.
- Nháy kép xung quanh `${...}` bảo vệ giá trị được tạo ra khỏi tách trường và glob.

Hai biểu thức trên không tự gán lại biến; nếu muốn lưu mặc định vào biến, cần dùng phép gán tường minh hoặc toán tử `:=` với biến có thể gán.

## 11. Quoting đường dẫn và chuyển hướng I/O

Khi đường dẫn chứa dấu cách, mở rộng biến trong nháy kép giúp chương trình nhận nguyên tên tệp:

```sh
file='./reports/ket qua thang 12.txt'
printf 'Target=<%s>\n' "$file"
```

Ví dụ an toàn trong một thư mục thực hành:

```sh
mkdir -p './quoting-lab'
output='./quoting-lab/ket qua.txt'

printf 'hello\n' > "$output"
cat "$output"
```

Dấu `>` đứng **ngoài dấu nháy** là toán tử chuyển hướng, còn `"$output"` là dữ liệu tên tệp. Đoạn thực hành có thể ghi đè tệp trùng tên; hãy chỉ chạy trong thư mục thử nghiệm và không dùng tên tệp quan trọng.

Một tên tệp bắt đầu bằng dấu `-` có thể bị chương trình đích hiểu là tùy chọn dù đã quote. Với tệp tên `-report.txt`, có thể truyền đường dẫn có tiền tố thư mục:

```sh
file='./-report.txt'
cat "$file"
```

Một số công cụ hỗ trợ dấu `--` để kết thúc tùy chọn, nhưng không nên giả định mọi tiện ích POSIX đều hỗ trợ đúng cách như nhau.

## 12. Khi nào cố ý để dấu `*` không quote?

Nếu cần **mở rộng danh sách tệp**, ký tự glob phải nằm ngoài vùng quote; phần đường dẫn biến vẫn cần được bảo vệ:

```sh
report_dir='./reports 2026'

for file in "$report_dir"/*.txt
do
    [ -f "$file" ] || continue
    printf 'Found=<%s>\n' "$file"
done
```

Ở đây:

- `"$report_dir"` bảo vệ dấu cách trong tên thư mục.
- Phần `*.txt` không quote vì muốn shell tìm các tệp khớp.
- `"$file"` bảo vệ nguyên tên tệp khi đưa cho lệnh `printf`.
- Nếu không có tệp khớp, biểu thức mẫu có thể được giữ nguyên; phép thử `[ -f "$file" ]` giúp bỏ qua trường hợp đó.

Không dùng `for file in $(ls "$report_dir")` để duyệt tên tệp: output văn bản của `ls` không bảo toàn ranh giới tên tệp chứa khoảng trắng hoặc newline.

## 13. Command substitution trong và ngoài nháy kép

`$(command)` chạy lệnh và thay bằng nội dung stdout, đồng thời loại bỏ các newline ở cuối theo quy tắc của shell.

```sh
show_args() {
    printf 'Count=%s\n' "$#"
    for item do
        printf '<%s>\n' "$item"
    done
}

show_args "$(printf 'one two')"
show_args $(printf 'one two')
```

Với `IFS` mặc định, lần đầu có **một** đối số `one two`; lần sau thường có hai đối số `one` và `two`.

Trong phép gán:

```sh
result="$(printf 'one two\n')"
printf 'Result=<%s>\n' "$result"
```

Kết quả là `Result=<one two>`. Command substitution không phải cơ chế thích hợp để vận chuyển dữ liệu nhị phân hoặc nội dung cần giữ chính xác tất cả newline cuối. POSIX còn hỗ trợ cú pháp thay thế lệnh bằng dấu backtick, nhưng dạng `$(command)` dễ đọc hơn, nhất là khi lồng lệnh.

## 14. Here-document: quote delimiter để bảo toàn nội dung

Here-document gửi nhiều dòng vào stdin. Nếu từ đánh dấu kết thúc **không được quote**, một số phép mở rộng trong phần thân có thể xảy ra:

```sh
name='Lan'

cat <<EOF
Hello $name
Home=$HOME
EOF
```

Nếu quote từ đánh dấu:

```sh
name='Lan'

cat <<'EOF'
Hello $name
Home=$HOME
$(date) is literal
EOF
```

Kết quả literal:

```text
Hello $name
Home=$HOME
$(date) is literal
```

Với `<<'EOF'`, shell không mở rộng `$name` và không thực thi `$(date)` trong phần thân. Dòng `EOF` kết thúc phải đặt đúng theo quy tắc here-document, không có khoảng trắng thừa. Biến thể `<<-` hỗ trợ loại bỏ tab đầu dòng theo quy tắc riêng.

## 15. Quoting và đầu vào không tin cậy

Dấu nháy giúp dữ liệu được truyền thành đối số, nhưng **không tự xác thực tính hợp lệ** của dữ liệu trong mọi chương trình.

```sh
user_text='a;b|c $(date) *.txt'
printf 'Input=<%s>\n' "$user_text"
```

`printf` nhận chuỗi trên như dữ liệu. Dấu `;` hoặc `|` bên trong kết quả mở rộng biến không tự trở thành toán tử shell mới; `$(date)` trong **giá trị biến** cũng không tự được diễn giải thành command substitution ở lần mở rộng đó.

Nguy hiểm là đưa dữ liệu trở lại một lượt phân tích cú pháp mới:

```text
# MÔ HÌNH KHÔNG AN TOÀN — KHÔNG CHẠY
eval "$user_text"
sh -c "some-command $user_text"
```

Nếu phải dùng `sh -c`, tách **mã lệnh cố định, tin cậy** khỏi dữ liệu truyền qua tham số vị trí:

```sh
user_text='a;b|c $(date) *.txt'

sh -c 'printf "Value=<%s>\n" "$1"' sh "$user_text"
```

Đối số `sh` sau chuỗi lệnh đặt `$0` của shell con; `"$user_text"` được truyền nguyên vẹn vào `$1`. Chuỗi code cố định không ghép nội dung người dùng thành cú pháp shell.

Quoting vẫn không bảo vệ khỏi mọi lỗi: tên tệp có thể trỏ đến nơi không được phép, một giá trị có thể là tùy chọn nguy hiểm đối với công cụ đích, hoặc ứng dụng khác có ngôn ngữ diễn giải riêng. Kiểm tra dữ liệu cần được thực hiện theo **hợp đồng của chương trình được gọi**.

## 16. POSIX sh, Bash và PowerShell khác nhau ở đâu?

Bài này sử dụng cú pháp tương thích POSIX `sh`. Bash có nhiều tính năng mở rộng; PowerShell là ngôn ngữ shell khác với quy tắc xử lý đối số và escape riêng.

| Nội dung | POSIX `sh` | Bash | PowerShell |
| --- | --- | --- | --- |
| Nháy đơn | Literal; không thể chứa `'` trực tiếp trong một cặp. | Tương tự với cú pháp thông thường. | Literal string nhưng có cách biểu diễn dấu `'` bằng cách nhân đôi. |
| Nháy kép | Cho phép `$var`, `$(command)`, số học; bảo vệ đa số trường hợp khỏi splitting/glob. | Tương tự ở trường hợp phổ biến; có thêm mở rộng đặc thù. | Chuỗi nội suy nhưng có cú pháp biến và truyền tham số khác. |
| Escape | Backslash `\`. | Backslash, thêm các cú pháp riêng. | Dấu backtick là ký tự escape phổ biến; không dùng backslash như POSIX. |
| `$'...'` kiểu ANSI-C | Không thuộc POSIX `sh`. | Được Bash hỗ trợ. | Không áp dụng như Bash. |
| Kiểm tra điều kiện | `[ ... ]` và `test`. | Có thêm `[[ ... ]]`. | Toán tử như `-eq`, `-like`, điều kiện PowerShell. |
| Danh sách đối số | `"$@"`. | `"$@"`, ngoài ra có mảng Bash. | Dùng mô hình tham số và mảng PowerShell. |

Với script có shebang `#!/bin/sh`, tránh dùng `[[ ... ]]`, mảng Bash, process substitution hoặc `$'...'` nếu cần chạy trên Dash và các shell POSIX khác. Khi chuyển sang PowerShell, không chép nguyên cách escape và tham số của POSIX `sh` rồi cho rằng hành vi sẽ trùng nhau.

## 17. Tình huống thực tế: lọc tệp báo cáo chứa dấu cách

Một script cần đọc các tệp `.txt` trong thư mục `./bao cao thang 12` và tìm chuỗi literal `error;warning`. Đường dẫn thư mục có dấu cách, còn chuỗi tìm có dấu `;` phải được truyền như dữ liệu.

```sh
#!/bin/sh

report_dir='./bao cao thang 12'
needle='error;warning'

if [ ! -d "$report_dir" ]; then
    printf 'Khong tim thay thu muc: %s\n' "$report_dir" >&2
    exit 1
fi

for file in "$report_dir"/*.txt
do
    [ -f "$file" ] || continue

    printf 'Dang kiem tra: %s\n' "$file"
    if grep -F -e "$needle" "$file"; then
        printf 'Co dong khop trong: %s\n' "$file"
    else
        printf 'Khong co dong khop hoac khong doc duoc: %s\n' "$file" >&2
    fi
done
```

Giải thích:

- `"$report_dir"/*.txt` bảo vệ đường dẫn thư mục nhưng **cố ý** để glob hoạt động.
- `"$file"` giữ tên tệp được chọn thành một đối số.
- `grep -F` tìm chuỗi cố định thay vì biểu thức chính quy.
- `-e "$needle"` truyền mẫu tìm như dữ liệu kể cả khi giá trị bắt đầu bằng `-`.
- `>&2` gửi thông báo lỗi sang stderr; mã thoát cần được xử lý nếu muốn phân biệt không có kết quả với lỗi đọc.

Trong thực tế, `grep` trả mã thoát `1` nếu không có kết quả khớp và giá trị lớn hơn `1` khi xảy ra lỗi; ví dụ trên gộp hai tình huống vào một thông báo đơn giản.

| Cách viết dễ lỗi | Vấn đề | Cách sửa |
| --- | --- | --- |
| `for file in $report_dir/*.txt` | Biến thư mục có dấu cách có thể bị tách. | `for file in "$report_dir"/*.txt` |
| `grep $needle $file` | Chuỗi và tên tệp có thể bị tách hoặc glob. | `grep -F -e "$needle" "$file"` |
| `printf $file` | Dữ liệu có thể bị coi là format và bị tách trường. | `printf '%s\n' "$file"` |
| `for file in $(ls "$report_dir")` | Mất ranh giới tên tệp có khoảng trắng/newline. | Dùng glob hoặc cơ chế duyệt tên tệp phù hợp. |
| `eval "$user_text"` | Đánh giá lại dữ liệu thành mã lệnh. | Gọi công cụ trực tiếp với đối số được quote. |

## 18. Bài tập tự kiểm tra

### Bài 1 — Nháy đơn và nháy kép

```sh
x='hello world'
printf '<%s>\n' '$x'
printf '<%s>\n' "$x"
```

**Hỏi:** Hai kết quả là gì?

**Đáp án gợi ý:** `<$x>` rồi `<hello world>`. Nháy đơn giữ literal, nháy kép cho phép mở rộng biến nhưng giữ dấu cách trong một đối số.

### Bài 2 — Đối số rỗng

```sh
set -- 'one two' '' '*.txt'
printf '%s\n' "$#"
```

**Hỏi:** Có bao nhiêu đối số? Muốn chuyển tiếp nguyên vẹn chúng thì dùng cú pháp nào?

**Đáp án gợi ý:** Có ba đối số; dùng `some_function "$@"` hoặc `some-command "$@"`. Không dùng `"$*"` vì nó gộp cả danh sách thành một chuỗi.

### Bài 3 — Glob hay literal?

```sh
pattern='*.md'
printf '<%s>\n' "$pattern"
printf '<%s>\n' $pattern
```

**Hỏi:** Câu nào luôn in literal `<*.md>` trong tình huống thông thường?

**Đáp án gợi ý:** Câu dùng `"$pattern"`. Câu không quote có thể mở rộng tên các tệp `.md` hiện có.

### Bài 4 — Ghép biến với hậu tố

**Hỏi:** Với `name='api'`, làm sao tạo đối số duy nhất `app-api.conf`?

**Đáp án gợi ý:**

```sh
name='api'
printf '%s\n' "app-${name}.conf"
```

### Bài 5 — Dấu nháy đơn trong dữ liệu

**Hỏi:** Làm sao in `It's ready` với POSIX `sh`?

**Đáp án gợi ý:**

```sh
printf '%s\n' "It's ready"
printf '%s\n' 'It'"'"'s ready'
```

### Bài 6 — Here-document literal

**Hỏi:** Làm sao gửi nguyên văn `$HOME` và `$(date)` vào `cat`?

**Đáp án gợi ý:**

```sh
cat <<'EOF'
$HOME
$(date)
EOF
```

### Bài 7 — Dữ liệu hay mã lệnh?

**Hỏi:** Vì sao `eval "$user_input"` không tương đương `printf '%s\n' "$user_input"`, dù cả hai đều có nháy kép?

**Đáp án gợi ý:** `printf` nhận dữ liệu làm đối số; `eval` phân tích lại nội dung chuỗi thành cú pháp shell có thể thực thi. Dữ liệu không tin cậy không nên được đưa vào `eval`.

## 19. Ghi nhớ

- **`'...'`** giữ nguyên ký tự literal; **`"..."`** cho phép một số phép mở rộng nhưng bảo vệ ranh giới của đối số thông thường.
- Mở rộng biến **không quote** có thể dẫn tới field splitting và globbing; đây là nguyên nhân phổ biến của lỗi với tên tệp chứa dấu cách hoặc `*`.
- **`"$@"`** là cách POSIX để chuyển tiếp toàn bộ đối số mà không mất ranh giới; `"$*"` lại ghép chúng thành một chuỗi.
- **Quote dữ liệu**, nhưng giữ glob **không quote** nếu bạn thực sự muốn khớp tên tệp; dùng `printf '%s\n' "$data"` để in dữ liệu một cách rõ ràng.
- Không dùng `eval` hay ghép chuỗi cho `sh -c` từ đầu vào không tin cậy. Cần phân biệt POSIX `sh`, cú pháp riêng của Bash và PowerShell.

Khi viết script sử dụng đường dẫn, biến môi trường, pipeline, redirection và mã thoát, hãy luôn hỏi: **Phần nào của câu lệnh là cú pháp cần shell thực thi, phần nào là dữ liệu cần bảo toàn?** Chọn dấu nháy và escape dựa trên câu trả lời đó giúp lệnh chính xác và an toàn hơn.
