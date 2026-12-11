# Địa chỉ IP và số cổng định danh đầu cuối như thế nào

Khi một ứng dụng gửi dữ liệu qua mạng, hệ điều hành cần biết dữ liệu phải đi đến máy hoặc giao diện mạng nào, rồi chuyển dữ liệu cho tiến trình nào trên máy đích. Hai lớp mạng đảm nhiệm hai phần việc khác nhau:

- **Địa chỉ IP** giúp định tuyến gói tin đến một giao diện mạng có thể được tiếp cận.
- **Số cổng (port)** giúp tầng vận chuyển phân phối dữ liệu đến đúng socket của ứng dụng trên giao diện đó.

Vì vậy, để mô tả một đầu cuối ứng dụng, ta thường cần ít nhất **địa chỉ IP, giao thức vận chuyển và số cổng**. Chỉ có địa chỉ IP thì thường chưa đủ để xác định dịch vụ; chỉ có số cổng cũng không đủ để xác định máy đích.

Sau bài học, bạn có thể giải thích vai trò của IP và port, đọc một cặp địa chỉ nguồn/đích trong gói tin, phân biệt socket TCP với UDP, và dùng các công cụ mạng cơ bản để tìm nguyên nhân khi không kết nối được đến dịch vụ.

## 1. Địa chỉ IP xác định giao diện mạng ở đâu?

IP là giao thức ở **tầng mạng**. Địa chỉ IP là địa chỉ logic được gán cho một giao diện mạng (network interface), chẳng hạn card Ethernet, Wi-Fi hoặc giao diện ảo của máy ảo và container. Router đọc địa chỉ IP đích để quyết định chuyển gói tin qua đường nào.

Một máy có thể có nhiều giao diện và nhiều địa chỉ IP cùng lúc. Ví dụ, máy tính có thể có một địa chỉ trên Wi-Fi, một địa chỉ trên mạng VPN và một địa chỉ loopback. Vì thế, nói “IP của máy” đôi khi chưa đủ chính xác; cần biết địa chỉ thuộc giao diện nào và có thể được định tuyến từ vị trí nào.

### IPv4 và IPv6

**IPv4** dùng địa chỉ dài 32 bit, thường được viết thành bốn số thập phân cách nhau bằng dấu chấm. Ví dụ:

~~~text
192.168.1.25
203.0.113.18
~~~

**IPv6** dùng địa chỉ dài 128 bit, được viết bằng các nhóm chữ số hệ thập lục phân ngăn cách bằng dấu hai chấm. Các nhóm số 0 liên tiếp có thể được rút gọn theo quy tắc IPv6. Ví dụ:

~~~text
2001:db8:12:34::25
fe80::a4b2:19ff:fe21:7788
~~~

Dải 2001:db8::/32 được dành riêng cho tài liệu và ví dụ. Địa chỉ trong dải này không phải địa chỉ Internet công cộng để dùng cho một dịch vụ thật.

### Một số loại địa chỉ thường gặp

| Loại địa chỉ | Ví dụ | Ý nghĩa |
|---|---|---|
| IPv4 riêng (private) | 10.0.0.8, 172.16.4.2, 192.168.1.25 | Dùng trong mạng nội bộ; không được định tuyến trực tiếp trên Internet công cộng. |
| Loopback IPv4 | 127.0.0.1 | Gửi dữ liệu về chính máy đang chạy ứng dụng. |
| Loopback IPv6 | ::1 | Tương đương loopback IPv4 trong IPv6. |
| Địa chỉ chưa chỉ định IPv4 | 0.0.0.0 | Thường dùng khi bind để lắng nghe trên mọi giao diện IPv4 cục bộ; không phải địa chỉ máy đích thông thường. |
| Địa chỉ chưa chỉ định IPv6 | :: | Thường dùng để bind trên mọi giao diện IPv6 cục bộ. |
| Link-local IPv6 | fe80::/10 | Có ý nghĩa trên cùng liên kết mạng; router không chuyển tiếp loại địa chỉ này sang liên kết khác. |

Ba dải IPv4 riêng được dùng phổ biến là 10.0.0.0/8, 172.16.0.0/12 và 192.168.0.0/16. Một địa chỉ riêng có thể xuất hiện ở nhiều mạng gia đình hoặc văn phòng khác nhau. Do đó, chỉ nhìn thấy 192.168.1.25 không thể kết luận đó là cùng một thiết bị ở mọi nơi.

Địa chỉ loopback hữu ích khi kiểm thử dịch vụ ngay trên máy đang chạy dịch vụ. Nếu một chương trình chỉ bind vào 127.0.0.1, máy khác trong LAN không thể truy cập chương trình qua địa chỉ Wi-Fi của máy đó. Tương tự, 0.0.0.0 là địa chỉ bind đại diện cho mọi giao diện IPv4 cục bộ; không nên nhập 0.0.0.0 làm địa chỉ máy chủ từ xa trong trình duyệt hoặc ứng dụng client.

## 2. Số cổng xác định ứng dụng nào nhận dữ liệu?

IP đưa gói tin đến đúng máy hoặc giao diện mạng. Trên máy đích, vẫn còn câu hỏi: dữ liệu thuộc về ứng dụng nào? Tầng vận chuyển giải quyết việc này bằng số cổng.

TCP và UDP đều có trường port nguồn và port đích. Mỗi số cổng là một giá trị 16 bit, vì vậy có thể biểu diễn các giá trị từ 0 đến 65535. Số cổng thuộc về **giao thức vận chuyển**; TCP port 443 và UDP port 443 là hai điểm cuối khác nhau và có thể được sử dụng độc lập.

Một số cổng dịch vụ quen thuộc:

| Giao thức vận chuyển | Cổng | Dịch vụ thường dùng |
|---|---:|---|
| TCP | 22 | SSH |
| TCP | 80 | HTTP |
| TCP | 443 | HTTPS |
| UDP và TCP | 53 | DNS |
| UDP | 123 | NTP |
| UDP | 443 | Có thể dùng cho HTTP/3 qua QUIC |

Đây là các quy ước phổ biến, không phải bảo đảm rằng mọi máy dùng cổng đó đều đang chạy đúng dịch vụ tương ứng. Dịch vụ có thể được cấu hình sang cổng khác; một cổng cũng có thể không có tiến trình nào lắng nghe.

### Các dải số cổng

IANA chia số cổng thành ba dải đăng ký chính:

| Dải | Tên thường gọi | Mục đích |
|---|---|---|
| 0–1023 | System / well-known ports | Các dịch vụ hệ thống phổ biến. |
| 1024–49151 | User / registered ports | Các dịch vụ được đăng ký hoặc ứng dụng sử dụng. |
| 49152–65535 | Dynamic / private ports | Thường được dùng làm cổng tạm thời cho phía client. |

Hệ điều hành thường tự chọn một **cổng tạm thời (ephemeral port)** cho kết nối client khi ứng dụng không yêu cầu một cổng nguồn cụ thể. Dải ephemeral thực tế có thể cấu hình khác nhau giữa hệ điều hành và môi trường; không nên giả định mọi máy luôn dùng đúng cùng một dải.

Cổng 0 có ý nghĩa đặc biệt trong một số API bind: ứng dụng yêu cầu hệ điều hành chọn một cổng còn trống. Sau khi bind thành công, ứng dụng có thể truy vấn cổng thực tế đã được cấp. Cổng 0 không phải lựa chọn thông thường để một client kết nối tới dịch vụ từ xa.

## 3. Đầu cuối, socket và kết nối được biểu diễn ra sao?

Một **socket** là điểm giao tiếp mà ứng dụng dùng để gửi hoặc nhận dữ liệu qua mạng. Khi tạo socket, ứng dụng chọn họ địa chỉ (IPv4 hoặc IPv6) và giao thức vận chuyển (TCP hoặc UDP). Khi bind socket, ứng dụng gắn socket với địa chỉ IP cục bộ và số cổng.

Có thể hình dung một đầu cuối vận chuyển như sau:

~~~text
Giao thức + địa chỉ IP + số cổng
TCP      + 192.0.2.10  + 53024
UDP      + 192.0.2.10  + 53024
~~~

Hai dòng trên là hai socket endpoint khác nhau vì giao thức khác nhau, dù IP và số cổng giống nhau.

### Phía server và phía client

Một server thường bind vào một cổng đã biết để client có thể tìm đến. Ví dụ, một web server có thể lắng nghe TCP port 443. Client thường không cần chọn cổng nguồn cố định; hệ điều hành cấp một ephemeral port, chẳng hạn 53024.

~~~text
Client                                      Server
192.0.2.10:53024  ---- TCP port 443 ---->  198.51.100.20:443
      IP nguồn       giao thức, dữ liệu       IP đích
      port nguồn                              port đích
~~~

Các địa chỉ 192.0.2.0/24 và 198.51.100.0/24 ở ví dụ này thuộc các dải dành riêng cho tài liệu. Chúng giúp minh họa cấu trúc mà không chỉ đến một máy chủ thật.

Server nhận biết socket đang lắng nghe trên địa chỉ và port nào. Với TCP, sau khi bắt tay thành công, hệ điều hành tạo trạng thái cho kết nối cụ thể. Một server có thể phục vụ nhiều client cùng lúc trên cùng một cổng đích, vì mỗi kết nối được phân biệt bằng thông tin đầu cuối của hai phía.

### Bộ giá trị nhận diện một luồng mạng

Một luồng TCP thường được nhận diện bằng **5-tuple**:

1. Giao thức vận chuyển, ví dụ TCP.
2. Địa chỉ IP nguồn.
3. Số cổng nguồn.
4. Địa chỉ IP đích.
5. Số cổng đích.

Ví dụ:

~~~text
TCP, 192.0.2.10, 53024, 198.51.100.20, 443
~~~

Một client khác có thể kết nối đến cùng server endpoint 198.51.100.20:443 nhưng dùng địa chỉ nguồn hoặc cổng nguồn khác. Vì vậy, hai kết nối vẫn được phân biệt. Chiều dữ liệu ngược lại có cặp nguồn và đích đảo vai trò.

Đối với UDP, mỗi datagram cũng mang thông tin IP và port nguồn/đích. UDP không thiết lập một kết nối tin cậy bằng handshake như TCP; một UDP socket có thể nhận datagram từ nhiều địa chỉ nguồn. Một ứng dụng vẫn có thể gọi API connect trên UDP socket để đặt peer mặc định và lọc nguồn gửi, nhưng thao tác đó không tạo handshake hay bảo đảm giao hàng ở tầng UDP.

### TCP và UDP dùng port theo cách nào?

- **TCP** cung cấp luồng byte có kết nối. Hai phía thực hiện bắt tay để thiết lập kết nối; TCP dùng số thứ tự, ACK và retransmission để hỗ trợ truyền dữ liệu tin cậy, đúng thứ tự. Kết nối được gắn với cặp endpoint nguồn/đích và trạng thái TCP.
- **UDP** gửi từng datagram độc lập, giữ ranh giới thông điệp của từng datagram và không tự cung cấp ACK, retransmission hay bảo đảm thứ tự. Ứng dụng cần tự xử lý các yêu cầu đó nếu cần.

Port chỉ giúp phân phối dữ liệu đến socket phù hợp. Nó không tự làm UDP trở nên tin cậy, cũng không cho biết ứng dụng đang xử lý dữ liệu đúng hay không. Một gói UDP đến đúng port vẫn có thể bị ứng dụng bỏ qua hoặc không nhận được phản hồi.

## 4. Vì sao địa chỉ và port có thể thay đổi trên đường truyền?

Trong mạng gia đình và nhiều mạng doanh nghiệp, thiết bị thường dùng địa chỉ IPv4 riêng. Router biên có thể thực hiện **NAT** (Network Address Translation) để cho nhiều thiết bị dùng chung một địa chỉ IPv4 công cộng. Với kiểu NAT có dịch port (PAT/NAPT), router có thể thay đổi cả địa chỉ IP và số cổng.

Ví dụ minh họa:

~~~text
Trước NAT:
192.168.1.25:53024  ->  203.0.113.80:443

Sau NAT trên đường Internet:
203.0.113.5:62001   ->  203.0.113.80:443
~~~

Router lưu ánh xạ để chuyển gói phản hồi về đúng thiết bị nội bộ. Vì thế, server Internet có thể nhìn thấy endpoint công cộng 203.0.113.5:62001 thay vì endpoint riêng 192.168.1.25:53024. Khi đọc packet capture, cần biết điểm bắt gói nằm trước hay sau NAT để diễn giải đúng địa chỉ và port.

NAT không thay thế firewall. Việc một gói có địa chỉ và port đích hợp lệ không có nghĩa là nó được phép đi qua mọi chính sách mạng. Firewall, security group, bộ định tuyến và cấu hình port forwarding đều có thể quyết định lưu lượng có được chuyển tiếp hay không.

## 5. Tên miền, địa chỉ IP và port liên quan thế nào?

Người dùng thường nhập tên miền thay vì địa chỉ IP. DNS phân giải tên miền thành một hoặc nhiều địa chỉ IP; sau đó ứng dụng dùng địa chỉ IP để thiết lập giao tiếp. DNS không tự xác định mọi port của mọi ứng dụng.

Trong URL, scheme thường quy định port mặc định. Ví dụ:

~~~text
https://example.com/       -> thường dùng TCP port 443
http://example.com/        -> thường dùng TCP port 80
https://example.com:8443/  -> chỉ rõ port 8443
~~~

Ứng dụng có thể dùng giao thức khác hoặc port khác theo cấu hình. Chẳng hạn HTTP/3 dùng QUIC trên UDP, thường ở port 443. Do đó, khi chẩn đoán một dịch vụ, cần xác định cả giao thức vận chuyển và port, không chỉ nhìn con số port.

Sau khi kết nối đến một IP và port, các giao thức ứng dụng như HTTP có thể dùng thêm thông tin tên miền để chọn website hoặc dịch vụ phù hợp. Một máy chủ có thể lưu trữ nhiều website trên cùng địa chỉ IP và port; HTTP Host header hoặc TLS SNI giúp máy chủ chọn đúng cấu hình. Những thông tin này thuộc lớp ứng dụng và không thay thế địa chỉ IP/port của kết nối.

## 6. Đọc thông tin địa chỉ và port trong thực tế

### Xem địa chỉ IP của máy

Trên Windows:

~~~powershell
ipconfig
~~~

Trên Linux:

~~~bash
ip addr
ip route
~~~

Lệnh xem giao diện cho biết địa chỉ đang gắn với từng giao diện. Bảng định tuyến giúp xác định đường đi dự kiến đến mạng đích. Nếu máy có nhiều giao diện, hãy kiểm tra đúng giao diện đang dùng (Wi-Fi, Ethernet, VPN hoặc giao diện ảo).

### Xem cổng đang lắng nghe

Trên Windows:

~~~powershell
netstat -ano
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
~~~

Trên Linux:

~~~bash
ss -lntup
~~~

Các lệnh này giúp kiểm tra socket đang lắng nghe và, tùy quyền truy cập, tiến trình sở hữu socket. Khi đọc kết quả, chú ý địa chỉ bind:

- 127.0.0.1:8080 thường chỉ nhận kết nối loopback IPv4.
- 0.0.0.0:8080 thường nhận kết nối đến mọi giao diện IPv4 cục bộ.
- [::1]:8080 chỉ nhận loopback IPv6.
- [::]:8080 là wildcard IPv6; việc nó đồng thời nhận IPv4 hay không phụ thuộc cấu hình và hệ điều hành.

Một dịch vụ có thể đang chạy nhưng chỉ bind vào loopback, khiến máy khác không truy cập được. Đây là nguyên nhân thường gặp khi ứng dụng hoạt động trên máy phát triển nhưng không truy cập được từ thiết bị khác trong LAN.

### Kiểm tra khả năng kết nối đến port

Trên Windows có thể kiểm tra TCP port bằng:

~~~powershell
Test-NetConnection example.com -Port 443
~~~

Trên Linux hoặc macOS, nếu có netcat:

~~~bash
nc -vz example.com 443
~~~

Các lệnh trên kiểm tra khả năng thiết lập kết nối TCP đến đích. Chúng không xác nhận toàn bộ chức năng của ứng dụng và cũng không kiểm tra UDP theo cùng cách. Ping dùng ICMP; ping thành công không chứng minh TCP port của dịch vụ đang mở, và ping thất bại cũng không nhất thiết có nghĩa dịch vụ TCP không thể truy cập.

### Lọc gói tin bằng Wireshark hoặc tcpdump

Trong Wireshark, có thể dùng các display filter sau:

~~~text
ip.addr == 192.0.2.10
tcp.port == 443
udp.port == 53
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Với tcpdump trên Linux, ví dụ:

~~~bash
sudo tcpdump -nn 'tcp port 443'
sudo tcpdump -nn 'udp port 53'
~~~

Tùy chọn -nn yêu cầu hiển thị địa chỉ và port dưới dạng số, tránh việc phân giải tên làm kết quả khó đối chiếu. Khi xem một gói, hãy xác định giao thức, IP nguồn, port nguồn, IP đích và port đích. Với TCP, quan sát thêm cờ SYN, ACK, FIN hoặc RST để hiểu trạng thái kết nối. Với UDP, đừng chờ một handshake TCP; hãy kiểm tra datagram có đến đúng socket và ứng dụng có gửi phản hồi ở tầng ứng dụng hay không.

## 7. Quy trình chẩn đoán khi không truy cập được dịch vụ

Giả sử client không truy cập được dịch vụ HTTPS trên server. Có thể kiểm tra theo thứ tự:

1. **Xác định đúng đích:** kiểm tra tên miền phân giải thành IP nào; xác nhận ứng dụng đang dùng TCP hay UDP và port nào.
2. **Kiểm tra đường mạng:** xem địa chỉ IP của client, subnet và route đến đích. Nếu có VPN hoặc nhiều giao diện, kiểm tra tuyến được chọn.
3. **Kiểm tra server có lắng nghe:** xác nhận tiến trình server đang bind vào đúng port và đúng giao diện. Nếu chỉ bind loopback, client từ máy khác sẽ không đến được.
4. **Kiểm tra chính sách mạng:** xem firewall trên máy, firewall mạng, security group, NAT hoặc port forwarding có cho phép lưu lượng hay không.
5. **Quan sát hai phía:** capture gói ở client và server nếu có thể. Nếu client gửi SYN nhưng server không thấy, hãy kiểm tra đường đi hoặc thiết bị trung gian. Nếu server nhận SYN và trả SYN-ACK nhưng client không nhận được, hãy kiểm tra đường về và trạng thái NAT/firewall. Nếu có RST, có thể không có socket TCP phù hợp đang lắng nghe hoặc kết nối bị từ chối.
6. **Kiểm tra tầng ứng dụng:** nếu TCP đã thiết lập thành công, xem log và phản hồi HTTP/TLS hoặc giao thức ứng dụng. Kết nối mạng thành công chưa bảo đảm yêu cầu nghiệp vụ thành công.

Với UDP, quy trình quan sát khác một chút: không có handshake và không có ACK ở tầng UDP. Nếu thấy datagram rời client nhưng không thấy ở server, kiểm tra route, ACL, NAT và firewall. Nếu server nhận datagram nhưng không phản hồi, kiểm tra port/socket, định dạng thông điệp và logic ứng dụng. Nếu server có gửi phản hồi nhưng client không nhận được, kiểm tra đường về và ánh xạ NAT.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| IP xác định chính xác tiến trình cần nhận dữ liệu. | IP đưa gói đến giao diện mạng; port và socket giúp phân phối đến ứng dụng. |
| TCP 443 và UDP 443 là cùng một cổng. | Port luôn gắn với giao thức vận chuyển; TCP và UDP có không gian socket riêng. |
| Một server chỉ có thể phục vụ một client trên một port. | Nhiều kết nối TCP có thể dùng chung IP/port đích nhưng khác endpoint phía client. |
| Port 443 luôn có nghĩa là HTTPS. | Đây là quy ước phổ biến; cần xác minh giao thức thực tế và cấu hình dịch vụ. |
| Ping được thì port dịch vụ chắc chắn mở. | Ping kiểm tra ICMP; nó không xác nhận socket TCP/UDP của ứng dụng. |
| 0.0.0.0 là IP để client kết nối đến server. | Đây thường là địa chỉ wildcard khi server bind trên các giao diện IPv4 cục bộ. |
| UDP connect() tạo kết nối tin cậy. | UDP connect() chỉ đặt peer mặc định ở API socket; UDP vẫn không có handshake hay bảo đảm giao hàng. |

## 9. Ghi nhớ

- **IP** trả lời câu hỏi gói tin cần được định tuyến đến giao diện mạng nào.
- **Port** trả lời câu hỏi dữ liệu thuộc về socket nào trên máy đích.
- **Giao thức vận chuyển** là một phần của định danh: TCP port 443 khác UDP port 443.
- **Socket endpoint** thường được mô tả bằng giao thức, IP và port. Một luồng mạng thường được phân biệt bằng 5-tuple gồm giao thức, IP nguồn, port nguồn, IP đích và port đích.
- Server thường lắng nghe trên port đã biết; client thường dùng ephemeral port do hệ điều hành cấp.
- NAT có thể thay đổi IP và port trên đường đi; firewall và route vẫn quyết định lưu lượng có đến được dịch vụ hay không.
- Khi chẩn đoán, hãy xác minh IP, giao thức, port, địa chỉ bind, đường đi và trạng thái socket trước khi kết luận lỗi nằm ở ứng dụng.

### Tự kiểm tra

1. Một server có địa chỉ 192.168.1.10 và lắng nghe TCP port 8080. Vì sao một client trong cùng mạng vẫn có thể không truy cập được dịch vụ?
2. Hai client khác nhau cùng kết nối đến 198.51.100.20:443. Những trường nào trong 5-tuple giúp hệ điều hành phân biệt hai kết nối?
3. Một ứng dụng bind vào 127.0.0.1:3000. Thiết bị khác trong LAN có thể truy cập ứng dụng qua địa chỉ Wi-Fi của máy đó không? Giải thích.
4. Vì sao kiểm tra TCP port 443 thành công không chứng minh một ứng dụng UDP trên port 443 cũng hoạt động?
5. Khi capture ở phía server sau NAT, vì sao IP và port nguồn có thể khác thông tin mà client nhìn thấy ở máy mình?
