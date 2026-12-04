# Here-string và phạm vi hỗ trợ của từng shell

Bạn cần gửi một đoạn văn bản cho chương trình đọc từ **đầu vào chuẩn (stdin)** mà không tạo tệp tạm. Trong Bash, `grep 'error' <<< "$message"` làm được việc này. Nhưng khi sao chép cú pháp đó vào một script chạy bằng `/bin/sh` hoặc sang PowerShell, bạn có thể gặp lỗi cú pháp: tên gọi **here-string** không bảo đảm các shell dùng cùng một cơ chế.

Trong chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này phân biệt **toán tử `<<<` của Bash để chuyển một chuỗi vào stdin** với **cú pháp here-string nhiều dòng của PowerShell**, đồng thời so sánh với here-document, pipeline, POSIX `sh` và các shell khác. Kiến thức này giúp bạn viết lệnh dùng quoting, biến môi trường, đường dẫn, `PATH`, mã thoát và tự động hóa an toàn, dễ kiểm chứng trên nhiều môi trường.

Mục tiêu sau bài học:

- Hiểu các kênh stdin, stdout, stderr, đối số dòng lệnh và biến môi trường là khác nhau.
- Sử dụng Bash `<<<` để cung cấp dữ liệu cho stdin và biết **vì sao có thêm một LF cuối**.
- Phân biệt here-string `<<<` với here-document `<<`, kể cả quy tắc nội suy biến.
- Biết phạm vi hỗ trợ trên Bash, POSIX `sh`/Dash, zsh, ksh, PowerShell và Command Prompt.
- Tạo here-string nguyên văn/mở rộng trong PowerShell và truyền nó cho chương trình nhận.
- Chọn phương án thay thế bằng `printf`/pipe, here-document, tệp hoặc API byte khi phù hợp.
- Chẩn đoán lỗi liên quan newline, quoting, encoding, pipeline và mã thoát.

## 1. Ba luồng tiêu chuẩn và vị trí của here-string

Mỗi tiến trình ngoài thường có ba luồng:

| Luồng | Mô tả tệp thông dụng trên Unix | Ý nghĩa |
| --- | --- | --- |
| **stdin** | `0` | Chương trình đọc đầu vào |
| **stdout** | `1` | Chương trình xuất kết quả thông thường |
| **stderr** | `2` | Chương trình xuất thông tin lỗi/chẩn đoán |

Ví dụ trong Bash:

```bash
printf '%s\n' 'alpha' 'error: failed' 'omega' | grep 'error'
```

`grep` nhận `'error'` làm **đối số mẫu**, còn nội dung mà `printf` in ra được truyền qua pipe tới **stdin**. Nếu nội dung đầu vào đã là một chuỗi ngắn, Bash có cú pháp:

```bash
grep 'error' <<< 'alpha error omega'
```

Toán tử `<<<` là một dạng **chuyển hướng đầu vào**. Nó không tạo thêm đối số văn bản cho `grep`; nó cấp dữ liệu mà `grep` đọc qua stdin.

## 2. Cú pháp Bash `command <<< word`

Trong Bash, một here-string có dạng:

```bash
some_command <<< "nội dung đầu vào"
```

Shell mở rộng `word` bên phải dấu `<<<`, rồi cung cấp kết quả cho stdin của lệnh, **có thêm một ký tự newline LF ở cuối**.

Ví dụ:

```bash
message='Hello from Bash'
cat <<< "$message"
```

Kết quả hiển thị:

```text
Hello from Bash
```

`cat` đọc từ stdin và ghi lại ra stdout. Câu lệnh này tiện để thử nhanh một chương trình đọc văn bản theo dòng, nhưng không bảo toàn byte tuyệt đối khi dữ liệu gốc không có LF cuối hoặc đã chứa LF cuối.

Sơ đồ:

```mermaid
flowchart TD
    A["Bash đọc: grep error <<< word"] --> B["Bash mở rộng word"]
    B --> C["Thêm LF vào cuối"]
    C --> D["Đưa dữ liệu tới stdin của grep"]
    A --> E["Tạo đối số mẫu: error"]
    D --> F["Tiến trình grep"]
    E --> F
    F --> G["stdout và mã thoát"]
```

Đừng nhầm “gửi dữ liệu vào stdin” với “dùng một chuỗi làm chương trình cần thực thi”. Chương trình ngoài có quyền quyết định cách hiểu dữ liệu được đọc.

## 3. Kiểm tra byte: Bash `<<<` thêm LF thật

Terminal thường hiển thị như nhau khi chuỗi kết thúc bằng LF hoặc không. Có thể dùng `od` để kiểm tra:

```bash
printf '%s' 'Hi' | od -An -tx1
cat <<< 'Hi' | od -An -tx1
```

Đầu ra dự kiến:

```text
 48 69
 48 69 0a
```

`48` là chữ `H`, `69` là chữ `i`, `0a` là byte LF. Đường đầu dùng `printf '%s'` không tự thêm LF; here-string ở đường thứ hai có thêm một LF.

Nếu chuỗi **đã có** LF, Bash vẫn thêm một LF mới:

```bash
value=$'A\n'

printf '%s' "$value" | od -An -tx1
cat <<< "$value" | od -An -tx1
```

Kết quả:

```text
 41 0a
 41 0a 0a
```

Hệ quả: `<<<` thuận tiện cho **dữ liệu đầu vào theo dòng**, nhưng không phải phương thức truyền **nguyên vẹn mọi byte**. Khi cần không tự thêm LF, bạn có thể dùng:

```bash
printf '%s' "$value" | some_command
```

Lưu ý biến Bash không lưu được byte NUL, nên dùng `printf` với biến cũng không biến nó thành đường truyền dữ liệu nhị phân tổng quát.

## 4. Quoting và phép mở rộng của `word`

Phần bên phải `<<<` có thể chứa biến và biểu thức:

```bash
name='Linh'

cat <<< 'Xin chào, $name'
cat <<< "Xin chào, $name"
cat <<< "Tổng: $((2 + 3))"
```

Đầu ra:

```text
Xin chào, $name
Xin chào, Linh
Tổng: 5
```

Trong Bash, nội dung `word` được xử lý theo các phép mở rộng dành cho here-string, gồm parameter expansion, command substitution và arithmetic expansion khi thích hợp. **Word splitting và pathname expansion thông thường không được thực hiện trên kết quả here-string**, khác với kết quả biến không quote ở một vị trí đối số Bash thông thường.

Ví dụ:

```bash
value='a b *.csv'
cat <<< $value
```

Trên Bash, chuỗi `a b *.csv` được cấp cho stdin, không bị tách thành ba đối số hoặc mở rộng thành danh sách tên tệp. Dù vậy, **nên viết `<<< "$value"`** để thể hiện rõ ý định và tránh áp dụng quy tắc không quote sang các ngữ cảnh khác.

**Dữ liệu không tự trở thành mã lệnh:** khi biến chứa ký tự `;` hoặc `|`, việc mở rộng biến trong here-string không tự yêu cầu shell phân tích lại những ký tự ấy thành toán tử mới. Mối nguy diễn giải lại thường đến từ `eval`, `bash -c` hoặc một chương trình nhận dữ liệu rồi chủ động thực thi nó.

## 5. Stdin khác hoàn toàn đối số chương trình

So sánh:

```bash
grep -n 'error' <<< 'error found'
grep -n 'error' 'error found'
```

Trong lời gọi đầu, `grep` nhận mẫu `error` và đọc dữ liệu `error found` từ **stdin**. Trong lời gọi sau, `grep` thường hiểu `'error found'` là **tên tệp cần tìm**, không phải nội dung văn bản để tìm.

Điều đó cũng đúng với nhiều công cụ khác:

```bash
wc -c <<< 'abc'
wc -c 'abc'
```

Lệnh đầu đếm byte của stdin, bao gồm LF cuối do here-string thêm vào; thường là **4 byte** với dữ liệu ASCII `abc`. Lệnh thứ hai tìm tệp có tên `abc` rồi đếm kích thước tệp nếu tồn tại.

Đối với một ứng dụng CLI, **đối số**, **stdin** và **biến môi trường** là các kênh khác nhau. Không được thay kênh chỉ vì nội dung văn bản trông giống nhau.

## 6. Here-string và pipeline từ `printf`

Với văn bản đơn giản, hai lệnh có thể phục vụ cùng mục đích:

```bash
grep 'error' <<< "$message"
printf '%s\n' "$message" | grep 'error'
```

Tuy nhiên, chúng không giống nhau ở mọi mặt:

| Khía cạnh | Bash `<<<` | `printf ... \| command` |
| --- | --- | --- |
| Dữ liệu đầu vào | `word` được shell mở rộng | Stdout của lệnh bên trái |
| LF cuối | Tự thêm **một** LF | Do định dạng `printf` quyết định |
| POSIX `sh` | Không yêu cầu hỗ trợ | Pipe và `printf` được hỗ trợ rộng |
| Dữ liệu nhiều/luồng | Thường cần một chuỗi đã có sẵn | Có thể chuyển dữ liệu từ chương trình phát |
| Cách tính trạng thái | Trạng thái lệnh đích thường trực tiếp | Trạng thái pipeline có quy tắc riêng, có thể cần `pipefail` trong Bash |

Ví dụ cần **đúng số byte** từ một biến (trong giới hạn kiểu chuỗi):

```bash
printf '%s' "$message" | wc -c
```

Lệnh này không tự thêm LF; đổi thành `printf '%s\n'` sẽ thêm một LF.

Không chọn một cú pháp chỉ vì ngắn. Trước tiên hãy xác định **hợp đồng dữ liệu**: chương trình có cần một dòng kết thúc bằng LF, một chuỗi không LF cuối, hay luồng dữ liệu nguyên trạng?

## 7. Here-string `<<<` khác here-document `<<`

**Here-document** (*heredoc*) sử dụng `<<MARKER` để cấp một khối nhiều dòng làm stdin:

```sh
cat <<END_TEXT
Dòng thứ nhất
Dòng thứ hai
END_TEXT
```

Đây là cú pháp khác với:

```bash
cat <<< "Dòng thứ nhất"
```

So sánh:

| Tiêu chí | Here-string `<<<` | Here-document `<<` |
| --- | --- | --- |
| Hình thức | Một `word` nằm sau `<<<` | Khối nhiều dòng kết thúc bằng marker |
| POSIX `sh` có yêu cầu hỗ trợ? | **Không** | **Có** |
| Thuận tiện | Chuỗi ngắn, biến chứa chuỗi | Văn bản nhiều dòng cố định trong mã |
| Cơ chế mở rộng | Theo `word` và quoting của shell | Theo cách delimiter có được quote hay không |
| LF cuối | Bash thêm một LF | Nội dung khối được cấp theo các dòng here-document |

Việc thêm một ký tự `<` để đổi `<<` thành `<<<` **không** chỉ là cách viết tắt của here-document: đó là hai loại chuyển hướng với cách khai báo và tính di động khác nhau.

## 8. Quote delimiter của here-document để kiểm soát nội suy

Ví dụ tương thích POSIX `sh`:

```sh
name='Linh'

cat <<END_TEXT
Xin chào, $name
END_TEXT

cat <<'END_TEXT'
Xin chào, $name
END_TEXT
```

Kết quả:

```text
Xin chào, Linh
Xin chào, $name
```

Khi delimiter **không quote**, nội dung here-document có thể trải qua các phép mở rộng như biến và command substitution. Khi **delimiter được quote**, nội dung được giữ nguyên trước các phép mở rộng đó.

Dạng `<<-END_TEXT` trong Bash/POSIX cho phép loại bỏ **ký tự tab đầu dòng** khi xử lý khối nội dung và marker; không có nghĩa mọi dấu cách đều bị bỏ.

Nếu văn bản đầu vào có một dòng trùng hoàn toàn với delimiter, khối có thể kết thúc sớm. Khi nội dung không cố định hoặc đến từ người dùng, cân nhắc truyền qua tệp hoặc pipe thay vì nhúng trực tiếp vào mã nguồn.

## 9. Khả năng hỗ trợ giữa các shell

| Shell | `<<<` kiểu Bash | `<<` kiểu POSIX | Ghi chú |
| --- | --- | --- | --- |
| **Bash** | Có | Có | `<<< "$value"` phù hợp với chuỗi ngắn |
| **zsh** | Có | Có | Không giả định mọi chi tiết về expansion/newline hoàn toàn giống Bash |
| **ksh** (một số bản phổ biến như ksh93) | Có trong nhiều triển khai | Có | Kiểm tra biến thể và phiên bản thực tế |
| **POSIX `sh`** | Không thuộc chuẩn | Có | Ưu tiên heredoc hoặc `printf`/pipe |
| **dash** | Không hỗ trợ `<<<` theo cú pháp Bash thông thường | Có | Dễ gặp khi `/bin/sh` trỏ đến dash |
| **fish** | Không mặc định tương thích cú pháp Bash `<<<` | Có cú pháp và cơ chế riêng theo phiên bản | Kiểm tra tài liệu của đúng shell |
| **PowerShell** | Không có `<<<` như Bash | Không có here-document `<<MARKER` của POSIX | Dùng `@' ... '@` / `@" ... "@` để tạo chuỗi nhiều dòng |
| **Command Prompt** | Không có | Không có | Dùng pipe, tệp hoặc công cụ tạo stdin |

**Không suy luận dựa trên cửa sổ terminal:** Bash, PowerShell, `sh` hoặc một shell chạy trong WSL/container có thể xuất hiện trong cùng một IDE. Cú pháp phải phù hợp **trình thông dịch thực sự phân tích script**.

## 10. Thay thế `<<<` khi cần chạy với POSIX `sh`

Nếu một script cần chạy dưới `/bin/sh`, thay Bash here-string:

```bash
grep -n beta <<< "$message"
```

bằng cách dùng `printf`/pipe:

```sh
message='alpha beta'
printf '%s\n' "$message" | grep -n beta
```

Hoặc với khối nội dung cố định trong script:

```sh
grep -n beta <<'END_INPUT'
alpha
beta
gamma
END_INPUT
```

`printf '%s\n' "$message"` gần mục đích thông thường của `<<<` vì cũng thêm một LF. Nếu **không muốn** thêm LF, sử dụng `printf '%s' "$message"`.

Một khác biệt cần nhớ khi đổi sang pipeline: trong một số shell, các thành phần pipeline chạy trong subshell. Vì vậy, các biến shell được thay đổi trong một vòng đọc là phần tử của pipeline có thể không giữ giá trị sau khi pipeline kết thúc. Mã thoát của pipeline cũng không nhất thiết phản ánh mọi lệnh đã thất bại. Khi độ tin cậy quan trọng, hãy kiểm tra cả dữ liệu lẫn trạng thái.

## 11. PowerShell: here-string là giá trị chuỗi nhiều dòng

Trong PowerShell, từ **here-string** chỉ cú pháp **tạo một chuỗi nhiều dòng**, không phải phép chuyển hướng stdin `<<<` như Bash.

Here-string **nguyên văn** (*literal*) có dấu mở `@'` và dấu kết `'@`:

```powershell
$payload = @'
alpha
beta
gamma
'@

Write-Output $payload
```

PowerShell tạo một giá trị chuỗi trong biến `$payload`. Gọi `Write-Output` là **bước riêng để xuất chuỗi**, không phải một phần bắt buộc trong cú pháp here-string.

Một điểm quan trọng: here-string nguyên văn không nội suy biến:

```powershell
$name = 'Linh'
$literal = @'
Xin chào, $name
Đường dẫn: C:\Reports\report[1].txt
'@

Write-Output $literal
```

Kết quả vẫn chứa chính xác đoạn `$name` thay vì thay bằng `Linh`. Backslash trong đường dẫn Windows cũng không phải ký tự escape chung của chuỗi PowerShell.

Quy tắc cú pháp thực hành:

1. Dấu mở `@'` phải được theo sau ngay bằng **xuống dòng**.
2. Các dòng tiếp theo là **nội dung**, không cần escape dấu nháy đơn/nháy kép như chuỗi một dòng thông thường.
3. Đặt `'@` trên một dòng riêng, ở đầu dòng để tương thích tốt với nhiều phiên bản PowerShell.
4. Đừng mặc định ký tự xuống dòng sát dấu kết luôn thuộc giá trị chuỗi; hãy kiểm tra giá trị thực tế khi yêu cầu chính xác.

Here-string là cách viết mã nguồn thuận tiện cho văn bản nhiều dòng, không phải “chức năng luôn tự cấp stdin cho chương trình”.

## 12. Here-string mở rộng trong PowerShell

PowerShell còn có here-string **mở rộng** (*expandable*) bằng cặp `@"` và `"@`. Nó nội suy biến và subexpression:

```powershell
$name = 'Linh'
$count = 2

$message = @"
Xin chào, $name!
Số mục tiếp theo: $($count + 1)
"@

Write-Output $message
```

Kết quả hiển thị:

```text
Xin chào, Linh!
Số mục tiếp theo: 3
```

| Dạng | Có nội suy `$name`? | Ứng dụng thường gặp |
| --- | --- | --- |
| `@' ... '@` | Không | Mẫu văn bản nguyên trạng, JSON có khóa chứa `$`, regex |
| `@" ... "@` | Có | Báo cáo hoặc thông điệp nhiều dòng chứa dữ liệu động |

Trong chuỗi mở rộng, khi cần **truy cập thuộc tính** hoặc tính toán, dùng `$($object.Property)` hoặc `$($value + 1)`. Không mặc định `$object.Property` được PowerShell hiểu là cả phép truy cập thuộc tính khi nội suy đơn giản.

Chú ý: `$(...)` trong PowerShell là **subexpression**, không mang hoàn toàn cùng ngữ nghĩa với `$(command)` trong Bash.

## 13. Cấp here-string PowerShell cho stdin của chương trình

Tạo một giá trị chuỗi và **gửi vào stdin** là hai thao tác riêng biệt. Ví dụ với chương trình Python được gọi từ PowerShell:

```powershell
$payload = @'
alpha
error: failed
omega
'@

$payload | python -c 'import sys; print(repr(sys.stdin.read()))'
```

Python đọc stdin rồi in biểu diễn chuỗi thực tế đã nhận. Đây là một phép kiểm tra tốt vì sẽ thể hiện các ký tự `\r` và `\n` dưới dạng biểu diễn dễ quan sát.

Tuy nhiên, **không bảo đảm byte-for-byte** giống việc Bash dùng `<<<`. PowerShell có pipeline truyền **đối tượng** giữa các cmdlet, và khi gửi dữ liệu vào một **chương trình native**, PowerShell phải chuyển chuỗi/đối tượng thành văn bản trên stdin. Quy tắc encoding và newline phụ thuộc phiên bản, nền tảng và chế độ thực thi.

Nếu chỉ xử lý nội dung **ngay trong PowerShell**, đôi khi không cần stdin hay chương trình ngoài:

```powershell
$payload = @'
alpha
error: failed
omega
'@

$payload -match 'error'
```

Toán tử `-match` trả `True`, vì PowerShell trực tiếp kiểm tra chuỗi. Việc chọn cmdlet/thao tác chuỗi hay pipe đến native program phải dựa trên API của công cụ bạn cần sử dụng.

Nếu chương trình yêu cầu dữ liệu nguyên vẹn từ một tệp, hãy ưu tiên đọc/ghi tệp bằng API thích hợp. Dùng `Set-Content` phải lưu ý chính sách encoding, BOM và newline của phiên bản PowerShell; khi cần đúng byte, phải kiểm tra bằng API byte ở đầu nhận.

## 14. Không có phép đổi cú pháp 1–1 từ Bash sang PowerShell

Lệnh Bash:

```bash
grep error <<< "$payload"
```

**không** thể chỉ thay tên biến rồi giữ `<<<` nguyên dạng trong PowerShell:

```powershell
# Sai nếu mong cú pháp Bash here-string:
# grep error <<< $payload
```

Hãy xác định ý định:

- Nếu chỉ cần một mẫu văn bản nhiều dòng trong PowerShell, dùng `@' ... '@` hoặc `@" ... "@`.
- Nếu cần xử lý một chuỗi bằng PowerShell, có thể dùng phương thức chuỗi, `-match` hoặc `Select-String`.
- Nếu cần chương trình ngoài đọc stdin, dùng pipeline hoặc API tiến trình có `StandardInput`.
- Nếu dữ liệu là tệp hoặc luồng nhị phân phải giữ byte chính xác, tránh đưa qua biểu diễn chuỗi nếu không cần thiết.

Ví dụ kiểm tra nội dung bằng PowerShell:

```powershell
$payload = 'alpha error omega'
$payload | Select-String -Pattern 'error'
```

`Select-String` hoạt động theo quy tắc cmdlet PowerShell và pipeline đối tượng; không nên cho rằng nó có **mọi** hành vi/đối số hoặc mã thoát giống tiện ích `grep` trên Unix.

## 15. So sánh newline và encoding giữa Bash và PowerShell

Đối với Bash `<<<`, quy tắc **thêm LF cuối** là một phần đặc trưng của cú pháp. Với PowerShell, phải phân biệt ba lớp:

1. Các ký tự thật sự nằm trong giá trị chuỗi của here-string.
2. Cách `Write-Output` hoặc cmdlet khác biểu diễn chuỗi trên stdout/pipeline.
3. Các byte PowerShell ghi vào stdin khi đầu nhận là **chương trình native**.

Ví dụ xem mã ký tự trong PowerShell:

```powershell
$text = @'
A
B
'@

Write-Output "Độ dài: $($text.Length)"
$text.ToCharArray() |
    ForEach-Object { 'U+{0:X4}' -f [int][char]$_ }
```

Ký tự **CR** có mã `U+000D`, ký tự **LF** có mã `U+000A`. Sử dụng kết quả đo thay vì giả định giá trị here-string luôn có một LF cuối giống Bash.

Trong khi đó, khi Python native đọc dữ liệu gửi từ pipeline PowerShell:

```powershell
$text | python -c 'import sys; print(sys.stdin.buffer.read())'
```

chương trình Python cho thấy **byte stdin** mà nó nhận. Nếu so sánh trên Windows PowerShell 5.1 và PowerShell hiện đại, bạn có thể thấy khác biệt về mã hóa và xuống dòng; đừng dựa vào hình thức hiển thị terminal để kết luận hai đầu vào giống hệt.

## 16. Hai phép mở rộng ngược chiều nhau trong Bash: `$(...)` và `<<<`

Trong Bash:

- **Command substitution** `$(command)` loại bỏ **tất cả LF liên tiếp ở cuối** stdout được thu.
- **Here-string** `<<< word` thêm **một LF mới** sau khi mở rộng `word`.

Ví dụ:

```bash
printf 'A\n\n' | od -An -tx1

# Hai LF cuối bị command substitution xóa;
# here-string thêm lại đúng một LF:
cat <<< "$(printf 'A\n\n')" | od -An -tx1
```

Kết quả:

```text
 41 0a 0a
 41 0a
```

Do đó, lệnh `cat <<< "$(cat file)"` **không** sao chép chính xác dữ liệu của tệp: các LF cuối có thể bị mất trong command substitution rồi được thay bằng một LF do here-string thêm vào.

Để chuyển nội dung tệp nguyên vẹn tới chương trình đọc stdin:

```bash
some_command < "./input.txt"
```

Hoặc nếu đầu vào đến từ chương trình khác:

```bash
producer | some_command
```

Khi cần độ chính xác từng byte, kiểm tra đường truyền và tránh trung gian bằng biến Bash, vốn không thể lưu byte NUL.

## 17. Here-string để thử lệnh `read` trong Bash

Here-string phù hợp để thử cách một script đọc **một dòng**:

```bash
IFS= read -r line <<< 'tên có khoảng trắng\c'
printf 'Đã đọc: <%s>\n' "$line"
```

Kết quả:

```text
Đã đọc: <tên có khoảng trắng\c>
```

`IFS=` yêu cầu `read` không loại bỏ khoảng trắng đầu/cuối theo quy tắc IFS, còn `-r` giữ backslash theo đúng dữ liệu thay vì xem đó là escape của `read`.

Với nhiều dòng, có thể dùng vòng lặp:

```bash
payload=$'alpha\nbeta'

while IFS= read -r line; do
  printf 'LINE=<%s>\n' "$line"
done <<< "$payload"
```

Trong ví dụ, hai dòng được xử lý. Nếu `payload` đã có LF cuối, `<<<` thêm một LF nữa và có thể tạo một **dòng rỗng bổ sung**. Nếu đếm dòng hoặc ghi dữ liệu chuẩn hóa, phải phân biệt dòng rỗng có nghĩa với dòng rỗng do cách chuyển hướng tạo ra.

## 18. Shell của script và shell của terminal có thể khác nhau

Lệnh `<<<` chạy trong phiên Bash tương tác không bảo đảm chạy được trong **một script có shebang `#!/bin/sh`**:

```bash
#!/usr/bin/env bash
grep -n error <<< "$message"
```

Ví dụ trên chủ đích yêu cầu Bash. Ngược lại:

```sh
#!/bin/sh
```

không cam kết trình thông dịch là Bash; `/bin/sh` có thể trỏ đến Dash hoặc một shell khác không hỗ trợ `<<<`.

Khi đang chạy trong Bash, bạn có thể kiểm tra:

```bash
printf 'Bash version: %s\n' "${BASH_VERSION-<not-bash>}"
```

Nhưng biến `$SHELL` thường chỉ mô tả shell đăng nhập mặc định, không phải bằng chứng tuyệt đối về **trình thông dịch của tác vụ đang chạy**. Trong PowerShell, có thể xem phiên bản bằng:

```powershell
$PSVersionTable.PSVersion
```

Trong IDE, Run/Debug, CI/CD, WSL, container hoặc SSH, mỗi tác vụ có thể chọn shell khác terminal bạn đang dùng. Nếu một script lỗi ở `<<<`, hãy xác định chính xác lệnh khởi chạy: `bash script.sh` hay `sh script.sh`, và shell đó chạy ở hệ điều hành nào.

## 19. Bảo mật và phạm vi phù hợp của here-string

Here-string chỉ là một cách cung cấp **dữ liệu**, không phải một biện pháp bảo mật:

- **Bí mật trong script/log:** Nội dung đặt trực tiếp trong command line hoặc mã nguồn có thể bị ghi vào lịch sử, repository hay log CI.
- **Không tự thực thi mã:** Một chuỗi chứa dấu `;` không thành lệnh mới chỉ vì được đưa cho `cat` qua stdin. Nhưng nếu bạn gửi nó cho `bash`, `eval` hoặc chương trình chủ động diễn giải mã, rủi ro thực thi vẫn còn.
- **Dữ liệu nhị phân:** Biến shell và here-string không phù hợp để chuyển mọi byte NUL hay dữ liệu nhị phân tùy ý.
- **Dữ liệu lớn:** Không nhất thiết nên gom nhiều megabyte dữ liệu vào biến chỉ để dùng `<<<`; pipe hoặc tệp thường phù hợp hơn.
- **Đúng chương trình:** Xác minh tên thực thi và `PATH` nếu lệnh có thể bị shadow bởi một chương trình trùng tên không tin cậy.
- **Đúng newline:** Nếu ứng dụng đòi hỏi nội dung giao thức chính xác, kiểm tra byte ở đầu nhận.

Ví dụ phân biệt dữ liệu với mã:

```bash
user_text='echo example'

# Chỉ gửi văn bản cho cat in ra:
cat <<< "$user_text"

# KHÔNG đưa mã từ nguồn không tin cậy cho shell thực thi:
# bash <<< "$user_text"
```

Nội dung không đáng tin cậy nên được xử lý như dữ liệu, và chương trình nhận phải được chọn theo hợp đồng an toàn của ứng dụng.

## 20. Quy trình chẩn đoán khi `<<<` không hoạt động

Khi một lệnh báo lỗi cú pháp, mất dấu xuống dòng hoặc đọc dữ liệu không đúng:

1. **Xác định shell:** Bash, `sh`/Dash, zsh, ksh, PowerShell hay Command Prompt?
2. **Xác định cú pháp:** `<<<` here-string Bash, `<<` here-document hay `@' ... '@` PowerShell string?
3. **Xác định kênh đầu vào:** ứng dụng cần stdin, một đối số, đường dẫn tệp hay biến môi trường?
4. **Kiểm tra quoting:** `word` có được mở rộng biến/command substitution? Delimiter here-document có được quote?
5. **Kiểm tra dữ liệu và newline:** dùng `od -An -tx1` trên Unix hoặc kiểm tra ký tự và byte ở đầu nhận.
6. **Kiểm tra pipeline thay thế:** liệu `printf ... | command` có thay đổi ngữ cảnh tiến trình, mã thoát hoặc cách xử lý dữ liệu không?
7. **Phân biệt lỗi thật với không có kết quả:** một lệnh như `grep` có thể trả mã `1` vì không có dòng khớp mà không phải lỗi cú pháp/chuyển hướng.
8. **Xác định môi trường chạy:** terminal, IDE, runner CI, WSL và container có dùng đúng shell dự kiến?
9. **Chọn hình thức phù hợp:** here-string cho chuỗi ngắn, here-document cho khối cố định, pipe cho luồng, tệp/API byte cho dữ liệu nguyên vẹn.

Ví dụ kiểm tra mã thoát trong Bash:

```bash
message='alpha error omega'

if grep -q 'error' <<< "$message"; then
  printf 'Có từ khóa\n'
else
  status=$?
  if (( status == 1 )); then
    printf 'Không có từ khóa\n'
  else
    printf 'grep gặp lỗi, mã %s\n' "$status" >&2
  fi
fi
```

Với `grep` thông dụng, `0` là tìm thấy, `1` là không tìm thấy, còn trạng thái khác thường báo lỗi. Phân biệt kết quả tìm kiếm với thất bại của cơ chế chuyển hướng.

## 21. Bài tập thực hành

**Bài 1 — Byte và LF.** Dự đoán kết quả `cat <<< 'Hi' | od -An -tx1` và `printf '%s' 'Hi' | od -An -tx1`. Vì sao một trường hợp có `0a`?

**Bài 2 — Chuỗi đã có LF.** Với `value=$'A\n'`, so sánh `printf '%s' "$value"` và `cat <<< "$value"`. Có bao nhiêu LF cuối trong từng kết quả?

**Bài 3 — Quoting.** Với `name='Linh'`, chạy `cat <<< 'Xin chào, $name'` và `cat <<< "Xin chào, $name"`. Giải thích sự khác biệt.

**Bài 4 — Kênh đầu vào.** So sánh `grep 'error' <<< 'error found'` và `grep 'error' 'error found'`. Trường hợp nào xem chuỗi là stdin, trường hợp nào xem là đường dẫn tệp?

**Bài 5 — POSIX `sh`.** Viết lại một lệnh có `<<<` bằng `printf '%s\n' "$message" | grep ...`. Nêu ít nhất một điểm khác biệt về pipeline hoặc mã thoát.

**Bài 6 — Heredoc.** Viết hai khối `<<END` và `<<'END'` chứa `Hello $USER`. Dự đoán đầu ra trước khi chạy.

**Bài 7 — PowerShell nguyên văn.** Tạo `@' ... '@` chứa `$name` và `C:\Reports\report[1].txt`, giải thích vì sao không nội suy.

**Bài 8 — PowerShell mở rộng.** Tạo `@" ... "@` chứa `$name` và `$($count + 1)` rồi so sánh kết quả với chuỗi nguyên văn.

**Bài 9 — Kiểm tra stdin native.** Pipe một PowerShell here-string vào Python dùng `sys.stdin.buffer.read()`. Xác định byte nhận và giải thích vì sao không được tự mặc định giống Bash `<<<`.

**Bài 10 — Hai phép xử lý LF.** So sánh `printf 'A\n\n'` với `cat <<< "$(printf 'A\n\n')"` bằng `od`. Bước nào bỏ LF và bước nào thêm LF?

**Bài 11 — Đúng trình thông dịch.** Script chạy được với `bash script.sh` nhưng lỗi với `sh script.sh` tại `<<<`. Hãy phân tích nguyên nhân và hai hướng sửa.

**Bài 12 — Chọn kênh dữ liệu.** Chọn công cụ phù hợp để gửi một chuỗi ngắn, một khối cấu hình nhiều dòng, một luồng dữ liệu lớn và một tệp nhị phân phải giữ byte nguyên vẹn. Giải thích tại sao không phải trường hợp nào cũng nên dùng here-string.

## 22. Ghi nhớ

- **Bash `command <<< word` đưa chuỗi vào stdin và thêm một LF cuối**; không bảo toàn byte nguyên vẹn.
- **Here-document `<<DELIMITER` khác here-string `<<<`**. POSIX `sh` hỗ trợ heredoc nhưng không yêu cầu `<<<`.
- **Quoting của delimiter heredoc** quyết định nội dung có được mở rộng biến hay không.
- **PowerShell here-string `@' ... '@` và `@" ... "@` tạo chuỗi nhiều dòng**, không phải toán tử stdin như Bash.
- **Muốn truyền chuỗi PowerShell tới stdin native**, cần một bước khác như pipeline hoặc API ghi `StandardInput`, đồng thời kiểm tra newline/encoding.
- **Bash, zsh, ksh, Dash, PowerShell và `cmd.exe` không chia sẻ một cú pháp here-string chuẩn chung**.
- **`$(command)` trong Bash loại bỏ LF cuối; `<<<` lại thêm một LF**, nên kết hợp có thể làm thay đổi nội dung.
- **Stdin, argv và biến môi trường là các kênh khác nhau**. Quoting đúng không thay thế việc chọn đúng đầu vào.
- **Không xem here-string là nơi lưu bí mật hoặc luồng nhị phân đáng tin cậy**, và không đưa dữ liệu không tin cậy tới trình thông dịch thực thi mã.

Hiểu here-string theo **đúng shell** giúp bạn lựa chọn cơ chế chuyển hướng phù hợp, tránh thêm/mất newline ngoài ý muốn và xây dựng script Bash–PowerShell dễ kiểm tra khi chạy trên máy cá nhân, IDE, container hoặc hệ thống CI/CD.
