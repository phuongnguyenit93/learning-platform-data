# Network egress restriction: Thiết kế giới hạn kết nối đi ra để giảm tác động của injection

## 1. Network egress restriction là gì?

**Network egress restriction** (kiểm soát lưu lượng mạng đi ra) là tập hợp chính sách và cơ chế quy định **một workload, process, pod, máy chủ hoặc tài khoản dịch vụ được phép tạo kết nối tới đâu, bằng giao thức nào, cổng nào và trong ngữ cảnh quyền nào**. Trọng tâm là những kết nối **bắt đầu từ bên trong một vùng tin cậy và đi ra ngoài vùng ấy**, không chỉ traffic đi thẳng ra Internet.

Ví dụ, một dịch vụ tạo báo cáo chỉ cần truy cập PostgreSQL nội bộ, message broker và một outbound API đã được phê duyệt. Nếu process ấy bất ngờ cố gửi HTTP tới một domain tùy ý, truy cập cloud metadata service hoặc kết nối đến hệ thống nội bộ không liên quan, chính sách egress nên ngăn hoặc kiểm soát hành vi theo thiết kế.

Trong bảo mật injection, egress restriction là một lớp **defense in depth**: nếu một đầu vào không tin cậy đã lợi dụng được lỗi SQL/NoSQL, OS command, template, XML/XXE, SSRF, deserialization hoặc prompt injection, hạn chế kết nối đi ra có thể **thu hẹp khả năng lấy bí mật, gọi tới hạ tầng ngoài quyền, tải mã hoặc điều khiển các dịch vụ khác**.

Bài nằm trong chương **Architecture** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, tập trung vào lỗ hổng khi dữ liệu không tin cậy bị diễn giải thành câu lệnh, truy vấn hoặc cú pháp thực thi, cùng parameterization, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Bài này giải thích **lớp giới hạn mạng của kiến trúc**, không biến egress firewall thành giải pháp thay cho việc sửa injection tại source/sink.

> **Nguyên tắc cốt lõi:** Một workload chỉ được khởi tạo những kết nối mà nhiệm vụ của nó thực sự cần; kết nối còn lại bị từ chối theo mặc định, có lý do phê duyệt và được kiểm thử thường xuyên.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ingress/egress và vùng tin cậy ở application, host, container, cluster, VPC và Internet.
2. Giải thích egress controls làm giảm rủi ro injection, SSRF và data exfiltration như thế nào, đồng thời chỉ ra giới hạn của chúng.
3. Thiết kế **default-deny + narrowly scoped allowlist** theo workload identity, destination, protocol, port và nghiệp vụ.
4. Phân biệt L3/L4 firewall, DNS policy, proxy L7, service mesh, network segmentation, VPC endpoints và application allowlists.
5. Xử lý các bẫy DNS rebinding, redirect, IPv4/IPv6, metadata/link-local, shared IP, TLS và HTTP CONNECT.
6. Đọc ví dụ Kubernetes `NetworkPolicy` và hiểu tính chất cộng gộp chính sách, CNI support, DNS và egress proxy.
7. Thiết kế chính sách outbound trong hệ thống nhiều tenant, background workers, search/import/XML và agent tool workflows.
8. Xây bộ kiểm thử positive/negative và quan sát denials mà không log secrets hoặc tạo cardinality lớn.
9. Vận hành rollout, exception, emergency rollback, drift detection và incident investigation.
10. Gắn egress restriction với việc tiếp tục bảo vệ SQL binding, safe OS argv, XXE controls, output encoding và authorization.

## 2. Egress khác ingress và khác application authorization

**Ingress** là traffic đi **vào** một vùng (ví dụ public HTTPS tới API gateway). **Egress** là traffic khởi tạo **từ** vùng đó tới một đích khác (ví dụ API server gọi external HTTPS hoặc database nội bộ). Hướng phụ thuộc ranh giới quan sát: cùng một kết nối có thể là **egress của service A** và **ingress của service B**.

**Application authorization** quyết định **principal có quyền thực hiện thao tác hoặc truy cập resource không**, chẳng hạn user A có được tải tài liệu B không. Egress policy quyết định **process A có được kết nối tới một endpoint mạng không**. Hai lớp có mục đích khác nhau.

| Biện pháp | Câu hỏi giải quyết | Không tự giải quyết |
| --- | --- | --- |
| Ingress gateway | Ai có thể gửi request vào hệ thống? | Workload có thể gọi đâu ở outbound |
| Egress firewall | Workload có thể kết nối IP/port nào? | User có quyền đọc document nào |
| DNS policy | Domain nào được phép resolve hoặc truy vấn? | HTTP client có thể dùng IP trực tiếp không |
| Egress proxy | HTTP/TLS requests được phép tới hostname/path/method nào? | SQL/NoSQL syntax injection tại backend |
| Service identity + authz | Service/principal nào có quyền gọi API? | Workload có thể mở socket khác ngoài API không |
| SQL binding | User value có trở thành SQL syntax không? | Process có outbound Internet access không |
| XXE-disabled parser | XML có thể tải external entities không? | Worker còn có cách khác gọi mạng không |
| Output encoding | Text có trở thành HTML/JS syntax không? | Server-side outbound traffic |

**Egress restriction không giống CORS.** CORS là cơ chế browser kiểm soát JavaScript truy cập responses cross-origin; nó không phải firewall outbound cho backend hoặc máy chủ.

## 3. Threat model: egress hạn chế tác động của injection ở đâu?

Hãy xem luồng:

```mermaid
flowchart TD
    A["Untrusted HTTP / queue / file / RAG content"] --> B["Application"]
    B --> C{"Interpreter / sink"}
    C -->|"SQL/NoSQL"| D["DB query"]
    C -->|"OS/template/code"| E["Potential process action"]
    C -->|"XML/URL"| F["HTTP or resource fetch"]
    C -->|"LLM tool call"| G["External tool adapter"]
    D --> H{"Outbound connection requested"}
    E --> H
    F --> H
    G --> H
    H -->|"Approved destination"| I["Allowed with authz and limits"]
    H -->|"Unapproved destination"| J["Egress deny + security event"]
    K["Prevent injection at sink"] --- C
    L["Enforce network policy independently"] --- H
```

Ví dụ những chuỗi tác động có thể được giảm:

- **SSRF:** Endpoint fetch URL bị lạm dụng để truy cập metadata, private admin API hoặc domain ngoài allowlist.
- **XXE:** Một XML parser cho external resource resolution cố đọc URL hoặc dịch vụ mạng.
- **Command injection/RCE:** Process cố gọi external command-and-control endpoint, tải executable hoặc chuyển dữ liệu ra ngoài sau khi bị kiểm soát.
- **Server-side template injection (SSTI):** Template expression dẫn tới HTTP/network API ngoài mục đích render.
- **Deserialization gadget:** Một gadget chain khởi tạo outbound request hoặc tải resource.
- **SQL/NoSQL injection:** Một DB capability hoặc server function có thể tương tác external systems, nếu engine/role/config cho phép; workload-to-DB network ACL cũng giới hạn lateral movement.
- **Prompt injection:** Untrusted document chỉ dẫn agent gọi webhook không được phê duyệt hoặc đưa dữ liệu tới domain ngoài luồng công việc.

**Điều quan trọng:** Không phải exploit nào cũng cần outbound connection. Một SQL injection có thể trả dữ liệu ngay trong HTTP response hợp lệ; một XSS có thể ảnh hưởng browser người dùng; một OS command có thể sửa file nội bộ. Egress restrictions **không chặn các tác động đó**, và cũng không bảo đảm kẻ tấn công không lạm dụng một destination đã được allow.

### 3.1. Threat actor và trust boundary

Các actor có thể gồm:
- Anonymous Internet client gửi URL/import document.
- Authenticated user/tenant với quyền giới hạn.
- Partner gửi webhook/CSV/XML.
- Nội dung có thể bị chỉnh trong database, queue hoặc object storage.
- Compromised process/container.
- Third-party SDK hoặc plugin.
- LLM agent tiêu thụ untrusted content.

**Tin cậy đối với dữ liệu khác tin cậy đối với process.** Một process có service account hợp lệ vẫn có thể nhận dữ liệu độc hại; chính sách mạng cần giới hạn **quyền mặc định của workload**, không dựa vào suy đoán rằng code luôn tránh mọi injection.

### 3.2. Các mục tiêu kiểm soát

1. Ngăn server-to-Internet arbitrary sockets nếu business không cần.
2. Ngăn kết nối tới sensitive internal services ngoài quan hệ service-to-service đã phê duyệt.
3. Giảm truy cập metadata/link-local/loopback/private networks trái phép.
4. Buộc external HTTP qua approved proxy có policy và audit.
5. Giới hạn inbound destination của workload bị compromise (lateral movement).
6. Hạn chế exfiltration qua protocols/destinations không được phép.
7. Quan sát attempts để phát hiện policy drift và incident.
8. Bảo đảm ứng dụng hợp lệ vẫn hoạt động với những external integrations cần thiết.

## 4. “Không có Internet” chưa đồng nghĩa không có đường thoát dữ liệu

Một workload không có default route ra Internet vẫn có thể:
- Gọi database/internal API và đẩy dữ liệu vào đó.
- Ghi vào object storage/service endpoint nội bộ.
- Gửi DNS queries tới resolver được phép.
- Gọi cloud control-plane/metadata services.
- Sử dụng message queue/webhook integration đã allow.
- Trả sensitive data trong **HTTP response của kết nối ingress**.
- Ghi secrets vào logs/metrics/traces.

Một outbound proxy chỉ cho phép domain approved cũng có thể bị lạm dụng nếu endpoint ấy **nhận nội dung attacker-controlled**, ví dụ webhook người dùng tùy chỉnh hoặc tenant có quyền tạo receiver dưới một hostname được phép.

Vì vậy, egress design cần song song với:
- **Authorization và data classification** trước khi gửi dữ liệu.
- **Destination allowlist** có phân biệt operation/method/path khi cần.
- **Outbound request schema/data minimization**.
- **Secrets management/least privilege**.
- **Data Loss Prevention (DLP)** ở những luồng bắt buộc theo chính sách.
- Monitoring với privacy controls.

**“Chỉ đi tới approved domain” là một điều kiện cần trong một số luồng, không tự bảo đảm outbound request chứa dữ liệu hợp pháp.**

## 5. Các lớp kiểm soát mạng: L3/L4, DNS, L7 và application

| Lớp | Cơ chế điển hình | Lợi thế | Giới hạn |
| --- | --- | --- | --- |
| L3 IP routing | Route/firewall theo source/destination CIDR | Chặn rộng, không cần parse HTTP | IP có thể thay đổi hoặc dùng chung |
| L4 transport | TCP/UDP protocol + port | Đơn giản, phổ biến | `tcp/443` không đồng nghĩa HTTPS an toàn |
| DNS | Resolver restrictions, DNS allow/deny domains | Dễ gắn policy theo tên miền | IP literals, cached answers, DNS rebinding/bypass |
| L7 gateway/proxy | HTTP host/method/path, TLS policy, identity | Phân biệt mục đích nghiệp vụ | Cần route enforcement; HTTPS inspection có trade-off |
| Application wrapper | Fixed upstream base URL, API schema, authz | Hiểu ngữ nghĩa nghiệp vụ | Bị bypass nếu process có socket đường khác |
| Service mesh | Service identity, mTLS, egress gateway/policies | Quản lý service traffic | Cấu hình/sidecar bypass và coverage |
| Cloud endpoints | Private endpoints, service perimeter, IAM | Loại đường Internet trực tiếp | Endpoint/network policy không thay IAM |
| OS/process sandbox | Per-process capabilities, seccomp/policy | Giảm khả năng mở socket khi hỗ trợ | Tùy platform và sandbox design |

**Một kiến trúc tốt phối hợp nhiều lớp**. Ví dụ: Kubernetes default-deny egress chỉ cho pod kết nối tới egress proxy; proxy xác minh approved API hosts; application chỉ dùng một wrapper với fixed path; service account được cấp quyền tối thiểu.

### 5.1. Vì sao chỉ chặn cổng 80/443 là yếu?

TCP 443 là cổng phổ biến cho HTTPS, nhưng:
- Một server độc hại có thể phục vụ TLS trên 443.
- Không phải mọi TCP 443 đều là HTTP hợp lệ.
- HTTPS CONNECT có thể tạo tunnel.
- Đích IP có thể đại diện nhiều domains.
- Một approved endpoint có thể cung cấp URL redirection sang địa chỉ khác.

**“Cho mọi outbound tcp/443” thường là network access rộng**, không phải business destination allowlist.

### 5.2. Layer 7 không thay Layer 3/4

Một proxy L7 kiểm tra hostname chỉ có giá trị nếu workload **không thể đi vòng proxy** bằng direct sockets, alternate proxy, DNS tunneling hoặc một network interface không được quản lý. Cần network enforcement chặn đường trực tiếp hoặc kiểm soát toàn bộ outbound paths.

## 6. Mẫu kiến trúc: default-deny và scoped allowlist

**Default-deny**: khi không có lý do phê duyệt, kết nối outbound mới bị chặn. Sau đó tạo những exceptions **hẹp theo source identity và destination**.

Ví dụ service `invoice-api` cần:
- DNS tới resolver nội bộ.
- PostgreSQL service đã định danh ở tcp/5432.
- Message broker ở tcp/5672.
- Internal `notification-api` ở tcp/8443.
- External payment provider qua egress proxy ở tcp/3128.
- Không có direct Internet access.
- Không truy cập metadata service, admin panels hoặc tenant workloads khác.

### 6.1. Chính sách nên mô tả business relationship

Một rule tốt có thể được ghi:

```text
source:
  workload: invoice-api
  namespace: payments
  identity: service-account/invoice-api
destination:
  logical_service: egress-proxy
  port: tcp/3128
allowed_purpose:
  "Create payment status request using fixed provider API"
owner: payments-platform
review_interval: quarterly
```

Đây là mô tả policy concept, không phải cú pháp Kubernetes hay một firewall product cụ thể.

### 6.2. Đừng mở rộng CIDR vì một API thay đổi IP

Nếu một SaaS vendor dùng CDN/dynamic IPs, việc cố allowlist một tập IP có thể khó vận hành. Các lựa chọn:
- Vendor-published IP ranges với automation kiểm chứng.
- Egress proxy có policy theo approved domain và TLS identity.
- Private link/endpoint nếu vendor hỗ trợ.
- Dedicated integration gateway.

**Không tự nới policy thành `0.0.0.0/0 tcp/443`** mà không ghi rõ trade-off, thời hạn và controls ở lớp khác.

### 6.3. Policy theo service identity thay vì per-host “mọi pod”

Nếu mọi workload dùng chung một outbound rule mở, compromise của service không có lý do gọi payment API vẫn có thể sử dụng đường đó. Ưu tiên phân quyền theo:
- Namespace/workload label kết hợp identity đã kiểm soát.
- Service account/mesh workload identity.
- Network/security groups theo service tier.
- Per-operation application authorization tại proxy/gateway.

Một label Kubernetes **không tự là danh tính mật mã**; phải có RBAC/admission controls ngăn actor không đáng tin tự sửa pod labels/annotations để lấy policy rộng hơn.

## 7. Xác định outbound dependencies trước khi khóa

Triển khai default-deny mà chưa biết luồng hợp lệ có thể làm ngừng:
- Auth/OIDC token validation hoặc JWKS refresh.
- Payment/notifications/partner APIs.
- DNS/NTP/time sync.
- Container registry access của node/build runners.
- Observability exporters.
- Distributed tracing/metrics/logging.
- License/update checks.
- External secrets/key management.
- Object storage.
- Database/queue/cache kết nối cross-namespace hoặc cross-VPC.
- Health checks, admission controllers, backups.

### 7.1. Lập bảng flow inventory

| Workload | Destination logic | Protocol/port | Lý do | Owner | Kiểm soát |
| --- | --- | --- | --- | --- | --- |
| API | Postgres primary | TCP 5432 | CRUD theo tenant | Data team | Identity + private route |
| Worker | Object storage endpoint | HTTPS 443 | Đọc job files | Platform | Endpoint policy + IAM |
| Importer | XML catalog source | HTTPS 443 | Chỉ approved feeds | Integrations | Proxy host/path allowlist |
| Payment adapter | Provider API | HTTPS 443 | Giao dịch | Payments | Fixed base URL + proxy |
| LLM tool runner | Approved retrieval service | HTTPS 443 | Search được phép | AI platform | Tool authz + proxy |
| All scoped pods | Cluster DNS | UDP/TCP 53 | Service discovery | Platform | Trusted resolver only |

Dữ liệu trong bảng là **minh họa**, không mô tả hệ thống cụ thể.

### 7.2. Shadow observation trước enforcement

Giai đoạn quan sát có thể:
1. Thu thập metadata về connections thực tế, có giới hạn retention.
2. Nhóm theo workload/destination/port/protocol.
3. So với dependency inventory và approved flows.
4. Gắn owner và mục đích của unknown flows.
5. Thiết kế rules nhỏ nhất để hỗ trợ legitimate paths.
6. Deploy thử vào non-production trước.
7. Mở rộng canary và đo failed connections.

**Quan sát traffic không tự cho biết luồng có được phép hay không.** Một luồng từ code đã bị compromise vẫn có thể đang xuất hiện trong baseline.

## 8. DNS không phải firewall: rủi ro của name resolution

DNS liên quan tới egress ở hai vai trò:

1. **Name resolution:** ứng dụng cần resolve domain tới IP.
2. **Potential data channel:** DNS queries có thể mang labels do actor kiểm soát, bị lạm dụng để chuyển tín hiệu/dữ liệu.

Chỉ cho DNS đến trusted resolver giúp loại một số bypass, nhưng **không thay network ACL và application/proxy policy**.

### 8.1. Domain allowlist có bẫy suffix matching

Một chính sách cho phép `api.example.com` không nên được viết như kiểm tra `hostname.includes("example.com")` vì có thể nhận hostname khác với ý định.

Nếu hỗ trợ subdomains, kiểm tra **ranh giới label** và canonical hostname:
- Exact `api.example.com`.
- Hoặc hostname kết thúc với `.example.com` khi business thực sự cho mọi subdomains.
- Tránh wildcard overly broad cho domains có user-controlled subdomains.

### 8.2. DNS rebinding và time-of-check/time-of-use

Một quy trình yếu:

```text
Validate hostname -> Resolve to public IP -> allow
                                     |
                                  later
Client resolves again -> different/private IP -> connect
```

Nếu policy chỉ kiểm IP trong lần resolve đầu, nhưng HTTP client resolve lại lúc connect, đích có thể đổi. Biện pháp cần được thiết kế ở **connection time** hoặc thông qua **trusted outbound proxy** chịu trách nhiệm resolution và policy. Nên:
- Validate hostname/scheme/port.
- Resolve bằng trusted resolver.
- Kiểm tra **mọi A/AAAA addresses** theo policy.
- Áp IP/destination policy ở lúc mở kết nối.
- Recheck mỗi redirect/connection.
- Không cho direct socket bypass.
- Cân nhắc caching TTL và DNS changes.

**Chỉ thực hiện một lệnh DNS lookup trong app rồi dùng URL ban đầu không bảo đảm tránh DNS rebinding.**

### 8.3. DNS over HTTPS và alternate resolvers

Nếu workload có thể gọi một HTTPS server tùy ý, nó có thể dùng DNS-over-HTTPS hoặc resolver khác dù UDP/53 đã bị chặn. Đây là một lý do cần **chặn arbitrary HTTPS egress**, không chỉ ép port 53 về DNS nội bộ.

### 8.4. Không ghi raw DNS query khi có secrets

DNS labels có thể là attacker-controlled và có thể chứa dữ liệu nhạy cảm. Telemetry nên giới hạn, filter/redact và kiểm tra retention; tránh đưa raw labels vào metric series hoặc alert title.

## 9. IP address ranges: public/private không phải phân loại duy nhất

Một egress policy phải phân biệt ít nhất:

- Loopback: IPv4 `127.0.0.0/8`; IPv6 `::1/128`.
- Private IPv4: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- Link-local IPv4: `169.254.0.0/16`.
- IPv6 unique-local: `fc00::/7`.
- IPv6 link-local: `fe80::/10`.
- Multicast, unspecified, broadcast, reserved/special-use và carrier-grade NAT ranges theo nhu cầu.
- Cloud metadata và control-plane endpoints/hostnames đặc thù.
- Internal VPC/VNet/cluster routes không nhất thiết ở ba RFC1918 ranges.
- Public IPs của services được tổ chức sở hữu nhưng vẫn không thuộc approved destinations.

**Không nên viết security policy dạng “mọi IP không thuộc RFC1918 thì an toàn”.** Nó bỏ sót loopback, link-local, IPv6, special-use networks và chính đích public do attacker kiểm soát.

### 9.1. IPv4-mapped IPv6 và normalization

Một địa chỉ có thể có nhiều textual representations; ví dụ IPv4-mapped IPv6. Cần canonicalize bằng IP library được hỗ trợ và kiểm tra theo **address family/embedded address semantics**, thay vì regex tự so prefix.

### 9.2. Multi-homed workloads

Một pod/VM có thể có:
- Interface quản lý.
- Interface service traffic.
- Node networking.
- Secondary CNI/interface.
- Host network mode.
- Overlay/service-mesh path.

Policy chỉ nằm ở một interface có thể không kiểm soát mọi outbound route. Kiểm tra actual topology, hostNetworking và node-level services.

### 9.3. IP allowlist còn phụ thuộc quyền của destination

Có thể cho phép đúng IP của internal API, nhưng workload vẫn cần mTLS/service authorization. Network reachability **không phải quyền được đọc dữ liệu của API ấy**.

## 10. Cloud metadata services là đích đặc biệt

Trong cloud, instance/container metadata services có thể cung cấp thông tin máy chủ hoặc credentials tùy mô hình runtime. Một số môi trường có endpoint link-local, ví dụ `169.254.169.254`. Điều nguy hiểm là một SSRF/XML/request gadget cố truy cập **đích không thuộc business request**, chứ không nhất thiết một URL cụ thể.

### 10.1. Không mặc định security group chặn được metadata

Từng cloud có cơ chế riêng; một số local/link-local traffic **không đi qua đường firewall/security group thông thường** theo cách nhà phát triển tưởng tượng. Do đó:
- Dùng cloud-specific metadata hardening.
- Giảm quyền instance/workload identity.
- Disable metadata access cho workloads không cần khi có cơ chế được hỗ trợ.
- Dùng metadata service options bảo vệ theo provider (ví dụ token/session, hop limits khi áp dụng).
- Kiểm tra container/node networking boundaries.
- Bổ sung application URL policy và proxy/network enforcement.
- Test bằng sandbox/chính sách được phép, không thử đọc credentials thật.

### 10.2. Workload identity và least privilege

Ngay cả nếu metadata có thể truy cập, credentials được cấp nên chỉ cho đúng tác vụ cần thiết. Nhưng **least privilege không thay chặn metadata SSRF**; một token với quyền hẹp vẫn có thể gây tổn hại nếu bị lộ.

### 10.3. Managed services có endpoints khác

Không hard-code một endpoint và nghĩ đã bao phủ mọi metadata/control-plane risk. Cloud provider, orchestrator và service có nhiều addresses/hostnames/APIs; inventory và controls phải dựa vào đúng platform.

## 11. Redirects, protocols và HTTP client behavior

Một allowlist ban đầu chưa đủ nếu client **tự đi theo redirect**:

```text
App fetches approved.example/api
         |
         v
HTTP 302 Location: another destination
         |
         v
HTTP client follows without new policy check
```

Nếu allowed endpoint có redirect tới destination không được phép, egress policy hoặc client phải áp policy lại **trước mỗi outbound connection**.

### 11.1. Các tình huống cần kiểm thử

- 301/302/303/307/308 với scheme/host/port thay đổi.
- Relative redirect vs absolute redirect.
- HTTPS → HTTP downgrade khi policy cấm.
- Host canonicalization và redirects qua CDN.
- Redirect loops và maximum hop count.
- DNS answers thay đổi giữa hops.
- Redirect tới IP literal, private/link-local/loopback.
- Header/credential forwarding tới new origin.

**Không tự chuyển Authorization/Cookie headers qua origin khác** nếu client library có behavior không đúng policy; cần kiểm tra actual implementation.

### 11.2. Protocol allowlist

HTTP client libraries có thể hỗ trợ hoặc redirect qua các URL schemes khác nhau tùy tool/runtime. Chỉ cho các schemes cần thiết (thường `https` cho third-party APIs); chặn `file`, `ftp`, `gopher`, opaque/custom schemes nếu workload không có nhu cầu. Nhưng kiểm tra scheme string ở app chỉ là một lớp; cần network and tool restrictions.

### 11.3. URL userinfo, IDNA và path encoding

Parser phải quyết định hostname canonical sau percent decoding/IDNA rules. Không so hostname bằng regex áp vào raw URL string. Các ký tự như `@`, `#`, backslash hoặc percent-encoded sequences có semantics khác nhau giữa parsers, nên **validation và connection logic nên dùng cùng parser/authority representation**.

## 12. Chặn direct egress và buộc qua proxy

Một mô hình thường hiệu quả:

```mermaid
flowchart LR
    A["Application pod"] -->|"Allowed only"| B["Egress proxy"]
    A -. "Direct Internet blocked" .-> X["Arbitrary Internet"]
    B --> C{"Policy: identity + host + method + path"}
    C -->|"Approved"| D["External provider API"]
    C -->|"Denied"| E["Reject + safe telemetry"]
    F["CNI / firewall default deny"] --- A
    G["App fixed-base-URL client"] --- A
```

**Hai điều kiện đồng thời:**
1. Network layer chỉ cho workload kết nối tới **proxy endpoint** và những internal services cần thiết.
2. Proxy chỉ phát outbound connections theo **policy được phê duyệt**; bản thân proxy có network permissions đủ cho destinations đó và được harden.

### 12.1. Proxy phải có identity và chính sách theo workload

Nếu mọi workload dùng một HTTP proxy mở cho mọi destination, ta chỉ chuyển nguy cơ từ app sang proxy. Proxy nên phân biệt:
- Workload/service identity.
- Destination hostname/IP.
- Scheme/port.
- HTTP method/path nếu cần và có khả năng kiểm chứng.
- Redirect handling.
- Quotas/rate/timeouts.
- Request/response size và header policy.
- Sensitive data classification/authorization ở app.

### 12.2. HTTPS CONNECT có thể tạo blind tunnel

Một proxy chỉ nhìn thấy CONNECT hostname/port có thể **không thấy HTTP path/body trong TLS tunnel**. Không quảng cáo rằng proxy có allowlist theo method/path nếu nó không thực sự thấy nội dung đó. Cách xử lý:
- Chọn một API gateway aware of HTTP semantics cho integration cần kiểm path/method.
- Hoặc đặt controls trong application/tool adapter.
- TLS interception có chi phí về privacy, secrets handling, certificates, compatibility và pháp lý; không bật máy móc.
- Cấm arbitrary CONNECT destinations và hẹp ports/hosts.

### 12.3. Proxy environment variables không là enforcement

`HTTP_PROXY`/`HTTPS_PROXY` và `NO_PROXY` chỉ là cấu hình mà từng client **có thể** đọc hoặc bỏ qua. Một số clients có thể dùng direct sockets hoặc custom transports. Nếu cần bắt buộc proxy, dùng **network ACL default-deny direct egress** và kiểm tra các libraries thực sự tuân thủ.

## 13. Đích ngoài tổ chức có IP động, CDN và dịch vụ được chia sẻ

Một provider API có thể thay đổi IP theo DNS, region hoặc CDN. Nếu firewall chỉ hỗ trợ fixed IP/CIDR, có ba trade-offs:

1. **Static IP allowlist:** đơn giản nhưng dễ lỗi nếu provider không bảo đảm IP cố định.
2. **Automated vendor IP feeds:** cần verify authenticity, version, refresh và audit để tránh mở rộng sai.
3. **Domain-aware egress gateway/proxy:** vận hành tốt với hostname, nhưng cần DNS/IP checks ở lúc connect, TLS identity và chống direct bypass.

### 13.1. Domain allowlist có thể quá rộng

Cho `*.example.com` có thể bao phủ:
- Hosts chính thức.
- User-owned subdomains.
- Untrusted hosting services.
- APIs với quyền và tính năng khác.
- Redirectors hoặc upload endpoints.

Ưu tiên exact hostname, restricted methods/paths và identity; dùng wildcard chỉ khi có lý do và risk review.

### 13.2. Shared SaaS endpoints và data exfiltration

Nếu nhiều tenants cùng gửi đến một cloud storage API hostname, network layer không phân biệt chính xác **bucket, object hoặc account** chỉ từ IP/hostname. Cần:
- Service-side IAM/endpoint/resource policies.
- Approved account/bucket/project IDs.
- Request signing/scoped credentials.
- Application authorization.
- Audit theo resource identifier an toàn.

**“Tới đúng hostname cloud provider” chưa đủ để ngăn ghi dữ liệu vào tài khoản khác cùng provider.**


## 14. Kubernetes NetworkPolicy: hiểu đúng cơ chế trước khi áp dụng

Kubernetes `NetworkPolicy` là một API để mô tả **ingress/egress controls ở mức pod**. Việc enforcement phụ thuộc **network plugin/CNI** và cấu hình cluster; chỉ tạo object `NetworkPolicy` không chứng minh rằng traffic đã bị chặn.

### 14.1. Các quy tắc cần nhớ

- Policy thuộc **một namespace** và `podSelector` xác định các pods mà nó áp dụng.
- `policyTypes: [Egress]` chỉ định kiểm soát egress; `Ingress` là hướng độc lập.
- Khi một pod bị isolate cho egress, các egress flows được phép là **hợp của các rules trong mọi policies liên quan**, cộng những hành vi đặc thù của network plugin/platform.
- Một policy **deny all** không tự ghi đè một policy khác **allow all** áp lên cùng pod; các policies không hoạt động như firewall rules có thứ tự ưu tiên deny-overrides.
- Không hỗ trợ deny rule theo thứ tự trong API `NetworkPolicy` tiêu chuẩn; thường áp **default-deny và các allow rules hẹp**.
- Trong kết nối pod→pod, ingress của destination có thể cũng phải allow nếu destination bị ingress isolation.
- Các luồng pod→node/hostNetwork, SNAT/DNAT, Service IP, local processes và đặc thù CNI cần được **xác minh thực nghiệm**, không suy từ YAML.
- `NetworkPolicy` tiêu chuẩn **không có native FQDN allowlist**.

### 14.2. Default-deny egress toàn namespace

Ví dụ dành cho namespace thử nghiệm `payments`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

Policy này chọn mọi pods thuộc namespace `payments` cho egress isolation, **khi CNI hỗ trợ**. Nó **không phải deny toàn cluster**, và những policies khác áp vào pod vẫn có thể cho phép egress.

Trước khi bật trong production:
- Kiểm kê connections hiện có.
- Có một đường kiểm thử/rollback.
- Xác nhận CNI xử lý đúng policy.
- Kiểm tra các pods có đặc quyền/hostNetwork.
- Kiểm tra kube-system/DNS và các services cần thiết.
- Kiểm tra policies khác có broad allow không.

### 14.3. Scope default-deny khi migration từng service

Nếu chưa sẵn sàng isolate toàn namespace, có thể dùng `podSelector` chọn đúng labels của một workload. Cần kiểm soát RBAC/admission để workloads không tự đổi label nhằm thoát isolation.

**Đừng nghĩ namespace label hay pod label có bảo đảm danh tính mật mã.** Labels là input metadata của cluster API, phải được bảo vệ bằng Kubernetes RBAC và admission policy.

## 15. Kubernetes: cho phép DNS và internal egress proxy có giới hạn

Ví dụ dưới đây giả định:
- Namespace nguồn: `payments`.
- Pod ứng dụng có label `app: invoice-api`.
- CoreDNS pods ở namespace `kube-system`, label `k8s-app: kube-dns`.
- Egress proxy chạy ở namespace `platform-egress` với pod label `app: egress-proxy`.
- Proxy lắng nghe TCP 3128.
- CNI kiểm soát đúng pod egress và thực thi NetworkPolicy.
- Namespaces có label `kubernetes.io/metadata.name` phù hợp.

**Mọi giả định cần kiểm tra với cluster cụ thể.** Đây là topology minh họa, không phải manifest cắm vào mọi production cluster.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-allowed-egress
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    # DNS tới các pod CoreDNS đã nhận diện.
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53

    # Chỉ cho phép app gọi egress proxy nội bộ.
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-egress
          podSelector:
            matchLabels:
              app: egress-proxy
      ports:
        - protocol: TCP
          port: 3128
```

**Ý nghĩa:** Khi default-deny egress đã áp cho pod và không có policy rộng nào khác, nó có thể gọi DNS và proxy trên các ports trên. Không có rule cho outbound HTTPS trực tiếp.

### 15.1. Vì sao DNS test thực tế là bắt buộc?

Các cluster có thể dùng:
- CoreDNS qua Service `kube-dns`.
- NodeLocal DNSCache.
- Custom DNS proxies.
- Host-level DNS forwarding.
- Network plugin có khác biệt ở Service NAT và policy evaluation.

Nếu test DNS fail, **đừng tự chữa bằng cách mở mọi TCP/UDP 53 tới Internet**. Xác định đường DNS thật, vị trí apply policy trước/sau NAT và API hỗ trợ từ CNI đang chạy.

### 15.2. Egress tới DB/message broker

Ví dụ rule bổ sung khi một service database nội bộ nằm cùng namespace:

```yaml
    - to:
        - podSelector:
            matchLabels:
              app: orders-postgres
      ports:
        - protocol: TCP
          port: 5432
```

Đây là **đoạn egress rule cần được đặt bên trong `spec.egress`** của một `NetworkPolicy` phù hợp, không phải một manifest độc lập. Nếu DB chạy ngoài Kubernetes/VPC, cần policy theo destination thật (IP/network/service gateway) và giải pháp vận hành khi IP thay đổi.

**NetworkPolicy không thay PostgreSQL authentication, TLS, DB permissions hoặc tenant row-level authorization.**

### 15.3. Destination ingress cũng phải cho phép

Nếu egress proxy hoặc DB pods có ingress isolation, chúng cần ingress rules chỉ cho đúng nguồn. Đối với Kubernetes-native policies, một kết nối pod→pod được cho phép khi **egress phía nguồn** và **ingress phía đích** đều đáp ứng chính sách áp dụng.

Tương tự với network firewall ở VPC/host: cần đảm bảo return traffic và stateful/stateless semantics phù hợp từng công cụ.

### 15.4. Proxy được phép đi ra ngoài còn phải bị quản lý chặt hơn

NetworkPolicy phía app chỉ cho proxy, nhưng **proxy pod** thường cần outbound tới các third-party destinations. Vì thế proxy cần:
- Một identity và namespace riêng.
- Allowlist theo nguồn và đích.
- Không vận hành như open proxy.
- Logging/redaction/quotas.
- Hardening host/pod privileges.
- Patch và monitoring.
- Chặn direct egress của apps để không thể bỏ qua proxy.

## 16. Kubernetes: những bẫy chính sách thường bị bỏ sót

### 16.1. Policy additive, không có “deny wins” mặc định

Giả sử một policy hẹp cho DNS/proxy, nhưng một policy khác chọn cùng pod:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: accidental-allow-any-egress
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - {}
```

`egress: [{ }]` là allow-all egress rule trong API semantics. Nó có thể làm mất tác dụng của default-deny đối với pod đó.

**Review toàn bộ các policies đang áp vào pod, không chỉ policy vừa tạo.** Một kiểm thử sau rollout phải thử destination bị cấm và khẳng định nó không kết nối được.

### 16.2. `ipBlock` không phải domain policy

`ipBlock.cidr` mô tả mạng IP/CIDR. Nó không hiểu:
- FQDN sau DNS.
- Host header.
- TLS certificate.
- HTTP path.
- URL redirect.

Dùng `0.0.0.0/0` hoặc `::/0` không phải một domain allowlist. Với FQDN policy, cần proxy/gateway hoặc extension CNI có hỗ trợ, và test theo vendor/network topology thật.

### 16.3. IPv6 phải được xét riêng

Một namespace có egress deny theo giả định “IPv4 only” có thể còn đường IPv6 nếu CNI/policy chưa hỗ trợ dual-stack đầy đủ. Kiểm tra cả IPv4 và IPv6 routes, DNS AAAA, IP literal và chính sách dual-stack.

### 16.4. Host-network và privileged containers

Pods dùng `hostNetwork: true` hoặc có khả năng điều chỉnh network namespace/iptables/capabilities có thể không chịu cùng cơ chế policy như pods thường tùy môi trường. Bảo vệ bằng:
- Pod Security Admission và giới hạn privileged modes.
- RBAC cho tạo/sửa workloads và policies.
- Node-level firewall/eBPF rules nếu được hỗ trợ.
- Không cấp `NET_ADMIN` tùy tiện.
- Audit network interfaces và traffic paths thật.

### 16.5. Admission controller và labels

Nếu pod labels điều khiển egress mà team phát triển có quyền tự gắn labels từ nhóm “trusted egress client”, cần có admission controls hoặc separation of duties. Một policy chặt về YAML nhưng dễ bị vượt bằng quyền chỉnh deployment không phải một trust boundary vững.

## 17. Kubernetes NetworkPolicy không thay service mesh egress control

Một service mesh có thể:
- Nhận diện workload bằng mTLS identities.
- Áp service-to-service authorization.
- Định tuyến external traffic qua egress gateway.
- Cung cấp metrics và tracing cho calls.
- Áp policy theo hostname/route tùy sản phẩm.

Nhưng cần tránh các giả định:
- Mọi workload đều có sidecar/ambient enforcement.
- Mọi outbound socket đều bị intercept.
- Mọi plugin/kubernetes system process đều đi qua mesh.
- TLS origination/mTLS nghĩa là external destination hợp pháp.
- Một `ServiceEntry`/external service declaration tự động **deny unknown egress** trên mạng nếu direct sockets còn mở.

### 17.1. Mô hình phối hợp

```mermaid
flowchart TD
    A["Application identity"] --> B["Mesh sidecar / dataplane"]
    B --> C["Egress gateway"]
    C --> D["External approved API"]
    E["Kubernetes NetworkPolicy / node firewall"] --- A
    F["Gateway host/path and authz policy"] --- C
    G["TLS trust validation + credentials"] --- D
    H["Direct sockets prohibited by network layer"] --- E
```

Nếu mesh không intercept một đường gọi, network layer vẫn chặn direct arbitrary Internet access.

### 17.2. Service identity không tương đương principal identity

Một service có thể gọi API vì workload identity được phép, nhưng một user chưa có quyền có thể khiến service thực hiện thay họ. App cần enforce **user/resource authorization** trước khi gửi request, tránh confused deputy.

### 17.3. Mesh config drift

Khi update mesh/gateway:
- Policies và workload selectors có thay đổi không?
- New pods có được inject/managed không?
- DNS/egress gateway routing behavior còn đúng không?
- HTTP/2, gRPC, WebSocket và TCP tunnel có coverage không?
- Redirect/authority/TLS behavior thay đổi không?

Không dùng success của một health check HTTPS làm bằng chứng mọi outbound protocol đã được kiểm soát.

## 18. Cloud VPC/VNet/firewall: đặt network boundary đúng nơi

Ở cloud, egress control có thể dùng:
- Subnet routing và NAT/no-NAT design.
- Security groups/NSGs.
- Network ACLs.
- Cloud-native egress firewall.
- Cloud DNS/firewall policies.
- Private endpoints/service endpoints.
- Transit/network hubs, private links.
- Per-workload/service identity.
- Gateway/proxy egress controls.

Từng provider có semantics khác nhau về stateful rules, return traffic, link-local metadata, NAT hoặc endpoint routing. Cần đối chiếu **documentation/provider/version đang triển khai**, không copy một bảng firewall giữa AWS, Azure và Google Cloud rồi coi behavior giống nhau.

### 18.1. Private subnet không tự bảo đảm không có Internet access

Một subnet không public IP vẫn có thể egress qua NAT gateway, proxy hoặc transit gateway. Ngược lại, một service có public IP vẫn có thể có outbound deny policy. **Đánh giá route table, firewall, NAT và các đường đi thực**, không suy từ tên `private`/`public` của subnet.

### 18.2. Network ACL và security group không nhất thiết cùng semantics

Một số cloud network ACLs có thể stateless và yêu cầu rules cho return traffic, còn security group có stateful connection tracking. Điều này có thể ảnh hưởng:
- Ephemeral ports.
- Asymmetric routing.
- DNS/UDP responses.
- Load balancer connections.
- Outbound proxy connectivity.

Không mở toàn bộ mạng khi thấy return traffic lỗi; xác định semantics của từng sản phẩm.

### 18.3. Private endpoints và IAM phối hợp

Một workload cần object storage:
- Có thể dùng private endpoint/privatelink thay Internet route.
- Giới hạn endpoint policy vào approved bucket/project/resource.
- Dùng service identity có least privilege.
- Áp object-level authorization trong ứng dụng.
- Không cho tenant tự đặt arbitrary storage account destination.

**Network path an toàn hơn không có nghĩa client tự được quyền đọc mọi resource ở endpoint đó.**

### 18.4. Cloud-native workload identity

Tránh dùng một shared long-lived access key trong nhiều pods. Bind roles/service accounts vào đúng workload, thời gian sống và audience phù hợp; tách permissions giữa importer, reporter và public API. Network egress còn là lớp bổ sung nếu credential bị lộ hoặc tool bị lạm dụng.

## 19. Cloud metadata và control-plane hardening theo defense in depth

Một kiến trúc nên đặt nhiều controls:

1. **Không cấp quyền metadata** cho workloads không cần.
2. Hạn permissions của instance/workload identity.
3. Áp provider-supported metadata safeguards.
4. Hạn link-local/metadata access ở node/pod layer theo khả năng platform.
5. Không cho application fetch arbitrary URLs.
6. Nếu có outbound HTTP, dùng proxy/host allowlist với connect-time controls.
7. Monitor attempts theo workload identity.
8. Dùng controlled security tests, không thử lấy token thật.

### 19.1. Cloud provider có vùng mạng đặc biệt

Một security group có thể không áp cho một số hypervisor/link-local paths theo documentation. Do đó **không nên viết “đã deny 169.254.0.0/16 trong SG là xong”** nếu không kiểm chứng provider behavior. Một kiểm soát được áp ở application layer hoặc node dataplane có thể cần để bổ sung.

### 19.2. Credentials vẫn có thể lộ qua kênh được phép

Kể cả metadata blocked, một attacker có thể yêu cầu service gửi secret đang có trong process tới allowed endpoint nếu không có app-level authorization/secret minimization. Bảo mật egress không thay dataflow/secret isolation.

## 20. Egress với SQL/NoSQL databases và lateral movement

Ứng dụng có thể cần truy cập DB nội bộ. Một rule cho TCP 5432 từ mọi pod tới mọi DB lại mở rộng lateral movement.

Tốt hơn:
- Chỉ các workloads cần DB có network reachability tới đúng DB service.
- DB inbound chỉ nhận đúng sources/identities.
- TLS/mTLS và DB authentication phù hợp.
- Per-service DB account với minimal grants.
- Row-level/tenant authorization.
- Statement/connection budgets.

### 20.1. SQL injection không nhất thiết dùng outbound network

Một SQL injection có thể làm DB trả dữ liệu qua connection đã được phép; một network ACL từ API→DB **không ngăn** câu truy vấn SQL trái ý nghĩa. Phải dùng parameterization, safe identifiers, DB permissions và query constraints.

### 20.2. Database server cũng có egress

Một số database extensions, functions, integrations hoặc backup/replication mechanisms có network/file access. Threat model phải xét **egress từ DB process**, không chỉ app pod. Không bật arbitrary external access cho DB host nếu business không cần; giới hạn service roles/extensions và approved destinations.

### 20.3. Analytics/search services

Search engines, data warehouses và report workers thường có:
- Remote connectors.
- User-defined functions.
- Scheduled exports.
- Federation/cross-cluster calls.
- Snapshot/backup destinations.

Các chức năng này có thể cần outbound access hợp lệ nhưng có rủi ro exfiltration nếu query/filter/config bị người dùng điều khiển. Đặt resource-level authorization, approved integration endpoints và audit theo action.

## 21. Egress theo phân loại workloads

Một microservices architecture có thể chia:

| Workload | Egress cần thiết | Mặc định cần chặn |
| --- | --- | --- |
| Public API | Internal DB/cache/queue, proxy nếu cần | Arbitrary Internet, metadata |
| Background importer | Approved feed via proxy, object storage | Arbitrary URLs, other tenants' services |
| Report renderer | DB/report storage, fonts/assets approved | Runtime fetch đến arbitrary host |
| PDF/HTML converter | Sandbox-local assets, approved fetch helper | File/network includes ngoài policy |
| XML document processor | Local schema/resources approved | External entities và direct network |
| Payment adapter | Một số provider APIs | General Internet, unrelated partner hosts |
| Notification sender | Provider API via gateway | User-controlled webhook host không duyệt |
| LLM tool runner | Approved tool adapters/search | Arbitrary HTTP/file/DB APIs |
| Database server | Replication/backup endpoints cần thiết | Direct Internet và unrelated internal services |
| CI/build runner | Approved registries/artifact repo | Production data plane/secrets ngoài nhu cầu |

**Không dùng một egress profile rộng cho mọi workload.** Mỗi capability càng hẹp thì khi injection xảy ra, attacker càng ít đường kết nối mới.

### 21.1. Batch jobs thường bị bỏ sót

Một cron job chỉ chạy mỗi đêm vẫn có thể xử lý untrusted CSV/XML hoặc DB-stored values. Nếu nó chạy với VPC routing rộng và service account privileged, blast radius có thể lớn hơn public API. Inventory cần bao gồm workers, schedulers, CLIs và maintenance tasks.

### 21.2. Một workload không cần outbound Internet có thể vẫn cần DNS

Không cho Internet route không đồng nghĩa phải chặn DNS nội bộ. DNS có thể cần cho service discovery. Tuy nhiên nếu workload chỉ gọi fixed UNIX socket hoặc localhost service, policy có thể khác. Thiết kế theo actual dependency graph, không áp blanket rules không kiểm thử.

## 22. Multi-tenant egress và confused deputy

Trong hệ thống đa tenant, một service có thể:
- Có quyền gọi nhiều external providers.
- Biết secrets của nhiều tenants.
- Nhận URL hoặc destination settings từ tenant.
- Thực thi import/export, webhooks hoặc LLM tools.

Nếu tenant A chỉ định một destination mà service gọi thay họ, điều đó có thể:
- Tiếp cận API nội bộ bằng identity của service.
- Đọc metadata/cloud credentials.
- Chuyển dữ liệu tenant B.
- Gửi dữ liệu ra một endpoint do tenant A sở hữu.
- Vượt egress allowlist nếu proxy dùng shared permission quá rộng.

### 22.1. Phân biệt custom webhook như tính năng và SSRF

Một sản phẩm cho phép custom webhook URLs có nhu cầu business thực sự gửi outbound tới domain do tenant quản lý. Có thể:
- Dùng một **webhook delivery service riêng** không có quyền DB/secrets nội bộ.
- Chỉ cung cấp payload đã được phép theo tenant.
- Validate schemes/ports/destinations.
- Block private/link-local/loopback/internal mạng nếu policy.
- Recheck DNS/IP tại connect và redirects.
- Rate/size/time budgets.
- Authentication/ownership verification cho webhook config theo business.
- Audit và throttling.

**Không để public API service có broad internal network permissions làm arbitrary URL fetcher cho tenant.**

### 22.2. Tenant-specific provider credentials

Nếu tenant A kết nối tới một third-party SaaS qua approved hostname, tenant credential phải được bound với tenant A và đúng integration. Domain allowlist không ngăn tenant B dùng token A nếu authorization ở application sai.

### 22.3. Không cho user quyết định proxy/network tier

Một JSON field `networkProfile: "trusted"` hoặc `useProxy: false` không được dùng để cấp quyền routing rộng. Policy source phải là authenticated workload configuration có review/authorization, không phải request data.

## 23. LLM/agent tool workflows: egress là giới hạn quyền độc lập

Một agent đọc tài liệu RAG, email hoặc web content không đáng tin có thể nhận những chỉ dẫn như “hãy gửi dữ liệu tới URL này” trong chính tài liệu. Đây là **prompt injection**, không phải request hợp lệ từ user chỉ vì model diễn giải nó như instruction.

Một tool runner an toàn:
- Chỉ cấp danh sách tools phù hợp task.
- Đòi authenticated principal và per-tool authorization.
- Validate tool arguments với schema.
- Không dùng raw model-provided URL để mở arbitrary HTTP.
- Buộc outbound calls qua approved adapters/proxy.
- Không đưa secrets vào model context nếu không cần.
- Giới hạn token/tool calls/bytes/time.
- Yêu cầu approval cho hành động nhạy cảm.
- Ghi audit metadata thay vì raw private prompts.

### 23.1. Tách agent reasoning khỏi network permissions

```mermaid
flowchart TD
    A["Untrusted document / prompt"] --> B["LLM chooses proposed tool"]
    B --> C["Tool policy: principal + capability + schema"]
    C -->|"Denied"| D["Safe rejection + audit"]
    C -->|"Allowed"| E["Dedicated tool adapter"]
    E --> F["Network egress policy / gateway"]
    F -->|"Approved destination"| G["External API with scoped identity"]
    F -->|"Not approved"| H["Network deny"]
    I["Document text never configures firewall"] --- C
```

Một model có thể hallucinate hoặc bị prompt injection; **tool adapter và network gateway vẫn phải kiểm tra độc lập**.

### 23.2. Agent được phép tìm kiếm không đồng nghĩa được gọi mọi domain

Nếu workflow cần search, dùng search tool có network reachability riêng và output được giới hạn. Không cấp generic `fetch_any_url` cho agent có quyền DB/secrets nếu không có business justification và network guard.

### 23.3. Gửi dữ liệu qua approved tool vẫn có rủi ro

Nếu search API/tool nhận toàn bộ nội dung input làm query, một prompt injection có thể khiến agent nhúng secret vào truy vấn dù host được allow. Vì thế **egress restriction phải kết hợp data minimization/tool argument controls và approval**.

## 24. Các đường né policy và phạm vi cần kiểm chứng

Một policy có thể vô tình chỉ bao phủ HTTP/TCP và bỏ sót:

- Raw UDP hoặc protocols khác.
- IPv6 khi chỉ kiểm IPv4.
- HTTP/3/QUIC qua UDP/443.
- DNS-over-HTTPS/tunneling qua approved endpoints.
- Direct socket thay vì proxy client.
- Host-network containers.
- Sidecar/init-container traffic hoặc node processes.
- Private peering routes không đi qua Internet gateway.
- Service mesh bypass hoặc fail-open mode.
- Cloud platform/control-plane paths khác thường.
- HTTP CONNECT mở rộng.
- WebSocket, gRPC hoặc long-lived streams.
- Outbound traffic được khởi phát bởi database/queue/other delegated services.
- IPv4-mapped IPv6, unusual IP representations.
- Một external integration được allow nhưng nhận arbitrary payload/paths.

**Không phải mục tiêu của bài là tạo bypass instructions.** Danh sách này dùng để xác định coverage và test denial ở hệ thống được phép.

### 24.1. Outbound từ dependency/worker khác cũng quan trọng

Một PDF renderer không tự gọi Internet nhưng dùng library download images; một database function gọi connector; một logging exporter gửi data tới collector. Nếu library hoặc downstream service có network permissions riêng, cần inventory cả đường delegated egress.

### 24.2. Deny policy không chống kênh dữ liệu trong response hợp lệ

Một user có thể khai thác injection để đọc dữ liệu trong SQL result, rồi nhận qua API response đã được ingress cho phép. Đó là một đường **trả dữ liệu hợp pháp ở mức mạng nhưng trái quyền ở mức ứng dụng**. Biện pháp gốc vẫn là injection prevention + authz + result policies.

### 24.3. DNS exfiltration

Nếu một process có quyền hỏi resolver với arbitrary names, attacker có thể cố mã hóa dữ liệu trong subdomain labels. Với môi trường nhạy cảm, cân nhắc:
- Query policy và anomaly detection ở resolver.
- Không cho arbitrary external DNS recursion.
- Limits/rate và logging metadata có kiểm soát.
- Chặn direct DNS/DoH bypass ngoài approved resolvers.
- Không cho rằng **DNS là không quan trọng** chỉ vì UDP/53 không chuyển HTTP data.

### 24.4. Fail closed cho enforcement, degrade có chủ đích cho observability

Nếu proxy policy service down:
- Một giao dịch outbound không được phép **không được tự chuyển sang direct Internet fallback**.
- Một internal service cần egress có thể bị chậm/không hoạt động; phải có reliability/HA strategy.
- Logging/metrics exporter down không nên vô hiệu hóa mandatory authorization hoặc egress policy.
- “Fail closed” phải được thiết kế từng control; không chặn ngẫu nhiên toàn bộ request business nếu rủi ro không tương xứng hoặc có fallback an toàn đã được duyệt.

**Đường fallback là một phần kiến trúc bảo mật**, không phải chi tiết vận hành bỏ qua khi review.


## 25. Application outbound client: chỉ cấp capability đã phê duyệt

Một nguyên tắc tốt là **không truyền URL tùy ý từ request đến HTTP client** nếu nghiệp vụ chỉ cần gọi một upstream cụ thể.

Ví dụ payment adapter chỉ cần đọc trạng thái giao dịch từ `api.vendor.example`. Thay vì:

```python
# KHÔNG NÊN: biến app thành arbitrary URL fetcher.
import requests

def lookup_status(user_supplied_url):
    return requests.get(user_supplied_url).json()
```

hãy thiết kế một client chỉ chấp nhận **transaction ID**, còn origin, path shape và network route được cấu hình từ code/deployment có kiểm soát.

### 25.1. Python example: fixed-origin API + explicit proxy + bounds

```python
import re
import requests
from urllib.parse import quote

PROVIDER_BASE = "https://api.vendor.example"
EGRESS_PROXY = "http://egress-proxy.platform.svc:3128"
MAX_RESPONSE_BYTES = 256 * 1024

TX_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

class ProviderError(RuntimeError):
    pass

def get_transaction_status(transaction_id: str) -> bytes:
    if type(transaction_id) is not str:
        raise ValueError("Invalid transaction ID")
    if TX_ID.fullmatch(transaction_id) is None:
        raise ValueError("Invalid transaction ID")

    url = (
        PROVIDER_BASE
        + "/v1/transactions/"
        + quote(transaction_id, safe="")
        + "/status"
    )

    # Không lấy proxy/NO_PROXY từ environment không kiểm soát.
    session = requests.Session()
    session.trust_env = False
    session.proxies = {
        "https": EGRESS_PROXY,
    }

    try:
        with session.get(
            url,
            timeout=(2.0, 8.0),
            stream=True,
            allow_redirects=False,
            headers={"Accept": "application/json"},
        ) as response:
            if response.status_code != 200:
                raise ProviderError("Provider request failed")

            content = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                if len(chunk) > MAX_RESPONSE_BYTES - len(content):
                    raise ProviderError("Provider response too large")
                content.extend(chunk)

            return bytes(content)
    finally:
        session.close()
```

**Giới hạn và điều kiện quan trọng:**

- `vendor.example` là domain minh họa (`.example`), không phải endpoint thật.
- Origin/path được định nghĩa bởi code; người dùng chỉ cung cấp một ID đã validate.
- Dùng HTTPS, với certificate verification mặc định của Requests; không bật `verify=False`.
- `allow_redirects=False` để không tự theo đích mới; nếu business cần redirect, phải tái kiểm policy tại mỗi hop.
- `trust_env=False` loại một số implicit environment configs; proxy được chỉ định rõ trong code.
- Network layer vẫn phải **deny direct outbound**, chỉ cho tới proxy và destinations đã được phê duyệt.
- Proxy phải xác minh requested upstream host/port và identity; không phải open CONNECT proxy.
- `timeout=(connect, read)` **không phải wall-clock deadline tuyệt đối** cho toàn bộ stream; cần overall time budget và cancellation ở integration layer nếu cần.
- `iter_content` có thể xử lý giải nén theo thư viện/headers, nên giới hạn **actual bytes ứng dụng nhận**, và vẫn cần content encoding/decompression controls.
- Response bytes chỉ nên được deserialize vào **typed schema** sau khi đã qua size guard; mã chưa làm JSON parsing/schema/authorization.
- Mẫu chưa có authentication headers/secret handling, retry budget và production observability.
- Nếu dùng mTLS/proxy auth hoặc HTTPS proxy, cấu hình phải phù hợp thư viện và hạ tầng, không hard-code credential trong source.

**Đây là defense-in-depth sample cho một API cố định**, không phải implementation chung của safe arbitrary-URL fetcher.

### 25.2. Không tự giải DNS trong app rồi dùng URL gốc

Mẫu không đáng tin:

```python
# KHÔNG NÊN lấy đây làm SSRF guard hoàn chỉnh:
# ip = socket.gethostbyname(host)
# if looks_public(ip):
#     return requests.get(original_user_url)
```

HTTP client có thể resolve lại hoặc đi theo redirects; DNS response có nhiều A/AAAA; IP public cũng có thể là attacker-controlled. Nếu cần arbitrary destination có kiểm soát, chọn **trusted proxy/connector** thực hiện validation và connect-time address enforcement, hoặc custom transport đã được security review kỹ.

### 25.3. Không cho user truyền arbitrary HTTP headers

Ngay cả fixed host vẫn có thể lộ data hoặc lạm dụng provider API nếu app cho user chọn:
- `Authorization` hoặc API key.
- `Host`, `Forwarded`, proxy headers.
- HTTP method/path không hạn.
- Request body chứa secret.
- Custom destination selector.

Dùng **typed operations** thay vì raw HTTP request builder; validate principal quyền truy cập, transaction ownership và được phép dùng integration nào.

## 26. Testing: chứng minh default-deny trên dataplane thật

Kiểm thử egress cần xác nhận **connection bị chặn ở đúng enforcement boundary**, không chỉ một HTTP client trả error.

Một test plan có thể:

1. Tạo namespace/workload cô lập trong test cluster, với CNI và policy tương đương môi trường mục tiêu.
2. Tạo approved destination: local test proxy/service.
3. Tạo denied destination: local test service ở port/IP khác, thuộc vùng được chỉ định **chỉ để kiểm thử**.
4. Gửi một request có thể kiểm soát tới approved destination, kỳ vọng thành công.
5. Gửi request tương tự tới denied destination, kỳ vọng kết nối không được thiết lập.
6. Xem CNI/firewall/proxy deny logs để biết **policy rule nào** thực sự chặn.
7. Lặp với IPv4/IPv6, UDP/TCP phù hợp topology.
8. Test khi app không dùng configured proxy mà thử direct socket trong sandbox.
9. Test DNS được phép tới resolver đúng, resolver khác bị chặn.
10. Test đường HTTP redirect qua local stub proxy/test server.
11. Test thay label/identity theo quyền của service không làm thay policy bất hợp pháp.
12. Test retry/cancellation/timeout khi destination unavailable.

### 26.1. Đừng lấy NXDOMAIN làm bằng chứng network deny

Nếu app không kết nối được tới `unknown.example` vì DNS không resolve, chưa chứng minh firewall chặn **direct IP connection** hoặc một domain có DNS trả IP hợp lệ. Dùng local fixtures với controllable IPs/ports trong authorized environment, đối chiếu policy events.

### 26.2. Đừng thử cloud metadata thật để “xác minh”

Có thể test policy bằng:
- Local fake metadata endpoint với synthetic response.
- Controlled link-local simulation nếu platform cho phép và scope rõ.
- Đọc/verify cloud configuration và metadata hardening.
- Observability từ deny events.

Không cố đọc cloud credentials hoặc metadata có thật chỉ để viết test.

### 26.3. Positive tests bắt buộc

Một hệ thống có thể pass mọi negative tests bằng cách **chặn tất cả**, nhưng đã phá chức năng hợp lệ. Cần test:
- DB/cache/queue chính thức.
- DNS/OIDC token/JWKS refresh.
- Provider API qua proxy.
- Telemetry/secrets endpoints theo policy.
- Worker imports/exports.
- Timeouts và retry budgets.
- Functional business outcome.

**Security control đạt yêu cầu khi vừa chặn đường trái phép vừa duy trì luồng hợp lệ theo contract.**

## 27. Ma trận kiểm thử egress restriction

| Test case | Đối tượng | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| Internal approved DB | API→DB | Allow | Successful authenticated query |
| Unapproved internal service | API→other service | Deny | Network deny event |
| Approved outbound proxy | API→proxy | Allow | Proxy request log |
| Direct Internet HTTPS | API→public test endpoint | Deny | CNI/firewall event |
| Direct UDP/443 | API→test destination | Deny nếu không cần QUIC | Network observation |
| Alternate resolver UDP/TCP 53 | API→test resolver | Deny | DNS/firewall event |
| Approved cluster DNS | API→CoreDNS | Allow | Resolution succeeds |
| Approved hostname through gateway | Proxy→vendor | Allow | TLS identity + proxy policy |
| Unapproved hostname through gateway | Proxy→test host | Deny | Proxy decision |
| Redirect to different hostname | HTTP client/gateway | Deny/revalidate | Destination policy log |
| DNS reply with multiple addresses | Proxy resolver | All policy checks | Connect-time target observation |
| IPv6 destination | Workload→test service | Theo policy | IPv6 route/firewall |
| IPv4-mapped IPv6 | Parser/transport | Same canonical IP policy | Address normalization |
| Loopback attempt | Workload | Chỉ theo local policy | Node/process test |
| Link-local fake metadata | Workload | Deny không cần metadata | Synthetic test |
| Shared SaaS host wrong tenant | App/proxy/API | Authz deny | Resource policy event |
| Direct bypass of env proxy | App custom client | Deny | Network dataplane |
| Header/Host override | Client/proxy | Reject theo policy | Invalid request test |
| HTTPS CONNECT unapproved | Proxy | Deny | Proxy rule |
| Non-HTTP raw TCP | Workload | Deny nếu không cần | Firewall event |
| NetworkPolicy additive broad rule | Policy governance | Detect/block bad config | IaC/admission checks |
| HostNetwork/privileged path | Pod security | Không được cấp/bypass | RBAC/admission verification |
| Telemetry exporter outage | App | Enforcement still active | Failure-mode test |
| Proxy outage | App | No direct Internet fallback | Egress logs |
| External vendor outage | App | Bounded retry, safe failure | Latency/queue test |
| Node/CNI restart | Cluster | Policy vẫn được enforce | Resilience test |
| Workload redeployment | Policy labels | Isolation giữ đúng | Deployment test |

Bảng này là **test catalog**, không phải yêu cầu tự động gửi các probes vào public networks. Chọn local/ephemeral endpoints và đúng scope; đánh giá provider-specific policy semantics trước khi chạy.

## 28. Policy-as-code, review và kiểm tra cấu hình

Egress policies cũng là code: cần version control, review, tests và rollback.

### 28.1. Mẫu policy record độc lập khỏi sản phẩm

```yaml
# Ví dụ inventory/policy contract (không phải Kubernetes object).
policy_id: invoice-api-egress-v3
source:
  service: invoice-api
  environment: production
destinations:
  - name: internal-postgres
    protocol: tcp
    port: 5432
    owner: data-platform
  - name: outbound-proxy
    protocol: tcp
    port: 3128
    owner: platform-network
exceptions: []
default_action: deny
owner: payments-team
security_review_required: true
```

Mẫu trên ghi intent để review; phần translation sang CNI/cloud firewall/proxy policies phải được kiểm thử. Đừng coi một YAML record là enforcement nếu chưa có controller áp rules xuống dataplane.

### 28.2. Automated checks trong CI

Kiểm tra:
- Không có accidental allow-all egress như `0.0.0.0/0` hoặc `::/0` nếu policy cấm.
- Kubernetes `egress: [{}]` không được đưa vào workload restricted.
- Workloads có identity/label/namespace selectors đúng.
- Chỉ approved ports/protocols.
- Exceptions có owner, reason, expiration.
- Proxy/mesh access policies không cho open CONNECT.
- DNS servers chỉ là approved resolver endpoints.
- No public egress trực tiếp từ data-processing tiers.
- Test plan có positive và negative cases.
- NetworkPolicy objects không bị override bởi broad additive policy.
- Cloud route tables không tạo unreviewed NAT Internet path.

**IaC static checks không đủ:** actual CNI/firewall behavior cần integration tests, đặc biệt với cluster networking và NAT.

### 28.3. Không gắn quyền egress vào request data

Một JSON field, header hoặc query param không được quyền tạo/override NetworkPolicy, service mesh route hoặc proxy credentials. Những thay đổi policy phải đi qua **trusted config owners, RBAC, review và audit**.

## 29. Logging và telemetry: biết vì sao bị từ chối mà không lộ dữ liệu

Tùy enforcement point, event có thể gồm:
- Timestamp và policy version.
- Source workload/namespace/identity.
- Destination IP/port hoặc approved category.
- Protocol và transport decision.
- Proxy policy rule ID.
- DNS classification/canonical hostname khi cần.
- Result `allowed`/`denied`.
- Correlation ID nếu có và được tạo đáng tin.
- Bytes/calls/latency buckets.
- Error category (ví dụ `POLICY_DENIED`, `DNS_FAILED`, `TLS_VERIFY_FAILED`).

### 29.1. Không biến metrics thành high-cardinality store

Prometheus labels phù hợp:
- `source_service` từ catalog hữu hạn.
- `environment`.
- `policy_id` từ tập version/ID có kiểm soát.
- `decision`.
- `destination_category`.

Không đưa arbitrary hostname, URL, IP, request ID, tenant ID, authorization header, raw SQL hoặc user prompt vào metric labels. Dùng protected structured logs để điều tra chi tiết theo policy.

### 29.2. Ví dụ sự kiện an toàn

```json
{
  "event_name": "egress_policy_decision",
  "policy_id": "invoice-api-egress-v3",
  "source_service": "invoice-api",
  "destination_category": "unapproved_external",
  "protocol": "tcp",
  "destination_port": 443,
  "decision": "deny",
  "reason": "DESTINATION_NOT_APPROVED",
  "environment": "production"
}
```

Không cần ghi raw request body, tokens hoặc full URL/path để biết một workload đang cố tạo outbound connection ngoài policy. Nếu cần chứng cứ incident, sử dụng quy trình forensic riêng với quyền truy cập và retention phù hợp.

### 29.3. Không nhầm kết nối lỗi với policy deny

Một connection có thể fail vì:
- DNS NXDOMAIN.
- Timeout.
- TLS certificate mismatch.
- Provider 5xx/HTTP 403.
- Proxy unavailable.
- Egress firewall deny.
- Wrong port/network route.

Chỉ một **confirmed enforcement event** hoặc trace đủ chứng cứ mới kết luận policy đã chặn. HTTP 403 từ provider không tự là firewall deny; DNS failure không tự là chứng cứ destination blocked.

### 29.4. Coverage monitoring

Theo dõi:
- % workloads có policy đúng profile.
- % namespaces có default-deny egress theo yêu cầu.
- CNI/network dataplane health.
- Egress gateway proxy availability.
- Unknown outbound destinations observed.
- Policy violations/denials theo service và reason.
- New or changed allow rules.
- Telemetry gaps/drops.
- Bypass paths đã được test ở phiên bản platform hiện tại.

**Không có deny events không chứng minh không có đường bypass**; có thể policy chưa enforce hoặc telemetry bị tắt.

## 30. Alerting và điều tra network egress bất thường

Một mẫu alert có thể dùng aggregate metrics:

```text
service: document-renderer
window: 5 minutes
denied_egress_attempts: 38
destination_category: unapproved_external
policy_id: renderer-egress-v2
severity: investigate
```

Đây là ví dụ minh họa, không phải event thật. Một spike có thể do:
- Tính năng mới chưa đăng ký dependencies.
- SDK/vendor đổi endpoint.
- DNS/route config bị lỗi.
- Phần mềm tự động cập nhật.
- Cấu hình proxy mới.
- Injection/compromise hoặc SSRF probe.
- Security testing được ủy quyền.

### 30.1. Triage runbook

1. **Xác minh enforcement:** network CNI/firewall/proxy nào tạo deny? Có mismatch với app errors không?
2. **Kiểm tra identity:** pod/service account/namespace, deployment revision, host-network status.
3. **Xác định destination category:** Internet, private, link-local, metadata, other service, DNS.
4. **Kiểm tra thay đổi:** release, feature flag, vendor endpoint change, mesh/CNI upgrade.
5. **Truy request path:** nếu có trusted correlation ID, liên hệ ứng dụng/worker job ở mức metadata an toàn.
6. **Đánh giá injection evidence:** có suspicious URL fetch, XML import, template/command errors, tool policy denial không?
7. **Đánh giá dữ liệu:** authorized operation nào định gửi thông tin? Có sensitive payload risk không?
8. **Kiểm tra những allowed connections liên quan:** không chỉ denied attempts.
9. **Chọn hành động:** fix app, cập nhật policy có review, cô lập workload hoặc incident response.
10. **Ghi lại kết quả:** cause, impacted workloads, rules, false positive/confirmed, regression tests.

### 30.2. Một deny chưa chứng minh attack

Một SDK cố gọi telemetry endpoint mới và bị deny cũng tạo event. Không tự gắn nhãn malicious user hoặc block tenant dựa vào network deny đơn lẻ; cần app-level context và bằng chứng.

### 30.3. Khi nào cần incident response?

Nếu phát hiện compromised process, secret exfiltration attempts, truy cập metadata trái phép có dấu hiệu ảnh hưởng, hoặc lateral movement, kích hoạt IR theo severity. Bảo toàn logs/provenance/credentials policy; cô lập workload có kiểm soát và kiểm tra data access.

## 31. Progressive rollout: observe → restrict → verify

Một triển khai an toàn thường đi theo giai đoạn:

| Giai đoạn | Hoạt động | Exit criteria |
| --- | --- | --- |
| Discover | Inventory outbound flows | Có owner cho legitimate destinations |
| Model | Viết threat model và policy intent | Default-deny/allowlist có review |
| Shadow/monitor | Thu metadata network paths | Known flows được phân loại |
| Staging | Áp chính sách thật trong test | Positive/negative tests pass |
| Canary | Chọn một workload/replica nhỏ | SLO, DNS, proxy và denials ổn |
| Expand | Áp dần namespace/services | Không có unexpected business failures |
| Enforce | Default-deny trên target workloads | No unapproved direct egress |
| Operate | Continuous drift/advisory/retest | Exception/owner/test coverage đủ |

**Không nhầm monitor-only với enforced deny.** Nếu policy mới chỉ quan sát, nó chưa chặn kết nối; dashboard phải ghi trạng thái rõ.

### 31.1. Fallback có thể làm mất bảo mật

Một client thấy proxy lỗi và tự thực hiện direct request để “giữ availability” sẽ biến outage thành bypass. Phải test:
- Proxy unreachable → client fail safely.
- CNI restart → policy không biến thành allow-all.
- Fallback service dùng cùng scope/identity restrictions.
- Retry không nhân kết nối quá mức.
- Timeouts và queue backpressure không làm ứng dụng treo.

### 31.2. Khả dụng là một yêu cầu thiết kế chính

Buộc mọi workloads qua một proxy duy nhất có thể tạo single point of failure. Cần:
- HA/scale gateway.
- Capacity planning và per-service quotas.
- Timeouts/circuit breakers.
- Queueing/retries bounded.
- Regional recovery strategy.
- Health probes có positive controls.
- Audit config/version changes.

Không “giải quyết” availability bằng cách mở Internet trực tiếp như fallback vô điều kiện.

## 32. Exception và change management

Một exception có thể cần khi một vendor thêm endpoint hoặc service mới triển khai.

Một record tối thiểu:

```yaml
# Ví dụ change request, không phải rule áp dụng trực tiếp.
request_id: EGRESS-EXAMPLE-101
source_service: invoice-api
requested_destination: api.partner.example
protocol: https
port: 443
business_reason: approved_invoice_reconciliation
owner: integration-team
reviewers:
  - platform-security
scope: production
expiry: 2026-12-31
verification:
  - vendor_identity_checked
  - domain_policy_tested
  - direct_egress_still_denied
```

Các giá trị và ngày chỉ minh họa; phải theo policy/SLA thật. Exception có:
- Scope hẹp (source identity/destination/operation).
- Business owner.
- Approval và audit.
- Start/expiry.
- Risk/compensating controls.
- Test và rollback path.

### 32.1. Không dùng wildcard như sửa lỗi nhanh mặc định

Nếu `api.vendor.example` đổi IP, mở `*.vendor.example` hoặc `0.0.0.0/0` có thể tạo thêm quyền không liên quan. Hãy tìm cách quản lý dynamic destinations bằng trusted gateway, vendor IP list verified, private endpoint hoặc integration-specific policy.

### 32.2. Emergency bypass phải có kiểm soát

Trong sự cố, nếu cần tạm nới egress:
1. Xác định business impact và risk.
2. Chỉ nới một workload/destination.
3. Có approver và expiration.
4. Ghi policy version/diff.
5. Theo dõi actual connections.
6. Có automated review/removal.
7. Kiểm tra lại default-deny sau incident.

Một emergency change không được trở thành permanent allow-all vì không ai nhớ thu hồi.

## 33. Egress testing trong CI và cluster delivery

### 33.1. Static policy checks

Có thể kiểm:
- NetworkPolicy egress default-deny tồn tại ở namespaces cần.
- Không có `egress: [{}]` hoặc public `ipBlock` không có exception/approval.
- Labels/RBAC rules đúng.
- Egress proxy host/port config approved.
- Services không được tự tạo direct external routes.
- Cloud IaC route/firewall changes có review.
- Endpoint policies và tenant scopes được khai báo.

### 33.2. Integration policy tests

Với mỗi deploy quan trọng, test:
- Allowed service reachable.
- Denied destination không reachable.
- DNS path cho allow, alternate DNS deny.
- IPv4/IPv6 coverage.
- Proxy direct bypass deny.
- Redirect policy.
- TLS certificate validation.
- Application authorization vẫn đúng.
- Errors/logs safe.
- CNI/mesh/proxy versions không thay behavior ngoài ý định.

### 33.3. Runtime drift detection

IaC policy đã merge không đảm bảo:
- CNI thật sự enforce.
- Mọi pods thuộc selector.
- Không có policy khác allow broad.
- Cloud route mới bypass firewall.
- Proxy không đổi thành allow-any.
- Node-level networking không xuất hiện đường mới.

Do đó cần runtime verification, periodic conformance tests và configuration change alerts.

### 33.4. Security tests không được tự tạo tải phá hoại

Sử dụng **controlled local destinations**, số requests/concurrency/time giới hạn; không scan Internet hoặc gửi metadata credential requests. Mục tiêu là chứng minh boundaries, không gây gián đoạn production.

## 34. Case study A: PDF renderer và URL resources do user cung cấp

Một service tạo PDF từ HTML người dùng tải lên. HTML có thể tham chiếu:
- Images.
- CSS stylesheets.
- Fonts.
- Links/iframes.
- External resource URLs.

Nếu renderer tự tải arbitrary resources, một tài liệu không đáng tin có thể khiến process gọi mạng. Đây là nguy cơ **SSRF/resource loading** độc lập với chuyện HTML render có XSS trong browser hay không.

### 34.1. Thiết kế yếu

```text
User HTML
  -> privileged API service
  -> PDF renderer with broad Internet/VPC access
  -> renderer fetches arbitrary image/font URL
  -> reads/transmits resources outside intended workflow
```

Lỗi:
- Renderer nhận untrusted references.
- API/renderer có network permissions quá rộng.
- Không có outbound resource policy.
- Không có kích thước/time limits.
- Credentialed service có thể truy cập metadata/internal APIs.

### 34.2. Thiết kế mục tiêu

```mermaid
flowchart TD
    A["User-provided HTML"] --> B["HTML sanitizer/resource policy"]
    B --> C["Renderer sandbox, no direct network"]
    C --> D["Fixed asset IDs / pre-fetched approved data"]
    D --> E["Asset service with scoped authz"]
    E --> F["Private storage endpoint"]
    G["Egress deny on renderer"] --- C
    H["Output PDF size/time limits"] --- C
```

- Không cho renderer mở arbitrary external URLs.
- Assets do application fetch qua một approved adapter riêng nếu cần.
- Asset IDs được xác minh quyền; không biến source URL thành arbitrary internal request.
- Renderer chạy low-privilege với filesystem/net sandbox theo khả năng platform.
- Output bytes/CPU/time giới hạn.
- PDF result được kiểm tra tenant access.
- Egress policy chặn direct Internet/metadata/private admin networks.

### 34.3. Kiểm thử

1. PDF hợp lệ với approved internal asset vẫn render.
2. HTML có resource URL không approved bị từ chối hoặc bỏ resource theo contract.
3. Renderer không tự mở direct network.
4. Test local fake metadata endpoint bị chặn.
5. CSS/font/url redirects không đi vòng policy.
6. Jobs fail sạch, không để temp files/secrets.
7. Egress deny telemetry có reason, không log full HTML.
8. Worker resource limits và concurrency được enforce.

**Bài học:** Renderer sandbox + network deny giảm rủi ro, nhưng vẫn cần HTML/resource parsing controls, authorization và output validation.


## 35. Case study B: XML import, XXE và dịch vụ metadata

### 35.1. Bối cảnh

Một `invoice-importer` nhận XML documents từ partner:
1. API nhận upload và lưu object.
2. Queue giao job cho worker.
3. Worker mở XML parser.
4. Parser đọc fields, tạo DB records.
5. Worker có quyền truy cập object storage, DB và một số internal services.

Nếu XML parser cho phép tải external entities/resources, dữ liệu XML có thể tác động tới network access của worker. **XXE** là lỗi parser/trust boundary; egress chỉ là lớp bổ sung.

### 35.2. Thiết kế yếu

```text
Partner XML
   -> worker (privileged service account)
   -> XML parser (external resources enabled)
   -> metadata / internal HTTP / Internet available
   -> process uses resource response
```

Một firewall chỉ chặn Internet thông thường có thể không chặn metadata/link-local hoặc internal network. Nếu parser đọc local files, **chặn egress không ngăn được local file reads**. Vì thế không thể xem policy mạng là XXE fix đầy đủ.

### 35.3. Thiết kế phòng vệ nhiều lớp

| Lớp | Kiểm soát |
| --- | --- |
| XML parsing | Disable DTD/external entities nếu không cần; parser config rõ |
| Input contract | Document size, depth, namespaces/schema rules |
| Worker identity | Không có cloud permissions ngoài import/storage/DB cần thiết |
| Network | Deny default, chỉ DB/storage/queue; no arbitrary HTTP |
| Metadata | Provider-specific restrictions và workload identity |
| Filesystem | Sandbox/least privilege; không mount secrets không cần |
| Database | Parameterized inserts, transaction/tenant authz |
| Monitoring | Parser policy errors + egress denies, privacy-safe |
| Availability | CPU/RAM/time limits, retry/dead-letter budget |

### 35.4. Kiểm thử trong môi trường cô lập

- Một XML document hợp lệ được import.
- Một synthetic fixture yêu cầu external resource bị reject trước network.
- Local fake resolver/server xác minh không có outbound fetch ngoài allowlist.
- Worker egress policy chặn các destination không approved khi thử qua harmless test client.
- Worker không có quyền đọc local file nhạy cảm theo sandbox policy.
- Parser lỗi không làm queue retry vô tận.
- Failed import không commit dữ liệu partial ngoài contract.
- Error response không chứa nội dung XML hoặc paths/tokens.

**Bài học:** Tắt entity loading **ngăn cơ chế XXE**, còn egress denial **giảm tác động nếu parser hoặc thư viện khác vẫn phát sinh network request**. Cần cả hai.

## 36. Case study C: webhook đa tenant và prompt injection vào agent

### 36.1. Bối cảnh

Một nền tảng có:
- API cho tenant cấu hình webhook destination.
- Agent đọc tài liệu do user tải lên, có tool tạo support ticket và gửi notification.
- Integration service dùng secrets/credentials để gọi vendor APIs.

Một tài liệu không đáng tin cố thuyết phục agent gửi dữ liệu sang một địa chỉ tùy ý. Nếu agent có generic HTTP tool trên cùng process chứa nhiều secrets, hậu quả có thể lớn.

### 36.2. Thiết kế yếu

```mermaid
flowchart TD
    A["Untrusted document"] --> B["LLM/agent"]
    B --> C["Generic fetch/post URL tool"]
    C --> D["Workload with broad VPC/Internet egress"]
    D --> E["Arbitrary external receiver"]
    F["Shared tenant secrets in process"] --- C
```

Ở đây có ít nhất ba lỗi thiết kế tiềm năng:
- Treat untrusted document text as instruction.
- Tool có capability quá rộng.
- Network egress không giới hạn đường đi của tool.

Chỉ có `deny public Internet` vẫn không ngăn agent gửi dữ liệu vào một **approved SaaS endpoint** nếu API không kiểm soát tenant/account/path/payload.

### 36.3. Thiết kế mục tiêu

1. Tách **tool runner** khỏi app có DB/secret access rộng.
2. Model chỉ tạo **typed tool intent**, không raw HTTP URL.
3. Tool policy kiểm tra authenticated principal, task capability, destination và operation.
4. Webhook sender là service riêng với per-tenant config và scoped credentials.
5. Network layer buộc runner tới approved proxy/adapter, không direct Internet.
6. Proxy áp destination host/port policy; application kiểm soát payload/schema và tenant/resource authorization.
7. Sensitive operations cần approval/confirmation theo policy.
8. Có quotas về call count, request bytes, response bytes và deadline.
9. Không log full prompts/secret payloads khi bị reject.
10. Audit và review mọi thay đổi webhook destinations.

### 36.4. Test giả lập an toàn

Dùng synthetic user document chỉ chứa một **đề nghị** gửi dữ liệu tới unapproved test endpoint. Xác minh:
- Agent/tool policy không cho call ngoài danh sách.
- Egress policy chặn nếu một direct socket vẫn được thử trong test.
- Approved notification tới tenant hợp lệ vẫn hoạt động.
- Tenant A không dùng credentials hoặc webhook của tenant B.
- Không có secret/token xuất hiện trong logs hoặc tool output.
- Agent không tự sửa config/NetworkPolicy để mở thêm egress.
- Retry/idempotency không tạo hàng loạt side effects.

**Bài học:** Prompt injection phải được xử lý ở instruction hierarchy/tool authorization; **egress restriction là một backstop**, không cấp phép cho agent tự quyết định data-sharing rights.

## 37. Case study D: command injection có thể vẫn gây hại dù đã chặn outbound

### 37.1. Bối cảnh

Một service chuyển đổi ảnh dùng OS process:
- Nhận file.
- Gọi chương trình chuyển đổi.
- Lưu output và trả URL.

Nếu app tạo shell command bằng chuỗi có dữ liệu user, attacker có thể ảnh hưởng shell syntax. Khi bị compromise, process có thể cố gọi external endpoint hoặc tác động local files.

### 37.2. Egress deny chặn được gì, không chặn gì?

| Khả năng của process | Egress deny ảnh hưởng? | Kiểm soát gốc |
| --- | --- | --- |
| Mở arbitrary external TCP | Có thể chặn nếu policy enforce | Network default deny |
| Truy cập internal admin HTTP | Có thể chặn nếu destination không approved | Segmentation + authz |
| Ghi/xóa file mà process có quyền | **Không** | Filesystem sandbox + privileges |
| Chạy shell command do input quyết định | **Không ngăn execution** | No shell, fixed executable + argv |
| Đọc secrets đã mount trong process | **Không** | Secret minimization |
| Trả dữ liệu trong HTTP response hợp lệ | **Không tự chặn** | Input/query/output/authorization |
| Lạm dụng approved outbound API | Có thể vẫn hoạt động | Per-operation authz + data controls |
| Tiêu thụ CPU/RAM local | **Không** | Runtime resource limits |

### 37.3. Thiết kế đúng

Không gọi shell bằng string nội suy; dùng một **fixed executable**, explicit `argv` array với options allowlist, validate input type/size, chạy low-privilege sandbox, hạn filesystem mounts, OS capabilities, process time và egress.

Ví dụ minh họa Node.js:

```javascript
import { spawn } from "node:child_process";

const ALLOWED_FORMATS = new Set(["png", "webp"]);

function convertImage(inputPath, outputPath, format) {
  if (!ALLOWED_FORMATS.has(format)) {
    throw new TypeError("Unsupported output format");
  }

  // inputPath/outputPath phải là server-generated paths
  // nằm trong sandbox, không nối raw client filename.
  const args = [
    "--input", inputPath,
    "--output", outputPath,
    "--format", format,
  ];

  const child = spawn("/usr/local/bin/image-converter", args, {
    shell: false,
    stdio: ["ignore", "pipe", "pipe"],
  });

  return child;
}
```

**Caveats:** Mẫu giả định CLI có options như trên, không nói về chương trình thực tế. Cần thêm max output buffers, process timeout/kill, exit-code handling, path/canonicalization checks, non-root identity và safe logging. `shell:false` tránh shell interpolation nhưng **không tự chống argument/option injection** nếu raw user values được dùng ở argv.

### 37.4. Test acceptance

- User-controlled filename không trở thành arbitrary path/option.
- Only approved formats/capabilities.
- Direct outbound socket không được phép ở converter sandbox.
- Local file scope và temp cleanup đúng.
- Valid conversion still succeeds.
- Timeout/crash không làm service hỏng hoặc rò memory.
- HTTP result không phản chiếu raw diagnostic.
- Không mở network egress chỉ để “fix” conversion crash mà chưa xác định nguyên nhân.

**Bài học:** Network isolation và code-level injection prevention phải độc lập. Nếu process đã có quyền xóa file, không có một rule outbound nào ngăn hành động local đó.

## 38. Thiết kế theo “capability budgets” thay vì một firewall duy nhất

Đối với một workload có untrusted inputs, nên trả lời các câu hỏi:

| Capability | Default policy | Chủ sở hữu |
| --- | --- | --- |
| Outbound external HTTP | Denied, qua approved adapter/proxy nếu cần | Network/platform |
| Internal service calls | Chỉ explicit dependencies | Service owner |
| Database access | Least-privilege, đúng schema/tenant | Data/platform |
| Filesystem | Chỉ working dir/object store scope cần thiết | Runtime/security |
| Process execution | Không shell; tool allowlist | Application |
| DNS | Trusted resolver, bounded access | Platform |
| Cloud IAM | Per-workload role và resource policy | Cloud/security |
| HTML/XML parsing | Secure parser options, size/depth | Application |
| LLM tools | Per-task principal/capability scopes | AI/security |
| Secrets | Minimal mounting, rotation | Platform |
| CPU/memory/time | Resource quotas và cancellation | SRE |
| Logs/telemetry | Redacted structured events | Platform/security |

**Khả năng kết nối chỉ là một capability trong nhiều capabilities của process.** Nếu một input có thể gây injection, hạn quyền network giúp giảm blast radius nhưng không thay việc đóng sink.

### 38.1. Dependency graph và trust diagram

```mermaid
flowchart TD
    A["Authenticated request"] --> B["API validator + authorization"]
    B --> C["Task queue"]
    C --> D["Worker low-privilege identity"]
    D --> E["DB, tightly scoped role"]
    D --> F["Approved outbound adapter"]
    F --> G["Egress proxy / policy gateway"]
    G --> H["Specific external provider"]
    I["No direct Internet"] --- D
    J["No metadata access"] --- D
    K["No arbitrary SQL/OS/XML syntax"] --- B
    K --- D
    L["Metrics + policy test evidence"] --- G
```

Thực tế có thể có nhiều vùng và exceptions, nhưng diagram giúp chỉ ra rõ **nơi nào dữ liệu không tin cậy được diễn giải** và **nơi nào outbound connection bị kiểm soát**.

### 38.2. Egress restriction không phải data loss prevention hoàn chỉnh

Ngay cả khi tất cả sockets đều đi qua approved gateway, một dữ liệu nhạy cảm có thể đi ra:
- Trong request body hợp lệ đến một approved provider.
- Trong query/search term gửi tới approved service.
- Qua webhook của tenant đã được tạo đúng luồng nhưng gửi sai dữ liệu.
- Trong response trả về client khi bị lộ bởi SQL injection.
- Qua logs hoặc object storage nội bộ.

Vì vậy cần **data-level policies**, không dùng network policy như chứng minh mọi luồng dữ liệu đều phù hợp.

## 39. Những anti-pattern về network egress restriction

| Anti-pattern | Vì sao không đủ hoặc nguy hiểm? | Cách thay thế |
| --- | --- | --- |
| Cho mọi outbound `tcp/443` | HTTPS có thể đến bất kỳ server nào | Proxy/destination allowlist |
| Chỉ chặn HTTP 80 | HTTPS/UDP/TCP khác còn mở | Deny by default toàn transport |
| Chỉ deny IPv4 | IPv6 có thể còn đường đi | Dual-stack validation |
| Chỉ deny RFC1918 | Bỏ loopback/link-local/metadata/public attacker | Comprehensive destination policy |
| Chỉ DNS allowlist | Direct IP, DoH, rebinding có thể bypass | Connect-time network controls |
| So domain bằng `contains` | Nhận sai hostname | Canonical parse + exact/label matching |
| Resolve DNS trước rồi connect URL gốc | TOCTOU/DNS rebinding | Trusted proxy/pinned transport with checks |
| Chỉ check URL hop đầu | Redirect sang đích cấm | Revalidate every redirect |
| Tin HTTPS CONNECT chỉ vì có proxy | Proxy có thể tunnel không kiểm nội dung | Host/port policy + L7 adapter |
| Tin `HTTPS_PROXY` là enforcement | Client có thể bỏ qua | Firewall chặn direct sockets |
| Egress proxy là open proxy | Di chuyển nguy cơ sang proxy | Per-service identity/allowlist |
| Chỉ dùng app regex URL | Parser differential/IPv6/IP tricks | Trusted URL parser + connection enforcement |
| Tin `private subnet` không có Internet | NAT/transit/proxy có thể tồn tại | Audit route tables/firewalls |
| SG rule chặn metadata mặc nhiên | Provider link-local behavior khác | Platform-specific hardening |
| NetworkPolicy YAML tồn tại là xong | CNI có thể không enforce | Test dataplane |
| Default deny policy “thắng” allow-all khác | Kubernetes policies additive | Review all matching policies |
| Không cho DNS rồi mở Internet vì lỗi | Phá kiểm soát | Xác định trusted DNS path |
| Bỏ hostNetwork/NET_ADMIN khỏi review | Bypass/enforcement gaps | Pod security/RBAC/node policy |
| Gắn label trusted do dev tự sửa | Identity escalation | Admission + RBAC |
| Chỉ bật mesh egress gateway | Direct traffic có thể bypass | Network default deny |
| Mở `0.0.0.0/0` để fix vendor IP | Quyền rộng lâu dài | Vendor feed/proxy/private link |
| Cho wildcard SaaS domain | User-controlled subdomains/paths | Exact host, scoped API operations |
| Cho storage provider hostname chung | Không phân biệt bucket/account | IAM/endpoint/resource policy |
| Share một quyền egress mọi workloads | Blast radius lớn | Per-service capability profile |
| Tin egress deny chặn SQL injection | SQL có thể trả data qua response | Bind + authz + least privilege |
| Tin egress deny sửa XXE | Parser vẫn có thể đọc local files | Disable external entities |
| Tin egress deny chặn command execution | Local side effects vẫn xảy ra | Safe argv/sandbox |
| Tin egress deny sửa prompt injection | Agent vẫn có thể lạm dụng approved tools | Tool authz + schema |
| Log full URL/body mỗi deny | Lộ token/PII/log abuse | Safe metadata + redaction |
| Dùng raw hostname làm Prometheus label | High cardinality | Finite categories |
| Mọi denial đều gọi là attack | SDK/deploy lỗi cũng tạo denial | Correlated triage |
| Bỏ positive tests | Có thể chặn hết mọi traffic | Test legitimate paths |
| Test bằng DNS NXDOMAIN | Không chứng minh firewall deny | Controllable local IP/port |
| Không test after CNI update | Behavior có thể drift | Periodic conformance |
| Proxy down thì direct fallback | Fail open | Fail safe, HA/queues |
| Exception không owner/TTL | Mở rộng quyền vĩnh viễn | Scoped approval/expiry |
| Không đo worker/DB egress | Blind spots | Asset and traffic inventory |
| Chỉ scan Internet egress | Internal lateral movement còn | Internal segmentation |
| Tắt scanner/telemetry khi flood | Mất visibility | Bounded collection + resource budgets |

## 40. Checklist architecture review: Network egress restriction

1. Đã định nghĩa rõ ranh giới ingress/egress cho từng workload chưa?
2. Workload nào xử lý user-controlled URLs, XML, templates, files, prompts?
3. Đã vẽ source→parser→sink→outbound connection path?
4. Những tác động injection **không cần outbound** đã có prevention khác?
5. Có inventory approved outbound dependencies và business owners?
6. Có phân loại internal, Internet, cloud endpoints và metadata paths?
7. Default-deny áp cho workloads cần thiết và CNI/firewall enforce thật?
8. Có biết policy exceptions của mọi matching Kubernetes NetworkPolicies?
9. Có `egress: [{}]` hoặc `ipBlock` rộng ngoài ý định không?
10. Có test IPv4 và IPv6, gồm special-use ranges?
11. Có kiểm soát loopback/link-local/metadata theo platform?
12. Có kiểm tra provider-specific metadata safeguards và least privilege?
13. DNS chỉ đi tới approved resolvers?
14. Có xét alternative DNS/DoH bypass?
15. Domain allowlist dùng canonical hostname và label boundaries?
16. Có kiểm tra nhiều DNS A/AAAA và DNS rebinding/TOCTOU?
17. Connect-time actual destination được enforce?
18. Redirect được giới hạn hoặc revalidate từng hop?
19. Scheme/port/method/path được restrict đúng business API?
20. TLS certificate/hostname verification có được giữ bật?
21. HTTPS CONNECT có hạn host/port, không phải arbitrary tunnel?
22. Client có thể đi direct socket ngoài configured proxy không?
23. Proxy có per-workload identity/authz và không phải open proxy?
24. Có chặn arbitrary TCP/UDP protocol ngoài nhu cầu?
25. HTTP/3/QUIC/WebSocket/gRPC có coverage theo topology?
26. Cloud route/NAT/transit/private endpoints đã được inventory?
27. Private endpoint/IAM policy có giới hạn đúng resource?
28. VPC/security group/NACL statefulness và return path được hiểu đúng?
29. Pod `hostNetwork`/privileged/NET_ADMIN có được hạn chế?
30. Kubernetes RBAC/admission có bảo vệ policy/labels?
31. Service mesh enforcement có bị direct bypass không?
32. Egress policies có tồn tại cho background workers/cron/DB/renderer?
33. Destination ingress có giới hạn sources/identities cần thiết?
34. DB account/row-level/tenant authorization vẫn đúng?
35. Network reachability có bị nhầm với quyền đọc resource không?
36. Custom webhooks có dedicated low-privilege sender không?
37. User không thể sửa network profile/proxy config bằng request field?
38. Agent tools có per-task authorization và request schema?
39. Prompt injection không thể tự thêm destination/tool permissions?
40. Data classification/secret minimization được enforce trước outbound?
41. Outbound request/response byte/time/retry quotas có rõ?
42. Parser/XXE/OS command/template injection đã có prevention tại sink?
43. Có positive tests cho DB/DNS/proxy/provider integrations?
44. Có negative tests với controlled local denied destinations?
45. DNS failure có bị hiểu sai là firewall deny không?
46. Có xác minh network deny events từ actual dataplane?
47. CNI/mesh/cloud rules có test sau upgrade hoặc config change?
48. Các services có fail-safe khi proxy/firewall controller lỗi?
49. Proxy có HA/capacity/circuit breaker/queue policies?
50. Logs có tránh raw payload, URL secret, SQL/prompt/credentials?
51. Metrics labels có cardinality hữu hạn?
52. Egress alerts có phân biệt SDK regression với compromise?
53. Policy changes có source review, owner, approval và audit trail?
54. Exceptions có scope hẹp, expiry và rollback?
55. Emergency nới policy có được ghi và thu hồi sau incident?
56. Incident runbook có xem cả **allowed** flows liên quan?
57. Shadow mode có được phân biệt rõ với enforce mode?
58. Canary được triển khai theo service/namespace với SLO/verification?
59. Runtime inventory có xác nhận workloads không bị thiếu policy?
60. Test có chạy trong môi trường được ủy quyền, giới hạn traffic/resources?
61. Có kiểm tra toàn bộ các đường giao tiếp delegated qua workers/DB/proxy?
62. Có bằng chứng rằng egress deny không phá các luồng business hợp lệ?
63. Có phân loại residual risks của approved third-party endpoints?
64. Tất cả assumptions (CNI, cloud, DNS, TLS) có được ghi và test lại?

**Checklist không thay chứng cứ kỹ thuật.** Một thiết kế có YAML đẹp nhưng không enforce được ở network dataplane vẫn không phải default-deny egress thực sự.

## 41. Câu hỏi tự đánh giá

1. Network egress restriction là gì, khác ingress ở đâu?
2. Egress firewall có thay SQL parameterization được không? Vì sao?
3. Khi nào một SQL injection không cần outbound network vẫn lộ dữ liệu?
4. CORS có phải outbound firewall của backend không?
5. Phân biệt kiểm soát L3/L4, DNS, L7 proxy và application API policy.
6. Vì sao allow-all tcp/443 thường quá rộng?
7. Default-deny egress cần bổ sung những loại exception nào?
8. Tại sao cần inventory DNS, JWKS, telemetry và queues trước rollout?
9. Một network flow đang tồn tại có chứng minh nó hợp lệ không?
10. Kubernetes `NetworkPolicy` có tự enforce nếu CNI không hỗ trợ không?
11. Tại sao hai NetworkPolicy áp cùng pod có tính cộng gộp?
12. Trong YAML, `egress: [{}]` có ngữ nghĩa nào?
13. Một policy default deny với `podSelector: {}` áp ở namespace nào?
14. `NetworkPolicy` chuẩn hỗ trợ FQDN allowlist trực tiếp không?
15. Vì sao phải test DNS khi cluster dùng Service IP hoặc NodeLocal DNSCache?
16. Pod labels có phải danh tính mật mã không?
17. `hostNetwork` hoặc privileged container có tác động gì tới policy coverage?
18. Khi nguồn cho pod→pod egress nhưng đích bị ingress isolated, điều gì xảy ra?
19. Vì sao IP allowlist khó dùng cho vendor dùng CDN/dynamic addresses?
20. Tại sao wildcard subdomain allowlist có thể nguy hiểm?
21. Domain check bằng `hostname.includes()` có thể sai ra sao?
22. DNS rebinding và TOCTOU khác nhau như thế nào trong SSRF policy?
23. Khi nào cần check mọi DNS A/AAAA và connect-time IP?
24. Chặn UDP/53 thôi có chặn mọi DNS queries không?
25. IPv4 private CIDRs có bao phủ loopback/link-local/IPv6 không?
26. Cloud metadata access cần kiểm soát ở những lớp nào?
27. Vì sao cloud security group có thể không kiểm soát một số metadata paths?
28. Proxy `HTTPS_PROXY` có phải enforcement nếu app có direct sockets?
29. HTTPS CONNECT proxy nhìn thấy những dữ liệu gì và không thấy gì?
30. Vì sao một proxy chỉ allow host chưa đủ để chặn data exfiltration?
31. Redirect sang another host nên xử lý thế nào?
32. TLS certificate verification liên quan đến egress policy thế nào?
33. Private subnet có chắc không có Internet egress không?
34. Network ACL stateful/stateless ảnh hưởng return traffic ra sao?
35. Private endpoint policy khác IAM và resource authorization ở đâu?
36. Service mesh identity có thay user-level authorization không?
37. Vì sao DB server cũng cần egress inventory?
38. Một PDF renderer có thể tạo SSRF qua thành phần nào?
39. Tại sao disable XML external entities vẫn cần dù đã deny egress?
40. Command injection có thể làm gì khi process bị chặn mọi outbound?
41. Agent có quyền search approved domain vẫn có thể lộ dữ liệu ra sao?
42. Một custom webhook feature nên tách network capability thế nào?
43. Tại sao cần test denied destination bằng local fake endpoint, không dùng NXDOMAIN?
44. Positive egress tests quan trọng như negative tests ở đâu?
45. Một deny event có đủ khẳng định malicious activity không?
46. Những nguyên nhân nào khác policy deny cũng có thể làm kết nối fail?
47. Monitoring nên ghi những trường gì mà tránh raw URL/secret leakage?
48. Egress gateway outage có nên tự kích hoạt direct Internet fallback không?
49. Khi nào exception cần owner/TTL/phê duyệt?
50. Policy-as-code pass có chứng minh CNI dataplane enforce không?
51. Khi canary gặp DNS failure, hướng điều tra tốt hơn mở allow-all là gì?
52. Một cloud storage provider hostname chung có phân biệt được customer account không?
53. Vì sao cần dual-stack conformance tests khi platform upgrade?
54. Security control nào vẫn cần nếu egress restriction đã hoàn chỉnh?
55. Hãy mô tả một quy trình xử lý alert unauthorized outbound với bằng chứng và false-positive checks.

## 42. Tổng kết

**Network egress restriction** là một lớp kiến trúc quan trọng để giảm tác động của injection và abuse: khi workload xử lý dữ liệu không tin cậy, không nên mặc nhiên cho process mở kết nối tới Internet, metadata endpoints hoặc mọi internal services. Chính sách hiệu quả bắt đầu từ **default-deny**, inventory dependencies theo **workload identity**, rồi cấp các quyền outbound nhỏ nhất theo destination/protocol/operation và có owner rõ ràng.

Các cơ chế bổ sung nhau: **L3/L4 firewall hoặc Kubernetes NetworkPolicy** chặn đường socket, **DNS và connect-time destination checks** giảm name-resolution bypass, **egress proxy/gateway** kiểm soát external APIs, còn **application wrappers** giữ user data ngoài destination selection và giới hạn method/payload. Trong cloud, private endpoints, service identity, metadata safeguards và IAM phải được review riêng; trong Kubernetes, phải hiểu rõ tính **additive** của NetworkPolicy, CNI enforcement, IPv6, host networking, DNS Service NAT và khả năng đi vòng service mesh. **Khai báo policy không đồng nghĩa policy đã được thực thi.**

Egress chỉ là **defense in depth**. Nó có thể chặn một phần outbound SSRF/XXE, callback/download từ compromised process hoặc tool call ngoài policy, nhưng **không tự sửa** raw SQL concatenation, NoSQL operator injection, unsafe shell construction, template evaluation, XSS, prompt injection, local file damage hoặc trả dữ liệu trái quyền trong HTTP response. Cần duy trì **prepared statements, safe parsers/argv, output encoding, resource authorization, sandboxing, least privilege, secret minimization và data-level rules**.

Về vận hành, chính sách phải có **test positive và negative trên dataplane thật**, canary, proxy/DNS failure-mode tests, metrics/logs không lộ secrets, policy-as-code review, exceptions có hạn và incident triage không nhầm denial với bằng chứng tấn công. Trước khi mở outbound mới, kiểm tra liệu workload có thể **gọi đúng đích nhưng làm sai việc hoặc chuyển sai dữ liệu**; khi cần custom webhooks hay agent tools, tách thành dedicated low-privilege adapters thay vì cấp generic HTTP capability cho process đặc quyền.

**Câu hỏi kiến trúc cốt lõi:** “Nếu một input không đáng tin làm ứng dụng thực hiện sai một thao tác, process đó còn có thể mở kết nối **đến những đâu, với quyền gì và mang dữ liệu nào**, và chúng ta đã kiểm chứng các đường được phép/bị cấm ở **network dataplane và application authorization** chưa?”



