# Nhận diện luồng bị gián đoạn khi ánh xạ NAT thay đổi

Một kết nối HTTPS đang tải dữ liệu đột ngột đứng lại sau khi router chuyển từ đường Internet chính sang đường dự phòng. Máy client vẫn có IP hợp lệ, DNS vẫn trả đúng địa chỉ, VPN hoặc WAN mới vẫn “up”, nhưng các socket TCP cũ timeout trong khi **kết nối mới lại thành công**. Một nguyên nhân cần kiểm chứng là ánh xạ **Network Address Translation (NAT)** hoặc trạng thái theo dõi luồng (**connection tracking, conntrack**) đã thay đổi giữa phiên: gói tiếp theo đi ra với địa chỉ/cổng công khai khác, hoặc gói phản hồi không còn khớp binding đang tồn tại.

Bài thuộc chương **NAT và conntrack**, trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là phân biệt sự gián đoạn do NAT mapping, mất conntrack state, routing bất đối xứng, firewall, retransmission TCP, timeout UDP/QUIC và sự cố DNS/TLS/HTTP bằng **bằng chứng đo được**. Không thay timeout, xóa conntrack table, mở firewall hay thêm SNAT khi chưa xác minh luồng và hậu quả.

> **Quy ước ví dụ:** địa chỉ `198.51.100.20`, `203.0.113.10`, `203.0.113.11`, `192.0.2.80` thuộc các dải TEST-NET dành cho tài liệu; `10.24.8.42` và `10.24.8.1` là địa chỉ LAN giả định. Các sơ đồ, tuple, thời điểm và log trong bài là dữ liệu lab **minh họa**, không phải trace của một mạng đang chạy. Chỉ kiểm tra hệ thống được phép, và xử lý pcap/conntrack logs như dữ liệu vận hành có thể nhạy cảm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải đúng **SNAT, DNAT, PAT/NAPT, conntrack, original tuple, reply tuple, flow state** và phân biệt chúng với routing/firewall.
2. Viết bảng **trước NAT – sau NAT** cho cả chiều đi và về của một phiên TCP/UDP, khớp nguồn/đích/cổng trong packet capture và log.
3. Nhận biết khi **external source IP hoặc source port đổi giữa phiên**, khi binding hết hạn, bị evict, không được chuyển trong failover hoặc khi reply đến gateway không giữ state.
4. Giải thích vì sao **TCP thường đứt khi NAT đổi tuple đang sử dụng**, còn UDP/QUIC có thể có cơ chế khôi phục theo ứng dụng/connection migration, nhưng không được bảo đảm.
5. Kiểm tra conntrack status/counters/read-only config trên Linux cùng route, firewall, load balancer và cloud NAT telemetry.
6. Phân biệt timeout của conntrack, timeout của ứng dụng, TCP retransmission/backoff, keepalive và NAT port exhaustion.
7. Dùng **packet capture hai phía NAT** và thời gian đồng bộ để phân lập điểm cuối cùng thấy packet; lập báo cáo có giới hạn bằng chứng và phép kiểm chứng phục hồi.

## 2. Trước tiên: NAT mapping là gì, còn conntrack là gì?

**NAT** biến đổi địa chỉ IP và đôi khi cổng trong header packet khi packet đi qua một thiết bị hoặc dịch vụ. **PAT/NAPT** là dạng NAT nhiều kết nối dùng chung một IP bằng cách phân biệt các cổng vận chuyển. **Conntrack** là chức năng lưu trạng thái các luồng mà firewall/NAT có thể dùng để áp policy và duy trì ánh xạ nhất quán qua chiều phản hồi.

| Thành phần | Vai trò | Nếu trạng thái bị thay đổi |
| --- | --- | --- |
| **SNAT** | Sửa source IP và có thể source port của packet đi ra | Đầu xa có thể nhìn thấy source endpoint mới |
| **DNAT** | Sửa destination IP/port để chuyển traffic vào host nội bộ | Gói mới có thể được chuyển đến backend khác nếu policy thay |
| **PAT/NAPT** | Nhiều flow private chia sẻ public IP bằng port mappings | Port reuse/collision hoặc pool exhaustion ảnh hưởng flow |
| **Conntrack table** | Ghi tuple/hướng/trạng thái/timeout; hỗ trợ reverse NAT và stateful firewall | Reply có thể bị coi là `INVALID` hoặc không còn match NAT binding |
| **Routing/FIB** | Chọn next hop/interface/VRF cho đích | Đổi gateway có thể đẩy cùng flow qua NAT instance khác |
| **Stateful firewall** | Dựa vào state, policy và tuple của flow | Reply ngoài state có thể bị drop dù route đúng |
| **Ứng dụng/transport** | TCP/QUIC/UDP app quản lý connection và deadline | Retries/reconnect có thể che hoặc khuếch đại vấn đề NAT |

Không phải mọi router, cloud NAT hay firewall đều sử dụng **Linux netfilter conntrack**. Tên trường và khả năng export state khác nhau theo sản phẩm. **NAT mapping** là khái niệm giao thức/vận hành rộng hơn; lệnh `conntrack` và `nf_conntrack_*` áp dụng khi dataplane liên quan dùng Linux conntrack trong đúng namespace/zone.

### 2.1. NAT không tự tạo route hay quyền truy cập

SNAT có thể khiến cloud nhìn thấy một IP nguồn khác, nhưng **không sửa được** route chiều về nếu gateway/attachment không chuyển packet đúng, và cũng không tự cho phép traffic bị chặn bởi WAF hoặc firewall. DNAT có thể chuyển port 443 vào một server private, nhưng server vẫn cần listener, host firewall, route và đường phản hồi phù hợp. NAT và routing/firewall là các quyết định liên quan, **không đồng nghĩa**.

### 2.2. Năm thông tin thường dùng để nhận diện flow

Flow IP/TCP hoặc UDP thường được phân biệt bằng **5-tuple**:

```text
(source IP, source port, destination IP, destination port, transport protocol)
```

Ví dụ `(10.24.8.42, 51520, 198.51.100.20, 443, TCP)`. Khi SNAT/PAT hoạt động, người nhận phía ngoài có thể thấy tuple khác: `(203.0.113.10, 42017, 198.51.100.20, 443, TCP)`. Các thiết bị còn xét **network namespace, conntrack zone, ingress interface, VRF, tenant, NAT pool, protocol timeout và policy**; không giả định 5-tuple đủ để liên kết mọi log sau khi có proxy hoặc nhiều tầng NAT.

## 3. Topology mẫu: hai phía một NAT gateway

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42:51520"] --> L["LAN<br/>10.24.8.0/24"]
    L --> G["NAT gateway<br/>LAN 10.24.8.1<br/>WAN 203.0.113.10"]
    G == "SNAT/PAT<br/>203.0.113.10:42017" ==> W["WAN / Internet"]
    W --> S["Server S<br/>198.51.100.20:443"]
    N["Conntrack state<br/>original ↔ reply"] -. "Giữ phép ánh xạ hai chiều" .-> G
```

Trong một phiên TCP đang chạy, giả sử gateway đã chọn một binding:

| Điểm đo | Hướng đi C → S | Hướng về S → C |
| --- | --- | --- |
| **A. LAN, trước SNAT** | `10.24.8.42:51520 → 198.51.100.20:443 TCP` | `198.51.100.20:443 → 10.24.8.42:51520 TCP` |
| **B. WAN, sau SNAT** | `203.0.113.10:42017 → 198.51.100.20:443 TCP` | `198.51.100.20:443 → 203.0.113.10:42017 TCP` |

Đây là hai cách quan sát **cùng một flow giả định**, không phải hai kết nối TCP khác nhau. Khi gateway nhận phản hồi dành cho `203.0.113.10:42017` và binding còn hợp lệ, nó thực hiện reverse translation để đưa tới `10.24.8.42:51520`. Nếu state không tồn tại, hoặc phản hồi đi vào **gateway khác**, packet có thể không được chuyển về C.

### 3.1. Bảng ánh xạ là dữ liệu có thời gian sống

NAT state có thể được tạo từ packet đầu tiên của flow, cập nhật khi thấy traffic và hết hạn theo protocol/state hoặc chính sách. Nó cũng có thể bị xóa do restart, memory pressure, failover không đồng bộ state, thay cấu hình NAT pool hoặc thay interface/route. **Binding TCP established thường được giữ lâu hơn nhiều trạng thái UDP**, nhưng thời gian thực khác nhau theo hệ điều hành/cloud/firewall và không nên đoán một ngưỡng chung.

### 3.2. Hai chiều packet phải khớp cùng bản dịch

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42:51520
    participant N as NAT gateway
    participant S as Server 198.51.100.20:443
    C->>N: SYN 10.24.8.42:51520 → S:443
    Note over N: Tạo binding sang 203.0.113.10:42017
    N->>S: SYN 203.0.113.10:42017 → S:443
    S-->>N: SYN-ACK S:443 → 203.0.113.10:42017
    N-->>C: SYN-ACK S:443 → 10.24.8.42:51520
    C->>N: ACK / TLS / HTTP qua cùng flow
    N->>S: Forward + dùng lại NAT binding
```

Nếu chỉ bắt ở client, bạn sẽ **không thấy IP public/port sau SNAT**. Nếu chỉ bắt ở server, bạn sẽ **không thấy IP private/port trước SNAT**. Muốn nói một binding đã đổi, cần log NAT translation hoặc capture ở **ít nhất hai mặt phù hợp** cùng cửa sổ thời gian.

## 4. Trước/sau NAT khi binding thay đổi giữa phiên

Giả sử lúc 10:00:00 một phiên TCP đã thiết lập qua ISP-A:

```text
10:00:00 — LAN: 10.24.8.42:51520 → 198.51.100.20:443 TCP
10:00:00 — WAN-A: 203.0.113.10:42017 → 198.51.100.20:443 TCP
10:00:01 — S phản hồi về 203.0.113.10:42017; C nhận bình thường
```

Lúc 10:05:00, gateway chuyển đường ra ISP-B và một policy mới áp SNAT:

```text
10:05:00 — LAN: 10.24.8.42:51520 → 198.51.100.20:443 TCP
10:05:00 — WAN-B: 203.0.113.11:49602 → 198.51.100.20:443 TCP
10:05:00 — S nhận packet có source endpoint MỚI khi phiên cũ
            vẫn gắn với 203.0.113.10:42017
10:05:01 — ACK/response còn gửi tới binding cũ hoặc S bỏ qua packet
            không thuộc phiên TCP cũ; C thấy retransmission/timeouts
```

**Điều đã quan sát trong ví dụ:** cùng source private và destination TCP, nhưng WAN tuple được dịch sang **IP/cổng mới** sau thay đổi route/NAT. Đó là dấu hiệu mạnh ánh xạ không còn ổn định. Tuy nhiên, để nói **sự cố bắt nguồn từ đổi NAT** cần kiểm thời điểm packet thất bại, conntrack state, log WAN failover, xử lý ở server và chiều về.

### 4.1. Vì sao TCP thường không tiếp tục khi public tuple đổi?

Một TCP connection bên server gắn với cặp endpoints theo địa chỉ/cổng. Nếu giữa phiên nó nhận một segment từ **source IP/port mới** với sequence number thuộc kết nối cũ, segment ấy thông thường **không thuộc socket TCP established cũ**. Server có thể trả RST, drop hoặc xử lý theo policy, nhưng không tự “gắn” segment mới vào phiên cũ. Ứng dụng thường phải **mở kết nối mới** và, nếu thích hợp, tiếp tục công việc bằng ứng dụng (range request, retry an toàn, session resumption).

Không kết luận mọi TCP failover đều buộc đứt phiên: nếu hệ thống HA đồng bộ **state và NAT external address**, hoặc giữ được đường/tuple và return route, phiên có thể tiếp tục. Cần chứng minh mapping trước/sau thực sự đổi.

### 4.2. Một source port mới không chắc luôn là lỗi

Nếu client **chủ động mở TCP connection mới**, nó có thể dùng ephemeral port mới; NAT cũng có thể chọn translated port khác. Đó là **bình thường**. Dấu hiệu cần điều tra là **tuple phía ngoài đổi trong khi client vẫn nghĩ đang sử dụng cùng connection**, hoặc mapping đổi không tương ứng với một kết nối mới ở phía trong.

Để phân biệt, theo dõi TCP SYN/SYN-ACK/FIN/RST, địa chỉ/cổng client private, sequence/ACK và socket identity; không chỉ so hai dòng access log có IP/cổng khác nhau cách vài phút.

## 5. Conntrack original/reply tuples: đọc sao cho không nhầm

Trên Linux netfilter, một entry conntrack thường lưu thông tin **hướng original** và **hướng reply** (với tên trường phụ thuộc tool/version). Ví dụ minh họa:

```text
tcp 6 431900 ESTABLISHED
  src=10.24.8.42 dst=198.51.100.20 sport=51520 dport=443
  src=198.51.100.20 dst=203.0.113.10 sport=443 dport=42017
  [ASSURED]
```

**Ý nghĩa:** tuple original mô tả hướng khởi tạo ở góc nhìn conntrack; tuple reply là tuple dự kiến cho packet ngược lại. Với SNAT/PAT, bạn có thể thấy original source private và reply destination external translated IP/port. Một số công cụ hiển thị thêm NAT status flags, counters, mark, zone, labels, timeout, TCP state và offload flags.

Không đọc hai nhóm `src=... dst=...` thành “hai clients khác nhau”. Chúng biểu diễn **hai hướng liên quan** của flow đã theo dõi. Các entry DNAT có mẫu ngược về địa chỉ: original đích public, reply nguồn private backend. Sự diễn giải chính xác còn tùy hook, namespace, zone và kiểu NAT.

### 5.1. Conntrack có phải danh sách TCP sockets?

**Không.** Conntrack theo dõi packets đi qua host/router theo policy dataplane; nó có thể có entry cho **traffic forward** mà không có ứng dụng local nào mở socket. `ss -tin` liệt kê TCP socket của kernel local, không nhất thiết thấy socket client nằm phía sau gateway. Ngược lại, cloud managed NAT có state riêng mà Linux `conntrack -L` trên một VM không truy cập được.

### 5.2. TCP conntrack state khác TCP socket state

`ESTABLISHED` trong conntrack là cách tracker mô hình hóa flow, không tự chứng minh application request thành công. Nó có thể còn một lúc sau khi ứng dụng đã fail; có flow chỉ một chiều, TCP handshake bất thường, hoặc NAT state stale. **[ASSURED]** là một trạng thái/flag của conntrack, không phải cam kết kết nối đầu cuối khỏe và được server chấp nhận.

## 6. Các kiểu thay đổi NAT mapping gây gián đoạn

| Kiểu sự kiện | Điều quan sát ở flow | Nghi vấn cần kiểm |
| --- | --- | --- |
| **WAN failover đổi public IP** | Source public IP đổi giữa phiên | NAT policy theo interface, HA/state sync, route |
| **PAT đổi source port** | Private 5-tuple vẫn cũ nhưng external port đổi | Mapping cũ hết hạn/mất; NAT allocator; failover |
| **Conntrack entry timeout** | Entry biến mất sau idle; reply sau đó không match | UDP/TCP state timeout, keepalive/cadence, firewall |
| **Conntrack table đầy/eviction** | New flows fail, entries bị drop hoặc không tạo | Count/max, insert_failed/drop counters, memory |
| **NAT gateway restart/upgrade** | Nhiều established flows gián đoạn cùng thời điểm | Reboot/state persistence, active/standby synchronization |
| **Asymmetric routing qua hai NAT devices** | Egress từ NAT-A, reply vào NAT-B thiếu state | Next hop, ECMP, return route, HA design |
| **NAT pool/port range thay đổi** | New/continued mappings dùng IP/cổng khác | Pool rules, translated tuple logs, port utilization |
| **CGNAT upstream thay mapping** | Gateway site giữ private/WAN tuple nhưng public Internet tuple đổi | Đo ở ISP/remote peer và CGNAT telemetry nếu có |
| **DNAT/VIP target đổi** | Luồng mới tới backend mới; luồng cũ có thể đi khác nếu state mất | LB flow pinning/state, backend health, DNAT rules |
| **NAT hairpin/loopback path đổi** | Cùng hostname hoạt động từ Internet, lỗi trong LAN | Internal DNS, hairpin SNAT/DNAT, route chiều về |
| **UDP NAT rebinding** | UDP source port ngoài thay sau idle/đổi mạng | QUIC migration/path validation, app peer binding |
| **Container/service mesh SNAT** | Pod/node source thay sau reschedule/egress policy | CNI conntrack, node NAT, pod IP, overlay route |

**Cảnh báo về tương quan:** flow fail đúng lúc failover không tự chứng minh thiếu NAT state; trong cùng thời điểm có thể có route withdrawal, tunnel down, DNS resolver outage, health-check fail hoặc return-path change. Cần log và packet từ hai phía để tách biến.

## 7. TCP, UDP và QUIC phản ứng khác nhau

### 7.1. TCP: connection gắn với endpoints

TCP dựa trên địa chỉ/cổng của hai endpoint để định danh socket. Nếu NAT state biến mất nhưng external address/port được tái tạo **y hệt** và đường trở về vẫn đúng, flow có thể phục hồi mà ứng dụng không cần biết; nếu đổi tuple, socket phía xa thường không chấp nhận dữ liệu như thuộc phiên cũ. Kiểm **SYN/SYN-ACK, established data, ACK/retransmission, RST và timeout**.

Một chuỗi TCP retransmission sau NAT failover là **triệu chứng**, không chỉ ra chính xác packet bị drop ở NAT hay server. Bắt ở LAN và WAN để biết sender đang phát lại packet với tuple nào, và reply có quay về đúng external address/port không.

### 7.2. UDP: không có TCP handshake, state thường dựa vào thời gian

UDP không có connection ở tầng vận chuyển. Nhiều NAT/firewall theo dõi một **UDP pseudo-flow** dựa vào tuple và idle timer. Nếu application không gửi datagram đủ thường xuyên, mapping có thể hết hạn. Gói inbound không tạo được mapping tương ứng có thể bị drop. Một datagram outbound sau thời gian idle có thể lập **binding mới** với port khác.

Vì vậy, một dịch vụ VoIP, DNS over UDP, gaming hoặc telemetry có thể “mất phản hồi sau khi im lặng” dù lệnh thử ban đầu thành công. Phải phân biệt **ứng dụng chủ động dừng gửi**, **NAT UDP timeout**, **firewall UDP policy** và **server thay peer**.

### 7.3. QUIC: kết nối có thể chịu NAT rebinding, nhưng không phải lúc nào cũng được

QUIC trên UDP dùng **Connection IDs**, path validation và các cơ chế xử lý rebinding/migration theo implementation. Nếu public IP/port của client đổi, một số QUIC connections có thể tiếp tục nếu server nhận diện CID/path và chính sách cho phép. Tuy nhiên:

- Không phải mọi implementation, proxy, firewall hay server đều cho phép mọi kiểu migration.
- CID có thể đổi hoặc có độ dài không cố định; short-header CID không self-describing.
- Thay IP/port có thể kích hoạt **path validation**, anti-amplification limit, congestion reset và độ trễ ngắn.
- Một số ứng dụng/proxy gắn session vào địa chỉ mạng/identity khác nên vẫn timeout hoặc reconnect.
- QUIC packet numbers/ACK frames của 1-RTT được bảo vệ; **pcap UDP không có secrets không cho biết chi tiết loss recovery**.

Một HTTP/3 request tiếp tục thành công sau chuyển Wi-Fi→4G **có thể** do QUIC migration, cũng có thể ứng dụng retry trên connection mới. Phải xem **client/server QUIC event logs/qlog**, request ID và connection identity, không suy từ UDP 5-tuple đơn lẻ.

### 7.4. HTTP/2, HTTP/3 và retry có thể che flow break

Client/proxy có thể reconnect và tự gửi lại GET an toàn, khiến người dùng chỉ thấy tăng latency. Với POST/PUT hoặc thao tác có side effect, retry không được bảo đảm an toàn nếu thiếu idempotency key/logic phía server. Phân tích NAT failure nên ghi **socket lifecycle, HTTP request attempts và gRPC retry/deadline** để phân biệt “phiên transport đứt” với “giao dịch nghiệp vụ cuối cùng vẫn thành công”.

## 8. NAT binding timeout và conntrack timeout

Một entry có thể bị xóa khi không có packet mới đủ lâu, nhưng **không có giá trị timeout duy nhất** áp cho tất cả TCP/UDP/ICMP/NAT. Linux conntrack có các timer theo protocol và TCP state; cloud NAT, router gia đình, firewall và CGNAT có policy khác. Thay đổi dựa vào **state đang dùng tại thời điểm lỗi**, không dựa vào bài viết khác hoặc suy con số mặc định.

| Giao thức/tình trạng | Cần quan sát | Sai lầm thường gặp |
| --- | --- | --- |
| TCP chưa established | SYN/SYN-ACK/ACK, half-open state timer | Dùng established timeout để giải thích SYN timeout |
| TCP established | Last activity, retransmission, conntrack TCP state, FIN/RST | Cho rằng không có payload thì connection chắc còn mãi |
| TCP đóng/FIN/TIME_WAIT | Entry cleanup/reuse, socket state | Đếm entry cũ như flow đang hoạt động |
| UDP request/reply | Datagrams hai chiều, UDP timeout/stream timer | Coi UDP là socket TCP “established” theo nghĩa handshake |
| UDP one-way/keepalive | Mức idle timer thực và cadence gửi | Tăng keepalive mà không kiểm overhead/quyền |
| QUIC sau migration | CID/path validation, UDP tuple/time, qlog | Giả định QUIC luôn sống qua mọi NAT rebinding |

### 8.1. Keepalive không đồng nghĩa tự chữa NAT

Ứng dụng hoặc transport có thể dùng keepalive để giảm nguy cơ NAT idle timeout, nhưng keepalive cần phù hợp giới hạn mạng, thiết bị, pin/băng thông và chính sách. **TCP keepalive của OS** có thể có chu kỳ dài hơn NAT idle timeout; **HTTP/2 ping**, **QUIC PING** hoặc UDP application heartbeat có ý nghĩa khác nhau. Nếu keepalive đi qua **đường khác** hoặc không được NAT tracker coi là activity hợp lệ, mapping vẫn có thể mất.

Không tăng tần suất keepalive hàng loạt để “giữ kết nối mãi”: có thể làm tăng tải, chi phí mobile/battery và che lỗi state synchronization. Trước tiên đo idle period, mapping lifetime và yêu cầu application.

### 8.2. Conntrack đầy thường gây lỗi theo mẫu khác

Khi bảng conntrack hết chỗ, các flow mới có thể không được track/forward, trong khi một số established flow cũ vẫn hoạt động. Nếu sự cố báo “đang có socket cũ bình thường, chỉ connection mới timeout”, hãy kiểm **count/max, insert_failed, drop**, queue, NAT port exhaustion và connection rate — thay vì mặc định mapping của tất cả flow đã đổi.

Một log `table full, dropping packet` là dấu hiệu về áp lực conntrack, nhưng còn phải xác minh **đúng namespace/zone** và counter theo thời điểm; đừng tăng `nf_conntrack_max` tùy tiện vì có tác động memory và không xử lý nguyên nhân sinh nhiều flow.

## 9. CGNAT, NAT nhiều tầng và lỗi do port bên ngoài đổi

Trong một site có modem/router NAT và nhà mạng dùng **Carrier-Grade NAT (CGNAT)**, một flow có thể bị dịch **hai lần**:

```mermaid
flowchart LR
    C["Client<br/>10.24.8.42:51520"] --> R["Router site<br/>100.64.1.10:42017"]
    R --> I["ISP CGNAT<br/>203.0.113.10:60312"]
    I --> S["Server<br/>198.51.100.20:443"]
```

`100.64.0.0/10` là không gian địa chỉ shared cho môi trường nhà mạng; trong sơ đồ, IP `100.64.1.10` là ví dụ. Public peer phía server thấy `203.0.113.10:60312` chứ không thấy NAT mapping nội bộ của site. Vì vậy:

- Site router `conntrack` có thể **vẫn ổn định** trong khi mapping CGNAT upstream đổi.
- Một phép `curl` đi qua proxy có thể báo **remote peer proxy**, không thể hiện IP egress mà server nhìn thấy.
- Đối chiếu **server access/network log** hoặc một endpoint kiểm tra egress thuộc phạm vi được phép, và log nhà mạng nếu có; không suy từ IP WAN của modem rằng đó là IP public thực.
- CGNAT có thể giới hạn **số cổng khả dụng** trên mỗi subscriber; khi cần điều tra, xem cổng/byte/session limits của dịch vụ thay vì chỉ nhìn băng thông.

**NAT hairpin** cũng có thể tạo tình huống “gọi qua public hostname ở LAN lỗi, gọi từ Internet lại được”: client nội bộ truy cập IP public của chính site, cần DNAT và có thể cần SNAT hairpin để bảo đảm reply quay qua thiết bị phù hợp. Kiểm split DNS, hairpin rules và source thực tại backend trước thay đổi.

## 10. Routing bất đối xứng và NAT state

Một flow có thể ra qua **NAT-A** nhưng phản hồi đi vào **NAT-B** vì ECMP, BGP failover, gateway routing hoặc cloud attachment không nhất quán:

```mermaid
flowchart LR
    C["Client"] --> A["NAT-A<br/>giữ binding"]
    A --> S["Server"]
    S -. "Reply theo route mới" .-> B["NAT-B<br/>không có state"]
    B -. "Drop / no reverse mapping" .-> C
```

NAT-B có thể drop reply vì không có binding, hoặc xử lý theo một mapping khác; **phản hồi không qua NAT-A** nên không được reverse NAT đúng về client. Đây là lỗi state/path, không nhất thiết là “TCP server treo”.

### 10.1. Asymmetric routing không tự động hỏng mọi mạng

Định tuyến L3 thuần có thể cho hai chiều đi đường khác nhau nếu route hợp lệ. Vấn đề thường xuất hiện khi NAT/stateful firewall cần thấy **cả hai hướng** hoặc có policy reverse-path filtering. Muốn xác định:

1. Bắt packet trên **ingress/egress cả NAT-A và NAT-B** trong cửa sổ lỗi.
2. Ghi translated 5-tuple tại điểm gửi và packet reply thực sự tới gateway nào.
3. Xem conntrack/state sync/HA failover counters, route/policy trước/sau.
4. Kiểm các giới hạn của capture/log: hardware offload, ECMP hash, NAT zones, VRF.
5. Nếu HA design yêu cầu bảo toàn session, xác minh phương thức **state replication và ownership của public VIP** chứ không chỉ thấy standby node “up”.

Không đề xuất “ép mọi traffic quay về NAT-A” khi chưa xét kiến trúc redundancy và chính sách; sửa định tuyến cần phối hợp chủ sở hữu mạng.

## 11. Khi hai NAT gateways cùng giữ một public VIP

Một cụm active/standby có thể chuyển quyền sở hữu một **public IP/VIP giống nhau** giữa node A và B. Trong trường hợp này, **source IP public không đổi** nên chỉ nhìn NAT external IP không đủ xác định state được bảo toàn.

Có ít nhất ba khả năng:

| Sau failover | Binding và reply behavior | Dấu hiệu |
| --- | --- | --- |
| **State replication đầy đủ** | B có NAT mapping và connection state phù hợp; route/MAC/VIP ownership đúng | Flow cũ có thể tiếp tục; pcap reply về client |
| **VIP giữ nhưng NAT table không đồng bộ** | B nhận packet có public IP/cổng cũ nhưng không biết reverse translation | Old flows timeout; new flows có thể tạo mapping và chạy |
| **State có nhưng route/policy sai** | B có entry nhưng reply bị lọc/đưa sai interface | Conntrack hiện diện, drop counters/route lookup bất thường |

Để nói một **flow cũ thực sự sống qua failover**, cần quan sát packet/ACK/response sau chuyển node, không chỉ bảng HA báo `state: active`. Một phép kiểm bằng **connection mới** sẽ không chứng minh continuity của connection trước failover.

## 12. Đọc trạng thái NAT/conntrack trên Linux mà không sửa cấu hình

Các lệnh sau chỉ là **ví dụ đọc-only** ở gateway Linux có dùng conntrack và trong namespace được phép. Chúng có thể cần quyền quản trị để xem đầy đủ. Trường/đường dẫn có thể khác theo kernel, iproute2, nftables/iptables và cấu hình platform; không có công cụ hoặc entry không đồng nghĩa thiết bị **không NAT**.

### 12.1. Xem route, rule, interfaces và netfilter

```bash
# Chỉ đọc route/interface
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 198.51.100.20 from 10.24.8.42 iif lan0

# Xem trạng thái forwarding IPv4, không ghi
sysctl net.ipv4.ip_forward

# nftables: duyệt ruleset, chú ý nat hook/prerouting/postrouting
sudo nft -a list ruleset

# Nếu dùng iptables frontend, xem các rule NAT/filter
sudo iptables -t nat -S
sudo iptables -S FORWARD
```

**Lưu ý:** `ip route get ... from ... iif ...` mô phỏng kernel lookup theo thông tin đầu vào; không gửi gói thật và không chứng minh rule NAT/conntrack đã được áp dụng. Với policy routing theo fwmark/VRF, tunnel, eBPF/XDP, offload hoặc namespace khác, kết quả có thể khác flow thật. `nft -a list ruleset` hay `iptables -S` cho biết rule hiện hành nhưng không tự nói flow đã khớp rule nào; cần counters/trace nếu được phép.

### 12.2. Xem conntrack entries và counters

```bash
# Đọc bảng conntrack nếu công cụ đã được cài
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Lọc theo source original nếu phiên bản conntrack hỗ trợ
sudo conntrack -L -s 10.24.8.42

# Thống kê tổng từ conntrack tool
sudo conntrack -S

# Các giá trị sysctl đọc-only thường gặp
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Một vài timer; tên/availability tùy kernel và module
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

Output `conntrack -L` có thể chứa **thông tin kết nối người dùng/địa chỉ đích**; chỉ đọc trong scope và giới hạn chia sẻ. Trên gateway bận, liệt kê cả bảng có thể nhiều dòng và gây chi phí; ưu tiên lọc theo IP/protocol và một phiên đang điều tra. Với cloud managed NAT hoặc thiết bị chuyên dụng, dùng **API/telemetry chính thức** thay vì mặc định lệnh Linux này tồn tại.

### 12.3. Ghi sự kiện conntrack trong cửa sổ ngắn

```bash
# Chỉ quan sát events theo thời gian, KHÔNG delete/flush state
# Phải có quyền và tránh output lớn trên gateway bận
sudo conntrack -E -p tcp
```

Tùy kernel/module/event masks/tool version, event có thể bao gồm **NEW, UPDATE, DESTROY**, tuple, state và timeout. **Không thấy event DESTROY không chứng minh entry không bị xóa**: netlink events có thể bị drop, không được bật, monitor bắt đầu muộn hoặc flow xử lý ở dataplane/offload khác. Nếu cần đo nguyên nhân timeout, ghép với conntrack snapshot **trước và sau** cùng NAT/route logs.

**Không dùng `conntrack -D`, `conntrack -F` hoặc ghi `sysctl -w` trên production để “kiểm tra”**: đó là thao tác phá state, có thể làm rớt hàng loạt kết nối.

## 13. Hiểu netfilter NAT hook và tình huống binding không đổi theo rule mới

Trên Linux netfilter, NAT thường tham gia xử lý packet ban đầu của connection, thiết lập binding trong conntrack; các packet tiếp theo của cùng flow dùng **state đã lưu** thay vì chạy lại toàn bộ quyết định NAT giống packet đầu. Vì vậy:

- **Đổi rule NAT không nhất thiết làm mọi established flow lập tức đổi mapping.**
- Nếu state còn giữ binding cũ, traffic có thể tiếp tục dùng public IP/port cũ cho đến khi connection hết hạn/đóng.
- Nếu state mất hoặc traffic đi vào **conntrack zone/namespace khác**, cùng 5-tuple private có thể được **xử lý như flow mới**, chọn binding khác.
- DNAT và SNAT có thể phối hợp; một capture trên chặng trung gian có thể thấy tuple đã đổi một phần.
- Rule counter tăng không tự chứng minh **đúng** luồng đang lỗi đã được NAT theo rule đó, đặc biệt trên box nhiều clients.

### 13.1. Hướng đi của một flow SNAT (khái quát)

```text
Client packet ingress (LAN)
  -> routing / policy / filtering (thứ tự phụ thuộc hook/context)
  -> SNAT decision in NAT postrouting for new flow
  -> create/retain conntrack NAT binding
  -> transmit WAN with translated source
Reply ingress (WAN)
  -> match conntrack reply tuple and reverse NAT
  -> route/filter toward LAN client
```

Đây là sơ đồ **khái niệm**, không thay thế sơ đồ hook priority chính xác trên mọi kernel, bridge/NAT/tunnel implementation. Packet capture trên interface không luôn phản ánh thứ tự xử lý netfilter tại mỗi hook; với hardware offload, một số packet bypass phần mềm.

## 14. Ghi nhận packet capture hai phía NAT

Mục tiêu của capture là ghép **cùng payload/sequence/time** qua hai tuple khác nhau. Chọn cửa sổ ngắn, lưu được **LAN ingress**, **WAN egress**, **WAN reply**, **LAN return**, và ghi NAT/conntrack event nếu có.

```bash
# Terminal A: phía LAN, trước SNAT
sudo tcpdump -i lan0 -nn -s 0 -w nat-lan.pcap \
  'host 10.24.8.42 and host 198.51.100.20 and tcp port 443'

# Terminal B: phía WAN, sau SNAT; cần filter theo tuple public thực
sudo tcpdump -i wan0 -nn -s 0 -w nat-wan.pcap \
  'host 198.51.100.20 and tcp port 443'

# Nếu điều tra UDP/QUIC, bắt UDP và ICMP báo MTU riêng
sudo tcpdump -i wan0 -nn -s 0 -w nat-udp.pcap \
  'host 198.51.100.20 and (udp port 443 or icmp or icmp6)'
```

**Hai mặt phải được bắt đồng thời** khi tái hiện sự cố, hoặc có timestamps đồng bộ đủ tốt. `-s 0` giữ header/payload và có thể thu dữ liệu nhạy cảm; chỉ dùng trên đường được phép, giới hạn lưu trữ và chia sẻ. Nếu IP thực sau NAT khác ví dụ hoặc server đổi IP do DNS/LB, phải đổi filter tương ứng.

### 14.1. Cách ghép TCP khi 5-tuple đổi qua NAT

Tại **một NAT L3/L4 thông thường không terminate TCP**, dãy TCP sequence/ACK và payload của một packet thường được giữ qua phép đổi địa chỉ/cổng, dù checksum phải được tính lại. Có thể ghép:

1. Timestamp trong cùng khoảng.
2. Cùng TCP flags (SYN, ACK, FIN, RST) và relative/absolute sequence.
3. Cùng TCP payload length và fingerprint của nội dung nếu bảo mật cho phép.
4. NAT mapping log original↔translated tuple.
5. Reply packet tương ứng đi ngược chiều, với tuple dịch ngược.

**Ngoại lệ:** TCP proxy/L7 gateway terminate connection và tạo kết nối khác; TCP SEQ/ACK sẽ **không trùng**. Offload GSO/GRO/TSO, checksum offload, packet capture loss và tunnel encapsulation cũng có thể thay kích thước packet hoặc thời điểm quan sát. Khi đó ưu tiên logs/connection IDs/trace thay vì ép so một đối một từng frame.

### 14.2. Wireshark display filters đọc theo mỗi phía

```text
# Dùng từng display filter, không nhập cả khối cùng lúc
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
tcp.flags.reset == 1
ip.addr == 10.24.8.42 && tcp.port == 443
ip.addr == 203.0.113.10 && tcp.port == 443
ip.addr == 203.0.113.11 && tcp.port == 443
udp.port == 443
icmp
icmpv6
```

Đây là **display filter** Wireshark, khác capture filter của tcpdump. Sau khi thay binding, gói WAN có thể xuất hiện với public IP **mới**; nếu chỉ lọc IP cũ, bạn sẽ tạo ra **false negative** và tưởng không có egress. Với DNAT, filter theo destination private ở phía nội bộ và public VIP ở phía ngoài.

### 14.3. Không thấy packet ở một điểm là bằng chứng có điều kiện

Một điểm capture không thấy packet có thể do:

- Bắt sai interface/namespace/VLAN/VRF/bridge hoặc thiếu tunnel inner/outer.
- NAT đã đổi IP/port nên filter loại mất packet.
- Hardware offload/fast path, SPAN quá tải, `tcpdump` dropped packets hoặc giờ lệch.
- Packet đi theo ECMP/đường backup khác.
- Flow bị drop trước điểm capture thật.

Chỉ sau khi kiểm capture coverage và so điểm đo kề nhau mới gán “packet biến mất giữa A và B”.

## 15. Quy trình khoanh vùng một phiên bị ngắt sau NAT

**Câu hỏi chủ đạo:** “Gói cuối cùng của **cùng phiên** còn được nhìn thấy ở đâu, với tuple nào, trước và sau thời điểm mất kết nối?” Thực hiện theo các bước có thể lặp lại:

1. **Chốt luồng ban đầu:** client IP:port private, server IP:port, protocol, timestamp, nếu có socket/connection/request ID.
2. **Chụp binding khi còn tốt:** original/reply conntrack tuple, public translated IP:port, egress interface/gateway, last activity, state/timeout.
3. **Ghi đúng thời điểm gián đoạn:** WAN failover, conntrack destroy event, NAT pool update, timeout, idle period, node restart hoặc port allocation errors.
4. **Theo dõi packet đầu tiên sau lỗi:** ở LAN, nó vẫn có original tuple cũ hay client đã mở socket khác? Có SYN mới hay chỉ ACK/data/retransmission của kết nối cũ?
5. **So WAN translated tuple:** source public/port còn như trước không? Nếu thay, trạng thái cũ có bị mất hay egress policy chuyển sang NAT khác?
6. **Tìm reply của server:** nó gửi về public tuple cũ, tuple mới, hoặc không phát phản hồi? Có TCP RST hoặc ICMP error nào không?
7. **Tìm nơi thiếu reverse NAT:** reply có tới gateway nào, conntrack của gateway đó có entry hợp lệ và firewall rule tương ứng không?
8. **Tách ứng dụng với transport:** TLS/HTTP timeout có xảy ra **sau** khi TCP retransmit nhiều lần hoặc do server tự trả lỗi? Kiểm log backend và deadline.
9. **Đối chứng bằng connection mới:** chạy một request mới có quyền sau khi ghi đủ dấu vết cũ; phân biệt “old connection đứt, new connection chạy” với outage toàn mạng.
10. **Viết kết luận có điều kiện:** xác định binding đổi, nơi flow bị drop và giới hạn đo; chỉ người có quyền mới xử lý routing/NAT/firewall rồi xác nhận phục hồi.

### 15.1. Bảng quan sát trước/sau cần lưu

| Thuộc tính | Trước sự cố | Sau sự cố | Ý nghĩa nếu khác |
| --- | --- | --- | --- |
| Client private 5-tuple | `10.24.8.42:51520 → S:443 TCP` | Vẫn giống | Có thể vẫn là một TCP socket cũ, cần kiểm SEQ/SYN |
| WAN external source | `203.0.113.10:42017` | `203.0.113.11:49602` | Binding/đường SNAT đã đổi |
| Gateway xử lý | NAT-A | NAT-B | Cần kiểm state sync và return route |
| Conntrack original/reply | Có, `ESTABLISHED` | Mất/khác zone | Có thể flow được coi là mới |
| TCP flags | ACK/data | ACK/retransmission, không SYN | Client có thể chưa reconnect |
| Server response | ACK/TLS/HTTP | RST hoặc không thấy | Cần xác minh capture server/đường về |
| Client result | HTTPS hoạt động | Timeout/connection reset | Triệu chứng, chưa đủ chỉ ra NAT nguyên nhân |
| New TCP connect | Chưa thử | Thành công | Hỗ trợ giả thuyết lỗi state cũ, không xác nhận nguyên nhân duy nhất |

**Phải giữ nguyên điều kiện so sánh.** Nếu “trước” là request từ client A và “sau” từ client B, source private và NAT mapping khác là điều bình thường. Nếu DNS trả đích khác hoặc load balancer chọn peer khác, không được gọi đó là “NAT tự đổi binding” khi chưa ghép lại luồng cụ thể.

## 16. Phân biệt NAT remapping với reconnect bình thường

Trong các ứng dụng dùng connection pool, browser, mobile VPN hoặc HTTP/2, nhiều socket có thể cùng tồn tại. Hai phép đo cho source ports khác nhau có thể do client **tự tạo connection mới**, không phải binding cũ bị thay.

| Bằng chứng | Reconnect hợp lệ | Đổi binding giữa phiên đáng nghi |
| --- | --- | --- |
| Client TCP capture | Có **SYN mới** với source port mới hoặc socket mới | Không thấy SYN mới, vẫn data/ACK/SEQ thuộc phiên cũ |
| Conntrack | Entry mới xuất hiện sau SYN/flow mới | Original tuple cũ xuất hiện với reply tuple/translated port mới bất thường |
| App logs | Connection closed rồi new connection open, có request mới | Application giữ connection và gặp retransmission/timeout |
| QUIC/UDP | UDP tuple đổi kèm migration hoặc new CID/session theo qlog | Unexpected rebinding, path validation fail hoặc server không nhận peer mới |
| Thời điểm | Phù hợp idle close, pool rotation hoặc browser behavior | Trùng NAT HA failover/restart/timeout/route flap |

**Đặc biệt với HTTP/2:** một TCP connection có thể chứa nhiều streams; khi connection đứt, client có thể retry một số requests qua kết nối mới. **Không kết luận từng HTTP request có NAT binding riêng** nếu chúng dùng chung socket. Với gRPC streaming, một NAT state change có thể ảnh hưởng stream dài đang chạy dù các unary RPC mới vẫn thành công.

## 17. Bảng tình trạng TCP: SYN, data, FIN, RST và timeout

| Capture trên LAN/WAN | Điều có thể kết luận | Nguồn kiểm tiếp |
| --- | --- | --- |
| Client gửi SYN nhưng không thấy WAN SYN | Chưa xác minh packet rời NAT | Route, firewall, conntrack table/full, wrong interface/filter |
| SYN WAN có translated tuple, server không nhận | Nghi đoạn WAN/ISP/remote ingress | Pcap hai bên, route/ACL/CGNAT |
| Server thấy SYN, gửi SYN-ACK tới public tuple, WAN không nhận | Nghi return path/ISP/NAT ownership | Remote egress, NAT ingress, routing |
| WAN thấy SYN-ACK nhưng LAN không thấy | Nghi reverse NAT/state/firewall hoặc capture | Reply tuple, conntrack state, FORWARD rules |
| Established data LAN, WAN tuple đổi, server gửi RST | Bằng chứng mạnh endpoint ngoài không thuộc TCP socket cũ | NAT failover/state logs, TCP tuple/SEQ |
| Established data LAN, WAN không thấy | Gói bị lọc/route khác hoặc capture sai | NAT state/zone, policy, route, counters |
| Server ACK tới public tuple cũ, gateway mới nhận không có state | Return path/state mismatch khả dĩ | HA state sync, public VIP ownership, conntrack |
| FIN/RST bình thường và client mở SYN mới | Session lifecycle hợp lệ | Application pool, idle timeout, server keepalive |
| TCP retransmission tăng, không có RST | Có packet/ACK chưa được xác nhận ở client | Pcap hai chiều, NAT tuple và server log |

Khi server gửi RST, không tự xác định ngay “NAT sai”: RST cũng có thể do ứng dụng đóng socket, firewall TCP reset, proxy timeout hoặc segment không thuộc socket hiện tại. Cần xem **RST source đúng chặng, sequence context, NAT mapping và server-side events**.

### 17.1. TCP retransmission là triệu chứng của thiếu ACK

Nếu client retransmit các byte sau failover, có ít nhất ba khả năng:

1. Packet **không rời gateway** vì conntrack/policy/route.
2. Packet rời gateway qua **binding mới**, nhưng server không công nhận là cùng TCP connection.
3. Packet tới server theo binding cũ, nhưng **ACK chiều về** bị drop vì route/NAT state.

Chỉ `tcp.analysis.retransmission` trong Wireshark không phân biệt được ba nguyên nhân đó. Ghép ACK/SEQ và bản bắt trước–sau NAT là phép đo quyết định.

## 18. UDP và QUIC: đọc timeout theo chu kỳ hoạt động thực tế

Một ứng dụng UDP có thể gửi datagram sau 45 giây idle và bị lỗi vì binding chỉ tồn tại ngắn hơn khoảng đó tại một NAT cụ thể. Nhưng **45 giây không phải mặc định phổ quát**; phải đo/đọc timeout thực. Với UDP, không có TCP SYN để xác nhận “flow mới”, nên cần:

- Socket/client session ID hoặc QUIC Connection ID/qlog theo quyền.
- Datagrams trước và sau idle, source private/translated port, destination, protocol.
- Conntrack NEW/DESTROY hoặc state snapshot trong cửa sổ.
- Server nhận từ source endpoint nào; nó có ràng buộc peer tuple/session không?
- Reply server có quay về đúng public mapping mới hay vẫn dùng mapping cũ?

### 18.1. Ví dụ UDP request/response sau idle

```text
t=0 s    Client 10.24.8.42:53001 → S:50000 UDP
         NAT maps to 203.0.113.10:41001
t=1 s    Server reply to 203.0.113.10:41001, client receives
t=90 s   No application datagrams in this period (giả định)
t=91 s   Conntrack old entry no longer present at gateway
t=92 s   Client sends again with same private tuple
         NAT maps to 203.0.113.10:49231
t=93 s   Server still sends unsolicited data to 203.0.113.10:41001
         -> old binding no longer exists; client misses response
```

**Hỗ trợ giả thuyết:** entry đã mất trước packet mới; NAT chọn external port mới; server phản hồi tới port cũ vì giữ endpoint của phiên trước. **Chưa biết nguyên nhân entry mất** nếu không có timer/event/log: có thể idle expiration, eviction, manual flush, failover hoặc NAT device restart.

### 18.2. Endpoint-dependent mapping/filtering

Một số NAT tái sử dụng external binding hoặc cho inbound packets khác nhau tùy **remote IP/port**. Điều này có thể ảnh hưởng UDP peer-to-peer, STUN/TURN, VoIP và QUIC. Không gán mọi NAT vào một nhãn “full cone” dựa trên một phép thử; hành vi **mapping** và **filtering** là hai vấn đề riêng, còn môi trường thực có thể thay đổi theo policy, timeout và tầng NAT.

Khi điều tra app UDP đã được phép, cần ghi **remote peer thực**, NAT binding theo từng peer và policy inbound. Một UDP datagram bất kỳ gửi tới public port không chứng minh app được phép nhận từ tất cả nguồn.

### 18.3. QUIC connection migration: không trộn với NAT port mapping

QUIC có thể chuyển từ tuple cũ sang tuple mới theo path validation; trong qlog, xem packet received/sent/lost, path validated/failed, transport/application close reason và connection identity. Với HTTP/3, đo cùng request ID/protocol; một trang web thành công nhờ **fallback HTTP/2/TCP** không chứng minh QUIC cũ tiếp tục chạy.

## 19. Port exhaustion: hết cổng PAT không phải “mapping đổi”

Một public IPv4 có số lượng cổng TCP/UDP hữu hạn theo giao thức và chính sách allocation. Khi rất nhiều flow cùng tranh một pool địa chỉ/cổng, NAT có thể không tạo được mapping mới. Dấu hiệu thường thấy:

- New connections timeout/failed connect tăng trong khi một số established flows vẫn hoạt động.
- NAT logs báo **port allocation failure**, pool exhaustion hoặc giới hạn sessions/subscriber (tên khác nhau theo platform).
- Nhiều clients/containers dùng chung SNAT public IP, một đích hoặc tập đích có traffic burst cao.
- Thêm workload/deploy mới làm số flow tăng đột biến; counter failures tăng đồng thời.

### 19.1. Không suy số cổng sẵn có bằng cách đếm 65.535 đơn giản

Port 0/reserved ranges, policy, per-destination tuple reuse, protocol separation, port preservation, collision, quotas và các địa chỉ trong NAT pool ảnh hưởng số mapping dùng được. Một số NAT có thể dùng cùng external port với những remote endpoints khác nhau nếu hành vi mapping/filtering cho phép; một số khác không. **Không áp công thức một public IP = đúng N concurrent connections** nếu chưa biết platform và policy.

### 19.2. Phép kiểm

Đối chiếu NAT pool utilization, failed allocations, conntrack count/max, new-flow rate, 5-tuple distribution, backend connection pooling, retries và timestamps. Với cloud NAT, đọc các metric **drops, out-of-ports, active connections/allocations** theo dịch vụ cụ thể. Một log `no free ports` mạnh hơn suy luận từ pcap thiếu SYN-ACK, nhưng vẫn cần xem nó có đúng scope/time/tenant hay không.

## 20. Cloud NAT và Kubernetes: điểm giữ state không nằm ở VM

Đường cloud có thể có SNAT tại node egress, NAT gateway managed, load balancer, firewall appliance hoặc service mesh. Các state có thể nằm ngoài VM ứng dụng. Do đó:

| Nơi điều tra | Điều phải xác định | Bằng chứng |
| --- | --- | --- |
| VM/client | IP nguồn, route, socket/UDP session, DNS | `ip route get`, socket metrics, pcap |
| Kubernetes pod | Pod IP, container network namespace, CNI policy | Pod/host dataplane logs, CNI metadata |
| Node/egress gateway | SNAT address/port, conntrack namespace/zone | Conntrack/log/capture đúng node |
| Cloud NAT gateway | Public egress IP, port allocation, flow lifetime | Cloud NAT metrics/logs chính thức |
| LB/firewall appliance | L4 state, DNAT/SNAT, HA sync, ACL | Per-flow logs/state, VIP/route |
| Server/Internet peer | Source public tuple và TCP/UDP response | Peer capture, application/network logs |

**Lưu ý namespace:** `conntrack -L` trong pod hoặc VM có thể không thấy bảng state của **node** hoặc managed NAT. Một tuyến dùng cloud NAT ngoài VM có thể làm pcap trên VM chỉ thấy private source, dù public egress IP đổi sau failover. Cần nhờ nhóm quản trị cloud cung cấp flow mapping và event logs đúng dịch vụ.

### 20.1. Ghi IP trước/sau từng tầng

Khi có NAT nhiều lớp, bảng hai cột có thể chưa đủ. Hãy lập chuỗi:

```text
Client private tuple
  -> pod/node tuple (nếu Kubernetes SNAT)
  -> VPC/private egress tuple
  -> cloud NAT public tuple
  -> ISP/CGNAT tuple (nếu có)
  -> server peer tuple
```

Trong một số hệ thống, proxy/WAF **terminate TCP** rồi tạo connection mới; đây không còn là phép NAT thuần. Phải chuyển từ ghép TCP sequence qua NAT sang **request ID/trace** để xác định quan hệ giữa hai connections.

## 21. DNAT: backend đích thay đổi có thể gây gián đoạn ra sao?

Mặc dù chủ đề thường được minh họa bằng SNAT, **DNAT** cũng có state và flow pinning:

```text
External client: 192.0.2.80:55000 -> VIP 203.0.113.10:443 TCP
After DNAT:     192.0.2.80:55000 -> backend 10.50.3.11:443 TCP
Return:         backend 10.50.3.11:443 -> 192.0.2.80:55000
Reverse NAT:    VIP 203.0.113.10:443 -> 192.0.2.80:55000
```

Nếu rule DNAT đổi target thành `10.50.3.12`:

- **Connection mới** có thể được chọn vào B theo rule mới.
- **Connection established** có thể vẫn bám A nhờ conntrack binding cũ.
- Nếu mất state, packet giữa phiên bị coi là flow mới, được chuyển tới B; B không có TCP socket tương ứng và có thể reset/drop.
- Nếu frontend là **L7 proxy**, một request có thể đi backend khác theo cơ chế riêng; không suy đó là DNAT remapping chỉ từ HTTP upstream host đổi.

Với DNAT, cần biết **reply có được reverse NAT về VIP** hay không. Nếu backend có route trực tiếp ra ISP, response có thể rời khỏi NAT gateway và mang source private hoặc sai public endpoint, khiến client không nhận. Đây là lỗi đường về/translation chứ chưa chắc backend code sai.

## 22. Phân biệt NAT fault với DNS, routing, TLS và HTTP

| Triệu chứng | Lớp đã có bằng chứng | NAT có thể liên quan? | Phép kiểm phân biệt |
| --- | --- | --- | --- |
| DNS NXDOMAIN, chưa gửi packet tới IP | DNS | Không phải nguyên nhân trực tiếp của lần lookup đó | Resolver, zone, cache |
| Client route chọn sai gateway | IP routing | NAT ở gateway dự kiến có thể chưa được đi qua | `ip route get`, traceroute/pcap |
| TCP SYN rời LAN, không rời WAN NAT | Forwarding/NAT/firewall | Có thể | Conntrack, NAT rule, drop counters, alternate egress |
| TCP established rồi đứt khi failover | State/route/transport | **Đáng nghi** nếu public binding đổi/mất | So tuple, conntrack, reply path |
| TLS certificate mismatch ngay từ đầu | TLS | NAT không tự giải thích cert sai | SNI, Host, TLS terminator/proxy |
| HTTPS HTTP 403 từ WAF | HTTP/L7 policy | SNAT có thể ảnh hưởng IP-based policy nhưng không tự tạo 403 | WAF rule, source IP nhìn thấy, request ID |
| HTTP 404 từ app | HTTP/routing ứng dụng | Không đủ bằng chứng NAT fault | Gateway route, app logs |
| TCP retransmission tăng | Transport chưa được ACK | Có thể NAT/drop/ACK loss/queue | Pcap hai phía, tuple và ACK |
| Request nhỏ tốt, packet lớn treo | PMTU/congestion/policy | NAT/tunnel có thể góp phần nhưng không mặc định | ICMP Frag Needed/PTB, MSS, MTU, pcap |
| UDP/QUIC sau idle mất phản hồi | UDP mapping/app session | **Có thể** binding hết hạn | Port mapping trước/sau, qlog, server peer |
| HTTP/2/gRPC stream cũ fail, unary mới tốt | Long-lived connection bị mất | Có thể conntrack timeout/failover | TCP socket, conntrack, deadline/retry logs |

Một flow **đã thay source public IP** cũng có thể bị policy phía server từ chối (IP allowlist) hoặc auth/session ghi nhận source khác. Khi đó cần phân biệt **vấn đề ở đường vận chuyển** với **application policy phản ứng với egress IP mới**. Không tự mở allowlist khi chưa xác minh kiến trúc, danh tính và chủ sở hữu quyền truy cập.

## 23. Các tình huống chẩn đoán có lời giải

### Tình huống A — WAN failover, phiên TCP cũ chết, phiên mới tốt

**Dữ kiện giả định:** ISP-A dùng `203.0.113.10:42017`. Khi chuyển sang ISP-B, cùng private TCP tuple `10.24.8.42:51520 → S:443` xuất hiện trên WAN với `203.0.113.11:49602`. Server không có socket established tương ứng endpoint mới. Client retransmit rồi timeout; một kết nối TCP mới với SYN mới hoạt động trên ISP-B.

**Nhận định:** binding phía ngoài đã đổi trong khi client tiếp tục flow cũ. Đó là nguyên nhân khả dĩ làm endpoint server không công nhận các packet tiếp theo của socket cũ. Kiểm HA/state, policy routing/SNAT, WAN ownership và server pcap để xác nhận RST/drop/ACK; không chỉ sửa timeout HTTP.

**Kiểm chứng phục hồi:** sau xử lý theo thiết kế, đo **cả phiên cũ qua failover có kế hoạch trong lab** và khả năng tạo phiên mới; ghi tuple, ACK và application response. Nếu thiết kế không hỗ trợ giữ session qua đổi IP public, hành vi reconnect/retry ứng dụng phải được nêu rõ.

### Tình huống B — Bảng NAT đầy, lỗi new connection

**Dữ kiện:** `nf_conntrack_count` gần `nf_conntrack_max`, `insert_failed/drop` tăng cùng cửa sổ, client mới gửi SYN nhưng không thấy mapped SYN trên WAN. Một số kết nối TCP đã established vẫn truyền tốt.

**Nhận định:** nghi thiếu conntrack capacity/flow allocation, không phải mọi binding đang đổi. Kiểm source gây burst, connection pooling, leak, per-client quotas và actual NAT port pool. Không tự tăng max nếu chưa tính RAM, sizing và nguyên nhân traffic.

### Tình huống C — UDP nhận phản hồi trước idle nhưng không nhận sau idle

**Dữ kiện:** Server lưu source `203.0.113.10:41001`. Sau 90 giây không có traffic, gateway không còn entry; client gửi UDP mới, public port thành `49231`, còn server gửi event tới `41001`.

**Nhận định:** source endpoint bên ngoài đã đổi sau khi binding cũ mất; phản hồi tới port cũ không còn reverse NAT. Kiểm idle timer, application heartbeat cadence, server peer update logic, NAT event và UDP policy. Không mặc định sửa bằng cách tăng timeout vô hạn.

### Tình huống D — HA có cùng VIP nhưng quên state replication

**Dữ kiện:** Public VIP vẫn `203.0.113.10` sau active/standby failover, nhưng node mới không có mapping `:42017 → 10.24.8.42:51520`. Server gửi reply tới VIP:42017; node mới drop vì không có state. Kết nối mới từ LAN tạo binding mới và chạy.

**Nhận định:** IP public **không đổi** nhưng NAT/conntrack state bị mất. Cần HA state synchronization logs, ownership/route, reverse mapping và pcap trên node mới; không kết luận khỏe chỉ từ VIP/HA status xanh.

### Tình huống E — ECMP đưa reply vào sai firewall

**Dữ kiện:** Outbound qua NAT-A tạo entry; return route do ECMP chọn NAT-B. NAT-B ghi reply tuple INVALID/no state, NAT-A không có reply. Client chỉ thấy SYN retransmission.

**Nhận định:** route/state bất đối xứng là yếu tố mạnh. Xác minh trên cả hai gateways và tuyến đến public VIP; phối hợp nhóm mạng về session-aware routing, state sharing hoặc topology. Không tự hạ một gateway trên production để thử.

### Tình huống F — App HTTP 403 sau đổi IP egress

**Dữ kiện:** TCP/TLS/HTTP vẫn đi đến edge, nhưng sau WAN failover public source đổi từ `203.0.113.10` sang `203.0.113.11`. WAF log trả HTTP 403 cho IP mới theo rule allowlist, đúng request ID.

**Nhận định:** transport/connection **mới** đã đến L7; sự cố là **policy trên nguồn public mới** liên quan NAT egress, không nhất thiết conntrack làm đứt TCP cũ. Kiểm danh sách egress IP đã được phê duyệt và rule owner; không mở WAF rộng.

### Tình huống G — Node Kubernetes reschedule đổi egress source

**Dữ kiện:** Pod cũ chạy node-A với SNAT `203.0.113.10`, pod mới chạy node-B và egress `203.0.113.11`. API phía ngoài chấp nhận IP cũ, reject IP mới.

**Nhận định:** một **workload/socket mới** có egress IP khác sau reschedule, không chứng minh một conntrack entry cũ được remap. Đối chiếu pod lifecycle, node/CNI egress NAT, cloud NAT policy và server allowlist. Cần giữ identity/policy hoặc egress architecture nhất quán theo thiết kế.

### Tình huống H — Gọi hostname public từ LAN gây mất reply

**Dữ kiện:** Client LAN gọi hostname trả public VIP của chính router; DNAT đưa request tới server LAN nhưng **không SNAT hairpin** trong topology mà server có route trực tiếp về client. Server trả thẳng private IP→client, trong khi client kỳ vọng peer là public VIP.

**Nhận định:** đường phản hồi không đi qua NAT để reverse DNAT, dẫn tới mismatch. Xác minh packet server→client, hairpin rule và split DNS. Tùy kiến trúc, giải pháp có thể là split DNS hoặc hairpin NAT đúng rule; chỉ chọn sau khi phân tích source/destination và policy.

### Tình huống I — QUIC giữ session được sau rebinding

**Dữ kiện:** Client QUIC đang dùng `203.0.113.10:50001` rồi chuyển sang `203.0.113.10:53321`. Server qlog ghi path validation thành công và request ID tiếp tục trên cùng connection; HTTP/3 stream không lỗi.

**Nhận định:** NAT rebinding đã xảy ra nhưng **không gây gián đoạn ứng dụng** trong ví dụ này. Không tuyên bố “thay public source port luôn làm rớt kết nối”; kết luận phải theo transport và bằng chứng endpoint.

### Tình huống J — “Conntrack entry biến mất” do quan sát sai namespace

**Dữ kiện:** Kỹ sư chạy `conntrack -L` trong container ứng dụng và không thấy flow; node egress NAT thực sự chạy ở host namespace, cloud NAT còn nằm ngoài node. Luồng HTTPS hoạt động bình thường.

**Nhận định:** bảng đang đọc không thuộc dataplane NAT cần xem. Xác định **đúng node/namespace/zone/managed service**, rồi đo lại. Không suy conntrack bị xóa khi chỉ kiểm một bảng không chứa flow.

## 24. Bảng quyết định nhanh: nhìn thấy gì thì điều tra đâu?

| Dấu hiệu đầu tiên | Giải thích tối thiểu | Ưu tiên kiểm tiếp |
| --- | --- | --- |
| Private TCP 5-tuple giữ nguyên, translated tuple đổi giữa phiên | Mapping/path đã đổi | Conntrack state, NAT rules, failover, server response |
| Public VIP không đổi nhưng old flows mất sau failover | State có thể mất dù IP giữ nguyên | HA sync, reverse mapping, new vs old flow |
| NAT-A có entry, NAT-B nhận reply và báo INVALID | Asymmetric path/state mismatch | ECMP/route/VIP ownership |
| UDP source port đổi sau idle, server gửi về port cũ | Rebinding + peer endpoint stale | UDP timeout, server peer update, qlog |
| TCP SYN new flow fail, established flow tốt, conntrack full counter tăng | Capacity/port allocation có thể là vấn đề | Count/max, insert_failed, NAT pool |
| WAN pcap không thấy gói sau failover | Có thể bị route/policy/filter hoặc capture sai | Route selected, interface, logs, capture alternate WAN |
| WAN thấy gói, server không thấy | Nghi đoạn WAN/remote policy | ISP/cloud path, CGNAT, remote capture |
| Server trả ACK tới external tuple cũ | Return path dùng stale endpoint | NAT state, route, application endpoint awareness |
| TCP data được ACK hai chiều nhưng HTTP 403 | Transport hoạt động cho request đó; L7 policy | WAF/auth/application log và egress source IP |
| HTTP/3 thành công sau NAT rebinding | QUIC/app có thể xử lý thay đường | qlog/path validation, HTTP version |
| Không thấy conntrack ở VM | Chưa biết state nằm ở đâu | Namespace, CNI, cloud NAT/managed firewall |
| 4xx/5xx chỉ một region hoặc ISP | Có thể pool, policy, edge, route, NAT khác | Per-region egress IP, request IDs, flow logs |

## 25. Mẫu biên bản xác định NAT mapping change

```text
Incident ID / thời gian ISO 8601 + timezone:
Triệu chứng, thời gian bắt đầu và các client/site ảnh hưởng:
Đích DNS/hostname, IP peer thực, protocol và port:
Source private IP:port, destination IP:port, 5-tuple:
NAT devices/cloud services đang nằm trên đường:
Capture A LAN original tuple và timestamp:
Capture B WAN translated tuple trước lỗi:
Capture B WAN translated tuple sau lỗi:
Conntrack namespace/zone, original tuple, reply tuple, state:
Last seen, timeout, ASSURED/UNREPLIED flags (nếu có):
NAT pool IP/port utilization, failed allocations:
WAN route/ISP/HA event và public VIP ownership:
Firewall ACCEPT/DROP/INVALID hoặc reverse NAT logs:
Server nhận tuple nào, gửi reply về tuple nào:
Packet đã đi/đã về tới từng ranh giới nào:
TCP SYN/SYN-ACK/ACK/SEQ/retransmission/RST hoặc UDP session:
QUIC connection ID/path validation/qlog nếu liên quan:
Client/app HTTP/gRPC status, TLS, retries và deadlines:
Capture filter, offload, clock offset, log coverage:
Thời điểm binding bị thay đổi hay mất theo bằng chứng:
Giả thuyết được hỗ trợ / giả thuyết chưa loại trừ:
Thay đổi có quyền, chủ sở hữu, rollback và window:
Đo lại old flow/new flow và application outcome:
```

**Cách viết kết luận tốt:** nêu đúng **dữ liệu đã thấy**, **mối liên hệ thời gian**, **giới hạn bằng chứng** và **phép đo cần để khẳng định nguyên nhân**, ví dụ:

> “Tại 10:05:00, TCP flow có original tuple `10.24.8.42:51520 → 198.51.100.20:443` vẫn tiếp tục gửi ACK/data trên LAN, nhưng WAN translated source đổi từ `203.0.113.10:42017` sang `203.0.113.11:49602` trùng thời điểm failover. Client không mở SYN mới và bị retransmission; server chưa xác nhận chấp nhận source mới. Đổi NAT binding giữa phiên là giả thuyết có bằng chứng mạnh; cần thêm server pcap và HA conntrack logs để kết luận điểm drop.”

Không viết “NAT lỗi hoàn toàn” nếu chỉ có một phiên; cũng không viết “server reset do firewall” nếu chưa có RST hoặc log tại server.

## 26. Bài thực hành: đọc tuple và xác định điểm gián đoạn

Các bài chỉ dùng **lab cách ly** hoặc hệ thống được cấp quyền. Tránh chạy lệnh sửa/xóa state, gửi packet bất thường hoặc tạo tải lớn lên gateway production.

### Bài 1 — Ghép tuple trước/sau SNAT

Cho original `10.24.8.42:51520 → 198.51.100.20:443 TCP` và translated `203.0.113.10:42017 → 198.51.100.20:443 TCP`.

**Yêu cầu:** viết destination/source trong packet phản hồi tại WAN và sau reverse NAT ở LAN.

**Đáp án:** WAN nhận `198.51.100.20:443 → 203.0.113.10:42017`; LAN được chuyển `198.51.100.20:443 → 10.24.8.42:51520`. Nếu WAN reply đi vào NAT gateway thiếu entry thì không tự động dịch được.

### Bài 2 — Port mới luôn có nghĩa NAT lỗi?

Một request GET thứ nhất dùng private port `51520` và public `42017`. Request thứ hai dùng private port `51544` và public `43019`, cả hai TCP bắt tay thành công.

**Đáp án:** không. Đó có thể là hai **kết nối mới hợp lệ**. Cần chứng minh cùng original socket/5-tuple đang sống nhưng translated tuple đổi thì mới nghi remapping giữa phiên.

### Bài 3 — Failover có cùng public IP

Gateway A/B dùng chung VIP `203.0.113.10`; failover xảy ra, các flow TCP cũ chết, flow mới tốt; B không có conntrack mapping cũ.

**Đáp án:** nghi state replication hoặc xử lý reverse NAT của HA, dù public IP giữ nguyên. Đối chiếu reply tuple, B state table, HA sync logs và capture WAN→LAN.

### Bài 4 — UDP timeout sau 90 giây

UDP app gửi tại t=0, không gửi gì tới t=90, sau đó source port WAN đổi; server tiếp tục gửi về port cũ.

**Đáp án:** nghi NAT idle expiration/rebinding và server peer endpoint stale. Kiểm actual timeout, entry DESTROY/NEW, keepalive policy và ứng dụng có cập nhật địa chỉ peer không. Không cố định một giá trị timeout toàn hệ thống khi chưa xác minh.

### Bài 5 — Conntrack table full

`nf_conntrack_count` gần `max`, `insert_failed` tăng; 200 client mới timeout, established clients vẫn sử dụng được.

**Đáp án:** vấn đề ưu tiên là capacity hoặc new allocation, không phải bằng chứng các binding cũ đã đổi. Kiểm new connection rate, flow source, NAT port pool, sysctl/policy được phép và sizing.

### Bài 6 — Server chỉ thấy RST sau failover

Server nhận packet từ public source port mới của client nhưng không có TCP socket established cho tuple đó; server gửi RST.

**Đáp án:** source endpoint đổi khiến segment giữa phiên không còn khớp socket cũ là giả thuyết mạnh. Kiểm client có SYN mới không, NAT translated tuple và server TCP capture; không khẳng định ứng dụng tự reset.

### Bài 7 — NAT-A gửi, NAT-B nhận reply

Hai node có egress/ingress route bất đối xứng; NAT-B log `INVALID` cho reply, NAT-A có entry.

**Đáp án:** stateful NAT không có return-path symmetry/state sharing phù hợp. Đối chiếu ECMP, gateway ownership và state sync với đội quản trị trước khi thay route.

### Bài 8 — HTTP 403 sau đổi egress IP

Sau khi đi ISP-B, client tạo **TCP connection mới** thành công nhưng WAF trả 403. WAF log deny source public IP-B theo allowlist.

**Đáp án:** có bằng chứng L7 policy từ chối egress IP mới. Không kết luận old TCP conntrack là nguyên nhân của 403; xem WAF rule và egress address inventory theo quyền.

### Bài 9 — QUIC vẫn tải được sau đổi UDP source port

UDP 5-tuple đổi; server qlog cho path validation thành công và cùng QUIC connection tiếp tục stream.

**Đáp án:** NAT rebinding đã xảy ra nhưng không làm hỏng phiên ứng dụng này. QUIC có thể thích nghi; khác TCP. Dựa vào qlog, không chỉ CID hoặc gói UDP trùng size.

### Bài 10 — DNAT chuyển backend mới

VIP `203.0.113.10:443` trước DNAT vào A. Rule mới chuyển đến B; packet giữa phiên đến B sau khi state cũ mất, B không có TCP socket cũ.

**Đáp án:** khả năng mất DNAT flow pinning và packet midstream bị gửi sai backend. Kiểm mapping original/reply, state lifecycle, LB health/change logs và backend pcap. Không sửa app route nếu chưa chứng minh B đã nhận gói giữa phiên.

### Bài 11 — Có phải NAT lỗi hay chỉ capture sai?

Kỹ sư bắt `tcpdump` trên WAN-A sau failover nhưng flow đi qua WAN-B, rồi nói “router không hề gửi packet”.

**Đáp án:** cần kiểm `ip route get`, interface egress/counters, NAT policy và bắt đúng WAN-B. Không thấy gói ở một interface không đủ kết luận packet bị drop.

### Bài 12 — NAT hairpin

Client LAN gọi IP public VIP của server cùng LAN; server trả trực tiếp bằng private IP, client không công nhận là response từ public endpoint.

**Đáp án:** nghi thiếu reverse NAT/hairpin SNAT trong topology này; kiểm packet hai chiều, route của server, split DNS và hairpin rule. Chỉ chọn giải pháp phù hợp thiết kế được cấp quyền.

## 27. Bài tập tổng hợp: xây timeline có đủ bằng chứng

**Đề bài lab:** Có hai NAT gateways A/B, hai WANs, client C và server S. Kết nối HTTPS dài được mở qua A, sau đó A không còn là next hop và B đảm nhận traffic. Bạn được cấp read-only logs và pcap hai đầu; **không được phép tắt/khởi động lại gateway hay xóa state**.

Hãy lập báo cáo trả lời các câu hỏi:

1. Client **giữ cùng TCP socket** hay đã kết nối lại? Bằng chứng SYN/SEQ nào hỗ trợ?
2. External IP:port **trước/sau** là gì? B có giữ đúng original/reply mapping của A không?
3. Server nhận packet từ tuple nào trước/sau, và phản hồi về tuple nào?
4. Có packet mất ở **chiều đi** hay **ACK/response chiều về**? Nếu chưa phân biệt, cần thêm điểm đo nào?
5. RTO/retransmissions và HTTP timeout chỉ là triệu chứng hay có bằng chứng ứng dụng tạo lỗi riêng?
6. Kết nối **mới** sau failover có chạy không, và tại sao kết quả đó chưa đủ chứng minh old connection sống?
7. Phương án xử lý nào thuộc đội mạng/HA/NAT, phương án nào thuộc ứng dụng (reconnect/retry/idempotency)?

### Lời giải mẫu với bằng chứng giả định

```text
10:00:00 A conntrack:
  original C:51520 -> S:443 TCP
  reply S:443 -> 203.0.113.10:42017
10:00:01 WAN-A: established data/ACK hai chiều
10:05:00 HA event: A -> B, route egress thay
10:05:01 LAN-B: client C:51520 vẫn gửi ACK/data, không có SYN mới
10:05:01 WAN-B: source 203.0.113.11:49602 -> S:443
10:05:01 B conntrack: NEW entry, không có reply mapping cũ
10:05:02 S pcap: TCP RST đối với tuple mới (giả định)
10:05:04 C: TCP retransmissions, app timeout
10:05:06 C tạo SYN mới tới S, NAT-B mapping mới, HTTPS 200
```

**Kết luận mẫu:** kết nối cũ bị gián đoạn sau HA failover với bằng chứng public endpoint thay đổi và B không giữ binding cũ. Packet server nhận từ tuple mới không thuộc connection established cũ nên bị reset trong trace giả định; TCP retransmission và HTTP timeout là hậu quả, không phải bằng chứng DNS lỗi. Kết nối mới thành công chỉ xác nhận data plane hiện tại hoạt động cho **flow mới**. Hướng cải tiến tùy kiến trúc: bảo toàn state/public VIP/return path khi yêu cầu session continuity, hoặc thiết kế reconnect/retry có idempotency nếu không thể giữ tuple qua failover.

**Giới hạn cần ghi:** kết luận trên dựa trên các log giả định đủ tin cậy. Nếu thiếu server pcap hoặc state snapshot trước failover, không được khẳng định RST do server hay mapping bị thay vì một thành phần trung gian.

## 28. Sai lầm thường gặp và cách sửa tư duy

| Sai lầm | Vì sao không hợp lệ | Bằng chứng cần có |
| --- | --- | --- |
| “NAT chỉ sửa source IP, không đụng source port” | PAT/NAPT có thể đổi port | Before/after 5-tuple, mapping log |
| “Public IP vẫn vậy nên conntrack còn” | VIP có thể giữ, state bị mất ở HA | Reply tuple, state sync, pcap |
| “Conntrack ESTABLISHED nghĩa HTTP khỏe” | Tracker chỉ lưu flow state | TCP/TLS/HTTP result, app logs |
| “Có conntrack -L trống nghĩa gateway không NAT” | Sai namespace/zone/platform, offload | Dataplane location và quyền tool |
| “Mỗi NAT rule update sẽ đổi ngay established flow” | Binding thường được giữ theo state | State lifecycle + packet mapping |
| “Source port WAN mới nghĩa phiên cũ bị đổi” | Có thể là connection mới bình thường | SYN/socket identity và original tuple |
| “UDP luôn nhận inbound từ mọi peer sau khi outbound” | Filtering/policy khác nhau | Remote peer tuple, NAT rule, mapping/filtering |
| “QUIC đổi 5-tuple chắc chắn đứt” | Migration/rebinding có thể được xử lý | qlog/path validation, HTTP version |
| “Mọi TCP retransmission đều do NAT drop” | Còn congestion, ACK loss, PMTU, firewall | Pcap hai chiều, counters |
| “Old connection lỗi và new connection tốt nghĩa NAT đã được sửa” | Flow mới có state mới; old flow vẫn đứt | Test continuity qua sự kiện |
| “NAT full → tăng max là giải pháp chắc chắn” | Có thể port exhaustion, flow leak, chi phí memory | Count/max, allocation failures, traffic source |
| “Conntrack log DESTROY luôn xuất hiện khi entry mất” | Event có thể drop/không bật | Snapshot, kernel counters, logs khác |
| “Không có WAN packet nghĩa NAT không gửi” | Có thể sai interface/filter/fast path | Route, alternate WAN, capture coverage |
| “Chỉ nhìn status VPN up là đủ” | Tunnel up không chứng minh NAT state/return route | Inner/outer flow và reply translation |
| “Thêm SNAT sẽ chữa lỗi return path” | NAT có thể làm source khác policy và che route | Full bidirectional route/ACL/NAT design |

## 29. Câu hỏi kiểm tra nhanh

1. **Một flow TCP đang hoạt động qua NAT được xác định bằng gì?** Ít nhất phải ghép original/reply tuples, protocol, socket/connection context và thời gian; 5-tuple ở từng điểm có thể khác sau NAT.
2. **Conntrack reply tuple của SNAT thường biểu diễn điều gì?** Packet chiều về dự kiến gửi tới translated public endpoint để reverse NAT về client.
3. **Đổi WAN public IP giữa TCP established có thể gây gì?** Đầu xa không công nhận packet từ tuple mới là cùng connection; cần kiểm state/failover và reconnect.
4. **Public VIP không đổi thì chắc chắn session còn?** Không; HA mới có thể thiếu state.
5. **UDP không có SYN thì xác định flow mới bằng cách nào?** Tuple/time, NAT events, app session/QUIC IDs và peer logs.
6. **NAT timeout giống TCP RTO không?** Không. NAT idle timeout xóa binding; TCP RTO là timer gửi lại dữ liệu chưa ACK.
7. **NAT port exhaustion có cùng dấu hiệu với binding thay đổi giữa phiên không?** Không nhất thiết; thường tác động khả năng tạo new mapping, cần counters.
8. **Nếu server không trả ACK, có thể quy mất packet ở chiều đi không?** Không; ACK chiều về cũng có thể mất do NAT/routing.
9. **Conntrack -L trên container không thấy flow, kết luận?** Chưa đủ; kiểm namespace/node/cloud NAT thật.
10. **NAT hairpin lỗi có thể chỉ xuất hiện trong LAN không?** Có, khi client dùng public VIP và đường reply không qua thiết bị reverse NAT.
11. **QUIC có thể chịu NAT rebinding không?** Có thể, tùy endpoint/migration/policy; phải kiểm qlog.
12. **Cloud flow log ACCEPT chứng minh reverse NAT đúng không?** Không; chỉ ghi nhận action ở điểm log và scope cụ thể.
13. **Một HTTP 403 sau đổi egress IP có chắc do conntrack?** Không; có thể WAF IP allowlist chặn connection mới.
14. **Cách phân biệt connection cũ đứt với mới được tạo?** Quan sát SYN/SEQ/socket hoặc session identity và original tuple trước/sau.
15. **Vì sao không nên chạy conntrack -F trong lúc điều tra?** Nó xóa state, làm gián đoạn các flow khác và phá hủy bằng chứng.

## 30. Tiêu chí hoàn thành bài chẩn đoán

Một sự cố được phân loại **luồng gián đoạn khi NAT mapping thay đổi** chỉ khi có bằng chứng phù hợp về:

- **Đúng luồng:** client private IP:port, server IP:port, protocol, thời gian và request/socket identity.
- **Binding đã tồn tại:** original/reply conntrack tuple hoặc log before/after NAT khi flow chạy tốt.
- **Thay đổi cụ thể:** external IP:port đổi, state timeout/eviction/mất trong HA, packet đi NAT khác hoặc reply không còn khớp binding.
- **Ranh giới bị mất:** LAN→NAT, NAT→WAN, server→WAN hay WAN→LAN, được xác định bằng pcap/log đúng interface, tuple, thời gian.
- **Ảnh hưởng transport/ứng dụng:** TCP RST/retransmission/timeout, UDP session mất phản hồi, QUIC migration/path validation hoặc HTTP/gRPC deadline; không gộp các lỗi thành một.
- **Giả thuyết cạnh tranh đã kiểm:** DNS/route, firewall, CGNAT, proxy, server/backend, PMTU, connection mới hay capture sai.
- **Hướng xử lý an toàn:** thay đổi chỉ do chủ sở hữu triển khai; có rollback; kiểm lại cả phiên cũ qua failover (nếu kiến trúc yêu cầu) và các phiên mới.

Một câu trả lời tốt không chỉ nói **“NAT làm rớt kết nối”**, mà nêu chính xác **mapping nào đổi, khi nào, tại đâu, packet nào bị ảnh hưởng và ai có bằng chứng**. Với mục tiêu của **NETWORK_TROUBLESHOOTING**, quá trình điều tra nên đi từ triệu chứng tới DNS/IP/routing/NAT/conntrack/TCP/UDP/QUIC/TLS/HTTP, ghép dữ liệu đo và log để xác nhận nguyên nhân, thay vì thay cấu hình dựa trên phỏng đoán.
