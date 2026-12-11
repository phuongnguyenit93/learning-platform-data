# TTL hoặc Hop Limit và phạm vi multicast

Mỗi IP packet có một trường giới hạn số lần chuyển tiếp qua router. Trong IPv4, trường đó tên là **TTL (Time To Live)**; trong IPv6, trường tương đương tên là **Hop Limit**. Dù TTL có tên gợi ý thời gian sống, router không đếm giây. Mỗi router chuyển tiếp packet giảm giá trị này ít nhất một đơn vị; khi giá trị hết, packet bị loại để tránh lưu thông vô hạn trong mạng.

Với UDP, ứng dụng có thể điều chỉnh TTL hoặc Hop Limit của datagram gửi đi qua socket options. Giá trị này đặc biệt hữu ích khi gửi multicast: nó giới hạn phạm vi packet có thể đi qua các router. IPv4 multicast thường dùng multicast TTL và ngưỡng TTL trên interface; IPv6 multicast còn có **scope** được mã hóa trong địa chỉ multicast, chẳng hạn interface-local hoặc link-local. Scope của địa chỉ và Hop Limit của packet là hai giới hạn độc lập.

Bài học này giải thích TTL IPv4, Hop Limit IPv6, ICMP Time Exceeded, cách dùng traceroute để quan sát từng hop, cách đặt socket options và cách kiểm soát phạm vi multicast mà không nhầm TTL với bảo đảm bảo mật hay khoảng cách địa lý.

## 1. TTL và Hop Limit giải quyết vấn đề gì?

IP là giao thức datagram không thiết lập kết nối. Packet có thể đi qua nhiều router, và nếu xảy ra lỗi định tuyến, cấu hình sai hoặc vòng lặp routing, packet có nguy cơ tiếp tục quay vòng trong mạng.

TTL/Hop Limit đặt giới hạn trên cho số lần router chuyển tiếp một packet. Khi packet đến router với giá trị đã hết, router loại packet thay vì chuyển tiếp tiếp. Nhờ vậy, một packet không thể tồn tại vô hạn trong vòng lặp định tuyến.

| Phiên bản IP | Trường | Kích thước | Ý nghĩa khi chuyển tiếp |
|---|---|---:|---|
| IPv4 | TTL | 8 bit | Router giảm giá trị trước khi chuyển tiếp |
| IPv6 | Hop Limit | 8 bit | Router giảm giá trị trước khi chuyển tiếp |

Giá trị ban đầu do host gửi đặt. Các hệ điều hành thường có giá trị mặc định riêng; không nên giả định mọi thiết bị bắt đầu với cùng một TTL. Packet capture ở một điểm giữa đường đi chỉ cho thấy giá trị còn lại tại điểm đó, không nhất thiết là giá trị ban đầu.

### TTL không phải đồng hồ tính bằng giây

Tên Time To Live là di sản lịch sử. Trong cách dùng hiện đại, TTL hoạt động như bộ đếm hop:

- Router chuyển tiếp packet giảm TTL ít nhất một đơn vị.
- Switch lớp 2 thông thường không giảm TTL vì không thực hiện IP forwarding.
- Packet được giao trong cùng host không đi qua router nên không bị giảm bởi hop trung gian.
- TTL/Hop Limit không cho biết thời gian còn lại trước khi packet bị hủy.

Vì vậy, TTL bằng 64 không có nghĩa packet sẽ sống 64 giây. Nó biểu thị giới hạn chuyển tiếp còn lại theo đơn vị hop.

## 2. Router xử lý TTL IPv4 như thế nào?

Khi một router nhận IPv4 packet cần chuyển tiếp:

1. Kiểm tra header và quyết định route/next hop.
2. Kiểm tra TTL.
3. Nếu TTL không đủ để tiếp tục chuyển tiếp, loại packet và thường gửi ICMP Time Exceeded về nguồn.
4. Nếu còn TTL, giảm TTL ít nhất một đơn vị.
5. Cập nhật IPv4 header checksum vì trường TTL nằm trong header được bảo vệ bởi checksum.
6. Chuyển packet sang interface kế tiếp.

Nếu packet đến router với TTL bằng 1, router không thể chuyển tiếp packet thêm một hop. Nó thường loại packet và có thể gửi ICMPv4 Time Exceeded, Type 11 Code 0.

~~~text
Host A            Router 1          Router 2          Host B
  |                  |                  |                |
  |-- TTL=3 -------->|                  |                |
  |                  |-- TTL=2 -------->|                |
  |                  |                  |-- TTL=1 ------>|
  |                  |                  |                |
  |                  |                  |  Giao tại đích |
~~~

Trong ví dụ, Host B nhận packet với TTL còn 1. Nếu còn một router nữa trước Host B, router đó sẽ không thể chuyển tiếp packet với TTL 1.

TTL chỉ được giảm khi router thực sự chuyển tiếp packet. Switch Ethernet chuyển frame trong cùng LAN không làm giảm TTL.

## 3. Hop Limit IPv6 hoạt động tương tự

IPv6 dùng trường **Hop Limit** thay cho TTL. Mỗi router chuyển tiếp IPv6 packet giảm Hop Limit một đơn vị. Nếu giá trị hết, router loại packet và thường gửi ICMPv6 Time Exceeded, Type 3 Code 0.

Khác biệt đáng chú ý so với IPv4:

- Tên trường phản ánh đúng chức năng đếm hop.
- IPv6 base header không có header checksum, nên router không phải cập nhật checksum header sau khi giảm Hop Limit.
- Hop Limit vẫn là trường 8 bit, do nguồn gửi thiết lập.
- Router không được chuyển tiếp packet khi Hop Limit không đủ để tiếp tục.

IPv6 Hop Limit không thay thế các cơ chế định tuyến hay bảo mật. Nó chỉ giới hạn số hop chuyển tiếp. Một packet có Hop Limit lớn vẫn có thể bị firewall, ACL, policy routing hoặc multicast scope ngăn chặn.

## 4. ICMP Time Exceeded cho biết điều gì?

Khi TTL/Hop Limit hết trong lúc chuyển tiếp, router thường gửi một thông báo ICMP về nguồn:

| Loại packet | Thông báo | Type / Code |
|---|---|---|
| IPv4 | ICMP Time Exceeded in Transit | Type 11, Code 0 |
| IPv6 | ICMPv6 Hop Limit Exceeded in Transit | Type 3, Code 0 |

Thông báo thường kèm một phần packet gốc để nguồn nhận diện datagram gây ra lỗi. Ứng dụng và công cụ chẩn đoán có thể dùng thông tin đó để xác định probe nào đã hết TTL.

ICMP Time Exceeded không phải ACK UDP. Nó chỉ nói rằng packet không thể tiếp tục được chuyển tiếp vì giới hạn hop đã hết. Nó không cho biết ứng dụng đích đã nhận hoặc xử lý dữ liệu.

Router có thể lọc hoặc giới hạn tốc độ ICMP. Vì vậy, không nhận được Time Exceeded không nhất thiết có nghĩa packet đã đi qua router thành công; thông báo có thể không được gửi hoặc không đến được nguồn.

## 5. Traceroute dùng TTL/Hop Limit để khám phá đường đi

Traceroute gửi các probe với TTL hoặc Hop Limit tăng dần:

1. Gửi probe đầu tiên với TTL/Hop Limit bằng 1.
2. Router đầu tiên giảm giá trị về 0, loại probe và có thể gửi Time Exceeded.
3. Công cụ ghi nhận địa chỉ router phản hồi và thời gian khứ hồi.
4. Gửi probe tiếp theo với giá trị 2 để đi qua router thứ nhất và hết hạn ở router thứ hai.
5. Tiếp tục tăng giá trị cho đến khi probe đến đích hoặc đạt giới hạn.

~~~text
Probe TTL=1  ---> Router 1 drops ---> ICMP Time Exceeded
Probe TTL=2  ---> Router 1 ---> Router 2 drops ---> ICMP Time Exceeded
Probe TTL=3  ---> Router 1 ---> Router 2 ---> Router 3 ...
~~~

Các công cụ traceroute có thể dùng UDP, ICMP Echo hoặc TCP probe. Với UDP traceroute truyền thống, probe thường gửi đến một cổng đích cao; khi đến host đích mà không có listener, host có thể trả ICMP Port Unreachable. Với TCP traceroute, phản hồi có thể là SYN-ACK hoặc RST tùy cổng và dịch vụ.

Traceroute thường đo RTT từ nguồn đến router phản hồi, không phải độ trễ một chiều chính xác của từng liên kết. Đường về của ICMP có thể khác đường đi của probe.

### Vì sao traceroute có dấu *?

Dấu * thường có nghĩa công cụ không nhận được phản hồi trong thời gian chờ. Nguyên nhân có thể là:

- Router không gửi ICMP Time Exceeded.
- Firewall lọc ICMP hoặc loại probe.
- Router giới hạn tốc độ phản hồi.
- Đường về của ICMP bị mất.
- Probe hoặc phản hồi bị trễ quá timeout.

Một hop không trả lời không chứng minh router đó đang drop toàn bộ traffic. Các hop sau vẫn có thể trả lời nếu router chuyển tiếp probe nhưng không phản hồi ICMP.

## 6. TTL unicast và multicast có mục đích khác nhau

Với unicast, TTL/Hop Limit chủ yếu giới hạn số router mà packet được phép đi qua. Với multicast, giới hạn này còn giúp kiểm soát phạm vi phân phối một nhóm datagram đến nhiều receiver.

Multicast gửi một packet đến địa chỉ nhóm. Router multicast có thể sao chép packet sang các nhánh có receiver đăng ký nhóm, tùy cấu hình routing và membership. TTL hoặc Hop Limit giúp giới hạn packet được phép đi xa đến đâu.

Phạm vi multicast chịu ảnh hưởng của nhiều lớp:

- Địa chỉ multicast và scope của nhóm.
- TTL/Hop Limit của packet.
- TTL threshold trên interface trong IPv4 multicast routing.
- Chính sách multicast routing, firewall và ACL.
- Membership của receiver thông qua IGMP (IPv4) hoặc MLD (IPv6).

Chỉ đặt TTL/Hop Limit không tự tạo membership, không bật multicast routing và không bảo đảm packet đến mọi receiver trong phạm vi.

## 7. IPv4 multicast TTL

IPv4 multicast dùng địa chỉ thuộc dải 224.0.0.0/4. Sender có thể đặt trường TTL của packet multicast để giới hạn phạm vi chuyển tiếp.

Một số quy ước TTL multicast truyền thống thường gặp:

| TTL gửi | Phạm vi quy ước |
|---:|---|
| 0 | Chỉ trong host cục bộ; không được router chuyển tiếp |
| 1 | Mạng cục bộ/link; không qua router |
| 32 | Phạm vi site theo quy ước cũ |
| 64 | Phạm vi vùng theo quy ước cũ |
| 128 | Phạm vi lớn hơn theo quy ước cũ |
| 255 | Giá trị lớn nhất của trường TTL |

Các nhãn site, vùng hay châu lục là quy ước lịch sử, không phải định nghĩa địa lý được bảo đảm. Một mạng có thể đặt ngưỡng TTL khác nhau theo interface; multicast routing và policy mới quyết định packet thực sự đi qua đâu.

IPv4 multicast router có thể cấu hình **TTL threshold** trên interface ra. Packet chỉ được chuyển tiếp qua interface nếu TTL còn lại đáp ứng ngưỡng cấu hình. Nhờ đó, quản trị viên có thể giới hạn một nhóm multicast trong phạm vi mạng nhất định.

Địa chỉ 224.0.0.0/24 được dành cho các giao thức điều khiển trên link cục bộ và không được router multicast chuyển tiếp ra ngoài link theo quy tắc của dải này. TTL lớn không làm thay đổi giới hạn đặc biệt đó.

## 8. IPv6 multicast có scope trong địa chỉ

IPv6 multicast dùng prefix FF00::/8. Scope được mã hóa trong bốn bit thấp của octet thứ hai trong địa chỉ multicast. Scope cho biết vùng mà địa chỉ nhóm có ý nghĩa:

| Giá trị scope | Tên | Ý nghĩa khái quát |
|---:|---|---|
| 1 | Interface-local | Chỉ trong interface cục bộ |
| 2 | Link-local | Trong một link |
| 3 | Realm-local | Trong một realm theo định nghĩa mạng |
| 4 | Admin-local | Trong phạm vi quản trị được cấu hình |
| 5 | Site-local | Trong site; cần lưu ý scope này có định nghĩa và cách triển khai theo chuẩn |
| 8 | Organization-local | Trong phạm vi tổ chức |
| E | Global | Phạm vi toàn cục |

Các giá trị khác có thể được dành riêng hoặc chưa được gán; hãy tham chiếu chuẩn IPv6 multicast khi thiết kế địa chỉ nhóm.

Ví dụ:

- FF01::1: all-nodes multicast trong interface-local scope.
- FF02::1: all-nodes multicast trong link-local scope.
- FF02::1:FFxx:xxxx: dạng solicited-node multicast dùng trong Neighbor Discovery.

Scope của địa chỉ là giới hạn phạm vi nhóm. Hop Limit của packet là giới hạn số router mà packet có thể đi qua. Một địa chỉ link-local không trở thành global chỉ vì sender đặt Hop Limit lớn.

### Scope và Hop Limit là hai lớp độc lập

Giả sử sender gửi đến một nhóm IPv6 có scope link-local (FF02). Dù Hop Limit được đặt 64, router vẫn không chuyển tiếp nhóm link-local ra ngoài link. Ngược lại, địa chỉ có global scope vẫn có thể bị giới hạn bởi Hop Limit nhỏ hoặc bởi chính sách multicast routing.

Do đó:

- Scope của địa chỉ xác định vùng hợp lệ của nhóm.
- Hop Limit giới hạn số hop chuyển tiếp của packet.
- Multicast routing và firewall quyết định việc chuyển tiếp có được phép hay không.

## 9. Đặt TTL cho UDP multicast IPv4

Trên POSIX/Linux, IP_MULTICAST_TTL đặt TTL cho datagram multicast gửi từ socket IPv4. Ví dụ:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>

int fd = socket(AF_INET, SOCK_DGRAM, 0);
if (fd == -1) {
    /* Xử lý lỗi */
}

unsigned char multicast_ttl = 16;
if (setsockopt(fd, IPPROTO_IP, IP_MULTICAST_TTL,
               &multicast_ttl, sizeof(multicast_ttl)) == -1) {
    /* Xử lý lỗi */
}
~~~

Giá trị 16 là ví dụ, không phải cấu hình khuyến nghị chung. Chọn TTL theo phạm vi mạng cần thiết và policy multicast của tổ chức. Trên Linux, đối số của IP_MULTICAST_TTL là một unsigned char; một số nền tảng có khác biệt API, vì vậy cần kiểm tra tài liệu hệ điều hành mục tiêu.

IP_MULTICAST_TTL ảnh hưởng datagram multicast đi ra từ socket. Để đặt TTL cho IPv4 unicast, socket option thường dùng là IP_TTL với giá trị kiểu int:

~~~c
int unicast_ttl = 64;
setsockopt(fd, IPPROTO_IP, IP_TTL,
           &unicast_ttl, sizeof(unicast_ttl));
~~~

Không nhầm IP_MULTICAST_TTL với IP_TTL: một tùy chọn dành cho multicast, tùy chọn kia đặt TTL IP cho traffic unicast theo socket.

## 10. Đặt Hop Limit cho UDP multicast IPv6

IPv6 dùng IPV6_MULTICAST_HOPS để đặt Hop Limit của multicast datagram:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>

int fd6 = socket(AF_INET6, SOCK_DGRAM, 0);
if (fd6 == -1) {
    /* Xử lý lỗi */
}

int multicast_hops = 8;
if (setsockopt(fd6, IPPROTO_IPV6, IPV6_MULTICAST_HOPS,
               &multicast_hops, sizeof(multicast_hops)) == -1) {
    /* Xử lý lỗi */
}
~~~

Để đặt Hop Limit cho IPv6 unicast, dùng IPV6_UNICAST_HOPS:

~~~c
int unicast_hops = 32;
setsockopt(fd6, IPPROTO_IPV6, IPV6_UNICAST_HOPS,
           &unicast_hops, sizeof(unicast_hops));
~~~

Các giá trị là ví dụ. Socket options này nhận giá trị kiểu int trên các API IPv6 phổ biến. Cần kiểm tra giá trị trả về của setsockopt() và tài liệu nền tảng cụ thể.

## 11. Chọn interface gửi multicast

Một máy có thể có nhiều interface: Ethernet, Wi-Fi, VPN, loopback hoặc interface ảo. Khi gửi multicast, ứng dụng đôi khi cần chỉ định interface ra để tránh packet đi nhầm mạng.

Với IPv4, IP_MULTICAST_IF chọn interface gửi multicast. API có thể dùng địa chỉ IPv4 cục bộ để xác định interface:

~~~c
struct in_addr local_interface;
inet_pton(AF_INET, "192.0.2.10", &local_interface);

setsockopt(fd, IPPROTO_IP, IP_MULTICAST_IF,
           &local_interface, sizeof(local_interface));
~~~

Với IPv6, IPV6_MULTICAST_IF thường nhận interface index:

~~~c
unsigned int ifindex = 3; /* Ví dụ; lấy index thực tế từ hệ thống */
setsockopt(fd6, IPPROTO_IPV6, IPV6_MULTICAST_IF,
           &ifindex, sizeof(ifindex));
~~~

Interface index có thể lấy bằng API if_nametoindex() từ tên interface. Không nên hard-code index giữa các máy vì thứ tự interface có thể khác nhau.

Việc chọn interface, TTL/Hop Limit và địa chỉ nhóm cần nhất quán. Nếu sender chọn đúng TTL nhưng gửi ra interface không có multicast routing hoặc receiver, packet vẫn không đến nơi mong muốn.

## 12. Multicast loopback không phải TTL

Socket option IP_MULTICAST_LOOP (IPv4) hoặc IPV6_MULTICAST_LOOP (IPv6) điều khiển việc multicast packet do socket gửi có được loop back đến các socket phù hợp trên cùng host hay không.

Đây là một khái niệm khác với TTL/Hop Limit:

- TTL/Hop Limit giới hạn số hop router được phép đi qua.
- Multicast loopback quyết định host gửi có nhận lại packet multicast cục bộ hay không.
- Interface option chọn interface phát packet.
- Group membership quyết định socket nào đăng ký nhận nhóm.

Tắt multicast loopback không làm packet biến mất khỏi mạng và cũng không giới hạn phạm vi router. Đặt TTL bằng 0 không giống với tắt loopback; TTL 0 giới hạn việc chuyển tiếp ở tầng IP, còn loopback là hành vi giao packet lại trong host.

## 13. Receiver phải tham gia multicast group

Đặt địa chỉ đích multicast và TTL đúng chưa đủ để một ứng dụng nhận được datagram. Receiver thường phải tham gia nhóm:

- IPv4 dùng IGMP để báo membership cho mạng.
- IPv6 dùng MLD, dựa trên ICMPv6, để báo membership.
- Ứng dụng dùng socket options như IP_ADD_MEMBERSHIP hoặc IPV6_JOIN_GROUP để yêu cầu kernel tham gia nhóm.

Ví dụ IPv4:

~~~c
struct ip_mreq membership = {0};
inet_pton(AF_INET, "239.1.2.3", &membership.imr_multiaddr);
membership.imr_interface.s_addr = htonl(INADDR_ANY);

if (setsockopt(fd, IPPROTO_IP, IP_ADD_MEMBERSHIP,
               &membership, sizeof(membership)) == -1) {
    /* Xử lý lỗi */
}
~~~

Ví dụ IPv6:

~~~c
struct ipv6_mreq membership6 = {0};
inet_pton(AF_INET6, "ff02::1234", &membership6.ipv6mr_multiaddr);
membership6.ipv6mr_interface = ifindex;

if (setsockopt(fd6, IPPROTO_IPV6, IPV6_JOIN_GROUP,
               &membership6, sizeof(membership6)) == -1) {
    /* Xử lý lỗi */
}
~~~

Các ví dụ giả định socket đã được tạo và interface index/địa chỉ phù hợp. Khi kết thúc nhận nhóm, ứng dụng có thể dùng IP_DROP_MEMBERSHIP hoặc IPV6_LEAVE_GROUP.

Membership chỉ đăng ký receiver trên interface tương ứng. Để multicast đi qua router, mạng còn cần multicast routing và policy cho phép. TTL/Hop Limit không thay thế IGMP/MLD hoặc cấu hình router.

## 14. Chọn giá trị TTL/Hop Limit theo yêu cầu

Không nên chọn TTL lớn nhất theo thói quen. Hãy xác định receiver nằm ở đâu và packet cần đi qua bao nhiêu router:

1. Nếu chỉ cần giao tiếp trong cùng host, dùng loopback hoặc phạm vi cục bộ phù hợp.
2. Nếu cần trong cùng link, dùng multicast link-local và TTL/Hop Limit không cho packet đi qua router.
3. Nếu cần qua một số router nội bộ, phối hợp TTL/Hop Limit với multicast routing và ngưỡng interface.
4. Nếu cần qua nhiều site, thiết kế scope, routing và policy quản trị rõ ràng; không dựa vào con số TTL như ranh giới bảo mật.
5. Đặt giá trị nhỏ nhất đáp ứng topology và kiểm thử từ từng receiver cần hỗ trợ.

Với IPv6 multicast, chọn scope của địa chỉ trước rồi đặt Hop Limit phù hợp. Với IPv4 multicast, chọn TTL và ngưỡng TTL theo cấu hình multicast routing. Trong cả hai trường hợp, ACL/firewall vẫn cần bảo vệ traffic.

TTL/Hop Limit không phải cơ chế xác thực hay mã hóa. Một host khác trong phạm vi vẫn có thể nhận packet nếu tham gia nhóm và policy cho phép. Dữ liệu nhạy cảm cần bảo vệ bằng cơ chế xác thực và mã hóa ở tầng phù hợp.

## 15. Quan sát TTL và Hop Limit trong packet capture

Wireshark có thể hiển thị trường TTL/Hop Limit trong IP header. Một số display filter hữu ích:

~~~text
ip.ttl
ipv6.hlim
icmp.type == 11
icmpv6.type == 3
ip.dst == 239.1.2.3
ipv6.dst == ff02::1234
~~~

Khi kiểm tra:

1. Xác định packet là IPv4 hay IPv6.
2. Đọc TTL hoặc Hop Limit hiện tại.
3. So sánh cùng một probe tại các điểm capture khác nhau nếu có.
4. Kiểm tra ICMP Time Exceeded khi probe hết giới hạn.
5. Với multicast, đọc địa chỉ nhóm, scope, interface và membership.
6. Kiểm tra router có chuyển tiếp packet hay policy/TTL threshold chặn packet.

Trên Linux, tcpdump có thể bắt UDP và ICMP:

~~~bash
sudo tcpdump -ni any 'udp or icmp or icmp6'
~~~

Để xem chi tiết header, có thể dùng verbose output hoặc ghi PCAP rồi mở bằng Wireshark:

~~~bash
sudo tcpdump -ni eth0 -vv -s 0 -w /tmp/udp-ttl-multicast.pcap 'udp or icmp or icmp6'
~~~

Tên interface chỉ là ví dụ. Bắt gói trên any có thể hiển thị cùng packet ở nhiều điểm logic tùy cấu hình; khi đo TTL qua hop, cần xác định chính xác vị trí capture.

## 16. Tình huống thực tế

### UDP multicast chỉ dùng trong một LAN

Ứng dụng phát thông báo trạng thái đến nhóm IPv4 multicast. Sender đặt multicast TTL bằng 1 để router không chuyển packet ra ngoài link. Receiver trên cùng LAN tham gia nhóm bằng IGMP. Nếu receiver không nhận được, cần kiểm tra membership, switch snooping, interface gửi và firewall; tăng TTL không sửa được lỗi socket chưa join group.

### Multicast nội bộ qua nhiều router

Một hệ thống phân phối dữ liệu trong nhiều subnet. Sender cần TTL đủ để packet đi qua các router được phép, đồng thời router multicast phải có route và TTL threshold phù hợp. Quản trị viên có thể đặt ngưỡng interface để ngăn nhóm đi ra ngoài phạm vi nội bộ. TTL chỉ là một lớp giới hạn; ACL và multicast routing policy vẫn cần thiết.

### IPv6 link-local multicast

Ứng dụng gửi đến FF02::1234. Địa chỉ có link-local scope nên packet chỉ có ý nghĩa trên link tương ứng. Sender cần chọn interface index phù hợp. Đặt Hop Limit cao không cho phép router chuyển tiếp nhóm link-local ra ngoài link.

### Traceroute dừng ở một router

Probe với TTL tăng dần nhận Time Exceeded ở các hop đầu, sau đó một router không trả lời. Có thể router đó lọc hoặc giới hạn ICMP nhưng vẫn chuyển tiếp traffic. So sánh các probe tiếp theo và kiểm tra từ nhiều điểm giúp tránh kết luận nhầm rằng router làm mất toàn bộ traffic.

### Packet multicast đi quá xa

Một sender vô tình dùng TTL multicast cao và mạng có multicast routing liên site. Packet đến những receiver ngoài dự kiến. Cần giảm TTL, kiểm tra ngưỡng interface, giới hạn routing/ACL và xem xét scope multicast. Không dùng TTL như biện pháp bảo mật duy nhất.

## 17. Những hiểu lầm thường gặp

- **TTL đếm thời gian bằng giây:** không đúng trong cách dùng hiện đại; nó giới hạn số lần chuyển tiếp qua router.
- **Switch lớp 2 giảm TTL:** không đúng với switch chuyển tiếp frame Ethernet thông thường; router IP mới giảm TTL/Hop Limit khi forwarding.
- **TTL bằng 1 nghĩa packet không đến được host khác:** không đúng. Host ở cùng link có thể nhận packet; router không thể chuyển tiếp nó thêm hop.
- **TTL lớn bảo đảm packet đến đích:** không đúng. Route, firewall, lỗi link và policy vẫn có thể chặn packet.
- **TTL multicast xác định chính xác site hoặc khoảng cách địa lý:** không đúng. Các mức site/vùng là quy ước cũ; topology và ngưỡng router quyết định phạm vi thực tế.
- **IPv6 Hop Limit và multicast scope là một trường:** không đúng. Scope nằm trong địa chỉ multicast; Hop Limit nằm trong IPv6 header.
- **Đặt Hop Limit lớn sẽ làm địa chỉ link-local đi qua router:** không đúng. Scope link-local vẫn giới hạn nhóm trên link.
- **Tắt multicast loopback đồng nghĩa packet không rời host:** không đúng. Loopback điều khiển việc giao lại packet cho socket cục bộ; interface và routing quyết định packet ra mạng.
- **Chỉ cần đặt TTL là receiver sẽ nhận multicast:** không đúng. Receiver cần tham gia nhóm và mạng phải hỗ trợ chuyển tiếp multicast nếu qua router.
- **TTL là ranh giới bảo mật:** không đúng. Dùng firewall, ACL, xác thực và mã hóa cho các yêu cầu bảo vệ.

## 18. Ghi nhớ

- IPv4 dùng TTL; IPv6 dùng Hop Limit. Cả hai là bộ đếm hop 8 bit, không phải bộ đếm giây.
- Router giảm TTL/Hop Limit khi chuyển tiếp packet; khi hết, packet bị loại và có thể tạo ICMP Time Exceeded.
- IPv4 báo Time Exceeded bằng ICMP Type 11 Code 0; IPv6 dùng ICMPv6 Type 3 Code 0.
- Traceroute tăng TTL/Hop Limit để khám phá các router trên đường đi; dấu sao có thể do ICMP bị lọc hoặc giới hạn tốc độ.
- IPv4 multicast dùng TTL và có thể kết hợp TTL threshold trên interface để giới hạn phạm vi.
- Các mức TTL multicast như 1, 32, 64, 128 là quy ước tham khảo, không phải ranh giới địa lý hay bảo mật được bảo đảm.
- IPv6 multicast mã hóa scope trong địa chỉ FF00::/8; interface-local, link-local, admin-local, site-local, organization-local và global có phạm vi khác nhau.
- IPv6 multicast scope và Hop Limit là hai giới hạn độc lập.
- IP_MULTICAST_TTL/IP_TTL điều khiển IPv4; IPV6_MULTICAST_HOPS/IPV6_UNICAST_HOPS điều khiển IPv6.
- IP_MULTICAST_IF và IPV6_MULTICAST_IF chọn interface gửi; IP_MULTICAST_LOOP và IPV6_MULTICAST_LOOP điều khiển loopback cục bộ.
- Receiver cần join group qua IGMP/MLD và socket membership; multicast routing/policy phải cho phép nếu packet đi qua router.
- Khi chẩn đoán, kết hợp packet capture, ICMP, interface, membership và cấu hình multicast routing; không dựa vào TTL đơn lẻ.

Khi gửi UDP multicast, hãy chọn scope của nhóm, interface và TTL/Hop Limit theo phạm vi receiver thực sự cần. TTL/Hop Limit giới hạn số hop; scope IPv6 giới hạn vùng của địa chỉ nhóm; membership và multicast routing quyết định ai nhận được packet. Phối hợp các lớp này giúp tránh phát multicast vượt phạm vi mà vẫn giữ được khả năng chẩn đoán bằng ICMP và traceroute.
