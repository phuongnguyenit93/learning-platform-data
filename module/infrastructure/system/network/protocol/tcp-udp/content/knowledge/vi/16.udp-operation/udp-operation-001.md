# Gửi và nhận không cần bắt tay giao thức

UDP (User Datagram Protocol) cho phép ứng dụng gửi và nhận các datagram mà không cần thiết lập một kết nối vận chuyển trước. Với TCP, hai phía thường thực hiện bắt tay để tạo trạng thái kết nối, sau đó TCP cung cấp luồng byte có thứ tự và cơ chế truyền lại. Với UDP, ứng dụng có thể gửi một datagram đến địa chỉ IP và port đích ngay khi đã có thông tin cần thiết.

UDP giữ ranh giới thông điệp: một lần gửi datagram tạo ra một đơn vị dữ liệu ở tầng UDP. Tuy nhiên, UDP không tự bảo đảm datagram đến nơi, đến đúng thứ tự, chỉ đến một lần hoặc được ứng dụng đích xử lý. Nếu ứng dụng cần những bảo đảm đó, nó phải thiết kế chúng ở tầng ứng dụng hoặc chọn một giao thức phù hợp hơn.

Bài học này tập trung vào vòng đời gửi/nhận UDP qua socket: tạo socket, bind, gửi đến peer, nhận datagram, xử lý địa chỉ nguồn, quản lý buffer và đóng socket. Ta cũng sẽ phân biệt thao tác connect trên UDP socket với handshake TCP, và tìm hiểu cách kiểm tra lưu lượng bằng công cụ mạng.

## 1. Datagram và socket UDP

Một **datagram** là một đơn vị dữ liệu độc lập. Mỗi datagram UDP có header ngắn gồm:

- Port nguồn: cổng của socket gửi, nếu được sử dụng.
- Port đích: cổng mà ứng dụng gửi muốn tiếp cận trên máy nhận.
- Length: độ dài của header UDP cộng payload.
- Checksum: trường kiểm tra lỗi truyền dữ liệu; cách sử dụng và yêu cầu có khác nhau giữa IPv4 và IPv6.

Header UDP có kích thước 8 byte. Payload là phần dữ liệu ứng dụng gửi trong datagram. UDP không thêm số thứ tự, ACK, cửa sổ nhận hay cơ chế retransmission như TCP.

~~~text
Ứng dụng gửi
    |
    | sendto(payload, địa_chỉ_đích)
    v
UDP socket
    |
    | UDP datagram: port nguồn, port đích, length, checksum, payload
    v
IP network
    |
    v
UDP socket ở máy nhận
    |
    | recvfrom() -> payload + địa_chỉ_nguồn
    v
Ứng dụng nhận
~~~

Một UDP socket thường được tạo với họ địa chỉ IPv4 hoặc IPv6 và loại socket datagram. Sau đó ứng dụng có thể:

1. Bind socket vào địa chỉ IP cục bộ và port nếu cần nhận datagram tại endpoint đã biết.
2. Gửi datagram bằng cách chỉ rõ địa chỉ và port đích.
3. Nhận datagram và lấy thông tin địa chỉ nguồn.
4. Đóng socket khi không còn sử dụng.

Khác với TCP, không có trạng thái kết nối bắt buộc phải được thiết lập giữa hai ứng dụng trước khi gửi datagram đầu tiên.

## 2. Gửi UDP: chỉ rõ địa chỉ đích

API phổ biến để gửi một datagram là sendto. Ứng dụng cung cấp socket, payload, độ dài và địa chỉ đích:

~~~c
sendto(fd,
       payload,
       payload_length,
       0,
       (struct sockaddr *)&destination,
       sizeof(destination));
~~~

Lời gọi này yêu cầu hệ điều hành gửi một datagram đến địa chỉ đích. Ứng dụng phải kiểm tra giá trị trả về để biết thao tác gửi có thành công ở phía cục bộ hay không. Kết quả gửi thành công không phải ACK từ máy nhận và không chứng minh ứng dụng đích đã đọc hoặc xử lý thông điệp.

Nếu ứng dụng chưa bind socket, hệ điều hành thường tự chọn địa chỉ nguồn phù hợp theo route và cấp một ephemeral port. Nếu ứng dụng cần một port nguồn cụ thể, nó có thể bind trước khi gửi. Việc bind port nguồn hữu ích khi peer cần gửi phản hồi về đúng socket hoặc khi firewall và chính sách mạng yêu cầu một endpoint xác định.

### Ví dụ gửi bằng Python

~~~python
import socket

destination = ("127.0.0.1", 9000)
payload = b"hello from udp client"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    sent = sock.sendto(payload, destination)
    print("bytes accepted by local socket:", sent)
finally:
    sock.close()
~~~

Ví dụ gửi đến loopback trên cùng máy. Chương trình không cần gọi listen hoặc accept, vì UDP không có quy trình lắng nghe kết nối như TCP. Việc sendto hoàn tất chỉ cho biết hệ điều hành đã chấp nhận dữ liệu để gửi theo API; datagram vẫn có thể bị mất trên đường đi hoặc bị ứng dụng nhận bỏ qua.

## 3. Nhận UDP: bind và recvfrom

Một server UDP thường bind socket vào port đã biết để hệ điều hành chuyển datagram đến đúng socket. Sau đó, server gọi recvfrom để nhận payload cùng địa chỉ nguồn của datagram:

~~~c
struct sockaddr_storage peer;
socklen_t peer_length = sizeof(peer);
char buffer[2048];

ssize_t received = recvfrom(fd,
                            buffer,
                            sizeof(buffer),
                            0,
                            (struct sockaddr *)&peer,
                            &peer_length);
~~~

Địa chỉ nguồn giúp server biết datagram đến từ IP và port nào. Nếu server muốn trả lời, nó có thể dùng sendto với địa chỉ peer vừa nhận được. Server không cần accept một kết nối mới cho từng client.

### Ví dụ server và client bằng Python

Server:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

try:
    while True:
        data, peer = sock.recvfrom(2048)
        print("received from", peer, ":", data)
        sock.sendto(b"ack from application", peer)
finally:
    sock.close()
~~~

Client:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)

try:
    sock.sendto(b"ping", ("127.0.0.1", 9000))
    response, server = sock.recvfrom(2048)
    print("response from", server, ":", response)
finally:
    sock.close()
~~~

Chuỗi ack trong ví dụ là nội dung phản hồi do ứng dụng tự định nghĩa. UDP không tự sinh ACK. Nếu server không chạy, port bị chặn hoặc phản hồi bị mất, client có thể hết timeout mà không nhận được datagram nào.

Trong môi trường thực tế, server thường bind vào địa chỉ của giao diện cần phục vụ hoặc địa chỉ wildcard. 0.0.0.0 là wildcard IPv4, nghĩa là nhận trên các giao diện IPv4 cục bộ phù hợp. Nó không phải địa chỉ mà client ở máy khác nên dùng làm địa chỉ đích. Với IPv6, wildcard thường được biểu diễn là ::; hành vi nhận cả IPv4 qua socket IPv6 phụ thuộc cấu hình hệ điều hành.

## 4. Vòng đời trao đổi UDP không có handshake

Một trao đổi UDP đơn giản có thể bắt đầu bằng datagram đầu tiên:

~~~text
Client                                      Server
  |                                           |
  |--- UDP datagram: "query" ---------------->|
  |                                           |
  |<-- UDP datagram: "response" --------------|
  |                                           |
~~~

Không có SYN, SYN-ACK, ACK để thiết lập kết nối TCP trước đó. Mỗi datagram được xử lý độc lập ở tầng UDP. Nếu server cần biết trạng thái phiên, client identity hoặc tiến trình nhiều bước, ứng dụng phải tạo và quản lý trạng thái đó.

### So sánh thao tác cơ bản TCP và UDP

| Hoạt động | TCP | UDP |
|---|---|---|
| Tạo socket | SOCK_STREAM | SOCK_DGRAM |
| Phía server | bind, listen, accept | bind và recvfrom/recv |
| Phía client | connect để thiết lập kết nối TCP | Có thể sendto trực tiếp hoặc connect socket UDP để đặt peer mặc định |
| Đơn vị dữ liệu | Luồng byte; không giữ ranh giới lần ghi | Datagram; giữ ranh giới từng lần gửi |
| Xác nhận giao hàng | TCP ACK ở tầng vận chuyển | Không có ACK ở tầng UDP |
| Truyền lại | TCP tự retransmit theo cơ chế của nó | Ứng dụng tự quyết định nếu cần |
| Đóng giao tiếp | Đóng socket và kết thúc trạng thái kết nối | Đóng socket cục bộ; không có handshake đóng UDP |

## 5. UDP connect không phải TCP handshake

Một UDP socket có thể gọi API connect. Đây là điểm dễ gây nhầm: thao tác connect trên UDP không gửi SYN, không đợi SYN-ACK và không thiết lập kết nối tin cậy.

Thông thường, connect trên UDP socket có các tác dụng ở phía cục bộ:

- Đặt một peer mặc định gồm địa chỉ IP và port đích.
- Cho phép ứng dụng dùng send hoặc write mà không phải truyền địa chỉ đích ở mỗi lần gửi.
- Giới hạn datagram nhận qua socket vào peer đã chọn theo hành vi của hệ điều hành.
- Có thể giúp hệ điều hành gắn socket với route và trạng thái lỗi liên quan đến peer đó.

Ví dụ:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect(("127.0.0.1", 9000))

try:
    sock.send(b"message to the configured peer")
    response = sock.recv(2048)
finally:
    sock.close()
~~~

Ở đây, connect chỉ cấu hình peer cho socket UDP. Nếu không có server lắng nghe, thao tác connect vẫn có thể thành công vì không có handshake từ xa. Lỗi như ICMP Port Unreachable có thể được báo về socket sau đó, tùy hệ điều hành, thời điểm và API.

UDP connect không bổ sung ACK, retransmission, thứ tự, kiểm soát luồng hoặc kiểm soát tắc nghẽn. Nếu ứng dụng cần các tính chất đó, nó phải triển khai giao thức ứng dụng hoặc dùng một giao thức vận chuyển cung cấp chúng.

## 6. Ranh giới datagram và kích thước dữ liệu

UDP giữ ranh giới datagram. Nếu sender gửi hai datagram:

~~~text
sendto("ABC")
sendto("DEFG")
~~~

Receiver thường nhận hai lần đọc tương ứng với hai datagram, thay vì một luồng byte "ABCDEFG". Điều này khác TCP, nơi một lần send không tương ứng một lần recv; ứng dụng TCP phải tự định nghĩa framing nếu cần phân biệt thông điệp.

### Buffer nhận quá nhỏ

Nếu datagram lớn hơn buffer mà ứng dụng cung cấp cho recvfrom, phần dữ liệu vượt quá sức chứa có thể bị cắt bỏ hoặc bị loại theo hành vi API/hệ điều hành. Ứng dụng cần biết giới hạn kích thước datagram của giao thức và kiểm tra dấu hiệu truncation nếu API hỗ trợ.

Không nên coi việc recvfrom trả về một số byte bằng kích thước buffer là bằng chứng payload gốc có đúng độ dài đó. Có thể datagram đã lớn hơn buffer. Với API hỗ trợ recvmsg, cờ MSG_TRUNC hoặc thông tin control message có thể giúp phát hiện trường hợp này; chi tiết cụ thể phụ thuộc nền tảng.

Một datagram UDP có payload rỗng vẫn là một datagram hợp lệ. Một lần nhận trả về độ dài 0 có thể biểu thị datagram rỗng, không giống EOF trên TCP. Ứng dụng không nên diễn giải mọi kết quả đọc 0 byte từ UDP như peer đã đóng kết nối.

### MTU, phân mảnh và giới hạn thực tế

UDP cho phép payload về mặt định dạng lớn hơn kích thước mà một đường truyền có thể chuyển trong một gói IP. Khi datagram quá lớn so với MTU:

- IPv4 có thể phân mảnh gói IP nếu chính sách và cờ cho phép.
- IPv6 router không phân mảnh thay cho host nguồn; nguồn có thể dùng cơ chế Path MTU Discovery và phân mảnh tại host khi phù hợp.
- Mất một mảnh IP có thể khiến toàn bộ datagram không tái lắp ghép được.
- Firewall hoặc mạng trung gian có thể chặn fragment, làm datagram lớn thất bại dù datagram nhỏ hoạt động.

Vì vậy, ứng dụng thường nên tránh datagram quá lớn. Kích thước phù hợp phụ thuộc MTU đường đi, header IP, header UDP, encapsulation/VPN và giao thức. Có thể dùng Path MTU Discovery hoặc giới hạn payload bảo thủ theo môi trường triển khai; không có một con số payload tối ưu đúng cho mọi đường truyền.

## 7. Mất gói, trùng lặp và đảo thứ tự

UDP không cung cấp bảo đảm giao hàng. Datagrams có thể:

- Không đến nơi do mất gói, lỗi đường truyền, queue overflow hoặc chính sách mạng.
- Đến nhiều lần nếu ứng dụng hoặc tầng cao hơn gửi lại.
- Đến không theo thứ tự gửi do đường đi, định tuyến hoặc xử lý khác nhau.
- Đến sau khi ứng dụng đã hết thời gian chờ và bỏ qua phiên liên quan.

Nếu thứ tự hoặc phát hiện mất gói quan trọng, ứng dụng có thể thêm sequence number vào header riêng. Receiver dùng sequence number để phát hiện khoảng trống, datagram lặp hoặc datagram đến muộn. Nếu cần retransmission, sender cần có request ID, timeout và giới hạn số lần thử.

Ví dụ header ứng dụng:

~~~text
+----------------+----------------+------------------+
| Message ID      | Sequence       | Payload length   |
+----------------+----------------+------------------+
| Payload bytes                                      |
+----------------------------------------------------+
~~~

Đây chỉ là định dạng minh họa. Một giao thức thật cần xác định byte order, phiên bản, xác thực, giới hạn kích thước, cách xử lý số thứ tự quay vòng và chống giả mạo.

### Đừng biến retry UDP thành một cơn bão lưu lượng

Nếu nhiều client cùng không nhận được phản hồi rồi gửi lại ngay, server có thể nhận một đợt datagram dồn dập. Ứng dụng nên dùng backoff có jitter, giới hạn số lần retry, giới hạn tổng thời gian và kiểm soát tốc độ gửi. Với các giao thức công khai, cần cân nhắc chống giả mạo địa chỉ nguồn và khuếch đại phản hồi.

UDP không tự cung cấp congestion control. Một ứng dụng gửi UDP tốc độ cao phải tự điều chỉnh tốc độ hoặc dùng một giao thức ứng dụng có cơ chế congestion control phù hợp. Việc chỉ tăng buffer hoặc retry nhiều hơn có thể làm tắc nghẽn nặng thêm.

## 8. Unicast, broadcast và multicast

UDP thường được dùng cho nhiều kiểu phân phối:

- **Unicast:** một datagram gửi từ một sender đến một địa chỉ đích.
- **Broadcast IPv4:** một datagram được gửi đến địa chỉ broadcast của mạng con; switch/router và cấu hình hệ thống quyết định phạm vi chuyển tiếp.
- **Multicast:** một datagram gửi đến nhóm multicast; receiver tham gia nhóm để nhận lưu lượng theo cơ chế multicast của IP.

Broadcast không phải tính năng của UDP header; nó dựa vào địa chỉ đích IP và hỗ trợ của mạng. Broadcast IPv4 thường cần bật tùy chọn socket phù hợp, chẳng hạn SO_BROADCAST trên hệ thống kiểu BSD. IPv6 không dùng broadcast; multicast đảm nhiệm một số trường hợp phân phối đến nhóm.

Multicast hữu ích khi một nguồn cần gửi cùng nội dung đến nhiều receiver mà không phải gửi bản sao riêng ở tầng ứng dụng cho từng người nhận. Tuy nhiên, việc nhận được lưu lượng phụ thuộc vào việc tham gia nhóm, cấu hình mạng, IGMP/MLD và chính sách multicast. UDP multicast cũng không tự xác nhận tất cả thành viên đã nhận dữ liệu.

## 9. Socket blocking, nonblocking và xử lý nhiều datagram

Một lời gọi recvfrom trên socket blocking có thể chờ cho đến khi datagram đến, socket bị lỗi hoặc thao tác bị gián đoạn. Với nonblocking socket, nếu chưa có datagram, lời gọi thường trả lỗi tương đương EAGAIN/EWOULDBLOCK để ứng dụng tiếp tục công việc khác.

Server có nhiều client hoặc nhiều socket có thể dùng select, poll, epoll, kqueue hoặc I/O completion API tùy hệ điều hành. Khi socket báo có dữ liệu, ứng dụng thường đọc nhiều datagram cho đến khi hết dữ liệu sẵn có hoặc đạt giới hạn xử lý để tránh một socket chiếm toàn bộ thời gian CPU.

~~~text
event loop:
    chờ socket có thể đọc
    với mỗi socket sẵn sàng:
        lặp:
            thử nhận một datagram
            nếu không còn dữ liệu sẵn có:
                dừng vòng lặp socket này
            xác thực và kiểm tra datagram
            xử lý hoặc đưa vào hàng đợi ứng dụng
~~~

Khi xử lý datagram, tránh để một sender gửi liên tục làm cạn tài nguyên. Có thể giới hạn kích thước, số datagram trên mỗi lượt, số phiên, tốc độ theo IP/peer và kích thước hàng đợi. Các giới hạn này cần đi cùng chính sách xác thực phù hợp; địa chỉ IP nguồn của UDP có thể bị giả mạo trong một số tình huống.

## 10. Lỗi và phản hồi từ mạng

UDP không có handshake để xác định port đích đang mở trước khi gửi. Nếu datagram đến một port không có ứng dụng lắng nghe, host nhận có thể phát ICMP Destination Unreachable với mã Port Unreachable cho sender. Nhưng sender không phải lúc nào cũng nhận được thông báo này:

- ICMP có thể bị firewall lọc.
- Thông báo có thể bị mất hoặc giới hạn tốc độ.
- Lỗi có thể được báo bất đồng bộ cho socket sau một lời gọi gửi/nhận khác.
- Hành vi báo lỗi khác nhau giữa hệ điều hành và trạng thái socket đã connect hay chưa.

Vì vậy, không nhận được lỗi không chứng minh port đang mở. Tương tự, một lệnh gửi thành công không chứng minh server nhận được datagram.

Một số lỗi cục bộ thường gặp:

| Tình huống | Điều cần kiểm tra |
|---|---|
| Address family không phù hợp | Socket IPv4 hay IPv6 có khớp địa chỉ đích không? |
| Port bind đã được dùng | Có tiến trình khác đang giữ endpoint không? |
| Message quá lớn | Payload có vượt giới hạn socket, MTU hoặc giới hạn giao thức không? |
| Network unreachable | Route và giao diện mạng có phù hợp không? |
| Connection refused / Port unreachable | Có ICMP báo port đích không có listener hoặc có chính sách từ chối không? |
| Receive timeout | Server có nhận datagram và gửi phản hồi không? Đường về có bị chặn không? |

Tên lỗi và thời điểm nhận lỗi cụ thể phụ thuộc hệ điều hành. Khi debug, hãy log mã lỗi gốc, địa chỉ peer, thời điểm, message ID và trạng thái socket.

## 11. Kiểm tra UDP bằng công cụ mạng

### Xem socket UDP đang bind

Trên Linux:

~~~bash
ss -lunp
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetUDPEndpoint
netstat -ano -p udp
~~~

Các lệnh giúp xác định địa chỉ cục bộ và port mà socket UDP đang sử dụng. Một socket bind vào 127.0.0.1 chỉ phục vụ loopback IPv4; socket bind vào 0.0.0.0 có thể nhận trên các giao diện IPv4 cục bộ phù hợp.

### Gửi và nhận thử

Nếu đã cài netcat, có thể dùng một phiên bản hỗ trợ UDP:

~~~bash
nc -u -l 9000
~~~

Ở terminal khác:

~~~bash
printf 'hello\n' | nc -u 127.0.0.1 9000
~~~

Tùy phiên bản netcat, cú pháp lắng nghe có thể khác. Công cụ này hữu ích để thử gửi payload đơn giản, nhưng không kiểm tra đầy đủ logic timeout, sequence number, retry hay xử lý trùng lặp của ứng dụng.

### Bắt gói bằng tcpdump và Wireshark

Trên Linux:

~~~bash
sudo tcpdump -nn -i any 'udp port 9000'
~~~

Trong Wireshark, có thể dùng display filter:

~~~text
udp.port == 9000
udp.srcport == 9000
udp.dstport == 9000
ip.addr == 192.0.2.10 && udp
~~~

Khi đọc capture, kiểm tra IP nguồn/đích, port nguồn/đích, UDP length, checksum, thời điểm và payload. Đối chiếu capture ở cả sender và receiver:

- Thấy datagram ở sender nhưng không thấy ở receiver: xem route, firewall, NAT, packet loss và điểm capture.
- Thấy datagram ở receiver nhưng ứng dụng không log: kiểm tra bind address, port, socket buffer, buffer nhận và logic lọc.
- Thấy phản hồi rời server nhưng không về client: kiểm tra route về, firewall và địa chỉ/port nguồn sau NAT.
- Thấy datagram lặp hoặc sai thứ tự: đối chiếu message ID/sequence number ở tầng ứng dụng.

Packet capture tại một điểm chỉ cho thấy gói đã xuất hiện ở điểm đó. Nó không chứng minh ứng dụng đã đọc hoặc xử lý payload.

## 12. Quy trình thiết kế và chẩn đoán một trao đổi UDP

Khi xây dựng hoặc debug một giao thức UDP, hãy đi theo các bước:

1. **Xác định endpoint:** chọn IPv4 hay IPv6, địa chỉ bind, port cục bộ và IP/port peer.
2. **Xác định kích thước thông điệp:** chọn giới hạn payload thực tế theo MTU và overhead của đường truyền; xử lý datagram bị cắt hoặc quá lớn.
3. **Định nghĩa framing ứng dụng:** nếu cần nhiều loại message, thêm message type, version, ID và độ dài rõ ràng.
4. **Định nghĩa hành vi khi mất:** xác định thông điệp nào có thể bỏ qua, thông điệp nào cần ACK ở tầng ứng dụng và cách retry.
5. **Chống lặp và đến muộn:** dùng message ID hoặc sequence number, thời hạn phiên và chính sách loại bỏ dữ liệu cũ.
6. **Kiểm soát tốc độ:** giới hạn datagram, kích thước hàng đợi và tốc độ gửi; dùng backoff có jitter khi thử lại.
7. **Quan sát hai đầu:** log socket endpoint, message ID, thời điểm gửi/nhận và kết quả xử lý; capture tại sender và receiver khi cần.

Ví dụ, một ứng dụng telemetry gửi số đo định kỳ có thể chấp nhận mất một mẫu và không cần retry. Một ứng dụng điều khiển thiết bị có thể cần message ID, phản hồi xác nhận, timeout, retry có giới hạn và cơ chế chống lệnh lặp. Cùng dùng UDP nhưng chính sách ứng dụng khác nhau vì yêu cầu nghiệp vụ khác nhau.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| UDP phải bắt tay trước khi gửi. | UDP có thể gửi datagram đầu tiên ngay khi biết địa chỉ đích. |
| UDP connect tạo kết nối tin cậy. | UDP connect chỉ cấu hình peer mặc định và cách lọc datagram ở socket cục bộ; không có handshake. |
| Sendto thành công nghĩa là server nhận được. | Nó chỉ cho biết thao tác gửi được hệ điều hành chấp nhận ở phía cục bộ. |
| Một recv có thể gộp nhiều UDP datagram như TCP stream. | Mỗi datagram là một đơn vị riêng; ranh giới thông điệp được giữ. |
| recvfrom trả về 0 nghĩa là peer đã đóng socket. | UDP có thể mang datagram payload rỗng; UDP không có EOF theo cách đóng luồng TCP. |
| UDP luôn nhanh hơn TCP trong mọi ứng dụng. | UDP giảm cơ chế tích hợp nhưng hiệu năng phụ thuộc kích thước, tải, mạng và công việc ứng dụng. |
| UDP không cần kiểm soát tắc nghẽn. | Ứng dụng UDP vẫn phải tránh tạo tải quá mức và cần chính sách congestion control phù hợp. |

## 14. Ghi nhớ

- UDP gửi và nhận datagram mà không cần handshake vận chuyển.
- Ứng dụng gửi bằng sendto hoặc dùng peer mặc định sau khi connect UDP socket; server thường bind và nhận bằng recvfrom.
- UDP connect không tạo TCP-like connection, không có ACK, retransmission, flow control hay congestion control ở tầng UDP.
- Mỗi datagram giữ ranh giới riêng; buffer nhận quá nhỏ có thể làm dữ liệu bị cắt hoặc loại bỏ theo API.
- Datagram quá lớn có nguy cơ phân mảnh IP và mất toàn bộ khi một mảnh thất lạc; cần chọn payload phù hợp MTU đường đi.
- Nếu cần thứ tự, chống trùng, ACK hoặc retry, ứng dụng phải định nghĩa message ID, sequence number, timeout và chính sách gửi lại.
- Kiểm tra cả socket bind lẫn packet capture ở hai đầu; send thành công hoặc thấy gói tại một điểm chưa chứng minh ứng dụng đích đã xử lý.

### Tự kiểm tra

1. Vì sao một client UDP có thể gửi datagram đến server ngay mà không gọi connect?
2. Khi server gọi recvfrom, ngoài payload nó còn nhận được thông tin nào và dùng thông tin đó ra sao để phản hồi?
3. UDP socket gọi connect nhưng server không chạy. Vì sao connect vẫn có thể thành công và lỗi có thể xuất hiện ở thời điểm nào?
4. Nếu sender gửi hai datagram riêng, receiver có thể phân biệt chúng như thế nào? Điều gì xảy ra nếu buffer nhận nhỏ hơn datagram?
5. Vì sao một datagram UDP lớn có thể thất bại trên đường truyền dù socket sendto ở sender không báo lỗi?
6. Một ứng dụng UDP cần bảo đảm không thực hiện một lệnh hai lần. Hãy đề xuất cách dùng message ID, ACK ở tầng ứng dụng và retry có giới hạn.
