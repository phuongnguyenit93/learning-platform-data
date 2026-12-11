# Cổng nguồn và cổng đích trong phần đầu UDP

UDP dùng hai trường cổng để chuyển datagram đến đúng ứng dụng ở hai đầu: **source port (cổng nguồn)** cho biết cổng của ứng dụng gửi, còn **destination port (cổng đích)** cho biết cổng ứng dụng mà máy nhận cần chuyển datagram đến. Hai trường này nằm ngay đầu UDP header và mỗi trường dài 16 bit.

Ví dụ, một máy khách gửi truy vấn DNS từ cổng tạm thời 53000 đến máy chủ DNS tại UDP port 53. Datagram đi có source port 53000 và destination port 53. Phản hồi thường đảo hai giá trị: source port 53, destination port 53000. Nhờ vậy, hệ điều hành chuyển phản hồi về đúng socket của máy khách.

Port number không phải địa chỉ máy tính và cũng không phải cổng vật lý trên switch. Một port chỉ có ý nghĩa khi kết hợp với địa chỉ IP, giao thức vận chuyển và hướng của gói tin. TCP và UDP có không gian cổng riêng, nên TCP port 53 và UDP port 53 là hai endpoint khác nhau.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giải thích cách UDP header dùng cổng nguồn/đích để phân kênh datagram, cách socket bind và nhận dữ liệu, cách máy khách dùng ephemeral port, và cách NAT/firewall tác động đến luồng UDP. Sau bài học, bạn có thể đọc hai trường cổng trong packet capture, lần theo request/response và chẩn đoán lỗi gửi nhầm cổng hoặc bind sai địa chỉ.

## 1. UDP header có những trường nào?

UDP header có kích thước cố định 8 byte, gồm bốn trường 16 bit:

| Trường | Độ dài | Ý nghĩa |
|---|---:|---|
| Source Port | 16 bit | Cổng của ứng dụng gửi; có thể bằng 0 nếu nguồn không chỉ định cổng nhận phản hồi |
| Destination Port | 16 bit | Cổng ứng dụng đích mà datagram được gửi đến |
| Length | 16 bit | Tổng độ dài UDP header và dữ liệu UDP, tính bằng byte |
| Checksum | 16 bit | Kiểm tra lỗi cho UDP header và dữ liệu, kết hợp pseudo-header IP |

~~~text
  0               15 16              31
 +-----------------+-----------------+
 |   Source Port   | Destination Port|
 +-----------------+-----------------+
 |      Length     |    Checksum     |
 +-----------------+-----------------+
 |                                   |
 |          UDP application data     |
 |                                   |
 +-----------------------------------+
~~~

Mỗi trường cổng chứa giá trị từ 0 đến 65535. Hai byte của mỗi trường được truyền theo network byte order (big-endian), tức byte có trọng số cao xuất hiện trước trên đường truyền.

UDP header không có sequence number, acknowledgment number, cờ SYN/FIN hay cơ chế bắt tay. UDP dùng cổng để phân kênh datagram đến socket; bản thân UDP không thiết lập một kết nối có trạng thái như TCP.

## 2. Source port và destination port khác nhau thế nào?

**Source port** là cổng được ghi trong datagram ở phía gửi. Với một máy khách, hệ điều hành thường tự chọn một cổng tạm thời (ephemeral port) khi ứng dụng tạo socket và gửi datagram.

**Destination port** là cổng ở phía nhận mà ứng dụng gửi muốn tiếp cận. Với dịch vụ máy chủ, destination port thường là cổng đã được quy ước hoặc cấu hình cho dịch vụ, chẳng hạn DNS thường dùng UDP port 53.

Ví dụ một truy vấn DNS:

~~~text
Máy khách                                  Máy chủ DNS
192.0.2.10                                198.51.100.53
UDP port 53000                            UDP port 53
     |                                         |
     | SrcPort=53000, DstPort=53               |
     |---------------------------------------->|
     |                                         |
     | SrcPort=53, DstPort=53000               |
     |<----------------------------------------|
     |                                         |
~~~

Trong datagram đi:

- Source IP: 192.0.2.10
- Source port: 53000
- Destination IP: 198.51.100.53
- Destination port: 53

Trong phản hồi, địa chỉ IP và port nguồn/đích thường đảo chiều. Máy chủ dùng port dịch vụ 53 làm source port của phản hồi; máy khách dùng port 53000 làm destination port để hệ điều hành tìm socket nhận tương ứng.

Source port không nhất thiết phải là ephemeral port. Một ứng dụng có thể bind một cổng cụ thể trước khi gửi. UDP cũng cho phép source port bằng 0 khi ứng dụng không chỉ định cổng để nhận phản hồi; khi đó peer không có một source port thông thường để gửi response trở lại.

## 3. Port number là 16 bit và được phân loại ra sao?

Không gian port number có 65536 giá trị, từ 0 đến 65535. IANA chia các dải cổng thành ba nhóm thường được nhắc đến:

| Dải cổng | Tên | Mục đích tổng quát |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Các dịch vụ phổ biến, thường cần quyền đặc biệt để bind trên một số hệ điều hành |
| 1024–49151 | User / Registered Ports | Các ứng dụng và dịch vụ đã đăng ký hoặc sử dụng theo cấu hình |
| 49152–65535 | Dynamic / Private Ports | Dải thường dùng cho cổng tạm thời và mục đích riêng |

Đây là phân loại đăng ký, không phải quy tắc bắt buộc rằng mọi hệ điều hành chỉ được chọn ephemeral port trong dải 49152–65535. Dải ephemeral thực tế có thể cấu hình khác nhau theo hệ điều hành và chính sách máy chủ.

Một số cổng dịch vụ thường gặp:

| Dịch vụ | Port thường dùng | Ghi chú |
|---|---:|---|
| DNS | UDP 53 | Truy vấn DNS thông thường; DNS cũng có thể dùng TCP 53 trong các tình huống phù hợp |
| DHCP server | UDP 67 | Cổng máy chủ DHCPv4 |
| DHCP client | UDP 68 | Cổng máy khách DHCPv4 |
| NTP | UDP 123 | Đồng bộ thời gian |
| SNMP | UDP 161 | Truy vấn/nhận quản trị SNMP; trap thường dùng UDP 162 |
| TFTP | UDP 69 | Cổng nhận yêu cầu ban đầu; luồng truyền có thể dùng port khác |
| Syslog | UDP 514 | Cổng truyền syslog qua UDP theo cấu hình phổ biến |

Các số cổng là giá trị quy ước phổ biến; ứng dụng có thể được cấu hình dùng cổng khác. Không thể kết luận một dịch vụ đang chạy chỉ vì thấy một packet có destination port tương ứng.

## 4. Cùng một số port nhưng TCP và UDP là hai endpoint khác nhau

TCP và UDP có không gian port độc lập. Một máy có thể đồng thời chạy dịch vụ TCP port 53 và UDP port 53 nếu các socket bind phù hợp. Hệ điều hành phân biệt chúng theo giao thức vận chuyển.

Ví dụ:

~~~text
TCP 198.51.100.53:53  -> socket TCP của dịch vụ
UDP 198.51.100.53:53  -> socket UDP của dịch vụ
~~~

Đây không phải một socket dùng chung. TCP có trạng thái kết nối, sequence number và ACK; UDP chuyển datagram độc lập, không tự xác nhận hay truyền lại.

Khi cấu hình firewall, NAT hoặc công cụ kiểm tra cổng, luôn chỉ rõ giao thức. Một quy tắc cho phép TCP 53 không tự động cho phép UDP 53. Tương tự, một phép thử TCP đến port 123 không xác minh dịch vụ NTP dùng UDP đang hoạt động.

## 5. Hệ điều hành chuyển datagram đến socket như thế nào?

Khi một UDP datagram đến máy, ngăn xếp IP kiểm tra packet rồi chuyển UDP payload lên tầng UDP. Tầng UDP dùng thông tin địa chỉ và port để tìm socket phù hợp. Destination port là thành phần quan trọng để chọn ứng dụng nhận.

Ở mức khái quát, socket UDP thường được nhận diện theo địa chỉ cục bộ và cổng cục bộ; socket đã connect() ở mức API còn có thể được ràng buộc với peer từ xa. Khi nhiều socket cùng bind một cổng, quy tắc phân phối phụ thuộc tùy chọn socket, hệ điều hành, địa chỉ bind và cơ chế multicast.

Các kiểu bind thường gặp:

- **Bind vào một địa chỉ cụ thể:** socket nhận datagram gửi đến địa chỉ IP và port đó.
- **Bind vào wildcard IPv4 (0.0.0.0):** socket có thể nhận datagram đến các địa chỉ IPv4 cục bộ phù hợp.
- **Bind vào wildcard IPv6 (::):** socket nhận trên các địa chỉ IPv6 cục bộ theo cấu hình; khả năng nhận IPv4-mapped traffic tùy hệ điều hành và tùy chọn socket.
- **Bind vào loopback:** socket chỉ phục vụ lưu lượng cục bộ qua địa chỉ loopback tương ứng.

Nếu ứng dụng chỉ bind vào 127.0.0.1:5353, datagram gửi đến IP LAN của máy ở port 5353 có thể không được socket đó nhận. Khi chẩn đoán, cần xem cả địa chỉ bind, không chỉ port number.

### UDP socket có connect() không?

Một số API cho phép gọi connect() trên UDP socket. Thao tác này không gửi TCP-style handshake và không tạo bảo đảm giao nhận. Nó thường đặt peer mặc định cho các lần send/receive, cho phép dùng send()/recv() thay vì chỉ sendto()/recvfrom(), và có thể khiến socket chỉ nhận datagram từ peer đã chọn.

Vì vậy, từ “connected UDP socket” mô tả trạng thái cấu hình ở API và ngăn xếp hệ điều hành; nó không biến UDP thành TCP.

## 6. Theo dõi một request và response bằng cổng nguồn/đích

Hãy xét một ứng dụng gửi truy vấn NTP:

~~~text
Client: 192.0.2.25:54012
Server: 198.51.100.123:123

Request:
192.0.2.25:54012  ->  198.51.100.123:123
UDP source port = 54012
UDP destination port = 123

Response:
198.51.100.123:123  ->  192.0.2.25:54012
UDP source port = 123
UDP destination port = 54012
~~~

Khi đọc packet capture, đừng chỉ tìm destination port 123. Hãy kiểm tra cả source port, địa chỉ IP và chiều truyền. Phản hồi có source port 123 nhưng destination port là ephemeral port của máy khách.

Một luồng UDP thường được nhận diện bằng bộ năm giá trị (5-tuple):

1. Giao thức vận chuyển (UDP).
2. Địa chỉ IP nguồn.
3. Cổng nguồn.
4. Địa chỉ IP đích.
5. Cổng đích.

5-tuple giúp phân biệt các luồng có cùng port dịch vụ nhưng đến từ những máy khách hoặc socket khác nhau. Trong một số trường hợp multicast, broadcast hoặc socket wildcard, cách hệ điều hành phân phối datagram có quy tắc bổ sung; 5-tuple vẫn là cách hữu ích để mô tả luồng trên mạng.

## 7. NAT/PAT có thể thay đổi source port

Khi máy khách nằm sau NAT, router có thể thay địa chỉ IP nguồn riêng bằng địa chỉ IP công cộng. Với PAT (Port Address Translation), thiết bị còn có thể thay source port để phân biệt nhiều luồng UDP cùng dùng một địa chỉ công cộng.

Ví dụ:

~~~text
Trước NAT:
192.168.1.20:53000 -> 198.51.100.53:53

Sau NAT:
203.0.113.8:62001 -> 198.51.100.53:53
~~~

Máy chủ DNS nhìn thấy source port 62001 và địa chỉ công cộng 203.0.113.8. Khi phản hồi, nó gửi về 203.0.113.8:62001. NAT tra bảng mapping rồi chuyển datagram về 192.168.1.20:53000.

NAT có thể thay đổi source port, vì vậy không nên giả định port mà ứng dụng bind ở máy khách luôn giống port mà máy chủ bên ngoài nhìn thấy. Mapping UDP cũng có thể hết hạn sau một khoảng không hoạt động; phản hồi đến sau khi mapping bị xóa có thể không được chuyển về máy khách.

Nếu ứng dụng gửi UDP qua NAT, cần kiểm tra:

- Mapping được tạo cho đúng địa chỉ/cổng và giao thức UDP.
- Thời gian tồn tại của mapping có đủ cho thời gian chờ phản hồi không.
- Firewall cho phép phản hồi thuộc mapping đó.
- Ứng dụng có gửi keepalive hoặc lưu lượng phù hợp nếu giao thức yêu cầu duy trì mapping không.
- Port nguồn sau NAT có bị thay đổi hay xung đột không.

## 8. Đọc bốn trường UDP header bằng ví dụ

Giả sử Wireshark giải mã UDP header như sau:

~~~text
Source Port:      53
Destination Port: 50000
Length:           32
Checksum:         0x....
~~~

Có thể diễn giải:

- Datagram đi từ một ứng dụng dùng UDP source port 53.
- Datagram được gửi đến socket đang nhận tại UDP destination port 50000.
- Tổng độ dài UDP header và dữ liệu là 32 byte.
- UDP header dài 8 byte, do đó payload UDP dài 24 byte.
- Checksum được dùng để kiểm tra lỗi theo quy tắc IPv4/IPv6.

Trường Length tính cả 8 byte header. Giá trị nhỏ nhất hợp lệ là 8, tương ứng datagram không có payload. Nếu UDP Length lớn hơn kích thước payload IP thực tế, packet không hợp lệ hoặc bị cắt cụt; nếu nhỏ hơn, phần byte dư không thuộc UDP datagram được chỉ ra bởi trường Length.

### Byte order

Giả sử source port được ghi là 0x0035. Theo big-endian:

~~~text
0x00 0x35 = 53 decimal
~~~

Destination port 0xC350 tương ứng:

~~~text
0xC350 = 50000 decimal
~~~

Wireshark thường hiển thị port dưới dạng số thập phân. Khi đọc hex dump, cần ghép hai byte theo network byte order trước khi đổi sang số thập phân.

## 9. Checksum có liên quan gì đến port?

Checksum không dùng để chọn socket, nhưng nằm trong cùng UDP header. Nó kiểm tra lỗi của UDP header và dữ liệu, đồng thời bao gồm pseudo-header IP có địa chỉ nguồn, địa chỉ đích, số giao thức và UDP length. Nhờ vậy, checksum cũng giúp phát hiện một số lỗi liên quan đến việc datagram được chuyển đến sai endpoint IP.

Quy tắc khác nhau giữa IP version:

- Với IPv4, UDP checksum có thể được bỏ qua; checksum bằng 0 biểu thị không dùng checksum UDP.
- Với IPv6, UDP checksum thông thường là bắt buộc. Có ngoại lệ hạn chế cho một số loại tunnel được tiêu chuẩn cho phép; không nên coi checksum 0 là hợp lệ cho mọi lưu lượng IPv6.
- Nếu phép tính checksum tạo ra giá trị 0, cách biểu diễn trên đường truyền dùng giá trị all-ones theo quy tắc UDP để phân biệt với trường hợp IPv4 không dùng checksum.

Checksum sai có thể khiến datagram bị loại trước khi ứng dụng nhận. Vì vậy, khi packet capture cho thấy packet đến card mạng nhưng ứng dụng không nhận, hãy xem cả checksum, fragmentation, firewall và socket bind.

## 10. Dùng công cụ kiểm tra socket UDP

### Linux

~~~bash
# Xem các UDP socket đang bind cùng tiến trình nếu có quyền
sudo ss -uapn

# Lọc socket UDP dùng local port 5353
sudo ss -uapn 'sport = :5353'

# Tìm tiến trình sở hữu UDP port 5353
sudo lsof -nP -iUDP:5353

# Bắt datagram UDP có port 53 ở một trong hai đầu
sudo tcpdump -ni any 'udp port 53'
~~~

Đầu ra ss giúp xác nhận ứng dụng có socket bind và địa chỉ cục bộ nào. Nếu không thấy socket, kiểm tra dịch vụ đã khởi động, có bind đúng giao thức UDP và đúng địa chỉ hay chưa.

### Windows PowerShell

~~~powershell
# Tìm endpoint UDP đang bind local port 5353
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Tra tiến trình theo PID trả về
Get-Process -Id 1234

# Xem các UDP endpoint hiện có
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Windows có thể dùng pktmon hoặc Wireshark để bắt packet. Bảng UDP endpoint cho biết socket đang bind, nhưng không cho biết chắc datagram từ mạng có đến được socket hay ứng dụng đã xử lý payload.

## 11. Lọc cổng nguồn và cổng đích trong Wireshark

Các display filter sau giúp tìm datagram theo port:

~~~text
# UDP source port 53
udp.srcport == 53

# UDP destination port 53
udp.dstport == 53

# Source hoặc destination port là 53
udp.port == 53

# Datagram có độ dài UDP lớn hơn 1200 byte
udp.length > 1200

# Chọn một UDP conversation/stream; thay N bằng số stream
udp.stream eq N
~~~

Khi phân tích một request/response:

1. Lọc destination port của dịch vụ để tìm request đi vào.
2. Ghi lại source IP và source port của máy khách.
3. Tìm phản hồi có source port của dịch vụ và destination port khớp endpoint máy khách.
4. Nếu máy khách nằm sau NAT, so sánh packet ở phía trong và ngoài NAT để xác định mapping.
5. Nếu không có response, xác định request có rời client, có đến server và server có phát response hay không.
6. Kiểm tra UDP checksum, IP fragmentation và firewall rule nếu packet đến nhưng không được ứng dụng xử lý.

Filter udp.port == 53 tìm cả source lẫn destination port. Nó hữu ích khi không biết chiều packet, nhưng có thể hiển thị cả query và response; cần xem source/destination để phân biệt.

## 12. Những lỗi thường gặp liên quan đến cổng UDP

### Gửi nhầm destination port

Ứng dụng gửi datagram đến cổng khác với cổng mà server bind. Máy nhận có thể trả ICMP Port Unreachable, im lặng hoặc xử lý bởi một ứng dụng khác nếu có socket tại port đó. UDP không có handshake nên client không nhất thiết nhận được lỗi ngay lập tức.

### Server bind sai địa chỉ

Server bind vào loopback nhưng client từ máy khác gửi đến IP LAN. Packet có thể đến máy chủ nhưng không khớp socket đang lắng nghe trên địa chỉ đó.

### Nhầm TCP với UDP

Ứng dụng mở TCP socket trong khi dịch vụ đích đang chờ UDP, hoặc firewall chỉ cho phép một giao thức. Cùng số port không có nghĩa cùng endpoint.

### Source port bị chặn hoặc NAT mapping hết hạn

Firewall có thể lọc theo source port, hoặc NAT đã xóa mapping trước khi phản hồi quay về. Cần kiểm tra packet ở hai phía thiết bị.

### Không có listener

Nếu không có socket UDP bind destination port, hệ điều hành có thể gửi ICMP Port Unreachable, nhưng chính sách firewall có thể chặn ICMP hoặc bỏ datagram âm thầm. Vì UDP không có kết nối, kết quả timeout không xác định chắc chắn port đang mở hay đóng.

## 13. Bảo mật: port number không xác thực người gửi

Source port chỉ là một giá trị trong packet. Nó không chứng minh ứng dụng gửi là dịch vụ hợp lệ hoặc người gửi là người dùng được phép. Địa chỉ IP và source port có thể bị giả mạo trong một số tình huống; NAT cũng có thể thay đổi port trên đường đi.

Không nên cấp quyền truy cập chỉ vì packet đến từ source port quen thuộc, chẳng hạn UDP source port 53. Firewall có thể dùng địa chỉ, giao thức và port làm tiêu chí lọc, nhưng xác thực ứng dụng cần cơ chế riêng như mật mã, token, chữ ký hoặc giao thức có bảo vệ phù hợp.

Một dịch vụ UDP công khai cũng cần cân nhắc:

- Giới hạn kích thước datagram và tốc độ request.
- Xác thực request trước khi thực hiện hành động tốn tài nguyên.
- Tránh phản hồi lớn cho request nhỏ không được xác thực để giảm nguy cơ khuếch đại.
- Xử lý datagram trùng, mất hoặc sai thứ tự nếu ứng dụng cần.
- Không tin source port là bằng chứng danh tính hoặc quyền truy cập.

## 14. Quy trình chẩn đoán một dịch vụ UDP không phản hồi

Giả sử client gửi truy vấn đến UDP port 5353 nhưng không nhận được response:

1. **Xác nhận endpoint:** kiểm tra IP đích, UDP destination port và source port thực tế.
2. **Kiểm tra socket server:** dùng ss/lsof trên Linux hoặc Get-NetUDPEndpoint trên Windows để xác nhận listener bind đúng địa chỉ và port.
3. **Bắt gói ở client:** xác nhận request thực sự rời giao diện mạng.
4. **Bắt gói ở server:** xác định request có đến máy chủ hay không.
5. **Kiểm tra response:** xem server có phát datagram trả lời với source port phù hợp và destination port của client không.
6. **Kiểm tra firewall/NAT:** xác nhận quy tắc áp dụng cho UDP, mapping còn hiệu lực và phản hồi được phép quay về.
7. **Kiểm tra checksum/fragmentation:** xác định packet có bị loại ở tầng IP/UDP trước khi tới ứng dụng không.
8. **Kiểm tra log ứng dụng:** xác định request có được parse, xác thực và xử lý hay không.

Vì UDP không có handshake, phép thử chỉ gửi datagram mà không nhận response không đủ để khẳng định server không hoạt động. Hãy dùng một request hợp lệ của giao thức ứng dụng hoặc một phép kiểm tra có phản hồi rõ ràng.

## 15. Những nhầm lẫn thường gặp

- **Source port không phải cổng dịch vụ đích.** Client thường dùng ephemeral source port; server nhận tại destination port của dịch vụ.
- **Phản hồi thường đảo source/destination port.** Server gửi từ cổng dịch vụ về cổng tạm thời của client.
- **Port number không định danh toàn cục một ứng dụng.** Cần xét IP, giao thức và port; cùng số port TCP và UDP là hai endpoint riêng.
- **UDP không có handshake.** Gửi datagram không chứng minh peer đang lắng nghe hoặc sẽ trả lời.
- **Source port có thể bằng 0.** Khi không chỉ định cổng nguồn, peer không có port thông thường để gửi response trực tiếp.
- **NAT có thể đổi source port.** Port ở phía server nhìn thấy có thể khác port mà ứng dụng bind cục bộ.
- **Bind port không đồng nghĩa bind mọi địa chỉ.** Socket bind loopback không tự nhận datagram gửi đến IP LAN.
- **Source port không phải cơ chế xác thực.** Không dùng port number làm bằng chứng danh tính người gửi.

## Tự kiểm tra

1. Một client gửi DNS query từ UDP port 53000 đến server port 53. Hai trường port trong response thường có giá trị nào?
2. Vì sao TCP port 53 và UDP port 53 có thể được sử dụng đồng thời trên cùng một máy?
3. UDP Length bằng 40 byte. Payload UDP dài bao nhiêu byte?
4. Server chỉ bind vào 127.0.0.1:5353. Vì sao datagram gửi đến địa chỉ IP LAN của server ở port 5353 có thể không đến socket?
5. Máy chủ nhìn thấy source port 62001 trong khi ứng dụng client bind port 53000. Thiết bị nào có thể đã thay đổi port và vì sao?

**Gợi ý trả lời:** (1) Source port 53, destination port 53000. (2) TCP và UDP có không gian socket/port độc lập, nên cùng số port không xung đột nếu bind theo giao thức tương ứng. (3) 40 - 8 = 32 byte. (4) Socket chỉ bind loopback nên không nhận datagram gửi đến địa chỉ LAN. (5) NAT/PAT có thể dịch source port để tạo mapping duy nhất cho luồng UDP.
