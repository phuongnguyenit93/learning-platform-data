# MTU, MSS, phần đầu giao thức và tải hữu ích

Khi TCP hoặc UDP truyền dữ liệu, byte của ứng dụng được đóng gói qua nhiều lớp giao thức. Mỗi lớp thêm phần đầu (*header*) của riêng mình, và mỗi liên kết có giới hạn kích thước packet hoặc frame mà nó có thể chuyển tiếp. Giới hạn này ảnh hưởng đến lượng dữ liệu ứng dụng có thể đưa vào một lần truyền, số packet cần gửi và nguy cơ phân mảnh.

Ba khái niệm cần phân biệt là **MTU** (*Maximum Transmission Unit*), **MSS** (*Maximum Segment Size*) và **tải hữu ích** (*useful payload*). MTU giới hạn kích thước packet ở một liên kết; MSS giới hạn số byte dữ liệu TCP trong một segment; tải hữu ích là phần dữ liệu thực sự phục vụ mục tiêu của ứng dụng sau khi trừ overhead của các lớp giao thức và định dạng ứng dụng.

## 1. Dữ liệu được đóng gói qua nhiều lớp

Một thông điệp ứng dụng đi qua TCP hoặc UDP, sau đó được đặt trong IP packet và cuối cùng được đóng gói trong frame của liên kết. Mỗi lớp có phần đầu và giới hạn riêng:

```text
+-----------------------------------------------------------+
| Ethernet frame                                            |
|  +-----------------------------------------------------+  |
|  | IP packet                                           |  |
|  |  +-----------------------------------------------+  |  |
|  |  | TCP segment hoặc UDP datagram                 |  |  |
|  |  |  +----------------------+------------------+  |  |  |
|  |  |  | Transport header    | Dữ liệu ứng dụng  |  |  |  |
|  |  |  +----------------------+------------------+  |  |  |
|  |  +-----------------------------------------------+  |  |
|  +-----------------------------------------------------+  |
+-----------------------------------------------------------+
```

Ví dụ với TCP trên Ethernet:

- Ethernet thêm header liên kết và FCS để chuyển frame trong mạng cục bộ.
- IP thêm header IPv4 hoặc IPv6 để định tuyến packet.
- TCP thêm header để xác định cổng, sequence number, ACK, window và các tùy chọn.
- Ứng dụng cung cấp byte dữ liệu; giao thức ứng dụng hoặc TLS có thể thêm metadata và overhead riêng.

Khi tính kích thước, phải xác định đang nói đến frame Ethernet, IP packet, TCP segment, UDP datagram hay dữ liệu ứng dụng. Dùng lẫn các khái niệm này dễ dẫn đến sai số khi cấu hình MTU hoặc chẩn đoán packet bị loại bỏ.

## 2. MTU là giới hạn của packet trên một liên kết

**MTU** là kích thước tối đa của đơn vị dữ liệu mà một giao diện hoặc liên kết có thể chuyển trong một lần truyền ở lớp tương ứng. Trong mạng IP thông dụng, MTU của giao diện thường được hiểu là kích thước tối đa của **toàn bộ IP packet**, bao gồm IP header và payload IP.

Ethernet tiêu chuẩn thường dùng MTU IP là **1500 byte**. Điều đó có nghĩa IP packet được mang trong Ethernet payload có thể dài tối đa 1500 byte. Ethernet header và FCS nằm ngoài 1500 byte đó:

| Thành phần frame Ethernet không gắn thẻ VLAN | Kích thước thường gặp |
|---|---:|
| Ethernet header | 14 byte |
| Ethernet payload (IP packet, tối đa theo MTU thông dụng) | 1500 byte |
| Frame Check Sequence (FCS) | 4 byte |
| Tổng kích thước frame từ Destination MAC đến FCS | 1518 byte |

Preamble/SFD và khoảng cách liên frame (*inter-frame gap*) được tính trong thời gian chiếm đường truyền, không nằm trong kích thước frame 1518 byte ở bảng trên. VLAN tag thêm 4 byte vào header Ethernet, nên frame có thẻ VLAN thường dài hơn nhưng điều đó không tự động làm MTU IP tăng.

MTU có thể khác nhau theo công nghệ liên kết, cấu hình giao diện và tunnel. Một số mạng hỗ trợ **jumbo frame** với MTU lớn hơn 1500, nhưng tất cả thiết bị trên đường truyền cần hỗ trợ kích thước phù hợp. Chỉ tăng MTU ở một máy không khiến các router hoặc thiết bị trung gian tự động chấp nhận packet lớn hơn.

## 3. Header IPv4, IPv6, TCP và UDP chiếm bao nhiêu byte?

Để tính phần dữ liệu có thể truyền, cần biết kích thước header của từng lớp:

| Header | Kích thước tối thiểu hoặc cơ sở | Ghi chú |
|---|---:|---|
| IPv4 | 20 byte | Có thể dài đến 60 byte nếu có IPv4 options |
| IPv6 cơ sở | 40 byte | Extension headers, nếu có, nằm thêm sau header cơ sở |
| TCP | 20 byte | Có thể dài đến 60 byte khi có TCP options và padding |
| UDP | 8 byte | Header UDP cố định dài 8 byte |

Các giá trị 20 byte của IPv4 và TCP là trường hợp header cơ sở không có tùy chọn. TCP timestamps, SACK và các tùy chọn khác làm TCP header dài hơn. IPv4 options hoặc IPv6 extension headers cũng làm phần header IP thực tế lớn hơn.

Vì vậy, phép tính dựa trên header tối thiểu là điểm bắt đầu. Khi cần bảo đảm packet không vượt MTU, phải tính đến các header và tùy chọn thực sự xuất hiện trên đường truyền.

## 4. MSS là gì?

**MSS** là lượng dữ liệu TCP tối đa mà một đầu TCP sẵn sàng nhận trong một segment, không bao gồm TCP header và IP header. MSS được trao đổi qua tùy chọn MSS trong các segment SYN của quá trình bắt tay.

Với một đường truyền có IP MTU đã biết, MSS cơ sở thường được tính:

\[
MSS = MTU - IP\ Header - TCP\ Header
\]

Ví dụ, với MTU 1500 byte và header cơ sở:

| Trường hợp | MTU IP | IPv4/IPv6 header | TCP header cơ sở | MSS cơ sở |
|---|---:|---:|---:|---:|
| IPv4 + TCP | 1500 | 20 | 20 | 1460 byte |
| IPv6 + TCP | 1500 | 40 | 20 | 1440 byte |

MSS 1460 là giá trị thường gặp cho TCP/IPv4 trên Ethernet MTU 1500. Với TCP/IPv6, MSS cơ sở thường là 1440 byte do header IPv6 cơ sở dài hơn IPv4 20 byte.

MSS được quảng bá theo chiều nhận: mỗi đầu thông báo lượng TCP data tối đa mà nó muốn nhận. Hai đầu có thể quảng bá giá trị khác nhau. Giá trị MSS trong SYN không phải là cam kết rằng mọi segment thực tế sẽ luôn mang đúng số byte đó; segment có thể nhỏ hơn vì ứng dụng gửi ít dữ liệu, cửa sổ nhận, congestion window hoặc điều kiện truyền.

### TCP options ảnh hưởng đến payload thực tế

MSS cơ sở được tính với độ dài header IP và TCP cơ sở. Khi một segment có TCP options, phần dữ liệu phải nhỏ hơn để tổng IP packet vẫn nằm trong MTU. Ví dụ, với MTU 1500, IPv4 header 20 byte và TCP header thực tế 32 byte, payload tối đa của segment đó là:

\[
1500 - 20 - 32 = 1448\ \text{byte}
\]

Do đó, không nên lấy MSS được quảng bá rồi bỏ qua TCP options khi tính kích thước packet thực tế. TCP stack phải điều chỉnh dữ liệu trong segment để không vượt giới hạn packet cần tuân thủ.

## 5. Tính UDP payload theo MTU

UDP không có MSS được thương lượng như TCP. Một UDP datagram gồm UDP header 8 byte và dữ liệu UDP. IP packet chứa UDP header cùng dữ liệu đó.

Với IP MTU 1500 và header IP cơ sở:

| Trường hợp | MTU | IP header | UDP header | UDP payload tối đa theo MTU |
|---|---:|---:|---:|---:|
| IPv4 + UDP | 1500 | 20 | 8 | 1472 byte |
| IPv6 + UDP | 1500 | 40 | 8 | 1452 byte |

Đây là giới hạn tính theo MTU 1500, không có IP options hoặc IPv6 extension headers. Ứng dụng thường nên chọn datagram nhỏ hơn nếu đường truyền có MTU thấp hơn, có tunnel hoặc cần tránh phân mảnh.

UDP datagram giữ ranh giới thông điệp ở tầng transport, nhưng IP packet mang datagram vẫn phải phù hợp MTU hoặc chịu quy tắc phân mảnh của IP. UDP không tự chia một thông điệp lớn thành nhiều datagram rồi ghép lại cho ứng dụng. Nếu ứng dụng cần truyền thông điệp lớn, nó phải thiết kế phân đoạn ở tầng ứng dụng hoặc chọn giao thức phù hợp.

## 6. Header overhead và tải hữu ích

Không phải toàn bộ byte trên đường truyền đều là dữ liệu ứng dụng. Một phần được dùng cho header của Ethernet, IP, TCP/UDP, TLS và giao thức ứng dụng. Tỷ lệ tải hữu ích phụ thuộc kích thước payload và số lớp overhead.

Với một TCP segment IPv4 trên Ethernet MTU 1500, không có TCP/IP options và payload đầy MSS:

```text
IP packet (1500 byte)
  IPv4 header       20 byte
  TCP header        20 byte
  TCP data        1460 byte

Ethernet frame (1518 byte, không tính preamble/IFG)
  Ethernet header  14 byte
  IP packet       1500 byte
  FCS               4 byte
```

Tỷ lệ TCP data trong IP packet là:

\[
\frac{1460}{1500} \times 100\% \approx 97.33\%
\]

Tỷ lệ TCP data trong frame Ethernet 1518 byte là:

\[
\frac{1460}{1518} \times 100\% \approx 96.18\%
\]

Các tỷ lệ này chưa trừ overhead ở tầng vật lý, preamble/SFD, inter-frame gap, ACK, retransmission, TLS record hoặc framing của ứng dụng. Nếu ứng dụng chỉ gửi 20 byte trong một segment, tỷ lệ dữ liệu hữu ích thấp hơn nhiều dù MTU vẫn là 1500.

**Goodput** là tốc độ dữ liệu hữu ích mà ứng dụng thực sự nhận được, khác với tốc độ bit thô của liên kết (*link rate*) hoặc throughput đo toàn bộ byte ở một tầng. Goodput có thể thấp hơn do header, ACK, retransmission, packet nhỏ, mã hóa và thời gian chờ.

## 7. Path MTU là gì?

Một đường đi IP thường gồm nhiều liên kết với MTU khác nhau. **Path MTU (PMTU)** là MTU nhỏ nhất trong số các liên kết trên đường đi từ nguồn đến đích, xét theo tuyến đang được sử dụng:

\[
PMTU = \min(MTU_1, MTU_2, \ldots, MTU_n)
\]

Ví dụ, máy gửi đi qua Ethernet MTU 1500, sau đó qua một tunnel có MTU hiệu dụng 1420, rồi đến mạng đích có MTU 1500. PMTU của đường đi đó không lớn hơn 1420 byte.

PMTU có thể khác nhau theo hướng, tuyến định tuyến, VPN, encapsulation và thời điểm. Đường đi từ A đến B không nhất thiết có cùng MTU với đường đi từ B đến A. Khi route thay đổi, PMTU đã học trước đó có thể không còn đúng.

## 8. Path MTU Discovery (PMTUD)

**Path MTU Discovery (PMTUD)** giúp nguồn xác định kích thước packet lớn nhất có thể đi qua đường truyền mà không cần router phân mảnh packet theo cách thông thường.

### Với IPv4

Nguồn có thể đặt cờ DF (*Don't Fragment*) để yêu cầu router không phân mảnh packet. Nếu packet quá lớn so với MTU của một liên kết kế tiếp, router loại bỏ packet và gửi ICMP Destination Unreachable, mã *Fragmentation Needed*, kèm thông tin MTU kế tiếp nếu có thể. Nguồn giảm kích thước packet rồi thử lại.

### Với IPv6

Router IPv6 không phân mảnh packet khi chuyển tiếp. Nếu packet quá lớn so với MTU của liên kết ra, router loại bỏ packet và gửi ICMPv6 **Packet Too Big** về nguồn. Nguồn điều chỉnh kích thước packet. Nếu cần phân mảnh IPv6, chỉ node nguồn mới tạo Fragment extension header.

```mermaid
sequenceDiagram
    participant S as Nguồn
    participant R as Router có MTU nhỏ hơn
    participant D as Đích
    S->>R: Packet lớn hơn MTU liên kết ra
    Note over R: Không thể chuyển tiếp packet
    R-->>S: ICMP Fragmentation Needed (IPv4) hoặc Packet Too Big (IPv6)
    S->>R: Packet nhỏ hơn
    R->>D: Chuyển tiếp packet
```

PMTUD phụ thuộc việc thông báo ICMP cần thiết có đến được nguồn hay không. Nếu firewall chặn ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big, nguồn có thể không biết cần giảm kích thước packet. Điều này có thể tạo **PMTU black hole**: kết nối nhỏ hoạt động nhưng packet lớn bị loại bỏ và không được điều chỉnh đúng cách.

## 9. PLPMTUD và giới hạn khi ICMP bị lọc

**Packetization Layer Path MTU Discovery (PLPMTUD)** tìm kích thước packet phù hợp bằng cách thăm dò ở tầng packetization/transport thay vì phụ thuộc hoàn toàn vào ICMP của mạng. Nguồn thử gửi packet có kích thước tăng dần và dùng phản hồi của giao thức để xác định kích thước có thể truyền thành công.

PLPMTUD có thể hữu ích khi ICMP bị lọc hoặc PMTUD truyền thống không đáng tin cậy. Tuy nhiên, nó cần được giao thức hoặc triển khai hỗ trợ; không phải ứng dụng nào cũng tự động có PLPMTUD. Cơ chế thăm dò phải phân biệt mất packet do MTU với mất packet do tắc nghẽn hoặc lỗi đường truyền.

Một số TCP stack có cơ chế tìm kiếm MTU ở tầng transport để giảm phụ thuộc vào ICMP. Với UDP, ứng dụng hoặc giao thức phía trên thường phải tự hỗ trợ kích thước probe, phản hồi và chiến lược giảm kích thước.

## 10. Phân mảnh IPv4 và IPv6

Phân mảnh chia một IP packet lớn thành nhiều fragment để mỗi fragment phù hợp với MTU của liên kết. Cách hoạt động khác nhau giữa IPv4 và IPv6:

| Đặc điểm | IPv4 | IPv6 |
|---|---|---|
| Router có thể phân mảnh khi chuyển tiếp? | Có nếu DF không được đặt và điều kiện cho phép | Không |
| Ai có thể tạo fragment? | Nguồn hoặc router trên đường đi | Chỉ nguồn |
| Thông tin phân mảnh | Identification, Flags và Fragment Offset trong IPv4 header | Fragment extension header |
| Ghép lại fragment | Chỉ tại đích cuối | Chỉ tại đích cuối |
| Khi thiếu một fragment | Không thể tái tạo datagram gốc; datagram bị loại sau khi hết thời gian chờ reassembly | Tương tự, datagram không thể được tái tạo đầy đủ |

Phân mảnh thường không được mong muốn vì:

- Mất một fragment có thể khiến toàn bộ datagram không thể ghép lại.
- Mỗi fragment có header riêng, làm tăng overhead.
- Thiết bị firewall, NAT hoặc middlebox có thể xử lý fragment không nhất quán.
- Việc ghép lại tiêu tốn bộ nhớ và tài nguyên ở đích.
- Một số đường truyền hoặc thiết bị lọc fragment, gây lỗi khó chẩn đoán.

Với TCP, PMTUD và MSS thường giúp tạo segment sao cho IP packet không cần phân mảnh. Với UDP, ứng dụng nên giữ datagram trong giới hạn PMTU phù hợp hoặc phân đoạn thông điệp ở tầng ứng dụng.

## 11. Tunnel, VPN và MTU hiệu dụng

Tunnel thêm header bao ngoài để mang packet gốc qua một mạng khác. Header bổ sung chiếm một phần MTU của liên kết bên ngoài, nên MTU hiệu dụng dành cho packet bên trong nhỏ hơn.

Ví dụ, một đường Ethernet có MTU 1500 nhưng tunnel thêm 60 byte overhead. Nếu không có cơ chế xử lý phù hợp, MTU tối đa cho packet bên trong có thể chỉ khoảng:

\[
1500 - 60 = 1440\ \text{byte}
\]

Con số 60 byte chỉ là ví dụ minh họa; overhead thực tế phụ thuộc loại tunnel, IP version, mã hóa, authentication, padding và cấu hình. IPsec, GRE, VXLAN, WireGuard và các VPN khác có thể có overhead khác nhau.

PPPoE thường làm IP MTU giảm từ 1500 xuống 1492 byte do phần header PPPoE/PPP chiếm 8 byte trong Ethernet payload. Một số nhà cung cấp hoặc cấu hình hỗ trợ kích thước khác, vì vậy cần kiểm tra giá trị thực tế.

### MSS clamping

Một số router hoặc firewall có thể điều chỉnh MSS trong TCP SYN để giới hạn lượng TCP data mà hai đầu gửi qua một đường tunnel hoặc WAN có MTU thấp. Cơ chế này thường được gọi là **MSS clamping**.

MSS clamping có thể giúp TCP tránh tạo IP packet quá lớn trong một số tình huống PMTUD bị lỗi. Tuy nhiên:

- Nó chỉ ảnh hưởng TCP; không giải quyết trực tiếp datagram UDP lớn.
- Nó phải điều chỉnh đúng các SYN theo chiều phù hợp.
- Nó không thay thế PMTUD/PLPMTUD hoặc xử lý ICMP đúng cách.
- Giá trị quá thấp làm tăng số segment và overhead; giá trị quá cao không ngăn được packet vượt MTU.

## 12. Ví dụ tính kích thước qua nhiều lớp

Giả sử ứng dụng gửi dữ liệu TCP qua IPv4 trên Ethernet MTU 1500, không có IP options và TCP options:

```text
MTU IP                         1500 byte
Trừ IPv4 header                  20 byte
Trừ TCP header                   20 byte
-----------------------------------------
TCP data tối đa (MSS cơ sở)     1460 byte
```

Nếu kết nối đi qua tunnel có overhead 80 byte và MTU bên ngoài vẫn là 1500, MTU hiệu dụng bên trong có thể là 1420 byte. Với IPv4/TCP header cơ sở:

\[
MSS = 1420 - 20 - 20 = 1380\ \text{byte}
\]

Nếu TCP options chiếm thêm 12 byte trong segment thực tế, payload tối đa của segment đó giảm còn:

\[
1420 - 20 - (20 + 12) = 1368\ \text{byte}
\]

Ví dụ cho thấy MSS cơ sở và payload thực tế trong một segment có thể khác nhau. Cần tính overhead tunnel trước, sau đó tính IP header và TCP header thực tế.

## 13. Dấu hiệu PMTU black hole

Một số dấu hiệu thường gặp khi PMTUD không hoạt động đúng:

- Kết nối TCP bắt tay thành công nhưng truyền dữ liệu lớn thì đứng hoặc timeout.
- Trang web tải được một phần, nhưng một số phản hồi lớn không hoàn tất.
- Ping với payload nhỏ thành công nhưng ping với payload lớn thất bại.
- VPN kết nối được nhưng một số ứng dụng hoặc website không tải hết nội dung.
- Có packet lớn được gửi lặp lại nhưng không có phản hồi ACK tiến triển.

Đây không phải bằng chứng chắc chắn của PMTU black hole. Firewall, lỗi ứng dụng, congestion, routing bất đối xứng hoặc packet loss cũng có thể tạo triệu chứng tương tự. Cần so sánh packet capture, ICMP và kích thước packet ở hai đầu.

## 14. Chẩn đoán MTU bằng lệnh hệ thống

### Linux

```bash
# Xem MTU của giao diện
ip link show dev eth0

# Xem route và giao diện dùng cho đích
ip route get 198.51.100.20

# Kiểm tra IPv4 với DF; -s là kích thước payload ICMP
ping -4 -M do -s 1472 198.51.100.20

# Tìm thông tin path MTU theo hỗ trợ của hệ thống
tracepath -n 198.51.100.20
```

Với IPv4 MTU 1500, ICMP payload 1472 byte cộng ICMP header 8 byte và IPv4 header 20 byte bằng 1500 byte. Nếu packet không đi qua được, giảm payload dần để tìm ngưỡng phù hợp. `ping -M do` yêu cầu không phân mảnh trên Linux; cú pháp và khả năng hỗ trợ có thể khác theo phiên bản.

### Windows

```powershell
# Xem MTU của các giao diện
netsh interface ipv4 show subinterfaces

# Thử packet IPv4 1500 byte: 1472 byte ICMP data + 28 byte header
ping -4 -f -l 1472 198.51.100.20

# Xem route đến đích
tracert -d 198.51.100.20
```

Tham số `-f` yêu cầu đặt cờ Don't Fragment trong IPv4; `-l` là số byte dữ liệu ICMP. Thay địa chỉ ví dụ bằng đích cần kiểm tra. Một số thiết bị hoặc firewall có thể chặn ICMP Echo, nên thất bại của ping không tự chứng minh MTU quá nhỏ.

### Wireshark

Các display filter hữu ích:

```text
# IPv4 fragment: More Fragments hoặc Fragment Offset khác 0
ip.flags.mf == 1 || ip.frag_offset > 0

# ICMPv4 báo cần phân mảnh
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big
icmpv6.type == 2

# TCP segment có payload lớn
tcp.len > 1200
```

Khi phân tích, kiểm tra IP Total Length hoặc IPv6 Payload Length, TCP Data Offset, TCP options, Fragment Offset và thông báo ICMP. Bản capture tại máy gửi có thể không phản ánh packet cuối cùng trên dây do checksum offload hoặc segmentation offload; khi cần, hãy so sánh capture ở máy nhận hoặc thiết bị trung gian.

## 15. Phân biệt MTU, MSS, PMTU và tải hữu ích

| Khái niệm | Phạm vi | Câu hỏi mà nó trả lời |
|---|---|---|
| MTU | Một liên kết/giao diện | IP packet lớn nhất có thể đi qua liên kết này là bao nhiêu? |
| PMTU | Một đường đi từ nguồn đến đích | MTU nhỏ nhất trên tuyến hiện tại là bao nhiêu? |
| MSS | TCP data trong một segment | Một segment TCP có thể mang tối đa bao nhiêu byte dữ liệu? |
| UDP payload | Dữ liệu trong một UDP datagram | Sau IP và UDP header còn bao nhiêu byte cho datagram data? |
| Useful payload | Tầng ứng dụng | Bao nhiêu byte thực sự là nội dung ứng dụng cần trao đổi? |
| Throughput | Một tầng đo cụ thể | Có bao nhiêu bit/byte được chuyển trong một đơn vị thời gian? |
| Goodput | Dữ liệu hữu ích ứng dụng | Có bao nhiêu dữ liệu hữu ích đến ứng dụng trong một đơn vị thời gian? |

Khi đọc báo cáo benchmark, cần xem throughput được đo ở tầng nào. Một công cụ có thể báo tốc độ TCP data, IP bytes hoặc link bytes; các con số không thể so sánh trực tiếp nếu khác cách tính overhead.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Ethernet MTU 1500 nghĩa frame Ethernet dài 1500 byte | MTU 1500 thường là IP packet tối đa; frame không gắn thẻ VLAN thường dài 1518 byte tính cả FCS. |
| MSS bao gồm TCP và IP header | MSS chỉ là TCP data; header được trừ khỏi MTU. |
| MSS 1460 luôn đúng cho mọi TCP/IPv4 | Đây là giá trị cơ sở trên MTU 1500 với header IPv4/TCP 20 byte; tunnel và options có thể giảm payload thực tế. |
| UDP tự phân đoạn thông điệp lớn | UDP giữ datagram; ứng dụng phải tự phân đoạn nếu thông điệp vượt giới hạn phù hợp. |
| Router IPv6 có thể phân mảnh packet | Router IPv6 không phân mảnh khi chuyển tiếp; nguồn xử lý fragmentation nếu cần. |
| MSS clamping sửa mọi vấn đề MTU | Nó chỉ tác động TCP SYN và không sửa trực tiếp UDP hoặc mọi lỗi PMTUD. |
| Jumbo frame chỉ cần bật ở máy gửi | Tất cả liên kết và thiết bị trung gian liên quan phải hỗ trợ kích thước phù hợp. |
| Ping payload 1472 là packet 1472 byte | Với IPv4, còn 8 byte ICMP header và 20 byte IPv4 header; tổng là 1500 byte trong ví dụ không có options. |

## 17. Tự kiểm tra

1. **Ethernet MTU IP là 1500 byte, IPv4 và TCP header đều 20 byte.** MSS cơ sở là `1500 - 20 - 20 = 1460` byte.
2. **Ethernet MTU IP là 1500 byte, IPv6 header 40 byte và UDP header 8 byte.** UDP payload tối đa theo header cơ sở là `1500 - 40 - 8 = 1452` byte.
3. **TCP segment có TCP options dài thêm 12 byte.** Payload thực tế phải giảm 12 byte so với phép tính dùng TCP header cơ sở để IP packet vẫn nằm trong MTU.
4. **Đường đi có MTU lần lượt 1500, 1420 và 1500 byte.** PMTU của tuyến là 1420 byte.
5. **IPv4 packet có DF và vượt MTU của router kế tiếp.** Router có thể loại bỏ packet và gửi ICMP Fragmentation Needed nếu thông báo được phép truyền về nguồn.
6. **IPv6 packet vượt MTU liên kết ra.** Router gửi ICMPv6 Packet Too Big; nguồn điều chỉnh kích thước packet.
7. **Một VPN thêm 60 byte overhead trên liên kết MTU 1500.** MTU hiệu dụng cho packet bên trong có thể còn khoảng 1440 byte trước khi trừ IP/transport header bên trong.
8. **TCP bắt tay thành công nhưng dữ liệu lớn bị đứng.** Kiểm tra PMTU black hole, ICMP bị lọc, tunnel overhead và packet capture ở hai phía.

Khi tính kích thước dữ liệu, hãy bắt đầu từ MTU của đường đi, trừ IP header và TCP/UDP header thực tế, rồi mới xác định payload có thể gửi. Với TCP, MSS giúp giới hạn segment data; với UDP, ứng dụng cần chủ động giữ datagram trong giới hạn PMTU hoặc phân đoạn ở tầng ứng dụng. Để đạt goodput tốt, cần giảm overhead không cần thiết nhưng vẫn tôn trọng MTU trên toàn đường truyền.
