# CRLF, LF và dữ liệu qua pipeline

## 1. Vì sao một dòng nhìn giống nhau nhưng đi qua pipeline lại xử lý khác?

Hãy tưởng tượng bạn có hai file văn bản đều hiển thị:

~~~text
alpha
beta
~~~

Một file được tạo trên Linux với **LF**, file kia được tạo bởi một ứng dụng Windows với **CRLF**. Khi mở trong editor, chúng có thể trông giống hệt. Nhưng trong file thực, các byte khác nhau:

~~~text
LF:
61 6C 70 68 61 0A 62 65 74 61 0A
 a  l  p  h  a LF  b  e  t  a LF

CRLF:
61 6C 70 68 61 0D 0A 62 65 74 61 0D 0A
 a  l  p  h  a CR LF  b  e  t  a CR LF
~~~

Nếu một chương trình đọc từng dòng chỉ bỏ byte <code>0A</code> nhưng không bỏ <code>0D</code>, dòng đầu từ file CRLF có thể trở thành chuỗi **<code>alpha\r</code>**, không phải <code>alpha</code>. Sau đó:

- So sánh với chuỗi <code>alpha</code> có thể thất bại.
- Một biến đường dẫn có thể chứa ký tự CR vô hình.
- Một regex neo cuối dòng có thể không match như dự kiến.
- Một báo cáo CSV có thể có dòng thừa hoặc giá trị chứa CR, tùy thư viện.
- Một script Bash dùng CRLF có thể không chạy được vì dấu CR nằm trong dòng shebang.

Đặc biệt, **pipeline không nhất thiết “tự sửa” newline**. Khi hai chương trình native nối qua pipe ở Unix, pipe vận chuyển **byte**; nhưng khi lệnh hoặc shell có lớp **đọc dòng, decode text hoặc re-encode**, dữ liệu có thể thay đổi. Không có câu trả lời chung “pipe luôn giữ CRLF” hoặc “pipe luôn đổi CRLF thành LF” mà không biết *ai* đọc, xử lý, ghi và ở runtime nào.

Bài này thuộc chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module nhằm làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và tự động hóa an toàn, dễ kiểm tra; đồng thời phân biệt Bash với PowerShell. Trong phạm vi đó, bài **“CRLF, LF và dữ liệu qua pipeline”** giải thích cách **ký tự kết thúc dòng**, **byte encoding** và **luồng giữa các tiến trình** tương tác trong script và công cụ dòng lệnh.

**Mục tiêu học tập:**

1. Phân biệt CR (<code>0D</code>), LF (<code>0A</code>), CRLF (<code>0D 0A</code>) và dòng cuối không có terminator.
2. Hiểu EOL (end of line) và encoding là **hai chiều độc lập**.
3. Phân biệt pipe native vận chuyển byte với lớp xử lý text/object của shell và ứng dụng.
4. Quan sát đúng byte bằng <code>od</code>, <code>xxd</code>, <code>Format-Hex</code> hoặc API đọc byte.
5. Xử lý CRLF an toàn trong Bash, CMD, PowerShell và khi dùng các công cụ đọc theo dòng.
6. Tránh đổi newline ngoài ý muốn khi đọc/ghi CSV, JSON, log hoặc dữ liệu ký số/hash.
7. Cấu hình Git và CI để tránh script LF bị checkout thành CRLF, hoặc diff liên tục đổi EOL.
8. Chẩn đoán từng lớp của pipeline và thiết kế chuyển đổi có kiểm soát, tránh làm hỏng dữ liệu nhị phân.

## 2. CR, LF và CRLF là gì?

| Ký tự điều khiển | Tên | Unicode code point | Byte trong UTF-8/ASCII | Escape thường gặp |
| --- | --- | --- | --- | --- |
| CR | Carriage Return | U+000D | <code>0D</code> | <code>\r</code> |
| LF | Line Feed | U+000A | <code>0A</code> | <code>\n</code> |
| CRLF | CR theo sau LF | U+000D U+000A | <code>0D 0A</code> | <code>\r\n</code> |

Lịch sử CR và LF gắn với cơ chế điều khiển giấy/băng chữ và terminal, nhưng khi xử lý file hiện đại, điều quan trọng là **quy ước kết thúc dòng của format và phần mềm**:

- Trên nhiều hệ Unix/Linux, file text thường dùng **LF**.
- Trên Windows, nhiều công cụ và chuẩn lưu trữ thường dùng **CRLF**.
- Không phải **mọi** file trên Windows đều là CRLF và không phải **mọi** file trên Linux đều là LF. IDE, Git, runtime và định dạng file có thể chủ động chọn EOL khác.
- Một số dữ liệu cũ có thể dùng CR đơn lẻ; các giao thức riêng có thể quy định EOL bắt buộc.

### 2.1. “Có hai dòng” khác “có đúng hai ký tự LF”

Xét ba chuỗi:

~~~text
A: "red\nblue\n"
B: "red\nblue"
C: "red\nblue\n\n"
~~~

- **A** có hai đoạn text và kết thúc bằng LF.
- **B** có hai đoạn text nhưng **không có terminator ở cuối file**.
- **C** có thêm một **dòng trống kết thúc bằng LF**.

Nhiều lệnh hiển thị trông gần giống nhau, nhưng <code>wc -l</code> trên Unix thường **đếm byte LF**, không đếm khái niệm “số dòng hiển thị” theo suy luận của người đọc. Vì vậy A có 2 LF, B có 1 LF, C có 3 LF. Với CRLF, mỗi terminator chứa **một LF**, nên <code>wc -l</code> thường cho cùng số đếm với bản LF tương đương.

### 2.2. CR đơn lẻ có thể là dữ liệu hiển thị, không phải EOL

Trong một terminal hoặc progress display, CR có thể được dùng để **đưa con trỏ về đầu dòng** và ghi đè nội dung hiển thị:

~~~text
Progress 10%\rProgress 20%\rProgress 100%\n
~~~

Một log capture có thể giữ các byte CR này. Nếu bạn thay **mọi** CR bằng LF, progress output có thể biến thành nhiều dòng khác nhau, không phản ánh cấu trúc gốc. Nếu bạn xóa **mọi** CR, có thể làm thay đổi dữ liệu không được thiết kế theo CRLF.

**Quy tắc:** chỉ chuyển đổi newline khi biết CR đang đóng vai trò **terminator**, không phải một phần nội dung của định dạng hoặc giao thức.

## 3. Encoding và newline là hai tầng khác nhau

Newline quy định cách **phân chia dòng**; encoding quy định cách **ký tự được biến thành byte**. Cả hai cùng ảnh hưởng file nhưng không phải cùng một tính chất.

Ví dụ ký tự <code>A</code>, <code>CR</code> và <code>LF</code>:

| Encoding/biểu diễn | Chuỗi “A” rồi CRLF thường được lưu ra sao |
| --- | --- |
| UTF-8 không BOM | <code>41 0D 0A</code> |
| UTF-8 có BOM | <code>EF BB BF 41 0D 0A</code> |
| UTF-16 little-endian có BOM | <code>FF FE 41 00 0D 00 0A 00</code> |
| UTF-16 big-endian có BOM | <code>FE FF 00 41 00 0D 00 0A</code> |

Đó là lý do **tìm byte <code>0D 0A</code> trong một file không luôn đủ để suy tất cả ranh giới dòng**. Với UTF-16LE, các code unit xuất hiện dưới dạng <code>0D 00 0A 00</code>. Một công cụ giả định đầu vào là UTF-8 có thể phân tích sai UTF-16 hoặc thấy ký tự NUL xen giữa.

### 3.1. Một file UTF-8 có thể dùng CRLF hoặc LF

Hai file có nội dung tiếng Việt giống nhau vẫn có thể cùng encoding UTF-8 nhưng khác newline:

~~~text
UTF-8 + LF:   các byte mã hóa ký tự ... 0A
UTF-8 + CRLF: các byte mã hóa ký tự ... 0D 0A
~~~

Không gọi CRLF là một “bảng mã” và cũng không gọi UTF-8 là “loại xuống dòng”. Khi debugging, xác định **độc lập**:

1. Encoding: UTF-8, UTF-16LE, code page khác?
2. EOL: LF, CRLF, CR đơn, hỗn hợp?
3. BOM: có hay không?
4. Có newline ở cuối file không?
5. Lệnh đọc/ghi text có chuyển đổi gì không?

### 3.2. File có BOM khác file không có BOM

BOM là các byte đánh dấu encoding ở đầu file trong một số trường hợp. BOM UTF-8 là <code>EF BB BF</code>; nó không phải CR hay LF.

Một số parser tự xử lý BOM, số khác xem nó như ký tự U+FEFF nằm ở đầu dòng đầu tiên. Vì vậy, ngay cả sau khi xử lý CRLF đúng, một header CSV hoặc shebang vẫn có thể không hợp lệ nếu file chứa BOM không được runtime hỗ trợ.

**Đừng giải thích mọi lỗi dòng đầu tiên bằng CRLF.** Kiểm tra cả BOM và encoding.

### 3.3. Chuỗi ký tự và byte không tương đương

Trong chương trình, một string có thể chứa ký tự <code>\n</code> duy nhất, nhưng khi ghi text file, thư viện có thể:

- Giữ LF nguyên dạng.
- Dịch LF thành CRLF theo chế độ text của runtime/platform.
- Ghi UTF-8 hoặc UTF-16 tùy encoding đang chọn.
- Thêm BOM hoặc không.
- Tự thêm terminator cuối file khi gọi hàm “write line”.

Không suy rằng nội dung string trong debugger chính là dãy byte trên đĩa. Muốn chắc chắn, **đọc file lại dưới dạng byte**.

## 4. Đường đi của dữ liệu: byte, decode, xử lý dòng, encode

Pipeline thực tế có thể có nhiều tầng:

~~~mermaid
flowchart LR
    A["File/producer có byte CRLF"] --> B["Đọc bytes"]
    B --> C{"Ứng dụng xử lý kiểu gì?"}
    C -->|Giữ bytes| D["Ghi byte không đổi"]
    C -->|Decode thành text| E["Text/string trong runtime"]
    E --> F{"Có tách dòng hoặc chuẩn hóa EOL?"}
    F -->|Không| G["Encode lại với cấu hình đã chọn"]
    F -->|Có| H["Tạo nội dung mới / EOL mới"]
    H --> G
    D --> I["stdout/file/pipe"]
    G --> I
~~~

Điều quan trọng: **pipe là phương tiện chuyên chở**, còn **chương trình đầu vào/đầu ra có quyền tạo dữ liệu mới**. Một lệnh pipe đơn thuần không “chữa” CRLF, nhưng nếu producer hoặc consumer làm việc theo dòng, chúng có thể **bỏ CR, thêm LF, chuẩn hóa Unicode hoặc đổi encoding**.

### 4.1. Native pipe trên Unix thường vận chuyển raw bytes

Với các chương trình native nối qua <code>|</code> trong Bash/Unix:

~~~bash
producer | consumer
~~~

Hệ điều hành cung cấp byte stream giữa stdout của producer và stdin của consumer. **Không có cấu trúc record/dòng tự nhiên ở tầng pipe**: một lệnh <code>write</code> có thể bị đọc thành nhiều chunk; ranh giới một lần ghi không mặc định tương ứng một lần đọc.

Nếu bytes thay đổi, hãy kiểm tra:

- Producer có in CRLF hay LF?
- Shell có gọi một **builtin** hoặc đường output nào biến đổi text không?
- Consumer có dùng line reader hoặc text-mode API không?
- Có một công cụ trung gian như <code>tr</code>, <code>awk</code>, <code>sed</code>, <code>iconv</code> không?
- Đầu ra cuối được ghi với chế độ text hay binary?

### 4.2. stdout, stderr và stdin có thể khác nhau

Một chương trình có thể ghi **stdout** bằng LF cho dữ liệu máy đọc nhưng ghi **stderr** bằng CR cho progress display. Trong một pipeline Unix thông thường:

~~~bash
producer | consumer
~~~

chỉ **stdout** của producer được nối đến stdin của consumer. Stderr vẫn có đường đi riêng, trừ khi bạn redirect nó.

~~~bash
producer 2>&1 | consumer
~~~

Câu này có thể trộn thông báo lỗi/progress (kèm CR) vào dữ liệu cần parse. Khi debugging newline, hãy kiểm tra **stream** trước khi chọn lệnh chuyển đổi, không chỉ kiểm tra file log tổng hợp.

### 4.3. Không có “một lần đọc = một dòng”

Một consumer có thể nhận chunk kết thúc giữa <code>0D</code> và <code>0A</code>. Ví dụ byte CR tới ở lần đọc thứ nhất, LF tới ở lần đọc thứ hai. Nếu chương trình tự parse protocol, nó phải nhớ trạng thái giữa các lần đọc; không được giả định CRLF luôn đến trong cùng một buffer.

Với stream network, named pipe hoặc pipe giữa process, điều này cũng quan trọng. Dùng library đọc dòng đáng tin khi xử lý text; nếu viết parser riêng, phải quản lý các terminator có thể bị chia qua nhiều chunk.

## 5. Quan sát byte thay vì suy từ editor

### 5.1. Tạo hai file nhỏ trên Bash/Linux/macOS

Chỉ thực hành trong một thư mục thử nghiệm do bạn sở hữu:

~~~bash
lab_dir=$(mktemp -d) || exit 1
printf 'alpha\nbeta\n'   > "$lab_dir/lf.txt"
printf 'alpha\r\nbeta\r\n' > "$lab_dir/crlf.txt"

printf 'LF bytes:\n'
od -An -tx1 "$lab_dir/lf.txt"

printf 'CRLF bytes:\n'
od -An -tx1 "$lab_dir/crlf.txt"
~~~

Bạn thường thấy:

~~~text
LF:
 61 6c 70 68 61 0a 62 65 74 61 0a

CRLF:
 61 6c 70 68 61 0d 0a 62 65 74 61 0d 0a
~~~

<code>printf</code> ở đây chủ động tạo byte ASCII chứa CR/LF. <code>od</code> hiển thị hex, không cố “vẽ lại” văn bản. Đường dẫn <code>lab_dir</code> là thư mục riêng tạo bằng <code>mktemp -d</code> nên không cần chạm file của project.

### 5.2. Dùng xxd nếu công cụ đã cài

~~~bash
xxd -g1 "$lab_dir/crlf.txt"
~~~

<code>xxd</code> thường hiển thị offset, các byte hex và ASCII; không phải máy Unix nào cũng có sẵn. Nếu không có <code>xxd</code>, <code>od</code> thường là lựa chọn thuận tiện.

### 5.3. Quan sát trực tiếp trên Windows PowerShell

~~~powershell
# Chỉ đọc file đã được bạn tạo/kiểm soát.
Format-Hex -Path 'C:\Temp\example.txt'
~~~

<code>Format-Hex</code> giúp xem byte thực tế của file, không phụ thuộc editor hiển thị EOL. Với dữ liệu nhạy cảm, **không xuất nguyên hex dump** lên log dùng chung: hex vẫn lộ nội dung của file.

Nếu cần xác minh qua .NET API:

~~~powershell
$bytes = [System.IO.File]::ReadAllBytes('C:\Temp\example.txt')
[BitConverter]::ToString($bytes)
~~~

Lệnh trên đọc **toàn file vào memory**. Với file lớn, ưu tiên streaming/hex tool thay vì nạp tất cả bytes để debug.

## 6. Những câu lệnh dễ đánh lừa mắt người

~~~bash
cat "$lab_dir/lf.txt"
cat "$lab_dir/crlf.txt"
~~~

Hai lệnh có thể trông gần giống nhau trong terminal. CR có thể đưa con trỏ về đầu dòng; editor cũng có thể tự chọn cách hiển thị.

### 6.1. cat -v cho dấu ^M nhưng không phải hex dump

Trên nhiều Unix implementations:

~~~bash
cat -v "$lab_dir/crlf.txt"
~~~

bạn có thể thấy:

~~~text
alpha^M
beta^M
~~~

Chuỗi <code>^M</code> là cách trình bày **ký tự CR** của <code>cat -v</code>, không phải hai ký tự literal <code>^</code> và <code>M</code> đã được lưu trong file. Hành vi của <code>cat</code> flags có thể khác theo platform; với ca khó, dùng <code>od</code> hoặc byte reader để kết luận.

### 6.2. grep, sort, uniq và wc có thể đọc “dòng” khác bạn tưởng

Một số công cụ Unix tách dòng theo LF nhưng **giữ CR** ở cuối phần text của mỗi dòng CRLF:

- <code>grep</code> match chuỗi <code>alpha</code> có thể vẫn thành công vì substring match.
- Regex <code>^alpha$</code> có thể **không match** dòng <code>alpha\r</code> như mong đợi, nếu matcher thấy CR là ký tự cuối trước LF.
- <code>sort</code>/<code>uniq</code> có thể coi <code>alpha</code> và <code>alpha\r</code> là hai giá trị khác nhau.
- <code>wc -l</code> thường đếm LF, do đó không báo cho bạn biết CRLF hay LF.

Đừng dùng mỗi <code>wc -l</code> để kết luận EOL của file, và đừng dùng chỉ kết quả “grep có tìm thấy không” để kết luận file đã được chuẩn hóa.

### 6.3. Terminal wrapping không phải newline

Một terminal có thể **tự xuống hàng hiển thị** khi dòng quá dài, ngay cả khi byte stream không chứa LF. Ngược lại, một dòng có CR có thể được vẽ lại trên cùng một hàng.

Cần phân biệt **visual line** của terminal với **line terminator** trong byte stream. Khi bất đồng, dùng dump byte để làm cơ sở.

## 7. Bash read: vì sao biến còn dấu CR dù đã “đọc một dòng”?

Trong Bash, cách đọc từng dòng thường gặp là:

~~~bash
while IFS= read -r line; do
    printf 'Read: <%s>\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Ở mức khái niệm, builtin <code>read</code> chờ LF (<code>\n</code>) làm delimiter trong tình huống mặc định. Nó **bỏ LF dùng làm delimiter**, nhưng **không tự xóa CR đứng ngay trước LF**. Với file CRLF, biến <code>line</code> có thể chứa <code>alpha\r</code> và <code>beta\r</code>.

### 7.1. Vì sao IFS= và -r đều quan trọng?

~~~bash
IFS= read -r line
~~~

- <code>IFS=</code> trước <code>read</code> giúp giữ khoảng trắng đầu/cuối dòng thay vì để cơ chế tách từ của <code>read</code> chỉnh nó.
- <code>-r</code> ngăn <code>read</code> diễn giải dấu backslash như escape theo hành vi mặc định.
- Cả hai **không phải** tùy chọn “tự chuyển CRLF thành LF”.

Một đoạn <code>while read line</code> thiếu <code>IFS=</code>/<code>-r</code> có thể làm bạn xử lý sai cả whitespace và backslash, khiến lỗi CRLF bị che bởi các thay đổi text khác.

### 7.2. Nhìn CR bằng cách in biểu diễn có escape

~~~bash
while IFS= read -r line; do
    printf 'Raw Bash value: %q\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Bash <code>printf '%q'</code> có thể hiển thị chuỗi theo dạng thích hợp để dùng lại làm shell input, ví dụ:

~~~text
Raw Bash value: $'alpha\r'
Raw Bash value: $'beta\r'
~~~

Hình thức escape cụ thể có thể phụ thuộc phiên bản Bash và nội dung chuỗi. Đây là **hiển thị giá trị biến**, không phải hex dump file gốc; khi cần chứng minh raw bytes, dùng <code>od</code> trên file hoặc dữ liệu stdout ban đầu.

### 7.3. Chỉ bỏ một CR ở cuối nếu đó là quy ước file

Nếu đã xác định đầu vào là **text gồm các dòng LF hoặc CRLF** và muốn biến <code>line</code> không chứa CR kết thúc:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    printf 'Normalized line: <%s>\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Giải thích:

1. <code>read -r</code> lấy text, bỏ LF delimiter nếu có.
2. <code>${line%$'\r'}</code> sử dụng Bash parameter expansion để **bỏ một ký tự CR duy nhất ở cuối chuỗi nếu có**.
3. Nếu dòng là LF-only, không có CR ở cuối thì giữ nguyên.
4. Điều kiện <code>|| [[ -n $line ]]</code> giúp xử lý phần text cuối file **không kết thúc bằng newline** (nếu còn nội dung).

**Giới hạn:** cách này có thể xóa CR cuối dù CR đó là **dữ liệu có ý nghĩa** trong một định dạng đặc biệt không dùng CRLF. Chỉ áp dụng khi định dạng đã được xác định rõ.

### 7.4. Dòng cuối không có LF khác dòng rỗng cuối

Vòng lặp:

~~~bash
while IFS= read -r line; do
    ...
done < file.txt
~~~

có thể **bỏ qua phần text cuối không có LF** do <code>read</code> trả thất bại khi gặp EOF, dù đã điền giá trị một phần. Mẫu:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    ...
done < file.txt
~~~

giúp giữ phần text cuối còn lại. Nhưng nó cũng không biến Bash thành parser hỗ trợ byte NUL hay mọi dạng binary: Bash variables **không biểu diễn được byte NUL như một ký tự trong chuỗi**.

### 7.5. Vì sao không dùng for word in $(cat file)?

~~~bash
# Khong nen dung de doc tung dong text:
for word in $(cat file.txt); do
    printf '%s\n' "$word"
done
~~~

Command substitution có thể bỏ các LF cuối; unquoted expansion còn chịu **word splitting và globbing**. Kết quả không còn giữ chính xác dòng, khoảng trắng hoặc nhiều ký tự đặc biệt. Để đọc dòng trong Bash, ưu tiên <code>IFS= read -r</code> hoặc công cụ xử lý dữ liệu được thiết kế cho format đầu vào.

## 8. Phép chuẩn hóa trong pipeline: bỏ CR ở đúng vị trí

Một thao tác thường gặp là đổi CRLF thành LF cho file text.

### 8.1. Phương pháp sử dụng công cụ chuyên dụng

Nếu môi trường đã có <code>dos2unix</code>:

~~~bash
# Chỉ thực hiện trên bản sao file thử nghiệm, không trên dữ liệu production.
cp "$lab_dir/crlf.txt" "$lab_dir/converted.txt"
dos2unix "$lab_dir/converted.txt"
od -An -tx1 "$lab_dir/converted.txt"
~~~

Cần biết:

- <code>dos2unix</code> không có sẵn trên mọi máy.
- Công cụ có những chế độ tùy theo input/encoding và tùy chọn.
- Nó có thể chỉnh file tại chỗ; hãy đọc hướng dẫn và dùng bản sao khi cần bảo toàn dữ liệu gốc.
- **Không** chạy qua mọi file của repository mà không xem loại file: binary và text khác nhau.

### 8.2. Một biến đổi theo dòng trong Bash

Đối với input đã biết là file text LF/CRLF không chứa NUL, có thể ghi lại các dòng đã xử lý:

~~~bash
input="$lab_dir/crlf.txt"
output="$lab_dir/normalized.txt"

while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    printf '%s\n' "$line"
done < "$input" > "$output"
~~~

**Thay đổi mà script này chủ động tạo:**

- Bỏ CR cuối mỗi đoạn đọc nếu có.
- Ghi **LF** làm terminator cho **mọi đoạn được đọc**, kể cả phần text cuối file vốn không có LF.
- Không bảo toàn chính xác mọi byte trong file gốc nếu file có cấu trúc khác quy ước text này.

Nếu **newline cuối file có ý nghĩa** (ví dụ file ký số, fixture kiểm thử byte-for-byte, một format bắt buộc không có newline cuối), không dùng đoạn script này để “chuyển đổi không mất dữ liệu”. Thay vào đó dùng công cụ xử lý bytes hoặc thư viện cho phép giữ trạng thái terminator.

### 8.3. Dùng sed để bỏ CR trước LF

Trên **GNU sed**, mẫu thường gặp:

~~~bash
sed 's/\r$//' "$lab_dir/crlf.txt" > "$lab_dir/normalized-sed.txt"
~~~

Nó chỉ thay CR ở cuối **logical line** theo cách GNU sed hiểu <code>\r</code>. Không mặc định mọi triển khai <code>sed</code> hiểu escape <code>\r</code> trong regex giống nhau, đặc biệt khi yêu cầu tính portable POSIX.

Trong script đa Unix, hãy kiểm tra <code>sed</code> của OS đích hoặc chọn công cụ có contract rõ. Với dữ liệu chưa biết có phải UTF-8/ASCII text không, đừng áp một regex byte-level tùy tiện lên file nhị phân.

### 8.4. Tại sao tr -d '\r' có thể sai?

~~~bash
# Canh bao: xoa moi CR, khong chi CR cuoi dong!
tr -d '\r' < input.txt > output.txt
~~~

Câu lệnh này có thể **xóa mọi CR** xuất hiện trong stream, kể cả CR đơn dùng cho progress, CR là dữ liệu trong field hoặc CR của format đặc biệt. Với file CRLF thông thường, nó có thể tình cờ tạo kết quả bạn muốn, nhưng không phải một phép chuyển đổi có bảo toàn ngữ nghĩa trong mọi trường hợp.

Nếu mục tiêu là “đổi **CRLF** thành **LF**”, cách xử lý có ngữ cảnh ranh giới dòng/bytes sẽ đáng tin hơn phép xóa mọi ký tự CR.

## 9. Khi pipe không giữ nguyên byte vì chương trình đã tạo lại output

### 9.1. cat so với một công cụ đọc từng dòng

Trên Unix, khi chạy:

~~~bash
cat "$lab_dir/crlf.txt" | od -An -tx1
~~~

<code>cat</code> trong cách dùng thông thường này sẽ đưa byte của file ra stdout, và <code>od</code> cho thấy CRLF ban đầu.

Nhưng lệnh:

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < "$lab_dir/crlf.txt" | od -An -tx1
~~~

có hành vi khác **tùy việc script có bỏ CR không**. <code>read</code> đã bỏ LF delimiter rồi <code>printf '%s\n'</code> thêm một LF mới. Nếu <code>line</code> vẫn có CR cuối, output có thể vẫn thành CRLF; nếu bạn đã bỏ CR qua parameter expansion, output sẽ là LF.

Bài học: **pipe không tự quyết định newline**; các lệnh tạo ra stdout làm điều đó.

### 9.2. read line và echo không phải công cụ bảo toàn dữ liệu tuyệt đối

<code>echo</code> có những khác biệt lịch sử/triển khai về cách xử lý escape hoặc chuỗi bắt đầu bằng dấu <code>-</code>. Khi cần format ổn định, sử dụng:

~~~bash
printf '%s\n' "$line"
~~~

Nhưng <code>printf '%s\n'</code> vẫn **tạo LF mới**, cho dù input ban đầu kết thúc bằng CRLF, LF hay không có newline. Hãy xác định đầu ra cần **text chuẩn hóa** hay **byte copy** trước khi dùng nó.

### 9.3. Một consumer có thể coi CR là một phần key

Giả sử một script dùng:

~~~bash
while IFS= read -r key; do
    case "$key" in
        alpha) printf 'match alpha\n' ;;
        *)     printf 'not matched\n' ;;
    esac
done < "$lab_dir/crlf.txt"
~~~

Với input CRLF, <code>key</code> có thể là <code>alpha\r</code>, nên nhánh <code>alpha</code> không được chọn. Nếu format đúng là CRLF text, bỏ CR cuối như ở mục trước rồi mới so sánh.

Một lỗi tương tự xảy ra khi biến <code>filename</code> đọc từ file text có CR vô hình: lời gọi mở file theo tên <code>report.csv\r</code> khác với <code>report.csv</code>. Đừng cho rằng “file tồn tại nhưng lệnh báo không tìm thấy” luôn là lỗi quyền hoặc PATH; kiểm tra byte của **giá trị đầu vào**.

## 10. Shell script Unix với CRLF: lỗi shebang và ký tự ^M

Một script dự kiến chạy trên Unix có nội dung:

~~~bash
#!/usr/bin/env bash
printf 'hello\n'
~~~

Nếu lưu file bằng CRLF, dòng đầu có thể kết thúc bằng byte <code>0D 0A</code> thay vì <code>0A</code>. Khi OS xử lý shebang hoặc khi shell parser đọc phần thân, CR có thể bị hiểu là **một phần của interpreter name/argument hoặc token**.

Các thông báo thường gặp tùy nội dung và OS:

~~~text
/usr/bin/env: 'bash\r': No such file or directory

hoặc

/bin/bash^M: bad interpreter
~~~

Không có một thông báo lỗi cố định cho mọi shell/OS. Nhưng đây là dấu hiệu đáng kiểm tra EOL.

### 10.1. Đừng sửa bằng cách đổi quyền executable nếu lỗi nằm ở CR

~~~bash
od -An -tx1 -N 48 ./script.sh
~~~

Nếu thấy <code>0d 0a</code> ở cuối shebang, hãy xét EOL. Việc chạy <code>chmod +x</code> chỉ thay quyền thực thi; nó **không xóa CR**.

Nếu gọi <code>bash script.sh</code> thay vì chạy trực tiếp <code>./script.sh</code>, bạn có thể vượt qua bước OS parse shebang nhưng CR ở những dòng sau vẫn có thể tạo lỗi. Đây không phải giải pháp đúng cho script chứa CRLF.

### 10.2. Dùng LF cho các file chạy trên Unix

Một chính sách repository thường dùng:

~~~gitattributes
*.sh text eol=lf
~~~

Với script Bash được deploy lên Linux, LF giảm nguy cơ CR đi vào shebang và shell tokens. Phần Git ở mục sau giải thích các hiệu ứng lên **working tree** và **index**; chỉ thêm rule không tự rewrite mọi byte trong mọi file đã tồn tại.

### 10.3. Text trong Windows editor không nhất thiết sai

Một editor Windows hiện đại có thể đọc/ghi LF tốt, nên không cần luôn tạo bản CRLF chỉ vì đang phát triển trên Windows. Ngược lại, nhiều tool CMD/Windows có thể tiêu thụ LF hoặc CRLF tùy API; hãy dựa vào hợp đồng tool thay vì câu “Windows phải dùng CRLF cho mọi file”.

## 11. Windows CMD: đọc file và pipeline không phải phép copy byte bảo đảm

Trong CMD, việc đọc một file text bằng <code>type</code> rồi pipe đến một công cụ khác có thể trông như “truyền nguyên file”:

~~~cmd
type example.txt | findstr /C:"alpha"
~~~

Nhưng ở đây:

- <code>type</code> là một lệnh của CMD, với hành vi hiển thị/đọc file cụ thể.
- <code>findstr</code> là công cụ **tìm theo dòng/text**, có quy tắc xử lý encoding, regex, line terminator và giới hạn riêng.
- Console **code page** và cách công cụ giải mã bytes có thể ảnh hưởng kết quả hiển thị.
- CMD pipe truyền stream giữa command contexts; điều này không đảm bảo hai command tự hiểu file theo cùng encoding.

**Không** dùng câu lệnh trên để chứng minh byte-for-byte equality. Nếu cần xác minh CRLF, dùng <code>Format-Hex</code> hoặc byte reader trong PowerShell thay vì so bằng mắt.

### 11.1. FOR /F không phải bộ đọc dòng nguyên vẹn

Một ví dụ batch:

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("example.txt") do (
    echo(%%L
)

endlocal
~~~

<code>FOR /F</code> có thể:

- Bỏ dòng trống.
- Bỏ dòng theo quy tắc <code>eol</code> mặc định.
- Tách token theo delimiters khi cấu hình khác.
- Chịu code page/encoding/độ dài dòng và parser CMD.
- Làm mất dấu <code>!</code> nếu delayed expansion bật khi dữ liệu được chèn vào command.

Do đó, **kết quả <code>FOR /F</code> không phải chứng cứ file không có CRLF**. Đó là biểu diễn text sau khi parser CMD đã áp dụng quy tắc của nó.

### 11.2. CMD echo thường phát CRLF nhưng không phải là thuộc tính của mọi stdout

Trong môi trường Windows, nhiều lệnh hiển thị text theo dòng, trong đó <code>echo</code> của CMD thường tạo CRLF. Tuy nhiên, một native program trong cùng CMD có thể chủ động phát LF, CRLF, CR đơn hoặc byte nhị phân.

Không kết luận “dùng CMD pipe thì mọi chương trình đều xuất CRLF”. Khi cần xác định, kiểm tra stdout ở mức byte trên phiên bản/program cụ thể.

## 12. PowerShell pipeline: objects, strings và native bytes

PowerShell khác Bash/CMD ở một điểm quan trọng: **giữa các PowerShell cmdlets, pipeline vận chuyển objects**, không đơn thuần là byte stream.

~~~powershell
Get-Process |
    Where-Object { $_.CPU -gt 1 } |
    Select-Object Name, CPU
~~~

Ở đây các chặng trao đổi **process objects/PSCustomObjects**; không có quy tắc rằng mỗi object tương ứng một dòng CRLF hay LF cho đến khi nội dung được **format và ghi thành text**.

### 12.1. Native command output có thể được decode thành text

Khi nối một native executable với một cmdlet PowerShell:

~~~powershell
# Minh họa, cần executable thật trong môi trường.
# native-tool.exe | ForEach-Object { $_ }
~~~

PowerShell có thể đọc native stdout và chuyển các byte thành **các string objects** theo encoding và quy tắc tách dòng của version/platform. Khi bạn tiếp tục <code>Set-Content</code> hoặc <code>Out-File</code>, PowerShell **ghi lại text** với encoding/newline theo cmdlet và version.

Điều này có thể thay byte CRLF, BOM, ký tự Unicode hoặc newline cuối file dù bạn nghĩ mình “chỉ nối pipeline”.

### 12.2. Native-to-native pipeline và chuyển hướng phụ thuộc version

Một số hành vi byte-preserving cho native command redirection/pipeline đã thay đổi giữa Windows PowerShell 5.1, các bản PowerShell 7 và những bản PowerShell 7.4+. Cụ thể, PowerShell 7.4 đã cải thiện việc **giữ nguyên byte stream** khi redirect native stdout sang file hoặc chuyển trực tiếp native stdout tới native stdin của native command.

Tuy nhiên, **không suy rằng mọi pipeline PowerShell 7.4 đều là byte-preserving**:

- Nếu một **PowerShell cmdlet** ở giữa, dữ liệu có thể đã chuyển thành objects/strings.
- Nếu dùng <code>Out-File</code> hoặc <code>Set-Content</code>, có quy tắc text encoding/EOL.
- Nếu có native stderr, cách route/redirection có thể khác.
- Nếu runtime khác version hoặc mode, hành vi có thể khác.

**Quy tắc kiểm thử:** khi yêu cầu bảo toàn bytes (archive, checksum, protocol, binary fixture), chạy ca nhỏ trên **đúng version PowerShell**, so sánh raw bytes hoặc hash. Không dựa vào output hiển thị trên terminal.
## 13. PowerShell: tạo và đọc đúng byte của file CRLF/LF

Với PowerShell trên Windows hoặc Unix, API .NET cho phép tạo file thử nghiệm có **EOL và encoding chủ động**, thay vì phụ thuộc default.

### 13.1. Tạo file UTF-8 không BOM trong thư mục tạm mới

~~~powershell
$labDir = Join-Path ([IO.Path]::GetTempPath()) (
    'eol-lab-' + [guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $labDir | Out-Null

$utf8NoBom = [Text.UTF8Encoding]::new($false)
$lfPath    = Join-Path $labDir 'lf.txt'
$crlfPath  = Join-Path $labDir 'crlf.txt'

[IO.File]::WriteAllText($lfPath,   "alpha`nbeta`n",     $utf8NoBom)
[IO.File]::WriteAllText($crlfPath, "alpha`r`nbeta`r`n", $utf8NoBom)

Format-Hex -Path $lfPath
Format-Hex -Path $crlfPath
~~~

Trong cú pháp string dùng dấu nháy kép của PowerShell, dấu backtick theo sau <code>r</code> biểu diễn CR và dấu backtick theo sau <code>n</code> biểu diễn LF. Hai file có cùng nội dung ký tự nhưng khác kết thúc dòng; encoder UTF-8 không BOM giúp loại bỏ biến số BOM khỏi thí nghiệm.

### 13.2. Kiểm tra bytes bằng .NET

~~~powershell
$lfBytes   = [IO.File]::ReadAllBytes($lfPath)
$crlfBytes = [IO.File]::ReadAllBytes($crlfPath)

'LF:   ' + [BitConverter]::ToString($lfBytes)
'CRLF: ' + [BitConverter]::ToString($crlfBytes)
~~~

Kết quả thường là:

~~~text
LF:   61-6C-70-68-61-0A-62-65-74-61-0A
CRLF: 61-6C-70-68-61-0D-0A-62-65-74-61-0D-0A
~~~

<code>ReadAllBytes</code> đọc toàn file vào bộ nhớ, nên hãy dùng nó cho file nhỏ/fixture. Với file lớn, chọn cách đọc từng khối hoặc công cụ hex không tải mọi byte vào RAM.

### 13.3. Get-Content có thể bỏ line terminator khi xuất object

~~~powershell
$lines = Get-Content -LiteralPath $crlfPath

$lines | ForEach-Object {
    "[$_]"
}
~~~

Ở chế độ dòng thông thường, <code>Get-Content</code> xuất **string objects theo dòng** và không giữ nguyên ký tự kết thúc dòng trong từng object như raw byte stream. Do đó, việc nhìn thấy hai object <code>alpha</code> và <code>beta</code> **không chứng minh** file gốc dùng CRLF hay LF.

Để giữ nội dung text như một string thay vì tách object theo dòng, rồi kiểm tra CRLF:

~~~powershell
$text = Get-Content -LiteralPath $crlfPath -Raw
$containsCrLf = $text.Contains("`r`n")
Write-Output "Contains CRLF: $containsCrLf"
~~~

**Bài học riêng:** cú pháp quoting của shell ảnh hưởng việc quan sát newline. Trong PowerShell, escape bằng dấu backtick được diễn giải trong **double-quoted strings** như <code>"`r`n"</code>, nhưng không được diễn giải trong **single-quoted strings** như <code>'`r`n'</code>. Nếu dùng nháy đơn, phép <code>Contains</code> sẽ tìm những ký tự backtick, <code>r</code>, <code>n</code> literal thay vì CRLF.

### 13.4. -Raw vẫn không phải byte copy

Dù <code>-Raw</code> thường giữ ký tự CR/LF sau khi decode, PowerShell đã **chuyển bytes thành string** theo encoding mà nó xác định. Nếu file có BOM, UTF-16 hoặc code page đặc biệt, nội dung <code>$text</code> có thể không cho biết byte nguồn ban đầu.

Và khi xuất lại qua cmdlet khác, encoding/BOM/EOL có thể thay đổi. Khi mục tiêu là checksum/binary fixture, dùng byte APIs để kết luận.

## 14. Chuyển CRLF sang LF trong PowerShell có kiểm soát

### 14.1. Chuyển đúng cặp CRLF, không xóa mọi CR đơn

Nếu đã biết file input là **UTF-8 text**, muốn chỉ đổi **CRLF → LF**:

~~~powershell
$source = $crlfPath
$dest = Join-Path $labDir 'normalized-lf.txt'
$utf8NoBom = [Text.UTF8Encoding]::new($false)

$text = [IO.File]::ReadAllText($source, $utf8NoBom)
$normalized = $text.Replace("`r`n", "`n")

[IO.File]::WriteAllText($dest, $normalized, $utf8NoBom)
Format-Hex -Path $dest
~~~

Trong hợp đồng này, phép thay thế chỉ tác động các cặp CRLF. Nếu input kết thúc bằng CRLF, output kết thúc bằng LF; nếu input không có newline cuối, thao tác này **không tự thêm LF** như một số line writers.

**Những điều phải xác minh:**

- Encoding nguồn có thật là UTF-8 không?
- File có BOM và cần giữ BOM không?
- CR đơn lẻ có phải dữ liệu không được phép thay?
- Dòng trong CSV quoted field có yêu cầu byte nguyên vẹn không?
- File có lớn đến mức không nên nạp toàn bộ vào bộ nhớ không?

Nếu định dạng nguồn **không phải text UTF-8 như giả định**, phép đọc/ghi có thể đổi encoding hoặc làm mất thông tin, dù logic đổi CRLF nhìn có vẻ đúng.

### 14.2. Chuẩn hóa CRLF, CR đơn, LF là một phép biến đổi khác

~~~powershell
# CHI KHI format quy dinh CR don cung la line terminator.
$allNormalized = $text -replace "`r`n|`r|`n", "`n"
~~~

Đây là chuyển đổi mạnh hơn: nó đổi CR đơn thành LF. Không dùng cho stream có CR đại diện cập nhật progress hoặc dữ liệu binary/protocol cần giữ nguyên.

### 14.3. Tránh biến CRLF thành CRCRLF

Một lỗi thường gặp là thay mọi LF bằng CRLF trong file đã có CRLF:

~~~powershell
# Sai neu input da co CRLF: co the tao CRCRLF.
$wrong = $text.Replace("`n", "`r`n")
~~~

Nếu input có <code>CR LF</code>, kết quả có thể thành <code>CR CR LF</code>. Với text mà CRLF và LF cùng có thể xuất hiện, cách rõ hơn là chuẩn hóa cặp CRLF về LF trước rồi tạo CRLF:

~~~powershell
$lfText = $text.Replace("`r`n", "`n")
$crlfText = $lfText.Replace("`n", "`r`n")
~~~

Phương pháp trên không xử lý CR đơn như terminator; đây là **chính sách chủ động**, không phải lỗi thiếu một lệnh replace.

### 14.4. Chuyển đổi file quan trọng nên qua bản sao

Với file production, generated artifacts hoặc file đang được ứng dụng mở:

1. Không ghi đè file nguồn khi chưa xác minh encoding và format.
2. Chuyển đổi trên bản sao/temp file trong thư mục được phép.
3. Kiểm tra bytes và chạy parser tiêu thụ output.
4. Xem file có hash/signature/checksum cần duy trì không.
5. Thay file gốc bằng quy trình an toàn có backup/rollback, tránh tác động tới tiến trình đang chạy.

## 15. Khác biệt PowerShell 5.1 và PowerShell 7+ khi ghi file

Cùng một script PowerShell có thể tạo **byte khác nhau** theo version:

~~~powershell
# Chỉ minh họa; thử ở thư mục riêng.
'hello' | Out-File -FilePath './output.txt'
'hello' > './redirected.txt'
'hello' | Set-Content -LiteralPath './content.txt'
~~~

### 15.1. Bảng định hướng

| Hành vi | Windows PowerShell 5.1, mặc định thường gặp | PowerShell 7+, mặc định thường gặp |
| --- | --- | --- |
| <code>Out-File</code> | UTF-16LE có BOM | UTF-8 không BOM |
| <code>></code> cho PowerShell output | Tương tự <code>Out-File</code> trong trường hợp thông thường | UTF-8 không BOM trong nhiều trường hợp |
| <code>Set-Content</code> cho file text mới | Thường dùng encoding ANSI/code page của Windows | UTF-8 không BOM |
| <code>Get-Content</code> | Decode theo BOM/default của phiên bản | Thường mặc định UTF-8, có xử lý BOM |
| Native stdout redirect/pipeline | Có thể qua chuyển đổi text | Đã cải thiện trong PS 7.4+ với một số đường native-to-native |

Đây là **định hướng**, không phải lời hứa cho mọi tổ hợp flags/định dạng. <code>Append</code>, file đã tồn tại, <code>-Encoding</code>, native command và OS có thể cho hành vi khác.

### 15.2. Vì sao đây thường bị chẩn đoán nhầm thành lỗi CRLF?

Một file UTF-8 LF đi qua <code>Get-Content</code> rồi <code>Out-File</code> trong Windows PowerShell 5.1 có thể được ghi thành **UTF-16LE**, với newline theo quy tắc writer. Công cụ Unix sau đó thấy byte NUL xen kẽ và có thể không parse được.

Chạy <code>dos2unix</code> chỉ vì file “trông không giống LF” không giải quyết tận gốc nếu encoding đã thay. Phải xác minh **encoding, BOM và EOL độc lập**.

### 15.3. Khi cần output deterministic

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[Console]::OutputEncoding
$OutputEncoding
~~~

Trong những trường hợp PowerShell chuyển text cho native program hoặc decode stdout native, các thiết lập encoding trên có thể ảnh hưởng khác nhau theo version. Chúng không phải một công tắc chung chọn CRLF hay LF cho mọi file.

Dùng API .NET có chỉ định <code>UTF8Encoding(false)</code> và dấu kết thúc dòng trong chính string khi cần byte output chính xác.

### 15.4. Một string không có newline có thể được writer thêm newline

Biến string <code>'hello'</code> không nhất thiết chứa LF. Nhưng khi writer xuất từng object thành dòng, nó có thể thêm line terminator. Với yêu cầu “không có newline cuối file”, phải dùng writer có contract đúng và kiểm tra raw bytes, không dựa vào việc string ban đầu không có LF.
## 16. Git: vì sao cùng repository mà máy này thấy CRLF, máy kia thấy LF?

Trong dự án nhiều người dùng Windows, Linux và macOS, Git có thể chuẩn hóa EOL khi lưu vào repository hoặc khi đưa file ra **working tree**. Vì vậy cần phân biệt:

- **Working tree:** byte của file trên đĩa tại máy bạn, được editor/shell chạy trực tiếp.
- **Index và repository blobs:** nội dung được Git quản lý, có thể đã chuẩn hóa newline.
- **Checkout:** quá trình Git tạo nội dung working tree theo attributes/config của repo và máy.

~~~mermaid
flowchart LR
    A["Editor ghi file working tree"] --> B["git add / clean conversion"]
    B --> C["Git index và repository blob"]
    C --> D["git checkout / worktree conversion"]
    D --> E["File trên máy khác"]
~~~

Do đó, một file trong Git blob dùng LF vẫn có thể có CRLF ở working tree khi checkout theo chính sách. Nhưng **shell chạy script thật từ working tree**, không trực tiếp chạy “LF trong Git blob”, nên cần kiểm tra file đã checkout nếu một Bash script lỗi shebang.

### 16.1. Ví dụ .gitattributes theo loại file

~~~gitattributes
# Gợi ý chính sách. Phải review theo nhu cầu repository.
* text=auto

# Script dành cho Unix: giữ LF ở working tree.
*.sh text eol=lf

# Batch script theo quy ước của nhóm trên Windows.
*.bat text eol=crlf
*.cmd text eol=crlf

# Đừng thực hiện text EOL conversion trên binary.
*.png -text
*.jpg -text
*.zip -text
~~~

Quy tắc này mang tính **minh họa**, không phải khuyến cáo bắt buộc cho mọi project. Nếu một dữ liệu text cần được ký số theo raw bytes, hoặc file fixture cần giữ nguyên EOL, việc gắn attribute text có thể không phù hợp.

### 16.2. core.autocrlf và .gitattributes không phải một cơ chế duy nhất

| Cấu hình Git | Tác dụng khái quát |
| --- | --- |
| <code>core.autocrlf=true</code> | Có thể chuẩn hóa EOL khi add text và chuyển thành CRLF lúc checkout theo quy tắc Git |
| <code>core.autocrlf=input</code> | Thường chuẩn hóa CRLF → LF khi add text và không tự đổi thành CRLF khi checkout |
| <code>core.autocrlf=false</code> | Không áp chính sách autocrlf này, nhưng **attributes vẫn có thể quy định chuyển đổi** |
| <code>*.sh text eol=lf</code> | Quy tắc file-specific, giúp script Unix dùng LF |
| <code>*.bin -text</code> | Không yêu cầu EOL normalization như text với các file phù hợp |

Nếu muốn các thành viên dùng cùng chính sách, <code>.gitattributes</code> được version-control thường rõ hơn việc mọi người phải tự đặt global Git config giống nhau.

### 16.3. Kiểm tra mà không sửa dữ liệu

~~~bash
# Chạy trong Git repository, chỉ đọc trạng thái/config.
git config --get core.autocrlf
git ls-files --eol -- 'scripts/build.sh'
git diff --check
~~~

Trong output <code>git ls-files --eol</code>, các ký hiệu như <code>i/lf</code>, <code>w/crlf</code>, <code>attr/text eol=lf</code> giúp phân biệt **index**, **working tree** và **attributes**.

Nếu một file chưa tracked, hoặc status/path khác, output có thể không giống ví dụ. <code>git diff --check</code> là lệnh kiểm tra một số whitespace errors, **không phải** trình xác minh encoding và EOL của mọi file trong repository.

### 16.4. Không chạy renormalize vô điều kiện

Một số quy trình sau khi đổi attributes cần xem xét bước chuẩn hóa lại index:

~~~bash
# Không thực thi tùy tiện trên repository đang có công việc chưa commit.
git add --renormalize .
~~~

Lệnh này có thể stage thay đổi với nhiều file đang được theo dõi, tác động đến work-in-progress. Trong bài học này **không cần chạy**. Nếu phải triển khai thật: có branch/backup, review diff, thống nhất chính sách, kiểm tra CI và biết cách rollback.

### 16.5. EOL policy còn liên quan code review và merge

Nếu mỗi người đổi cả file chỉ vì editor tự chọn CRLF/LF, diff có thể trông như hàng nghìn dòng thay đổi, gây xung đột merge và che những thay đổi logic thật.

Dùng editor configuration phù hợp với <code>.gitattributes</code>, cùng một quy tắc UTF-8/BOM và kiểm tra Git EOL sau checkout để giảm “diff nhiễu”. Nhưng không dùng tùy chọn ignore-whitespace làm phương tiện **âm thầm bỏ qua** thay đổi newline khi raw bytes có ý nghĩa.

## 17. Một số format và giao thức thực sự cần CRLF

Không có quy tắc toàn cầu “đổi mọi newline về LF là tốt”.

### 17.1. Protocol wire format có thể yêu cầu CRLF

Trong một số giao thức line-oriented như HTTP/1.x header framing hoặc SMTP, CRLF là phần của wire format được mô tả bởi chuẩn giao thức. Tự đổi CRLF thành LF trước khi gửi có thể gây lỗi giữa client và server.

Ngược lại, code nguồn của một HTTP client vẫn có thể viết bằng LF. **Newline trong source file** và **terminator của protocol message khi chương trình phát bytes** là hai quyết định độc lập.

Để xây dựng network client, ưu tiên library protocol thay vì nối string và replace newline thủ công.

### 17.2. CSV có thể có newline nằm trong một field

Một CSV dialect cho phép quoted fields chứa newline:

~~~text
id,description
1,"first physical line
second physical line"
~~~

Nội dung hiển thị có ba dòng vật lý, nhưng parser CSV có thể hiểu **một header và một record**. Đọc theo từng LF bằng <code>while read</code> rồi coi mỗi dòng là một record sẽ sai.

Nếu field quoted chứa CRLF, việc chuyển đổi newline có thể còn thay nội dung field. Với CSV đa nền tảng, dùng parser hỗ trợ dialect và encoding xác định; không dùng quy tắc “mỗi LF = một row” cho mọi CSV.

### 17.3. JSON và JSON Lines là hai tầng khác nhau

Trong một JSON string, escape <code>\n</code> là hai ký tự trong JSON text biểu diễn newline trong giá trị khi được parse; nó **không phải LF literal** chen vào giữa JSON string mà format cho phép tự do.

Trong JSON Lines/NDJSON, mỗi value thường được ghi trên một dòng text; LF có thể được dùng làm record separator theo contract của hệ thống. Đừng tự mặc định mọi NDJSON parser chấp nhận các EOL giống nhau mà không kiểm thử.

### 17.4. Binary format không nên đi qua text line processing

File PNG, ZIP, executable, protocol binary hoặc những fixture bytes không có khái niệm “dòng CRLF cần chuẩn hóa”. Một byte <code>0D</code> hoặc <code>0A</code> trong file binary là **nội dung dữ liệu**.

Không dùng <code>Get-Content</code> mặc định, <code>FOR /F</code>, <code>sed</code> text regex hay <code>tr -d '\r'</code> để sao chép binary. Nếu cần vận chuyển binary trong PowerShell, dùng cơ chế byte-preserving phù hợp với version và kiểm tra hash.

### 17.5. Hash, signature và newline cuối file

Ba file sau khác byte:

~~~text
A: "payload\n"
B: "payload\r\n"
C: "payload"
~~~

Chúng có cùng ý tưởng văn bản nhưng hash của raw bytes **khác nhau**. Điều này quan trọng với chữ ký số, checksums, manifest, lockfile fixtures và bài kiểm thử so byte.

Nếu hệ thống yêu cầu ký trên **canonicalized text**, canonicalization phải là hợp đồng rõ, nhất quán giữa producer và verifier. Không được tự normalize newline sau khi ký rồi mong chữ ký của raw bytes vẫn hợp lệ.

## 18. Chứng minh sự khác biệt: hash và so byte

### 18.1. SHA-256 so byte, không tự chuẩn hóa newline

Trên hệ có lệnh <code>sha256sum</code>:

~~~bash
sha256sum "$lab_dir/lf.txt" "$lab_dir/crlf.txt"
~~~

Trong PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $lfPath
Get-FileHash -Algorithm SHA256 -LiteralPath $crlfPath
~~~

Với những thí nghiệm ở các phần trên, hash sẽ khác vì raw bytes khác. Hash không giải thích **byte nào** khác; hex dump giúp xác định là CRLF, BOM hay encoding.

### 18.2. cmp và so bytes trực tiếp

~~~bash
cmp "$lab_dir/lf.txt" "$lab_dir/crlf.txt"
~~~

<code>cmp</code> thường cho biết vị trí khác đầu tiên hoặc exit code khác 0 khi nội dung không giống. Với PowerShell và những file nhỏ:

~~~powershell
$a = [IO.File]::ReadAllBytes($lfPath)
$b = [IO.File]::ReadAllBytes($crlfPath)

$equal = $a.Length -eq $b.Length

if ($equal) {
    for ($i = 0; $i -lt $a.Length; $i++) {
        if ($a[$i] -ne $b[$i]) {
            $equal = $false
            break
        }
    }
}

Write-Output "Byte-identical: $equal"
~~~

Mẫu này đọc cả file vào memory, chỉ phù hợp với fixture nhỏ. Đối với file lớn, dùng streaming comparison hoặc hash có chính sách rõ ràng, thay vì nạp nhiều GB vào RAM.

### 18.3. So nội dung sau normalization là một câu hỏi khác

Khi bạn normalize CRLF → LF trước khi so, câu hỏi là:

> “Hai nội dung có giống nhau **theo quy tắc text normalization đã chọn** không?”

Còn so hash/bytes gốc trả lời:

> “Hai file có **cùng byte sequence** không?”

Cả hai phép so đều có ích, nhưng **không thay thế nhau**. Trong báo cáo kiểm thử, hãy nói rõ bạn đang so nguyên bytes hay so văn bản đã chuẩn hóa.
## 19. Bảng chẩn đoán: triệu chứng CRLF/LF trong hệ thống thật

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Bash script báo <code>bad interpreter: ^M</code> | Shebang có CR trước LF | Dùng <code>od -tx1</code> xem <code>0D 0A</code> |
| <code>/usr/bin/env</code> báo không tìm thấy <code>bash\r</code> | CR nằm trong argument của shebang | Kiểm tra raw bytes dòng đầu |
| File nhìn bình thường nhưng so sánh chuỗi thất bại | Giá trị có CR ở cuối | Bash <code>printf '%q'</code> hoặc hex |
| <code>grep '^alpha$'</code> không match file Windows | CR nằm trước LF và được regex nhìn thấy | Dùng hex dump; cân nhắc chuyển line endings theo format |
| <code>wc -l</code> giống nhau nhưng SHA-256 khác | Một file CRLF, file kia LF/BOM/encoding khác | So byte thực và BOM, không chỉ đếm dòng |
| Output của <code>tr -d '\r'</code> làm log progress đổi nghĩa | CR đơn có ý nghĩa điều khiển hiển thị | Chỉ chuyển CRLF khi định dạng cho phép |
| File UTF-8 biến thành UTF-16 sau PowerShell pipeline | Writer/version chọn encoding khác | <code>Format-Hex</code>, <code>$PSVersionTable</code> |
| PowerShell <code>Get-Content</code> thấy cùng strings nhưng file khác hash | Line delimiters bị loại trong bước đọc theo dòng | Đọc bằng <code>-Raw</code> hoặc byte API tùy mục tiêu |
| CMD <code>FOR /F</code> không thấy dòng trống | Quy tắc parser <code>FOR /F</code> | Dùng reader khác nếu cần bảo toàn dòng |
| Pipeline native trên Unix đổi output EOL | Producer/consumer ở giữa đã tách dòng hoặc ghi lại text | Kiểm tra từng chặng bằng <code>od</code> |
| Pipeline PowerShell làm đổi BOM/EOL | Cmdlet xử lý objects/strings rồi ghi lại file | Phân biệt native-native với cmdlet pipeline |
| JSON/CSV import lỗi dù mở trong editor không thấy khác | BOM, encoding, embedded CRLF hoặc terminator sai | Kiểm tra schema/parser và bytes |
| Hash khác sau checkout Git | Attributes, autocrlf hoặc working tree EOL | <code>git ls-files --eol</code>, hex |
| Pull request đổi gần như mọi dòng | Editor đổi EOL hàng loạt | Kiểm tra .gitattributes/editor config, diff |
| Log stdout ghép stderr có dòng bị ghi đè | Stderr progress dùng CR đơn | Kiểm tra hai stream riêng và bytes |
| Tool Windows xuất CRLF, tool Unix cần LF | Hai công cụ có contract text khác | Chuẩn hóa tại ranh giới được kiểm soát |
| Tên file/argument dính ký tự lạ ở cuối | CR từ file CRLF chưa được loại khi read | In shell-escaped representation rồi bỏ CR cuối nếu hợp lệ |
| CSV “một record” thành nhiều dòng khi dùng read | Quoted field chứa newline | Dùng CSV parser theo dialect |
| Protocol client bị server từ chối | Protocol yêu cầu CRLF theo wire format | Dùng protocol library hoặc kiểm tra bytes |
| File ký số không còn verify sau “format” | Đổi newline/BOM thay raw bytes | Trở về bản gốc, áp canonicalization đúng hợp đồng |
| File UTF-16 có NUL xen kẽ khi đọc bằng tool UTF-8 | Đang giải mã sai encoding | Đọc BOM/bytes trước, convert encoding riêng |
| File không có LF cuối bị thêm LF | Line writer tự thêm terminator | Ghi text/bytes có kiểm soát, kiểm tra EOF |
| Byte <code>0D</code> nằm trong binary bị xóa | Text normalization áp nhầm binary | Không xử lý binary bằng text line filters |

### 19.1. Quy trình điều tra theo thứ tự

1. **Xác định artifact và luồng lỗi:** file nguồn, stdout, stderr, pipe hay output file?
2. **Hỏi dữ liệu là text hay binary:** có schema, encoding, EOL contract không?
3. **Kiểm tra raw bytes sớm nhất có thể:** BOM, CR/LF, newline EOF, NUL.
4. **Xác định từng producer/consumer:** chương trình nào thực sự phát bytes, chương trình nào decode sang text?
5. **Kiểm tra runtime/OS/version:** Bash/Linux, CMD/Windows, Windows PowerShell 5.1, PowerShell 7.4+?
6. **Phân biệt pipe với text reserialization:** có cmdlet <code>Get-Content</code>, <code>Out-File</code>, <code>ForEach-Object</code> ở giữa không?
7. **Xem tool có line parser không:** <code>read</code>, <code>FOR /F</code>, CSV parser, JSON Lines parser?
8. **Xem Git attributes/config khi ở repository:** index và working tree có EOL giống nhau không?
9. **Chọn phép chuyển đổi tối thiểu:** chỉ CRLF → LF hay mọi newline? giữ BOM? giữ EOF?
10. **Thử trên bản sao**, không chỉnh file nguồn/Registry/toàn repository trước khi đã so byte và kiểm thử consumer.
11. **Kiểm tra hash/bytes của output** và kết quả nghiệp vụ, không chỉ nhìn terminal.
12. **Ghi lại chính sách EOL/encoding** ở nơi producer và consumer đều có thể tuân theo.

## 20. Các thí nghiệm có thể tự kiểm chứng

Những thí nghiệm dưới đây chỉ xử lý **file thử nghiệm**. Các lệnh Bash dành cho Unix/WSL/Git Bash phù hợp; các lệnh PowerShell dành cho runtime có các API tương ứng. Không chạy chuyển đổi trên file production nếu chưa biết format và quyền sở hữu.

### 20.1. Thí nghiệm A: CRLF và LF khác bytes ở đâu?

~~~bash
printf 'one\n' > lf.txt
printf 'one\r\n' > crlf.txt

od -An -tx1 lf.txt
od -An -tx1 crlf.txt
~~~

**Kỳ vọng:** LF có đuôi <code>0A</code>, CRLF có đuôi <code>0D 0A</code>. Bài tập nên được thực hiện trong thư mục thử nghiệm, không ghi đè file có sẵn tên trùng.

### 20.2. Thí nghiệm B: Bash read giữ CR như thế nào?

~~~bash
while IFS= read -r line; do
    printf '%q\n' "$line"
done < crlf.txt
~~~

**Kỳ vọng:** dạng escape có thể chỉ ra ký tự CR cuối dòng. Nếu dùng <code>line=${line%$'\r'}</code> rồi in lại, CR cuối có thể bị xóa.

### 20.3. Thí nghiệm C: file không có newline ở EOF

~~~bash
printf 'one\ntwo' > no-final-newline.txt

od -An -tx1 no-final-newline.txt
wc -l no-final-newline.txt
~~~

**Kỳ vọng:** file có hai đoạn text nhưng chỉ có **một byte LF**. <code>wc -l</code> thường trả <code>1</code>. Đừng đồng nhất số LF với số dòng logic hiển thị.

### 20.4. Thí nghiệm D: CR đơn lẻ có ý nghĩa khác CRLF

~~~bash
printf 'a\rb\n' > lone-cr.txt
od -An -tx1 lone-cr.txt
~~~

**Câu hỏi:** dùng <code>tr -d '\r'</code> có giữ nguyên nội dung byte ngoài newline không? **Đáp án:** không, nó xóa CR đơn lẻ vốn không đi kèm LF; có thể đổi nghĩa của stream.

### 20.5. Thí nghiệm E: PowerShell ghi hai kiểu EOL

Sử dụng các biến <code>$lfPath</code> và <code>$crlfPath</code> đã tạo trong mục 13:

~~~powershell
[BitConverter]::ToString([IO.File]::ReadAllBytes($lfPath))
[BitConverter]::ToString([IO.File]::ReadAllBytes($crlfPath))
~~~

**Kỳ vọng:** các phần tử khác nhau chính ở dãy CRLF <code>0D-0A</code> so với LF <code>0A</code>. Không cần chỉnh cấu hình PowerShell hay registry để thử.

### 20.6. Thí nghiệm F: Get-Content bỏ delimiter khi xuất object

~~~powershell
$a = @(Get-Content -LiteralPath $lfPath)
$b = @(Get-Content -LiteralPath $crlfPath)

"LF objects: $($a.Count)"
"CRLF objects: $($b.Count)"
~~~

**Kỳ vọng:** cả hai thường có cùng số string objects. Điều đó **không chứng minh** bytes của hai file giống nhau.

### 20.7. Thí nghiệm G: Git có tạo working tree EOL khác index không?

Trong repository mà bạn được phép kiểm tra:

~~~bash
git ls-files --eol -- 'scripts/build.sh'
~~~

Nếu output chứa <code>i/lf w/crlf</code>, Git đang báo **index LF** nhưng **working tree CRLF**. Đừng tự chạy renormalize; báo cáo kết quả và kiểm tra policy attributes trước.

### 20.8. Thí nghiệm H: Pipeline có thật sự bảo toàn dữ liệu?

~~~bash
cat crlf.txt | od -An -tx1
~~~

So với việc đi qua một **bộ lọc có chủ ý**:

~~~bash
tr -d '\r' < crlf.txt | od -An -tx1
~~~

Trong ca CRLF text thuần, output có thể chỉ khác các byte CR. Nhưng bộ lọc thứ hai chủ động **xóa mọi CR**, không phải do kernel pipe tự chuẩn hóa EOL. Hãy lặp với <code>lone-cr.txt</code> để thấy sự khác biệt nguy hiểm.
## 21. Bài tập tự kiểm tra kèm đáp án định hướng

### Bài 1. Byte nào là CR và LF?

**Câu hỏi:** trong UTF-8/ASCII, LF, CR và CRLF là những dãy byte nào?

**Đáp án:** LF là <code>0A</code>, CR là <code>0D</code>, CRLF là <code>0D 0A</code>. Trong UTF-16LE, các code unit được mã hóa khác (ví dụ CRLF thành <code>0D 00 0A 00</code>).

### Bài 2. Hai file trông giống nhau có cùng raw bytes không?

**Đáp án:** chưa chắc. Một file LF và một file CRLF có thể trông giống hệt trong editor nhưng có byte khác nhau, dẫn tới hash khác nhau. Cần hex dump hoặc byte comparison.

### Bài 3. wc -l có phân biệt CRLF với LF không?

**Đáp án:** không. Nó thường đếm byte LF, nên cả CRLF và LF đều đóng góp một LF cho mỗi terminator. Không kết luận EOL chỉ từ số đếm của <code>wc -l</code>.

### Bài 4. File không có newline ở cuối

~~~bash
printf 'first\nsecond' > data.txt
wc -l data.txt
~~~

**Đáp án:** thường trả <code>1</code> dù nhiều trình xem hiển thị hai đoạn text, bởi file chỉ chứa một LF.

### Bài 5. Bash read có tự bỏ CR trong CRLF không?

**Đáp án:** <code>read</code> dùng LF delimiter có thể bỏ LF nhưng giữ CR cuối chuỗi. Dùng <code>printf '%q'</code> để xem representation và chỉ loại CR cuối nếu input format cho phép.

### Bài 6. Vì sao IFS= read -r quan trọng?

**Đáp án:** <code>IFS=</code> giúp giữ whitespace đầu/cuối; <code>-r</code> tránh diễn giải backslash. Chúng không phải tùy chọn chuyển CRLF sang LF.

### Bài 7. tr -d '\r' có an toàn cho progress logs?

**Đáp án:** không phải mặc định. Nó xóa mọi CR, kể cả CR đơn dùng để đưa con trỏ về đầu dòng, làm thay đổi nghĩa stream. Cần biết CR có phải một phần CRLF terminator không.

### Bài 8. CRLF có phải encoding khác UTF-8 không?

**Đáp án:** không. CRLF là quy ước kết thúc dòng; UTF-8 là encoding ký tự. Một file UTF-8 có thể chứa CRLF, LF hoặc hỗn hợp.

### Bài 9. Vì sao shell script báo bad interpreter ^M?

**Đáp án:** CR trong shebang do file CRLF có thể bị xem là một phần interpreter name/argument. Hãy kiểm tra raw bytes và dùng LF cho script chạy trên Unix, thay vì chỉ sửa executable bit.

### Bài 10. Get-Content mặc định có bảo toàn CRLF/LF của file không?

**Đáp án:** thường không ở mức raw bytes: cmdlet đọc và tạo string objects theo dòng. Dùng <code>-Raw</code> khi cần giữ ký tự newline trong string, hoặc byte APIs khi cần raw representation.

### Bài 11. Get-Content -Raw có bảo toàn BOM của file khi ghi lại không?

**Đáp án:** không có bảo đảm. Nó decode thành string; sau đó writer có thể dùng encoding/BOM khác. Để copy byte-for-byte, dùng byte-preserving APIs.

### Bài 12. Vì sao Out-File trên PowerShell 5.1 có thể tạo file khác PowerShell 7?

**Đáp án:** Windows PowerShell 5.1 thường mặc định UTF-16LE có BOM cho <code>Out-File</code>; PowerShell 7+ thường dùng UTF-8 không BOM. EOL còn phụ thuộc writer/version và OS.

### Bài 13. Thay mọi LF thành CRLF có thể tạo lỗi nào?

**Đáp án:** nếu input đã có CRLF, phép thay đơn giản có thể biến nó thành CRCRLF. Cần chính sách chuẩn hóa và kiểm thử raw bytes.

### Bài 14. Native pipe và PowerShell object pipeline khác gì?

**Đáp án:** native pipe thường chuyển byte streams; các PowerShell cmdlets truyền objects. Nếu một cmdlet decode rồi encode text, EOL/BOM và newline cuối file có thể thay đổi. Hành vi native-to-native còn khác theo version.

### Bài 15. FOR /F có thể dùng để đọc CSV byte-for-byte không?

**Đáp án:** không. CMD <code>FOR /F</code> có logic bỏ dòng trống, eol, tokenization và code page; CSV còn cho phép newline trong quoted field theo dialect.

### Bài 16. Git blob là LF nhưng working tree là CRLF thì script nào được chạy?

**Đáp án:** shell thường chạy file working tree trên đĩa. Script Bash trong working tree vẫn có thể lỗi shebang dù blob đã dùng LF.

### Bài 17. core.autocrlf=false có bỏ qua .gitattributes không?

**Đáp án:** không. Attributes vẫn có thể đặt quy tắc <code>text eol=lf</code> hoặc <code>eol=crlf</code> theo file.

### Bài 18. Protocol yêu cầu CRLF có được tự đổi LF không?

**Đáp án:** không nếu wire format quy định CRLF. Newline của source code và terminator được chương trình phát lên mạng là hai lớp độc lập.

### Bài 19. Chữ ký file có còn hợp lệ sau khi đổi EOL?

**Đáp án:** không được bảo đảm. Nếu chữ ký trên raw bytes, đổi CRLF/LF, BOM hoặc newline EOF sẽ đổi nội dung được ký. Canonicalization chỉ có hiệu lực khi được định nghĩa rõ trước khi ký và verify.

### Bài 20. Khi nào nên sửa trực tiếp file nguồn?

**Đáp án:** với file quan trọng cần có bước xác minh format, encoding, EOL và tác động tới consumer. Chuyển đổi trên bản sao, so bytes/hash, kiểm thử app và có rollback rồi mới thay nguồn; không normalize tùy tiện binary hoặc file production đang được dùng.
## 22. Tình huống tổng hợp: CI Linux nhận danh sách do Windows tạo

Một CI workflow chạy trên Linux nhận file <code>jobs.txt</code> do công cụ Windows tạo. Nội dung hiển thị:

~~~text
build
test
package
~~~

Nhưng bytes thực tế là UTF-8 CRLF:

~~~text
62 75 69 6C 64 0D 0A
74 65 73 74 0D 0A
70 61 63 6B 61 67 65 0D 0A
~~~

Script Bash ban đầu:

~~~bash
while IFS= read -r job; do
    case "$job" in
        build)   printf 'Build job\n' ;;
        test)    printf 'Test job\n' ;;
        package) printf 'Package job\n' ;;
        *)       printf 'Unknown job: %q\n' "$job" >&2 ;;
    esac
done < jobs.txt
~~~

Có thể mọi dòng đều đi vào nhánh <code>Unknown job</code> vì biến <code>job</code> chứa CR cuối. Đây không phải lỗi cú pháp <code>case</code> hay PATH.

### 22.1. Chẩn đoán theo các lớp

1. Chạy <code>od -An -tx1 jobs.txt</code> trên bản thử nghiệm để xem raw bytes.
2. Xác minh file thực sự là text UTF-8 CRLF, không phải UTF-16LE/BOM hoặc binary.
3. Xác định producer trên Windows có chủ ý ghi CRLF không.
4. Xác định consumer: tên job được lấy theo từng dòng và **không gồm terminator**.
5. Quyết định bỏ **một CR cuối** trước khi so sánh, giữ CR ở nơi khác nếu data format cho phép.
6. Kiểm thử thêm LF-only, dòng cuối không LF, dòng trống và tên không hợp lệ.

### 22.2. Một script Bash xác định đầu vào và trả exit code

~~~bash
#!/usr/bin/env bash

input_file=${1:-jobs.txt}
failed=0

if [[ ! -r $input_file ]]; then
    printf 'Cannot read input: %s\n' "$input_file" >&2
    exit 2
fi

while IFS= read -r job || [[ -n $job ]]; do
    job=${job%$'\r'}

    case "$job" in
        build)
            printf 'Selected: build\n'
            ;;
        test)
            printf 'Selected: test\n'
            ;;
        package)
            printf 'Selected: package\n'
            ;;
        '')
            printf 'Empty job name is not allowed\n' >&2
            failed=1
            ;;
        *)
            printf 'Unknown job: %q\n' "$job" >&2
            failed=1
            ;;
    esac
done < "$input_file"

if (( failed )); then
    exit 1
fi

exit 0
~~~

**Ý nghĩa của những lựa chọn trong script:**

- <code>IFS= read -r</code> đọc từng dòng text mà không tự làm mất whitespace hay xử lý backslash.
- <code>|| [[ -n $job ]]</code> xử lý phần text cuối file không có newline.
- Phép parameter expansion chỉ bỏ CR ở cuối dòng, **không** xóa mọi CR trong dữ liệu.
- <code>case</code> chỉ chấp nhận ba tên job đã định nghĩa; nó không dùng <code>eval</code> để chạy input.
- Dòng không hợp lệ báo stderr và mã thoát khác 0 để CI phát hiện.
- Đây là parser cho **danh sách text cực đơn giản**, không phải CSV/JSON parser.

### 22.3. Tại sao không sửa lỗi bằng eval?

~~~bash
# Khong dung ten job nhan tu file nhu shell code:
# eval "$job"
~~~

Xóa CRLF không tự làm input an toàn. Một chuỗi chưa tin cậy có thể chứa shell syntax, metacharacters hoặc command substitution. Hãy map tên job được phép tới các function/commands **cố định** trong script, xác thực mọi arguments, không thực thi nguyên text đầu vào.

### 22.4. Tạo artifact LF nếu pipeline downstream yêu cầu

Nếu file đã được xác định là **text LF/CRLF**, dùng bản output mới:

~~~bash
input='jobs.txt'
output='jobs.normalized.txt'

while IFS= read -r job || [[ -n $job ]]; do
    job=${job%$'\r'}
    printf '%s\n' "$job"
done < "$input" > "$output"

od -An -tx1 "$output"
~~~

Lưu ý: line writer này **thêm LF cuối** ngay cả khi dòng cuối của nguồn không có LF. Nếu artifact yêu cầu byte identity hoặc giữ trạng thái EOF, chuyển sang phương pháp xử lý bytes theo hợp đồng tương ứng.

### 22.5. Khi nào kết luận CI đã được sửa?

Chỉ xem là hoàn thành khi:

- Input CRLF/LF được xử lý đúng.
- Input sai encoding không bị âm thầm nhận nhầm.
- Dòng trống và dòng cuối không LF có behavior xác định.
- Không có command injection và không lộ dữ liệu nhạy cảm.
- stdout chỉ chứa dữ liệu dự kiến, stderr phục vụ chẩn đoán.
- Exit status báo lỗi khi cần.
- Git attributes của Bash script không đổi shebang thành CRLF khi checkout.
- Nếu có normalized artifact, bytes/hash và consumer tests khớp chính sách.
## 23. Ma trận lựa chọn: lúc nào giữ byte, lúc nào chuẩn hóa text?

| Mục tiêu | Cách tiếp cận thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Xác minh một file là LF hay CRLF | <code>od</code>, <code>Format-Hex</code>, byte reader | Chỉ nhìn editor/terminal |
| So hai file có cùng raw bytes không | <code>cmp</code>, hash/byte compare | So text đã decode rồi kết luận byte giống |
| Đếm số LF trong file | <code>wc -l</code> trên Unix | Gọi đó là kết luận EOL type |
| Đọc dòng CRLF bằng Bash | <code>IFS= read -r</code>, bỏ CR cuối nếu format cho phép | Tự động bỏ mọi CR trong stream |
| Bảo toàn dòng cuối không LF | Điều kiện <code>read ... || [[ -n $line ]]</code> | Bỏ qua phần text cuối khi EOF |
| Ghi file UTF-8 LF chính xác trong PowerShell | .NET write API với encoder/EOL chỉ định | Phụ thuộc mặc định <code>Out-File</code> ở mọi version |
| Ghi binary artifact qua pipeline | Byte-preserving API/path, verify hash | Đi qua text line parsing hoặc object formatting |
| Xử lý text qua PowerShell cmdlet pipeline | Chấp nhận object/string semantics, chỉ định writer | Giả định raw bytes được giữ |
| Chuyển CRLF → LF cho file text | Công cụ/logic chỉ nhắm cặp CRLF | <code>tr -d '\r'</code> cho dữ liệu chưa xác định |
| Chuyển LF → CRLF | Chuẩn hóa cặp CRLF trước rồi phát CRLF | Thay mọi LF vô điều kiện tạo CRCRLF |
| Bảo toàn CSV nhiều dòng | CSV parser đúng dialect/encoding | Tách một record theo mỗi LF |
| Bảo toàn HTTP/SMTP framing | Protocol library tuân theo chuẩn CRLF | Normalize wire-format tùy ý |
| Chạy shell script Unix từ Windows | Git/editor giữ <code>*.sh</code> LF | Checkout script CRLF rồi sửa bằng chmod |
| Đồng bộ EOL trong Git team | <code>.gitattributes</code> và kiểm tra working tree | Mỗi developer chọn EOL riêng không review |
| Sửa file có chữ ký/checksum | Giữ raw bytes hoặc canonicalization chính thức | Format trước khi verify rồi kỳ vọng hash bằng |
| Debug stderr/progress | Kiểm tra stream riêng và CR đơn | Gộp stderr vào dữ liệu structured không kiểm soát |
| Xử lý text vài byte | Chọn parser đơn giản có giới hạn rõ | Dựng một framework phức tạp không cần |
| Xử lý binary/hàng GB | Streaming byte APIs | <code>ReadAllText</code>/<code>ReadAllBytes</code> toàn file |
| Cần chuyển đổi cả encoding lẫn EOL | Hai bước rõ: decode/encode + newline policy | Gọi một lỗi là “CRLF” mà không kiểm tra BOM |
| Pipeline chạy khác giữa PS 5.1 và PS 7+ | Pin version, kiểm tra bytes, chỉ định encoding | Cho rằng toàn bộ PowerShell pipelines như nhau |

### 23.1. Một cây quyết định ngắn

~~~mermaid
flowchart TD
    A["Dữ liệu có thay đổi bất thường khi qua pipeline?"] --> B{"Format là binary hay text?"}
    B -->|Binary| C["Giữ byte stream; so hash/bytes"]
    B -->|Text| D["Xác định encoding, BOM, EOL, newline EOF"]
    D --> E{"Producer/consumer có decode hoặc line parse không?"}
    E -->|Có| F["Xem quy tắc đọc dòng và cách writer ghi lại"]
    E -->|Không| G["Kiểm tra native byte pipeline và redirects"]
    F --> H{"Format có cho phép đổi EOL?"}
    G --> H
    H -->|Không| I["Giữ nguyên raw bytes, chọn công cụ phù hợp"]
    H -->|Có| J["Chuyển đổi nhỏ nhất trên bản sao"]
    J --> K["So bytes + chạy consumer tests"]
    C --> K
    I --> K
~~~

Cây quyết định giúp chọn **tầng chẩn đoán**, không bảo đảm một phép thay thế text là an toàn cho mọi định dạng. Cần biết format thực trước khi sửa dữ liệu.

## 24. Checklist kiểm soát CRLF, LF và pipeline trong automation

- **Biết byte CR/LF:** CR là <code>0D</code>, LF là <code>0A</code>, CRLF là <code>0D 0A</code> trong UTF-8/ASCII.
- **Phân biệt newline với encoding:** UTF-8, UTF-16, BOM và CRLF/LF là các thuộc tính khác nhau.
- **Phân biệt line terminator với visual line:** terminal wrap và CR ghi đè dòng không phải LF.
- **Không suy EOL từ giao diện editor**; kiểm tra raw bytes khi cần.
- **Nhớ newline cuối file có ý nghĩa** trong hash, text parsers và fixtures.
- **Biết <code>wc -l</code> thường đếm LF**, không phát hiện CRLF trực tiếp.
- **Trong Bash dùng <code>IFS= read -r</code>** khi đọc từng dòng text cần giữ whitespace/backslash.
- **Với Bash CRLF, xem CR cuối** trước khi so sánh chuỗi/tên file.
- **Chỉ bỏ một CR cuối khi format cho phép**, không mặc định xóa mọi CR.
- **Nếu không có LF ở EOF**, dùng pattern đọc cho phần text cuối nếu nghiệp vụ yêu cầu.
- **Không coi Bash string là binary container**; NUL và mọi byte tùy ý cần API bytes.
- **Native pipe thường vận chuyển bytes**, nhưng producer/consumer có thể thay đổi dữ liệu.
- **Kiểm tra stdout/stderr riêng**; stderr progress có thể chứa CR.
- **Không mặc định một read trả đúng một dòng** trong stream không có framing tự nhiên.
- **PowerShell cmdlet pipeline chuyển objects**, nên có thể làm mất terminator gốc khi xử lý lines.
- **Dùng <code>Get-Content -Raw</code> cho nhu cầu text có newline**, không coi nó là raw bytes.
- **Dùng <code>Format-Hex</code>/<code>ReadAllBytes</code>** khi cần bằng chứng byte chính xác.
- **Hiểu PowerShell 5.1 và 7+ có encoding defaults khác nhau**; kiểm thử đúng version.
- **Không giả định mọi native-native pipeline trong mọi PS version byte-preserving như nhau**.
- **Khi ghi file định dạng chặt chẽ, chỉ định encoding/BOM và EOL** bằng API phù hợp.
- **Tránh CRCRLF** khi chuyển LF sang CRLF; chuẩn hóa cặp hiện có có chủ đích.
- **Không chuyển đổi file binary bằng công cụ line-oriented**.
- **Với CSV, dùng parser đúng dialect** khi field có thể chứa CRLF/LF.
- **Với protocol CRLF, giữ wire framing theo spec**; không tự normalize qua LF.
- **Với hash và chữ ký số, giữ raw bytes hoặc canonicalization chính thức**.
- **Sử dụng .gitattributes để quản lý EOL của các loại file**, nhất là Bash scripts trên Unix.
- **Xem <code>git ls-files --eol</code>** để phân biệt index và working tree.
- **Không tự chạy renormalize toàn repository** khi chưa review tác động và backup.
- **Chạy biến đổi trên bản sao**, có cách rollback cho source quan trọng.
- **Kiểm tra output bằng bytes/hash và consumer tests**, không chỉ nhìn thông báo “thành công”.
- **Tránh lộ nội dung file trong hex dumps/logs** nếu dữ liệu nhạy cảm.
- **Ghi rõ hợp đồng producer/consumer:** encoding, EOL, BOM, EOF newline, parser và exit status.
- **Khi dữ liệu phức tạp, chọn công cụ đúng tầng** thay vì sửa bằng chuỗi replace mù quáng.

---

**Ghi nhớ:** **CRLF** và **LF** là quy ước kết thúc dòng, còn **UTF-8/UTF-16** là cách mã hóa ký tự thành byte. Một file có thể nhìn giống nhau nhưng khác raw bytes vì <code>0D</code>, BOM, encoding hoặc newline cuối file. Pipe native thường truyền byte stream; **việc đổi dữ liệu xảy ra khi producer hoặc consumer decode, tách dòng, sửa chuỗi hoặc ghi lại text**, chứ không phải do một phép “tự chuẩn hóa newline” chung của mọi pipe. Với Bash, <code>IFS= read -r</code> có thể giữ CR cuối từ dòng CRLF; với PowerShell, object pipeline, encoding defaults và writer có thể làm mất terminator hoặc đổi byte theo version. Muốn sửa đúng, hãy **xác định định dạng, xem raw bytes, chọn phép chuyển đổi nhỏ nhất, kiểm thử trên bản sao, và xác minh bằng bytes/hash cùng kết quả của consumer**. Đặc biệt không tự ý chuẩn hóa newline của dữ liệu binary, protocol, CSV phức tạp hoặc artifact được ký số.
