# Đóng khung thông điệp bằng độ dài, dấu phân cách hoặc độ dài cố định

TCP cung cấp một **luồng byte có thứ tự**, không cung cấp ranh giới message cho ứng dụng. Nếu sender gọi `send()` ba lần để gửi ba message, receiver có thể nhận chúng bằng một lần `recv()`, nhiều lần `recv()`, hoặc các nhóm byte khác với số lần gửi ban đầu. Ứng dụng phải tự định nghĩa cách xác định điểm bắt đầu và kết thúc của từng message. Cơ chế đó gọi là **message framing** (đóng khung thông điệp).

Ba cách phổ biến là:

- **Độ dài cố định (fixed-size):** mọi message có cùng số byte đã quy ước.
- **Dấu phân cách (delimiter):** message kết thúc bằng một chuỗi byte đặc biệt, chẳng hạn newline.
- **Tiền tố độ dài (length-prefix):** header cho biết số byte payload tiếp theo.

Không có cách nào tốt nhất cho mọi giao thức. Fixed-size dễ parse nhưng kém linh hoạt; delimiter dễ đọc và debug nhưng cần xử lý delimiter xuất hiện trong payload; length-prefix hỗ trợ payload nhị phân và kích thước biến đổi nhưng parser phải đọc header trước, kiểm tra độ dài và giới hạn bộ nhớ.

## 1. TCP là byte stream, không phải message queue

TCP bảo đảm byte được giao theo thứ tự cho ứng dụng khi kết nối hoạt động bình thường. TCP không giữ lại ranh giới của các lần `send()` hoặc `write()` ở sender. Một lần ghi có thể bị chia thành nhiều segment; nhiều lần ghi có thể được gom vào cùng segment hoặc được receiver đọc chung trong một lần `recv()`.

Ví dụ sender thực hiện:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"BYE!!")
```

Receiver có thể quan sát một trong các kiểu sau:

```text
recv #1: b"HELLOWORLDBYE!!"
```

hoặc:

```text
recv #1: b"HEL"
recv #2: b"LOWORLD"
recv #3: b"BYE!!"
```

hoặc bất kỳ cách phân chia nào khác miễn là byte stream được giữ nguyên thứ tự. Vì vậy, không được viết code giả định một lần `recv(1024)` sẽ trả về đúng một message hoặc trả đủ số byte đã yêu cầu.

```mermaid
flowchart LR
    A[Sender writes: M1] --> B[TCP byte stream]
    C[Sender writes: M2] --> B
    D[Sender writes: M3] --> B
    B --> E[Receiver read: partial chunks]
    E --> F[Application framing parser]
    F --> G[Message 1]
    F --> H[Message 2]
    F --> I[Message 3]
```

TCP sequence number, segment boundary, packet boundary và message boundary là các khái niệm khác nhau. Segment có thể bị chia/gộp trên đường truyền; packet capture cho thấy segment không đồng nghĩa với ranh giới message của ứng dụng.

TLS cũng không khôi phục ranh giới message của giao thức ứng dụng. TLS record có framing riêng ở tầng TLS, nhưng ứng dụng dùng TCP/TLS stream vẫn cần định nghĩa framing cho message của chính nó.

## 2. Yêu cầu của một framing protocol

Một framing scheme cần trả lời được:

1. Receiver biết message hiện tại bắt đầu ở byte nào?
2. Điều kiện nào xác định message đã đầy đủ?
3. Payload có thể chứa byte bất kỳ hay chỉ văn bản?
4. Kích thước tối đa được phép là bao nhiêu?
5. Parser xử lý thế nào khi header/payload đến từng phần?
6. Parser xử lý thế nào khi nhiều message đến liền nhau?
7. Điều gì xảy ra nếu kết nối đóng giữa message?
8. Làm sao phát hiện dữ liệu sai định dạng hoặc không hợp lệ?

Một protocol tốt phải xác định framing chính xác trong đặc tả, không để hai bên tự đoán. Hai bên cần thống nhất encoding, byte order, delimiter, escape rule, length semantics, giới hạn kích thước và cách xử lý lỗi.

## 3. Cách 1 — độ dài cố định

Với fixed-size framing, mọi message chiếm đúng N byte. Receiver chỉ cần đọc đủ N byte để có một message; sau đó N byte tiếp theo bắt đầu message kế tiếp.

Ví dụ mỗi record dài 16 byte:

```text
|---- message 1 ----|---- message 2 ----|---- message 3 ----|
       16 bytes            16 bytes            16 bytes
```

Nếu message có nội dung ngắn hơn, protocol có thể quy định padding. Nếu các trường có độ dài cố định, parser biết offset từng trường mà không cần delimiter hoặc length field.

### Ưu điểm

- Parser đơn giản: đọc đủ N byte là có một record.
- Không cần header độ dài cho từng message.
- Có thể tính trước vị trí trường và dễ xử lý trong hệ thống nhúng hoặc binary protocol.
- Dễ phát hiện record bị thiếu byte khi kết nối đóng trước khi đủ N byte.

### Hạn chế

- Message ngắn vẫn chiếm đủ N byte, gây lãng phí băng thông.
- Message dài hơn N byte cần phân mảnh ở tầng ứng dụng hoặc thiết kế record khác.
- Thay đổi schema có thể làm thay đổi kích thước và gây vấn đề tương thích.
- Nếu parser mất đồng bộ một byte, các ranh giới tiếp theo có thể sai cho đến khi có cơ chế resynchronization.

### Ví dụ đọc record cố định bằng Python

Hàm `recv_exactly` dưới đây tiếp tục đọc cho đến khi có đủ số byte yêu cầu. Nếu peer đóng kết nối trước khi đủ byte, nó báo EOF giữa record.

```python
def recv_exactly(sock, size):
    if size < 0:
        raise ValueError("size must not be negative")

    chunks = []
    remaining = size

    while remaining:
        chunk = sock.recv(remaining)
        if chunk == b"":
            if remaining == size:
                return None  # EOF đúng ranh giới, chưa đọc byte nào
            raise EOFError("connection closed in the middle of a frame")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

FRAME_SIZE = 16

while True:
    frame = recv_exactly(sock, FRAME_SIZE)
    if frame is None:
        break

    process_fixed_frame(frame)
```

Hàm trả `None` nếu EOF xảy ra ngay đầu record, tức kết nối đóng đúng ranh giới message. Nếu EOF xuất hiện sau khi đã đọc một phần record, hàm ném `EOFError` vì message bị cắt cụt. Caller nên coi trường hợp thứ hai là protocol error.

## 4. Cách 2 — dấu phân cách (delimiter)

Delimiter framing kết thúc mỗi message bằng một chuỗi byte được quy ước, ví dụ newline `\n`, CRLF `\r\n`, dấu `|` hoặc một marker nhị phân. Receiver đọc cho đến khi tìm thấy delimiter; byte trước delimiter tạo thành payload.

Ví dụ protocol dạng dòng:

```text
PING\n
SET name=Lan\n
QUIT\n
```

Ở đây newline là dấu kết thúc message. Sender có thể gửi ba dòng trong một lần ghi hoặc nhiều lần ghi; parser vẫn tách message dựa trên delimiter.

### Ưu điểm

- Dễ đọc, debug và kiểm tra bằng terminal nếu payload là text.
- Không cần biết trước kích thước message.
- Có thể xử lý từng message ngay khi delimiter xuất hiện.
- Phù hợp với giao thức dạng dòng, log stream hoặc command protocol đơn giản.

### Hạn chế

- Payload không được chứa delimiter theo cách gây nhầm lẫn, trừ khi protocol có escaping hoặc encoding.
- Parser phải giữ dữ liệu chưa có delimiter; client gửi mãi không kết thúc có thể làm buffer tăng vô hạn.
- Tìm delimiter trên payload nhị phân có thể phức tạp hơn.
- Encoding văn bản cần được xử lý đúng, đặc biệt khi ký tự đa byte bị chia qua nhiều lần đọc.

### Escaping delimiter

Nếu payload cần chứa newline, protocol phải định nghĩa cách escape. Ví dụ:

```text
HELLO\n
TEXT=first\\nsecond\n
```

Trong ví dụ, `\\n` bên trong giá trị được hiểu là newline literal sau khi unescape, còn newline cuối cùng kết thúc message. Quy tắc escape phải rõ ràng: escape ký tự escape, xử lý chuỗi escape sai và xác định thứ tự decode. Một lựa chọn khác là dùng Base64 hoặc encoding khác cho payload, nhưng sẽ tăng kích thước.

### Ví dụ đọc message kết thúc bằng newline

`socket.makefile()` tạo một buffered file-like object trên socket. `readline(size)` có thể đọc qua nhiều lần nhận nội bộ; giới hạn `size` giúp không giữ một dòng vô hạn.

```python
MAX_LINE_BYTES = 8192

reader = sock.makefile("rb")

while True:
    line = reader.readline(MAX_LINE_BYTES + 1)

    if line == b"":
        # EOF ở ranh giới message
        break

    if not line.endswith(b"\n"):
        # Đã chạm giới hạn hoặc EOF trước delimiter
        raise ValueError("line too long or delimiter missing")

    payload = line[:-1]
    if payload.endswith(b"\r"):
        payload = payload[:-1]  # chấp nhận CRLF

    process_line(payload)
```

Ví dụ trên minh họa protocol mỗi message kết thúc bằng LF hoặc CRLF. Trong ứng dụng thật, cần phân biệt line quá dài với EOF trước delimiter bằng cách kiểm tra trạng thái EOF và số byte đã đọc. Cũng cần đóng file wrapper đúng vòng đời; không nên đồng thời gọi `recv()` trực tiếp trên socket trong khi một buffered reader đang quản lý cùng luồng byte.

## 5. Cách 3 — tiền tố độ dài (length-prefix)

Length-prefix framing đặt một trường độ dài trước payload. Receiver đọc đủ header, giải mã độ dài, kiểm tra giới hạn, rồi đọc đúng số byte payload đã công bố.

Ví dụ header 4 byte unsigned integer theo network byte order (big-endian):

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
| unsigned, big-endian | arbitrary bytes          |
+----------------------+--------------------------+
```

Nếu length bằng 5, frame có dạng:

```text
00 00 00 05 48 45 4C 4C 4F
|---- header ----| |--HELLO--|
```

Bốn byte đầu biểu diễn số 5; năm byte tiếp theo là payload `HELLO`. Header không nhất thiết phải là 4 byte. Protocol có thể dùng 1, 2, 4 hoặc 8 byte, varint hoặc một header phức hợp; điều quan trọng là hai đầu thống nhất định dạng và giới hạn.

### Ưu điểm

- Hỗ trợ payload binary tùy ý, không cần dành riêng một byte làm delimiter.
- Message có kích thước biến đổi.
- Receiver biết trước cần đọc bao nhiêu byte sau khi có header.
- Dễ bỏ qua hoặc định tuyến message theo length và type nếu header có thêm trường.

### Hạn chế

- Cần đọc header trước payload.
- Parser phải xử lý header đến từng phần.
- Length sai hoặc bị giả mạo có thể khiến receiver cấp phát bộ nhớ quá lớn.
- Nếu length field bị hỏng, parser có thể mất đồng bộ với các frame tiếp theo.
- Phải quy định rõ length tính payload hay bao gồm header.

### Ví dụ Python: header 4 byte và payload

```python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1 * 1024 * 1024  # 1 MiB

def recv_exactly(sock, size):
    if size < 0:
        raise ValueError("size must not be negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            if remaining == size:
                return None  # EOF đúng ranh giới, chưa đọc byte nào
            raise EOFError("connection closed during frame")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def recv_frame(sock):
    header = recv_exactly(sock, HEADER_SIZE)
    if header is None:
        return None  # EOF đúng ranh giới giữa hai frame

    (payload_length,) = struct.unpack("!I", header)

    if payload_length > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds maximum allowed size")

    payload = recv_exactly(sock, payload_length)
    if payload is None:
        raise EOFError("connection closed before payload arrived")
    return payload

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds maximum allowed size")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
```

`!I` trong `struct` nghĩa là unsigned 32-bit integer theo network byte order (big-endian). Trong ví dụ, length chỉ tính số byte payload, không tính 4 byte header. `sendall()` tiếp tục gửi cho đến khi toàn bộ buffer được chấp nhận bởi socket API hoặc phát sinh lỗi; `send()` đơn lẻ không có bảo đảm tương tự.

Ví dụ là nền tảng minh họa. Trong production, cần xử lý EOF ở đầu frame như đóng kết nối hợp lệ nếu protocol cho phép, nhưng EOF giữa header/payload là frame bị cắt cụt. Cần giới hạn timeout/deadline cho cả header và payload, xử lý exception và đóng connection khi framing bị sai.

## 6. Vì sao phải xử lý partial read và partial write?

`recv(n)` trả về tối đa n byte, không cam kết trả đủ n byte. Nó có thể trả ít hơn vì hiện tại chỉ có một phần dữ liệu sẵn sàng. Nếu peer đóng kết nối có trật tự và không còn byte nào, `recv()` trả `b""`.

Tương tự, `send(data)` có thể chỉ gửi một phần buffer. Với blocking socket, `sendall(data)` là cách thuận tiện để yêu cầu gửi toàn bộ dữ liệu; nó có thể block và có thể phát sinh exception nếu kết nối lỗi. Với non-blocking socket, ứng dụng phải theo dõi số byte đã gửi và tiếp tục khi socket sẵn sàng ghi.

Không được dùng số byte của một lần `recv()` làm độ dài message trừ khi framing protocol quy định chính điều đó — TCP không quy định như vậy.

## 7. Nhiều message trong một lần đọc (coalescing)

Receiver có thể nhận nhiều frame trong cùng một chunk. Parser cần tiếp tục lấy frame cho đến khi buffer không còn đủ dữ liệu tạo thành một frame hoàn chỉnh.

Ví dụ length-prefix:

```text
Buffer: [len=3][ABC][len=4][WXYZ][len=2][OK]
         |------ frame 1 ------|
                              |------- frame 2 -------|
                                                     |---- frame 3 ----|
```

Một lần `recv()` có thể trả toàn bộ buffer trên. Parser phải phát ra ba message riêng, không gộp chúng thành một message.

Ngược lại, một frame có thể đến qua nhiều lần đọc:

```text
Read #1: [len byte 1][len byte 2]
Read #2: [len byte 3][len byte 4][payload part]
Read #3: [remaining payload]
```

Parser phải giữ trạng thái giữa các lần đọc và chỉ giao message cho ứng dụng khi đã nhận đủ header cùng payload.

## 8. Parser streaming và trạng thái cần giữ

Một parser incremental thường giữ:

- Buffer các byte đã nhận nhưng chưa tiêu thụ.
- Trạng thái hiện tại: đang chờ header, đang chờ payload hay đang ở ranh giới message.
- Độ dài frame hiện tại sau khi header được giải mã.
- Giới hạn tối đa và deadline.
- Trạng thái lỗi/đóng kết nối.

Với length-prefix, quy trình:

```mermaid
flowchart TD
    A[Nhận thêm bytes] --> B{Đủ header?}
    B -->|Chưa| A
    B -->|Đủ| C[Giải mã length]
    C --> D{Length hợp lệ và <= max?}
    D -->|Không| E[Protocol error, đóng connection]
    D -->|Có| F{Đủ payload?}
    F -->|Chưa| A
    F -->|Đủ| G[Phát message cho ứng dụng]
    G --> H{Còn bytes trong buffer?}
    H -->|Có| B
    H -->|Không| A
```

Parser cần xử lý được cả header chia nhỏ, payload chia nhỏ và nhiều frame liền nhau. Sau khi phát một frame, nó phải tiếp tục parse các byte còn lại trong buffer.

## 9. Ranh giới EOF và lỗi framing

EOF có ý nghĩa khác nhau tùy parser state:

- EOF khi buffer rỗng và parser đang chờ frame mới: có thể là đóng kết nối bình thường nếu protocol cho phép.
- EOF giữa fixed-size frame: record bị cắt cụt.
- EOF giữa length header: không thể biết kích thước frame.
- EOF sau header nhưng trước khi đủ payload: frame bị cắt cụt.
- EOF trước delimiter: message chưa hoàn chỉnh, trừ khi protocol quy định EOF cũng là delimiter.

Không nên tự động xử lý payload chưa đủ như message hoàn chỉnh. Việc đó có thể tạo dữ liệu sai hoặc lỗ hổng parser. Ghi log protocol error ở mức phù hợp, giải phóng buffer và đóng kết nối nếu không thể resynchronize an toàn.

## 10. So sánh ba phương pháp

| Tiêu chí | Fixed-size | Delimiter | Length-prefix |
|---|---|---|---|
| Kích thước message | Cố định | Biến đổi | Biến đổi |
| Payload binary tùy ý | Có | Cần escaping/encoding | Có |
| Chi phí framing | Không cần length/delimiter nếu record thuần fixed-size | Delimiter và có thể thêm escape | Header độ dài |
| Parser | Đọc đủ N byte | Tìm delimiter | Đọc header rồi payload |
| Đọc/debug thủ công | Trung bình | Dễ nếu text | Khó hơn nếu header binary |
| Rủi ro chính | Mất đồng bộ khi thiếu byte | Delimiter trong payload, buffer không giới hạn | Length sai/quá lớn, allocation DoS |
| Trường hợp phù hợp | Record thiết bị, telemetry cố định | Line protocol, command text | RPC, binary protocol, message biến đổi |

## 11. Chọn độ rộng và byte order của length field

Nếu dùng length-prefix, đặc tả cần xác định:

- Header dài bao nhiêu byte.
- Số nguyên có dấu hay không dấu.
- Byte order là big-endian hay little-endian.
- Length tính payload hay toàn bộ frame.
- Đơn vị là byte, không phải ký tự.
- Giá trị tối thiểu/tối đa.
- Có cho phép payload rỗng không.
- Cách xử lý version hoặc message type nếu header có thêm trường.

Ví dụ:

| Header | Giá trị lớn nhất nếu unsigned | Nhận xét |
|---|---:|---|
| 1 byte | 255 bytes | Rất nhỏ, phù hợp message ngắn |
| 2 byte | 65.535 bytes | Phù hợp payload nhỏ/vừa |
| 4 byte | 4.294.967.295 bytes | Phạm vi lớn; bắt buộc đặt max thấp hơn theo policy |
| 8 byte | Rất lớn | Cần đặc biệt cẩn thận với allocation và overflow |

Một length field 4 byte cho phép biểu diễn payload gần 4 GiB, nhưng không có nghĩa server nên chấp nhận payload lớn như vậy. Giới hạn ứng dụng thường nhỏ hơn nhiều và phải được kiểm tra trước khi cấp phát hoặc đọc payload.

Network byte order thường dùng big-endian. `struct.pack("!I", n)` và `struct.unpack("!I", bytes)` trong Python giúp hai bên dùng cùng cách biểu diễn. Không nên dựa vào native byte order của CPU vì client/server có thể chạy trên kiến trúc khác nhau.

## 12. Delimiter và encoding văn bản

Với giao thức text, delimiter thường là LF (`\n`) hoặc CRLF (`\r\n`). Cần xác định:

- Có chấp nhận cả LF và CRLF hay chỉ một dạng?
- Delimiter có thuộc payload hay bị loại khi parse?
- Payload được decode UTF-8 sau khi tách byte hay trước?
- Byte newline có thể xuất hiện trong payload không?
- Có giới hạn độ dài một dòng không?

UTF-8 dùng ký tự đa byte. Một ký tự có thể bị chia giữa hai lần `recv()`, nên không nên decode từng chunk độc lập nếu chunk chưa hoàn chỉnh. Hãy buffer bytes đến khi tìm thấy delimiter, sau đó decode toàn bộ payload bằng encoding đã quy định. Nếu protocol cho phép payload text nhiều dòng, cần delimiter/escaping phù hợp.

## 13. Pipelining và thứ tự xử lý

TCP giữ thứ tự byte, nhưng ứng dụng vẫn phải quy định thứ tự message và response:

- Nếu client gửi nhiều request liên tiếp trên một connection, parser cần phát chúng theo thứ tự byte stream.
- Server có thể xử lý request song song, nhưng nếu protocol yêu cầu response theo thứ tự request, cần reorder response trước khi ghi.
- Nếu response có request ID, protocol có thể cho phép response out-of-order; client phải ghép đúng ID.
- Không cho nhiều thread ghi đồng thời trực tiếp lên cùng TCP stream nếu không có serialization, vì byte của các frame có thể xen kẽ.

Ví dụ hai thread cùng gọi `sendall()` trên một socket không tự bảo đảm toàn bộ frame A được ghi trước toàn bộ frame B. Cần một writer queue hoặc lock bao quanh việc ghi trọn frame. Một reader duy nhất thường sở hữu parser để tránh hai thread cùng tiêu thụ byte và làm hỏng framing.

## 14. Giới hạn kích thước và chống parser exhaustion

Framing là ranh giới tin cậy đầu vào. Một client có thể gửi length rất lớn hoặc không bao giờ gửi đủ payload. Server phải bảo vệ bộ nhớ và thời gian:

- Kiểm tra length ngay sau khi đọc đủ header.
- Từ chối length vượt `MAX_FRAME_SIZE` trước khi cấp phát buffer.
- Đặt read timeout và absolute deadline cho toàn frame.
- Giới hạn tổng bytes buffer theo connection và toàn server.
- Giới hạn số frame đang chờ xử lý và bounded queue.
- Đặt giới hạn số message/giây nếu workload cần rate control.
- Xử lý EOF giữa frame như protocol error.
- Không tiếp tục parse sau framing error nếu không có quy tắc resynchronization đáng tin cậy.

Không nên cấp phát `bytearray(payload_length)` trước khi xác minh length. Một header giả mạo có thể yêu cầu cấp phát lượng memory lớn và gây cạn tài nguyên.

## 15. Backpressure khi message đến nhanh hơn tốc độ xử lý

Parser có thể nhận frame nhanh hơn ứng dụng xử lý. Nếu cứ parse và đưa message vào queue vô hạn, bộ nhớ sẽ tăng dù framing chính xác.

Các biện pháp:

- Bounded queue cho message đã parse.
- Tạm ngừng đọc socket khi downstream queue đầy để TCP receive window tạo backpressure.
- Giới hạn số request đang xử lý đồng thời.
- Đặt deadline và cancellation cho tác vụ xử lý.
- Từ chối hoặc đóng connection khi vượt policy.
- Không giữ lock parser trong lúc chờ database hoặc xử lý nghiệp vụ dài.

Backpressure cần được thiết kế xuyên suốt: socket reader, parser, worker pool và downstream. Chỉ giới hạn parser buffer mà không giới hạn queue sau parser vẫn có thể làm cạn memory.

## 16. Dùng delimiter, length-prefix hay fixed-size trong thực tế?

Chọn fixed-size khi record luôn có kích thước xác định, chẳng hạn một frame telemetry cố định hoặc bản ghi thiết bị có schema ổn định. Chọn delimiter khi message là dòng văn bản, cần debug dễ và payload có quy tắc escaping rõ. Chọn length-prefix khi payload binary hoặc kích thước biến đổi, đặc biệt với RPC và giao thức có message type.

Một protocol có thể kết hợp nhiều cách:

```text
+---------+----------+-------------------+
| Type    | Length   | Payload           |
| 1 byte  | 4 bytes  | Length bytes      |
+---------+----------+-------------------+
```

Ví dụ header chứa message type cố định 1 byte và length 4 byte, sau đó là payload. Parser luôn đọc 5 byte header, kiểm tra type/length, rồi đọc payload. Cách này hỗ trợ nhiều loại message nhưng cần versioning và quy tắc tương thích.

## 17. Framing trong HTTP và các protocol khác

Các giao thức ứng dụng thực tế cũng phải định nghĩa framing:

- HTTP/1.1 dùng quy tắc start-line/header và xác định body theo semantics như `Content-Length` hoặc chunked transfer coding; không được tự đoán body kết thúc chỉ vì một lần `recv()` trả ít byte.
- HTTP/2 dùng frame header có length và stream identifier để multiplex nhiều stream trên một connection.
- Redis RESP dùng marker và length để biểu diễn kiểu dữ liệu, bulk string và array.
- Protocol dạng dòng như SMTP/IMAP có delimiter và quy tắc dot-stuffing hoặc framing tương ứng.
- RPC binary thường dùng length-prefix hoặc frame header có type/flags.

Khi dùng thư viện HTTP/RPC, hãy để parser chuẩn của thư viện xử lý framing. Không nên tự parse bằng cách tìm chuỗi `\r\n\r\n` rồi giả định phần còn lại của một lần đọc là toàn bộ body.

## 18. Kiểm thử framing parser

Parser cần được kiểm thử với các trường hợp bình thường và biên:

1. Một message đến trong một lần đọc.
2. Header bị chia thành từng byte qua nhiều lần đọc.
3. Payload bị chia thành nhiều chunk.
4. Nhiều message đến trong cùng một lần đọc.
5. Message rỗng nếu protocol cho phép.
6. Message có kích thước đúng bằng max.
7. Length lớn hơn max.
8. EOF trước header, giữa header và giữa payload.
9. Delimiter xuất hiện trong payload hoặc escape sequence sai.
10. Client gửi dữ liệu chậm hoặc ngừng giữa frame.
11. Nhiều writer đồng thời trên cùng connection.
12. Queue xử lý đầy và backpressure được kích hoạt.

Property-based hoặc fuzz testing có thể tạo các cách chia chunk ngẫu nhiên cho cùng một byte stream. Kết quả parser phải giống nhau bất kể TCP chia dữ liệu thành bao nhiêu lần đọc. Đây là cách hiệu quả để phát hiện giả định sai về packet/read boundary.

## 19. Những lỗi triển khai thường gặp

**“Một lần recv(4096) là một message.”** Sai. Nó chỉ trả tối đa 4096 byte hiện có; message có thể nhỏ hơn, lớn hơn hoặc nhiều message cùng lúc.

**“Một lần send() gửi hết buffer.”** Sai. send() có thể gửi một phần; dùng sendall() cho blocking socket hoặc quản lý write offset với non-blocking socket.

**“Delimiter không bao giờ xuất hiện trong payload.”** Không thể giả định nếu protocol không quy định escaping hoặc encoding.

**“Length field lớn thì cứ cấp phát theo length.”** Sai. Phải kiểm tra max frame, integer range và memory budget trước.

**“EOF nghĩa là message cuối đã hoàn chỉnh.”** Không đúng nếu protocol không định nghĩa EOF là delimiter; EOF giữa frame là truncation.

**“TCP giữ message order nên response luôn đúng thứ tự.”** TCP giữ thứ tự byte; ứng dụng xử lý song song có thể hoàn tất request khác thứ tự và cần correlation/reordering policy.

**“TLS record là framing của ứng dụng.”** Sai. TLS record bảo vệ dữ liệu ở tầng TLS; ứng dụng vẫn cần message framing riêng.

## 20. Checklist thiết kế và triển khai

Trước khi phát hành protocol TCP:

1. Chọn fixed-size, delimiter hoặc length-prefix theo đặc điểm payload.
2. Định nghĩa chính xác ranh giới message và header format.
3. Quy định byte order, encoding, delimiter/escape và length semantics.
4. Đặt maximum frame size và giới hạn buffer.
5. Xử lý partial read/write và nhiều frame trong một chunk.
6. Phân biệt EOF ở ranh giới frame với EOF giữa frame.
7. Đặt timeout/deadline cho header và toàn frame.
8. Chỉ có một reader/parser owner cho mỗi byte stream.
9. Serialize các frame khi nhiều tác vụ cùng gửi trên một connection.
10. Giới hạn queue và áp dụng backpressure khi ứng dụng xử lý chậm.
11. Kiểm thử chunking ngẫu nhiên, frame sai, EOF và slow client.
12. Version protocol và duy trì tương thích khi thay đổi schema.

TCP chỉ vận chuyển một chuỗi byte có thứ tự. Framing là trách nhiệm của giao thức ứng dụng: fixed-size xác định ranh giới bằng số byte, delimiter xác định bằng marker, còn length-prefix xác định bằng header độ dài. Một parser đúng phải chịu được dữ liệu bị chia nhỏ hoặc gộp lại tùy ý, xác thực kích thước trước khi cấp phát, xử lý EOF/lỗi rõ ràng và tạo backpressure khi downstream không theo kịp.
