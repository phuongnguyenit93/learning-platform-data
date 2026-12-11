# Một lần write không tương ứng một lần read

TCP cung cấp một **luồng byte liên tục** giữa hai endpoint. Nó bảo đảm byte được chuyển đến ứng dụng nhận theo đúng thứ tự trong phạm vi kết nối, nhưng không giữ ranh giới của từng lần ứng dụng gọi `write()`, `send()` hoặc `sendall()`. Vì vậy, một lần ghi ở bên gửi có thể được đọc thành nhiều lần ở bên nhận; ngược lại, nhiều lần ghi có thể được gom lại và xuất hiện trong một lần đọc.

Đây là đặc tính cốt lõi của TCP, không phải lỗi mạng. Ứng dụng phải tự định nghĩa cách nhận biết điểm kết thúc của từng thông điệp (message framing). Nếu giả định mỗi lần `send()` sẽ tạo đúng một lần `recv()`, chương trình có thể đọc thiếu dữ liệu, ghép nhầm hai thông điệp hoặc bị treo khi chờ phần còn lại.

## 1. TCP là byte stream, không phải message transport

Khi ứng dụng ghi dữ liệu vào socket TCP, hệ điều hành đưa byte vào bộ đệm gửi của socket. TCP đánh số từng byte bằng sequence number, chia dữ liệu thành các segment phù hợp với điều kiện truyền, gửi chúng qua IP và xử lý ACK/retransmission. Ở đầu nhận, TCP sắp xếp byte theo thứ tự, loại bỏ dữ liệu trùng và đưa luồng byte vào bộ đệm nhận.

Ứng dụng đọc từ bộ đệm bằng `read()` hoặc `recv()`. Lời gọi đọc trả về số byte hiện có theo khả năng của API và kích thước buffer; nó không biết ứng dụng bên gửi đã gọi `write()` bao nhiêu lần.

```mermaid
flowchart LR
    A[Ứng dụng gửi] -->|write A| B[Socket send buffer]
    A -->|write B| B
    B --> C[TCP: byte sequence, segmentation]
    C --> D[IP và mạng]
    D --> E[TCP nhận: sắp xếp, loại byte trùng]
    E --> F[Socket receive buffer]
    F -->|read 1| G[Ứng dụng nhận]
    F -->|read 2| G
```

Các lần ghi chỉ là ranh giới trong API của tiến trình gửi. Khi dữ liệu đã đi vào TCP, giao thức xử lý một luồng byte liên tục. Phía nhận có thể quan sát cùng chuỗi byte nhưng không thể suy ra chính xác vị trí các lần `write()` ban đầu.

## 2. Vì sao một lần write có thể thành nhiều lần read?

Giả sử ứng dụng gửi một thông điệp dài 10.000 byte bằng một lần `sendall()`. Ứng dụng nhận gọi `recv(1024)`. Mỗi lần `recv()` chỉ có thể lấy tối đa 1024 byte, nên receiver cần nhiều lần đọc để lấy hết thông điệp.

```text
Sender:
  sendall(10,000 bytes)

Receiver:
  recv(1024) -> 1024 bytes
  recv(1024) -> 1024 bytes
  recv(1024) -> 1024 bytes
  ...
  recv(1024) -> phần byte còn lại
```

Ngay cả khi buffer nhận lớn hơn 10.000 byte, một lần `recv()` vẫn không phải lời hứa rằng toàn bộ 10.000 byte sẽ được trả về. Nó có thể trả về ít hơn vì dữ liệu chưa đến đủ, socket được đánh thức khi một phần dữ liệu sẵn sàng hoặc API có các quy tắc riêng về blocking/non-blocking.

Trong socket TCP dạng blocking, `recv(n)` thường chờ đến khi có ít nhất một byte, peer đóng kết nối hoặc xảy ra lỗi; nó không mặc định chờ đủ `n` byte. Trong non-blocking mode, nếu chưa có dữ liệu, lời gọi có thể trả lỗi tạm thời như `EWOULDBLOCK`/`EAGAIN` (tùy API và hệ điều hành). Ứng dụng phải tiếp tục đọc khi socket sẵn sàng.

## 3. Vì sao nhiều lần write có thể thành một lần read?

Giả sử sender gọi `send()` ba lần với ba phần dữ liệu ngắn. TCP có thể đưa các byte liên tiếp vào cùng luồng, và receiver gọi `recv()` với buffer đủ lớn có thể nhận được tất cả trong một lần đọc.

```text
Sender:                         Receiver:
send(b"HELLO")                  recv(1024)
send(b"WORLD")       ------>    -> b"HELLOWORLD!"
send(b"!")
```

Receiver cũng có thể nhận `b"HELLO"` ở lần đọc đầu và `b"WORLD!"` ở lần đọc sau. Cả hai cách đều hợp lệ. Ranh giới đọc phụ thuộc thời điểm dữ liệu đến, bộ đệm, cách scheduler đánh thức tiến trình và kích thước buffer, không phụ thuộc một-một vào số lần gửi.

| Các lần ghi ở sender | Những kết quả đọc hợp lệ ở receiver |
| --- | --- |
| `A` | `A` hoặc nhiều phần nhỏ ghép lại theo thứ tự |
| `A`, rồi `B` | `AB`; hoặc `A` rồi `B`; hoặc `A` rồi `B` bị chia thành nhiều lần đọc |
| `A`, `B`, `C` | `ABC`; `A` rồi `BC`; `AB` rồi `C`; hoặc nhiều phân đoạn khác miễn giữ đúng thứ tự byte |

TCP không làm mất thứ tự byte, nhưng không cam kết ranh giới message. Receiver phải dùng quy tắc framing của giao thức ứng dụng để biết một thông điệp kết thúc ở đâu.

## 4. Segment TCP cũng không tương ứng một-một với write/read

Có ba lớp ranh giới cần phân biệt:

| Ranh giới | Ai quyết định? | Có được TCP giữ nguyên ở đầu nhận? |
| --- | --- | --- |
| Lần gọi `write()`/`send()` | Ứng dụng và socket API | Không |
| TCP segment / IP packet | TCP, IP và điều kiện đường truyền | Không; receiver tái lắp thành byte stream |
| Lần gọi `read()`/`recv()` | Ứng dụng nhận và trạng thái buffer/API | Không tương ứng với write hay segment |

Một lần ghi lớn có thể được chia thành nhiều TCP segment do MSS, MTU/PMTU, cửa sổ gửi hoặc điều kiện truyền. Nhiều lần ghi nhỏ có thể được gom trước khi gửi hoặc được truyền trong các segment liên tiếp. Ở phía nhận, TCP sắp xếp byte theo sequence number rồi cung cấp luồng dữ liệu cho ứng dụng.

Các cơ chế như Nagle algorithm, delayed ACK, TCP segmentation offload (TSO/GSO) và receive coalescing có thể ảnh hưởng thời điểm hoặc cách packet xuất hiện trong capture. Chúng không thay đổi cam kết của TCP rằng ứng dụng nhận một byte stream có thứ tự, không có message boundary.

## 5. Minh họa lỗi khi giả định một send tương ứng một recv

Đoạn mã sau dễ mắc lỗi:

```python
# Cách làm không an toàn
message = client.recv(1024)
process_message(message)
```

Nếu thông điệp thực tế dài 2.000 byte, `recv(1024)` có thể chỉ trả về 1024 byte đầu. Ứng dụng xử lý phần dữ liệu chưa hoàn chỉnh như một thông điệp đầy đủ. Nếu sender gửi hai thông điệp ngắn liên tiếp, một lần `recv()` cũng có thể trả cả hai thông điệp ghép liền nhau; ứng dụng khi đó có thể xử lý nhầm chúng như một message.

Ví dụ lỗi khác là dùng một vòng lặp `recv()` cho đến khi đủ một buffer cố định, trong khi giao thức không quy định thông điệp có độ dài đó. Receiver có thể chờ mãi vì sender đã gửi xong message ngắn hơn nhưng vẫn giữ kết nối mở.

Giải pháp là xác định framing ở tầng ứng dụng trước khi đọc. Receiver cần biết nó đang chờ bao nhiêu byte, dấu kết thúc nào, hoặc điều kiện nào xác định thông điệp đã hoàn tất.

## 6. Các cách đóng khung thông điệp (message framing)

Có một số mẫu phổ biến. Hãy chọn cách phù hợp với định dạng dữ liệu, khả năng mở rộng và yêu cầu tương thích.

### 6.1. Độ dài cố định

Mọi message có cùng kích thước, ví dụ một bản ghi nhị phân luôn dài 64 byte. Receiver đọc đúng 64 byte cho mỗi message.

**Ưu điểm:** đơn giản, dễ phân tích và không cần delimiter.

**Hạn chế:** lãng phí nếu nội dung ngắn; khó mở rộng khi cấu trúc bản ghi thay đổi.

### 6.2. Dấu phân cách (delimiter)

Message kết thúc bằng một ký tự hoặc chuỗi byte đặc biệt, ví dụ newline `\n` trong giao thức văn bản. Receiver tích lũy byte cho đến khi thấy delimiter.

**Ưu điểm:** dễ đọc và thuận tiện cho giao thức dòng văn bản.

**Hạn chế:** phải quy định cách escape nếu nội dung có thể chứa delimiter; message lớn cần buffer tích lũy và giới hạn kích thước.

### 6.3. Tiền tố độ dài (length prefix)

Mỗi message bắt đầu bằng một header có độ dài cố định chứa số byte của payload theo sau. Ví dụ, 4 byte đầu là số nguyên unsigned 32-bit theo network byte order, tiếp theo là đúng số byte payload.

**Ưu điểm:** hỗ trợ payload nhị phân tùy ý và receiver biết chính xác cần đọc bao nhiêu byte.

**Hạn chế:** hai phía phải thống nhất kích thước header, byte order và giới hạn payload; receiver phải kiểm tra length trước khi cấp phát buffer.

### 6.4. Đóng kết nối để báo kết thúc

Một ứng dụng có thể dùng EOF (peer đóng chiều gửi) để đánh dấu kết thúc dữ liệu. Cách này phù hợp với một luồng dữ liệu có một lần kết thúc, chẳng hạn gửi một file rồi đóng chiều gửi. Nó không phù hợp khi cần nhiều message độc lập trên cùng một kết nối lâu dài.

| Cách framing | Phù hợp với | Điều cần kiểm soát |
| --- | --- | --- |
| Độ dài cố định | Bản ghi có cấu trúc cố định | Phiên bản và kích thước bản ghi |
| Delimiter | Văn bản theo dòng | Escape, encoding và kích thước tối đa |
| Length prefix | Payload nhị phân hoặc message có độ dài thay đổi | Byte order, độ dài header, giới hạn payload |
| EOF | Một luồng dữ liệu kết thúc một lần | Phân biệt half-close và đóng hoàn toàn |

## 7. Đọc đủ số byte với socket API

Khi đã biết cần nhận chính xác `n` byte, ứng dụng nên lặp lại `recv()` cho đến khi đủ. Ví dụ Python:

```python
def recv_exact(sock, size):
    """Đọc đủ size byte; báo lỗi nếu peer đóng trước khi đủ."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Peer closed before the expected bytes arrived")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

Hàm này giả định socket đang ở chế độ blocking và có timeout phù hợp nếu ứng dụng cần giới hạn thời gian chờ. Với non-blocking socket hoặc event loop, cần xử lý trạng thái chưa sẵn sàng và tiếp tục khi socket có thể đọc.

Để gửi đủ byte, Python cung cấp `sendall()`:

```python
sock.sendall(payload)
```

`sendall()` lặp việc gửi cho đến khi toàn bộ payload được chấp nhận bởi socket API hoặc xảy ra exception. Nó không chứng minh peer đã nhận hoặc xử lý dữ liệu; xác nhận đó cần ACK TCP hoặc phản hồi tầng ứng dụng tùy điều cần biết.

## 8. Ví dụ framing bằng length prefix

Ví dụ sau dùng header 4 byte, biểu diễn độ dài payload bằng unsigned integer theo network byte order (`!I`). Receiver đọc đủ header, giải mã độ dài, kiểm tra giới hạn rồi đọc đủ payload.

```python
import struct

MAX_MESSAGE_SIZE = 1_000_000

def send_message(sock, payload):
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Message is too large")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("Connection closed in the middle of a message")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_SIZE:
        raise ValueError("Peer announced an oversized message")

    return recv_exact(sock, length)
```

Một lần `send_message()` có thể được receiver xử lý qua nhiều lần `recv()` bên trong `recv_exact()`. Ngược lại, nếu sender gọi `send_message()` nhiều lần liên tiếp, receiver có thể đọc header và payload của nhiều message trong cùng một lần `recv()` ở tầng socket; hàm framing vẫn tách chúng ra theo length prefix.

Trong hệ thống thực tế, cần thống nhất cách xử lý message length bằng 0, giới hạn tổng bộ nhớ, timeout, lỗi giữa chừng và phiên bản giao thức. Không cấp phát buffer theo một length chưa kiểm tra do peer gửi, vì điều đó có thể dẫn đến tiêu thụ bộ nhớ quá mức.

## 9. Ví dụ framing bằng delimiter

Với giao thức văn bản theo dòng, newline có thể đánh dấu kết thúc message. Receiver cần tích lũy dữ liệu vì một lần `recv()` có thể chỉ trả nửa dòng hoặc nhiều dòng cùng lúc.

```python
def iter_lines(sock, max_buffer=65536):
    buffer = bytearray()

    while True:
        chunk = sock.recv(4096)
        if not chunk:
            if buffer:
                raise EOFError("Peer closed with an incomplete final line")
            return

        buffer.extend(chunk)
        while True:
            newline = buffer.find(b"\n")
            if newline < 0:
                break
            if newline > max_buffer:
                raise ValueError("Line exceeds maximum allowed size")

            line = bytes(buffer[:newline])
            del buffer[:newline + 1]
            yield line

        if len(buffer) > max_buffer:
            raise ValueError("Line exceeds maximum allowed size")
```

Ví dụ này minh họa việc tách nhiều dòng từ một luồng byte. Giao thức thực tế cần quy định encoding, cách xử lý `\r\n`, escape, dòng cuối không có newline và giới hạn độ dài. Với dữ liệu nhị phân tùy ý, length prefix thường dễ kiểm soát hơn delimiter đơn giản.

## 10. Partial write cũng cần được xử lý

Chiều gửi cũng có thể không ghi hết dữ liệu trong một lần gọi. Với các API như `send()` trong socket non-blocking hoặc các lời gọi hệ thống mức thấp, giá trị trả về có thể nhỏ hơn số byte yêu cầu. Ứng dụng phải tiếp tục gửi phần còn lại khi socket sẵn sàng.

Mã giả cho một vòng gửi:

```text
offset = 0
while offset < payload_length:
    n = send(socket, payload[offset:])
    if n > 0:
        offset += n
    else if socket_would_block:
        wait_until_writable(socket)
    else:
        handle_error()
```

Với Python blocking socket, `sendall()` thường là lựa chọn đơn giản để gửi toàn bộ buffer hoặc nhận exception. Với non-blocking I/O, event loop hoặc thư viện bất đồng bộ, cần quản lý offset và tiếp tục ghi khi socket writable. Dù gửi một phần hay toàn bộ, TCP vẫn chỉ chuyển byte stream; nó không tạo ranh giới message.

## 11. Quan sát write/read và segment trong packet capture

Packet capture cho thấy các TCP segment, sequence number, ACK và payload length. Nó không trực tiếp cho biết ứng dụng đã gọi `write()` hoặc `recv()` bao nhiêu lần.

Wireshark có thể giúp theo dõi một stream:

```text
# Chọn một TCP stream
tcp.stream eq 0

# Chỉ hiển thị segment có payload
tcp.len > 0
```

Trong Wireshark, chọn **Follow → TCP Stream** để xem byte stream đã tái lắp ghép theo thứ tự. Cửa sổ này hữu ích để kiểm tra nội dung ứng dụng, nhưng không khôi phục ranh giới của các lần write/read gốc.

Trên Linux, có thể bắt lưu lượng và xem socket:

```bash
# Bắt lưu lượng TCP trên cổng thử nghiệm
sudo tcpdump -nn -i any 'tcp port 9000' -w stream.pcap

# Xem socket TCP và tiến trình sở hữu
ss -tnp
```

Để biết chính xác ứng dụng gọi write/read lúc nào, cần thêm log ở tầng ứng dụng, tracing syscall hoặc công cụ profiling phù hợp. Không thể suy ra số lần `send()` chỉ bằng cách đếm số TCP segment trong capture.

## 12. Các lỗi thiết kế thường gặp

| Giả định sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Một `send()` luôn tương ứng một `recv()` | Đọc thiếu hoặc ghép nhiều message | Dùng framing rõ ràng và parser tích lũy |
| `recv(n)` luôn trả đúng `n` byte | Xử lý dữ liệu chưa đầy đủ | Lặp đọc đến khi đủ hoặc gặp EOF/lỗi |
| Một TCP segment tương ứng một message | Parser phụ thuộc cách phân đoạn không ổn định | Không dùng packet boundary làm message boundary |
| `send()` thành công nghĩa là peer đã xử lý | Báo thành công quá sớm | Dùng ACK/response ở tầng ứng dụng cho xác nhận cần thiết |
| Length prefix từ peer luôn hợp lệ | Có thể cấp phát quá nhiều bộ nhớ | Kiểm tra length và giới hạn kích thước |
| Delimiter không bao giờ xuất hiện trong payload | Parser tách nhầm message | Quy định escaping hoặc chọn length prefix |

## 13. Quy trình thiết kế và kiểm thử parser TCP

1. Chọn framing phù hợp: fixed length, delimiter, length prefix hoặc EOF.
2. Viết parser hoạt động trên byte stream, có thể nhận một phần header, một phần payload hoặc nhiều message trong một buffer.
3. Kiểm tra trường hợp message bị chia ở mọi vị trí byte có thể, đặc biệt giữa header và payload.
4. Kiểm tra nhiều message đến liên tiếp trong một lần đọc.
5. Kiểm tra peer đóng kết nối giữa header/payload và xác định ứng dụng phải báo lỗi hay chấp nhận EOF.
6. Đặt giới hạn message size, buffer, timeout và số message đang chờ xử lý.
7. Kiểm thử cả partial write, non-blocking socket và dữ liệu đến chậm.
8. Dùng packet capture để kiểm tra thứ tự byte và retransmission; dùng log ứng dụng để kiểm tra ranh giới write/read.

## 14. Những điểm cần nhớ

- TCP cung cấp byte stream có thứ tự, không bảo toàn ranh giới từng lần `write()` hoặc `send()`.
- Một lần ghi có thể được đọc qua nhiều lần; nhiều lần ghi có thể được trả về trong một lần đọc.
- TCP segment, IP packet và lời gọi read/write là các ranh giới khác nhau.
- `recv(n)` thường trả về tối đa `n` byte đang có, không bảo đảm đủ `n`; ứng dụng cần vòng lặp đọc khi biết chính xác độ dài cần lấy.
- Ứng dụng phải định nghĩa message framing bằng độ dài cố định, delimiter, length prefix hoặc EOF.
- `sendall()` giúp gửi hết buffer qua socket API trong Python blocking socket, nhưng không chứng minh peer đã xử lý dữ liệu.
- Parser cần chịu được partial header, partial payload, nhiều message dính liền và dữ liệu đến chậm.
- Packet capture cho thấy segment và byte stream, không tiết lộ trực tiếp số lần ứng dụng gọi write/read.
