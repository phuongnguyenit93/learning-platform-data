# Here-document và quy tắc mở rộng nội dung

> **Chương:** Luồng và chuyển hướng  
> **Mục tiêu:** Hiểu cách đưa nhiều dòng văn bản vào **standard input (stdin)** của một lệnh bằng *here-document*; biết lúc nào shell mở rộng biến, chạy command substitution hoặc tính biểu thức số học trong phần thân; và giữ nguyên dữ liệu bằng cách quote delimiter. Bài ưu tiên cú pháp **POSIX sh/Bash**, chỉ rõ các tính năng riêng của Bash và đối chiếu với **here-string của PowerShell** để tránh trộn lẫn hai shell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc đúng cấu trúc `command <<DELIMITER`, phần thân nhiều dòng và dòng kết thúc delimiter.
2. Phân biệt **here-document** với đối số dòng lệnh, pipe, file input, **Bash here-string** và **PowerShell here-string**.
3. Dự đoán đầu ra của `<<EOF` so với `<<'EOF'`, kể cả khi nội dung chứa `$NAME`, `$(command)` hoặc `$((expression))`.
4. Giải thích **quote removal** áp dụng cho từ delimiter, trong khi dấu nháy bên trong body có quy tắc khác dấu nháy khi viết lệnh thông thường.
5. Dùng `<<-` để bỏ **tab** đầu dòng, không nhầm với khoảng trắng và không làm sai dòng kết thúc.
6. Phân biệt việc cấp stdin cho lệnh với việc chuyển hướng **stdout/stderr** ra file, giữ đúng thứ tự các toán tử redirection.
7. Viết ví dụ `while IFS= read -r` đọc nhiều dòng; xử lý template cấu hình, dữ liệu JSON và script gửi sang trình thông dịch khác mà không thực thi bất ngờ.
8. Tạo bài lab POSIX sh/Bash và PowerShell với dữ liệu giả, biết cách kiểm tra kết quả mà không đụng vào file thật hoặc tiết lộ bí mật.

**Kiến thức đầu vào:** Biết biến shell, quoting, standard input/output/error và đường dẫn tương đối. Các ví dụ không yêu cầu quyền quản trị. Những mẫu có `exit` cần chạy trong script hoặc subshell như hướng dẫn, không dán lẻ vào terminal tương tác nếu không muốn đóng phiên.

## 2. Here-document là gì và đưa dữ liệu tới đâu?

**Here-document**, thường gọi là *heredoc*, là một dạng **chuyển hướng đầu vào**. Nó cho phép viết nhiều dòng văn bản ngay trong mã shell rồi cấp nội dung đó cho stdin của một lệnh.

~~~sh
cat <<END
Hello
This is a here-document.
END
~~~

Kết quả:

~~~text
Hello
This is a here-document.
~~~

Shell đọc các dòng từ sau `<<END` đến **trước** dòng chỉ có `END`, chuẩn bị nội dung theo quy tắc mở rộng và chuyển chúng vào **file descriptor 0** (stdin) của `cat`. Lệnh `cat` chỉ đọc stdin rồi ghi ra stdout, nên nội dung xuất hiện trên terminal.

~~~text
Mã nguồn shell

cat <<END
Hello                +---------------------+
This is a document.  | Nội dung here-doc   |
END                  +---------------------+
                         |
                         v
               Shell xử lý delimiter
               và expansions của body
                         |
                         v
                stdin (descriptor 0)
                         |
                         v
                       cat
                         |
                         v
                stdout (descriptor 1)
                         |
                         v
                     terminal
~~~

**Điều quan trọng:** Heredoc không mặc định “ghi vào một file”. Nó cấp **đầu vào** cho lệnh. Nếu lệnh ghi file, đó là do **lệnh hoặc một redirection đầu ra khác** thực hiện.

### 2.1. Một cú pháp, hai ngữ cảnh xử lý

| Thành phần | Vai trò |
|---|---|
| `cat` | Lệnh nhận dữ liệu qua stdin. Có thể thay bằng chương trình khác đọc stdin. |
| `<<` | Toán tử redirection bắt đầu here-document. |
| `END` sau `<<` | **Delimiter word**; shell dùng nó để xác định điểm kết thúc. |
| Các dòng giữa hai delimiter | **Body**: dữ liệu sẽ cấp cho stdin, có thể được mở rộng hoặc giữ literal. |
| Dòng `END` cuối | **Terminator**; đánh dấu hết body, không gửi dòng này cho chương trình. |

Tên `END`, `EOF`, `DATA`, `CONFIG` chỉ là quy ước dễ đọc; không phải từ khóa đặc biệt. Bạn có thể chọn một delimiter khác miễn tuân đúng quy tắc cú pháp.

### 2.2. Khác `echo` và `printf` thế nào?

~~~sh
printf '%s\n' 'Line one' 'Line two'
~~~

Lệnh `printf` cũng tạo nhiều dòng, nhưng theo **đối số và format**. Heredoc phù hợp khi có một khối văn bản dài muốn chuyển vào stdin của chương trình khác mà không phải tự ghép một chuỗi dài. Ngược lại, nếu cần in vài giá trị hoặc kiểm soát chính xác định dạng, `printf` thường đơn giản và rõ hơn.

## 3. Cú pháp và dòng kết thúc phải khớp

Cấu trúc cơ bản:

~~~text
COMMAND [ARGUMENTS...] <<WORD
body line 1
body line 2
WORD
~~~

**WORD** là delimiter sau khi shell xử lý quy tắc quote removal dành cho delimiter. Dòng kết thúc phải khớp delimiter đó và chỉ chứa delimiter, không có ký tự thừa.

### 3.1. Không được có khoảng trắng ở cuối dòng kết thúc

~~~sh
cat <<FINISH
Một dòng nội dung.
FINISH
~~~

Khối trên kết thúc đúng. Nhưng nếu dòng cuối thực tế là `FINISH` **cộng thêm một dấu cách ở cuối**, shell không coi đó là dòng kết thúc. Nó có thể tiếp tục đọc thêm mã nguồn và báo cảnh báo/error khi tới cuối file.

Trong Markdown, editor thường khó hiển thị trailing spaces. Khi heredoc dường như “không kết thúc”, hãy bật chức năng hiển thị whitespace hoặc kiểm tra văn bản nguồn.

### 3.2. Chọn delimiter khó trùng với body

Nếu body có một dòng chính xác bằng delimiter, heredoc **kết thúc ở dòng đó**:

~~~sh
cat <<TEXT_END
Line A
Line B
TEXT_END
~~~

Với nội dung cấu hình dài hoặc code của ngôn ngữ khác, nên chọn delimiter có tên riêng như `__CONFIG_SAMPLE_END__` thay vì một từ ngắn dễ xuất hiện tự nhiên. Delimiter phải có dòng mở và dòng đóng tương ứng.

### 3.3. Chỉ quote ở phần khai báo delimiter, không quote dòng đóng

Ví dụ **đúng**:

~~~sh
cat <<'END'
Hello, literal content.
END
~~~

Ở dòng đầu, dấu nháy đơn là **cú pháp của shell**. Sau quote removal, delimiter được so khớp là `END`. Dòng kết thúc phải viết `END`, **không phải** `'END'`.

### 3.4. Delimiter không phải biến nội suy

Đừng xem `<<$name` là cách portable để lấy delimiter động từ biến. Trong POSIX sh, delimiter word trải qua **quote removal**, không được xử lý như phép mở rộng tham số thông thường để chọn marker theo giá trị runtime. Chọn delimiter **tường minh trong mã nguồn**, độc lập dữ liệu gửi vào.

## 4. Hai chế độ trọng tâm: `<<EOF` và `<<'EOF'`

Quy tắc quyết định: **có ký tự nào trong delimiter word được quote hay không?**

- **Delimiter không quote**, ví dụ `<<EOF`: shell thực hiện một số expansions trong body trước khi cấp nội dung cho lệnh.
- **Delimiter có quote**, ví dụ `<<'EOF'`, `<<"EOF"` hoặc `<<\EOF`: nội dung body được giữ **literal** theo quy tắc heredoc, không thực hiện các expansions đó.

### 4.1. Delimiter không quote: nội suy biến và command substitution

~~~sh
name='Lan'
cat <<END
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
END
~~~

Kết quả:

~~~text
Hello, Lan!
The next number is 5.
Generated: from-command
~~~

Trong body của heredoc **không quote**:

1. `$name` được thay bằng giá trị biến `name`.
2. `$((2 + 3))` được tính theo arithmetic expansion.
3. `$(printf 'from-command')` thực hiện **command substitution**; output của lệnh được chèn vào body.

**Cảnh báo:** Command substitution **thực thi lệnh** trong lúc shell chuẩn bị input, ngay cả khi bạn tưởng đây “chỉ là một khối văn bản”. Chỉ dùng heredoc có expansion khi bạn kiểm soát nội dung và thực sự muốn những phép mở rộng này.

### 4.2. Delimiter có quote: giữ nguyên văn bản

~~~sh
name='Lan'
cat <<'END'
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
END
~~~

Kết quả:

~~~text
Hello, $name!
The next number is $((2 + 3)).
Generated: $(printf 'from-command')
~~~

Cả ba biểu thức trông như cú pháp shell vẫn là **văn bản đầu vào** được đưa tới `cat`. Không có command substitution ở lớp shell hiện tại.

### 4.3. Bảng phân biệt nhanh

| Cách mở heredoc | Delimiter so khớp | Body có parameter/command/arithmetic expansion? |
|---|---|---|
| `<<EOF` | `EOF` | **Có.** |
| `<<'EOF'` | `EOF` | **Không.** |
| `<<"EOF"` | `EOF` | **Không.** |
| `<<\EOF` | `EOF` | **Không.** |
| `<<-EOF` | `EOF` sau xử lý tab | **Có**, đồng thời bỏ tab đầu dòng. |
| `<<-'EOF'` | `EOF` sau xử lý tab | **Không**, đồng thời bỏ tab đầu dòng. |

Chỉ cần **một phần delimiter word được quote** thì body thuộc chế độ không expansion. Do đó nên dùng hình thức dễ đọc `<<'EOF'` thay vì cố tạo các cách quote pha trộn.

### 4.4. Quote removal chỉ áp dụng cho delimiter theo cách này

Đừng suy luận rằng dấu nháy **trong body** có tác dụng giống dấu nháy **trong mã nguồn của một đối số**. Với heredoc mở bằng `<<EOF`, body được xử lý theo quy tắc mở rộng của heredoc. Những dấu `'` và `"` xuất hiện trong body **không tự bảo vệ biến** như khi chúng bao một word trên dòng lệnh bình thường.

~~~sh
name='Lan'
cat <<END
Single quotes in body: '$name'
Double quotes in body: "$name"
END
~~~

Kết quả:

~~~text
Single quotes in body: 'Lan'
Double quotes in body: "Lan"
~~~

Dấu nháy xuất hiện trong output là **dữ liệu của body**, còn `$name` vẫn được mở rộng. Muốn in nguyên `$name` trong toàn khối, cách dễ hiểu nhất là **quote delimiter**.

## 5. Quy tắc mở rộng trong body không quote

Khi delimiter không được quote, POSIX sh xử lý body bằng **parameter expansion**, **command substitution** và **arithmetic expansion**. Backslash có quy tắc gần với double quotes ở một số vị trí; những quy tắc này khác với việc shell đọc một dòng lệnh thông thường.

### 5.1. Parameter expansion

~~~sh
project='shell-lab'
cat <<END
Project: $project
Fallback: ${missing_name:-not-provided}
END
~~~

Kết quả (khi `missing_name` chưa đặt hoặc rỗng):

~~~text
Project: shell-lab
Fallback: not-provided
~~~

`${missing_name:-not-provided}` chỉ định giá trị thay thế; cú pháp parameter expansion hoạt động trong heredoc không quote như trong các ngữ cảnh được phép khác. Không nên tin rằng việc có dấu nháy đơn xung quanh một biến **trong body** sẽ tắt expansion.

### 5.2. Command substitution

~~~sh
cat <<END
Date-like label: $(printf 'sample-date')
END
~~~

Kết quả:

~~~text
Date-like label: sample-date
~~~

`$(...)` chạy một lệnh rồi đưa stdout của lệnh vào body. Nếu lệnh bên trong thất bại, mã thoát của toàn bộ lệnh cuối cùng **không nhất thiết phản ánh** lỗi đó; với ví dụ `cat`, cần thiết kế kiểm tra riêng khi giá trị được tạo động có tính bắt buộc.

**Nguyên tắc:** Nếu không cần chạy lệnh để tạo nội dung, dùng `<<'END'`. Nếu cần nội suy kết quả lệnh, tách lệnh tạo dữ liệu và kiểm tra lỗi trước khi tạo heredoc khi việc báo lỗi chính xác quan trọng.

### 5.3. Arithmetic expansion

~~~sh
count=4
cat <<END
Current: $count
Next: $((count + 1))
END
~~~

Kết quả:

~~~text
Current: 4
Next: 5
~~~

Cú pháp số học ở đây là của shell, không phải của chương trình nhận stdin. Với đầu vào số học không tin cậy, hãy kiểm tra loại và phạm vi giá trị trước khi đưa vào biểu thức.

### 5.4. Backslash có thể ngăn một lần expansion

~~~sh
name='Lan'
cat <<END
Expanded: $name
Literal: \$name
Literal command-like text: \$(printf 'not-run')
END
~~~

Kết quả:

~~~text
Expanded: Lan
Literal: $name
Literal command-like text: $(printf 'not-run')
~~~

Backslash trước `$` ngăn phần `$...` tương ứng được shell dùng để mở rộng trong heredoc không quote. Nhưng nếu muốn **nguyên một khối dài** không nội suy, đừng escape từng biến lẻ; `<<'END'` dễ đọc và ít lỗi hơn.

### 5.5. Không có field splitting hoặc pathname expansion như đối số không quote

~~~sh
pattern='*.txt'
phrase='two words'
cat <<END
Pattern: $pattern
Phrase: $phrase
END
~~~

Kết quả:

~~~text
Pattern: *.txt
Phrase: two words
~~~

Những ký tự `*` từ biến không tự được thay bằng danh sách file trong body heredoc, và khoảng trắng của `phrase` không làm tách thành nhiều đối số của `cat`. **Heredoc là một luồng dữ liệu**, không phải danh sách argument do field splitting tạo ra.

Đây không phải giấy phép dùng dữ liệu chưa kiểm tra: ứng dụng **nhận stdin** vẫn có thể diễn giải dấu `*`, khoảng trắng, dấu `;` hoặc cấu trúc khác theo ngữ pháp riêng của ứng dụng.

## 6. `<<-`: bỏ tab đầu dòng, không bỏ khoảng trắng

`<<-` là cú pháp POSIX cho phép **bỏ các ký tự tab đầu dòng** trong body và ở dòng delimiter kết thúc. Nó hữu ích khi muốn thụt đầu các dòng heredoc trong script nhưng gửi nội dung không có các tab thụt đó.

Trong ví dụ sau, các dòng có nhãn `<TAB>` chỉ là ký hiệu minh họa; khi gõ shell thực tế, phải dùng **ký tự tab thật**, không viết các chữ `<TAB>`.

~~~text
cat <<-FINISH
<TAB>first line
<TAB><TAB>second line
<TAB>FINISH
~~~

Với các `<TAB>` được thay bằng tab thật, dữ liệu gửi tới `cat` là:

~~~text
first line
second line
~~~

### 6.1. Ví dụ sử dụng tab thật trong code

~~~sh
cat <<-END
	First line
	Second line
	END
~~~

Đầu ra:

~~~text
First line
Second line
~~~

Các dòng bên trong khối `sh` trên **bắt đầu bằng một ký tự TAB thực**. Nếu editor tự động đổi tab thành spaces, kết quả sẽ khác và dòng kết thúc có thể không được nhận diện.

### 6.2. Dấu cách không được loại bỏ

~~~sh
cat <<-END
  Two leading spaces stay here
END
~~~

Kết quả vẫn bắt đầu bằng **hai dấu cách** trước `Two`. Nếu dòng `END` bị thụt bằng spaces thay vì tabs, shell không nhận ra kết thúc heredoc, vì `<<-` **không** bỏ spaces ở dòng delimiter.

### 6.3. `<<-` và quoted delimiter là hai cơ chế độc lập

~~~sh
name='Lan'
cat <<-'END'
	Literal: $name
	END
~~~

Kết quả:

~~~text
Literal: $name
~~~

`<<-` chỉ thay đổi xử lý tab đầu dòng; `'END'` quyết định **không nội suy** biến. Hai quy tắc này kết hợp được với nhau.

## 7. Here-document, stdin, stdout và stderr

### 7.1. Heredoc cấp stdin, không trực tiếp ghi file

~~~sh
cat <<'DATA'
example content
DATA
~~~

`<<` đưa các dòng vào stdin của `cat`. Bởi `cat` ghi đầu vào ra stdout, chúng xuất hiện ở terminal.

Muốn lưu ra file (khi đích đã được kiểm tra và bạn **chấp nhận** tạo/ghi đè):

~~~sh
cat <<'DATA' > output.txt
example content
DATA
~~~

Ở đây:

- `<<'DATA'` cấp **stdin** cho `cat`.
- `> output.txt` chuyển **stdout** của `cat` vào file.
- `cat` là chương trình đọc stdin và ghi stdout.

**Lưu ý an toàn:** `> output.txt` thường tạo mới hoặc **cắt ngắn/ghi đè file đã có**. Các ví dụ ghi file ở phần lab đều có thư mục mới để tránh đè lên dữ liệu hiện hữu.

### 7.2. Ghi nối với `>>` khác ghi đè với `>`

~~~sh
cat <<'DATA' >> output.txt
another line
DATA
~~~

`>>` mở output theo cách **append**, không giống `>`. Tuy vậy, append không bảo đảm file hợp lệ nếu nội dung cần cấu trúc chặt chẽ như JSON. Cần chọn đúng thao tác của ứng dụng, không chỉ đúng cú pháp redirection.

### 7.3. Stderr không tự nhập chung vào stdout

~~~sh
cat <<'DATA' > output.txt
only standard output is redirected
DATA
~~~

`>` chuyển stdout (file descriptor 1), **không tự chuyển stderr** (file descriptor 2). Nếu lệnh thất bại và in lỗi qua stderr, lỗi có thể vẫn xuất hiện trên terminal; đây là hành vi bình thường của hai luồng tách biệt.

Đừng thêm `2>&1` hoặc `2>/dev/null` theo thói quen chỉ để “làm sạch” màn hình: gộp hoặc bỏ stderr có thể khiến chẩn đoán thất bại khó hơn, hoặc làm lộ thông tin nhạy cảm qua file log không được phân quyền.

### 7.4. Thứ tự redirection có ý nghĩa khi một lệnh có nhiều nguồn stdin

Một lệnh chỉ có một stdin hiện hành cho descriptor 0. Nếu dùng nhiều redirection cùng sửa stdin, quy tắc shell áp dụng chúng theo thứ tự; redirection sau có thể thay thế nguồn stdin của redirection trước.

~~~sh
# Chỉ là minh họa cấu trúc; không khuyến nghị viết phức tạp:
# cat < input.txt <<'DATA'
# this here-document becomes the later stdin source
# DATA
~~~

Trong script thực tế, hãy dùng **một nguồn stdin rõ ràng** cho lệnh hoặc nêu chính xác lý do cần nhiều redirection. Bản thân here-document chỉ là một loại nguồn dữ liệu; nó không tự tạo một “luồng thứ hai” để lệnh đọc song song.

## 8. Đọc here-document bằng `read` và vòng lặp

Không nhất thiết phải đưa heredoc cho `cat`. Bất kỳ chương trình hoặc shell builtin nào đọc stdin phù hợp cũng có thể nhận nội dung.

### 8.1. Xử lý từng dòng, kể cả dòng trống

~~~sh
(
    count=0

    while IFS= read -r line; do
        count=$((count + 1))
        printf 'line %s=<%s>\n' "$count" "$line"
    done <<'DATA'
first line

third line with \backslash and $dollar
DATA

    printf 'total=%s\n' "$count"
)
~~~

Kết quả:

~~~text
line 1=<first line>
line 2=<>
line 3=<third line with \backslash and $dollar>
total=3
~~~

Trong mẫu này:

- `IFS=` ngăn `read` xử lý trắng đầu/cuối theo cách không mong muốn.
- `-r` yêu cầu `read` giữ nguyên backslash của dữ liệu thay vì dùng nó làm escape.
- `<<'DATA'` bảo đảm văn bản `$dollar` và `\backslash` không bị shell mở rộng trong body.
- `while ... done <<'DATA'` đưa stdin trực tiếp cho vòng lặp, **không cần pipeline qua `cat`**.
- `count` được cập nhật trong shell của lab; subshell `(...)` bao ngoài bảo vệ biến của terminal tương tác.

### 8.2. Tại sao không nhất thiết dùng `cat ... | while read`?

Ví dụ:

~~~sh
cat <<'DATA' | while IFS= read -r line; do
    printf 'got=<%s>\n' "$line"
done
example
DATA
~~~

Lệnh này có thể in kết quả đúng, nhưng vòng `while` đang là **một phần của pipeline**. Trong nhiều shell, thành phần pipeline chạy trong môi trường subshell, khiến phép gán biến trong vòng lặp **không còn** ở shell cha sau pipeline. Bash có tùy chọn và cấu hình đặc biệt như `lastpipe` làm tình huống phức tạp hơn.

Khi cần giữ trạng thái sau vòng lặp và dữ liệu đã nằm sẵn trong mã nguồn, mẫu `while ... done <<'DATA'` thường rõ ràng hơn. Khi dữ liệu thực sự đến từ chương trình khác, hãy cân nhắc đường truyền/phạm vi shell thay vì mặc định dùng pipeline mà bỏ qua thay đổi biến.

### 8.3. Điều gì xảy ra với newline?

Here-document là nội dung **theo dòng**: các dòng body được cấp qua stdin, còn dòng delimiter cuối **không** nằm trong body. Trong ví dụ có nhiều dòng, mỗi dòng dữ liệu trước delimiter thường kết thúc bằng newline. Nếu ứng dụng đích đòi hỏi định dạng byte cực kỳ chính xác (không có newline cuối, byte NUL hoặc giao thức nhị phân), here-document văn bản có thể không phù hợp; hãy dùng API/file/bộ tạo dữ liệu thích hợp.

Không nên dùng here-document để truyền dữ liệu nhị phân tùy ý. Khi xác minh byte thật, chọn công cụ kiểm tra theo nền tảng; đừng chỉ nhìn cách terminal xuống dòng rồi suy luận format chính xác.

## 9. Kết hợp heredoc với pipeline và bộ lọc văn bản

Heredoc có thể đứng cùng pipeline:

~~~sh
cat <<'DATA' | grep -F 'ready'
ready: A
waiting: B
ready: C
DATA
~~~

Kết quả:

~~~text
ready: A
ready: C
~~~

Shell cấp heredoc cho stdin của `cat`; `cat` đưa ra stdout; pipeline `|` đưa stdout sang stdin của `grep`. Tùy chọn `-F` yêu cầu `grep` tìm chuỗi literal, không phải regex.

~~~text
HERE-DOC --stdin--> cat --stdout--> PIPE --stdin--> grep --stdout--> terminal
~~~

### 9.1. Khi nào không cần `cat`?

Một công cụ đọc stdin trực tiếp có thể nhận heredoc ở chính lệnh đó:

~~~sh
grep -F 'ready' <<'DATA'
ready: A
waiting: B
ready: C
DATA
~~~

Kết quả vẫn giống ví dụ trước. Cách này tránh một tiến trình `cat` không cần thiết và thường dễ đọc hơn.

### 9.2. Phân biệt stdin của lệnh với đối số

~~~sh
grep -F 'ready' <<'DATA'
ready: A
DATA
~~~

Trong ví dụ này, `'ready'` là **đối số pattern** của `grep`, còn hai dòng heredoc là **dữ liệu stdin**. Heredoc không biến các dòng body thành các đối số dòng lệnh mới. Vì vậy các khoảng trắng trong body không làm tăng số lượng tham số mà `grep` nhận.

## 10. Một nguồn code có thể chứa hai tầng thực thi

### 10.1. Quote delimiter chỉ chặn expansion tại shell cấp heredoc

~~~sh
(
    name='parent-value'
    export name

    sh <<'CHILD_SCRIPT'
name='child-value'
printf 'child: %s\n' "$name"
CHILD_SCRIPT

    printf 'parent: %s\n' "$name"
)
~~~

Kết quả:

~~~text
child: child-value
parent: parent-value
~~~

Ở đây **shell cha** nhìn thấy `<<'CHILD_SCRIPT'` nên không nội suy phần thân khi cấp stdin. Nhưng chương trình nhận stdin lại là **`sh`**, một trình thông dịch shell khác: nó **thực thi nội dung** mình nhận như code, gồm phép gán và `printf`.

**Điểm dễ nhầm:** “Heredoc literal” chỉ nói về **xử lý body ở lớp shell đang tạo heredoc**. Nó **không** bảo đảm chương trình đích sẽ coi toàn bộ nội dung là text vô hại. Nếu đưa heredoc vào `sh`, `python`, trình đọc SQL hoặc trình thông dịch khác, chương trình đích vẫn có ngữ pháp và tác động riêng.

### 10.2. Shell cha và con có trạng thái biến khác nhau

Trong ví dụ trên, `sh` là tiến trình con. Biến `name` ban đầu được export để con có thể nhận từ environment, nhưng con gán thành `child-value`; khi con kết thúc, biến của cha vẫn là `parent-value`.

Nếu thay chương trình đích bằng `cat`, cùng phần thân `name='child-value'` chỉ được in, chứ không được đánh giá thành phép gán. Đây là lý do luôn phải hỏi: **“Heredoc đang đưa stdin cho chương trình nào?”**

### 10.3. Truyền mã tới shell khác không giống truyền văn bản

Trong những cách làm như đưa shell script qua stdin của một shell con hoặc truyền lệnh tới một máy từ xa, có thể có ít nhất **hai parser**: shell cục bộ chuẩn bị body, và interpreter ở nơi nhận phân tích body.

- Dùng delimiter **không quote** có thể khiến biến/command substitution chạy **tại máy cục bộ trước**.
- Dùng delimiter **quote** tránh các expansions đó ở lớp cục bộ, nhưng không ngăn interpreter đích chạy mã.
- Dữ liệu không tin cậy cần được truyền qua tham số, stdin dữ liệu riêng hoặc giao thức có cấu trúc; không nối thẳng vào đoạn code được interpreter đích thực thi.

Không dùng các ví dụ gửi lệnh từ xa để thử trên hệ thống production nếu chưa kiểm tra quyền, đích, mã được gửi và phạm vi tác động.

## 11. Here-document trong cấu hình, JSON và văn bản nhiều dòng

### 11.1. Trường hợp giữ nguyên văn bản cấu hình mẫu

~~~sh
cat <<'CONFIG'
APP_MODE=development
APP_ENDPOINT=https://example.invalid/api
# "$APP_NAME" dưới đây là dữ liệu literal, không nội suy:
APP_NAME=$APP_NAME
CONFIG
~~~

Kết quả chứa đúng chữ `$APP_NAME` vì delimiter được quote. Đây là kiểu phù hợp khi cần tạo **template mẫu** cho người đọc hoặc công cụ khác, không muốn shell tự chèn giá trị của phiên hiện tại.

### 11.2. Trường hợp cố ý nội suy một giá trị

~~~sh
project='demo'
cat <<CONFIG
project_name=$project
generated_count=$((3 + 2))
CONFIG
~~~

Kết quả:

~~~text
project_name=demo
generated_count=5
~~~

Hình thức này thuận tiện cho văn bản cấu hình đơn giản mà bạn kiểm soát. Tuy nhiên phải phân biệt **shell expansion** với **escaping theo định dạng đích**. Nếu `project` chứa newline, dấu nháy hoặc ký tự đặc biệt của định dạng cấu hình, chỉ mở rộng biến có thể tạo ra file không hợp lệ.

### 11.3. JSON cần serializer, không chỉ dấu nháy heredoc

~~~sh
cat <<'JSON'
{"name":"Lan Nguyen","enabled":true}
JSON
~~~

Các dấu nháy kép trong body là **cú pháp JSON** được giữ như dữ liệu gửi qua stdin. Dấu nháy đơn quanh `JSON` chỉ làm shell không mở rộng nội dung.

Nếu cần tạo JSON **động**, không nên ghép:

~~~sh
# Ví dụ thiết kế kém khi giá trị không tin cậy:
# cat <<JSON
# {"name":"$user_supplied_name"}
# JSON
~~~

Giá trị `user_supplied_name` có thể chứa dấu ` " `, backslash, newline hoặc ký tự điều khiển cần escape theo chuẩn JSON. Quoting của shell **không tự tạo JSON hợp lệ**. Hãy dùng serializer JSON của ứng dụng hoặc công cụ tạo JSON có kiểm soát dữ liệu, thay vì tự nối raw string.

### 11.4. SQL, YAML và các ngôn ngữ khác cũng có parser riêng

Dù bạn dùng `<<'SQL'`, nội dung vẫn sẽ được trình đọc SQL xử lý theo ngữ pháp SQL nếu stdin được gửi tới nó. Tương tự, tài liệu YAML cần escaping đúng chuẩn YAML, không chỉ đúng quote của shell.

**Quy tắc hai tầng:** Heredoc giải quyết **cách chuyển văn bản qua stdin**. Cú pháp của JSON/SQL/YAML giải quyết **nội dung của văn bản có hợp lệ và an toàn với chương trình đích hay không**. Không nhầm hai trách nhiệm này.

## 12. Mối nguy từ expansion, log và dữ liệu bí mật

### 12.1. Command substitution trong heredoc không quote thực sự chạy

Một dòng chứa `$(some_command)` trong heredoc `<<END` **không chỉ được in ra**: shell thử thực thi `some_command` rồi chèn stdout của nó. Vì thế:

- Nếu đoạn text được lấy từ tài liệu hoặc template có cú pháp trông như shell, nên dùng `<<'END'` khi muốn giữ nguyên.
- Không đưa code heredoc không rõ nguồn gốc trực tiếp cho shell hoặc chương trình có quyền cao.
- Kiểm tra lệnh nào có thể chạy khi chủ đích dùng expansion, và cách báo lỗi khi lệnh đó thất bại.

### 12.2. Biến có secret có thể bị đưa ra stdout/file

~~~sh
# Không dùng trong log nếu biến có secret thật:
# cat <<END
# token=$API_TOKEN
# END
~~~

Ở ví dụ **không quote**, shell có thể chèn giá trị secret vào stdin, rồi chương trình nhận có thể in hoặc lưu nó. Nếu chạy trong CI, output có thể nằm trong log tập trung. Tắt expansion bằng delimiter quote giúp tránh một loại rò rỉ do shell cục bộ nhưng **không thay thế** thiết kế truyền bí mật phù hợp.

Thay vì in giá trị, có thể chỉ kiểm tra sự hiện diện:

~~~sh
if [ -n "${APP_API_TOKEN-}" ]; then
    printf '%s\n' 'credential=present'
else
    printf '%s\n' 'credential=missing'
fi
~~~

Đây là cách quan sát tối thiểu hơn, và cũng chỉ nên log nếu việc tiết lộ trạng thái có/không là phù hợp. Tránh `set -x` hoặc dump toàn bộ environment ở vùng xử lý bí mật.

### 12.3. Quote delimiter không thay thế kiểm soát quyền đọc/ghi

~~~sh
cat <<'DATA' > output.txt
sample content
DATA
~~~

Việc quote delimiter bảo vệ nội dung khỏi shell expansions; nó **không** ngăn `>` ghi đè file, không xác minh đường dẫn có thuộc workspace đúng, không hạn chế quyền file và không làm nội dung an toàn với ứng dụng khác. Trước khi ghi file thật, kiểm tra đường dẫn, sự tồn tại, quyền và mục đích.

### 12.4. Marker của heredoc thuộc mã nguồn, không được lấy từ dữ liệu tùy ý

Nếu cần xử lý một khối văn bản không rõ nội dung, kể cả khi nó có dòng giống `EOF`, việc cố dựng heredoc động có thể khiến parser nhận nhầm dòng kết thúc. Đối với dữ liệu tùy ý lớn, sử dụng file, stdin, pipe hoặc API truyền dữ liệu phù hợp thay vì tự sinh mã shell chứa delimiter không bảo đảm duy nhất.

## 13. Bash here-string `<<<` không phải here-document

Bash và một số shell khác hỗ trợ **here-string** bằng `<<<`. Đây **không** phải cú pháp bắt buộc của POSIX `/bin/sh`.

~~~bash
value='hello world'
cat <<< "$value"
~~~

Kết quả:

~~~text
hello world
~~~

### 13.1. Khi nào dùng `<<<`?

`<<< WORD` cấp **một chuỗi** (sau khi xử lý expansion phù hợp) vào stdin và thường kèm newline cuối. Nó tiện khi đã có một giá trị ngắn trong biến:

~~~bash
line='ready: done'
grep -F 'ready' <<< "$line"
~~~

Ngược lại, `<<END` dùng một **khối nhiều dòng nằm trong mã nguồn**, với dòng kết thúc riêng. Ví dụ:

~~~bash
grep -F 'ready' <<'END'
ready: A
waiting: B
ready: C
END
~~~

### 13.2. Bảng đối chiếu `<<` với `<<<`

| Đặc điểm | Here-document `<<WORD` | Bash here-string `<<< WORD` |
|---|---|---|
| POSIX sh yêu cầu hỗ trợ? | **Có.** | **Không.** |
| Số dòng nguồn | Một block kết thúc bởi delimiter. | Một biểu thức/word sau `<<<`. |
| Có dòng marker riêng? | Có. | Không. |
| Quy tắc expansion | Phụ thuộc delimiter có quote hay không. | Phụ thuộc cách viết word và các quy tắc here-string của shell. |
| Thích hợp | Văn bản nhiều dòng, template, cấu hình mẫu. | Chuỗi ngắn đã nằm trong biến. |
| Kết quả | Cấp stdin cho lệnh đích. | Cũng cấp stdin cho lệnh đích. |

**Đừng viết `cat <<< "$value"` trong script có shebang `#!/bin/sh` nếu cần portable.** Trên một số hệ thống, `/bin/sh` là dash và không hiểu `<<<`.

## 14. PowerShell here-string là giá trị chuỗi, không phải redirection `<<`

PowerShell có thuật ngữ **here-string** với hai kiểu ký hiệu:

- `@' ... '@`: *literal here-string*, không nội suy biến.
- `@" ... "@`: *expandable here-string*, có thể nội suy biến/biểu thức PowerShell.

Không gọi nhầm hai cú pháp này là `<<EOF` của POSIX shell. **PowerShell here-string tạo ra một giá trị string trong mã**, còn POSIX here-document là **redirection cấp stdin** cho lệnh.

### 14.1. Here-string literal trong PowerShell

~~~powershell
$name = 'Lan'
$message = @'
Hello, $name
{"name":"Lan","active":true}
'@

Write-Output $message
~~~

Kết quả:

~~~text
Hello, $name
{"name":"Lan","active":true}
~~~

`$name` được giữ nguyên vì đây là literal here-string. Dấu nháy kép trong JSON là dữ liệu của string, không phải dấu kết thúc here-string.

### 14.2. Here-string expandable trong PowerShell

~~~powershell
$name = 'Lan'
$message = @"
Hello, $name
Next number: $((2 + 3))
"@

Write-Output $message
~~~

Kết quả:

~~~text
Hello, Lan
Next number: 5
~~~

Trong PowerShell, `$(...)` biểu diễn subexpression bên trong expandable string. Ví dụ trên sử dụng biểu thức `2 + 3`. Đừng suy rằng nó là **command substitution của POSIX shell**: ký hiệu có thể tương tự nhưng ngôn ngữ và phạm vi thực thi khác nhau.

### 14.3. Cú pháp mở và đóng here-string

Trong ví dụ tương thích rộng rãi, dấu mở `@'` hoặc `@"` đứng ở **cuối dòng mở**; dấu đóng `'@` hoặc `"@` đứng trên **dòng riêng**, bắt đầu ở cột đầu. Khi script cần tương thích PowerShell 5.1 và 7+, giữ cách đặt marker như ví dụ, không dựa vào cách thụt marker đóng chỉ được một số phiên bản cho phép.

Một here-string không tự tạo file. Để lưu vào file:

~~~powershell
$text = @'
first line
second line
'@

# Chỉ chạy khi bạn chấp nhận tạo/ghi đè file đích:
# Set-Content -LiteralPath './output.txt' -Value $text
~~~

`Set-Content` là cmdlet thực hiện ghi file. Quy tắc encoding của PowerShell 5.1 và PowerShell 7+ khác nhau; nếu bytes/encoding là yêu cầu của giao thức, hãy chọn encoding tường minh phù hợp với phiên bản đang chạy và kiểm tra đầu ra.

### 14.4. Truyền PowerShell here-string vào công cụ

~~~powershell
$text = @'
ready: A
waiting: B
ready: C
'@

$text | Select-String -SimpleMatch -Pattern 'ready'
~~~

Đây là **PowerShell object pipeline**, khác POSIX file-descriptor redirection. `Select-String` nhận dữ liệu PowerShell theo quy tắc của cmdlet, có thể áp dụng xử lý input khác với một chương trình native đọc byte từ stdin.

### 14.5. So sánh một trang

| Tình huống | POSIX sh/Bash | PowerShell |
|---|---|---|
| Nhiều dòng literal trực tiếp vào stdin | `command <<'END' ... END`. | Tạo `@' ... '@` rồi chuyển cho cmdlet/ứng dụng theo giao diện được hỗ trợ. |
| Muốn nội suy biến trong nhiều dòng | `command <<END ... $name ... END`. | `$text = @" ... $name ... "@`. |
| Muốn giữ nguyên `$name` | Quote delimiter `<<'END'`. | Dùng literal here-string `@' ... '@`. |
| Thụt tab đầu body theo cú pháp shell | POSIX `<<-END`. | Không có ý nghĩa tương đương trực tiếp; whitespace thuộc giá trị string theo quy tắc here-string. |
| Chuỗi ngắn đưa vào stdin | Bash: `command <<< "$text"` (không POSIX). | Dùng cơ chế pipeline hoặc phương thức input của ứng dụng; không copy cú pháp Bash. |

**Nhớ phân biệt:** PowerShell `<<` không phải toán tử here-document POSIX. Nếu dán ví dụ `cat <<EOF` vào PowerShell, parser sẽ không xử lý như Bash. Và ngay cả khi một here-string chứa JSON hoặc script, nội dung vẫn có thể được công cụ nhận phân tích theo ngữ pháp riêng.

## 15. Chọn cách truyền nhiều dòng theo mục tiêu

| Khi cần... | Cách phù hợp | Vì sao |
|---|---|---|
| Gửi một block text literal vào lệnh POSIX đọc stdin | `command <<'END'` | Ngăn parameter/command/arithmetic expansion ở shell cấp input. |
| Tạo văn bản nhiều dòng có nội suy biến shell | `command <<END` | Cho phép expansion được xác định trước. |
| Thụt tab cho dễ đọc mã POSIX | `command <<-'END'` | Loại tab đầu dòng, vẫn giữ body literal. |
| Chuyển một chuỗi ngắn từ biến vào stdin của Bash | `command <<< "$value"` | Dùng here-string riêng của Bash, không cần delimiter nhiều dòng. |
| Đọc từng dòng trong cùng shell | `while IFS= read -r line; do ...; done <<'END'` | Tránh pipeline không cần thiết, giữ state trong ngữ cảnh dự kiến. |
| Truyền kết quả chương trình khác | Pipe, file descriptor hoặc API phù hợp | Heredoc không phải công cụ lý tưởng cho đầu ra động lớn. |
| Tạo JSON động | JSON serializer với giá trị được truyền có cấu trúc | Shell quoting không thay thế JSON escaping. |
| Tạo string nhiều dòng trong PowerShell | Literal `@' ... '@` hoặc expandable `@" ... "@` | Đây là biểu thức PowerShell tạo string, không phải toán tử `<<`. |
| Ghi file | Kiểm tra đường dẫn rồi dùng redirection/cmdlet ghi có chủ đích | Heredoc chỉ chuẩn bị input, không kiểm tra ghi đè hoặc quyền. |
| Dữ liệu chứa bí mật | Cơ chế secret/file/pipe được nền tảng hỗ trợ | Tránh in secret do expansion, trace, log hoặc công cụ đích. |

### 15.1. Không phải lúc nào heredoc cũng là lựa chọn tốt

Heredoc rất tiện cho dữ liệu **tĩnh hoặc mẫu nhỏ được kiểm soát**. Nhưng với dữ liệu người dùng, nội dung nhị phân, JSON động, dữ liệu cần streaming dài hoặc giao thức đòi hỏi byte chính xác, hãy dùng công cụ/định dạng phù hợp hơn.

Nếu phải viết shell script portable, nên kiểm tra bằng `/bin/sh` của môi trường triển khai và tránh cú pháp Bash-only như `<<<`. Nếu chạy trong PowerShell, dùng cú pháp PowerShell thay vì copy heredoc shell sang nguyên văn.

## 16. Lỗi thường gặp và cách chẩn đoán

### 16.1. “Heredoc không kết thúc, shell cứ đợi thêm dòng”

Kiểm tra dòng terminator có **khớp chính xác** delimiter không. Các lỗi phổ biến: viết sai chữ hoa/thường, có dấu cách trước/sau marker, hoặc thụt bằng **spaces** khi nghĩ `<<-` sẽ tự loại bỏ. Bật hiển thị whitespace trong editor; kiểm tra định dạng xuống dòng của file nếu copy từ hệ thống khác.

### 16.2. “Đã viết `'EOF'` nhưng dòng đóng cũng viết `'EOF'`”

Với `<<'EOF'`, quote ở **delimiter word trên dòng mở** chỉ bật chế độ literal; dòng đóng phải viết `EOF`, không có quote. Nếu đóng bằng `'EOF'`, shell tìm một dòng `EOF` nhưng không gặp.

### 16.3. “Đặt dấu nháy đơn quanh `$NAME` trong body mà vẫn bị nội suy”

Nếu mở `<<EOF`, dấu nháy đơn nằm trong body **không** có vai trò giống source single quotes bao một argument. Muốn giữ toàn block literal, dùng `<<'EOF'`. Muốn giữ riêng một dấu dollar trong heredoc không quote, có thể escape như `\$NAME`.

### 16.4. “`$(...)` trong tài liệu mẫu bị thực thi”

Trong `<<EOF`, command substitution được thực hiện. Đổi sang delimiter **quote** nếu chỉ muốn truyền literal text. Nếu đích nhận stdin là shell hoặc trình thông dịch khác, kiểm tra thêm cả **lớp thực thi ở chương trình đích**.

### 16.5. “`<<-` không bỏ khoảng trắng”

Đúng: `<<-` bỏ **tab** đầu dòng, không bỏ spaces. Nếu editor tự động chuyển tab sang spaces, hãy bỏ indent của terminator hoặc dùng marker không thụt. Không thêm thao tác trim tùy tiện vào dữ liệu có thể cần giữ whitespace.

### 16.6. “Lưu file bằng heredoc nhưng file bị ghi đè”

Nguyên nhân thường là `> file`, không phải quoted/unquoted delimiter. `>` có thể cắt ngắn file; `>>` nối thêm. Chọn workspace mới, kiểm tra sự tồn tại của file trước khi chạy script, và dùng cơ chế ghi an toàn thích hợp khi làm việc với dữ liệu có giá trị.

### 16.7. “Nội dung có `*` nhưng heredoc không mở rộng thành danh sách file”

Field splitting và pathname expansion không áp dụng cho body heredoc theo cách chúng có thể áp dụng cho expansion không quote trong đối số dòng lệnh. Khi ứng dụng cần tìm file bằng glob, phải sử dụng cơ chế glob có chủ đích ở một tầng phù hợp.

### 16.8. “JSON tạo từ heredoc không parse được”

Chẩn đoán hai tầng: shell có vô tình nội suy biến hay không, và văn bản sau nội suy có hợp lệ theo JSON không. Với dữ liệu động, dùng serializer; quoted delimiter giữ literal nhưng không tạo JSON escaping cho nội dung người dùng.

### 16.9. “PowerShell báo lỗi ở `<<EOF`”

PowerShell không dùng cú pháp POSIX `<<` như here-document. Dùng here-string `@' ... '@` hoặc `@" ... "@` để tạo giá trị chuỗi, rồi truyền giá trị theo cách mà cmdlet/chương trình đích hỗ trợ.

### 16.10. “Các dòng đọc bằng `read` bị mất backslash hoặc space”

Xem vòng lặp có dùng `IFS= read -r line` hay không. Nếu không dùng `-r`, backslash có thể được coi là escape; nếu không đặt `IFS=`, whitespace đầu/cuối có thể bị xử lý. Cũng cần kiểm tra body heredoc đã được quote để không bị shell expansion trước khi `read` nhận.

### 16.11. “Lệnh con thực thi code dù delimiter đã được quote”

Quoted delimiter chỉ ngăn **shell cấp heredoc** mở rộng body. Nếu lệnh đích là `sh` hoặc trình thông dịch khác, nó vẫn **đọc và chạy** code từ stdin. Hãy phân biệt rõ luồng văn bản với ngữ nghĩa của chương trình nhận.

### 16.12. “Script log lộ biến môi trường”

Nếu heredoc không quote mở rộng `$API_TOKEN`, giá trị có thể được đưa tới stdout, file hoặc log của chương trình nhận. Không in secret để gỡ lỗi, không tin vào masking của CI là biện pháp bảo vệ duy nhất; dùng cơ chế quản lý secret và phương thức truyền được kiểm soát.

## 17. Lab POSIX sh/Bash: mở rộng, literal, file và đọc từng dòng

**Mục tiêu:** so sánh `<<END`, `<<'END'` và `<<-END`, rồi đọc body với `while IFS= read -r`. **Chuẩn bị:** chạy trong POSIX sh/Bash tại thư mục bạn có quyền ghi và **chưa tồn tại** thư mục con `heredoc-lab`. Lab tạo thư mục/tệp mới; toàn bộ khối chạy trong subshell để không thay đổi CWD hoặc biến của terminal cha.

### 17.1. Chạy trọn khối

~~~sh
(
    if [ -e './heredoc-lab' ]; then
        printf '%s\n' 'Lab directory already exists; choose another workspace' >&2
        exit 1
    fi

    mkdir './heredoc-lab' || exit 1
    cd './heredoc-lab' || exit 1

    name='Lan'
    printf '%s\n' '--- expanded ---'
    cat <<EXPANDED
Hello, $name
Sum: $((2 + 3))
Literal variable marker: \$name
EXPANDED

    printf '%s\n' '--- literal ---'
    cat <<'LITERAL'
Hello, $name
Sum: $((2 + 3))
LITERAL

    cat <<'JSON' > './sample.json'
{"name":"Lan","active":true}
JSON
    printf '%s\n' '--- file content ---'
    cat './sample.json'

    printf '%s\n' '--- read lines ---'
    count=0
    while IFS= read -r line; do
        count=$((count + 1))
        printf '%s:<%s>\n' "$count" "$line"
    done <<'LINES'
alpha

gamma
LINES
    printf 'count=%s\n' "$count"

    printf '%s\n' '--- strip leading tab ---'
    cat <<-TABEND
	left
	right
	TABEND
)
~~~

### 17.2. Kết quả dự kiến

~~~text
--- expanded ---
Hello, Lan
Sum: 5
Literal variable marker: $name
--- literal ---
Hello, $name
Sum: $((2 + 3))
--- file content ---
{"name":"Lan","active":true}
--- read lines ---
1:<alpha>
2:<>
3:<gamma>
count=3
--- strip leading tab ---
left
right
~~~

Trong đoạn `<<-TABEND`, cả hai dòng body và dòng terminator đều có **tab thật** ở đầu. Nếu khi copy editor chuyển tab sang spaces, cần điều chỉnh về tab hoặc đặt terminator sát lề trái.

### 17.3. Giải thích từng kết quả

1. `<<EXPANDED` cho shell mở rộng `$name` và tính `$((2 + 3))`.
2. `\$name` trong body không quote trở thành ký tự literal `$name`.
3. `<<'LITERAL'` giữ nguyên cả chuỗi trông giống biến và biểu thức số học.
4. `> './sample.json'` đưa stdout của `cat` vào file trong thư mục lab; dấu nháy kép trong JSON được giữ nguyên.
5. `IFS= read -r` đọc ba dòng, kể cả một dòng trống; biến `count` tăng trong shell của vòng lặp.
6. `<<-TABEND` loại tab đầu dòng, không thay đổi các nội dung còn lại.

### 17.4. Bài tự thay đổi

1. Đổi `<<EXPANDED` thành `<<'EXPANDED'`. Dự đoán `$name` và `$((2 + 3))` có còn được mở rộng không.
2. Thêm dòng `Generated: $(printf 'sample')` trong một heredoc **không quote**. Dự đoán output; sau đó thử lại với delimiter **quote**.
3. Thay một ký tự tab đầu dòng trước `TABEND` bằng **spaces**. Giải thích vì sao terminator có thể không được nhận diện.
4. Thêm một dòng `LITERAL` **ở giữa** body của heredoc có delimiter `LITERAL`. Dự đoán shell sẽ kết thúc heredoc ở đâu; chỉ thực hành sau khi đọc kỹ, vì các dòng tiếp theo có thể bị shell coi là code.
5. Thay `> './sample.json'` bằng `>> './sample.json'` sau khi đã xác minh file lab. Nội dung sẽ được **nối thêm**, và hai object JSON nối nhau có còn là một document JSON hợp lệ không?

**Đáp án gợi ý:** (1) Không; body literal. (2) `sample` với delimiter không quote, nguyên văn `$(printf 'sample')` với delimiter quote. (3) `<<-` chỉ bỏ tab đầu, không bỏ spaces. (4) Heredoc kết thúc tại **dòng đầu tiên** khớp delimiter; phần sau sẽ được shell đọc theo cú pháp lệnh bình thường, không nên chạy tùy tiện. (5) Append không tự tạo JSON hợp lệ; cần format dữ liệu và serializer phù hợp.

## 18. Lab PowerShell: literal và expandable here-string

**Mục tiêu:** xác định dấu nào là syntax của PowerShell, dấu nào là dữ liệu nhiều dòng, và khi nào nội suy `$name` xảy ra. **Chuẩn bị:** mở PowerShell ở một thư mục có quyền ghi, bảo đảm chưa có `heredoc-pwsh-lab`. Lab không cài phần mềm, không đổi policy, không đọc dữ liệu thật.

### 18.1. Script block thực hành

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'heredoc-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'Lab directory already exists; choose another workspace'
    }
    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null

    $name = 'Lan'
    $literal = @'
Hello, $name
Sum: $((2 + 3))
'@
    $expanded = @"
Hello, $name
Sum: $((2 + 3))
"@

    Write-Output '--- literal here-string ---'
    Write-Output $literal
    Write-Output '--- expandable here-string ---'
    Write-Output $expanded

    $file = Join-Path -Path $lab -ChildPath 'message.txt'
    Set-Content -LiteralPath $file -Value $literal -ErrorAction Stop
    Write-Output '--- file content ---'
    Get-Content -LiteralPath $file -ErrorAction Stop
}
~~~

### 18.2. Kết quả dự kiến

~~~text
--- literal here-string ---
Hello, $name
Sum: $((2 + 3))
--- expandable here-string ---
Hello, Lan
Sum: 5
--- file content ---
Hello, $name
Sum: $((2 + 3))
~~~

**Giải thích:** Dạng literal here-string giữ nguyên biểu thức trông như code PowerShell; dạng expandable here-string cho phép nội suy. File `message.txt` được tạo bởi **`Set-Content`**, không phải bởi bản thân here-string. `& { ... }` giúp giới hạn biến mẫu trong scope của script block; file lab vẫn tồn tại để bạn có thể kiểm tra.

**Lưu ý phiên bản:** Quy tắc encoding của `Set-Content` khác giữa Windows PowerShell 5.1 và PowerShell 7+. Nếu chuyển file cho ứng dụng yêu cầu UTF-8/byte cụ thể, hãy chọn encoding phù hợp và kiểm tra, không suy từ việc terminal in chữ đúng.

## 19. Câu hỏi tự kiểm tra

1. Here-document chuyển dữ liệu vào **stdin**, **stdout** hay **stderr** của lệnh?
2. Khác biệt lớn nhất giữa `<<END` và `<<'END'` là gì?
3. Với `<<'END'`, dòng terminator phải viết `END` hay `'END'`?
4. Vì sao dấu nháy đơn quanh `${name}` nằm **trong body** của `<<END` vẫn có thể bị nội suy?
5. Những loại expansion chính nào được áp dụng cho body khi delimiter không quote?
6. Phần thân heredoc có thực hiện pathname expansion và field splitting như một biến không quote trong đối số thông thường không?
7. Vì sao `$(printf 'hello')` có thể chạy lệnh trong body một heredoc không quote?
8. Muốn in nguyên văn `$name` ở một dòng của heredoc không quote, có thể viết gì?
9. `<<-` bỏ ký tự gì ở đầu dòng? Nó có bỏ spaces không?
10. Nếu dòng terminator có dấu cách ở cuối, điều gì có thể xảy ra?
11. Viết `cat <<'DATA' > file.txt` thì toán tử nào cấp stdin, toán tử nào chuyển stdout?
12. Vì sao `> file.txt` có nguy cơ làm mất nội dung cũ?
13. Tại sao `while ... done <<'END'` có thể thuận tiện hơn `cat ... | while read` khi cần cập nhật biến sau vòng lặp?
14. Dùng `sh <<'SCRIPT'` có bảo đảm phần thân không được thực thi không? Vì sao?
15. Bash `<<<` khác POSIX heredoc `<<` như thế nào?
16. PowerShell literal here-string dùng cặp ký hiệu nào?
17. PowerShell expandable here-string có thể nội suy cú pháp `$($count + 1)` không?
18. Quote delimiter có đủ để biến JSON động thành JSON hợp lệ không?
19. Tại sao heredoc chứa `$API_TOKEN` có thể làm lộ secret trong log?
20. Nếu body có một dòng chính xác trùng delimiter ở giữa tài liệu, shell sẽ hiểu gì?

### 19.1. Đáp án ngắn

1. Nó là một dạng chuyển hướng **stdin** (descriptor 0).
2. Delimiter không quote cho phép expansion trong body; delimiter quote giữ body literal ở shell cấp heredoc.
3. `END`, không có quote.
4. Vì dấu nháy **trong body** không tự tắt expansion của heredoc; chỉ quote delimiter hoặc escape phù hợp mới làm vậy.
5. Parameter expansion, command substitution và arithmetic expansion; backslash có quy tắc tương ứng.
6. Không theo kiểu word splitting/pathname expansion của đối số không quote.
7. `$(...)` là command substitution được shell cấp heredoc xử lý trước khi gửi stdin.
8. Chẳng hạn `\$name` trong body không quote, hoặc quote delimiter cho cả block.
9. Các ký tự **tab đầu dòng**, không bỏ spaces.
10. Dòng có thể không khớp terminator, khiến shell tiếp tục đọc và báo lỗi/cảnh báo.
11. `<<'DATA'` cấp stdin; `> file.txt` chuyển stdout vào file.
12. `>` thường tạo/cắt ngắn file đã có; cần kiểm tra đích trước khi chạy.
13. Nó tránh một pipeline mà thành phần vòng lặp có thể chạy trong subshell, làm mất biến ở shell bao ngoài.
14. Không; quote delimiter chỉ chặn expansion ở **shell cha**, còn shell nhận stdin vẫn phân tích và thực thi script.
15. `<<<` của Bash nhận một word/string và không cần delimiter cuối, không thuộc POSIX; `<<` nhận block nhiều dòng.
16. Literal here-string mở bằng chuỗi `@'` và đóng bằng chuỗi `'@`.
17. Có, trong expandable here-string mở bằng chuỗi `@"` và đóng bằng chuỗi `"@`.
18. Không; cần JSON serializer/escaping và validation của định dạng đích.
19. Shell có thể chèn giá trị secret vào stdin rồi chương trình nhận in hoặc lưu vào log; xtrace cũng có rủi ro.
20. Đó là dòng kết thúc heredoc, phần sau có thể được shell đọc thành lệnh khác.

## 20. Checklist trước khi dùng here-document

| Kiểm tra | Cách tự trả lời |
|---|---|
| **Đang ở shell nào?** | POSIX sh/Bash dùng `<<`; PowerShell có here-string literal/expandable khác cú pháp. |
| **Muốn body literal hay được nội suy?** | Literal: `<<'END'`. Nội suy: `<<END` khi đã kiểm soát body. |
| **Delimiter có thể xuất hiện trong body?** | Chọn marker đủ riêng và bảo đảm dòng đóng chỉ chứa marker. |
| **Có ký tự tab/spaces đầu dòng?** | `<<-` chỉ bỏ tab đầu, không bỏ spaces. |
| **Có command substitution ngoài ý muốn?** | Tìm `$(...)`, backtick, `$NAME`; quote delimiter khi muốn giữ text. |
| **Lệnh nhận stdin là gì?** | `cat` in text; `sh` thực thi code; JSON/SQL parser có ngữ pháp riêng. |
| **Có chuyển stdout/stderr ra file không?** | Xem `>`, `>>`, `2>` và tác động ghi đè. |
| **Có đọc từng dòng?** | Ưu tiên `IFS= read -r` khi cần giữ khoảng trắng/backslash. |
| **Có dữ liệu động chứa ký tự đặc biệt?** | Dùng serializer/API thay vì ghép chuỗi thủ công vào JSON/SQL/YAML. |
| **Có secret hoặc dữ liệu thật?** | Không in/xtrace/dump giá trị; thử bằng dữ liệu giả và cấp quyền tối thiểu. |
| **Có phụ thuộc Bash-only?** | `<<<` không phải POSIX `sh`; dùng cú pháp tương thích shell đích. |
| **Cần giữ bytes chính xác?** | Kiểm tra encoding/newline hoặc dùng kênh truyền dữ liệu phù hợp hơn heredoc văn bản. |

**Ghi nhớ cuối bài:** `<<` là **cơ chế cấp nhiều dòng vào stdin** của lệnh. **Delimiter không quote** cho shell mở rộng biến, command substitution và số học trong body; **delimiter có quote** giữ body literal ở lớp shell đó. `<<-` chỉ bỏ tab đầu dòng, không bỏ spaces. Hãy luôn xác định **chương trình nhận stdin**, vì nó có thể tiếp tục phân tích hoặc thực thi nội dung ngay cả khi delimiter đã quote. Phân biệt rõ **mã nguồn → here-document expansion → stdin → cách chương trình đích xử lý** sẽ giúp bạn viết script Bash/PowerShell an toàn, dễ kiểm tra và tránh tác động ngoài ý định.
