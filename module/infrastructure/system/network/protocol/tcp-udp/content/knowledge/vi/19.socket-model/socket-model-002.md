# socket, bind, listen, accept, connect và close

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta phân biệt TCP truyền một luồng byte có kết nối với UDP chuyển các datagram độc lập. Ứng dụng sử dụng hai giao thức này thông qua **socket**: một điểm cuối giao tiếp do hệ điều hành cung cấp. Các lời gọi `socket()`, `bind()`, `listen()`, `accept()`, `connect()` và `close()` tạo nên vòng đời phổ biến của socket, đặc biệt khi xây dựng máy chủ và máy khách.

Các lời gọi này có vai trò khác nhau. `socket()` tạo socket; `bind()` gắn socket với địa chỉ IP và cổng cục bộ; `listen()` đưa socket TCP vào trạng thái chờ kết nối; `accept()` lấy một kết nối TCP đến và trả về socket riêng để trao đổi dữ liệu; `connect()` khởi tạo kết nối TCP hoặc thiết lập peer mặc định cho UDP; `close()` giải phóng tham chiếu đến socket và bắt đầu quá trình đóng phù hợp với giao thức. Hiểu đúng trình tự giúp tránh lỗi cổng, bind sai địa chỉ, nhầm socket lắng nghe với socket dữ liệu và đóng kết nối không đúng cách.

## 1. Socket là gì?

Socket là giao diện lập trình để ứng dụng trao đổi dữ liệu qua mạng hoặc giữa các tiến trình trên cùng máy. Với socket Internet, ứng dụng thường chọn:

- **Address family:** họ địa chỉ, ví dụ `AF_INET` cho IPv4 và `AF_INET6` cho IPv6.
- **Socket type:** kiểu giao tiếp, thường là `SOCK_STREAM` cho TCP hoặc `SOCK_DGRAM` cho UDP.
- **Protocol:** giao thức vận chuyển cụ thể, thường để `0` để hệ điều hành chọn giao thức mặc định phù hợp với family/type.

Ví dụ trong Python:

```python
import socket

# TCP/IPv4
tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# UDP/IPv4
udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

tcp_sock.close()
udp_sock.close()
```

Một socket mạng thường được nhận diện trong quá trình giao tiếp bằng giao thức và các địa chỉ/cổng liên quan. Với TCP, một kết nối được phân biệt bởi bộ bốn địa chỉ IP nguồn, cổng nguồn, địa chỉ IP đích và cổng đích, cùng giao thức TCP. Với UDP, socket được gắn với địa chỉ cục bộ và có thể nhận datagram từ nhiều peer nếu ứng dụng không giới hạn peer.

Socket là đối tượng ở tầng API của hệ điều hành. Nó không đồng nghĩa với một cổng mạng: cổng là số trong header TCP/UDP; socket còn có trạng thái, kiểu giao tiếp, địa chỉ liên kết và hàng đợi dữ liệu riêng.

## 2. Vòng đời TCP server và client

Máy chủ TCP thường tạo socket, bind vào địa chỉ/cổng, gọi listen để chờ kết nối, rồi gọi accept để nhận từng kết nối đến. Máy khách thường tạo socket rồi gọi connect đến địa chỉ/cổng máy chủ.

```text
TCP SERVER                                  TCP CLIENT
    |                                           |
 socket()                                    socket()
    |                                           |
 bind(IP, port)                                 |
    |                                      connect(IP, port)
 listen()                                      |
    |<----------- TCP handshake -------------->|
 accept()                                      |
    |                                           |
 recv()/send() <-----------------------> send()/recv()
    |                                           |
 close(connected socket)                   close(client socket)
    |                                           |
 close(listening socket)                        |
```

Handshake TCP thường gồm SYN, SYN-ACK và ACK. `connect()` ở máy khách thường chỉ trả về thành công sau khi kết nối được thiết lập theo ngữ nghĩa của API; `accept()` ở máy chủ trả về một socket mới đại diện cho kết nối đó.

Điểm quan trọng: socket lắng nghe và socket kết nối là hai đối tượng khác nhau. Máy chủ giữ socket lắng nghe để tiếp tục nhận kết nối mới; mỗi lần `accept()` thành công, hệ điều hành trả về socket kết nối riêng để ứng dụng trao đổi dữ liệu với một client.

## 3. `socket()` — tạo socket

`socket()` yêu cầu hệ điều hành tạo một socket có họ địa chỉ, kiểu và giao thức xác định. Nếu thành công, API trả về một socket handle hoặc file descriptor mà ứng dụng dùng trong các lời gọi tiếp theo.

Ví dụ:

```python
import socket

tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
udp_server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
```

Các lựa chọn phổ biến:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| Address family | `AF_INET` | Dùng địa chỉ IPv4. |
| Address family | `AF_INET6` | Dùng địa chỉ IPv6. |
| Socket type | `SOCK_STREAM` | Socket dạng luồng; với Internet thường là TCP. |
| Socket type | `SOCK_DGRAM` | Socket datagram; với Internet thường là UDP. |
| Protocol | `0` | Chọn giao thức mặc định theo family và type. |

Tạo socket chưa có nghĩa là đã gắn cổng, đã lắng nghe hoặc đã kết nối. Các bước đó được thực hiện bằng những lời gọi riêng. Nếu không gọi `bind()` hoặc không chỉ định địa chỉ cục bộ theo cách khác, hệ điều hành thường tự chọn địa chỉ/cổng nguồn khi socket bắt đầu giao tiếp.

## 4. `bind()` — gắn socket với địa chỉ cục bộ

`bind()` gắn socket với một địa chỉ cục bộ, thường là cặp địa chỉ IP và cổng. Máy chủ thường bind vào cổng dịch vụ đã biết để client có thể tìm đến. Ví dụ, máy chủ ứng dụng có thể bind vào TCP `8080` hoặc UDP `9000`.

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(("0.0.0.0", 8080))
```

Trong ví dụ này:

- `0.0.0.0` là địa chỉ IPv4 wildcard, nghĩa là bind trên các giao diện IPv4 cục bộ phù hợp.
- `8080` là cổng cục bộ mà socket yêu cầu sử dụng.
- Lệnh này chưa đưa socket TCP vào trạng thái lắng nghe; cần gọi `listen()` sau đó.

### Bind vào địa chỉ nào?

| Địa chỉ bind | Ý nghĩa thường gặp |
|---|---|
| `127.0.0.1` | Chỉ nhận kết nối IPv4 loopback từ chính máy đó. Máy khác trong mạng không kết nối trực tiếp đến địa chỉ này. |
| `0.0.0.0` | Nhận trên các giao diện IPv4 cục bộ phù hợp, tùy cấu hình hệ điều hành và firewall. |
| Một địa chỉ IPv4 cụ thể | Chỉ bind vào giao diện/địa chỉ đó; hữu ích khi máy có nhiều mạng. |
| `::1` | Địa chỉ loopback IPv6. |
| `::` | Địa chỉ IPv6 wildcard; khả năng nhận cả IPv4-mapped connection phụ thuộc cấu hình dual-stack của hệ điều hành/socket. |

Không nên dùng wildcard một cách máy móc. Nếu dịch vụ chỉ nên truy cập nội bộ, bind vào loopback hoặc giao diện riêng có thể giảm phạm vi tiếp cận. Nếu cần nhận từ mạng LAN, phải bind vào địa chỉ phù hợp và kiểm tra firewall.

### Lỗi bind thường gặp

- **Address already in use:** cổng đã được socket khác sử dụng, hoặc socket cũ còn trạng thái khiến việc bind bị từ chối theo quy tắc hệ điều hành. Kiểm tra tiến trình đang giữ cổng và các tùy chọn socket phù hợp như `SO_REUSEADDR` khi cần.
- **Permission denied:** một số hệ điều hành hạn chế bind vào các cổng đặc quyền hoặc cổng hệ thống nếu tiến trình không có quyền cần thiết.
- **Cannot assign requested address:** địa chỉ IP yêu cầu không được cấu hình trên máy hoặc không thuộc giao diện có thể bind.

`SO_REUSEADDR` và `SO_REUSEPORT` có quy tắc khác nhau giữa hệ điều hành. Không bật chúng tùy tiện để che lỗi xung đột cổng; cần hiểu mục tiêu như khởi động lại server nhanh, chia tải giữa nhiều socket hay bind multicast.

## 5. `listen()` — đưa TCP socket vào trạng thái chờ kết nối

`listen()` chỉ áp dụng cho socket kiểu stream có hỗ trợ chế độ lắng nghe, thường là TCP. Sau khi bind, máy chủ gọi `listen()` để báo cho hệ điều hành rằng socket sẽ nhận kết nối TCP đến.

```python
server.listen(128)
```

Tham số backlog gợi ý kích thước hàng đợi kết nối đang chờ được ứng dụng chấp nhận. Ý nghĩa và giới hạn thực tế phụ thuộc hệ điều hành; hệ điều hành có thể giới hạn hoặc điều chỉnh giá trị. Backlog không phải số lượng client tối đa mà server có thể phục vụ trong toàn bộ vòng đời, cũng không phải số socket kết nối đang hoạt động.

Sau `listen()`, socket trở thành **listening socket**. Nó không được dùng như socket dữ liệu thông thường cho từng client. Ứng dụng gọi `accept()` để lấy kết nối.

UDP không gọi `listen()`: UDP không có handshake TCP và không có trạng thái listening theo mô hình stream. Một UDP server thường tạo socket, bind vào cổng rồi gọi `recvfrom()` hoặc `recv()` để nhận datagram.

## 6. `accept()` — nhận kết nối TCP và tạo socket riêng

`accept()` lấy một kết nối TCP đang chờ từ hàng đợi của listening socket. Khi thành công, API trả về một socket mới cùng địa chỉ peer. Socket mới dùng để trao đổi dữ liệu với client cụ thể đó.

```python
conn, client_address = server.accept()
print("Client connected:", client_address)

data = conn.recv(4096)
conn.sendall(b"Received: " + data)

conn.close()
```

`server` vẫn là listening socket. Đóng `conn` kết thúc việc sử dụng socket kết nối đó, nhưng không tự đóng `server`. Máy chủ có thể gọi `accept()` tiếp để nhận client khác.

Một server đơn giản có thể xử lý từng client tuần tự. Server thực tế thường dùng thread, process, event loop hoặc cơ chế bất đồng bộ để phục vụ nhiều kết nối đồng thời. Dù dùng mô hình nào, mỗi kết nối TCP vẫn có trạng thái và socket kết nối riêng.

### Ví dụ TCP server hoàn chỉnh tối giản

```python
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(16)
    print(f"Listening on {HOST}:{PORT}")

    conn, peer = listener.accept()
    with conn:
        print("Accepted:", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"OK: " + data)
```

Đây là ví dụ minh họa một client và một lần đọc. Trong ứng dụng thật, TCP là luồng byte nên `recv(1024)` có thể trả về ít byte hơn dữ liệu ứng dụng đã gửi; cần framing và vòng lặp đọc/ghi phù hợp với giao thức ứng dụng.

## 7. `connect()` — khởi tạo kết nối hoặc chọn peer UDP

### Với TCP

Máy khách TCP thường gọi `connect()` để yêu cầu thiết lập kết nối đến địa chỉ IP và cổng máy chủ:

```python
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(("192.0.2.20", 8080))
client.sendall(b"Hello server")
reply = client.recv(1024)
client.close()
```

`connect()` thường làm hệ điều hành thực hiện TCP handshake. Nếu máy chủ không lắng nghe, đường mạng bị chặn hoặc hết thời gian chờ, lời gọi có thể thất bại với lỗi tương ứng. Với socket non-blocking, kết quả ban đầu có thể báo thao tác đang tiến hành; ứng dụng phải kiểm tra trạng thái hoàn tất theo API của hệ điều hành.

Sau khi kết nối thành công, hệ điều hành đã xác định cả địa chỉ/cổng cục bộ và địa chỉ/cổng peer. Nếu ứng dụng chưa bind cục bộ, hệ điều hành thường tự chọn địa chỉ nguồn và cổng tạm thời.

### Với UDP

UDP không có handshake ở tầng vận chuyển. Tuy vậy, nhiều API vẫn cho phép gọi `connect()` trên socket UDP. Trong trường hợp này, `connect()` thường thiết lập peer mặc định cho socket, giúp ứng dụng dùng `send()`/`recv()` thay vì luôn chỉ định địa chỉ bằng `sendto()`/`recvfrom()`.

```python
import socket

udp_client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_client.connect(("192.0.2.20", 9000))
udp_client.send(b"status?")
reply = udp_client.recv(2048)
udp_client.close()
```

Đối với UDP, `connect()` không thiết lập kết nối tin cậy, không gửi SYN, không thương lượng sequence number và không tạo ACK. Nó chỉ cấu hình peer mặc định ở tầng socket; trên nhiều hệ điều hành, datagram nhận được từ peer khác sẽ không được giao qua socket đã connect theo cách thông thường. Một số lỗi ICMP như Port Unreachable cũng có thể được báo cho socket, nhưng điều đó không biến UDP thành giao thức có kết nối.

UDP server thường không cần gọi `accept()`. Nó bind vào cổng rồi dùng `recvfrom()` để nhận datagram cùng địa chỉ người gửi; sau đó có thể trả lời bằng `sendto()` đến địa chỉ đó.

## 8. `close()` — giải phóng socket và kết thúc giao tiếp

`close()` đóng handle hoặc file descriptor của socket trong tiến trình và giải phóng tham chiếu mà tiến trình đang giữ. Với TCP, khi socket được đóng theo cách thông thường và không còn tham chiếu liên quan, hệ điều hành thực hiện quá trình đóng TCP phù hợp, thường bao gồm gửi FIN khi dữ liệu đã được xử lý theo chính sách stack.

Đóng socket không đồng nghĩa peer đã nhận hoặc xử lý toàn bộ dữ liệu ứng dụng. Nếu cần bảo đảm ứng dụng đích đã xử lý một yêu cầu, phải có phản hồi ở tầng ứng dụng. TCP ACK xác nhận byte ở tầng vận chuyển, không xác nhận nghiệp vụ đã hoàn tất.

### Đóng TCP theo hướng có trật tự

TCP là full-duplex: mỗi chiều truyền có thể được đóng độc lập. Khi một bên hoàn tất gửi, nó có thể gửi FIN để đóng chiều gửi của mình; bên kia xác nhận và vẫn có thể gửi dữ liệu theo chiều còn lại trước khi đóng.

```text
Client                                      Server
  |                                            |
  |---------------- FIN ---------------------->|
  |<--------------- ACK -----------------------|
  |                                            |
  |<--------------- FIN -----------------------|
  |---------------- ACK ---------------------->|
  |                                            |
```

Đây là sơ đồ đóng kết nối thông thường ở mức khái quát. Thứ tự gói có thể gộp ACK với FIN, và các tình huống reset hoặc lỗi mạng có thể tạo luồng đóng khác.

### `shutdown()` khác `close()` như thế nào?

Trên các API socket phổ biến, `shutdown()` cho phép ngừng gửi, ngừng nhận hoặc ngừng cả hai chiều trên socket mà không nhất thiết giải phóng handle ngay lập tức. Với TCP, `shutdown(SHUT_WR)` thường báo rằng ứng dụng không gửi thêm dữ liệu và cho phép TCP gửi FIN sau dữ liệu đã xếp hàng. Ứng dụng vẫn có thể tiếp tục đọc dữ liệu chiều ngược lại.

`close()` giải phóng handle của tiến trình. Tùy hệ điều hành và việc có handle/descriptor được nhân bản hay không, trạng thái socket có thể tiếp tục tồn tại trong kernel để hoàn tất đóng TCP. Không nên dùng `close()` như bằng chứng rằng peer đã nhận dữ liệu cuối cùng; nếu cần giao thức kết thúc rõ ràng, hãy trao đổi thông điệp hoàn tất và xác nhận ở tầng ứng dụng trước khi đóng.

### TIME_WAIT

Trong một số lần đóng TCP, endpoint chủ động gửi FIN cuối cùng hoặc xác nhận FIN cuối cùng sẽ đi vào trạng thái `TIME_WAIT` theo quy tắc TCP. Trạng thái này giúp xử lý các segment cũ còn tồn tại trên mạng và cho phép truyền lại ACK cuối nếu cần. `TIME_WAIT` là trạng thái TCP bình thường, không nhất thiết là rò rỉ socket. Khi chẩn đoán lỗi bind lại cổng, hãy xem địa chỉ, cổng, giao thức và tùy chọn socket cùng trạng thái kết nối thay vì kết luận chỉ từ việc thấy TIME_WAIT.

## 9. UDP socket: bind, sendto, recvfrom và close

Vòng đời UDP đơn giản hơn vì không có `listen()` hoặc `accept()`:

```text
UDP SERVER                                  UDP CLIENT
    |                                           |
 socket()                                    socket()
    |                                           |
 bind(IP, port)                                 |
    |                              sendto(data, server_address)
 recvfrom() <-----------------------------------|
    |                                           |
 sendto(reply, client_address) ----------------> recvfrom()
    |                                           |
 close()                                     close()
```

Ví dụ UDP server:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("127.0.0.1", 9000))
    print("UDP server ready")

    data, peer = server.recvfrom(2048)
    print("Received from", peer, data)
    server.sendto(b"ACK", peer)
```

Socket UDP đã bind có thể nhận datagram từ nhiều peer. Mỗi datagram giữ ranh giới riêng; một lần `recvfrom()` nhận một datagram, nhưng nếu buffer quá nhỏ, dữ liệu còn lại có thể bị cắt bỏ tùy API. Không nên giả định UDP sẽ ghép các datagram liên tiếp thành một luồng như TCP.

Máy khách UDP có thể bỏ qua `bind()` và để hệ điều hành tự chọn cổng nguồn khi gửi lần đầu. Nếu cần một cổng nguồn cố định hoặc cần nhận datagram tại cổng đã biết, ứng dụng có thể bind tường minh.

## 10. Bảng tổng hợp các lời gọi socket

| Lời gọi | TCP server | TCP client | UDP server/client |
|---|---|---|---|
| `socket()` | Tạo listening socket | Tạo socket để kết nối | Tạo socket datagram |
| `bind()` | Thường bind cổng dịch vụ | Tùy chọn; hệ điều hành có thể tự chọn cổng nguồn | Server thường bind; client tùy nhu cầu |
| `listen()` | Có, sau bind | Không | Không |
| `accept()` | Có, tạo socket kết nối riêng | Không | Không |
| `connect()` | Không cần cho listening socket; có thể dùng cho socket TCP hướng peer | Có, khởi tạo kết nối TCP | Tùy chọn, chọn peer mặc định; không có handshake UDP |
| `send()` / `recv()` | Dùng trên socket đã accept | Dùng sau connect | Dùng khi UDP socket đã connect |
| `sendto()` / `recvfrom()` | Không phải luồng giao tiếp thông thường | Không phải luồng giao tiếp thông thường | Dùng phổ biến để gửi/nhận datagram và địa chỉ peer |
| `shutdown()` | Có thể đóng một chiều hoặc hai chiều | Có thể đóng một chiều hoặc hai chiều | Không có ngữ nghĩa FIN của UDP; hỗ trợ tùy API và hệ điều hành |
| `close()` | Đóng socket kết nối và cuối cùng listening socket | Đóng socket client | Đóng socket datagram |

Không phải mọi API đều bắt buộc gọi các hàm theo cùng một hình thức. Bảng mô tả mô hình Internet socket phổ biến; chi tiết có thể khác giữa POSIX, Winsock, Python và các runtime khác.

## 11. Ví dụ hoàn chỉnh: TCP client/server

Để quan sát vòng đời, chạy server trước trong một terminal:

```python
# server.py
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print("Waiting for a client...")

    conn, peer = listener.accept()
    with conn:
        print("Connected:", peer)
        data = conn.recv(1024)
        print("Data:", data)
        conn.sendall(b"Hello from server")
```

Sau đó chạy client trong terminal khác:

```python
# client.py
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("127.0.0.1", 8080))
    client.sendall(b"Hello from client")
    response = client.recv(1024)
    print("Response:", response)
```

Quan sát thứ tự: server tạo socket, bind, listen rồi accept; client tạo socket rồi connect; hai bên trao đổi byte; sau đó các socket được đóng. Ví dụ chỉ dùng một lần đọc nhỏ để minh họa API. Giao thức thật cần framing, vòng lặp đọc đủ dữ liệu và xử lý nhiều client.

## 12. Chẩn đoán socket và cổng trên máy thật

Khi ứng dụng không kết nối được, hãy kiểm tra socket đang ở trạng thái nào và tiến trình nào đang giữ cổng.

Trên Linux:

```bash
# TCP đang lắng nghe, kèm tiến trình nếu có quyền
sudo ss -lntp

# UDP endpoint đang bind
sudo ss -lnup

# Tất cả TCP connection cùng trạng thái
sudo ss -tanp

# Chi tiết cổng 8080
sudo ss -lntp 'sport = :8080'
```

Trên Windows PowerShell:

```powershell
# TCP đang lắng nghe
Get-NetTCPConnection -State Listen

# Các endpoint UDP
Get-NetUDPEndpoint

# Kiểm tra khả năng kết nối TCP đến server
Test-NetConnection 127.0.0.1 -Port 8080
```

`Test-NetConnection -Port` kiểm tra kết nối TCP. Nó không xác nhận ứng dụng xử lý đúng giao thức ở tầng ứng dụng và không kiểm tra UDP.

Một số dấu hiệu thường gặp:

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| `Connection refused` | Máy đích có thể truy cập được nhưng không có socket TCP phù hợp đang lắng nghe, hoặc thiết bị chủ động từ chối. |
| Timeout khi connect | Firewall, route, NAT, máy chủ không phản hồi hoặc gói bị loại bỏ trên đường đi. |
| `Address already in use` khi bind | Socket khác đang dùng cổng hoặc trạng thái/tùy chọn bind không tương thích. |
| Client chỉ kết nối được trên server nhưng không từ máy khác | Server có thể chỉ bind vào loopback; kiểm tra địa chỉ bind và firewall. |
| UDP gửi không lỗi nhưng không có phản hồi | `sendto()` không xác nhận giao hàng; kiểm tra socket nhận, cổng, firewall và logic phản hồi ở cả hai đầu. |
| Server nhận kết nối nhưng không đọc đủ thông điệp | TCP là luồng byte; kiểm tra framing và vòng lặp `recv()`. |

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `socket()` đã mở cổng cho máy khác truy cập. | `socket()` chỉ tạo socket; server cần bind và với TCP cần listen. |
| `bind()` làm TCP handshake bắt đầu. | `bind()` gắn địa chỉ cục bộ; TCP client thường khởi tạo handshake bằng `connect()`. |
| `listen()` dùng cho cả TCP và UDP. | `listen()` thuộc mô hình socket hướng kết nối như TCP; UDP server bind rồi nhận datagram. |
| `accept()` trả về chính listening socket. | `accept()` trả về socket kết nối mới; listening socket vẫn chờ client khác. |
| UDP `connect()` tạo kết nối tin cậy. | Nó chọn peer mặc định ở tầng socket; UDP vẫn không có handshake, ACK hay retransmission tích hợp. |
| `close()` chứng minh peer đã xử lý dữ liệu. | `close()` giải phóng handle và khởi động/tiếp tục đóng socket; xác nhận nghiệp vụ cần giao thức ứng dụng. |
| TCP `recv()` luôn trả đủ dữ liệu của một lần `send()`. | TCP là luồng byte; ứng dụng phải tự framing và đọc đủ theo quy tắc. |
| TIME_WAIT luôn là lỗi hoặc rò rỉ. | Đây là trạng thái TCP bình thường để xử lý segment cũ và ACK cuối. |

## 14. Ghi nhớ

- Socket là điểm cuối giao tiếp do hệ điều hành cung cấp; nó không đồng nghĩa với số cổng.
- `socket()` tạo socket; `bind()` gắn địa chỉ/cổng cục bộ.
- TCP server gọi `listen()` rồi `accept()`; mỗi `accept()` thành công trả về socket kết nối riêng.
- TCP client gọi `connect()` để khởi tạo handshake và thiết lập kết nối.
- UDP không dùng `listen()` hoặc `accept()`; server thường bind rồi dùng `recvfrom()`/`sendto()`.
- UDP `connect()` chỉ thiết lập peer mặc định ở tầng socket, không tạo độ tin cậy hay handshake TCP.
- `close()` giải phóng handle; TCP có thể thực hiện đóng theo FIN và trạng thái TIME_WAIT. `shutdown()` có thể đóng một chiều trước khi giải phóng handle.
- Khi chẩn đoán, kiểm tra địa chỉ bind, cổng, trạng thái socket, firewall và đúng giao thức TCP/UDP.

Hiểu vòng đời socket giúp xác định chính xác ứng dụng đang tạo endpoint, chờ kết nối, chấp nhận client, gửi/nhận dữ liệu hay đóng giao tiếp. Khi kết hợp kiến thức này với TCP handshake, UDP datagram và công cụ như `ss`, `Get-NetTCPConnection` hoặc Wireshark, ta có thể khoanh vùng lỗi mạng từ socket đến đường truyền và ứng dụng.
