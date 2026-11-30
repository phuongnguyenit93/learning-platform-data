# Địa chỉ MAC, địa chỉ IP, cổng và tên miền

> **Chương:** Mạng và Internet  
> **Trọng tâm:** Phân biệt bốn cách nhận diện thường xuất hiện khi chương trình trao đổi dữ liệu: **địa chỉ MAC**, **địa chỉ IP**, **cổng giao vận** và **tên miền**. Hiểu chúng được dùng ở tầng nào, ai quản lý, thay đổi ra sao, được ánh xạ bằng giao thức nào và phối hợp thế nào để một chương trình truy cập một dịch vụ qua Internet.

Khi bạn nhập `https://www.example.com/books` vào trình duyệt, điều gì cho phép dữ liệu đi từ máy bạn tới dịch vụ web, rồi phản hồi quay trở lại đúng chương trình?

Có thể nghe những câu:

- “Tên máy chủ là `www.example.com`.”
- “Địa chỉ IP của máy chủ là một địa chỉ IPv4 hoặc IPv6.”
- “Máy chủ web thường lắng nghe cổng 443 khi dùng HTTPS.”
- “Laptop có địa chỉ MAC của card Wi-Fi, còn router có MAC trên giao diện mạng cục bộ.”

Các câu trên nói về **những loại định danh khác nhau**, không phải bốn cách viết của cùng một địa chỉ. Một lần truy cập dịch vụ có thể sử dụng **cả bốn**, nhưng mỗi loại trả lời một câu hỏi riêng.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích **MAC, IP, cổng và tên miền** lần lượt định danh điều gì và được sử dụng tại phạm vi nào.
2. Phân biệt **địa chỉ liên kết cục bộ** với **địa chỉ được định tuyến qua nhiều mạng**.
3. Đọc ví dụ địa chỉ **IPv4 32 bit**, **IPv6 128 bit**, địa chỉ **MAC 48 bit** và số cổng **16 bit**.
4. Hiểu **subnet/prefix**, default gateway và lý do gói tin đi Internet thường cần MAC của router cục bộ chứ không phải MAC của máy chủ ở xa.
5. Giải thích vai trò **ARP với IPv4** và **Neighbor Discovery với IPv6**.
6. Mô tả cách **DNS** ánh xạ tên miền thành bản ghi dữ liệu như A, AAAA, CNAME; hiểu caching, TTL, resolver và authoritative nameserver.
7. Hiểu vì sao **một tên có thể có nhiều IP**, **nhiều tên có thể cùng một IP**, và cùng một máy có thể có nhiều giao diện/địa chỉ.
8. Mô tả cách **TCP/UDP ports** và socket endpoint phân biệt các luồng giao tiếp/dịch vụ.
9. Theo dõi một gói tin được **đóng khung lại trên từng chặng** mà vẫn giữ mục tiêu định tuyến ở tầng IP, trừ khi có cơ chế dịch địa chỉ hoặc đường hầm.
10. Giải thích NAT, DNS, DHCP, firewall, HTTPS và reverse proxy liên quan thế nào mà không đánh đồng chúng với nhau.
11. Tự phân tích lỗi kiểu “DNS không phân giải”, “IP có route nhưng TCP port không mở”, “tên miền đúng nhưng chứng chỉ TLS không hợp lệ”.
12. Thực hiện những bài tập mô hình hóa, tính toán prefix, phân tích sơ đồ đường đi và giải thích tình huống thực tế.

## 2. Một bức tranh tổng quan: bốn câu hỏi, bốn câu trả lời

| Khái niệm | Câu hỏi thường trả lời | Ví dụ | Phạm vi/cơ chế chính |
| --- | --- | --- | --- |
| **MAC address** | Trên liên kết cục bộ phù hợp, khung này đi tới giao diện nào? | `02:11:22:33:44:55` | Ethernet/Wi-Fi và các cơ chế tầng liên kết tương ứng. |
| **IP address** | Gói tin cần được định tuyến tới địa chỉ giao diện/đích mạng nào? | `192.0.2.20`, `2001:db8::20` | IPv4/IPv6, định tuyến giữa các mạng. |
| **Transport port** | Ở host và giao thức giao vận đó, dữ liệu dành cho dịch vụ/endpoint nào? | TCP `443`, UDP `53` | TCP/UDP và các giao thức sử dụng khái niệm port. |
| **Domain name** | Dịch vụ được đặt tên và tra cứu bằng tên dễ quản lý nào? | `www.example.com` | DNS, cấu hình dịch vụ và các giao thức ứng dụng. |

Một cách nhớ nhanh:

```text
www.example.com      -> tên gọi dịch vụ/host (theo ngữ cảnh)
192.0.2.20           -> địa chỉ IP đích trong ví dụ
TCP port 443         -> điểm đích của giao vận TCP trên host
02:11:22:33:44:55    -> địa chỉ MAC của một giao diện ở liên kết hiện tại
```

> **Quan trọng:** `192.0.2.20` và `2001:db8::20` thuộc các dải **dành cho tài liệu/ví dụ**, không được coi là địa chỉ dịch vụ Internet thực mà bạn phải kết nối khi thực hành. Các MAC ở đây cũng chỉ là giá trị minh họa.

### 2.1. Vì sao không chỉ dùng một loại địa chỉ?

Một mạng toàn cầu cần giải quyết nhiều bài toán:

- Truyền dữ liệu trên **một liên kết cụ thể**: các giao thức tầng liên kết phải biết đầu nhận khung.
- Chuyển dữ liệu **qua nhiều mạng/router**: cần mô hình địa chỉ logic và định tuyến.
- Chọn **đúng chương trình/dịch vụ** trên một máy: cần endpoint của tầng giao vận.
- Cho con người và ứng dụng dùng **tên ổn định, dễ quản lý**: cần hệ đặt tên và tra cứu.

Những nhiệm vụ này có phạm vi thay đổi khác nhau. Khi chuyển máy chủ sang IP mới, ta có thể cập nhật DNS thay vì yêu cầu mọi người nhớ IP mới; khi một gói qua router, MAC trên liên kết kế tiếp thay đổi nhưng địa chỉ IP đích vẫn có thể không đổi.

### 2.2. Đơn vị dữ liệu cũng khác nhau

Trong mô hình giản lược:

- **Frame** (*khung*) thuộc một giao thức liên kết như Ethernet.
- **IP packet/datagram** (*gói IP*) chứa header IP và dữ liệu tầng trên.
- **TCP segment** hoặc **UDP datagram** biểu diễn đơn vị của giao vận tương ứng.
- **HTTP request/response** là thông điệp của tầng ứng dụng.

Một HTTP message có thể trải qua nhiều segment và nhiều packet; **không nên suy “một frame = một request HTTP”**.

## 3. Các tầng giao thức và cách đóng gói (*encapsulation*)

Một mô hình dạy học quen thuộc là ghép tầng liên kết, tầng mạng, tầng giao vận và tầng ứng dụng của bộ TCP/IP.

```mermaid
flowchart TB
    A["Ứng dụng: DNS, HTTP, HTTPS"] --> B["Giao vận: TCP, UDP (và giao thức hiện đại khác)"]
    B --> C["Liên mạng: IPv4 / IPv6"]
    C --> D["Liên kết: Ethernet / Wi-Fi"]
    D --> E["Môi trường truyền: dây, sóng vô tuyến, cáp quang..."]
```

### 3.1. Ví dụ gói TCP trong khung Ethernet

```text
+---------------------------------------------------------------------+
| Ethernet header                                                     |
|  MAC nguồn | MAC đích | kiểu dữ liệu                                 |
+---------------------------------------------------------------------+
| IP header                                                           |
|  IP nguồn  | IP đích  | thông tin điều khiển IP                       |
+---------------------------------------------------------------------+
| TCP header                                                          |
|  TCP source port | TCP destination port | seq/ack/flags...          |
+---------------------------------------------------------------------+
| Dữ liệu ứng dụng (ví dụ một phần nội dung giao thức HTTPS)           |
+---------------------------------------------------------------------+
| Trailer/FCS của Ethernet khi truyền, theo định dạng frame           |
+---------------------------------------------------------------------+
```

Sơ đồ này chỉ là **hình minh họa**: kích thước header, VLAN tags, phân mảnh/chia segment, TLS, tunnel và cách thiết bị xuất/nhập frame thực tế có thể thay đổi cấu trúc.

### 3.2. Một trường không thay thế trường khác

Khung Ethernet có **địa chỉ MAC nguồn/đích**, bên trong có thể mang một gói IP với **địa chỉ IP nguồn/đích**, bên trong gói IP có thể chứa segment TCP với **cổng nguồn/đích**.

Vì vậy:

\[
\text{MAC destination}
\ne \text{IP destination}
\ne \text{TCP destination port}.
\]

Đây là **các giá trị khác kiểu, khác ý nghĩa**; ngay cả khi người học nhìn chúng trong cùng một packet capture cũng không được dùng thay nhau.

### 3.3. “Tầng” là cách phân chia trách nhiệm, không phải mọi hệ thống có cấu trúc giống hệt

Mô hình OSI 7 tầng và TCP/IP thường được dùng để giải thích. Thực tế:

- Wi-Fi/Ethernet có những đặc điểm framing và địa chỉ không hoàn toàn giống nhau.
- HTTP/3 dùng QUIC chạy trên UDP, trong khi HTTP/1.1 và HTTP/2 thường chạy trên TCP khi dùng HTTPS.
- VPN và tunnel có thể bọc một gói IP trong gói IP khác.
- Một ứng dụng có thể dùng API trực tiếp hoặc thư viện trừu tượng che bớt một số tầng.

Tuy nhiên, phân biệt **local link → IP routing → transport endpoint → application naming** vẫn là công cụ phân tích rất hữu ích.

## 4. Địa chỉ MAC: định danh tại tầng liên kết

**MAC** viết tắt của *Media Access Control*. Trong Ethernet và nhiều bối cảnh Wi-Fi, một địa chỉ MAC điển hình là giá trị **48 bit**, thường trình bày thành sáu octet ở hệ thập lục phân:

```text
02:11:22:33:44:55
|  |  |  |  |  |
6 octet × 8 bit = 48 bit
```

Các dấu phân cách có thể là dấu hai chấm, dấu gạch ngang hoặc nhóm hexa theo công cụ. Ngoài địa chỉ 48 bit phổ biến, còn có những định dạng định danh liên kết khác tùy công nghệ.

### 4.1. MAC gắn với giao diện và có thể thay đổi

Nói “MAC là số sê-ri cố định không thể đổi của thiết bị” là **không chính xác**:

- Một laptop có thể có **nhiều giao diện** (Wi-Fi, Ethernet, giao diện ảo), mỗi giao diện dùng một địa chỉ khác nhau.
- Địa chỉ có thể do nhà sản xuất đặt nhưng cũng có thể **được cấu hình phần mềm** hoặc **randomize** nhằm bảo vệ quyền riêng tư.
- Môi trường ảo và container có thể có các địa chỉ MAC được gán theo chính sách.
- Thiết bị mạng có thể có nhiều MAC cho nhiều interface/VLAN/chức năng.

MAC không phải định danh con người hay tài khoản, không thể dùng đơn độc để xác thực người dùng.

### 4.2. Unicast, multicast và broadcast

Trong Ethernet, có một số hình thức đích:

| Dạng | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **Unicast** | Nhắm tới một giao diện nhận trên liên kết phù hợp. | `02:11:22:33:44:55`. |
| **Multicast** | Nhắm tới một nhóm giao diện có quan tâm tới nhóm tương ứng. | Một số địa chỉ multicast Ethernet. |
| **Broadcast** | Phát tới những thành phần thuộc miền broadcast liên quan. | `ff:ff:ff:ff:ff:ff`. |

Broadcast không có nghĩa toàn bộ Internet sẽ nhận frame. **Router thông thường không chuyển tiếp broadcast Ethernet như một broadcast xuyên Internet**.

### 4.3. Hai bit đầu tiên của MAC 48 bit

Trong địa chỉ MAC kiểu EUI-48, bit thấp nhất của **octet đầu** cho biết địa chỉ thuộc nhóm individual/group; bit kế bên liên quan tới universal/local administration theo quy ước của loại địa chỉ này.

Ví dụ `02:11:22:33:44:55` có octet đầu `02` (nhị phân `00000010`), nên là **địa chỉ unicast, locally administered** trong cách diễn giải thông thường.

Điều này không chứng minh địa chỉ được “cấp phát duy nhất trên toàn thế giới”; địa chỉ local có thể trùng nếu cấu hình không quản lý.

### 4.4. Switch học địa chỉ MAC như thế nào?

Một Ethernet switch thông thường quan sát **MAC nguồn** của frame đến để học “MAC ấy hiện nằm sau cổng nào” trong phạm vi bảng forwarding/VLAN thích hợp. Khi cần gửi tới MAC đích:

- Nếu đã biết đường ra, switch chuyển frame tới cổng thích hợp.
- Nếu chưa biết unicast đích, switch có thể flood trong miền VLAN tương ứng.
- Broadcast được xử lý theo miền broadcast.

Bảng MAC của switch có **thời gian sống** và cập nhật khi topology thay đổi. Không nên suy bảng này là cơ sở dữ liệu MAC toàn Internet.

### 4.5. Wi-Fi không luôn có đúng hai trường MAC như sơ đồ Ethernet đơn giản

Khung 802.11 có thể mang nhiều trường địa chỉ tùy chế độ và chiều truyền qua access point. Khi Wi-Fi được bridge sang Ethernet, có các bước chuyển định dạng liên kết.

Vì vậy ví dụ “MAC nguồn, MAC đích” là mô hình logic để hiểu việc chuyển frame, **không phải mô tả chính xác mọi trường header của mọi loại khung Wi-Fi**.

## 5. Địa chỉ IP: định danh logic để định tuyến

**Internet Protocol (IP)** dùng các địa chỉ logic trong gói tin để các thiết bị có thể đưa dữ liệu qua nhiều mạng liên tiếp.

Hai phiên bản phổ biến:

| Phiên bản | Độ dài | Ví dụ tài liệu | Cách biểu diễn |
| --- | ---: | --- | --- |
| **IPv4** | 32 bit | `192.0.2.20` | Bốn octet thập phân, mỗi octet từ 0 đến 255. |
| **IPv6** | 128 bit | `2001:db8::20` | Nhóm hexa, có thể rút gọn bằng quy tắc IPv6. |

`192.0.2.0/24` và `2001:db8::/32` là các dải dùng cho **ví dụ/tài liệu**, không dùng làm endpoint công khai thật trong một bài kiểm thử mạng.

### 5.1. IP thường được cấu hình trên giao diện/endpoint, không phải “một máy chỉ có một IP”

Một máy có thể:

- Có IPv4 và IPv6 đồng thời (*dual stack*).
- Có nhiều địa chỉ trên cùng giao diện.
- Có địa chỉ riêng cho loopback, mạng nội bộ, VPN hoặc mạng container.
- Được cấp địa chỉ khác khi chuyển mạng.
- Có interface được bật/tắt, đổi địa chỉ theo DHCP hoặc quản trị thủ công.

Vì vậy “IP của máy” thường là cách nói rút gọn; khi phân tích packet phải hỏi **IP của giao diện nào, ở ngữ cảnh mạng nào và tại thời điểm nào**.

### 5.2. IP nguồn và IP đích

Trong mô hình định tuyến thông thường:

```text
IP source:      192.0.2.10
IP destination: 198.51.100.20
```

Router dựa vào **địa chỉ IP đích** cùng bảng định tuyến/chính sách để chọn next hop. IP nguồn cũng quan trọng cho phản hồi, kiểm tra policy và những giao thức tầng trên.

Trong một hành trình không có NAT/tunnel hay cơ chế thay đổi address, IP nguồn/đích của gói thường giữ nguyên qua các router; một số trường header như **TTL/Hop Limit** thay đổi khi đi qua router.

### 5.3. IP không phải lời hứa giao hàng chắc chắn

IP cung cấp dịch vụ truyền gói ở mức **best effort**: một gói có thể bị loại, đi khác đường hoặc đến sai thứ tự so với gói khác. IP không tự bảo đảm:

- Không mất gói.
- Gói đến theo đúng thứ tự.
- Chỉ gửi đúng một lần.
- Dữ liệu nội dung được mã hóa bí mật.
- Chỉ máy “đáng tin” mới có thể gửi tới bạn.

Các yêu cầu tin cậy, bảo mật và logic nghiệp vụ phải được giải quyết ở những giao thức/tầng thích hợp.

### 5.4. IP và subnet: địa chỉ mạng không phải cổng

Với IPv4, cách viết CIDR `192.168.1.20/24` nghĩa là có **24 bit đầu dành cho prefix mạng** theo cấu hình, chứ không có “cổng 24”.

Trong mô hình subnet IPv4 thông thường:

```text
Địa chỉ:       192.168.1.20
Prefix:        /24
Subnet mask:   255.255.255.0
Network:       192.168.1.0/24
```

Prefix giúp host quyết định một IP đích có nằm trong vùng **on-link** theo cấu hình/route hay cần gửi qua next hop.

Không nên suy chỉ từ sự giống nhau của vài octet rằng hai máy luôn giao tiếp trực tiếp; **route table**, prefix thực, VLAN và policy mới quyết định đường đi.

### 5.5. Default gateway

**Default gateway** thường là router next hop được cấu hình để xử lý những IP đích không khớp route cụ thể hơn.

Giả sử máy nguồn có:

```text
IP nguồn:       192.168.1.20/24
Default gateway:192.168.1.1
IP máy chủ xa:  203.0.113.10
```

Máy nguồn thấy địa chỉ `203.0.113.10` không thuộc subnet on-link cấu hình trên interface đó. Nó cần gửi gói **đến router 192.168.1.1 trên liên kết cục bộ**, chứ không cần tìm MAC thực của `203.0.113.10` ở phía xa Internet.

### 5.6. IP có thể là unicast, multicast, broadcast hoặc anycast theo giao thức

- **Unicast:** gửi đến một đích IP đơn thông thường.
- **Multicast:** gửi đến một nhóm đã được quản lý theo giao thức.
- **Broadcast:** đặc tính của IPv4 trong các tình huống tương ứng; **IPv6 không dùng broadcast**, thay bằng các cơ chế như multicast.
- **Anycast:** nhiều điểm có thể dùng cùng địa chỉ IP, hạ tầng định tuyến đưa yêu cầu tới một điểm phù hợp theo topology/policy.

Không nên suy một IP toàn cục luôn chỉ ra **một máy vật lý duy nhất**: NAT, load balancer, anycast, virtual IP và multihoming đều tạo các mô hình chia sẻ/ánh xạ khác nhau.

## 6. IPv4: cấu trúc, subnet và các dải địa chỉ cần biết

IPv4 có **32 bit**. Viết `192.168.1.20` tức bốn octet, tương đương:

```text
192          168          1            20
11000000 .   10101000 .   00000001 .   00010100
  8 bit        8 bit        8 bit        8 bit
```

Trong phạm vi bài học, ký pháp `/p` cho biết prefix có \(p\) bit. Khi mô hình hóa **một mạng con IPv4**:

\[
\text{số địa chỉ trong khối }/p=2^{32-p}.
\]

### 6.1. Tính mạng /24

Với `192.168.1.20/24`, 24 bit đầu là phần prefix:

```text
Network address:      192.168.1.0
Subnet mask:          255.255.255.0
Broadcast truyền thống: 192.168.1.255
Số địa chỉ khối:      2^(32-24) = 256
```

Trong cách bố trí subnet IPv4 truyền thống có network và directed broadcast reserved, thường tính **254 địa chỉ host dùng được**. Nhưng không được lấy phép trừ 2 làm quy tắc tuyệt đối cho mọi loại prefix: `/31` được dùng cho một số liên kết point-to-point theo quy tắc riêng, `/32` biểu diễn một địa chỉ, và một số tình huống thiết kế không dùng mô hình broadcast truyền thống.

### 6.2. Ví dụ /26

`192.168.1.70/26` có:

\[
2^{32-26}=64\text{ địa chỉ}.
\]

Mỗi khối /26 trải rộng 64 giá trị octet cuối trong dải /24 tương ứng:

```text
192.168.1.0   - 192.168.1.63
192.168.1.64  - 192.168.1.127     <- chứa 192.168.1.70
192.168.1.128 - 192.168.1.191
192.168.1.192 - 192.168.1.255
```

Vì vậy mạng chứa `192.168.1.70/26` là `192.168.1.64/26`; trong subnet IPv4 truyền thống, địa chỉ broadcast là `192.168.1.127`.

### 6.3. Địa chỉ IPv4 riêng (*private IPv4*)

Các dải RFC 1918 thường dùng trong mạng nội bộ:

| Dải | Ví dụ địa chỉ trong dải | Ghi chú |
| --- | --- | --- |
| `10.0.0.0/8` | `10.20.30.40` | Private, không được định tuyến công khai như địa chỉ Internet toàn cục thông thường. |
| `172.16.0.0/12` | `172.20.1.10` | Private; **không phải toàn bộ `172.0.0.0/8`**. |
| `192.168.0.0/16` | `192.168.1.20` | Private, phổ biến ở LAN gia đình. |

**Private** không có nghĩa “tự động an toàn”, “không thể bị truy cập từ nơi khác” hoặc “chỉ dùng được trên một LAN duy nhất”. VPN, định tuyến nội bộ, proxy, tunnel và lỗi cấu hình vẫn ảnh hưởng khả năng kết nối/độ an toàn.

### 6.4. Loopback, link-local và địa chỉ dành riêng

| Dải/địa chỉ IPv4 | Ý nghĩa điển hình |
| --- | --- |
| `127.0.0.0/8` | Loopback; `127.0.0.1` thường là địa chỉ tự truy cập của chính host. |
| `169.254.0.0/16` | IPv4 link-local theo cơ chế cấu hình tương ứng; không định tuyến xuyên router Internet như địa chỉ toàn cục. |
| `0.0.0.0` | Giá trị đặc biệt; trên API bind thường biểu diễn wildcard tất cả địa chỉ IPv4 cục bộ phù hợp. |
| `255.255.255.255` | Limited broadcast của IPv4 trong ngữ cảnh liên kết tương ứng. |
| `192.0.2.0/24` | Dành cho tài liệu (TEST-NET-1). |
| `198.51.100.0/24` | Dành cho tài liệu (TEST-NET-2). |
| `203.0.113.0/24` | Dành cho tài liệu (TEST-NET-3). |

Không nên cố ping hoặc dùng các TEST-NET address như thể đó là IP công khai thực của một dịch vụ. Chúng có ý nghĩa **đặt ví dụ không gây nhầm với hệ thống thật**.

### 6.5. Public IPv4 khác khả năng truy cập từ Internet

Một địa chỉ được phân bổ để định tuyến toàn cục **không bảo đảm** host ở đó có thể tiếp nhận kết nối inbound: firewall, ACL, nhà mạng, router, dịch vụ không lắng nghe hoặc chính sách định tuyến có thể từ chối.

Ngược lại, một host dùng private IP vẫn có thể gọi dịch vụ Internet thông qua **NAT, proxy hoặc một đường mạng thích hợp**.

## 7. IPv6: không chỉ là IPv4 có nhiều chữ số hơn

IPv6 có **128 bit**. Địa chỉ thường viết bằng tám nhóm hexa, mỗi nhóm 16 bit:

```text
2001:0db8:0000:0000:0000:0000:0000:0020
  |   |    |    |    |    |    |    |
  8 nhóm × 16 bit = 128 bit
```

Theo cách rút gọn IPv6, có thể:

- Bỏ các số 0 ở đầu mỗi nhóm (`0db8` → `db8`).
- Rút **một chuỗi liên tiếp các nhóm `0000`** bằng `::`, và chỉ dùng `::` **một lần** trong một địa chỉ.

Do đó ví dụ trên có thể viết `2001:db8::20`.

### 7.1. Những địa chỉ IPv6 thường gặp

| Địa chỉ/prefix | Vai trò điển hình |
| --- | --- |
| `::1/128` | Loopback IPv6. |
| `::/128` | Unspecified address, không phải đích unicast bình thường. |
| `fe80::/10` | Link-local IPv6; giao tiếp trong phạm vi liên kết tương ứng. |
| `fc00::/7` | Unique Local Address (ULA); trong thực tế thường gặp địa chỉ bắt đầu `fd...` được tạo theo quy tắc tương ứng. |
| `2001:db8::/32` | Prefix dành cho tài liệu/ví dụ. |
| `ff00::/8` | Nhóm địa chỉ multicast IPv6. |

### 7.2. IPv6 không dùng broadcast

Thay vì broadcast IPv4, IPv6 sử dụng **multicast** cho những công việc như tìm neighbor hoặc thông báo router. Đây không có nghĩa mọi gói multicast đều được phát tới toàn Internet; phạm vi multicast phụ thuộc địa chỉ và cấu hình mạng.

### 7.3. Địa chỉ link-local cần phạm vi giao diện

Một địa chỉ `fe80::...` có thể xuất hiện ở nhiều liên kết khác nhau. Vì thế khi một host có nhiều interface, việc chỉ viết `fe80::1` có thể không đủ xác định interface đích.

Nhiều công cụ/API sử dụng **zone identifier** như `%eth0` hoặc `%3` để chỉ phạm vi giao diện. Cú pháp chính xác phụ thuộc OS/công cụ; trong URI cần quy tắc escape riêng khi biểu diễn dấu `%`.

### 7.4. SLAAC, DHCPv6 và Router Advertisement

Trong mạng IPv6, host có thể nhận thông tin mạng và tự cấu hình địa chỉ nhờ những cơ chế như:

- **Router Advertisement (RA)** trong Neighbor Discovery.
- **Stateless Address Autoconfiguration (SLAAC)** theo điều kiện mạng.
- **DHCPv6** cho những thông tin/cách cấp phát tương ứng.
- Cấu hình tĩnh từ quản trị viên.

Không phải mọi mạng IPv6 bắt buộc có DHCPv6; không thể khẳng định “IPv6 luôn tự tìm DNS mà không cần cấu hình” hay “địa chỉ IPv6 nhất thiết suy ra từ MAC”.

### 7.5. Privacy addresses và địa chỉ tạm

Một hệ thống có thể tạo địa chỉ IPv6 tạm hoặc địa chỉ có phần định danh không dựa trực tiếp vào MAC để giảm khả năng theo dõi. Vì vậy không nên lấy bit cuối IPv6 để đoán MAC vật lý của thiết bị trong mọi trường hợp.

### 7.6. Prefix IPv6

Với `2001:db8:1234:5678::20/64`, 64 bit đầu là prefix mạng theo cách biểu diễn CIDR. Một prefix `/64` có:

\[
2^{128-64}=2^{64}\text{ giá trị địa chỉ có thể biểu diễn}.
\]

Con số lớn này **không** đồng nghĩa một router có thể xử lý số lượng host tương ứng trên một link thực tế; khả năng vận hành còn bị giới hạn bởi thiết kế, bảng neighbor, an ninh và tài nguyên.

## 8. Đường đi giữa hai mạng: MAC thay đổi theo chặng, IP đi cùng gói

Đây là khác biệt quan trọng nhất giữa MAC và IP khi truy cập Internet.

Giả sử:

- Client: `192.168.1.20/24`, MAC `02:11:22:33:44:55`.
- Gateway trên LAN client: `192.168.1.1`, MAC `02:aa:bb:cc:dd:01`.
- Server ở mạng khác: `203.0.113.10`, trong ví dụ logic **không xét NAT**.

```mermaid
flowchart LR
    C["Client IP 192.168.1.20"] -->|Frame LAN: MAC đích = MAC gateway| R1["Router: gateway 192.168.1.1"]
    R1 -->|Frame trên liên kết kế tiếp| R2["Router ở mạng tiếp theo"]
    R2 -->|Frame mạng đích| S["Server IP 203.0.113.10"]
```

### 8.1. Client chọn next hop bằng route

Client so IP đích với các route có sẵn; vì `203.0.113.10` nằm ngoài mạng on-link trong cấu hình ví dụ, nó chọn default gateway `192.168.1.1` làm next hop.

**IP đích của gói vẫn là `203.0.113.10`**. **MAC đích của frame trên LAN nguồn là MAC của gateway**, không phải MAC của server.

### 8.2. Router nhận frame, xử lý IP rồi đóng frame mới

Theo một đường forwarding thông thường:

1. Router nhận frame phù hợp với interface của nó.
2. Bóc phần liên kết và xét **header IP**.
3. Chọn route/next hop cho địa chỉ IP đích.
4. Cập nhật thông tin như TTL/Hop Limit theo quy tắc IP.
5. Đóng gói packet vào **frame mới phù hợp liên kết đầu ra**.

Vì vậy MAC nguồn/đích của **frame trên liên kết A** không được kỳ vọng trùng với MAC nguồn/đích của **frame trên liên kết B**.

### 8.3. MAC không “đi xuyên Internet” như địa chỉ đích định tuyến

Thông thường router định tuyến IP giữa các liên kết; nó không cần phổ biến MAC của một máy chủ ở xa tới mọi máy khách Internet. Đây là lý do một người ở Hà Nội hay TP.HCM truy cập cùng website không cần biết MAC của NIC máy chủ nơi đặt dịch vụ.

Tuy nhiên, trong VPN, bridge Layer 2 hoặc những đường hầm đặc biệt, **frame Ethernet có thể được bọc để đi qua mạng IP**. Khi đó cần phân biệt **địa chỉ MAC của frame bên trong tunnel** và **địa chỉ IP/khung ngoài dùng để vận chuyển tunnel**. Quy tắc phổ thông không bị sai; chỉ là có thêm lớp đóng gói.

### 8.4. Khi có NAT, IP cũng có thể thay đổi

Trong gia đình, router thường thực hiện dịch địa chỉ nguồn IPv4 khi client private đi ra Internet. Khi đó **IP nguồn trong packet ở phía ngoài** khác IP nguồn phía LAN. Ta sẽ phân tích NAT ở một mục riêng.

### 8.5. Phân biệt định tuyến và chuyển mạch

| Thiết bị/chức năng | Thông tin thường dùng | Mục tiêu |
| --- | --- | --- |
| Ethernet switch Layer 2 | MAC destination, VLAN và bảng forwarding. | Đưa frame tới liên kết cục bộ phù hợp. |
| IP router Layer 3 | IP destination, route table và policy. | Chuyển packet qua các mạng. |
| Firewall | Nhiều trường: IP, protocol, port, state, application policy. | Cho phép/chặn lưu lượng theo chính sách. |
| Load balancer/reverse proxy | Có thể dùng IP/port hoặc hostname/HTTP/TLS. | Phân phối/phục vụ request qua nhiều backend. |

Thiết bị vật lý hiện đại có thể kết hợp các chức năng trên. Phân loại nhằm giải thích **quy tắc forwarding**, không bắt buộc có bốn hộp thiết bị tách biệt.

## 9. ARP: tìm địa chỉ liên kết của next hop trong IPv4

Giả sử máy khách biết IP của gateway là `192.168.1.1` nhưng chưa biết MAC của interface gateway trên LAN. Với Ethernet IPv4 truyền thống, nó có thể dùng **Address Resolution Protocol (ARP)**.

```text
Client: “Ai có IPv4 192.168.1.1? Hãy cho 192.168.1.20 biết.”
             |
             v
       ARP request trên LAN
             |
             v
Gateway: “192.168.1.1 tương ứng MAC 02:aa:bb:cc:dd:01.”
             |
             v
         ARP reply
             |
             v
Client lưu ánh xạ vào ARP/neighbor cache theo chính sách OS
```

### 9.1. ARP hỏi địa chỉ nào?

Máy nguồn gửi packet tới server xa không nhất thiết ARP **IP của server**. Nó thường ARP **IP next hop trên liên kết hiện tại** (ví dụ gateway), vì địa chỉ liên kết cần cho **frame ở chặng đầu**.

Nếu IP đích thật sự nằm trong vùng được coi là on-link, máy có thể cần tìm MAC của IP đích ngay trên liên kết.

### 9.2. ARP không phải DNS

| ARP | DNS |
| --- | --- |
| Ánh xạ **IPv4 next hop/on-link → địa chỉ liên kết** trong môi trường phù hợp. | Tra cứu dữ liệu **tên miền → bản ghi DNS** (có thể chứa IPv4/IPv6). |
| Hoạt động trong phạm vi liên kết cục bộ. | Có hệ phân cấp, resolver và authoritative servers; có thể truy vấn vượt nhiều mạng. |
| Không tìm tên website. | Không cung cấp MAC của router LAN để gửi frame. |

Một máy có thể **phân giải DNS thành công** nhưng vẫn không gửi gói được vì vấn đề ARP/neighbor, route, firewall hoặc đường truyền.

### 9.3. ARP cache

Hệ điều hành lưu ánh xạ neighbor trong một thời gian thay vì hỏi lại cho mọi packet. Ánh xạ có thể hết hạn, được xác nhận lại, thay đổi khi thiết bị đổi interface hoặc khi topology có thay đổi.

Cache cải thiện hiệu năng nhưng có thể gặp **thông tin sai/cũ**. Trong phân tích mạng, việc thấy IP gateway đúng không đủ: cần xác minh neighbor entry trên đúng interface nếu nghi vấn tầng liên kết.

### 9.4. ARP không được thiết kế như cơ chế xác thực mạnh

Trong LAN không có bảo vệ thích hợp, một kẻ tấn công có thể phát thông tin ARP giả nhằm lừa máy khác gửi frame qua mình (*ARP spoofing/poisoning*).

Phòng vệ cần dựa vào thiết kế mạng, switch policy, kiểm soát thiết bị và các bảo vệ giao thức ứng dụng; **HTTPS/TLS** vẫn quan trọng để xác thực máy chủ và bảo vệ nội dung end-to-end theo mô hình tin cậy.

## 10. Neighbor Discovery (ND): chức năng tương ứng trong IPv6

IPv6 **không dùng ARP** để tìm neighbor. Nó dùng các thông điệp **ICMPv6 Neighbor Discovery**, gồm những vai trò như:

- **Neighbor Solicitation (NS):** tìm/kiểm tra neighbor.
- **Neighbor Advertisement (NA):** trả lời hoặc thông báo thông tin neighbor.
- **Router Solicitation (RS)** và **Router Advertisement (RA):** giúp host phát hiện router và thông tin cấu hình mạng.
- Một số cơ chế kiểm tra tính duy nhất địa chỉ/khả năng tiếp cận neighbor theo giao thức.

### 10.1. ND dùng multicast thay vì broadcast Ethernet ARP theo cách truyền thống

Trong IPv6 trên Ethernet, nhiều thông điệp ND được gửi tới **địa chỉ multicast** thích hợp, giúp hạn chế phân phối tới những bên không liên quan theo quy tắc giao thức.

Nhưng ND vẫn hoạt động trong **phạm vi liên kết** và có các quy tắc bảo mật riêng; không được coi việc dùng multicast tự động khiến ND không thể bị giả mạo.

### 10.2. IPv6 cần ICMPv6 cho nhiều chức năng quan trọng

Chặn vô tội vạ mọi ICMPv6 có thể làm hỏng Neighbor Discovery hoặc những chức năng thiết yếu khác. Firewall IPv6 nên **phân biệt loại thông điệp và ngữ cảnh cần thiết**, không đơn giản áp quy tắc “mọi ICMP là không cần thiết”.

### 10.3. ARP/ND không biến MAC thành danh tính ứng dụng

Sau khi tìm MAC của next hop, máy vẫn cần kiểm tra đúng IP, port, giao thức ứng dụng và các yêu cầu xác thực. ARP/ND chỉ phục vụ **tìm/duy trì thông tin lân cận và liên kết**, không xác nhận danh tính người dùng hay chứng chỉ website.

## 11. Tên miền: tên logic trong hệ thống DNS

Con người dễ nhớ `www.example.com` hơn một địa chỉ IP dài. **Domain Name System (DNS)** là hệ thống đặt tên phân cấp và tra cứu các bản ghi được quản lý phân tán.

### 11.1. Phân cấp từ phải sang trái

Xét `www.example.com`:

```text
                  .               root (gốc DNS)
                  |
                 com              top-level domain (TLD)
                  |
               example            tên miền cấp dưới .com
                  |
                 www              nhãn con
```

Tên đầy đủ có thể viết dạng có dấu chấm cuối `www.example.com.` để biểu diễn **fully qualified domain name** trong cú pháp DNS. Nhiều giao diện người dùng bỏ dấu chấm cuối cho thuận tiện.

Các phần giữa dấu chấm gọi là **nhãn** (*labels*). Độ dài nhãn và toàn tên bị giới hạn bởi quy tắc DNS; không thể đặt tùy ý chuỗi vô hạn.

### 11.2. Tên miền không bắt buộc là “một máy”

Một tên có thể chỉ:

- Một endpoint máy chủ cụ thể.
- Một dịch vụ được cân bằng tải qua nhiều IP.
- Một lớp proxy/CDN có nhiều máy phục vụ.
- Một tên cần tra cứu tiếp qua CNAME.
- Một chủ thể được dùng cho email, danh sách dịch vụ hoặc chứng nhận quyền quản lý.

Vì vậy **domain name** không đồng nghĩa **hostname vật lý** hay một máy có đúng một NIC.

### 11.3. Tên miền và URL khác nhau

```text
https://www.example.com:8443/books?q=network
|-----| |-------------| |--| |----| |-------|
scheme     host       port  path    query
```

Phân tích:

- `https` là **scheme**.
- `www.example.com` là **host dạng tên**.
- `8443` là **cổng được nêu tường minh**.
- `/books` là path.
- `q=network` là query string của URL.

**Tên miền không chứa path, port hay scheme.** Một URL có thể dùng **IP literal thay vì tên**, nhưng việc xác thực HTTPS và chọn virtual host có thể bị ảnh hưởng.

### 11.4. `localhost` không đồng nghĩa với tên Internet cần DNS toàn cầu

`localhost` thường được hệ thống cấu hình đặc biệt để trỏ tới loopback (`127.0.0.1` hoặc `::1`) theo chính sách resolver. Tên trong `hosts` file hoặc DNS nội bộ có thể được giải quyết mà không cần hỏi các authoritative servers của Internet công cộng.

Do đó **tra cứu host name** ở ứng dụng có thể kết hợp file hệ thống, cache, mDNS, DNS truyền thống hoặc cơ chế khác tùy OS.

## 12. DNS hoạt động như thế nào?

Ứng dụng cần địa chỉ của `www.example.com` thường yêu cầu **resolver** tra cứu bản ghi DNS.

### 12.1. Các thành phần chính

- **Stub resolver:** thành phần gần ứng dụng, thường dùng API hệ thống để hỏi tên.
- **Recursive resolver:** dịch vụ thực hiện/điều phối tra cứu, có thể lưu cache.
- **Authoritative nameserver:** nguồn cung cấp dữ liệu DNS có thẩm quyền cho một zone theo cơ chế phân cấp.
- **Root và TLD delegation:** các điểm chỉ dẫn để tìm authoritative server thích hợp.

```mermaid
flowchart LR
    A["Trình duyệt / ứng dụng"] --> B["OS / stub resolver"]
    B --> C["Recursive resolver"]
    C -->|Khi chưa có cache: hỏi/delegation| D["DNS root / TLD / authoritative"]
    D --> C
    C --> B
    B --> A
```

Sơ đồ là **luồng trách nhiệm logic**. Trong thực tế resolver có cache, có thể đã có delegation, hỏi nhiều authoritative nameserver hoặc dùng phương tiện mã hóa trên đoạn truyền tới resolver.

### 12.2. Trình tự tra cứu đầy đủ theo khái niệm

1. Ứng dụng yêu cầu bản ghi liên quan đến `www.example.com`, thường là A và/hoặc AAAA.
2. Stub resolver kiểm tra cơ chế cục bộ hoặc hỏi recursive resolver đã được cấu hình.
3. Nếu recursive resolver có cache còn hiệu lực, nó có thể trả kết quả từ cache.
4. Nếu chưa có, resolver tìm authoritative source cho tên cần tra theo cấu trúc DNS, rồi nhận bản ghi/đường chỉ dẫn.
5. Resolver trả kết quả phù hợp cho ứng dụng.
6. Ứng dụng dùng những địa chỉ và chính sách kết nối riêng để cố gắng liên lạc.

**DNS thành công chỉ hoàn tất bước tra cứu.** Nó không chứng minh TCP connect, TLS handshake hay HTTP request sẽ thành công.

### 12.3. Root server không lưu “mọi website”

Root DNS chủ yếu cung cấp thông tin về **delegation** ở tầng phù hợp. Resolver tiếp tục tìm thông tin ở TLD/authoritative zone. Không có một “máy DNS trung tâm chứa tất cả tên miền của thế giới”.

### 12.4. Recursive resolver và authoritative nameserver không làm cùng nhiệm vụ

Recursive resolver phục vụ truy vấn của client và có thể đi tìm kết quả từ những nguồn khác; authoritative server trả lời với dữ liệu **có thẩm quyền trong zone mà nó quản lý**.

Một tổ chức có thể vận hành đồng thời cả dịch vụ recursive và authoritative ở các hệ thống khác nhau, nhưng **vai trò giao thức** vẫn phải phân biệt.

### 12.5. DNS có thể dùng UDP hoặc TCP, và nhiều phương thức vận chuyển khác

DNS truyền thống phổ biến dùng UDP port 53, đồng thời TCP port 53 được dùng trong những trường hợp thích hợp. Những triển khai hiện đại cũng có **DNS over TLS (DoT)** hoặc **DNS over HTTPS (DoH)**, với transport/port phù hợp cách triển khai.

Không nên phát biểu “DNS chỉ dùng UDP 53”, “DNS bắt buộc gửi một packet duy nhất”, hoặc “tên miền chỉ phân giải được nếu port 53 UDP mở tới mọi máy chủ”.

## 13. Các bản ghi DNS liên quan tới địa chỉ và dịch vụ

DNS chứa **nhiều loại record**, không chỉ ánh xạ tên tới IPv4.

| Record | Chức năng khái quát | Ví dụ nội dung minh họa |
| --- | --- | --- |
| **A** | Tên → địa chỉ IPv4. | `www.example.com. A 192.0.2.20` |
| **AAAA** | Tên → địa chỉ IPv6. | `www.example.com. AAAA 2001:db8::20` |
| **CNAME** | Tên alias trỏ tới một tên khác. | `app.example.com. CNAME web.example.com.` |
| **MX** | Máy chủ nhận email cho domain, có độ ưu tiên. | `example.com. MX 10 mail.example.com.` |
| **NS** | Thông tin nameserver cho zone/delegation. | `example.com. NS ns1.example.com.` |
| **TXT** | Dữ liệu văn bản theo ứng dụng/chính sách. | Record xác minh hoặc email policy. |
| **SOA** | Thông tin quản trị zone và thông số liên quan. | Primary, contact, serial và timer. |
| **PTR** | Bản ghi dùng trong tra cứu ngược theo namespace tương ứng. | Reverse DNS cho địa chỉ IP. |
| **SRV** | Chỉ định thông tin về dịch vụ trong những giao thức có sử dụng. | Tên service, port, host theo mẫu SRV. |
| **CAA** | Chính sách giới hạn CA được phép cấp chứng chỉ theo cơ chế CAA. | Quy tắc issue/issuewild liên quan. |

Các địa chỉ ở bảng chỉ là **ví dụ**; chúng không nói rằng website nào đang hoạt động ở địa chỉ ấy.

### 13.1. Một tên có nhiều bản ghi A/AAAA

```text
www.example.com. A     192.0.2.20
www.example.com. A     192.0.2.21
www.example.com. AAAA  2001:db8::20
```

Client có thể nhận **nhiều địa chỉ** và lựa chọn cách kết nối theo chính sách mạng/runtime. Việc có hai bản ghi A không tự chứng minh server sẽ chia tải chính xác 50/50: cache, resolver, DNS policy, client selection và khả năng kết nối quyết định kết quả thực.

### 13.2. Nhiều tên cùng IP

```text
www.example.com.  A 192.0.2.20
docs.example.com. A 192.0.2.20
```

Điều này hợp lệ: cùng một IP có thể phục vụ **nhiều website hoặc dịch vụ**. Sau khi kết nối, HTTP `Host` hoặc `:authority` và thông tin TLS có thể giúp chọn cấu hình đúng.

### 13.3. CNAME không phải địa chỉ IP

```text
shop.example.com. CNAME web.example.com.
web.example.com.  A     192.0.2.20
```

`shop.example.com` trỏ tới **một tên khác**, rồi resolver cần tìm dữ liệu địa chỉ thích hợp của tên đích. CNAME có các hạn chế về đồng tồn tại với những dữ liệu DNS khác tại cùng owner name theo quy tắc giao thức; không thể đặt mọi loại record tùy ý cạnh CNAME chuẩn.

### 13.4. MX không bắt buộc cùng IP với website

Domain `example.com` có thể có một máy chủ cho HTTP và một cụm hoàn toàn khác cho email. **MX** không phải record xác định web server của domain.

### 13.5. PTR không xác thực danh tính người gửi

Reverse DNS có thể trả về một tên cho địa chỉ IP qua record PTR theo không gian `in-addr.arpa` hoặc `ip6.arpa`. Nhưng chỉ vì một địa chỉ có PTR “đẹp” không có nghĩa nội dung giao tiếp đáng tin hoặc domain đó sở hữu máy theo nghĩa an ninh.

### 13.6. DNS record không tự mô tả health của dịch vụ

Một record A có thể còn nằm trong cache khi server đích đã hỏng, khi firewall chặn hoặc khi dịch vụ ở port cần dùng không còn lắng nghe. DNS cung cấp **dữ liệu đặt tên**, không phải kết quả health check end-to-end.

## 14. TTL, DNS cache và vì sao “đổi IP rồi” chưa thấy hiệu lực

Nhiều DNS record có **TTL (Time To Live)**, cho phép resolver/cache giữ bản ghi trong thời gian được quy định, với các chính sách phù hợp.

### 14.1. Một ví dụ

```text
www.example.com. 300 IN A 192.0.2.20
```

Ở đây `300` là TTL **300 giây** trong cú pháp zone file minh họa. Một cache vừa nhận record có thể phục vụ kết quả trong khoảng thời gian còn hiệu lực mà không hỏi authoritative server lại ngay.

### 14.2. TTL không phải “đợi đúng 300 giây thì toàn Internet cùng cập nhật”

Trong thực tế:

- Các resolver có thể cache từ những thời điểm khác nhau.
- Hệ điều hành, browser hoặc ứng dụng có thể cache riêng.
- Các resolver có thể áp chính sách tối thiểu/tối đa hoặc phục vụ dữ liệu stale theo cấu hình.
- Có thể có **negative caching** cho câu trả lời tên không tồn tại hoặc một loại record không có dữ liệu theo quy tắc DNS.
- Đổi record ở authoritative server không có nghĩa tất cả cache lập tức biến mất.

Do đó việc chuyển IP dịch vụ cần **kế hoạch thay đổi và quan sát**, không chỉ sửa record rồi giả định mọi client nhìn thấy ngay.

### 14.3. TTL khác với thời gian sống TCP connection

DNS TTL hết hạn **không làm một kết nối TCP đang mở tự động đổi sang IP mới**. Client đã kết nối tới một endpoint có thể tiếp tục dùng kết nối theo giao thức, pool và trạng thái mạng.

Nếu ứng dụng giữ connection pool lâu, việc DNS trả IP mới không nhất thiết chuyển ngay những kết nối hiện có.

### 14.4. DNS trả kết quả khác ở những nơi khác nhau

Một dịch vụ dùng CDN/GeoDNS, traffic steering, round-robin hoặc split-horizon DNS có thể trả record khác theo resolver, vùng mạng hoặc policy. Việc máy A và máy B thấy hai IP khác nhau không tự chứng minh một máy bị DNS lỗi.

Để gỡ lỗi, cần ghi rõ **query name, query type, resolver được dùng, thời điểm và câu trả lời**.

## 15. Cổng TCP/UDP: chọn endpoint giao vận

Một host có thể chạy nhiều dịch vụ trên cùng một IP. Tầng giao vận dùng **port numbers** để phân biệt endpoint/dịch vụ theo giao thức.

TCP và UDP đều có trường cổng nguồn/đích **16 bit**:

\[
0\le \text{port}\le 65535.
\]

### 15.1. TCP 443 không phải “IP 443”

```text
IP:       192.0.2.20
Protocol: TCP
Port:     443
```

Phân tích:

- IP giúp đưa packet tới host/đích IP thích hợp.
- TCP giúp cung cấp một luồng byte tin cậy và có thứ tự theo hợp đồng của TCP.
- Destination port giúp OS xử lý/định tuyến giao vận đến socket endpoint phù hợp.

Số cổng **không định tuyến packet qua Internet thay cho IP**; router thông thường chủ yếu dựa vào IP destination, mặc dù firewall, NAT và policy routing có thể **kiểm tra thêm port**.

### 15.2. Một vài cổng quen thuộc

| Dịch vụ/giao thức thường gặp | Port phổ biến | Giao vận | Ghi chú |
| --- | ---: | --- | --- |
| HTTP truyền thống | 80 | TCP | Dịch vụ có thể dùng port khác. |
| HTTPS phổ biến | 443 | TCP | HTTP/1.1, HTTP/2 qua TLS thường trên TCP. |
| HTTP/3/QUIC | 443 | UDP | QUIC sử dụng UDP, không phải TCP. |
| DNS truyền thống | 53 | UDP/TCP | Không phải giao thức vận chuyển duy nhất của DNS. |
| SSH | 22 | TCP | Có thể cấu hình port khác. |
| SMTP server-to-server | 25 | TCP | Không đồng nghĩa mọi phương án gửi mail dùng 25. |
| NTP | 123 | UDP | Theo cơ chế dịch vụ thông thường. |

Đây là **giá trị mặc định/quy ước phổ biến**, không phải điều kiện để xác định chắc chắn giao thức thực ở một port. Một chương trình có thể chạy HTTP trên 8080, HTTPS trên 8443 hoặc dịch vụ riêng trên bất kỳ port hợp lệ theo quyền và cấu hình.

### 15.3. Phân vùng port thường được mô tả

Các khoảng quen thuộc của đăng ký số cổng:

- **System/Well-Known Ports:** 0–1023.
- **User/Registered Ports:** 1024–49151.
- **Dynamic/Private Ports:** 49152–65535.

Đây là **phân loại registry**, không phải quy tắc duy nhất hệ điều hành phải dùng để chọn cổng client. Dải ephemeral port thực tế có thể cấu hình khác theo OS và có thể nằm ngoài dải 49152–65535.

### 15.4. Source port và destination port

Khi client gọi HTTPS:

```text
Client: 192.168.1.20 : 54001  ---TCP--->  Server: 203.0.113.10 : 443
        source IP    source port             dest IP       dest port
```

`54001` chỉ là ví dụ về **cổng nguồn tạm thời** mà hệ điều hành có thể chọn. Client không cần có “port 443” để sử dụng HTTPS; nó thường kết nối **từ một port cục bộ được cấp** tới **port 443 của server**.

### 15.5. “Port mở” nghĩa là gì?

Tùy ngữ cảnh, người ta có thể nói “port mở” khi một tiến trình **bind/listen** vào endpoint, khi firewall cho phép hoặc khi kiểm tra từ một mạng cụ thể cho thấy dịch vụ phản hồi.

Ba điều kiện này khác nhau:

- Tiến trình lắng nghe cục bộ.
- Firewall/NAT cho phép đường tới endpoint.
- Client từ vị trí đang xét có route, connect và được ứng dụng chấp nhận.

Nói “mở port” mà không chỉ rõ **máy, IP giao diện, TCP hay UDP, chiều kết nối và vị trí thử nghiệm** dễ gây hiểu nhầm.

## 16. Một port không đủ để nhận diện duy nhất một kết nối

Đối với một kết nối TCP, cần xem những thông tin như:

```text
(IP nguồn, cổng nguồn, IP đích, cổng đích, giao thức)
```

Ví dụ:

```text
Kết nối 1:
  192.168.1.20:54001 --TCP--> 203.0.113.10:443

Kết nối 2:
  192.168.1.20:54002 --TCP--> 203.0.113.10:443
```

Cả hai cùng dùng **IP và port đích**, nhưng có **cổng nguồn khác nhau**, nên có thể được phân biệt như hai kết nối TCP khác nhau theo ngữ cảnh của hệ điều hành.

### 16.1. Vì sao hàng nghìn người truy cập cùng port 443 vẫn được?

Một server HTTPS có thể lắng nghe một socket trên endpoint cục bộ, và OS tạo/quản lý những **connected sockets** khác nhau cho các kết nối được chấp nhận.

Server có thể phục vụ nhiều client tới cùng một IP/port đích vì từng kết nối được phân biệt bằng tuple endpoint/giao thức thích hợp. Không nên nói “port 443 chỉ dành cho một người truy cập tại một thời điểm”.

### 16.2. TCP port 53 và UDP port 53 khác nhau

TCP và UDP có **không gian port riêng theo giao thức**. Một dịch vụ có thể dùng TCP 53 và UDP 53 cho những kiểu trao đổi phù hợp; số 53 đơn lẻ không đủ xác định kiểu socket.

Khi gỡ lỗi cần nói rõ **TCP/53** hay **UDP/53**, tránh “port 53 đã mở” nhưng chỉ kiểm tra một giao vận.

### 16.3. TCP, UDP và đặc điểm của cổng

| Đặc điểm | TCP | UDP |
| --- | --- | --- |
| Kiểu trao đổi | Luồng byte có kết nối logic. | Datagrams, không cần thiết lập kết nối như TCP. |
| Thứ tự dữ liệu | Cung cấp luồng có thứ tự trong một kết nối khi dữ liệu được giao tới ứng dụng. | Không tự bảo đảm thứ tự giữa datagrams. |
| Truyền lại | Có cơ chế tin cậy/retransmission theo TCP. | UDP tự nó không cung cấp truyền lại tin cậy. |
| Cổng | Source/destination port 16 bit. | Source/destination port 16 bit. |
| Ví dụ ứng dụng | HTTPS qua TCP, SSH. | DNS trong nhiều truy vấn, QUIC/HTTP/3. |

Không nên suy UDP luôn nhanh hơn TCP trong mọi workload. QUIC triển khai nhiều tính năng tin cậy/kiểm soát trên UDP; hiệu năng phụ thuộc toàn bộ giao thức, mạng và ứng dụng.

### 16.4. “UDP connect” không biến UDP thành TCP

Một số socket API hỗ trợ gọi `connect` trên UDP để đặt peer mặc định và lọc/giản lược thao tác gửi nhận. Điều đó **không tạo TCP three-way handshake**, không thêm bảo đảm thứ tự hay retransmission của TCP.

### 16.5. Port 0 và bind

Trong nhiều socket API, yêu cầu bind port `0` cho phép hệ điều hành **chọn một port cục bộ phù hợp** thay vì chạy dịch vụ thật trên “port 0” theo nghĩa endpoint ứng dụng thông thường.

Chi tiết cấp phát và quyền port phụ thuộc OS. Điều này giải thích vì sao trong một số chương trình test, người ta bind port 0 rồi đọc lại port thực mà hệ thống đã cấp.

## 17. Socket: nơi IP và port gặp nhau trong chương trình

**Socket** là một abstraction của hệ điều hành/runtime cho giao tiếp mạng. Một socket thường gắn với:

- **Address family:** ví dụ IPv4 hoặc IPv6.
- **Socket type/protocol:** ví dụ stream/TCP hoặc datagram/UDP.
- **Địa chỉ cục bộ** và có thể một peer address.
- **Trạng thái vòng đời:** chưa bind, listen, connected, closed... theo API.

### 17.1. Server TCP: bind → listen → accept

```python
import socket


def example_tcp_server() -> None:
    # Chỉ là ví dụ API; KHÔNG gọi hàm này khi đọc tài liệu.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 8080))
        server.listen()

        client, address = server.accept()
        with client:
            data = client.recv(4096)
            client.sendall(b"OK:" + data)
```

Giải thích:

- `AF_INET` chọn họ IPv4; `SOCK_STREAM` thường dùng TCP ở cấu hình này.
- `bind(("127.0.0.1",8080))` lắng nghe **trên loopback IPv4 cục bộ**, không tự đưa dịch vụ ra Internet.
- `listen` chuẩn bị nhận kết nối theo cơ chế OS.
- `accept` trả về **socket của kết nối đã được chấp nhận** và thông tin peer.
- `recv` là thao tác đọc một phần luồng; **không bảo đảm nhận đủ một request**.

Trong server thật, cần xử lý nhiều client, timeout, lỗi, phân khung thông điệp, giới hạn tài nguyên và vòng đời shutdown. Ví dụ đơn giản này không phải HTTP server và không mã hóa TLS.

### 17.2. Client TCP: cần địa chỉ đích và port

```python
import socket


def example_tcp_client() -> bytes:
    # Không chạy trong bài học; chỉ minh họa một kết nối loopback.
    with socket.create_connection(("127.0.0.1", 8080), timeout=2) as sock:
        sock.sendall(b"HELLO")
        return sock.recv(4096)
```

Ứng dụng cần biết endpoint đích. Nếu người dùng nhập **hostname** thay vì IP, thư viện/OS có thể tra cứu tên trước khi chọn địa chỉ và cố kết nối.

### 17.3. Listen trên localhost khác listen trên mọi giao diện

```text
127.0.0.1:8080     -> loopback IPv4, host cục bộ
0.0.0.0:8080       -> wildcard bind IPv4 theo API/OS
[::1]:8080        -> loopback IPv6
[::]:8080         -> wildcard bind IPv6 theo API/OS
```

Một dịch vụ bind wildcard **không tự có nghĩa ai trên Internet cũng truy cập được**: firewall, NAT, chính sách mạng, route và cấu hình IPv6 dual-stack còn ảnh hưởng.

Không nên giả định bind `[::]` chắc chắn cũng nhận IPv4 trên mọi OS; hành vi dual-stack có thể được điều khiển bởi tùy chọn socket và chính sách hệ thống.

### 17.4. Socket và file descriptor

Trong nhiều hệ điều hành, socket sử dụng handle/file descriptor và cần được đóng hoặc hoàn trả theo vòng đời phù hợp. Địa chỉ IP/port là **thông tin giao tiếp**, còn socket object/descriptor là **tài nguyên chương trình**.

GC có thể dọn object wrapper sau này, nhưng không nên giao việc đóng socket cần đúng hạn cho thời điểm GC chạy. Dùng `with`/`try/finally` hoặc giao thức quản lý tài nguyên thích hợp.

### 17.5. Kết nối tới IP không chứng minh danh tính server

Nếu kẻ tấn công can thiệp vào DNS hoặc định tuyến, ứng dụng có thể kết nối tới endpoint không mong muốn. **TLS với kiểm tra chứng chỉ và hostname** giúp xác thực server theo mô hình tin cậy đã cấu hình; chỉ thấy TCP kết nối thành công không đủ chứng minh đang nói chuyện với website đúng.

## 18. NAT: khi địa chỉ/port thay đổi tại ranh giới mạng

Nhiều mạng gia đình có các host dùng **private IPv4** và một router/gateway có địa chỉ ngoài được nhà mạng cấp theo mô hình thích hợp.

**Network Address Translation (NAT)** thay đổi trường địa chỉ IP (và có thể port) trên gói đi qua thiết bị theo trạng thái/quy tắc dịch.

### 18.1. Một ví dụ dịch địa chỉ và port nguồn

```text
Trong LAN:
Client: 192.168.1.20:54001  -> Server: 198.51.100.20:443 TCP

Sau bộ dịch NAT/PAT ở gateway (minh họa):
Gateway: 203.0.113.5:62010 -> Server: 198.51.100.20:443 TCP
```

Máy chủ ở ngoài nhìn thấy **IP/port nguồn sau dịch** theo đường packet đã đi. Gateway giữ ánh xạ/trạng thái phù hợp để gói phản hồi có thể được dịch ngược và chuyển tới client nội bộ.

Các IP ngoài trong ví dụ thuộc TEST-NET và chỉ minh họa, không là IP public có thể kết nối thật.

### 18.2. PAT/NAPT và nhiều client chia sẻ một IPv4 ngoài

Khi nhiều kết nối từ LAN chia sẻ cùng một địa chỉ ngoài, thiết bị thường dùng **port translation** và các trường kết nối để phân biệt phiên.

```text
192.168.1.20:54001 --\
                      +--> NAT public IP 203.0.113.5 với các port ngoài khác nhau
192.168.1.21:51002 --/
```

Điều đó không nghĩa toàn bộ traffic của cả hai client được trộn thành một kết nối TCP duy nhất. Thiết bị duy trì các mapping/flow theo chính sách.

### 18.3. NAT không thay thế firewall hay bảo mật ứng dụng

NAT là **dịch địa chỉ/cổng**. Thiết bị NAT thường kết hợp stateful firewall/policy, nhưng hai chức năng không đồng nghĩa về mặt khái niệm.

Không nên nói “máy có NAT thì tự động không bị tấn công” hoặc “IPv6 không có NAT thì chắc chắn thiếu bảo mật”. Firewall, cập nhật phần mềm, chứng thực, quyền và cấu hình dịch vụ vẫn là những lớp bảo vệ riêng.

### 18.4. Port forwarding

Để một dịch vụ nội bộ có thể nhận lưu lượng inbound qua một NAT gateway, có thể cấu hình chuyển tiếp một port:

```text
203.0.113.5:8443 TCP ---> 192.168.1.20:443 TCP
```

Đây là **quy tắc ví dụ**. Cần có public reachability thực, router/policy hỗ trợ và dịch vụ thực sự lắng nghe; nhà mạng dùng CGNAT hoặc các lớp NAT khác có thể khiến một rule trên router gia đình **không đủ**.

Port forwarding **mở đường tới một dịch vụ**, nên cần cân nhắc xác thực, TLS, firewall, quyền truy cập và bề mặt tấn công.

### 18.5. NAT và số port khả dụng

Khi dịch nhiều luồng ra cùng IP ngoài, NAT cần tài nguyên ánh xạ và tập port hữu hạn theo policy. Kết nối ngắn hạn quá nhiều, timeout ánh xạ và cấu hình NAT có thể ảnh hưởng hiệu năng/kết nối.

Vì thế “còn nhiều CPU” không bảo đảm gateway luôn xử lý được vô hạn kết nối đồng thời.

### 18.6. IPv6 không cần NAT44 để giải quyết thiếu địa chỉ như IPv4

IPv6 có không gian địa chỉ lớn và có thể cấp những địa chỉ unicast phù hợp cho nhiều host. Tuy nhiên, khả năng truy cập vẫn phụ thuộc **route, firewall và chính sách**.

Không có quy tắc “IPv6 luôn kết nối trực tiếp không qua bất kỳ NAT/proxy/tunnel nào”. Có các công nghệ dịch/giao tiếp IPv4–IPv6 và những kiến trúc mạng khác khi cần.

## 19. DHCP và cấu hình địa chỉ: ai đưa IP, gateway và DNS cho máy?

Khi laptop nối Wi-Fi, nó có thể nhận những thông tin như:

- IPv4 address và subnet mask/prefix.
- Default gateway/router.
- Địa chỉ DNS resolver được đề xuất.
- Lease time và những tùy chọn khác.

Trong nhiều mạng IPv4, **DHCP** cung cấp thông tin này tự động. Với IPv6, có các cơ chế như RA/SLAAC và DHCPv6 theo thiết kế mạng.

### 19.1. DHCP không phải DNS

| DHCP | DNS |
| --- | --- |
| Cấp/đưa thông tin cấu hình mạng cho host theo giao thức và policy. | Tra cứu bản ghi tên miền và dữ liệu liên quan. |
| Có thể cho biết **DNS resolver nào cần hỏi**. | Resolver trả thông tin cho **tên nào**. |
| Có thể đưa IP, prefix, gateway và lease. | Không mặc định cấp IPv4 address của laptop khi nó vào Wi-Fi. |

### 19.2. Một sơ đồ cấu hình IP khái quát

```text
Laptop vào Wi-Fi
    |
    v
Liên kết phù hợp sẵn sàng
    |
    v
Nhận/cấu hình IP + prefix + route/gateway + DNS resolver
    |
    v
Có thể phân giải domain và thử kết nối theo route
```

Kết nối Wi-Fi “đã liên kết” **không chứng minh** DHCP thành công, route có Internet, DNS chạy hoặc dịch vụ HTTPS sẽ phản hồi.

### 19.3. IP thay đổi không buộc MAC thay đổi

Khi host chuyển từ mạng A sang mạng B, IP có thể đổi theo prefix và chính sách cấp phát. MAC của một giao diện có thể giữ nguyên hoặc đổi nếu dùng randomization hoặc giao diện khác.

Không có quan hệ toán học bắt buộc “biết MAC suy được IPv4 đang được cấp”. Chỉ khi truy cập thông tin cấp phát/neighbor hoặc một chính sách cấu hình cụ thể mới có thể liên hệ những giá trị tại thời điểm quan sát.

### 19.4. VPN và giao diện ảo

Khi bật VPN, host có thể có thêm một giao diện/tunnel với IP/route riêng. Route đến một website có thể đi qua VPN hoặc kết nối trực tiếp theo policy; DNS query cũng có thể qua resolver khác.

Vì vậy kết quả phân giải và đường tới IP có thể khác nhau **trước và sau khi kết nối VPN**, dù tên miền không đổi.

## 20. Firewall và load balancer: nhiều lớp có thể chọn cho phép hoặc từ chối

Một client phân giải được hostname và có IP đích chưa chắc kết nối được, vì đường đi có thể chứa những thành phần áp chính sách:

```mermaid
flowchart LR
    A["Client"] --> B["LAN gateway / firewall"]
    B --> C["Internet / routing"]
    C --> D["Firewall / load balancer"]
    D --> E["Reverse proxy"]
    E --> F["Backend application"]
```

### 20.1. Firewall có thể dùng nhiều loại thông tin

Một policy có thể kiểm tra:

- IP nguồn/đích và subnet.
- TCP/UDP protocol và source/destination ports.
- Trạng thái kết nối/flow.
- Interface, zone, policy theo định danh hoặc thời điểm.
- Dữ liệu giao thức tầng ứng dụng qua các thiết bị có khả năng kiểm tra phù hợp.

“TCP port 443” không đồng nghĩa mọi gói tới port ấy đều được phép; firewall có thể áp điều kiện bổ sung.

### 20.2. Load balancer có thể phân phối một endpoint ra nhiều backend

Một IP công khai có thể là frontend của load balancer, trong khi request được chuyển tới backend có IP nội bộ khác. Các backend có thể được lựa chọn theo tình trạng, route, hostname, cookie hoặc policy.

Do đó IP client thấy **không nhất thiết là IP của process ứng dụng cuối cùng** đang xử lý request.

### 20.3. Reverse proxy có thể định tuyến theo tên miền

Một reverse proxy thường nhận request qua một IP/port chung, rồi dựa trên hostname, path hoặc rule khác để chuyển tới backend.

```text
www.example.com  ──┐
                   ├--> 192.0.2.20:443 (proxy) --> backend phù hợp
docs.example.com ──┘
```

Vì vậy **“nhiều domain cùng IP” không phải lỗi**. Ở tầng ứng dụng, tên host vẫn có thể quyết định nội dung website trả về.

### 20.4. Hostname không phải nguồn bảo mật duy nhất

Nếu chỉ dựa vào header `Host` để xác thực người dùng hoặc tin tưởng request, một client có thể gửi giá trị giả. Máy chủ cần kiểm tra hostname hợp lệ theo cấu hình và vẫn phải có **authorization/authentication** cho dữ liệu nhạy cảm.

## 21. Ví dụ xuyên suốt: truy cập một website HTTPS từ mạng gia đình

Giả sử:

- Laptop có IPv4 `192.168.1.20/24` và MAC `02:11:22:33:44:55`.
- Gateway LAN là `192.168.1.1`, MAC `02:aa:bb:cc:dd:01`.
- Gateway sử dụng NAT và có IPv4 bên ngoài minh họa `203.0.113.5`.
- Người dùng nhập `https://www.example.com/books`.
- Hệ DNS trong ví dụ trả A record `198.51.100.20` cho `www.example.com`.
- Dịch vụ HTTPS dùng **TCP 443** trong kịch bản này (không xét HTTP/3/QUIC để giữ sơ đồ đơn giản).

Toàn bộ các IP ngoài và MAC trên là **dữ liệu giả định**, không mô tả cấu hình thật của `example.com`.

### 21.1. Bước 1 — Phân tích URL

Trình duyệt thấy:

```text
scheme: HTTPS
host:   www.example.com
port:   443 (theo mặc định của HTTPS trong trường hợp này)
path:   /books
```

Đây chưa phải thao tác “tìm MAC của website”. Trình duyệt cần tìm **địa chỉ IP phù hợp cho host** và quyết định đường kết nối.

### 21.2. Bước 2 — Tra cứu DNS

Ứng dụng hỏi resolver về A/AAAA records theo cấu hình và chính sách. Trong ví dụ:

```text
DNS query:  www.example.com. IN A
DNS answer: www.example.com. IN A 198.51.100.20
```

DNS có thể được trả từ cache; không nhất thiết có lượt hỏi đi tới root/TLD/authoritative cho từng lần truy cập.

### 21.3. Bước 3 — Xác định route và next hop

Vì server `198.51.100.20` ở ngoài subnet `192.168.1.0/24`, laptop chọn gateway `192.168.1.1` làm next hop theo route.

Ở bước này có hai giá trị khác nhau:

```text
IP destination của packet = 198.51.100.20
Next-hop IPv4 trên LAN     = 192.168.1.1
```

### 21.4. Bước 4 — Tìm MAC của next hop

Nếu chưa có ánh xạ neighbor hợp lệ, laptop dùng ARP để tìm MAC của `192.168.1.1`:

```text
192.168.1.1 --> 02:aa:bb:cc:dd:01
```

Laptop **không cần** biết MAC của server ở Internet. Trong frame cục bộ đầu tiên:

```text
Ethernet source MAC = 02:11:22:33:44:55 (laptop)
Ethernet dest MAC   = 02:aa:bb:cc:dd:01 (gateway)
IP source           = 192.168.1.20
IP destination      = 198.51.100.20
TCP source port     = 54001 (ví dụ)
TCP dest port       = 443
```

### 21.5. Bước 5 — Gateway định tuyến và dịch NAT

Gateway nhận frame, xét IP packet, tra route và thực hiện NAT theo cấu hình giả định:

```text
Trước NAT:
192.168.1.20:54001 -> 198.51.100.20:443 TCP

Sau NAT:
203.0.113.5:62010 -> 198.51.100.20:443 TCP
```

Gateway tiếp tục chuyển packet qua liên kết đầu ra với **header liên kết của chặng đó**. Những router trên đường thường không nhìn thấy MAC gốc của laptop trong packet IP thông thường; họ dùng MAC/định danh của **liên kết mà họ đang xử lý**.

### 21.6. Bước 6 — Thiết lập TCP và TLS

Trong kịch bản HTTPS qua TCP:

1. TCP thiết lập kết nối logic tới endpoint server TCP 443.
2. Client và server thực hiện **TLS handshake** theo phiên bản/cấu hình thích hợp.
3. Client kiểm tra chứng chỉ và tên máy chủ theo chính sách tin cậy.
4. Hai bên trao đổi thông điệp HTTP trên kết nối được bảo vệ.

Không nên suy từ “connect TCP thành công” rằng TLS hợp lệ hoặc website đã sẵn sàng phục vụ HTTP.

### 21.7. Bước 7 — Server nhận request theo hostname/path

`www.example.com` có thể chia sẻ IP với `docs.example.com`. Máy chủ/reverse proxy có thể dùng thông tin hostname trong TLS/HTTP và path `/books` để chọn ứng dụng backend thích hợp.

Một server có thể trả HTML, JSON, lỗi quyền truy cập hoặc lỗi nội bộ; điều này thuộc **logic ứng dụng**, không được quyết định bởi MAC.

### 21.8. Bước 8 — Phản hồi quay về

Trên đường phản hồi, gateway dùng thông tin mapping NAT để đưa dữ liệu đến `192.168.1.20:54001`. OS giao dữ liệu cho socket của kết nối TCP thích hợp; trình duyệt giải mã TLS và xử lý HTTP response.

### 21.9. Sơ đồ tổng hợp

```mermaid
sequenceDiagram
    participant U as Browser
    participant DNS as DNS resolver
    participant L as Laptop network stack
    participant G as Gateway/NAT
    participant S as HTTPS endpoint
    U->>DNS: Tra cứu A/AAAA cho www.example.com
    DNS-->>U: Địa chỉ IP trong ví dụ
    U->>L: Kết nối tới IP đích, TCP 443
    L->>G: Frame LAN tới MAC gateway
    G->>S: Forward/NAT, route qua các mạng
    S-->>G: Trả lưu lượng cho mapping
    G-->>L: Dịch ngược, chuyển tới laptop
    L-->>U: Dữ liệu socket cho trình duyệt
```

Sơ đồ bỏ qua chi tiết nhiều gói TCP, TLS và HTTP; mục tiêu là thấy **mỗi tầng có nhiệm vụ riêng**.

### 21.10. Nếu dùng IPv6 hoặc HTTP/3 thì sao?

- Khi dùng IPv6 có route toàn cục và không có dịch NAT tương ứng, địa chỉ nguồn/đích có thể giữ nguyên xuyên nhiều router trong mô hình thông thường, nhưng MAC vẫn **thay theo liên kết**.
- Với HTTP/3, giao vận ứng dụng dùng **QUIC trên UDP**, phổ biến UDP port 443; không dùng TCP handshake kiểu ví dụ này.
- Resolver có thể trả cả A và AAAA; client chọn thứ tự/chiến lược kết nối theo chính sách, không bắt buộc “luôn dùng A trước”.

**Cốt lõi vẫn như nhau:** domain hỗ trợ đặt tên, IP hỗ trợ định tuyến, port/giao vận chọn endpoint, và frame tầng liên kết dùng thông tin phù hợp cho từng chặng.

## 22. TLS, HTTPS và tên host: tại sao IP đúng chưa chắc website đúng?

IP và port giúp ứng dụng **tìm và mở đường giao tiếp** tới endpoint. Nhưng trong truy cập HTTPS, ứng dụng còn cần xác thực **dịch vụ mà người dùng định nói chuyện**.

### 22.1. TLS kiểm tra danh tính server theo hostname

Một trình duyệt truy cập `https://www.example.com` thường cần xác minh chứng chỉ TLS trình bày phù hợp với hostname trong URL, được chuỗi tin cậy tương ứng xác nhận và đáp ứng các điều kiện an toàn khác.

Kết nối tới `198.51.100.20:443` chỉ xác định IP/port trong ví dụ. Nó không tự chứng minh endpoint đó **được phép đại diện cho `www.example.com`**.

### 22.2. Server Name Indication (SNI)

Khi nhiều website cùng một IP/port TLS, client có thể gửi thông tin server name qua **SNI** để server chọn cấu hình/chứng chỉ phù hợp. Việc SNI được mã hóa/ẩn hay không còn phụ thuộc TLS extension và triển khai; không nên coi **DNS lookup hoặc TLS truyền thống** là bí mật hoàn toàn về domain người dùng đang truy cập.

### 22.3. HTTP Host và :authority

Sau khi thiết lập kết nối an toàn:

- HTTP/1.1 thường dùng header `Host`.
- HTTP/2 và HTTP/3 có pseudo-header `:authority` theo ngữ cảnh giao thức.

Những trường này giúp ứng dụng/reverse proxy biết **host được yêu cầu** khi nhiều website chung endpoint. Chúng không thay thế **kiểm tra quyền và xác thực người dùng**.

### 22.4. Truy cập IP literal có thể gặp lỗi chứng chỉ

Nếu gõ `https://198.51.100.20`, browser đánh giá danh tính TLS theo **IP literal được yêu cầu**, không nhất thiết theo hostname ban đầu. Nếu chứng chỉ chỉ hợp lệ cho `www.example.com`, việc xác thực theo IP literal có thể thất bại, dù IP là endpoint của website.

Đây là lý do không thể dùng “mở được bằng IP” và “mở được bằng domain” như hai phép thử luôn tương đương cho HTTPS.

### 22.5. DNSSEC, DoH và HTTPS bảo vệ các điều khác nhau

| Công nghệ | Mục tiêu chính | Không tự làm được |
| --- | --- | --- |
| **DNSSEC** | Cho phép kiểm chứng tính xác thực/toàn vẹn của dữ liệu DNS được ký theo chuỗi tin cậy phù hợp. | Không mã hóa bí mật mọi truy vấn DNS, không chứng minh server HTTPS đang hoạt động. |
| **DNS over HTTPS (DoH)** | Mã hóa đoạn truy vấn DNS giữa client và DoH resolver qua HTTPS theo mô hình tin cậy tương ứng. | Không tự thay thế TLS/authorization của website đích. |
| **DNS over TLS (DoT)** | Bảo vệ trao đổi DNS qua TLS với resolver phù hợp. | Không tự xác nhận nội dung HTTP từ website. |
| **HTTPS/TLS** | Bảo mật/kèm xác thực giao tiếp ứng dụng theo chính sách chứng chỉ/hostname. | Không tự bảo đảm dữ liệu nghiệp vụ đúng, server không có lỗi, hoặc IP route không thay đổi. |

Một hệ thống tốt cần phối hợp các tầng bảo vệ chứ không lấy một cơ chế làm thay thế tất cả.

## 23. Dùng Python để phân tích địa chỉ mà không cần kết nối mạng

Python có module chuẩn `ipaddress` giúp kiểm tra cú pháp và các phép toán prefix. Các ví dụ dưới đây **chỉ tính toán trên giá trị**, không gửi packet ra mạng.

### 23.1. Phân tích IPv4 và mạng con

```python
import ipaddress


interface = ipaddress.ip_interface("192.168.1.70/26")
network = interface.network

assert str(interface.ip) == "192.168.1.70"
assert str(network) == "192.168.1.64/26"
assert str(network.netmask) == "255.255.255.192"
assert network.num_addresses == 64

assert ipaddress.ip_address("192.168.1.100") in network
assert ipaddress.ip_address("192.168.1.130") not in network
```

Chú ý `ip_interface` giữ **IP interface và prefix**, còn `ip_network` đại diện cả mạng. Dùng hai kiểu nhầm nhau có thể dẫn tới sai khi kiểm tra membership hoặc so sánh địa chỉ network.

### 23.2. IPv6 và mạng /64

```python
import ipaddress


interface6 = ipaddress.ip_interface("2001:db8:1234:5678::20/64")
network6 = interface6.network

assert str(network6) == "2001:db8:1234:5678::/64"
assert network6.num_addresses == 2 ** 64
assert ipaddress.ip_address("2001:db8:1234:5678::99") in network6
assert ipaddress.ip_address("2001:db8:1234:5679::1") not in network6
```

Những phép kiểm tra này xử lý **cấu trúc địa chỉ/prefix**, không chứng minh packet được định tuyến hay interface đang hoạt động.

### 23.3. Phân biệt IP literal với domain

```python
import ipaddress


def parse_ip_literal(text: str):
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


assert str(parse_ip_literal("192.0.2.20")) == "192.0.2.20"
assert str(parse_ip_literal("2001:db8::20")) == "2001:db8::20"
assert parse_ip_literal("www.example.com") is None
```

Hàm trên chỉ nhận diện địa chỉ IP theo cú pháp mà `ipaddress` hỗ trợ. Giá trị không phải IP **không nhất thiết** là domain hợp lệ; muốn xác thực domain cần logic phù hợp với quy tắc DNS/IDNA và yêu cầu ứng dụng.

### 23.4. Phân tích URL, hostname và port

```python
from urllib.parse import urlsplit


url = urlsplit("https://www.example.com:8443/books?q=network")

assert url.scheme == "https"
assert url.hostname == "www.example.com"
assert url.port == 8443
assert url.path == "/books"
assert url.query == "q=network"
```

`urlsplit` chỉ **phân tách URL**, không thực hiện DNS, không kết nối socket và không chứng minh hostname an toàn. Với URL do người dùng cung cấp, ứng dụng vẫn phải kiểm tra policy, scheme, host/IP, redirect và các rủi ro như SSRF.

### 23.5. IPv6 literal trong URL cần dấu ngoặc vuông

```python
from urllib.parse import urlsplit


parsed = urlsplit("https://[2001:db8::20]:8443/books")

assert parsed.hostname == "2001:db8::20"
assert parsed.port == 8443
```

Dấu `[ ]` giúp phân biệt dấu hai chấm **bên trong IPv6** với dấu hai chấm dùng để viết **port trong authority của URL**.

### 23.6. Một hàm kiểm tra port hợp lệ về mặt số học

```python
def is_port_number(value: object) -> bool:
    return type(value) is int and 0 <= value <= 65535


assert is_port_number(443)
assert is_port_number(0)
assert not is_port_number(65536)
assert not is_port_number(-1)
assert not is_port_number("443")
assert not is_port_number(True)
```

**Hợp lệ về số học** không nghĩa port 0 có thể dùng làm cổng dịch vụ thông thường, port đó đang được phép bind hoặc có tiến trình lắng nghe. Những điều ấy cần kiểm tra thêm theo API/hệ điều hành.

## 24. Công cụ quan sát: hỏi đúng câu ở đúng tầng

Khi website không mở được, cần kiểm tra **từng lớp**, không chỉ “ping có được hay không”.

### 24.1. Kiểm tra cấu hình địa chỉ và route

Ví dụ các lệnh **để người học chạy trên máy có quyền phù hợp nếu muốn thực hành**, không phải lệnh đã được thực thi trong bài:

```text
Windows:
  ipconfig /all
  route print

Linux:
  ip addr
  ip route

macOS:
  ifconfig
  netstat -rn
```

Các lệnh/cú pháp có thể khác theo bản phân phối/OS. Câu hỏi cần trả lời:

- Interface nào đang có IP?
- Prefix và default gateway là gì?
- Có route cụ thể hơn default route cho đích không?
- Có VPN hoặc container route ảnh hưởng không?

### 24.2. Kiểm tra DNS

```text
nslookup www.example.com

# Trên hệ có dig:
dig A www.example.com
dig AAAA www.example.com
```

Kết quả có thể khác theo thời điểm, resolver và vùng mạng. Khi so sánh cần ghi rõ **record type**; một tên có A nhưng không có AAAA không đồng nghĩa tên hoàn toàn không tồn tại.

### 24.3. Kiểm tra neighbor

```text
Windows:
  arp -a

Linux:
  ip neigh
```

Ở IPv6 cần xem neighbor entries theo giao diện tương ứng. Không nên trông chờ `arp -a` cho thấy MAC của máy chủ Internet ở xa: nó chủ yếu liên quan những neighbor ở liên kết cục bộ theo giao thức.

### 24.4. Kiểm tra port lắng nghe cục bộ

```text
Windows:
  netstat -ano

Linux:
  ss -lnt
  ss -lnu
```

`ss -lnt` tập trung vào TCP sockets đang listen theo tùy chọn; `ss -lnu` dùng để quan sát UDP sockets tương ứng. Một port không xuất hiện trong danh sách cục bộ **không chứng minh** port ấy đóng trên server ở xa.

### 24.5. Kiểm tra kết nối ứng dụng

```text
curl -I https://www.example.com/
curl -v https://www.example.com/
```

`curl -v` có thể hiển thị những bước như DNS, kết nối, TLS và HTTP tùy phiên bản/cấu hình. Kết quả chịu ảnh hưởng proxy, DNS và chứng chỉ. Nếu cần kiểm tra kỹ hơn, có thể dùng công cụ network trace/packet capture đúng quyền và bảo vệ dữ liệu nhạy cảm.

### 24.6. Ping và traceroute

`ping` thường dùng ICMP echo theo môi trường; `traceroute` hoặc `tracert` quan sát đường đi dựa trên cơ chế gói thử và TTL/Hop Limit.

Không nhận phản hồi ping **không đủ** kết luận server web đã hỏng: firewall có thể chặn ICMP hoặc thiết bị hạn chế trả lời. Ngược lại ping thành công **không** chứng minh TCP 443/TLS/HTTP sẽ chạy.

### 24.7. Không nên quét/kiểm tra hệ thống ngoài khi chưa được phép

Khi thực hành lệnh liên quan tới kết nối hay cổng, hãy dùng **localhost, máy lab hoặc hệ thống được bạn quản trị/được phép kiểm tra**. Bài này nhằm hiểu khái niệm; không yêu cầu quét port hàng loạt hoặc can thiệp vào hệ thống của bên khác.

## 25. Chẩn đoán theo tầng: lỗi xảy ra ở đâu?

Một cách thực dụng là dùng **cây câu hỏi** trước khi thay đổi cấu hình.

```mermaid
flowchart TD
    A["Không truy cập được website"] --> B{"Có cấu hình IP và route phù hợp?"}
    B -->|Không| B1["Kiểm tra interface, prefix, gateway, VPN"]
    B -->|Có| C{"Hostname có được giải quyết đúng kiểu record?"}
    C -->|Không| C1["Kiểm tra resolver, DNS cache, zone/record"]
    C -->|Có| D{"Có đường tới IP và transport endpoint?"}
    D -->|Không| D1["Kiểm tra route, neighbor, NAT, firewall, port, server listen"]
    D -->|Có| E{"TLS/hostname có hợp lệ?"}
    E -->|Không| E1["Kiểm tra chứng chỉ, thời gian, SNI/hostname, chain"]
    E -->|Có| F{"HTTP và nghiệp vụ phản hồi đúng?"}
    F -->|Không| F1["Kiểm tra proxy, application log, permission, backend, DB"]
    F -->|Có| G["Hoạt động theo tiêu chí đã kiểm tra"]
```

Sơ đồ cố ý đơn giản: một hệ thống có thể có **nhiều lỗi đồng thời**. Không có lệnh kiểm tra duy nhất chắc chắn xác nhận mọi tầng.

### 25.1. “Đã kết nối Wi-Fi” nhưng không mở được website

**Khả năng cần phân biệt:**

- Liên kết Wi-Fi đã thiết lập nhưng host chưa được cấp IP/prefix hợp lệ.
- Gateway/route thiếu hoặc không dùng được.
- DNS resolver không trả lời.
- Có captive portal hoặc policy giới hạn truy cập.
- Dịch vụ đích hoặc HTTPS của nó có lỗi.

**Cách suy luận:** xem IP/interface, route, thử phân giải tên, thử một endpoint được phép kiểm tra và kiểm tra cụ thể tầng TLS/HTTP. Đừng chỉ đổi DNS ngay lập tức nếu chưa biết DNS có thực sự hỏng.

### 25.2. “Truy cập IP được nhưng domain không được”

Có thể liên quan:

- DNS query lỗi, trả địa chỉ khác hoặc cache cũ.
- Cùng IP phục vụ nhiều virtual hosts và cần hostname.
- HTTPS certificate/name validation khác khi dùng IP literal.
- Proxy hay policy xử lý tên miền khác địa chỉ IP.

**Kết luận:** sự khác biệt này **gợi ý** vấn đề ở DNS/hostname hoặc tầng ứng dụng, nhưng không chứng minh lỗi chỉ nằm ở DNS.

### 25.3. “DNS trả IP, nhưng TCP connect timeout”

DNS đã hoàn thành tra cứu, nhưng gói TCP có thể không đến server hoặc response không quay về do route, firewall, NAT, máy chủ không tiếp nhận hoặc mạng bị lỗi.

**Timeout khác Connection Refused:** trên nhiều hệ thống, **refused** thường gắn với một phản hồi từ chối như TCP RST hoặc điều kiện tương ứng; **timeout** thường là không nhận được kết quả trong hạn chờ. Nhưng hành vi có thể bị ảnh hưởng bởi firewall, proxy và OS; phải đọc lỗi thực tế.

### 25.4. “TCP 443 kết nối được nhưng HTTPS báo lỗi”

Có thể server không chạy TLS đúng trên port đó, certificate không hợp lệ, hostname không khớp, protocol/cipher không phù hợp, hoặc có proxy/ngắt giao thức.

**TCP success ≠ TLS success ≠ HTTP success.** Cần xem đúng bước thất bại thay vì gọi chung là “mở port không được”.

### 25.5. “Localhost dùng được, máy khác không truy cập được”

Kiểm tra:

- Ứng dụng có bind chỉ `127.0.0.1`/`::1` hay địa chỉ có thể nhận từ interface ngoài?
- Host firewall có chặn inbound traffic không?
- Hai máy có route qua nhau không?
- Nếu qua NAT, có policy/port forwarding phù hợp không?
- Ứng dụng có kiểm tra hostname/allowed hosts không?

Điều quan trọng là **“listen” của tiến trình** không đồng nghĩa **“reachable từ mọi mạng”**.

### 25.6. “Một domain có hai IP khác nhau”

Có thể là load balancing, CDN, dual stack A/AAAA, DNS policy theo vùng, cache ở những thời điểm khác nhau hoặc một trong hai resolver có thông tin sai.

Để kết luận, cần so:

```text
Thời điểm | Resolver | Query name | Query type | Answer | TTL
```

Không thể tuyên bố một máy “bị hack” chỉ vì DNS trả địa chỉ khác, cũng không nên bỏ qua rủi ro giả mạo nếu có bằng chứng bất thường.

### 25.7. “Thấy MAC trên router khác MAC máy chủ”

Đây thường là **hành vi bình thường**. Ethernet frame trên từng liên kết dùng MAC phù hợp ở chặng đó; router không cần chuyển nguyên frame MAC của laptop xuyên Internet.

### 25.8. Bảng triệu chứng nhanh

| Triệu chứng | Tầng/khả năng cần kiểm tra trước | Điều không thể suy ngay |
| --- | --- | --- |
| Không có IP hoặc default route. | Cấu hình interface, DHCP/RA, policy mạng. | “DNS server hỏng”. |
| ARP/ND cho gateway không giải quyết được. | Liên kết cục bộ, VLAN, neighbor, gateway. | “Máy chủ web ở xa sai port”. |
| DNS `NXDOMAIN`. | Tên không tồn tại theo đường trả lời resolver, hoặc cấu hình/split DNS liên quan. | “Web server chắc chắn đang tắt”. |
| DNS `SERVFAIL`. | Resolver/authoritative/delegation/DNSSEC theo ngữ cảnh. | “Tên không tồn tại”. |
| TCP connect refused. | Endpoint, server listen, firewall/proxy phản hồi. | “DNS nhất thiết bị sai”. |
| TCP connect timeout. | Route, policy lọc, NAT, server/đường phản hồi. | “Port không có listener” với độ chắc chắn tuyệt đối. |
| TLS hostname mismatch. | Hostname và chứng chỉ/policy TLS. | “IP packet không đến được”. |
| HTTP 404. | Ứng dụng/proxy/path/routing. | “Mạng Ethernet không có frame”. |
| HTTP 503. | Availability/policy của proxy/backend. | “Port nguồn client đã sai”. |
| Chỉ IPv6 lỗi. | AAAA, route v6, neighbor/ICMPv6, firewall v6. | “DNS nói chung không chạy”. |

Các mã HTTP và DNS có ngữ nghĩa chuẩn theo giao thức; chúng không tự định vị chính xác **root cause** nếu thiết bị trung gian có thể tạo phản hồi.

## 26. Bảo mật và quyền riêng tư của bốn loại định danh

Mỗi lớp có những rủi ro riêng. Không nên coi địa chỉ, port hoặc tên miền là thông tin **xác thực danh tính**.

### 26.1. MAC spoofing và randomization

MAC có thể được thay đổi hoặc giả mạo trong những môi trường nhất định. Vì vậy dùng MAC làm “mật khẩu” để xác thực người dùng là rủi ro. Nhiều thiết bị còn **randomize MAC** khi quét/kết nối Wi-Fi để giảm khả năng theo dõi lâu dài.

Một chính sách mạng có thể dùng MAC như **tín hiệu vận hành**, nhưng kiểm soát truy cập quan trọng thường cần xác thực/ủy quyền mạnh hơn.

### 26.2. ARP/ND spoofing

Nếu kẻ tấn công có vị trí mạng phù hợp, họ có thể cố đưa thông tin lân cận giả, khiến host gửi traffic tới next hop không mong muốn. Các bảo vệ trên switch, xác thực truy cập mạng và giám sát có thể giảm rủi ro tùy hạ tầng.

**TLS end-to-end** có thể hạn chế khả năng đọc/sửa nội dung ứng dụng nếu việc xác thực TLS được thực hiện đúng, nhưng không thể thay thế hoàn toàn tính sẵn sàng và an ninh mạng LAN.

### 26.3. IP spoofing và định danh client

IP nguồn trong gói có thể bị giả trong những bối cảnh kỹ thuật nhất định; NAT/proxy cũng khiến IP mà server nhìn thấy **không nhất thiết trùng IP thực của thiết bị người dùng**.

Các ứng dụng không nên dùng IP làm bằng chứng xác thực người dùng. Với proxy, những header truyền IP gốc như `X-Forwarded-For` phải được tin cậy **chỉ khi đi qua proxy được quản lý và cấu hình đúng**; client có thể tự đặt header nếu hệ thống không lọc.

### 26.4. Port mở và bề mặt tấn công

Một dịch vụ lắng nghe trên interface công khai có thể bị truy cập bởi những bên mà chính sách mạng cho phép. Cần xét:

- Chỉ bind những địa chỉ cần thiết.
- Hạn chế inbound qua firewall/network policy.
- Yêu cầu xác thực/authorization ở ứng dụng.
- Cập nhật phần mềm, giới hạn tài nguyên và log phù hợp.
- Dùng TLS khi cần bảo mật nội dung.

Chuyển một dịch vụ từ port 443 sang port ngẫu nhiên **không phải cơ chế bảo mật chính**; kẻ khác có thể tìm hoặc suy được endpoint nếu có khả năng quan sát.

### 26.5. DNS spoofing và cache poisoning

Resolver hoặc đường truyền DNS bị can thiệp có thể trả bản ghi sai. DNSSEC có thể hỗ trợ xác minh dữ liệu được ký theo chuỗi tin cậy thích hợp; DoT/DoH bảo vệ đoạn vận chuyển tương ứng; TLS với kiểm tra hostname bảo vệ giao tiếp ứng dụng theo cơ chế riêng.

Các biện pháp có **mục tiêu khác nhau**, không được đánh đồng.

### 26.6. Tên miền và dữ liệu người dùng

Một domain không cho biết người dùng nào đang truy cập. Nhưng query DNS, SNI/metadata mạng và những log liên quan có thể bộc lộ hành vi truy cập trong một số mô hình đe dọa.

Khi vận hành dịch vụ cần giới hạn lưu giữ, phân quyền logs và tránh ghi URL query chứa token/dữ liệu nhạy cảm.

### 26.7. Server-Side Request Forgery (SSRF)

Nếu ứng dụng cho người dùng nhập URL rồi server tự kết nối tới URL đó, tên miền có thể phân giải sang **địa chỉ nội bộ, loopback hoặc metadata service** mà server có thể truy cập. Đây là một dạng rủi ro SSRF.

Thiết kế cần kiểm tra **scheme, host, địa chỉ sau phân giải, redirect, cổng và policy egress**, đồng thời kiểm soát chênh lệch giữa thời điểm kiểm tra và kết nối. Chỉ dùng regex “URL có đuôi `.com`” không đủ.

### 26.8. Domain không phải quyền sở hữu nội dung

Một người có quyền cấu hình DNS record không mặc nhiên được quyền xem mọi dữ liệu trên server, và một web server có chứng chỉ hợp lệ vẫn có thể phục vụ nội dung sai/nguy hiểm do lỗi ứng dụng hoặc tài khoản bị xâm nhập.

**Xác thực máy chủ, phân quyền người dùng và tính đúng của dữ liệu** là những lớp khác nhau.

## 27. Bốn câu hỏi khi thiết kế API mạng

Khi lập trình client/server, hãy tách:

1. **Tên và định danh:** client biết dịch vụ theo domain hay endpoint tĩnh nào? Có yêu cầu xác thực hostname?
2. **Đường đi và addressing:** IP nào được chọn (IPv4/IPv6), route/next hop và NAT/proxy có thay đổi đường không?
3. **Transport:** dùng TCP, UDP/QUIC hay giao vận khác? Port, timeout, retry, framing và congestion behavior ra sao?
4. **Nghiệp vụ:** API nào được gọi, ai được phép gọi, dữ liệu nào hợp lệ và điều kiện thành công là gì?

### 27.1. Ví dụ thiết kế một API tra cứu sách

Đầu vào nghiệp vụ:

```text
GET https://catalog.example.com/books/BK-127
```

Theo thiết kế giả định:

- `catalog.example.com` là hostname người dùng/service hiểu.
- DNS giúp tìm một hoặc nhiều IP endpoint.
- HTTPS thường sử dụng TCP 443 hoặc QUIC/UDP 443 tùy giao thức đã thỏa thuận.
- Mỗi liên kết truyền packet dùng địa chỉ tầng liên kết thích hợp.
- Server xác thực request nếu endpoint yêu cầu, tìm sách và trả JSON.

Thay IP backend hoặc dùng load balancer **không nhất thiết** làm đổi URL công khai, nếu thiết kế đặt tên và reverse proxy cho phép.

### 27.2. Endpoint phải có điều kiện sử dụng rõ

Một cách đặc tả:

```text
Service name: catalog.example.com
Scheme:       HTTPS
Protocol:     HTTP/1.1 hoặc HTTP/2 qua TLS/TCP (theo triển khai)
Port:         443
Path:         /books/{book_id}
Auth:         Theo policy ứng dụng
Timeout:      Có giới hạn ở client/server
Response:     HTTP status + JSON theo hợp đồng
```

Đây là **đặc tả ví dụ**, không phải endpoint đang chạy. Việc bổ sung IPv6, CDN, cache và retries phải giữ hợp đồng API cần thiết, nhưng vẫn có thể ảnh hưởng cách kết nối.

### 27.3. Không nhầm location với identity

IP/port mô tả **địa điểm/điểm kết nối trong bối cảnh mạng**, còn domain mô tả **tên logic** và identity phải được kiểm tra bằng cơ chế phù hợp.

Một IP có thể chuyển sang máy khác; một domain có thể chuyển địa chỉ; một port có thể được tái sử dụng cho dịch vụ khác theo thời điểm. Không nên đặt các khóa nghiệp vụ quan trọng (như ID người dùng hoặc ID đơn hàng) bằng IP/port/MAC.

## 28. Tình huống tổng hợp: dịch vụ truy cập được trong LAN nhưng không qua Internet

Một nhóm phát triển chạy ứng dụng web trên laptop và thông báo:

> “Ở máy chủ truy cập `http://localhost:8080` được, nhưng đồng nghiệp ở mạng khác không mở được `http://catalog.example.com:8080`.”

Hãy dùng bốn khái niệm để phân tích, **không tự kết luận ngay “DNS hỏng”**.

### 28.1. Bước 1 — Địa chỉ bind

Nếu server chỉ bind `127.0.0.1:8080`, ứng dụng chỉ nhận kết nối qua loopback IPv4 theo cấu hình đó. DNS trỏ `catalog.example.com` tới một IP ngoài **không tự biến listener loopback thành listener từ Internet**.

### 28.2. Bước 2 — IP và định tuyến

Giả sử laptop có private IP `192.168.1.20`. Đồng nghiệp ở mạng khác **không thể mặc định định tuyến trực tiếp** tới private IP này qua Internet công cộng.

Cần xác định hạ tầng: VPN/private routing, public IP, NAT gateway, reverse proxy hoặc nền tảng triển khai.

### 28.3. Bước 3 — DNS

`catalog.example.com` cần có bản ghi phù hợp tới endpoint có thể truy cập từ nơi thử. Nếu DNS trỏ tới IP cũ/không đúng, quá trình kết nối thất bại dù server nội bộ vẫn chạy.

Nhưng **DNS đúng chỉ là một điều kiện**, không thay thế route, NAT hay firewall.

### 28.4. Bước 4 — Port

URL có `:8080` yêu cầu **TCP port 8080** nếu dùng HTTP trên TCP theo ví dụ. Cần có:

- Listener thích hợp ở nơi lưu lượng cuối cùng đến.
- Đường chuyển tiếp nếu NAT/proxy được sử dụng.
- Firewall cho phép từ những nguồn được ủy quyền.
- Backend thực sự xử lý request.

Nếu chỉ mở TCP 443 trên gateway mà domain URL yêu cầu 8080, hệ thống cần **proxy/port mapping được cấu hình đúng**; không có quy tắc port tự tương đương.

### 28.5. Bước 5 — Xác thực và bảo mật

Mở một ứng dụng thử nghiệm qua HTTP công khai có thể bộc lộ nội dung và credentials. Khi triển khai thật, cần cân nhắc HTTPS/TLS, xác thực, giới hạn truy cập, cập nhật phần mềm và log.

### 28.6. Sơ đồ các chỗ có thể sai

```mermaid
flowchart TD
    A["catalog.example.com"] --> B["DNS: địa chỉ được trả"]
    B --> C["Public route / VPN / đường phù hợp"]
    C --> D["Firewall / NAT / reverse proxy"]
    D --> E["Listener IP:port"]
    E --> F["HTTP handler"]
    F --> G["Ứng dụng và dữ liệu"]
```

Nếu chặng E chỉ có `127.0.0.1:8080`, các chặng trước **không thể tự sửa** nhầm lẫn về listener. Nếu chặng B sai, sửa listener cũng không giúp client đang nối tới địa chỉ khác.

### 28.7. Phương pháp thử không làm lộ dịch vụ

Ở môi trường lab được phép:

1. Kiểm tra listener cục bộ với `localhost`.
2. Kiểm tra listener trên IP interface LAN từ máy khác **trong cùng mạng được phép**.
3. Kiểm tra DNS từ máy khách và record type.
4. Kiểm tra route/firewall và proxy ở những mạng liên quan.
5. Chỉ khi có nhu cầu và chính sách cho phép, triển khai endpoint từ bên ngoài bằng hạ tầng bảo vệ phù hợp.

Đây là trình tự **thu hẹp nguồn lỗi theo tầng**, không phải hướng dẫn đưa dịch vụ thử nghiệm không bảo vệ ra Internet công khai.

## 29. Bài tập thực hành và lời giải

Các bài tập sau dùng **địa chỉ ví dụ và mạng giả định**, trừ khi nói rõ dùng loopback hoặc dải private. Không cần truy cập hay quét bất kỳ hệ thống Internet ngoài nào để giải.

### Bài 1 — Ghép đúng bốn loại định danh

Cho bốn giá trị:

```text
A. 02:11:22:33:44:55
B. 192.168.1.20
C. 443
D. www.example.com
```

Ghép với MAC, IP, transport port và domain.

**Đáp án:** A là MAC minh họa; B là IPv4 private; C là số cổng (cần biết thêm TCP/UDP khi mô tả endpoint); D là tên miền.

### Bài 2 — Dùng MAC để gửi qua Internet?

Laptop và server ở hai mạng khác nhau, giữa chúng có nhiều IP router. Laptop cần biết **MAC của server ở xa** để gửi packet đầu tiên không?

**Đáp án:** thông thường **không**. Laptop chọn next hop theo bảng route và tìm địa chỉ liên kết của next hop ở LAN, ví dụ MAC của default gateway. Router tiếp tục đóng frame phù hợp cho các liên kết tiếp theo.

### Bài 3 — Địa chỉ MAC dài bao nhiêu?

MAC kiểu EUI-48 `02:11:22:33:44:55` có bao nhiêu octet và bit?

**Đáp án:** 6 octet, mỗi octet 8 bit, tổng \(6\times8=48\) bit. Đây là dạng phổ biến, không phải mọi địa chỉ của mọi mạng đều buộc dài 48 bit.

### Bài 4 — Router làm đổi trường gì?

Trong đường truyền IP qua Ethernet thông thường không có NAT/tunnel, cho ba trường:

1. Ethernet MAC đích.
2. IP đích.
3. IPv4 TTL hoặc IPv6 Hop Limit.

Hãy nêu trường nào thường đổi khi packet đi qua router.

**Đáp án:** header tầng liên kết được tạo lại nên MAC đích phù hợp chặng mới; TTL/Hop Limit giảm theo quy tắc định tuyến; IP đích thường giữ nguyên khi không có NAT/tunnel/cơ chế biến đổi đích.

### Bài 5 — Switch dựa vào trường nào?

Một switch Ethernet Layer 2 chuyển frame trong VLAN theo bảng forwarding. Nó thường học/tra cứu địa chỉ nào?

**Đáp án:** học MAC **nguồn** từ frame đi vào và tra MAC **đích** khi chuyển frame, trong phạm vi forwarding/VLAN phù hợp. Switch không cần truy cập bảng tên miền DNS để chuyển frame Ethernet thông thường.

### Bài 6 — Đếm số bit của IPv4/IPv6

Một IPv4 address có bao nhiêu bit? IPv6 có bao nhiêu bit?

**Đáp án:** IPv4 32 bit, IPv6 128 bit. Số ký tự của cách viết text không phải số bit của địa chỉ.

### Bài 7 — Mạng /24

Host có `192.168.1.20/24`. Xác định network address, subnet mask và số địa chỉ của khối /24.

**Đáp án:** network `192.168.1.0/24`, mask `255.255.255.0`, số địa chỉ \(2^8=256\). Với mô hình host/broadcast IPv4 truyền thống thường còn 254 địa chỉ host có thể gán, nhưng không dùng quy tắc trừ 2 cho mọi prefix.

### Bài 8 — Mạng /26

Địa chỉ `192.168.1.70/26` thuộc mạng nào?

**Đáp án:** `192.168.1.64/26`, vì /26 có block 64 địa chỉ và octet cuối 70 thuộc dải 64–127. Mask `255.255.255.192`; broadcast truyền thống `192.168.1.127`.

### Bài 9 — Phân biệt hai subnet

Hai host `192.168.1.70/26` và `192.168.1.130/26` có nằm cùng một subnet theo prefix đã cho không?

**Đáp án:** không. Host đầu ở `192.168.1.64/26`; host sau ở `192.168.1.128/26`. Nếu muốn trao đổi IP thông thường giữa chúng, cần đường đi phù hợp qua router hoặc topology/policy hỗ trợ.

### Bài 10 — Private IPv4

Trong các địa chỉ `10.1.2.3`, `172.20.1.9`, `172.40.1.9` và `192.168.10.5`, địa chỉ nào thuộc RFC 1918?

**Đáp án:** `10.1.2.3` thuộc `10/8`, `172.20.1.9` thuộc `172.16/12`, `192.168.10.5` thuộc `192.168/16`. `172.40.1.9` **không** thuộc dải RFC 1918 `172.16.0.0–172.31.255.255`.

### Bài 11 — Loopback

Một server bind `127.0.0.1:8080`. Máy khác trong LAN có thể mặc định truy cập listener đó bằng cách gửi TCP tới IP riêng của laptop không?

**Đáp án:** không. `127.0.0.1` là loopback của **host nơi chạy listener**, không tự bind trên interface LAN. Cần một listener phù hợp và network policy/route cho đường truy cập được phép.

### Bài 12 — Địa chỉ IPv6

Rút gọn `2001:0db8:0000:0000:0000:0000:0000:0020`.

**Đáp án:** `2001:db8::20`. Chỉ được dùng `::` một lần trong một địa chỉ IPv6 để tránh mơ hồ về số nhóm zero được lược bỏ.

### Bài 13 — Dải IPv6 link-local

`fe80::1234` có thể được dùng làm địa chỉ máy chủ toàn cục, định tuyến qua nhiều Internet router theo cách thông thường không?

**Đáp án:** không. `fe80::/10` là **link-local IPv6**; cần phạm vi liên kết/interface phù hợp. Nó phục vụ những thao tác cục bộ, không phải global unicast address.

### Bài 14 — IPv6 có broadcast không?

IPv6 dùng broadcast địa chỉ kiểu `255.255.255.255` để tìm neighbor giống IPv4 ARP không?

**Đáp án:** không. IPv6 không có broadcast như IPv4; Neighbor Discovery sử dụng ICMPv6 và multicast thích hợp.

### Bài 15 — ARP tìm ai?

Client `192.168.1.20/24` cần kết nối `198.51.100.20` qua gateway `192.168.1.1`. Trên Ethernet LAN truyền thống, ARP request đầu tiên có thể hỏi địa chỉ IPv4 nào?

**Đáp án:** thường hỏi **`192.168.1.1`**, tức next-hop gateway, để tìm MAC dùng cho frame LAN đầu tiên. Không cần ARP trực tiếp `198.51.100.20` nếu đó không phải on-link destination.

### Bài 16 — ARP và DNS

Hai câu hỏi:

- “MAC nào tương ứng IPv4 gateway `192.168.1.1` trên LAN?”
- “A record của `www.example.com` là gì?”

Giao thức/cơ chế nào phù hợp?

**Đáp án:** câu đầu dùng **ARP** trong Ethernet IPv4 tương ứng; câu sau dùng **DNS**. ARP không tra website và DNS không cung cấp MAC next hop LAN.

### Bài 17 — IPv6 tìm neighbor bằng gì?

Trên IPv6, dùng ARP hay Neighbor Discovery để tìm thông tin neighbor?

**Đáp án:** dùng **Neighbor Discovery qua ICMPv6** theo quy tắc giao thức, không dùng ARP.

### Bài 18 — Domain nằm ở đâu trong URL?

Tách `https://www.example.com:8443/books?q=network` thành scheme, host, port, path và query.

**Đáp án:** scheme `https`, host `www.example.com`, port `8443`, path `/books`, query `q=network`. Không gọi toàn URL là domain name.

### Bài 19 — Record A hay AAAA?

Muốn lấy một **IPv4 address** từ DNS, hỏi record type nào? Muốn lấy **IPv6** thì hỏi gì?

**Đáp án:** A cho IPv4; AAAA cho IPv6. Một tên có thể có cả hai, một trong hai hoặc không có theo cấu hình.

### Bài 20 — Alias DNS

`catalog.example.com` có CNAME trỏ tới `web.example.com`. CNAME có phải chính một IPv4 address không?

**Đáp án:** không. CNAME trỏ tới **tên khác**; resolver có thể cần tra cứu tiếp A/AAAA của tên đích để có địa chỉ IP thích hợp.

### Bài 21 — DNS TTL

Một resolver vừa cache A record với TTL 300 giây. Admin đổi record ở authoritative server ngay sau đó. Có thể khẳng định mọi client đều thấy IP mới trong cùng một thời điểm đúng 300 giây sau không?

**Đáp án:** không. Các cache bắt đầu từ những thời điểm khác nhau; còn có policy resolver, browser/OS cache và khả năng phục vụ dữ liệu stale. TTL là thời hạn cache theo quy tắc, không phải bộ hẹn giờ đồng bộ toàn Internet.

### Bài 22 — TTL và TCP connection

Một client đã mở TCP tới IP A theo DNS. Sau đó A record đổi thành IP B và TTL cũ hết hạn. Kết nối TCP hiện tại có tự biến thành kết nối tới IP B không?

**Đáp án:** không. Kết nối đã thiết lập sử dụng những endpoint theo trạng thái của nó; DNS lookup mới có thể ảnh hưởng kết nối **sau đó**, không tự thay đổi đích của kết nối TCP hiện có.

### Bài 23 — Một domain, nhiều IP

DNS trả hai A records và một AAAA record. Có được suy mỗi request chắc chắn được chia tải đều qua ba máy vật lý không?

**Đáp án:** không. Việc lựa chọn IP, chính sách của resolver/client, cache, load balancer và anycast có thể ảnh hưởng. Nhiều IP cũng không chứng minh có đúng ba máy vật lý.

### Bài 24 — Nhiều domain, một IP

`www.example.com` và `docs.example.com` cùng có A record `192.0.2.20`. Có nhất thiết là lỗi DNS không?

**Đáp án:** không. Reverse proxy/virtual hosting có thể phục vụ nhiều hostname qua một IP/port, chọn ứng dụng bằng thông tin HTTP/TLS phù hợp.

### Bài 25 — Cổng source và destination

Cho:

```text
192.168.1.20:54001  --TCP-->  198.51.100.20:443
```

Chỉ ra source port, destination port và giao vận.

**Đáp án:** source port 54001, destination port 443, giao vận TCP. Địa chỉ nguồn/đích là hai giá trị IPv4 tương ứng.

### Bài 26 — Tại sao nhiều client cùng dùng TCP 443?

Hai client có cổng nguồn khác nhau cùng kết nối tới `198.51.100.20:443`. Server có bắt buộc tạo thêm port 444 cho client thứ hai không?

**Đáp án:** không. OS có thể phân biệt các kết nối bằng các trường endpoint/protocol. Cùng một port đích lắng nghe có thể phục vụ nhiều kết nối riêng.

### Bài 27 — TCP/53 và UDP/53

Một firewall cho UDP destination port 53 đi qua nhưng chặn TCP destination port 53. Có thể nói “mọi kiểu DNS truyền thống qua port 53 đều được cho phép” không?

**Đáp án:** không. TCP và UDP là hai giao vận riêng; một số trao đổi DNS cần TCP 53 hoặc cơ chế vận chuyển khác. Policy phải được mô tả theo giao vận và chiều lưu lượng.

### Bài 28 — Cổng số học

`65535` có hợp lệ trong trường port 16 bit không? `65536` có hợp lệ không?

**Đáp án:** 65535 là giá trị tối đa có thể biểu diễn bằng 16 bit không dấu; 65536 vượt phạm vi. Một số port hợp lệ về số học vẫn có ý nghĩa/quyền sử dụng đặc biệt theo API/OS.

### Bài 29 — Port nguồn tạm thời

Vì sao client gọi HTTPS tới TCP 443 thường sử dụng một cổng nguồn như 54001 thay vì phải tự bind cổng 443?

**Đáp án:** hệ điều hành có thể cấp **ephemeral source port** cho kết nối outbound; destination port xác định dịch vụ mà client muốn kết nối. Nhiều client có thể dùng các cổng nguồn khác nhau và cùng một cổng đích.

### Bài 30 — NAT thay đổi gì?

Đối với packet:

```text
LAN: 192.168.1.20:54001 -> 198.51.100.20:443
WAN: 203.0.113.5:62010 -> 198.51.100.20:443
```

Trường nào thay đổi trong ví dụ?

**Đáp án:** source IP và source port được dịch; IP/port đích giữ nguyên trong quy tắc minh họa. Đây là ví dụ **NAT/PAT**; những cấu hình DNAT hoặc proxy có thể thay đổi trường khác.

### Bài 31 — NAT và định danh người dùng

Hai người trong cùng mạng gia đình có thể xuất hiện với **cùng một public IPv4 nguồn** khi server nhận request không?

**Đáp án:** có, nếu họ dùng chung địa chỉ ngoài qua NAT. Public IP **không phải khóa định danh người dùng** và không chứng minh có đúng một thiết bị hoặc một tài khoản.

### Bài 32 — Port forwarding

Server nội bộ lắng nghe `192.168.1.20:443`. Gateway có public endpoint `203.0.113.5:8443` và rule TCP 8443 → 192.168.1.20:443. Client ngoài phải sử dụng port nào theo giả định không có proxy/redirect khác?

**Đáp án:** kết nối tới destination **TCP 8443 ở public endpoint**, rồi gateway dịch tới TCP 443 bên trong. Cần có route, public reachability, firewall và dịch vụ phù hợp; các IP chỉ là ví dụ.

### Bài 33 — Private IP và Internet

Máy `192.168.1.20` có thể truy cập HTTPS trên Internet nhờ NAT/proxy không?

**Đáp án:** có thể, nếu mạng và policy cho phép. Private IPv4 không được định tuyến toàn cục như địa chỉ public thông thường, nhưng host có thể giao tiếp ra ngoài qua hạ tầng dịch/đại diện thích hợp.

### Bài 34 — DHCP so với DNS

Laptop cần cấu hình IP `192.168.1.20/24`, gateway `192.168.1.1` và resolver `192.168.1.1`. Giao thức nào thường đưa cấu hình IPv4 tự động? Resolver dùng giao thức gì khi tra `www.example.com`?

**Đáp án:** DHCPv4 có thể cung cấp các thông tin cấu hình theo policy; DNS cung cấp tra cứu tên. DHCP không phải chính record A của website.

### Bài 35 — HTTPS và certificate

DNS trả IP đúng và TCP kết nối `:443` thành công, nhưng certificate không khớp hostname người dùng yêu cầu. Có nên coi HTTPS thành công và bỏ qua lỗi tên chỉ vì IP đúng không?

**Đáp án:** không. Kiểm tra chứng chỉ/hostname là một phần của xác thực TLS theo mô hình tin cậy. Kết nối IP/port không chứng minh danh tính dịch vụ.

### Bài 36 — HTTP/3 và UDP 443

Một người nói “HTTPS chỉ có thể chạy trên TCP 443”. Vì sao phát biểu ấy quá hẹp?

**Đáp án:** HTTPS với HTTP/1.1 hoặc HTTP/2 thường dùng TLS/TCP, nhưng HTTP/3 dùng QUIC trên **UDP**, phổ biến UDP 443. Cũng có thể cấu hình những port khác theo URL/dịch vụ.

### Bài 37 — Kiểm tra URL và IPv6

Muốn viết IPv6 literal `2001:db8::20` với port 8443 trong URL HTTPS, dạng authority nào đúng?

**Đáp án:** `https://[2001:db8::20]:8443/`. Dấu ngoặc vuông tách dấu hai chấm của IPv6 khỏi phần chỉ port.

### Bài 38 — Ping được nhưng website không vào

Client ping được IP server nhưng truy cập `https://server:443` thất bại. Vì sao ping không đủ?

**Đáp án:** ICMP echo phản hồi ở tầng mạng không chứng minh TCP/UDP port 443 mở, TLS thành công, chứng chỉ hợp lệ hoặc ứng dụng web có phản hồi đúng. Cần kiểm tra riêng các tầng sau.

### Bài 39 — DNS trả đúng nhưng “connection refused”

Ứng dụng giải quyết tên ra IP như mong muốn nhưng nhận lỗi TCP connection refused. Hãy nêu ít nhất ba khả năng cần kiểm tra.

**Hướng giải:** không có listener ở IP/port/giao vận tương ứng; server chỉ bind loopback; firewall/proxy chủ động từ chối; service chưa khởi động; cấu hình port sai. Cần xem listener và policy từ đúng vị trí mạng.

### Bài 40 — Đã bind `0.0.0.0` có chắc truy cập công khai?

Một server `bind(("0.0.0.0",8080))` thành công trên máy LAN. Có được kết luận mọi người trên Internet đều truy cập được dịch vụ?

**Đáp án:** không. Wildcard bind IPv4 cho phép nhận trên những interface phù hợp theo OS, nhưng public route, NAT, firewall, mạng nhà cung cấp và policy ứng dụng vẫn quyết định khả năng truy cập.

### Bài 41 — Root DNS có lưu mọi website?

Một người cho rằng recursive resolver chỉ cần gửi query tới root server là nhận ngay IPv4 của mọi website. Điều gì sai?

**Đáp án:** DNS là hệ phân cấp; root thường cung cấp **delegation** cho TLD/zone liên quan. Resolver có thể cần tiếp tục hỏi authoritative sources; thường còn có cache giúp bỏ qua nhiều lượt hỏi.

### Bài 42 — Quyền sở hữu domain và địa chỉ IP

Một chủ website chuyển dịch vụ từ IP A sang IP B. Điều gì cần quản lý để người dùng vẫn dùng cùng URL?

**Hướng giải:** record DNS/traffic steering phù hợp, cache/TTL, route/policy, dịch vụ lắng nghe trên endpoint mới, TLS certificate/hostname, rollout/rollback và quan sát lỗi. Domain có thể giữ nguyên trong khi địa chỉ endpoint đổi.

### Bài 43 — MAC có xác thực thiết bị không?

Một mạng cho rằng “MAC không thể thay đổi nên không cần mật khẩu”. Có nên sử dụng quan niệm đó làm cơ chế xác thực chính?

**Đáp án:** không. MAC có thể được giả lập/đổi, nhiều thiết bị randomize; kiểm soát truy cập quan trọng cần xác thực và quản trị chính sách thích hợp.

### Bài 44 — Header IP có thể bị giả?

Một web service chỉ dùng `client_ip` để xác nhận người được quyền truy cập thông tin riêng tư. Vì sao chưa đủ?

**Hướng giải:** IP có thể dùng chung qua NAT/proxy, thay đổi khi chuyển mạng; header chuyển tiếp có thể bị giả khi proxy chưa cấu hình đúng; định danh người dùng phải dựa vào cơ chế authentication/authorization phù hợp, không chỉ IP.

### Bài 45 — Chẩn đoán theo bốn loại định danh

Một đồng nghiệp nói: “Domain `catalog.example.com` đã phân giải được, nên MAC, IP và port chắc chắn đều đúng”. Hãy phản biện theo từng tầng.

**Hướng giải:** DNS cho dữ liệu tên/IP; route/neighbor/MAC của next hop còn có thể hỏng; firewall/NAT có thể chặn; TCP port có thể không có listener; TLS/HTTP vẫn có thể thất bại. Tra tên thành công chỉ xác nhận một bước, không xác nhận toàn đường.

### Bài 46 — Không nhầm DNS với dữ liệu ứng dụng

Một web server trả HTTP 404 cho URL `https://www.example.com/books/unknown`. Có thể kết luận DNS của domain bị lỗi không?

**Đáp án:** không. HTTP 404 thường chỉ ra tầng ứng dụng/proxy đã trả trạng thái “không tìm thấy” theo giao thức. DNS có thể đã hoạt động hoàn toàn bình thường; cần kiểm tra path/resource và application routing.

### Bài 47 — Kiểm tra nguồn gốc địa chỉ

Host có `10.0.0.15` và `2001:db8::15` trong một ví dụ. Có được kết luận host đó thật sự có kết nối Internet IPv6 toàn cục chỉ vì địa chỉ `2001:db8::15` trông giống global unicast?

**Đáp án:** không. `2001:db8::/32` là prefix dành cho **tài liệu**, không là endpoint công khai thật. Ngay cả với địa chỉ global được cấp hợp lệ, route/firewall và dịch vụ vẫn cần kiểm tra riêng.

### Bài 48 — Một endpoint TCP cần những thông tin gì?

Cho hai kết nối tới một server:

```text
A: 192.168.1.20:54001 -> 198.51.100.20:443, TCP
B: 192.168.1.21:54001 -> 198.51.100.20:443, TCP
```

Hai kết nối có nhất thiết là một vì cùng dùng source port 54001 và destination port 443?

**Đáp án:** không. Source IP khác nhau; toàn bộ tuple (IP nguồn, port nguồn, IP đích, port đích, giao thức) cho thấy hai kết nối khác biệt theo mô hình TCP.

## 30. Bảng kiểm trước khi thiết kế hoặc gỡ lỗi kết nối

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Dữ liệu đầu vào là URL, domain, IP hay MAC? | Phân tích **đúng loại định danh**, không đưa domain vào chỗ MAC hay port vào chỗ IP. |
| Địa chỉ MAC dùng tại liên kết nào? | Nhận biết interface/next hop và miền L2/VLAN phù hợp. |
| Giao diện có IP và prefix hợp lệ không? | Không chỉ “đã vào Wi-Fi”; kiểm tra cấu hình mạng. |
| IP là IPv4 hay IPv6? | Biết họ địa chỉ, record A/AAAA và route của từng họ. |
| Địa chỉ có thuộc private/link-local/loopback không? | Không nhầm những phạm vi này với endpoint Internet toàn cục. |
| Prefix có đúng không? | Tính subnet bằng bit/prefix, không đoán từ vài octet giống nhau. |
| Có route đến IP đích không? | Xem route table, default gateway, VPN và policy. |
| Next hop ở liên kết đang dùng là ai? | ARP với IPv4 hoặc ND với IPv6 theo điều kiện tương ứng. |
| Truyền qua router có làm đổi MAC không? | Phân biệt frame từng chặng và packet IP. |
| Có NAT hoặc proxy không? | Xác định địa chỉ/cổng bị dịch, public reachability và mapping. |
| Domain phân giải từ resolver nào? | Ghi query name, query type, resolver và thời điểm. |
| Tên có A/AAAA/CNAME nào? | Không suy một tên bắt buộc có đúng một IP. |
| DNS cache/TTL có ảnh hưởng không? | Phân biệt authoritative record với kết quả từ cache. |
| URL có port tường minh không? | Nếu không, dùng port theo scheme/giao thức thích hợp. |
| TCP hay UDP? | Port number đơn lẻ chưa mô tả đủ giao vận. |
| Client dùng source port nào? | Đọc socket endpoints; không nhầm source/destination. |
| Dịch vụ bind IP/interface nào? | Loopback, specific interface hay wildcard? |
| Có port listener và policy inbound phù hợp không? | Xem firewall, NAT forwarding, service health. |
| HTTPS có xác thực hostname đúng không? | Kiểm tra TLS certificate, SNI/authority và chain theo policy. |
| HTTP/ứng dụng trả phản hồi gì? | Phân biệt 404/403/5xx với lỗi DNS/transport. |
| Có dùng reverse proxy/load balancer không? | Xác định frontend endpoint và backend thực. |
| Có timeout, retry và hạn mức không? | Không giả định packet hoặc connection chắc chắn thành công. |
| Có nhiều client hoặc nhiều request không? | Phân biệt kết nối bằng endpoint và tránh dùng IP làm ID người dùng. |
| Có dữ liệu nhạy cảm trong logs không? | Giảm lưu giữ token, URL query và metadata không cần thiết. |
| Có kiểm tra địa chỉ được phép khi server fetch URL không? | Bảo vệ SSRF, redirect, DNS re-resolution và egress policy. |
| Đã giới hạn phạm vi thực hành chưa? | Chỉ kiểm tra localhost/lab/hệ thống có quyền, không quét bên khác. |

## 31. Tổng kết

**MAC, IP, cổng và tên miền** phối hợp để máy tính trao đổi dữ liệu nhưng không thay thế được nhau:

1. **MAC address** là địa chỉ liên kết của giao diện trong những mạng như Ethernet/Wi-Fi theo quy tắc tương ứng. Nó giúp chuyển **frame ở liên kết cục bộ**, không phải tên đích toàn cầu cho mọi gói Internet.
2. **IP address** là địa chỉ logic để **định tuyến packet giữa các mạng**. IPv4 dài 32 bit; IPv6 dài 128 bit. Một host có thể có nhiều IP, và một địa chỉ có thể được dùng trong các mô hình NAT, anycast, proxy hoặc cân bằng tải.
3. **Transport port** (ví dụ TCP 443 hoặc UDP 53) xác định endpoint/dịch vụ theo giao vận. Port 16 bit có giá trị từ 0 đến 65535; source port và destination port khác vai trò. Một kết nối TCP không được nhận diện chỉ bằng một port đơn lẻ.
4. **Domain name** là tên logic trong hệ DNS. DNS có thể trả A/AAAA hoặc các bản ghi khác, dùng cache/TTL và authoritative nameservers. Một tên không nhất thiết tương ứng một IP hoặc một máy duy nhất.

Khi gửi gói tới một website:

```text
Tên miền
    | DNS lookup (nếu cần, có thể từ cache)
    v
Địa chỉ IP đích
    | Route lookup
    v
Next hop trên liên kết hiện tại
    | ARP (IPv4) / ND (IPv6) khi cần
    v
Địa chỉ liên kết/MAC cho frame chặng này
    |
    v
Gói đi qua các router, frame được tạo lại theo từng chặng
    |
    v
Đến endpoint IP + transport port phù hợp
    |
    v
TLS/HTTP hoặc giao thức ứng dụng kiểm tra và xử lý yêu cầu
```

Những điểm thường bị nhầm cần ghi nhớ:

- **MAC không đi xuyên Internet như IP đích định tuyến**; khi gửi tới server xa, máy thường dùng MAC của gateway trên LAN.
- **ARP không phải DNS**, và IPv6 dùng **Neighbor Discovery**, không phải ARP.
- **IP đúng không chứng minh port mở**; port mở không chứng minh TLS đúng; TLS đúng không chứng minh quyền truy cập hay nội dung nghiệp vụ đúng.
- **DNS thành công không phải kết nối thành công**; DNS record có thể ở cache và thay đổi khác thời điểm với connection đã mở.
- **NAT là dịch địa chỉ/port**, không phải tên gọi khác của firewall, TLS hay DNS.
- **Địa chỉ không phải danh tính người dùng**: MAC có thể đổi, IP có thể chia sẻ, domain có thể trỏ nhiều server; phải dùng cơ chế xác thực/phân quyền phù hợp.
- **Một URL có nhiều thành phần**: scheme, host, port, path và query có những trách nhiệm riêng.

Trước một lỗi kết nối, hãy luôn hỏi **bốn câu theo đúng thứ tự tư duy**:

**“Tôi đang gọi dịch vụ theo tên nào? Tên ấy cho tôi những IP nào và route đi ra sao? Kết nối dùng giao thức/port/endpoint nào? Khi kết nối tới nơi, tầng TLS và ứng dụng có xác nhận đúng dịch vụ và xử lý đúng yêu cầu không?”**

Trả lời tách bạch những câu hỏi ấy giúp bạn đi từ cấu trúc bit của địa chỉ, thuật toán tìm đường và cơ chế hệ điều hành đến việc xây dựng và vận hành dịch vụ web, mạng và cơ sở dữ liệu một cách có hệ thống.
