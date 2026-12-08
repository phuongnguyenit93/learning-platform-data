# Chọn vị trí bắt gói theo giả thuyết và đoạn đường cần quan sát

## 1. Vì sao bắt được hàng nghìn packet vẫn chưa tìm ra lỗi?

Một ứng dụng qua VPN truy cập `https://api.example.test/orders` lúc nhanh lúc timeout. Kỹ thuật viên bắt gói ở máy ứng dụng, thấy nhiều TCP retransmission, rồi kết luận “mạng WAN mất gói”. Nhóm mạng bắt ở cổng Internet của gateway, không thấy retransmission như vậy, nên kết luận “máy ứng dụng bị lỗi”. Một người khác bắt trên backend, không thấy HTTP request trong giai đoạn lỗi, bèn cho rằng “firewall đã chặn”.

Cả ba suy luận đều thiếu một câu hỏi: **điểm bắt gói nằm trước hay sau ranh giới nghi vấn, đang nhìn vào kết nối nào, theo chiều nào và điều gì sẽ được quan sát tại đó nếu giả thuyết đúng?**

Khi đường đi gồm client → VPN → NAT → firewall → load balancer → reverse proxy → backend, capture ở mỗi điểm nhìn thấy **những phiên kết nối, IP/port, lớp mã hóa và thời điểm khác nhau**. Không thấy packet ở backend không tự chứng minh firewall chặn: proxy có thể trả response ngay, backend có thể là replica khác, hoặc filter capture đang bỏ lỡ luồng. Thấy packet lớn ở host cũng không chứng minh frame lớn được phát lên dây vì có **GSO/TSO/GRO**.

Bài thuộc chương **Bắt gói tin** của module **NETWORK_TROUBLESHOOTING**: rèn cách chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP/routing, TCP, TLS, HTTP, UDP/QUIC. Trọng tâm là **thiết kế phép quan sát theo giả thuyết**: chọn đúng điểm capture, đo, đối chiếu log và thu hẹp vị trí sự cố, thay vì thay cấu hình theo phỏng đoán.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi thực tế và đặt **điểm bắt gói trước/sau từng ranh giới nghi vấn**.
2. Lập **giả thuyết có thể bác bỏ**, dự đoán packet nào phải xuất hiện và packet nào không thể thấy ở mỗi điểm.
3. Phân biệt capture trên client, NIC vật lý, VPN, NAT/firewall, load balancer L4, proxy L7/TLS terminator, container/pod và backend.
4. Dùng `tcpdump`, `tshark`/Wireshark và BPF capture filter hợp lý, không để filter làm mất bằng chứng.
5. Đối chiếu **original và translated 5-tuple**, hướng request/reply, TCP SYN/SYN-ACK/RST, DNS response, ICMP error, TLS handshake và các dấu hiệu QUIC.
6. Nhận biết giới hạn do mã hóa, offload, SPAN/TAP, sampling, drop khi capture, clock skew, route bất đối xứng hoặc ECMP.
7. Xây một kế hoạch thực hành có phạm vi, thời gian, giới hạn dữ liệu, điều kiện dừng và mẫu báo cáo có thể bàn giao.

> **An toàn và dữ liệu ví dụ:** `api.example.test`, `app.example.test`, các địa chỉ trong `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` chỉ dùng minh họa. IP `10.20.0.0/16` tượng trưng mạng nội bộ. Chỉ bắt traffic trên hệ thống được cấp quyền; packet capture có thể chứa IP, cookie, thông tin xác thực và nội dung riêng tư. Không bật promiscuous mode, port mirror, khóa giải mã TLS hay ghi full payload trái chính sách.

## 2. Điểm bắt gói là một phép đo, không phải vị trí đứng xem tùy ý

Mọi kế hoạch bắt gói cần trả lời **năm câu hỏi** trước khi mở công cụ:

| Câu hỏi | Ví dụ câu trả lời tốt | Nếu bỏ qua |
| --- | --- | --- |
| **Triệu chứng nào?** | “5/20 lần TCP connect tới API timeout qua VPN lúc 14:05–14:10” | Bắt toàn bộ traffic rồi không biết tìm gì |
| **Giả thuyết nào?** | “SYN rời VPN gateway nhưng SYN-ACK bị chặn ở firewall đường về” | Một packet bất kỳ cũng bị gọi là bằng chứng |
| **Ranh giới nào?** | “WAN egress của VPN và ingress của firewall sau NAT” | Capture ở chỗ không thể quan sát sự cố |
| **Dấu hiệu dự kiến?** | “Cùng flow thấy SYN ở A, SYN tới B; SYN-ACK có ở B nhưng không có ở A” | Không phân biệt lỗi đi và lỗi về |
| **Cách kết luận?** | “Ghép 5-tuple sau NAT, timestamp và counter drop đúng rule” | Suy quá mức từ thiếu packet đơn lẻ |

**Ranh giới quan sát** là nơi một thành phần có thể **nhận, đổi, chặn, chuyển tiếp hoặc kết thúc** lưu lượng: NIC, switch, NAT, ACL, tunnel, LB, TLS terminator, ingress, service mesh hoặc ứng dụng.

### 2.1. Định nghĩa bằng chứng trước khi bắt

Ví dụ giả thuyết H1:

> “Firewall F chặn TCP SYN từ subnet A tới `203.0.113.30:443`.”

Những quan sát dự kiến nếu H1 đúng:

- **Trước F**: SYN tương ứng xuất hiện.
- **Sau F**: SYN **không** xuất hiện ở đúng egress, trong điều kiện đã xác minh interface/route/filter.
- **Trên F**: counter/log drop có rule và flow phù hợp thời gian.
- **Ở server**: có thể không thấy SYN nếu không có đường khác.

Nếu SYN **đã thấy sau F** với tuple phù hợp, H1 “F chặn SYN đó” yếu đi; điều tra chiều về, hop kế tiếp hoặc lỗi ở tầng cao hơn. Không thay rule chỉ từ timeout phía client.

### 2.2. Bắt một phía và hai phía khác nhau thế nào?

Một capture phía client có thể chứng minh **client phát SYN**, nhưng không tự xác định SYN bị rơi ở đoạn nào. Nếu thêm capture sau router R, có thể thu hẹp:

~~~mermaid
flowchart LR
    C["Client<br/>Capture A"] --> R["Router / Firewall<br/>Capture B trước"]
    R --> X["Capture C sau"]
    X --> S["Server<br/>Capture D"]
    R -. "ACL/NAT/routing" .-> X
~~~

Khi thấy packet ở A và B nhưng không thấy C, hãy kiểm tra **thiết bị giữa B/C**; nếu C có packet nhưng D không, chuyển ranh giới nghi vấn sang đoạn **C→D**. Các phép so phải đảm bảo đúng interface, direction, flow translation và đồng hồ. **Không thấy ở C chưa tự chứng minh drop** nếu mirror không hoạt động hoặc filter sai.

## 3. Vẽ đường đi thật trước khi chọn capture point

Một request đến dịch vụ có thể qua nhiều **kết nối độc lập**:

~~~mermaid
flowchart LR
    A["Máy người dùng<br/>10.20.1.12"] --> B["VPN gateway<br/>inner/outer tunnel"]
    B --> C["Egress NAT + firewall<br/>198.51.100.20"]
    C --> D["Edge / L4 LB<br/>203.0.113.30"]
    D --> E["L7 proxy<br/>TLS termination"]
    E --> F["Backend pod<br/>10.40.2.21"]
    F --> G["Database/cache"]
~~~

Không nên giả định con đường tuyến tính này luôn đúng. DNS/CDN, IPv4/IPv6, split tunneling, local proxy, service mesh, ECMP, Kubernetes CNI, cloud gateway hoặc DSR có thể thay đổi flow. Phải dùng **routing, NAT translation, LB upstream selection và log** để kiểm chứng topology.

### 3.1. Một bảng “điểm nào có thể thấy gì”

| Điểm | Thông tin có thể thấy | Điều không nên suy ra |
| --- | --- | --- |
| Client trước VPN | Socket nguồn, DNS nếu không mã hóa, SYN/UDP, packet đi vào tunnel | Packet đã rời Internet gateway |
| Interface VPN **inner** | IP/transport của luồng bên trong tunnel | Địa chỉ/cổng outer trên WAN |
| VPN gateway **outer** | Packet encapsulation tới VPN peer, outer source/dest | Không phải lúc nào thấy Host HTTP bên trong |
| NAT/firewall **trước SNAT** | Original source IP:port, destination IP:port, protocol | Mapped port trên Internet chưa được xác minh |
| NAT/firewall **sau SNAT** | Translated source IP:port, gói thật được gửi egress | Reply chắc chắn đã tới client |
| L4 LB TCP pass-through | TCP/UDP flow và có thể ClientHello metadata không mã hóa | Không thể đọc HTTP request dưới TLS chỉ từ L4 pcap |
| L7 proxy sau TLS termination | Request headers/path/authority qua logs hoặc capture plaintext nội bộ, nếu được phép | TLS ciphertext trên chặng client→proxy có HTTP readable |
| Backend/pod | Connection trực tiếp từ proxy/sidecar, request backend nhận | Source IP người dùng nhất thiết là socket peer |
| Switch SPAN/TAP | Frames đi qua điểm mirror/tap được cấu hình | Toàn bộ traffic từ mọi đường ECMP/port |

### 3.2. Đo đúng chiều dữ liệu

Một TCP connection hai chiều có **đường đi và lỗi khác nhau**.

- **Client → server:** SYN, upload request, TLS ClientHello, POST body.
- **Server → client:** SYN-ACK, TLS server flight, HTTP response body, TCP ACKs.
- **ICMP error:** có thể phát từ router giữa đường, quay **về sender của packet quá lớn**, không phải luôn về phía client.

Với upload treo, cần xem dữ liệu rời client và đến server. Với download treo, cần xem **data rời server và đến client**. Chỉ thu một hướng có thể khiến bạn lầm “không có response” khi response đi qua interface khác.

### 3.3. Capture point phải đặt tên theo ranh giới, không chỉ tên máy

Thay vì viết “bắt ở server”, ghi:

~~~text
P1: Laptop A, interface Wi-Fi, phía trước VPN encapsulation
P2: VPN endpoint, tun0, inner decrypted traffic, inbound from user
P3: VPN endpoint, eth1, sau SNAT, outbound to Internet
P4: Edge LB node-2, external VIP listener, TCP inbound
P5: Ingress pod-7, socket/sidecar inbound, after LB/TLS processing
P6: Backend pod app-4, eth0, ingress from sidecar
~~~

Một host có nhiều interface/network namespace. Nếu chỉ nói “ở VPN gateway”, người khác không biết bạn đang bắt inner packet, outer UDP packet hay source IP sau NAT.

## 4. Ma trận chọn điểm bắt gói theo giả thuyết

| Triệu chứng/giả thuyết | Điểm A | Điểm B | Quan sát phân biệt |
| --- | --- | --- | --- |
| DNS response không tới ứng dụng | Client tại resolver request | Resolver/proxy DNS ingress/egress | Query có rời, response được tạo và quay về không |
| TCP SYN bị firewall drop | Trước policy boundary | Sau policy boundary | SYN trước có, sau mất, counter ACL trùng |
| SYN-ACK mất ở chiều về | Server-side egress | Client-side ingress | SYN-ACK rời server nhưng không tới client |
| NAT mapping sai | Before NAT | After NAT + translation logs | Original 5-tuple ↔ translated tuple đúng chưa |
| TLS handshake lỗi | Client side | TLS terminator | TCP xong, ClientHello đến chưa, handshake/cert alert ở đâu |
| HTTP 502 từ reverse proxy | Proxy ingress | Proxy upstream/backend ingress | Proxy có thực gửi request upstream và nhận phản hồi không |
| Download lớn timeout do PMTU | Sender phía server | Chặng tunnel + receiver/ICMP return | Gói lớn/DF, PTB, sender có giảm size không |
| UDP/QUIC/HTTP3 không hoạt động | Client UDP/443 | Edge UDP listener | Initial đến không, có response/ICMP/return không |
| gRPC deadline trước khi backend xử lý | Client/ingress | Service backend + tracing | HTTP/2 stream được proxy chuyển chưa, queue ở đâu |
| Packet loss không đều | Hai phía của đoạn nghi vấn | Router counters cùng thời điểm | Segment/gap/retransmit xuất hiện ở biên nào |

Ma trận là **khởi điểm để chọn hai điểm quan sát**, không phải kết luận mặc định. Nếu giả thuyết đầu bị dữ liệu bác bỏ, **dịch cặp điểm bắt gói** tới ranh giới tiếp theo; không cần capture 10 nơi một lúc.

### 4.1. Chọn điểm gần triệu chứng hay gần giả thuyết?

- Khi chưa biết điểm rơi: bắt **client và server/edge** để xác định có end-to-end flow hay không.
- Khi biết nghi một firewall/tunnel: bắt **hai mặt của đúng thiết bị đó**.
- Khi HTTPS đã tới proxy nhưng backend không có log: bắt/log **proxy ingress và upstream egress**, không bắt tiếp ở WAN client.
- Khi lỗi chỉ ở một pod: bắt **pod và node/sidecar** của replica ấy, không đo ở backend khác.

Một kế hoạch hiệu quả thường tiến triển theo cách **chia đôi đường đi**: tìm biên mà packet còn xuất hiện ở phía trước nhưng không xuất hiện ở phía sau, rồi thu hẹp.

## 5. Hiểu vì sao capture tại host có thể khác packet trên dây

### 5.1. Ứng dụng, TCP stack, NIC và switch là các điểm khác nhau

~~~mermaid
flowchart LR
    A["Ứng dụng<br/>HTTP/gRPC"] --> B["TCP/IP stack<br/>GSO/TSO hoặc GRO"]
    B --> C["NIC driver<br/>checksum/offload"]
    C --> D["Cáp / vSwitch<br/>wire frames"]
    D --> E["Router/Firewall"]
~~~

Capture ở host (ví dụ `tcpdump -i eth0`) có thể nhìn packet **trước khi NIC thực hiện segmentation** hoặc sau khi kernel coalesces received segments. Vì vậy:

- GSO/TSO có thể khiến capture outgoing hiện “TCP packet” lớn hơn MTU của Ethernet thật.
- GRO/LRO có thể gom các packet received thành đơn vị lớn trong host capture.
- Checksum offload có thể làm Wireshark báo **bad/partial checksum** cho packet captured trước khi NIC hoàn thiện.
- Virtual switch, overlay encapsulation và socket offload có thể làm byte count/layer khác với traffic trên wire.

**Không kết luận MTU violation, corrupt checksum hoặc mất packet trên dây chỉ từ host pcap** khi có offload. Cần so NIC counters, capture trên **wire-side SPAN/TAP** hoặc điểm sau/before offload phù hợp, khi có quyền và không gây gián đoạn.

### 5.2. Promiscuous mode không thay thế SPAN/TAP

Trên một Ethernet switch hiện đại, NIC ở promiscuous mode **không tự nhận traffic đi qua port khác** nếu switch không forward/mirror traffic ấy đến cổng. Cần:

- **SPAN/RSPAN/ERSPAN:** switch sao chép traffic theo port/VLAN hoặc flow để giám sát, chịu giới hạn thiết bị, băng thông mirror và encapsulation.
- **Network TAP:** thiết bị sao chép dữ liệu trên link cụ thể, có ưu/nhược về chi phí, đồng bộ, link speed và khả năng nhìn hai chiều.
- **Host capture:** hữu ích vì gần process, có thể thấy TCP state; nhưng chịu offload và giới hạn namespace.
- **Cloud traffic mirroring:** chỉ thấy traffic đủ điều kiện của provider/vNIC theo policy; không tự bao phủ control plane hoặc tất cả đường egress.

Bật mirror trên link 10/25/100 Gb/s sang cổng nhận 1 Gb/s có thể **rơi nhiều packet capture**, gây chẩn đoán sai. Phải đo capture drop và đối chiếu counters.

### 5.3. Capture drop khác network packet loss

`tcpdump` khi kết thúc thường báo các thống kê như:

~~~text
15400 packets captured
15800 packets received by filter
400 packets dropped by kernel
~~~

Các trường này **phụ thuộc OS/libpcap/kernel**, không phải mọi dòng có cùng định nghĩa. **Packet dropped by kernel của capture** nghĩa quá trình thu packet có thể bị mất vì buffer/CPU, **không tự là packet loss của mạng sản xuất**.

Nếu gói “không thấy” nhưng capture drop cao, phải **giảm lưu lượng bằng filter, tăng độ phù hợp của điểm đo hoặc dùng capture hệ thống được thiết kế cho traffic lớn** trước khi quy packet bị firewall drop.

## 6. Xác định đúng network namespace và interface

Một máy Linux có thể có `eth0`, `bond0`, VLAN subinterface, `tun0`, `wg0`, `veth*`, `cni0`, `lo` và bridge. Một pod trong Kubernetes có **network namespace** và virtual interface riêng; một sidecar proxy có thể tạo connection tới app qua loopback hoặc redirect rules.

### 6.1. Các lệnh chỉ đọc để tìm interface và route

~~~bash
# Liệt kê interface và trạng thái, không thay cấu hình
ip -br link show
ip -br addr show
ip route get 203.0.113.30
ip -6 route get 2001:db8:2::20

# Liệt kê các interface mà tcpdump nhận ra
tcpdump -D
~~~

`ip route get` cho biết lựa chọn route/source/interface theo ngữ cảnh process đó, không tự xác minh đường thực của **pod namespace khác**, socket có policy routing/mark, proxy hoặc VPN client. Nếu đường đi thay đổi theo ECMP, phải xác định **5-tuple và hash** của flow thật.

### 6.2. `-i any` có tiện nhưng không thay mọi interface riêng

~~~bash
sudo tcpdump -ni any -c 120 'host 203.0.113.30 and tcp port 443'
~~~

Trên Linux, `-i any` giúp nhìn nhiều interface trong **network namespace hiện tại**, nhưng có thể dùng kiểu link-layer “cooked capture”, không đầy đủ thông tin Ethernet/VLAN như capture trực tiếp interface. Một packet có thể xuất hiện **hơn một lần** khi đi qua bridge/veth/overlay ở cùng namespace.

Không nói “packet được gửi hai lần trên mạng” chỉ vì `-i any` thấy hai bản giống nhau. Để kết luận duplicate trên dây, bắt ở interface/điểm ranh giới chính xác.

### 6.3. Container và Kubernetes: đúng pod, node, sidecar

Trong Kubernetes, cần xác minh:

1. Pod/replica **thực sự nhận request**, namespace và node đang chạy.
2. Traffic có đi qua **Service VIP, kube-proxy, eBPF, sidecar/service mesh** hay trực tiếp pod IP.
3. Có SNAT/DNAT, hostNetwork, overlay hay offload ở node không.
4. Capture đang chạy **trong pod namespace**, host namespace hay sidecar container; mỗi nơi nhìn traffic khác nhau.
5. Hệ thống có flow offload/XDP/eBPF và log riêng khiến `tcpdump` ở một điểm bỏ qua một phần đường xử lý không.

Ví dụ, nếu một ingress pod terminate TLS rồi gọi backend bằng HTTP plain, capture trên **ingress→backend** có thể thấy HTTP; capture trên **client→ingress** chỉ thấy ciphertext. Ngược lại, nếu service mesh thực hiện mTLS giữa các pod, capture node/pod interface có thể thấy TLS của mesh thay vì HTTP headers.

**Không tự chạy privileged debug container hoặc sửa DaemonSet để capture** trên cluster production. Dùng công cụ giám sát đã cấp quyền; nếu không có quyền, yêu cầu nhóm quản trị cung cấp log/capture đúng namespace.

## 7. NAT và firewall: luôn ghép original với translated 5-tuple

Một client gọi API:

~~~text
Trước NAT:
TCP 10.20.1.12:51024 -> 203.0.113.30:443

Sau SNAT:
TCP 198.51.100.20:42011 -> 203.0.113.30:443

Reply ở WAN:
TCP 203.0.113.30:443 -> 198.51.100.20:42011

Reply về LAN:
TCP 203.0.113.30:443 -> 10.20.1.12:51024
~~~

Đây là **hai cách nhìn của cùng flow**, không phải hai kết nối độc lập. Đừng filter packet WAN theo source `10.20.1.12` rồi kết luận SNAT gateway không gửi packet: IP đó **đã đổi**.

### 7.1. Điểm bắt gói trước/sau NAT

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.1.12
    participant N1 as NAT inside capture
    participant N2 as NAT outside capture
    participant S as Server 203.0.113.30
    C->>N1: SYN src=10.20.1.12:51024
    N1->>N2: NAT translation
    N2->>S: SYN src=198.51.100.20:42011
    S-->>N2: SYN-ACK dst=198.51.100.20:42011
    N2-->>N1: Reverse translation
    N1-->>C: SYN-ACK dst=10.20.1.12:51024
~~~

Cần ghép **protocol, thời điểm, original/translated tuple, NAT mapping ID và zone** nếu có. Với PAT, hàng trăm client có thể dùng cùng source port trước NAT; chỉ ghép theo hostname và timestamp là chưa đủ.

### 7.2. Capture khi nghi SYN bị NAT/firewall drop

Trên Linux NAT node **có quyền**, các interface bên dưới chỉ là ví dụ:

~~~bash
# Phía LAN: original source IP
sudo tcpdump -ni lan0 -tttt -c 150 \
  'src host 10.20.1.12 and dst host 203.0.113.30 and tcp dst port 443'

# Phía WAN: translated source IP; biết NAT mapping tốt hơn nếu có
sudo tcpdump -ni wan0 -tttt -c 150 \
  'src host 198.51.100.20 and dst host 203.0.113.30 and tcp dst port 443'

# Phía WAN chiều về
sudo tcpdump -ni wan0 -tttt -c 150 \
  'src host 203.0.113.30 and dst host 198.51.100.20 and tcp src port 443'
~~~

Các filter theo IP egress chung có thể bắt **nhiều flow không liên quan**; dùng translated source port từ log conntrack/NAT để thu hẹp nếu có. Thực tế, một packet có thể đi qua **interface egress khác** do policy route/ECMP, vì vậy bước đầu phải kiểm tra route/flow log.

### 7.3. Bảng kết luận từ hai phía

| Before NAT | After NAT | NAT/log/rule | Kết luận hợp lý |
| --- | --- | --- | --- |
| SYN có | SYN translated có | Translation success | Đối với SYN đó, NAT đã cấp tuple và gửi trên interface quan sát |
| SYN có | Không thấy | Allocation fail/drop đồng thời | Nghi policy/NAT allocation tại ranh giới, cần xác minh filter và đường khác |
| SYN có | Không thấy | Không log, capture drop cao | **Chưa đủ kết luận**; cần sửa phép đo |
| SYN translated ra WAN | SYN-ACK quay WAN | Không thấy reply vào LAN | Nghi reverse NAT, state/ACL/routing nội bộ hoặc điểm capture |
| SYN translated ra WAN | Không SYN-ACK về WAN | Server/edge có log không? | Điều tra downstream/return path; chưa thể quy NAT hết cổng |

**Không có packet trong pcap** chỉ là bằng chứng khi chứng minh được capture thực sự quan sát đúng interface/flow, không bị drop/sampling và có coverage toàn khoảng lỗi.

## 8. Load balancer và proxy: phân biệt một kết nối với nhiều kết nối

### 8.1. L4 load balancer

Một L4 LB có thể:

- Forward packet hoặc proxy TCP;
- Đổi destination IP:port bằng DNAT;
- SNAT để phục vụ return path;
- Giữ source IP hoặc dùng PROXY protocol theo cấu hình;
- Hash theo 5-tuple để chọn backend.

Nếu LB dùng **TCP pass-through**, capture LB thường chỉ thấy TLS ciphertext; HTTP Host không rõ trong data payload. Một số LB có thể quan sát TLS ClientHello SNI nếu chưa dùng ECH và implementation hỗ trợ, nhưng **không tự giải mã HTTP**.

Để tìm lỗi tại LB, cần hai quan sát:

1. **Inbound VIP listener**: packet từ client tới đúng VIP/port?
2. **Outbound selected backend**: packet đã tới backend nào, tuple có đổi không, có response không?

LB health check xanh không bảo đảm traffic thực đi qua cùng source/destination/SNI/Host/path. Ghi backend selection/health context theo flow.

### 8.2. L7 proxy tạo TCP/TLS connection mới

~~~mermaid
flowchart LR
    C["Client socket<br/>198.51.100.25:53111"] -->|"TLS connection A"| P["Reverse proxy<br/>203.0.113.30"]
    P -->|"TLS/HTTP connection B<br/>10.40.1.10:46000 -> 10.40.2.21:8443"| B["Backend"]
~~~

Connection A và B có thể **khác source/dest port, TCP sequence space, TLS session và thời gian tồn tại**. Gói TCP ACK của A không có một bản “cùng sequence number” tương ứng trên B. Proxy có thể buffer request, cache response, retry upstream hoặc multiplex nhiều request trên một connection B.

Vì vậy **không ghép hai capture qua proxy chỉ theo TCP sequence number**. Dùng **request ID/trace ID, URI/path, timestamp, upstream connection metadata và proxy access/error logs**; nếu HTTP bị mã hóa, không mong tìm plaintext request ID trong pcap.

### 8.3. TLS termination quyết định chỗ thấy HTTP headers

| Điểm | HTTPS/TLS? | Thấy Host/path/status từ raw pcap? |
| --- | --- | --- |
| Client → CDN edge | Thường TLS/QUIC mã hóa | Không, trừ một số handshake metadata |
| Sau TLS termination ở reverse proxy | Có thể HTTP plaintext nội bộ | Có thể, **nếu kiến trúc và quyền capture cho phép** |
| Proxy → backend re-encrypted TLS | TLS mới | Không từ raw pcap; cần endpoint log |
| Service mesh mTLS | TLS trong mesh | Không từ packet mã hóa, dùng sidecar/app log |
| Application handler | Dữ liệu HTTP/gRPC đã được thư viện giải mã | Dùng server traces/log với request ID |

**HTTP/2 :authority** và **HTTP/1.1 Host** cũng có thể khác **TLS SNI** theo thiết kế. Khi cần điều tra routing 404/421/502, so Host/SNI tại **đúng terminator**, không dùng packet capture ngoài Internet để đoán.

### 8.4. Khi proxy trả 502 và backend không có log

Cần hỏi: proxy đã mở TCP upstream chưa, TLS upstream có thành công không, hay proxy **tự tạo 502** trước khi gửi HTTP request?

- Capture **proxy outbound → backend** để thấy TCP SYN, SYN-ACK, RST, TLS flight.
- Đọc **proxy error/upstream logs** để biết lỗi connect/TLS/timeout/route.
- Capture **backend ingress** nếu proxy đã gửi packet và vẫn nghi mất ở đoạn cuối.
- So request ID, upstream address và attempt count vì một client request có thể có nhiều upstream retries.

Không kết luận backend “không phản hồi HTTP” nếu TCP/TLS upstream chưa hoàn tất.

## 9. Thiết kế capture filter an toàn và đủ rộng

Có hai loại filter thường bị nhầm:

1. **Capture filter (BPF/libpcap)**: quyết định packet nào **được thu vào file**. Nếu lọc bỏ, không thể khôi phục từ file ấy.
2. **Display filter (Wireshark)**: lọc **các packet đã thu**, có thể đổi filter nhiều lần mà không cần bắt lại.

### 9.1. Các capture filter thực dụng

~~~bash
# TCP/443 tới một IP bất kỳ chiều đi/về
sudo tcpdump -ni eth0 -c 200 'host 203.0.113.30 and tcp port 443'

# Hai đầu của một kết nối TCP/443, nếu source chưa NAT
sudo tcpdump -ni eth0 -c 200 \
  'host 10.20.1.12 and host 203.0.113.30 and tcp port 443'

# DNS UDP/TCP qua cổng 53, khi resolver không dùng DoH/DoT
sudo tcpdump -ni eth0 -c 150 'port 53 and (udp or tcp)'

# ICMPv4 và ICMPv6 để thấy error từ router trung gian
sudo tcpdump -ni eth0 -c 150 'icmp or icmp6'

# QUIC/HTTP3 phổ biến trên UDP/443
sudo tcpdump -ni eth0 -c 200 'udp port 443'

# ARP trên Ethernet IPv4 LAN
sudo tcpdump -ni eth0 -c 60 'arp'
~~~

Cần hiểu BPF là **biểu thức tại điểm capture**. `host 203.0.113.30` tìm source/destination của **outer packet**; nó có thể bỏ lỡ ICMP error vì outer source là router và quoted packet mới nhắc IP server. Do đó khi săn PMTU, **đừng chỉ dùng filter host server cho toàn bộ lưu lượng**.

Với VXLAN/GRE/IPsec/QUIC, IP/port thật của inner flow có thể nằm bên trong encapsulation hoặc payload mã hóa. Bộ lọc BPF áp lên outer header ở interface tunnel underlay có thể cần lọc **tunnel endpoints và outer protocol**, không dùng inner host filter một cách mù quáng.

### 9.2. Bắt SYN nhưng vẫn giữ phản hồi có ích

Một filter chỉ bắt **SYN không ACK**:

~~~bash
sudo tcpdump -ni eth0 -c 100 \
  'tcp port 443 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

có ích khi tìm connection attempts, nhưng **bỏ SYN-ACK, RST, ACK/data và TLS** cần thiết để đánh giá handshake. Nếu đang chẩn đoán “SYN không được trả lời”, capture cả flow **`tcp port 443`** sẽ hữu ích hơn, trừ khi packet rate quá cao và đã có điểm quan sát bổ sung cho chiều về.

Một số VLAN/encapsulation làm offset BPF khác; tùy link type, filter lớp trong có thể không match. Kiểm tra bằng vài packet đã biết trước khi dựa vào “không thấy gì”.

### 9.3. Display filter Wireshark sau capture

~~~text
tcp.port == 443
ip.addr == 203.0.113.30
ipv6.addr == 2001:db8:2::20
dns
tls
http
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
~~~

Display filter phụ thuộc decoder/protocol/capture. `tcp.analysis.retransmission` là **heuristic của Wireshark**, không phải cờ trên wire; reorder, offload, thiếu packet trong capture hoặc packet capture drop có thể gây phân loại sai. HTTPS payload không tự hiển thị `http` nếu chưa được giải mã bằng công cụ và quyền hợp lệ.

### 9.4. Chọn snaplen, file và giới hạn

~~~bash
# Giới hạn 300 packet, snaplen 192 byte; chỉ là ví dụ trong lab
sudo tcpdump -ni eth0 -s 192 -c 300 \
  -w /tmp/lab-tcp-443.pcap \
  'host 203.0.113.30 and tcp port 443'
~~~

- `-s 192`: hạn chế payload thu, giảm lộ dữ liệu nhưng có thể **cắt mất TLS/ICMP quote**.
- `-c 300`: giới hạn số packet, nhưng cửa sổ lỗi có thể chưa xảy ra.
- `-w`: lưu packet **nhị phân**; không dùng `-A`/`-X` để in payload nhạy cảm ra log khi không cần.
- File pcap vẫn có thể chứa dữ liệu nhận dạng; cần lưu ở nơi được cấp phép, phân quyền, mã hóa/retention phù hợp và xóa theo quy trình.

Với sự cố không liên tục, có thể dùng cơ chế **ring buffer** được công cụ hỗ trợ (ví dụ tùy chọn `-C`/`-W` hoặc `-G` theo cách dùng tcpdump), nhưng phải hiểu số lượng file, giới hạn đĩa và thời gian thu. Không bật capture không giới hạn trên production.

## 10. Ghép hai capture: thời gian, 5-tuple, thứ tự và log

### 10.1. Đồng bộ đồng hồ trước khi so

Hai máy có thể lệch thời gian hàng chục millisecond hoặc giây. Nếu nhìn capture A lúc 10:00:00.100 và capture B lúc 10:00:00.080, **không suy packet “đi ngược thời gian”** khi chưa kiểm tra NTP/PTP và clock offset.

Có thể thu các mốc:

~~~text
P1 capture host: 2026-12-08T10:00:00.100+07:00, NTP offset +3 ms
P2 capture host: 2026-12-08T10:00:00.116+07:00, NTP offset -2 ms
NAT mapping: src port 51024 -> 42011 at ~10:00:00.110
Firewall log: allow, same 5-tuple, ~10:00:00.111
~~~

Ghi timezone và **độ tin cậy của timestamp**. Với phân tích dưới millisecond, capture trên host/NIC/ASIC có độ chính xác, timestamp source và clock sync khác nhau; packet ordering có thể bị ảnh hưởng buffering, offload hoặc mirror transport.

### 10.2. Ghép theo đúng giao thức và ranh giới

**Qua router không NAT**, TCP sequence/ACK numbers, IP ID (nếu có và phù hợp), payload length, 5-tuple và relative timestamp hỗ trợ nối packet. Nhưng TTL/Hop Limit giảm, checksum/header có thể thay đổi.

**Qua NAT**, source/dest IP:port thay đổi; cần **translation log, packet signature và timestamp**. Không ghép chỉ theo source port.

**Qua full proxy**, TCP sequence numbers của upstream **không nối trực tiếp** với downstream; dùng request ID, proxy upstream log và application metadata. Với TLS/mTLS hoặc QUIC, không mong đọc HTTP/2 frames từ pcap mã hóa.

**Qua tunnel**, đối chiếu outer flow (ví dụ UDP tunnel endpoints) với inner flow ở tunnel endpoint; không yêu cầu outer 5-tuple bằng inner 5-tuple.

### 10.3. Mã định danh có ích

| Đối tượng | Các dấu hiệu định danh | Giới hạn |
| --- | --- | --- |
| TCP connection | 5-tuple, sequence/ACK, SYN timestamp | NAT/proxy thay tuple/sequence space |
| UDP flow | 5-tuple, timestamp, datagram length | NAT rebinding, không có handshake TCP |
| DNS transaction | Query name/type/ID, resolver/source/port/time | DNS ID có thể trùng; DoH/DoT bị mã hóa |
| HTTP request | Request ID/trace ID, host/path/method/status | Ciphertext trên TLS không lộ ID |
| gRPC call | Trace ID, service/method, grpc-status, stream metadata | HTTP/2 stream ID chỉ có nghĩa trong một connection |
| QUIC connection | Connection IDs nếu quan sát/giải mã được, endpoint log/qlog | CID thay đổi, encrypted payload, migration |
| NAT translation | Original/reply tuples, mapping ID/zone/time | Port có thể được recycle |

**Không tự gắn kết hai sự kiện vì chúng xảy ra gần nhau** khi hệ thống có nhiều kết nối đồng thời; cần đủ tuple/ID/route selection để giảm khả năng nhầm.

## 11. Tình huống DNS: bắt ở đâu nếu “không resolve được”?

Một DNS lookup có thể đi qua:

~~~mermaid
flowchart LR
    A["Ứng dụng<br/>getaddrinfo/OS resolver"] --> B["Local cache / stub<br/>127.0.0.53"]
    B --> C["VPN / recursive resolver"]
    C --> D["Authoritative DNS"]
    C -. "DNS response" .-> B
    B -. "IP trả về cho app" .-> A
~~~

### 11.1. Capture client không thấy UDP/53 có thể là bình thường

Ứng dụng có thể dùng OS cache, hosts file, local stub, DNS-over-HTTPS, DNS-over-TLS hoặc proxy. Với DoH, truy vấn DNS nằm trong **HTTPS/TLS** tới resolver; capture `port 53` không thấy không chứng minh “không có DNS request”.

Để chọn điểm:

- **Client/stub resolver**: có query do app phát hay chỉ trả cache?
- **Resolver ingress**: query từ client có đến không?
- **Resolver egress tới authoritative**: chỉ cần nếu recursive cache miss hoặc lỗi upstream.
- **Client return path**: response có tới và được OS chấp nhận không?

### 11.2. Mẫu đối chứng có giới hạn

~~~bash
# Chỉ đúng khi DNS truyền qua UDP/TCP 53 tại interface này
sudo tcpdump -ni eth0 -tttt -c 80 \
  'host 192.0.2.53 and (udp port 53 or tcp port 53)'

# Phép hỏi DNS riêng để so, nếu được phép
dig @192.0.2.53 api.example.test A
dig @192.0.2.53 api.example.test AAAA
~~~

Lệnh `dig` không nhất thiết tái tạo resolver path của ứng dụng (NSS, split-DNS, DoH, caching, search suffix). Nếu capture có DNS response nhưng app vẫn lỗi, xem resolver selection, TTL/cache, A/AAAA và lời gọi API; đừng kết luận packet loss chỉ từ log ứng dụng.

### 11.3. Điểm rơi cụ thể

- Query ở client, không có ở resolver: nghi đoạn **client→resolver**, VPN, firewall, interface hoặc đúng resolver IP chưa.
- Query đến resolver, resolver trả NXDOMAIN: đây là **DNS response hợp lệ**, không phải packet loss.
- Resolver trả đúng A/AAAA, client không thấy: nghi đường về/middlebox/client filtering.
- Client có response nhưng HTTP vẫn fail: tiếp tục TCP/TLS/routing, không giữ giả thuyết DNS nếu đã bị bác bỏ.

## 12. TCP: chọn điểm bắt gói theo bước handshake

### 12.1. Một handshake bình thường

~~~mermaid
sequenceDiagram
    participant C as Client capture
    participant F as Firewall / route boundary
    participant S as Server capture
    C->>F: SYN
    F->>S: SYN
    S-->>F: SYN-ACK
    F-->>C: SYN-ACK
    C->>F: ACK
    F->>S: ACK
    Note over C,S: TCP connection established
~~~

Khi client timeout kết nối, đừng chỉ nói “port 443 không mở”. Hãy ghi **SYN có rời client? SYN có tới server? SYN-ACK có được server gửi? RST có được thiết bị nào phát?** Đây là các ranh giới có ý nghĩa.

### 12.2. Bảng suy luận TCP

| Client capture | Server capture | Hướng điều tra |
| --- | --- | --- |
| Không có SYN, app báo connect error | Không có SYN | Local socket/bind, routing, proxy, app chưa thực sự kết nối |
| SYN đi, server không thấy | Không có SYN | Đường đi, firewall, LB, NAT, sai endpoint/filter |
| SYN đi, server nhận và gửi SYN-ACK | Client không nhận SYN-ACK | Return path, stateful filtering, asymmetry, NAT |
| Client nhận RST | Server không phát RST tương ứng | Middlebox/proxy có thể phát RST, xác minh TTL/flow/log |
| Handshake OK, TLS không hoàn tất | Server nhận TLS data hay alert? | Chuyển sang TLS/certificate/ALPN/PMTU |
| Handshake + TLS OK, HTTP 502 | Backend log tương ứng? | Proxy/upstream/HTTP status, không tiếp tục điều tra SYN |

Khi RST xuất hiện, **RST không tự nói ai phát**; có thể là TCP peer, firewall, proxy hoặc host stack. So hai phía cùng timeline và các dấu hiệu source/TTL, nhưng tránh kết luận tuyệt đối từ TTL khác nếu NAT/route thay đổi.

### 12.3. Retransmission được xác định như thế nào?

Một capture:

~~~text
14:10:00.000 Client -> Server SYN seq=100
14:10:01.050 Client -> Server SYN seq=100
14:10:03.120 Client -> Server SYN seq=100
~~~

có thể là **cùng một SYN bị retransmit** vì chưa nhận SYN-ACK. Không phải ba connection mới nếu 5-tuple/sequence/socket giữ nguyên.

Nếu server **nhận cả ba SYN** nhưng SYN-ACK không tới client, nghi return path. Nếu server chỉ nhận SYN thứ ba, nghi packet drop trên đường đi. **Chỉ khi capture đủ không rơi packet** mới dùng sự vắng mặt để suy nơi mất.

### 12.4. Zero window và capture ở đâu

Nếu TCP receiver quảng bá `Zero Window`, sender tạm ngừng gửi dữ liệu vì **receiver-side flow control**, có thể do ứng dụng không đọc dữ liệu hoặc bộ nhớ hạn chế. Một connection chậm không phải lúc nào do network packet loss.

Bắt **hai phía của receiver** và xem TCP window, Zero Window probes, process CPU/IO và application logs. Không dùng việc “server không gửi thêm packet” làm bằng chứng firewall drop nếu receiver đang báo window=0.

## 13. TLS: capture chứng minh handshake nào, không tự giải mã HTTP

### 13.1. TLS trên TCP

Các chặng cơ bản:

~~~text
TCP 3-way handshake
TLS ClientHello (SNI/ALPN nếu hiện và có thể quan sát)
TLS ServerHello và handshake messages
TLS Finished / application data
HTTP request/response nằm trong kênh TLS đã mã hóa
~~~

Trong TLS 1.3, nhiều nội dung handshake sau ServerHello được mã hóa. **SNI có thể không hiện rõ khi Encrypted ClientHello (ECH) được sử dụng**; một pcap chỉ thấy outer ClientHello không nhất thiết có origin server name thật. Việc không thấy certificate chain trong Wireshark plaintext không tự là lỗi thiếu certificate trên TLS 1.3.

### 13.2. Chọn cặp điểm bắt cho lỗi TLS

| Giả thuyết | Điểm capture A | Điểm capture B/log | Kết quả phân biệt |
| --- | --- | --- | --- |
| ClientHello mất trước edge | Client | TLS terminator ingress | ClientHello có tới đúng VIP không |
| Edge gửi TLS alert | Client/edge link | TLS terminator error log | Alert phát ở đâu, tương ứng policy nào |
| Upstream TLS proxy → backend fail | Proxy outbound | Backend inbound + upstream TLS log | SNI/cert/CA/mTLS/ALPN đúng chưa |
| Certificate mismatch ở client | Client TLS trace | Certificate/config endpoint | TCP vẫn có thể OK, hostname/CA fail |
| TLS flight lớn bị PMTU black hole | Server/terminator outbound | Tunnel + client/ICMP return | Packet size, PTB và sender reaction |

Không kỳ vọng capture WAN có thể đọc HTTP headers/cookie của TLS traffic. Muốn tách HTTP 401/502/gRPC status, dùng **access log, trace, request ID hoặc điểm quan sát sau TLS termination** theo quyền, thay vì giải mã lưu lượng người dùng không cần thiết.

### 13.3. Không nhầm TLS session ID với request ID

Một TLS connection có thể chứa nhiều HTTP/2 streams hoặc nhiều HTTP/1.1 requests nối tiếp. Một HTTP request có thể qua nhiều TLS sessions ở proxy/re-encrypt. Vì vậy TLS handshake chỉ định danh **kết nối TLS** ở chặng đó, không định danh request nghiệp vụ end-to-end.

## 14. HTTP/gRPC: đặt capture đúng chỗ mới thấy response thực

### 14.1. “Client không thấy HTTP response” có thể do nhiều tầng

Khi HTTPS request fail:

- DNS/TCP/TLS có thể chưa hoàn tất → không có HTTP response.
- Edge/proxy có thể trả **HTTP 4xx/5xx** mà backend không nhận request.
- Proxy có thể retry upstream khác backend đang capture.
- Backend đã trả HTTP nhưng response bị proxy/buffer/ACL/PMTU làm mất hoặc trễ.
- JavaScript browser có thể không đọc được response vì **CORS/CSP**, dù HTTP packet đã tới và browser áp policy.

Chọn điểm capture phải dựa trên **câu hỏi về ranh giới**:

| Câu hỏi | Đo tại đâu |
| --- | --- |
| Request HTTPS đã tới edge? | Edge ingress + TCP/TLS log |
| Proxy có gửi request đến backend? | Proxy upstream access/trace + backend ingress |
| Backend có nhận request ID và trả status? | Application/ingress logs tại replica thực |
| Response rời proxy nhưng mất trên đường? | Proxy egress capture + client ingress |
| Browser báo CORS nhưng transport OK? | DevTools Console/Network, actual response headers ở TLS terminator |
| gRPC RPC fail dù HTTP/2 status 200? | gRPC client/server instrumentation, `grpc-status` trailers |

### 14.2. gRPC và HTTP/2 streams

HTTP/2 multiplex nhiều streams qua một TCP connection. Từ raw TLS pcap, không tự tách được từng stream/request; ở endpoint đã giải mã, HTTP/2 stream ID vẫn **chỉ có nghĩa trong connection đó**.

Ghi **trace ID/request ID, service/method, grpc-status, deadline, retry attempts, endpoint replica**. Một gRPC native client thành công không chứng minh browser gRPC-Web/Connect đi qua proxy đúng: browser có thể bị CORS OPTIONS hoặc policy trước khi RPC thực tới backend.

### 14.3. Proxy buffering và thời gian byte đầu

Capture ở backend có thể cho thấy backend đã gửi response sớm, trong khi client nhận byte đầu muộn vì proxy buffering hoặc queue. So **backend egress, proxy ingress, proxy egress và client ingress** theo cùng request ID; không suy “server xử lý chậm” từ `curl time_starttransfer` mà chưa tách proxy/network.

## 15. MTU và ICMP: capture phải bao gồm packet lỗi và error quay lại

### 15.1. Một flow PMTUD IPv4

Giả sử tunnel path chỉ mang IP MTU 1.400, sender gửi packet IPv4 1.500 B với DF=1:

~~~mermaid
sequenceDiagram
    participant S as Sender / server
    participant T as Tunnel router / MTU 1400
    participant R as Receiver / client
    S->>T: IPv4 packet 1500 B, DF=1
    Note over T: Không thể forward
    T-->>S: ICMP Type3 Code4, Next-Hop MTU=1400
    S->>T: Packet size <=1400 sau khi xử lý PTB
    T->>R: Forward thành công
~~~

Cặp điểm bắt hữu ích:

- **Từ sender outbound đến tunnel ingress:** thấy packet lớn/DF được gửi.
- **Tại tunnel/router:** thấy packet tới và ICMP Type 3/Code 4 được tạo.
- **Trên đường ICMP return và sender inbound:** xác minh error có tới sender.
- **Sender outbound sau error:** thấy kích thước packet có giảm không.

Nếu chỉ lọc `host receiver`, có thể **bỏ lỡ ICMP** vì outer source/destination của error không giống flow thường. Cần filter ICMP rộng hơn ở cửa sổ hẹp, rồi đọc **quoted original packet**.

### 15.2. IPv4 và IPv6 khác nhau

| IPv4 | IPv6 |
| --- | --- |
| **ICMP Type 3/Code 4** Fragmentation Needed khi DF và vượt next-hop MTU | **ICMPv6 Type 2/Code 0** Packet Too Big |
| Có cờ DF, router có thể fragment nếu DF không bật và policy cho phép | Router trung gian **không** fragment IPv6 packets |
| Next-Hop MTU có thể được báo trong ICMP | Trường MTU 32-bit của ICMPv6 |
| Ping IPv4 với DF có thể giúp test size | IPv6 không có DF trong base header |
| Một số thiết bị cũ không điền Next-Hop MTU hữu ích | PMTUD IPv6 dựa nhiều vào ICMPv6 PTB hoặc cơ chế transport |

**Gói IP** dài 1.500 B không đồng nghĩa **HTTP response** dài 1.500 B. TCP/QUIC packetize dữ liệu thành nhiều packet, và offload có thể làm host capture khó đọc kích thước trên wire.

### 15.3. PMTU black hole cần đo cả hai chiều

Nếu router phát ICMP nhưng sender không nhận, nghi firewall/NAT/return path chặn error. Nếu sender nhận nhưng không giảm packet size, kiểm tra tính hợp lệ của quoted flow, kernel/transport processing và PLPMTUD. Nếu sender giảm và response hoàn tất, PMTUD có thể **đã hoạt động đúng**; một ICMP PTB không tự là sự cố.

Không sửa MTU/MSS trước khi biết **gói nào lớn, link nào nhỏ, ICMP nào đã phát, có đến đúng nguồn và kích thước gửi sau đó ra sao**.

## 16. UDP, QUIC/HTTP3: không áp mô hình SYN của TCP

### 16.1. UDP không có bắt tay TCP

Với UDP/443, không tìm TCP SYN/SYN-ACK. QUIC có handshake, packet numbers, connection IDs, ACK/loss recovery và TLS trong QUIC, nhưng **không tạo TCP connection**. Vì vậy:

~~~bash
# Bắt UDP/443 tại client và edge nếu được cấp quyền
sudo tcpdump -ni eth0 -tttt -c 180 'udp port 443'
~~~

cho thấy **UDP datagram**. Để biết vì sao QUIC thất bại, có thể cần qlog/endpoint logs, UDP return path, NAT state và version/ALPN negotiation; không kết luận chỉ từ một vài UDP datagram có xuất hiện.

### 16.2. QUIC connection ID khác 5-tuple

QUIC connection có thể trải qua NAT rebinding hoặc path migration; 5-tuple thay đổi nhưng QUIC connection có thể được duy trì theo protocol và implementation. Connection ID trong packet có thể thay đổi hoặc được mã hóa/diễn giải hạn chế tùy giai đoạn. Do đó không luôn đếm QUIC connections bằng cách đếm unique UDP 5-tuples.

Khi cần đối chiếu client/edge, ghi UDP tuple ở từng chặng, QUIC log CID/context nếu được phép, packet time/size và error codes. **Không coi “server không thấy UDP flow với tuple cũ” là server không nhận request** nếu NAT đã đổi port.

### 16.3. HTTP/3 không hoạt động còn HTTP/2 tốt

Có các giả thuyết:

- UDP/443 bị chặn ở egress/edge hoặc return path.
- NAT UDP idle timeout/rebinding khác TCP.
- QUIC packet size/PMTU/fragmentation hoặc ICMP PTB bị chặn.
- QUIC version/TLS/ALPN/config server không khớp.
- DNS/CDN edge hay IPv4/IPv6 khác khi client chuyển protocol.

Đặt capture **client UDP/443** và **edge UDP listener**, rồi so **cùng IP/source/time** và log QUIC. Thành công của TCP/443 **không chứng minh** UDP/443 được phép.

## 17. Cloud, service mesh và bất đối xứng đường đi

### 17.1. Cloud NAT, managed LB và opaque fabric

Với dịch vụ managed, bạn có thể **không có quyền packet capture ngay trong NAT/LB**. Khi đó không nên giả vờ có khả năng đó. Chọn các nguồn tương đương:

- VPC/subnet **flow logs** theo IP/port/protocol/action/time;
- NAT translation/port allocation/conntrack metrics nếu provider cung cấp;
- LB access logs, target selection, HTTP/TLS error details;
- Host/VM egress & ingress pcap ở hai phía ranh giới có quyền;
- Firewall policy counters và route tables.

**Flow log không phải packet capture**: log có thể aggregate, sample, delay hoặc thiếu packet-level timing, TCP flags, payload. Không dùng việc flow log không có record để kết luận từng SYN đã bị drop nếu không biết sampling và scope.

### 17.2. Asymmetric routing và ECMP

Client → server và server → client có thể đi hai đường khác. ECMP thường chọn next-hop dựa trên hash của flow (IP/protocol/port và các yếu tố theo thiết bị). Một probe `ping` hoặc `traceroute` có thể **không đi cùng đường TCP/443** vì 5-tuple khác.

Khi packet chỉ có ở một chiều, kiểm tra:

- Route tới đích và **route quay về** tại từng zone/VRF.
- NAT stateful device có thấy cả hai chiều không.
- ECMP/VPN failover, source policy routing và load-balancing flow stickiness.
- Packet capture có nằm trên **đúng interface của luồng thực** không.

Một packet không xuất hiện ở interface A có thể đơn giản là **đi interface B**, chứ chưa bị drop.

### 17.3. Bắt gói trên pod chưa chắc nhìn thấy sidecar traffic

Service mesh có thể redirect inbound/outbound traffic tới sidecar bằng iptables/eBPF; việc bắt trong application container có thể thấy loopback, traffic plaintext hoặc ciphertext tùy điểm. Cần xác định **sidecar inbound/outbound, pod veth, node bridge, overlay encapsulation** và việc TLS/mTLS terminate ở đâu.

Các công cụ chuyên dụng network observability (nếu tổ chức đã triển khai) có thể hiển thị flow/service identity và drops mà pcap đơn lẻ không có; nhưng telemetry phải được đối chiếu với packet và log, không xem tên service được suy ra là địa chỉ IP thực của mọi hop.

## 18. Một quy trình chọn điểm capture có thể lặp lại

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, source, dest, protocol, thời gian"] --> B["Vẽ path thật: DNS/VPN/NAT/LB/proxy/backend"]
    B --> C["Đặt H1 và dấu hiệu có thể bác bỏ"]
    C --> D["Chọn capture A trước và B sau ranh giới nghi vấn"]
    D --> E["Chọn interface/namespace, tuple/filter và thời gian"]
    E --> F["Xác nhận capture đang nhận gói, không drop đáng kể"]
    F --> G["Tái hiện phép thử nhẹ, ghi request ID/time"]
    G --> H{"Packet có ở A và B?"}
    H -->|Có ở cả hai| I["Bỏ giả thuyết drop tại đoạn; xem reply/tầng sau"]
    H -->|Chỉ có A| J["Kiểm tra route/filter/drop counter, thu hẹp biên"]
    H -->|Không có A| K["Kiểm tra client/route/interface/nguồn"]
    I --> L["Ghép NAT/proxy/trace, xác nhận nguyên nhân"]
    J --> L
    K --> L
    L --> M["Đối chứng, đề xuất sửa có phê duyệt và đo lại"]
~~~

### Bước 1 — Chốt biểu hiện đủ cụ thể

Ghi **ai, từ đâu, gọi cái gì, lỗi nào, lúc nào**. Ví dụ: “Client VPN `10.20.1.12` gọi `203.0.113.30:443` bằng HTTPS, TCP connect timeout 7/30 lần trong 14:00–14:05, LAN trực tiếp không lỗi.” Ghi IPv4/IPv6, source interface, corporate proxy, DNS result và status HTTP/TLS/gRPC nếu có.

### Bước 2 — Vẽ đường dựa vào bằng chứng hiện có

Dùng route/interface, firewall/NAT maps, LB upstream log, CDN POP, proxy config/traces. Nếu không rõ một hop, ghi **unknown** thay vì tự nối một đường tưởng tượng. Chỉ chọn điểm capture có nghĩa khi biết đó là **trước hoặc sau** phần nghi vấn.

### Bước 3 — Viết giả thuyết và phép thử dự kiến

Ví dụ:

~~~text
H1: SYN từ client bị mất trước firewall egress.
Nếu đúng: SYN thấy ở client và firewall ingress,
không thấy ở firewall egress; policy drop trùng timestamp/tuple.

H2: SYN đi hết đường nhưng SYN-ACK bị rơi chiều về.
Nếu đúng: server thấy SYN và gửi SYN-ACK,
firewall/client phía về không thấy SYN-ACK ở một đoạn.

H3: TCP/TLS khỏe nhưng proxy không có upstream route.
Nếu đúng: client thấy TLS/HTTP response từ edge,
backend không nhận request; proxy routing/error logs chỉ ra lý do.
~~~

Đây là ba giả thuyết **cạnh tranh**, không cần thay đổi bất kỳ cấu hình nào để đo trước.

### Bước 4 — Lập phiếu capture trước khi chạy

Chỉ định **hai điểm, người chịu trách nhiệm, phạm vi IP/port/protocol, interface/namespace, start/stop, snaplen, dung lượng tối đa, dữ liệu nhạy cảm, đồng bộ giờ và đường lưu file**. Kiểm tra filter có bắt được một packet đã biết, ví dụ TCP handshake health check đã được phép, trước khi kết luận thiếu gói.

### Bước 5 — Tái hiện ít request và theo dõi capture drop

Không stress test tùy tiện. Dùng vài request không gây side effect hoặc traffic người dùng trong cửa sổ được phê duyệt, ghi **request ID, source port, time, response/error**. Dừng khi đủ chứng cứ hoặc capture tăng drop/sinh tải.

### Bước 6 — Ghép packet cùng flow và cùng hướng

Qua NAT phải mapping tuple, qua proxy dùng log/ID, qua tunnel so inner/outer, qua HTTP/2/QUIC xem stream/CID log. Đồng bộ timezone/clock offset và phân biệt duplicate do `-i any` với packet retransmit thật.

### Bước 7 — Chuyển ranh giới khi giả thuyết bị bác bỏ

Nếu SYN xuất hiện ở cả phía vào và ra firewall, đừng tiếp tục sửa ACL firewall ấy theo cảm tính. Chuyển cặp capture sang đoạn **firewall→server** hoặc **server→client**. Nếu TLS đến được nhưng HTTP thiếu, chuyển sang proxy/request logs thay vì bắt thêm SYN.

### Bước 8 — Báo cáo phạm vi chắc chắn

Phân biệt:

- **Đã xác minh:** “SYN đến firewall ingress và egress, cùng NAT mapping, trong request lỗi.”
- **Giả thuyết:** “Có thể SYN-ACK bị rơi trên đường về.”
- **Chưa đo:** “Không có capture từ server egress; chưa xác định điểm rơi.”
- **Phép thử tiếp theo:** “Capture server egress và firewall WAN return cùng 5-tuple.”

Sau thay đổi được phê duyệt, đo lại **cùng source/destination/protocol/time window hoặc tải tương đương**. Không kết luận “đã sửa” chỉ vì một ping thành công.

## 19. Tám ca điển hình: chọn điểm đúng thay vì bắt nhiều

### Ca A — DNS không phân giải được nhưng capture client không có UDP/53

**Triệu chứng:** browser báo DNS failure, `tcpdump port 53` trên NIC không thấy query. Một kỹ thuật viên muốn sửa switch ACL.

**Bằng chứng:** OS dùng local stub resolver; browser bật DNS-over-HTTPS tới resolver trên TCP/443. `dig @192.0.2.53` từ terminal vẫn thành công.

**Điểm capture hợp lý:** client process/resolver logs, **stub/DoH endpoint**, và mạng tới resolver thực. Không dùng `port 53` để khẳng định không có DNS.

**Phép thử:** xác minh DNS method của browser, so endpoint/cached result với OS, rồi đo đường HTTPS tới DoH resolver nếu được phép. **Kết luận:** filter ban đầu sai phạm vi giao thức.

### Ca B — Firewall bị nghi chặn SYN nhưng packet đã ra WAN

**Triệu chứng:** TCP connect timeout từ VPN tới API.

**Bằng chứng:** capture firewall ingress có SYN; firewall egress có translated SYN; NAT log allocation thành công. Edge server không nhận SYN theo log/capture của đúng listener.

**Điểm tiếp theo:** đoạn **firewall egress → edge ingress**, route/ACL trung gian và ECMP. **Kết luận:** chưa có cơ sở nói firewall ingress policy đã drop SYN ấy; cần tìm ranh giới sau firewall.

### Ca C — SYN-ACK mất chiều về do route bất đối xứng

**Triệu chứng:** server nhận TCP SYN và trả SYN-ACK; client retransmit SYN.

**Bằng chứng:** server egress thấy SYN-ACK; firewall stateful zone A chỉ nhận outbound SYN mà không thấy reply, route phía server trả qua zone B.

**Điểm capture:** server egress, zone A và zone B trên đường về. **Kết luận:** nghi return path asymmetry/conntrack state, không phải dịch vụ TCP/443 không listen. Cần so routing và policy trước khi thay đổi.

### Ca D — Proxy 502 nhưng backend không có HTTP log

**Triệu chứng:** `curl` nhận HTTP 502 từ edge nhanh, backend application không ghi request.

**Bằng chứng:** proxy log `upstream TLS handshake failed`, proxy outbound capture cho thấy TCP established rồi TLS alert; backend ingress thấy ClientHello với SNI không hợp certificate backend.

**Điểm hữu ích:** **proxy outbound ↔ backend inbound** cùng TLS terminator logs. **Kết luận:** lỗi TLS upstream, không phải mất TCP SYN hay backend “không nhận dữ liệu” vô căn cứ. Sửa SNI/CA theo thiết kế có quyền; không tắt verify làm workaround lâu dài.

### Ca E — Download chậm vì PMTU black hole trên VPN

**Triệu chứng:** HTTPS login nhẹ thành công nhưng tải file lớn treo.

**Bằng chứng:** server phát IPv4 DF packet gần 1.500 B; tunnel router có inner PMTU 1.400, phát ICMP Type3/Code4 MTU=1.400; firewall drop ICMP trên đường quay về sender, server tiếp tục retransmit packet lớn.

**Điểm capture:** server egress, tunnel ingress, firewall ICMP return, server ingress. **Kết luận:** PMTU feedback bị chặn là giả thuyết mạnh; không chỉ dựa vào ping nhỏ hoặc host pcap super-packet.

### Ca F — TCP/443 chạy nhưng QUIC/UDP443 không tới edge

**Triệu chứng:** HTTP/2 hoạt động, HTTP/3 báo network timeout.

**Bằng chứng:** client gửi UDP/443, egress firewall WAN không thấy translated UDP, policy counter drop UDP tăng. TCP/443 qua policy khác được phép.

**Điểm capture:** client UDP/443 và firewall before/after, kèm policy logs. **Kết luận:** UDP filtering trên đoạn đo; không phải TCP MSS. Nếu UDP đã ra WAN, tiếp tục edge/return path và QUIC logs.

### Ca G — Kubernetes pod không thấy request vì bắt nhầm replica

**Triệu chứng:** ingress HTTP 200 nhưng operator bắt trong pod `app-1` không thấy traffic, kết luận ingress cache trả hết.

**Bằng chứng:** request ID trong ingress log cho biết upstream là `app-3`; pod `app-1` không được chọn. CNI dùng eBPF, Service VIP được dịch tới pod IP thực.

**Điểm capture:** node/namespace của **pod app-3** và ingress upstream; không chỉ bắt trên Service VIP ở app-1. **Kết luận:** sai điểm quan sát, không phải dữ liệu ứng dụng không đi qua backend.

### Ca H — Capture host báo retransmission “mất gói” nhưng SPAN không có

**Triệu chứng:** Wireshark trên client hiển thị nhiều “TCP Retransmission”, throughput tốt, switch drop counters 0.

**Bằng chứng:** capture host dùng `-i any`, traffic đi qua bridge/veth khiến packet xuất hiện lặp; capture kernel drop cao; SPAN ở uplink thấy một bản packet hợp lệ và không có retransmission tương ứng.

**Điểm đúng:** SPAN/TAP trên uplink được cấu hình đủ băng thông và capture trên interface cụ thể; đồng thời kiểm tra offload. **Kết luận:** phải tách artifact của capture/decoder khỏi packet loss trên wire trước khi đổ lỗi WAN.

## 20. Tám bài thực hành kèm lời giải định hướng

### Bài 1 — Chọn hai điểm cho TCP SYN timeout

~~~text
Client 10.20.1.12 -> server 203.0.113.30:443
Đường: client -> firewall A -> NAT B -> edge C
Triệu chứng: 7/20 kết nối timeout.
~~~

**Yêu cầu:** thiết kế hai điểm capture đầu tiên và kết quả dự kiến phân biệt “SYN chưa rời client” với “drop sau NAT”.

**Hướng giải:** ban đầu capture client egress và NAT egress (đã kiểm mapped tuple). Nếu client không có SYN, kiểm app/route/socket. Nếu client có SYN còn NAT egress không có, bắt thêm firewall A trước/sau và NAT B ingress, đối chiếu ACL/translation logs. Nếu NAT egress có SYN, chuyển sang edge C/return path.

### Bài 2 — Giải mã original và translated 5-tuple

~~~text
Before SNAT:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP

After SNAT:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP
~~~

**Hỏi:** filter source host 10.20.1.12 trên WAN có bắt được translated SYN không? Cần ghép theo gì?

**Đáp án:** thường **không**; WAN source đã đổi thành `198.51.100.20:42011`. Ghép bằng NAT mapping, protocol, destination, thời điểm, packet signature và đúng interface. Không kết luận “WAN không có SYN” từ filter original source.

### Bài 3 — Filter BPF nào làm mất ICMP PMTU?

Giả sử tunnel router gửi IPv4 Type3/Code4 về server cho flow tới `203.0.113.30:443`. Operator chỉ capture:

~~~bash
sudo tcpdump -ni eth0 'host 203.0.113.30 and tcp port 443'
~~~

**Hỏi:** vì sao có thể bỏ lỡ ICMP?

**Đáp án:** ICMP outer header có source/dest là **router và sender**, protocol **ICMP**, không phải TCP/443. Server IP/port của flow nằm trong **quoted original packet** bên trong ICMP, nên BPF TCP filter không match. Cần bổ sung `icmp`/`icmp6` trong cửa sổ an toàn rồi đối chiếu Type/Code và quoted tuple.

### Bài 4 — Chọn capture khi proxy tạo 502

~~~text
Client -> TLS edge -> reverse proxy -> backend.
Client receives HTTP 502.
Backend access log: no matching request ID.
~~~

**Yêu cầu:** chọn điểm đo tiếp theo và hai giả thuyết.

**Hướng giải:** xem proxy upstream logs cùng request ID và capture **proxy outbound/backend inbound**. H1: proxy không tạo upstream connection vì route không có; H2: proxy tạo connection nhưng TCP/TLS fail trước HTTP. Nếu upstream TCP/TLS thành công nhưng không thấy HTTP, kiểm buffering/auth/route. Không kết luận “backend down” từ thiếu application log.

### Bài 5 — TCP retransmission hay capture duplicate?

~~~text
Host -i any:
  3 packet entries with same seq/time close together.
Switch SPAN:
  one packet on actual uplink.
Host capture dropped-by-kernel counter: elevated.
NIC TSO/GSO: enabled.
~~~

**Hỏi:** có thể chứng minh WAN loss không?

**Đáp án:** chưa. Host `-i any` có thể thấy cùng packet qua nhiều virtual interfaces, offload và decoder tạo biểu hiện nhầm; capture drop cao làm heuristic thiếu dữ liệu. Cần điểm trên wire đáng tin, capture cùng flow/time và interface-specific, so TCP ACK/retransmissions thực.

### Bài 6 — Bắt trên Kubernetes nhưng không thấy request

Ingress access log: upstream pod `10.40.2.21`, `app-3`. Người vận hành chỉ bắt tại pod `app-1`, không thấy TCP.

**Yêu cầu:** thay đổi vị trí nào để kiểm tra đúng?

**Hướng giải:** bắt ở **network namespace của app-3**, ingress upstream egress hoặc node veth/CNI tương ứng theo quyền. So pod IP, node, service DNAT, mTLS/sidecar và request ID. Không dùng việc không có traffic ở app-1 để nói backend hoàn toàn không có traffic.

### Bài 7 — UDP/443 không có SYN

Một ticket: “HTTP/3 không thấy SYN-ACK, vậy firewall chặn SYN.” Client pcap có UDP/443 datagrams và không có TCP SYN.

**Hỏi:** cách sửa câu chẩn đoán?

**Đáp án:** HTTP/3 dùng **QUIC/UDP**, không có TCP SYN/SYN-ACK. Bắt UDP/443 client và edge, xem translated tuple/NAT return, QUIC Initial/handshake, UDP filtering và qlog. Nếu cần đối chứng HTTP/2 TCP, đo riêng, không áp TCP MSS/handshake vào QUIC.

### Bài 8 — Thiết kế capture plan cho VPN download chậm

Ticket: “Người dùng VPN tải file 50 MiB từ một API; GET nhỏ hoạt động; sau 2 s không nhận thêm dữ liệu. Hệ thống có client, VPN tunnel, egress NAT, reverse proxy, backend.”

**Yêu cầu:** lập tối thiểu 8 bước, không thay cấu hình trước khi có số liệu.

**Gợi ý:**

1. Ghi URL/hostname, resolved IP, IPv4/IPv6, client egress, source port, thời điểm.
2. Xác định chiều gây lỗi là **server→client download**, tránh chỉ đo request upload.
3. Lấy request ID, proxy upstream/backend selection, status, bytes và timestamps.
4. Vẽ inner/outer VPN, NAT tuple, proxy TLS termination và interface/namespace.
5. Capture server/proxy outbound data và VPN router ingress để tìm gói lớn/DF hoặc retransmission.
6. Capture ICMP Type3/Code4 hoặc IPv6 Type2 ở router và sender inbound; đọc quoted flow.
7. Kiểm tra sender giảm packet size, TCP MSS/PMTU và capture offload; đối chiếu NAT/ACL.
8. So cùng endpoint qua LAN/VPN, giữ IP/source/protocol và tải an toàn.
9. Loại trừ proxy buffering, HTTP body limits, TCP zero window và queue drops.
10. Đề xuất sửa ICMP policy/tunnel MTU/TCP MSS hoặc proxy chỉ khi có bằng chứng, approval, rollback và phép đo sau sửa.

## 21. Những kết luận sai thường gây chẩn đoán nhầm

| Kết luận vội | Vấn đề trong phép đo | Cách diễn giải đúng |
| --- | --- | --- |
| “Client có SYN nên server đã nhận.” | Capture chỉ ở sender | Bắt server ingress hoặc các biên trung gian |
| “Server không có packet nên firewall drop.” | Có thể sai replica, route, namespace hoặc filter | Xác minh điểm đo và LB selection |
| “Không thấy packet ở WAN khi lọc source private IP.” | SNAT đã đổi source IP/port | Dùng translated tuple từ NAT log |
| “Hai pcap khác timestamp là packet biến mất.” | Clock skew, timezone hoặc buffering | Đồng bộ/ghi offset và flow markers |
| “Wireshark báo retransmission nên mạng chắc chắn mất gói.” | Heuristic chịu capture loss/reorder/offload | Đối chiếu sequence/ACK và wire capture |
| “Packet trong host dài 16 KB nghĩa MTU trên dây sai.” | GSO/TSO/GRO | Bắt sau offload hoặc SPAN/TAP |
| “Bad checksum trong host pcap chứng minh packet corrupt.” | Checksum offload có thể chưa điền | So wire-side/checksum counters |
| “Bật promiscuous mode là thấy traffic cả switch.” | Switch chỉ forward theo port/mirror | Dùng SPAN/TAP được phép |
| “L4 LB capture sẽ thấy HTTPS Host.” | TLS mã hóa HTTP | Log TLS terminator/L7 |
| “Client và backend phải có cùng TCP sequence.” | Full proxy tạo kết nối mới | Ghép request ID/proxy logs |
| “Mọi DNS đều đi UDP/53.” | Local cache, DoH, DoT, proxy | Xác minh resolver path |
| “ICMP không thấy khi filter server TCP/443 là không có PTB.” | ICMP outer header khác TCP flow | Bắt ICMP rồi đọc quote |
| “Không có HTTP plaintext trong pcap nghĩa không có request.” | HTTPS/TLS/QUIC mã hóa | Application/terminator log |
| “HTTP/3 lỗi do TCP SYN bị chặn.” | QUIC chạy UDP | Đo UDP/443/QUIC |
| “-i any thấy hai packet nên mạng gửi hai lần.” | Bridge/veth trùng quan sát | Capture interface/wire cụ thể |
| “tcpdump drop counter = switch packet loss.” | Đây là mất trong **capture path** | Phân biệt capture drops và interface drops |
| “Flow log không có record nghĩa packet không qua.” | Log có thể sample/delay/aggregate | Hiểu coverage và cross-check |
| “LB health xanh nghĩa request thật tới backend.” | Health check dùng source/host/path khác | So flow/route/request ID thực |
| “Một ICMP PTB là bằng chứng PMTU black hole.” | Có thể PMTUD đã hoạt động đúng | Xem sender nhận/thay packet size |
| “Chỉnh firewall trước để đo lại nhanh.” | Thay đổi biến làm mất nguyên nhân | Đặt hypothesis, bắt hai biên và chỉ chỉnh có quyền |

## 22. Mẫu kế hoạch bắt gói và bàn giao kết quả

~~~text
Mã sự cố / mức ảnh hưởng / nguồn ticket:
Phạm vi ảnh hưởng (user subnet, VPN, datacenter, region):
Triệu chứng cụ thể, lỗi DNS/TCP/TLS/HTTP/gRPC/UDP/QUIC:
Thời gian bắt đầu/kết thúc, múi giờ:
Hostname, DNS A/AAAA, actual destination IP:port:
Client source IP:port, interface, VPN/proxy, protocol:
Sơ đồ đường: điểm A -> gateway/NAT/LB/proxy -> điểm B:
Giả thuyết H1/H2 và kết quả dự kiến ở mỗi ranh giới:
Capture point A: host/node/interface/namespace, trước/sau thành phần:
Capture point B: host/node/interface/namespace, trước/sau thành phần:
Direction: client->server, server->client, ICMP/error return:
Original 5-tuple; translated 5-tuple và NAT mapping ID:
LB selected backend, proxy upstream connection/request ID:
TLS terminator/mTLS/QUIC endpoint, khả năng thấy HTTP:
Capture filter BPF và lý do chọn scope:
Snaplen, packet limit, max file size, duration, stop condition:
Capture privilege, dữ liệu nhạy cảm, storage/retention:
Clock sync status, timestamp precision, timezone/offset:
Capture received/dropped statistics, điểm mirror/SPAN capacity:
Offload/bridge/overlay/namespace có gây duplicate/super-packet không:
Dữ liệu từ packet: SYN/SYN-ACK/RST, seq/ACK, ICMP, MTU, UDP:
Dữ liệu từ app/edge logs: status, request ID, upstream, timings:
Kết quả packet xuất hiện ở A? B? chiều về?
Quan sát đã xác minh và các điểm chưa quan sát:
Giả thuyết được củng cố hoặc bác bỏ, bằng chứng:
Phép thử tiếp theo cho ranh giới chưa rõ:
Thay đổi được phê duyệt, rủi ro, rollback:
Kết quả đo lại cùng điều kiện và xác nhận ứng dụng:
~~~

**Một capture hữu ích không nhất thiết dài.** Vài packet và hai log tương ứng có thể đủ xác nhận “SYN xuất hiện trước NAT nhưng không được cấp translation do allocator failure”. Ngược lại, một pcap 20 GB không có metadata điểm đo/flow/timestamp khó kiểm chứng và chứa nhiều dữ liệu nhạy cảm.

## 23. Ghi nhớ

- **Chọn điểm bắt gói theo giả thuyết**, không theo nơi dễ đăng nhập. Một cặp điểm **trước/sau ranh giới nghi vấn** thường có giá trị hơn một capture thật lớn ở vị trí ngẫu nhiên.
- **Bản đồ đường đi thực là bước bắt buộc:** DNS/CDN, VPN inner/outer, NAT, firewall, L4 LB, L7 proxy/TLS termination, service mesh và backend tạo các điểm quan sát khác nhau.
- **Không thấy packet không tự chứng minh drop.** Phải kiểm tra route/interface/namespace/replica, BPF filter, capture drop, SPAN bandwidth, offload và clock.
- **Địa chỉ IP/port có thể đổi qua NAT**; TCP connection/sequence có thể đổi qua full proxy; HTTP request có thể đi qua nhiều retry/streams. Ghép bằng translation logs và request/trace ID phù hợp.
- **TLS/QUIC mã hóa HTTP**: pcap ở ngoài terminator cho handshake, timing và packet sizes chứ không tự cho Host/path/status. Dùng log/tracing ở nơi đã giải mã theo quyền.
- **Offload và capture-path loss** có thể tạo packet size/checksum/retransmission giả. Muốn xác nhận packet trên dây, chọn điểm quan sát wire-side đủ tin cậy.
- **DNS, TCP, TLS, HTTP, UDP/QUIC và PMTUD** cần bộ dấu hiệu khác nhau; không dùng một BPF filter hoặc một phép ping để kết luận mọi tầng.
- **Chỉ sửa cấu hình sau khi có bằng chứng** từ capture, logs/counters và phép thử đối chứng; giữ phạm vi nhỏ, có quyền thay đổi, rollback và đo lại trải nghiệm người dùng.

**Nguyên tắc cuối:** một packet chỉ có ý nghĩa chẩn đoán khi bạn biết **nó xuất hiện ở đâu, có thể nhìn thấy gì tại đó, thuộc flow nào, đang đi theo chiều nào, và việc nó có hoặc không xuất hiện giúp bác bỏ giả thuyết nào**. Hãy bắt gói đúng ranh giới, liên kết bằng chứng và thu hẹp nguyên nhân trước khi thay đổi hệ thống.
