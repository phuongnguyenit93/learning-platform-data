# Kiểm tra NAT, firewall và đường trả về qua tunnel

Một máy ứng dụng ở văn phòng `10.10.1.25` gọi API trong cloud `10.20.2.80:443` và nhận `Connection timed out`. Dashboard VPN hiển thị **IKE/Child SA established**, một bên đã quảng bá route BGP, DNS trả đúng IP, thậm chí có vài packet đi vào tunnel. Người trực ca định khởi động lại VPN hoặc mở firewall cả hai chiều. Những tín hiệu đó **chưa chứng minh phản hồi TCP có thể quay lại đúng client**: một thiết bị NAT có thể đổi source, firewall chỉ cho chiều đi, đích cloud có thể route reply qua Internet/transit khác, hoặc IPsec traffic selectors không bao gồm địa chỉ **sau dịch NAT**.

Bài học thuộc chương **VPN và kết nối lai** (*hybrid connectivity*) của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán mạng bằng **địa chỉ, route, TCP/UDP, IPsec, firewall state, packet capture và log**, chỉ ra packet mất ở chặng đầu tiên nào thay vì sửa cấu hình theo phỏng đoán. Điểm cốt lõi là đối chiếu **NAT + firewall + đường phản hồi** như **một giao dịch hai chiều**, không coi «tunnel xanh» là chứng nhận kết nối ứng dụng khỏe.

> **Quy ước an toàn:** Mọi IP bên dưới đều là dữ liệu lab: máy A tại văn phòng `10.10.1.25`, máy B tại cloud `10.20.2.80`, gateway VPN A/B có public IP ví dụ `198.51.100.10` và `203.0.113.20`, interface tunnel `vti0`/`vpn0`, prefix SNAT `172.30.10.0/24`. Hai địa chỉ public thuộc dải **TEST-NET** dành cho tài liệu, không phải endpoint thật. Chỉ thử trên hệ thống và source/destination được ủy quyền; không tắt firewall, không xóa SA, không flush conntrack, không sửa NAT, BGP hoặc route production như một phép thử tự phát. Logs và cấu hình IPsec có thể chứa khóa/chứng chỉ, định danh nội bộ hoặc metadata nhạy cảm: chỉ lấy trường cần thiết và không chia sẻ bí mật.

## 1. Mục tiêu học tập và nguyên tắc «hai chiều, bốn góc quan sát»

Sau bài này, bạn có thể:

1. Vẽ đường **client → VPN gateway nguồn → đường tunnel → gateway đích → server** cùng đường phản hồi, xác định **điểm dịch NAT** và **thiết bị giữ state**.
2. Tách **inner packet/5-tuple** của ứng dụng với **outer packet** dùng để vận chuyển VPN, phân biệt IKE/ESP/NAT-T và kết nối TCP thật.
3. Đọc đường đi **trước/sau SNAT, DNAT** và chiều dịch ngược trong một phiên; kiểm khả năng route **địa chỉ nguồn được server nhìn thấy** quay lại đúng thiết bị NAT.
4. Phân biệt **stateful firewall** (established/related theo semantics thực) và **stateless ACL/NACL**, cả hai chiều trên ingress/egress và vùng tin cậy khác nhau.
5. Đọc **route table, policy routing, route precedence, BGP prefixes, IPsec selectors/Child SAs**, không kết luận chỉ từ chữ `UP` hoặc `BGP Established`.
6. Kiểm trường hợp **traffic selectors, local/remote CIDR overlap, bất đối xứng, HA failover, session loss** và path MTU/fragmentation của tunnel.
7. Đặt phép đo **TCP SYN/SYN-ACK, UDP datagrams, ICMP, counters/flow logs** trước và sau tunnel, ghép NAT tuples hai chiều.
8. Lập báo cáo sự cố có **fact, hypothesis, counter-evidence, test đã được phép, giới hạn quan sát và rollback**.

**Bốn góc quan sát** tối thiểu cho một luồng là: **client source**, **gateway phía nguồn**, **gateway phía đích**, **server destination**. Nếu có NAT/firewall/proxy tách rời, thêm điểm đo tương ứng. Luôn ghi **timestamp/timezone, source IP:port, destination IP:port, transport, giao diện/zone và thiết bị**.

~~~mermaid
flowchart LR
    A["Client A\n10.10.1.25:52000"] --> F1["Firewall/NAT A\nSNAT nếu có"]
    F1 --> T1["VPN gateway A\nEncrypt / tunnel"]
    T1 --> WAN["Internet / private underlay\nouter tunnel packet"]
    WAN --> T2["VPN gateway B\nDecrypt / tunnel"]
    T2 --> F2["Firewall/NAT B\npolicy / DNAT nếu có"]
    F2 --> B["Server B\n10.20.2.80:443"]
    B -. "SYN-ACK / response: phải quay lại qua state/route thích hợp" .-> F2
    F2 -.-> T2
    T2 -.-> T1
    T1 -.-> F1
    F1 -.-> A
~~~

Sơ đồ chỉ là **mô hình logic**: NAT có thể nằm ngay trên gateway, ở trước/sau mã hóa theo pipeline của sản phẩm, ở cloud appliance, hoặc không tồn tại; path về có thể đổi gateway khi HA/BGP chuyển tuyến. **Phải xác minh thứ tự xử lý trên thiết bị cụ thể**, không coi «NAT luôn trước IPsec» là quy tắc chung mọi vendor.

### Câu hỏi dẫn đường

- **A thật sự gửi gì và B thấy gì?** A có thể gửi `10.10.1.25:52000 → 10.20.2.80:443`, nhưng B thấy nguồn `172.30.10.25:61000` sau SNAT.
- **Route chiều về chọn destination nào?** B cần trả tới **source đã quan sát ở packet nhận**, không nhất thiết biết A gốc.
- **Policy cho phép trên những tuple nào?** Inbound zone VPN và backend port `443`, phản hồi tới ephemeral port, rule stateful và anti-spoof.
- **Tunnel có vận chuyển luồng cụ thể đó không?** SA established không chứng minh local/remote selectors, routes và firewall đúng cho tuple đang điều tra.

## 2. Phân biệt control plane VPN và data plane ứng dụng

Trong IPsec site-to-site thông dụng, các bước từ thiết lập tunnel tới phục vụ HTTP không đồng nhất:

| Lớp | Tín hiệu thường thấy | Nó chứng minh | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **IKE** | IKE SA established, peers authenticated | Thương lượng/nhận dạng peer và kênh điều khiển đã đạt theo thông tin đang xem | Child SA mang đúng prefix và data packets đi được |
| **IPsec/Child SA** | Child SA installed, SPI/algorithms | Security association có thể bảo vệ một tập traffic phù hợp | Route/selector và counters của luồng thật đã đúng |
| **BGP** | Neighbor `Established` | Phiên BGP transport/adjacency hoạt động | Prefix mong đợi được quảng bá, nhận, chấp nhận **và cài vào FIB** |
| **Routing/FIB** | Route toward tunnel/VTI/next hop | Có next hop dự kiến cho một destination | Firewall cho phép, crypto selectors khớp, reply đi ngược |
| **NAT/Firewall state** | Match NAT rule, session entry, ACCEPT counter | Một packet/flow thỏa rule và có thể tạo translation/state | Client nhận reply hoặc ứng dụng xử lý thành công |
| **Transport** | TCP SYN/SYN-ACK/ACK | Một TCP handshake có thể thành công tại điểm quan sát | TLS/HTTP và mọi request dài hạn đều khỏe |
| **Application** | TLS handshake, HTTP 200/gRPC OK | Một giao dịch nhất định thành công | Mọi IP family/client/port/size/node khác cũng thành công |

**Một tunnel có thể UP nhưng data plane DOWN** cho prefix hoặc ứng dụng cụ thể. Các trường hợp phổ biến: route trả về chọn đường khác, policy chọn sai traffic selectors, SNAT nguồn sang prefix chưa được phép, receiver không listen, hoặc firewall không có state sau failover.

### Ví dụ một luồng TCP không NAT

~~~text
Client A (office)                        Server B (cloud)
10.10.1.25:52000  -- SYN -------------> 10.20.2.80:443
10.10.1.25:52000  <- SYN-ACK ---------- 10.20.2.80:443
10.10.1.25:52000  -- ACK -------------> 10.20.2.80:443
                                   rồi mới TLS/HTTP
~~~

Gói **inner** giữ 5-tuple như trên nếu không bị NAT. Trên underlay, **outer ESP hoặc UDP/4500** dùng địa chỉ **VPN peer gateways** (ví dụ `198.51.100.10 → 203.0.113.20`), **không** phải trực tiếp `10.10.1.25 → 10.20.2.80` ở outer IP header. Một capture chỉ thấy UDP/4500 giữa peers **không xác nhận backend TCP/443 đã đi qua**, vì còn keepalives và nhiều flows.

## 3. Bốn bảng cần khớp: route, crypto policy, NAT và firewall

Đối với một request VPN, phải đối chiếu theo cùng **source, destination, port, protocol, chiều và timestamp**:

| Bảng/quy tắc | Câu hỏi cụ thể | Bẫy thường gặp |
| --- | --- | --- |
| **Route/FIB/PBR** | Đích `10.20.2.80` được gửi qua tunnel nào? Reply tới source sau NAT đi qua đâu? | Default route Internet thắng một route VPN **chưa được cài**, hoặc more-specific route về khác |
| **IPsec traffic selectors** | Sau các bước NAT của **nền tảng này**, địa chỉ có thuộc local/remote selector của Child SA không? | Peer/IKE UP nhưng traffic nằm ngoài protected prefixes |
| **NAT** | Rule nào match trước, đổi source/destination/port thành gì? Mapping cho reply được duy trì ở đâu? | SNAT trước crypto làm nguồn ngoài selector; DNAT tới backend nhưng reply bypass gateway NAT |
| **Stateful firewall/ACL** | Inbound/outbound từ zone nào sang zone nào, tuple trước hay sau NAT, policy/state hợp lệ? | ACL chiều đi allow nhưng reply ephemeral deny, hoặc failover mất session state |

### Longest-prefix match và policy routing

Với routing thông thường, **prefix cụ thể hơn** được ưu tiên so với default route, nhưng route selection còn chịu **policy routing table, VRF, routing metrics, rule priority, route distribution, BGP preferences và thiết bị SDN**. Không kết luận «có route `10.20.0.0/16` là chắc đi tunnel» nếu một prefix `10.20.2.0/24` qua firewall khác tồn tại hoặc một PBR rule override theo source.

~~~text
Ví dụ trên on-prem router:
Destination       Next hop
10.20.0.0/16      vpn0
10.20.2.0/24      transit-other
0.0.0.0/0         ISP-WAN

Đích B = 10.20.2.80
→ Tuyến /24 phù hợp hơn /16, không dùng vpn0 trong giả định này.
~~~

**Phải xem effective forwarding path**, không chỉ cấu hình mong đợi. Với cloud, route table của subnet/NIC/attachment, route propagation từ BGP, blackhole state và security appliances có thể thay đổi kết quả. Kiểm cả **địa chỉ nguồn của gói** nếu policy routing dựa trên source/mark/VRF.

## 4. Một luồng hai chiều và NAT đổi những địa chỉ nào?

Giả sử A mở TCP connection:

~~~text
Trước SNAT tại gateway A:
  TCP 10.10.1.25:52000 → 10.20.2.80:443

Sau SNAT tại gateway A:
  TCP 172.30.10.25:61000 → 10.20.2.80:443

Server B nhìn thấy:
  TCP src 172.30.10.25:61000, dst 10.20.2.80:443

Server B trả lời:
  TCP 10.20.2.80:443 → 172.30.10.25:61000

Gateway A (có cùng NAT mapping/session) dịch ngược:
  TCP 10.20.2.80:443 → 10.10.1.25:52000
~~~

**Hệ quả:** Khi có SNAT, route chiều về ở cloud/server phải hướng tới **`172.30.10.25` hoặc prefix đã dịch**, không chỉ `10.10.1.0/24`. Thiết bị NAT phải nằm trên return path, còn giữ **session mapping** và firewall state phù hợp. Nếu reply đi một VPN tunnel khác không qua stateful NAT node, client có thể timeout dù server đã phát SYN-ACK.

**Port SNAT không nhất thiết đổi.** Ví dụ minh họa dùng `52000 → 61000` để làm rõ PAT, nhưng nhiều thiết bị có thể giữ source port khi không có conflict; ghi tuple **thực** từ conntrack/logs thay vì giả định luôn đổi port.

| Giai đoạn | Source IP:port | Destination IP:port | Điều cần kiểm |
| --- | --- | --- | --- |
| Client gửi | `10.10.1.25:52000` | `10.20.2.80:443` | Socket, route/source selection |
| Sau SNAT | `172.30.10.25:61000` | `10.20.2.80:443` | NAT rule, translation/state, selector tương ứng |
| Server nhận | `172.30.10.25:61000` | `10.20.2.80:443` | Bất kỳ firewall backend nào cho translated source? |
| Server reply | `10.20.2.80:443` | `172.30.10.25:61000` | Route/cloud prefix → VPN đúng |
| Sau reverse NAT | `10.20.2.80:443` | `10.10.1.25:52000` | Mapping còn sống, return qua đúng thiết bị |

### NAT bên trong và NAT bên ngoài tunnel

- **Inside/inner SNAT hoặc DNAT:** thay địa chỉ/cổng của **gói ứng dụng** trước/sau xử lý VPN; ảnh hưởng protected prefixes, routing backend, firewall và TLS hostname khi dùng địa chỉ ảo.
- **Outer/peer NAT:** thay public endpoint của chính VPN gateway, có thể dẫn đến **IPsec NAT Traversal (NAT-T)** sử dụng UDP/4500; **không đồng nghĩa** inner source IP của ứng dụng bị NAT.
- **NAT ở load balancer/proxy:** một TCP connection phía ngoài và một connection khác phía backend; hai 5-tuples không nối bằng cách so cổng máy móc.

Không được mặc định một thiết bị **luôn SNAT trước khi xét selectors**: thứ tự route lookup, DNAT/SNAT, crypto policy, zone firewall và xfrm khác nhau theo Linux/vendor/platform. Cần xem **pipeline và điểm capture trước/sau** ở hệ thống được giao.

## 5. SNAT, DNAT, no-NAT và chiều dịch ngược trong VPN

Các thuật ngữ SNAT/DNAT mô tả **trường nào thay đổi**, không tự cho biết thiết bị đang nằm ở phía on-prem, cloud hay dưới tunnel. Cần đọc **matching rule** và **translated tuple**.

### 5.1. Không NAT khi hai mạng có CIDR không trùng

~~~text
Office CIDR: 10.10.0.0/16
Cloud CIDR:  10.20.0.0/16

Client 10.10.1.25 → Server 10.20.2.80
  Tunnel bảo vệ traffic giữa đúng hai prefix
  Server nhìn thấy source 10.10.1.25
  Cloud return route cho 10.10.0.0/16 → VPN gateway
~~~

Đây thường là mô hình dễ quan sát nhất vì server và logs thấy địa chỉ client thật. Tuy nhiên việc không SNAT chỉ hợp lý nếu **hai phía có route cho các prefix và policy cho source nguyên gốc**, không bị CIDR overlap hoặc yêu cầu translation khác. **Một firewall NAT exemption/no-NAT rule** có thể cần để tránh một NAT Internet mặc định match nhầm traffic VPN; cách đặt rule theo sản phẩm.

**Ví dụ sai phổ biến:** Router có masquerade `10.10.0.0/16 → WAN public` áp cho mọi traffic được route ra interface ngoài; VPN traffic đáng lẽ đi tunnel cũng bị đổi source sang một địa chỉ không thuộc crypto policy. Kết quả là **IKE vẫn UP** nhưng TCP ứng dụng không match selectors hoặc reply không có route phù hợp.

### 5.2. Source NAT để giải quyết CIDR overlap hoặc chính sách

Giả sử hai công ty đều dùng **`10.10.0.0/16`**, khiến destination/source không thể phân biệt bằng route bình thường. Một thiết kế được phê duyệt có thể **dịch một phía sang prefix ảo không trùng**, chẳng hạn:

~~~text
On-prem A thật:        10.10.1.25
Virtual source A:      172.30.10.25
Cloud B:               10.20.2.80

Cloud policy/route tới nguồn ảo:
  172.30.10.0/24 → VPN

Cloud backend nhận source:
  172.30.10.25 (không phải 10.10.1.25)
~~~

**Chú ý:** Nếu cả hai đầu thật sự dùng cùng `10.10.0.0/16`, ví dụ cloud target `10.20.2.80` có thể là **địa chỉ ảo sau DNAT** của một server thực `10.10.2.80`. Lúc đó cần **dịch cả source và destination** hoặc thiết kế định tuyến/VRF riêng để giải bài toán chồng CIDR. Chỉ đổi SNAT một chiều không giải được mọi kịch bản overlap. Mỗi prefix ảo phải được IPAM quản lý, quảng bá và có route hồi đáp đúng.

### 5.3. Destination NAT tới backend private

~~~text
Client A gọi virtual destination:
  10.10.1.25:52000 → 172.31.20.80:443

Gateway cloud DNAT sang backend:
  10.10.1.25:52000 → 10.20.2.80:8443

Server B trả:
  10.20.2.80:8443 → 10.10.1.25:52000

Gateway cloud phải khôi phục phiên (reverse DNAT):
  Source 172.31.20.80:443 → Client A:52000
~~~

Ở mô hình này backend không được đơn giản trả qua **đường khác bỏ qua DNAT gateway** nếu client kỳ vọng response đến từ `172.31.20.80:443`. Firewall state/NAT translation thường gắn với thiết bị và flow; asymmetric return có thể khiến client từ chối tuple không khớp hoặc packet bị security appliance drop. Cũng phải xác minh **TLS SNI/hostname certificate** nếu dùng tên DNS ánh xạ tới virtual destination.

### 5.4. Static one-to-one NAT khác PAT pool

| Kiểu | Sự thay đổi | Hệ quả vận hành |
| --- | --- | --- |
| **No-NAT / exemption** | Giữ source/destination của inner packet | Cần route hai chiều cho CIDRs gốc |
| **Static SNAT 1:1** | `10.10.1.25 ↔ 172.30.10.25` theo thiết kế | Server thấy nguồn ảo cố định, cần route lại prefix ảo |
| **PAT/dynamic SNAT** | Nhiều clients dùng một/nhiều IP ảo với ports khác nhau | NAT state và port capacity/timeout là yếu tố quan trọng |
| **DNAT** | Virtual destination → real backend | Return phải khôi phục source ảo và đúng session path |
| **Twice NAT** | Có thể đổi cả source và destination | Phải ghép bốn phía: trước/sau NAT ở hai hướng |
| **Outer IPsec NAT-T** | Public VPN peer mapping qua UDP/4500 | Khác hoàn toàn ứng dụng inner SNAT/DNAT |

Không gọi `0.0.0.0/0` masquerade mặc định là cách giải được cho VPN: nó có thể che nguồn client, vi phạm audit, gây overlap, và khiến **TCP hoạt động tạm trong khi identity/authentication theo IP bị sai**.

## 6. Route hai chiều và vì sao phản hồi không quay về

Một kết nối TCP thành công cần cả **đường đi** và **đường trả về**:

~~~text
Chiều đi:
  A 10.10.1.25 → route VPN A → tunnel A/B → route cloud → B 10.20.2.80

Chiều về không NAT:
  B 10.20.2.80 → route 10.10.1.0/24 qua VPN B → tunnel → A

Chiều về có SNAT A:
  B 10.20.2.80 → route 172.30.10.0/24 qua VPN B
    → gateway A có NAT mapping → A 10.10.1.25
~~~

**Nếu B thấy source `172.30.10.25`, việc cloud chỉ có route `10.10.0.0/16 → VPN` không đủ.** Khi đó cloud có thể chọn default Internet/NAT/another VPN cho reply, hoặc drop vì anti-spoof/policy. Đọc route tới **địa chỉ source sau NAT** trong ngữ cảnh **node/NIC/route table thực sự xử lý reply**.

### 6.1. Một tuyến đúng có thể bị tuyến cụ thể hơn thay thế

~~~text
Cloud route table (giả định):
  10.10.0.0/16     → VPN Gateway A
  10.10.1.0/24     → Firewall Appliance C
  0.0.0.0/0        → Cloud Internet Egress

Reply destination = 10.10.1.25
→ Chọn 10.10.1.0/24 theo longest-prefix match.
~~~

Nếu appliance C chưa biết session inbound hoặc không có onward route, reply có thể bị drop. Tương tự policy-based routes (PBR), VRF hoặc source-based rules có thể chuyển đường khác. **Không xóa một route cụ thể hơn để «test nhanh»** trên production, vì nó có thể là thiết kế bảo mật hay mạng khác.

### 6.2. BGP Established không đảm bảo prefix đúng

Một BGP session giữa các VPN gateways có thể ở `Established` trong khi:

- Prefix `10.10.0.0/16` **không được advertised** do outbound filter.
- Cloud nhận prefix nhưng **không import/propagate** vào route table của subnet chứa backend.
- Route bị ưu tiên thấp hoặc **một route tĩnh cụ thể hơn** chọn đường khác.
- Sau NAT, prefix cần thiết thực ra là **`172.30.10.0/24`** nhưng chỉ advertise prefix gốc.
- ECMP/multipath đẩy return sang VPN tunnel/gateway khác không giữ NAT/conntrack state.
- BGP route có nhưng underlay IPsec selectors/data plane lại không bao gồm subnet đích.

Để chẩn đoán, cần đọc **advertised routes, received routes, accepted routes và effective FIB/forwarding table** — từng bước khác nhau. Không chỉ chụp màn hình trạng thái `BGP Established`.

### 6.3. Bất đối xứng và stateful firewall

~~~text
Forward: Client A → Firewall F1 → Tunnel T1 → Server B
Return:  Server B → Tunnel T2 → Firewall F2 → Client A

Nếu F2 không có state tương ứng với SYN đã đi qua F1,
F2 có thể drop SYN-ACK như unsolicited traffic.
~~~

Bất đối xứng **không luôn sai** với mọi thiết bị/mạng (một số dataplane/ACL stateless hỗ trợ), nhưng **rất quan trọng khi có NAT, stateful firewall, anti-spoof, session-based inspection và IPsec per-tunnel state**. Kiểm session synchronization ở HA pairs và flow ownership trước khi gọi return route hỏng.

## 7. Firewall: inbound allow không tự bảo đảm reply được phép

Firewall có thể áp theo **zone, interface, source/destination, translated address, port/protocol, state, user identity, application ID hoặc cloud security policy**. Một dòng rule allow port 443 chưa đủ nếu không biết packet tới **interface/zone nào và trên tuple trước hay sau NAT**.

### 7.1. Stateful vs stateless theo đường VPN

| Loại điều khiển | Hành vi thông dụng | Phải kiểm |
| --- | --- | --- |
| **Stateful firewall** | Theo dõi phiên TCP/UDP/ICMP; reply của phiên được phép có thể đi qua theo state | SYN đi đúng thiết bị chưa, state tồn tại, NAT mapping, timeout, HA sync |
| **Stateless ACL / cloud NACL** | Quy tắc inbound/outbound được xét độc lập | Allow cả packet request và reply ephemeral ports đúng chiều |
| **IPsec traffic selectors/policy** | Traffic nào đủ điều kiện được bảo vệ/bắt vào SA | Có tính địa chỉ **sau NAT** theo thứ tự platform không |
| **Host firewall** | Rule trên endpoint hoặc container/namespace | OS INPUT/OUTPUT và listen/response path |
| **Network ACL/cloud SG/NSG** | Có semantics riêng theo provider/tài nguyên | Chốt chính xác ENI/subnet/NIC/route zone và stateful behavior |
| **Application/proxy policy** | TLS/HTTP auth/WAF/gateway/mTLS | TCP đã establish chưa, ai sinh HTTP/TLS error |

### 7.2. Vì sao cổng ephemeral ở chiều về quan trọng?

~~~text
No-NAT TCP flow:
  Request: 10.10.1.25:52000 → 10.20.2.80:443
  Reply:   10.20.2.80:443   → 10.10.1.25:52000

Đối với stateless ACL:
  Chiều đi:    destination TCP/443 phải hợp lệ.
  Chiều về:    destination TCP/52000 phải hợp lệ.
~~~

Đừng nhầm `source port=443` của reply với **destination port** cần match ở inbound ACL phía client. Với stateful device có phiên TCP hợp lệ, response có thể được cho phép bởi state **không cần một allow rule mới cho mọi ephemeral port**; nhưng điều này phụ thuộc vendor/zone/flow tracking, đặc biệt nếu reply đi qua **thiết bị khác**. Những giao thức UDP không có TCP handshake cũng có thể được theo dõi bằng timeout/pseudo-state, không đồng nhất semantics TCP.

### 7.3. Thứ tự NAT, firewall và crypto khác nhau theo sản phẩm

Một vài platform xét firewall policy trên **original destination/source**, platform khác hiển thị **translated tuple**, hoặc cùng sản phẩm có bước pre-/post-NAT. Do đó, trước khi quy vì sao rule không match:

1. Xem tài liệu pipeline của **đúng vendor/version/mode**.
2. Đọc packet capture ở **ingress, egress, VTI/tunnel** và NAT translations.
3. So match counters/hit logs của **đúng rule**; đừng chỉ xem cấu hình rule có tồn tại.
4. Xác định flow bị drop ở **thời điểm nào**, zone nào, original hay translated tuple.
5. Ghi ngoại lệ anti-spoofing, reverse path filtering (rp_filter), invalid state và asymmetric return.

### 7.4. Chỉ mở port của ứng dụng là chưa đủ cho IPsec

Thiết lập IPsec ở underlay có thể cần **IKE UDP/500**, **NAT-T UDP/4500** hoặc **ESP (IP protocol 50)** tùy NAT/implementation; một số giải pháp dùng transport khác. Đây là **traffic giữa VPN peers**, không phải traffic TCP/443 của backend. Firewall có thể cho IKE nhưng chặn ESP/UDP4500 data path. Ngược lại, IKE/SA UP và outer packets có thể ổn mà inner TCP/443 vẫn bị firewall trong mạng đích chặn.

Không mở tự động `UDP/500, UDP/4500, ESP` ra mọi Internet source; chỉ cho **đúng peer CIDR và tính năng cần thiết** theo kiến trúc. **AH (IP protocol 51)** và nhiều biến thể IPsec có hạn chế NAT khác; không giả định luôn cần/được dùng. Với WireGuard/OpenVPN/SD-WAN, ports, handshake và encapsulation khác — xác minh đúng công nghệ thay vì áp công thức IPsec.

## 8. Route-based và policy-based IPsec: selectors không phải route

Hai VPN site-to-site cùng mang IPsec có thể có mô hình forwarding rất khác:

| Mô hình | Cách chọn traffic thông dụng | Triệu chứng/bằng chứng cần kiểm |
| --- | --- | --- |
| **Policy-based IPsec** | Định nghĩa local/remote protected subnets hoặc traffic selectors, traffic match policy được mã hóa | Selectors có bao phủ đúng prefix **sau NAT** không? SA chọn đúng protocol/port? |
| **Route-based IPsec / VTI** | Route/FIB hướng inner packets vào virtual tunnel interface, IPsec bảo vệ theo config SA/VTI | Route/interface/VRF đúng không, VTI up và counters có tăng? Selector có thể rộng như `0.0.0.0/0` nhưng không có nghĩa định tuyến mọi traffic qua tunnel |
| **Cloud managed VPN attachment** | Route propagation/static routes + cloud SDN/attachment + IPsec peers | Accepted BGP routes, subnet route association, tunnel/attachment state, cloud firewall |

Một route-based tunnel có traffic selector rộng **không hủy bỏ** nhu cầu route, firewall/NAT và traffic policy. Một policy-based tunnel có selectors đúng **không tự bảo đảm** server trả về theo cùng tunnel; route và platform integration vẫn có vai trò.

### 8.1. Selector trước và sau NAT phải được kiểm theo thiết bị

Ví dụ:

~~~text
Ý định:
  Original office source:  10.10.1.25
  SNAT office source:      172.30.10.25
  Cloud destination:       10.20.2.80

Traffic selector ở Child SA giả định:
  Local  10.10.0.0/16
  Remote 10.20.0.0/16

Nếu IPsec matching dùng translated source 172.30.10.25,
  172.30.10.25 ∉ 10.10.0.0/16
  → flow có thể không được bảo vệ theo Child SA đó.
~~~

Không tự sửa selectors thành `0.0.0.0/0` để «cho tất cả»: có thể đưa traffic ngoài ý muốn vào tunnel hoặc xung đột VPN khác. Đối chiếu local/remote protected networks **trên cả hai peers**, cùng NAT order, crypto ACL, selectors negotiated và SA counters.

### 8.2. Nhiều Child SAs hoặc selectors chồng lắp

Một peer có thể thiết lập nhiều Child SAs cho các CIDRs/protocols khác nhau. Nếu BGP route thay đổi nhưng SA selectors vẫn chỉ cho mạng cũ, một số đích hoạt động và số khác bị drop dù `IKE SA established` vẫn còn. Khi có **overlapping selectors**, thiết bị có thể chọn SA theo policy/priority không như dự đoán; kiểm association giữa packet, SPI/counters và selectors theo tài liệu vendor.

### 8.3. Route-based interface UP chưa chứng minh data plane

Giao diện `vti0`/`ipsec0` có trạng thái `UP` là thuộc tính network interface/SA attachment; vẫn có thể:

- Route đích chọn interface khác vì FIB/PBR/VRF.
- Child SA hết hạn/rekey lỗi hoặc có selectors không khớp.
- Firewall chặn trước khi packet vào VTI hay sau khi decrypt.
- Outer ESP/UDP4500 bị drop bởi underlay.
- Return route về source sau NAT chọn tunnel khác.
- MTU quá lớn làm outer fragments/PTB bị chặn.

Đừng quy nguyên nhân chỉ từ `ip link show vti0`. Đọc counters theo **từng flow/thời điểm** và kiểm packet ở cả hai cổng tunnel.

## 9. IKE, ESP và NAT Traversal không đồng nghĩa NAT ứng dụng

### 9.1. Các lớp trong IPsec site-to-site

~~~text
Inner application packet (không SNAT):
  IPv4 src=10.10.1.25 dst=10.20.2.80, TCP src=52000 dst=443

Outer transport không NAT-T (mô hình ESP tunnel mode):
  IPv4 src=198.51.100.10 dst=203.0.113.20, IP protocol ESP (50)
  ESP encapsulates encrypted inner traffic

Outer transport NAT-T:
  IPv4 src=198.51.100.10 dst=203.0.113.20, UDP dst=4500
  UDP-encapsulated ESP payload
~~~

Trong NAT-T, NAT ngoài có thể đổi **outer peer public source IP/UDP port**, nhưng đó **không tự đổi `10.10.1.25` trong inner TCP packet**. Muốn chứng minh inner NAT, cần xem **gói đã decrypt hoặc translation table/application logs**, không chỉ capture outer UDP/4500.

### 9.2. Ba loại traffic cần phân biệt ở peer link

| Loại packet | Cách nhìn thường gặp | Không chứng minh |
| --- | --- | --- |
| **IKE negotiation** | UDP/500 và/hoặc UDP/4500, SA establishment/rekey logs | App TCP/443 đã được tunnel vận chuyển |
| **ESP data** | IP protocol 50 hoặc UDP-encapsulated ESP trên 4500 | Inner packet đã đến backend hoặc reply quay về |
| **NAT keepalive/DPD** | UDP packet nhỏ giữa peers, vendor-specific keepalive/liveness | Payload ứng dụng đang truyền qua tunnel |

Tùy NAT, firewall và cách triển khai, IKE có thể dùng UDP/4500 ngay cả khi không nhìn thấy outer ESP riêng. Một số platform sử dụng IPsec over TCP hoặc transport khác; **không dùng UDP/4500 như điều kiện duy nhất**. ESP encrypted nên capture outer thông thường chỉ thấy peer IP, SPI/sequence/size; nội dung inner phải quan sát ở phía decrypt bằng cơ chế được phép.

### 9.3. Rekey, DPD và HA

Khi Child SA rekey, có thể có **SA cũ/mới tồn tại trong khoảng chuyển tiếp**; packet loss ngắn không tự là lỗi firewall/NAT. DPD/liveness signal cho biết peer reachable theo một cơ chế cụ thể, không nói backend routing khỏe. Khi failover giữa peer gateways, NAT state/session ownership có thể đổi; **các TCP connections đang mở có thể đứt dù tunnel mới đã lên và BGP đã hội tụ**.

Để kết luận lỗi xảy ra do rekey/HA, cần timestamp của **IKE events, Child SA SPI/counters, NAT translations, BGP/route change và TCP retransmissions**, không chỉ ghép sự kiện xảy ra «gần thời điểm đó».

## 10. CIDR overlap, VRF và twice NAT trong hybrid network

Kết nối hai tổ chức đã dùng chung CIDR là vấn đề thường gặp. Giả sử hai mạng đều có `10.10.0.0/16`:

~~~text
Office A:   user app = 10.10.1.25
Cloud B:    API real = 10.10.2.80
Routing both sites contains local 10.10.0.0/16
~~~

Nếu office app gọi `10.10.2.80`, router có thể coi đó là **địa chỉ local LAN** và không gửi VPN. Kể cả peer IPsec hoàn hảo, **route local overlap** có thể làm inner traffic không bao giờ vào tunnel.

### 10.1. Thiết kế virtual prefixes có quản lý

Ví dụ một bản thiết kế twice NAT:

~~~text
Office source real:         10.10.1.25
Office source translated:   172.30.10.25

Cloud backend real:         10.10.2.80
Cloud destination virtual:  172.31.20.80

Client A calls virtual destination 172.31.20.80:443.
At selected NAT stages:
  10.10.1.25 → 172.30.10.25 (SNAT)
  172.31.20.80 → 10.10.2.80 (DNAT)

Server B sees:
  172.30.10.25:translated-port → 10.10.2.80:443

Return must traverse compatible NAT state to map:
  10.10.2.80 → 172.31.20.80
  172.30.10.25 → 10.10.1.25
~~~

Đây là **mô hình logic**, không cam kết NAT stages nằm trên một gateway, thứ tự luôn cố định hay cụ thể translation tại chặng nào. Thiết kế phải có **địa chỉ ảo không trùng, DNS/route tới virtual destination, return route tới virtual source, IPsec selectors cho translated prefixes** và stateful firewall policy phù hợp. Nếu hai bên độc lập NAT cùng một flow, cần thống nhất mapping/ownership để packet reply được reverse dịch đúng.

### 10.2. Một chiều «gọi được theo IP thực» chưa chứng minh overlap được giải

Một máy trong cloud có thể nối được `10.10.1.25` vì cloud route đang chọn một VPN, trong khi office gọi `10.10.2.80` lại bị route local. **Sự khác nhau giữa directions không nhất thiết do firewall**, có thể do local connected prefix thắng VPN route. Kiểm `ip route get` với nguồn/đích ở từng site, DNS trả IP thật/ảo, selectors và NAT tables.

### 10.3. VRF/policy-based routing thay cho NAT?

VRF và segmentation cho phép tách routing contexts với CIDR giống nhau trên một số nền tảng. Tuy nhiên application vẫn cần biết **địa chỉ/namespace endpoint nào** hoặc có proxy/identity mapping rõ ràng để chọn đúng destination; VRF không tự làm hai nguồn có cùng IP trở nên duy nhất trên toàn hybrid. Phải kiểm **VRF membership, leaking routes, firewall zones, DNS và target selection**, không gọi VRF là giải pháp không cần thiết kế.

## 11. Các đám mây và SD-WAN: cùng nguyên tắc nhưng khác đối tượng

Một VPN cloud managed có thể làm nhiều bước ở SDN plane, nên packet capture tại guest VM **không hiển thị toàn bộ gateway/crypto path**. Khi dùng managed VPN, hãy kết hợp route tables, attachment/policy/flow logs và telemetry của dịch vụ VPN.

| Mô hình | Thành phần cần đối chiếu | Lỗi thường bỏ sót |
| --- | --- | --- |
| **AWS Site-to-Site VPN** qua VGW/TGW | VPN connection/tunnels, BGP/static routes, TGW route tables associations/propagations, VPC subnet routes, SG/NACL, customer gateway NAT | BGP learned route chưa có trong VPC/TGW forwarding phù hợp; translated source chưa được propagate |
| **Google Cloud HA VPN/Cloud Router** | VPN tunnel state, Cloud Router BGP sessions/advertisements, VPC dynamic routing, firewall, VM NIC/source IP, policy routing nếu appliance | BGP established nhưng dynamic route/filter/region scope không tới subnet/backend |
| **Azure VPN Gateway/Virtual WAN** | Connection/tunnel, BGP peer/route learned, VNet UDR/effective route, NSG, hub route intent/firewall, NIC return path | Route sang VPN nhưng return chọn NVA/Virtual WAN hub khác; policy hoặc NAT state mất |
| **SD-WAN appliances** | Overlay path steering, SLA classes, NAT/firewall sessions, route preference, symmetry/HA sync | Forward theo link A, return theo link B không chia state |
| **WireGuard / OpenVPN / proprietary tunnel** | Crypto/peer AllowedIPs/routes, UDP/TCP port, firewall, source NAT/return route | Tunnel keepalive/handshake OK nhưng peer routes hoặc source policy sai |

Đây là **bảng điều tra khái niệm**, không khẳng định các tính năng/field có trên mọi SKU/version/cloud region. Với managed VPN, một số network gateways không hỗ trợ packet capture trực tiếp; **không tự triển khai appliance/privileged probe** để thay thế khi chưa được phép.

### Bảng đường đi cần tách trên cloud

~~~text
On-prem app → on-prem LAN firewall → customer gateway/VPN peer
    → encrypted transit → cloud-managed VPN endpoint
    → cloud attachment / transit / VPC-VNet route table
    → cloud subnet policy → VM/Pod backend

Reply:
VM/Pod backend → cloud subnet effective route
    → attachment / cloud VPN peer → encrypted transit
    → customer gateway / NAT state / LAN firewall → on-prem app
~~~

**Nếu không có cloud VM packet capture nhưng flow logs báo ACCEPT**, đó vẫn chỉ là dữ kiện ở điểm log được hỗ trợ. Không kết luận app đã nhận TCP data hoặc reply đã ra khỏi VPN tunnel. Ghi rõ **cấp độ**: route configured, BGP accepted, dataplane counters, flow observed, TCP established và application outcome.

## 12. Bộ lệnh chẩn đoán chỉ đọc: route, socket, NAT và SA

Các lệnh sau minh họa Linux, strongSwan và một số công cụ phổ biến. **Không phải mọi appliance/VM có đủ binary**; tên interface, đường log và cách biểu diễn IPsec tùy vendor/kernel. Đầu tiên xác nhận **đúng hệ thống, đúng namespace/VRF, quyền truy cập, timestamp và cặp IP/port**. Chỉ chạy trên môi trường được phép; không sao chép log đầy đủ chứa bí mật.

### 12.1. Trên client A: socket, nguồn và route thật

~~~bash
# Chỉ đọc:
date -Is
ip -br address show
ip -4 rule show
ip -4 route show table main
ip -4 route get 10.20.2.80
ss -nto

# Một request tới dịch vụ đã được phép, giới hạn thời gian:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.internal.example.test/health
~~~

`api.internal.example.test` là tên minh họa; không có endpoint thật trong bài. Nếu DNS trả IP khác `10.20.2.80`, **dừng giả định destination cũ** và đối chiếu DNS split-horizon/service discovery. `ip route get` ở client có thể chỉ hiển thị **default gateway LAN**, không đủ để nhìn path trên router on-prem; đọc route ở gateway A và cloud B riêng.

**Lưu ý về `curl`**: TLS certificate hostname phải khớp FQDN thực. Không thêm `-k` để giấu lỗi SAN/CA; `--connect-timeout` là giới hạn của công cụ, **không phải** timer của VPN/firewall. Nếu client dùng HTTP proxy, nó có thể kết nối proxy thay vì trực tiếp backend, cần ghi `HTTPS_PROXY/NO_PROXY` và source tuple thật.

### 12.2. Trên Linux gateway A: route/PBR và counters

~~~bash
# Chỉ nếu được cấp quyền trên đúng Linux gateway/network namespace:
date -Is
ip -br link show
ip -4 rule show
ip -4 route show table all

# Kiểm route dự kiến tới cloud/backend:
ip -4 route get 10.20.2.80

# Cần kiểm từ source khác nhau nếu PBR phụ thuộc nguồn:
ip -4 route get 10.20.2.80 from 10.10.1.25

# Nếu có VTI tunnel interface tên vti0:
ip -s link show dev vti0
~~~

Lệnh `ip route get ... from 10.10.1.25` chỉ mô phỏng cách kernel xét lookup, **không tái hiện mọi forwarding rule trên gateway**, đặc biệt khi source không thuộc namespace/VRF, có `iif`, fwmark, conntrack marks hoặc vendor fast path. Một lỗi `Network is unreachable` từ lookup có thể do source không hợp lệ trong ngữ cảnh thử. Khi cần forwarding lookup trung thực, dùng **đúng ingress interface/VRF/mark** theo chính sách thiết bị và đối chiếu counters/packet thực.

### 12.3. NAT/firewall rule và conntrack (cẩn trọng dữ liệu nhạy cảm)

~~~bash
# Chỉ đọc và chỉ khi quyền cho phép; output có thể rất nhạy cảm:
sudo nft -a list ruleset

# Hoặc với hệ thống iptables cũ:
sudo iptables -t nat -S
sudo iptables -S

# Nếu đã cài conntrack-tools, đọc flow liên quan:
sudo conntrack -L -p tcp --orig-src 10.10.1.25 \
  --orig-dst 10.20.2.80
~~~

Đọc `conntrack` trong một thời điểm là **snapshot**, session có thể đã timeout/evicted hoặc được offload nên không nằm trong bảng dự kiến. Nó có thể trả original/reply tuple theo semantics kernel và NAT; cần xác minh map đúng flow/namespace/zone, không suy vì không tìm thấy tuple thì packet chắc chưa từng đi qua. `nft/iptables` có thể cho rule counters nhưng counters tổng không phải bằng chứng của một request cụ thể nếu traffic khác cũng match.

**Không chạy** `conntrack -F`, `iptables -F`, `nft flush ruleset`, `ip route replace`, `ip link set mtu` hoặc reset IKE/IPsec SA trong quy trình đọc-only. Chúng có thể ngắt nhiều tenants/flows và phá bằng chứng cần điều tra.

### 12.4. Kiểm IPsec/IKE state an toàn

~~~bash
# Một số hệ thống strongSwan có công cụ swanctl:
sudo swanctl --list-sas

# Khi được phép đọc logs theo khoảng hẹp (tên unit phụ thuộc distro):
sudo journalctl --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:05:00' --no-pager
~~~

Các mốc thời gian là **ví dụ cần thay theo incident thực**. `swanctl` có thể vắng, service unit/log source khác, hoặc output chứa peer identities/PSK-related metadata; chỉ rút **SA status, SPI, selectors và byte/packet counters** phù hợp. **Tránh dump toàn bộ `ip xfrm state`/config vào ticket**: tùy cấu hình có thể hiển thị **key material/crypto parameters nhạy cảm**. Hãy dùng giao diện redacted/counters theo hướng dẫn bảo mật của tổ chức.

Một SA có counters tăng chưa chắc flow của A→B tăng: nhiều sessions có thể dùng chung SA. Nên kết hợp **packet timestamp/inner tuple, SA selector, SPI/counters và outer peer capture**; không chờ một metric tổng tự chứng minh traffic ứng dụng.

### 12.5. Trên server B: listener và đường về tới source thật

~~~bash
# Trên đúng máy B hoặc namespace chứa process API:
date -Is
ip -br address show
ss -lnt
ip -4 rule show

# Trường hợp NO NAT: server sẽ trả tới nguồn gốc 10.10.1.25
ip -4 route get 10.10.1.25

# Trường hợp gateway A SNAT: server thực thấy nguồn 172.30.10.25
ip -4 route get 172.30.10.25
~~~

**Điểm thường bỏ sót:** cả hai `route get` có thể trả **next hop mặc định giống nhau** từ guest B, nhưng cloud subnet effective route/NIC/firewall attachment phía sau có thể khác. Với managed VPN, cần kiểm **cloud VPC/VNet route table association thực**, route propagation và tunnel attachment, không chỉ lệnh trong guest.

## 13. Packet capture bốn chặng: trước NAT, trong tunnel, sau NAT và chiều về

Khi output cấu hình không đủ giải thích timeout, hãy quan sát **một giao dịch được phép** với **timestamp và BPF hẹp**. Mỗi capture phải nói rõ đang ở **giao diện nào, trước hay sau NAT, traffic inner hay outer**; hai capture «không giống source IP» có thể hoàn toàn đúng vì translation.

### 13.1. Điểm capture và packet kỳ vọng

| Điểm | Packet đi (ví dụ có SNAT A) | Packet về cần thấy |
| --- | --- | --- |
| **A client/LAN trước NAT** | `10.10.1.25:52000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 10.10.1.25:52000 SYN-ACK` |
| **Sau SNAT A, trước encrypt** | `172.30.10.25:61000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 172.30.10.25:61000 SYN-ACK` |
| **A/B outer WAN** | ESP hoặc UDP/4500 giữa public peer addresses | Outer ESP/UDP4500 từ B về A |
| **Sau decrypt B, trước backend** | `172.30.10.25:61000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 172.30.10.25:61000 SYN-ACK` |
| **B server** | Server nhìn source translated nếu SNAT hoạt động | Server có phát SYN-ACK/HTTP response thật không? |

Nếu có DNAT/twice NAT, điền thêm **virtual destination và real backend** vào bảng, đừng dùng tuple trên làm mẫu cố định cho mọi thiết kế. Một **layer-7 proxy** sinh connection thứ hai nên TCP sequence numbers/ports khác hẳn, cần ghép request ID hoặc proxy logs.

### 13.2. Capture inner TCP ở nguồn và đích

~~~bash
# Tại LAN/host A, nếu giao diện đã xác minh và có quyền:
sudo tcpdump -ni eth0 -s 200 -c 120 \
  'host 10.10.1.25 and host 10.20.2.80 and tcp port 443'

# Ở interface VTI trước encrypt hoặc sau decrypt nếu nền tảng phơi lộ:
sudo tcpdump -ni vti0 -s 200 -c 120 \
  'tcp and host 10.20.2.80 and port 443'

# Tại VM/cloud backend B:
sudo tcpdump -ni eth0 -s 200 -c 120 \
  'tcp and host 172.30.10.25 and port 443'
~~~

Tên `eth0` và `vti0` chỉ để minh họa; một số platform không phơi lộ decrypted packets ở tunnel interface này hoặc dùng hardware offload. Nếu source IP của B thực là `10.10.1.25` (no-NAT) thì filter `172.30.10.25` **sẽ bỏ hết packet**; đặt capture filter theo **đúng original/translated tuple** vừa xác định.

### 13.3. Capture outer IPsec trên WAN

~~~bash
# Interface WAN đã xác minh; filter ví dụ:
sudo tcpdump -ni wan0 -s 180 -c 150 \
  '(host 198.51.100.10 or host 203.0.113.20) and (udp port 500 or udp port 4500 or esp)'
~~~

Từ outer pcap có thể thấy **UDP/500, UDP/4500, ESP, bytes/packet count, outer IPs và hướng**, không mặc nhiên đọc được encrypted inner TCP/443. Source NAT ở NAT router ngoài có thể đổi outer peer IP/port; thiết bị khác còn đi direct ESP, vendor transport hoặc offload. **Không thấy ESP** không có nghĩa VPN không chở data nếu data được UDP/4500 encapsulate.

### 13.4. Chẩn đoán TCP SYN/SYN-ACK ở bốn điểm

~~~text
P1 client A:  SYN đi                 [có]
P2 gateway A trước encrypt: SYN      [có, sau NAT]
P3 cloud B sau decrypt: SYN          [có]
P4 server B: SYN                     [có]
P4 server B: SYN-ACK trả             [có]
P3 cloud B: SYN-ACK vào tunnel      [không]

Hướng điều tra trước:
  Route từ server tới source sau NAT,
  cloud firewall/subnet policy và return forwarding,
  source/dst IP/port của SYN-ACK.
Không ưu tiên reset IKE SA vì chiều đi đã tới server.
~~~

Trường hợp khác:

~~~text
P1: SYN đi [có]
P2: SYN trước encrypt [có]
P3: SYN sau decrypt [không]

Hướng điều tra trước:
  route/selector chọn SA, outer ESP/UDP4500, IPsec counters,
  gateway/cloud attachment, anti-replay/policy,
  và thiết bị nào có thể drop sau encrypt.
~~~

**Không biến «không thấy packet» thành chứng minh tuyệt đối** nếu capture point sai, filter không khớp NAT tuple, snaplen thiếu, capture drops, time window lệch hoặc packet offload/fast-path bypass hook. Kiểm interface, counters và chạy cùng một transaction đã được phép để giảm nhiễu.

### 13.5. Flow logs, NAT logs và packet drops

| Nguồn | Dữ liệu hữu ích | Giới hạn |
| --- | --- | --- |
| **NAT session table** | Original/translated tuple, mapping timeout/state | Có thể thiếu offloaded/expired sessions hoặc dùng table/zone khác |
| **Firewall traffic log** | Rule ID, source/destination/zone, pre/post-NAT, accept/drop reason | Log có thể sampled hoặc được format theo từng vendor |
| **IPsec SA counters** | In/out bytes/packets, selectors, peer state | Counters tổng không gắn flow A nếu nhiều flows dùng chung SA |
| **BGP route monitoring** | Prefix advertised/received/selected, next hop | Route accepted không chứng minh packet qua được |
| **Cloud VPC/VNet flow log** | Per-interface flow tuple, action, byte count | ACCEPT không chứng minh TCP/HTTPS; có gaps/sampling |
| **Host pcap** | SYN/SYN-ACK/RST, retransmission, MTU/ICMP | Offload, drops, BPF và point đặt capture hạn chế |
| **App logs/tracing** | Request ID, TLS/HTTP/gRPC code, dependency latency | Không thấy log nếu packet chưa tới app; sampling có thể bỏ qua |

### 13.6. ICMP không được bỏ qua

Một router trên đường tunnel có thể gửi **ICMP Destination Unreachable**, **ICMP Fragmentation Needed** (IPv4 type 3/code 4 khi DF), hoặc **ICMPv6 Packet Too Big**. Hệ thống có thể báo `Host unreachable` do route/tunnel policy chứ không phải server app trả lỗi; ICMP có thể bị firewall rate-limit. Bắt ICMP cùng thời điểm nếu symptom chỉ xuất hiện với packet lớn hoặc đường không có route. Không dùng ping nhỏ thành công làm bằng chứng mọi TCP data qua VPN tốt.

## 14. MTU, MSS và timeout trông giống firewall/NAT

VPN thêm **outer IP/ESP/UDP/4500, authentication tag, padding** và có thể còn GRE/VXLAN, PPPoE hoặc encryption dưới lớp khác. Kích thước gói có thể vượt **path MTU** ở underlay dù inner packet vẫn nằm trong MTU của Ethernet/LAN. Điều đó dẫn tới triệu chứng đánh lừa: **TCP SYN nhỏ thành công, HTTP request/response lớn retransmit hoặc TLS handshake có payload lớn bị treo**.

### 14.1. Một phép tính minh họa không mang tính cấu hình

~~~text
Giả sử:
  Underlay path MTU giữa VPN peers = 1500 B
  Tổng overhead IPsec/NAT-T thực của packet = 80 B (ví dụ giả định)
  Inner IP packet thử gửi = 1450 B

Outer required size ≈ 1450 + 80 = 1530 B > 1500 B
Inner ceiling theo mô hình đơn giản ≈ 1500 - 80 = 1420 B
~~~

**80 B chỉ là một giả định cho bài tính**, không phải overhead IPsec cố định. ESP padding, ICV/tag, mode, outer IPv4/IPv6, NAT-T, vendor offload và các encapsulations phụ đều làm thay đổi overhead. Trước khi kết luận, cần xác định **underlay PMTU thật**, không chỉ NIC MTU, và kích thước **wire packet** tại đúng điểm.

### 14.2. TCP MSS không bảo đảm UDP/QUIC

TCP MSS option được quảng bá trong SYN có thể giúp giới hạn TCP payload segment; một số VPN appliances dùng **MSS clamping** để tránh oversized TCP packets. Nhưng:

- MSS clamp **không tự tác động UDP/QUIC, DNS UDP, ICMP hoặc một số traffic encapsulated khác**.
- TCP handshake success chưa chứng minh DATA cùng route/PMTU sẽ thành công.
- TCP segmentation offload (TSO/GSO) có thể làm host pcap cho thấy packet logic lớn hơn MTU trên wire.
- IPv4 **Fragmentation Needed** và IPv6 **Packet Too Big** cần được phép phản hồi/được xử lý đúng theo datapath. IPv6 routers không fragment forwarding packets.
- Tunnel route có thể khác giữa peers hoặc AZs; không suy PMTU chỉ từ một thử nghiệm cùng site.

### 14.3. Chọn phép đo phân biệt

| Triệu chứng | Nên kiểm trước | Chưa nên kết luận |
| --- | --- | --- |
| SYN/SYN-ACK không hoàn thành với packet nhỏ | Route, crypto selectors, firewall, server listener và return path | MTU chắc chắn thấp |
| SYN hoàn thành, TCP DATA lớn retransmit | TCP MSS/PMTU, ESP overhead, ICMP feedback, server processing | Firewall chắc drop mọi traffic |
| HTTP nhỏ OK, gRPC message lớn fail | PMTU/MSS, HTTP2 flow control, application size limits | Tăng mọi timeout sẽ chữa |
| TCP OK, UDP/QUIC lớn fail | UDP datagram/fragmentation, IPsec overhead, policy | MSS clamp đủ cho UDP |
| V4 OK, V6 fail cả packet nhỏ | IPv6 routes, selectors, NDP, v6 firewall/return path | V6 PTB là nguyên nhân duy nhất |
| Tunnel peers reachable, traffic chỉ lỗi sau rekey | SA/counters/route change, anti-replay, HA state | Chỉ cần tăng MTU |

Một thử nghiệm `ping` với DF và payload tăng dần (nếu được phép) có thể cho **đầu mối ngưỡng MTU** nhưng **không thay thế TCP/UDP transaction ở đúng source/destination**. ICMP Echo bị rate-limit hoặc block vẫn có thể cùng tồn tại với TCP/443 khỏe. Khi cần đo packet size, giữ một biến thay đổi mỗi lần và tránh probe tải lớn trên production.

## 15. Cây quyết định: tìm chặng đầu tiên packet không tiến triển

~~~mermaid
flowchart TD
    A["Client A timeout tới B:443 qua VPN"] --> B["Đúng source/dst, port, time,\noriginal vs translated addresses?"]
    B --> C["Xem route/PBR và NAT ở A"]
    C --> D{"SYN có vào crypto/tunnel đúng SA?"}
    D -- "Không" --> E["Route, no-NAT/SNAT rule,\nselectors, zone firewall"]
    D -- "Có" --> F{"B gateway decrypt/nhận inner SYN?"}
    F -- "Không" --> G["Underlay ESP/NAT-T, SA counters,\nanti-replay, attachment/crypto policy"]
    F -- "Có" --> H{"Server B nhận SYN?"}
    H -- "Không" --> I["Cloud subnet/host firewall,\nDNAT, route backend"]
    H -- "Có" --> J{"B trả SYN-ACK?"}
    J -- "Không" --> K["Listener, reject/local policy,\nbackend state"]
    J -- "Có" --> L{"Reply đi tunnel về đúng gateway giữ state?"}
    L -- "Không" --> M["Route source sau NAT, BGP,\nPBR/VRF, stateful asymmetric path"]
    L -- "Có" --> N{"A dịch ngược NAT, client nhận reply?"}
    N -- "Không" --> O["NAT mapping timeout, failover,\nLAN firewall/return path"]
    N -- "Có" --> P["TLS/HTTP/gRPC và DATA-size/PMTU"]
    E --> Q["Ghi evidence và phép kiểm tiếp"]
    G --> Q
    I --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
~~~

### 15.1. Đọc cây quyết định theo bằng chứng, không theo giả định

Nếu B đã nhận SYN và gửi SYN-ACK, giả thuyết «IKE chưa lên» không giải thích đầy đủ vì **ít nhất một packet đã qua**; chuyển sang **đường trả về, NAT state, NACL egress và TCP response capture**. Nếu A gửi SYN nhưng không thấy nó ở trước encrypt, ưu tiên route/PBR/firewall/no-NAT rule ở A. Nếu TCP establish nhưng TLS certificate lỗi, không sửa IKE/route.

### 15.2. Quy tắc «điểm mất đầu tiên»

Đặt mỗi hop thành một phát biểu có thể kiểm:

~~~text
H1: A đã gửi SYN tới đúng real/virtual destination.
H2: NAT/firewall A có accepted translated SYN đúng 5-tuple.
H3: Tunnel A đã mã hóa packet vào Child SA đúng selectors.
H4: Tunnel B đã giải mã packet và forward tới backend network.
H5: B thực nhận SYN và đã phát SYN-ACK.
H6: Reply đi về destination là source nhìn thấy sau NAT.
H7: Reply qua chính NAT/firewall state phù hợp.
H8: A nhận SYN-ACK và TCP established.
H9: TLS/HTTP trả kết quả ứng dụng đúng.
~~~

Viết **PASS/FAIL/UNKNOWN** cho từng H, kèm công cụ và timestamp. **UNKNOWN không được đổi thành FAIL** chỉ vì thiếu packet capture/đọc log. Nếu hai bản capture bất đồng, kiểm BPF filter trước/sau NAT, hardware offload và clock lệch trước khi chốt root cause.

### 15.3. Cùng lỗi TCP timeout có nhiều nguyên nhân

| Điểm quan sát cuối cùng | Khả năng quan trọng | Phản chứng mạnh |
| --- | --- | --- |
| A route tới ISP thay vì tunnel | FIB/PBR hoặc thiếu advertised route | Effective route chọn interface tunnel khi dùng đúng source/mark |
| A trước crypto có SYN nhưng B không thấy | SA selector/outer ESP/UDP4500/underlay | Outer packets đến B và B decrypt counters đúng flow |
| B gateway nhận inner nhưng server không thấy | Cloud subnet firewall, DNAT/backend route | Server pcap thực thấy SYN đúng translated tuple |
| Server thấy SYN nhưng không SYN-ACK | Backend listener/host policy | Server pcap thấy SYN-ACK, chứng minh nó đã phát |
| Server phát SYN-ACK, client không nhận | Return route/ACL/state/NAT | Reply capture qua đầy đủ các chặng và client nhận |
| TCP OK, TLS/HTTP lỗi | Certificate/SNI/ALPN, proxy/app/dependency | TLS/HTTP logs cho nguyên nhân mạng data phase (PMTU) |

**Không nên chạy reset tunnel hàng loạt**, vì làm mất SA/NAT session, thay state mà không tìm được nguyên nhân và có thể mở rộng ảnh hưởng cho nhiều dịch vụ. Quy trình đọc chứng cứ vẫn có ích cả khi sau đó owner quyết định failover/rekey có kiểm soát.

## 16. Mười hai ca chẩn đoán NAT, firewall và đường trả về

### Ca A — SNAT thành công nhưng cloud không route về prefix dịch

**Triệu chứng:** Client `10.10.1.25` gọi server `10.20.2.80:443` timeout. Capture cloud sau decrypt và server nhận SYN với source `172.30.10.25`; server đã gửi SYN-ACK. Cả hai VPN peers báo SA established.

~~~text
Client original source:    10.10.1.25
Gateway A SNAT source:     172.30.10.25
Server received source:    172.30.10.25
Cloud return route:        10.10.0.0/16 → VPN (có)
Cloud return route:        172.30.10.0/24 → không có
Reply destination:         172.30.10.25
~~~

**Kết luận có căn cứ:** Cloud phải route **translated source prefix** về đúng VPN/NAT gateway. Một route tới office CIDR gốc không tự xử lý reply sau SNAT. Đo effective route ở subnet B, route advertisement/propagation, selectors và packet SYN-ACK trước khi sửa; không coi IKE status là bằng chứng return path.

### Ca B — NAT Internet masquerade bắt nhầm traffic VPN

**Triệu chứng:** Sau khi triển khai rule masquerade chung, VPN còn UP nhưng traffic office→cloud timeout. NAT logs cho thấy source nội bộ `10.10.1.25` bị chuyển thành địa chỉ WAN/public `198.51.100.10` thay vì giữ nguyên hoặc dùng pool VPN đã định.

**Giải thích:** Rule NAT Internet thiếu scope hoặc no-NAT exemption có thể match inner VPN traffic. Nếu selection/route/firewall được thiết kế cho `10.10.0.0/16` nhưng packet sau NAT mang WAN address, Child SA có thể không match hoặc cloud thiếu return route. Kiểm **rule hit, translated tuple, NAT order và selectors**; không mở mọi prefix trong VPN để «chữa».

### Ca C — IPsec selectors chưa bao phủ nguồn sau SNAT

**Triệu chứng:** Route chọn tunnel và firewall allow TCP/443 nhưng Child SA counters của luồng không tăng, trong khi IKE established và traffic khác hoạt động.

~~~text
Local Child SA protected source: 10.10.0.0/16
Remote protected target:         10.20.0.0/16
Traffic source after SNAT:       172.30.10.25
Target:                          10.20.2.80
~~~

**Giải thích:** Nếu thiết bị xét selectors trên translated tuple, `172.30.10.25` nằm ngoài `10.10.0.0/16`. Đọc negotiated selectors **hai phía**, thứ tự NAT/crypto thực, counters và flow captures. Không tự thay selectors thành `0.0.0.0/0` trên policy-based tunnel vì có thể làm chảy traffic ngoài ý muốn.

### Ca D — DNAT tới backend đúng nhưng reply bỏ qua NAT gateway

**Triệu chứng:** A gọi virtual `172.31.20.80:443`. Cloud gateway DNAT sang `10.20.2.80:8443`; server nhận SYN, trả SYN-ACK. Client vẫn timeout; server return route chọn transit/firewall khác, không qua gateway có DNAT state.

**Giải thích:** Reverse DNAT phải xảy ra trong **đúng stateful translation path** để client thấy reply từ virtual destination/port. Nếu server reply bypass NAT node, response có thể mang source không khớp TCP connection hoặc bị firewall không có state drop. Kiểm route về real client/translated source, DNAT mapping và TCP 5-tuples tại các điểm; không chỉ mở thêm backend port.

### Ca E — Stateless NACL cho request nhưng chặn ephemeral reply

**Triệu chứng:** Server trong cloud thấy SYN và gửi SYN-ACK. Security group stateful cho inbound TCP/443 từ office VPN. Nhưng NACL ingress cho TCP/443, NACL egress chỉ cho TCP destination port 443.

~~~text
Client SYN:     10.10.1.25:52000 → 10.20.2.80:443
Server SYN-ACK: 10.20.2.80:443 → 10.10.1.25:52000
Reply destination port = 52000 (client ephemeral port)
~~~

**Giải thích:** Stateless ACL phải xét **reply TCP destination port 52000** và CIDR trả về. Với AWS NACL, rule order, cả ingress/egress và association của subnet đều quan trọng; SG stateful không thay thế NACL. Nếu có SNAT/PAT, dùng **translated reply port** thật; không mở tất cả ephemeral ports mù quáng hay quy nguyên nhân khi chưa có drop log/capture.

### Ca F — HA failover mất NAT session state

**Triệu chứng:** Sau khi chuyển từ VPN/firewall F1 sang F2, nhiều TCP sessions đang mở bị mất; các kết nối TCP mới đôi khi thành công. IKE/Child SA mới và BGP peer mới đều UP.

**Bằng chứng:** NAT mapping của `10.10.1.25:52000 ↔ 172.30.10.25:61000` chỉ tồn tại ở F1. F2 nhận reply `10.20.2.80:443 → 172.30.10.25:61000` nhưng không có mapping/state để dịch ngược.

**Giải thích:** Tunnel UP và route hội tụ không bảo đảm **stateful sessions cũ** sống sót. Đối chiếu HA state synchronization, NAT pool ownership, path symmetry, session timeout và timeline. Ứng dụng cần reconnect/retry an toàn; không gọi mọi gián đoạn sau failover là «BGP chưa hội tụ» khi route đã đúng.

### Ca G — BGP Established nhưng prefix dịch chưa được quảng bá

**Triệu chứng:** BGP session của cloud VPN báo Established, cloud VPC nhận `10.10.0.0/16` nhưng không có route `172.30.10.0/24`; backend chỉ thấy source sau SNAT thuộc prefix thứ hai.

**Giải thích:** Cần xem **advertised → received → accepted/selected → propagated/effective FIB**, không chỉ adjacency. Có thể thiếu prefix, route filter, import vào route table hoặc more-specific route override. Kiểm cloud subnet/backend return lookup rồi mới đề xuất thay đổi advertisements; đừng default-route tất cả traffic VPN để chữa một prefix thiếu.

### Ca H — CIDR overlap khiến SYN không bao giờ vào tunnel

**Triệu chứng:** Office và cloud cùng dùng `10.10.0.0/16`. Office A gửi tới cloud real backend `10.10.2.80`, nhưng gateway A không nhận flow vào protected VPN path; `ip route get` chọn connected LAN.

**Giải thích:** Route local cho overlapping CIDR có thể thắng đường VPN. Cần thiết kế **virtual prefixes, twice NAT hoặc VRF/routing context** với DNS/identity phù hợp; kiểm tuyến tới **virtual destination** chứ không ép firewall cho một destination vốn được xem là local. IKE UP không thể tự sửa ambiguity IP.

### Ca I — IKE hoạt động nhưng data ESP/NAT-T không tới peer

**Triệu chứng:** IKE keepalive nhận phản hồi và Child SA installed, nhưng outer capture tại A có ESP hoặc UDP/4500 data packets, tại B không thấy những packets tương ứng; tunnel byte counters không phản ánh transaction mong đợi.

**Giải thích:** Underlay ACL, NAT peer mapping, VPN gateway security settings hoặc MTU/fragment policy có thể chặn **IPsec data path** dù IKE control traffic sống. Đối chiếu đúng protocol (ESP IP 50, UDP/4500 encapsulated ESP hoặc vendor mode), peer addresses/ports trước/sau outer NAT, packet sizes và capture completeness. Không suy chỉ mở UDP/500 là đủ.

### Ca J — Small healthcheck OK, HTTPS/gRPC payload lớn timeout

**Triệu chứng:** TCP SYN/SYN-ACK và request nhỏ đi qua VPN, response lớn bị retransmit. Tunnel dùng NAT-T và một chặng underlay có PMTU thấp; logs/capture gợi ý **ICMP Fragmentation Needed hoặc IPv6 Packet Too Big** không tới nguồn xử lý.

**Giải thích:** Đây là ứng viên PMTUD black hole; cần kiểm inner/outer packet size, overhead IPsec/UDP encapsulation, TCP MSS, ICMP feedback và packet drop at hop. **Không tăng mọi timeout** trước khi hiểu packet loss. Phân biệt ứng dụng gửi response chậm, HTTP body limit hoặc congestion nếu ACK/trace cho thấy dữ liệu vẫn đến đủ.

### Ca K — DNS đổi sang virtual IP không nằm trong route/selector

**Triệu chứng:** Sau deploy, internal DNS `api.partner.example.test` chuyển từ real `10.20.2.80` sang virtual `172.31.20.80`. Crypto selector/route VPN chỉ bao phủ `10.20.0.0/16`; client SYN tới địa chỉ ảo đi theo default ISP.

**Giải thích:** DNS endpoint **thay đổi yêu cầu route/crypto policy/DNAT**. Phải ghi DNS answer từ đúng client, route to virtual destination, NAT placement, selectors và cache TTL. Không tự sửa DNS quay lại IP cũ khi chưa xác minh hợp đồng NAT virtual addresses và backend.

### Ca L — TCP/TLS OK, gRPC deadline do backend dependency

**Triệu chứng:** Client/server captures chứng minh TCP handshake, TLS và data ACK hai chiều qua VPN. gRPC method gọi database mất 3 giây rồi trả `DEADLINE_EXCEEDED`; gRPC health đơn giản vẫn tốt.

**Giải thích:** Với transaction được kiểm, NAT/firewall/route hoạt động đủ để vận chuyển TCP/TLS; có thể là **server, DB, upstream, HTTP/2 flow control, deadline hoặc retry logic**. Xem request trace, backend logs, TCP retransmission/zero window và dependency latency. Nếu TCP DATA lớn bị mất, quay lại PMTU; nếu TCP sạch và DB chậm, không reset tunnel.

### Bảng định hướng ngắn

| Ca | Bằng chứng nổi bật | Tầng kiểm trước |
| --- | --- | --- |
| A | Translated source không có return route | Return route/cloud propagation |
| B | NAT Internet rule match traffic VPN | NAT exemption/order |
| C | Source sau NAT ngoài protected selector | IPsec policy/Child SA |
| D | DNAT đúng chiều đi, reply bypass state | Reverse DNAT/asymmetric route |
| E | Server trả SYN-ACK tới ephemeral port, NACL deny | Stateless ACL chiều về |
| F | HA failover làm mất mapping phiên cũ | NAT/conntrack HA state |
| G | BGP UP nhưng missing translated prefix | BGP/route import |
| H | CIDR overlap: SYN gửi LAN thay vì tunnel | Address/routing/twice NAT |
| I | IKE OK, outer ESP/UDP4500 data không đến | Underlay/crypto transport |
| J | Packet nhỏ pass, DATA lớn retransmit | MTU/MSS/PMTUD |
| K | DNS virtual IP chưa thuộc route/selector | DNS→route→NAT/crypto |
| L | TCP/TLS OK, deadline tại application | gRPC/L7 dependency |

## 17. Quy trình điều tra 14 bước từ triệu chứng tới bằng chứng

1. **Định nghĩa lỗi bằng ngôn ngữ packet và nghiệp vụ.** Nguồn A nào, đích FQDN/real/virtual IP nào, transport TCP/UDP, port, thời gian, HTTP/gRPC status, tần suất, chỉ một subnet hay nhiều?
2. **Chốt đúng môi trường và access scope.** On-prem site/VRF, VPN peers, cloud account/region/VPC/subnet, NAT/firewall device owner, tunnel ID, HA active node; tránh nhầm prod/staging hoặc tunnel của site khác.
3. **Xác minh DNS và endpoint.** Client thực resolve IP gì, split-horizon hay virtual IP? Nếu đích đổi, route/selector/NAT nào phải bao phủ?
4. **Viết original 5-tuple.** `src A:ephemeral → dst B:servicePort, protocol`; dùng logs/client socket để lấy **source IP thật**. Không mặc định một máy nhiều NIC chọn IP do engineer đoán.
5. **Chốt NAT translations.** Đọc original→translated source/destination/ports tại mọi NAT node, hit counter/mapping state; phân biệt inner NAT và outer NAT-T.
6. **Kiểm route chiều đi.** Trên client và gateway A, effective FIB/PBR/VRF tới real/virtual destination; BGP route selected, gateway/tunnel attachment.
7. **Kiểm SA/crypto selection.** Route-based hay policy-based? Traffic selectors và negotiated Child SAs bao phủ **tuple tại đúng giai đoạn match**, crypto counters có thay đổi khi phát probe?
8. **Kiểm underlay tunnel.** Outer peer IP, IKE/ESP/NAT-T packets, firewall/ISP/cloud ACL, SA SPI/counters; capture nếu có quyền. Đừng coi chỉ IKE established là xong.
9. **Kiểm B nhận được inner packet.** Gateway B sau decrypt → cloud attachment/VPC route/NACL/SG → server host listener. Tìm chặng đầu tiên SYN biến mất.
10. **Kiểm server có thực trả lời.** SYN-ACK, RST hoặc không trả? Nếu TCP established thì chuyển sang TLS/HTTP/gRPC. Với UDP, xem datagram response/application logs thay TCP flags.
11. **Kiểm route từ server về source đang thấy.** No-NAT: `10.10.1.25`; SNAT: `172.30.10.25`; DNAT: return phải qua DNAT state. Kiểm BGP/route import, next hop và policy return.
12. **Kiểm firewall state/NAT reverse.** Stateless ACL chiều về và ephemeral ports, HA session synchronization, state timeouts, anti-spoof/rp_filter. So original/reply tuple ở hai đầu.
13. **Loại trừ biến nhiễu.** MTU/PMTUD chỉ lỗi gói lớn; DNS cache/proxy; app read/DB latency; packet capture filters/offload/drops, lệch đồng hồ hoặc flow logs chưa bật.
14. **Đề xuất thay đổi được phê duyệt và đo lại.** Mô tả root cause có phản chứng, owner/blast radius/rollback; kiểm từ **cùng A tới cùng B/port**, cả new sessions và existing sessions, từng IP family/size/route nếu liên quan, error rate và kết quả nghiệp vụ.

### 17.1. Checklist định nghĩa mức độ chứng minh

| Trạng thái | Diễn giải và hành động |
| --- | --- |
| **CONFIRMED** | Có packet/counter/log/route evidence khớp cùng flow và thời điểm; có thể bác bỏ giả thuyết cạnh tranh |
| **SUPPORTED HYPOTHESIS** | Nhiều dữ kiện phù hợp nhưng thiếu một điểm capture, route hoặc counter cần thiết |
| **NOT OBSERVED** | Không thấy packet trong cửa sổ/điểm kiểm cụ thể; chưa chứng minh packet không tồn tại |
| **UNVERIFIED / PERMISSION GAP** | Không có quyền đọc state/log hoặc không có công cụ; ghi đúng giới hạn |
| **NOT APPLICABLE** | Ví dụ không có NAT ứng dụng trong đường đã được xác minh; không suy cho các flows khác |

### 17.2. Không nhầm kiểu lỗi ứng dụng

| Lỗi người dùng thấy | Một hướng hợp lý | Không suy tuyệt đối |
| --- | --- | --- |
| `No route to host` | Kernel route/ICMP unreachable, policy reject | IKE chắc DOWN |
| `Connection timed out` | SYN/SYN-ACK mất hoặc application timeout theo client API | NAT chắc lỗi |
| `Connection refused` | TCP RST/reject do backend/middlebox | DNS sai |
| TLS certificate mismatch | SNI/SAN/CA/virtual host identity | VPN selectors sai |
| HTTP `502/503/504` | Proxy/upstream/health/app timeout | ESP bị chặn |
| gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` | Transport/proxy/backends/deadline; cần trace và TCP | Tất cả có cùng nguyên nhân routing |

Khi các logs chỉ báo «VPN tunnel UP», ghi đó là **control-plane status**. Khi chỉ có `curl` từ chính VPN gateway thành công nhưng từ client LAN thất bại, lưu ý **source IP và firewall zone khác**; phép thử trên gateway không tương đương traffic chuyển tiếp từ LAN.

## 18. Bài thực hành có kiểm soát: kiểm một kết nối VPN mà không đổi cấu hình

**Bối cảnh lab giả định:** Client A `10.10.1.25` gọi server B `10.20.2.80:443`. Gateway A có thể SNAT sang `172.30.10.25`; gateway B nhận qua IPsec. Kỹ thuật viên chỉ có quyền đọc/quan sát. Mục tiêu là hoàn thành bảng **original tuple, translated tuple, route chiều đi/chiều về, SA, firewall, TCP response và ứng dụng**, không cần thay firewall/NAT hay restart VPN.

### Pha 1 — Chốt nguồn, đích và điểm đo

~~~text
Client A: host/OS, subnet/VLAN, actual source IP, source port, timestamp.
Destination: DNS answer, original/virtual/real target IP, service port, protocol.
Gateway A: device/VRF, LAN/WAN/VTI interfaces, NAT owner, SA peer.
Gateway B: cloud/VPN connection ID, route table/attachment, firewall owner.
Server B: real IP/port, OS/container listener, return gateway.
Security: đúng partner/source allowlist và quyền thực hiện test.
~~~

Thực hành thành công không nhất thiết phải có mọi quyền đọc SA secrets; chỉ xem các **fields đủ chứng minh** flow. Khi API server/cloud managed gateway không có interface capture, đánh dấu `UNKNOWN` thay vì tự giả lập dữ liệu.

### Pha 2 — Client Linux: source, DNS, TCP và route

~~~bash
# Lệnh chỉ đọc:
date -Is
ip -br address show
ip -4 route get 10.20.2.80
ss -nto

# Tên minh họa, thay bằng domain được cấp quyền:
getent ahosts api.partner.example.test
curl -v --connect-timeout 3 --max-time 10 \
  https://api.partner.example.test/health
~~~

Nếu muốn giữ hostname/TLS SNI nhưng xác minh một virtual IP cụ thể theo kế hoạch thử:

~~~bash
# Không thực hiện với host/tài nguyên không được phép:
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.partner.example.test:443:172.31.20.80 \
  https://api.partner.example.test/health
~~~

**Không dùng `--insecure/-k`** để che lỗi certificate; `--resolve` đặt DNS override cho `curl` mà vẫn giữ URL hostname cho Host/SNI và verification. Nếu FQDN này thuộc split DNS, ghi resolver/client vantage rõ ràng; nếu app đi HTTP proxy, phải biết proxy thực tạo connection.

### Pha 3 — Client Windows: route và TCP (nếu vận hành Windows)

~~~powershell
# PowerShell trên client Windows được giao:
Get-Date
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Resolve-DnsName api.partner.example.test
Test-NetConnection -ComputerName api.partner.example.test -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
~~~

`Test-NetConnection` kiểm reachability theo phương thức của nó (với TCP port thì kiểm kết nối TCP), **không xác nhận TLS SAN/HTTP 200**. Lệnh PowerShell có thể thiếu trên một số Windows editions/policies; không coi lỗi thiếu cmdlet là lỗi VPN. Khi cần kiểm source IP chính xác hoặc proxy/PBR, dùng thông tin route/connection từ endpoint/host được cấp quyền và packet/log.

### Pha 4 — Gateway A: xác minh route và NAT rule

~~~bash
# Chỉ trên gateway Linux được phép, kiểm route/VRF phù hợp:
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.20.2.80

# Đọc-only NAT/firewall snapshot (có thể nhạy cảm):
sudo nft -a list ruleset

# Với conntrack-tools khi có quyền và flow thực dùng IP gốc:
sudo conntrack -L -p tcp --orig-src 10.10.1.25 \
  --orig-dst 10.20.2.80
~~~

Đối chiếu **original src/dst, translated src/dst/port, state timeout, zone, rule hits**. Nếu không có entry, hỏi flow đã bị offload/expire, packet có đi qua thiết bị/namespace này không, log có sampling không; **không tự reset conntrack** để xem điều gì xảy ra.

### Pha 5 — Gateway peers: đọc SA và outer flow

~~~bash
# Khi hệ thống dùng strongSwan, chỉ xem trạng thái/counters:
sudo swanctl --list-sas

# Trên WAN interface đã xác minh, giới hạn số packet/capture:
sudo tcpdump -ni wan0 -s 180 -c 120 \
  '(udp port 500 or udp port 4500 or esp)'
~~~

Chỉ thấy IKE/UDP4500 không đủ; cần biết **bytes/packets data**, peer IP/port, selectors, SPI và B đã decrypt packet hay chưa. Ghi rõ outer NAT source/destination nếu peer sau ISP NAT. Không công bố `ip xfrm state` với keys/crypto parameters. Nếu gateway managed không cho capture, dùng provider counters/tunnel logs theo quyền.

### Pha 6 — Cloud B: route cho translated source và policy

~~~text
Nếu A không SNAT:
  Return destination = 10.10.1.25
  Route expected prefix = 10.10.0.0/16 → VPN attachment

Nếu A SNAT:
  Return destination = 172.30.10.25
  Route expected prefix = 172.30.10.0/24 → VPN attachment

Các việc cần kiểm:
  Effective subnet/NIC route, BGP selected/propagated prefix;
  Security group/NSG/VPC firewall and stateless NACL;
  Backend port 443 (hoặc backend targetPort đã được cấu hình);
  Traffic source CIDR, protocol và reply ephemeral ports.
~~~

Trên server B Linux nếu có quyền:

~~~bash
date -Is
ss -lnt
ip -4 route get 10.10.1.25
ip -4 route get 172.30.10.25

# Nếu capture được ở đúng interface:
sudo tcpdump -ni eth0 -s 200 -c 120 'tcp and port 443'
~~~

Hai phép route get là **hai kịch bản giả định**, không có nghĩa server sẽ nhận cả hai loại source cùng một lúc. Nếu guest route chỉ ra default gateway cloud, kiểm tiếp **cloud effective route** của subnet/attachment; không gọi đó là bằng chứng đã đi qua VPN.

### Pha 7 — Ghép SYN, SYN-ACK và NAT reverse theo bảng

| Điểm quan sát | SYN outgoing | SYN-ACK returning | Kết luận giới hạn |
| --- | --- | --- | --- |
| Client A | ? | ? | Client có tạo/nhận packet? |
| Gateway A trước NAT | ? | ? | Có original tuple trên LAN? |
| Gateway A sau NAT/trước encrypt | ? | ? | Translated tuple và reverse mapping? |
| WAN A/B encrypted | ? | ? | Outer data đi/đến peers? |
| Gateway B sau decrypt | ? | ? | Đã có inner flow ở cloud? |
| Server B | ? | ? | Listener có nhận và phản hồi? |

Thay dấu `?` bằng **PASS/FAIL/UNKNOWN + timestamp/source evidence**, không đoán. Nếu đã đến server mà SYN-ACK không về gateway B, kiểm route/policy B trước khi xóa SA. Nếu SYN-ACK tới gateway A nhưng client không thấy, kiểm NAT reverse, LAN firewall/route và session ownership.

### Pha 8 — Lập báo cáo, không tạo «fix» bằng thay cấu hình mù

Kết thúc lab, viết ba câu:

1. **Fact:** «SYN từ A được SNAT thành `172.30.10.25:61000`, B nhận và trả SYN-ACK về địa chỉ này».
2. **Giả thuyết:** «Cloud return route cho `172.30.10.0/24` chưa tồn tại/không propagated, nên reply không vào tunnel» **chỉ khi đã có evidence route tương ứng**.
3. **Phép thử kế và chủ sở hữu:** «Nhờ cloud network owner kiểm effective route/BGP export/import và drop counters; sau thay đổi được duyệt, thử lại TCP/TLS/HTTP từ cùng client, xác nhận dịch ngược NAT và không mở CIDR ngoài thiết kế».

Nếu không có quyền đọc một chặng, ghi **«không đủ dữ liệu»** và điều cần truy xuất; không cố kiểm bằng cách tạo privileged container hoặc tắt security policy.

## 19. Tự đánh giá và bài tập có lời giải

### 19.1. Câu hỏi nhanh

| Câu hỏi/dữ kiện | Trả lời và lý do |
| --- | --- |
| IKE SA `Established` | **Không chứng minh** backend traffic qua VPN |
| Child SA installed | Chưa chứng minh selectors match **translated flow** hoặc return route |
| BGP neighbor `Established` | Chưa chứng minh prefix cần thiết được advertise/import vào FIB |
| Gateway interface `vti0 UP` | Chưa chứng minh route/PBR gửi flow vào vti0 |
| VPN gateway ping peer public IP tốt | Chỉ chứng minh một path/ICMP probe; không xác nhận ESP/UDP4500 data |
| Outer UDP/4500 packets có mặt | Có thể là NAT-T/keepalive; không chứng minh inner TCP/443 tới backend |
| Inner source A = `10.10.1.25`, SNAT thành `172.30.10.25` | B trả reply về **`172.30.10.25`** theo session |
| SNAT làm source port `52000→61000` | Server reply phải đi tới translated port **61000** |
| Cloud chỉ có route `10.10.0.0/16` | Chưa đủ nếu server thấy nguồn **`172.30.10.25`** |
| SNAT chỉ có ở chiều đi | Reply cần **reverse NAT mapping**, không được bỏ stateful gateway |
| DNAT `172.31.20.80→10.20.2.80` | Return phải tạo đúng **source ảo** mà client kỳ vọng |
| Firewall SG stateful allow SYN | Reply thường được xử lý theo session; vẫn phải kiểm route/NACL |
| Stateless ACL inbound allow TCP/443 | Chưa bảo đảm outbound reply tới ephemeral client destination port |
| Cùng CIDR ở hai site | Route local có thể thắng VPN; cần addressing/VRF/twice NAT đúng |
| `0.0.0.0/0` selectors trên route-based VPN | **Không tự ép** mọi flow đi tunnel; route/policy vẫn quyết định |
| Public peer NAT-T UDP/4500 | **Khác** SNAT inner client IP |
| IKE UDP/500 thông | ESP/NAT-T data vẫn có thể bị firewall chặn |
| NAT rule hit counter tăng | Không xác nhận reverse mapping hay client đã nhận reply |
| Cloud flow log `ACCEPT` | Không xác nhận TCP handshake/TLS/HTTP thành công |
| Server nhận SYN, không trả SYN-ACK | Kiểm listener/host policy trước khi kết luận return route |
| Server phát SYN-ACK, A không nhận | Kiểm return FIB/ACL/NAT state/tunnel |
| Gateway A nhận reply sau NAT nhưng client không nhận | Kiểm reverse translation và LAN/firewall forwarding |
| Hai firewalls HA không sync conntrack | Existing sessions có thể đứt sau failover dù tunnel UP |
| TCP handshake tốt, payload lớn treo | Nghi PMTUD/MSS hoặc application; cần packet evidence |
| TCP chạy sau MSS clamp, UDP lớn lỗi | Có thể; MSS clamp không điều chỉnh UDP datagrams |
| IPv4 hoạt động, IPv6 fail | Kiểm v6 routes/selectors/firewall/ICMPv6, không tự quy cho DNS |
| DNS virtual destination đổi sau deploy | Có thể cần route/crypto selectors/DNAT khác |
| `ip route get` trong guest B chọn cloud default gateway | Chưa nói cloud subnet effective next hop tới on-prem source |
| Linux command `conntrack -L` không thấy flow | Có thể flow đã expire/offload/khác zone; không đủ nói packet không tồn tại |
| Gateway A tự `curl` tới B OK nhưng client LAN fail | Khác source/zone/forwarded path, chưa chứng minh toàn LAN OK |
| TCP/TLS OK, gRPC DEADLINE_EXCEEDED | Cần tracing L7/dependencies, không mặc định NAT |
| Một capture không thấy SYN | Cần kiểm đúng interface, BPF trước/sau NAT, time window, drops/offload |

### Bài A — Xây lại 5-tuple qua SNAT/PAT

**Đề:** A `10.10.1.25:52000` gọi B `10.20.2.80:443/TCP`. Gateway A dịch source thành `172.30.10.25:61000`. Viết request ở server, reply của server và reply sau reverse NAT về A.

**Đáp án:**

~~~text
Original A → gateway:
  10.10.1.25:52000 → 10.20.2.80:443

Translated request B sees:
  172.30.10.25:61000 → 10.20.2.80:443

Server B reply:
  10.20.2.80:443 → 172.30.10.25:61000

After reverse NAT at gateway A:
  10.20.2.80:443 → 10.10.1.25:52000
~~~

Nếu cloud không route được `172.30.10.25` về VPN, reverse NAT không có cơ hội xảy ra. Nếu gateway A đã failover mà mapping không sync, reply cũng có thể bị drop sau khi tới site A.

### Bài B — BGP Established nhưng return route bị thiếu

**Đề:** VPN BGP neighbor đã Established. On-prem SNAT `10.10.0.0/16` sang `172.30.10.0/24`. Cloud chỉ learned `10.10.0.0/16`. Server thấy source `172.30.10.25` và SYN-ACK không về A. Có nên đổi default route cloud thành tunnel không?

**Đáp án:** **Không nên dựa vào đó.** Cần route effective cho **translated source prefix `172.30.10.0/24`** qua VPN, phù hợp selectors/firewall. Kiểm advertised/received/accepted prefixes ở BGP, import/propagation vào đúng cloud subnet route table và snapshot route to `172.30.10.25`. Đổi default route có blast radius rất lớn và có thể vi phạm egress policy; chỉ đề xuất prefix route có kiểm soát sau khi xác minh.

### Bài C — NACL stateless và reply ephemeral port

**Đề:** Client TCP `10.10.1.25:54000` tới server `10.20.2.80:443`. SG/backend firewall stateful allow inbound TCP/443; cloud subnet stateless ACL inbound allow destination port 443 và outbound chỉ allow destination port 443. Server đã gửi SYN-ACK.

**Đáp án:** SYN-ACK trả về `10.10.1.25:54000` nên **outbound ACL cần xét destination port 54000** trên đúng source/destination CIDR, protocol và rule priority. SG stateful không làm NACL thành stateful. Nếu có SNAT/PAT, dùng **translated** ephemeral port trên chặng xét rule. Chỉ đề xuất mở range cần thiết theo thiết kế và phê duyệt, không mở all-all.

### Bài D — Return bypass sau DNAT

**Đề:** A gọi virtual `172.31.20.80:443`; cloud gateway DNAT thành real `10.20.2.80:8443`. Server có route trả A qua một cloud NAT khác không giữ DNAT state. A không nhận SYN-ACK.

**Đáp án:** Reply phải đi qua **đường có reverse DNAT/NAT state tương ứng** để client thấy nguồn `172.31.20.80:443`. Kiểm backend return FIB và source/destination 5-tuples trên server/gateways, HA session sync nếu có. Không sửa bằng cách mở thêm cổng TCP/8443 trên Internet public hoặc đổi hostname TLS.

### Bài E — CIDR overlap và hai loại địa chỉ ảo

**Đề:** Office A và Cloud B đều dùng `10.10.0.0/16`. Office app là `10.10.1.25`; API trong cloud thật sự là `10.10.2.80`. Thiết kế NAT cung cấp virtual source `172.30.10.25` và virtual destination `172.31.20.80`. A nên gọi địa chỉ nào, và server B nên nhận source nào?

**Đáp án:** Với thiết kế minh họa, A gọi **virtual destination `172.31.20.80`**, không gọi real IP có thể bị coi là local. Gateway(s) phải tạo mapping **source `10.10.1.25→172.30.10.25`** và **destination `172.31.20.80→10.10.2.80`**, nên B nhận source `172.30.10.25`. Reply phải đi ngược qua đúng NAT states, route tới virtual prefixes và crypto selectors tương ứng. Không đủ nếu chỉ SNAT A nhưng destination vẫn trùng local CIDR của office.

### Bài F — IKE UP nhưng dữ liệu ứng dụng không tới

**Đề:** Monitor hiển thị IKE established; `tcpdump` ngoài WAN A thấy UDP/500 keepalive và UDP/4500 data, ở WAN B thấy UDP/500 nhưng không có UDP/4500 data trong cửa sổ thử. B không có inner SYN.

**Đáp án:** Cần điều tra **underlay firewall/ACL/NAT mapping/UDP4500 path**, peer IP/ports và packet capture completeness; cũng kiểm tunnel MTU nếu data packets lớn. IKE control traffic thành công **không chứng minh** ESP/NAT-T data delivery. Không reset tunnels hoặc mở UDP/4500 từ mọi Internet source theo phỏng đoán; chỉ kiểm peers và policy liên quan.

### Bài G — HA failover và stateful NAT mapping

**Đề:** Tunnel A chủ động chuyển F1→F2. Ứng dụng mở TCP mới thành công, nhưng các phiên TCP đã tồn tại trước failover đều timeout; peer SA và route đã hồi phục. Có thể kết luận cloud policy deny toàn bộ traffic không?

**Đáp án:** **Không.** Flow mới hoạt động là phản chứng mạnh với giả thuyết deny toàn bộ. Ưu tiên xem **NAT/conntrack state synchronization**: F2 có mapping original/reply của sessions cũ hay không; return path có qua F2 không; app có reconnect không. Chính sách HA có thể chấp nhận ngắt phiên cũ rồi phục hồi phiên mới, nhưng cần đo tác động và thiết kế retry an toàn, không reset toàn mạng.

### Bài H — TCP nhỏ tốt nhưng gRPC lớn lỗi

**Đề:** A gọi API B qua IPsec. TCP SYN/SYN-ACK hoàn tất; healthcheck HTTP/200. Một response gRPC lớn bị retransmission; link WAN NIC MTU 1500, VPN thêm outer overhead mà tunnel MTU chưa được xác minh. Người trực ca muốn sửa firewall TCP/443.

**Đáp án:** Không có bằng chứng firewall TCP/443 chặn toàn bộ traffic. Kiểm **inner vs outer packet sizes, underlay path MTU, MSS, ICMPv4 Fragmentation Needed hoặc ICMPv6 PTB, ESP/NAT-T encapsulation và packet capture hai node**. Đồng thời loại trừ HTTP/2 flow control/DB processing; nếu TCP ACK/retransmit không bất thường, không quy MTU. **MSS clamp không sửa mọi UDP/QUIC traffic.**

### Bài I — Gateway tự gọi được nhưng client LAN fail

**Đề:** Kỹ thuật viên SSH vào VPN gateway A và `curl https://api.partner.example.test` thành công. Client LAN `10.10.1.25` dùng cùng URL lại timeout. Tunnel status UP. Có phải app client lỗi?

**Đáp án:** **Chưa có bằng chứng.** Gateway-originated flow có **source IP/zone/routing/firewall chain khác forwarded LAN traffic**; có thể không dùng SNAT/crypto selector tương tự. Cần ghi source 5-tuple của hai phép, client route/PBR, gateway LAN ingress/firewall, NAT match/translation và return route cho **client translated source**. Chỉ kết luận app client khi đã chứng minh data path/transport đến đúng backend hoạt động và client app logs cho lỗi cụ thể.

### Bài J — Chứng minh lỗi đã sửa mà không làm lỏng bảo mật

**Đề:** Owner đã phê duyệt sửa route cloud cho `172.30.10.0/24` vào VPN, không sửa firewall rộng hơn. Các phép đo cần làm để xác minh tình huống Ca A được xử lý?

**Đáp án:**

1. Đọc effective route trên backend subnet/attachment: `172.30.10.25` chọn VPN đúng, không bị prefix cụ thể hơn override.
2. So Client A original SYN với gateway A translated SYN, server B nhận đúng source **`172.30.10.25`** và phản hồi tới port dịch.
3. Quan sát SYN-ACK trở lại gateway giữ NAT mapping, reverse NAT tới `10.10.1.25:originalPort`.
4. Kiểm TCP handshake, TLS hostname/CA và HTTP/gRPC nghiệp vụ từ **đúng client LAN đã gặp lỗi**.
5. Kiểm deny/allow security rules vẫn đúng với các nguồn **không được phép**, không leak routes hoặc mở CIDR ngoài thiết kế.
6. Theo dõi new sessions, failover/long-lived sessions nếu liên quan, error rate/p95 và rollback readiness.

Một test TCP thành công tại gateway A **không thay thế** phép đo từ client LAN; một route table hợp lệ không thay thế capture/transaction ứng dụng.

## 20. Mẫu biên bản, tiêu chuẩn kết luận và ghi nhớ

### 20.1. Mẫu biên bản sự cố VPN hybrid

~~~text
Incident ID, người điều tra, thời gian và timezone:
Triệu chứng nguyên văn, business transaction, error rate, p95/p99:
Source endpoint name, OS, LAN IP, actual source port/protocol:
DNS FQDN, resolver, real/virtual destination IP và port:
On-prem site/VRF, gateway A, active HA node, LAN/WAN/VTI interfaces:
Cloud account/project/subscription, region, VPN connection/tunnel IDs:
Gateway B, VPC/VNet subnet/NIC/ENI, backend server/private IP:
Inner original 5-tuple:
Inner translated 5-tuple tại từng NAT stage:
Outer VPN peer tuple trước/sau outer NAT-T mapping:
No-NAT / SNAT / PAT / DNAT / twice NAT rule, zone và rule hits:
NAT session mapping, timeout, original/reply tuples, state ownership:
Route/PBR/VRF chiều đi tới real/virtual destination:
IPsec Child SA selectors, established state, SPI và counters (redacted):
BGP advertised/learned/selected/propagated prefixes, effective FIB:
Cloud subnet effective route tới source thực server nhìn thấy:
Firewall/ACL SG/NSG/NACL rules, both directions, ephemeral ports:
Backend OS/container process listener, target protocol/port:
Reverse route, asymmetric flow/HA session synchronization nếu có:
PMTU/MSS, IPv4 ICMP Fragmentation Needed, IPv6 PTB nếu liên quan:
Packet capture A-client, A-NAT/VTI, A/B outer, B-decrypt, server:
TCP SYN/SYN-ACK/RST/ACK, retransmits, UDP datagrams và ICMP error:
Flow logs/NAT logs/SA counters, sampling/coverage/time window:
TLS hostname/SNI/certificate và HTTP/gRPC response/request ID:
Giới hạn: capture drops, offload, clocks skew, thiếu quyền/tool:
Điều đã chứng minh (fact) và nguồn/timestamp tương ứng:
Giả thuyết, bằng chứng phản chứng và điều chưa thể xác minh:
Phép kiểm tiếp theo được phép, chủ sở hữu, tác động dự kiến:
Thay đổi có phê duyệt, phạm vi ảnh hưởng, rollback:
Sau thay đổi: A→B and reply, TCP/TLS/HTTP, UDP/size/IPv6 nếu liên quan:
Theo dõi session resilience, failover, route stability, security policy:
~~~

### 20.2. Ví dụ bảng timeline cho một lỗi mất đường về

| Thời điểm giả định | Điểm quan sát | Bằng chứng | Giới hạn kết luận |
| --- | --- | --- | --- |
| **10:00:00.000** | Client A | SYN `10.10.1.25:52000 → 10.20.2.80:443` | A cố kết nối, chưa biết packet đến B |
| **10:00:00.010** | Gateway A/NAT | SNAT thành `172.30.10.25:61000` | NAT mapping đã áp theo log/flow |
| **10:00:00.035** | Gateway B sau decrypt | SYN source `172.30.10.25` | Inner packet đi qua tunnel trong một chiều |
| **10:00:00.045** | Server B | SYN vào và SYN-ACK phát | Server đã cố trả lời |
| **10:00:00.060** | Cloud route analysis | Không có effective route VPN cho `172.30.10.0/24` | Giả thuyết missing return prefix có căn cứ |
| **10:00:03.000** | Client A | Connect timeout | A không hoàn tất TCP trong cửa sổ công cụ |

**Không trừ trực tiếp timestamps giữa các node** để đo độ trễ một chiều nếu clocks chưa đồng bộ. Route analysis là **snapshot cấu hình**, không tự là packet trace; muốn kết luận root cause mạnh hơn cần kiểm route thực, SYN-ACK ở cloud egress, ACL/log tại điểm mất và phản chứng đường khác.

### 20.3. Tiêu chuẩn đóng sự cố

Một incident chỉ nên được coi là **đã khắc phục về mặt kỹ thuật** khi:

1. **Source và destination đúng thực tế:** client LAN, real/virtual FQDN/IP, port và protocol, không chỉ phép test tự phát từ gateway.
2. **NAT được ghép cả chiều:** original/translated tuple, session state, reverse NAT và thiết bị giữ state phù hợp.
3. **Route hai chiều khớp:** route tới đích chiều đi và route tới **source server nhìn thấy** ở chiều về, tính cả effective cloud route/BGP/PBR/VRF.
4. **IPsec data plane và policy khớp:** Child SA selectors/mode, packet/counters liên quan, outer ESP/NAT-T theo đúng peer, không chỉ IKE UP.
5. **Firewall rule đúng scope:** đúng zone/source/dst/port/protocol, stateless replies/ephemeral và HA state, không mở all-all.
6. **L4/L7 hoạt động:** TCP/UDP flow và TLS/HTTP/gRPC business transaction đáp ứng từ đúng nguồn; size-dependent traffic nếu lỗi từng bị PMTU.
7. **Độ ổn định và bảo mật vẫn tốt:** new + long-lived sessions, failover/route convergence nếu liên quan, error rate và latency; không rò rỉ CIDR, không vô tình cho nguồn chưa được phép.
8. **Giới hạn minh bạch:** những thiết bị/log không đọc được phải được ghi rõ; không tuyên bố «end-to-end verified» khi mới đọc route/SA snapshot.

### 20.4. Điều cần ghi nhớ

**VPN tunnel UP không đồng nghĩa ứng dụng được kết nối.** IKE, Child SA và BGP là những lớp điều khiển/định tuyến khác với TCP/gRPC data plane. Một packet có thể **đi đúng tunnel** nhưng không tới server vì firewall hoặc DNAT, hay đến server nhưng reply không quay về vì route/source sau SNAT không được quảng bá, stateless ACL chặn ephemeral port hoặc HA mất NAT state.

**Luôn theo dõi bốn cặp dữ kiện:** *(1)* địa chỉ nguồn/đích **trước NAT**, *(2)* 5-tuple **sau NAT** mà server nhìn thấy, *(3)* **route/crypto selector và firewall** theo từng chiều, *(4)* **SYN/SYN-ACK hoặc response** được ghi tại các chặng. Đừng nhầm outer VPN peer NAT-T với inner application NAT; đừng suy NAT luôn diễn ra trước crypto ở mọi thiết bị; đừng cho một BGP adjacency UP thay thế việc kiểm prefix thực được cài vào FIB.

Với một lỗi VPN hybrid, đường điều tra đáng tin cậy là **xác minh source/destination và DNS → route/PBR/VRF chiều đi → original/translated NAT tuple → IPsec selectors/outer tunnel → firewall và backend listener → route về source sau NAT → reverse NAT/state → TCP/TLS/HTTP/gRPC và PMTU khi cần → kiểm phản chứng → thay đổi có phê duyệt và đo lại**. Khi chưa có evidence cùng flow và thời điểm, **không reset tunnel, mở firewall, flush conntrack, đổi NAT pool hoặc thêm route theo phỏng đoán**.
