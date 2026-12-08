# Kiểm tra lại từ nguồn gặp lỗi và các đường đi có liên quan

Một yêu cầu API từ Pod `checkout-7` tại zone B liên tục timeout. Nhóm vận hành phát hiện route đến backend bị thiếu và đã cập nhật bảng định tuyến. Từ bastion trong zone A, `curl https://api.example.com/health` trả HTTP 200; dashboard mạng chuyển xanh. Sự cố được tuyên bố “resolved”. Tuy nhiên, Pod `checkout-7` vẫn timeout vì nó dùng secondary interface và DNS trả private endpoint, còn bastion dùng public VIP. Thậm chí route vừa sửa lại khiến luồng trả lời của một dịch vụ khác đi qua firewall không có connection state.

Vấn đề không chỉ nằm ở bước sửa. Một thay đổi cấu hình có thể đúng mà **phép hậu kiểm sai nguồn, sai đường đi, sai protocol hoặc sai tiêu chí**. Kiểm lại thành công phải trả lời đồng thời: **người dùng/workload từng lỗi đã hoạt động chưa, gói tin đi và về qua đúng đường chưa, ứng dụng đã hoàn thành nghiệp vụ chưa, và thay đổi có làm hỏng luồng liên quan hoặc mở quyền truy cập trái chính sách không?**

Bài thuộc chương **Khắc phục và xác minh** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu của mô-đun là rèn quy trình chẩn đoán mạng từ triệu chứng và phạm vi ảnh hưởng, qua DNS, IP/routing, TCP, TLS, HTTP, packet capture và log, để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán. Nội dung tập trung vào **xác minh sau khắc phục (remediation validation)** bằng chứng từ nguồn từng gặp lỗi và các đường đi thực sự liên quan, không lấy việc “đã apply change” làm điều kiện đủ.

Các tên `api.example.com`, `db.example.com`, dải IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` và resource IDs là ví dụ tài liệu, không phải endpoint để gửi traffic. Chỉ thực hiện read-only probes, capture, cấu hình và canary trong phạm vi được cấp quyền; không tái hiện sự cố bằng request có side effect hoặc tăng tải production ngoài kế hoạch.

## 1. Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Nêu tiêu chí “fixed” ở ba tầng: **network path**, **transport/TLS** và **business outcome**, với thời điểm, source, destination và SLO rõ ràng.
2. Phân biệt **nguồn gặp lỗi thực tế** với máy bastion, monitoring agent, load balancer, node host và debug Pod có thể mang identity/network policy khác.
3. Chọn đúng source process/Pod/VM/NIC/IP family, DNS resolver, egress gateway, proxy/mesh, request identity và connection pool để phát lại phép thử tương đương.
4. Lần theo **forward path và return path** như hai vấn đề liên quan nhưng có thể bất đối xứng; xem NAT/conntrack/firewall state và source/destination tuples trước/sau dịch.
5. Tách các chặng **client→LB/proxy, proxy→backend, backend→database/third party** và health check path khi ứng dụng trả 502/503/504 hoặc gRPC errors.
6. Xây ma trận hậu kiểm có **positive controls**, **negative controls**, các cohorts/regions/zones/IPv4/IPv6 và mức tải tương ứng incident.
7. Dùng Linux/Windows/Kubernetes commands, cURL/openssl, flow logs, packet capture, LB/backend logs và tracing để xác minh đúng tầng.
8. Kiểm các thay đổi network security không biến một lỗi timeout thành **quyền truy cập quá rộng**.
9. Thiết kế canary, stop conditions, rollback, thời gian theo dõi, so sánh trước/sau và cách phân biệt hiệu ứng thay đổi với recovery ngẫu nhiên.
10. Viết biên bản có chứng cứ, mức độ chắc chắn, phần chưa xác minh, chủ sở hữu hậu kiểm và tiêu chuẩn đóng incident.

## 2. “Đã sửa” khác “đã kiểm chứng”

### 2.1. Bốn trạng thái cần tách

| Trạng thái | Minh chứng tối thiểu | Chưa đủ để tuyên bố |
| --- | --- | --- |
| **Change applied** | Route/ACL/DNS/SG/NVA config đã được ghi nhận đúng resource | Gói tin thực đi qua; nghiệp vụ đã phục hồi |
| **Control plane converged** | Effective route/next-hop/policy/endpoint state phản ánh cấu hình mới | Dataplane không drop; return path hợp lệ |
| **End-to-end communication passes** | Flow từ **đúng nguồn** tới đích với TCP/TLS/HTTP hoặc protocol thực thành công | Tất cả users/paths, sustained load và security vẫn đúng |
| **Service restored and safe** | User/business SLO hồi phục, các nhóm bị ảnh hưởng pass, negative controls còn deny, regression/rollback đã kiểm | Những rủi ro chưa quan sát hoàn toàn đã biến mất |

Một VM ping được gateway chỉ xác minh **một ICMP flow**. `Test-NetConnection` tới TCP/443 chỉ xác minh một TCP connect từ một source. HTTPS GET/health 200 chỉ xác minh URL/Host/identity/endpoint đó. Mỗi kết quả đều hữu ích nhưng phải ghi **phạm vi**, không nâng nó thành tuyên bố toàn hệ.

### 2.2. Định nghĩa giả thuyết và điều kiện nghiệm thu trước change

Ví dụ:

> Giả thuyết: subnet của Pod `checkout-7` thiếu đường về từ private backend, nên SYN-ACK không tới Pod. Sửa return route dự kiến phục hồi TCP/443 từ đúng Pod mà không mở inbound từ Internet. Hậu kiểm phải chứng minh packet đi/về, TLS hostname hợp lệ, GET `/api/readiness` và RPC nghiệp vụ read-only pass, 5xx giảm về baseline và direct public→backend vẫn bị chặn.

Điều kiện nghiệm thu nên có **phép đo xác minh chính**, **các đường đi liên quan**, **số mẫu và cửa sổ quan sát**, **ngưỡng chấp nhận**, **điều kiện rollback** và **người phê duyệt**. Đặt chỉ tiêu sau khi thấy kết quả dễ gây thiên lệch: chọn đúng test nào pass rồi gọi là fixed.

### 2.3. Ba loại outcome độc lập

- **Chức năng:** đúng HTTP/gRPC/SQL response, body/schema, authentication và action nghiệp vụ hợp lệ.
- **Hiệu năng/độ tin cậy:** success rate, p95/p99, timeout rate, retransmissions, connection establishment và capacity trong tải liên quan.
- **An toàn:** segmentation, least privilege, deny rules, nguồn không có quyền vẫn bị từ chối; audit/change consistency.

Một giải pháp “allow any/any” có thể làm HTTPS 200 nhưng **thất bại an toàn**. Một circuit breaker retry liên tục có thể tạm che lỗi user-facing nhưng gây overload downstream; đây chưa hẳn khắc phục bền vững.

## 3. Xác định đúng **nguồn từng gặp lỗi**

### 3.1. “Cùng VPC/VNet” không có nghĩa “cùng source”

Một bastion và ứng dụng ở cùng cloud region có thể khác:
- Subnet ID/CIDR, route table association, zone và next-hop gateway.
- Security group/NSG/NetworkPolicy, identity/role/serviceAccount và host firewall.
- Primary/secondary NIC hoặc IP source, IPv4/IPv6 và policy routing.
- Proxy/PAC, service mesh sidecar, egress gateway và NAT public IP.
- DNS resolver, search suffix, private DNS zone linking, runtime cache.
- Connection pool, old keep-alive socket, mTLS certificate hoặc TLS trust.
- Container namespace/CNI network overlay và exposed service port.

Một test thành công từ bastion chỉ trả lời: **bastion đã kết nối tới đích đó bằng flow đó**. Nó không nói gì chắc chắn về traffic từ workload `checkout-7`.

### 3.2. Ma trận định danh cần cố định

| Nhóm | Trường cần ghi | Vì sao quan trọng |
| --- | --- | --- |
| Process | App instance, PID, container/Pod, image/deploy version | Đúng caller và connection pool |
| Identity | Service account, IAM principal, mTLS cert, user auth scope | Identity-based network/app policies |
| L3/L4 | Source IP:port, selected remote IP:port, protocol, IPv4/v6 | Đúng 5-tuple, route/ACL/NAT rules |
| Interface | NIC/ENI, subnet, zone, namespace, host/Pod path | Không nhầm guest route với cloud fabric |
| Name service | FQDN, resolver, A/AAAA/CNAME, cached selected IP | Tránh test endpoint khác |
| L7 | URL/Host/SNI/ALPN, HTTP method/path, gRPC service/method | Virtual host, auth, backend selection |
| Time | UTC, event time, config version, connection age | Không so traffic cũ với config mới |
| Network middleboxes | Proxy, LB, NVA, NAT, VPN, peering/transit | Có nhiều legs và translated tuples |

### 3.3. Từ application process đến network namespace

Trên Kubernetes, PodIP có thể khác NodeIP; capture trên host `eth0` có thể thấy tunnel/SNAT chứ không thấy PodIP rõ ràng. Một debug Pod có `serviceAccount` hoặc NetworkPolicy khác chính Pod lỗi. Nếu không thể chạy test trong Pod production, có thể dùng **authorized ephemeral debug container** gắn đúng Pod/namespace hoặc dựa app/request logs, nhưng phải ghi các điểm chưa tương đương (UID, capabilities, sidecar interception, DNS identity, certificates).

Với Windows, dịch vụ chạy dưới service identity, proxy settings và NIC route selection có thể khác PowerShell của admin. Với Java, JVM DNS cache và HTTP connection pool vẫn có thể chọn IP cũ khi cURL mới resolve IP khác.

### 3.4. Nguồn là người dùng hay backend?

Một incident có thể bắt đầu từ browser user, qua CDN/LB tới API Pod, rồi API tới DB. “Nguồn từng gặp lỗi” tùy **leg bị lỗi**:
- User report: browser→edge.
- Error do LB 503: LB/proxy→backend.
- Application JDBC timeout: application Pod/VM→database.
- Webhook failure: third-party provider→ingress hoặc app→partner.

Không lấy một test backend→Internet làm đại diện inbound client→API, hoặc từ API Pod→DB làm đại diện client→LB.

## 4. Sơ đồ chặng kết nối trước khi hậu kiểm

~~~mermaid
flowchart LR
  USER["User/browser"] --> EDGE["CDN / LB VIP"]
  EDGE --> API["Proxy / API Pod"]
  API --> DB["Private database"]
  API --> PARTNER["External partner API"]
  API -. "DNS / service discovery" .-> DNS["Resolvers"]
  API -. "NAT / Firewall / egress" .-> NAT["Middleboxes"]
~~~

**Mỗi mũi tên có thể là TCP connection riêng**, với source IP, firewall rule, DNS target và retry behavior riêng. Việc phục hồi một leg có thể không phục hồi leg kế tiếp. Khi TLS terminate tại proxy, client→edge TLS cert và edge→backend TLS/mTLS là hai trust domains độc lập.

### 4.1. Tạo bảng flow từng leg

~~~text
Leg A — User -> public edge:
  source=user_public_IP:ephemeral
  dest=203.0.113.80:443
  TLS SNI=api.example.com
  result=HTTPS status, request-id

Leg B — Edge -> API:
  source=edge_private_IP:ephemeral
  dest=10.42.20.40:8080
  Host/path/health checker may differ
  result=upstream connect, HTTP status

Leg C — API -> database:
  source=10.42.10.25:ephemeral
  dest=10.42.30.15:5432
  result=TCP + JDBC auth/query

Leg D — API -> partner:
  source=10.42.10.25:ephemeral
  translated post-NAT source=PUBLIC_EGRESS_IP:port
  dest=198.51.100.40:443
  result=TLS + partner API
~~~

Địa chỉ là tài liệu giả định; không dùng chúng trực tiếp cho truy vấn ngoài môi trường thử nghiệm. Viết được sơ đồ và mapping pre/post-NAT sẽ giảm nguy cơ sửa route/failover cho một leg không có lỗi.

## 5. Forward path và return path: hai chiều phải cùng đúng

### 5.1. SYN đi tới đích chưa phải TCP connect thành công

~~~mermaid
sequenceDiagram
  participant C as Client workload
  participant FW as Stateful firewall/NAT
  participant S as Server
  C->>FW: SYN src 10.42.10.25:51834 dst 10.42.30.15:443
  FW->>S: SYN forwarded
  S-->>FW: SYN-ACK src 10.42.30.15:443
  Note over FW: Return rule/route/state determines delivery
  FW-->>C: SYN-ACK only when return path valid
  C->>S: ACK and application protocol
~~~

Nếu return route thiếu hoặc reply đi vòng qua **một stateful NVA khác**, client có thể chỉ thấy SYN retransmissions dù server đã nhận SYN và gửi SYN-ACK. Kiểm forward table của source **và** route từ destination trở về source/post-NAT address. Không gọi “route fixed” chỉ bằng `ip route get` ở client.

### 5.2. Stateless ACL và ephemeral return ports

Một client nguồn TCP/51834 gọi destination TCP/443; phản hồi từ server TCP/443 có **destination port 51834**. Stateful SG/NSG thường tự quản return flow, còn stateless ACL/NACL/packet filters cần rules hai chiều theo model. Sau khi mở TCP/443 outbound, phải xác minh reply không bị chặn ở ephemeral port dọc đường; không mở toàn TCP range/any-any vô điều kiện.

### 5.3. NAT state và asymmetry

Outbound SNAT có thể biến tuple:

~~~text
Before NAT:
  10.42.10.25:51834 -> 198.51.100.40:443

After NAT:
  203.0.113.80:42019 -> 198.51.100.40:443

Return observed by remote:
  198.51.100.40:443 -> 203.0.113.80:42019

NAT state restores return packet to:
  198.51.100.40:443 -> 10.42.10.25:51834
~~~

Một remote server có thể allowlist NAT public IP. Sau egress gateway change, **TCP route hợp lệ** nhưng remote ACL vẫn chặn public IP mới; hậu kiểm từ bastion có egress public IP khác không đại diện app. Nếu NAT port/state hết hạn hoặc asymmetric return bỏ qua NAT, initial SYN có thể đến nhưng reply không tới đúng nguồn.

### 5.4. Kiểm route model theo cloud provider

AWS subnet route tables/main associations, Azure UDR/system/BGP effective routes và GCP VPC routes có semantics khác nhau. Một screenshot route object tồn tại chưa chắc route đó áp cho **đúng source NIC/subnet**. Với NVA/Transit/VPN, cloud-side reachable chưa chứng minh appliance/firewall/on-prem route đã forward hay response quay về. Chỉ sử dụng provider tooling theo version và phạm vi resource hỗ trợ; không suy kết quả control-plane tương đương packet thực.

## 6. Lập baseline trước và sau khi sửa

### 6.1. Những gì phải giữ nguyên để so công bằng

- **Nguồn:** cùng workload/instance/Pod/zone, hoặc canary có network identity tương đương và ghi sai khác.
- **Đích:** cùng DNS-selected remote IP hoặc chia riêng old/new IP nếu DNS đổi.
- **Giao thức:** TCP/UDP, HTTP/1.1 vs HTTP/2/gRPC, TLS/mTLS, auth.
- **Yêu cầu:** cùng hostname/SNI, method/path, payload class và timeout.
- **Điều kiện:** tải, thời điểm, số lượng retries, connection reuse/new connection và backend version.
- **Chỉ số:** success/error rate, p95/p99 latency, timeouts, retransmissions, TLS errors, backend health và network verdicts.

Không so trước đổi HTTP POST nghiệp vụ với sau đổi GET /health rồi gọi SLO hồi phục. Nếu không thể tái hiện source/payload nguyên bản, ghi giới hạn và bổ sung passive production telemetry sau change.

### 6.2. Bảng “trước—sau—đủ chứng minh?”

| Chỉ số | Trước thay đổi | Sau thay đổi | Kết luận đúng |
| --- | --- | --- | --- |
| Source Pod → DB TCP SYN-ACK | Timeout | Handshake pass | Đường TCP cụ thể đã phục hồi |
| TLS hostname verified | Fail | Pass | TLS identity khớp URL đã thử |
| `GET /api/items` | 503 | 200 + body hợp lệ | Request read-only đã phục hồi |
| p95 business latency | 2.5s | 180ms | Cải thiện ở cửa sổ so được |
| Failed attempts / total | 800/1000 | 1/1000 | Cải thiện mạnh, cần kiểm cohort/tải |
| Disallowed source → DB | Deny | Deny | Security negative control giữ nguyên |
| Backends in zone B | 0/3 healthy | 3/3 healthy | Backend health phục hồi, còn cần traffic test |
| NAT drop counters | Tăng | Không tăng trong giờ cao điểm | Có cải thiện nếu cùng rate/flow |

Đừng ghi số liệu giả định này thành kết quả thật; mỗi dấu tick phải có log/metric/test run ID và thời gian. “0 errors trên 3 requests” **không** đủ kết luận tỷ lệ lỗi thấp khi sự cố trước chỉ 1%.

### 6.3. Phân biệt khôi phục tự nhiên và tác động change

Một upstream có thể tự phục hồi đúng lúc bạn sửa route, hoặc LB health flap biến mất khi traffic giảm. Vì vậy:
- So **matched client/cohort** trước và sau; nếu có safe holdout/canary đối chứng, theo dõi song song.
- Ghi config version, apply time, convergence và telemetry event time.
- Kiểm matched drop rule/packet path biến mất sau change, không chỉ user errors giảm.
- Nêu được cơ chế nhân quả: “Route return X thay từ deny/unreachable sang Y; server SYN-ACK nay tới app NIC” mạnh hơn “dashboard xanh sau khi restart”.

### 6.4. Xác minh cả hành vi mà change **không** được phép thay

Một thay đổi shared route, NAT hoặc firewall có thể ảnh hưởng nhiều subnets, service accounts, AZs và ports. Test pass cho nguồn lỗi ban đầu là **điều kiện cần**, chưa đủ nếu có blast radius liên quan. Lập danh sách các luồng ảnh hưởng trực tiếp và những luồng cần **không** hoạt động theo thiết kế.

## 7. Ma trận hậu kiểm theo nhiều chiều

Không cần thử mọi phép nhân đầy đủ khi quá lớn; chọn các dimensions dựa vào blast radius và dữ liệu incident, ghi rõ coverage.

| Chiều phân loại | Cần lấy mẫu đại diện | Vì sao |
| --- | --- | --- |
| Affected source | Exact VM/Pod/user cohort, NIC/identity | Chứng minh nhóm bị lỗi đã hồi phục |
| Unaffected control | Một nguồn vốn luôn khỏe | Phát hiện thay đổi làm hỏng đường cũ |
| Source subnet/zone | Zone A, zone B, secondary NIC, private/public | Route/NAT/ACL khác nhau |
| IP family | A IPv4, AAAA IPv6 | `0.0.0.0/0` không thay `::/0` |
| Destination selection | DNS IP A/B, private endpoint, LB VIP | Tránh chỉ test một backend khỏe |
| Protocol/port | TCP/443, UDP/DNS, gRPC/h2, DB TCP/5432 | Policy theo protocol và port |
| Request path | /health, /api/read, authorized RPC | Health endpoint có thể khác nghiệp vụ |
| Connection state | New TCP/TLS vs pooled long-lived | Stale reuse/DNS TTL/drain |
| Direction | Client→server và server→client reply | Return route/NAT/session |
| Policy | Authorized allow + unauthorized deny | Security regression |
| Time/load | Immediately, post-convergence, past idle TTL, peak-like | Lỗi chỉ khi tải/idle/time |
| Backend/cohort | Canary, old/new version, LB target, remote region | Partial or intermittent failures |

**Độ bao phủ phải có lý do.** Nếu change chỉ ảnh hưởng một subnet route cho TCP/443 trong private VPC, không cần mở rộng vô hạn tới mọi Internet user; nhưng chắc chắn cần **source subnet đó, return path và tài nguyên chung** có thể bị tác động. Với security rule, negative control là bắt buộc, không được bỏ qua vì positive test đã pass.




## 8. Xác minh DNS và endpoint được chọn sau khắc phục

### 8.1. DNS answer tại nguồn thật

Nếu sự cố ban đầu chỉ ảnh hưởng một Pod có cache resolver riêng, đừng chỉ chạy `dig` trên laptop hoặc jumpbox. Cần xác định DNS path của **process/namespace bị lỗi**: FQDN, A/AAAA/CNAME, recursive resolver, OS/JVM/browser custom cache, private/public DNS zone, effective selected remote IP.

~~~bash
# Linux source, chỉ tới hostname trong môi trường được cấp phép.
getent ahosts api.example.com
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid
cat /etc/resolv.conf

# Với systemd-resolved có mặt, đọc trạng thái (không flush):
resolvectl status
resolvectl query api.example.com
~~~

`getent` có thể đi qua NSS/hosts; `dig` hỏi DNS trực tiếp theo cách của nó và có thể bỏ qua cache của Java/browser. Hai kết quả khác nhau chưa đủ gọi DNS hỏng. Ghi **actual selected IP** từ cURL verbose, application socket logs hoặc packet capture, không chỉ danh sách DNS answers.

### 8.2. Đổi DNS không lập tức chuyển socket

Sau rollback từ endpoint B về A, authoritative DNS có thể trả A-only, nhưng HTTP/1.1 keep-alive, HTTP/2/gRPC channels và proxy pools vẫn giữ established connections tới B. Hậu kiểm cần phân biệt:
1. Resolver trả A chưa?
2. Kết nối **mới** từ nguồn bị lỗi đã chọn A chưa?
3. Requests trên kết nối **cũ** tới B còn không, có drain an toàn không?
4. App nghiệp vụ thực sự phục hồi và B đã ngừng nhận ngoài drain window chưa?

Nếu B từng gây lỗi, “DNS now A” không chứng minh đã hết incident. Ngược lại, traffic tới B trong drain window có thể là thiết kế, cần xem mức độ nguy hiểm của endpoint và stop criteria.

### 8.3. Khi có nhiều địa chỉ

Hostname có thể trả A/AAAA nhiều địa chỉ, DNS weighted/canary, anycast/CDN hoặc private endpoint. Chọn IP A khỏe không có nghĩa IP B khỏe. Khi xác minh một lỗi gián đoạn 5–10%, lấy **mẫu số request theo remote IP/backend**, không chỉ tổng error rate. Với HTTPS, giữ Host/SNI khi ép một IP bằng `--resolve` để không tạo lỗi certificate giả.

### 8.4. Negative DNS cache và resolver khác nhau

Một tên mới vừa tạo có thể gặp NXDOMAIN/NODATA cached tại resolver/JVM; không nên gọi thất bại phân giải tên là TCP timeout vì SYN chưa được gửi. Khi kiểm “DNS fixed”, tách NXDOMAIN, SERVFAIL, REFUSED, timeout, TTL còn lại và selected resolver. Không flush caches của fleet khi chưa có phê duyệt; có thể gây DNS query surge và che evidence. Quan sát passive logs/controlled canary đủ để xác minh.

## 9. Xác minh route và chính sách từ **NIC/namespace đúng**

### 9.1. Guest route lookup chưa phải cloud effective route

~~~bash
# Trên đúng Linux host/network namespace và với destination đã được phép.
ip -br addr
ip -4 route
ip -6 route
ip rule show

ip -4 route get 198.51.100.40
ip -4 route get 198.51.100.40 from 10.42.10.25
~~~

`ip route get` giúp xác định source IP, interface và next hop **theo guest OS**. Với policy routing/multiple NICs, phải dùng nguồn thực (từ ứng dụng bind/source address). Nhưng cloud VPC/VNet routing, NAT gateway, peering/transit và NVA vẫn nằm bên ngoài guest route; cần effective cloud route từ đúng subnet/NIC/flow và attachment state. Không sửa guest default route chỉ vì cloud next hop ở lớp khác bị lỗi.

### 9.2. Route phải cụ thể với source và destination

Ví dụ giả định:

~~~text
Source Pod 10.42.10.25 -> DB 10.99.20.30:5432
Source subnet route:
  10.99.0.0/16 -> Transit Hub
  10.99.20.0/24 -> Inspection NVA

Return subnet route from DB:
  10.42.0.0/16 -> Transit Hub
  10.42.10.0/24 -> Wrong appliance

App symptom:
  SYN reaches DB, SYN-ACK fails return
~~~

Với longest-prefix match, /24 có thể chọn đường khác /16. Không thể kết luận bằng việc “cả hai VPC có route tới CIDR lớn”; phải kiểm **specific prefixes**, priority/propagation/state/associations theo provider và return routes.

### 9.3. Policy allow riêng với route reachable

Security group/NSG/NACL/NetworkPolicy/cloud firewall/host firewall có thể có semantics stateful/stateless và identity khác nhau. Nếu route đúng nhưng firewall deny, sửa đúng rule chỉ cho source/dest/port/protocol đã phê duyệt; hậu kiểm phải chứng minh flow được phép và **một nguồn không được phép vẫn bị deny**. Kết quả route-analyzer “reachable” hoặc Flow Log `ACCEPT` chỉ cho phạm vi tool/log, không thay full transport/app probe.

### 9.4. Return route quan trọng ở cloud transit và NVA

Peering/hub/transit/VPN không tự bảo đảm symmetric path. Một appliance stateful có thể nhìn SYN nhưng không thấy SYN-ACK nếu return route bypass qua appliance khác. Khi sửa route, test thêm ít nhất một flow từ bên đối diện tới source trong phạm vi cho phép **hoặc** đọc captures/flow logs cùng return tuple. Không mở inbound ngược mới chỉ để test nếu security design vốn cấm unsolicited traffic; return của established flow khác unsolicited inbound.

## 10. Xác minh TCP và đường về bằng packet evidence

### 10.1. Ba kết quả TCP khác nhau

~~~text
Successful TCP connect:
  Client -> Server SYN
  Server -> Client SYN-ACK
  Client -> Server ACK

Active refusal:
  Client -> Server SYN
  Server/middlebox -> Client RST/ACK

Timeout/no handshake:
  Client -> Server SYN
  SYN retransmissions
  No SYN-ACK/RST observed before deadline
~~~

- SYN/SYN-ACK/ACK tại nguồn chứng minh handshake cho flow đó, **không chứng minh TLS/HTTP thành công**.
- RST gợi ý listener không tồn tại/active reject/peer reset, không gọi “silent packet drop”.
- Timeout cho biết nguồn không nhận phản hồi kịp, **không chứng minh SYN không tới đích**; có thể return path mất.

### 10.2. TCP test từ đúng nguồn

~~~bash
# Linux: dùng curl để kiểm HTTPS từ client thực.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health

# Nếu có TCP socket quan sát được và quyền OS:
ss -tn
ss -s
~~~

Khi dùng `curl`, `time_connect` là mốc thời gian tích lũy kể từ start, không phải bằng chứng riêng về return path hay middlebox. Nếu app dùng `HTTPS_PROXY`, cURL có thể nối tới proxy thay vì origin. Để test đúng chặng, ghi actual remote IP và proxy/mesh settings.

### 10.3. Packet capture hẹp

~~~bash
# Chỉ với endpoint/flow và thời lượng đã được cấp phép.
sudo tcpdump -ni any 'host 198.51.100.40 and tcp port 443'
~~~

Địa chỉ là ví dụ tài liệu. Capture trên nguồn có thể cho biết SYN đã rời interface hoặc TCP data/retransmissions; capture trên đích cho biết SYN tới và SYN-ACK được gửi; logs tại NAT/NVA có thể lấp phần giữa. Không capture toàn traffic production hoặc thu HTTP cleartext/secrets khi không cần. PCAP có thể bỏ sót packets vì filter/interface/tunnel/offload/drops; phải ghi coverage.

### 10.4. Đối chiếu pre/post-NAT tuple

Nếu ứng dụng mở TCP từ `10.42.10.25:51834` và remote nhìn `203.0.113.80:42019`, tìm `10.42.10.25` trong remote logs có thể không thấy vì source đã bị SNAT. Hậu kiểm egress NAT cần remote allowlist public IP, NAT session/port state, return mapping và capacity under load. Không suy “app không gửi gói” từ khác biệt source IP hoặc thiếu direct route public.

### 10.5. New vs reused TCP connections

Một route change có thể làm **new TCP connects** pass trong khi connections cũ bị reset hoặc giữ NAT path trước change. Với HTTP/2/gRPC, nhiều requests trên cùng socket khiến một cURL mới không đại diện app pool. Kiểm cả first-after-idle, connection reuse, streaming, cancellation và connection drain nếu incident có dấu hiệu đó.

## 11. Xác minh TLS không làm yếu bảo mật

### 11.1. TCP pass chưa phải TLS pass

Khi TCP connect thành công nhưng `SSLHandshakeException` hoặc cURL certificate verify fail, đừng sửa route thêm nếu không có evidence network. Cần kiểm TLS server name, certificate trust/hostname/SAN, expiry, SNI routing, ALPN, protocol/ciphers, mTLS client certificate và proxy TLS interception theo system design.

### 11.2. Dùng cURL giữ Host/SNI khi ép IP

~~~bash
# IP là tài liệu; thay bằng approved test endpoint.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.40 \
  -v https://api.example.com/health
~~~

`--resolve` cho phép test IP được chọn mà giữ URL hostname cho SNI/Host/cert verification. Gọi `https://198.51.100.40` trực tiếp có thể gây hostname mismatch không liên quan route. **Không dùng `-k`/`--insecure` để tuyên bố TLS fixed**; nếu đã dùng để phân lập tạm, phải ghi là phép kiểm bỏ verification và không đạt tiêu chí security.

### 11.3. OpenSSL s_client

~~~bash
# Chỉ tới endpoint được phép, kết hợp SNI và verify hostname.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com -verify_return_error \
  -brief < /dev/null

# Đối chiếu ALPN nếu ứng dụng cần HTTP/2:
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -alpn h2,http/1.1 -brief < /dev/null
~~~

Tùy OpenSSL version, output/flag support khác nhau; `s_client` là phép kiểm TLS, không gửi request HTTP/business mặc định. TCP/TLS được thiết lập không chứng minh HTTP/2 app thực tương thích, gRPC service healthy hay auth token hợp lệ.

### 11.4. mTLS và multi-leg TLS

Nếu mesh/ingress terminate TLS, phải xác minh đúng chặng: browser→ingress certificate và ingress→backend mTLS có thể dùng khác SNI, CA, SPIFFE identity và ALPN. Một cURL từ laptop dùng cert/public CA thành công không đại diện internal mTLS client identity. Hậu kiểm nên dùng application calls/traces với đúng service identity, không chia sẻ private keys vào command line/log.

## 12. Xác minh HTTP/gRPC và kết quả nghiệp vụ

### 12.1. Đọc HTTP status trong ngữ cảnh

| Kết quả | Điều đã được chứng minh | Điều chưa chắc |
| --- | --- | --- |
| TCP connected | Có TCP endpoint/proxy phản hồi | TLS/HTTP service khỏe |
| TLS verified | Trust/hostname hợp lệ cho endpoint/hostname đã thử | Backend readiness, auth, API |
| HTTP 200 /health | Health route trả thành công | Route nghiệp vụ không phụ thuộc DB khác |
| HTTP 401/403 | Có L7 responder/auth denial | Caller được ủy quyền, business success |
| HTTP 404 | Route/resource không tìm thấy | DNS/route fail; có thể sai path |
| HTTP 429 | Rate limit | Downstream capacity hoặc policy đúng SLO |
| HTTP 502/503/504 | Proxy/backend/app có vấn đề theo response path | Client→VIP route là lỗi duy nhất |
| gRPC HTTP/2 status 200, grpc-status != 0 | Có RPC error semantics | Nghiệp vụ thành công chỉ vì HTTP 200 |

Định nghĩa phép xác minh: **method, path, Host, auth, request body class và expected response/content** của sự cố gốc, không chỉ healthcheck đơn giản. Với gRPC, kiểm `grpc-status`/trailers và response semantics, không lấy TCP/443 hoặc HTTP/2 :status 200 làm business success.

### 12.2. Request IDs nối các chặng

~~~text
Client log:
  request_id=req-42
  source=checkout-pod-7
  remote=203.0.113.80:443
  status=503

Edge proxy log:
  request_id=req-42
  frontend TLS verified
  upstream=10.42.20.40:8080
  upstream_connect_timeout=true

Backend log:
  request_id=req-42 NOT FOUND
  listener port=8080, app healthy on different node
~~~

Nếu proxy chưa forward request, backend có thể không có request ID; sự vắng mặt này chỉ có nghĩa khi backend logs coverage đã xác minh. Tìm đúng **selected upstream IP** và proxy→backend security/route. Nếu lỗi ở DB/partner downstream, tiếp tục trace từ backend app tới dependency.

### 12.3. Do not modify business state in tests

Để hậu kiểm hệ thống thanh toán, tránh phát POST tạo charge thật rồi “rollback bằng tay”. Ưu tiên health/GET có dependency đại diện, test tenant/sandbox, idempotency key hoặc contractually safe read-only operations. Nếu business requires write validation, phải có test data, approval, cleanup/compensation, giới hạn số lần và kế hoạch đối chiếu side effects.

## 13. Negative controls và least-privilege hậu kiểm

### 13.1. Positive test xanh chưa đủ

Ví dụ sửa SG từ deny thành allow cho TCP/5432. Source app `10.42.10.25` vào DB thành công, nhưng bạn đã mở rule `0.0.0.0/0:5432`. Network functionality restored **nhưng security regression nghiêm trọng**. Kiểm rule source ranges, identity, return behavior và actual **unauthorized source denied**.

### 13.2. Bộ negative tests tiêu biểu

- Nguồn ngoài allowed subnet/serviceAccount tới private DB phải deny.
- Port không phục vụ (ví dụ TCP/22 từ Internet) vẫn bị chặn theo policy.
- Cross-tenant/cross-namespace traffic không có quyền vẫn bị deny.
- IPv6 path không được vô tình mở khi chỉ sửa IPv4 rule.
- Inbound Internet không tự được phép chỉ vì outbound NAT/SNAT đã sửa.
- Egress tới destinations không nằm trong allowlist vẫn bị chặn nếu đó là yêu cầu thiết kế.

**Không tự phát scan diện rộng hoặc truy cập hệ thống không được phép.** Negative controls phải là những flow được security team phê duyệt, có thể chứng minh bằng effective policy và log verdict nếu không được phép chạy active test. Đừng dùng “unauthorized test” với credentials thật của người khác.

### 13.3. Stateless ACL, stateful SG và return flows

Một rule inbound deny có thể là đúng chính sách nhưng reply của established flow được phép đi qua stateful SG. Negative test **unsolicited inbound** không tương đương return traffic; đừng tạo yêu cầu “mọi inbound denied” khiến response SYN-ACK cũng bị chặn. Theo loại firewall/ACL, kiểm rule direction, ephemeral return ports, connection state, source identity và NAT translation.

### 13.4. Ghi kết quả an toàn như một điều kiện đóng incident

Nếu positive restored nhưng negative control fail, trạng thái không phải `COMPLETED/RESOLVED` theo chuẩn bảo mật. Cần rollback hoặc thu hẹp rule, ưu tiên giảm exposure, rồi hậu kiểm lại. Nếu không thể test một control, ghi `NOT VERIFIED` với owner và rủi ro, không tự điền `PASS`.

## 14. Kiểm ảnh hưởng lan rộng của thay đổi

### 14.1. Blast radius theo tài nguyên chung

Một sửa đổi có thể ảnh hưởng các nguồn ngoài incident:
- Shared DNS resolver/zone, CNAME/public VIP hoặc private endpoint zone link.
- Default route, NAT Gateway, Transit Hub/VPN, service mesh egress gateway.
- Shared firewall/NVA policy áp nhiều subnets, security groups tái sử dụng.
- L7 load balancer backend set, target groups và weighted/canary routing.
- TLS certificate/CA truststore, mTLS mesh identity, OAuth/auth gateways.
- Node-level CNI rules, Kubernetes NetworkPolicy và DNS service discovery.

Với mỗi tài nguyên chung, liệt kê **ít nhất các ứng dụng/paths quan trọng đang phụ thuộc**, ưu tiên read-only probes hoặc passive telemetry của chúng sau change.

### 14.2. Ma trận affected/unaffected control

| Flow | Trước change | Sau change kỳ vọng | Mục đích |
| --- | --- | --- | --- |
| Pod zone B → private API TCP/443 | Timeout | TCP/TLS/HTTP pass | Source bị lỗi |
| Pod zone A → private API | Pass | Vẫn pass | Không làm hỏng flow khỏe |
| LB → backend B TCP/8080 | Pass | Vẫn pass | Shared backend leg |
| API → DB TCP/5432 | Pass | Vẫn pass | Dependency route |
| API → partner qua NAT TCP/443 | Pass | Vẫn pass | Shared egress/NAT |
| Internet → private DB TCP/5432 | Deny | Vẫn deny | Negative security control |
| Unauthorized Pod → backend B | Deny | Vẫn deny | NetworkPolicy isolation |
| IPv6 source → API | Tùy thiết kế | Không regression | Separate family |

Đừng biến mọi flow trên bảng thành active production probe nếu không có quyền. Nếu không thể phát test, đọc app/flow/firewall metrics và ghi mức chứng minh thấp hơn.

### 14.3. Diff effective policy và routing, không chỉ diff file config

Một change được lưu chưa chắc áp đúng resource. So trước/sau **effective route, policy associations, target health, backend weights, zones** và propagation state theo provider/CNI. Không đọc một route table không gắn vào subnet nguồn rồi coi đó là bằng chứng change applied.

### 14.4. Tạm thời sửa gây regression?

Nếu canary phục hồi nguồn lỗi nhưng các flows vốn khỏe bắt đầu lỗi, stop criteria phải kích hoạt: dừng rollout và rollback hoặc fix tiếp theo phê duyệt. Không che regression bằng retry hoặc tăng health timeout để đủ “màu xanh” trong dashboard. Kiểm các khác biệt expected/observed có thể do propagation delay, nhưng không dùng điều đó để bỏ qua một security deny/allow violation.



## 15. Canary, stop conditions và rollback

### 15.1. Vì sao canary quan trọng?

Route/SG/NAT/DNS change có thể lan rộng theo subnet, AZ, region hoặc workloads dùng chung. Nếu sửa cùng lúc toàn production, khó quy biến cố mới cho change và khó rollback khi mất access. **Canary** cần đại diện **network identity của nguồn bị lỗi**, không chỉ một máy thử nghiệm dễ kết nối.

Ví dụ khi sửa outbound firewall cho Pod zone B: chọn một Pod có cùng NetworkPolicy/serviceAccount/egress gateway, dùng endpoint read-only với Host/SNI/auth đúng, kiểm TCP/TLS/HTTP, NAT public IP, firewall verdict, p95 và negative controls. Sau đó mới mở rộng coverage tới các Pods/zone khác theo phê duyệt. Một canary zone A **không tự đại diện** zone B khi route table/NAT/ACL khác.

### 15.2. Stop conditions cụ thể

~~~text
Stop rollout if:
- Any expected-deny security control becomes allowed.
- Affected-cohort error rate gets worse than agreed stop threshold.
- Originally healthy clients now show 5xx / TCP timeout spikes.
- NAT port allocation failures, firewall denies or packet loss spike.
- Backend health, latency or available rollback path regresses.

Proceed only if:
- Effective route/policy matches intended configuration.
- An actual affected source passes its required application flow.
- No verified security negative-control regression.
- Metrics remain stable during the agreed canary window.
~~~

Từng ngưỡng cần dựa baseline/SLO và business risk. Với **security bypass**, có thể cần dừng ngay dù test chức năng xanh. Ghi owner, approvals, blast radius, stop criteria và cách rollback trước change.

### 15.3. Rollback cũng cần hậu kiểm đầy đủ

Rollback không chỉ là trả dòng route/ACL về giá trị trước:
- Control plane propagation/attachment có thể trễ.
- DNS TTL, JVM cache, long-lived HTTP/2/gRPC sockets vẫn dùng endpoint cũ.
- Stateful firewall/NAT connection states có thể không tự chuyển lại.
- LB backend/drain/health và retry queues có thể còn trạng thái khác.

Do đó phải **kiểm lại từ source từng gặp lỗi và các negative controls sau rollback**, không tuyên bố rollback hoàn tất khi IaC diff trống.

### 15.4. Roll-forward không phải nối liên tiếp những thay đổi không bằng chứng

Nếu canary không pass vì backend vẫn unhealthy, có thể cần sửa thêm nhưng phải có hypothesis và approval độc lập. Nếu change khiến nguồn không có quyền vào được DB, rollback/thu hẹp policy theo security incident procedure trước khi tối ưu hiệu năng. Không che regression bằng cách tăng timeout/retries cho đến khi dashboard xanh.

## 16. Thời gian hậu kiểm: tức thời, sau hội tụ, sau idle và theo tải

### 16.1. Vì sao một phép `curl 200` chưa đủ?

Sự cố chỉ xuất hiện sau idle 60 giây, lúc DNS TTL refresh, khi scheduled job chạy hoặc peak load có thể tạm biến mất lúc operator thử. Chọn các cửa sổ:
1. **Ngay sau apply:** route/ACL/target effective, source/target flow.
2. **Sau hội tụ:** DNS, cloud route, LB target readiness và existing socket drain.
3. **Sau idle threshold:** first-after-idle request qua cùng pool/client.
4. **Trong tải đại diện:** QPS/concurrency gần incident khi được phép.
5. **Theo lịch lặp:** batch/cron/zone failover nếu đó là trigger ban đầu.

### 16.2. Số mẫu và tỷ lệ lỗi

Nếu mỗi request độc lập có failure probability \(p\), xác suất không thấy lỗi trong \(n\) lần thử là:

\[
P(0\text{ failures})=(1-p)^n.
\]

Với \(p=0{,}01\), \(n=100\), ta có \(0{,}99^{100}\approx36{,}6\%\). Do đó **100 requests pass** vẫn tương đối có thể xảy ra nếu lỗi thực 1%. Trong thực tế failures thường tương quan theo zone/connection/endpoint, nên giả định độc lập không phải chứng minh. Dùng passive telemetry lớn theo đúng cohorts/requests và active probes có giới hạn thay vì tạo tải khổng lồ.

### 16.3. Không ép production chịu load test vô hạn

Nếu lỗi chỉ ở 20.000 simultaneous connections, không tự tạo 20.000 extra connections để nghiệm thu. Dùng traffic giờ cao điểm đang có, metrics NAT/conntrack/DB sessions, controlled canary hoặc staging load test với phê duyệt, stop/rollback conditions. Khi không thể xác minh cùng tải, ghi `PARTIALLY VERIFIED` và monitoring gap, không tự gắn `FULL PASS`.

### 16.4. Mitigation và resolution là hai mức khác nhau

User-facing error rate có thể về SLO sau khi reroute nhưng negative controls hoặc long-term behavior chưa kiểm. Khi đó báo cáo `MITIGATED / MONITORING / VALIDATION PENDING` theo quy trình công ty, nêu owner, evidence gap và điều kiện đóng. Tránh gọi một phép connect thành công là khắc phục bền vững.

## 17. Bộ lệnh hậu kiểm Linux từ đúng nguồn

### 17.1. Nguồn, NIC và route

~~~bash
hostname
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Thay IP tài liệu bằng actual selected destination.
ip -4 route get 198.51.100.40
ip -4 route get 198.51.100.40 from 10.42.10.25
~~~

`ip route get` là guest OS route lookup, không hiển thị toàn VPC/VNet effective route hoặc NAT/LB fabric. Với multiple NICs phải chọn source IP app thực; với container/Pod, phải ở đúng network namespace. Khi app dùng proxy, remote TCP endpoint có thể là **proxy**, không phải origin.

### 17.2. DNS và TCP/TLS/HTTP từ đúng namespace

~~~bash
getent ahosts api.example.com
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'ip=%{remote_ip} port=%{remote_port} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

`curl` time metrics thường là **mốc tích lũy**, không cộng chúng như independent durations. HTTP code `000` nghĩa là chưa lấy được HTTP response, đọc exit status/stderr để phân biệt DNS/connect/TLS/read. Không dùng máy quản trị để thay nguồn Pod nếu source subnet/NAT/proxy khác.

### 17.3. Kiểm hai IP với cùng Host/SNI

~~~bash
# IP là tài liệu, chỉ thay bằng approved test endpoints.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.40 \
  -v https://api.example.com/health

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:198.51.100.41 \
  -v https://api.example.com/health
~~~

`--resolve` giữ hostname URL cho certificate/SNI/HTTP Host trong các kết nối trực tiếp phù hợp. Nếu `HTTPS_PROXY`/mesh đang dùng, phải kiểm leg thực qua `-v` và proxy logs; không chắc cURL ép được upstream origin do proxy tự chọn đích. **Không** dùng `-k`/`--insecure` để che TLS failure khi nghiệm thu.

### 17.4. Sockets và file descriptors

~~~bash
ss -s
ss -tn
ss -tanp
# Nếu có lsof và đủ quyền, thay PID bằng PID thực.
lsof -Pan -iTCP -p PID
~~~

Số ESTABLISHED không đồng nghĩa application request pass, CLOSE_WAIT có thể báo local process chưa close sau FIN, TIME_WAIT có thể là TCP lifecycle bình thường. Quan sát theo đúng PID/namespace; không tăng FD/ephemeral limits vô điều kiện nếu root cause là connection churn hoặc NAT pressure.

### 17.5. PCAP hẹp, được phép

~~~bash
sudo tcpdump -ni any 'host 198.51.100.40 and tcp port 443'
~~~

Giữ filter/duration/retention và làm rõ interface/namespace/tunnel/offload. Client PCAP thấy SYN nhưng không thấy SYN-ACK chỉ chứng minh client không nhận reply trong cửa sổ, không quy ngay middlebox cụ thể. Cần destination/NVA/NAT logs hoặc captures hai phía. Không thu payload/secrets không cần thiết.

## 18. Bộ lệnh hậu kiểm Windows

### 18.1. Đọc NIC, IP, DNS và route

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress
~~~

Với nhiều NIC và source binding, PowerShell admin có thể chọn interface khác service process. Phải ghi actual SourceAddress/InterfaceAlias/proxy, không lấy shell admin làm đại diện một service account khác identity.

### 18.2. Phân giải tên và TCP connect

~~~powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
ipconfig /displaydns

Test-NetConnection -ComputerName api.example.com -Port 443 -InformationLevel Detailed
curl.exe --verbose --max-time 15 https://api.example.com/health
~~~

`Test-NetConnection -Port` xác minh TCP handshake, không verify TLS certificate hay HTTP body. `curl.exe` gọi cURL binary, tránh alias `curl` của Windows PowerShell 5.1. Không chạy `ipconfig /flushdns` trên production chỉ để biến một test xanh; flush thay đổi cache và có thể che vấn đề socket/resolver khác.

### 18.3. HTTP GET read-only ở PowerShell

~~~powershell
# Ví dụ đơn dòng cho Windows PowerShell; URL phải là endpoint được phép.
try { $r = Invoke-WebRequest -Uri "https://api.example.com/health" -TimeoutSec 15 -UseBasicParsing; Write-Output ("status=" + $r.StatusCode) } catch { Write-Output ("error=" + $_.Exception.Message) }
~~~

`-UseBasicParsing` hữu ích trên Windows PowerShell 5.1; behavior khác theo PowerShell version. Không coi status 200 của health endpoint là đủ nếu app chính dùng mTLS, auth hoặc business path khác. Dùng cùng source/service identity nếu kiểm sự cố ứng dụng.



## 19. Kubernetes: hậu kiểm từ Pod thực, không chỉ debug Pod

### 19.1. Nguồn gốc network identity

~~~bash
# Resource names là placeholders; chỉ dùng với namespace được cấp phép.
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o wide
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o jsonpath='{.spec.serviceAccountName}'
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o jsonpath='{.spec.dnsPolicy}'

# Chỉ khi được cấp quyền exec và container có lệnh.
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- cat /etc/resolv.conf
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- getent ahosts api.example.com
~~~

Kiểm PodIP, node, zone, namespace, service account, labels, NetworkPolicy, mesh sidecar và DNS policy. Một debug Pod được tạo trong cùng namespace **chưa chắc** có labels/identity/network policy/sidecar giống Pod bị lỗi; khi test bằng debug Pod hãy ghi rõ giới hạn tương đương.

### 19.2. Kiểm Service, EndpointSlice và readiness

~~~bash
kubectl -n LAB_NAMESPACE get svc SERVICE_NAME -o wide
kubectl -n LAB_NAMESPACE get endpointslice -l kubernetes.io/service-name=SERVICE_NAME
kubectl -n LAB_NAMESPACE get pod -l app=SERVICE_NAME -o wide
kubectl -n LAB_NAMESPACE describe pod BACKEND_POD
~~~

ClusterIP Service có thể giữ IP ổn định khi Pods/EndpointSlices thay đổi. Một client→Service DNS/route pass **không chứng minh** tất cả backend Pods healthy. Nếu có Ingress/Gateway/Service Mesh, tách frontend và backend leg; kiểm target readiness, draining và selected upstream logs.

### 19.3. NetworkPolicy và quyền hai chiều

Một policy egress cho Pod nguồn và ingress cho Pod đích có thể cùng áp dụng. Khi thay một policy cho phép TCP/5432, cần kiểm DNS egress, source labels, destination labels, ports và **unauthorized Pod** vẫn bị deny. CNI, overlay routing và node SNAT có thể khiến cloud flow logs nhìn NodeIP thay PodIP; không quy sai policy theo một IP chưa dịch.

### 19.4. Khi app không có curl/tcpdump

Không cài tools vào production image hoặc tự cấp capability `NET_ADMIN` chỉ để thử. Có thể dùng debug container trong cùng Pod theo phê duyệt và ghi khác biệt về PID/filesystem/credentials/sidecar, hoặc dựa application telemetry/request IDs và một canary tương đương. “Không có tool” là **evidence gap**, không phải lý do để đánh dấu toàn bộ đường đi pass.

## 20. Flow logs, proxy logs và tracing: chứng minh từng chặng

### 20.1. Mỗi nguồn có phạm vi riêng

~~~text
Application trace req-1001:
  From checkout-pod-7 at 09:05:10 UTC
  selected DNS/remote IP, method/path, outcome

Source Pod packet capture:
  SYN/HTTP data on actual NIC/namespace

Cloud flow logs:
  allow/deny/metadata for configured logging resource

NAT/NVA/firewall:
  translated pre/post-NAT tuples, session state, rule verdict

LB/proxy:
  frontend response status, selected upstream, connect time

Backend:
  request ID, health, dependency call, business response

Client:
  observed HTTP/gRPC status, response body and latency
~~~

Một Flow Log `ACCEPT` không phải HTTP 200; sampled/aggregated logs có thể thiếu từng packet và đến trễ. Không có log entry không chứng minh không có traffic nếu log chưa bật ở đúng interface/resource, filter/sampling/ingestion loại trừ flow đó, hoặc proxy/NAT chuyển tuple.

### 20.2. Request ID có thể bị thiếu vì chính chặng lỗi

Proxy báo upstream connect timeout nên backend không có matching request ID là một pattern hợp lý, nhưng phải kiểm log coverage/request propagation và selected target trước khi kết luận backend không nhận gói. Với gRPC/HTTP2, nhiều RPCs chia một TCP socket, nên TCP stream không tương ứng một request ID duy nhất.

### 20.3. Packet chứng minh điều gì khi TLS/HTTP fail?

- SYN/SYN-ACK/ACK tới client: transport handshake đã tới mốc connected.
- TLS Certificate alert: TCP path có thể vẫn hoạt động, lỗi TLS trust/SNI/mTLS.
- HTTP 503 từ LB: frontend L7 responder hoạt động, upstream/backend leg còn lỗi.
- Server đã gửi TCP data nhưng client không nhận: cần return route, NAT/firewall state, retransmission/PMTU và capture coverage.
- TCP data đến server nhưng HTTP handler không chạy: kiểm TLS termination/proxy/app listener/thread pool, không chỉ route.

### 20.4. So timestamps đúng

Control-plane analyzer chạy sau fix không phủ nhận PCAP từ outage trước fix; cần audit/config revision và event UTC. Flow log **ingestion time** có thể muộn hơn **event time**. Nếu clocks giữa client/server lệch, không tính one-way latency bằng subtraction từ hai PCAP chưa đồng bộ.

## 21. Lỗi gián đoạn, peak load và idle: nghiệm thu đúng trigger

### 21.1. Chọn cửa sổ theo failure mode

| Trigger ban đầu | Hậu kiểm cần thêm | Nếu chỉ thử một GET |
| --- | --- | --- |
| Lỗi liên tục | Cùng source/dest/identity và request type | Bastion khác subnet có thể che lỗi |
| Sau DNS TTL/rollout | Theo resolver-selected IP, new vs reused socket, drain | Old channel vẫn tới endpoint cũ |
| Sau LB/NAT idle timeout | First-after-idle qua pooled client | New cURL TCP luôn pass |
| Chỉ dưới tải | NAT/conntrack/pool capacity, retries, p95/error rate trong peak-like traffic | Tải nhẹ không tái hiện |
| Chỉ khi đổi zone/region | Test các route associations và backend replicas | Một zone khỏe che zone hỏng |
| Chỉ payload lớn | PMTUD/ICMPv6 PTB, TLS record, HTTP body | /health nhỏ pass |
| Chỉ streaming/gRPC | Long-lived channel, GOAWAY, flow control | TCP port probe pass |
| Chỉ khi retry/failover | Actual attempts, idempotency, downstream route | Final success che failed attempts |

### 21.2. HTTP/2 và gRPC connection pinning

Một DNS change có thể trả endpoint B nhưng gRPC channel còn giữ HTTP/2 TCP connection tới A. Muốn xác minh rollback/canary, đo requests per selected subchannel/backend, connection age và GOAWAY/draining. Đóng toàn channels tức thì có thể cắt in-flight streams; cần controlled drain/retry safety.

### 21.3. NAT state hết hạn sau idle

Khi managed firewall/NAT xóa idle mapping mà không gửi FIN/RST, OS socket vẫn có thể hiển thị ESTABLISHED. New TCP connect pass còn request reuse cũ timeout. Hậu kiểm cần pooled client probe sau idle, PCAP retransmissions, NAT timeouts/ports, không gọi đó là DNS route lỗi chỉ vì request đầu tiên fail.

### 21.4. Load validation phải giữ an toàn

Một error do NAT port allocation/DB connection pool cạn lúc 20.000 concurrent requests không thể xác minh hết bằng một lệnh cURL. Dùng production passive metrics ở giờ liên quan, limited canary/load-test được phê duyệt và backend capacity budgets. Không gửi thêm lượng request lớn ngoài incident plan.

## 22. Phân tích nguyên nhân nhờ đối chứng (before/after và cohorts)

### 22.1. Điều gì làm kết luận có sức thuyết phục?

Một path trước fix `SYN reaches server, SYN-ACK missing at client`; sau khi cập nhật return route, **cùng client/server** nhận SYN-ACK/ACK, TLS/HTTP 200, và matched firewall route logs thay đổi phù hợp. Đây là bằng chứng mạnh hơn việc 5xx ngẫu nhiên giảm sau restart vì có **cơ chế** và **đối chứng cùng flow**.

### 22.2. So sánh cohorts

~~~text
Before:
  Zone A already healthy: 3/3 targets healthy, 0.1% failures
  Zone B affected:        0/3 healthy, 35% failures

Change:
  Fix return route for Zone B subnet only

After:
  Zone A healthy:          3/3, 0.1% failures
  Zone B affected:         3/3, 0.2% failures
  Security negative control: still denied
~~~

Những số chỉ là minh họa. Nếu zone B thay vì route lỗi lại tự có backend mới ready sau autoscaling, hiệu quả có thể do nhiều biến; xem config history/canary và packet evidence để tránh false attribution.

### 22.3. Khi không có cohort đối chứng

Không phải mọi incident có nhóm unaffected/holdout; global outage có thể ảnh hưởng mọi nguồn. Khi đó ưu tiên **trước/sau trên cùng source/path** kết hợp mechanism-level evidence, config version và monitoring window đủ dài. Ghi hạn chế causal certainty; không bịa “control group pass”.

### 22.4. Baseline và SLO không phải con số ngẫu nhiên

“HTTP 200 trong 1 request” không thay được SLO 99,9%. Chọn thresholds từ operational SLO/error budget, load và service criticality. Với performance, xem p95/p99 và sample counts per cohort; một average latency giảm có thể che tail của zone đang lỗi.

### 22.5. Retry che lỗi

Nếu client retry 3 lần và chỉ báo success cuối, user-facing success rate có thể đạt 99,9% trong khi attempt-level errors vẫn 20%, làm backend tải gấp nhiều lần. Hậu kiểm phải theo dõi original requests, attempts, selected endpoints và successful business operations; tránh gọi cố gắng lặp vô hạn là remediation.

## 23. Quy trình chuẩn 12 bước sau khắc phục

1. **Đóng băng giả thuyết và acceptance criteria:** ghi nguồn lỗi, URL/protocol, expected response, stop condition và các đường liên quan trước khi thay đổi.
2. **Xác nhận apply/config revision:** change ID, owner, timestamp UTC, route/policy/NAT/LB/DNS object đúng.
3. **Đọc effective topology:** source NIC/subnet, destination/selected IP, forward route, next hop, return route, security policies và NAT state.
4. **Chạy positive test từ chính nguồn:** process/Pod/VM, identity, resolver, service mesh/proxy, socket reuse và IP family đúng.
5. **Xác minh transport và L7:** TCP/UDP semantics, TLS SNI/cert/ALPN/mTLS, HTTP/gRPC/DB request thực và body/result.
6. **Kiểm middlebox/backend legs:** LB target selection, proxy→backend, backend→DB/partner, health/readiness và request IDs.
7. **Đọc packet/flow logs khi thiếu kết luận:** SYN/SYN-ACK/RST, translated tuples, firewall verdict, return path, capture coverage.
8. **Kiểm unaffected controls:** các subnets/zones/replicas/routes vốn khỏe vẫn khỏe; không có NAT/firewall shared-resource regression.
9. **Kiểm security negative controls:** denied sources/ports/families vẫn denied; no unintended open inbound/egress.
10. **Kiểm time/load trigger:** sau TTL/idle/drain, peak-like period, long-lived HTTP/2/gRPC, retries và latency.
11. **So với baseline:** actual error rate, p95/p99, packet drops, connection pool/NAT metrics và business success per cohort.
12. **Ghi kết luận/rollback/monitoring:** PASS/PARTIAL/FAIL, evidence links, còn thiếu gì, owner, rollback/stop criteria và decision rõ ràng.

### 23.1. Flowchart quyết định

~~~mermaid
flowchart TD
  A["Change applied đúng scope?"] -->|Không| B["Dừng, kiểm config revision/association"]
  A -->|Có| C["Test từ actual affected source"]
  C -->|Fail| D["DNS/route/TCP/TLS/L7 theo phase"]
  C -->|Pass| E["Các related legs/return path pass?"]
  E -->|Không| F["Trace LB/NAT/NVA/backend, không đóng incident"]
  E -->|Có| G["Negative controls và unaffected flows?"]
  G -->|Fail| H["Security regression: stop/rollback"]
  G -->|Pass| I["Time/load/cohort/SLO đạt?"]
  I -->|Chưa| J["Partial validation + monitoring"]
  I -->|Có| K["Document evidence and resolution"]
  D --> L["Đo thêm ở vantage sai khác, rollback nếu stop"]
~~~

Không có nút “all network fine” nếu chỉ một probe pass. Nếu không có quyền active test từ source, ghi evidence gap và dùng validated telemetry; đừng sửa thêm chỉ để tạo một phép thử dễ qua.

## 24. Ma trận triage hậu kiểm

| Quan sát sau sửa | Kết luận có thể hỗ trợ | Bước tiếp theo |
| --- | --- | --- |
| Bastion GET 200, affected Pod timeout | Source paths khác nhau | Test Pod/NIC/identity, routes/NetworkPolicy |
| Pod DNS trả B, Java socket peer vẫn A | Cache/socket reuse khác | Java resolver/pool, connection age/GOAWAY |
| TCP connect pass, TLS cert mismatch | L3/L4 đã tiến triển, TLS identity chưa | SNI/hostname/cert/CA/ALPN |
| TCP SYN đến DB, SYN-ACK mất | Return path hoặc state issue | DB route, NAT/NVA firewall and captures |
| Flow Log ACCEPT nhưng HTTP 503 | Policy allow tại logging scope, L7 còn lỗi | LB upstream/backend/application logs |
| LB frontend 200 /health, business RPC fail | Health không đại diện business | Tracing dependency/auth/payload route |
| Route fixed nhưng unauthorized source vào DB | Security regression | Rollback/least privilege, negative controls |
| Một zone pass, zone khác fail | Zone-specific NIC/route/health | Effective route and backend per zone |
| First request after idle fail | Stale connection/NAT expiry | Client pool reuse, FIN/RST, idle time |
| Tải thấp pass, peak fail | Capacity/concurrency/middlebox | NAT ports/conntrack/pool/DB SLO |
| DNS rollback nhưng backend B còn request | Cached answer/long-lived sockets | Drain/channel/selected target evidence |
| TCP/443 pass nhưng gRPC unavailable | RPC app/proxy/mTLS/H2 route | grpc-status/trailers/backend method |
| cURL `-k` pass, verified TLS fail | TLS security not fixed | Correct trust/SNI/cert; no bypass |
| Tool route reachable, real request timeout | Control plane ≠ data plane | PCAP/flow logs/return path/source |
| Error rate giảm sau restart | Recovery correlated, cause unknown | Same source/path and mechanism evidence |
| “No error” on five requests | Weak sample | Passive production metrics, stratify |
| Negative control not tested | Unverified security risk | Approval/policy evidence, flag PARTIAL |



## 25. Tình huống A — Bastion kiểm thành công, Pod bị lỗi vẫn timeout

**Bối cảnh giả định:** Sau khi sửa route `0.0.0.0/0` từ subnet management, kỹ sư SSH tới bastion và gọi `api.example.com` trả HTTP 200. Incident được đánh dấu resolved. Tuy nhiên ứng dụng `checkout-7` trong Kubernetes zone B vẫn có `ConnectTimeoutException` trên 25% requests.

**Sơ đồ hai nguồn không tương đương:**

~~~text
Bastion:
  source=10.42.50.20, subnet=management zone A
  DNS answer public VIP 203.0.113.80
  route -> NAT-A -> Internet -> API
  curl GET /health -> HTTP 200

Affected Pod checkout-7:
  source PodIP=10.42.10.25, node=zone B
  serviceAccount=checkout-prod, NetworkPolicy=egr-checkout
  DNS answer private endpoint 10.99.20.40
  route -> Transit/NVA-B -> private service
  app GET /api/items -> connect timeout
~~~

**Tại sao phép thử bastion không đủ?** Source subnet, DNS destination, effective route, NAT/inspection và application path đều khác. Bastion pass không phải một phép đo có thể bác bỏ timeout của Pod. Ngay cả một debug Pod cùng namespace cũng có thể khác labels, serviceAccount, sidecar hoặc node.

**Đo từ đúng nguồn:** Lấy app trace selected IP, Pod/Node/AZ, container DNS policy, source vNIC/PodIP, CNI/NVA logs, route association và NetworkPolicy. Nếu được phép, dùng diagnostic trong cùng Pod namespace hoặc client instrumentation; phát GET đúng Host/SNI và path an toàn. Ghi packet SYN tới 10.99.20.40, proxy/NVA verdict, SYN-ACK từ private service và return path. Đối chứng một Pod trong zone A vốn khỏe, giữ URI/auth giống nhau.

**Khắc phục hẹp:** Nếu zone B subnet thật sự thiếu route hoặc firewall policy source-specific, sửa đúng association/next hop/NetworkPolicy có phê duyệt, không thay global route dựa trên bastion. Nếu service được gọi qua proxy, sửa đúng leg Pod→proxy hoặc proxy→private endpoint.

**Hậu kiểm:** Pod `checkout-7` và replicas zone B dùng đúng 10.99.20.40, TCP/TLS/business GET pass; zone A unaffected; private endpoint vẫn từ chối nguồn không có quyền; lỗi và p95 hồi phục với sample counts đủ. **Chỉ đóng incident khi cohort từng lỗi phục hồi**, không chỉ bastion.

## 26. Tình huống B — Sửa đường đi nhưng đường về vẫn sai

**Bối cảnh giả định:** API VM nguồn `10.42.10.25` gọi DB `10.99.20.30:5432` qua transit hub và một firewall appliance stateful. Route ở source trước đây blackhole, đã được sửa tới transit attachment hợp lệ. Cloud route analyzer hiện báo reachable. Nhưng JDBC connect từ application vẫn timeout.

~~~text
BEFORE:
  Source route to 10.99.20.30 -> blackhole
  App capture: SYN sent, no response

AFTER SOURCE ROUTE FIX:
  Source route -> transit hub -> firewall F1 -> DB
  DB-side capture: SYN arrives from 10.42.10.25:51834
  DB sends SYN-ACK to 10.42.10.25:51834
  DB return route -> firewall F2 (different stateful device)
  Firewall F2: no matching state, drops SYN-ACK
  Client capture: SYN retransmissions, no SYN-ACK
~~~

**Phân tích:** forward route đã sửa đúng nhưng **return path đi qua F2 không có connection state**. Đây là ví dụ asymmetry qua middleboxes. Không kết luận “DB không listen” khi server capture nhận SYN và gửi SYN-ACK. Không mở tất cả inbound từ DB để “cho chắc”; cần route symmetry/stateful policy theo kiến trúc.

**Bằng chứng tối thiểu:** source/destination 5-tuple, timestamps, effective routes **cả hai phía**, firewall F1/F2 session/verdict logs, NAT source translation (nếu có), DB listener và reverse prefix. Analyzer control-plane pass không chứng minh actual return dataplane.

**Sửa hẹp:** điều chỉnh return route qua appliance/stateful path đúng hoặc sửa thiết kế inspection theo owner, không thay unsolicited inbound policy. Canary một flow/DB instance, có rollback nếu cross-VPC paths khác bị ảnh hưởng.

**Hậu kiểm:** SYN→SYN-ACK→ACK thấy ở cả client/DB, JDBC authentication và một query read-only pass; return flow không bị deny, route của nguồn khác vẫn hoạt động; unauthorized source→DB tiếp tục bị chặn. Đo connect p95, errors và DB connection pool after fix.

## 27. Tình huống C — Frontend VIP khỏe nhưng upstream vẫn 503

**Bối cảnh giả định:** Người dùng báo API `/api/orders` HTTP 503. Nhóm vận hành sửa firewall rule client→load balancer VIP. Từ laptop admin, HTTPS GET `/health` tới VIP trả 200 nên đánh dấu fixed. Nhưng production request tiếp tục 503 vì LB→backend target `10.42.20.40:8080` không được phép qua policy mới.

~~~text
Client -> VIP leg:
  DNS A=203.0.113.80
  TCP/443 established, TLS hostname verified
  GET /health -> 200 (LB serves local health page)

Real business:
  GET /api/orders -> 503
  LB access log: request-id=req-225
  selected upstream=10.42.20.40:8080
  upstream_connect_timeout=true

Backend leg:
  LB/private proxy source=10.42.1.10
  destination=10.42.20.40:8080
  backend subnet firewall: DENY matching TCP/8080
~~~

**Phân tích:** HTTP 200 của `/health` chỉ chứng minh **một L7 route**. Lỗi nằm ở **leg LB→backend**, nên sửa frontend SG/Internet gateway không giải quyết. Nếu 503 do no healthy targets thay vì matched deny, kiểm backend health/readiness, app listener và dependency; đừng quy firewall chỉ từ status.

**Đối chứng:** cùng Host/SNI/method/path/identity của request gốc, request ID nối proxy và backend, target group selection, effective route/NSG/SG/NACL ở leg 2, health check path và app logs. Một analyzer client→VIP reachable không thể thay backend probe.

**Sửa hẹp:** điều chỉnh backend policy/health check/route cho nguồn LB hợp lệ, không mở backend public; đồng thời bảo đảm frontend unchanged.

**Hậu kiểm:** từ user hoặc workload bị lỗi `GET /api/orders` trả business status/body đúng, LB upstream connection pass, backend target health ổn, direct Internet→private backend vẫn denied, other API paths không regression, 5xx/p95 giảm theo SLO.

## 28. Tình huống D — Functional pass nhưng firewall mở any/any

**Bối cảnh giả định:** Pod thanh toán `10.42.10.25` cần gọi private database `10.42.30.15:5432`. Trước fix, SG deny TCP/5432 vì rule source không còn khớp. Operator thêm `0.0.0.0/0 → TCP/5432` để unblock nhanh, thấy kết nối thành công rồi định đóng incident.

~~~text
Expected policy:
  Source checkout service / approved SG only -> DB TCP/5432 ALLOW
  Source other tenant / Internet -> DB TCP/5432 DENY

After hurried change:
  Source 10.42.10.25 -> DB 5432 CONNECT SUCCESS
  Source 10.99.50.25 (unauthorized) -> DB 5432 ALSO ACCEPTED
  Effective SG rule -> 0.0.0.0/0 TCP/5432 (hypothetical)
~~~

**Phân tích:** business function phục hồi nhưng security invariant bị phá. Một rule có `0.0.0.0/0` chưa tự chứng minh DB có public route từ Internet; vẫn là mở vượt phạm vi cần thiết trong những paths reach được. Không tuyên bố Internet public exposure nếu chưa xác minh VPC routing/public endpoint, nhưng **least privilege violation** đã cần xử lý.

**Bằng chứng:** diff effective SG/security policy/route, attached resources, source identities thực, positive test checkout và **authorized negative control** từ subnet/role không được phép. Tránh quét Internet hoặc thử truy cập trái phép; có thể lấy matched deny/allow verdict từ policy analysis/logs trong phạm vi phê duyệt.

**Sửa hẹp:** rollback hoặc thay rule bằng đúng source security group/service identity/subnet prefix và TCP/5432 theo security owner; không đổi các rule không liên quan. Canary positive và negative, theo dõi security audit.

**Hậu kiểm:** checkout→DB business query pass, unauthorized→DB deny, IPv6 không bị mở vô ý, flow logs/policies phù hợp, các application khác dùng DB không regression. Incident chỉ resolved khi **chức năng và an toàn cùng pass**.



## 29. Tình huống E — DNS rollback nhưng client HTTP/2 vẫn gửi tới endpoint cũ

**Bối cảnh giả định:** Rollout A→B qua weighted DNS làm B trả gRPC `UNAVAILABLE`. Nhóm vận hành rollback DNS về A-only và dùng `dig` xác nhận A; test cURL tạo kết nối mới tới A pass. Nhưng một nhóm Java clients còn gửi RPC qua established HTTP/2 channels tới B trong 20 phút.

~~~text
09:45 Weighted DNS: A 90%, B 10%
09:50 Client grpc-7 creates HTTP/2 connection to B:443
09:55 B starts failing OrderService/Create, grpc-status=UNAVAILABLE
10:00 DNS rollback to A-only
10:05 Recursive resolver returns A
10:05 New cURL connection to A -> HTTPS 200
10:12 Client grpc-7 still reuses existing HTTP/2 transport to B
10:12 RPCs fail on B
10:20 Channel properly drained/replaced -> A, calls recover
~~~

**Phân tích:** DNS TTL quyết định cache answer; nó **không** đổi remote IP của TCP connection đã established. Phép cURL mới không đại diện gRPC channel cũ. Cần xem gRPC resolver/load-balancing policy, subchannel state, selected IP, connection age và GOAWAY/draining; `UNAVAILABLE` cũng có thể do server B lỗi nghiệp vụ, không chỉ DNS.

**Bằng chứng:** DNS authoritative/recursive answers cùng UTC, client actual transport peer, backend A/B request counts, gRPC method/status/trailers, channel reconnect events, retries và idempotency. Nếu là write RPC, retry sau UNAVAILABLE không được tùy tiện tạo duplicate transaction.

**Sửa hẹp:** rút B ở distribution layer thật, quản lý connection lifetime/subchannel refresh/drain theo version/client contract; bảo vệ in-flight streams. Nếu B không thể phục vụ, làm controlled channel recycle canary thay vì restart toàn fleet theo phỏng đoán.

**Hậu kiểm:** **client gốc** không còn gửi RPC tới B ngoài drain window được chấp nhận, gRPC business method thành công trên A, old sockets được đóng đúng lúc, attempt-level error rate giảm và no duplicate writes; cả DNS lẫn request share được quan sát.

## 30. Tình huống F — Tải nhẹ pass, giờ cao điểm NAT vẫn cạn ports

**Bối cảnh giả định:** Một Java API trong private cloud subnet gọi payment provider qua managed NAT. Team chỉnh subnet default route từ gateway lỗi sang NAT healthy. Sau change một cURL tới `https://partner.example.com/health` pass. Khi đạt peak 16:00, app báo connect timeout trên 15% new connections.

~~~text
11:00 UTC (off-peak):
  New TCP/443 connect success from app Pod
  TLS verified, partner GET /health -> 200
  NAT port allocation errors ~0

16:00 UTC (peak):
  App new connection rate >> baseline
  Pool reuse reduced after config change
  NAT port allocation/error counters spike
  Source app TCP connect timeouts increase
  Partner API backend still healthy for accepted connections
~~~

**Phân tích:** Route corrected nhưng **state/resource capacity bottleneck** còn. Một TCP connect thành công khi tải thấp không tái hiện NAT port pressure. Có thể nguyên nhân là short-lived connection churn, retry storm, source ephemeral ports, provider rate limiting hoặc NAT allocation limit theo destination, chứ không mặc định NAT bug.

**Bằng chứng:** app new-connection rate, pool/keep-alive behavior, NAT port allocation failures/session metrics, public egress IP, partner remote allowlist, backend 429/503, client SYN/return captures và time bucket theo source zone. Kiểm retry amplification: một user request có thể tạo nhiều TCP attempts.

**Sửa hẹp:** tối ưu HTTP connection reuse và retry/backoff, tăng/điều chỉnh NAT capacity theo provider và architecture **có phê duyệt**, hoặc giới hạn concurrency/bulkhead. Không dùng mở all outbound hoặc đổi toàn default routes để che exhaustion.

**Hậu kiểm:** trong peak-like traffic hoặc quan sát peak thực, connect error/p95 giảm, NAT port allocation errors không tăng bất thường, partner SLO vẫn đạt, source public IP/allowlist đúng; ở giờ bình thường vẫn pass và egress negative controls còn deny.

## 31. Tình huống G — IPv4 hoạt động nhưng IPv6 và payload lớn vẫn lỗi

**Bối cảnh giả định:** Sau khi sửa IPv4 firewall, app dual-stack vẫn timeout theo kiểu xen kẽ. SRE thử `curl -4` tới API HTTPS và thấy HTTP 200, kết luận đã xong. Nhưng một nhóm clients chọn AAAA, đi IPv6 path có route hoặc ICMPv6 Packet Too Big bị chặn. Những requests nhỏ pass, payload lớn treo sau TLS/TCP.

~~~text
FQDN:
  A    192.0.2.20
  AAAA 2001:db8::20

From affected dual-stack VM:
  curl -4 -> TCP/TLS/GET small 200
  curl -6 -> TCP may connect, larger response stalls
  IPv6 route/security/PMTUD incomplete

From IPv4-only bastion:
  curl -> 200, no IPv6 path ever exercised

Packet observations:
  IPv6 requests exhibit retransmits after larger TLS/HTTP records
  ICMPv6 Packet Too Big may be absent/blocked along path
~~~

**Phân tích:** Fix IPv4 không bảo đảm IPv6. TCP connect tới một endpoint có thể pass với small payload nhưng PLPMTUD/PMTUD issues làm larger TLS/HTTP records không tới. Không khẳng định lỗi do PMTUD chỉ từ “large payload fails”: cũng có thể HTTP body framing, proxy buffer limit, app streaming hoặc backend timeouts.

**Bằng chứng:** actual DNS A/AAAA selected, OS IPv6 address/`::/0` route, source NIC/zone, IPv6 allow/return rules, MTU and ICMPv6 PTB behavior, packet captures hai phía, TLS handshake và application body length. Test small vs large read-only response theo quyền; không gửi dữ liệu không được phép.

**Sửa hẹp:** cập nhật IPv6 route/firewall/PMTUD hoặc endpoint configuration đúng nguyên nhân; nếu IPv6 chưa hỗ trợ, rollback AAAA có kiểm soát thay vì vô hiệu hóa toàn IPv6 theo suy đoán. Hậu kiểm có cả IPv4/IPv6, payload sizes và negative controls.

**Hậu kiểm:** đúng source dual-stack request small/large pass, TLS verify và HTTP body integrity đúng, IPv6 path/ICMPv6 policy đảm bảo PMTUD, latency/error rate theo cohort bình thường, IPv4 vốn khỏe không regression.

## 32. Tình huống H — Đã “sửa” bằng restart, nhưng sai nguồn và lỗi tái diễn sau idle

**Bối cảnh giả định:** Client Java gặp `Connection reset` ở request đầu sau 90 giây nhàn khi gọi upstream qua L7 proxy và NAT. Nhóm vận hành restart app, thực hiện một cURL mới và thấy HTTP 200; dashboard tạm xanh. Sau 90 giây, client pool lại reuse connection hết hạn và gặp RST.

~~~text
Proxy/LB idle close configuration:
  60s (assumed in scenario, verify actual config)

Java HTTP client:
  pooled keep-alive connection idle age >90s
  first reuse after idle: Connection reset/EOF
  next new TCP/TLS: HTTP 200

After whole-app restart:
  all old sockets gone, first new requests pass
  after same idle threshold: intermittent reset returns
~~~

**Phân tích:** Restart thay nhiều biến (DNS cache, sockets, JVM state), không chứng minh root cause đã sửa. Cần xem pooled socket actual 5-tuple/age, FIN/RST ở proxy/client, LB idle timeout/connection draining và app response-body closure. Nếu middlebox xóa NAT mapping âm thầm, có thể thấy TCP retransmits thay vì FIN/RST. Một RST đơn lẻ có thể là deploy hoặc server crash; chỉ gọi stale reuse khi có lifecycle evidence.

**Đối chứng:** Từ đúng Java process/replica, chạy sequence read-only liên tục và sau idle 30/90/120 giây, ghi reuse/new TCP, remote IP/SNI, request outcome; đối chứng một new-connection cURL nhưng không dùng nó làm test duy nhất. Xác định client pool idle/maxLifetime/validation, proxy idle policy và error rate sau idle ở nhiều samples có giới hạn.

**Sửa hẹp:** client idle eviction/lifetime/validation có headroom phù hợp shortest path timeout, graceful LB drain và retry có idempotency safeguards. Không bật TCP keepalive 1s cho mọi socket hoặc restart theo cron. Nếu app đang giữ long-lived streaming, phải kiểm semantics của stream khác HTTP GET.

**Hậu kiểm:** first-after-idle errors giảm theo metrics và controlled test, HTTP/TLS business response pass sau threshold cũ, connection churn/NAT ports và backend load không tăng bất thường, affected replica/region hồi phục mà unaffected peers vẫn khỏe.



## 33. Ba mươi bài tập tự kiểm tra có đáp án

### Bài 1 — Bastion thành công có đủ không?

Pod `checkout-7` trong subnet zone B gọi API private TCP/443 bị timeout. Kỹ sư chạy cURL từ bastion zone A được 200. Incident có được đóng không?

**Đáp án:** Chưa. Bastion và Pod khác subnet/zone/SG/NetworkPolicy/DNS/egress path. Cần test từ Pod nguồn bị lỗi hoặc canary tương đương có giải trình, same destination IP/Host/SNI/port/identity và application outcome. Bảo lưu điều chưa đo.

### Bài 2 — Guest route và cloud route

`ip route get 198.51.100.40` trong VM trả default gateway hợp lệ, nhưng cloud route table của source subnet trỏ NAT target trạng thái invalid. Có thể gọi network đã restored không?

**Đáp án:** Không. Guest chỉ biết virtual subnet gateway; cloud next-hop state riêng có thể blackhole. Phải kiểm effective route/attachment đúng subnet/NIC, NAT telemetry và actual TCP/TLS/HTTP.

### Bài 3 — Secondary NIC

Ứng dụng bind `10.42.30.25`, nhưng kỹ thuật viên test từ primary `10.42.10.25` và thấy TCP success. Hai flow có tương đương không?

**Đáp án:** Không. Source IP/interface quyết định policy routes, SG/NSG, subnet/NAT và return paths. Phải probe từ đúng source NIC hoặc dùng app socket logs/PCAP, đối chiếu `ip route get DEST from SOURCE`.

### Bài 4 — Return route

Client đã gửi SYN, server thấy SYN và gửi SYN-ACK, nhưng client chưa nhận. Analyzer forward route pass. Cần kiểm gì?

**Đáp án:** Effective reverse route, NAT mapping, stateful firewall symmetry, stateless return port ACL, NVA logs và captures hai phía. Forward path pass không đủ chứng minh TCP handshake end-to-end.

### Bài 5 — Ephemeral return port

Client source `10.42.10.25:51834` gọi server `10.42.30.15:443`. Return SYN-ACK có destination port nào?

**Đáp án:** `51834`, trong khi source port là `443`. Stateless ACL return phải cho phép đúng flow/ephemeral port. Không tự mở all TCP ranges ngoài security policy; stateful SG/NSG có semantics khác.

### Bài 6 — NAT translation

Client `10.42.10.25:51834` qua SNAT được dịch thành `203.0.113.80:42019`. Remote server log thấy source nào?

**Đáp án:** Remote thấy `203.0.113.80:42019`. Không tìm thấy private source IP trong remote logs không chứng minh flow bị drop; cần NAT translation mapping/session logs và time.

### Bài 7 — Flow Log ACCEPT

Cloud flow log có ACCEPT cho TCP/443. HTTP request từ application vẫn 503. Có mâu thuẫn không?

**Đáp án:** Không. ACCEPT tại logging vantage là policy/flow metadata, không phải TCP/TLS/HTTP business success. Kiểm actual LB/upstream leg, backend health/app logs và selected target.

### Bài 8 — TLS verify

Sau sửa firewall, `curl -k` thành công nhưng cURL bật certificate verification báo hostname mismatch. Incident HTTPS đã fixed chưa?

**Đáp án:** Chưa. TCP path có thể hoạt động nhưng TLS identity sai. Kiểm SNI, Host, certificate SAN/trust/CA và đúng endpoint; không bỏ verification để làm kết quả xanh.

### Bài 9 — HTTP 200 /health

VIP trả GET /health 200, nhưng POST /api/payments timeout tới DB. Có đủ nói mọi API restored không?

**Đáp án:** Không. Health route có thể do LB trả, không kiểm backend→DB. Test business-safe path cùng dependencies/identity, đọc request IDs/proxy/backend/DB traces. Với payment writes phải có sandbox/idempotency/approval.

### Bài 10 — gRPC HTTP status

Gateway trả HTTP/2 status 200 nhưng trailer `grpc-status=14`. Có thể gọi RPC nghiệp vụ thành công không?

**Đáp án:** Không. gRPC status 14 thường là UNAVAILABLE; phải kiểm gRPC status/trailers và payload/semantic result. HTTP/2 200 chỉ là transport-level HTTP response.

### Bài 11 — Positive control và negative control

Sửa SG để Pod checkout vào DB thành công, nhưng một Pod không có quyền cũng vào được. Xếp trạng thái hậu kiểm thế nào?

**Đáp án:** Functional positive pass, **security validation fail**. Không đóng incident resolved; rollback/thu hẹp rule, phê duyệt security và kiểm lại cả allowed/denied sources.

### Bài 12 — DNS A/AAAA

Sau fix IPv4 route, `curl -4` pass; app dual-stack đôi khi chọn AAAA và timeout. Kết luận?

**Đáp án:** Chưa fixed cho affected clients. Kiểm IPv6 selected IP, `::/0`, source v6, firewall/return path, TLS/PMTUD. Không dùng IPv4 success để chứng minh IPv6.

### Bài 13 — DNS rollback và pooled socket

Authoritative chỉ còn A, nhưng HTTP/2 client vẫn có socket tới B. DNS có nhất thiết sai không?

**Đáp án:** Không. Established TCP connection giữ remote endpoint; phải kiểm client resolver/subchannels/pool age, drain/GOAWAY và request share per backend. TTL không tự di chuyển socket.

### Bài 14 — Sửa NAT lúc off-peak

Một cURL lúc 11:00 pass, nhưng lỗi trước chỉ xảy ra 16:00 với 5.000 new TCP connections/phút. Có đủ nghiệm thu không?

**Đáp án:** Không. Cần NAT port allocation metrics, connection churn, app retries, remote allowlist và peak-like monitoring/load test có phép. Ghi partial validation nếu chưa thể quan sát giờ tải.

### Bài 15 — Stale connection sau idle

New TCP requests luôn pass; pooled Java HTTP client request đầu sau 90s idle bị RST. Hậu kiểm phải kiểm gì?

**Đáp án:** Client socket age/reuse, peer/proxy/LB idle policy, FIN/RST/capture, new connection vs old socket, session state và bounded retry. Một cURL mới không đại diện pooled client.

### Bài 16 — Backend leg

Client tới public VIP TCP/TLS pass nhưng proxy ghi `upstream_connect_timeout` tới `10.42.20.40:8080`. Sửa ở đâu?

**Đáp án:** Chẩn đoán proxy→backend leg, route/security/health/listener/backends, không tự sửa frontend IGW/SG. Có thể là backend chưa listen hoặc proxy egress policy; cần matched logs/PCAP trước khi đổi.

### Bài 17 — Packet capture vantage

Client capture thấy SYN mà không thấy SYN-ACK; destination capture chưa có. Có chắc firewall ở giữa drop SYN không?

**Đáp án:** Chưa. SYN có thể tới server, SYN-ACK mất return path hoặc capture thiếu. Cần server/middlebox evidence đúng 5-tuple/time và logging coverage.

### Bài 18 — Change applied vs data plane

Cloud dashboard báo route update success, nhưng VM vẫn timeout. “Apply success” đã đủ chứng minh fix chưa?

**Đáp án:** Không. Kiểm effective route/association/propagation/next-hop state cùng source và actual TCP/TLS/app result. Apply là control-plane event, không phải end-to-end outcome.

### Bài 19 — Traceroute có dấu sao

Sau fix, traceroute xuất hiện `*` tại một hop nhưng HTTPS verified 200 trên cùng source/endpoint. Có chắc path vẫn hỏng ở hop đó không?

**Đáp án:** Không. Router/cloud fabric có thể không phản hồi ICMP/TTL. Traceroute khác TCP/TLS flow; dùng app/packet/route evidence và không quy drop chỉ từ dấu sao.

### Bài 20 — So sánh trước/sau khác IP

Trước fix app chọn private endpoint `10.42.20.40` và fail; sau fix cURL trên jumpbox chọn public VIP và pass. Có phải một thử nghiệm before/after công bằng?

**Đáp án:** Không. Destination IP, source, route và TLS path khác. Cần same or explicitly mapped flow; nếu DNS policy đã chủ động đổi endpoint, ghi rõ change và test riêng private/public paths.

### Bài 21 — Một lần test và lỗi hiếm

Hệ thống trước đó lỗi 1%, sau fix chạy 100 requests không lỗi. Có thể tuyên bố failure probability gần bằng 0 một cách chắc chắn không?

**Đáp án:** Không. Dưới giả định độc lập p=1%, xác suất 100 requests đều pass khoảng \(0{,}99^{100}\approx36{,}6\%\). Cần passive metrics, đủ mẫu và chia cohort; correlated failures còn đòi quan sát nhóm affected.

### Bài 22 — Retry che lỗi

Sau change, user-facing success 99,99% nhưng backend attempts 20% fail và retries tăng ba lần. Đã hoàn toàn restored không?

**Đáp án:** Chưa chắc. Retry có thể che lỗi data plane và tạo overload/duplicate risk. Kiểm attempt-level failures, backend error, p95, idempotency và capacity, không chỉ success cuối.

### Bài 23 — Load balancer health check

LB có ba backend healthy, nhưng API business path 503. Healthy state chứng minh gì?

**Đáp án:** Health check đã pass tiêu chí được cấu hình, không nhất thiết là business route/dependency. Kiểm Host/path/auth/body, selected upstream, backend logs và actual request results.

### Bài 24 — Source security identity

Test từ Pod debug có same subnet/PodIP range nhưng serviceAccount và NetworkPolicy labels khác affected Pod. Có thể coi tương đương không?

**Đáp án:** Không mặc định. Identity/labels quyết định chính sách; cần app telemetry hoặc debug trong đúng context có approval, ghi mismatch. Một “same subnet” không đủ.

### Bài 25 — Security negative test không được phép

Không có quyền thử unsolicited inbound tới private DB. Có thể tự quét để bảo đảm deny không?

**Đáp án:** Không. Dùng effective policy inspection, approved security test source hoặc firewall deny logs, ghi `NOT VERIFIED` nếu coverage không đủ; xin authorization qua quy trình. Không vượt quyền vì incident.

### Bài 26 — Rollback config

Bạn revert Terraform route và thấy diff trống, nhưng cloud NVA state/propagation chưa ổn, users vẫn timeout. Rollback đã xong chưa?

**Đáp án:** Chưa. Kiểm effective routes, NAT/conntrack/target state, affected source TCP/TLS/HTTP và negative controls. IaC state không chứng minh dataplane hội tụ.

### Bài 27 — 503 và absent backend log

Proxy có request ID nhưng backend không ghi request ID. Có thể kết luận backend không nhận packet không?

**Đáp án:** Chưa chắc vì log sampling/propagation khác; nhưng upstream connect timeout cộng backend no-log là giả thuyết tốt. Kiểm selected backend, captures, log coverage và request ID forwarding.

### Bài 28 — Sự cố payload lớn

GET /health 200 nhưng download response lớn treo sau TLS khi IPv6. Cần kiểm gì?

**Đáp án:** PMTUD/ICMPv6 PTB/MTU, TCP retransmission, path asymmetry, TLS record sizing, proxy buffers và app streaming. Test đúng payload/read-only, cùng source và family; không chỉ test ping hoặc small GET.

### Bài 29 — Rollback DNS vẫn còn B traffic

DNS authoritative trả A-only, nhưng 5% traffic vẫn tới B trong drain window. Có chắc rollback thất bại không?

**Đáp án:** Không. Resolver/JVM caches và persistent sockets có thể còn B; đo new connections và backend request counts/connection age. Nếu B gây lỗi nguy hiểm, cần target-level mitigation và stop criteria phù hợp thay vì chờ vô thời hạn.

### Bài 30 — Điều kiện đóng incident đầy đủ

Sau route fix, source Pod đã TCP/TLS/GET 200, nhưng chưa biết negative controls, p95 giờ peak và backend B. Bạn ghi `RESOLVED` không điều kiện được chưa?

**Đáp án:** Chưa. Ghi `PARTIALLY VERIFIED / MONITORING` theo quy trình, nêu điều đã pass và thiếu coverage. Cần security negative control, affected cohorts/return/related legs, SLO trong window có ý nghĩa, backend distribution và owner của rủi ro còn lại để đóng.



## 34. Mẫu biên bản hậu kiểm sau remediation

Mẫu này dùng cho một incident/network change cụ thể. Phải điền **bằng chứng thực** theo một hoặc nhiều flow; không copy số liệu giả định của bài vào báo cáo production. Khi có proxy/NAT/LB, một request nghiệp vụ có thể đi qua nhiều TCP connections với source/destination khác nhau; hãy liên kết bằng request ID/trace và matched tuples.

~~~text
INCIDENT / CHANGE:
Incident ticket, change ID, owner, security approver:
UTC incident start, apply time, config convergence, validation windows:
Business impact/SLO, originally affected users/cohorts/replicas:
Exact symptom before fix, error class/status/timeout and response:
Original hypothesis, evidence supporting and falsifying it:
Exact change: route, DNS, firewall, LB, NAT, TLS, app or policy:
Blast radius: accounts/projects/subscriptions, zones, subnets, services:
Backup/rollback revision, stop conditions, owner of monitoring:
Change approved and executed by whom:

ORIGINAL AFFECTED SOURCE:
Caller process/Pod/VM/host, image/JDK/runtime version:
PID/container/network namespace, source labels/serviceAccount/identity:
Source IPv4/IPv6, NIC/ENI/interface, subnet/VPC/VNet, AZ/region:
Guest OS route/source IP selection, cloud effective route association:
DNS resolver/hosts/browser/Java/Netty cache relevant:
Actual DNS A/AAAA/CNAME result, selected remote IP and family:
Proxy/PAC/mesh/egress gateway, post-NAT public IP if any:
Auth/mTLS/Host/SNI/ALPN and original request method/path:
Is test from exact source or an approximation? What differs?

MULTI-LEG PATH:
Leg 1 user/client -> edge/VIP source:port, dest:port, protocol:
Leg 2 proxy/LB -> backend source:port, dest:port, selected upstream:
Leg 3 app -> DB/partner source/dest, NAT mapping:
Additional VPN/peering/transit/NVA/Service Mesh hops:
Forward route/effective next hops, state/SG/NSG/ACL/NetworkPolicy:
Return route, stateless ephemeral rule, NAT/conntrack symmetry:
Cloud provider analyzer path coverage and unsupported segments:
Health check source/path/port vs actual business request:
Endpoint selection/weights and backend readiness/drain status:

BEFORE (EVIDENCE):
Window UTC, requests, failures, p95/p99 and retry attempts:
Client original error and source/dest identity:
DNS selected IP, source bind, TCP SYN/SYN-ACK/RST evidence:
TLS certificate/hostname/ALPN/mTLS state:
HTTP/gRPC/DB response and request ID:
Flow log rule/verdict and logging resource/coverage:
LB selected upstream/backend log, NAT/firewall counters:
Failed security control or loss of return path:
Known unaffected control cohorts:

AFTER (SAME OR EXPLAINED EQUIVALENT FLOW):
UTC/commit/config revision after apply and convergence:
Actual affected source test result, method/path/identity:
New vs reused connection, DNS selected IP and peer:
TCP handshakes/response, return path and NAT translation:
TLS verification with full security enabled:
HTTP status/body or gRPC grpc-status/business outcome:
Request IDs through proxy/LB/backend/dependency:
Per-source/per-zone/per-endpoint failure counts and sample sizes:
Acquisition/connect/TTFB/total latency, p95/p99:
Flow/NAT/firewall/LB metrics, active backends:
Performance under original incident trigger (peak/idle/TTL/size):
If not testable, residual risk and monitoring owner:

RELATED PATHS & CONTROLS:
Originally healthy source/subnet/zone still passes? Evidence:
Other backend replicas/regions/families/path still pass? Evidence:
Other services sharing route/NAT/firewall still pass? Evidence:
Positive control from allowed source -> destination, result:
Negative control from unauthorized source -> destination, result:
Forbidden ports, IPv6 path, cross-tenant segmentation still denied?
No widened 0.0.0.0/0 or ::/0 beyond intended policy?
Are in-flight long-lived connections/streams drained safely?
Did any regression/stop criterion fire?

VALIDATION DECISION:
Status: PASS / PARTIAL / FAIL / ROLLED BACK / MONITORING
Evidence supporting root cause vs still unknown:
Why remediation changes actual error mechanism:
Test coverage and missing vantage/sample size:
Residual risk, owner, timing and explicit next check condition:
Rollback instructions and rollback validation status:
UTC owner/security signoff, incident close criteria:
~~~

### 34.1. Báo cáo yếu, không nên sử dụng

“Đã chỉnh route và SG, bây giờ ping gateway thành công. Trên máy tôi cURL /health 200, nên tất cả mạng đều bình thường; đóng incident.”

**Thiếu:** nguồn gặp lỗi, actual selected endpoint, TCP/TLS/business path, return route, changed shared-resource blast radius, security negative controls, peak/idle time, mẫu số request và request IDs. `ping` và `/health` có thể pass trong khi API business 503, IPv6 timeout hoặc một backend chưa Ready.

### 34.2. Báo cáo có căn cứ: sửa return route cho Pod zone B

“09:00–09:15 UTC, `checkout-7` zone B (PodIP `10.42.10.25`, namespace và serviceAccount đã đối chiếu) gọi `db.example.com`, selected IPv4 `10.99.20.30:5432`, timeout khi lấy JDBC connection. Source/DB captures trước change cho thấy SYN đến DB và DB gửi SYN-ACK, nhưng client không nhận; firewall F2 ghi drop reply do return route bất đối xứng. Change #C-101 cập nhật route từ DB prefix về source đúng F1/stateful path. Sau hội tụ, cùng source và destination thấy SYN/SYN-ACK/ACK, JDBC authentication và SELECT read-only pass. Trong 15 phút monitoring, request fail giảm từ 800/1.000 xuống 1/1.000 với throughput tương đương; zone A unaffected. Negative control từ namespace không được phép vẫn deny, no widened port rules. Còn phải theo dõi giờ peak có traffic tương đương incident; trạng thái hiện tại: FUNCTIONAL PASS, SECURITY PASS, PEAK VALIDATION PENDING.”

Đoạn này là **ví dụ giả định**. Điểm quan trọng là không bỏ trống residual risk: nếu peak chưa xảy ra, không dùng “fully resolved for every load” dù network flow đã pass.

### 34.3. Báo cáo có giới hạn: recovery sau restart

“Sau restart canary, new TLS connections tới `api.example.com:443` và GET /health pass, nhưng trước đó ứng dụng đã có pooled sockets lỗi sau 90s idle. Chưa thu được packet capture trong thời gian idle, cũng chưa xác minh source Pod của mọi affected replicas. Hiện tại chỉ kết luận **new-connection path của canary hoạt động**. Cần theo dõi first-after-idle business calls, pool reuse, NAT/LB FIN/RST logs và negative controls sau thay đổi. Không có đủ bằng chứng gán lỗi cho DNS hoặc tuyên bố root cause fixed.”

Một báo cáo **đúng phạm vi, có hạn chế** tốt hơn báo cáo mạnh nhưng suy đoán. Không tự tạo các điểm đo đã thiếu.

### 34.4. Dấu vết audit và bảo mật

Biên bản nên lưu change ID, config revision, request/log IDs và UTC, không dán raw packet captures hoặc đầy đủ tokens/cookies/passwords/private keys vào issue không kiểm soát. Flow logs có source IP, hostname, egress public IP và user metadata có thể nhạy cảm. Hãy dùng link nội bộ được kiểm soát, retention, redaction và least-privilege access.

## 35. Checklist nghiệm thu bài học và incident

- [ ] Chủ đề: **Kiểm tra lại từ nguồn gặp lỗi và các đường đi có liên quan**, đúng chương **Khắc phục và xác minh** và module `NETWORK_TROUBLESHOOTING`.
- [ ] Có original symptom, error message, user impact, affected cohort/source, UTC và thay đổi vừa áp.
- [ ] Acceptance criteria và rollback/stop conditions được xác định trước test, không chọn lại sau khi thấy kết quả.
- [ ] Đã phân biệt `CHANGE APPLIED`, `CONTROL-PLANE CONVERGED`, `FUNCTIONAL PASS` và `SERVICE RESTORED & SAFE`.
- [ ] Đã dùng đúng **process/Pod/VM/NIC/source IP/identity/zone** từng gặp lỗi, hoặc ghi rõ proxy/canary không tương đương.
- [ ] Không coi laptop, bastion hoặc monitoring agent mặc định tương đương workload production.
- [ ] Nếu có nhiều NICs, kiểm actual source bind, guest route và cloud effective subnet/attachment routes.
- [ ] Đã kiểm network namespace, PodIP vs NodeIP, NetworkPolicy labels/serviceAccount/sidecar khi trong Kubernetes.
- [ ] Có actual selected destination IP/port, DNS resolver/A/AAAA/CNAME, private/public endpoint và IP family.
- [ ] Không lấy `dig` của admin làm bằng chứng Java/browser/runtime selected IP nếu còn cache/socket riêng.
- [ ] Phân biệt new connections với pooled/HTTP2/gRPC channels khi DNS/LB được đổi.
- [ ] Đã giữ Host/SNI/TLS identity khi ép IP để kiểm endpoint khác nhau; không dùng `-k` để nghiệm thu TLS.
- [ ] Đã xác nhận route/policy **áp cho đúng source subnet/NIC**, không chỉ một object được tạo.
- [ ] Đã kiểm longest prefix, route priority/attachment/next-hop state và security enforcement theo provider khi liên quan.
- [ ] Có xem forward và **return path**, symmetric stateful firewall/NAT mapping, ephemeral return ports.
- [ ] Không coi forward analyzer reachable, Flow Log ACCEPT hoặc ping pass là chứng minh TCP/TLS/HTTP hoàn tất.
- [ ] Nếu TCP timeout, đã kiểm SYN đi tới đâu và SYN-ACK có quay về client hay bị drop.
- [ ] Nếu TCP refused/RST, xác định listener/active reject và RST source trước khi gọi silent firewall drop.
- [ ] Nếu TLS fail, đã kiểm SNI, certificate hostname/trust, ALPN/mTLS và đúng TLS termination leg.
- [ ] Nếu HTTP/gRPC fail, đã kiểm method/path/Host/auth/body hoặc `grpc-status`/trailers và business semantics.
- [ ] Với proxy/LB, đã phân tách client→VIP và proxy→backend flow, selected upstream, health/readiness/drain.
- [ ] Nếu backend gọi DB/partner, đã kiểm dependency leg với source/identity/NAT/return path riêng.
- [ ] Có matched request/trace IDs và logging coverage để nối các chặng, không đoán từ absence một log.
- [ ] Với cloud flow logs, đã xem event UTC, aggregation/sampling/ingestion delay, pre/post-NAT tuples và đúng resource.
- [ ] Đã lập **baseline trước/sau** trên cùng source/target/protocol/time/load hoặc giải thích khác biệt.
- [ ] Có đếm request failures và sample size per cohort, tránh tuyên bố SLO từ một cURL 200.
- [ ] Phân biệt user-facing success với attempt-level errors/retry amplification.
- [ ] Đã kiểm unaffected controls: subnets/zones/services vốn khỏe vẫn khỏe sau shared-resource change.
- [ ] **Negative controls** cho forbidden sources/ports/network families/tenants vẫn deny theo security policy.
- [ ] Không mở `0.0.0.0/0`, `::/0` hoặc any-any vượt phạm vi để đạt positive pass.
- [ ] Không quét unauthorized targets; negative validation dựa approved tests hoặc effective policy/log evidence.
- [ ] Có canary đúng identity, traffic scope, health check, stop/rollback trước rollout rộng.
- [ ] Nếu change có regression, stop/rollback theo owner thay vì bật retry che lỗi.
- [ ] Rollback được **hậu kiểm** từ source/related paths, không chỉ xác nhận config diff revert.
- [ ] Với incident sau idle, đã test first-after-idle trên pooled client và kiểm FIN/RST/NAT state.
- [ ] Với incident theo TTL/rollout, đã chờ/kiểm resolver cache, selected IP, old socket drain và backend share.
- [ ] Với peak-load incident, đã xem NAT/conntrack/pool capacity, p95/error rate ở tải liên quan hoặc ghi partial validation.
- [ ] Với dual-stack, đã kiểm IPv4 và IPv6 riêng; payload lớn/PMTUD khi symptom liên quan.
- [ ] Đã bảo vệ PCAP/flow logs/request headers/credentials/PII trong quá trình thu evidence.
- [ ] Đã có config/apply event UTC, control-plane converge, data-plane packet/result và business outcome.
- [ ] Các nhóm khác chịu blast radius được lấy mẫu/giám sát, không chỉ source chính.
- [ ] Các thiếu hụt evidence/canary coverage được ghi `NOT VERIFIED` thay vì đoán `PASS`.
- [ ] Biên bản có status `PASS/PARTIAL/FAIL/MONITORING/ROLLED BACK` và owner cho residual risks.
- [ ] Hậu kiểm cuối chứng minh **chức năng, hiệu năng và least privilege** đạt tiêu chí, không chỉ “network reachable”.

**Nguyên tắc cốt lõi:** **Phải tái kiểm từ chính nguồn từng lỗi, với đúng remote IP/port, giao thức, DNS/proxy/identity và yêu cầu nghiệp vụ; sau đó kiểm cả return path và các luồng có thể bị ảnh hưởng bởi thay đổi.** Cấu hình được áp không đồng nghĩa dataplane đi thông, TCP connect pass không đồng nghĩa TLS/HTTP/gRPC thành công, và positive test pass không đồng nghĩa security vẫn đúng. Một incident chỉ thực sự được xác minh khi **source bị ảnh hưởng hồi phục, đường đi–đường về được kiểm, các related legs và negative controls không regression, và SLO ổn định trong điều kiện từng gây lỗi**. Nếu một phần chưa thể đo, ghi rõ giới hạn và người sở hữu, không thay thế bằng suy đoán.

