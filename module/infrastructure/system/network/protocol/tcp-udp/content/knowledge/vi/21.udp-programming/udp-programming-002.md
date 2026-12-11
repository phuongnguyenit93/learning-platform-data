# Bind cổng nhận, chọn đích và phân biệt từng bên gửi

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta phân biệt TCP truyền một luồng byte có kết nối với UDP chuyển các datagram độc lập. Với UDP, ứng dụng thường tạo socket datagram, bind vào địa chỉ/cổng cục bộ nếu cần nhận tại một endpoint cố định, rồi dùng `sendto()` để chọn địa chỉ đích cho từng datagram và `recvfrom()` để nhận dữ liệu kèm địa chỉ bên gửi.

Khác với TCP, một UDP socket đã bind có thể nhận datagram từ nhiều máy gửi khác nhau. Vì vậy, máy chủ cần đọc địa chỉ nguồn mà `recvfrom()` trả về để biết datagram đến từ endpoint nào và gửi phản hồi đúng nơi. Cần phân biệt rõ địa chỉ cục bộ mà socket bind, địa chỉ đích mà ứng dụng gửi tới và địa chỉ nguồn quan sát được ở phía nhận. Bài học này đi qua cách bind cổng, chọn đích, nhận diện nhiều peer, xử lý phản hồi và các lưu ý khi triển khai UDP server/client.

## 1. Địa chỉ và cổng trong một UDP datagram

Một datagram UDP được truyền trong gói IP và có bốn trường header: Source Port, Destination Port, Length và Checksum. Địa chỉ IP nguồn/đích nằm trong header IP; cổng nguồn/đích nằm trong header UDP.

Ví dụ, máy khách `192.0.2.10` gửi datagram đến máy chủ `203.0.113.20` trên UDP port `9000`:

```text
IP source:       192.0.2.10
UDP source port: 53124
IP destination:  203.0.113.20
UDP dest port:   9000

Datagram:
192.0.2.10:53124  ---- UDP ---->  203.0.113.20:9000
```

Trong ví dụ này:

- `203.0.113.20:9000` là endpoint nhận mà ứng dụng máy chủ cung cấp.
- `192.0.2.10:53124` là endpoint nguồn được quan sát trong datagram.
- Cổng nguồn `53124` có thể do hệ điều hành tự cấp nếu máy khách không bind cổng nguồn tường minh.

UDP không thiết lập kết nối trước khi gửi datagram. Mỗi lần gửi có thể chỉ định một địa chỉ đích; máy nhận không cần có trạng thái kết nối TCP để tiếp nhận datagram. Tuy nhiên, socket nhận phải được bind vào địa chỉ/cổng phù hợp và đường mạng, firewall phải cho phép lưu lượng đến.

## 2. `bind()` — chọn địa chỉ và cổng cục bộ để nhận

`bind()` gắn socket với địa chỉ cục bộ của máy đang chạy ứng dụng. Với UDP server, thao tác này thường được dùng để đăng ký cổng dịch vụ mà client sẽ gửi datagram đến.

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 9000))
```

Ở đây:

- `AF_INET` chọn địa chỉ IPv4.
- `SOCK_DGRAM` tạo socket datagram, thường dùng UDP.
- `0.0.0.0` là địa chỉ wildcard IPv4, cho phép bind trên các địa chỉ IPv4 cục bộ phù hợp.
- `9000` là cổng UDP cục bộ mà ứng dụng muốn nhận datagram.

Bind không gửi thông báo đến client và cũng không tạo handshake. Nó thiết lập endpoint cục bộ trong hệ điều hành để datagram phù hợp có thể được phân phối đến socket.

### Chọn địa chỉ bind phù hợp

| Địa chỉ bind | Phạm vi thường gặp | Khi nào dùng |
|---|---|---|
| `127.0.0.1` | IPv4 loopback, chỉ máy cục bộ | Dịch vụ UDP chỉ dùng giữa các tiến trình trên cùng máy. |
| `0.0.0.0` | Các giao diện IPv4 cục bộ phù hợp | Server cần nhận từ nhiều giao diện IPv4. |
| Địa chỉ IPv4 cụ thể, ví dụ `192.0.2.20` | Giao diện có địa chỉ đó | Máy có nhiều giao diện và dịch vụ chỉ nên nhận trên một mạng. |
| `::1` | IPv6 loopback | Dịch vụ chỉ dùng trên máy cục bộ qua IPv6. |
| `::` | Các giao diện IPv6 cục bộ phù hợp | Server cần nhận qua IPv6; khả năng nhận IPv4-mapped phụ thuộc cấu hình dual-stack. |

Không nên mặc định bind `0.0.0.0` hoặc `::` cho mọi dịch vụ. Nếu chỉ cần giao tiếp nội bộ, bind loopback giúp thu hẹp phạm vi tiếp cận. Nếu cần nhận từ LAN, chọn địa chỉ phù hợp và kiểm tra firewall của hệ điều hành cùng thiết bị mạng.

### Bind cổng cố định hay để hệ điều hành tự chọn?

Server thường bind một cổng cố định vì client cần biết nơi gửi datagram. Client thường không cần bind tường minh: khi gửi datagram đầu tiên, hệ điều hành có thể tự chọn địa chỉ nguồn và một cổng tạm thời khả dụng.

Nếu ứng dụng cần một cổng nguồn cố định, ví dụ một giao thức yêu cầu peer gửi phản hồi đến cổng đã biết, client có thể bind trước khi gửi:

```python
client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.bind(("0.0.0.0", 53000))
client.sendto(b"hello", ("203.0.113.20", 9000))
```

Việc bind cổng nguồn cố định có thể thất bại nếu cổng đã được socket khác sử dụng hoặc không được phép. Với client thông thường, để hệ điều hành chọn cổng tạm thời thường đơn giản hơn.

## 3. `sendto()` — chọn địa chỉ đích cho từng datagram

`sendto()` gửi một datagram đến địa chỉ đích được truyền trong chính lời gọi. Với socket IPv4 trong Python, địa chỉ thường là tuple `(host, port)`.

```python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
destination = ("203.0.113.20", 9000)

sent = client.sendto(b"status?", destination)
print("Payload bytes accepted for sending:", sent)

client.close()
```

Ứng dụng có thể gửi đến các đích khác nhau bằng cùng một UDP socket:

```python
targets = [
    ("203.0.113.20", 9000),
    ("203.0.113.21", 9000),
]

for target in targets:
    client.sendto(b"health-check", target)
```

Mỗi lần `sendto()` tạo một datagram độc lập với đích được chỉ định. UDP không tự xác nhận rằng datagram đã đến đích hoặc ứng dụng đích đã xử lý. Giá trị trả về từ `sendto()` cho biết số byte payload mà API đã chấp nhận gửi; nó không phải ACK từ máy nhận.

### Chọn đích bằng tên miền

Ứng dụng có thể nhận hostname thay vì địa chỉ IP. Nên dùng API phân giải tên hỗ trợ cả IPv4 và IPv6, chẳng hạn `getaddrinfo()`:

```python
import socket

host = "service.example"
port = 9000

addresses = socket.getaddrinfo(
    host,
    port,
    type=socket.SOCK_DGRAM,
)

family, socktype, proto, canonname, sockaddr = addresses[0]
client = socket.socket(family, socktype, proto)
client.sendto(b"hello", sockaddr)
client.close()
```

`getaddrinfo()` có thể trả về nhiều kết quả tùy DNS, cấu hình máy và họ địa chỉ được hỗ trợ. Ví dụ chọn kết quả đầu tiên để minh họa; ứng dụng cần có chính sách thử các địa chỉ khác nếu kết nối/gửi đến một địa chỉ không hoạt động. Với IPv6, `sockaddr` có cấu trúc khác tuple IPv4 và nên dùng trực tiếp kết quả do `getaddrinfo()` trả về.

## 4. `recvfrom()` — nhận datagram cùng địa chỉ bên gửi

`recvfrom()` trả về payload của một datagram và địa chỉ nguồn quan sát được. Với socket IPv4, kết quả thường có dạng `(data, (source_ip, source_port))`.

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 9000))

while True:
    data, peer = server.recvfrom(2048)
    print("Received", len(data), "bytes from", peer)
    print("Payload:", data)
```

Nếu ba client gửi datagram từ các endpoint khác nhau, server có thể nhận:

```text
Payload A from ('192.0.2.10', 53124)
Payload B from ('192.0.2.11', 60410)
Payload C from ('198.51.100.7', 49002)
```

Địa chỉ peer giúp server biết nơi gửi phản hồi:

```python
data, peer = server.recvfrom(2048)
server.sendto(b"ACK", peer)
```

Phản hồi được gửi đến IP và cổng nguồn mà server nhìn thấy trong datagram vừa nhận. Đây là cách phổ biến để xây dựng UDP request/response.

### Một lần `recvfrom()` nhận một datagram

UDP giữ ranh giới datagram. Nếu hai datagram được gửi liên tiếp, hai lần nhận sẽ trả về hai đơn vị riêng, khác với TCP stream có thể gộp dữ liệu của nhiều lần ghi vào một lần đọc.

Buffer truyền cho `recvfrom(size)` cần đủ lớn cho datagram mà ứng dụng chấp nhận. Nếu buffer nhỏ hơn datagram, dữ liệu có thể bị cắt và phần còn lại của datagram bị loại bỏ theo API/hệ điều hành; phần bị cắt không được trả tiếp ở lần `recvfrom()` kế tiếp. Nếu cần phát hiện truncation rõ ràng, có thể dùng `recvmsg()` và kiểm tra cờ `MSG_TRUNC` trên nền tảng hỗ trợ.

## 5. Phân biệt nhiều bên gửi trên cùng một socket

Một UDP server thường bind một cổng dịch vụ và nhận datagram từ nhiều client. Vì vậy, ứng dụng cần phân biệt peer thay vì giả định mọi datagram đều đến từ một client duy nhất.

Một cách biểu diễn peer là cặp địa chỉ IP và cổng nguồn, kèm họ địa chỉ khi ứng dụng hỗ trợ IPv4 và IPv6:

```python
data, peer = server.recvfrom(4096)
peer_key = peer

if peer_key not in client_state:
    client_state[peer_key] = {
        "messages_received": 0,
    }

client_state[peer_key]["messages_received"] += 1
```

Ví dụ trên dùng `peer` làm khóa trong một bảng trạng thái. Trong ứng dụng thực tế, cần giới hạn số peer được ghi nhớ, thời gian tồn tại của trạng thái và kích thước dữ liệu gắn với mỗi peer. Nếu không, một nguồn gửi nhiều địa chỉ/cổng giả có thể khiến bảng trạng thái tăng không giới hạn.

### Endpoint không phải danh tính người dùng

Địa chỉ IP và cổng nguồn chỉ cho biết endpoint mạng mà server quan sát được. Chúng không chứng minh danh tính người gửi. Địa chỉ có thể thay đổi do DHCP, roaming, NAT hoặc chuyển mạng; nhiều thiết bị có thể chia sẻ một địa chỉ IP công khai qua NAT; nguồn UDP cũng có thể bị giả mạo trong những điều kiện mạng nhất định.

Vì vậy:

- Không dùng riêng IP/port làm cơ chế xác thực người dùng.
- Nếu cần xác thực, dùng token, chữ ký, MAC hoặc giao thức bảo mật phù hợp.
- Nếu peer thay đổi cổng nguồn, ứng dụng cần có quy tắc gắn session với thông tin xác thực thay vì mặc định đó là người dùng mới.
- Không cấp phát tài nguyên lớn chỉ vì một datagram đến từ một endpoint chưa biết.

## 6. UDP server request/response hoàn chỉnh tối giản

Ví dụ sau bind vào UDP port `9000`, nhận yêu cầu từ nhiều client và phản hồi đúng endpoint nguồn:

```python
# udp_server.py
import socket

HOST = "0.0.0.0"
PORT = 9000
MAX_DATAGRAM = 4096

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind((HOST, PORT))
    print(f"UDP server listening on {HOST}:{PORT}")

    while True:
        data, peer = server.recvfrom(MAX_DATAGRAM)
        print(f"Received {len(data)} bytes from {peer}: {data!r}")

        if not data:
            response = b"EMPTY"
        else:
            response = b"ACK: " + data

        server.sendto(response, peer)
```

Máy chủ không cần `listen()` hoặc `accept()`. Mỗi lần `recvfrom()` cung cấp địa chỉ peer của datagram hiện tại; `sendto()` dùng địa chỉ đó làm đích phản hồi. Datagrams từ client khác vẫn có thể được nhận qua cùng socket đã bind.

Client tương ứng:

```python
# udp_client.py
import socket

SERVER = ("127.0.0.1", 9000)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(2.0)
    client.sendto(b"hello server", SERVER)

    try:
        reply, peer = client.recvfrom(4096)
        print("Reply from", peer, reply)
    except socket.timeout:
        print("No response before timeout")
```

Timeout ở client là chính sách của ứng dụng. UDP không tự gửi lại khi hết thời gian chờ. Nếu cần retransmission, ứng dụng phải định nghĩa message ID, số lần thử, backoff, xử lý phản hồi trùng và giới hạn thời gian tổng thể.

## 7. Dùng `connect()` với UDP để cố định peer mặc định

Một UDP socket cũng có thể gọi `connect()`:

```python
client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.connect(("203.0.113.20", 9000))
client.send(b"status?")
reply = client.recv(2048)
client.close()
```

Trong UDP, `connect()` không gửi SYN, không thực hiện handshake và không tạo cơ chế tin cậy. Nó thiết lập peer mặc định trong socket API. Ứng dụng có thể dùng `send()` và `recv()` mà không truyền địa chỉ ở từng lần gọi; hệ điều hành thường chỉ giao datagram từ peer đã chọn cho socket này và có thể báo một số lỗi ICMP liên quan đến peer.

So sánh hai cách:

| Cách dùng | Chọn đích | Nhận diện nguồn |
|---|---|---|
| `sendto(data, destination)` và `recvfrom()` | Mỗi lần gửi có thể chỉ định một đích khác nhau. | `recvfrom()` trả về địa chỉ nguồn của từng datagram. |
| UDP `connect()` rồi `send()`/`recv()` | Một peer mặc định được cấu hình cho socket. | API không cần trả địa chỉ peer mỗi lần; socket được giới hạn theo peer mặc định theo hành vi hệ điều hành. |

UDP server phục vụ nhiều client thường dùng `recvfrom()`/`sendto()` trên một socket bind chung. UDP client trao đổi với một server cố định có thể dùng `connect()` để đơn giản hóa API và lọc peer.

## 8. NAT và địa chỉ nguồn mà server nhìn thấy

Trong mạng gia đình hoặc doanh nghiệp, client thường nằm sau NAT. Client có thể có địa chỉ riêng như `192.168.1.20:53000`, nhưng server Internet nhìn thấy địa chỉ và cổng đã được NAT ánh xạ, ví dụ `198.51.100.25:62001`.

```text
Client trong LAN                Router NAT                  UDP server
192.168.1.20:53000  ------>  198.51.100.25:62001  ------>  203.0.113.20:9000
```

Khi server gọi `sendto()` đến peer nhận được từ `recvfrom()`, datagram phản hồi đi về địa chỉ/cổng công khai mà NAT đã ánh xạ. Router dùng trạng thái NAT để chuyển phản hồi về client nội bộ. Nếu ánh xạ UDP hết hạn hoặc firewall chặn lưu lượng, phản hồi có thể không đến client.

Không nên giả định cổng nguồn ở server nhìn thấy luôn bằng cổng mà client bind cục bộ. NAT có thể thay đổi cổng; địa chỉ nguồn quan sát được là endpoint sau khi các thiết bị trung gian áp dụng chính sách của chúng.

## 9. IPv4 và IPv6 khi bind và gửi UDP

Với IPv4, địa chỉ socket thường là tuple `(ip, port)`. Với IPv6, địa chỉ socket có thêm thông tin scope ID và flow information trong một số trường hợp. Dùng `getaddrinfo()` giúp ứng dụng lấy đúng cấu trúc địa chỉ cho họ địa chỉ được chọn.

Ví dụ tạo UDP socket theo kết quả phân giải:

```python
import socket

host = "service.example"
port = 9000

for family, socktype, proto, canonname, sockaddr in socket.getaddrinfo(
    host, port, type=socket.SOCK_DGRAM
):
    try:
        with socket.socket(family, socktype, proto) as sock:
            sock.sendto(b"probe", sockaddr)
        break
    except OSError:
        continue
```

Đây là ví dụ thử lần lượt các địa chỉ trả về; ứng dụng thực tế cần ghi nhận lỗi và quyết định có tiếp tục thử địa chỉ tiếp theo hay không. Một server muốn nhận IPv4 và IPv6 có thể tạo hai socket riêng, hoặc dùng socket IPv6 dual-stack nếu hệ điều hành hỗ trợ và cấu hình `IPV6_V6ONLY` phù hợp. Không nên giả định `::` luôn nhận IPv4 trên mọi hệ điều hành.

## 10. Các lỗi thường gặp khi bind và chọn peer

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Server không nhận datagram từ máy khác | Bind vào `127.0.0.1` thay vì địa chỉ giao diện hoặc wildcard; firewall chặn UDP. | Kiểm tra địa chỉ bind, `ss`/PowerShell endpoint và capture trên máy nhận. |
| `bind()` báo Address already in use | Cổng UDP đã được socket khác giữ hoặc tùy chọn reuse không phù hợp. | Xem tiến trình giữ cổng; kiểm tra chính sách `SO_REUSEADDR`/`SO_REUSEPORT` của hệ điều hành. |
| Client gửi thành công nhưng server không phản hồi | Gửi thành công ở API không chứng minh datagram đến; có thể sai IP/port, route hoặc firewall. | Bắt gói ở client, server và kiểm tra đích UDP. |
| Server gửi phản hồi nhưng client không nhận | Phản hồi đi sai peer, NAT mapping hết hạn hoặc firewall chặn chiều về. | Ghi lại `peer` từ `recvfrom()`, kiểm tra capture hai chiều và trạng thái NAT. |
| Phản hồi bị gán nhầm client | Ứng dụng dùng chung một biến peer thay vì lấy địa chỉ từ từng lần `recvfrom()`. | Gắn mỗi phản hồi với peer của datagram tương ứng. |
| Datagram đến nhưng payload thiếu | Buffer nhận nhỏ hơn datagram hoặc ứng dụng cắt dữ liệu trong parser. | Tăng buffer hợp lý; dùng `recvmsg()`/`MSG_TRUNC` nếu cần phát hiện truncation. |
| Một peer tạo quá nhiều trạng thái | Ứng dụng lưu mọi IP/port vô thời hạn. | Giới hạn số peer, TTL trạng thái và tốc độ tạo session. |

## 11. Quan sát UDP endpoint và peer bằng công cụ

Trên Linux, kiểm tra UDP socket đang bind:

```bash
# Liệt kê UDP endpoint và tiến trình sở hữu nếu có quyền
sudo ss -lunp

# Lọc socket có cổng nguồn/địa chỉ local là 9000
sudo ss -lunp 'sport = :9000'
```

Trên Windows PowerShell:

```powershell
# Xem các UDP endpoint cục bộ
Get-NetUDPEndpoint

# Lọc cổng local 9000
Get-NetUDPEndpoint -LocalPort 9000
```

Dùng Wireshark để lọc datagram đến hoặc đi từ cổng dịch vụ:

```text
udp.port == 9000
```

Các filter chi tiết hơn:

```text
udp.dstport == 9000
udp.srcport == 9000
ip.src == 192.0.2.10 && udp.dstport == 9000
```

Khi chọn một gói UDP, xem cả địa chỉ IP nguồn/đích và cổng nguồn/đích. Đối chiếu datagram request với response để xác nhận server phản hồi về đúng endpoint. Nếu capture phía server cho thấy source port khác với cổng client nghĩ rằng mình đang dùng, hãy kiểm tra NAT và đường đi.

Trên Linux có thể bắt gói bằng tcpdump:

```bash
sudo tcpdump -ni any -vv 'udp port 9000'
```

Để hiển thị payload ở dạng hex và ASCII:

```bash
sudo tcpdump -ni any -s 0 -XX 'udp port 9000'
```

## 12. An toàn khi nhận datagram từ nhiều nguồn

UDP server có thể nhận datagram từ bất kỳ nguồn nào mà mạng cho phép chuyển đến socket. Vì vậy, không nên tin payload hoặc địa chỉ nguồn chỉ vì datagram đến đúng cổng.

- Kiểm tra độ dài tối thiểu/tối đa và định dạng trước khi xử lý.
- Xác thực thông điệp nếu thao tác có tác động đến tài khoản, dữ liệu hoặc thiết bị.
- Giới hạn số peer, buffer và tốc độ nhận để tránh tiêu thụ tài nguyên vô hạn.
- Tránh phản hồi lớn cho yêu cầu nhỏ chưa xác thực vì có thể bị lợi dụng khuếch đại lưu lượng.
- Không dùng IP/port như danh tính lâu dài; NAT, DHCP và roaming có thể làm endpoint thay đổi.
- Với giao thức có session, dùng session ID và token có xác thực; có thời hạn và quy tắc hết hạn rõ ràng.

UDP không có handshake để xác minh peer trước khi gửi payload. Nếu ứng dụng cần xác thực hai chiều, hãy dùng cơ chế mật mã hoặc giao thức bảo mật phù hợp thay vì tự suy ra danh tính từ địa chỉ nguồn.

## 13. Quy trình chẩn đoán khi UDP server không nhận đúng client

Giả sử server bind UDP `9000`, nhưng phản hồi đôi khi đi nhầm client hoặc một số client không nhận được phản hồi:

1. **Kiểm tra socket bind:** xác nhận server bind đúng địa chỉ/giao diện và port `9000`, không chỉ bind loopback nếu client ở máy khác.
2. **Kiểm tra datagram đến:** capture trên server và xác định địa chỉ IP/cổng nguồn, IP/cổng đích, độ dài và payload.
3. **Kiểm tra code nhận:** xác nhận mỗi lần `recvfrom()` trả về một biến `peer` riêng và handler dùng đúng peer đó khi phản hồi.
4. **Kiểm tra trạng thái peer:** nếu server lưu session, xác định khóa trạng thái có bao gồm session ID và được cập nhật an toàn khi endpoint thay đổi hay không.
5. **Kiểm tra chiều phản hồi:** capture datagram response tại server và client; so sánh đích phản hồi với nguồn request mà server đã quan sát.
6. **Kiểm tra NAT/firewall:** xem ánh xạ cổng UDP, timeout trạng thái NAT và quy tắc lọc chiều về.
7. **Kiểm tra kích thước và tốc độ:** bảo đảm datagram không bị cắt ở buffer, không vượt PMTU không cần thiết và server không bị quá tải.

Nếu server nhận được request nhưng không gửi response, lỗi có thể ở logic ứng dụng hoặc điều kiện từ chối. Nếu server gửi response đến peer đúng nhưng client không thấy, tập trung vào NAT, firewall, route và capture tại các điểm trung gian.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `bind()` chọn địa chỉ server từ xa. | `bind()` gắn socket với địa chỉ/cổng cục bộ trên máy đang chạy ứng dụng. |
| UDP server cần `listen()` và `accept()`. | UDP server thường bind rồi dùng `recvfrom()`; không có accept loop TCP. |
| `sendto()` thành công nghĩa là server đã nhận datagram. | Nó chỉ cho biết API chấp nhận payload gửi; UDP không có ACK giao hàng tích hợp. |
| Một UDP socket chỉ nhận được từ một client. | Socket đã bind có thể nhận từ nhiều peer; `recvfrom()` trả địa chỉ nguồn từng datagram. |
| Địa chỉ peer là danh tính người dùng. | IP/port là endpoint mạng quan sát được, có thể thay đổi hoặc bị giả mạo. |
| Client luôn phải bind cổng nguồn. | Thường hệ điều hành tự chọn cổng tạm thời; bind tường minh chỉ cần khi ứng dụng có yêu cầu. |
| UDP `connect()` thực hiện handshake. | Nó chọn peer mặc định ở tầng socket, không tạo kết nối tin cậy. |
| Địa chỉ nguồn server nhìn thấy luôn là địa chỉ client bind. | NAT có thể thay đổi IP và cổng nguồn trên đường đi. |

## 15. Ghi nhớ

- `bind()` chọn địa chỉ và cổng **cục bộ** mà socket dùng để nhận datagram.
- UDP server thường bind cổng dịch vụ cố định; client thường để hệ điều hành tự cấp cổng nguồn tạm thời.
- `sendto()` chọn địa chỉ đích cho từng datagram; một socket có thể gửi đến nhiều đích.
- `recvfrom()` trả payload cùng địa chỉ nguồn của datagram; dùng peer tương ứng để gửi phản hồi.
- Một UDP socket đã bind có thể phục vụ nhiều peer; ứng dụng phải quản lý trạng thái theo endpoint/session có giới hạn.
- IP/port không phải danh tính xác thực; cần cơ chế xác thực riêng khi xử lý dữ liệu nhạy cảm.
- UDP `connect()` chỉ đặt peer mặc định, không thực hiện handshake hay reliability.
- NAT có thể thay đổi cổng nguồn mà server quan sát; phản hồi cần đi đến endpoint sau NAT mà server nhận được.
- Wireshark, tcpdump, `ss` và `Get-NetUDPEndpoint` giúp kiểm tra bind, nguồn, đích và đường đi của datagram.

Khi viết UDP server, hãy bind vào địa chỉ/cổng nhận phù hợp, dùng `recvfrom()` để lấy peer của từng datagram và phản hồi bằng đúng endpoint đó. Khi viết client, chọn đích rõ ràng bằng `sendto()` hoặc cấu hình peer mặc định bằng UDP `connect()`. Phân biệt địa chỉ cục bộ, địa chỉ đích và địa chỉ nguồn quan sát được là nền tảng để xử lý nhiều client và chẩn đoán UDP chính xác.
