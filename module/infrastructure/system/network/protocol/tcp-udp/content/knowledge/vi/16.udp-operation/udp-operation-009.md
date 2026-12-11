# Broadcast IPv4, multicast IPv6 và phạm vi truyền

UDP cho phép ứng dụng gửi datagram đến một địa chỉ đích mà không cần thiết lập kết nối trước. Với IPv4, ứng dụng có thể gửi đến địa chỉ **broadcast** để nhắm đến mọi host trong một mạng con hoặc trên liên kết cục bộ. IPv6 không có broadcast; thay vào đó, IPv6 dùng **multicast** để gửi một packet đến các host đã tham gia một nhóm multicast.

Broadcast và multicast đều có thể hữu ích cho discovery, thông báo trong mạng cục bộ hoặc phân phối một luồng dữ liệu đến nhiều receiver. Tuy nhiên, chúng có phạm vi khác nhau, cách quản lý membership khác nhau và không tự cung cấp bảo đảm giao nhận. UDP vẫn không xác nhận datagram đã đến từng host, không tự truyền lại khi mất và không bảo đảm thứ tự giữa các datagram.

Sau bài học, bạn có thể:

- Tính địa chỉ broadcast của một subnet IPv4 và phân biệt limited broadcast với directed broadcast.
- Giải thích vì sao broadcast thường bị giới hạn trong một broadcast domain.
- Mô tả cách IPv6 dùng multicast thay cho broadcast và đọc được scope trong địa chỉ multicast.
- Nhận biết các nhóm IPv6 phổ biến như all-nodes, all-routers và solicited-node multicast.
- Giải thích vai trò của IGMP, MLD, multicast snooping và multicast routing.
- Gửi/nhận UDP broadcast IPv4 và tham gia nhóm UDP multicast IPv6 bằng socket.
- Chẩn đoán vấn đề do interface, firewall, membership, VLAN, TTL/hop limit hoặc cấu hình router.

## 1. Unicast, broadcast và multicast

Địa chỉ đích quyết định tập receiver mà một packet hướng đến:

| Kiểu truyền | Ý nghĩa | Ví dụ |
|---|---|---|
| Unicast | Một sender gửi đến một địa chỉ đích cụ thể | UDP từ một máy khách đến một máy chủ |
| Broadcast | Sender gửi đến mọi host trong phạm vi broadcast được xác định | IPv4 broadcast đến các host trong một subnet |
| Multicast | Sender gửi đến một nhóm; các receiver quan tâm tham gia nhóm đó | IPv6 multicast đến các node đã join group |

Với unicast, địa chỉ đích chỉ định một endpoint. Với broadcast, mọi host trong broadcast domain có thể nhận packet ở tầng liên kết, sau đó IP stack và firewall quyết định có đưa datagram lên ứng dụng hay không. Với multicast, packet được gửi đến một địa chỉ nhóm; mạng có thể phân phối đến các đoạn có receiver đã tham gia nhóm.

```text
Unicast:       Sender ---------> Receiver A

Broadcast:     Sender ---------> Host A
                    |----------> Host B
                    |----------> Host C
                    |----------> Host D

Multicast:     Sender ---------> Member A
                    |----------> Member B
                    |----------> Member C
                               Host D không tham gia group
                               nên không cần nhận luồng multicast
```

Broadcast và multicast không phải cơ chế tin cậy. Nếu một receiver mất datagram, UDP không tự gửi lại. Nếu ứng dụng cần xác nhận từng receiver, phát hiện receiver vắng mặt hoặc đảm bảo mọi node nhận cùng một thông điệp, ứng dụng phải xây dựng cơ chế phù hợp ở tầng trên.

## 2. IPv4 broadcast và broadcast domain

IPv4 hỗ trợ địa chỉ broadcast. Khi datagram được gửi đến địa chỉ broadcast của một subnet, packet có thể được phân phối đến tất cả host trong subnet đó. Trên Ethernet, broadcast IPv4 thường được đóng gói trong frame có địa chỉ MAC đích `FF:FF:FF:FF:FF:FF`.

Một **broadcast domain** là phạm vi mạng lớp 2 mà broadcast frame được chuyển tiếp. Router thường ngăn broadcast lớp 2 đi qua ranh giới giữa các mạng IP/VLAN. Vì vậy, broadcast trong một VLAN thường không tự xuất hiện ở VLAN khác.

### 2.1. Tính địa chỉ broadcast của subnet

Với subnet IPv4 thông thường, địa chỉ broadcast subnet được tạo bằng cách đặt tất cả bit host thành 1, giữ nguyên các bit network. Ví dụ:

- Network: `192.0.2.0/24`.
- Subnet mask: `255.255.255.0`.
- Các bit host: 8 bit cuối.
- Broadcast address: `192.0.2.255`.

```text
Network:          11000000.00000000.00000010.00000000
Subnet mask:      11111111.11111111.11111111.00000000
Broadcast:        11000000.00000000.00000010.11111111
                  192.0.2.255
```

Địa chỉ broadcast không phải địa chỉ host thông thường trong subnet `/24`. Các host thường dùng những địa chỉ còn lại trong subnet, ngoại trừ network address và broadcast address theo quy tắc subnet IPv4 truyền thống.

Ví dụ với `198.51.100.64/26`:

- Subnet mask: `255.255.255.192`.
- Kích thước block: 64 địa chỉ.
- Network address: `198.51.100.64`.
- Broadcast address: `198.51.100.127`.
- Dải host thông thường: `198.51.100.65` đến `198.51.100.126`.

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu minh họa. Trong mạng thật, phải tính theo prefix và subnet mask thực tế của interface gửi.

### 2.2. Limited broadcast: `255.255.255.255`

`255.255.255.255` là địa chỉ **limited broadcast**. Nó chỉ có ý nghĩa trong liên kết cục bộ và router không chuyển tiếp packet có đích này sang mạng khác. Địa chỉ này hữu ích khi host chưa biết đầy đủ cấu hình mạng hoặc cần broadcast trong local link theo một quy trình như DHCP.

Limited broadcast không chỉ định subnet cụ thể. Vì thế, nó không phải cách gửi một thông báo broadcast qua nhiều router hoặc đến một mạng ở xa.

### 2.3. Directed broadcast: broadcast của một subnet cụ thể

**Directed broadcast** là địa chỉ broadcast được tính từ prefix của một mạng đích. Ví dụ, `192.0.2.255` là directed broadcast của `192.0.2.0/24`. Về mặt địa chỉ, nó xác định tất cả host trong subnet đó.

Router có thể được cấu hình để chuyển tiếp directed broadcast đến subnet đích, nhưng việc này thường bị tắt mặc định vì rủi ro khuếch đại lưu lượng và tấn công kiểu Smurf. Chỉ bật forwarding khi có yêu cầu mạng rõ ràng, kiểm soát được nguồn gửi và đã đánh giá rủi ro.

Phân biệt hai dạng:

| Loại | Địa chỉ ví dụ | Phạm vi |
|---|---|---|
| Limited broadcast | `255.255.255.255` | Local link; không được router forward |
| Directed broadcast | `192.0.2.255` với subnet `192.0.2.0/24` | Nhắm đến toàn bộ host của subnet được chỉ định; router thường không forward mặc định |

### 2.4. Trường hợp subnet đặc biệt

Không nên áp dụng máy móc quy tắc “địa chỉ cuối là broadcast” cho mọi prefix. Với IPv4 `/31` trên liên kết point-to-point, RFC 3021 cho phép sử dụng cả hai địa chỉ làm địa chỉ host ở liên kết đó; không dành riêng một địa chỉ broadcast subnet theo cách subnet thông thường. Với `/32`, prefix chỉ một địa chỉ host/route và không có dải host/broadcast theo cách subnet thông thường.

## 3. Broadcast ở tầng IP và Ethernet

Trong mạng Ethernet, một IPv4 broadcast thường được gửi bằng frame có MAC đích tất cả bit bằng 1 (`FF:FF:FF:FF:FF:FF`). Switch trong cùng VLAN chuyển tiếp frame broadcast đến các cổng thuộc broadcast domain, trừ các cổng hoặc chính sách bị giới hạn bởi cấu hình.

Khi frame đến host, card mạng và IP stack tiếp nhận packet; firewall và ứng dụng còn quyết định có xử lý datagram hay không. Vì vậy, gửi broadcast không bảo đảm mọi ứng dụng trên mọi host đều nhận được dữ liệu.

Broadcast có thể tạo tải đáng kể nếu gửi thường xuyên hoặc đến mạng có nhiều host. Mọi host trong broadcast domain có thể phải xử lý frame ở mức nào đó, kể cả khi ứng dụng không quan tâm nội dung. Broadcast storm hoặc broadcast quá mức có thể ảnh hưởng hiệu năng mạng.

Router phân chia broadcast domain. Limited broadcast không được forward. Directed broadcast có thể được router chuyển tiếp nếu bật rõ ràng, nhưng thường bị tắt vì nguy cơ khuếch đại lưu lượng. Nếu cần phân phối dữ liệu qua nhiều subnet, multicast routing hoặc một dịch vụ phân phối ở tầng ứng dụng thường phù hợp hơn.

## 4. IPv6 không có broadcast

IPv6 loại bỏ địa chỉ broadcast. Các chức năng trước đây thường dùng broadcast được thực hiện bằng multicast hoặc các cơ chế khám phá khác. Ví dụ, Neighbor Discovery dùng multicast thay cho ARP broadcast của IPv4.

IPv6 multicast address nằm trong prefix `FF00::/8`. Một địa chỉ multicast chỉ định một nhóm receiver. Node nhận tham gia nhóm phù hợp; mạng có thể dùng thông tin membership để chuyển packet đến những đoạn có receiver.

Không nên xem multicast IPv6 là “broadcast đổi tên”. Multicast cho phép chọn một nhóm cụ thể và có scope xác định. Ví dụ `ff02::1` là nhóm all-nodes trên một link, còn một nhóm ứng dụng khác chỉ được nhận bởi node đã tham gia nhóm đó.

## 5. Cấu trúc địa chỉ IPv6 multicast

Địa chỉ IPv6 multicast có cấu trúc tổng quát:

```text
+--------+---------+---------+------------------------------+
|  0xFF  | Flags   |  Scope  | Group ID                     |
| 8 bit  | 4 bit   | 4 bit   | 112 bit                      |
+--------+---------+---------+------------------------------+
```

- Byte đầu tiên là `FF`.
- Trường Flags mô tả các cờ của địa chỉ multicast.
- Trường Scope cho biết phạm vi mà packet multicast được phép hoạt động.
- Group ID xác định nhóm multicast cụ thể trong phạm vi đó.

Một số scope thường gặp:

| Giá trị scope | Tên | Phạm vi khái quát |
|---:|---|---|
| `1` | Interface-local | Chỉ trong một interface; không được chuyển tiếp ra interface khác |
| `2` | Link-local | Trong một link; router không forward ra link khác |
| `4` | Admin-local | Phạm vi được quản trị viên xác định |
| `5` | Site-local | Trong site theo cấu hình/định nghĩa quản trị |
| `8` | Organization-local | Trong phạm vi tổ chức |
| `E` | Global | Phạm vi toàn cục, tùy cấu hình multicast routing |

Các scope còn lại có quy tắc dành riêng hoặc được xác định trong các tiêu chuẩn liên quan. Không nên suy ra rằng một địa chỉ có scope lớn hơn chắc chắn được forward: mạng vẫn cần multicast routing và chính sách cho phép.

### 5.1. Các nhóm IPv6 quan trọng

| Địa chỉ | Tên/ý nghĩa | Ghi chú |
|---|---|---|
| `ff02::1` | All Nodes | Tất cả node IPv6 trên link; scope 2 |
| `ff02::2` | All Routers | Các router IPv6 trên link; scope 2 |
| `ff02::1:ff00:0/104` | Solicited-node multicast prefix | Dùng để tạo nhóm solicited-node cho địa chỉ unicast/anycast |

Mỗi địa chỉ unicast hoặc anycast IPv6 được liên kết với một solicited-node multicast address được tạo từ 24 bit thấp của địa chỉ đó. Neighbor Discovery dùng nhóm này để tìm node sở hữu địa chỉ, thay cho ARP broadcast trong IPv4.

Ví dụ, nếu địa chỉ unicast kết thúc bằng 24 bit `0x123456`, solicited-node multicast tương ứng có dạng `ff02::1:ff12:3456`. Nhiều địa chỉ unicast có thể cùng ánh xạ vào một solicited-node group do chỉ dùng 24 bit thấp; node vẫn kiểm tra địa chỉ đích đầy đủ khi xử lý Neighbor Solicitation.

## 6. Scope và giới hạn lan truyền của multicast

Scope trong IPv6 multicast là một phần của địa chỉ. Nó giúp giới hạn packet trong phạm vi cần thiết:

- Interface-local chỉ tồn tại trên một interface.
- Link-local không được router chuyển tiếp sang link khác.
- Site-local và organization-local yêu cầu hạ tầng và chính sách phù hợp để xác định ranh giới.
- Global scope có thể được định tuyến multicast qua nhiều mạng nếu mạng hỗ trợ.

Với nhóm `ff02::1234`, scope `2` nghĩa là multicast link-local. Sender phải chọn interface phù hợp; receiver trên cùng link có thể tham gia nhóm. Router không forward packet này sang link khác.

Địa chỉ multicast không tự tạo đường đi. Nếu muốn truyền một nhóm qua nhiều subnet, mạng cần multicast routing và các router phải biết nơi có receiver. Chỉ đặt địa chỉ đích có scope rộng không đủ để packet tự đi qua router.

## 7. Quản lý membership: IGMP và MLD

Mạng cần biết subnet hoặc link nào có receiver đang quan tâm đến một multicast group. Các giao thức quản lý membership phổ biến là:

- **IGMP (Internet Group Management Protocol):** quản lý membership multicast IPv4 giữa host và router trên local network.
- **MLD (Multicast Listener Discovery):** thực hiện vai trò tương tự cho IPv6, dựa trên ICMPv6.

Host gửi membership report khi tham gia hoặc duy trì nhóm theo quy tắc giao thức. Router multicast và switch có hỗ trợ snooping dùng thông tin này để quyết định cổng nào cần nhận lưu lượng multicast.

### 7.1. IGMP snooping và MLD snooping

Switch Ethernet có thể theo dõi IGMP/MLD control messages để biết cổng nào có receiver tham gia một group. Từ đó, switch chỉ chuyển multicast đến các cổng quan tâm thay vì flood mọi cổng trong VLAN.

Nếu snooping hoạt động sai hoặc querier không có mặt khi thiết kế mạng yêu cầu, membership state có thể hết hạn và multicast bị chuyển tiếp không đúng. Tùy cấu hình, switch có thể flood multicast như một biện pháp dự phòng hoặc loại lưu lượng mà receiver cần.

### 7.2. Multicast routing

Muốn truyền multicast qua nhiều subnet, router cần hỗ trợ multicast routing và có thông tin về receiver ở các nhánh mạng. Các cơ chế như PIM có thể được dùng để xây dựng cây phân phối multicast. Đây là cấu hình mạng riêng, không tự có chỉ vì ứng dụng gửi UDP đến địa chỉ multicast.

Với scope link-local, router không forward packet sang link khác. Với scope lớn hơn, việc forward còn phụ thuộc multicast routing, membership và chính sách của tổ chức.

## 8. Ánh xạ multicast IPv6 sang Ethernet MAC

Khi IPv6 multicast đi trên Ethernet, địa chỉ IPv6 multicast được ánh xạ sang MAC multicast bắt đầu bằng `33:33`. Bốn byte cuối của địa chỉ IPv6 multicast được dùng làm bốn byte cuối của MAC:

```text
IPv6 multicast:  ff02::1:ff12:3456
MAC multicast:   33:33:ff:12:34:56
```

Đây là ánh xạ 32 bit cuối, không phải ánh xạ một-một. Nhiều IPv6 multicast group có thể cùng ánh xạ đến một MAC multicast Ethernet. NIC hoặc IP stack vẫn kiểm tra địa chỉ IPv6 multicast đầy đủ để quyết định packet có thuộc group mà node quan tâm hay không.

IPv4 multicast Ethernet dùng MAC prefix `01:00:5e` và ánh xạ 23 bit thấp của địa chỉ multicast IPv4. Tương tự, ánh xạ có thể trùng giữa các group IPv4 khác nhau.

IPv4 broadcast Ethernet dùng MAC đích `FF:FF:FF:FF:FF:FF`; điều này khác với multicast MAC có prefix riêng.

## 9. Gửi UDP broadcast IPv4 bằng socket

Ứng dụng gửi UDP broadcast IPv4 cần bật tùy chọn `SO_BROADCAST` trên socket gửi. Nếu không bật, hệ điều hành thường từ chối gửi đến địa chỉ broadcast.

### Sender

```python
import socket

PORT = 37020
BROADCAST_ADDRESS = "192.0.2.255"  # Thay bằng broadcast của subnet lab

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.sendto(b"service-discovery", (BROADCAST_ADDRESS, PORT))
sock.close()
```

`192.0.2.255` chỉ là địa chỉ minh họa thuộc dải tài liệu. Trong lab, thay bằng broadcast address thật của subnet đang dùng. Không gửi broadcast đến một mạng không thuộc quyền quản trị của bạn.

### Receiver

```python
import socket

PORT = 37020

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))

while True:
    data, peer = sock.recvfrom(2048)
    print(f"from {peer}: {data!r}")
```

Receiver bind vào `0.0.0.0` để lắng nghe trên các IPv4 interface phù hợp. Firewall cục bộ, firewall mạng, VLAN và cấu hình host vẫn có thể ngăn datagram đến ứng dụng. Việc sender gửi thành công chỉ có nghĩa datagram được socket cục bộ chấp nhận để gửi; nó không xác nhận mọi host đã nhận.

### Lưu ý khi thiết kế broadcast discovery

- Dùng cổng và định dạng thông điệp được tài liệu hóa rõ ràng.
- Thêm identifier, version và giới hạn kích thước payload để receiver kiểm tra.
- Không gửi broadcast liên tục với tần suất cao.
- Có timeout và cơ chế xử lý khi một số host không phản hồi.
- Nếu cần phản hồi, mỗi receiver nên gửi unicast về sender để tránh nhiều host cùng broadcast phản hồi gây bão lưu lượng.
- Không dựa vào broadcast để vượt qua router hoặc VLAN.

## 10. Gửi và nhận UDP multicast IPv6

Để nhận multicast IPv6, socket thường phải tham gia nhóm bằng `IPV6_JOIN_GROUP` (trên một số API còn có tên `IPV6_ADD_MEMBERSHIP`). Với nhóm link-local, phải chọn đúng interface. Sender cũng cần chọn interface và đặt scope ID trong địa chỉ đích khi gửi.

Ví dụ dưới đây dùng group minh họa `ff02::1234` và port `37020`. Thay `eth0` bằng tên interface IPv6 thực tế trên máy; trên Windows, tên interface có thể khác và có thể lấy interface index từ công cụ hệ điều hành.

### Receiver

```python
import socket
import struct

GROUP = "ff02::1234"
PORT = 37020
INTERFACE = "eth0"

ifindex = socket.if_nametoindex(INTERFACE)
group_bin = socket.inet_pton(socket.AF_INET6, GROUP)

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("::", PORT))

# ipv6_mreq = 16-byte group address + native unsigned interface index
mreq = group_bin + struct.pack("@I", ifindex)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_JOIN_GROUP, mreq)

while True:
    data, peer = sock.recvfrom(2048)
    print(f"from {peer}: {data!r}")
```

`SO_REUSEADDR` thường được dùng trong ví dụ receiver multicast để nhiều socket có thể bind cùng port theo chính sách của hệ điều hành. Hành vi chia datagram giữa nhiều socket phụ thuộc nền tảng và các tùy chọn socket; không nên mặc định mọi tiến trình cùng bind sẽ đều nhận một bản sao. Nếu ứng dụng cần phân phối cho nhiều tiến trình, hãy kiểm tra semantics của hệ điều hành hoặc dùng một tiến trình nhận rồi phân phối nội bộ.

### Sender

```python
import socket

GROUP = "ff02::1234"
PORT = 37020
INTERFACE = "eth0"

ifindex = socket.if_nametoindex(INTERFACE)

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, ifindex)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)

# Scope ID = interface index for a link-local multicast destination.
sock.sendto(b"multicast-announcement", (GROUP, PORT, 0, ifindex))
sock.close()
```

Hop limit 1 giữ packet trong link cục bộ; địa chỉ `ff02` vốn đã có link-local scope. Sender và receiver phải chọn interface trên cùng link. Ví dụ này minh họa API socket; các tên interface, quyền truy cập và hỗ trợ multicast phụ thuộc hệ điều hành.

## 11. So sánh broadcast IPv4 và multicast IPv6

| Đặc điểm | IPv4 broadcast | IPv6 multicast |
|---|---|---|
| Địa chỉ | `255.255.255.255` hoặc directed broadcast của subnet | Prefix `FF00::/8` |
| Receiver | Mọi host trong broadcast domain có thể nhận ở tầng mạng | Node tham gia group phù hợp; một số nhóm well-known có membership mặc định |
| Phạm vi | Local broadcast domain; directed broadcast chỉ forward nếu router cho phép | Scope trong địa chỉ, ví dụ interface/link/site/organization/global |
| Router | Limited broadcast không forward; directed broadcast thường bị tắt | Chỉ forward khi scope và multicast routing cho phép |
| Membership | Không có group membership như multicast | MLD quản lý listener membership |
| Switch | Flood broadcast trong VLAN theo cơ chế L2 | Có thể dùng MLD snooping để giới hạn cổng nhận |
| UDP socket | Sender cần `SO_BROADCAST` | Receiver join group; sender chọn interface/scope phù hợp |
| Rủi ro | Có thể tạo tải cho mọi host trong broadcast domain | Có thể phân phối có chọn lọc, nhưng cấu hình membership/routing phức tạp hơn |

IPv4 cũng hỗ trợ multicast và dùng IGMP; IPv6 dùng multicast rộng rãi hơn vì không có broadcast. Bảng tập trung vào hai cách truyền được nêu trong bài.

## 12. Phạm vi, TTL và Hop Limit

IPv4 packet có trường **TTL (Time To Live)**; router giảm TTL khi forward packet. Với multicast IPv4, TTL thường được dùng để giới hạn khoảng cách lan truyền. TTL bằng 1 thường giữ packet trong mạng cục bộ; các địa chỉ multicast link-local đặc biệt như `224.0.0.0/24` không được router forward theo quy tắc riêng.

IPv6 dùng **Hop Limit** với chức năng tương tự trong việc giới hạn số hop. Địa chỉ multicast `ff02::/16` có scope link-local; packet không được router chuyển tiếp sang link khác. Sender thường đặt hop limit phù hợp với scope và chính sách mạng.

TTL/Hop Limit không phải cơ chế membership. Một packet có TTL hoặc Hop Limit đủ lớn vẫn không đến được receiver nếu router không bật multicast routing hoặc không có đường phân phối group. Ngược lại, scope link-local giới hạn packet bất kể ứng dụng mong muốn gửi xa hơn.

## 13. Bảo mật và vận hành

Broadcast và multicast có thể làm lộ dữ liệu đến nhiều host hơn dự kiến nếu ứng dụng gửi nội dung nhạy cảm. UDP không xác thực người gửi; địa chỉ nguồn có thể bị giả mạo trong một số môi trường. Ứng dụng discovery không nên tin mọi datagram broadcast hoặc multicast nhận được.

Các biện pháp thiết kế:

- Chỉ gửi thông tin cần thiết, tránh chứa token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm.
- Xác thực phản hồi hoặc dùng cơ chế mật mã khi thông điệp ảnh hưởng đến quyết định bảo mật.
- Kiểm tra version, message type, độ dài và giới hạn kích thước trước khi xử lý.
- Rate-limit packet gửi và xử lý packet nhận để tránh bị lạm dụng làm tăng tải.
- Dùng firewall, VLAN và multicast scope để giới hạn nơi lưu lượng được phép xuất hiện.
- Với discovery, không để một datagram giả mạo có thể tự động kích hoạt thao tác nhạy cảm.

Broadcast có nguy cơ bị lạm dụng làm amplification nếu dịch vụ nhận một request nhỏ rồi gửi phản hồi lớn đến địa chỉ giả mạo. Directed broadcast forwarding thường bị tắt một phần để giảm nguy cơ này. Multicast cũng có thể tạo tải lớn nếu sender phát tốc độ cao hoặc group membership/routing được cấu hình quá rộng.

## 14. Chẩn đoán khi UDP broadcast hoặc multicast không đến nơi

Hãy kiểm tra từ phạm vi địa chỉ đến socket ứng dụng:

1. **Xác nhận loại địa chỉ:** IPv4 broadcast có đúng subnet không? IPv6 multicast có prefix `FF` và scope phù hợp không?
2. **Xác nhận interface:** sender gửi qua interface nào? Receiver join multicast trên interface nào? Với link-local IPv6, hai đầu phải ở cùng link.
3. **Kiểm tra cổng UDP:** sender và receiver dùng cùng port đích; receiver bind đúng địa chỉ/interface.
4. **Kiểm tra tùy chọn socket:** IPv4 sender đã bật `SO_BROADCAST` chưa? IPv6 receiver đã join đúng group bằng interface index chưa?
5. **Kiểm tra firewall:** host firewall và network firewall có cho phép UDP đến cổng đó không?
6. **Kiểm tra VLAN/broadcast domain:** broadcast IPv4 không tự vượt qua router; hai host có thực sự cùng subnet/VLAN không?
7. **Kiểm tra membership:** IGMP/MLD report có được gửi và switch snooping có ghi nhận đúng cổng không?
8. **Kiểm tra multicast routing:** nếu group cần qua subnet, router có bật multicast routing và scope/hop limit có cho phép không?
9. **Bắt gói ở nhiều điểm:** capture tại sender, switch mirror/TAP và receiver để xác định packet biến mất ở đâu.
10. **Kiểm tra ứng dụng:** nếu packet đến host nhưng không đến socket, kiểm tra bind address, port conflict, socket membership, buffer và logic nhận.

### Wireshark display filter

| Filter | Mục đích |
|---|---|
| `udp` | Hiển thị datagram UDP |
| `ip.dst == 255.255.255.255` | Tìm IPv4 limited broadcast |
| `ip.dst == 192.0.2.255` | Ví dụ tìm directed broadcast của `192.0.2.0/24` |
| `ip.dst == 224.0.0.0/4` | Lọc dải địa chỉ IPv4 multicast `224.0.0.0/4` bằng ký pháp prefix CIDR trong display filter |
| `ipv6.dst == ff02::1` | Tìm IPv6 all-nodes link-local multicast |
| `ipv6.dst == ff02::2` | Tìm IPv6 all-routers link-local multicast |
| `ipv6.dst == ff02::1234` | Ví dụ tìm group multicast của lab |
| `udp.port == 37020` | Ví dụ lọc port UDP của bài lab |

Với capture filter (BPF), cú pháp khác display filter. Ví dụ capture filter `udp port 37020` giới hạn packet UDP theo port; muốn lọc địa chỉ broadcast hoặc multicast cụ thể, dùng cú pháp BPF phù hợp với phiên bản libpcap và IP version. Không trộn cú pháp display filter với capture filter.

## 15. Ví dụ phân tích một tình huống

Một ứng dụng discovery gửi UDP broadcast đến `192.0.2.255:37020`. Máy A nhận được packet nhưng máy B trong cùng tòa nhà không nhận.

Không nên kết luận ngay UDP bị mất. Hãy kiểm tra:

- Máy A và B có cùng subnet/VLAN không? “Cùng tòa nhà” không có nghĩa cùng broadcast domain.
- Sender có tính đúng broadcast address theo prefix của interface không?
- Máy B có firewall chặn UDP port 37020 không?
- Receiver trên B có bind wildcard hoặc đúng interface không?
- Switch có port isolation, VLAN ACL hoặc storm control không?
- Capture tại NIC của B có thấy frame broadcast đến không?

Nếu capture ở switch cho thấy frame được flood đến VLAN nhưng NIC của B không thấy, kiểm tra switch port, VLAN membership hoặc NIC filtering. Nếu NIC thấy packet nhưng ứng dụng không nhận, kiểm tra firewall, socket bind và tiến trình nhận.

Một tình huống IPv6 khác: sender gửi đến `ff02::1234` nhưng receiver ở subnet khác không nhận. Đây là hành vi đúng nếu scope link-local: router không forward packet ra link khác. Muốn phân phối group qua nhiều subnet, cần một thiết kế multicast có scope rộng hơn, multicast routing và membership phù hợp.

## 16. Bài thực hành

1. **Tính broadcast IPv4:** với subnet `198.51.100.64/26`, xác định subnet mask, network address, broadcast address và dải host. Giải thích vì sao `198.51.100.127` là directed broadcast của subnet này.
2. **So sánh limited và directed broadcast:** trong một lab IPv4, gửi đến `255.255.255.255` và broadcast subnet. Capture tại hai host cùng VLAN rồi ghi lại khác biệt. Không thử forward directed broadcast qua router mạng sản xuất.
3. **Quan sát Ethernet broadcast:** dùng Wireshark xem MAC đích của frame IPv4 broadcast và so sánh với frame unicast.
4. **Thử IPv6 all-nodes:** trên một link lab, quan sát packet gửi đến `ff02::1`. Xác định interface và scope; không kỳ vọng router forward packet sang link khác.
5. **Join IPv6 multicast group:** chạy receiver Python tham gia `ff02::1234`, sender gửi datagram đến group với interface index đúng. Xác nhận receiver trên cùng link nhận được packet.
6. **Kiểm tra membership:** quan sát MLD report hoặc bảng MLD snooping trên thiết bị lab nếu có quyền truy cập. Tắt/bật receiver để thấy membership thay đổi theo thời gian.
7. **Chẩn đoán phạm vi:** gửi group link-local từ một subnet và kiểm tra capture ở subnet khác. Giải thích vì sao packet không được router chuyển tiếp.

Chỉ thực hiện bài lab trên mạng bạn kiểm soát. Không phát broadcast hoặc multicast tốc độ cao trên mạng dùng chung; dùng payload nhỏ, tần suất thấp và dừng sender sau khi hoàn tất.

## 17. Những nhầm lẫn thường gặp

- **“IPv6 có địa chỉ broadcast tương đương `255.255.255.255`.”** Không đúng. IPv6 không có broadcast; dùng multicast cho các chức năng tương ứng.
- **“Mọi multicast đều đến mọi host.”** Không đúng. Chỉ node tham gia group phù hợp mới là receiver dự kiến; một số nhóm well-known có membership mặc định.
- **“IPv4 directed broadcast luôn được router forward.”** Không đúng. Router thường tắt forwarding directed broadcast mặc định vì lý do bảo mật.
- **“Broadcast có thể tự đi qua VLAN hoặc router.”** Không đúng. Broadcast lớp 2 bị giới hạn trong broadcast domain; limited broadcast không được router forward.
- **“Địa chỉ `ff02::1` có thể đi qua router.”** Không. Scope 2 là link-local và router không forward sang link khác.
- **“Chỉ đặt multicast group là packet sẽ đến nhiều subnet.”** Không. Cần membership, multicast routing và chính sách scope phù hợp.
- **“IGMP và MLD là giao thức truyền payload ứng dụng.”** Không. Chúng quản lý membership multicast; payload UDP được truyền riêng.
- **“Multicast đảm bảo mọi member nhận đúng một bản sao.”** Không. UDP không bảo đảm delivery, thứ tự hoặc loại bỏ mọi bản sao.
- **“UDP `sendto()` thành công chứng minh receiver đã nhận.”** Không. Nó chỉ cho biết dữ liệu đã được chấp nhận để gửi ở phía cục bộ.
- **“Một địa chỉ broadcast cuối subnet luôn dùng được cho mọi prefix.”** Không. `/31` point-to-point và `/32` có quy tắc riêng.
- **“TTL/Hop Limit thay thế membership.”** Không. Chúng giới hạn phạm vi/hop; membership và multicast routing vẫn cần thiết.

## 18. Kiểm tra mức độ nắm vững

Trước khi chuyển sang hoạt động UDP tiếp theo, hãy tự trả lời:

- [ ] Unicast, broadcast và multicast khác nhau ở tập receiver như thế nào?
- [ ] Làm thế nào tính broadcast address từ một subnet IPv4?
- [ ] Limited broadcast và directed broadcast khác nhau ra sao?
- [ ] Vì sao broadcast thường không vượt qua router hoặc VLAN?
- [ ] IPv6 dùng cơ chế nào thay cho broadcast?
- [ ] Prefix và scope trong địa chỉ IPv6 multicast cho biết điều gì?
- [ ] `ff02::1`, `ff02::2` và solicited-node multicast dùng cho mục đích nào?
- [ ] IGMP và MLD quản lý thông tin gì?
- [ ] IGMP/MLD snooping giúp switch phân phối multicast như thế nào?
- [ ] Vì sao multicast qua nhiều subnet cần multicast routing?
- [ ] Sender và receiver cần cấu hình socket ra sao cho UDP broadcast IPv4 và multicast IPv6?
- [ ] Làm thế nào phân biệt lỗi phạm vi, membership, firewall và ứng dụng bằng packet capture?

Bạn đã nắm vững chủ đề khi có thể tính đúng broadcast IPv4, giải thích IPv6 multicast scope, thiết lập socket UDP phù hợp và chẩn đoán được vì sao datagram chỉ đến một số host hoặc chỉ hoạt động trong một link.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Broadcast | Gửi đến mọi host trong broadcast domain hoặc subnet được xác định |
| Limited broadcast | IPv4 address `255.255.255.255`, chỉ có ý nghĩa trên local link |
| Directed broadcast | Địa chỉ có tất cả bit host bằng 1 của một subnet IPv4 cụ thể |
| Broadcast domain | Phạm vi lớp 2 mà broadcast frame được chuyển tiếp |
| Multicast | Gửi đến một nhóm receiver đã tham gia hoặc được cấu hình nhận group |
| IPv6 multicast | Địa chỉ có prefix `FF00::/8`; IPv6 dùng multicast thay cho broadcast |
| Scope | Trường trong IPv6 multicast address giới hạn phạm vi packet |
| All-nodes group | IPv6 group `ff02::1`, mọi node trên link |
| Solicited-node multicast | Nhóm IPv6 được tạo từ 24 bit thấp của địa chỉ unicast/anycast, dùng trong Neighbor Discovery |
| IGMP | Giao thức quản lý membership multicast IPv4 |
| MLD | Giao thức quản lý listener membership multicast IPv6 |
| Snooping | Switch quan sát IGMP/MLD để chỉ chuyển multicast đến các cổng có receiver |
| Multicast routing | Cơ chế router phân phối multicast qua nhiều subnet |
| Hop Limit / TTL | Trường giới hạn số hop của packet IPv6/IPv4 |
