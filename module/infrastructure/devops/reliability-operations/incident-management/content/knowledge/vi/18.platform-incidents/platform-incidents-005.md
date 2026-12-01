# Ứng phó DNS, load balancer và định tuyến sai

## Mục tiêu học tập

Sau bài học, người học có thể:

- Vẽ và kiểm tra đường phục vụ **client → DNS resolver → authoritative DNS → địa chỉ đích → TLS/L4/L7 load balancer → ingress/gateway → Service/EndpointSlice → Pod/VM → dependency**.
- Phân biệt lỗi **DNS** (`NXDOMAIN`, `SERVFAIL`, timeout, bản ghi sai, cache/TTL, split-horizon, DNSSEC), lỗi **load balancer** (listener, target health, kết nối, TLS, quá tải) và lỗi **định tuyến sai** (route IP, host/path, policy, gateway, vùng/zone/region).
- Xác định **điểm quan sát** và **nơi phát lỗi** để tránh kết luận “DNS hỏng” chỉ vì không truy cập được một hostname hoặc “ứng dụng lỗi” chỉ vì gateway trả 503.
- Dùng các phép kiểm tra **chủ yếu chỉ đọc**, gồm `dig`/`nslookup`, `curl`, `openssl s_client`, công cụ mạng, `kubectl`, metrics/logs của DNS, LB và gateway, theo đúng quyền được cấp.
- Hiểu tác động của TTL, resolver cache, negative caching, DNS propagation, session/connection reuse, health check và cross-zone capacity tới quyết định chuyển lưu lượng.
- Chọn biện pháp giảm thiểu an toàn: khôi phục bản ghi/route đúng, cô lập target lỗi, chuyển traffic từng bước, giữ fallback, bảo vệ session và dữ liệu, không mở toàn bộ firewall hoặc tắt TLS/DNSSEC tùy tiện.
- Tổ chức phản ứng theo **Incident Command**, phân vai DNS, Network, Platform, Application, Data, Communications và provider liaison; ghi rõ giả thuyết, thẩm quyền và quyết định.
- Xác minh khôi phục bằng **SLI, hành trình người dùng, TLS, traffic distribution, dữ liệu, backlog và khả năng chịu lỗi**, không chỉ bằng một lần `dig` trả IP hoặc LB đổi trạng thái `healthy`.
- Viết runbook, diễn tập và postmortem không đổ lỗi để giảm sự cố lặp lại do thay đổi DNS, LB và cấu hình route.

Bài học thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module đào tạo cách quản lý sự cố từ **phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** đến **truyền thông trong khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập**. Với DNS và routing, một thay đổi nhỏ có thể làm sai đường đi của lượng lớn request; vì vậy mọi kết luận và thao tác cần bám vào **bằng chứng theo từng tầng**.

> **Nguyên tắc:** DNS trả đúng địa chỉ **không bảo đảm** kết nối TCP/TLS hoặc giao dịch thành công. Load balancer báo backend `healthy` **không bảo đảm** luồng nghiệp vụ đúng. Một request timeout **không chứng minh** có lỗi DNS hay mất route. Hãy xác định **request đi được đến bước nào, theo nguồn nào, ở thời điểm nào**, rồi chọn phép thử nhỏ nhất để phân biệt giả thuyết.

## 1. Bản đồ failure domain và loại định tuyến

Từ “định tuyến” có thể chỉ nhiều cơ chế khác nhau, không nên dùng lẫn.

| Tầng | Thành phần ví dụ | Quyết định | Triệu chứng khi sai |
| --- | --- | --- | --- |
| **DNS resolution** | Authoritative nameserver, recursive resolver, CoreDNS, cache | Hostname được trả về bản ghi nào? | NXDOMAIN, SERVFAIL, IP/alias cũ hoặc sai |
| **IP routing / network** | VPC route table, BGP, subnet, firewall, NAT, CNI | Gói IP đi qua đường nào? | Connect timeout, packet loss, route lệch/không đối xứng |
| **Transport/L4 LB** | TCP/UDP load balancer, listener, target group | Kết nối được phân tới target nào? | Connection timeout/refused/reset, thiếu healthy target |
| **TLS** | SNI, certificate, mTLS, TLS termination/passthrough | Client và server có bắt tay/được xác thực? | Certificate mismatch, handshake failure |
| **L7 LB / proxy** | Ingress, API gateway, HTTP proxy, service mesh | Host/path/header/method/weight tới backend nào? | 404, 502/503/504, sai backend, loop/redirect |
| **Kubernetes Service discovery** | Service, EndpointSlice, proxy hoặc eBPF data path | Backend pod/IP/port nào được chọn? | Service tồn tại nhưng không có endpoint đúng |
| **Ứng dụng/dependency** | Handler, database, queue, vendor API | Request được xử lý/ghi dữ liệu ra sao? | 5xx/timeout dù DNS, route, TLS đều đúng |

Một sự cố có thể cắt ngang nhiều tầng. Ví dụ một thay đổi `Service selector` làm EndpointSlice rỗng; gateway trả 503, nhưng DNS của domain vẫn hoàn toàn đúng. Ngược lại, gateway và backend khỏe có thể bị toàn bộ khách hàng bỏ lỡ vì CNAME công khai trỏ sai.

### 1.1. Data plane và control plane

- **DNS data plane:** resolver trả lời truy vấn từ bản ghi/cached data; **DNS control plane:** nơi cập nhật zone/record, registrar, automation và provider API.
- **LB data plane:** listener, proxy, target connections thực sự nhận traffic; **LB control plane:** API tạo target group/rule, controller sync trạng thái.
- **Kubernetes data plane:** Pod, Service routing và app đang phục vụ; **Kubernetes control plane:** API server, controller, scheduler cập nhật desired state.

Một control plane có thể lỗi trong khi data plane cũ vẫn phục vụ. Đừng làm mất cấu hình khỏe chỉ vì không đọc được API quản trị.

### 1.2. Ranh giới lỗi không nhất thiết là một AZ

DNS resolver công khai có thể dùng hạ tầng khác với vùng chạy app. LB ở một region có thể phụ thuộc IAM/API quản trị dùng chung. Global DNS/traffic manager có thể chọn region sai dù các region riêng đều khỏe. Cần ghi **failure domain của từng thành phần**, không mặc định “đa AZ” là đã chịu mọi lỗi định tuyến.

## 2. Đường đi của request và điểm kiểm tra

~~~mermaid
flowchart LR
    C["Client / synthetic"] --> R["Recursive DNS resolver"]
    R -. "Hỏi khi cần" .-> A["Authoritative DNS"]
    R --> IP["IP / alias được phân giải"]
    IP --> LB["L4/L7 Load Balancer"]
    LB --> GW["Ingress / Gateway / Reverse proxy"]
    GW --> S["Service / EndpointSlice"]
    S --> PA["Pod / VM - AZ A"]
    S --> PB["Pod / VM - AZ B"]
    PA --> DB["Database / Queue / Vendor"]
    PB --> DB
    CP["DNS/LB/K8s control planes"] -. "Cấu hình" .-> A
    CP -. "Cấu hình" .-> LB
    CP -. "Cấu hình" .-> S
~~~

Sơ đồ là **mô hình**, không bắt buộc mọi hệ thống có tất cả các hop. Có hệ dùng DNS → CDN → WAF → LB → gateway; có hệ dùng L4 load balancer trực tiếp tới VM; có hệ mesh định tuyến east-west giữa Pod.

### 2.1. Câu hỏi theo từng chặng

| Chặng | Phép đo ưu tiên | Câu hỏi |
| --- | --- | --- |
| **Tên → DNS** | RCODE, answer, CNAME chain, TTL, resolver và location | Có bản ghi hợp lệ, nhất quán theo client segment không? |
| **DNS → IP** | Địa chỉ A/AAAA, public/private, routing scope | IP trả về có thuộc đích mong đợi và có tuyến tới đó không? |
| **IP → TCP** | Connect duration, SYN/retransmit, reset, port/listener | Có thiết lập được kết nối đúng port từ vantage point đó? |
| **TCP → TLS** | SNI, certificate SAN, chain, expiry, mTLS | TLS lỗi dù TCP đã kết nối thành công? |
| **TLS → LB target** | Listener/rule, LB access log, healthy targets, backend metrics | LB chọn backend nào, có quá tải, drop hay retry không? |
| **Gateway → Service** | Host/path route, Service selector, ports, EndpointSlice | Request có đến đúng Service, namespace và endpoint? |
| **Service → app** | Request ID, tracing, app logs, readiness, version | Handler có nhận request và trả đúng dữ liệu? |
| **App → data** | Database/queue status, transaction, I/O, backlog | Timeout có gây mất/trùng công việc, đã commit chưa? |

### 2.2. “Tôi thử ở máy mình chạy được” chưa phải kết luận

Khác biệt theo **vantage point** có thể gồm DNS resolver, IPv4/IPv6, mạng công ty/VPN, region/AZ, nguồn client, cache, route, TLS policy và quyền. Một phép `curl` trên bastion thành công **không chứng minh khách hàng dùng mạng di động ở khu vực khác thành công**. Cần kết hợp synthetic ở ngoài hệ thống và nguồn có phạm vi đại diện.

## 3. Phát hiện, phân cấp tác động và kích hoạt Incident Command

Sự cố DNS/routing có thể làm **toàn bộ dịch vụ biến mất ở một nhóm khách hàng** mà CPU/Pod vẫn bình thường. Severity dựa vào tác động, không chỉ số lượng record/LB rule bị lỗi.

### 3.1. Những dữ kiện tối thiểu

1. Dịch vụ và **user journey** nào bị lỗi? Giao dịch thanh toán, đăng nhập, API đọc, webhook?
2. **Phạm vi:** tất cả client hay một ISP, region, AZ, VPC, tenant, IPv6 hoặc hostname?
3. **Tỷ lệ thành công, latency, thời gian bắt đầu** và số request bị ảnh hưởng?
4. Có nguy cơ **giao dịch timeout nhưng đã commit**, retry tạo trùng hoặc queue bị tồn?
5. **Bằng chứng đường request:** DNS trả gì, TCP/TLS ra sao, gateway status do đâu phát?
6. Có thay đổi DNS, LB, Ingress, Gateway, NetworkPolicy, cert, firewall hoặc rollout gần thời điểm đó?
7. Có **fallback** và headroom vùng còn lại, hay chuyển traffic sẽ gây cascade?
8. Alert đã có **người ACK**, có cần mở Incident Command theo chính sách không?

### 3.2. Ma trận ảnh hưởng minh họa

| Tình trạng | Tác động có thể có | Hướng xử lý |
| --- | --- | --- |
| DNS record sai trong staging, không có khách hàng | Tác động thử nghiệm | Ticket/chuyển cấp theo chính sách |
| Một subset resolver trả NXDOMAIN cho hostname production | Khách hàng theo mạng/region bị lỗi | Page DNS/network/service owner, đánh giá severity |
| LB một target lỗi nhưng replica khác đủ tải | Dự phòng giảm, có thể chưa mất giao dịch | Triage target, theo dõi capacity và SLI |
| LB không còn healthy backend cho API thanh toán | Giao dịch thất bại rộng | Incident Command nếu đạt ngưỡng tác động |
| Route Ingress chuyển sang nhầm service/tenant | Giao dịch sai hoặc lộ dữ liệu tiềm ẩn | Bảo vệ dữ liệu/bảo mật; gọi Security/Data owner |
| DNSSEC chain lỗi khiến validating resolver SERVFAIL | Một số hoặc nhiều client không phân giải được | Khẩn cấp theo phạm vi, cần DNS/registrar specialist |
| Multi-region traffic manager chọn region chưa sẵn sàng | Lỗi diện rộng, thiếu capacity vùng sống | IC, cloud/network, business owner, DR authority |

Các nhãn Sev1/Sev2 phải theo **ma trận của tổ chức**, không dựa máy móc vào số phút hoặc số record.

## 4. Phân vai trong Incident Command

| Vai trò | Phạm vi trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Severity, điều phối, quyết định theo policy, timeline, update cadence |
| **Service/technical lead** | Đường request và tác động end-to-end, lựa chọn phương án giảm thiểu |
| **DNS owner** | Zone, registrar/delegation, record, DNSSEC, authoritative/recursive evidence |
| **Network/LB SME** | Listener, targets, route, firewall, NAT, packet loss, cross-zone capacity |
| **Platform/Kubernetes SME** | Ingress/Gateway, Service, EndpointSlice, CNI, Pod readiness, controller sync |
| **Application owner** | Handler, host/path contract, version, redirect, TLS dependencies, retry |
| **Data/Storage SME** | Idempotency, commit, queue, replication, backlogs và data correctness |
| **Cloud/CDN/provider liaison** | Support tickets, provider status, DNS/LB management service, capacity |
| **Communications lead** | Thông báo tác động đã xác minh và mốc cập nhật tiếp |
| **Scribe** | Ghi giả thuyết, nguồn bằng chứng, thay đổi, operator, guardrail và kết quả |
| **Authority approver** | Quyết định chi phí, DR/cross-region, dữ liệu/compliance hoặc scope vượt quyền |

**Không giao tất cả thao tác cho IC**. IC điều phối quyết định và phân rõ operator. Với sự cố kéo dài, cần người thay ca được **read-back/ACK vai trò** và giữ một responder/backup cho alert critical mới.

### 4.1. Chuyển cấp theo mục đích

- **No-ACK:** không ai nhận page đúng hạn → backup/tuyến cuối.
- **Functional:** cần DNS registrar/DNSSEC, cloud LB, CNI, networking, TLS, data hoặc vendor support.
- **Management/authority:** cần thay đổi rủi ro cao, chi phí cross-region, quy định dữ liệu hoặc policy.
- **Incident Command:** điều phối nhiều workstream và truyền thông, không thay thế approval chuyên môn.

## 5. Triệu chứng mạng và DNS thường bị nhầm

| Triệu chứng | Những giả thuyết cần phân biệt | Bằng chứng có giá trị |
| --- | --- | --- |
| **NXDOMAIN** | Tên không tồn tại trong view/zone được truy vấn, nhầm hostname, negative cache | RCODE, authoritative zone, resolver location, record/delegation |
| **SERVFAIL** | DNSSEC validation, authoritative lỗi, recursive lỗi, timeout upstream | DNSSEC/DS, query tới nhiều validating resolvers và authoritative |
| **DNS timeout** | Không kết nối resolver, UDP/TCP 53 bị chặn, resolver quá tải | Resolver reachability, network metrics, timeout từng vantage |
| **Trả IP cũ** | TTL cache, stale resolver, split-horizon, geo/weighted answer | TTL, resolver IP, authoritative answer, change timeline |
| **Chỉ IPv6 lỗi** | AAAA trỏ sai, IPv6 path/health khác, client chọn family khác | A vs AAAA, `curl -4` / `-6` và route |
| **TCP connect timeout** | Route, firewall, target không phản hồi, packet loss | Connect timing, flow logs, LB listener/target |
| **Connection refused/reset** | Listener/port, policy reject, proxy reset, process không nghe | TCP outcome, port, backend/proxy logs |
| **TLS handshake fail** | SNI, certificate, trust chain, mTLS, protocol mismatch | Certificate SAN/expiry, `openssl`, LB/TLS logs |
| **HTTP 404** | Host/path routing, rewrite hoặc app path | Nơi phát status, gateway rule và app request ID |
| **HTTP 502/503/504** | Gateway/backend selection, upstream lỗi/chậm, app tự trả | LB status vs upstream status, target health, traces |
| **Một AZ lỗi** | Target placement, subnet/route/CNI, zone storage | Per-zone traffic/SLI, target health, capacity |
| **LB healthy nhưng nghiệp vụ lỗi** | Probe quá nông, application/dependency, data inconsistency | Synthetic transaction, tracing, DB/queue correctness |

**Một dòng lỗi có thể là hậu quả của tầng khác.** App timeout database có thể gây LB 504; DNS bị đổi sai có thể khiến client không hề chạm tới LB. Hãy tìm **nguồn phát và quan hệ thời gian**.

## 6. Kiến thức DNS cần có khi ứng phó

### 6.1. Recursive và authoritative

- **Authoritative DNS:** quản lý câu trả lời cho zone thuộc quyền, với bản ghi, TTL và thông tin delegation liên quan.
- **Recursive resolver:** thay client tìm câu trả lời, có thể cache bản ghi, negative responses và trạng thái lỗi.
- **Stub/client resolver:** thư viện/hệ điều hành/ứng dụng gọi resolver; cũng có thể cache hoặc dùng quy tắc chọn DNS server riêng.

Khi authoritative đã sửa nhưng recursive vẫn trả giá trị cũ, **không nhất thiết authoritative đang lỗi**. Cần biết cache nào còn hiệu lực, có stale answer nào được sử dụng và client dùng resolver nào.

### 6.2. Các loại record

| Record / cơ chế | Mục đích | Lỗi dễ gặp |
| --- | --- | --- |
| **A** | Hostname → IPv4 | IP cũ/sai zone, trỏ tới target không phục vụ |
| **AAAA** | Hostname → IPv6 | IPv6 bị lỗi trong khi IPv4 khỏe |
| **CNAME** | Alias tới tên khác | Alias chain sai, đích không tồn tại hoặc quá nhiều bước |
| **NS** | Delegation nameserver | Delegation sai sau đổi provider |
| **SOA** | Thông tin zone, trong đó có giá trị liên quan negative caching | Quên tính cache phủ định khi record vừa bị xóa |
| **TXT** | Policy/verification và metadata theo ứng dụng | Không phải địa chỉ backend; dùng sai có thể gây lỗi xác minh |
| **SRV** | Service discovery trong một số hệ thống | Target/port không hợp lệ |
| **DS/DNSKEY/RRSIG** | Chuỗi tin cậy DNSSEC | DS không khớp key, chữ ký hết hạn → validation failure |
| **ALIAS/ANAME** | Tính năng tổng hợp của provider cho tên apex, không phải loại record DNS chuẩn chung | Cách trả lời/health failover tùy provider |

Không tự viết CNAME ở zone apex nếu công nghệ DNS đang dùng không hỗ trợ theo hợp đồng provider; các tính năng ALIAS/ANAME không đồng nhất giữa các hãng.

### 6.3. RCODE và ý nghĩa

- **NOERROR:** truy vấn xử lý được; vẫn có thể không có record thuộc loại hỏi (*NODATA*), không chứng minh endpoint hoạt động.
- **NXDOMAIN:** tên được hỏi không tồn tại theo view và dữ liệu resolver đang có. Có thể bị cache phủ định.
- **SERVFAIL:** resolver không thể hoàn tất; có thể do DNSSEC, authoritative hoặc vấn đề upstream.
- **REFUSED:** server từ chối trả lời theo policy/quyền, không tự suy ra tên không tồn tại.
- **Timeout:** không nhận response trong thời gian công cụ chờ, có thể do network/UDP/TCP/server.

`dig +short` chỉ hiện phần answer ngắn, **không đủ để phân biệt NXDOMAIN, SERVFAIL, REFUSED và NOERROR/NODATA**. Khi sự cố, ưu tiên xem header/status và nguồn DNS server.

## 7. Chẩn đoán DNS từ nhiều vantage point

### 7.1. Lệnh quan sát với tên giả lập

~~~bash
# api.example.com là tên tài liệu minh họa, không phải endpoint thật.
# Xem đầy đủ RCODE, Answer, Authority, TTL và server đã trả lời.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Truy vấn một resolver CÓ QUYỀN sử dụng, ví dụ resolver lab.
dig @192.0.2.53 api.example.com A

# Xem delegation NS và thông tin SOA.
dig example.com NS
dig example.com SOA

# Nếu mạng/OS có nslookup thay cho dig.
nslookup api.example.com
~~~

Các địa chỉ `192.0.2.0/24` và `example.com` là **dải/miền dành cho tài liệu**, không đại diện tài nguyên có thể kết nối thật. Chỉ thay bằng resolver, hostname và môi trường đã được cấp phép. Đừng gửi tên nội bộ nhạy cảm tới public resolver khi chính sách không cho phép.

### 7.2. Bảng điều tra câu trả lời khác nhau

| Vantage point | Kết quả | Cách diễn giải đúng |
| --- | --- | --- |
| DNS server authoritative | A mới | Dữ liệu zone đã được cập nhật tại nguồn đó; chưa chứng minh mọi authoritative đồng bộ |
| Recursive 1 | A cũ, TTL còn | Có thể là cache hợp lệ, cần theo dõi TTL/chuỗi alias |
| Recursive 2 | NXDOMAIN | Có thể negative cache, delegation/view khác hoặc thay đổi sai |
| Pod trong cluster | SERVFAIL | Kiểm tra CoreDNS/forwarding, DNSSEC, network policy |
| Máy cá nhân qua VPN | IP private | Split-horizon có thể là thiết kế đúng, không phải record public sai |
| Client IPv6 | AAAA trỏ vùng lỗi | Phạm vi IPv6-specific; không kết luận toàn bộ client lỗi |

Ghi **resolver IP, vị trí, record type, TTL, RCODE, answer, timestamp với timezone và thuộc tính internal/public view**. Đừng tổng hợp “DNS chập chờn” mà không biết kiểu khác biệt nào.

### 7.3. Kiểm tra delegation khi phù hợp

`dig +trace` có thể giúp hiểu đường delegation trong public DNS nhưng **không hoạt động tương đương với internal/split-horizon DNS**, có thể bị chặn bởi firewall và có thể phát truy vấn trực tiếp tới nhiều server. Chỉ dùng khi được phép, không coi một trace thất bại là bằng chứng authoritative down.

## 8. TTL, cache, negative caching và DNS propagation

### 8.1. TTL không phải công tắc chuyển traffic tức thời

**TTL** hướng dẫn resolver thời gian có thể cache một bản ghi. Trên thực tế còn có:

- Cache ở recursive resolver, OS, browser, runtime/JVM, proxy và ứng dụng.
- CNAME chain có nhiều TTL khác nhau.
- Cache phủ định đối với `NXDOMAIN` hoặc không có bản ghi theo cơ chế DNS.
- Resolver dùng chính sách min/max TTL hoặc phục vụ bản ghi cũ khi upstream lỗi.
- Kết nối TCP/TLS/HTTP2/QUIC **đang mở** có thể tiếp tục đi tới địa chỉ cũ mà không hỏi DNS lại.
- DNS failover dựa health check có thời gian phát hiện, kiểm chứng và cập nhật riêng.

Do đó giảm TTL từ 300 giây xuống 30 giây **ngay lúc incident** không buộc các cache đã lưu TTL cũ hết hạn lập tức.

### 8.2. Lịch thay đổi có chuẩn bị

Ví dụ dự kiến chuyển `api.example.com` sang LB mới:

1. Xác minh LB mới đã có listener, TLS, backend và capacity.
2. Giảm TTL **trước thay đổi đủ sớm** theo kế hoạch có hiệu lực với các cache hiện hữu.
3. Kiểm tra CNAME/A/AAAA/alias và cả DNSSEC/delegation nếu liên quan.
4. Dùng canary/weighted routing nếu provider hỗ trợ và chính sách cho phép.
5. Quan sát câu trả lời từ các resolver/vantage points và traffic thực tới hai đích.
6. Đảm bảo đích cũ còn hoạt động đủ lâu hoặc có phương án chuyển traffic trong mạng.
7. Chỉ decommission đích cũ sau khi kiểm tra traffic, cache và rủi ro session.
8. Có rollback plan rõ, không giả định record đổi trở lại sẽ có hiệu lực tức thì.

### 8.3. Negative cache

Nếu một hostname mới được truy vấn **trước khi record tạo**, resolver có thể cache negative response theo thông tin SOA và policy DNS. Sau khi tạo A/CNAME, một số khách hàng **vẫn nhận NXDOMAIN trong một thời gian**. Cần xem negative TTL và kết quả từ recursive cụ thể; tránh kết luận toàn bộ DNS chưa cập nhật.

### 8.4. Split-horizon là chủ ý hoặc nguyên nhân

Cùng `api.example.com` có thể trả IP private trên VPN và IP public ngoài Internet. Đây có thể là thiết kế hợp lệ. Khi chỉnh DNS, phải làm rõ **view/zone nào đang được sửa**, ai sở hữu và những client thuộc nhóm nào. Không “sửa đồng bộ” hai view nếu một view phục vụ hệ thống nội bộ với policy khác.

## 9. DNSSEC, delegation và sự cố khó nhìn thấy

### 9.1. DNSSEC tạo rủi ro khác với bản ghi A sai

DNSSEC cho phép validating resolver xác minh chuỗi tin cậy dựa trên DNSKEY/DS/RRSIG. Khi chuyển nhà cung cấp authoritative, thay key hoặc thay delegation mà DS không còn khớp, các resolver xác minh DNSSEC có thể trả **SERVFAIL**, trong khi một số resolver khác không xác minh vẫn trả A/AAAA.

### 9.2. Câu hỏi bắt buộc trước khi sửa

- Zone có đang ký DNSSEC? DS ở parent zone/registrar là gì?
- DNSKEY/RRSIG hiện tại có phù hợp, còn hiệu lực và trả đủ qua authoritative không?
- Delegation NS tại parent zone có khớp authoritative mới?
- Các authoritative có phục vụ dữ liệu nhất quán không?
- SERVFAIL xảy ra ở **validating resolvers** nào, từ những vantage points nào?
- Có thay đổi registrar, DNS provider, key rotation hoặc zone signing gần lúc lỗi?
- Cần phối hợp với ai để sửa DS/delegation một cách an toàn?

**Không hướng dẫn tắt kiểm chứng DNSSEC trên client đại trà để chữa cháy.** Điều chỉnh key, DS, signing hoặc delegation là thay đổi có blast radius lớn, cần DNSSEC SME và approver.

### 9.3. Trả lời lớn, UDP/TCP và EDNS

Một số phản hồi DNS lớn (nhiều record, DNSSEC) có thể gặp vấn đề fragmentation/EDNS/path MTU hoặc bị chặn TCP/53. Kết quả có thể giống DNS timeout theo từng mạng. Không mặc định giảm số record sẽ sửa được; kiểm tra kích thước response, transport, resolver và firewall theo chuyên môn.

## 10. DNS trong Kubernetes: CoreDNS, Service và Pod

Trong cluster Kubernetes, Pod thường dùng cấu hình resolver theo `dnsPolicy`, search suffix và hạ tầng DNS như CoreDNS; cách triển khai tùy cluster.

### 10.1. Các loại tên thường gặp

- `service.namespace.svc.cluster.local` là cấu trúc thường thấy **nếu domain cluster là cluster.local**.
- Tên ngắn `service` có thể được mở rộng bằng search path trong namespace hiện tại.
- `service.namespace` có thể được giải theo policy resolver tương ứng.
- Một số StatefulSet/headless Service công bố DNS names theo Pod identity.
- Hostname bên ngoài thường được chuyển qua upstream resolver theo CoreDNS config.

Không coi `cluster.local` là mặc định trong mọi cluster; **cluster domain thực tế có thể khác**.

### 10.2. Lệnh kiểm tra trạng thái chỉ đọc

~~~bash
# Kiểm tra context/namespace và ứng dụng bị ảnh hưởng.
kubectl config current-context
kubectl get pods -n <namespace> -o wide

# Kiểm tra Service và backend discovery.
kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>

# Nếu hệ thống triển khai DNS tại kube-system.
kubectl get deployments,pods -n kube-system -o wide

# Đọc sự kiện ở nơi xuất hiện triệu chứng.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

Không giả định deployment DNS luôn tên `coredns` hoặc namespace cố định nếu cluster khác. Việc xem logs/config của DNS component phải do người có quyền và bảo vệ thông tin truy vấn.

### 10.3. Phân biệt DNS lỗi với Service không có endpoint

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Service FQDN không resolve trong Pod | Pod resolver config, CoreDNS, network policy, cluster domain |
| Service FQDN resolve ClusterIP nhưng request 503 | EndpointSlice, readiness, port, gateway/proxy, app |
| Service không có Pod Ready | Selector/labels/probe/rollout, không nhất thiết là DNS |
| Headless Service trả danh sách IP Pod cũ | Endpoint updates, readiness, client cache, Pod lifecycle |
| Tên ngoài cluster fail nhưng tên internal OK | CoreDNS forwarder, upstream DNS, egress/firewall |
| Chỉ một namespace fail | NetworkPolicy, dnsPolicy, Pod config hoặc RBAC/namespace-specific settings |

**Không sửa toàn bộ CoreDNS forwarder/ConfigMap giữa Sev1** khi chỉ một ứng dụng có hostname sai. Hãy so sánh Pod cùng namespace/zone và các resolver có quyền trước.

### 10.4. `ndots` và search paths

Pod có thể thử nhiều dạng tên trước khi truy vấn tên tuyệt đối tùy `resolv.conf` và runtime. Điều này có thể làm tăng lượng DNS query hoặc tạo kết quả khác mong đợi. Khi nghi vấn, xem cấu hình resolver theo cách được cấp phép và **so sánh tên FQDN tuyệt đối với tên ngắn**. Không tự sửa toàn bộ `ndots` để chữa lỗi một dịch vụ trước khi đánh giá ảnh hưởng discovery.

## 11. Load balancer lớp 4 và lớp 7

### 11.1. L4 và L7 khác nhau ở nơi quyết định

| Kiểu | Dữ liệu thường nhìn | Có thể dùng để route theo | Điều cần xác minh |
| --- | --- | --- | --- |
| **L4 TCP/UDP LB** | Kết nối, 5-tuple, target, port, health ở mức kết nối | IP/port/connection và policy LB | Backend listen, network path, TLS passthrough nếu có |
| **L7 HTTP(S) LB** | Host, path, headers, method, response codes, TLS/SNI | Rule L7, weighted target groups, listener policy | Route/rewrites, auth, proxy timeouts, backend health |
| **Gateway/API proxy** | Auth/rate limit/circuit breaker, version/service routing | API policies, tenants, path/metadata | Nơi phát 401/403/429/5xx và contract |

Không phải mọi cloud LB đều tách L4/L7 theo cùng tên sản phẩm. Cần xem kiến trúc thực và logging để biết TLS được **terminate ở đâu**, có re-encrypt tới backend hay không, và proxy nào phát lỗi.

### 11.2. Các đối tượng cần có trong snapshot

- **Frontend/listener:** IP, protocol, port, TLS certificate, routing rules.
- **Backend/target group:** target IP/port, zone/region, health trạng thái và lý do.
- **Health check:** protocol, path, interval, success codes, timeout, thresholds.
- **Connection handling:** draining, keep-alive, HTTP2/QUIC, session affinity.
- **Capacity:** requests/s, new/active connections, connection errors, latency, saturation.
- **Network:** security group/firewall, subnet/NAT, route, cross-zone.
- **Controller:** ai quản lý LB config, có drift giữa khai báo và thực tế không.

### 11.3. LB báo healthy nhưng người dùng vẫn lỗi

Health check có thể chỉ gọi `/healthz` hoặc kiểm tra TCP. Ứng dụng vẫn có thể:

- Trả 200 cho health nhưng checkout cần database đang lỗi.
- Phục vụ sai version/tenant/region.
- Bị timeout ở một endpoint dài hơn health check.
- Có kết nối TLS backend không phù hợp với traffic thật.
- Nhận request nhưng ghi giao dịch sai hoặc queue bị nghẽn.

Cần **synthetic user journey** và kiểm tra dữ liệu; không dùng healthy target count làm điều kiện recovery duy nhất.

## 12. Target health, readiness và cơ chế loại backend

### 12.1. Phân biệt các khái niệm

- **Pod Ready:** điều kiện Kubernetes của Pod; không phải global LB health.
- **EndpointSlice ready:** điều kiện backend trong Service discovery; có thể khác traffic routing thực tế.
- **LB target healthy:** LB probe thành công theo chính sách cụ thể.
- **Application healthy:** endpoint nghiệp vụ và dependency đang hoạt động đúng.
- **Customer journey healthy:** client ngoài thực hiện giao dịch thành công trong phạm vi kỳ vọng.

Năm khái niệm trên có thể khác nhau mà không có một thành phần nào “báo sai” theo định nghĩa của nó.

### 12.2. Vì sao LB không bỏ target ngay?

- Health threshold cần nhiều lần probe thất bại mới đánh unhealthy.
- Probe path khác với đường request thật.
- Control plane/backend controller có độ trễ đồng bộ.
- Session affinity hoặc kết nối giữ lâu khiến traffic tiếp tục đi target cũ.
- TLS termination/health protocol không phản ánh backend.
- Zone cross-target routing hoặc target registration không chính xác.

**Đừng giảm health check threshold về mức cực thấp để “failover ngay”** khi chưa đánh giá flapping và capacity: target có thể bị luân phiên rút/đưa vào, gây outage lớn hơn.

### 12.3. Draining và kết nối đang mở

Khi thay LB target:

- Có request đang chạy, kết nối keep-alive, WebSocket/gRPC stream hoặc session affinity.
- Thời gian draining/termination grace phải phù hợp workload.
- Với API có thao tác ghi, cần xem retry/idempotency và trạng thái đã commit.
- Một target được rút khỏi **kết nối mới** chưa chắc mọi kết nối hiện hữu đã kết thúc.
- Một thay đổi DNS không buộc client đóng kết nối TCP/HTTP2 cũ.

Cần hiểu behavior cụ thể của load balancer và client; không có “thời gian cutover tức thì” chung.

## 13. Host/path routing, Ingress, Gateway và Service selector

### 13.1. Bốn lỗi config thường gặp

1. **Hostname/Host header:** rule chỉ match `api.example.com` nhưng request đến `www.example.com`.
2. **Path/precedence:** rule `/api`/`/payments`/regex bị ưu tiên sai, chuyển sang service khác.
3. **Port/protocol:** gateway gọi Service `port` hoặc `targetPort` sai, HTTP/backend TLS mismatch.
4. **Selector/labels:** Service chọn không đúng Pods hoặc không có endpoints khi canary rollout.

### 13.2. Lệnh chỉ đọc cho Kubernetes

~~~bash
kubectl config current-context
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

kubectl get services -n <namespace> -o wide
kubectl describe service <service-name> -n <namespace>

kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

kubectl get pods -n <namespace> -o wide --show-labels

# Chỉ dùng khi cluster có Gateway API và quyền tương ứng.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>
~~~

Ở cluster không cài Gateway API, `kubectl get httproutes` có thể báo resource type không tồn tại; đó **không tự chứng minh outage**. Thứ tự route và precedence phụ thuộc API/controller; không suy từ tên object hoặc thứ tự YAML.

### 13.3. Một Service tồn tại nhưng không có endpoint

~~~yaml
# Ví dụ cấu hình học tập, không áp dụng trực tiếp production.
apiVersion: v1
kind: Service
metadata:
  name: payment-api
  namespace: payments
spec:
  selector:
    app: payment-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080

# Pod template mới:
# labels:
#   app: payment-api
#   track: canary
~~~

Nếu không còn Pod `track=stable` đủ điều kiện, Service không chọn Pod `track=canary` theo selector này, dù Pod canary có thể Running. **Không đổi selector để đổ 100% traffic lên canary** chỉ vì muốn có endpoints; cần hiểu rollout strategy và version/data compatibility.

### 13.4. Định tuyến nhầm tenant hoặc môi trường

Một rule L7 sai có thể chuyển traffic production sang staging hoặc sang backend không đúng tenant. Đây không chỉ là vấn đề availability; có thể gây **rò rỉ dữ liệu, xử lý đơn hàng sai hoặc sai data residency**. Cần phân cấp theo rủi ro bảo mật/dữ liệu và kích hoạt Security/Data/authority owner, không chỉ sửa route rồi đóng incident.

## 14. IP route, firewall, NAT, CNI và asymmetry

### 14.1. DNS đúng nhưng kết nối không đến đích

Có thể do:

- Route table VPC/subnet chọn next hop sai hoặc blackhole.
- ACL, security group, firewall, NetworkPolicy hoặc service mesh chặn.
- VPN/peering/private link/border routing lỗi theo đường nguồn–đích.
- NAT gateway hoặc SNAT ephemeral port/conntrack cạn.
- CNI overlay/pod IP routing sai sau node upgrade.
- IP version mismatch: AAAA trả IPv6 nhưng đường IPv6 không đi được.
- Asymmetric routing làm firewall stateful không cho response quay về.
- Path MTU/fragmentation gây lỗi chỉ với request/response lớn.
- Backend target không nghe cổng hoặc service đã chuyển IP.

### 14.2. Phân biệt network và app

| Tín hiệu | Điều kiện gợi ý | Cần thêm |
| --- | --- | --- |
| DNS trả IP đúng nhưng TCP timeout | Network policy/route/target im lặng | Source–destination/port, flow logs, LB listener |
| TCP refused | Không listener hoặc chủ động reject | Backend process/port, firewall behavior |
| TCP thành công, TLS fail | SNI/cert/mTLS/protocol | TLS logs, certificate và Host |
| TCP/TLS thành công, app 500 | Lỗi app/dependency có thể có | Request ID, trace, database |
| Chỉ pod ở một node/zone mất kết nối | CNI/node network/route theo failure domain | Node health, network flows, policy |
| Chỉ public client lỗi, nội bộ khỏe | Edge DNS/LB/WAF/ISP route | Vantage points và ingress logs |

**ICMP ping không thay được phép thử TCP/TLS/HTTP**. Một thiết bị có thể chặn ICMP dù application traffic hoạt động hoặc cho ICMP qua trong khi port ứng dụng bị chặn.

### 14.3. Quan sát có quyền trên Linux

~~~bash
# Chỉ đọc route và socket từ host/VM được cấp phép.
ip route get <destination-ip>
ip -brief address
ss -s

# Quan sát thời gian và giao diện để đối chiếu timeline.
date -Is
ip route
~~~

Không dùng thay đổi route, firewall hoặc cấu hình CNI cấp cluster như phép thử đầu tiên. Những thay đổi này có **blast radius** lớn, cần Network/Platform SME, operator, approval và rollback.

## 15. HTTP 502/503/504: tìm nơi phát status

Các mã 5xx có thể được tạo ở **edge, gateway, proxy hoặc application**. Số 503 trong client log không tự cho biết backend đã trả 503.

| Status | Ví dụ nguồn ở LB/gateway | Ví dụ nguồn ở application | Phép xác minh |
| --- | --- | --- | --- |
| **502 Bad Gateway** | Upstream kết nối reset hoặc response không hợp lệ | App có thể tự dùng 502 theo thiết kế | Gateway access/error logs, upstream status |
| **503 Service Unavailable** | Không healthy target, circuit breaker, rate/capacity | App chủ động báo quá tải/dependency down | LB status và app request ID, target health |
| **504 Gateway Timeout** | Upstream không trả kịp timeout proxy | App có thể trả 504 do gateway nội bộ | Upstream latency, TCP/read timeout, trace |
| **404 Not Found** | Host/path rule không match | Route/handler không tồn tại | Nơi phát response, Host/path |
| **421/handshake error** | Host/TLS/SNI không phù hợp cấu hình | Server rejects authority | SNI/certificate/HTTP host, route config |
| **429 Too Many Requests** | Rate limit WAF/gateway | API contract/tenant limiter | Rate policy, Retry-After, source headers |

Không chỉnh timeout lên rất cao chỉ vì 504; tăng thời gian giữ kết nối có thể làm **cạn connection pool, thread, FD hoặc upstream capacity**. Phải xác minh downstream latency và timeout budget end-to-end.

### 15.1. Correlate request ID

Khi có request ID/trace ID:

1. Tìm request ở edge/CDN/WAF.
2. Tìm entry tương ứng ở LB/ingress.
3. Xác định backend target/version/zone được chọn.
4. Tìm application span/log.
5. Nếu có, đối chiếu DB/queue/downstream.
6. Ghi **điểm cuối cùng có bằng chứng request hiện diện**.

Không thấy request trong app logs có thể do sampling/logging outage; cần xác minh pipeline hoạt động trước khi kết luận request chưa đến app.

## 16. Cookbook DNS, TCP, TLS và HTTP chỉ để quan sát

Các lệnh sau dùng hostname, địa chỉ và endpoint **ví dụ**. Chỉ chạy trên hệ thống được cấp quyền, không tạo giao dịch sản xuất. GET `/healthz` phải được thiết kế an toàn và không thay đổi dữ liệu; nếu không, dùng synthetic được tổ chức duyệt.

### 16.1. Kiểm tra bản ghi và full DNS status

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Hiển thị đường trả lời qua resolver đã được tổ chức cho phép.
dig @192.0.2.53 api.example.com A

# Xem thông tin zone và delegation.
dig example.com NS
dig example.com SOA
~~~

Ghi **rcode/answer/TTL/server** từ kết quả đầy đủ. `NOERROR` với answer rỗng khác `NXDOMAIN`, không được gộp.

### 16.2. Phân biệt DNS với kết nối tới IP cụ thể

~~~bash
# HTTP GET từ một vantage point có quyền.
curl --max-time 6 -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://api.example.com/healthz

# Cố định IP tài liệu để thử đường tới backend,
# vẫn giữ hostname cho Host header và TLS SNI.
curl --max-time 6 --resolve api.example.com:443:198.51.100.10 \
  -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/healthz
~~~

`curl --resolve` **bỏ qua DNS thông thường cho hostname:port chỉ ở phép thử đó**, nên hữu ích khi so sánh DNS route với một IP cụ thể. Nó **không** chứng minh toàn bộ backend khỏe, không tự bypass LB khi IP là LB frontend, và có thể bị ảnh hưởng proxy, IPv6 hoặc chính sách mạng. Không dùng nó để kiểm tra endpoint nội bộ nhạy cảm từ mạng không được phép.

### 16.3. IPv4, IPv6 và TLS

~~~bash
# So sánh kết nối theo địa chỉ, khi đường mạng hỗ trợ.
curl -4 --max-time 6 -I https://api.example.com/healthz
curl -6 --max-time 6 -I https://api.example.com/healthz

# Chỉ xem TLS handshake/certificate của endpoint được phép.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -brief
~~~

`curl -I` gửi HTTP HEAD; **không phải mọi ứng dụng hỗ trợ HEAD giống GET**. Nếu kết quả HEAD khác GET, đừng kết luận DNS hoặc LB lỗi ngay. Lệnh `openssl` có thể kết nối thành công nhưng **application data vẫn lỗi**. Không tắt xác minh TLS để biến test thành “PASS”.

### 16.4. Khi DNS đang lỗi, phép thử IP nói được gì?

Nếu DNS query trả `SERVFAIL` nhưng `curl --resolve` tới IP đúng trả application health tốt, có **bằng chứng mạnh lỗi ở phân giải tên/đường DNS từ vantage point đó**. Tuy nhiên vẫn cần xem:

- IP còn đúng và có giới hạn ở một vùng không?
- Client khác có resolver/cache riêng?
- Bản ghi AAAA/IPv6 có trả giá trị khác không?
- Có split-horizon / private DNS view đang hoạt động không?
- Kết quả health endpoint có đại diện transaction và dữ liệu không?

## 17. Cookbook Kubernetes Service/Ingress và cloud LB

### 17.1. Tài nguyên Kubernetes chỉ đọc

~~~bash
kubectl config current-context

kubectl get services -n <namespace> -o wide
kubectl describe service <service-name> -n <namespace>

kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

kubectl get pods -n <namespace> -o wide --show-labels
kubectl describe pod <pod-name> -n <namespace>

kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# Nếu cluster có Gateway API.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>
~~~

Đây là lệnh **quan sát API**, không thay đổi resource. Vẫn cần RBAC và giới hạn chia sẻ annotations/metadata. `Gateway`/`HTTPRoute` có thể không tồn tại nếu cluster không cài Gateway API.

### 17.2. Điều tra LB/cloud provider

Các cloud API khác nhau; không có một lệnh chung. Nhóm có quyền cần lấy:

- Frontend IP/hostname, listener và certificate.
- Target group, target IP/port và AZ/region.
- Healthy/unhealthy count theo thời gian, lý do thay trạng thái.
- LB-generated status và upstream/application status nếu có.
- Request/error/connectivity metrics, latency, dropped connections.
- Rule precedence/weight, session stickiness, timeout và draining.
- Cloud controller reconciliation events, audit/change ID và quyền.
- Quota, regional capacity và subnet routes ảnh hưởng target.

Một LB đã đủ healthy targets nhưng lỗi xảy ra trên **path nghiệp vụ cụ thể** có thể là L7 routing/config hoặc application; không quy tất cả vào networking.

## 18. Cây quyết định tìm tầng đang hỏng

~~~mermaid
flowchart TD
    A["User-facing SLI lỗi / client báo không truy cập"] --> B{"DNS từ vantage point lỗi trả lời?"}
    B -- "NXDOMAIN/SERVFAIL/timeout" --> C["Resolver, authoritative, NS, DNSSEC, cache và DNS policy"]
    B -- "Có địa chỉ" --> D{"TCP tới địa chỉ/listener thành công?"}
    D -- "Không" --> E["IP route, ACL/firewall, LB listener, NAT, network path"]
    D -- "Có" --> F{"TLS handshake với đúng SNI hợp lệ?"}
    F -- "Không" --> G["Certificate, trust, SNI, TLS termination/mTLS"]
    F -- "Có" --> H{"LB/Gateway route đúng và có healthy backend?"}
    H -- "Không" --> I["Host/path, target group, health, Service selector, endpoints"]
    H -- "Có" --> J{"Request tới app và dependency?"}
    J -- "Không/không rõ" --> K["Proxy logs, CNI, port, policy, request IDs"]
    J -- "Có" --> L["App logs, traces, DB/queue, SLI, retry và dữ liệu"]
    C --> M["Kiểm tra bằng chứng đa vantage point và blast radius"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["IC duyệt mitigation an toàn + operator + rollback"]
    N --> O["Đo lại user SLI, data và capacity"]
~~~

Cây là **heuristic**, không thay thế điều tra song song khi Sev1. Nếu DNS trả A đúng nhưng AAAA sai, client có thể biểu hiện rất khác nhau; nếu TLS đã thành công nhưng L7 route sai, xử lý bằng chứng **Host/path** thay vì sửa IP.

### 18.1. Nhánh dành riêng cho control plane

Nếu DNS/LB/Kubernetes management API không trả lời nhưng user-facing data plane hiện ổn:

- Xác định không thể thêm/sửa route, target, certificate hay backend trong bao lâu.
- Kiểm tra headroom, redundancy và nguy cơ nếu một target/node khác lỗi.
- Hạn chế thay đổi không thiết yếu; giữ cấu hình data plane đang phục vụ.
- Sử dụng telemetry độc lập và provider support.
- Nâng severity theo **rủi ro khả năng phục hồi và cam kết**, không tự công bố user outage chưa được xác minh.

## 19. Quy trình điều tra có cấu trúc trong incident

### 19.1. Giai đoạn A – Chụp ảnh tác động

Ghi:

- Incident ID, thời điểm, timezone, người ACK và IC.
- Service/hostname, endpoint/port, environment, region/AZ và tenant segment.
- SLI và synthetic theo khu vực/ISP/IPv4–IPv6.
- DNS result từng resolver, RCODE, TTL, authoritative và recursive.
- LB frontend, listener, target health, HTTP status source và route rules.
- Ingress/Gateway/Service/EndpointSlice, Pod version/zone và dependency.
- Thay đổi config gần đây, operator/approval và mốc bắt đầu ảnh hưởng.

### 19.2. Giai đoạn B – Giả thuyết phân biệt được

| Giả thuyết | Bằng chứng ủng hộ | Phép thử tiếp | Owner |
| --- | --- | --- | --- |
| DNS CNAME sai | Resolver trả alias không thuộc backend mong đợi | Đối chiếu authoritative, change log, các resolver | DNS |
| DNSSEC lỗi | Validating resolvers SERVFAIL, nonvalidating trả answer | Kiểm tra DS/DNSKEY/delegation theo quyền | DNSSEC SME |
| IPv6 bị sai route | `curl -4` OK, `-6` fail từ cùng segment | AAAA, IPv6 listener/route/target | Network |
| LB không có healthy backend | Target health suy giảm trước gateway 503 | Backend readiness, health check và capacity | LB/Platform |
| L7 host/path route sai | Internal path OK, public path 404/503 | Gateway logs, Host/path, request IDs | Gateway |
| Service selector sai | Ready Pod có nhưng EndpointSlice thiếu | Đối chiếu selector/labels/ports | Platform |
| Mạng AZ B phân đoạn | Packet loss và lỗi tập trung AZ B | Flow logs, network telemetry, cross-zone | Network |
| App/dependency chậm | Request vào app, DB spans dài | DB/server-side metrics, pool, I/O | App/Data |

### 19.3. Giai đoạn C – Chọn phép thử ít rủi ro

Ưu tiên **quan sát, logs, metrics, synthetic đã được duyệt và đối chứng giữa cohort**. Nếu cần thay đổi trạng thái, mỗi thay đổi phải nêu:

1. Giả thuyết và bằng chứng cho hành động.
2. **Blast radius**: hostname, zone, path, target, percentage traffic, tenants.
3. Người có quyền/approver và **một operator chịu trách nhiệm**.
4. Phạm vi canary/gradual change nếu hỗ trợ.
5. Chỉ số trước/sau và **stop condition**.
6. Phương án rollback/fallback và giới hạn cache/connection.
7. Rủi ro dữ liệu, security và compliance.
8. Thời điểm cập nhật IC và stakeholder.

## 20. Chiến lược giảm thiểu: DNS, LB và routing

### 20.1. Ma trận theo failure mode

| Điều đã xác minh | Phương án cân nhắc | Điều kiện an toàn |
| --- | --- | --- |
| A/CNAME trỏ sai | Khôi phục bản ghi đúng theo change runbook | Kiểm tra alias/TTL/DNSSEC/views và đích healthy |
| Một authoritative NS cấu hình sai | Đồng bộ zone/delegation, liên hệ provider | Không gây split authoritative responses; approval DNS |
| DNSSEC DS/keys sai | Recovery theo DNSSEC/registrar runbook | Chuyên gia DNSSEC, bảo vệ validation, theo dõi cache |
| Một resolver nội bộ lỗi | Sửa forwarder, resolver capacity hoặc failover nội bộ | Không gửi query private ra public ngoài chính sách |
| LB target thuộc AZ lỗi | Rút/điều chỉnh weight có kiểm soát | Vùng còn lại đủ capacity, tránh session/data breakage |
| LB listener/certificate sai | Khôi phục listener/cert/SNI theo change log | Cert hợp lệ, chain, expiry, rollback, audit |
| Gateway host/path trỏ sai backend | Sửa rule precedence/route | Tránh production→staging/tenant leak, kiểm tra auth/data |
| Service selector sai | Khôi phục selector/labels theo release contract | Không vô tình đưa canary vào 100% traffic |
| IPv6 route hỏng | Khắc phục IPv6 path hoặc thay công bố AAAA theo policy | Không giả định mọi client fallback IPv4, DNS cache |
| NetworkPolicy/firewall deny | Thay rule phạm vi nhỏ nhất | Review security, nguồn–đích–port, test lại |
| Provider region/AZ suy giảm | Chuyển traffic hoặc kích hoạt DR policy | Headroom, replication, RPO/RTO, thẩm quyền |
| LB/controller management lỗi | Giữ data plane đang khỏe, dùng fallback đã chuẩn bị | Không thực hiện thay đổi thiếu quan sát |
| Backend app/dependency lỗi | App/Data runbook, retry control, scale/rollback nếu hợp lệ | Không chỉ sửa DNS/LB khi backend hỏng |

### 20.2. Thứ tự ưu tiên thực tế

- **Bảo vệ dữ liệu/tenant/secret** trước tiên nếu route sai gây nguy cơ lộ hoặc ghi dữ liệu nhầm.
- Giảm lỗi người dùng bằng **đường đã được kiểm chứng** và không tăng quá tải nơi còn khỏe.
- Không tắt toàn bộ rate limit, TLS validation, DNSSEC, WAF hoặc firewall vì muốn request “đi được”.
- Tránh đồng thời đổi DNS, LB rule và Service selector nếu không bắt buộc: sẽ khó xác định nguyên nhân cải thiện/xấu đi.
- Nếu DNS cache giữ record cũ, có thể cần giữ đích cũ phục vụ hoặc phương án network-side fallback theo policy.
- Nếu target đang phục vụ ghi dữ liệu, cần hiểu session/retry/idempotency và draining trước khi rút.

### 20.3. Failover bằng DNS và failover bằng LB khác nhau

**DNS failover:** đổi answer/weight/record theo health/traffic policy; chịu ảnh hưởng recursive cache, TTL, client behavior và active connections. Một số client có thể tiếp tục tới đích cũ.

**LB target failover:** frontend có thể giữ hostname/IP, thay target hoặc weight phía sau; vẫn chịu ảnh hưởng health check, propagation control→data plane, active connections và capacity.

Không nói một cách tuyệt đối cách nào “tức thì” hoặc “an toàn hơn”. Phụ thuộc kiến trúc, failure domain, TTL, LB provider, giao thức và dữ liệu.

## 21. Capacity và nguy cơ cascade khi chuyển traffic

Giả sử Payment API có ba AZ A/B/C, mỗi AZ chịu tải ổn định **400 request/giây** với latency chấp nhận. Traffic hiện tại **1.000 request/giây**.

~~~text
Capacity lý tưởng trước outage = 3 × 400 = 1.200 req/s
Current traffic                = 1.000 req/s

Nếu AZ B mất:
Capacity còn (A + C)            = 2 × 400 = 800 req/s
Capacity thiếu                 = 1.000 - 800 = 200 req/s
Mức thiếu theo lưu lượng        = 200 / 1.000 = 20%
~~~

**Không chuyển toàn bộ 1.000 req/s sang A+C một cách mù quáng** nếu chỉ chịu ổn định được 800 req/s. Cần mở rộng capacity có kiểm soát, giảm tải không cốt lõi, backpressure, retry budget hoặc degraded mode theo policy.

### 21.1. Tác động thứ cấp

- Retry khi gateway timeout tăng tải lên backend và DB.
- LB đổi target khiến cache cold start, session affinity thay đổi.
- DNS cutover làm nhiều client reconnect đồng thời.
- Connection pool, NAT/SNAT port, TLS handshakes hoặc DB connections bị bão hòa.
- Autoscaler chậm vì thiếu quota, IP, image pull hoặc cloud API đang lỗi.
- Zone lành thiếu replica theo topology hoặc volume locality.
- Queue job retry có thể phát sinh giao dịch trùng nếu thao tác không idempotent.

### 21.2. Guardrail cho traffic shift

- **Error rate/latency SLI** theo từng cohort và toàn dịch vụ.
- **Healthy target count**, capacity headroom của vùng còn lại.
- **Connection/saturation/retry rate** và DB downstream.
- **Transaction correctness**, queue/backlog và data reconciliation.
- **TLS errors** hoặc client IPv6/ISP riêng sau thay đổi.
- **Rollback condition**, mốc dừng và operator.
- **Critical alerting** còn hoạt động, không bị silence do incident.

## 22. Case study tích hợp: DNS đổi đúng, nhưng checkout vẫn lỗi

**Tình huống giả định:** Checkout API dùng `checkout.example.com` trỏ CNAME tới frontend của LB production. Nền tảng triển khai đa AZ và có DNS provider riêng. Đội vừa thay đổi LB backend target group, đồng thời chuẩn bị chuyển DNS có kiểm soát sang frontend mới. Trong giờ cao điểm, nhiều khách hàng báo checkout 503/timeout.

### 22.1. Timeline minh họa

| Thời điểm ICT | Quan sát | Quyết định/giả thuyết |
| --- | --- | --- |
| **09:00** | Change DNS/LB đã được phê duyệt, synthetic baseline khỏe | Ghi bản ghi, TTL, LB targets, SLI trước |
| **09:04** | CNAME authoritative đổi sang frontend mới | Không suy rằng mọi resolver đã đổi |
| **09:07** | Một số resolver trả CNAME cũ, một số trả mới | Phân đoạn cache/resolver, ghi TTL/RCODE |
| **09:10** | Checkout success giảm ở một số ISP, HTTP 503 tăng | Primary ACK, service owner đo customer impact |
| **09:12** | Client đến frontend mới có TCP/TLS thành công | DNS/TLS tới frontend không phải lỗi duy nhất |
| **09:14** | LB mới báo ít healthy targets ở AZ B | Điều tra health check, target registration, zone |
| **09:17** | Gateway rule mới route `/checkout` sang backend `canary` chưa Ready | Nghi vấn host/path/target group configuration |
| **09:20** | IC mở incident, chia DNS/LB/Platform/App/Data | Ngăn nhiều đội tự đổi cấu hình song song |
| **09:24** | Đội xác minh backend stable cũ vẫn đủ headroom có giới hạn | Cân nhắc rollback route/weight có canary và giám sát |
| **09:30** | Traffic một phần được chuyển lại backend stable theo phương án duyệt | Theo dõi cache và cả frontend cũ/mới |
| **09:37** | 503 giảm nhưng queue retry tăng | Ghi mitigated, Data owner đối soát |
| **10:05** | Synthetic đa ISP/IPv4–IPv6 tốt hơn, DNS vẫn còn một phần cached answer cũ | Chưa decommission frontend cũ |
| **10:30** | Transaction, backlog và capacity đạt tiêu chí giả định | IC cân nhắc recovered theo policy |
| **Ca kế tiếp** | Kế hoạch failback/cleanup LB rules, DNS TTL và verification | Handover có ACK, owner và mốc |

Tình huống và thời điểm là **hư cấu để đào tạo**, không mô tả SLA hay một sự cố thực.

### 22.2. Vì sao “dig thấy IP mới” chưa đủ?

Một máy quản trị hỏi một resolver chỉ chứng minh **resolver đó đang trả answer trong thời điểm đo**. Một số khách hàng vẫn dùng CNAME cũ do TTL, DNS cache, split view hoặc kết nối đang mở. Cần quan sát:

- Vantage points từ nhiều resolver/client segment.
- LB traffic tới cả frontend cũ và mới.
- CNAME/A/AAAA theo từng view.
- Gateway routes và target health trên frontend mới.
- User-facing SLI, không chỉ `dig` output.

### 22.3. Vì sao “LB mới healthy một vài target” chưa đủ?

Nếu route `/checkout` chọn nhầm canary và một vài Pod canary Ready nhưng chưa đủ capacity, LB có thể có target healthy mà API vẫn trả 503. Cần so sánh Host/path rule, Service selector, EndpointSlice, version và SLI theo route.

### 22.4. Nếu buộc phải rollback?

**Rollback DNS** cũng chịu TTL/cache và không tự cắt kết nối tới frontend mới. Có thể an toàn hơn nếu **khôi phục route/target group tại frontend mới** để cả client cũ và mới cùng được phục vụ, nhưng chỉ khi mạng, capacity, quyền và architecture cho phép. IC và owner phải chọn phương án có blast radius thấp nhất, có dữ liệu trước/sau và rollback.

### 22.5. Rủi ro dữ liệu sau mitigation

Checkout request timeout có thể đã được commit. Khi client retry qua frontend mới/stable, hệ thống phải xử lý **idempotency key, session consistency, transaction status và queue backlog**. Không tuyên bố “khôi phục 100%” vì HTTP 503 giảm trong vài phút nếu dữ liệu chưa xác minh.

## 23. Case study bổ sung theo failure mode

### 23.1. DNSSEC SERVFAIL chỉ ở một nhóm resolver

**Dữ liệu:** Sau chuyển authoritative DNS, validating resolvers trả SERVFAIL; nonvalidating resolver vẫn có A. Kết quả khác biệt sau thay NS/DS.

**Phân biệt:** Kiểm tra delegation ở parent, DS/DNSKEY/RRSIG và zone signing theo quyền. Không chỉ sửa A record hoặc restart ứng dụng.

**Giảm thiểu:** DNSSEC/registrar SME thực hiện quy trình sửa key/DS/delegation có phê duyệt, theo dõi cả authoritative và recursive caching. Không hướng dẫn người dùng tắt DNSSEC validation đại trà.

### 23.2. AAAA sai, IPv4 vẫn tốt

**Dữ liệu:** Client IPv4 thành công; client dùng IPv6 timeout ở cùng hostname. DNS trả A đúng nhưng AAAA trỏ địa chỉ không có listener/route phù hợp.

**Phân biệt:** `dig A` và `AAAA`, `curl -4`/`-6` từ các vantage points, IPv6 LB listener/cert/routing.

**Giảm thiểu:** Khôi phục IPv6 path hoặc xử lý AAAA theo change policy, xét cache và client behavior; không giả định tự động fallback sẽ cứu tất cả user.

### 23.3. Gateway trả 404 sau cập nhật path rule

**Dữ liệu:** Backend trực tiếp trả 200 cho endpoint kiểm tra, gateway trả 404 cho hostname mới; chỉ `/v2/payments` lỗi.

**Phân biệt:** Request ID và gateway logs cho thấy route precedence hoặc rewrite sai. DNS/TCP/TLS tới gateway đều thành công.

**Giảm thiểu:** Sửa host/path rule theo quyền và canary, không thay toàn bộ DNS hay restart cluster.

### 23.4. LB healthy target nhưng sai tenant

**Dữ liệu:** Gateway rule theo header/host gửi production request tới backend tenant khác, phản hồi HTTP 200 nhưng dữ liệu sai.

**Phân biệt:** Trace, route match, tenant identity và data-level authorization.

**Giảm thiểu:** Ưu tiên cô lập đường sai, gọi Security/Data owner, bảo vệ bằng chứng và xem nghĩa vụ thông báo. **HTTP 200 không đồng nghĩa sự cố đã khôi phục.**

### 23.5. DNS và LB đều khỏe nhưng network route bất đối xứng

**Dữ liệu:** DNS trả IP đúng, LB listener hoạt động, một subnet có TCP timeout; flow logs cho thấy request đi được nhưng response không về đúng đường/thiết bị stateful.

**Phân biệt:** Route tables, NAT, firewall state, source/destination và vantage points. Không kết luận application lỗi khi request chưa vào app.

**Giảm thiểu:** Network SME xem lại route/peering/firewall có phạm vi nhỏ, quan sát TCP flows và rollback; không mở firewall toàn bộ.

## 24. Truyền thông khi nguyên nhân chưa rõ

### 24.1. Mẫu cập nhật stakeholder

> **[INC-EXAMPLE-510 | Checkout API | 09:22 ICT]** Chúng tôi đang xử lý tỷ lệ giao dịch checkout thất bại tăng ở một số nhóm khách hàng. Đã xác minh đường DNS và gateway trả kết quả khác nhau theo một số điểm truy cập; đồng thời một nhóm LB backend không đủ healthy capacity. Đội đang xác minh mối liên hệ giữa thay đổi DNS/LB và route ứng dụng, chưa kết luận nguyên nhân cuối cùng. IC đã giao DNS, Network/Platform và Application triển khai phép kiểm tra, Data team theo dõi các giao dịch timeout và retry. Cập nhật tiếp theo theo mốc đã công bố.

### 24.2. Mẫu báo provider

> **[Platform/DNS/LB support]** Incident INC-EXAMPLE-510: một phần recursive resolvers trả DNS answer khác nhau, trong khi LB frontend mới ghi nhận lỗi backend cho path `/checkout`. Đã đính kèm mốc thời gian với UTC offset, RCODE/TTL, request IDs và target health qua kênh bảo mật. Đề nghị hỗ trợ xác minh scope DNS propagation/provider, trạng thái listener/targets và các thay đổi control plane. Chúng tôi đang giữ phương án giảm thiểu an toàn trong hệ thống của mình.

Không đưa secret, token, dữ liệu khách hàng hay thông tin nội bộ nhạy cảm vào support ticket không được phép.

### 24.3. Nói rõ mức chắc chắn

- **Đã quan sát:** “DNS resolver X trả A trong lúc Y trả AAAA khác”.
- **Có bằng chứng mạnh:** “Lỗi chỉ trên đường IPv6 từ những điểm đo này”.
- **Đang kiểm tra:** “Có thể do listener IPv6 hoặc route theo AZ”.
- **Chưa xác minh:** “DNS change có phải nguyên nhân duy nhất không”.
- **Đã loại trừ trong phạm vi:** “TLS handshake thành công với IP kiểm thử từ location A”.

Không hứa ETA khôi phục khi thiếu bằng chứng; công bố **thời điểm cập nhật tiếp theo** và rủi ro khách hàng bằng ngôn ngữ dễ hiểu.

## 25. Runbook Markdown có thể sao chép và điều chỉnh

~~~markdown
# DNS / LB / Routing incident runbook — <service/environment>

## 1. Tiếp nhận và impact
- Alert/Incident ID, severity, timestamp/offset:
- Service, hostname, protocol, port, endpoint:
- User journey, success rate, latency, client segments:
- IC, technical lead, primary/backup, communication channel:
- Rủi ro dữ liệu, giao dịch timeout, retry/backlog:

## 2. DNS snapshot
- Public/private zone, registrar/authoritative provider:
- Record types: A/AAAA/CNAME/NS/DS, answer và TTL:
- RCODE (NOERROR/NXDOMAIN/SERVFAIL/REFUSED/timeout):
- Recursive resolver + location/vantage point:
- DNSSEC/negative cache/split-horizon nếu liên quan:
- Recent changes, người phê duyệt, rollback plan:

## 3. Network và TLS
- Destination IP, source network/AZ/client type:
- TCP connect/refused/timeout và route/firewall:
- TLS SNI/certificate/termination/expiry:
- IPv4 vs IPv6, NAT/conntrack/IP path:
- Quan sát độc lập và hạn chế dữ liệu:

## 4. Load balancer
- Frontend/listener/target group, region/AZ:
- Health check rules và healthy/unhealthy targets:
- LB-generated status, upstream status và request IDs:
- Target port, draining, stickiness, current connections:
- Capacity vùng còn lại, traffic weights, quota:

## 5. Gateway/Ingress/Service
- Host/path/priority/rewrites, API version:
- Ingress/Gateway controller reconciliation:
- Service selector, Pod labels, ports/targetPort:
- EndpointSlice addresses/conditions/zone:
- App logs, distributed traces, downstream data:

## 6. Giả thuyết và quyết định
| H | Giả thuyết | Bằng chứng | Phép phân biệt | Owner | Kết quả |
| - | - | - | - | - | - |
| H1 | ... | ... | ... | ... | ... |

- Phương án được chọn, expected result:
- Authority/approver và một operator cho từng change:
- Blast radius, canary, stop condition, rollback:
- Session/TTL/cache và data correctness guardrail:

## 7. Kiểm chứng phục hồi
- User SLI, synthetic đa resolver/ISP/IPv4–IPv6:
- DNS RCODE/answer/TTL, traffic tới old/new targets:
- LB/gateway route, target health và backend capacity:
- TLS, app/business transaction, database/queue/backlog:
- Quan sát đủ lâu theo policy, owner recovery:
- Open work/failback, mốc cập nhật và handover ACK:

## 8. Sau sự cố
- Timeline, dữ kiện chắc chắn/giả thuyết sai:
- Root/contributing factors, no-blame postmortem:
- Record/config review, IaC tests, canary và drills:
- Owner, deadline, evidence retest:
~~~

Mẫu dùng placeholder cho công cụ và địa chỉ; không chứa bí mật. Team phải gắn URL dashboard/runbook thực trong kho được phép và điều chỉnh theo nhà cung cấp.

## 26. Pseudo-policy cho guardrail và diễn tập

~~~yaml
# PSEUDO-POLICY — chỉ phục vụ học tập, không triển khai trực tiếp.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
chapter: su_co_nen_tang
support: "24x7"

detection:
  user_journey_sli: true
  dns_by_multiple_resolvers_and_locations: true
  monitor_a_and_aaaa: true
  monitor_rcode_and_authoritative_health: true
  lb_target_health_by_zone: true
  track_gateway_generated_vs_upstream_status: true
  track_ingress_service_endpointslice: true
  independent_synthetic_when_management_api_fails: true

triage:
  record_timestamp_with_offset: true
  identify_host_path_protocol_and_port: true
  preserve_request_and_change_ids: true
  separate_recursive_from_authoritative: true
  separate_control_plane_from_data_plane: true
  document_hypotheses_and_disproving_evidence: true

incident_command:
  activate_by_customer_impact: true
  qualified_primary_and_backup: true
  functional_specialists: [dns, network, lb, platform, application, data]
  authority_for_cross_region_or_data_risk: true
  keep_new_critical_alert_coverage: true

safety:
  read_only_first: true
  protect_dnssec_tls_waf_and_network_policy: true
  validate_capacity_before_traffic_shift: true
  respect_ttl_cache_and_active_sessions: true
  protect_idempotency_and_transaction_correctness: true
  require_approval_operator_guardrail_and_rollback: true

recovery:
  verify_business_transactions: true
  verify_multiple_client_segments_and_ip_families: true
  verify_data_queue_and_capacity: true
  preserve_old_target_until_safe_decommission: true
  separate_failback_from_mitigation: true
  postmortem_and_drill_retest: true
~~~

## 27. Ma trận diễn tập DNS, LB và định tuyến sai

Các bài thử phải diễn ra trong **tabletop, sandbox, staging hoặc môi trường production có phê duyệt rõ ràng**, giới hạn blast radius và phương án dừng. Tránh gây DNS outage thật để thử sự sẵn sàng, đặc biệt với public domains.

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **DL01** | CNAME trỏ frontend cũ | So sánh authoritative, recursive TTL và traffic old/new |
| **DL02** | NXDOMAIN do record chưa tạo | Nhận ra negative caching và điều kiện cập nhật |
| **DL03** | NOERROR nhưng không có A/AAAA | Không nhầm NODATA với NXDOMAIN |
| **DL04** | SERVFAIL ở validating resolver sau đổi NS | Kiểm tra DNSSEC chain/DS và escalation |
| **DL05** | Một NS authoritative trả answer khác | Phát hiện inconsistency, không kết luận từ một resolver |
| **DL06** | Internal DNS trả private IP, public trả public IP | Phân biệt split-horizon đúng/sai theo design |
| **DL07** | IPv4 khỏe, IPv6/AAAA sai | Tách record type và path qua `curl -4/-6` |
| **DL08** | Cache TTL còn sau rollback | Không hứa propagation tức thì; giữ old target |
| **DL09** | Một client giữ kết nối HTTP2 sau DNS change | Phân biệt DNS cache và active connection |
| **DL10** | Resolver nội bộ bị quá tải | Có fallback/scope policy, không lộ private query |
| **DL11** | DNS UDP thành công nhưng TCP/53 bị chặn | Nhận diện vấn đề DNS response/transport có điều kiện |
| **DL12** | DNS name resolve nhưng TCP timeout | Điều tra listener/route/firewall thay vì sửa record |
| **DL13** | TCP thành công, TLS cert mismatch | Kiểm tra SNI/SAN/chain/termination |
| **DL14** | TLS passthrough tới backend sai | Nhận diện SNI/backend certificate và LB mode |
| **DL15** | LB target không healthy sau deploy | So health probe, readiness, port và zone |
| **DL16** | LB healthy nhưng checkout transaction lỗi | Synthetic/data check chặn kết luận recovered |
| **DL17** | LB 503 do target group rỗng | Xác định gateway-generated 503, không quy bug app |
| **DL18** | App chủ động trả 503 | Request ID chứng minh đã vào handler |
| **DL19** | LB 504 vì backend DB chậm | Trace/DB metrics, không tăng timeout mù |
| **DL20** | LB/ingress path rewrite sai | Xác định host/path/precedence bằng log |
| **DL21** | Service selector lệch Pod labels | EndpointSlice chứng minh thiếu backend đúng |
| **DL22** | Service targetPort sai | So port/protocol và Pod listen |
| **DL23** | Gateway API chưa cài | Không nhầm `resource not found` với outage |
| **DL24** | NetworkPolicy chỉ deny một namespace | Đọc source/destination/port, sửa scope nhỏ |
| **DL25** | Route bất đối xứng qua stateful firewall | Network SME phân biệt traffic đi/về |
| **DL26** | NAT/SNAT cạn ephemeral ports | Phát hiện connection exhaustion thay vì DNS failure |
| **DL27** | AZ B LB targets lỗi nhưng AZ A/C đủ capacity | Traffic shift có canary, SLI guardrail |
| **DL28** | AZ còn lại thiếu 20% capacity | Không chuyển mù toàn bộ traffic, có backpressure |
| **DL29** | Health probe quá nông | End-to-end health/SLI và data correctness bộc lộ lỗi |
| **DL30** | Target draining với gRPC/WebSocket dài | Không cắt session/ghi dữ liệu tùy tiện |
| **DL31** | DNS failover trỏ region chưa đủ data replication | RPO/RTO và authority escalation ngăn failover sai |
| **DL32** | Public LB route vào staging/tenant khác | Bảo mật và dữ liệu được xử lý như critical impact |
| **DL33** | DNS provider management API lỗi, data plane khỏe | Bảo toàn cấu hình và giám sát độc lập |
| **DL34** | SLI một ISP lỗi, synthetic nội bộ khỏe | Phân đoạn vantage point và resolver |
| **DL35** | Alert paging phụ thuộc DNS đang lỗi | Dùng kênh emergency độc lập và no-ACK |
| **DL36** | Hai incident xảy ra cùng lúc khi IC bận | Backup nhận alert critical mới, phân vai rõ |
| **DL37** | DNS và LB change xảy ra đồng thời | Có timeline và evidence phân biệt, tránh thay tiếp vô tổ chức |
| **DL38** | HTTP success trở lại nhưng queue chưa đối soát | Ghi mitigated, chưa recovered thiếu data owner |
| **DL39** | DNS revert nhưng client còn dùng IP cũ | Đánh giá TTL/cache/old target, không kết luận sai |
| **DL40** | Handover xuyên ca khi DNS chưa ổn định | Có read-back, owner cho old/new targets và mốc review |
| **DL41** | WAF/gateway tạo 429 khác LB 503 | Xác định nơi phát status, không tắt bảo vệ mù |
| **DL42** | Cert renewal sai chain giữa giờ cao điểm | TLS test và rollback cert theo quyền |
| **DL43** | Health check rule thay đổi gây flapping | Tìm threshold và false positives trước tuning |
| **DL44** | Region mới bị mất quota/IP trong failover | Capacity/quota check chặn chuyển tải thiếu |
| **DL45** | Synthetic kiểm thử bằng HEAD bị lỗi, GET khỏe | Phân biệt method semantics và test design |

### 27.1. Bằng chứng bắt buộc khi đánh giá diễn tập

- Kịch bản, service, môi trường, **quyền và phạm vi**.
- DNS RCODE/answer/TTL, loại record, authoritative/recursive, resolver và vantage.
- TCP/TLS/HTTP results, Host/path, request ID, IPv4/IPv6.
- LB listener, target health, rule/weight, zone, current connections.
- Service/EndpointSlice/Pod nếu liên quan, user SLI và transaction correctness.
- Người ACK, IC, technical lead, các SME và decision log.
- Thao tác thay đổi được phép, operator/approver, guardrail/rollback.
- PASS/FAIL/BLOCKED với nguyên nhân, người sửa và ngày thử lại.

### 27.2. Nguyên tắc an toàn bài thử

Không phát trang khẩn cấp tới người không biết mình tham gia drill; không dùng tài khoản/secret thật trong script; không đổi public NS/DS/route để thử khi chưa có kế hoạch có phê duyệt. Nếu incident thật xuất hiện, **dừng bài thử và ưu tiên phản ứng thật**.

## 28. Chỉ số đánh giá năng lực ứng phó

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **DNS resolution success/RCODE share** | Phát hiện NXDOMAIN, SERVFAIL, timeout theo resolver/location | Chỉ đo một resolver dễ che lỗi phân đoạn |
| **DNS answer divergence** | So bản ghi theo authoritative, recursive và view | Split-horizon có thể là chủ ý |
| **Time to detect user impact** | Đo phát hiện theo end-to-end SLI | Monitoring có thể cùng failure domain |
| **Qualified ACK/engagement time** | Biết đã có responder đủ khả năng điều tra | Delivered khác ACK |
| **Time to isolate broken hop** | Biết khi nào có bằng chứng phân biệt DNS/TCP/TLS/LB/app | Không đòi root cause tuyệt đối ngay |
| **LB healthy target capacity** | Đánh giá năng lực nhận traffic theo zone | Health check không thay business SLI |
| **Gateway-generated error share** | Phân biệt lỗi proxy và backend | Phải xem logs/headers theo cách triển khai |
| **TLS handshake/cert validity failures** | Phát hiện lỗi trust/SNI/expiry | Chỉ một vantage không đại diện mọi client |
| **Traffic distribution drift** | Phát hiện route sai region/AZ/tenant | Route có chủ ý cần baseline |
| **Post-change error/latency** | Đo guardrail canary và rollback | Có thể bị cache/connection làm chậm |
| **Time to mitigation** | Khi customer impact giảm theo tiêu chí | Không bằng thời điểm record mới được lưu |
| **Time to verified recovery** | Khi DNS/LB/app/data/backlog đạt ngưỡng | Có thể sau mitigation |
| **Open-work closure with retest** | Kiểm tra rủi ro còn mở đã được sửa | Đóng ticket chưa chứng minh retest thành công |
| **Critical routing drill coverage** | Đảm bảo các failure mode có bài diễn tập | Nhiều bài test không tự bảo đảm chất lượng |

### 28.1. Đừng tối ưu chỉ số sai

- Rút health check interval rất ngắn có thể làm target flapping.
- Tăng TTL quá cao giảm truy vấn DNS nhưng làm failover chậm theo cache.
- Giảm TTL cực thấp làm tăng query load và vẫn không buộc client cũ hết cache ngay.
- Chuyển 100% traffic sang vùng còn lại có thể làm error rate tăng do quá tải.
- Sửa gateway để luôn trả 200 không khiến giao dịch hoặc dữ liệu đúng.
- Đóng incident ngay sau khi DNS record đổi không đo được trạng thái client còn cached.

## 29. Postmortem không đổ lỗi và cải tiến phòng ngừa

### 29.1. Những câu hỏi cần trả lời

1. Khách hàng nào chịu ảnh hưởng, ở đâu và theo loại kết nối nào?
2. Lỗi bắt đầu ở DNS, TLS, LB target, L7 rule, Service discovery hay backend? Bằng chứng?
3. Có bao nhiêu nhóm client dùng A cũ/AAAA sai/negative cache hoặc connection cũ?
4. Vì sao change review không phát hiện CNAME/record/view/DS/NS/rule sai?
5. Health checks có phản ánh được **hành trình nghiệp vụ** không?
6. Có thiếu capacity vùng lành hoặc thiếu kiểm thử N-1 load?
7. Có thay đổi đồng thời ở DNS và LB khiến chẩn đoán khó không?
8. Tracing/logging có đủ **request ID qua edge→LB→backend** không?
9. Quy trình rollback có tính TTL, cache, draining và idempotency không?
10. Có khoảng no-ACK, sai service owner hoặc thiếu người có quyền sửa DNS?
11. Có giao dịch timeout cần đối soát hoặc client bị route nhầm tenant không?
12. Hành động nào có owner, deadline và **bài test tái kiểm**?

### 29.2. Bảng action items

| Phát hiện | Cải tiến | Bằng chứng đạt |
| --- | --- | --- |
| Authoritative và registrar delegation không khớp | IaC/CI check NS/DS/zone provider contract | Drill DNS delegation/DNSSEC |
| CNAME được đổi trước khi LB đủ capacity | Change gate xác minh frontend/TLS/targets/SLI | Test canary trước DNS cutover |
| Only IPv4 synthetic | Thêm synthetic IPv4+IPv6 đa vùng/ISP | Drill AAAA sai |
| Host/path route sai | Lint Gateway/Ingress rule precedence, contract tests | Test endpoint và tenant isolation |
| Health probe chỉ kiểm tra TCP | Thêm journey synthetic và backend dependency signals | Simulate DB unavailable |
| DNS rollback thiếu kế hoạch cache | Dual-serving/old-target retention, TTL preplan | Drill client cache TTL dài |
| Không đối soát retry | Idempotency/reconciliation runbook | Test timeout đã commit |
| Không có người sửa registrar ngoài giờ | Qualified on-call/backup, break-glass đúng quyền | Drill DNS provider access unavailable |
| Incident kéo dài gây mất coverage alert khác | Điều phối responder relief và fallback | Drill hai Sev1 cùng lúc |
| Thiếu request IDs giữa LB và app | Chuẩn hóa trace correlation và phân quyền logs | Drill LB-generated 503 vs app 503 |

**Postmortem không tìm người để trách** vì đã đổi DNS hoặc chọn sai thao tác lúc áp lực. Nó phân tích các điều kiện như **review gate thiếu, thiếu staging, quyền, quan sát, canary, DR/capacity model và quy trình chuyển ca**, rồi làm cho lựa chọn an toàn trở nên dễ thực hiện.

## 30. Bài tập tình huống: cùng lỗi 503 nhưng ba tầng khác nhau

### 30.1. Dữ liệu

Hệ thống Payment API production có hostname `pay.example.com`, hai frontend LB ở AZ A/B và ứng dụng chạy Kubernetes. Khách hàng báo lỗi từ **10:20 ICT**. Dữ liệu được giả lập:

- Authoritative DNS trả CNAME frontend LB mới; recursive resolver R1 vẫn có answer cũ với TTL còn, R2 trả answer mới.
- `dig A` thành công nhưng một số `dig AAAA` ở client segment cho IPv6 route không phục vụ.
- `curl -4` tới hostname từ vantage point M thành công; `-6` timeout.
- Frontend LB mới có healthy targets ít hơn dự kiến.
- Gateway log cho thấy `/payments` route tới Service `payment-canary`.
- Pod canary `Running` nhưng chưa Ready ở AZ B.
- Service stable còn backend khỏe với headroom giới hạn.
- Một phần client checkout timeout rồi retry; transaction có thể đã commit.
- DNS control plane hoạt động, nhưng client cũ vẫn kết nối frontend cũ qua keep-alive.

### 30.2. Câu hỏi

1. Nên xác định severity từ thông tin gì thay vì nhìn số bản ghi DNS sai?
2. Vì sao R1 và R2 có CNAME khác nhau chưa chứng minh authoritative DNS hỏng?
3. `dig A` thành công có loại trừ hoàn toàn lỗi DNS không? Tại sao?
4. `curl -4` khỏe và `-6` timeout gợi ý vấn đề nào?
5. TCP/TLS vào LB mới tốt có chứng minh đường checkout khỏe không?
6. Làm sao xác minh 503 do gateway hay application phát?
7. Vì sao Pod `Running` nhưng không Ready có thể làm LB thiếu backend?
8. Service `payment-canary` có thể bị chọn sai bởi những loại rule nào?
9. Có nên đổi ngay toàn bộ DNS về frontend cũ không? Cần cân nhắc gì?
10. Nếu stable backend chỉ chịu 70% traffic khi peak, có nên chuyển 100% sang stable?
11. Có thể dùng phép thử nào tách DNS routing khỏi IP/backend cụ thể?
12. Vì sao giảm TTL trong lúc incident không làm mọi client đổi ngay?
13. Khi nào cần Security/Data owner tham gia ngoài DNS/LB/Platform?
14. Điều kiện nào chứng minh **mitigated**, điều kiện nào cần thêm để **recovered**?
15. Nêu năm bài drill nên thêm vào quy trình change.
16. Viết bản bàn giao nếu incident còn kéo dài khi primary đổi ca.

### 30.3. Gợi ý lời giải

**1.** User-facing success rate, latency, khu vực/ISP/IPv4–IPv6, tỷ lệ giao dịch thất bại và nguy cơ data correctness, áp theo severity policy.

**2.** Recursive cache có TTL, stale responses hoặc policy khác; cần đối chiếu authoritative answer, RCODE, TTL, view và change timeline của từng resolver.

**3.** Không. A chỉ nói về IPv4 answer của resolver/vantage point đó; AAAA, CNAME chain, DNSSEC, cache, split-horizon và những resolver khác có thể vẫn lỗi.

**4.** Có thể AAAA trỏ frontend IPv6 không khỏe, IPv6 listener/route/firewall không phù hợp hoặc vướng path network từ vantage point đó. Cần xác minh record, listener và network, không kết luận nguyên nhân duy nhất.

**5.** Không. Còn health target, host/path rule, Service/Pod readiness, ứng dụng, database/queue và dữ liệu.

**6.** Correlate request ID, gateway-generated vs upstream HTTP status, LB access/error logs và app traces theo cùng request.

**7.** Kubernetes readiness thường quyết định Pod có đủ điều kiện trở thành backend cho Service; cần so labels, Service selector, EndpointSlice conditions và LB target registration.

**8.** Host, path prefix/exact, method/header, route precedence, rewrite, weights, canary policy hoặc Gateway/Ingress rule khác. Cần đọc controller-specific precedence thay vì đoán.

**9.** Không đổi mù. DNS revert chịu cache/active connections; cần đảm bảo frontend cũ còn capacity/TLS/dữ liệu, và cân nhắc sửa route ở frontend mới để phục vụ cả client cũ/mới theo phương án ít rủi ro.

**10.** Không, vì sẽ làm stable quá tải. Cân nhắc capacity, backpressure, giảm tải không cốt lõi hoặc canary target khác được duyệt.

**11.** `curl --resolve` với hostname/SNI giữ nguyên và IP đích xác định trong phạm vi có quyền. Kết quả chỉ áp vào IP và vantage point được thử.

**12.** Cache cũ đã lưu theo TTL trước thay đổi; thêm OS/runtime caches và TCP/HTTP2 connections có thể giữ đường cũ.

**13.** Nếu route production tới staging/tenant khác, dữ liệu có nguy cơ lộ/sai; hoặc thanh toán timeout rồi retry có nguy cơ trùng/mất giao dịch.

**14.** Mitigated: user SLI giảm lỗi theo tiêu chí đã định. Recovered: SLI ổn đủ thời gian, DNS đa resolver/client, IPv4/IPv6, LB/route/targets và data correctness/backlog đạt ngưỡng, rủi ro còn mở có owner.

**15.** Chọn DL02, DL04, DL07, DL17, DL20, DL28, DL30, DL32, DL38 hoặc bài tương đương; phải bao gồm cache, DNSSEC, IPv6, L7 route, capacity và dữ liệu.

**16.** Bàn giao incident/severity, RCODE/TTL/resolver, frontend old/new, LB targets, canary/stable capacity, các thay đổi/guardrail, vấn đề chưa biết, owner DNS/LB/App/Data, alert new-primary/backup, ACK của người nhận và mốc cập nhật.

### 30.4. Tiêu chí đánh giá

Bài làm đạt khi người học:

- Không dùng một `dig` hoặc một healthy target làm bằng chứng toàn dịch vụ khỏe.
- Phân biệt DNS cache, IPv4/IPv6, TLS, L4/L7 và Service backend.
- Có phép đối chứng an toàn với source/time/hostname/IP/port cụ thể.
- Không chuyển traffic vượt capacity hoặc bỏ qua session/data correctness.
- Có Incident Command, operator, approval, stop/rollback và bàn giao đúng trách nhiệm.
- Xác minh recovery bằng người dùng **và dữ liệu**, không chỉ sửa config.

## 31. Checklist trực vận hành khi DNS, LB hoặc route có sự cố

### Xác định phạm vi và bằng chứng

- [ ] Có incident/alert ID, người ACK, severity, timestamp và IC khi phù hợp.
- [ ] SLI/user journey, region, ISP, tenant, client IPv4/IPv6 được xác minh.
- [ ] Hostname/record type, DNS authoritative/recursive, RCODE, TTL và answer được ghi rõ.
- [ ] Đã phân biệt NXDOMAIN, NODATA, SERVFAIL, REFUSED và timeout.
- [ ] Đã kiểm tra DNSSEC/delegation/negative cache/split-horizon khi có dấu hiệu.
- [ ] DNS trả IP đúng không bị dùng làm thay thế phép kiểm tra TCP/TLS/HTTP.
- [ ] Vantage points độc lập và kết quả khác nhau được lưu cùng thời điểm.
- [ ] Control plane và data plane được đánh giá riêng.

### LB, route và backend

- [ ] Frontend/listener, TLS termination/SNI/cert và target groups chính xác.
- [ ] Healthy targets theo AZ/region, health probe và backend ports được đối chiếu.
- [ ] LB-generated vs upstream status được phân biệt bằng logs/request ID.
- [ ] Host/path/weight/rewrites, API Gateway/Ingress/Gateway rules được đối chiếu.
- [ ] Service selector, Pod labels, EndpointSlice và readiness khớp.
- [ ] Network route/firewall/CNI/NAT/SNAT được xét khi TCP timeout.
- [ ] Cross-zone/region traffic shift có đánh giá capacity, quota và downstream.
- [ ] Client sessions, TTL và connection draining có trong phương án.

### Hành động và an toàn

- [ ] Có owner DNS, LB/Network, Platform, App, Data và communications khi cần.
- [ ] Không đổi NS/DS/DNSSEC hoặc global route thiếu approval và runbook.
- [ ] Không tắt TLS validation, WAF, firewall, rate limit hoặc DNSSEC đại trà.
- [ ] Không chuyển 100% traffic tới target chưa được kiểm chứng/còn thiếu capacity.
- [ ] Không thay đồng thời nhiều tầng nếu không cần thiết; quyết định có timeline.
- [ ] Mọi change có một operator, blast radius, canary, guardrail, stop condition và rollback.
- [ ] Có kênh paging/communication không phụ thuộc duy nhất DNS/LB đang lỗi.
- [ ] Nếu chuyển ca, IC/technical lead/responder có read-back/ACK và backup vẫn sẵn sàng.

### Xác minh và cải tiến

- [ ] Synthetic đa vantage/ISP/IPv4–IPv6 và SLI người dùng đạt tiêu chí.
- [ ] DNS answer/TTL/RCODE và traffic tới frontend old/new được theo dõi.
- [ ] LB/target/Service route đúng và capacity vùng lành đủ dự phòng.
- [ ] TLS, giao dịch end-to-end, idempotency, dữ liệu và backlog đã được xác minh.
- [ ] Failback/decommission target cũ có plan riêng và owner.
- [ ] Truyền thông công bố điều biết/chưa biết, không hứa ETA thiếu dữ kiện.
- [ ] Postmortem tập trung điều kiện hệ thống, có ticket và bài test lại.
- [ ] Không đóng incident chỉ vì DNS record mới xuất hiện hoặc LB dashboard đổi xanh.

## Tổng kết

Ứng phó DNS, load balancer và định tuyến sai đòi hỏi **phân biệt nhiều tầng độc lập nhưng liên kết**. DNS có thể trả bản ghi đúng mà TCP/TLS hoặc LB route sai; LB có thể báo healthy trong khi giao dịch thất bại; Kubernetes Service có thể tồn tại nhưng không chọn được backend; thay đổi record có thể chưa đến mọi client do TTL, cache và các kết nối đang mở.

Quy trình đáng tin cậy là **đo tác động người dùng → lập bản đồ request path → thu bằng chứng DNS từ nhiều resolver/vantage → kiểm tra TCP/TLS/LB/Ingress/Service → đối chiếu ứng dụng và dữ liệu → Incident Command chọn giảm thiểu có guardrail → kiểm chứng SLI, traffic, transaction và capacity → bàn giao/failback → postmortem không đổ lỗi**. Khi đội vận hành lưu được bằng chứng ở từng hop và diễn tập cả cache, DNSSEC, IPv6, health checks, route rules và overload sau failover, họ có thể khôi phục chính xác hơn mà không tạo thêm sự cố vì sửa nhầm tầng.
