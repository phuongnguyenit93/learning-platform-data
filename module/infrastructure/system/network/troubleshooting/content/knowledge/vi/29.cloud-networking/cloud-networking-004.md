# Kiểm tra NAT gateway, egress và giới hạn kết nối theo tài nguyên

## 1. Tình huống mở đầu: vì sao chỉ một API bên ngoài bị timeout khi tải cao?

Ứng dụng trong private subnet gọi `https://payments.example.test:443`. Buổi sáng ít request thì HTTP 200 ổn định; vào giờ cao điểm, hàng nghìn worker mở connection song song tới cùng địa chỉ IP/port và bắt đầu báo `connect timeout`. DNS vẫn trả đúng, route mặc định trỏ đến NAT gateway, và nhiều dịch vụ Internet khác còn hoạt động. Nhóm vận hành đề xuất ngay “tạo lại NAT gateway” hoặc “mở tất cả outbound trong firewall”.

Tuy nhiên cùng triệu chứng có thể do những tầng khác nhau:

- **Không có đường egress hợp lệ:** private subnet route sai, NAT gateway chưa sẵn sàng, đường từ NAT ra Internet gateway/next hop không hợp lệ.
- **Policy chặn:** security group, network ACL, cloud firewall, Kubernetes NetworkPolicy, egress gateway hoặc destination allowlist không cho phép flow.
- **Hết tài nguyên SNAT/NAT:** không còn mapping/translated source port hoặc đã chạm ngưỡng kết nối trên một đích cụ thể, dù route và firewall vẫn đúng.
- **Cạn conntrack ở node/VM/pod:** hệ điều hành hoặc CNI không giữ thêm flow state trước khi request đến managed NAT.
- **Idle-timeout/stale connection:** middlebox dọn flow state, ứng dụng tái dùng socket cũ rồi thấy reset hoặc timeout.
- **Đích hoặc proxy quá tải:** API bên ngoài giới hạn số kết nối/rate, backlog đầy, load balancer đóng cổng hoặc tạo 429/503.

Nếu không xác định **điểm rơi đầu tiên**, mở firewall hoặc thay NAT chỉ là phỏng đoán, thậm chí phá mất chứng cứ và tạo downtime.

Bài này thuộc chương **Mạng đám mây** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán có hệ thống từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP, kết hợp packet capture, flow logs và số liệu tài nguyên **trước khi thay đổi hạ tầng**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Vẽ được đường egress từ Pod/VM/private subnet qua route, policy, NAT gateway và Internet; nhận diện **nơi thực sự SNAT**.
2. Phân biệt managed NAT gateway, instance/router tự làm NAT, cloud egress firewall, proxy L7, Kubernetes node SNAT và IPv6 direct egress.
3. Giải thích SNAT mapping, **cổng nguồn khả dụng**, connection tracking, timeout theo trạng thái giao thức, tái dùng port và tính chất theo **destination IP:port:protocol**.
4. Tìm bằng chứng khác nhau cho lỗi route, SG/NACL, NAT capacity, node conntrack, ephemeral ports cục bộ, MTU, DNS, TLS, proxy và remote API.
5. Xây dựng timeline và đối chứng từ client/app, subnet/VPC flow logs, NAT metrics, firewall logs đến server/proxy.
6. Đọc những chỉ số tương ứng trên AWS NAT Gateway, Azure NAT Gateway, Google Cloud NAT ở mức kiến trúc, không trộn quota/metric semantics giữa providers.
7. Lựa chọn phép thử ít xâm lấn, ước lượng capacity có headroom, giảm connection churn bằng pooling/keepalive hợp lý và đề xuất thay đổi có phê duyệt/rollback.

> **Phạm vi và an toàn:** hostname `payments.example.test`, các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` chỉ dùng để minh họa, không mặc định có endpoint hoạt động. Lệnh đọc-only áp dụng trong tài khoản/cluster được quyền; lệnh trace có thể cần đặc quyền và chứa địa chỉ/metadata nhạy cảm. Không tự đổi default route, tắt firewall, xóa NAT gateway, tăng public IP, bật promiscuous capture hoặc flush conntrack trên production.

## 2. Định nghĩa: outbound egress, SNAT, NAT gateway và conntrack

### 2.1. Egress là hành trình, không phải một tài nguyên

**Egress** là luồng từ một nguồn workload ra đích khác — Internet, SaaS, on-premises, VPC/VNet khác hoặc private service. Không phải mọi egress đều đi Internet hoặc qua NAT:

- Private subnet tới Internet IPv4 có thể cần NAT gateway.
- Private subnet tới VPC endpoint/PrivateLink/private service có thể đi **private route**, không cần public SNAT.
- VPN/Direct Connect/ExpressRoute/Interconnect tới on-premises có thể đi private address qua transit hub.
- IPv6 có thể route trực tiếp với security policy phù hợp; NAT64/DNS64 là trường hợp khác.
- HTTP/HTTPS egress proxy, service-mesh egress gateway hay firewall appliance có thể thêm chặng, thay source IP hoặc kết thúc TCP/TLS.

Vì vậy câu hỏi đầu tiên là **“request thực sự đi qua next hop nào?”**, không phải “NAT gateway trong VPC có tồn tại không?”.

### 2.2. SNAT thay địa chỉ/cổng nguồn để máy đích trả lời được

Ví dụ một connection TCP:

~~~text
Before SNAT, workload in private subnet:
  10.40.2.21:51324 -> 203.0.113.40:443  TCP

After SNAT at egress boundary:
  198.51.100.12:42107 -> 203.0.113.40:443  TCP

Return flow before reverse translation:
  203.0.113.40:443 -> 198.51.100.12:42107  TCP

After reverse translation:
  203.0.113.40:443 -> 10.40.2.21:51324  TCP
~~~

NAT phải ghi mapping và state để dịch chiều về. Tùy cloud provider và kiến trúc, **private→public address mapping, cổng nguồn và thứ tự các tầng NAT** có thể khác; một NAT gateway có nhiều private IP và public IP, hoặc workload có node-local SNAT trước khi đến cloud NAT.

**SNAT** đổi source; **DNAT** đổi destination; **PAT/NAPT** có thể đổi cả source port. Một đường egress từ Pod có thể trải qua hai lần SNAT: Pod IP → node IP, rồi node/private IP → public egress IP. Lúc đó phải giữ cả **original tuple, post-node-NAT tuple và public tuple**.

### 2.3. 5-tuple là điểm khởi đầu, nhưng NAT không chỉ có một bảng cổng toàn cục

Một flow IP thường được phân biệt theo:

~~~text
(source IP, source port, destination IP, destination port, L4 protocol)
~~~

Số cổng nguồn mỗi IP là hữu hạn, nhưng **không được suy** rằng NAT gateway chỉ có “65 nghìn connections tổng cộng”. Một số NAT có thể **tái dùng translated source port khi destination tuple khác**, một số **cấp port blocks theo VM/Pod/địa chỉ/đích**, và nhà cung cấp áp quota riêng. Giới hạn hữu hiệu phụ thuộc:

- Loại NAT và provider;
- Số public/NAT IP hiệu dụng;
- Destination IP, destination port và protocol;
- Port-allocation policy và số nguồn chia sẻ;
- Concurrent active flows, retention/timeouts và reuse rules;
- Per-gateway throughput/packets-per-second/connection creation limits.

**Không dùng một con số hard-coded của một cloud để thiết kế mọi cloud.** Khi làm bài capacity, dùng quota/metric chính thức của **loại gateway, region, tài khoản và thời điểm** đang vận hành.

### 2.4. Conntrack không đồng nghĩa SNAT port pool

**Connection tracking** lưu trạng thái flow để firewall/NAT quyết định gói thuộc connection nào. Node Linux có thể dùng `nf_conntrack`/CNI eBPF maps, nhưng managed NAT gateway trong cloud có **trạng thái do provider vận hành** mà bạn không thể xem bằng `conntrack -L` trên VM.

Hai sự cố khác nhau:

~~~text
Node conntrack full:
  Pod -> node packet may be dropped before cloud NAT
  Gateway metrics may show no port allocation pressure

Managed NAT port allocation exhausted:
  Node flow state appears healthy
  Gateway shows allocation failures for affected destination/workload
~~~

Nếu thấy `nf_conntrack: table full` trong node log, đừng vội thêm Elastic IP cho gateway mà chưa chứng minh node drop là nguyên nhân. Nếu gateway báo allocation failure, đừng vội tăng `nf_conntrack_max` trên node.

## 3. Ba kiến trúc đường ra phổ biến và các ngoại lệ

### 3.1. Private IPv4 subnet ra Internet qua public NAT

~~~mermaid
flowchart LR
    A["VM / Pod<br/>10.40.2.21"] --> S["Private subnet route<br/>0.0.0.0/0"]
    S --> N["NAT gateway<br/>SNAT state/ports"]
    N --> R["Public egress route<br/>internet next hop"]
    R --> I["Internet API<br/>203.0.113.40:443"]
    I --> R --> N --> S --> A
~~~

Sơ đồ là **logic**, không khẳng định NAT là một hop có thể thấy ở traceroute. Ví dụ AWS public NAT gateway thông thường được đặt trong public subnet và cần public egress qua Internet gateway; các sản phẩm khác như Azure NAT Gateway thường **gắn với subnet** và Google Cloud NAT là dịch vụ NAT phân tán do mạng provider xử lý, không phải một VM appliance trên datapath. Vì thế **điểm cấu hình** và **điểm xử lý packet** không luôn giống vị trí trên sơ đồ.

NAT gateway thường phục vụ outbound flows và replies, **không làm public inbound endpoint tự động**. Muốn public ingress phải dùng LB/public endpoint và policy phù hợp; không thể suy NAT EIP là address được phép gửi inbound TCP tới VM.

### 3.2. Egress đi qua firewall/proxy và NAT

~~~mermaid
flowchart LR
    P["Private VM/Pod"] --> RT["Route / CNI policy"]
    RT --> FW["Egress firewall appliance"]
    FW --> NX["NAT gateway / SNAT"]
    NX --> X["External API"]
    FW -. "Một số kiến trúc" .-> PR["HTTP CONNECT proxy"]
    PR --> X
~~~

Nếu app dùng HTTP proxy, actual socket peer có thể là **proxy IP**, không phải origin server. Proxy có thể tạo TCP connection riêng, tự DNS-resolve đích, giữ upstream connection pools và có public egress IP khác. Cloud NAT có thể thấy traffic của **proxy** chứ không phải từng Pod source.

Đọc proxy environment/PAC, route/firewall policy và request logs trước khi kết luận “NAT gateway có lỗi”.

### 3.3. Kubernetes Pod → node SNAT → cloud NAT

~~~mermaid
flowchart LR
    P["Pod<br/>10.244.2.17:51000"] --> C["CNI / kube-proxy / eBPF"]
    C --> H["Node IP<br/>10.40.2.21:42000"]
    H --> N["Managed NAT<br/>198.51.100.12:35000"]
    N --> B["SaaS API<br/>203.0.113.40:443"]
~~~

Đây là **ví dụ có hai tầng SNAT**, không phải mọi CNI đều SNAT ở node. Một số CNI giữ Pod source IP ra VPC hoặc chỉ SNAT các dải ngoài cluster, một số workload dùng egress gateway/egress IP riêng. Nếu NAT provider chỉ nhìn **node IP**, port resource có thể bị nhiều Pods chia sẻ theo node; quản trị phải kiểm cả **node conntrack/SNAT pool** lẫn gateway.

### 3.4. Bypass có chủ ý: private endpoints và IPv6

- **Private endpoint:** storage/database/API provider có private IP qua VPC endpoint/PrivateLink tương đương, route không qua Internet NAT. Không thấy gateway metrics cho flow có thể là **đúng kiến trúc**.
- **IPv6 direct egress:** nếu workload có IPv6 và route/policy Internet IPv6, không nhất thiết dùng IPv4 NAT; một egress-only gateway có thể cho outbound IPv6 không mở inbound unsolicited.
- **NAT64/DNS64:** ứng dụng IPv6-only cần tới IPv4-only destination có thể dùng NAT64 và DNS64 theo thiết kế của một số providers; quota/flow mapping khác IPv4 public SNAT thường.
- **Peering/transit/private WAN:** route tới RFC1918 ranges có thể đi VPC peering/transit gateway hoặc private connectivity, không qua public NAT.

Không áp “mọi `0.0.0.0/0` đều qua NAT” khi route có longest-prefix match đặc biệt, IPv6 route, policy-based routing, proxy hay virtual network appliances.

## 4. Một flow phải được xác định tới tận IP:port:protocol

Trước khi xem NAT metrics, cố định:

~~~text
Incident ID / UTC timezone / client source:
Cloud/provider/account/project/subscription/region/zone:
VM/pod/node instance ID và subnet/interface IP:
Source original IP:port, after-node-SNAT tuple nếu có:
Destination FQDN, resolved A/AAAA, actual IP:port, TCP/UDP:
Proxy/VPN/egress gateway, Host/SNI, expected HTTP method:
NAT gateway/gateway(s) dự kiến theo route và subnet:
Public egress source IP quan sát ở đích nếu có:
Error: DNS NXDOMAIN, no route, TCP timeout, RST, TLS alert, HTTP 429/503:
Time window, N concurrent connections, connection rate/s, retries:
Security policies đã được phép đọc, prior remediation/restarts:
Evidence sources/permissions, log privacy/retention:
~~~

Một hostname SaaS có thể trả **nhiều IP** hoặc được CDN cân bằng; NAT port-pressure đối với một `destination IP:443` có thể khác một đích khác. Nếu chỉ có một tên miền trong ticket mà không biết actual remote IP/port, kết luận về **per-destination port allocation** rất dễ sai.

### 4.1. IPv4/IPv6 split và DNS thực dùng

~~~bash
# Chỉ khi có quyền và app host có các công cụ này
getent ahosts payments.example.test
dig payments.example.test A
dig payments.example.test AAAA

# Kiểm route tới IP đích thực, không sửa route
ip -4 route get 203.0.113.40
ip -6 route get 2001:db8:2::40
~~~

`dig` thường truy vấn DNS trực tiếp và có thể khác `getent`/app resolver (NSS, hosts, cache, DoH/proxy). Nếu app dùng HTTPS proxy, cloud NAT có thể chỉ thấy TCP tới proxy. `ip route get` cho dự đoán route của kernel trong network namespace hiện tại, **không hiển thị toàn bộ cloud subnet routing/NAT policy**.

### 4.2. TCP direct test và application status phải tách riêng

~~~bash
# URL minh họa; dùng endpoint hợp lệ trong môi trường của bạn
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://payments.example.test/health'
~~~

Các `time_*` là **mốc cộng dồn từ khi bắt đầu transfer**, không phải durations độc lập để cộng. TLS/HTTP error sau TCP connect không tự là NAT port exhaustion. `curl` có thể dùng env proxy khác app runtime; ghi `remote_ip` thực nhưng nếu qua proxy, đó có thể là proxy peer. Không dùng `-k` như “fix” vì nó bỏ xác minh TLS certificate.

### 4.3. Trên Windows source VM

~~~powershell
# Chỉ đọc, chạy trên đúng VM / source device
Get-NetIPConfiguration -Detailed
Get-NetRoute | Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric
Get-DnsClientServerAddress
Resolve-DnsName -Name payments.example.test -Type A
Test-NetConnection -ComputerName payments.example.test -Port 443 -InformationLevel Detailed

# TCP state theo PID, không thay network stack
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

`Test-NetConnection -Port` kiểm kết nối TCP, **không kiểm TLS/HTTP**. Khi chạy từ laptop quản trị thay vì VM ở private subnet, nguồn/route/NAT khác và không đại diện workload lỗi.

## 5. Xác minh route egress trước khi tìm cạn cổng

### 5.1. Bắt đầu từ effective route của đúng subnet/ENI

Câu hỏi cần trả lời:

1. Interface/subnet gắn workload thực sự là cái nào? Pod dùng node IP hay VPC-native Pod IP?
2. Destination IPv4/IPv6 nào được app chọn, route longest-prefix match là gì?
3. Default route/explicit route dẫn tới NAT gateway, private endpoint, transit gateway, Internet gateway, firewall appliance hay proxy?
4. NAT resource đang **ready/available** theo provider ở đúng region/zone/subnet? Với zone-specific NAT, traffic có đi vào đúng zone/routing design?
5. NAT outbound path (public subnet/Internet gateway hoặc provider equivalent) có hợp lệ?
6. Route về khi nhận packet reply và translation state nằm ở đâu?
7. Có HA/alternate route nào khiến một phần subnet/node ra gateway khác không?
8. Cloud routing tables/route propagation có thay đổi gần thời điểm lỗi không?

Nếu route chệch về blackhole/next hop không tồn tại, **NAT capacity metrics thấp là điều bình thường** vì traffic có thể không đến gateway.

### 5.2. Linux host route và cloud route là hai tầng

~~~bash
# Chỉ đọc route tại host/network namespace đang chạy
ip -br addr
ip -4 route show table main
ip -4 rule show
ip -4 route get 203.0.113.40

# IPv6 khi workload dual-stack
ip -6 route show
ip -6 route get 2001:db8:2::40
~~~

Một VM thường thấy default gateway ở virtual NIC, nhưng không nhìn thẳng “NAT gateway ID” bằng `ip route`. Gateway next hop được cloud SDN xử lý theo subnet route table. **Host route success không chứng minh cloud egress route hoặc NAT address allocation đúng**.

### 5.3. Một đích RFC1918 không nên bị ép qua Internet NAT theo mặc định

Nếu SaaS có private endpoint, route `10.80.0.0/16` tới transit hub có thể thắng `0.0.0.0/0` tới NAT. Hai dịch vụ có cùng HTTPS/443 nhưng **một direct private, một SNAT public**; đừng so Cloud NAT metrics tổng rồi gán lỗi cả hai. Phải xem actual destination IP và longest prefix rule.

### 5.4. Route thay đổi giữa lúc sự cố

~~~text
10:00 subnet default route -> NAT-A (available)
10:03 deployment changes route -> virtual appliance
10:04 application connect timeout
10:06 rollback route -> NAT-A
10:07 application reconnect succeeds
~~~

Khi timeline như vậy, trọng tâm là route change/virtual appliance, chưa có bằng chứng NAT-A port exhaustion. Thu route change audit logs, effective route snapshots, flow logs và client failure **trước khi chỉnh lại**; khôi phục khẩn cấp nếu cần thì ghi lý do/owner.

## 6. Security group, stateless ACL và egress firewall

### 6.1. Mạng có route không đồng nghĩa policy đã cho phép

Một flow có thể bị chặn ở:

- VM/Pod local firewall/iptables/nftables/eBPF;
- Kubernetes NetworkPolicy hoặc service-mesh egress policy;
- Cloud security group/NSG trên workload interface;
- Subnet/network ACL (có nơi là **stateless**, cần phép cho cả chiều request/reply);
- Firewall appliance, egress gateway và destination allowlist;
- On-premise/private network firewall;
- SaaS/provider remote firewall hoặc IP allowlist.

**Policy nào thực sự stateful hay stateless là đặc tính của sản phẩm**, không nên áp mọi cloud như AWS security group và AWS network ACL. Với stateless ACL, cổng nguồn ephemeral trên chiều return cần được cho phép phù hợp.

### 6.2. Lỗi firewall khác lỗi NAT capacity ra sao?

| Quan sát | Nghiêng về policy | Nghiêng về NAT resource |
| --- | --- | --- |
| Chỉ một source identity bị deny bất kể tải | Có | Ít hơn nếu quota không theo source |
| Fail xuất hiện cùng rule rollout | Có | Chỉ nếu rollout đổi routing/flow |
| Fail tăng theo concurrent connections tới một dest | Cần kiểm rate-limit policy | Có thể port pressure/conntrack |
| CNI/firewall flow log có DENY cụ thể | Mạnh | Không đồng nghĩa NAT đã full |
| NAT metric báo port allocation failures cùng time/dest | Không loại trừ policy song song | Mạnh hơn |
| Không có SYN ở NAT-side capture | Có thể bị drop trước NAT | Cũng có thể capture sai hoặc không tới NAT |
| Backend trả HTTP 403/429 | L7/auth/rate-limit | Không là dấu hiệu SNAT port hết |
| Một TCP connection được tạo, TLS fail | Policy TLS/mTLS/cert | NAT đã cấp mapping cho flow đó |

Dựa trên **thời điểm, source tuple, verdict và quota metric**; không mở `0.0.0.0/0` ở mọi security controls chỉ vì có timeout.

### 6.3. Flow logs là bằng chứng tại điểm thu, không là packet capture end-to-end

VPC/VNet flow logs thường là **records được tổng hợp theo flow/time window**, có thể có sampling/aggregation và không ghi mọi packet, payload hoặc NAT inner/outer tuple tùy điểm thu. `ACCEPT` ở một interface nói rằng traffic được policy tương ứng chấp nhận tại điểm ấy; nó **không bảo đảm NAT gateway đã cấp SNAT port, remote server nhận request hay HTTP 200**.

Nếu flow log có `REJECT`, xác minh nó thuộc đúng ENI/instance, source/destination/port/time và rule semantics; **không coi mọi packet không được ghi là bị drop**, vì logging coverage có giới hạn.

## 7. SNAT port allocation: capacity không tính bằng số request HTTP đơn giản

### 7.1. Một IP đích nóng có thể làm cạn pool cục bộ

Nhiều clients gọi cùng `203.0.113.40:443/TCP`. NAT cần translated tuple duy nhất thích hợp để định tuyến reply cho concurrent connections. Nếu provider giới hạn **simultaneous unique-destination connections** hoặc cấp port blocks cố định cho từng VM, một đích “nóng” có thể gặp allocation failures, trong khi calls đến một API khác vẫn thành công.

**Không so chỉ tổng outbound bandwidth**: port exhaustion có thể xuất hiện khi throughput thấp nhưng hàng chục nghìn TCP sockets idle hoặc có churn lớn.

### 7.2. Ví dụ tính giả định có headroom

Giả sử một thiết kế (hoàn toàn giả định, **không phải cloud quota**) cho phép tối đa `Q = 40.000` concurrent translated connections đến **một destination IP:port:protocol** trên một public egress identity. Load đo được:

~~~text
Source worker replicas: 400
Average simultaneous TCP connections per replica to same destination: 120

Estimated concurrent connections = 400 * 120 = 48,000
Hypothetical per-egress-identity quota Q = 40,000
Required headroom target = 80% of Q = 32,000
~~~

Với số giả định này, **48.000 > 40.000**, khả năng thiếu tài nguyên cao. Nhưng để kết luận thực tế phải biết:

- Các workers có thật sự cùng destination IP:port và đi qua cùng NAT public IP?
- Provider có cấp dynamic ports/hạn mức riêng theo VM hay không?
- NAT có nhiều public IP và flow distribution hiệu quả không?
- Sockets đo được có thuộc nhiều destination IP hoặc đã reused multiplexed HTTP/2 không?
- Mapping state/idle retention có giữ port sau ứng dụng close không?
- Có bottleneck khác thấp hơn như node conntrack, per-source ephemeral ports hoặc upstream connection cap không?

Công thức minh họa:

\[
C_{\mathrm{required}} \approx \sum_{w=1}^{N_{\mathrm{workers}}} C_{w,\mathrm{simultaneous}}(d,p,\mathrm{proto})
\]

Với mỗi đích cụ thể, capacity thực tế là **minimum** của các tầng quota/mapping/pool/conntrack/throughput/remote server; **không thể chỉ nhân public IP với một con số cố định cho mọi cloud**.

### 7.3. Connection reuse giúp nhưng không phải “giữ mọi connection mãi mãi”

HTTP/1.1 keep-alive, HTTP/2 multiplexing, gRPC channel reuse và client connection pooling có thể giảm **số TCP handshakes/SNAT mappings** trên mỗi đơn vị request. Nhưng:

- Pool lớn quá vẫn giữ nhiều idle connections và chiếm NAT state;
- Long-lived connections có thể bị NAT idle timeout, firewall/remote idle timeout;
- HTTP/2 gRPC streams vẫn bị server `MAX_CONCURRENT_STREAMS`, client limits, per-connection flow control và backpressure;
- Reuse nhiều requests trên một connection làm client phụ thuộc vào một path/connection, cần retry/circuit breaker hợp lý;
- Server có thể chủ động đóng idle connections; client phải phát hiện/reconnect an toàn.

Không triển khai keepalive vô hạn hoặc aggressive heartbeats như “cách sửa cạn cổng”: chính nó có thể duy trì mappings không cần thiết, gây thêm packets/charges.

### 7.4. Tốc độ tạo connection và số đồng thời là hai vấn đề

Ví dụ:

~~~text
Case 1: 20,000 long-lived TCP connections, 200 new connections/s
Case 2: 5,000 simultaneous TCP connections, 60,000 new connections/s
~~~

Trường hợp 1 có thể áp lực **active mapping pool**; trường hợp 2 có thể áp lực **new-connection rate, allocation/recycle, tracking churn hoặc remote accept rate**. Cả hai có thể có `connect timeout` nhưng cần các metrics khác nhau.

Theo dõi **concurrent mappings**, **new connection attempts/s**, **allocation failures**, **idle timeouts**, **packet drops**, **PPS**, **throughput** và backend 429/503. Không rút ra port exhaustion chỉ từ một con số requests-per-second.


## 8. Phân biệt ba dạng “hết cổng/kết nối” dễ bị gộp chung

### 8.1. Client ephemeral source port exhaustion

Trên một VM/process, mỗi TCP socket outbound cần local endpoint phù hợp. Nếu có nhiều kết nối cùng remote IP:port, tài nguyên ephemeral ports, bind choices hoặc file descriptors có thể cạn **trước khi packet rời host**.

Dấu hiệu:

- App `connect()` trả lỗi local `EADDRNOTAVAIL` (Cannot assign requested address), `EMFILE`/`ENFILE` (file descriptor limits) hoặc lỗi tương tự trên OS;
- Số socket states và local ports rất cao, hoặc process cố bind cố định một dải cổng nhỏ;
- Không thấy SYN tương ứng ở egress capture vì lỗi xảy ra **trước khi gửi**;
- Gateway NAT metric không báo allocation pressure vì flow chưa đến gateway.

Các OS và APIs có cách báo lỗi khác nhau; không biến `ETIMEDOUT` thành chứng cứ chắc chắn về local ephemeral exhaustion.

~~~bash
# Linux: chỉ đọc ephemeral range và TCP/socket state
cat /proc/sys/net/ipv4/ip_local_port_range
ss -s
ss -tan state established
ss -tan state time-wait
ulimit -n

# Chỉ đếm khi được phép và output không gây tải lớn
ss -Htan state syn-sent | wc -l
ss -Htan state time-wait | wc -l
~~~

`ss -s` báo tổng số socket theo loại tại **network namespace hiện tại**, không nhất thiết chỉ của process lỗi. Đếm nhiều `TIME_WAIT` chưa đủ gọi ephemeral ports cạn: phải xem đích, cổng, socket ownership/port range và lỗi `connect()` cụ thể. **Không chỉnh `ip_local_port_range` hoặc `tcp_tw_reuse` chỉ dựa một snapshot**.

### 8.2. Node/VM conntrack table exhaustion

Linux kernel netfilter conntrack có thể có giới hạn state entries. Khi bảng gần full, một số flows mới bị drop hoặc không được state-track đúng; nhà cung cấp CNI có thể dùng eBPF conntrack maps ngoài/bên cạnh netfilter.

~~~bash
# Trên Linux node/VM được phép: read-only counters và limits
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Cần công cụ/permission phù hợp để đọc; tránh dump toàn bộ flow entries
sudo conntrack -S

# Kernel logs thường có thông điệp table full nếu được phép đọc
sudo dmesg --ctime | grep -i 'nf_conntrack.*table full'
~~~

**Không chạy `conntrack -F`**, không tăng `nf_conntrack_max` bừa bãi: mapping state nhiều hơn tiêu thụ RAM và có thể che connection leak. Một `conntrack -S` trên Pod không nhất thiết quan sát node CNI eBPF conntrack; Kubernetes có thể cần telemetry từ đúng node/CNI. Cũng không phải mọi NAT là Linux iptables conntrack; managed cloud NAT state thường **không xuất hiện** trong host `/proc`.

Ghi `count/max` **theo thời gian**, counters insert_failed/drop, kernel logs, application SYN attempts và CNI verdict. Nếu node gần max nhưng NAT gateway allocation failure không tăng, ưu tiên node path trước.

### 8.3. Managed NAT translated port or mapping exhaustion

Nếu source đã phát SYN đúng route và gateway nhận flow nhưng **không cấp được NAT mapping** cho destination, bạn có thể thấy:

- Provider NAT metrics tăng allocation error/port exhaustion/drop theo đúng cửa sổ;
- TCP connect failures tập trung khi concurrency cao tới cùng destination IP:port;
- Một số flows hiện hữu tiếp tục hoạt động, trong khi new connections thất bại;
- Sau khi load giảm hoặc resource/egress IP được điều chỉnh theo approval, failure rate giảm;
- Destination hoặc server ingress không thấy SYN corresponding to failures.

**Không khẳng định dựa một metric tên na ná:** cần hiểu provider metric ghi **failed attempts, packets dropped, connections created, active** hay quota allocated; đối chiếu timestamp, NAT resource ID/subnet attachment và đủ destinations.

### 8.4. Bảng ba tầng chặn

| Tầng | Bằng chứng “đầu tiên lỗi” | Nguồn đo | Hướng xử lý sau khi xác minh |
| --- | --- | --- | --- |
| App/OS ephemeral port/FD | Local connect error, không phát SYN | App logs, `ss`, OS counters | Pool/reuse, giảm fan-out, process FD/socket design |
| Node/VM conntrack/CNI | SYN rời Pod nhưng drop/insert_fail ở node | Conntrack/CNI metrics, node logs/capture | Node/CNI capacity/policy, traffic distribution |
| Managed NAT gateway | Node gửi hợp lệ, NAT allocation failure ở đúng gateway | Cloud NAT metrics/logging, flow/endpoint evidence | Giảm concurrent mappings, phân bổ egress resources/IP, capacity plan |
| Proxy/egress firewall | Proxy upstream queue/ACL/limit | Proxy/firewall logs, metrics | Proxy pool/connection/allowlist policy |
| SaaS/backend | TCP RST, HTTP 429/503, server throttling | Server response headers, provider status, request ID | Backoff/rate limiting/contract/endpoint capacity |

Một flow có thể chạm **nhiều giới hạn đồng thời**. Đừng tuyên bố cloud NAT là root cause nếu OS đã trả `EADDRNOTAVAIL` trước khi gửi packet.

## 9. TCP state, connection pooling và NAT idle timeout

### 9.1. SNAT mapping có thời gian sống riêng

Managed NAT giữ mapping/flow state theo protocol và trạng thái, và có thể dọn state khi **không có traffic đủ lâu**. Ứng dụng có TCP socket vẫn nghĩ connection còn `ESTABLISHED` nhưng NAT mapping đã hết hạn; packet sau idle có thể bị drop, reset hoặc khiến retry tùy sản phẩm và packet/timer behavior.

Ví dụ:

~~~text
T0  Client opens TCP through NAT -> server accepts
T1  HTTP request succeeds; client pool keeps socket idle
T2  NAT mapping expires after provider-specific idle timeout
T3  Client reuses old socket; write/read fails or times out
T4  Client opens a NEW connection; request succeeds
~~~

Kết luận không phải “NAT luôn đóng connection chính xác sau 5 phút”; giá trị idle timeout có thể khác theo **TCP vs UDP, cloud resource, cấu hình, release và flow state**. Kiểm tài liệu/quota và config đang hiệu lực, logging/metric idle timeout nếu có.

### 9.2. TCP keepalive và application heartbeat không giống nhau

- **TCP SO_KEEPALIVE:** packet keepalive do kernel gửi nếu được bật và tham số OS cho phép; default interval có thể dài hơn NAT idle timeout.
- **HTTP/2 PING/gRPC keepalive:** application protocol heartbeat tạo traffic trên connection; nhiều servers/proxies có chính sách chống ping quá dày.
- **WebSocket/MQTT/application ping:** heartbeat cấp ứng dụng, còn phụ thuộc LB/proxy và server.
- **HTTP keep-alive:** chỉ tái sử dụng TCP connection qua nhiều HTTP requests, không bảo đảm tự phát heartbeat khi hoàn toàn idle.

**Không cấu hình aggressive keepalive** hàng nghìn connections chỉ vì thấy idle resets: nó làm giữ mappings lâu hơn, tăng CPU/bytes và có thể vi phạm server policy. Thay vào đó phối hợp **idle timeout trong client pool < path idle timeout**, graceful reconnect, backoff/jitter và đo open connections thực.

### 9.3. TIME_WAIT và port reuse

Một ứng dụng mở/đóng liên tục có thể tạo nhiều sockets ở `TIME_WAIT` trên client hoặc gateway mapping retention. Nhưng **TIME_WAIT do TCP endpoint triển khai** không phải một bảng NAT có cùng timer trên mọi provider. Không thể lấy số `TIME_WAIT` ở VM và suy trực tiếp số SNAT ports đang chiếm trong cloud NAT; phải kiểm flow mapping policy, connection churn và provider metrics.

### 9.4. HTTP/2/gRPC giảm connections nhưng có bottleneck khác

Nếu 20.000 HTTP requests được multiplex trên 200 HTTP/2 connections thay vì 20.000 TCP connections, NAT mapping pressure thường giảm. Tuy nhiên mỗi connection có giới hạn concurrent streams, flow control và upstream request queue. Pool quá nhỏ gây head-of-line queuing; pool quá lớn gây SNAT pressure. Thiết kế cần **đo đồng thời connections/s, streams/connection, p95/p99 latency và timeout**.

### 9.5. Retry storm tạo vòng khuếch đại lỗi

~~~mermaid
flowchart LR
    E["NAT/egress new connect failures"] --> R["Client retries immediately"]
    R --> C["Connection attempts/s increases"]
    C --> P["Port/conntrack/proxy pressure rises"]
    P --> E
~~~

Một lỗi allocation ban đầu có thể kích hoạt retry không backoff, làm pool càng thiếu. Mitigation cần **exponential backoff + jitter, bounded retry budgets, concurrency caps, circuit breakers, load shedding** với idempotency semantics đúng. Không tự bật retry mọi POST/payment action; có thể nhân bản tác dụng giao dịch.

## 10. Nhìn chỉ số NAT gateway theo đúng provider

### 10.1. Danh sách metric cần trả lời, không chỉ metric tên “Connections”

| Câu hỏi | Nhóm chỉ số cần | Cách diễn giải thận trọng |
| --- | --- | --- |
| Có yêu cầu mới đến NAT không? | New connection attempts/created, packet ingress | Nếu bằng 0 có thể traffic đi route khác |
| NAT cấp mapping thất bại? | SNAT/port allocation failure, drops due to no resources | Tương quan với source/dest và load |
| Có nhiều mappings đồng thời? | Active connections, connection state, port usage | Không đồng nhất với HTTP requests |
| Flow idle bị dọn? | Idle-timeout events/metrics, connection resets | Chưa chắc NAT là hop hết hạn |
| Data plane quá tải? | PPS, BPS, max throughput, packet drops | Có thể saturate trước port exhaustion |
| IP công khai nào được dùng? | NAT public IPs/addresses, translation logs, server-side observed source | Egress allowlist và port partition liên quan |
| Có một đích nóng? | Flow breakdown theo destination IP:port/protocol nếu telemetry hỗ trợ | Aggregate NAT metrics có thể che hotspot |
| Có chỉ một subnet/zone lỗi? | Route/subnet association, per-gateway/zone metrics | Không lấy metrics của gateway khác |

**Metrics chi tiết, tên và đơn vị khác nhau tùy cloud/version**. Ví dụ "drop count" có thể vì nhiều nguyên nhân; phải đọc definition của metric tại provider rồi dùng flow/policy logs để tìm reason. Một NAT thường không có breakdown per-destination đủ chi tiết trong dashboard mặc định; khi cần, phối hợp logs ở source/proxy/firewall và NAT telemetry.

### 10.2. AWS NAT Gateway: ID, route, CloudWatch

Với **public NAT gateway** trong AWS VPC, người trực nên xác định:

- NAT gateway ID, state, VPC/subnet/AZ hoặc regional mode nếu tài nguyên hỗ trợ, private/public IPs và EIP association thực;
- Private subnet route table lựa chọn gateway cho destination IPv4; public NAT path tới Internet gateway;
- Security groups của **workload/ENI** và network ACLs của các subnet liên quan; NAT gateway bản thân không dùng cùng một SG attached như EC2 instance;
- CloudWatch NAT Gateway metrics theo đúng NAT gateway ID: chẳng hạn **`ErrorPortAllocation`**, **`IdleTimeoutCount`**, **`PacketsDropCount`** và các connection/bytes/packets counters theo tài liệu hiện hành;
- VPC Flow Logs của interface/subnet liên quan, CloudTrail/config audit cho route/NAT changes;
- Public egress IP mà remote API quan sát và allowlist hiện tại.

Ví dụ **chỉ đọc**, thay placeholders bằng ID thật và region được phép:

~~~bash
# AWS CLI, không sửa resources
aws ec2 describe-nat-gateways \
  --nat-gateway-ids nat-EXAMPLE \
  --region REGION

# Chỉ lọc explicit subnet association; subnet dùng main route table
# có thể không xuất hiện ở kết quả filter này
aws ec2 describe-route-tables \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE \
  --region REGION
~~~

Với CloudWatch, kiểm metric definition trong account/region trước khi lấy thống kê:

~~~bash
# Khám phá tên metric được công bố cho đúng gateway, read-only
aws cloudwatch list-metrics \
  --namespace AWS/NATGateway \
  --dimensions Name=NatGatewayId,Value=nat-EXAMPLE \
  --region REGION
~~~

Lưu ý **`list-metrics` không đảm bảo hiển thị metric chưa phát sinh dữ liệu gần đây**. Khi muốn phân tích khoảng thời gian cũ, dùng `get-metric-data`/`get-metric-statistics` theo range/time resolution phù hợp và kiểm gaps. Một số metrics là số events **Sum** trong khoảng, không phải instantaneous connections; xem statistic `Sum`/`Average` và period trước khi so.

**Không khẳng định cứng một “quota 55k” cho mọi loại NAT/IP/region**: AWS có các giới hạn theo đích/địa chỉ/cấu hình và có thể thay đổi. Tra quota phù hợp với NAT resource đang dùng, chú ý public vs private NAT, AZ/regional design và số EIP/public IP đang được sử dụng thật.

### 10.3. Azure NAT Gateway: subnet association và SNAT ports

Azure NAT Gateway thường được **gắn với subnet** để cung cấp outbound SNAT từ các nguồn trong subnet, với public IP/prefix liên quan. Các câu hỏi chính:

- Effective subnet association tới NAT Gateway nào? Có route override tới virtual appliance/firewall hoặc private destination route không?
- NAT public IP resource/prefix nào có hiệu lực và remote SaaS thấy egress IP nào?
- SNAT capacity và allocation rules theo NAT gateway/public IP/destination và workload nguồn, timeout/active connections ra sao?
- Azure Monitor metrics có những counters về SNAT connections, packets/bytes, utilization/errors/idle state **thực sự có trên resource này**?
- NSG rules, UDR, Azure Firewall/proxy hoặc remote allowlist có chặn không?

Các lệnh ví dụ **chỉ đọc**:

~~~bash
# Azure CLI; thay resource names phù hợp với subscription/region
az network nat gateway show \
  --resource-group rg-net \
  --name nat-egress

az network vnet subnet show \
  --resource-group rg-net \
  --vnet-name vnet-prod \
  --name subnet-private

# Lấy resource ID rồi khám phá metric definitions theo resource
NAT_ID=$(az network nat gateway show \
  --resource-group rg-net --name nat-egress --query id -o tsv)
az monitor metrics list-definitions --resource "$NAT_ID"
~~~

**Không hard-code Azure metric name như thể AWS naming áp dụng nguyên vẹn.** Xem metric definitions/aggregation/available dimensions trong subscription thực rồi lập timeline. Nếu workload dùng Azure Firewall hoặc outbound proxy khác, traffic có thể **không dùng NAT Gateway** dù subnet đã liên kết gateway; phải xem effective route trước.

### 10.4. Google Cloud NAT: per-VM port allocation và distributed NAT

Google Cloud NAT là dịch vụ NAT phân tán, thông thường được cấu hình qua Cloud Router/NAT config; Cloud Router ở đây phục vụ **control plane configuration**, không nhất thiết là appliance làm packet forwarding. Cần kiểm:

- Region, Cloud Router, Cloud NAT config, subnet IP ranges và NAT IP addresses;
- NAT allocation mode: static/dynamic port allocation, **minimum/maximum ports per VM** nếu mode hỗ trợ;
- Public IP pool, endpoint independent mapping/options và idle connection timeout/config;
- NAT logging/Cloud Monitoring metric về allocated ports, port usage, dropped packets, error reasons và translated connections;
- Source VM/GKE node(s) thật, vì NAT resource có thể giới hạn theo VM/node;
- Route/Cloud Firewall policy và Internet/private service path.

Ví dụ **chỉ đọc**:

~~~bash
# GCP CLI; dùng resource names/region thật được phép
gcloud compute routers nats describe nat-egress \
  --router=router-prod \
  --region=REGION \
  --project=PROJECT_ID

# Xem Cloud Router liên quan, không thay cấu hình
gcloud compute routers describe router-prod \
  --region=REGION \
  --project=PROJECT_ID
~~~

**NAT logging có thể không bật hoặc không giữ mọi successful packet/connection**; không thấy record không đồng nghĩa flow không đi qua Cloud NAT. Port allocation per VM, số NAT IP và dynamic allocation cần được xét **together**: quota gateway tổng và port blocks của một VM là hai ngưỡng khác nhau. Không ghép GCP per-VM allocation với AWS per-destination metrics thành một công thức chung.

### 10.5. Ma trận đối chiếu provider không được dùng như bảng quota

| Tính chất cần kiểm | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Định danh NAT resource | NAT gateway ID, subnet/route | NAT gateway, subnet association | Cloud NAT config + Cloud Router |
| Public egress IPs | EIP/public IP mappings của gateway | Public IP/prefix gắn NAT | NAT IP pool config |
| Điểm kiểm route | VPC route tables + IGW cho public NAT | Subnet association, effective routes/UDRs | VPC routes + NAT coverage |
| Connection/port capacity | Theo gateway/IP/destination/protocol và quota | SNAT port/public IP/gateway allocation | Port allocation per VM, NAT IPs |
| Observability | CloudWatch NAT metrics, VPC Flow Logs | Azure Monitor metrics, flow logs/NSG | Cloud Monitoring NAT metrics, Cloud NAT logs |
| Policy cùng đường | SG/NACL, AWS Network Firewall, proxy | NSG, Azure Firewall/NVA, UDR | VPC firewall rules, policy/service controls |
| Rủi ro suy sai | SG attached to VM không phải NAT SG | NAT subnet association không chắc effective route | Cloud Router không là packet-forwarding appliance |

Tất cả các ô là **hướng điều tra**, không phải cam kết tính năng/giới hạn cố định cho mọi SKU hoặc ngày phát hành. Để báo root cause, cần **resource instance, effective config, metric definition và flow evidence**.

## 11. Sơ đồ quyết định: không có route hay cạn connection state?

~~~mermaid
flowchart TD
    A["App outbound timeout/refused"] --> B["Đúng source, destination IP:port, protocol, time?"]
    B --> C{"DNS đúng? proxy path đã rõ?"}
    C -->|Không| D["Resolver, A/AAAA, VPN/proxy, client context"]
    C -->|Có| E{"Host và cloud effective route có đường egress?"}
    E -->|Không| F["Subnet route, NAT association, gateway state, firewall next hop"]
    E -->|Có| G{"Policy/log có DENY tại nguồn hoặc egress?"}
    G -->|Có| H["CNI/SG/NACL/NSG/firewall/mesh policy"]
    G -->|Không rõ| I["SYN/flow attempt tới đâu?"]
    I --> J{"App local EADDRNOTAVAIL/FD errors?"}
    J -->|Có| K["Local ephemeral ports/FD/pool"]
    J -->|Không| L{"Node conntrack insert_failed/drop?"}
    L -->|Có| M["Node/CNI conntrack limits and churn"]
    L -->|Không| N{"Cloud NAT port allocation failures tăng?"}
    N -->|Có| O["SNAT pool/mapping per destination/source/IP"]
    N -->|Không| P["Remote ACL, TLS/proxy/backend, capture gaps, idle timeout"]
    D --> Q["Giả thuyết và phép thử bác bỏ"]
    F --> Q
    H --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Change hẹp nhất có approval, rollback, after-test"]
~~~

Các decision nodes là định hướng; nếu metric không có do thiếu quyền/logging, kết quả là **UNKNOWN**, không gán mặc định “No”. Với managed cloud NAT, nhiều trạng thái trong provider không bắt được ở VM bằng tcpdump; kết hợp service metrics và remote-side logs.


## 12. Packet capture và flow logs: phải có hai phía và đúng tuple

### 12.1. Những điểm quan sát có thể dùng

~~~mermaid
flowchart LR
    A["P1 app/Pod socket"] --> B["P2 node/VM egress"]
    B --> C["P3 cloud subnet/ENI flow logs"]
    C --> N["Managed NAT gateway<br/>metrics and logs"]
    N --> E["P4 external API<br/>ingress logs/capture"]
    E --> N --> C --> B --> A
~~~

Managed NAT gateway thường **không cấp shell hoặc NIC để chạy `tcpdump` bên trong**. Bạn có thể quan sát **trước NAT** tại Pod/node/VM, **flow logs/metrics** ở cloud và **sau NAT** tại server/egress firewall đích nếu được phép. Một packet capture tại VM **không chứng minh** cloud NAT đã cấp translated port và forward packet.

### 12.2. Capture nguồn trong cửa sổ hẹp

~~~bash
# Chỉ trên máy được cấp quyền và interface đúng
# Không giả định eth0 nếu nguồn dùng VPN/Pod CNI
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  'host 203.0.113.40 and (tcp port 443 or icmp)'

# DNS và ICMP PMTUD nếu có liên quan
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  '(port 53) or (icmp or icmp6)'
~~~

Dùng `-c`, `-s` và filter để hạn chế ảnh hưởng; nhưng lọc TCP/443 bỏ lỡ QUIC UDP/443, port 53 bỏ lỡ DoH/DoT, source private IP trên NIC sau SNAT có thể không match. Tunnel outer cũng có thể che inner port. Ghi interface/netns, start/stop, clock, capture drops và NIC offload limitations.

### 12.3. SYN/SYN-ACK phải được diễn giải theo đúng chặng

~~~text
Client before NAT:
10:00:00.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN
10:00:01.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN retry
10:00:03.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN retry

Remote after NAT:
No matching translated SYN seen in same time window

Provider metrics:
NAT port allocation failures increased simultaneously
~~~

Tổ hợp trên **ủng hộ** NAT allocation trouble, nhưng vẫn phải kiểm remote capture coverage, gateway/NAT IP thực, route và metric definition. Không thấy remote SYN **một mình** có thể do policy, sai đường hoặc filter không match.

Nếu remote thấy SYN, gửi SYN-ACK nhưng client không nhận, kiểm **reverse NAT/return route/asymmetric path/ACL stateless**; port exhaustion không giải thích đầy đủ.

### 12.4. Source port thường thay đổi nhiều lần

~~~text
P1 original:
  10.40.2.21:51324 -> 203.0.113.40:443 TCP

P2 after Kubernetes node SNAT:
  10.40.0.15:60112 -> 203.0.113.40:443 TCP

P4 after managed NAT at remote server:
  198.51.100.12:42107 -> 203.0.113.40:443 TCP
~~~

Cần NAT mapping telemetry, TCP signature/timestamps và request ID. **Không giả định managed NAT provider cho phép truy vấn mọi mapping từng flow**. Trong môi trường có nhiều workloads dùng chung public IP, source public IP không đủ suy source Pod.

### 12.5. ACCEPT flow logs không phải thành công end-to-end

Flow log `ACCEPT` tại ENI/subnet cho biết policy tại điểm thu chấp nhận một flow; nó không chứng minh gateway có cổng SNAT hay SaaS nhận request. NAT allocation metric tăng cùng giờ phải được kiểm theo **đúng NAT resource/time/destination load**. HTTP 429 trả từ remote origin cho một request cho thấy request đó vượt NAT và tới L7 endpoint, nhưng những requests khác có thể đồng thời bị NAT allocation failures.

## 13. Ba nguồn metrics phải ghép với nhau

### 13.1. Application/client

Theo dõi DNS lookup/actual IP, connect attempts/s, concurrent TCP connections, mở/đóng socket/s, lỗi `EADDRNOTAVAIL`/`EMFILE`/`ETIMEDOUT`/`ECONNRESET`, connection pool idle/active, HTTP/2 streams, retries, HTTP 429/503/504, latency p95/p99, node/pod/replica và proxy context.

Không thể suy per-destination NAT exhaustion từ tổng số HTTP errors của toàn hệ thống; phải nhóm **destination IP:port, source node/VM, NAT gateway, region, time**.

### 13.2. Node/VM và CNI

Đo conntrack count/max, insert_failed/drop, eBPF conntrack map occupancy nếu có, socket SYN-SENT/TIME-WAIT, ephemeral range, SNAT/masquerade rules, CNI drop verdicts, NIC errors, throughput/PPS và pod churn. Nếu node cạn conntrack nhưng managed NAT allocation metrics bình thường, flow có thể đã drop **trước gateway**.

### 13.3. Managed cloud NAT

Mỗi chỉ số cần gắn:

~~~text
NAT resource ID, region/zone:
Gateway public IP pool and subnet associations:
Metric name AND provider definition:
Dimensions and statistic: Sum/Average/Max:
Period/granularity and timezone:
Missing samples versus confirmed zero:
Port allocation mode, limits and quotas in effect:
Change history and competing flow volume:
~~~

Metric dạng **count of error events** phải xem bằng Sum trong cửa sổ phù hợp, không hiểu Average như tỷ lệ utilization tức thời. Metrics tổng hợp có thể che một đích nóng, nên cần per-destination source flow logs hoặc telemetry khác để phân loại.

### 13.4. Remote API

Nếu có quyền: egress IP remote nhìn thấy, firewall/allowlist, TCP SYN/connection acceptance, SaaS rate limits, HTTP 429/503/Retry-After, TLS/SNI/ALPN, request IDs và server logs. Retry storm có thể **đồng thời** làm cạn NAT mapping và chạm remote rate quota.

## 14. Các giới hạn khác ngoài số cổng nguồn

### 14.1. Throughput và PPS

NAT gateway/network tier có thể có throughput, packets-per-second, scaling hoặc packet drop limits. Gói nhỏ tốc độ cao có thể chạm PPS khi BPS thấp, còn backup truyền nhiều dữ liệu có thể chạm BPS dù TCP connections ít. So đúng product/SKU limits và metrics; 1-minute average có thể che microburst ở giây ngắn.

**Thêm public IP không luôn tăng PPS/BPS tuyến tính**. Nếu bottleneck ở VM NIC, proxy CPU, node softirq hoặc remote rate-limit, tăng NAT IP không sửa đúng tầng.

### 14.2. New connections/s khác concurrent connections

Một batch job mở/đóng TCP/TLS cho mỗi HTTP request có thể tạo hàng nghìn allocations/giây dù số active ít. Long-lived sockets nhiều tạo occupancy cao nhưng ít churn. Phải đo attempts/s, active mappings, allocation failures, idle timeouts và remote accept rate, không chỉ requests-per-second.

### 14.3. Phân bổ tài nguyên có thể theo nhiều trục

- **Per destination tuple:** một SaaS IP:443 nóng.
- **Per source VM/node/Pod:** provider cấp translated port blocks.
- **Per gateway/public egress IP:** nhiều workloads dùng chung.
- **Per region/zone/resource SKU:** quota và capacity riêng.
- **Per node/VM conntrack:** table state cục bộ trước gateway.
- **Per upstream proxy pool:** proxy chạm connection/concurrency limits.

Phải xác minh chính xác **hạn mức nào đã chạm**. Tăng replicas có thể tạo thêm connections và làm SNAT pressure xấu hơn.

### 14.4. Middlebox idle-timeout chain

~~~text
Client -> node conntrack -> cloud NAT -> egress firewall
       -> remote LB -> remote proxy -> API
~~~

Chặng có idle timeout ngắn nhất có thể đóng state trước khi app connection pool hết idle lifetime. Nếu chỉ fail sau khoảng idle ổn định và **new connection succeeds**, kiểm FIN/RST source, timeout configs, TCP/application keepalives, retries. Đừng mặc định cloud NAT có timeout ngắn nhất.

### 14.5. Egress IP allowlist, remote rate limits và DNS

SaaS có thể whitelist public NAT IP. HA failover hoặc thêm public IP khiến một nguồn mới **không được phép**, dẫn tới TCP reset, TLS failure hoặc HTTP 403 tùy remote security. HTTP 429 thường là API quota/rate limit, không phải chứng cứ cạn translated ports. Một API dùng nhiều A/AAAA có thể khiến workload đi **nhiều egress routes**; đo actual IP/transport.

### 14.6. IPv6, NAT64 và PMTUD

Dual-stack app ưu tiên AAAA có thể đi IPv6 direct không qua IPv4 NAT; NAT64 phục vụ IPv6-to-IPv4 lại có quotas khác. Khi TCP handshake OK nhưng payload lớn đứng, kiểm MTU/PMTUD, tunnel overhead, ICMP Packet Too Big, TLS record sizes; không gán mọi upload stall cho SNAT ports.

## 15. Bảng phân biệt lỗi kết nối theo lớp

| Lỗi/symptom | Nguyên nhân khả dĩ | Bằng chứng cần |
| --- | --- | --- |
| DNS `EAI_AGAIN`/NXDOMAIN | Resolver, split DNS, cache | Query server/rcode, actual A/AAAA |
| `Network is unreachable` | Local route/interface/policy | `ip route get`, effective subnet route |
| `EADDRNOTAVAIL` | Local ephemeral source IP/port/bind | Socket ports, syscall errno, OS limits |
| `EMFILE`/`ENFILE` | File descriptor exhaustion | Process/system FD counters |
| Nhiều SYN-SENT, không SYN-ACK | Firewall, NAT, asymmetric return, remote | Client capture, gateway metrics, server ingress |
| NAT allocation metric tăng | Managed SNAT mapping resource | Resource ID, metric semantics, flow/time |
| Node conntrack insert_failed | Node resource pressure | Kernel/CNI counters, logs |
| TCP RST/refused | Listener, middlebox, remote policy | Directional capture, remote logs |
| Idle socket reset | NAT/LB/proxy/server idle-timeout | Close source, idle duration, TCP state |
| TLS cert error | CA, SNI, system time, intercept | TLS verify/chain, proxy context |
| HTTP 429 | SaaS/account quota | Response headers, provider rate limits |
| HTTP 403 | Auth, WAF, public egress IP allowlist | Remote security/app logs |
| HTTP 502/503/504 | Proxy/backend/upstream resource | Per-hop logs/TTFB/request ID |
| UDP/443 fail, HTTP2 TCP OK | QUIC/UDP policy, NAT/MTU | Actual UDP flow and fallback |
| Only one zone fails | Route, NAT resource/availability, policy | Per-zone IDs/effective routes/metrics |
| Only one node fails | CNI/node conntrack, per-source ports | Node-local and gateway data |

Một error string có thể phát sinh từ nhiều lớp, nhất là `connect timeout`/`connection reset`. **Không suy root cause chỉ từ chữ “network” trong exception.**

## 16. Quy trình chẩn đoán theo ranh giới với điều kiện dừng

### Bước 1 — Chốt source và destination

Ghi VM/Pod instance, subnet/zone, actual destination IP:port/protocol, source node/namespace, request ID và time. Với DNS/CDN nhiều IP, phân loại theo IP đích thay vì chỉ FQDN. Nếu dùng proxy, actual remote peer có thể là proxy.

### Bước 2 — Đọc effective route và policy

Kiểm host route + cloud subnet route/NAT association, gateway state/public egress IP, SG/NSG/NACL/CNI/firewall policy. Nếu route blackhole hoặc explicit DENY có log, dừng tại chặng đó; không vội kiểm NAT port pressure.

### Bước 3 — Kiểm local resources trước cloud NAT

Đọc app syscall errno, process FD, local ephemeral range, socket states; với Kubernetes kiểm node conntrack/eBPF map occupancy, node masquerade. Nếu lỗi local xảy ra **trước khi SYN được gửi**, cloud NAT chưa phải điểm lỗi đầu tiên.

### Bước 4 — Kiểm đúng NAT metrics và quota

Chọn NAT resource ID/zone nguồn thực. Lấy allocation failures, active/new connections, idle timeouts, packet drops, PPS/BPS; đối chiếu concurrent sockets theo source/destination và port allocation model của provider. **Thiếu metric hoặc quyền là UNKNOWN**, không mặc định 0.

### Bước 5 — Chứng minh chặng rơi bằng nguồn + cloud + remote

- Client phát SYN, remote không thấy translated SYN: kiểm route, policy, NAT allocation, capture coverage.
- Remote thấy SYN-ACK rời nhưng client không nhận: kiểm reverse translation, return route, stateless ACL.
- TCP established nhưng TLS fails: kiểm cert/SNI/proxy/mTLS.
- HTTP 429/503: chuyển sang remote/provider API throttling hoặc upstream.
- Chỉ fail sau idle: đo connection idle lifetime, FIN/RST và reconnect.

Không bật trace rộng trước khi đặt giả thuyết cần bác bỏ.

### Bước 6 — Đặt hai giả thuyết có thể bác bỏ

~~~text
H1: NAT gateway thiếu ports cho 203.0.113.40:443/TCP.
Expected: allocation failures cùng thời điểm/đúng gateway,
          new TCP fails under concurrency, existing flows can survive,
          node conntrack/local sockets not full.
Falsify: provider metric reliable shows no failures,
         app errors occur locally without SYN,
         or remote returns explicit HTTP 429 for failing request.

H2: SaaS remote allowlist denies a new public egress IP.
Expected: gateway port metrics healthy, deny events tied to new public IP,
          source zones/gateways using other allowlisted IP succeed.
Falsify: remote accepts this IP for same target/protocol,
         strong gateway allocation failure evidence instead.
~~~

**Phép bác bỏ phải dựa trên telemetry đủ coverage**. Missing logs/metric không đủ để phủ nhận H1/H2.

### Bước 7 — Thay đúng một nhóm biến và đo lại

Chọn một change hẹp nhất có owner/approval, canary/rollback, chi phí/egress IP allowlist và test plan. Đo sau bằng cùng source/gateway/dest/protocol/load: allocation failures, TCP success, HTTP success, errors, latency, node counters và remote response. Một `curl` 200 đơn lẻ không chứng minh hết intermittent failures.

## 17. Biện pháp sau khi đã xác minh loại giới hạn

### 17.1. Managed NAT port allocation pressure

1. **Giảm fan-out và churn:** pool có giới hạn, HTTP/2/gRPC reuse khi phù hợp, backoff/jitter và retry budget; không giữ idle pools vô hạn.
2. **Phân tải hợp lệ:** qua nhiều gateways/egress IPs hoặc destinations nếu provider/API contract và HA design hỗ trợ.
3. **Mở rộng resource đúng model:** thêm IPs, đổi port allocation settings/quota hoặc phân bổ subnet/zone chỉ khi metrics xác minh và có approval.
4. **Giữ chính sách an toàn:** egress allowlists, TLS/Host, cloud cost, route precedence, audit, rollback.
5. **Canary và hậu kiểm:** kiểm new connection success, source public IP và port failures giảm theo cùng load.

Không giả định thêm một IP làm capacity nhân đôi nếu product phân bổ ports theo source/dest khác kỳ vọng.

### 17.2. Node conntrack hoặc eBPF map full

Xem node memory, table count/max, CNI identity, churn, connection timeouts và load per node. Giảm retry storm/cân tải trước; chỉ nâng limits có sizing/approval. Không chạy `conntrack -F` hoặc flush iptables trên production vì sẽ phá nhiều flows.

### 17.3. Client ephemeral ports/file descriptors cạn

Tối ưu process connection pool, close lifecycle, concurrency, bind behavior và FD management. Chỉ chỉnh ephemeral range/limits sau khi có syscall error, metrics và capacity plan; mở rộng giới hạn có thể che connection leak.

### 17.4. Idle-timeout mismatch

Đo thời gian idle, NAT/LB/proxy/app timeout và FIN/RST, cấu hình pool max idle, keepalive/heartbeat hợp lý hoặc reconnect-on-stale. Không tự bật ping quá dày làm giữ hàng triệu mappings.

### 17.5. Route/policy/remote IP allowlist sai

Sửa đúng next hop/rule/allowlist có approval; không mở all-egress/tắt firewall. Khi đổi egress IP, phối hợp SaaS allowlist và kiểm phục hồi từ tất cả zones/nodes liên quan.

### 17.6. Remote HTTP 429/503

Tôn trọng API quota/Retry-After khi có, giảm rate, backoff/jitter và phối hợp backend. **Tăng NAT capacity không sửa remote 429**, có thể làm backend nhận thêm tải và tệ hơn.


## 18. Mười ca điều tra thực tế: chọn đúng giới hạn trước khi sửa

### Ca A — Route private subnet trỏ nhầm next hop sau deploy

**Triệu chứng:** VM trong subnet `private-a` không kết nối được ra Internet HTTPS; các VM cùng VPC nhưng ở subnet khác vẫn truy cập bình thường.

**Dữ liệu:** VM `ip route get` chỉ thấy default virtual gateway hợp lệ; cloud effective subnet route đã đổi từ NAT gateway `nat-a` sang một virtual appliance không available. NAT `nat-a` metrics không tăng connection attempts trong cửa sổ lỗi; client phát SYN nhưng remote không nhận.

**Suy luận:** chặng đầu hỏng là **cloud route/next hop**, không phải thiếu SNAT ports. Thu route change audit logs, resource state và source subnet association, so time trước/sau deploy. Nếu cần khôi phục khẩn cấp, thay route theo approval và rollback plan. **Không tạo thêm NAT IP** khi traffic không đi vào NAT.

### Ca B — Stateless network ACL chặn return ephemeral ports

**Triệu chứng:** VM gửi SYN ra TCP/443 nhưng TCP handshake không hoàn tất, trong khi một rule outbound/443 đã allow.

**Dữ liệu:** source capture thấy SYN; server ingress thấy translated SYN và gửi SYN-ACK. Cloud NACL ở subnet nhận response có rule không cho phép ephemeral destination ports trên chiều return theo semantics **stateless**; security group stateful đã allow connection.

**Suy luận:** **return-path ACL** là giả thuyết mạnh, không phải NAT không cấp mapping (vì remote đã nhận translated SYN). Xác minh rule order, source/dest ranges, port mapping, chiều inbound/outbound trên subnet cụ thể và provider logging. Chỉ mở đúng ephemeral range/flow có policy approval, không mở all ingress.

### Ca C — AWS public NAT Gateway cạn ports khi gọi một SaaS IP

**Triệu chứng:** 600 worker pods cùng vùng gọi `203.0.113.40:443/TCP`, thất bại new connections tăng khi concurrency cao, các connections cũ vẫn truyền data.

**Dữ liệu:** route private subnet qua đúng NAT Gateway, destination IP cố định trong thời gian thử, node conntrack chưa đầy. CloudWatch metric `ErrorPortAllocation` tăng đúng interval/gateway; ở remote ingress không thấy SYN mới tương ứng failed attempts. Other API có destination IP khác vẫn tốt.

**Suy luận:** bằng chứng mạnh cho **SNAT port allocation pressure trên gateway/destination path**, nhưng vẫn cần đối chiếu metric definition và sample frequency. Đo actual connections/worker, retry rate, số NAT IP hiệu dụng, quota hiện hành. Ưu tiên giảm connection churn/pooling/concurrency trước, sau đó cân nhắc thêm NAT capacity/EIP hoặc phân tuyến theo approval. Không tuyên bố con số quota cố định cho mọi gateway SKU.

### Ca D — Google Cloud NAT một VM/node thiếu allocated ports

**Triệu chứng:** trong GKE hoặc VM fleet, chỉ một node có outbound TCP timeout khi job batch tăng tải; nodes khác cùng Cloud NAT khỏe.

**Dữ liệu:** Cloud NAT sử dụng port allocation mode có min/max per VM; một node có nhiều Pods/flows đến SaaS và allocation/usage metrics hoặc NAT logs cho thấy pressure/drops ở VM đó. Node conntrack không full; các node khác có headroom.

**Suy luận:** có thể là **per-VM NAT port allocation limit** chứ không phải gateway tổng mất kết nối. Đọc Cloud NAT config, current allocated ports, NAT IP pool, per-VM metrics, actual source NAT mapping. Giảm fanout của node nóng hoặc điều chỉnh allocation/scaling theo provider guidance và approval. Không coi Cloud Router là nơi packets đi qua để tcpdump.

### Ca E — Azure subnet gắn NAT Gateway nhưng outbound lại đi firewall

**Triệu chứng:** người vận hành thêm public IP vào Azure NAT Gateway vì nghĩ đang cạn SNAT, nhưng ứng dụng vẫn timeout; remote API thấy một egress IP của Azure Firewall/NVA.

**Dữ liệu:** subnet có NAT Gateway association, tuy nhiên effective route/UDR cho traffic đích dẫn qua một firewall/virtual appliance; firewall có per-rule deny hoặc proxy pool issue. NAT Gateway metrics không phản ánh flow đang lỗi.

**Suy luận:** **NAT association không thay cho actual path verification**. Kiểm UDR/effective routes, NSG, firewall connections/translation, remote observed egress IP và traffic source. Sửa firewall path hoặc policy phù hợp, không tiếp tục thêm NAT IP không được dùng.

### Ca F — Kubernetes node conntrack đầy trước managed NAT

**Triệu chứng:** một nhóm Pods trên node K8s liên tục báo TCP timeout khi job retry mạnh, nhưng NAT provider allocation metric không tăng.

**Dữ liệu:** CNI/host logs báo conntrack insertion failures, `nf_conntrack_count` sát `nf_conntrack_max`, outbound SYN từ Pod có nhưng không tới node egress boundary sau policy/NAT; những Pods ở node khác vẫn thành công.

**Suy luận:** bottleneck là **node/CNI conntrack**, không phải managed NAT. Kiểm Pod churn, connections/s, CNI map limits và memory; giải pháp ưu tiên giảm retries, connection reuse, phân tải và capacity planning. Không flush conntrack của node production vì có thể cắt hàng loạt connections.

### Ca G — Một application process hết ephemeral ports hoặc FD

**Triệu chứng:** process dùng một host liên tục tạo TCP connections tới cùng proxy; app logs có `EADDRNOTAVAIL` và đôi lúc `EMFILE`. Gateway metrics bình thường.

**Dữ liệu:** `ss` cho thấy nhiều sockets/time-wait, local ephemeral port range/process FD usage chạm giới hạn; connection failures xảy ra **trước khi có SYN** trong capture. Những process khác trên cùng VM vẫn hoạt động.

**Suy luận:** cần phân biệt **local ephemeral source ports** với **FD cap** qua errno/limits tương ứng; cả hai đều có thể có cùng lúc. Sửa connection lifecycle/reuse và pool, đo thực tế trước khi thay OS limits. Thêm NAT IP không tạo thêm local file descriptors.

### Ca H — gRPC stream hoặc pooled HTTP bị reset sau thời gian idle

**Triệu chứng:** request đầu tiên sau khi một service idle dài bị timeout/reset, request sau đó tạo TCP mới thành công; khi traffic liên tục không lỗi.

**Dữ liệu:** app pool giữ sockets lâu, node/NAT/proxy có idle timeout khác nhau; NAT idle-timeout metric hoặc proxy FIN/RST logs tăng trong khoảng phù hợp. TCP `ESTABLISHED` ở client trước retry không bảo đảm middlebox còn mapping.

**Suy luận:** ưu tiên **stale pooled connection/idle timeout mismatch**, không gọi port exhaustion nếu không có allocation error. Cân chỉnh pool idle lifetime, reconnect/backoff và keepalive hợp lý; đừng ping liên tục làm giữ hàng triệu NAT mappings không cần thiết.

### Ca I — Egress public IP đổi sau failover, SaaS allowlist chưa cập nhật

**Triệu chứng:** chỉ workloads ở một zone gọi API doanh nghiệp bị HTTP 403 hoặc connection reject sau HA event. Public NAT gateway vẫn healthy, allocations bình thường.

**Dữ liệu:** remote API logs thấy source public IP `198.51.100.13` mới, nhưng allowlist chỉ có `198.51.100.12`; requests dùng IP cũ thành công. Route/egress resource failover timeline khớp giờ lỗi.

**Suy luận:** lỗi ở **remote source-IP allowlist**, không phải NAT gateway thiếu ports. Phối hợp SaaS/network security cập nhật đúng list, giữ TLS/auth policy và test từ mọi zone/egress IP; không tắt firewall toàn bộ hoặc buộc traffic đi qua một zone mà không đánh giá HA.

### Ca J — IPv6/QUIC không sử dụng đường IPv4 NAT như HTTP/2

**Triệu chứng:** browser thỉnh thoảng chờ lâu rồi fallback, còn `curl --http2` qua TCP/443 luôn thành công. NAT Gateway IPv4 metrics ổn định.

**Dữ liệu:** browser kết nối UDP/443 tới AAAA/IPv6 hoặc dùng QUIC; IPv6 default route/policy hoặc UDP egress firewall không cho path đó; HTTP/2 TCP/IPv4 sau fallback dùng NAT IPv4 và thành công.

**Suy luận:** không thể dùng **IPv4 NAT Gateway healthy** để kết luận QUIC/IPv6 đã khỏe. Phải test giao thức thực, DNS A/AAAA, UDP/443, ICMPv6 PMTUD, IPv6 route và QUIC fallback. Sửa policy/path đúng loại traffic, không reset NAT IPv4.

### 18.1. Những điều các ca này có điểm chung

Mỗi ca bắt đầu bằng việc ghi **source, destination, thời điểm, transport, đường route dự kiến và thực tế**. Kết luận xuất phát từ **ranh giới đầu tiên có bằng chứng fail**, không từ tên tài nguyên xuất hiện trong sơ đồ cloud. Một hạ tầng có thể chứa NAT gateway, firewall và mesh proxy đồng thời, nhưng request có thể chỉ đi qua một phần.

## 19. Mười bài tập có hướng giải

### Bài 1 — Dùng toán để kiểm khả năng cạn port của một đích

Giả sử thiết kế đang test có quota **giả định** `Q=30.000` concurrent translated connections cho một public egress identity tới một destination tuple. Có `240` workers, mỗi worker mở `150` TCP connections đồng thời tới đúng `203.0.113.40:443/TCP`. Đặt mục tiêu headroom tối đa 75% quota.

**Hỏi:** cần bao nhiêu connections, vượt quota/headroom bao nhiêu?

**Giải:**

\[
C=240\times150=36\,000
\]

\[
C_{\mathrm{target}}=0.75\times30\,000=22\,500
\]

Vậy load 36.000 **vượt quota giả định 6.000** và vượt ngưỡng headroom 13.500. Muốn chẩn đoán thực, phải kiểm actual mapping distribution/NAT IP pools/provider quotas; kết quả là **bài toán mô hình**, không phải AWS/Azure/GCP quota. Đừng đề xuất chỉ tăng IP mà chưa biết allocation rules.

### Bài 2 — Vì sao không lấy 65.535 làm tổng số kết nối NAT?

Một gateway phục vụ 10.000 connections tới destination A:443 và 10.000 connections tới destination B:443 bằng một public IP. Một người nói “tổng tối đa là khoảng 65.000 nên còn 45.000”.

**Đáp án:** sai phương pháp. Port allocation có thể phụ thuộc **destination tuple, protocol, source VM, quota và port reuse rules**. Cùng translated port có thể được tái dùng với destinations khác nếu product cho phép, hoặc provider cấp blocks theo nguồn. Không thể suy tổng còn lại chỉ bằng phép trừ 65.535–20.000. Phải đọc provider quota/port usage metric và actual topology.

### Bài 3 — Xác định original/translated tuple qua hai lần SNAT

~~~text
Pod:     10.244.3.17:50122 -> 203.0.113.40:443
Node:    10.40.0.15:61224 -> 203.0.113.40:443
Remote:  198.51.100.12:43014 -> 203.0.113.40:443
~~~

**Hỏi:** để đối chiếu gateway resource, dùng source nào? Lọc remote ingress theo `10.244.3.17` có thấy request không?

**Đáp án:** cloud NAT có thể nhìn source **node `10.40.0.15:61224`** sau node SNAT, không phải Pod source. Remote ingress nhìn **public IP `198.51.100.12:43014`**. Lọc remote ingress bằng private Pod IP có thể rỗng. Cần mapping per stage, time/TCP signature và request ID; không tự tuyên bố ba flows khác nhau nếu NAT mapping chứng minh cùng connection.

### Bài 4 — Local ephemeral shortage hay managed NAT shortage?

~~~text
App connect(): EADDRNOTAVAIL
Source capture: no SYN for failed attempts
NAT allocation metric: zero for same interval with valid coverage
ss: many sockets to the same remote tuple
~~~

**Đáp án:** ưu tiên **local ephemeral bind/source port** (hoặc app bind policy) vì lỗi phát sinh trước packet/network. Kiểm OS ephemeral range, socket states, process FD, local IP bind và app pool/retry. Không tăng NAT IP trước. **Zero metric có giá trị chỉ khi coverage/resource ID/time đúng.**

### Bài 5 — Node conntrack đầy nhưng NAT metrics bình thường

~~~text
Node: nf_conntrack_count ~ nf_conntrack_max
Kernel/CNI: insert_failed or table full warnings
Provider NAT errors: no increase
Other nodes: connections work
~~~

**Đáp án:** node/CNI state pressure là giả thuyết mạnh; cần capture ở Pod→node egress, CNI counters và flow-specific errors. Cloud NAT có thể không nhận flows mới. Điều tra churn/retries, memory/limits, phân phối workloads. Không `conntrack -F` production.

### Bài 6 — Flow log ACCEPT chứng minh kết nối thành công?

~~~text
VM ENI flow logs: ACCEPT for 10.40.2.21 -> 203.0.113.40:443
Client: connect timeout
Remote server: no SYN seen
Provider NAT: port allocation error increased
~~~

**Đáp án:** `ACCEPT` chỉ cho biết flow không bị từ chối tại **điểm log cụ thể**, không xác minh NAT mapping hoặc delivery. Metric allocation pressure cùng window ủng hộ NAT issue nhưng phải kiểm route, remote coverage và exact NAT resource. Không dùng ACCEPT để tuyên bố backend đang cố tình drop.

### Bài 7 — Stateless return ACL

Remote server đã nhận translated SYN và gửi SYN-ACK. Client không nhận SYN-ACK; một subnet ACL inbound chặn destination ephemeral ports.

**Đáp án:** NAT đã tạo được translation ít nhất cho SYN mới, do đó giả thuyết **return-path stateless ACL** mạnh hơn port allocation exhaustion. Kiểm ACL order/ranges, route/asymmetry và actual ephemeral port before/after NAT. Chỉ mở cổng/phạm vi hợp lệ với approval, không bật all ingress.

### Bài 8 — Idle timeout khác allocation failure thế nào?

~~~text
Request after 12 min idle: first operation reset
Immediate reconnect: HTTP 200
NAT allocation errors: none
Idle timeout events: correlate with period
~~~

**Đáp án:** ưu tiên **stale socket mapping/idle timeout** ở NAT/LB/proxy/server; phân tích FIN/RST source và idle-time budgets. Điều chỉnh pool idle lifetime/reconnect/keepalive phù hợp, không thêm public IP làm giải pháp đầu tiên.

### Bài 9 — Một zone đổi egress IP sau failover

Zone A dùng `198.51.100.12` và remote SaaS allowlist có IP đó. Zone B failover sang `198.51.100.13` chưa được allowlist; remote trả 403.

**Đáp án:** NAT có thể hoạt động tốt, lỗi là **remote policy theo public source IP**. Kiểm source IP remote thực, IAM/API auth và remote allowlist, change timeline; phối hợp cập nhật danh sách. Không mặc định 403 do NAT quota hay DNS.

### Bài 10 — Tạo kế hoạch kiểm chứng không làm gián đoạn production

Ticket: “Vào giờ cao điểm, 15% calls HTTPS đến một SaaS thất bại. Có AWS NAT Gateway, Kubernetes, Envoy egress gateway và proxy dùng pool kết nối. Không có quyền sửa route/firewall.”

**Hướng giải — mười hai bước:**

1. Xác định source Pod/UID/node/namespace và actual client behavior.
2. Ghi FQDN, A/AAAA, actual IP:443/TCP, Proxy/Host/SNI.
3. Lấy request IDs, errors theo tầng DNS/connect/TLS/HTTP.
4. Đọc app pool size, active/idle connections, retries/new attempts/s.
5. Xác định Pod→node SNAT policy, actual source node IP.
6. Đọc node conntrack count/max và insertion/drop telemetry theo quyền.
7. Đọc Envoy egress proxy downstream/upstream pool, queue và statuses.
8. Đọc cloud effective subnet route để xác định traffic có thật qua NAT hay proxy.
9. Lấy đúng NAT gateway ID và CloudWatch port/allocation/drop/idle metrics.
10. Đối chiếu remote SaaS logs/public egress IP và HTTP 429/503 nếu có.
11. Chọn hai H1/H2 có phép đo bác bỏ, ghi gaps/permissions.
12. Đề xuất ít xâm lấn: giới hạn retries/pool canary hoặc capacity change có owner/approval/rollback; đo lại theo cùng load/endpoint.

**Không đạt** nếu chỉ nói “mở SG toàn bộ, restart NAT và tăng timeout cho tới khi hết lỗi”. Một lần reset có thể xóa bằng chứng nhưng không giải quyết allocation/resource bottleneck.



## 20. Dashboard và cảnh báo trước khi người dùng gặp lỗi

Một dashboard egress tốt phải đặt cạnh nhau **application errors/connection attempts**, **VM/Pod/node conntrack và local ports**, **managed NAT gateway allocation/throughput**, cùng **remote API responses/allowlist**.

~~~mermaid
flowchart LR
    A["Application<br/>errors, retries, pools"] --> B["Node/VM<br/>sockets, conntrack, CNI"]
    B --> C["Cloud NAT<br/>port allocations, active, PPS/BPS"]
    C --> D["External API<br/>403/429/503, allowlist"]
~~~

### 20.1. Metrics và dimensions cần có

| Tầng | Nhóm theo | Chỉ số tiêu biểu |
| --- | --- | --- |
| App | Workload/version, source zone, actual destination IP:port, protocol | New connect errors, pool occupancy, retries, HTTP statuses, latency |
| Node/VM | Node/zone, source identity, CNI path | Conntrack count/max/insert_failed, socket FD/ports, drops |
| Managed NAT | Provider/resource ID, region/zone, public egress IP | Port allocation failures, active flows, idle timeouts, PPS/BPS, packet drops |
| Proxy/firewall | Proxy ID, upstream, rule/source identity | Upstream connect errors, policy rejects, queue, 502/503 |
| Remote API | SaaS account/endpoint, observed public source IP | TCP acceptance, allowlist denies, HTTP 429/403/5xx |

Không gắn Authorization tokens hay request URL chứa dữ liệu nhạy cảm vào metric labels. Khi SaaS CDN đổi IP, giữ FQDN **và actual remote IP**, nhưng cân đối cardinality, retention và chi phí.

### 20.2. Alert gắn triệu chứng với tài nguyên

- Connect timeout rate tăng theo source-zone-destination cùng NAT allocation failures.
- Node conntrack insert failures hoặc utilization chạm guardrail; gateway NAT metric có thể vẫn bình thường.
- New connections/s và retry fan-out tăng, proxy pending upstream requests cao.
- PPS/BPS hoặc drops gần ngưỡng product, có xem metric definition/aggregation.
- Egress public IP/route/NAT association vừa đổi mà remote SaaS allowlist không theo kịp.
- Chỉ IPv6/QUIC hoặc một node/zone có errors, trong khi IPv4 TCP ổn.

**Phân biệt zero với thiếu dữ liệu:** `0` = có sample bằng zero; `N/A` = không có sample; `DENIED` = thiếu quyền; `STALE` = sample quá cũ. Allocation error tăng là **early warning** nhưng không tự chứng minh user impact; app timeout tăng với gateway metric 0 vẫn cần kiểm path khác và coverage.

## 21. Capacity planning: đếm đúng thứ cần cấp

### 21.1. Số concurrent connections theo destination

Nếu có `N` replicas, mỗi replica giữ trung bình `c` connections đồng thời tới **một đích cụ thể**, có thể ước lượng:

\[
C_{\mathrm{expected}}=N\times c
\]

Nhưng workloads có nhiều destinations phải lập một vector:

\[
\boldsymbol{C} = \{C(d_1,p_1,\mathrm{TCP}),\,C(d_2,p_2,\mathrm{TCP}),\,\ldots\}
\]

Tổng \(\sum C\) có thể che **một destination hotspot**. Thống kê đồng thời **new connection attempts/s, active mappings, idle mappings, gRPC streams và HTTP requests** để không lấy requests/s thay connections.

### 21.2. Headroom và burst factor

Nếu đã xác minh provider/resource/config cho effective capacity `Q` và chọn mức khai thác `h`, điều kiện mục tiêu:

\[
C_{\mathrm{peak}} < h Q
\]

Ví dụ `h=0.75` là **giả định vận hành để minh họa**, không phải SLO/quota provider. Cần cộng traffic của **mọi workload chia sẻ gateway**, retry storms, HPA scale-out, batch schedules, rollout v1/v2 overlap và mapping retention. Một failover zone có thể dồn nguồn lên một gateway, nên kiểm **N-1/zone-failure capacity**.

### 21.3. Không quên throughput/PPS/new-connection rates

Gateway còn chịu bandwidth, PPS, connection-creation/allocated-port rules và remote API capacity. Một job gói nhỏ tốc độ cao có thể chạm PPS trước BPS; backup throughput cao nhưng ít connections có thể chạm BPS. Công thức port capacity không tự giải thích hết các bottlenecks. Theo dõi burst thời gian ngắn, vì 1-minute averages có thể che vài giây saturation.

### 21.4. Phân bổ NAT IP/gateways an toàn

Các biện pháp có thể gồm:

- Bổ sung NAT/public IP resources **khi provider hỗ trợ và có bằng chứng allocation efficiency**;
- Phân chia workloads/subnets/zones qua các egress resources có HA, tránh một hotspot;
- Dùng private endpoints cho traffic private service khi có thiết kế phù hợp;
- Giảm app fan-out/retries, quản lý connection pools và HTTP/2 reuse;
- Đảm bảo SaaS IP allowlist, region, route precedence, cloud charges và TLS policy trước khi đổi public egress IP.

**Thêm một IP không mặc định nhân đôi cổng hiệu dụng.** Resource quotas có thể theo VM, destination, port block hoặc gateway tổng; kiểm metrics sau canary.

### 21.5. Load test có giới hạn và được phép

Không tạo hàng chục nghìn TCP connections tới SaaS bên ngoài khi chưa có quyền và hợp đồng. Dùng **test endpoint do nhóm sở hữu**, giới hạn concurrency/connection rate/duration và có stop conditions, chọn staging/isolation khi khả thi. Đo app connect timeout, gateway allocation errors, node conntrack, PPS/BPS, remote acceptance, HTTP latency và thời gian phục hồi mappings sau tải.

## 22. Thay đổi an toàn, canary và rollback

### 22.1. Điều kiện trước thay đổi

Phải xác định:

1. **Root cause hypothesis** và những chứng cứ đã có/thiếu;
2. **Component owner**: app pool, node/CNI, NAT resource, firewall, proxy, route hoặc SaaS;
3. **Impact scope**: cùng gateway có bao nhiêu workloads, zones, public source IPs;
4. **Approval và security consequences**: IP allowlist, internet egress, private routes, mTLS;
5. **Chi phí và vận hành**: public IP, NAT transfer/processing, logging, egress pricing;
6. **Canary/rollback**: subnet/replica được thử, điều kiện dừng, kết nối đang tồn tại;
7. **Before/after proof**: same destination/protocol/source/load với sample count và timestamps.

### 22.2. Không thay nhiều nhóm biến đồng thời

Đổi NAT IP, default route, node conntrack limit và app retry policy cùng lúc có thể làm timeout biến mất, nhưng **không chứng minh nguyên nhân** và khó rollback. Trong khẩn cấp có thể cần khôi phục nhiều thứ, khi ấy thu baseline tối thiểu và ghi tại sao không thể cô lập biến. Trong routine troubleshooting, thay nhóm nhỏ nhất có thể, canary và đo tác động phụ.

### 22.3. Những hành động không nên dùng như phép thử đầu tiên

~~~text
Do not run without an authorized change plan:
- Delete or recreate managed NAT gateway
- Replace default routes for entire private subnet/VPC/VNet
- Disable firewall, NSG, SG, NACL, CNI or egress security controls
- Flush node conntrack or iptables/nftables state
- Restart all CNI agents or egress gateway proxies
- Change public egress IP without remote allowlist coordination
- Disable IPv6 or UDP/QUIC cluster-wide just to mask one path
- Run unbounded traffic generators against third-party SaaS
~~~

NAT IP/route thay đổi có thể làm **ongoing TCP connections mất translation state** và gián đoạn rộng hơn sự cố ban đầu. Không xóa gateway chỉ vì metric mất sample; có thể logging delay hoặc policy khác đã chặn traffic.

### 22.4. Mẫu đo trước/sau

~~~text
BEFORE (UTC window):
  Source workload/Pod/node/zone, NAT resource and public IP:
  Destination actual IP:port/protocol, Host/SNI:
  Concurrent connections, new attempts/s, retry rate:
  NAT allocation failures, conntrack errors, PPS/BPS:
  TCP connect success, HTTP success/429/503, p50/p95/p99:

CHANGE:
  Exact object/config/version, owner, approval, canary and rollback:
  Impact to route, source public IP, firewall and SaaS allowlist:

AFTER (comparable window):
  Same source/dest/protocol/load and sample count:
  NAT failures, node counters, app success/timeout, latency:
  Other services/zones and long-lived connections:
  Unknowns and follow-up:
~~~

Với CDN/DNS load balancing, đích IP có thể đổi giữa hai cửa sổ; ghi khác biệt trước khi kết luận “giảm X% lỗi NAT” chỉ từ metrics tổng. Một `curl` HTTP 200 sau restart không đủ chứng minh hết intermittent failures.


## 23. Những ngộ nhận thường dẫn đến sửa sai NAT

| Ngộ nhận | Điều cần nói chính xác hơn |
| --- | --- |
| “Private subnet outbound luôn qua NAT.” | Private endpoints, transit/VPN và IPv6 direct có thể bypass |
| “Host có default route nghĩa cloud NAT path đúng.” | Kiểm subnet effective route và NAT association |
| “Có NAT gateway trong VPC nghĩa workload đang dùng nó.” | Route/proxy/source subnet và actual remote egress IP |
| “NAT có public IP là inbound mở tự động.” | Outbound SNAT không tự tạo public ingress |
| “Source port 16-bit nên gateway có tối đa ~65k connections tổng.” | Port reuse/quota có thể theo destination/source/IP/provider |
| “Một NAT IP luôn có cùng giới hạn 55k.” | Phải tra đúng product/resource/quota/destination semantics |
| “Thêm public IP luôn gấp đôi capacity.” | Còn phụ thuộc allocation rules, per-VM quotas và bottleneck khác |
| “NAT port exhaustion khiến mọi destinations cùng fail.” | Hot destination có thể fail khi đích khác còn khỏe |
| “Cloud NAT metrics bằng 0 chứng minh egress tốt.” | Traffic bypass, data missing hoặc drop trước gateway |
| “Flow log ACCEPT nghĩa remote server đã nhận SYN.” | Chỉ policy verdict tại điểm ghi flow log |
| “Không thấy SYN remote tức NAT hết ports.” | Route, ACL, capture coverage hoặc remote filtering cũng có thể |
| “Remote sẽ thấy private Pod IP.” | SNAT có thể đổi IP/port hai lần qua node và gateway |
| “Node conntrack full thì cần thêm NAT EIP.” | Node có thể drop packet trước cloud NAT |
| “EADDRNOTAVAIL nghĩa cloud gateway cạn port.” | Đây thường là lỗi bind/source local trước SYN |
| “Nhiều TIME_WAIT trên host chắc NAT provider hết mapping.” | Local TCP state khác provider NAT retention |
| “HTTP 429 là dấu hiệu cạn SNAT.” | Thường API rate quota; L7 đã nhận request |
| “HTTP 403 nghĩa Security Group chặn.” | Có thể auth/WAF/SaaS egress IP allowlist |
| “TCP Established nghĩa TLS/HTTP hoạt động.” | Cert/SNI/mTLS/proxy/backend vẫn có thể lỗi |
| “Client socket ESTABLISHED nghĩa NAT còn state.” | Middlebox idle timeout có thể hết trước client |
| “TCP keepalive sẽ chữa mọi idle reset.” | Timer/policy/connection pool phải phù hợp |
| “Tăng retry luôn tăng success.” | Retry storm tăng SNAT/remote pressure và side effects |
| “HTTP/2 reuse giảm connections nên không cần monitoring.” | Streams/pools/upstream quotas vẫn có giới hạn |
| “Cloud Router là VM làm NAT dataplane.” | Google Cloud NAT có data plane phân tán |
| “Azure subnet có NAT association tức mọi traffic đi qua NAT.” | UDR/effective route/firewall/private routes vẫn chi phối |
| “AWS NAT Gateway có SG giống VM.” | SG gắn với workload ENI; NAT path còn NACL/policy khác |
| “IPv4 NAT khỏe nghĩa IPv6/QUIC khỏe.” | Address family và transport đi đường khác |
| “Tăng replicas chắc giải quyết outbound timeout.” | Port/conntrack load có thể tăng với fan-out |
| “Một curl 200 sau reset đủ xác minh RCA.” | Cần same-path/time/load, nhiều mẫu và metric phù hợp |

### 23.1. Quy tắc tự kiểm trước khi phát biểu root cause

Một kết luận cần có **đúng NAT resource**, **source/destination/port/protocol**, **time window**, **trạng thái local/node**, **route/policy**, **provider metric definition**, **remote-side evidence**. Nếu thiếu một nguồn quan trọng, ghi **VERIFIED/LIKELY/UNKNOWN** theo mức bằng chứng; không tự lấp khoảng trống bằng giả định.

## 24. Mẫu phiếu điều tra NAT gateway và egress

~~~text
Incident ID / severity / owner / time zone:
Cloud provider/account/subscription/project, region and zone:
Source Pod/VM/node/instance ID, subnet/ENI, original source IP:
Application/FQDN, actual destination IP:port/protocol:
DNS resolver, A/AAAA, proxy/egress gateway, Host/SNI:
Original 5-tuple, post-node-SNAT 5-tuple if any:
Cloud effective route for destination, gateway next hop:
Managed NAT ID/state, subnet association, effective public IP(s):
IPv6/NAT64/private endpoint/VPN bypass possibilities:
Security groups/NSGs/NACLs/firewall/CNI/mesh verdicts:
Client connect errno, process FD, ephemeral range:
Connections by destination, active/idle pool, new attempts/s:
Node conntrack count/max and insertion/drop metrics:
Provider NAT capacity model/quota/IP allocation at incident time:
NAT metrics with definitions, units and aggregation period:
Allocation errors, active/new connections, idle-timeout counts:
Packets drops, PPS/BPS, performance capacity:
Flow logs coverage and ACCEPT/REJECT sample status:
Source packet capture, remote ingress visibility:
Original/translated/outer tuple mapping and timestamps:
Remote public egress IP seen and SaaS allowlist:
Remote TCP acceptance, TLS alerts, HTTP 429/403/503/504:
App request IDs, retry attempts, response times:
IPv4 vs IPv6 and TCP vs UDP/QUIC behavior:
Clock quality; sample gaps, permission errors, absent metrics:
First confirmed good boundary and first failing boundary:
H1 and supporting/falsifying evidence:
H2 and supporting/falsifying evidence:
Conclusion VERIFIED/LIKELY/UNKNOWN, unresolved gaps:
Proposed targeted remediation, owner, approval and rollback:
Before/after same source, destination, load and time windows:
Evidence access/redaction/retention and follow-up monitor:
~~~

### 24.1. Ví dụ kết luận có thể được kiểm chứng

> “Trong 10:05–10:13 UTC, workload `payments-client` thuộc subnet `private-a` tạo nhiều TCP connections tới một đích `203.0.113.40:443` qua NAT gateway `nat-a`. Node conntrack chưa báo insertion failures, cloud route và policy không thay đổi. Provider NAT metrics có port allocation failures tăng đồng thời new connection attempts, còn server ingress thiếu một phần SYN mới. **SNAT allocation pressure là giả thuyết mạnh** cho new connections; cần xác nhận port allocation model per-destination và coverage remote capture. Đề xuất canary giảm fan-out/retry bursts, đo metric và client success trước khi tăng NAT IP capacity.”

Cách báo cáo này giữ **sự khác biệt giữa bằng chứng mạnh và chứng minh tuyệt đối**; không nói mọi lỗi đều do NAT nếu chưa tách HTTP 429, proxy timeouts hoặc route khác.

### 24.2. Ví dụ cần báo chưa đủ chứng cứ

> “Workload `orders-worker` báo HTTPS timeout. VPC có NAT gateway nhưng source app dùng HTTP proxy và chưa xác minh effective subnet route. Không có NAT metric trong cửa sổ đang điều tra, chưa biết gateway bị bypass hay logging thiếu. **Chưa đủ căn cứ kết luận SNAT ports cạn.** Bước tiếp theo là xác minh actual socket peer/proxy path, route next hop và public source IP ở remote.”

Kết luận **UNKNOWN kèm phép đo tiếp theo** tốt hơn một root cause không có evidence.

## 25. Tổng kết: bằng chứng trước khi tăng NAT capacity

- **Egress là đường đi của flow**, không phải tên một tài nguyên. Xác minh IP/route/subnet, policy, private endpoints, proxy và IPv4/IPv6 trước khi quy NAT.
- **SNAT thay source IP/port và giữ mapping chiều về**. Một connection Pod có thể bị node SNAT rồi managed cloud NAT; 5-tuples ở các điểm quan sát có thể khác.
- **Cổng SNAT hữu hạn nhưng không có một trần 65k connections chung.** Capacity có thể theo destination IP:port:protocol, source VM/node, egress IP, region và provider allocation mode.
- **Phân biệt ba tầng thiếu tài nguyên:** local ephemeral ports/FD, node conntrack/CNI, managed NAT port allocation. Không dùng thêm public IP để chữa local `EADDRNOTAVAIL`.
- **Concurrent connections, new-connection rate, PPS/BPS và idle timeouts** đều có thể là giới hạn độc lập. Pool/reuse/retry/backoff cần được thiết kế theo tải và chính sách đích.
- **AWS, Azure và Google Cloud có mô hình resource/route/metric khác nhau.** Đọc quota theo đúng product/version/config; không áp metric tên giống nhau như một đơn vị chung.
- **Flow log ACCEPT không là bằng chứng HTTP thành công.** Ghép client socket/capture, node/CNI và NAT metrics, remote ingress và request logs.
- **Không gộp lỗi NAT với DNS/TLS, SaaS 429/403/allowlist hoặc IPv6/QUIC**. Chúng có thể có cùng UI symptom nhưng điểm chặn khác nhau.
- **Capacity planning cần headroom và failover**, bởi HPA, rolling deployments và retry storms có thể dồn nhiều connection mappings vào một gateway hoặc đích.
- **Mọi thay đổi phải có evidence, owner, approval, canary, rollback và trước/sau**. Không flush conntrack, thay route, xóa NAT hoặc tắt firewall để đoán nguyên nhân.

**Nguyên tắc cuối:** trước khi kết luận “NAT gateway hết cổng” hoặc “egress bị chặn”, hãy trả lời **“flow nào từ nguồn nào tới IP:port:protocol nào, đi qua tài nguyên egress nào, bị dừng ở local socket, node conntrack, route/policy, SNAT allocation, return path hay remote API — và bằng chứng nào chứng minh ranh giới đó?”**. Chỉ khi tìm được điểm thất bại đầu tiên, mới sửa đúng tài nguyên và đo lại có kiểm soát.