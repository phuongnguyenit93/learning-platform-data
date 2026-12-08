# Đối chiếu MSS, kích thước gói và đường đi trước khi điều chỉnh MTU

Một dịch vụ HTTPS qua VPN có biểu hiện rất đặc trưng: DNS trả lời bình thường, `ping` gói nhỏ thành công, TCP bắt tay được và thậm chí một trang HTML ngắn trả 200; nhưng tải báo cáo lớn, upload hoặc TLS handshake ở một số client lại treo rồi timeout. Người vận hành định giảm MTU của mọi server từ 1500 xuống 1400. **Đó là một thay đổi quá sớm**: cùng triệu chứng có thể xuất phát từ Path MTU Discovery (PMTUD) không nhận được ICMP cần thiết, MSS quảng bá không phù hợp với lớp đường hầm, định tuyến bất đối xứng, packet loss, TCP receiver window, thiết bị middlebox hoặc ứng dụng chậm.

Bài thuộc chương **MTU và phân mảnh** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là **đối chiếu MTU của từng interface, Path MTU theo đúng chiều, MSS trong TCP SYN/SYN-ACK, độ dài IP packet thực và các lớp encapsulation**, sau đó dùng gói tin, counter và log phân biệt các khả năng. Chỉ khi có bằng chứng về giới hạn kích thước hoặc lỗi PMTUD mới xem xét điều chỉnh MTU/MSS theo quy trình thay đổi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **L2 frame size**, **interface/link MTU**, **IP packet length**, **Path MTU (PMTU)**, **TCP MSS** và **kích thước dữ liệu ứng dụng**.
- Tính kích thước điển hình IPv4, IPv6 và payload ICMP/TCP; đọc đúng MSS hai chiều trong SYN/SYN-ACK mà không suy MSS bằng một phép ping.
- Giải thích cơ chế **IPv4 fragmentation/DF**, **ICMP Destination Unreachable — Fragmentation Needed** và **ICMPv6 Packet Too Big**, cũng như hậu quả khi những thông điệp đó không quay lại nguồn.
- Xác định overhead của PPPoE, tunnel/VPN/VXLAN và ràng buộc MTU của underlay/overlay; tránh trừ overhead sai lớp.
- Dùng `ip link`, `ip route`, `ss -ti`, `ping` với DF, `tracepath`, `tcpdump`, `curl` và công cụ Windows để thu bằng chứng.
- Nhận diện bẫy từ **GSO/TSO/GRO**, NAT/proxy, ECMP, các chiều route khác nhau, TLS record lớn và packet capture tại điểm không đúng.
- Lập kế hoạch test trước/sau và lựa chọn biện pháp đúng chỗ: sửa PMTUD/ICMP policy, chỉnh tunnel MTU hoặc MSS clamping có phạm vi, thay vì hạ toàn bộ MTU theo phỏng đoán.

## 2. Ba đại lượng thường bị nhầm: MTU, PMTU và MSS

### 2.1. Link/interface MTU là giới hạn của gói lớp mạng trên một chặng

Trong cấu hình Ethernet phổ biến, **MTU 1500 byte** nghĩa là một **IP packet lớp 3** tối đa 1500 byte được mang trong phần payload của một frame Ethernet thông thường. **Không** có nghĩa tổng byte thực đi trên đường dây (gồm Ethernet header, FCS, VLAN tag, preamble, inter-frame gap) chỉ bằng 1500.

Khi gói IP đi qua nhiều link, mỗi link có thể có MTU riêng. Trên Linux, interface LAN có MTU 1500 nhưng interface VPN/tunnel có MTU 1420; một gói có độ dài IP 1500 có thể đi qua LAN, song không chắc đi qua tunnel đó mà không được xử lý thích hợp.

**MTU không phải:** kích thước toàn bộ HTTP response, độ lớn TLS record, kích thước TCP receive buffer hoặc kích thước tối đa ứng dụng được phép gửi bằng một lệnh `send()`. TCP có thể chia luồng byte ứng dụng thành nhiều segment hợp lệ.

### 2.2. Path MTU là giới hạn của đường đi theo một chiều

**Path MTU (PMTU)** là kích thước IP packet lớn nhất có thể đi từ **nguồn cụ thể** đến **đích cụ thể** trên đường đi đang được chọn mà không cần fragmentation trên đường (trong điều kiện và cơ chế đang xét). Một cách khái quát:

\[
\mathrm{PMTU}_{A\rightarrow B}
=\min(\mathrm{MTU\ của\ các\ chặng\ IP\ trên\ đường}_{A\rightarrow B})
\]

Đây là mô hình để suy nghĩ, không phải một lời hứa rằng mọi router hiển thị cùng MTU hay đường sẽ cố định. **Tuyến chiều đi và chiều về có thể khác nhau**; ECMP, VRF, VPN, load balancer, policy routing và thay đổi mạng có thể khiến `PMTU(A→B)` khác `PMTU(B→A)`.

Hơn nữa, **cấu trúc encapsulation thay đổi nơi cần đo**: inner IP packet của tunnel được đặt trong payload outer IP packet; outer path MTU giới hạn kích thước có thể mang của inner packet.

### 2.3. TCP MSS là giới hạn dữ liệu TCP của một phía nhận

**TCP Maximum Segment Size (MSS)** là số **byte dữ liệu TCP** tối đa được một endpoint quảng bá rằng nó sẵn sàng nhận trong một TCP segment, không tính TCP header hoặc IP header. MSS được quảng bá qua **TCP option trong gói SYN**. Trên bắt tay thông thường:

- MSS trong **client SYN** cho biết kích thước TCP data segment mà **client muốn nhận** từ server.
- MSS trong **server SYN/ACK** cho biết kích thước TCP data segment mà **server muốn nhận** từ client.
- Mỗi sender còn phải tôn trọng **PMTU của chiều mình gửi**, TCP options, policy/kernel và ràng buộc khác; **MSS được quảng bá không khẳng định mọi packet sau đó có đúng kích thước đó**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Route / tunnel / firewall
    participant S as Server
    Note over C: MTU local 1500
    C->>N: SYN, MSS=1460 (client quảng bá)
    N->>S: SYN, MSS=1460 (nếu không bị chỉnh)
    Note over S: Server biết giới hạn nhận của client
    S-->>N: SYN/ACK, MSS=1460 (server quảng bá)
    N-->>C: SYN/ACK, MSS=1460
    C->>N: ACK
    N->>S: ACK
    Note over C,S: Mỗi chiều phải xét MSS peer + PMTU chiều gửi
~~~

Nếu một VPN gateway giảm MSS trên gói SYN, giá trị tại server **có thể khác giá trị ở client capture**. Đó có thể là **MSS clamping có chủ đích**, nhưng cũng có thể phát sinh từ thiết bị trung gian không mong muốn. Muốn xác nhận, bắt SYN trước và sau thiết bị, ghi đúng 4-tuple và thời điểm.

## 3. Bảng phân biệt kích thước ở các lớp

| Thuật ngữ | Đơn vị/đối tượng | Ví dụ | Không được suy ra |
| --- | --- | --- | --- |
| Ethernet MTU | Byte IP packet có thể chứa trong Ethernet payload | 1500 | Không phải tổng byte frame trên dây |
| IPv4 total length | Toàn IP datagram gồm IPv4 header và payload | 1500 | Không phải TCP data length |
| IPv6 payload length | Phần sau IPv6 base header, có thể gồm extension headers | 1460 khi tổng IPv6 packet 1500, không có jumbo payload | Không cộng nhầm nó với toàn bộ IP packet |
| PMTU | Giới hạn IP packet trên đường đang đo, một chiều | 1450 trong overlay ví dụ | Không nhất thiết bằng interface MTU tại client |
| TCP MSS advertised | TCP data tối đa bên **nhận** công bố | 1460 trên IPv4/MTU1500 thường gặp | Không phải một số đo PMTU hai chiều |
| TCP segment | TCP header + TCP payload | 20 + 1460 khi không có TCP options | Không tính IPv4/IPv6 header nếu chỉ nói segment TCP |
| ICMP Echo data | Payload của Echo Request | 1472 trên IPv4 thường tạo IP packet 1500 | Không phải MSS TCP |
| TLS record / HTTP body | Dữ liệu ở lớp ứng dụng/mã hóa | 16 KiB hoặc nhiều MB | Không yêu cầu một IP packet lớn tương đương |

**Điểm rất dễ nhầm:** trên IPv4 không có options, IP packet độ dài 1500 mang TCP header 20 và TCP data tối đa 1460. Trên IPv6 không có extension header, IP packet 1500 mang IPv6 base header 40 và TCP header 20, nên TCP data thường tính là 1440. Nếu TCP packet **có TCP options**, header lớn hơn 20; sender phải điều chỉnh kích thước data để **tổng IP packet không vượt PMTU**, dù MSS advertised vẫn có thể là 1460/1440.

## 4. Công thức và ví dụ tính trước khi đo

### 4.1. IPv4 TCP cơ bản

Trong trường hợp **IPv4 header 20 byte + TCP header 20 byte, không có options**:

\[
\mathrm{IP\ packet\ length} = 20 + 20 + \mathrm{TCP\ data}
\]

\[
\mathrm{TCP\ data\ tối\ đa\ theo\ PMTU}\ 1500=1500-20-20=1460\ \mathrm{byte}.
\]

Với TCP timestamp option hoặc các TCP options khác có trên **gói dữ liệu**, TCP header có thể dài hơn 20 byte, nên lượng data cho packet có cùng PMTU phải nhỏ hơn. Nếu IP header có options, phần overhead cũng tăng.

### 4.2. IPv6 TCP cơ bản

Trong trường hợp **IPv6 base header 40 byte + TCP header 20 byte, không có extension headers/options**:

\[
\mathrm{TCP\ data\ tối\ đa\ theo\ PMTU}\ 1500=1500-40-20=1440\ \mathrm{byte}.
\]

IPv6 routers **không phân mảnh** packet quá lớn để chuyển tiếp. Nguồn cần chọn kích thước phù hợp với PMTU; packet lớn hơn hop MTU có thể gây ICMPv6 Packet Too Big. IPv6 có minimum link MTU 1280 byte theo chuẩn (trừ một số cơ chế thích ứng đặc biệt ở lớp dưới); một tunnel giảm effective MTU cần được thiết kế sao cho IPv6 vẫn vận hành đúng, không hạ interface IPv6 bừa bãi xuống dưới 1280.

### 4.3. ICMP Echo payload không phải MSS

Đối với ICMP Echo phổ biến không có IP options:

| Phép đo | IP header | ICMP Echo header | Dữ liệu Echo | Tổng IP packet |
| --- | ---: | ---: | ---: | ---: |
| IPv4 MTU 1500 | 20 | 8 | **1472** | 1500 |
| IPv4 MTU 1492 | 20 | 8 | **1464** | 1492 |
| IPv4 MTU 1450 | 20 | 8 | **1422** | 1450 |
| IPv6 MTU 1500 | 40 | 8 | **1452** | 1500 |
| IPv6 MTU 1280 | 40 | 8 | **1232** | 1280 |

Các phép tính trên là **mẫu không có extension header hoặc IP options**. `ping -s` trên nhiều Linux iputils dùng **kích thước Echo data**, không phải toàn IP packet; `ping -l` trên Windows thường cũng chỉ payload data. Dù cùng payload, cách probe và protocol có thể đi **khác ECMP/ACL** so với TCP/443 của ứng dụng, nên ping thành công chỉ bổ trợ cho điều tra PMTU.

### 4.4. Ví dụ encapsulation cụ thể: VXLAN trên IPv4

Giả sử một VXLAN L2 tunnel đơn giản chạy trên **outer IPv4 MTU 1500**, không xét VLAN tag, IP options hoặc các header bổ sung:

~~~text
Outer IPv4 header         20 B
Outer UDP header           8 B
VXLAN header               8 B
Inner Ethernet header     14 B
--------------------------------
Overhead nằm trong outer IP packet = 50 B
Outer path MTU             = 1500 B
Inner IP MTU lý thuyết    = 1500 - 50 = 1450 B
Inner IPv4 TCP MSS cơ bản = 1450 - 20 - 20 = 1410 B
Inner IPv6 TCP MSS cơ bản = 1450 - 40 - 20 = 1390 B
~~~

Đây là phép tính **cho đúng mô hình VXLAN đã nêu**, không phải overhead cố định cho mọi overlay. Nếu đường có VLAN tagging, outer IPv6, IPsec, GRE, Geneve options, authentication tag, PPPoE hoặc nhiều tunnel chồng nhau, overhead cần tính lại **tại từng lớp**. Với VLAN 802.1Q, tag tăng overhead L2, nhưng **không mặc nhiên phải trừ 4 khỏi IP MTU 1500** nếu thiết bị/link hỗ trợ frame tagged đủ lớn.

**Không cộng bừa mọi header vào MSS**: một phần overhead được tính ở outer IP, một phần ở inner Ethernet/IP/TCP và một phần chỉ thuộc frame L2. Hãy xác định rõ **MTU đang được cấu hình trên interface nào** (physical, tunnel, bridge, pod veth, overlay) rồi mới tính.

## 5. PMTUD: lỗi xảy ra khi packet đi tới link có MTU nhỏ hơn

### 5.1. IPv4 và bit Don't Fragment (DF)

Trên IPv4, router có thể phân mảnh packet nếu packet quá lớn cho hop tiếp theo **và không bị cấm phân mảnh**. Nếu packet có **DF=1** và lớn hơn MTU cần chuyển tiếp, router không thể phân mảnh nó; thông thường sẽ **drop** và gửi ICMPv4 **Destination Unreachable, Fragmentation Needed (Type 3, Code 4)** về nguồn, kèm thông tin next-hop MTU khi hỗ trợ.

~~~mermaid
sequenceDiagram
    participant C as Client gửi IPv4 packet DF
    participant R as Router / tunnel bottleneck MTU 1450
    participant S as Server
    C->>R: IPv4 packet dài 1500, DF=1
    Note over R: 1500 > 1450; không thể forward nguyên vẹn
    R-->>C: ICMPv4 Type 3 Code 4 (Fragmentation Needed)
    Note over C: PMTUD cập nhật PMTU, sender giảm kích thước
    C->>R: IPv4 packet <=1450, DF=1
    R->>S: Forward thành công (nếu route/policy phù hợp)
~~~

Thông điệp ICMP cần **quay về đúng nguồn** và được hệ điều hành/stack xử lý. Nếu firewall chặn nó, sender có thể **tiếp tục gửi packet quá lớn**, retransmit và timeout. Đây là **PMTU black hole** điển hình. Tuy nhiên, một số TCP implementation có cơ chế dò theo packet loss (PLPMTUD) có thể hồi phục mà không cần nhận ICMP; **không mặc định mọi OS/app có cùng cơ chế hay cùng mức hiệu quả**.

IPv4 fragmentation có thể tồn tại, nhưng **không nên xem đó là giải pháp mặc định**:

- Các fragment cần được reassemble tại đích; mất một fragment có thể làm mất toàn bộ datagram.
- Fragment không đầu tiên không chứa TCP/UDP port theo cách đơn giản, gây khó cho một số ACL/NAT/middlebox.
- Các thiết bị có thể lọc/drop fragment hoặc giới hạn reassembly; đường đi fragmentation không ổn định.
- TCP hiện đại thường cố tránh fragmentation giữa đường bằng PMTUD và quản lý kích thước segment.

### 5.2. IPv6 và ICMPv6 Packet Too Big

Router IPv6 **không thực hiện fragmentation**. Nếu packet lớn hơn MTU hop ra, router phải bỏ packet và báo **ICMPv6 Packet Too Big (Type 2, Code 0)** về nguồn khi phù hợp quy tắc chuẩn và chính sách. Nguồn có thể điều chỉnh PMTU và gửi packet nhỏ hơn; fragmentation IPv6 nếu cần được thực hiện **tại nguồn**, không phải do router trung gian.

Vì vậy một ACL “chặn hết ICMPv6 để an toàn” có thể phá PMTUD và nhiều cơ chế IPv6 thiết yếu. Cần thiết kế lọc ICMPv6 đúng type/code, nguồn hợp lệ và chính sách bảo mật, thay vì mở tất cả hoặc chặn tất cả.

### 5.3. PLPMTUD và phương án khi ICMP không về

**Packetization Layer PMTUD (PLPMTUD)** là nhóm cơ chế dò kích thước packet ở tầng có thông tin xác nhận phù hợp, ví dụ TCP dùng ACK/loss để suy ngưỡng gửi; **Datagram PLPMTUD (DPLPMTUD)** là một biến thể cho các giao thức datagram, có thể phù hợp một số implementation của QUIC/UDP.

Trong thực tế:

- TCP có thể retransmit segment và điều chỉnh kích thước nếu implementation hỗ trợ MTU probing; không đồng nghĩa nó luôn khắc phục được mọi black hole.
- UDP application cần có cách quan sát response/ack ở tầng ứng dụng nếu muốn tự tìm kích thước an toàn; **UDP không cung cấp ACK mặc định**.
- QUIC có thể dùng cơ chế dò đường/kích thước datagram tùy implementation; cần đọc log giao thức chứ không suy từ TCP MSS.

**Điểm chẩn đoán:** sự tồn tại của các cơ chế probing không thay thế việc kiểm tra **ICMP PTB có bị chặn không**, packet cụ thể bị bỏ ở đâu và MTU thực của đoạn hầm.

## 6. MSS trong SYN/SYN-ACK: đọc cả hai chiều

TCP MSS là một thuộc tính được **advertise bởi đầu nhận**, có thể bị chỉnh trên đường bởi chính sách. Xem kịch bản:

| Nơi bắt gói | SYN Client → Server | SYN/ACK Server → Client | Cách đọc |
| --- | --- | --- | --- |
| NIC client | `MSS 1460` | `MSS 1460` | Client và server đang quảng bá khả năng nhận dựa trên cấu hình tương ứng |
| Trước VPN gateway | `MSS 1460` | `MSS 1460` | Có thể chưa áp chính sách clamp |
| Sau VPN gateway (đi tới server) | **`MSS 1400`** | — | Gateway có thể đã sửa option MSS trong SYN |
| Sau VPN gateway (đi về client) | — | **`MSS 1400`** nếu có clamp chiều về | Cần kiểm tra riêng, đừng tự giả định |

Các giá trị trên là **ví dụ minh họa**, không phải khuyến nghị clamp mọi đường về 1400. Nếu MSS bị sửa ở một hướng, nó tác động đến **lượng TCP payload tối đa phía đối diện gửi về endpoint đã quảng bá MSS đó**. Đọc MSS chỉ từ client SYN sẽ **không biết** giới hạn dữ liệu client gửi tới server do server quảng bá.

~~~text
Client SYN, MSS=1460:
    Client nói: "Đừng gửi cho tôi TCP data segment >1460 B".

Server SYN/ACK, MSS=1360:
    Server nói: "Đừng gửi cho tôi TCP data segment >1360 B".

Khi client gửi data:
    Client phải tôn trọng MSS 1360 của server,
    và PMTU chiều client→server cùng các header/options.

Khi server gửi data:
    Server phải tôn trọng MSS 1460 của client,
    và PMTU chiều server→client cùng các header/options.
~~~

**Không đồng nhất `MSS 1460` với “đường đi có PMTU 1500”.** Một server có thể quảng bá MSS 1460 do interface local MTU 1500, trong khi một tunnel giữa đường chỉ mang được inner packet 1450. Cũng có thể TCP data segment thực nhỏ hơn MSS do send buffer, congestion window, TLS record chunking, application write hoặc cơ chế bảo vệ PMTU.

### Khi nào MSS clamping có ích, khi nào không?

Trong các môi trường có tunnel overhead và PMTUD bị hạn chế, gateway có thể được cấu hình **giảm MSS trong SYN/SYN-ACK** để hạn chế TCP sender tạo segment quá lớn, với điều kiện:

1. Đã đo được đường, encapsulation overhead và **PMTU theo chiều**.
2. Giá trị clamp được tính cho **đúng outer/inner path**, IPv4/IPv6 và options/overhead liên quan.
3. Gateway thật sự thấy packet SYN và chính sách áp vào **đúng flow, đúng hướng**.
4. Đã kiểm tra phương án tốt hơn: chỉnh tunnel/underlay MTU và cho phép **ICMP Frag Needed/PTB** cần thiết.
5. Đã tính các giao thức **không dùng TCP MSS** như UDP, QUIC, ESP, ICMP. Clamp MSS **không sửa** lỗi của toàn bộ giao thức.

Đừng áp `MSS=1200` cho tất cả mạng chỉ vì một flow lỗi. Giảm MSS quá thấp có thể tăng số packet/overhead, làm throughput giảm, và che một thiết kế tunnel/PMTU sai gốc.

## 7. Đặt thứ tự điều tra: xác định packet thực và con đường của nó

Trước khi đo kích thước, ghi **đúng nguồn, đúng đích và đúng route**. Ví dụ:

- Client ứng dụng ở `10.30.1.20:52346` gọi `https://api.internal.example.test/`.
- DNS chọn VIP `10.60.20.15:443`.
- Traffic đi qua VPN gateway và overlay, nhưng laptop quản trị không dùng cùng VPN/VRF.
- Một reverse proxy có thể terminate TLS/TCP rồi mở kết nối khác tới backend.

### Sơ đồ đường và điểm đo

~~~mermaid
flowchart LR
    C["A Client app/pod<br/>10.30.1.20"] --> P["B LAN / firewall<br/>inner IP packet"]
    P --> T["C Tunnel ingress<br/>encapsulation"]
    T --> U["D Underlay / WAN<br/>outer IP MTU"]
    U --> E["E Tunnel egress<br/>decapsulation"]
    E --> S["F Server / LB<br/>10.60.20.15:443"]
    S -. "Đường về có thể khác" .-> C
~~~

Các câu hỏi cần trả lời **trước** khi đổi MTU:

1. **Flow thật** thuộc IPv4 hay IPv6? Nguồn ở container/network namespace hay host? Proxy có làm thay endpoint không?
2. **Interface MTU** ở A/C/D/E/F là bao nhiêu và thiết bị có tunnel nào?
3. **MSS advertised** trong SYN và SYN/ACK tại các điểm đo có thay đổi không?
4. **IP total length** của packet lỗi tại từng điểm là bao nhiêu? Đó là inner hay outer packet?
5. **DF/ICMP PTB** có xuất hiện? Thông báo phản hồi đến đúng source chưa?
6. **Đường đi và đường về** có cùng router/tunnel không? Có ECMP/path change hoặc policy MTU riêng không?
7. **Triệu chứng thuộc tầng nào?** TCP không hoàn tất, TCP established nhưng TLS treo, HTTP chậm, hay UDP/QUIC bị drop?

**Một phép ping từ laptop vào VIP không thay thế probe từ pod thực.** Nếu source IP, VRF, DNS/IP family, tunnel hay proxy khác, PMTU và policy cũng có thể khác.

## 8. Đọc MTU, route, TCP state trên Linux — không thay cấu hình

Các lệnh sau phù hợp với hệ thống Linux có `iproute2`, `iputils` và quyền xem tương ứng. Ưu tiên **chỉ đọc**:

~~~bash
# Xem MTU của tất cả interfaces đang hiện diện
ip -br link

# Thông tin chi tiết về tunnel/VLAN/bridge nếu kernel có
ip -d link show

# Xác định source IP, output device và next hop cho IP đích
ip -4 route get 10.60.20.15
ip -6 route get 2001:db8::15

# Đọc thông tin TCP socket, có thể có pmtu/mss/rtt/retrans khi kernel hỗ trợ
ss -tinp

# Trạng thái link và counters để phát hiện drop/error trên NIC
ip -s link show dev eth0
~~~

**Cần phân biệt các trường đầu ra:**

| Công cụ | Cung cấp gì | Giới hạn |
| --- | --- | --- |
| `ip link` | MTU **đang cấu hình** trên interface | Không tự đo end-to-end PMTU |
| `ip -d link` | Thông tin loại tunnel/overlay và MTU local khi có | Có thể chưa có overhead của underlay/thiết bị mạng ngoài |
| `ip route get` | Route kernel chọn cho **một đích/context** | Không đảm bảo hiển thị tất cả MTU bottleneck; không cho biết chiều về |
| `ss -ti` | TCP socket stats: có thể có `mss`, `pmtu`, retrans, RTT | Phụ thuộc socket/OS, không phải chứng minh packet đi qua mọi hop |
| `ip -s link` | NIC counters lỗi/drop | Không giải thích chính xác loại IP packet nào bị chặn |

Trên máy multi-homed hoặc VPN, đôi khi cần chỉ rõ địa chỉ nguồn/VRF trong phép kiểm `ip route get` để tương ứng ứng dụng; route có thể phụ thuộc firewall mark, policy rules và network namespace. Thực hiện trên **namespace thật** hoặc bằng công cụ quản trị được phép, không đo trên namespace mặc định rồi gán cho container.

### Ví dụ dữ liệu giao diện giả định

~~~text
eth0             UP             mtu 1500
wg0              UNKNOWN        mtu 1420
vxlan100         UNKNOWN        mtu 1450

ip route get 10.60.20.15
10.60.20.15 dev wg0 src 10.30.1.20
~~~

Đây là **output minh họa lược bớt**. Không tự lấy MTU 1420 của WireGuard làm giá trị PMTU end-to-end chắc chắn cho mọi packet: còn route nội bộ, fragmentation policy, ICMP PTB và underlay path. Nhưng nó là **manh mối phải đo đúng `wg0` và route qua tunnel**, không chỉ nhìn `eth0 mtu 1500`.

## 9. Dò kích thước với ping DF trên Linux

### 9.1. Phép thử IPv4 có Don't Fragment

Trên Linux iputils hỗ trợ `-M do`:

~~~bash
# Kiểm tra payload ICMP 1472 B: IPv4 20 + ICMP 8 + data 1472 = IP 1500
ping -4 -c 3 -W 2 -M do -s 1472 10.60.20.15

# Nếu 1500 thất bại, thử 1492 và 1450 theo cùng cách
ping -4 -c 3 -W 2 -M do -s 1464 10.60.20.15
ping -4 -c 3 -W 2 -M do -s 1422 10.60.20.15

# Mức nhỏ để kiểm tra ICMP reachability
ping -4 -c 3 -W 2 -M do -s 1200 10.60.20.15
~~~

`-s` là số byte Echo data; `-M do` yêu cầu không phân mảnh ở local sender (và đặt DF với IPv4), `-c` giới hạn số probe, `-W` là thời gian chờ phản hồi theo cách iputils phiên bản sử dụng. Trên một số implementation khác, cú pháp `-M` có thể không được hỗ trợ hoặc khác ý nghĩa; kiểm tra `ping -h` của host.

**Các thông báo cần tách riêng:**

| Kết quả | Điều quan sát được | Không được kết luận |
| --- | --- | --- |
| `local error: message too long, mtu=...` hoặc `sendmsg: Message too long` | Sender/kernel biết giới hạn local/route cached không cho gửi cỡ đó | Không chứng minh một router xa đã drop packet lần này |
| ICMP `Frag needed and DF set`/`mtu=...` | Có router/thiết bị gửi ICMP về giới hạn đường đi | Chưa biết toàn bộ hai chiều khác đều tốt |
| Echo Reply trở về | Packet kích thước đó đi tới responder **và** reply được nhận theo phép thử | Không đảm bảo TCP/443 theo cùng path hay gói lớn chiều ngược tốt |
| Request timeout | Không nhận Echo Reply trong cửa sổ chờ | Không tự chứng minh MTU nhỏ: ICMP ACL/rate-limit, loss, host policy cũng gây timeout |
| Cỡ nhỏ PASS, cỡ lớn FAIL lặp lại | Phù hợp giả thuyết kích thước/PMTU | Chưa định vị chặng hoặc loại trừ ICMP size policy |

**Không lấy cỡ packet thành công lớn nhất làm PMTU chính xác tuyệt đối.** ICMP có thể được rate-limit hoặc định tuyến khác TCP, một số load balancer trả lời Echo ở VIP thay backend, và mỗi chiều packet có thể bị hạn chế khác. Cần đối chiếu với **gói TCP thực và ICMP PTB** trên đúng flow.

### 9.2. Ping IPv6

~~~bash
# IPv6 Echo data 1452 B + ICMPv6 8 + IPv6 40 = IP 1500, không ext headers
ping -6 -c 3 -W 2 -s 1452 2001:db8::15

# IPv6 nhỏ hơn để phân biệt reachability và kích thước
ping -6 -c 3 -W 2 -s 1232 2001:db8::15
~~~

`2001:db8::/32` là dải IPv6 **cho tài liệu**. Đổi thành địa chỉ thử thực được phép. Với IPv6, **router không phân mảnh**; nhưng bản thân nguồn có thể có cơ chế fragmentation tùy OS và chính sách. `ping -6 -s` **không tương đương hoàn toàn** một phép thử TCP path PMTU. Tốt nhất kết hợp capture ICMPv6 Packet Too Big, route PMTU, ứng dụng thực và tài liệu `ping` của hệ điều hành.

### 9.3. Dò path bằng tracepath

~~~bash
# tracepath có thể thu thông tin PMTU từ ICMP errors theo đường UDP probe
tracepath -n 10.60.20.15

# Nếu cần IPv6 và bản cài hỗ trợ:
tracepath -6 -n 2001:db8::15
~~~

`tracepath` thường dùng probe UDP và thông tin từ ICMP errors để hiển thị `pmtu ...` hoặc hop. Không phải hệ thống nào cũng có công cụ này, và một hop không trả ICMP **không đồng nghĩa** packet data bị chặn. Kết quả đo có thể khác TCP flow do ECMP/hash protocol, NAT, policy và route change.

## 10. Kiểm tra trên Windows mà không thay interface MTU

Windows cung cấp cách thử IPv4 DF khác Linux. Chạy từ **đúng Windows client/source**:

~~~powershell
# Xem interface MTU do Windows công bố
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Xem route và TCP connect; TLS/HTTP là phép thử riêng
route print
Test-NetConnection -ComputerName 10.60.20.15 -Port 443 -InformationLevel Detailed

# IPv4: -f đặt Don't Fragment; -l là Echo data size
ping -4 -f -n 3 -l 1472 10.60.20.15
ping -4 -f -n 3 -l 1464 10.60.20.15
ping -4 -f -n 3 -l 1422 10.60.20.15
~~~

`Packet needs to be fragmented but DF set` hoặc một thông báo tương đương là dấu hiệu cần đối chiếu kích thước, nhưng có thể phản ánh local PMTU cache hoặc ICMP báo từ router. `Request timed out` không chỉ ra MTU nếu không có thêm bằng chứng.

**Không dùng `ping -6 -f` để giả lập IPv4 DF:** IPv6 không có bit DF theo cách IPv4. Windows `ping -6 -l` có thể giúp quan sát size behavior nhưng chưa đủ kết luận end-to-end PMTU nếu nguồn tự xử lý fragmentation; hãy kết hợp thiết bị capture và ICMPv6 PTB.

Nếu cần bắt packet trên Windows, dùng Wireshark hoặc công cụ hệ thống như `pktmon` **theo quy trình và quyền** đang được phép. Cú pháp, cơ chế và khả năng capture/đọc PCAP khác nhau giữa phiên bản Windows, nên không giả định một lệnh `pktmon` duy nhất chạy giống mọi máy. Tránh tắt NIC offload hoặc sửa `netsh interface ... mtu` để “kiểm tra nhanh” trước khi có baseline.

## 11. Packet capture: độ dài IP, TCP SYN MSS và ICMP PTB

Để định vị giới hạn, nên capture ở ít nhất hai điểm: **trước tunnel/điểm MTU nghi ngờ** và **sau tunnel**; nếu khả thi, thêm capture trên client/server. Thu cùng 4-tuple và thời gian:

~~~bash
# Đọc SYN và SYN/ACK để thấy MSS (tcpdump -vvv in TCP options)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'tcp and host 10.60.20.15 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'

# Xem TCP data/ACK/retransmissions qua cổng 443
sudo tcpdump -i eth0 -nn -tttt -vvv -c 200 \
  'tcp and host 10.60.20.15 and port 443'

# Chụp ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big
# Lọc tất cả ICMP để còn thấy thông tin khi phân tích; thu ngắn có kiểm soát
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 'icmp or icmp6'
~~~

Thay `eth0`, địa chỉ, port và filter bằng source/path thật, chỉ trong phạm vi được cho phép. Đối với data sensitive, tránh `-A`/`-X` hoặc `-s 0` nếu không cần payload; giới hạn số lượng/retention và quyền truy cập pcap. Nếu cần xem gói bị ICMP PTB tham chiếu, header gốc/tuple thường có thể đọc từ ICMP quoted packet khi thiết bị đã gửi đủ dữ liệu.

### 11.1. Một mẫu trace SYN/SYN-ACK

~~~text
# Capture phía client, số liệu minh họa
10:20:00.001 IP 10.30.1.20.52346 > 10.60.20.15.443:
  Flags [S], options [mss 1460,sackOK,TS val 111 ecr 0,nop,wscale 7]

10:20:00.022 IP 10.60.20.15.443 > 10.30.1.20.52346:
  Flags [S.], options [mss 1460,sackOK,TS val 222 ecr 111,nop,wscale 7]
~~~

MSS 1460 trong hai packet cho thấy hai endpoint (hoặc middlebox phía trước điểm capture) **quảng bá dữ liệu TCP nhận tối đa 1460**. Nó **không chứng minh** đường tunnel qua được IP packet 1500, cũng không chứng minh mọi gói dữ liệu TCP có payload 1460. Nếu tunnel MTU nhỏ hơn và PMTUD hỏng, sender có thể gặp lỗi trên các **packet mang dữ liệu sau handshake**, dù hai SYN nhỏ đi qua.

### 11.2. Một mẫu ICMP Fragmentation Needed

~~~text
# Số liệu minh họa, không phải output nguyên văn của một bản tcpdump cố định
10:20:02.011 IPv4 client -> server: total length 1500, DF=1
10:20:02.013 IPv4 router -> client: ICMP Destination Unreachable,
  Fragmentation Needed, next-hop MTU=1450,
  quoted packet: client:52346 -> server:443
~~~

Đây là bằng chứng mạnh rằng **một điểm trên đường đã phát hiện packet DF quá lớn so với MTU 1450**. Vẫn cần xác minh thông báo ICMP **tới được sender** và sender giảm kích thước; việc capture thấy ICMP ở router mà không thấy ở client có thể gợi ý **ICMP bị chặn trên đường về**.

### 11.3. Dấu vết black hole

~~~text
Client TCP established: SYN → SYN/ACK → ACK hoàn tất
Client gửi dữ liệu TLS/HTTP thành packet IP dài 1500, DF=1
  ↳ Điểm tunnel ingress thấy packet
  ↳ Tunnel egress không thấy packet tương ứng
  ↳ Router trước bottleneck gửi ICMP Frag Needed / PTB
  ↳ Firewall phía client không chuyển tiếp ICMP về sender
Client lặp lại TCP retransmissions / ứng dụng chờ rồi timeout
~~~

**Giả thuyết cần kiểm chứng:** MTU bottleneck và đường ICMP bị chặn. Không tự kết luận chỉ từ TCP retransmission: packet loss, congestion, server không ACK, window/queue, route thay đổi hay server reset cũng có thể tạo retransmission.

## 12. Bẫy quan trọng: packet “vượt MTU” trong tcpdump do offload

Trên Linux và nhiều NIC hiện đại:

- **TSO (TCP Segmentation Offload)**: stack/NIC phối hợp chia TCP data lớn thành segment trên đường truyền.
- **GSO (Generic Segmentation Offload)**: kernel có thể giữ “super-packet” dạng lớn trước bước segmentation.
- **GRO (Generic Receive Offload)**: gộp packet nhận để tối ưu CPU trước khi phần mềm/capture nhìn thấy theo một số điểm.
- **Checksum offload** có thể làm local capture báo checksum chưa hoàn chỉnh hoặc “bad checksum” dù packet trên dây hợp lệ.

Vì vậy, một `tcpdump` trên sender cho thấy **IP length 9000 hoặc lớn hơn MTU 1500** **không tự chứng minh Ethernet đang gửi jumbo frames**, cũng không đủ nói router đang phân mảnh mọi gói. Đó có thể là gói **trước segmentation**. Muốn kết luận kích thước trên dây:

1. Ghi vị trí capture: socket/host/veth/bridge/tunnel/physical NIC/TAP.
2. So gói tại **điểm sau segmentation** hoặc packet capture ở thiết bị độc lập có quyền.
3. Đối chiếu NIC offload features và counters nhưng không tự đổi chúng.
4. So IP length của packet tại điểm chuyển tiếp và ICMP PTB/fragmentation events.

~~~bash
# Chỉ đọc các offload feature nếu ethtool sẵn có
ethtool -k eth0

# Trạng thái MTU/interface và counters
ip -d link show dev eth0
ip -s link show dev eth0
~~~

**Không chạy `ethtool -K` để tắt TSO/GSO/GRO trên production** chỉ để “xem capture đúng” nếu chưa được phê duyệt: thay offload có thể làm CPU/throughput thay đổi và tác động dịch vụ.

### Phân mảnh IPv4 trên dây không giống TCP segmentation

| Hiện tượng | Ai thực hiện? | Dấu hiệu và điều cần nhớ |
| --- | --- | --- |
| TCP segmentation | TCP stack/NIC sender | Tạo nhiều **TCP segments** có sequence khác nhau từ luồng byte |
| GSO/TSO | Kernel/NIC sender | Capture trước segmentation có thể thấy gói lớn phi thực tế trên dây |
| IPv4 fragmentation | Nguồn hoặc router khi cho phép | Một IP datagram chia thành fragments với IP identification/fragment offset; reassemble ở đích |
| IPv6 fragmentation | **Nguồn** IPv6 khi có cơ chế tương ứng | Router IPv6 không fragmentation; có Fragment extension header |
| GRO | Stack nhận | Nhiều packet được gộp trước khi ứng dụng/capture ở một số điểm nhìn thấy |

Một TLS record 16 KiB hoàn toàn có thể đi thành nhiều TCP segments trong nhiều IP packets MTU 1500; đó là **segmentation bình thường, không phải IPv4 fragmentation**.

## 13. Kiểm tra bằng ứng dụng thật: TCP tốt chưa đủ

Sau khi đã biết MTU/MSS và probe:

~~~bash
# Phép thử HTTPS từ đúng nguồn, KHÔNG bỏ xác minh chứng thư
curl -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

# Thu mốc DNS/TCP/TLS/TTFB/tổng; các mốc tích lũy từ đầu phép thử
curl -sS -o /dev/null \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.internal.example.test/health

# Khi cần kiểm tra cụ thể VIP/đích nhưng giữ hostname/SNI/Host
curl -v --resolve api.internal.example.test:443:10.60.20.15 \
  https://api.internal.example.test/health
~~~

Một số phép thử cần phân biệt:

| Kiểu thử | Kết quả | Cách giải thích |
| --- | --- | --- |
| TCP/443 connect OK, request nhỏ OK | Đường TCP và trao đổi nhỏ có thể hoạt động | Không chứng minh mọi kích thước packet và chiều về hoạt động |
| TCP connect OK, TLS handshake treo | Lỗi có thể xuất hiện khi gửi chứng thư/flight TLS lớn | Cũng có thể cert/policy, proxy, CPU, packet loss; cần capture |
| HTTPS trả `certificate verify failed` | TLS identity/trust vấn đề | Không tự đổi MTU để sửa lỗi SAN/CA |
| Upload request body lớn treo | Phải xem packet client→server, ACK, PTB, retransmission | Không biết root cause nếu chỉ từ độ lớn HTTP body |
| Download response lớn treo | Phải xem server→client và ICMP chiều ngược | Không suy PMTU upload bằng đo download |
| HTTP 504 sau TLS OK | Proxy/upstream/backend hoặc network data phase | Phải ghép request ID, backend timing và packet trace |
| QUIC/HTTP3 lỗi nhưng HTTPS/TCP OK | UDP/QUIC path/PMTU khác TCP | MSS clamping TCP không giải quyết trực tiếp UDP datagram |

**Không dùng response body 10 MB từ production chỉ để “stress MTU”** nếu không được phép. Một endpoint health check nhỏ không phản ánh data path lớn; hãy dùng payload test được tổ chức phê duyệt và giới hạn rate, hoặc khai thác logs/pcap từ sự cố có sẵn.

## 14. Thí nghiệm so sánh chiều gửi và chiều nhận

Một phép thử PMTU đáng tin phải xét hai chiều **riêng**. Dưới đây là ma trận ví dụ có thể áp dụng với **client và server lab đã được cấp quyền**:

| Nhánh | Nguồn → Đích | IP family và route | Packet/ứng dụng | Bằng chứng cần ghi |
| --- | --- | --- | --- | --- |
| A | Client → Server | IPv4 qua VPN | Ping DF nhỏ/lớn; TCP upload | ICMP Frag Needed, SYN MSS, packet data chiều đi |
| B | Server → Client | IPv4 đường về | ICMP Echo từ server nếu được phép; TCP download | Reply path, PTB tới server, data packets chiều về |
| C | Client → Server | IPv6 qua VPN | Echo size phù hợp; TCP upload | ICMPv6 PTB, header/ext, route IPv6 |
| D | Server → Client | IPv6 đường về | TCP download hoặc QUIC theo phép thử riêng | PTB chiều ngược, packet size, ingress client |
| E | Client → VIP → Backend | TLS terminator/LB | Cả client→VIP và LB→backend | Hai 4-tuple khác nhau, MSS/PMTU từng chặng |

**Đặc biệt ở download:** một giá trị `MSS=1460` trong SYN của client ràng buộc TCP data mà **server có thể gửi về client**, nhưng chiều đó còn phụ thuộc `PMTU(server→client)`. Nếu chỉ chạy `ping` từ client tới server, bạn chưa kiểm tra trực tiếp khả năng gửi packet lớn **chiều server→client**.

### Ví dụ khi đường bất đối xứng

~~~text
Client → Server: tunnel A, PMTU khoảng 1450
Server → Client: WAN B qua thiết bị khác, PMTU khoảng 1492

Client SYN MSS=1460, server SYN/ACK MSS=1460

Kết quả:
  Client upload segment quá lớn có thể vướng tunnel A.
  Server download có thể có giới hạn khác trên WAN B.
  Clamp MSS chỉ một hướng có thể giải quyết upload mà không đổi download.
~~~

**Không thể dùng sơ đồ này để khẳng định một MSS clamp bắt buộc bao nhiêu**: cần kiểm tra giá trị MSS quảng bá, header/options, path và chính sách trên hai hướng. Nếu lưu lượng bị proxy terminate, phải đánh giá từng kết nối TCP độc lập.

## 15. Đối chiếu MTU/MSS với TLS, HTTP/2 và QUIC

### TLS và HTTP/2

TLS handshake có thể có certificate chain lớn, nhiều certificate hoặc mTLS client certificates; HTTP/2 có thể multiplex nhiều streams và gom dữ liệu. Những sự kiện đó làm **lưu lượng dữ liệu tăng** nhưng **không yêu cầu một IP packet lớn bằng tổng TLS record/HTTP frame**.

Một case hay gặp:

1. SYN/SYN-ACK kích thước nhỏ đi qua tunnel.
2. TLS ClientHello và ServerHello nhỏ có thể đi qua.
3. Server certificate flight lớn được TCP segment thành các packet đạt MSS/PMTU giả định.
4. Gói dữ liệu lớn có DF bị drop ở tunnel và PTB bị chặn → TLS handshake hoặc nhận HTTP response bị treo.

Nhưng certificate validation fail do **SAN/CA/expiry** vẫn phải được xử lý tại TLS, không gọi đó là “MTU issue”. Bằng chứng phân biệt là **có/không packet lớn trên wire, PTB, ACK/retransmission, timeout của TLS** và lỗi cụ thể từ client.

### QUIC và UDP datagram

QUIC chạy trên UDP và không dùng TCP MSS. Nó có điều kiện kích thước datagram, nguyên tắc probing/PMTUD riêng theo implementation; một số gói Initial QUIC phải được gửi trong UDP datagram ít nhất 1200 byte (trừ những trường hợp đặc biệt theo giao thức), nhưng **1200 byte UDP payload không phải khuyến nghị MTU chung cho mọi đường**. UDP không tự chia stream TCP-style; ứng dụng và QUIC phải thiết kế packetization phù hợp.

Khi TCP/HTTPS qua được nhưng HTTP/3/QUIC treo:

- Kiểm tra UDP/443 và NAT/firewall state riêng; ICMP PTB có quay về đúng UDP sender không?
- Bắt **UDP/IP packet length**, không tìm TCP MSS trên luồng QUIC.
- Phân biệt packet loss, UDP rate limit, path migration/NAT rebinding và QUIC idle timeout với MTU.
- Không tuyên bố “đã fix QUIC” chỉ vì đã clamp MSS của TCP.

## 16. Các nguyên nhân cạnh tranh cần loại trừ

| Triệu chứng | Có thể phù hợp MTU/PMTUD? | Cần phân biệt với |
| --- | --- | --- |
| Ping nhỏ OK, ping DF lớn fail | Có | ICMP filtered/rate limited, DF policy, khác ECMP route |
| SYN/SYN/ACK OK, dữ liệu lớn retransmit | Có | Congestion, loss, receiver window, server overload |
| Sau VPN rollout, chỉ đường qua tunnel treo | Có, do encapsulation overhead | Route/ACL/VPN MTU policy, client version, encryption CPU |
| Chỉ download lớn lỗi, upload OK | Có, do PMTU chiều về | LB/backend khác, server congestion, proxy buffering |
| TCP connection OK, TLS hostname mismatch | Không phải bằng chứng PMTU | SAN, SNI, chain, trust store |
| UDP/QUIC lỗi sau im lặng 30 giây | Chưa chắc | NAT/conntrack idle timeout, app QUIC idle, firewall |
| tcpdump host hiển thị IP length 9000 dù link MTU 1500 | Chưa đủ | GSO/TSO/GRO và capture trước segmentation |
| Sau đổi MTU xuống 1400, lỗi giảm | Có thể liên quan | Thay đổi traffic pattern/ECMP, giảm load, các biến khác; cần A/B xác nhận |
| ICMP Frag Needed ở router, client không nhận | **Bằng chứng mạnh** cho PMTUD bị cản chiều về | ICMP rate limit, capture/interface sai, policy upstream |
| ICMP PTB về client nhưng vẫn retransmit packet quá lớn | Có thể do sender không sử dụng PMTU | Invalid ICMP quoted tuple, OS/policy/PMTU cache, security validation |

**Thực hành khoa học:** giữ các biến khác ổn định (route, IP/port, request, tải, phiên TLS), thay một yếu tố mỗi lần trong lab và thu gói/counters. Nếu thay MTU đồng thời restart proxy, đổi route và gia hạn cert, việc HTTP hồi phục **không xác định được nguyên nhân**.

## 17. Năm tình huống chẩn đoán theo bằng chứng

### Tình huống A — Đường hầm chỉ mang inner packet 1450

**Triệu chứng:** Sau khi ứng dụng chuyển sang overlay VXLAN, ping nhỏ OK; upload qua đường mới timeout khi payload lớn.

**Quan sát:** Outer IPv4 underlay MTU 1500, VXLAN overhead mô hình 50 byte; tunnel interface vẫn được cấu hình inner MTU 1500. Packet lớn từ client xuất hiện ở tunnel ingress, outer IP packet không được forward nguyên vẹn, xuất hiện ICMP Frag Needed về một điểm nhưng không đến đúng sender.

**Kết luận tạm:** MTU tunnel/PMTUD không phù hợp với underlay 1500; IP inner 1500 cần outer 1550 theo giả định không có overhead khác. **Bước tiếp:** xác nhận overhead thực, forward/reverse ICMP, tunnel config và route; cân nhắc inner MTU 1450 hoặc giải pháp hợp lệ theo thiết kế, test TCP MSS hai chiều và UDP riêng.

### Tình huống B — MSS quảng bá 1460 nhưng download bị treo

**Triệu chứng:** HTTP GET trả header nhưng body lớn treo; chiều upload cùng client vẫn tốt.

**Quan sát:** Client SYN quảng bá MSS 1460. Packet server→client mang dữ liệu lớn lặp lại trên server egress, sau VPN egress không thấy; ICMP Frag Needed từ tunnel router gửi về server nhưng bị firewall upstream chặn. Client vẫn nhận các packet nhỏ.

**Giả thuyết chính:** PMTUD chiều **server→client** bị cản và server tiếp tục gửi packet không phù hợp PMTU đường về. **Phép thử:** capture ICMP ở hai phía firewall, điều chỉnh policy cho phép ICMP error cần thiết theo least privilege, xác nhận sender giảm size và download hoàn tất. Không dùng kết quả ping client→server để phủ định.

### Tình huống C — Tcpdump có packet 64 KiB: MTU 1500 có sai?

**Triệu chứng:** Engineer nhìn thấy gói TCP lớn trong capture local sender, kết luận mọi frame bị oversized.

**Quan sát:** Interface MTU 1500, `ethtool -k` có TSO/GSO bật; capture độc lập sau NIC thấy nhiều TCP/IP packets dưới MTU bình thường, không có ICMP PTB hoặc fragmentation.

**Kết luận:** Gói “siêu lớn” trong local capture phù hợp **offload trước segmentation**, không phải bằng chứng MTU sai. **Bước tiếp:** quan sát packet trên wire khi được phép, đừng thay MTU hoặc tắt offload ở production theo ảnh chụp local.

### Tình huống D — IPv6 TCP connect OK, HTTPS lớn thất bại

**Triệu chứng:** Chỉ nhánh IPv6 qua VPN có timeout tải lớn; IPv4 đi route khác hoạt động.

**Quan sát:** Có ICMPv6 Packet Too Big Type 2 gửi từ router khi outer packet vượt hop MTU. Một firewall trên đường về loại bỏ ICMPv6 đó; TCP retransmission lặp lại trên source.

**Kết luận tạm:** Bằng chứng mạnh cho **PMTUD IPv6 bị ngăn**, không chứng minh TLS certificate sai. **Bước tiếp:** điều tra policy ICMPv6 type/code và quoted packet, xác nhận nguồn nhận PTB và giảm kích thước, giữ IPv6 vận hành với minimum MTU hợp lệ.

### Tình huống E — Thay MTU 1400 làm một endpoint chạy, endpoint khác chậm

**Triệu chứng:** Nhóm đã áp MSS clamp 1360 lên tất cả lưu lượng TCP, API qua VPN hồi phục nhưng backup LAN lớn bị giảm throughput.

**Quan sát:** Flow VPN có inner path MTU ~1400, nhưng LAN trực tiếp hỗ trợ 1500; policy clamp áp cả LAN. Lỗi PMTUD của tunnel chưa được xử lý cho UDP/QUIC.

**Kết luận:** Clamp toàn cục quá rộng; hiệu quả trên một flow không chứng minh đúng trên toàn mạng. **Bước tiếp:** quay về scope theo đường/tunnel có kiểm soát, tính lại overhead và giá trị từng chiều, đánh giá ICMP PMTUD, so throughput và packet rate trước/sau với change/rollback được phê duyệt.

## 18. Lab tính toán và phân tích trace mô phỏng

### Phần A — Tính kích thước

Giả sử có ba đường:

| Đường | Điều kiện giả định | Câu hỏi |
| --- | --- | --- |
| A | IPv4 Ethernet IP MTU 1500, no options | TCP MSS lý thuyết cơ bản? ICMP Echo data với DF 1500? |
| B | PPPoE effective IP MTU 1492, no options | IPv4 TCP MSS cơ bản? ICMP Echo data? |
| C | VXLAN outer IPv4 IP MTU 1500, overhead 50 B như mục 4.4 | Inner IPv4 MTU? MSS TCP IPv4? MSS TCP IPv6? |

**Đáp án:**

- A: `1500−20−20=1460` byte TCP data; IPv4 Echo data `1500−20−8=1472`.
- B: `1492−20−20=1452` byte TCP data; IPv4 Echo data `1492−20−8=1464`.
- C: inner IP MTU `1500−50=1450`; inner IPv4 TCP data `1450−20−20=1410`; inner IPv6 TCP data `1450−40−20=1390`.

Các số trên là **tính toán tối giản không có options/extension header**; gửi thực tế phải xét tất cả overhead và đường theo chiều.

### Phần B — Đọc log ba điểm

Dataset giả định, timestamp đã đồng bộ (UTC), cùng TCP connection theo NAT mapping:

~~~text
14:00:00.000  CLIENT: SYN MSS 1460 to VIP:443
14:00:00.020  SERVER: SYN/ACK MSS 1460 to client
14:00:00.021  CLIENT: ACK sent, TCP established
14:00:00.100  CLIENT: TLS data packet IPv4 total_length=1500, DF=1
14:00:00.102  TUNNEL-INGRESS: packet length 1500 arrives
14:00:00.103  TUNNEL-ROUTER: next hop effective MTU=1450
14:00:00.104  TUNNEL-ROUTER: ICMP Frag Needed, advertised MTU 1450
14:00:00.106  FIREWALL: DROP inbound ICMP error to CLIENT
14:00:01.120  CLIENT: TCP retransmits large data packet
14:00:03.120  CLIENT: curl TLS handshake timeout
~~~

**Câu 1.** MSS trong hai SYN có chứng minh PMTU end-to-end 1500 không?

*Đáp án:* Không. MSS quảng bá là giới hạn nhận của endpoint hoặc đã bị middlebox chỉnh; bottleneck 1450 có thể nằm giữa hai đầu.

**Câu 2.** Vì sao TCP handshake thành công mà TLS thất bại?

*Đáp án:* SYN/SYN-ACK/ACK là packet nhỏ; TLS data packet 1500 DF vượt MTU 1450 tại tunnel, sender không nhận Frag Needed nên vẫn gửi quá lớn. Cần kiểm tra packet theo từng chặng và log TLS để loại giả thuyết khác.

**Câu 3.** Phải sửa gì trước khi thử clamp MSS?

*Đáp án:* Xem lý do ICMP Frag Needed không tới sender, xác minh route/ACL/type-code rồi cân nhắc **cho phép ICMP error cần thiết** và cấu hình tunnel/underlay MTU đúng theo thiết kế. Clamp có thể là biện pháp bổ sung dành cho TCP theo đường cụ thể, không thay thế sửa PMTUD cho UDP.

**Câu 4.** Nếu packet data ở local tcpdump hiển thị dài 9000 byte, có thể khẳng định router nhận packet IP 9000 không?

*Đáp án:* Không. Cần loại khả năng GSO/TSO/GRO và kiểm tra capture tại điểm sau segmentation/thiết bị chuyển tiếp.

**Câu 5.** Nếu client→server ping DF `-s 1422` thành công, có chứng minh server→client packet TCP 1450 luôn qua không?

*Đáp án:* Không. Echo và TCP có thể dùng policy/ECMP khác, chiều server→client có PMTU riêng, và hồi đáp ICMP Echo có thể có kích thước/route khác. Cần đo đúng chiều với gói ứng dụng/capture.

**Câu 6.** Khi tải một response lớn lỗi, phải xem MSS ở SYN nào?

*Đáp án:* MSS **client quảng bá trong SYN** cho server biết giới hạn TCP data gửi về client; đồng thời server phải tôn trọng PMTU chiều server→client và overhead của packet dữ liệu.

**Câu 7.** Tại sao không có ICMP PTB trong client capture **không đủ** chứng minh router không gửi?

*Đáp án:* Thông điệp có thể bị chặn trước client, bị rate-limit, thiếu dữ kiện, hoặc capture sai interface/namespace/filter/time window. Đặt capture ở router, firewall và client để đối chiếu.

**Câu 8.** Một endpoint HTTPS trả lỗi hostname mismatch, còn một endpoint khác bị TCP retransmit packet lớn. Có nên gọi chung là “lỗi MTU” không?

*Đáp án:* Không. Lỗi hostname mismatch thuộc TLS identity/SAN/SNI; retransmission packet lớn **có thể** do PMTU nhưng phải có bằng chứng packet length/ICMP/path.

**Câu 9.** Nếu tunnel MTU 1420 và server quảng bá MSS 1460, nên lập tức hạ **MTU interface Ethernet của mọi client** xuống 1420?

*Đáp án:* Không. Xem route nào dùng tunnel, overhead thực, tunnel interface MTU và khả năng PMTUD. Việc áp giá trị toàn cục có thể làm chậm những flow khác và chưa sửa UDP/QUIC.

**Câu 10.** MSS clamp có ảnh hưởng trực tiếp đến UDP/QUIC packet size không?

*Đáp án:* Không. MSS là TCP option trong SYN; UDP/QUIC có packetization/PMTU policy riêng.

## 19. Quy trình kiểm chứng trước và sau thay đổi

~~~mermaid
flowchart TD
    A["Dịch vụ lỗi khi gói/dữ liệu lớn"] --> B["Chốt app/source, DNS IP, route, IPv4/IPv6, proxy"]
    B --> C["Đọc MTU interfaces và overhead/tunnel path"]
    C --> D["Bắt SYN/SYN-ACK; ghi MSS từng chiều"]
    D --> E["Đo gói có DF, IP length và ICMP Frag Needed/PTB"]
    E --> F{"Có bottleneck theo size và ICMP bị cản?"}
    F -->|"Có"| G["Khoanh hop, cho ICMP hợp lệ / sửa tunnel MTU theo change"]
    F -->|"Chưa rõ"| H["Kiểm tra ACL, loss, ECMP, server queue, offload/capture"]
    G --> I["Nếu cần: clamp MSS đúng flow/chiều, không blanket"]
    H --> J["Thử thêm tại hai đầu và lớp ứng dụng"]
    I --> K["A/B kiểm tra TCP/TLS/HTTP, UDP/QUIC, tải và đường về"]
    J --> K
    K --> L["Ghi evidence, rollback, giám sát tái phát"]
~~~

### Checklist vận hành

1. **Xác định flow:** source host/pod/namespace, IP/port thật, IPv4/IPv6, SNI và proxy/LB, thời điểm và request ID.
2. **Ghi baseline:** connection success, TLS errors, HTTP/QUIC timeouts, RTT/retrans/loss, throughput, kích thước request/response và tải.
3. **Đọc MTU đúng lớp:** physical, VLAN/PPPoE, VPN/tunnel, overlay, node/pod; tính overhead tại đường thực.
4. **Đọc MSS hai chiều:** SYN tại client/server, SYN/ACK tại hai phía gateway, có MSS clamp nào đã tồn tại?
5. **So packet length:** IPv4 total length / IPv6 packet size, DF/fragmentation, ICMP type/code và path MTU cache.
6. **Định vị bottleneck:** ingress/egress tunnel/router/firewall; ICMP Frag Needed/PTB có xuất phát và đến đúng source không?
7. **Tránh bẫy offload:** capture trước/sau segmentation, kiểm tra TSO/GSO/GRO và NAT/encapsulation ở điểm đo.
8. **Loại trừ nguyên nhân khác:** ACL, asymmetric route, ECMP, TCP receive window, packet loss, CPU/backend, TLS cert/HTTP.
9. **Đề xuất thay đổi có phạm vi:** khôi phục PMTUD đúng, chỉnh tunnel MTU/underlay hoặc MSS clamp khi phù hợp; phê duyệt và rollback.
10. **Kiểm tra lại:** từ **cùng source** và flow, thử gói nhỏ/lớn hai chiều, TCP upload/download, TLS/HTTP, UDP/QUIC nếu áp dụng; giám sát packet loss và performance.

### Mẫu biên bản sự cố và kết luận

~~~text
Incident ID / timestamp UTC / nguồn đồng hồ và uncertainty:
Ứng dụng, service/hostname, source host/pod, namespace, src IP:port:
Đích DNS A/AAAA đã chọn, dst IP:port, SNI, proxy/LB:
IPv4/IPv6, VRF/VPN/tunnel, route chiều đi và về:
Các interface MTU, tunnel encapsulation và overhead đã tính:
PMTU dự kiến từ topology, số liệu PMTUD thực tế, điều kiện từng hop:
MSS Client SYN (trước/sau middlebox):
MSS Server SYN/ACK (trước/sau middlebox):
TCP packet IP total length thực (nêu điểm capture / offload):
ICMP Frag Needed / ICMPv6 Packet Too Big: type/code/MTU/quoted tuple:
ICMP xuất hiện ở router? firewall? nguồn có nhận và áp dụng không?:
IPv4 ping DF payload size và kết quả/giới hạn:
IPv6 probe/tracepath và giới hạn của phép đo:
TCP retrans/RTO, socket mss/pmtu, NIC counters, app TLS/HTTP logs:
Kết quả packet nhỏ vs lớn, upload vs download, IPv4 vs IPv6:
Các giả thuyết cạnh tranh và bằng chứng ủng hộ/bác bỏ:
Đề xuất thay đổi, phạm vi, rủi ro, người phê duyệt, rollback:
So trước/sau trong điều kiện tương đương, TCP/TLS/HTTP + UDP/QUIC:
Kết luận, mức độ chắc chắn, hạng mục giám sát và người xác nhận:
~~~

### Báo cáo ngắn có căn cứ

> **Triệu chứng:** Client phía VPN gọi HTTPS TCP/443 thành công với response nhỏ nhưng nhiều download lớn timeout. DNS, SYN/SYN-ACK/ACK và TLS certificate verification được kiểm tra riêng; một phần data response gặp TCP retransmission.
>
> **Bằng chứng:** Tunnel overlay theo đường server→client có inner PMTU xấp xỉ 1450; server phát packet IPv4 DF với tổng length 1500. Router gần tunnel ghi ICMP Fragmentation Needed báo MTU 1450; firewall trên đường trả ICMP về server có rule drop tương ứng. Server capture không thấy ICMP đó; packet lớn tiếp tục được retransmit. Thử packet nhỏ cùng flow thành công.
>
> **Kết luận tạm:** Dữ kiện phù hợp mạnh với **PMTUD bị cản ở chiều server→client**, không phải lỗi DNS hoặc TCP handshake. Cần xác nhận timestamp/tuple ở từng điểm và kiểm tra route underlay/overlay trước khi chốt nguyên nhân gốc.
>
> **Phương án có kiểm soát:** Đánh giá cho phép ICMP Frag Needed hợp lệ trong policy least-privilege, chỉnh MTU tunnel theo thiết kế nếu thật cần; MSS clamp phạm vi hẹp chỉ là một phương án cho TCP. Sau thay đổi đo lại download/upload, SYN MSS, ICMP, UDP/QUIC, TLS/HTTP và tác động throughput.

## 20. Ghi nhớ

**MTU là giới hạn kích thước IP packet tại một link; PMTU là giới hạn theo đường đi một chiều; MSS là kích thước TCP data phía nhận quảng bá trong SYN.** Ba giá trị liên quan nhưng **không đồng nhất**. `ping` với DF kiểm tra IPv4 packet size theo một kiểu probe; nó không thể thay thế MSS trong TCP SYN, packet length thực trên đường, hoặc phân tích ICMP Fragmentation Needed/IPv6 Packet Too Big. TCP handshake thành công nhưng dữ liệu lớn treo **có thể** là PMTU black hole, chưa phải chứng cứ kết luận ngay.

Thứ tự cần nhớ: **xác định source/route → đo interface/tunnel MTU và overhead → đọc MSS hai chiều → quan sát IP packet length/DF/ICMP PTB tại ranh giới → loại trừ offload, ACL, routing, TCP/app lỗi khác → chỉ sau đó chỉnh PMTUD/MTU/MSS có phạm vi và xác nhận lại cả TCP, TLS, HTTP, UDP/QUIC**. Đây là cách khoanh vùng nguyên nhân bằng số liệu thay vì hạ MTU toàn mạng theo cảm tính.
