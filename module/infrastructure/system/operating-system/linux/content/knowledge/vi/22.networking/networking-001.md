# Mô hình TCP/IP, địa chỉ MAC, IPv4, IPv6 và subnet

## 1. Từ một yêu cầu ứng dụng đến đường đi của gói tin

Khi một ứng dụng trên Ubuntu gửi dữ liệu tới máy khác, nhiều quyết định khác nhau xảy ra:

- Ứng dụng xác định dịch vụ hoặc tên cần truy cập.
- Hệ thống có thể phân giải tên thành địa chỉ IP.
- Lớp vận chuyển xác định luồng hoặc datagram giữa các endpoint.
- IP và bảng định tuyến chọn đường tới địa chỉ đích.
- Trên một liên kết Ethernet, hệ thống cần địa chỉ MAC của next hop.
- Thiết bị mạng gửi frame trên liên kết đang dùng.

Các định danh trong chuỗi này không thay thế cho nhau. MAC không phải IP; IP không phải tên DNS; một địa chỉ IP có thể phục vụ nhiều cổng; biết subnet chưa chứng minh dịch vụ đang hoạt động.

Sau bài này, bạn có thể:

1. Giải thích các lớp của mô hình TCP/IP bằng một đường truyền cụ thể.
2. Phân biệt MAC, IPv4, IPv6, port, tên DNS và vai trò của từng loại.
3. Xác định next hop trong ví dụ cùng subnet và qua router.
4. Tính network, broadcast, dải host của subnet IPv4 thông thường.
5. Đọc, rút gọn và chia prefix IPv6 ở mức cơ bản.
6. Nhận biết ngoại lệ /31, /32 của IPv4 và /127, /128 của IPv6.
7. Đọc trạng thái mạng Ubuntu bằng iproute2 mà không đổi cấu hình.
8. Phân biệt kết quả tính toán địa chỉ, route lookup và kiểm chứng kết nối.

Bài dùng địa chỉ giả định và các dải dành cho tài liệu khi mô tả mạng bên ngoài. Không gán nguyên các địa chỉ ví dụ vào card mạng thật. Lab chỉ đọc trạng thái, có thêm phép thử loopback hữu hạn nếu công cụ đã có; không sửa Netplan, route, MAC hoặc DHCP.

## 2. Mô hình TCP/IP: chia trách nhiệm để suy luận

### 2.1. Bốn lớp thường dùng

| Lớp TCP/IP | Câu hỏi chính | Ví dụ | Định danh liên quan |
|---|---|---|---|
| Application | Dữ liệu mang ý nghĩa gì với dịch vụ? | HTTP, DNS, SSH | Tên dịch vụ, tài nguyên, tên DNS |
| Transport | Dữ liệu giữa các endpoint được trao đổi theo cơ chế nào? | TCP, UDP | Port, trạng thái luồng theo giao thức |
| Internet | Gói tin đi tới địa chỉ IP nào và qua đường nào? | IPv4, IPv6, ICMP/ICMPv6 | Địa chỉ IP, prefix, next hop |
| Link | Truyền trên liên kết hiện tại thế nào? | Ethernet, Wi-Fi và các kiểu link khác | MAC khi công nghệ link sử dụng nó |

Cách chia bốn lớp giúp học trách nhiệm, không có nghĩa mọi giao thức thực tế nằm gọn trong một ô. Có tài liệu tách thêm physical thành mô hình năm lớp; OSI dùng bảy lớp. Khi trao đổi, nói rõ mô hình đang dùng thay vì tranh luận số lớp mà bỏ qua chức năng.

Kiến trúc Internet phân biệt link, IP, transport và lớp ứng dụng trong [RFC 1122](https://www.rfc-editor.org/rfc/rfc1122.html). Không cần học thuộc mọi trường header để bắt đầu quản trị Linux, nhưng cần biết đang kiểm tra lớp nào.

### 2.2. TCP và UDP khác nhau ở dịch vụ vận chuyển

TCP cung cấp một luồng byte có thứ tự cùng các cơ chế kiểm soát lỗi, truyền lại và điều khiển lưu lượng/tắc nghẽn. Ứng dụng vẫn phải xử lý kết nối thất bại và ngữ nghĩa giao dịch; TCP không chứng nhận một đơn hàng đã được xử lý chỉ vì có byte được gửi.

TCP là byte stream, không tự giữ ranh giới từng lần ghi của ứng dụng. Một lần write không buộc tương ứng một lần read ở đầu kia.

UDP truyền datagram, giữ ranh giới datagram ở giao diện phù hợp nhưng không tự cung cấp mọi cơ chế tin cậy/thứ tự như TCP. Ứng dụng hoặc giao thức chạy trên UDP có thể bổ sung các cơ chế đó. Không kết luận “UDP luôn nhanh” hoặc “UDP luôn làm mất dữ liệu”.

Ví dụ:

- DNS có thể dùng UDP hoặc TCP; các cách DNS được mã hóa còn có cách vận chuyển khác.
- HTTP/1.1 và HTTP/2 thường dùng TCP trong triển khai web thông dụng.
- HTTP/3 dùng QUIC trên UDP.
- ICMP không phải một dịch vụ TCP/UDP có port để mở theo cách của SSH.

Mục tiêu ở đây là tránh gắn cứng một tên ứng dụng với duy nhất một giao thức vận chuyển trong mọi trường hợp.

### 2.3. Port giúp phân biệt dịch vụ, không định vị mạng

Một ví dụ endpoint IPv4:

~~~text
192.168.50.77:53024 → 203.0.113.10:443
~~~

Trong ví dụ giả định này, 53024 là port phía client, 443 là port đích. Cần biết giao thức TCP hay UDP; cùng số port ở hai giao thức không tự là cùng socket/dịch vụ.

Một luồng thường được phân biệt bằng bộ giá trị gồm giao thức, IP nguồn, port nguồn, IP đích và port đích trong phạm vi hệ thống xét. Port không thay địa chỉ IP, không dùng để tính subnet.

Số port quen thuộc chỉ là quy ước/đăng ký, không bảo đảm dịch vụ thực tế. Một tiến trình có thể lắng nghe ở port khác, có thể chỉ bind loopback, hoặc có firewall chặn. “Có IP” và “có route” vẫn chưa chứng minh port đích có ứng dụng đúng.

### 2.4. DNS trả lời câu hỏi khác ARP/Neighbor Discovery

DNS có thể giúp tìm địa chỉ ứng với tên, chẳng hạn bản ghi A cho IPv4 và AAAA cho IPv6. Một tên có thể có nhiều địa chỉ, các kết quả có thể thay đổi theo TTL/cơ chế dịch vụ.

ARP hoặc IPv6 Neighbor Discovery giúp hệ thống giao tiếp với next hop trên link, trong đó có việc tìm địa chỉ link-layer khi cần. Chúng không thay DNS và không đi hỏi MAC của toàn bộ server trên Internet.

~~~text
Tên dịch vụ
  → phân giải tên: địa chỉ IP phù hợp
    → route lookup: đi trực tiếp hay qua gateway, interface nào
      → neighbor resolution: link-layer của next hop trên link đó
~~~

Nếu truy cập bằng IP được mà bằng tên không được, đó là một hướng điều tra tên/DNS; vẫn cần biết ứng dụng có phụ thuộc tên cho TLS/virtual host hay không. Không coi mọi lỗi truy cập bằng tên là lỗi MAC.

## 3. Đóng gói và chuyển tiếp

### 3.1. Mỗi lớp mang một phần thông tin

Mô hình minh họa cho một gói TCP trên Ethernet:

~~~text
Ethernet frame
┌──────────────────────────────────────────────────────────┐
│ MAC đích | MAC nguồn | loại payload                      │
│  ┌────────────────────────────────────────────────────┐  │
│  │ IPv4/IPv6: IP nguồn | IP đích | thông tin IP        │  │
│  │  ┌──────────────────────────────────────────────┐  │  │
│  │  │ TCP: port nguồn | port đích | thông tin TCP  │  │  │
│  │  │  ┌────────────────────────────────────────┐  │  │  │
│  │  │  │ Dữ liệu ứng dụng                       │  │  │  │
│  │  │  └────────────────────────────────────────┘  │  │  │
│  │  └──────────────────────────────────────────────┘  │  │
│  └────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
~~~

Đây là sơ đồ trách nhiệm, không phải layout byte đầy đủ. Tùy công nghệ/link/giao thức sẽ có header/trailer khác; một tunnel còn có thể thêm lớp đóng gói.

IP packet không đồng nghĩa Ethernet frame. Một packet IP có thể đi qua nhiều công nghệ link trong cả hành trình.

### 3.2. Switch và router thực hiện quyết định khác nhau

Một Ethernet switch thông thường chuyển frame trong miền layer 2 dựa trên thông tin MAC/port đã học và cấu hình của nó. Nó không cần biến IP server đích thành IP của switch cho mỗi frame.

Router chuyển packet giữa các mạng theo quyết định lớp IP và chính sách. Khi ra một link Ethernet mới, router tạo frame phù hợp cho link đó, với MAC nguồn/đích của chặng mới.

Trong mô hình đơn giản không NAT, không tunnel, không proxy:

- IP nguồn/đích của packet vẫn chỉ hai endpoint qua các router.
- MAC nguồn/đích thay theo từng chặng routed Ethernet.
- TTL của IPv4 hoặc Hop Limit của IPv6 được xử lý khi chuyển tiếp; không coi toàn bộ header IP bất biến.

NAT có thể đổi địa chỉ/port; proxy kết thúc rồi tạo kết nối khác; tunnel có outer/inner header. Những cơ chế đó phải được mô tả riêng, không dùng chúng để bỏ qua mô hình cơ bản.

### 3.3. Default gateway là next hop, không phải đích ứng dụng

Giả sử host A:

~~~text
A: 192.168.50.77/24
Gateway G: 192.168.50.1 trên cùng LAN
Server S: 203.0.113.10 ở mạng khác
~~~

Trong mô hình có route mặc định qua G và không có route cụ thể hơn:

~~~text
IP packet: 192.168.50.77 → 203.0.113.10
Frame ở LAN A: MAC_A → MAC_G
~~~

Host không thay IP đích thành 192.168.50.1 để “đi qua gateway”. Gateway nhận frame vì MAC đích của chặng này là nó, rồi xử lý packet hướng tới S.

MAC của S không cần xuất hiện trong neighbor table của A. A cần MAC của next hop G trên LAN hiện tại. Số .1 chỉ là lựa chọn trong ví dụ; gateway không bắt buộc có địa chỉ kết thúc .1.

## 4. Địa chỉ MAC: định danh trên link có dùng MAC

### 4.1. Cách viết MAC Ethernet phổ biến

MAC Ethernet 48 bit thường viết thành sáu octet hexadecimal:

~~~text
02:00:00:00:00:0a
~~~

Mỗi cặp hex là 8 bit; 6×8=48 bit. Chữ a–f và A–F không làm địa chỉ khác nhau. Một địa chỉ IP có dấu hai chấm không tự là MAC: IPv6 dùng cấu trúc 128 bit khác.

Trong MAC Ethernet, các bit thấp của octet đầu thể hiện individual/group và universal/local. Với octet đầu 02:

~~~text
02 hex = 00000010 nhị phân
bit thấp nhất = 0     → individual/unicast
bit thấp thứ hai = 1 → locally administered
~~~

MAC trên là ví dụ locally administered, không phải thông tin chứng minh một nhà sản xuất. Các quy ước IEEE 802 và địa chỉ dùng trong tài liệu được trình bày trong [RFC 7042](https://www.rfc-editor.org/rfc/rfc7042.html).

### 4.2. MAC không phải số căn cước bất biến của thiết bị

Một máy có nhiều interface có thể có nhiều MAC. VM, container veth, bridge, card Wi-Fi và interface ảo có cách tạo/quản lý riêng. MAC có thể được cấu hình hoặc randomize theo chính sách.

Ngay cả khi một phần MAC thuộc không gian nhà sản xuất, nó không tự xác định duy nhất chủ sở hữu, hệ điều hành hoặc người dùng. Không dùng MAC như bằng chứng xác thực danh tính an toàn.

Loopback, tunnel và các loại link khác không bắt buộc có MAC Ethernet 48 bit có ý nghĩa giống card LAN. Khi đọc output Linux, xem loại link thay vì ép mọi interface vào mô hình Ethernet.

### 4.3. Unicast, multicast và broadcast ở layer 2

| Loại | Ý nghĩa trong mô hình Ethernet |
|---|---|
| Unicast | Hướng frame tới một địa chỉ individual |
| Multicast | Hướng tới nhóm theo cơ chế địa chỉ/group |
| Broadcast | `ff:ff:ff:ff:ff:ff`, phát trong phạm vi layer 2 phù hợp |

Broadcast Ethernet không tự đi qua router tới mọi máy trên Internet. VLAN khác nhau thường tạo các miền broadcast riêng; một switch vật lý có thể mang nhiều VLAN.

Địa chỉ broadcast Ethernet và địa chỉ broadcast IPv4 là hai khái niệm ở hai lớp. Có quan hệ khi đóng gói một số loại packet, nhưng không thể thay một địa chỉ bằng địa chỉ của lớp kia.

### 4.4. ARP map IPv4 next hop tới địa chỉ link-layer

Trên Ethernet IPv4 thông thường, khi route đã xác định next hop và máy chưa có neighbor entry phù hợp, ARP có thể được dùng để hỏi mapping. Request thường được phát trên broadcast domain; reply cung cấp thông tin mà máy dùng theo cơ chế của nó.

Đích được hỏi:

- Khi đích IP là on-link theo route: thường là địa chỉ đích đó.
- Khi cần đi qua gateway: địa chỉ next hop gateway.
- Không phải MAC của mọi router dọc đường.

ARP được mô tả trong [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html). Các cơ chế như proxy ARP có thể làm mô hình thực tế khác ví dụ LAN đơn giản; vì vậy cần đọc route và neighbor thực.

Neighbor/ARP cache trên host khác bảng MAC/FDB của switch. Bảng host map địa chỉ IP-next-hop với link-layer và trạng thái; bảng switch liên quan MAC với port/VLAN theo cơ chế của switch. DNS cache lại là một loại khác.

## 5. IPv4: địa chỉ 32 bit và prefix

### 5.1. Bốn octet, không phải bốn “phần mạng” cố định

IPv4 có 32 bit, thường viết bốn số thập phân từ 0 đến 255:

~~~text
192.168.50.77
~~~

Một octet không thể là 300. Một chuỗi trông gần giống IPv4 chưa chắc là địa chỉ hợp lệ; tránh dạng viết mơ hồ như octet có nhiều số 0 đầu khi trao đổi cấu hình.

Prefix cho biết bao nhiêu bit bên trái thuộc phần prefix của khối:

~~~text
192.168.50.77/24
~~~

`/24` nghĩa 24 bit prefix, còn 8 bit trong khối có thể thay đổi. Nó không phải port và không phải “24 máy”.

Không biết prefix thì chưa đủ dữ kiện để tính subnet của một địa chỉ. Không tự suy /24 chỉ vì địa chỉ bắt đầu 192.168; cách gọi class A/B/C là lịch sử, không thay CIDR trong cấu hình hiện đại.

### 5.2. Một interface có thể có nhiều địa chỉ

Địa chỉ IP thường gắn với interface trong ngữ cảnh mạng cụ thể. Một interface có thể có nhiều IPv4/IPv6; một máy có nhiều interface và nhiều route. “IP của máy” thường là cách nói tắt, cần xác định IP nào dùng cho đường truyền nào.

Cùng một địa chỉ private có thể xuất hiện ở hai mạng độc lập mà không phải một host. Khi nối hai mạng đó qua VPN, sự trùng prefix có thể trở thành vấn đề định tuyến.

Không nhầm:

~~~text
Địa chỉ được gán: 192.168.50.77/24
Prefix mạng chuẩn hóa: 192.168.50.0/24
~~~

Địa chỉ interface có host bits không bằng 0. Khi viết một network prefix cho route/cấp phát, phải xác định đúng khối bắt đầu ở đâu.

### 5.3. Các dải cần nhận biết trước khi tính reachability

| Dải/địa chỉ | Ý nghĩa cơ bản |
|---|---|
| 10.0.0.0/8 | Private-use |
| 172.16.0.0/12 | Private-use, từ 172.16 tới 172.31 |
| 192.168.0.0/16 | Private-use |
| 100.64.0.0/10 | Shared address space, không phải một dải RFC 1918 |
| 127.0.0.0/8 | Loopback |
| 169.254.0.0/16 | IPv4 link-local |
| 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 | Địa chỉ dành cho ví dụ/tài liệu |
| 255.255.255.255 | Limited broadcast trong ngữ cảnh IPv4 |
| 0.0.0.0 | Địa chỉ đặc biệt; không phải IP unicast thông thường của server xa |

Tra các mục và thuộc tính đầy đủ trong [IANA IPv4 Special-Purpose Address Space](https://www.iana.org/assignments/iana-ipv4-special-registry/). Bảng trên không liệt kê mọi dải đặc biệt.

Một IP không thuộc ba dải private chưa đủ chứng minh là public unicast dùng được. Địa chỉ public cũng không tự chứng minh có route, service, chính sách cho phép hoặc đường về.

169.254 thường gợi ý kiểm tra cơ chế cấu hình địa chỉ trong một số môi trường, nhưng không tự chứng minh DHCP đã lỗi; link-local có thể được dùng có chủ đích.

`0.0.0.0/0` là prefix khớp mọi địa chỉ IPv4 trong route mặc định; đó là khái niệm khác việc một ứng dụng bind `0.0.0.0` để lắng nghe trên các địa chỉ local phù hợp. Không dùng 0.0.0.0 như tên một server từ xa.

### 5.4. Private không đồng nghĩa an toàn, NAT không thay subnet

Private-use hỗ trợ dùng địa chỉ trong phạm vi quản trị, không phải cơ chế mã hóa hay xác thực. Firewall, kiểm soát truy cập và bảo vệ ứng dụng vẫn cần theo thiết kế.

NAT có thể dịch địa chỉ/port trong một kiến trúc, nhưng không phải bước toán học để chia subnet. Hai host private ở hai subnet có thể giao tiếp qua router mà không cần NAT nếu đường đi/đường về và chính sách phù hợp.

Không suy ra “IP private không bao giờ được router chuyển tiếp”. Chúng có thể được route trong mạng riêng; điều cần tránh là coi chúng như địa chỉ global được quảng bá/định tuyến trên Internet công cộng theo cách thông thường.

## 6. Tính subnet IPv4 từ bit đến kết quả

### 6.1. Prefix và subnet mask là hai cách biểu diễn

Một mask CIDR IPv4 có các bit 1 liên tiếp từ trái, rồi các bit 0:

~~~text
/24 = 11111111.11111111.11111111.00000000
    = 255.255.255.0
~~~

Bit 1 chọn phần prefix; bit 0 là phần còn lại trong khối. Mask CIDR không có bit 1 rải rác sau khi đã bắt đầu chuỗi 0.

Ví dụ:

| Prefix | Mask | Tổng địa chỉ trong khối |
|---:|---|---:|
| /16 | 255.255.0.0 | 65536 |
| /20 | 255.255.240.0 | 4096 |
| /23 | 255.255.254.0 | 512 |
| /24 | 255.255.255.0 | 256 |
| /25 | 255.255.255.128 | 128 |
| /26 | 255.255.255.192 | 64 |
| /27 | 255.255.255.224 | 32 |
| /28 | 255.255.255.240 | 16 |
| /29 | 255.255.255.248 | 8 |
| /30 | 255.255.255.252 | 4 |
| /31 | 255.255.255.254 | 2 |
| /32 | 255.255.255.255 | 1 |

Với prefix p, có `32−p` bit còn lại và `2^(32−p)` địa chỉ trong khối. Đây là tổng số địa chỉ, chưa phải số địa chỉ được phép gán host trong mọi loại mạng.

CIDR sử dụng prefix độ dài thay vì cố định theo class lịch sử. Xem [RFC 4632](https://datatracker.ietf.org/doc/html/rfc4632).

### 6.2. Phép AND tìm network

Ví dụ `192.168.50.77/27`:

~~~text
IP octet cuối:   77 = 01001101
Mask /27:      224 = 11100000
AND:            64 = 01000000
~~~

Ba octet đầu được giữ nguyên bởi mask 255. Kết quả network:

~~~text
192.168.50.64/27
~~~

Phần host của /27 có 5 bit, nên khối có 32 địa chỉ. Đặt các host bit thành 1 sẽ được broadcast trong subnet IPv4 thông thường:

~~~text
Network cuối:        01000000 = 64
Host bits toàn 1:    00011111 = 31
Broadcast cuối:      01011111 = 95
~~~

Kết quả đầy đủ:

| Mục | Giá trị |
|---|---|
| Địa chỉ được xét | 192.168.50.77/27 |
| Mask | 255.255.255.224 |
| Network | 192.168.50.64 |
| Broadcast | 192.168.50.95 |
| Dải host thông thường | 192.168.50.65–192.168.50.94 |
| Tổng địa chỉ | 32 |
| Host theo mô hình subnet thông thường | 30 |

`192.168.50.77` nằm trong dải host. Gateway nếu cần phải được chọn theo thiết kế thực, không tự động suy là .65 hoặc .1.

### 6.3. Bước nhảy giúp tính nhanh, nhưng phải hiểu ranh giới

Ở octet có mask chưa trọn 255 và chưa chuyển hoàn toàn sang 0, có thể lấy:

~~~text
Bước nhảy = 256 − giá trị mask tại octet đó
~~~

Với /27, bước nhảy ở octet cuối là 32:

~~~text
0–31
32–63
64–95
96–127
128–159
160–191
192–223
224–255
~~~

77 thuộc khoảng 64–95, khớp phép AND. Không bắt đầu một /27 tại .77 hoặc .80 vì chúng không đúng ranh giới khối.

Đây là cách tính nhanh cho vị trí mask tương ứng, không phải quy tắc “mọi subnet chỉ thay octet cuối”.

### 6.4. Prefix vượt qua ranh giới octet

Xét `10.20.30.77/20`:

~~~text
/20 = 255.255.240.0
Octet thứ ba: 30 = 00011110
Mask:        240 = 11110000
AND:          16 = 00010000
~~~

Bước nhảy ở octet thứ ba là 16. Các khối liên quan là 0–15,16–31,32–47,... Địa chỉ có octet 30 nằm trong khối16–31.

~~~text
Network:    10.20.16.0/20
Broadcast:  10.20.31.255
Host:       10.20.16.1 – 10.20.31.254
Tổng:       4096 địa chỉ
Host thường:4094 địa chỉ
~~~

Octet cuối thuộc phần host hoàn toàn; nó chạy qua toàn bộ0–255 trong các octet thứ ba thích hợp. Không giữ nguyên .77 khi viết network, cũng không đổi broadcast thành 10.20.30.255.

Ví dụ này cho thấy prefix không chỉ là cách viết tắt của “ba số đầu giống nhau”.

### 6.5. Địa chỉ kết thúc .0 hoặc .255 có thể là host

Xét `172.20.8.0/23`:

~~~text
Mask:       255.255.254.0
Network:    172.20.8.0
Broadcast:  172.20.9.255
Host thường:172.20.8.1 – 172.20.9.254
~~~

Trong subnet này, `172.20.8.255` và `172.20.9.0` không phải hai đầu toàn host-bit0/toàn host-bit1 của cả khối, nên có thể nằm trong dải host thông thường.

Ngược lại, trong /24 có network172.20.9.0 và broadcast172.20.9.255 thì ý nghĩa khác. Phải xét đủ địa chỉ và prefix, không cấm một octet cuối bằng 0/255 theo thói quen.

### 6.6. Khi nào dùng 2^h−2?

Với một subnet IPv4 unicast thông thường dùng network/broadcast theo mô hình vừa học, lấy tổng `2^h` rồi loại địa chỉ toàn host-bit0 và toàn host-bit1, được `2^h−2` địa chỉ host lý thuyết.

Đây chưa trừ các địa chỉ dành cho gateway, thiết bị quản trị hoặc phần nhà cung cấp giữ thêm. Yêu cầu “cần 60 máy” phải làm rõ đã gồm gateway và dự phòng chưa.

Không áp công thức máy móc cho:

- /31 point-to-point theo cơ chế hỗ trợ.
- /32 biểu diễn một địa chỉ.
- Các dải special-purpose có quy định riêng.
- IPv6.
- Mạng cloud/managed service có quy tắc reserve riêng.

Công thức là một phần bài tính dưới giả định, không phải bảo đảm mọi địa chỉ trong kết quả đều được môi trường cho phép gán.

### 6.7. Ngoại lệ /31 và /32

**/31:** Trên liên kết IPv4 point-to-point đáp ứng RFC3021, cả hai địa chỉ của khối có thể dùng làm hai endpoint, không bỏ hai địa chỉ theo công thức subnet broadcast thông thường.

Ví dụ khái niệm:

~~~text
192.0.2.10/31 gồm:
192.0.2.10
192.0.2.11
~~~

Đây là dải tài liệu và mô hình point-to-point, không phải chỉ dẫn gán lên LAN hiện tại. Cần thiết bị/phần mềm/cấu hình hỗ trợ. Xem [RFC 3021](https://www.rfc-editor.org/rfc/rfc3021.html).

**/32:** Chỉ một địa chỉ, thường xuất hiện ở host route, loopback/service address hoặc một số mô hình interface. Nó không có “−1 host” dù phép trừ máy móc2^0−2 cho ra số âm. Khả năng gửi tới next hop vẫn cần route/link phù hợp, không suy từ một /32 rằng máy không thể giao tiếp.

## 7. Chia và gộp subnet có căn chỉnh

### 7.1. Chia một /24 thành bốn /26

Mượn thêm2 bit prefix:

~~~text
/24 → /26
Số khối con = 2^(26−24) = 4
Mỗi khối có 2^(32−26) = 64 địa chỉ
~~~

Ví dụ `192.168.50.0/24`:

| Khối | Network /26 | Broadcast | Host thông thường |
|---:|---|---|---|
| 1 | 192.168.50.0/26 | 192.168.50.63 | .1–.62 |
| 2 | 192.168.50.64/26 | 192.168.50.127 | .65–.126 |
| 3 | 192.168.50.128/26 | 192.168.50.191 | .129–.190 |
| 4 | 192.168.50.192/26 | 192.168.50.255 | .193–.254 |

Mỗi khối có62 địa chỉ host lý thuyết trong mô hình thông thường. Tổng các khối bằng khối cha, không chồng lấp.

Thêm bit prefix làm khối nhỏ hơn, không làm địa chỉ dài hơn32 bit. Số lượng subnet tăng trong khối cha, số địa chỉ mỗi subnet giảm.

### 7.2. Chọn kích thước theo nhu cầu đã định nghĩa

Giả sử một mạng thử có khối `192.168.80.0/24`, cần ba subnet thông thường:

- Nhóm A cần100 địa chỉ host.
- Nhóm B cần50 địa chỉ host.
- Nhóm C cần20 địa chỉ host.

Trong bài này, nhu cầu đã gồm mọi địa chỉ host cần dùng của từng nhóm, kể cả gateway nếu có; chưa thêm biên tăng trưởng ngoài số đã cho.

Chọn:

~~~text
A: 2^7−2 = 126 ≥ 100 → /25
B: 2^6−2 = 62  ≥ 50  → /26
C: 2^5−2 = 30  ≥ 20  → /27
~~~

Cấp khối lớn trước, căn chỉnh ranh giới:

| Nhóm | Prefix | Phạm vi khối |
|---|---|---|
| A | 192.168.80.0/25 | .0–.127 |
| B | 192.168.80.128/26 | .128–.191 |
| C | 192.168.80.192/27 | .192–.223 |
| Chưa cấp | 192.168.80.224/27 | .224–.255 |

Đây là ví dụ VLSM dùng độ dài khác nhau. Không đặt B bắt đầu .126 chỉ vì host cuối A là .126; khối A vẫn sở hữu cả .127. Cấp phát theo cả block, không theo các host đang dùng.

Trong thiết kế thật cần thêm tăng trưởng, reserved addresses và mục tiêu quản trị. Tính vừa đủ địa chỉ chưa quyết định cách tách VLAN/firewall/route.

### 7.3. Gộp route cần liên tiếp và cùng ranh giới

Hai khối:

~~~text
192.168.50.0/25
192.168.50.128/25
~~~

có thể được biểu diễn bởi đúng khối cha `192.168.50.0/24` khi mục tiêu route/policy cho phép. Cần đảm bảo summary không hứa reachability cho những vùng không thực sự thuộc cùng thiết kế.

Hai /24 có số đầu trông gần nhau chưa chắc gộp đúng thành /23. Ví dụ:

~~~text
192.168.10.0/24 + 192.168.11.0/24
  → 192.168.10.0/23
~~~

vì octet 10 nằm đúng ranh giới chẵn của cặp/23.

Nhưng:

~~~text
192.168.11.0/24 + 192.168.12.0/24
~~~

không bằng một /23 chứa đúng chỉ hai khối đó; một khối /23 được căn chỉnh không bắt đầu ở octet 11. Không tạo route summary bao phủ thêm mạng khác mà chưa chủ đích.

### 7.4. Subnet IP không tự là ranh giới bảo mật

Tách prefix có thể giúp tổ chức định tuyến/chính sách. Muốn cách ly layer2 cần topology/VLAN/bridge phù hợp; muốn kiểm soát giao tiếp cần firewall/ACL/chính sách tương ứng.

Hai host tính cùng subnet nhưng ở hai VLAN cô lập có thể không tìm được neighbor trực tiếp. Hai subnet khác nhau trên cùng link có thể giao tiếp qua router nếu được thiết kế. Không dùng kết quả bitwise như bằng chứng đủ cho topology hay quyền truy cập.

## 8. Từ subnet tới quyết định next hop

### 8.1. Cùng khối tính toán và route thực là hai việc liên quan

Với mô hình IPv4 đơn giản có connected route:

~~~text
A = 192.168.50.77/26
Connected prefix = 192.168.50.64/26
Gateway G = 192.168.50.65
~~~

- B=192.168.50.100 thuộc cùng khối64–127, có thể đi trực tiếp theo connected route.
- C=192.168.50.150 thuộc khối128–191, cần route khác, ví dụ qua G.
- Cùng ba octet192.168.50 không làm A và C cùng /26.

Mô hình giả định A/B/G đúng cùng link, không trùng địa chỉ, route như nêu và không có chính sách đặc biệt. Nếu có host route/VPN/policy routing khác, quyết định có thể thay đổi.

Không lấy riêng mask để bỏ qua bảng route.

### 8.2. Longest prefix match và metric

Xét một bảng được chọn trong mô hình đơn giản:

~~~text
192.168.50.64/26 dev enp1s0
10.20.0.0/16 via 192.168.50.65 dev enp1s0 metric 100
10.20.30.0/24 via 192.168.50.66 dev enp1s0 metric 500
default via 192.168.50.65 dev enp1s0 metric 50
~~~

Với đích10.20.30.8, route/24 khớp cụ thể hơn/16 và/0, nên được ưu tiên theo longest prefix match trong ngữ cảnh này. Metric500 không làm default metric50 thắng một prefix cụ thể hơn.

Metric thường có vai trò khi lựa chọn các route cạnh tranh phù hợp trong cùng ngữ cảnh, không phải một điểm toàn cục bỏ qua prefix và policy. Linux có nhiều bảng và ip rule; bảng main không luôn là toàn bộ quyết định.

Không áp “metric nhỏ nhất luôn thắng” cho mọi dòng ở mọi bảng.

### 8.3. Đọc route không đồng nghĩa đã gửi packet thành công

Các trường thường gặp:

| Trường | Cách hiểu |
|---|---|
| dev | Interface được dùng trong route/kết quả lookup |
| via | Next hop, nếu đường đi có gateway |
| src | Địa chỉ nguồn được route gợi ý/chọn trong output tương ứng |
| default | Prefix mặc định /0 của family tương ứng |
| proto | Nguồn/cơ chế gắn với route theo cấu hình, không phải giao thức ứng dụng |
| scope link | Phạm vi route gắn với link theo mô hình kernel |
| metric | Tham số lựa chọn route trong ngữ cảnh phù hợp |

Route lookup cho biết quyết định theo input/rules hiện tại; chưa thử link, neighbor resolution, firewall, đường về hoặc port ứng dụng. Việc có route qua gateway không chứng minh gateway đang đáp ứng.

Đường về cũng cần hợp lệ. Gửi được một chiều chưa đủ bảo đảm phiên TCP/ứng dụng hoạt động.

## 9. IPv6: địa chỉ 128 bit và cách viết

### 9.1. Tám nhóm hexadecimal

IPv6 có 128 bit, dạng đầy đủ gồm tám nhóm 16 bit:

~~~text
2001:0db8:1234:0056:0000:0000:0000:00ab
~~~

Mỗi nhóm có tối đa bốn chữ số hex. Một chữ số hex biểu diễn 4 bit; tám nhóm × 16 bit=128 bit.

Có thể bỏ số0 ở đầu từng nhóm và dùng `::` một lần để thay một chuỗi nhóm0:

~~~text
2001:db8:1234:56::ab
~~~

Khai triển trở lại phải được đúng tám nhóm. `::` chỉ xuất hiện tối đa một lần trong một địa chỉ, nếu xuất hiện hai lần sẽ không xác định được mỗi chỗ thay bao nhiêu nhóm.

Không bỏ số0 ở cuối nhóm tùy ý:

~~~text
0056 → 56      hợp lệ, cùng giá trị
5600 → 56      sai, đã đổi giá trị nhóm
~~~

Kiến trúc và các dạng biểu diễn được trình bày trong [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291.html).

### 9.2. Dạng hợp lệ và dạng chuẩn hóa là hai khái niệm

Để biểu diễn thống nhất theo RFC5952:

- Dùng chữ hex thường.
- Bỏ số0 đầu nhóm.
- Nén chuỗi nhóm0 dài nhất.
- Nếu nhiều chuỗi dài nhất bằng nhau, chọn chuỗi bên trái.
- Không dùng `::` chỉ để nén duy nhất một nhóm0 trong dạng chuẩn hóa.

Ví dụ:

~~~text
2001:0DB8:0000:0000:0020:0000:0000:0001
→ 2001:db8::20:0:0:1
~~~

Có hai chuỗi0 dài hai nhóm; dạng chuẩn hóa chọn chuỗi bên trái. Một cách viết khác có thể vẫn biểu diễn cùng 128 bit nhưng không theo dạng khuyến nghị.

Xem [RFC 5952](https://www.rfc-editor.org/rfc/rfc5952.html). Khi so sánh địa chỉ trong công cụ, nên so giá trị address đã parse, không so chuỗi thô rồi coi mọi khác chữ hoa/dạng rút gọn là địa chỉ khác.

### 9.3. IP, port và zone cần phân biệt khi có dấu hai chấm

Một endpoint IPv6 thường đặt address trong ngoặc vuông khi kèm port:

~~~text
[2001:db8:1234:56::ab]:443
~~~

Port443 không phải nhóm thứ chín của IPv6.

Với link-local, một số cú pháp kèm zone/interface:

~~~text
fe80::1%enp1s0
~~~

Phần `%enp1s0` giúp máy local xác định link/interface; nó không phải thêm bit vào địa chỉ128 bit và không phải tên interface của mọi máy khác. Tên interface/index có ý nghĩa tại node đang dùng.

Cú pháp URL có zone có quy tắc riêng theo ứng dụng. Không sao chép một chuỗi có % vào mọi công cụ rồi coi lỗi parse là lỗi định tuyến.

## 10. Loại địa chỉ và phạm vi IPv6

### 10.1. Không có broadcast IPv6

IPv6 dùng unicast, multicast và anycast theo cơ chế tương ứng; không có broadcast address kiểu IPv4. Không tính một “địa chỉ broadcast IPv6” bằng cách đặt toàn bộ phần còn lại thành 1.

| Loại | Ý nghĩa cơ bản |
|---|---|
| Unicast | Gửi tới một interface theo mô hình địa chỉ |
| Multicast | Gửi tới nhóm tham gia theo phạm vi/cơ chế |
| Anycast | Cùng một address được dùng cho tập interface, routing đưa packet tới một thành viên phù hợp |

“Gần nhất” của anycast là theo quyết định routing/chính sách, không nhất thiết khoảng cách địa lý gần nhất. Anycast không có cú pháp dấu hai chấm khác để người đọc luôn nhận ra chỉ từ chuỗi.

Broadcast Ethernet vẫn tồn tại trên một Ethernet link có IPv6; việc IPv6 không có broadcast là phát biểu ở lớp IP, không xóa khái niệm layer2 của link đó.

### 10.2. Những prefix cần nhận biết

| Dải/địa chỉ | Cách hiểu |
|---|---|
| ::/128, viết địa chỉ là :: | Unspecified; không phải đích unicast thông thường |
| ::1/128 | Loopback IPv6 |
| fe80::/10 | Không gian link-local; thường gặp địa chỉ theo dạng fe80::... trên link |
| fc00::/7 | Unique Local Address; phần locally assigned thường dùng fd00::/8 |
| ff00::/8 | Multicast |
| 2001:db8::/32 | Dải dành cho tài liệu/ví dụ |
| ::/0 | Route mặc định IPv6, khác một địa chỉ unspecified đơn lẻ |

Bảng không phải danh sách mọi vùng đặc biệt. Tra các mục liên quan trong [IANA IPv6 Special-Purpose Address Space](https://www.iana.org/assignments/iana-ipv6-special-registry/).

Link-local không được router chuyển tiếp như địa chỉ đích đi qua các link khác. Hai interface ở hai link có thể thấy cùng chữ `fe80::1` ở các hàng xóm khác nhau; phải biết link nào.

ULA có thể được route trong phạm vi quản trị phù hợp, không kỳ vọng được route trên Internet toàn cục như global address thông thường. Cách cấp Global ID có mục tiêu giảm xác suất trùng, không phải tùy ý dùng một prefix ngắn rồi bảo đảm không va chạm. Xem [RFC 4193](https://www.rfc-editor.org/rfc/rfc4193.html).

### 10.3. Scope global trong output Linux chưa chứng minh Internet

Một địa chỉ ULA hoặc địa chỉ ví dụ được cấu hình thử có thể xuất hiện với scope global trong công cụ Linux. Scope là thuộc tính của mô hình địa chỉ/kernel, không phải một phép kiểm tra kết nối Internet.

Muốn biết có giao tiếp được cần xem route, source address, next hop, firewall, đường về và dịch vụ. Một IPv6 global-looking address không tự tạo default route.

Tương tự, IPv6 link-local hoạt động không chứng minh máy có IPv6 tới Internet. Không suy từ `ip -6 addr` có một dòng inet6 rằng mọi ứng dụng đã có đủ đường IPv6.

### 10.4. Interface identifier không mặc định là MAC

Trong mô hình /64 LAN phổ biến,64 bit dưới thường được gọi là interface identifier. Có nhiều cơ chế tạo phần này, gồm stable/temporary addresses theo chính sách và các cơ chế khác.

Không giả định luôn lấy MAC chèn ff:fe rồi suy ngược danh tính card. Khuyến nghị stable IID đã thay đổi so với việc nhúng link-layer address ổn định trong mọi trường hợp; xem [RFC 8064](https://www.rfc-editor.org/rfc/rfc8064.html).

Một interface có nhiều IPv6 address, hoặc địa chỉ temporary thay theo thời gian, có thể là hành vi dự kiến. Nó không tự là lỗi trùng IP. Phải xem trạng thái, scope và lifetime của từng address.

## 11. Prefix và subnet IPv6

### 11.1. Tính theo bit, thường thuận tiện ở ranh giới hex

IPv6 cũng dùng prefix length, nhưng tổng là128 bit:

~~~text
2001:db8:1234:56::ab/64
~~~

Network prefix chuẩn hóa trong bài:

~~~text
2001:db8:1234:56::/64
~~~

/64 giữ bốn nhóm 16 bit đầu;64 bit sau bằng 0 khi viết prefix chuẩn hóa. Địa chỉ interface vẫn có thể có phần dưới khác 0.

Một /64 có `2^64` giá trị địa chỉ về mặt toán học. Không áp `2^64−2` theo quy tắc network/broadcast IPv4. Cũng không khẳng định mọi giá trị đều được gán tùy ý: còn reserved anycast, quy tắc địa chỉ và thiết kế thực.

Địa chỉ có phần dưới toàn0 trong IPv6 không được xử lý đơn giản như “network address cấm host theo IPv4”; cần biết vai trò địa chỉ/quy tắc cụ thể, chẳng hạn subnet-router anycast. Không tự chọn các address đặc biệt cho host chỉ vì không có broadcast.

### 11.2. Vì sao /64 hay gặp trên LAN?

Nhiều cơ chế SLAAC trên các LAN phổ biến được thiết kế với interface identifier64 bit. Vì vậy /64 là lựa chọn phổ biến cho mỗi LAN phù hợp cơ chế đó, không phải vì LAN cần dùng hết2^64 máy.

Có các prefix dài/ngắn khác trong routing, delegation và những loại link khác:

| Prefix/quan hệ | Ý nghĩa thường gặp trong bài |
|---|---|
| /48 hoặc /56 được cấp | Một khối có thể chia thành nhiều LAN /64 |
| /64 | Prefix LAN phổ biến với SLAAC trên loại link tương ứng |
| /127 | Hai giá trị cho liên kết inter-router point-to-point theo thiết kế hỗ trợ |
| /128 | Một địa chỉ/host route |

Không đổi một LAN SLAAC thành /120 chỉ vì “chỉ cần256 địa chỉ” theo cách tối ưu IPv4. Ngược lại, không khẳng định mọi route IPv6 phải /64.

Việc dùng /127 trên inter-router point-to-point có cơ sở riêng trong [RFC 6164](https://www.rfc-editor.org/rfc/rfc6164.html); không coi đây là khuyến nghị cho mọi LAN người dùng.

### 11.3. Chia /48 và /56 thành /64

Từ /48 tới /64, thêm16 bit subnet:

~~~text
Số /64 = 2^(64−48) = 65536
~~~

Ví dụ khối tài liệu `2001:db8:1200::/48` có thể chia về mặt số học thành:

~~~text
2001:db8:1200:0::/64
2001:db8:1200:1::/64
...
2001:db8:1200:ffff::/64
~~~

Nhóm thứ ba 1200 cố định; nhóm thứ tư thay đổi.

Từ /56 tới /64, thêm8 bit:

~~~text
Số /64 = 2^(64−56) = 256
~~~

Với `2001:db8:1200:3400::/56`, hai chữ số hex đầu 34 của nhóm thứ tư được giữ, hai chữ số sau có thể thay:

~~~text
2001:db8:1200:3400::/64
2001:db8:1200:3401::/64
...
2001:db8:1200:34ff::/64
~~~

`2001:db8:1200:3500::/64` không thuộc /56 này. Cần đọc prefix theo bit, không đếm số dấu hai chấm hoặc số nhóm được `::` ẩn đi.

Đây là bài tính trong dải tài liệu, không phải cấp phát địa chỉ global thật cho người học.

## 12. IPv6 next hop, Neighbor Discovery và tự cấu hình

### 12.1. ND không phải ARP đổi tên

IPv6 dùng Neighbor Discovery dựa trên ICMPv6 cho nhiều chức năng, gồm tìm link-layer của neighbor, router discovery và kiểm tra reachability theo cơ chế. Không dùng ARP IPv4 cho IPv6.

Trong mô hình Ethernet:

- Neighbor Solicitation/Advertisement liên quan tìm/duy trì thông tin neighbor.
- Router Solicitation/Advertisement liên quan router và thông tin được quảng bá.
- Các multicast có phạm vi phù hợp thay một số vai trò mà người mới thường gắn với broadcast.

Xem [RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html). ICMPv6 không chỉ là ping; chặn tất cả ICMPv6 có thể phá các chức năng cần thiết của IPv6. Chính sách firewall phải theo loại thông điệp/vai trò, không suy “không cần ping nên bỏ hết”.

### 12.2. Gán địa chỉ và biết on-link là hai việc khác nhau

Trong IPv6, có một address không tự chứng minh prefix tương ứng được xem on-link. Thông tin on-link và tự cấu hình địa chỉ có các cơ chế/cờ riêng; phải đọc route và thông tin nhận được.

Sự khác biệt này được làm rõ trong [RFC 5942](https://www.rfc-editor.org/rfc/rfc5942.html). Không chỉ so hai chuỗi IPv6 có chung64 bit rồi bỏ qua route/RA và kết luận chắc hai host sẽ trao đổi trực tiếp.

Trong ví dụ đơn giản của bài, nếu đã có on-link route đúng cho /64 và hai host cùng link, next hop có thể là neighbor đích. Nếu đích đi qua router, MAC cần ở chặng hiện tại là MAC của router next hop, tương tự ý tưởng route/link ở IPv4.

### 12.3. SLAAC, DHCPv6 và default router

SLAAC cho phép host tạo địa chỉ theo thông tin/link và prefix được quảng bá cùng điều kiện thích hợp. Duplicate Address Detection giúp kiểm tra trùng địa chỉ theo cơ chế, với các trạng thái có thể quan sát.

DHCPv6 có thể được dùng để cấp địa chỉ hoặc thông tin theo thiết kế. Trong mô hình IPv6 thông thường, default router được học qua RA hoặc cấu hình route, không tự suy từ việc DHCPv6 đã cấp address.

SLAAC không đồng nghĩa không có router hoặc không có chính sách. Một RA có thể mang nhiều thông tin với lifetime/cờ; không phải mọi RA đều tạo cả address, on-link prefix và default route theo cùng cách.

Cơ chế tự cấu hình được mô tả trong [RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html). Khi chẩn đoán, tách các câu hỏi: có address chưa, address có usable chưa, có on-link/default route chưa và chọn source address nào.

### 12.4. MTU, Hop Limit và dual stack

MTU mô tả giới hạn kích thước đơn vị truyền thích hợp của link theo ngữ cảnh, không phải số host. Path MTU có thể bị giới hạn bởi chặng nhỏ hơn hoặc tunnel.

IPv6 router không phân mảnh packet như mô hình phân mảnh router của IPv4; thông tin Packet Too Big có vai trò trong việc phía gửi xử lý kích thước. Hop Limit giới hạn số lần chuyển tiếp theo cơ chế, không phải tốc độ truyền. Xem [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html).

Dual stack nghĩa hệ thống có thể dùng cả IPv4 và IPv6. Hai family có address/route/policy riêng; IPv4 hoạt động không chứng minh IPv6 hoạt động, và ngược lại. AAAA tồn tại trong DNS chưa chứng minh đường IPv6 tới dịch vụ có thể dùng.

Không tắt một family chỉ để tránh hiểu một lỗi của family đó. Bài này tập trung đọc và phân biệt; thay chính sách dual stack là một việc riêng cần có mục tiêu cụ thể.

## 13. Lab Ubuntu: đọc interface, address, route và neighbor

### 13.1. Điều kiện và phạm vi

Dùng VM Ubuntu riêng hoặc môi trường bạn được phép đọc trạng thái. Cần iproute2 có sẵn và một terminal trong đúng network namespace muốn quan sát.

Lab không yêu cầu sudo cho các lệnh đọc thông thường, không tạo interface và không đổi địa chỉ. Nếu môi trường/container hạn chế khả năng nhìn thấy, ghi giới hạn thay vì thay cấu hình host.

Tên `enp1s0` trong các đoạn minh họa không phải tên bắt buộc. Xác định interface thật trước khi đặt biến. Bridge, veth, tunnel, VPN hoặc nhiều route đều là dữ kiện của máy, không phải lỗi chỉ vì khác hình đơn giản trong bài.

Khi lưu/chia sẻ output, chỉ giữ phần cần thiết và xử lý IP/MAC nội bộ theo quy định môi trường.

### 13.2. Liệt kê link và address riêng

~~~bash
date -Is
ip -br link
ip -br address
ip -4 address show
ip -6 address show
~~~

Ghi:

| Mục | Nội dung cần nhận diện |
|---|---|
| Interface | Tên thật, loại link nếu cần đọc chi tiết |
| Trạng thái | Administrative/link state theo output |
| MAC | Nếu loại link có link/ether phù hợp |
| IPv4 | Từng address/prefix, không bỏ phần /n |
| IPv6 | Address/prefix, scope, trạng thái/lifetime liên quan |
| Loopback | lo và các địa chỉ loopback thực có trên máy |

`UP` không tự là chứng nhận Internet; `LOWER_UP` phản ánh trạng thái lower layer theo driver/link. Một interface loopback/tunnel có state UNKNOWN có thể hoàn toàn bình thường trong mô hình của nó.

Chọn một interface từ output, ví dụ đặt biến sau khi đã xác minh:

~~~bash
net_if='ten-interface-thuc-te'
ip link show dev "$net_if"
ip -4 address show dev "$net_if"
ip -6 address show dev "$net_if"
~~~

Không chạy nguyên tên placeholder. Nếu không có inet6 ngoài loopback hoặc link-local, ghi đúng trạng thái; không thêm một địa chỉ ví dụ để làm bảng đẹp.

### 13.3. Đọc address state/lifetime

Một số từ thường thấy:

| Từ/thuộc tính | Câu hỏi cần đặt |
|---|---|
| scope host/link/global | Address có phạm vi nào theo mô hình kernel? |
| valid_lft | Address còn hợp lệ bao lâu theo thông tin hiện tại? |
| preferred_lft | Còn được ưu tiên cho kết nối mới theo cơ chế tương ứng không? |
| tentative | Đang ở giai đoạn kiểm tra/chuẩn bị sử dụng theo cơ chế? |
| dadfailed | Có dấu hiệu DAD thất bại cần điều tra? |
| deprecated | Không còn preferred như trước, khác việc đã bị xóa ngay |
| temporary/dynamic | Cờ/lifetime cần hiểu theo family và nguồn cấu hình |

Không coi mọi dynamic address là bằng chứng duy nhất của DHCP; IPv6 tự cấu hình/lifetime cũng liên quan. Không coi “deprecated” là tên một subnet.

Các thuộc tính address và lifetime được giải thích trong [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html). Không dùng bài này để tự xóa một address đang tentative/dadfailed trước khi biết nguyên nhân.

### 13.4. Đọc route của từng family

~~~bash
ip -4 route show
ip -6 route show
ip -4 rule show
ip -6 rule show
~~~

Tìm connected/on-link routes, route mặc định và interface/next hop. Nếu máy có policy routing, có thể cần đọc bảng được rule chỉ ra, không chỉ main.

Lệnh đọc mọi bảng khi cần ngữ cảnh:

~~~bash
ip -4 route show table all
ip -6 route show table all
~~~

Output có local/host/broadcast route khác với một bảng route LAN giản lược. Không xóa những dòng đó để làm máy giống ví dụ.

Ghi riêng route của IPv4 và IPv6. Một default route IPv4 không dùng để kết luận đã có default route IPv6.

### 13.5. Route lookup không phát phép thử kết nối

Có thể hỏi kernel cách chọn route cho một đích tài liệu:

~~~bash
ip -4 route get 203.0.113.10
ip -6 route get 2001:db8:ffff::10
~~~

Các lệnh này thực hiện lookup, không ping hoặc kết nối tới các host tài liệu đó. Nếu không có route, ghi lỗi/điều kiện thực; không thêm route để vượt bước.

Nếu có kết quả, nhận diện dev, via nếu có và src được chọn. Kết quả phụ thuộc input lookup, namespace và policy hiện tại; luồng thật có source/mark/VRF khác có thể cần lookup tương ứng.

Không ghi “server203.0.113.10 truy cập được” vì lệnh route get thành công. Chỉ ghi “kernel có kết quả lookup cho input đã dùng”. Xem [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

### 13.6. Đọc bảng neighbor, không sửa cache

~~~bash
ip -4 neigh show
ip -6 neigh show
~~~

Nếu muốn giới hạn theo interface đã xác minh:

~~~bash
ip -4 neigh show dev "$net_if"
ip -6 neigh show dev "$net_if"
~~~

Nhận diện IP neighbor, interface, lladdr nếu có và trạng thái:

- REACHABLE: thông tin reachability còn trong trạng thái xác nhận theo cơ chế.
- STALE: đã có mapping nhưng cần cơ chế xác nhận lại khi thích hợp; không tự là mất kết nối.
- INCOMPLETE: chưa hoàn tất resolution.
- FAILED: validation/resolution đã thất bại theo trạng thái ghi nhận.

Bảng trống có thể đơn giản vì chưa có neighbor entry cần giữ hoặc bạn nhìn một namespace/interface khác. Không buộc có MAC của mọi server bên ngoài trong bảng.

Đọc [ip-neighbour(8)](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html) khi cần chi tiết. Lab không flush, add hoặc replace neighbor entry; không cố tạo traffic tới cả subnet để làm bảng đầy.

### 13.7. Tính một prefix từ dữ liệu thật

Chọn một address IPv4/prefix không phải loopback nếu có. Viết ra:

~~~text
Interface:
Address/prefix:
Mask:
Network:
Broadcast theo mô hình subnet phù hợp:
Dải host lý thuyết nếu là subnet thông thường:
Route tương ứng có thấy không:
Next hop cho đích được chọn trong lookup:
~~~

Nếu là /31, /32, point-to-point, một kiểu link đặc biệt hoặc chỉ có IPv6, không ép vào bảng/24. Dùng nhánh giải thích phù hợp hoặc tính bài giả định ở phần bài tập.

Với IPv6, viết address dạng đầy đủ/rút gọn và prefix chuẩn hóa, nhưng không tính broadcast. Đối chiếu route/on-link thực thay vì chỉ kết luận từ số64.

### 13.8. Phép thử loopback tùy chọn

Nếu ping đã có và môi trường cho phép:

~~~bash
ping -4 -c 2 127.0.0.1
ping -6 -c 2 ::1
~~~

Đây là hai phép thử local hữu hạn, không kiểm tra LAN, gateway, DNS hoặc Internet. Nếu IPv6 bị tắt hoặc thiếu quyền/công cụ, ghi điều kiện đó; không thay cấu hình để bắt buộc cả hai thành công.

Ping không phải bài thử một dịch vụ TCP/UDP cụ thể. Không dùng thành công của loopback để ghi “mạng hoạt động hoàn chỉnh”.

Lab không có bước ping broadcast, quét subnet hoặc dùng địa chỉ tài liệu như một host Internet thật.

### 13.9. Kết quả cần nộp và giới hạn

Báo cáo ngắn gồm:

- Các interface liên quan, loại link/MAC khi phù hợp.
- Address/prefix và scope của từng family.
- Một phép tính subnet IPv4 hoặc prefix IPv6 có giải thích.
- Default/on-link route và next hop của một lookup.
- Một vài neighbor entry nếu đã có, hoặc ghi bảng trống.
- Kết quả loopback nếu làm và điều nó chưa kiểm chứng.

Lab chứng minh khả năng đọc trạng thái và suy luận lớp/prefix. Nó không chứng minh persistence sau boot, dịch vụ ngoài máy, VLAN end-to-end, firewall hay đường IPv6/IPv4 qua Internet.

Các lệnh đọc phản ánh trạng thái kernel hiện tại. Nguồn cấu hình lâu dài trên Ubuntu có thể do Netplan và renderer/công cụ quản lý của hệ thống; muốn thay cấu hình phải có bài toán và kế hoạch riêng.

## 14. Hai ví dụ nối các khái niệm

### 14.1. IPv4: cùng ba octet chưa chắc cùng subnet

Dữ liệu giả định của một VM:

~~~text
Interface: enp1s0
MAC_A: 02:00:00:00:00:0a
Address: 192.168.50.77/26

Routes:
192.168.50.64/26 dev enp1s0
default via 192.168.50.65 dev enp1s0

Neighbors đã có:
192.168.50.65 → MAC_G
192.168.50.100 → MAC_B
~~~

Giả định cùng link đúng thiết kế, không có route/rule khác, không NAT/tunnel/proxy.

Tính subnet của A:

~~~text
Mask:       255.255.255.192
Network:    192.168.50.64
Broadcast:  192.168.50.127
Host thường:192.168.50.65 – 192.168.50.126
~~~

Hai đích có đường khác nhau:

| Đích IP | Route trong ví dụ | Next hop trên link | MAC đích ở frame do A gửi |
|---|---|---|---|
| 192.168.50.100 | Connected /26 | Chính .100 | MAC_B |
| 192.168.50.150 | Default | Gateway .65 | MAC_G |

Ở hàng thứ hai, IP đích vẫn là192.168.50.150. Không đổi thành .65; .65 là next hop của chặng này.

Nếu không có neighbor entry cho .65, hệ thống cần thực hiện resolution theo cơ chế của link. Nếu .65 không phản hồi, việc tính đúng subnet và có default route vẫn chưa đủ để liên lạc với .150.

Nếu .100 được đặt ở một VLAN tách biệt không có bridge/proxy phù hợp, phép tính cùng /26 không tự nối hai link. Cần kiểm tra topology và thiết kế địa chỉ, không sửa DNS để giải một lỗi layer2.

### 14.2. IPv6: gateway link-local là điều bình thường

Dữ liệu giả định:

~~~text
Interface: enp1s0
Address: 2001:db8:10:1::20/64
Có on-link route: 2001:db8:10:1::/64 dev enp1s0
Default: via fe80::1 dev enp1s0
~~~

Tất cả global-looking address trong ví dụ đều thuộc dải tài liệu, không dùng như server thật.

Với đích `2001:db8:10:1::30`, on-link route của ví dụ cho phép xử lý neighbor đích trên link đó. Với đích `2001:db8:20:1::30`, default route chỉ tới next hop `fe80::1` trên enp1s0.

Không có mâu thuẫn giữa IP đích phạm vi lớn hơn link-local và địa chỉ gateway là link-local. Gateway address định vị next hop trên link hiện tại; packet bên trong vẫn hướng tới đích cuối.

Nếu có hai interface và cả hai link đều có một router tên `fe80::1`, phải biết dev/zone nào. Không bỏ interface rồi coi hai neighbor đó là cùng router toàn cục.

## 15. Những lỗi suy luận thường gặp

| Nhận định | Vì sao chưa đúng | Cách sửa cách đọc |
|---|---|---|
| “192.168.x.x thì mask luôn /24” | Private range không quyết định prefix đang cấu hình | Đọc đầy đủ address/prefix và route |
| “Cùng ba octet thì cùng mạng” | /25, /26, /23, /20 có ranh giới khác | Tính AND hoặc khoảng khối |
| “Địa chỉ cuối .0/.255 luôn cấm host” | Ý nghĩa phụ thuộc toàn bộ host bits của prefix | Xác định network/broadcast thực |
| “Gateway luôn .1” | Đó chỉ là một quy ước phổ biến | Đọc via của route và thiết kế |
| “Gửi ra Internet cần MAC server Internet” | Host cần link-layer của next hop hiện tại | Đọc route trước neighbor |
| “MAC là ID không thể thay đổi” | Có local/random/virtual address và nhiều interface | Xem loại link và cơ chế quản lý |
| “ARP trả IP cho tên website” | ARP giải mapping trên link, DNS xử lý tên | Tách name resolution và neighbor resolution |
| “IPv6 dùng ARP” | IPv6 dùng ND/ICMPv6 | Đọc neighbor và thông tin IPv6 phù hợp |
| “IPv6 cũng trừ network/broadcast” | IPv6 không có broadcast kiểu IPv4 | Tính prefix và xét quy tắc IPv6 riêng |
| “Mọi IPv6 phải /64” | Route/delegation/p2p có các độ dài khác | Xác định vai trò prefix và cơ chế link |
| “IPv6 có nhiều address là lỗi” | Scope/stable/temporary có thể cùng tồn tại | Đọc lifetime/trạng thái từng address |
| “scope global nghĩa đã có Internet” | Thuộc tính không phải phép thử đường truyền | Xem address, route, neighbor, policy và service |
| “Metric thấp thắng mọi route” | Prefix/rule/table được xét theo ngữ cảnh | Hiểu longest prefix match và policy |
| “Route get thành công nghĩa ping được” | Lookup không thử truyền packet tới đích | Báo đúng giới hạn của phép kiểm tra |
| “Ping loopback được là LAN tốt” | Loopback chỉ kiểm tra local tương ứng | Tách local, link, IP path và ứng dụng |

Dùng bảng này để đặt câu hỏi cụ thể, không biến nó thành một loạt thay đổi cấu hình. Quan sát ở lớp nào thì kết luận trong phạm vi chứng cứ của lớp đó.

## 16. Bài tập tự thực hành và phân tích

Làm phần đề trước khi đọc đáp án ở phần 17. Mỗi bài tình huống độc lập. Không gán các địa chỉ tài liệu vào mạng thật, không phát broadcast hoặc quét một dải để làm bài.

### Bài 1 — Xác định định danh và lớp

Phân loại các giá trị sau theo chức năng:

~~~text
app.example.test
02:00:00:00:00:0a
192.0.2.10
2001:db8:1234:56::10
443
192.168.50.64/26
~~~

Giá trị nào tự đủ để chứng minh một ứng dụng HTTPS truy cập được? Vì sao port443 chưa xác định được TCP hay UDP nếu không có ngữ cảnh?

### Bài 2 — Đóng gói khi qua gateway

Mô hình không NAT/tunnel/proxy:

~~~text
A: 192.168.10.20/24, MAC_A
Gateway: 192.168.10.1, MAC_G
Server xa: 203.0.113.20
Default qua gateway; không có route cụ thể hơn.
~~~

Khi A gửi packet tới server, IP đích và MAC đích của frame trên LAN A là gì? A có cần tìm MAC của server xa bằng ARP không?

### Bài 3 — /27 đầy đủ

Với `192.168.10.158/27`, tính:

- Mask.
- Network và broadcast.
- Dải host thông thường.
- Tổng địa chỉ và host lý thuyết.
- Địa chỉ158 có phải network/broadcast không?

Nêu phép tính octet cuối hoặc ranh giới bước nhảy.

### Bài 4 — Prefix ở octet thứ ba

Với `10.20.30.77/20`, viết network, broadcast và dải host theo mô hình subnet thông thường. Vì sao10.20.30.0/20 không phải cách chuẩn hóa đúng network của address đó?

### Bài 5 — Hai địa chỉ có cùng subnet không?

Giả định mỗi cặp dùng cùng prefix ghi trong câu, có connected route tương ứng và không có policy đặc biệt:

1. 192.168.50.77 và192.168.50.100 với /26.
2. 192.168.50.77 và192.168.50.150 với /26.
3. 172.20.8.255 và172.20.9.0 với /23.

Chỉ kết luận về khối prefix tính toán. Có được từ đó bảo đảm cùng VLAN và ping thành công không?

### Bài 6 — Chia /24 thành /26

Chia `192.168.90.0/24` thành bốn /26. Ghi network, broadcast và dải host của mỗi khối. Mỗi khối có bao nhiêu host lý thuyết theo mô hình thông thường?

### Bài 7 — Chọn subnet tối thiểu

Một subnet IPv4 thông thường cần 60 địa chỉ host, trong đó đã gồm gateway và toàn bộ địa chỉ phải gán theo yêu cầu bài. Chưa thêm biên tăng trưởng ngoài số đã cho.

Prefix dài nhất nào đủ? Viết số tổng và số host. Nếu nhu cầu tăng thành63 địa chỉ host thì còn dùng prefix đó không?

### Bài 8 — /31 và /32

1. Trong point-to-point hỗ trợ RFC3021, `192.0.2.20/31` gồm hai endpoint nào?
2. Có dùng2^1−2 để kết luận không có endpoint không?
3. `192.0.2.20/32` chứa bao nhiêu address? Nó có tự chứng minh host không thể giao tiếp không?
4. Vì sao không lấy /31 làm mặc định cho LAN người dùng chỉ vì tiết kiệm?

### Bài 9 — VLSM không chồng lấp

Có khối `192.168.100.0/24`. Cần ba subnet thông thường có lần lượt100,50,20 địa chỉ host; các nhu cầu đã gồm mọi host cần dùng của từng nhóm.

Chọn prefix và một phương án căn chỉnh cấp khối lớn trước. Ghi phần chưa cấp nếu có. Không đặt một khối bắt đầu ở host cuối khối trước.

### Bài 10 — Summary có đúng ranh giới không?

Hai cặp sau có gộp thành đúng một /23 chỉ chứa hai /24 được nêu không?

1. 192.168.10.0/24 và192.168.11.0/24.
2. 192.168.11.0/24 và192.168.12.0/24.

Giải thích bằng ranh giới của /23, không chỉ nói chúng liên tiếp.

### Bài 11 — Longest prefix match

Trong cùng bảng được chọn, không có rule/policy khác:

~~~text
10.0.0.0/8 via G1 metric 20
10.20.0.0/16 via G2 metric 100
10.20.30.0/24 via G3 metric 500
default via G4 metric 1
~~~

Với đích10.20.30.8, chọn next hop nào trong mô hình này? Vì sao metric1 của default không tự thắng? Kết quả chọn route có chứng minh G3 đang hoạt động không?

### Bài 12 — Rút gọn IPv6

Chuẩn hóa:

~~~text
2001:0DB8:0000:0000:0020:0000:0000:0001
~~~

Viết dạng đầy đủ của:

~~~text
2001:db8:1234:56::ab
~~~

Vì sao `2001::db8::1` không hợp lệ? Vì sao không được rút nhóm5600 thành56?

### Bài 13 — Chia prefix IPv6

1. Một /48 chứa bao nhiêu/64?
2. Một /56 chứa bao nhiêu/64?
3. Với `2001:db8:1200:3400::/56`, các /64 `...:3401::/64`, `...:34ff::/64` và `...:3500::/64` có thuộc khối không?
4. Có tính broadcast cho mỗi /64 rồi trừ hai như IPv4 không?

### Bài 14 — Scope, loại address và gateway

Phân biệt:

~~~text
::1
::
fe80::1%enp1s0
fd12:3456:789a:1::20
2001:db8:10:1::20
::/0
~~~

Một default route IPv6 qua `fe80::1 dev enp1s0` có hợp lý không? Phần%enp1s0 có làm address dài hơn 128 bit không?

### Bài 15 — SLAAC và on-link

Một host có address IPv6/64 nhưng bạn chưa xem route/RA. Một người kết luận mọi address chung64 bit đầu đều chắc chắn được gửi trực tiếp trên link.

Vì sao cần thận trọng? Hãy tách các câu hỏi về cấp address, on-link prefix, default router và source address.

### Bài 16 — Đọc giới hạn của lab

Bạn quan sát được:

~~~text
Interface có IPv4 và IPv6 link-local.
Có default route IPv4.
Không thấy default route IPv6.
IPv4 route get tới đích tài liệu thành công.
Neighbor gateway là STALE.
Ping127.0.0.1 thành công.
~~~

Có thể báo “IPv4/IPv6 Internet và HTTPS đều tốt” không? Nêu ít nhất bốn điều chưa được kiểm chứng và giải thích STALE có bắt buộc là lỗi không.

### Bài 17 — Private và địa chỉ đặc biệt

1. 172.32.1.10 có thuộc dải private172.16.0.0/12 không?
2. 100.64.10.20 có phải một địa chỉ RFC1918 không?
3. 203.0.113.10 dùng trong bài có phải server Internet thật để ping không?
4. Private IP có đồng nghĩa không thể được route trong mạng nội bộ hoặc tự được bảo vệ không?

### Bài 18 — Viết báo cáo có giới hạn rõ

Từ một máy Ubuntu được phép đọc, hoặc dữ liệu giả định ở phần14 nếu chưa có VM, viết báo cáo6–10 dòng gồm:

- Interface và family/address/prefix đang xét.
- Một kết quả tính prefix.
- Route/next hop và neighbor nếu có.
- Phép thử/lookup đã thực hiện.
- Điều đã biết và ít nhất hai điều chưa kiểm chứng.

Không tự điền một lệnh đã chạy nếu bạn chỉ đọc ví dụ.

## 17. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Tên thuộc phần name resolution/application; MAC là định danh link-layer Ethernet trong ví dụ; hai address thuộc IPv4/IPv6;443 là số port theo ngữ cảnh vận chuyển; prefix/26 mô tả một khối địa chỉ.

Không giá trị riêng lẻ nào chứng minh HTTPS truy cập được. Cần các lớp đường truyền, DNS nếu dùng tên, giao thức/port, listener, policy và TLS/ứng dụng phù hợp. TCP và UDP có không gian port theo giao thức riêng;443 không tự quyết định giao thức nếu thiếu ngữ cảnh.

### Đáp án 2

IP đích là203.0.113.20. Frame Ethernet của chặng LAN A có MAC đích làMAC_G.

A cần mapping IPv4 gateway192.168.10.1 tới MAC_G trong mô hình Ethernet này, không ARP MAC của server xa. Router ở chặng sau dùng link-layer riêng của chặng đó. Kết quả đúng này vẫn chưa kiểm chứng reachability của server.

### Đáp án 3

/27 là255.255.255.224, bước nhảy 32.158 thuộc khối128–159.

~~~text
Network:    192.168.10.128/27
Broadcast:  192.168.10.159
Host thường:192.168.10.129 – 192.168.10.158
Tổng:       32
Host thường:30
~~~

158 là host cuối trong mô hình này. Không loại nó chỉ vì gần159. Có thể kiểm tra158 AND224=128 ở octet cuối.

### Đáp án 4

~~~text
Network:    10.20.16.0/20
Broadcast:  10.20.31.255
Host thường:10.20.16.1 – 10.20.31.254
~~~

Mask ở octet thứ ba là240, bước 16;30 thuộc khoảng 16–31.30 AND240=16, nên network chuẩn hóa không giữ nguyên30 hay77 ở phần host.

### Đáp án 5

1. Có, cùng192.168.50.64/26.
2. Không:77 thuộc.64/26;150 thuộc.128/26.
3. Có, cùng172.20.8.0/23; broadcast của khối là172.20.9.255, nên hai address được nêu vẫn thuộc dải host thông thường.

Không bảo đảm cùng VLAN hoặc ping. Cần topology, route, address usable/không trùng, policy và đường truyền thực. Bài chỉ cung cấp kết luận prefix dưới giả định.

### Đáp án 6

| Network | Broadcast | Host thường |
|---|---|---|
| 192.168.90.0/26 | 192.168.90.63 | .1–.62 |
| 192.168.90.64/26 | 192.168.90.127 | .65–.126 |
| 192.168.90.128/26 | 192.168.90.191 | .129–.190 |
| 192.168.90.192/26 | 192.168.90.255 | .193–.254 |

Mỗi khối64 địa chỉ,62 host lý thuyết thông thường. Không có một khối /26 bắt đầu tại.63 hoặc.100.

### Đáp án 7

/26 là prefix dài nhất đủ 60 host theo giả định: tổng64, host thông thường62. /27 chỉ có 30 host nên không đủ.

/26 không đủ 63 host theo mô hình này, cần ít nhất/25 có 126 host. Không quên các reserve riêng của nhà cung cấp/thiết kế nếu chuyển từ bài tính sang môi trường thật.

### Đáp án 8

1.192.0.2.20 và192.0.2.21.
2.Không; /31 point-to-point hỗ trợ cơ chế riêng, cả hai là endpoint.
3./32 có một address. Nó không tự ngăn giao tiếp; next hop/link/route phải được thiết kế phù hợp.
4.LAN nhiều host và các cơ chế/config của nó khác liên kết hai endpoint. Cần đúng loại link và hỗ trợ, không lấy ngoại lệ để bỏ qua yêu cầu thiết kế.

Công thức2^h−2 chỉ áp trong mô hình được xác định, không phải luật cho mọi prefix.

### Đáp án 9

Một phương án:

~~~text
100 host: 192.168.100.0/25       khối .0–.127
50 host:  192.168.100.128/26     khối .128–.191
20 host:  192.168.100.192/27     khối .192–.223
Chưa cấp: 192.168.100.224/27     khối .224–.255
~~~

Sức chứa host lần lượt126,62,30 theo mô hình thông thường. Cấp cả block, không để subnet B chiếm broadcast hay host cuối của A.

Đây là một phương án số học, chưa quyết định VLAN, firewall, DNS/DHCP hay naming.

### Đáp án 10

Cặp1 gộp đúng thành 192.168.10.0/23, bao phủ octet thứ ba10–11.

Cặp2 không phải một /23 chứa đúng11–12. Ranh giới cặp/23 ở octet này là0–1,2–3,...,10–11,12–13. Một summary lớn hơn có thể phủ cả11 và12 nhưng còn phủ thêm vùng khác; phải là quyết định có chủ đích.

### Đáp án 11

G3 theo route10.20.30.0/24 vì nó khớp cụ thể nhất trong bảng/giả định đã cho. Metric1 của default không bỏ qua longest prefix match.

Lookup không thử G3, neighbor, đường về hay service. Cũng không mở rộng kết quả của một bảng giản lược thành khẳng định về mọi rule/VRF/mark của hệ thống thật.

### Đáp án 12

Dạng chuẩn hóa:

~~~text
2001:db8::20:0:0:1
~~~

Dạng đầy đủ:

~~~text
2001:0db8:1234:0056:0000:0000:0000:00ab
~~~

Hai dấu:: trong cùng address làm không xác định được mỗi chỗ thay bao nhiêu nhóm0.5600 và56 là hai giá trị hexadecimal khác nhau; chỉ bỏ leading zeros, không bỏ trailing zeros tùy ý.

### Đáp án 13

1.2^16=65536 khối /64.
2.2^8=256 khối /64.
3.3401 và34ff thuộc khối;3500 không thuộc vì/56 giữ hai chữ số đầu 34 của nhóm thứ tư trong ví dụ.
4.Không có broadcast IPv6 để trừ theo công thức IPv4.2^64 là số giá trị toán học của /64; khả năng chọn/gán address còn phải xét quy tắc IPv6 cụ thể.

### Đáp án 14

- ::1 là loopback.
- :: là unspecified.
- fe80::1%enp1s0 là link-local có zone chọn interface local.
- fd12:3456:789a:1::20 là address trong không gian ULA.
- 2001:db8:10:1::20 thuộc dải tài liệu.
- ::/0 là default prefix IPv6, không phải một host.

Gateway link-local cùng dev là hợp lý trong mô hình IPv6. Zone không thêm bit vào address và không có giá trị như một tên interface toàn cục.

### Đáp án 15

IPv6 tách quyết định gán address và thông tin on-link. Có address/64 không tự thay việc kiểm tra route/RA, và cùng prefix toán học chưa đủ chứng minh topology.

Cần hỏi: address được tạo/cấp thế nào và có usable chưa; prefix nào được xem on-link; default router/route nào tồn tại; source address nào được chọn cho đích đang xét. DHCPv6/SLAAC và RA có vai trò khác nhau, không ghép mọi kết quả thành một cờ “đã có IPv6”.

### Đáp án 16

Không báo toàn bộ Internet/HTTPS tốt. Dữ liệu mới cho thấy address/route state, một lookup và loopback IPv4.

Chưa kiểm chứng ít nhất: truyền tới gateway/đích ngoài máy, đường về, DNS, TCP/UDP port, TLS/HTTP, IPv6 beyond-link và persistence sau boot. Không có default IPv6 route cũng không loại trừ mọi route IPv6 cụ thể; phải đọc bảng đầy đủ cho đích muốn xét.

STALE không bắt buộc là lỗi; mapping đã có nhưng cần cơ chế xác nhận lại theo trạng thái. Không flush cache chỉ vì đọc thấy từ này.

### Đáp án 17

1.Không;172.16/12 chạy tới172.31, không gồm172.32.
2.Không;100.64/10 là shared address space riêng.
3.Không;203.0.113/24 là dải tài liệu, không được coi một host Internet thật để xác minh.
4.Private có thể được route trong mạng riêng theo thiết kế. Nó không tự mã hóa, xác thực hoặc thay firewall.

Không suy ngược rằng mọi address ngoài RFC1918 đều là public unicast có thể truy cập được.

### Đáp án 18

Một mẫu dựa trên dữ liệu giả định, phải ghi rõ chưa chạy trên VM:

~~~text
Phân tích dữ liệu giả định, không phải kết quả lệnh đã thực hiện.
Interface enp1s0, IPv4 192.168.50.77/26, MAC_A.
Network tính được192.168.50.64/26, broadcast192.168.50.127.
Đích192.168.50.100 khớp connected route của ví dụ.
Đích192.168.50.150 đi theo default qua192.168.50.65.
Frame của A ở chặng này dùng MAC_G cho đích ngoài connected prefix.
Chưa kiểm chứng link/VLAN thực, neighbor resolution trực tiếp hay đường về.
Chưa kiểm chứng DNS, port ứng dụng, TLS hoặc persistence sau boot.
~~~

Nếu dùng máy thật, thay bằng output/số liệu thật và tên phép kiểm tra đã chạy. Không chép “đã ping” khi chỉ có route get.

## 18. Bảng ghi nhớ khi đọc một cấu hình mạng

| Bạn đang có | Có thể suy ra bước đầu | Cần thêm để kết luận giao tiếp |
|---|---|---|
| Tên DNS | Cần name resolution theo ngữ cảnh | Kết quả resolve và sự phù hợp với dịch vụ |
| MAC | Định danh link-layer khi loại link dùng MAC | Link/VLAN, mapping và next-hop context |
| IPv4 hoặc IPv6 đơn lẻ | Giá trị address/family | Prefix, scope, state, route/source |
| Address/prefix | Khối bit tính toán và dữ kiện cấu hình | On-link/topology/route thực |
| Route | Đường dự kiến theo rule/table/input | Neighbor, policy, đường truyền và đường về |
| Neighbor entry | Mapping/trạng thái next hop tại thời điểm đọc | Reachability/dịch vụ theo phép kiểm chứng phù hợp |
| Ping reply | Một trao đổi ICMP thành công trong điều kiện đó | Port/giao thức/ứng dụng khác nếu mục tiêu là dịch vụ |
| Kết nối ứng dụng thành công | Kết quả của request/endpoint đã thử | Phạm vi, tính ổn định, các family và thời điểm khác |

Mỗi lớp cung cấp một phần bằng chứng. Khi quản trị Ubuntu, giữ rõ address/prefix, next hop, interface và family sẽ giúp chuyển từ việc nhìn một chuỗi IP sang giải thích đúng cách packet được xử lý.
