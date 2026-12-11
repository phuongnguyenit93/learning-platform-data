# Jumbo frame, đường hầm và MTU hiệu dụng

Một gói tin có thể được tạo đúng ở máy gửi nhưng vẫn không đến được ứng dụng đích nếu kích thước của nó vượt quá khả năng chuyển tiếp của một liên kết trên đường đi. Vấn đề này thường xuất hiện khi kết hợp Ethernet, VPN, VLAN, mạng ảo hoặc các đường hầm như GRE và VXLAN. Để hiểu và chẩn đoán, cần phân biệt **MTU**, **jumbo frame**, phần overhead do đóng gói đường hầm và **MTU hiệu dụng** của toàn tuyến.

Trong giao tiếp TCP/UDP, MTU ảnh hưởng trực tiếp đến kích thước gói IP, kích thước TCP segment hoặc UDP datagram, khả năng phân mảnh, retransmission và thông lượng. Một cấu hình MTU không phù hợp có thể khiến kết nối nhỏ hoạt động bình thường nhưng truyền dữ liệu lớn bị chậm hoặc treo.

Sau bài học, bạn có thể:

- Phân biệt MTU ở lớp IP với kích thước Ethernet frame và TCP MSS.
- Giải thích lợi ích, giới hạn và yêu cầu triển khai jumbo frame.
- Tính MTU bên trong đường hầm từ MTU của mạng nền và overhead đóng gói.
- Mô tả Path MTU Discovery (PMTUD), phân mảnh IPv4/IPv6 và hiện tượng PMTU black hole.
- Chẩn đoán lỗi kích thước gói bằng `ip`, `tracepath`, `ping`, `tcpdump` và Wireshark.
- Chọn MTU/MSS phù hợp cho dịch vụ TCP/UDP qua LAN, VPN hoặc overlay network.

## 1. MTU, Ethernet frame và TCP MSS

### 1.1. MTU là gì?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói dữ liệu lớp mạng mà một giao diện có thể truyền qua liên kết mà không cần phân mảnh ở lớp mạng trên liên kết đó. Với Ethernet thông thường, MTU IP phổ biến là **1.500 byte**. Con số này nói về kích thước gói IP được mang trong payload Ethernet, không phải tổng kích thước của Ethernet frame trên dây.

Khi một gói IP đi qua nhiều liên kết, mỗi liên kết có thể có MTU khác nhau. Một gói có thể vừa với MTU của mạng LAN đầu tiên nhưng quá lớn đối với một đường hầm VPN hoặc một liên kết WAN ở phía sau. Vì vậy, cần quan tâm đến MTU nhỏ nhất trên tuyến, thường gọi là **Path MTU (PMTU)**.

### 1.2. MTU khác kích thước Ethernet frame

Với Ethernet II không gắn VLAN, một frame thông thường có:

| Thành phần | Kích thước điển hình |
|---|---:|
| Ethernet header | 14 byte |
| Payload Ethernet (thường chứa gói IP) | Tối đa 1.500 byte |
| Frame Check Sequence (FCS) | 4 byte |
| Tổng frame từ địa chỉ đích đến FCS | 1.518 byte |

Nếu có thẻ VLAN 802.1Q, header tăng thêm 4 byte; kích thước frame tương ứng thường là 1.522 byte khi tính cả FCS. Preamble, Start Frame Delimiter và khoảng cách giữa các frame ở lớp vật lý thường không được tính vào con số MTU này.

Do đó, khi một thiết bị hiển thị MTU 1500, điều đó thường có nghĩa payload IP tối đa là 1500 byte trên giao diện Ethernet. Một số giao diện quản trị hoặc tài liệu của nhà sản xuất hiển thị kích thước frame theo cách tính khác nhau; cần xem rõ header và FCS có được tính vào con số đó hay không.

### 1.3. Jumbo frame

**Jumbo frame** là Ethernet frame lớn hơn giới hạn frame Ethernet thông thường. Trong môi trường mạng nội bộ, người ta thường nói đến jumbo frame với MTU IP khoảng 9.000 byte, nhưng ngưỡng cụ thể và cách nhà sản xuất đặt tên có thể khác nhau.

Nếu MTU IP là 9.000 byte, frame Ethernet không VLAN có thể dài khoảng 9.018 byte khi tính Ethernet header và FCS. Với VLAN, con số có thể tăng thêm 4 byte. Vì vậy, thuật ngữ “frame 9K” đôi khi được dùng không nhất quán giữa tài liệu thiết bị; khi cấu hình cần xác nhận đó là MTU IP hay kích thước frame tổng.

### 1.4. MTU khác TCP MSS và kích thước UDP datagram

**MSS (Maximum Segment Size)** là lượng dữ liệu TCP tối đa mà một đầu cuối sẵn sàng nhận trong một TCP segment, không bao gồm header IP và TCP. MSS thường được trao đổi trong TCP SYN/SYN-ACK khi thiết lập kết nối.

Với MTU 1.500 byte và header cơ bản không có tùy chọn:

- IPv4: MSS TCP thường là `1500 - 20 (IPv4) - 20 (TCP) = 1460 byte`.
- IPv6: MSS TCP thường là `1500 - 40 (IPv6) - 20 (TCP) = 1440 byte`.

Các giá trị trên là ví dụ cơ sở. Header IP/TCP có thể dài hơn khi có tùy chọn hoặc extension header; TCP phải điều chỉnh lượng dữ liệu thực tế để tổng gói không vượt quá giới hạn đường truyền. MSS không phải kích thước toàn bộ IP packet.

UDP không có cơ chế thương lượng MSS tương đương. Ứng dụng tự quyết định kích thước payload của datagram. Với MTU 1.500 byte, nếu chỉ dùng header cơ bản:

- UDP trên IPv4 có thể mang tối đa khoảng `1500 - 20 - 8 = 1472 byte` payload UDP trong một gói IP không phân mảnh.
- UDP trên IPv6 có thể mang tối đa khoảng `1500 - 40 - 8 = 1452 byte` payload UDP trong một gói IP không phân mảnh.

Đây là giới hạn tính toán cho ví dụ MTU 1500, không phải kích thước payload nên mặc định sử dụng trong mọi mạng. Đường hầm, extension header, IP options hoặc PMTU nhỏ hơn sẽ làm giới hạn thực tế giảm xuống. Ứng dụng UDP nên tránh phụ thuộc vào IP fragmentation và chọn datagram phù hợp với PMTU.

## 2. Vì sao sử dụng jumbo frame?

### 2.1. Lợi ích

Với cùng lượng dữ liệu ứng dụng, frame lớn hơn có thể làm giảm số lượng frame phải xử lý. Trong một mạng được thiết kế và cấu hình đồng bộ, jumbo frame có thể:

- Giảm số packet/frame và số lần xử lý header trên mỗi gigabyte dữ liệu.
- Giảm tải xử lý packet ở CPU, NIC, switch hoặc hypervisor trong một số workload.
- Cải thiện thông lượng cho truyền dữ liệu lớn giữa máy chủ, hệ thống lưu trữ hoặc cụm tính toán.
- Giảm tỷ lệ overhead header trên tổng lượng dữ liệu hữu ích.

Jumbo frame thường hữu ích trong data center, mạng lưu trữ hoặc mạng tính toán hiệu năng cao, nơi các endpoint và thiết bị trung gian được quản lý đồng bộ.

### 2.2. Giới hạn và đánh đổi

Jumbo frame không làm tăng tốc độ vật lý của liên kết. Một đường truyền 10 Gb/s vẫn có tốc độ danh định 10 Gb/s dù dùng MTU 1500 hay 9000. Jumbo frame có thể giảm chi phí xử lý theo packet, nhưng không tự làm giảm RTT do khoảng cách địa lý hoặc thời gian xử lý ở máy chủ.

Một frame lớn cũng chiếm đường truyền lâu hơn một frame nhỏ ở cùng tốc độ liên kết. Trong một số môi trường, điều này có thể làm tăng thời gian chờ của lưu lượng nhỏ đang cạnh tranh trên cùng đường truyền. Khi một packet lớn bị mất, lượng dữ liệu cần truyền lại hoặc xử lý lại cũng có thể lớn hơn.

Quan trọng hơn, jumbo frame cần hỗ trợ xuyên suốt trên đường đi ở những đoạn mà frame lớn phải đi qua. Cần kiểm tra:

- NIC và driver trên máy gửi/nhận.
- Switch, VLAN trunk và các cổng trung gian.
- Router hoặc thiết bị lớp 3 nếu chúng cần chuyển tiếp packet có kích thước đó.
- Virtual switch, bridge, hypervisor và giao diện mạng của VM/container.
- Thiết bị lưu trữ hoặc endpoint cuối cùng.

Nếu một mắt xích không hỗ trợ kích thước tương ứng, packet có thể bị loại bỏ, phân mảnh (nếu được phép) hoặc gây lỗi khó nhận biết. Chỉ tăng MTU trên hai máy đầu cuối không bảo đảm toàn tuyến hỗ trợ jumbo frame.

### 2.3. Khi nào nên dùng?

Jumbo frame phù hợp khi có workload truyền dữ liệu lớn, mạng được kiểm soát và tất cả thiết bị trên đường đi có thể cấu hình nhất quán. Với mạng văn phòng thông thường, Wi-Fi, Internet hoặc kết nối đến nhiều nhà mạng, MTU 1500 thường là lựa chọn tương thích rộng hơn.

Không nên bật jumbo frame chỉ vì một thiết bị có tùy chọn đó. Trước tiên cần xác định lợi ích đo được, kiểm kê các đoạn mạng và kiểm thử cả lưu lượng nhỏ lẫn lớn sau khi thay đổi.

## 3. Đường hầm làm giảm MTU hiệu dụng

### 3.1. Encapsulation thêm header

Đường hầm (tunnel) mang một gói hoặc frame bên trong một gói khác. Gói bên trong được gọi là *inner packet*; gói bên ngoài dùng để chuyển tiếp qua mạng nền được gọi là *outer packet*.

Mạng nền phải mang được cả outer header và toàn bộ dữ liệu bên trong. Phần header bổ sung, trailer, trường bảo mật, padding hoặc thông tin điều khiển được gọi chung là **encapsulation overhead**. Nếu MTU của mạng nền không thay đổi, phần overhead này làm giảm kích thước tối đa còn lại cho inner packet.

Công thức ước lượng cơ bản:

\[
MTU_{inner} \leq PMTU_{underlay} - Overhead_{tunnel}
\]

Trong đó `PMTU_underlay` là PMTU của tuyến mạng nền và `Overhead_tunnel` là tổng byte bổ sung do cơ chế đóng gói sử dụng. Nếu có nhiều lớp tunnel lồng nhau, phải tính tổng overhead của tất cả lớp.

### 3.2. Ví dụ overhead thường gặp

Bảng sau minh họa một số cấu hình đơn giản để thấy tác động của header. Các con số là ví dụ với header cơ bản, không tính Ethernet header/FCS của mạng nền, VLAN, tùy chọn, padding, mã hóa hoặc trường bổ sung của từng triển khai.

| Cơ chế | Overhead minh họa | Inner MTU nếu underlay IP MTU là 1500 |
|---|---:|---:|
| PPPoE trên Ethernet | 8 byte | 1492 byte |
| GRE với outer IPv4 header và GRE header cơ bản | 24 byte | 1476 byte |
| VXLAN với outer IPv4, UDP, VXLAN và inner Ethernet header | Khoảng 50 byte | Khoảng 1450 byte |
| VXLAN với outer IPv6, UDP, VXLAN và inner Ethernet header | Khoảng 70 byte | Khoảng 1430 byte |

Với PPPoE, 8 byte gồm header PPPoE và PPP encapsulation. Với GRE, GRE header có thể dài hơn nếu bật các trường tùy chọn hoặc dùng thêm lớp bảo mật. Với VXLAN, ví dụ tính cả inner Ethernet header 14 byte vì tunnel mang một Ethernet frame bên trong UDP/IP. Cách tính thực tế cần bám theo định dạng encapsulation và cách thiết bị xác định MTU.

Các tunnel IPsec, WireGuard, OpenVPN hoặc tunnel có NAT traversal có overhead phụ thuộc chế độ, thuật toán, trường xác thực, padding và cách triển khai. Không nên dùng một con số cố định cho mọi cấu hình VPN. Hãy lấy thông số thực tế từ cấu hình/nhà sản xuất và xác minh bằng phép đo PMTU.

### 3.3. Tính toán một ví dụ end-to-end

Giả sử đường truyền nền có PMTU IP 1500 byte. Một overlay VXLAN dùng outer IPv4 và có overhead minh họa 50 byte. Kích thước inner IP packet tối đa ước lượng là:

\[
1500 - 50 = 1450\ bytes
\]

Nếu inner packet là IPv4 và dùng TCP header cơ bản, MSS phù hợp xấp xỉ:

\[
1450 - 20 - 20 = 1410\ bytes
\]

Nếu inner packet là IPv6 với TCP header cơ bản:

\[
1450 - 40 - 20 = 1390\ bytes
\]

Các giá trị này giả định không có IPv4 options, IPv6 extension headers hoặc TCP options làm thay đổi kích thước header. Trong thực tế, TCP điều chỉnh kích thước dữ liệu theo header hiện diện và giới hạn PMTU.

Nếu gói inner vẫn có MTU 1500 mà tunnel chỉ mang được 1450 byte, outer packet có thể vượt MTU của mạng nền. Khi đó, kết quả phụ thuộc giao thức bên trong, bit/chính sách phân mảnh, khả năng PMTUD và cách thiết bị tunnel xử lý packet quá cỡ.

### 3.4. Tunnel lồng nhau

Một gói có thể đi qua nhiều lớp encapsulation, ví dụ VM gửi packet qua VXLAN, sau đó qua VPN IPsec. Mỗi lớp thêm overhead. Nếu underlay PMTU là 1500, VXLAN lấy đi khoảng 50 byte và VPN tiếp tục thêm 60 byte theo một cấu hình minh họa, thì inner MTU còn khoảng:

\[
1500 - 50 - 60 = 1390\ bytes
\]

Con số 60 byte ở đây chỉ là giả định minh họa, không đại diện cho mọi IPsec/VPN. Bài học quan trọng là phải cộng toàn bộ overhead và dùng PMTU thực tế của mạng nền. Một MTU được chọn đúng cho từng tunnel riêng lẻ vẫn có thể quá lớn khi các tunnel được lồng vào nhau.

## 4. Path MTU Discovery và phân mảnh IP

### 4.1. Path MTU là gì?

**Path MTU (PMTU)** là MTU lớn nhất có thể đi qua toàn bộ tuyến từ nguồn đến đích mà không cần phân mảnh tại một chặng trung gian. Với đường đi gồm nhiều liên kết, PMTU thường bằng MTU nhỏ nhất trong các liên kết trên tuyến, sau khi xét các encapsulation đang hoạt động.

Ví dụ, máy gửi đi qua ba đoạn có MTU lần lượt 1500, 1492 và 1400 byte. Nếu không có tunnel bổ sung, PMTU của tuyến là 1400 byte. Gói 1500 byte có thể đi qua đoạn đầu nhưng không vừa đoạn thứ ba.

PMTU có thể thay đổi khi tuyến định tuyến thay đổi, VPN được bật/tắt hoặc lưu lượng đi qua một gateway khác. Do đó, một kích thước packet hoạt động hôm qua chưa chắc còn phù hợp hôm nay.

### 4.2. Phân mảnh IPv4

Trong IPv4, router có thể phân mảnh packet khi packet lớn hơn MTU của liên kết đầu ra và bit **Don't Fragment (DF)** không được đặt. Các fragment được đánh dấu để máy đích lắp ráp lại thành packet ban đầu.

Phân mảnh có một số bất lợi:

- Máy đích phải lắp ráp các fragment trước khi chuyển dữ liệu lên tầng trên.
- Nếu một fragment bị mất, toàn bộ packet IP ban đầu không thể được lắp ráp hoàn chỉnh.
- NAT, firewall hoặc thiết bị mạng có thể xử lý fragment không đồng nhất.
- Một số thiết bị lọc hoặc loại bỏ fragment, gây lỗi khó chẩn đoán.

Với TCP, mất fragment làm packet chứa segment TCP không hoàn chỉnh và có thể dẫn đến retransmission. Với UDP, ứng dụng chỉ nhận được datagram sau khi các fragment được lắp ráp đầy đủ; nếu thiếu một fragment, datagram bị mất.

### 4.3. Phân mảnh IPv6

Router IPv6 **không phân mảnh packet thay cho nguồn gửi**. Nếu packet quá lớn đối với một liên kết, router loại bỏ packet và gửi thông báo ICMPv6 **Packet Too Big** về nguồn (nếu thông báo có thể đến nơi). Nguồn có thể giảm kích thước packet hoặc, trong trường hợp cần thiết, sử dụng Fragment Header để tự phân mảnh.

Thiết kế này khiến việc phát hiện PMTU và nhận ICMPv6 Packet Too Big đặc biệt quan trọng. Nếu firewall chặn các thông báo ICMPv6 cần thiết, kết nối IPv6 có thể gặp lỗi khi truyền packet lớn dù handshake ban đầu thành công.

### 4.4. Path MTU Discovery (PMTUD)

PMTUD cho phép nguồn xác định kích thước packet phù hợp với đường đi:

- Với IPv4, nguồn thường gửi packet có DF được đặt. Nếu một router không thể chuyển tiếp do MTU nhỏ hơn, router gửi ICMP Destination Unreachable, mã “Fragmentation Needed”, kèm thông tin MTU kế tiếp khi có thể.
- Với IPv6, router gửi ICMPv6 Packet Too Big khi packet vượt MTU của liên kết đầu ra.
- Nguồn nhận thông báo và giảm kích thước packet cho phù hợp với PMTU.

PMTUD dựa vào việc các thông báo ICMP cần thiết được chuyển về nguồn. Nếu firewall hoặc thiết bị trung gian chặn các thông báo này, nguồn không biết phải giảm kích thước packet.

### 4.5. PMTU black hole

**PMTU black hole** xảy ra khi packet nhỏ đi qua được nhưng packet lớn bị loại bỏ trên đường đi, còn thông báo ICMP báo kích thước quá lớn không đến được nguồn. Ứng dụng có thể biểu hiện như sau:

- TCP handshake thành công, trang web bắt đầu tải nhưng nội dung lớn bị treo.
- SSH hoặc một phiên tương tác vẫn hoạt động, nhưng gửi một khối dữ liệu lớn khiến kết nối đứng.
- VPN kết nối thành công nhưng một số ứng dụng hoặc website không tải đầy đủ.
- UDP datagram nhỏ đến nơi, datagram lớn bị mất mà ứng dụng không nhận được thông báo rõ ràng.

Đây là lý do không nên chặn toàn bộ ICMP/ICMPv6 một cách máy móc. Cần cho phép các thông báo lỗi thiết yếu phục vụ chẩn đoán và hoạt động PMTUD theo chính sách bảo mật phù hợp.

### 4.6. PLPMTUD và DPLPMTUD

Một số hệ thống sử dụng **Packetization Layer PMTU Discovery (PLPMTUD)** hoặc **Datagram PLPMTUD (DPLPMTUD)**. Thay vì chỉ dựa vào ICMP từ router, cơ chế này chủ động thử các kích thước packet ở tầng vận chuyển hoặc tầng packetization và dùng phản hồi của giao thức để xác định kích thước có thể truyền.

Các cơ chế probe này giúp giảm phụ thuộc vào ICMP bị lọc, nhưng cần giao thức hoặc ứng dụng hỗ trợ. Chúng không có nghĩa là có thể bỏ qua MTU, overhead tunnel hoặc giới hạn của mạng nền.

## 5. MTU ảnh hưởng TCP và UDP như thế nào?

### 5.1. TCP MSS và MSS clamping

Khi bắt đầu kết nối, hai đầu TCP quảng bá MSS trong các gói SYN. MSS cho biết lượng dữ liệu TCP tối đa mà bên nhận có thể nhận trong một segment theo giới hạn mà nó công bố. Sender còn phải xét PMTU trên đường đi và kích thước header thực tế để tránh tạo packet quá lớn.

Nếu đường hầm làm giảm MTU nhưng endpoint vẫn quảng bá MSS dựa trên MTU 1500, TCP có thể tạo segment quá lớn so với đường hầm. Nếu PMTUD hoạt động, nguồn có thể giảm kích thước packet. Nếu thông báo ICMP bị chặn, kết nối có thể rơi vào PMTU black hole.

Một số router hoặc firewall hỗ trợ **TCP MSS clamping**: điều chỉnh giá trị MSS trong TCP SYN để giới hạn kích thước segment phù hợp với tunnel. Ví dụ, nếu tunnel IPv4 có MTU hiệu dụng 1450, MSS TCP IPv4 cơ bản có thể được đặt khoảng 1410 byte.

MSS clamping là biện pháp hỗ trợ cho TCP. Nó không sửa MTU cho mọi giao thức, không thay thế PMTUD và không tự giải quyết datagram UDP quá lớn. Giá trị clamp cần dựa trên overhead thật của tuyến, tránh đặt quá thấp làm giảm hiệu quả truyền dữ liệu.

### 5.2. UDP datagram và kích thước ứng dụng

UDP không tự thương lượng MSS và không tự chia datagram lớn thành nhiều datagram nhỏ. Nếu ứng dụng gửi một UDP datagram lớn hơn PMTU:

- IPv4 có thể phân mảnh packet nếu chính sách và cờ DF cho phép; nếu không, packet có thể bị loại bỏ và nguồn có thể nhận lỗi.
- IPv6 yêu cầu nguồn tự điều chỉnh kích thước hoặc tự phân mảnh bằng Fragment Header; router trung gian không phân mảnh thay cho nguồn.
- Nếu fragment bị mất, ứng dụng thường không nhận được datagram hoàn chỉnh.

Ứng dụng thời gian thực thường chọn payload nhỏ để tránh phân mảnh và giữ độ trễ có thể dự đoán. Với dữ liệu lớn, ứng dụng có thể tự chia thành nhiều datagram có số thứ tự, kiểm tra mất gói và ghép lại ở đầu nhận. Cơ chế này phải cân nhắc overhead, retransmission, kiểm soát tắc nghẽn và giới hạn bộ đệm.

Một số giao thức như QUIC chạy trên UDP nhưng tự triển khai các cơ chế truyền tin cậy, điều khiển tắc nghẽn và phát hiện PMTU ở tầng giao thức. Vì vậy, không thể kết luận mọi ứng dụng UDP đều không có khả năng điều chỉnh kích thước packet chỉ vì UDP cơ bản không cung cấp MSS.

### 5.3. Ví dụ so sánh

Giả sử PMTU hiệu dụng qua VPN là 1400 byte:

| Giao thức bên trong | Header cơ bản | Giới hạn dữ liệu tham khảo |
|---|---:|---:|
| IPv4 + TCP | 20 byte IP + 20 byte TCP | MSS khoảng 1360 byte |
| IPv6 + TCP | 40 byte IP + 20 byte TCP | MSS khoảng 1340 byte |
| IPv4 + UDP | 20 byte IP + 8 byte UDP | UDP payload khoảng 1372 byte |
| IPv6 + UDP | 40 byte IP + 8 byte UDP | UDP payload khoảng 1352 byte |

Các giá trị trên giả định không có header mở rộng hoặc tùy chọn. Với TCP, sender còn điều chỉnh cho header thực tế. Với UDP, ứng dụng nên chọn datagram nhỏ hơn hoặc bằng giới hạn an toàn của đường đi, có xét thêm giao thức ứng dụng và các header bổ sung.

## 6. Chẩn đoán MTU và tunnel trong thực tế

### 6.1. Xác định giao diện và MTU cục bộ

Trên Linux:

```bash
ip link show
ip address show
ip route
```

Xem một giao diện cụ thể:

```bash
ip link show dev eth0
```

Trên Windows:

```powershell
Get-NetIPInterface
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
```

Những lệnh này cho biết MTU cấu hình trên giao diện cục bộ. Chúng không tự cho biết PMTU end-to-end qua router, VPN hoặc đường hầm.

### 6.2. Dò PMTU bằng `tracepath`

Trên nhiều hệ thống Linux, `tracepath` có thể hiển thị các hop và thông tin PMTU được phát hiện:

```bash
tracepath -n 203.0.113.10
```

Địa chỉ `203.0.113.10` thuộc dải dành cho tài liệu minh họa; hãy thay bằng máy chủ kiểm thử mà bạn có quyền truy cập. `tracepath` có thể không hoạt động đầy đủ nếu thiết bị trung gian lọc probe hoặc thông báo ICMP. Kết quả cần được đối chiếu với tuyến và ứng dụng thực tế.

### 6.3. Kiểm tra packet IPv4 không phân mảnh bằng `ping`

Trên Linux, có thể đặt bit DF và chọn kích thước payload ICMP:

```bash
ping -M do -s 1472 203.0.113.10
```

Với IPv4 header 20 byte và ICMP header 8 byte, payload 1472 byte tạo packet IP tổng cộng 1500 byte. Nếu đường đi có PMTU thấp hơn, nguồn có thể nhận thông báo cần phân mảnh hoặc lỗi gửi.

Trên Windows:

```powershell
ping -f -l 1472 203.0.113.10
```

`-f` yêu cầu không phân mảnh trong phép thử IPv4; `-l` đặt số byte dữ liệu ICMP. Có thể giảm dần kích thước để tìm ngưỡng hoạt động. Với PMTU không biết trước, dùng tìm kiếm nhị phân sẽ nhanh hơn thử từng byte.

Các phép thử này chỉ đo được đường đi của probe ICMP tại thời điểm đó. Thiết bị có thể ưu tiên thấp hoặc lọc ICMP, và tuyến của lưu lượng TCP/UDP thực tế có thể khác. Thành công với ping không chứng minh mọi giao thức đều có cùng PMTU.

### 6.4. Quan sát bằng tcpdump và Wireshark

Trên Linux, có thể thu ICMP/ICMPv6 để tìm thông báo liên quan đến packet quá cỡ:

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

Trong Wireshark, có thể tìm:

- ICMP Destination Unreachable / Fragmentation Needed của IPv4.
- ICMPv6 Packet Too Big.
- IPv4 fragments hoặc IPv6 Fragment Header.
- TCP SYN/SYN-ACK và giá trị MSS được quảng bá.
- TCP retransmission, duplicate ACK hoặc khoảng dừng bất thường khi gửi dữ liệu lớn.
- UDP datagram lớn bị mất hoặc xuất hiện không đầy đủ ở điểm thu.

Khi so sánh capture ở hai đầu tunnel, chú ý phân biệt inner packet và outer packet. Capture trên giao diện tunnel có thể hiển thị packet bên trong; capture trên giao diện vật lý có thể hiển thị packet đã encapsulate. Offload của NIC hoặc vị trí capture cũng có thể làm kích thước packet hiển thị khác với frame thực sự trên dây.

### 6.5. Quy trình khoanh vùng

Khi một kết nối chỉ lỗi với dữ liệu lớn, hãy làm theo thứ tự:

1. Xác định ứng dụng dùng TCP hay UDP, IPv4 hay IPv6 và đích thực tế.
2. Ghi lại MTU trên các giao diện của endpoint, tunnel và gateway.
3. Xác định đường đi bằng bảng định tuyến và công cụ trace; kiểm tra xem có VPN, PPPoE, VXLAN hoặc tunnel lồng nhau không.
4. Ước lượng inner MTU bằng cách trừ toàn bộ encapsulation overhead khỏi underlay PMTU.
5. Thử các kích thước packet tăng dần bằng công cụ phù hợp; với IPv4 có thể dùng ping DF.
6. Kiểm tra ICMP Fragmentation Needed hoặc Packet Too Big có về được nguồn hay không.
7. Với TCP, kiểm tra MSS trong SYN, retransmission và việc MSS clamping có đang áp dụng đúng không.
8. Với UDP, kiểm tra kích thước datagram ứng dụng và xem có phân mảnh hay không.
9. Thay đổi MTU/MSS theo từng bước, sau đó thử lại cả dữ liệu nhỏ, dữ liệu lớn và lưu lượng hai chiều.

Không nên chỉ giảm MTU tùy ý cho đến khi lỗi biến mất. Hãy ghi lại MTU của từng đoạn và tính overhead để tránh che giấu lỗi cấu hình ở tunnel hoặc thiết bị trung gian.

### 6.6. Dấu hiệu và hướng kiểm tra

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Kết nối TCP bắt tay được nhưng truyền dữ liệu lớn bị treo | PMTU black hole, ICMP Fragmentation Needed/Packet Too Big bị chặn hoặc MTU tunnel sai. |
| VPN kết nối được nhưng một số website không tải đủ | Inner MTU quá lớn, MSS không được điều chỉnh hoặc PMTUD không hoạt động qua tunnel. |
| Ping nhỏ thành công, ping DF lớn thất bại | PMTU thấp hơn kích thước packet thử hoặc thông báo ICMP bị lọc. |
| Jumbo frame hoạt động giữa hai máy cùng switch nhưng lỗi qua router | Router hoặc một chặng lớp 3 không hỗ trợ MTU tương ứng. |
| UDP nhỏ hoạt động, datagram lớn bị mất | Datagram vượt PMTU, bị phân mảnh hoặc ứng dụng không xử lý lỗi kích thước. |
| Chỉ IPv6 gặp lỗi packet lớn | ICMPv6 Packet Too Big bị chặn, cấu hình MTU hoặc extension header chưa được tính đúng. |
| Hiệu năng giảm sau khi bật tunnel thứ hai | Tổng overhead của các lớp encapsulation làm inner MTU nhỏ hơn dự kiến. |

Các dấu hiệu là giả thuyết để kiểm tra, không phải bằng chứng độc lập. Hãy đối chiếu capture, tuyến đường, MTU và hành vi ứng dụng.

## 7. Nguyên tắc cấu hình MTU an toàn

- **Đo trước khi thay đổi.** Xác định PMTU thực tế và overhead của tunnel thay vì chỉ dùng MTU mặc định của NIC.
- **Đồng bộ các đoạn cần mang jumbo frame.** Kiểm tra NIC, switch, VLAN, router, hypervisor, bridge và endpoint.
- **Tính cả tunnel lồng nhau.** Mỗi lớp encapsulation đều tiêu thụ một phần MTU của packet bên ngoài.
- **Cho phép ICMP thiết yếu.** PMTUD cần thông báo Fragmentation Needed hoặc Packet Too Big; hãy kiểm soát đúng loại/thông điệp thay vì chặn toàn bộ ICMP.
- **Dùng MSS clamping có căn cứ.** Đây có thể là biện pháp tương thích cho TCP qua tunnel, nhưng không điều chỉnh UDP và không thay thế cấu hình PMTU đúng.
- **Tránh phân mảnh IP khi có thể.** Chọn kích thước TCP segment hoặc UDP datagram phù hợp với PMTU để giảm rủi ro mất fragment.
- **Kiểm thử hai chiều và nhiều loại tải.** Đường đi hai chiều có thể không đối xứng; hãy thử gói nhỏ, gói lớn, TCP, UDP và cả IPv4/IPv6 nếu hệ thống hỗ trợ.
- **Ghi nhận cấu hình và kết quả.** Lưu MTU cũ/mới, tunnel overhead, MSS, tuyến thử nghiệm và phép đo trước/sau để dễ hoàn nguyên và chẩn đoán.

## 8. Tự kiểm tra

**Tình huống 1:** Một mạng Ethernet có MTU 1500. Máy chủ cần truyền TCP qua IPv4 với header cơ bản. MSS tham khảo là bao nhiêu? Nếu cùng kết nối đi qua một tunnel làm inner MTU còn 1450 byte thì MSS còn khoảng bao nhiêu?

**Gợi ý:** Với MTU 1500, MSS là `1500 - 20 - 20 = 1460 byte`. Với inner MTU 1450, MSS là `1450 - 20 - 20 = 1410 byte`.

**Tình huống 2:** VPN bắt tay thành công, ping nhỏ được nhưng truyền tệp lớn bị treo. Bạn sẽ kiểm tra điều gì?

**Gợi ý:** Kiểm tra MTU tunnel, overhead encapsulation, PMTU, ICMP Fragmentation Needed/Packet Too Big và MSS trong TCP SYN. Đây là triệu chứng thường gặp khi PMTUD không hoạt động.

**Tình huống 3:** Một ứng dụng UDP gửi datagram 3.000 byte qua đường có PMTU 1400 byte. Điều gì có thể xảy ra?

**Gợi ý:** Packet có thể bị phân mảnh ở IPv4 nếu được phép; IPv6 yêu cầu nguồn tự xử lý phân mảnh. Nếu một fragment mất hoặc thiết bị lọc fragment, ứng dụng không nhận được datagram hoàn chỉnh. Ứng dụng nên chia nhỏ payload hoặc dùng cơ chế truyền phù hợp.

**Tình huống 4:** Hai máy chủ cùng switch truyền dữ liệu tốt với MTU 9000, nhưng kết nối qua router bị mất packet. Điều gì cần xác minh?

**Gợi ý:** Kiểm tra MTU trên cổng router và từng chặng lớp 3. Jumbo frame chỉ hoạt động end-to-end nếu toàn bộ đường đi liên quan hỗ trợ kích thước đó.

## Kết luận

MTU giới hạn kích thước packet lớp mạng trên một liên kết; jumbo frame cho phép mang packet lớn hơn trong mạng được cấu hình đồng bộ. Tunnel thêm header và các trường đóng gói, khiến MTU hiệu dụng của packet bên trong giảm theo tổng overhead. PMTUD giúp nguồn tìm kích thước packet phù hợp, nhưng có thể thất bại nếu ICMP cần thiết bị chặn. Với TCP, MSS và MSS clamping ảnh hưởng kích thước dữ liệu mỗi segment; với UDP, ứng dụng phải chọn kích thước datagram phù hợp vì UDP không thương lượng MSS. Kết hợp tính toán overhead, đo PMTU và phân tích packet sẽ giúp xử lý lỗi truyền dữ liệu lớn qua LAN, VPN và overlay network.
