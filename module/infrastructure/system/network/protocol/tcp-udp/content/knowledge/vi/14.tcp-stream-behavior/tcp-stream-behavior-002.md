# Đọc thiếu, ghi thiếu và lặp cho đến khi đủ dữ liệu

TCP cung cấp một **luồng byte liên tục**, không giữ ranh giới của từng lần gọi `send()` hoặc `recv()`. Vì vậy, một lần đọc có thể trả về ít byte hơn số byte ứng dụng đang cần; một lần ghi cũng có thể chỉ chấp nhận một phần dữ liệu. Đây là hành vi bình thường của socket TCP, không nhất thiết là lỗi mạng.

Ứng dụng cần tự quản lý số byte đã nhận hoặc đã gửi, tiếp tục đọc/ghi cho đến khi hoàn tất yêu cầu, gặp EOF hoặc phát sinh lỗi. Nếu bỏ qua bước này, chương trình có thể xử lý thông điệp chưa đầy đủ, cắt mất payload, hoặc tưởng rằng dữ liệu đã được gửi hết trong khi kernel mới chỉ nhận một phần.

Sau bài học, bạn có thể:

- Giải thích vì sao `recv()` có thể trả về ít byte hơn số byte yêu cầu.
- Giải thích vì sao `send()` có thể ghi thiếu và cách tiếp tục từ vị trí còn lại.
- Viết vòng lặp đọc đủ số byte và vòng lặp gửi hết buffer.
- Phân biệt dữ liệu chưa đủ với EOF và lỗi socket.
- Kết hợp vòng lặp I/O với framing bằng độ dài hoặc delimiter.
- Xử lý timeout, socket non-blocking và các tình huống kết nối bị đóng giữa chừng.

## 1. TCP là byte stream, không phải message stream

### 1.1. Ranh giới của lời gọi API không được bảo toàn

Giả sử client thực hiện ba lần ghi:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"12345")
```

TCP đảm bảo các byte được chuyển đến peer theo đúng thứ tự nếu kết nối hoàn tất bình thường. Nhưng phía nhận có thể đọc:

- Một lần `recv()` trả về `b"HELLOWORLD12345"`.
- Lần đầu trả về `b"HELLO"`, lần sau trả về `b"WORLD12345"`.
- Nhiều lần đọc nhỏ hơn, chẳng hạn `b"HE"`, `b"LLOW"`, `b"ORLD"`, `b"12345"`.

Các cách phân chia này đều hợp lệ. TCP không tạo một ranh giới message cho mỗi lần `send()` và cũng không bảo đảm mỗi `recv()` trả về đúng một message.

### 1.2. Vì sao một lần đọc có thể thiếu dữ liệu?

Lời gọi `recv(buffer_size)` yêu cầu tối đa `buffer_size` byte. Nó có thể trả về ngay khi có một lượng dữ liệu dương sẵn sàng, thay vì chờ lấp đầy toàn bộ buffer. Kích thước trả về có thể bị ảnh hưởng bởi:

- Số byte hiện có trong receive buffer tại thời điểm lời gọi được phục vụ.
- Cách TCP phân đoạn và thời điểm các segment đến.
- Lịch chạy của tiến trình và thời điểm ứng dụng gọi `recv()`.
- Kích thước buffer mà ứng dụng yêu cầu.
- Timeout, tín hiệu hoặc chế độ blocking/non-blocking.

Ví dụ, `recv(4096)` có thể trả về 300 byte dù ứng dụng đang mong nhận 4.096 byte. Điều đó chỉ có nghĩa 300 byte đã được trả về trong lần đọc này; ứng dụng phải quyết định đọc tiếp nếu giao thức yêu cầu thêm.

### 1.3. Một lần ghi cũng có thể ghi thiếu

Với API socket mức thấp, `send(data)` trả về số byte đã được chấp nhận để gửi. Giá trị đó có thể nhỏ hơn độ dài buffer truyền vào. Phần còn lại vẫn thuộc trách nhiệm của ứng dụng.

Ví dụ:

```python
payload = b"A" * 10000
sent = sock.send(payload)
print(sent)  # Có thể nhỏ hơn 10000
```

Nếu `send()` trả về 4.000, ứng dụng cần tiếp tục gửi từ byte thứ 4.000. Gửi lại toàn bộ buffer sẽ làm dữ liệu đầu tiên bị lặp trong byte stream.

Python cung cấp `sendall()` để lặp việc gửi cho đến khi toàn bộ buffer được chấp nhận hoặc xảy ra lỗi. Tuy nhiên, ở các API mức thấp hoặc ngôn ngữ khác, ứng dụng thường phải tự viết vòng lặp gửi.

## 2. Đọc đủ N byte

### 2.1. Ý tưởng của vòng lặp đọc đủ

Khi giao thức ứng dụng đã biết chính xác cần đọc `N` byte, ứng dụng cần theo dõi số byte còn thiếu:

1. Khởi tạo bộ đếm `remaining = N`.
2. Gọi `recv(remaining)` để nhận tối đa số byte còn cần.
3. Nếu nhận được dữ liệu, lưu dữ liệu và trừ số byte vừa nhận khỏi `remaining`.
4. Lặp lại cho đến khi `remaining == 0`.
5. Nếu `recv()` trả về rỗng trước khi đủ N byte, peer đã đóng chiều gửi; thông điệp hiện tại bị cắt cụt.

### 2.2. Ví dụ Python: `recv_exact()`

```python
def recv_exact(sock, size):
    """Đọc đúng size byte; báo EOF nếu peer đóng giữa chừng."""
    if size < 0:
        raise ValueError("size must be non-negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if chunk == b"":
            raise EOFError(
                f"connection closed with {remaining} bytes still needed"
            )

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

Hàm này giả định socket đang ở chế độ blocking và caller đã cấu hình timeout phù hợp nếu cần. Nếu socket có timeout, `recv()` có thể phát sinh `socket.timeout`; caller cần quyết định tiếp tục, thử lại hoặc hủy thao tác theo chính sách ứng dụng.

Nếu `size` bằng 0, hàm trả về chuỗi byte rỗng ngay lập tức. Đây là trường hợp hợp lệ và không có nghĩa peer đã đóng kết nối.

### 2.3. Tại sao EOF giữa chừng là lỗi framing?

Giả sử header thông báo payload dài 1.000 byte, nhưng peer chỉ gửi 700 byte rồi đóng kết nối. `recv_exact(sock, 1000)` sẽ đọc được 700 byte, sau đó `recv()` trả về `b""`. Ứng dụng phải coi message là không hoàn chỉnh.

Không được tự động xem 700 byte đó là một message hợp lệ nếu giao thức yêu cầu đúng 1.000 byte. Tùy ứng dụng, có thể ghi log, loại bỏ message, đánh dấu phiên lỗi hoặc thực hiện quy trình phục hồi ở tầng ứng dụng.

### 2.4. Đọc đến EOF

Đôi khi giao thức dùng việc peer đóng chiều gửi để đánh dấu kết thúc dữ liệu. Khi đó, ứng dụng đọc lặp cho đến khi `recv()` trả về `b""`:

```python
def recv_until_eof(sock):
    chunks = []

    while True:
        chunk = sock.recv(4096)
        if chunk == b"":
            break
        chunks.append(chunk)

    return b"".join(chunks)
```

EOF ở đây chỉ có nghĩa peer đã kết thúc chiều gửi. TCP là full-duplex, nên ứng dụng cục bộ vẫn có thể gửi dữ liệu theo chiều ngược lại nếu chưa shutdown/close chiều gửi của mình.

## 3. Gửi hết buffer

### 3.1. Theo dõi offset đã gửi

Vòng lặp gửi cần lưu vị trí byte tiếp theo chưa được gửi:

1. Đặt `offset = 0`.
2. Gọi `send()` với phần buffer bắt đầu từ `offset`.
3. Cộng số byte trả về vào `offset`.
4. Lặp cho đến khi `offset == len(data)`.
5. Nếu socket báo lỗi hoặc không thể tiến triển, xử lý lỗi thay vì gửi lại từ đầu.

### 3.2. Ví dụ Python: `send_all()`

```python
def send_all(sock, data):
    """Gửi hết data trên socket blocking hoặc phát sinh exception."""
    view = memoryview(data)
    offset = 0

    while offset < len(view):
        sent = sock.send(view[offset:])

        if sent == 0:
            raise ConnectionError("socket closed while sending")

        offset += sent
```

`memoryview` cho phép tạo lát cắt mà không cần sao chép toàn bộ phần dữ liệu còn lại ở mỗi vòng lặp. Vòng lặp chỉ tiến `offset` theo số byte `send()` thực sự báo đã chấp nhận.

Với socket blocking, `send()` có thể chờ cho đến khi có khả năng ghi hoặc trả về một phần dữ liệu. Nếu socket non-blocking, lời gọi có thể phát sinh `BlockingIOError` khi hiện chưa thể ghi; khi đó cần chờ socket sẵn sàng ghi rồi tiếp tục từ offset hiện tại.

### 3.3. `sendall()` trong Python

Đối với socket blocking thông thường, có thể dùng:

```python
sock.sendall(payload)
```

`sendall()` tiếp tục gọi thao tác gửi cho đến khi toàn bộ dữ liệu được gửi hoặc có exception. Khi thành công, hàm trả về `None`.

Nếu `sendall()` phát sinh exception, ứng dụng không nên giả định không có byte nào được gửi. Một phần dữ liệu có thể đã được chấp nhận trước khi lỗi xảy ra. Với giao thức cần thử lại an toàn, ứng dụng phải có framing, sequence/message ID hoặc cơ chế xác nhận ở tầng ứng dụng để tránh gửi trùng thao tác nghiệp vụ.

## 4. Kết hợp vòng lặp I/O với framing

TCP không cung cấp ranh giới message. Ứng dụng cần một quy tắc để biết message hiện tại kết thúc ở đâu. Hai cách phổ biến là độ dài ở header và delimiter.

### 4.1. Length-prefix framing

Trong length-prefix framing, message bắt đầu bằng một trường độ dài cố định, theo sau là payload có độ dài được khai báo. Ví dụ, dùng header 4 byte chứa số byte payload theo network byte order:

```text
+----------------------+-----------------------------+
| Payload length (4 B)  | Payload (length bytes)      |
+----------------------+-----------------------------+
```

Ví dụ Python:

```python
import struct

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > 1_000_000:
        raise ValueError("message too large")

    return recv_exact(sock, length)

def send_message(sock, payload):
    if len(payload) > 1_000_000:
        raise ValueError("message too large")

    header = struct.pack("!I", len(payload))
    send_all(sock, header + payload)
```

Ký hiệu `!I` chỉ số nguyên không dấu 32 bit theo network byte order (big-endian). Giới hạn kích thước là quyết định của ứng dụng để tránh cấp phát bộ nhớ quá lớn từ một header không đáng tin cậy.

Vòng lặp đọc đủ được dùng hai lần: đọc đủ 4 byte header, giải mã độ dài, rồi đọc đủ số byte payload. Nếu peer đóng giữa header hoặc payload, ứng dụng nhận EOF/error thay vì xử lý một message thiếu.

### 4.2. Delimiter framing

Một giao thức khác kết thúc message bằng delimiter, ví dụ newline (`\n`). Ứng dụng cần tích lũy dữ liệu qua nhiều lần `recv()` cho đến khi tìm thấy delimiter.

```python
def recv_line(sock, buffer):
    """Đọc một dòng kết thúc bằng LF; giữ lại byte sau LF trong buffer."""
    while True:
        marker = buffer.find(b"\n")
        if marker >= 0:
            line = bytes(buffer[:marker])
            del buffer[:marker + 1]
            return line

        chunk = sock.recv(4096)
        if chunk == b"":
            if buffer:
                raise EOFError("peer closed before line delimiter")
            raise EOFError("peer closed before next line")

        buffer.extend(chunk)
```

`buffer` phải được giữ lại giữa các lần gọi `recv_line()`. Một lần `recv()` có thể chứa một dòng rưỡi hoặc nhiều dòng; phần byte sau delimiter đầu tiên cần được giữ để xử lý message kế tiếp.

Delimiter framing chỉ an toàn khi delimiter được escape hoặc không thể xuất hiện như dữ liệu thông thường trong payload. Nếu payload có thể chứa delimiter, cần quy tắc escape hoặc dùng length-prefix/binary framing.

### 4.3. Chọn framing phù hợp

| Cách framing | Ưu điểm | Điểm cần xử lý |
|---|---|---|
| Độ dài cố định | Đơn giản, dễ đọc đủ N byte | Có thể lãng phí nếu message ngắn; cần biết kích thước trước. |
| Length-prefix | Hỗ trợ message có kích thước thay đổi, đọc chính xác theo độ dài | Phải kiểm tra độ dài, giới hạn bộ nhớ và byte order. |
| Delimiter | Dễ đọc dạng văn bản, có thể xử lý streaming | Cần escape delimiter hoặc giới hạn nội dung; phải giữ phần dư sau delimiter. |
| Kết thúc bằng EOF | Đơn giản khi mỗi kết nối chỉ mang một luồng nội dung | Không thể dùng cùng chiều kết nối để gửi thêm message sau EOF; cần half-close hoặc đóng kết nối. |

## 5. Xử lý lỗi, timeout và kết nối bị đóng

### 5.1. Phân biệt các kết quả của `recv()`

Với socket TCP blocking trong Python:

| Kết quả | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Trả về một số byte lớn hơn 0 | Có dữ liệu; có thể ít hơn số byte yêu cầu | Lưu lại và tiếp tục nếu message chưa đủ. |
| Trả về `b""` | Peer đã đóng chiều gửi (EOF) | Kết thúc luồng hoặc báo message bị cắt nếu chưa đủ dữ liệu. |
| `socket.timeout` | Thời gian chờ đọc đã hết | Quyết định retry, tiếp tục theo deadline hoặc hủy thao tác. |
| `ConnectionResetError` hoặc lỗi socket khác | Kết nối bị reset hoặc có lỗi | Xử lý phiên lỗi; không coi dữ liệu đang thiếu là hoàn chỉnh. |
| `BlockingIOError` | Socket non-blocking hiện chưa có dữ liệu | Chờ readiness rồi thử lại, không coi là EOF. |

Một timeout không đồng nghĩa peer đã đóng kết nối. Tương tự, `BlockingIOError` trên socket non-blocking chỉ báo rằng thao tác chưa thể tiến triển ngay.

### 5.2. Timeout tổng thể cho một message

Nếu mỗi vòng `recv()` đều đặt timeout mới, một peer có thể gửi từng byte rất chậm và kéo dài tổng thời gian đọc vô hạn. Ứng dụng có thể dùng **deadline tổng thể** cho toàn message: ghi nhận thời điểm bắt đầu, tính thời gian còn lại trước mỗi lần đọc và hủy khi hết deadline.

Ví dụ ý tưởng:

```python
import time

def recv_exact_with_deadline(sock, size, timeout):
    deadline = time.monotonic() + timeout
    original_timeout = sock.gettimeout()
    chunks = []
    remaining = size

    try:
        while remaining:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("message read deadline exceeded")

            sock.settimeout(left)
            chunk = sock.recv(remaining)
            if not chunk:
                raise EOFError("peer closed before message was complete")

            chunks.append(chunk)
            remaining -= len(chunk)
    finally:
        sock.settimeout(original_timeout)

    return b"".join(chunks)
```

Đây là ví dụ cho một socket blocking được một thao tác sử dụng độc quyền. Nếu nhiều luồng cùng thao tác trên một socket, việc thay đổi timeout dùng chung có thể gây tranh chấp; nên có một lớp quản lý I/O hoặc một event loop điều phối tập trung.

### 5.3. `EINTR`, `EAGAIN` và `EWOULDBLOCK` trong API mức thấp

Trong C/POSIX, `recv()` hoặc `send()` có thể trả về `-1` và đặt `errno`:

- `EINTR`: lời gọi bị ngắt bởi signal trước khi hoàn tất theo điều kiện của API; ứng dụng thường thử lại nếu thao tác vẫn còn hợp lệ.
- `EAGAIN` hoặc `EWOULDBLOCK`: socket non-blocking hiện chưa thể đọc/ghi; chờ readiness bằng `poll()`, `select()` hoặc `epoll()` rồi thử lại.
- Các lỗi khác như `ECONNRESET`, `EPIPE` hoặc `ETIMEDOUT` cần được xử lý theo ngữ cảnh.

Không nên lặp vô hạn ngay lập tức khi gặp `EAGAIN`; điều đó tạo busy loop và tiêu thụ CPU. Cần chờ sự kiện socket sẵn sàng hoặc dùng cơ chế asynchronous phù hợp.

## 6. Vòng lặp đọc/ghi với socket non-blocking

### 6.1. Vì sao cần readiness notification?

Socket non-blocking không chờ dữ liệu hoặc chỗ trống để gửi. Nếu chưa thể đọc hoặc ghi, lời gọi trả về ngay với trạng thái “would block”. Ứng dụng cần lưu trạng thái tiến độ và tiếp tục khi hệ điều hành thông báo socket sẵn sàng.

Với event loop, mỗi kết nối thường cần giữ:

- Buffer nhận và trạng thái parser/framing.
- Buffer gửi cùng offset byte đã gửi.
- Trạng thái đóng/mở từng chiều.
- Deadline, timeout và lỗi của message hiện tại.

### 6.2. Pseudocode cho gửi non-blocking

```text
queue(data):
    append data to output_buffer
    register socket for writable events

on_writable():
    while output_buffer is not empty:
        n = send(socket, output_buffer[offset:])

        if n > 0:
            advance offset by n
            if all queued bytes are sent:
                clear output_buffer
                unregister writable interest
            continue

        if error is EAGAIN/EWOULDBLOCK:
            return and wait for next writable event

        if error is EINTR:
            retry according to platform/API rules

        otherwise:
            fail connection
```

Chỉ đăng ký sự kiện writable khi còn dữ liệu cần gửi. Nhiều hệ thống báo socket writable thường xuyên; nếu luôn đăng ký mà không có dữ liệu, event loop có thể hoạt động không cần thiết.

### 6.3. Pseudocode cho đọc non-blocking

```text
on_readable():
    repeat:
        n = recv(socket, temporary_buffer)

        if n > 0:
            append bytes to input_buffer
            parse every complete message available
            continue while more data can be read

        if n == 0:
            mark peer_send_direction_closed
            process remaining buffered bytes
            reject incomplete frame if protocol requires more bytes
            return

        if error is EAGAIN/EWOULDBLOCK:
            return and wait for next readable event

        if error is EINTR:
            retry according to platform/API rules

        otherwise:
            fail connection
```

Trong event loop, việc đọc nhiều lần đến khi `EAGAIN` giúp lấy hết dữ liệu hiện có mà không block. Parser chỉ xử lý message khi đã có đủ byte theo framing; phần dữ liệu chưa đủ được giữ trong input buffer cho sự kiện đọc tiếp theo.

## 7. Ví dụ C: gửi đủ và nhận đủ

Đoạn mã sau minh họa vòng lặp POSIX cho socket blocking. Nó xử lý EOF, `EINTR` và các lỗi khác. Trong ứng dụng thật, cần bổ sung deadline/timeout và chính sách hủy phù hợp.

```c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/* Trả về 0 khi đọc đủ, 1 nếu EOF trước khi đủ, -1 nếu lỗi. */
int recv_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = (unsigned char *)buffer;
    size_t offset = 0;

    while (offset < length) {
        ssize_t n = recv(fd, p + offset, length - offset, 0);

        if (n > 0) {
            offset += (size_t)n;
            continue;
        }

        if (n == 0) {
            return 1; /* peer gửi FIN; dữ liệu hiện tại có thể bị thiếu */
        }

        if (errno == EINTR) {
            continue;
        }

        return -1;
    }

    return 0;
}

/* Trả về 0 khi gửi đủ, -1 nếu lỗi hoặc kết nối không còn ghi được. */
int send_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = (const unsigned char *)buffer;
    size_t offset = 0;

    while (offset < length) {
        ssize_t n = send(fd, p + offset, length - offset, 0);

        if (n > 0) {
            offset += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        /* n == 0 hoặc lỗi khác: caller cần xử lý kết nối. */
        return -1;
    }

    return 0;
}
```

Hàm `recv_exact()` trả mã riêng cho EOF trước khi đủ dữ liệu để caller phân biệt với lỗi hệ thống. Hàm `send_all()` không gửi lại từ đầu khi đã gửi một phần; nó tiếp tục từ offset đã tiến lên. Với socket non-blocking, hai hàm cần được điều chỉnh để xử lý `EAGAIN`/`EWOULDBLOCK` bằng readiness notification thay vì trả lỗi ngay.

## 8. Những lỗi lập trình thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi `recv(N)` một lần rồi giả định nhận đủ N byte | Parser đọc thiếu header/payload hoặc xử lý dữ liệu chưa hoàn chỉnh | Lặp đến đủ N byte hoặc dùng buffer tích lũy. |
| Gọi `send(data)` một lần rồi bỏ qua giá trị trả về | Phần cuối dữ liệu không được gửi | Tiếp tục từ offset hoặc dùng `sendall()` trên socket blocking. |
| Khi `send()` ghi thiếu, gửi lại toàn bộ buffer | Byte đầu bị lặp trong stream | Chỉ gửi phần còn lại bắt đầu tại offset. |
| Coi `recv() == b""` là tạm thời chưa có dữ liệu | Vòng lặp có thể chạy sai hoặc chờ vô hạn | Xem đây là EOF trên chiều gửi của peer. |
| Coi `BlockingIOError` là peer đóng | Đóng kết nối không cần thiết | Chờ socket sẵn sàng rồi thử lại. |
| Không giới hạn length-prefix | Peer có thể khiến ứng dụng cấp phát bộ nhớ quá lớn | Kiểm tra độ dài tối đa trước khi cấp phát/đọc payload. |
| Parser bỏ phần byte sau delimiter | Message tiếp theo bị mất | Giữ phần dư trong buffer và parse ở lần tiếp theo. |
| Retry cả message sau lỗi send mà không có ID/idempotency | Server có thể xử lý một thao tác hai lần | Thiết kế xác nhận và retry ở tầng ứng dụng. |
| Dùng timeout mới cho từng byte/chunk | Peer gửi chậm có thể giữ kết nối vô hạn | Dùng deadline tổng thể cho thao tác/message. |

## 9. Chẩn đoán hiện tượng đọc thiếu hoặc ghi thiếu

### 9.1. Quan sát phía ứng dụng

Ghi log có cấu trúc cho từng thao tác I/O:

- Số byte ứng dụng muốn đọc/ghi.
- Số byte thực tế trả về từ `recv()` hoặc `send()`.
- Offset hiện tại và số byte còn lại.
- Thời gian bắt đầu/kết thúc, deadline và timeout.
- Trạng thái EOF, reset, timeout hoặc lỗi hệ thống.
- Message ID hoặc frame length nếu giao thức có framing.

Không log payload nhạy cảm nếu không cần thiết. Thông tin về số byte, offset và trạng thái thường đủ để tìm lỗi vòng lặp.

### 9.2. Quan sát bằng Wireshark

Wireshark có thể cho thấy TCP segment, sequence number, ACK, payload length, retransmission và FIN/RST. Một số display filter hữu ích:

```text
tcp.stream eq 0
tcp.len > 0
tcp.analysis.retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

Packet capture cho biết dữ liệu đã xuất hiện trên điểm quan sát nào, nhưng không thể suy ra trực tiếp số byte mà một lần gọi `recv()` trả về trong tiến trình. Để chẩn đoán đọc thiếu, cần kết hợp log ứng dụng với capture.

### 9.3. Phân biệt đọc thiếu bình thường với packet loss

Một `recv()` trả về ít byte không tự chứng minh packet loss. Dữ liệu có thể đến thành nhiều segment hoặc được ứng dụng đọc trước khi phần còn lại đến. Chỉ khi có dấu hiệu sequence gap, retransmission, timeout hoặc lỗi giao thức mới cần điều tra loss.

Ngược lại, packet capture có thể hiển thị segment đã đến host nhưng ứng dụng chưa đọc vì scheduler, buffer hoặc logic xử lý. Đây là vấn đề ở tầng ứng dụng hoặc hệ điều hành, không nhất thiết là mạng.

### 9.4. Checklist điều tra

1. Xác định giao thức ứng dụng dùng length-prefix, delimiter, fixed-length hay EOF framing.
2. Ghi lại số byte mong đợi, số byte đã nhận/gửi và offset còn lại.
3. Xác minh vòng lặp có tiếp tục đúng vị trí sau mỗi lần đọc/ghi thiếu không.
4. Phân biệt EOF, timeout, `EAGAIN`/`EWOULDBLOCK`, `EINTR` và lỗi kết nối.
5. Kiểm tra giới hạn kích thước message và khả năng parser giữ phần dữ liệu dư.
6. Đối chiếu log ứng dụng với sequence number, ACK và retransmission trong packet capture.
7. Thử trường hợp dữ liệu bị chia nhỏ, gộp nhiều message, peer đóng giữa chừng và timeout.

## 10. Tự kiểm tra

**Tình huống 1:** Ứng dụng gọi `recv(4096)` nhưng nhận 700 byte. Đây có phải lỗi TCP không?

**Gợi ý:** Không. `recv()` trả về tối đa số byte yêu cầu và có thể trả về ít hơn. Nếu giao thức cần 4.096 byte, ứng dụng phải đọc tiếp.

**Tình huống 2:** `send()` được gọi với buffer 10.000 byte và trả về 6.000. Lần gửi tiếp theo cần bắt đầu từ đâu?

**Gợi ý:** Bắt đầu từ offset 6.000, chỉ gửi 4.000 byte còn lại. Gửi lại từ đầu sẽ lặp 6.000 byte đã được chấp nhận.

**Tình huống 3:** Header length-prefix khai báo payload 500 byte, nhưng peer đóng sau khi gửi 350 byte. Ứng dụng nên xử lý thế nào?

**Gợi ý:** Xem đây là EOF giữa frame và báo message không hoàn chỉnh. Không xử lý 350 byte như payload hợp lệ 500 byte.

**Tình huống 4:** Socket non-blocking trả về `EAGAIN` khi gọi `recv()`. Có nên đóng kết nối không?

**Gợi ý:** Không. Đây là trạng thái hiện chưa có dữ liệu để đọc. Chờ socket readable rồi thử lại.

**Tình huống 5:** Một lần `recv()` trả về hai message cùng delimiter và một phần message thứ ba. Parser nên làm gì?

**Gợi ý:** Xử lý hai message hoàn chỉnh, giữ phần byte còn lại trong buffer và tiếp tục đọc đến khi message thứ ba hoàn chỉnh.

## Kết luận

TCP chỉ bảo đảm luồng byte có thứ tự; nó không bảo đảm một lần `recv()` nhận đủ dữ liệu ứng dụng mong muốn hoặc một lần `send()` chấp nhận toàn bộ buffer. Với dữ liệu có độ dài xác định, hãy lặp đọc đến đủ N byte và phát hiện EOF giữa chừng. Khi gửi bằng API mức thấp, hãy tiếp tục từ offset đã gửi; với Python blocking socket có thể dùng `sendall()`. Kết hợp vòng lặp I/O với framing rõ ràng, giới hạn kích thước, deadline và xử lý riêng EOF/lỗi/non-blocking sẽ giúp ứng dụng TCP không bỏ sót hoặc lặp dữ liệu.
