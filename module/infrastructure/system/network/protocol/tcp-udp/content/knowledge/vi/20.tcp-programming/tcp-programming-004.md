# Giới hạn kích thước thông điệp và kiểm tra dữ liệu đầu vào

TCP cung cấp một luồng byte liên tục. Nó không biết ranh giới message của ứng dụng và không tự giới hạn kích thước một request theo ý nghĩa nghiệp vụ. Vì vậy, chương trình TCP phải tự định nghĩa framing, đặt giới hạn kích thước rõ ràng và kiểm tra dữ liệu trước khi cấp phát bộ nhớ hoặc xử lý.

Một lỗi phổ biến là đọc độ dài từ mạng rồi cấp phát ngay buffer theo giá trị đó. Client lỗi hoặc độc hại có thể gửi độ dài rất lớn, gửi header nhưng không gửi phần thân, hoặc gửi dữ liệu sai định dạng để làm server tiêu thụ RAM, CPU và worker. Cách xử lý an toàn là kiểm tra header và giới hạn trước, đọc đủ frame theo deadline, sau đó mới giải mã và xác thực nội dung ở tầng ứng dụng.

Sau bài học, bạn có thể:

- Giải thích vì sao TCP cần framing và vì sao một lần `recv()` không tương ứng một message.
- Đặt giới hạn tối đa/tối thiểu cho frame trước khi đọc phần thân.
- Xử lý partial read, partial write, EOF và frame bị cắt giữa chừng.
- Kiểm tra length field, integer overflow và độ dài tính theo byte.
- Xác thực encoding, cấu trúc, kiểu dữ liệu và ràng buộc nghiệp vụ.
- Dùng deadline, giới hạn kết nối và backpressure để chống giữ tài nguyên vô hạn.
- Viết parser TCP length-prefixed có giới hạn và xử lý lỗi rõ ràng.
- Chẩn đoán frame sai hoặc request quá lớn bằng log, Wireshark và tcpdump.

## 1. TCP không có ranh giới message

Ứng dụng có thể gọi `send()` nhiều lần, nhưng TCP chỉ truyền một chuỗi byte có thứ tự. TCP có thể gộp byte từ nhiều lần ghi vào cùng segment, chia một lần ghi thành nhiều segment hoặc giao byte cho ứng dụng qua nhiều lần `recv()`.

Ví dụ sender thực hiện:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

Receiver có thể đọc `HELLOWORLD` trong một lần `recv(1024)`, hoặc đọc thành `HEL`, `LOWO`, rồi `RLD`. Cả hai kết quả đều hợp lệ. Vì vậy, ứng dụng phải tự định nghĩa cách biết một message bắt đầu ở đâu và kết thúc ở đâu.

Các cách framing phổ biến:

- **Fixed-size:** mọi message có kích thước cố định đã biết trước.
- **Delimiter-based:** message kết thúc bằng delimiter, ví dụ newline; payload phải có quy tắc escape nếu có thể chứa delimiter.
- **Length-prefixed:** header cho biết số byte của phần thân tiếp theo.
- **Self-describing format:** định dạng có cấu trúc riêng, nhưng vẫn cần giới hạn độ dài và quy tắc kết thúc rõ ràng.

Length-prefixed framing phổ biến vì receiver biết cần đọc bao nhiêu byte sau khi nhận header. Tuy nhiên, length field đến từ mạng là dữ liệu không đáng tin; nó phải được kiểm tra trước khi dùng.

## 2. Định dạng frame có length prefix

Một giao thức đơn giản có thể dùng header 4 byte chứa độ dài payload theo network byte order (big-endian):

```text
TCP byte stream
+------------------------+-------------------------------+
| Length (32 bit, big-endian) | Payload (Length bytes)     |
+------------------------+-------------------------------+
| Length (32 bit)        | Payload tiếp theo ...         |
+------------------------+-------------------------------+
```

Ví dụ payload là chuỗi UTF-8 `PING`, độ dài là 4 byte. Sender gửi:

```text
00 00 00 04 50 49 4E 47
| length 4 |  P  I  N  G
```

Header length chỉ là một phần của framing. Giao thức cần quy định thêm:

- Độ dài tính bằng byte hay ký tự.
- Length có bao gồm header hay chỉ payload.
- Có cho phép payload rỗng không.
- Kích thước nhỏ nhất và lớn nhất.
- Phiên bản, kiểu message hoặc flags nếu cần.
- Hành vi khi length không hợp lệ hoặc frame bị cắt.

Trong ví dụ của bài học, length biểu thị số byte payload sau header, không tính 4 byte header. Payload rỗng bị từ chối để giao thức có quy tắc rõ ràng; một giao thức khác có thể cho phép length bằng 0 nếu có ý nghĩa cụ thể.

## 3. Đặt giới hạn trước khi cấp phát hoặc đọc payload

Giả sử server hỗ trợ payload tối đa 1 MiB. Khi nhận header, server phải kiểm tra:

\[
1 \leq length \leq 1{,}048{,}576
\]

Nếu length bằng 0 hoặc vượt giới hạn, server từ chối frame và thường đóng kết nối vì luồng byte có thể không còn đồng bộ với giao thức.

Không nên:

1. Đọc length từ socket.
2. Cấp phát `bytearray(length)` ngay.
3. Sau đó mới kiểm tra length có hợp lệ hay không.

Thứ tự đúng là:

1. Đọc đủ header có kích thước cố định.
2. Giải mã length theo đúng byte order.
3. Kiểm tra length nằm trong giới hạn đã cấu hình.
4. Chỉ sau đó mới đọc hoặc cấp phát phần thân.
5. Kiểm tra cấu trúc và nội dung payload sau khi nhận đủ frame.

```mermaid
flowchart TD
    A[Đọc đủ header] --> B[Giải mã length]
    B --> C{MIN <= length <= MAX?}
    C -->|Không| D[Từ chối frame và đóng kết nối]
    C -->|Có| E[Đọc đủ payload theo deadline]
    E --> F{Đã nhận đủ?}
    F -->|Không| G[EOF hoặc timeout: hủy frame]
    F -->|Có| H[Kiểm tra encoding và schema]
    H --> I{Hợp lệ?}
    I -->|Không| J[Từ chối request]
    I -->|Có| K[Chuyển cho logic ứng dụng]
```

Giới hạn phải được chọn theo nhu cầu thật. Message lớn hơn không mặc nhiên tốt hơn; nó làm tăng thời gian giữ socket, bộ nhớ, độ trễ và tác động của một client chậm.

## 4. Partial read, EOF và frame bị cắt

Một lần `recv(n)` chỉ trả tối đa `n` byte. Nó có thể trả ít hơn nếu hiện tại chỉ có một phần dữ liệu. Do đó, receiver phải lặp cho đến khi đủ header hoặc payload.

Ba trường hợp cần phân biệt:

- **EOF trước byte đầu tiên của header:** peer đóng kết nối giữa hai frame; đây có thể là kết thúc kết nối bình thường.
- **EOF giữa header:** frame bị cắt; giao thức không thể tiếp tục parse an toàn.
- **EOF giữa payload:** frame không hoàn chỉnh; không được chuyển phần dữ liệu đã nhận cho logic xử lý như một message hợp lệ.

Timeout cũng có thể xảy ra giữa header hoặc payload. Nếu giao thức không hỗ trợ tiếp tục frame sau timeout, hãy hủy request và đóng kết nối. Không nên giữ một phần frame vô thời hạn.

## 5. Ví dụ Python: đọc frame có giới hạn

Ví dụ dưới đây dùng header 4 byte, payload từ 1 byte đến 1 MiB và phân biệt EOF sạch giữa hai frame với EOF giữa frame:

```python
import socket
import struct

HEADER = struct.Struct("!I")
MIN_FRAME_SIZE = 1
MAX_FRAME_SIZE = 1 * 1024 * 1024


def recv_exact(sock: socket.socket, size: int, *, allow_clean_eof=False):
    chunks = []
    received = 0

    while received < size:
        chunk = sock.recv(size - received)
        if chunk == b"":
            if allow_clean_eof and received == 0:
                return None
            raise EOFError("connection closed in the middle of a frame")

        chunks.append(chunk)
        received += len(chunk)

    return b"".join(chunks)


def recv_frame(sock: socket.socket):
    raw_header = recv_exact(sock, HEADER.size, allow_clean_eof=True)
    if raw_header is None:
        return None  # EOF đúng ranh giới giữa hai frame

    (length,) = HEADER.unpack(raw_header)
    if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
        raise ValueError(f"invalid frame length: {length}")

    payload = recv_exact(sock, length)
    return payload
```

`recv_frame()` chỉ trả `None` khi peer đóng kết nối trước khi bắt đầu header tiếp theo. Nếu peer đóng giữa header hoặc payload, hàm ném `EOFError`. Ứng dụng server nên bắt lỗi, ghi metric phù hợp và đóng socket để tránh tiếp tục parse một stream đã sai framing.

Hàm mẫu chưa đặt deadline. Trong production, cần áp dụng deadline tổng thể cho việc đọc cả header và payload; nếu đặt timeout mới cho mỗi lần `recv()`, peer có thể gửi từng byte chậm để giữ kết nối lâu hơn dự kiến.

## 6. Ví dụ Python: gửi frame

Sender phải kiểm tra giới hạn trước khi đóng gói length và gửi header cùng payload:

```python
def send_frame(sock: socket.socket, payload: bytes) -> None:
    length = len(payload)
    if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
        raise ValueError("payload length outside protocol limits")

    sock.sendall(HEADER.pack(length) + payload)
```

`len(payload)` với Python `bytes` là số byte, phù hợp với length field của giao thức. Nếu dữ liệu ban đầu là `str`, phải encode trước rồi mới tính độ dài:

```python
text = "Xin chào"
payload = text.encode("utf-8")
send_frame(sock, payload)
```

Không dùng `len(text)` làm độ dài byte vì số ký tự Unicode có thể khác số byte UTF-8. Receiver cần decode sau khi đã nhận đủ payload.

## 7. Kiểm tra integer overflow và phép tính kích thước

Length field thường là số nguyên không dấu 16 hoặc 32 bit. Trong một số ngôn ngữ, phép tính kích thước có thể overflow trước khi chương trình kiểm tra giới hạn.

Ví dụ nguy hiểm trong ngôn ngữ dùng số nguyên cố định:

```text
total = header_size + attacker_controlled_length
allocate(total)
```

Nếu phép cộng overflow, `total` có thể trở thành số nhỏ hoặc số âm; chương trình có thể cấp phát buffer sai kích thước rồi ghi dữ liệu vượt giới hạn.

Nguyên tắc an toàn:

- Parse length vào kiểu số nguyên đủ rộng và không dấu nếu phù hợp.
- Kiểm tra `length <= MAX_FRAME_SIZE` trước khi cộng header hoặc cấp phát.
- Khi tính `header_size + length`, dùng checked arithmetic hoặc kiểm tra `length <= MAX_TOTAL - header_size` trước.
- Không ép một số lớn xuống kiểu nhỏ hơn trước khi xác minh phạm vi.
- Kiểm tra offset và `offset + fragment_length` không vượt tổng kích thước.
- Trong Python, số nguyên không overflow theo kiểu fixed-width nhưng vẫn có thể gây cấp phát khổng lồ; giới hạn vẫn bắt buộc.

Với header 32 bit, giá trị tối đa có thể là gần 4 GiB. Giao thức không nên chấp nhận toàn bộ miền biểu diễn chỉ vì trường length có thể mã hóa nó. Giới hạn ứng dụng thường nhỏ hơn nhiều.

## 8. Giới hạn độ sâu và độ phức tạp của payload

Kiểm tra length frame chỉ giới hạn tổng byte. Payload có thể chứa cấu trúc lồng nhau hoặc dữ liệu nén khiến chi phí xử lý vượt xa kích thước truyền.

Ví dụ:

- JSON lồng quá sâu có thể gây tiêu thụ CPU/stack hoặc lỗi parser.
- Một danh sách có hàng triệu phần tử nhỏ có thể tạo nhiều object và tốn RAM hơn kích thước JSON gốc.
- Dữ liệu nén nhỏ có thể giải nén thành lượng dữ liệu rất lớn.
- Regex hoặc parser có độ phức tạp cao có thể tiêu tốn CPU bất thường với input được chế tạo.
- Một message chứa hàng nghìn trường hoặc key trùng có thể tạo cách diễn giải khác nhau giữa các thành phần.

Vì vậy, đặt thêm giới hạn theo định dạng:

- Số phần tử tối đa trong array/list.
- Số trường tối đa trong object/map.
- Độ dài tối đa của key, string và binary field.
- Độ sâu lồng nhau tối đa.
- Kích thước sau giải nén và tỷ lệ giải nén tối đa.
- Thời gian parse hoặc xử lý tối đa.
- Số request đồng thời đang parse trên mỗi kết nối và toàn server.

Nếu dùng compression, hãy giới hạn cả compressed size và decompressed size. Không giải nén toàn bộ vào RAM trước khi kiểm tra kích thước đầu ra hoặc áp dụng streaming decompression có quota.

## 9. Kiểm tra encoding và cấu trúc dữ liệu

Sau khi nhận đủ frame, server cần kiểm tra encoding và định dạng trước khi chuyển dữ liệu đến logic nghiệp vụ.

Với UTF-8, decode nghiêm ngặt để phát hiện byte sequence không hợp lệ:

```python
try:
    text = payload.decode("utf-8", errors="strict")
except UnicodeDecodeError as exc:
    raise ValueError("payload is not valid UTF-8") from exc
```

Không nên âm thầm dùng `errors="ignore"` cho dữ liệu điều khiển hoặc định danh. Việc bỏ byte lỗi có thể làm hai thành phần diễn giải cùng payload theo cách khác nhau.

Nếu payload là JSON:

```python
import json

try:
    value = json.loads(text)
except (json.JSONDecodeError, RecursionError) as exc:
    raise ValueError("invalid JSON payload") from exc

if not isinstance(value, dict):
    raise ValueError("top-level JSON value must be an object")
```

Đây mới là bước cú pháp. Server còn phải kiểm tra schema, kiểu và miền giá trị. Với dữ liệu nhạy cảm, cần quy định cách xử lý key trùng để tránh parser và downstream service hiểu khác nhau; có thể từ chối object có key lặp thay vì chấp nhận quy tắc “key cuối thắng” một cách ngầm định.

## 10. Kiểm tra schema và ngữ nghĩa

Kiểm tra schema xác định dữ liệu có đúng cấu trúc mà giao thức mong đợi hay không. Kiểm tra ngữ nghĩa xác định giá trị có hợp lệ trong ngữ cảnh nghiệp vụ hay không.

Ví dụ một request JSON:

```json
{
  "type": "set_temperature",
  "request_id": "b83a7c12-1a34-4c8d-a291-0b2e8f0d3c51",
  "temperature_c": 22.5
}
```

Các kiểm tra có thể gồm:

- `type` phải là chuỗi thuộc tập lệnh được hỗ trợ.
- `request_id` phải có định dạng hợp lệ và không vượt giới hạn độ dài.
- `temperature_c` phải là số hữu hạn, không phải NaN hoặc infinity.
- Giá trị nhiệt độ phải nằm trong miền mà thiết bị hỗ trợ.
- Không chấp nhận trường bắt buộc bị thiếu.
- Quyết định rõ có từ chối trường không được biết hay cho phép extension.
- Không dùng giá trị client gửi để tự quyết định quyền truy cập.

Ví dụ kiểm tra đơn giản:

```python
import math
import uuid


def validate_request(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("request must be a JSON object")

    allowed = {"type", "request_id", "temperature_c"}
    required = allowed
    if set(value) != required:
        raise ValueError("missing or unexpected fields")

    if value["type"] != "set_temperature":
        raise ValueError("unsupported request type")

    if not isinstance(value["request_id"], str):
        raise ValueError("request_id must be a string")
    uuid.UUID(value["request_id"])

    temperature = value["temperature_c"]
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
        raise ValueError("temperature_c must be numeric")
    if isinstance(temperature, float) and not math.isfinite(temperature):
        raise ValueError("temperature_c must be finite")
    if not -20 <= temperature <= 80:
        raise ValueError("temperature_c outside supported range")

    return value
```

Ví dụ này dùng một miền nhiệt độ minh họa; ứng dụng phải thay bằng giới hạn thật của thiết bị. Python coi `bool` là kiểu con của `int`, nên kiểm tra `isinstance(value, bool)` riêng để tránh chấp nhận `True` như số 1.

## 11. Kiểm tra độ dài theo byte, ký tự và trường lặp

Một chuỗi Unicode có thể có số ký tự khác số byte khi mã hóa UTF-8. Length trong frame phải được định nghĩa nhất quán, thông thường là số byte trên wire.

Ví dụ:

```python
text = "café"
print(len(text))                 # số code point trong chuỗi Python
print(len(text.encode("utf-8"))) # số byte truyền đi
```

Nếu sender ghi độ dài ký tự nhưng receiver đọc số byte, framing sẽ lệch. Quy tắc nên là encode trước, tính byte length trên payload đã encode, sau đó đóng gói length.

Với trường lặp hoặc nested list, cần giới hạn số lượng phần tử. Chỉ giới hạn tổng frame size chưa chắc đủ nếu mỗi phần tử nhỏ tạo object hoặc chi phí parse lớn. Cũng cần kiểm tra trường bắt buộc, trường trùng và các giá trị enum để tránh parser nhận dữ liệu mà logic nghiệp vụ không hiểu.

## 12. Deadline và chống slowloris

Một client có thể gửi header hợp lệ rồi gửi payload rất chậm, ví dụ một byte mỗi vài giây. Nếu server chỉ đặt timeout cho từng lần `recv()`, client có thể giữ socket và worker rất lâu bằng cách gửi một byte trước mỗi lần timeout.

Nên dùng deadline tuyệt đối cho toàn bộ frame:

\[
remaining = deadline - monotonic\_now()
\]

Trước mỗi lần đọc, tính thời gian còn lại và không cho phép thao tác vượt deadline. Ngoài ra, giới hạn tốc độ tối thiểu hoặc thời gian hoàn tất frame nếu giao thức và workload yêu cầu.

Ví dụ helper đọc frame với deadline tổng thể:

```python
import socket
import time


def recv_exact_until(sock, size, deadline):
    chunks = []
    received = 0
    previous_timeout = sock.gettimeout()

    try:
        while received < size:
            remaining_time = deadline - time.monotonic()
            if remaining_time <= 0:
                raise TimeoutError("frame deadline exceeded")

            sock.settimeout(remaining_time)
            chunk = sock.recv(size - received)
            if chunk == b"":
                raise EOFError("connection closed before frame completed")

            chunks.append(chunk)
            received += len(chunk)

        return b"".join(chunks)
    finally:
        sock.settimeout(previous_timeout)
```

Gọi hàm cho header và payload với cùng deadline, không tạo deadline mới sau khi đọc header:

```python
deadline = time.monotonic() + 5.0
raw_header = recv_exact_until(sock, HEADER.size, deadline)
(length,) = HEADER.unpack(raw_header)
if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
    raise ValueError("invalid frame length")
payload = recv_exact_until(sock, length, deadline)
```

Đoạn minh họa trên giả định frame phải hoàn tất trong 5 giây tính từ khi bắt đầu đọc header. Trong server nhiều luồng, không nên thay đổi timeout của cùng một socket từ nhiều thread đồng thời; một thành phần sở hữu socket cần điều phối I/O và deadline.

## 13. Backpressure và giới hạn tài nguyên ở server

Giới hạn frame là cần thiết nhưng chưa đủ. Một client có thể gửi nhiều frame hợp lệ liên tục để chiếm CPU hoặc làm đầy queue nội bộ. Server cần ngân sách tài nguyên ở nhiều cấp:

- **Per-frame:** kích thước tối đa, số trường và độ sâu cấu trúc.
- **Per-connection:** tổng byte đang đọc, số request đang xử lý, idle timeout và frame deadline.
- **Per-client:** giới hạn tốc độ, số kết nối và concurrency.
- **Global:** tổng kết nối, tổng bộ nhớ buffer, số worker và độ dài queue.
- **Downstream:** giới hạn thời gian gọi database/API và số tác vụ đang chờ.

Backpressure giúp ngăn upstream tiếp tục gửi nhanh hơn khả năng xử lý. Có thể tạm dừng đọc socket, giới hạn số request đang xử lý hoặc từ chối sớm khi queue đầy. Tuy nhiên, nếu không đọc TCP trong thời gian dài, receive buffer kernel sẽ đầy và TCP receive window có thể giảm, khiến sender chậm lại. Đây là phản ứng flow control của TCP; nó không thay thế giới hạn ứng dụng.

Đừng dùng queue vô hạn để tách receive loop khỏi worker. Queue vô hạn chỉ chuyển vấn đề từ socket buffer sang RAM của tiến trình. Dùng queue có giới hạn và quy định rõ khi đầy: chờ có deadline, từ chối request, giảm tốc hoặc đóng kết nối.

## 14. Không tin dữ liệu chỉ vì TCP đã giao đủ byte

TCP bảo đảm byte stream được giao theo thứ tự và retransmit dữ liệu chưa được xác nhận trong kết nối đang hoạt động. Điều đó không có nghĩa payload hợp lệ hoặc đáng tin cậy.

Server vẫn phải xem mọi byte từ peer là input không tin cậy, kể cả khi:

- TCP handshake đã thành công.
- Checksum TCP hợp lệ.
- Toàn bộ frame đã được nhận.
- Client nằm trong mạng nội bộ.
- Kết nối dùng TLS.

TLS bảo vệ kênh truyền và xác thực peer theo cấu hình chứng chỉ, nhưng không thay thế kiểm tra schema hoặc quyền nghiệp vụ. Một client đã xác thực vẫn có thể gửi request quá lớn, sai định dạng hoặc yêu cầu thao tác mà nó không được phép thực hiện.

Phân biệt ba lớp:

1. **Transport integrity/reliability:** TCP giao byte theo thứ tự và kiểm tra lỗi truyền ở mức checksum.
2. **Message validity:** framing, encoding, schema, kiểu và giới hạn dữ liệu có hợp lệ không.
3. **Authorization/business rules:** peer có quyền thực hiện thao tác và giá trị có phù hợp nghiệp vụ không.

## 15. Xử lý lỗi parser nhất quán

Khi frame không hợp lệ, server cần phản ứng nhất quán. Nếu length sai, header bị cắt hoặc framing không thể đồng bộ, thường nên đóng kết nối. Nếu frame hoàn chỉnh nhưng nội dung sai schema, giao thức có thể trả lỗi ứng dụng rồi tiếp tục hoặc đóng kết nối tùy chính sách.

Không nên tìm kiếm byte ngẫu nhiên trong stream để “đồng bộ lại” sau length sai trừ khi giao thức có magic marker, checksum/MAC và thuật toán resynchronization được thiết kế rõ ràng. Việc tự quét có thể khiến payload độc hại bị hiểu nhầm thành header mới.

Log nên ghi:

- Loại lỗi và giai đoạn: header, length, payload, decode hay schema.
- Kích thước khai báo và giới hạn áp dụng.
- ID kết nối/request đã được tạo an toàn.
- Thời gian nhận frame và thời điểm timeout.
- Số byte đã nhận, không ghi payload nhạy cảm mặc định.

Tránh log toàn bộ input từ client; payload có thể chứa bí mật, dữ liệu cá nhân hoặc chuỗi điều khiển log. Dùng sampling và rate limit để tránh log storm khi có tấn công.

## 16. Kiểm tra bằng Wireshark và tcpdump

Wireshark có thể hiển thị TCP stream, sequence number, payload length và retransmission. Một số display filter hữu ích:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
tcp.analysis.zero_window
tcp.flags.reset == 1
```

Để điều tra message quá lớn hoặc bị gửi dở:

1. Chọn TCP stream đúng và theo dõi chiều client-to-server.
2. Xem tổng byte payload đã đến và thời điểm kết nối bị reset/đóng.
3. So sánh thời điểm app log báo frame timeout với khoảng trống trong stream.
4. Kiểm tra sender có gửi length lớn bất thường ngay ở header hay không.
5. Xem server có quảng bá receive window nhỏ/zero do không đọc kịp không.
6. Đối chiếu packet capture với log parser: `declared_length`, `received_bytes`, `max_frame_size` và `deadline`.

Trên Linux, có thể lưu capture:

```bash
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w tcp-frame-validation.pcap
```

Packet capture không tự biết message framing riêng của ứng dụng trừ khi có dissector hoặc decode thủ công. TCP segment có thể chia header 4 byte thành nhiều packet; hãy dùng TCP stream reassembly để xem byte liên tục.

## 17. Checklist kiểm tra input trước khi xử lý

| Lớp kiểm tra | Câu hỏi cần trả lời | Hành động khi không hợp lệ |
|---|---|---|
| TCP stream | Có EOF hoặc reset giữa frame không? | Hủy frame, đóng hoặc xử lý lỗi kết nối |
| Framing | Header đủ byte và length đúng byte order không? | Từ chối frame và đóng kết nối |
| Size | Length nằm trong min/max và quota không? | Từ chối trước khi cấp phát/đọc payload |
| Time | Frame hoàn tất trong deadline không? | Hủy request và giải phóng trạng thái |
| Encoding | UTF-8 hoặc encoding giao thức có hợp lệ không? | Từ chối payload |
| Syntax | JSON/protobuf/custom format parse được không? | Trả lỗi định dạng theo giao thức |
| Schema | Đủ trường, đúng kiểu, không có cấu trúc vượt giới hạn? | Từ chối request |
| Semantics | Giá trị nằm trong miền hợp lệ? | Trả lỗi nghiệp vụ |
| Authorization | Peer có quyền thực hiện hành động? | Từ chối và ghi audit phù hợp |
| Resource | Connection, queue, CPU và memory còn quota? | Backpressure, rate limit hoặc đóng kết nối |

## 18. Những nhầm lẫn thường gặp

- **“TCP tự biết message dài bao nhiêu.”** TCP chỉ cung cấp byte stream; ứng dụng phải định nghĩa framing.
- **“Đọc length 32 bit rồi cấp phát là đủ.”** Length là input không tin cậy; phải kiểm tra min/max và quota trước.
- **“Giới hạn frame 1 MiB nghĩa server chỉ dùng 1 MiB.”** Nhiều kết nối đồng thời, buffer, object và queue có thể làm bộ nhớ tổng lớn hơn nhiều.
- **“Một lần recv trả ít byte là lỗi.”** Partial read là hành vi bình thường của TCP.
- **“EOF giữa payload có thể xử lý phần đã nhận như request hoàn chỉnh.”** Frame bị cắt không phải message hợp lệ.
- **“len(string) là độ dài byte gửi qua TCP.”** Cần encode trước và tính độ dài trên byte sequence.
- **“JSON parse thành công nghĩa request hợp lệ.”** Còn cần schema, miền giá trị, quyền và giới hạn độ phức tạp.
- **“Timeout cho từng recv ngăn slowloris.”** Peer có thể gửi từng byte trước mỗi timeout; cần deadline tổng thể.
- **“TLS loại bỏ nhu cầu validate input.”** TLS bảo vệ kênh, không bảo đảm nội dung hợp lệ hoặc được phép.
- **“Queue vô hạn tránh mất request.”** Queue vô hạn có thể làm tiến trình cạn bộ nhớ; cần backpressure và quota.

## 19. Ghi nhớ

TCP là byte stream nên ứng dụng phải tự định nghĩa framing. Với length-prefixed frame, hãy đọc đủ header, giải mã length, kiểm tra giới hạn trước khi đọc payload hoặc cấp phát bộ nhớ, rồi mới parse nội dung. Partial read là bình thường; EOF hoặc timeout giữa frame làm message không hoàn chỉnh và cần được hủy theo chính sách.

Giới hạn tổng byte chưa đủ: cần kiểm soát độ sâu, số trường, số phần tử, kích thước sau giải nén, thời gian parse, số kết nối và queue. Dùng deadline tuyệt đối để chống client gửi nhỏ giọt, backpressure và quota để giữ tài nguyên hữu hạn. TCP hoặc TLS không làm input trở nên đáng tin; server vẫn phải kiểm tra encoding, schema, ngữ nghĩa và quyền trước khi thực hiện thao tác.
