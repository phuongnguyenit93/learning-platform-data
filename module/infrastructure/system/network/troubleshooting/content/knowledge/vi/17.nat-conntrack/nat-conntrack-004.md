# Đánh giá timeout trạng thái TCP hoặc UDP trên thiết bị trung gian

Một dịch vụ API trả lời bình thường nếu được gọi liên tục, nhưng lần gọi đầu tiên sau 10 phút nhàn rỗi thường bị `connection reset` hoặc timeout. Thử lại ngay lại thành công. Một hệ thống khác truyền dữ liệu qua UDP/QUIC và thỉnh thoảng không nhận phản hồi sau khi im lặng một khoảng cố định. Người vận hành kết luận «server bị treo» hoặc «mạng rớt», rồi vội tăng timeout của ứng dụng. Nhưng một nguyên nhân cần kiểm chứng là **thiết bị trung gian đã xóa trạng thái theo dõi luồng (connection tracking / NAT mapping) trong lúc hai đầu vẫn giữ trạng thái riêng**.

Bài thuộc chương **NAT và conntrack** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là hiểu **TCP/UDP state timeout** của NAT, firewall, load balancer và các thiết bị stateful; phân biệt idle timeout với thời gian tồn tại tuyệt đối, timeout của ứng dụng, gói bị mất, thay đổi route hoặc hết tài nguyên; sau đó dùng packet capture, bảng trạng thái, thống kê và log hai chiều để xác định điểm xảy ra lỗi. Quy tắc trọng tâm: **đo trạng thái thật và thời điểm gói đi qua thiết bị trước khi đổi timer hoặc chính sách bảo mật theo phỏng đoán**.

> **Dữ liệu minh họa:** `10.10.1.20` là IP riêng ví dụ; `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` là các dải IP dành cho tài liệu. Những con số về thời gian và mapping bên dưới **không phải cấu hình mặc định của mọi thiết bị**. Chỉ thực hiện các phép đo trong mạng và trên dịch vụ được cấp phép, bảo vệ log/pcap có metadata nhạy cảm.

## 1. Phân biệt socket ở endpoint với state ở thiết bị trung gian

Một kết nối TCP có thể ở trạng thái `ESTABLISHED` theo hệ điều hành client và server, nhưng **firewall/NAT ở giữa đã quên luồng đó**. Ngược lại, một thiết bị có thể vẫn giữ bản ghi conntrack cho một flow mà ứng dụng đã đóng hoặc không còn khả năng xử lý.

~~~mermaid
flowchart LR
    C["Client\n10.10.1.20:53000\nTCP ESTABLISHED"] --> F["NAT / Firewall\nBảng conntrack và timer"]
    F --> S["Server\n198.51.100.20:443\nTCP ESTABLISHED"]
    F -. "Timeout khi idle:\nxóa mapping/state" .-> F
    C -. "Socket client chưa biết state đã mất" .-> S
~~~

**Socket state** do TCP stack tại endpoint quản lý: `SYN_SENT`, `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`... tùy vai trò và sự kiện. **Conntrack state** do thiết bị trung gian quản lý theo những gì **nó nhìn thấy**; thường theo 5-tuple (source IP/port, destination IP/port, protocol), chiều đi/về, vùng định tuyến hoặc zone và NAT translation. Một số thiết bị có timeout theo trạng thái TCP hoặc heuristics riêng.

| Đối tượng | Nắm giữ thông tin gì? | Có thể hết hạn/đóng vì điều gì? |
| --- | --- | --- |
| **TCP socket ở client** | Sequence/ACK, retransmission, buffer, ứng dụng đang dùng kết nối | App close, lỗi TCP, retransmission timeout, keepalive failure |
| **TCP socket ở server** | Một nửa đầu kia của phiên TCP theo góc nhìn server | Server close, process restart, local resource limits |
| **Stateful firewall** | Luồng nào được cho phép theo state, chiều về thuộc flow nào | Idle timer, kết thúc/đóng phiên, failover không đồng bộ state, hết bảng |
| **SNAT/DNAT gateway** | Mapping IP:port trước/sau NAT và flow state | UDP/TCP timer, reset, thiếu mapping, port allocation, conntrack eviction |
| **Load balancer L4** | Mapping client/flow tới backend và kết nối nếu thiết bị theo dõi state | Idle/lifetime limits, backend drain, policy, node failover |
| **Proxy L7** | HTTP/2/gRPC/WebSocket connection pool, upstream/downstream connections | Idle/read timeout, max connection age, request timeout, draining, ứng dụng đóng |

Không phải mọi thiết bị trong tuyến đều làm NAT. Một firewall stateful có thể **theo dõi kết nối mà không thay IP:port**; một load balancer L7 có thể **chấm dứt TCP và tạo kết nối mới**, chứ không chỉ viết lại địa chỉ. Trước khi tìm «NAT timeout», hãy xác định đúng **chặng mà ứng dụng thực sự đi qua**.

## 2. Một luồng SNAT được ánh xạ như thế nào?

Ví dụ client nội bộ `10.10.1.20:53000` mở TCP đến `198.51.100.20:443` qua NAT có địa chỉ ngoài `203.0.113.10`:

~~~text
Gói trước SNAT (LAN):
  10.10.1.20:53000 -> 198.51.100.20:443   TCP

Gói sau SNAT (WAN):
  203.0.113.10:41000 -> 198.51.100.20:443 TCP

Phản hồi trước reverse translation (WAN):
  198.51.100.20:443 -> 203.0.113.10:41000 TCP

Phản hồi sau reverse translation (LAN):
  198.51.100.20:443 -> 10.10.1.20:53000   TCP
~~~

Mapping `10.10.1.20:53000 ↔ 203.0.113.10:41000` chỉ là ví dụ; NAT có thể bảo toàn port nguồn hoặc thay đổi theo thuật toán phân bổ, chính sách và xung đột. Bản ghi state phải giúp thiết bị **phân biệt phiên này với phiên khác** và xử lý gói phản hồi đúng.

~~~mermaid
sequenceDiagram
    participant C as Client 10.10.1.20:53000
    participant N as NAT 203.0.113.10
    participant S as Server 198.51.100.20:443
    C->>N: SYN tới 198.51.100.20:443
    Note over N: Tạo mapping 53000 -> 41000
    N->>S: SYN nguồn 203.0.113.10:41000
    S-->>N: SYN-ACK tới 203.0.113.10:41000
    N-->>C: SYN-ACK tới 10.10.1.20:53000
    C->>S: Các segment TCP qua NAT
    Note over C,S: Kết nối nhàn rỗi một khoảng dài
    Note over N: Timer hết, state/mapping bị xóa
    C->>N: DATA trên socket TCP cũ
    Note over N: Không còn state hợp lệ: drop/reject hoặc xử lý khác theo policy
~~~

Ở một số triển khai, gói của phiên TCP cũ **có thể được nhận diện và tạo lại state**; ở triển khai khác, nó bị drop, reject hoặc chuyển vào rule xử lý invalid. Vì vậy **không thể kết luận mọi lần conntrack hết hạn đều phải tạo TCP RST**. Cần xem hành vi thật ở thiết bị, policy state validation, NAT mapping và loại gói đầu tiên sau idle.

### Điều gì xảy ra nếu state đã biến mất?

- **Sự kiện ở client:** ghi vào socket cũ có thể tạm thành công ở API, nhưng sau đó chờ ACK và retransmit rồi timeout; đôi khi nhận TCP RST nếu một điểm phát reset.
- **Sự kiện ở gateway:** gói đi vào nhưng không tìm được state cũ; có thể bị đánh dấu invalid, tạo mapping mới không tương thích, bị từ chối hoặc không forward, tùy sản phẩm/cấu hình.
- **Sự kiện ở server:** có thể không thấy dữ liệu nào của lần gửi sau idle; hoặc thấy gói với tuple/mapping khác và từ chối vì không thuộc phiên đang giữ.
- **Phép retry:** một **TCP connection mới với SYN mới** có thể tạo state mới và thành công, nên hiện tượng «lần đầu sau idle lỗi, lần thứ hai OK» là dấu hiệu **gợi ý**, chưa đủ chứng minh NAT timer là nguyên nhân.

## 3. Idle timeout, absolute lifetime và cleanup do tài nguyên

**Idle timeout** là khoảng thời gian không có **lưu lượng phù hợp với điều kiện refresh timer của thiết bị**. Với nhiều thiết bị, dữ liệu của luồng qua hai chiều có thể làm mới timer; nhưng không nên giả định **mọi** gói (ACK không payload, TCP keepalive, ICMP, packet bị đánh dấu invalid, gói chỉ một chiều) đều gia hạn mọi timer của mọi sản phẩm.

**Maximum connection lifetime / absolute timeout** là giới hạn tính từ khi kết nối hoặc state được tạo, **có thể hết hạn dù có traffic liên tục**. **Cleanup vì áp lực bảng trạng thái** lại là việc loại bỏ/không tạo state khi bảng gần đầy, quá quota hoặc chính sách phòng vệ hoạt động.

| Hiện tượng | Tín hiệu trong dữ liệu thời gian | Phép đo phân biệt |
| --- | --- | --- |
| **Idle timeout** | Lỗi xuất hiện sau quãng im lặng gần hằng số tính từ byte/packet hợp lệ cuối | Ghi `last_seen`/timeout remaining ở gateway, mốc gói qua hai interface |
| **Absolute lifetime** | Lỗi xuất hiện sau tuổi kết nối gần hằng số dù flow vẫn hoạt động | So `created_at` → `expired_at`, traffic giữa chặng, chính sách max age |
| **Conntrack table pressure/eviction** | Lỗi tăng khi nhiều connection/flow, không chỉ sau idle | `count/max`, insert_failed/drop/early_drop, quota, CPU/memory |
| **NAT port exhaustion** | Tạo flow mới thất bại khi bùng nổ đồng thời, nhất là cùng đích | Port allocation/translation counters, lỗi create-session, source-port reuse |
| **Failover thiếu state sync** | Nhiều flow đang sống cùng hỏng đúng lúc HA đổi node | HA event, đường trước/sau failover, bảng state và replication |
| **Server/proxy idle close** | Endpoint/proxy phát FIN/Close/GOAWAY đúng ngưỡng riêng | Direction FIN/RST, application/proxy log, session pool |
| **Network loss/routing asymmetry** | Retransmission, chiều đi/về đi khác thiết bị, state không thấy đủ | Capture hai chiều, route/ECMP/PBR, firewall session table |

**Quan trọng:** một biểu đồ timeout gần 60 giây có thể phản ánh client timeout, proxy idle timeout, load balancer idle timeout, NAT timeout hoặc app watchdog. Chỉ dựa vào **con số tròn** là chưa xác định được thành phần.

### Đo đúng ba mốc thời gian

~~~text
T0: Flow được tạo trên gateway
T1: Packet cuối cùng được gateway xem là đủ điều kiện refresh
T2: Entry hết hạn/bị xóa hoặc lần gửi sau idle bị drop

Lifetime = T2 - T0
Idle      = T2 - T1
~~~

Nếu không có event xóa state, có thể chủ động lấy **ảnh chụp read-only** của bảng conntrack tại các thời điểm gần nhau để xem **remaining timeout** có giảm/làm mới theo packet hay không. Không tự xóa state trên production để «chứng minh» giả thuyết; thao tác đó sẽ cắt flow thật và có thể tạo mất dữ liệu.

## 4. TCP stateful timeout: ESTABLISHED không đồng nghĩa đang gửi dữ liệu

TCP có nhiều trạng thái theo vòng đời. Stateful firewall/conntrack thường đặt timeout khác nhau theo loại state và sự kiện giao thức. Tên state trong **kernel conntrack** và **TCP socket của endpoint** có thể giống nhau nhưng không phải cùng một cấu trúc.

| Nhóm TCP | Quan sát ở packet | Ý nghĩa đối với chẩn đoán timer |
| --- | --- | --- |
| **SYN_SENT / SYN_RECV** | SYN, SYN-ACK, kết nối chưa hoàn tất | State có thể dùng timeout ngắn hơn established; thiếu SYN-ACK không phải lỗi idle-established |
| **ESTABLISHED** | 3-way handshake qua, dữ liệu/ACK đi qua | Có thể nhàn rỗi lâu; timer phụ thuộc sản phẩm, có thể khác giữa firewall/NAT/LB |
| **FIN_WAIT / CLOSE_WAIT / LAST_ACK** | Một/both endpoint bắt đầu đóng bằng FIN | Timer phục vụ dọn dẹp sau đóng, không đánh đồng với idle timeout của ứng dụng còn hoạt động |
| **TIME_WAIT / CLOSE** | Kết nối đã gần/hoàn tất kết thúc hoặc reset | Các entry có thể tồn tại thêm một khoảng; không coi entry còn là ứng dụng còn kết nối |
| **TCP reset / invalid packets** | RST, gói ngoài cửa sổ, không khớp state | Có thể làm state chuyển nhanh sang cleanup hoặc bị drop; cần kiểm sequence/ACK và policy |

Trong cùng kết nối HTTP/2 hoặc WebSocket, ứng dụng có thể **không gửi byte nào hàng phút**, nhưng TCP ở hai đầu vẫn `ESTABLISHED`. Stateful firewall có thể bỏ state theo inactivity; sau đó một event mới hoặc gói keepalive đầu tiên phát ra sẽ bộc lộ lỗi. Với **connection pool** của HTTP/gRPC, thư viện có thể tái sử dụng socket cũ và gặp lỗi chỉ ở **request đầu tiên sau idle**, còn retry mở socket mới lại thành công.

### TCP keepalive và application heartbeat khác nhau

- **TCP keepalive:** probe do TCP stack gửi khi socket đã được bật `SO_KEEPALIVE` và nhàn rỗi theo cấu hình OS. Giá trị mặc định của nhiều OS khá dài so với timeout của một số thiết bị trung gian; app có thể chưa bật keepalive.
- **HTTP/2 PING:** frame cấp HTTP/2 connection, thường dùng trong gRPC/HTTP2 keepalive; endpoint/proxy có thể giới hạn tần suất và phát GOAWAY nếu ping quá dày.
- **WebSocket Ping/Pong:** frame điều khiển ở tầng WebSocket, có thể giúp chứng minh peer hoạt động và tạo traffic qua proxy hỗ trợ.
- **Heartbeat ở ứng dụng:** request/message nhỏ được thiết kế rõ để xác nhận event loop/handler còn phản hồi.

Một heartbeat chỉ có tác dụng với NAT timeout nếu **gói thực sự đi qua thiết bị và được policy của thiết bị xem là activity đủ điều kiện làm mới state**. Nếu lưu lượng chỉ trao đổi giữa client và reverse proxy nhưng state cần giữ là **proxy → backend**, heartbeat đó chưa chắc tạo gói trên chặng upstream. Tương tự, TCP keepalive có thể giữ NAT mapping nhưng **không** sửa được absolute max connection age hoặc lỗi logic đọc/ghi ở ứng dụng.

## 5. UDP: không có TCP handshake nhưng vẫn có NAT mapping/state

UDP gửi từng datagram độc lập, không có SYN/SYN-ACK và FIN như TCP. Tuy vậy, NAT/firewall thường phải nhớ IP/port translation của **một luồng UDP** để cho phép phản hồi đúng đường.

~~~text
Client                 SNAT Gateway                 UDP Service
10.10.1.20:54000       203.0.113.10:42000           198.51.100.20:443

T=0s     UDP datagram  --------->  tạo mapping  --->   nhận datagram
T=0.1s   nhận reply    <---------  reverse NAT   <---   UDP reply
T=...    Không có datagram đủ điều kiện làm mới timer
T=120s   Gateway xóa mapping giả định
T=140s   Server dùng mapping/địa chỉ cũ ------->     có thể bị drop
~~~

**UDP timeout không nói rằng một «kết nối UDP» đã chính thức đóng.** Đây là timeout của **state do thiết bị theo dõi**, không phải UDP teardown. Thiết bị có thể có timer khác nhau cho:

- **Luồng chỉ một chiều:** chưa nhận phản hồi từ peer; conntrack trên Linux có thể hiển thị nhãn `[UNREPLIED]`.
- **Luồng đã thấy phản hồi:** có thể được xếp vào nhóm UDP «stream» và có timeout dài hơn; `[ASSURED]` là một nhãn conntrack có ngữ nghĩa theo triển khai, không đồng nghĩa ứng dụng đã xác nhận thành công.
- **Giao thức/port đặc thù:** DNS, VoIP, VPN, QUIC hoặc các ứng dụng khác có thể được NAT/firewall áp dụng policy riêng, dynamic pinhole hoặc helper/ALG.

Đừng lấy giá trị từ `nf_conntrack_udp_timeout` rồi khẳng định **mọi** UDP flow trên mọi thiết bị đều hết đúng từng ấy giây: timer có thể được cấu hình lại, dùng các giá trị khác theo state, do flow offload/hardware quản lý hoặc theo policy của nhà cung cấp.

### QUIC và NAT rebinding

**QUIC chạy trên UDP** nhưng có handshake, ACK, connection IDs và cơ chế phát hiện/khôi phục mất gói ở tầng QUIC. Khi NAT mapping thay đổi, **IP:port ngoài có thể đổi** trong lúc kết nối QUIC logic vẫn còn. Nếu cả client và server hỗ trợ path validation/connection migration phù hợp, QUIC **có thể** tiếp tục qua path mới.

Tuy nhiên:

- Không phải mọi ứng dụng QUIC cho phép migration/rebinding trong mọi tình huống.
- Gói phản hồi tới **mapping cũ đã hết hạn** có thể bị drop, trước khi peer nhận ra path mới.
- Packet capture có thể thấy source port thay đổi và tưởng là «kết nối mới»; nên đối chiếu QUIC Connection ID và telemetry khi có quyền giải mã hoặc endpoint logs.
- HTTP/3 trên UDP/443 thành công/thất bại khác HTTP/2 trên TCP/443; kết quả của một transport **không thay thế** kết quả của transport kia.

Với DNS/UDP, việc một datagram query không nhận reply sau idle còn có thể do resolver không trả lời, DNS policy, UDP fragment/path MTU hoặc ICMP bị chặn. Chỉ kết luận NAT mapping timeout khi có bằng chứng state/packet ở thiết bị trung gian, **không phải vì một lần DNS timeout**.

## 6. Bảng conntrack: đọc state và timeout còn lại
 
Trên gateway Linux sử dụng **netfilter conntrack**, công cụ `conntrack-tools` cho phép quan sát các entry đang hoạt động. Đây là **bảng state của host/namespace đang chạy lệnh**, không phải toàn bộ mạng. Firewall phần cứng, cloud NAT, L4 LB hoặc thiết bị flow offload có thể có cơ chế riêng.
 
~~~bash
# Giá trị cấu hình hiện tại và mức sử dụng conntrack:
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Các timeout TCP/UDP Linux nếu kernel/module hỗ trợ:
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_timeout_syn_sent
sysctl net.netfilter.nf_conntrack_tcp_timeout_time_wait
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# Thống kê lỗi/drop/tràn bảng khi có quyền:
sudo conntrack -S
~~~

**Đừng dùng giá trị thường thấy trên tài liệu mạng làm «mặc định chắc chắn» của thiết bị đang điều tra.** Tên sysctl và tính sẵn có phụ thuộc kernel và module; policy per-zone/per-flow, helper, flow offload hoặc thiết bị HA có thể khác. `nf_conntrack_count` thấp trong một snapshot không loại trừ việc bảng đã đầy lúc sự cố; cần chuỗi thời gian và counter như `insert_failed`, `drop`, `early_drop` nếu có.

### 6.1. Chỉ truy vấn flow cần điều tra

~~~bash
# Lọc chiều gốc (original direction) của TCP:
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.20 --orig-dst 198.51.100.20

# Lọc flow UDP theo cùng nguyên tắc:
sudo conntrack -L -p udp \
  --orig-src 10.10.1.20 --orig-dst 198.51.100.20

# Đọc ruleset nếu đủ quyền và phạm vi đã được phê duyệt:
sudo nft list ruleset
~~~

`conntrack -L` hoặc `nft list ruleset` có thể sinh ra lượng đầu ra lớn, chiếm tài nguyên hoặc lộ thông tin cấu hình. Dùng filter theo địa chỉ, cổng và chỉ trong khoảng điều tra được phép. Nếu không thấy entry, kiểm **namespace, conntrack zone, VRF, interface thực và flow offload** trước khi kết luận gateway đã xóa nó.

Một dòng entry TCP giả định, được rút gọn để giải thích:

~~~text
tcp 6 295 ESTABLISHED
  src=10.10.1.20 dst=198.51.100.20 sport=53000 dport=443
  src=198.51.100.20 dst=203.0.113.10 sport=443 dport=41000
  [ASSURED] mark=0 use=1
~~~

- **`tcp 6`** biểu thị số giao thức IP 6 của TCP.
- **`295`** là thời gian còn lại của timer entry **trong ví dụ**, không phải tuổi kết nối hoặc RTT.
- **`ESTABLISHED`** là trạng thái TCP theo quan sát của conntrack, không chứng minh ứng dụng đang đọc/ghi.
- Hai cặp tuple thường mô tả **original và reply direction**, với địa chỉ/port khác nhau sau NAT.
- **`[ASSURED]`** là nhãn theo tracking state, không khẳng định dữ liệu đã tới handler hoặc ghi thành công vào DB.

### 6.2. Quan sát countdown và refresh

~~~text
T=00s   TCP ESTABLISHED remaining=300s
T=10s   TCP ESTABLISHED remaining=290s
T=20s   TCP ESTABLISHED remaining=280s
T=25s   Một TCP packet hợp lệ đi qua gateway
T=26s   TCP ESTABLISHED remaining=300s
T=...   Không còn packet đủ điều kiện refresh
T=...   Entry bị xóa, hoặc không còn tìm thấy
~~~

Chuỗi countdown rồi tăng khi có gói là dấu hiệu **timer theo hoạt động**; nhưng việc entry biến mất có thể do FIN/RST, xóa thủ công, hết tuổi tuyệt đối, failover hoặc memory pressure. Ở gateway có offload, timer kernel có thể cập nhật trễ hoặc chỉ phản ánh một phần dataplane. Phải đối chiếu gói thực sự đi qua **ingress và egress**.

### 6.3. Event conntrack NEW/UPDATE/DESTROY

~~~bash
# Giới hạn cửa sổ giám sát; trên gateway đông flow vẫn có thể ra rất nhiều event.
sudo timeout 10s conntrack -E -p udp
~~~

Trong triển khai hỗ trợ, `NEW`, `UPDATE` và `DESTROY` giúp ghi thời điểm vòng đời entry. **`DESTROY` không tự mô tả nguyên nhân xóa**; cần timer và log/policy cùng thời điểm. Nếu netlink buffer tràn, quyền hạn không đủ hoặc flow bị offload, có thể không thấy event. **Không** dùng `conntrack -F` hay `conntrack -D` trên production để kiểm tra: đó là thao tác phá session và có thể làm mất giao dịch thật.

## 7. Capture trước và sau NAT: tìm chỗ gói không còn được chuyển tiếp

Với ví dụ SNAT `10.10.1.20:53000` qua `203.0.113.10:41000` đến `198.51.100.20:443`, chọn điểm đo tương ứng:

| Điểm | Tuple dự kiến | Câu hỏi |
| --- | --- | --- |
| Client và NAT LAN ingress | `10.10.1.20:53000 → 198.51.100.20:443` | Client có thật sự gửi dữ liệu trên socket cũ? |
| NAT WAN egress | `203.0.113.10:41000 → 198.51.100.20:443` | Gateway còn forward với đúng mapping không? |
| Server ingress | `203.0.113.10:41000 → 198.51.100.20:443` | Server có nhận và phát response không? |
| NAT WAN ingress | `198.51.100.20:443 → 203.0.113.10:41000` | Phản hồi có quay tới gateway không? |
| NAT LAN egress | `198.51.100.20:443 → 10.10.1.20:53000` | Reverse NAT và route về client còn đúng không? |

~~~bash
# Kiểm IP và route trước khi chọn interface:
ip -br address
ip route get 198.51.100.20

# Thay LAN_IF và WAN_IF bằng interface thật, trong phạm vi được phép:
sudo tcpdump -ni LAN_IF -s 160 -c 150 \
  'host 10.10.1.20 and host 198.51.100.20 and tcp port 443'

sudo tcpdump -ni WAN_IF -s 160 -c 150 \
  'host 203.0.113.10 and host 198.51.100.20 and tcp port 443'
~~~

Với UDP, thay filter thành `udp` và cổng thực. Với QUIC, nếu có khả năng quan sát CID từ công cụ/protocol log thì kết hợp thêm; source port bên ngoài có thể đổi khi NAT rebinding. Ở chặng NAT, **không dùng cùng IP nguồn ở bộ lọc LAN và WAN**. Đối chiếu TCP sequence/ACK, timestamps và bản dịch IP/port theo từng chiều để xác định đúng flow.

Ví dụ chuỗi sự kiện giả định:

~~~text
00:00   NAT tạo mapping; TCP SYN/SYN-ACK/ACK thành công.
00:30   DATA/ACK cuối đi qua cả LAN và WAN.
05:31   Gateway log session aged-out và conntrack entry không còn.
05:40   Client phát TCP DATA trên socket cũ; LAN capture thấy.
05:40   WAN capture không thấy DATA; firewall log drop cùng tuple và thời điểm.
05:45   Client mở TCP SYN mới; NAT tạo state mới và request thành công.
~~~

Chuỗi trên là **bằng chứng mạnh** rằng state gateway đã hết hạn và ngăn chuyển tiếp gói trên socket cũ. Tuy nhiên, **chỉ việc WAN capture không thấy packet chưa đủ** khẳng định NAT drop: filter có thể sai, offload bỏ qua capture kernel, traffic chọn interface khác hoặc một flow mới dùng source port khác. Cần đối chiếu log/counter và xác minh đúng điểm capture.

### Ai đóng kết nối trước?

| Dữ kiện | Hướng giải thích ban đầu |
| --- | --- |
| Server phát FIN, client nhận FIN | Server/app/LB chủ động kết thúc; không tự là NAT idle timeout |
| Proxy phát FIN/RST, log idle timeout | Proxy/L7 policy có thể quyết định đóng |
| Client phát FIN/RST trước | Client SDK hoặc connection pool chủ động hủy |
| Không thấy FIN/RST, DATA retransmit và không ACK | Nghi blackhole/state drop/route/return path, cần đo nhiều chặng |
| Có response ở WAN nhưng không thấy ở LAN | Kiểm reverse NAT, ACL, state, route trả về |
| External port thay đổi trong lúc ứng dụng giữ flow cũ | Kiểm NAT remapping/rebinding và trạng thái ứng dụng |

TCP `RST`, HTTP/2 `RST_STREAM` và WebSocket Close frame là **các cơ chế ở tầng khác nhau**. Thiết bị trung gian đôi khi phát TCP RST với IP source tương tự endpoint, vì vậy IP nguồn của RST **chưa đủ** để quy trách nhiệm cho server hay firewall; cần log và capture theo interface.


## 8. Kiểm tra endpoint: socket còn mở chưa chắc NAT còn state

### 8.1. Linux: TCP/UDP sockets và timer của kernel

Trên đúng client hoặc server, trong network namespace của ứng dụng:

~~~bash
# Các kết nối TCP đã thiết lập và thông tin process/socket:
ss -tnpi

# Xem timer của TCP socket và điểm kết nối:
ss -tno

# Xem socket UDP, process và địa chỉ bind:
ss -uanp

# Kiểm interface errors/drop nếu nghi đường mạng:
ip -s link show

# Đọc cấu hình TCP keepalive cấp OS nếu có:
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Các lệnh trên **không đọc bảng NAT trên gateway khác**. `ss` có thể hiển thị `ESTABLISHED` trong khi conntrack ở firewall đã hết. Bộ ba `tcp_keepalive_*` chỉ cho biết giá trị hệ thống; ứng dụng có thể **chưa bật SO_KEEPALIVE** hoặc đã đặt socket options riêng. `ss -tno` có thể giúp thấy keepalive/retransmission timer nếu TCP stack cung cấp thông tin đó.

Một gói TCP keepalive phát ra theo cấu hình socket cũng không bảo đảm thiết bị giữa đường sẽ làm mới mọi timer; cần capture để biết packet có qua gateway và policy thực tế có refresh state. `TCP_USER_TIMEOUT` trên những TCP stack hỗ trợ điều khiển thời gian dữ liệu chưa được ACK có thể ảnh hưởng thời điểm socket báo lỗi, nhưng **khác** NAT state timeout và không tự giữ NAT mapping sống.

### 8.2. Windows: tách phép thử TCP mới khỏi socket cũ

~~~powershell
# Kết nối đang established trên máy chạy lệnh:
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# UDP endpoint local; không phải bảng NAT của gateway:
Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

# Một phép thử TCP mới tới cổng dịch vụ:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` tạo một phép đo TCP mới, vì thế thành công **không loại trừ** socket cũ trong pool đang stale sau NAT timeout. `Get-NetUDPEndpoint` chỉ biết endpoint ở host, không xác minh remote đã nhận datagram hoặc NAT mapping còn tồn tại. Nếu thiết bị trung gian là firewall/Windows NAT/cloud gateway, tra **bảng session và log của sản phẩm đó**, thay vì kỳ vọng PowerShell ở client nhìn thấy remote conntrack.

### 8.3. Log ứng dụng và connection pool

Báo cáo sự cố sau idle cần các trường:

- **Connection generation ID**, thời điểm socket được mở và thời điểm dùng lại.
- Local IP:port và remote IP:port **thực tế**; nếu có proxy, ghi tuple của từng chặng.
- Mốc gửi/nhận thành công cuối cùng, khoảng idle trước request lỗi.
- Kết quả gửi request, TCP retransmission/timeout/reset, exception nguyên bản của SDK.
- Retry attempt, có mở **socket mới** hay dùng lại socket cũ, kết quả nghiệp vụ, request ID.
- Deadline/connection timeout của client, idle policy ở server/proxy, logs ở NAT và thời điểm state biến mất.

Ví dụ giả định:

~~~text
09:00:00  pool_conn=42 connect OK local=10.10.1.20:53000
09:00:30  pool_conn=42 response OK; last_io=09:00:30
09:05:40  pool_conn=42 reused_after_idle=310s; write() accepted
09:05:45  pool_conn=42 response timeout; server log không thấy request mới
09:05:46  pool_conn=43 NEW TCP SYN; retry theo policy thành công
~~~

Những log này mới cho thấy **mẫu stale connection đáng nghi**; vẫn chưa chứng minh NAT timer. Khi gateway còn ghi session aged-out vào 09:05:31 và drop trùng tuple tại 09:05:40, kết luận sẽ mạnh hơn. Nếu firewall vẫn chuyển tiếp bình thường nhưng handler không đọc request do queue/GC/DB lock, điều tra phải chuyển sang ứng dụng.

## 9. Thiết kế phép thử tái hiện idle timeout

Mục tiêu là so **flow cũ** với **flow mới** và quan sát NAT state, chứ không chỉ gửi nhiều request rời rạc.

| Phép thử | Giữ cố định | Thay đổi | Điều có thể kết luận |
| --- | --- | --- | --- |
| **A — Traffic liên tục** | Host, endpoint, session nếu giữ được | Gửi data/heartbeat đều | Nếu không lỗi, inactivity là giả thuyết; chưa biết timer nào |
| **B — Idle rồi dùng lại** | Chính socket đã thiết lập | Để im X giây rồi gửi tiếp | Nếu lỗi đầu tiên sau idle, kiểm state và packet hai phía NAT |
| **C — Mở socket mới sau idle** | Client, đích, auth | Dùng TCP SYN/UDP flow mới | Socket mới tốt, socket cũ lỗi gợi ý stale mapping/pool |
| **D — Qua đường mạng khác** | Method/payload, hành vi app | LAN/VPN/WAN, gateway/node | Tìm khác biệt theo NAT/firewall, nhưng phải kiểm DNS/IP thật |
| **E — Heartbeat có phê duyệt** | Cùng flow/path và tải | Thêm activity với chu kỳ đo rõ | Kiểm timer gateway có refresh khi heartbeat đi qua không |
| **F — Kiểm tải state** | Protocol, endpoint | Số flow thay đổi trong phạm vi thử được phép | So conntrack count, drops, port exhaustion; tránh load test sản xuất |
 
**Không thể tái hiện connection pooling chỉ bằng cách chạy những tiến trình `curl` độc lập rồi cho rằng chúng dùng cùng TCP socket.** Mỗi quá trình có thể tạo connection pool khác. Dùng ứng dụng thật, client SDK có keep-alive pool hoặc harness được cấp quyền có khả năng giữ một socket qua idle; ghi rõ retry tự động của client vì nó có thể che lượt đầu thất bại.

Khi nghi timer khoảng 5 phút, có thể thử các khoảng **2, 4, 6 và 8 phút** với cùng client/endpoint/tải, đo timer conntrack sau mỗi khoảng và lưu timestamp đầy đủ. Các khoảng chỉ là **thiết kế thử nghiệm minh họa**, không phải cấu hình khuyến nghị. Đừng chọn chu kỳ heartbeat quá dày làm phát sinh rate limit hoặc tải không cần thiết.

### Phải đo chính xác «activity» là gì

Nếu server vẫn gửi HTTP/2 PING nhưng thiết bị xóa state, kiểm:

1. Frame/gói có thật đi qua **đúng** connection và interface NAT đang xét không?
2. Packet đó có được thiết bị công nhận là **state refresh** hay bị lọc/giới hạn?
3. Một proxy có **hai phiên TCP độc lập** và ping chỉ chạy trên một phiên?
4. Đây là **absolute maximum lifetime** hoặc HA cleanup nên packet không kéo dài thời gian được?
5. Timer ở gateway chỉ áp dụng cho **flow UDP** trong khi người thử lại đo TCP/443 hay ngược lại?

Đừng dùng việc ứng dụng ghi log «heartbeat sent» để chứng minh gateway đã nhìn thấy heartbeat; cần xác nhận packet thực và state/timeout remaining.

## 10. Những nguyên nhân dễ bị chẩn đoán nhầm là NAT idle timeout

### 10.1. Định tuyến bất đối xứng hoặc thiếu state trên một firewall

~~~text
Client -> FW-A -> Server  (SYN và dữ liệu chiều đi)
Server -> FW-B -> Client  (SYN-ACK hoặc dữ liệu chiều về)
~~~

Nếu FW-B là firewall stateful mà không thấy phiên tạo ở FW-A và hai bên không đồng bộ state, gói về có thể bị drop là `INVALID` hoặc `no session` dù **timer của FW-A chưa hết**. Khi hệ thống chuyển ECMP/PBR/route hoặc HA failover, hiện tượng có thể bắt đầu bất chợt. Dùng capture hai hướng, bảng state cả FW-A/FW-B, routing table và log failover để phân biệt **state chưa được tạo ở chiều về** với **state đã được tạo nhưng aging-out**.

### 10.2. NAT port exhaustion và conntrack table exhaustion

Hai vấn đề khác:

- **NAT source-port exhaustion:** gateway không còn đủ external IP:port phù hợp để tạo mapping mới trong một tập ràng buộc cụ thể, ví dụ nhiều client đồng thời kết nối đến cùng server/port. Kiểm mapping allocation failures, source port range, external IP pool và conntrack/NAT logs.
- **Conntrack table exhaustion:** số state gần hoặc vượt limit; kernel/appliance từ chối tạo state, tăng drop/insert_failed hoặc loại entry theo policy. Kiểm đỉnh `count/max`, tốc độ tạo/xóa flow, timeout policy và workload gây bùng nổ.

Cả hai thường tác động **kết nối mới**, còn lỗi một connection cũ chỉ sau idle gợi ý cơ chế khác. Tuy nhiên, memory pressure có thể **evict các state cũ**, tạo ra triệu chứng tương tự aging-out; cần counter và log để phân biệt.

### 10.3. NAT mapping timeout khác NAT filtering timeout

Thiết bị NAT có thể có logic **mapping** (dịch địa chỉ/cổng) và **filtering** (cho phép nguồn phản hồi nào đi vào) riêng theo endpoint/địa chỉ. Hai thiết bị cùng giữ một external mapping nhưng chỉ cho phép phản hồi từ những IP/port đã trao đổi theo chính sách khác nhau. Không nhìn một entry mapping còn tồn tại rồi kết luận **mọi** peer có thể gửi gói tới external port đó.

Nếu server đổi IP/port do load balancing, response sau idle có thể bị lọc vì không còn thuộc peer được phép, trong khi mapping chưa hết. QUIC migration/rebinding và UDP workload sử dụng nhiều peer dễ bộc lộ loại khác biệt này.

### 10.4. DNS, TLS, proxy hoặc server tự đóng session

- **DNS:** IP đích mới khác IP của socket cũ khi DNS/CDN cập nhật; retry thành công nhờ kết nối tới node khác, không nhất thiết NAT timer.
- **TLS/HTTP:** cert, SNI, ALPN hoặc application deadline có thể lỗi ngay cả khi TCP và NAT state bình thường.
- **HTTP/2/gRPC:** một `GOAWAY` do server draining hoặc `RST_STREAM` do timeout riêng **không** đồng nghĩa NAT đã xóa mapping.
- **WebSocket/SSE:** proxy có read/stream timeout hay max duration; heartbeat chỉ có tác dụng nếu byte thực đi qua chặng đếm inactivity.
- **Server socket:** app restart, load balancer reconfiguration, TCP keepalive/timeout từ chính endpoint cũng làm connection cũ chết.

Điểm phân biệt quan trọng là **ai đóng đầu tiên, gói nào không đến được hop tiếp theo, và entry state còn hay không tại thời điểm đó**.


## 11. Bảy tình huống chẩn đoán bằng bằng chứng

### Ca A — TCP connection pool: request đầu sau idle thường lỗi

**Quan sát giả định:** Java client dùng HTTP/2/TCP connection pool. Sau khoảng 6 phút không có request, SDK sử dụng lại một socket và báo `UNAVAILABLE` hoặc socket timeout. Client thử lại trên kết nối TCP mới và thành công.

**Bằng chứng bổ sung:** gateway ghi mapping ESTABLISHED aged-out sau 300 giây idle; gói DATA trên socket cũ có mặt ở LAN nhưng không ra WAN, drop log trùng tuple; SYN trên connection mới được forward và server trả lời.

**Diễn giải:** đây là ca phù hợp **stale pooled TCP connection do middlebox state timeout**. Cần so chính sách reuse/reconnect của SDK, keepalive có hiệu lực ở đúng chặng, độ dài idle và chính sách gateway. Trước khi retry một RPC ghi dữ liệu, kiểm **idempotency và side effects**: client không biết response không đồng nghĩa server chắc chắn chưa xử lý.

**Không nên làm:** tăng gRPC deadline hoặc reset firewall hàng loạt khi chưa biết mapping đang hết theo thiết kế hay do lỗi. Nếu tăng timer chỉ đẩy vấn đề sang mức tải lớn hơn, sẽ tạo thêm số entry và tiêu thụ tài nguyên.

### Ca B — UDP telemetry trả lời thất thường sau im lặng

**Quan sát giả định:** thiết bị IoT gửi UDP telemetry rồi chờ server trả ACK ở tầng ứng dụng. Client gửi một lần, nhận ACK; sau 90 giây im lặng, server gửi datagram về external tuple cũ nhưng NAT đã xóa mapping ở 60 giây. Thiết bị không thấy ACK đến muộn.

**Bằng chứng:** capture ở server thấy response UDP gửi tới `203.0.113.10:42000`; WAN ingress NAT thấy datagram, LAN egress không thấy và conntrack lookup báo không có state; client mở một flow mới thì phản hồi hoạt động.

**Diễn giải:** mapping UDP cũ không được giữ đến lúc server gửi phản hồi. Cần thiết kế **chu kỳ trao đổi thực, cơ chế retry/request-response, tuổi mapping và yêu cầu ứng dụng**, không cho rằng UDP giữ kết nối như TCP. Một UDP heartbeat có thể giữ mapping khi đi qua gateway và policy refresh phù hợp, nhưng chưa chắc đủ nếu server có absolute timeout hoặc application state riêng.

### Ca C — QUIC/HTTP/3 đổi source port khi NAT rebinding

**Quan sát giả định:** kết nối QUIC trên UDP/443 đang hoạt động; sau Wi-Fi roaming hoặc NAT state expiry, external UDP port thay đổi từ `42000` sang `43000`. HTTP/3 có lúc đứng, sau đó phục hồi.

**Bằng chứng cần có:** packet captures trước/sau NAT ghi tuple thay đổi; endpoint QUIC log connection ID, path validation và migration/rebinding event; TCP/HTTP2 test là đối chứng khác transport.

**Diễn giải:** việc source port đổi có thể là **NAT rebinding**. QUIC có thể phục hồi nếu endpoint/path validation/ứng dụng hỗ trợ, nhưng không mặc định mọi QUIC connection sẽ giữ được. Nếu server chỉ nhận phản hồi qua mapping cũ hoặc firewall lọc peer mới, cần xem NAT policy và path validation, không chỉ tăng HTTP timeout.

### Ca D — WebSocket đứt đúng một giờ dù Ping/Pong vẫn đều

**Quan sát giả định:** client gửi WebSocket Ping/Pong mỗi 30 giây, capture chứng minh đi qua gateway và timer conntrack được refresh. Nhưng mọi connection vẫn ngắt khoảng 3.600 giây từ khi tạo; load balancer log `max connection duration`.

**Diễn giải:** đây là **absolute lifetime**, không phải idle aging. Tăng heartbeat không thay đổi được giới hạn tuổi tối đa. Hướng xử lý là **graceful reconnect**, backoff có jitter, khôi phục subscription/state và chính sách LB được xem xét có phê duyệt; đo mất/trùng sự kiện sau reconnect.

### Ca E — Hàng nghìn kết nối mới đồng loạt thất bại

**Quan sát giả định:** trong cao điểm, số flow trên gateway tăng sát `nf_conntrack_max`, counter insert_failed/drop tăng; những kết nối mới timeout, trong khi một số flow cũ tiếp tục bình thường. Khi tải giảm, kết nối mới thành công.

**Diễn giải:** dấu hiệu nghiêng về **table pressure** hoặc quota hơn là idle timeout của một flow đã ổn định. Kiểm flow creation rate, số session đồng thời, timeout được áp dụng, NAT port allocation và áp lực tài nguyên. Đừng chỉ tăng `nf_conntrack_max`: cần đánh giá RAM, hash table, các giới hạn phần cứng, lưu lượng bất thường và tác động đa dịch vụ.

### Ca F — Sau HA failover, các flow đang sống bị lỗi

**Quan sát giả định:** hai firewall dự phòng chuyển vai trò. Client và server vẫn giữ TCP socket, nhưng active mới không có state tương ứng hoặc return traffic đi qua node khác. Nhiều kết nối lâu năm bị RST hoặc im lặng cùng thời điểm failover.

**Diễn giải:** cần xác minh **state synchronization/HA, route hai chiều, NAT ownership và policy invalid state**. Trường hợp này không chứng minh timer ngắn: event tập trung vào thời điểm failover. Một kết nối mới qua active mới có thể hoạt động vì state mới được tạo; đó là hiện tượng gần giống stale pooled connection nhưng nguyên nhân khác.

### Ca G — Truy vấn DNS UDP timeout nhưng DNS TCP trả lời

**Quan sát giả định:** `dig` tới resolver trên UDP/53 timeout sau thời gian nhàn rỗi; `dig +tcp` tới cùng resolver trả lời, TCP SYN mới vẫn thành công. Chưa có capture trên gateway.

**Diễn giải:** mới biết **có khác biệt theo protocol**. Có thể là UDP NAT mapping, firewall policy, DNS listener, rate limiting, ICMP/PMTU hoặc return path. Phải bắt query/response UDP ở client, gateway và resolver, xem RCODE/response trước khi quy lỗi NAT. `NXDOMAIN` hoặc `SERVFAIL` là **DNS response có cấu trúc**, không phải UDP transport timeout.

## 12. Cây quyết định: xác định trạng thái hết hạn ở đâu

~~~mermaid
flowchart TD
    A["Ứng dụng báo timeout/reset sau một khoảng im lặng"] --> B["Ghi 5-tuple/flow, thời điểm, TCP hay UDP"]
    B --> C{"Socket/app có gửi packet thật sau idle?"}
    C -- "Không" --> D["Kiểm app scheduler, pool, DNS, proxy và local firewall"]
    C -- "Có" --> E["Capture ingress/egress tại stateful device"]
    E --> F{"Packet có vào mà không đi ra?"}
    F -- "Có" --> G["Đọc conntrack entry/timer, drop reason, NAT mapping"]
    G --> H{"Có state age-out trùng thời điểm và tuple?"}
    H -- "Có" --> I["Phân biệt idle / absolute age / eviction / HA"]
    H -- "Không" --> J["Kiểm ACL, invalid state, routing, port/quota, offload"]
    F -- "Không" --> K["Kiểm server nhận/gửi response và return path"]
    K --> L["Kiểm NAT reverse translation, TCP seq/ACK, app timeout"]
    D --> M["Tạo phép thử đối chứng có kiểm soát"]
    I --> M
    J --> M
    L --> M
    M --> N["Sửa có phê duyệt và kiểm traffic thật hai chiều"]
~~~

Quy trình tối thiểu:

1. **Chốt đúng flow:** hostname, A/AAAA thực, IP nguồn/đích, source/dest port, protocol TCP/UDP, network namespace, proxy, VRF, zone và thiết bị stateful đi qua.
2. **Đo hiện tượng:** thời điểm tạo flow, packet cuối có phản hồi, khoảng idle, sự kiện lỗi và thời điểm retry. Ghi **timeout của client** tách khỏi **timer conntrack**.
3. **Kiểm endpoint:** client có phát request trên socket cũ không; server có nhận/gửi không; TCP FIN/RST/ACK hoặc UDP response thật ở đâu?
4. **Đọc state middlebox:** entry tồn tại, tuple NAT, timeout remaining, state TCP/UDP, counter/drop reason, log aged-out và thời điểm HA/routing change.
5. **So hai phía gateway:** packet vào interface nào, có ra interface nào, tuple đổi thế nào, return traffic vào nhưng không ra có không?
6. **Phân biệt cơ chế:** idle timeout, max lifetime, memory pressure, NAT port exhaustion, failover, asymmetric route, proxy timeout hay app/DB stall.
7. **Đối chứng một biến mỗi lần:** tái dùng cùng socket sau idle, mở socket mới, tạo heartbeat trong policy, so cùng flow trên route khác.
8. **Chỉ thay cấu hình sau khi có bằng chứng**, theo dõi state load và khả năng phục hồi, bảo đảm retry không gây side effect trùng lặp.

## 13. Chọn hướng khắc phục mà không phá an toàn mạng

| Khi đã chứng minh | Hướng thay đổi có thể cân nhắc | Rủi ro cần đánh giá |
| --- | --- | --- |
| TCP socket pool bị stale sau idle | Kiểm tra socket trước reuse, recycle sớm, TCP keepalive hoặc ứng dụng heartbeat **đi qua đúng chặng** | Overhead reconnect, connection churn, tải gateway, keepalive không tới upstream |
| UDP mapping hết trước response hợp lệ | Điều chỉnh nhịp gửi/nhận, timeout theo flow hoặc quy trình refresh/retry của protocol | Tăng tải, giảm khả năng scale NAT, chính sách UDP filtering |
| LB có max connection lifetime | Graceful reconnect, resume token/cursor, giảm reconnect storm | Mất/trùng dữ liệu, đồng thời nhiều reconnect |
| Conntrack gần đầy | Giảm flow leak/burst, rà timeout, phân bổ tài nguyên, capacity planning | Tăng bảng quá khả năng RAM/CPU; eviction ảnh hưởng dịch vụ khác |
| NAT source port pool cạn | Giảm concurrent mapping, điều chỉnh pool IP, xử lý connection churn | Ảnh hưởng hạ tầng, không giải quyết table pressure |
| HA không đồng bộ state | Kiểm replication và session ownership, route đối xứng hoặc thiết kế phù hợp | Thay route có thể ảnh hưởng nhiều lưu lượng |
| Proxy đóng upstream | Đồng bộ timeout/heartbeat giữa client–proxy–backend, kiểm connection pool | Tăng timeout có thể giữ hàng nghìn socket/stream treo |
| App không đọc hoặc server đóng | Điều tra queue, CPU/GC, DB, deploy và shutdown sequence | Sửa NAT timer không tác động nguyên nhân app |

Một **timeout dài hơn** có thể tăng số session và memory, tạo rủi ro exhaustion; một **heartbeat ngắn hơn** có thể tăng lưu lượng, CPU hoặc bị gateway rate-limit. Không bỏ kiểm tra stateful firewall hoặc nới ACL công khai để giữ một phiên không được chẩn đoán. Đối với giao dịch có side effect, thử lại cần **idempotency key**, kiểm trạng thái transaction hoặc retry policy được chủ sở hữu API chấp thuận.

### Tiêu chí kiểm chứng sau thay đổi

- Luồng **cũ** vẫn hoạt động qua khoảng idle trước kia gây lỗi, hoặc client phát hiện stale connection và reconnect **có kiểm soát** trước khi làm mất giao dịch.
- Packet sau idle có đường đi/về đúng NAT translation; timer/entry và counters thay đổi như dự kiến.
- Không phát sinh `insert_failed`/`drop` đáng kể, lỗi NAT port allocation, reconnect storm hoặc tăng CPU/RAM bất thường.
- Với UDP/QUIC, phản hồi ứng dụng, session migration hoặc logic retry hoạt động; không chỉ có `sendto()` thành công.
- HTTP/TLS/gRPC/WebSocket/SSE và **kết quả nghiệp vụ** đạt yêu cầu, không có thao tác ghi trùng hay mất event ngoài thiết kế.

## 14. Bài tập tự đánh giá và đáp án

| Tình huống | Câu hỏi | Đáp án có căn cứ |
| --- | --- | --- |
| Client và server đều `ESTABLISHED` nhưng gateway không có entry | Kết nối chắc còn dùng được? | **Không**; endpoint state khác conntrack, cần capture khi gửi trên socket cũ |
| `conntrack -L` thấy `295 ESTABLISHED` | Số 295 là tuổi kết nối? | **Không**; thường là thời gian timer còn lại |
| Một UDP entry có `[UNREPLIED]` | Bảo đảm server đã từ chối? | **Không**; chỉ phản ánh tracking chưa thấy reply phù hợp |
| UDP entry có `[ASSURED]` | Ứng dụng đã xử lý request OK? | **Không**; đó là nhãn conntrack, khác app response |
| Flow cũ lỗi sau idle, SYN mới thành công | NAT timeout đã chắc chắn? | **Chưa**; còn connection pooling, app/proxy close, route, HA |
| Traffic đều nhưng kết nối cứ đủ 60 phút thì đóng | Nghi gì? | **Absolute lifetime**, deployment drain hoặc chính sách tương đương |
| `conntrack_count` thấp sau sự cố | Loại trừ bảng từng đầy? | **Không**; cần chuỗi thời gian/counter peak |
| `insert_failed` tăng lúc hàng nghìn connection mới lỗi | Kiểm gì? | Table/quota pressure, flow creation rate, NAT port allocation |
| UDP datagram `sendto()` thành công | Server chắc nhận được? | **Không**; chỉ chứng minh thao tác local được chấp nhận |
| Client gửi heartbeat nhưng NAT vẫn aging-out | Tăng heartbeat chắc được? | **Không**; kiểm packet đi đúng flow/hop và timer có refresh không |
| WAN capture không thấy gói, LAN thấy | Khẳng định NAT drop ngay? | **Chưa**; kiểm filter, route, offload, policy logs |
| Sau HA failover nhiều socket cũ lỗi đồng thời | Chỉ cần tăng TCP timeout? | **Không**; kiểm session sync và đường hai chiều |
| QUIC đổi external source port nhưng còn cùng CID | Có thể là rebinding? | **Có thể**, cần endpoint QUIC log/path validation |
| `Test-NetConnection` TCP mới thành công | Socket HTTP/2 pool cũ được xác nhận tốt? | **Không**; đó là hai flow có state khác nhau |
| FIN từ server trước khi NAT state mất | Kết luận NAT xóa state gây đóng? | **Không**; server có thể chủ động kết thúc |
| TCP retransmit nhưng server không thấy DATA | Cần đo gì? | Client/GW LAN/WAN/server, conntrack state, route và return path |

### Bài tập tình huống mở

**Bài A.** API TCP tốt khi gọi liên tục, thất bại ở lần đầu sau 4 phút idle rồi retry tốt. Gateway timeout cấu hình 180 giây, nhưng proxy cũng có idle timeout 180 giây. Có đủ bằng chứng quy cho NAT không?

**Gợi ý:** chưa. Ghi FIN/RST, session aged-out, drop logs và packet ingress/egress cho **cùng flow**; so client pool và proxy upstream connection. Hai timer trùng giá trị không xác định ai gây ra lỗi.

**Bài B.** Khi nâng ngưỡng UDP timeout từ vài chục giây lên nhiều phút, số entry và RAM tăng mạnh. Có nên tăng tiếp vì ứng dụng vẫn chậm?

**Gợi ý:** không. Xem actual UDP response, NAT mapping/port quota, flow creation/expiry rate và queue ứng dụng. Cân nhắc heartbeat/response pattern, capacity plan, client retry và timer phù hợp với đặc tính protocol; không hy sinh tài nguyên chung để che lỗi ứng dụng.

**Bài C.** Client nhận `DEADLINE_EXCEEDED` cho lệnh tạo đơn hàng, rồi retry và tạo hai đơn. Có nên coi timeout là lỗi kết nối và cứ retry?

**Gợi ý:** không. Deadline phản ánh client chưa nhận kết quả kịp; server có thể đã commit. Phải đối chiếu transaction ID, idempotency key và retry policy, đồng thời điều tra NAT/proxy/DB bằng request ID.

## 15. Mẫu ghi nhận sự cố conntrack timeout

~~~text
Thời gian và múi giờ; client/server/gateway có đồng bộ đồng hồ không:
Ứng dụng, loại TCP/UDP/QUIC, hostname, A/AAAA và remote endpoint:
5-tuple phía client; mapping/tuple ở NAT WAN; reply tuple:
Network namespace, VRF, zone, ingress/egress interface và proxy:
Socket state client/server, last successful I/O, thời gian idle:
Conntrack entry, TCP/UDP state, timeout remaining, timestamp NEW/DESTROY:
Idle timeout / absolute lifetime / chính sách per-flow đang có:
Gateway count/max, drop/insert_failed, NAT port allocation, HA events:
Gói client gửi trước/sau idle, captures hai phía NAT:
Gói server nhận/gửi, reverse translation, FIN/RST/ICMP:
Application error nguyên bản, retry, connection ID và side effect:
Điều chứng minh được và các điểm capture/log hỗ trợ:
Giả thuyết còn mở; phép thử một biến kế tiếp:
Thay đổi được phê duyệt, rollback, chỉ số sau khi thay đổi:
~~~

## 16. Điều cần ghi nhớ

**State TCP/UDP trên NAT, firewall hoặc load balancer không đồng nhất với socket của endpoint.** TCP có thể còn `ESTABLISHED` ở client dù mapping trên gateway đã biến mất; UDP không có handshake TCP nhưng NAT vẫn cần nhớ translation và quy tắc filtering để đưa phản hồi đúng đường. Timeout có thể theo **inactivity**, **tuổi kết nối tối đa**, trạng thái protocol hoặc áp lực tài nguyên — không nên suy từ một số giây tròn trong log client.

Hãy khoanh vùng bằng **một flow cụ thể: gói cuối trước idle → conntrack timer/entry → packet sau idle ở ingress/egress → đường phản hồi → retry/side effect**. Phân biệt age-out với FIN/RST từ server, proxy timeout, HA failover, route bất đối xứng và hết bảng/port. Chỉ thay timer, heartbeat, connection pooling hay NAT policy sau khi có bằng chứng từ đúng chặng; sau đó kiểm cả **độ ổn định kết nối, mức sử dụng trạng thái và kết quả nghiệp vụ**, thay vì thay cấu hình theo phỏng đoán.
