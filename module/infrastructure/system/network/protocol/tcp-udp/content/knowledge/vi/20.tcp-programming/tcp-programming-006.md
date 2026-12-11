# Mã hóa ký tự, byte order và tuần tự hóa dữ liệu

Hai chương trình có thể kết nối TCP thành công nhưng vẫn không hiểu dữ liệu của nhau nếu chúng không thống nhất cách biểu diễn nội dung. Một bên có thể gửi chuỗi Unicode dưới dạng UTF-8 trong khi bên kia giải mã theo encoding khác; một bên ghi số nguyên theo little-endian trong khi bên kia đọc big-endian; hoặc hai bên hiểu khác nhau về cấu trúc message.

Để trao đổi dữ liệu đúng qua socket, cần thống nhất ba việc: **character encoding** chuyển văn bản thành byte, **byte order** quy định thứ tự byte của các giá trị nhiều byte, và **serialization format** quy định cách biểu diễn cấu trúc dữ liệu. Với TCP còn cần **message framing** để bên nhận biết ranh giới từng message trong byte stream.

## 1. Phân biệt encoding, byte order, serialization và framing

Các khái niệm này liên quan nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Character encoding | Ký tự được chuyển thành byte theo quy tắc nào? | UTF-8, UTF-16LE |
| Byte order (endianness) | Byte của một giá trị nhiều byte được đặt theo thứ tự nào? | Big-endian, little-endian |
| Serialization | Object/record được chuyển thành chuỗi byte có cấu trúc ra sao? | JSON, Protocol Buffers, CBOR, cấu trúc nhị phân tự định nghĩa |
| Framing | Làm sao biết một message bắt đầu và kết thúc ở đâu? | Length prefix, delimiter, fixed-length record |

Ví dụ, chuỗi `Xin chào` cần được encode thành UTF-8 trước khi gửi. Một trường số nguyên 32-bit trong header có thể được serialize theo network byte order (big-endian). Toàn bộ header và payload sau đó cần framing, chẳng hạn đặt độ dài payload ở bốn byte đầu.

TCP chỉ vận chuyển byte theo thứ tự. TCP không tự biết byte nào là ký tự, số nguyên, JSON object hay điểm kết thúc message.

## 2. Ký tự Unicode và byte không phải cùng một thứ

Ứng dụng thường thao tác với chuỗi ký tự, nhưng socket gửi và nhận byte. Unicode gán code point cho ký tự; character encoding quy định cách biểu diễn code point đó thành một hoặc nhiều byte.

UTF-8 là encoding phổ biến trên Web và trong nhiều giao thức mạng. Một code point được mã hóa thành từ 1 đến 4 byte. Vì vậy:

- Số ký tự không nhất thiết bằng số byte.
- Không thể cắt một chuỗi UTF-8 tùy ý ở giữa byte rồi giải mã từng phần độc lập.
- Hai ngôn ngữ lập trình cần thống nhất encoding, thường là UTF-8.
- Không nên dựa vào encoding mặc định của hệ điều hành hoặc locale.

Ví dụ Python:

```python
text = "Xin chào 🌍"
payload = text.encode("utf-8")

print(len(text))       # Số code point trong chuỗi Python
print(len(payload))    # Số byte được gửi qua socket

decoded = payload.decode("utf-8")
assert decoded == text
```

`len(text)` đếm số code point của chuỗi Python, không phải số byte UTF-8 và cũng không nhất thiết là số ký tự người dùng nhìn thấy. Một ký tự hiển thị có thể được tạo bởi nhiều code point kết hợp (combining characters). Khi giao thức cần giới hạn payload, hãy tính độ dài byte sau encoding.

## 3. UTF-8 và xử lý dữ liệu nhiều byte

UTF-8 mã hóa các code point bằng một đến bốn byte. ASCII nằm trong vùng một byte và giữ nguyên giá trị byte tương ứng; các ký tự ngoài ASCII dùng nhiều byte.

Ví dụ:

```python
samples = ["A", "ế", "🌍"]

for value in samples:
    encoded = value.encode("utf-8")
    print(value, encoded.hex(), len(encoded))
```

Nếu TCP chia dữ liệu giữa các byte của một code point UTF-8, điều đó không làm dữ liệu sai. Receiver phải tích lũy byte theo framing trước khi decode message, hoặc dùng incremental decoder nếu giao thức thực sự xử lý một luồng văn bản liên tục. Không nên gọi `decode("utf-8")` độc lập cho từng chunk tùy ý vì chunk có thể kết thúc giữa một sequence UTF-8.

```python
import codecs

decoder = codecs.getincrementaldecoder("utf-8")()
part1 = b"caf\xc3"
part2 = b"\xa9"

text1 = decoder.decode(part1)
text2 = decoder.decode(part2, final=True)
assert text1 + text2 == "café"
```

Trong ví dụ, byte của `é` bị chia giữa hai chunk. Incremental decoder giữ phần byte chưa đủ để giải mã cho đến khi chunk tiếp theo đến.

## 4. Byte order: big-endian và little-endian

Một số nguyên 32-bit chiếm bốn byte. Với giá trị hex `0x12345678`:

```text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
```

Big-endian đặt byte có trọng số lớn nhất trước. Little-endian đặt byte có trọng số nhỏ nhất trước. Cả hai đều có thể dùng trong bộ nhớ hoặc file, nhưng giao thức mạng phải chọn một quy ước rõ ràng để hai đầu đọc giống nhau.

**Network byte order là big-endian.** Các trường số nhiều byte trong nhiều giao thức mạng truyền thống, bao gồm các trường port và length của TCP/UDP, được biểu diễn theo network byte order.

Không được mặc định máy client và server có cùng endianness. Một máy x86 thường dùng little-endian trong bộ nhớ, nhưng khi serialize trường theo network byte order, chương trình phải chuyển đổi trước khi gửi.

## 5. Chuyển đổi byte order trong Python

Module `struct` cho phép chỉ định byte order và kích thước trường:

| Prefix | Ý nghĩa |
| --- | --- |
| `!` | Network byte order: big-endian, kích thước chuẩn, không padding theo alignment native |
| `>` | Big-endian, kích thước chuẩn |
| `<` | Little-endian, kích thước chuẩn |
| `=` | Byte order native, kích thước chuẩn, không alignment native |
| `@` | Byte order, kích thước và alignment native của máy |

Ví dụ:

```python
import struct

value = 0x12345678

network_bytes = struct.pack("!I", value)
little_bytes = struct.pack("<I", value)

assert network_bytes.hex() == "12345678"
assert little_bytes.hex() == "78563412"
assert struct.unpack("!I", network_bytes)[0] == value
```

Các format thường dùng:

| Format | Kiểu | Kích thước |
| --- | --- | ---: |
| `!H` | Unsigned 16-bit integer | 2 byte |
| `!I` | Unsigned 32-bit integer | 4 byte |
| `!Q` | Unsigned 64-bit integer | 8 byte |
| `!h` | Signed 16-bit integer | 2 byte |
| `!i` | Signed 32-bit integer | 4 byte |
| `!q` | Signed 64-bit integer | 8 byte |
| `!f` | IEEE 754 float 32-bit | 4 byte |
| `!d` | IEEE 754 float 64-bit | 8 byte |

Với API socket cấp thấp trong C, `htons()`/`htonl()` chuyển 16-bit/32-bit từ host byte order sang network byte order; `ntohs()`/`ntohl()` chuyển ngược lại. Với trường 64-bit hoặc cấu trúc phức tạp, cần dùng helper phù hợp hoặc serialize từng trường theo đặc tả giao thức. Không serialize nguyên struct native nếu cấu trúc có padding hoặc phụ thuộc compiler/architecture.

## 6. Serialization: định nghĩa cấu trúc dữ liệu trên dây

Serialization chuyển một giá trị hoặc object trong chương trình thành biểu diễn có thể truyền/lưu. Hai đầu cần thống nhất:

- Trường nào xuất hiện và thứ tự của chúng.
- Kiểu dữ liệu và độ rộng của mỗi trường.
- Byte order của số nhiều byte.
- Encoding của chuỗi.
- Cách biểu diễn giá trị thiếu, null, boolean và collection.
- Quy tắc versioning và tương thích schema.
- Cách phát hiện payload không hợp lệ hoặc quá lớn.

Ví dụ, một record nhị phân có thể được định nghĩa như sau:

```text
Header:
  version       unsigned 8-bit
  message_type  unsigned 8-bit
  request_id    unsigned 32-bit, big-endian
  name_length   unsigned 16-bit, big-endian
  name          UTF-8 bytes, name_length bytes
  value         signed 32-bit, big-endian
```

Đặc tả này đủ rõ để chương trình Python, Go, Java hoặc C triển khai độc lập. Nếu chỉ nói “gửi một struct gồm version, id, name và value”, các ngôn ngữ có thể khác nhau về padding, kích thước kiểu số, encoding và byte order.

## 7. Ví dụ serialize record nhị phân bằng struct

Ví dụ sau tạo record gồm version, message type, request ID, độ dài tên, tên UTF-8 và giá trị số nguyên:

```python
import struct

def encode_record(request_id: int, name: str, value: int) -> bytes:
    name_bytes = name.encode("utf-8")
    if len(name_bytes) > 0xFFFF:
        raise ValueError("name is too long")

    header = struct.pack(
        "!BBIH",
        1,              # version: uint8
        2,              # message type: uint8
        request_id,     # uint32, network byte order
        len(name_bytes) # uint16, byte length
    )
    return header + name_bytes + struct.pack("!i", value)

def decode_record(data: bytes):
    header_size = struct.calcsize("!BBIH")
    if len(data) < header_size:
        raise ValueError("truncated header")

    version, message_type, request_id, name_length = struct.unpack(
        "!BBIH", data[:header_size]
    )
    expected_size = header_size + name_length + 4
    if len(data) != expected_size:
        raise ValueError("invalid record length")

    name_start = header_size
    name_end = name_start + name_length
    name = data[name_start:name_end].decode("utf-8", errors="strict")
    (value,) = struct.unpack("!i", data[name_end:])

    if version != 1:
        raise ValueError("unsupported version")
    return message_type, request_id, name, value

wire_data = encode_record(42, "Máy chủ", -17)
decoded = decode_record(wire_data)
```

Độ dài tên được tính từ `len(name_bytes)`, không phải `len(name)`, vì trường length mô tả số byte trên dây. Hàm decode kiểm tra header và tổng kích thước trước khi giải mã để tránh đọc thiếu hoặc chấp nhận record có phần dư không mong đợi.

## 8. Serialization không thay thế TCP message framing

Ngay cả khi payload đã serialize thành một record hợp lệ, TCP vẫn chỉ cung cấp byte stream. Một lần `sendall()` có thể được nhận qua nhiều lần `recv()`; nhiều record có thể xuất hiện trong một lần đọc.

Một cách framing phổ biến là đặt length prefix ở đầu mỗi record:

```text
+----------------------+------------------------------+
| Payload length (4 B) | Serialized payload (N bytes)  |
+----------------------+------------------------------+
```

Sender encode payload, thêm độ dài 4 byte theo big-endian, rồi gửi cả hai. Receiver đọc đủ 4 byte header, giải mã length, kiểm tra giới hạn, sau đó đọc đủ N byte payload.

```python
import struct

MAX_FRAME_SIZE = 1_000_000

def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("connection closed mid-frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame too large")
    sock.sendall(struct.pack("!I", len(payload)) + payload)

def recv_frame(sock):
    (length,) = struct.unpack("!I", recv_exact(sock, 4))
    if length > MAX_FRAME_SIZE:
        raise ValueError("peer announced oversized frame")
    return recv_exact(sock, length)
```

Length prefix là framing; nó không phải serialization của payload. Payload có thể là JSON, Protobuf, CBOR hoặc record nhị phân tự định nghĩa. Tách riêng hai lớp giúp thay đổi định dạng nội dung mà không làm mơ hồ cách đọc ranh giới message.

## 9. Dùng JSON và các định dạng serialization khác

JSON là định dạng văn bản dễ đọc và được nhiều ngôn ngữ hỗ trợ. Khi gửi JSON qua socket, hãy serialize thành chuỗi, encode thành UTF-8 rồi framing message. JSON tự nó không cung cấp ranh giới message cho một TCP stream.

```python
import json

message = {
    "type": "status",
    "request_id": 42,
    "device": "cảm biến nhiệt độ",
    "active": True,
}

payload = json.dumps(
    message,
    ensure_ascii=False,
    separators=(",", ":")
).encode("utf-8")
```

Các lựa chọn khác:

| Định dạng | Đặc điểm | Cân nhắc |
| --- | --- | --- |
| JSON | Văn bản, dễ debug và tương thích rộng | Payload thường lớn hơn binary; cần thống nhất kiểu số, null và schema |
| Protocol Buffers | Binary, schema rõ, hỗ trợ field number và evolution | Cần schema/compiler hoặc generated code tương ứng |
| CBOR | Binary, hỗ trợ nhiều kiểu dữ liệu và biểu diễn gọn | Cần thống nhất profile, giới hạn và canonicalization nếu cần |
| MessagePack | Binary, mô hình gần JSON | Cần kiểm soát extension types và schema ứng dụng |
| Custom binary | Có thể rất gọn và hiệu quả | Phải tự đặc tả đầy đủ byte order, version, length và compatibility |

Serialization không phải encryption. Nếu dữ liệu cần bảo mật và xác thực, hãy dùng TLS hoặc cơ chế bảo vệ phù hợp; không tự mã hóa bằng cách đảo byte hay đổi encoding.

## 10. Những lỗi tương thích thường gặp

| Lỗi | Triệu chứng | Cách khắc phục |
| --- | --- | --- |
| Hai đầu dùng encoding khác nhau | Ký tự tiếng Việt bị lỗi hoặc decode exception | Quy định UTF-8 và decode strict theo giao thức |
| Tính length bằng số ký tự | Receiver đọc thiếu payload có ký tự nhiều byte | Tính độ dài sau khi encode thành bytes |
| Big-endian/little-endian không thống nhất | Số đọc thành giá trị rất lớn hoặc sai | Quy định network byte order và dùng `struct`/helper chuyển đổi |
| Serialize native struct | Lỗi khi đổi compiler, CPU hoặc ngôn ngữ | Serialize từng field với width và alignment được định nghĩa |
| Decode từng chunk TCP độc lập | UTF-8 sequence bị chia giữa hai lần đọc | Framing rồi decode hoặc dùng incremental decoder |
| Giả định một `recv()` trả một record | Record bị cắt hoặc nhiều record dính liền | Dùng length prefix/delimiter và vòng lặp đọc đủ |
| JSON không có framing | Parser không biết message kết thúc ở đâu | Dùng length prefix hoặc NDJSON với delimiter được quy định |
| Không kiểm tra length từ peer | Cấp phát buffer quá lớn hoặc đọc vượt giới hạn | Đặt max frame size và validate trước khi cấp phát |
| Thay schema nhưng không version | Client cũ diễn giải sai field | Định nghĩa versioning và quy tắc tương thích |

## 11. Schema evolution và khả năng tương thích

Giao thức mạng thường tồn tại lâu hơn một phiên bản ứng dụng. Client và server có thể được cập nhật ở thời điểm khác nhau, vì vậy schema cần có quy tắc tiến hóa.

Các nguyên tắc hữu ích:

- Có version hoặc cơ chế nhận diện phiên bản schema khi cấu trúc không thể tự mô tả.
- Không đổi ý nghĩa của field cũ mà vẫn giữ cùng identifier.
- Với định dạng như Protocol Buffers, không tái sử dụng field number đã xóa cho một ý nghĩa khác.
- Quy định field bắt buộc, field tùy chọn và giá trị mặc định.
- Cho phép receiver bỏ qua field không biết nếu định dạng và chính sách bảo mật cho phép.
- Kiểm thử client mới với server cũ và client cũ với server mới.

Versioning cần được thiết kế ngay từ đầu. Chỉ thêm một field vào custom binary protocol mà không quy định cách parser cũ xử lý phần mở rộng có thể làm hỏng tương thích.

## 12. Kiểm tra dữ liệu đầu vào trước khi deserialize

Dữ liệu nhận từ socket là dữ liệu không đáng tin cậy, kể cả khi kết nối đã được mã hóa. TLS xác thực và bảo vệ kênh theo cấu hình, nhưng không bảo đảm payload đúng schema hoặc an toàn cho parser.

Trước khi deserialize hoặc cấp phát bộ nhớ:

1. Kiểm tra frame length và giới hạn kích thước tối đa.
2. Kiểm tra version, message type và các field bắt buộc.
3. Kiểm tra integer range, enum value và số lượng phần tử collection.
4. Decode text theo encoding đã quy định; từ chối byte sequence sai nếu giao thức yêu cầu UTF-8 hợp lệ.
5. Đặt giới hạn độ sâu, kích thước và thời gian parse với định dạng lồng nhau.
6. Xác thực quyền thực hiện thao tác sau khi parse; parse thành công không đồng nghĩa request được phép.

Không dùng Python `pickle` để deserialize dữ liệu từ peer không tin cậy. Pickle có thể thực thi hành vi khi unpickle; với giao thức mạng, nên chọn định dạng dữ liệu có schema/semantics an toàn và validate nội dung.

## 13. Quan sát byte và serialization khi chẩn đoán

Khi payload bị sai, hãy kiểm tra từ lớp thấp lên lớp cao:

1. **Packet/stream:** xác định đúng TCP stream, sequence number và byte đã nhận.
2. **Framing:** kiểm tra length prefix hoặc delimiter có được parse đúng không.
3. **Byte order:** đối chiếu byte hex của trường số với giá trị mong đợi.
4. **Encoding:** kiểm tra payload UTF-8 có hợp lệ và được decode đúng không.
5. **Serialization:** kiểm tra version, field order, type và schema.
6. **Application semantics:** xác nhận giá trị parse ra có ý nghĩa nghiệp vụ đúng không.

Ví dụ, nếu header khai báo payload dài `0x00000020`, bốn byte big-endian phải là `00 00 00 20`. Nếu một bên ghi little-endian, byte có thể thành `20 00 00 00`, khiến bên nhận hiểu length rất lớn và chờ thêm dữ liệu.

Trong Wireshark, dùng Follow TCP Stream để xem byte stream đã tái lắp ghép, chuyển hiển thị sang hex dump để đối chiếu header/payload. Nếu TLS được dùng, nội dung có thể mã hóa; cần log ở ứng dụng hoặc TLS key log phù hợp và được phép để giải mã khi phân tích.

Trên Linux:

```bash
# Bắt TCP trên cổng ứng dụng
sudo tcpdump -nn -i any 'tcp port 9000' -w serialization.pcap

# Xem socket và trạng thái kết nối
ss -tnp
```

## 14. Những điểm cần nhớ

- Socket gửi byte; character encoding chuyển văn bản thành byte và phải được hai đầu thống nhất.
- UTF-8 dùng từ 1 đến 4 byte cho mỗi Unicode code point; tính payload length sau khi encode.
- Network byte order là big-endian; không dựa vào endianness native của CPU.
- Serialization phải định nghĩa kiểu, độ rộng, byte order, encoding, schema và version.
- TCP là byte stream, nên serialization không tự tạo message boundary; cần length prefix, delimiter hoặc framing khác.
- JSON là định dạng serialization, không tự giải quyết framing trên TCP.
- Validate frame length và dữ liệu trước khi cấp phát hoặc deserialize; không deserialize pickle từ peer không tin cậy.
- Khi chẩn đoán, kiểm tra lần lượt byte stream, framing, byte order, encoding, schema và logic ứng dụng.
