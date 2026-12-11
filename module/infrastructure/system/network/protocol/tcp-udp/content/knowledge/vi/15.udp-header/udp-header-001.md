# Cấu trúc UDP datagram và phần đầu 8 byte

UDP (User Datagram Protocol) là giao thức vận chuyển không hướng kết nối, gửi dữ liệu theo từng **datagram** độc lập. Mỗi UDP datagram có một phần đầu cố định dài **8 byte**, theo sau là dữ liệu ứng dụng. Phần đầu gồm bốn trường 16 bit: **Source Port**, **Destination Port**, **Length** và **Checksum**.

Các trường này giúp hệ điều hành chuyển datagram đến đúng socket, xác định kích thước datagram và kiểm tra lỗi dữ liệu. UDP không có sequence number, acknowledgment number, receive window hay cơ chế truyền lại tích hợp như TCP. Vì vậy, hiểu cấu trúc 8 byte giúp đọc packet capture, phân biệt lỗi checksum với mất gói và xác định đúng giới hạn kích thước datagram.

## 1. Vị trí và kích thước phần đầu UDP

UDP header có đúng 8 byte, chia thành bốn trường liên tiếp. Mỗi trường dài 16 bit (2 byte). Các giá trị số được truyền theo **network byte order** (big-endian), tức byte có trọng số cao được đặt trước.

```text
  0               15 16              31
 +------------------+------------------+
 |    Source Port   | Destination Port |
 |     (16 bit)     |     (16 bit)      |
 +------------------+------------------+
 |       Length     |     Checksum     |
 |     (16 bit)     |     (16 bit)      |
 +------------------+------------------+
 |                                      |
 |          Application Data            |
 |             (variable)               |
 +--------------------------------------+

       UDP header = 8 bytes
       UDP datagram = header + application data
```

| Trường | Độ dài | Chức năng |
|---|---:|---|
| Source Port | 16 bit | Cổng nguồn của ứng dụng gửi; có thể bằng 0 nếu không sử dụng |
| Destination Port | 16 bit | Cổng đích để hệ điều hành phân phối datagram đến socket phù hợp |
| Length | 16 bit | Tổng độ dài UDP header và UDP payload, tính bằng byte |
| Checksum | 16 bit | Phát hiện lỗi trên pseudo-header, UDP header và dữ liệu |

Phần đầu UDP không chứa địa chỉ IP. Địa chỉ nguồn và đích nằm trong IP header bên ngoài UDP. Khi phân tích một datagram, cần kết hợp IP header với UDP header để biết đầy đủ hai đầu giao tiếp.

## 2. Source Port và Destination Port

Hai trường port xác định điểm gửi và điểm nhận ở tầng vận chuyển:

- **Source Port** là cổng phía gửi datagram. Ứng dụng thường dùng cổng này để receiver biết nơi gửi phản hồi. Trường có thể bằng 0 nếu ứng dụng không dùng cổng nguồn.
- **Destination Port** là cổng phía nhận. Hệ điều hành dùng nó cùng địa chỉ IP và giao thức UDP để tìm socket phù hợp.

Mỗi trường có 16 bit nên biểu diễn giá trị từ 0 đến 65535. Cổng không tự xác định dịch vụ trên toàn mạng; ý nghĩa của nó phụ thuộc địa chỉ IP, giao thức vận chuyển và cấu hình dịch vụ. UDP/53 và TCP/53 là hai endpoint vận chuyển khác nhau dù cùng dùng số cổng 53.

Ví dụ, một máy khách gửi truy vấn DNS đến máy chủ DNS:

```text
IP nguồn:          192.0.2.25
UDP Source Port:   53014
IP đích:           198.51.100.53
UDP Destination:   53
```

Máy chủ có thể gửi phản hồi theo chiều ngược lại, với UDP Source Port là 53 và UDP Destination Port là 53014. Cổng nguồn của máy khách thường là cổng tạm thời do hệ điều hành cấp; cổng đích 53 là cổng dịch vụ DNS phổ biến.

Một socket UDP có thể được bind vào cổng để nhận datagram. Trên hệ thống kiểu POSIX, ứng dụng thường tạo socket SOCK_DGRAM, gọi bind() nếu cần nhận tại một cổng cụ thể, rồi dùng sendto() và recvfrom() để gửi/nhận datagram cùng địa chỉ peer. UDP không cần listen() hoặc bắt tay ba bước như TCP.

## 3. Length: tổng độ dài UDP datagram

Trường **Length** là số nguyên 16 bit cho biết tổng số byte của UDP header cộng với UDP payload. Nó bao gồm chính 8 byte header, không chỉ tính phần dữ liệu ứng dụng.

```text
UDP Length = 8 + UDP payload length
```

Một số ví dụ:

| Dữ liệu ứng dụng | UDP header | UDP Length |
|---:|---:|---:|
| 0 byte | 8 byte | 8 byte |
| 12 byte | 8 byte | 20 byte |
| 512 byte | 8 byte | 520 byte |
| 1400 byte | 8 byte | 1408 byte |

UDP cho phép datagram có payload rỗng; khi đó Length vẫn bằng 8. Giá trị Length nhỏ hơn 8 là không hợp lệ vì không đủ chứa phần đầu UDP. Receiver dùng Length để biết ranh giới của UDP datagram trong IP payload và xác định phần dữ liệu thuộc về UDP.

Vì trường Length dài 16 bit, giá trị thông thường có thể biểu diễn tối đa 65535 byte. Đây là giới hạn của trường UDP Length, không có nghĩa mọi datagram có kích thước đó đều đi qua được một đường truyền thực tế. MTU của liên kết, kích thước IP packet, fragmentation và giới hạn của socket/API đều ảnh hưởng đến kích thước datagram có thể truyền.

Trong IPv6 jumbogram, UDP Length bằng 0 được dùng theo quy tắc đặc biệt của Jumbo Payload option; chiều dài thực được lấy từ thông tin payload IPv6 mở rộng. Đây là trường hợp đặc biệt, không phải cách biểu diễn một datagram UDP rỗng thông thường. Với datagram IPv6 thông thường, UDP Length phải mô tả độ dài header và dữ liệu như bình thường.

## 4. Checksum: phát hiện lỗi, không sửa lỗi

Trường **Checksum** là giá trị 16 bit dùng để kiểm tra tính toàn vẹn của UDP datagram. Checksum được tính trên ba phần:

1. **IP pseudo-header:** một số trường từ IP header như địa chỉ nguồn, địa chỉ đích, giao thức/Next Header và chiều dài UDP. Pseudo-header không được truyền như một phần của UDP header; nó chỉ tham gia phép tính checksum.
2. **UDP header:** bốn trường UDP, trong đó trường Checksum được đặt bằng 0 trong lúc tính.
3. **UDP payload:** toàn bộ dữ liệu ứng dụng. Nếu số byte lẻ, phép tính checksum thêm một byte 0 đệm ở cuối để đủ cặp 16 bit; byte đệm này không được tính vào UDP Length và không được giao cho ứng dụng.

Checksum sử dụng phép cộng bù một (one's-complement sum) trên các từ 16 bit, sau đó lấy bù một kết quả. Receiver tính lại checksum trên dữ liệu nhận được và so sánh với giá trị trong header. Nếu kiểm tra thất bại, datagram bị xem là hỏng và thường bị loại bỏ; UDP không yêu cầu sender truyền lại.

### Vì sao checksum dùng pseudo-header?

Nếu chỉ kiểm tra UDP header và payload, một số lỗi liên quan đến địa chỉ IP hoặc giao thức bao ngoài có thể không được phát hiện. Pseudo-header đưa địa chỉ IP nguồn/đích và thông tin giao thức vào phép tính, giúp checksum ràng buộc datagram với đúng endpoint IP và UDP.

Với IPv4, pseudo-header chứa địa chỉ IPv4 nguồn, địa chỉ IPv4 đích, một byte zero, trường Protocol (giá trị 17 cho UDP) và UDP Length. Với IPv6, pseudo-header chứa địa chỉ IPv6 nguồn/đích, độ dài upper-layer packet và Next Header (giá trị 17 cho UDP). Cấu trúc chi tiết của pseudo-header khác nhau giữa hai phiên bản IP.

### Khác biệt checksum giữa IPv4 và IPv6

| Trường hợp | Quy tắc checksum UDP |
|---|---|
| IPv4 | Có thể dùng giá trị 0 để biểu thị không tính checksum; tuy nhiên, dùng checksum thường được khuyến nghị để phát hiện lỗi |
| IPv6 thông thường | Checksum UDP là bắt buộc; giá trị 0 không được dùng để biểu thị bỏ qua checksum |
| IPv6 jumbogram | Vẫn dùng checksum theo quy tắc IPv6; UDP Length bằng 0 là cách biểu diễn độ dài đặc biệt, không phải tắt checksum |

Trong IPv4, nếu checksum thực tế được tính ra giá trị 0, nó được biểu diễn trên dây bằng toàn bit 1 (0xFFFF) để không nhầm với dấu hiệu checksum bị bỏ qua. IPv6 có một số ngoại lệ hẹp được quy định cho các cơ chế đường hầm cụ thể; không nên suy rộng ngoại lệ đó thành quyền bỏ checksum cho UDP IPv6 thông thường.

Checksum chỉ phát hiện một số dạng lỗi; nó không sửa byte bị hỏng, không xác nhận datagram đã đến ứng dụng và không đảm bảo datagram không bị mất, trùng hoặc đảo thứ tự. Những chức năng đó cần được ứng dụng hoặc giao thức cấp cao hơn xử lý nếu bài toán yêu cầu.

## 5. UDP datagram giữ ranh giới thông điệp

UDP là giao thức hướng thông điệp (message-oriented). Mỗi lần gửi tạo một datagram riêng. Receiver nhận từng datagram với ranh giới của nó, khác với TCP vốn cung cấp một luồng byte liên tục.

Ví dụ ứng dụng gửi ba thông điệp:

```text
sendto("HELLO")
sendto("WORLD")
sendto("!")
```

Nếu các datagram đến nơi và buffer nhận đủ lớn, ứng dụng nhận ba lần đọc tương ứng với ba datagram, thay vì một luồng byte "HELLOWORLD!" không có ranh giới. UDP không gộp các datagram thành một luồng liên tục như TCP.

Ranh giới datagram có một hệ quả quan trọng: nếu buffer nhận của ứng dụng nhỏ hơn datagram, phần dữ liệu còn lại có thể bị cắt bỏ tùy API; UDP không cung cấp cơ chế đọc tiếp phần còn lại của cùng datagram ở lần gọi tiếp theo. Ứng dụng cần cấp buffer phù hợp hoặc thiết kế kích thước thông điệp hợp lý.

UDP cũng không tự bảo đảm thứ tự. Nếu ứng dụng gửi datagram A rồi B, receiver có thể nhận B trước A, nhận trùng hoặc không nhận một trong hai. UDP không có sequence number và ACK tích hợp để sắp xếp hoặc phục hồi. Nếu thứ tự và độ tin cậy quan trọng, ứng dụng cần thêm số thứ tự, xác nhận, timeout và truyền lại hoặc dùng một giao thức cấp cao hơn.

## 6. UDP header nhỏ không có nghĩa datagram luôn nhỏ

UDP header chỉ dài 8 byte, nhưng payload ứng dụng có thể lớn. Tuy nhiên, kích thước datagram phải tính cả IP header và chịu giới hạn MTU trên đường truyền.

Ví dụ với Ethernet có IP MTU 1500 byte, giả sử không có IP option hay extension header:

| Trường hợp | Phép tính | UDP payload tối đa thường dùng để tránh IP fragmentation |
|---|---|---:|
| IPv4 | 1500 − 20 byte IPv4 header − 8 byte UDP header | 1472 byte |
| IPv6 | 1500 − 40 byte IPv6 header − 8 byte UDP header | 1452 byte |

Đây là ví dụ theo MTU 1500 và header cơ bản. IP options, IPv6 extension headers, tunnel/VPN, encapsulation hoặc Path MTU nhỏ hơn sẽ làm payload khả dụng giảm. Nếu ứng dụng cần tránh fragmentation, nên xác định Path MTU và giữ UDP datagram phù hợp với đường đi.

### IP fragmentation không phải UDP fragmentation

UDP không chia datagram thành nhiều phần ở tầng vận chuyển. Nếu UDP datagram tạo ra IP packet lớn hơn MTU:

- IPv4 có thể phân mảnh packet tại nguồn hoặc router nếu packet cho phép fragmentation. Máy đích IP tái lắp các fragment trước khi giao UDP datagram lên tầng vận chuyển.
- IPv6 router không phân mảnh packet trên đường đi. Nguồn cần điều chỉnh kích thước packet hoặc tự tạo fragment bằng Fragment Extension Header khi thích hợp; router có thể gửi ICMPv6 Packet Too Big.

Nếu một fragment bị mất, IP không thể tái lắp datagram ban đầu; toàn bộ UDP datagram không được giao đầy đủ cho ứng dụng. UDP không tự yêu cầu truyền lại fragment hoặc datagram. Vì vậy, datagram lớn có thể làm tăng rủi ro mất toàn bộ thông điệp khi một phần bị thất lạc.

## 7. Ví dụ đọc một UDP header

Giả sử Wireshark giải mã một datagram như sau:

```text
Source Port:      53014
Destination Port: 53
Length:           20
Checksum:         0xA1B2
Data:             12 bytes
```

Có thể diễn giải:

1. Ứng dụng gửi từ UDP port 53014 đến UDP port 53.
2. Tổng độ dài UDP datagram là 20 byte.
3. Header chiếm 8 byte, nên payload có 12 byte.
4. Checksum hiển thị là giá trị dùng để kiểm tra pseudo-header, UDP header và payload; cần biết phiên bản IP và trạng thái checksum offload trước khi kết luận hợp lệ hay không.

Nếu Length là 8, datagram không có payload ứng dụng. Nếu Length nhỏ hơn 8, packet không hợp lệ theo cấu trúc UDP. Nếu Wireshark báo checksum sai trên máy gửi, chưa chắc packet trên dây bị hỏng: checksum offload có thể khiến capture ở host nhìn thấy checksum chưa được NIC tính xong. Cần xác nhận ở điểm bắt gói độc lập hoặc phía nhận.

## 8. Đọc UDP datagram trong Wireshark và tcpdump

Trong Wireshark, mở phần User Datagram Protocol trong Packet Details để xem Source Port, Destination Port, Length và Checksum. Các display filter hữu ích:

| Display filter | Mục đích |
|---|---|
| udp | Hiển thị lưu lượng UDP |
| udp.srcport == 53014 | Lọc datagram có cổng nguồn 53014 |
| udp.dstport == 53 | Lọc datagram có cổng đích 53 |
| udp.port == 53 | Lọc datagram có cổng nguồn hoặc cổng đích 53 |
| udp.length == 20 | Tìm UDP datagram có tổng Length bằng 20 byte |
| udp.checksum_bad | Tìm packet được Wireshark nhận diện checksum UDP không hợp lệ |
| ip.flags.mf == 1 || ip.frag_offset > 0 | Tìm IPv4 fragment |
| ipv6 | Lọc IPv6 rồi kiểm tra chuỗi extension header trong Packet Details để tìm Fragment Header |

Tên field hoặc khả năng lọc có thể thay đổi theo phiên bản Wireshark. Có thể dùng bộ lọc gợi ý và Packet Details để xác nhận trường đang có trong bản cài đặt.

Trên Linux, dùng tcpdump để bắt datagram:

```bash
sudo tcpdump -nn -i any 'udp and host 198.51.100.53 and port 53'
```

Để lưu packet capture cho Wireshark:

```bash
sudo tcpdump -nn -i any -s 0 -w udp-dns.pcap 'udp port 53'
```

Tùy chọn -nn giữ địa chỉ và cổng ở dạng số; -s 0 yêu cầu chụp toàn bộ packet; -w ghi capture vào file. Khi điều tra checksum hoặc fragmentation, cần biết capture được thực hiện ở máy gửi, máy nhận hay thiết bị trung gian.

## 9. Cách ứng dụng sử dụng UDP socket

Trên hệ thống kiểu POSIX, ứng dụng thường tạo UDP socket như sau:

```c
int fd = socket(AF_INET, SOCK_DGRAM, 0);
```

Máy chủ có thể bind socket vào địa chỉ và cổng nhận:

```c
bind(fd, (struct sockaddr *)&local_addr, sizeof(local_addr));
```

Ứng dụng gửi datagram kèm địa chỉ đích bằng sendto() và nhận datagram cùng địa chỉ nguồn bằng recvfrom(). Mỗi lần sendto() tạo một thông điệp datagram riêng; một lần nhận thường lấy một datagram, có thể bị cắt nếu buffer quá nhỏ.

Một UDP socket cũng có thể gọi connect() để gắn peer mặc định ở cấp API hệ điều hành. Với UDP, thao tác này không thực hiện three-way handshake và không chứng minh peer đang hoạt động. Nó thường giúp ứng dụng dùng send()/recv() mà không phải truyền địa chỉ đích/nguồn ở từng lời gọi, đồng thời hệ điều hành có thể lọc datagram theo peer đã gắn.

## 10. Những điều UDP header không cung cấp

So với TCP header, UDP header ngắn và đơn giản. Nó không có các trường sau:

| Cơ chế không có trong UDP header | Hệ quả |
|---|---|
| Sequence Number | UDP không sắp xếp datagram theo thứ tự gửi |
| Acknowledgment Number | UDP không xác nhận datagram đã đến nơi |
| Receive Window | UDP không có flow control tích hợp để bảo vệ buffer receiver |
| Congestion Window | UDP không có congestion control tích hợp |
| SYN/FIN/RST flags | UDP không có handshake hoặc trình tự đóng kết nối TCP |
| Retransmission state | UDP không tự truyền lại datagram bị mất |

Điều này không có nghĩa ứng dụng UDP không thể xây dựng độ tin cậy hoặc kiểm soát tốc độ. Ứng dụng có thể thêm sequence number, ACK, retransmission, rate control, congestion control, mã hóa và xác thực ở tầng cao hơn. Các giao thức như QUIC chạy trên UDP nhưng tự triển khai nhiều chức năng vận chuyển. Vì vậy, không nên đồng nhất UDP thuần với mọi giao thức sử dụng UDP làm lớp nền.

## 11. Những hiểu lầm cần tránh

**“UDP header chỉ có 8 byte nên toàn bộ UDP packet luôn dài 8 byte.”** Không đúng. 8 byte chỉ là phần đầu; payload ứng dụng có độ dài thay đổi.

**“Length chỉ tính dữ liệu ứng dụng.”** Không đúng. UDP Length bao gồm cả 8 byte header và payload.

**“Checksum UDP sửa được dữ liệu bị lỗi.”** Không đúng. Checksum chỉ phát hiện lỗi; datagram lỗi thường bị loại bỏ và UDP không tự truyền lại.

**“Checksum bằng 0 luôn có nghĩa packet bị lỗi.”** Không đúng. Với IPv4, giá trị checksum 0 có thể biểu thị sender không tính checksum. Với IPv6 thông thường, checksum là bắt buộc.

**“Một UDP datagram lớn sẽ tự được UDP chia nhỏ.”** Không đúng. Nếu cần fragmentation, đó là chức năng của IP; UDP không chia datagram thành các phần độc lập ở tầng vận chuyển.

**“Gọi connect() trên UDP tạo kết nối như TCP.”** Không đúng. Đây là thao tác gắn peer mặc định cho socket ở API hệ điều hành, không có handshake UDP.

## 12. Quy trình phân tích một UDP datagram

Khi kiểm tra lưu lượng UDP, hãy thực hiện theo thứ tự:

1. Xác định IP nguồn/đích và phiên bản IP bên ngoài UDP.
2. Đọc Source Port và Destination Port để biết hai endpoint ở tầng vận chuyển.
3. Kiểm tra UDP Length; trừ 8 byte để tính payload length và so sánh với độ dài IP payload.
4. Kiểm tra Checksum theo quy tắc IPv4 hoặc IPv6, đồng thời xác định capture point có bị ảnh hưởng bởi checksum offload không.
5. Nếu packet lớn, kiểm tra MTU, IPv4 fragments hoặc IPv6 Fragment Header và khả năng tái lắp ở máy đích.
6. Đối chiếu socket nhận, log ứng dụng và phản hồi ở tầng ứng dụng; UDP không có ACK tích hợp để chứng minh datagram đã được xử lý.
7. Nếu cần độ tin cậy hoặc thứ tự, kiểm tra giao thức ứng dụng có sequence number, ACK, timeout và cơ chế phục hồi riêng hay không.

UDP datagram có cấu trúc đơn giản: hai cổng để định tuyến đến socket, Length để xác định ranh giới và Checksum để phát hiện lỗi. Phần đầu 8 byte không cung cấp độ tin cậy, thứ tự hay điều khiển luồng. Khi đọc packet capture, hãy kết hợp bốn trường này với IP header, MTU và hành vi của ứng dụng để xác định datagram được gửi đến đâu, dài bao nhiêu và có thể được xử lý như thế nào ở đầu nhận.
