# Unicast, broadcast và multicast

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt unicast, broadcast và multicast theo phạm vi người nhận.
- Giải thích cách UDP gửi datagram đến một host, mọi host trong miền broadcast IPv4 hoặc một nhóm multicast.
- Nhận biết giới hạn quan trọng: IPv6 không có broadcast và dùng multicast cho nhiều chức năng khám phá mạng.
- Mô tả vai trò của địa chỉ IP, cổng UDP, IGMP/MLD và router multicast.
- Thiết lập socket UDP nhận broadcast hoặc tham gia nhóm multicast ở mức cơ bản.
- Chẩn đoán datagram không đến được ứng dụng bằng cách kiểm tra địa chỉ, cổng, interface, membership và chính sách mạng.

## 1. Ba cách phân phối datagram

UDP gửi từng datagram độc lập. Địa chỉ IP đích quyết định phạm vi phân phối ở tầng mạng; cổng UDP đích giúp hệ điều hành chuyển datagram đến socket phù hợp trên host nhận.

Ba kiểu phân phối thường gặp là:

- **Unicast:** một nguồn gửi đến một địa chỉ host đích cụ thể.
- **Broadcast:** một nguồn IPv4 gửi đến mọi host trong một miền broadcast.
- **Multicast:** một nguồn gửi đến một địa chỉ nhóm; các host đã tham gia nhóm và được mạng chuyển tiếp lưu lượng sẽ nhận datagram.

~~~mermaid
flowchart TD
    S[UDP sender]
    S --> U[Unicast: một địa chỉ host]
    S --> B[Broadcast IPv4: miền broadcast]
    S --> M[Multicast: địa chỉ nhóm]
    U --> H1[Host đích]
    B --> H2[Host A]
    B --> H3[Host B]
    B --> H4[Host C]
    M --> H5[Host đã tham gia nhóm]
    M --> H6[Host khác trong nhóm]
~~~

Đây là cách phân phối ở tầng mạng. UDP không tự quản lý danh sách người nhận, không xác nhận từng host đã nhận datagram và không bảo đảm dữ liệu đến đúng một lần. Datagram có thể bị mất, trùng lặp hoặc đến không theo thứ tự.

## 2. Unicast: một nguồn đến một host

Unicast là kiểu truyền thông phổ biến nhất. Sender đặt địa chỉ IP của một host làm đích và gửi datagram đến cổng UDP mà ứng dụng trên host đó đang lắng nghe.

Ví dụ, một ứng dụng gửi dữ liệu telemetry đến `192.0.2.25:5000`. Router chuyển packet theo bảng định tuyến unicast; khi packet đến host đích, tầng IP chuyển payload UDP đến socket phù hợp với địa chỉ/cổng và trạng thái socket.

Đặc điểm:

- Mỗi datagram có một địa chỉ đích unicast.
- Các host khác không nhận datagram chỉ vì cùng nằm trên mạng LAN.
- Có thể dùng địa chỉ IPv4 hoặc IPv6 unicast.
- Router chuyển tiếp theo định tuyến unicast thông thường.

UDP socket có thể được dùng theo kiểu không kết nối: mỗi lần gửi chỉ rõ địa chỉ đích, ví dụ `sendto()`. Ứng dụng cũng có thể gọi `connect()` trên UDP socket để đặt peer mặc định và lọc datagram nhận theo peer đó. `connect()` của UDP không thực hiện TCP handshake và không tạo cơ chế ACK/retransmission tự động.

## 3. Broadcast trong IPv4

Broadcast IPv4 gửi datagram đến mọi host trong một miền broadcast. Các host trong miền đó có thể nhận packet nếu interface, firewall và socket được cấu hình phù hợp.

### Hai dạng địa chỉ broadcast thường gặp

- **Limited broadcast:** `255.255.255.255`. Địa chỉ này chỉ dùng trên liên kết cục bộ và không được router chuyển tiếp.
- **Directed broadcast:** địa chỉ có phần host toàn bit 1 của một subnet cụ thể. Ví dụ, với subnet `192.0.2.0/24`, directed broadcast là `192.0.2.255`. Router có thể được cấu hình để không chuyển tiếp directed broadcast; nhiều mạng tắt chức năng này để giảm nguy cơ khuếch đại lưu lượng và tấn công.

Broadcast không phải cách gửi đến mọi máy trên Internet. Router thường không chuyển tiếp limited broadcast; directed broadcast cũng thường bị chặn theo cấu hình mạng và khuyến nghị an toàn.

### Gửi broadcast từ UDP socket

Ứng dụng gửi broadcast IPv4 thường phải bật tùy chọn `SO_BROADCAST` trên socket. Ví dụ Python:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.sendto(b"discovery", ("255.255.255.255", 5000))
sock.close()
~~~

Ví dụ dùng limited broadcast và cổng UDP 5000. Hệ điều hành, interface, firewall và chính sách mạng vẫn quyết định packet có thể được gửi và nhận hay không. Trên máy có nhiều interface, ứng dụng thực tế có thể cần bind hoặc chọn interface phù hợp.

### Nhận broadcast

Receiver thường bind UDP socket vào cổng đích, có thể bind địa chỉ wildcard (`0.0.0.0`) để nhận datagram gửi đến các địa chỉ IPv4 cục bộ phù hợp với hệ điều hành. Ứng dụng cũng cần xem xét `SO_REUSEADDR`/`SO_REUSEPORT` nếu nhiều tiến trình cần cùng bind một cổng; hành vi chia sẻ datagram khác nhau giữa các hệ điều hành.

## 4. Multicast: gửi đến một nhóm người nhận

Multicast dùng một địa chỉ IP đại diện cho một nhóm. Sender gửi một datagram đến địa chỉ nhóm; host muốn nhận phải tham gia nhóm trên một interface. Router multicast có thể chuyển tiếp packet đến các mạng có thành viên nhóm, tùy cấu hình và giao thức định tuyến multicast.

Multicast khác broadcast ở chỗ receiver chủ động tham gia nhóm. Một host không tham gia nhóm thường không cần nhận lưu lượng multicast đó ở tầng IP, dù switch hoặc thiết bị mạng có thể có cách xử lý riêng đối với multicast trên LAN.

### Địa chỉ multicast IPv4

Địa chỉ multicast IPv4 nằm trong dải `224.0.0.0/4` (từ `224.0.0.0` đến `239.255.255.255`). Một số nhóm có phạm vi hoặc mục đích đặc biệt:

- `224.0.0.0/24`: nhóm multicast link-local dành cho các giao thức điều khiển trên liên kết; router không chuyển tiếp các packet thuộc phạm vi này.
- `239.0.0.0/8`: dải administratively scoped, thường dùng trong phạm vi tổ chức hoặc miền quản trị.
- Các nhóm khác có thể được phân bổ cho giao thức hoặc ứng dụng cụ thể; không nên chọn địa chỉ tùy ý mà không kiểm tra quy hoạch multicast.

### Địa chỉ multicast IPv6

IPv6 không có broadcast. Các chức năng cần gửi đến nhiều host dùng multicast. Địa chỉ multicast IPv6 có prefix `FF00::/8`; các bit scope xác định phạm vi như interface-local, link-local, realm-local, admin-local, site-local hoặc global theo định nghĩa IPv6.

Ví dụ, `FF02::1` là nhóm all-nodes link-local: các node IPv6 trên liên kết tham gia nhóm này. `FF02::2` là nhóm all-routers link-local. Đây là các nhóm được định nghĩa sẵn, không phải địa chỉ dùng tùy ý cho mọi ứng dụng.

~~~mermaid
flowchart LR
    S[Sender] --> G[Địa chỉ multicast nhóm G]
    G --> R1[Router / mạng có membership]
    R1 --> A[Receiver A đã join G]
    R1 --> B[Receiver B đã join G]
    R1 -.-> X[Host không tham gia G]
~~~

Multicast không tự động có nghĩa là router sẽ chuyển packet đến mọi mạng có receiver. Mạng cần hỗ trợ và cấu hình multicast routing; trong phạm vi LAN, switch có thể dùng IGMP snooping hoặc MLD snooping để tối ưu việc chuyển tiếp ở tầng 2.

## 5. Membership: IGMP và MLD

Host tham gia hoặc rời nhóm multicast thông qua cơ chế membership ở tầng IP:

- **IGMP (Internet Group Management Protocol):** quản lý membership multicast IPv4 giữa host và router trên liên kết.
- **MLD (Multicast Listener Discovery):** cơ chế tương ứng cho IPv6, dùng ICMPv6.

Ứng dụng thường yêu cầu hệ điều hành tham gia nhóm bằng socket option. Hệ điều hành sau đó xử lý các thông điệp membership cần thiết. Router multicast dùng thông tin membership để quyết định có cần chuyển tiếp lưu lượng nhóm đến liên kết đó hay không.

IGMP/MLD quản lý việc host muốn nhận nhóm nào; chúng không tự xây dựng toàn bộ đường multicast giữa các router. Để multicast đi qua nhiều mạng, hạ tầng cần giao thức định tuyến multicast và cấu hình phù hợp.

### Tham gia nhóm multicast IPv4 bằng Python

Ví dụ receiver tham gia nhóm `239.1.2.3` trên interface mặc định:

~~~python
import socket
import struct

group = "239.1.2.3"
port = 5000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("", port))

membership = struct.pack(
    "=4s4s",
    socket.inet_aton(group),
    socket.inet_aton("0.0.0.0"),  # interface mặc định
)
sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)

data, sender = sock.recvfrom(65535)
print(sender, data)
~~~

Đây là ví dụ tối giản. Trên máy có nhiều interface, nên chỉ rõ địa chỉ IPv4 của interface muốn tham gia nhóm thay cho `0.0.0.0`. Ứng dụng thực tế cần xử lý vòng lặp nhận, timeout, lỗi và rời nhóm khi kết thúc. `SO_REUSEADDR` cùng cách phân phối packet cho nhiều socket bind cùng cổng phụ thuộc hệ điều hành.

### Rời nhóm

Ứng dụng có thể yêu cầu rời nhóm bằng tùy chọn tương ứng như `IP_DROP_MEMBERSHIP` trên IPv4 hoặc `IPV6_LEAVE_GROUP` trên IPv6. Khi không còn listener nào trên interface cần nhóm đó, hệ điều hành có thể cập nhật membership với mạng.

## 6. Multicast source-specific và any-source

Một nhóm multicast có thể được nhận theo hai mô hình:

- **Any-Source Multicast (ASM):** receiver tham gia nhóm và có thể nhận từ bất kỳ sender nào gửi đến nhóm, tùy chính sách mạng.
- **Source-Specific Multicast (SSM):** receiver chỉ muốn nhận lưu lượng từ một nguồn cụ thể đến một nhóm cụ thể. Mô hình này giảm việc nhận lưu lượng không mong muốn và giúp xác định nguồn rõ ràng.

Trong IPv4, dải SSM được dành riêng trong `232.0.0.0/8`. Với IPv6, địa chỉ SSM được dùng theo quy hoạch multicast IPv6, thường có dạng prefix `FF3x::/32` với các trường tiếp theo xác định phạm vi và nhóm. Chi tiết địa chỉ và API phụ thuộc giao thức/triển khai.

IGMPv3 và MLDv2 hỗ trợ lọc theo nguồn, cho phép receiver biểu đạt muốn nhận hoặc không nhận lưu lượng từ các nguồn nhất định. ASM/SSM là mô hình membership và phân phối; UDP payload vẫn là datagram độc lập và không có đảm bảo tin cậy.

## 7. So sánh unicast, broadcast và multicast

| Tiêu chí | Unicast | Broadcast IPv4 | Multicast |
|---|---|---|---|
| Địa chỉ đích | Một host | Mọi host trong miền broadcast | Một địa chỉ nhóm |
| Receiver cần đăng ký? | Không cần membership nhóm | Không; host trong miền broadcast có thể nhận nếu socket phù hợp | Có; host tham gia nhóm trên interface |
| IPv4 | Có | Có | Có |
| IPv6 | Có | Không có broadcast | Có |
| Phạm vi qua router | Theo định tuyến unicast | Limited broadcast không được chuyển tiếp; directed broadcast thường bị tắt | Cần multicast routing và cấu hình phù hợp để đi qua nhiều mạng |
| Tải mạng | Thường một luồng đến một host | Có thể làm mọi host trong miền nhận phải xử lý | Có thể phân phối hiệu quả đến nhóm receiver quan tâm |
| Ví dụ | Gửi log đến một collector | Tìm dịch vụ trong LAN nhỏ | Phát audio/video nội bộ hoặc dữ liệu thị trường đến subscriber |

Multicast có thể tiết kiệm băng thông khi nhiều receiver cần cùng nội dung, nhưng thiết kế và vận hành phức tạp hơn unicast. Nếu mỗi receiver cần nội dung riêng hoặc số lượng receiver ít, unicast có thể phù hợp hơn.

## 8. Cổng UDP và cách hệ điều hành chuyển datagram

Địa chỉ IP xác định host hoặc nhóm đích; cổng UDP xác định ứng dụng/socket nhận ở host. Một packet multicast đến nhóm `239.1.2.3` và cổng `5000` chỉ được giao đến socket phù hợp nếu host đã tham gia nhóm trên interface liên quan và socket được bind đúng cổng/địa chỉ theo quy tắc hệ điều hành.

Với broadcast, receiver thường bind cổng UDP đích và có thể bind wildcard address để nhận packet trên các interface cục bộ. Với multicast, receiver cần thêm membership cho đúng nhóm và interface. Việc bind địa chỉ nhóm hay wildcard và chia sẻ cổng phụ thuộc API/hệ điều hành.

Một số điểm cần kiểm tra:

- Sender có gửi đúng địa chỉ nhóm/broadcast và cổng đích không?
- Receiver có bind đúng UDP port không?
- Receiver có tham gia đúng multicast group trên đúng interface không?
- Host có nhiều NIC, VLAN hoặc route khiến packet đi qua interface khác không?
- Firewall có cho phép UDP đến cổng và địa chỉ tương ứng không?
- Switch có IGMP/MLD snooping và router có multicast routing phù hợp không?

## 9. TTL, hop limit và phạm vi lưu lượng

IPv4 multicast/broadcast và IPv6 multicast cần được giới hạn phạm vi để tránh phát tán ngoài dự kiến:

- IPv4 dùng TTL trong header IP để giới hạn số hop. Với multicast, ứng dụng thường chọn TTL phù hợp với phạm vi phân phối dự định.
- IPv6 dùng Hop Limit. Địa chỉ multicast IPv6 còn mã hóa scope trong địa chỉ, chẳng hạn link-local hoặc global.
- Broadcast IPv4 bị giới hạn trong miền broadcast; router không chuyển tiếp limited broadcast.
- Multicast link-local như IPv4 `224.0.0.0/24` và IPv6 `FF02::/16` không được router chuyển tiếp ra khỏi liên kết.

TTL/Hop Limit không phải cơ chế xác thực hay kiểm soát truy cập. Firewall, ACL, multicast routing và membership vẫn cần được cấu hình phù hợp. Đừng dùng TTL lớn hoặc scope rộng hơn mức cần thiết chỉ để “cho chắc” packet đến nơi.

## 10. Độ tin cậy và tải khi dùng UDP one-to-many

UDP không cung cấp ACK, retransmission, sắp xếp lại datagram hay kiểm soát tắc nghẽn tích hợp. Vì thế, khi gửi broadcast hoặc multicast:

- Một số receiver có thể nhận, một số khác có thể mất datagram.
- Sender không tự biết chính xác receiver nào đã nhận.
- Datagram có thể đến trùng hoặc sai thứ tự.
- Một receiver chậm không tự động làm sender chậm lại.
- Nếu cần xác nhận, retransmission hoặc điều tiết tốc độ, ứng dụng phải thiết kế giao thức bổ sung.

Ví dụ, hệ thống phát telemetry multicast có thể gắn sequence number vào từng bản tin để receiver phát hiện khoảng bị mất. Receiver có thể yêu cầu snapshot hoặc dữ liệu bù qua một kênh unicast riêng. Với broadcast discovery, ứng dụng có thể dùng request/response unicast sau khi tìm được dịch vụ.

Không nên gửi broadcast hoặc multicast với tần suất cao mà không đánh giá số lượng host, kích thước datagram và khả năng xử lý của mạng. Broadcast có thể buộc mọi host trong miền broadcast kiểm tra packet, kể cả khi ứng dụng không quan tâm nội dung. Multicast cũng có thể gây tải nếu group membership hoặc routing không được giới hạn đúng.

## 11. Chẩn đoán bằng Wireshark và công cụ hệ điều hành

Các display filter hữu ích trong Wireshark:

| Filter | Mục đích |
|---|---|
| `udp` | Hiển thị datagram UDP. |
| `ip.dst == 255.255.255.255` | Tìm IPv4 limited broadcast. |
| `ip.dst == 192.0.2.255` | Ví dụ tìm directed broadcast cho subnet `/24` tương ứng. |
| `ip.dst == 239.1.2.3` | Tìm lưu lượng đến một nhóm multicast IPv4 cụ thể. |
| `ipv6.dst == ff02::1` | Tìm IPv6 multicast đến nhóm all-nodes link-local. |
| `udp.port == 5000` | Tìm UDP có cổng nguồn hoặc đích 5000. |

Địa chỉ directed broadcast trong ví dụ chỉ đúng với subnet `192.0.2.0/24`; phải tính địa chỉ broadcast từ prefix thực tế của mạng. Tên filter có thể khác theo phiên bản Wireshark; có thể chọn packet và kiểm tra trường Destination Address trực tiếp.

Trên Linux, các lệnh sau giúp xem địa chỉ, route và membership multicast:

~~~bash
ip address show
ip route show
ip maddr show
~~~

`ip maddr show` hiển thị các địa chỉ multicast mà interface tham gia ở mức host; thông tin IGMP/MLD và trạng thái mạng chi tiết có thể cần công cụ khác hoặc quyền quản trị. Trên Windows, có thể dùng `ipconfig /all` để xem interface và `netsh interface ip show joins` trên các phiên bản hỗ trợ để xem IPv4 multicast group membership.

Quy trình khoanh vùng:

1. Bắt packet tại sender để xác nhận đúng IP đích, UDP port và interface gửi.
2. Bắt packet tại receiver để xác định packet có đến host hay không.
3. Với multicast, xác nhận receiver đã join đúng group trên interface đang nhận và kiểm tra IGMP/MLD membership.
4. Kiểm tra VLAN, switch snooping, router multicast, TTL/Hop Limit và ACL/firewall.
5. Xác nhận socket bind đúng port và địa chỉ phù hợp; kiểm tra ứng dụng có đọc datagram hay không.
6. Nếu packet đến host nhưng không đến ứng dụng, kiểm tra firewall cục bộ, socket reuse, namespace/container và trạng thái tiến trình.

## 12. Những nhầm lẫn thường gặp

- **“Broadcast gửi đến mọi host trên Internet.”** Broadcast IPv4 bị giới hạn trong miền broadcast; router không chuyển tiếp limited broadcast và thường tắt directed broadcast.
- **“IPv6 có broadcast tương tự IPv4.”** IPv6 không có broadcast; multicast đảm nhiệm các chức năng gửi đến nhiều node.
- **“Chỉ cần gửi đến địa chỉ multicast là mọi mạng sẽ chuyển packet.”** Receiver phải tham gia nhóm và hạ tầng phải hỗ trợ membership/routing multicast phù hợp.
- **“Join multicast group là một kết nối UDP.”** Membership chỉ đăng ký nhận nhóm ở tầng IP; UDP vẫn là datagram không kết nối.
- **“UDP multicast bảo đảm mọi receiver nhận cùng một dữ liệu.”** UDP không có ACK/retransmission tích hợp; mỗi receiver có thể gặp mất gói khác nhau.
- **“Cổng UDP xác định nhóm multicast.”** Địa chỉ IP đích xác định nhóm; cổng UDP giúp chọn socket/ứng dụng nhận trên host.
- **“TTL hoặc Hop Limit thay thế firewall.”** Chúng giới hạn phạm vi hop/scope, không xác thực sender và không thay thế ACL hoặc chính sách truy cập.

## Ghi nhớ

Unicast gửi đến một host; broadcast IPv4 gửi đến mọi host trong miền broadcast; multicast gửi đến một nhóm mà receiver chủ động tham gia. IPv6 không có broadcast và dùng multicast cho các chức năng tương ứng. IGMP quản lý membership IPv4, MLD quản lý membership IPv6; để multicast đi qua router cần hạ tầng định tuyến multicast. Địa chỉ IP xác định host/nhóm, còn UDP port chọn socket nhận. UDP không bảo đảm tin cậy hoặc thứ tự cho bất kỳ kiểu phân phối nào, nên ứng dụng cần sequence number, phản hồi unicast hoặc cơ chế phục hồi riêng nếu yêu cầu nghiệp vụ cần.
