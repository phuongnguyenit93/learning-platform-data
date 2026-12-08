# Khoanh vùng kết nối site-to-site, đường riêng và đường Internet dự phòng

Ứng dụng tại trung tâm dữ liệu A gọi `https://orders.corp.example/api/health` ở trung tâm dữ liệu B. Thông thường, traffic đi qua **đường thuê riêng**; khi kết nối này gián đoạn, hệ thống dự kiến chuyển sang **site-to-site IPsec trên Internet dự phòng**. Một ngày, giám sát cho thấy IPsec tunnel vẫn `UP`, một số BGP neighbors vẫn `Established`, `ping` gateway thành công, nhưng HTTPS từ subnet ứng dụng bị timeout. Việc đổi route hoặc restart VPN ngay có thể làm mất các phiên hoạt động và phá dấu vết.

Muốn khoanh vùng đúng, cần phân biệt **LAN, private circuit/Internet underlay, VPN IKE/IPsec, định tuyến tới subnet đích, NAT/firewall, chiều trả về và ứng dụng DNS–TCP–TLS–HTTP**. Mục tiêu của bài trong chương **VPN và kết nối lai** thuộc module **NETWORK_TROUBLESHOOTING** là dùng packet, log, route và counter ở đúng ranh giới để xác định nơi traffic dừng hoặc chuyển sai, **không đổi cấu hình theo phỏng đoán**.

> **Phạm vi và an toàn:** các địa chỉ `10.10.20.0/24`, `10.30.40.0/24`, `192.0.2.1`, `198.51.100.2` và tên miền `corp.example` chỉ để minh họa; không phải IP thật. Linux, thiết bị VPN/firewall, cloud VPN và SD-WAN có công cụ/semantics khác nhau. Chỉ đọc hệ thống có quyền, lọc logs/capture để tránh lộ public peer, tenant IP hoặc credentials. **Không** flush SA/conntrack, disable IPsec, clear routes, shutdown đường riêng, chỉnh BGP preference, bật allow-all, tắt mTLS hoặc chạy stress test để “thử”.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **private circuit**, **Internet underlay**, **IPsec site-to-site overlay** và **đường đi ứng dụng end-to-end**.
2. Lập traffic matrix theo source/destination subnet, protocol, VRF, expected primary/backup path và chiều về.
3. Đọc trạng thái IKE SA, CHILD SA, ESP/NAT-T, traffic selectors, SPI, DPD, rekey và per-direction counters với giới hạn của mỗi dấu hiệu.
4. Phân biệt **policy-based** với **route-based VPN**; kiểm FIB, policy routing, VRF, route selectors, VTI/XFRM và next hop.
5. Khoanh lỗi private circuit, BGP/BFD/static routes và failover/failback sang VPN Internet bằng timeline.
6. Phân tích NAT, firewall, asymmetric return path, session state/conntrack, source preservation.
7. Bắt packet ở các điểm **before encrypt, WAN ESP/UDP4500, after decrypt, backend**, đối chiếu hai chiều và counter epochs.
8. Nhận diện PMTU/MSS/ICMP Packet Too Big, DNS split-horizon, TCP connect/retransmission, TLS và HTTP/gRPC errors.
9. Dùng probe có giới hạn và lệnh read-only trên Linux/router hoặc telemetry cloud phù hợp.
10. Ghi báo cáo tái hiện được cùng giả thuyết, bằng chứng, mức tin cậy, owner và cách xác minh sau thay đổi được duyệt.

## 2. Topology ba lớp của mạng lai

```mermaid
flowchart LR
    subgraph A["Site A"]
      C["Client 10.10.20.15<br/>apps subnet 10.10.20.0/24"] --> GA["CPE / VPN Gateway A"]
    end
    subgraph B["Site B / Cloud"]
      GB["CPE / VPN Gateway B"] --> S["Server 10.30.40.25<br/>server subnet 10.30.40.0/24"]
    end
    GA <--> |"Primary: private WAN / leased circuit"| GB
    GA <--> |"Backup: IPsec site-to-site over Internet"| GB
```

Private WAN có thể là leased Ethernet, MPLS L3VPN, cloud direct interconnect hoặc SD-WAN transport. Internet dự phòng có thể là một **VPN IPsec đã dựng sẵn**, tunnel chỉ dựng khi primary fail, hoặc **direct Internet egress** cho một số ứng dụng. “Đã chuyển sang Internet” **không nhất thiết nghĩa traffic vẫn được mã hóa**; cần xác định kiến trúc mong muốn và trust boundary.

| Lớp | Trạng thái thường quan sát | Điều **chưa** được chứng minh |
| --- | --- | --- |
| Client LAN | Link UP, gateway ARP/ND OK | Có route tới remote subnet |
| Private circuit | CE/PE interface UP, carrier/provider status | Carrier không đồng nghĩa end-to-end reachability |
| Internet transport | Có route tới public IP peer | UDP500/4500/ESP hai chiều được phép |
| IKE control | IKE SA established | Có CHILD SA đúng selectors và packet payload |
| IPsec data | CHILD SA active, encrypt/decrypt counters | Request ứng dụng đã match SA |
| Routing | BGP Established, static route tồn tại | Route được **FIB chọn**, đúng VRF/source |
| Policy/state | Firewall allow, NAT/conntrack entry | Reply đến client/app thành công |
| Application | TCP/TLS/HTTP response | Request nghiệp vụ đúng, không chỉ HTTP status |

**VPN tunnel UP** và **BGP Established** chỉ là hai thành phần, không phải health check end-to-end cho mọi prefix/port.

## 3. Traffic matrix và câu hỏi đầu tiên

Một lỗi “VPN chập chờn” có thể chỉ xảy ra ở subnet mới, một protocol hay một hướng. Ghi tối thiểu:

| Thuộc tính | Ví dụ | Tác động chẩn đoán |
| --- | --- | --- |
| Source IP/subnet | `10.10.20.15/24` | Route/PBR, IPsec selectors, firewall |
| Destination IP/subnet | `10.30.40.25/24` | Longest-prefix match, remote return |
| Hostname | `orders.corp.example` | DNS split-horizon có thể trả public IP |
| Protocol | TCP/443 | TCP/TLS khác ICMP health probe |
| Source zone/VRF | `apps-vrf` | Table khác route lookup mặc định |
| Expected active path | Private circuit | So với path thực trước outage |
| Backup path | IPsec VTI over ISP | Có route, SA, NAT-T, firewall? |
| Return direction | B→A tới `10.10.20.15` | Stateful firewall/NAT và asymmetry |
| Test time | UTC và local offset | Ghép BGP/BFD/IKE logs và app |
| Session age | New TCP hoặc long-lived | Failover có thể chỉ làm đứt old flows |

Hỏi rõ: A→B hay B→A? Một hay nhiều subnets? Chỉ kết nối mới hay đã tồn tại? DNS, TCP, TLS hay HTTP fail? Chỉ sau failover hay trước đó? Đừng quét toàn CIDR/port để trả lời; dùng metrics/log hiện có và một probe có quyền.

## 4. Từ source tới backend: các ranh giới

```text
Client socket / DNS
  → LAN A: ARP/ND, default gateway, VLAN, ACL
  → Gateway A: ingress, source VRF, FIB + policy route
    → Primary private circuit                    ┐
    → Backup: IPsec encrypt + WAN ESP/UDP4500    ├→ Gateway B
                                                  ┘
  → Gateway B: decrypted packet / private interface ingress
  → routing, firewall, optional NAT
  → LAN B, backend TCP/TLS/HTTP
  ← reverse route/security state/return transport back to A
```

Nếu capture trước mã hóa ở A có SYN nhưng backend B không thấy, phải tách: selector/SA, encrypt counter, WAN departure, WAN arrival, decrypt, remote FIB/ACL. **Không có packet trong một pcap** có thể do filter sai, traffic đi interface khác hoặc capture dropped — chưa chứng minh packet mất trên Internet.

## 5. Đường riêng khác site-to-site VPN ở điểm nào?

**Private circuit** thường cung cấp transport được nhà mạng quản lý (có thể L1, L2, L3). Interface `UP` chỉ biết trạng thái local carrier; CE–PE BGP session, MPLS labels, provider VRF, cloud interconnect attachment hoặc cross-connect có thể lỗi phía sau. **Private không tự nghĩa encrypted**.

**Site-to-site IPsec** xây security association giữa VPN peers. IKEv2 thường dùng UDP/500 để thiết lập, có thể chuyển sang UDP/4500 khi NAT traversal; ESP data dùng **IP protocol 50** (không TCP/UDP port) hoặc **ESP encapsulated trong UDP/4500** khi NAT-T. Bên trong tunnel có inner source/destination IP khác public peer IP.

**Internet backup** còn cần chú ý: public peer reachability, ISP NAT/firewall, DNS public peer IP nếu dùng FQDN, path MTU/fragmentation và return traffic. Ping public peer không xác nhận ESP/NAT-T sẽ hoạt động.

## 6. Phân biệt underlay và overlay bằng hai route lookups

Với mô hình route-based, gateway A cần:
 
- Route **public peer B** `198.51.100.2` qua **ISP WAN** ngoài tunnel.
- Route **private backend B** `10.30.40.25` qua **private circuit hoặc tunnel** theo policy/VRF.
 
```bash
# Ví dụ chỉ đọc trên Linux gateway có quyền; interface/addresses minh họa.
ip -br link
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 198.51.100.2
ip -4 route get 10.30.40.25 from 10.10.20.15
```

`ip route get` mô phỏng lookup; không phát packet, không kiểm ACL/xfrm/NAT. Nếu host dùng VRF, fwmark hoặc policy rules theo ingress interface, output của một host-local lookup **chưa tương đương forwarded traffic**. Kiểm effective table, source, input interface/marks và owner của policy.

**Bẫy nghiêm trọng:** sau failover, route tới **public peer** bị học qua chính tunnel (recursive/loop). VPN SA vẫn có thể hiển thị vài giây “UP” nhưng keepalive/rekey dần fail. Kiểm underlay escape route trước khi sửa proposals.

## 7. Route-based VPN và policy-based VPN

| Đặc điểm | Route-based IPsec | Policy-based IPsec |
| --- | --- | --- |
| Traffic selection | Route/PBR/VRF tới VTI/XFRM/tunnel interface + SA binding | Security Policy Database (SPD) selectors và routing |
| Nhiều prefixes | BGP/static routes qua tunnel | Traffic selectors/child policies tương ứng |
| Lỗi thường gặp | Route đã vào VTI nhưng SA/underlay/return không phù hợp | Subnet mới không nằm trong TSi/TSr hoặc SPD bypass |
| Dấu vết | VTI/XFRM interface stats, route table và SA stats | SPD policy, SA selectors, counters |
| Bẫy | VTI RX/TX tăng chưa chứng minh peer decrypt | Route đúng chưa nghĩa selector match |

Một số vendor kết hợp cả hai kiểu; XFRM interface có thể dùng interface ID/marks, route/SA match theo nhiều điều kiện. Không cứng nhắc rằng “có interface tunnel thì không cần traffic selectors”.

## 8. IKE SA, CHILD SA và per-direction packet counters

| Thành phần | Diễn giải | Không tự chứng minh |
| --- | --- | --- |
| IKE SA | Peer đã thương lượng kênh điều khiển/authentication | Data-plane SA cho cặp subnet/port |
| CHILD SA | ESP security associations cho data selectors | Flow của ứng dụng đã match |
| Traffic selectors | TSi/TSr, address/protocol ranges được bảo vệ | FIB/ACL chọn đúng đường |
| SPI inbound/outbound | Xác định SA theo direction | Old/new flows duy trì sau rekey |
| Encrypted packets/bytes | Packets đi vào SA encrypt | Remote đã nhận |
| Decrypted packets/bytes | ESP đã được peer giải mã/chấp nhận | Backend app đã nhận |
| Replay/ICV failures | ESP protection checks báo lỗi | Chỉ ISP là nguyên nhân |
| Lifetime/rekey/DPD | Sự kiện state/control | Continuity mọi TCP connections |

Ví dụ: A `outbound encrypted +120`, B `inbound decrypted +119` trong cùng cửa sổ 30 giây không đủ kết luận đúng **một request** mất một packet, vì hai counter có thể chứa background traffic, khác clock/epoch, ESP keepalives hoặc packet dropped trước/sau counter. Cần 5-tuple inner, SPI, window, packet trace/sequence và accounting semantics.

## 9. IKEv2 logs: đang lỗi ở handshake hay data?

Trong IKEv2 thường có `IKE_SA_INIT`, `IKE_AUTH` và sau đó `CREATE_CHILD_SA` cho rekey/additional children; `INFORMATIONAL` có thể mang các thông điệp liveness/delete. Không nhầm thuật ngữ “phase 1/phase 2” của một số IKEv1 tài liệu với chính xác mọi exchange IKEv2.

| Log event | Giả thuyết ưu tiên | Điều kiểm tiếp |
| --- | --- | --- |
| `IKE_SA_INIT retransmit` | Peer/UDP500/4500 underlay không phản hồi | WAN capture cả hai peers, return NAT/firewall |
| `NO_PROPOSAL_CHOSEN` | Không có crypto suite/proposal tương thích | Approved proposal sets, version, control policy |
| `AUTHENTICATION_FAILED` | Identity/PSK/certificate/trust mismatch | Peer IDs, cert chain/time/trust, **không dump secrets** |
| `TS_UNACCEPTABLE` | Traffic selectors không tương thích | Local/remote CIDR/TSi/TSr, NAT order |
| `CHILD_SA established` | SA dữ liệu đã tạo | Counters theo traffic cần và routes |
| `DPD timeout` | Peer liveness replies không về | Underlay, peer CPU, NAT idle/state, logs hai bên |
| `Rekey collisions`/temporary duplicate | Peer transitions không đồng bộ | SA SPI/timestamps, rate/retransmits, vendor behavior |
 
Một peer ghi authentication failure còn peer kia chỉ ghi timeout: so logs **cùng UTC**, IP:port peer và packet arrival trước khi chỉnh proposals. Nếu UDP500/4500 không tới B, việc đổi PSK không có căn cứ.

## 10. ESP/NAT-T: UDP 4500 không phải toàn bộ tunnel

Thông thường IKE dùng UDP/500 và/hoặc UDP/4500, ESP trần là IP protocol 50; với NAT traversal, ESP đóng gói vào UDP/4500. Không mặc định IPsec tunnel chỉ dùng UDP/4500, cũng không mặc định mọi gói UDP/4500 đều là ESP data (có thể có IKE/keepalives).

```bash
# Chỉ khi được phép bắt headers trên WAN, tối đa 60 packets / 15 giây.
# Filter đủ cho ESP trần, IKE và NAT-T; không nhận diện inner payload.
sudo timeout -s INT 15s tcpdump -i wan0 -nn -s 160 -c 60 \
  'host 198.51.100.2 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Một số environment dùng IPv6 public peers nên filter `ip proto 50` là IPv4-specific; cần IPv6 protocol match phù hợp và xác nhận tool version. Trên cloud VPN managed gateway bạn có thể **không được capture ngay tại tunnel termination**; dùng gateway CloudWatch/diagnostic logs/telemetry do nhà cung cấp hỗ trợ và nguồn packet ở EC2/VNet/vNIC tương ứng, không bịa “ESP đã decrypt” khi chỉ có tunnel status.

**Không ghi raw pcap chứa secrets/PII hay phát tán peer identity**; chỉ capture metadata/headers theo quyền và kiểm thống kê `dropped by kernel` của collector trước khi dùng absence làm bằng chứng.



## 11. Kiểm IPsec trên Linux: đọc metadata, không lộ khóa

Nếu gateway sử dụng **strongSwan** với `swanctl` và bạn có quyền giám sát, có thể lấy tổng quan SAs:
 
```bash
# Command availability phụ thuộc strongSwan version, quyền VICI và host.
swanctl --list-sas
swanctl --list-conns

# Liệt kê policies trên Linux XFRM; lọc output theo quyền.
ip xfrm policy
```

Đọc: local/remote identity, IKE SA status, CHILD SA tên, outbound/inbound SPI, selectors, creation/rekey timestamps và byte/packet counters nếu bản tool xuất. **Không chạy `swanctl --terminate` hoặc `--initiate` để “refresh” tunnel**, vì có thể thay state hoặc gây ngắt kết nối. `swanctl --list-conns` cũng có thể tiết lộ peer/identity và cấu hình nhạy cảm; chỉ chia sẻ bản đã redact.

**Cảnh báo riêng với `ip xfrm state` và full config dumps:** một số output Linux XFRM có thể chứa **material mật mã/keys** hoặc thông tin SA nhạy cảm, tùy kernel/tool. Không dump toàn bộ `ip xfrm state`/`setkey -D` lên màn hình chia sẻ, ticket hay log công cộng; ưu tiên summary an toàn từ gateway/VPN management CLI hoặc chủ sở hữu trích **SPI/selector/counters đã ẩn key**. Đừng gửi PSK, private key, authentication secrets, certificate private material để giải thích log.

### 11.1. Thiết bị/network appliance và cloud managed VPN

Đối với firewall hãng, SD-WAN edge và cloud VPN, tên commands khác nhau. Thu **những trường tương đương**, không giả một CLI dùng mọi vendor:

| Nguồn telemetry | Trường tối thiểu |
| --- | --- |
| VPN peer status | Peer identity/public IP, IKE version, local/remote interface, current SA |
| IKE negotiation logs | Exchange, outcome, auth/TS error, DPD/rekey timestamps |
| CHILD SA stats | Inner selectors, SPI directions, encrypted/decrypted bytes/packets/errors |
| Gateway route/FIB | Active path, preferred next-hop, VRF, BGP state, policy route |
| Cloud gateway | Tunnel up/down, BGP advertised/received routes, metrics/logs, effective VPC/VNet/route tables |
| Firewall/NAT | Matching policy, translation tuples, allow/drop reason, conntrack state |
| Circuit/provider | CE–PE neighbor, service attachment/virtual interface, route advertisements, physical errors |

Nếu managed cloud không expose per-packet decrypted counters, ghi **NOT AVAILABLE** thay vì coi bằng 0. Cloud dashboards thường có refresh interval và có thể trễ sau sự cố; so sự kiện theo timestamps thay vì coi ảnh dashboard cuối incident là lịch sử hoàn chỉnh.

## 12. DPD, rekey và “tunnel UP” nhưng chỉ một chiều còn hoạt động

**Dead Peer Detection (DPD)** và liveness exchanges nhằm phát hiện peer không phản hồi theo cơ chế IKE đang dùng. Nhưng giữa hai lần kiểm, WAN có thể đứt **ngắn hơn timer**, NAT/firewall state hết hạn hoặc peer bị tải CPU cao; kết quả là data flow timeout trong khi UI vẫn hiển thị IKE SA đã thiết lập.

**Rekey** tạo/đổi SAs khi gần hết lifetime hoặc theo byte/packet limit. Có thể có giai đoạn overlapping old/new SPIs hợp lệ; nếu hai peers không đồng bộ, replay window, NAT mapping hoặc policy bị lệch, một số flows thất bại ngay thời điểm rekey. **Không kết luận rekey gây lỗi chỉ vì timeline trùng giờ**; cần đối chiếu SA counters, accepted/rejected SPIs và packet directions.

### 12.1. Timeline cần xây

```text
09:00:00Z  Primary private WAN route healthy
09:03:10Z  ISP jitter/packet loss begins
09:03:12Z  BFD/down or SLA threshold crossed
09:03:13Z  Route to subnet B moves to IPsec VTI
09:03:14Z  IKE SA still established, CHILD SA rekey in progress
09:03:15Z  Site A encrypt counter rises
09:03:16Z  Site B decrypt counter remains unchanged (if same SA/window)
09:03:22Z  New TCP SYN times out; old sessions retransmit
09:03:25Z  UDP4500 received on B WAN, decrypt errors logged
```

Đây là **dữ liệu giả định**, không phải kết luận cho một hệ thống thực. Timeline phân tách **detect→route flip→SA/data→application impact**, không gộp thành “VPN xuống 15 giây”. Nếu đồng hồ hai peers lệch, ghi offset/độ tin cậy; không khẳng định delta 1 ms từ timestamps chưa đồng bộ.

## 13. Traffic selectors: đúng tunnel nhưng thiếu một subnet

Ví dụ A có `10.10.0.0/16`, B có `10.30.0.0/16`. Sau khi thêm subnet app `10.11.50.0/24` ở site A, routing đã đưa traffic tới tunnel, nhưng **policy-based IPsec selector** vẫn chỉ cho `10.10.0.0/16`. Kết quả: một subnet khỏe, subnet mới fail. Trong một số deployments route-based, selectors có thể rộng nhưng **firewall, route tables và remote accepted prefixes** vẫn giới hạn.

### 13.1. So cả hai đầu

```text
Site A:
  local protected ranges: 10.10.0.0/16
  remote protected ranges: 10.30.0.0/16

Site B:
  local protected ranges: 10.30.0.0/16
  remote protected ranges: 10.10.0.0/16

New source subnet:
  10.11.50.0/24  ← not covered in this example
```

**Độ ưu tiên chẩn đoán:** FIB chọn tunnel? Packet vào gateway? Selector match/outbound SA counter tăng? B peer có nhận/decrypt? Remote ACL có permit nguồn mới? Return path B tới `10.11.50.0/24` có route/BGP advertisement không? Một “local proxy ID” mismatch hoặc `TS_UNACCEPTABLE` trong IKE logs có thể là đầu mối, nhưng phải kiểm config data plane thật.

Không tự mở rộng selectors thành `0.0.0.0/0` trên production: có thể kéo traffic không dự định vào VPN, tạo routing blackhole, lộ segmentation hoặc vượt hợp đồng với provider. Thay đổi CIDR/TS cần security/network owner đồng bộ ở hai peers.

## 14. Định tuyến với BGP qua đường riêng hoặc tunnel

BGP có thể trao đổi prefixes giữa CE–PE, hai sites qua tunnel hoặc các cloud gateways. Trạng thái **Established** chỉ biết phiên BGP đã đạt state đó; không chứng minh ứng dụng có reachability:
 
- Prefix mong muốn có **được quảng bá/nhận** không?
- Prefix có bị prefix-list/route-map/community filter?
- Route có vào **Loc-RIB** và được **best path** chọn không?
- Route có được cài vào **FIB** (có thể không vì administrative distance, recursion, next-hop unreachable)?
- Route có thuộc đúng **VRF**, source policy và IP family?
- BGP neighbor trên private circuit hay backup tunnel? Có nhầm sessions?
- Peer B có nhận **return prefix** tới source subnet không?

### 14.1. Lệnh đọc trên Linux router chạy FRR (nếu có)

```bash
# vtysh/FRRouting commands phụ thuộc version/build; đọc theo quyền.
vtysh -c 'show bgp summary'
vtysh -c 'show bgp ipv4 unicast'
vtysh -c 'show ip route 10.30.40.25'
vtysh -c 'show bgp ipv4 unicast 10.30.40.0/24'

# Kernel FIB và policy routing trên host tương ứng:
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.30.40.25 from 10.10.20.15
```

Nếu dùng BIRD, Juniper, Cisco, cloud BGP status hoặc vendor CLI khác, lấy **trường tương đương** chứ không áp `vtysh`. Đừng chạy `clear bgp ...` hoặc thay neighbor attributes để “tái lập”; có thể làm flap toàn bộ site.

### 14.2. Đường private ưu tiên theo BGP: phải xác nhận thuộc tính

Các thuộc tính như **local preference, AS path, MED, weight/vendor-specific metrics, communities** hoặc route distance có thể tham gia policy; **không có thứ tự chọn duy nhất áp dụng mọi vendor**. Một route private đã withdraw nhưng static route có lower administrative distance vẫn được FIB chọn, khiến BGP backup Establish và quảng bá đầy đủ nhưng data traffic **không sang VPN**.

**Không suy** “nếu BGP backup Established thì traffic đã failover”. Cần route lookup/FIB trên đúng edge router và policy/VRF của **flow thực**.

## 15. BFD, SLA probes và phát hiện sự cố

BFD và các health probes giúp rút ngắn thời gian phát hiện path chết, nhưng mỗi phép đo có **phạm vi**:
 
| Health signal | Thực đo | Không loại trừ |
| --- | --- | --- |
| Physical carrier | Link cục bộ | Provider core blackhole |
| BFD session | Bidirectional forwarding tới BFD peer ở đường được cấu hình | App prefix/ACL/NAT sai |
| BGP Established | TCP session/keepalives BGP | Data path MTU, forwarding, FIB khác |
| ICMP gateway ping | ICMP reachability tới địa chỉ test | TCP/443 blocked hoặc tunnel selector khác |
| IPsec DPD | IKE peer liveness | Data selectors/replay/decrypt failures |
| SD-WAN SLA | Latency/loss/jitter tới probe target trên path | Actual app path/sources khác probe |
| HTTPS synthetic check | HTTP request tới target/path cụ thể | Tất cả endpoints/subnets hoặc data sizes khác |

Nếu chỉ dùng ICMP từ router management IP để đo chất lượng đường riêng, failover có thể **không kích hoạt** khi ứng dụng subnet khác bị ACL/route blackhole. Cũng có thể ngược lại: health probe bị rate limited làm failover giả mặc dù traffic ứng dụng bình thường. Kiểm **probe source interface/VRF, destination, protocol/size/rate, thresholds và hold-down timers** trước khi điều chỉnh.

## 16. Static routes, administrative distance và route tracking

Một kiến trúc có thể dùng static preferred route qua private CE và floating static route qua VTI, thay vì BGP. Khi private interface vẫn `UP` nhưng provider không forward traffic, route tĩnh **không tự withdraw** nếu không có tracking/BFD/SLA. Backup route chưa được chọn dù VPN tunnel UP.

```text
Example route intents (NOT literal commands):
  To 10.30.40.0/24:
    private next-hop with preference 10 and link monitor
    VPN next-hop with preference 100
```

Số preference và semantics khác theo OS/vendor. Kiểm config tracking object, state của probe, effective FIB/VRF và route change logs. **Không** sửa administrative distance/metric live chỉ để xem backup hoạt động; có thể làm dịch chuyển traffic gây flap, duplicate flows hoặc asymmetric routing.

## 17. PBR, VRF và multi-WAN: mặc định không đủ

Policy-based routing có thể chọn path theo source prefix, port, DSCP, fwmark, ingress interface, tenant VRF, application group hoặc SD-WAN SLA class. Bảng route `main` của Linux host không cho biết packet forwarded từ subnet ứng dụng chọn đường nào.

### 17.1. Quan sát đúng ngữ cảnh

```bash
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -4 route get 198.51.100.2

# Nếu host sử dụng VRF và lệnh được hỗ trợ:
ip -d link show type vrf
```

`ip route get ... from ...` vẫn là **lookup simulation**, không kiểm hết các mark/ingress policy hoặc NAT transformations. Nếu packet thực bị mangle/mark bởi firewall, cần log/counter/read-only trace phù hợp theo quyền. Không tự add route/`ip rule` để khiến output “đẹp”.

### 17.2. Ví dụ điều tra path sai sau failover

Source subnet `10.10.20.0/24` được PBR chọn VPN, nhưng source `10.10.30.0/24` vẫn chọn private CE do rule cũ. Monitoring synthetic probe bắt nguồn từ gateway management IP chỉ thấy VPN bình thường, nhưng app subnet `10.10.30.0/24` timeout. **Root cause** có thể ở policy match/scope chứ không phải SA bị down. Cần compare per-source route/FIB, selector và packet path.

## 18. Chiều đi và chiều về: route asymmetry và stateful firewall

Ngay cả khi A→B qua IPsec thành công, reply B→A có thể đi qua private circuit vẫn “nửa sống” vì **B chưa failover** hoặc B có route preferred khác. Với **stateful firewall/NAT/IPsec policy**, packet trả về đường khác có thể không match state và bị drop. Một mạng có thể cho phép asymmetric routing có chủ đích nếu thiết kế/controls hỗ trợ; **asymmetry không tự là lỗi**.

```mermaid
flowchart LR
    A["A subnet 10.10.20.0/24"] -->|"SYN via VPN"| B["B subnet 10.30.40.0/24"]
    B -.->|"SYN-ACK via private link (unexpected)"| A
```

Cần xác minh:
 
1. A FIB/PBR từ `10.10.20.15` tới `10.30.40.25`.
2. B FIB/PBR từ `10.30.40.25` tới `10.10.20.15`.
3. Source NAT trên A hoặc B có làm reply destination khác?
4. Firewall session/conntrack state nằm gateway/path nào?
5. Có uRPF/anti-spoofing chặn return ingress không?
6. Backend thực có phát SYN-ACK/UDP response, và peer khác có nhận không?

Một capture tại A tunnel không thấy SYN-ACK chưa chứng minh backend không trả; bắt **backend egress, gateway B và private return interface** nếu được phép.

## 19. Failover không đồng nghĩa continuity của TCP sessions

Khi đường private→backup VPN thay:
 
- Source IP/NAT public IP có thể đổi.
- TCP 5-tuple ở remote có thể khác; server không nhận data stream cũ.
- Conntrack/firewall session state có thể chỉ tồn tại trên path cũ.
- IPsec SA/tunnel selectors có thể đổi và phải cập nhật.
- PMTU có thể giảm vì ESP/UDP encapsulation overhead.
- BGP/SD-WAN convergence có thể tạo loss/reordering; app retry/deadline ảnh hưởng.
 
**New connections** có thể thành công trong khi existing long-lived gRPC/DB connections bị reset. Ngược lại existing TCP có thể sống qua path change nếu giữ 5-tuple và state/route an toàn, nhưng new connections fail do policy/selector mới — đừng suy từ một loại test.

### 19.1. Đối chứng old/new sessions

| Test | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| Existing TCP stream | Continuity/retransmission trong failover | New handshake allowed |
| New TCP SYN | Route/SA/NAT/policy của flow mới | Long-lived gRPC recovered |
| DNS lookup | Name→IP/path resolver | TCP/TLS route healthy |
| Small HTTPS GET | End-to-end với một request/size | Large transfer/UDP good |
| UDP sequence probe | Packet delivery/ordering/loss theo test | TCP outcome tương đương |

Ghi session age, source/peer IP:port, TCP SEQ/ACK/retransmit/RST/FIN, app exit code và server logs. **Không cố tình failover bằng shutdown link** nếu chưa có maintenance approval và rollback.

## 20. Failback: private circuit quay lại có thể gây lỗi lần hai

Khôi phục đường riêng có thể trigger:
 
- BGP route advertisement/local preference/track object chuyển primary lại.
- SD-WAN SLA ổn định sau hold-down (hoặc flapping nếu thresholds không hợp lý).
- Existing VPN NAT/conntrack sessions còn hoạt động, nhưng new route private làm path lệch.
- Route thay ở site A trước site B khiến asymmetry ngắn hạn.
- Persistent application sessions reuse old tunnel path trong khi new flows đi private.

**Phải phân biệt failover và failback timelines.** Nếu sự cố chỉ xảy ra khi private “hồi phục”, điều tra route flap/preemption, hold-down, bilateral preference, session draining và cloud route propagations. Đừng giảm hold-down để “chuyển lại nhanh” theo đoán; có thể biến đường chập chờn thành route oscillation.

## 21. NAT giữa site và Internet: source identity có thể bị đổi

Các vị trí NAT có thể khác:
 
- **Underlay NAT:** ISP/CGNAT/cloud public NAT đổi IP:port của UDP/500/4500 cho IPsec peer; NAT-T xử lý ESP encapsulation.
- **Inner traffic NAT:** một site SNAT/DNAT subnet nội bộ để tránh **overlapping CIDRs** hoặc đáp ứng security policy.
- **Direct Internet egress NAT:** dùng public IP khác hoàn toàn VPN (proxy/WAF/corporate egress).
- **Gateway/service NAT:** backend LB/proxy đổi source/destination của TCP flows, ảnh hưởng reply route.

### 21.1. Cặp địa chỉ trước/sau NAT

```text
Before inner NAT at A:
  src 10.10.20.15:51422 → dst 10.30.40.25:443

After optional policy SNAT at A:
  src 172.31.20.15:51422 → dst 10.30.40.25:443

ESP transport peer headers:
  outer src 192.0.2.1 → dst 198.51.100.2
  or UDP4500 with translated public port after NAT-T
```

Subnet `172.31.20.0/24` là ví dụ. Nếu IPsec policy selectors match **trước hoặc sau NAT** tùy platform/hook, source NAT có thể làm flow không match SA hoặc reply route. **Không khẳng định thứ tự NAT/IPsec giống trên mọi vendor**, hãy xem actual policy order và packet captures tại ranh giới.

### 21.2. Không suy từ port/policy counter toàn hệ thống

PAT có thể giữ hoặc đổi source port; pcap inner 5-tuple và outer UDP4500 tuple không tương đương một cách trực tiếp nếu có nhiều flows đi chung tunnel. Kết hợp timestamps, SPI, SA counters và app IDs; không coi một UDP4500 packet = một HTTP request.

## 22. Firewall/ACL ở bốn lớp có thể khác nhau

| Lớp policy | Traffic match | Cạm bẫy |
| --- | --- | --- |
| LAN A egress | Inner source/destination subnet, TCP/443 | Health probe từ gateway bypass policy |
| WAN A underlay | VPN public peer, UDP500/4500/ESP | Allow IKE nhưng block ESP data |
| VPN decrypted LAN B | Inner source after NAT, backend port | CHILD SA active nhưng decrypted packet bị drop |
| Backend/host firewall | TCP listener, host INPUT/FORWARD, TLS gateway | Ping gateway tốt không nghĩa app allowed |
 
**Một ACCEPT ở một ACL/chain không chứng minh end-to-end.** Có thể firewall trên peer B, cloud security group/NACL, WAF, host firewall hoặc return direction khác. Ghi exact rule/policy ID, interface/zone/VRF, direction, address/port, counters trước/sau và giờ thử.

### 22.1. Lệnh chỉ đọc khi có quyền

```bash
# Linux nftables-managed gateway:
sudo -n nft -a list ruleset

# Chỉ nếu iptables backend đang dùng:
sudo -n iptables -S
sudo -n iptables -t nat -S

# Cần lọc đúng flow trong logs/counters của platform.
```

Đừng chạy `iptables -F`, `nft flush ruleset`, tắt UFW/firewalld hoặc thêm allow-all; những thay đổi đó có thể ảnh hưởng tenants khác và che lỗi route/SA thật. Nếu không được quyền đọc, ghi “firewall evidence unavailable” và đề nghị owner cung cấp log rule đã match.

## 23. Conntrack và IPsec state hai loại khác nhau

**Conntrack** theo dõi flow/NAT/firewall state, còn **IPsec SA** quản lý mã hóa/giải mã và selectors. Một SA có thể bảo vệ hàng nghìn flows; một conntrack entry có thể bị reset/reused sau failover, không đồng nghĩa SA lỗi.

```bash
# Read-only khi công cụ và quyền được cấp:
sudo -n conntrack -S
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Chỉ xem một flow cụ thể thay vì dump toàn bộ bảng:
sudo -n conntrack -L -p tcp --orig-src 10.10.20.15
```

`nf_conntrack_count` là gauge, `max` giới hạn, không thể suy “never full” từ count thấp tại hai snapshots. `insert_failed`/drops counters cần so cùng node/counter epoch; có background flows. Không flush conntrack, vì có thể ngắt mọi kết nối tại gateway.

**Phân biệt điều kiện đặc biệt:** firewall stateful xử lý data sau encrypt/decrypt ở hook khác IPsec device; return packet đã decrypt đúng vẫn có thể bị firewall drop, và flow được allow không chắc được encrypt đúng. Dùng counters đúng stage.

## 24. DNS split-horizon và private endpoint chọn sai đường

Tên `orders.corp.example` có thể trả:
 
- **Private A record** `10.30.40.25` qua on-prem resolver, dành cho private/VPN path.
- **Public A record** `203.0.113.25` qua public resolver, dành cho WAF/Internet ingress.
- **AAAA record** cho IPv6 path có thể không được VPN/route hỗ trợ.
 
Khi failover, DNS server/path/search-domain của client có thể đổi (VPN DNS split, forwarding resolver, cloud private zone), dẫn tới **IP đích khác**. Khi đó cùng tên miền và HTTP endpoint nhưng traffic **không còn đi qua cùng circuit/tunnel**.

### 24.1. Phép đối chứng đọc và kết nối có kiểm soát

```bash
# Source client được quyền; lệnh khả dụng tùy Linux OS.
getent ahosts orders.corp.example
ip -4 route get 10.30.40.25

# Test GET read-only tới endpoint đã được duyệt:
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

`http_code=000`/curl exit nonzero nghĩa chưa nhận HTTP status, không tự là HTTP 500. `time_*` là mốc tích lũy, không cộng thành total. Nếu cần kiểm cùng hostname trên IP cụ thể trong lab, `curl --resolve orders.corp.example:443:10.30.40.25` giữ hostname/SNI/cert validation nhưng **thay đường route/DNS**, cần ghi rõ; không dùng `-k` để bỏ TLS verification rồi gọi thành công.

**Host DNS thành công nhưng app DNS fail** có thể do resolver/namespace/VPN DNS domains khác. Luôn ghi resolved peer thực của request trước khi quy nguyên nhân cho tunnel.


## 25. MTU/MSS/PMTUD: gói nhỏ tốt nhưng tải lớn treo

IPsec ESP, UDP/4500 NAT-T, thêm overlay/VXLAN hoặc SD-WAN tunnel đều tạo **encapsulation overhead**. Vì vậy path MTU của luồng inner IP có thể nhỏ hơn physical WAN MTU. Khi TCP SYN/ACK và GET nhỏ thành công nhưng TLS record/HTTP body lớn bị retransmit, cần nghi **Path MTU Discovery (PMTUD) black hole**, chứ không kết luận ngay ISP “mất gói ngẫu nhiên”.

| Hiện tượng | Hướng quan sát | Lý do |
| --- | --- | --- |
| TCP handshake tốt, response lớn đứng | TCP MSS/segment size, retransmits, ICMP errors | Gói vượt effective tunnel MTU |
| IPv4 DF packet không đi qua | ICMP Destination Unreachable Type 3 Code 4 (Fragmentation Needed) | Router cần thông báo MTU cho sender |
| IPv6 packet quá lớn | ICMPv6 Packet Too Big Type 2 | IPv6 routers không tự fragment forwarded packets |
| UDP video/QUIC lỗi theo kích thước | Datagram size, path probes, UDP fragmentation behavior | Application/protocol PMTU handling khác TCP |
| Kết nối tốt qua private nhưng treo qua IPsec backup | Tunnel overhead, WAN MTU, MSS clamp | Effective MTU thay sau failover |

### 25.1. Chỉ đọc interface MTU và route

```bash
ip -d link show
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -6 route show table all
ss -tin
```

`ss -tin` có thể hiển thị retransmission, RTT/MSS/cwnd của sockets, nhưng không mặc định truy được flow của remote process trong namespace khác. Một số công cụ dùng `tracepath` để xem PMTU theo path, nhưng ICMP filtering có thể làm kết quả thiếu; không coi thiếu reply là proof blackhole.

Nếu được phép dùng **một probe nhỏ trong lab**:
 
```bash
# Ví dụ Linux IPv4 với DF; không dùng để flood, kích thước phải được phê duyệt.
ping -c 2 -W 1 -M do -s 1360 10.30.40.25
```

`-s` là ICMP payload length, không phải toàn bộ IP packet MTU; header overhead và encapsulation phải tính riêng, và endpoint có thể block ping. Không áp một MSS/MTU cố định cho mọi thiết bị. Nếu PMTU chứng minh lỗi, owner xem lại tunnel MTU/MSS clamping, ICMP policy và routing theo thiết kế với change control/rollback.

## 26. Chất lượng đường: loss, latency, jitter, throughput

Một tunnel có thể **ổn định control plane** nhưng chất lượng không đáp ứng app:
 
- Packet loss hoặc microbursts gây TCP retransmits/tail latency.
- Jitter ảnh hưởng UDP voice/RTP hoặc interactive RPC.
- High RTT/queueing làm request timeout mặc dù không drop.
- Băng thông private link thấp hoặc Internet backup congestion/ISP shaping.
- Tunnel crypto CPU, NIC offload, gateway interrupt/queue bottleneck.
- ECMP/flow hashing khiến **một số flows** đi đường xấu, các flows khác tốt.
 
### 26.1. Vì sao một `ping` không đại diện cho ứng dụng?

`ping` kiểm ICMP echo (nếu được phép), thường không cùng destination/VRF/DSCP/size/port/route với app. Firewall có thể rate-limit ICMP. Nếu ping 0% loss nhưng HTTPS 504, vẫn có thể xảy ra TCP packet loss, TLS failure, route mismatch, backend slow hoặc HTTP proxy timeout.

### 26.2. Nhóm metric cần ghép

| Lớp | Metric | Đặt câu hỏi |
| --- | --- | --- |
| WAN physical | `rx/tx_errors`, CRC, drops, discards | Có errors tại physical L1/L2? |
| Tunnel/SA | encrypt/decrypt packets, replay/ICV, rekey | Gói đã vào/ra mã hóa đúng chiều chưa? |
| Link/SLA | RTT/loss/jitter theo probe scope | Khớp flow app/source/DSCP không? |
| Linux qdisc | backlog, drops, overlimits | Queueing dưới load, counter epoch? |
| TCP | Retrans, SYN retrans, RTT, RTO, resets | Gói nào mất, chiều đi hay chiều ACK? |
| App/HTTP | DNS/connect/TLS/TTFB/total, 5xx, gRPC deadline | Trì hoãn tại transport hay backend? |

Không cộng drops từ qdisc, NIC, IPsec và app để tạo “tổng packet loss”: counters có thể chồng lấn hoặc đo tại các stages khác nhau. Một throughput test `iperf3` có thể bão hòa Internet backup; chỉ chạy khi có quyền và giới hạn bitrate/duration, ưu tiên counters hiện hữu trước.

## 27. TCP/TLS/HTTP: khoanh sau khi xác minh route và IPsec

Khi packet inner đến server B, chưa chắc ứng dụng tốt. Các lớp cần kiểm:
 
| Điểm lỗi | Triệu chứng | Chứng cứ |
| --- | --- | --- |
| DNS | Name lookup fail hoặc trả public IP thay private | Resolver logs, A/AAAA answers, source DNS view |
| IP route/selector | `Network unreachable` hoặc SYN không vào SA | FIB/PBR, traffic selector, encrypt counter |
| TCP handshake | SYN retransmit, không nhận SYN-ACK | Two-end pcap, firewall/NAT/return path |
| TCP established | Data retransmit/RST | TCP SEQ/ACK, MTU, queue/policy, app close |
| TLS/mTLS | Certificate/SNI/trust/handshake error | Client TLS alert, gateway/app logs, clock/cert metadata |
| HTTP/gRPC | 403/404/502/503/504, deadline | Request ID, proxy/backend spans/status source |
 
**Không dùng HTTP 5xx làm bằng chứng “VPN mất gói”.** HTTP 504 có thể do proxy đã kết nối tới backend nhưng backend DB chậm, route failover không liên quan. Nếu app chỉ báo TLS error, không thay VPN keys trước khi nhìn TLS certificate/SNI/trust chain.

### 27.1. Client GET có giới hạn

```bash
# Một GET read-only được chủ sở hữu duyệt; không gửi auth tokens vào log.
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

Proxy variables `HTTPS_PROXY`/`NO_PROXY` có thể làm test **đi qua proxy khác** thay vì VPN. Không tự đặt `--noproxy '*'` trên production để bypass policy; ghi proxy environment và dùng test path đã được phép. Với gRPC/mTLS cần client phù hợp và ghi gRPC status/trailers — một `curl` GET đơn giản không đại diện toàn bộ.

## 28. Bắt gói hai đầu: inner vs outer packets

Để chứng minh packet đi qua IPsec, cần phân biệt:
 
1. **Inner pre-encryption:** packet nguồn `10.10.20.15:51422→10.30.40.25:443`.
2. **Outer encrypted transport:** peer A public IP `192.0.2.1`→B `198.51.100.2` bằng ESP hoặc UDP4500.
3. **Inner post-decryption:** packet `10.10.20.15:51422→10.30.40.25:443` tại gateway B (hoặc translated source nếu inner NAT).
4. **Remote backend ingress/egress:** SYN, SYN-ACK, TLS bytes, response.
5. **Return symmetric or intentionally asymmetric:** packet được gửi qua private hay tunnel, NAT/conntrack thích hợp.
 
```mermaid
flowchart LR
    I["A inner src 10.10.20.15<br/>dst 10.30.40.25"] --> E["A encrypt / ESP"]
    E --> W["Internet WAN<br/>outer 192.0.2.1→198.51.100.2"]
    W --> D["B decrypt"]
    D --> R["B inner route / firewall"]
    R --> S["Backend 10.30.40.25"]
    S -. "Return route must be checked separately" .-> I
```

**Không thể** từ pcap trên WAN ESP biết HTTP path/status hoặc TCP ACK của inner flow khi payload đã mã hóa; phải dùng captures/counters ở phía trong và endpoint. Nếu có TLS/mTLS bên trong IPsec, inner pcap vẫn **không giải mã được HTTP** nếu không có keys hợp pháp; app/proxy logs là nguồn tốt hơn.

### 28.1. Lệnh minh họa, chỉ với interface thật và quyền

```bash
# LAN/vti capture phải dùng interface thực đang mang inner packets.
sudo timeout -s INT 15s tcpdump -i lan0 -nn -s 160 -c 60 \
  'host 10.10.20.15 and host 10.30.40.25 and tcp port 443'

# WAN outer capture, cả UDP500/4500 và ESP raw.
sudo timeout -s INT 15s tcpdump -i wan0 -nn -s 160 -c 60 \
  'host 198.51.100.2 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Phải bắt **đồng thời** khi cần ghép cùng một request; chạy ba requests ở ba lần capture rồi coi như cùng một flow là sai. Filter capture sau NAT có thể cần source/destination đã dịch; nếu `src port` sau PAT khác, không chỉ match port cũ. Lưu packet timestamps, capture dropped stats, snaplen, interface, offload và UTC offset. Không mở capture vô hạn trên production.

## 29. Điểm mất theo hướng A→B: bảng suy luận

| A ingress | A encrypt | A WAN ESP | B WAN ESP | B decrypt | B LAN | Hướng điều tra |
| --- | --- | --- | --- | --- | --- | --- |
| Không | — | — | — | — | — | Client LAN/source route/ACL trước gateway |
| Có | Không | Không | — | — | — | PBR/FIB, SPD/TS, pre-IPsec firewall |
| Có | Có | Không | — | — | — | Tunnel output interface/underlay queue/policy/offload/capture |
| Có | Có | Có | Không | — | — | Internet/provider/peer public route/NAT ACL/capture |
| Có | Có | Có | Có | Không | — | SA SPI/replay/ICV/TS/decrypt errors |
| Có | Có | Có | Có | Có | Không | B firewall/route/VRF/backend subnet |
| Có | Có | Có | Có | Có | Có | Backend listener/TCP/TLS/HTTP, kiểm reply |

**Không** coi dấu “Không” tuyệt đối nếu chưa chứng minh capture coverage và counters cùng flow/epoch. Trên managed cloud, một số điểm không quan sát được; đánh dấu **UNKNOWN** chứ không tự điền “Không”.

## 30. Điểm mất theo hướng B→A quan trọng ngang chiều đi

Nếu B app nhận SYN và phát SYN-ACK, nhưng client A không nhận, hãy lặp logic **đảo chiều**:
 
- B route tới **source A** có chọn VPN/private theo kỳ vọng?
- B IPsec outbound selector có match reply, B encrypt counter tăng?
- B WAN gửi ESP/UDP4500, A WAN có nhận?
- A decrypt successful, A firewall/NAT/conntrack forward về client đúng?
- Có anti-spoof/rp_filter/ACL drop vì reply đi interface khác?
- Có inbound NAT public IP/sticky session mismatch sau failover?
 
Một ping từ gateway B tới gateway A có thể bypass app subnet selector; tốt nhất là **cùng 5-tuple hoặc protocol tương đương đã được phép**. Nếu return đi private khác với outbound VPN, ghi rõ **asymmetry design** và check stateful behavior, không mặc định routing phải symmetric trong mọi mạng.

## 31. Đo trước/sau: counter epoch và cùng đối tượng

Để tính delta trong test 10 giây, chụp cùng:
 
- Gateway ID, device uptime, HA active member, interface name/ifindex.
- Private circuit identifier/VRF/BGP neighbor.
- IKE/CHILD SA identity, **outbound/inbound SPI**, creation/rekey timestamps.
- SA encrypted/decrypted/replay/error counters (đúng peer/SA).
- Route lookup/FIB cho source→dest và dest→source.
- Firewall rule/session/conntrack counters (đúng zone/flow).
- Client/app request ID, UTC timestamps, exit code, HTTP/TLS timings.

### 31.1. Không làm phép trừ qua reset/rekey

Ví dụ A CHILD SA encrypted counter từ 100.000 trước test xuống 4.000 sau test. Có thể **SA đã rekey**, SPI/counter epoch đổi, không phải “−96.000 packets”. Ghi **delta invalid** khi SA identity/SPI thay; tách mỗi SA epoch hoặc thu time series từ hệ thống giám sát có continuity được chứng minh.

Tương tự, khi HA failover chuyển active gateway từ node A1 sang A2, counters khác **device/member** dù tunnel endpoint public IP giữ nguyên. Không trừ counters của hai HA peers như một counter duy nhất.

### 31.2. Gauge và cumulative khác nhau

`BGP prefixes received`, `conntrack_count`, active tunnels, TCP established sockets thường là **snapshot gauge**. SA bytes/packets, retry/drop counters thường **cumulative** theo epoch. Hai snapshots gauge thấp không loại peak giữa; không tính “số sessions tạo mới” bằng chênh current sessions.

## 32. HA gateway, cloud attachment và tunnel failover không đồng nghĩa route failover

Một cloud VPN có thể có **hai tunnels** tới hai public peers, một direct private connection và nhiều route tables/VPC attachments. SA tunnel A có thể fail rồi B tiếp quản, nhưng:
 
- Route table trong VPC/VNet không chọn attachment backup.
- Prefix propagation/route priorities khác giữa subnets.
- BGP session sống qua một tunnel nhưng next-hop route không được cài.
- On-prem firewall chỉ permit source CIDR cũ.
- VPN gateway HA endpoint đổi nhưng NAT/return path không cập nhật.
 
Ghi **attachment/tunnel ID, route table association, advertised/learned prefixes, active forwarding member**, không chỉ Cloud VPN status “Available”. Cloud metrics có sampling/lag; muốn kết luận ở 09:03:14 UTC cần data đúng timestamp, không dùng ảnh console 09:30 làm bằng chứng duy nhất.

## 33. Phân biệt lỗi route, ACL, SA và ứng dụng bằng phép đối chứng nhỏ

| Phép thử A | Phép thử B | Ưu tiên xem |
| --- | --- | --- |
| Public peer reachable | CHILD SA selectors/counters không match | IPsec control/policy, TS |
| Inner encrypted A | B không decrypt | ESP underlay, peer SPI/replay/auth |
| B decrypt request | B LAN không thấy | B route/firewall/VRF |
| B backend nhận SYN | A không nhận SYN-ACK | Return routing/NAT/state |
| Same subnet ping OK | TCP443 timeout | Firewall TCP/proxy/listener/TLS |
| IP literal OK | Hostname fail | DNS split-horizon/AAAA/search domain |
| Small GET OK | Large transfer stuck | PMTU, MSS, queueing, backend body |
| New TCP good | Old TCP broken | Session/conntrack/NAT continuity |
| Private good | Internet backup bad | Backup underlay/SA/MTU/route/policy |
| A→B good | B→A fail | Different source/selector/firewall direction |

Không chỉ dùng đối chứng **host router vs client Pod** nếu source VRF, NAT, route hoặc policy khác. Một phép thử tốt giữ **source, destination, port, protocol, IP family và thời gian** giống nhau đến mức được phép, đổi từng biến có kiểm soát.

## 34. Flowchart khoanh vùng theo đường đang hoạt động

```mermaid
flowchart TD
  A["App A→B lỗi"] --> B{"DNS trả đúng IP/địa chỉ gia đình?"}
  B -->|Không| C["Resolver, split DNS, A/AAAA, proxy"]
  B -->|Có| D{"FIB/PBR chọn private hay VPN đúng kỳ vọng?"}
  D -->|Không| E["BGP/static/PBR/VRF/track/route"]
  D -->|VPN| F{"CHILD SA & selectors cho flow?"}
  F -->|Không| G["IKE/TS/SA/rekey/identity"]
  F -->|Có| H{"A encrypt & WAN transport?"}
  H -->|Không| I["A pre-IPsec policy/NAT/underlay"]
  H -->|Có| J{"B WAN receive/decrypt?"}
  J -->|Không| K["Internet/ESP/NAT-T or B SA/replay"]
  J -->|Có| L{"B backend ingress/response?"}
  L -->|Không| M["B FIB/ACL/NetworkPolicy/listener"]
  L -->|Có| N{"Reply reaches A client?"}
  N -->|Không| O["Return FIB/ACL/SA/NAT/conntrack"]
  N -->|Có| P["TLS/HTTP/gRPC/app, per-request logs"]
  D -->|Private| Q{"B private ingress sees request?"}
  Q -->|Không| R["Private CE–PE/BGP/provider L2/L3/ACL"]
  Q -->|Có| L
```

Flowchart bỏ qua một số chi tiết như ECMP, proxies, asymmetric/DSR và hairpin; **không thay thế packet/log evidence**. Khi một branch trả “Không” do không có quyền quan sát, ghi **UNKNOWN** và giao owner thu đúng dữ liệu.



## 35. Tình huống A — Đường thuê riêng UP nhưng CE–PE không forward được prefix

**Triệu chứng:** Gateway A hiển thị private circuit interface `UP`; VPN backup IKE/CHILD SA sẵn sàng. Client `10.10.20.15`→`10.30.40.25` timeout, nhưng router A vẫn chọn private next hop.

**Bằng chứng giả định:**
 
```text
09:03:00Z private WAN local interface: UP, tx_errors unchanged
09:03:10Z CE–PE BGP route to 10.30.40.0/24 still installed
09:03:12Z CPE ingress: SYN 10.10.20.15→10.30.40.25
09:03:12Z private WAN egress: SYN forwarded
09:03:12Z B private ingress: no SYN observed with coverage validated
09:03:15Z backup IPsec SA: UP but route preference unchanged
```

**Suy luận:** lỗi nghi **provider private forwarding/control route hoặc circuit transport segment** giữa hai điểm capture, chứ không phải app đã từ chối. Interface UP không chứng minh provider L3VPN đang chuyển được prefix. Backup không được chọn vì tracking/BGP route chưa withdraw.

**Bước tiếp:** đối chiếu CE/PE routes, BFD/SLA probe scope, MPLS/VPN service events với provider; packet counter/route table hai đầu, flow cùng time. Không shutdown private interface hoặc ép route failover trước khi owner xem state.

## 36. Tình huống B — BGP backup Established nhưng static route cũ thắng trong FIB

**Triệu chứng:** Internet backup tunnel BGP đã `Established`, peer quảng bá `10.30.40.0/24`, nhưng client vẫn timeout khi private circuit hỏng.

**Bằng chứng:**
 
```text
BGP RIB:
  10.30.40.0/24 via tunnel0

Kernel FIB for client flow:
  10.30.40.0/24 via private-ce on wan-private
  origin: tracked/static route, still installed
```

**Suy luận:** **BGP control plane sẵn route backup nhưng forwarding plane không chọn nó**. Static route/administrative distance/route tracking còn ưu tiên private path, hoặc PBR/VRF chọn table khác.

**Bước tiếp:** chụp route rule/FIB cho đúng source/VRF, track object state và route changes; so preference policy với thiết kế. Không sửa static metric live để “chứng minh” trước khi hiểu impact đến các tenants/routes khác.

## 37. Tình huống C — IKE SA UP, CHILD SA chưa match subnet ứng dụng

**Triệu chứng:** VPN dashboard ghi “Tunnel Up”, public peer UDP500/4500 reachable. Subnet `10.10.20.0/24` có traffic, subnet mới `10.11.50.0/24` thất bại.

**Bằng chứng:** IKE SA established, CHILD SA selectors chỉ bao phủ `10.10.0.0/16↔10.30.0.0/16`. Route cho `10.11.50.0/24` lại chọn VPN; gói từ subnet mới đến gateway nhưng encrypt counter liên quan không tăng; negotiation log có `TS_UNACCEPTABLE` cho đề xuất mới (giả định).

**Suy luận:** **mismatch giữa traffic selectors/SPD và source subnet** là hướng mạnh. Không gọi “ISP chặn ESP” khi ESP chưa được tạo cho packet ấy.

**Bước tiếp:** đối chiếu TSi/TSr hai peers, source NAT trước/ sau IPsec, actual protected subnets và route/firewall. Thay selectors cần owner hai đầu phê duyệt và security review.

## 38. Tình huống D — Route chọn VTI nhưng SA outbound không encrypt

**Triệu chứng:** Route lookup trên A tới `10.30.40.25` cho tunnel interface `vti0`. Client SYN có tại gateway inner interface. A `vti0 tx_packets` tăng nhưng matching CHILD SA encrypted packets không tăng.

**Suy luận:** **interface counter chưa chứng minh đã ESP encrypt**. Gói có thể bị drop sau VTI ingress vì SA mapping, XFRM interface ID/mark/selector mismatch hoặc policy/route recursion; cần kiểm correct SA/flow/counter identity trước.

**Bước tiếp:** read-only interface route/mark/SA selector mapping, kernel IPsec policy/drop diagnostics không để lộ keys, firewall post-route counters. Nếu platform offload crypto, metrics có thể ở ASIC/vendor counters khác; ghi giới hạn quan sát.

## 39. Tình huống E — ESP/UDP4500 ra WAN A nhưng không tới WAN B

**Triệu chứng:** IKE vẫn UP một lúc, nhưng data flow mới timeout. SA A outbound encrypted bytes tăng khi test. Pcap A WAN có UDP4500 từ `192.0.2.1` tới `198.51.100.2`, B WAN (đúng peer/capture) không thấy.

**Suy luận:** nghi **underlay ISP/firewall/provider NAT/route đoạn giữa** hoặc capture thiếu ở B; không vội thay SA proposal hay application firewall. Bằng chứng “A WAN có” chưa chắc packet đã đến ISP, cần xác minh egress interface/driver/provider handoff khi có thể.

**Bước tiếp:** đồng bộ captures thời gian, public source/dest after NAT, TCP/UDP route to peer, ISP/edge ACL logs, packet filter/snaplen/drop stats. Bắt WAN đúng interface/tunnel active, tránh ghép gói từ background VPN flows.

## 40. Tình huống F — UDP500 negotiation tốt, ESP data không qua được

**Triệu chứng:** IKE peer authentication thành công; CHILD SA tồn tại. A WAN có ESP protocol 50 outbound nhưng B WAN không thấy hoặc firewall B drop. Hệ thống **không bật NAT-T** trong topology này, thiết bị trung gian cho UDP500 nhưng chặn IP protocol 50.

**Suy luận:** **allow IKE ≠ allow ESP data**. Đây có thể là ACL/ISP không cho raw ESP, không phải PSK sai. Nếu topology có NAT-T, cần kiểm UDP4500 encapsulation thay vì tìm raw ESP trần.

**Bước tiếp:** đọc negotiated NAT detection/NAT-T mode, WAN packets và exact firewall logs cả hai hướng; owner network cân nhắc policy/VPN design. Không thêm wide-open rule hay bắt buộc NAT-T trên production khi chưa kiểm vendor compatibility.

## 41. Tình huống G — Peer B decrypt thành công nhưng backend không nhận SYN

**Triệu chứng:** A encrypt counter tăng theo test, B WAN ESP ingress và B decrypted SA counter tăng. Pcap LAN B không thấy TCP SYN `10.10.20.15→10.30.40.25:443`.

**Bằng chứng bổ sung:** B firewall drop log match inner source `10.10.20.15`, destination `10.30.40.25:443` với reason “source zone not permitted” hoặc B route lookup tới server vào VRF khác.

**Suy luận:** tunnel data path đã đưa packet tới B gateway; **post-decrypt firewall/route/VRF** là nghi vấn, không phải Internet ESP loss. Nếu counter chỉ aggregate, cần per-flow evidence bổ sung trước khẳng định.

**Bước tiếp:** read-only ACL policy ID, route/FIB per VRF, host/backend firewall, inner capture trước/sau security hooks. Không thêm allow-all hoặc đổi source identity.

## 42. Tình huống H — Outbound qua VPN, return đi đường riêng và bị stateful drop

**Triệu chứng:** A đã failover route sang VPN, B vẫn ưu tiên private link cho prefix `10.10.20.0/24`. Server B nhận SYN và phát SYN-ACK; client A không nhận được.

**Bằng chứng:**
 
```text
A inner pre-encrypt: SYN A→B
B post-decrypt: SYN A→B
B backend: SYN received, SYN-ACK transmitted
B private WAN egress: SYN-ACK toward 10.10.20.15
A VPN decrypt: no SYN-ACK
A private path ingress: stateful firewall drops reply as no matching state
```

**Suy luận:** return **path asymmetry + stateful filtering** làm hỏng handshake, không phải server không lắng nghe. Asymmetry chỉ là sự cố khi state/policy/route không hỗ trợ; một số kiến trúc định tuyến bất đối xứng hợp lệ.

**Bước tiếp:** FIB hai chiều, NAT/conntrack ownership, BGP convergence/timers ở B, firewall session log và packet arrival. Điều chỉnh symmetric route nếu đúng design phải có change approval và rollback.



## 43. Tình huống I — Public peer IP đổi sau ISP failover, NAT-T state cũ

**Triệu chứng:** Private circuit đứt, VPN A dùng đường Internet ISP2; NAT public IP trên A thay `192.0.2.1`→`192.0.2.77`. Gateway A vẫn có IKE SA cũ một lúc; data UDP4500 NAT-T egress nhưng peer B chỉ chấp nhận endpoint tuple trước đó, hoặc peer B đang gửi replies tới IP cũ.

**Bằng chứng:** WAN A after NAT ghi new public source/port, WAN B thấy IKE/ESP từ địa chỉ mới nhưng SA/peer state/log không mapping phù hợp; return UDP4500 đi tới public IP trước failover.

**Suy luận:** vấn đề có thể ở **peer address/ID acceptance, NAT mapping mobility/state và return route**, không phải HTTP backend. IKEv2 mobility/MOBIKE có hỗ trợ tùy implementation/config, không mặc định hoạt động giữa mọi site-to-site gateways.

**Bước tiếp:** quan sát actual public IP after NAT, peer configuration, NAT-T keepalive, SA endpoint/ID and logs, WAN captures hai bên. Chỉ owner mới thay peer address/mobility policy hoặc initiate rekey có kiểm soát; không clear SAs live để “cập nhật”.

## 44. Tình huống J — Health probe qua VRF khác, failover kích hoạt sai

**Triệu chứng:** SD-WAN SLA dashboard báo “VPN backup healthy”, path private degraded nhưng primary chưa được rút khỏi FIB. Probe health chạy từ management VRF với source IP của gateway, còn application traffic từ `apps-vrf` qua ACL/route khác.

**Bằng chứng:** Probe từ management VRF có RTT thấp; application source route get chọn private CE, TCP SYN tại gateway private egress nhưng B không thấy. Monitoring BFD/SLA path ID chỉ thuộc management probe, không phải app route.

**Suy luận:** **độ khỏe của probe không đại diện cho đường app**. Có thể tracker sai source/interface, threshold hoặc policy match; không phải VPN bị lỗi mặc dù các app vẫn fail.

**Bước tiếp:** probe target/source/DSCP/VRF/protocol, thresholds, FIB per app source, SD-WAN path selection logs, provider events. Không hạ threshold hoặc gắn tất cả ứng dụng vào backup khi chưa định nghĩa failover policy và SLA.

## 45. Tình huống K — BGP Established nhưng prefix bị lọc ở một site

**Triệu chứng:** Gateway A có BGP neighbor B `Established` qua backup tunnel, nhưng chỉ một số remote prefixes được nhận. `10.30.0.0/16` có, `10.31.5.0/24` mới thêm không có. App tới subnet mới không route, app tới subnet cũ tốt.

**Bằng chứng:** A received/accepted route table thiếu `10.31.5.0/24` hoặc B advertised-routes bị filter bởi prefix-list/route-map, while B’s local FIB has subnet. SA selectors có thể đủ rộng cho hai ranges.

**Suy luận:** **BGP route distribution/policy** là nghi vấn mạnh, không phải mọi CHILD SA thiếu. BGP TCP session không đồng nghĩa mọi prefix truyền được.

**Bước tiếp:** prefix advertisements/filters in/out, route limits, VRF/AFI, next-hop reachability, B route return advertisements. Không quảng bá `0.0.0.0/0`/accept-all BGP để vá subnet thiếu.

## 46. Tình huống L — Failback quá nhanh làm kết nối liên tục reset

**Triệu chứng:** Provider private link chập chờn: BFD down vài giây, rồi up, SD-WAN route flip private→IPsec→private nhiều lần; user báo gRPC stream bị reset trong khi SYN GET mới đôi lúc thành công.

**Bằng chứng:** Route change logs 09:03:10, 09:03:19, 09:03:27; HA firewall conntrack updates/old sessions bị mất trong mỗi flip; jitter/loss tại private link vượt threshold sau hồi phục. Không thấy long-term IKE authentication failures.

**Suy luận:** nghi **route flapping/hold-down/preemption/session continuity** do health feedback, không phải chỉ một rekey IPsec. Không có nghĩa private circuit không cần sửa; provider degradation có thể là nguồn ban đầu.

**Bước tiếp:** route/BFD/SLA time series, app old/new TCP tuples, gateway state sync, provider error counters và owner failback policy. Không tăng timers theo đoán: có thể kéo dài outage thực nếu primary đã chết.

## 47. Tình huống M — HTTP body lớn treo trên IPsec backup vì PMTU

**Triệu chứng:** Small HTTPS GET trên private và VPN đều trả 200, nhưng download file lớn qua VPN backup treo. TCP handshake và TLS ClientHello/ServerHello thành công; A client capture thấy TCP retransmissions của data lớn. B server có dữ liệu đã gửi; ICMPv6 PTB hoặc IPv4 Fragmentation Needed bị chặn trên return.

**Suy luận:** **PMTU black hole do tunnel encapsulation/ICMP filtering** phù hợp với kích thước/phạm vi, hơn là tuyến tới peer mất hẳn. Nhưng backend queue/traffic shaping cũng có thể gây symptom; cần kiểm packet sizes/ICMP/MTU và app logs.

**Bước tiếp:** effective route MTU, tunnel overhead, TCP SYN MSS, DF flag/IPv6 PTB, size-correlated packet loss, ICMP policy. Không giảm toàn bộ host MTU hoặc clamp MSS tùy tiện khi chưa có owner/rollback.

## 48. Tình huống N — Split DNS làm traffic thoát Internet trực tiếp

**Triệu chứng:** Trước failover, `orders.corp.example` resolve `10.30.40.25`, đi private. Sau failover, resolver khác trả `203.0.113.25` (public WAF). IPsec SA, BGP và route private đều khỏe, nhưng client HTTPS nhận 403 từ WAF public.

**Suy luận:** **request thực đi destination IP khác**, không đi tunnel backup như giả định. HTTP 403 có thể do WAF/app public policy, không phản ánh VPN failure.

**Bước tiếp:** DNS answers per client/resolver/time, app actual peer IP, search domain/TTL/cache/proxy, FIB for public IP, WAF logs/request IDs. Không ép route đến private IP qua DNS override trên production mà không kiểm certificate/SNI và dependency.

## 49. Tình huống O — ESP counters sau HA failover bị coi là packet loss

**Triệu chứng:** Before trên gateway active A1 `encrypted_pkts=2,000,000`; after trên A2 (vừa tiếp quản HA) `encrypted_pkts=4,000`. Báo cáo tính “mất 1,996,000 packets”, trong khi một GET test vẫn thành công.

**Suy luận:** so **counters khác HA member/counter epoch** là sai. Dù public peer IP/VIP giống, A1 và A2 có state/counters riêng; SPI cũng có thể thay. Không dùng counter decrease để tính loss nếu không chứng minh cùng SA/member/epoch.

**Bước tiếp:** ghi active member, SA identity/SPI, failover/rekey time, time series per member, decrypt at B, app flow outcomes. Restart counter/clear statistics không cần thiết và có thể làm mất forensic evidence.

## 50. Tình huống P — TCP/TLS qua VPN tốt nhưng HTTP 504 do backend

**Triệu chứng:** A client gọi HTTPS tới B trong failover nhận HTTP 504 sau 8 giây. Packet trace ở A/B chứng minh TCP SYN/SYN-ACK, TLS handshake và HTTP request bytes tới reverse proxy B. Proxy logs cho request ID `req-P77` có upstream DB/app timeout; app B query database mất 7,5 giây, IPsec decrypt counters và route ổn định.

**Suy luận:** đường VPN và transport **đã phục vụ request tới gateway/app**, không thể quy HTTP 504 do tunnel chỉ từ mã lỗi. Backend/app dependency bottleneck là nghi vấn chính; vẫn cần kiểm có network call nội bộ giữa app B↔database bị lỗi không, nhưng đó là **flow mới** với source/dest/path khác.

**Bước tiếp:** backend request trace, DB metrics, proxy upstream attempts/timeout, response origin, packet/log correlation; không tăng IPsec DPD/rekey timers để sửa HTTP application timeout.

### 50.1. Tổng hợp 16 ca theo ranh giới

| Ca | Điểm nghi vấn chính | Evidence quyết định |
| --- | --- | --- |
| A | Provider private forwarding | A private egress có SYN, B ingress không; route còn private |
| B | FIB static route thắng BGP backup | BGP RIB vs actual source FIB |
| C | Subnet mới ngoài traffic selector | TSi/TSr, no matching encrypt despite route |
| D | VTI route có nhưng SA không encrypt | Interface vs matching SA counters/marks |
| E | A WAN ESP có, B WAN ESP không | Two-ended outer capture, ISP/NAT ACL |
| F | IKE OK nhưng raw ESP bị chặn | UDP500 works, protocol 50 blocked |
| G | B decrypt OK, backend không nhận | B inner route/firewall drop |
| H | Return asymmetric, stateful drop | B private SYN-ACK vs A VPN, conntrack |
| I | ISP failover đổi NAT peer endpoint | UDP4500 public tuple/SA endpoint mismatch |
| J | SLA probe ở sai VRF | Probe source/path vs app FIB |
| K | BGP prefix filter | Received/advertised prefix, route-map |
| L | Fast failback/flapping | BFD/SLA/FIB timeline + old TCP resets |
| M | PMTU black hole trên IPsec | Large data retransmissions + PTB/MTU |
| N | Split DNS đổi đích sang public WAF | Actual resolved peer/route/request ID |
| O | HA counter epoch đổi | Gateway member/SPI identity |
| P | App/gateway 504 dù transport tốt | Backend trace/DB timeout/HTTP provenance |



## 51. Lab tổng hợp: khoanh vùng failover từ private WAN sang IPsec Internet

### 51.1. Điều kiện lab và quyền

Trong **lab có quyền**, bạn có:
 
- **Site A:** client `10.10.20.15`, gateway A, primary private WAN và backup VPN tunnel `vti0` qua ISP.
- **Site B:** server `10.30.40.25:443` với endpoint `GET /api/health` read-only, gateway B nhận private hoặc IPsec.
- IPsec peer public endpoints `192.0.2.1↔198.51.100.2`.
- Monitoring có BGP route/FIB, IKE/CHILD SA metadata, encrypt/decrypt counters, firewall drop logs và client/proxy request ID.
- Chỉ được **đọc** route/SAs/logs và gửi **một GET** đã duyệt tại thời điểm trạng thái có sẵn. **Không chủ động ngắt private circuit để gây failover** trừ khi giảng viên/owner đã cung cấp lab tách biệt với production và được phép thực hiện.

**Mục tiêu:** trả lời route đã chuyển sang backup chưa; SA có xử lý đúng source subnet không; gói đi và về qua đâu; nếu app fail thì ranh giới nghi vấn nhỏ nhất là gì.

### 51.2. Bước 1 — Ghi phạm vi test

```text
RUN_ID=HYBRID-VPN-001
Time zone=UTC; source/time window fixed
Source IP=10.10.20.15, source VRF=apps-vrf
Destination=10.30.40.25:443/TCP
Name=orders.corp.example (record resolved IP)
Expected current path=private unless down, backup=IPsec VTI
IKE peers=192.0.2.1 and 198.51.100.2
Allowed probe=one GET /api/health, connect 3s / total 12s
Not permitted: route change, tunnel restart, SA/CT flush
Capture scope=two sites, header only if approved, ≤15s/60 packets
```

Các giá trị chỉ là mẫu, **không dùng trực tiếp trên mạng thật**. Với nhiều tenant VRFs, phải xác định app source/ingress interface; `ip route get` trên một host có thể không mô phỏng đầy đủ PBR của forwarded flows.

### 51.3. Bước 2 — Snapshot config và trạng thái

```bash
# Trong lab Linux gateway A nếu có quyền:
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
ip -br link
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -4 route get 198.51.100.2

# Nếu strongSwan đang dùng, chỉ đọc summary SA:
swanctl --list-sas

# Nếu FRR đang dùng, chỉ đọc route/BGP:
vtysh -c 'show bgp summary'
vtysh -c 'show ip route 10.30.40.25'
```

Dùng tương đương ở gateway B/cloud VPN; ghi hostname/active HA member, SA identity, SPI/lifetime, inner protected subnets, FIB return. **Không** đưa `ip xfrm state` raw/full config chứa secret material vào ticket.

### 51.4. Bước 3 — Snapshot counter trước phép thử

| Nguồn | Trường before | Điều phải chốt |
| --- | --- | --- |
| A private WAN | tx/rx, errors/discards | Interface và counter epoch |
| A VPN SA | outbound SPI, encrypted packets | Same SA identity before/after |
| A WAN | ESP/UDP4500, drops | Đúng ISP interface/NAT tuple |
| B WAN | received ESP/UDP4500 | Đúng active gateway B |
| B VPN SA | inbound SPI, decrypted packets/errors | Same peer/SA/window |
| B LAN | interface packets/ACL counters | Đúng source/dest inner |
| App client/server | request ID, TCP state, status | Không trộn background flows |

Nếu không có quyền đọc một lớp, ghi `NOT_AVAILABLE`; không tự suy 0.

### 51.5. Bước 4 — Tạo một phép thử có kết quả app rõ

```bash
# Chạy trên client được phép, đúng thời gian và DNS scope đã xác nhận.
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

Ghi exit code, stderr và request ID nếu được ứng dụng cấp. Với proxy variables, công cụ có thể đi proxy HTTP thay vì VPN; cần ghi actual peer/route. **Không** disable certificate validation để biến TLS failure thành “mạng tốt”.

### 51.6. Bước 5 — Timeline dataset giả định

```text
09:02:55Z  A FIB to 10.30.40.25: private-ce
09:02:55Z  B FIB to 10.10.20.15: private-ce
09:03:09Z  Private provider reports loss beyond CE
09:03:12Z  A link monitor fails; route changes to vti0
09:03:13Z  A IKE SA established, CHILD SA selectors valid
09:03:14Z  Client new SYN 10.10.20.15:51422→10.30.40.25:443
09:03:14Z  A inner capture: SYN
09:03:14Z  A encrypted packets +1 and UDP4500 WAN egress seen
09:03:15Z  B WAN UDP4500 ingress, decrypt success, B LAN sees SYN
09:03:15Z  B backend sees SYN, emits SYN-ACK
09:03:15Z  B FIB to 10.10.20.15 still private-ce
09:03:15Z  B private WAN egress sees SYN-ACK
09:03:15Z  A VPN return sees no SYN-ACK
09:03:17Z  Client TCP SYN retransmission, no TCP connect
09:03:35Z  B route convergence selects vti0 to 10.10.20.0/24
09:03:37Z  New SYN/SYN-ACK completes; HTTPS GET returns 200
```

Đây là **dataset bài tập**, không phải mạng thật. Tất cả timestamps của nhiều site được giả định đồng bộ đủ cho phân tích; trên production phải ghi NTP/clock offset hoặc dùng tương quan 5-tuple/sequence.

### 51.7. Câu hỏi và đáp án dataset

**Câu 1. A có mã hóa request không?** Có dấu hiệu A đã mã hóa một packet mới cho đúng flow tại 09:03:14, vì cùng thời điểm inner SYN và outbound encrypted +1/UDP4500 WAN. Cần xác nhận counter không thuộc background flow; trong dataset giả định ta có trace mapping đủ tốt.

**Câu 2. B có nhận và giải mã không?** Có: B WAN UDP4500, B decrypt success và B LAN inner SYN. Vì vậy không ưu tiên giả thuyết “ISP drop tất cả ESP”.

**Câu 3. Server B có mở TCP port không?** Có: backend nhận SYN và phát SYN-ACK. Nhưng chưa chứng minh TLS/HTTP thành công ở lần thất bại vì client không hoàn tất handshake.

**Câu 4. Packet dừng ở đâu?** Reply SYN-ACK rời B qua **private WAN** trong khi A đang dùng VPN; nếu stateful policy/route private fail, đây là ranh giới nghi vấn. Không cần thay proposal hoặc DNS trước khi làm rõ return.

**Câu 5. Root cause xác nhận ở mức nào?** Dữ kiện chứng minh **route bất đối xứng trong convergence window** và có thể góp phần timeout. Để khẳng định đúng firewall/underlay drop, cần thêm A private ingress, stateful drop logs/provider evidence. Không gán “BGP convergence là root cause duy nhất” khi còn thiếu đoạn A private.

**Câu 6. Bước xác minh sau một change được duyệt là gì?** Run mới với route/FIB A+B ổn định, cùng client source/port/Host, xác nhận SYN and SYN-ACK trên correct IPsec path, TLS/HTTP result, old/new connection behavior và rollback; kiểm policy security vẫn đúng.

### 51.8. Biến thể 2 — Route cả hai chiều đúng nhưng SA không decrypt

```text
A private→VPN route move: done
A inner SYN observed, encrypted packets rise
A WAN UDP4500 observed; B WAN UDP4500 observed
B inbound SA decrypted packets unchanged
B logs ESP replay/ICV errors around matching SPI
Backend B sees no SYN
```

**Lời giải:** ưu tiên **B-side IPsec acceptance/decrypt/replay/auth/state** thay vì backend TCP. Tuy nhiên cần kiểm SA SPI/rekey epoch: B có thể đang theo dõi SA khác, WAN UDP4500 có thể thuộc IKE/keepalive/background; chỉ nâng mức chắc chắn khi log/replay/SPIs tương ứng packet được đo. **Không flush SA** để test, vì sẽ phá khả năng điều tra.

### 51.9. Biến thể 3 — Tunnel khỏe, DNS chọn public Internet

```text
Old resolver answer: orders.corp.example → 10.30.40.25
New resolver answer: orders.corp.example → 203.0.113.25
curl peer: 203.0.113.25, http=403
A FIB for 203.0.113.25: default ISP direct
IPsec SA and private route for 10.30.40.25: healthy
```

**Lời giải:** lỗi đang điều tra là **DNS/traffic path change** hoặc WAF/auth policy của public endpoint, không có chứng cứ VPN gây HTTP 403. Giữ nguyên hostname, kiểm split DNS, actual peer, app/WAF logs và trusted proxy; không ép NAT hoặc subnet route theo đoán.

### 51.10. Bước 6 — Bảng đối chứng sau change được phê duyệt

| Chỉ tiêu | Run trước sửa | Run sau sửa | Điều kiện so |
| --- | --- | --- | --- |
| A selected path | VPN | VPN | Cùng source VRF, dest IP |
| B return path | Private | VPN | Đúng prefix/source |
| A encrypt | Có | Có | Cùng peer, SA epoch hợp lệ |
| B decrypt | Có | Có | Cùng direction, không lỗi |
| Server SYN-ACK | Private egress | VPN encrypt egress | Packet capture hai hướng |
| Client TCP connect | Timeout | Established | New flow và timing |
| TLS/HTTP | Không bắt đầu | GET 200 | Same endpoint, certificate valid |
| Security policy | Không thay | Không thay trừ change approved | No unintended allow-all |

Các số/cột là minh họa. Một request thành công sau sửa chưa đủ chứng minh mọi subnets/ports đều khỏe; có thể cần run IDs khác theo service và regression test/security owner.



## 52. Bài tập có đáp án

### Bài 1 — Từ “VPN UP” kết luận được gì?

IKE SA và CHILD SA đều established, nhưng HTTPS timeout. **Đáp án:** chỉ biết control/data security associations hiện có; phải kiểm route/selector, encrypt/decrypt counters, firewall, return path và TCP/TLS/HTTP. Không tự gọi tunnel healthy end-to-end.

### Bài 2 — Private interface carrier UP nhưng backend mất kết nối

**Đáp án:** carrier không phản ánh toàn bộ provider transport. Kiểm CE–PE/BGP/BFD, private egress A vs ingress B, provider VRF/MPLS/attachment route và FIB; không shutdown interface theo đoán.

### Bài 3 — IKE UDP/500 qua nhưng ESP không qua

**Đáp án:** IKE thành công không chứng minh data ESP được allow. Xác định NAT-T có dùng không; raw ESP protocol 50 hoặc UDP4500 path, ACL two-way và SA counters.

### Bài 4 — NAT-T dùng port nào?

**Đáp án:** ESP có thể được đóng trong **UDP/4500** khi NAT-T, IKE có thể dùng UDP500/4500. Raw ESP là IP protocol 50, không phải TCP port 50; không gộp mọi UDP4500 thành một HTTP flow.

### Bài 5 — CHILD SA có nhưng flow không match

**Đáp án:** kiểm TSi/TSr, source subnet/port/protocol/inner NAT order và routing/PBR; CHILD SA có thể phục vụ subnet khác.

### Bài 6 — Source subnet mới không đi tunnel, subnet cũ tốt

**Đáp án:** nghi traffic selector/SPD, firewall source match, route advertisement/VRF cho subnet mới. So A/B selectors/return prefixes; không mở `0.0.0.0/0` để vá nhanh.

### Bài 7 — Route tới private subnet chọn VPN nhưng route tới peer public cũng chọn VPN

**Đáp án:** có nguy cơ recursive/underlay routing blackhole. Peer public IP thường cần route qua WAN/ISP theo thiết kế, riêng traffic private qua VTI; kiểm FIB/PBR/VRF.

### Bài 8 — BGP backup Established nhưng packet vẫn vào private CE

**Đáp án:** BGP RIB không đồng nghĩa kernel FIB. Static preferred route, route tracking, policy table hoặc administrative distance có thể vẫn ưu tiên private.

### Bài 9 — Prefix advertised nhưng không trong route table A

**Đáp án:** kiểm import/export prefix-list/route-map/community, AFI/VRF, next-hop resolution và best path/FIB installation; BGP neighbor Established chưa đủ.

### Bài 10 — Static route không withdraw khi carrier còn UP

**Đáp án:** track object có thể chỉ giám sát interface local, không giám sát provider end-to-end. Cần xem probe/BFD/SLA scope và route tracking; không tự sửa metric.

### Bài 11 — BFD Down có chứng minh app subnet hỏng?

**Đáp án:** chưa chắc; BFD đo bidirectional forwarding tới BFD peer qua path được cấu hình, không tự kiểm app prefix/port. Có thể là false flap do control-plane scheduling/packet drop/rate limit.

### Bài 12 — IKE `AUTHENTICATION_FAILED`

**Đáp án:** hướng tới peer ID, certificate/PSK/trust/clock, chưa đủ nói IP/route. Không chia sẻ PSK/private keys; kiểm control-plane logs ở cả peers.

### Bài 13 — IKE `TS_UNACCEPTABLE`

**Đáp án:** hướng tới mismatch traffic selectors/IPsec policy/inner CIDR; đọc local/remote TSi/TSr, NAT, source subnet. Không bỏ selector validation cho mọi subnet.

### Bài 14 — A encrypt counter tăng 500, B decrypt tăng 490

**Đáp án:** chưa thể kết luận 10 gói mất vì aggregate/background, clock alignment, SA epoch/SPI và replay/ICV/drop semantics. Cần cùng SA/flow/window và two-end packet evidence.

### Bài 15 — A encrypt counter giảm sau test

**Đáp án:** có thể rekey/HA member/counter reset, **delta invalid** nếu counter epoch không giống. Ghi SPI/member/timestamp mới và đo lại.

### Bài 16 — B giải mã packet nhưng server không nhận SYN

**Đáp án:** ưu tiên B post-decrypt firewall/VRF/route/backend LAN/host ACL. Cần B decrypt→B LAN→server ingress captures, không quy ISP nếu đã có inner packet ở B.

### Bài 17 — Backend nhận SYN, A không nhận SYN-ACK

**Đáp án:** kiểm backend có phát SYN-ACK, B return FIB/SA, B private vs VPN egress, A decrypt/NAT/conntrack và firewall. Không nói server không listen khi có SYN-ACK.

### Bài 18 — A→B đi VPN, B→A đi private

**Đáp án:** asymmetry có thể gây stateful drop nếu policy/state không hỗ trợ. Không coi asymmetry tự là lỗi; cần xác nhận reply arrival và firewall session semantics.

### Bài 19 — Existing TCP fail sau route flip, new TCP tốt

**Đáp án:** nghi NAT/conntrack/5-tuple/session continuity/old path state; kiểm per-flow TCP SEQ/ACK và translated source, không kết luận tunnel chung vẫn hỏng.

### Bài 20 — New connections fail, old streams vẫn tốt

**Đáp án:** có thể policy/state for new SYN, NAT port/selector, route to new peer khác; existing TCP reuse state. Kiểm new flow path và per-flow ACL, không suy từ old stream.

### Bài 21 — Sau ISP failover, VPN peer public IP thay

**Đáp án:** kiểm NAT-T tuple, IKE peer identity/address acceptance, NAT state, return public IP, MOBIKE/version support và SA rekey logs. Không ép clear SAs.

### Bài 22 — BFD/health probe management VRF tốt nhưng app VRF fail

**Đáp án:** probe không đại diện app source/route. Kiểm policy route/VRF, actual probe source/dest/protocol, SLA thresholds và per-app data path.

### Bài 23 — Route private/vpn cùng prefix nhưng preference khác

**Đáp án:** cần đọc actual FIB route selection, static/BGP distance, PBR/ECMP và track state. Không suy từ một route entry trong config không biết active.

### Bài 24 — Giữa failback, route A và B chuyển khác thời điểm

**Đáp án:** có thể tạo asymmetric return và ngắt sessions. Dùng route event timeline cả hai sites, security state, hold-down/preemption policy và packet evidence.

### Bài 25 — `ping` 0% loss nhưng HTTPS 504

**Đáp án:** ICMP khác source/port/size/route và 504 có thể từ proxy/backend; kiểm TCP/TLS/HTTP request IDs, SYN/ACK, source route/ACL, backend traces.

### Bài 26 — GET nhỏ tốt, download lớn treo qua backup VPN

**Đáp án:** nghi PMTU/MSS/ICMP blackhole do ESP/NAT-T overhead; kiểm packet sizes/DF/ICMPv6 PTB/TCP retransmit, tunnel MTU. Không set MSS tùy tiện.

### Bài 27 — IPv4 route OK, IPv6 fail

**Đáp án:** kiểm IPv6 route/VRF, ND, firewall, selectors/SA support, AAAA records và PMTUD ICMPv6; không mặc định IPv4 NAT-T rules là đủ IPv6.

### Bài 28 — DNS sau failover trả public IP thay private

**Đáp án:** traffic có thể đi **direct Internet/WAF** chứ không qua site-to-site. Ghi actual peer/resolver/route, app/WAF status; không sửa IPsec khi flow không chạm tunnel.

### Bài 29 — `curl http_code=000`

**Đáp án:** chưa nhận HTTP response status, có thể DNS/connect/TLS/timeout; cần exit code/stderr/timings. Không báo HTTP 500.

### Bài 30 — TLS cert mismatch trong khi SYN/ACK thành công

**Đáp án:** TCP path đã hoàn thành tới peer, ưu tiên cert/SNI/trust/hostname/time/proxy, không tự quy VPN packet loss.

### Bài 31 — HTTP 403 sau khi DNS đổi sang WAF public

**Đáp án:** WAF/authz route có thể trả 403; cần request ID, actual peer and response origin. 403 không chứng minh site-to-site tunnel hỏng.

### Bài 32 — HTTP 504 từ B reverse proxy

**Đáp án:** có thể backend app/DB timeout, route/proxy retry, không tự là VPN loss. Dùng proxy upstream logs, app trace, TCP transport evidence và request ID.

### Bài 33 — Cloud VPN console “Available”, app subnet fail

**Đáp án:** status tổng quan không chứng minh per-subnet route table association/propagation/ACL/return. Kiểm cloud attachment, effective routes, tunnel counters và vNIC/server logs theo timestamp.

### Bài 34 — Conntrack count thấp cuối test

**Đáp án:** count là gauge; có thể peak table full giữa test. Cần time series/insert_failed/drop events đúng node/epoch; không flush conntrack.

### Bài 35 — WAN pcap thấy UDP4500 nhưng B không thấy inner SYN

**Đáp án:** UDP4500 có thể là IKE/keepalive/ESP cho flow khác; phải kiểm SPI/SA counters/decrypt and inner captures, capture drops/filter/time, không tự kết luận B decrypt bug.

### Bài 36 — Packet pcap `dropped by kernel` = 200

**Đáp án:** thường là mất packets **trong capture path/kernel socket buffer**, không tự là WAN loss. Giảm phạm vi/snaplen, kiểm collector CPU và đối chiếu app sequence/two-end captures.

### Bài 37 — Gateway `rx_dropped=0` chứng minh không packet loss?

**Đáp án:** không, chỉ metric tại interface/epoch đó; packet có thể mất upstream, SA replay/ICV, firewall, CPU queue hoặc backend. Cần nhiều ranh giới.

### Bài 38 — BGP route được withdraw nhưng app không failover

**Đáp án:** static/PBR/VRF/SD-WAN policy có thể vẫn chọn private; kiểm FIB exact source/dest và route tracking. Withdraw BGP chỉ một lớp.

### Bài 39 — Lỗi chỉ sau khi trở về đường private

**Đáp án:** ưu tiên failback/preemption/hold-down, BGP route flap, sessions cũ qua VPN và B return route; cần timeline thay vì chỉ IKE logs.

### Bài 40 — Sau thay route, một GET trả 200: đã khắc phục toàn site?

**Đáp án:** chưa. Cần verify đúng path/private/backup, source subnets, return routes, IP family, old/new TCP, large payload/MTU, policy isolation, error rate/tail latency và rollback. Một HTTP 200 không đủ cho toàn bộ hybrid network.



## 53. Câu hỏi thường gặp khi xử lý sự cố VPN và mạng lai

### 53.1. Tại sao tunnel ghi UP nhưng site B không truy cập được?

Vì trạng thái IKE/CHILD SA không kiểm tra toàn bộ route, traffic selector, firewall, NAT và return path. Đặc biệt một **SA aggregate** có thể đang truyền background traffic dù subnet ứng dụng chưa được bảo vệ hoặc B route tới subnet nguồn A sai. Hãy chọn đúng 5-tuple, kiểm encrypt/decrypt direction và FIB ở hai sites.

### 53.2. Private circuit UP có loại được lỗi nhà mạng?

Không. Interface carrier chỉ phản ánh local port/next hop theo implementation. Provider MPLS VRF, PE route, cloud attachment, cross-connect hoặc underlay forwarding có thể lỗi phía trong khi Ethernet vẫn UP. Cần provider evidence và packet/route hai đầu.

### 53.3. Đã có BGP Established, sao backup không hoạt động?

BGP session không cam kết mọi prefix được quảng bá/nhận/accept/cài FIB. Static route/tracking, VRF/PBR, next-hop recursion hoặc policy có thể làm data flow vẫn đi private. Kiểm actual route lookup theo nguồn ứng dụng, không chỉ summary neighbor.

### 53.4. Vì sao DPD không phát hiện gián đoạn ngắn?

DPD/liveness phụ thuộc timer, peer CPU và control-plane reachability. Đường có thể mất data trong vài giây nhưng IKE SA chưa bị coi là dead; ngược lại DPD có thể timeout khi control traffic rate-limited. Không dùng duy nhất DPD làm app SLA health.

### 53.5. Nên làm gì khi peer A encrypt nhưng B decrypt không tăng?

So SPI/SA epoch/counter identity và **outer packets tại WAN hai đầu**. Nếu B WAN không có ESP/NAT-T, nghi ISP/ACL/peer route; nếu B WAN có mà decrypt không, nghi SA SPI/replay/ICV/policy (sau khi loại packet thuộc IKE/background hoặc sai SA). Không clear SAs ngay để thử.

### 53.6. NAT-T có tự chữa mọi NAT và asymmetric routing?

Không. NAT-T giải quyết việc vận chuyển ESP qua NAT theo thỏa thuận, nhưng không tự sửa inner source subnet NAT, firewall policy, reverse path, peer identity, MTU, routing loops hoặc IKE SA liveness. CGNAT/ISP NAT mapping timeout cũng có thể ảnh hưởng peer.

### 53.7. Có thể sniff HTTP path qua ESP WAN không?

Không từ packet ESP mã hóa nếu không có quyền và cơ chế giải mã hợp lệ. WAN capture chủ yếu cho thấy peer IP, UDP500/4500/ESP, timing/size/SPI ở mức có thể quan sát; **inner TCP/TLS/HTTP** cần capture ở hai đầu trước/sau xfrm và app/proxy logs. Ngay inner HTTPS capture cũng không thấy HTTP path/status nếu TLS vẫn mã hóa.

### 53.8. Một `ping -M do` fail chứng minh MTU black hole?

Không. ICMP có thể bị chặn hoặc rate-limit; kích thước `-s` là ICMP payload không phải MTU tổng, và route/protocol khác ứng dụng. Kết hợp TCP MSS/segment sizes, DF/ICMP Fragmentation Needed, IPv6 PTB, large vs small traffic, tunnel overhead và server logs.

### 53.9. Có thể chuyển all traffic về backup để “tách lỗi” không?

Đây là **thay đổi production** có thể đẩy quá tải ISP/crypto gateway, thay source IP/NAT/firewall trust và làm rớt sessions. Không thực hiện khi chưa có owner approval, traffic budget, health check, security review, rollback và người trực giám sát. Chẩn đoán read-only vẫn có thể làm đủ để đưa ra đề xuất thay đổi hẹp.

### 53.10. Failover và failback có cần cùng timers?

Không có quy tắc timer chung. Các kiến trúc dùng detection/hold-down/preemption để cân bằng convergence và tránh flapping; giá trị phù hợp tùy SLA, link loss pattern, BFD, BGP và session continuity. Cần time series trước khi đề xuất thay đổi, không chỉnh “cho nhanh” theo một số cố định.

### 53.11. Có nên log toàn bộ bảng XFRM/PSK để tìm lỗi auth?

Không. Một số dumps SA có thể lộ crypto key material, peer identity hoặc tenant CIDRs. Chỉ thu IKE negotiation errors, SA SPI, selected proposals, selectors, lifetime và counters **đã được redact** từ công cụ an toàn/owner; không đưa PSK, secrets hoặc private keys vào ticket.

### 53.12. Tại sao `conntrack` không có session dù app gửi request?

Có thể flow chưa tới gateway, state được xử lý bởi ASIC/other namespace/backend, bị drop trước CT, đã được proxy terminate, hoặc tool không có quyền/view đúng table. **Không có entry** chưa chứng minh không có packet; kiểm source/capture/hook và driver offload, kiểm CLI output exit code.

### 53.13. Ở cloud managed VPN không có quyền tcpdump tại gateway thì làm sao?

Dùng cloud VPN tunnel metrics/logs, route table/attachment/propagation, VPC/VNet flow logs và packet capture từ workloads/vNIC/edge do bạn có quyền; yêu cầu provider/owner dữ liệu phần không quan sát. **Không tự điền** decrypt/ESP state khi chỉ thấy Cloud tunnel “Available”.

### 53.14. Nếu chỉ request tới tên miền fail nhưng IP riêng hoạt động?

Ưu tiên split-horizon DNS, search domains, A/AAAA response, proxy variables, TLS SNI/hostname và DNS cache. Test IP direct cho TLS có thể thay hostname validation; giữ SNI bằng test lab phù hợp, không disable cert verification.

### 53.15. Tunnel có latency cao nghĩa private route bị sai?

Chưa chắc. Latency có thể từ ISP RTT, encryption CPU, queues, retransmissions, application backend hoặc đường vật lý xa hơn. Xem BGP/FIB actual path, per-link RTT/loss/queue metrics, TCP connect vs TLS vs TTFB và backend spans.

### 53.16. Một request 200 sau thay đổi có đủ xác nhận fix?

Không. Cần xác nhận **đúng active path**, return symmetric/asymmetric policy, multiple source subnets, protocol/IP family, large body/MTU, established/new connections, TLS cert/security policy và provider/backup behavior, cộng kiểm error rates/tail latency trong thời gian theo change plan.

## 54. Mẫu báo cáo sự cố và cách giao đúng owner

Biên bản cần đủ để người khác tái hiện **đúng flow, đúng đường transport, đúng SA/route và đúng clock**:
 
```text
INCIDENT ID / UTC BEGIN-END / TIMEZONE:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Impact: affected sites/subnets/users/protocols/percent:
Source IP/subnet/VRF/zone, client hostname/node, test owner:
Destination DNS name, A/AAAA resolved peer, dest IP:port:
Expected primary private circuit and backup (VPN or direct Internet):
Site A/B gateway identities, HA active members, ISP/CE/PE interfaces:
Private circuit ID/provider state/underlay link counters:
VPN IKE peer public IP/port, version, IKE SA status/errors:
CHILD SA selector/source/dest, SPI in/out, epoch and counters:
DPD/rekey/NAT-T status, ESP/UDP4500 paths and peer translations:
Route control plane: BGP/BFD peers, received/advertised prefixes:
Route data plane: source FIB/PBR/VRF/table, chosen next-hop/path:
Return route at B for exact source IP/VRF, asymmetry assessment:
Firewall/NAT policy IDs, inner/outer translated tuples, CT state:
Time of route/SLA/BGP/SA transitions and clock offsets:
Snapshot BEFORE: selected interface/SA/firewall counters and epoch:
Snapshot AFTER: same sources; valid deltas or DELTA_INVALID:
Probe details: one approved request, timeout, exit code/stderr:
Client DNS/TCP/TLS/HTTP/gRPC timings and actual response status:
Captures: A inner/A WAN/B WAN/B inner/server + return interfaces:
Each capture interface/filter/snaplen/count/dropped by kernel:
Last-seen packet, next boundary absent and alternative paths:
Remote app/proxy logs, request/trace ID and backend status:
Packet loss/MTU/MSS/ICMP PTB/ESP errors if relevant:
Observed facts, supported hypotheses, untested alternatives:
Security/data minimization: no keys, redact IPs/tokens, retention:
Provider/cloud/network/security/app owner for next evidence:
Approved intervention/change ID, risk, rollback and post-change tests:
Confidence and limitations of conclusion:
```

### 54.1. Ví dụ kết luận đúng ranh giới

> “Từ 09:03:12 đến 09:03:17 UTC, client `10.10.20.15` gọi `10.30.40.25:443`. Site A route lookup của source ứng dụng chọn backup IPsec `vti0` sau khi private path degraded; matching CHILD SA outbound counter và WAN UDP4500 tăng khi SYN được gửi. Site B WAN nhận UDP4500, giải mã và chuyển SYN đến server; server trả SYN-ACK. Tuy nhiên, site B FIB trong cùng thời điểm còn chọn **private CE** cho return prefix `10.10.20.0/24`, và SYN-ACK được quan sát ra private interface, không qua B IPsec outbound. Client A retransmit SYN và timeout. Dữ kiện chứng minh **return path lệch giữa thời gian convergence**; cần network owner xác nhận A private ingress/stateful firewall drop và điều chỉnh route failover phối hợp hai sites theo change control. Chưa có căn cứ thay IKE proposals hoặc backend HTTP.”

Kết luận đã nối **đường đi+về, thời gian, FIB, SA, pcap và ứng dụng**; không chỉ nói “VPN bị lỗi”. Nếu thiếu WAN captures, ghi mức tin cậy thấp hơn và đo phần còn thiếu.

### 54.2. Ví dụ kết luận chưa đạt

> “Tunnel UP mà HTTPS timeout, chắc IPsec lỗi. Hãy flush SA, disable firewall rồi ép route sang Internet.”

Sai vì tunnel status không mô tả route/selector/return/TLS/HTTP; thao tác đề xuất có thể mở sai security boundary hoặc gây gián đoạn hàng loạt flows. Thiếu chứng cứ để quyết định đổi.

### 54.3. Bàn giao owner theo ranh giới

| Điểm nghi vấn đã khoanh | Owner phù hợp | Bằng chứng nên gửi |
| --- | --- | --- |
| LAN source/VLAN/ARP/VRF | Network LAN/platform | Client route, gateway ingress, ARP/ND, ACL |
| CE–PE/private transport | ISP/provider/circuit owner | Circuit ID, UTC, A egress/B ingress, BGP/BFD |
| Public underlay/ESP block | ISP/firewall/cloud edge | Peer IP/ports, ESP/UDP4500 packet time, ACL logs |
| IKE/CHILD SA negotiation | VPN/security platform | IKE event, selectors, SPI, rekey timing, no keys |
| Route/BGP/SD-WAN failover | Hybrid network engineer | FIB both sites, prefixes, trackers, path transitions |
| NAT/conntrack/return ACL | Firewall/security owner | Inner/outer tuples, rule IDs, state/drop logs |
| PMTU/queue/loss | Network transport/host owner | Size-based traces, PTB, MSS, qdisc, tunnel path |
| DNS/name/IP family | DNS/platform team | Resolver, A/AAAA, actual peer, search/TTL |
| TCP/TLS/HTTP/gRPC backend | Application/edge owner | Trace/request ID, TCP/TLS events, upstream logs |

**Không thể quan sát** một chặng do RBAC/provider không phải lý do để suy “không có lỗi ở đó”; ghi cụ thể lệnh/counter nào cần owner cung cấp. “COMPLETED/WRITTEN” của bài học chỉ báo tài liệu được ghi và readback theo quy trình, **không có nghĩa** hệ thống sản xuất được sửa hay tài liệu đã QA/publish.

## 55. Checklist hoàn thành và thông điệp cốt lõi

Một ca điều tra **site-to-site, đường riêng và Internet backup** đạt chất lượng khi:

1. **Xác nhận triệu chứng và phạm vi:** source/destination subnet, VRF, protocol, port, IP family, DNS name và time window.
2. **Phân loại active path và desired path:** private circuit, VPN over Internet hay direct Internet; xác nhận FIB/PBR thực, không dựa chỉ link/tunnel UP.
3. **Kiểm underlay đến public VPN peer:** ISP route, UDP500/4500/ESP mode, NAT-T/peer IP và firewall two-way.
4. **Tách IKE SA và CHILD SA:** identities/proposals, selectors, inbound/outbound SPIs, DPD/rekey, errors theo direction.
5. **Đo encryption/decryption đúng flow:** cùng SA/member/SPI/epoch và time; không gán aggregate counters cho một GET tùy tiện.
6. **Kiểm routing control và data plane:** BGP/BFD/static/track, received/advertised prefixes, preferred FIB, VRF, PBR và longest prefix.
7. **Kiểm return path ở site B:** source subnet A route, asymmetric design, stateful ACL/conntrack/NAT compatibility.
8. **Phân biệt provider circuit “UP” và thật sự forwarding:** CE/PE, cloud attachment, BFD/SLA và two-point captures.
9. **Dùng điểm đo hai đầu:** A inner→A WAN→B WAN→B inner→backend cùng return, có ghi capture drops/filter/clock.
10. **Tách NAT trong/ngoài tunnel:** underlay NAT-T, inner overlapping subnet translation và direct Internet SNAT.
11. **Kiểm MTU/PMTUD:** ESP overhead, TCP MSS, IPv4 Fragmentation Needed/IPv6 Packet Too Big, small-vs-large requests.
12. **Kiểm chất lượng đường:** interface errors/discards, TCP retransmits, RTT/jitter/loss, qdisc/crypto CPU/throughput với metric scopes đúng.
13. **Phân biệt DNS/TCP/TLS/HTTP:** split DNS/AAAA, actual peer, SYN/SYN-ACK, certificates/SNI, app/gRPC status và request ID.
14. **Đánh giá failover/failback timeline:** SLA/BFD, route withdrawals, rekey, HA member, session age, route flapping/hold-down.
15. **Đọc before/after có kiểm soát:** same gateway/VRF/SA/counter epoch, valid deltas; không coi giảm counter qua rekey/HA là loss.
16. **Giữ bảo mật và quyền:** không dump XFRM secrets, PSKs/private keys, full payload; không flush SAs/CT, disable firewall hoặc đổi BGP routes tùy tiện.
17. **Kết luận có thể kiểm chứng:** last-seen boundary, competing hypotheses, evidence thiếu, owner và kế hoạch change/rollback.
18. **Hậu kiểm được phê duyệt:** cả đi/về, private/backup paths, old/new sessions, multiple subnets/families, size-specific probes, app outcomes và security regression.

**Điểm cốt lõi:** **đường riêng UP không chứng minh end-to-end forwarding; IKE SA UP không chứng minh gói đã vào CHILD SA; BGP Established không chứng minh FIB chọn backup; và một HTTP 504 không nói nguyên nhân thuộc VPN.** Hãy bắt đầu từ **đúng source→destination flow**, xác định **đường thật và đường về**, ghép **FIB, selectors, SA encrypt/decrypt counters, capture hai site và log ứng dụng trong cùng timeline**, rồi khoanh ranh giới nhỏ nhất mà bằng chứng cho phép. Đó là cách chẩn đoán **NETWORK_TROUBLESHOOTING**: quan sát trước, kiểm chứng giả thuyết và chỉ thay cấu hình khi đã có phê duyệt và kế hoạch rollback.
