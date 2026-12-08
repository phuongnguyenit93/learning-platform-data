# Đánh giá lưu lượng phản hồi và cổng tạm thời trên đường về

Một client gọi HTTPS đến cổng **443**, gửi TCP SYN ra khỏi mạng nội bộ và gateway ghi **ALLOW**. Tuy nhiên, client vẫn kết nối timeout. Một kỹ sư cho rằng “đã mở TCP/443 hai chiều nên firewall không thể là nguyên nhân”; một người khác đề xuất mở toàn bộ các cổng cao từ Internet vào mạng. **Cả hai nhận định đều thiếu căn cứ.** Kết nối TCP thường bắt đầu từ một **cổng nguồn tạm thời** (*ephemeral/source port*) ở client; phản hồi từ server có **cổng nguồn 443 nhưng cổng đích là cổng tạm thời**, có thể đã được NAT dịch sang cổng khác. Firewall **stateful** có thể tự cho phép lưu lượng phản hồi phù hợp phiên, trong khi một ACL **stateless** cần kiểm soát cả hai chiều một cách tường minh.

Bài học thuộc chương **Firewall và chính sách** của **NETWORK_TROUBLESHOOTING**, tập trung vào đánh giá **lưu lượng phản hồi và cổng tạm thời trên đường về**. Ta sẽ kết nối triệu chứng với DNS, IP/routing, NAT/conntrack, TCP, UDP/QUIC, TLS và HTTP; sử dụng packet capture, route lookup và log policy để tìm ranh giới gây sự cố **thay vì thay cấu hình theo phỏng đoán**.

> **Địa chỉ minh họa:** `198.51.100.20`, `203.0.113.10` và `192.0.2.80` thuộc các dải TEST-NET dành cho tài liệu; `10.24.8.42` và `10.24.8.1` thuộc mạng lab giả định. Tên `api.demo.example` là hostname ví dụ. Không gửi probe đến các IP tài liệu. Chỉ kiểm tra firewall, lưu lượng và thiết bị trong phạm vi được cấp quyền.

## 1. Kết quả học tập

Hoàn thành bài này, bạn có thể:

1. Đọc **5-tuple** của một phiên TCP/UDP theo hai chiều, nhận ra **destination port của packet trả lời thường là source port động của client**, không phải port dịch vụ 443/53/50051.
2. Phân biệt cổng dịch vụ, **ephemeral port** do OS chọn và **translated port** do PAT/NAT cấp; biết vì sao chúng có thể khác nhau.
3. Giải thích sự khác nhau giữa **stateful firewall** (cho phép phản hồi thuộc state phù hợp) và **stateless ACL** (đánh giá từng packet theo rule, hướng và thứ tự).
4. Xác định rule ở **đúng chiều** trên subnet, interface, security group, network ACL, host firewall, NAT gateway, VPN hoặc cloud firewall.
5. Dùng **TCP SYN/SYN-ACK/ACK**, UDP request/reply, conntrack và flow logs để phân biệt chiều đi bị chặn, **đường về** bị chặn, state mất, route bất đối xứng và server không gửi phản hồi.
6. Đánh giá TCP/TLS/HTTP và UDP/QUIC/DNS thực tế, nhận biết vấn đề MTU/ICMP liên quan đường về.
7. Đề xuất kiểm chứng có phạm vi và rollback, **không mở rộng cổng tạm thời vô điều kiện**, không tự disable firewall.

## 2. Cốt lõi: một phiên có hai chiều và hai bộ cổng đảo nhau

Giả sử client nội bộ **C = 10.24.8.42**, kết nối tới server **S = 198.51.100.20**, dịch vụ HTTPS trên TCP/443. Client chọn local port **51520**:

```text
CHIỀU ĐI: C:51520  -> S:443   TCP
CHIỀU VỀ: S:443    -> C:51520 TCP
```

Nếu không có NAT, reply của TCP SYN có 5-tuple đảo chiều:

| Trường | Client → Server | Server → Client |
| --- | --- | --- |
| Source IP | `10.24.8.42` | `198.51.100.20` |
| Source port | `51520` (tạm thời ở client) | `443` (dịch vụ) |
| Destination IP | `198.51.100.20` | `10.24.8.42` |
| Destination port | `443` | `51520` |
| Protocol | TCP | TCP |

**Một rule “ALLOW destination TCP/443 outbound” chỉ mô tả packet client gửi đi.** Trên firewall theo dõi trạng thái, packet phản hồi có thể được cho phép do nó khớp state đã tạo; trên ACL stateless, cần có chính sách inbound cho packet server **source TCP/443 → destination TCP/51520** ở đúng ranh giới. Không được viết rule inbound “destination TCP/443” rồi mong SYN-ACK đi vào client vì **đích của SYN-ACK không phải 443**.

### 2.1. Sơ đồ TCP handshake và cổng phản hồi

```mermaid
sequenceDiagram
    participant C as Client C:51520
    participant F as Firewall / router
    participant S as Server S:443
    C->>F: TCP SYN src=51520 dst=443
    F->>S: Forward SYN khi policy cho phép
    S-->>F: TCP SYN-ACK src=443 dst=51520
    F-->>C: Forward reply nếu state/policy/route phù hợp
    C->>F: TCP ACK src=51520 dst=443
    F->>S: Forward ACK
    Note over C,S: Sau established, TCP/TLS/HTTP tiếp tục theo hai chiều
```

Nếu SYN ra được nhưng SYN-ACK **không quay tới client**, có thể do firewall chiều về, **hoặc** server không nhận SYN, server không lắng nghe, route phản hồi sai, NAT mapping không còn, capture sai interface, hoặc server trả RST thay SYN-ACK. Vì vậy **không thấy SYN-ACK tại client chưa đủ kết luận firewall đang chặn**.

### 2.2. Một kết nối không đồng nghĩa một request

HTTP/1.1 keep-alive, HTTP/2 multiplex và gRPC streaming có thể sử dụng một kết nối TCP lâu dài để phục vụ nhiều request. Chỉ sau khi TCP/TLS kết nối thành công mới xét request/response tương ứng. **Cổng tạm thời gắn với transport connection/socket, không nhất thiết thay cho mỗi HTTP request**. Một HTTP request lỗi lúc 10:05 có thể đi trên socket TCP được tạo từ 09:00; cần xem conntrack/idle timeouts, không chỉ SYN lúc phát sinh sự cố.

## 3. Cổng tạm thời: do ai chọn và vì sao không cố định?

**Ephemeral port** là cổng nguồn mà hệ điều hành thường tự cấp khi ứng dụng mở kết nối mới mà không tự bind một local port cụ thể. Dải cổng ứng viên phụ thuộc OS, kernel, cấu hình, các cổng đã dùng và application policy.

Ví dụ một client có thể lần lượt mở ba TCP connections tới `S:443`:

```text
C:51520 -> S:443
C:51521 -> S:443
C:51588 -> S:443
```

Cả ba đích đều là TCP/443, nhưng **destination port của ba luồng phản hồi khác nhau** là 51520, 51521 và 51588. Không có yêu cầu giao thức rằng mỗi kết nối mới phải tăng port đúng một đơn vị; OS có thể chọn ngẫu nhiên/giả ngẫu nhiên, tránh port đang dùng và chịu ảnh hưởng socket options.

### 3.1. Không nhầm ba loại cổng

| Loại | Ví dụ | Ai quyết định? | Ý nghĩa với firewall |
| --- | --- | --- | --- |
| **Service listening port** | HTTPS TCP/443, DNS UDP/53 | Server/listener, cấu hình ứng dụng | Client gửi đến destination 443/53; server nhận tại đây |
| **Client ephemeral source port** | TCP/51520, UDP/53121 | Thường do OS client chọn | Response tới destination 51520/53121 nếu không có NAT |
| **NAT/PAT translated port** | Public TCP/42017 hoặc UDP/61003 | NAT allocator/policy | Trên đường WAN reply tới **translated destination port** |
| **Upstream proxy source port** | Proxy→backend `10.50.1.10:47821` | OS/proxy tại kết nối upstream mới | Là một flow khác với client→proxy; không được dùng port client để tìm backend reply |

**Không mặc định client port nằm trong dải 49152–65535.** Một số OS/ứng dụng dùng dải khác, socket có thể bind port tường minh và NAT có thể đổi port sang một dải riêng. Đọc **dải thực** ở client và **cổng đang dùng** trên packet capture; policy tĩnh phải dựa vào thiết kế, không dựa vào con số đo tình cờ.

### 3.2. Phạm vi 0–65535 không có nghĩa nên mở hết

Cổng transport là số nguyên 16-bit; tuy nhiên một dải lớn không tự là “dải an toàn” để mở inbound. Khi tạo rule cho **stateless ACL**, người quản trị cần xác định network tier, hướng, source/destination CIDR, **protocol và dải đích tạm thời** phục vụ những ứng dụng được phép. Rule rộng có thể làm tăng bề mặt tấn công; rule hẹp sai dải có thể làm rớt reply. Phải cân bằng bằng telemetry, yêu cầu hệ thống, kiến trúc stateful và review của đội bảo mật.

## 4. Stateful firewall và stateless ACL: câu hỏi đầu tiên

Hai hệ thống có thể cùng hiển thị nút **ALLOW TCP/443** nhưng cách xử lý packet ngược chiều rất khác.

| Đặc tính | Stateful firewall | Stateless ACL |
| --- | --- | --- |
| Có theo dõi flow/connection? | Thông thường có state table theo protocol, tuple và điều kiện | Thường không dựa trên state của packet trước đó |
| Khi client gửi SYN outbound hợp lệ | Có thể tạo state để cho phép reply phù hợp | Chỉ packet outbound được đánh giá bởi rule outbound |
| Khi server gửi SYN-ACK vào client | Có thể match reply của state đã tạo | Đánh giá riêng theo rule inbound: source port 443, destination ephemeral port |
| Khi NAT/PAT đang hoạt động | Có thể gắn NAT binding với connection tracking | ACL không tự biết mapping private↔public |
| Khi state mất giữa phiên | Reply có thể bị coi `INVALID` hoặc out-of-state | Rule stateless vẫn chỉ so packet với các field hiện tại |
| Có thể drop traffic hợp lệ? | Có: missing state, asymmetry, policy, timeout, capacity | Có: thiếu rule chiều về, order/priority, CIDR/port mismatch |
| Có nhất thiết có logging cho mọi packet? | Không | Không |

**Stateful không có nghĩa “cho phép toàn bộ chiều về”.** Chỉ những packet được thiết bị xác định thuộc **flow hợp lệ theo state và policy** mới có thể được tự cho phép. Rule có thể xử lý khác giữa TCP, UDP, ICMP, IPv6 hoặc những lưu lượng đặc biệt; state có thể mất do timeout, reboot, HA failover, NAT rebinding hoặc đường đi qua firewall khác.

**Stateless không có nghĩa “không có khả năng bảo mật”.** Nó chỉ yêu cầu mô tả quy tắc theo từng hướng/packet rõ ràng. Một triển khai có thể phối hợp **stateless subnet ACL** với **stateful instance firewall/security group**; mỗi lớp đều có thể chặn, nên phải kiểm **tất cả các điểm policy mà packet đi qua**.

### 4.1. Ví dụ rule có/không có state

Giả sử client subnet `10.24.8.0/24` được phép truy cập HTTPS tại `198.51.100.20:443`.

**Stateful egress policy** về mặt ý tưởng:

```text
ALLOW outbound TCP:
  source client-subnet
  destination 198.51.100.20/32
  destination port 443

Return traffic:
  permitted only when matching tracked established/related flow,
  subject to platform rules and existing state
```

**Stateless policy ở chính client-subnet boundary** về mặt ý tưởng:

```text
OUTBOUND: allow TCP from client-subnet to 198.51.100.20/32 destination 443
INBOUND:  allow TCP from 198.51.100.20/32 source 443
          to client-subnet destination <approved client ephemeral range>
```

Hai đoạn trên là **mô hình**, không phải câu lệnh cấu hình có thể dán nguyên lên một sản phẩm. Ở phía server-subnet, chiều inbound thường yêu cầu **destination port 443**, còn chiều outbound reply thường có **source port 443, destination client ephemeral range**. Nếu có NAT, port và CIDR tại từng điểm có thể là **giá trị trước hoặc sau dịch**, không được sao chép cùng một rule giữa các ranh giới.

### 4.2. Vấn đề thứ tự rule và default action

Stateless ACL ở một số nền tảng có **rule numbering/priority** và áp dụng rule đầu tiên match; firewall khác dùng chuỗi rule/order, implicit deny, hoặc thứ tự egress/ingress và deny precedence riêng. Trước khi kết luận “đã có ALLOW” hãy xác nhận:

- Rule **đang bật** và được gắn vào đúng interface/subnet/security domain.
- Rule nào **thực sự match trước** ALLOW, có explicit deny hoặc implicit deny không?
- Protocol/họ địa chỉ là TCP/UDP/ICMP, IPv4/IPv6 hay quy tắc chung?
- Source/destination IP/port đúng **chiều và đúng mặt NAT** không?
- Rule có stateful tracking / established match theo platform hay không?
- Có policy khác ở host, cloud, VPN, WAF hoặc egress gateway không?

Không thể kết luận chỉ từ ảnh chụp một dòng rule khi không biết rule order và điểm áp dụng.

## 5. Điểm đặt policy quyết định cách viết chiều đi và chiều về

Một mạng có thể có **host firewall ở client**, **subnet ACL**, **VPN/firewall gateway**, **cloud security group** và **host firewall server**. Cùng một gói đi qua nhiều lớp, mỗi lớp thấy những field khác nhau.

```mermaid
flowchart LR
    C["Client<br/>10.24.8.42:51520"] --> HC["Client host firewall"]
    HC --> AC["Client subnet ACL"]
    AC --> N["NAT / VPN / stateful FW"]
    N --> AS["Server subnet ACL"]
    AS --> HS["Server host firewall"]
    HS --> S["Server<br/>198.51.100.20:443"]
```

Đối với request từ C tới S:

- **Client host outbound:** C:51520 → S:443.
- **Client subnet outbound ACL:** cùng tuple nếu chưa SNAT.
- **NAT gateway egress WAN:** public translated source port có thể thay.
- **Server subnet inbound ACL:** source là public translated IP:port; destination S:443.
- **Server host inbound:** destination port 443 nếu server trực tiếp lắng nghe (trừ khi DNAT/LB/proxy đổi đích).

Đối với reply:

- **Server host outbound:** source S:443 → NAT public IP:translated-port.
- **Server subnet outbound ACL:** cùng tuple tại ranh giới đó.
- **NAT gateway inbound WAN:** destination public IP:translated-port, cần conntrack reverse binding.
- **Client subnet inbound ACL:** destination C:51520 **sau reverse NAT**.
- **Client host inbound:** destination ephemeral port 51520, nhưng stateful host firewall có thể nhận diện là reply của outbound flow.

> **Không bê nguyên cặp source/destination từ log ở WAN sang rule LAN.** NAT và proxy có thể đổi các trường ở giữa đường. Vẽ lại tuple **tại chính nơi rule được áp dụng** trước khi đọc rule match.

## 6. PAT/NAT: cùng phiên có hai cổng nguồn khác nhau

Giả sử gateway SNAT/PAT flow client đã tạo:

```text
Client private TCP tuple:
  10.24.8.42:51520 -> 198.51.100.20:443

NAT translated TCP tuple trên WAN:
  203.0.113.10:42017 -> 198.51.100.20:443

Server reply trên WAN:
  198.51.100.20:443 -> 203.0.113.10:42017

Sau reverse NAT về LAN:
  198.51.100.20:443 -> 10.24.8.42:51520
```

| Điểm policy | Hướng packet | Destination port cần quan sát |
| --- | --- | --- |
| Client subnet egress | C → S | **443** |
| NAT WAN egress | Public-NAT → S | **443** |
| Server subnet ingress | Public-NAT → S | **443** |
| Server subnet egress | S → Public-NAT | **42017**, không phải 51520 |
| NAT WAN ingress | S → Public-NAT | **42017** |
| Client subnet ingress | S → C sau reverse NAT | **51520** |

**Đây là ví dụ NAT thuần, không phải TCP proxy.** Nếu một proxy kết thúc TCP/TLS và mở kết nối upstream mới, TCP sequence/ports ở hai chặng là của **hai socket khác nhau**. Khi đó cần ghép qua request ID/trace và proxy upstream logs, không ép “reverse NAT” một port của proxy về socket client.

### 6.1. NAT state còn hay đã mất?

Một conntrack entry hợp lệ có thể cho phép gateway dịch reply về client; nếu entry hết hạn, bị xóa do failover hoặc reply đi vào **NAT gateway khác**, packet có thể bị xem là không thuộc phiên. **Không có state** không tự chứng minh firewall policy được cấu hình sai: có thể do NAT HA/state sync, timeout, asymmetric routing hoặc traffic bỏ qua gateway.

Các thông tin cần thu:

- Original 5-tuple và reply 5-tuple.
- Mapped public IP/port trước và sau lỗi.
- Conntrack state, timeout, namespace/zone, interface, NAT pool.
- Điểm bắt của SYN/SYN-ACK hoặc UDP request/reply.
- Log HA/failover, route changes và firewall drop/reject reason.

### 6.2. Port động trên WAN không nhất thiết thuộc dải OS client

Client có thể dùng ephemeral port 51520, trong khi NAT chọn 42017 từ pool của nó. Cổng 42017 **không thuộc client local ephemeral range trong ví dụ**, nhưng vẫn là destination port đúng cho **reply trên WAN**. Một stateless ACL server-side viết chỉ cho phép đích 49152–65535 có thể chặn reply tới NAT port 42017, dù client OS dùng dải cao. **Phải xác định dải translated ports thật**, không chỉ chạy `sysctl ip_local_port_range` trên client.

## 7. Firewall state đối với TCP: từ SYN đến FIN/RST

Một firewall stateful có thể theo dõi TCP SYN, SYN-ACK, ACK, data, FIN, RST và timeout để nhận diện flow. Nhưng thuật toán kiểm tra sequence/state và độ nghiêm ngặt khác nhau tùy sản phẩm/cấu hình.

| Giai đoạn | Packet và hướng | Dấu hiệu quan trọng |
| --- | --- | --- |
| Mở kết nối | C:ephemeral → S:443 **SYN** | Rule outbound và route chiều đi |
| Phản hồi | S:443 → C:ephemeral **SYN-ACK** | State/return rule/route/translated port |
| Xác nhận | C:ephemeral → S:443 **ACK** | TCP handshake hoàn tất nếu hai endpoint chấp nhận |
| Trao đổi dữ liệu | Hai chiều ACK/data | Idle/state timeout, retransmissions, session persistence |
| Đóng kết nối | FIN/ACK hoặc RST | State cleanup, server/client/proxy action |

Một số firewall có chính sách chặn **out-of-state TCP segments** dù rule cổng có vẻ cho phép. Điều này thường xuất hiện khi:

- Traffic **chiều đi** qua firewall A, **chiều về** qua firewall B chưa đồng bộ state.
- Failover mất conntrack/session table.
- TCP stream tồn tại lâu hơn idle timer của firewall.
- Bản thân NAT binding đổi external tuple khi client vẫn giữ socket cũ.
- Thiết bị giữa đường reset hoặc proxy mở kết nối mới.

**Rule “ACK allowed” đơn giản không đồng nghĩa stateful connection tracking.** Một stateless ACL có thể match TCP flags nếu nền tảng cho phép, nhưng ACK bit có thể xuất hiện trong packet dữ liệu ngoài các phiên thật; chỉ dựa ACK flag không đủ bảo mật hoặc chắc chắn packet thuộc flow hợp lệ.

### 7.1. Nhận diện ba kết quả khác nhau

```text
Case A: SYN ra client; server không thấy SYN.
  -> Nghi chiều đi trước server, hoặc thiếu/sai capture server.

Case B: Server thấy SYN và gửi SYN-ACK;
        WAN gateway thấy SYN-ACK nhưng client không thấy.
  -> Nghi return-path policy/NAT/state/routing ở đoạn WAN→client.

Case C: Client nhận SYN-ACK, gửi ACK, TLS/HTTP sau đó timeout.
  -> TCP handshake đã qua; điều tra data/ACK, idle state,
     MTU, TLS, proxy hoặc ứng dụng theo thời điểm.
```

Không nói “TCP/443 đã mở nên chắc chắn TLS/HTTP tốt”: **TCP connect thành công chỉ kiểm phần kết nối**, không chứng minh certificate, SNI, proxy route, HTTP status hoặc response body hoàn tất.

## 8. UDP, DNS và QUIC: chiều trả lời không có SYN-ACK

UDP là datagram transport, không có ba bước TCP handshake. Khi client gửi:

```text
DNS query:    C:53121 → Resolver:53 UDP
DNS response: Resolver:53 → C:53121 UDP
```

Cổng **53121** là source port động của DNS request, đồng thời là **destination port của DNS response**. Stateful firewall thường dùng pseudo-flow/UDP conntrack timeout để cho phép reply, nhưng policy có thể theo remote IP/port, thời gian idle và trạng thái ứng dụng. Stateless ACL cần đánh giá riêng reply packet.

### 8.1. UDP timeout dễ bị hiểu sai là cổng đóng

Nếu NAT/UDP mapping hết hạn sau thời gian idle, server gửi packet tới external port cũ có thể bị drop dù rule outbound UDP/53 hoặc UDP/443 vẫn tồn tại. Điều tra:

- Lúc server gửi reply có **request tương ứng** mới không?
- External translated port có đổi sau khoảng idle không?
- NAT/conntrack UDP timeout, flow aging và gateway HA có thay đổi không?
- Server dùng source IP/port khác request destination (multi-homed service) hay không?
- Packet return có bị drop theo policy source/destination/port khác thường không?

Không mặc định mọi UDP reply có source port đúng 53 hoặc 443: **dịch vụ thực có thể sử dụng nhiều endpoint hoặc gửi referral/redirect/new flow**. Phải đọc 5-tuple thực và thiết kế ứng dụng.

### 8.2. DNS có thể chuyển sang TCP

Khi DNS response bị truncation hoặc policy/protocol cần, client/resolver có thể truy vấn lại bằng **TCP/53**, đồng thời DNS-over-TLS dùng TCP/853 và DNS-over-HTTPS dùng HTTPS (TCP hoặc QUIC tùy triển khai). Một rule chỉ mở UDP/53 có thể khiến các ca cần TCP/53 thất bại. Không đề xuất mở toàn bộ TCP/UDP cao: phải xác nhận **protocol, điểm DNS nào và hướng reply**.

### 8.3. QUIC/HTTP/3 trên UDP/443

Client QUIC có thể gửi UDP `C:53044 → S:443`; server reply `S:443 → C:53044` hoặc qua mapped NAT public port khác. QUIC có Connection ID và cơ chế NAT rebinding/path validation, nên trong một số triển khai **source IP/port đổi** mà connection vẫn tiếp tục; trong trường hợp khác, UDP state/migration/policy có thể gây timeout.

Không dùng Wireshark `tcp.analysis.retransmission` để kết luận QUIC loss. QUIC ACK/packet numbers của traffic 1-RTT được bảo vệ; muốn kiểm lost/ACK/PTO/path validation cần **qlog/endpoint metrics** hoặc giải mã được cấp quyền. UDP/443 được ALLOW trong flow log không tự chứng minh HTTP/3 handshake thành công.

## 9. ICMP phản hồi không có cổng TCP/UDP

Một số lỗi mạng thiết yếu đi theo **ICMP/ICMPv6**, không có trường source/destination transport port như TCP/UDP. Ví dụ:

- **ICMPv4 Time Exceeded (Type 11/Code 0):** TTL hết trên đường đi, quan trọng với traceroute.
- **ICMPv4 Destination Unreachable Type 3/Code 4:** cần fragmentation nhưng DF ngăn, giúp phát hiện Path MTU.
- **ICMPv6 Packet Too Big Type 2/Code 0:** nguồn IPv6 cần biết MTU chặng kế.
- **ICMPv6 Neighbor Discovery** hỗ trợ liên kết địa chỉ và neighbor reachability cho IPv6.

Không “mở cổng tạm thời cho ICMP”: nó **không có TCP/UDP port**. Cần chính sách ICMP theo **Type/Code, nguồn/đích, trạng thái RELATED khi hỗ trợ, và yêu cầu của ứng dụng/đường đi**. Việc chặn mọi ICMPv6 có thể làm IPv6 hỏng, và việc chặn thông điệp báo PMTU có thể khiến TCP/TLS/HTTP hoặc QUIC **gói nhỏ hoạt động nhưng gói lớn bị treo**.

### 9.1. PMTU black hole không giống firewall chặn reply ephemeral port

Nếu SYN/SYN-ACK/ACK đều tốt nhưng response HTTPS lớn treo, đừng vội mở inbound ephemeral ports. Kiểm:

1. TCP MSS trong SYN/SYN-ACK, kích thước IP packet, MTU của tunnel/VPN.
2. ICMPv4 Frag Needed hoặc ICMPv6 Packet Too Big có tới nguồn không.
3. TCP retransmissions tương quan với **packet size** hay không.
4. Pcap ở hai phía firewall/tunnel và HTTP/TLS timing.

**Đường về bị chặn** thường biểu hiện reply/ACK không tới client ở ngay cả packet nhỏ; **PMTU problem** có thể cho phép packet nhỏ nhưng chặn packet lớn, song vẫn cần bằng chứng packet và ICMP để kết luận.

## 10. Host firewall, subnet ACL và cloud policies: đừng gộp làm một

Một triển khai cloud thường có các cơ chế giống **stateful security groups** và **stateless network ACLs** ở các phạm vi khác nhau. Đây là mô hình phổ biến, **không phải bảo đảm mọi cloud vendor dùng cùng tên, semantics hoặc rule order**.

| Lớp | Ví dụ chức năng | Đánh giá cần làm |
| --- | --- | --- |
| Host firewall ở client | Outbound TCP/443, established/related reply | Quy tắc hiện hành, state tracking, process/service |
| Subnet ACL client | Egress tới server TCP/443, inbound reply tới ephemeral range | Hướng, thứ tự, source CIDR, translated port nếu có |
| NAT/edge firewall | SNAT/PAT, flow state, VPN policy | Binding original/reply, translated tuple, state/timeouts |
| Subnet ACL server | Inbound TCP/443, outbound reply tới client/NAT ephemeral | Source/dest port đảo chiều, đúng CIDR/route |
| Stateful security group server | Inbound service TCP/443, return traffic tự theo dõi nếu stateful | Rule đúng attachment/ENI, tracked vs untracked exceptions nếu platform có |
| Server host firewall | Listener TCP/443, reply state | OS policy inbound/outbound, conntrack/socket |
| WAF/L7 gateway | Policy HTTP path/header/identity, status 403/401 | Có thể tạo HTTP response; khác firewall L3/L4 |

### 10.1. Một ví dụ cloud subnet có hai ACL stateless

Giả định ứng dụng server ở một subnet, client ở subnet khác, không có proxy/NAT giữa hai subnet:

```text
Client subnet OUTBOUND:
  TCP src client subnet, dst server subnet, dst-port 443
Client subnet INBOUND:
  TCP src server subnet, src-port 443, dst client subnet, dst-port ephemeral

Server subnet INBOUND:
  TCP src client subnet, dst server subnet, dst-port 443
Server subnet OUTBOUND:
  TCP src server subnet, src-port 443, dst client subnet, dst-port ephemeral
```

Với NAT, trên mặt server phải dùng **public/NAT-translated source IP:port**; trên mặt client sau reverse NAT phải dùng **private client ephemeral port**. Nếu một ACL chỉ hỗ trợ destination port và không thể match source port theo giao diện sản phẩm, rule phải được biểu diễn theo trường được hỗ trợ và có thể cần dải/cidr chặt hơn. **Không áp mã giả làm cấu hình thật** khi chưa xác minh cloud API/policy semantics.

### 10.2. Stateful server SG vẫn có thể thấy reply bị chặn ở nơi khác

Một stateful SG tại server cho phép inbound TCP/443 có thể tự cho phép server reply cho flow đã được nhận, **nhưng** stateless subnet ACL ở server vẫn có thể deny outbound destination ephemeral port, hoặc firewall/NAT của client có thể drop return. “SG đã allow” **không chứng minh toàn tuyến cho phép**.

Tương tự, nếu firewall client egress allow TCP/443 nhưng một egress proxy terminate kết nối rồi tạo upstream connection, phía server thấy **source port của proxy**, không phải của client. Điều tra theo từng kết nối/hop, không ghép cổng xuyên proxy bằng NAT logic.

## 11. Quy tắc đánh giá một flow theo ranh giới

Với mỗi ranh giới, lập một bản ghi tối thiểu:

```text
Time (UTC or offset):
Flow ID / request ID:
Observation point and interface:
Direction (ingress / egress):
IP family and protocol:
Source IP:port at THIS point:
Destination IP:port at THIS point:
Before/after NAT or proxy:
Matched rule ID / priority / action:
Tracked state / NAT binding (if applicable):
Packet evidence and next observed boundary:
```

### 11.1. Khi log ghi ALLOW thì đã chắc packet qua chưa?

**Chưa chắc.** Một log ALLOW có thể mô tả:

- Security policy ở một hook/chặng đã chấp nhận packet.
- Flow log được tổng hợp theo thời gian, không phải mỗi packet.
- Rule tại một thiết bị cho phép nhưng upstream/downstream firewall khác vẫn deny.
- Packet được cho qua policy nhưng **không có route/ARP/ND**, NAT binding hoặc listener phù hợp.
- Sự kiện log ở chiều đi trong khi **chiều về không đi qua cùng thiết bị**.

Hãy chứng minh packet **xuất hiện ở capture điểm kế tiếp** hoặc thiết bị kế tiếp ghi nhận flow; chỉ đến khi có response end-to-end mới xác nhận dịch vụ.

### 11.2. Khi log ghi DROP, cần xem chính xác điều gì?

Ghi **rule ID, direction, interface/zone, timestamp, 5-tuple, state/reason, action**. Nếu là reply:

- Source IP có phải server thật hay proxy/NAT trung gian?
- Source port có phải port dịch vụ trong packet này không?
- **Destination port có khớp client ephemeral hoặc mapped NAT port tại điểm log không?**
- Rule deny có priority cao hơn ALLOW không?
- Conntrack state có báo `INVALID`, `UNTRACKED`, no session, hoặc policy reject không?
- Packet đó thuộc kết nối/UDP exchange đang lỗi hay là traffic nền?

Một DROP rule có thể **đúng chính sách** với packet không thuộc phiên hoặc nguồn không tin cậy. Mục tiêu là phân biệt **false positive của policy** với traffic đáng bị chặn, không tìm cách vượt firewall.

## 12. Đọc route chiều đi và chiều về trước khi đổ lỗi policy

Firewall và routing phụ thuộc nhau. Nếu server nhận SYN và phát SYN-ACK nhưng **trả ra interface khác**, packet có thể không đi qua firewall đã tạo state hoặc đi vào subnet ACL khác.

```mermaid
flowchart LR
    C["Client"] --> F1["Firewall A<br/>giữ state chiều đi"]
    F1 --> S["Server"]
    S -. "Reply theo route khác" .-> F2["Firewall B<br/>không có state"]
    F2 -. "Có thể drop" .-> C
```

**Asymmetric routing** không tự động hỏng với router L3 thuần, nhưng có thể làm **stateful firewall/NAT** drop vì reply đi vào thiết bị không có flow state. Trong hệ thống HA, cũng có thể failover giữ public VIP nhưng **không đồng bộ state**.

Trước khi thay firewall rule:

1. Xác nhận route/FIB thực tế tại client, server, gateway và VRF/tenant liên quan.
2. Ghi **ingress interface** của packet đi, **egress interface** của reply, public/private tuple.
3. Kiểm failover/ECMP/BGP/PBR và route timestamps.
4. Xem state sync/conntrack ở thiết bị chiều về.
5. Chứng minh **đúng flow** bị drop theo lý do không có state, không chỉ thấy kết quả traceroute có dấu `*`.

## 13. Phân biệt bốn cách gián đoạn phản hồi

| Kết quả đo | Diễn giải tối thiểu | Bước xác nhận |
| --- | --- | --- |
| **DROP im lặng** ở firewall | Thiết bị bỏ packet, thường client chỉ thấy retransmission/timeout | Đúng rule ID, packet/flow counter, pcap hai phía |
| **REJECT/ICMP unreachable** | Thiết bị có thể chủ động từ chối và báo ICMP tùy protocol/policy | ICMP Type/Code và quoted original packet |
| **TCP RST** | Một endpoint hoặc middlebox gửi reset TCP | Source/SEQ/TTL context, server/proxy/firewall logs |
| **Server không gửi phản hồi** | Có thể listener/app không phản hồi hoặc packet chưa tới server | Server inbound capture và socket/service logs |

Không suy **RST luôn do firewall**; server có thể trả RST vì port đóng hoặc socket không tồn tại. Cũng không suy **timeout luôn do firewall DROP**: route sai, server busy, SYN backlog, ACL khác, mất ACK chiều về hoặc packet capture thiếu đều có thể gây timeout.

### 13.1. Phản hồi lỗi ở tầng HTTP khác hẳn phản hồi transport

HTTP 401/403/404/502/503/504 được tạo bởi thành phần xử lý HTTP như app, WAF, CDN, proxy hoặc gateway. Firewall L3/L4 **không tự tạo HTTP 403** chỉ bằng một DROP packet. Nếu client nhận HTTP 403, đã có ít nhất một thành phần HTTP-speaking đủ khả năng tạo response; phải truy nguồn qua request ID/edge/WAF/authorization logs, không chỉ chỉnh cổng tạm thời.

## 14. Một chuỗi kiểm tra HTTPS không làm thay đổi cấu hình

### 14.1. Cần tách bốn mốc

Giả sử client dùng `curl`:

```text
DNS result / selected peer
  ↓
TCP SYN/SYN-ACK/ACK
  ↓
TLS ClientHello/ServerHello/certificate
  ↓
HTTP request → response status/body
```

- **DNS thất bại** trước khi có IP/connection: chưa có bằng chứng rule chiều về TCP/443.
- **TCP connect timeout**: kiểm SYN outbound và SYN-ACK reverse path.
- **TCP established, TLS error**: xem TLS SNI, certificate, version, ALPN, mTLS và packet loss ở pha handshake.
- **HTTP status đã nhận**: kiểm response source tại edge/gateway/backend và policy L7; không mặc định cổng tạm thời bị chặn nếu response đã đến.

### 14.2. Thử cả request nhỏ và response lớn

Một đường có thể cho phép TCP handshake và HTTPS request nhỏ nhưng fail khi response lớn vì **PMTU/ICMP**, TCP retransmission, idle state timeout, TLS record fragmentation hoặc HTTP/proxy issue. Chỉ kết luận return ephemeral port bị chặn nếu **bản bắt chứng minh reply packet đúng flow đã tới ranh giới rồi bị policy drop**.

Thực hành dùng endpoint lab được phép: giữ hostname, IP peer, HTTP version, auth scope và method nhất quán; ghi cả request ID và timing. Nếu server/proxy có nhiều backend, cần biết phiên đang đi backend nào.

## 15. Các bẫy về chiều của policy

| Nhận định sai | Vì sao sai | Cách đọc đúng |
| --- | --- | --- |
| “Mở outbound dst TCP/443 là xong mọi chiều” | Stateless ACL còn đánh giá reply inbound dst ephemeral | Kiểm statefulness và rule reverse theo từng boundary |
| “SYN-ACK vào client có destination 443” | 443 là **source port** của server reply | Destination là ephemeral client/mapped NAT port |
| “Mở server inbound cổng 51520” | Server đang nghe cổng 443, không phải cổng client | Server inbound dst 443; server outbound reply dst client port |
| “Client OS có ephemeral 49152–65535 nên WAN chỉ cần dải này” | NAT/PAT có thể dịch thành port khác | Đọc translated WAN tuple |
| “ALLOW ở cloud SG chứng minh ACL subnet không chặn” | SG và ACL là hai policy layers | Kiểm mỗi lớp và chiều tương ứng |
| “Dùng TCP ACK flag thay stateful firewall” | ACK không chứng minh một connection thật | Dùng flow tracking/đúng ACL policy |
| “Đã mở dải ephemeral inbound rộng thì chắc an toàn” | Tăng bề mặt tấn công, có thể sai source/protocol | Least privilege theo context và telemetry |
| “UDP reply luôn như TCP SYN-ACK” | UDP không có handshake | Dùng UDP tuple/conntrack/timeouts |
| “Firewall log ALLOW là end-to-end success” | Chỉ hành động tại một chặng | Pcap điểm tiếp và service logs |
| “Không thấy reply tại client là firewall drop” | Server/route/NAT/capture có thể gây | Pcap server egress và ranh giới kế |
| “ICMP Packet Too Big có cổng tạm thời cần mở” | ICMP không dùng UDP/TCP port | Type/Code + related policy |
| “gRPC HTTP/2 200 luôn thành công” | Có thể grpc-status non-zero | Đọc trailers và app logs |

## 16. Linux: đọc dải ephemeral, state và policy theo hướng

Các lệnh chỉ dùng để **đọc trạng thái** trên máy/router được cấp quyền, trong đúng network namespace. Không phải mọi cloud firewall hay NAT đều dùng Linux conntrack.

### 16.1. Dải cổng và socket thực

```bash
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
ss -tn
ss -tin
ss -uan
ip -br addr
ip -4 route get 198.51.100.20
ip -4 route show table all
ip -6 route show
ip -4 rule show
```

`ip_local_port_range` là dải kernel Linux thường dùng để tự cấp local port, **không phải dải translated port của NAT gateway**. Ứng dụng có thể bind cổng riêng. `ss` chỉ là snapshot tại thời điểm đo; các socket ngắn có thể biến mất trước khi chạy lệnh. Với container/VM cần xác định đúng network namespace và nơi NAT thực sự diễn ra.

### 16.2. Xem rule và conntrack mà không làm gián đoạn flow

```bash
sudo nft -a list ruleset
sudo iptables -S INPUT
sudo iptables -S OUTPUT
sudo iptables -S FORWARD
sudo iptables -t nat -S
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
sudo conntrack -L -s 10.24.8.42
sudo conntrack -S
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

Đối với router chuyển tiếp packet, lưu lượng thường liên quan FORWARD/NAT hooks; với socket local liên quan INPUT/OUTPUT. Có thể có bridge/eBPF/hardware offload hoặc policy khác không hiển thị trong iptables compatibility layer. Phải đọc rule order, hook/priority, counter, interface và địa chỉ **ở đúng phía NAT**. Conntrack entry có thể chứa original/reply tuple, trạng thái, timeout, zone và NAT fields; không thấy entry trong bảng đang xem có thể do sai namespace/zone hoặc NAT ở gateway ngoài.

**Không chạy `conntrack -F`, `conntrack -D`, `iptables -F`, `nft flush ruleset` hoặc `sysctl -w` để thử trên production.** Chúng có thể xóa state/rule và gây gián đoạn rộng.

## 17. Windows: local port và Windows Defender Firewall

```powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv4 show dynamicport udp
netsh int ipv6 show dynamicport tcp
netsh int ipv6 show dynamicport udp

Get-NetTCPConnection |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

Get-NetFirewallRule -Enabled True -Direction Outbound |
  Select-Object DisplayName,Name,Action,Profile,Direction

Get-NetFirewallRule -Enabled True -Direction Inbound |
  Select-Object DisplayName,Name,Action,Profile,Direction
```

`Get-NetTCPConnection` có thể hiển thị nhiều phiên tới remote port 443 với local ephemeral khác nhau. `Get-NetUDPEndpoint` không cung cấp đầy đủ remote UDP tuple/NAT binding trên mọi nền tảng. Windows firewall rule còn có thể phụ thuộc profile, application/service, interface và address filter; một dòng `Action=Allow` không bảo đảm packet match.

```powershell
# Với một rule cụ thể đã xác định từ log/policy
$rule = Get-NetFirewallRule -Name 'Example-Rule-Name' -ErrorAction SilentlyContinue
if ($null -ne $rule) {
  Get-NetFirewallPortFilter -AssociatedNetFirewallRule $rule
  Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $rule
}

Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed
curl.exe -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' 'https://api.demo.example/health'
```

`Test-NetConnection` chỉ xác nhận TCP connect tới peer thử nghiệm, **không xác nhận TLS/certificate/HTTP**. Nếu client dùng proxy, remote IP của công cụ có thể là proxy. Không disable host firewall hoặc endpoint security để “chứng minh” giả thuyết khi chưa có phê duyệt.

## 18. Curl: tách DNS, TCP, TLS và HTTP

```bash
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Các giá trị thời gian `curl -w` là **mốc tích lũy**, không phải các khoảng cần cộng. `http_code=000` thường nghĩa chưa nhận HTTP response; xem exit code và stderr để phân biệt DNS, TCP, TLS và timeout. `curl -I` là HEAD, có thể khác GET về route/cache/policy. Chỉ thử GET ở endpoint được phép, không gửi POST lặp vào production để dò rule.

```bash
# Khi endpoint được phép thử cả hai họ địa chỉ
curl -4 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
curl -6 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
```

Một IPv4 flow thành công không chứng minh IPv6 route/firewall/Neighbor Discovery/Packet Too Big cũng hoạt động. Đừng thay Host, tắt kiểm TLS bằng `-k` hoặc bỏ proxy quản lý để có “200” nếu không có quyền; điều đó làm thay đổi đường/policy đang điều tra.

## 19. Tcpdump: bắt bốn điểm của một phiên TCP

Packet capture chỉ có giá trị khi đặt ở **đúng interface và đúng mặt NAT**. Ví dụ sau dành cho hệ thống Linux có quyền quan sát, thay tên interface/địa chỉ theo topology thực:

```bash
# Client: thấy source private và cổng ephemeral của socket
sudo tcpdump -i eth0 -nn -s 0 -w client.pcap \
  'host 198.51.100.20 and tcp port 443'

# LAN NAT gateway: trước SNAT và sau reverse NAT
sudo tcpdump -i lan0 -nn -s 0 -w nat-lan.pcap \
  'host 10.24.8.42 and host 198.51.100.20 and tcp port 443'

# WAN NAT gateway: thấy translated public port (có thể không phải 51520)
sudo tcpdump -i wan0 -nn -s 0 -w nat-wan.pcap \
  'host 198.51.100.20 and tcp port 443'

# Server side, chỉ khi được phép và đúng cổng dịch vụ thực
sudo tcpdump -i eth0 -nn -s 0 -w server.pcap \
  'tcp port 443'
```

Nếu mạng có DNAT sang cổng khác hoặc reverse proxy terminate TCP/TLS, filter phía server phải khớp **connection và cổng sau chuyển đổi**, không giữ cứng 443. Với cloud CNI, veth, overlay, VPN, hardware offload hoặc multi-WAN, một điểm bắt có thể nhìn packet trước NAT, sau NAT hoặc dạng encapsulated khác. **Không thấy packet chưa đồng nghĩa firewall đã drop.**

### 19.1. Ghép cùng packet qua hai phía NAT

Với NAT L3/L4 **không terminate TCP**, TCP SEQ/ACK và nội dung transport thường tương ứng qua phép đổi IP/cổng; có thể ghép timestamp, flags, SEQ/ACK, payload length và NAT translation log. NAT cập nhật checksums vì địa chỉ/cổng thay đổi. Nếu một TCP/L7 proxy mở upstream socket mới, **SEQ/ACK và cổng không cần khớp**; phải dùng proxy connection IDs, HTTP request ID hoặc distributed trace.

### 19.2. Ma trận bốn ranh giới

| Client pcap | NAT LAN | NAT WAN | Server pcap | Giả thuyết ưu tiên |
| --- | --- | --- | --- | --- |
| Có SYN | Có SYN | Không thấy SYN | Không thấy | Route/NAT/firewall egress hoặc sai điểm bắt |
| Có SYN | Có SYN | Có SYN | Không thấy | WAN/ISP/cloud ingress hoặc server capture thiếu |
| Có SYN | Có SYN | Có SYN | Nhận SYN, gửi SYN-ACK | Bắt đầu truy **SYN-ACK chiều về** |
| Không có SYN-ACK | Không có SYN-ACK | Có SYN-ACK | Server đã gửi | Reverse NAT/state/ACL/route WAN→LAN |
| Không có SYN-ACK | Có SYN-ACK sau NAT | Có SYN-ACK | Server đã gửi | Client subnet/host/NIC hoặc capture client |
| Có SYN-ACK, gửi ACK | Hai chiều đầy đủ | Hai chiều đầy đủ | Server thấy ACK | TCP handshake đã qua; kiểm TLS/HTTP/data |

**Giới hạn:** đồng hồ các điểm bắt có thể lệch; SPAN mirror có thể quá tải; tcpdump có dropped capture packets, filter quá hẹp hoặc offload GSO/GRO/TSO. Một checksum “incorrect” trong capture outbound có thể do checksum offload, không tự chứng minh packet wire lỗi.

### 19.3. Chỉ bắt đủ dữ liệu cần thiết

`-s 0` có thể thu payload nhạy cảm (token/cookie nếu plaintext). Hãy giới hạn cửa sổ, IP/port, nơi lưu, quyền truy cập và chính sách xóa dữ liệu. Nếu giảm snaplen, cần giữ đủ L2/VLAN/IP/TCP/UDP/ICMP headers và options phục vụ việc đọc; không cắt ngắn rồi kết luận gói không có thông tin.

## 20. Wireshark: xác nhận port đảo chiều và ACK

```text
# Mỗi dòng là một display filter riêng
tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 10.24.8.42 && tcp.port == 443
ip.addr == 198.51.100.20 && tcp.port == 443
ip.addr == 203.0.113.10 && tcp.port == 443
tcp.stream == 3

# UDP/DNS/QUIC/ICMP
udp.port == 53
udp.port == 443
dns
quic
icmp
icmpv6
```

Đây là **display filters**, không phải tcpdump capture filters. `tcp.stream == 3` chỉ là index trong **một bản bắt**; số này không có cùng ý nghĩa trong file capture khác.

Mở SYN-ACK và ghi source IP:port, destination IP:port, flags, timestamp và capture interface. Hãy đối chiếu SYN liên quan, ACK number, original/translated tuple; nếu SYN-ACK ở NAT WAN nhưng không tới client thì ưu tiên reverse translation/ACL/state/return route, không đọc một số port tách khỏi flow.

**Wireshark TCP Retransmission là heuristic** trên các packet công cụ đã nhìn thấy, không phải log vị trí mất gói. ACK có thể bị mất chiều về, packet có thể reorder, hoặc bản bắt thiếu dữ liệu. Cần so bản gửi và ACK hai phía trước khi kết luận.

## 21. Đọc flow log: ALLOW chiều đi không chứng minh ALLOW chiều về

Giả sử log của **client-subnet stateless ACL**:

```text
2026-12-08T10:15:22+07:00
direction=EGRESS action=ALLOW rule=acl-client-100
src=10.24.8.42 src_port=51520
dst=198.51.100.20 dst_port=443 proto=TCP flags=SYN

2026-12-08T10:15:22+07:00
direction=INGRESS action=DENY rule=acl-client-140
src=198.51.100.20 src_port=443
dst=10.24.8.42 dst_port=51520 proto=TCP flags=SYN,ACK
```

Hai dòng log **không mâu thuẫn**. Request SYN outbound được phép; reply SYN-ACK inbound bị từ chối theo rule khác vì **destination port 51520**. Nếu server/gateway capture xác nhận đúng phiên và thời điểm, có bằng chứng mạnh để điều tra client-subnet return ACL. Một policy inbound “destination TCP/443” sẽ không match SYN-ACK này.

Cùng phiên ở **NAT WAN** có thể hiện:

```text
SYN:     203.0.113.10:42017 -> 198.51.100.20:443
SYN-ACK: 198.51.100.20:443 -> 203.0.113.10:42017
```

Nếu tìm port **51520** ở WAN log, có thể không thấy vì NAT dùng **42017**. Nếu kiểm client host firewall với port **42017**, cũng có thể sai vì sau reverse NAT client nhận ở 51520.

### 21.1. Ý nghĩa giới hạn của các action

| Action/status | Điều tối thiểu hỗ trợ | Điều chưa chứng minh |
| --- | --- | --- |
| ACCEPT/ALLOW | Policy tại điểm log cho lưu lượng qua theo định nghĩa nền tảng | TCP/TLS/HTTP end-to-end thành công |
| REJECT/DENY/DROP | Một policy từ chối packet/flow ở chặng đó | Rule sai hay cần mở rộng vô điều kiện |
| INVALID/NO_STATE | Stateful tracker không có trạng thái phù hợp | Packet độc hại; có thể failover/routing bất đối xứng |
| NO_ROUTE | Thiếu đường chuyển tiếp ở thiết bị đó | Cần mở cổng |
| RESET | Có sự kiện đóng/reset theo cách sản phẩm ghi | Reset chắc do backend hoặc firewall nào tạo |

Một số cloud flow logs có sampling/aggregation và chỉ chứa source/destination/cổng/allow-reject theo một khoảng, **không log mỗi packet hay TCP flags**. Nếu log thiếu chi tiết, không bịa ra cổng/flags/reason. Đối chiếu timestamps, interface/zone, route, IP family và các điểm đo khác.

## 22. Cây quyết định truy chiều đi và chiều về

```mermaid
flowchart TD
    A["Client timeout hoặc ứng dụng lỗi"] --> B["DNS, IP peer, source ephemeral port"]
    B --> C{"Client gửi SYN/UDP datagram?"}
    C -->|Không| D["Socket / route / client egress firewall"]
    C -->|Có| E{"Server/ingress nhận packet?"}
    E -->|Không| F["Chiều đi: ACL / NAT / WAN / route"]
    E -->|Có| G{"Server phát reply?"}
    G -->|Không| H["Server listener / host firewall / app"]
    G -->|Có| I{"Reply đến NAT WAN / return gateway?"}
    I -->|Không| J["Server subnet outbound ACL / route / WAN"]
    I -->|Có| K{"Reply được reverse NAT tới client subnet?"}
    K -->|Không| L["Conntrack / HA / NAT / return policy"]
    K -->|Có| M["Client subnet ACL / host firewall / TCP TLS HTTP"]
    D --> N["Thu bằng chứng, kiểm đúng flow và điều kiện"]
    F --> N
    H --> N
    J --> N
    L --> N
    M --> N
```

Mỗi bước phải có **điểm quan sát cụ thể**:
 
| Câu hỏi | Đo ở đâu | Cần ghi gì |
| --- | --- | --- |
| Client có gửi request transport? | Socket/NIC client | Local IP:ephemeral, remote IP:service, protocol, SYN/UDP |
| Egress client cho qua? | Host/subnet egress | Rule ID, outbound tuple, timestamp |
| NAT có tạo mapping? | LAN/WAN gateway | Original/reply tuple, public IP/port |
| Server nhận request? | Server ingress | Pcap, listener, firewall |
| Server có gửi phản hồi? | Server egress | SYN-ACK hoặc UDP response, source/dst |
| Server outbound policy? | Server subnet ACL | Destination client/NAT ephemeral |
| Reply tới đúng gateway? | NAT WAN ingress | Public destination port, return route |
| NAT reverse đúng? | NAT LAN egress | Private destination port và conntrack state |
| Client nhận packet? | Client subnet/host | Inbound ACL, socket/capture |
| Ứng dụng trả kết quả? | Client/edge/server logs | TCP/TLS/HTTP/gRPC status và latency |

Phương pháp hiệu quả là tìm **điểm cuối đã trực tiếp thấy packet** và **điểm đầu không thấy packet sau khi loại trừ sai capture/filter**. Không đọc một log ALLOW ở chiều đi rồi cho rằng toàn bộ đường đi và về đều thông.


## 23. Tình huống A — ACL stateless chặn SYN-ACK tại subnet client

**Dữ liệu giả định:** Client `10.24.8.42:51520` gửi SYN tới `198.51.100.20:443`. Egress ACL cho phép TCP dst 443; server nhận SYN, phát SYN-ACK. NAT gateway đưa packet về LAN, nhưng client subnet ingress ACL ghi DENY cho `src=S:443, dst=C:51520`. Client liên tục retransmit SYN.

**Kết luận:** có bằng chứng **reply bị chặn ở client subnet ingress**, không phải server “không nghe cổng 443”. Người phụ trách policy cần so source CIDR được phép, destination ephemeral port range thật, priority và rule association; **không mở inbound destination TCP/443 ở client** rồi kỳ vọng SYN-ACK match.

**Xác minh sau chỉnh có quyền:** pcap client thấy SYN-ACK và ACK tương ứng, log ACL không còn DENY cho đúng flow, TLS/HTTP tới endpoint thật thành công. Đồng thời kiểm rule mới không vô tình cho phép traffic inbound không thuộc yêu cầu.

## 24. Tình huống B — Server subnet outbound thiếu translated port

**Dữ liệu giả định:** Server `S:443` nhận SYN từ NAT `203.0.113.10:42017` và phát SYN-ACK tới destination port **42017**. Server security group stateful cho phép reply, nhưng **subnet ACL stateless outbound** chỉ cho TCP destination 49152–65535. Packet tới 42017 bị deny.

**Kết luận:** return ACL ở **server subnet outbound** không phù hợp mapped NAT port của phiên; **dải ephemeral trên client (ví dụ source 51520)** không quyết định cổng WAN mà server phải trả. Cần đo dải/tuple NAT thực, protocol, source/destination CIDR và rule order trước khi đề xuất policy.

**Kiểm chứng:** log server outbound ACL ghi chính xác drop tới port 42017; sau thay đổi được phê duyệt, client nhận SYN-ACK. Nếu platform hỗ trợ stateful rule và policy ở nhiều lớp, chỉ mở ACL trong phạm vi yêu cầu, không áp dải rộng từ mọi IP.

## 25. Tình huống C — HA failover giữ VIP nhưng mất connection state

**Dữ liệu giả định:** TCP session established qua firewall A. Sau failover, firewall B sở hữu cùng public VIP nhưng **không có entry conntrack cũ**. B ghi `NO_SESSION`/`INVALID` khi nhận reply về mapped port trước đó. Các kết nối TCP mới hoạt động, phiên cũ timeout.

**Kết luận:** nghi thiếu HA state synchronization hoặc return path đi qua thiết bị không có state. **Giữ cùng public IP không bảo đảm giữ TCP/NAT session.** Xác minh state table, original/reply tuple, HA logs, packet trên A/B và TCP ACK ở client. Không mở mọi cổng tạm thời inbound để che việc mất state.

**Kiểm chứng:** nếu kiến trúc yêu cầu session continuity, thử một kết nối **đã established trước failover** trong lab; kiểm packet qua failover và ứng dụng hoàn tất. Test chỉ với connection mới không chứng minh flow cũ sống được.

## 26. Tình huống D — Routing bất đối xứng qua hai stateful firewalls

**Dữ liệu giả định:** Client→server qua firewall A, tạo state. ECMP/BGP/PBR khiến server→client đi firewall B; B không chia sẻ state và log drop reply theo `out_of_state`, dù server thật sự đã gửi SYN-ACK.

**Kết luận:** khả năng tương tác giữa **return route** và **stateful firewall** gây mất reply. Không nhất thiết service TCP/443 down hoặc rule inbound server sai. Cần chụp route/FIB và pcap cả hai chiều, log A/B cùng timestamp, state sync và ownership gateway.

**Không nên làm:** thêm rule cho phép mọi packet có TCP ACK bit trên B. ACK bit không chứng minh flow hợp lệ và nới policy có thể không phù hợp yêu cầu an toàn.

## 27. Tình huống E — DNS query được phép nhưng UDP response không về

**Dữ liệu giả định:** C gửi UDP source 53121 tới resolver `192.0.2.80:53`; server gửi UDP source 53 tới C:53121. ACL client subnet ingress chỉ cho phép **UDP destination 53**, nên reply không match.

**Kết luận:** đã nhầm cổng nguồn của response với destination port. Với stateless ACL, cần định nghĩa chính sách reply phù hợp **source resolver, destination client ephemeral range và UDP**. Với stateful firewall, xem UDP conntrack/timeouts và source peer.

**Biến thể:** resolver gửi truncated response rồi client thử TCP/53; nếu chỉ cho UDP/53 có thể fail trong trường hợp này. Nếu client dùng DoH/DoT, cần kiểm protocol/port thực thay vì mặc định DNS luôn UDP/53. Sau xử lý đo DNS reply và kết quả phân giải, rồi mới đo HTTPS/TLS.

## 28. Tình huống F — HTTP/3-only thất bại, HTTP/2 fallback tốt

**Dữ liệu giả định:** Client HTTP/3 gửi QUIC UDP/443 từ source 53510, PAT thành public port 62001. Edge đã phát response UDP tới 62001, nhưng gateway phía client không có UDP state/return rule phù hợp; browser fallback sang HTTP/2 TCP/443 vẫn tải trang.

**Kết luận:** HTTP/2 thành công **không chứng minh UDP/QUIC chiều về được phép**. Kiểm flow logs UDP, NAT mapping, UDP idle timer, packet capture hai phía và QUIC qlog/handshake nếu có. Không đọc sự kiện TCP retransmission để suy QUIC packet loss. Phải xác minh client/curl build thực sự hỗ trợ HTTP/3 nếu dùng `--http3-only` làm đối chứng.

**Kiểm chứng:** thử HTTP/3-only tới đúng endpoint được phép, ghi HTTP version/peer, UDP two-way, handshake result; đối chiếu cùng URL bằng HTTP/2/TCP. Không thay đổi policy chỉ vì thấy UDP traffic mà chưa biết đó có đúng QUIC service hay không.

## 29. Tình huống G — NAT đổi public source port khi socket TCP cũ còn chạy

**Dữ liệu giả định:** Client private socket `10.24.8.42:51520 → S:443` đang established. NAT ban đầu dùng `203.0.113.10:42017`; sau WAN failover flow tiếp tục ra bằng `203.0.113.11:49602` mà client **không mở SYN mới**. Server chỉ có socket cũ gắn với endpoint public trước.

**Kết luận:** NAT/PAT translated tuple đổi giữa một phiên là giả thuyết mạnh cho việc segment/ACK không còn được xử lý như kết nối TCP cũ. Kiểm state lifecycle, routing, firewall HA và server pcap; TCP retransmission chỉ là biểu hiện thiếu ACK, chưa tự nói packet bị drop ở đâu.

**Phân biệt:** nếu client **mở TCP connection mới** với local port mới và gateway chọn mapped port mới, đó có thể là hoạt động bình thường. Đừng gọi mọi port change là lỗi.

## 30. Tình huống H — Client nhận HTTP 403 từ WAF sau đổi IP egress

**Dữ liệu giả định:** WAN failover làm egress public IP đổi; TCP handshake/TLS vẫn hoàn tất, ứng dụng nhận HTTP 403. WAF log cho thấy rule IP allowlist từ chối source public mới, đúng request ID.

**Kết luận:** chính sách HTTP/WAF đã tạo phản hồi; ít nhất những packet cần để gửi HTTP 403 **đã về tới client**, nên không có cơ sở nói phản hồi bị chặn ở cổng ephemeral cho request này. Vấn đề có thể là source IP đã đổi kích hoạt WAF policy. Chuyển đội bảo mật kiểm egress inventory và rule, không mở dải ephemeral hoặc tắt WAF.

## 31. Tình huống I — TCP handshake tốt, tải TLS/HTTP lớn bị treo

**Dữ liệu giả định:** SYN/SYN-ACK/ACK chạy, HTTP response nhỏ tốt. Qua VPN, response lớn bị retransmit; thiết bị phát **ICMPv4 Fragmentation Needed Type 3/Code 4** nhưng return firewall lọc thông điệp đó. Với IPv6, loại tương ứng là **ICMPv6 Packet Too Big Type 2/Code 0**.

**Kết luận:** nghi PMTU black hole, không phải quy luật “mọi TCP reply tới port động đều bị chặn”. Cần ghép **ICMP quoted original packet**, reported MTU, tunnel overhead, TCP MSS, thời điểm retransmission và bản bắt hai chiều. Không áp DF của IPv4 cho IPv6. Thay đổi MTU/MSS hoặc ICMP policy chỉ do chủ sở hữu mạng thực hiện có kiểm chứng.

## 32. Tình huống J — Reply qua subnet ACL nhưng bị host firewall chặn

**Dữ liệu giả định:** Server phát SYN-ACK tới NAT mapped port; NAT WAN nhận và reverse về client port 51520. Client subnet ingress ACL ghi ALLOW cho đúng packet, nhưng Windows host firewall ghi drop vì profile/process/rule scope chưa khớp.

**Kết luận:** vấn đề ở host firewall, không phải NAT WAN hay ACL subnet. Kiểm đúng local port, process, network profile, firewall logs và state; chỉ thay rule cụ thể được phê duyệt. Sau đó xác nhận SYN-ACK đến **TCP socket** và TLS/HTTP request hoàn tất, không chỉ đến NIC.

## 33. Ma trận chọn kiểm chứng tiếp theo

| Quan sát | Kết luận giới hạn | Nguồn kiểm kế |
| --- | --- | --- |
| Client thấy SYN đi, server chưa thấy | Chưa xác định ranh giới mất chiều đi | Host egress, subnet ACL, NAT, WAN, server pcap |
| Server nhận SYN và phát SYN-ACK | Server tạo reply; cần theo đường về | Server outbound ACL và WAN |
| Server subnet outbound DENY dst port 42017 | Reply bị chặn ở server boundary | Mapped NAT range, rule order, CIDR |
| NAT WAN nhận SYN-ACK tới 42017, LAN không thấy | Nghi reverse NAT/state/filter hoặc capture sai | Conntrack original/reply, NAT policy |
| NAT LAN trả SYN-ACK tới 51520, client không thấy | Nghi client subnet/host path | ACL ingress, host firewall, NIC |
| Client nhận SYN-ACK và gửi ACK, TLS lỗi | TCP handshake đã hoàn tất | SNI/ALPN/cert, proxy, MTU, packet loss |
| Một stateful FW ghi INVALID sau failover | State/context thiếu là khả năng | HA state sync, asymmetry, timeout |
| DNS UDP response bị deny đích 53121 | Client return ACL có thể chặn | Resolver source, UDP rule/state |
| HTTP/3-only fail, HTTP/2 TCP tốt | Path/protocol khác biệt | UDP flow, QUIC listener/qlog, NAT |
| WAF ghi HTTP 403 cùng request ID | L7 policy tạo response | Rule/identity/source IP ở WAF |
| Packet lớn treo, ICMP PTB bị deny | PMTUD là nghi vấn | Tunnel MTU, ICMP, packet size, MSS |
| Cloud flow log ACCEPT nhưng client timeout | Một ranh giới đã cho phép | Xác minh điểm kế và chiều reply |
| Traceroute có `*` giữa đường, hop sau phản hồi | ICMP control-plane có thể bị hạn chế | Không suy forward loss; thử dịch vụ thật |

## 34. Thực hành lab: lập bảng cổng đi và về

### 34.1. Mô hình được phép thử

Trong một lab cách ly có client `C=10.24.8.42`, server `S=198.51.100.20` và NAT gateway public `203.0.113.10`. Client mở TCP từ local port 51520 tới `S:443`; NAT sử dụng translated port 42017. Có một stateless ACL ở client subnet và một ACL ở server subnet. **Không tắt firewall, không xóa conntrack, không mở rule rộng.**

Điền bảng **theo tuple nhìn thấy tại từng boundary**:

| Boundary | Hướng | Source IP:port | Destination IP:port |
| --- | --- | --- | --- |
| Client subnet | Outbound | ? | ? |
| Server subnet | Inbound | ? | ? |
| Server subnet | Outbound | ? | ? |
| Client subnet | Inbound | ? | ? |

**Lời giải minh họa:**

| Boundary | Hướng | Source IP:port | Destination IP:port |
| --- | --- | --- | --- |
| Client subnet | Outbound | `10.24.8.42:51520` | `198.51.100.20:443` |
| Server subnet | Inbound | `203.0.113.10:42017` | `198.51.100.20:443` |
| Server subnet | Outbound | `198.51.100.20:443` | `203.0.113.10:42017` |
| Client subnet | Inbound | `198.51.100.20:443` | `10.24.8.42:51520` |

**Điều kiện:** topology giả định NAT nằm giữa hai subnet, ACL được đánh giá trước/sau NAT như bảng. Với cloud private link, reverse proxy, DNAT hoặc NAT nhiều lớp, tuple thực **có thể khác**. Không dán bảng minh họa thành rule ở một hệ thống thật nếu chưa xác nhận điểm policy.

### 34.2. Quy trình xác minh không phá state

1. Ghi local ephemeral source port, server IP:service-port, protocol/IPv4/IPv6 và timestamp.
2. Bắt TCP SYN/SYN-ACK trên client, NAT LAN/WAN và server đồng thời nếu được phép.
3. Ghi conntrack mapping original/reply và ACL matched rule/counters.
4. Nếu server không phát SYN-ACK, kiểm listener/host firewall và server capture trước khi quy reply blocked.
5. Nếu reply rời server nhưng dừng ở server outbound ACL, ghi destination mapped port; nếu đến NAT nhưng không qua LAN, kiểm reverse NAT/state.
6. Nếu reply đến client subnet nhưng không tới TCP socket, kiểm client host firewall.
7. Chỉ khi được phê duyệt mới điều chỉnh một rule có phạm vi nhỏ, kèm rollback, rồi thử lại **cùng endpoint và loại flow**.
8. Thử một kết nối mới có ephemeral port khác để biết rule có vô tình chỉ mở một cổng đơn lẻ hay không.
9. Xác nhận DNS/TCP/TLS/HTTP hoặc UDP/QUIC kết quả cuối cùng, không dừng ở ALLOW log.

Không dùng phép thử bằng cách tạm “allow all TCP/UDP 0–65535 từ Internet” hoặc shutdown firewall: cách đó làm thay đổi quá nhiều điều kiện, gây rủi ro bảo mật và không tạo bằng chứng root cause đáng tin.

## 35. Bài tập kiểm tra với lời giải

### Bài 1 — Cổng đích của TCP SYN-ACK?

Client local `C:51520` kết nối `S:443` không NAT. **Đáp án:** SYN-ACK từ source port 443 tới destination port 51520. Stateless ACL client inbound cần xét đích 51520, không phải đích 443.

### Bài 2 — Phân biệt cổng client và NAT

NAT dịch C:51520 thành public :42017. **Đáp án:** reply WAN đến public port 42017; sau reverse NAT, reply LAN đến C:51520. Hai ACL ở hai ranh giới có thể thấy **hai cổng đích khác nhau**.

### Bài 3 — Stateful có cần mở ephemeral inbound tường minh?

Một stateful firewall cho phép client outbound TCP/443. **Đáp án:** nếu có state hợp lệ, reply matching connection có thể được tự cho phép tùy platform/policy; không cần mở toàn bộ ephemeral. Nhưng stateless ACL khác trên đường vẫn có thể deny, và state mất/failover cũng có thể làm rớt reply.

### Bài 4 — Client egress ALLOW nhưng vẫn timeout

Server phát SYN-ACK, client không nhận. **Đáp án:** tiếp tục theo chiều về server egress→WAN→NAT→client ACL→host. Một outbound ALLOW không chứng minh inbound reply.

### Bài 5 — Server ACL sai dải cổng

Server egress chỉ cho TCP destination 49152–65535; NAT mapped destination 42017. **Đáp án:** reply có thể bị chặn tại server ACL; không giải quyết bằng mở client inbound dst443. Cần xác định translated port range thật và policy scope.

### Bài 6 — UDP DNS

C gửi UDP 53121→53; resolver trả 53→53121; client ACL inbound chỉ cho đích UDP/53. **Đáp án:** policy không match reply vì destination port 53121. Nếu stateless, cần rule return hợp lệ; nếu stateful, cần xem UDP mapping/idle timer.

### Bài 7 — TCP failover không giữ state

Sau failover VIP giữ nguyên nhưng firewall B ghi NO_SESSION và flow cũ timeout; flow mới tốt. **Đáp án:** nghi thiếu HA state sync hoặc return route bất đối xứng, không kết luận do cổng tạm thời bị chặn bởi ACL. Kiểm original/reply conntrack và HA log.

### Bài 8 — Port thay đổi nhưng không hỏng

Client mở một TCP connection **mới** dùng local port 51777, NAT chọn 43019, HTTPS trả 200. **Đáp án:** port mới là bình thường. Để nói NAT remap giữa phiên phải chứng minh **cùng socket cũ không có SYN mới** nhưng translated tuple đổi.

### Bài 9 — HTTP 403 có phải mất SYN-ACK?

Client nhận HTTP 403 và WAF ghi deny source IP mới. **Đáp án:** không phải bằng chứng mất SYN-ACK; HTTP 403 đã đến client cho request đó. Điều tra L7 WAF/identity/egress-IP policy.

### Bài 10 — IPv6 Packet Too Big

Router gửi ICMPv6 Type 2/Code 0 cho gói lớn nhưng firewall drop. **Đáp án:** kiểm PMTUD và ICMPv6 return policy; ICMPv6 không có TCP ephemeral destination port. Không áp phép mở TCP/51520 để chữa ICMPv6.

### Bài 11 — HTTP/3 trên UDP/443

HTTP/3-only timeout, HTTP/2 TCP hoạt động. **Đáp án:** chưa đủ kết luận backend lỗi; kiểm UDP return policy, NAT UDP timeout, QUIC listener, client/server qlog và MTU. TCP success không phủ định UDP failure.

### Bài 12 — SYN-ACK đến NIC nhưng không vào socket

Client NIC pcap thấy SYN-ACK, Windows host firewall ghi DROP theo rule profile. **Đáp án:** kiểm host firewall/process/profile; không sửa WAN ACL khi reply đã qua NAT/subnet.

### Bài 13 — gRPC báo lỗi dù HTTP 200

gRPC HTTP/2 trả `:status=200`, trailers `grpc-status=7`. **Đáp án:** RPC PERMISSION_DENIED; reply đã đến tầng gRPC. Chẩn đoán authorization/service logs thay vì mở inbound ephemeral.

### Bài 14 — Capture không thấy reply sau failover

Kỹ sư chỉ bắt ở WAN-A, route mới qua WAN-B. **Đáp án:** bản bắt chưa đủ; kiểm route/VRF và capture đúng WAN-B, so conntrack/flow logs trước khi khẳng định packet drop.

### Bài 15 — Thế nào là xác minh thành công?

Sau đổi ACL, một phép TCP connect mới hoạt động. **Đáp án:** nếu mục tiêu là phục hồi kết nối dài/UDP cụ thể, còn phải thử **đúng loại flow**, đúng endpoint, source/network path, NAT state và HTTP/gRPC result; kiểm rule không quá rộng, có rollback và log match.

## 36. Biên bản chẩn đoán và tiêu chí bàn giao

```text
Incident ID / timestamp ISO 8601 và timezone:
Client/source IP/interface/VPN/site/region:
DNS A/AAAA, IP peer thật, TLS/HTTP protocol và response:
Client socket local IP:ephemeral port / remote IP:service port:
Client dynamic port range, actual socket/packet port:
NAT/PAT public IP:mapped port, original/reply tuple:
Từng policy point: client host/subnet, NAT, server subnet/host:
Stateful hay stateless tại mỗi điểm; rule priority và attachment:
TCP SYN/SYN-ACK/ACK hoặc UDP request/reply timestamps:
Packet ở client, NAT LAN, NAT WAN và server:
Server egress ACL action, destination mapped ephemeral:
Client ingress ACL action, destination private ephemeral:
Conntrack state/timeout/HA sync/asymmetric return route:
IPv4/IPv6, ICMP PTB/Frag Needed nếu có:
Firewall ACCEPT/DENY/INVALID và rule IDs:
Capture filter/offset/offload, sampling và dữ liệu còn thiếu:
TLS handshake, HTTP/gRPC status, retry và latency:
Ranh giới cuối thấy reply, ranh giới đầu không thấy:
Giả thuyết được hỗ trợ và giả thuyết chưa loại trừ:
Owner/chính sách, thay đổi được cấp quyền, rollback:
Đo lại cùng endpoint, flow, giao thức và kết quả:
```

**Kết luận tốt:**

> “Client `10.24.8.42:51520` đã gửi SYN tới `198.51.100.20:443`; server nhận và phát SYN-ACK. NAT WAN nhận reply `S:443 → 203.0.113.10:42017` và reverse về `10.24.8.42:51520`. Client-subnet stateless ACL ghi DENY cho reply TCP destination 51520 theo rule `acl-client-140` cùng thời điểm. Chưa thấy SYN-ACK ở client. Bằng chứng hiện tại khoanh điểm chặn ở client subnet ingress; cần chủ sở hữu kiểm chính sách return traffic theo source/destination hợp lệ, sau đó kiểm lại TLS/HTTP.”

**Kết luận chưa đủ căn cứ:** “Mạng không vào HTTPS vì firewall chưa mở các cổng cao; cứ allow tất cả 1024–65535 từ mọi IP.” Cách nói này không xác định đúng chiều, flow, stateful/stateless, NAT, route, log hay yêu cầu bảo mật.

## 37. Kết luận và checklist hoàn thành

Một ca điều tra **lưu lượng phản hồi và cổng tạm thời trên đường về** đủ chất lượng khi:
 
1. **Đúng phiên:** source/client IP:ephemeral port, destination/service IP:port, TCP/UDP/QUIC, timestamp và socket/connection ID khi có.
2. **Đúng hai tuple:** request và reply ở từng ranh giới, kể cả NAT/PAT translated public port và private port sau reverse NAT.
3. **Đúng statefulness:** firewall nào tự cho phép return state, ACL nào đánh giá packet từng chiều, và conntrack/HA state có còn không.
4. **Đúng hướng:** ở client ingress reply thường tới ephemeral port; ở server egress reply thường tới **client/NAT ephemeral port**. Xác định source CIDR, priority, attachment và IP family.
5. **Đúng tuyến:** ghi return route, VRF/ECMP/HA, firewall/NAT nào giữ state; không quy drop vào sai thiết bị.
6. **Đúng giao thức:** TCP có SYN/SYN-ACK, UDP không có TCP handshake, QUIC có migration/loss riêng, ICMP/ICMPv6 không có TCP/UDP ports.
7. **Đúng tầng ứng dụng:** tách TCP connect khỏi TLS và HTTP/gRPC status; 401/403/404 không tự chứng minh firewall L3/L4 drop.
8. **Có bằng chứng:** packet capture, flow log rule ID, conntrack, timestamps, khả năng capture thiếu và những giả thuyết chưa kiểm.
9. **An toàn:** không tắt firewall, flush state hoặc mở dải ephemeral rộng vô điều kiện; mọi thay đổi thuộc chủ sở hữu policy, có least privilege và rollback.
10. **Đo lại:** xác nhận packet phản hồi, TCP/UDP/QUIC state, TLS và kết quả ứng dụng bằng **đúng luồng lỗi ban đầu** hoặc điều kiện đối chứng tương đương.

Thông điệp trọng tâm: **cổng dịch vụ trên chiều đi thường trở thành source port trên chiều về; destination port của reply là cổng tạm thời của client hoặc cổng đã được NAT dịch**. Chỉ khi xác định đúng 5-tuple, điểm đặt policy, cơ chế stateful/stateless, NAT binding và đường phản hồi mới có cơ sở nói firewall đang chặn ở đâu. Đây là cách thực hành **NETWORK_TROUBLESHOOTING**: đo packet và log theo từng ranh giới, khoanh nguyên nhân thay vì thay đổi chính sách theo phỏng đoán.
