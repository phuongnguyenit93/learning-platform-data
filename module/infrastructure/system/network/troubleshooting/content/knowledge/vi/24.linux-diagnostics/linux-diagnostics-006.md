# Phân tích conntrack, reverse path filtering và chuyển tiếp gói

Một máy Linux đóng vai trò gateway giữa mạng ứng dụng `10.10.1.0/24` và mạng dịch vụ `10.60.2.0/24`. TCP SYN từ client đến server nhìn thấy trên interface vào, tuyến đi được kernel công bố là hợp lệ, thậm chí firewall có rule `accept tcp dport 443`, nhưng server không bao giờ nhận SYN. Trong một sự cố khác, server nhận SYN và gửi SYN/ACK, song gateway không chuyển câu trả lời về client. Người vận hành đoán “iptables thiếu rule” rồi chuẩn bị bật toàn bộ forwarding. **Đây là cách xử lý nguy hiểm và chưa được chứng minh**: packet có thể bị loại bởi **reverse path filtering (rp_filter)**, sai bảng định tuyến theo policy, thiếu `ip_forward`, rule forward, conntrack/NAT state, XDP/tc, hoặc đơn giản là capture sai interface/hướng.

Bài thuộc chương **Chẩn đoán Linux** của module `NETWORK_TROUBLESHOOTING`. Chúng ta ghép **đường đi packet, tra cứu route, conntrack, NAT, Linux source validation và firewall hooks** để giải thích vì sao một packet có thể xuất hiện ở ingress nhưng không tới egress. Mục tiêu là **thu log, counters và packet capture tại đúng ranh giới** rồi mới đề xuất thay đổi có kiểm soát, thay vì tắt `rp_filter` hoặc mở tất cả rule theo cảm tính.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Vẽ được đường đi khái quát của packet qua `PREROUTING`, **quyết định định tuyến**, `INPUT`, `FORWARD`, `OUTPUT` và `POSTROUTING`; nhận biết packet **đến chính host** khác packet **được host chuyển tiếp**.
- Phân biệt **trạng thái conntrack** (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, `UNTRACKED`) với trạng thái TCP socket (`SYN-SENT`, `SYN-RECV`, `ESTABLISHED`).
- Đọc **original/reply tuples**, SNAT/DNAT, conntrack zones, timeout, table size và sự khác biệt giữa các gói có cùng flow trước/sau NAT.
- Giải thích **IPv4 reverse path filtering** ở chế độ 0/1/2; biết tại sao route bất đối xứng, multihoming, VPN, VRF và firewall marks có thể làm strict mode từ chối packet hợp lệ.
- Đối chiếu `ip route get`, `ip rule`, `sysctl`, `conntrack`, `nft`/`iptables`, `tcpdump`, `ss` và kernel logs bằng một quy trình chỉ đọc.
- Phân biệt lỗi **rp_filter**, thiếu IPv4/IPv6 forwarding, rule FORWARD, conntrack table full, NAT return-path, socket listening và MTU/PMTUD.
- Thiết kế test hai chiều, ma trận ingress/egress và biên bản sự cố đủ bằng chứng cho người phê duyệt thay đổi.

## 2. Bốn lớp phải phân tích riêng

Khi một packet “mất trên Linux gateway”, luôn tách bốn câu hỏi:

| Lớp | Câu hỏi | Nguồn bằng chứng |
| --- | --- | --- |
| **L2 / điểm nhận** | Packet thật sự đã vào NIC/veth/tunnel nào? Neighbor/ARP có tốt? | `tcpdump` tại ingress, link counters, neighbor |
| **L3 / routing & source validation** | Đích đi qua route nào? Địa chỉ nguồn có hợp lệ theo `rp_filter`? Forwarding đã bật? | `ip route`, `ip rule`, `ip route get`, `sysctl`, martian logs |
| **Netfilter / state / NAT** | Packet match hook/rule nào? Có entry conntrack? Original/reply tuple và NAT mapping đúng? | `nft -a list ruleset`, `iptables -nvL`, `conntrack -L/-S/-C`, logs |
| **L4–L7** | SYN/SYN-ACK/ACK, TLS, HTTP hoặc UDP response diễn ra đến đâu? | `ss`, capture hai đầu, service/proxy logs, `curl` |

Không xem `ss -ltn` của gateway rồi kết luận server đích không listen; nếu gateway chỉ **forward** packet, socket đích nằm ở **host backend**. Cũng không lấy `conntrack ESTABLISHED` làm chứng minh HTTP 200 hoặc packet đã đi hết đường.

### 2.1. Ba đường đi cần phân biệt

~~~mermaid
flowchart TD
    IN["Packet đến Linux NIC / veth / tunnel"] --> PRE["PREROUTING: hooks, conntrack, DNAT nếu có"]
    PRE --> RT{"Kernel route / source validation / local delivery?"}
    RT -->|"Đích thuộc host"| INPUT["INPUT hooks"]
    INPUT --> LOCAL["Local socket/process"]
    RT -->|"Chuyển tiếp"| FWD["FORWARD hooks"]
    FWD --> POST["POSTROUTING: SNAT nếu có"]
    POST --> OUTIF["Egress interface / next hop"]
    PROC["Local process gửi packet"] --> OUTPUT["Local OUTPUT + routing"]
    OUTPUT --> POST
~~~

Sơ đồ thể hiện **logic IP path khái quát**. Các hook có thể được triển khai bằng nftables, iptables, conntrack, NAT, tc, XDP, bridge, eBPF, virtual switch hay offload phần cứng với vị trí khác nhau. Không coi một biểu đồ là thứ tự tuyệt đối của mọi hook/driver trong mọi kernel.

## 3. Khi nào packet đi qua INPUT, FORWARD hay OUTPUT?

| Flow | Kernel làm gì? | Chain/hook cần ưu tiên |
| --- | --- | --- |
| Client → SSH/TCP dịch vụ **trên chính gateway** | Local delivery | `PREROUTING → INPUT` |
| Client mạng A → server mạng B, gateway chỉ định tuyến | Forward transit | `PREROUTING → FORWARD → POSTROUTING` |
| Process trên gateway gọi remote API | Local-originated | `OUTPUT → POSTROUTING` (cùng route/local hooks có thể tham gia) |
| Remote response về socket process trên gateway | Local delivery | `PREROUTING → INPUT` |
| Bridged traffic trong Linux bridge | Chuyển tiếp lớp 2, tùy bridge/netfilter config | Bridge-family hooks; có thể có tương tác IPv4/IPv6 netfilter tùy `br_netfilter` |

**Bẫy phổ biến:** Có rule `INPUT accept tcp dport 443` **không đồng nghĩa** packet client → backend qua gateway được phép; đường transit thường cần xét `FORWARD`. Ngược lại, mở `FORWARD` không sửa kết nối tới **chính gateway** nếu `INPUT` chặn, hoặc chưa có local listener.

### 3.1. Forwarding là điều kiện riêng của kernel

Trên Linux, một gateway IPv4 thông thường cần cơ chế IP forwarding phù hợp. Đọc, **không thay đổi**:

~~~bash
# Đọc công tắc IPv4 forwarding
sysctl net.ipv4.ip_forward

# Đọc các thông số IPv6 forwarding đang có
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.default.forwarding

# Đọc interface, địa chỉ và tuyến
ip -br link
ip -br address
ip -4 route show
ip -6 route show
~~~

`net.ipv4.ip_forward=0` cho biết forwarding IPv4 bị tắt theo cơ chế sysctl thông thường; `=1` **chỉ là một điều kiện cần**, không bảo đảm firewall/NAT/route/neighbor/return path tốt. Với IPv6, các cơ chế forwarding/RA acceptance có liên hệ khác IPv4 và có cấu hình theo interface; đọc đúng host/network namespace, đừng lấy output của một router khác làm kết luận cho pod hoặc VM đang xử lý gói.

**Không chạy** `sysctl -w net.ipv4.ip_forward=1` hoặc thay IPv6 forwarding chỉ vì một SYN mất: đó là thay đổi hành vi host/router, có thể mở đường chuyển tiếp ngoài thiết kế.

## 4. Một packet qua netfilter: vị trí conntrack và NAT

Với IPv4 routed forwarding theo cấu hình thông dụng:

1. NIC/driver đưa packet vào Linux (trước đó có thể có XDP/tc hoặc offload).
2. Các netfilter **PREROUTING hooks** có thể xử lý raw, conntrack và destination NAT; thứ tự cụ thể dựa trên **hook priority**.
3. Kernel phân tích đích, source validation và bảng định tuyến để chọn **local INPUT** hay **FORWARD**.
4. Các rule `FORWARD` quyết định traffic transit có được phép đi tiếp không.
5. **POSTROUTING hooks** có thể thực hiện SNAT/masquerade và các thao tác khác.
6. NIC/tunnel/neighbor xử lý packet ra wire hoặc overlay; return packet phải qua quy trình tương ứng.

### 4.1. Một số priority nftables thường gặp

| Mốc logic thường gặp | Priority netfilter điển hình | Giải thích |
| --- | ---: | --- |
| Raw PREROUTING | `raw = -300` | Có thể đánh dấu notrack hoặc xử lý sớm |
| Conntrack | `-200` | Theo dõi connection/state khi được bật và packet không `notrack` |
| Destination NAT | `dstnat = -100` | DNAT trước quyết định route ở PREROUTING |
| Filter FORWARD/INPUT | `filter = 0` | Các base chains filter thường ở priority 0 |
| Source NAT | `srcnat = 100` | SNAT thường ở POSTROUTING |

Đây là **các giá trị mặc định/điển hình theo cơ chế netfilter**, không phải quy tắc rằng mọi ruleset nhất thiết có đủ chains hoặc cùng priority. nftables cho phép base chains với priorities khác nhau; một hook có thể có **nhiều base chains**, và một packet có thể tiếp tục qua chains khác ngay cả khi từng chain trước đó trả `accept`. Ngoài ra, drop ở XDP/tc, routing hoặc thiết bị ngoài host có thể khiến packet **không bao giờ đến chain đang xem**.

### 4.2. Câu hỏi cần chốt khi nhìn packet ở ingress

- Packet đã đến **interface nào** và thuộc IPv4 hay IPv6?
- Packet **đích cuối** là IP của gateway, VIP DNAT hay IP backend?
- Sau DNAT, **route tới đích mới** đi ra interface nào?
- Reverse-path/source-validation có chấp nhận **địa chỉ nguồn trên ingress này** không?
- `FORWARD` hook có thấy packet và rule nào match?
- Postrouting SNAT có thay source IP/port không?
- Return packet sẽ về **cùng gateway/conntrack zone** hay bị route bất đối xứng?

## 5. Conntrack là gì và không phải gì?

**Connection tracking (conntrack)** theo dõi các **luồng packet có liên hệ** trong netfilter, giúp firewall stateful biết một packet có phải là khởi đầu, thuộc flow đã quan sát hai chiều, liên quan một flow khác hoặc không hợp lệ theo logic tracking. Nó cũng giúp NAT duy trì mapping giữa original/reply directions.

**Conntrack không phải bảng socket của ứng dụng.** Một kernel có thể thấy traffic forwarded cho hai máy khác mà gateway **không sở hữu TCP socket** tương ứng. Ngược lại, một TCP socket trên host không nhất thiết có entry conntrack nếu rule notrack, flow offload, namespace hoặc path khác.

### 5.1. Các trạng thái netfilter dùng trong rule

| `ct state` | Cách hiểu thực tế | Cảnh báo |
| --- | --- | --- |
| **NEW** | Packet thuộc một flow chưa được xác nhận hai chiều theo cơ chế conntrack; có thể là SYN đầu tiên hoặc một UDP request mới | **Không đồng nghĩa chỉ TCP SYN**; một số hệ thống có cơ chế TCP loose pickup |
| **ESTABLISHED** | Conntrack đã thấy traffic theo **hai chiều** / đủ điều kiện phân loại established theo bộ theo dõi | **Không nhất thiết** TCP 3-way handshake đã hoàn tất hay ứng dụng nhận dữ liệu |
| **RELATED** | Packet không phải chính flow cũ nhưng có liên hệ hợp lệ, thường gặp ICMP error có quoted original flow, một số helper-mediated flows | Không mở mọi ICMP error, cũng không mặc nhiên cho mọi traffic phụ |
| **INVALID** | Packet không thể gắn hợp lệ vào state theo logic tracking/policy (có thể do thứ tự, checksum, không có state…) | Không tự kết luận packet độc hại hoặc network loss |
| **UNTRACKED** | Packet được cố ý bỏ qua tracking bằng cơ chế `notrack` hay cấu hình phù hợp | Không có state để dựa vào rule `ESTABLISHED,RELATED` |

Để dùng trong nftables có thể thấy biểu thức như `ct state established,related`. Ở iptables legacy, khái niệm tương ứng có trong match `conntrack` hoặc `state` tùy bản/backend. **Trạng thái conntrack là trạng thái theo dõi**, không phải trạng thái kết nối TCP socket `ss` hiển thị.

### 5.2. Ví dụ một TCP handshake bình thường

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as Linux gateway có conntrack
    participant S as Server B
    C->>G: SYN A:53001 → B:443
    Note over G: Conntrack flow mới / original direction
    G->>S: SYN
    S-->>G: SYN/ACK B:443 → A:53001
    Note over G: Đã thấy reply direction; state tracking thay đổi
    G-->>C: SYN/ACK
    C->>G: ACK
    G->>S: ACK
    Note over C,S: Socket TCP có thể ESTABLISHED sau handshake
~~~

Một rule `ct state established accept` có thể chấp nhận traffic **return** sau khi conntrack thấy reply hợp lệ. Nhưng không phải cứ capture thấy SYN/ACK là tất cả trạng thái/counter đều ở mức bạn tưởng: kernel TCP tracking, checksum validation, flow offload, timeouts và điểm capture quyết định trạng thái cụ thể. Đọc **entry và counter thực**.

### 5.3. UDP và ICMP cũng có conntrack

- **UDP** không có 3-way handshake, nhưng conntrack vẫn dùng tuple, timeout, original/reply packets để theo dõi một luồng datagram.
- **ICMP Echo** có thể được theo dõi theo định danh và chiều; reply liên quan không cần TCP port.
- **ICMPv4 Fragmentation Needed** và **ICMPv6 Packet Too Big** có thể được phân loại `RELATED` nếu quoted original packet khớp một flow tracked và policy chấp nhận.
- QUIC chạy trên **UDP**, nên phải xem UDP conntrack/NAT idle timeout và QUIC logs, không lấy TCP state làm thay thế.

## 6. Đọc một conntrack entry: original và reply tuple

Trên Linux có `conntrack-tools` và quyền phù hợp:

~~~bash
# Đọc số entry và thống kê subsystem; không flush/xóa
sudo conntrack -C
sudo conntrack -S

# Trong lab traffic ít, liệt kê TCP entries; production lớn cần giới hạn/query đúng scope
sudo conntrack -L -p tcp

# Lọc theo original source/destination khi tool hỗ trợ tùy chọn này
sudo conntrack -L -p tcp --orig-src 10.10.1.20 --orig-dst 10.60.2.30
~~~

`conntrack -L` có thể tạo output rất lớn, làm tăng chi phí CPU/IO và **lộ IP/port/metadata của nhiều flow**; tuyệt đối tránh liệt kê toàn bộ ở production tải cao nếu chưa xác định phạm vi. Không dùng `conntrack -F` hoặc `-D` để “làm sạch state” khi điều tra vì có thể phá kết nối đang hoạt động.

### 6.1. Ví dụ NAT chiều ra Internet

Giả sử gateway thực hiện SNAT:

~~~text
Client LAN:     10.10.1.20:53001
Server public:  203.0.113.50:443
Gateway WAN:    198.51.100.10:62001  (SNAT port có thể thay)

Ở LAN:  10.10.1.20:53001  → 203.0.113.50:443
Ở WAN:  198.51.100.10:62001 → 203.0.113.50:443

Reply WAN: 203.0.113.50:443 → 198.51.100.10:62001
Reply LAN: 203.0.113.50:443 → 10.10.1.20:53001
~~~

`203.0.113.0/24` và `198.51.100.0/24` là **địa chỉ dành cho tài liệu**, không đại diện một dịch vụ Internet thật. Ví dụ giả định địa chỉ gateway và mapping đều có thể định tuyến trong lab.

Một entry có thể hiển thị dạng rút gọn:

~~~text
tcp 6 431999 ESTABLISHED
  src=10.10.1.20 dst=203.0.113.50 sport=53001 dport=443
  src=203.0.113.50 dst=198.51.100.10 sport=443 dport=62001
  [ASSURED] ...
~~~

- Tuple **đầu** thường là **original direction trước NAT** mà conntrack ghi nhận.
- Tuple **sau** mô tả **reply direction** như conntrack kỳ vọng (bao gồm IP/port sau dịch NAT); đọc mapping NAT khi ghép với pcap.
- `[ASSURED]` là một status flag phục vụ tracking/eviction behavior theo protocol, **không** là chứng chỉ rằng packet chưa hề bị mất hoặc ứng dụng thành công.
- Giá trị timeout `431999` **chỉ minh họa** và biến đổi theo protocol state, kernel config, packet traffic.
- Output thực phụ thuộc kernel, conntrack-tools, namespace, zone, NAT mode và các flags; đừng dựa một dòng mẫu để parse cố định.

### 6.2. Tại sao reply tuple khác original tuple?

Vì NAT thay **source** ở chiều đi, packet trả về có destination là **public SNAT address/port**, không phải source private nguyên gốc. Conntrack phải nhớ chuyển đổi đó để mapping return traffic về client.

Với **DNAT**, gateway đổi **đích** của packet đến VIP thành backend. Reply tuple/flags có thể phản ánh backend và client theo mapping. Vì vậy **so pcap ở trước/sau NAT phải ghép mapping**; grep đơn thuần `src=client-private dst=server-public` trên WAN có thể không tìm thấy packet mặc dù nó đã đi đúng.

### 6.3. Conntrack zone và network namespace

Trong container, Kubernetes CNI, multi-tenant overlay, bridge hoặc gateway có policy nâng cao, có thể tồn tại **conntrack zones** để phân tách các flow có tuple trùng nhau. Flow từ zone A không tự được coi là state của zone B. Namespace khác có **network stack và điểm nhìn riêng**; `conntrack -L` ở một namespace không nhất thiết cho thấy toàn bộ state bạn kỳ vọng ở namespace khác.

Khi debug, ghi **host/node, namespace, conntrack zone, tuple trước/sau NAT và mốc thời gian**. Nếu có flowtable/hardware offload, **packet counter ở slow-path rule không nhất thiết tăng theo từng data packet**, dù flow vẫn truyền.

## 7. Conntrack status, timeout và “table full”

Một gateway có thể hoạt động tốt lúc tải nhỏ nhưng gặp sự cố khi nhiều kết nối/UDP flows xuất hiện. Điều tra **usage** và **errors**, không chỉ đọc `ct state INVALID` trong một packet:

~~~bash
# Các sysctl có thể tồn tại khi nf_conntrack được nạp
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Timeout thông dụng để khảo sát; có thể khác kernel/protocol
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# Stats từ conntrack-tools (nếu cài và có quyền)
sudo conntrack -S

# Kiểm tra kernel logs theo cửa sổ, tránh grep toàn hệ thống không giới hạn
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:10:00' --no-pager
~~~

**Ghi chú:** namespace, kernel modules và cấu hình hệ thống có thể khiến một số sysctl/`conntrack -S` không tồn tại hoặc khác định dạng. Giá trị `nf_conntrack_count/max` là **quan sát tại thời điểm đọc**, không tự đồng nghĩa một packet cụ thể đã bị drop. Không tự tăng `nf_conntrack_max` khi chưa xem RAM, hash buckets, timeouts, conntrack workload và hiệu quả của endpoint.

### 7.1. Những dấu hiệu table pressure

| Quan sát | Phù hợp với điều gì? | Bằng chứng tiếp |
| --- | --- | --- |
| `nf_conntrack_count` gần `nf_conntrack_max` kéo dài | Conntrack capacity pressure | Stats `insert_failed`/`drop` nếu có, kernel logs, flow rate |
| Kernel log dạng `nf_conntrack: table full, dropping packet` | Tracking table đầy ở thời điểm ghi log | Timestamp, ingress flow, count/max, vùng xảy ra |
| TCP SYN mới fail nhưng kết nối cũ vẫn chạy | Có thể entry mới không được tạo hoặc bị policy drop | Capture SYN, counter insert errors, FORWARD/NAT rule |
| UDP/QUIC lỗi sau idle hoặc burst | NAT/conntrack timeout, state churn hoặc table pressure | `conntrack -L -p udp` có filter, client/server logs, tuple |
| `ct state invalid` tăng | Packet không khớp tracking; có nhiều nguyên nhân | Sequence/fragment/checksum, route, table, timeouts |
| CPU gateway cao, pps tăng | Conntrack/IRQ/NIC/crypto pressure | CPU/softirq, NIC stats, perf telemetry được phép |

**Không nhầm:** Một số `insert_failed` hoặc drops có thể do nguyên nhân khác cấu hình full; tên counters khác driver/kernel. Luôn xem **delta theo cửa sổ lỗi** và kết hợp log/capture, không kết luận từ một total tích lũy.

### 7.2. Vì sao timeout cần đọc theo protocol?

- TCP established có timeout dài hơn một flow UDP một chiều theo mặc định phổ biến, nhưng exact values là **kernel/config-specific**.
- UDP mapping có thể hết hạn khi không có traffic; server reply muộn hoặc QUIC dùng NAT rebinding có thể không match entry cũ.
- TCP FIN/RST, half-open, retransmission và loose pickup có cách tracking khác “ESTABLISHED socket = forever”.
- Một flow từ vùng NAT khác có thể gặp **port reuse** khi entry hết hạn, làm việc ghép pcap theo địa chỉ/port mà không có timestamp bị sai.

Chỉ hạ/tăng timeouts sau khi có bằng chứng traffic pattern, memory pressure và phê duyệt; thay timeout toàn cục có thể làm hết state của dịch vụ khác.

## 8. Reverse path filtering: xác minh nguồn theo đường về

**Reverse path filtering (RPF)** là cơ chế kiểm tra **địa chỉ nguồn** của packet đi vào Linux dựa trên kết quả tra cứu **đường định tuyến ngược**: nếu muốn gửi packet **tới IP nguồn đó**, kernel sẽ chọn đường nào? Với IPv4 Linux, `rp_filter` có các chế độ qua `net.ipv4.conf.*.rp_filter`.

Một mô hình:

~~~mermaid
flowchart TD
    A["IPv4 packet src=S, dst=D vào interface I"] --> B["Kernel xem route ngược tới source S"]
    B --> C{"rp_filter mode áp dụng?"}
    C -->|"0 off"| D["Không loại bằng kiểm tra này<br/>vẫn còn route/firewall khác"]
    C -->|"1 strict"| E{"Best reverse route dùng interface I?"}
    E -->|"Có"| F["Qua bước source validation"]
    E -->|"Không"| G["Có thể drop as martian/source validation"]
    C -->|"2 loose"| H{"S có route hợp lệ qua bất kỳ interface?"}
    H -->|"Có"| F
    H -->|"Không"| G
~~~

Đây là **mô hình khái quát**. Kết quả thực tế chịu policy routing, marks, namespaces, route types, tunnel/VRF và kernel version; **rp_filter không thay thế firewall anti-spoof policy** và không đủ đảm bảo packet hợp lệ nghiệp vụ.

### 8.1. Giá trị 0/1/2 trong IPv4 Linux

| `rp_filter` | Tên | Điều kiện khái quát | Đường nào thường phù hợp |
| ---: | --- | --- | --- |
| **0** | Disabled | Không áp kiểm tra source bằng cơ chế này | Cần source validation khác bằng route/firewall/ACL phù hợp |
| **1** | Strict | Đường tốt nhất để quay về source phải qua **cùng interface mà packet đi vào** | Mạng single-homed, routing tương đối đối xứng |
| **2** | Loose | Source phải **có thể tới được qua một route hợp lệ** dù không nhất thiết cùng interface | Mạng multihomed/asymmetric routing có policy phù hợp |

**Nghiêm cấm suy “loose là allow all”:** nguồn không có route hợp lệ vẫn có thể bị loại; kể cả khi rp_filter cho qua, firewall `INPUT/FORWARD`, ACL của switch, XDP/tc hoặc route thực vẫn có thể drop.

### 8.2. Cách Linux tổng hợp all và interface

Ở IPv4, chế độ hiệu lực thường lấy **giá trị số lớn hơn** giữa:

\[
\mathrm{effective\ rp\_filter}(I)
=\max\bigl(\mathrm{conf/all/rp\_filter},\ \mathrm{conf/I/rp\_filter}\bigr).
\]

**Điểm dễ đọc sai:** `0 = off`, `1 = strict`, `2 = loose`; vì giá trị **2 lớn hơn 1**, nếu `all=2` và `eth1=1` thì kết quả theo phép kết hợp số là **loose**, **không phải strict**. Tên “strict” không có nghĩa ưu tiên cao hơn khi lấy maximum.

`conf/default` có vai trò trong **giá trị mặc định cho interface mới** ở nhiều cấu hình, không nên lấy `default` thay cho trạng thái của interface ingress đang xử lý packet.

### 8.3. Lệnh đọc đúng interface và các tham số liên quan

~~~bash
# Ví dụ packet vào eth1; chỉ đọc, không sysctl -w
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
sysctl net.ipv4.conf.default.rp_filter

# Source validation với firewall mark; đọc cả all và interface
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth1.src_valid_mark

# Martian/source validation logs khi được bật theo chính sách
sysctl net.ipv4.conf.all.log_martians
sysctl net.ipv4.conf.eth1.log_martians
~~~

Không phải interface thực luôn tên `eth1`; có thể là `ens5`, `wg0`, `vxlan100`, `veth...` hoặc NIC ảo khác. **Phải xem ingress thực trên capture**, không mặc định gateway nhận qua interface chứa default route.

## 9. Tại sao routing bất đối xứng làm strict rp_filter loại packet?

Giả sử Linux gateway có hai uplinks:

~~~text
Client nguồn S = 198.51.100.25
Packet vào gateway qua eth1 (ISP-B)

Routing table:
  default via 203.0.113.1 dev eth0    (ISP-A, route được ưu tiên)
  default via 192.0.2.1 dev eth1      (ISP-B, route dự phòng)

Khi kernel tra route ngược tới 198.51.100.25:
  best reverse route → eth0 (theo policy/metric hiện tại)
Nhưng packet thực đã vào eth1.

rp_filter strict (1) → có thể từ chối packet như nguồn sai đường.
rp_filter loose (2) → có thể chấp nhận nếu nguồn reachable,
                    còn phụ thuộc route/mark/policy khác.
~~~

Ba prefix public trong ví dụ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là **dải dành cho tài liệu**, không phải địa chỉ ISP thực.

**Kết luận đúng:** strict RPF có thể không phù hợp với mạng có **đường đi/về bất đối xứng được thiết kế**. Nhưng **không tự tắt rp_filter**: hãy kiểm tra route tables, IP rules, interface, ingress, anti-spoof policy và cấu hình mong muốn của mạng. Nếu source thực sự giả mạo hoặc đi sai cổng theo thiết kế, strict RPF đang thực hiện một phần chức năng bảo vệ.

### 9.1. Một câu hỏi hai chiều

Đối với packet **A → B** vào eth1, strict rp_filter hỏi: “**Nếu gateway gửi tới A/source, nó sẽ dùng interface nào?**” Đây không giống câu hỏi forwarding route “**nếu gửi tới B/destination thì đi interface nào?**”.

Một route tới B qua eth2 có thể hoàn toàn đúng nhưng packet vẫn bị **source validation** loại vì route quay về A ưu tiên eth0 thay vì eth1. Khi điều tra phải **xem cả route đến destination lẫn route ngược đến source**.

## 10. Policy routing, fwmark, VRF và rp_filter

Trong mạng nhiều uplinks, route có thể được chọn bằng **ip rules, fwmark, source address, VRF/l3mdev hoặc routing tables khác**. Dùng `ip rule show` và `ip route show table ...` để hiểu; không chỉ đọc `ip route` mặc định.

~~~bash
# Xem IPv4/IPv6 policy rules
ip -4 rule show
ip -6 rule show

# Xem route bảng main, local và thông tin rule tables khi cần
ip -4 route show table main
ip -4 route show table local

# Route đi về đích (ví dụ; kết quả tùy namespace/VRF/mark)
ip -4 route get 10.60.2.30 from 10.10.1.20

# Route ngược tới source (một phép đối chiếu thủ công)
ip -4 route get 198.51.100.25

# Cần biết đường nhận của packet:
ip -br link
ip -4 address show
~~~

`ip route get <source>` là phép **xấp xỉ để xem routing lookup trong ngữ cảnh lệnh**; nó không tự mô phỏng trọn vẹn kernel `rp_filter` khi packet thực mang mark, iif, VRF, policy rules, source address hoặc conntrack state khác. Nếu nghi rule có `fwmark`, phải ghi **packet skb mark** tại điểm phù hợp và route lookup tương ứng bằng công cụ được cấp quyền.

### 10.1. `src_valid_mark` và mark của packet

- Linux có sysctl IPv4 `src_valid_mark` để quyết định có xét **fwmark của packet** trong reverse path lookup hay không.
- Một policy routing dựa trên fwmark có thể khiến việc tra route ngược **khác route main**. Với luồng bất đối xứng, đây là yếu tố quan trọng khi giải thích tại sao rp_filter pass/fail.
- **Conntrack mark (`ct mark`)** và **packet/skb mark (`meta mark`)** là **hai giá trị khác nhau**; chúng có thể được copy qua rule nhưng không mặc nhiên đồng nhất.
- Mark phải tồn tại **đúng thời điểm source validation sử dụng**; việc thấy mark ở một hook/capture về sau không chứng minh kernel đã dùng mark đó trong kiểm tra trước.
- `src_valid_mark` có thể được tổng hợp từ `conf/all` và `conf/interface` theo hành vi kernel; ghi cả hai và kiểm tra tài liệu/implementation của nền tảng.

**Không khuyến nghị bật `src_valid_mark=1` đại trà**. Điều đó có thể phù hợp khi mark được dùng **đối xứng cả hai chiều** và route policy được thiết kế tương ứng; nếu chỉ đánh mark một chiều, kết quả có thể ngược mong muốn.

### 10.2. VRF/network namespace

Một gateway trong VRF, pod/CNI hoặc container có thể có route table, rp_filter setting, conntrack zone và view của interface khác host shell mặc định. Điều này tạo bẫy:

~~~text
Operator trên host mặc định:
  ip route get 10.60.2.30 → via eth0

Packet thực từ pod/netns/veth:
  policy route/tunnel → via vxlan100

RPF thực:
  kiểm tra trên ingress của flow trong ngữ cảnh mạng cụ thể
  ≠ suy từ route get tại namespace quản trị mặc định
~~~

Ghi rõ **node, interface, VRF, namespace, zone và owner của network path**. Chỉ thực thi `ip netns exec ...`/công cụ CNI trong scope được phép; không tự đổi network namespace hoặc tạo route mới.

## 11. IPv6 có “rp_filter” giống IPv4 không?

**Không được dùng máy móc** `net.ipv4.conf.*.rp_filter` để suy IPv6 đã được kiểm tra nguồn. Các sysctl `rp_filter` ở đây là **cơ chế IPv4 Linux**. IPv6 có **Neighbor Discovery, Router Advertisement, source-address selection, forwarding, firewall, policy routing** và các cơ chế chống spoofing khác; tuy nhiên không có nghĩa một `net.ipv6.conf.*.rp_filter` tương ứng tồn tại và hoạt động như IPv4 trên mọi Linux.

Với IPv6, thiết kế source validation có thể dùng **firewall/FIB-based checks**, chính sách prefix theo ingress, router ACL/uRPF trên thiết bị mạng hoặc công cụ mạng khác tùy nền tảng. Khi xem nftables, một rule `fib` có thể so kết quả lookup với interface ingress, nhưng cách match **strict/loose** phải được thiết kế chính xác theo protocol family và policy; không copy một rule ví dụ chưa được kiểm chứng vào production.

### 11.1. IPv6 forwarding và return path

~~~bash
# Chỉ đọc trạng thái forwarding/route/neighbor IPv6
sysctl net.ipv6.conf.all.forwarding
ip -6 route show
ip -6 rule show
ip -6 neigh show

# Kiểm tra các ICMPv6 messages cần cho ND/PMTUD trong capture
sudo tcpdump -i eth1 -nn -tttt -vvv -c 80 'icmp6'
~~~

IPv6 router **không phân mảnh gói transit**; nếu packet quá lớn cho hop, nó cần xử lý ICMPv6 **Packet Too Big, Type 2 Code 0**, theo cơ chế chuẩn và policy. Nếu firewall chặn PTB chiều về, TCP/QUIC lớn có thể treo dù SYN/handshake nhỏ qua được. **Đó là lỗi PMTUD**, không phải bằng chứng `rp_filter` IPv4 đang drop IPv6.

## 12. Đọc firewall ruleset mà không nhầm hook, family và backend

Trên hệ thống dùng nftables:

~~~bash
# Chỉ đọc, xuất cả handles để đối chiếu rule ID
sudo nft -a list ruleset

# Nếu cần chỉ đọc một table/chain đã biết, giảm độ dài output
# Ví dụ minh họa, không giả định tên table tồn tại:
sudo nft list table inet filter
~~~

Trên hệ thống dùng iptables hoặc compatibility backend:

~~~bash
# Chỉ đọc chính sách FORWARD với counters
sudo iptables -t filter -nvL FORWARD
sudo ip6tables -t filter -nvL FORWARD

# Chỉ đọc rule và NAT tables (tên chain phụ thuộc nền tảng)
sudo iptables -S
sudo iptables -t nat -S
sudo ip6tables -S
~~~

**Không có bảo đảm một host dùng đồng thời hai hệ thống như hai bộ rule độc lập.** Nhiều bản Linux sử dụng `iptables-nft` tương thích với nftables, một số dùng legacy backend; Kubernetes CNI, firewalld, nftables và network manager có thể tạo rules. Khi đọc cần biết **backend, family (`ip`/`ip6`/`inet`), hook, priority, chain policy, interface và counter**.

### 12.1. `accept` trong một chain chưa chắc packet đã thoát mọi lớp

Trong nftables, packet có thể đi qua nhiều **base chains trên cùng một hook với priorities khác nhau**. Một verdict `accept` trong một chain **không nhất thiết bỏ qua các base chains kế tiếp**; một drop ở tầng khác có thể vẫn xảy ra. Với iptables-nft/legacy và eBPF/tc/host firewall/cloud SG, đường kiểm tra còn phức tạp.

Để chẩn đoán, xác định **nơi cuối cùng packet được quan sát**, counter `accept/drop` tại hook cụ thể, và điểm egress. Không kết luận “firewall đã accept, vậy chắc chắn router đã gửi” chỉ từ một counter tăng.

### 12.2. Conntrack rule và việc state không được tạo

| Rule/thiết kế | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `ct state new accept` đúng scope | Cho packet khởi đầu flow đi qua | Không mở return path nếu reply route/state khác |
| `ct state established,related accept` | Cho traffic return/related hợp lệ | Cần state ở chính node/zone, không đảm bảo với asymmetric path |
| `ct state invalid drop` | Bỏ packet mà conntrack không nhận diện hợp lệ | Cần xem vì sao invalid tăng khi service fail |
| `notrack` tại raw hook | Chủ đích không tạo conntrack cho packet | Không được chờ `ESTABLISHED` state cho flow đó |
| NAT rule | Tạo/áp mapping NAT theo connection tracking | NAT **không thay** `FORWARD accept` hoặc route/neighbor |

**Nếu packet bị loại bởi RPF hoặc routing trước khi tới FORWARD**, counter drop ở FORWARD có thể không tăng. Cần xem source validation và path khác, không vội kết luận “rule FORWARD không chạy nên packet chưa đến máy”.

## 13. NAT và FORWARD: thứ tự diễn giải packet trước/sau dịch địa chỉ

Với một packet client đến VIP có DNAT:

~~~text
Client:   10.10.1.20:53001
VIP:      192.0.2.100:443
Backend:  10.60.2.30:8443

PREROUTING ingress: src=10.10.1.20:53001 dst=192.0.2.100:443
DNAT logic:          dst=10.60.2.30:8443
Routing/FORWARD:     lookup backend 10.60.2.30
Egress backend:      src=10.10.1.20:53001 dst=10.60.2.30:8443

Backend reply:       src=10.60.2.30:8443 dst=10.10.1.20:53001
Conntrack reverse NAT khi quay lại gateway:
Client nhìn thấy:    src=192.0.2.100:443 dst=10.10.1.20:53001
~~~

Đây là ví dụ **DNAT đơn giản không kèm SNAT**, giả định backend **trả lời qua chính gateway**. Nếu backend có default route khác, reply có thể bypass gateway, khiến client nhận packet **từ IP backend** thay VIP hoặc bị network policy drop. Giải pháp tùy thiết kế có thể là **sửa return routing hoặc SNAT có phạm vi**; không bật SNAT blanket khi chưa đánh giá audit/source IP và bảo mật.

### 13.1. NAT áp với connection, không nhất thiết đếm rule mỗi packet

Trong netfilter NAT stateful thông dụng, **packet đầu của connection** thiết lập mapping, rồi conntrack áp mapping cho các packet tiếp theo. Vì thế **counter trên NAT rule** có thể không tăng mỗi data packet tương ứng, trong khi connection vẫn truyền. Ngược lại, filter FORWARD counters có thể tăng trên nhiều packet; nếu flowtable offload, các packet sau có thể đi fast path với counter behavior khác.

Không kết luận “chỉ một packet được NAT” vì NAT rule counter tăng một lần nhưng capture WAN có hàng nghìn packets đã SNAT.

### 13.2. Trong log một packet có thể mang hai IP đích

Một tcpdump tại ingress trước DNAT thấy VIP `192.0.2.100`, trong khi nft FORWARD rule sau DNAT match backend `10.60.2.30`. Khi đối chiếu firewall rule với pcap, ghi **điểm hook và tuple trước/sau NAT**; nếu không sẽ dễ cho rằng firewall “match sai IP”.

## 14. Hai chiều TCP: đi được SYN chưa đủ

Một TCP connection đi qua gateway:

~~~mermaid
sequenceDiagram
    participant C as Client LAN 10.10.1.20
    participant G as Linux router/firewall
    participant S as Server 10.60.2.30
    C->>G: SYN: client:53001 → server:443
    Note over G: Route, RPF, conntrack NEW, FORWARD
    G->>S: SYN
    S-->>G: SYN/ACK: server:443 → client:53001
    Note over G: Reverse ingress, RPF, conntrack reply, FORWARD
    G-->>C: SYN/ACK
    C->>G: ACK
    G->>S: ACK
    Note over C,S: Phải kiểm tra packet thực/ACK/TLS ở hai đầu
~~~

### 14.1. Ma trận xác định điểm mất packet

| Client TX | Gateway LAN ingress | Gateway WAN egress | Server RX | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| Có SYN | Không thấy | Không thấy | Không thấy | Local routing, ARP/ND, client firewall, capture sai |
| Có SYN | Có SYN | Không thấy | Không thấy | RPF, forwarding flag, route, netfilter FORWARD, NAT, tc |
| Có SYN | Có SYN | Có SYN | Không thấy | Underlay/VPN/WAN, server ingress policy, MTU, capture |
| Có SYN | Có SYN | Có SYN | Có SYN | Kiểm SYN/ACK chiều về, listener/server policy |
| Có SYN/ACK ở server | Reply đến gateway | Gateway không egress LAN | Client không nhận | Reverse RPF, conntrack zone/state, return route, SNAT/DNAT, FORWARD |
| TCP established | Data lớn lặp lại | Một chặng không có data | HTTP/TLS treo | PMTUD/ICMP PTB, packet loss, queue, proxy/backend |

**“Không thấy packet” là quan sát có điều kiện.** Filter có thể sai sau NAT, capture drop xảy ra, packet được offload, đi interface khác, hoặc traceroute path khác. Cần **counter/log/drop reason** tại ranh giới để chứng minh bị loại.

## 15. Chẩn đoán `rp_filter` khi ingress có packet nhưng egress không có

Giả sử capture thấy:

~~~text
10:00:00.100 eth1 RX:
  IPv4 src=198.51.100.25 dst=10.60.2.30 tcp SYN 53124→443

10:00:00.101 gateway forwarding lookup đến 10.60.2.30:
  route qua eth2 (dựa config; chưa thấy trên wire)

10:00:00.102 eth2 TX capture:
  không thấy SYN tương ứng trong cửa sổ đo

10:00:00.103 ip route lookup ngược tới 198.51.100.25:
  default qua eth0, không phải ingress eth1

sysctl all.rp_filter=1; eth1.rp_filter=1
~~~

**Giả thuyết mạnh:** Strict IPv4 rp_filter có thể loại source vì route ngược tới `198.51.100.25` chọn `eth0`. Nhưng để chốt:

1. Xác định packet **thật** tới `eth1` (không phải một địa chỉ ảo trên overlay khác).
2. Đọc effective `rp_filter` theo `all` và `eth1`.
3. Đọc `ip rule`, các bảng route và **fwmark/src_valid_mark** để đánh giá lookup theo context thật.
4. Kiểm tra log `martian source` nếu được bật và đủ chính xác để ghép IP/time/interface.
5. So counters/drop trace ở kernel/hook và rule FORWARD để loại khả năng packet bị drop vì lý do khác.
6. Nếu cần thử một cấu hình khác, thực hiện trong **lab hoặc change được phê duyệt**, bảo đảm anti-spoof và return path trước khi nới RPF.

### 15.1. Martian logs đọc thế nào?

Một kernel log có thể có dạng:

~~~text
IPv4: martian source 198.51.100.25 from 198.51.100.25,
       on dev eth1
ll header: ...
~~~

Đây chỉ là output **minh họa**; message format, verbosity và điều kiện log khác theo kernel. “Martian source” là một dấu hiệu **có source validation/routing anomaly**; không mặc định mọi martian log là rp_filter strict, và **không có log không chứng minh packet không bị RPF drop** vì logging có thể tắt/rate-limited.

## 16. Đọc counters và logs mà không làm thay đổi hệ thống

Một gói lệnh quan sát trong incident, chạy chỉ trên **gateway/namespace thực**:

~~~bash
# 1) Link, route, policy và forwarding
date -u '+%Y-%m-%dT%H:%M:%S%z'
ip -br link
ip -4 route show
ip -4 rule show
sysctl net.ipv4.ip_forward

# 2) Reverse-path filtering: đúng ingress thực
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth1.src_valid_mark

# 3) Conntrack table/counters
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sudo conntrack -C
sudo conntrack -S

# 4) Netfilter rules và counters
sudo nft -a list ruleset

# 5) L4 sockets (chỉ có nghĩa với local sockets)
ss -tinp

# 6) Kernel logs gần thời điểm lỗi
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:05:00' --no-pager
~~~

Những lệnh `conntrack`, `nft`, `journalctl` có thể đòi quyền cao và chứa thông tin nhạy cảm (IP, service topology, marks, rule). Chỉ thu theo quyền và phạm vi incident. Đừng xuất full ruleset/conntrack table sang kênh công cộng.

### 16.1. Ghi counter theo delta

| Nguồn | Giá trị trước | Giá trị sau | Delta | Ý nghĩa hợp lệ |
| --- | ---: | ---: | ---: | --- |
| `nft` rule `drop` tại FORWARD | 2.000 | 2.005 | +5 | Có năm packet match rule trong cửa sổ, chưa biết đã cùng flow nếu filter rộng |
| `conntrack -S` `insert_failed` | 100 | 102 | +2 | Hai sự kiện insert failed theo thống kê kernel, không tự kết luận hai HTTP errors |
| `ip -s link` RX errors | 10 | 10 | 0 | Không thấy thay đổi counter tổng này; chưa loại mọi lỗi |
| `tcpdump` dropped by kernel | 0 | 120 | +120 | Capture có thể **thiếu packet**, suy luận sequence/absence bị hạn chế |

Các số đều **giả định minh họa**. Counter có thể reset khi restart/driver reload, chia theo CPU/namespace/queue hoặc khác ý nghĩa theo backend. Cần ghi **timestamp và phạm vi đếm**; không lấy counter hiện tại trừ counter cũ khi thiết bị đã khởi động lại.

## 17. Packet capture tại nhiều interface: ranh giới bằng chứng

~~~bash
# Giới hạn 150 packet, header đủ cơ bản, interface thực
# A: ingress client
sudo tcpdump -i eth1 -nn -tttt -vvv -s 192 -c 150 \
  'tcp and host 198.51.100.25 and port 443'

# B: egress backend; vì có thể DNAT, dùng IP backend tại hook này
sudo tcpdump -i eth2 -nn -tttt -vvv -s 192 -c 150 \
  'tcp and host 10.60.2.30 and port 443'

# C: ICMP errors không chỉ lọc host server (router trung gian có thể phát)
sudo tcpdump -i eth1 -nn -tttt -vvv -s 192 -c 100 \
  'icmp or icmp6'
~~~

Các IP/interface là ví dụ, và **câu lệnh A có thể không match** nếu flow ingress dùng VIP/backend khác hay NAT rewrite port. Hãy so trên đúng **4-tuple ở từng điểm**, dùng capture filter thích hợp. Một số hệ thống cần dùng `tcpdump -i any` để tìm interface trước, nhưng `any` có thể cho cooked header, không xác định physical egress, và có thể nhìn packet nhiều lần; **không** lấy `-i any` làm bằng chứng độc lập của wire traffic.

### 17.1. Capture checksum/offload và NAT

Ở TX host, GSO/TSO có thể làm `tcp.len` lớn hơn interface MTU; checksum TX chưa được NIC hoàn thiện có thể được Wireshark ghi `incorrect`. **Không suy checksum hỏng trên wire hoặc jumbo frame** chỉ từ capture host. Với NAT, source/destination IP/port thay đổi giữa các điểm. Capture ở tunnel có thể thấy **inner** packet, còn NIC vật lý thấy **outer** IP packet.

### 17.2. Khi cần trace sâu hơn

Trong môi trường đã được phê duyệt, admin có thể bật **nft trace**, kernel drop-monitoring hoặc công cụ eBPF tracing để xác định hook/rule/drop reason. Nhưng **bật tracing/debug logs là một thay đổi hành vi/chi phí vận hành**, có thể tạo volume rất lớn và lộ thông tin; bài này không yêu cầu thực hiện. Nếu chỉ có read-only access, lưu pcap, counters, route state và mô tả giới hạn của bằng chứng.

## 18. Sáu tình huống chẩn đoán

### Tình huống A — Multi-homed gateway strict RPF drop packet hợp lệ

**Triệu chứng:** Một nhánh khách hàng qua ISP-B gửi TCP SYN vào `eth1`, `eth2` không phát SYN tới backend, trong khi nhánh qua ISP-A vẫn tốt.

**Bằng chứng:** Effective `rp_filter=1` ở `eth1`; reverse route tới source khách qua `eth0`; có martian log/counter tương quan và không có drop rõ tại FORWARD.

**Kết luận tạm:** Strict RPF không phù hợp route bất đối xứng hiện tại; cần xác nhận packet identity và policy routing/mark. **Biện pháp:** thiết kế lại source routing/ingress policy hoặc điều chỉnh RPF có scope nếu được phê duyệt, giữ anti-spoof; không `rp_filter=0` toàn bộ mạng ngay.

### Tình huống B — FORWARD accept nhưng IPv4 forwarding đang tắt

**Triệu chứng:** Có `accept tcp dport 443` trong nft FORWARD, packet vào gateway nhưng không đến backend.

**Bằng chứng:** `net.ipv4.ip_forward=0` ở đúng network namespace/router, route hướng backend có tồn tại và ingress thấy SYN.

**Kết luận tạm:** Kernel không chuyển tiếp IPv4 theo thiết kế hiện tại; rule firewall không thay forwarding flag. **Bước tiếp:** xác minh vai trò host, network ownership và change review; không tự bật forwarding vì có thể trái phân vùng bảo mật.

### Tình huống C — Conntrack table đầy dưới burst kết nối

**Triệu chứng:** Các TCP SYN mới thất bại theo từng đợt, connection cũ vẫn phục vụ; số flow UDP/NAT tăng sau rollout.

**Bằng chứng:** `nf_conntrack_count` sát `nf_conntrack_max` trong giờ lỗi; kernel logs thông báo table full, `conntrack -S` có insert/drop events tăng đúng thời điểm; PCAP thấy packet new flow tới gateway rồi không được forward.

**Kết luận tạm:** Conntrack capacity pressure. **Bước tiếp:** đánh giá connection churn, UDP timeout, flow ownership, memory/hash bucket sizing và rules/conntrack zones; cân nhắc tuning có phê duyệt, không flush table hoặc tăng max vô hạn.

### Tình huống D — DNAT tới backend nhưng reply đi đường khác

**Triệu chứng:** SYN qua VIP được DNAT tới backend, backend phát SYN/ACK, client không nhận connection.

**Bằng chứng:** Gateway nhận/forward SYN; backend default route trỏ gateway khác; return packet bypass hộp giữ conntrack/NAT mapping và client nhận không đúng source VIP hoặc bị drop.

**Kết luận:** Return path của stateful NAT không đối xứng. **Bước tiếp:** định tuyến reply qua gateway đang giữ mapping hoặc thiết kế SNAT có scope/other architecture theo policy; không chỉ thêm `ESTABLISHED accept` ở một gateway không nhìn thấy reply.

### Tình huống E — Policy mark/rp_filter không đồng nhất với bảng route

**Triệu chứng:** Traffic đi qua tunnel có fwmark được route bảng riêng, nhưng một nhóm return packets bị báo martian; `ip route get` không mark cho thấy reverse path qua interface khác.

**Bằng chứng:** `ip rule` theo fwmark, `src_valid_mark` config không phù hợp hoặc mark chỉ được set sau điểm source validation; capture và debug counters củng cố một chiều.

**Kết luận tạm:** Mismatch giữa reverse-path lookup và policy marking, **không** tự đồng nghĩa need disable RPF. **Bước tiếp:** ghi mark tại hook phù hợp, bảng route và ingress, thử đối chứng trên lab; thay đổi mark/RPF phải đồng bộ thiết kế hai chiều.

### Tình huống F — UDP/QUIC reply timeout trong NAT

**Triệu chứng:** QUIC hoạt động ngay sau request, nhưng sau khoảng idle lại bị timeout cho một số client; TCP/HTTPS vẫn khỏe.

**Bằng chứng cần:** UDP conntrack tuples/zone trước–sau idle, timeout config, NAT mapping, client/server QUIC logs và return path; không thấy reply khớp mapping sau idle.

**Kết luận tạm:** NAT/conntrack idle timeout hoặc path/state churn đáng kiểm tra. **Không** mặc định do `rp_filter` hay “UDP không có connection”; QUIC dùng UDP nhưng có trạng thái/ACK/application khác TCP. **Bước tiếp:** tìm chính xác nơi packet bị loại, rồi cân nhắc keepalive/policy/timeout có phạm vi và phê duyệt.

## 19. Lab đọc dữ liệu giả định: xác định gói bị loại ở đâu

Giả sử Linux gateway có:

~~~text
Gateway ingress: eth1
Gateway backend egress: eth2
Gateway uplink khác: eth0
Client source: 198.51.100.25:53124
Backend:       10.60.2.30:443

sysctl net.ipv4.ip_forward = 1
sysctl net.ipv4.conf.all.rp_filter  = 1
sysctl net.ipv4.conf.eth1.rp_filter = 1
sysctl net.ipv4.conf.all.src_valid_mark  = 0
sysctl net.ipv4.conf.eth1.src_valid_mark = 0

Routing:
  to backend 10.60.2.30: via eth2
  best reverse route to 198.51.100.25: via eth0
  packet thật từ client đi vào eth1

Observation UTC:
  10:00:00.100 eth1 tcpdump: SYN inbound client→backend
  10:00:00.101 eth2 tcpdump: không thấy SYN
  10:00:00.102 kernel log: martian/source validation liên quan src client iif eth1
  10:00:00.103 FORWARD drop counter: không tăng trong 5s window
  10:00:00.104 conntrack -C: còn xa giới hạn max
~~~

**Bài tập có đáp án:**

**Câu 1.** Đây là packet local INPUT hay routed FORWARD theo topology?

*Đáp án:* Đích là backend `10.60.2.30` qua eth2, nên là **routed forwarding** nếu packet qua được source validation và route; không phải local socket trên gateway.

**Câu 2.** `ip_forward=1` có bảo đảm packet rời eth2 không?

*Đáp án:* Không. Nó chỉ cho phép cơ chế forwarding; source validation, routing policy, firewall, conntrack, tc và neighbor còn có thể drop.

**Câu 3.** Effective `rp_filter` của eth1 là bao nhiêu?

*Đáp án:* `max(all=1, eth1=1)=1`, tức **strict** trong mô hình IPv4 Linux thông dụng.

**Câu 4.** Vì sao strict RPF có thể drop?

*Đáp án:* Packet vào `eth1` nhưng **best reverse route tới source** đi `eth0`. Strict source validation yêu cầu interface ngược trùng ingress theo policy được mô tả.

**Câu 5.** Nếu `all.rp_filter=2` và `eth1.rp_filter=1`, mode hiệu lực là gì?

*Đáp án:* `max(2,1)=2`, tức **loose**, không phải strict. Không nói loose an toàn trong mọi mạng.

**Câu 6.** `FORWARD drop counter` không tăng thì có chứng minh firewall/netfilter không liên quan?

*Đáp án:* Không. Packet có thể bị loại **trước FORWARD**, ở base chain khác, XDP/tc, routing/RPF hoặc filter không khớp. Cần xác minh path/hook.

**Câu 7.** Có nên chạy `sysctl -w net.ipv4.conf.all.rp_filter=0` ngay?

*Đáp án:* Không. Đó là thay đổi source validation trên phạm vi rộng, có rủi ro spoofing. Cần xác nhận nguyên nhân, thiết kế return route và thay đổi có scope/phê duyệt.

**Câu 8.** Nếu `conntrack -C` thấp hơn max rất nhiều, có loại trừ mọi lỗi conntrack không?

*Đáp án:* Không. Vẫn có state mismatch, zone khác, INVALID, timeout, table pressure theo burst quá ngắn, notrack hoặc NAT rule sai. Chỉ làm giả thuyết table full kéo dài kém hợp lý hơn.

**Câu 9.** Nếu packet đi vào `eth1` nhưng `ip route get dest` qua `eth2`, vì sao vẫn cần xem route tới source?

*Đáp án:* Forward route đến **destination** và reverse route đến **source** là hai phép tra khác; strict RPF xét chiều ngược đến source để xác minh ingress.

**Câu 10.** Nếu client và backend chạy IPv6, kiểm tra `net.ipv4.conf.all.rp_filter` có đủ không?

*Đáp án:* Không. Đây là cơ chế **IPv4**. IPv6 cần route/forwarding/ND/firewall và source-validation design riêng, cùng ICMPv6 PTB cho PMTUD.

**Câu 11.** Conntrack có `ESTABLISHED` thì có chứng minh TCP 3-way handshake và HTTP response tốt không?

*Đáp án:* Không. Conntrack established phản ánh hai chiều theo tracking; phải kiểm tra TCP ACK, TLS, HTTP và socket logs để biết hoàn tất.

**Câu 12.** Vì sao NAT reply có thể không khớp khi backend trả qua gateway khác?

*Đáp án:* Gateway khác có thể không giữ **same conntrack/NAT mapping/zone**; source IP/port mong đợi của client không được reverse NAT hoặc packet bị policy drop. Cần return route hoặc kiến trúc state sync phù hợp.

**Câu 13.** `conntrack -L` không thấy UDP flow sau 60s idle là bằng chứng duy nhất QUIC lỗi do timeout?

*Đáp án:* Chưa. Cần xác nhận flow đã từng tracked, timeouts, zone/namespace, logging, NAT mapping, QUIC keepalive, packet return và thời điểm.

**Câu 14.** Nếu gateway capture ở `eth2` thấy TCP packet IP length 32 KiB dù MTU 1500, có thể kết luận route đang gửi jumbo?

*Đáp án:* Không. Có thể là GSO/TSO super-packet **trước NIC segmentation**; phải so capture post-segmentation/wire và offload features, không đổi MTU theo host capture.

**Câu 15.** Vì sao ICMPv6 PTB có thể bị chặn dù đã có rule TCP established/related?

*Đáp án:* Conntrack state không phù hợp/không có, ICMP quoted packet không match, return path qua firewall khác hoặc chain/policy riêng drop; cần kiểm tra ICMPv6 Type 2 Code 0, flow quoted và counters hai phía.

## 20. So sánh nguyên nhân cạnh tranh để không sửa sai lớp

| Triệu chứng | Có thể do RPF? | Có thể do conntrack/NAT? | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| SYN vào eth1, không ra eth2, reverse route qua eth0 | **Rất phù hợp strict RPF** | Có thể cùng tồn tại | Effective RPF, mark, martian, route, counters |
| SYN không tới gateway ingress | Chưa tới RPF ở gateway | Chưa tới conntrack ở gateway | Client route/L2, ACL trước gateway, đúng capture |
| SYN ra backend, SYN/ACK tới gateway nhưng không về client | Có thể reply RPF fail | **Rất phù hợp return state/NAT/path vấn đề** | Ingress reply, tuple, zone, reply route, FORWARD |
| NEW TCP fail theo burst, conntrack table near max | Không đặc trưng | **Table pressure** đáng nghi | Count/max, insert errors/drop log theo time |
| TCP socket ESTAB nhưng TLS verify fail | Không tự giải thích | Không tự giải thích | SAN/SNI/chain/trust store/clock |
| UDP/QUIC fail sau idle | Không đặc trưng | UDP state/timeout có thể | Conntrack tuple, timing, NAT rebinding, app logs |
| IPv6 global có nhưng không có default router/neighbor | IPv4 `rp_filter` không giải thích | Chưa đủ | RA/RS, NS/NA, IPv6 route, local firewall |
| Gói nhỏ OK, download lớn treo, có ICMP PTB bị chặn | Không cần RPF để giải thích | Có thể firewall policy không cho RELATED PTB | PMTU, ICMP type/code, sender receives? |
| `tcpdump` thấy length lớn hoặc checksum bad trên TX host | Không phải bằng chứng RPF | Không phải bằng chứng table | TSO/GSO/checksum offload, wire capture |
| FORWARD counter accept tăng, egress không thấy | Không loại trừ lớp khác | Có thể state/offload issue | Nhiều hooks, postrouting, routing, tc/NIC/neighbor |

## 21. Sơ đồ quyết định chẩn đoán Linux gateway

~~~mermaid
flowchart TD
    A["Ứng dụng không kết nối qua Linux gateway"] --> B["Chốt src/dst/port, IPv4/IPv6, path, NAT, netns, UTC"]
    B --> C["Capture ở ingress đúng interface"]
    C --> D{"Thấy packet gốc ở ingress?"}
    D -->|"Không"| E["Client route/L2/firewall upstream/capture filter"]
    D -->|"Có"| F{"Đích là local host hay transit?"}
    F -->|"Local"| G["INPUT hooks, local listener, socket, TLS/HTTP"]
    F -->|"Transit"| H["ip_forward/IPv6 forwarding, route, ip rule, RPF"]
    H --> I{"Kernel source/route hợp lệ?"}
    I -->|"Chưa rõ"| J["all+iface rp_filter, source reverse route, marks, martian logs"]
    I -->|"Có"| K["FORWARD hooks, conntrack zone/state, NAT mapping"]
    J --> K
    K --> L{"Egress packet xuất hiện?"}
    L -->|"Không"| M["Rule/drop counters, tc/XDP, neighbor, conntrack pressure"]
    L -->|"Có"| N["Capture server ingress và reply direction"]
    N --> O{"Reply về qua cùng gateway/zone?"}
    O -->|"Không"| P["Asymmetric route/NAT state/path issue"]
    O -->|"Có"| Q["TCP ACK, PMTUD, TLS/HTTP, app/proxy logs"]
    E --> R["Đối chứng/time window, cập nhật giả thuyết"]
    G --> R
    M --> R
    P --> R
    Q --> R
    R --> S["Chỉ đề xuất thay đổi có bằng chứng, scope, rollback"]
~~~

**Khi một nhánh chưa rõ, không tự nhảy sang bước đổi config.** Có thể cần thêm capture tại gateway egress và client/server, quan sát rule counters đúng thời gian hoặc xem route/mark/netns trước khi kết luận.

## 22. Runbook điều tra thực địa

1. **Chốt triệu chứng ứng dụng:** DNS resolution, SYN timeout, TCP reset, TLS verify, HTTP 502/504, QUIC idle, một chiều data hay hai chiều.
2. **Định danh flow thực:** IP/port nguồn và đích, IPv4/IPv6, VIP/backend, SNI/URL, NAT mapping, source pod/namespace/VRF.
3. **Xác định Linux đóng vai trò gì:** local receiver, router, NAT gateway, tunnel endpoint, bridge, proxy hay load balancer.
4. **Kiểm tra packet ingress:** đúng interface, packet length, TCP flags, timestamp, filter, offload/capture loss.
5. **Đọc routing và forwarding:** `ip route`, `ip rule`, reverse route tới source, interface MTU và `ip_forward`/IPv6 forwarding.
6. **Kiểm tra IPv4 RPF:** `conf/all` + `conf/ingress`, 0/1/2, `src_valid_mark`, fwmark, asymmetric/ECMP/VRF, martian logs nếu có.
7. **Đọc netfilter và conntrack:** hook/family/priority, FORWARD vs INPUT, `ct state`, conntrack original/reply tuples, zone, NAT, notrack.
8. **Kiểm tra capacity/state:** conntrack count/max, event/drop counters theo window, TCP/UDP timeouts và server/gateway CPU.
9. **So hai chiều:** capture server SYN, reply SYN/ACK, return path, reverse NAT và TCP ACK; nếu data lớn lỗi thì kiểm PMTUD/ICMP.
10. **Chỉ đề xuất thay đổi đúng lớp:** route policy, RPF scope, source validation, NAT, forwarding hoặc firewall theo evidence, có người phê duyệt và rollback.
11. **Nghiệm thu dương tính và âm tính:** flow được phép phải hoàn tất TCP/TLS/HTTP hoặc UDP app, flow không được phép vẫn bị chặn, spoofing policy còn hiệu lực.
12. **Giám sát tái phát:** flow new/established, conntrack pressure, martian/drop counters, TCP retrans/HTTP errors trong nhiều cửa sổ tải.

### 22.1. Phân biệt thử dương tính và âm tính

- **Positive test:** client thật được phép truy cập backend đúng IP/port/SNI, TCP handshake và TLS verify PASS, HTTP response nghiệp vụ hợp lệ; kiểm cả chiều dữ liệu lớn nếu cần.
- **Negative test:** nguồn/zone không được cấp quyền **vẫn** bị firewall từ chối; anti-spoof đúng theo thiết kế. Không tạo lưu lượng giả mạo IP trên production để kiểm thử nếu không có phê duyệt rõ.
- **Observability:** Sau sửa rule có thể so packet counters và conntrack state tương ứng, nhưng không kết luận chỉ từ “counter tăng” khi app còn lỗi.

## 23. Mẫu biên bản và báo cáo kỹ thuật

~~~text
Incident ID / thời gian UTC / clock uncertainty:
Triệu chứng: SYN timeout / reset / TLS / HTTP / UDP/QUIC:
Client host/pod/namespace, source IP:port, IP family:
VIP/IP đích/port, backend IP, SNI/Host, proxy/LB:
Linux node, interface ingress/egress, VRF/tunnel/bridge:
Ingress capture file/time/filter, packet trước NAT:
Egress capture file/time/filter, packet sau NAT:
IPv4/IPv6 routes và policy rules; reverse route tới source:
IPv4 forwarding / IPv6 forwarding theo đúng context:
all.rp_filter / ingress.rp_filter / effective mode:
src_valid_mark, fwmark/ct mark và hook nơi mark được đặt:
Martian/rp_filter/source validation logs và delta counters:
nft/iptables backend, table family, hook, priority, rule ID:
FORWARD/INPUT/OUTPUT match/drop counters với timestamps:
nf_conntrack_count/max; conntrack -S, timeouts:
Conntrack original/reply tuple, zone, NAT translation:
State NEW/ESTABLISHED/RELATED/INVALID/UNTRACKED và ý nghĩa:
Server thấy SYN? Reply SYN/ACK đi qua đâu? TCP ACK nhận chưa?:
ICMP Frag Needed/PTB, tunnel PMTU nếu data lớn treo:
NIC/queue/capture drops, TSO/GSO/GRO checksum offload:
Log TLS/HTTP/UDP app, request ID/trace ID:
Bằng chứng packet có/mất theo từng ranh giới:
Giả thuyết được ủng hộ, giả thuyết còn mở:
Đề xuất change: scope, security impact, người phê duyệt:
Rollback, validation positive + negative, hiệu năng:
Kết luận có mức độ chắc chắn, owner và follow-up:
~~~

### 23.1. Ví dụ báo cáo có giới hạn kết luận

> **Triệu chứng:** Một nhóm client từ ISP-B không kết nối được TCP/443 tới backend qua Linux gateway; client từ ISP-A hoạt động. SYN từ ISP-B được thấy trên `eth1`, nhưng không có SYN tương ứng ở `eth2` trong cửa sổ capture. `ip_forward=1`, conntrack usage chưa chạm ngưỡng.
>
> **Bằng chứng:** IPv4 `rp_filter` hiệu lực là strict trên `eth1` (`all=1, eth1=1`). Route ngược tới source client trong ngữ cảnh hiện tại ưu tiên `eth0`, không phải `eth1`. Kernel martian log có địa chỉ/source/interface và timestamp tương quan; FORWARD drop counter không tăng khi flow lỗi. Cần xác nhận mark/policy routing áp thực tế trước khi chốt.
>
> **Kết luận tạm:** **Reverse path validation do strict rp_filter trên ingress bất đối xứng là giả thuyết mạnh nhất**. Không có bằng chứng rằng thiếu rule TCP/443 là nguyên nhân. Không đề xuất mở all FORWARD hoặc tắt RPF toàn host.
>
> **Phương án kiểm soát:** Rà thiết kế multi-uplink, route policy/fwmark, chống giả mạo và khả năng trả lưu lượng đúng gateway; đề xuất chỉnh source validation/route theo scope sau phê duyệt, kiểm nghiệm cả traffic hợp lệ và nguồn không được phép, đo lại TCP/TLS/HTTP từ đúng client.

## 24. Ghi nhớ

**Linux forwarding, conntrack, NAT và IPv4 rp_filter giải quyết các bài toán khác nhau.** `ip_forward=1` là điều kiện cho chuyển tiếp IPv4 nhưng không có nghĩa packet sẽ đi qua mọi firewall hoặc tới đích. Conntrack theo dõi **original/reply flow** và hỗ trợ NAT/stateful filtering; `ct ESTABLISHED` không phải TCP socket ESTABLISHED hay bằng chứng HTTP thành công. `rp_filter` xác minh **source IPv4 theo route ngược**, nên nghiêm ngặt/loose cần được đánh giá dựa trên **ingress, all+interface, policy routing, fwmark và bất đối xứng đường đi**. IPv6 có cơ chế route/forwarding/ND/PMTUD riêng, không suy từ sysctl RPF IPv4.

Trình tự cần nhớ: **xác định flow/namespace/interface → capture ingress → kiểm route tới đích và reverse route tới nguồn → đọc forwarding flags và effective rp_filter → đọc conntrack original/reply tuples, zone, state, NAT và counters → rà các hooks INPUT/FORWARD/POSTROUTING → capture egress và reply path → phân biệt TCP/TLS/HTTP hoặc UDP/QUIC lỗi khác → chỉ sửa đúng điểm có bằng chứng và nghiệm thu cả positive/negative traffic**. Đó là cách giải thích một gói tin “biến mất” theo dữ kiện, không phải bằng cách bật hoặc tắt ngẫu nhiên các bảo vệ của Linux.
