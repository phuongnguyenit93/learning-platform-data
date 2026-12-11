# send, recv, sendto và recvfrom

Socket API cung cấp các lời gọi để ứng dụng gửi và nhận dữ liệu qua TCP hoặc UDP. Bốn hàm thường gặp là `send()`, `recv()`, `sendto()` và `recvfrom()`. Chúng có tên gần giống nhau nhưng cách sử dụng phụ thuộc loại socket: TCP là byte stream nên một lần gửi hoặc nhận không tương ứng với một message; UDP là datagram nên mỗi lần gửi tạo một datagram và mỗi lần nhận lấy tối đa một datagram.

Hiểu đúng các lời gọi này giúp tránh những lỗi phổ biến như giả định `send()` đã gửi hết dữ liệu, coi một lần `recv()` là một message hoàn chỉnh, nhầm UDP datagram rỗng với TCP EOF hoặc làm mất phần cuối datagram do buffer nhận quá nhỏ.

Sau bài học, bạn có thể:

- Phân biệt `send()`/`recv()` với `sendto()`/`recvfrom()`.
- Giải thích sự khác nhau giữa TCP stream và UDP datagram khi gọi socket API.
- Xử lý partial send và partial receive trên TCP.
- Nhận biết TCP EOF và phân biệt với UDP datagram có payload rỗng.
- Gửi/nhận UDP kèm địa chỉ peer bằng `sendto()` và `recvfrom()`.
- Phát hiện nguy cơ truncate khi buffer nhận UDP nhỏ hơn datagram.
- Xử lý socket blocking và non-blocking an toàn.
- Viết các ví dụ Python cơ bản và chẩn đoán lỗi bằng công cụ hệ điều hành.

## 1. Bốn lời gọi và cách chọn

| Hàm | Hướng dữ liệu | Địa chỉ peer | Cách dùng phổ biến |
|---|---|---|---|
| `send()` | Gửi | Socket đã có peer hoặc đã `connect()` | TCP đã kết nối; UDP socket đã `connect()` |
| `recv()` | Nhận | Socket đã có peer hoặc đã `connect()` | TCP đã kết nối; UDP socket đã `connect()` |
| `sendto()` | Gửi | Truyền địa chỉ đích trong lời gọi | UDP không kết nối |
| `recvfrom()` | Nhận | Trả về địa chỉ nguồn cùng dữ liệu | UDP server/client không kết nối |

Trong POSIX socket API, `send()` và `recv()` thường được dùng với socket đã kết nối. Với TCP, kết nối được thiết lập bằng `connect()` ở client hoặc `accept()` ở server. Với UDP, ứng dụng có thể gọi `sendto()`/`recvfrom()` mà không cần thiết lập kết nối; cũng có thể gọi `connect()` trên UDP socket để gắn một peer mặc định rồi dùng `send()`/`recv()`.

`connect()` trên UDP không thực hiện TCP three-way handshake. Nó chỉ cấu hình peer mặc định cho socket, giúp hệ điều hành lọc datagram theo peer và cho phép dùng các lời gọi I/O không cần truyền địa chỉ mỗi lần.

## 2. send(): gửi byte qua socket đã có peer

`send()` nhận một buffer byte và trả về số byte mà lời gọi đã chấp nhận gửi. Giá trị trả về là số nguyên, có thể nhỏ hơn độ dài buffer được yêu cầu.

Với TCP, điều này rất quan trọng: TCP là byte stream. Nếu ứng dụng gọi `send(data)` với 10.000 byte, hàm có thể chỉ trả về 4.096. Ứng dụng phải tiếp tục gửi phần còn lại. Ngay cả khi `send()` trả về toàn bộ 10.000 byte, điều đó cũng chỉ cho biết dữ liệu đã được chấp nhận ở tầng socket/kernel theo ngữ nghĩa API; không chứng minh peer đã nhận hoặc xử lý dữ liệu.

Với UDP socket đã `connect()`, `send()` gửi một datagram đến peer mặc định. Ranh giới datagram được giữ lại; nếu gửi không thành công, API thường báo lỗi thay vì gửi một phần datagram như một phần stream. Kích thước datagram vẫn chịu giới hạn của UDP/IP và đường truyền.

### 2.1. TCP send có thể gửi một phần

Ví dụ Python gửi toàn bộ byte stream bằng vòng lặp:

```python
def send_all(sock, data: bytes) -> None:
    view = memoryview(data)
    while view:
        sent = sock.send(view)
        if sent == 0:
            raise ConnectionError("socket closed while sending")
        view = view[sent:]
```

`memoryview` cho phép lấy phần còn lại mà không cần tạo bản sao mới của toàn bộ buffer ở mỗi vòng lặp. Với socket blocking, `send()` có thể chờ cho đến khi có khả năng ghi; với socket non-blocking, nó có thể gửi một phần hoặc báo `BlockingIOError` khi hiện tại không thể ghi tiếp.

Python có `sendall()` để lặp gửi cho đến khi dữ liệu được chấp nhận hết hoặc xảy ra lỗi:

```python
sock.sendall(b"request payload")
```

Nếu `sendall()` ném exception, ứng dụng không nhận được số byte chính xác đã được gửi trước khi lỗi xảy ra. Với request có tác động nghiệp vụ, không nên mặc định gửi lại toàn bộ request là an toàn; peer có thể đã nhận và xử lý một phần hoặc toàn bộ dữ liệu.

### 2.2. UDP sendto gửi một datagram

Với UDP không kết nối, `sendto()` nhận cả dữ liệu và địa chỉ đích:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
destination = ("198.51.100.20", 9000)

sent = sock.sendto(b"sensor=24.5", destination)
print("bytes accepted:", sent)
```

Một lần `sendto()` tương ứng với một datagram UDP. Ứng dụng không được chia dữ liệu còn lại thành datagram tiếp theo chỉ vì nghĩ `sendto()` hoạt động như TCP `send()`. Khi datagram không thể gửi, API thường báo lỗi như `OSError`; kích thước vượt giới hạn có thể dẫn đến lỗi message too long hoặc lỗi tương đương của hệ điều hành.

Datagram rỗng cũng hợp lệ. Gọi `sendto(b"", destination)` tạo một datagram có payload dài 0 byte; receiver có thể nhận được datagram đó.

## 3. recv(): nhận dữ liệu từ socket

`recv(bufsize)` đọc tối đa `bufsize` byte từ socket và trả về bytes. Nó có thể trả ít hơn số byte yêu cầu mà không phải lỗi.

Với TCP, `recv()` trả về bất kỳ số byte hiện có nào, tối đa bằng `bufsize`. Một lần gọi có thể nhận:

- Một phần của message ứng dụng.
- Chính xác một message nếu tình cờ dữ liệu đến phù hợp.
- Nhiều message đã được nối liền trong byte stream.

TCP không giữ ranh giới giữa các lần `send()` của ứng dụng. Vì vậy, ứng dụng cần framing riêng như length prefix, delimiter hoặc frame có kích thước cố định.

Với TCP, `recv()` trả về `b""` khi peer đã đóng hướng gửi một cách có trật tự và không còn byte nào để đọc (EOF). Nếu chỉ nhận được một phần message trước khi EOF, ứng dụng cần xem đó là message không hoàn chỉnh theo framing của giao thức.

### 3.1. Đọc đủ một frame TCP

Nếu giao thức quy định frame có độ dài cố định, ứng dụng có thể lặp đến khi đủ byte:

```python
def recv_exact(sock, size: int) -> bytes:
    chunks = []
    remaining = size

    while remaining:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("peer closed before frame was complete")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

Hàm này chỉ minh họa framing theo độ dài đã biết. Ứng dụng thực tế cần thêm deadline tổng thể, giới hạn kích thước frame, xử lý exception và chính sách đóng socket khi frame không hoàn chỉnh.

### 3.2. recv trên UDP socket đã connect

UDP socket có thể được `connect()` đến một peer mặc định rồi dùng `send()` và `recv()`:

```python
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect(("198.51.100.20", 9000))

sock.send(b"ping")
reply = sock.recv(2048)
```

Trong trường hợp này, mỗi lần `recv()` nhận tối đa một datagram từ peer phù hợp. Nếu datagram có payload rỗng, kết quả cũng là `b""`. Đây là điểm khác với TCP: `b""` trên TCP stream biểu thị EOF, còn `b""` trên UDP có thể là một datagram hợp lệ dài 0 byte.

## 4. recvfrom(): nhận dữ liệu và địa chỉ nguồn

`recvfrom(bufsize)` thường được dùng với UDP socket không kết nối. Hàm trả về một cặp `(data, address)`:

- `data`: payload của datagram nhận được, tối đa `bufsize` byte.
- `address`: địa chỉ peer gửi datagram, thường gồm IP và port với IPv4.

Ví dụ UDP server tối giản:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(4096)
    print("from", peer, "payload length", len(data))
    sock.sendto(b"ack", peer)
```

Server dùng địa chỉ trả về từ `recvfrom()` để phản hồi đúng peer. UDP không thiết lập một kết nối riêng cho từng client; cùng một socket có thể nhận datagram từ nhiều địa chỉ nguồn.

Nếu server nhận payload rỗng, `data == b""` nhưng `peer` vẫn chứa địa chỉ nguồn. Đây là datagram rỗng, không phải EOF. Không nên dùng `if not data: break` cho vòng nhận UDP trừ khi giao thức ứng dụng chủ động định nghĩa datagram rỗng là tín hiệu kết thúc.

## 5. recvfrom buffer quá nhỏ có thể làm truncate datagram

Với UDP, một lần nhận lấy tối đa một datagram. Nếu payload datagram dài hơn buffer mà ứng dụng cung cấp, phần dư có thể bị cắt bỏ và không được trả về trong lần `recvfrom()` kế tiếp như một datagram thứ hai.

Ví dụ, sender gửi payload 1.400 byte nhưng receiver gọi:

```python
data, peer = sock.recvfrom(512)
```

Ứng dụng chỉ nhận tối đa 512 byte. Phần còn lại của datagram không thể lấy bằng cách gọi `recvfrom()` lần nữa. Cách khắc phục là chọn buffer đủ lớn cho datagram tối đa theo giao thức, hoặc dùng API có thể báo truncation rõ ràng như `recvmsg()` với cờ `MSG_TRUNC` trên các nền tảng hỗ trợ.

Ví dụ kiểm tra truncation bằng `recvmsg()` trên Python/POSIX:

```python
data, ancillary, flags, peer = sock.recvmsg(4096)
if flags & socket.MSG_TRUNC:
    raise ValueError("UDP datagram was truncated")
```

Chi tiết `MSG_TRUNC` và cách API trả độ dài thực có thể khác giữa hệ điều hành. Đừng giả định mọi nền tảng đều có cùng ngữ nghĩa nếu ứng dụng cần tính portable.

## 6. sendto(): gửi datagram đến địa chỉ cụ thể

`sendto(data, address)` gửi dữ liệu đến địa chỉ đích được truyền trong lời gọi. Đây là mẫu phổ biến cho UDP client hoặc server gửi đến nhiều peer:

```python
sock.sendto(b"hello", ("203.0.113.10", 9000))
sock.sendto(b"status", ("203.0.113.11", 9000))
```

Mỗi lời gọi gửi một datagram độc lập. Hai lần `sendto()` không được ghép thành một datagram ở tầng UDP, dù IP có thể phân mảnh một datagram nếu kích thước vượt giới hạn đường truyền. Receiver nhận hai datagram riêng nếu cả hai đến thành công.

UDP không bảo đảm datagram đến nơi, đúng thứ tự hoặc chỉ một lần. Giá trị trả về từ `sendto()` thường cho biết số byte payload đã được hệ điều hành chấp nhận cho lần gửi; nó không phải ACK từ peer và không chứng minh ứng dụng đích đã đọc dữ liệu.

### 6.1. sendto và địa chỉ nguồn

Ứng dụng có thể bind socket vào địa chỉ/cổng cục bộ trước khi gửi để chọn port nguồn hoặc giao diện phù hợp. Nếu không bind, hệ điều hành thường tự chọn địa chỉ nguồn và ephemeral port khi gửi.

Địa chỉ được truyền vào `sendto()` phải phù hợp address family của socket. Ví dụ socket `AF_INET` dùng địa chỉ IPv4; socket `AF_INET6` dùng địa chỉ IPv6 theo định dạng của API. Truyền sai cấu trúc hoặc family có thể gây lỗi.

## 7. So sánh hành vi TCP và UDP

| Thuộc tính | TCP `send()` / `recv()` | UDP `sendto()` / `recvfrom()` |
|---|---|---|
| Mô hình dữ liệu | Byte stream | Datagram/message |
| Ranh giới lần gửi | Không được giữ | Được giữ theo từng datagram |
| Số byte trả về | `send()` có thể gửi một phần; `recv()` có thể nhận một phần | `sendto()` gửi một datagram; `recvfrom()` nhận tối đa một datagram |
| Thứ tự | TCP giao byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Mất dữ liệu | TCP retransmit byte chưa được xác nhận | UDP không tự retransmit |
| Địa chỉ peer | Gắn với kết nối đã thiết lập | `sendto()` truyền địa chỉ đích; `recvfrom()` trả địa chỉ nguồn |
| Kết quả nhận rỗng | `b""` biểu thị EOF | `b""` có thể là datagram rỗng hợp lệ |
| Buffer quá nhỏ | `recv()` lấy phần byte hiện có; phần còn lại vẫn thuộc stream | Phần datagram vượt buffer có thể bị truncate và mất |

Hai loại socket có thể cùng dùng `send()`/`recv()` nếu UDP socket đã `connect()`. Sự khác nhau quan trọng vẫn là semantics của transport: TCP stream so với UDP datagram.

## 8. Ví dụ TCP client và server

TCP client dùng `connect()` để thiết lập kết nối rồi gửi/nhận byte stream:

```python
import socket

with socket.create_connection(("198.51.100.20", 9000), timeout=3) as sock:
    sock.sendall(b"PING\n")
    response = sock.recv(1024)
    if response == b"":
        raise ConnectionError("server closed the connection")
    print(response)
```

Server TCP dùng `listen()` và `accept()`. Mỗi client được trả về một socket kết nối riêng:

```python
import socket

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("0.0.0.0", 9000))
listener.listen()

while True:
    conn, peer = listener.accept()
    with conn:
        data = conn.recv(1024)
        if data:
            conn.sendall(b"received: " + data)
```

Ví dụ server chỉ đọc một lần nên phù hợp minh họa API, chưa phải server xử lý framing hoàn chỉnh. Trong ứng dụng thực tế, cần lặp đọc theo giao thức, giới hạn kích thước message, xử lý nhiều client đồng thời và đặt deadline.

## 9. Ví dụ UDP client và server

UDP client có thể gửi datagram bằng `sendto()` mà không cần `connect()`:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2.0)
    sock.sendto(b"PING", ("198.51.100.20", 9000))
    reply, peer = sock.recvfrom(2048)
    print("reply from", peer, reply)
```

UDP server nhận một datagram và biết địa chỉ nguồn:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 9000))
    while True:
        data, peer = sock.recvfrom(2048)
        if data == b"":
            # Datagram rỗng hợp lệ; xử lý theo giao thức ứng dụng.
            print("empty datagram from", peer)
            continue
        print("received", len(data), "bytes from", peer)
        sock.sendto(b"ACK", peer)
```

Trong ví dụ này, chuỗi `ACK` chỉ là payload ứng dụng do server tự gửi; nó không phải ACK UDP ở tầng vận chuyển. Nếu ứng dụng cần xác nhận tin cậy, phải định nghĩa sequence number, timeout, retry và duplicate handling.

## 10. Socket blocking và non-blocking

Socket blocking thường khiến lời gọi chờ đến khi có dữ liệu, có thể gửi/nhận hoặc phát sinh lỗi/timeout. Socket non-blocking trả quyền điều khiển ngay nếu thao tác chưa thể hoàn tất; Python thường báo `BlockingIOError` khi cần chờ.

Với TCP:

- `send()` non-blocking có thể chấp nhận một phần dữ liệu.
- Nếu send buffer đầy, ứng dụng chờ sự kiện writable rồi tiếp tục phần còn lại.
- `recv()` có thể trả dữ liệu hiện có hoặc báo cần chờ nếu chưa có byte.
- Khi peer đóng có trật tự và stream đã cạn, `recv()` trả `b""`.

Với UDP:

- `sendto()` có thể báo cần chờ nếu socket/kernel tạm thời không thể gửi.
- `recvfrom()` trả một datagram nếu có; nếu chưa có datagram trên socket non-blocking, nó báo cần chờ.
- Datagram rỗng vẫn là một datagram hợp lệ và có thể trả về ngay.

Trong ứng dụng event-driven, `selectors`, `select`, `poll` hoặc `epoll` giúp chờ socket sẵn sàng. “Writable” không có nghĩa peer đã nhận dữ liệu; nó chỉ cho biết socket có thể chấp nhận thêm dữ liệu cục bộ theo trạng thái hiện tại.

## 11. Timeout và lỗi thường gặp

Các lỗi phổ biến cần phân biệt:

| Tình huống | TCP | UDP |
|---|---|---|
| Peer đóng có trật tự | `recv()` trả `b""` khi đã đọc hết byte | Không có khái niệm EOF từ peer cho socket datagram |
| Không có dữ liệu hiện tại trên non-blocking socket | `BlockingIOError` | `BlockingIOError` |
| Timeout blocking socket | `socket.timeout` trong Python | `socket.timeout` trong Python |
| Địa chỉ/cổng không hợp lệ | Lỗi connect/send tùy trạng thái | `sendto()` có thể báo lỗi địa chỉ hoặc route |
| Buffer nhận quá nhỏ | Stream có thể đọc tiếp phần còn lại trong lần gọi sau | Datagram có thể bị truncate; phần dư không trở thành datagram tiếp theo |
| Gửi dữ liệu quá lớn | Stream được chia thành segment bởi TCP/IP | UDP datagram có thể vượt giới hạn và bị từ chối hoặc phân mảnh ở IP |

Không nên dùng một exception chung để kết luận “mạng bị lỗi”. Hãy đọc loại socket, errno/exception, trạng thái kết nối và điểm xảy ra lỗi.

## 12. Chẩn đoán bằng Wireshark và tcpdump

Wireshark giúp quan sát TCP stream và UDP datagram. Một số display filter hữu ích:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
udp.port == 9000
udp.length > 8
```

Khi phân tích TCP:

- So sánh payload length của từng segment với số byte ứng dụng yêu cầu gửi.
- Xem sequence/ACK để biết byte nào đã được xác nhận.
- Tìm retransmission, zero window hoặc reset.
- Không suy ra một packet tương ứng một lần `send()` hoặc `recv()`.

Khi phân tích UDP:

- Mỗi UDP packet tương ứng một datagram tại tầng UDP.
- Xem UDP Length và payload length.
- Kiểm tra địa chỉ/port nguồn để xác định peer trả về từ `recvfrom()`.
- Tìm datagram lớn hơn buffer ứng dụng dự kiến hoặc có IP fragmentation.
- Nếu payload có sequence number, so sánh sequence giữa sender và receiver để tìm gap, duplicate hoặc reordering.

Trên Linux, có thể bắt lưu lượng:

```bash
# TCP đến dịch vụ ví dụ
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w socket-tcp.pcap

# UDP đến dịch vụ ví dụ
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w socket-udp.pcap
```

Capture cho biết packet xuất hiện ở điểm bắt, không chứng minh ứng dụng đã gọi `recv()` hoặc xử lý payload. Đối chiếu packet capture với log ứng dụng, số byte trả về từ API và trạng thái socket.

## 13. Checklist chọn đúng API

Trước khi viết code socket, trả lời các câu hỏi:

1. **Transport là gì?** Nếu cần byte stream tin cậy, có thứ tự, dùng TCP; nếu cần datagram độc lập và tự quản lý loss/order, cân nhắc UDP.
2. **Socket đã connect chưa?** TCP thường dùng `send()`/`recv()` sau connect/accept; UDP không connect thường dùng `sendto()`/`recvfrom()`.
3. **Dữ liệu có ranh giới message không?** TCP cần framing; UDP giữ ranh giới datagram.
4. **Có thể gửi/nhận một phần không?** TCP phải xử lý partial I/O; UDP cần xử lý nguyên datagram và truncation.
5. **Địa chỉ peer cần ở đâu?** UDP server thường lấy peer từ `recvfrom()` rồi phản hồi bằng `sendto()`.
6. **Dữ liệu rỗng có ý nghĩa gì?** `b""` trên TCP là EOF; `b""` trên UDP có thể là datagram rỗng.
7. **Socket blocking hay non-blocking?** Xây dựng vòng lặp I/O và xử lý `BlockingIOError` phù hợp.
8. **Có deadline và giới hạn không?** Đặt timeout, giới hạn frame/datagram và xử lý retry an toàn.

## 14. Những nhầm lẫn thường gặp

- **“send() luôn gửi hết buffer.”** TCP `send()` có thể trả về số byte nhỏ hơn yêu cầu; phải gửi tiếp phần còn lại.
- **“recv(1024) luôn trả đúng 1024 byte.”** TCP `recv()` trả tối đa 1024 byte, có thể ít hơn.
- **“Một lần send tương ứng một lần recv.”** TCP không giữ ranh giới message; ứng dụng phải tự framing.
- **“send() trả thành công nghĩa peer đã xử lý.”** Nó không phải xác nhận từ ứng dụng peer.
- **“sendto() giống TCP send nhưng có thêm địa chỉ.”** Với UDP, mỗi `sendto()` tạo một datagram riêng.
- **“recvfrom() có thể lấy phần còn lại của datagram ở lần sau.”** Datagram bị truncate không được tiếp tục như stream byte.
- **“recv() trả b"" luôn nghĩa peer đóng.”** Đúng với TCP stream; UDP có thể gửi datagram payload rỗng.
- **“UDP connect() thực hiện handshake.”** UDP connect chỉ gắn peer mặc định ở socket, không tạo TCP-like connection.
- **“UDP server cần accept() từng client.”** UDP thường nhận nhiều peer trên cùng socket và lấy địa chỉ bằng `recvfrom()`.
- **“Writable nghĩa là peer đã nhận dữ liệu.”** Nó chỉ phản ánh khả năng ghi cục bộ tại thời điểm kiểm tra.

## 15. Ghi nhớ

`send()` và `recv()` thường dùng với socket đã có peer; `sendto()` và `recvfrom()` thường dùng cho UDP không kết nối, trong đó địa chỉ đích được truyền khi gửi và địa chỉ nguồn được trả khi nhận. TCP là byte stream nên send/recv có thể xử lý một phần và ứng dụng phải tự định nghĩa framing. UDP giữ ranh giới datagram; một lần sendto gửi một datagram, một lần recvfrom nhận tối đa một datagram và buffer quá nhỏ có thể làm mất phần payload dư.

Đặc biệt, `recv()` trả `b""` trên TCP biểu thị EOF, còn `recvfrom()` trả `b""` trên UDP có thể là datagram rỗng hợp lệ. Giá trị trả về của send/sendto không chứng minh peer đã nhận hoặc xử lý dữ liệu. Hãy chọn API theo transport, xử lý blocking/non-blocking đúng cách, giới hạn kích thước và đối chiếu packet capture với log ứng dụng khi chẩn đoán.
