# Kiểm tra ICMPv6, PMTUD và chính sách firewall theo từng họ địa chỉ

Một API có cả bản ghi DNS `A` và `AAAA`. Từ cùng máy client, `curl -4` trả HTTP 200, nhưng `curl -6` kết nối được TCP/443 rồi đứng ở giai đoạn truyền TLS hoặc tải response lớn. Người vận hành thấy IPv4 đang khỏe nên định thêm một quy tắc “allow TCP/443” cho IPv6 và bỏ qua ICMPv6. Cách làm này có thể **không giải quyết được** sự cố: ở IPv6, **ICMPv6 Packet Too Big** là thành phần quan trọng của Path MTU Discovery (PMTUD), còn **Neighbor Discovery, Router Advertisement và một số thông điệp điều khiển** cần thiết để host hình thành địa chỉ/đường đi. Đồng thời, lỗi có thể chỉ nằm trên một tuyến IPv6, VPN, policy firewall, node đích, DNS hoặc tầng ứng dụng, chứ không phải cứ “IPv6 lỗi” là phải tắt IPv6.

Bài thuộc chương **IPv6 và dual-stack** của module `NETWORK_TROUBLESHOOTING`. Trọng tâm là **kiểm tra riêng IPv4 và IPv6 trên đúng nguồn–đích–đường đi**, quan sát ICMPv6/PMTUD và phân biệt chính sách firewall ở từng họ địa chỉ. Mục đích là chẩn đoán theo chuỗi bằng chứng **DNS → địa chỉ/neighbor → route → TCP/UDP → TLS → HTTP**, không thay đổi quy tắc theo phỏng đoán.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích vì sao **IPv4 hoạt động không chứng minh IPv6 hoạt động**, kể cả khi hai họ địa chỉ cùng gọi một hostname và cùng TCP/443.
- Nhận diện chức năng và type/code của ICMPv6 liên quan đến **Packet Too Big, Destination Unreachable, Time Exceeded, Neighbor Discovery, Router Advertisement, Echo** và các thông điệp điều khiển khác.
- Đối chiếu **interface MTU, PMTU chiều gửi, IPv6 packet length, TCP MSS**, overhead của VPN/overlay và kích thước probe; không đồng nhất MSS với MTU.
- Phân biệt **tắc PMTUD**, **Neighbor Discovery không hoàn tất**, **RA/default route sai**, **firewall chặn ICMPv6**, **lỗi TLS/HTTP** và packet loss thông thường.
- Dùng `ip`, `ping -6`, `tracepath`, `tcpdump`, `nft`, `curl -4/-6` cùng công cụ Windows để thu thập bằng chứng **mà không sửa trạng thái**.
- Xây dựng ma trận test/biên bản sự cố bao gồm **IPv4 so với IPv6, hai chiều lưu lượng, nhiều IP đích, client thực và các lớp firewall**.

## 2. Dual-stack là hai đường có thể độc lập, không phải một đường “có hai tên”

**Dual-stack** nghĩa là thiết bị hoặc dịch vụ có thể sử dụng cả IPv4 và IPv6. Một hostname có thể phân giải ra bản ghi `A` (IPv4) và `AAAA` (IPv6), nhưng hai kết nối có thể khác nhau ở rất nhiều thành phần:

| Thuộc tính | Nhánh IPv4 | Nhánh IPv6 |
| --- | --- | --- |
| DNS | Bản ghi `A` | Bản ghi `AAAA` |
| Địa chỉ nguồn | IPv4 private/public; có thể SNAT | IPv6 global/ULA/link-local, có chính sách chọn source riêng |
| Đường đi | Routing/NAT/firewall IPv4 | Routing/neighbor/firewall IPv6 độc lập |
| Học neighbor | ARP trên IPv4 Ethernet | ICMPv6 Neighbor Discovery (NS/NA) |
| Học default router trên host | DHCPv4/manual/khác | Thường từ ICMPv6 Router Advertisement (RA), tùy môi trường |
| Báo packet quá lớn | ICMPv4 Fragmentation Needed khi DF không cho phân mảnh | **ICMPv6 Packet Too Big** do router báo |
| Phân mảnh khi chuyển tiếp | Router IPv4 có thể phân mảnh khi DF cho phép | **Router IPv6 không phân mảnh** packet |
| Kiểm tra firewall | Rule family IPv4, state/rule tương ứng | Rule family IPv6, ICMPv6/ND/PTB và state tương ứng |
| Điểm terminate ứng dụng | VIP/node/proxy IPv4 | VIP/node/proxy IPv6 có thể khác |

Vì vậy, một lần `curl https://api.example.test` thành công chỉ chứng minh **nhánh thực sự được chọn trong lần thử đó**. Client có thể dùng chiến lược **Happy Eyeballs** để thử IPv6/IPv4 gần nhau và chọn nhánh trả lời tốt hơn; người dùng vẫn thấy API chạy nhưng nhánh IPv6 đã suy giảm. Để kiểm tra từng nhánh, cần phép đo **ép họ địa chỉ**, lưu IP remote và log.

### 2.1. Địa chỉ IPv6 và phạm vi sử dụng

- **Link-local `fe80::/10`:** dùng trên một link; cần interface/zone index trong nhiều thao tác, ví dụ `fe80::1%eth0` trên Linux. Router không định tuyến link-local ra Internet.
- **Unique Local Addresses (ULA) `fc00::/7`:** địa chỉ nội bộ IPv6; `fd00::/8` thường dùng với prefix tự tạo theo cơ chế local. Không tự suy địa chỉ ULA có đường ra Internet.
- **Global Unicast:** địa chỉ có thể được định tuyến toàn cục nếu mạng và policy cho phép. Dải `2001:db8::/32` **chỉ dùng cho tài liệu**, không phải địa chỉ Internet để thử thật.
- **Multicast `ff00::/8`:** được dùng trong nhiều cơ chế discovery/management, không giống broadcast IPv4. IPv6 **không có broadcast**.
- **Unspecified `::`:** có thể xuất hiện làm source trong Neighbor Solicitation để phát hiện địa chỉ trùng (DAD); không phải IPv6 của một peer đang hoạt động.

Việc chọn địa chỉ nguồn có thể chịu **prefix policy, source address selection, nhiều địa chỉ tạm (privacy addresses), interface và routing**. Một flow lỗi từ địa chỉ IPv6 tạm không nên được so với firewall log cho địa chỉ cố định nếu chưa ghép đúng 5-tuple và thời điểm.

### 2.2. Sơ đồ đường đi minh họa

~~~mermaid
flowchart LR
    C["Client dual-stack<br/>10.20.1.15 / 2001:db8:10::15"] --> F["Firewall/VPN<br/>rule IPv4, IPv6 riêng"]
    F --> R["Router/tunnel<br/>MTU/route theo family"]
    R --> V["VIP/API dual-stack<br/>198.51.100.20 / 2001:db8:100::20"]
    C -. "A và AAAA có thể chọn đường khác" .-> V
~~~

`198.51.100.0/24` và `2001:db8::/32` là **dải địa chỉ dành cho ví dụ**, tuyệt đối không mặc định dùng làm test server thật. Thay hostname, IP và interface bằng hệ thống thuộc quyền quản lý.

## 3. ICMPv6 không chỉ dùng để ping

Ở IPv4, người vận hành thường biết ICMP Echo Request/Reply (`ping`). Ở IPv6, **ICMPv6 là thành phần của chính cơ chế điều khiển IP**, bao gồm báo lỗi đường đi, Neighbor Discovery và một số hoạt động quản lý link. Chặn bừa toàn bộ ICMPv6 có thể làm mạng vẫn “có địa chỉ IPv6” nhưng không truyền được dữ liệu ổn định.

### 3.1. Các type ICMPv6 cần nhận diện

| ICMPv6 Type | Tên | Vai trò chẩn đoán | Điểm cần nhớ |
| ---: | --- | --- | --- |
| **1** | Destination Unreachable | Không tới đích, không có route, bị chặn theo policy, port unreachable… | Đọc **code cụ thể**; không gộp tất cả thành firewall drop |
| **2** | **Packet Too Big** | Router báo packet vượt MTU chặng chuyển tiếp; nguồn điều chỉnh PMTU | **Code 0**; thiết yếu với PMTUD IPv6 |
| **3** | Time Exceeded | Hop Limit hết hoặc thời gian xử lý fragment/reassembly quá giới hạn | Phục vụ phân tích path; traceroute không phản ánh duy nhất route TCP |
| **4** | Parameter Problem | IPv6 header/next-header/option có vấn đề theo code | Có thể liên quan extension headers, middlebox/policy |
| **128** | Echo Request | Probe `ping -6` | Ping fail không đủ chứng minh IPv6 TCP fail |
| **129** | Echo Reply | Phản hồi Echo Request | Reply có thể bị ICMP rate-limit hoặc filter |
| **133** | Router Solicitation (RS) | Host hỏi router gửi RA | Thuộc Neighbor Discovery, **phạm vi on-link** |
| **134** | Router Advertisement (RA) | Quảng bá default router, prefix và thông tin link | Liên quan SLAAC/route/MTU; cần kiểm soát nguồn RA |
| **135** | Neighbor Solicitation (NS) | Phân giải IPv6→link-layer, kiểm tra reachability/DAD | Không coi là “ping tới Internet” |
| **136** | Neighbor Advertisement (NA) | Phản hồi/đăng ký neighbor và trạng thái liên quan | Thiết yếu cho hoạt động on-link |
| **137** | Redirect | Router gợi ý next hop tốt hơn trong điều kiện phù hợp | Chỉ chấp nhận khi chính sách bảo mật/host cho phép |

Ngoài bảng còn có **MLD (Multicast Listener Discovery)**, các ICMPv6 message type dùng quản lý multicast và cơ chế khác. Không có một chính sách kiểu “chỉ allow các type trong bảng là đủ” áp dụng cho mọi mạng; cần xét **vai trò host/router, yêu cầu multicast, cơ chế link, IPv6 extension, NDP security và chính sách thiết bị**.

### 3.2. Một số code của Destination Unreachable

ICMPv6 Type 1 thường có những code hữu ích khi đọc pcap/log:

| Type:Code | Ví dụ ý nghĩa | Diễn giải phù hợp |
| --- | --- | --- |
| `1:0` | No route to destination | Route/next hop, thiết bị báo lỗi và vị trí gói |
| `1:1` | Communication administratively prohibited | Có thể liên quan policy chặn; xác minh firewall/router phát báo |
| `1:3` | Address unreachable | Đích địa chỉ/neighbor/path có vấn đề tùy môi trường |
| `1:4` | Port unreachable | Với UDP có thể là đích không lắng nghe port; chưa phải “TCP refused” |

Một ICMPv6 error do **router trung gian** phát có source IP của router; IP nguồn ICMP **không nhất thiết trùng server đích**. Quan trọng là đọc phần **quoted/embedded packet** của ICMP error để biết flow nào gây ra lỗi; không chỉ grep địa chỉ server trong IP header ngoài của ICMP.

### 3.3. ICMPv4 và ICMPv6 là hai protocol cần rule riêng

| Chức năng | IPv4 | IPv6 |
| --- | --- | --- |
| Echo Request | ICMPv4 Type 8 | ICMPv6 Type 128 |
| Echo Reply | ICMPv4 Type 0 | ICMPv6 Type 129 |
| Packet quá lớn trên đường | ICMPv4 Destination Unreachable **Type 3, Code 4** khi DF không cho fragment | **ICMPv6 Type 2, Code 0** (Packet Too Big) |
| Định danh next-hop MAC trên Ethernet | ARP (không phải ICMP) | ICMPv6 NS/NA (ND) |
| Router discovery phổ biến | DHCP/ICMP Router Discovery hoặc cấu hình khác | ICMPv6 RS/RA |
| Router trung gian phân mảnh | Có điều kiện ở IPv4 | **Không** ở IPv6 |

Mở ICMPv4 Type 3 Code 4 **không tự mở** ICMPv6 Type 2. Một ACL IPv4 cho TCP/443 cũng **không tự đại diện** cho IPv6 TCP/443, trừ khi nền tảng nói rõ cách policy áp dụng theo family.

## 4. Neighbor Discovery: lỗi không tới TCP nhưng đã mất ở link

Trên một Ethernet/VLAN IPv6, trước khi gửi packet tới next hop cùng link, host có thể cần biết địa chỉ **link-layer** tương ứng IPv6 next hop. Cơ chế **Neighbor Discovery (ND)** dùng ICMPv6 để thực hiện:

- **NS/NA:** tìm hoặc xác nhận neighbor, Neighbor Unreachability Detection (NUD).
- **RS/RA:** học router/prefix/thông tin tự cấu hình.
- **DAD:** kiểm tra địa chỉ định dùng có bị trùng; NS có thể có source `::`.
- **Redirect:** một số topology có thể sử dụng; cần policy bảo mật phù hợp.

~~~mermaid
sequenceDiagram
    participant H as Host IPv6
    participant F as Link firewall / switch / ACL
    participant R as Default router fe80::1
    H->>F: Router Solicitation (RS Type 133)
    F->>R: RS
    R-->>F: Router Advertisement (RA Type 134)
    F-->>H: RA (prefix/router info)
    H->>F: Neighbor Solicitation (NS Type 135)
    F->>R: NS cho next-hop
    R-->>F: Neighbor Advertisement (NA Type 136)
    F-->>H: NA
    Note over H: Có thể chuyển IPv6 packet tới router
~~~

**Các đặc tính quan trọng:**

1. ND/RA hợp lệ hoạt động **trên link** và thường yêu cầu **IPv6 Hop Limit = 255** khi nhận, để giảm nguy cơ gói ND giả mạo được gửi từ mạng xa. Không lấy Hop Limit của data traffic làm điều kiện giống ND.
2. RA cung cấp thông tin như default router, prefix và có thể cả tham số MTU. **Một RA hỏng hoặc bị chặn** có thể làm host không có default route IPv6 dù nó đã có link-local IPv6.
3. **DHCPv6 không phải là cơ chế phổ quát cấp default gateway như DHCPv4**; trên host IPv6 phổ biến, default router đến từ RA. Chính sách network có thể kết hợp RA và DHCPv6.
4. **Không cho phép mọi RA trên mọi port chỉ để chữa lỗi.** Rogue RA có thể đổi route/dẫn traffic sai; dùng RA Guard/ND inspection và các kiểm soát phù hợp, cho phép nguồn/router đáng tin trong phạm vi đúng.
5. **NS/NA bị chặn có thể làm gói TCP/UDP không tới next hop**, ngay cả khi firewall cấp cao đã allow TCP/443. Không dùng “ICMPv6 chỉ là ping” để đánh giá rule.

### 4.1. Dấu hiệu neighbor/RA cần xem

| Quan sát | Giả thuyết phù hợp | Phép kiểm tiếp |
| --- | --- | --- |
| Host có `fe80::` nhưng không có default route IPv6 | RA không đến/không được chấp nhận, thiếu cấu hình router | Đọc `ip -6 route`, RA trên link, policy và vai trò host |
| Neighbor của default router ở trạng thái `INCOMPLETE`/`FAILED` | Không tìm được link-layer neighbor hoặc NUD thất bại | NS đi ra? NA quay về? VLAN/ACL/RA Guard/ND inspection? |
| Ping được một host cùng link, không ra ngoài subnet | Default route, router forwarding, route upstream hoặc policy | Xem RA/default next hop và traceroute đúng family |
| Ping IPv4 tới router được, IPv6 NS không thấy reply | ARP IPv4 và ND IPv6 là **hai cơ chế khác nhau** | Capture ICMPv6 NS/NA cùng link |
| Địa chỉ IPv6 `tentative`/DAD fail | Địa chỉ chưa được dùng hợp lệ, có thể trùng hoặc ND bị tác động | Xem `ip -6 addr` và sự kiện DAD, tránh vội gán route |

**Lưu ý bảo mật:** nếu nghi bị RA spoofing hoặc ND poisoning, chỉ thu log/capture theo quy trình được phép, không thực hiện gói giả mạo RA/NA trên mạng production để “test”.

## 5. IPv6 PMTUD: tại sao ICMPv6 Packet Too Big quan trọng?

**Path MTU (PMTU)** là kích thước packet IP tối đa mà một đường đi từ nguồn cụ thể đến đích có thể mang theo điều kiện thực, **theo một chiều**. Ở IPv6, router trung gian **không được phân mảnh packet** vượt MTU hop tiếp theo. Khi không thể chuyển tiếp vì packet quá lớn, router gửi **ICMPv6 Packet Too Big, Type 2 Code 0**, nêu MTU thích hợp, để sender có thể chọn cỡ packet phù hợp.

~~~mermaid
sequenceDiagram
    participant C as Client IPv6
    participant F as Firewall phía nguồn
    participant R as Router / tunnel có MTU 1450
    participant S as Server
    C->>F: IPv6 packet tổng dài 1500
    F->>R: IPv6 packet tổng dài 1500
    Note over R: 1500 > next-hop MTU 1450
    R-->>F: ICMPv6 Packet Too Big Type 2 Code 0 MTU=1450
    F-->>C: PTB được cho qua đúng policy
    Note over C: Cập nhật PMTU, giảm kích thước packet
    C->>F: IPv6 packet phù hợp PMTU
    F->>R: IPv6 packet phù hợp PMTU
    R->>S: Forward thành công nếu route/policy khác tốt
~~~

### 5.1. PMTU black hole

Nếu firewall chặn **PTB chiều về**, sender có thể không biết bottleneck. Hành vi quan sát được tùy transport và implementation:

1. Packet **nhỏ** như SYN/SYN-ACK/ACK hoặc một request/response ngắn đi qua.
2. Sender tạo một packet chứa TCP data hoặc UDP datagram **lớn hơn PMTU** của hop tiếp theo.
3. Router không thể forward packet; router gửi PTB (hoặc có lý do không phát được).
4. PTB không tới sender vì rule/filter/route khác.
5. Sender retransmit hoặc chờ; ứng dụng biểu hiện timeout, TLS handshake treo, HTTP response lớn không về, QUIC/UDP packet mất.

**Không thể chứng minh PMTUD lỗi chỉ vì `ping -6` cỡ lớn timeout.** ICMP Echo có thể bị rate-limit, policy khác data flow, ECMP chọn đường khác, điểm capture sai hoặc server không trả Echo. Bằng chứng mạnh hơn là **packet IP có kích thước cụ thể tới bottleneck → PTB được phát → PTB không tới sender → sender tiếp tục gửi packet quá lớn**.

### 5.2. IPv6 minimum MTU và encapsulation

IPv6 có **minimum link MTU 1280 byte** trong mô hình chuẩn. Nếu một đường hầm chạy trên lớp dưới có MTU nhỏ hơn hoặc nhiều lớp encapsulation, thiết kế tunnel phải xử lý vấn đề mang packet IPv6 đúng tiêu chuẩn; **không tự hạ interface IPv6 xuống 1100 và coi là giải pháp chung**.

PMTU còn bị ràng buộc bởi **inner/outer encapsulation**. Ví dụ một VPN mang inner IPv6 trên outer IPv4; router WAN chỉ nhìn thấy **outer IPv4** và có thể gửi **ICMPv4 Fragmentation Needed** tới **tunnel ingress**. Chính tunnel ingress phải xử lý giới hạn outer path và truyền tín hiệu phù hợp về **inner IPv6 sender** (có thể cần ICMPv6 PTB hoặc cơ chế quản lý MTU/tunnel). Không được giả định router outer IPv4 tự gửi ICMPv6 PTB thẳng cho client bên trong.

### 5.3. PMTU chiều đi khác chiều về

Một kết nối client→server đi theo IPv6 path A, nhưng server→client có thể đi path B, nhất là khi có **ECMP, BGP, VPN, cloud peering hoặc proxy/LB**. `PMTU(client→server)` không nhất thiết bằng `PMTU(server→client)`.

Ví dụ:

~~~text
Client → Server: inner IPv6 qua tunnel A, PMTU = 1450
Server → Client: inner IPv6 qua tunnel B, PMTU = 1280

Client gửi POST nhỏ  → hoạt động
Server trả response lớn:
  Server phải tôn trọng PMTU 1280 của chiều server→client.
  Nếu PTB không tới server, response lớn có thể treo.

Ping từ client đến server không chứng minh download chiều ngược an toàn.
~~~

**Lưu ý:** ICMP Echo Reply cũng là một packet trên chiều ngược, nhưng đường, size, hash ECMP và cách host đáp khác TCP/QUIC; cần quan sát data flow thật để kết luận.

## 6. Tính kích thước IPv4/IPv6, TCP MSS và ICMP Echo

### 6.1. IPv6 packet size không phải TCP MSS

Với **IPv6 base header 40 byte, TCP header tối thiểu 20 byte, không có extension headers/TCP options**:

\[
\mathrm{TCP\ data\ tối\ đa} \approx \mathrm{PMTU}_{IPv6}-40-20.
\]

| PMTU của IPv6 packet | IPv6 base header | TCP header cơ bản | TCP data tối đa theo phép tính đơn giản |
| ---: | ---: | ---: | ---: |
| 1500 | 40 | 20 | **1440 B** |
| 1450 | 40 | 20 | **1390 B** |
| 1400 | 40 | 20 | **1340 B** |
| 1280 | 40 | 20 | **1220 B** |

**Chú ý phép tính:** tại PMTU 1280, dữ liệu TCP tối đa theo header 40+20 là **1220 byte**, không phải 1240. Số **1240** là `1280−40`, tức IPv6 payload còn lại **trước khi trừ TCP header**. Khi có TCP timestamp option, extension header hoặc các header khác, lượng dữ liệu TCP trong một packet còn thấp hơn.

IPv4 ở MTU 1500 thường tính `1500−20(IPv4)−20(TCP)=1460` byte TCP data khi không có options. Vì vậy, **MSS 1460 trên IPv4 và MSS 1440 trên IPv6** là những giá trị cơ bản thường gặp với link MTU 1500, nhưng MSS advertised trong TCP SYN **không phải phép đo PMTU end-to-end**.

### 6.2. ICMP Echo data khác IP packet length

| Trường hợp (không IP options/extension headers) | IP header | ICMP header | Echo data để tổng IP packet đạt MTU |
| --- | ---: | ---: | ---: |
| IPv4 MTU 1500 | 20 B | 8 B | **1472 B** |
| IPv4 MTU 1450 | 20 B | 8 B | **1422 B** |
| IPv6 MTU 1500 | 40 B | 8 B | **1452 B** |
| IPv6 MTU 1450 | 40 B | 8 B | **1402 B** |
| IPv6 MTU 1280 | 40 B | 8 B | **1232 B** |

Trên nhiều bản Linux iputils, `ping -s N` và Windows `ping -l N` đặt **Echo data size N**, không phải toàn bộ IP packet. Ví dụ `ping -6 -s 1232` thường tạo IPv6 Echo Request tổng 1280 byte khi không có extension headers. Tuy nhiên, hệ điều hành có thể xử lý fragmentation/probing khác nhau; nếu cần bảo đảm packet không bị nguồn phân mảnh, phải kiểm tra hành vi công cụ và **capture thực tế**, không chỉ đọc tham số `-s`.

### 6.3. Lớp tunnel và overhead

Giả sử dùng VXLAN trên **outer IPv4** với path MTU 1500, không có IP options, VLAN tag hay extension:

~~~text
Outer IPv4 header       20 B
Outer UDP header         8 B
VXLAN header             8 B
Inner Ethernet header   14 B
--------------------------------
Overhead trong outer IP packet = 50 B
Outer IPv4 PMTU = 1500 B
Inner IPv6 IP packet MTU lý thuyết = 1500 - 50 = 1450 B
Inner IPv6 TCP data cơ bản = 1450 - 40 - 20 = 1390 B
~~~

Đây là **một mô hình cụ thể**, không phải giá trị VXLAN/tunnel chung. Outer IPv6, IPsec, Geneve options, PPPoE, GRE, WireGuard, VLAN hardware support hay nhiều tầng encapsulation làm overhead/giới hạn thay đổi. Cần đối chiếu **đường thật**, lớp đang đo và headroom trước khi áp một MTU/MSS mới.

## 7. Firewall policy: phải kiểm tra **từng họ địa chỉ** và từng chức năng ICMPv6

Một chính sách tên “Allow HTTPS” trong UI có thể chỉ áp dụng IPv4 hoặc chỉ một security zone. Trong Linux nftables, bảng thuộc họ `ip` chỉ xử lý IPv4; `ip6` xử lý IPv6; `inet` có thể xử lý cả hai nhưng **biểu thức match và rule thực tế vẫn quyết định family nào được phép**. Các nền tảng cloud có thể tách quy tắc IPv4 và IPv6 dù chúng cùng port.

### 7.1. Bảng tối thiểu cần rà soát

| Đối tượng | IPv4 | IPv6 | Điều phải xác nhận |
| --- | --- | --- | --- |
| DNS resolution | `A` | `AAAA` | Có bản ghi đúng và không trỏ nhầm VIP/node? |
| TCP/443 NEW | IPv4 source/destination | IPv6 source/destination | Mỗi family có allow ở chiều đi chưa? |
| Reply của flow | Stateful/ACL IPv4 | Stateful/ACL IPv6 | State hoặc rule chiều về đúng, cả hai chiều đi cùng session domain? |
| Packet too big | ICMPv4 **Type 3 Code 4** | ICMPv6 **Type 2 Code 0** | Được phép quay về đúng sender/chặng? |
| Neighbor resolution | ARP policy ở L2 | ICMPv6 **NS/NA** trên link | Thiết bị/switch/local firewall có cản ND không? |
| Router discovery | Khác theo IPv4 setup | ICMPv6 **RS/RA** trên link | Default route/prefix và RA security policy đúng? |
| Other ICMP errors | Theo ICMPv4 type/code | Type 1, 3, 4 theo vai trò | Có loại nào thiết yếu bị chặn mù quáng không? |
| Multicast/ND | Cơ chế IPv4 riêng | MLD/multicast scope | Có bị ACL/switch snooping chặn chức năng cần thiết? |
| Logging/counters | Rule ID, zone, NAT tuple | Rule ID, zone, IPv6 source/dest, ICMPv6 type | Có thể ghép packet và thời gian không? |

**Không lấy một rule `ct state established,related accept` làm bằng chứng mọi ICMPv6 cần thiết đã được phép.** Một số ICMPv6 error có thể được phân loại `RELATED` nếu chứa thông tin gói gốc phù hợp, nhưng ND/RA/MLD không thể được thay thế bằng “ESTABLISHED,RELATED” ở mọi thiết bị. Cần tách **host input**, **forward** và **link-local control**:

- **PTB về endpoint nội bộ:** có thể là traffic cần **forward qua firewall** hoặc input tới host nguồn, tùy vị trí.
- **NS/NA của router/host trên link:** thường thuộc hoạt động **cục bộ trên link**, không phải gói phải forward xuyên router.
- **RS/RA:** kiểm tra interface/zone nhận, nguồn/router được phép, policy RA Guard hoặc host acceptance.
- **ICMPv6 Echo:** cho phép hay giới hạn theo chính sách quan sát; Echo fail **không kết luận** ICMPv6 PTB fail.

### 7.2. Mô hình policy chỉ để phân tích, không phải rule để triển khai

~~~text
Flow IPv4 client → server TCP/443:
  - Allow IPv4 NEW theo src/dst zone và port cụ thể.
  - Allow reply phù hợp state hoặc ACL hai chiều đúng policy.
  - Cho phép ICMPv4 Fragmentation Needed (Type 3 Code 4)
    cần thiết quay về sender, có kiểm soát và ghi log phù hợp.

Flow IPv6 client → server TCP/443:
  - Allow IPv6 NEW theo IPv6 src/dst prefix, zone và port.
  - Allow reply phù hợp state hoặc ACL chiều về tương ứng.
  - Cho phép ICMPv6 Packet Too Big (Type 2 Code 0)
    hợp lệ quay về sender cho PMTUD.
  - Cho phép ND/RA/MLD cần thiết trên đúng link/interface,
    có kiểm soát nguồn và policy chống giả mạo.

Default: Chính sách hạn chế tối thiểu theo thiết kế.
~~~

**Đây là pseudocode học thuật**, không phải bản cấu hình đầy đủ. Không có một quy tắc “allow all ICMPv6 from any source” thay cho việc xét đường đi, quoted packet, zone, protocol validity và vai trò thiết bị. Đối với ICMPv6 PTB có thể bị giả mạo, các host/thiết bị cần **kiểm tra tính hợp lệ** và giới hạn tốc độ hợp lý theo chính sách, nhưng không được chặn toàn bộ PTB làm hỏng PMTUD.

### 7.3. Stateless và stateful có khác nhau ở ICMPv6?

- **Stateless ACL:** kiểm tra packet ICMPv6 riêng, rule phải match đúng family, type/code, interface/direction và phạm vi IP; không tự biết nó là “reply được phép” của TCP connection trước.
- **Stateful firewall:** có thể đối chiếu quoted packet của một ICMPv6 error với flow đang theo dõi (ví dụ `RELATED`), nhưng nếu flow state đã mất, path bất đối xứng, ICMP quote thiếu thông tin hoặc policy chặn, PTB vẫn có thể bị drop.
- **NAT64/tunnel/proxy:** có thể biến đổi họ địa chỉ hoặc terminate connection; phải xác định nơi ICMPv4/ICMPv6 cần được xử lý/chuyển đổi, không chỉ xem client TCP port.

**Tính bảo mật và tính khả dụng phải cùng được nghiệm thu.** Sau khi sửa rule cho PMTUD, kiểm tra traffic hợp lệ hoạt động **và** các loại traffic không được phép vẫn bị chặn.

## 8. Xác định đúng IPv6 source, next hop và neighbor trên Linux

Các lệnh bên dưới là **chỉ đọc**, phù hợp trên Linux host/router có công cụ iproute2. Chạy trên **nguồn thật hoặc network namespace đúng của ứng dụng**, không tự suy từ máy quản trị:

~~~bash
# Địa chỉ IPv4/IPv6 và interface MTU đang có
ip -br address
ip -br link
ip -d link show

# Địa chỉ IPv6 (gồm scope, tentative, temporary nếu kernel thể hiện)
ip -6 address show

# Route mặc định và các tuyến IPv6
ip -6 route show
ip -6 route get 2001:db8:100::20
ip -6 rule show

# IPv6 neighbor cache; lọc đúng interface nếu biết
ip -6 neigh show
ip -6 neigh show dev eth0

# Link counters
ip -s link show dev eth0
~~~

Các địa chỉ `2001:db8:100::20` và interface `eth0` **chỉ minh họa**. Thay bằng IP/interface thật. `ip -6 route get` cho biết kernel **dự kiến** chọn source/interface/next hop cho một phép lookup trong ngữ cảnh đang chạy; nó **không chứng minh packet đã đi tới đích**, không đo PMTU tất cả hop và không cho biết route chiều về.

### 8.1. Đọc `ip -6 neigh`

| State neighbor thường thấy | Ý nghĩa khái quát | Điều cần kiểm tra |
| --- | --- | --- |
| `REACHABLE` | Neighbor đã được xác nhận gần đây | Không đồng nghĩa Internet endpoint phía xa khỏe |
| `STALE` | Entry có thông tin nhưng cần tái xác minh khi sử dụng | Không tự coi là lỗi |
| `DELAY`/`PROBE` | NUD đang chuẩn bị hoặc thực hiện thăm dò | NS/NA có qua local link và trả về không? |
| `INCOMPLETE` | Chưa phân giải được neighbor link-layer | Có NS không? ACL/L2/NA ở đâu? |
| `FAILED` | Lần phân giải/NUD đã thất bại | Kiểm tra router, VLAN, NS/NA policy, neighbor thực |

**Không có entry** không luôn là lỗi: host có thể chưa gửi packet nào cần neighbor đó, entry đã hết hạn hoặc flow đi interface khác. Trên Linux, output và thời điểm state thay đổi theo kernel; nên thu cùng capture/time window.

### 8.2. Kiểm tra default route và RA

Nếu `ip -6 route` không có default route, trong khi `ip -6 addr` có global IPv6 address:

1. Kiểm tra route có được cài qua RA, static config hoặc network manager theo thiết kế không.
2. Capture ICMPv6 RA trên đúng link hoặc xem telemetry/router RA/host acceptance policy.
3. Kiểm tra nguồn RA **được phê duyệt**, Router Lifetime, prefix/MTU information và thay đổi gần đó.
4. Không bật “accept mọi RA” trên router/firewall/prod host để thử nhanh; điều này có thể làm thay đổi đường đi và tạo rủi ro mạng.

RA không đến host cũng **không đủ** kết luận firewall đang chặn: router có thể không gửi, host không lắng nghe trên interface đó, network namespace khác, RA Guard/switch policy hoặc cấu hình static routing là thiết kế chủ đích.

## 9. Kiểm tra DNS A/AAAA và ép thử từng họ địa chỉ

### 9.1. Phân giải

~~~bash
# Xem A/AAAA từ DNS ở môi trường thử; khác ứng dụng dùng cache riêng
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA

# Resolver hệ thống của Linux (có thể chứa hành vi NSS khác dig)
getent ahosts api.internal.example.test

# Nếu có resolvectl và hệ thống dùng systemd-resolved
resolvectl query api.internal.example.test
~~~

Không chỉ lưu **hostname**: lưu địa chỉ **remote IP thực** mà lần request đã chọn. Nếu chỉ có bản ghi A nhưng không có AAAA, `curl -6` có thể báo không phân giải được địa chỉ IPv6 thay vì chứng minh firewall IPv6 chặn.

### 9.2. Tách IPv4 và IPv6 bằng curl

~~~bash
# Không dùng -k/--insecure: vẫn xác minh TLS hostname/CA
curl -4 -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

curl -6 -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

# Đo cột mốc tích lũy, remote IP và mã HTTP cho mỗi family
curl -6 -sS -o /dev/null --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.internal.example.test/health
~~~

`curl -4/-6` yêu cầu kết nối sử dụng family tương ứng; proxy, DNS caching, resolver/backend TLS và load balancing có thể vẫn ảnh hưởng đường thực tế. Ghi `curl -V`, biến môi trường proxy và IP remote khi cần. Nếu proxy gửi request thay client, `curl -6` có thể chỉ mô tả **family của kết nối tới proxy**, không phải family proxy dùng đến API.

### 9.3. Thử từng VIP bằng cách giữ hostname và SNI

Nếu có nhiều bản ghi AAAA hoặc muốn kiểm tra node cụ thể, có thể dùng `--resolve` khi phiên bản curl hỗ trợ cú pháp IPv6 với dấu ngoặc:

~~~bash
# Cú pháp ví dụ: giữ URL hostname, TLS SNI/Host; ép IP node IPv6
curl -6 -v \
  --resolve 'api.internal.example.test:443:[2001:db8:100::20]' \
  https://api.internal.example.test/health
~~~

Địa chỉ được ép là địa chỉ **tài liệu**, cần thay bằng IPv6 thực của node được phép. `--resolve` chỉ làm thay đổi cách **chính lần thử curl** chọn IP, không sửa DNS thật. Một response HTTP 200 từ node A không chứng minh node B hoặc đường IPv4/IPv6 khác đã tốt.

## 10. Probe ICMPv6 và PMTU trên Linux: dùng nhưng hiểu giới hạn

### 10.1. Ping nhỏ để kiểm tra cơ bản

~~~bash
# Probe IPv6 nhỏ, 3 gói; thay IP đích thực được phép thử
ping -6 -c 3 -W 2 2001:db8:100::20

# Nếu thử link-local: cần scope/interface đúng
ping -6 -c 3 -W 2 fe80::1%eth0
~~~

Ping IPv6 thành công cho biết Echo Request/Reply được cho đi về trong điều kiện thử. **Không** chứng minh TCP/443, TLS và HTTP được phép; cũng không chứng minh **PTB Type 2** được phép, vì Echo dùng ICMPv6 Type 128/129.

### 10.2. Thử packet size có kiểm soát

~~~bash
# IPv6 header 40 + ICMPv6 Echo 8 + data 1452 = tổng 1500 byte
ping -6 -c 3 -W 2 -s 1452 2001:db8:100::20

# IPv6 header 40 + ICMPv6 Echo 8 + data 1402 = tổng 1450 byte
ping -6 -c 3 -W 2 -s 1402 2001:db8:100::20

# IPv6 header 40 + ICMPv6 Echo 8 + data 1232 = tổng 1280 byte
ping -6 -c 3 -W 2 -s 1232 2001:db8:100::20

# Nếu tracepath/iputils đã có và được phép chạy probe
tracepath -6 -n 2001:db8:100::20
~~~

**Giới hạn của phép thử:**

- IPv6 **không có bit DF giống IPv4** và router không phân mảnh. Lệnh `ping -6 -s` có thể chịu xử lý packetization/fragmentation của **nguồn** tùy OS. Không được khẳng định `-s 1452` luôn gửi nguyên một IPv6 packet không phân mảnh nếu chưa xem capture.
- Timeout có thể do **ICMP Echo filtering hoặc rate limiting**, không riêng giới hạn size.
- Một route UDP của `tracepath` có thể được ECMP/policy chọn khác TCP/443 hoặc QUIC/UDP/443; một hop không trả ICMP không tự chứng minh packet ứng dụng bị drop.
- Kết quả chỉ phản ánh **điều kiện và đường đi đang thử**, không đại diện hai chiều ứng dụng nếu họ địa chỉ, proxy, route hoặc next hop khác.

### 10.3. So với IPv4 DF để phát hiện khác biệt

~~~bash
# Linux IPv4 DF, total IPv4 packet 1500 khi không có IP options:
# IPv4 header 20 + ICMP Echo 8 + data 1472
ping -4 -c 3 -W 2 -M do -s 1472 198.51.100.20

# Giảm tương ứng với IPv4 IP packet 1450
ping -4 -c 3 -W 2 -M do -s 1422 198.51.100.20
~~~

Ở IPv4, `-M do` yêu cầu không phân mảnh tại nguồn và thường đặt DF theo iputils. **Không sao chép máy móc tùy chọn `-M do` từ IPv4 sang IPv6 rồi coi như tương đương DF**, bởi IPv6 không có DF flag trong header.

## 11. Bắt gói ICMPv6 ở đúng phía firewall/tunnel

### 11.1. Capture chung ICMPv6 và TCP IPv6

~~~bash
# ICMPv6 cần thu cả packet từ router trung gian, không chỉ từ server IP
sudo tcpdump -i eth0 -nn -tttt -vvv -c 120 'icmp6'

# TCP/443 với IPv6 server để xem SYN/SYN-ACK và data/retransmission
sudo tcpdump -i eth0 -nn -tttt -vvv -c 200 \
  'ip6 and tcp and host 2001:db8:100::20 and port 443'

# Trong một cửa sổ ngắn, kết hợp traffic TCP đích với ICMPv6 mọi nguồn
sudo tcpdump -i eth0 -nn -tttt -vvv -c 250 \
  '(icmp6 or (ip6 and tcp and host 2001:db8:100::20 and port 443))'
~~~

`eth0` là interface giả định; trên VPN/overlay cần tìm đúng **inner/outer interface** và network namespace. Filter `host server` đơn thuần có thể **bỏ sót PTB từ router** vì source IP của ICMPv6 là router khác server. Trong ICMPv6 PTB, hãy kiểm tra **MTU báo**, **địa chỉ nguồn router**, **đích của ICMPv6** và **quoted original packet** để liên kết với TCP/UDP flow bị ảnh hưởng.

### 11.2. Ví dụ pcap có PTB

~~~text
# Dữ liệu mô phỏng đã lược format, không phải output chính xác của một phiên bản tcpdump
10:40:00.010 CLIENT 2001:db8:10::15 -> SERVER 2001:db8:100::20
             IPv6 packet tổng 1500 byte, TCP data đang truyền
10:40:00.012 ROUTER tunnel-ingress: packet vượt next-hop MTU 1450
10:40:00.013 ROUTER 2001:db8:ff::1 -> CLIENT 2001:db8:10::15
             ICMPv6 Packet Too Big (Type 2, Code 0), MTU=1450
             Quoted packet: CLIENT -> SERVER, TCP src port 52346, dst 443
10:40:00.014 FIREWALL ingress: thấy ICMPv6 PTB
10:40:00.015 FIREWALL egress client-side: không thấy PTB
10:40:01.020 CLIENT: retransmit packet TCP lớn
~~~

**Diễn giải có điều kiện:** gói 1500 gặp bottleneck MTU 1450; router đã cố gửi PTB; PTB đến firewall nhưng chưa quan sát được sau firewall. Giả thuyết **ICMPv6 bị chặn ở firewall** đáng kiểm tra. Để kết luận mạnh, cần xác nhận capture không sai interface/filter, rule/drop counter/log tăng, và sender không nhận PTB; không thể suy từ một dòng “không thấy” đơn lẻ.

### 11.3. Kiểm tra Neighbor Discovery bằng pcap

~~~text
# Dấu vết mô phỏng trên một link IPv6
Host -> ff02::2   Router Solicitation (Type 133)
Router -> ff02::1 Router Advertisement (Type 134)
Host -> solicited-node multicast Neighbor Solicitation (Type 135)
Router -> Host    Neighbor Advertisement (Type 136)
~~~

Multicast destination và payload cụ thể phụ thuộc ND exchange. Trên Linux bạn có thể dùng `tcpdump ... 'icmp6'` tại interface đang xét rồi đọc type/source/hop-limit. **Không nhầm ND link-local với PTB tới endpoint xa**: chúng xuất hiện tại các điểm xử lý và chain firewall khác nhau.

### 11.4. Offload, encapsulation và kích thước “quá MTU” trên capture

Capture trên Linux host trước NIC segmentation có thể thấy TCP/IP packet 9 KiB dù link MTU 1500 vì **GSO/TSO**. Ở chiều nhận có thể thấy packet gộp vì **GRO**. Vì thế:

- Xác định vị trí capture **trước/sau segmentation**, inner hay outer tunnel.
- So capture tại router/TAP/NIC egress được phép và counters/interface MTU.
- Dùng `ethtool -k eth0` (chỉ đọc) nếu có để biết tính năng offload.
- Không tắt TSO/GSO/GRO trên production bằng lệnh thay đổi cấu hình chỉ để “chữa số liệu”.
- TCP MSS trong SYN không cho biết chắc wire packet size của một trace capture trước offload.

## 12. Đọc firewall rule và log: không biến quan sát thành thay đổi

### Linux/nftables

~~~bash
# Chỉ đọc ruleset; có thể chứa thông tin nhạy cảm
sudo nft list ruleset

# Nếu môi trường dùng iptables/ip6tables legacy hoặc compatibility:
sudo iptables -S
sudo ip6tables -S
sudo ip6tables -nvL

# Conntrack khi thực sự dùng nf_conntrack; chỉ đọc
sudo conntrack -C
sudo conntrack -S

# Kernel logs trong cửa sổ đã xác định; ví dụ thời gian local của gateway
sudo journalctl -k --since '2026-12-08 10:30:00' \
  --until '2026-12-08 10:50:00' --no-pager
~~~

Khi đọc nftables:

| Family/khái niệm | Cách hiểu | Bẫy |
| --- | --- | --- |
| `table ip` | Chỉ IPv4 | Rule TCP/443 ở đây không tự bao gồm IPv6 |
| `table ip6` | Chỉ IPv6 | Không bao gồm IPv4 |
| `table inet` | Có thể xử lý cả IPv4 và IPv6 | Nội dung rule có thể chỉ match `ip saddr`/`ip6 saddr` hoặc một family |
| `meta l4proto icmpv6`/`icmpv6 type` (nếu có trong rule) | Match ICMPv6 và một số type tùy cú pháp/chain | Phải xem đúng hook, interface, priority, counter |
| `ct state established,related` | Sử dụng conntrack để match flow và một số error liên quan | Không thay thế toàn bộ ND/RA/MLD và không chứng minh path tốt |
| `counter drop`/`reject` | Packet match đã bị đếm/chặn theo rule | Đọc **delta** tại thời điểm lỗi, không chỉ giá trị tích lũy |

**Cú pháp trên chỉ nhằm nhận dạng khi đọc ruleset có sẵn.** Không tự thêm rule “accept all icmpv6”, flush conntrack, reset counters, thay `nft`, `ip6tables` hay tắt firewall trong quá trình tìm nguyên nhân. Một thay đổi cần quy trình phê duyệt, scope tối thiểu và rollback.

### Stateful có thể vẫn chặn PTB

Ví dụ một TCP/443 IPv6 flow đã `ESTABLISHED` trên client, nhưng firewall không thấy PTB là `RELATED` do:

- PTB quay về qua **một firewall khác** không giữ state.
- Conntrack entry bị xóa hoặc zone/VRF/namespace khác.
- Quoted packet thiếu/không khớp thông tin cần thiết, bị policy xác minh từ chối.
- Rule cho `ESTABLISHED,RELATED` không nằm ở hook/chain được packet đi qua, hoặc lớp policy khác drop.
- Firewall có session state nhưng phân loại ICMPv6/error theo logic platform khác.

Đó là lý do cần **capture ingress/egress ICMPv6** và **rule counter/log trên đúng thiết bị** thay vì chỉ xem `ss ESTAB` hoặc một rule accept trừu tượng.

## 13. Windows dual-stack: kiểm tra đúng họ địa chỉ

Trên Windows, các lệnh dưới đây chỉ đọc hoặc gửi probe nhỏ đến endpoint được phép:

~~~powershell
# IPv4/IPv6 interface và địa chỉ
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv6 |
    Select-Object InterfaceAlias, NlMtu, ConnectionState

# Routing/neighbor của IPv6
Get-NetRoute -AddressFamily IPv6 |
    Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-NetNeighbor -AddressFamily IPv6 |
    Select-Object IPAddress, LinkLayerAddress, State, InterfaceAlias

# IPv6 DNS
Resolve-DnsName -Name api.internal.example.test -Type AAAA

# TCP test theo hostname: ghi remote address/route được Windows chọn
Test-NetConnection -ComputerName api.internal.example.test -Port 443 -InformationLevel Detailed

# IPv6 Echo test, -l là số byte Echo data
ping -6 -n 3 -l 1232 2001:db8:100::20

# Traceroute IPv6; không thay bằng TCP/443 trace
tracert -6 2001:db8:100::20

# CURL Windows nếu có; kiểm tra HTTP/TLS với verify bật
curl.exe -6 -v https://api.internal.example.test/health
~~~

Windows `ping -6 -l` **không phải “IPv4 DF”** vì IPv6 header không có DF flag tương đương; output “Request timed out” cũng không xác định ngay bottleneck PMTU. Thực tế Windows có thể dùng các TLS backend khác nhau tùy `curl.exe` build; lưu `curl.exe -V` và logs nếu xác minh chứng thư khác Linux.

Nếu nghi host firewall, dùng `Get-NetFirewallProfile`, `Get-NetFirewallRule -PolicyStore ActiveStore` và các filter rule tương ứng để xác định policy thực; đừng giả định Windows local rule cho IPv4 tự áp cho IPv6 hoặc cloud firewall/edge. Khi cần pcap trên Windows, công cụ/khả năng phụ thuộc phiên bản; chọn Wireshark hoặc `pktmon` theo quy trình và quyền, ghi interface/time window và bảo vệ dữ liệu.

## 14. Ma trận xác định lớp lỗi dual-stack

| IPv4 | IPv6 | Dấu hiệu bổ sung | Hướng điều tra ưu tiên |
| --- | --- | --- | --- |
| PASS | Không có AAAA | `curl -6` không chọn được địa chỉ | DNS IPv6/thiết kế endpoint; chưa có bằng chứng firewall drop |
| PASS | Không có global IPv6/default route | `ip -6 addr/route` thiếu thông tin | RA/RS, cấu hình host, policy IPv6 hoặc route upstream |
| PASS | Không có neighbor next hop | `ip -6 neigh` INCOMPLETE/FAILED, NS không có NA | ND/ACL link/VLAN/router, không vội sửa TCP/443 |
| PASS | TCP/443 timeout ngay từ SYN | SYN không qua firewall hoặc SYN/ACK không về | Rule IPv6 NEW/reply, route, ACL và security zone |
| PASS | TCP established, dữ liệu lớn timeout | PTB Type 2 xuất hiện nhưng không tới source | PMTUD/ICMPv6 policy, overlay MTU và return path |
| PASS | TCP/TLS PASS nhưng HTTP 503/504 | Backend/route upstream khác theo IPv6 | L7 proxy/backend, packet loss data phase, không tự quy PTB |
| PASS | TLS cert hostname mismatch | Cert IPv6 edge khác IPv4 hoặc SNI sai | TLS termination/SAN/chain/CA, không sửa MTU |
| FAIL | PASS | IPv4 route/NAT/ACL vấn đề | Phân tích IPv4 riêng, không ép bỏ IPv6 khỏe |
| Cả hai FAIL | Cùng thời gian/cùng app | DNS chung, proxy chung, server/resource | Không kết luận do riêng ICMPv6 khi IPv4 cũng hỏng |
| Cả hai PASS khi tải nhẹ | IPv6 chỉ lỗi khi tải lớn | Retransmission/ICMPv6 PTB/PMTU khác | Thu packet-size, flow, đường hai chiều và baseline tải |

**Không có cột “IPv4 PASS → IPv6 firewall chắc chắn lỗi”.** Hai nhánh còn khác endpoint, DNS, route, neighbor, address policy, TLS termination, certificate và upstream backend; phải xem đến chặng nào packet thực sự đi được.

## 15. Sáu tình huống chẩn đoán thực tế

### Tình huống A — AAAA hợp lệ nhưng host không có default IPv6 route

**Triệu chứng:** `dig AAAA` trả địa chỉ IPv6 của API; client có `fe80::` và `curl -4` PASS, `curl -6` báo network unreachable. IPv6 TCP SYN không rời client.

**Bằng chứng:** `ip -6 route` không có default route cần thiết; capture link không thấy RA được host sử dụng; neighbor/default router còn chưa được xác lập.

**Kết luận tạm:** vấn đề có thể ở **RA/default route và host/network configuration**, chưa tới bước PMTUD hoặc firewall TCP/443. **Phép thử:** kiểm tra router thật có phát RA, local RA Guard/host acceptance, static route và network namespace; không tự bật quảng bá RA hoặc đổi default route sản xuất.

### Tình huống B — TCP/443 IPv6 đã bắt tay, TLS certificate flight bị treo

**Triệu chứng:** IPv4 HTTPS bình thường; IPv6 TCP kết nối thành công, request nhỏ đôi khi hoạt động, TLS handshake hoặc response lớn timeout.

**Bằng chứng:** IPv6 data packet length 1500 tới router với next-hop MTU 1450; router phát ICMPv6 PTB Type 2 MTU=1450, firewall nhận nhưng không chuyển về client. TCP lặp packet lớn.

**Kết luận tạm:** mạnh về **PMTUD IPv6 bị cản đường ICMPv6**, khác lỗi SAN/issuer của TLS. **Phép thử:** so quoted tuple, route/source, firewall counter và capture client, xác nhận sau khắc phục sender giảm packet size và TLS verify PASS.

### Tình huống C — Chỉ IPv6 neighbor resolution thất bại trên một VLAN

**Triệu chứng:** Host có global IPv6, route trỏ `fe80::1`, nhưng một số thời điểm `ip -6 neigh` báo `FAILED` cho default router; IPv4 ping gateway vẫn chạy.

**Bằng chứng:** NS Type 135 rời host nhưng NA Type 136 không về, hoặc switch/ACL chặn ND theo sai scope. Không thấy IPv6 packet đến router.

**Kết luận tạm:** vấn đề **on-link ND/L2**. **Phép thử:** capture tại host/switch/router, kiểm tra VLAN, ND inspection/port ACL/neighbor, hop limit và nguồn của ND; không khắc phục bằng cách mở TCP/443 trên edge.

### Tình huống D — IPv6 ICMPv6 PTB đúng nhưng bị tunnel outer IPv4 che khuất

**Triệu chứng:** Inner IPv6 qua VPN bị treo với packet lớn; các IP route/ACL nội bộ nhìn có vẻ đúng.

**Bằng chứng:** outer IPv4 packet của tunnel vượt MTU underlay, router outer phát **ICMPv4 Type 3 Code 4** tới tunnel ingress. Tunnel endpoint không cập nhật inner PMTU hoặc không phát cơ chế cảnh báo phù hợp tới inner source.

**Kết luận tạm:** bottleneck ở **outer path/tunnel adaptation**, không phải nhất thiết ICMPv6 bị filter ở router WAN. **Phép thử:** capture inner/outer và ICMPv4 tại tunnel ingress; đối chiếu tunnel overhead, outer DF/PMTU và inner IPv6 PTB/MTU policy.

### Tình huống E — IPv6 firewall cho TCP nhưng chặn ICMPv6 error

**Triệu chứng:** Cloud/security policy có rule IPv6 TCP/443, các kết nối SYN/SYN-ACK hoàn tất nhưng response lớn treo. Rule “deny ICMPv6 all” được thêm gần thời điểm phát lỗi.

**Bằng chứng:** ICMPv6 PTB Type 2 được thấy trên interface ingress nhưng hit deny counter trước khi tới endpoint; gói data oversized vẫn retransmit. IPv4 rule ICMPv4 Type 3 Code 4 đang được phép nên IPv4 khỏe.

**Kết luận:** bằng chứng mạnh về **policy ICMPv6 PTB thiếu**, không phải thiếu rule TCP/443. **Biện pháp:** đề xuất cho PTB hợp lệ đi đúng chiều/scope, giữ ND/RA security policy, kiểm chứng cả tải lớn và negative testing sau change.

### Tình huống F — Happy Eyeballs che IPv6 suy giảm

**Triệu chứng:** Browser gọi API rất nhanh và không báo lỗi, nhưng một dịch vụ chỉ dùng IPv6 chậm/timeout; observability tổng hợp cho thấy TCP connect ổn.

**Bằng chứng:** Browser/client hỗ trợ dual-stack dùng IPv4 fallback; `curl -4` PASS và `curl -6` FAIL. Lỗi IPv6 tập trung vào một AAAA node/region.

**Kết luận tạm:** thành công ở IPv4 **che lỗi nhánh IPv6**. **Phép thử:** ép từng family/IP node với hostname/SNI, thu remote_ip, connect/TLS/HTTP timing và pcap, sau đó phân tích IPv6 DNS/route/firewall/PTB tùy triệu chứng cụ thể.

## 16. Lab trên giấy: diễn giải log nhiều nguồn

Giả sử phòng lab có:

~~~text
Client IPv4:       10.20.1.15
Client IPv6:       2001:db8:10::15
API IPv4 (A):      198.51.100.20
API IPv6 (AAAA):   2001:db8:100::20
TCP destination:   443
Firewall F:        Có stateful policy IPv4/IPv6, đồng thời có rule ICMP riêng
Tunnel inner IPv6 PMTU: 1450 B

Thu thập (timestamp cùng UTC, được đồng bộ trong lab):
09:00:00 curl -4: TCP OK, TLS verified, HTTP 200
09:00:05 curl -6: TCP SYN/SYN-ACK/ACK hoàn tất
09:00:06 client gửi IPv6 TCP packet total length=1500
09:00:07 tunnel router phát ICMPv6 Type 2 Code 0, MTU 1450
09:00:07 F ingress: nhận PTB, quoted flow client:52346 → API:443
09:00:07 F deny counter icmpv6 type 2: tăng 1
09:00:07 F egress tới client: không thấy PTB
09:00:08 client retransmit TCP data packet lớn
09:00:15 curl -6: timeout
~~~

### Câu hỏi và đáp án

**Câu 1.** `curl -4` HTTP 200 có chứng minh IPv6 firewall cho phép TCP/443 không?

*Đáp án:* Không. IPv4/IPv6 có route/địa chỉ/policy khác nhau. Tuy nhiên trong dữ liệu lab, IPv6 SYN/SYN-ACK/ACK đã hoàn tất, nên **TCP/443 chiều handshake của flow đó** đã qua được F trong phép thử.

**Câu 2.** Gói IPv6 total length 1500 so với inner PMTU 1450 cho thấy điều gì?

*Đáp án:* Gói lớn hơn PMTU dự kiến **50 byte**. Đây là lý do hợp lý để router phát Packet Too Big; phải xác nhận gói đo đúng lớp inner/outer và không bị hiểu nhầm do offload.

**Câu 3.** ICMPv6 nào liên quan trực tiếp?

*Đáp án:* **Packet Too Big, Type 2 Code 0**, khác IPv4 ICMP Destination Unreachable Type 3 Code 4.

**Câu 4.** Dấu hiệu nào giúp định vị policy gây lỗi?

*Đáp án:* PTB tới **F ingress**, counter deny cho ICMPv6 Type 2 **tăng** và không quan sát được ở **F egress** cùng flow/time window. Cần xác minh counter/rule match và capture đúng điểm trước khi kết luận cuối cùng.

**Câu 5.** Có phải tăng MSS của TCP giúp sửa lỗi?

*Đáp án:* Không. Tăng MSS có thể làm packet lớn hơn. Nếu dùng MSS clamping theo hướng phù hợp, giá trị cần dựa PMTU và header/overhead, nhưng ưu tiên kiểm tra/khôi phục **PMTUD và tunnel MTU đúng**. MSS không áp dụng cho QUIC/UDP.

**Câu 6.** Với IPv6 PMTU 1450, TCP data tối đa theo IPv6 header 40 và TCP header 20, không có options, là bao nhiêu?

*Đáp án:* `1450−40−20 = 1390 byte`. Nếu có extension headers/TCP options thì data trong packet tương ứng nhỏ hơn.

**Câu 7.** Nếu đang thử bằng ICMPv6 Echo data `1402`, tổng IPv6 packet không có extension header dài bao nhiêu?

*Đáp án:* `40 + 8 + 1402 = 1450 byte`.

**Câu 8.** Client IPv6 không có default route nhưng `ping -6 fe80::1%eth0` thành công. Có thể HTTPS tới global IPv6 hoạt động không?

*Đáp án:* Chưa chắc; link-local router có thể reachable trong khi không có route IPv6 ra ngoài subnet. Kiểm tra RA/default route, next-hop, upstream policy.

**Câu 9.** `nft list ruleset` có `table inet` và rule `ip saddr 10.0.0.0/8 tcp dport 443 accept`. Nó có bảo đảm IPv6 TCP/443 được phép không?

*Đáp án:* Không. Rule dùng biểu thức **IPv4 source address**; phải đọc rule IPv6 tương ứng và chain/hook/priority/policy. `table inet` không tự làm tất cả rule áp cho hai family.

**Câu 10.** Vì sao không thể chỉ allow `ct state established,related` rồi chặn toàn bộ ND/RA?

*Đáp án:* ND/RA là thông điệp điều khiển on-link cần thiết cho việc tìm neighbor/router và cấu hình route; không tự thay thế bằng classification của reply TCP flow.

**Câu 11.** Outer tunnel dùng IPv4, router WAN phát ICMPv4 Frag Needed. Tại sao phía client IPv6 có thể vẫn không điều chỉnh PMTU?

*Đáp án:* ICMPv4 được gửi tới **outer tunnel endpoint**; endpoint cần xử lý outer PMTU và điều chỉnh/cho inner IPv6 sender biết giới hạn qua cơ chế phù hợp. Không có bước này, client IPv6 có thể tiếp tục gửi packet inner quá lớn.

**Câu 12.** Một `ping -6 -s 1452` timeout nhưng TCP download lớn vẫn bình thường. Có phải firewall PMTUD lỗi?

*Đáp án:* Chưa đủ. Echo có thể bị lọc/rate-limit hoặc đi route khác; còn phải so packet length của TCP thực, PTB, retransmission và rule counters.

## 17. Quy trình chẩn đoán có thể tái sử dụng

~~~mermaid
flowchart TD
    A["Ứng dụng dual-stack chậm hoặc timeout"] --> B["Ép thử IPv4 và IPv6, ghi remote IP, URL/SNI, source"]
    B --> C{"IPv6 fail ở giai đoạn nào?"}
    C -->|"Không có AAAA/source/route"| D["DNS AAAA, IPv6 address, RA/default route"]
    C -->|"Không tới next hop"| E["ND NS/NA, neighbor cache, VLAN/link ACL"]
    C -->|"TCP SYN / reply fail"| F["IPv6 ACL, state, routing hai chiều, server listener"]
    C -->|"TCP OK, data lớn fail"| G["IP packet length, PMTU, ICMPv6 PTB, tunnel"]
    C -->|"TLS/HTTP lỗi cụ thể"| H["Cert/SNI/trust, proxy/backend, packet loss"]
    D --> I["Thu capture/log đúng interface và thời gian"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Gói cuối thấy ở đâu, gói đầu mất ở đâu?"}
    J -->|"Có điểm lỗi/counter khớp"| K["Đề xuất sửa scope hẹp theo chính sách, có rollback"]
    J -->|"Chưa chắc"| L["Thử thêm hai chiều / client thật / IP khác, giữ giả thuyết cạnh tranh"]
    K --> M["Nghiệm thu IPv4 + IPv6 + flow không được phép"]
    L --> M
~~~

### Checklist 10 bước

1. **Chốt flow và giờ:** source host/pod, namespace, IP nguồn v4/v6, hostname, A/AAAA, remote IP, port, SNI, proxy/VPN, timestamp UTC và request ID.
2. **Thử riêng hai family:** `curl -4` và `curl -6` cùng endpoint/timeout, lưu exit code, connect/TLS/HTTP phase và remote IP.
3. **Kiểm tra source/route IPv6:** `ip -6 addr`, `ip -6 route get`, prefix/RA, default router, policy route, route chiều về.
4. **Kiểm tra neighbor on-link:** `ip -6 neigh`, NS/NA ở đúng VLAN/interface, RA/RS và ND security policy.
5. **Rà ACL theo family:** IPv4 `ip` vs IPv6 `ip6` vs `inet`, rule order, zone/hook, host input vs forwarding, stateful/ACL chiều reply.
6. **Tách ICMPv6 type/code:** Echo 128/129, PTB 2/0, errors 1/3/4, ND 133–137 và MLD theo vai trò; không gộp “ICMPv6 allow” chung.
7. **Đo size đúng lớp:** IPv6 packet length, MTU physical/tunnel, overhead outer/inner, TCP MSS SYN hai chiều hoặc UDP datagram length.
8. **Khoanh ICMP PTB:** router có phát PTB? Nó tới firewall ingress? Tới source? Source có giảm size không? Quoted packet có đúng flow?
9. **Giữ giả thuyết khác:** ECMP, NAT64/DNS64, proxy, socket/TCP retransmission, TLS cert, HTTP/backend, rate limit/offload/capture sai.
10. **Chỉ sửa sau khi có chứng cứ:** giải pháp có phê duyệt, phạm vi hẹp, rollback; xác nhận lại IPv4 và IPv6, gói nhỏ/lớn hai chiều, TCP/TLS/HTTP và UDP/QUIC nếu dịch vụ dùng.

## 18. Sửa chính sách an toàn và kiểm thử sau khắc phục

| Giả thuyết được chứng minh | Biện pháp có thể cân nhắc | Bắt buộc xác nhận |
| --- | --- | --- |
| Rule IPv6 TCP/443 thiếu hoặc sai zone | Sửa rule IPv6 NEW/reply đúng IP prefix/interface và least privilege | Bắt tay TCP hoàn tất, negative test và không mở rộng toàn Internet |
| ICMPv6 PTB bị drop | Cho phép PTB hợp lệ về đúng source/flow, kiểm tra stateful RELATED hoặc rule đặc thù đúng nền tảng | PTB được nhận, sender cập nhật PMTU, dữ liệu lớn hoạt động |
| NS/NA bị chặn on-link | Sửa ND/ACL/RA Guard theo thiết kế và nguồn tin cậy | Neighbor REACHABLE, route và traffic IPv6 hoạt động, chống spoofing vẫn duy trì |
| RA không được nhận | Kiểm tra router phát RA, host policy và link scope đúng | Default route/MTU/prefix được học đúng, rogue RA vẫn bị chặn |
| Tunnel inner MTU sai | Điều chỉnh tunnel/underlay MTU hoặc encapsulation theo capacity | PMTUD không bị black hole, IPv6 min MTU phù hợp, TCP/UDP hai chiều PASS |
| Asymmetric route hoặc stateful firewall khác nhau | Chỉnh route/state sync được nền tảng hỗ trợ | Reply đi đúng session domain và failover vẫn hoạt động |
| Chỉ một AAAA node lỗi | Sửa đúng node/LB/route/policy IPv6 | Kiểm tra từng node có hostname/SNI đúng; không tắt IPv6 toàn dịch vụ |
| Lỗi TLS/HTTP riêng | Khắc phục cert/CA/SNI/upstream theo logs | TLS verify bật, HTTP nghiệp vụ PASS; không sửa network rule không cần |

**Không thực hiện khi chưa được phép:** tắt IPv6 trên production, flush firewall/conntrack, allow all ICMPv6 vô điều kiện, đổi interface MTU hàng loạt, tắt TLS validation, hoặc giả mạo RA/NA để thử. Nếu cần tạo traffic test, giới hạn tần suất, mục tiêu, payload và thời gian theo quy trình tổ chức.

### Nghiệm thu phải có phép thử dương tính và âm tính

- **Dương tính:** client được phép gọi được IPv4/IPv6 TCP/443, TLS verify PASS, HTTP response đúng; IPv6 packet lớn không còn bị black hole; UDP/QUIC nếu dùng cũng được kiểm thử riêng.
- **Âm tính:** traffic không được phép vẫn bị firewall chặn; nguồn RA/NA giả hoặc các ICMPv6 ngoài scope không được chấp nhận theo chính sách bảo mật của mạng.
- **Theo tải và thời gian:** một lần `curl -6` PASS chưa đủ; so cùng workload, packet sizes, IPv4/IPv6, node/region và clock; giám sát ICMPv6 drop counters, TCP retrans, QUIC loss và ứng dụng trong cửa sổ vận hành phù hợp.

## 19. Mẫu biên bản điều tra IPv6/PMTUD

~~~text
Incident ID / mốc UTC / timezone và clock offset:
Triệu chứng: DNS / no route / TCP timeout / TLS / HTTP / QUIC:
Host/pod/namespace nguồn và địa chỉ IPv4/IPv6 thực:
Hostname và bản ghi A/AAAA; remote IPv4/IPv6 được chọn:
Port/protocol, SNI, proxy, VPN, NAT64/DNS64 (nếu có):
Route IPv4 / route IPv6, next hop, VRF, đường đi/về:
IPv6 address scope, Router Advertisement/default route/prefix:
Neighbor cache và NS/NA trên link: nơi thấy và nơi mất:
Rule IPv4, IPv6, inet, interface, direction, zone, state:
ICMPv6 type/code quan sát, rule counter trước/sau:
ICMPv4 Type 3 Code 4 nếu outer tunnel là IPv4:
Interface/tunnel MTU; inner/outer encapsulation overhead:
IPv6 packet length thực, TCP MSS hai chiều, UDP size:
ICMPv6 PTB Type 2: MTU advertised, source router, quoted tuple:
PTB tại router/FW ingress/FW egress/host sender?:
Packet retrans, sender PMTU adjustment, capture offload context:
Kết quả curl -4/-6: exit, remote IP, TLS verify và HTTP code:
Kết quả ứng dụng thật, request ID, server/backend logs:
Giả thuyết cạnh tranh / bằng chứng ủng hộ và bác bỏ:
Biện pháp có phê duyệt, ảnh hưởng/rollback:
Test positive & negative sau thay đổi, hai chiều IPv4/IPv6:
Kết luận, mức chắc chắn, theo dõi và người xác nhận:
~~~

### Ví dụ kết luận có giới hạn rõ ràng

> **Triệu chứng:** Ở site A, IPv4 HTTPS tới API hoạt động, nhưng IPv6 kết nối TCP/443 xong rồi timeout với dữ liệu lớn. Bản ghi AAAA và default IPv6 route tồn tại; neighbor đến default router bình thường.
>
> **Bằng chứng:** Tunnel ingress thấy IPv6 packet dài 1500 byte trên đường có inner PMTU 1450. Router phát ICMPv6 PTB Type 2 Code 0 báo MTU 1450 và quoted flow khớp TCP/443; firewall ingress ghi nhận PTB, counter deny ICMPv6 tăng, phía client không thấy PTB. Client tiếp tục retransmit dữ liệu lớn. Phép thử `curl -4` thành công không được dùng làm bằng chứng thay thế cho IPv6.
>
> **Kết luận tạm:** Dữ liệu phù hợp mạnh với **PMTUD IPv6 bị cản bởi chính sách ICMPv6 chiều về tại firewall được đo**. Cần xác nhận capture/time/window và rule ID trước khi chốt nguyên nhân riêng cho flow.
>
> **Phương án:** Đề xuất chỉnh policy để PTB hợp lệ tới được source, rà MTU tunnel/encapsulation và stateful return path, giữ hạn chế các type/source không cần thiết. Sau khi được phê duyệt, xác nhận IPv6 tải lớn, TLS/HTTP/QUIC nếu áp dụng, đồng thời thử âm tính và giám sát lỗi tái phát.

## 20. Ghi nhớ

**ICMPv6 không chỉ là ping.** Với dual-stack, phải kiểm tra **riêng IPv4 và IPv6**, đặc biệt những chức năng IPv6 cần thiết: **NS/NA cho neighbor, RS/RA cho router/prefix và Packet Too Big Type 2 Code 0 cho PMTUD**. IPv4 ICMP Fragmentation Needed và policy IPv4 TCP/443 **không thay thế** rule ICMPv6/IPv6. IPv6 router **không phân mảnh gói**; khi PMTU nhỏ hơn gói đang gửi, ICMPv6 PTB cần quay về sender hoặc phải có cơ chế packetization/probing phù hợp.

Quy trình cốt lõi: **chốt source/endpoint thực → ép thử `curl -4/-6` và lưu remote IP → kiểm tra IPv6 address/RA/neighbor/route → đọc policy riêng từng family → capture ICMPv6 và data tại hai phía firewall/tunnel → so packet size/PMTU và PTB quoted tuple → loại trừ offload, asymmetric route, TLS/HTTP và nguồn lỗi khác → chỉ thay đổi theo bằng chứng rồi nghiệm thu cả traffic được phép và traffic phải bị chặn**.
