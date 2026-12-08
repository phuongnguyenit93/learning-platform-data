# Kiểm tra chuyển tiếp giữa mạng nội bộ, VPN và mạng đám mây

Một đường hầm VPN hiển thị **Connected/Up** chưa bảo đảm máy trong văn phòng truy cập được máy chủ trong cloud. Gói tin còn phải được máy nguồn gửi vào đúng gateway, được router nội bộ chuyển tiếp, khớp chính sách tunnel, đi qua VPN, được cloud nhận và định tuyến đến subnet dịch vụ; phản hồi phải đi ngược lại theo đường hợp lệ. Ở bất cứ đoạn nào, lỗi route, firewall, NAT, chồng lấn dải địa chỉ, phân giải DNS, MTU hoặc chọn đường bất đối xứng đều có thể gây timeout.

Bài này thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình từ mô tả triệu chứng và phạm vi ảnh hưởng đến phép đo DNS, IP, routing, TCP, TLS, HTTP, log và gói tin, qua đó **khoanh vùng nguyên nhân bằng bằng chứng** thay vì thay cấu hình theo phỏng đoán.

> **Phạm vi ví dụ:** tên `app.internal.example` và các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` dành cho tài liệu, không phải máy chủ Internet dùng để thử thật. Các IP riêng `10.24.8.0/24`, `10.70.0.0/16` và `172.31.255.0/30` chỉ tạo topology lab giả định. Thay toàn bộ bằng địa chỉ và dịch vụ được phép kiểm tra.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Vẽ đường **hai chiều** từ client LAN qua gateway/router, VPN và các route table/attachment của cloud đến máy chủ ứng dụng.
2. Phân biệt VPN **control plane** đang lên (IKE, SA, BGP neighbor, handshake) với **data plane** thực sự vận chuyển gói của một prefix và giao thức cụ thể.
3. Kiểm tra địa chỉ, prefix, longest-prefix match, static route/BGP, route propagation, policy routing, bảng route gắn subnet, tuyến chiều về và điểm NAT.
4. Phân biệt chặn do firewall/site ACL, cloud security policy, subnet ACL, host firewall và lỗi chọn route; không khẳng định nguyên nhân chỉ từ một timeout.
5. Chọn điểm bắt gói trước và sau tunnel, ghép tuple trước/sau NAT và đọc log mạng/cloud để xác định ranh giới cuối cùng đã thấy luồng.
6. Kiểm tra các tình huống khó: split tunnel, dải CIDR chồng lấn, MTU/MSS, BGP failover, route bất đối xứng, DNS private/public và IPv4/IPv6.
7. Ghi một báo cáo có timeline, bằng chứng, kết luận có giới hạn và phép thử xác nhận từ chính client bị ảnh hưởng.

## 2. Topology mẫu: LAN → VPN → cloud

Giả sử doanh nghiệp có mạng LAN tại chi nhánh A và một mạng riêng ảo trên cloud:

| Thành phần | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| Client C | `10.24.8.42/24` | Máy người dùng tại văn phòng |
| Gateway LAN | `10.24.8.1` | Default gateway của C |
| Site VPN gateway | Có interface LAN và WAN; tunnel `vti0` nếu là route-based VPN | Định tuyến mạng `10.24.8.0/24` tới cloud |
| Cloud private network (VPC/VNet) | `10.70.0.0/16` | Không gian địa chỉ cloud |
| Subnet của ứng dụng | `10.70.2.0/24` | Nơi đặt server |
| Server S | `10.70.2.20:443` | Dịch vụ HTTPS trong cloud |
| Hostname | `app.internal.example` | Bản ghi DNS nội bộ phải trỏ tới đích mong đợi |
| Địa chỉ tunnel phía site/cloud (nếu dùng VTI) | `172.31.255.1/30` và `172.31.255.2/30` | Ví dụ địa chỉ *bên trong* tunnel; tùy triển khai |
| Outer VPN peer IP | `203.0.113.10` và `198.51.100.10` | Ví dụ IP public của hai đầu VPN |

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42"] --> L["LAN router<br/>10.24.8.1"]
    L --> V["Site VPN gateway<br/>route + firewall"]
    V == "IPsec / WireGuard tunnel" ==> G["Cloud VPN attachment<br/>routing domain"]
    G --> R["Cloud route tables<br/>subnet 10.70.2.0/24"]
    R --> P["Security policy<br/>cloud subnet / VM"]
    P --> S["Server S<br/>10.70.2.20:443"]
    N["DNS resolver nội bộ"] -. "A/AAAA private" .-> C
```

Đường **C → S** cần các quyết định độc lập:

1. C giải hostname thành `10.70.2.20` và chọn tuyến tới `10.24.8.1` hoặc gateway theo thiết kế.
2. Router/site gateway chọn VPN cho mạng `10.70.0.0/16` (hoặc prefix cụ thể hơn). Firewall cho gói `10.24.8.42 → 10.70.2.20:443` đi qua.
3. Tunnel đủ khả năng chuyển gói thuộc prefix này; các bộ lọc IPsec selectors, WireGuard AllowedIPs, BGP/static route và NAT không loại luồng.
4. Cloud VPN endpoint/attachment nhận gói **bên trong tunnel**, route table thích hợp đưa đến subnet `10.70.2.0/24`, chính sách mạng/host chấp nhận.
5. Server S trả lời về `10.24.8.42` (hoặc địa chỉ sau SNAT). Cloud route table và attachment cho **mạng nguồn** phải đưa phản hồi về đúng VPN; site gateway lại forward về LAN.

Điểm rất dễ bỏ sót: **route trên gateway LAN, route của VPN attachment và route của subnet cloud có thể thuộc ba bảng khác nhau**. Route đúng ở một bảng không thay thế các bảng còn lại. Cloud provider có thể thêm tầng định tuyến như transit gateway/hub, virtual network gateway, route distribution hoặc appliance; phải kiểm tra **đúng bảng route hiệu lực gắn với luồng**.

## 3. “Tunnel up” có ý nghĩa tới đâu?

Đường hầm có thể hoạt động ở lớp thiết lập bảo mật nhưng không chuyên chở được traffic của một prefix. Phân biệt:

| Quan sát | Đã được xác nhận | Chưa chứng minh |
| --- | --- | --- |
| IKE/IPsec peer ở trạng thái established | Hai đầu đã thương lượng một phần/tất cả SA cần thiết theo triển khai | Đã có route, selector cho mạng LAN/cloud, dữ liệu hai chiều |
| IPsec CHILD_SA tồn tại | Chính sách/SA dữ liệu đã được thiết lập cho selectors được thương lượng | Gói từ client thực sự khớp selectors, không bị lọc, đã tới VM |
| WireGuard có handshake gần đây | Hai peer đã trao đổi handshake | AllowedIPs, route, firewall và phản hồi ứng dụng đã đúng |
| BGP neighbor `Established` | Phiên BGP đang hoạt động | Prefix cần thiết đã được quảng bá, nhận, lọc và cài vào FIB |
| Route tới `10.70.0.0/16` có trong bảng | Control plane có đường có vẻ phù hợp | Đường được chọn là tunnel đúng, interface/tunnel truyền được, chiều về |
| VPN counter “bytes sent” tăng | Có traffic nào đó đi vào cơ chế VPN | Đó là **đúng luồng ứng dụng** và cloud nhận được |
| `ping` qua tunnel thành công | ICMP tới một đích phản hồi trong thời điểm đo | TCP/443, TLS, hostname và mọi subnet đều thông |
| `curl` từ VPN gateway tới S thành công | Gateway tự tạo được một luồng tới S | Luồng **transit** từ C với source khác đã được forward |

Một VPN dạng **policy-based** có thể dùng IPsec XFRM/traffic selectors mà không có interface `vti0` rõ ràng. Với **route-based VPN**, các route trỏ tới interface tunnel hoặc attachment. Hai kiến trúc này không dùng một chuỗi lệnh kiểm tra giống nhau; điều tra viên cần xác định kiểu triển khai trước khi đọc bảng route và pcap.

## 4. Bước 0: mô tả triệu chứng và phạm vi

Đừng bắt đầu từ “VPN xanh nhưng cloud không lên”. Viết lại thành tình huống đo được:

> “09:17–09:23 ICT, C (`10.24.8.42`, LAN chi nhánh A) timeout TCP/443 tới `10.70.2.20`; C truy cập được DNS nội bộ và các dịch vụ trong LAN. Một VM cùng cloud subnet gọi S thành công. VPN monitoring báo established. Chưa xác minh return route từ cloud về `10.24.8.0/24`.”

Thông tin tối thiểu cần thu:

- **Nguồn, đích và giao thức:** IP nguồn thực tế, IP đích sau DNS, port, TCP/UDP, URL/Host/SNI/method khi có TLS/HTTP.
- **Vị trí và thời gian:** site/SSID/VLAN, cloud region/VPC/VNet/subnet, UTC hoặc ISO 8601 kèm offset; thời điểm xảy ra và tần suất.
- **Phạm vi:** một client, toàn subnet, một site, một cloud subnet, một region, IPv4 hay IPv6; chỉ trên một tunnel hay cả hai tunnel HA.
- **Thay đổi gần đây:** route propagation/BGP policy, prefix mới, security group/NACL/NSG, firewall, NAT, VPN peer, DNS, failover hoặc deploy.
- **Đối chứng:** client khác trong cùng VLAN; nguồn ở site khác; VM trong cùng cloud subnet; dịch vụ khác trên cloud; đích IP/port tương đương.
- **Thành phần có quyền kiểm tra:** router site, thiết bị VPN, cloud route tables, flow logs, host firewall, server logs, công cụ packet capture.

Một lần thất bại và một lần thành công cách nhau nhiều phút có thể do failover hoặc thay đổi tải. Nên đo **cùng cửa sổ thời gian** và ghi điều kiện cụ thể.

## 5. Nguyên tắc routing: prefix, next hop và bảng hiệu lực

Router quyết định đường đi chủ yếu dựa trên **longest-prefix match**: route có prefix dài hơn thường cụ thể hơn route khác và được ưu tiên cho cùng IP đích. Trong số các tuyến cùng prefix, giao thức/priority/metric/policy quyết định tuyến nào được dùng tùy nền tảng. Không nên giải thích mọi chọn route chỉ bằng “metric thấp nhất” nếu chưa kiểm tra nguồn route, routing table, VRF, policy và forwarding plane.

Giả sử site gateway có:

```text
10.24.8.0/24    directly connected via lan0
10.70.0.0/16    via VPN tunnel
10.70.2.0/24    via WAN/default  (route sai, cụ thể hơn)
0.0.0.0/0       via ISP next hop
```

Gói đến `10.70.2.20` sẽ khớp `10.70.2.0/24` dài hơn `10.70.0.0/16`, vì vậy có thể **không đi VPN** dù route `10.70.0.0/16` vẫn hiện diện. Chỉ “có route VPN” chưa đủ; phải kiểm tra **route đang được chọn cho IP đích thực tế**.

### 5.1. Ba loại route thường phải đối chiếu

| Route | Cần ở đâu? | Nếu thiếu hoặc sai |
| --- | --- | --- |
| Client → gateway và site → cloud prefix | Client LAN, router/site VPN gateway, firewall liên quan | Gói không vào VPN hoặc chọn ISP/blackhole |
| Cloud VPN attachment → subnet đích | Cloud routing domain/attachment, hub/transit route table nếu có | Tunnel nhận gói nhưng không chuyển tới subnet/VM |
| Cloud subnet → mạng nguồn LAN | Route table gắn subnet/đường ra của S; hub/attachment chiều ngược | Server trả lời sai hướng hoặc không có đường về |

Trong kiến trúc cloud, route ở **subnet của VM** thường quyết định **egress** của phản hồi từ VM, còn route ở hub/VPN attachment điều khiển việc chuyển gói qua kết nối liên mạng. Tùy sản phẩm, đường inbound tới VM có thể dựa trên route table/attachment riêng; không giả định một route table duy nhất kiểm soát hai chiều.

### 5.2. BGP không đồng nghĩa route được sử dụng

Với VPN định tuyến động, cần kiểm tra từng tầng:

1. BGP session có `Established` không; peer IP/ASN và thời điểm flap.
2. Site có **advertise** prefix LAN `10.24.8.0/24` và có **receive** prefix cloud `10.70.0.0/16` không?
3. Prefix có bị route-map/filter/prefix-list, max-prefix, cộng đồng hoặc policy cloud từ chối không?
4. Route đã vào **routing information base** chưa, có là best path không, đã vào **forwarding information base** chưa?
5. Nếu có hai tunnel, next hop nào đang active? Khi failover, forwarding có đổi đúng chiều cả đi và về không?

Ví dụ: BGP lên với ba prefix khác nhưng `10.24.8.0/24` bị filter. Tunnel vẫn up, các subnet cũ hoạt động, còn subnet LAN mới không nhận được phản hồi. Kết quả phù hợp với lỗi **route propagation/advertisement cho prefix mới**, không phải mặc định lỗi IKE.

### 5.3. Policy routing và route được chọn theo nguồn

Trên Linux, `ip route get 10.70.2.20` chạy **trên gateway** mô phỏng luồng do gateway tự tạo. Luồng transit từ `10.24.8.42` có thể bị ảnh hưởng bởi `ip rule` theo source, mark, interface vào hoặc VRF. Vì vậy nên mô phỏng thêm bối cảnh ingress khi phù hợp, rồi xác nhận bằng gói thật ở hai phía:

```bash
# Đọc route/policy trên Linux site gateway, không sửa
ip -4 rule show
ip -4 route show table all

# Dự đoán route khi chính gateway phát gói
ip -4 route get 10.70.2.20

# Mô phỏng lookup cho gói nhận từ client trên lan0
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0
```

`ip route get` trả quyết định kernel theo các giá trị giả định đầu vào, **không gửi gói thật**, không chứng minh firewall/tunnel/cloud policy hoạt động. Với fwmark/VRF/namespace hoặc tunnel có xử lý ngoài bảng route thông thường, phải bổ sung ngữ cảnh liên quan.

## 6. Kiểm tra client: luồng có đến đúng site gateway chưa?

Một lỗi tưởng do VPN thực tế có thể bắt đầu từ source. Trên client Linux:

```bash
ip -br addr
ip -4 route show
ip -4 route get 10.70.2.20
ip neigh

# Giả sử hostname nội bộ đã được cấu hình, tra A/AAAA
getent ahosts app.internal.example
```

Trên Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
Get-DnsClientServerAddress
Resolve-DnsName app.internal.example -Type A
Resolve-DnsName app.internal.example -Type AAAA
Test-NetConnection 10.70.2.20 -Port 443
```

Xem: client đã có prefix phù hợp, default gateway hoặc route riêng tới cloud chưa; đường ra có chuyển qua **VPN trên chính laptop** hoặc proxy không; DNS đã trả private IP đúng vùng hay địa chỉ public/CDN? Các tuyến hiện diện trên client có thể do VPN client, policy công ty hoặc adapter ảo, chứ không nhất thiết đi qua site gateway mà bạn đang điều tra.

**Giới hạn kiểm tra:** ping gateway lỗi không đủ kết luận link down vì ICMP có thể bị lọc. `Test-NetConnection -Port 443` thành công xác nhận TCP đến điểm được thử, chưa chứng minh TLS hay HTTP. Nếu cloud app chỉ nhận qua load balancer hoặc TLS termination proxy, phải xác định peer thực tế để chọn đúng đích.

### 6.1. Phân biệt DNS private với routing

Split-horizon DNS/private DNS zone có thể trả `10.70.2.20` khi hỏi từ resolver doanh nghiệp nhưng trả public IP khác từ mạng ngoài. Nếu máy C dùng resolver sai, có thể gửi request ra ISP dù VPN route đúng với `10.70.0.0/16`.

Ghi cả hostname, địa chỉ DNS server và A/AAAA, kiểm tra proxy/DoH của ứng dụng. Để **tách DNS khỏi đường tới một IP cloud đã biết hợp lệ**, dùng curl với hostname vẫn được giữ cho HTTP Host và TLS SNI:

```bash
# Chỉ chạy với IP backend/ingress thực sự được phép và hỗ trợ hostname này
curl -v --connect-timeout 3 --max-time 12 \
  --resolve app.internal.example:443:10.70.2.20 \
  'https://app.internal.example/health'
```

`--resolve` tạo ánh xạ tên tạm cho chính phiên curl, **không sửa DNS toàn hệ thống**. Với HTTP proxy, kết nối có thể thực sự đi tới proxy và phép thử có thể không ép IP upstream như bạn dự định; cần xem `curl -v`/proxy log. Gọi thẳng IP bằng URL `https://10.70.2.20/` có thể làm SNI/kiểm tra hostname khác, vì vậy không hoàn toàn tương đương.

## 7. Kiểm tra site gateway và đường hầm VPN

Đây là lớp thường có các hiện tượng “VPN vẫn up nhưng chỉ một subnet hỏng”. Thu ảnh chụp cấu hình/telemetry **trước khi thay đổi**:

- LAN interface, ingress VLAN, trạng thái IP forwarding, route/policy và route tới `10.70.2.20` cho nguồn C.
- Tunnel endpoint, loại VPN (IPsec route-based/policy-based, WireGuard, SSL/application VPN), phase/SA trạng thái, selectors/allowed prefixes.
- Firewall forward/zone, ACL theo nguồn–đích, địa chỉ sau NAT nếu có.
- BGP neighbor, prefix advertised/received/installed, quyết định route active của hai tunnel nếu HA.
- Tunnel error/rekey, DPD/keepalive, packet/byte counters theo chiều, timestamp và log drop; lưu counter **delta** nếu cần.
- Public underlay tới outer peer, routing qua ISP, UDP/TCP/protocol được phép theo VPN thực tế.

### 7.1. Linux: công cụ đọc trạng thái cơ bản

```bash
# IPv4 forwarding trong đúng namespace/router
sysctl net.ipv4.ip_forward

# Địa chỉ, interface, route và policy
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0

# Nếu là Linux IPsec XFRM, xem state và policy (cần quyền phù hợp)
sudo ip xfrm state
sudo ip xfrm policy

# Nếu thiết bị dùng WireGuard, cần gói công cụ wg và quyền thích hợp
sudo wg show
```

Với strongSwan dùng `swanctl`, có thể xem SA bằng `swanctl --list-sas` nếu công cụ hiện diện và có quyền. Với thiết bị mạng chuyên dụng/cloud managed VPN, hãy dùng CLI/API/telemetry **đúng nhà cung cấp**; không suy một bản Linux `ip xfrm` trống là cloud VPN down. Trên một số gateway có offload phần cứng, kernel counters có thể không phản ánh toàn bộ gói.

`ip_forward = 1` chỉ chứng minh kernel cho phép forwarding IPv4 thông thường trong namespace đang xem; chưa chứng minh route hay firewall cho luồng qua. Với IPsec **policy-based**, gói có thể được xử lý bằng selector/XFRM ngay cả khi không có interface tunnel dễ thấy; không mặc định đường `ip route` phải trỏ tới `vti0`.

### 7.2. Đường outer VPN khác với luồng inner

Một tunnel IPsec có thể dùng:

- **IKE**: thường UDP/500 cho điều khiển thiết lập SA.
- **NAT-T**: thường UDP/4500 khi đóng gói ESP qua UDP.
- **ESP**: IP protocol 50 khi không có đóng gói NAT-T, tùy cấu hình và đường đi.

WireGuard thường dùng UDP với cổng **do quản trị viên cấu hình** (ví dụ 51820 trong một số môi trường), không mặc định mọi peer đều dùng cổng đó. Dữ liệu **inner** trong tunnel vẫn là IP nguồn `10.24.8.42` và IP đích `10.70.2.20` nếu không NAT ở bên trong; trên underlay, pcap có thể chỉ thấy gói **outer** giữa hai public VPN peers.

Vì vậy, log “UDP/4500 tới peer hoạt động” chỉ nói được một phần underlay; chưa xác nhận một subnet inner có đi qua tunnel. Muốn xác minh, đối chiếu **SA/selector, route, counter và pcap** tại hai đầu phù hợp.

### 7.3. Firewall và NAT phía site

| Trường hợp | Điều cần kiểm |
| --- | --- |
| LAN → VPN bị chặn trên site | Forward policy/zone/ACL theo nguồn `10.24.8.0/24`, đích `10.70.0.0/16`, cổng và trạng thái |
| Firewall cho chiều đi, chiều về bị chặn | State tracking, reverse rule, policy theo interface, routing bất đối xứng |
| Cơ chế SNAT áp dụng ngoài ý muốn | Source khi vào tunnel đã đổi thành IP khác, cloud SG/route không dự tính |
| VPN policy-based không mang prefix mới | Traffic selectors/local–remote network list không bao gồm subnet mới |
| Route-based VPN up nhưng route tới cloud đi WAN | More-specific route, policy route, tunnel metric/health check |
| Đường underlay reach peer, inner tunnel lỗi | SA/selector, route, key/rekey, MTU, policy/firewall inner, dataplane counters |

**Không tự thêm SNAT để “sửa VPN”.** Nếu hai phía dùng dải địa chỉ không trùng nhau và có route hai chiều, mô hình routed VPN có thể hoạt động **không NAT**, giữ được IP nguồn phục vụ ACL/audit. Khi NAT cần thiết theo thiết kế (ví dụ dải địa chỉ chồng lấn), phải ghi cụ thể nguồn/đích trước–sau và xây route/ACL nhất quán.

## 8. Kiểm tra cloud: attachment, route table và chính sách

Trong cloud, việc có VPN connection/peering/attachment ở trạng thái available không đảm bảo một VM trong subnet có đường tới site LAN. Tên tài nguyên tùy nền tảng (VPC, VNet, transit gateway, virtual network gateway, hub), nhưng các câu hỏi kỹ thuật giống nhau:

1. **Đường vào:** cloud VPN attachment/hub có nhận route cho prefix site `10.24.8.0/24` không? Route propagation/association vào bảng thích hợp đã bật và không bị filter/blackhole chưa?
2. **Đường tới đích:** từ VPN attachment/hub, có route tới `10.70.2.0/24` và gắn đúng VPC/VNet/subnet chứa S không?
3. **Đường về:** route table hiệu lực **gắn với subnet của S** có route `10.24.8.0/24` về VPN/hub/attachment đúng không? Có route cụ thể hơn trỏ nơi khác không?
4. **Chính sách cloud:** security group/NSG, subnet ACL/NACL, cloud firewall và route qua appliance cho phép **đúng source, destination, port và cả phản hồi** chưa?
5. **Máy đích:** host firewall, service listener, IP bind, route local, gateway của VM, trạng thái instance và log ứng dụng có khớp không?
6. **Theo dõi:** VPC/VNet flow logs, gateway route diagnostics, tunnel counters, firewall deny logs và server logs có đủ chỉ ra vị trí dừng không?

### 8.1. Không lẫn route table với security rules

| Thành phần | Câu hỏi phải trả lời | Nếu sai |
| --- | --- | --- |
| VPC/VNet subnet route table | Từ VM ở subnet này, gói tới `10.24.8.42` được gửi cho target nào? | Phản hồi chọn NAT gateway/Internet/default hoặc blackhole thay vì VPN |
| VPN/hub/transit route table | Packet vào/ra attachment nào, có propagation và association đúng? | VPN up nhưng hub không nối được đúng VPC/subnet |
| Security group / NSG | Inbound TCP/443 từ prefix nào; outbound/return policy ra sao? | Packet tới cloud nhưng không được chuyển tới app theo chính sách |
| Subnet ACL/NACL | Stateless hay stateful, rule order và ephemeral return port theo provider? | SYN qua nhưng SYN-ACK hoặc data return bị lọc |
| Host firewall | OS có cho TCP/443 và reply ra không? | Cloud rule accept nhưng VM vẫn không nhận/xử lý yêu cầu |
| Service / load balancer | Listener, health, target group và backend thực tế nào? | Có TCP tới edge nhưng backend khác lỗi |

**Chi tiết nhà cung cấp:** ví dụ ở AWS, security group hoạt động theo connection tracking/stateful, còn network ACL theo rule stateless và cần quan tâm cả chiều trả lời/cổng ephemeral. Các cloud khác có mô hình NSG/firewall khác; không áp các quy tắc AWS một cách máy móc lên mọi nền tảng. Khi chẩn đoán, luôn xem **effective rules/routes** của tài nguyên được gắn với VM hoặc subnet thực tế.

Một đường truyền thành công tới **VM A trong cùng VPC** không chứng minh route và rule tới **VM S trong subnet khác** đã đúng. Có thể hai subnet gắn route table hoặc security policy khác nhau.

### 8.2. Flow logs cho biết gì?

Flow log có thể ghi tuple nguồn–đích–cổng, giao thức, accept/reject, interface/ENI hoặc subnet, thời gian và số byte/gói; các trường cụ thể khác nhau theo cloud và cấu hình.

- **ACCEPT** có thể chỉ ra flow được phép ở điểm thu theo policy, **không tự chứng minh** process nhận request, TLS thành công hay HTTP `200`.
- **REJECT/DENY** tại một vị trí có giá trị khoanh vùng; phải xác minh đúng source sau NAT, IP đích, port và thời gian.
- **Không có bản ghi** chưa chứng minh packet không tới: log có thể bị sample, aggregate, giới hạn thông tin, chậm xuất hiện, không bật ở đúng interface hoặc bị lọc ở tầng trước.
- Log từ instance, gateway, cloud firewall và VPN tunnel phải đối chiếu theo **timestamp và tuple trước/sau NAT**. Khi có load balancer hoặc proxy, nguồn IP mà backend nhìn thấy có thể là địa chỉ proxy.

### 8.3. Kiểm tra trạng thái thật từ máy S

Trên một VM Linux được phép:

```bash
ip -br addr
ip -4 route show
ip -4 rule show

# Phản hồi tới client LAN sẽ dùng đường nào?
ip -4 route get 10.24.8.42

# Dịch vụ có listener trên TCP/443 không? Chạy với quyền phù hợp
ss -lnt
```

`ip route get` trên VM cho thấy quyết định kernel của VM; trong cloud, network fabric còn áp dụng route table và policy bên ngoài VM. Đừng chỉ thấy VM có default route rồi kết luận cloud subnet sẽ đưa phản hồi về VPN. `ss -lnt` thấy listener chưa bảo đảm TLS, Host/SNI hoặc ứng dụng trả kết quả mong đợi.

## 9. Chọn điểm đo đa vị trí có mục đích

Mục đích không phải đo ở càng nhiều nơi càng tốt mà là đặt **hai điểm đo ở hai phía ranh giới nghi vấn**.

| Điểm quan sát | Phép đo có ích | Khi nào chuyển sang điểm kế? |
| --- | --- | --- |
| **A. Client LAN** | IP nguồn, DNS, route, TCP/443, curl TLS/HTTP | Khi gói đã chọn đúng site gateway nhưng dịch vụ không phản hồi |
| **B. Site gateway, LAN ingress** | SYN từ `10.24.8.42` tới `10.70.2.20` có vào không? | Nếu có, kiểm tra route/firewall/tunnel egress |
| **C. Site VPN inner egress** | Packet inner đã được chọn vào tunnel, SA/encap counter tăng đúng thời điểm chưa? | Nếu có, kiểm tra cloud tunnel receive |
| **D. Cloud VPN/hub ingress** | Đã nhận/giải mã inner packet cho prefix đó chưa; route tới subnet nào? | Nếu có, xem route table/flow log cloud |
| **E. Cloud subnet/VM S** | VM có nhận SYN, gửi SYN-ACK và listener hoạt động không? | Nếu VM thấy request, điều tra return path hoặc ứng dụng |
| **F. Đường về S → C** | Route subnet/hub/site và NAT state có khớp; SYN-ACK xuất hiện ở đâu? | Khoanh đúng chiều và đoạn phản hồi bị mất |

### Ma trận thử nghiệm 2 chiều

| Nguồn thử | Đích S: `10.70.2.20:443` | Đích T: dịch vụ khác cùng cloud region | Diễn giải sơ bộ |
| --- | --- | --- | --- |
| C tại LAN `10.24.8.0/24` | Timeout | Thành công | Có thể đặc hiệu theo subnet/backend/ACL/route hoặc IP đích |
| Client tại LAN khác `10.24.9.0/24` | Thành công | Thành công | Nghi khác prefix nguồn, route propagation, policy hoặc NAT |
| VM cùng subnet cloud với S | Thành công | Thành công | Listener và đường nội bộ tới S có thể hoạt động |

Đây là dữ liệu **giả định**. Vì các nguồn có thể dùng địa chỉ egress sau NAT khác nhau, phải kiểm tra **đích thật và source thật** trước khi suy luận. Kết quả nội bộ VM → S thành công không chứng minh VPN hoạt động; kết quả C → T thành công chứng minh **một luồng khác**, không toàn bộ dải cloud.

## 10. Bộ lệnh xác minh theo từng lớp

Các lệnh sau là **ví dụ đọc trạng thái hoặc gọi dịch vụ được phép**, không thay đổi cấu hình mạng. Thay interface, IP và tên dịch vụ bằng dữ liệu lab.

### 10.1. Kiểm tra định tuyến và dịch vụ từ client

Trên Linux:

```bash
ip -4 route get 10.70.2.20

# Nếu có traceroute và hệ thống cho phép kiểu probe tương ứng
traceroute -T -p 443 10.70.2.20

# Đo HTTP/TLS, ghi cả IP peer và thời gian tích lũy
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://app.internal.example/health'
```

Trên Windows:

```powershell
Get-NetRoute -AddressFamily IPv4 | Sort-Object DestinationPrefix, RouteMetric
Test-NetConnection 10.70.2.20 -Port 443
tracert 10.70.2.20

curl.exe -v --connect-timeout 3 --max-time 12 https://app.internal.example/health
```

`traceroute -T` (nếu bản công cụ hỗ trợ) dùng probe TCP đến cổng 443, còn `tracert` Windows mặc định dựa trên ICMP. Mỗi kiểu probe có thể đi đường hoặc chịu ACL khác. Đặc biệt, tunnel có thể che các hop bên trong, và `*` không phải bằng chứng gói ứng dụng bị drop ở hop đó.

Các biến thời gian curl là **mốc tích lũy** từ khi bắt đầu yêu cầu, không phải thời gian từng bước có thể cộng trực tiếp. `http=000` nghĩa là không ghi nhận HTTP status, cần xem stderr/mã thoát để phân biệt DNS, TCP, TLS và timeout. Dùng `curl.exe` trong Windows PowerShell để tránh alias `curl` trên các bản PowerShell cũ.

### 10.2. Kiểm tra tunnel inner/outer và route phía site

Với Linux route-based VPN giả định interface `vti0`:

```bash
# Chỉ các route/counter liên quan, không bật/tắt interface
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0
ip -s link show dev lan0
ip -s link show dev vti0
ip -s link show dev wan0

# Nếu dùng strongSwan/swanctl và có quyền
sudo swanctl --list-sas

# Nếu dùng BGP daemon FRRouting, xem bằng vtysh khi đã được cấp quyền
vtysh -c 'show bgp summary'
vtysh -c 'show bgp ipv4 unicast 10.70.0.0/16'
```

**Cú pháp phụ thuộc công cụ:** `vti0` chỉ tồn tại trong một số route-based VPN; `swanctl` và `vtysh` có thể không được cài. BGP route theo prefix cụ thể và lệnh hỗ trợ tùy FRR/version. Nếu không có chúng, dùng API/CLI quản trị chính thức của gateway hiện có. Đừng đọc `vti0` không tồn tại thành kết luận “IPsec hỏng”.

### 10.3. Bắt cùng một luồng ở các ranh giới

Trên gateway Linux được phép bắt gói:

```bash
# Terminal 1: frame/inner packet từ client đi vào LAN
sudo tcpdump -i lan0 -nn -s 0 -w site-lan.pcap \
  'host 10.24.8.42 and host 10.70.2.20 and tcp port 443'

# Terminal 2: với route-based tunnel có interface inner
sudo tcpdump -i vti0 -nn -s 0 -w site-tunnel-inner.pcap \
  'host 10.70.2.20 and tcp port 443'

# Terminal 3: underlay tới VPN peer (ví dụ peer public), outer traffic
sudo tcpdump -i wan0 -nn -s 0 -w site-vpn-outer.pcap \
  'host 198.51.100.10 and (udp port 500 or udp port 4500 or proto 50)'
```

Chạy các bản bắt **đồng thời trong một cửa sổ tái hiện ngắn**, dừng bằng Ctrl+C sau khi thu đủ. Filter outer ví dụ theo IPsec IKE/NAT-T/ESP, **không áp** cho VPN khác như WireGuard. Nếu có NAT, tuple ở inner LAN và tunnel/cloud có thể khác; nếu policy-based IPsec không có `vti0`, cần chọn điểm quan sát kernel/SA/đầu tunnel phù hợp.

Lưu ý interface và cơ chế offload có thể khiến bản bắt ở host không có gói rõ như kỳ vọng. Nếu capture không thấy SYN, xem lại interface, filter, NAT, policy routing và phạm vi capture trước khi khẳng định gói bị drop.

Trong Wireshark, dùng **display filter**:

```text
ip.addr == 10.24.8.42 && ip.addr == 10.70.2.20
tcp.port == 443 && ip.addr == 10.70.2.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmp
esp
isakmp
```

Bộ lọc Wireshark khác cú pháp **capture filter** BPF của `tcpdump`. Sau NAT hoặc khi bắt underlay, phải sử dụng địa chỉ của **điểm đo đó**. `esp` và `isakmp` có thể không hiển thị toàn bộ nội dung nếu đã được mã hóa, hoặc VPN dùng UDP encapsulation/dạng khác.

### 10.4. Đối chiếu log thay cho đoán đường

| Nguồn log | Các trường nên tìm | Giới hạn |
| --- | --- | --- |
| Site firewall | Source/dest trước–sau NAT, port, interface, rule/allow/deny, bytes | Counter tổng có thể chứa nhiều flow |
| VPN gateway | SA/tunnel ID, peer, traffic selector, encap/decap bytes, rekey, DPD, failover | Tunnel status không đồng nghĩa đúng luồng |
| BGP/router | Adjacent peer, prefix advertised/received, route best/installed, withdrawal | Control plane route chưa chắc data plane |
| Cloud VPN/hub | Attachment, effective/propagated route, tunnel metrics, error/log | Thông tin theo sản phẩm và có thể chậm |
| Cloud subnet/ENI flow logs | IP nguồn/đích, protocol, port, allow/reject, thời gian | Có thể sample/aggregate và không cho biết L7 |
| Server S | Firewall, listener, TCP resets, TLS, HTTP status, request ID | Không ghi request không đủ chứng minh gói chưa tới VM |

**Ghép luồng bằng timestamp, IP/port/giao thức và correlation ID khi có.** IP được SNAT ở site hoặc proxy trong cloud có thể khiến log server thấy nguồn khác client ban đầu. Nếu proxy nhận request rồi tạo kết nối upstream khác, phải theo dõi **hai kết nối liên quan**, không dùng chung một 5-tuple tưởng tượng.

## 11. Phân biệt mất đường đi với mất đường về

Thực hành đọc pcap/log theo các tình huống sau:

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42
    participant V as Site VPN gateway
    participant G as Cloud VPN / routing
    participant S as Server 10.70.2.20
    C->>V: TCP SYN :443
    V->>G: Inner SYN qua tunnel
    G->>S: TCP SYN tới subnet S
    S-->>G: TCP SYN-ACK về source
    G-->>V: Reply qua cloud route và tunnel
    V-->>C: SYN-ACK về LAN
    C->>S: ACK, rồi TLS/HTTP qua cùng tuyến
```

| Ranh giới cuối có bằng chứng | Diễn giải có giới hạn | Cần kiểm tiếp |
| --- | --- | --- |
| Client gửi SYN, site LAN không thấy | Chưa xác nhận gói đến site gateway | Client route, ARP/VLAN, VPN trên client, capture |
| Site LAN thấy SYN, tunnel inner không thấy | Gói có thể bị lọc hoặc chọn đường khác trước tunnel | Route lookup cho nguồn, FORWARD rule, NAT/selectors, alternate interface |
| Site tunnel gửi, cloud VPN không thấy inner | Chưa chứng minh cloud nhận/giải mã | Underlay reach peer, SA/selectors, tunnel counters ở hai phía, MTU |
| Cloud VPN nhận, VM không thấy SYN | Sự cố có thể nằm trong cloud routing/security/attachment hoặc điểm bắt | Route table hub/subnet, cloud firewall/flow log, VM capture |
| VM thấy SYN, phát SYN-ACK, site không nhận | Nghi đường phản hồi: cloud subnet return route, NAT, tunnel, policy | Cloud egress/hub/SA counter, pcap hai chiều |
| Site nhận SYN-ACK, client không thấy | Phản hồi đã qua VPN tới site, chưa hoàn tất về LAN | Site FORWARD, NAT state, route LAN, firewall, VLAN |
| Client đã bắt tay TCP nhưng TLS/HTTP lỗi | TCP cho luồng thử đã đi hai chiều | TLS SNI/cert, HTTP Host, proxy, ứng dụng và log |

**Quan trọng:** việc VM thấy SYN chỉ xác nhận packet đã tới điểm capture của VM. Nếu VM không thấy SYN, có thể do cloud firewall chặn **trước** VM, nhưng cũng có thể capture thiếu, policy lọc sai hoặc IP đích thực tế không phải VM đó. Cần thêm log cloud để gán nguyên nhân.

## 12. Lỗi route chiều về: ví dụ có số liệu

**Bối cảnh giả định:** C (`10.24.8.42`) gửi SYN tới `10.70.2.20:443`, site VPN có route `10.70.0.0/16` qua tunnel và cloud nhận được packet. VM S nhìn thấy:

```text
09:21:13.220  10.24.8.42:53120 -> 10.70.2.20:443 SYN
09:21:13.221  10.70.2.20:443 -> 10.24.8.42:53120 SYN,ACK
```

Tuy nhiên, route table gắn với subnet `10.70.2.0/24` **không có route** tới `10.24.8.0/24` qua VPN/hub; thay vào đó chọn tuyến khác không phù hợp. Site gateway không nhìn thấy SYN-ACK trong tunnel.

**Kết luận có cơ sở:** chiều đi từ site đến VM đã thành công ít nhất đến điểm đo của S; phản hồi rời VM nhưng chưa có bằng chứng tới site. Sự thiếu/khác target của **route chiều về ở cloud** là giả thuyết mạnh, cần xác minh effective route table và egress flow log. Không quy lỗi cho TLS hoặc DNS vì TCP chưa hoàn tất.

Khi người phụ trách cloud cấu hình lại route theo thiết kế, cần thử lại **từ C**, quan sát SYN/SYN-ACK hai phía và xác nhận HTTPS trả kết quả dự kiến. Một lần `curl` từ VM S tới chính S thành công không thay thế phép thử này.

## 13. CIDR chồng lấn và NAT: nguyên nhân đặc biệt khó thấy

Giả sử LAN mới dùng `10.70.8.0/24` trong khi cloud đã có VPC/VNet `10.70.0.0/16`. Với longest-prefix match, nhiều thiết bị sẽ coi đích `10.70.8.x` thuộc một mạng cục bộ hoặc route nội bộ cụ thể thay vì VPN. Các kết nối liên mạng cũng có thể từ chối/không quảng bá prefix chồng lấn theo chính sách nền tảng.

**Dấu hiệu:** tunnel vẫn up; các subnet không trùng CIDR hoạt động, subnet bị trùng không. Trên site hoặc cloud, route tới địa chỉ tranh chấp chọn đường bất ngờ. Cùng một IP có thể chỉ hai máy khác nhau ở hai nơi.

Hướng xử lý kiến trúc thường là:

1. **Đổi dải địa chỉ một phía** để không chồng lấn; về lâu dài thường dễ quản trị hơn và giữ định tuyến end-to-end.
2. **NAT có phạm vi rõ ràng** ở một hoặc hai biên khi không thể đổi dải ngay: dùng subnet dịch riêng, map source/destination và định tuyến nhất quán; phải quản lý ánh xạ hai chiều, ACL, log và DNS.
3. **Đưa dịch vụ sau proxy/load balancer** hoặc công bố endpoint riêng, tùy kiến trúc, để tránh phải định tuyến toàn bộ không gian IP trùng nhau.

Không tự thêm route `10.70.0.0/16` rồi kỳ vọng nó thắng một route `10.70.8.0/24` cụ thể hơn ở cùng bảng. Cũng không tự SNAT cả mạng site để “làm cho chạy” khi yêu cầu audit/ACL dựa IP nguồn thật chưa được xem xét.

### NAT và điểm đo

| Điểm quan sát | IP nguồn:port | IP đích:port |
| --- | --- | --- |
| Client/site LAN trước NAT | `10.24.8.42:53120` | `10.70.2.20:443` |
| Trong tunnel sau SNAT giả định | `172.31.255.1:60020` | `10.70.2.20:443` |
| Cloud VM thấy | `172.31.255.1:60020` | `10.70.2.20:443` |
| Phản hồi về site trước dịch ngược | `10.70.2.20:443` | `172.31.255.1:60020` |

Địa chỉ `172.31.255.1` chỉ minh họa NAT trong topology này; thực tế có thể dùng pool riêng, source NAT khác hoặc **không NAT**. Port sau NAT có thể đổi hoặc giữ nguyên. Khi phân tích, ghép bằng state/flow ID, timestamp, tuple và log gateway; không kết luận packet “biến mất” chỉ vì IP nguồn đã đổi.

## 14. MTU, MSS và PMTUD: khi ping được nhưng HTTPS treo

VPN thêm các header đóng gói (IPsec ESP/UDP NAT-T, WireGuard/UDP hoặc overlay) nên **MTU hữu dụng bên trong tunnel có thể nhỏ hơn MTU của đường underlay**. Nếu thiết bị chặn thông điệp Path MTU Discovery, các gói nhỏ như SYN hoặc DNS có thể thành công trong khi payload TLS/HTTP lớn bị mất hoặc phải truyền lại.

Các biểu hiện thường gặp:

- Ping với payload nhỏ thành công nhưng tải file, HTTPS response lớn hoặc TLS handshake có certificate chain dài lại treo.
- TCP SYN/SYN-ACK thành công, sau đó thấy retransmission nhiều lần ở segment có kích thước lớn.
- Luồng từ mạng khác hoặc theo tunnel failover hoạt động vì MTU đường đó khác.
- Có ICMP IPv4 **Fragmentation Needed** hoặc ICMPv6 **Packet Too Big** ở một số điểm đo, hoặc không thấy chúng khi đáng lẽ phải có.

**Kiểm tra có kiểm soát**:

```bash
# Linux: tracepath có thể cung cấp chỉ báo PMTU, nếu công cụ được cài
tracepath 10.70.2.20

# IPv4 probe với DF và kích thước payload minh họa; chỉ chạy khi được phép
ping -M do -s 1200 -c 3 10.70.2.20
```

`ping -M do`/`-s` có thể không có trên mọi nền tảng; nó thử ICMP với DF cho kích thước dữ liệu chỉ định, **không** trực tiếp mô phỏng TCP hay xác định MTU chính xác khi ICMP bị chặn. Với IPv4, tổng IP packet thường lớn hơn payload ping vì có header IP/ICMP (có thể có tùy chọn). Không dùng một giá trị “MSS 1360” như quy tắc chung cho mọi VPN: overhead thực tế phụ thuộc encapsulation, IPv4/IPv6, VLAN, crypto, offload và underlay.

Nếu nghi MTU black hole, phối hợp với chủ sở hữu mạng để xem interface MTU, tunnel overhead, TCP MSS clamping (nếu kiến trúc cần), PMTUD và firewall ICMP cần thiết. Chỉ thay MTU/MSS sau khi có bằng chứng và kế hoạch kiểm chứng; việc giảm bừa giá trị có thể che lỗi trong lúc làm giảm hiệu năng.

## 15. Tunnel HA, BGP failover và routing bất đối xứng

Nhiều site-to-site VPN có hai tunnel độc lập để dự phòng. Tunnel A có thể là đường chính, B dự phòng; nhà cung cấp có thể chọn đường theo route preference, AS-path, MED, static-route priority hoặc ECMP tùy hỗ trợ.

| Hiện tượng | Câu hỏi cần điều tra |
| --- | --- |
| Tunnel A down, B vẫn up nhưng C timeout | Prefix site/cloud đã được quảng bá qua B chưa? Site đã đổi next hop? Cloud return route đã chọn B chưa? |
| BGP Established trên cả A/B nhưng chỉ một chiều hoạt động | Có asymmetric routing, stateful firewall/NAT tại hai thiết bị khác nhau không? |
| Một số kết nối tốt, một số timeout | ECMP hash tới tunnel khác, endpoint/backend khác, route policy theo nguồn hoặc state thay đổi? |
| Lỗi sau khi thêm subnet LAN | Route filter/prefix list, cloud propagation/association, selector policy-based có bao gồm subnet mới chưa? |
| Lỗi vài phút khi rekey | SA lifetime, DPD, dead-peer/failover behavior, packet loss khi đổi SA và bảng route cập nhật? |

**Asymmetric routing** không tự động là lỗi: mạng định tuyến L3 thuần có thể cho chiều đi và về khác đường nếu các tuyến hợp lệ. Nó trở thành vấn đề khi firewall/NAT stateful, route anti-spoofing, policy hoặc tunnel SA chỉ cho lưu lượng theo một chiều/thiết bị. Cần ghi **đường thực** và state ở từng điểm, không ép định tuyến đối xứng chỉ vì hai hướng khác nhau.

Thao tác cố tình hạ tunnel, clear BGP hoặc xóa route có thể làm gián đoạn nhiều dịch vụ. Chỉ thử failover có kế hoạch trên lab hoặc hệ thống được cấp phép; ưu tiên trước hết là đọc log, prefix table, route selection và thời điểm chuyển tuyến.

## 16. IPv6 và môi trường đa giao thức

Khi LAN và cloud đều hỗ trợ IPv6, cần một đường logic tương tự cho `2001:db8::/32` **chỉ dùng để minh họa**:

- Client có IPv6 nguồn và prefix hợp lệ, default route IPv6/RA phù hợp không?
- Site/cloud VPN **có hỗ trợ chuyển tiếp IPv6** theo thiết kế không? Có định tuyến/advertise prefix v6 qua tunnel và cloud attachment không?
- IPv6 firewall/cloud policy và tuyến chiều về có đầy đủ không?
- Neighbor Discovery, ICMPv6 Packet Too Big và PMTUD có được cho phép đúng mức không?
- Ứng dụng chọn A hay AAAA, fallback IPv4/IPv6 có che lỗi hay làm thời gian chờ tăng không?

```bash
# Linux: tra route riêng cho v6, không suy từ IPv4
ip -6 addr show
ip -6 route show
ip -6 rule show

# Nếu hostname có AAAA và endpoint hỗ trợ, so hai họ địa chỉ
curl -4 -sS -o /dev/null -w 'v4=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 12 'https://app.internal.example/health'

curl -6 -sS -o /dev/null -w 'v6=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 12 'https://app.internal.example/health'
```

Nếu ứng dụng không công bố AAAA hoặc cloud VPN chỉ có đường IPv4, `curl -6` thất bại có thể là tình trạng **không được thiết kế hỗ trợ**, chưa phải lỗi vận hành. Đừng kết luận IPv6 khỏe từ IPv4 VPN up. IPv6 thường dùng định tuyến end-to-end; **không mặc định phải NAT66** để kết nối cloud.

## 17. Bộ tình huống chẩn đoán thực tế

### Tình huống A — VPN up, chỉ một subnet cloud bị lỗi

**Dữ liệu giả định:** subnet cloud `10.70.1.0/24` hoạt động; `10.70.2.0/24` timeout từ LAN. BGP đã nhận aggregate `10.70.0.0/16`. Route table của subnet `10.70.2.0/24` có route `10.24.8.0/24` sai target; subnet `10.70.1.0/24` có route đúng. VM ở `10.70.2.20` đã ghi SYN từ client và phát SYN-ACK.

**Kết luận:** chiều đi tới VM đã được chứng minh; khác biệt về **return route của subnet bị lỗi** là nghi vấn mạnh. Kiểm chứng bằng effective route và cloud egress/flow logs trước khi người quản trị sửa; thử lại từ C và xác nhận TCP/TLS/HTTP.

### Tình huống B — Subnet LAN mới chưa tới cloud

**Dữ liệu giả định:** LAN cũ `10.24.8.0/24` truy cập cloud được, LAN mới `10.24.9.0/24` thất bại. Tunnel và các dịch vụ cũ vẫn hoạt động. Site chưa advertise `10.24.9.0/24` qua BGP hoặc policy-based VPN chưa thêm selector cho subnet mới.

**Kết luận:** không có lý do khẳng định VPN hoàn toàn hỏng. Cần so prefix advertisement/filter và selectors, cloud nhận route nào, rồi xác nhận đường trả lời cho subnet mới. Nếu route đã có nhưng cloud SG chỉ cho nguồn cũ, điều tra chuyển sang policy.

### Tình huống C — Traffic bị SNAT ngoài ý muốn

**Dữ liệu giả định:** site dự kiến giữ source `10.24.8.42` nhưng firewall SNAT sang `192.0.2.2` trước khi xử lý tunnel. Cloud chỉ cho ingress từ `10.24.8.0/24` và log thấy request từ `192.0.2.2` bị từ chối.

**Kết luận:** khác biệt **source IP sau NAT** khớp dấu hiệu chặn theo chính sách; cần xem thứ tự NAT và mục tiêu thiết kế để người quản trị điều chỉnh. Không đơn giản mở toàn bộ cloud ingress; xác minh lại bằng log tuple và HTTPS thành công.

### Tình huống D — Chỉ payload lớn thất bại

**Dữ liệu giả định:** TCP handshake được, request nhỏ trả HTTP `200`, request có body/tải lớn bị treo. Tunnel có thêm encapsulation nhưng mạng chặn ICMP Fragmentation Needed; pcap có retransmission của các segment lớn.

**Kết luận:** **MTU/MSS/PMTUD** là giả thuyết đáng kiểm tra. So kích thước gói, overhead, DF, ICMP cần thiết và log tunnel; nếu cấu hình đã được điều chỉnh có kiểm soát, kiểm lại cả payload nhỏ/lớn và thông lượng. Không gán nguyên nhân chỉ từ một retransmission.

### Tình huống E — Failover khiến một chiều mất

**Dữ liệu giả định:** tunnel A fail, B lên; site chuyển route qua B, cloud vẫn gửi `10.24.8.0/24` qua attachment/tunnel A hoặc stateful NAT/firewall của A giữ state cũ. C timeout, các probe cloud nội bộ vẫn ổn.

**Kết luận:** cần xác nhận **cả chiều đi và chiều về sau failover**, BGP route installed, cloud attachment active và firewall state. Đừng chỉ nhìn biểu tượng tunnel B màu xanh.

### Tình huống F — DNS trả public IP thay vì IP cloud private

**Dữ liệu giả định:** C giải `app.internal.example` thành một IP public trong khi thiết kế private DNS phải trả `10.70.2.20`. Lệnh kết nối thẳng IP private theo hostname bằng `curl --resolve` thành công qua VPN.

**Kết luận:** có bằng chứng route/VPN tới private IP đang chạy cho phép thử cụ thể; lỗi phân giải DNS/split DNS là nghi vấn mạnh. Xem DNS resolver thực tế, VPN client DNS policy, record và cache. Không sửa route VPN để giải quyết một yêu cầu đã đi nhầm đích.

## 18. Những sai lầm thường gặp

| Suy luận hoặc thao tác sai | Vì sao chưa đủ căn cứ | Cách kiểm tra phù hợp |
| --- | --- | --- |
| “VPN up nên mạng thông” | SA/handshake chỉ một phần control plane | Route/selector/prefix, pcap inner và return path |
| “BGP Established nên prefix đã tới” | Prefix có thể bị filter hoặc không được cài best path | Advertised/received/installed routes và forwarding lookup |
| “Gateway ping VM được nên LAN cũng được” | Source và firewall/route khác luồng transit | Thử từ C, bắt LAN và tunnel |
| “Có route aggregate là đủ” | Route cụ thể hơn có thể thắng và trỏ sai | Longest-prefix lookup cho IP thực |
| “VM trong cloud tự gọi S được, nên VPN khỏe” | Phép thử không dùng site VPN | Kiểm từ site và tại attachment |
| “Chỉ cần thêm NAT” | Có thể che lỗi return route/ACL và ảnh hưởng IP nguồn thật | Kiểm route hai chiều và chính sách trước |
| “Không thấy packet trên WAN thì VPN không gửi” | Policy-based VPN, interface khác, filter, NAT/offload | Xác nhận interface/SA/counter và điểm capture |
| “Có flow log ACCEPT là HTTPS thành công” | Flow log có thể chỉ biết policy tại một điểm | Kiểm TLS/HTTP và server log/request ID |
| “Traceroute có dấu * là hop chặn ứng dụng” | ICMP/traceroute có thể bị lọc hoặc tunnel che hop | Kiểm đúng TCP port và pcap/log |
| “SYN đi qua tunnel là thành công” | SYN-ACK có thể không trở về | Ghép cả hai hướng và đúng tuple |
| “Tăng MTU cho nhanh” | Overhead và PMTUD có giới hạn vật lý/chính sách | Đo path MTU, điều kiện fragmentation và TCP |
| “Thử tất cả thay đổi cùng lúc” | Không còn chứng minh được yếu tố nào gây lỗi | Giữ baseline, thay một biến có kiểm soát |

## 19. Biên bản chẩn đoán và checklist bàn giao

Mỗi ca nên có một ma trận theo thứ tự hop, ghi **đã thấy**, **không thấy tại điểm đo** hay **chưa đo** thay vì một kết luận vội.

```text
Incident ID:
Khoảng thời gian (ISO 8601 + timezone):
Triệu chứng chính xác / phạm vi ảnh hưởng:
Nguồn C: site, VLAN, IP/prefix, source route, proxy/VPN client:
Đích: hostname, DNS resolver, IP thật, protocol/port, SNI/HTTP Host:
Network LAN prefix và cloud VPC/VNet/subnet prefix:
Site gateway: route selected, policy routing, firewall, NAT:
VPN type / tunnel peers / inner selectors / SA / BGP peers:
Prefix site advertised, cloud received/installed; prefix cloud reverse:
Cloud VPN attachment/hub route association & propagation:
Cloud subnet/VM effective return route:
Security rules: site firewall, cloud SG/NSG, NACL, host firewall:
Pcap ở client/site LAN: SYN/request seen? timestamp/tuple:
Pcap tunnel inner/outer: packet seen? before/after NAT:
Cloud ingress/flow logs: accepted/rejected? đúng interface?
VM pcap và app logs: SYN nhận, SYN-ACK gửi, TCP/TLS/HTTP:
Phản hồi cloud -> site -> client qua những điểm nào:
MTU/PMTUD/FEC/tunnel errors nếu liên quan:
Giả thuyết được hỗ trợ hoặc bị bác bỏ:
Giới hạn bằng chứng, điểm chưa đo, người có quyền xác minh:
Thay đổi được ủy quyền/rollback và thời điểm:
Đo lại từ đúng client C: DNS, TCP, TLS, HTTP, latency:
```

### Bảng quyết định nhanh

| Kết quả tại ranh giới | Điểm ưu tiên sau đó |
| --- | --- |
| C chọn sai IP/route | Client DNS, VPN client, split tunnel và route |
| Site LAN không nhận request | Client–gateway, VLAN, ARP, local route |
| Site nhận nhưng không đưa vào tunnel | Forwarding, policy route, firewall, selectors |
| Tunnel site gửi nhưng cloud không nhận | SA, underlay, peer, encapsulation, MTU |
| Cloud nhận nhưng VM không thấy | Hub/VPC route, subnet association, cloud firewall/flow log |
| VM trả lời nhưng site không thấy | Cloud return route, policy, tunnel, NAT state |
| Site thấy reply nhưng C không thấy | Site firewall/route LAN, NAT ngược, VLAN/client |
| TCP xong, TLS/HTTP lỗi | Certificate/SNI, proxy, auth, gateway/backend và log ứng dụng |

## 20. Bài thực hành và tự đánh giá

Thực hành trong lab cách ly hoặc hệ thống được cho phép. Không cố tình down tunnel, clear BGP, xóa route hoặc mở toàn bộ cloud firewall trong sản xuất để “xem có hết lỗi không”.

### Bài 1 — Nhận diện thiếu đường về

**Dữ kiện:** C gửi SYN tới S. Site gateway LAN và tunnel đều ghi SYN; VM S thấy SYN rồi phát SYN-ACK. Site không thấy SYN-ACK về. Cloud subnet route table gắn S không có route `10.24.8.0/24` tới VPN.

**Câu hỏi:** ở đâu đã được chứng minh thông? Ở đâu chưa? Cần bằng chứng nào trước khi sửa?

**Đáp án định hướng:** chiều C→S đã tới VM; chưa chứng minh chiều S→C về đến site. Kiểm tra effective return route, cloud egress/attachment flow log và pcap gần cloud VPN, sau đó người quản trị cập nhật route theo thiết kế và đo lại từ C.

### Bài 2 — Tunnel BGP up nhưng một subnet mới lỗi

**Dữ kiện:** `10.24.8.0/24` thông, `10.24.9.0/24` hỏng; BGP established và nhận `10.70.0.0/16`. Cloud không thấy prefix `10.24.9.0/24`.

**Câu hỏi:** vì sao BGP Established chưa đủ? Lệnh/khái niệm cần đối chiếu?

**Đáp án:** phải xem advertised/received/installed prefix và filter; kiểm tra route policy, prefix list, cloud propagation/attachment và selectors nếu policy-based IPsec. Cần bảo đảm cloud return path có prefix nguồn mới.

### Bài 3 — NAT thay đổi IP nguồn làm sai ACL

**Dữ kiện:** LAN ghi source `10.24.8.42`, cloud flow log ghi source `172.31.255.1`, rule chỉ allow `10.24.8.0/24`.

**Câu hỏi:** hành động đúng là mở tất cả ingress hay tìm nguyên nhân NAT?

**Đáp án:** đối chiếu SNAT và thiết kế đường private, kiểm tra cloud rule theo source thực tế và yêu cầu audit. Không mở toàn bộ ingress; chỉnh NAT hoặc policy theo quyết định của người có quyền, ghi lại tuple sau sửa.

### Bài 4 — Route dài hơn thắng route VPN

**Dữ kiện:** site gateway có `10.70.0.0/16` qua tunnel và `10.70.2.0/24` qua WAN. Client tới `10.70.2.20` bị timeout.

**Câu hỏi:** đường nào được chọn theo longest-prefix match và kiểm chứng ra sao?

**Đáp án:** route `/24` cụ thể hơn thường được chọn; dùng route lookup thực tế cho IP `10.70.2.20` và ngữ cảnh source/ingress, kiểm pcap egress và policy. Không khẳng định chỉ từ việc có route `/16` trong bảng.

### Bài 5 — Chỉ tải lớn lỗi

**Dữ kiện:** TCP SYN hoàn tất, request nhỏ tốt; body lớn treo sau IPsec encapsulation. Traceroute có vài dấu `*`.

**Câu hỏi:** giả thuyết nào cần kiểm tra và vì sao dấu `*` không đủ để kết luận?

**Đáp án:** kiểm path MTU/MSS, PMTUD, ICMP Fragmentation Needed/Packet Too Big, đường underlay và retransmission; traceroute probes có thể bị hạn chế hoặc tunnel che hop. Ghi kích thước gói và log/tunnel overhead trước thay đổi.

### Bài 6 — Phân biệt lỗi DNS với route VPN

**Dữ kiện:** hostname private trả IP public cho C, nhưng thử `curl --resolve` tới `10.70.2.20` đúng Host/SNI thành công qua VPN.

**Câu hỏi:** điều nào được chứng minh và cần kiểm tra gì?

**Đáp án:** private IP/port/TLS/HTTP hoạt động trong phép thử đã chỉ định; phân giải hoặc chọn IP mặc định của ứng dụng khác. Xem resolver, split DNS, private zone, cache, proxy/DoH và xác nhận DNS trả đúng IP khi thử không ghim `--resolve`.

### Bài 7 — Failover chưa đủ hai chiều

**Dữ kiện:** site chuyển qua tunnel B; cloud return route vẫn hướng A. Các phép ping từ gateway cloud tới gateway site vẫn thành công một phần.

**Câu hỏi:** phải xác minh những gì trước khi gọi sự cố đã phục hồi?

**Đáp án:** best route/forwarding cả site và cloud, prefix BGP hai chiều, stateful NAT/firewall, pcap inner đi/về cho luồng C→S và phản hồi HTTPS tại C; ping control plane không thay thế end-to-end.

### Câu hỏi tự kiểm tra nhanh

1. **Tunnel up có đồng nghĩa prefix cloud đã được cài vào route table?** Không. Cần route/selector/propagation và lựa chọn forwarding.
2. **Cloud VM có địa chỉ `10.70.2.20` nhưng thiếu route tới LAN thì request có thể tới VM không?** Có thể tới VM nhưng phản hồi không trở về đúng tuyến.
3. **Route `10.70.2.0/24` và `10.70.0.0/16` cùng khớp IP `10.70.2.20`; cái nào ưu tiên?** Thường là `/24` theo longest-prefix match nếu cùng ngữ cảnh routing.
4. **Flow log ACCEPT chứng minh HTTP `200`?** Không. Cần xem TCP/TLS/HTTP và app log.
5. **VPN không dùng NAT có hoạt động được không?** Có, nếu route và chính sách hai chiều đầy đủ, CIDR không chồng lấn và thiết kế cho phép.
6. **IPv4 VPN chạy nghĩa là IPv6 cũng chạy?** Không. Hai họ địa chỉ cần prefix, forwarding, route, policy riêng theo khả năng VPN.
7. **Gói rời site tunnel rồi không thấy cloud VM có chắc tunnel rớt không?** Chưa. Cần xác minh cloud nhận/giải mã, cloud route/ACL và điểm capture.

## 21. Tiêu chí hoàn thành

Một ca điều tra **chuyển tiếp giữa mạng nội bộ, VPN và mạng đám mây** đủ chất lượng khi có:

- **Luồng mục tiêu cụ thể:** source IP thực tế, subnet, destination IP/hostname, giao thức/cổng, giờ lỗi và điểm đo.
- **Đường đi và đường về:** route/policy ở client/site, trạng thái tunnel/selectors/BGP, route attachment/hub/cloud subnet và route trả lời, kể cả NAT nếu có.
- **Bằng chứng tại ranh giới:** nơi cuối cùng thấy gói; pcap/log phù hợp thời gian và tuple trước/sau NAT; những nơi chưa đo được ghi rõ.
- **Phân biệt tầng lỗi:** route, VPN data plane, security policy, MTU hay DNS/TCP/TLS/HTTP, không coi ping hoặc tunnel status là bằng chứng duy nhất.
- **Xác nhận phục hồi từ client ban đầu:** cùng URL/port, DNS và IP peer phù hợp, TCP/TLS/HTTP thành công trong cửa sổ quan sát thích hợp; tunnel failover nếu liên quan được kiểm chứng đủ hai chiều.

Một kết luận có căn cứ có thể là: **“SYN từ LAN đã tới VM cloud và VM phát SYN-ACK; chưa thấy phản hồi ở site. Route table gắn subnet cloud thiếu tuyến trả về prefix LAN, cần đối chiếu cloud egress/hub log trước khi chỉnh route.”** Mức chính xác này giúp đội mạng, VPN và cloud phối hợp điều tra và thực hiện thay đổi có kiểm soát. Đó là phương pháp của **NETWORK_TROUBLESHOOTING**: truy vết DNS, IP, routing, TCP, TLS, HTTP cùng log và gói tin để phân lập sự cố, không thay cấu hình theo phỏng đoán.
