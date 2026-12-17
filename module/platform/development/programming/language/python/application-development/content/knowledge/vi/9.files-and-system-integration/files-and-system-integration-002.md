# Đọc ghi văn bản, dữ liệu nhị phân, encoding và ký tự xuống dòng

> **Trọng tâm bài học:** Chọn đúng ranh giới giữa ký tự Unicode và byte khi ứng dụng Python đọc, ghi hoặc trao đổi tệp. **Nguyên tắc cốt lõi:** Khai báo rõ chế độ mở, encoding, chính sách lỗi và quy tắc xuống dòng; không âm thầm bỏ dữ liệu lỗi hoặc ghi đè dữ liệu cần bảo toàn.

## Mục tiêu học tập

- Phân biệt `str`, `bytes` và chọn text hoặc binary theo yêu cầu xử lý nội dung hay bảo toàn byte.
- Thiết lập `mode`, `encoding`, `errors` và `newline` để tạo đầu ra có định dạng xác định trên các hệ điều hành.
- Xử lý lỗi mã hóa, giải mã và I/O mà không biến kết quả dở dang thành kết quả thành công.
- Thiết kế luồng đọc theo khối, tránh cắt giữa ký tự nhiều byte và tránh đọc toàn bộ đầu vào không giới hạn.
- Kiểm chứng bằng byte các trường hợp BOM, xuống dòng hỗn hợp, tệp rỗng và đích đã tồn tại.

Một ứng dụng Python có thể đọc tệp cấu hình, xuất báo cáo, lưu nội dung tải xuống hoặc trao đổi dữ liệu với một công cụ hệ thống khác. Những thao tác này đều đi qua byte trên thiết bị lưu trữ, nhưng ứng dụng không phải lúc nào cũng nên làm việc trực tiếp với byte. Chọn sai chế độ mở tệp có thể làm hỏng ảnh; chọn sai encoding có thể làm sai tiếng Việt; xử lý xuống dòng không đúng có thể tạo báo cáo khác nhau giữa các hệ điều hành.

Bài này tập trung vào hợp đồng đọc ghi của ứng dụng: dữ liệu là văn bản hay nhị phân, ai quyết định encoding, xuống dòng được giữ hay chuẩn hóa, và ứng dụng phản ứng thế nào khi dữ liệu không hợp lệ. Các nguyên tắc áp dụng cho công cụ dòng lệnh, tác vụ nền và dịch vụ web Python. Khi ví dụ mở đường dẫn tương đối, đường dẫn được tính từ thư mục làm việc hiện tại của tiến trình, không tự động từ thư mục chứa mã nguồn.

## 1. Hai cách nhìn cùng một tệp: ký tự và byte

Tệp thông thường lưu một dãy byte. Với tệp văn bản, một quy ước mã hóa chuyển dãy byte đó thành chuỗi ký tự Unicode để chương trình xử lý.

```text
Đọc văn bản:
byte trong tệp → giải mã bằng encoding → str trong Python

Ghi văn bản:
str trong Python → mã hóa bằng encoding → byte trong tệp

Đọc/ghi nhị phân:
byte trong tệp ↔ bytes trong Python
```

Trong Python:

- `str` biểu diễn văn bản Unicode, chẳng hạn `"Hà Nội"`.
- `bytes` biểu diễn các byte, chẳng hạn `b"PNG"` hoặc `b"\x00\xff"`.
- `bytearray` cũng chứa byte nhưng có thể thay đổi tại chỗ; thường dùng khi cần sửa bộ đệm nhị phân.
- Encoding là quy tắc chuyển giữa `str` và byte, không phải thuộc tính tự suy ra đáng tin cậy từ đuôi tệp.

```python
message = "Xin chào\n"
encoded = message.encode("utf-8")
restored = encoded.decode("utf-8")

assert isinstance(message, str)
assert isinstance(encoded, bytes)
assert restored == message
```

Số ký tự và số byte không nhất thiết bằng nhau. `len("é")` là `1`, còn `len("é".encode("utf-8"))` là `2`. Ngay cả số phần tử Unicode của chuỗi cũng không luôn bằng số ký tự mà mắt người thấy: chữ có dấu có thể được biểu diễn bằng một ký tự dựng sẵn hoặc một chữ kết hợp với dấu. Vì vậy, giới hạn dung lượng tệp nên tính bằng byte; giới hạn độ dài trường văn bản cần xác định rõ quy tắc riêng.

| Nhu cầu | Chế độ phù hợp | Giá trị khi đọc | Giá trị khi ghi |
|---|---|---|---|
| Tệp cấu hình, báo cáo, log văn bản | Text | `str` | `str` |
| Ảnh, PDF, ZIP, nội dung tải xuống nguyên bản | Binary | `bytes` | Đối tượng dạng byte như `bytes` |
| Sao chép và giữ nguyên mọi byte | Binary | `bytes` | Byte chưa bị giải mã hoặc sửa đổi |
| Chuyển encoding hoặc chuẩn hóa xuống dòng | Text, với quy tắc tường minh | `str` | `str` được mã hóa lại |

Không dùng `str(raw_bytes)` để giải mã: kết quả là dạng biểu diễn như `"b'abc'"`, không phải văn bản đã được giải mã theo encoding. Muốn chuyển đổi, dùng `decode()` hoặc lớp đọc văn bản có `encoding` phù hợp.

Sơ đồ quyết định ở ranh giới I/O:

```mermaid
flowchart TD
    A["Đầu vào và hợp đồng tệp"] --> B{"Cần giữ nguyên mọi byte?"}
    B -->|Có| C["Đọc rb theo khối byte"]
    C --> D["Ghi xb và đối chiếu byte"]
    B -->|Không| E["Xác định encoding và chính sách BOM"]
    E --> F["Đọc text với errors=strict và newline đã chọn"]
    F --> G{"Giải mã hợp lệ?"}
    G -->|Không| H["Báo lỗi và dọn đầu ra dở dang"]
    G -->|Có| I["Xử lý str và ghi encoding đầu ra"]
    I --> J["Kiểm tra byte đầu ra và công bố thành công"]
```

Nhánh text chỉ chuẩn hóa xuống dòng khi hợp đồng yêu cầu; nhánh binary không thực hiện bước giải mã. Nút dọn đầu ra chỉ áp dụng cho tệp do tác vụ hiện tại tạo, không xóa đích cũ.

## 2. Mở tệp đúng chế độ và quản lý vòng đời

Hàm tích hợp `open()` và `Path.open()` đều cung cấp đối tượng tệp. Đặt thao tác trong `with` để tệp được đóng cả khi khối xử lý phát sinh ngoại lệ.

```python
from pathlib import Path

source = Path("input.txt")

with source.open("r", encoding="utf-8") as stream:
    text = stream.read()

# stream đã đóng; biến text vẫn dùng được.
print(text)
```

### 2.1. Ý nghĩa các mode thường gặp

| Mode | Đọc | Ghi | Nếu tệp chưa có | Nếu tệp đã có |
|---|---|---|---|---|
| `r` | Có | Không | Lỗi | Đọc từ đầu |
| `w` | Không | Có | Tạo mới | Xóa nội dung cũ ngay khi mở thành công |
| `a` | Không | Có | Tạo mới | Thêm dữ liệu ở cuối |
| `x` | Không | Có | Tạo mới | Lỗi, không ghi đè |
| `r+` | Có | Có | Lỗi | Không cắt ngắn tệp, con trỏ bắt đầu ở đầu |
| `w+` | Có | Có | Tạo mới | Cắt ngắn tệp như `w` |

Thêm `b` cho nhị phân, chẳng hạn `rb`, `wb`, `xb`; thêm `t` cho văn bản nếu muốn ghi rõ, chẳng hạn `rt`. Nếu không có `b`, chế độ mặc định là văn bản. Dấu `+` cho phép cập nhật cả đọc lẫn ghi, không có nghĩa là “thêm vào cuối”. Với người mới, tách bước đọc và bước ghi thường dễ kiểm soát hơn việc cập nhật tại chỗ.

Điểm quan trọng nhất: `w` có thể làm mất dữ liệu ngay lúc mở, trước khi lệnh `write()` chạy. Không mở một tệp bằng `w` chỉ để kiểm tra quyền truy cập. Khi đầu ra phải là tệp mới, `x` thể hiện đúng yêu cầu và tránh ghi đè ngoài ý muốn.

```python
from pathlib import Path

report = Path("report-new.txt")

with report.open("x", encoding="utf-8", newline="\n") as stream:
    stream.write("Báo cáo xử lý\n")
    stream.write("Trạng thái: hoàn tất\n")
```

Ví dụ cố ý dùng `x`: chạy lại khi `report-new.txt` đã tồn tại sẽ nhận `FileExistsError`. Nếu ứng dụng cho phép thay thế kết quả cũ, cần quyết định rõ chính sách ghi đè thay vì âm thầm chuyển sang `w`.

### 2.2. `write()`, `writelines()` và xuống dòng

`write()` không tự thêm ký tự xuống dòng. Trong chế độ văn bản, nó trả về số ký tự đã được chấp nhận ghi, không phải số byte cuối cùng trên đĩa.

```python
with open("tasks-new.txt", "x", encoding="utf-8", newline="\n") as stream:
    count = stream.write("Tác vụ A\n")
    stream.writelines(["Tác vụ B\n", "Tác vụ C\n"])
```

`writelines()` cũng không tự chèn dấu phân cách giữa các phần tử. Nếu đưa vào `["A", "B"]`, nội dung sẽ là `AB`, không phải hai dòng. Có thể dùng `print(..., file=stream)` nếu muốn hành vi thêm xuống dòng quen thuộc:

```python
with open("summary-new.txt", "x", encoding="utf-8", newline="\n") as stream:
    print("Số bản ghi:", 12, file=stream)
```

Đóng tệp sẽ đẩy bộ đệm của đối tượng tệp xuống hệ thống bên dưới. `flush()` cũng làm việc với bộ đệm này, nhưng không đồng nghĩa với cam kết dữ liệu đã bền vững trên thiết bị lưu trữ sau mất điện. Ghi thay thế an toàn và bảo đảm độ bền là những yêu cầu riêng. Tương tự, chế độ `a` không tự giải quyết điều phối nhiều tiến trình cùng ghi một báo cáo hoặc log.

## 3. Đọc văn bản mà không làm mất ý nghĩa dữ liệu

### 3.1. Đọc toàn bộ, đọc từng phần và duyệt từng dòng

```python
# Chỉ phù hợp khi kích thước đầu vào đã được kiểm soát.
with open("settings.txt", "r", encoding="utf-8") as stream:
    content = stream.read()
```

`read()` không có đối số đọc phần còn lại của tệp vào bộ nhớ. Điều này thuận tiện cho cấu hình nhỏ, nhưng không phù hợp với tệp tải lên hoặc log có kích thước không giới hạn.

```python
# Xử lý tuần tự, không tạo danh sách chứa toàn bộ các dòng.
with open("events.txt", "r", encoding="utf-8") as stream:
    for line_number, line in enumerate(stream, start=1):
        if line.startswith("ERROR:"):
            print(line_number, line, end="")
```

Duyệt từng dòng giảm nhu cầu bộ nhớ so với đọc toàn bộ, nhưng một dòng duy nhất vẫn có thể rất dài. Ứng dụng nhận dữ liệu không tin cậy cần giới hạn dung lượng đầu vào và độ dài bản ghi theo hợp đồng, không chỉ thay `read()` bằng vòng `for`.

Có thể đọc văn bản theo khối ký tự:

```python
with open("large.txt", "r", encoding="utf-8") as stream:
    while True:
        chunk = stream.read(8192)
        if chunk == "":
            break
        # Xử lý chunk tại đây; ranh giới khối không phải ranh giới dòng.
```

Ở chế độ text, `read(8192)` yêu cầu tối đa 8192 ký tự, không phải 8192 byte. Lớp văn bản chịu trách nhiệm giữ lại byte của ký tự nhiều byte chưa đọc đủ. Ngược lại, ở chế độ binary, `read(8192)` trả về tối đa 8192 byte.

`readlines()` tạo danh sách từ các dòng còn lại. Nó không phải giải pháp tiết kiệm bộ nhớ cho tệp lớn. `readline()` đọc một dòng và thường giữ ký tự kết thúc dòng trong kết quả; `""` biểu thị đã hết tệp. Một dòng trống có ký tự xuống dòng vẫn là dữ liệu, chẳng hạn `"\n"`, không phải hết tệp.

### 3.2. Đừng dùng `strip()` nếu chỉ muốn bỏ dấu xuống dòng

```python
line = "  mã hàng A  \n"

assert line.strip() == "mã hàng A"
assert line.removesuffix("\n") == "  mã hàng A  "
```

`strip()` xóa khoảng trắng ở cả đầu và cuối, có thể làm hỏng nội dung cần bảo toàn. `removesuffix()` có từ Python 3.9; nếu cần hỗ trợ bản cũ hơn, có thể kiểm tra `line.endswith("\n")` rồi dùng `line[:-1]`.

Ví dụ trên giả định văn bản đã được đọc với `newline=None`, nên các kiểu kết thúc dòng thông thường đã thành `\n`. Nếu đang giữ nguyên `\r\n`, phải xử lý cả cặp theo hợp đồng. `rstrip("\r\n")` xóa mọi ký tự `\r` hoặc `\n` liên tiếp ở cuối, chứ không chỉ đúng một dấu kết thúc dòng; chỉ dùng khi đó thực sự là điều mong muốn.

## 4. Encoding là một phần của giao diện dữ liệu

### 4.1. Chọn encoding tường minh

Nên ghi rõ `encoding` khi đọc ghi văn bản ứng dụng. Nếu bỏ qua, encoding mặc định phụ thuộc cấu hình Python và môi trường chạy. Một chương trình chạy đúng trên máy phát triển vẫn có thể lỗi khi chạy thành tác vụ nền hoặc đưa sang máy chủ khác.

Cách sao chép văn bản có kiểm soát đầu ra là:

```python
from pathlib import Path

text = Path("message.txt").read_text(encoding="utf-8")
with Path("message-copy-new.txt").open(
    "x", encoding="utf-8", newline="\n"
) as destination:
    destination.write(text)
```

Dùng UTF-8 cho định dạng mới do ứng dụng kiểm soát là lựa chọn đơn giản để trao đổi văn bản đa ngôn ngữ. Nếu tích hợp với hệ thống cũ yêu cầu encoding khác, tuân theo thông số của hệ thống đó ở ranh giới nhập/xuất; bên trong ứng dụng vẫn xử lý bằng `str`.

Đuôi `.txt` hay `.csv` không cho biết chắc encoding. Tương tự, một tệp giải mã được bằng encoding nào đó chưa chứng minh encoding đó đúng: nhiều bảng mã một byte có thể chấp nhận cùng dãy byte nhưng cho ra ký tự khác nhau.

### 4.2. Lỗi giải mã và lỗi mã hóa là hai hướng khác nhau

```python
# Byte không hợp lệ khi được hiểu là UTF-8.
raw = b"\xff"
# raw.decode("utf-8")  # UnicodeDecodeError

# ASCII không biểu diễn được chữ có dấu này.
text = "Tiếng Việt"
# text.encode("ascii")  # UnicodeEncodeError
```

- `UnicodeDecodeError`: byte đầu vào không hợp lệ đối với encoding đã chọn.
- `UnicodeEncodeError`: encoding đầu ra không biểu diễn được một phần văn bản.
- Văn bản sai nhưng không có ngoại lệ: có thể đang dùng nhầm encoding vẫn chấp nhận được các byte đó. Đây thường được gọi là văn bản lỗi hiển thị do giải mã sai, hoặc *mojibake*.

Không “sửa” mọi lỗi bằng cách đổi encoding sang `latin-1`. Encoding này ánh xạ được toàn bộ giá trị byte, nên giải mã thành công không có nghĩa là nội dung đã đúng. Hãy kiểm tra hợp đồng nguồn dữ liệu, cấu hình bộ xuất và một mẫu có ký tự đặc trưng.

### 4.3. Chính sách `errors`

Mặc định `errors="strict"` báo lỗi khi không thể chuyển đổi đúng. Đây thường là lựa chọn thích hợp cho dữ liệu cấu hình, số liệu nghiệp vụ và dữ liệu cần nhập chính xác.

| Chính sách | Hành vi chính | Lưu ý |
|---|---|---|
| `strict` | Dừng và ném ngoại lệ | Không âm thầm biến đổi dữ liệu không hợp lệ |
| `replace` | Thay phần không chuyển đổi được | Khi giải mã thường chèn `�`; dữ liệu gốc không còn nguyên vẹn |
| `ignore` | Bỏ phần không chuyển đổi được | Có thể xóa mất dữ liệu mà người dùng không nhận ra |
| `surrogateescape` | Giữ một số byte giải mã lỗi dưới dạng ký tự surrogate | Dùng cho tích hợp hệ thống đặc thù, không phải Unicode sạch để xuất đi tùy ý |

```python
raw = b"A\xffB"

assert raw.decode("utf-8", errors="replace") == "A�B"
assert raw.decode("utf-8", errors="ignore") == "AB"
```

`replace` phù hợp cho bản xem trước khi người dùng chỉ cần quan sát nội dung và đã được báo rằng có lỗi. Không nên lưu đè bản gốc từ bản xem trước đó. `ignore` có thể biến mã định danh này thành mã khác hoặc nối hai đoạn văn bản vốn bị phân cách bởi byte lỗi.

`surrogateescape` hữu ích khi cần đi qua giao diện văn bản nhưng vẫn hoàn nguyên các byte chưa giải mã được, với cùng encoding và cơ chế xử lý lỗi. Các surrogate đó không phù hợp để gửi thẳng sang mọi API, bộ mã hóa UTF-8 nghiêm ngặt hoặc hệ thống lưu trữ khác. Nếu mục tiêu là bảo toàn tùy ý mọi byte, chọn binary thay vì dựa vào cơ chế này.

### 4.4. BOM và chuẩn hóa Unicode

Một số tệp UTF-8 có BOM ở đầu, là ba byte `EF BB BF`. BOM không bắt buộc với UTF-8 và không phải nội dung văn bản người dùng thường muốn xử lý.

```python
# Chấp nhận UTF-8 có hoặc không có BOM ở đầu và không đưa BOM vào chuỗi.
with open("supplier.txt", "r", encoding="utf-8-sig") as stream:
    text = stream.read()
```

Đọc bằng `utf-8` thông thường có thể giữ BOM thành ký tự `\ufeff` ở đầu chuỗi, làm tên cột đầu tiên hoặc khóa đầu tiên không khớp kỳ vọng. Khi ghi tệp mới bằng `utf-8-sig`, lớp mã hóa thêm BOM. Chỉ chọn nó khi bên nhận cần; không thêm BOM vào mọi đầu ra như một biện pháp “chữa lỗi font”. UTF-16 và UTF-32 có các vấn đề thứ tự byte và BOM riêng; cần biết rõ định dạng nguồn thay vì chỉ thử lần lượt nhiều encoding.

Encoding cũng không đồng nghĩa với chuẩn hóa Unicode. Hai chuỗi nhìn giống nhau có thể có biểu diễn tổ hợp khác nhau:

```python
import unicodedata

composed = "é"
decomposed = "e\u0301"

assert composed != decomposed
assert unicodedata.normalize("NFC", decomposed) == composed
```

Chỉ chuẩn hóa khi yêu cầu so sánh hoặc lưu trữ đã quy định. Chuẩn hóa là biến đổi nội dung, không phải bước bắt buộc của thao tác đọc tệp; nó có thể không phù hợp với dữ liệu đang được kiểm tra chữ ký hoặc cần giữ nguyên bản.

## 5. Ký tự xuống dòng: đọc giống nhau hay giữ nguyên?

Các kiểu kết thúc dòng thường gặp gồm:

- LF: `\n`, một byte `0A` trong UTF-8.
- CRLF: `\r\n`, hai byte `0D 0A` trong UTF-8.
- CR: `\r`, gặp trong một số dữ liệu cũ.

LF thường gắn với hệ Unix, CRLF thường gắn với Windows, nhưng không được dùng hệ điều hành đang chạy để đoán chắc định dạng một tệp cụ thể. Một tệp cũng có thể trộn nhiều kiểu xuống dòng.

Tham số `newline` điều khiển lớp văn bản. Nó độc lập với encoding: encoding quyết định chuyển ký tự thành byte; `newline` quyết định nhận diện hoặc chuyển đổi một số ký tự xuống dòng.

### 5.1. Khi đọc

| `newline` | Cách nhận diện kết thúc dòng | Dữ liệu trả về |
|---|---|---|
| `None` mặc định | Nhận `\n`, `\r`, `\r\n` | Chuyển các kiểu trên thành `\n` |
| `""` | Nhận `\n`, `\r`, `\r\n` | Giữ nguyên ký tự kết thúc dòng |
| `"\n"`, `"\r"` hoặc `"\r\n"` | Chỉ chuỗi được chỉ định kết thúc dòng | Không chuyển đổi xuống dòng |

Giả sử byte đầu vào là `b"A\r\nB\rC\n"`:

```python
with open("mixed.txt", "r", encoding="utf-8", newline=None) as stream:
    normalized = stream.read()
# normalized == "A\nB\nC\n"

with open("mixed.txt", "r", encoding="utf-8", newline="") as stream:
    preserved = stream.read()
# preserved == "A\r\nB\rC\n"
```

`newline=None` hữu ích cho ứng dụng xử lý các dòng logic bất kể tệp đến từ đâu. `newline=""` phù hợp khi cần quan sát hoặc bảo toàn cách xuống dòng trong khi vẫn giải mã văn bản. Nó không làm thao tác đọc trở thành binary và cũng không tự bảo đảm toàn bộ byte giữ nguyên nếu còn thay đổi encoding hoặc nội dung.

Sau khi đọc, thuộc tính `stream.newlines` có thể cho biết các loại dấu kết thúc dòng đã gặp: `None`, một chuỗi hoặc một tuple nhiều chuỗi. Nó phản ánh những gì lớp đọc đã quan sát, không phải thông số được khai báo trong định dạng, cũng không thay thế kiểm tra đầu vào đầy đủ.

### 5.2. Khi ghi

| `newline` | Khi `write()` nhận ký tự `\n` |
|---|---|
| `None` | Chuyển sang dấu phân cách dòng của nền tảng chạy |
| `""` hoặc `"\n"` | Không chuyển đổi |
| `"\r"` hoặc `"\r\n"` | Chuyển sang chuỗi được chỉ định |

Nếu muốn đầu ra UTF-8 với LF ổn định trên mọi nền tảng:

```python
with open("portable-new.txt", "x", encoding="utf-8", newline="\n") as stream:
    stream.write("Dòng một\nDòng hai\n")
```

Nếu bên nhận yêu cầu CRLF:

```python
with open("windows-new.txt", "x", encoding="utf-8", newline="\r\n") as stream:
    stream.write("Dòng một\nDòng hai\n")
```

Trong ví dụ thứ hai, mã ứng dụng vẫn tạo các dòng bằng `\n`; lớp tệp chịu trách nhiệm chuyển thành `\r\n`. Không tạo sẵn `\r\n` rồi lại yêu cầu chuyển `\n` thành `\r\n`, vì có thể tạo `\r\r\n`.

Đặt `newline="\n"` không xóa ký tự `\r` đã có trong chuỗi. Muốn chuẩn hóa dữ liệu cũ, hãy đọc với `newline=None` rồi ghi với quy tắc đầu ra đã chọn, hoặc biến đổi có chủ đích theo định dạng.

### 5.3. Thư viện định dạng có thể tự quản lý xuống dòng

Khi dùng mô-đun `csv`, mở tệp với `newline=""` để mô-đun tự quản lý xuống dòng. Một ô CSV có thể chứa xuống dòng bên trong dấu nháy; vì vậy, một dòng vật lý không luôn là một bản ghi.

```python
import csv

with open("inventory-new.csv", "x", encoding="utf-8", newline="") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["Mã", "Ghi chú"])
    writer.writerow(["A01", "Kiểm tra\nlại nhãn"])
```

Ở đây `lineterminator` quyết định dấu kết thúc bản ghi của bộ ghi CSV; `newline=""` ngăn lớp văn bản thực hiện một lần chuyển đổi xuống dòng nữa. Không tự tách CSV bằng `split("\n")` hoặc `split(",")`.

## 6. Dữ liệu nhị phân: không giải mã khi không cần

Dùng binary cho ảnh, tệp nén, PDF và nội dung mà ứng dụng phải bảo toàn từng byte. Không truyền `encoding`, `errors` hoặc `newline` vào `open()` trong chế độ binary.

```python
from pathlib import Path

source = Path("input.bin")
destination = Path("copy-new.bin")

with source.open("rb") as incoming, destination.open("xb") as outgoing:
    while True:
        chunk = incoming.read(64 * 1024)
        if not chunk:
            break
        outgoing.write(chunk)
```

Với tệp thông thường dạng blocking được `open()` tạo ra, bộ ghi có bộ đệm xử lý việc ghi khối hoặc báo lỗi; không nên suy rộng đoạn mã này cho socket hoặc luồng raw không blocking, nơi thao tác ghi có thể cần xử lý số byte ghi được.

Binary không thay đổi `\r`, `\n`, byte `0x00` hay byte không hợp lệ với UTF-8. Trái lại, mở một ảnh bằng text có thể lỗi giải mã hoặc làm thay đổi byte nếu tiếp tục ghi sau khi xử lý lỗi.

Các phương thức `Path.read_bytes()` và `Path.write_bytes()` thuận tiện với dữ liệu nhỏ. Tuy nhiên, chúng đọc hoặc ghi toàn bộ nội dung; `write_bytes()` còn ghi đè tệp đã có. Nếu cần tránh ghi đè hoặc giới hạn bộ nhớ, dùng luồng với mode và kích thước khối tường minh như trên.

### 6.1. Không giải mã riêng từng khối byte tùy ý

```python
raw = "ế".encode("utf-8")
first = raw[:1]
rest = raw[1:]

# first.decode("utf-8") sẽ lỗi: ký tự UTF-8 này bị cắt giữa chừng.
assert (first + rest).decode("utf-8") == "ế"
```

Một lần đọc nhị phân không bảo đảm dừng đúng ranh giới ký tự. Nếu nguồn là tệp văn bản, dùng `open(..., encoding="utf-8")` rồi đọc theo khối ký tự. Nếu nguồn bắt buộc cấp byte theo khối, dùng bộ giải mã tăng dần (*incremental decoder*) để giữ trạng thái giữa các khối:

```python
import codecs

decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")

with open("input.txt", "rb") as stream:
    while True:
        block = stream.read(4096)
        if not block:
            break
        text_part = decoder.decode(block, final=False)
        # Xử lý text_part; có thể là chuỗi rỗng nếu đang chờ đủ byte.

    tail = decoder.decode(b"", final=True)
    # Xử lý tail; final=True cũng phát hiện ký tự cuối bị thiếu byte.
```

Bộ giải mã tăng dần ở đây chỉ giải quyết encoding. Nó không tự chuyển đổi CRLF thành LF hoặc ghép các khối thành bản ghi. Nếu yêu cầu có cả những việc đó, cần lớp xử lý riêng hoặc sử dụng luồng văn bản thích hợp.

### 6.2. Vị trí trong tệp không phải lúc nào cũng là chỉ số ký tự

Trong binary, `tell()` và `seek()` làm việc với vị trí byte. Trong text, lớp giải mã và chuyển đổi xuống dòng có trạng thái; giá trị `tell()` là mốc có thể dùng để quay lại, không nên coi là số thứ tự ký tự hoặc tự cộng trừ theo độ dài chuỗi.

```python
with open("notes.txt", "r", encoding="utf-8") as stream:
    stream.readline()
    bookmark = stream.tell()
    remaining = stream.read()

    stream.seek(bookmark)
    assert stream.read() == remaining
```

Muốn đọc lại toàn bộ, dùng `seek(0)`. Tránh nhảy đến một offset byte tùy ý trong text: vị trí đó có thể nằm giữa ký tự nhiều byte. Một số kiểu seek tương đối cũng bị giới hạn trong luồng văn bản.

## 7. Sản phẩm mẫu: chuẩn hóa tệp văn bản đầu vào

Giả sử một tác vụ nền nhận tệp văn bản từ hệ thống đối tác. Đặc tả yêu cầu:

1. Encoding nguồn phải được người vận hành khai báo, không tự đoán.
2. Đầu ra là UTF-8 không BOM, dùng LF.
3. Không tự sửa nội dung ngoài việc chuẩn hóa xuống dòng và chuyển encoding.
4. Không ghi đè nguồn hoặc tệp kết quả đã có.
5. Nếu gặp byte lỗi hoặc lỗi ghi, báo thất bại; không để tệp dở dang bị hiểu nhầm là kết quả hợp lệ.

**Dữ kiện ca mẫu:** đối tác gửi `partner-input.txt` có byte `b"\xef\xbb\xbf  A  \r\nB\rC\n"`, khai báo encoding `utf-8-sig`; đích `partner-normalized-new.txt` chưa tồn tại. Sản phẩm cần tạo có đúng byte `b"  A  \nB\nC\n"`: không BOM, dùng LF, vẫn giữ khoảng trắng hai bên `A`. Số ký tự trả về phải là `10`.

Mã dưới đây phù hợp cho tác vụ một tiến trình làm việc với đường dẫn trong thư mục do ứng dụng kiểm soát. Nó không phải cơ chế thay thế tệp nguyên tử hay biện pháp phòng chống mọi cuộc đua đường dẫn trong thư mục mà người khác có quyền ghi.

```python
from pathlib import Path


def normalize_text_file(
    source: Path,
    destination: Path,
    *,
    source_encoding: str,
) -> int:
    """Tạo tệp mới UTF-8/LF; trả về số ký tự đã ghi sau chuẩn hóa."""
    created = False
    total_characters = 0

    try:
        with source.open(
            "r",
            encoding=source_encoding,
            errors="strict",
            newline=None,
        ) as incoming:
            # 'x' không cho ghi đè tệp nguồn hay một kết quả đã tồn tại.
            with destination.open(
                "x",
                encoding="utf-8",
                errors="strict",
                newline="\n",
            ) as outgoing:
                created = True
                while True:
                    text = incoming.read(8192)
                    if text == "":
                        break
                    total_characters += outgoing.write(text)

    except BaseException:
        # Chỉ dọn tệp do lần gọi này đã tạo, không xóa tệp tồn tại từ trước.
        # Bắt BaseException chỉ nhằm dọn dẹp, rồi phát lại ngoại lệ ngay.
        if created:
            try:
                destination.unlink()
            except OSError:
                # Cần ghi nhận lỗi dọn dẹp ở lớp vận hành thực tế.
                # Không để nó che khuất lỗi chuyển đổi ban đầu.
                pass
        raise

    return total_characters
```

Cách gọi:

```python
from pathlib import Path

try:
    count = normalize_text_file(
        Path("partner-input.txt"),
        Path("partner-normalized-new.txt"),
        source_encoding="utf-8-sig",
    )
except FileExistsError:
    print("Tệp đích đã có; hãy chọn một đường dẫn kết quả mới.")
except UnicodeError:
    print("Không chuyển đổi được văn bản; kiểm tra encoding và dữ liệu nguồn.")
except LookupError:
    print("Tên encoding không được Python hỗ trợ.")
except OSError as error:
    print(f"Không hoàn tất thao tác tệp: {error}")
else:
    print(f"Đã ghi {count} ký tự vào tệp kết quả.")
```

`utf-8-sig` được chọn vì hợp đồng của nguồn này cho phép BOM; không phải vì nó giải mã được mọi loại tệp. Nếu nguồn được khai báo là UTF-16, truyền encoding đúng với đặc tả đó. Nếu cần bảo toàn BOM như dữ liệu hoặc giữ nguyên mọi byte, đây không phải tác vụ phù hợp.

Để có một ví dụ chạy độc lập, đặt hàm trên và đoạn kiểm chứng dưới đây trong cùng một tệp Python. Đoạn kiểm chứng tạo đầu vào, gọi hàm, đối chiếu sản phẩm rồi thử hai nhánh ngoại lệ trong thư mục tạm, không đụng vào dữ liệu thật:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root / "partner-input.txt"
    destination = root / "partner-normalized-new.txt"
    original = b"\xef\xbb\xbf  A  \r\nB\rC\n"
    source.write_bytes(original)

    count = normalize_text_file(
        source, destination, source_encoding="utf-8-sig"
    )
    expected = b"  A  \nB\nC\n"
    assert count == 10
    assert destination.read_bytes() == expected
    assert source.read_bytes() == original

    try:
        normalize_text_file(
            source, destination, source_encoding="utf-8-sig"
        )
    except FileExistsError:
        assert destination.read_bytes() == expected
    else:
        raise AssertionError("Phải từ chối ghi đè đích cũ")

    invalid = root / "invalid.txt"
    failed = root / "failed-new.txt"
    invalid.write_bytes(b"A\xffB")
    try:
        normalize_text_file(invalid, failed, source_encoding="utf-8")
    except UnicodeDecodeError:
        assert not failed.exists()
    else:
        raise AssertionError("Phải từ chối byte UTF-8 không hợp lệ")

    print("Đạt: UTF-8/LF, giữ nguồn, từ chối ghi đè và byte lỗi.")
```

Ba điểm phân tích thiết kế:

1. **Chuyển đổi ở ranh giới:** đọc `utf-8-sig` loại bỏ BOM đầu tệp, `newline=None` hợp nhất CRLF/CR/LF; bên trong chỉ xử lý `str`, rồi ghi UTF-8/LF. Không cần và không nên dùng `strip()` để chuẩn hóa xuống dòng.
2. **Bộ nhớ và đơn vị đo rõ ràng:** `read(8192)` giới hạn số ký tự mỗi lần đọc, lớp text giữ trạng thái giải mã giữa các khối. Biến đếm đo ký tự sau chuẩn hóa; kiểm tra byte riêng mới chứng minh được BOM và xuống dòng đầu ra đúng hợp đồng.
3. **Không ghi đè và không che lỗi:** mode `x` từ chối đích đã có; cờ `created` giới hạn việc dọn dẹp vào đích do lần gọi hiện tại tạo. `strict` làm byte lỗi trở thành thất bại có thể phát hiện, thay vì xuất ra văn bản đã mất nội dung.

Những giới hạn cần hiểu:

- Hàm giữ nguyên việc tệp có hay không có dấu kết thúc ở cuối; nó không tự thêm dòng cuối.
- Số trả về là số ký tự văn bản sau chuẩn hóa xuống dòng, không phải dung lượng đầu ra.
- Một lỗi dọn dẹp có thể để lại tệp dở dang. Hệ thống thực tế nên ghi nhận trạng thái thất bại và không công bố tệp đó là kết quả thành công.
- Người đọc khác vẫn có thể thấy tệp đích trong lúc đang ghi. Nếu cần chỉ công bố đầu ra sau khi hoàn tất, dùng thiết kế ghi tệp tạm rồi công bố kết quả phù hợp với hệ thống lưu trữ.
- Không dùng hàm này làm đường sao chép ảnh, ZIP hoặc tài liệu nhị phân.

## 8. Xử lý lỗi tại ranh giới ứng dụng

Thao tác tệp có thể thất bại lúc mở, lúc đọc, lúc ghi, lúc đẩy bộ đệm hoặc lúc đóng. Vì vậy, khối bắt lỗi nên bao quanh cả câu lệnh `with`, không chỉ riêng `open()`.

| Ngoại lệ hoặc hiện tượng | Nguyên nhân cần kiểm tra | Cách phản hồi hợp lý |
|---|---|---|
| `FileNotFoundError` | Sai đường dẫn, thư mục cha chưa có, tệp chưa được cung cấp | Nêu đầu vào hoặc thư mục đang thiếu |
| `PermissionError` | Tiến trình không có quyền thao tác | Báo lỗi quyền, không tự đổi sang đường dẫn tùy tiện |
| `FileExistsError` với `x` | Đích đã tồn tại | Dừng hoặc yêu cầu chọn tên mới theo chính sách |
| `UnicodeDecodeError` | Encoding nguồn không đúng hoặc byte bị hỏng | Kiểm tra hợp đồng và dữ liệu, không tự bỏ byte lỗi |
| `UnicodeEncodeError` | Đích không biểu diễn được nội dung | Chọn định dạng đầu ra hỗ trợ hoặc báo dữ liệu không hợp lệ |
| `LookupError` về encoding | Tên encoding không được hỗ trợ | Xác thực cấu hình encoding |
| `OSError` khác | Hết dung lượng, lỗi thiết bị hoặc lỗi hệ thống tệp | Báo tác vụ thất bại và xử lý đầu ra dở dang |
| Chữ sai nhưng không có lỗi | Giải mã sai nhưng vẫn hợp lệ | Đối chiếu văn bản kỳ vọng và encoding nguồn |

`UnicodeError` và các lớp con của nó không phải `OSError`. Chỉ bắt `OSError` không đủ để xử lý lỗi encoding. Đừng bắt mọi ngoại lệ rồi trả về chuỗi rỗng: chuỗi rỗng có thể là nội dung hợp lệ của một tệp rỗng, khiến phần sau không phân biệt được thành công và thất bại.

Với dịch vụ web, không gửi thẳng toàn bộ ngoại lệ kèm đường dẫn nội bộ ra ngoài. Ghi thông tin kỹ thuật cần thiết vào hệ thống quan sát được kiểm soát, còn phản hồi cho người gọi phải rõ lỗi đầu vào hay lỗi xử lý. Tệp do người dùng tải lên cần được giới hạn dung lượng và định dạng; việc có đuôi `.txt` không làm dữ liệu tự động trở thành UTF-8 hợp lệ.

## 9. Kiểm chứng bằng dữ kiện nhỏ

Trước khi tích hợp vào một ứng dụng lớn, dùng những trường hợp mà kết quả kỳ vọng đã biết. Có thể dựng dữ liệu đầu vào bằng `write_bytes()` trong thư mục thử nghiệm riêng để kiểm soát chính xác byte và dấu xuống dòng; không dùng tên tệp sản xuất cho các thử nghiệm này.

| Đầu vào hoặc tình huống | Chính sách | Kết quả kỳ vọng |
|---|---|---|
| Tệp rỗng | Đọc UTF-8 | `""`, không phải lỗi |
| `b"A\r\nB\rC\n"` | Đọc UTF-8, `newline=None` | `"A\nB\nC\n"` |
| Cùng dãy byte trên | Đọc UTF-8, `newline=""` | Giữ nguyên `\r\n`, `\r`, `\n` |
| `b"A\nB"` | Chuẩn hóa sang LF | Giữ việc không có xuống dòng sau `B` |
| `b"\xef\xbb\xbfA"` | Đọc `utf-8-sig` | `"A"` |
| `b"A\xffB"` | Đọc UTF-8 nghiêm ngặt | `UnicodeDecodeError` |
| `b"A\x00\r\n\xff"` | Sao chép binary | Byte đầu ra phải giống hệt đầu vào |
| Có sẵn tệp đích | Mở bằng `x` | `FileExistsError`, tệp cũ không thay đổi |
| `"  A  \n"` | Chỉ bỏ hậu tố `\n` | Giữ khoảng trắng hai bên chữ `A` |
| Ký tự UTF-8 bị chia giữa hai khối byte | Bộ giải mã tăng dần | Chờ đủ byte; chỉ báo lỗi nếu dữ liệu thật sự không hợp lệ |

Ví dụ hai phép kiểm tra cốt lõi, chạy trong một thư mục tạm do đoạn mã tạo:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root / "mixed.txt"
    source.write_bytes(b"A\r\nB\rC\n")

    with source.open("r", encoding="utf-8", newline=None) as stream:
        assert stream.read() == "A\nB\nC\n"

    with source.open("r", encoding="utf-8", newline="") as stream:
        assert stream.read() == "A\r\nB\rC\n"
```

Đối với đầu ra yêu cầu LF hoặc CRLF cụ thể, đọc lại bằng `read_bytes()` để kiểm tra byte thật. Nếu chỉ đọc lại bằng text với `newline=None`, cả hai kiểu xuống dòng có thể được chuẩn hóa về `\n`, làm phép kiểm tra bỏ sót sai định dạng.

## 10. Những lựa chọn cần chốt trước khi viết mã I/O

Một hợp đồng đọc ghi đủ rõ nên trả lời được sáu câu hỏi:

1. **Text hay binary?** Cần hiểu nội dung hay giữ nguyên byte?
2. **Encoding nào?** Có được chỉ định ở nguồn, cấu hình hay đặc tả giao tiếp không?
3. **Lỗi chuyển đổi xử lý ra sao?** Dừng, cho xem bản thay thế, hay xử lý đặc thù có kiểm soát?
4. **Xuống dòng giữ hay chuẩn hóa?** Ai chịu trách nhiệm: lớp tệp hay thư viện định dạng?
5. **Đầu ra được phép ghi đè không?** Dùng `x`, `w`, `a` có đúng ý nghĩa nghiệp vụ không?
6. **Giới hạn và thất bại thế nào?** Bao nhiêu dữ liệu được phép đọc; đầu ra dở dang có được dọn hoặc đánh dấu không hợp lệ không?

Khi những câu trả lời này được thể hiện trực tiếp trong `open()` và trong luồng xử lý lỗi, thao tác tệp không còn phụ thuộc vào may mắn của máy chạy. Đó là nền tảng để ứng dụng Python tích hợp ổn định với công cụ dòng lệnh, hệ thống cũ, tác vụ nền và dịch vụ web.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mở ảnh bằng `open(path, "r")`, rồi ghi lại bản đã giải mã | Ảnh không có hợp đồng văn bản; giải mã có thể lỗi hoặc biến đổi byte | Đọc `rb`, ghi `xb` theo khối, không truyền `encoding`; đối chiếu byte hoặc giá trị băm khi nghiệm thu |
| Đọc tiếng Việt bằng `open(path)` và dựa vào máy phát triển | Encoding mặc định có thể khác môi trường triển khai; chữ sai hoặc xuất hiện `UnicodeDecodeError` | Dùng `open(path, encoding="utf-8", errors="strict")` khi hợp đồng là UTF-8; xác nhận encoding nguồn nếu khác |
| Dùng `errors="ignore"` để nhập được mọi tệp | `b"A\xffB"` có thể thành `"AB"`, khiến mã định danh bị đổi mà không có cảnh báo | Dùng `strict`, bắt `UnicodeDecodeError` ở ranh giới tác vụ; cách ly đầu vào lỗi và giữ nguyên nguồn để kiểm tra |
| Dùng `line.strip()` để bỏ dấu xuống dòng | Xóa cả khoảng trắng đầu/cuối có ý nghĩa trong ghi chú hoặc định dạng cố định | Sau khi đọc `newline=None`, dùng `line.removesuffix("\n")`; ví dụ `"  A  \n"` phải thành `"  A  "` |
| Tự ghép `"A\r\n"` rồi ghi với `newline="\r\n"` | Lớp text tiếp tục thay `\n`, tạo `\r\r\n` | Tạo `"A\n"` trong ứng dụng, để lớp ghi chuyển một lần; kiểm tra `read_bytes() == b"A\r\n"` |
| Dùng `w` để thử quyền hoặc tạo báo cáo bắt buộc là tệp mới | Đích có thể bị cắt ngắn ngay khi mở, dù chưa ghi dòng nào | Dùng `x` và xử lý `FileExistsError`; chỉ dùng `w` khi chính sách cho phép thay thế dữ liệu đã rõ |
| Gọi `block.decode("utf-8")` độc lập cho từng khối byte | Ranh giới khối có thể chia đôi ký tự UTF-8 và gây lỗi giả trên dữ liệu hợp lệ | Đọc bằng text stream hoặc dùng incremental decoder; gọi `decode(b"", final=True)` ở cuối để phát hiện phần byte còn thiếu |

## Bài thực hành

Các bài độc lập; chuẩn bị dữ liệu trong thư mục thử nghiệm riêng. Không chạy chúng trên đường dẫn sản xuất.

### Bài 1. Đọc văn bản có BOM và xuống dòng hỗn hợp

Tệp `small.txt` chứa đúng byte `b"\xef\xbb\xbf" + "Hà\r\nNội\r".encode("utf-8")`. Hợp đồng yêu cầu bỏ BOM đầu tệp, xem mọi kiểu kết thúc dòng là `\n`, không thay đổi chữ tiếng Việt.

Viết đoạn đọc bằng context manager, in `repr()` của chuỗi và số ký tự. Nêu rõ encoding, `errors`, `newline`; xác định chính xác hai giá trị sẽ in. Dữ liệu nhỏ nên được phép đọc toàn bộ trong bài này.

### Bài 2. Sao chép dữ liệu không phải văn bản

Tệp `payload.bin` chứa `b"A\x00\r\n\xffB"`; `payload-copy.bin` chưa tồn tại. Viết hàm sao chép theo khối tối đa 4096 byte mỗi lần đọc, không giải mã và không ghi đè. Đầu ra phải có đúng byte đầu vào. Viết phép kiểm tra kết quả và nêu điều gì phải xảy ra khi gọi lại cùng đích.

### Bài 3. Thiết kế bảng kiểm thử xử lý lỗi

Hàm `normalize_text_file()` trong sản phẩm mẫu được dùng trong thư mục tin cậy của một tiến trình. Xét bốn ca độc lập sau; mỗi ca có tệp nguồn riêng, không dùng kết quả ca trước làm đầu vào:

| Ca | Byte nguồn | Encoding khai báo | Trạng thái đích trước khi gọi |
|---|---|---|---|
| A | `b""` | `utf-8` | Chưa có |
| B | `b"A\xffB"` | `utf-8` | Chưa có |
| C | `b"A\r\nB"` | `utf-8` | Chưa có |
| D | `b"OK"` | `utf-8` | Có sẵn `b"KEEP"` |

Lập bảng kết quả gồm giá trị trả về hoặc ngoại lệ, byte đích sau khi gọi, và nguồn có thay đổi không. Với ca lỗi, giả định việc đóng tệp và dọn dẹp không gặp lỗi hệ thống. Giải thích vì sao kiểm tra đích bằng text đơn thuần chưa đủ cho ca C.

### Bài 4. Chốt hợp đồng nhập ghi chú đối tác

Bạn cần nhập ghi chú từ đối tác rồi xuất lại cho một dịch vụ nội bộ. Đối tác cung cấp UTF-8 có thể có BOM; tệp có thể dùng LF, CRLF hoặc CR. Dịch vụ nội bộ yêu cầu UTF-8 không BOM, LF, không tự xóa khoảng trắng trong nội dung và không cho ghi đè kết quả cũ.

1. Chọn mode, encoding, `errors` và `newline` ở mỗi đầu.
2. Nêu cách đọc để không đưa cả tệp lớn vào bộ nhớ.
3. Giải thích tại sao không dùng `strip()` trên mỗi dòng và không dùng `errors="ignore"`.
4. Đề xuất kiểm tra để phân biệt đầu ra LF với CRLF.
5. Nếu đầu vào thực ra là tệp ZIP đổi đuôi thành `.txt`, ứng dụng nên làm gì?

Sản phẩm nộp là một bảng hợp đồng vào/ra và kế hoạch nghiệm thu. Kế hoạch phải có dữ kiện `b"\xef\xbb\xbf  A  \r\nB\rC"` với byte đầu ra kỳ vọng cụ thể, một ca đầu vào lỗi và một ca đích đã tồn tại. Nêu cách phân biệt kết quả thất bại với tệp đầu ra rỗng hợp lệ.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Dùng `utf-8-sig` để bỏ BOM đầu tệp và `newline=None` để chuẩn hóa CRLF/CR. `strict` bảo đảm không bỏ chữ bị giải mã lỗi:

```python
with open(
    "small.txt", "r", encoding="utf-8-sig", errors="strict", newline=None
) as stream:
    text = stream.read()

assert text == "Hà\nNội\n"
assert len(text) == 7
print(repr(text))
print(len(text))
```

Hai dòng in là `'Hà\nNội\n'` và `7`. Số ký tự không bao gồm BOM đã bị loại bỏ, và mỗi cặp CRLF chỉ còn một ký tự LF.

**Bài 2.** Dùng binary ở cả hai đầu, vì `0xff` không cần được hiểu là UTF-8 và CRLF phải giữ nguyên:

```python
from pathlib import Path


def copy_binary(source: Path, destination: Path) -> None:
    with source.open("rb") as incoming, destination.open("xb") as outgoing:
        while True:
            block = incoming.read(4096)
            if not block:
                break
            outgoing.write(block)


source = Path("payload.bin")
destination = Path("payload-copy.bin")
copy_binary(source, destination)
assert destination.read_bytes() == source.read_bytes() == b"A\x00\r\n\xffB"

try:
    copy_binary(source, destination)
except FileExistsError:
    assert destination.read_bytes() == b"A\x00\r\n\xffB"
else:
    raise AssertionError("Không được ghi đè kết quả cũ")
```

Đây là bản sao chép tối thiểu cho tệp thường: mode `xb` bảo vệ đích cũ nhưng chưa tự dọn một đích mới nếu đang ghi thì thiết bị lỗi. Nếu cần xử lý nhánh đó, dùng cơ chế theo dõi tệp đã tạo và báo thất bại như trong sản phẩm mẫu.

**Bài 3.** Kết quả mong đợi:

| Ca | Trả về / ngoại lệ | Đích sau khi gọi | Nguồn |
|---|---|---|---|
| A | `0` | Tồn tại, `b""` | Không đổi |
| B | `UnicodeDecodeError` | Không tồn tại sau dọn dẹp | Không đổi |
| C | `3` | `b"A\nB"` | Không đổi |
| D | `FileExistsError` | Vẫn là `b"KEEP"` | Không đổi |

Ca A là thành công với nội dung rỗng; ca B là thất bại dù không còn tệp đích. Ca C có ba ký tự sau chuẩn hóa và không tự thêm dấu kết thúc dòng cuối. Đọc lại text với `newline=None` có thể khiến `b"A\r\nB"` sai định dạng cũng trông như `"A\nB"`, nên phải đối chiếu byte.

**Bài 4.** Hợp đồng vào/ra:

| Thuộc tính | Đầu vào | Đầu ra |
|---|---|---|
| Mode | `r` | `x` |
| Encoding | `utf-8-sig` | `utf-8` |
| Lỗi chuyển đổi | `strict` | `strict` |
| Xuống dòng | `newline=None` | `newline="\n"` |

Đọc theo khối ký tự cho bước chuyển đổi thuần túy. Không dùng `strip()` vì khoảng trắng có thể là nội dung nghiệp vụ; không dùng `ignore` vì byte lỗi bị bỏ có thể làm sai dữ liệu. Kiểm chứng bằng `read_bytes()`: đầu vào `b"\xef\xbb\xbf  A  \r\nB\rC"` phải cho đúng `b"  A  \nB\nC"`, không BOM, không CR, không thêm LF cuối và giữ hai khoảng trắng hai bên `A`.

Ca lỗi dùng `b"A\xffB"`: phải nhận `UnicodeDecodeError`, không công bố thành công, dọn đích mới nếu có. Ca đích cũ dùng `b"KEEP"`: phải nhận `FileExistsError` và đích vẫn nguyên byte. Trạng thái tác vụ hoặc ngoại lệ phân biệt thất bại với lần chuyển đổi tệp rỗng thành công trả về `0`; không dùng chuỗi rỗng thay cho mọi lỗi.

Tệp ZIP không thỏa hợp đồng văn bản phải bị từ chối hoặc chuyển sang luồng xử lý định dạng khác đã được thiết kế, không cố “sửa encoding” rồi chấp nhận. Giải mã UTF-8 thành công tự nó cũng không chứng minh định dạng nghiệp vụ đúng; lớp nhập liệu cần kiểm tra cấu trúc ghi chú theo đặc tả, không chỉ dựa vào đuôi `.txt`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `len(text)` và số byte của `text.encode("utf-8")` có thể khác nhau? Giá trị do `write()` ở text mode trả về đo đơn vị nào?
2. `newline=None` và `newline=""` khác nhau thế nào khi đọc cùng tệp CRLF? Cả hai có phải binary không?
3. Tại sao một tệp được giải mã thành công bằng `latin-1` vẫn có thể hiển thị sai nội dung?
4. `UnicodeDecodeError` và `UnicodeEncodeError` xảy ra ở hai ranh giới nào? Chỉ bắt `OSError` có xử lý được chúng không?
5. Nếu đã đọc được một dòng trong text mode, có thể lấy `tell()` rồi cộng `1` để nhảy sang ký tự tiếp theo không? Vì sao?
6. Với UTF-8, `utf-8-sig` và chuẩn hóa Unicode NFC giải quyết cùng một vấn đề hay khác nhau?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `len(text)` đếm phần tử Unicode, còn UTF-8 dùng số byte thay đổi theo ký tự; `"é"` là một phần tử nhưng mã hóa thành hai byte. `write()` text trả về số ký tự đã chấp nhận, không phải số byte trên đĩa hay số ký tự mà mắt người luôn nhìn thấy.
2. Khi đọc, `None` nhận biết CRLF và chuyển thành LF; `""` nhận biết nhưng giữ CRLF trong chuỗi. Cả hai vẫn trả về `str` và dùng encoding; muốn byte không qua lớp văn bản phải dùng `rb`.
3. `latin-1` ánh xạ mọi byte sang ký tự nên không phát hiện được nhiều lựa chọn encoding sai. Giải mã không lỗi chỉ chứng minh phép chuyển đổi thực hiện được, không chứng minh đó là encoding nguồn.
4. Decode xảy ra khi chuyển byte thành `str`; encode xảy ra khi chuyển `str` thành byte. Hai lỗi Unicode này không thuộc `OSError`, nên lớp ứng dụng cần bắt `UnicodeError` hoặc lớp con thích hợp ngoài lỗi I/O.
5. Không. `tell()` text là mốc có thể chứa trạng thái giải mã và xuống dòng, không phải chỉ số ký tự để tính toán. Lưu nguyên mốc rồi `seek(bookmark)` để trở lại, hoặc đọc thêm một ký tự qua luồng.
6. Khác nhau. `utf-8-sig` xử lý BOM ở đầu luồng UTF-8; NFC biến đổi biểu diễn Unicode tổ hợp để phục vụ quy tắc so sánh/lưu trữ. Bỏ BOM không tự hợp nhất `"é"` với `"e\u0301"`, và NFC không thay cho lựa chọn encoding đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân loại đầu vào là văn bản hay nhị phân theo hợp đồng, không chỉ theo đuôi tệp.
- [ ] Khai báo encoding đầu vào/ra và chính sách BOM; kiểm tra một mẫu tiếng Việt có dấu.
- [ ] Chọn `errors` rõ ràng, có ca byte lỗi chứng minh dữ liệu nghiệp vụ không bị bỏ âm thầm.
- [ ] Chốt chính sách LF/CRLF/giữ nguyên và kiểm chứng bằng byte, gồm tệp trộn kiểu xuống dòng.
- [ ] Giữ khoảng trắng có ý nghĩa và xử lý đúng tệp không có dấu kết thúc dòng cuối.
- [ ] Mọi tệp được đóng bằng context manager; bắt lỗi bao quanh cả đọc, ghi và đóng tệp.
- [ ] Dùng `x` khi không được ghi đè; kiểm tra đích tồn tại vẫn giữ nguyên nội dung sau lỗi.
- [ ] Giới hạn kích thước đầu vào theo ứng dụng và đọc theo khối khi không cần toàn bộ nội dung trong bộ nhớ.
- [ ] Kiểm tra tệp rỗng hợp lệ khác với tác vụ thất bại; không dùng giá trị rỗng chung cho cả hai.
- [ ] Dọn hoặc đánh dấu đầu ra dở dang, không báo thành công nếu ghi/đóng lỗi; không xóa nhầm đích cũ.
- [ ] Khi yêu cầu bảo toàn byte, đối chiếu byte hoặc giá trị băm thay vì chỉ đọc lại bằng text.
- [ ] Không gửi đường dẫn nội bộ hoặc nội dung nhạy cảm trong thông báo lỗi công khai của dịch vụ web.

## Tài liệu tham khảo

- [Python — Hàm tích hợp `open()`](https://docs.python.org/3/library/functions.html#open): tra cứu mode, encoding, errors, quy tắc `newline` khi đọc/ghi và hành vi cắt ngắn tệp.
- [Python — Mô-đun `io`](https://docs.python.org/3/library/io.html): phân biệt text/binary I/O, bộ đệm, `TextIOWrapper` và giới hạn `seek()` trong text stream.
- [Python — Unicode HOWTO](https://docs.python.org/3/howto/unicode.html): ôn chuyển đổi `str`/`bytes`, lỗi Unicode và chuẩn hóa ký tự.
- [Python — Mô-đun `codecs`](https://docs.python.org/3/library/codecs.html): tra cứu incremental decoder, chính sách lỗi và codec `utf-8-sig`.
- [Python — Mô-đun `csv`](https://docs.python.org/3/library/csv.html): kiểm tra yêu cầu mở tệp với `newline=""` và cách thư viện quản lý xuống dòng trong bản ghi CSV.
