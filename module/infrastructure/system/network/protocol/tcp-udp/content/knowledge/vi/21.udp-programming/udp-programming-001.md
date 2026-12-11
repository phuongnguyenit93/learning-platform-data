# Thiết kế UDP sender và receiver tối thiểu

UDP cho phép ứng dụng gửi từng **datagram** độc lập mà không cần thiết lập kết nối trước. Một sender tạo socket, gửi dữ liệu đến địa chỉ IP và cổng đích bằng `sendto()`. Receiver tạo socket, bind vào địa chỉ/cổng cục bộ rồi nhận datagram bằng `recvfrom()`. Mỗi lần nhận trả về một datagram cùng địa chỉ nguồn của sender.

UDP giữ ranh giới datagram, nhưng không bảo đảm datagram đến nơi, đến đúng thứ tự hoặc chỉ đến một lần. `sendto()` thành công chỉ cho biết hệ điều hành cục bộ đã chấp nhận dữ liệu để gửi; nó không xác nhận receiver đã nhận hoặc xử lý. Ứng dụng cần tự quyết định có cần ACK, retry, sequence number, timeout, kiểm tra dữ liệu hay không.

Sau bài học, bạn có thể:

- Mô tả vòng đời socket UDP tối thiểu ở sender và receiver.
- Viết chương trình Python dùng `socket()`, `bind()`, `sendto()` và `recvfrom()`.
- Phân biệt UDP `connect()` với TCP `connect()`.
- Xử lý timeout, lỗi socket, datagram rỗng và payload không hợp lệ.
- Giải thích ranh giới datagram, giới hạn buffer nhận và nguy cơ phân mảnh IP.
- Thiết kế header ứng dụng nhỏ có version, message type, sequence number và request ID.
- Quyết định khi nào cần ACK/retry và vì sao retry phải có giới hạn.
- Thêm rate control, congestion awareness và biện pháp bảo mật cho ứng dụng UDP.
- Kiểm tra sender/receiver bằng loopback, Wireshark và công cụ hệ điều hành.

## 1. UDP socket làm việc theo datagram

UDP là giao thức vận chuyển không kết nối. Nó không có handshake như TCP và không duy trì byte stream. Ứng dụng gửi một datagram thì receiver nhận một datagram riêng, nếu packet đến được socket và được hệ điều hành chuyển lên ứng dụng.

Các đặc tính cần nhớ:

- Mỗi lần `sendto()` tạo một datagram UDP độc lập.
- Mỗi lần `recvfrom()` lấy tối đa một datagram; nó không ghép byte của nhiều datagram thành một stream.
- Datagram có thể mất, đến trễ, đến sai thứ tự hoặc bị lặp.
- UDP không tự retransmit, không có ACK ở tầng UDP và không điều khiển flow/congestion như TCP.
- Một datagram rỗng có độ dài 0 là hợp lệ; không được nhầm nó với EOF của TCP.
- UDP header tối thiểu dài 8 byte; checksum bảo vệ pseudo-header, UDP header và payload theo quy tắc IPv4/IPv6.

```text
Sender                                      Receiver
  |                                            |
  | socket(AF_INET, SOCK_DGRAM)                |
  |                                            | socket(AF_INET, SOCK_DGRAM)
  |                                            | bind(0.0.0.0:50000)
  |                                            |
  | sendto("hello", 192.0.2.20:50000)          |
  |------------------------------------------->|
  |                                            | recvfrom(...)
  |                                            | data = "hello"
  |                                            | peer = sender IP:port
  |                                            |
  |       Không có ACK UDP tự động              |
  |                                            |
```

Địa chỉ `192.0.2.20` trong sơ đồ chỉ là ví dụ tài liệu. Khi chạy thử, dùng địa chỉ của receiver hoặc `127.0.0.1` nếu cả hai chương trình chạy trên cùng máy.

## 2. Vòng đời UDP sender và receiver

### Receiver

Receiver thường thực hiện các bước:

1. Tạo socket UDP với `socket(AF_INET, SOCK_DGRAM)` cho IPv4 hoặc `socket(AF_INET6, SOCK_DGRAM)` cho IPv6.
2. Gọi `bind()` để gắn socket với địa chỉ và cổng cục bộ.
3. Gọi `recvfrom()` để nhận một datagram và biết địa chỉ nguồn.
4. Kiểm tra độ dài, định dạng, version và nguồn gửi theo yêu cầu ứng dụng.
5. Xử lý datagram rồi tiếp tục nhận datagram kế tiếp.
6. Đóng socket khi dừng chương trình.

### Sender

Sender tối thiểu thực hiện:

1. Tạo socket UDP.
2. Chuẩn bị payload theo định dạng ứng dụng.
3. Gọi `sendto(payload, (destination_ip, destination_port))`.
4. Nếu cần phản hồi, chờ `recvfrom()` hoặc dùng socket đã `connect()` với timeout.
5. Đóng socket khi hoàn tất.

Sender thường không cần gọi `bind()` vì hệ điều hành tự chọn địa chỉ nguồn và ephemeral port khi gửi datagram đầu tiên. Có thể bind rõ ràng nếu cần dùng một interface hoặc source port cụ thể.

```text
Receiver: socket -> bind -> recvfrom -> validate -> process -> lặp

Sender:   socket -> build payload -> sendto -> (optional receive reply)
```

UDP không có `listen()` hoặc `accept()`. Một UDP socket đã bind có thể nhận datagram từ nhiều peer khác nhau; `recvfrom()` trả địa chỉ nguồn của từng datagram.

## 3. Chuẩn bị môi trường thử nghiệm

Ví dụ trong bài dùng Python 3 và IPv4 loopback để có thể chạy trên một máy mà không cần mở kết nối ra mạng ngoài.

- Mở hai terminal trong cùng môi trường Python.
- Chạy receiver trước để socket bind vào port `50000`.
- Chạy sender sau để gửi datagram đến `127.0.0.1:50000`.
- Nếu port đã được chương trình khác sử dụng, chọn một port khác và thay đồng nhất ở hai file.
- Nếu thử trên hai máy, thay `127.0.0.1` bằng địa chỉ IP của máy receiver có thể truy cập từ sender.

Loopback chỉ kiểm tra logic socket trên cùng máy. Nó không kiểm tra firewall giữa hai máy, router, NAT, Wi-Fi, MTU đường truyền hoặc mất gói ngoài mạng.

## 4. Receiver tối thiểu bằng Python

Tạo file `udp_receiver.py`:

```python
import socket

HOST = "0.0.0.0"  # Lắng nghe trên các IPv4 interface phù hợp
PORT = 50000
MAX_DATAGRAM = 2048


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP receiver listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            print(f"received {len(data)} bytes from {peer}: {data!r}")


if __name__ == "__main__":
    main()
```

Giải thích:

- `AF_INET` chọn IPv4.
- `SOCK_DGRAM` chọn socket datagram, thường là UDP khi dùng `AF_INET`.
- `bind()` dành port `50000` cho receiver trên các interface IPv4 phù hợp.
- `recvfrom(MAX_DATAGRAM)` chờ một datagram và trả về cặp `(data, peer)`.
- `peer` thường là tuple gồm địa chỉ IP nguồn và source port.
- `with` bảo đảm socket được đóng khi chương trình thoát khỏi khối, kể cả khi có exception.

Bind vào `0.0.0.0` nghĩa là nhận trên các IPv4 interface phù hợp; đây không phải địa chỉ đích để sender gửi đến. Sender phải dùng địa chỉ thực tế của máy receiver hoặc địa chỉ loopback trong lab.

## 5. Sender tối thiểu bằng Python

Tạo file `udp_sender.py`:

```python
import socket

DESTINATION = ("127.0.0.1", 50000)
MESSAGE = b"hello over UDP"


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sent = sock.sendto(MESSAGE, DESTINATION)
        print(f"submitted {sent} bytes to {DESTINATION}")


if __name__ == "__main__":
    main()
```

`sendto()` trả số byte payload được hệ điều hành chấp nhận để gửi. Với datagram UDP thông thường, thao tác thường gửi toàn bộ datagram hoặc báo lỗi; không xử lý như vòng gửi từng phần của TCP stream. Giá trị trả về không phải ACK và không chứng minh peer đã nhận.

Nếu receiver không chạy, sender vẫn có thể gửi thành công trên nhiều hệ thống. UDP không cần receiver trả lời để hoàn tất `sendto()`.

### Chạy thử

Terminal 1:

```bash
python udp_receiver.py
```

Terminal 2:

```bash
python udp_sender.py
```

Receiver dự kiến in một dòng chứa payload và địa chỉ nguồn. Source port của sender thường là ephemeral port do hệ điều hành tự chọn.

## 6. Echo UDP: sender nhận phản hồi từ receiver

Để thấy chiều dữ liệu ngược lại, có thể xây dựng một echo server. Server nhận datagram rồi gửi lại chính payload đến địa chỉ nguồn vừa nhận.

### Echo server

```python
import socket

HOST = "0.0.0.0"
PORT = 50000
MAX_DATAGRAM = 2048


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP echo server listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            print(f"request from {peer}: {data!r}")
            sock.sendto(data, peer)


if __name__ == "__main__":
    main()
```

### Echo client có timeout

```python
import socket

SERVER = ("127.0.0.1", 50000)
MESSAGE = b"ping"
TIMEOUT_SECONDS = 2.0


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(TIMEOUT_SECONDS)
        sock.sendto(MESSAGE, SERVER)

        try:
            reply, peer = sock.recvfrom(2048)
        except TimeoutError:
            print("no UDP reply before timeout")
            return

        if peer[0] != SERVER[0] or peer[1] != SERVER[1]:
            print(f"reply from unexpected peer: {peer}")
            return

        if reply != MESSAGE:
            print(f"unexpected reply payload: {reply!r}")
            return

        print(f"echo reply from {peer}: {reply!r}")


if __name__ == "__main__":
    main()
```

Timeout chỉ giới hạn thời gian client chờ phản hồi. Nó không khiến UDP tự truyền lại request. Nếu cần retry, ứng dụng phải quyết định khi nào gửi lại, tối đa bao nhiêu lần và làm thế nào để server không xử lý một request lặp nhiều lần.

Trong Python, `TimeoutError` là một dạng `OSError`; tùy phiên bản và tình huống, có thể bắt `socket.timeout` để thể hiện rõ mục đích. Nếu xử lý lỗi socket tổng quát, hãy bắt `OSError` ở lớp phù hợp và ghi mã lỗi để chẩn đoán.

## 7. `bind()` và địa chỉ socket

`bind()` gắn socket với địa chỉ/cổng cục bộ. Receiver thường bind một port đã biết để sender biết nơi gửi.

Các dạng địa chỉ IPv4 thường gặp:

| Địa chỉ bind | Ý nghĩa |
|---|---|
| `127.0.0.1` | Chỉ nhận datagram gửi qua loopback trên cùng máy |
| `0.0.0.0` | Nhận trên các IPv4 interface phù hợp |
| `192.0.2.20` | Chỉ bind vào địa chỉ cụ thể nếu địa chỉ đó được cấu hình trên máy |

Nếu receiver bind `127.0.0.1`, máy khác trong LAN không thể gửi datagram đến socket đó. Nếu receiver bind `0.0.0.0`, vẫn cần firewall và routing cho phép packet đến host/port.

Sender có thể bind source address/port nếu cần:

```python
sock.bind(("192.0.2.10", 40000))
sock.sendto(b"hello", ("192.0.2.20", 50000))
```

Ví dụ địa chỉ trên chỉ minh họa. Địa chỉ nguồn phải thực sự được cấu hình trên máy sender; port nguồn không được xung đột với socket khác nếu không dùng cơ chế chia sẻ phù hợp.

## 8. UDP `connect()` không phải TCP handshake

Socket UDP có thể gọi `connect()` để đặt một peer mặc định. Lời gọi này không gửi SYN, không thực hiện three-way handshake và không tạo trạng thái kết nối tin cậy như TCP.

Sau khi UDP socket được connect:

- Có thể dùng `send()` và `recv()` thay cho `sendto()`/`recvfrom()`.
- Hệ điều hành gắn socket với peer mặc định; datagram nhận từ peer khác thường không được chuyển lên socket đó.
- Hệ điều hành có thể tự chọn local address/port theo route khi connect.
- Một số lỗi ICMP liên quan đến peer có thể được báo về ứng dụng qua thao tác socket tiếp theo.
- Không có ACK UDP, retransmission hay bảo đảm delivery tự động.

Ví dụ:

```python
import socket

SERVER = ("127.0.0.1", 50000)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2.0)
    sock.connect(SERVER)  # Không có TCP three-way handshake
    sock.send(b"hello")
    reply = sock.recv(2048)
    print(reply)
```

UDP `connect()` hữu ích khi ứng dụng thường xuyên trao đổi với một peer. Nếu cần giao tiếp với nhiều peer trên cùng socket, dùng `sendto()` và `recvfrom()` thường phù hợp hơn.

## 9. Ranh giới datagram và kích thước buffer nhận

Khác TCP, UDP giữ ranh giới datagram. Nếu sender gửi ba datagram riêng, receiver gọi `recvfrom()` ba lần để lấy từng datagram, nếu tất cả đều đến và không bị loại trước khi ứng dụng đọc.

```text
Sender:
  sendto("ONE")
  sendto("TWO")
  sendto("THREE")

Receiver:
  recvfrom() -> "ONE"
  recvfrom() -> "TWO"
  recvfrom() -> "THREE"
```

Thứ tự ví dụ trên chỉ là kết quả minh họa khi packet đến đúng thứ tự. UDP không bảo đảm receiver luôn nhận cả ba hoặc nhận theo thứ tự `ONE`, `TWO`, `THREE`.

### Buffer quá nhỏ có thể làm mất phần cuối datagram

`recvfrom(n)` cung cấp buffer tối đa `n` byte cho một datagram. Nếu datagram lớn hơn buffer, phần dư có thể bị cắt bỏ hoặc hệ điều hành/API báo lỗi tùy nền tảng. Phần bị cắt không được trả tiếp trong lần `recvfrom()` sau như dữ liệu stream TCP.

Vì vậy:

- Chọn buffer nhận đủ lớn cho kích thước datagram tối đa mà giao thức ứng dụng cho phép.
- Đặt giới hạn kích thước payload ở cả sender và receiver.
- Nếu cần phát hiện truncation một cách tường minh, dùng API hỗ trợ cờ truncation như `recvmsg()` trên nền tảng phù hợp.
- Không giả định một datagram lớn sẽ tự chia thành nhiều lần `recvfrom()`.

Datagram rỗng là hợp lệ. Với UDP, `recvfrom()` trả `data == b""` có nghĩa một datagram 0 byte đã đến, không phải peer đã đóng kết nối. UDP không có EOF theo semantics của TCP stream.

## 10. Kích thước datagram, MTU và phân mảnh

Một datagram UDP lớn có thể cần phân mảnh ở IP nếu vượt MTU của đường truyền. Với IPv4, các fragment phải được lắp ráp trước khi UDP có thể nhận datagram hoàn chỉnh. Nếu mất một fragment, toàn bộ datagram thường không thể được lắp ráp và sẽ bị loại.

IPv6 router không phân mảnh packet thay cho sender; nguồn gửi phải xử lý Path MTU và có thể dùng fragmentation extension header nếu phù hợp. Trong thực tế, ứng dụng thường nên tránh datagram lớn để giảm rủi ro mất toàn bộ payload khi một fragment bị mất.

Ví dụ trên đường Ethernet MTU 1500, nếu không có IP options hay extension headers:

| IP version | IP header cơ bản | UDP header | Payload tối đa trong packet 1500 byte, chưa tính encapsulation |
|---|---:|---:|---:|
| IPv4 | 20 byte | 8 byte | 1472 byte |
| IPv6 | 40 byte | 8 byte | 1452 byte |

Đây chỉ là ví dụ với MTU 1500. VPN, tunnel, PPPoE, overlay, extension header và đường truyền thực tế có thể làm Path MTU thấp hơn. Không nên hard-code một payload size cho mọi mạng mà không xem xét đường đi.

Nếu ứng dụng cần truyền dữ liệu lớn:

- Chia dữ liệu thành các datagram nhỏ có message ID, fragment index và tổng số fragment.
- Giới hạn số fragment và kích thước thông điệp để tránh tiêu thụ bộ nhớ quá mức.
- Có timeout dọn các message chưa nhận đủ.
- Cân nhắc TCP hoặc QUIC stream nếu cần truyền nội dung lớn, đầy đủ và tin cậy.
- Dùng cơ chế Path MTU Discovery hoặc Packetization Layer PMTU Discovery phù hợp với hệ thống.

Tự phân mảnh ở tầng ứng dụng cũng không tự tạo reliability; nếu một mảnh mất, ứng dụng cần quyết định bỏ cả thông điệp, gửi lại mảnh hay dùng FEC.

## 11. Định dạng payload ứng dụng

UDP cung cấp datagram boundary, nhưng không tự định nghĩa ý nghĩa payload. Hai đầu cần thống nhất encoding, version, message type và kích thước trường.

Một header ứng dụng đơn giản có thể gồm:

| Trường | Ví dụ kích thước | Mục đích |
|---|---:|---|
| Version | 1 byte | Cho biết phiên bản giao thức ứng dụng |
| Message type | 1 byte | Phân biệt request, response, event hoặc heartbeat |
| Sequence number | 4 byte | Nhận biết thứ tự, mất gói và bản sao |
| Request ID | 4 byte | Liên kết response với request và hỗ trợ deduplication |
| Payload length | 2 byte | Kiểm tra độ dài nội dung nếu protocol cần |
| Payload | Biến đổi | Dữ liệu ứng dụng |

Ví dụ byte layout:

```text
+---------+-------------+----------------+---------------+
| Version | MessageType | SequenceNumber | RequestID     |
| 1 byte  | 1 byte      | 4 bytes        | 4 bytes       |
+---------+-------------+----------------+---------------+
| PayloadLength 2 bytes | Payload ...                 |
+----------------------+------------------------------+
```

Các trường số nhiều byte nên có byte order được quy định rõ, thường là network byte order (big-endian). Receiver phải kiểm tra datagram có đủ header trước khi giải mã và xác thực payload length không vượt quá số byte còn lại.

### Ví dụ encode/decode bằng Python

```python
import struct

HEADER = struct.Struct("!BBIIH")
VERSION = 1
MAX_PAYLOAD = 1200


def encode_message(message_type: int, sequence: int,
                   request_id: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too large")

    header = HEADER.pack(
        VERSION, message_type, sequence, request_id, len(payload)
    )
    return header + payload


def decode_message(datagram: bytes):
    if len(datagram) < HEADER.size:
        raise ValueError("datagram shorter than application header")

    version, message_type, sequence, request_id, payload_length = (
        HEADER.unpack_from(datagram)
    )

    if version != VERSION:
        raise ValueError("unsupported protocol version")

    if payload_length > MAX_PAYLOAD:
        raise ValueError("payload length exceeds limit")

    if len(datagram) != HEADER.size + payload_length:
        raise ValueError("payload length does not match datagram size")

    payload = datagram[HEADER.size:]
    return message_type, sequence, request_id, payload
```

`!` yêu cầu network byte order và layout chuẩn, không phụ thuộc padding của CPU. Ví dụ dùng đúng một datagram cho một message. Nếu datagram có độ dài sai hoặc version không hỗ trợ, receiver từ chối trước khi đưa payload vào logic nghiệp vụ.

## 12. Mất gói, thứ tự và bản sao

UDP có thể biểu hiện ba tình huống mà ứng dụng phải dự liệu:

- **Loss:** sender gửi datagram nhưng receiver không nhận được.
- **Reordering:** datagram được gửi trước có thể đến sau datagram gửi sau.
- **Duplication:** receiver có thể nhận nhiều bản sao của cùng một thông điệp do mạng hoặc logic retry ở ứng dụng.

Sequence number giúp phát hiện khoảng trống và packet cũ, nhưng không tự khôi phục packet mất. Timestamp giúp ước lượng tuổi dữ liệu; nó không tự đồng bộ clock giữa hai máy.

Với dữ liệu trạng thái thời gian thực, ứng dụng có thể bỏ packet cũ và dùng packet mới nhất. Với request quan trọng, ứng dụng có thể gửi ACK và retry có giới hạn. Chính sách phải dựa trên ý nghĩa dữ liệu, không áp dụng cùng một quy tắc cho mọi message type.

## 13. ACK và retry ở tầng ứng dụng

Nếu sender cần biết receiver đã xử lý request, ứng dụng có thể định nghĩa ACK riêng. Một thiết kế cơ bản gồm:

1. Sender tạo request ID duy nhất và gửi datagram.
2. Receiver kiểm tra request ID, xác thực message và xử lý request.
3. Receiver trả ACK/response có cùng request ID.
4. Sender chờ trong một khoảng timeout.
5. Nếu timeout, sender retry theo chính sách có giới hạn.
6. Receiver lưu request ID đã xử lý đủ lâu để loại bản sao, tránh thực hiện hành động hai lần.

Không retry vô hạn. Nhiều client retry cùng lúc khi server quá tải có thể tạo retry storm và làm tình hình xấu hơn. Dùng exponential backoff, random jitter, retry budget và deadline tổng thể.

### Idempotency

Một thao tác **idempotent** có thể được thực hiện nhiều lần mà kết quả cuối không thay đổi sau lần đầu. Với thao tác không idempotent như trừ tiền hoặc tạo đơn hàng, receiver phải dùng transaction ID/deduplication để không thực hiện lặp khi sender retry vì ACK bị mất.

UDP ACK ở tầng ứng dụng không biến UDP thành TCP. Nó chỉ cung cấp semantics mà ứng dụng đã thiết kế; ứng dụng vẫn phải xử lý thứ tự, trùng lặp, timeout, congestion và lỗi server.

## 14. Timeout và xử lý lỗi

Socket UDP có thể gặp nhiều loại lỗi:

| Tình huống | Biểu hiện có thể gặp | Cách xử lý |
|---|---|---|
| Receiver không trả lời | `recvfrom()` chờ lâu | Đặt timeout; quyết định retry hoặc báo lỗi |
| Địa chỉ đích không thể định tuyến | `sendto()` có thể báo `OSError` ngay hoặc lỗi được báo sau tùy hệ thống | Kiểm tra route, interface và địa chỉ |
| Cổng UDP đích không có listener | ICMP Port Unreachable có thể được gửi về; socket connected có thể nhận lỗi ở thao tác sau | Xác nhận receiver bind đúng port; không giả định mọi mạng sẽ trả ICMP |
| Datagram quá lớn | Có thể gặp `EMSGSIZE` hoặc lỗi tương ứng | Giảm payload, kiểm tra MTU/PMTU |
| Buffer receive không đủ | Datagram bị cắt hoặc API báo lỗi tùy nền tảng | Tăng buffer hợp lý và giới hạn payload protocol |
| Firewall loại packet | Thường chỉ thấy timeout/mất datagram | Kiểm tra firewall host/network và capture ở nhiều điểm |
| Socket đóng hoặc tài nguyên cạn | `OSError` hoặc lỗi hệ điều hành | Ghi mã lỗi, đóng tài nguyên và xử lý theo chính sách |

Không nên giả định mọi packet loss đều tạo một exception. UDP thường im lặng khi datagram bị loại trên đường truyền; timeout ở tầng ứng dụng là cách phát hiện không có phản hồi trong khoảng thời gian chờ.

## 15. Rate control và congestion awareness

UDP không có congestion control tích hợp. Sender có thể gửi nhanh hơn khả năng của receiver hoặc của đường truyền, làm queue tăng, packet bị drop và ảnh hưởng ứng dụng khác.

Một UDP application chạy trên mạng dùng chung cần:

- Giới hạn packet rate và bitrate ở sender.
- Theo dõi loss, RTT, jitter và ECN nếu có.
- Giảm tốc độ khi thấy congestion.
- Tránh retry dồn dập hoặc gửi burst quá lớn.
- Dùng thuật toán congestion control phù hợp với loại ứng dụng; với media thời gian thực có thể dựa trên phản hồi transport/media.
- Không dùng phép thử UDP bitrate cao trên mạng sản xuất khi chưa có phạm vi và giới hạn được cho phép.

Flow control và congestion control là hai vấn đề khác nhau. UDP không có receive window kiểu TCP; nếu receiver xử lý chậm, ứng dụng có thể cần cơ chế backpressure, giới hạn queue hoặc bỏ dữ liệu cũ. Congestion control bảo vệ đường truyền và các flow khác, không chỉ buffer của receiver.

## 16. Bảo mật cho UDP service

UDP không xác thực peer. Địa chỉ IP và port nguồn trong `recvfrom()` không chứng minh người gửi là ai; source address có thể bị giả mạo trong một số mạng. Một UDP service công khai cần thận trọng với request nhỏ có thể kích hoạt response lớn.

Các biện pháp cơ bản:

- Xác thực thông điệp bằng cơ chế mật mã phù hợp nếu dữ liệu hoặc hành động nhạy cảm.
- Dùng DTLS hoặc một giao thức đã được kiểm chứng nếu cần bảo vệ datagram.
- Kiểm tra version, message type, payload length và giá trị trường trước khi xử lý.
- Giới hạn kích thước datagram và bộ nhớ dành cho message đang chờ.
- Rate-limit theo nguồn và toàn dịch vụ; tránh phản hồi lớn cho request chưa xác thực.
- Không đưa bí mật hoặc token dài hạn vào payload không mã hóa.
- Thêm request ID, nonce hoặc replay protection nếu protocol có thao tác nhạy cảm.
- Chỉ bind ra interface công khai khi dịch vụ thực sự cần; firewall giới hạn nguồn/cổng phù hợp.

Checksum UDP phát hiện một số lỗi ngẫu nhiên nhưng không phải chữ ký, MAC hay xác thực. Không dùng checksum thay cho bảo mật.

## 17. IPv4 và IPv6 trong code

Ví dụ trước dùng `AF_INET` và tuple địa chỉ IPv4 `(host, port)`. Với IPv6, dùng `AF_INET6` và địa chỉ socket thường có dạng `(host, port, flowinfo, scope_id)`.

Receiver IPv6 tối giản:

```python
import socket

HOST = "::"  # Wildcard IPv6; dual-stack behavior tùy hệ điều hành
PORT = 50000

with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
    sock.bind((HOST, PORT))
    while True:
        data, peer = sock.recvfrom(2048)
        print(f"{peer}: {data!r}")
```

`::` là wildcard IPv6. Một socket IPv6 có nhận thêm IPv4-mapped traffic hay không phụ thuộc `IPV6_V6ONLY` và mặc định của hệ điều hành. Nếu muốn hành vi nhất quán giữa nền tảng, tạo socket IPv4 và IPv6 riêng hoặc đặt tùy chọn rõ ràng theo nhu cầu.

Sender IPv6:

```python
import socket

DESTINATION = ("::1", 50000)
with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
    sock.sendto(b"hello over IPv6 UDP", DESTINATION)
```

`::1` là loopback IPv6. Để gửi qua mạng, dùng địa chỉ IPv6 có thể định tuyến và scope ID nếu địa chỉ link-local yêu cầu chọn interface.

## 18. Chẩn đoán bằng Wireshark và công cụ hệ điều hành

Khi sender gửi nhưng receiver không thấy datagram, hãy xác định packet biến mất ở đâu.

### Wireshark

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `udp` | Hiển thị datagram UDP |
| `udp.port == 50000` | Tìm packet có source hoặc destination port 50000 |
| `udp.srcport == 50000` | Chỉ tìm source port 50000 |
| `udp.dstport == 50000` | Chỉ tìm destination port 50000 |
| `ip.addr == 127.0.0.1` | Giới hạn packet IPv4 có source hoặc destination là loopback |
| `ipv6.addr == ::1` | Giới hạn packet IPv6 có source hoặc destination là loopback |
| `udp.length < 8` | Tìm giá trị UDP Length nhỏ hơn header tối thiểu nếu packet được giải mã |

Quy trình:

1. Bắt gói trên interface sender và xác nhận datagram rời máy.
2. Bắt gói trên interface receiver và kiểm tra datagram có đến host không.
3. So sánh source/destination IP và port với cấu hình ứng dụng.
4. Kiểm tra UDP Length, checksum và payload.
5. Nếu packet đến host nhưng ứng dụng không nhận, kiểm tra firewall cục bộ, bind address, port conflict và socket buffer.
6. Nếu packet không đến receiver, kiểm tra route, VLAN, NAT, firewall mạng và thiết bị trung gian.

### Linux

```bash
ss -uanp
ip -s link
sudo tcpdump -ni any udp port 50000
```

`ss -uanp` giúp xem UDP socket đã bind và process sở hữu nếu có quyền. `ip -s link` cho biết counter interface. `tcpdump` có thể xác nhận packet xuất hiện ở interface nào; cú pháp và quyền capture phụ thuộc hệ thống.

### Windows

```powershell
Get-NetUDPEndpoint
Get-NetAdapterStatistics
netstat -ano -p udp
```

`Get-NetUDPEndpoint` giúp xem local address/port UDP đang mở. `Get-NetAdapterStatistics` cung cấp một số counter interface. Wireshark hoặc pktmon có thể hỗ trợ capture khi cần xác định packet đến host hay chưa.

## 19. Những nhầm lẫn thường gặp

- **“`sendto()` thành công nghĩa là receiver đã nhận.”** Không. Nó chỉ cho biết dữ liệu được socket cục bộ chấp nhận để gửi.
- **“UDP cần `listen()` và `accept()`.”** Không. UDP dùng `bind()`, `sendto()`, `recvfrom()`; không có TCP-style accept queue.
- **“UDP `connect()` thực hiện handshake.”** Không. Nó đặt peer mặc định ở API/kernel, không gửi TCP SYN hay tạo độ tin cậy.
- **“Một lần `recvfrom()` có thể nhận nửa datagram rồi lần sau nhận phần còn lại.”** Không. Datagram lớn hơn buffer có thể bị cắt hoặc báo lỗi; phần dư không trở thành datagram tiếp theo.
- **“`recvfrom()` trả dữ liệu rỗng nghĩa là peer đã đóng.”** Không. UDP datagram 0 byte hợp lệ.
- **“UDP luôn giữ thứ tự gửi.”** Không. Datagram có thể đến sai thứ tự, mất hoặc lặp.
- **“UDP không cần timeout.”** Không. Nếu ứng dụng chờ response, cần timeout và chính sách xử lý.
- **“Thêm ACK là đủ để UDP đáng tin cậy.”** Không. Cần sequence/request ID, retry có giới hạn, deduplication, deadline và congestion control phù hợp.
- **“Datagram càng lớn càng hiệu quả.”** Không. Datagram lớn có thể bị phân mảnh; mất một fragment có thể làm mất toàn bộ datagram.
- **“UDP không cần congestion control.”** Không. Ứng dụng UDP phải kiểm soát tốc độ để tránh gây quá tải mạng.
- **“Checksum UDP xác thực người gửi.”** Không. Checksum phát hiện lỗi ngẫu nhiên, không cung cấp xác thực mật mã.
- **“Bind `0.0.0.0` nghĩa là sender gửi đến `0.0.0.0`.”** Không. Đây là wildcard địa chỉ local cho receiver, không phải địa chỉ đích dùng để gửi.

## 20. Bài thực hành

1. **Chạy sender/receiver cơ bản:** chạy receiver trên port `50000`, gửi một payload từ sender loopback và xác nhận địa chỉ peer cùng dữ liệu nhận được.
2. **Thử nhiều datagram:** gửi ba message khác nhau. Xác nhận receiver nhận từng datagram riêng khi chúng đến; không giả định thứ tự trong mạng ngoài loopback.
3. **Thử datagram rỗng:** gửi `b""` và quan sát receiver nhận payload độ dài 0. Giải thích vì sao đây không phải EOF.
4. **Thử timeout:** dừng echo server, chạy client có timeout và quan sát cách chương trình xử lý không có response.
5. **Thử UDP connect:** chạy echo server và client dùng `connect()`/`send()`/`recv()`. Giải thích vì sao thao tác connect không có TCP handshake.
6. **Thử buffer nhận:** gửi payload lớn hơn buffer receiver. Quan sát hành vi trên hệ điều hành đang dùng; không giả định phần dư được đọc ở lần tiếp theo.
7. **Thử header ứng dụng:** encode/decode version, message type, sequence và request ID. Gửi datagram thiếu header hoặc payload length không khớp và xác nhận receiver từ chối.
8. **Thử retry có giới hạn:** cố ý không trả ACK cho một request. Thử timeout và exponential backoff với retry budget nhỏ; đảm bảo receiver deduplicate request ID.
9. **Quan sát packet:** dùng Wireshark lọc `udp.port == 50000`, so sánh payload, UDP Length và địa chỉ nguồn/đích.
10. **So sánh hai máy:** chạy sender/receiver trên hai host trong lab, kiểm tra firewall, route và interface bằng capture ở cả hai đầu.

Chỉ chạy thử nghiệm trên máy và mạng bạn kiểm soát. Dùng payload nhỏ và bitrate thấp; không phát datagram tốc độ cao trên mạng dùng chung.

## 21. Kiểm tra mức độ nắm vững

Trước khi chuyển sang bài lập trình UDP tiếp theo, hãy tự trả lời:

- [ ] Sender và receiver UDP cần những lời gọi socket nào?
- [ ] Vì sao receiver cần `bind()` vào port đã biết?
- [ ] `sendto()` trả về điều gì và không chứng minh điều gì?
- [ ] `recvfrom()` trả về dữ liệu và thông tin peer như thế nào?
- [ ] UDP giữ ranh giới datagram khác TCP byte stream ra sao?
- [ ] UDP datagram rỗng có ý nghĩa gì?
- [ ] Buffer nhận quá nhỏ có thể gây hậu quả nào?
- [ ] UDP `connect()` khác TCP `connect()` như thế nào?
- [ ] Vì sao timeout không tự tạo retransmission?
- [ ] Khi nào ứng dụng cần sequence number, ACK, retry và deduplication?
- [ ] Vì sao cần giới hạn datagram theo MTU/PMTU?
- [ ] Làm thế nào kiểm tra packet đã rời sender, đến receiver và được chuyển tới socket?

Bạn đã nắm vững chủ đề khi có thể viết một sender và receiver UDP chạy được, giải thích chính xác semantics của từng lời gọi socket, xử lý timeout và dữ liệu không hợp lệ, đồng thời chẩn đoán được sự khác nhau giữa packet không đến host và packet đến host nhưng ứng dụng không nhận.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Datagram | Đơn vị dữ liệu UDP độc lập, giữ ranh giới khi gửi/nhận |
| `SOCK_DGRAM` | Kiểu socket datagram thường dùng với UDP |
| `bind()` | Gắn socket với địa chỉ/cổng cục bộ |
| `sendto()` | Gửi một datagram đến địa chỉ/cổng đích cụ thể |
| `recvfrom()` | Nhận một datagram và trả địa chỉ nguồn |
| UDP `connect()` | Đặt peer mặc định cho socket UDP; không có TCP handshake |
| Ephemeral port | Cổng nguồn tạm thời do hệ điều hành thường tự chọn cho sender |
| Timeout | Giới hạn thời gian ứng dụng chờ một thao tác hoặc phản hồi |
| Sequence number | Trường ứng dụng giúp nhận biết thứ tự, mất hoặc trùng datagram |
| Request ID | Định danh request để ghép response và deduplicate retry |
| Idempotency | Tính chất thao tác lặp lại không làm thay đổi kết quả sau lần đầu |
| PMTU | Path Maximum Transmission Unit; kích thước packet tối đa phù hợp trên đường đi |
| Fragmentation | Chia IP packet thành fragment; mất một fragment có thể làm mất toàn datagram |
| Congestion control | Điều chỉnh tốc độ gửi để tránh gây quá tải mạng |
