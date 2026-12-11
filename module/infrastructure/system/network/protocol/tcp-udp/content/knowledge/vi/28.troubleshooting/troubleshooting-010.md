# Kết nối treo do PMTU black hole

Mạng có thể truyền được những packet nhỏ nhưng lại âm thầm làm mất các packet lớn. Một biểu hiện thường gặp là TCP handshake thành công, request ngắn đi qua, nhưng khi ứng dụng bắt đầu tải nội dung lớn hoặc trao đổi TLS thì kết nối chậm bất thường rồi treo. Một nguyên nhân có thể là **Path MTU Discovery (PMTUD) bị hỏng**, tạo ra tình trạng thường gọi là **PMTU black hole**.

PMTU (Path Maximum Transmission Unit) là kích thước packet IP lớn nhất có thể đi qua toàn bộ đường truyền mà không cần phân mảnh ở một chặng. Khi router gặp packet vượt MTU của link kế tiếp, nó cần báo cho nguồn biết giới hạn này. Nếu thông báo ICMP cần thiết bị firewall hoặc thiết bị trung gian chặn, sender không biết phải giảm kích thước packet. Packet lớn tiếp tục bị drop, còn packet nhỏ vẫn đi qua, khiến ứng dụng có vẻ như chỉ treo ở một số thao tác.

Bài học này giải thích PMTU, PMTUD cho IPv4/IPv6, mối quan hệ giữa MTU và TCP MSS, dấu hiệu của black hole, cách kiểm tra bằng ping có giới hạn kích thước, tracepath và packet capture, cùng các phương án khắc phục từ việc cho phép ICMP đến điều chỉnh MTU hoặc MSS có kiểm soát.

## 1. MTU và Path MTU

**MTU (Maximum Transmission Unit)** là kích thước payload tối đa của một giao thức lớp mạng mà một interface hoặc link có thể mang trong một packet mà không cần phân mảnh tại chính link đó. Với Ethernet thông thường, MTU IP phổ biến là 1500 byte. Con số này không bao gồm Ethernet header và frame check sequence.

**Path MTU (PMTU)** là MTU nhỏ nhất trong các link trên đường đi từ nguồn đến đích. Ví dụ:

~~~text
Host A            Router 1          VPN / Router 2        Host B
  |                  |                    |                  |
  | MTU 1500         | MTU 1500           | Tunnel MTU 1400  |
  +----------------->+------------------->+----------------->|
  |                                       |                  |
  |          PMTU của đường đi = 1400     |                  |
~~~

Trong ví dụ, các interface đầu cuối có thể hỗ trợ MTU 1500, nhưng tunnel chỉ mang được packet IP 1400 byte. Vì vậy PMTU của đường đi là 1400 byte. Một packet IP lớn hơn mức này không thể đi qua tunnel nguyên vẹn nếu không có cơ chế phân mảnh phù hợp.

PMTU có thể khác theo:

- Hướng đi: route từ A đến B có thể khác route từ B đến A.
- Loại traffic: policy routing, ECMP hoặc tunnel có thể chọn đường khác.
- Thời điểm: route hoặc encapsulation có thể thay đổi khi failover.
- Network namespace, VPN, overlay và đường truyền di động.

Đừng suy ra PMTU chỉ từ MTU của NIC ở hai đầu. Cần xem toàn bộ đường đi, đặc biệt các tunnel, PPPoE, VPN, overlay và liên kết có MTU thấp hơn.

## 2. Vì sao PMTUD tồn tại?

Nếu sender luôn gửi packet nhỏ hơn mọi MTU có thể gặp, nó có thể truyền được nhưng lãng phí header và tăng packet rate. Nếu sender gửi packet quá lớn, router có thể không chuyển tiếp được. PMTUD giúp nguồn tìm kích thước packet phù hợp với đường đi.

Quy trình khái quát:

1. Sender gửi packet có kích thước phù hợp với MTU mà nó đang giả định.
2. Một router gặp link kế tiếp có MTU nhỏ hơn packet.
3. Router không thể chuyển tiếp packet theo chính sách phân mảnh đang áp dụng.
4. Router gửi thông báo ICMP cho nguồn, nêu rằng packet quá lớn và cung cấp MTU kế tiếp nếu có thể.
5. Sender giảm kích thước packet và thử lại.
6. Các packet sau được tạo phù hợp hơn với PMTU.

PMTUD cần thông báo lỗi từ mạng quay về được sender. Nếu packet dữ liệu bị drop nhưng thông báo ICMP bị chặn, sender có thể tiếp tục dùng kích thước không phù hợp.

## 3. PMTUD trong IPv4

IPv4 có cờ **Don't Fragment (DF)**. Khi DF được đặt, router không được phân mảnh packet đó. Nếu packet lớn hơn MTU của link kế tiếp, router bỏ packet và thường gửi ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4) về nguồn.

Thông báo ICMP này có thể chứa MTU của next-hop link, giúp sender giảm kích thước packet. Đây là cơ chế truyền thống của IPv4 PMTUD, được mô tả trong RFC 1191.

~~~text
Sender                 Router có MTU nhỏ hơn          Receiver
  |                            |                         |
  |---- IPv4 packet, DF=1 ---->|                         |
  |       quá lớn              |                         |
  |                            X  không forward          |
  |<--- ICMP Type 3 Code 4 ----|                         |
  |     Fragmentation Needed                            |
  |                            |                         |
  |---- packet nhỏ hơn ------->|------------------------>|
~~~

Nếu DF không được đặt, IPv4 router có thể phân mảnh packet theo các quy tắc IPv4, trừ khi thiết bị hoặc chính sách mạng không cho phép. Tuy nhiên, phân mảnh làm tăng chi phí xử lý và một fragment bị mất có thể khiến toàn bộ datagram IP không thể tái lắp ghép.

Nhiều hệ điều hành và giao thức hiện đại dùng DF để phát hiện PMTU thay vì dựa vào phân mảnh trên router. Do đó, chặn ICMP Fragmentation Needed có thể gây ra black hole.

## 4. PMTUD trong IPv6

IPv6 xử lý khác IPv4: router trung gian **không phân mảnh packet IPv6**. Nếu packet quá lớn so với MTU của link kế tiếp, router bỏ packet và gửi ICMPv6 Packet Too Big (Type 2) về nguồn. Nguồn giảm kích thước packet hoặc tự phân mảnh nếu giao thức và trường hợp sử dụng cho phép.

~~~text
IPv6 source             Router có MTU nhỏ             Destination
    |                          |                            |
    |---- IPv6 packet -------->|                            |
    |       quá lớn            |                            |
    |                          X  drop                      |
    |<--- ICMPv6 Packet Too Big (Type 2) -------------------|
    |                                                       |
    |---- packet phù hợp PMTU ----------------------------->|
~~~

IPv6 yêu cầu link có MTU tối thiểu 1280 byte. Nếu link bên dưới không thể mang packet 1280 byte nguyên vẹn, lớp liên kết hoặc cơ chế thích hợp phải xử lý phần giới hạn đó. Cơ chế PMTUD IPv6 được mô tả trong RFC 8201.

Vì router IPv6 không phân mảnh packet, ICMPv6 Packet Too Big rất quan trọng. Firewall chặn thông báo này có thể làm hỏng kết nối IPv6 theo cách khó nhận ra: handshake nhỏ vẫn thành công, nhưng packet dữ liệu lớn bị drop.

## 5. PMTU black hole là gì?

PMTU black hole xảy ra khi packet lớn hơn PMTU bị drop trên đường đi và nguồn không nhận được thông tin cần thiết để giảm kích thước packet. Nguồn tiếp tục gửi packet quá lớn; packet tiếp tục biến mất tại cùng một điểm hoặc chặng tương tự.

Một tình huống điển hình:

1. TCP handshake hoàn tất vì SYN, SYN-ACK và ACK tương đối nhỏ.
2. Ứng dụng gửi request nhỏ và nhận được phản hồi.
3. Ứng dụng bắt đầu truyền dữ liệu lớn hoặc TLS record lớn hơn.
4. TCP tạo segment có kích thước IP vượt PMTU.
5. Router/tunnel drop packet vì không thể chuyển tiếp hoặc phân mảnh theo yêu cầu.
6. ICMP báo packet quá lớn bị firewall hoặc thiết bị trung gian chặn.
7. Sender retransmit dữ liệu nhưng vẫn dùng kích thước không phù hợp.
8. Throughput giảm mạnh, request timeout hoặc kết nối có vẻ bị treo.

~~~text
Ứng dụng          TCP sender        Router / Tunnel        TCP receiver
    |                  |                   |                     |
    |--- dữ liệu lớn ->|                   |                     |
    |                  |--- packet lớn --->|                     |
    |                  |                   X drop vì MTU          |
    |                  |                   |                     |
    |                  |<-- ICMP cần thiết bị chặn                |
    |                  |                   |                     |
    |                  |--- retransmit --->X                     |
    |                  |                   X                     |
    |                  |                   |                     |
    |<------ timeout / ứng dụng chờ ------------------------------|
~~~

Đây là một dạng lỗi “packet lớn biến mất im lặng”. Ứng dụng thường chỉ thấy timeout hoặc thiếu tiến triển, không thấy thông báo trực tiếp rằng MTU trên đường đi quá nhỏ.

## 6. Dấu hiệu nhận biết

Các dấu hiệu sau làm tăng nghi ngờ PMTU black hole:

- TCP three-way handshake thành công nhưng truyền dữ liệu lớn bị treo.
- Request nhỏ thành công, response lớn bị chậm hoặc không hoàn tất.
- TLS handshake hoặc trao đổi chứng chỉ có thể bắt đầu được nhưng dừng khi cần truyền record lớn; hành vi cụ thể tùy kích thước và phân mảnh dữ liệu.
- Packet TCP có kích thước lớn liên tục retransmit nhưng không thấy ACK tương ứng.
- Packet capture ở sender thấy packet lớn rời host, nhưng capture ở receiver không thấy packet đó.
- ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big không xuất hiện ở sender dù có chặng MTU thấp.
- Vấn đề chỉ xảy ra qua VPN, tunnel, overlay, PPPoE hoặc một tuyến mạng cụ thể.
- Giảm MSS hoặc kích thước payload làm kết nối hoạt động trở lại.

Không dấu hiệu nào ở trên tự nó xác nhận PMTU black hole. Retransmission cũng có thể do congestion, packet loss, firewall, lỗi NIC hoặc receiver không đọc dữ liệu. Cần kiểm tra kích thước packet, PMTU và thông báo ICMP ở nhiều điểm.

### Phân biệt với Zero Window

| Dấu hiệu | PMTU black hole | TCP Zero Window |
|---|---|---|
| Nguyên nhân gần | Packet vượt PMTU bị drop, ICMP cần thiết bị chặn | Receiver hết chỗ trong receive buffer |
| Tín hiệu trong capture | Packet lớn retransmit hoặc mất trên một chặng; có thể thiếu ICMP PTB | Receiver quảng bá Window=0 |
| Receiver có thể vẫn đọc bình thường? | Có | Thường đang đọc chậm hoặc chưa giải phóng buffer |
| Thay đổi kích thước payload | Packet nhỏ hơn PMTU có thể đi qua | Không giải quyết nguyên nhân receiver đọc chậm |
| Hướng điều tra | MTU, tunnel overhead, ICMP, MSS | Socket Recv-Q, reader, worker và backpressure |

Nếu Wireshark cho thấy Window=0, hãy điều tra flow control trước. Nếu cửa sổ vẫn mở nhưng packet lớn mất và retransmit, kiểm tra PMTU.

## 7. MTU, TCP MSS và kích thước segment

**MSS (Maximum Segment Size)** là lượng TCP payload tối đa mà một endpoint sẵn sàng nhận trong một TCP segment. MSS được quảng bá trong TCP SYN. MSS không bao gồm IP header và TCP header.

Với IPv4 không có IP options và TCP không có TCP options trong phần dữ liệu, Ethernet MTU 1500 thường tương ứng:

\[
MSS = 1500 - 20_{\text{IPv4}} - 20_{\text{TCP}} = 1460\ \text{byte}
\]

Với IPv6 base header 40 byte và TCP header cơ bản 20 byte:

\[
MSS = 1500 - 40_{\text{IPv6}} - 20_{\text{TCP}} = 1440\ \text{byte}
\]

Đây là các giá trị ví dụ cho header cơ bản. IP extension/options, TCP options và encapsulation làm thay đổi phần overhead hoặc cách segment được đóng gói trên đường đi.

MSS quảng bá trong SYN thể hiện khả năng nhận TCP payload của endpoint. Nó không tự chứng minh PMTU trên toàn tuyến. Một TCP sender còn phải tính đến PMTU và các giới hạn khác khi chọn kích thước segment thực tế.

### Vì sao MSS clamping có thể giúp?

Một firewall hoặc router có thể điều chỉnh MSS trong TCP SYN để hai đầu không tạo segment có payload quá lớn so với đường truyền phía sau. Cách này thường gọi là **MSS clamping**.

Ví dụ, tunnel làm giảm MTU khả dụng xuống 1400 byte. Với IPv4 và header cơ bản, payload TCP tối đa theo phép tính đơn giản là 1360 byte. Một thiết bị trung gian có thể hạ MSS được quảng bá xuống mức phù hợp để tránh segment vượt giới hạn tunnel.

MSS clamping là workaround hữu ích trong một số mạng, nhưng cần cấu hình đúng hai chiều và đúng giao thức. Nó không sửa mọi loại traffic IP, UDP hoặc packet không đi qua TCP handshake. Ưu tiên khôi phục PMTUD bằng cách cho phép ICMP cần thiết; dùng clamping khi topology hoặc thiết bị cũ cần giải pháp tương thích.

## 8. Tunnel, VPN và encapsulation làm giảm MTU khả dụng

Tunnel thêm header bên ngoài vào packet gốc. Những header này chiếm một phần MTU của link bên dưới.

Ví dụ khái quát:

~~~text
Packet IP gốc
  +------------------------------+
  | IP header | TCP/UDP | Data   |
  +------------------------------+

Sau encapsulation:
  +---------------------------------------------------+
  | Outer IP | Tunnel header | Inner IP | TCP/UDP |Data|
  +---------------------------------------------------+
~~~

Nếu link bên dưới có MTU 1500 byte và encapsulation thêm 80 byte overhead, MTU tối đa của packet bên trong theo phép tính đơn giản chỉ còn 1420 byte. Overhead thực tế phụ thuộc giao thức tunnel, IPv4/IPv6 outer header, encryption, authentication, padding và cấu hình.

Các môi trường thường cần chú ý:

- IPsec ESP tunnel mode.
- WireGuard hoặc VPN khác.
- GRE, VXLAN, Geneve và overlay networking.
- PPPoE.
- Cloud virtual network và container overlay.
- Đường truyền di động hoặc mạng có MTU thấp hơn Ethernet chuẩn.

Nếu lỗi chỉ xuất hiện qua tunnel, kiểm tra MTU của interface tunnel, MTU của underlay, overhead thực tế và PMTU ở cả hai chiều. Đừng đặt MTU theo một con số phổ biến mà không xác minh encapsulation đang dùng.

## 9. Kiểm tra PMTU bằng ping có giới hạn kích thước

Ping có thể giúp kiểm tra xem một packet có kích thước nhất định đi được đến đích hay không, nếu ICMP được cho phép và thiết bị trên đường xử lý đúng.

### Linux IPv4

Với ping -M do, có thể yêu cầu không phân mảnh và thử kích thước payload ICMP:

~~~bash
ping -4 -M do -s 1472 -c 3 198.51.100.20
~~~

Với IPv4 header cơ bản 20 byte và ICMP header 8 byte, payload 1472 byte tạo packet IP tổng cộng 1500 byte. Nếu packet quá lớn so với một chặng và DF được đặt, có thể nhận ICMP Fragmentation Needed hoặc thông báo lỗi tương ứng.

Địa chỉ 198.51.100.20 là địa chỉ dành cho tài liệu; thay bằng endpoint thử nghiệm.

### Windows IPv4

~~~powershell
ping -4 -f -l 1472 198.51.100.20
~~~

- -f đặt Don't Fragment cho IPv4.
- -l chọn số byte dữ liệu ICMP.

Tùy phiên bản Windows và chính sách mạng, thông báo lỗi có thể khác. Firewall cũng có thể chặn echo request hoặc ICMP lỗi, nên ping thất bại không tự chứng minh PMTU black hole.

### Tìm kích thước bằng binary search

Nếu một kích thước nhỏ đi qua nhưng kích thước lớn thất bại, có thể thử các mức trung gian để tìm ngưỡng. Thực hiện với số probe nhỏ và tốc độ thấp trên endpoint được phép kiểm tra.

1. Bắt đầu từ kích thước đã biết có thể đi qua.
2. Tăng kích thước có kiểm soát.
3. Nếu thất bại, giảm khoảng tìm kiếm.
4. Lặp đến khi xác định ngưỡng gần đúng.
5. Tính cả IP và ICMP header khi quy đổi sang packet size.

Không flood ping kích thước lớn. ICMP có thể bị rate-limit hoặc lọc; kết quả cần được đối chiếu với TCP traffic và packet capture.

### IPv6

Với IPv6, dùng công cụ ping hỗ trợ IPv6 và kích thước payload phù hợp. Cú pháp tùy hệ điều hành; ví dụ trên Linux thường là:

~~~bash
ping -6 -s 1232 -c 3 2001:db8::20
~~~

Với IPv6 base header 40 byte và ICMPv6 header 8 byte, payload 1232 byte tạo packet IPv6 1280 byte. Không dùng cờ DF IPv4 cho IPv6: router IPv6 không phân mảnh packet và PMTUD dựa vào ICMPv6 Packet Too Big.

Địa chỉ 2001:db8::/32 dành cho tài liệu; thay bằng địa chỉ thử nghiệm thực tế.

## 10. Dùng tracepath và công cụ route

Trên Linux, tracepath có thể hỗ trợ khám phá PMTU theo đường đi:

~~~bash
tracepath -n 198.51.100.20
~~~

Kết quả có thể hiển thị hop và giá trị PMTU được suy ra từ phản hồi mạng. Một số router không trả lời probe hoặc ICMP, vì vậy tracepath không phải lúc nào cũng tìm được toàn bộ đường đi.

Kết hợp với route lookup:

~~~bash
ip route get 198.51.100.20
ip -d link show
~~~

ip -d link show giúp xem chi tiết interface, bao gồm một số thông tin MTU và loại link. Kiểm tra cả interface vật lý, tunnel, bridge và veth liên quan.

Trên Windows, ping -f -l có thể kiểm tra kích thước IPv4; các công cụ trace route và packet capture có thể bổ sung góc nhìn. Không phải công cụ traceroute nào cũng phát hiện PMTU. Hãy xác nhận nó có thực hiện probe kích thước thay đổi hay chỉ dò hop bằng TTL.

## 11. Packet capture: tìm ICMP bị thiếu và segment bị drop

Capture ở sender và receiver giúp phân biệt packet chưa được gửi khỏi host với packet bị mất trên đường đi.

### Wireshark display filter

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.analysis.retransmission
tcp.len > 0
~~~

- icmp.type == 3 && icmp.code == 4: IPv4 Destination Unreachable, Fragmentation Needed.
- icmpv6.type == 2: IPv6 Packet Too Big.
- tcp.analysis.retransmission: segment TCP được Wireshark nhận diện là retransmission.
- tcp.len > 0: segment có TCP payload.

Tên field và cách decode phụ thuộc phiên bản Wireshark. Mở packet details để xác nhận loại ICMP, MTU được báo và packet gốc được trích dẫn trong ICMP error.

### tcpdump

~~~bash
sudo tcpdump -nn -s 0 -i any 'icmp or icmp6 or tcp port 443'
~~~

Capture có thể lưu ra file:

~~~bash
sudo tcpdump -nn -s 0 -i any -w pmtu-check.pcap 'icmp or icmp6 or tcp port 443'
~~~

any thuận tiện khi chưa biết interface nhưng có thể quan sát packet nhiều lần ở các interface ảo/bridge. Khi cần xác định chính xác chặng hoặc header Ethernet, capture riêng interface phù hợp.

### Đọc trace theo hai đầu

| Capture sender | Capture receiver | Khả năng |
|---|---|---|
| Có packet lớn đi ra | Không thấy packet lớn đến | Packet có thể bị drop ở một chặng trung gian; kiểm tra PMTU, firewall và route |
| Có ICMP PTB/Fragmentation Needed đến sender | Không cần packet lớn đến receiver | PMTUD đang báo giới hạn; kiểm tra sender có giảm kích thước không |
| Không thấy ICMP cần thiết ở sender | Packet lớn lặp lại rồi mất | Nghi ICMP bị lọc hoặc thiết bị trung gian không gửi thông báo |
| Packet đến receiver nhưng app không phản hồi | Packet đã qua đường truyền | Điều tra socket, firewall cục bộ và ứng dụng |
| Segment nhỏ đi qua, segment lớn retransmit | Chênh lệch phụ thuộc kích thước | Nghi PMTU black hole; cần loại trừ congestion và policy filtering |

Một packet capture ở sender chỉ cho biết packet xuất hiện tại điểm capture trên host. Capture ở receiver và các điểm trung gian mới giúp khoanh vùng chặng mất packet.

## 12. Phân biệt PMTU black hole với các lỗi khác

| Lỗi | Dấu hiệu phân biệt | Kiểm tra |
|---|---|---|
| PMTU black hole | Packet lớn mất, packet nhỏ đi qua; ICMP PTB/Fragmentation Needed không đến nguồn | MTU từng chặng, tunnel overhead, ICMP capture và thử payload size |
| Congestion | Loss/RTT tăng theo tải, nhiều flow bị ảnh hưởng, cwnd thay đổi | RTT, retransmission, ECN, queue và tải link |
| Zero Window | Receiver quảng bá Window=0 | TCP window, Recv-Q, tốc độ ứng dụng đọc |
| Firewall chặn port/protocol | SYN hoặc datagram bị chặn theo policy, không nhất thiết phụ thuộc packet size | Firewall log, rule, capture hai phía |
| Server không đọc socket | Recv-Q tăng, app read chậm; có thể dẫn đến Zero Window | Socket queue, thread dump, event loop và worker |
| DNS/TLS/application delay | Chậm trước hoặc sau giai đoạn truyền payload; packet có thể vẫn đi qua | Timing theo từng giai đoạn, TLS trace, DNS và application logs |
| NIC/driver drops | Interface counters tăng, lỗi có thể ảnh hưởng nhiều protocol | ip -s link, ethtool -S, driver và capture gần NIC |

Kích thước packet là manh mối quan trọng. Nếu mọi packet đến một port đều bị drop, vấn đề có thể là firewall hoặc route. Nếu chỉ packet vượt một ngưỡng kích thước mới mất, PMTU đáng được ưu tiên điều tra.

## 13. Khắc phục theo thứ tự ưu tiên

### Cho phép ICMP cần thiết

PMTUD cần các thông báo lỗi phù hợp quay về nguồn:

- IPv4: cho phép ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4).
- IPv6: cho phép ICMPv6 Packet Too Big (Type 2).

Không nên chặn toàn bộ ICMP/ICMPv6. Nhiều chức năng mạng dựa vào các thông báo này, bao gồm PMTUD và một số loại chẩn đoán. Firewall nên cho phép thông báo liên quan theo chính sách stateful và phạm vi phù hợp, đồng thời vẫn giới hạn traffic không mong muốn.

### Sửa MTU tại interface hoặc tunnel

Nếu xác định tunnel hoặc interface có MTU cấu hình sai, điều chỉnh MTU để phản ánh overhead thực tế. Kiểm tra cả hai đầu tunnel, các hop trung gian và route dự phòng. Sau thay đổi, lặp lại thử nghiệm packet size và capture.

### MSS clamping khi phù hợp

MSS clamping có thể giảm TCP segment payload trong SYN để phù hợp với MTU thấp phía sau. Dùng khi thiết bị hoặc môi trường không thể xử lý PMTUD đúng cách, nhưng:

- Tính toán theo overhead thực tế và cả IPv4/IPv6.
- Kiểm tra cả hai chiều và mọi đường failover.
- Chỉ áp dụng trên traffic cần thiết.
- Đo lại throughput và retransmission.
- Không xem đây là giải pháp cho UDP hoặc mọi packet IP.

### PLPMTUD và DPLPMTUD

**Packetization Layer PMTU Discovery (PLPMTUD)** cho phép endpoint dò kích thước packet ở tầng packetization/transport thay vì chỉ dựa vào ICMP. Cơ chế có thể gửi probe packet có kích thước tăng dần và xác nhận bằng phản hồi ở tầng cao hơn.

**Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** mở rộng ý tưởng cho giao thức datagram. RFC 8899 mô tả cách một giao thức datagram dò PMTU mà không phụ thuộc hoàn toàn vào ICMP.

PLPMTUD/DPLPMTUD cần được giao thức hoặc stack hỗ trợ. Không phải ứng dụng UDP nào cũng tự động có khả năng này. Với TCP, hành vi hỗ trợ phụ thuộc hệ điều hành và triển khai.

## 14. Vì sao không nên chỉ giảm MTU toàn hệ thống?

Giảm MTU trên mọi interface có thể khiến một số kết nối hoạt động trở lại, nhưng cũng có thể:

- Tăng số packet và header overhead.
- Giảm hiệu quả truyền dữ liệu lớn.
- Tạo khác biệt MTU giữa các host hoặc VLAN.
- Ảnh hưởng các workload không gặp lỗi.
- Che giấu thiết bị đang chặn ICMP thay vì sửa nguyên nhân.
- Không giải quyết được một tuyến khác có PMTU thấp hơn nữa.

Nếu cần workaround tạm thời, giới hạn phạm vi vào interface, tunnel hoặc traffic liên quan, ghi lại giá trị cũ và có kế hoạch hoàn tác. Đừng thay đổi MTU production hàng loạt chỉ dựa trên một ping thất bại.

## 15. Ví dụ điều tra một kết nối TLS bị treo qua VPN

Giả sử client truy cập HTTPS qua VPN. TCP handshake hoàn tất, server gửi một số byte đầu, sau đó client chờ và retransmission tăng.

Quy trình điều tra:

1. Capture tại client tunnel interface và NIC vật lý; xác định packet ở dạng inner hay outer.
2. Capture tại server hoặc gateway VPN nếu có quyền.
3. Kiểm tra TCP SYN/SYN-ACK để ghi MSS được quảng bá ở cả hai chiều.
4. Xác định MTU của NIC, tunnel và underlay; tính overhead encapsulation.
5. Dùng ping có giới hạn kích thước hoặc tracepath để tìm ngưỡng packet có thể đi qua.
6. Lọc ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big trong capture.
7. Kiểm tra firewall VPN và gateway có chặn ICMP cần thiết không.
8. Xem TCP retransmission: packet có kích thước lớn nào bị lặp mà không được ACK?
9. Thử một thay đổi có phạm vi hẹp trong môi trường kiểm soát, chẳng hạn cho phép ICMP cần thiết hoặc sửa MTU tunnel.
10. Lặp lại transfer cùng kích thước và xác nhận packet lớn đi qua, retransmission giảm và ứng dụng hoàn tất.

Nếu chỉ giảm MSS và kết nối hoạt động, đó là bằng chứng hỗ trợ giả thuyết PMTU, nhưng vẫn cần tìm lý do PMTUD ban đầu không hoạt động.

## 16. Checklist chẩn đoán PMTU black hole

- [ ] TCP handshake có hoàn tất không?
- [ ] Request/response nhỏ có đi qua không?
- [ ] Lỗi có xuất hiện khi payload vượt một ngưỡng kích thước không?
- [ ] Có packet lớn retransmit hoặc mất giữa hai capture point không?
- [ ] IPv4 DF có được đặt trên packet liên quan không?
- [ ] ICMPv4 Type 3 Code 4 có đến được sender không?
- [ ] ICMPv6 Packet Too Big có đến được sender không?
- [ ] MTU của interface, tunnel, overlay và underlay đã được kiểm tra chưa?
- [ ] MSS quảng bá trong SYN có phù hợp với đường đi không?
- [ ] Route hai chiều có bất đối xứng hoặc failover không?
- [ ] Có firewall, ACL hoặc thiết bị trung gian chặn ICMP không?
- [ ] Đã loại trừ Zero Window, congestion, firewall port policy và lỗi ứng dụng chưa?
- [ ] Đã kiểm tra lại sau khi sửa bằng packet capture và transfer thực tế chưa?

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| MTU của NIC bằng PMTU của mọi kết nối. | PMTU là MTU nhỏ nhất trên đường đi; tunnel hoặc link trung gian có thể thấp hơn. |
| TCP handshake thành công chứng minh MTU đúng. | Handshake nhỏ có thể đi qua dù packet dữ liệu lớn bị drop. |
| IPv6 router phân mảnh packet khi link kế tiếp nhỏ hơn. | Router IPv6 gửi Packet Too Big; nguồn xử lý kích thước hoặc phân mảnh theo quy tắc IPv6. |
| Chặn ICMP giúp mạng an toàn hơn mà không ảnh hưởng ứng dụng. | Chặn ICMP cần thiết có thể phá PMTUD và gây kết nối treo. |
| MSS giống MTU. | MSS là TCP payload tối đa được quảng bá; MTU giới hạn packet IP trên link/path. |
| MSS clamping sửa mọi loại PMTU problem. | Nó tác động đến TCP SYN/MSS, không phải giải pháp chung cho UDP hoặc mọi packet IP. |
| Mọi retransmission đều do PMTU. | Congestion, loss, firewall, NIC và receiver cũng có thể gây retransmission. |
| Giảm MTU toàn bộ host là cách sửa tốt nhất. | Cần tìm đúng chặng, overhead và phạm vi; thay đổi rộng có thể giảm hiệu năng và che nguyên nhân. |

## 18. Ghi nhớ

- MTU là giới hạn packet trên một link/interface; PMTU là giới hạn nhỏ nhất trên đường từ nguồn đến đích.
- IPv4 PMTUD truyền thống dùng DF và ICMP Fragmentation Needed (Type 3, Code 4) để báo packet quá lớn.
- IPv6 router không phân mảnh packet; ICMPv6 Packet Too Big (Type 2) rất quan trọng để nguồn giảm kích thước.
- PMTU black hole xuất hiện khi packet lớn bị drop và thông báo ICMP cần thiết không đến được sender.
- TCP handshake và packet nhỏ có thể thành công trong khi dữ liệu lớn bị treo.
- MSS là giới hạn TCP payload được quảng bá trong SYN; nó liên quan MTU nhưng không đồng nghĩa PMTU.
- Tunnel/VPN/overlay thêm overhead và có thể làm PMTU thấp hơn MTU NIC.
- Wireshark, tcpdump, ping có DF và tracepath giúp tìm ngưỡng kích thước và ICMP bị thiếu.
- Cho phép ICMP cần thiết và sửa MTU đúng chặng thường là hướng xử lý nền tảng; MSS clamping là workaround có phạm vi.
- PLPMTUD/DPLPMTUD có thể giảm phụ thuộc vào ICMP khi giao thức hỗ trợ.
- Xác nhận khắc phục bằng capture hai đầu và một transfer thực tế, không chỉ dựa vào ping.

### Tự kiểm tra

1. Phân biệt MTU của interface với PMTU của một đường truyền.
2. Vì sao TCP handshake có thể thành công nhưng transfer dữ liệu lớn bị treo?
3. IPv4 gửi thông báo gì khi packet có DF vượt MTU của next hop?
4. Vì sao ICMPv6 Packet Too Big đặc biệt quan trọng đối với IPv6?
5. PMTU black hole khác TCP Zero Window ở dấu hiệu packet capture nào?
6. MSS được quảng bá trong SYN biểu diễn gì và vì sao nó không phải PMTU?
7. Tunnel VPN làm giảm MTU khả dụng như thế nào?
8. Khi capture ở sender thấy packet lớn nhưng receiver không thấy, cần đặt thêm điểm quan sát ở đâu?
9. MSS clamping có giới hạn gì so với việc cho phép ICMP cần thiết?
10. PLPMTUD/DPLPMTUD khác cách PMTUD phụ thuộc ICMP truyền thống ở điểm nào?
