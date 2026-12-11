# VPN, tunnel và các lỗi MTU phát sinh

VPN và tunnel đóng gói packet gốc vào một packet bên ngoài để truyền qua một mạng trung gian. Packet sau khi đóng gói có thêm header IP, UDP, GRE, ESP hoặc header riêng của giao thức tunnel. Phần overhead này làm packet bên ngoài lớn hơn packet bên trong. Nếu kích thước packet sau encapsulation vượt Path MTU (PMTU) của đường truyền bên ngoài, packet có thể bị phân mảnh hoặc bị loại bỏ.

Đây là nguyên nhân phổ biến của hiện tượng kết nối VPN vẫn bắt tay được, ping nhỏ vẫn thành công, nhưng truyền dữ liệu lớn lại chậm, treo hoặc timeout. Một số ứng dụng chỉ gửi packet nhỏ lúc đầu; khi TLS, SMB, RDP, file transfer hoặc một phản hồi lớn bắt đầu, packet vượt giới hạn mới xuất hiện.

Để chẩn đoán, cần phân biệt **MTU của interface tunnel**, **MTU của đường truyền bên ngoài**, **PMTU**, kích thước packet trước encapsulation và kích thước packet sau encapsulation. Cấu hình MTU tunnel phải chừa đủ chỗ cho mọi header được thêm vào. PMTUD và các thông báo ICMP cần hoạt động để hai đầu biết khi packet quá lớn; TCP MSS clamping có thể giảm kích thước segment TCP, nhưng không sửa được mọi loại lưu lượng.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp giải thích vì sao VPN làm giảm MTU hữu dụng, cách tính overhead, khác biệt phân mảnh IPv4/IPv6 và cách kiểm tra lỗi PMTU black hole. Sau bài học, bạn có thể ước lượng tunnel MTU, nhận diện dấu hiệu packet quá lớn, hiểu vai trò của ICMP và MSS clamping, rồi thu thập bằng chứng ở cả hai đầu tunnel.

## 1. Tunnel và encapsulation hoạt động thế nào?

Tunnel tạo một đường truyền logic bằng cách bọc packet gốc (inner packet) bên trong packet mới (outer packet). Router trên mạng trung gian thường định tuyến theo outer header; tunnel endpoint ở phía nhận tháo lớp ngoài (decapsulation) rồi chuyển inner packet tiếp tục xử lý.

~~~text
Máy nguồn
  |
  | Inner packet: IP + TCP/UDP + dữ liệu
  v
Tunnel endpoint A
  |
  | Encapsulation: thêm outer header và tunnel header
  v
Outer packet trên mạng trung gian
  |
  v
Tunnel endpoint B
  |
  | Decapsulation: bỏ outer header/tunnel header
  v
Inner packet được chuyển tiếp đến đích
~~~

Một tunnel có thể thêm:

- Outer IPv4 header hoặc IPv6 header.
- UDP header nếu tunnel chạy trên UDP, chẳng hạn một số VPN.
- Header riêng như GRE, VXLAN hoặc WireGuard.
- ESP header, nonce/IV, authentication tag và padding trong IPsec ESP.
- Ethernet header bên trong nếu tunnel mang frame tầng 2.

Overhead chính xác phụ thuộc giao thức, chế độ vận hành, thuật toán mã hóa, tùy chọn và IP version ở lớp ngoài. Không nên dùng một con số overhead duy nhất cho mọi VPN.

### Inner và outer packet

| Thành phần | Inner packet | Outer packet |
|---|---|---|
| Vai trò | Packet gốc của ứng dụng hoặc mạng bên trong | Packet dùng để vận chuyển qua mạng trung gian |
| Địa chỉ IP | Địa chỉ endpoint bên trong VPN | Địa chỉ tunnel endpoint có thể định tuyến trên underlay |
| MTU áp dụng | MTU của mạng/tunnel bên trong | MTU/PMTU của đường truyền bên ngoài |
| Router trung gian | Thường không nhìn thấy nếu payload được mã hóa | Dùng outer header để chuyển tiếp |

Khi nói tunnel interface có MTU 1400, điều đó thường có nghĩa inner IP packet giao vào tunnel không được vượt giới hạn đã đặt. Tunnel endpoint phải thêm overhead mà vẫn giữ outer packet trong giới hạn PMTU của underlay.

## 2. MTU của tunnel phải trừ overhead

Giả sử outer path có PMTU 1500 byte. Nếu tunnel thêm tổng cộng 60 byte header/overhead, kích thước inner packet tối đa để outer packet không vượt PMTU là:

~~~text
Tunnel MTU ≈ Outer PMTU - Tunnel overhead
           = 1500 - 60
           = 1440 bytes
~~~

Đây là phép tính cơ bản. Trong triển khai thực tế, cần tính đúng:

- Outer IP header.
- UDP/GRE/ESP hoặc header tunnel.
- Nonce/IV, authentication tag và padding nếu có.
- Header bổ sung của tunnel hoặc encapsulation lồng nhau.
- PMTU nhỏ hơn nếu đường đi có VPN lồng, PPPoE hoặc overlay.

Nếu có nhiều lớp tunnel, phải trừ overhead của tất cả các lớp. Ví dụ một packet có thể đi trong IPsec tunnel, rồi tiếp tục được bọc trong VXLAN; mỗi lớp làm kích thước ngoài tăng thêm.

### Ví dụ: WireGuard trên outer IPv4 và IPv6

Với WireGuard transport data, overhead cơ bản gồm outer IP header, UDP header và phần header/tag của WireGuard. Không tính padding thay đổi theo payload và các header bổ sung:

| Thành phần | Outer IPv4 | Outer IPv6 |
|---|---:|---:|
| Outer IP header cơ bản | 20 byte | 40 byte |
| UDP header | 8 byte | 8 byte |
| WireGuard message header và authentication tag | 32 byte | 32 byte |
| Overhead cơ bản | 60 byte | 80 byte |
| Outer PMTU giả định | 1500 byte | 1500 byte |
| Inner packet budget ước tính | 1440 byte | 1420 byte |

WireGuard có thể thêm padding để căn chỉnh payload; IPv4 options, IPv6 extension headers hoặc tunnel khác cũng làm overhead thay đổi. Vì vậy, các giá trị 1440/1420 là phép tính minh họa cho trường hợp cơ bản, không phải giá trị bắt buộc cho mọi triển khai. Cấu hình phổ biến 1420 thường là lựa chọn thận trọng khi cần hỗ trợ outer IPv6 trên PMTU 1500, nhưng vẫn phải xác minh đường thực tế.

## 3. Các loại tunnel thường gặp và overhead

| Công nghệ | Cách đóng gói khái quát | Overhead cần tính |
|---|---|---|
| IP-in-IP | Thêm outer IP header quanh inner IP packet | Outer IPv4 hoặc IPv6 header |
| GRE | Thêm GRE header và outer IP header | GRE base header, tùy chọn GRE và outer IP |
| VXLAN | Mang Ethernet frame trong UDP/IP | Outer IP, UDP, VXLAN và inner Ethernet/frame |
| IPsec ESP tunnel mode | Bọc packet trong ESP và outer IP | ESP header, IV/nonce, padding, tag/ICV, outer IP |
| IPsec NAT-T | Đóng gói ESP trong UDP để đi qua NAT | ESP overhead cộng UDP và outer IP |
| WireGuard | Đóng gói packet trong WireGuard message trên UDP | WireGuard header/tag, UDP, outer IP và padding |

Không nên so sánh tunnel chỉ bằng số byte header. Một số giao thức còn thêm mã hóa, xác thực, padding, phân mảnh riêng hoặc encapsulation tầng 2. Hãy kiểm tra đúng chế độ và phiên bản đang chạy.

### IPsec và NAT-T

ESP tunnel mode mã hóa/xác thực inner packet rồi đóng gói trong ESP. Nếu đường đi có NAT, NAT Traversal (NAT-T) thường bọc ESP trong UDP, thường dùng UDP port 4500 sau khi phát hiện NAT. UDP header bổ sung làm tăng overhead. ESP còn có thể có IV/nonce, authentication tag và padding tùy thuật toán.

NAT-T giúp packet ESP đi qua thiết bị NAT xử lý UDP, nhưng không loại bỏ giới hạn MTU. Packet sau bọc UDP vẫn phải vừa PMTU của outer path.

## 4. Hai tầng phân mảnh: inner và outer

Khi packet quá lớn trong tunnel, có thể xảy ra phân mảnh ở hai vị trí khác nhau:

**Inner fragmentation:** packet bên trong bị phân mảnh trước khi encapsulation. Tunnel mang từng fragment như các inner packet riêng; đích bên trong phải tái lắp. Điều này có thể làm tăng số packet và làm một phần datagram không dùng được nếu thiếu fragment.

**Outer fragmentation:** tunnel endpoint đóng gói inner packet thành outer packet lớn rồi outer packet bị phân mảnh trên underlay. Tunnel endpoint nhận phải tái lắp outer packet trước khi decapsulation. Nếu thiếu một outer fragment, inner packet không thể được phục hồi.

~~~text
Inner packet
    |
    v
Encapsulation tạo outer packet
    |
    +-- Outer packet vừa PMTU --> truyền bình thường
    |
    +-- Outer packet quá lớn
             |
             +-- Outer fragmentation
             |       |
             |       +-- đủ fragment -> reassemble -> decapsulate
             |       +-- thiếu fragment -> mất toàn bộ outer packet
             |
             +-- Không có cơ chế phân mảnh phù hợp hoặc policy cấm
                     |
                     +-- drop + ICMP báo packet quá lớn (nếu được chuyển tới)
~~~

Outer fragmentation thường khó xử lý hơn mong đợi vì firewall/NAT có thể chỉ theo dõi fragment đầu hoặc loại fragment không có header transport. Nhiều thiết kế tunnel cố gắng tránh outer fragmentation bằng cách đặt tunnel MTU phù hợp và dựa vào PMTUD.

## 5. IPv4 và IPv6 khi packet tunnel vượt MTU

### IPv4

IPv4 có thể phân mảnh packet tại nguồn hoặc router trung gian nếu cờ Don't Fragment (DF) không được đặt. Nếu DF được đặt và packet vượt MTU của hop tiếp theo, router có thể loại packet và gửi ICMP Destination Unreachable, code Fragmentation Needed.

Một số tunnel có chính sách sao chép DF từ inner packet sang outer packet; một số cấu hình khác đặt DF theo quy tắc riêng. Hành vi này ảnh hưởng việc outer packet được phân mảnh hay trả lỗi ICMP.

### IPv6

Router IPv6 không phân mảnh packet thay cho nguồn gửi. Nếu outer packet quá lớn, router loại packet và gửi ICMPv6 Packet Too Big. Nguồn tunnel phải giảm kích thước packet hoặc dùng cơ chế fragmentation ở nguồn nếu giao thức hỗ trợ và cần thiết.

IPv6 yêu cầu link MTU tối thiểu 1280 byte. Vì vậy, tunnel cung cấp IPv6 phải hỗ trợ truyền inner IPv6 packet có kích thước ít nhất 1280 byte. Nếu outer PMTU nhỏ hơn 1280 byte cộng overhead tunnel, tunnel endpoint cần cơ chế phù hợp, chẳng hạn tạo fragment outer IPv6 ở nguồn để tunnel endpoint đích tái lắp, hoặc dùng cơ chế phân mảnh/tái lắp riêng của liên kết. Không thể chỉ đặt inner IPv6 MTU thấp hơn 1280 rồi coi đó là cách giải quyết chuẩn; nếu tunnel không vận chuyển được packet IPv6 tối thiểu, nó không đáp ứng yêu cầu MTU của IPv6.

| Đặc điểm | IPv4 outer packet | IPv6 outer packet |
|---|---|---|
| Router có thể phân mảnh | Có thể nếu DF không đặt | Không |
| Khi không thể chuyển packet lớn | ICMP Fragmentation Needed nếu DF đặt | ICMPv6 Packet Too Big |
| Nơi tái lắp outer fragment | Tunnel endpoint đích | Tunnel endpoint đích; fragment do nguồn tunnel tạo |
| Điều cần kiểm tra | DF policy, fragment, ICMP | Packet Too Big, extension header, PMTU |

## 6. PMTUD: thông báo ICMP phải đến được nguồn

Path MTU Discovery (PMTUD) giúp sender biết kích thước packet lớn nhất có thể đi qua đường mạng mà không phân mảnh. Với tunnel, cần chú ý PMTU của **outer path** và cách tunnel endpoint chuyển thông tin đó thành giới hạn cho inner traffic.

Thông báo quan trọng:

- IPv4: ICMP Destination Unreachable, code 4 (Fragmentation Needed).
- IPv6: ICMPv6 Packet Too Big (type 2).

Nếu router gửi ICMP nhưng firewall chặn trên đường về, tunnel source có thể tiếp tục gửi packet quá lớn. Packet nhỏ đi qua bình thường trong khi packet lớn biến mất. Hiện tượng này gọi là **PMTU black hole**.

Không nên chặn toàn bộ ICMP chỉ vì cho rằng ICMP không cần thiết. ICMP và ICMPv6 mang thông tin điều khiển cần cho PMTUD, chẩn đoán và hoạt động mạng. Chính sách firewall nên cho phép các thông báo lỗi liên quan cần thiết, đồng thời kiểm tra tính hợp lệ và phạm vi của chúng.

### Inner PMTUD qua tunnel

Khi outer router gửi ICMP Packet Too Big về tunnel endpoint, tunnel endpoint cần điều chỉnh kích thước outer packet hoặc chuyển tín hiệu thích hợp về nguồn inner packet. Cách xử lý phụ thuộc tunnel implementation. Nếu ICMP không được chuyển qua hoặc bị lọc, host bên trong có thể không biết MTU hữu dụng thấp hơn.

Một số tunnel endpoint quảng bá interface MTU cố định để host bên trong tự tránh gửi packet quá lớn. Cách này đơn giản nhưng phải cấu hình đúng theo overhead và PMTU thực tế.

## 7. PLPMTUD và dò MTU ở tầng packetization

Packetization-Layer PMTU Discovery (PLPMTUD) dùng probe ở tầng packetization/transport để tìm kích thước có thể truyền, thay vì phụ thuộc hoàn toàn vào ICMP. Một probe được coi là thành công khi giao thức nhận được xác nhận thích hợp; nếu probe lớn thất bại nhưng probe nhỏ thành công, sender có thể giảm kích thước.

Với tunnel/VPN, PLPMTUD có thể hữu ích khi:

- ICMP bị lọc hoặc không được chuyển đúng qua tunnel.
- PMTU thay đổi khi route hoặc mạng truy nhập thay đổi.
- Ứng dụng có thể xác nhận probe ở đầu kia.
- Giao thức có quy tắc rõ ràng về kích thước packet và retry.

Không phải mọi tunnel đều tự triển khai PLPMTUD. Hãy kiểm tra tài liệu và trạng thái của VPN client/server thay vì giả định chức năng có sẵn.

## 8. TCP MSS clamping giải quyết phần nào?

MSS (Maximum Segment Size) là lượng TCP payload tối đa mà peer thông báo sẵn sàng nhận trong một segment. Trong TCP handshake, mỗi bên gửi MSS option trong SYN. Một middlebox có thể điều chỉnh giá trị MSS trong SYN/SYN-ACK để giới hạn TCP segment, giúp packet sau encapsulation vừa tunnel MTU.

Ví dụ, nếu inner MTU của tunnel là 1400 byte và không có IP options:

| Inner IP version | IP header | TCP header cơ bản | MSS tính theo header cơ bản |
|---|---:|---:|---:|
| IPv4 | 20 | 20 | 1360 byte |
| IPv6 | 40 | 20 | 1340 byte |

MSS option biểu diễn giới hạn dữ liệu TCP, không bao gồm IP và TCP header cơ bản. TCP options trên từng segment có thể làm lượng payload thực tế nhỏ hơn. Trong thực tế, tunnel operator có thể đặt MSS clamp thấp hơn phép tính lý thuyết để chừa overhead hoặc tương thích nhiều đường đi.

### MSS clamping có giới hạn

- Chỉ áp dụng cho TCP; không sửa kích thước UDP, QUIC DATAGRAM, ICMP hoặc giao thức IP khác.
- Thường được áp dụng khi thấy SYN/SYN-ACK; kết nối đã thiết lập không tự động nhận giá trị MSS mới.
- Phải xử lý đúng cả hai chiều để tránh một chiều vẫn gửi segment quá lớn.
- Không thay thế PMTUD và không sửa được mọi lỗi do tunnel, ICMP hoặc fragmentation.
- Có thể làm giảm throughput nếu đặt MSS thấp hơn cần thiết.

MSS clamping là một biện pháp tương thích hữu ích cho TCP qua VPN, nhưng cần được tính từ inner MTU và xác minh bằng packet capture.

## 9. UDP và QUIC qua VPN

UDP không có MSS. Ứng dụng hoặc giao thức chạy trên UDP phải tự chọn kích thước datagram phù hợp với PMTU. Nếu datagram quá lớn, IP có thể phân mảnh hoặc packet bị loại; UDP không tự chia datagram thành các phần nhỏ để tránh giới hạn tunnel.

QUIC chạy trên UDP và có cơ chế packetization/PMTU riêng theo giao thức. Tuy nhiên, QUIC không thể bỏ qua giới hạn outer path. Nếu tunnel overhead làm giảm MTU hữu dụng, QUIC cần nhận biết và điều chỉnh kích thước packet; ứng dụng cũng cần tránh tạo message datagram lớn hơn giới hạn được hỗ trợ.

Với UDP app riêng:

- Đặt maximum datagram payload theo tunnel PMTU.
- Trừ UDP header, inner IP header và header ứng dụng.
- Tránh phụ thuộc IP fragmentation.
- Nếu phải chia thông điệp, thêm message ID, index/offset, tổng độ dài và timeout tái lắp.
- Có giới hạn số thông điệp đang tái lắp và bộ nhớ cho mỗi peer.
- Nếu cần reliability, thiết kế ACK/retransmission và congestion control hoặc dùng giao thức có sẵn.

## 10. Tính MTU hữu dụng trong tunnel lồng nhau

Giả sử đường vật lý có PMTU 1500 byte. Một tunnel IPsec NAT-T chạy bên ngoài một overlay khác. Nếu tổng overhead của hai lớp là 110 byte:

~~~text
Inner MTU tối đa ≈ 1500 - 110
                 = 1390 bytes
~~~

Nếu còn một header ứng dụng nằm trong TCP/UDP payload, header đó không được trừ khỏi MTU interface nhưng phải tính khi chọn payload tối đa của ứng dụng.

Một quy trình tính:

1. Xác định outer path PMTU, không chỉ MTU card mạng.
2. Liệt kê tất cả lớp encapsulation theo thứ tự.
3. Tính header cố định và overhead biến đổi lớn nhất có thể xuất hiện.
4. Trừ overhead để tìm inner packet budget.
5. Đặt tunnel interface MTU bằng hoặc thấp hơn budget theo chính sách triển khai.
6. Tính TCP MSS hoặc maximum UDP payload từ inner MTU.
7. Kiểm tra packet thực tế sau encapsulation bằng capture ở underlay.

Nếu overhead có padding biến đổi, hãy dùng trường hợp tối đa hoặc công thức của giao thức. Một phép tính chỉ trừ header cố định có thể vẫn vượt PMTU khi packet được mã hóa hoặc căn chỉnh.

## 11. Dấu hiệu VPN gặp lỗi MTU/PMTU

Các triệu chứng thường gặp:

- VPN handshake thành công nhưng ứng dụng truyền file bị treo.
- Ping nhỏ thành công, ping lớn với DF thất bại.
- SSH đăng nhập được nhưng lệnh tạo output lớn bị đứng.
- Web/TLS kết nối được nhưng một số trang hoặc response lớn timeout.
- RDP/SMB hoạt động chập chờn khi truyền dữ liệu lớn.
- Một chiều truyền tốt, chiều ngược lại chậm do PMTU hoặc route bất đối xứng.
- Giảm MTU tunnel hoặc MSS thì vấn đề biến mất.

Các triệu chứng này gợi ý MTU nhưng không chứng minh chắc chắn. Server chậm, firewall, loss, DNS, ứng dụng hoặc congestion cũng có thể tạo timeout. Cần đo packet và so sánh kích thước.

## 12. Quy trình chẩn đoán từ hai đầu tunnel

1. **Ghi lại cấu hình:** interface MTU bên trong, tunnel MTU, underlay MTU, loại tunnel, IP version và các lớp encapsulation.
2. **Xác định hai chiều:** địa chỉ nguồn/đích inner và outer; kiểm tra route bất đối xứng.
3. **Đo packet nhỏ và lớn:** so sánh ping nhỏ với probe có DF hoặc công cụ PMTU.
4. **Kiểm tra ICMP:** tìm Fragmentation Needed hoặc Packet Too Big và xác nhận firewall cho phép thông báo quay về nguồn phù hợp.
5. **Bắt gói tại tunnel interface:** xem inner packet có vượt tunnel MTU không.
6. **Bắt gói trên underlay:** xem outer packet có vượt PMTU, bị fragment hoặc bị loại không.
7. **Kiểm tra TCP MSS:** xem SYN/SYN-ACK, MSS option và kích thước TCP payload sau khi clamp.
8. **Kiểm tra UDP/QUIC:** so sánh datagram/QUIC packet size với budget; MSS clamping không áp dụng cho chúng.
9. **Thử giảm tunnel MTU có kiểm soát:** nếu lưu lượng lớn hoạt động trở lại, đó là bằng chứng cho giả thuyết MTU nhưng vẫn cần tìm đúng nguyên nhân.
10. **Kiểm tra lại sau route change:** VPN, Wi-Fi, 4G/5G hoặc roaming có thể thay đổi PMTU.

Thu thập capture ở cả tunnel interface và physical interface giúp thấy packet trước và sau encapsulation. Một capture duy nhất ở host có thể bị ảnh hưởng bởi checksum offload, segmentation offload hoặc vị trí bắt gói; cần diễn giải theo vị trí capture.

## 13. Công cụ kiểm tra MTU trên Linux

### Xem MTU của interface

~~~bash
ip link show
ip route get 198.51.100.20
~~~

Lệnh `ip link show` cho biết MTU được cấu hình trên interface. `ip route get` giúp xem route và interface được chọn đến đích. MTU của interface không nhất thiết bằng PMTU end-to-end.

### Dò PMTU bằng tracepath và ping

~~~bash
tracepath -n 198.51.100.20

# IPv4: yêu cầu không phân mảnh, payload ICMP thử nghiệm
ping -M do -s 1472 198.51.100.20
~~~

Với IPv4 thông thường, 1472 byte ICMP payload cộng 8 byte ICMP header và 20 byte IPv4 header tạo packet 1500 byte. Đây là phép thử ICMP; không được dùng trực tiếp 1472 làm UDP payload tối đa. Cần tính lại theo UDP header và overhead tunnel.

### Bắt packet

~~~bash
# Xem ICMP và ICMPv6 liên quan đến PMTU
sudo tcpdump -ni any 'icmp or icmp6'

# Bắt outer UDP tunnel traffic (đổi port theo VPN)
sudo tcpdump -ni any 'udp port 51820'

# Lưu capture ở tunnel interface
sudo tcpdump -ni wg0 -s 0 -w inner.pcap
~~~

Port 51820 là port mặc định thường gặp của WireGuard, nhưng có thể được cấu hình khác. Thay tên interface và port theo triển khai thực tế.

## 14. Công cụ kiểm tra trên Windows

### Xem MTU interface

~~~powershell
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
Get-NetIPInterface | Select-Object InterfaceAlias, AddressFamily, NlMtu
~~~

### Ping IPv4 với Don't Fragment

~~~powershell
ping -f -l 1472 198.51.100.20
~~~

`-f` đặt Don't Fragment và `-l` chỉ số byte ICMP payload. Cộng thêm ICMP header 8 byte và IPv4 header 20 byte để tính packet size trong trường hợp thông thường. Thử giảm dần payload để tìm giới hạn, nhưng cần xác nhận ICMP không bị firewall chặn.

### Bắt gói

Wireshark hoặc pktmon có thể bắt packet ở interface VPN và interface vật lý. So sánh inner packet trước encapsulation với outer packet sau encapsulation, rồi tìm ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.

## 15. Wireshark: filter và điểm cần quan sát

Các display filter hữu ích:

~~~text
# ICMPv4 Fragmentation Needed
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big
icmpv6.type == 2

# IPv4 fragment
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv6 Fragment header
ipv6.fraghdr

# TCP SYN và MSS option
tcp.flags.syn == 1

# TCP retransmission
tcp.analysis.retransmission

# UDP tunnel traffic
udp.port == 51820
~~~

Khi xem capture:

- Xác định packet thuộc inner hay outer network.
- Xem IP Total Length/IPv6 Payload Length và UDP Length.
- Kiểm tra outer packet có vượt PMTU đã tính không.
- Xem fragment ID, offset và More Fragments nếu có.
- Tìm ICMP báo packet quá lớn và MTU được quảng bá.
- Xem TCP MSS trong SYN/SYN-ACK để kiểm tra clamping.
- Đối chiếu retransmission và thời điểm ứng dụng bị treo.

Một số thiết bị chỉ bắt được packet ở một phía NAT/tunnel. Nếu cần xác định nơi mất packet, hãy bắt ở cả hai tunnel endpoint và nếu có thể ở hai phía middlebox.

## 16. Ví dụ: VPN kết nối được nhưng truyền file bị treo

Một máy khách kết nối VPN thành công. Ping kích thước nhỏ đến server nội bộ có phản hồi, nhưng truyền file qua SMB bị đứng sau khi bắt đầu.

Một giả thuyết:

1. Inner packet có kích thước gần MTU 1500.
2. VPN thêm outer IP, UDP và encryption overhead.
3. Outer packet vượt PMTU 1500 của underlay.
4. Outer packet bị fragment hoặc router gửi ICMP Packet Too Big.
5. Firewall chặn ICMP hoặc tunnel endpoint không cập nhật inner MTU.
6. Packet lớn bị mất lặp lại; TCP retransmit nhưng không thể tiến triển.

Các bước xác minh:

- Bắt gói tại inner interface để xác định TCP segment size.
- Kiểm tra MSS option trong handshake.
- Bắt outer traffic để xem kích thước packet và fragment.
- Tìm ICMP Fragmentation Needed/Packet Too Big.
- Thử giảm tunnel MTU hoặc clamp MSS tạm thời trong môi trường kiểm soát.
- Nếu vấn đề hết, tính lại MTU từ overhead thật và cấu hình bền vững.

Nếu chỉ MSS clamping làm TCP ổn định, UDP ứng dụng vẫn có thể gặp lỗi do datagram quá lớn. Cần cấu hình MTU/PMTUD đúng cho toàn bộ traffic, không chỉ TCP.

## 17. Những nhầm lẫn thường gặp

- **VPN không làm MTU tăng.** Encapsulation thêm header và thường làm MTU hữu dụng của inner packet giảm.
- **MTU tunnel không bằng MTU underlay.** Phải trừ toàn bộ overhead.
- **MTU interface không phải PMTU end-to-end.** Đường đi có thể có hop hoặc tunnel khác với MTU thấp hơn.
- **MSS clamping chỉ tác động TCP.** Nó không sửa UDP, QUIC DATAGRAM hay ICMP.
- **Ping nhỏ thành công không chứng minh packet lớn đi được.** Cần probe kích thước và kiểm tra DF/ICMP.
- **ICMP không phải traffic có thể chặn toàn bộ.** PMTUD cần thông báo lỗi packet quá lớn quay về nguồn.
- **IPv6 router không phân mảnh packet.** Nguồn gửi phải phản ứng với Packet Too Big.
- **Outer fragmentation và inner fragmentation xảy ra ở hai tầng khác nhau.** Cần xác định fragment thuộc packet nào.
- **Một con số MTU phổ biến không đúng cho mọi tunnel.** IP version, NAT-T, padding, tunnel lồng nhau và PMTU thực tế làm overhead thay đổi.
- **MSS clamp không thay thế PMTUD.** Nó là biện pháp hỗ trợ TCP, không phải lời giải chung cho mọi protocol.

## Tự kiểm tra

1. Outer PMTU là 1500 byte và tunnel overhead cơ bản là 80 byte. Inner MTU tối đa theo phép tính là bao nhiêu?
2. Vì sao một packet inner 1500 byte có thể không đi được qua VPN dù interface vật lý cũng có MTU 1500?
3. Khác biệt giữa inner fragmentation và outer fragmentation là gì?
4. Khi IPv6 router gặp packet quá lớn, nó xử lý thế nào và gửi thông báo gì?
5. Tunnel MTU là 1400 byte. MSS theo header cơ bản xấp xỉ bao nhiêu cho inner IPv4 và IPv6?
6. Vì sao MSS clamping không sửa được một ứng dụng UDP bị mất datagram lớn?
7. Nếu ping nhỏ thành công nhưng truyền file qua VPN bị treo, cần thu thập bằng chứng ở những interface nào?

**Gợi ý trả lời:** (1) 1500 - 80 = 1420 byte. (2) Encapsulation thêm outer header và tunnel overhead nên outer packet lớn hơn PMTU underlay. (3) Inner fragmentation chia packet bên trong trước encapsulation; outer fragmentation chia packet đã đóng gói trên underlay. (4) Router IPv6 loại packet và gửi ICMPv6 Packet Too Big về nguồn. (5) IPv4: 1400 - 20 - 20 = 1360 byte; IPv6: 1400 - 40 - 20 = 1340 byte, chưa tính tùy chọn TCP. (6) MSS option chỉ giới hạn TCP segment; UDP không có MSS và datagram cần được packetize theo PMTU ở ứng dụng/giao thức. (7) Bắt tại tunnel interface để thấy inner packet và tại interface vật lý/underlay để thấy outer packet, đồng thời kiểm tra ICMP ở cả hai đầu.
