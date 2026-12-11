# Join, leave và giao diện mạng của nhóm multicast

UDP multicast cho phép một nguồn gửi một datagram tới một địa chỉ nhóm; nhiều máy đã tham gia nhóm có thể nhận bản sao của datagram đó. Ứng dụng quản lý việc tham gia và rời nhóm bằng các tùy chọn socket. Một membership luôn gắn với nhóm multicast và giao diện mạng cụ thể, vì vậy chọn đúng interface là phần quan trọng của cấu hình.

Gọi join không tạo kết nối tin cậy với từng thành viên. Nó yêu cầu hệ điều hành nhận lưu lượng của nhóm trên một giao diện và tham gia cơ chế quản lý membership của mạng. Với IPv4, host và router trao đổi IGMP; với IPv6, cơ chế tương ứng là MLD. Khi ứng dụng rời nhóm hoặc đóng socket, hệ điều hành cập nhật membership cục bộ và có thể gửi thông báo cần thiết cho mạng.

Bài học này trình bày cách join/leave nhóm multicast, chọn interface nhận và gửi, cấu hình socket UDP và chẩn đoán khi multicast không tới được ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Nhận biết địa chỉ multicast IPv4 và IPv6.
- Phân biệt bind socket với join một multicast group.
- Join và leave nhóm IPv4 bằng IP_ADD_MEMBERSHIP và IP_DROP_MEMBERSHIP.
- Join và leave nhóm IPv6 bằng IPV6_JOIN_GROUP và IPV6_LEAVE_GROUP.
- Chọn giao diện mạng cụ thể thay vì phụ thuộc vào route mặc định.
- Cấu hình interface gửi, TTL hoặc hop limit cho multicast.
- Giải thích vai trò của IGMP, MLD, multicast snooping và multicast routing.
- Kiểm tra membership và lưu lượng bằng công cụ hệ điều hành, tcpdump và Wireshark.

## 1. Địa chỉ multicast và membership

Multicast là mô hình một-nhiều hoặc nhiều-nhiều. Một datagram gửi tới địa chỉ nhóm có thể được phân phối tới các giao diện mạng đã đăng ký nhận nhóm đó. Mạng không cần tạo một bản unicast riêng ở tầng ứng dụng cho từng người nhận.

Các dải địa chỉ cơ bản:

| Phiên bản IP | Dải multicast | Đặc điểm |
|---|---|---|
| IPv4 | 224.0.0.0/4 | Địa chỉ từ 224.0.0.0 đến 239.255.255.255. |
| IPv6 | ff00::/8 | Địa chỉ bắt đầu bằng ff; scope nằm trong các bit của địa chỉ. |

Không phải mọi địa chỉ trong dải multicast đều dùng được tùy ý. Một số nhóm IPv4 dành cho giao thức trên liên kết cục bộ; một số dải được dành cho phạm vi tổ chức hoặc mục đích đặc biệt. Với IPv6, scope xác định phạm vi phân phối, ví dụ link-local chỉ trong một liên kết. Hãy chọn nhóm theo quy hoạch địa chỉ của mạng và ứng dụng.

**Membership** là việc một host thông báo rằng nó muốn nhận lưu lượng của một nhóm trên một interface. Một membership thông thường có thể được hiểu qua bộ ba:

- Socket đang yêu cầu nhận.
- Địa chỉ nhóm multicast.
- Giao diện mạng mà membership áp dụng.

Vì vậy, hai socket trên cùng một máy có thể tham gia cùng nhóm, hoặc một socket có thể tham gia cùng một nhóm trên các interface khác nhau nếu hệ điều hành và API cho phép. Membership không phải một phiên kết nối giữa người gửi và người nhận.

## 2. Bind khác với join

Hai thao tác này giải quyết hai phần khác nhau của việc nhận UDP multicast:

- **bind()** gắn socket với địa chỉ cục bộ và cổng UDP mà ứng dụng muốn nhận.
- **join group** đăng ký nhận datagram có địa chỉ đích là nhóm multicast trên interface được chọn.

Ví dụ, một ứng dụng nghe nhóm 239.10.20.30 tại cổng 5000 thường thực hiện:

1. Tạo UDP socket.
2. Bật tùy chọn chia sẻ địa chỉ/cổng phù hợp với nền tảng nếu nhiều listener cần dùng cùng cổng.
3. Bind socket vào cổng 5000, thường dùng địa chỉ wildcard 0.0.0.0.
4. Join nhóm 239.10.20.30 trên interface nhận.
5. Gọi recvfrom() hoặc recvmsg() để nhận datagram.

Bind vào wildcard không tự động join tất cả multicast group. Ngược lại, join một nhóm không thay thế việc bind vào cổng UDP mà ứng dụng cần nghe.

Sơ đồ:

~~~text
UDP socket
    |
    +---- bind(0.0.0.0, 5000)
    |          |
    |          +---- nhận datagram UDP tới cổng 5000
    |
    +---- join(239.10.20.30, interface eth0)
               |
               +---- nhận lưu lượng nhóm trên eth0
~~~

Địa chỉ wildcard giúp socket nhận trên các địa chỉ IPv4 cục bộ phù hợp với cổng đã bind. Membership mới là thao tác đăng ký nhận nhóm cụ thể. Chi tiết phân phối giữa nhiều socket cùng bind một cổng có thể khác nhau giữa hệ điều hành; cần kiểm tra hành vi SO_REUSEADDR hoặc tùy chọn tương đương trên nền tảng triển khai.

## 3. Join và leave nhóm IPv4

Trong API socket IPv4, hai tùy chọn phổ biến là:

- IP_ADD_MEMBERSHIP: tham gia một nhóm multicast trên interface.
- IP_DROP_MEMBERSHIP: rời membership đã tham gia.

Thông tin membership IPv4 truyền vào socket option thường gồm địa chỉ nhóm và địa chỉ IPv4 của interface. Trên nhiều hệ điều hành, cấu trúc tương ứng là ip_mreq. Một số nền tảng có phần mở rộng cho phép chỉ định interface bằng index.

Ví dụ Python nhận multicast trên một interface IPv4:

~~~python
import socket

GROUP = "239.10.20.30"
PORT = 5000
INTERFACE_IP = "192.0.2.20"  # địa chỉ IPv4 của interface nhận

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
membership = (
    socket.inet_aton(GROUP) +
    socket.inet_aton(INTERFACE_IP)
)

joined = False

try:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", PORT))
    sock.setsockopt(
        socket.IPPROTO_IP,
        socket.IP_ADD_MEMBERSHIP,
        membership
    )
    joined = True

    while True:
        payload, source = sock.recvfrom(65535)
        print("Received", len(payload), "bytes from", source, payload)
except KeyboardInterrupt:
    pass
finally:
    try:
        if joined:
            sock.setsockopt(
                socket.IPPROTO_IP,
                socket.IP_DROP_MEMBERSHIP,
                membership
            )
    finally:
        sock.close()
~~~

Trong ví dụ:

- GROUP là địa chỉ multicast IPv4.
- PORT là cổng UDP của ứng dụng.
- INTERFACE_IP là địa chỉ IPv4 đang được gán cho interface muốn nhận multicast.
- IP_ADD_MEMBERSHIP yêu cầu kernel tham gia nhóm trên interface đó.
- IP_DROP_MEMBERSHIP rời đúng membership đã đăng ký.
- close() giải phóng socket; khi socket đóng, kernel cũng thu hồi các membership gắn với socket.

Dùng địa chỉ interface cụ thể giúp tránh phụ thuộc vào interface mà hệ điều hành chọn làm mặc định. Không sao chép địa chỉ ví dụ 192.0.2.20 vào mạng thật; hãy thay bằng địa chỉ được gán trên máy nhận.

Trên Linux có thể chọn interface bằng index qua cấu trúc ip_mreqn trong một số API socket. Đây là phần mở rộng nền tảng, không phải cấu trúc portable của mọi hệ điều hành. Nếu ứng dụng cần chạy đa nền tảng, hãy kiểm tra tài liệu của hệ điều hành và thư viện đang dùng.

### Chọn interface khi gửi IPv4 multicast

Sender cũng có thể chọn interface gửi bằng IP_MULTICAST_IF. TTL multicast giới hạn số hop router mà datagram IPv4 có thể đi qua; đặt TTL thấp giúp giới hạn phạm vi phân phối.

~~~python
import socket

GROUP = "239.10.20.30"
PORT = 5000
OUTGOING_INTERFACE_IP = "192.0.2.10"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)

sock.setsockopt(
    socket.IPPROTO_IP,
    socket.IP_MULTICAST_IF,
    socket.inet_aton(OUTGOING_INTERFACE_IP)
)
sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)

try:
    sock.sendto(b"sensor update", (GROUP, PORT))
finally:
    sock.close()
~~~

TTL bằng 1 thường giới hạn datagram trong liên kết IP cục bộ vì router không chuyển tiếp datagram có TTL đã hết. TTL không phải cơ chế xác thực và cũng không bảo đảm firewall hoặc switch sẽ cho phép lưu lượng. Phạm vi multicast còn phụ thuộc loại địa chỉ nhóm và cấu hình mạng.

Tùy chọn IP_MULTICAST_LOOP điều khiển việc sender có nhận bản sao multicast do chính máy gửi phát ra hay không. Mặc định thường bật loopback; chỉ tắt khi ứng dụng có lý do rõ ràng và đã kiểm tra tác động tới các socket cục bộ.

## 4. Join và leave nhóm IPv6

IPv6 dùng địa chỉ multicast bắt đầu bằng ff. API socket cung cấp IPV6_JOIN_GROUP để tham gia và IPV6_LEAVE_GROUP để rời nhóm. Trên một số nền tảng, IPV6_ADD_MEMBERSHIP và IPV6_DROP_MEMBERSHIP là tên alias tương ứng.

Membership IPv6 cần địa chỉ nhóm 128 bit và interface index. Index xác định interface cục bộ, ví dụ Ethernet hoặc Wi-Fi. Interface index đặc biệt quan trọng với nhóm link-local vì cùng một địa chỉ nhóm có thể tồn tại trên nhiều liên kết.

Ví dụ Python trên hệ điều hành hỗ trợ socket IPv6:

~~~python
import socket
import struct

GROUP = "ff02::1234"
PORT = 5000
INTERFACE_NAME = "eth0"

interface_index = socket.if_nametoindex(INTERFACE_NAME)
group_binary = socket.inet_pton(socket.AF_INET6, GROUP)

membership = struct.pack("@16sI", group_binary, interface_index)

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_UDP)

join_option = getattr(
    socket,
    "IPV6_JOIN_GROUP",
    None
)
leave_option = getattr(
    socket,
    "IPV6_LEAVE_GROUP",
    None
)

if join_option is None:
    join_option = socket.IPV6_ADD_MEMBERSHIP
if leave_option is None:
    leave_option = socket.IPV6_DROP_MEMBERSHIP

joined = False

try:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("::", PORT))
    sock.setsockopt(socket.IPPROTO_IPV6, join_option, membership)
    joined = True

    while True:
        payload, source = sock.recvfrom(65535)
        print("Received", len(payload), "bytes from", source)
except KeyboardInterrupt:
    pass
finally:
    try:
        if joined:
            sock.setsockopt(socket.IPPROTO_IPV6, leave_option, membership)
    finally:
        sock.close()
~~~

Cấu trúc membership IPv6 ở đây gồm 16 byte địa chỉ nhóm và interface index. Cách đóng gói native phụ thuộc ABI của nền tảng; với ứng dụng đa nền tảng, cần xác minh định dạng cấu trúc mà hệ điều hành và runtime yêu cầu.

Với địa chỉ ff02::, scope là link-local. Khi gửi tới nhóm đó, địa chỉ đích cần kèm scope/interface index, ví dụ tuple đích trong Python có dạng (GROUP, PORT, 0, interface_index). Nếu bỏ interface scope, hệ điều hành có thể không biết phải gửi datagram ra liên kết nào.

IPv6 sender chọn interface đi bằng IPV6_MULTICAST_IF và giới hạn hop bằng IPV6_MULTICAST_HOPS. Không dùng TTL IPv4 cho socket IPv6.

## 5. IGMP và MLD: thông báo membership trên mạng

Socket option join/leave cập nhật trạng thái membership ở host. Để router và switch biết có người nhận multicast trên một liên kết, mạng sử dụng các giao thức quản lý membership.

**IGMP (Internet Group Management Protocol)** được dùng với IPv4. Host gửi membership report để báo rằng nó muốn nhận nhóm. Router multicast trên liên kết theo dõi report và query để biết nhóm nào còn thành viên. IGMPv2 có thông báo leave; router có thể gửi group-specific query để xác định còn host nào quan tâm. IGMPv3 bổ sung khả năng lọc theo nguồn, cho phép host chỉ định muốn nhận hoặc loại trừ lưu lượng từ các source cụ thể.

**MLD (Multicast Listener Discovery)** là cơ chế tương ứng cho IPv6, hoạt động trên ICMPv6. MLDv1 và MLDv2 quản lý listener; MLDv2 hỗ trợ lọc nguồn tương tự mô hình source-specific multicast.

Các giao thức này không phải handshake giữa sender và từng receiver. Chúng giúp router trên liên kết biết có listener cho nhóm. Ứng dụng gọi IP_ADD_MEMBERSHIP hoặc IPV6_JOIN_GROUP; kernel và network stack xử lý thông điệp quản lý membership cần thiết.

Một switch có IGMP/MLD snooping quan sát các thông điệp membership để chỉ chuyển tiếp multicast tới những cổng có người nhận. Snooping là chức năng của switch lớp 2, khác với IGMP/MLD ở host-router. Một số mạng cần IGMP/MLD querier để duy trì trạng thái snooping; nếu querier không hoạt động đúng, entry membership có thể hết hạn và lưu lượng bị ngừng chuyển tiếp.

## 6. Rời nhóm và vòng đời membership

Khi ứng dụng không còn cần dữ liệu của nhóm, nó nên rời membership:

- IPv4 dùng IP_DROP_MEMBERSHIP với đúng nhóm và interface đã join.
- IPv6 dùng IPV6_LEAVE_GROUP hoặc tùy chọn alias phù hợp.
- Đóng socket cũng giải phóng membership thuộc socket đó.

Leave có phạm vi cục bộ: ứng dụng yêu cầu kernel ngừng nhận nhóm qua membership tương ứng. Trên mạng, router và switch cập nhật trạng thái theo các thông điệp IGMP/MLD và bộ định thời của chúng. Vì có thể còn host khác đang tham gia cùng nhóm trên liên kết, router không nhất thiết ngừng chuyển tiếp nhóm ngay khi một ứng dụng leave.

Hãy lưu lại thông tin membership đã tạo để có thể leave chính xác. Đừng dựng lại interface address hoặc interface index theo route hiện tại khi rời nhóm; route có thể đã thay đổi. Nên giữ cặp group/interface đã dùng lúc join.

Một quy trình quản lý vòng đời:

~~~text
Tạo UDP socket
      |
      v
Bind cổng nhận
      |
      v
Join(group, interface)
      |
      v
Nhận và xử lý datagram
      |
      v
Ngừng nhận nhóm
      |
      v
Leave(group, interface)
      |
      v
Đóng socket
~~~

Nếu chương trình có nhiều nhóm, hãy lưu danh sách membership theo từng socket. Khi chỉ bỏ một nhóm, đừng đóng socket nếu nó vẫn cần nhận các nhóm khác. Ngược lại, nếu socket đã đóng, không cần gọi leave sau đó vì kernel đã giải phóng membership của socket.

## 7. Multicast qua nhiều interface và nhiều subnet

Máy có thể có nhiều interface: Ethernet, Wi-Fi, VPN, loopback hoặc interface ảo. Route mặc định không nhất thiết là interface phù hợp cho multicast. Một host có thể join group trên Ethernet nhưng sender lại gửi qua Wi-Fi; khi đó sender và receiver đang dùng hai đường khác nhau.

Các điểm cần kiểm tra:

- Interface nhận có địa chỉ phù hợp và đang ở trạng thái hoạt động không?
- Membership đã được join trên đúng interface chưa?
- Sender có chọn đúng outgoing interface không?
- TTL IPv4 hoặc hop limit IPv6 có đủ cho phạm vi mạng mong muốn không?
- Router có bật multicast routing và có tuyến cho nhóm không?
- Firewall, ACL hoặc switch snooping có chặn lưu lượng không?

Join nhóm trên một interface không tự làm cho multicast được chuyển tiếp giữa các subnet. Muốn phân phối qua router, mạng cần cấu hình multicast routing, ví dụ giao thức PIM hoặc cơ chế tương ứng của hạ tầng. TTL/hop limit và phạm vi địa chỉ cũng phải cho phép datagram đi qua các router.

Một ứng dụng không nên mặc định rằng nhóm multicast có thể đi qua Internet công cộng. Multicast toàn cục không được hỗ trợ rộng rãi theo cách mà unicast IP thông thường được hỗ trợ. Thiết kế triển khai cần dựa vào phạm vi mạng thực tế.

## 8. Source-specific multicast

Trong mô hình multicast bất kỳ nguồn nào, receiver đăng ký một group và có thể nhận datagram từ nhiều sender phát tới nhóm đó. Trong **Source-Specific Multicast (SSM)**, receiver muốn nhận lưu lượng của một cặp nguồn và nhóm, thường ký hiệu (S,G).

IPv4 SSM thường dùng dải 232.0.0.0/8; IPv6 có phạm vi SSM được xác định theo quy hoạch địa chỉ tương ứng. IGMPv3 và MLDv2 hỗ trợ báo cáo bộ lọc nguồn. API socket cho phép cấu hình membership có lọc nguồn trên các nền tảng hỗ trợ, ví dụ các tùy chọn như IP_ADD_SOURCE_MEMBERSHIP hoặc các API tương ứng.

SSM hữu ích khi ứng dụng biết chính xác nguồn nào được phép gửi luồng multicast. Nó giảm việc nhận lưu lượng không cần thiết từ các sender khác, nhưng không thay thế xác thực mật mã. Một địa chỉ nguồn IP không phải bằng chứng danh tính đáng tin cậy.

Không phải mọi hệ điều hành hoặc thư viện đều cung cấp cùng một tập socket option cho SSM. Hãy kiểm tra khả năng hỗ trợ trước khi chọn thiết kế phụ thuộc vào source filtering.

## 9. Chẩn đoán membership và lưu lượng

Nếu ứng dụng không nhận được multicast, cần kiểm tra từng lớp thay vì chỉ nhìn vào recvfrom().

### Kiểm tra interface và membership

Trên Linux, có thể xem địa chỉ multicast của interface:

~~~bash
ip maddr show dev eth0
~~~

Xem interface và địa chỉ:

~~~bash
ip addr show dev eth0
~~~

Trên Windows, có thể kiểm tra các nhóm đã tham gia:

~~~powershell
netsh interface ipv4 show joins
netsh interface ipv6 show joins
~~~

Các lệnh này giúp xác nhận host có membership trên interface dự kiến. Kết quả có thể hiển thị thêm nhóm hệ thống mà ứng dụng không trực tiếp join.

### Bắt gói

Bắt lưu lượng IPv4 IGMP và UDP tới cổng ứng dụng:

~~~bash
sudo tcpdump -ni eth0 'igmp or udp port 5000'
~~~

Với IPv6, bắt ICMPv6 và UDP:

~~~bash
sudo tcpdump -ni eth0 'icmp6 or udp port 5000'
~~~

Trong Wireshark, một số display filter hữu ích:

| Filter | Mục đích |
|---|---|
| igmp | Hiển thị thông điệp IGMP của IPv4. |
| mld | Hiển thị thông điệp MLD nếu phiên bản Wireshark hỗ trợ trường này. |
| udp.port == 5000 | Hiển thị UDP datagram có cổng nguồn hoặc đích 5000. |
| ip.dst == 239.10.20.30 | Lọc datagram IPv4 gửi tới group cụ thể. |
| ipv6.dst == ff02::1234 | Lọc datagram IPv6 gửi tới group cụ thể. |

Khi phân tích, kiểm tra lần lượt:

1. Host có gửi IGMP membership report hoặc MLD report sau khi ứng dụng join không?
2. Datagram multicast có xuất hiện trên interface nhận không?
3. Địa chỉ đích và UDP port có khớp cấu hình receiver không?
4. Sender có phát trên interface dự kiến và đặt TTL/hop limit phù hợp không?
5. Nếu lưu lượng qua router, multicast routing và ACL có cho phép nhóm đó không?
6. Nếu switch bật snooping, có querier và entry membership hợp lệ không?

Capture trên máy gửi chỉ chứng minh gói xuất hiện ở điểm capture đó. Nó không chứng minh switch hoặc router đã chuyển tiếp tới receiver. Nếu có thể, bắt gói tại sender, receiver và các điểm trung gian để xác định đoạn mất lưu lượng.

## 10. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Socket bind thành công nhưng không nhận multicast | Chưa join group | Kiểm tra IP_ADD_MEMBERSHIP hoặc IPV6_JOIN_GROUP. |
| Join thành công nhưng không có datagram | Chọn sai interface hoặc sender gửi interface khác | Kiểm tra interface address/index ở hai đầu. |
| Nhận được trong cùng subnet nhưng không qua router | Chưa cấu hình multicast routing hoặc TTL/hop limit quá thấp | Kiểm tra router, multicast route và phạm vi nhóm. |
| Chỉ nhận được một lúc rồi mất | Membership hoặc snooping entry hết hạn; querier không hoạt động | Kiểm tra IGMP/MLD query và switch snooping. |
| Nhận datagram từ nhóm nhưng ứng dụng không giải mã được | Sai port, format payload hoặc datagram bị cắt | Kiểm tra UDP header, buffer size và parser. |
| Join báo lỗi | Địa chỉ không phải multicast, interface không tồn tại hoặc interface address sai | Kiểm tra group và interface cụ thể. |
| IPv6 link-local group không hoạt động | Thiếu interface index/scope | Chọn đúng interface cho join và địa chỉ đích. |

Một số lưu ý vận hành:

- Gọi setsockopt() join trước khi bắt đầu vòng nhận để giảm nguy cơ bỏ lỡ datagram đầu tiên.
- Bật SO_REUSEADDR trước bind nếu mô hình triển khai cần nhiều listener dùng cùng cổng; kiểm tra khác biệt giữa hệ điều hành.
- Không dùng địa chỉ multicast dành cho giao thức điều khiển liên kết cục bộ cho dữ liệu ứng dụng tùy ý.
- Đặt TTL/hop limit rõ ràng thay vì phụ thuộc mặc định.
- Dùng buffer nhận đủ lớn và kiểm tra truncation nếu payload có thể lớn.
- Giới hạn tốc độ gửi và kích thước datagram; multicast không loại bỏ nguy cơ tắc nghẽn hoặc mất gói.

## 11. Những nhầm lẫn thường gặp

- **Bind vào cổng UDP là đã join multicast.** Sai; bind chọn địa chỉ/cổng cục bộ, join đăng ký group/interface.
- **Join một group nghĩa là mọi interface đều nhận group đó.** Sai; membership gắn với interface cụ thể hoặc interface được hệ điều hành chọn.
- **Join tạo kết nối với sender.** Sai; UDP multicast không có handshake hay phiên tin cậy với từng sender.
- **Leave của một ứng dụng buộc router ngừng gửi group ngay lập tức.** Sai; có thể còn listener khác và router cập nhật theo IGMP/MLD.
- **TTL bằng 1 bảo đảm chỉ ứng dụng trên máy gửi nhận được.** Sai; nó giới hạn hop ở lớp IP và còn phụ thuộc loopback, interface, switch và cấu hình mạng.
- **IGMP snooping chính là IGMP.** Sai; IGMP là giao thức host-router, snooping là chức năng switch quan sát thông điệp để quản lý chuyển tiếp lớp 2.
- **Multicast tự đi qua các subnet.** Sai; cần hạ tầng multicast routing và phạm vi địa chỉ phù hợp.
- **Đóng socket không giải phóng membership.** Sai; kernel thu hồi membership gắn với socket khi socket đóng.

## Kết luận

Để nhận UDP multicast, ứng dụng cần bind đúng cổng và join đúng group trên interface nhận. Khi không còn cần lưu lượng, ứng dụng leave membership hoặc đóng socket để kernel giải phóng đăng ký. Với IPv4, IP_ADD_MEMBERSHIP/IP_DROP_MEMBERSHIP làm việc cùng IGMP; với IPv6, IPV6_JOIN_GROUP/IPV6_LEAVE_GROUP làm việc cùng MLD. Chọn đúng interface, TTL hoặc hop limit và cấu hình multicast routing là điều kiện để datagram tới đúng phạm vi mạng. Khi chẩn đoán, hãy kiểm tra membership trên host, thông điệp IGMP/MLD, lưu lượng UDP, switch snooping và router theo từng điểm trên đường đi.
