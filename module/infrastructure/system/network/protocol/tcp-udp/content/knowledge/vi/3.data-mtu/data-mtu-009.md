# Kích thước gói, chi phí đóng gói và nguy cơ mất toàn bộ thông điệp

Một thông điệp ứng dụng khi đi qua mạng được đóng gói qua nhiều tầng. Mỗi tầng thêm phần header riêng; đôi khi còn có trailer hoặc header của đường hầm. Vì vậy, số byte ứng dụng gửi không bằng số byte thực tế chiếm trên đường truyền. Nếu gói tin lớn hơn kích thước mà một liên kết hoặc một đường mạng hỗ trợ, hệ thống có thể phải chia nhỏ, gửi lại, hoặc loại bỏ gói tin.

Những khác biệt này đặc biệt quan trọng khi chọn TCP hay UDP. TCP truyền một luồng byte và tự xử lý mất segment bằng ACK và retransmission. UDP giữ ranh giới datagram nhưng không tự bảo đảm giao nhận; nếu một datagram IP bị chia thành nhiều mảnh và chỉ một mảnh bị mất, toàn bộ datagram không thể được tái lắp để giao cho ứng dụng.

Sau bài học, bạn có thể phân biệt MTU, PMTU và MSS; tính gần đúng payload tối đa trong một gói; giải thích chi phí đóng gói và phân mảnh IPv4/IPv6; dự đoán hậu quả khi mất một mảnh; và dùng công cụ mạng để tìm lỗi liên quan đến kích thước gói.

## 1. Một thông điệp đi qua những lớp nào?

Ứng dụng tạo dữ liệu, tầng vận chuyển thêm header TCP hoặc UDP, tầng IP thêm header IP, rồi tầng liên kết đóng gói IP packet vào frame để truyền trên một liên kết. Mỗi tên gọi mô tả đơn vị dữ liệu ở một tầng:

| Tầng | Đơn vị dữ liệu thường gọi | Thành phần được thêm |
|---|---|---|
| Ứng dụng | Message / dữ liệu ứng dụng | Nội dung theo giao thức ứng dụng |
| TCP | TCP segment | TCP header và dữ liệu |
| UDP | UDP datagram | UDP header và dữ liệu |
| IP | IP packet / IP datagram | IP header và segment/datagram |
| Liên kết | Frame | Header và trailer của công nghệ liên kết |

Ví dụ, một truy vấn DNS có thể là message ứng dụng nằm trong UDP datagram, nằm trong IP packet, rồi nằm trong Ethernet frame. Các tầng có thể thêm thông tin phục vụ định tuyến, phân kênh, kiểm tra lỗi hoặc điều khiển truyền tải.

~~~text
Frame trên liên kết
┌──────────────────────────────────────────────────────────┐
│ Ethernet header │ IP header │ UDP header │ DNS message │FCS│
└──────────────────────────────────────────────────────────┘
                         IP packet
                                  UDP datagram
~~~

Sơ đồ chỉ minh họa một trường hợp đơn giản với Ethernet, IPv4 và UDP. TCP thay UDP header bằng TCP header; IPv6 có header cơ sở dài hơn IPv4; VLAN, VPN hoặc giao thức đường hầm có thể thêm thông tin đóng gói khác.

**Chi phí đóng gói (encapsulation overhead)** là phần byte dùng cho các header/trailer và thông tin điều khiển thay vì dữ liệu ứng dụng. Overhead là cần thiết để mạng vận chuyển dữ liệu đúng cách, nhưng nó chiếm băng thông và làm giảm số byte ứng dụng có thể đặt trong một gói có kích thước giới hạn.

## 2. MTU là gì?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói tầng mạng mà một liên kết có thể mang trong một lần truyền theo cấu hình của nó. Với Ethernet thông thường, IP MTU thường là **1500 byte**. Con số này nói về kích thước IP packet, không bao gồm Ethernet header và FCS của frame.

Một số khái niệm cần phân biệt:

- **Link MTU:** giới hạn kích thước gói IP trên một liên kết cụ thể.
- **Path MTU (PMTU):** MTU nhỏ nhất trong các liên kết trên đường đi từ nguồn đến đích, theo chiều đang xét.
- **MSS (Maximum Segment Size):** số byte dữ liệu TCP tối đa mà một TCP segment có thể mang, không tính TCP header và IP header.
- **Payload:** phần dữ liệu mà một tầng mang cho tầng cao hơn. Payload ở tầng IP là TCP segment hoặc UDP datagram; payload ở tầng vận chuyển là dữ liệu ứng dụng.

MTU là giới hạn của gói trên liên kết; MSS là giới hạn dữ liệu TCP trong segment. Không thể dùng hai thuật ngữ này thay thế cho nhau.

Ví dụ, máy tính có Ethernet MTU **1500**, nhưng đường đi qua một VPN có thêm header. Nếu đường hầm không điều chỉnh MTU hoặc MSS phù hợp, gói IP bên trong có thể lớn hơn khả năng mang của một đoạn đường. Kết quả có thể là phân mảnh, thông báo cần giảm kích thước, hoặc gói bị loại bỏ.

MTU có thể khác nhau giữa các giao diện và đường đi. **1500** là giá trị phổ biến, không phải bảo đảm rằng mọi mạng LAN, Wi-Fi, VPN, đường truyền di động hay overlay đều dùng cùng giá trị.

## 3. Header làm giảm payload khả dụng

Với IP MTU **1500** và không có tùy chọn hay header mở rộng, ta có thể tính payload tối đa gần đúng như sau:

| Trường hợp | Header IP | Header vận chuyển | Dữ liệu tối đa |
|---|---:|---:|---:|
| IPv4 + UDP | 20 byte | 8 byte | 1472 byte |
| IPv6 + UDP | 40 byte | 8 byte | 1452 byte |
| IPv4 + TCP | 20 byte | 20 byte | 1460 byte (MSS điển hình) |
| IPv6 + TCP | 40 byte | 20 byte | 1440 byte (MSS điển hình) |

Các giá trị trên giả định IP MTU là **1500**, IPv4 không có IP options, TCP không có options, và IPv6 chỉ có header cơ sở. Header mở rộng IPv6, IP options hoặc TCP options làm thay đổi phần dữ liệu thực tế có thể nằm trong packet/segment. Đường hầm cũng làm giảm kích thước hiệu dụng dành cho gói bên trong.

Ví dụ với UDP trên IPv4:

~~~text
IP MTU                            1500 byte
- IPv4 header                       20 byte
- UDP header                         8 byte
---------------------------------------------
UDP application payload            1472 byte
~~~

UDP length bao gồm UDP header và dữ liệu ứng dụng. IPv4 Total Length bao gồm IPv4 header và toàn bộ IP payload. Vì vậy, nếu ứng dụng gửi **1472 byte** dữ liệu UDP trong ví dụ này, UDP datagram dài **1480 byte** và IP packet dài đúng **1500 byte**.

Với TCP, MSS thường được thương lượng trong quá trình bắt tay. Trên Ethernet MTU **1500**, MSS thường gặp là **1460 byte** cho IPv4 và **1440 byte** cho IPv6 trong điều kiện header cơ bản. MSS là mức dữ liệu TCP tối đa, không phải kích thước của cả TCP segment hay IP packet.

TCP có thể dùng TCP options như timestamps hoặc selective acknowledgment. Các options chiếm chỗ trong TCP header và làm phần dữ liệu có thể đặt trong một segment cụ thể nhỏ hơn. TCP cũng có thể gửi segment nhỏ hơn MSS vì ứng dụng, thuật toán truyền tải hoặc điều kiện đường mạng.

## 4. Phân mảnh IP và vì sao một mảnh bị mất có thể làm mất cả datagram

**Phân mảnh IP (IP fragmentation)** chia một IP datagram lớn thành nhiều mảnh nhỏ để mỗi mảnh có thể đi qua liên kết có MTU thấp hơn. Các mảnh được truyền như những IP packet riêng. Máy nhận phải có đủ các mảnh cần thiết để tái lắp datagram ban đầu.

### IPv4 fragmentation

IPv4 có cơ chế phân mảnh. Header IPv4 chứa các trường hỗ trợ việc này:

- Identification giúp nhận diện các mảnh thuộc cùng một datagram.
- Fragment Offset cho biết vị trí dữ liệu mảnh trong datagram ban đầu.
- MF (More Fragments) cho biết còn mảnh tiếp theo hay không.
- DF (Don't Fragment) yêu cầu không phân mảnh datagram đó.

Offset được biểu diễn theo đơn vị 8 byte. Vì vậy, dữ liệu của các mảnh không phải mảnh cuối thường có độ dài là bội số của 8 byte. Mỗi mảnh có header IPv4 riêng; chỉ máy nhận cuối cùng mới tái lắp các mảnh thành datagram ban đầu.

Nếu một mảnh bị mất, hết thời gian chờ mà máy nhận vẫn chưa có đủ mảnh, toàn bộ datagram IPv4 không thể được tái lắp và sẽ bị loại bỏ. Ứng dụng không nhận được một phần datagram đã tái lắp.

~~~text
Datagram ban đầu
┌──────────────────────────────────────────────┐
│ IP header │               dữ liệu             │
└──────────────────────────────────────────────┘
                    |
                    v  phân mảnh
┌──────────────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ IP hdr │ mảnh 1      │ │ IP hdr │ mảnh 2      │ │ IP hdr │ mảnh 3   │
└──────────────────────┘ └──────────────────────┘ └───────────────────┘
                    \             |             /
                     \            |            /
                      v           v           v
                    Máy nhận tái lắp datagram
~~~

Phân mảnh làm tăng overhead vì mỗi mảnh có IP header riêng. Nó cũng làm việc xử lý phức tạp hơn ở máy nhận và có thể tương tác không tốt với tường lửa, NAT hoặc thiết bị mạng vốn xử lý fragment không đầy đủ.

### IPv6 fragmentation

Router IPv6 trên đường đi **không phân mảnh packet**. Nếu packet quá lớn đối với liên kết kế tiếp, router loại bỏ packet và gửi thông báo ICMPv6 Packet Too Big về nguồn (nếu thông báo có thể đến nơi). Nguồn có thể giảm kích thước packet hoặc tự tạo các fragment bằng IPv6 Fragment extension header.

Như vậy, trong IPv6, việc phân mảnh do nguồn thực hiện; router trung gian không tự chia packet thành fragment như IPv4 có thể làm. Máy nhận vẫn cần đủ các fragment để tái lắp datagram ban đầu.

## 5. Nguy cơ mất datagram tăng theo số mảnh

Giả sử mỗi fragment có xác suất mất độc lập là **p**, và một datagram cần **n** fragment. Xác suất tất cả fragment đều đến là:

~~~text
P(đủ các mảnh) = (1 - p)^n
~~~

Do đó, xác suất datagram bị mất vì thiếu ít nhất một mảnh là:

~~~text
P(mất datagram) = 1 - (1 - p)^n
~~~

Ví dụ, nếu mỗi fragment có xác suất mất **1%** và một datagram cần **8** fragment:

~~~text
1 - (1 - 0.01)^8 ≈ 0.0773 = 7.73%
~~~

Ngay cả khi xác suất mất từng fragment nhỏ, xác suất thiếu ít nhất một mảnh vẫn tăng khi số mảnh tăng. Công thức giả định các lần mất độc lập và cùng xác suất; mạng thực tế có thể có mất gói theo cụm hoặc các tương quan khác. Dù vậy, ví dụ cho thấy vì sao nên tránh phụ thuộc vào các datagram bị phân mảnh khi có thể gửi dữ liệu theo kích thước phù hợp với PMTU.

## 6. TCP và UDP phản ứng khác nhau khi gói bị mất

### TCP: luồng byte có độ tin cậy

TCP cung cấp luồng byte có thứ tự cho ứng dụng. Ứng dụng không nhìn thấy ranh giới TCP segment và cũng không thể giả định một lần gọi write() tương ứng với đúng một segment hoặc một lần gọi read(). TCP chia luồng thành các segment phù hợp với MSS và điều kiện đường truyền.

Khi dữ liệu bị mất:

1. TCP ở đầu nhận phát hiện khoảng sequence number bị thiếu qua ACK lặp hoặc cơ chế phát hiện mất khác.
2. TCP ở đầu gửi truyền lại phần dữ liệu chưa được xác nhận.
3. TCP chỉ giao luồng byte theo thứ tự cho ứng dụng; dữ liệu đến sau có thể phải chờ phần trước được khôi phục.

Nếu một IPv4 packet chứa TCP segment bị phân mảnh và thiếu một fragment, IP ở máy nhận không tái lắp được packet. TCP không nhận được segment đó và có thể truyền lại dữ liệu tương ứng. Việc truyền lại diễn ra ở TCP, không phải IP tự yêu cầu gửi lại từng fragment.

TCP giúp ứng dụng nhận luồng byte tin cậy khi kết nối còn hoạt động, nhưng mất gói vẫn gây độ trễ do phát hiện mất, retransmission và chờ dữ liệu theo thứ tự. Với ứng dụng nhạy độ trễ, việc chờ khôi phục có thể ảnh hưởng đến dữ liệu phía sau.

### UDP: datagram độc lập, không tự truyền lại

UDP giữ ranh giới datagram: mỗi lần gửi một UDP datagram là một đơn vị riêng ở tầng UDP. UDP không có ACK, retransmission, flow control hay congestion control tích hợp như TCP.

Nếu một UDP datagram nằm trong một IP packet bị mất, ứng dụng không nhận được datagram đó. Nếu IP packet đã bị phân mảnh và thiếu một fragment, máy nhận cũng không thể giao datagram UDP ban đầu cho ứng dụng. UDP không tự yêu cầu gửi lại datagram.

Ứng dụng dùng UDP có thể tự xây dựng sequence number, ACK, retry, kiểm tra trùng lặp hoặc cơ chế phục hồi phù hợp. Nếu cần gửi dữ liệu lớn, ứng dụng nên cân nhắc chia dữ liệu thành các datagram nhỏ theo PMTU, đánh số mảnh ở tầng ứng dụng và thiết kế cách phát hiện phần thiếu. Việc tự thêm retransmission cũng cần tính đến giới hạn độ trễ và kiểm soát tắc nghẽn.

| Tình huống | TCP | UDP |
|---|---|---|
| Một segment/datagram bị mất | TCP phát hiện và có thể truyền lại | UDP không tự truyền lại |
| Ranh giới thông điệp | Không được bảo toàn; ứng dụng thấy luồng byte | Được bảo toàn theo từng datagram |
| IP fragmentation thiếu một mảnh | Packet không tái lắp; TCP có thể truyền lại dữ liệu | Datagram không đến ứng dụng; UDP không tự phục hồi |
| Dữ liệu đến sai thứ tự | TCP sắp xếp lại trước khi giao luồng | Ứng dụng có thể nhận datagram theo thứ tự khác |
| Độ trễ khi mất gói | Có thể tăng do retransmission và chờ đúng thứ tự | Có thể tiếp tục với datagram sau, nếu ứng dụng cho phép |

## 7. Path MTU Discovery giúp tránh packet quá lớn

**Path MTU Discovery (PMTUD)** là cơ chế giúp nguồn tìm kích thước packet lớn nhất có thể đi qua đường mạng mà không cần router phân mảnh.

### PMTUD với IPv4

Một nguồn có thể đặt bit DF để yêu cầu packet không bị phân mảnh. Nếu router gặp liên kết có MTU thấp hơn packet, router loại bỏ packet và gửi ICMP Destination Unreachable, fragmentation needed (Type 3, Code 4) kèm thông tin MTU kế tiếp nếu có. Nguồn giảm kích thước packet rồi thử lại.

### PMTUD với IPv6

Router IPv6 không phân mảnh packet. Nếu packet quá lớn, router gửi ICMPv6 Packet Too Big (Type 2) cho nguồn. Nguồn điều chỉnh kích thước packet; nếu cần phân mảnh, chính nguồn tạo fragment.

### PMTU black hole

PMTUD phụ thuộc vào việc thông báo ICMP cần thiết đến được nguồn. Nếu tường lửa hoặc thiết bị mạng chặn các thông báo này, nguồn có thể tiếp tục gửi packet quá lớn mà không biết phải giảm kích thước. Hiện tượng này thường được gọi là **PMTU black hole**.

Một số triệu chứng:

- Kết nối TCP thiết lập được, trao đổi dữ liệu nhỏ hoạt động, nhưng tải trang hoặc truyền file lớn bị treo.
- Ping nhỏ thành công nhưng gói lớn thất bại.
- Một số ứng dụng hoạt động qua mạng trực tiếp nhưng lỗi khi đi qua VPN hoặc tunnel.

Không phải mọi lỗi truyền dữ liệu lớn đều do MTU. DNS, định tuyến, tường lửa, máy chủ hoặc ứng dụng cũng có thể gây triệu chứng tương tự. Hãy đối chiếu kích thước packet, thông báo ICMP và kết quả bắt gói trước khi kết luận.

Một số hệ thống triển khai **Packetization Layer PMTUD (PLPMTUD)**, thử kích thước ở tầng packetization và suy luận từ phản hồi của giao thức để giảm phụ thuộc vào ICMP. Cơ chế cụ thể phụ thuộc giao thức và hệ điều hành.

## 8. Đường hầm và VPN làm giảm MTU hiệu dụng

Khi một packet bên trong được bọc thêm header để đi qua VPN, GRE, VXLAN hoặc một tunnel khác, packet bên ngoài lớn hơn packet bên trong. Phần header bổ sung tiêu thụ một phần MTU của mạng nền.

Ví dụ minh họa:

~~~text
Underlay link MTU                       1500 byte
- outer IP header                         20 byte
- UDP + tunnel headers                    50 byte
-------------------------------------------------
MTU còn lại cho inner packet             1430 byte
~~~

Số **50 byte** chỉ là giả định để minh họa; overhead thực tế tùy giao thức tunnel, loại IP bên ngoài, tùy chọn mã hóa và cấu hình. Nếu inner packet vẫn có kích thước **1500 byte**, outer packet có thể vượt MTU **1500** của underlay. Khi đó tunnel có thể phân mảnh outer IPv4 packet, trả về lỗi Packet Too Big/fragmentation needed, hoặc làm rơi packet tùy cấu hình và phiên bản giao thức.

Để xử lý, quản trị viên có thể điều chỉnh MTU của giao diện tunnel, cấu hình MSS clamping cho TCP hoặc điều chỉnh kích thước packet của ứng dụng. MSS clamping chỉ ảnh hưởng TCP; nó không tự giải quyết datagram UDP lớn. Cấu hình phải dựa trên overhead thực tế và PMTU của đường đi.

## 9. Ví dụ tính phân mảnh IPv4

Giả sử ứng dụng gửi **4000 byte** dữ liệu trong một UDP datagram qua IPv4. UDP header dài **8 byte**, nên IP payload là **4008 byte**. Giả sử IP MTU trên đường liên kết là **1500**, IPv4 header không có options và nguồn/đường truyền cho phép phân mảnh.

Mỗi fragment có thể mang tối đa **1500 - 20 = 1480 byte** IP payload. Vì fragment không phải cuối phải có payload là bội số của 8 byte, **1480** là kích thước hợp lệ. Datagram được chia thành:

| Fragment | IP payload | IPv4 header | Tổng kích thước IP packet |
|---|---:|---:|---:|
| 1 | 1480 byte | 20 byte | 1500 byte |
| 2 | 1480 byte | 20 byte | 1500 byte |
| 3 | 1048 byte | 20 byte | 1068 byte |
| **Tổng** | **4008 byte** | **60 byte** | **4068 byte** |

UDP header nằm trong IP payload của fragment đầu tiên; bảng tính tổng IP payload bao gồm UDP header và 4000 byte dữ liệu ứng dụng. Tổng kích thước IP packet sau phân mảnh là **4068 byte**, lớn hơn **4008 byte** ban đầu vì mỗi fragment cần một IPv4 header riêng.

Nếu fragment thứ hai bị mất, máy nhận không thể tái lắp IP datagram, vì vậy ứng dụng không nhận được UDP datagram 4000 byte đó. Việc fragment thứ nhất và thứ ba đã đến không giúp ứng dụng nhận được một phần thông điệp.

Nếu packet IPv4 đặt DF, router không được phép phân mảnh. Khi gặp MTU thấp hơn kích thước packet, router sẽ loại bỏ packet và cần gửi ICMP fragmentation needed về nguồn. Nếu thông báo bị chặn, ứng dụng có thể chỉ thấy timeout.

## 10. Kiểm tra MTU và phân mảnh bằng công cụ

Nên kiểm tra cả MTU cục bộ và PMTU đến đích. Kết quả ping đơn lẻ không đủ để khẳng định PMTU nếu ICMP bị chặn hoặc thiết bị xử lý ICMP đặc biệt.

### Linux

~~~bash
# Xem MTU của giao diện
ip link show dev eth0

# Thử IPv4 packet không phân mảnh:
# 1472 byte dữ liệu ICMP + 8 byte ICMP + 20 byte IPv4 = 1500
ping -M do -s 1472 -c 3 203.0.113.10

# Dò PMTU trên đường đi nếu tracepath được cài đặt
tracepath -n 203.0.113.10

# Bắt IPv4 fragment và ICMP liên quan
sudo tcpdump -ni any 'ip[6:2] & 0x3fff != 0 or icmp'
~~~

Với lệnh ping -M do, giảm dần giá trị -s nếu packet quá lớn. -s là số byte dữ liệu ICMP, không phải tổng kích thước IP packet. Trong ví dụ IPv4 không có options, tổng kích thước là -s cộng 8 byte ICMP và 20 byte IPv4.

### Windows PowerShell

~~~powershell
# Xem MTU của các giao diện IPv4
netsh interface ipv4 show subinterfaces

# Thử IPv4 với bit Don't Fragment:
# 1472 byte ICMP data + 8 byte ICMP + 20 byte IPv4 = 1500
ping -f -l 1472 203.0.113.10
~~~

Giảm dần giá trị -l để tìm kích thước lớn nhất nhận được phản hồi. Nếu ping bị chặn, kết quả không phản hồi không chứng minh packet vượt MTU; cần kiểm tra bằng công cụ khác hoặc bắt gói ở hai đầu.

### Wireshark

Các display filter hữu ích:

~~~text
# IPv4 fragments: More Fragments hoặc fragment offset khác 0
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv4 fragmentation needed
icmp.type == 3 && icmp.code == 4

# IPv6 Packet Too Big
icmpv6.type == 2

# TCP retransmission được Wireshark nhận diện
tcp.analysis.retransmission
~~~

Khi phân tích, hãy kiểm tra:

1. Kích thước IP packet có vượt MTU của giao diện hoặc đường đi không?
2. Có IPv4 fragment hoặc IPv6 Fragment header không?
3. Có ICMP fragmentation needed hoặc ICMPv6 Packet Too Big quay về nguồn không?
4. TCP có retransmission, duplicate ACK hoặc khoảng sequence number bị thiếu không?
5. Lỗi chỉ xuất hiện trên tunnel/VPN hay cả đường mạng trực tiếp?

## 11. Cách giảm rủi ro do packet quá lớn

- **Ưu tiên packet vừa PMTU:** ứng dụng nên chọn kích thước payload phù hợp với đường đi thay vì dựa vào MTU Ethernet mặc định.
- **Tránh phụ thuộc vào IP fragmentation:** phân mảnh làm tăng overhead và một fragment bị mất có thể làm mất toàn bộ datagram.
- **Với TCP, để TCP điều chỉnh segment:** MSS và PMTUD giúp giới hạn kích thước segment theo đường đi. Tránh tự đóng khung thông điệp dựa trên giả định một lần gửi tương ứng một TCP segment.
- **Với UDP, giữ datagram gọn:** nếu dữ liệu lớn, chia ở tầng ứng dụng thành nhiều datagram có số thứ tự và cơ chế phát hiện thiếu phù hợp. Tính cả UDP header, IP header và overhead tunnel.
- **Cho phép ICMP cần thiết:** lọc ICMP quá rộng có thể làm hỏng PMTUD. Chính sách nên cho phép các thông báo lỗi phục vụ hoạt động mạng.
- **Tính overhead tunnel:** xác định MTU hiệu dụng sau khi thêm header VPN/overlay; cân nhắc điều chỉnh tunnel MTU hoặc MSS clamping cho TCP khi cần.
- **Đo trên đường đi thực tế:** MTU của card mạng chỉ là giới hạn cục bộ; PMTU có thể nhỏ hơn ở một hop trung gian.

## 12. Những nhầm lẫn thường gặp

- **MTU không phải MSS.** MTU giới hạn IP packet trên liên kết; MSS giới hạn dữ liệu TCP trong segment.
- **MTU Ethernet 1500 không có nghĩa ứng dụng gửi được 1500 byte payload.** Cần trừ IP header và TCP/UDP header, cùng các header mở rộng nếu có.
- **TCP segment không phải thông điệp ứng dụng.** TCP cung cấp luồng byte; ứng dụng phải tự xác định ranh giới message.
- **UDP datagram có ranh giới, nhưng không có bảo đảm giao nhận.** Một datagram bị mất không được UDP tự truyền lại.
- **Mất một IP fragment có thể làm mất toàn bộ IP datagram.** Máy nhận cần đủ các fragment để tái lắp.
- **Router IPv6 không phân mảnh packet.** Nguồn IPv6 phải điều chỉnh kích thước hoặc tự tạo fragment; router gửi Packet Too Big.
- **Ping nhỏ thành công không chứng minh mọi kích thước đều đi qua được.** Đường đi có thể có PMTU thấp hơn, và ICMP có thể bị lọc.

## Tự kiểm tra

1. Với MTU **1500**, IPv4 header **20 byte** và UDP header **8 byte**, payload UDP tối đa trong một packet không phân mảnh là bao nhiêu?
2. Vì sao một UDP datagram IPv4 bị chia thành bốn fragment có thể bị mất hoàn toàn dù ba fragment đã đến nơi?
3. Một ứng dụng TCP gửi **5000 byte** trong một lần gọi write(). Ứng dụng nhận ở đầu kia có chắc chắn đọc được đúng một khối 5000 byte trong một lần read() không? Giải thích.
4. Một website tải được nội dung nhỏ nhưng treo khi tải file lớn qua VPN. Hãy nêu hai nguyên nhân liên quan đến MTU/PMTUD có thể kiểm tra.
5. Router IPv6 gặp packet lớn hơn MTU của liên kết kế tiếp sẽ tự phân mảnh packet hay gửi thông báo cho nguồn?

**Gợi ý trả lời:** (1) 1500 - 20 - 8 = **1472 byte**. (2) IP chỉ tái lắp datagram khi có đủ fragment; thiếu một fragment khiến datagram không được giao cho UDP. (3) Không; TCP là luồng byte, ranh giới write() không được bảo toàn và read() có thể trả ít hơn số byte yêu cầu. (4) MTU tunnel quá lớn so với underlay, hoặc ICMP fragmentation-needed/Packet Too Big bị chặn khiến PMTUD thất bại. (5) Router IPv6 loại bỏ packet quá lớn và gửi ICMPv6 Packet Too Big; nguồn điều chỉnh kích thước hoặc tự phân mảnh.
