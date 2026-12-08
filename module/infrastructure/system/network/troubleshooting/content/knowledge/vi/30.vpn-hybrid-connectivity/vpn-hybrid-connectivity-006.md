# Phân tích MTU, phân mảnh và truyền dữ liệu lớn trong VPN

## 1. Tình huống: VPN đã kết nối, tải dữ liệu lớn vẫn treo

Một văn phòng truy cập cơ sở dữ liệu qua VPN site-to-site. Ping nhỏ và TCP handshake đến HTTPS/443 đều thành công; trang health trả HTTP 200. Khi sao lưu tệp 200 MB, truy vấn trả response lớn hoặc stream gRPC, kết nối đứng hoặc timeout. Nhóm vận hành định restart VPN gateway hay sửa DNS, nhưng chưa có bằng chứng cho thấy gateway hay DNS là nguyên nhân.

~~~text
Source: 10.10.1.20  ->  Destination: 10.30.2.40
VPN: IPsec ESP tunnel over UDP/4500 (NAT-T)
Site A -> public underlay -> Site B

Small ICMP Echo: success
TCP SYN/SYN-ACK/ACK: success
GET /healthz (small body): HTTP 200
GET /export (large body): stalls, retransmits, eventually times out
Outer underlay IPv4 interface MTU: 1500 B
~~~

Cùng triệu chứng có thể do **đường hầm đóng gói vượt path MTU**, ICMP *Fragmentation Needed/Packet Too Big* bị chặn khiến **PMTUD black hole**, fragments bị firewall/NAT loại bỏ, hoặc **application, proxy, gateway CPU/queue, remote server** quá tải. Ping lớn timeout **một mình** không chứng minh trường hợp nào.

Bài thuộc chương **VPN và kết nối lai** của module **NETWORK_TROUBLESHOOTING**. Trọng tâm là dùng dữ liệu thực để phân biệt DNS, IP/routing, TCP, TLS, HTTP và tunnel, phân tích gói tin/log và xác định chặng lỗi **trước khi thay đổi cấu hình**.

### Mục tiêu học tập

1. Phân biệt **interface MTU, path MTU, effective inner/tunnel MTU, outer packet length, TCP MSS** và application payload.
2. Tính overhead cơ bản của IPsec ESP, NAT-T, WireGuard và GRE, biết khi nào số đo còn phụ thuộc cipher/encapsulation.
3. Giải thích IPv4 DF/Fragmentation Needed, IPv6 Packet Too Big, PMTUD và packetization-layer PMTUD.
4. Dùng `ping`, `tracepath`, `ip route`, `ss -ti`, `tcpdump`, `curl` và Windows diagnostic commands để khảo sát từng cỡ gói.
5. Phân biệt MTU black hole với loss, queueing, CPU crypto, rekey, NAT state, TLS và application timeout.
6. Hiểu hiệu quả và **giới hạn** của TCP MSS clamping, đặc biệt với UDP/QUIC và tunnel chồng lớp.
7. Kiểm soát thay đổi tunnel MTU/MSS có phê duyệt, phép đo trước–sau, rollback và báo cáo mức tin cậy.

> **An toàn:** IP `10.10.1.20`, `10.30.2.40` và các địa chỉ công cộng RFC 5737 dùng làm ví dụ. Chỉ thử tải trên endpoint/đường được cấp quyền. Không tự tắt firewall, cho phép all-ICMP, bỏ IPsec/mTLS, reset SA, hạ MTU toàn mạng hoặc tạo traffic quá tải. Pcap có thể chứa payload/nội dung nhạy cảm; hạn chế thời gian, snaplen, quyền truy cập và retention.

## 2. MTU, PMTU, MSS: ba mức độ dài khác nhau

### 2.1. Một tệp 200 MB không phải một IP packet 200 MB

TCP/HTTP chia dữ liệu thành nhiều segments/frames; MTU quyết định kích cỡ **IP packet trên một chặng**, không phải kích cỡ toàn bộ file. Ethernet thông thường có **IP MTU 1500 byte**: không cộng 14 byte Ethernet header hoặc FCS vào IP MTU như thể chúng là cùng một giá trị.

| Khái niệm | Định nghĩa thực dụng | Ví dụ |
| --- | --- | --- |
| Interface IP MTU | IP packet tối đa được gửi qua interface đó không fragment ở lớp IP | Ethernet `mtu 1500` |
| Path MTU (PMTU) | MTU nhỏ nhất dọc theo đường IP **một chiều** tại thời điểm đo | Underlay bottleneck 1480 |
| Inner/tunnel effective MTU | IP packet ban đầu có thể đóng gói an toàn qua tunnel | Underlay 1500, overhead 60 => 1440 |
| TCP MSS | Payload TCP tối đa được peer quảng bá trong SYN, không gồm IP/TCP headers | Inner IPv4 MTU 1440 => MSS 1400 |
| Application/TLS payload | HTTP body/gRPC message/TLS record có thể bị TCP chia nhỏ | Một response 100 MB |

MSS không phải IP MTU. Trong IPv4/TCP với headers không options, IP 20 + TCP 20 = 40 byte; trong IPv6/TCP điển hình IPv6 40 + TCP 20 = 60 byte. IP/TCP options, IPv6 extension headers và tunnel padding cần được xem riêng; TCP offloading (TSO/GSO/GRO) có thể khiến host capture hiển thị **super-packet lớn hơn wire MTU**.

### 2.2. Phân biệt inner và outer packets

~~~mermaid
flowchart LR
  A["Client app / TCP<br/>Inner IP packet"] --> B["VPN gateway<br/>Encrypt and encapsulate"]
  B --> C["Outer IP + UDP/ESP/GRE<br/>New packet size"]
  C --> D{"Underlay PMTU?"}
  D -->|Fits| E["Internet / provider WAN"]
  D -->|Exceeds| F["PTB / Fragment Needed<br/>or drop"]
  E --> G["Remote gateway decapsulates"]
  G --> H["Original inner IP<br/>to destination app"]
~~~

Khi gateway đóng gói, chiều dài outer packet thường lớn hơn inner packet. Một **inner packet vừa đúng MTU LAN 1500** có thể không vừa underlay MTU 1500 **sau khi thêm IPsec/WireGuard overhead**.

Với overhead hiệu dụng \(H\):

\[
L_{\mathrm{outer}} = L_{\mathrm{inner}} + H_{\mathrm{tunnel}}
\]

\[
MTU_{\mathrm{inner,usable}} \leq PMTU_{\mathrm{underlay}} - H_{\mathrm{tunnel}}
\]

Hai công thức chỉ đúng khi hiểu chính xác lớp đang đo và overhead thực của encapsulation. Với nhiều lớp tunnel, padding, khác IP family hoặc ISP path thay đổi, phải quan sát headers/counters và dành headroom thích hợp.

### 2.3. Một chiều có thể khác chiều về

A→B và B→A có thể đi **ISP, tunnel peers, SD-WAN path hoặc underlay MTU** khác nhau. Độ lớn request và response cũng khác: upload từ A là dòng dữ liệu lớn A→B, download từ B là dòng lớn B→A. Một phép ping từ A tới B chỉ kiểm hướng request nhỏ và reply do B tạo, **không chứng minh PMTU đối xứng**.

## 3. VPN overhead: chính xác lớp nào tăng kích thước?

### 3.1. Cấu trúc cơ bản của gói tunnel

~~~text
Inner packet:
  [Inner IPv4/IPv6 header][TCP/UDP header][Application bytes]

Outer packet:
  [Outer IP header][UDP if NAT-T/WireGuard][ESP/WG/GRE fields]
  [Encrypted/encapsulated inner packet][Padding/trailer/tag as applicable]
~~~

**ESP tunnel mode** chèn outer IP header và thông tin ESP, trailer, crypto auth; **ESP transport mode** bảo vệ IP payload nhưng có bố cục khác. **NAT-T** chèn UDP (thường UDP/4500) để ESP đi qua NAT/firewall; overhead khác ESP native IP protocol 50. GRE có thể chồng trên IPsec, và SD-WAN thường còn có outer headers khác.

### 3.2. Bảng minh họa overhead và lưu ý

| Cơ chế | Overhead điển hình cần tính | Vì sao không dùng một số cố định? |
| --- | --- | --- |
| ESP tunnel over IPv4 | Outer IPv4 + ESP fields + IV/padding/trailer/tag | Crypto transform, padding, AH/ESP options |
| ESP-in-UDP NAT-T | Như ESP cộng UDP header | Outer IPv4/IPv6, ciphers, ESP framing |
| ESP transport mode | ESP bảo vệ payload của IP packet gốc | Không giống double IP header tunnel mode |
| WireGuard data packet outer IPv4 | IPv4 20 + UDP 8 + WG data framing/tag 32 = **60 B** | Chưa tính L2, outer options, tunnel stacking |
| WireGuard data packet outer IPv6 | IPv6 40 + UDP 8 + WG data framing/tag 32 = **80 B** | Extension headers, extra encapsulation |
| GRE cơ bản outer IPv4 | Outer IPv4 20 + GRE 4 = **24 B** | GRE key/sequence/checksum thêm byte |
| GRE+IPsec+NAT-T | Cộng nhiều lớp GRE, ESP, UDP, outer IP | Thứ tự/layer/padding thay đổi |
| Overlay VXLAN + VPN | VXLAN UDP + outer IP + inner L2 + VPN | Inner Ethernet/VLAN và tunnel stack |

Giá trị **60/80 B** cho WireGuard áp dụng *data packet chuẩn* một lớp với outer IPv4/IPv6 không options. Không áp số này như quota cho mọi VPN. Với ESP, không khẳng định “mọi AES-GCM ESP đều có cùng overhead”: bản mã/IV/tag/padding và NAT-T mode quyết định thực tế.

### 3.3. Ví dụ tính WireGuard có kiểm tra IP family

Giả sử underlay PMTU là **1500 B**, outer WireGuard IPv4, overhead **60 B**:

\[
MTU_{\mathrm{inner}} = 1500 - 60 = 1440\ {\rm B}
\]

Nếu inner IPv4/TCP:

\[
MSS_{v4} = 1440 - 20 - 20 = 1400\ {\rm B}
\]

Nếu inner IPv6/TCP nhưng **outer vẫn IPv4**:

\[
MSS_{v6} = 1440 - 40 - 20 = 1380\ {\rm B}
\]

Nếu outer là **IPv6** có overhead 80 B với cùng underlay 1500 B, inner MTU thành **1420 B**, từ đó inner IPv6/TCP MSS điển hình là **1360 B**. Những số này là phép tính lý thuyết cho *một lớp data tunnel*, không tự là cấu hình khuyến nghị trên mọi máy.

### 3.4. ESP NAT-T: phép tính minh họa, không suy from cipher name

Nếu một gateway có overhead hiệu dụng thực tế `H=70 B` ở một packet, với underlay PMTU 1500 B thì inner packet nên không vượt **1430 B** theo phép trừ. Nhưng `70` chỉ là **giả định** trong bài toán: phải kiểm transform/IV/tag/padding, IPv4 hay IPv6 outer, NAT-T, SA state và stack implementation bằng tài liệu/capture/telemetry.

Đừng nhầm Non-ESP Marker thường dùng phân biệt **IKE control traffic** trên UDP/4500 với việc marker đó có mặt trong mọi ESP-in-UDP data packet. Không cộng overhead sai cho data chỉ từ tên cổng UDP/4500.

## 4. Fragmentation: khi nào packet bị chia và khi nào bị drop?

### 4.1. IPv4 fragments khi DF không đặt

Nếu IPv4 packet lớn hơn MTU chặng tiếp theo, router IPv4 có thể fragment **khi DF=0** và policy/implementation cho phép. Mỗi fragment có IPv4 header, Identification, offset/MF; các non-initial fragments thường **không chứa TCP/UDP header**, khiến stateless ACL/firewall/NAT có thể khó ghép đủ state.

~~~text
Original IPv4 packet 1500 B, DF=0
       |
       v  bottleneck link MTU 1400
IPv4 fragment 1: header + first portion, MF=1
IPv4 fragment 2: header + remaining portion, MF=0
       |
       v
Receiver needs all fragments and reassembles the datagram
~~~

Mất **một** fragment có thể làm cả datagram không dùng được. Fragmentation làm tăng packet count, memory/reassembly pressure và xác suất policy drop; không nên xem nó là cách xử lý ổn định thay cho PMTU.

### 4.2. IPv4 DF=1 và ICMP Fragmentation Needed

Với **DF=1** và outgoing MTU không đủ, router IPv4 không fragment packet theo cách thông thường; nó drop và thường tạo **ICMPv4 Destination Unreachable, Type 3 Code 4** (*Fragmentation Needed and DF Set*) cho sender, có thể kèm *Next-Hop MTU*.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Bottleneck router
    participant G as VPN gateway
    S->>R: IPv4 packet 1480 B, DF=1
    Note over R: Outgoing MTU 1420 B
    R-->>S: ICMP Type 3 Code 4 (Next-Hop MTU=1420)
    S->>G: Retransmit / send smaller packet
~~~

Nếu gói quá lớn nằm ở **outer tunnel underlay**, thông báo có thể trở về **VPN tunnel endpoint** chứ không trực tiếp tới client bên trong. Gateway phải thích nghi hoặc phản ánh giới hạn vào inner PMTU/MSS. ICMP có thể bị lọc trên đường về, NAT/anti-spoof không dịch được quoted header, hoặc thiết bị rate limit.

### 4.3. Inner fragmentation và outer fragmentation khác nhau

- **Inner fragmentation:** client/gateway chia IPv4 packet ở mạng bên trong trước khi encrypt/encapsulate.
- **Outer fragmentation:** gateway phát outer IPv4 lớn, underlay chia thành fragments; peer phải thu đủ outer fragments rồi mới decapsulate/decrypt.
- **IPv6 outer:** router dọc đường không tạo IPv6 fragments; source/tunnel endpoint phải chọn kích thước phù hợp hoặc tạo fragments từ nguồn khi cần.
- **Firewall/NAT:** non-first outer fragments có thể thiếu UDP/4500 header, dễ bị chính sách stateful/ACL đặc biệt xử lý khác.
- **IPsec replay/reassembly:** việc fragment ở đâu so với ESP encryption/replay checks ảnh hưởng counters và semantics của vendor; không giả định mọi thiết bị xử lý giống nhau.

### 4.4. UDP chịu mất fragment theo cách khác TCP

UDP không có cơ chế TCP retransmission mặc định. Một UDP datagram lớn được fragment mà mất một mảnh sẽ thất bại cả datagram; QUIC có recovery/PMTU probing riêng, custom UDP app có thể không. Với TCP, retransmission lặp có thể làm throughput collapse nếu packet luôn lớn hơn PMTU nhưng không nhận feedback.

**Không suy tất cả UDP/443 QUIC lỗi đều do fragment**: có thể NAT timeout, UDP ACL, HTTP3 fallback, QUIC version/ALPN hoặc ứng dụng.

## 5. IPv6 Packet Too Big và khác biệt quan trọng với IPv4

### 5.1. Router IPv6 không chia packet quá lớn

Nếu IPv6 packet không vừa outgoing link, router dọc đường **không fragment** như IPv4 khi DF=0; nó drop và gửi **ICMPv6 Packet Too Big, Type 2**, mang thông tin MTU để source điều chỉnh. IPv6 source có thể tạo fragmentation với Fragment header trong trường hợp cần, nhưng **việc phân mảnh ở router trung gian không phải cơ chế của IPv6**.

~~~text
Client IPv6 packet size=1500 B
          |
          v
Bottleneck IPv6 PMTU=1420 B
          |
          +--> router drops the oversize packet
          +--> ICMPv6 Packet Too Big Type 2, MTU 1420 B
          |
          v
Source or tunnel encapsulator adjusts packetization
~~~

Chặn toàn bộ ICMPv6 có thể làm hỏng PMTUD, Neighbor Discovery và chức năng mạng cần thiết. Chính sách nên cho phép **những ICMPv6 control messages cần thiết** với source/destination và trust boundary phù hợp, không mở toàn bộ Internet all-ICMP tùy tiện.

### 5.2. Inner IPv6 và outer IPv4 là hai PMTU domains

VPN có thể vận chuyển **IPv6 bên trong** qua **IPv4 ESP/NAT-T bên ngoài**, hoặc ngược lại. Trong capture phải xác định:

- Source/destination IP nào của **inner**, IP nào của **outer**?
- PTB/Fragmentation Needed được phát ở **inner route** hay **outer underlay**?
- Thông báo gửi về **inner client** hay **VPN endpoint**?
- Có fragment trước hoặc sau encryption?
- NAT/firewall có xử lý ICMP chứa quoted original header tương ứng?
- Outer IPv6 path có thể đi qua NAT64/dual-stack gateway nào không?

Một IPv4 DF ping đến **inner server** không mặc nhiên kiểm IPv6 PTB trên outer WAN. Mỗi chiều A→B và B→A còn có thể có PMTU khác nhau.

### 5.3. IPv6 link MTU tối thiểu không phải “giá trị VPN chuẩn”

IPv6 yêu cầu link hỗ trợ IPv6 MTU tối thiểu **1280 byte** theo mô hình IP phù hợp; có cơ chế adaptation đặc biệt khi underlying link nhỏ hơn. **Không vì thế mà cấu hình mọi tunnel MTU=1280** hoặc suy TCP IPv6 MSS luôn bằng 1220. Cần tính outer/inner headers, tunnel effective MTU, PMTUD/PLPMTUD, và ràng buộc vendor/IPv6 path.

## 6. PMTUD, PLPMTUD và MTU black hole

### 6.1. Classical PMTUD

PMTUD truyền thống hoạt động theo chuỗi:

1. Sender gửi packet theo ước lượng interface/path MTU hiện tại (IPv4 DF hoặc IPv6).
2. Router trên path phát ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big nếu cần.
3. Sender/tunnel endpoint nhận PTB, xác minh nó liên quan flow và cập nhật PMTU estimate.
4. TCP stack hoặc tunnel source giảm segment/packet size cho lần gửi tiếp.
5. Khi topology/underlay route đổi, PMTU có thể đổi; cache cũ cần được điều chỉnh.

Trong VPN có **hai mức PMTUD**: ứng dụng/client điều chỉnh inner packet và gateway/peer điều chỉnh outer tunnel. Nếu outer PTB không đến gateway hoặc gateway không thu nhỏ/không tạo phản hồi phù hợp cho inner, client vẫn gửi những inner packets tạo outer oversize.

### 6.2. MTU black hole

~~~mermaid
flowchart TD
    A["Source sends large DF packet"] --> B["Tunnel encapsulates above underlay PMTU"]
    B --> C["Router drops outer packet"]
    C --> D["PTB blocked, lost or not acted upon"]
    D --> E["Source repeats oversized packets"]
    E --> F["Retransmissions, stall, timeout"]
~~~

**Black hole** nghĩa packet cần giảm kích thước nhưng thông tin giúp sender giảm **không tới hoặc không được sử dụng hiệu quả**. Triệu chứng thường là TCP 3-way handshake OK (SYN nhỏ), TLS handshake hoặc HTTP body lớn treo, upload/download bất đối xứng, small pings OK nhưng một ngưỡng kích thước lặp lại bị fail.

Không nhầm một ICMP Echo timeout với black hole: ICMP Echo có thể bị host/router/firewall rate-limit riêng, target không reply payload lớn, hoặc probe đi route khác. Bằng chứng mạnh hơn là có **ngưỡng cỡ gói, TCP retransmissions/ACK không tiến, ICMP PTB không tới sender, outer capture vượt MTU hoặc counter drop hợp lý**.

### 6.3. Packetization-Layer PMTUD (PLPMTUD)

PLPMTUD thử các packet sizes ở transport/packetization layer và xác nhận delivery bằng ACK/feedback thay vì lệ thuộc hoàn toàn vào ICMP. TCP và QUIC có thể triển khai các cơ chế probing/binary search tùy OS, version và app; **không mặc định mọi stack đã bật probing đủ**.

~~~text
Base safe PLPMTU -> probe a larger packet
  if delivered/acknowledged: raise usable limit
  if not confirmed: return to safe size, probe with bounded retry
~~~

PLPMTUD có thể giúp khi ICMP bị lọc, nhưng packet loss do congestion khác oversize loss, nên probing cần thiết kế tránh false positives. Cho phép ICMP PTB cần thiết vẫn là biện pháp mạng đúng hơn việc cố ý block nó.

### 6.4. PMTU thay theo flow và thời gian

ECMP, SD-WAN route selection, VPN failover, LTE/5G/PPPoE, cloud overlay và ISP path khác nhau tạo PMTU theo **source, destination, protocol, IP family, thời điểm**. Một số TCP flows có thể đi WAN A, số khác WAN B. Hạ MTU cố định dựa một lần ping có thể làm giảm throughput toàn mạng, nhưng vẫn không sửa path mới của một số flows.

### 6.5. Phân biệt size threshold với loss ngẫu nhiên

| Quan sát | Thiên về MTU issue | Cũng có thể do |
| --- | --- | --- |
| Tất cả payload dưới ngưỡng lặp lại đều OK, trên ngưỡng fail | Mạnh khi có packet capture | ICMP echo filtering theo size, application size policy |
| SYN thành công, large data retransmit liên tục | Có | Congestion, queue drops, firewall state |
| Có ICMP Type 3 Code 4/IPv6 Type 2 báo MTU thấp | Mạnh khi quoted packet đúng flow | Route vừa thay, ICMP giả/mismatch |
| Không có ICMP trong một capture | Chưa đủ | Capture sai điểm, policy logging, packet loss trong capture |
| Lower MSS canary làm large transfer phục hồi | Ủng hộ giới hạn TCP packet size | Retry/load thay đồng thời, MSS direction sai |
| Chỉ lỗi 4G remote VPN, Ethernet ổn | Khả dĩ underlay MTU khác | CGNAT, UDP NAT, radio loss |
| Lỗi mọi kích thước kể cả SYN | Ít phù hợp MTU-only | SA down, route/ACL, DNS, app listener |
| HTTP trả 413/429/503 | Không trực tiếp chứng minh | Application limits/rate/backends |

## 7. Quy trình đặt giả thuyết có thể bác bỏ

Đặt ít nhất hai giả thuyết trước khi chỉnh VPN.

~~~text
H1: Outer ESP/NAT-T packet exceeds an underlay PMTU,
    and PMTUD feedback fails before reaching tunnel endpoint.
Expected: small packets pass, large DF traffic stalls;
          outer PTB seen at boundary or per-size drop counters;
          TCP retransmissions above consistent threshold.
Falsify: large packets of same size/route delivered reliably
         while backend application explicitly rejects larger objects.

H2: VPN gateway crypto CPU/queue drops under large-transfer load.
Expected: failures correlate with aggregate BPS/PPS/CPU/queue,
          not with a stable per-IP-packet-size threshold.
Falsify: low-load single flow reproducibly fails only above MTU-sized
         packets while crypto CPU/queues remain healthy.
~~~

Thứ ba cần loại trừ là **remote application/proxy policy**: HTTP 413 Payload Too Large là server response có ý nghĩa khác packet drop; HTTP 504 có thể do backend timeout; TLS cert chain mismatch không được sửa bằng MSS clamp.

## 8. Đo IPv4 DF theo kích thước: số byte trong ping không phải MTU

### 8.1. Công thức ICMPv4 Echo payload

Với IPv4 header chuẩn 20 byte và ICMPv4 Echo header 8 byte:

\[
L_{\mathrm{IPv4\ packet}} = L_{\mathrm{ICMP\ data}} + 28\ {\rm B}
\]

Để tạo IPv4 packet có tổng chiều dài **1500 B**, ICMP data cần **1472 B**, nếu không có IPv4 options. Để thử **MTU 1400 B**, payload tương ứng **1372 B**.

### 8.2. Linux ping với DF

~~~bash
# Ví dụ trên endpoint lab được phép; -M do yêu cầu IPv4 DF
ping -4 -n -c 4 -M do -s 1372 10.30.2.40

# Tăng/giảm có kiểm soát; payload 1472 -> IPv4 packet 1500
ping -4 -n -c 4 -M do -s 1472 10.30.2.40

# Xem route/IP family và interface trước khi thử
ip -4 route get 10.30.2.40
ip -br link
~~~

Linux `ping -s` thường chỉ **ICMP data bytes**, không tính IPv4+ICMP header. `-M do` yêu cầu không fragment và phù hợp đối chứng PMTU, nhưng kết quả phụ thuộc kernel/version/permissions và local PMTU cache. Nếu command trả **`message too long, mtu=...`** ngay tại client, có thể packet bị từ chối **trước khi gửi**, chứ không phải đi tới bottleneck router rồi bị drop.

### 8.3. Windows ping DF và payload size

~~~powershell
# Chỉ ví dụ IPv4; -f đặt DF, -l là ICMP data size
ping.exe -4 -f -l 1372 -n 4 10.30.2.40
ping.exe -4 -f -l 1472 -n 4 10.30.2.40

# Lệnh read-only xem routes và IP interfaces
route print -4
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias, InterfaceIndex, NlMtu, InterfaceMetric
~~~

Windows `ping -n 4` là **4 requests**, khác Linux `ping -n` thường yêu cầu numeric output. Đừng dùng `-f` với IPv6 như thể IPv6 có bit DF của IPv4. Đọc đúng thông báo **Packet needs to be fragmented but DF set** vs **Request timed out**: chỉ thông báo thứ nhất là chỉ dấu trực tiếp có phản hồi PMTU (hoặc local check) theo phép thử đó; timeout vẫn mơ hồ.

### 8.4. Binary search kích thước trong môi trường đã được phép

Ví dụ đã kiểm thử có kiểm soát:

~~~text
IPv4 ICMP data=1372 (total 1400): 4/4 replies
IPv4 ICMP data=1412 (total 1440): 4/4 replies
IPv4 ICMP data=1452 (total 1480): 0/4 replies
IPv4 ICMP data=1432 (total 1460): 4/4 replies
IPv4 ICMP data=1442 (total 1470): 0/4 replies
~~~

Với test này, **giới hạn quan sát được cho ICMP Echo** nằm khoảng 1460–1470 B (chưa xác định chính xác từng byte). Chưa được kết luận chắc PMTU là 1460 vì ICMP filtering, asymmetric reply size, rate limit và packet capture coverage. Muốn đưa vào RCA phải tương quan với **inner/outer ESP packet sizes và TCP data stalls**.

### 8.5. Kiểm hai hướng và đúng source network namespace

Remote-access client có thể dùng full-tunnel hoặc split-tunnel, có nhiều NIC/Wi-Fi/VPN, và thay source IP theo policy. Chạy ping từ laptop quản trị **khác** user VPN sẽ đo đường khác. Với site-to-site VPN, phép thử từ gateway control plane có thể dùng **source address không thuộc interesting traffic/traffic selectors**, khiến ICMP đi ngoài tunnel. Luôn xác minh actual route, source interface/IP, tunnel selectors và capture rằng probe thực **đi qua tunnel đang lỗi**.

## 9. Tracepath, route và PMTU cache: nhìn nhưng không tự sửa

### 9.1. Linux tracepath

~~~bash
# Nhiều distro có tracepath; không phải mọi hệ đều cài sẵn
tracepath -n 10.30.2.40

# Đọc effective route và interface MTU
ip route get 10.30.2.40
ip -d link show
ip -4 route show
ip -6 route show
~~~

`tracepath` có thể khám phá PMTU qua UDP probes và ICMP errors; dữ liệu có thể thiếu vì firewalls/proxy, ICMP rate-limit, server phản hồi khác hoặc route asymmetric. Kết quả `pmtu 1400` là gợi ý cho **đường probe ấy**, không chứng minh TCP/tunnel cả hai chiều cùng MTU.

### 9.2. Socket state và TCP PMTU

~~~bash
# Lọc session cụ thể nếu đủ quyền; local socket theo workload thật
ss -tni dst 10.30.2.40
ss -ti state established

# Kernel network statistics nếu có quyền và tool
nstat -az | grep -E 'TcpRetransSegs|IpFragFails|IpReasmFails|Icmp'
~~~

`ss -i` có thể đưa ra `pmtu`, `mss`, `rtt`, `retrans` và congestion metrics tùy kernel/socket; **đọc đúng socket 5-tuple**. Chú ý path từ container qua node có thể tạo tunnel khác, và `nstat` counters thường tích lũy toàn netns/node, cần **delta trong time window**; zero không loại trừ thiết bị VPN ngoài host.

### 9.3. Không tin cache PMTU vô điều kiện

PMTU có thể cache theo destination/path, có thể stale sau khi VPN failover, reconnect hoặc SD-WAN thay route. Tuy nhiên cache là **bằng chứng hữu ích**. Không flush route/PMTU cache hoặc restart VPN trước khi ghi socket state, route, counters và thời điểm. Một reconnect thành công sau reset **không chứng minh** nguyên nhân nếu đồng thời làm mới SA, DNS, routes và application sockets.

## 10. TCP MSS clamping: khi nào giúp và khi nào che lỗi

### 10.1. MSS được quảng bá trong TCP SYN

Trong TCP handshake, mỗi endpoint có thể quảng bá **MSS option** để cho peer biết kích thước tối đa **TCP data segment** mà nó muốn nhận. Trên đường qua VPN, router/firewall có thể chỉnh xuống một MSS được quảng bá trong SYN/SYN-ACK (**MSS clamping**) nhằm khiến hai sender tạo TCP packets đủ nhỏ cho tunnel effective MTU.

~~~mermaid
sequenceDiagram
    participant A as Site A client
    participant G as VPN gateway
    participant B as Site B server
    A->>G: SYN MSS=1460
    Note over G: Inner MTU ~1400 -> target MSS ~1360
    G->>B: SYN MSS=1360 (clamped)
    B->>G: SYN-ACK MSS=1460
    G->>A: SYN-ACK MSS=1360 (clamped if needed)
    A->>G: ACK; later data sized accordingly
~~~

**Ví dụ chỉ mô tả cấu hình có chủ ý:** không phải VPN gateway nào cũng kẹp cả SYN và SYN-ACK, không phải mọi route đều cần cùng target. MSS trong SYN của A giới hạn payload **B gửi về A**; MSS trong SYN-ACK của B giới hạn payload **A gửi tới B**. Do đó direction và nơi rule được áp **rất quan trọng**.

### 10.2. MSS và MTU tính sao?

Với **inner IPv4 MTU 1400**, IPv4 header 20 và TCP header 20 không options, MSS lý thuyết tối đa là **1360**. Với **inner IPv6 MTU 1400**, IPv6 header 40 + TCP header 20, MSS điển hình là **1340**. Nếu TCP/IP options/extensions hay encapsulation khác, effective data segment có thể nhỏ hơn hoặc stack điều chỉnh packetization.

### 10.3. Khi MSS clamping thường hữu ích

- TCP connections **mới** từ clients/servers qua tunnel có inner MTU thấp hơn LAN MTU;
- Gateway biết effective path MTU và có thể chỉnh **SYN/SYN-ACK trước khi TCP session được thiết lập**;
- Ứng dụng dùng TCP/HTTPS/gRPC, không có sự phụ thuộc vào jumbo packet ngược với giới hạn;
- PMTUD ICMP không đáng tin ở một số underlay, cần *workaround có kiểm soát* trong khi sửa nguyên nhân;
- Hai chiều được xét riêng và không làm ảnh hưởng traffic không đi VPN.

### 10.4. MSS clamping không sửa mọi loại traffic

| Traffic/tình huống | MSS clamp có giúp không? | Vì sao |
| --- | --- | --- |
| TCP IPv4/IPv6 session **mới** qua gateway | Có thể | SYN option quyết định receive MSS |
| TCP session **đang tồn tại** | Không đổi option đã thương lượng | Cần session mới hoặc PMTUD transport |
| UDP ứng dụng/video/QUIC | **Không** | Không có TCP SYN/MSS option |
| ICMP Echo lớn | Không | Không có TCP MSS |
| IPsec ESP outer packet đi qua WAN | Chỉ gián tiếp cho inner TCP | Outer IKE/ESP/UDP packetization khác |
| BGP/TCP inside tunnel | Có thể | Nhưng route BGP/control-plane có policy khác; kiểm nguồn |
| TCP qua TLS end-to-end | Có thể ở TCP layer | TLS encryption không che TCP SYN option |
| TCP đã được mã hóa **bên trong một tunnel khác** trước clamp | Có thể không | Rule ngoài không nhìn được inner TCP SYN |
| TCP options/IPv6 extensions/chồng GRE | Cần tính lại | MSS clamp cố định có thể không đủ |

### 10.5. Kiểm clamping bằng packet capture, không chỉ đọc rule

~~~bash
# Chỉ ở lab/điểm capture được cấp quyền; giới hạn packet count
sudo tcpdump -ni eth0 -tttt -vv -c 30 \
  'tcp[tcpflags] & tcp-syn != 0 and host 10.30.2.40'
~~~

Đọc **SYN MSS option** ở LAN phía trước gateway và phía sau điểm clamp (nếu thấy được inner TCP SYN) để biết MSS thay đổi thật hay không. Captures ở underlay ESP đã mã hóa **không thể nhìn rõ inner MSS**. Không thêm đồng thời MTU thấp + MSS clamp + reset VPN + firewall change rồi kết luận rule nào giải quyết.

### 10.6. Chi phí của giảm MSS quá thấp

Một MSS rất thấp làm tăng packet count, interrupt/crypto overhead, throughput/PPS pressure và có thể tăng CPU. Đặt giá trị theo **measured effective PMTU + headroom** và scope đúng tunnel, không dùng “MSS 1200 cho toàn site” khi chưa xác minh. Một PMTU thấp bất thường có thể do ISP/PPPoE/overlay lỗi cần xử lý thay vì clamp vĩnh viễn.

## 11. Capture tại bốn điểm: inner và outer không được ghép bằng port đơn giản

### 11.1. Đặt các điểm P1–P4

~~~mermaid
flowchart LR
    C["P1 Client LAN<br/>inner TCP/IP"] --> A["P2 VPN gateway A<br/>inner + outer egress"]
    A --> W["Underlay WAN / ISP<br/>PTB sources"]
    W --> B["P3 VPN gateway B<br/>outer ingress + decapsulate"]
    B --> S["P4 Server LAN<br/>inner TCP/IP"]
~~~

Trong cloud managed VPN, bạn có thể **không truy cập được P2/P3 bên trong gateway**. Thay bằng provider VPN tunnel metrics/flow logs, cloud packet mirroring ở VM/subnet được phép, và gateway/on-prem captures. Không giả định `tcpdump` trên máy ảo có thể nhìn outer IPsec packet do managed VPN service vận hành.

### 11.2. Inner TCP và ICMP capture

~~~bash
# Chọn đúng interface/netns; ví dụ eth0 ở client được cấp quyền
sudo tcpdump -ni eth0 -tttt -vv -s 160 -c 150 \
  '(host 10.30.2.40 and tcp port 443) or icmp or icmp6'
~~~

Cần nhìn:

- SYN/SYN-ACK MSS, ACK advancement, advertised window, SACK khi có;
- TCP retransmission, segment size trên wire, out-of-order, duplicate ACK;
- IPv4 DF flag, total length, IPv4 MF/fragment offset;
- ICMPv4 Type 3 Code 4, ICMPv6 Type 2, quoted packet headers/MTU;
- TCP resets/FIN và chiều nào xuất hiện;
- Local capture drops/snaplen, NIC offload/segmentation artifact.

Một `tcpdump -i any` có thể ghi trùng khi lo/veth/overlay; một frame “dài hơn MTU” trong host capture có thể do TSO/GSO. Để xác định **wire packet**, so capture ngoài NIC, offload counters và thông tin driver; không tắt offloads production bừa bãi.

### 11.3. Outer tunnel capture

~~~bash
# Ở gateway underlay interface được phép, theo đúng outer peer IPs
sudo tcpdump -ni wan0 -tttt -vv -s 160 -c 200 \
  '(host 198.51.100.10 and host 203.0.113.20) and (udp port 4500 or udp port 500 or ip proto 50 or icmp or icmp6)'
~~~

- UDP/500 thường là IKE negotiation, UDP/4500 cho NAT-T; native ESP dùng **IP protocol 50**, không phải TCP/UDP port 50.
- IPv6 ESP outer cần filter tương thích IP family/extension; `ip proto 50` ở BPF ví dụ chủ yếu phù hợp IPv4.
- Filter hai peer IPs sẽ **bỏ lỡ PTB từ router trung gian** nếu PTB source là router, nên cần một **capture bổ sung riêng cho ICMP tới local peer**.
- Không tự đoán WAN interface `wan0` có thật; thay bằng interface được xác minh.
- Outer UDP/4500 payload được mã hóa, không thể đọc HTTP/TCP sequence bên trong từ pcap thường.

### 11.4. Capture ICMP PTB cần lọc không chặt source router

~~~bash
# Ở gateway WAN: ICMP messages thường phát từ intermediate router IP
sudo tcpdump -ni wan0 -tttt -vv -s 200 -c 100 \
  'icmp or icmp6'
~~~

Nếu thấy ICMP Fragmentation Needed/PTB, kiểm **quoted inner/original outer headers** và MTU value, thời điểm tương ứng traffic test. PTB giả/không liên quan có thể tồn tại, cần flow validation trước khi thay PMTU cache. **Không có PTB trong pcap** có thể do router không phát, ACL block, capture point/filter sai hoặc packet không vượt PMTU — không tự là chứng minh ICMP bị chặn.

### 11.5. Ghép packet trước và sau encryption

Packet inner từ client có thể:

~~~text
P1: 10.10.1.20:51324 -> 10.30.2.40:443  TCP seq X, size 1360
P2: 198.51.100.10:4500 -> 203.0.113.20:4500  ESP-in-UDP encrypted
P3: same outer peer flow arrives at VPN B (possibly NAT translated)
P4: 10.10.1.20:51324 -> 10.30.2.40:443  TCP seq X, size 1360
~~~

**Từ P1 tới P4:** sau decapsulation, cùng inner flow có thể giữ TCP sequence để so packet delivery, trừ các proxy/NAT intermediaries tạo TCP session mới. **Tại P2/P3:** encryption che TCP seq; dùng timestamps, VPN SA SPI/ESP sequence (nếu nhìn được), packet lengths, volume/counters và SA metrics. Nếu data path có TCP proxy, SACK, retry hoặc NAT/TCP termination, sequence có thể không match across proxy.

### 11.6. Kiểm reassembly và fragment policy

Ở router/gateway, xem counters cụ thể:

- IP fragments received, fragmented datagrams, reassembly failed/timeouts;
- Drop do non-initial fragment/ACL/anti-spoof, state tracking;
- ESP replay/authentication failures, invalid packet, SA mismatch;
- UDP/4500 NAT-T state/timeouts/rebinding;
- Packet-too-big/DF-triggered drop, output errors, tunnel encapsulation errors;
- WAN interface MTU, tunnel effective MTU và NIC drops;
- Crypto CPU/accelerator queues, BPS/PPS, packet buffer exhaustion.

Tên counter thay theo thiết bị/vendor và có thể **tích lũy**, cần đo **delta trong đúng cửa sổ**. ESP replay errors/ICV failures không được suy tự động là MTU; chúng có thể do SA/crypto/NAT/reordering và cần điều tra riêng.

## 12. Mô hình site-to-site VPN, remote-access và hybrid cloud

### 12.1. Site-to-site policy-based vs route-based

**Policy-based VPN** có traffic selectors/local-remote CIDRs quyết định flow được encrypt; **route-based VPN** thường dùng tunnel interface/VTI và route/BGP đến các mạng phía bên kia. Cả hai vẫn chịu IPsec encapsulation overhead và underlay PMTU, nhưng:

- Probe từ gateway có source IP không thuộc selectors có thể **đi không qua tunnel**;
- Route tới server có thể qua VPN A, về qua VPN B với MTU khác;
- BGP failover/ECMP chọn tunnel mới sau khi session TCP đã tạo;
- Một VTI interface MTU hiển thị không tự nói underlay PMTU thật;
- Overlay GRE/BGP/MPLS/SD-WAN có thể cộng overhead thêm.

Trước khi chạy ping DF hay thay MSS, ghi **source IP/interface, destination prefix, effective route, tunnel/SA và peer** đã chọn cho flow.

### 12.2. Remote access: split-tunnel và full-tunnel

Remote VPN client có thể dùng Wi-Fi/Ethernet/4G/IPv6, CGNAT, captive portal, DNS split resolver và policy routing:

- **Split-tunnel:** chỉ corporate CIDRs đi VPN, Internet SaaS đi direct;
- **Full-tunnel:** Internet traffic có thể vòng qua corporate gateway rồi NAT ra ngoài;
- **Per-app VPN:** chỉ application hoặc socket cụ thể qua tunnel;
- **Always-on VPN:** network switching/rekey có thể thay outer route/PMTU mà app giữ TCP sockets.

Một `ping -M do` tới Google/Public DNS không nhất thiết đo **corporate VPN path**. Muốn tái hiện phải chọn **đích thực** và kiểm source/route. Một laptop có IPv6 direct nhưng IPv4 VPN còn khiến tests hai family khác path.

### 12.3. Hybrid cloud: IPsec VPN tới cloud gateway

~~~mermaid
flowchart LR
    A["On-prem app / LAN"] --> G["On-prem VPN peer"]
    G --> I["ISP public underlay"]
    I --> C["Cloud VPN gateway<br/>managed service"]
    C --> R["VPC/VNet virtual routing"]
    R --> V["VM/Pod/private service"]
~~~

Cloud managed VPN có thể đặt **MTU effective/tunnel interface constraints** khác thiết bị on-prem, giới hạn MSS clamp hoặc số flow/throughput. Không giả định có shell để capture ở cloud gateway; dùng provider tunnel status/logs, VM-side packet captures, cloud flow logs và on-prem gateway counters. Cloud routing/BGP còn có thể thay next hop độc lập với PMTUD.

### 12.4. NAT-T, UDP 4500 và thay đổi underlay

NAT-T giúp ESP đi qua thiết bị NAT bằng UDP encapsulation. Một remote client chuyển từ Wi-Fi sang LTE có thể làm NAT public source IP:port thay, VPN peer tái thiết lập session/SA; underlay PMTU và UDP filtering cũng có thể thay. Nếu lỗi xảy ra **đúng thời điểm đổi mạng** chứ không theo packet size threshold, kiểm NAT mapping/rekey/DPD/keepalive và SA logs, không mặc định MTU.

### 12.5. Overlapping private CIDR và asymmetric routing

Hai site cùng dùng `10.0.0.0/8` hoặc overlapping subnets có thể cần NAT inside tunnel hoặc route translation; gói trả về có thể đi nhầm site, tạo hiện tượng SYN thành công ở một hướng nhưng data stream thất bại. Kiểm **original và translated inner addresses, traffic selectors, route tables, anti-spoof, firewall state** trước khi suy fragmentation.

## 13. HTTPS, TLS, HTTP/2 và gRPC khi dữ liệu lớn

### 13.1. TCP connect OK không chứng minh large transfer OK

TCP SYN và SYN-ACK nhỏ nên thường đi qua MTU thấp mà không lỗi. TLS handshake có certificate chain, ALPN và client-auth messages dài hơn; nếu TCP segmentation cho phép, TLS handshake vẫn có thể gặp MTU black hole. HTTP response nhỏ 200 không chứng minh upload/download lớn; cần đo **đúng request size và hướng data**.

### 13.2. Đo các mốc curl không cộng sai

~~~bash
# URL lab được cấp quyền, không chứa token
curl -sS --connect-timeout 3 --max-time 20 -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://internal.example.test/healthz'
~~~

Các `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` thường là **mốc cộng dồn từ đầu transfer**, không phải durations độc lập để cộng. Với HTTP/2 connection reuse và proxy path, một số mốc có thể bằng 0 hoặc mang ý nghĩa khác. Đọc `remote_ip` cẩn thận: nếu có HTTP proxy, remote TCP peer có thể là proxy.

### 13.3. Test tải lớn an toàn và có đối chứng

Dùng **đích read-only test do nhóm sở hữu**, kích thước đã được phép, không tải file lớn từ dịch vụ bên thứ ba. So kết quả:

~~~text
Test A: GET /healthz (1 KiB), same DNS/IP/Host/SNI, HTTP 200
Test B: GET /test-object (64 KiB), same path, repeat 5 times
Test C: GET /test-object (4 MiB), same path, repeat 5 times
Test D: reverse-direction controlled upload with allowed endpoint
Record: bytes transferred, duration, HTTP code, TCP retransmissions,
        inner packet sizes, tunnel counters, PTB observations
~~~

**Request body lớn** và **response body lớn** thử hai chiều khác nhau; proxy có buffering/chunking/rate limit làm khác packetization. HTTP `413 Payload Too Large` là policy-level response, không là dấu hiệu MTU drop cho request nhận response đó.

### 13.4. HTTP/2/gRPC và long-lived streams

gRPC và HTTP/2 multiplex nhiều streams trên một TCP connection: stream lớn có thể gặp deadline do TCP packet drops, nhưng cũng do **HTTP/2 flow control, stream windows, backend queue, proxy retry, server deadline**. Một phép `ping` 1472 fail không tự chứng minh gRPC bị MTU nếu TCP uses smaller MSS. Tương quan:

- Client deadline, retries và request/trace ID;
- TCP `ss -ti` pmtu/mss/retrans/RTO;
- Proxy upstream connect/TTFB/stalls;
- VPN counter reassembly/DF/PTB;
- Backend CPU/DB wait, HTTP2 flow-control metrics.

### 13.5. TLS certificate và authentication failures khác PMTU

Nếu TLS trả rõ ràng `certificate verify failed`, `unknown ca`, expired cert, SNI mismatch hoặc mTLS principal denied, đó là bằng chứng TLS/trust cần điều tra; **không bỏ xác minh certificate bằng `curl -k`** và không chỉnh MSS chỉ vì lỗi xuất hiện sau TCP connect. Tuy nhiên TLS handshake *timeout* khi flight lớn có thể là MTU, cần capture phân biệt với TLS alert/handshake reject.

## 14. UDP, QUIC và streaming lớn: MSS clamp không áp dụng

### 14.1. UDP datagram có thể vượt effective MTU

Một ứng dụng UDP phát datagram khiến inner IP packet > tunnel effective MTU. Nếu IPv4 DF=0, IP fragmentation có thể xảy ra; nếu router fragment drop hoặc receiver reassembly fail, cả datagram không dùng được. Với IPv6, sender/packetizer cần chọn kích thước hợp lệ và phản ứng PTB. **UDP không có TCP MSS**, nên MSS clamp không giúp.

### 14.2. QUIC Datagram và PLPMTUD

QUIC thường thực hiện loss recovery và PMTU probing ở UDP packetization layer; HTTP/3/QUIC cũng có bản chất encryption/transport khác HTTP/2/TCP. Nếu QUIC fail nhưng HTTPS/TCP works, kiểm:

- Network ACL/NAT/UDP idle timeout;
- QUIC version/handshake và ALPN;
- Path MTU/Packet Too Big, padded/probe packets;
- NAT rebinding và connection migration;
- Proxy/VPN tunnel policy hỗ trợ UDP;
- Fallback HTTP/2 như dấu hiệu đường khác, không phải sửa DNS.

Không giả định **QUIC UDP/443** sẽ đi cùng source/proxy/NAT state với TCP/443. Nếu app dùng VPN UDP ở underlay và QUIC UDP ở inner, có **hai lớp UDP** với overhead và fragmentation khác nhau.

### 14.3. DNS, syslog và các UDP protocols khác

Large DNS UDP response có thể bị truncate với TC bit và fallback TCP/53 tùy resolver, hoặc ứng dụng dùng EDNS0 size; không mặc định mọi DNS failure là MTU. UDP syslog/video/custom protocol có thể tự segment ở app layer hoặc không. Khi một UDP datagram thất bại, xác minh size, fragmentation, reassembly counters và application acknowledgement/timeout semantics.

## 15. Làm gì với ICMP PTB qua firewall/VPN?

### 15.1. Cho phép đúng control messages, không mở toàn bộ

IPv4 PMTUD cần ICMP Type 3 Code 4, IPv6 cần ICMPv6 Type 2. Nhiều thiết bị firewall stateful cần cho ICMP errors **liên quan established flows** đi về source/tunnel peer; NAT có thể cần kiểm quoted original header và mapping. Chặn toàn bộ ICMP tạo PMTUD black hole dù TCP/443 được allow.

**Không dùng rule “allow all ICMP from Internet”** như bước debug mặc định; thiết kế least privilege theo zones, interfaces, validated ICMP error associations, source/destination và anti-spoof. Trong một số thiết bị, tunnel MTU được quản lý tự động và ICMP không phải dấu hiệu duy nhất để xác minh.

### 15.2. Hai đường phản hồi của PTB

~~~text
Inner path too big:
Client -> inner router -> PTB returned to client

Outer underlay path too big:
Gateway A -> ISP router -> PTB returned to Gateway A outer IP
                                      |
                                      v
                  Gateway adapts outer PMTU / reflects inner limit
~~~

Nếu gateway không phản ánh outer PTB vào inner path, **inner client vẫn có thể liên tục tạo oversize outer packets**. Nếu PTB tới gateway nhưng bị firewall local drop, cloud policy không allow ICMP hoặc NAT route sai, cần sửa đúng chặng.

### 15.3. Không suy từ một counter bằng 0

Một gateway có `ICMP Frag Needed sent=0` không loại trừ outer PMTU issue nếu PTB phải do ISP phát, gateway không log, counter reset hoặc capture filter chưa đúng. Kiểm đồng thời **DF drop, PTB received, fragment/reassembly counters, tunnel effective MTU, TCP retransmissions và actual packet lengths**; cần biết semantics của counter/vendor và time window.


## 16. Sơ đồ quyết định: tìm ranh giới packet đầu tiên thất bại

~~~mermaid
flowchart TD
    A["Large transfer over VPN stalls"] --> B["Source, destination, route, SA, direction, protocol"]
    B --> C{"Small packet and TCP/HTTP baseline OK?"}
    C -->|No| D["DNS, route/selector, SA, firewall, listener"]
    C -->|Yes| E{"Packet-size threshold is repeatable?"}
    E -->|No| F["Congestion, crypto CPU, queue, backend"]
    E -->|Yes| G["Inner MTU, outer overhead, MSS, DF/PTB tests"]
    G --> H{"PTB/Fragmentation Needed for actual flow?"}
    H -->|Yes| I["Did endpoint receive and act on PTB?"]
    H -->|No or unknown| J["Underlay capture, ACL/filter coverage, gateway counters"]
    I --> K["Measure outer size and drop/reassembly point"]
    J --> K
    D --> L["Competing hypotheses and falsifying tests"]
    F --> L
    K --> L
    L --> M["Approved targeted change, canary, rollback, retest"]
~~~

Sơ đồ không diễn giải “không thấy ICMP” thành bằng chứng **không có ICMP** khi capture/logging chưa đầy đủ. Với IPsec, outer PMTU issue có thể nằm ở ISP/router trước tunnel peer, còn inner error có thể nằm trên LAN/cloud route sau decapsulation.

### 16.1. Thứ tự kiểm một sự cố thực

1. **DNS/IP/route:** app đã chọn đúng FQDN, IP family, source IP, VPN route và traffic selector?
2. **VPN state:** SA/tunnel alive, rekey, BGP route, peer/tunnel ID đúng flow?
3. **Small L4:** TCP SYN/SYN-ACK, UDP handshake, small application probe thành công?
4. **Size boundary:** có ngưỡng packet/data direction lặp lại không?
5. **Inner/outer:** actual IP MTU, MSS advertised, encapsulation overhead, outer WAN PMTU?
6. **Feedback:** ICMP Type 3 Code 4/ICMPv6 Type 2 tới sender/tunnel endpoint không?
7. **Loss location:** source/peer WAN packets và fragment/reassembly/drop counters?
8. **Application:** HTTP 413/429/503, TLS error, proxy queue, crypto CPU có giải thích tốt hơn?
9. **Hậu kiểm:** thay một biến có phạm vi nhỏ và đo tải lớn như trước.

### 16.2. Điều kiện dừng

Nếu app chưa có route tới subnet remote hoặc IPSec traffic selectors không bao phủ flow, **đừng nhảy tới MTU**. Nếu HTTP proxy trả 413 Payload Too Large minh bạch, **đừng thay MSS**. Nếu size threshold và PTB/drop evidence rõ, chuyển sang PMTUD/inner MTU và chỉ sửa đúng chặng.

## 17. Bảng chẩn đoán nhanh

| Dấu hiệu | Giả thuyết | Phép kiểm cụ thể |
| --- | --- | --- |
| Local `ping -M do` trả `message too long` | Local interface/PMTU cache | `ip route get`, tunnel interface MTU, có packet rời host? |
| DF ping lớn timeout, nhỏ OK | PMTU black hole **hoặc** ICMP filter | TCP retrans/packet size, gateway PTB/capture |
| ICMPv4 Type 3 Code 4 kèm MTU nhỏ | IPv4 PMTUD feedback | Quoted packet/flow, gateway adaptation |
| ICMPv6 Type 2 bị deny | IPv6 PMTUD black hole | IPv6 firewall policy, sender PMTU update |
| Fragment đầu tới, fragment cuối mất | Outer/inner fragment filtering | IPv4 MF/offset, ACL, reassembly counters |
| TCP MSS 1460 trong tunnel MTU 1400 | TCP packets có thể oversized | SYN cả hai chiều, actual TCP segments |
| Clamp MSS OK nhưng UDP fail | TCP-only workaround | UDP datagram sizes and MTU per tunnel |
| Chỉ download B→A treo | Reverse direction MTU/policy | B→A MSS, outer PTB, gateway B counters |
| ESP replay/ICV errors tăng | SA/auth/reordering, không tự là MTU | Peer SA logs, crypto errors và fragments |
| Large transfer stalls khi CPU crypto cao | Throughput/PPS/queue, không thuần PMTU | Gateway CPU, queues, no fixed size threshold |
| TCP connect OK nhưng TLS cert verify fail | TLS trust/SNI | TLS error/certificate chain, không MSS |
| HTTP 413 từ proxy | App/proxy size limit | HTTP status, proxy access log, body policy |
| Chỉ thất bại trên mobile 4G | Underlay PMTU/CGNAT/NAT-T policy | Same VPN peer, source context và outer capture |
| Chỉ sau BGP failover | Asymmetric tunnel/route/PMTU | Before/after route/tunnel ID, per-direction tests |
| Host capture thấy TCP packet 64 KB trên 1500-MTU NIC | GSO/TSO offload artifact | Wire capture, NIC offload counters |

## 18. Mười ca chẩn đoán có đối chứng

### Ca A — IPsec NAT-T: tải HTTPS lớn treo nhưng health OK

**Triệu chứng:** VPN site-to-site lên, HTTP `/healthz` 200, download một báo cáo 100 MB bị timeout; upload nhỏ bình thường.

**Bằng chứng:** TCP từ server tới client retransmit khi segment lớn; outer đường B→A bottleneck PMTU 1440, ESP+NAT-T overhead khiến gói vừa inner 1500 vượt underlay. Router gửi ICMP Fragmentation Needed nhưng policy không cho PTB về gateway B. Gateway counters có DF drops cùng thời điểm.

**Kết luận:** khả năng cao **outer PMTUD black hole chiều B→A**, chưa có căn cứ sửa DNS. Sửa ICMP policy theo least privilege và effective tunnel MTU; nếu cần MSS clamp cho TCP theo approval, kiểm SYN/MSS cả hai hướng và transfer lại.

### Ca B — WireGuard remote access qua 4G có PMTU thấp hơn Ethernet

**Triệu chứng:** user dùng WireGuard ở office Ethernet ổn nhưng qua LTE upload dài hay treo.

**Bằng chứng:** outer IPv4 data overhead khoảng 60 B trong kiểu một lớp; LTE/CGNAT underlay PMTU nhỏ hơn đường Ethernet. Inner MTU hiện cao, large UDP encapsulated packets không tới peer, PTB không được sử dụng; HTTP/2 nhỏ vẫn OK.

**Kết luận:** đo **LTE outer PMTU** rồi chọn canary MTU VPN interface có headroom, retest theo đúng mạng/mobile source. Còn phải phân biệt UDP NAT timeout/radio loss; không đổi Ethernet MTU toàn máy.

### Ca C — DF ping lớn thất bại nhưng TCP download lớn khỏe

**Triệu chứng:** `ping -M do -s 1472` timeout, support kết luận MTU tunnel hỏng.

**Bằng chứng:** TCP session có MSS 1300, truyền 1 GB thành công ở tốc độ ổn, không tăng retrans; firewall chặn Echo Request payload lớn hoặc target không reply. Không có correlated VPN PTB/fragment drops.

**Kết luận:** **chưa có bằng chứng MTU gây lỗi ứng dụng**. ICMP Ping có thể bị policy khác; không hạ MSS chỉ vì ping fail.

### Ca D — GRE-over-IPsec làm tăng overhead sau rollout

**Triệu chứng:** trước rollout GRE qua WAN hoạt động; sau thêm IPsec/NAT-T, replication lớn treo.

**Bằng chứng:** inner MTU chưa điều chỉnh dù outer mới có GRE + ESP + UDP/IP + padding; WAN DF drops tăng, gateway PTB counters/outer lengths phù hợp.

**Kết luận:** tính **tổng các lớp encapsulation**, kiểm actual effective MTU trên path, cho phép PTB hợp lệ. MSS clamp có thể giảm TCP packet size nhưng UDP cần packetization riêng; không trừ chỉ GRE 24 B rồi bỏ qua ESP.

### Ca E — Inner IPv6 PMTUD fail, outer IPv4 tunnel khỏe

**Triệu chứng:** IPv4 API qua VPN OK; một gRPC endpoint IPv6 treo khi streaming lớn.

**Bằng chứng:** outer IPv4 ESP khỏe, nhưng IPv6 router sau decapsulation gửi ICMPv6 Packet Too Big Type 2 bị inner firewall chặn. Sender vẫn giữ packet quá lớn; IPv4/TCP không đi chặng IPv6 đó.

**Kết luận:** lỗi **inner IPv6 PTB path**. Sửa allow policy hợp lệ và xác minh source giảm packet size; không tắt IPv6 hay chỉnh toàn bộ IPv4 IPsec MSS.

### Ca F — TCP MSS clamp đặt sai chiều

**Triệu chứng:** sau clamp, upload A→B phục hồi nhưng download B→A vẫn bị retransmit.

**Bằng chứng:** gateway chỉ sửa MSS quảng bá trong **SYN-ACK từ B**, tức giới hạn A gửi tới B; MSS trong **SYN từ A** vẫn 1460 nên B gửi về A lớn. Capture SYN/SYN-ACK trước/sau clamp chứng minh.

**Kết luận:** **sai chiều sửa MSS**. Đặt rule đúng handshake direction dưới approval và test sessions mới, không mong nó sửa connections đang mở hoặc UDP.

### Ca G — Outer IPv4 fragments bị firewall chặn

**Triệu chứng:** TCP với MSS thấp ổn, UDP video datagrams lớn rớt qua VPN.

**Bằng chứng:** outer IPv4 fragmentation ở WAN, fragment đầu có UDP/4500 header đến peer; non-initial fragment thiếu L4 header và bị ACL/fragment policy drop. Peer reassembly failures tăng đúng cửa sổ.

**Kết luận:** issue ở **fragment policy/PMTU/UDP packetization**. MSS clamp không sửa UDP. Không mở all-fragments Internet bừa bãi; áp giới hạn size hoặc policy theo đúng peering/SA.

### Ca H — Crypto CPU bottleneck giả dạng MTU issue

**Triệu chứng:** backup qua VPN chậm khi giờ cao điểm, ping nhỏ thường tốt.

**Bằng chứng:** khi tải cao cả packets 1000–1200 B cũng mất, gateway crypto CPU/accelerator queue saturates, không có size threshold nhất quán; low-load PMTUD/ICMP feedback vẫn hoạt động.

**Kết luận:** **throughput/PPS/crypto capacity**, giảm MTU có thể làm số packet tăng và tệ hơn. Đo gateway CPU/PPS/BPS, queueing và capacity, thay đổi resource có approval.

### Ca I — Hybrid cloud BGP failover chuyển sang tunnel MTU thấp

**Triệu chứng:** on-prem upload lên cloud VM tốt, download cloud→on-prem lỗi sau failover BGP.

**Bằng chứng:** B→A route chuyển tunnel 2 có lower underlay PMTU/selector/policy; cloud VM TCP retrans chỉ chiều trả về. Ping từ management IP gateway lại qua tunnel 1 vì source khác.

**Kết luận:** phải đo **đúng per-flow route/tunnel ID và một chiều B→A**, PTB/quota/policy trên tunnel 2. Không lấy gateway management ping để chứng minh đường ứng dụng.

### Ca J — HTTP 413 bị nhầm thành lỗi phân mảnh

**Triệu chứng:** POST 1 MB thành công, POST 50 MB bị từ chối; nhân viên định chỉnh VPN MSS.

**Bằng chứng:** client nhận HTTP 413 Payload Too Large, proxy log ghi giới hạn request body 10 MB, TCP retrans/ESP drops bình thường.

**Kết luận:** **application/proxy policy**, không là packet-size MTU failure. Muốn tăng giới hạn body phải theo contract/security approval, không thay mạng.

### 18.1. Hai lỗi có thể đồng thời tồn tại

Một đường VPN có thể vừa bị PMTUD black hole khi outer quá lớn, vừa crypto CPU cao khi nhiều flows. Chia observations theo **source/dest, direction, tunnel, packet size, request ID, time window**. Một canary MSS thành công cho một TCP flow không chứng minh mọi ứng dụng/UDP/route đã được sửa.

## 19. Mười bài tập thực hành và hướng giải

### Bài 1 — Tính inner MTU và TCP MSS cho WireGuard

**Đề:** Underlay IPv4 PMTU 1480 B. Một lớp WireGuard UDP data outer IPv4 có overhead 60 B; inner traffic IPv4/TCP không options. Hãy tính inner MTU và MSS lớn nhất theo mô hình.

**Hướng giải:**

\[
MTU_{\mathrm{inner}}=1480-60=1420\ {\rm B}
\]

\[
MSS_{\mathrm{inner\ IPv4/TCP}}=1420-20-20=1380\ {\rm B}
\]

Đây là số **lý thuyết cho path đang đo**; để triển khai cần xác minh outer encapsulation, PMTU biến đổi và headroom. Không dùng 1380 như mặc định mọi ESP VPN hoặc khi outer IPv6.

### Bài 2 — Đổi Linux/Windows ping payload thành IP packet size

**Đề:** Linux `ping -4 -M do -s 1402` và Windows `ping.exe -4 -f -l 1402`. Giả sử IPv4 header 20 B, ICMP header 8 B. Packet IPv4 dài bao nhiêu?

**Đáp án:** \(1402+20+8=1430\) B. Tham số `-s` trên Linux/`-l` trên Windows trong bài này chỉ độ dài **ICMP data**, không phải MTU. Nếu reply fail, kiểm local `message too long`, peer Echo policy, PTB/capture; không tuyên bố đường PMTU=1429 chỉ dựa một timeout.

### Bài 3 — Phân biệt outer IPv6 và inner IPv6

**Đề:** Underlay PMTU 1500 B, WireGuard data outer IPv6 overhead 80 B, inner IPv6/TCP thường có IPv6 header 40 và TCP header 20. Tính inner MTU và TCP MSS.

**Giải:** \(1500-80=1420\) B inner MTU; \(1420-40-20=1360\) B MSS. Nếu outer IPv4 overhead 60 B nhưng inner IPv6 vẫn giữ, inner MTU thành 1440 và MSS 1380 B. **Outer/inner family là hai biến độc lập**.

### Bài 4 — Tính IPv4 fragment sizes

**Đề:** IPv4 packet tổng 1500 B, header 20 B, DF=0, đi qua link MTU 1400 B, IPv4 header không options. Cần bao nhiêu fragments nếu router chia tối đa hợp lệ?

**Giải:** Original payload \(1500-20=1480\) B. Fragment non-final có payload bội 8: \(\lfloor(1400-20)/8\rfloor\times8=1376\) B. Fragment 1 dài \(1376+20=1396\) B, MF=1; fragment 2 payload \(1480-1376=104\) B, tổng \(104+20=124\) B, MF=0. **Hai fragments**, cả hai phải đến nơi reassembly; mất fragment 2 hỏng toàn datagram. Ví dụ không bao gồm IP options.

### Bài 5 — Không cộng sai overhead IPsec NAT-T

**Đề:** Underlay PMTU 1460 B, một mẫu packet ESP NAT-T có overhead đo được khoảng 70 B. Inner IPv4/TCP không options. Tính mục tiêu kích thước sơ bộ.

**Đáp án:** Inner packet \(\leq1460-70=1390\) B, MSS sơ bộ \(\leq1390-40=1350\) B. **70 B là số đo giả định của mẫu**, có thể thay theo padding/transform, outer IP family và tunnel stacking. Phải kiểm real SA/gateway/capture và headroom, không áp toàn bộ IPsec flows một cách cứng nhắc.

### Bài 6 — Nêu chính xác chiều MSS clamp

~~~text
Client A -> Server B: SYN advertised MSS 1460
Server B -> Client A: SYN-ACK advertised MSS 1320
A uploads to B: OK
B downloads to A: stalls when packets are large
~~~

**Hỏi:** option nào quyết định B có thể gửi payload tối đa bao nhiêu tới A?

**Đáp án:** MSS trong **SYN do A quảng bá** giới hạn payload TCP B gửi tới A. MSS 1320 trong SYN-ACK của B giới hạn A gửi tới B. Nếu path B→A có inner MTU nhỏ, phải kiểm/điều chỉnh A-advertised MSS đúng hướng với approval. Những TCP sessions đang established không được negotiation lại MSS chỉ bằng sửa rule.

### Bài 7 — Vì sao PTB không tới ứng dụng?

~~~text
WAN gateway A sends ESP-in-UDP outer packet 1490 B
ISP outgoing link MTU 1430 B
Router emits ICMP IPv4 Type 3 Code 4 to public outer source
Client inner IP 10.10.1.20 never sees this ICMP
~~~

**Đáp án:** PTB là phản hồi về **outer packet** và gửi đến **public source/tunnel endpoint**, không nhất thiết gửi thẳng tới inner client. Gateway cần nhận, điều chỉnh outer packetization/inner MTU hoặc phản ánh giới hạn; kiểm WAN ACL/NAT/PTB và tunnel interface, không yêu cầu client chỉ nhìn thấy ICMPv4 từ ISP mới gọi PMTUD hoạt động.

### Bài 8 — Phân biệt size black hole với crypto overload

**Kịch bản A:** low-load, packet <= 1360 B ổn, packet > 1400 B liên tục drop, WAN PTB bị lọc; TCP retransmit lớn.

**Kịch bản B:** cả 1000 B và 1400 B đều loss khi 95% crypto CPU, low-load đều tốt.

**Đáp án:** A ủng hộ **PMTU threshold/black hole**, cần outer MTU/PTB evidence. B ủng hộ **gateway throughput/CPU/queue**, hạ MTU có thể làm PPS tăng và xấu hơn. Không dựa vào file size để xếp hai loại giống nhau.

### Bài 9 — Chọn capture đúng lớp

**Đề:** Inner TCP flow `10.10.1.20:53000→10.30.2.40:443`, outer VPN flow `198.51.100.10:4500→203.0.113.20:4500`; engineer lọc `tcp port 443` trên WAN physical NIC và không thấy packets.

**Đáp án:** WAN chỉ thấy **ESP-in-UDP outer** đã mã hóa, inner TCP port 443 không lộ. Capture outer UDP/4500 và ICMP PTB trên WAN, còn inner TCP/443 ở LAN/VM. Đối chiếu time/tunnel SPI/seq/counters và inner TCP retrans, không nói “không có traffic VPN” từ filter sai lớp.

### Bài 10 — Thiết kế phép thử không làm gián đoạn mạng doanh nghiệp

Một site-to-site IPsec VPN nối on-prem tới cloud. Health API HTTP 200, báo cáo 50 MB download timeout, có hai tunnel với BGP failover, user muốn giảm tất cả interfaces MTU ngay.

**Hướng giải gồm 14 bước:**

1. Ghi incident time, source IP/namespace, URL, actual server IP/port và HTTP direction.
2. Xác minh DNS/Host/TLS status và proxy path của app.
3. Đọc route/traffic selectors/BGP table, **tunnel thực chọn** cho hướng A→B và B→A.
4. Thu gateway IKE/SA status, rekey events, crypto CPU và interface counters.
5. Ghi actual inner/outer MTU và encapsulation layers (ESP/NAT-T/GRE, IPv4/6).
6. Đọc TCP SYN/MSS hai hướng, `ss -ti` retrans/RTO trên đúng socket.
7. Tái hiện GET small và medium với cùng endpoint/source/time.
8. Dùng DF/PMTUD probes tăng dần có quyền, ghi cả timeout lẫn explicit PTB.
9. Capture inner TCP ở source và server, có snaplen/count giới hạn.
10. Nếu quyền cho phép, capture outer ESP/UDP và ICMP trên cả tunnel peers.
11. So gateway PTB/DF/fragment/reassembly counters theo delta trong cửa sổ.
12. Đặt H1 MTU black hole và H2 backend/crypto queue có phép đo bác bỏ.
13. Đề xuất một canary scoped MTU/MSS/ICMP rule **sau** khi có approval/rollback; không đổi toàn site.
14. Đo lại download, upload, 10+ transfer samples, TCP retrans, proxy/app latency và những traffic UDP khác.

**Không đạt** nếu chỉ viết “thử ping, xóa SA, tắt firewall, giảm MTU 1300 cho mọi VPN”.

## 20. Công cụ bổ trợ và giới hạn quan sát trên Windows/hybrid cloud

### 20.1. Windows xem interface MTU, route và TCP

~~~powershell
# Lệnh đọc, chạy trên đúng máy/source VPN đang lỗi
Get-NetIPInterface |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, NlMtu, InterfaceMetric, ConnectionState

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Test-NetConnection -ComputerName internal.example.test -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port` chứng minh TCP connect trong ngữ cảnh test, **không đo PMTU/TLS/HTTP data lớn**. Với Windows built-in tracing, kiểm phiên bản/capability/permissions trước khi thu ETW: ví dụ `netsh trace show scenarios` và `pktmon help` là discovery; bật capture có thể tạo ETL/pcap chứa dữ liệu nhạy cảm và yêu cầu quyền admin, nên cần approval, giới hạn thời gian/dung lượng và dừng trace sau tái hiện.

### 20.2. Linux xem tunnel/link, SA và route

~~~bash
# Chỉ đọc interface/link/route theo đúng host/netns
ip -d link show
ip -4 route get 10.30.2.40
ip -6 route show
ss -tni dst 10.30.2.40

# Nếu quản trị Linux IPsec XFRM và có quyền: read-only
sudo ip xfrm state list
sudo ip xfrm policy list
~~~

`ip xfrm state` có thể hiển thị peer addresses, SPI, algorithms và keys/security metadata trên một số OS/privilege; **không sao chép nguyên output vào ticket công khai**. Với strongSwan/Libreswan hoặc vendor gateway khác, trạng thái SA và counters qua công cụ riêng; đừng suy một server Linux không có XFRM SA nghĩa toàn site không có IPsec nếu tunnel nằm ở appliance/cloud gateway.

### 20.3. Cloud managed VPN không có tcpdump bên trong gateway

Trên managed VPN của cloud provider, dữ liệu có thể là tunnel status, route/BGP events, bytes/packets/error counters, provider logs và cloud VM captures. **Không tự giả định packet mirroring ở VM cho thấy outer ESP**: nếu encryption termination nằm trong managed service, VM thường chỉ thấy inner traffic. Ghép on-prem WAN capture với cloud-side VM app/transport evidence và tunnel metrics có cùng UTC window.

### 20.4. Docker/Kubernetes Pods trên VPN hybrid

Một Pod/VM có thể có inner overlay MTU (CNI VXLAN/Geneve), node SNAT/route và site-to-site IPsec ở chặng tiếp. Gói 1500 IP trên Pod overlay có thể bị chồng **overlay UDP + cloud VPN ESP/NAT-T**, vượt underlay. Không mặc định giảm Pod MTU là giải pháp nếu cloud CNI đã quản lý packetization. Chọn các điểm Pod veth, node underlay và on-prem gateway với CNI/platform owner, ghi **inner/outer at each layer**. Kubernetes Service ClusterIP health OK vẫn chưa chứng minh cross-VPN data large path.

## 21. Quy trình xử lý sự cố trong một cửa sổ có kiểm soát

### Giai đoạn 1 — Bảo quản bằng chứng trước thay đổi

Ghi exact error, business impact, request direction, source/target IP, route/tunnel, BGP/SA state, MTU/MSS, counters, CPU và **mốc UTC/timezone**. Với client remote-access, ghi Wi-Fi/4G, VPN adapter và public underlay route; với site-to-site ghi tunnel peer/selector/vti.

### Giai đoạn 2 — Tìm packet size threshold

Chọn server/endpoint test được phép, kiểm ICMP nhỏ và DF lớn, thử vài kích thước tăng dần; không sử dụng unbounded flood. Đồng thời đo TCP large transfer và retransmissions để loại trường hợp ICMP bị block riêng. Nếu có IPv6, kiểm ICMPv6 PTB riêng. **Không khẳng định MTU từ một timeout đơn lẻ**.

### Giai đoạn 3 — So chiều và ranh giới

Đặt P1 source inner, P2 source gateway WAN, P3 peer WAN, P4 destination inner (đổi thành provider metrics nếu managed service). So packet lengths, PTB, fragments, TCP ACK/retrans, gateway counters; kiểm các điểm missing và coverage. Với proxy L7 tạo connection mới, dùng request ID, không ghép TCP seq qua proxy.

### Giai đoạn 4 — Phân biệt congestion, crypto, PMTU và ứng dụng

MTU size threshold ổn định/DF PTB/drop khác CPU crypto saturation (tải cao mọi cỡ). HTTP 413/429/503 khác silent timeout; TLS certificate verify failure khác PTB. Kiểm routes và app error strings trước. Tìm **điểm cuối cùng đã nhận đúng flow** và **điểm đầu tiên có bằng chứng fail**.

### Giai đoạn 5 — Remediation nhỏ nhất, rồi retest hai chiều

Sau phê duyệt, chọn một thay đổi nhắm đúng nguyên nhân: PTB allowance, tunnel effective MTU, TCP MSS clamp scoped, UDP app datagram sizing, overlay reconfiguration hoặc gateway capacity/policy. Có canary và rollback; đo lại cùng source/route/protocol/Host/SNI, file size và tải. Nếu thay đổi kéo theo SA restart/reconnect, ghi đó là **biến phụ** khiến causal inference có giới hạn.

## 22. Thay đổi MTU, MSS, ICMP và fragmentation: lựa chọn theo bằng chứng

### 22.1. Ma trận quyết định remediation

| Bằng chứng đã xác minh | Biện pháp ưu tiên cân nhắc | Rủi ro và điều kiện |
| --- | --- | --- |
| Inner effective MTU cao hơn underlay PMTU trừ VPN overhead | Điều chỉnh **tunnel interface MTU** hoặc packetization tại đúng điểm | Thay nhiều flows, throughput/PPS, IPv6 minimum và rollback |
| TCP SYN quảng bá MSS quá cao so với inner path | **TCP MSS clamping scoped** theo chiều và tunnel | Chỉ sessions mới/TCP, không sửa UDP; tính IPv4/IPv6 |
| ICMP PTB hợp lệ bị firewall chặn | Cho phép **related ICMP Frag Needed / Packet Too Big** đúng trust boundary | Không mở all ICMP; cần chống spoof, quoted flow validation |
| UDP app datagrams quá lớn | Giảm UDP datagram payload hoặc dùng app-layer segmentation/PLPMTUD | Ảnh hưởng ứng dụng, throughput, loss/reorder |
| Outer fragments bị ACL/NAT drop | Tránh outer fragmentation bằng MTU hợp lệ; hoặc sửa đúng fragment policy | Không mở arbitrary fragments toàn Internet |
| GRE+ESP+overlay cộng overhead | Điều chỉnh **full-stack** effective MTU, không chỉ một tunnel | Đồng bộ cả chiều, overlay/underlay, PMTU |
| Gateway crypto CPU/PPS quá tải | Capacity, crypto offload, queue/shaping, traffic distribution | MTU thấp hơn có thể tăng PPS |
| SA rekey/DPD/NAT-T idle state issue | Điều tra timers/peers/SA compatibility | MTU/MSS clamp không sửa rekey |
| HTTP proxy 413/429/503 | HTTP/backend policy/capacity, ứng dụng | Không thay VPN chỉ vì body lớn |
| Inner IPv6 PMTUD bị chặn | ICMPv6 PTB allowance và route verification | Không tắt toàn IPv6/ND |
| Asymmetric tunnel routing/PMTU | Route/BGP/SD-WAN path + per-direction MTU | Tránh failover/downtime ngoài kế hoạch |

**MSS clamping có thể là mitigation, không phải bằng chứng root cause tự động.** Một rule MSS mới chỉ tác động sessions mới và chỉ TCP; nó có thể che việc PTB vẫn bị chặn và UDP tiếp tục lỗi. Cần có kế hoạch sửa PMTUD/underlay đúng nguyên nhân.

### 22.2. Không làm các thao tác này như phép thử đầu tiên

~~~text
Do not perform without approved change and evidence preservation:
- Set MTU=1200 on all corporate interfaces
- Disable all firewalls/ICMP filtering
- Ignore IPv6 PMTUD or disable IPv6 enterprise-wide
- Clear/restart all IPsec SAs or VPN tunnels
- Flush conntrack/state tables
- Restart all SD-WAN/VPN gateways during production
- Disable encryption, authentication or replay protection
- Turn off NIC offloading globally to “fix oversized pcap packets”
- Force packet fragmentation without examining middlebox policies
- Run unlimited ping floods or transfer huge datasets to SaaS
~~~

Các thao tác ấy có thể đổi đồng thời routes, SA, PMTU caches, TCP sessions và firewall state, khiến kết quả “sau reset hết lỗi” **không chứng minh được nguyên nhân**.

### 22.3. Điều kiện thay đổi và rollback cụ thể

Trước mỗi remediation, ghi:

- Owner của tunnel, WAN, firewall và application; approver/bảo mật;
- Source/destination/traffic selectors/VPN peer và **hướng truyền** chịu ảnh hưởng;
- Effective inner/outer MTU và MSS hiện hành; thêm overhead do GRE/VXLAN/ESP/NAT-T;
- Có đang mang IPv6/UDP/QUIC/gRPC/voice traffic không;
- Nếu IPsec SA reconnect, có BGP flap/HA failover/connection loss không;
- Chỉ số trước/sau: packet-size threshold, retransmissions, PTB, fragment/reassembly, file transfer goodput, HTTP errors/latency, CPU/PPS;
- Canary scope và điều kiện abort/rollback;
- Tác động với các dịch vụ sử dụng cùng VPN gateway nhưng MTU/protocol khác.

Một change tốt không cần lập tức làm “toàn mạng xanh”; nó xác minh **một giả thuyết** với phép thử có thể lặp lại.

### 22.4. Đo trước–sau ở cùng điều kiện

~~~text
BEFORE:
  UTC time window / local offset:
  source IP/interface, destination IP and TCP/UDP port:
  route/SA/tunnel ID, underlay outer peer and ISP:
  inner/outer IP families and MTUs, gateway overhead:
  TCP SYN MSS both directions:
  accepted DF ICMP sizes and exact error strings:
  packet captures PTB/fragment/reassembly/retrans:
  HTTPS/gRPC object sizes, status, p50/p95/p99/throughput:

CHANGE:
  owner, approval, exact object/rule/value:
  expected impact and rollback path:
  incidental SA restart/route change, if any:

AFTER:
  same source/tunnel/destination/protocol/load:
  new TCP sessions and both directions:
  large TCP upload/download, UDP app test:
  PTB, drop/reassembly, packet sizes, retrans:
  gateway crypto CPU, PPS/BPS, app success:
  unexpected changes to other applications:
~~~

Nếu đích CDN/server, ISP route hoặc BGP tunnel đã thay giữa hai cửa sổ, ghi đó là **confounding variable**; không tuyên bố giảm MSS chắc chắn là nguyên nhân cải thiện nếu thực tế traffic chuyển WAN path khác.

## 23. Hai mươi lăm ngộ nhận phổ biến trong điều tra VPN MTU

| Ngộ nhận | Điều đúng cần kiểm |
| --- | --- |
| “Ping nhỏ thành công nghĩa VPN data path ổn.” | Kiểm đúng packet size, app protocol và hướng |
| “Một ping lớn timeout chứng minh MTU=ngưỡng thấp hơn 1.” | ICMP filtering/rate-limit/local PMTU và capture |
| “Ping -s 1400 là packet IP 1400 B.” | Với ICMPv4 thường cộng IPv4 20 + ICMP 8 B |
| “MTU 1500 nghĩa TCP MSS 1500.” | IPv4/TCP thường MSS 1460, chưa kể tunnel |
| “File lớn 100 MB cần packet 100 MB.” | TCP phân đoạn ứng dụng thành nhiều packets |
| “WireGuard overhead 60 B trên mọi giao thức/đường.” | Outer IPv4/IPv6, layer stacking thay overhead |
| “ESP NAT-T overhead không phụ thuộc cipher/padding.” | Xem transform, IV/tag/trailer, outer family |
| “IPsec ESP là TCP/50.” | ESP native là IP protocol 50, NAT-T thường UDP/4500 |
| “IKE UDP500 lên nghĩa ESP data lớn đi được.” | Control/data paths và packet sizes khác |
| “IPv6 router sẽ fragment oversized packet giống IPv4.” | IPv6 routers phát PTB; source xử lý fragmentation |
| “Chặn toàn ICMP là cách bảo mật không ảnh hưởng data.” | PMTUD/ND có thể hỏng |
| “PTB outer phải được inner client nhìn thấy nguyên.” | Outer PTB về VPN gateway, cần adaptation/reflection |
| “Một tunnel MTU value là PMTU thực của mọi underlay flows.” | ISP/ECMP/SD-WAN và direction có thể khác |
| “Upload OK nghĩa download phải OK.” | A→B/B→A asymmetric routes/PMTU/MSS |
| “MSS trong SYN từ B quyết định B gửi dữ liệu cỡ nào.” | MSS trong SYN từ A giới hạn B gửi tới A |
| “MSS clamp sửa được UDP video, QUIC.” | Không có TCP SYN/MSS trong UDP |
| “Rule clamp mới sửa tất cả established sessions.” | MSS option ở handshake; cần test TCP sessions mới |
| “Giảm MTU càng thấp càng an toàn và nhanh.” | Tăng PPS/CPU/overhead, giảm hiệu quả |
| “Packet 64KB trong host tcpdump nghĩa wire MTU 64KB.” | GSO/TSO/GRO offload artifact |
| “WAN capture không thấy TCP/443 nghĩa không có app traffic.” | Outer ESP/UDP mã hóa inner packet |
| “Fragment đầu tới là cả UDP datagram tới.” | Reassembly cần tất cả fragments |
| “ESP replay failure luôn do MTU.” | SA/reordering/replay/crypto cũng có thể |
| “TCP retransmissions tăng luôn do MTU.” | Congestion, queue, packet loss, server ACK path |
| “HTTP 413 là NAT/MTU lỗi.” | HTTP proxy/application body limit |
| “VPN gateway CPU 100% thì giảm MTU sẽ giúp.” | Packets/s và crypto cost có thể tăng |
| “Sau restart VPN hết lỗi nghĩa PMTU đã được sửa.” | Routes/SA/NAT/cache/flows cũng được reset |
| “MSS clamp thành công nghĩa không cần sửa PTB.” | UDP/IPv6/control-plane vẫn có thể phụ thuộc PTB |
| “Managed cloud VPN có thể tcpdump outer ESP từ mọi VM.” | Gateway managed có data plane ngoài VM |
| “VPN routing tới một prefix nghĩa probe từ mọi source đều qua đó.” | Selectors, source route/policy, split tunnel |
| “Một vài HTTP 200 sau change chứng minh hết lỗi lớn.” | Cần large payload/two directions/replicas và độ tin cậy |

## 24. Mẫu báo cáo điều tra MTU/fragmentation có thể bàn giao

~~~text
INCIDENT ID, severity, owner, UTC/local time window:
User symptom exact, business impact, first-bad/last-good:
Application type, URL/Host/SNI, protocol TCP/UDP/QUIC/gRPC:
Client/source IP, interface/netns/VPN type, access ISP:
Destination IP, route/selector and exact tunnel/SA ID:
Site-to-site or remote-access; split vs full tunnel:
Path and return-path BGP/SD-WAN route/ISP and recent changes:
Inner IPv4/IPv6 and outer IPv4/IPv6, source/destination tuple:
Inner interface MTUs; outer underlay PMTU each direction:
Encapsulation: ESP transport/tunnel, NAT-T, GRE, WG, overlay:
Cipher/ESP overhead including variable pad/tag if known:
Calculated effective inner MTU and measured thresholds:
TCP SYN and SYN-ACK MSS at both sides, clamp rules/scope:
Linux/Windows ping command, payload and IP total length:
Result exact: reply, local too-long, PTB or timeout:
IPv4 DF, fragmentation MF/offset, IPv6 PTB Type 2:
Inner captures client/server: timings, ACK/retrans/RTO:
Outer captures WAN peers: ESP/UDP sizes, PTB, fragments:
Capture interface/namespace, filters, snaplen/drops:
Gateway stats: DF/PMTU drop, reassembly, ESP replay/ICV:
Tunnel health: SA state/DPD/rekey, route/BGP transitions:
Gateway CPU/crypto queue/PPS/BPS, NIC drops and load:
TLS cert/HTTP status, proxy limits, app backend logs:
Small HTTP and large HTTP transfer outcomes each direction:
UDP/QUIC packet-size results, not inferred from TCP MSS:
Clock synchronization, logging/permission/sampling limitations:
Last confirmed good boundary and first failing boundary:
Hypothesis H1; supporting and falsifying test:
Hypothesis H2; supporting and falsifying test:
Conclusion VERIFIED / LIKELY / UNKNOWN and missing evidence:
Proposed change, owner, approval, canary/rollback/impact:
Before/after same path/protocol/load/size, sample counts:
Follow-up owner, monitoring, storage/redaction/retention:
~~~

### 24.1. Ví dụ kết luận có chứng cứ mạnh

> “Trong khoảng 09:31–09:38 UTC, lưu lượng HTTPS download từ site B về site A qua tunnel IPsec NAT-T số 2 có TCP retransmissions tăng khi inner packet vượt một ngưỡng. Capture WAN phía gateway B cho thấy outer packet vượt underlay PMTU, router gửi ICMP Fragmentation Needed Type 3 Code 4, nhưng thiết bị chưa sử dụng hiệu quả phản hồi để điều chỉnh packetization. Sau khi sửa ACL cho PTB hợp lệ trong canary và đo lại đúng tunnel, large download và TCP retransmissions phục hồi. Kết luận **outer PMTUD failure có bằng chứng trực tiếp**, cần kiểm thêm mọi flows UDP/IPv6 trước khi mở rộng thay đổi.”

### 24.2. Ví dụ khi chưa đủ bằng chứng

> “Small HTTP OK và large HTTP timeout, nhưng pcap hiện chỉ thu tại client, không có capture WAN hoặc gateway fragment/DF counters; ICMP Echo lớn bị timeout. Chưa thể phân biệt PMTUD black hole, proxy application timeout và gateway crypto load. Kết luận **LIKELY MTU-related nhưng chưa VERIFIED**. Bước tiếp theo: lấy SA/tunnel route chính xác, gateway underlay PTB/counters và server-side TCP trace trong cùng cửa sổ; chưa thay MTU toàn mạng.”

Một báo cáo trung thực phải nói rõ những nguồn **chưa đo được**. Tên công cụ không thay thế độ chắc chắn của chứng cứ.

## 25. Tổng kết: kiểm packet path trước khi chỉnh tunnel MTU

- **MTU giới hạn IP packet theo chặng, MSS giới hạn TCP payload**, còn tệp lớn bị chia thành nhiều packet. Phân biệt interface MTU, path MTU và effective inner/outer tunnel MTU.
- **VPN encapsulation tạo overhead**: ESP, NAT-T, WireGuard, GRE và overlay chồng lớp phải được tính theo kiến trúc thật, không lấy một số cố định cho mọi cipher/outer IP family.
- **IPv4 DF=1 cần ICMP Fragmentation Needed nếu gói vượt MTU**, IPv6 routers dùng **ICMPv6 Packet Too Big** và không fragment ở router. Chặn thông điệp điều khiển cần thiết có thể tạo **PMTUD black hole**.
- **Ping DF theo kích thước là phép thử có điều kiện**, không đủ một mình. Linux/Windows payload size phải cộng IP+ICMP headers và kiểm packet thực có rời source hay không.
- **Inner/outer captures khác nhau**: WAN chỉ thấy encrypted ESP/UDP và có thể không nhìn TCP/HTTP; đánh giá fragment/reassembly, PTB và đúng tunnel peers. Offloading có thể làm host captures trông oversized.
- **TCP MSS clamping có thể giảm kích thước packets của TCP sessions mới** nếu đặt đúng chiều và tunnel; không xử lý UDP/QUIC hoặc ICMP và không sửa mọi nguyên nhân underlay PMTU.
- **Kiểm cả hai chiều và đúng source/route/SA**, nhất là với BGP failover, VPN remote access qua 4G, GRE-over-IPsec và hybrid cloud managed gateways.
- **Large transfer failure không mặc định là MTU**: crypto CPU/PPS, queue loss, SA rekey, NAT idle, TLS certificate, HTTP 413/429/503 và backend timeout đều có thể biểu hiện gần giống.
- **Remediation phải hẹp, có approval, canary, rollback và phép đo trước/sau**. Không reset VPN, tắt firewall hoặc hạ MTU toàn site để đoán.
- **Nêu mức tin cậy của kết luận** và nguồn chứng cứ thiếu: capture, PTB, retrans, IPsec counters, HTTP timings, route/tunnel timeline và giới hạn logging.

**Nguyên tắc cuối:** trước khi sửa MTU hay MSS của VPN, hãy trả lời **“gói inner kích thước bao nhiêu, được đóng gói thêm overhead nào, đi qua outer path MTU bao nhiêu, ở chiều nào và có thông báo PTB/fragment/reassembly hoặc TCP retransmissions tại ranh giới nào chứng minh thất bại?”**. Khi xác định được ranh giới đầu tiên hỏng, mới thay đúng cấu hình và chứng minh hiệu quả bằng tải lớn, hai chiều và các giao thức liên quan.