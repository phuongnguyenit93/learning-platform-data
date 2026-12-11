# Địa chỉ đích, giao diện nguồn và lựa chọn cổng tạm thời

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt địa chỉ IP đích, địa chỉ IP nguồn, giao diện mạng và cổng UDP/TCP trong một socket.
- Giải thích cách bảng định tuyến và chính sách chọn địa chỉ nguồn quyết định đường đi của datagram hoặc segment.
- Phân biệt `bind()` với `connect()` trên TCP và UDP.
- Giải thích khi nào hệ điều hành tự chọn địa chỉ nguồn và cổng tạm thời (ephemeral port).
- Chủ động ràng buộc socket vào địa chỉ nguồn, cổng hoặc giao diện phù hợp khi máy có nhiều NIC.
- Chẩn đoán lỗi sai interface, sai source address, xung đột cổng và cạn ephemeral port bằng công cụ hệ điều hành.

## 1. Một socket có nhiều thành phần địa chỉ

Khi một ứng dụng gửi dữ liệu qua TCP hoặc UDP, hệ điều hành cần xác định endpoint cục bộ và endpoint từ xa. Một endpoint thường gồm địa chỉ IP và cổng transport. Địa chỉ IP giúp định tuyến packet đến host/interface; cổng TCP hoặc UDP giúp hệ điều hành phân phối dữ liệu đến socket phù hợp trên host.

Với một packet đi từ máy A đến máy B, các trường quan trọng là:

- **Source IP:** địa chỉ IP nguồn mà máy A dùng để gửi.
- **Source port:** cổng TCP hoặc UDP của socket phía A.
- **Destination IP:** địa chỉ IP đích của máy B.
- **Destination port:** cổng TCP hoặc UDP mà ứng dụng phía B đang lắng nghe hoặc nhận dữ liệu.
- **Network interface:** giao diện vật lý hoặc logic mà packet đi ra/vào, chẳng hạn Ethernet, Wi-Fi, VPN hoặc loopback.

Một luồng TCP thường được nhận diện bởi protocol và hai cặp địa chỉ/cổng (5-tuple): giao thức, source IP, source port, destination IP và destination port. Khi chiều truyền đảo ngược, source và destination đổi chỗ.

~~~mermaid
flowchart LR
    A[Ứng dụng trên máy A] --> S[Socket cục bộ<br/>Source IP + Source port]
    S --> R[Routing và source address selection]
    R --> I[Interface đi ra]
    I --> N[IP network]
    N --> D[Destination IP]
    D --> P[Destination port]
    P --> B[Socket / ứng dụng trên máy B]
~~~

Địa chỉ đích và cổng đích thường do ứng dụng chỉ định. Địa chỉ nguồn, interface và cổng nguồn có thể được ứng dụng chỉ định một phần, hoặc để hệ điều hành lựa chọn dựa trên route, cấu hình interface và tình trạng socket.

## 2. Địa chỉ đích quyết định route, interface và source address

Khi ứng dụng gửi đến một địa chỉ đích, hệ điều hành tra cứu bảng định tuyến (routing table) để chọn route phù hợp. Route xác định next hop, interface đi ra và có thể chứa thông tin source address ưu tiên. Nếu ứng dụng không bind địa chỉ nguồn cụ thể, hệ điều hành thường chọn một địa chỉ nguồn phù hợp với route và chính sách định tuyến.

Ví dụ, một laptop có:

- Wi-Fi: `192.0.2.20/24`, gateway qua Wi-Fi.
- Ethernet: `198.51.100.20/24`, gateway qua Ethernet.
- VPN: một interface logic có route riêng đến mạng công ty.

Khi gửi đến một server trong mạng công ty, route cụ thể qua VPN có thể được ưu tiên. Khi gửi đến một địa chỉ Internet khác, default route có thể đi qua Wi-Fi hoặc Ethernet tùy metric và policy. Source IP thường được chọn từ interface/route đã chọn.

~~~mermaid
flowchart TD
    A[Socket gửi đến Destination IP] --> R[Tra cứu routing table / policy]
    R -->|Route VPN| V[VPN interface + source IP VPN]
    R -->|Route Wi-Fi| W[Wi-Fi interface + source IP Wi-Fi]
    R -->|Route Ethernet| E[Ethernet interface + source IP Ethernet]
    V --> N[Packet đi theo route được chọn]
    W --> N
    E --> N
~~~

Đây là mô hình khái quát. Trên máy thực tế, policy routing, VPN, network namespace, container, route metric, source-specific route và firewall có thể ảnh hưởng kết quả. Không nên suy ra interface chỉ từ địa chỉ đích nếu chưa xem route của hệ điều hành.

### Xem route được chọn

Trên Linux, `ip route get` truy vấn route cho một đích cụ thể và thường hiển thị interface, next hop và source address mà kernel dự kiến dùng:

~~~bash
ip route get 203.0.113.10
ip route get 10.20.0.15
~~~

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu; thay bằng địa chỉ đích thực tế khi chẩn đoán. Nếu có nhiều policy hoặc bảng định tuyến, có thể cần thêm thông tin source, mark hoặc interface để mô phỏng chính xác luồng.

Trên Windows PowerShell, có thể xem route và địa chỉ interface bằng:

~~~powershell
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
Get-NetIPAddress -AddressFamily IPv4
~~~

Route metric chỉ là một phần của quyết định; Windows còn xét prefix length, interface metric và policy. Để xác định route cho một kết nối cụ thể, đối chiếu địa chỉ đích, interface và kết quả thực tế của socket/packet capture.

## 3. `bind()` gắn socket với endpoint cục bộ

`bind()` yêu cầu hệ điều hành gắn socket với một địa chỉ cục bộ và cổng cục bộ. Ứng dụng có thể chỉ định địa chỉ IP cụ thể hoặc địa chỉ wildcard.

Ví dụ IPv4:

| Địa chỉ bind | Ý nghĩa thường gặp |
|---|---|
| `127.0.0.1` | Chỉ dùng loopback IPv4 trên máy cục bộ. |
| `192.0.2.20` | Gắn socket với địa chỉ cụ thể trên một interface cục bộ. |
| `0.0.0.0` | Wildcard IPv4: nhận trên các địa chỉ IPv4 cục bộ phù hợp, tùy socket và hệ điều hành. |

Với IPv6, `::1` là loopback và `::` là wildcard IPv6. Socket wildcard không có nghĩa packet sẽ đi ra mọi interface cùng lúc; route và địa chỉ đích vẫn quyết định đường đi của từng packet.

### Bind địa chỉ cụ thể

Nếu ứng dụng bind vào `192.0.2.20`, nó yêu cầu dùng địa chỉ đó làm endpoint cục bộ. Nếu địa chỉ không tồn tại trên máy hoặc chưa được cấu hình, `bind()` thường thất bại. Với socket client, bind địa chỉ cụ thể có thể giới hạn source address và ảnh hưởng route; nếu không có route phù hợp từ địa chỉ đó đến đích, kết nối hoặc gửi datagram có thể thất bại.

### Bind wildcard

Một server thường bind `0.0.0.0:8080` để nhận trên các interface IPv4 phù hợp. Server IPv6 có thể bind `[::]:8080`; hành vi socket IPv6 wildcard có nhận cả IPv4-mapped connection hay không phụ thuộc tùy chọn `IPV6_V6ONLY` và hệ điều hành.

Bind wildcard không chọn trước một source IP duy nhất cho mọi kết nối đi. Với server nhận kết nối trên nhiều địa chỉ, socket kết nối được tạo/accept có thể phản ánh địa chỉ cục bộ cụ thể mà client đã gọi đến.

## 4. `connect()` trên TCP và UDP

### TCP

Với TCP client, `connect()` bắt đầu quá trình thiết lập kết nối. Nếu ứng dụng chưa bind trước, hệ điều hành thường tự chọn:

- Địa chỉ nguồn phù hợp với route đến đích.
- Một cổng nguồn tạm thời còn khả dụng.

Sau khi TCP handshake thành công, socket có local endpoint và remote endpoint cụ thể. `getsockname()` trả endpoint cục bộ; `getpeername()` trả endpoint từ xa.

### UDP

Với UDP, `connect()` không gửi TCP-style handshake và không tạo bảo đảm tin cậy. Nó đặt peer mặc định cho socket, cho phép dùng `send()`/`recv()` thay vì chỉ `sendto()`/`recvfrom()`, và trên nhiều hệ điều hành chỉ nhận datagram từ peer đã đặt.

Nếu UDP socket chưa bind, `connect()` thường khiến hệ điều hành thực hiện implicit bind và chọn cổng nguồn tạm thời cùng source address phù hợp với route. Việc chọn endpoint cục bộ có thể hoàn tất khi `connect()` hoặc khi socket gửi datagram đầu tiên, tùy API và hệ điều hành.

| Thao tác | TCP | UDP |
|---|---|---|
| `bind()` | Gắn địa chỉ/cổng cục bộ | Gắn địa chỉ/cổng cục bộ |
| `connect()` | Bắt đầu thiết lập TCP connection | Đặt peer mặc định; không có handshake UDP |
| Chọn cổng nguồn nếu chưa bind | Thường khi active connect | Thường khi UDP connect hoặc gửi lần đầu |
| `getsockname()` | Xem local endpoint đã chọn | Xem local endpoint đã chọn/implicit bind |
| `getpeername()` | Xem peer của TCP connection | Xem peer mặc định đã đặt bằng UDP connect |

## 5. Cổng tạm thời (ephemeral port)

Client thường không cần chọn cổng nguồn cố định. Hệ điều hành có thể cấp một **ephemeral port** từ dải cổng động khi socket cần một endpoint cục bộ có cổng.

Ví dụ, một TCP client kết nối từ `192.0.2.20:53124` đến `203.0.113.10:443`. Cổng `53124` có thể là ephemeral port do hệ điều hành chọn. Server lắng nghe ở cổng dịch vụ `443`; server không cần biết trước cổng nguồn client sẽ dùng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: OS chọn ephemeral port 53124
    C->>S: SYN 192.0.2.20:53124 → 203.0.113.10:443
    S-->>C: SYN-ACK 203.0.113.10:443 → 192.0.2.20:53124
    C->>S: ACK
    Note over C,S: TCP connection được xác định bởi hai endpoint
~~~

Ứng dụng có thể yêu cầu hệ điều hành chọn cổng bằng cách bind cổng `0` trước khi connect hoặc gửi. Ví dụ:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 0))
print("Local endpoint:", sock.getsockname())
~~~

Sau `bind()`, `getsockname()` cho biết cổng cục bộ đã được cấp. Dải ephemeral port và thuật toán chọn cổng khác nhau giữa hệ điều hành, phiên bản và cấu hình; không nên hardcode một dải hoặc giả định mọi máy dùng cùng một khoảng.

### Xem dải ephemeral port

Trên Linux, có thể xem dải cổng local động bằng:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

Trên Windows, có thể xem dải dynamic port bằng:

~~~powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv4 show dynamicport udp
~~~

Các lệnh chỉ hiển thị cấu hình của hệ điều hành hiện tại. IPv4 và IPv6, TCP và UDP có thể có cấu hình riêng; dải thực tế và các cổng bị loại trừ cũng có thể ảnh hưởng việc cấp phát.

## 6. Vì sao cổng nguồn phải phối hợp với địa chỉ nguồn?

Một máy có thể mở nhiều kết nối đến cùng một server/cổng dịch vụ. Các kết nối vẫn cần endpoint phân biệt. Ví dụ:

| Kết nối | Source endpoint | Destination endpoint |
|---|---|---|
| 1 | `192.0.2.20:53124` | `203.0.113.10:443` |
| 2 | `192.0.2.20:53125` | `203.0.113.10:443` |
| 3 | `198.51.100.20:53124` | `203.0.113.10:443` |

Các kết nối trên khác nhau ở source port hoặc source IP. TCP phân biệt kết nối bằng protocol và hai endpoint; hệ điều hành không thể cấp cùng một tổ hợp local/remote endpoint cho hai kết nối TCP đồng thời trong cùng ngữ cảnh mạng nếu điều đó làm chúng không thể phân biệt.

UDP có quy tắc bind/reuse riêng. Nhiều UDP socket có thể chia sẻ cổng trong một số cấu hình như `SO_REUSEADDR` hoặc `SO_REUSEPORT`, nhưng cách phân phối datagram phụ thuộc hệ điều hành và cách socket được bind. Không nên suy ra rằng hai UDP socket cùng bind một cổng chắc chắn đều nhận bản sao của mọi datagram.

## 7. Chủ động chọn source address hoặc interface

Khi máy có nhiều interface, ứng dụng đôi khi cần buộc traffic đi qua một địa chỉ nguồn cụ thể. Ví dụ:

- Dịch vụ quản trị phải đi qua VPN.
- Ứng dụng cần dùng địa chỉ IP thuộc một VLAN cụ thể.
- Server có nhiều IP và cần phản hồi từ đúng địa chỉ mà client đã gọi đến.
- Công cụ kiểm thử cần so sánh hai đường truyền độc lập.

Có ba cách phổ biến, với mức độ kiểm soát khác nhau:

1. **Bind source IP:** gắn socket vào địa chỉ cục bộ cụ thể trước khi connect hoặc gửi. Đây là cách phổ biến, tương đối portable.
2. **Chọn route/policy ở hệ điều hành:** cấu hình route, policy routing, metric hoặc network namespace để kernel chọn interface/source phù hợp.
3. **Chọn interface hoặc packet info theo từng datagram:** dùng API đặc thù hệ điều hành hoặc ancillary data để chỉ định interface/source cho một packet, hữu ích với UDP đa địa chỉ.

### Bind source IP trong Python

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("192.0.2.20", 0))  # source IP cụ thể, ephemeral port
sock.sendto(b"probe", ("203.0.113.10", 9000))
print("Local endpoint:", sock.getsockname())
sock.close()
~~~

Địa chỉ `192.0.2.20` phải thực sự được cấu hình trên máy. Bind source IP không bảo đảm mọi router trên đường đi sẽ giữ nguyên địa chỉ đó; NAT có thể dịch source IP/port ở biên mạng. Nếu route không phù hợp với source address đã bind, packet có thể bị chặn bởi hệ điều hành, policy routing hoặc mạng upstream.

### Chọn interface ở mức hệ điều hành

Trên Linux, `SO_BINDTODEVICE` có thể ràng buộc socket với một interface cụ thể. API này đặc thù Linux và có yêu cầu quyền/capability phụ thuộc phiên bản, cấu hình. Đây không phải lựa chọn portable cho mọi hệ điều hành.

Với UDP, các cơ chế packet information như `IP_PKTINFO` (IPv4) và `IPV6_PKTINFO` (IPv6) cho phép ứng dụng lấy hoặc chỉ định thông tin interface/địa chỉ cho từng datagram thông qua ancillary data (`recvmsg()`/`sendmsg()`). Điều này hữu ích khi một socket nhận trên nhiều interface nhưng cần trả lời từ đúng địa chỉ/interface đã nhận packet.

Không nên dùng tên interface hoặc source IP cố định trong code nếu ứng dụng cần chạy trên nhiều máy hoặc nhiều môi trường. Cấu hình nên được truyền từ deployment hoặc khám phá qua hệ điều hành.

## 8. Server đa địa chỉ và phản hồi từ đúng interface

Một server có thể bind wildcard để nhận trên nhiều địa chỉ cục bộ. Khi packet đến một trong các địa chỉ đó, ứng dụng có thể cần phản hồi từ đúng source address để client nhận được phản hồi qua đường mong đợi.

Với TCP, accepted socket gắn với một kết nối cụ thể và `getsockname()` thường cho biết địa chỉ/cổng cục bộ mà kết nối đi vào, ngay cả khi listener ban đầu bind wildcard.

Với UDP, một socket wildcard có thể nhận datagram từ nhiều địa chỉ đích. Nếu ứng dụng chỉ dùng `recvfrom()` để lấy địa chỉ sender, nó biết peer gửi đến từ đâu nhưng có thể không biết chính xác packet đã đến qua địa chỉ/interface cục bộ nào. Trên hệ điều hành hỗ trợ, `recvmsg()` cùng `IP_PKTINFO`/`IPV6_PKTINFO` cung cấp thông tin đích/interface nhận để ứng dụng chọn source address phù hợp khi gửi phản hồi.

Đây là khác biệt quan trọng trong server đa NIC, server có nhiều địa chỉ IP, router control-plane hoặc dịch vụ cần đối xứng đường đi. Cấu hình route, firewall và NAT vẫn có thể ảnh hưởng địa chỉ thực tế xuất hiện ở phía client.

## 9. IPv6: địa chỉ link-local và scope ID

IPv6 có địa chỉ link-local trong dải `FE80::/10`. Địa chỉ này chỉ có ý nghĩa trên một liên kết cụ thể. Nếu máy có nhiều interface, cùng một địa chỉ link-local có thể xuất hiện trên nhiều interface khác nhau.

Khi dùng địa chỉ link-local làm đích, ứng dụng thường phải chỉ rõ **scope ID** hoặc interface zone, ví dụ dạng:

~~~text
fe80::1%eth0
~~~

Tên zone `%eth0` là cú pháp thường gặp trên Linux; tên hoặc chỉ số interface có thể khác trên Windows/macOS. Không thể định tuyến một địa chỉ link-local chỉ bằng phần 128 bit mà bỏ qua interface scope.

IPv6 cũng có quy tắc chọn địa chỉ nguồn theo scope và policy. Một socket bind vào IPv6 wildcard `::` có thể nhận trên nhiều địa chỉ IPv6 tùy `IPV6_V6ONLY`; socket gửi đến link-local cần interface phù hợp. Khi chẩn đoán, hãy ghi cả địa chỉ IPv6 và interface/scope ID, không chỉ ghi địa chỉ dạng hex.

## 10. NAT thay đổi endpoint nhìn thấy trên mạng

Trong mạng có NAT, socket trên máy nội bộ có thể dùng source endpoint riêng, nhưng server bên ngoài nhìn thấy địa chỉ/cổng đã được NAT dịch. Ví dụ:

| Vị trí quan sát | Source endpoint | Destination endpoint |
|---|---|---|
| Trước NAT, trên máy client | `192.0.2.20:53124` | `203.0.113.10:443` |
| Sau NAT, trên Internet | `198.51.100.5:62001` | `203.0.113.10:443` |

NAT có thể thay source IP, source port hoặc cả hai. Vì vậy, `getsockname()` trên client không nhất thiết cho biết endpoint công khai mà server nhìn thấy. Muốn xác định mapping NAT, cần quan sát packet ở hai phía NAT hoặc dùng log/diagnostics của thiết bị.

NAT cũng có thể làm thay đổi khả năng duy trì UDP mapping theo thời gian. Ứng dụng UDP thường cần xử lý timeout mapping, keepalive phù hợp hoặc cơ chế traversal theo giao thức nếu cần duy trì liên lạc qua NAT. Keepalive quá dày có thể tạo tải không cần thiết; cần cân bằng với timeout của môi trường.

## 11. Ví dụ: xem địa chỉ nguồn được hệ điều hành chọn

Với UDP, có thể gọi `connect()` mà không gửi payload để yêu cầu hệ điều hành đặt peer và thường chọn local endpoint. Sau đó dùng `getsockname()` để xem địa chỉ/cổng nguồn dự kiến:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect(("203.0.113.10", 9000))
print("Local:", sock.getsockname())
print("Peer:", sock.getpeername())
sock.close()
~~~

Địa chỉ đích trong ví dụ là địa chỉ tài liệu, không phải server công cộng cần truy cập. UDP `connect()` không gửi datagram; nó đặt peer mặc định và thường kích hoạt chọn local endpoint. Hành vi chi tiết có thể khác theo hệ điều hành và trạng thái route.

Với TCP, có thể bind source address và cổng 0 rồi gọi connect:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.bind(("192.0.2.20", 0))
sock.connect(("203.0.113.10", 443))
print("Local:", sock.getsockname())
print("Peer:", sock.getpeername())
sock.close()
~~~

Đây là ví dụ cấu trúc; cần thay source address bằng địa chỉ thực có trên máy và destination bằng server có thể truy cập. Nếu bind source address không tồn tại hoặc không có route phù hợp, connect sẽ thất bại.

## 12. Chẩn đoán bằng công cụ hệ điều hành

Khi packet đi sai interface, dùng sai source IP hoặc không cấp được cổng, cần xem đồng thời socket và routing table.

### Linux

~~~bash
ip address show
ip route show
ip route get 203.0.113.10
ss -tanp
ss -uanp
~~~

- `ip address` cho biết địa chỉ đang gắn trên interface.
- `ip route` hiển thị bảng định tuyến.
- `ip route get` cho biết route được chọn cho một đích.
- `ss` hiển thị socket, endpoint cục bộ/từ xa và trạng thái; `-p` có thể hiển thị tiến trình khi đủ quyền.

### Windows PowerShell

~~~powershell
Get-NetIPAddress
Get-NetRoute | Sort-Object RouteMetric
Get-NetTCPConnection
Get-NetUDPEndpoint
~~~

Các lệnh giúp đối chiếu địa chỉ interface, route, TCP endpoint và UDP endpoint cục bộ. `Get-NetUDPEndpoint` thường hiển thị địa chỉ/cổng local; UDP không có trạng thái connection như TCP.

### Wireshark

Trong packet capture, kiểm tra:

- Source IP và Destination IP.
- Source port và Destination port.
- Giao thức TCP hay UDP.
- Địa chỉ/interface nơi capture được thực hiện.
- Với TCP, SYN/SYN-ACK và 4-tuple của kết nối.
- Với UDP, datagram có thực sự rời sender và đến receiver hay không.

Capture ở một interface không chứng minh packet không đi qua interface khác. Nếu máy có nhiều NIC, cần bắt gói đúng interface hoặc dùng capture đồng thời ở các điểm thích hợp.

## 13. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Client gửi ra sai NIC | Route hoặc policy chọn interface khác dự kiến | `ip route get`, route metric, policy routing và capture trên từng interface. |
| Server phản hồi với source IP không mong muốn | Bind wildcard, route chọn source khác hoặc NAT | `getsockname()`, route, packet capture ở server và phía client. |
| `bind()` báo address not available | Địa chỉ nguồn chưa được cấu hình trên host hoặc sai namespace | Kiểm tra `ip address`/`Get-NetIPAddress`, interface và container namespace. |
| `bind()` báo address already in use | Cổng đã được socket khác sử dụng hoặc reuse policy không phù hợp | Xem `ss`, `Get-NetTCPConnection`, `Get-NetUDPEndpoint`; kiểm tra reuse semantics. |
| Nhiều lần connect thất bại khi tải cao | Có thể cạn ephemeral port hoặc giới hạn tài nguyên socket | Kiểm tra dải port, socket ở TIME_WAIT, số kết nối đồng thời và lỗi hệ điều hành. |
| UDP client không nhận phản hồi | Sai source route, NAT mapping hết hạn, firewall hoặc server gửi về endpoint khác | Capture hai đầu, kiểm tra route, cổng nguồn và NAT mapping. |
| IPv6 link-local không kết nối được | Thiếu scope ID hoặc chọn sai interface | Kiểm tra địa chỉ `FE80::/10`, interface index và zone ID. |

Không nên kết luận cạn ephemeral port chỉ từ một lỗi `connect()`. Lỗi có thể do route, firewall, giới hạn file descriptor, server backlog hoặc cổng bị chiếm. Hãy xem mã lỗi và socket table để phân biệt.

## 14. Những nhầm lẫn thường gặp

- **“Destination IP quyết định source IP duy nhất.”** Route và source-address policy thường chọn source phù hợp, nhưng bind, policy routing, interface và namespace có thể thay đổi kết quả.
- **“Bind `0.0.0.0` khiến packet gửi ra mọi interface.”** Wildcard bind áp dụng cho địa chỉ cục bộ; route vẫn chọn interface cho từng packet.
- **“UDP connect tạo kết nối như TCP.”** UDP connect chỉ đặt peer mặc định và có thể kích hoạt implicit bind; không có handshake hoặc bảo đảm tin cậy.
- **“Client phải tự chọn source port.”** Thông thường hệ điều hành cấp ephemeral port khi socket cần endpoint cục bộ.
- **“Ephemeral port có cùng dải trên mọi hệ điều hành.”** Dải và thuật toán cấp phát phụ thuộc hệ điều hành, cấu hình và phiên bản.
- **“`getsockname()` luôn cho biết public IP sau NAT.”** Nó thường cho biết local endpoint trước NAT; NAT có thể dịch endpoint khi packet đi ra ngoài.
- **“Bind vào một source IP bảo đảm packet đi qua interface tương ứng.”** Route và policy vẫn phải phù hợp; một số nền tảng còn cần chọn interface riêng.
- **“Địa chỉ IPv6 link-local tự xác định được interface.”** Cần scope ID/interface zone khi có nhiều liên kết.

## Ghi nhớ

Một socket gửi dữ liệu với source IP, source port, destination IP và destination port. Địa chỉ đích giúp hệ điều hành chọn route/interface và thường ảnh hưởng source address được chọn. `bind()` gắn socket với endpoint cục bộ; wildcard bind nhận trên các địa chỉ phù hợp nhưng không phát packet ra mọi NIC. `connect()` của TCP bắt đầu handshake, còn `connect()` của UDP chỉ đặt peer mặc định và thường làm hệ điều hành chọn local endpoint. Client thường dùng ephemeral port do hệ điều hành cấp; bind cổng 0 yêu cầu cấp một cổng động. Khi cần chọn đường cụ thể, hãy xem xét bind source IP, route/policy hoặc API chọn interface; với IPv6 link-local cần scope ID. Chẩn đoán bằng cách đối chiếu socket table, routing table và packet capture ở đúng interface.
