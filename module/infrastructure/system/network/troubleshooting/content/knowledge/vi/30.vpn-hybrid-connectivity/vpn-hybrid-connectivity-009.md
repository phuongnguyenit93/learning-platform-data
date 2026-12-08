# Kiểm chứng failover mà không làm sai tuyến hoặc mất kết nối đang giữ trạng thái

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định **phạm vi cần bảo vệ** khi chuyển đường giữa VPN/tunnel, gateway, kết nối WAN, BGP peers và các điểm thực thi chính sách trên môi trường lai (on-premises ↔ cloud).
- Phân biệt **control-plane failover** (IKE/IPsec, BGP/BFD, tunnel health, route withdrawal) với **data-plane failover** (packet thực sự chuyển tuyến, NAT/conntrack/firewall cho phép, server phản hồi) và **phục hồi ứng dụng**.
- Thiết kế phép kiểm chứng **không gây gián đoạn ngoài ý muốn**: baseline thụ động, đối chứng từng nguồn–đích, quan sát trên hai tunnel, canary được phép, cửa sổ đổi đường và tiêu chí rollback.
- Dùng route tables, VRF/PBR, longest-prefix match, BGP attributes, ECMP, next-hop reachability và đường đi chiều về để phát hiện **tuyến đúng trên giấy nhưng packet thực bị blackhole**.
- Phân biệt **kết nối mới sau failover** với **kết nối TCP/TLS/HTTP/2/gRPC/UDP đã giữ trạng thái**; giải thích khi nào established flow có thể sống sót và khi nào chắc chắn phải reconnect.
- Kiểm chứng **source IP/port, NAT translation, conntrack/firewall session table, IPsec Security Associations, tunnel interfaces** qua các chặng, kể cả trường hợp failover làm đổi egress public IP hoặc gây asymmetric routing.
- Đo **thời gian phát hiện–rút tuyến–hội tụ–khôi phục gói–khôi phục ứng dụng**, packet loss, retransmission, p95/p99 latency và mức ảnh hưởng tới phiên dài; không đồng nhất “BGP Established” với thành công end-to-end.
- Viết biên bản có **giả thuyết, dữ liệu đã quan sát, điều chưa chứng minh, expected/actual paths, acceptance criteria, owner và rollback**, không tự tắt tunnel, đổi BGP local preference hoặc flush conntrack để thử trên production.

Bài thuộc chương **VPN và kết nối lai** của mô-đun **NETWORK_TROUBLESHOOTING**: thực hành chẩn đoán mạng dựa trên triệu chứng, phạm vi ảnh hưởng, DNS/IP/routing/TCP/TLS/HTTP, đo đạc, gói tin và log thay vì thay đổi cấu hình theo phỏng đoán.

> **An toàn là ràng buộc kỹ thuật:** Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32` và các hostname `api.partner.example.test`, `svc.corp.example.test` chỉ mang tính tài liệu. Những lệnh đánh dấu “read-only” chỉ đọc cấu hình/trạng thái, nhưng có thể yêu cầu quyền đọc nhạy cảm. Lệnh `ping`, `curl`, TCP probe, traceroute và packet capture vẫn tạo traffic/thu dữ liệu; phải được phê duyệt theo môi trường. **Không tắt tunnel, shutdown BGP, sửa route/PBR/metrics, thay NAT, vô hiệu hóa firewall, restart gateway hoặc xóa session table** trên production để làm failover test nếu thiếu change plan, phạm vi kiểm soát, người phê duyệt và rollback.

## 1. Định nghĩa failover trước khi kiểm thử

### 1.1. “Chuyển đường thành công” có ít nhất bốn lớp

~~~text
        Đầu vào / Phát hiện             Điều khiển
      ┌───────────────────────┐    ┌────────────────────────────┐
      │ WAN/link down?        │    │ IKE/IPsec DPD / BFD / BGP  │
      │ Gateway unreachable?  │───►│ Route withdrawn/changed?   │
      │ Service unhealthy?    │    │ Forwarding next hop valid? │
      └───────────────────────┘    └────────────┬───────────────┘
                                               │
                                   Chuyển dataplane và chính sách
                                               ▼
                                 ┌─────────────────────────────┐
                                 │ Tunnel B carried packets?   │
                                 │ ACL, VRF, NAT, state, reply?│
                                 └────────────┬────────────────┘
                                              │
                                      Phục hồi ứng dụng
                                              ▼
                                 ┌─────────────────────────────┐
                                 │ New TCP/TLS session OK?     │
                                 │ Existing session survives?  │
                                 │ HTTP/gRPC business SLO OK?  │
                                 └─────────────────────────────┘
~~~

Cần đánh dấu từng tầng độc lập:

1. **Tunnel/session availability:** IKEv2 SA, CHILD_SA/IPsec SAs và counters tồn tại; trạng thái `UP` chưa có nghĩa mọi traffic selector/prefix hoạt động.
2. **Route convergence:** routes BGP/static/track/SD-WAN chuyển next hop đúng trong **RIB** và thật sự được cài vào **FIB**/hardware.
3. **Data-plane recovery:** packet của **đúng flow/VRF/source** đi qua tunnel dự phòng, return path hợp lệ, ACL/firewall/NAT không drop.
4. **Service recovery:** client tạo kết nối và request trả kết quả hợp lệ; phiên đang mở có bị reset/reconnect không? gRPC/TLS/HTTP errors có trở lại baseline không?

Bài học chỉ xem failover **đã được kiểm chứng** khi tiêu chí đã định trước đạt ở tầng tương ứng. Đường dự phòng hoạt động với một TCP probe không chứng minh mọi ứng dụng hoặc mọi phiên đã giữ trạng thái không bị ảnh hưởng.

### 1.2. Ba đối tượng cần đo riêng

| Đối tượng | Cách kiểm chứng | Giới hạn của phép đo |
| --- | --- | --- |
| **Traffic mới** | TCP connect mới và HTTPS read-only từ nguồn được phê duyệt | Không cho biết session tồn tại trước đó có sống sót không |
| **Traffic đang duy trì** | Long-lived TCP/HTTP2/gRPC/SSH hoặc UDP session lab có sequence/timestamps | Nếu ứng dụng tự reconnect, service có thể “OK” dù transport session cũ đã chết |
| **Chiều phản hồi** | Packet capture hai phía, session/conntrack/NAT mapping, remote logs | Outbound `PASS` trên edge không chứng minh reply tới đúng client |

Một client có retry/reconnect che lỗi có thể tạo ra một **phiên mới** sau failover. Phải phân biệt việc **giữ nguyên 5-tuple và TCP state** với “ứng dụng tự khôi phục thành công”.

### 1.3. Các loại failover không tương đương

| Cơ chế | Thứ được chuyển | Rủi ro thường gặp |
| --- | --- | --- |
| Primary WAN mất carrier | Physical uplink/gateway path | BGP/DPD phát hiện chậm, route vẫn tồn tại |
| IPsec tunnel A down, tunnel B up | Encrypted tunnel / forwarding path | SA/traffic selectors khác, route stale, NAT state không chuyển |
| BGP peer A rớt | Route choice/next hop | BGP vẫn quảng bá route qua path blackhole, hold timer/BFD sai |
| Gateway HA active→standby | Thiết bị và forwarding/session state | Không đồng bộ conntrack/NAT, failover source IP/ARP/MAC |
| Active-active/ECMP hash thay đổi | Per-flow path distribution | Stateful firewall nhìn lệch chiều, existing flows rehash |
| Cloud VPN gateway/zone failover | Cloud route/gateway node/tunnel | Route-table/subnet khác nhau, cloud NAT/allowlist/SG khác |
| SD-WAN policy failover | Traffic steering theo ứng dụng/SLA | PBR/overlay next hop thắng static route nhưng source/return sai |
| DNS-based service failover | Destination IP/endpoint cho **new resolution** | Existing TCP không tự đổi đích, DNS cache/TTL, TLS identity |
| Application/LB failover | Endpoint server/connection upstream | Session affinity, application state, DB transactions không chuyển |

**Không dùng cùng một bộ acceptance criteria cho tất cả.** Nếu nhà cung cấp chỉ đảm bảo *new flows recover*, yêu cầu “mọi TCP connection được giữ nguyên” có thể bất khả thi khi public source address hay NAT identity đổi.

## 2. Topology giả định để học cách đối chiếu

### 2.1. On-premises ↔ cloud qua hai IPsec tunnels

~~~text
Site A / On-prem                                      Cloud VPC/VNet
┌───────────────────────┐                        ┌─────────────────────┐
│ Client 192.0.2.20     │                        │ App 10.40.5.20:443  │
│                       │                        │                     │
│ LAN / VRF=PROD         │                        │ private routing     │
└──────────┬────────────┘                        └──────────┬──────────┘
           │                                                │
    On-prem edge firewall/router                      Cloud VPN gateway
           │                                                │
   ┌───────┴──────────┐                            ┌────────┴─────────┐
   │ Tunnel A PRIMARY │══════ IPsec via WAN1 ══════│ Tunnel A peer    │
   │ Tunnel B BACKUP  │══════ IPsec via WAN2 ══════│ Tunnel B peer    │
   └──────────────────┘                            └──────────────────┘

         Outer/public IPs: WAN/IPsec endpoint addresses
         Inner/private IPs: client ↔ cloud application
         BGP peers: inside tunnel interfaces (ví dụ)
         Routes: may prefer A; B may be standby or ECMP
~~~

**Chỉ là mô hình khái niệm:** Các dải IP minh họa không phải gán địa chỉ triển khai thật. Hai tunnels có thể cùng physical WAN, hai cloud gateways, hai ISPs, hai regions, hai VRFs hoặc BGP/static mix. Nếu cả hai tunnels chung một uplink/ISP/cloud zone thì không bảo vệ khỏi lỗi chung tại điểm đó.

### 2.2. Kỳ vọng khi chuyển A → B

Trước sự kiện:

~~~text
Forward:
Client 192.0.2.20 → gateway A → Tunnel A → cloud 10.40.5.20:443

Return:
Cloud 10.40.5.20 → Tunnel A → gateway A → Client 192.0.2.20
~~~

Sau failover được thiết kế đối xứng:

~~~text
Forward:
Client 192.0.2.20 → gateway B / Tunnel B → cloud 10.40.5.20:443

Return:
Cloud 10.40.5.20 → Tunnel B → gateway B → Client 192.0.2.20
~~~

Nếu gateway stateful **không đồng bộ connection state/NAT** giữa A và B, các phiên TCP cũ có thể mất ngay cả khi new connections trên B hoạt động. Nếu cloud chọn return qua A còn forward đi B, stateful firewall/NAT có thể drop, hoặc routing tạo blackhole. Cần kiểm chứng **cả hai hướng**, không chỉ route phía on-prem.

### 2.3. Bảng kỳ vọng tuyến và phạm vi

| Field | Baseline qua A | Kỳ vọng khi A mất | Điều phải xác minh |
| --- | --- | --- | --- |
| Source IP/cidr | `192.0.2.20/32` / on-prem prefixes | **Không đổi** nếu thiết kế giữ identity | SNAT có xảy ra ở gateway hay không |
| Destination | `10.40.5.20:443` | Giữ đúng đích/port | Cùng DNS A/AAAA, không chuyển sang public endpoint vô tình |
| Inner forward path | Tunnel A | Tunnel B | FIB/VRF/PBR thực và packet capture |
| Inner return path | Tunnel A | Tunnel B hoặc đường được chứng minh stateful hợp lệ | Cloud route và firewall session |
| Outer tunnel endpoints | WAN1/cloud peer A | WAN2/cloud peer B | Source public IP, NAT-T/ESP reachability |
| BGP best path | Peer A (ví dụ) | Peer B | RIB/FIB, next hop, advertisements cả hai phía |
| SA/IPsec selectors | Match internal prefixes | Match tương đương ở B | Encapsulated packet counters, drops/rekey |
| Existing session | TCP ESTABLISHED qua A | Survive **hoặc** reconnect theo SLO đã chọn | 5-tuple/TCP seq, conntrack, application errors |
| New session | TCP/TLS/HTTPS PASS | TCP/TLS/HTTPS PASS | Đúng source/VRF, không chỉ probe router |
| Recovery | A preferred | Failback có kiểm soát | Route flap, NAT/state, reverse path |

Không đặt “existing session MUST survive” trước khi biết được thiết kế có đồng bộ state và giữ nguyên 5-tuple không; nó là một **yêu cầu kiến trúc**, không phải kết quả tất yếu của hai tunnels.

## 3. Phân biệt BGP, IKE/IPsec, DPD, BFD và thực tế gói tin

### 3.1. IPsec SA `UP` chứng minh điều gì?

Trong mô hình IKEv2/IPsec:

- **IKE_SA:** trao đổi và quản lý bảo mật/control channel; trạng thái này không chứng minh ứng dụng có route đúng.
- **CHILD_SA/IPsec SA:** bảo vệ traffic selectors/prefix/transport tương ứng; bytes/packets in/out giúp thấy có dữ liệu.
- **DPD (Dead Peer Detection):** cơ chế phát hiện peer không còn phản hồi; khoảng thời gian và hành vi khác theo vendor/config.
- **NAT-T/UDP 4500** có thể được dùng khi NAT traversal; một số thiết kế dùng ESP/IP protocol 50 (hoặc xử lý qua hạ tầng khác).
- **Rekey/SA lifetime:** có thể làm counter reset/SA đổi ID; không mặc định đó là tunnel flap.

Một SA `INSTALLED/UP` nhưng bytes outbound không tăng cho đúng flow có thể do route/PBR không chọn tunnel, traffic selector không match, firewall deny hoặc đơn giản không có traffic trong cửa sổ. Phải tạo/quan sát flow được phép và xem counters **theo delta và chiều**.

### 3.2. BGP Established chưa đủ cho dataplane

BGP session có thể Established nhưng:

1. Prefix `10.40.0.0/16` chưa được nhận/quảng bá vì route policy/filter.
2. Prefix đã vào **Adj-RIB-In** nhưng không là best path trong Loc-RIB.
3. Best route có next hop unresolved hoặc không được cài FIB.
4. Một **more-specific route** `10.40.5.0/24` qua đường xấu thắng aggregate `/16` qua backup.
5. VRF/route leak/PBR steering khiến application flow đi đường khác route default.
6. Return route cloud vẫn ưu tiên tunnel A.
7. ACL, IPsec SA/selector hoặc stateful firewall drop dù forwarding chọn B.

Do đó khi peer B còn Established, bằng chứng cần là **route cho đúng destination/source/VRF đã được chọn và packet hai chiều qua B**.

### 3.3. BFD và BGP failover không đồng nghĩa nhau

**BFD** có thể giúp phát hiện lỗi dataplane/path nhanh hơn hold timer BGP tùy hỗ trợ và cấu hình. Nhưng:

- BFD có thể được đặt trên session/tunnel khác, không kiểm tra application route cụ thể.
- Timer quá hung hăng có thể tạo **false positives** khi CPU/load/underlay jitter tăng, gây BGP flap.
- Đổi BFD detect multiplier/interval làm thay đổi sự ổn định mạng; cần thiết kế và approval.
- BFD up không đảm bảo VPN traffic selectors, NAT/firewall hay server response đều đúng.

Không tự đặt BFD 50ms trên Internet/VPN để “failover nhanh nhất”; cân nhắc jitter, SLA và thiết bị.

### 3.4. Quảng bá route và lựa chọn route ở hai đầu

Một tunnel backup có thể đã nhận route bên on-prem nhưng phía cloud **không** học/ưu tiên đường về. Ví dụ:

~~~text
On-prem to 10.40.5.20:
  RIB: 10.40.0.0/16 via Tunnel B  ← ĐÚNG sau failover

Cloud to 192.0.2.20:
  RIB: 192.0.2.0/24 via Tunnel A  ← SAI vì Tunnel A blackhole

TCP:
  SYN đi qua B, SYN-ACK đi về A -> client timeout
~~~

Đo cả **cloud→on-prem** route table, BGP peer advertisements, security state và packet counters. Với cloud managed gateway, quyền và visibility khác nhau; nếu không có quyền, nhờ cloud network owner xuất route/flow logs theo timestamp thay vì đoán.

### 3.5. BGP Graceful Restart, stale route và blackhole

Một số thiết kế bật BGP graceful restart để giữ routes tạm thời khi control session flap. Điều này có thể có ích khi forwarding còn hoạt động, nhưng nếu tunnel thực mất data plane thì **stale route có thể giữ đường blackhole** cho đến khi control plane hết thời gian giữ route.

Khi đo convergence cần xem:

- BGP session down/up time.
- Route withdrawal/update receive time.
- Best-path/FIB install time.
- Dữ liệu gói thực bắt đầu đi B và reply quay về.
- Graceful restart/stale routes và next-hop tracking.
- ECMP/PBR static routes có còn giữ A không.

Không chỉnh timer hold/GR theo phỏng đoán để “bớt packet loss”; kiểm chứng data plane first.

### 3.6. ECMP không phải standby

Nếu cả A/B cùng chi phí và ECMP enabled, nhiều flows có thể đã phân bố lên cả hai tunnels **ngay trước failover**. Một flow 5-tuple thường được hash vào một đường; failover có thể làm rehash các flows đang sống. Không dùng một lần `traceroute` rồi kết luận toàn bộ ECMP đi A.

Cần xác định: per-flow/per-packet hashing, hash inputs, ECMP group membership, firewall state per path, có hỗ trợ symmetric hashing không, và khi xóa A thì những flows trên A chuyển B như thế nào. **Active-active HA và hot-standby HA có kỳ vọng session continuity khác nhau**.

## 4. Route correctness: đi đúng VRF/source/đích, không phải chỉ default route

### 4.1. Longest-prefix match trước metric

Giả sử on-prem có:

~~~text
10.40.0.0/16   via Tunnel B   metric 50
10.40.5.0/24   via Tunnel A   metric 1000
0.0.0.0/0      via WAN        metric 10
~~~

Traffic tới `10.40.5.20` sẽ ưu tiên **`10.40.5.0/24` qua Tunnel A** do prefix cụ thể hơn, dù A có metric cao. Đây là lỗi phổ biến khi sau failover tuyến aggregate sang backup đã tốt, nhưng một static/more-specific route qua primary vẫn tồn tại và blackhole.

Để kiểm chứng phải xem **lookup cho IP đích thật** và prefix lengths, không chỉ kiểm tra default route hay BGP peer status.

### 4.2. Policy-Based Routing có thể thắng dự đoán từ main route table

Routing trên Linux/các gateway/SD-WAN có thể chịu:

- VRF/route domains hoặc multiple routing tables.
- Source-based `ip rule`, fwmark, DSCP/port/application classification.
- Static track routes, SLA probes/SD-WAN priority, local preference/MED/communities.
- NAT pre/post routing, FIB next hop, firewall zones.
- Source interface binding của ứng dụng.

Một `show route 10.40.5.20` ở **VRF default** không chứng minh service trong **VRF PROD** dùng route đó. Phải ghi **nguồn, đích, protocol/port, VRF/table, interface và direction**.

### 4.3. Trả lời bốn câu hỏi về route

| Câu hỏi | Điều cần ghi |
| --- | --- |
| Nguồn cụ thể nào? | Client IP/port, interface, VRF/source prefix, có NAT không |
| Đích cụ thể nào? | DNS A/AAAA, IP/port thực của socket |
| Lookup ra next hop nào? | Longest prefix, policy rule, BGP best path, FIB route, interface |
| Reverse lookup trả về đâu? | Route của phía cloud/server tới nguồn **sau NAT**, firewall/HA state |

Nếu bên cloud chỉ có route về IP on-prem gốc nhưng client source đã bị NAT thành `198.51.100.10`, cần kiểm tra route về **địa chỉ thực sau translation**. Nếu một VPN tunnel không mang prefix SNAT hoặc NAT ngoài, reply có thể ra Internet/default route.

### 4.4. Split tunnel vs full tunnel

Một VPN client/branch có thể chỉ route internal prefixes qua VPN (**split tunnel**); Internet traffic theo ISP default. Full tunnel có thể route default hoặc dùng các prefix `0.0.0.0/1` và `128.0.0.0/1` cụ thể hơn, hoặc policy khác. IPv6 có route/policy riêng.

Do vậy khi “chuyển VPN dự phòng thành công” cần test **cả đích nội bộ và đích Internet đại diện** theo kỳ vọng thiết kế, tránh để route mặc định đột nhiên hút cả traffic Internet qua backup:

~~~text
Intended:
  10.40.0.0/16 -> VPN B
  0.0.0.0/0    -> ISP local

Unexpected:
  0.0.0.0/0    -> VPN B  (hoặc 0/1 + 128/1)
  -> Internet egress đổi IP/policy, MTU/proxy/TLS có thể khác
~~~

Không coi VPN route về `0.0.0.0/0` là tốt/xấu tuyệt đối; phải so với yêu cầu công bố trước sự kiện.

### 4.5. SNAT egress identity là một phần của route correctness

Giả sử partner chỉ allow public source `198.51.100.72`. Sau failover, new flows ra qua gateway B dùng `198.51.100.73`. Route có thể đúng và HTTPS tới một website công cộng PASS, nhưng partner API trả timeout/403 vì source IP không được allow.

**Kiểm chứng:**

1. Đọc NAT rule/pool theo interface, zone, VRF và failover path.
2. Dùng session/NAT logs để thấy source IP/port thực của **đúng flow**.
3. Đối chiếu partner flow/firewall/access logs và allowlist.
4. Nếu có proxy, partner thấy public IP **proxy**, không trực tiếp tunnel gateway.
5. So connections cũ/new: có thể NAT mapping cũ không còn khi đổi gateway.

Không tự thêm IP mới vào allowlist hoặc dùng một endpoint công cộng “check my IP” không được phép; nguồn evidence phù hợp là gateway NAT telemetry và đối tác.

## 5. Giữ phiên đang có trạng thái: yếu tố quyết định

### 5.1. TCP established connection cần gì để sống sót?

Một TCP flow được xác định bởi 5-tuple (source IP, source port, destination IP, destination port, protocol). Để **tiếp tục cùng transport session** sau failover, ít nhất cần:

- Hai endpoints vẫn nhận traffic của cùng 5-tuple/sequence windows.
- Source/destination identity từ góc nhìn endpoints **không đổi ngoài khả năng phục hồi TCP của ứng dụng**.
- Route hai chiều qua path B đúng, đủ MTU/bandwidth/latency cho retransmissions.
- Stateful firewall/conntrack/NAT mapping cần thiết vẫn có hiệu lực hoặc được **đồng bộ** giữa HA devices.
- IPsec SA/policy của path B có thể mang inner packet và không bị anti-replay/sequence/state mismatch.
- Thời gian gián đoạn dưới ngưỡng khiến endpoint/app/LB timeout, và TCP có thể retransmit thành công.
- Không có proxy/LB terminate connection phải chuyển app/session state theo cơ chế riêng.

Không phải mọi điều kiện đều do VPN HA cung cấp. **Hai tunnels UP và BGP fast converge không tự giữ được TCP sessions** nếu đi qua firewall/NAT gateway khác không có connection-state sync.

### 5.2. Một phép test thành công không đủ

~~~text
T=0    Existing TCP connection C1: Client:50010 -> App:443 qua A
T=5    Tunnel A mất/được rút tuyến
T=7    New TCP connection C2 qua B -> HTTPS 200
T=7    C1 bị reset vì state không có ở gateway B
~~~

Trong ví dụ, **new connection recovery = PASS**, **session continuity = FAIL**. Nếu người dùng chỉ reload trang, ứng dụng có thể tự tạo C2 và che việc C1 đã chết. Phải đo bằng **long-lived TCP stream với sequence/correlation**, không chỉ lệnh `curl` đơn lẻ sau sự kiện.

### 5.3. NAT/conntrack state theo 5-tuple và direction

~~~text
Trước failover qua gateway A:
  Client 192.0.2.20:50010 -> Cloud 10.40.5.20:443
    NAT A (nếu có): src 10.90.0.2:62001
    Session A: forward+reverse tuple, TCP ESTABLISHED

Sau chuyển gateway B không sync state:
  Packet từ Client:50010 đi gateway B
    NAT B: có thể dịch src khác/port khác
    Session B: không thấy SYN đầu hoặc không có mapping reverse
    Stateful firewall: drop/RST, hoặc backend thấy 5-tuple mới
~~~

NAT mới còn có thể **tạo source IP khác**, khiến server coi là connection mới hoặc không có TCP state để tiếp tục. “Chuyển tuyến” và “di chuyển connection state” là hai tính năng khác nhau.

### 5.4. HA session synchronization là điều kiện, không phải sự bảo đảm tuyệt đối

Một HA firewall pair có thể đồng bộ flow/session/NAT state, nhưng cần biết:

- Có đồng bộ **đúng loại kết nối** (TCP, UDP, ESP/NAT-T, SIP, proxy) không?
- Session sync có gồm **NAT translation và sequence/inspection state** không?
- HA pair active/passive cùng logical IP/MAC/virtual router vs hai independent gateways có khác semantics?
- Đồng bộ là real-time, best-effort hay có delay? Lúc packet rate cao có lag không?
- Failover có đổi **external public IP** hoặc đường trả về không?
- Một firewall/device khác trên chiều về có state tương ứng không?
- Application proxy/TLS termination/WebSocket/gRPC long-lived connection có cần state riêng không?

**Kiểm chứng:** hỏi vendor/owner về stateful failover guarantees theo protocol/version, đọc session-sync status/HA counters trước–trong–sau và đo các phiên thực có sequence; không chỉ thấy “HA state synchronized” trên dashboard rồi tuyên bố zero packet loss.

### 5.5. UDP/QUIC/gRPC không đơn giản hơn

- **UDP application:** conntrack thường có timer ngắn hơn TCP và semantics dựa trên traffic direction; khi failover mapping đổi có thể mất UDP replies.
- **QUIC:** có connection IDs và khả năng migration ở một số conditions, nhưng NAT/path validation/TLS/application implementation khác nhau; không bảo đảm mọi QUIC flow sống sót nếu đổi public IP hoặc firewall drop.
- **gRPC/HTTP/2:** nhiều streams trên một TCP connection. Một TCP reset có thể làm **nhiều RPC streams cùng fail**. Client reconnect có thể mở TCP mới nhưng stream cũ không tự resume.
- **WebSocket/SSH/DB session:** long-lived TCP; có thể mất nếu NAT/state/caller timeout, và user-level reconnect không đồng nghĩa phiên cũ còn nguyên.
- **TLS:** TLS session resumption cho **new connection** không có nghĩa TCP transport cũ sống sót.
- **IPsec:** SA rekey hoặc tunnel B có SAs riêng; inner TCP có thể giữ nếu 5-tuple/state/route được bảo toàn, nhưng có thể gián đoạn theo timers.

Chọn test flow đại diện cho loại ứng dụng cần SLO; không dùng một ping/ICMP Echo để đo khả năng giữ gRPC streams.

### 5.6. Phiên đã giữ state phải có phương pháp đo thực

Một phép thử long-lived được cấp quyền trong lab có thể gồm:

- TCP stream có **sequence numbers/heartbeat mỗi giây** hoặc application message IDs.
- Đọc TCP socket state, local/remote 5-tuple, bytes và retransmission tại hai đầu.
- Ghi **session ID của ứng dụng** và **TCP connection ID/fingerprint** nếu có observability.
- Với HTTP/2, log GOAWAY/RST_STREAM, active streams, retries và reconnections.
- Với UDP, log message IDs/timestamps/loss và source tuple ở server.
- Với firewall/NAT, log mapping trước/sau, session state/owner gateway.

Nếu ứng dụng có auto reconnect, phải **gắn nhãn từng connection generation** (C1, C2). Mọi reconnect nên được thống kê riêng; không cho ứng dụng hiển thị “connected” che số TCP resets.

## 6. An toàn phép thử: baseline, failure mode và rollback

### 6.1. Mức độ kiểm thử từ ít đến nhiều tác động

| Cấp | Hoạt động | Mức nguy cơ | Điều kiện |
| --- | --- | --- | --- |
| 0 | Đọc cấu hình/trạng thái, logs và monitoring | Thấp; vẫn có dữ liệu nhạy cảm | RBAC/quyền read-only |
| 1 | Gửi vài probes synthetic read-only qua path hiện tại | Thấp đến vừa; tạo traffic | Owner/endpoint thử cho phép, giới hạn tốc độ |
| 2 | Canary được định tuyến **từ trước** qua backup, không chuyển production | Trung bình; canary vẫn có tác động | VRF/source test riêng, policy/rollback rõ |
| 3 | Controlled failover một scope nhỏ theo change window | Cao | Change approval, on-call hai đầu, rollback/kịch bản ứng dụng |
| 4 | Mất thật primary/gateway/zone hoặc failover toàn cụm | Rất cao | DR exercise được phê duyệt, phạm vi, bảo vệ dữ liệu, stakeholders |

Mục tiêu của bài là **thiết kế kiểm chứng chính xác**; không mặc định phải làm cấp 3–4. Nếu thiếu change window, chỉ thực hiện cấp 0–1 và đánh dấu session continuity **chưa được chứng minh**.

### 6.2. Baseline bắt buộc trước mọi failover có tác động

Trước thử nghiệm phải chụp:

1. Topology hiện tại: owner gateway A/B, WAN1/WAN2, cloud peer, HA state/cluster membership.
2. BGP/RIB/FIB cho **đúng prefixes và VRF**, routes advertisements của cả hai đầu.
3. IPsec IKE/CHILD SAs, traffic selectors, DPD/BFD timers theo quyền, rekey status.
4. Firewall/NAT/conntrack session counts, state-sync lag, NAT mappings của **canary**.
5. Tunnel/counter deltas: encrypted/decapsulated bytes/packets, drops/errors/replays.
6. New TCP/TLS/HTTP request success, response time, DNS answers và source IP.
7. Existing long-lived session state/retransmits và application request IDs.
8. MTU/PMTU/ICMP errors, firewall/security group/partner allowlist.
9. Cloud/on-prem route tables cả hai hướng, IP family và CIDR scope.
10. Trạng thái monitoring, time sync, change freeze/maintenance events liên quan.

Baseline phải có mốc ISO 8601 với timezone, device clock offsets và counters trước/sau. Không cần ghi secret IKE keys, PSKs, private keys hoặc toàn bộ SA keys vào biên bản.

### 6.3. Acceptance criteria phải định lượng, không nói “ổn”

Ví dụ mục tiêu **cho một canary được phép**, không phải SLA chuẩn cho mọi hệ:

~~~yaml
# Ví dụ kiểm thử, chưa phải cấu hình để thực thi.
canary_flow:
  source: "192.0.2.20"
  destination: "10.40.5.20"
  protocol: TCP
  port: 443
  path_before: "Tunnel A"
  path_after: "Tunnel B"
criteria:
  route_correct_after_failover: true
  return_route_correct: true
  new_tcp_connect_recovery_ms_max: 3000
  https_readonly_success_rate_min_percent: 99
  longest_unavailable_gap_ms_max: 3500
  existing_tcp_session:
    requirement: "survive if state-sync design supports, else reconnect within SLO"
    max_reset_events: "do not invent; contract-dependent"
  source_ip_identity_preserved: true
  no_more_specific_wrong_route: true
  no_security_policy_bypass: true
  failback_flaps_allowed: 0
  rollback_on_unplanned_impact: true
~~~

Giá trị 3000/3500 ms chỉ minh họa. Thời gian phục hồi cần so với **SLO doanh nghiệp và đặc tính detection/convergence/application**. Nếu thiết kế chấp nhận reconnect, acceptance criteria phải đo **recovery và số transactions bị duplicate/lost**, không ghi “zero TCP reset” như yêu cầu không có cơ sở.

### 6.4. Guardrails quan trọng

- Có owner on-prem routing, cloud networking, VPN/firewall, application và SRE cùng giám sát khi thực hiện change.
- Giới hạn đúng source/VRF/canary prefix, không bật broad PBR/static route ưu tiên trên mạng production.
- Đặt stop/rollback triggers: route leak, unexpected default route, public egress IP đổi, packet loss tăng, API 5xx vượt threshold, state-sync drop, asymmetric traffic, không thấy reply, BGP flaps.
- Có đường điều khiển/out-of-band (OOB) độc lập; **không mất quyền quản trị khi chính VPN bị failover**.
- Có snapshot **configuration/command rollback đã kiểm tra** và thứ tự khôi phục, không phụ thuộc BGP sẽ tự chữa.
- Không thực hiện test khi có incident khác, change freeze hoặc failover hệ thống đang diễn ra.
- Quy định người có quyền abort, thời điểm hết change window, liên lạc partner/cloud support nếu cần.

**Một bài failover được quản trị tốt có thể dừng trước bước gây gián đoạn** nếu baseline/canary đã phát hiện đường backup sai. Đây là kết quả chẩn đoán có giá trị, không phải “không hoàn thành bài test”.

## 7. Tiền kiểm thụ động: chứng minh đường backup có năng lực mà chưa cắt primary

### 7.1. Một preflight đạt phải trả lời gì?

Trước khi xét đến failover có tác động, cần xác nhận:

- Tunnel B tồn tại và đúng peer, **traffic selectors/IPsec policy** bao phủ prefixes ứng dụng.
- BGP/static route về ứng dụng và về client đã được **advertise/receive** đúng theo policy ở cả hai đầu.
- Có cơ chế health detection cho mất A mà không gây false positive quá mức.
- PBR/VRF/ECMP/NAT/firewall còn hiệu lực khi path B được chọn.
- Public NAT identity/egress gateway B được partner allowlist hoặc đã có kế hoạch xử lý.
- Stateful connection preservation đã được thiết kế (state sync, stable IPs, FIB/return) hoặc yêu cầu reconnect đã được chấp nhận.
- Backup path có đủ **băng thông, MTU, QoS và application capacity**, không chỉ một route tồn tại.
- Có số liệu/alarms theo **từng tunnel**, không gộp traffic A+B thành một metric.
- Có phương pháp xác minh chính xác mà không cần tắt primary khi có dấu hiệu rủi ro.

### 7.2. Canary đi riêng từ trước không đại diện toàn mạng

Một canary theo VRF/source riêng được định tuyến qua B **bằng thiết kế và approval** có thể chứng minh B có khả năng truyền dữ liệu; nhưng:

- Chính sách PBR/VRF canary có thể không giống production.
- NAT source identity hoặc firewall zone có thể khác.
- Cloud route table subnet canary có thể không giống production.
- Canary chỉ là **new flow**, không kiểm chứng transfer của established state.
- Cả A/B cùng hoạt động trong test canary có thể khác lúc A down thật, khi HA pair chuyển ownership hoặc ECMP giảm một next hop.

Báo cáo phải ghi “backup path canary PASS” riêng với “full failover/session continuity PASSED”. Nếu B canary FAIL, **dừng trước khi cắt A** và xử lý lỗi B.

### 7.3. Mẫu bảng tiền kiểm và bằng chứng

| Phép kiểm | Quan sát mục tiêu | Nguồn bằng chứng |
| --- | --- | --- |
| Peer B up | Tunnel/SA B established theo chính sách | Device VPN logs/status |
| Prefix nhận | Cloud nhận on-prem prefix, on-prem nhận cloud prefix | BGP route advertisements |
| FIB backup | Next hop B hợp lệ khi A rút, VRF đúng | Route simulation/vendor read-only diagnostic, failover lab |
| ACL/IPsec | Inner prefixes/ports được phép qua B | Firewall/SA policy/counters |
| Tunnel data | Counters B tăng khi **canary thực** gửi | Encapsulated/decapsulated packet deltas |
| Return path | Replies canary quay B về đúng source | Cloud route, packet traces hai phía |
| NAT/source | Gateway B cho source đúng allowlist | NAT table/partner logs |
| Stateful HA | Session-sync healthy cho loại session liên quan | Vendor HA/state-sync diagnostics |
| Service | TCP/TLS/HTTP read-only từ nguồn canary PASS | Request logs và application metrics |
| Rollback | OOB & primary restorable | Reviewed change runbook |

**“Route simulation” không phải lệnh có sẵn trên mọi vendor.** Nếu nền tảng không hỗ trợ hỏi kết quả FIB khi tuyến A không hợp lệ, ghi bất định và dùng lab/controlled canary theo quyền thay vì giả định.

## 8. Linux: lệnh quan sát route, socket, IPsec và conntrack

### 8.1. Xác định đúng Linux host/netns/VRF

Nếu chẩn đoán gateway hoặc client Linux đã được cấp quyền, chỉ thực hiện các lệnh **đọc**:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show type vrf
~~~

Các lệnh chỉ phản ánh **network namespace nơi chạy**. Nếu ứng dụng chạy container/VM/VRF khác, route main table của gateway host **không tự đại diện** cho flow đó. Ghi interface, VRF/table ID và IP source thực cùng timestamp.

### 8.2. Route lookup tới một đích cụ thể

Ví dụ khi chạy **trên client có IP `192.0.2.20`** và route lookup được quyền:

~~~bash
ip -4 route get 10.40.5.20 from 192.0.2.20
ip -4 route get 10.40.5.20
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

Các lệnh này không buộc traffic đi đâu; nó chỉ trả dự kiến lookup trong scope hiện tại. `from 192.0.2.20` cần phù hợp với IP/namespace/sử dụng local address; nếu host không sở hữu source ấy, kết quả hoặc lỗi không đại diện client thật. Với PBR dùng `fwmark`/L4 selectors, `ip route get` mặc định có thể không mô phỏng đủ policy; cần đối chiếu `ip rule`, VRF và runtime flow.

### 8.3. TCP sockets trước và sau sự kiện

~~~bash
ss -tn
ss -tin
ss -ltn
~~~

Nếu có quyền và phù hợp, `ss -tin` có thể hiển thị RTT, retransmission, timers, cwnd và local/remote IP:port; syntax/output tùy kernel/utility. Cần chụp **cùng TCP flow** trước–trong–sau bằng local port/remote port. Một flow biến mất rồi TCP flow khác xuất hiện cùng đích có thể là reconnect, không phải session preservation.

Không dùng `ss` trên gateway rồi suy ra trạng thái TCP của mọi **forwarded** connections: router có thể forward/conntrack flows không tạo local TCP socket. Cần session/conntrack table đúng zone hoặc endpoint sockets.

### 8.4. Các lớp NAT/conntrack

Tùy host/kernel/quyền, đọc thống kê:

~~~bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
sudo conntrack -S
sudo nft list ruleset
sudo iptables -t nat -S
~~~

Không phải mọi hệ dùng conntrack/nftables/iptables như nhau; VPN gateway chuyên dụng có session table riêng. `conntrack -S` là thống kê, **không cho mapping của flow**; nếu cần, owner phải truy vấn filtered session/NAT entry theo 5-tuple/time và bảo vệ dữ liệu. `nft list ruleset` hoặc `iptables -t nat -S` có thể lộ policy và chứa nhiều thông tin, không in nguyên văn ra ticket công khai.

Các lệnh **không được chạy để test**: `conntrack -F`, `iptables -F`, `nft flush ruleset`, xóa interface, flush route, restart firewall/VPN daemon; chúng làm mất state và có thể biến failover test thành outage thực.

### 8.5. IPsec/IKE status phụ thuộc implementation

Một Linux gateway có thể dùng strongSwan/charon, libreswan, kernel XFRM hoặc appliance vendor. Ví dụ đọc trạng thái **chỉ với strongSwan swanctl đã được cài/cho phép**:

~~~bash
swanctl --list-sas
~~~

Nội dung có thể tiết lộ peer IPs, IDs, traffic selectors và timing; lọc/ẩn thông tin khi chia sẻ. Với Linux XFRM, một số lệnh dump SA có thể chứa **keying material/sensitive identifiers** nên không thu raw `ip xfrm state` vào ticket. Ưu tiên dashboard/counters đã redact hoặc output được đội VPN quản trị chấp thuận. Không dùng command reload/rekey/start/stop SA để “xem lại trạng thái”.

Khi có IPsec offload/hardware accelerator, Linux kernel counters có thể không thể hiện đầy đủ traffic; dùng thiết bị/vender dataplane counters thích hợp. Một SA vừa rekey có counters nhỏ không có nghĩa không có traffic trước rekey.

### 8.6. Interface counters và neighbor

~~~bash
ip -s link
ip -4 neigh show
ip -6 neigh show
~~~

Các counters là **tổng từ lần reset/kernel start**, cần delta theo thời điểm, cùng interface và clock. ARP/neighbor behavior quan trọng nếu HA sử dụng virtual IP/MAC hoặc failover gateway L2; tuy nhiên không thấy neighbor entry không nhất thiết là lỗi nếu router không phải trực tiếp on-link/neighbor cache đã expire.

## 9. Windows: tách VPN client, route và TCP session

### 9.1. Khảo sát read-only

Trên Windows host được phép (PowerShell):

~~~powershell
Get-Date -Format o
Get-NetAdapter | Select-Object Name,ifIndex,Status,InterfaceDescription
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,IPAddress,AddressFamily,PrefixLength
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetIPInterface | Select-Object InterfaceAlias,AddressFamily,InterfaceMetric,AutomaticMetric
~~~

Nếu mạng dùng VPN do Windows quản lý có thể đọc:

~~~powershell
Get-VpnConnection
Get-VpnConnection -AllUserConnection
~~~

Nhiều client VPN doanh nghiệp không xuất hiện đầy đủ trong các cmdlets này hoặc định tuyến bằng filter/policy driver; **Connected** không tự chứng minh flow đã đi tunnel dự phòng. Dùng telemetry của vendor và `Get-NetRoute`/TCP socket thực.

### 9.2. Kiểm tra route/source tới đích thật

~~~powershell
Find-NetRoute -RemoteIPAddress 10.40.5.20
Test-NetConnection -ComputerName 10.40.5.20 -Port 443 -InformationLevel Detailed
route print -4
route print -6
~~~

Các lệnh này mô tả context của **Windows host process**. Một ứng dụng chạy trong WSL/Hyper-V/Docker qua NAT có route/VRF/policy khác. `Test-NetConnection` có thể mở **new TCP connection**, không chứng minh established sessions cũ còn nguyên; chỉ chạy với endpoint được phép.

### 9.3. Phân biệt socket cũ và kết nối mới

~~~powershell
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

Nếu có PID ứng dụng được phép quan sát:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
~~~

PID `1234` là minh họa. Khi failover, đo local ephemeral port và remote tuple có đổi không, socket có chuyển khỏi Established không, ứng dụng có reconnect không. Một HTTP GET mới từ PowerShell thành công sau sự kiện **không phải bằng chứng** kết nối cũ của SQL/SSH/gRPC client sống.

### 9.4. DNS/NAT-T và split tunnel

~~~powershell
Get-DnsClientServerAddress
Resolve-DnsName -Name svc.corp.example.test -Type A
Resolve-DnsName -Name svc.corp.example.test -Type AAAA
~~~

Nếu VPN là split tunnel hoặc split DNS/NRPT, IP của đích sau DNS có thể khác trước failover hoặc giữa môi trường Windows/Linux. Khi test, phải ghi **IP thật** cùng FQDN; nếu IP đổi theo DNS, test trước/sau không còn cùng tuyến. Một VPN client có thể thiết lập proxy/tunnel per-app; Windows route table không kể hết socket của browser dùng HTTP proxy.

## 10. Gateway/firewall/router: thu trạng thái vendor-neutral

### 10.1. Bảng câu hỏi cho đội mạng

Vì CLI Cisco/Juniper/Fortinet/Palo Alto/strongSwan/cloud gateway khác nhau theo phiên bản, **không giả lập một lệnh `show ...` là universal**. Yêu cầu owner cung cấp output read-only tương đương:

| Nhóm trạng thái | Cần gì |
| --- | --- |
| Interface/HA | WAN/link status, HA master/backup, failover timestamp, sync status |
| IPsec/IKE | IKE/CHILD_SA status, selectors, encrypted/decrypted packets, drop/replay, DPD/rekey |
| BGP/BFD | Peers, session uptime/last-down, accepted/advertised prefixes, best path, BFD status |
| RIB/FIB | Đúng destination prefix, next hop, VRF, route preference, installed forwarding path |
| PBR/SD-WAN | SLA probe status, policy hit, rule order/priority, app classification |
| Firewall | Effective rule by exact source/destination/port/zone/VRF, allow/deny counters |
| NAT | Original/transformed 5-tuples, policy/rule, mapping ownership, state sync |
| Sessions | Established/half-open session ID, state owner gateway A/B, timestamps |
| Data plane | Packet counter deltas both directions per tunnel, interface drops/errors |
| Observability | Device clock, log gaps, sample interval, platform offloads/counter reset |

### 10.2. Khác biệt RIB và FIB

RIB chứa thông tin route được giao thức/OS tính toán. FIB chứa đường thực được thiết bị dùng để chuyển packet, có thể chậm cập nhật, phụ thuộc hardware/offload/VRF/PBR. Một tuyến BGP trong RIB chưa chắc được FIB cài do next-hop unresolved/ECMP/route policy. Yêu cầu **lookup mô tả forwarding cho chính flow**, không chỉ `show bgp summary`.

### 10.3. Đếm bytes theo đúng chiều

Một thiết bị có thể báo:

~~~text
Tunnel A outbound encapsulated bytes: no longer increasing
Tunnel A inbound decrypted bytes: still increasing briefly

Tunnel B outbound encapsulated bytes: increasing
Tunnel B inbound decrypted bytes: zero
~~~

Điều này gợi ý outbound đã sang B nhưng **return không quay B**, hoặc remote không trả/ACL drop/mis-capture. Phải đối chiếu **remote tunnel B inbound/forward counters và logs**; không kết luận return route sai chỉ từ con số zero nếu ứng dụng chưa phát response hoặc SA counters vừa reset.

Đo delta (số mới – số cũ) trên cùng SA generation; nếu SA rekey/reset, counter discontinuity cần được chú thích.

### 10.4. Khi có nhiều stateful hops

~~~text
Client -> On-prem FW A -> IPsec -> Cloud FW/NGFW -> App
                  |
          Backup FW B (new active path)
~~~

Giữ state chỉ ở on-prem pair **không đủ** nếu cloud FW vẫn thấy return traffic lệch path hoặc NAT translation thay đổi. Nhìn session tables của **tất cả thiết bị stateful trên hai chiều**, gồm cloud network firewall, NAT gateway, proxy/LB khi chúng terminate traffic.

## 11. Cloud VPN/Hybrid: những điểm cần hỏi riêng

### 11.1. AWS Site-to-Site VPN / Transit Gateway / Virtual Private Gateway (khi dùng)

Tùy thiết kế, VPN tunnels có thể terminate vào Virtual Private Gateway hoặc Transit Gateway, route propagation/static routes, VPC route tables và attachment associations/propagations. Bài không giả định route priority cụ thể cho mọi loại gateway:

- Tunnel A/B có thực sự cung cấp prefix và traffic trong cùng route domain?
- TGW route table/VPC subnet route table/attachment propagation có chọn backup đúng không?
- Có static route hoặc more-specific route che đường BGP backup không?
- On-prem prefix được cloud chọn để **trả lời** là prefix nào?
- Security groups/NACL, Network Firewall/NAT/egress services có state/policy theo đường B?
- Cloud provider telemetry có tunnel status/BGP status, in/out bytes, drop/route metrics tương ứng không?

Một cloud tunnel `UP` không bảo đảm tất cả VPC subnets và attachments đã route qua tunnel đó. Muốn xác minh thật phải đọc cấu hình current AWS account/region và topology; **không áp giả định route order từ một ví dụ sang tất cả gateways**.

### 11.2. Azure VPN Gateway / Virtual WAN (khi dùng)

Trong Azure, routing có thể liên quan VPN gateway, BGP, effective routes/UDR, Azure Firewall/Virtual WAN hubs và network security groups. Khi failover:

- Đường dự phòng có được hub/route table/quy tắc truyền route chọn đúng không?
- UDR hoặc forced tunneling có kéo default Internet route sang VPN không mong muốn?
- Return path từ spoke/subnet tới on-prem có qua firewall stateful khác không?
- VPN gateway có active-active/active-standby hoặc topology riêng theo SKU/design?
- NSG/Azure Firewall/egress public IP có ảnh hưởng source identity/allowlist không?

Không mặc định mọi Azure VPN gateway đều là active-active hoặc mọi route đều đi qua một hub. Cần xác minh effective route của **đúng VM/subnet/connection** và configuration hiện hành.

### 11.3. Google Cloud HA VPN / Cloud Router (khi dùng)

Với GCP, HA VPN có thể tích hợp Cloud Router/BGP, VPC dynamic routing và network firewall rules. Khi kiểm tra:

- Cloud Router BGP sessions và learned/advertised routes cho từng tunnel.
- Dynamic routing mode/route priority và phạm vi VPC/subnet ảnh hưởng.
- Forward path GCP→on-prem và return path on-prem→GCP có đồng bộ không.
- Cloud VPN tunnels và underlying interface/region health.
- Cloud NAT/egress route có thay source IP không, nếu flow ra ngoài public Internet?
- Firewall/Hierarchical Firewall policy có chặn source/return sau failover không?

Không dùng trạng thái BGP alone thay cho packet flows và application request logs. Những giá trị route priority/quy tắc propagation có thể khác theo thiết kế; đọc thực tế ở cloud project và owner.

### 11.4. Direct Connect/ExpressRoute/Interconnect cùng VPN backup

Một hybrid network có private dedicated circuit làm primary và IPsec VPN làm backup. Chuyển từ private circuit sang VPN có thể làm:

- MTU giảm đáng kể, tăng encapsulation overhead.
- QoS/bandwidth/jitter khác.
- Source IP NAT/firewall zones khác.
- Route communities/local-pref thay đổi.
- Một chiều vẫn đi private circuit trong khi chiều kia qua VPN.
- Partner/cloud default route rò rỉ sang đường khác.

**Đừng đo “VPN backup UP” là đủ** khi primary thực chất là dedicated link với MTU/latency/route policy khác. Phải có bản đồ **chiều đi, chiều về và 5-tuple** trên cả hai transport.

### 11.5. Cross-region và failover zone

Khi chuyển traffic giữa cloud regions/zones, application endpoint/service discovery, replica consistency, storage state và gRPC long-lived sessions có thể thay đổi ngoài lớp VPN. Một HTTP 200 từ DR region **không tự chứng minh transaction consistency** hoặc session affinity. Phân tách network RTO với **application recovery/data RPO** và giao trách nhiệm đúng owner.

## 12. Phép thử đo thực không gây mất kết nối đang giữ state

### 12.1. Phân nhóm tests theo tầng và trạng thái

| Test ID | Nguồn → đích | Ý nghĩa | Có kiểm chứng session continuity? |
| --- | --- | --- | --- |
| T1 | Gateway A/B status, BGP/FIB read-only | Control/forwarding intent | Không |
| T2 | Canary client → cloud IP TCP/443 | New connection path | Không |
| T3 | Canary → cloud FQDN HTTPS/health | DNS+TCP+TLS+HTTP | Không |
| T4 | Long-lived TCP C1 với heartbeat | Established session qua sự kiện | Có, nếu theo cùng 5-tuple |
| T5 | TCP C2 tạo **sau** sự kiện | Recovery new connections | Không |
| T6 | UDP flow có message sequence | UDP mapping/data continuity | Có cho UDP app model, không tương đương TCP |
| T7 | gRPC/HTTP2 stream đang hoạt động | Stream reset/reconnect | Có cho stream cụ thể |
| T8 | Flow từ một source/VRF khác | PBR/VRF policy coverage | Chỉ flow đó |
| T9 | Cloud → on-prem callback/service | Return and reverse-direction reachability | Không tự chứng minh C1 survival |
| T10 | Source public identity/partner allowlist | Policy và SNAT egress consistency | Không tự chứng minh C1 survival |

### 12.2. DNS chỉ là bước đầu

Một FQDN có nhiều A/AAAA, split DNS và cache. Nếu trước failover client gọi `10.40.5.20` nhưng sau gọi `10.40.5.21`, ta đang so **hai endpoints khác nhau**, không thuần route failover.

Dùng công cụ đọc DNS trên đúng nguồn nếu được phép:

~~~bash
getent ahosts svc.corp.example.test
~~~

Hoặc Windows:

~~~powershell
Resolve-DnsName -Name svc.corp.example.test -Type A
~~~

Nếu cần cô lập routing tới **một IP** trong lab, test TCP tới IP có thể phân biệt DNS vs dataplane; với HTTPS cần giữ **hostname/SNI/certificate verification**. Không dùng literal IP HTTPS rồi vô hiệu TLS để loại trừ DNS nếu phép thử có thể sai chứng thư.

### 12.3. HTTPS read-only giữ đúng Host/SNI

Nếu endpoint thực sự được owner cho phép kiểm tra (placeholder minh họa):

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  --resolve 'svc.corp.example.test:443:10.40.5.20' \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://svc.corp.example.test/health'
~~~

`--resolve` chỉ ghim IP cho hostname/port **trong phép thử**, bảo lưu SNI/cert hostname checks; không chứng minh DNS tự động đúng. `local_ip` cho socket ở môi trường chạy curl, **không nhất thiết là NAT source mà server thấy**. `http_code=000` (khi không nhận HTTP response hợp lệ) không phải HTTP code 000 do server trả. `time_connect`/`time_appconnect`/`time_total` là mốc tích lũy; một lần thành công không đủ đo availability.

Nếu ứng dụng bắt buộc đi HTTP proxy, curl có thể dùng proxy env; khi đó `remote_ip` là proxy và source identity phía partner khác. Không bypass proxy bằng `--noproxy` nếu policy không cho phép; nếu test direct được duyệt, phải ghi path khác production.

### 12.4. Một long-lived TCP session cần telemetry ở cả hai đầu

Mô hình lab (không phải lệnh tạo tải production):

~~~text
Client opens C1:
   192.0.2.20:50123 -> 10.40.5.20:443/TCP
   Heartbeat request seq=1,2,3,... every 1s

Gateway logs:
   conntrack/session ID = 8f3a (minh họa)
   NAT mapping (nếu có) + tunnel ownership = A

During controlled change:
   seq gap 2,3,4...?
   TCP retransmission / RST?
   Socket local port remained 50123?
   NAT mapping and firewall state moved to B?

After:
   If client silently reconnects as 192.0.2.20:50300 -> ...
   then C1 did NOT survive, even if app still says connected.
~~~

Tốt nhất công cụ đo phải chủ động báo **connection_generation** cho mỗi TCP connect và message sequence. `ss`/`Get-NetTCPConnection` chỉ là snapshots, có thể bỏ lỡ reset/reconnect nhanh. App logs và packet captures bổ sung bằng chứng.

### 12.5. UDP và ICMP là phép thử khác

`ping` ICMP chỉ kiểm chứng reachability cho một loại traffic có thể bị rate-limit/ACL; không đo SNAT state của TCP/443. UDP query nên dùng đúng protocol/server được phép, ghi request ID/sequence và timeout; gửi một UDP datagram không nhận reply chưa chứng minh firewall drop nếu server không được cấu hình phản hồi.

Không dùng flood/continuous ping cường độ cao hoặc BFD config thay đổi để “làm failover lộ rõ”; test probes phải giới hạn rate/duration.

## 13. Packet capture: đối chiếu inner/outer và chiều đi/về

### 13.1. Chọn các điểm đo

~~~text
C1 Client LAN (inner request: 192.0.2.20 -> 10.40.5.20)
            |
C2 On-prem gateway pre-NAT/pre-IPsec
            |
C3 WAN/Tunnel B outer IPsec/NAT-T (public peer IP/UDP4500 or ESP)
            |
C4 Cloud VPN gateway decrypted inner traffic
            |
C5 Cloud app/server (10.40.5.20)
            |
            +--- reverse path C5 -> C4 -> C3 -> C2 -> C1
~~~

Tại C3, IP inner client/destination có thể bị **mã hóa bên trong IPsec**, nên filter theo inner IP có thể không thấy gì; filter outer peer IP/ESP/UDP4500 theo topology thật. C4 có thể không expose raw decrypted packets trên managed cloud gateway; dùng flow logs/counters thay thế.

### 13.2. Ví dụ capture có giới hạn và quyền

Tại một Linux endpoint được cho phép:

~~~bash
# Chỉ đọc traffic metadata; yêu cầu quyền, filter và retention.
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 100 \
  'host 10.40.5.20 and tcp port 443'
~~~

Ở WAN IPsec outer hop (minh họa, filter theo peers thực):

~~~bash
# Filter này KHÔNG phải lựa chọn universal cho mọi IPsec topology.
sudo tcpdump -i eth1 -nn -tttt -s 128 -c 100 \
  'udp port 4500 or ip proto 50'
~~~

Lệnh `-c 100` giới hạn packet count, **không bảo đảm tự dừng đúng số giây** nếu không có traffic; cần timeout/supervision theo runbook. `-s 128` có thể chứa một phần data/metadata; raw PCAP có thể lộ IP topology, hostname, tokens nếu lưu payload. Chỉ capture tại thiết bị/VRF/interface có quyền, theo retention và masking.

### 13.3. Đọc ba mẫu packet quan trọng

**Mẫu 1: forward sang B, không có return**

~~~text
On-prem Tunnel B outbound:  SYN increased
Cloud Tunnel B inbound:    SYN seen
Cloud server:              SYN-ACK sent
On-prem Tunnel B inbound:  no SYN-ACK
~~~

Khả năng: cloud return route qua A, firewall/NAT state hoặc capture không đúng chỗ. Cần cloud route/flow logs và remote capture; không khẳng định “cloud chọn A” nếu chưa thấy path.

**Mẫu 2: cả hai chiều qua B, established flow vẫn reset**

~~~text
New C2 SYN/SYN-ACK/ACK -> PASS
Existing C1 TCP segment -> RST/drop on gateway B
NAT/conntrack state C1 absent on B
~~~

Đây là bằng chứng mạnh rằng **session-state migration** khác với new connection forwarding. Xác minh 5-tuple và timestamps, không đọc cờ `RST` từ một capture rời rạc rồi kết luận firewall tạo RST.

**Mẫu 3: packets nhỏ OK, payload lớn stall**

~~~text
TCP handshake 3-way:         PASS
Small HTTPS health:          PASS
Large response:              retransmits / timeout
VPN backup:                  smaller path MTU / lost ICMP PTB?
~~~

Điều tra MTU/MSS/PMTUD, ESP/NAT-T overhead, ICMPv4 Fragmentation Needed/ICMPv6 Packet Too Big, CNI/cloud tunnel encapsulation và offload artifacts. Không giảm MTU hay bật MSS clamping hàng loạt khi chưa có số đo.

### 13.4. Packet không thấy ≠ packet chắc chắn bị drop

Thiếu packet tại một điểm có thể do:

- Interface/VRF sai, traffic đi ECMP next hop khác.
- Packet đã NAT đổi source/port hoặc IPsec encrypted.
- Switch mirror/SPAN không mirror direction, cloud flow logs sampling.
- NIC offload (GRO/GSO/TSO), packet capture ring drops.
- Timestamp clocks không đồng bộ hoặc filter không khớp.
- Không có traffic thật trong cửa sổ quan sát.
- SA rekey làm data-plane counters reset/đổi SA identifier.

Trước khi ghi “drop tại firewall X”, cần có **packet đến trước X, không rời sau X, counter/verdict/flow logs của X phù hợp** và đã loại sai điểm đo trong khả năng cho phép.

## 14. Thời gian hội tụ: đo từ sự kiện tới phục hồi theo nhiều mốc

### 14.1. Timeline minh họa

~~~text
T0 = 10:20:00.000  Primary A fail event (nếu có test được phê duyệt)
T1 = 10:20:00.400  Health detection/DPD/BFD notices failure
T2 = 10:20:01.100  Route A withdrawn from control plane
T3 = 10:20:01.350  FIB installs Tunnel B path
T4 = 10:20:01.650  First bidirectional SYN/SYN-ACK via B
T5 = 10:20:02.200  First successful HTTPS response via B
T6 = 10:20:03.000  App error rate returns to baseline
~~~

Các mốc và độ trễ hoàn toàn giả định. Có thể tính:

- Detection delay = `T1 - T0`.
- Control-plane convergence = `T3 - T1` (nếu tính tới FIB).
- Data-plane recovery time = `T4 - T0` (cho một flow mới).
- Service response recovery = `T5 - T0`.
- App SLO recovery = `T6 - T0`.
- **Longest packet/heartbeat gap** của established session = đo riêng trên C1, **không phải** tự bằng T4–T0.

Nếu cluster traffic có retries, first HTTP 200 có thể đến sớm trong khi long-lived C1 đã reset và background business transactions lỗi. **Phải báo ít nhất hai kết quả riêng: new-flow recovery và existing-session continuity.**

### 14.2. So các timers nhưng không tự kết luận tổng cộng

Các timers có thể gồm DPD keepalive, BGP hold, BFD detect, failover hold-down, IKE rekey, route dampening, TCP RTO/retransmissions, application deadline và LB idle timeout.

Chúng có thể **chạy song song** hoặc ảnh hưởng theo điều kiện khác nhau, không đơn giản cộng mọi interval để tính RTO. Ví dụ BFD phát hiện 300ms nhưng cloud route programming mất 2s; một TCP session còn chờ 10s có thể sống, nhưng HTTP client timeout 1s vẫn fail. Đo timing thực, không dùng timer nominal như số đo duy nhất.

### 14.3. Chỉ số cần công bố sau test

| Metric | Đối tượng | Cách dùng |
| --- | --- | --- |
| `RTO_new_tcp` | New TCP/443 connection | Gap từ failure event tới connect mới thành công |
| `RTO_https` | New HTTPS/health | Time tới status và TLS hợp lệ |
| `packet_loss_count` | Canary flows | Số message/sequence gaps trên cửa sổ |
| `TCP_retransmission_delta` | Long-lived C1 | Khả năng recover sau path change, không đồng nhất outage |
| `C1_survived` | Established session | Same 5-tuple/TCP state giữ nguyên hay reset/reconnect |
| `reconnect_attempts` | App client | Số reconnect che transport failure |
| `source_ip_changed` | NAT/partner | Identity/allowlist sau failover |
| `route_wrong_count` | All tested prefixes/VRFs | More-specific/VRF/PBR sai |
| `return_path_verified` | TCP/UDP reply flows | Cloud/on-prem two-way evidence |
| `service_error_rate/p99` | Workload | Người dùng thấy gì trong và sau sự kiện |
| `failback_flap_count` | BGP/HA control | Không rung tuyến khi primary quay lại |

Đơn vị, timestamps, sample size và độ tin cậy phải ghi; không tuyên bố “0 loss” nếu thiết bị chỉ lấy metric mỗi 60 giây hoặc thiếu capture.

## 15. Thiết kế kiểm thử failover được phê duyệt, không tự phát lệnh phá tuyến

### 15.1. Bốn giai đoạn

**Giai đoạn A — Baseline (không thay routing):**

1. Thu trạng thái A/B, control/data plane, session-sync và NAT mappings.
2. Chạy hoặc quan sát T2/T3/T4 của canary được phép trên path hiện hành.
3. Chụp FIB/VRF/PBR và cloud routes cả forward/return.
4. Kiểm tra backup B bằng read-only data/policy và canary riêng đã được thiết kế trước.
5. Xác định expected stateful session behavior theo vendor/architecture.

**Giai đoạn B — Controlled transition (chỉ change owner được phê duyệt):**

1. Đảm bảo OOB admin, người theo dõi cloud/on-prem và ứng dụng online.
2. Dùng phương thức failover được **thiết kế/duyệt trong change plan**, không phát lệnh “shutdown tunnel A” ngẫu hứng.
3. Ghi T0, BGP/BFD/SA state và FIB update.
4. Theo dõi counters A/B cả chiều, source IP/NAT translations, new-flow và long-lived C1.
5. Dừng/rollback ngay nếu route leak, unexpected default route, source IP sai allowlist, session loss ngoài SLO hoặc broad impact.

**Giai đoạn C — Verification (không thêm thay đổi):**

1. New TCP/HTTPS/gRPC read-only PASS đúng route/VRF.
2. Return packets quay đúng đường, firewall/NAT/conntrack mapping hợp lệ.
3. Long-lived session continuity đánh giá riêng: same C1 vs reconnect C2.
4. Kiểm tra traffic khác prefix/IP family/app quan trọng không bị đổi route.
5. Error rate/latency/loss hồi baseline; backup có đủ capacity và MTU.

**Giai đoạn D — Failback và đóng thay đổi:**

1. Theo change plan (có thể chọn **manual failback** để tránh flap), không tự cho primary thắng lại khi vừa lên.
2. Xác minh A restored, route path/quyền bảo mật tương ứng, B còn hoạt động.
3. Theo dõi session cũ/new khi failback, không nghĩ failback là hoàn toàn vô hại.
4. Lưu evidence, exception/rủi ro và follow-up; không tuyên bố đạt nếu thiếu return/NAT/session evidence.

### 15.2. Stop criteria ví dụ

~~~text
ABORT/ROLLBACK when:
- unexpected 0.0.0.0/0 or more-specific route chooses wrong VPN
- privileged management/OOB degraded
- partner source IP moved outside authorized allowlist
- cloud return path not verified, SYNs do not receive replies
- customer-facing error budget exceeded
- active sessions unexpectedly reset above contract threshold
- backup tunnel drops/MTU failures during canary
- BGP route flap/DPD false-positive beyond agreed limit
- session-sync status unhealthy before controlled transition
~~~

Các ngưỡng định lượng do hệ thống thực và business owner định nghĩa trước. **Không đợi đủ thời lượng một bài test** nếu đã có bằng chứng nguy cơ đáng kể.

### 15.3. Phải phân biệt failover và failback

Một hệ có thể chuyển A→B khi A down tốt nhưng **lặp A↔B** khi A vừa hồi do link flap/route dampening/best-path changes. Failback có thể thay route và session state lần nữa.

Thiết kế cần cân nhắc manual failback, hold-down, hysteresis/health stability window, BGP attributes và NAT IP continuity; những controls này là thay đổi cấu hình nhạy cảm, không thực hiện nếu chưa có approval. Phải đo **số lần route transitions và ứng dụng reconnects** trong cả chuyển đi và quay lại.

## 16. Những lỗi MTU, MSS và IPsec gây “nửa hoạt động”

### 16.1. Vì sao backup VPN thường khác path MTU primary?

Một dedicated link có thể cho MTU lớn, còn backup IPsec tunnel encapsulates outer IP + ESP/UDP NAT-T nên **MTU hữu dụng thấp hơn**. Nếu không có MSS/PMTUD phù hợp, các packets lớn có thể bị drop, trong khi SYN/TLS nhỏ đi qua.

Triệu chứng:

- Ping nhỏ hoặc TCP connect PASS; HTTP response lớn/DB replication bị stall.
- Retransmissions lặp quanh một kích thước.
- ICMPv4 `Fragmentation Needed` hay ICMPv6 `Packet Too Big` không về được sender do firewall.
- Một số applications đi TCP segment offload khác capture trên host.
- Chỉ failover sang B mới phát lỗi, quay lại A bình thường.

### 16.2. Test MTU không được phá production

Trong lab/endpoint được phép, đo dải kích thước từ nhỏ đến lớn, so cả hai chiều và IP family, ghi **DF/ICMP PTB và packet bytes**, không dùng MTU guess.

Linux hỗ trợ một số options như `ping -M do` cho IPv4 không phân mảnh trên nhiều bản iputils; payload bytes cộng IP/ICMP header và tunnel overhead, không thể chọn một số tuỳ ý rồi gọi path MTU chính xác. Windows `ping -f -l` dùng semantics kích thước khác. Phải theo docs/tool version và route source, không flood, không dùng phương pháp ICMP duy nhất để kết luận HTTPS đủ MTU.

Nếu cần TCP MSS clamping/MTU tuning, thiết kế change hẹp với rollback và kiểm tra cả paths; không giảm interface MTU hàng loạt.

### 16.3. Network/firewall có thể không cho ICMP cần thiết

ICMP “Fragmentation Needed” và IPv6 Packet Too Big giúp PMTUD. Chặn mọi ICMP trên firewall có thể gây blackhole với large packets. Nhưng một packet lớn fail cũng có thể do application/backpressure/proxy; cần capture/PMTU evidence, không mở ICMP mọi nguồn vô điều kiện. Security owner quyết định loại ICMP, chiều và scope.

## 17. Những lỗi route/ACL “đường A ổn, đường B không”

### 17.1. Sai traffic selectors hoặc Phase 2 policy

IPsec tunnel B có SA nhưng selector chỉ cho `192.0.2.0/24 ↔ 10.40.0.0/16`, trong khi một source prefix khác (ví dụ `198.51.100.0/24`) chưa được cấu hình. Canary từ `192.0.2.20` PASS nhưng production từ source khác FAIL. Ghi **tập prefixes quan trọng** và inspect B traffic selectors, NAT before encryption, IPsec policy ordering.

### 17.2. VRF hoặc firewall zone khác trên tunnel B

Cả A/B đều quảng bá same CIDR nhưng B gắn vào zone/VRF khác, PBR flow hoặc ACL deny, nên route lookup có vẻ đúng mà firewall drop. Phải kiểm tra **effective rule hit counters** cho chính 5-tuple và direction. Nếu chỉ có `deny` log tổng cộng trong cùng phút, chưa đủ chứng minh match request.

### 17.3. More-specific stale route

BGP aggregate `10.40.0.0/16` qua B trong khi `10.40.5.0/24` static qua A vẫn active. Longest prefix ưu tiên `/24` → blackhole. Lấy **FIB lookup đúng IP** từ VRF nguồn và cloud return. Không chỉ xem BGP learned prefixes.

### 17.4. Asymmetric routing với stateful firewall

Forward path B nhưng cloud return A; thiết bị stateful khác nhau có thể drop vì thiếu state/anti-spoof/reverse path filtering. Trong vài mạng, asymmetric routing được thiết kế và firewall hỗ trợ state sharing; không gọi mọi asymmetric path là sai tuyệt đối. Điều cần chứng minh là **architecture có cho phép không** và state/return thực ra sao.

### 17.5. SNAT rule khác khiến partner chặn

B dùng NAT pool/source khác; client TCP handshake có thể được firewall partner drop hoặc HTTP 403 ở upstream. So public identity và logs đúng partner, không chỉ test generic Internet. Nếu SNAT source khác, established session không thể tự giữ 5-tuple; application reconnect có thể phải bắt đầu new flow được allowlist.

### 17.6. BGP peer còn up nhưng forwarding blackhole

Khi primary underlay drop một chiều, BGP control session có thể duy trì qua một đường khác hoặc stale route policy. BFD/health detection không kiểm tra đích ứng dụng cụ thể; route withdrawal có thể chưa xảy ra. Cần synthetic app probe + packet counters + route/FIB evidence; không coi `Established` là SLO.

### 17.7. IPsec SA counters không đối xứng

Encrypt counter tăng nhưng decrypt counter không tăng có thể do remote không trả, selector/policy khác, asymmetric path, anti-replay/auth fail, capture/counter reset hoặc traffic không tạo response. Kết luận phải dựa **cả hai gateways/SA generations**.

### 17.8. Mất state trên HA firewall hoặc NAT

Sau B trở thành active, new TCP/443 PASS nhưng C1 established reset; HA sync chưa bao gồm NAT mapping hoặc connection-state transfer. Cần read session-sync errors, NAT entry continuity, TCP 5-tuple/sequence, vendor capability và app behavior. **Không flush session tables** để chứng minh state sync lỗi; việc flush là hành động gây lỗi.

### 17.9. Overlap subnet và local route thắng VPN

Một local subnet/connected route hoặc docker/Kubernetes bridge có prefix đụng mạng cloud. Sau failover, metrics thay hoặc PBR khác làm connected route thắng VPN. Đọc IPAM/VPN route prefixes và specific dest lookup trong **nguồn gây lỗi**, không đổi DNS trước.

### 17.10. Reply path đi qua NAT gateway khác

Forward qua VPN B, nhưng cloud route/policy đưa reply qua public NAT gateway hoặc firewall khác, đổi source/destination tuple và state; TCP fail. Phải inspect cloud subnet route, effective next hop, NAT/firewall path và partner app logs.

## 18. Checklist phát hiện nhầm lẫn giữa hiệu lực chính sách và kết quả

### 18.1. Các bằng chứng hay bị dùng sai

| Nhận định vội | Vì sao không đủ | Bằng chứng bổ sung cần có |
| --- | --- | --- |
| `IKE/IPsec UP` nên VPN khỏe | Có SA nhưng không có route/allowed traffic | Selector + counters per direction + test flow |
| `BGP Established` nên failover xong | Best route/FIB/return có thể sai | Route lookup đúng VRF + capture + cloud reply |
| `Default route OK` nên mọi service OK | More-specific route/PBR có thể thắng | Lookup cho exact destination |
| `Ping PASS` nên TCP cũ sống | ICMP là flow khác, không đo NAT state TCP | Long-lived C1 TCP 5-tuple/seq/heartbeat |
| `New curl PASS` nên session continuity PASS | Curl tạo C2 mới | C1 state/retransmit, no reconnect evidence |
| `Gateway B shows encrypted bytes` nên reply OK | Only outbound counter | Decrypt/return/remote logs |
| `HA synchronized` nên zero TCP reset | Sync phạm vi/protocol/latency có thể thiếu | C1/NAT mapping và vendor support |
| `Server 403` là route fail | HTTP tới app/WAF đã diễn ra | Source public IP/auth/allowlist |
| `SA counters reset` nghĩa tunnel down | Rekey/SA generation có thể đổi | Compare SA lifetime, peer events |
| `traceroute một lần` là đường thật cho mọi flow | ECMP hashing/ICMP handling khác | Flow-aligned route/packet evidence |
| `VPN backup dùng UDP4500` là đủ | DNS/TCP/TLS application còn nhiều tầng | 5-tuple test + route/ACL/MTU |
| `No SYN at capture` nghĩa firewall drop | Wrong interface/NAT/ESP/capture loss | Correct tap/peer logs/filter completeness |
| `RTO=0 vì website reload được` | App reconnect che transport gap | Connection generations, p99 and error window |
| `No drop logs` nghĩa không drop | Log disabled/sampling/retention gaps | Counters and captures multiple points |
| `Backup canary PASS` nghĩa production safe | Canary VRF/NAT/ACL khác production | Scope comparison, policy parity, impact risk |

### 18.2. Một đường backup tốt phải giữ chính sách bảo mật

Tuyến đúng không chỉ “kết nối được” mà còn phải đảm bảo traffic đi qua **đúng inspection points, đúng firewall zones, đúng logging/audit, đúng egress identity**. Tránh “giải quyết outage” bằng route leak bypass IDS/NGFW, split-tunnel traffic nội bộ ra Internet hay mở broad `any:any` firewall rule trên backup. Nếu security posture của B không tương đương A, **dừng trước khi chuyển production traffic** và báo gap cho owner.

## 19. Tình huống A — Peer BGP B Established, nhưng tuyến cụ thể còn đi A

**Bối cảnh:** Sau khi Tunnel A lỗi, BGP B ở trạng thái `Established` và aggregate `10.40.0.0/16` được chọn qua B. Duy nhất ứng dụng `10.40.5.20:443` vẫn timeout.

~~~text
10.40.0.0/16 via Tunnel B (BGP)
10.40.5.0/24 via Tunnel A (static, stale)
~~~

**Kiểm chứng:** Đọc FIB cho `10.40.5.20` trong VRF nguồn; `/24` thắng `/16` bất kể metric vì longest-prefix match. Đối chiếu counters SA A/B và remote-side route. **Kết luận:** BGP backup có route nhưng data-plane flow vẫn đi stale next hop A. Không xóa static route production trước khi owner xác nhận tracking và rollback.

## 20. Tình huống B — Request đi B, SYN-ACK trả về A

**Bối cảnh:** TCP SYN từ `192.0.2.20` tới `10.40.5.20:443` được cloud nhận qua Tunnel B nhưng SYN-ACK theo cloud return route qua Tunnel A đã down.

**Kiểm chứng:** BGP advertisements hai đầu, cloud route về source thực **sau NAT**, SA encrypt/decrypt counters và TCP captures C1–C5. Với stateful firewall, xem zone/session ownership. **Kết luận:** Forward route B đúng nhưng **return path sai**, chưa thể nói backup healthy.

## 21. Tình huống C — New HTTPS PASS, existing SSH/DB session FAIL

**Bối cảnh:** `curl` mới sau failover trả 200; SSH và DB TCP connections mở trước sự kiện đều reset.

**Kiểm chứng:** Phân biệt C1 (trước) và C2 (sau) theo source port/5-tuple/connection generation. Đọc NAT/conntrack của A/B, HA state-sync status và TCP RST/retransmission. **Kết luận:** New-flow recovery PASS, **session continuity FAIL**. Không báo zero disruption bằng kết quả C2.

## 22. Tình huống D — Gateway B đổi public NAT IP

**Bối cảnh:** API partner chỉ allow `198.51.100.72` (A); sau failover B SNAT thành `198.51.100.73` và partner timeout hoặc trả 403.

**Kiểm chứng:** NAT rule/mapping, partner firewall logs, route/VRF và HTTP proxy identity nếu có. Một site public vẫn HTTPS 200 không chứng minh partner allowance. **Kết luận:** Route backup có thể đúng nhưng egress source không được phép; không mở `any:any` hoặc tắt WAF.

## 23. Tình huống E — BFD/DPD false positive gây flap

**Bối cảnh:** Underlay Internet jitter hoặc gateway CPU cao làm BFD/DPD missed packets, routing đổi A↔B liên tục dù physical link chưa mất.

**Kiểm chứng:** Device event timestamps, BFD/DPD intervals, BGP last-down, interface errors, underlay jitter, FIB transitions và client reconnect. **Kết luận:** Phát hiện “nhanh” quá mức có thể hại availability. Điều chỉnh detection/hysteresis theo SLO và approval, không chỉ giảm timer để đo RTO đẹp.

## 24. Tình huống F — Failback còn nguy hiểm hơn failover

**Bối cảnh:** Tunnel A vừa hồi, tự động thắng B; A lại rớt sau 20 giây, gây liên tiếp A→B→A→B. New requests phần lớn thành công, long-lived gRPC streams đứt.

**Kiểm chứng:** Route/HA transition count, TCP connection generations, BGP route stability, state-sync lag và app errors. **Kết luận:** Failback là một sự kiện chuyển đường riêng; cần đánh giá manual failback/stability window theo thiết kế, không tự tin route tự quay lại sẽ không mất state.

## 25. Tình huống G — Backup VPN MTU thấp, request nhỏ OK

**Bối cảnh:** TCP handshake và HTTPS health nhỏ thành công qua B, còn response lớn timeout với retransmissions.

**Kiểm chứng:** ESP/NAT-T overhead, PMTU/MSS, ICMP Fragmentation Needed hoặc IPv6 Packet Too Big, sizes/capture và app/storage latency; test kích thước có hạn mức trong lab. **Kết luận:** Có thể PMTU blackhole, không đủ để khẳng định chỉ từ một request lớn; không đổi MTU hàng loạt.

## 26. Tình huống H — Active-active ECMP và mất state khi rehash

**Bối cảnh:** Hai tunnels A/B phân phối flows theo hash. Khi A mất, flows từng dùng A được đưa qua B, nhưng firewall B không có session/NAT state.

**Kiểm chứng:** Per-flow path/5-tuple, ECMP hash, gateway state sync, TCP resets và return hashing. Một traceroute qua B không đại diện mọi flows. **Kết luận:** ECMP convergence không đồng nghĩa TCP session preservation.

## 27. Tình huống I — Graceful Restart giữ stale route

**Bối cảnh:** BGP GR duy trì FIB route A dù primary data-plane down; cloud B vẫn UP nhưng packets theo A bị blackhole cho tới khi stale timer kết thúc.

**Kiểm chứng:** Graceful restart/stale route flags, BGP last-down, route withdrawal/FIB timestamps, SA drops và app probe gaps. **Kết luận:** Route preservation có thể kéo dài outage nếu data-plane thật hỏng. Thay GR/health policy chỉ sau khi có design review.

## 28. Tình huống J — IPsec SA B UP nhưng chỉ bao phủ một nguồn

**Bối cảnh:** Canary từ `192.0.2.20` PASS, traffic từ subnet khác fail. Tunnel B CHILD_SA chỉ có selector `192.0.2.0/24 ↔ 10.40.0.0/16`.

**Kiểm chứng:** SA selectors, source IP sau NAT, VRF, firewall zones, route và counter deltas theo source prefix. **Kết luận:** Một canary không thể chứng minh backup đã phục vụ mọi nguồn. Lập ma trận prefixes/ports trọng yếu.

## 29. Tình huống K — Cloud spoke route không cùng đường VPN backup

**Bối cảnh:** Cloud VPN/BGP B UP, VPC/VNet/attachment thứ nhất PASS; một spoke subnet khác FAIL.

**Kiểm chứng:** Effective subnet/hub/TGW/VWAN/Cloud Router routes, route propagation/UDR, cloud firewall/NSG/NACL, source/return prefix và NAT state. **Kết luận:** Cloud tunnel UP không chứng minh từng spoke route đã đúng. Đội cloud cần cung cấp flow/route evidence của subnet lỗi.

## 30. Tình huống L — Existing gRPC reconnect che mất transport

**Bối cảnh:** UI ứng dụng vẫn “connected” sau A→B, nhưng gRPC connection đổi source port, streams restart và một số messages được gửi lại.

**Kiểm chứng:** TCP 5-tuples trước/sau, connection_generation, HTTP/2 GOAWAY/RST_STREAM, gRPC stream IDs, message sequence/acks và dedup logs. **Kết luận:** Application-level recovery có thể thành công nhưng **phiên transport cũ không tồn tại**; phải báo hai kết quả riêng.

## 31. Tình huống M — Canary FAIL: dừng trước khi chuyển production

**Bối cảnh:** Canary VRF dự kiến đi B; packet SYN có ở on-prem B outbound, cloud nhận nhưng reply route sai, không thấy SYN-ACK về client.

**Xử lý an toàn:** Không cắt A. Ghi source/VRF/5-tuple, tunnel counters và cloud return route, chuyển owner xử lý, giữ nguyên baseline và chạy canary lại khi được phép. **Kết luận:** Dừng controlled failover do preflight FAIL là hành động bảo vệ hệ thống đúng đắn.

## 32. Tình huống N — Windows split tunnel bị đổi thành full tunnel

**Bối cảnh:** Trước failover, chỉ `10.40.0.0/16` qua VPN. Sau B được chọn, default hoặc cặp `0.0.0.0/1` và `128.0.0.0/1` vô tình đưa Internet qua VPN B; internal HTTPS PASS nhưng SaaS lỗi allowlist/latency.

**Kiểm chứng:** Windows `Get-NetRoute`/`Find-NetRoute` theo **đích public và private**, DNS/NRPT, source IP, VPN vendor policy và proxy. **Kết luận:** Failover **không đạt về tuyến và bảo mật** dù internal reachability PASS. Áp rollback theo owner, không sửa ngẫu nhiên route của người dùng.

## 33. Bảng kết luận nhanh

| Quan sát | Ưu tiên kiểm tra | Không được kết luận |
| --- | --- | --- |
| Tunnel B UP, BGP Established, TCP FAIL | FIB/VRF/PBR, selectors, ACL và chiều về | Data plane khỏe |
| `/24` qua A vẫn còn, `/16` qua B | More-specific stale route | B tự động thắng A |
| SYN đi B, reply về A | Cloud/on-prem reverse route, stateful NAT | DNS sai |
| New C2 PASS, existing C1 reset | HA state synchronization/NAT 5-tuple | Zero session loss |
| B dùng IP public khác A | Partner allowlist, egress identity | Tunnel B không hoạt động |
| BFD flap liên tục | Underlay jitter/CPU/timers | App server hỏng |
| Primary hồi rồi A↔B rung | Failback/hysteresis/hold-down | Một lần failover đã kết thúc |
| HTTP nhỏ PASS, lớn stall | PMTU/MSS, ICMP PTB, app capacity | Mọi payload đều đi được |
| ECMP flow này tốt, flow khác lỗi | Flow hashing/state ownership | Cả hai tunnels chết |
| BGP GR giữ stale route | FIB programming/forwarding state | BGP session đủ chứng minh recovery |
| Canary source A PASS, source B FAIL | Traffic selector/NAT/ACL scope | Toàn bộ VPN backup sẵn sàng |
| Cloud spoke khác nhau | Per-subnet route/attachment/firewall | Cloud VPN down toàn bộ |
| SA counters reset gần lúc rekey | SA generation, clock and packet evidence | Outage chắc chắn |
| Windows Internet đổi egress | Split/full tunnel route leak | Route backup không ảnh hưởng chính sách |
| App gRPC tự reconnect | TCP state vs app recovery | Connection cũ sống |
| Canary B không có return | Failover-readiness gate | Phải cắt primary để kiểm chứng |

## 34. Mẫu biên bản kiểm chứng failover và session continuity

Các dữ liệu sau đều **giả định**, không phải trạng thái hệ thống thật. Dùng mẫu để buộc người điều tra phân biệt **route, data plane và phiên đang giữ trạng thái**.

~~~yaml
incident_id: NET-VPN-HYBRID-20261208-009
lesson: "Kiểm chứng failover mà không làm sai tuyến hoặc mất kết nối đang giữ trạng thái"
status: investigating
change_control:
  change_id: "CHG-EXAMPLE-009"
  approved: "chưa xác minh"
  oob_management_access: "chưa xác minh"
  rollback_procedure: "cần owner xác nhận"
  abort_owner: "on-prem network on-call"
  test_level: "baseline / canary / controlled failover"
timeline:
  baseline_at: "2026-12-08T10:15:00+07:00"
  failure_event_t0: "chưa xảy ra trong ví dụ"
  detection_t1: "chưa đo"
  route_convergence_t2: "chưa đo"
  first_bidirectional_tcp_t3: "chưa đo"
  first_https_response_t4: "chưa đo"
  application_slo_recovery_t5: "chưa đo"
  clock_offset_between_devices: "chưa xác minh"
topology:
  primary: "Tunnel A / WAN1"
  standby: "Tunnel B / WAN2"
  shared_failure_domain: "cần kiểm tra"
  ha_mode: "active-passive/active-active; chưa xác minh"
  session_sync: "supported? status? mapping sync? chưa xác minh"
  on_prem_vrf: "PROD"
  source_client: "192.0.2.20"
  destination_fqdn: "svc.corp.example.test"
  destination_ip: "10.40.5.20"
  destination_protocol_port: "TCP/443"
  ip_family: IPv4
routing:
  on_prem_prefix_before: "10.40.0.0/16 via Tunnel A"
  on_prem_prefix_expected_after: "10.40.0.0/16 via Tunnel B"
  exact_destination_fib: "chưa đọc"
  more_specific_routes: "chưa rà"
  pbr_and_vrf: "chưa rà"
  cloud_return_route_to_source: "chưa đọc"
  default_route_expected: "WAN local"
  default_route_after: "chưa đo"
  bgp_and_bfd_status: "chưa ghi"
  bgp_gr_stale_routes: "chưa kiểm tra"
ipsec:
  ike_child_sa_a: "chưa ghi"
  ike_child_sa_b: "chưa ghi"
  traffic_selectors: "chưa so"
  dpen_and_rekey_events: "chưa so"
  tunnel_a_encrypted_decrypted_delta: "chưa đo"
  tunnel_b_encrypted_decrypted_delta: "chưa đo"
policy_and_state:
  firewall_zone_forward: "chưa xác minh"
  firewall_zone_return: "chưa xác minh"
  nat_rule_before: "chưa xác minh"
  nat_rule_after: "chưa xác minh"
  public_source_before: "chưa xác minh"
  public_source_after: "chưa xác minh"
  partner_allowlist: "chưa đối chiếu"
  existing_conntrack_c1: "chưa đo"
  state_sync_for_c1: "chưa đo"
tests:
  backup_canary_tcp_new: "NOT_TESTED"
  backup_canary_https_readonly: "NOT_TESTED"
  reverse_path: "NOT_VERIFIED"
  tcp_c1_opened_before: "NOT_STARTED"
  tcp_c1_survived: "UNKNOWN"
  tcp_c1_rst_or_retransmits: "chưa đo"
  app_reconnect_generations: "chưa đo"
  tcp_c2_opened_after: "NOT_TESTED"
  grpc_or_udp_session: "nếu ứng dụng cần"
  large_payload_and_mtu: "chưa đo"
  failback_stability: "chưa đo"
  route_policy_and_security_equivalent: "chưa xác minh"
acceptance:
  forwarding_via_b: true
  return_via_b_or_approved_symmetric_design: true
  no_unintended_default_route_change: true
  no_unauthorized_public_source_ip: true
  session_continuity_required: "phải chốt theo hợp đồng và ứng dụng"
  new_connection_rto_ms_max: "đặt theo SLA thực"
  application_error_budget: "đặt theo SLO thực"
  failback_flaps_max: 0
observed:
  - "Chưa có kết quả controlled failover; template học thuật"
hypotheses:
  - "Stale more-specific route có thể giữ traffic qua A"
  - "Return route của cloud có thể còn qua A"
  - "NAT/conntrack mapping có thể không sync giữa A và B"
not_proven:
  - "Chưa chứng minh C1 TCP session sống sót"
  - "Chưa đo source IP partner nhận sau chuyển đường"
  - "Chưa đọc FIB thực tại cả hai đầu"
next_actions:
  - "Đọc baseline RIB/FIB, selectors, route policy, NAT/state sync"
  - "Kiểm tra canary qua B mà không cắt production path"
  - "Có phê duyệt/OOB/rollback mới làm controlled transition"
  - "Đo old/new connections và chiều về riêng"
changes_made: "Không cắt tunnel, không flush conntrack, không đổi firewall"
owners: "on-prem network, cloud network, VPN/firewall, application SRE"
security:
  include_psk_or_private_key: false
  pcap_and_route_logs: "restricted RBAC/retention"
~~~

Khi dùng thực tế, phải thay các giá trị giả định bằng **log/counter có timestamp, thiết bị/VRF/SA identifier, source IP:port thật và nơi kiểm tra**. Trường chưa có bằng chứng phải giữ `UNKNOWN` hoặc `NOT VERIFIED`, không đánh dấu `PASS`. Không lưu PSK, IKE keying material, private keys, secrets, raw PCAP hoặc session maps nhạy cảm vào ticket không được cấp quyền.

## 35. Bài tập thực hành và đáp án định hướng

### Bài A — “BGP Established” có chứng minh đường B sống?

**Đề:** Peer B Established nhưng API TCP/443 timeout. **Đáp án:** Chưa; cần FIB/VRF lookup, IPsec selector/counters hai chiều, firewall/NAT và TCP/HTTPS response.

### Bài B — Route cụ thể hơn

**Đề:** `10.40.0.0/16` qua B metric 10, `10.40.5.0/24` qua A metric 1000. IP `10.40.5.20` chọn gì? **Đáp án:** `/24` qua A nếu còn active; prefix length thắng metric.

### Bài C — Đường về sai

**Đề:** SYN đến cloud qua B, SYN-ACK quay A đã lỗi. **Đáp án:** TCP không hoàn tất; đọc cloud return route theo source sau NAT và stateful policy.

### Bài D — Session cũ vs mới

**Đề:** New `curl` trả 200, C1 SSH session cũ bị reset. **Đáp án:** New-flow PASS, C1 continuity FAIL; không báo “zero loss”.

### Bài E — NAT state không đồng bộ

**Đề:** Gateway B không có NAT mapping cho C1, TCP 5-tuple sau dịch đổi. **Đáp án:** Established TCP khó sống; xác minh HA state sync, reverse NAT và app reconnect.

### Bài F — Partner allowlist

**Đề:** Public EIP A được allow, B khác EIP; generic Internet vẫn PASS. **Đáp án:** Kiểm tra partner observed source, NAT/proxy identity và ACL, không mở broad allow.

### Bài G — BFD flap

**Đề:** Underlay jitter làm BFD đánh A down/up liên tục. **Đáp án:** Đo CPU/latency/loss và BGP transitions; review timers/hysteresis theo owner, không giảm interval hơn nữa.

### Bài H — Failback

**Đề:** A hồi rồi tự thắng B, lại chết sau 20s khiến gRPC reconnect. **Đáp án:** Đây là nhiều transitions; theo dõi state, failback stability/manual policy và SLO.

### Bài I — MTU

**Đề:** Handshake TCP PASS, response lớn stall trên B. **Đáp án:** Điều tra PMTU/MSS/ESP/NAT-T/ICMP PTB và application storage, không chỉ BGP.

### Bài J — ECMP

**Đề:** Một ECMP flow lỗi, flow khác tốt. **Đáp án:** Per-flow hashing và gateway/NAT session ownership có thể khác; không suy cả B hỏng.

### Bài K — Stale route

**Đề:** GR giữ A trong FIB khi A không chuyển packet. **Đáp án:** Kiểm tra stale lifetime, BGP withdrawal/FIB install và application RTO; control route giữ lại có thể gây blackhole.

### Bài L — Source selector

**Đề:** Canary subnet X PASS, subnet Y FAIL trên B. **Đáp án:** So CHILD_SA selectors, NAT-before-IPsec, firewall zones, PBR và reverse route theo nguồn.

### Bài M — Windows split/full

**Đề:** Sau chuyển tunnel, Windows Internet đi VPN dù chỉ cần nội bộ. **Đáp án:** Kiểm tra default/`0/1+128/1`/more-specific routes, metrics và VPN policy; đây có thể là route leak.

### Bài N — SA rekey

**Đề:** Counter SA reset về 0 nhưng TCP C1 truyền liên tục. **Đáp án:** Xem SA generation/rekey timestamps, không tự kết luận tunnel down từ counter reset.

### Bài O — RTO

**Đề:** T0 failure=0, FIB B=1,5 s, TCP mới=2 s, HTTPS=2,7 s. **Đáp án:** New TCP RTO 2 s, HTTPS RTO 2,7 s; chưa biết C1 continuity.

### Bài P — gRPC reconnect

**Đề:** App nói “connected”, nhưng TCP source port đổi sau failover. **Đáp án:** Có thể đã reconnect; cần connection generation/stream IDs/message sequence để xác nhận mất phiên.

### Bài Q — Canary B FAIL

**Đề:** Canary qua B không nhận reply, người trực muốn cắt A để thử. **Đáp án:** Dừng; đo cloud return/ACL/NAT và sửa theo approval trước khi production transition.

### Bài R — Thay nhiều biến

**Đề:** Muốn đồng thời đổi BFD, BGP, MTU, NAT và firewall cho “failover tốt”. **Đáp án:** Không; mất khả năng quy nguyên nhân, mở rủi ro outage/security. Đo baseline, chọn một giả thuyết, canary và rollback.

### Bài S — An toàn bằng chứng

**Đề:** Người trực muốn dán PSK/IKE SA key và PCAP đầy đủ vào ticket công khai. **Đáp án:** Không. Redact logs, giữ secrets và PCAP ở nơi quản trị đúng RBAC/retention.

### Bài T — Failover đúng chính sách

**Đề:** HTTPS nội bộ PASS qua B nhưng traffic bỏ qua NGFW inspection bắt buộc. **Đáp án:** Không đạt acceptance criteria; backup phải giữ route *và* security posture theo thiết kế.

## Checklist cuối buổi kiểm chứng

1. Có **owner, approval, change window, OOB, rollback và abort triggers**?
2. Đã xác minh chính xác source/destination IP:port, FQDN, protocol, VRF và thời gian?
3. Có vẽ **cả forward lẫn reverse path** A/B và các stateful hops?
4. Đã đọc IKE/CHILD_SA, traffic selectors, DPD/BFD, BGP session và SA rekey?
5. Có kiểm tra RIB **và FIB** theo exact destination, more-specific routes, PBR/ECMP?
6. Có tránh split/full tunnel route leak làm đổi default Internet path?
7. Có chứng cứ traffic qua B bằng **encrypt/decrypt counters và log hai chiều**?
8. Có kiểm tra cloud per-subnet routes, firewall/ACL và return route tới source sau NAT?
9. Có xác minh public source/partner allowlist và policy inspection trên B?
10. Có phân biệt **canary mới C2** với **established C1** trước failover?
11. Có theo dõi C1 5-tuple, RST/retransmits, NAT mapping và HA state synchronization?
12. Có thống kê app reconnect/HTTP2/gRPC stream restarts riêng với TCP continuity?
13. Có thử payload lớn/MTU/MSS/PMTUD khi đổi từ dedicated circuit sang VPN?
14. Có đo detection, control convergence, FIB, first TCP/HTTPS success và app SLO riêng?
15. Có ghi clock offset, sampling gaps, SA generation và capture-drop stats?
16. Có so đúng CNI/host/VM source routes nếu traffic phát từ nested network?
17. Có tránh dùng `ping`/một traceroute thay cho TCP/HTTPS flow và return proof?
18. Có stop ngay nếu backup canary FAIL hoặc tuyến/policy của traffic khác bị sai?
19. Có xét **failback/route flap** và kiểm tra restored primary bằng phương pháp an toàn?
20. Biên bản có **observed/hypothesis/not proven**, evidence, owner và next safe test?

## Ghi nhớ

**Failover được kiểm chứng khi đường mới chuyển đúng lưu lượng, đúng chính sách và đưa được phản hồi về ứng dụng; không chỉ khi VPN/BGP báo UP.** BGP convergence, route/FIB, IPsec data plane và application recovery là những mốc khác nhau. Phải đo **new TCP/HTTPS recovery** riêng với **existing-session continuity**: một TCP/UDP/gRPC flow đang mở cần 5-tuple, NAT/conntrack và stateful firewall/return routing phù hợp; ứng dụng tự reconnect không đồng nghĩa giữ nguyên phiên cũ. Trước controlled failover, ưu tiên baseline và canary đã phê duyệt, đo cả chiều đi/về; nếu route backup, security posture hoặc return path chưa đạt thì **dừng trước khi cắt primary**. Mọi thay đổi phải có chủ sở hữu, bằng chứng, phạm vi, canary và rollback, không làm sai tuyến hay phá state chỉ để chứng minh failover.
