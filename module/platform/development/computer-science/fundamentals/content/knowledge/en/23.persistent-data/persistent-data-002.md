# Tệp văn bản, tệp nhị phân và định dạng trao đổi dữ liệu

Khi một chương trình lưu cấu hình, xuất báo cáo hoặc gửi dữ liệu cho dịch vụ khác, nội dung cần tồn tại **ngoài vòng đời của những biến trong RAM**. Ứng dụng có thể ghi tệp rồi kết thúc; lần chạy sau đọc lại để khôi phục thông tin. Nhưng một tệp trên đĩa chỉ chứa **chuỗi byte**: máy tính cần quy ước mới biết byte nào là chữ, số, hình ảnh, bản ghi hay một cấu trúc lồng nhau.

Trong chương **Dữ liệu bền vững** của nền tảng khoa học máy tính, bài này đi từ **bit → byte → tệp → encoding → cấu trúc → hợp đồng trao đổi**. Ta sẽ phân biệt **tệp văn bản**, **tệp nhị phân**, các định dạng như **JSON, CSV, XML**, và những định dạng nhị phân chuyên dụng; đồng thời nối kiến thức biểu diễn thông tin, cấu trúc dữ liệu, thuật toán, hệ điều hành, mạng và cơ sở dữ liệu.

Sau bài học, bạn có thể:

- Giải thích vì sao **“tệp văn bản” không phải là đối lập tuyệt đối với “dữ liệu nhị phân”** và vì sao đuôi tên tệp không quyết định nội dung.
- Chọn đúng **mã hóa ký tự**, cách xử lý xuống dòng, số, ngày giờ và giá trị thiếu.
- Đọc/ghi byte hoặc văn bản an toàn bằng Python, tránh lỗi Unicode, file chưa đóng và đọc tệp quá lớn vào RAM.
- Thiết kế định dạng bản ghi có **schema, phiên bản và quy tắc tương thích**.
- Phân biệt yêu cầu **dễ đọc, dễ trao đổi, nhỏ gọn, truy cập ngẫu nhiên, truyền theo luồng và khả năng khôi phục khi lỗi**.
- Hiểu giới hạn của `flush`, `fsync`, việc thay tệp bằng thao tác nguyên tử, checksum và backup.
- Nhận biết nguy cơ từ dữ liệu không tin cậy, deserialization, CSV formula injection và xử lý đường dẫn.

**Phạm vi:** Các ví dụ được viết chủ yếu bằng Python và hướng tới Windows, Linux, macOS thông thường. Cách filesystem, cache, durability và quyền truy cập hoạt động cụ thể thay đổi theo OS, ổ lưu trữ, filesystem, runtime, mạng và cấu hình. Mọi quy trình được mô tả ở đây cần được đối chiếu hợp đồng của môi trường triển khai khi dùng cho dữ liệu quan trọng.

## 1. Dữ liệu bền vững khác trạng thái tạm thời trong RAM như thế nào?

Trong quá trình chạy, chương trình có thể tạo danh sách, dictionary và đối tượng trong RAM:

```python
visits = {"home": 42, "products": 17}
visits["home"] += 1
```

Nếu process kết thúc mà không lưu, một lần khởi động mới không tự biết nội dung dictionary trước đó. Muốn giữ hoặc chia sẻ trạng thái, cần một **cơ chế lưu trữ bền vững**, chẳng hạn:

- Tệp nằm trên filesystem và thiết bị lưu trữ.
- Database quản lý bản ghi, chỉ mục và giao dịch.
- Object storage có API và chính sách durability riêng.
- Log hoặc message store được cấu hình để lưu dữ liệu.

**Persistent (bền vững)** không có nghĩa “không bao giờ mất”. Dữ liệu có thể mất do hỏng ổ, lỗi phần mềm, ghi sai, mất khóa mã hóa hoặc thao tác người dùng. Durability là một **bảo đảm theo điều kiện**, không phải thuộc tính thần kỳ của việc có đuôi `.txt`.

### Ba vấn đề phải giải riêng

| Vấn đề | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Biểu diễn** | Byte nào có nghĩa gì? | JSON UTF-8, số nguyên 32 bit little-endian |
| **Lưu/đọc** | Byte được đặt ở đâu và truy cập bằng cách nào? | File path, stream, filesystem API |
| **Bền vững/nhất quán** | Sau crash, ghi đồng thời hoặc mất điện, còn gì? | `fsync`, transaction, atomic replace, backup |

Chương trình có thể **serialize rất đúng** nhưng mất dữ liệu vì chỉ ghi vào buffer; hoặc **ghi rất bền** một tệp sai định dạng. Phải kiểm tra cả ba.

### File, database và giao thức mạng

Tệp thường biểu diễn một luồng byte có tên và metadata trong hệ thống tệp. Database thêm mô hình truy vấn, chỉ mục, giao dịch và concurrency. HTTP truyền byte theo một giao thức có request/response, nhưng nội dung có thể được lưu vào tệp hoặc database.

Một file JSON có thể được gửi trong HTTP body, được đặt trên object storage, hoặc được một process đọc từ đĩa. **Định dạng dữ liệu không tự quyết định phương tiện vận chuyển hay tính bền vững.**

## 2. Nền tảng chung của mọi tệp: bit và byte

Đối với phần lớn các API tệp quen thuộc, nội dung được xem như một chuỗi **byte**. Một byte có 8 bit, biểu diễn 256 giá trị từ 0 đến 255.

```text
Byte thập phân:  65
Byte nhị phân:   01000001
Byte hex:        0x41

Byte khác:
0x00 0xFF 0x0A 0x20 ...
```

Chuỗi byte `41 42 43` trong hệ hexadecimal có thể được diễn giải thành chữ `ABC` theo ASCII/UTF-8, nhưng cũng có thể là một phần của header hay pixel trong định dạng khác. **Ý nghĩa đến từ quy ước, không đến từ byte tự nó.**

### Cùng byte, nhiều cách diễn giải

Giả sử có hai byte:

```text
01 00    (hex)
```

Cách hiểu:

- Hai số nguyên 8 bit lần lượt `1` và `0`.
- Một số nguyên 16 bit **little-endian** bằng `1`.
- Một số nguyên 16 bit **big-endian** bằng `256`.
- Hai byte thuộc một cấu trúc có header/flag.

Nếu không biết **schema, kích thước trường, endianness và loại giá trị**, ta không thể suy ra một cách giải mã duy nhất.

### Hexdump để quan sát dữ liệu

Trong Python:

```python
raw = b"ABC\n"
print(raw.hex())          # 4142430a
print(list(raw))          # [65, 66, 67, 10]
print(len(raw))           # 4 byte
```

Khi phân tích tệp lạ, xem một số byte đầu theo hexadecimal thường hữu ích hơn việc cố mở bằng trình soạn thảo và đoán encoding. Tuy nhiên, **file signature không tự chứng minh file an toàn** hoặc nội dung hoàn toàn hợp lệ.

## 3. Tệp văn bản và tệp nhị phân: phân biệt thế nào?

Mọi tệp thông thường trên máy tính đều chứa byte. **Tệp văn bản (text file)** là tệp mà nội dung được tổ chức để diễn giải thành **ký tự** theo một encoding và quy tắc định dạng nào đó. **Tệp nhị phân (binary file)** thường được hiểu là tệp chứa cấu trúc byte không dành để hiển thị trực tiếp như văn bản thông thường, hoặc phải giải mã theo một cấu trúc nhị phân đặc thù.

Ví dụ:

| Tệp | Nội dung logic | Cách diễn giải chính |
| --- | --- | --- |
| `notes.txt` | Dòng chữ | UTF-8/encoding được quy định |
| `settings.json` | Đối tượng, mảng, số, chuỗi | JSON text + encoding |
| `prices.csv` | Hàng và cột | CSV dialect + encoding + schema ứng dụng |
| `image.png` | Header, chunk, dữ liệu nén | PNG binary format |
| `archive.zip` | File entries, metadata, dữ liệu nén | ZIP binary format |
| `record.bin` | Trường độ dài/giá trị theo giao thức nội bộ | Binary schema được định nghĩa |

### Dữ liệu văn bản cũng là bytes

Chữ `A` được mã hóa UTF-8 thành một byte `41`; chữ `ộ` thường cần **nhiều byte UTF-8**. Trình soạn thảo hiển thị ký tự chỉ vì nó giải mã các byte và áp dụng font/Unicode.

### Tệp nhị phân vẫn có thể chứa đoạn chữ

Một file PNG có thể chứa metadata dạng text. Một executable có thể chứa chuỗi thông báo lỗi. Việc tìm thấy chữ `hello` trong hexdump **không khiến toàn bộ file trở thành file text**.

### Đuôi file không phải tiêu chuẩn xác thực định dạng

Đổi tên `photo.png` thành `photo.txt` không chuyển đổi nội dung ảnh sang text. Đuôi tệp chỉ là gợi ý cho người dùng và phần mềm. Để nhận diện, cần dùng **giao thức, magic bytes, schema hoặc parser phù hợp**, không tin duy nhất extension do người gửi cung cấp.

### Text mode và binary mode của API khác loại file trên đĩa

Trong Python, mở `"r"`/`"w"` trả stream **text**, có decoding/encoding và có thể xử lý newline; mở `"rb"`/`"wb"` trả stream **bytes**. Đây là cách API xử lý nội dung, không phải tệp trên đĩa có hai loại vật chất khác nhau.

## 4. Mã hóa ký tự: Unicode, UTF-8, UTF-16 và ASCII

**Unicode** định nghĩa các code point và nhiều quy tắc xử lý văn bản. **Encoding** quy định cách biểu diễn ký tự/code point bằng byte. Hai khái niệm khác nhau:

- Ký tự/chuỗi logic: `"Cà phê"`.
- Chuỗi byte UTF-8: kết quả encode chuỗi đó.
- Font/glyph: hình vẽ mà người dùng nhìn thấy; không phải dữ liệu byte hay code point.

### UTF-8 có độ dài biến đổi

UTF-8 dùng từ **1 đến 4 byte cho một Unicode scalar value**:

- ASCII cơ bản: 1 byte, ví dụ `A`.
- Nhiều ký tự có dấu: 2–3 byte.
- Nhiều emoji: 4 byte cho code point ngoài BMP; một emoji hiển thị có thể gồm nhiều code point.

```python
samples = ["A", "é", "ộ", "😀"]
for value in samples:
    raw = value.encode("utf-8")
    print(repr(value), len(value), len(raw), raw.hex())
```

`len(str)` trong Python đếm **code point** theo mô hình Python thông thường, không đếm byte và không nhất thiết đếm *grapheme cluster* người dùng thấy như một “ký tự”.

### ASCII và UTF-8

Các ký tự ASCII cơ bản được UTF-8 mã hóa thành **cùng byte**. Vì vậy tệp chỉ chứa ASCII thường đọc được bằng UTF-8. Nhưng một tệp dùng encoding cũ như Windows-1252 hoặc một bảng mã cục bộ **không nhất thiết** đọc thành công hay đúng nội dung bằng UTF-8.

### UTF-16 và byte order

UTF-16 dùng các code unit 16 bit, và một số code point cần **surrogate pair**. Khi lưu bằng byte, phải biết byte order (little/big endian) hoặc cơ chế BOM/quy ước được sử dụng.

Nếu một API có tham số `encoding="utf-16"`, runtime có thể xử lý BOM theo quy tắc riêng. Không nên dùng `utf-16-le` và `utf-16` như hai tên chắc chắn có cùng cách lưu metadata BOM ở mọi thư viện.

### BOM: byte order mark

Một số tệp text có **Byte Order Mark (BOM)** ở đầu. Với UTF-8, BOM thường là chuỗi byte `EF BB BF`; UTF-8 **không cần BOM để xác định byte order** nhưng một số hệ thống vẫn tạo nó.

```python
raw = b"\xef\xbb\xbfname,age\n"
print(raw.decode("utf-8").startswith("\ufeff"))  # True
print(raw.decode("utf-8-sig"))                    # 'name,age\\n'
```

`utf-8-sig` trong Python xử lý BOM ở đầu khi decode. Chọn cách này khi **hợp đồng nguồn** cho phép BOM, thay vì tự xóa ba byte đầu mọi tệp bất kể nội dung.

## 5. Encoding/decoding và các loại lỗi thường gặp

Hai phép toán lõi:

\[
\mathrm{encode}:\ \text{chuỗi ký tự}\longrightarrow\text{chuỗi byte},
\]
\[
\mathrm{decode}:\ \text{chuỗi byte}\longrightarrow\text{chuỗi ký tự}.
\]

```python
message = "Xin chào"
raw = message.encode("utf-8")
restored = raw.decode("utf-8")
assert restored == message
```

Điều kiện quan trọng là **cùng quy tắc mã hóa/giải mã** và byte đầu vào hợp lệ. Đảo chiều một cách tùy ý có thể thất bại hoặc tạo ký tự sai.

### Ví dụ decode lỗi

```python
raw = b"\xff"
try:
    print(raw.decode("utf-8"))
except UnicodeDecodeError:
    print("Byte không hợp lệ trong UTF-8")
```

Giải pháp đúng thường là biết **encoding thật của nguồn** hoặc xử lý dữ liệu như **binary**. Không nên mặc định `errors="ignore"` vì có thể làm mất byte/ký tự mà không báo, phá khóa định danh, chữ ký hoặc nội dung nghiệp vụ.

### Các chế độ xử lý lỗi

| Chính sách | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `strict` | Báo lỗi khi dữ liệu không hợp lệ | Cần xử lý lỗi rõ ràng |
| `replace` | Thay phần không giải mã được bằng ký tự thay thế | Có thể mất thông tin gốc |
| `ignore` | Bỏ phần không hợp lệ | Mất dữ liệu im lặng |
| `backslashreplace` hoặc chính sách khác | Hiển thị/ghi dạng escape theo quy tắc | Không còn chính xác nội dung text ban đầu |

Khi dữ liệu phải **không mất mát**, giữ nguyên raw bytes để điều tra thay vì âm thầm sửa lỗi.

### Mojibake

Nếu bytes UTF-8 được giải mã nhầm thành một bảng mã khác, người dùng có thể thấy chuỗi kỳ lạ như `"CafÃ©"` thay cho `"Café"`. Đây là lỗi **mismatch encoding**, không phải vì ký tự gốc “không hỗ trợ Unicode”.

**Quy ước thực hành:** với tệp text mới do ứng dụng tự kiểm soát, nên chọn một encoding xác định như UTF-8, ghi rõ trong hợp đồng và dùng nhất quán khi đọc/ghi.

## 6. Dòng văn bản, ký tự xuống dòng và tính di động

Văn bản có thể được tổ chức thành **các dòng**. Nhưng cách biểu diễn ranh giới dòng là một quy ước riêng, không phải thứ người dùng nhìn thấy từ font:

| Quy ước | Byte UTF-8/ASCII | Tên |
| --- | --- | --- |
| `\n` | `0A` | LF (Line Feed) |
| `\r\n` | `0D 0A` | CRLF |
| `\r` | `0D` | CR |

Trong thực tế, Unix/Linux thường dùng LF, Windows truyền thống dùng CRLF cho nhiều tệp text; dữ liệu trao đổi từ nhiều nguồn có thể trộn quy ước. Các ngôn ngữ và thư viện cũng có thể **chuyển đổi newline trong text mode**.

### Universal newlines trong Python

```python
raw = b"first\r\nsecond\nthird\r"
text = raw.decode("utf-8")
print(repr(text))
# 'first\\r\\nsecond\\nthird\\r' theo biểu diễn repr
```

Nếu dùng `open(..., newline=None)` ở text mode, Python có hỗ trợ **universal newline** khi đọc: các kiểu dòng phổ biến được nhận diện và thường được trả về dạng `\n`. Nhưng nếu cần giữ nguyên byte gốc, phải đọc bằng **binary mode**.

### File cuối không có newline

```text
alpha\n
beta
```

Một file text hoàn toàn có thể kết thúc ngay sau chữ `beta` mà không có LF cuối. Các parser line-based nên xử lý cả hai trường hợp. Trong một số hệ thống công cụ, quy ước **thêm LF cuối file** giúp ghép tệp và diff nhất quán, nhưng đó là quy ước chứ không phải định luật.

### Newline trong một trường CSV

Một dòng bản ghi CSV không phải lúc nào trùng một dòng vật lý của file. Trường được đặt trong dấu nháy có thể **chứa newline**:

```csv
name,notes
Lan,"Hàng 1
Hàng 2"
```

Vì vậy không được mặc định `for line in file: line.split(",")` là CSV parser đúng.

## 7. Tên tệp, đường dẫn và metadata không phải nội dung tệp

Một tệp có nhiều khía cạnh:

- **Nội dung byte** mà ứng dụng đọc/ghi.
- **Tên/đường dẫn** để tìm đối tượng qua một filesystem namespace.
- **Metadata:** kích thước, thời điểm, quyền, chủ sở hữu, thuộc tính, các liên kết tên tới tệp.

Đường dẫn `data/report.json` là **vị trí tra cứu trong ngữ cảnh làm việc**, không phải một phần bắt buộc của những byte JSON được lưu bên trong.

### Relative và absolute path

```python
from pathlib import Path

relative = Path("data") / "report.json"
absolute = Path("/srv/app/data/report.json")  # Ví dụ POSIX.
```

`relative` phụ thuộc **working directory** của process. Một chương trình chạy từ IDE có thể đọc được `data/report.json`, nhưng chạy dưới service manager ở working directory khác lại báo không tìm thấy.

### Một tên tệp không phải bảo đảm định dạng

Đổi `report.json` thành `report.bin` không thay đổi byte. Và một file `.json` do người dùng tải lên có thể chứa dữ liệu hỏng, file lớn bất thường hoặc nội dung không phải JSON. **Parser và validation**, không phải extension, quyết định có hiểu được file hay không.

### Quyền truy cập ảnh hưởng kết quả

Một process cần có quyền thích hợp trên tệp **và** khả năng đi qua các thư mục liên quan. Việc có đường dẫn đúng không đảm bảo kernel sẽ cho đọc/ghi. Đồng thời, dữ liệu tải từ Internet không nên được ghi ra một đường dẫn do client kiểm soát trực tiếp mà không có cơ chế giới hạn phạm vi.

### Tệp đang mở và đường dẫn

Sau khi một process mở file, hệ điều hành có thể cấp một **file descriptor/handle**. Descriptor trỏ tới tài nguyên mở theo cơ chế OS, không đơn giản là lưu một chuỗi path. Điều đó giải thích vì sao hai process có thể giữ file đang mở, hoặc một tên file bị thay trong khi process vẫn đang sử dụng handle cũ.

## 8. Các chế độ mở tệp và vòng đời tài nguyên

Với Python `open`:

| Mode | Ý nghĩa thông dụng | Trường hợp cần lưu ý |
| --- | --- | --- |
| `r` | Đọc text; file cần tồn tại | Encoding/newline |
| `rb` | Đọc byte; file cần tồn tại | Không decode |
| `w` | Tạo mới hoặc **truncate** file rồi ghi text | Có thể phá nội dung cũ ngay khi mở |
| `wb` | Tạo/truncate rồi ghi byte | Byte chính xác; cần xem durability |
| `a` | Append text; tạo file nếu thiếu | Append không tự là giao dịch cho mọi record |
| `x` | Tạo mới text; thất bại nếu tên đã tồn tại | Hữu ích cho tránh ghi đè tên |
| `r+` | Đọc/ghi text, không truncate lúc mở | Update trực tiếp có thể gây file nửa chừng |
| `w+` | Đọc/ghi text, **truncate** lúc mở | Không dùng để bảo tồn nội dung cũ |

Các mode có thể thêm `b` hoặc `t` theo API. Đặc tính cụ thể phụ thuộc nền tảng và filesystem; ví dụ **append** không đồng nghĩa “mọi lần ghi nhiều byte đều không thể xen kẽ” với nhiều process.

### Dùng context manager để đóng file

```python
from pathlib import Path

path = Path("message.txt")

with path.open("w", encoding="utf-8", newline="\n") as handle:
    handle.write("Xin chào\n")

with path.open("r", encoding="utf-8") as handle:
    print(handle.read())
```

`with` giúp đóng file khi thoát block, kể cả khi có exception. Nhưng **đóng file thành công không tự chứng minh dữ liệu an toàn trước mất điện**. Khái niệm flush/fsync/durability sẽ được phân tích riêng.

### Tại sao không nên dùng `"w"` khi chỉ muốn xem?

`open("important.txt", "w")` có thể **làm rỗng file tại thời điểm mở** theo hợp đồng text write mode. Đây là lỗi nghiêm trọng, dù người lập trình chưa gọi `write`.

### Đóng file và xử lý lỗi

Nếu một thao tác ghi ném lỗi, context manager vẫn cố đóng handle khi thoát block, nhưng **không tự rollback** những byte đã ghi. Với dữ liệu quan trọng, nên ghi bản tạm hợp lệ rồi thay thế tên đích theo quy trình thích hợp.

## 9. Đọc/ghi tệp văn bản với Python

### Đọc một tệp nhỏ

```python
from pathlib import Path


def read_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8")
```

Cách này gọn khi **đã biết file nhỏ** và muốn lấy toàn bộ nội dung vào bộ nhớ. Với file kích thước hàng GB, `read_text()` có thể cấp phát một chuỗi lớn, phát sinh RAM đỉnh cao và kéo dài thời gian xử lý.

### Ghi text rõ encoding

```python
from pathlib import Path


def write_utf8(path: Path, value: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(value)
```

Chú ý: hàm này **ghi đè/truncate** file đích. Nó minh họa encoding, chưa bảo đảm atomic update hoặc durability.

### Duyệt từng dòng

```python
from pathlib import Path


def count_errors(path: Path) -> int:
    count = 0
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("ERROR "):
                count += 1
    return count
```

Nếu file có `N` dòng, cách này thực hiện kiểm tra trên mỗi dòng; chi phí xử lý tương ứng kích thước dữ liệu đầu vào. RAM ứng dụng không cần chứa **toàn bộ file**, nhưng vẫn phụ thuộc vào độ dài dòng lớn nhất và buffering. Một dòng bất thường dài 100 MB có thể tạo chuỗi rất lớn dù dùng vòng lặp streaming.

### Đừng tự sửa encoding bằng cách mất dữ liệu

```python
# Chỉ dùng replace khi nghiệp vụ chấp nhận nội dung không khôi phục chính xác.
with open("legacy.txt", "r", encoding="utf-8", errors="replace") as f:
    readable_preview = f.read(200)
```

Là một **preview để điều tra**, có thể hợp lý. Nhưng nếu dùng kết quả đã thay ký tự để ghi đè file nguồn, dữ liệu bị mất có thể không thể khôi phục.

## 10. Byte stream và làm việc với tệp nhị phân

Khi mở mode `rb`/`wb`, Python xử lý dữ liệu dưới dạng `bytes`, không tự giải mã text:

```python
from pathlib import Path

payload = bytes([0, 1, 2, 255])
Path("sample.bin").write_bytes(payload)

restored = Path("sample.bin").read_bytes()
assert restored == payload
assert restored.hex() == "000102ff"
```

### Bytes và str không giống nhau

```python
text = "A"
raw = b"A"

assert text == "A"
assert raw == bytes([65])
assert isinstance(text, str)
assert isinstance(raw, bytes)
```

`bytes` là dãy giá trị byte; `str` là dãy ký tự Unicode theo ngữ nghĩa Python. Khi kết nối chúng, cần **encoding/decoding**, không tự coi hai loại có thể cộng/so sánh như nhau.

### Binary mode giúp giữ byte chính xác

Nếu đang copy file PNG, PDF, file nén hoặc ciphertext, không được decode sang UTF-8 rồi encode lại như một thao tác “cho tiện”. Decode có thể lỗi hoặc làm thay byte. Thay vì:

```python
# Sai ý tưởng cho tệp binary tùy ý:
# raw = input_path.read_text(encoding="utf-8")
# output_path.write_text(raw, encoding="utf-8")
```

dùng byte mode:

```python
from pathlib import Path


def copy_small_binary(source: Path, target: Path) -> None:
    target.write_bytes(source.read_bytes())
```

Ví dụ này chỉ thích hợp **file nhỏ** và không giải quyết nguyên tử/đồng thời. Với file lớn, nên **stream theo khối**, xem phần sau.

### Đọc file theo khối

```python
def copy_streaming(source, target, chunk_size=1024 * 1024):
    if chunk_size <= 0:
        raise ValueError("chunk_size phải dương")

    with open(source, "rb") as src, open(target, "wb") as dst:
        while True:
            block = src.read(chunk_size)
            if not block:
                break
            dst.write(block)
```

Hàm trên là minh họa **copy theo khối**, không phải công cụ backup hoàn chỉnh: nếu source và target là cùng đối tượng hoặc target trùng source qua hard link/symlink, việc mở đích bằng `wb` có thể phá dữ liệu nguồn; nếu process chết giữa chừng, target có thể chỉ chứa một phần. Cần kiểm tra và dùng chiến lược temp/atomic phù hợp trong thực tế.

## 11. Số nguyên, byte order và biểu diễn nhị phân

Để lưu **số nguyên** thành bytes cần quy định rõ:

1. **Kích thước:** 8, 16, 32, 64 bit hoặc độ dài biến đổi.
2. **Dấu:** unsigned hay signed.
3. **Endianness:** thứ tự byte nhiều chữ số.
4. **Khoảng giá trị:** xử lý giá trị vượt giới hạn như thế nào.

### Little-endian và big-endian

Số `0x12345678` chiếm 4 byte:

```text
Big-endian:    12 34 56 78
Little-endian: 78 56 34 12
```

**Endian không đảo thứ tự mọi bit trong từng byte**; nó quy định thứ tự các byte của một giá trị nhiều byte trong biểu diễn đang xét.

Trong nhiều giao thức mạng, **network byte order** thường nghĩa là **big-endian**, nhưng cần đọc đặc tả của từng trường/giao thức. Không nên dùng endianness mặc định của host để định nghĩa một định dạng trao đổi.

### Ví dụ encode/decode với Python

```python
value = 0x12345678
big = value.to_bytes(4, byteorder="big", signed=False)
little = value.to_bytes(4, byteorder="little", signed=False)

assert big.hex() == "12345678"
assert little.hex() == "78563412"
assert int.from_bytes(big, "big") == value
assert int.from_bytes(little, "little") == value
```

Nếu đọc `big` bằng little-endian, kết quả vẫn là **một số nguyên hợp lệ** nhưng **khác giá trị mong muốn**. Đây là lỗi nguy hiểm vì dữ liệu không nhất thiết gây exception.

### Biểu diễn số âm

Với một số nguyên có dấu 16 bit theo **two's complement**, `-2` được biểu diễn như `0xFFFE`:

```python
raw = (-2).to_bytes(2, "big", signed=True)
assert raw == bytes.fromhex("fffe")
assert int.from_bytes(raw, "big", signed=True) == -2
assert int.from_bytes(raw, "big", signed=False) == 65534
```

**Cùng bytes nhưng khác ý nghĩa** nếu một bên giải mã signed và bên kia giải mã unsigned.

### Alignment và padding

Struct trong C/C++ có thể chứa **padding/alignment** do ABI và compiler quy định. Không nên ghi trực tiếp toàn bộ bytes vùng nhớ của struct rồi coi đó là định dạng bền vững, tương thích giữa máy khác kiến trúc hoặc compiler khác.

Một định dạng trao đổi tốt phải định nghĩa **độ dài trường, thứ tự byte, giá trị hợp lệ và layout** độc lập với bộ nhớ nội bộ của chương trình.

## 12. Định nghĩa một bản ghi nhị phân bằng `struct`

Giả sử một thiết bị đo nhiệt độ gửi bản ghi gồm:

- **sensor_id:** số nguyên unsigned 16 bit.
- **temperature_milli_c:** số nguyên có dấu 32 bit biểu diễn **milli-độ C**.
- **quality:** một byte unsigned.

Chọn định dạng **big-endian**, không padding:

```text
Offset  Size   Field
0       2      sensor_id (uint16 BE)
2       4      temperature_milli_c (int32 BE)
6       1      quality (uint8)
Total:  7 bytes
```

### Đóng/mở với Python

```python
import struct

FORMAT = "!HiB"
RECORD_SIZE = struct.calcsize(FORMAT)
assert RECORD_SIZE == 7

encoded = struct.pack(FORMAT, 17, 23500, 1)
sensor_id, temperature_milli_c, quality = struct.unpack(FORMAT, encoded)

assert sensor_id == 17
assert temperature_milli_c == 23500
assert quality == 1
assert temperature_milli_c / 1000 == 23.5
```

Trong format string, `!` chọn **network/big-endian, standard sizes và không native alignment**; `H` là unsigned short 2 byte, `i` là signed int 4 byte, `B` là unsigned char 1 byte theo định nghĩa module `struct`.

### Vì sao không gửi trực tiếp số float trong mọi trường hợp?

Số dấu phẩy động có những giới hạn biểu diễn và tính toán. Với dữ liệu như tiền tệ, thường cần **số nguyên đơn vị nhỏ nhất**. Với cảm biến, lưu nhiệt độ bằng milli-độ có thể đơn giản hóa quy ước độ chính xác và tránh một số bất đồng giải mã số thập phân.

Tuy vậy, việc chọn `int32 milli_c` phải có **dải hợp lệ** và quy tắc xử lý sensor error; không phải mọi bài toán đo lường đều phù hợp fixed-point.

### Kiểm tra độ dài trước khi giải mã

```python
def decode_sensor_record(raw: bytes) -> tuple[int, int, int]:
    if len(raw) != RECORD_SIZE:
        raise ValueError("Sai kích thước bản ghi")
    sensor_id, milli_c, quality = struct.unpack(FORMAT, raw)
    if quality not in {0, 1}:
        raise ValueError("Chất lượng bản ghi không hợp lệ")
    return sensor_id, milli_c, quality
```

Chỉ kiểm tra kích thước **chưa chứng minh** dữ liệu thực sự đến từ sensor được cấp quyền; muốn xác thực nguồn và tính toàn vẹn trước tấn công, cần cơ chế bảo mật phù hợp.

## 13. Binary file format: magic bytes, phiên bản và độ dài

Nếu một file nhị phân được thiết kế cho nhiều phiên bản phần mềm, chỉ ghi một dãy record có thể không đủ. Người đọc cần biết:

- **Đây có đúng loại file không?**
- **Phiên bản nào đang được sử dụng?**
- **Có bao nhiêu byte/record?**
- **Có bị cắt cụt hoặc hỏng không?**
- **Trường nào bắt buộc, trường nào tùy chọn?**

### Đề xuất một header minh họa

```text
Offset   Size   Meaning
0        4      Magic ASCII: "SNSR"
4        1      Version: 1
5        1      Flags: 0 (chưa dùng)
6        4      Record count, uint32 big-endian
10       ...    Exactly count records, mỗi record 7 byte
```

Tổng kích thước lý tưởng:

\[
S=10+7N\ \text{byte}
\]

với `N` là số bản ghi, không có metadata/trailer khác.

### Mã hóa/giải mã đơn giản

```python
import struct

MAGIC = b"SNSR"
VERSION = 1
HEADER_FMT = "!4sBBI"
RECORD_FMT = "!HiB"
HEADER_SIZE = struct.calcsize(HEADER_FMT)   # 10
ITEM_SIZE = struct.calcsize(RECORD_FMT)     # 7
MAX_RECORDS = 100_000


def encode_records(records: list[tuple[int, int, int]]) -> bytes:
    if len(records) > MAX_RECORDS:
        raise ValueError("Quá nhiều bản ghi")

    chunks = [struct.pack(HEADER_FMT, MAGIC, VERSION, 0, len(records))]
    for sensor_id, temp_milli, quality in records:
        if quality not in (0, 1):
            raise ValueError("quality phải là 0 hoặc 1")
        chunks.append(struct.pack(RECORD_FMT, sensor_id, temp_milli, quality))
    return b"".join(chunks)


def decode_records(raw: bytes) -> list[tuple[int, int, int]]:
    if len(raw) < HEADER_SIZE:
        raise ValueError("Header bị cắt cụt")

    magic, version, flags, count = struct.unpack(
        HEADER_FMT, raw[:HEADER_SIZE]
    )
    if magic != MAGIC or version != VERSION or flags != 0:
        raise ValueError("Không hỗ trợ loại file hoặc phiên bản/flags")
    if count > MAX_RECORDS:
        raise ValueError("Vượt giới hạn bản ghi")
    expected = HEADER_SIZE + count * ITEM_SIZE
    if len(raw) != expected:
        raise ValueError("Kích thước file không khớp header")

    records = []
    for i in range(count):
        start = HEADER_SIZE + i * ITEM_SIZE
        records.append(
            struct.unpack(RECORD_FMT, raw[start:start + ITEM_SIZE])
        )
    return records


sample = [(17, 23500, 1), (18, -500, 0)]
assert decode_records(encode_records(sample)) == sample
```

Đây là ví dụ định dạng nhỏ **để học**, không phải giải pháp file log nhị phân tối ưu. Hàm trả bytes và list nên dùng RAM tỷ lệ dữ liệu; với file lớn có thể áp dụng **streaming** và kiểm tra giới hạn trước khi cấp phát.

### Giới hạn của magic bytes

Magic `SNSR` giúp parser phát hiện sai loại file một cách sơ bộ nhưng **bốn byte đầu có thể bị giả mạo**. Một file có header đúng vẫn có thể chứa record sai, giá trị vượt miền nghiệp vụ hoặc dữ liệu do kẻ tấn công điều khiển.

### Vì sao version là một field?

Khi bản ghi tương lai thêm trường mới, phần mềm cũ cần biết có thể đọc hay phải từ chối. Có version rõ ràng giúp tránh trường hợp chương trình âm thầm đọc sai offset rồi nhận giá trị “hợp lệ giả”.

## 14. Serialization và deserialization là gì?

**Serialization** chuyển trạng thái logic như dict, object hoặc record thành biểu diễn có thể lưu/truyền. **Deserialization** đọc biểu diễn đó để khôi phục dữ liệu theo một hợp đồng:

```mermaid
flowchart LR
    A["Dữ liệu trong chương trình"] --> B["Serializer + schema"]
    B --> C["Bytes trong file hoặc network"]
    C --> D["Deserializer + validation"]
    D --> E["Dữ liệu trong chương trình khác/lần chạy khác"]
```

Một serializer tốt **không nhất thiết** phục hồi toàn bộ object sống:

- File handle đang mở thường không thể phục hồi đúng bằng một số nguyên descriptor cũ.
- Lock/thread/task có vòng đời và ngữ nghĩa hệ điều hành.
- Python object có thể chứa aliasing, chu trình và tham chiếu tới dữ liệu ngoài.
- Cấu trúc dữ liệu có thể có trường cache chỉ nên tính lại.

Trong trao đổi dữ liệu, thường ưu tiên **DTO (data transfer object)**: một biểu diễn rõ những trường được phép xuất, thay vì “ghi tất cả bộ nhớ của object”.

### Serialization không giống compression

- **Serialization:** quyết định **cấu trúc và ý nghĩa** bytes.
- **Compression:** dùng cách biểu diễn khác để giảm dung lượng khi phù hợp.
- **Encryption:** biến dữ liệu để bảo vệ bí mật theo cơ chế mật mã.
- **Encoding:** có thể nói đến việc biến dữ liệu thành biểu diễn khác, ví dụ văn bản thành UTF-8 hoặc binary thành Base64.

Ví dụ “JSON → UTF-8 → gzip → encryption” gồm nhiều phép biến đổi theo **các hợp đồng riêng**. Đổi thứ tự hoặc giải mã sai có thể khiến dữ liệu không đọc được.

### Một bản sao bytes không tự tương đương bản sao dữ liệu nghiệp vụ

Sao chép file JSON tạo một bản sao byte tại thời điểm thao tác phù hợp; nhưng nếu file gốc đang được ghi, nội dung bản copy có thể không phải một **snapshot nhất quán**. Với dữ liệu đang cập nhật, cần giao thức ghi/khóa/transaction rõ.

## 15. JSON: định dạng trao đổi văn bản phổ biến

**JSON (JavaScript Object Notation)** biểu diễn dữ liệu dưới dạng một tập kiểu cấu trúc đơn giản:

- Object: cặp **tên–giá trị**.
- Array: danh sách có thứ tự.
- String.
- Number.
- Boolean `true`/`false`.
- `null`.

```json
{
  "order_id": "OD-204",
  "currency": "VND",
  "lines": [
    {"sku": "BOOK", "quantity": 2, "price_minor": 25000},
    {"sku": "PEN", "quantity": 3, "price_minor": 10000}
  ],
  "paid": false,
  "coupon": null
}
```

JSON dễ trao đổi giữa nhiều ngôn ngữ và hỗ trợ cấu trúc lồng nhau. Nhưng **JSON không tự định nghĩa schema nghiệp vụ**: người đọc vẫn cần biết `quantity` có phải số nguyên dương, `currency` được phép giá trị nào, và `coupon: null` khác gì trường vắng mặt.

### Python đọc/ghi JSON đúng encoding

```python
import json
from pathlib import Path

order = {
    "order_id": "OD-204",
    "customer_name": "Hà",
    "paid": False,
    "lines": [{"sku": "BOOK", "quantity": 2}],
}

path = Path("order.json")
with path.open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(order, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

with path.open("r", encoding="utf-8") as handle:
    restored = json.load(handle)

assert restored == order
```

`ensure_ascii=False` giúp người đọc nhìn trực tiếp chữ có dấu trong file UTF-8, thay vì các chuỗi escape Unicode dài. `indent=2` hỗ trợ đọc bằng mắt nhưng làm file lớn hơn so với compact JSON.

### JSON không có comment trong cú pháp chuẩn

```text
// comment kiểu này không nằm trong JSON tiêu chuẩn
{ "enabled": true }
```

Một số sản phẩm hỗ trợ JSON với comment hoặc JSON5, nhưng đó là **dialect/định dạng khác** hoặc tiện ích bổ sung. Đừng gửi file có comment cho parser JSON chuẩn và mong nó luôn chấp nhận.

### Không có kiểu số nguyên/timestamp tiền tệ riêng trong JSON

JSON có kiểu number theo cú pháp, nhưng **ngôn ngữ nhận** có thể ánh xạ number khác nhau. JSON cũng không có kiểu ngày giờ, bytes, set hoặc tuple native. Cần định nghĩa chúng bằng **schema và quy ước**, như chuỗi thời gian ISO 8601, số nguyên đơn vị tiền nhỏ nhất, Base64 có ghi rõ hoặc đối tượng có trường type.

## 16. Những giới hạn cần thiết kế rõ khi dùng JSON

### Số lớn giữa các ngôn ngữ

JavaScript thông thường sử dụng `Number` dựa trên IEEE 754 binary64; các số nguyên chỉ được biểu diễn **chính xác liên tiếp** trong vùng:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

Ví dụ một ID số lớn hơn giới hạn ấy được xuất thành JSON number có thể bị làm tròn khi phía nhận chuyển thành JavaScript `Number`:

```javascript
const value = JSON.parse('{"id":9007199254740993}');
console.log(value.id); // 9007199254740992 trong môi trường JS Number thông thường
```

Nếu ID là định danh chứ không dùng để tính toán, **dùng string** có thể phù hợp hơn:

```json
{"id": "9007199254740993"}
```

Không tự kết luận mọi number JSON lớn đều mất chính xác ở mọi ngôn ngữ: Python `int` có độ dài tùy ý theo giới hạn tài nguyên, nhưng **hợp đồng liên ngôn ngữ** phải xét bên nhận.

### NaN và Infinity

JSON tiêu chuẩn không có literal `NaN`, `Infinity` hoặc `-Infinity`. Python `json.dumps` mặc định có thể xuất các giá trị này theo chế độ không nghiêm ngặt trong một số trường hợp:

```python
import json
import math

try:
    json.dumps({"measure": math.nan}, allow_nan=False)
except ValueError:
    print("Giá trị NaN không hợp lệ cho JSON chuẩn")
```

**Khi trao đổi hệ thống**, dùng `allow_nan=False` hoặc validation thích hợp để tránh tạo JSON không chuẩn. Quy tắc thay NaN bằng `null` hay từ chối record phải được quy định theo nghiệp vụ.

### Số tiền và số thập phân

`0.1 + 0.2` trong floating-point nhị phân có thể không bằng chính xác `0.3`. Với tiền:

```json
{"currency": "USD", "amount_minor": 1999}
```

ý nghĩa `amount_minor=1999` cần được định nghĩa theo **đơn vị nhỏ nhất của tiền tệ/hợp đồng**. Một số tiền tệ không dùng hai chữ số thập phân; không nên giả định mọi `minor` bằng 1/100 đơn vị lớn.

### Trường thiếu khác `null`

Hai object:

```json
{"nickname": null}
```

và

```json
{}
```

không nhất thiết có cùng ý nghĩa. Một API cập nhật một phần có thể hiểu **thiếu field = không đổi**, **null = xóa giá trị**, hoặc quy tắc khác. Phải chỉ rõ trong schema, không suy theo trực giác.

### Khóa trùng tên

Một JSON object có thể xuất hiện văn bản như:

```json
{"role": "user", "role": "admin"}
```

Các parser có thể xử lý khóa trùng khác nhau; nhiều thư viện giữ giá trị cuối. Với dữ liệu có ảnh hưởng bảo mật, nên **phát hiện/từ chối khóa trùng** nếu hợp đồng yêu cầu mỗi key duy nhất.

Ví dụ phát hiện với Python:

```python
import json


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Khóa JSON bị trùng: {key}")
        result[key] = value
    return result


json.loads('{"ok":true}', object_pairs_hook=no_duplicate_keys)
```

Đây là ví dụ kiểm tra trùng key trong các object được giải mã; vẫn cần giới hạn kích thước, độ sâu và schema.

### Thứ tự key

Không dùng thứ tự thành viên trong JSON object làm ngữ nghĩa nghiệp vụ nếu hợp đồng không quy định. Nếu cần **hash hoặc chữ ký số** trên nội dung JSON, phải định nghĩa **canonicalization** hoặc ký chính byte của biểu diễn đã thỏa thuận, thay vì giả định hai serializer tự tạo byte giống nhau.

## 17. CSV: dữ liệu dạng bảng nhưng nhiều chi tiết không hiển nhiên

**CSV (Comma-Separated Values)** thường biểu diễn các dòng gồm những trường phân cách, nhưng nhiều dialect được sử dụng:

- Dấu phân cách `,`, `;` hoặc tab.
- Quy tắc dấu nháy `"` và escape.
- Header có hay không.
- Encoding và newline.
- Cách biểu diễn ô trống, `null`, số, ngày giờ và dấu thập phân.

```csv
order_id,name,quantity,notes
OD-1,Lan,2,Normal
OD-2,"Minh, An",1,"Ghi chú có dấu phẩy"
OD-3,Hà,3,"Dòng một
Dòng hai"
```

Một trường CSV có thể chứa **dấu phẩy, dấu nháy hoặc newline** khi được quote theo dialect. Vì vậy **`split(",")` không phải CSV parser tổng quát**.

### Đọc CSV bằng module chuẩn Python

```python
import csv

with open("orders.csv", "r", encoding="utf-8", newline="") as handle:
    reader = csv.DictReader(handle)
    for row in reader:
        quantity = int(row["quantity"])
        print(row["order_id"], quantity)
```

`newline=""` là cách được khuyến nghị khi dùng `csv` module trong Python, để module xử lý newline theo dialect thay vì text layer chuyển đổi không mong muốn. `DictReader` mặc định trả **chuỗi** cho dữ liệu trong ô; ép kiểu và validation là trách nhiệm của ứng dụng.

### Ghi CSV đúng quoting

```python
import csv

rows = [
    {"id": "OD-1", "name": "Hà", "notes": 'Ghi "quan trọng"'},
    {"id": "OD-2", "name": "Lan, An", "notes": "Hai dòng\nGhi chú"},
]

with open("export.csv", "w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=["id", "name", "notes"])
    writer.writeheader()
    writer.writerows(rows)
```

CSV writer chịu trách nhiệm quoting. Tệp kết quả có thể có nhiều **dòng vật lý** cho một record có newline trong trường `notes`, nhưng parser CSV hiểu đúng ranh giới record theo dialect.

### CSV không có schema kiểu dữ liệu tự mô tả

Chuỗi `"00123"` có thể là **mã bưu chính/mã hàng** cần giữ số 0 đầu, không phải số 123. Nếu ứng dụng bảng tính tự đoán kiểu, dữ liệu có thể bị thay đổi khi import.

Ngoài ra, `"2026-01-02"` là ngày, chuỗi hay ID? `"1,25"` là số với dấu thập phân kiểu locale hay hai trường? **Phải định nghĩa schema và dialect** thay vì để trình nhập tự suy.

### CSV formula injection

Khi mở CSV trong một số ứng dụng bảng tính, ô bắt đầu bằng ký tự như `=`, `+`, `-` hoặc `@` có thể được diễn giải là **công thức** theo phần mềm/cấu hình. Nếu dữ liệu xuất chứa **giá trị do người dùng không tin cậy cung cấp**, có nguy cơ gây công thức ngoài ý muốn.

Ví dụ giá trị tên do người dùng nhập:

```text
=1+1
```

Không nên xuất bừa những giá trị này rồi giả định chúng luôn được hiển thị dưới dạng text. Cần chọn **chính sách escaping/sanitization dành cho phần mềm nhận cụ thể**, hoặc xuất dạng workbook với cell type text được kiểm soát khi phù hợp; tránh làm biến đổi dữ liệu nghiệp vụ trong kho nguồn chỉ để giải quyết một kiểu hiển thị.

### Chọn CSV khi nào?

CSV phù hợp với **bảng phẳng**, công cụ spreadsheet và hệ thống batch có dialect rõ. Nó kém phù hợp khi cần biểu diễn tự nhiên **object lồng nhau, array, kiểu dữ liệu phức tạp hoặc quan hệ nhiều–nhiều**, trừ khi có mô hình bảng và schema bên ngoài.

## 18. XML: cấu trúc phân cấp, thuộc tính và namespace

**XML (Extensible Markup Language)** biểu diễn dữ liệu dạng cây bằng element, attribute và text:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order id="OD-1">
  <customer>Hà</customer>
  <lines>
    <line sku="BOOK" quantity="2"/>
    <line sku="PEN" quantity="3"/>
  </lines>
</order>
```

XML có những khả năng như **namespace, schema, attribute, mixed content, processing instruction** tùy use case. Nó thường được dùng trong tài liệu, cấu hình, các hệ thống enterprise và những giao thức có hệ sinh thái XML.

### Element và attribute không có ngữ nghĩa nghiệp vụ mặc định

Trong ví dụ, `quantity="2"` ban đầu là **text trong thuộc tính**. Hợp đồng/schema phải nói đây là số nguyên dương. XML parser có thể xác nhận cú pháp well-formed mà vẫn chấp nhận một đơn hàng vô nghĩa về nghiệp vụ.

### Namespace

Hai nhóm có thể cùng dùng element `<id>` nhưng với nghĩa khác nhau. XML namespace giúp phân biệt tên theo URI namespace, chẳng hạn:

```xml
<root xmlns:pay="urn:example:payments">
  <pay:id>PAY-1</pay:id>
</root>
```

Prefix `pay` là ký hiệu được ánh xạ tới namespace URI; không nên coi prefix chữ cái là danh tính duy nhất.

### XML và bảo mật parser

XML có những tính năng về **entity và tài nguyên ngoài**. Với dữ liệu XML không tin cậy, nếu parser bật xử lý thực thể/tài nguyên ngoài không phù hợp có thể gặp **XXE (XML External Entity)**, nội dung ngoài ý muốn hoặc cạn tài nguyên.

Khi nhận XML từ mạng, cần dùng thư viện/parser với **cấu hình hạn chế external entities/DTD/network access**, giới hạn kích thước/độ sâu và validation theo schema.

### JSON hay XML?

JSON thường gọn cho API kiểu object/array; XML có ưu thế ở những hệ sinh thái cần **markup phức tạp, namespace, tài liệu có mixed content hoặc schema XML**. Không thể chọn chỉ từ câu “JSON mới hơn XML”: **hợp đồng giữa hai bên và công cụ hiện có** quyết định.

## 19. YAML, TOML, INI: các định dạng cấu hình và giới hạn

Không phải mọi tệp text cần là JSON. Một chương trình còn có thể đọc:

- **YAML:** cấu trúc mapping/sequence, cú pháp thuận tiện cho nhiều cấu hình, nhưng có quy tắc đặc thù về typing, anchors/aliases và parser.
- **TOML:** cú pháp cấu hình với bảng, mảng và những kiểu giá trị được quy định; phổ biến ở nhiều công cụ phát triển.
- **INI:** nhóm section/key-value đơn giản, nhưng cú pháp/escaping/typing khác nhau giữa implementation.

### Ví dụ cùng một ý tưởng

YAML:

```yaml
service:
  host: "127.0.0.1"
  port: 8080
  enabled: true
```

TOML:

```toml
[service]
host = "127.0.0.1"
port = 8080
enabled = true
```

INI (theo một dialect thông dụng):

```ini
[service]
host = 127.0.0.1
port = 8080
enabled = true
```

Các đoạn trên **không có nghĩa** ba parser luôn tạo đúng một object cùng kiểu. Ví dụ một INI parser có thể coi mọi giá trị ban đầu là chuỗi; YAML có các quy tắc typing/phiên bản/parser khác nhau.

### Không dùng parser YAML cho object tùy ý từ nguồn lạ

Một số thư viện YAML hỗ trợ cơ chế tạo object/tags đặc biệt; **unsafe deserialization** có thể nguy hiểm khi dữ liệu do bên không tin cậy kiểm soát. Với PyYAML, khi chỉ cần kiểu dữ liệu cơ bản, dùng `safe_load` thay cho loader có thể dựng object tùy ý:

```python
# Minh họa nếu môi trường đã cài PyYAML:
import yaml

data = yaml.safe_load("enabled: true\nport: 8080\n")
assert data == {"enabled": True, "port": 8080}
```

`safe_load` hạn chế một số cơ chế nguy hiểm **không có nghĩa** dữ liệu đã được tin cậy: vẫn cần giới hạn kích thước, độ sâu, aliases và validation schema theo nguồn.

### Configuration file cũng là một giao diện

Nếu file cấu hình sửa từ `timeout_seconds` sang `timeout_ms` mà không quản lý phiên bản, chương trình cũ có thể hiểu sai hoặc bỏ field. Vì vậy **cấu hình cũng cần schema, validation, thay đổi có kiểm soát và rollback**.

## 20. NDJSON/JSON Lines: nhiều bản ghi trong một luồng

Một JSON document thông thường có thể là một object hoặc array:

```json
[
  {"id": 1, "event": "login"},
  {"id": 2, "event": "logout"}
]
```

Nếu append trực tiếp thêm một JSON object phía sau document ấy, ta thường **không tạo một JSON document chuẩn duy nhất**:

```text
{"id":1}{"id":2}
```

Một lựa chọn cho luồng record là **NDJSON (Newline Delimited JSON)** hoặc JSON Lines theo quy ước tương ứng: mỗi dòng không rỗng chứa **một JSON value** đã được mã hóa thành text, kết thúc bởi newline.

```text
{"id":1,"event":"login"}
{"id":2,"event":"logout"}
{"id":3,"event":"purchase","amount_minor":3400}
```

### Vì sao dễ streaming?

Người đọc có thể xử lý từng dòng mà không cần parse một array khổng lồ:

```python
import json
from pathlib import Path


def read_events(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue  # Chỉ khi hợp đồng cho phép bỏ dòng trống.
            try:
                event = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Dòng {line_number} không phải JSON hợp lệ"
                ) from error
            yield event
```

**Chú ý:** bỏ dòng trống có thể đúng với một bộ log, nhưng một dialect NDJSON nghiêm ngặt có thể không cho phép dòng trống hoặc có quy tắc khác. Cần thống nhất trong hợp đồng.

### Newline trong chuỗi JSON

Khi một JSON string chứa ký tự xuống dòng logic, serializer chuẩn sẽ **escape newline** trong string thành dạng `\n` bên trong biểu diễn JSON; bản ghi vẫn nằm trên một dòng vật lý.

```python
import json

value = {"message": "Dòng 1\nDòng 2"}
encoded = json.dumps(value, ensure_ascii=False)
assert "\n" not in encoded  # Newline trong field được escape.
```

### Vấn đề append nửa chừng

Nếu chương trình đang ghi một record nhưng process chết, file có thể có **dòng cuối bị cắt cụt**. Người đọc cần chính sách: từ chối toàn file, bỏ dòng cuối chưa hoàn chỉnh trong quy trình khôi phục có kiểm chứng, hay duy trì offset của record cuối đã được xác nhận.

**NDJSON thuận tiện để append/stream nhưng không tự cung cấp giao dịch, exactly-once hoặc durability.**

## 21. Định dạng nhị phân để trao đổi: CBOR, MessagePack, Protobuf, Avro

Khi dữ liệu lớn hoặc được truyền thường xuyên, định dạng text có thể tạo overhead về **kích thước và parsing**. Một số định dạng nhị phân phục vụ những yêu cầu khác nhau:

| Định dạng | Ý tưởng nổi bật | Khi đáng cân nhắc |
| --- | --- | --- |
| **CBOR** | Biểu diễn kiểu dữ liệu theo binary, không nhất thiết cần schema ngoài cho các giá trị cơ bản | Hệ thống cần biểu diễn dữ liệu phong phú/gọn, giao thức IoT |
| **MessagePack** | Cấu trúc dữ liệu giống các kiểu JSON phổ biến dưới dạng binary | Trao đổi object/array nhẹ trong hệ sinh thái hỗ trợ |
| **Protocol Buffers** | Định dạng nhị phân theo message schema với field numbers | RPC, dịch vụ đa ngôn ngữ, schema evolution |
| **Avro** | Dữ liệu gắn với schema và cơ chế schema resolution | Hệ thống dữ liệu phân tán, message hoặc file block |

Đây là **đặc trưng tổng quát**, không phải đánh giá chắc chắn rằng định dạng A luôn nhỏ/nhanh hơn B. Kích thước và tốc độ còn phụ thuộc schema, giá trị thực, thư viện, nén và cấu hình.

### Binary không có nghĩa “không có schema”

Một số định dạng binary tự mô tả kiểu cơ bản, một số cần schema ngoài hoặc field numbers:

- Protobuf reader cần biết **schema message** để diễn giải đầy đủ ý nghĩa field.
- Avro có các cách mang hoặc cung cấp schema khác nhau, thường dựa vào schema để hiểu dữ liệu.
- CBOR/MessagePack có thể giải mã nhiều kiểu cơ bản không cần file schema riêng, nhưng **ý nghĩa nghiệp vụ** vẫn phải được thỏa thuận.

### Protobuf và field number

Trong một kiểu schema Protobuf khái niệm:

```protobuf
syntax = "proto3";

message SensorReading {
  uint32 sensor_id = 1;
  sint32 temperature_milli_c = 2;
  uint32 quality = 3;
}
```

Các số `1`, `2`, `3` là **field numbers** dùng cho encoding; chúng không phải vị trí byte cố định. Các type và quy tắc của Protobuf quyết định wire representation. Khi tiến hóa schema, không tùy ý tái sử dụng field number đã xóa với ý nghĩa khác.

### Binary format có thể không dễ diff bằng mắt

Với JSON, Git diff có thể chỉ ra một field thay đổi; với binary, người dùng thường cần **công cụ giải mã/sơ đồ hóa schema**. Đổi lại, một số workload được lợi từ payload gọn và parse hiệu quả hơn. Phải đánh giá đúng môi trường và dữ liệu.

## 22. Dữ liệu phân tích theo cột: Parquet và sự khác biệt so với CSV

Đối với bảng dữ liệu rất lớn, định dạng như **Apache Parquet** tổ chức dữ liệu theo **cột** (cùng các cấu trúc row group/page và metadata) thay vì chỉ ghi từng dòng text như CSV.

### Ví dụ bài toán

Một bảng có 100 triệu record:

```text
timestamp | sensor_id | temperature | location | debug_notes
```

Một truy vấn chỉ cần cột `temperature` và `timestamp`. Với định dạng cột, hệ thống có thể **chỉ đọc những cột cần**, tận dụng compression/encoding riêng cho cột và một số metadata để giảm I/O theo điều kiện.

### Không có định dạng nào tối ưu cho mọi thao tác

| Nhu cầu | CSV/text row-like | Parquet/columnar |
| --- | --- | --- |
| Người đọc bằng mắt | Dễ | Cần công cụ |
| Append một sự kiện đơn giản | Có thể tiện với NDJSON/CSV theo hợp đồng | Không phải trường hợp lý tưởng nhất |
| Quét vài cột trên dữ liệu lớn | Có thể phải parse nhiều trường không dùng | Có thể tiết kiệm I/O nhờ projection |
| Cập nhật một dòng duy nhất tại chỗ | Không đơn giản | Cũng không là điểm mạnh mặc định |
| Nén nhiều giá trị tương tự | Tùy công cụ | Thường có thiết kế cho nén/encoding theo cột |
| Schema rõ ràng | Thường cần schema ngoài | Metadata/schema phong phú hơn |

Parquet là **định dạng lưu trữ**, không tự cung cấp transaction đa người ghi, index tùy ý hay quyền truy cập theo user. Những hệ thống lakehouse có thể thêm **metadata/transaction layer** để giải quyết các yêu cầu đó.

### Row-oriented và column-oriented là đánh đổi truy cập

Đọc một bản ghi đầy đủ thường thuận với dữ liệu theo dòng; tính tổng một cột trên tập dữ liệu lớn thường thuận với dữ liệu theo cột. Đây là một ví dụ trực tiếp về **data locality và mô hình chi phí I/O** trong khoa học máy tính.

## 23. Schema: hợp đồng khiến dữ liệu có thể được hiểu lâu dài

**Schema** mô tả cấu trúc và ràng buộc của dữ liệu, ví dụ:

- Danh sách các field, tên và kiểu.
- Field bắt buộc/tùy chọn.
- Giá trị có thể null hay không.
- Miền giá trị, đơn vị và giới hạn.
- Quan hệ giữa các trường.
- Phiên bản và chính sách tương thích.

### Một record không chỉ gồm tên và kiểu

Giả sử:

```json
{
  "sensor_id": "S-12",
  "timestamp": "2026-01-01T00:00:00Z",
  "temperature": 23.5
}
```

Nếu một hệ thống hiểu `temperature` bằng **độ C**, hệ thống khác hiểu bằng **độ F**, cả hai có thể parse JSON thành công mà kết quả nghiệp vụ sai. Một schema tốt nên dùng tên và tài liệu đủ rõ, ví dụ `temperature_c`, hoặc có field unit hợp lệ.

### Ba mức kiểm tra

1. **Cú pháp:** dữ liệu có phải JSON/CSV/binary hợp lệ?
2. **Schema:** field/kiểu/giới hạn có đúng?
3. **Nghiệp vụ:** quan hệ giữa các trường và quyền thao tác có hợp lệ?

Ví dụ JSON hợp lệ:

```json
{"quantity": -10, "price_minor": 5000}
```

Parser JSON không có lý do từ chối `-10` chỉ vì người bán không cho đặt số lượng âm. **Business validation** phải thực thi ràng buộc ấy.

### Một schema JSON minh họa

```json
{
  "type": "object",
  "properties": {
    "sku": {"type": "string", "minLength": 1},
    "quantity": {"type": "integer", "minimum": 1},
    "price_minor": {"type": "integer", "minimum": 0}
  },
  "required": ["sku", "quantity", "price_minor"],
  "additionalProperties": false
}
```

Đây là cấu trúc kiểu **JSON Schema** minh họa, không tự chạy khi gọi `json.loads`. Cần một **schema validator** tương thích draft/spec được chọn và những kiểm tra nghiệp vụ/authorization bổ sung.

### Schema cần được kiểm soát cùng dữ liệu

Nếu một file binary không lưu version hoặc schema ID, sau 5 năm có thể không biết bytes `00 01 02` từng có ý nghĩa gì. Nên lưu hoặc tham chiếu **schema/version** có thể xác định, cùng tài liệu về đơn vị, encoding và ý nghĩa field.

## 24. Thay đổi schema mà không làm hỏng người đọc cũ

Trong hệ thống phân tán, producer và consumer thường không được nâng cấp đồng thời. Một service mới có thể xuất field mới trong khi consumer cũ vẫn chạy.

### Các khái niệm tương thích

- **Backward compatibility:** reader mới có thể đọc dữ liệu do writer cũ tạo (theo quy ước đánh giá tương thích).
- **Forward compatibility:** reader cũ có thể đọc dữ liệu do writer mới tạo (trong phạm vi thay đổi được hỗ trợ).
- **Full compatibility:** cả hai chiều theo hợp đồng tương ứng.

Thuật ngữ có thể được định nghĩa khác nhau trong từng hệ schema registry/giao thức; khi áp dụng cần nêu rõ **“reader phiên bản nào đọc writer phiên bản nào”**.

### Ví dụ thêm field tùy chọn

Phiên bản 1:

```json
{"id": "S-1", "temperature_c": 23.5}
```

Phiên bản 2:

```json
{"id": "S-1", "temperature_c": 23.5, "quality": "good"}
```

Nếu reader v1 **bỏ qua field lạ**, nó có thể vẫn đọc được v2. Nhưng nếu reader v1 từ chối mọi field ngoài schema, tính tương thích này **không tồn tại**. Muốn backward/forward compatible phải thiết kế **cả producer, consumer và validator** theo quy tắc thống nhất.

### Thay đơn vị là thay đổi ngữ nghĩa

Đổi `temperature_c` thành `temperature_f` hoặc vẫn giữ tên nhưng đổi đơn vị mà không có dấu hiệu là **breaking change về ngữ nghĩa**, dù kiểu number không đổi. Cần field mới, migration hoặc version rõ.

### Đổi tên và xóa field

Nếu reader cũ cần `customer_id` mà writer mới chỉ xuất `client_id`, reader cũ có thể lỗi hoặc hiểu thiếu. Một lộ trình chuyển đổi:

1. Thêm field mới, tạm tiếp tục cung cấp field cũ trong giai đoạn cần.
2. Nâng cấp consumer để chấp nhận quy ước mới.
3. Đo producer/consumer còn dùng field cũ.
4. Thu hồi field cũ theo chính sách version và migration.

### Schema evolution của định dạng nhị phân

Một số định dạng như Protobuf và Avro có cơ chế thiết kế cho schema evolution, nhưng không phải **mọi thay đổi** đều an toàn. Thay field number, đổi kiểu không tương thích, thay ý nghĩa default hoặc tái sử dụng tag có thể gây lỗi nghiêm trọng.

### Không chỉ quản lý cú pháp

File có schema hợp lệ nhưng dữ liệu đã được **migrate sai**, timestamp bị đổi timezone, số tiền bị đổi đơn vị hoặc record trùng ID vẫn có thể hỏng nghiệp vụ. Do đó versioning cần đi cùng **kiểm thử giá trị, logic và quy trình khôi phục**.

## 25. Dữ liệu không tin cậy và nguy cơ deserialization

Một file đến từ Internet hoặc người dùng khác là **đầu vào không tin cậy**, dù có đuôi `.json`, `.yaml`, `.png` hoặc được nén trong archive. Parser có thể gặp dữ liệu cố ý làm sai quy tắc hoặc gây tiêu tốn tài nguyên.

### Không deserialization tùy ý thành object thực thi

Một số định dạng/khả năng serialize dùng nội bộ ngôn ngữ có thể **khôi phục object với hành vi thực thi code**, không chỉ giải mã dữ liệu.

Trong Python, **`pickle` không an toàn với dữ liệu không tin cậy**: việc unpickle dữ liệu do kẻ tấn công kiểm soát có thể thực thi hành vi ngoài ý muốn. Không dùng `pickle.load` cho file tải lên hoặc message từ phía không tin cậy chỉ vì nó “nhanh hơn JSON”.

```python
import json

# Dữ liệu do client gửi: parse một định dạng dữ liệu, không unpickle.
raw = '{"id":"R-12","quantity":2}'
record = json.loads(raw)
if not isinstance(record, dict):
    raise ValueError("Root JSON phải là object")
```

JSON parser **không tự thực thi object Python từ nội dung JSON theo cơ chế pickle**, nhưng JSON vẫn có thể gây **cạn RAM/CPU** nếu payload khổng lồ hoặc lồng sâu; app vẫn cần validation.

### Kích thước, độ sâu và số phần tử

Hệ thống nhận file nên áp các giới hạn:

- Kích thước byte của input trước khi parse.
- Độ sâu nesting.
- Số record, số field, độ dài string.
- Số bytes sau giải nén.
- Thời gian xử lý và ngân sách CPU/RAM.

Một file nén nhỏ có thể giải ra dữ liệu khổng lồ (**decompression bomb**). Đừng cấp phát buffer dựa hoàn toàn vào trường `length` tự khai báo từ dữ liệu chưa xác thực.

### Đường dẫn trong archive

Archive có thể chứa entry path như `../outside.txt` hoặc absolute path. Nếu ứng dụng giải nén bằng cách nối path bất cẩn, nó có thể ghi ra ngoài thư mục dự kiến (**path traversal**). Symlink, hard link và cách giải quyết đường dẫn của OS cũng cần xem xét.

Một chính sách an toàn cần giới hạn đường dẫn đích, xác thực entry, xử lý link đúng và kiểm tra quyền theo môi trường. **Không phải chỉ gọi `Path.resolve()` một lần là đủ chống mọi TOCTOU** nếu người khác có thể sửa cấu trúc thư mục trong lúc giải nén.

### MIME type và extension

Nội dung có thể không khớp `Content-Type` hoặc extension. Dùng parser phù hợp, giới hạn input và kiểm tra dữ liệu thật. Đừng dựa duy nhất vào chuỗi `image/png` do client cung cấp để quyết định file không chứa nguy cơ.

### Lộ dữ liệu khi serialize

`json.dumps(object.__dict__)` hoặc một serializer tự động có thể vô tình đưa **mật khẩu, access token, email riêng hoặc trạng thái nội bộ** vào file/log/response. DTO với danh sách field **được phép xuất** giúp thu hẹp rủi ro hơn cách tự xuất tất cả thuộc tính.

## 26. Buffering và ý nghĩa của `write`, `flush`, `close`

Khi một chương trình gọi `write`, dữ liệu có thể đi qua nhiều tầng:

```mermaid
flowchart TB
    A["Ứng dụng tạo bytes"] --> B["Runtime/text encoder"]
    B --> C["Buffered I/O"]
    C --> D["Kernel page cache / filesystem"]
    D --> E["Device cache / controller"]
    E --> F["Nonvolatile storage"]
```

Không phải mọi hệ thống đều dùng đúng mọi tầng này, và một số I/O bypass cache, dùng memory-mapped I/O hoặc giao thức lưu trữ từ xa. Sơ đồ giúp phân biệt **đã được API nhận** và **đã bền sau crash**.

### `write`

Một lời gọi `write` ở tầng thư viện có thể đưa bytes vào **buffer user space** hoặc yêu cầu kernel nhận bytes, tùy kiểu stream. Nó không nhất thiết chờ thiết bị lưu trữ hoàn thành ghi bền.

### `flush`

`flush` trên một file object Python chuyển dữ liệu còn đệm của **stream Python** xuống tầng dưới phù hợp. Nó **không tự bảo đảm** tất cả trang trong OS cache hoặc device cache đã được ghi bền.

### `close`

`close` hoàn tất vòng đời handle/stream và thường flush theo quy tắc; nó cũng có thể báo lỗi. Nhưng “đã đóng thành công” vẫn không phải chứng cứ chung cho **durability sau mất điện** trên mọi OS/filesystem.

### `fsync`

Trên những hệ hỗ trợ, `os.fsync(fd)` yêu cầu đồng bộ trạng thái file tới hệ thống lưu trữ theo ngữ nghĩa OS. Để đạt đúng **crash durability** cho một thao tác cập nhật, còn phải hiểu:

- Dữ liệu và metadata nào được đồng bộ.
- Filesystem và thiết bị tôn trọng lệnh đồng bộ tới mức nào.
- Tên file được tạo/thay có cần đồng bộ **directory** không.
- Có storage/network filesystem với bảo đảm đặc thù không.

Không nên coi `fsync` là phép “làm mọi giao dịch đa file tự động nguyên tử”.

## 27. Ghi file an toàn hơn: bản tạm rồi thay tên

Đoạn mã:

```python
with open("config.json", "w", encoding="utf-8") as f:
    f.write(new_text)
```

có thể **truncate file cũ ngay khi mở**, trước khi ghi xong file mới. Nếu process chết giữa chừng, file có thể rỗng hoặc chỉ chứa một phần JSON.

Một chiến lược hữu ích trên **filesystem hỗ trợ rename/replace nguyên tử khi đủ điều kiện**:

1. Viết nội dung hoàn chỉnh vào **file tạm nằm cùng filesystem/directory**.
2. Flush và đồng bộ file tạm nếu yêu cầu durability.
3. Thay tên file đích bằng file tạm trong một thao tác **atomic replace** theo hợp đồng OS/filesystem.
4. Nếu cần chịu được crash/mất điện ở mức tên file, đồng bộ metadata của **directory** theo cơ chế nền tảng.

### Ví dụ Python minh họa trên môi trường POSIX-like

```python
import json
import os
import tempfile
from pathlib import Path


def write_json_replace(path: Path, data: object) -> None:
    """Ví dụ thay một file JSON; không xử lý cạnh tranh nhiều writer."""
    path = Path(path)
    parent = path.parent
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temporary_path = Path(temp.name)
            json.dump(data, temp, ensure_ascii=False, indent=2, allow_nan=False)
            temp.write("\n")
            temp.flush()
            os.fsync(temp.fileno())

        os.replace(temporary_path, path)
        temporary_path = None

        # Trên một số hệ POSIX, đồng bộ directory giúp
        # tăng bảo đảm persistence của directory entry.
        if hasattr(os, "O_DIRECTORY"):
            directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
```

Đây là **mẫu giảng giải**, không phải một API đa nền tảng hoàn chỉnh hoặc một transaction:

- `os.replace` có hành vi nguyên tử với những điều kiện phù hợp, thường cần file tạm và đích ở **cùng filesystem**; trên Windows có những ràng buộc về handle đang mở/quyền truy cập.
- `O_DIRECTORY` và khả năng `fsync` directory không có sẵn/hợp lệ giống nhau trên mọi OS/filesystem; block kiểm tra ở trên **không bao phủ mọi ngoại lệ hoặc semantics**.
- Nếu một bước sau `os.replace` thất bại, **tên đích có thể đã được thay** dù hàm báo exception; cần phân biệt lỗi trước và sau điểm commit.
- **Quyền file tạm** có thể khác file cũ; khi thay tên, ACL/ownership/metadata cần được xét riêng.
- File tạm cần nằm trong thư mục được kiểm soát để tránh vấn đề quyền/đường dẫn; nguồn dữ liệu không tin cậy cần validation trước khi ghi.
- **Hai writer đồng thời** có thể cùng ghi rồi lần replace sau ghi đè lần trước. Atomic replace không tự tạo kiểm soát phiên bản.
- Một bản backup hoặc log khôi phục có thể cần thiết nếu lỗi ứng dụng tạo **nội dung hoàn chỉnh nhưng sai**.

### Atomic visibility khác crash durability

Khi replace nguyên tử được hỗ trợ, người đọc mở bằng path thường thấy **phiên bản cũ hoặc phiên bản mới**, không thấy file đang được ghi dở vào tên đích. Nhưng điều đó không tự đảm bảo sau mất điện phiên bản mới đã được lưu bền nếu thiếu cơ chế đồng bộ thích hợp.

**Một thao tác chỉ thay một tên file** cũng không tự đảm bảo thay nhiều file hoặc một record database trong cùng transaction.

## 28. Ghi đồng thời: lost update, khóa và version check

Giả sử một file JSON lưu:

```json
{"counter": 10}
```

Hai process cùng làm:

1. Đọc `counter=10`.
2. Tính `counter=11`.
3. Ghi lại file.

Kết quả có thể là **11 thay vì 12**, dù mỗi process dùng atomic replace an toàn để không tạo file dở. Đây là **lost update**, một vấn đề khác với partial write.

### Các giải pháp tùy môi trường

| Cơ chế | Giải quyết vấn đề gì? | Không tự giải quyết |
| --- | --- | --- |
| Atomic replace | Người đọc không thấy file đích được ghi nửa chừng, theo điều kiện hỗ trợ | Hai writer cùng đọc dữ liệu cũ |
| File lock/advisory lock | Tổ chức phối hợp giữa những process hợp tác | Process không tuân khóa; chính sách cross-platform |
| Optimistic concurrency/version | Phát hiện dữ liệu đã thay kể từ lúc đọc | Cần phép kiểm tra–ghi nguyên tử phù hợp |
| Transaction database | Cập nhật nhiều record theo isolation/atomicity phù hợp | Tự sửa sai logic nghiệp vụ |
| Append-only log | Giảm một số cập nhật trực tiếp, giữ sự kiện | Cạnh tranh append, phục hồi record cắt cụt, compaction |

### Một thiết kế đúng cần quy tắc sở hữu

Nếu nhiều writer phải cập nhật cùng trạng thái thường xuyên và cần tính đúng mạnh, **đặt trạng thái trong database hoặc dịch vụ sở hữu duy nhất** có thể đơn giản hơn tự viết giao thức khóa tệp. Một log append-only cũng cần quy định **kích thước record, vị trí commit, checksum, khôi phục sau crash và cơ chế multi-writer**.

### Checksum không sửa lost update

Một file bị ghi đè bằng nội dung `{"counter":11}` hoàn toàn hợp lệ có thể có checksum đúng. Checksum chỉ kiểm tra một dạng **tính toàn vẹn dữ liệu**, không chứng minh rằng hai yêu cầu tăng counter đã được xử lý đủ.

## 29. Độ bền, sao lưu và tính nhất quán sau sự cố

Cần phân biệt:

1. **File tồn tại:** có tên trong filesystem ở thời điểm quan sát.
2. **File hợp lệ:** parser và schema chấp nhận bytes.
3. **File được ghi bền:** theo bảo đảm hệ thống, nội dung đã được đồng bộ cần thiết.
4. **Hệ thống có thể khôi phục:** có bản backup/log/phiên bản đúng và quy trình phục hồi đã được kiểm thử.

### Không đồng nhất lưu thành công với có backup

Nếu một chương trình ghi đè file với dữ liệu nghiệp vụ sai và `fsync` thành công, dữ liệu **sai** có thể được lưu rất bền. Cần **backup/version history** để khôi phục nội dung đúng trước đó.

### Sao lưu trong lúc dữ liệu đang thay đổi

Copy file ứng dụng trong khi process khác đang ghi có thể thu được dữ liệu không nhất quán. Với database, phải dùng **giao thức backup/transaction log/snapshot** được hệ thống hỗ trợ; không tự copy vài file DB đang mở rồi kỳ vọng một bản backup hợp lệ.

### Xác minh bản backup

Một chiến lược phục hồi đáng tin:

- Có lịch backup và retention phù hợp.
- Bản backup được bảo vệ khỏi quyền xóa không cần thiết.
- Có checksum/hash và chính sách xác minh nguồn nếu cần.
- Có **restore test** định kỳ trên môi trường phù hợp.
- Có quy tắc mã hóa và quản lý khóa, tránh backup lưu secret công khai.

**Backup chưa được thử khôi phục** chỉ là một giả định về khả năng phục hồi.

## 30. Streaming, buffering và độ phức tạp khi đọc tệp

Đọc một file theo `read_bytes()` là đơn giản nhưng thường phải giữ **toàn bộ bytes trong RAM**:

```python
raw = open("events.log", "rb").read()  # Ví dụ, cần đóng file rõ trong code thật.
```

Với một file kích thước `N` byte, vùng dữ liệu được đọc có chi phí bộ nhớ **`O(N)`** theo mô hình đơn giản, chưa tính overhead parser và object. Khi file rất lớn, đây có thể là nút thắt nghiêm trọng.

### Streaming theo khối

```python
from pathlib import Path


def count_bytes(path: Path, block_size: int = 64 * 1024) -> int:
    if block_size <= 0:
        raise ValueError("block_size phải dương")
    total = 0
    with path.open("rb") as handle:
        while True:
            block = handle.read(block_size)
            if not block:
                return total
            total += len(block)
```

Hàm chỉ cần giữ **một buffer đang xử lý**, nên bộ nhớ ứng dụng cho khối là khoảng `O(B)` với `B` là `block_size`, không phụ thuộc trực tiếp tổng kích thước file. Chi phí thời gian vẫn phải duyệt mọi byte, ít nhất `Ω(N)` trong mô hình đọc hết.

### Kích thước block tạo đánh đổi

Nếu block rất nhỏ, ví dụ 1 byte:

- Số lần gọi API rất lớn.
- Overhead vòng lặp/hàm có thể chi phối.

Nếu block rất lớn:

- Giảm overhead gọi nhưng tăng RAM tạm.
- Có thể giảm tính linh hoạt trong pipeline hoặc gây latency đỉnh.

Block 64 KiB hoặc 1 MiB thường là **điểm khởi đầu để đo**, không phải kích thước tối ưu chung.

### Buffered I/O có thể làm thay số system call

Một lời gọi `read(100)` ở tầng Python không nhất thiết tạo đúng một syscall `read(100)`. Lớp `BufferedReader` có thể đọc trước một khối lớn rồi trả dữ liệu từ buffer cho các lần gọi sau.

### Thời gian CPU và I/O tách biệt

Một chương trình parse CSV 10 GB có thể bị chi phối bởi:

- Thiết bị lưu trữ/page cache.
- Decode UTF-8 và xử lý dấu nháy.
- Cấp phát một số lượng rất lớn object chuỗi.
- Validation hoặc chuyển đổi kiểu.
- Ghi sang định dạng đầu ra.

Cần đo **wall-clock time, CPU time, RAM đỉnh, bytes đọc/ghi, số record và throughput thực**, thay vì chỉ đếm độ dài code.

### Khi cần truy cập ngẫu nhiên

Tệp text biến độ dài như CSV/JSON/UTF-8 thường không hỗ trợ suy ra “record thứ một triệu ở byte offset nào” chỉ bằng `index * record_size`. Một số file binary có **record kích thước cố định** hoặc **offset index** có thể hỗ trợ seek trực tiếp hơn, nhưng còn phải xử lý header, alignment và tính nhất quán.

## 31. Nén, kiểm tra toàn vẹn, mã hóa và chữ ký

Một tệp có thể được lưu/transmit qua nhiều lớp biến đổi:

```text
Dữ liệu logic
  -> Serialize theo schema (ví dụ JSON UTF-8)
  -> Compress (ví dụ gzip) nếu có ích
  -> Encrypt (nếu bảo vệ bí mật)
  -> Ghi xuống tệp / gửi mạng
```

Khi đọc, hệ thống phải **đảo chiều các bước** bằng công cụ/thông tin thích hợp. Thứ tự cụ thể và metadata cần được định nghĩa bởi một **định dạng container/giao thức rõ ràng**, không chỉ truyền chuỗi bytes không nói rõ đã mã hóa thế nào.

### Compression

Nén giảm kích thước khi dữ liệu có mẫu lặp/phân bố phù hợp. Tệp văn bản log có thể nén rất tốt; ảnh JPEG đã nén hoặc dữ liệu ngẫu nhiên có thể khó giảm thêm.

Ví dụ:

```python
import gzip
from pathlib import Path

text = ("log event\n" * 1000).encode("utf-8")
compressed = gzip.compress(text)
Path("events.gz").write_bytes(compressed)

restored = gzip.decompress(Path("events.gz").read_bytes())
assert restored == text
```

Một file gzip là **binary**, dù dữ liệu gốc là text. Nó có header, nội dung nén và metadata/checksum theo định dạng.

### Checksum và hash

Để phát hiện khác biệt ngoài ý muốn, có thể tính hash:

```python
import hashlib
from pathlib import Path


def sha256_of_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
```

Hash giúp so sánh nội dung hoặc kiểm tra tính toàn vẹn với một digest **đến từ nguồn đáng tin**. Nếu attacker có thể thay cả file lẫn checksum lưu cạnh file, chỉ so hash với checksum do cùng attacker cung cấp **không xác thực nguồn**.

### Chữ ký số và authenticated encryption

- **Chữ ký số** có thể giúp xác minh dữ liệu do bên giữ khóa ký hợp lệ phát hành theo giao thức/thuật toán phù hợp.
- **Authenticated encryption** có thể bảo vệ bí mật và tính toàn vẹn của ciphertext, khi nonce/key và quy tắc sử dụng được xử lý đúng.
- **TLS** bảo vệ kênh truyền giữa các endpoint được xác định; không tự bảo đảm file lưu ở máy nhận sẽ được phân quyền đúng.

Không nên thiết kế mã hóa bằng “XOR tự nghĩ” hoặc tự chế định dạng bảo mật mà không có tiêu chuẩn, kiểm thử và quản lý khóa.

### Nén cũng là rủi ro tài nguyên

File nén 1 MB có thể giải ra hàng GB. Phần mềm nhận không tin cậy cần **giới hạn dữ liệu đã giải nén**, không chỉ giới hạn kích thước file đầu vào.

## 32. Chọn định dạng theo nhu cầu, không theo thói quen

Không tồn tại một định dạng tốt nhất cho **mọi loại dữ liệu**. Hãy bắt đầu từ yêu cầu thay vì hỏi định dạng nào “hiện đại nhất”.

### Ma trận lựa chọn

| Bài toán | Lựa chọn thường phù hợp để đánh giá | Câu hỏi phải xác nhận |
| --- | --- | --- |
| Ghi chú người dùng dễ đọc | UTF-8 text/Markdown | Encoding, line ending, concurrency |
| Cấu hình ứng dụng | JSON, TOML, YAML hoặc định dạng nền tảng | Comments, schema, secret, atomic update |
| Xuất bảng cho công cụ spreadsheet | CSV/TSV hoặc XLSX | Dialect, Unicode, kiểu ô, formula injection |
| API request/response phổ biến | JSON UTF-8 | Validation, số lớn, null, version |
| Log có nhiều sự kiện append/stream | NDJSON, record binary, event store | Partial record, rotation, retention, ordering |
| RPC nhiều ngôn ngữ | Protobuf/Avro/CBOR/JSON | Schema, version, công cụ sinh mã, kích thước |
| Cảm biến dùng băng thông/CPU hạn chế | Fixed binary schema, CBOR, Protobuf | Dải giá trị, endian, schema ID, năng lượng |
| Truy vấn phân tích vài cột trên tập lớn | Parquet hoặc định dạng cột | Projection, compression, schema, transaction layer |
| Hình ảnh/âm thanh/video | Chuẩn media binary phù hợp | Codec, metadata, kích thước, quyền/phát |
| Dữ liệu quan hệ nhiều người sửa | Database có transaction | Consistency, index, backup, quyền truy cập |

### Sáu chiều so sánh

1. **Khả năng đọc/sửa bằng mắt:** text thường dễ hơn binary.
2. **Kích thước và tốc độ:** phụ thuộc payload/schema/nén/implementation.
3. **Khả năng mở rộng phiên bản:** có hay không schema/field ID/version strategy.
4. **Mô hình truy cập:** đọc toàn bộ, stream, append, random access, scan cột.
5. **Tính tương thích hệ sinh thái:** công cụ/khách hàng hiện có đọc được không?
6. **Tính đúng và bảo mật:** parser, validation, giới hạn, giao dịch, quyền, durability.

### Khi nào JSON không đủ?

Một file JSON rất lớn cần được **cập nhật một field nhỏ** có thể buộc đọc/parse/serialize toàn file, tùy cấu trúc. Nếu hệ thống cần nhiều writer, tìm kiếm theo key, transaction và kiểm soát phiên bản, việc chuyển sang **database** có thể phù hợp hơn thay vì cố phát triển một “database mini” trong một file JSON.

### Khi nào binary không phải lựa chọn tốt?

Nếu yêu cầu chính là **người vận hành có thể mở và sửa cấu hình bằng editor**, tiết kiệm vài trăm byte bằng binary có thể không đáng so với công cụ debug và rủi ro migration. Lựa chọn nên dựa trên **workload và quy trình vận hành**, không chỉ tốc độ microbenchmark.

## 33. Case study 1: xuất báo cáo CSV với tên tiếng Việt

Một hệ thống bán hàng cần xuất danh sách đơn cho kế toán:

```text
Mã đơn | Tên khách | Tổng tiền (đơn vị nhỏ nhất)
OD-01  | Hà        | 32000
OD-02  | Minh, An  | 45000
```

### Yêu cầu hợp đồng

- Encoding UTF-8; phía nhận có biết xử lý BOM hay không?
- Dấu phân cách là comma, semicolon hay tab?
- Hàng đầu là header.
- Mã `OD-01` là chuỗi, không được tự đổi kiểu.
- Số tiền là integer đơn vị nhỏ nhất, không dùng float để tính tiền.
- Dữ liệu người dùng không được phép biến thành công thức spreadsheet ngoài ý muốn.
- Trường chứa dấu phẩy và newline phải được quote đúng.

### Mã xuất dữ liệu

```python
import csv
from pathlib import Path


def export_orders(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = ["order_id", "customer_name", "amount_minor"]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            amount = row["amount_minor"]
            if type(amount) is not int or amount < 0:
                raise ValueError("amount_minor phải là số nguyên không âm")
            writer.writerow({
                "order_id": str(row["order_id"]),
                "customer_name": str(row["customer_name"]),
                "amount_minor": amount,
            })
```

Đoạn mã minh họa encoding, quoting và kiểm tra số tiền. Nó **chưa xử lý CSV formula injection cho field do người dùng kiểm soát**, cũng chưa bảo đảm file được ghi nguyên tử hoặc bền sau crash.

### Xử lý formula injection đúng tầng

Đừng mặc định CSV writer tự bảo đảm ứng dụng bảng tính sẽ không thực thi công thức. Cần xác định **phần mềm spreadsheet đích**, quy tắc import, cách bảo vệ cell text và các ký tự/chuỗi có thể bị diễn giải thành công thức. Có trường hợp chọn **XLSX với kiểu cell text** sẽ dễ kiểm soát hơn; cũng cần kiểm tra các công cụ xuất khác và không tự tin rằng một ký tự escape giải quyết mọi dialect.

### Xử lý rollback khi export lỗi

Nếu xuất 1 triệu record mà record thứ 500.000 sai, file có thể đã được ghi một nửa. Để không công bố file lỗi, có thể **ghi file tạm → validate → atomic replace** theo các điều kiện của hệ điều hành. Trong một hệ thống lớn, job export thường tạo artifact riêng có trạng thái `PENDING`/`READY` thay vì ghi đè tên dùng chung ngay lập tức.

## 34. Case study 2: cập nhật JSON cấu hình không mất bản cũ

Một dịch vụ có file:

```json
{
  "schema_version": 1,
  "listen_port": 8080,
  "retry_limit": 3
}
```

Người quản trị muốn đổi `retry_limit` từ 3 lên 5. Yêu cầu:

1. Phải giữ được cấu hình cũ nếu input mới không hợp lệ.
2. Người đọc không thấy JSON đang bị ghi nửa chừng.
3. Dịch vụ không được nhận giá trị port không hợp lệ hoặc retry âm.
4. Nếu nhiều người cập nhật cùng lúc, tránh mất cập nhật.
5. Có thể kiểm tra lại phiên bản và phục hồi khi sự cố.

### Cách xử lý khái niệm

```mermaid
flowchart TD
    A["Đọc cấu hình hiện hành + version"] --> B["Tạo bản cấu hình dự kiến"]
    B --> C{"Validate schema và nghiệp vụ"}
    C -- "Sai" --> D["Từ chối, giữ nguyên cấu hình cũ"]
    C -- "Đúng" --> E["Kiểm tra quyền/version với cơ chế đồng bộ"]
    E --> F["Viết tệp tạm cùng filesystem"]
    F --> G["Flush/fsync theo độ bền yêu cầu"]
    G --> H["Atomic replace và sync directory khi phù hợp"]
    H --> I["Thông báo/reload có kiểm soát"]
```

### Ví dụ validation đơn giản

```python
def validate_config(value):
    if not isinstance(value, dict):
        raise ValueError("Config phải là object")
    if value.get("schema_version") != 1:
        raise ValueError("Phiên bản không hỗ trợ")
    port = value.get("listen_port")
    retry = value.get("retry_limit")
    if type(port) is not int or not (1 <= port <= 65535):
        raise ValueError("Port ngoài miền hợp lệ")
    if type(retry) is not int or not (0 <= retry <= 20):
        raise ValueError("retry_limit ngoài miền hợp lệ")
    return value
```

Trong Python, `bool` là subclass của `int`. Dùng `type(port) is int` ở ví dụ này tránh vô tình chấp nhận `True` làm port 1. Một schema thật còn nên kiểm tra **field thừa, kiểu thiếu, quyền và các phụ thuộc**.

### Điểm khó: concurrent writers

Hai quản trị viên cùng đọc version 1, mỗi người sửa một field khác nhau, rồi cùng replace file. Nếu không có khóa/kiểm tra version gắn với write, **bản ghi sau có thể ghi đè thay đổi của bản trước** dù hai lần replace đều nguyên tử.

Muốn bảo đảm cập nhật hợp nhất, cần **giao thức đồng bộ/tài nguyên sở hữu chung**. Nếu cấu hình được nhiều thành phần sửa liên tục, lưu trạng thái trong database/config store có transaction và watch/version có thể phù hợp hơn.

## 35. Case study 3: từ bản ghi sensor nhị phân tới phân tích dữ liệu

Một hệ thống IoT có hàng nghìn cảm biến, mỗi cảm biến gửi giá trị nhiệt độ theo chu kỳ. Ta muốn lưu dữ liệu ban đầu nhỏ gọn, giải mã được qua nhiều phiên bản, rồi phân tích lịch sử theo thời gian.

### Yêu cầu của hệ thống

- Payload mỗi bản ghi phải có kích thước rõ.
- Tránh nhầm nhiệt độ `milli °C` với `°C`.
- Có định danh sensor và thời điểm đo.
- Không mất thông tin khi dữ liệu đến trễ/nhận trùng.
- Có thể lưu hàng triệu record rồi truy vấn một vài cột hiệu quả.
- Cần một cách phát hiện record bị cắt cụt hoặc sai format.

### Thiết kế record on-wire

Ví dụ một message binary có:

```text
Magic/version | sensor_id | timestamp_ms | temp_milli_c | quality
```

Hợp đồng phải nêu:

1. Độ dài từng trường và signedness.
2. **Byte order**.
3. Timezone và **epoch** của `timestamp_ms`, ví dụ milliseconds kể từ Unix epoch UTC.
4. Dải giá trị của nhiệt độ và ý nghĩa `quality`.
5. Quy tắc thứ tự, duplicate và message version.

### Đừng dựa vào thứ tự gói để nhận biết thời gian đo

Mạng có thể delay hoặc reorder packet. Nếu server dùng “thời điểm nhận” làm thời điểm sensor đo, dữ liệu có thể sai khi mất kết nối rồi gửi bù.

Một bản ghi có thể lưu cả:

- `measured_at` — thời điểm **thiết bị đo** theo nguồn đồng hồ đã chọn.
- `received_at` — thời điểm **server nhận**.
- `sequence` — số thứ tự per device dùng để kiểm tra thiếu/trùng theo giao thức.

Các trường này có ngữ nghĩa khác nhau; đồng hồ sensor có thể lệch, nên cần chính sách hiệu chỉnh và dữ liệu chất lượng.

### Chuyển sang kho phân tích

Luồng xử lý khái niệm:

```mermaid
flowchart LR
    S["Sensor bytes"] --> G["Gateway: kiểm tra header/version"]
    G --> V["Decode + validate + deduplicate"]
    V --> L["Log/message store có durability"]
    L --> P["Batch/stream transform"]
    P --> C["Parquet/columnar partitions"]
    C --> Q["Query: time range, sensor_id, aggregation"]
```

Ở khâu truyền/tiếp nhận có thể dùng định dạng binary để giảm overhead. Ở kho phân tích, Parquet có thể giúp lọc cột và nén. **Hai nơi không buộc phải dùng cùng định dạng**; việc chuyển định dạng phải giữ hợp đồng schema và tính toàn vẹn.

### Bảo đảm xử lý và chống trùng

Nếu gateway retry khi không nhận ACK, server có thể thấy cùng record hai lần. Một khóa logic như `(sensor_id, sequence)` có thể hỗ trợ deduplication trong một khoảng/vòng đời định danh xác định. Không nên mặc định `sequence` tăng vô hạn: có thể wrap hoặc reset sau restart; giao thức cần quy định.

### Khi nào dùng CSV thay binary?

Nếu chỉ có vài cảm biến và kỹ thuật viên cần mở nội dung trực tiếp bằng spreadsheet, CSV có thể đơn giản hơn. Nếu có hàng triệu record/giây và băng thông/CPU nhạy cảm, cần benchmark định dạng compact và pipeline. **Tải thực tế**, không phải nhãn “nhị phân”, quyết định.

## 36. Những nhầm lẫn thường gặp

### “Tệp text không chứa binary”

Sai. Trên filesystem, **mọi file thường đều là bytes**. “Text” nghĩa là bytes được diễn giải thành ký tự theo encoding và định dạng đã chọn.

### “Đổi `.bin` thành `.txt` sẽ biến file thành text”

Không. Đuôi không thay nội dung. Cần **chuyển đổi/encode** theo định dạng mong muốn.

### “Chương trình biết encoding chỉ từ bytes”

Không có cách tổng quát luôn đúng. Một số encoding có BOM hoặc signature; UTF-8 có tính chất phát hiện byte không hợp lệ, nhưng nhiều đoạn bytes có thể được hiểu theo nhiều bảng mã. Cần **hợp đồng/metadata đáng tin**.

### “`len(text)` luôn bằng số byte trên đĩa”

Không. Một Unicode code point có thể chiếm nhiều byte UTF-8; một grapheme cũng có thể chứa nhiều code point.

### “UTF-8 đọc được ASCII thì mọi text legacy đều là UTF-8”

Không. Nhiều encoding cũ có byte không hợp lệ theo UTF-8 hoặc được giải mã sai dù không ném exception.

### “Cứ dùng `errors='ignore'` là sửa được file hỏng”

Không. Chính sách này có thể xóa dữ liệu không báo, phá ID, chuỗi kiểm tra và văn bản quan trọng.

### “BOM luôn bắt buộc với UTF-8”

Không. UTF-8 không cần BOM để quy định byte order. Một số công cụ thêm BOM theo convention; parser cần chính sách rõ.

### “Newline chỉ có `\n`”

Không. CRLF/CR còn xuất hiện. Text mode có thể chuẩn hóa newline, nhưng binary mode giữ byte thô.

### “Mỗi dòng vật lý trong CSV là một record”

Không luôn đúng. Field CSV trong dấu nháy có thể chứa newline và làm record trải qua nhiều dòng vật lý.

### “`split(',')` là đủ để parse CSV”

Không. Dấu phân cách có thể nằm trong trường được quote; có escape, dialect và newline riêng.

### “CSV giữ kiểu số, ngày giờ và null chính xác mặc định”

Không. Ô CSV là văn bản theo dialect; ứng dụng import phải áp schema. Mã `00123` có thể cần được giữ như chuỗi.

### “CSV writer tự ngăn công thức độc hại”

Không. Writer xử lý cấu trúc CSV, không bảo đảm phần mềm bảng tính không diễn giải giá trị đầu ô thành công thức.

### “JSON có thể tự biểu diễn mọi kiểu object của ngôn ngữ”

Không. JSON có tập kiểu nhỏ và không có kiểu ngày giờ/bytes/tuple/function native; phải quy định mapping.

### “Một JSON document chỉ cần parse được là dữ liệu hợp lệ”

Không. Còn schema, ràng buộc nghiệp vụ, phân quyền và tính nhất quán.

### “JSON number lớn luôn an toàn giữa Python và JavaScript”

Không. JavaScript `Number` không biểu diễn chính xác mọi số nguyên ngoài phạm vi safe integer.

### “JSON cho phép comment và NaN theo chuẩn”

Không. JSON chuẩn không có comment, `NaN` hay `Infinity`. Một số parser/serializer có extension nhưng phải thống nhất dialect.

### “Hai key trùng trong JSON luôn tạo lỗi”

Không. Parser có thể giữ key cuối hoặc xử lý khác. Với đầu vào nhạy cảm cần chính sách phát hiện/tránh ambiguity.

### “Object có key theo thứ tự nào cũng luôn serialize thành cùng bytes”

Không. Whitespace, escape, thứ tự key và định dạng number có thể khác. Hash/chữ ký trên JSON cần chuẩn hóa hoặc thỏa thuận byte chính xác.

### “Số nguyên binary tự biết signedness và endianness”

Không. `FF FE` là hai byte; phải có schema/byte order mới giải mã đúng.

### “Cứ dump raw C struct xuống file sẽ portable”

Không. Padding, alignment, ABI, compiler và endian làm layout native không phải hợp đồng bền vững liên nền tảng.

### “Magic bytes chứng minh file không bị giả mạo”

Không. Magic hỗ trợ nhận dạng định dạng, không có tính xác thực mật mã.

### “Binary luôn nhanh và nhỏ hơn text”

Không phải trong mọi workload. JSON gzip có thể nhỏ hơn một định dạng binary không nén; parser/performance phụ thuộc thư viện, dữ liệu và phần cứng.

### “Parquet là một database giao dịch”

Không. Parquet là định dạng file theo cột; tính giao dịch/quản lý phiên bản multi-writer cần thêm tầng hệ thống phù hợp.

### “Schema thay đổi field name nhưng giữ kiểu thì không ảnh hưởng”

Không. Reader cũ có thể không tìm thấy field, hoặc ngữ nghĩa/đơn vị đã đổi.

### “Serialize object thành file nghĩa là mọi thứ được phục hồi”

Không. Connection, lock, OS descriptor, thread, aliasing và tài nguyên ngoài process có vòng đời riêng.

### “`pickle` an toàn vì file nằm trên đĩa”

Không. Nguồn file có thể bị thay, và unpickle đầu vào không tin cậy có thể thực thi hành vi nguy hiểm.

### “File nén nhỏ nên giải nén không thể tốn nhiều RAM”

Không. Compression ratio có thể rất lớn; cần giới hạn **kích thước đã giải nén**.

### “`write`, `flush` và `fsync` giống nhau”

Không. Chúng phục vụ các tầng/bảo đảm khác nhau. Bất kể vậy, `fsync` một file không biến nhiều file thành một transaction.

### “`os.replace` tự chống mất cập nhật giữa nhiều writer”

Không. Atomic replace giúp tránh công bố file đang viết dở trong điều kiện thích hợp, nhưng hai writer vẫn có thể dựa trên cùng bản cũ và ghi đè nhau.

### “File có checksum đúng nghĩa là đúng nghiệp vụ”

Không. Dữ liệu hoàn toàn hợp lệ về bytes có thể chứa giá âm, sai tenant hoặc bản cập nhật bị mất.

### “Có file trên đĩa nghĩa là đã có backup”

Không. Backup cần một bản có thể khôi phục với retention, integrity, quyền và restore test.

### “Path đúng thì file chắc chắn mở được”

Không. Quyền truy cập, working directory, symlink, mount và policy OS ảnh hưởng kết quả.

### “File đã đóng nghĩa là mất điện không thể mất dữ liệu”

Không có bảo đảm chung như vậy. Cần hiểu cache, sync, filesystem/device và quy trình ghi đã thiết kế.

### “Một tệp JSON có thể thay database cho mọi workload”

Không. Khi có nhiều writer, truy vấn, transaction và isolation, một database có thể là lựa chọn đúng hơn.

## 37. Bài tập thực hành

Với các bài tính toán, hãy ghi rõ **đơn vị, encoding, phiên bản và những giả định**. Với bài thiết kế, xác định mức bảo đảm thực sự cần: dễ đọc, đúng bytes, nhất quán, ghi bền, bảo mật hay hỗ trợ concurrency. Nên làm trước khi xem phần đáp án.

**Bài 1 — Byte và ký tự.** Một file chứa UTF-8 của chuỗi `"Aộ"`. Độ dài `str` Python và độ dài bytes UTF-8 có nhất thiết bằng nhau không? Giải thích.

**Bài 2 — Hex.** Chuỗi bytes `b"ABC\n"` có biểu diễn hexadecimal là gì? Ký tự xuống dòng chiếm byte nào trong UTF-8?

**Bài 3 — Text/binary.** Vì sao gọi tệp PNG là binary còn tệp JSON là text khi cả hai được lưu thành byte? Đuôi `.txt` có làm PNG trở thành text không?

**Bài 4 — Encoding.** Một file có byte đầu `FF` được đọc bằng UTF-8 strict và báo lỗi. Có thể kết luận file hỏng không? Nêu hai khả năng khác.

**Bài 5 — UTF-8 BOM.** Byte đầu `EF BB BF` có thể là gì khi một tệp được dự kiến là UTF-8? Trong Python, encoding nào giúp xử lý BOM ở đầu khi decode?

**Bài 6 — Newline.** Phân biệt LF và CRLF theo hexadecimal. Vì sao đọc file ở text mode có thể không giữ byte newline gốc?

**Bài 7 — Working directory.** Chương trình chạy được từ IDE khi đọc `data/config.json` nhưng lỗi dưới service manager. Một giả thuyết về đường dẫn là gì?

**Bài 8 — File mode.** Tại sao `open("important.txt", "w")` có thể làm mất dữ liệu dù chưa gọi `write`? Mode nào dùng để đọc bytes?

**Bài 9 — Streaming.** So sánh RAM đỉnh của `Path.read_bytes()` và đọc file 10 GB theo khối 64 KiB. Có thể tuyên bố bộ nhớ streaming đúng 64 KiB không?

**Bài 10 — Byte order.** Hai byte `01 00` được đọc như uint16 little-endian và big-endian. Kết quả mỗi cách?

**Bài 11 — Signedness.** Hai byte `FF FE` được đọc như signed 16-bit big-endian và unsigned 16-bit big-endian. Kết quả?

**Bài 12 — Struct layout.** Một record có uint16, int32 và uint8 theo thứ tự, không padding. Record dài bao nhiêu byte? Vì sao không dump nguyên native C struct?

**Bài 13 — Header binary.** Header 10 byte + mỗi record 7 byte. File chứa 250 record hợp lệ có kích thước tổng lý tưởng bao nhiêu byte?

**Bài 14 — Truncated binary.** Header khai có 20 record, nhưng file chỉ có 10 + 19×7 byte. Parser nên làm gì thay vì đọc quá giới hạn?

**Bài 15 — Serialization.** Một object có file handle và một list dữ liệu. Muốn gửi qua mạng, nên serialize phần nào, và vì sao không truyền raw descriptor?

**Bài 16 — JSON types.** JSON tiêu chuẩn có hỗ trợ `NaN`, comment và kiểu timestamp riêng không? Nếu không, cần làm gì?

**Bài 17 — JSON số lớn.** Vì sao JSON number `9007199254740993` có thể nguy hiểm khi consumer dùng JavaScript Number? Một cách biểu diễn ID an toàn hơn?

**Bài 18 — `null` và thiếu field.** Hai JSON `{"nickname":null}` và `{}` có thể khác nhau như thế nào trong một API PATCH?

**Bài 19 — Duplicate keys.** Nếu input là `{"role":"user","role":"admin"}`, có nên giả định mọi parser xử lý giống nhau không? Nêu một policy an toàn.

**Bài 20 — CSV quoting.** Tên khách `"Minh, An"` và ghi chú có newline được xuất CSV. Vì sao `split(",")` và đếm dòng vật lý không phải parser phù hợp?

**Bài 21 — CSV type.** Mã hàng `00123` được đọc vào spreadsheet và thành `123`. Đây là sai sót gì? Cách ngăn?

**Bài 22 — CSV formula.** Giá trị do người dùng nhập bắt đầu `=1+1`. Vì sao cần kiểm soát khi xuất CSV cho spreadsheet dù CSV writer tạo file đúng cú pháp?

**Bài 23 — XML.** Một XML parser đọc thành công `<quantity>zero</quantity>`. Có thể khẳng định dữ liệu nghiệp vụ hợp lệ không? Nêu rủi ro đặc thù khi parser xử lý external entities không kiểm soát.

**Bài 24 — YAML.** Vì sao không dùng YAML loader có thể khôi phục object tùy ý trên input không tin cậy? Safe loader có làm dữ liệu tự hợp lệ về nghiệp vụ không?

**Bài 25 — NDJSON.** File có ba dòng JSON hợp lệ và một dòng cuối bị cắt cụt do crash. Người đọc nên chọn chính sách gì?

**Bài 26 — Binary exchange.** Nêu một lý do chọn Protobuf, một lý do chọn CBOR và một trường hợp dùng JSON vẫn hợp lý hơn. Có định dạng nào mặc định luôn nhanh/nhỏ nhất không?

**Bài 27 — Parquet.** Kho có 100 triệu record với 40 cột nhưng query thường chỉ đọc 2 cột. Vì sao định dạng columnar có thể có lợi? Nó có tự tạo giao dịch multi-writer không?

**Bài 28 — Schema.** JSON `{"temperature":23.5}` được hai hệ thống hiểu lần lượt bằng °C và °F. Parse có lỗi không? Hợp đồng còn thiếu điều gì?

**Bài 29 — Schema evolution.** Writer mới thêm field `quality` nhưng reader cũ từ chối tất cả field không biết. Đây có phải thay đổi forward-compatible theo reader ấy không? Cách nâng cấp?

**Bài 30 — Pickle.** Vì sao không thể coi `pickle.load` trên file tải từ Internet là một thao tác parse dữ liệu vô hại? Nêu định dạng/thiết kế thay thế khi chỉ cần DTO.

**Bài 31 — Compression bomb.** Archive nén 2 MB nhưng khi giải nén có thể nở thành 10 GB. Giới hạn đầu vào 5 MB đã đủ bảo vệ RAM chưa?

**Bài 32 — Hash.** Bạn tải file và checksum SHA-256 từ cùng một website không tin cậy. Việc hash trùng có tự chứng minh nhà phát hành chính thức không? Vì sao?

**Bài 33 — `flush`/`fsync`.** Một ứng dụng gọi `file.flush()` xong rồi mất điện. Có thể cam kết dữ liệu bền không? Cần hiểu các tầng cache và thao tác nào nữa?

**Bài 34 — Atomic replace.** Vì sao ghi file tạm rồi `os.replace` thường an toàn hơn truncate file đích trực tiếp? Nó có tự giải quyết mọi lỗi mất điện và hai writer đồng thời không?

**Bài 35 — Lost update.** Hai process cùng đọc `counter=10`, mỗi process tăng rồi ghi qua atomic replace. Kết quả cuối có thể là bao nhiêu? Nêu giải pháp đồng bộ.

**Bài 36 — Backup.** File JSON đã được ghi bền nhưng chứa cấu hình sai khiến dịch vụ không khởi động được. Vì sao `fsync` không giải quyết được việc phục hồi? Cần thêm gì?

**Bài 37 — Lựa chọn định dạng.** Chọn định dạng đáng cân nhắc cho ba tình huống: cấu hình người vận hành sửa tay; xuất bảng cho kế toán; quét vài cột của bảng sự kiện lớn.

**Bài 38 — Biểu diễn ID.** Người dùng có mã `000017`. Tại sao không lưu thành số nguyên nếu cần bảo toàn chính xác? Quy tắc schema nào cần ghi?

**Bài 39 — Case study CSV.** Một export đang ghi record thứ 500.000 thì gặp lỗi validation. Làm sao tránh công bố file `export.csv` bị ghi nửa chừng?

**Bài 40 — Case study cấu hình.** Hai quản trị viên đổi hai field khác nhau từ cùng phiên bản config. Dùng atomic replace nhưng không có khóa/version check. Kết quả có thể sai thế nào?

**Bài 41 — Case study sensor.** Message cảm biến có `sensor_id`, `sequence`, `measured_at` và `received_at`. Vì sao cần phân biệt hai timestamp và sequence?

**Bài 42 — Tính đúng end-to-end.** Một tệp truyền qua HTTPS đã được nhận đầy đủ, checksum đúng, lưu xuống đĩa. Vì sao ứng dụng vẫn cần schema, kiểm tra quyền và logic nghiệp vụ?

## 38. Đáp án và giải thích bài tập

### Bài 1 — Byte khác ký tự

Không nhất thiết bằng nhau. Chuỗi `"Aộ"` có `2` Unicode code point theo `len` Python; `A` là 1 byte UTF-8 và `ộ` trong ví dụ là 3 byte UTF-8 nên tổng là **4 byte**. Đếm ký tự hiển thị còn có thể khác số code point đối với grapheme phức hợp.

### Bài 2 — Hexadecimal

`b"ABC\n"` được biểu diễn `41 42 43 0A` theo hex, hoặc chuỗi `4142430a`. Newline LF là byte `0A`. Nếu file dùng CRLF, nó sẽ chứa `0D 0A` thay vì một LF đơn.

### Bài 3 — Text và binary

JSON thường dùng bytes được **giải mã thành Unicode text** rồi parse cấu trúc; PNG có định dạng binary với chunk/metadata/dữ liệu ảnh theo quy tắc riêng. Đổi extension **không thay bytes**, nên không chuyển đổi định dạng.

### Bài 4 — UTF-8 decode lỗi

Không thể kết luận file hỏng. Nó có thể:

- Là **file binary** không có nghĩa là UTF-8.
- Là file text trong **encoding khác**, chẳng hạn một bảng mã legacy.
- Thực sự là UTF-8 bị cắt/hỏng.

Cần xác định nguồn, hợp đồng encoding hoặc giữ bytes để điều tra trước khi sửa.

### Bài 5 — BOM

`EF BB BF` ở đầu có thể là **UTF-8 BOM**. Trong Python, `decode("utf-8-sig")` hoặc mở file với `encoding="utf-8-sig"` có thể xử lý BOM ở đầu theo quy tắc. Không xóa byte đầu nếu file không được xác định là text UTF-8 có BOM.

### Bài 6 — LF/CRLF

LF là byte `0A`; CRLF là `0D 0A` theo ASCII/UTF-8. Text mode có thể chuẩn hóa hoặc chuyển đổi newline; muốn kiểm tra bytes chính xác thì mở `rb`.

### Bài 7 — Relative path

Đường `data/config.json` được giải quyết theo **current working directory** của process. IDE và service manager có thể chạy từ thư mục khác, dẫn đến tìm file khác hoặc không thấy file. Nên cấu hình đường dẫn rõ hoặc xác định relative path theo root ứng dụng đã định nghĩa.

### Bài 8 — Mode `w`

`w` tạo mới hoặc truncate file đích lúc mở, nên có thể làm mất nội dung trước khi `write`. Muốn đọc bytes của file đã tồn tại dùng `rb`. Muốn ghi mà không ghi đè tên hiện có có thể dùng `x` theo mục đích thích hợp.

### Bài 9 — Streaming

`read_bytes()` thường cần vùng bytes tỷ lệ kích thước file (**`O(N)`**). Streaming theo khối có buffer tỷ lệ `B`, trong ví dụ là 64 KiB; nhưng không thể tuyên bố **chính xác 64 KiB RAM tổng**, vì còn object Python, runtime buffer, OS page cache, parser và biến tạm.

### Bài 10 — Endianness

Với `01 00`:

- **Little-endian uint16:** `0x0001 = 1`.
- **Big-endian uint16:** `0x0100 = 256`.

Cùng bytes có thể mang giá trị khác; định dạng phải quy định byte order.

### Bài 11 — Signedness

Với `FF FE` theo big-endian:

- **signed int16 two's complement:** `-2`.
- **unsigned uint16:** `65534`.

Parser cần biết rõ signedness và width.

### Bài 12 — Kích thước record

`uint16` 2 byte + `int32` 4 byte + `uint8` 1 byte = **7 byte** nếu không padding. Native C struct có thể có padding/alignment và layout phụ thuộc ABI/compiler, không nên dùng làm wire format mặc định.

### Bài 13 — File binary có header

\[
S=10+250\times7=10+1750=\boxed{1760\ \mathrm{byte}}.
\]

Đây là kích thước đúng theo định dạng minh họa, không tính trailing metadata.

### Bài 14 — File bị cắt cụt

Header yêu cầu `10+20×7=150` byte nhưng file chỉ có `10+19×7=143` byte. Parser phải **từ chối/ghi nhận truncated input** hoặc theo quy tắc khôi phục được định nghĩa, không đọc vượt vùng dữ liệu, không tự coi record cuối đã đủ.

### Bài 15 — Serialization DTO

Serialize **dữ liệu nghiệp vụ** cần chuyển, ví dụ list và các field được phép. File handle là tài nguyên OS với **danh tính, quyền và vòng đời của process**, nên raw descriptor integer không phải một tham chiếu có ý nghĩa chung giữa máy/process; giao thức cần chuyển nội dung hoặc dùng cơ chế handle passing thích hợp khi yêu cầu.

### Bài 16 — Những kiểu không có trong JSON

JSON tiêu chuẩn **không có NaN, comment hoặc timestamp native**. Cần:

- Từ chối/chuyển đổi NaN theo chính sách.
- Dùng JSON hợp lệ hoặc quy định dialect có comment rõ.
- Biểu diễn timestamp bằng string/number có định nghĩa timezone, đơn vị và schema.

### Bài 17 — Số nguyên lớn

JavaScript `Number` không biểu diễn chính xác mọi số nguyên ngoài vùng safe integer (đến `2^53 - 1` theo độ lớn). Dùng **JSON string cho ID lớn** với schema rõ, hoặc giao thức/kiểu số chính xác có quy tắc liên ngôn ngữ.

### Bài 18 — Null và missing

Tùy hợp đồng PATCH, `null` có thể nghĩa **xóa/reset nickname**, còn field vắng mặt nghĩa **không đổi**. Các hệ thống khác có thể quy định khác. Phải mô tả rõ vì việc tự đồng nhất hai dạng có thể xóa dữ liệu ngoài ý muốn.

### Bài 19 — Duplicate keys

Không. Parser có thể giữ giá trị đầu/cuối hoặc xử lý khác. Với input nhạy cảm, nên **từ chối duplicate keys**, có schema rõ và bảo đảm mọi thành phần proxy/validator/ứng dụng diễn giải nhất quán.

### Bài 20 — CSV quoting

Trường `"Minh, An"` có dấu phẩy thuộc **nội dung trường**, không phải dấu chia cột. Ghi chú có newline có thể trải qua nhiều dòng vật lý nhưng vẫn là **một record CSV**. Phải dùng parser biết quoting/escaping/dialect.

### Bài 21 — Bảo toàn mã hàng

Đây là lỗi **tự suy kiểu khi import**, làm mất leading zeros. Mã hàng nên được lưu/nhập như **string**, khai báo schema và cấu hình công cụ nhận để không chuyển thành số.

### Bài 22 — CSV formula injection

Một ứng dụng bảng tính có thể coi ô bắt đầu `=` như công thức, dù CSV hợp lệ. Cần **chính sách xử lý dữ liệu untrusted cho phần mềm nhận**, quy tắc import text hoặc chọn định dạng như XLSX có cell type phù hợp, không mặc định csv.writer tự ngăn.

### Bài 23 — XML

XML parser có thể chấp nhận element text `zero` hợp lệ về cú pháp, nhưng **không thỏa schema số lượng nguyên dương**. Với XML không tin cậy, xử lý external entities/DTD hoặc tài nguyên ngoài không phù hợp có thể dẫn tới **XXE, truy cập dữ liệu ngoài ý muốn hoặc cạn tài nguyên**.

### Bài 24 — YAML loader

Một unsafe loader có thể hỗ trợ **dựng object hoặc hành vi vượt việc parse dữ liệu cơ bản** khi nhận tags/cấu trúc từ input. Dùng loader an toàn phù hợp giúp giới hạn một lớp rủi ro, nhưng **không thay validation schema, giới hạn kích thước và quyền nghiệp vụ**.

### Bài 25 — NDJSON và record cuối

Cần chọn policy rõ: **từ chối toàn bộ file**, ghi nhận lỗi và yêu cầu khôi phục, hoặc **chỉ bỏ record cuối bị cắt** trong một thủ tục phục hồi có kiểm chứng vị trí commit/offset. Không được im lặng bỏ bất kỳ dòng lỗi nào nếu đó có thể là giao dịch quan trọng.

### Bài 26 — Chọn format

- **Protobuf:** hữu ích khi RPC đa ngôn ngữ cần schema/field numbers và quản lý tiến hóa message.
- **CBOR:** phù hợp khi muốn dữ liệu cấu trúc binary nhỏ gọn với các kiểu cơ bản/khả năng mở rộng trong một giao thức như IoT.
- **JSON:** dễ đọc và có công cụ phổ biến khi payload vừa phải hoặc người phát triển cần debug thủ công.

Không có định dạng nào đảm bảo nhanh/nhỏ nhất với mọi dữ liệu và thư viện.

### Bài 27 — Columnar

Định dạng theo cột có thể **chỉ đọc 2 cột cần thiết**, tận dụng nén/encoding và metadata thay vì parse tất cả 40 cột trên mọi record. Parquet **không tự là database transaction**; concurrent write/commit cần một tầng metadata/transaction hoặc quy trình quản lý file phù hợp.

### Bài 28 — Đơn vị đo

JSON hoàn toàn có thể parse thành công, nhưng hai bên **khác ngữ nghĩa** và có thể tính sai. Schema cần nêu **đơn vị rõ ràng** (ví dụ `temperature_c`) hoặc field `unit`, miền giá trị và quy tắc chuyển đổi.

### Bài 29 — Tương thích phiên bản

**Không** tương thích với reader cũ đã được mô tả: nó từ chối field lạ. Có thể nâng reader cũ để chấp nhận/ignore field tùy chọn, triển khai consumer trước producer hoặc version endpoint/schema và migration theo chính sách.

### Bài 30 — Pickle

`pickle.load` trên input không tin cậy có thể dẫn tới thực thi hành vi nguy hiểm khi khôi phục object theo cơ chế Python. Với DTO, ưu tiên **JSON/CBOR/Protobuf** hoặc định dạng dữ liệu có parser và schema thích hợp, kết hợp validation/giới hạn.

### Bài 31 — Decompression bomb

**Không đủ.** File đầu vào 2 MB nhỏ hơn giới hạn 5 MB nhưng giải ra 10 GB. Cần giới hạn **bytes sau giải nén**, số file/entry, nesting, CPU/thời gian, dung lượng đĩa và bộ nhớ.

### Bài 32 — Hash và nguồn tin cậy

Không. Nếu attacker kiểm soát cả file và checksum, họ có thể cung cấp **hash của file đã thay**. Hash đối chiếu giúp xác nhận bytes nhất quán với digest **được tin cậy**, còn xác thực nhà phát hành có thể cần chữ ký số, metadata/kênh phân phối xác thực hoặc quy trình tin cậy thích hợp.

### Bài 33 — Flush và đồng bộ

`file.flush()` thường chỉ đẩy buffer của stream xuống tầng OS; chưa chứng minh mọi dữ liệu bền sau mất điện. Cần hiểu `os.fsync(fd)` hoặc cơ chế tương đương, chính sách metadata/directory, filesystem và thiết bị. Mỗi OS/storage có giới hạn và bảo đảm riêng.

### Bài 34 — Atomic replace

Ghi bản tạm tránh **truncate file đích trước khi nội dung mới hoàn chỉnh**; thao tác replace nguyên tử khi được hỗ trợ thường giúp reader thấy bản cũ hoặc bản mới. Nhưng còn cần **đồng bộ file/directory** cho durability và **khóa/kiểm soát version** cho concurrent writers.

### Bài 35 — Lost update

Kết quả có thể là **11** thay vì 12. Mỗi writer tạo một bản từ `counter=10` rồi người ghi sau replace bản trước. Có thể dùng lock xuyên suốt đọc–sửa–ghi, compare-and-swap/version check được thực hiện nguyên tử, hoặc database transaction phù hợp.

### Bài 36 — Backup khác fsync

`fsync` có thể lưu bền **nội dung sai**, không có khả năng quay ngược lịch sử. Cần lưu bản cấu hình trước đó, kiểm tra validation/health trước khi công bố và có **backup/version history + quy trình rollback đã thử nghiệm**.

### Bài 37 — Chọn định dạng

- Cấu hình chỉnh bằng tay: **TOML, YAML, JSON** hoặc file text có schema rõ; chọn theo nhu cầu comments, typing và toolchain.
- Xuất bảng kế toán: **CSV** với dialect/encoding/kiểu dữ liệu và chống formula injection rõ, hoặc **XLSX** nếu cần kiểu cell được kiểm soát.
- Scan vài cột trên dữ liệu lớn: **Parquet/columnar** hoặc hệ thống phân tích có tổ chức cột phù hợp.

### Bài 38 — ID có leading zeros

`000017` là **mã định danh**, không phải một đại lượng số học. Chuyển thành số nguyên `17` sẽ làm mất quy tắc hiển thị/so khớp. Nên dùng string và schema ghi rõ **độ dài, ký tự hợp lệ và việc phải giữ các số 0 đầu**.

### Bài 39 — Export lỗi giữa chừng

Không công bố trực tiếp file `export.csv` cho người dùng trong khi đang ghi. Ghi ra file **tạm có quyền hạn chế**, validate toàn bộ record, flush/sync khi cần, sau đó **atomic replace/rename** theo bảo đảm filesystem và thay trạng thái job sang `READY`. Nếu lỗi, xóa file tạm hoặc lưu log lỗi, giữ bản công bố cũ.

### Bài 40 — Hai writer cấu hình

Mỗi admin đọc một snapshot cũ, sửa một trường và replace; lần replace cuối có thể **xóa thay đổi hợp lệ của người kia** dù file không bị partial write. Cần lock hoặc version-check nguyên tử, khả năng merge theo schema, hoặc một config store có transaction.

### Bài 41 — Timestamp và sequence của sensor

`measured_at` ghi **thời điểm đo theo thiết bị**, `received_at` ghi **thời điểm server nhận**; mạng có thể trì hoãn hoặc mất kết nối. `sequence` giúp phát hiện bản ghi thiếu/trùng/thứ tự trong phạm vi được quy định, nhưng cần xử lý wrap/reset và xác thực thiết bị.

### Bài 42 — End-to-end correctness

HTTPS bảo vệ kênh theo giao thức, checksum giúp kiểm tra bytes và filesystem lưu nội dung. Nhưng một JSON đúng bytes có thể chứa `quantity=-10`, yêu cầu từ người dùng không có quyền hoặc dữ liệu của tenant khác. Cần **parse đúng, validate schema, kiểm tra quyền, tính nhất quán và logic nghiệp vụ** trước khi cho dữ liệu có hiệu lực.

**Tổng kết phần đáp án:** Lưu/truyền **đúng bytes** mới là một phần của tính đúng. Dữ liệu chỉ thật sự đáng tin để sử dụng khi người đọc biết **encoding, schema, phiên bản, nguồn, quyền, thời điểm và mức bền vững** của nó.

## 39. Checklist thực hành: trước khi lưu hoặc trao đổi dữ liệu

Một file format đáng tin cậy cần được thiết kế như **giao diện giữa những phiên chạy, process, nền tảng và phiên bản phần mềm**, không chỉ như cách “ghi bytes cho nhanh”.

### A. Biểu diễn dữ liệu

1. **Đơn vị trao đổi là gì?** Toàn bộ document, từng record, từng message hay stream byte?
2. **Dữ liệu là text hay có binary layout riêng?** Định nghĩa rõ, không chỉ dựa vào extension.
3. **Nếu là text, encoding nào?** UTF-8, BOM, newline, normalization và ký tự không hợp lệ xử lý ra sao?
4. **Nếu là binary, byte order và độ dài field nào?** Có signedness, alignment và padding được quy định không?
5. **Có magic bytes hoặc format identifier không?** Dùng để nhận diện, không nhầm với xác thực mật mã.
6. **Có trường độ dài/count không?** Parser kiểm tra overflow, truncated input và giới hạn trước cấp phát chưa?
7. **Đã phân biệt string ID và số dùng tính toán chưa?** ID có leading zeros hoặc quá giới hạn safe integer không?
8. **Ngày giờ có timezone, đơn vị và epoch không?** Một con số timestamp không đủ nếu hai bên dùng đơn vị khác.
9. **Số tiền/đơn vị đo có quy tắc chính xác không?** Không để producer và consumer tự đoán.

### B. Định dạng và schema

10. **Tại sao chọn định dạng này?** Dễ đọc, tối ưu storage, stream, schema evolution hay compatibility?
11. **Có schema chính thức không?** Tên field, kiểu, required/optional, null, giới hạn và ý nghĩa?
12. **Có xử lý unknown field/duplicate key không?** Producer và consumer có cùng chính sách?
13. **Có version và migration không?** Reader cũ, writer mới có tương thích theo trường hợp mong muốn?
14. **Có kiểm tra giá trị nghiệp vụ không?** Parse đúng cú pháp không đủ.
15. **Đã xử lý escaping/quoting chưa?** Dấu phẩy, dấu nháy và newline trong CSV/XML/JSON khác nhau.
16. **Có test liên ngôn ngữ không?** Python, JavaScript, Java/C++ có cùng hiểu số lớn và kiểu dữ liệu không?
17. **Byte phải được ký/hash có canonicalization không?** Không giả định serializer tạo cùng bytes.

### C. Đọc và ghi hiệu quả

18. **File có thể lớn tới đâu?** Tránh đọc toàn bộ nếu không cần.
19. **Streaming theo khối hoặc dòng có phù hợp không?** Kiểm soát dòng dài, record lớn và buffer.
20. **Cần truy cập tuần tự hay ngẫu nhiên?** Có fixed-size record, offset index, row/column storage không?
21. **Có nén không?** Đo kích thước, CPU nén/giải nén và giới hạn decompression.
22. **Có đo thời gian và RAM không?** Gồm wall-clock, CPU time, bytes, record/sec và RAM đỉnh.

### D. Tính bền vững và đồng thời

23. **Mode mở có phá file cũ không?** `w`/`wb` truncate; `a` không tạo transaction.
24. **Khi process chết giữa chừng, file có thể hỏng thế nào?** Header mismatch, record cắt cụt, JSON chưa đóng.
25. **Có ghi tạm và atomic replace không?** Xác nhận điều kiện cùng filesystem và quyền đích.
26. **Có flush và đồng bộ đúng mức không?** Phân biệt stream buffer, OS cache, file sync và directory sync.
27. **Có nhiều writer không?** Lock, version check hoặc database transaction có cần thiết?
28. **Dữ liệu đã công bố có thể rollback không?** Có phiên bản trước và backup/restore test?
29. **Đã tách durability khỏi tính hợp lệ chưa?** Lưu bền nội dung sai vẫn là lỗi.

### E. Bảo mật và kiểm chứng

30. **Nguồn dữ liệu có đáng tin không?** Không unpickle/unsafe YAML deserialize đầu vào lạ.
31. **Có giới hạn kích thước/độ sâu/số record không?** Cả trước và sau giải nén?
32. **Có path traversal, symlink hoặc file permission risk không?** Đặc biệt khi giải nén và ghi theo tên do client đưa.
33. **Có dữ liệu nhạy cảm bị serialize ngoài ý muốn không?** Không xuất nguyên internal object chứa secret.
34. **Có nguy cơ CSV formula injection không?** Spreadsheet nhận dữ liệu như text hay công thức?
35. **Có hash/chữ ký khi cần xác thực nguồn không?** Checksum không phải chứng minh tin cậy.
36. **Có quyền đọc/ghi tối thiểu cho file và backup không?** Không cấp quyền rộng chỉ để giải quyết `PermissionError`.
37. **Có xác thực và phân quyền ở tầng ứng dụng không?** File đúng bytes vẫn có thể thuộc tenant khác.

### F. Test tối thiểu nên có

38. **Round-trip:** encode → decode giữ giá trị và ý nghĩa theo hợp đồng.
39. **Encoding:** tên tiếng Việt, emoji, byte invalid và BOM được xử lý đúng.
40. **Boundary:** file rỗng, bản ghi thiếu, count cực lớn, header sai, JSON key trùng.
41. **Compatibility:** reader/writer thuộc các phiên bản và ngôn ngữ khác nhau.
42. **Crash/restart:** khôi phục từ bản tạm/record cuối không hoàn chỉnh theo chính sách.
43. **Concurrency:** hai writer không làm mất cập nhật ngoài dự kiến.
44. **Security:** payload lớn, nesting sâu, path traversal, CSV formula, parser không an toàn.
45. **Recovery:** có thể phục hồi một bản backup thật và kiểm chứng dữ liệu sau phục hồi.

### Bảng quyết định nhanh

| Nếu câu hỏi chính là… | Hướng tiếp cận |
| --- | --- |
| Người dùng phải đọc/sửa bằng editor? | Text UTF-8, format dễ hiểu, schema và atomic write |
| Truyền object lồng nhau qua API? | JSON hoặc format có schema, validation, versioning |
| Xuất bảng cho người dùng? | CSV theo dialect hoặc XLSX có kiểu cell phù hợp |
| Hàng triệu record cần append? | NDJSON/record binary/log store, xác định crash recovery |
| Thiết bị hạn chế băng thông? | Binary schema rõ, đo kích thước/CPU/độ bền |
| Phân tích vài cột trên dữ liệu lớn? | Parquet/columnar, partition và metadata phù hợp |
| Có nhiều người cùng sửa trạng thái? | Database/config store có transaction/version thay vì file đơn không kiểm soát |
| Cần chứng minh file chưa bị thay bởi đối thủ? | Chữ ký/MAC theo mô hình tin cậy, không chỉ CRC |
| Cần sống sót khi mất điện? | Thiết kế durability cụ thể + fsync/transaction/backup theo nền tảng |

## 40. Từ vựng và bức tranh tổng kết

### Từ vựng then chốt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Persistent data** | Dữ liệu cần tồn tại qua vòng đời process, theo bảo đảm lưu trữ |
| **File** | Đối tượng lưu chuỗi byte và metadata qua filesystem |
| **Text file** | Bytes được diễn giải thành văn bản bằng encoding/định dạng |
| **Binary file** | Bytes có cấu trúc riêng hoặc không diễn giải trực tiếp thành text |
| **Unicode** | Tiêu chuẩn về code point và quy tắc văn bản |
| **Encoding** | Cách biểu diễn chuỗi ký tự thành bytes |
| **UTF-8/BOM** | Một encoding Unicode phổ biến và dấu hiệu có thể ở đầu text |
| **Endianness** | Thứ tự byte của một giá trị nhiều byte |
| **Signedness** | Quy ước biểu diễn số âm hay chỉ số không âm |
| **Serialization** | Chuyển dữ liệu logic thành biểu diễn có thể lưu/truyền |
| **Deserialization** | Đọc biểu diễn và tạo dữ liệu theo một hợp đồng |
| **Payload/header** | Nội dung và metadata điều khiển của một định dạng |
| **Magic bytes** | Chuỗi byte nhận diện sơ bộ loại/phiên bản file |
| **Schema** | Quy tắc field, kiểu, miền giá trị và ý nghĩa của dữ liệu |
| **Schema evolution** | Thay đổi schema giữa phiên bản và quy tắc tương thích |
| **JSON/CSV/XML** | Những họ định dạng trao đổi dữ liệu văn bản với thế mạnh riêng |
| **NDJSON** | Nhiều JSON value được phân cách bằng dòng theo quy ước |
| **Protobuf/Avro/CBOR** | Ví dụ những lựa chọn nhị phân/schema khác nhau |
| **Parquet** | Định dạng file dữ liệu phân tích tổ chức theo cột |
| **Stream/buffer** | Xử lý dần byte và vùng nhớ tạm để giảm chi phí I/O |
| **Compression** | Biểu diễn dữ liệu để giảm dung lượng khi có thể |
| **Checksum/hash** | Giá trị hỗ trợ phát hiện khác biệt/tính toàn vẹn |
| **Authenticated encryption** | Cơ chế bảo vệ bí mật và tính toàn vẹn theo mật mã |
| **Atomic replace** | Thay tệp bằng thao tác không lộ trạng thái ghi dở trong điều kiện phù hợp |
| **Durability** | Bảo đảm dữ liệu còn tồn tại sau sự cố theo hợp đồng hệ thống |
| **Lost update** | Nhiều tác vụ cùng sửa, một thay đổi bị ghi đè mất |
| **TOCTOU** | Tình huống điều kiện thay đổi giữa lúc kiểm tra và sử dụng |
| **Backup/restore** | Lưu và khôi phục phiên bản dữ liệu theo chính sách |

### Ghép các khái niệm thành một đường đi dữ liệu

```mermaid
flowchart TB
    A["Đối tượng/dữ liệu trong ứng dụng"] --> B["Schema + validation"]
    B --> C{"Định dạng phù hợp?"}
    C --> D["Text: JSON, CSV, XML, NDJSON"]
    C --> E["Binary: schema record, CBOR, Protobuf, Parquet"]
    D --> F["Encode thành bytes"]
    E --> F
    F --> G["Buffer + OS file API / network"]
    G --> H["File/storage/remote service"]
    H --> I["Read bytes + decode/deserialize"]
    I --> J["Validate phiên bản, cấu trúc, nghiệp vụ, quyền"]
    J --> K["Dữ liệu được sử dụng/khôi phục"]
```

Mỗi bước có thể có lỗi và bảo đảm riêng:

- **Encoding đúng** không chứng minh schema hợp lệ.
- **Schema hợp lệ** không chứng minh người gọi có quyền xem dữ liệu.
- **Atomic replace** không chứng minh dữ liệu đã bền qua mất điện hoặc không bị lost update.
- **Hash đúng** không tự xác minh nguồn nếu digest đến từ nguồn không đáng tin.
- **Backup tồn tại** không tự chứng minh có thể restore thành công.

### Kết luận

Tệp văn bản, tệp nhị phân và các định dạng trao đổi dữ liệu đều bắt đầu từ **chuỗi bit/byte**; khác biệt quan trọng nằm ở **quy tắc diễn giải và mục tiêu sử dụng**. Text cần encoding và quy tắc văn bản; binary cần field layout, byte order và version. JSON, CSV, XML, NDJSON hay những định dạng như Protobuf và Parquet là **các lựa chọn thiết kế**, không phải các bậc thang “mới hơn thì luôn tốt hơn”.

Để dữ liệu có thể tồn tại và được hiểu đúng qua nhiều lần chạy, nhiều ngôn ngữ và nhiều máy, phải định nghĩa **schema, tính tương thích, validation và bảo mật**. Để dữ liệu không bị mất hoặc hỏng khi chương trình gặp lỗi, còn cần **buffering có kiểm soát, cơ chế ghi bền, cập nhật nhất quán, xử lý đồng thời và backup**. Khi tách rõ những trách nhiệm đó, người học có thể thiết kế các chương trình và hệ thống lưu trữ, truyền nhận dữ liệu **đúng về byte, đúng về ý nghĩa và có khả năng phục hồi trong thực tế**.
