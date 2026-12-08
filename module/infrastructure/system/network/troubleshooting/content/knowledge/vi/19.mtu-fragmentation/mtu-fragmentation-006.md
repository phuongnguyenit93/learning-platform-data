# Đánh giá phần dung lượng tăng thêm của VPN, overlay và tunnel

## 1. Tình huống mở đầu và kết quả học tập

Một người dùng kết nối VPN và truy cập API nội bộ. `ping` gói nhỏ thành công, DNS trả đúng địa chỉ, TCP 443 bắt tay được, nhưng tải tệp vài MB thường treo, đôi lúc TLS handshake hoặc gRPC stream bị timeout. Người khác trong mạng LAN truy cập bình thường. Một cụm Kubernetes dùng overlay lại có lỗi tương tự chỉ khi gửi payload lớn; kỹ sư đã tăng timeout và khởi động lại service nhưng không cải thiện.

Đây là nhóm dấu hiệu thường khiến chúng ta nghi ngờ **MTU, phần overhead của encapsulation và Path MTU Discovery**, song không được kết luận ngay. VPN/overlay/tunnel thêm header, metadata, nonce, thẻ xác thực hoặc lớp Ethernet vào packet ban đầu. Cùng một payload IP có thể **vừa khít** link thường nhưng **vượt giới hạn** ở một chặng khi được bọc vào packet khác. Nếu gói lớn không đi được, ICMP thông báo đường đi bị chặn hoặc endpoint không điều chỉnh kích thước, lưu lượng có thể “chạy được với gói nhỏ, hỏng với gói lớn”.

Bài học thuộc chương **MTU và phân mảnh** của mô-đun **NETWORK_TROUBLESHOOTING**. Ta áp dụng tư duy chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP/routing, TCP, TLS, UDP/QUIC và HTTP, kết hợp lệnh quan sát, gói tin, log để **khoanh vùng nguyên nhân thay vì tự thay cấu hình theo phỏng đoán**.

Sau bài học, bạn có thể:

1. Phân biệt **link MTU**, **IP path MTU**, **tunnel/overlay inner MTU**, **underlay outer MTU**, **TCP MSS** và kích thước payload ứng dụng.
2. Liệt kê các thành phần overhead thường gặp với **GRE, VXLAN, Geneve, WireGuard, IPsec ESP/NAT-T, PPPoE**, VLAN và nhiều lớp tunnel lồng nhau.
3. Dùng công thức **inner MTU tối đa ≈ underlay path MTU − overhead từng lớp** kèm đúng giả định; không trừ double-count L2 hoặc bỏ qua header IPv6/option/padding.
4. Phân biệt IPv4 fragmentation và DF, IPv6 Packet Too Big, PMTUD và packetization-layer PMTUD; hiểu vì sao **ICMP bị chặn** tạo black-hole MTU.
5. Kiểm tra kích thước bằng `ip link`, `ip route get`, `tracepath`, `ping -M do`, `ss -ti`, `tcpdump` và công cụ Windows phù hợp.
6. Chẩn đoán ảnh hưởng tới TCP, TLS, HTTP, gRPC, UDP/QUIC và Kubernetes overlay; biết giới hạn của MSS clamping.
7. Đưa ra phép kiểm chứng/điều chỉnh có kiểm soát và báo cáo rõ kích thước **tại từng điểm đóng gói**, thay vì chỉ ghi “MTU phải giảm”.

> **Nguyên tắc:** MTU 1500 trên interface không đồng nghĩa ứng dụng gửi được 1500 byte **payload** qua tunnel. Phải xác định **1500 là MTU ở lớp nào, của giao diện nào, trên path nào và packet sẽ còn được thêm những header gì**.

Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là dải dành cho tài liệu; hostname `api.example.com` và các tên interface/pod trong ví dụ không chỉ ra hệ thống thật. Lệnh chỉ dùng tại điểm mạng được phép, có giới hạn kích thước/tần suất, không tạo tải phá hoại.

## 2. Định nghĩa trước khi tính overhead

**MTU (Maximum Transmission Unit)** là kích thước tối đa mà một giao diện hoặc chặng truyền cho một đơn vị dữ liệu thuộc **lớp mà MTU đó được định nghĩa**. Với Ethernet IP thông dụng, MTU 1500 thường chỉ **tổng kích thước gói IP**, gồm IP header và IP payload, **không** gồm Ethernet header, FCS. Khi bọc tunnel, packet IP ban đầu trở thành **inner packet** nằm bên trong một **outer packet** lớn hơn.

~~~text
Ứng dụng
   ↓
TCP/UDP payload
   ↓
Inner IP packet: [Inner IP header | TCP/UDP header | app data]
   ↓   VPN / overlay đóng gói
Outer IP packet: [Outer IP header | UDP/GRE/ESP/... |
                  tunnel metadata | inner packet | tag/padding]
   ↓
Underlay L2 frame: [Ethernet header | Outer IP packet | FCS]
   ↓
Link và các hop trên đường đi
~~~

### 2.1. Những đại lượng dễ bị trộn lẫn

| Thuật ngữ | Cách hiểu | Không được đồng nhất với |
| --- | --- | --- |
| **Inner IP MTU** | Giới hạn gói IP mà app/OS có thể gửi qua giao diện tunnel/overlay logic | Payload TCP/UDP nguyên chất |
| **Outer/underlay IP MTU** | Giới hạn gói IP sau encapsulation ở giao diện/đường underlay | Kích thước Ethernet frame trên dây |
| **Path MTU (PMTU)** | Giới hạn nhỏ nhất phù hợp theo đường đi IP đang dùng, có thể nhỏ hơn MTU local | MTU lớn nhất trong các hop |
| **Overhead encapsulation** | Header, tag, padding, inner Ethernet và metadata được bọc thêm so với inner packet | Cố định giống nhau cho mọi VPN/tunnel |
| **TCP MSS** | Giới hạn TCP payload segment được peer quảng bá/điều chỉnh khi thiết lập TCP | Tổng kích thước IP packet hoặc TLS record |
| **UDP payload length** | Dữ liệu của ứng dụng trong datagram UDP | Tổng IP length; còn header UDP và IP |
| **L2 overhead** | Ethernet header, VLAN, FCS, preamble... trên liên kết cụ thể | Các byte luôn phải trừ tiếp khỏi L3 IP MTU |
| **GSO/TSO/GRO size** | Buffer lớn trong kernel/capture trước/sau segmentation/coalescing | Một frame quá MTU đã đi trên dây |

### 2.2. Ví dụ không có tunnel

Trên đường IPv4/Ethernet MTU 1500, nếu header IPv4 cơ bản 20 byte và TCP header cơ bản 20 byte:

~~~text
1500 byte IP packet
  20 byte IPv4 header
  20 byte TCP header cơ bản
1460 byte TCP payload tối đa với giả định trên
~~~

Với IPv6 header cơ bản 40 byte và TCP header cơ bản 20 byte, con số tương ứng là **1440 byte payload TCP** trước khi xét extension/header options cụ thể. TCP options có thể làm header TCP của một packet lớn hơn 20 byte; MSS được quảng bá và cách TCP packetize còn phụ thuộc triển khai.

Với UDP trên IPv4 không option, UDP payload tối đa trong một IP packet 1500 byte (không phân mảnh) là `1500 − 20 − 8 = 1472 byte`. Trên IPv6 với header cơ bản 40 byte, con số là `1500 − 40 − 8 = 1452 byte`. Đây là **ví dụ về kích thước UDP payload**, không phải khuyến nghị rằng ứng dụng nên luôn phát datagram lớn tới mức đó.

## 3. Phần overhead nằm ở đâu?

Một packet inner IPv4 kích thước 1400 byte được đóng gói có thể trở thành outer IPv4 1460 byte, 1480 byte hoặc hơn tùy loại VPN/tunnel. Mỗi lớp thêm đúng những byte mà thiết kế giao thức yêu cầu:

~~~text
Ví dụ WireGuard trên outer IPv4/UDP (đơn giản hóa):

[Outer IPv4 20]
[Outer UDP 8]
[WG transport data header 16]
[Inner IP packet ... có thể kèm padding]
[Authentication tag 16]

Overhead cơ bản: 20 + 8 + 16 + 16 = 60 byte
             (chưa xét padding/thay đổi theo đường thực)
~~~

Một số cơ chế bọc **inner IP trực tiếp**; một số overlay bọc **cả inner Ethernet frame**. Vì thế VXLAN không chỉ có UDP và VXLAN header: còn có inner Ethernet header, dù ứng dụng gửi packet IP.

### 3.1. Bảng tham chiếu overhead, không phải hằng số sản xuất

Các số dưới đây chỉ tính phần **thêm vào kích thước inner IP packet** trong cấu hình tối giản đã nêu, với outer IPv4 cơ bản 20 byte hoặc IPv6 cơ bản 40 byte. Không tính outer Ethernet/FCS, tunnel tùy chọn, fragmentation, padding biến đổi, security association đặc biệt và những bọc lồng nhau ngoài giả định.

| Cơ chế | Thành phần thêm điển hình | Overhead cơ bản | Inner IP MTU lý tưởng khi outer PMTU 1500 |
| --- | --- | ---: | ---: |
| **GRE mang inner IP qua IPv4** | Outer IPv4 20 + GRE cơ bản 4 | **24 B** | **1476 B** |
| **GRE mang inner IP qua IPv6** | Outer IPv6 40 + GRE 4 | **44 B** | **1456 B** |
| **VXLAN qua outer IPv4/UDP**, không inner VLAN | Outer IPv4 20 + UDP 8 + VXLAN 8 + inner Ethernet 14 | **50 B** | **1450 B** |
| **VXLAN qua outer IPv6/UDP**, không inner VLAN | Outer IPv6 40 + UDP 8 + VXLAN 8 + inner Ethernet 14 | **70 B** | **1430 B** |
| **Geneve Ethernet overlay cơ bản trên IPv4** | Outer IPv4 20 + UDP 8 + Geneve base 8 + inner Ethernet 14 | **50 B + options** | **≤1450 B**, giảm theo options |
| **Geneve Ethernet overlay cơ bản trên IPv6** | Outer IPv6 40 + UDP 8 + Geneve base 8 + inner Ethernet 14 | **70 B + options** | **≤1430 B**, giảm theo options |
| **WireGuard qua outer IPv4/UDP** | Outer IPv4 20 + UDP 8 + data header 16 + AEAD tag 16 | **60 B + padding có thể có** | **≤1440 B**, trước padding |
| **WireGuard qua outer IPv6/UDP** | Outer IPv6 40 + UDP 8 + data header 16 + AEAD tag 16 | **80 B + padding có thể có** | **≤1420 B**, trước padding |
| **IPsec ESP tunnel qua IPv4**, ví dụ AES-GCM | Outer IPv4 20 + ESP SPI/seq 8 + explicit IV 8 + trailer tối thiểu 2 + tag 16 | **54 B + padding/biến thể** | **≤1446 B**, theo giả định |
| **IPsec ESP tunnel + NAT-T UDP** trên IPv4, ví dụ trên | Thêm UDP encapsulation 8 | **62 B + padding/biến thể** | **≤1438 B**, theo giả định |

**Đọc bảng đúng cách:**

1. **GRE**: các trường tùy chọn như key/sequence/checksum có thể làm header dài thêm; GRE kiểu khác, GRE over IPsec hoặc IPv4 options còn thêm overhead khác.
2. **VXLAN/Geneve**: con số 50/70 đã gồm **inner Ethernet 14 byte**, chưa gồm VLAN tag bên trong inner Ethernet frame (nếu có). Geneve options dài biến thiên; đừng luôn dùng 50/70 trong production.
3. **WireGuard**: data packet có overhead mật mã và có thể có padding/alignment, chưa tính nhiều lớp dưới tunnel. Giá trị **1420** thường gặp là lựa chọn MTU thận trọng cho đường outer IPv6 PMTU 1500, **không phải chứng minh** mọi path WireGuard đều chịu được 1420.
4. **IPsec**: ESP overhead phụ thuộc transport/tunnel mode, thuật toán, IV, padding, tag, NAT-T và chính sách DF. Ví dụ 54/62 không phải giá trị của mọi IPsec proposal. ESP-in-UDP NAT-T data packet không mặc định có cùng một marker bốn byte như một số dạng IKE/non-ESP traffic.
5. **Outer PMTU 1500** là giả định, không phải luôn là underlay thực. Nếu một hop có PMTU 1492/1400 hoặc overlay lồng nhau, phải tính lại từ **giới hạn nhỏ nhất trên đường**.

### 3.2. Vì sao VLAN, PPPoE và Ethernet cần tính khác?

Một Ethernet frame trên dây có header, FCS và có thể có **VLAN tag 4 byte**. Nếu một Ethernet interface vẫn được cấu hình **IP MTU 1500** và link hỗ trợ frame có tag đủ lớn, ta **không tự trừ 4 byte lần nữa khỏi IP MTU**. VLAN làm tăng L2 frame size; liệu thiết bị chấp nhận frame với tag hay không là câu hỏi riêng.

**PPPoE** thường tiêu thụ **8 byte** trong payload khung Ethernet cho PPPoE + PPP. Khi Ethernet payload capacity dành cho đường PPPoE là 1500 và không có hỗ trợ frame lớn hơn, IP MTU của phiên PPPoE thường là **1492**. Một số hệ thống có cơ chế cho IP MTU 1500 qua PPPoE với khả năng L2 lớn hơn, nên cần đo/cấu hình thực thay vì luôn mặc định 1492.

Các yếu tố khác như **MPLS labels, 802.1Q/QinQ, MACsec, cloud encapsulation** cũng cần phân biệt kích thước outer IP với kích thước frame thực trên từng liên kết. Đừng cộng các overhead L2 vào công thức L3 khi path MTU đầu vào đã được tính ở mức IP và thiết bị L2 thực tế đủ khả năng chuyển frame.

## 4. Công thức inner MTU hiệu dụng

Gọi:

- `P`: **outer IP path MTU** nhỏ nhất từ điểm đóng gói tới điểm giải đóng gói, tính byte.
- `H`: tổng byte overhead **được thêm sau inner IP packet** ở cùng đường đi, tính với đúng outer IP family, tunnel options, tag/padding.
- `M_inner`: giới hạn kích thước gói IP bên trong trước khi đóng gói.

Khi không chủ đích phân mảnh outer packet:

~~~text
M_inner + H ≤ P

⇒ M_inner ≤ P − H
~~~

Nếu overhead biến thiên, cần dùng **giới hạn overhead lớn nhất trong trạng thái cần hỗ trợ** hoặc margin an toàn đã đo. Một tunnel có nhiều đường/peer/SA/cipher khác nhau không nhất thiết có một `H` duy nhất.

### 4.1. Ví dụ GRE

Underlay IPv4 PMTU 1500; GRE thuần outer IPv4, không tùy chọn:

~~~text
Outer IP path MTU             = 1500
Outer IPv4 header             =   20
GRE base header               =    4
-------------------------------------
Inner IP packet tối đa        = 1476
~~~

Nếu outer IPv6 thay outer IPv4 và không có extension headers: `1500 − (40 + 4) = 1456`. Nếu GRE thêm key/sequence hoặc tunnel tiếp tục qua IPsec, phải trừ thêm đúng overhead thực.

### 4.2. Ví dụ VXLAN Ethernet overlay

Giả định outer IPv4 path MTU 1500, UDP/VXLAN cơ bản, inner Ethernet không tag:

~~~text
Outer IPv4 IP packet budget   = 1500
Outer IPv4 + UDP              =   28
VXLAN header                  =    8
Inner Ethernet header         =   14
-------------------------------------
Inner IP packet tối đa        = 1450
~~~

Đây là lý do nhiều triển khai VXLAN trên underlay MTU 1500 đặt overlay interface/IP MTU quanh **1450**, nếu không có thêm encapsulation hoặc options. Nếu cần inner IP MTU 1500, underlay outer IP path phải chịu được **ít nhất khoảng 1550** trong cấu hình cơ bản trên, chưa kể những tùy chọn/L2 khác. Không chỉ đặt `ip link mtu 9000` trên một VM rồi cho rằng mọi switch/underlay hop cùng hỗ trợ jumbo.

### 4.3. Ví dụ WireGuard IPv4 và IPv6

Giả định chỉ có WireGuard UDP tunnel, outer IP PMTU 1500, không thêm tunnel, trước padding:

~~~text
WG qua outer IPv4: 1500 − (20 + 8 + 16 + 16) = 1440
WG qua outer IPv6: 1500 − (40 + 8 + 16 + 16) = 1420
~~~

Số **1440/1420 là cận tính từ overhead cơ bản**, không có nghĩa nên tự cấu hình chính xác số đó trong mọi hệ thống. Nếu cùng peer lúc đi outer IPv4, lúc outer IPv6; nếu đường WAN/VPN có PPPoE hoặc tunnel khác; nếu có padding, MTU cần được chọn theo **trường hợp giới hạn** và kiểm chứng bằng traffic thật.

### 4.4. Ví dụ tunnel lồng nhau và PPPoE

Giả định dưới cùng là **IP path MTU 1492** do PPPoE. Một cấu hình lab có VXLAN Ethernet overlay đi **bên trong WireGuard outer IPv4/UDP**, không VLAN, không Geneve/IPsec và tạm bỏ qua padding WG:

~~~text
Underlay outer IP PMTU        = 1492
WireGuard outer IPv4 overhead =   60 (cơ bản)
VXLAN IPv4+UDP+VXLAN+Ethernet =   50 (cơ bản)
-------------------------------------
Inner overlay IP upper bound  = 1382
~~~

`1382` là **cận lý thuyết** theo đúng giả định, **không phải cấu hình được xác nhận an toàn**. WireGuard padding, lựa chọn inner/outer IPv6, VLAN tag, Geneve options, nhiều hop MTU thấp hơn hoặc pipeline khác có thể giảm thêm. Cần đo thêm đường đi thật; trong bài lab có thể chọn một mức **thấp hơn cận tính toán** để kiểm tra giả thuyết, nhưng không biến giá trị đó thành “MTU chuẩn” áp toàn hệ thống.

### 4.5. Giao diện nào nên mang MTU nào?

~~~text
L3 underlay (eth0 / WAN):
  Outer IP packets phải lọt qua path MTU thực
          |
          v
VPN interface (wg0 / tun0 / xfrm):
  Inner IP packets đã được hạn chế cho overhead VPN
          |
          v
Overlay interface (vxlan0 / bridge / pod veth):
  Inner overlay IP packets phải còn chỗ cho overlay + VPN
          |
          v
Application TCP/UDP:
  Segment/datagram size phải phù hợp inner path đã biết
~~~

**Không nhất thiết mọi giao diện đều cần cùng một MTU.** Ví dụ underlay 1500, WireGuard 1420, VXLAN lồng trong WireGuard có thể cần MTU nhỏ hơn nữa. Cần xác định **thứ tự encapsulation thật**: VXLAN đi trong WireGuard khác WireGuard đi trong VXLAN và có thể có outer family/metadata khác.

## 5. TCP MSS liên hệ với MTU ra sao?

TCP MSS là kích thước tối đa của **TCP data** trong một segment mà một peer quảng bá nó có thể nhận, thường được tính từ khả năng IP MTU trừ IP/TCP header tối thiểu.

~~~text
Ví dụ inner IPv4 MTU 1420:
  IPv4 base header           20
  TCP base header            20
  MSS cơ bản              = 1380 byte

Ví dụ inner IPv6 MTU 1420:
  IPv6 base header           40
  TCP base header            20
  MSS cơ bản              = 1360 byte
~~~

**Đừng coi MSS 1380 là tổng chiều dài TCP packet**. Một TCP segment có thêm IP/TCP header và TCP options, và stack điều chỉnh packetization theo PMTU/option thực. `SYN MSS option` là thông tin **bên nhận quảng bá cho phía còn lại về kích thước segment có thể nhận**, không phải phép đo trực tiếp PMTU của mọi hop.

### 5.1. MSS clamping ở firewall/VPN gateway

Một số gateway có thể điều chỉnh MSS option trong TCP SYN để hai phía không phát segment data quá lớn so với tunnel. Đây có thể là biện pháp tương thích khi có đường path MTU khó truyền thông tin, nhưng phải cân nhắc:

- MSS clamping **chỉ áp cho TCP**; nó không sửa UDP, QUIC, ICMP hoặc các giao thức IP khác.
- Giá trị phải xét **MTU trong cả hai chiều**, outer family, encapsulation và các thay đổi theo đường.
- Một số kết nối đang tồn tại không được thay đổi MSS chỉ vì gateway vừa đổi cấu hình; phải kiểm thử **kết nối mới** theo kế hoạch.
- Một tunnel có nhiều peer/path khác nhau có thể cần cách tính/PMTUD động; hạ MSS quá thấp làm tăng số packet, CPU và overhead.
- Không coi MSS clamp là sự thay thế hoàn toàn cho **PMTUD và truyền ICMP cần thiết**.

**Không tự thay nftables/iptables TCPMSS rule trên production** để xác nhận nghi vấn. Trước hết quan sát MSS trong SYN, `pmtu/mss/advmss` ở endpoint và lưu lượng qua tunnel; nếu thay đổi cần change control và rollback.

## 6. IPv4 fragmentation, DF và IPv6 Packet Too Big

### 6.1. IPv4 có thể phân mảnh ở đâu?

Trong IPv4, router **có thể** phân mảnh packet vượt MTU của liên kết ra **nếu gói cho phép phân mảnh** và thiết bị/hệ thống có xử lý. Khi bit **DF (Don't Fragment)** được đặt, router không được phân mảnh; nó phải bỏ packet quá lớn và thông thường báo **ICMP Destination Unreachable, Fragmentation Needed** (Type 3, Code 4), có thể kèm MTU hop.

~~~text
IPv4 datagram 1500, DF=1
        |
        v
Hop chỉ có IP MTU 1400
        |
        +--> Drop datagram 1500
        +--> ICMPv4 Type 3 Code 4 "Fragmentation Needed"
             quay về sender (nếu đường và policy cho phép)
        |
Sender cập nhật PMTU và gửi packet nhỏ hơn
~~~

Khi DF không được đặt, một số IPv4 hop có thể chia datagram thành nhiều fragments. Nhưng **phân mảnh không phải giải pháp mặc định an toàn**: các fragment có thể bị lọc, mất một mảnh làm hỏng cả datagram, chi phí xử lý/reassembly tăng, và nhiều mạng/tunnel cấm hoặc hạn chế fragmentation vì bảo mật/hiệu năng.

### 6.2. IPv6 không có router fragmentation

Trong IPv6, **router trung gian không phân mảnh** packet để vừa liên kết tiếp theo. Nếu packet vượt MTU, router phải bỏ và gửi **ICMPv6 Packet Too Big (Type 2, Code 0)** về source theo quy định. Nguồn gửi có thể sử dụng IPv6 Fragment extension header khi thực sự cần fragmentation theo cơ chế phù hợp.

IPv6 có yêu cầu xử lý đường liên kết với MTU tối thiểu **1280 byte ở tầng IPv6**, trừ khi một lớp bên dưới cung cấp khả năng thích ứng/fragmentation tương ứng. Nếu phép tính tunnel cho **inner IPv6 MTU nhỏ hơn 1280**, không nên đơn giản cấu hình giao diện IPv6 ở dưới 1280 rồi cho rằng IPv6 hoạt động bình thường; phải xem thiết kế adaptation, underlay PMTU và overhead.

### 6.3. Không đánh đồng “không thấy fragment” với “đường không có vấn đề”

Một path MTU black hole có thể xảy ra do packet có DF hoặc IPv6 router không phân mảnh và ICMP thông báo bị chặn. Khi đó packet lớn **bị bỏ**, không hề có fragment ở phía nhận để bạn đếm. Trường hợp khác, packet bị fragment nhưng policy chặn **non-initial fragments**, khiến ứng dụng vẫn không nhận được datagram dù một số fragment tới đích.

## 7. PMTUD, PLPMTUD và “black-hole MTU”

**Path MTU Discovery (PMTUD)** nhằm tìm giới hạn kích thước packet trên đường đi. Với IP truyền thống, việc nhận thông báo ICMP Fragmentation Needed/Packet Too Big cho phép endpoint giảm PMTU đã ghi nhận. **Packetization Layer PMTUD (PLPMTUD)** là cách tầng vận chuyển/ứng dụng dùng các probe và tín hiệu giao hàng để phát hiện giới hạn mà không phụ thuộc hoàn toàn vào ICMP.

~~~text
1) Client gửi small request → thành công
2) Client gửi packet lớn qua VPN → underlay hop bỏ packet
3) Hop tạo ICMP PTB về outer/tunnel sender
4) Nếu ICMP được nhận/xử lý → endpoint điều chỉnh PMTU
5) Nếu ICMP không đến hoặc không được tin/xử lý:
   sender tiếp tục gửi packet quá lớn → retransmit/timeout
~~~

### 7.1. Black-hole MTU có triệu chứng gì?

| Dấu hiệu | Vì sao gợi ý MTU/PMTUD | Điều vẫn có thể là nguyên nhân khác |
| --- | --- | --- |
| DNS, ping nhỏ, TCP SYN tốt; HTTPS tải lớn treo | Packet nhỏ lọt, packet lớn/response lớn không lọt tunnel | Proxy timeout, backend chậm, rate limit, TLS/certificate |
| Một hướng upload lỗi, download tốt | PMTU/route/NAT/policy có thể **bất đối xứng** | Application upload limit, WAF, storage |
| Chỉ khi bật VPN, không lỗi khi đi LAN | VPN thêm encapsulation overhead | VPN split DNS, ACL, MTU, route, proxy |
| Chỉ pod qua overlay lỗi payload lớn | VXLAN/Geneve/WG overhead giảm inner MTU | CNI policy, service routing, offload, CPU |
| TCP giảm MSS thì tốt hơn, UDP vẫn lỗi | TCP segment nhỏ hơn, UDP không bị MSS tác động | UDP-specific firewall/NAT/rate limiting |
| ICMP PTB xuất hiện cùng lúc retransmissions | Có bằng chứng packet vượt hop PMTU | Endpoint không cập nhật PMTU, ICMP giả/sai flow |
| ICMP PTB không xuất hiện trong capture | Có thể bị chặn/sai điểm quan sát | Không có MTU bottleneck, ICMP rate limit, capture mất |

**Một lần thử ping gói nhỏ thành công không xác nhận đường truyền cho gói lớn.** Ngược lại, một ping gói lớn timeout **không tự chứng minh MTU**: ICMP echo có thể bị thiết bị đích hoặc firewall chặn, giới hạn tần suất, hoặc packet đi route khác TCP/UDP nghiệp vụ.

### 7.2. Đường ICMP báo lỗi cũng phải được phép

ICMPv4 Type 3 Code 4 và ICMPv6 Type 2 cần đến được **đúng nguồn của outer packet** (đôi khi là VPN/tunnel gateway, không phải app client phía trong). Nếu tổ chức có firewall stateful, policy thường cần cho phép ICMP error được phân loại là **RELATED** khi hợp lệ, hoặc quy tắc tương ứng theo thiết kế. Không cần mở **mọi ICMP từ mọi nguồn** một cách thiếu kiểm soát, nhưng cũng không được chặn toàn bộ ICMP với giả định nó chỉ phục vụ ping.

ICMP PTB có thể bị giả mạo hoặc không khớp flow; endpoint cần kiểm tra tính hợp lệ theo stack/protocol. Khi thấy PMTU giảm bất thường, thu packet quote và log đầy đủ hơn thay vì tự chặn tất cả PTB.

### 7.3. Tunnel endpoint có thể xử lý PMTU thay cho ứng dụng

Một packet trong VPN có thể được gửi từ ứng dụng ở **inner network**, sau đó gateway đóng gói. Nếu underlay báo PTB cho outer packet, thiết bị đóng gói phải xử lý phù hợp: giảm tunnel MTU, truyền thông tin PMTU vào bên trong khi cần hoặc điều chỉnh cách đóng gói. Do đó chẩn đoán phải đo ở **tunnel ingress, tunnel egress và underlay path**; ứng dụng bên trong có thể không trực tiếp nhận ICMP của outer path.

## 8. Tính toán ví dụ end-to-end từ client đến container

Một kiến trúc mô phỏng:

~~~text
Laptop
  app TCP/IPv4
       |
       v
WG VPN interface (inner IPv4)
       |
       v
WG outer IPv4/UDP trên đường WAN có PPPoE
       | underlay PMTU 1492 (giả định đã xác minh)
       v
VPN gateway
       |
       v
Kubernetes VXLAN overlay trên underlay IPv4 MTU 1500
       |
       v
Pod backend
~~~

Điểm cần nhớ: **không nhất thiết trừ 60 + 50 từ một MTU duy nhất** nếu WireGuard và VXLAN là **hai đoạn nối tiếp, tunnel kết thúc rồi mới bắt đầu overlay**. Ta phải xác định packet có thực sự bị bọc **đồng thời** bởi hai lớp ở cùng chặng hay không.

### Trường hợp A — hai đoạn nối tiếp, không bọc lồng trên cùng underlay

~~~text
Đoạn laptop → VPN gateway:
  Underlay PMTU 1492 − WG IPv4 overhead cơ bản 60
  ⇒ inner packet upper bound khoảng 1432 (trước padding)

Đoạn gateway → backend qua VXLAN IPv4:
  Underlay PMTU 1500 − VXLAN Ethernet overhead 50
  ⇒ inner IP MTU khoảng 1450

Nếu cùng inner IP packet đi xuyên cả hai đoạn:
  Giới hạn end-to-end ≤ min(1432, 1450) = 1432
  (trước padding và overhead tùy chọn)
~~~

### Trường hợp B — VXLAN *đi bên trong* WG trên cùng một underlay

~~~text
Underlay PMTU                    1492
WG outer IPv4 overhead cơ bản     60
VXLAN outer IPv4 overhead         50
-------------------------------------
Inner IP MTU upper bound         1382
~~~

**Hai kết quả 1432 và 1382 khác nhau vì kiến trúc encapsulation khác nhau**, không phải vì có người tính sai phép trừ. Cần vẽ đúng packet nesting tại từng hop, đọc interface tunnel MTU, outer family và kiểm tra packet thực. Đây là điểm thường bị bỏ qua khi đội vận hành nghe “VPN + Kubernetes overlay” rồi tùy tiện trừ mọi overhead.

### 8.1. Bảng ngân sách MTU cho từng chặng

| Chặng | L3 PMTU đầu vào | Các lớp thực sự thêm trên chặng | Giới hạn inner IP mô hình |
| --- | ---: | --- | ---: |
| WAN có PPPoE | 1492 | WG outer IPv4/UDP ≈60 B + padding | ≤1432 B |
| Data center underlay | 1500 | VXLAN outer IPv4/UDP/inner Ethernet ≈50 B | ≤1450 B |
| Nếu VXLAN nằm trong WG ở WAN | 1492 | WG ≈60 B + VXLAN ≈50 B + padding | ≤1382 B |
| Nếu outer IPv6 thay IPv4 | Tùy PMTU | Outer header tăng thêm 20 B ở lớp tương ứng | Cận thấp hơn 20 B/lớp đổi family |

Các con số trong bảng đều là **cận từ giả định đơn giản**. Với nhiều lớp đặc biệt, IPsec padding, tunnel options, outer IP extension headers, chính sách fragmentation hoặc MPLS/cloud mạng bên dưới, cần đo thay vì lấy số làm cấu hình chung.

## 9. Công cụ Linux: xem MTU của cả underlay và tunnel

### 9.1. Xác định route, interface và MTU hiện tại

~~~bash
# Các interface và MTU local theo hệ điều hành
ip -br link
ip -d link show

# Một vài interface ví dụ: nếu có trong môi trường thật
ip -d link show dev eth0
ip -d link show dev wg0
ip -d link show dev vxlan0

# Xác định route cho IP thật đã được phép kiểm tra
ip -4 route
ip -4 route get 198.51.100.20
ip -6 route

# Đọc interface counters
ip -s -s link show dev eth0
~~~

**Đọc đúng scope:** MTU trên `wg0` là MTU của **inner IP packets** giao cho WireGuard; MTU trên `eth0` có thể mô tả underlay outer IP; MTU trên `vxlan0` liên quan overlay traffic. Trong container/pod, `eth0` là **veth trong network namespace**, không đồng nhất interface vật lý `eth0` của node.

Nếu `ip -d link show dev wg0` không có output vì interface không tồn tại, không tự kết luận VPN không được sử dụng: nó có thể mang tên khác, được quản lý bởi user-space client hoặc nằm trong namespace/VM khác.

### 9.2. Xem TCP path metrics

~~~bash
# Thông tin TCP sockets và TCP_INFO khi kernel/tool có hỗ trợ
ss -tin

# Giới hạn theo địa chỉ/cổng endpoint được xác định
ss -tin 'dst 203.0.113.20'

# Nếu có tracepath trên Linux, quan sát pmtu và hop nếu đường cho phép
tracepath -n 198.51.100.20
~~~

Một số phiên bản `ss -ti` hiển thị các trường như `pmtu`, `mss`, `advmss`, RTT và retransmissions theo socket. Không đồng nhất `advmss` với path MTU đã đo qua toàn VPN: chúng là các giá trị TCP/kernel ở một **điểm và thời điểm** và có thể bị ảnh hưởng bởi MSS option, route và connection state.

`tracepath` thường dùng các probe và thông báo ICMP để suy PMTU. Kết quả có thể không đầy đủ khi router chặn ICMP, tunnel/proxy/NAT làm thay đổi đường đi hoặc mạng dùng ECMP. Không suy từ dấu `no reply` rằng hop đó chính là nơi chặn MTU.

### 9.3. Xem offload để đọc capture đúng

~~~bash
# Chỉ đọc offload features của NIC/driver nếu hỗ trợ
ethtool -k eth0
~~~

GSO/TSO có thể làm một capture **trước khi segmentation** hiển thị packet lớn hơn MTU; GRO/LRO có thể ghép packet nhận thành buffer lớn. **Không coi chiều dài packet hiển thị trong pcap trên host là kích thước frame thực đã đi trên dây** khi offload đang bật. Đọc đồng thời cấu hình offload, interface counters và capture tại điểm khác. Không tự tắt offload trên production để “cho pcap nhìn đẹp”.

### 9.4. WireGuard và IPsec: kiểm tra thông tin đường tunnel

~~~bash
# Nếu dùng WireGuard và có quyền đọc; output có peer IP/metadata nhạy cảm
sudo wg show
ip -d link show dev wg0

# Các XFRM policies/states của Linux IPsec (có thể chứa metadata nhạy cảm)
sudo ip xfrm policy
sudo ip xfrm state
~~~

Output `wg show`, `ip xfrm state` và một số cấu hình IPsec có thể lộ peer endpoints, SPIs, thông số crypto và thông tin nhạy cảm. Chỉ trích MTU/outer family, tunnel path, SA mode và thuật toán ở mức cần thiết, **không** đưa keys hoặc toàn bộ state vào ticket. Một peer WireGuard online/handshake gần đây **chưa** chứng minh packet dữ liệu kích thước lớn truyền được.

## 10. Probe kích thước bằng ICMP: nhớ cộng header

### 10.1. Linux IPv4: DF ping

Trên Linux dùng `iputils ping`, cờ `-M do` yêu cầu dùng chiến lược PMTUD không phân mảnh IPv4; `-s` là kích thước **ICMP Echo payload** (không gồm IPv4 header và ICMP header). Với IPv4 header cơ bản 20 byte và ICMP Echo header 8 byte:

~~~text
IPv4 packet total size ≈ ping -s value + 28 bytes

Muốn thử gói IPv4 1500 byte:  ping -s 1472
Muốn thử gói IPv4 1492 byte:  ping -s 1464
Muốn thử gói IPv4 1420 byte:  ping -s 1392
Muốn thử gói IPv4 1380 byte:  ping -s 1352
~~~

Ví dụ **chỉ với đích thử nghiệm được phép**:

~~~bash
# Probe ngắn trên đường underlay IPv4 có path dự kiến 1500
ping -4 -M do -c 3 -W 2 -s 1472 198.51.100.20

# Probe qua inner tunnel IPv4 MTU dự kiến 1420;
# phải xác minh route thật đi qua tunnel phù hợp
ping -4 -M do -c 3 -W 2 -s 1392 203.0.113.20

# Đọc route trước khi diễn giải
ip -4 route get 203.0.113.20
~~~

**Không hiểu sai kết quả:**

1. `message too long`/`Frag needed and DF set` phát sinh **ngay tại máy phát** có thể chỉ chứng minh **local interface MTU/path cache** đã giới hạn, chưa chứng minh hop xa nào drop.
2. Ping nhỏ trả lời nhưng lớn timeout **gợi ý** size-dependent failure; cũng có thể do ICMP filter, rate limit, ICMP Echo size policy hoặc khác route.
3. Thử outer underlay IP đến **VPN gateway** và thử inner IP đến **service** là **hai đường khác nhau**. Outer address có thể bị firewall chặn Echo dù đường UDP VPN vẫn hoạt động.
4. Không gửi hàng loạt ping lớn hay dùng flood. Probe kích thước ngắn và có timestamp, chỉ khi thiết bị đích cho phép ICMP Echo.
5. Với tunnel/encapsulation thay đổi theo kích thước packet, cận lý thuyết và pass/fail có thể khác vài byte hoặc nhiều hơn; cần nhiều phép thử nhỏ có kiểm soát và giải thích padding/route.

### 10.2. IPv6: không có cờ DF tương đương IPv4

IPv6 router không phân mảnh, nên không dùng `ping -M do` như một cách suy diễn trực tiếp từ IPv4. Với Linux ping IPv6, kích thước Echo payload cộng **40 byte IPv6 header cơ bản + 8 byte ICMPv6 Echo header**:

~~~text
IPv6 packet total size cơ bản ≈ ping -s value + 48 bytes

MTU 1500 → Echo payload tối đa ví dụ 1452
MTU 1420 → Echo payload tối đa ví dụ 1372
MTU 1280 → Echo payload tối đa ví dụ 1232
~~~

~~~bash
# ICMPv6 Echo probe ngắn, chỉ tới địa chỉ được phép
ping -6 -c 3 -W 2 -s 1372 2001:db8::20
~~~

Nếu có IPv6 extension headers/tunnel khác hoặc router không phản hồi Echo, phép cộng trên không xác nhận path thực. Đặc biệt, **ICMPv6 Packet Too Big** có vai trò quan trọng cho PMTUD; phải kiểm tra thông báo đó và đường về, không chỉ các Echo replies.

### 10.3. Windows: DF ping IPv4 và MTU interface

~~~powershell
# Các IP interface và MTU do OS báo
Get-NetIPInterface |
    Sort-Object InterfaceAlias, AddressFamily |
    Format-Table InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Cách đọc bổ sung IPv4 interface theo netsh
netsh interface ipv4 show subinterfaces

# Windows ping: -f yêu cầu DF trên IPv4; -l là payload bytes
ping -4 -f -l 1472 198.51.100.20
ping -4 -f -l 1392 203.0.113.20

# Ping IPv6: không có DF toggle giống IPv4
ping -6 -l 1372 2001:db8::20
~~~

Phiên bản Windows/driver/VPN app có thể cung cấp virtual interface MTU khác nhau. Cần ghi **InterfaceAlias, NlMtu, đường route và remote IP**. `Test-NetConnection -Port 443` xác minh TCP connectivity cơ bản, **không** đo PMTU hay overhead tunnel.

## 11. Quan sát ICMP Fragmentation Needed / Packet Too Big

### 11.1. Capture hai loại thông báo quan trọng

~~~bash
# Bắt tối đa 100 packet ICMPv4/ICMPv6 trong phạm vi được phép
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 \
  '(icmp or icmp6)'

# Chỉ quan sát ICMPv4 đến/từ tunnel gateway minh họa
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 \
  'icmp and host 198.51.100.20'

# Nếu trên một interface IPv6 cụ thể
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 'icmp6'
~~~

Tìm các thông tin:

- **IPv4**: ICMP Type 3 Code 4, “fragmentation needed”, giá trị next-hop MTU khi có.
- **IPv6**: ICMPv6 Type 2 Code 0, “packet too big”, thông báo MTU.
- IP **source của ICMP** (router/hop hoặc thiết bị tạo), IP **đích của ICMP** (tunnel gateway hay client), và nội dung IP packet gốc được quote đủ để ghép flow.
- Thời điểm thông báo so với các lần TCP retransmit, UDP datagram thất bại và request timeout.

**Không nhất thiết** ICMP xuất hiện trên cùng interface với inner packet. Nếu outer flow đi từ VPN gateway tới peer, thông báo có thể quay về gateway; capture ở laptop bên trong tunnel không thấy. Nếu ICMP bị rate-limit, filter hoặc capture sai vị trí, “không thấy PTB” chỉ là **thiếu bằng chứng**, chưa phải bằng chứng không có giới hạn PMTU.

### 11.2. Capture cả inner và outer packet trong giới hạn an toàn

~~~bash
# Ví dụ quan sát inner traffic ở wg0, chỉ header và số packet nhỏ
sudo tcpdump -ni wg0 -tttt -s 160 -c 80 \
  'host 203.0.113.20 and tcp port 443'

# Quan sát outer WireGuard UDP trên interface underlay (port phổ biến 51820,
# nhưng port thực có thể khác; phải xác nhận cấu hình trước)
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'host 198.51.100.20 and udp port 51820'
~~~

Ở `wg0` bạn nhìn thấy **inner IP packet** trước/sau giải đóng gói; ở `eth0` có thể thấy **outer UDP packet** được mã hóa. Không thể ghép 1:1 mọi packet chỉ từ payload vì VPN mã hóa và có handshake/keepalive. Dùng timestamp, packet sizes, counter, SPI/flow metadata được phép và test window ngắn.

**Quyền riêng tư:** Không thu raw pcap/trace chứa payload người dùng, VPN peer metadata, secrets hoặc các luồng ngoài scope. Dùng snaplen nhỏ, bộ lọc host/port, giới hạn gói, nơi lưu được phê duyệt và ẩn địa chỉ/định danh khi báo cáo.

## 12. TCP, TLS, HTTP và gRPC: triệu chứng của MTU không giống lỗi ứng dụng

### 12.1. Tại sao TCP SYN được mà TLS handshake lại treo?

TCP SYN và SYN-ACK thường nhỏ, nhưng TLS handshake có thể chứa **certificate chain**, extension và các flight dữ liệu đủ lớn. Nếu TCP segment hoặc datagram trên đường bị đóng gói vượt PMTU mà không có phản hồi MTU phù hợp, giai đoạn handshake có thể chậm, retransmit hoặc timeout.

Tuy nhiên TLS handshake failure cũng có thể vì **CA không được tin, SNI sai, giao thức/cipher không tương thích, mTLS**. Nếu log cho thấy peer gửi TLS alert rõ ràng và certificate validation failed, hãy xử lý vấn đề TLS đó, không vội giảm MTU.

### 12.2. Tải nhỏ thành công, tải lớn treo

Một HTTP GET nhỏ hoặc `/health` 200 chỉ thử một phần đường truyền. Để phân biệt cần đo **đúng URL/host/SNI**, nguồn, HTTP version và kích thước response theo một endpoint thử nghiệm GET an toàn.

~~~bash
# Đo TCP/TLS/HTTP từ client được phép; không theo dõi raw payload
curl -sS -o /dev/null \
  --connect-timeout 4 --max-time 20 \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} firstbyte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/download-test
~~~

Giá trị `time_connect`/`time_appconnect`/`time_starttransfer` thường là **mốc tích lũy từ đầu request**, không phải thời lượng độc lập của từng pha. `http=000` cần đọc exit code và stderr để biết request chưa nhận HTTP response. Không tự tạo file thử quá lớn hoặc lặp nhiều request tới production.

### 12.3. MSS clamping giúp TCP nhưng không chữa toàn bộ VPN

Nếu sau một thay đổi MSS được phê duyệt, **TCP tải lớn** hoạt động, đó là bằng chứng rằng thay đổi packetization có liên quan; chưa chứng minh chính xác hop nào là thủ phạm nếu không có capture/PTB. Và **UDP datagram lớn/QUIC** vẫn có thể lỗi vì không dùng TCP MSS. Hãy đo theo đúng protocol của ứng dụng.

### 12.4. HTTP/2 và gRPC stream

HTTP/2 có thể multiplex nhiều stream qua một TCP connection; TCP retransmissions/PMTU vấn đề có thể ảnh hưởng nhiều RPC cùng lúc. Một gRPC stream dài bị stall không mặc định là flow-control: cần so TCP retransmissions, `pmtu/mss`, per-stream deadline/`grpc-status`, proxy timeout và metric backend. Nếu không có retransmission/ICMP, có thể bottleneck là HTTP/2 flow control, backend worker hoặc load balancer.

### 12.5. TLS record size không phải trực tiếp Ethernet MTU

TLS record chứa dữ liệu ứng dụng đã mã hóa, có overhead và được **TCP phân đoạn thành nhiều segments** phù hợp PMTU/MSS. Đừng lấy kích thước TLS record 16 KB rồi kết luận Ethernet frame phải chở 16 KB. Tương tự, một buffer HTTP vài MB không đi trên mạng trong một packet; cần nhìn tầng IP/TCP đang packetize.

## 13. UDP/QUIC và MTU: không có TCP MSS để dựa vào

UDP datagram cần vừa đường MTU hoặc phải dùng cơ chế fragmentation/reassembly phù hợp (có nhiều giới hạn). Với VPN/overlay nhiều lớp, một inner UDP payload “an toàn” ở LAN có thể tạo outer datagram quá lớn.

### 13.1. QUIC khác UDP thường ở chỗ nào?

QUIC dùng UDP nhưng có transport layer riêng với packetization, ACK, loss recovery, congestion control và các cơ chế khám phá kích thước datagram/path. Nhiều implementation sử dụng **DPLPMTUD/PMTU probing**. **Không** áp TCP MSS clamping cho QUIC rồi mong nó tự giới hạn packet.

Với QUIC phiên bản 1, client Initial packet phải được gửi trong UDP datagram được mở rộng đủ để đạt **ít nhất 1200 byte UDP payload** theo yêu cầu giao thức. Một đường tunnel hỗ trợ được ICMP/outer PMTU đủ cho 1200-byte UDP payload cơ bản là điều kiện quan trọng; ví dụ IPv6/UDP không extension cần thêm `40 + 8 = 48 byte` trên **lớp IPv6 trong cùng chặng**, chưa kể lớp VPN bên ngoài.

**Cẩn thận:** 1200 ở đây không phải “MTU IP 1200” hay “tổng Ethernet frame 1200”. Nó là yêu cầu về **kích thước UDP payload datagram** ở giao diện gửi QUIC, có thể còn chứa các QUIC packets. Điều kiện cụ thể của server/client, phiên bản QUIC và probing cần đo bằng telemetry endpoint.

### 13.2. Phân biệt lỗi QUIC với lỗi UDP firewall

| Hiện tượng | Nghi vấn cần tách |
| --- | --- |
| Không nhận bất kỳ UDP 443 datagram nào | Firewall/NAT/LB UDP 443, route, listener; chưa cần giả định MTU |
| QUIC Initial 1200-byte UDP payload không qua, datagram nhỏ tới được | PMTU/encapsulation hoặc filter theo kích thước; đo outer/inner |
| QUIC handshake thành công, truyền dữ liệu lớn chậm | Packetization/PMTU, loss recovery, congestion control, flow control, backend |
| TCP 443 tốt, QUIC UDP 443 lỗi | Hai transport có chính sách/path khác; chưa tự chứng minh MTU |
| QUIC loss events tăng, kernel UDP socket không drop | Có thể mất trên underlay/path hoặc loss inference; xem RTT/ACK/path, không gán kernel |

Đọc log/quic qlog khi tổ chức cho phép: current path, max datagram size, PMTU probes, ACK/loss, RTT, pacing và connection migration. Capture QUIC thường mã hóa phần lớn payload; không cần giải mã dữ liệu người dùng để xem **outer datagram size** ở interface.

### 13.3. Cẩn trọng với các datagram lớn do ứng dụng phát

Một ứng dụng tự phát UDP payload 1400 byte có thể vẫn tạo IP packet ~1428 byte trên IPv4, rồi WireGuard outer IPv4 thêm ~60 byte, đưa outer packet tới ~1488 byte (trước padding/option). Nếu underlay PMTU thực là 1460, packet vượt giới hạn mặc dù inner app tưởng dưới 1500. Tối ưu payload phải dựa trên path/tunnel thực, không dựa vào số 1500 của một interface khác.

## 14. Cloud, Kubernetes CNI và overlay data plane

Trong Kubernetes, một pod có thể có `eth0 MTU 1450` trong khi node có `eth0 MTU 1500` vì overlay VXLAN. Nhưng:

- **Container interface MTU** phản ánh giới hạn local do CNI đặt, không tự chứng minh đường outer IP tới node khác cũng có PMTU 1500.
- **Service ClusterIP** không nhất thiết đi vào một interface có tên giống Pod IP; dataplane có thể dùng iptables, IPVS, eBPF hoặc overlay/VTEP khác.
- **Node-to-node MTU** có thể khác pod-to-pod cùng node, nhất là khi qua VPN site-to-site, hybrid link, cloud peering hoặc nhiều overlay.
- **Cloud jumbo MTU** chỉ có hiệu lực nếu **toàn đường cụ thể** hỗ trợ; internet/VPN/LB hay virtual appliance có thể nhỏ hơn.
- Các CNI như VXLAN, Geneve, IP-in-IP hoặc encrypted overlay có overhead khác; không tự suy tất cả pod có cùng offset 50 byte.

### 14.1. Ma trận so pod-to-pod theo vị trí

| Path | Các lớp có thể gặp | Câu hỏi |
| --- | --- | --- |
| Pod A → Pod B **cùng node** | veth/bridge hoặc eBPF local routing | Có đi VXLAN/tunnel giữa node không? Không tự mặc định |
| Pod A → Pod B **khác node** | CNI encapsulation, node uplink, fabric | Node outer MTU và overlay MTU có tương thích? |
| Pod A → Service VIP → Pod B | Service translation + CNI | Backend nào được chọn? DNAT hay proxy? |
| Pod A → remote site qua VPN | CNI + routing + VPN, có thể nối tiếp hoặc lồng | Các lớp được bọc đồng thời tại hop nào? |
| Pod A → public HTTPS qua egress gateway | NAT, proxy, WAN, TLS | Đường app→proxy và proxy→server có PMTU khác nhau không? |

**Một phép thử pod-to-pod cùng node thành công không chứng minh cross-node overlay**, vì gói có thể không đi qua outer encapsulation node-to-node.

### 14.2. Lệnh quan sát Kubernetes read-only

~~~bash
# Namespace demo và pod IDs chỉ là ví dụ
kubectl get pods -n demo -o wide
kubectl get nodes -o wide
kubectl get svc -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api

# Nếu image có iproute2, xem MTU/route trong pod
kubectl exec -n demo client-abc123 -c app -- ip -br link
kubectl exec -n demo client-abc123 -c app -- ip route

# Nếu pod có ping và test được cho phép
kubectl exec -n demo client-abc123 -c app -- \
  ping -4 -M do -c 3 -W 2 -s 1392 203.0.113.20
~~~

Image tối giản không có `ip`/`ping` không chứng minh mạng lỗi. Có thể dùng telemetry của app/CNI hoặc quy trình debug pod được phê duyệt. Không cấp `privileged`/`NET_ADMIN` tùy tiện để chạy thử, và không sửa MTU hàng loạt trên CNI node vì một phép thử thất bại.

### 14.3. Geneve options và mã hóa overlay

Geneve base header là 8 byte nhưng cho phép các **options độ dài biến đổi**, nên dùng cố định VXLAN 50 byte cho Geneve là sai nếu data plane thực dùng options. Một encrypted overlay có thể thêm IPsec/WireGuard/mã hóa khác; cần xác định **outer IP family**, option lengths và thứ tự encapsulation. Nếu traffic đi qua overlay rồi còn site-to-site VPN **ở một đoạn khác**, tính PMTU theo từng đoạn, không tự cộng mọi overhead vào một packet.

## 15. VPN chuyên biệt: WireGuard, IPsec, GRE, OpenVPN

### 15.1. WireGuard

Điểm cần xem:

- MTU của interface `wg0`, đường route tới **outer peer endpoint** và **inner destination**.
- Outer IPv4 hay IPv6 và giới hạn PMTU từng hướng; UDP source/dest port và NAT.
- Dữ liệu được đóng gói có padding hay không ở các kích thước thử; có tunnel lồng nhau không.
- Peer handshake gần đây chỉ cho biết tunnel điều khiển/transport có hoạt động đến một mức, **không chứng minh inner large-packet delivery**.
- Nếu peer di chuyển từ IPv4 sang IPv6 hoặc đổi WAN, MTU hiệu dụng có thể thay đổi.

**Không** đơn giản đặt `MTU=1420` cho tất cả WireGuard rồi xem như đã giải quyết. Cần kiểm chứng outer PMTU, overhead, inner IPv4/IPv6, route và PMTUD thật.

### 15.2. IPsec ESP, NAT-T và mode

IPsec có **transport mode** và **tunnel mode** với cách thêm outer IP header khác nhau; NAT-T có thể thêm UDP encapsulation. ESP encryption/authentication algorithms, IV, padding và integrity tag làm overhead thay đổi.

~~~text
Ví dụ minh họa tunnel ESP qua outer IPv4 với AES-GCM giả định:
  Outer IPv4 header         20
  ESP SPI + Sequence         8
  Explicit IV                8
  ESP trailer tối thiểu      2
  Authentication tag        16
  ----------------------------
  Overhead cơ bản           54 byte + padding

Nếu thêm NAT-T ESP-in-UDP:
  UDP header bổ sung         8
  ----------------------------
  Overhead cơ bản           62 byte + padding
~~~

Các công thức trên **không cố định cho mọi SA**. Khi dùng AES-CBC/HMAC, AES-GCM biến thể khác, outer IPv6, IP options, TFC padding hoặc multiple encapsulations, cần đọc cipher/mode/SA thật; không suy từ danh từ “IPsec” rằng overhead luôn 62.

**DF policy** trong IPsec có thể được đặt kiểu copy/clear/set tùy sản phẩm; fragmentation có thể xảy ra trước hay sau encapsulation theo thiết kế. Vì vậy capture thấy fragments ở underlay không tự chứng minh ứng dụng phát fragmented inner IP.

### 15.3. GRE và các tùy chọn

GRE base 4 byte, outer IPv4 base 20 byte dẫn tới ví dụ 24 byte. Nhưng GRE key/sequence/checksum và IPv4 options có thể làm overhead tăng. GRE thường dùng để vận chuyển traffic qua mạng định tuyến, có thể **được bảo vệ tiếp bởi IPsec**; khi đó tính cả hai lớp theo đúng vị trí và thứ tự.

### 15.4. OpenVPN và những VPN user-space

OpenVPN trên UDP/TCP, DTLS/TLS-based VPN và các VPN client thương mại có thể có framing, mã hóa, authentication, sequence/packet IDs, TLS/DTLS records và các options biến đổi. Không suy một hằng số overhead chung từ tên “OpenVPN”. VPN qua **TCP** còn có hiệu ứng head-of-line blocking và các tương tác retransmission/latency, khác đường UDP VPN; tuy vậy MTU vẫn phải được kiểm tra ở đúng inner/outer path.

Khi không biết chính xác header/crypto overhead, đo **outer packet lengths** bằng capture được phép, đọc cấu hình phiên tunnel và đối chiếu inner length theo một probe có định danh trong lab. Không export private keys hoặc raw logs nhạy cảm chỉ để tính chênh lệch.

## 16. Bài toán chẩn đoán theo hướng: đâu là bottleneck thật?

~~~text
Ứng dụng lỗi gói lớn khi bật VPN/overlay
                   |
                   v
       Xác định client, URL/IP, port và giao thức
                   |
                   v
       Có thành công với request/datagram nhỏ không?
          | Không → DNS, route, firewall, listener,
          |          TLS/auth/proxy trước khi nghi MTU
          | Có
          v
       Lỗi có phụ thuộc kích thước packet không?
          | Chưa rõ → đo có giới hạn, so cùng đường
          | Có
          v
       Vẽ inner/outer encapsulation từng chặng
          | Vùng local: tunnel MTU thấp / local EMSGSIZE?
          | Vùng WAN: outer PMTU hop thấp / ICMP PTB?
          | Vùng overlay: VTEP/underlay jumbo mismatch?
          v
       Quan sát packet tại tunnel ingress và underlay
          | Inner không rời → local route/MTU/kernel/app
          | Outer quá MTU → encaps/PMTUD/tunnel config
          | Outer rời nhưng không tới peer → path/ACL/PTB
          | Outer tới peer, inner mất → decap/reassembly/policy
          v
       Đối chiếu TCP MSS hoặc UDP/QUIC packetization
          | TCP riêng → MSS/PMTUD
          | UDP/QUIC → datagram size, DPLPMTUD, firewall
          v
       Chọn giả thuyết có thể bác bỏ và phép thử an toàn
~~~

### 16.1. Đầu tiên phải khẳng định đúng loại lỗi

Các lỗi sau cũng có thể phụ thuộc payload size nhưng **không phải MTU**:

- HTTP `413 Payload Too Large` do proxy/app policy.
- TLS handshake alert, CA invalid hoặc mTLS certificate requirement.
- Backend file upload limit, reverse proxy buffering và request timeout.
- gRPC max receive message size hay flow-control window.
- UDP app parser reject, checksum error, kernel socket receive buffer full.
- CPU/memory/backpressure, disk/DB queue hoặc WAF block body lớn.

Nếu đã nhận **HTTP 413** rõ ràng từ reverse proxy, packet đã đi đủ xa để tầng ứng dụng quyết định; không cần vội giảm tunnel MTU. Nếu packet loss/retransmission và ICMP PTB cùng xuất hiện, đó là chứng cứ mạnh hơn cho vấn đề PMTU.

## 17. Các tình huống thực hành có lời giải

### Tình huống A — VPN WireGuard ngoài IPv6, LAN ngoài IPv4

**Bối cảnh giả định:** Laptop đi LAN trực tiếp với IP MTU 1500 thì tải file ổn. Qua WireGuard, outer peer sử dụng **IPv6**, underlay PMTU 1500; giao diện tunnel bị cấu hình inner MTU 1440. Gói lớn qua VPN bị treo.

**Bằng chứng:** `ip -d link` cho WG MTU 1440; outer packet size quan sát có thể vượt 1500 ở một số kích thước; ICMPv6 PTB tương ứng hoặc drop tại underlay; inner small probes ổn.

**Nhận định:** Với WG outer IPv6, overhead cơ bản ~80 byte trước padding; cận inner lý thuyết khoảng **1420** ở outer 1500. MTU 1440 có thể vượt budget. Cần xác minh padding/route/underlay thật, đánh giá một inner MTU phù hợp theo thay đổi được duyệt, đo lại TCP và UDP qua **đúng peer IPv6**. Không suy 1420 là giá trị bắt buộc cho mọi WireGuard.

### Tình huống B — VXLAN liên node nhưng chỉ một đường underlay PMTU nhỏ

**Bối cảnh giả định:** Pod A và Pod B trên cùng node chạy bình thường; khi B nằm ở node khác, traffic có payload lớn treo. CNI dùng VXLAN outer IPv4. Node A đi tới node B qua một đoạn underlay IP PMTU 1450.

**Bằng chứng:** Overlay pod MTU 1450 được tính dựa trên underlay 1500; trên đường A→B thực tế chỉ chịu outer IP packet 1450. Outer VXLAN tăng khoảng 50 byte so với inner IP packet; các probes gói nhỏ tốt, probes lớn vượt giới hạn hoặc ICMP Fragmentation Needed xuất hiện.

**Nhận định:** Outer PMTU 1450 chỉ cho inner IP khoảng **1400** ở VXLAN IPv4 cơ bản, không phải 1450. Cần xác minh path/routing và liệu hạ overlay MTU/routing hoặc tăng khả năng underlay là phương án phù hợp. Không sửa app payload ở tất cả pod trước khi xác định node/path gây lỗi.

### Tình huống C — IPsec NAT-T thêm overhead sau thay đổi mạng

**Bối cảnh giả định:** Site-to-site IPsec chạy được trước khi một peer chuyển qua NAT gateway. Sau thay đổi, ESP-in-UDP NAT-T được sử dụng; một số transfer lớn hoặc ứng dụng UDP bị lỗi.

**Bằng chứng:** Logs xác nhận NAT-T UDP encapsulation có mặt; outer packet size tăng so với trước; một underlay hop MTU nhỏ hơn; ICMP PTB không về được tunnel endpoint.

**Nhận định:** NAT-T có thể bổ sung UDP header **8 byte** trên ESP traffic và thay đổi packet size, nhưng overhead tổng còn phụ thuộc SA, cipher/IV/padding và mode. Cần đối chiếu ESP SA thực, MTU/DF/fragmentation policy, NAT state và ICMP path; không cố định “IPsec thêm đúng 62 byte” cho mọi phiên.

### Tình huống D — TCP nhờ MSS clamp chạy, QUIC UDP vẫn timeout

**Bối cảnh giả định:** Gateway đã áp MSS clamp trong một kế hoạch thay đổi. TCP HTTPS/HTTP2 tải lớn tốt hơn, nhưng HTTP/3 QUIC qua UDP vẫn timeout với payload lớn.

**Bằng chứng:** TCP SYN MSS thấp hơn và ít retransmit; QUIC qlog/telemetry cho thấy UDP datagrams vượt đường effective PMTU, PMTU probes thất bại; không có đủ ICMP PTB tới endpoint.

**Nhận định:** **MSS clamping không tác động tới QUIC**. Cần xem DPLPMTUD/UDP max datagram size, outer/inner MTU, QUIC path và chính sách UDP. Không kết luận tunnel đã được sửa toàn bộ vì TCP tốt.

### Tình huống E — Ping lớn timeout nhưng MTU không phải nguyên nhân

**Bối cảnh giả định:** `ping -M do -s 1472` không nhận Echo Reply từ một API public; tuy nhiên TLS/HTTP tải lớn qua TCP từ cùng client hoàn tất, không thấy retransmission bất thường.

**Bằng chứng:** Firewall phía endpoint chặn ICMP Echo hoặc giới hạn kích thước Echo, nhưng cho TCP; `tracepath`/PTB capture không chỉ ra PMTU vượt ngưỡng trong luồng ứng dụng.

**Nhận định:** **Ping thất bại không đủ để kết luận PMTU black hole**. Cần đo TCP/TLS thật, interface route, ICMP policies và size-dependent tests an toàn. Không giảm MTU chỉ để làm ping Echo qua thiết bị chặn ICMP thành công.

### Tình huống F — Outer packet đúng kích thước nhưng bị fragment sau IPsec

**Bối cảnh giả định:** IPsec tunnel không đặt DF ở outer IPv4 theo policy đang dùng và cho phép fragmentation. Một số datagram UDP lớn được bọc, outer IPv4 fragment ở underlay; chỉ một phần fragment tới peer.

**Bằng chứng:** Capture trước firewall có nhiều fragments thuộc cùng Identification; phía nhận thiếu non-initial fragments hoặc báo reassembly failures; UDP socket không nhận đủ datagram.

**Nhận định:** Lỗi nằm ở **fragment delivery/reassembly**, không chỉ TCP MSS. Cần kiểm tra fragmentation strategy, fragment ACL/NAT, PMTU signaling và packet sizing; tránh bật cho phép fragment vô hạn hay sửa security policy thiếu đánh giá.

### Tình huống G — Hai tunnel nối tiếp bị cộng overhead sai

**Bối cảnh giả định:** VPN của người dùng kết thúc tại gateway; từ gateway, traffic được route vào VXLAN tới pod. Đội kỹ thuật cộng overhead WG + VXLAN rồi giảm inner VPN MTU 110 byte so với WAN PMTU mà chưa xem topology.

**Bằng chứng:** Capture ở VPN gateway cho thấy **WG outer packet đã được decapsulate trước khi VXLAN encapsulation bắt đầu**, không có packet cùng lúc mang cả hai header trên WAN. Đoạn VPN PMTU và đoạn VXLAN PMTU có giới hạn riêng.

**Nhận định:** Phải tính **min của các segment MTUs hiệu dụng** trong trường hợp đoạn nối tiếp, không trừ tổng overhead của các tunnel vốn không lồng nhau trên cùng chặng. Việc hạ MTU quá mức làm tăng packet/s và overhead không cần thiết; cần chỉnh theo ranh giới encapsulation thật.

### Tình huống H — Docker container MTU đúng nhưng VPN phía host quá lớn

**Bối cảnh giả định:** Container app `eth0 MTU 1500` và server HTTP nhận 200 với dữ liệu nhỏ. Host gửi traffic container qua VPN/IPsec dưới WAN PMTU 1492; một số request có body lớn bị stall.

**Bằng chứng:** Docker bridge và packet inner container còn kích thước phù hợp 1500; outer encrypted packet trên WAN đôi lúc vượt PMTU; host logs có local `EMSGSIZE` hoặc PTB tương ứng.

**Nhận định:** MTU trong container không phản ánh budget outer tunnel. Cần đối chiếu route/veth/host NAT/VPN interface và xử lý PMTUD/inner MTU đúng nơi, không mở thêm TCP port hay tăng timeout ứng dụng trước.

### Tình huống I — PMTUD black hole do ICMP về sai điểm

**Bối cảnh giả định:** Router giữa hai VPN peers có MTU 1400. Outer sender tiếp tục gửi gói 1450 DF=1, router phát ICMPv4 Fragmentation Needed, nhưng firewall chặn ICMP trở về VPN gateway.

**Bằng chứng:** Capture tại router/firewall được phép thấy ICMP Type 3 Code 4 có next-hop MTU 1400, nhưng VPN gateway không nhận; sender lặp large packets, tunnel app timeout.

**Nhận định:** Có bằng chứng cho **PMTU signaling bị chặn ở chiều về**. Cần chính sách ICMP error hợp lệ, xử lý PMTU ở tunnel gateway và điều chỉnh packetization theo thiết kế; không bật toàn bộ ICMP từ Internet hay đổi mọi host MTU khi chưa xác định đúng enforcement point.

## 18. Ma trận phép thử và cách trình bày bằng chứng

Một điều tra tốt cần ít nhất **hai điểm đo**, cùng khoảng thời gian và cùng một loại traffic:

| Test | Nguồn → đích | Đường | Kích thước đo | Kết quả quan sát | Mục tiêu phân biệt |
| --- | --- | --- | --- | --- | --- |
| T1 | Laptop → VPN peer | Outer underlay | IPv4 DF Echo nhỏ/lớn, nếu endpoint cho phép | Pass/fail/PTB | PMTU underlay tới outer peer |
| T2 | Laptop → service nội bộ | Inner VPN | Inner IPv4 DF Echo nhỏ/lớn, nếu service cho phép | Pass/fail/local EMSGSIZE | Tunnel interface MTU và inner PMTU |
| T3 | Node A → Node B | CNI underlay | Outer overlay packet lengths/PTB | Reachability, ICMP | Node-to-node underlay |
| T4 | Pod A → Pod B khác node | Overlay | Inner IP size và app request | Success/fail | Overlay effective MTU |
| T5 | Client → API | HTTPS/TCP | TLS + HTTP response nhỏ/lớn | Latency, retransmit, HTTP code | Lỗi size-dependent ở TCP hay backend |
| T6 | Client → HTTP/3 endpoint | QUIC/UDP | UDP datagram/path MTU metrics | ACK/loss/probe | UDP/QUIC path khác TCP |
| T7 | Cùng client, bỏ VPN hợp lệ theo thiết kế | Direct | Cùng app request | So kết quả và routing | Có liên quan VPN path không? |

**Không bỏ qua biến phụ:** T7 có thể đổi DNS/proxy/source IP/egress route, nên một kết quả khác **chưa tự chứng minh** riêng overhead là nguyên nhân. Tương tự, T1 và T2 dùng hai đích khác nhau; một thành công không thay thế phép thử kia.

### 18.1. Ví dụ ghi chép hai phép thử IPv4 DF

~~~text
Thời điểm: 2026-12-08 11:00:00 +07:00
Nguồn: client C, route inner via wg0, outer peer IPv4
Local MTU: eth0 1500, wg0 1420
Outer path MTU: chưa xác minh bằng toàn tuyến

T1: ping -4 -M do -s 1364 inner destination → PASS
     Inner IPv4 length = 1364 + 28 = 1392

T2: ping -4 -M do -s 1392 inner destination → FAIL
     Inner IPv4 length = 1392 + 28 = 1420

Đang nghi: loss bắt đầu trong khoảng (1392, 1420] byte inner.
Chưa loại trừ: ICMP Echo policy, WG padding, route change,
               outer PMTU và một hop firewall theo kích thước.
Tiếp theo: đo nhiều điểm kích thước trong lab, thu PTB tại
           tunnel gateway và capture outer packet sizes.
~~~

Đây là dữ liệu **giả định**. “PASS 1392, FAIL 1420” không chứng minh **PMTU chính xác 1392**, chỉ cho một khoảng quan sát trong điều kiện đó và loại traffic đó. Tránh báo “MTU 1392” nếu thực tế 1392 là **tổng kích thước inner IP probe**, không phải MTU cấu hình đã được đo chính xác.

### 18.2. Phân biệt lỗi do packet size hay application size

Một HTTP body 100 KB có thể được chia thành rất nhiều TCP segments nhỏ; một body 1 KB có thể nằm trong nhiều TLS/TCP packets tùy stack. Ngược lại, một datagram UDP 1400 byte thường đi như một UDP datagram tại ứng dụng. Vì vậy việc “file 1 MB thành công, file 2 MB lỗi” không tương đương một ngưỡng MTU 1 MB/2 MB. Cần packet/segment size hoặc evidence PMTUD, không chỉ tổng kích thước file.

## 19. Các lỗi chẩn đoán phải tránh

1. **Lấy MTU Ethernet 1500 làm payload TCP/UDP 1500.** IP/transport headers đã dùng một phần budget.
2. **Trừ outer Ethernet 14/FCS 4 từ IP MTU đã đo** khi L2 link đã hỗ trợ frame; phải phân biệt tầng đo.
3. **Quên inner Ethernet 14 byte trong VXLAN/Geneve Ethernet mode.** IP-only GRE không có cấu trúc giống VXLAN Ethernet overlay.
4. **Coi WireGuard luôn có overhead đúng 60 byte.** Outer IPv6, padding và tunnel lồng thay đổi budget.
5. **Coi IPsec NAT-T luôn thêm đúng một hằng số chung.** SA mode, cipher, tag, padding và IPv6 quyết định.
6. **Cộng overhead của hai tunnel nối tiếp như tunnel lồng nhau.** Phải vẽ ranh giới decapsulation trên từng đoạn.
7. **Cho rằng VLAN 4 byte luôn làm IP MTU giảm 4.** Khả năng L2 frame size và IP MTU là hai khái niệm.
8. **Thấy ping nhỏ chạy là tuyên bố PMTU tốt.** Cần kiểm size-dependent traffic.
9. **Thấy ping lớn timeout là kết luận PMTU.** ICMP Echo policy/route có thể khác lưu lượng thật.
10. **Chặn toàn bộ ICMP vì nghĩ chỉ phục vụ ping.** PMTUD cần Fragmentation Needed/Packet Too Big hợp lệ.
11. **Giảm MSS rồi kết luận UDP/QUIC đã được sửa.** MSS chỉ điều chỉnh TCP.
12. **Nhìn TLS record lớn và gọi đó là oversized Ethernet frame.** TCP packetize record thành segments.
13. **Xem pcap thấy packet >MTU là chắc chắn jumbo trên dây.** Offloads GSO/TSO/GRO làm capture bị hiểu sai.
14. **Thử pod cùng node rồi suy ra cross-node overlay tốt.** Đường đi có thể bỏ qua CNI encapsulation.
15. **Hạ toàn bộ VM/pod MTU để chữa một path lỗi.** Có thể gây tốn băng thông/CPU và che routing/ICMP policy.
16. **Đổi MTU, MSS, firewall, VPN cipher và timeout cùng lúc.** Mất khả năng xác định biến gây thay đổi.
17. **Không xét IPv6.** Outer IPv6 header cơ bản dài hơn 20 byte so với IPv4, IPv6 router không phân mảnh.
18. **Gán mọi HTTP 413/gRPC flow-control lỗi cho MTU.** Phải chứng minh lỗi ở tầng IP/transport.

## 20. Quy trình điều tra có thể lặp lại

### Bước 1 — Chốt đúng triệu chứng

Ghi client/server, ứng dụng, URL/hostname, protocol và transport (TCP, UDP, QUIC), kích thước dữ liệu, thời gian, loại kết nối VPN và phạm vi user/site/node. Xác định **small works / large fails** có thực sự lặp lại khi cùng điều kiện hay không.

### Bước 2 — Vẽ đường inner–outer

Vẽ source app → interface virtual → tunnel ingress → underlay router(s) → tunnel egress → overlay/node/pod → service. Tại mỗi điểm, ghi **IP version, tunnel mode, MTU, NAT, encryption và point of encapsulation/decapsulation**. Chỉ cộng overhead của những lớp **đồng thời bọc cùng packet trên chặng đó**.

### Bước 3 — Thu cấu hình đọc-only

`ip -br link`, `ip -d link`, `ip route get`, tunnel peer/SA mode, underlay WAN MTU, CNI/node MTU, Linux `ss -ti` hoặc Windows `Get-NetIPInterface`. Nếu tool thiếu, ghi “không quan sát được” thay vì tự xem như MTU 1500.

### Bước 4 — Tính budget, nêu giả định

Từ **PMTU nhỏ nhất của từng underlay đoạn** (nếu đã xác minh), trừ overhead đúng với outer IP family và tunnel options. Nếu chưa biết path MTU, đừng dùng “1500” như sự thật: chỉ ghi **mô hình giả định** và thiết kế phép đo để xác minh.

### Bước 5 — Kiểm packet size có giới hạn

Nếu endpoint cho phép, chạy vài ICMP Echo IPv4 DF/IPv6 size probes, ghi payload, total IP size và route. Dùng traffic ứng dụng GET/health và GET data thử an toàn để thấy phân biệt small/large. Không dùng ping flood, port scan hay tải file khổng lồ.

### Bước 6 — Tìm PTB và điểm mất packet

Capture inner/outer theo giới hạn, tìm ICMPv4 Type 3 Code 4/ICMPv6 Type 2 Code 0, local `EMSGSIZE`, packet lớn không tới peer và fragment/reassembly errors. So timestamp ở **cả tunnel gateway và endpoint** để phân biệt local drop, underlay drop, chặn ICMP hay chính sách ứng dụng.

### Bước 7 — Đối chiếu theo transport

TCP: MSS SYN, `ss` PMTU, retransmits, TLS/HTTP results. UDP/QUIC: datagram sizes, endpoint PMTU probes, loss metrics và socket drops. Đừng dùng test TCP thành công để loại trừ UDP 443 hoặc ngược lại.

### Bước 8 — Đề xuất và xác minh

Chọn giả thuyết có thể bác bỏ: tunnel interface MTU quá cao, underlay hop thấp, VLAN/L2 frame không đủ, PMTUD ICMP bị chặn, overlay options tăng overhead, hoặc lỗi ứng dụng không liên quan. Nếu cần thay đổi, làm theo change-control, chỉ điều chỉnh **một nơi/biến**, đo lại cùng đường và có rollback. Kết luận đạt khi có bằng chứng **ở lớp nào packet quá lớn/bị loại và cơ chế phục hồi hoạt động ra sao**.

## 21. Mẫu báo cáo kỹ thuật

~~~text
Sự cố/người dùng/site/node bị ảnh hưởng: ...
Thời điểm, timezone, thao tác small/large: ...
Ứng dụng, protocol TCP/UDP/QUIC, URL và IP đích thực: ...
Source IP, DNS A/AAAA, proxy/VPN, routing: ...
Underlay local interface và L3 MTU: ...
Outer peer IP family/route và đo path MTU: ...
Tunnel type/version/mode, crypto framing, options: ...
Overhead breakdown theo từng encapsulation: ...
Inner/tunnel/overlay interface MTUs: ...
Thứ tự nesting: tunnel nào nằm trong tunnel nào? ...
Chặng nối tiếp nào có bottleneck? ...
MSS client/server, TCP pmtu/retransmit nếu có: ...
UDP/QUIC max datagram size/probe/loss nếu có: ...
Probes: payload size, tổng IP size, DF/IPv6, outcome: ...
ICMP PTB: source, type/code, next-hop MTU, quoted flow: ...
Capture ingress/underlay/egress: packet sizes/fragments/drops: ...
NIC offloads và vị trí capture: ...
Nguyên nhân được chứng minh, đối chứng app-level khác: ...
Giới hạn dữ liệu và giả thuyết chưa loại trừ: ...
Phương án thay đổi tối thiểu, owner, rollback và kiểm chứng: ...
~~~

Không đưa VPN private keys, IPsec secrets, certificate private key, API token, cookie hay pcap chứa payload người dùng vào ticket. Các thông tin về IP/peer, SA/crypto profile và topology có thể nhạy cảm; chia sẻ trong phạm vi đã phân quyền. Dữ liệu “outer MTU 1500, inner 1420” phải ghi kèm **outer IP family và tunnel type**, không đưa như quy tắc chung.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Ethernet/IP MTU 1500 có nghĩa TCP có thể gửi 1500 byte payload trong một segment không?

**Đáp án:** Không. MTU 1500 ở Ethernet phổ biến nói đến **toàn IP packet**. TCP/IPv4 với header tối thiểu có MSS cơ bản 1460; TCP/IPv6 cơ bản 1440, chưa xét các options và đường thực.

**Câu 2.** VXLAN qua IPv4 outer PMTU 1500 có inner Ethernet frame không VLAN tag. Inner IP MTU cơ bản là bao nhiêu?

**Đáp án:** `1500 − (20 outer IPv4 + 8 UDP + 8 VXLAN + 14 inner Ethernet) = 1450 byte`, chưa tính options/tag/lớp khác.

**Câu 3.** Vì sao WireGuard outer IPv6 thường có cận inner MTU thấp hơn outer IPv4 20 byte?

**Đáp án:** Header IPv6 cơ bản dài 40 byte thay vì IPv4 cơ bản 20 byte. Với phần UDP/WG cơ bản giống nhau, overhead outer IPv6 tăng 20 byte. Padding và path thực còn ảnh hưởng.

**Câu 4.** Một WAN PPPoE có effective IP PMTU 1492; WireGuard qua IPv4 có overhead cơ bản ~60. Inner IP cận lý thuyết là bao nhiêu?

**Đáp án:** `1492 − 60 = 1432 byte`, **trước padding** và trước các lớp khác; cần đo để chọn MTU an toàn.

**Câu 5.** WireGuard VPN kết thúc tại gateway, sau gateway mới bắt đầu VXLAN đến pod. Có tự lấy 1492−60−50 làm end-to-end MTU không?

**Đáp án:** Không nếu hai lớp **nối tiếp, không đồng thời bọc một packet trên cùng chặng**. Tính inner limit từng chặng rồi lấy giới hạn nhỏ nhất, ví dụ min(1432,1450)=1432 trước overhead biến đổi.

**Câu 6.** Ping IPv4 Linux `-M do -s 1392` có tổng kích thước IPv4 packet là bao nhiêu, giả sử header cơ bản?

**Đáp án:** `1392 + 8 ICMP + 20 IPv4 = 1420 byte`. Đây không phải “ping 1392-byte IP packet”.

**Câu 7.** IPv6 router có thể tự phân mảnh packet quá lớn như một số IPv4 router không?

**Đáp án:** Không. Router IPv6 không phân mảnh; khi packet vượt MTU, nó báo ICMPv6 Packet Too Big để source điều chỉnh.

**Câu 8.** ICMPv4 type/code nào thường báo packet IPv4 DF vượt hop MTU?

**Đáp án:** Type 3 Code 4, Destination Unreachable — Fragmentation Needed. Với IPv6 là ICMPv6 Type 2 Code 0.

**Câu 9.** TCP MSS clamping xử lý được UDP/QUIC datagram oversize không?

**Đáp án:** Không. MSS áp cho TCP; UDP/QUIC cần packetization/PMTUD/DPLPMTUD và tunnel MTU phù hợp.

**Câu 10.** `ss -ti` hiển thị `pmtu` cho một TCP socket. Có chứng minh tất cả VPN peers cùng PMTU không?

**Đáp án:** Không. Đó là metric trong ngữ cảnh một socket/path/kernel tại thời điểm đo; mỗi peer, chiều, route và transport có thể khác.

**Câu 11.** Vì sao pcap trên Linux đôi khi có packet length lớn hơn MTU interface mà đường mạng vẫn hoạt động?

**Đáp án:** GSO/TSO trước segmentation và GRO/LRO sau coalescing có thể làm capture thấy buffer lớn hơn frame trên dây. Cần xem offload và điểm capture.

**Câu 12.** Trình duyệt nhận HTTP 413 khi upload lớn. Có nên kết luận MTU black hole?

**Đáp án:** Không. HTTP 413 là phản hồi tầng ứng dụng/proxy về kích thước nội dung. Cần đọc chính sách HTTP/backend, không tự hạ MTU.

**Câu 13.** Một tunnel ESP NAT-T có luôn overhead đúng 62 byte không?

**Đáp án:** Không. 62 byte chỉ là ví dụ outer IPv4 với một cấu trúc ESP AES-GCM giả định, trước padding. Mode, IV, cipher/auth tag, outer family và options làm thay đổi.

**Câu 14.** Chặn toàn bộ ICMP có thể gây vấn đề gì cho VPN?

**Đáp án:** ICMP Fragmentation Needed và ICMPv6 Packet Too Big có thể không về được tunnel sender, khiến PMTUD thất bại và packet lớn bị lặp/mất. Cần cho phép thông báo hợp lệ theo policy, không mở vô hạn.

**Câu 15.** Một ping gói lớn timeout nhưng HTTP tải lớn tốt. Có khẳng định MTU quá thấp không?

**Đáp án:** Không. ICMP Echo có thể bị chặn/rate-limit; cần đối chiếu ứng dụng thật, route, PMTUD/capture và TCP retransmits.

**Câu 16.** Pod A→Pod B cùng node ổn, khác node lỗi. Điều gì cần kiểm tra?

**Đáp án:** Cross-node CNI encapsulation (VXLAN/Geneve/IP-in-IP), underlay path MTU, node MTU, options/encryption, ICMP PTB và pod MTU; cùng-node có thể không dùng outer tunnel.

**Câu 17.** Outer underlay MTU 1500 nhưng VXLAN overlay muốn giữ inner IP MTU 1500. Cần ít nhất khoảng bao nhiêu outer IP budget ở cấu hình VXLAN IPv4 cơ bản?

**Đáp án:** `1500 + 50 = 1550 byte` outer IP PMTU, chưa kể VLAN/options/lớp thêm; còn phải xác minh L2 fabric/chặng khác có chịu được packet tương ứng không.

**Câu 18.** QUIC Initial UDP datagram 1200-byte UDP payload có tương đương 1200-byte outer IP packet không?

**Đáp án:** Không. Còn UDP/IP headers và các lớp VPN/overlay; 1200 là kích thước UDP payload được QUIC yêu cầu cho client Initial datagram theo ngữ cảnh phù hợp.

**Câu 19.** Vì sao giảm tunnel MTU mà không kiểm tra đường ngược có thể chưa chữa lỗi?

**Đáp án:** PMTU có thể bất đối xứng theo chiều, đường về qua NAT/route khác, proxy có protocol/path riêng; cần kiểm tra kích thước cả hai hướng và hành vi ICMP PMTUD.

**Câu 20.** Khi tính overhead, có nên cộng Ethernet FCS 4 và VLAN 4 vào mỗi lớp tunnel dù đầu vào là L3 path MTU?

**Đáp án:** Không tự động. L3 path MTU đã là budget IP ở chặng, còn Ethernet/VLAN/FCS là L2 framing; phải xác minh frame capacity thực và tránh double-count khi link hỗ trợ L3 MTU đã nêu.

## 23. Bài thực hành tổng hợp

Trong **mạng lab đã được cấp phép**, chọn một VPN hoặc overlay có thể quan sát **inner interface** và **outer underlay interface**. Tạo một bảng gồm interface, IP family, MTU do OS báo, path MTU đã kiểm chứng, tunnel protocol/options, overhead base và kích thước inner có thể gửi không phân mảnh theo mô hình.

Thiết kế bốn phép thử an toàn: (A) inner IPv4 DF Echo nhỏ/lớn với đúng phép cộng header; (B) outer IPv4/IPv6 Echo probes tới tunnel endpoint nếu được phép; (C) HTTP GET dữ liệu thử nghiệm nhỏ/lớn và TCP `ss -ti`/retransmissions; (D) so TCP với một UDP/QUIC flow có telemetry nếu phòng lab hỗ trợ. Ghi mốc thời gian, peer, route và **kích thước tính ở lớp nào**.

Sau đó thay đổi **một giả định** trong lab, chẳng hạn outer IPv4→IPv6, underlay PMTU 1500→1492, VXLAN options tăng hoặc thêm một tunnel lồng thật sự. Tính lại inner upper bound và so với kết quả probe/capture; nếu khác, giải thích có thể vì padding, offload, ICMP bị chặn, policy hoặc topology không đúng như sơ đồ.

Kết quả đạt yêu cầu khi người học phân biệt được **overhead của từng lớp**, **path MTU nhỏ nhất**, **fragmentation/PMTUD**, **MSS của TCP so với UDP/QUIC**, và trình bày **hai giả thuyết cạnh tranh cùng một phép thử có thể bác bỏ mỗi giả thuyết**. Bản báo cáo cuối phải nêu rõ những điều đã quan sát, những điều còn chưa xác minh và phương án thay đổi tối thiểu có kiểm chứng/rollback — không cần vô hiệu hóa firewall, tạo flood traffic hoặc chỉnh MTU hàng loạt trên production.
