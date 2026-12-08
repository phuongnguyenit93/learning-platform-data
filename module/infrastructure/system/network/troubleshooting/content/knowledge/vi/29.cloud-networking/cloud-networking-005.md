# Khoanh vùng peering, transit gateway và mạng chồng lấn địa chỉ

Một ứng dụng trong mạng đám mây **VPC-A** (`10.10.0.0/16`) gọi API của **VPC-B** (`10.20.0.0/16`) qua kết nối peering. DNS trả đúng `10.20.4.25`, nhưng TCP/443 timeout. Nhóm vận hành nhìn trạng thái peering là `Active` và kết luận “đường mạng đã thông, chắc ứng dụng lỗi”. Khi kiểm tra đường đi mới phát hiện bảng định tuyến của subnet ứng dụng ở A có route tới B, còn subnet nơi API chạy trong B lại **không có tuyến trả về 10.10.0.0/16 qua peering**. SYN có thể đến B nhưng SYN-ACK không về nguồn; DNS và trạng thái peering đều không thay thế được bằng chứng hai chiều.

Một sự cố khác phát sinh sau sáp nhập hai đơn vị: **VPC-B và VPC-C cùng sử dụng `10.20.0.0/16`**. Dù có transit gateway/hub, một gói tới `10.20.4.25` không chứa thông tin “ý định đi VPC-B hay VPC-C”. Nếu cố gắng thêm hai routes bằng nhau vào cùng miền định tuyến, không thể đảm bảo phân biệt đích đúng mà không có phân tách không gian địa chỉ, bản dịch địa chỉ hoặc cơ chế kết nối khác được thiết kế rõ. Một số nhà cung cấp sẽ từ chối peering giữa CIDR chồng lấn; một số kiểu transit attachment có thể tồn tại nhưng không quảng bá route bị trùng. Cần đọc **quy tắc thực tế của dịch vụ đang dùng**, không tin rằng trung gian transit tự giải quyết trùng IP.

Bài thuộc chương **Mạng đám mây** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là rèn quy trình chẩn đoán từ xác định triệu chứng/phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP, dùng bảng định tuyến, flow logs, packet capture và phép thử có đối chứng để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán. Trọng tâm bài là **peering, transit gateway/hub và mạng chồng lấn địa chỉ**, với ví dụ khái niệm đa nhà cung cấp và những khác biệt cần xác minh tại môi trường thật.

> **An toàn & phạm vi:** Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` thuộc các dải tài liệu; private CIDR và tên tài nguyên trong bài là ví dụ, không phải tài nguyên của tổ chức. Peering, route tables, TGW associations/propagations, security groups, NSGs, firewall và DNS là cấu hình ảnh hưởng nhiều workload. Chỉ thực hiện các lệnh **đọc/kiểm tra có phạm vi được cấp quyền**, kể cả khi công cụ đọc có thể tốn phí hoặc quyền truy cập. Không tạo attachment, bật route propagation, xóa blackhole, mở firewall rộng, đổi CIDR, chỉnh NAT hay bật packet mirroring trên production để “thử” nếu không có owner, change plan, rollback và đánh giá bảo mật. Flow logs/capture có thể chứa IP khách hàng và danh tính hệ thống; giới hạn lưu trữ/chia sẻ.

---

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt direct **VPC/VNet peering**, transit hub/gateway, site-to-site VPN, private connectivity và application-level private endpoint.
2. Vẽ **hai chiều** đường đi của một flow gồm source/destination IP, port, subnet, VPC/VNet, attachments và return path.
3. Xác định route được chọn bằng **longest prefix match**, độ ưu tiên/static/propagated route và các quy tắc vendor-specific.
4. Đọc bảng định tuyến gắn với **subnet/route domain thực**, không chỉ thấy route trong một bảng bất kỳ.
5. Giải thích vì sao peering thường không tạo **transitive connectivity** và vì sao một hub mới có thể hỗ trợ transit khi được cấu hình đúng.
6. Với transit gateway, xác minh attachment, association, propagation, route table nhận traffic, next hop và route chiều về.
7. Phân biệt tình trạng `available/active` của connection với kết nối thực có thể dùng TCP/443.
8. Đánh giá sự khác biệt giữa network route, stateful firewall/security group, stateless ACL, appliance/NVA, DNS và ứng dụng.
9. Nhận diện **trùng CIDR**, dải con chồng lấn, địa chỉ local route chiếm ưu tiên và route bị suppress/unavailable.
10. Đưa ra các phương án tránh xung đột như **renumber**, NAT với prefix phiên dịch không trùng, PrivateLink/private endpoint hoặc application proxy, kèm rủi ro.
11. Dùng flow logs, route diagnostics và capture ở ranh giới phù hợp để xác định gói SYN/SYN-ACK biến mất ở đâu.
12. Tách DNS, TCP, TLS, HTTP và proxy khỏi kết luận “peering/TGW lỗi”.
13. Xây dựng ma trận đối chứng theo subnet, AZ/zone, account/project/subscription, destination prefix và thời điểm.
14. Lập biên bản có topology, route tables, CIDR, security policy, bằng chứng, giả thuyết và owner.

## 2. Ngôn ngữ chung: VPC, VNet, attachment, route domain

Các nhà cung cấp không đặt tên mọi đối tượng giống nhau:

| Khái niệm | AWS thường gọi | Azure thường gọi | Google Cloud thường gọi |
|---|---|---|---|
| Mạng riêng logic | VPC | VNet | VPC network |
| Mạng con | Subnet (theo AZ) | Subnet | Subnet (regional) |
| Peering trực tiếp | VPC Peering Connection | VNet Peering | VPC Network Peering |
| Trung tâm transit | Transit Gateway (TGW), Cloud WAN theo thiết kế | Virtual WAN hub, hub VNet/NVA, Virtual Network Gateway | Network Connectivity Center / router/appliance/hub theo design |
| Bảng định tuyến | VPC route tables; TGW route tables | Effective routes/UDR, system/BGP routes | VPC routes, dynamic routing, policy routes theo dịch vụ |
| Firewall mạng | Security Group, NACL, Network Firewall, appliance | NSG, Azure Firewall/NVA, policies | VPC firewall rules, hierarchical policies, appliance |
| Kết nối riêng dịch vụ | PrivateLink/VPC endpoint | Private Link/private endpoint | Private Service Connect |

Bảng nhằm **dịch thuật ngữ**, không khẳng định các dịch vụ này tương đương tính năng, đường điều khiển, truyền route hay xử lý overlapping CIDR. Ví dụ AWS TGW **route table association/propagation** là cơ chế cụ thể; một hub VNet Azure không tự có các bảng và hành vi giống hệt.

### 2.1. Ba điều khác nhau: connection, route, dataplane

- **Connection object:** peering/attachment/tunnel ở trạng thái `Active` hoặc `Available`.
- **Route/control plane:** nguồn subnet có route đi tới attachment, hub nhận và chọn đúng next hop, đích có return route; các routing domains phải nhìn thấy prefix phù hợp.
- **Dataplane/policy:** firewall, ACL, appliance, NAT, MTU và endpoints cho phép packet tới và trả lời.

Connection object khỏe là **điều kiện cần trong một topology**, không phải bằng chứng đủ rằng một flow qua được toàn bộ chuỗi.

## 3. Bắt đầu bằng một 5-tuple và thời gian

Kỹ sư cần mô tả **một lần lỗi có thể tái hiện**, ví dụ:

```text
Source instance/app: 10.10.3.14:52722 (VPC-A, subnet app-a)
Destination:         10.20.4.25:443   (VPC-B, subnet api-b)
Protocol:            TCP
When:                2026-12-08T10:23:10+07:00
Expected path:       A subnet -> peering pcx-ab -> B subnet
Observed:            TCP SYN retransmits; no SYN-ACK at source
DNS:                 api.internal.example -> 10.20.4.25
```

Nếu là HTTP request qua proxy/LB/NAT, có thể tồn tại **nhiều 5-tuples**. Phải xác định client thật đang kết nối **proxy IP** hay API backend IP; DNS hiện thời có thể khác IP tại thời điểm sự cố.

| Thuộc tính | Vì sao quan trọng |
|---|---|
| Source subnet/AZ/account | Chọn đúng route table, ACL và network boundary |
| Destination IP và CIDR | Quyết định longest prefix route và overlap |
| Protocol/port | Firewall TCP/443 khác UDP/443 và ICMP |
| Thời gian | Ghép route changes, attachment state, flow logs, connection |
| Original và translated source | NAT/firewall/backend có thể nhìn IP khác |
| DNS answer và actual remote IP | Không coi DNS hiện tại là đích của request cũ |
| Expected return path | Statefulness và asymmetric routing |
| App/SNI/HTTP Host | TCP PASS vẫn có thể fail TLS/HTTP |

**Tối thiểu:** một sơ đồ đường đi **chiều đi và chiều về** cùng IP/port thực, không chỉ tên VPC.

## 4. Direct peering: mô hình và giới hạn không truyền tiếp

Peering thường kết nối trực tiếp hai mạng logic theo điều kiện/ràng buộc của nhà cung cấp:

```text
VPC-A 10.10.0.0/16                   VPC-B 10.20.0.0/16
  app 10.10.3.14                        API 10.20.4.25
       |                                      ^
       v                                      |
  subnet route -> [peering A-B] -> subnet route
       ^                                      |
       |<---------- response/return ----------+
```

Trong nhiều triển khai public cloud, **peering không transitive**:

```text
VPC-A <--peering--> VPC-B <--peering--> VPC-C

Không mặc định tồn tại route A -> C qua B.
```

Nếu A muốn nói với C, phải có topology/feature cho phép (thường peering trực tiếp A–C nếu không overlap và trong giới hạn, hoặc trung tâm transit phù hợp). Không thêm một route “A→C qua peer B” rồi kỳ vọng B chuyển tiếp như router mặc định; các dịch vụ peering managed thường **không cho dùng mạng peer làm transit** theo cách đó.

### 4.1. Active peering không tự tạo đủ route

Một peering được chấp nhận có thể vẫn cần route ở **mỗi phía** và đúng route tables/subnets theo nhà cung cấp. Ngoài ra firewall/SG/NACL và DNS options có thể cấu hình riêng.

Trong AWS VPC peering, thường phải đặt route ở các VPC subnet route tables tương ứng hướng tới peering connection và đảm bảo không có overlapping CIDR bị cấm. Với Azure VNet peering, effective system routes tới peered VNet có thể được cung cấp tự động nhưng user-defined routes, forwarded traffic/gateway settings có thể ảnh hưởng; **không áp dụng lệnh “thêm peering route” kiểu AWS cho Azure**. Với GCP VPC Network Peering, phải xét subnet routes được trao đổi, custom-route import/export và thứ tự route; **không giả định mọi custom/BGP route được truyền qua peer**.

### 4.2. Peering và traffic forwarding qua appliance

Khi có NVA/firewall ở hub VNet, tùy cloud có thể phải bật tính năng **allow forwarded traffic**, user-defined routes và appliance routing/return path để traffic đi hub. Một route tới peering không đủ khi network policy hoặc dịch vụ peering không cho transit. Hãy xác minh provider-specific supported path trước khi thiết kế/đổ lỗi.

## 5. Transit gateway/hub: thêm một route decision ở giữa

Ví dụ AWS TGW ở mức khái niệm:

```text
VPC-A 10.10.0.0/16
   |
   | VPC subnet route -> TGW attachment att-A
   v
+-------------------------------------------+
| Transit Gateway                            |
| Ingress att-A associated with RT-APP      |
| RT-APP routes 10.20.0.0/16 -> att-B        |
+-------------------------------------------+
   |
   | att-B -> VPC-B
   v
VPC-B 10.20.0.0/16 -> API 10.20.4.25
```

Khác peering trực tiếp, một transit hub có thể là điểm trung tâm kết nối nhiều spokes, **nhưng không tự cấp full-mesh reachability**. Cần kiểm tra subnet routes, attachment, route table association, route propagation/static routes, firewall và chiều trả về.

### 5.1. Hai loại route tables cần phân biệt trong AWS TGW

1. **VPC subnet route table:** một instance/ENI ở subnet A chọn next hop TGW attachment khi đích thuộc prefix B.
2. **Transit Gateway route table:** packet vào TGW qua **attachment A** sẽ tra cứu trong bảng TGW **được association với att-A** để chọn attachment B hoặc blackhole.

Sau đó bên VPC-B vẫn có local VPC delivery tới API. Khi API trả về `10.10.3.14`, VPC-B subnet route table cũng cần đích hướng TGW; packet vào TGW bằng att-B sẽ tra bảng **associated với att-B** để chọn att-A. Đây là **hai quyết định TGW có thể ở hai bảng khác nhau**.

### 5.2. Association khác propagation

- **Association:** attachment gửi traffic **vào một TGW route table** dùng để tra đường tới đích (theo semantics TGW).
- **Propagation:** route/prefix của một attachment được **công bố vào một hoặc nhiều TGW route tables**, tùy attachment type và configuration.
- **Static route:** operator định nghĩa prefix và attachment target/blackhole theo policy.
- **Blackhole route:** biểu thị cố ý drop/không chuyển tiếp prefix trong TGW route table thích hợp.
- **Default route:** một prefix rộng (ví dụ `0.0.0.0/0`) có thể đưa traffic tới firewall/appliance, nhưng có nguy cơ bypass/loop nếu thiết kế sai.

**Không được suy:** “B đã bật propagation vào RT-B nên A nhìn thấy B.” Phải kiểm tra **RT được att-A association**, nơi packet vào thực tra cứu.

### 5.3. Transit Gateway không thay chính sách bảo mật

Ngay cả khi TGW route tables đưa SYN đến VPC-B, subnet/ENI SG, NACL, cloud firewall, appliance hoặc host OS có thể drop; TGW transit không tự mở TCP/443 hay làm dịch vụ listen.

## 6. Chiều đi và chiều về: hai đồ thị không đối xứng mặc định

Với AWS TGW ví dụ:

```text
Forward:
A app subnet route (10.20.0.0/16 -> TGW)
    -> att-A ingress
    -> associated TGW RT-A (10.20.0.0/16 -> att-B)
    -> VPC-B local delivery
    -> API 10.20.4.25:443

Return:
API 10.20.4.25:443
    -> B API subnet route (10.10.0.0/16 -> TGW)
    -> att-B ingress
    -> associated TGW RT-B (10.10.0.0/16 -> att-A)
    -> VPC-A local delivery
    -> app 10.10.3.14:52722
```

Thấy route **forward** chỉ đáp ứng một nửa bài toán. Một số firewall stateful yêu cầu packet hai chiều đi qua cùng state-tracking point; nếu return path đi appliance khác, có thể bị xem như một connection không hợp lệ.

### 6.1. Vì sao chỉ ping không đủ?

- ICMP có thể bị chặn theo policy, ngay cả khi TCP/443 được phép.
- Ping tới TGW attachment hoặc cloud gateway không nhất thiết được hỗ trợ như ping tới một host.
- Một host có thể trả ICMP nhưng TCP listener không tồn tại.
- TCP success tới IP không chứng minh TLS SNI/cert hoặc HTTP Host đúng.

Cần đo **protocol và port mà ứng dụng dùng**, đồng thời dùng route/flow logs để tránh “ping fail = peering fail”.

## 7. Longest-prefix-match và nơi route trùng gây bất ngờ

Một bảng routing có:

```text
10.20.0.0/16    -> transit-gateway
10.20.4.0/24    -> firewall-appliance
0.0.0.0/0       -> internet-egress
```

Đích `10.20.4.25` thuộc cả ba prefixes; trong logic longest prefix match điển hình, `10.20.4.0/24` (cụ thể nhất) thắng nếu không có policy-based routing/exception của cloud. Vì vậy thấy `10.20.0.0/16 -> TGW` chưa chứng minh gói sẽ đi TGW: một prefix cụ thể hơn, local route hoặc policy có thể điều hướng khác.

Những yếu tố cần ghi:

1. Destination IP thật và prefix match dài nhất.
2. Bảng/route domain **có hiệu lực** tại source interface/subnet.
3. Static/propagated/system/local route và precedence tương ứng provider.
4. Có route state blackhole/disabled/unavailable không?
5. Có appliance insertion/policy routes khác IP destination routing không?
6. Route đã được propagate/accepted hay chỉ được *quảng cáo* ở tầng control plane?
7. Return path cũng dùng longest-prefix/route policy độc lập.

**Không khẳng định một quy tắc tiebreak như “static luôn thắng propagated” trên mọi cloud.** Dịch vụ, version và loại route có thứ tự ưu tiên riêng; phải xem effective routes và tài liệu/config của provider.

## 8. Mạng chồng lấn CIDR: đích IP không mang nhãn VPC

Ví dụ:

```text
VPC-A: 10.10.0.0/16
VPC-B: 10.20.0.0/16  -> backend B 10.20.4.25
VPC-C: 10.20.0.0/16  -> backend C 10.20.4.25
```

Tại A, một packet `dst=10.20.4.25` **không thể tự nói** “tới B” hay “tới C”. Nếu một route domain nhận cùng prefix từ hai attachments, sẽ cần policy phân vùng/translation/route selection rõ ràng; một bảng thông thường không cung cấp kết nối **đồng thời, không mơ hồ** tới cả hai đích trùng IP.

### 8.1. Các loại overlap cần phân biệt

| Loại | Ví dụ | Nguy cơ |
|---|---|---|
| Trùng hoàn toàn | B `10.20.0.0/16`, C `10.20.0.0/16` | Không phân biệt mọi địa chỉ |
| Một subnet nằm trong mạng kia | B `10.20.0.0/16`, C `10.20.4.0/24` | Route /24 có thể hút traffic khỏi B |
| Chồng một phần | B `10.20.0.0/17`, C `10.20.64.0/18` | Traffic tới vùng giao nhau không rõ đích |
| Source và destination trùng | Client A `10.20.4.14`, server B `10.20.4.25` | Local route/ARP/neighbor có thể chiếm trước |
| On-prem vs cloud overlap | Data center `10.0.0.0/8`, cloud `10.20.0.0/16` | Aggregated BGP route, local prefixes, split DNS |
| IPv6 overlap | Hai mạng dùng cùng ULA/prefix | Cùng vấn đề trong miền định tuyến v6 |

**Một cặp CIDR chưa giao nhau** không đảm bảo không có overlap ở mạng trung gian/on-prem hoặc các dải secondary CIDRs của VPC. Tính toàn bộ IPv4/IPv6 routes được liên kết, bao gồm peered/transit/VPN prefixes, các địa chỉ dành cho NAT, firewall và DNS forwarders.

### 8.2. Overlap có thể bị từ chối ngay lúc tạo peering

Ví dụ AWS VPC Peering và các dịch vụ peering managed khác thường **không cho thiết lập trực tiếp peering giữa VPC/VNet có address ranges chồng lấn** theo điều kiện của provider. Khi đó lỗi có thể xuất hiện tại **control plane** (creation/acceptance failed), chưa từng có packet đi qua peering.

Không viết một playbook “tạo peering rồi thêm route để vượt overlap” nếu dịch vụ chặn ở API. Cần xác minh ràng buộc của provider, dải CIDR hiện hành và kế hoạch liên kết.

### 8.3. TGW attachment có thể tồn tại nhưng route bị suppress

Trong một số triển khai AWS Transit Gateway, nếu VPC CIDR trùng với một VPC đã attach, route của CIDR trùng có thể **không được propagate** vào TGW route table như operator mong đợi. Vì vậy:

```text
Attachment att-C state: available
Propagation checkbox: enabled
TGW route table RT-A: no usable route to C 10.20.0.0/16
```

Đây là hai trạng thái khác nhau. Attachment available không chứng minh route C có trong bảng hay traffic phân biệt được B/C. Khi điều tra phải **đọc actual TGW route entries** và nguồn/route target, không tin chỉ nhãn `propagation enabled`.

### 8.4. Local CIDR route có thể khiến SYN không rời mạng

Nếu source và remote dùng cùng địa chỉ/subnet overlap, hệ điều hành/cloud VPC router có thể coi destination là **local** và cố tìm neighbor hoặc phân phối trong cùng VPC, thay vì đi tới peering/TGW. Thêm một broad route tới remote có thể không vượt được local route/priority hoặc bị provider từ chối. Chẩn đoán bằng route lookup và source/destination subnet thực trước khi kiểm tra firewall phía xa.

## 9. Security là một lớp riêng, không được trộn với route

Một gói có thể đi đúng đường mà vẫn bị từ chối:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Security group / instance firewall | Source/destination/protocol/port có được cho phép? | API TCP/443 chỉ cho từ `10.10.0.0/16` |
| NACL / stateless ACL | Cho phép cả request và return ephemeral ports? | Return TCP về port 52722 bị chặn |
| Cloud firewall/NVA | Rule/state theo zone/interface/identity có match? | Deny subnet A trên transit |
| Host OS firewall | Host thực nhận SYN hay không? | `nftables` DROP ở máy API |
| DNS policy | A/AAAA có đúng endpoint reachable? | Split DNS trả IP private khác |
| Application/TLS | Host/SNI/cert/authz phù hợp? | TLS cert mismatch sau route change |

**Stateful security group** thường theo dõi connections trong phạm vi dịch vụ hỗ trợ, nhưng không nên suy mọi firewall/ACL ở mọi cloud đều stateful. **Stateless NACL** yêu cầu kiểm tra cả hai hướng, gồm ephemeral destination port ở chiều về. Firewall appliance ở hub có thể drop do asymmetric routing ngay cả khi cloud SG cho phép.

## 10. DNS private names không tự đi qua peering/transit

Giả sử `api.internal.example` trả `10.20.4.25` ở VPC-B nhưng client trong A không resolve tên:

- Peering/TGW **không tự trao đổi mọi private DNS zones** giữa networks.
- AWS VPC peering có các DNS resolution options cho những trường hợp cụ thể, nhưng không thay thế một thiết kế cross-VPC private hosted zone/Resolver endpoints/rules khi cần.
- AWS TGW chuyển traffic IP, không tự bảo đảm cross-VPC private DNS resolution.
- Azure Private DNS zones có liên kết VNet, DNS Private Resolver/forwarding và các yếu tố riêng.
- GCP Cloud DNS private zones/peering zones/forwarding policies khác VPC Network Peering.
- On-prem DNS conditional forwarding có thể tạo đường DNS khác đường TCP tới backend.

**Quy trình:** ghi đúng server DNS client hỏi, câu trả lời A/AAAA, TTL và IP socket thật. Nếu query NXDOMAIN, chưa có SYN tới backend để chứng minh peering drop. Nếu DNS PASS, vẫn cần kiểm tra routing/firewall/service.

### 10.1. Split-horizon làm một hostname trỏ nhiều miền

Một tên `api.internal.example` có thể trả:

```text
From VPC-A DNS view: 10.20.4.25
From on-prem DNS:    172.16.7.50
From public DNS:     NXDOMAIN
```

Chênh lệch có thể là **thiết kế có chủ đích**. Đừng đổi resolver client sang public DNS chỉ vì nó trả nhanh; cần biết route, identity và vùng private DNS theo policy.

## 11. Rủi ro của appliance/NVA trong hub-and-spoke

Một hub có thể buộc traffic qua firewall/appliance:

```text
Spoke-A -> route to hub firewall -> route to Spoke-B
Spoke-B -> route return via hub firewall -> Spoke-A
```

Nếu request đi appliance-1 nhưng reply về qua appliance-2 mà không chia sẻ state, một stateful firewall có thể drop reply không khớp session.

Cần kiểm tra:

- Route tables gắn đúng subnet nguồn, firewall interfaces và destination.
- Hub/tunnel/attachment hỗ trợ appliance mode, AZ affinity/symmetry theo provider.
- Source/destination NAT có xảy ra ở firewall không?
- BGP learned route, UDR/static routes và prefix precedence.
- Flow logs/drop reason của firewall và packet capture cả hai sides.
- Return path qua cùng stateful device/zone có được thiết kế không?
- Appliance có health/CPU/conntrack/port exhaustion không?

**Không bật hoặc tắt appliance mode chỉ dựa trên một SYN timeout.** Tùy TGW/NVA/HA architecture, thay đổi có thể điều hướng toàn bộ traffic và gây gián đoạn diện rộng.

## 12. Lớp TCP, TLS, HTTP sau route thành công

Một kết nối TCP/443 qua peering/TGW có thể tới backend nhưng TLS/HTTP thất bại:

```text
DNS A correct -> route A/TGW/B correct -> TCP 3-way handshake
                                        |
                                        +-- TLS SNI/certificate mismatch
                                        +-- mTLS client cert/trust failure
                                        +-- Proxy/WAF returns HTTP 403
                                        +-- App listener returns HTTP 503
```

Không gọi HTTP 403 là “peering không thông” khi request đã tới một application gateway và được trả status. Ngược lại, app logs không thấy request có thể do packet drop trước app hoặc proxy không forward; cần ghép flow logs/proxy logs.

Nếu kiểm thử HTTPS tới một IP backend cụ thể bằng `curl --resolve`, URL vẫn phải giữ hostname/SNI và TLS verification; qua forward proxy, proxy có thể resolve origin riêng. Không dùng `--insecure` để “chứng minh network tốt”, và không bypass gateway/allowlist khi không có quyền.

## 13. Tiêu chí đầu ra của một vòng khoanh vùng

Mỗi vòng chẩn đoán phải trả lời ba câu hỏi:

1. **Gói tới ranh giới nào?** Client subnet → peering/TGW attachment → TGW route table → destination subnet → host/firewall → app.
2. **Ranh giới kế tiếp có gì để chuyển tiếp?** Route thực/propagation, peering state, prefix không overlap, security policy và return path.
3. **Dữ liệu nào bác bỏ giả thuyết hiện tại?** Packet capture, accepted/rejected flow log, route analyzer hoặc SYN/SYN-ACK timeline ở hai phía.

Nếu chưa biết route table **có hiệu lực** ở subnet hay TGW associated với attachment nào, đừng đề xuất thay security group hoặc mở firewall. Nếu TCP/443 đã kết nối và TLS không tin cậy certificate, đừng thêm TGW route cho cùng prefix để chữa lỗi identity.

## 14. Đọc “effective route” thay vì chỉ đọc route dự kiến

Trong một hệ thống nhiều subnet, một VPC có thể có nhiều route tables. Một subnet có thể được association rõ ràng hoặc sử dụng main/default route table theo semantics của provider.

Điều cần ghi **ở cả đầu A và đầu B**:

- Instance/ENI nguồn và đích thực ở subnet nào?
- Route table nào đang gắn với subnet đó, kể cả implicit/main association?
- Địa chỉ đích 10.20.4.25 match prefix nào **cụ thể nhất**?
- Target/next hop là peering connection, TGW, firewall/NVA, VPN gateway, private endpoint, local hay blackhole?
- Route hiện active hay stale/missing/blackhole?
- Có một subnet khác trong cùng VPC dùng **route table khác** nên test khác kết quả không?
- Đường về từ subnet **của backend** hướng tới source IP gốc hay source IP đã NAT?
- Có khác biệt IPv4/IPv6 hoặc route policy theo source/protocol không?

### 14.1. Main route table dễ bị bỏ sót

Ví dụ operator đọc một custom route table RT-A-public có `10.20.0.0/16 → TGW`, nhưng instance nguồn thực nằm ở subnet được gắn **RT-A-private** không có route. Không được ghi “VPC-A đã có route” chỉ vì một bảng bất kỳ có.

Trên AWS, phải xem associations của VPC route tables, kể cả **main route table** dùng cho subnet không có explicit association. Trên Azure, nên kiểm tra **effective routes của NIC** để thấy UDR/system/BGP route hợp lệ thay vì chỉ nhìn route table resource. Trên GCP, xem route selection trong đúng VPC/network và cấu hình applicable của instance/subnet; đừng chuyển ngữ route table AWS sang GCP.

### 14.2. Route ở nguồn khác route ở đích

Một bảng định tuyến trong TGW có thể đưa packet tới att-B nhưng VPC-B subnet của backend không có route trả về source `10.10.3.14`. Tính hai hướng trên sơ đồ, **không** suy return từ forward.

## 15. AWS VPC peering: cách đọc các ranh giới

Với ví dụ VPC-A ↔ VPC-B, một bộ đọc chỉ quan sát thông dụng (tên IDs là placeholders, thay bằng ID được owner cấp):

```bash
# Connection trạng thái, hai VPC, CIDRs và options
aws ec2 describe-vpc-peering-connections \
  --vpc-peering-connection-ids pcx-EXAMPLE

# Danh sách route tables trong VPC-A; cần đọc associations/main
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-A

# Lặp với VPC-B (có thể ở account/region khác theo quyền)
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-B

# Toàn bộ address blocks kể cả secondary CIDR của VPC
aws ec2 describe-vpcs --vpc-ids vpc-EXAMPLE-A vpc-EXAMPLE-B
```

Lệnh ví dụ mô tả API read-only; ID `vpc-EXAMPLE-A` là ký hiệu minh họa, không phải ID hợp lệ để chạy nguyên văn. Cần chọn đúng profile/region/account, lưu scope và thời gian, tránh xuất các định danh bí mật vào báo cáo công khai.

Trình tự đánh giá:

1. Peering connection có thực, requester/accepter VPC IDs, owner account/region đúng không?
2. Peering state là active/available hay pending/rejected/deleted?
3. CIDRs của hai phía có giao nhau không, kể cả secondary blocks?
4. Source subnet nằm trong route table nào? Prefix B có next hop đúng `pcx-...` không?
5. B destination subnet có return route về A qua đúng `pcx-...` không?
6. Security groups/NACLs ở hai nơi và host OS có cho TCP/443 cùng ephemeral return không?
7. Có DNS private resolution option, Route 53 Resolver routing hoặc private hosted zone liên quan không?
8. Flow logs cho source/destination ENIs có hit/REJECT/ACCEPT đúng request time không?

### 15.1. Trạng thái active không chứng minh route sử dụng được

Peering active là trạng thái của connection object. Không có route, route sai pcx, subnet khác route table, hoặc SG deny vẫn có thể khiến TCP timeout.

### 15.2. Route đến 10.20.0.0/16 nhưng backend 10.20.4.25 ở CIDR nào?

Một VPC có thể có nhiều CIDR blocks và backend có secondary IP/subnet khác. Xác định primary/secondary VPC CIDRs, subnet và ENI private IP cụ thể; không dùng một route tổng cũ nếu backend đã move tới dải không được peering/route cho phép.

### 15.3. Không bắc cầu peering qua VPC-B

A↔B và B↔C không cho phép tự nhiên A→C bằng cách dùng B làm transit router managed peering. Nếu yêu cầu A→C là có thật, owner chọn topology hỗ trợ như direct A↔C (khi không overlap và trong giới hạn) hoặc transit hub phù hợp. Tránh chỉnh route A tới C thông qua peering B khi dịch vụ không hỗ trợ forwarding đó.

## 16. AWS Transit Gateway: xác minh attachment và route tables

Khi có TGW, câu “B có attached vào TGW” chưa đủ. Cần đọc **attachment type, state, association, propagation và selected TGW route**.

Lệnh AWS CLI đọc-only minh họa:

```bash
# Tổng quan transit gateways, nếu có quyền
aws ec2 describe-transit-gateways

# Route tables của TGW
aws ec2 describe-transit-gateway-route-tables \
  --filters Name=transit-gateway-id,Values=tgw-EXAMPLE

# VPC attachments tới TGW
aws ec2 describe-transit-gateway-vpc-attachments \
  --filters Name=transit-gateway-id,Values=tgw-EXAMPLE

# Associations của một bảng TGW
aws ec2 get-transit-gateway-route-table-associations \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A

# Propagations vào một bảng TGW
aws ec2 get-transit-gateway-route-table-propagations \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A
```

Lệnh/flags có thể thay theo bản AWS CLI và IAM permissions; đọc đúng account/region của TGW. ARN/attachment cross-account có thể yêu cầu thao tác thông qua account chủ sở hữu để thấy đầy đủ. Lỗi `AccessDenied` là giới hạn quyền đọc, không đồng nghĩa attachment không tồn tại.

### 16.1. Đọc lookup theo attachment ingress, không theo tên bảng “đích”

Giả sử:

```text
TGW attachments:
  att-A: VPC-A
  att-B: VPC-B
TGW RT associations:
  att-A -> RT-APP
  att-B -> RT-SHARED
Propagations:
  att-B CIDRs propagated into RT-APP
  att-A CIDRs propagated into RT-SHARED
```

Forward A→B: packet tới từ att-A, tra **RT-APP** để tìm destination CIDR B. Return B→A: packet tới từ att-B, tra **RT-SHARED** để tìm prefix A.

Nếu một operator chỉ nhìn RT-SHARED để phân tích forward A→B, có thể bỏ sót route thiếu trong RT-APP.

### 16.2. Search một prefix trong TGW route table

Khi có quyền và công cụ phù hợp:

```bash
# Exact-match search trong RT gắn với attachment ingress
aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A \
  --filters Name=route-search.exact-match,Values=10.20.0.0/16
```

Exact match cho `10.20.0.0/16` chỉ kiểm tra **prefix đó**. Nếu có `10.20.4.0/24` (cụ thể hơn) hoặc một `0.0.0.0/0` fallback, câu hỏi “route nào thật sự được chọn cho IP `10.20.4.25`?” cần xem toàn bộ prefixes áp dụng, status/priority và effective selection rules. Không lấy một query exact-match thành toàn bộ route lookup.

### 16.3. Static, propagated, blackhole và attachment state

Đọc trong route entry:

- `DestinationCidrBlock`: prefix.
- `TransitGatewayAttachments`: target attachments liên quan.
- `Type`: static hay propagated theo API.
- `State`: active hoặc blackhole/không sử dụng được.
- Route propagation có hoạt động không, không chỉ có toggle.
- Attachment target có available không, đã bị xóa/recreate không?
- VPC attachment có các subnets/AZ đáp ứng path mong đợi không?

Trong các tình huống CIDR overlap, AWS TGW có thể **không propagate** CIDR trùng dù attachment tồn tại. Nếu route tới B trỏ nhầm C hoặc bị blackhole, cần ghi bằng chứng cụ thể; không cố “force propagate” theo phỏng đoán.

### 16.4. TGW attachment subnets và AZ có ý nghĩa

AWS TGW VPC attachment gắn với các subnet ở các AZ được chọn. Khi một workload ở AZ chưa được phục vụ theo attachment design, có thể xảy ra vấn đề kết nối liên quan AZ/subnet routing. Không mặc định attachment available nghĩa mọi subnet/AZ trong VPC có đầy đủ path như nhau. So node/instance AZ, attachment subnets và đường giữa AZ theo dịch vụ/config hiện hành.

### 16.5. TGW peering không tự đồng bộ route tables toàn cục

Trong các thiết kế TGW peering giữa TGWs, phải xác minh các static routes/route propagation semantics của từng attachment type và region. Không suy TGW-B sẽ biết mọi prefix mới ở TGW-A chỉ vì peering ở trạng thái available. Các TGW route tables và VPC subnet tables **cả hai phía** vẫn cần được kiểm tra cho forward/return.

## 17. Lấy bảng route hiệu lực của một instance AWS

Một lỗi rất hay gặp: route có trong TGW nhưng VPC subnet table không gửi traffic vào TGW.

Quy trình:

```text
Source instance ENI 10.10.3.14
  -> VPC subnet subnet-a1
  -> effective VPC route table rt-APP-A
  -> route for 10.20.4.25
  -> TGW attachment att-A
  -> ingress TGW associated RT-APP
  -> att-B
```

Lệnh đọc thông tin instance/subnets/ENI tương ứng (IDs chỉ placeholders):

```bash
aws ec2 describe-instances --instance-ids i-EXAMPLE
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-A
```

Nếu subnet không có explicit association, xác định main table của VPC từ API output; không gán nhầm custom route table chỉ vì tên nó có “app”. Với nhiều ENIs/secondary IPs, source IP của socket/app có thể đi qua interface/route path khác dự kiến. Ghi đúng source ENI, attachment và subnet.

## 18. Azure VNet peering: effective routes và forwarded traffic

Trong Azure, VNet peering thường cung cấp connectivity trực tiếp giữa các VNets không overlap theo điều kiện, còn hệ thống routes có thể được phản ánh qua **system routes/effective NIC routes**. Những nội dung cần đối chiếu:

- Peering object A→B và B→A, trạng thái kết nối và VNet IDs.
- Address spaces trong hai VNets; có overlaps không?
- VNet peering settings như `allowVirtualNetworkAccess`, `allowForwardedTraffic` và gateway transit/remote gateway nếu được thiết kế.
- Effective routes trên **NIC nguồn và NIC đích**, gồm system/UDR/BGP routes.
- NSGs ở NIC/subnet, Azure Firewall/NVA hoặc hub route policy.
- DNS Private Resolver/private DNS zones và cross-VNet resolution.
- Return path, đặc biệt khi dùng hub/spoke/NVA/Virtual WAN.

Lệnh Azure CLI đọc-only minh họa:

```bash
# VNet và address spaces
az network vnet show \
  --resource-group rg-example-a \
  --name vnet-a

# Peerings của VNet A
az network vnet peering list \
  --resource-group rg-example-a \
  --vnet-name vnet-a

# Effective route table của NIC nơi máy nguồn đang gắn
az network nic show-effective-route-table \
  --resource-group rg-example-a \
  --name nic-app-a

# Effective NSG rules cho NIC, nếu API/quyền hỗ trợ
az network nic list-effective-nsg \
  --resource-group rg-example-a \
  --name nic-app-a
```

Các tên tài nguyên là ví dụ, output effective routes/NSG cần đúng subscription/tenant/RBAC; VM/NIC có thể chưa ở trạng thái mà API diagnostics hỗ trợ. Với Azure Virtual WAN, route propagation/association tại hub có **mô hình riêng** so với AWS TGW. Đừng dùng thuật ngữ att-A/TGW RT-A như một cấu hình Azure bắt buộc.

### 18.1. UDR có thể đổi đường peering mặc định

Một peered VNet có system route tới remote prefixes, nhưng UDR cụ thể hơn hoặc route tới NVA có thể làm traffic đi firewall. Khi cloud analyzer cho thấy next hop NVA, không khẳng định “peering không có route”; route đang được override theo chính sách.

### 18.2. Allow forwarded traffic không có nghĩa hub tự transitive

Các flags hỗ trợ forwarded traffic/gateway transit trong Azure cần kết hợp routing và appliances được phép. Bật một toggle không tự tạo route hai chiều, không bảo đảm firewall cho phép và không biến mọi peered VNets thành full mesh. Khi điều tra, xem effective routes/next hop ở nguồn và đích trước khi thay flags.

## 19. GCP VPC Network Peering: subnet và custom routes

Với Google Cloud VPC Network Peering, cần đọc:

- Peering state và hai VPC networks (kể cả project IDs).
- Mỗi network subnet ranges và secondary ranges có overlap không?
- Exchange subnet routes được service hỗ trợ, import/export **custom routes** theo settings.
- Dynamic routes từ Cloud Router/VPN/Interconnect có được import/export theo config không?
- Firewall rules/policies và effective route selection của VM.
- VPC Peering **không transitive**, kể cả nếu A↔B và B↔C.
- Cloud DNS private zones/peering zones/forwarding khác với VPC Network Peering ở dataplane.

Lệnh gcloud đọc-only minh họa:

```bash
# VPC network và peerings
gcloud compute networks describe net-a \
  --project=project-a-example

gcloud compute networks peerings list \
  --network=net-a \
  --project=project-a-example

# Route inventory của dự án; cần lọc network liên quan khi đánh giá
gcloud compute routes list \
  --project=project-a-example

# Firewall inventory để tra đúng priority/direction/target
gcloud compute firewall-rules list \
  --project=project-a-example
```

Các lệnh trên cần đúng project/permissions; có thể hiển thị rất nhiều metadata. Với Cloud Router/BGP hoặc Network Connectivity Center, phải xem config/route exchange theo loại hub/spoke thật, không mặc định VPC Peering chuyển tiếp route từ peering thứ ba.

### 19.1. Imported route không mặc nhiên là route thắng

Một subnet route, static route hoặc custom imported route có thể cạnh tranh theo đặc tính/priority/precedence của Google Cloud. Xem **effective routes** cho source VM/IP, route priority và next hop; không đánh giá chỉ qua importCustomRoutes=true hay một dòng trong route inventory.

## 20. Cloud route analyzers: hữu ích nhưng có vùng mù

Các công cụ phân tích đường đi như **AWS VPC Reachability Analyzer**, **Azure Network Watcher next hop/IP flow verification/Connection troubleshoot**, **Google Cloud Connectivity Tests** có thể giúp:

- Mô hình hóa một đường từ source ENI/VM tới destination IP/resource.
- Xác định missing route, blackhole, ACL/SG restrictions ở những loại tài nguyên được hỗ trợ.
- Phát hiện next hop/route domain không như thiết kế.
- So path A→B và B→A khi khả năng công cụ hỗ trợ.

Tuy nhiên:

- Một số phân tích là **static configuration reasoning**, không thay thế packet capture/timestamp của một incident.
- Công cụ có thể không mô hình đầy đủ host OS firewall, application listening state, encrypted tunnel, third-party NVA, service mesh, proprietary CNI, NAT/proxy hay cross-account permissions.
- Tạo một diagnostic test resource có thể **ghi resource/tốn phí** dù “chỉ để kiểm tra”; chỉ thực hiện theo quyền/approval, sử dụng test đã tồn tại khi có thể.
- Kết quả “reachable” không bảo đảm TLS/HTTP successful hoặc return path stateful đối xứng.
- Kết quả “unreachable” phụ thuộc source/destination đầu vào; nếu chọn sai ENI/region/IP, kết luận không áp cho request thật.

**Kỹ thuật đúng:** dùng analyzer để chọn giả thuyết và ranh giới, đối chiếu flow logs/packet/logs tại cùng request time trước khi kết luận.

## 21. Flow logs: ACCEPT/REJECT không phải câu trả lời cuối

Cloud flow logs có thể cho biết 5-tuple, action, interface/resource, bytes/packets, timestamps và một số trạng thái tùy provider:

```text
TIME         SRC          SPORT   DST          DPORT PROTO ACTION
10:23:10     10.10.3.14   52722   10.20.4.25   443   TCP   ACCEPT
10:23:10     10.20.4.25   443     10.10.3.14   52722  TCP   REJECT
```

Đây chỉ là **minh họa về cách đọc**, không phải format chuẩn mọi cloud.

Hạn chế quan trọng:

- Flow logs có thể được **lấy mẫu/aggregate**, đến trễ hoặc không thu đầy đủ mỗi TCP SYN.
- `ACCEPT` ở một lớp chỉ cho biết lớp đó không drop theo semantics của log, **không chứng minh backend đã nhận request**, và có thể còn firewall khác phía sau.
- `REJECT` cần xác định **tại tài nguyên/hook nào**, có thể do ACL/SG/rule cụ thể mà log không đủ thông tin để quy ngay.
- NAT/proxy thay IP/port giữa hai ranh giới; phải ghép original/translated tuple.
- Timestamp/logging window và flow direction phải khớp; `no record` không mặc nhiên = `no traffic`.
- Không phải mọi dịch vụ chuyển tiếp/attachment được provider hỗ trợ flow logs như nhau; xem capability của resource thực.

### 21.1. Chọn đúng nơi đọc flow logs

Cần biết logger gắn ở:

1. Source instance ENI/VPC subnet.
2. Destination instance ENI/VPC subnet.
3. TGW/hub attachment hoặc transit resource nếu có log tương ứng.
4. Cloud firewall/NVA.
5. Load balancer/private endpoint/proxy.
6. Host application TCP/log.

Nếu source ENI log ACCEPT nhưng B ENI không thấy flow, có thể mất ở peering/TGW/route/firewall trung gian, **hoặc logger B không thu/khác translated destination**. Cần thêm một điểm đối chứng mới thu hẹp được.

## 22. Packet capture: SYN, SYN-ACK và IP sau NAT

Khi có quyền trên VM/Linux instances và được phép thu gói:

```bash
# Trên client/VM nguồn A; interface và IP cần xác nhận thực
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'host 10.20.4.25 and tcp port 443'

# Trên server/VM đích B; nguồn có thể đổi vì NAT
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'tcp port 443 and host 10.10.3.14'
```

Đây là bounded capture ví dụ; nếu path có NAT/proxy hoặc interface khác `eth0` thì **BPF phải dựa trên IP/port tại đúng điểm đo**, không mặc định nguồn vẫn 10.10.3.14.

Phân tích:

| Bên A | Bên B | Cách khoanh vùng |
|---|---|---|
| A không gửi SYN | B không thấy | App/DNS/route local/proxy trước cloud path |
| A gửi SYN | B không thấy SYN | Route/peering/TGW/firewall hoặc capture filter/point |
| A gửi SYN | B thấy SYN, không SYN-ACK | Host listener/host firewall/instance policy |
| A gửi SYN | B thấy SYN và SYN-ACK rời | Return route/SG/NACL/appliance hoặc capture tại A |
| A nhận SYN-ACK | TCP established | Tiếp TLS/HTTP/authz; không kết luận network hoàn chỉnh mọi layer |
| B phát RST | A nhận RST | Port closed/reject/proxy; xem nguồn RST |
| TCP handshake PASS, data lớn stall | Hai phía có retransmit/PTB | MTU/MSS/PMTUD/tunnel/inspection |

### 22.1. Packet không thấy ở B chưa đủ kết luận TGW drop

Đảm bảo:

- B là endpoint thật do load balancer chọn.
- Capture đã chạy trước request, đúng interface và namespace.
- Rule filter khớp **source sau NAT** và destination IP thực.
- Không có packet drops/TSO/GRO gây hiểu nhầm.
- Route không đi qua appliance khác hoặc local endpoint ở AZ khác.
- Trên cloud, packet mirroring/capture support phụ thuộc VM/vNIC và service.

Không chạy packet mirror rộng trên subnet chứa dữ liệu nhạy cảm khi không có security approval.

## 23. Phép thử kết nối phải giữ đúng protocol/hostname

Để cô lập DNS với TCP:

```bash
# Chỉ ví dụ: kiểm tra TCP trên client được phép
nc -vz -w 5 10.20.4.25 443

# HTTP/TLS đúng hostname; timeout giới hạn
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

Nếu muốn thử một destination IP cụ thể mà vẫn giữ TLS SNI và HTTP Host, công cụ curl thường hỗ trợ:

```bash
curl --resolve 'api.internal.example:443:10.20.4.25' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

**Giới hạn:** qua HTTP forward proxy, proxy có thể tự resolve origin nên client-side `--resolve` không nhất thiết ép IP cuối. Không dùng `curl -k`/`--insecure`; không bypass gateway/LB/WAF hoặc certificate validation khi chưa được phép.

Những phép thử này tạo traffic; trên môi trường bị kiểm soát nghiêm, cần approval dù không sửa config.

## 24. BGP, VPN và on-prem làm bài toán route phức tạp hơn

Nếu mạng on-prem kết nối cloud bằng VPN/Direct Connect/ExpressRoute/Interconnect và BGP:

- Prefix quảng cáo có thể **aggregate** quá rộng, ví dụ `10.0.0.0/8`.
- Hai sites có cùng RFC1918 CIDR, route được chọn không như kiến trúc mong muốn.
- Route learned qua một gateway vào hub nhưng không được propagate tới spokes.
- Route bị filter/summarize, hoặc prefix limit/priority làm route không active.
- Firewall/NVA chiều đi và chiều về khác nhau.
- Cloud routing policies/BGP communities/local preference/AS path có semantics tùy dịch vụ.
- Một tunnel VPN active không chứng minh mọi prefixes được trao đổi.

Kiểm tra BGP session/tunnel state **và danh sách prefixes accepted/advertised** theo provider, rồi lookup một destination IP cụ thể trên **effective route table**. Không tự thêm summary `10.0.0.0/8` để che route thiếu vì có thể blackhole những mạng khác.

### 24.1. Active tunnel khác usable prefix

```text
VPN tunnel: UP
BGP neighbor: Established
Advertised prefixes: 10.30.0.0/16
Wanted destination:  10.20.4.25
```

Tunnel khỏe nhưng **không có route** tới 10.20.0.0/16, hoặc route vẫn sai next hop. Đừng chỉ xem tunnel màu xanh để bỏ qua route advertisement/filter.

## 25. Cloud firewall state và return path symmetry

Giả sử:

```text
Forward A -> TGW -> firewall-1 -> B
Return  B -> TGW -------------> A
```

Nếu firewall-1 stateful, return bypass có thể làm state/inspection không khớp; đôi khi cloud-native firewall policies chặn forward, hoặc một appliance khác nhận reply và drop vì không có session.

Dấu hiệu:

- Source thấy SYN retransmit, B thấy SYN-ACK.
- Firewall logs có non-established/unmatched state hoặc session timeout.
- Flow logs ở hai hướng khác AZ/attachment/appliance.
- TGW route tables A-ingress/B-ingress không đối xứng.
- NAT được thực hiện ở firewall-1 làm source bên B không còn là 10.10.3.14.
- Các paths đi qua inspection subnets khác do AZ affinity/proxy.

Hành động điều tra:

1. Vẽ hai hướng trên từng subnet/hub route table.
2. Xác định stateful hop và IP/port translation.
3. Thu logs/counters tại đúng firewall interfaces.
4. Kiểm tra appliance attachment mode/symmetric routing settings theo provider.
5. Ghi owner/security implications trước khi thay route.

**Không thay route để “ép đối xứng” khi chưa xem ảnh hưởng traffic khác** và không tắt stateful inspection làm test tùy tiện.

## 26. Các đường kết nối khác peering/TGW

Một yêu cầu “hai ứng dụng cần giao tiếp” không nhất thiết đồng nghĩa cần mở full private IP routing giữa hai VPC/VNet.

| Phương án | Khi phù hợp về mặt khái niệm | Giới hạn |
|---|---|---|
| Renumber một mạng | Cần full bidirectional IP connectivity dài hạn, có thể thay IP | Migration, DNS, ACL, downtime/cost |
| NAT prefix translation | Không thể đổi IP ngay, muốn tạo alias không trùng | Mapping, return routing, observability, ports, state |
| PrivateLink/Private Endpoint/PSC | Consumer chỉ cần truy cập **một dịch vụ** riêng, không full network | Provider/service support, endpoint DNS, asymmetric exposure |
| Application proxy/API gateway | HTTP/gRPC use case, cần authentication/identity/routing riêng | L7 architecture, TLS/SNI, scaling, observability |
| Segmented routing domains/VRF | Cần giữ các vùng địa chỉ trùng trong **miền riêng** | Leak routes/service connectivity phải thiết kế rõ |
| Tunnel/overlay có translation | Migration/hybrid với NAT và route domain rõ | MTU, performance, operational complexity |
| Direct peering | Hai networks không overlap, quan hệ kết nối đơn giản | Không transit, limits và route/firewall hai bên |
| Transit hub/TGW | Nhiều spokes, segmentation tập trung | Attachment, propagation/association, policy, overlap vẫn tồn tại |

**Không trình bày NAT như một “fix” một chiều vô hại.** Nếu hai bên dùng cùng IP, cần định nghĩa **unique presentation addresses** cho từng đích trong từng route domain, translation hai chiều thích hợp, DNS/ports và return path. Một số dịch vụ private endpoint có thể giải quyết **service access**, không tạo khả năng ping/routing mọi host ở mạng chồng lấn.

## 27. Tại sao overlay/NAT không tự chữa được overlapping IP?

Giả sử A cần gọi server B `10.20.4.25:443` và server C cũng `10.20.4.25:443`:

```text
Server B real: 10.20.4.25
Server C real: 10.20.4.25

Expose to A via unique translated VIPs:
  172.31.20.25:443 -> B real 10.20.4.25:443
  172.31.30.25:443 -> C real 10.20.4.25:443
```

Đây là mô hình **DNAT/proxy/private access** có phạm vi, không phải một rule NAT cụ thể. Cần thiết kế đảm bảo:

- Source A route được tới **hai VIP không trùng**.
- Firewall/proxy nhận đúng VIP và biết target B hay C trong route domain riêng.
- Reply quay qua stateful translation/gateway tương ứng để source A thấy VIP đó.
- Source IP nhìn thấy ở B/C có thể bị SNAT; phải điều chỉnh ACL/logging chính đáng.
- DNS records cho từng service trả VIP tương ứng, không trực tiếp trả trùng real IP.
- Port multiplexing, TLS Host/SNI, cert trust và health check được duy trì.
- CIDR của VIP không trùng với networks khác và không làm xung đột BGP.
- HA/failover/sizing/performance/observability của gateway đáp ứng workload.

**Chỉ DNAT destination trên một chiều** có thể khiến B reply trực tiếp tới nguồn sai route hoặc local route do overlap. Một số thiết kế cần SNAT để bảo đảm đường về; một số private connectivity products thực hiện translation theo mô hình riêng. Không tự thêm single NAT rule và coi đã đủ.

### 27.1. Renumber vs translation: lựa chọn dài hạn

- **Renumber:** giải quyết root cause address uniqueness; chi phí migration cao nhưng giảm lớp NAT/debug.
- **Translation:** có thể nhanh hơn cho một nhóm services; tạo kỹ thuật vận hành mới, port/state capacity và audit.
- **Private endpoint/proxy:** thu hẹp surface, phù hợp consumer-producer model; không thay full IP connectivity.

Đưa ra quyết định dưới quyền network/security/application owners dựa trên số lượng dịch vụ, yêu cầu protocol, tốc độ thay đổi và chính sách, không chỉ vì một TCP timeout.

## 28. Chỉ một route tồn tại không chứng minh route được chọn

Bắt đầu từ source ENI/subnet và destination IP thực, xác định **effective route table**, longest-prefix match và target/blackhole. Có thể subnet dùng main table khác, source qua secondary ENI, hoặc `10.20.4.0/24 -> NVA` thắng `10.20.0.0/16 -> TGW`. Với NAT/proxy, firewall đích nhìn **source đã dịch**. Phải vẽ cả return route trước khi tuyên bố path đúng.

## 29. Dấu hiệu phân đoạn TGW route tables được thiết kế để cô lập

TGW có thể cố ý gắn att-prod vào RT-PROD, att-dev vào RT-DEV, rồi chỉ propagate shared-service routes; prod↔dev không tự có route.
Nếu một dev workload không kết nối prod, có thể là **segmentation đúng thiết kế**, không phải lỗi propagation. Trước khi đề xuất bật route propagation hoặc thêm static route, phải có yêu cầu mạng được duyệt và kiểm tra liệu route thiếu là security control.

### 29.1. Propagation có hướng chứ không phải “connect all”

Một attachment có thể propagate prefix của nó vào một TGW table nhưng bảng đó chỉ được dùng bởi một số attachment khác association. Nếu B cần thấy A và A cần thấy B, cần kiểm tra cả **route table mà A ingress tra** và **route table mà B ingress tra**, không chỉ tick propagation ở bảng mang tên B.

### 29.2. Blackhole route có thể là chủ ý

Một route blackhole tới `10.30.0.0/16` có thể dùng ngăn dev→prod hoặc ngăn CIDR bị rút khỏi một zone. Việc xóa nó chỉ vì traceroute timeout có thể mở đường trái security policy. Ghi business intent, owner và change history trước khi gợi ý thay.

## 30. Đối chiếu control plane với dataplane

| State/config | Packet evidence |
|---|---|
| Peering/attachment Active | SYN/SYN-ACK đã qua hai ENIs chưa? |
| TGW association/propagation | Flow logs có đúng ingress RT/next attachment? |
| Source/dest effective route | Packet đi qua đúng subnet/NVA không? |
| SG/NACL/firewall policy | Drop/counters match 5-tuple và timestamp? |
| DNS private name | Client socket thật đã dùng IP nào? |

Route analyzer là bằng chứng **mô hình cấu hình**, không chứng minh TCP/TLS/HTTP success.

## 31. Quy trình chẩn đoán 15 bước

1. Chốt một request: source/destination IP:port, time, protocol và triệu chứng.
2. Xác định cloud account/project/region, peering/TGW/hub/VPN/NVA topology.
3. Liệt kê tất cả CIDRs IPv4/IPv6, on-prem, translated VIP; đánh dấu overlap.
4. So DNS A/AAAA với actual remote IP/proxy destination.
5. Xác minh đúng peering/attachment state/IDs và vùng triển khai.
6. Tra source subnet **effective route** cho IP đích, áp longest prefix.
7. Nếu TGW, xác định ingress attachment associated RT và actual matching route.
8. Kiểm tra destination ENI/subnet, firewall policy và server listener.
9. Tính **return path** từ backend tới source IP sau NAT, không suy từ forward.
10. Xem SG/NSG, stateless NACL ephemeral ports, NVA session state.
11. Gửi TCP/HTTPS probe có quyền, timeout giới hạn, giữ đúng SNI/Host.
12. Ghép source/transit/dest flow logs theo timestamp và translated 5-tuples.
13. Khi cần, capture SYN/SYN-ACK/RST hai sides; kiểm tra BPF/capture drops.
14. Đặt giả thuyết có predicted observation và phép thử phản chứng.
15. Owner xem change/rollback, hậu kiểm route hai chiều, TCP/TLS/HTTP và security segmentation.

Không mở firewall hay xóa blackhole nếu thiếu evidence và owner approval.

## 32. Mẫu topology worksheet trước khi điều tra

```text
Cloud / regions / accounts:
  AWS region-1, account-A and account-B (illustrative)
Application request:
  10.10.3.14:52722 -> api.internal.example -> 10.20.4.25:443/TCP
  Time and request ID:
Source:
  Instance/ENI:
  VPC:
  Subnet:
  Source route table:
  Source route selected for 10.20.4.25:
Transit:
  Connection type: peering | TGW | hub | VPN | NVA | private endpoint
  Connection/attachment IDs:
  Attachment ingress associated RT:
  Matching destination prefix:
  Route type/state/next hop:
  Firewall/NAT original and translated tuple:
Destination:
  Backend ENI/subnet/VPC:
  Actual listener:
  Security group/ACL/NVA:
Return:
  Source as seen by backend:
  Backend subnet route for that source:
  Ingress TGW RT on return attachment:
  Next hop, firewall state:
CIDR inventory:
  VPC-A blocks:
  VPC-B blocks:
  Other connected/on-prem/VIP blocks:
  Overlap results:
Evidence:
  Cloud flow logs at A/transit/B:
  Packet captures at A/B:
  DNS lookup/server/time:
  TCP/TLS/HTTP logs/status:
Current hypothesis:
  With predicted observation and falsification test
Unverified:
  Explicit unknowns
Owner/change/rollback/post-change:
```

**Không dùng mẫu như checklist “đã PASS” tự động.** Nếu không có quyền đọc TGW logs, ghi `not checked/permission denied`, không tự điền `ACCEPT` dựa vào route analyzer.

## 33. Đối chứng subnet/AZ

Nếu zone-a PASS còn zone-b FAIL cùng destination IP:port, so source subnet effective route, attachment subnets/AZ, NVA zone, SG/NACL và DNS/proxy/source IP. Đừng sửa peering toàn region trước khi cô lập phần khác nhau.

## 34. Route symmetry với NVA nhiều AZ

Một firewall HA có thể có nodes theo availability zones:

```text
Request: A (zone-a) -> TGW -> firewall-zone-a -> B
Reply:   B (zone-b) -> TGW -> firewall-zone-b -> A
```

Một stateful firewall node không thấy SYN gốc có thể drop SYN-ACK. Network path cần design appliance mode, affinity, route return và NAT phù hợp theo cloud. Một trạng thái `TGW route to firewall attachment active` chưa bảo đảm firewall state được giữ cùng path.

**Đối chứng tốt:** ghép flow IDs ở hai firewall nodes, NAT translation, forward/reverse sessions, AZ của attachments và route effective. Không chỉ ping firewall management IP.

## 35. IPv6 và overlapping IPv6 prefixes

Nhiều tổ chức mặc định nghĩ “IPv6 không thể trùng vì không gian lớn”, nhưng **ULA IPv6**, prefixes nội bộ không được quản lý tập trung hoặc lab ranges vẫn có thể lặp. Hai VPC cùng dùng `fd00:1234:5678::/48` dẫn tới route ambiguity trong miền liên kết nếu dịch vụ cho phép transit.

Ngoài ra:

- Peering/TGW attachments có thể hỗ trợ IPv6 với quy tắc riêng.
- VPC IPv4 route không tự là IPv6 route.
- IPv6 source/destination SG/NSG rules khác IPv4.
- DNS AAAA có thể khiến client chọn IPv6 trong khi chỉ test IPv4 ping/TCP.
- Một cloud service có thể không hỗ trợ IPv6 ở attachment/endpoint type đang dùng.
- Firewall/NVA ICMPv6 Packet Too Big ảnh hưởng PMTUD.

Trong incident dual-stack, ghi cả A/AAAA, actual remote IP family, effective v4/v6 routes và return path. Không tắt IPv6 hoặc xóa AAAA toàn bộ vì một test lỗi.

## 36. Performance và MTU trên peering, TGW, VPN

Peering/TGW có thể **không fail hoàn toàn** mà chỉ request lớn/streaming timeout:

| Triệu chứng | Khả năng | Bằng chứng ưu tiên |
|---|---|---|
| TCP handshake PASS, TLS certificate chain lớn timeout | PMTU/MSS/fragmentation, middlebox | SYN MSS, ICMP PTB, retransmits |
| gRPC streaming reset sau vài phút | Idle timeout, connection state, proxy | TCP RST/FIN source, NAT/firewall session logs |
| UDP/QUIC fail, TCP HTTPS PASS | UDP policy/path, MTU | UDP flow logs, QUIC traces |
| Chỉ một AZ chậm | Attachment locality/NVA/route | Per-AZ latency and hop logs |
| Traffic qua inspection tăng RTT | Firewall/NVA path, saturation | Path before/after, CPU/queue/conntrack |
| Traceroute khác expect | ICMP TTL handling/path hiding | Effective routes, captures, not hop count alone |

Đừng kết luận “TGW latency cao” từ một browser load time; cần tách DNS, TCP handshake, TLS, application processing và bytes/transfer durations. Traceroute hop count không phải chính xác thứ tự mọi managed cloud internal router.

### 36.1. PMTUD black hole khác missing route

Một mạng có route đủ, TCP SYN/SYN-ACK thành công, gói nhỏ PASS, nhưng gói lớn bị drop bởi tunnel overhead hoặc ICMP PTB bị chặn. Lúc này đề xuất thêm static TGW route thường không chữa. Đo packet sizes/MSS/fragmentation và ICMPv4 Fragmentation Needed/ICMPv6 PTB ở các ranh giới được phép.

## 37. Không nhầm NSG/SG statefulness với toàn bộ path

Security group/NSG có thể stateful theo semantics, nhưng path còn gồm:

- Stateless NACL hoặc ACL ở subnet boundary.
- Cloud firewall/NVA stateful riêng.
- Host OS firewall.
- Policy-based routes và service chaining.
- Connection tracking ở NAT/inspection devices.
- Kubernetes network policy/eBPF phía workload.
- Load balancer listener/target rules và WAF.

Vì vậy “SG allow A→B TCP/443” chỉ là **một điều kiện**. Nếu B firewall nhận source đã SNAT khác A, rule CIDR có thể không match. Nếu return qua stateful appliance khác, policy có thể drop dù SG cho phép.

## 38. Phân biệt lỗi IP trùng với route thiếu thuần túy

| Bằng chứng | Nghi thiếu route | Nghi CIDR overlap |
|---|---|---|
| Route target cho prefix đích không tồn tại | Mạnh | Có thể do overlap suppression |
| Cloud API từ chối peering với CIDR conflict | Không chỉ route thiếu | Rất mạnh, control-plane reject |
| TGW attachment active, không propagate prefix của C trùng B | Có route thiếu | Overlap là nguyên nhân khả dĩ |
| Host source coi dest là local subnet | Có thể có local route | Rất phù hợp source/dest overlap |
| Route tới /16 B có, /24 C hơn cụ thể hút flow | Route selection conflict | Có giao CIDR và ambiguity |
| DNS trả private IP trùng ở hai services | DNS có thể sai target | Overlap design hoặc wrong DNS view |
| Translation VIP giải quyết được service access | Route alias được định nghĩa | Hỗ trợ giả thuyết address ambiguity |
| Một prefix hoàn toàn không giao, chỉ subnet B thiếu return route | Mạnh | Overlap không phù hợp trường hợp này |

**Cốt lõi:** một sự cố có thể có cả **CIDR overlap và missing return route**. Không dừng khi tìm một yếu tố; kiểm tra full TCP transaction sau khi owner xử lý.

## 39. Quyết định khi nào mở rộng điều tra ra phía ứng dụng

Sau khi xác minh:

1. Forward route đúng và IP không mơ hồ.
2. SYN đến backend hoặc proxy đầu cuối.
3. SYN-ACK về tới client (TCP established).
4. Không có firewall drop rõ trong flow window.

… lúc đó ưu tiên TLS/HTTP:

- SNI và certificate SAN/trust chain có khớp hostname?
- Nếu mTLS, client cert và CA được chấp nhận không?
- App thực listen đúng port và protocol?
- HTTP 401/403 do authn/authz/WAF?
- HTTP 502/503 do upstream backend/health?
- Proxy CONNECT/egress gateway thay đổi đích?
- Read/write timeouts khác TCP connect timeout?
- HTTP/2/QUIC có path khác TCP/443 không?

**Bài học:** một network engineer xác nhận đường TCP hoạt động là một kết luận giá trị; không cần tiếp tục thay peering/TGW để sửa mọi lỗi của ứng dụng.

## 40. Ca thực hành A — Peering Active nhưng thiếu return route

**Bối cảnh:** VPC-A `10.10.0.0/16` gọi API VPC-B `10.20.0.0/16`. Client `10.10.3.14:52722` gửi SYN tới `10.20.4.25:443` nhưng timeout.

```text
Peering pcx-ab: Active
A source subnet route:
  10.20.0.0/16 -> pcx-ab   Active
B destination subnet route:
  10.10.0.0/16 -> [missing]
A tcpdump: SYN retransmits; no SYN-ACK
B tcpdump: SYN observed
```

**Giả thuyết:** B thiếu route chiều về A. Đã thấy SYN tại B nên không thể chỉ đổ lỗi forward route. Tuy nhiên phải xác minh B listener/firewall có phát SYN-ACK; nếu không phát thì return route chưa phải nguyên nhân duy nhất.

**Phép thử:** Đọc B subnet effective routes tới `10.10.3.14`, B host socket/SG/NACL, B tcpdump outbound và source capture. Owner mới thêm return route qua peering theo change plan, rồi kiểm tra end-to-end TCP/TLS/HTTP.

## 41. Ca thực hành B — Hai peering không tạo transit A-C

**Bối cảnh:** Trong GCP, VPC-A peered VPC-B và B peered VPC-C. App A không tới VM C dù mỗi peering object đều active.

**Phân tích:** VPC Network Peering thông thường **không transitive**. B không mặc nhiên chuyển tiếp traffic từ peer A sang peer C. Các chế độ trao đổi custom routes không tự biến B thành transit router cho route từ peering thứ ba.

**Phép thử:** Đọc peerings, effective routes ở A, những prefixes được import/export và kiến trúc connectivity được phép. Nếu A-C cần full IP path, owner chọn direct A-C (khi không overlap) hoặc hub/transit design hỗ trợ. Không chèn static route qua B trái semantics dịch vụ.

## 42. Ca thực hành C — TGW association trỏ khác bảng operator đang xem

**Bối cảnh:** Operator thấy TGW RT-SHARED có `10.20.0.0/16 -> att-B` nhưng app VPC-A vẫn timeout.

```text
Ingress attachment att-A -> associated RT-APP
RT-APP:
  10.20.0.0/16 -> [missing]
RT-SHARED:
  10.20.0.0/16 -> att-B
```

**Phân tích:** Packet vào TGW qua att-A tra **RT-APP**, không tra RT-SHARED chỉ vì bảng sau có route. Thiếu matching route trong RT thực là control-plane gap khả dĩ.

**Phép thử:** Đọc associations, search routes RT-APP, source subnet route, return att-B association table. Không đổi association ngay: có thể là segmentation security chủ ý.

## 43. Ca thực hành D — Propagation enabled nhưng route chưa usable

**Bối cảnh:** Attachment B có propagation enabled tới RT-APP, nhưng actual TGW route entries không có prefix B như kỳ vọng.

**Giả thuyết cạnh tranh:** Attachment state, CIDR overlap/suppression, sai bảng hoặc region/account, route status/permissions. “Propagation enabled” mô tả **cấu hình**, không chứng minh một route hiệu lực đã được chọn.

**Phép thử:** Kiểm tra attachment type/state, CIDR inventory, associated table A ingress, propagation state và actual route entries. Không liên tục bật/tắt propagation để thử; nếu overlap, toggling không giải quyết địa chỉ trùng.

## 44. Ca thực hành E — Blackhole route là control bảo mật hợp lệ

**Bối cảnh:** Dev VPC bị chặn tới `10.30.0.0/16` vì TGW RT-DEV có blackhole route. App báo TCP timeout.

**Phân tích:** Đây có thể là **deny by design**, không phải sự cố. Không xóa blackhole khi chưa có approved requirement và security owner xác nhận segmentation policy.

**Phép thử:** Route state/target, effective lookup, security policy matrix, change history, exception request. Nếu không được phép, báo “policy restricts path intentionally” thay vì khắc phục bằng mở route.

## 45. Ca thực hành F — Azure peering bị chặn vì CIDR overlap

**Bối cảnh:** Azure VNet-A dùng `10.20.0.0/16`, VNet-B dùng `10.20.128.0/17`. Tạo VNet peering gặp lỗi overlap.

**Phân tích:** `10.20.128.0/17` nằm trong `10.20.0.0/16`. Đây là **control-plane validation failure**, không phải packet drop sau khi peering được thiết lập. Một UDR ở VM không loại bỏ điều kiện peering CIDR overlap.

**Phép thử:** Liệt kê VNet address spaces/secondary ranges, phép giao prefixes và API error. Owner chọn renumber hoặc một service-level endpoint/translation design được hỗ trợ; không cố thêm route đối đầu local prefix.

## 46. Ca thực hành G — TGW attachment có, route trùng bị bỏ qua

**Bối cảnh:** VPC-B và VPC-C cùng `10.20.0.0/16`. Attachment C available nhưng không có route riêng usable tới C trong bảng TGW cần dùng, traffic `10.20.4.25` vẫn đi B.

**Phân tích:** Overlapping CIDR có thể khiến route propagation của một VPC bị suppress và không thể phân biệt hai đích bằng cùng IP trong cùng route domain. Attachment availability **không** bảo đảm route reachability.

**Phép thử:** Inventory primary/secondary CIDRs, route entries/target attachments, propagation status và flow destination. Không cố tạo hai equal-prefix static routes để dùng đồng thời cả B/C. Xem phương án renumber, VIP translation hoặc PrivateLink cho dịch vụ cần truy cập.

## 47. Ca thực hành H — Source coi remote destination là local

**Bối cảnh:** On-prem A và VPC-B đều dùng `10.20.4.0/24`. Client A `10.20.4.14/24` gọi remote B `10.20.4.25`, trong khi VPN tunnel/BGP đều báo UP.

**Bằng chứng:** Local route lookup coi destination là on-link; host ARP cho `10.20.4.25` trong LAN A thay vì đưa packet tới VPN/TGW.

**Phân tích:** Packet chưa rời client local subnet nên không thể chữa bằng mở SG phía B. Đây là **xung đột address space/source routing**, dù cloud routes có tồn tại.

**Phép thử:** Local IP/mask, route/neighbor lookup, destination CIDR, VPN route inventory và translation design. Chủ network cần unique VIP, VRF/tách route domain hoặc renumber; không xoá firewall rules cloud theo phỏng đoán.

## 48. Ca thực hành I — Prefix cụ thể hơn hút traffic khỏi TGW

**Bối cảnh:** Source route table có `10.20.0.0/16 -> TGW-to-B` nhưng `10.20.4.0/24 -> firewall-inspection`. App gọi `10.20.4.25:443` và timeout.

**Phân tích:** Trong longest-prefix match điển hình, /24 thắng /16 nên gói đi qua appliance, không trực tiếp TGW-to-B. Không xóa /24 vì có thể là đường security inspection chủ đích.

**Phép thử:** Xác minh effective route/next hop cho đúng IP, đọc counters và flow logs của firewall/NVA, so route chiều về cùng request timestamp.

## 49. Ca thực hành J — Azure UDR làm return path bất đối xứng

**Bối cảnh:** A gửi qua NVA zone-a tới B, nhưng B return qua zone-b. NVA stateful báo `no existing session`.

**Phân tích:** Peering vẫn Active nhưng hai hướng không qua cùng stateful firewall. Xem effective NIC routes, UDR, NAT map và firewall logs cho cùng 5-tuple/timestamp.

**Kết luận:** Cần owner kiểm tra symmetry trước khi đổi routes; không tắt firewall để thử.

## 50. Ca thực hành K — SNAT khiến backend thấy nguồn khác allowlist

**Bối cảnh:** A app `10.10.3.14` qua firewall được SNAT thành `172.31.10.14`. SG/policy B chỉ cho TCP/443 từ `10.10.0.0/16`; B flow log thấy `172.31.10.14` và REJECT.

**Phân tích:** Route đã đưa packet tới B nhưng firewall match **source sau NAT**. Ghép 5-tuple trước/sau translation và firewall rules; không quy lỗi cho TGW route. Chủ security điều chỉnh nguồn cụ thể theo least privilege nếu được duyệt, không mở `0.0.0.0/0`.

## 51. Ca thực hành L — IP qua peering PASS, private DNS NXDOMAIN

**Bối cảnh:** A kết nối direct IP B:443 được, nhưng `api.internal.example` trả NXDOMAIN; B nội bộ resolve tên này bình thường.

**Phân tích:** Peering/TGW không tự share mọi private DNS zones. Kiểm tra DNS server/view, A/AAAA, private zone links và conditional Resolver forwarding, không thêm TGW route để chữa sai tên.

## 52. Ca thực hành M — Chỉ một AZ có sự cố TGW

**Bối cảnh:** Workload A zone-a tới B PASS, zone-b FAIL.

**Giả thuyết:** Source subnet association, TGW attachment subnet/AZ support, firewall/NVA affinity hoặc host policy khác nhau. So source ENIs/AZ, effective routes, attachment config và bounded SYN captures ở hai zones. Không sửa chính sách toàn region nếu chỉ một AZ lỗi.





## 53. Ca thực hành N — NACL stateless chặn return ephemeral port

**Bối cảnh:** A gọi từ `10.10.3.14:52722` đến `10.20.4.25:443`. B gửi SYN-ACK về port `52722`, nhưng NACL subnet A không cho phép inbound reply.

**Phân tích:** Route và SG stateful có thể đúng, còn NACL stateless vẫn drop. Cần đối chiếu B capture, A flow logs, source/destination ports và ACL cả hai hướng. Chủ security chỉ thay dải ephemeral cần thiết khi có approval.

## 54. Ca thực hành O — TCP qua TGW PASS nhưng TLS certificate mismatch

**Bối cảnh:** Client thiết lập TCP/443 qua TGW thành công, nhưng `curl --verbose https://api.internal.example` cho hostname mismatch.

**Phân tích:** Đường tới **một TCP endpoint** đã hoạt động; tiếp tục kiểm tra DNS view/IP, TLS SNI/Host, SAN/CA, proxy và LB virtual host. Có thể routing dẫn tới sai backend, hoặc endpoint đúng nhưng certificate sai. Không bỏ certificate verification để “xác nhận hết lỗi”.

## 55. Ca thực hành P — Private endpoint không cấp full VPC transit

**Bối cảnh:** A gọi API C qua PrivateLink/private endpoint/PSC thành công mặc dù CIDR overlap; ping một VM khác ở C thất bại.

**Phân tích:** Private endpoint thường chỉ cấp **service-specific connectivity**. Ping VM tùy ý không phải phép thử hợp lệ của dịch vụ. So DNS endpoint, permissions, LB/backend health và HTTPS request ID; nếu cần full transit, phải thiết kế lại address spaces/translation/routes.

## 56. Bài tập tự luyện có đáp án

### Bài 1 — Peering Active có nghĩa TCP/443 thông?

**Đáp án:** Không. Active chỉ là state của connection object; cần effective subnet routes hai chiều, security policy, server listener và flow thực.

### Bài 2 — A peered B, B peered C: A có tự tới C?

**Đáp án:** Không mặc định. Peering managed thường không transitive. Cần direct A-C khi đủ điều kiện hoặc một hub/transit topology được hỗ trợ và có routes thích hợp.

### Bài 3 — Một VPC route table có route B đã đủ?

**Đáp án:** Chưa. Source instance có thể ở subnet gắn route table khác hoặc main table. Tra **effective route** trên source ENI/subnet cho IP đích thật.

### Bài 4 — LPM chọn gì với đích 10.20.4.25?

**Đề:** Có `10.20.0.0/16→TGW`, `10.20.4.0/24→NVA` và `0.0.0.0/0→Internet`.

**Đáp án:** Theo LPM điển hình, /24 cụ thể hơn thắng nếu route hợp lệ; packet có thể đi NVA chứ không tới TGW trực tiếp. Kiểm tra provider route priority/next hop.

### Bài 5 — TGW association và propagation khác nhau?

**Đáp án:** Association chỉ bảng TGW được lookup khi traffic **vào qua attachment**. Propagation đưa prefixes của attachment vào bảng TGW phù hợp. Actual route entry mới chứng minh prefix usable.

### Bài 6 — Khi A→B, phải xem TGW table nào?

**Đáp án:** Table **associated với ingress attachment A**, không chỉ table mang tên B hay table mà B propagate route vào.

### Bài 7 — Chiều về có thể tra TGW table khác không?

**Đáp án:** Có. Reply vào TGW qua attachment B nên tra bảng associated với B; phải có usable route về A, kể cả nếu forward A→B đúng.

### Bài 8 — Propagation enabled nhưng không thấy route B?

**Đáp án:** Kiểm tra attachment state, overlap suppression, bảng đích, route blackhole/priority, account/region và permissions. Toggle enabled không đồng nghĩa route đã tồn tại hoặc được chọn.

### Bài 9 — Blackhole route luôn là lỗi?

**Đáp án:** Không. Có thể là segmentation prod/dev chủ ý. Không xóa nếu chưa có approved access requirement và owner bảo mật xác nhận.

### Bài 10 — 10.20.0.0/16 và 10.20.128.0/17 có giao nhau?

**Đáp án:** Có; /17 nằm trong /16. Một managed peering có thể từ chối ở control plane, còn một transit route domain không tự làm hai đích trùng IP trở nên khác nhau.

### Bài 11 — Hai servers đều 10.20.4.25 có dùng cùng route domain được không?

**Đáp án:** Không thể đồng thời chọn đúng cả hai chỉ bằng destination IP đó. Cần unique translated VIPs, service endpoint/proxy, segmented routing domains hoặc renumber.

### Bài 12 — Client on-prem ARP địa chỉ cloud thay vì gửi VPN: tại sao?

**Đáp án:** Nếu remote IP thuộc local connected subnet do overlap, local route/neighbor lookup được chọn. Lỗi xuất hiện trước cloud; kiểm tra local IP/netmask/route và translation design.

### Bài 13 — Chỉ DNAT một chiều có đủ chữa overlap?

**Đáp án:** Không bảo đảm. Cần VIP không trùng, route domain, translation state và return path; có thể cần SNAT để reply về đúng gateway. DNS/port/TLS cũng cần được thiết kế.

### Bài 14 — Khi nào chọn PrivateLink thay renumber?

**Đáp án:** Khi consumer chỉ cần một dịch vụ riêng và provider hỗ trợ service-specific access. Renumber thích hợp hơn nếu cần full IP connectivity dài hạn; hai phương án không tương đương.

### Bài 15 — Flow log ACCEPT ở A chứng minh B nhận không?

**Đáp án:** Không. Verdict chỉ thuộc ranh giới/logger đó, còn transit/NVA/SG/NACL/host có thể drop. Flow logs còn có aggregation và độ trễ.

### Bài 16 — B không có log có nghĩa TGW drop?

**Đáp án:** Không chắc. Logger B có thể chưa bật, lấy mẫu, filter sai IP sau NAT, traffic đi endpoint khác hoặc log chưa đến. Cần đối chứng nhiều ranh giới đúng 5-tuple/time.

### Bài 17 — SYN tới B nhưng A không nhận SYN-ACK, điều tra gì?

**Đáp án:** Kiểm tra B listener/host firewall phát SYN-ACK hay không, B return subnet route/TGW table, NACL ephemeral ports, stateful NVA symmetry và packet capture hai đầu.

### Bài 18 — NACL của A cần allow port nào trên TCP reply?

**Đáp án:** Destination thường là **client ephemeral source port** (ví dụ 52722), không phải server 443. NACL stateless phải xét cả inbound response/outbound request.

### Bài 19 — Vì sao SNAT làm backend allowlist fail?

**Đáp án:** B thấy source sau translation, chẳng hạn 172.31.10.14 thay cho 10.10.3.14. Rule chỉ allow 10.10.0.0/16 không match; ghép NAT tuples trước khi chỉnh policy.

### Bài 20 — Chỉ zone-b lỗi có cần sửa TGW toàn region?

**Đáp án:** Không. So subnet effective routes, attachment subnets/AZ, firewall zone, source SG/NACL, DNS/proxy và app; thử cùng đích IP:port từ nguồn đối chứng.

### Bài 21 — Azure UDR có nghĩa đã chọn đúng route?

**Đáp án:** Chưa. Xem **effective NIC route table** (system/UDR/BGP/peering routes) cho IP đích; route resource tồn tại có thể bị route cụ thể hơn hoặc policy khác thắng.

### Bài 22 — GCP import/export custom routes có tạo transitive peering?

**Đáp án:** Không tự động. VPC Peering vẫn có giới hạn non-transitivity; cần topology được hỗ trợ và route selection hiệu lực, không suy từ toggle route exchange.

### Bài 23 — VPN tunnel UP và BGP Established có đảm bảo route B?

**Đáp án:** Không. Cần xem advertised/accepted prefixes, filter, effective next hop và return path. Tunnel khỏe vẫn có thể không có route 10.20.0.0/16.

### Bài 24 — TCP connected nhưng TLS mismatch có phải TGW hỏng?

**Đáp án:** Không tự động. Kiểm tra hostname/SNI/certificate SAN/CA, backend selection và proxy. TGW liên quan chỉ khi route dẫn tới sai endpoint.

### Bài 25 — Điều kiện kết luận transit route đã đúng?

**Đáp án:** Có actual source/dest IP:port, subnet effective forward route, TGW ingress association/selected route, destination subnet path, return lookup với source sau NAT, SG/NACL/NVA verdict và packet/flow evidence hai chiều. Ghi rõ tầng TCP/TLS/HTTP đã hoặc chưa xác minh.

## 57. Mẫu biên bản điều tra peering/TGW/CIDR overlap

```text
Incident: API cross-VPC TCP timeout
Window: 2026-12-08T10:20:00+07:00 -> 10:35:00+07:00
Cloud/context/account/region: source A and destination B verified
Application flow:
  10.10.3.14:52722 -> api.internal.example -> 10.20.4.25:443/TCP
  DNS server/view, timestamp and request ID recorded
Topology:
  VPC-A 10.10.0.0/16; VPC-B 10.20.0.0/16
  Source subnet effective route for 10.20.4.25:
    10.20.0.0/16 -> TGW/peering, target/state recorded
  If TGW:
    ingress att-A -> associated RT-APP
    selected route -> att-B, type/state and overlap checked
Destination:
  Backend ENI/subnet/SG/NACL and listener verified separately
Return:
  Source IP seen after NAT, B subnet return route and TGW att-B RT
CIDR inventory:
  primary/secondary/on-prem/VIP ranges, overlap analysis documented
Security:
  SG/NSG/NACL ephemeral return, NVA state, source allowlist after NAT
Dataplane evidence:
  source SYN, transit log, destination SYN/SYN-ACK with timestamps
  logging coverage, sampling and capture drops recorded
Transport/app:
  DNS, TCP, TLS certificate verification, HTTP status/request ID
Hypothesis:
  explicit prediction and falsifying observation
Unknowns and limitations:
  permission gaps, missing log sources, time correlation
Owner/change:
  network/security/application review, rollback and impact assessment
Post-change:
  forward+return reachability from affected subnet/AZ
  TCP/TLS/HTTP and regression checks against other security segments
```

**Mẫu chỉ để học.** Không điền “validated” nếu chưa đọc được B return route hoặc actual packet; ghi `unknown/not checked`. Không đưa raw cloud account IDs, secrets hoặc PCAP dữ liệu khách hàng vào tài liệu công khai.

## 58. Checklist cuối bài

- [ ] Ghi đúng source ENI/subnet/IP:port, destination IP:port/protocol, timestamp/request ID.
- [ ] Xác định cloud context/account/region và topology peering, transit, VPN, NVA, private endpoint.
- [ ] Kiểm tra primary/secondary IPv4/IPv6 CIDRs, on-prem networks, NAT VIPs, phần giao nhau.
- [ ] Không lấy peering/attachment `Active` làm chứng minh TCP connectivity.
- [ ] Đọc effective route từ **đúng source subnet/NIC** và xác định LPM/priority.
- [ ] Với TGW, dùng ingress attachment để tìm associated table và matching route.
- [ ] Kiểm tra route type, static/propagated, blackhole, trạng thái target, suppressed overlaps.
- [ ] Đã tra **return route độc lập** từ B tới source IP sau NAT.
- [ ] Đối chiếu SG/NSG, NACL stateless reply ports, cloud firewall/NVA và host firewall.
- [ ] Xác định NAT original/translated tuples và source thật backend nhìn thấy.
- [ ] Nếu một subnet/AZ lỗi, so route/attachment/firewall theo AZ trước khi thay global policy.
- [ ] Tách DNS private resolution, actual socket IP, TCP, TLS SNI/cert, HTTP/proxy.
- [ ] Flow logs được ghép đúng time/5-tuple và hiểu ACCEPT/REJECT/sampling limitations.
- [ ] Nếu còn mơ hồ, dùng bounded capture SYN/SYN-ACK/RST hai đầu, kiểm tra filters/offload.
- [ ] Nếu request lớn mới fail, xem MTU/MSS/PMTUD/ICMP PTB và proxy app limits.
- [ ] Phân biệt thiếu route với CIDR overlap hoặc route local/blackhole đúng thiết kế.
- [ ] Nếu overlap, tách nhu cầu full network access với service-specific private access.
- [ ] Không tự xóa blackhole, bật full propagation, nới ACL, chỉnh NAT/CIDR hoặc tắt security.
- [ ] Mọi thay đổi có owner, rollback, hậu kiểm hai chiều và kiểm thử không rò route sang mạng khác.
- [ ] Kết luận chỉ khẳng định điều có bằng chứng; liệt kê phần chưa kiểm tra.

**Kết luận:** Peering hoặc transit gateway hoạt động chỉ là một phần của kết nối mạng đám mây. Để chứng minh ứng dụng truy cập được, phải xác định **đích IP/port thực**, effective route ở source subnet, lookup của hub theo **đúng ingress attachment**, policy và **đường về** với source IP có thể đã NAT. CIDR chồng lấn khiến cùng destination IP không thể tự phân biệt hai mạng; cần quy hoạch địa chỉ, translation hoặc private service connectivity có phạm vi rõ. Flow logs, packet capture, DNS và thử TCP/TLS/HTTP có đối chứng giúp xác định ranh giới lỗi trước khi sửa cấu hình. Đó là quy trình chẩn đoán dựa trên bằng chứng của module `NETWORK_TROUBLESHOOTING`.

