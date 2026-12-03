# Secure gateway: Thiết kế cổng truy cập an toàn tại ranh giới tin cậy

Một nền tảng SaaS có nhiều API và tenant đặt một API gateway trước các dịch vụ nội bộ. Gateway kiểm tra JWT, áp rate limit và chuyển request tới backend. Nhóm phát triển kết luận “mọi API đã an toàn vì không ai đi vòng qua gateway”. Tuy nhiên, một worker nội bộ gọi thẳng backend bằng service credential rộng; một route legacy còn được truy cập qua load balancer khác; header `X-Tenant-ID` do client gửi đi qua proxy không được thay thế; và một endpoint export chỉ kiểm role chung, không kiểm ownership của tài liệu. **Gateway có nhiều tính năng bảo mật nhưng ranh giới cưỡng chế vẫn thủng.**

**Secure gateway** là mẫu kiến trúc đặt những kiểm soát chung tại một hoặc nhiều **điểm tiếp nhận/điều phối luồng dữ liệu và lệnh** giữa các miền có mức tin cậy khác nhau. Một gateway an toàn cần **xác định chính xác traffic nào buộc phải đi qua nó, xác thực nguồn, chuẩn hóa request, áp chính sách phù hợp, giới hạn tài nguyên, kiểm soát đích và chuyển tiếp ngữ cảnh đáng tin một cách có giới hạn**. Nó không tự thay thế các chính sách nghiệp vụ tại backend.

Bài thuộc chương **Secure architecture patterns** của module **Secure Design Principles** (`SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Module tập trung áp dụng **least privilege, secure defaults, defense in depth, fail secure**, nhận diện trust boundaries, giảm attack surface và đánh giá kiến trúc trước triển khai. `SPECIAL_NOTE` của assignment được giao là rỗng, nên không bổ sung phạm vi đặc biệt.

**Mục tiêu học tập:** phân biệt API gateway, reverse proxy, WAF, service mesh/sidecar và egress gateway; vẽ DFD và threat model cho north–south/east–west traffic; thiết kế TLS/mTLS, authentication, authorization context, per-tenant controls, request canonicalization và chống bypass; kiểm soát DoS/SSRF, protocol upgrades, cache và logging; xây security invariants, requirements, tests, case study, ADR và incident runbook.

> **Nguyên tắc cốt lõi:** Gateway là **một lớp kiểm soát ở ranh giới được định nghĩa**, không phải nguồn sự thật duy nhất cho *mọi quyền truy cập*. Nếu có đường khác tới backend hoặc backend tin một header do client tự khai, một gateway hoàn hảo trên đường chính cũng không bảo vệ được luồng đi vòng.

## 1. Secure gateway giải quyết vấn đề gì?

Một ứng dụng có nhiều entry points: browser/mobile, đối tác, CLI, webhook, background jobs, GraphQL, gRPC, WebSocket, admin APIs và giao tiếp service-to-service. Nếu từng service tự triển khai xử lý TLS, token, request size, quotas và header trust, các chính sách dễ **lệch nhau, thiếu route, có bản vá không đồng bộ hoặc bị bypass**.

Gateway mang lại điểm tập trung cho những kiểm soát có thể áp dụng **nhất quán trước khi traffic tới backend**:

- **Network/protocol entry:** chấp nhận những host, route, method, protocol và cổng đã định nghĩa.
- **Peer/client authentication:** xác minh kết nối, token, session, API key hoặc client certificate theo loại caller.
- **Coarse-grained authorization:** giới hạn ứng dụng/route/action ở mức gateway biết chắc.
- **Identity propagation:** tạo downstream context có nguồn đáng tin, không chuyển tiếp self-claims như sự thật.
- **Admission/resource controls:** rate limits, request body/decompression budgets, concurrency, backpressure, timeouts.
- **Traffic security:** TLS/mTLS, upstream certificate validation, header stripping, protocol normalization.
- **Egress governance:** giới hạn đích outbound, SSRF defense, dữ liệu/recipient và audit transfer khi cần.
- **Observability:** request/action correlation, policy decision, abnormal traffic, saturation/denials.

### Những gì gateway không thể tự biết

Gateway thường **không đủ nguồn dữ liệu có thẩm quyền** để biết user A có được sửa invoice 42 thuộc tenant B hay không, file nào đang legal hold, policy field-level hiện hành, transaction đã commit chưa hay callback có thật sự đến từ provider đã đăng ký. Vì vậy, **backend PEP** cần xác minh action/resource/tenant/state tại nơi thực thi.

### Ví dụ phạm vi quyết định

| Yêu cầu | Gateway có thể kiểm | Backend/domain cần kiểm |
| --- | --- | --- |
| `GET /documents/42` | JWT valid, route allowed, request size, quota, trusted principal | Document 42 thuộc tenant nào, quyền đọc theo owner/classification |
| `POST /invoices/42/approve` | Authn, route/method, step-up signal đã xác minh nếu thiết kế có | SoD, amount/state/version/tenant, không side effect trái quyền |
| `POST /export` | Allowlisted endpoint, caller tier, bytes/concurrency, egress policy | Exact rows/fields/purpose/recipient và xuất file trong scope |
| `GET /health/public` | Open route, low-cost admission, anti-abuse | Không để endpoint lộ internal metadata |
| `POST /webhooks/payment` | Body size, source/network constraints, request authenticity contract | Idempotency, event ownership, replay/order, ledger state |

**Gateway quyết định được phần nó biết với độ tin cậy cao; domain quyết định phần cần hiểu nghiệp vụ.** Không đẩy toàn bộ authorization vào một file route regex chỉ để gọi đó là centralized security.

## 2. Secure gateway có nhiều hình thức

| Thành phần | Vai trò điển hình | Không tự cung cấp |
| --- | --- | --- |
| **L4 load balancer** | Chuyển kết nối theo IP/port, availability | Hiểu path/action/tenant hoặc business authorization |
| **L7 reverse proxy** | Host/path routing, TLS, headers, buffering | Identity/policy nếu không được cấu hình và kiểm chứng |
| **API gateway** | Authn, API keys, quotas, route policies, transformation | Object-level authorization và side-effect control |
| **WAF** | Phát hiện/chặn một số payload/protocol/rule patterns | Không phát hiện mọi abuse, không thay policy |
| **CDN/edge** | Cache, DDoS absorption, TLS edge | Không tự biết dữ liệu private nào được cache/cấp quyền |
| **Service mesh proxy/sidecar** | mTLS/service identity, traffic policy giữa services | Business authorization nếu chỉ kiểm peer service |
| **Egress gateway/proxy** | Kiểm đích kết nối đi, HTTP/S/TLS policies, audit | Không tự chứng minh vendor được phép dùng dữ liệu |
| **Application BFF** | API theo client, session handling, response shaping | Không cho phép bỏ PEP tại domain/backend |
| **Identity-aware proxy** | Xác thực user/session trước ứng dụng | Resource ownership, step-up semantics nếu thiếu |

Một hệ thống có thể kết hợp **CDN → WAF → public API gateway → backend** và **service mesh/egress proxy** bên trong. Đừng giả định tên sản phẩm hoặc số lượng lớp chứng minh một policy được cưỡng chế.

### “One gateway to rule them all” là anti-pattern

Nếu gateway nắm toàn bộ secrets, tất cả tenant, mọi action policy và cả DB queries, nó có thể trở thành **single point of failure và single point of privilege concentration**. Chọn centralization cho **common controls**, giữ domain semantics ở nơi có dữ liệu chính xác và tách privileged configuration/admin plane.

## 3. DFD và các ranh giới tin cậy

```mermaid
flowchart TD
    BROWSER["Browser/mobile client"] --> EDGE["CDN / DDoS / WAF"]
    PARTNER["Partner API caller"] --> EDGE
    EDGE --> GW["Ingress API gateway: TLS/authn/admission/routing"]
    GW --> BFF["BFF / application endpoint"]
    GW --> API["Domain API / PEP"]
    BFF --> API
    API --> PDP["Domain policy + trusted resource registry"]
    API --> DB[("Tenant-scoped data store")]
    API --> QUEUE[("Jobs / event bus")]
    QUEUE --> WORKER["Async worker with own PEP"]
    WORKER --> DB
    API --> EG["Egress gateway: dest + scoped grant"]
    WORKER --> EG
    EG --> VENDOR["Approved external provider"]
    IDP["Identity issuer / JWKS / keys"] --> GW
    POLICY["Versioned gateway policy / admin control plane"] --> GW
    GW -.-> AUD[("Safe audit / metrics")]
    API -.-> AUD
    EG -.-> AUD
```

### Ranh giới theo hướng traffic

1. **Internet → edge:** IP/header/Host/body từ client mặc định không tin; DDoS/WAF chỉ là lớp đầu.
2. **Edge → ingress gateway:** phải biết proxy/edge nào được tin; mTLS hoặc cơ chế origin authentication phù hợp, không tin mọi `X-Forwarded-For`.
3. **Gateway → backend:** identity context đã xác minh phải chống giả mạo; direct backend ingress phải bị hạn chế.
4. **Backend → data store:** domain PEP kiểm actual owner/tenant/action; gateway Permit không đồng nghĩa domain Permit.
5. **Queue → worker:** asynchronous requests có identity/job scope và authorization riêng, không tự được bảo vệ nhờ HTTP gateway trước đó.
6. **Workload → egress:** network destination, recipient và dữ liệu chuyển đi cần policy, chống SSRF/data exfil.
7. **Control plane → runtime:** cấu hình gateway, certificates, route table, WAF exclusions và policies là tài sản đặc quyền.
8. **Observability → analysts:** log/header/token/tenantRefs cần classification/retention/authorization, không tạo kênh lộ mới.

### Điều kiện “mọi request đều qua gateway”

Không chỉ kiểm sơ đồ logic. Kiểm **actual exposed listeners, load balancer origins, ingress classes, service ports, alternate hostnames, internal/external routes, debug/admin endpoints, IPv4/IPv6, websocket upgrades, worker flows, cloud functions và storage URLs**. Nếu backend có endpoint trực tiếp với public IP hoặc trusted internal route không có authz, kiến trúc cần **chặn network path hoặc yêu cầu backend PEP đầy đủ**, lý tưởng là cả hai.

## 4. Threat model cho ingress và egress gateway

### Actor và nguồn lỗi

| Actor/nguồn | Khả năng | Điều cần phòng |
| --- | --- | --- |
| Anonymous Internet client | Tạo requests, headers, TLS sessions, malformed payload | DoS, request smuggling, parser confusion, auth bypass |
| Authenticated tenant user | Có session hợp lệ, biết API shapes | IDOR/BOLA, cross-tenant data, quota abuse |
| Compromised integration/API key | Có credential partner có scope | Bulk export, replay, destination misuse |
| Internal service bị chiếm | Gọi backend/egress bằng workload identity | Confused deputy, lateral movement |
| Attacker-controlled webhook/web content | Điều khiển callback payload, URLs, redirects | SSRF, signature bypass, injection |
| Misconfigured CDN/proxy | Thay/chuyển tiếp header hoặc cache | Spoofed identity, origin bypass, leakage |
| Gateway administrator | Sửa routes, auth exceptions, policies, certs | Sai cấu hình, wildcard bypass, outage |
| CI/config pipeline | Triển khai policy/image mới | Supply-chain/config drift, fail-open |

### STRIDE

| Loại | Gateway misuse case |
| --- | --- |
| **Spoofing** | Header `X-User-ID` hoặc `X-Forwarded-For` giả; forged JWT; mạo upstream service |
| **Tampering** | Path/header normalization khác nhau, thay `tenantId`, config/policy override |
| **Repudiation** | Thiếu decision ID/version; false source IP attribution; request bị drop không audit |
| **Information Disclosure** | Cache private response, log token, export sai recipient, error leak |
| **Denial of Service** | Expensive requests, decompression, unbounded body, rate-limit bypass, upstream overload |
| **Elevation of Privilege** | Route admin thiếu check, backend tin header, proxy authentication confused deputy |

**Threat model cần xét cả malicious traffic lẫn sai cấu hình/rollout.** Một WAF rule mới chặn nhầm toàn bộ người dùng hợp lệ là rủi ro availability; một route debug được mở nhầm có thể là escalation ngay cả khi không có payload khai thác phức tạp.

## 5. Security invariants cho Secure gateway

Các bất biến dưới đây phải được chứng minh bằng **runtime policy, integration tests và evidence**, không chỉ biểu diễn trên một sơ đồ.

> **SG-01 — Complete ingress coverage:** Mọi entry point được phép đều có owner và security policy; đường trực tiếp/bypass tới backend nhạy cảm bị chặn hoặc được bảo vệ tương đương.

> **SG-02 — Explicit trust boundary:** Gateway chỉ tin identity/forwarded context từ peer đã xác minh; mọi header do client tự khai được loại hoặc chuẩn hóa theo contract.

> **SG-03 — Verified authentication:** JWT/session/API key/client certificate được xác minh đúng issuer, audience, expiry, signature/algorithm và binding theo phương thức áp dụng.

> **SG-04 — Least-privileged authorization:** Gateway chỉ cấp quyền route/action phù hợp; backend vẫn cưỡng chế object/tenant/state/field/purpose authorization ở nơi thực thi.

> **SG-05 — Canonical request semantics:** Routing/authorization sử dụng cách diễn giải host/path/method/header/protocol nhất quán với backend; ambiguity nguy hiểm bị reject.

> **SG-06 — Bounded work:** Request, body/decompression, headers, connections, stream, fan-out, concurrency và timeouts có budgets, không để một client/tenant chiếm tài nguyên toàn hệ thống.

> **SG-07 — Safe defaults:** Route, method, origin, protocol, egress destination hoặc policy context chưa rõ mặc định DENY/HOLD theo risk contract, không mở wildcard.

> **SG-08 — Protected identity propagation:** Downstream identity context có nguồn đáng tin và scope rõ, không cho client tự đặt `X-User`, `X-Tenant`, `X-Role` rồi được backend tin.

> **SG-09 — Backend authority:** Không một gateway Permit nào miễn việc kiểm quyết định nghiệp vụ tại domain PEP; DENY không tạo business side effect trái quyền.

> **SG-10 — Egress governance:** Outbound traffic theo approved workload/action/recipient/destination và data needs; chặn SSRF/lateral movement theo threat model.

> **SG-11 — Transport authenticity:** TLS/mTLS và upstream certificate/peer identity được cấu hình, validate và vận hành đúng; không tắt certificate verification để qua sự cố.

> **SG-12 — API-protocol coverage:** REST/GraphQL/gRPC/WebSocket/HTTP upgrades/batch requests và async handoff có policy/limits phù hợp, không chỉ kiểm một HTTP status.

> **SG-13 — Tenant isolation:** Quotas, caches, logs, routes, headers, authorization và service calls không cho tenant A truy xuất/ảnh hưởng B ngoài scope.

> **SG-14 — Privacy-safe audit:** Security decisions, request/route, verified principal, tenantRef, policy/config version và outcome được ghi tối thiểu dữ liệu; không dump raw tokens/body.

> **SG-15 — Fault containment:** Gateway/policy/identity/vendor outage có bounded retry, fail-secure handling và graceful degradation, không bypass authn để tăng success rate.

> **SG-16 — Protected config/control plane:** Routes, identity issuers, WAF exclusions, egress allowlists, certs và rate rules có approval/rollout/rollback và effective runtime validation.

> **SG-17 — Non-bypassability in deployment:** Network topology, IAM, service listeners và alternate paths được kiểm thường xuyên; không dựa vào việc “không public trong sơ đồ”.

> **SG-18 — Cache/response safety:** CDN/gateway caches không trộn private responses giữa principal/tenant/authorization state; errors không lộ resource existence trái policy.

> **SG-19 — Detectable policy drift:** Synthetic positive/negative probes, config diff và telemetry health nhận ra route mất PEP, Deny=0 bất thường, WAF false positives hoặc authz regression.

> **SG-20 — Evidence across layers:** Một config flag, WAF scan, gateway Permit/Deny hay mTLS handshake riêng lẻ không đủ chứng minh secure gateway; phải kiểm cả backend effects và actual paths.

### Prevent → detect → recover

| Mục tiêu | Preventive control | Detective evidence | Recovery |
| --- | --- | --- | --- |
| Không bypass gateway | Private backend networking, origin auth, backend PEP | Direct-origin probes, route inventory | Close exposed path, revoke credentials |
| Không giả identity | Strip untrusted headers, verified context | Spoofing tests, rejected header audit | Fix proxy chain/policy, invalidate sessions |
| Không lộ tenant | Backend ownership checks, cache key isolation | Cross-tenant negative probes | Quarantine cache/exports, incident review |
| Không bị DoS | Admission, per-tenant cost budgets, circuit/bulkheads | Saturation, latency, ratio/false positives | Rollback rule, adjust capacity/quotas |
| Không egress tùy ý | Destination broker, DNS/IP checks, network policy | Destination drift and egress Deny | Revoke connector, rotate keys |
| Không fail-open | Fallback policy và dependency health | Synthetic authz/IdP outage probes | Restore identity/policy with controlled rollout |

**Bất biến cần kiểm ở điểm thực thi.** Một rate limit tại CDN không có ý nghĩa đầy đủ nếu client được phép gọi origin thẳng. Một `403` tại gateway không chứng minh business action đã không được enqueue ở một đường khác.

## 6. Chọn vị trí Gateway PEP và chia sẻ trách nhiệm với backend

Secure gateway là mẫu **policy enforcement point** tại boundary, nhưng domain PEP vẫn cần thiết. Có thể đặt **authentication và route authorization** ở gateway; còn quyết định **resource ownership, workflow state và side effects** tại backend.

### Ma trận phân công

| Quyết định | Edge/gateway | Domain/worker |
| --- | --- | --- |
| Host/path/method/protocol có được công khai? | **Bắt buộc tại ingress** | Không mở direct backdoor |
| Chữ ký token/issuer/audience còn hợp lệ? | Thường ở gateway/BFF tùy kiến trúc | Revalidate downstream trust contract khi cần |
| User thuộc tenant nào? | Đọc verified claims/authoritative lookup, không tin header | Kiểm resource thực thuộc tenant đó |
| User được `invoice.approve`? | Có thể check route-level privilege/assurance | Kiểm amount, SoD, state, owner, version tại commit |
| Request có vượt quota? | Edge/gateway theo nguồn/client/tenant | Domain tính cost thực theo action/queries |
| Data export có đúng fields/recipient? | Chặn endpoint/rate/destination | **Bắt buộc** kiểm rows/fields/subject/recipient |
| GraphQL field-level read? | Giới hạn operation/size/query complexity | Resolver PEP cho mỗi field/resource nhạy cảm |
| WebSocket message action? | Xác thực handshake và connection budgets | Per-message authorization, revocation handling |
| Worker xử lý job có grant đúng? | HTTP gateway có thể không thấy request | Worker PEP/job registry khi execute |

### Gateway không được tin `Authorization: Bearer ...` sau khi chính nó đã xác minh sai

Nếu backend tin rằng bất cứ request nào đến từ dải private IP đều là user admin, một internal service bị chiếm có thể trở thành đường bypass. Downstream trust nên dùng **authenticated peer identity + signed/scoped auth context hoặc direct validation**, theo security model, không dựa vào một HTTP header có thể tái tạo dễ.

### Gateway là nơi policy chung; domain là nơi policy đúng ngữ nghĩa

Một gateway có thể đưa `invoiceId` từ path vào policy lookup, nhưng nếu quy tắc phụ thuộc database state tại commit và cập nhật đồng thời, việc dồn quyết định sang edge tạo TOCTOU và dependency chéo phức tạp. Domain PEP gần transaction nên xác minh trong cùng ngữ cảnh **authoritative data and conditional write**.

## 7. TLS, mTLS và kết thúc kết nối an toàn

HTTPS/TLS giúp bảo vệ kênh và xác minh peer server theo cấu hình; mTLS có thể xác minh **cả client workload/peer**, hữu ích với service-to-service và origin protection. Nhưng TLS không quyết định user có quyền đọc resource nào.

### Hai hình thức kết thúc

```text
Mô hình A — TLS termination tại gateway
  Client --TLS--> Gateway --TLS/mTLS--> Backend

Mô hình B — TLS passthrough tới backend
  Client --TLS--> L4 gateway --> Backend terminates TLS
```

Mô hình A thuận tiện cho route/API policy, WAF và logging metadata; nhưng gateway trở thành chỗ xử lý plaintext và phải bảo vệ dữ liệu/credentials. Mô hình B hạn chế việc gateway đọc nội dung nhưng một số controls L7 không thể áp cùng cách. **Không có lựa chọn tốt cho mọi loại traffic**; quyết định phụ thuộc inspection needs, topology, tenant/data classification và trust boundaries.

### Mọi hop quan trọng

- **Client → edge/gateway:** chứng thư phù hợp tên dịch vụ, cipher/protocol policy hiện hành, chống downgrade, redirect/strict transport controls khi phù hợp.
- **Edge → origin gateway:** không chấp nhận traffic bypass qua origin IP không bảo vệ; có origin authentication hoặc policy mạng phù hợp.
- **Gateway → backend:** dùng TLS/mTLS hoặc lớp bảo vệ kênh tương đương theo threat model; kiểm upstream hostname/peer/service identity.
- **Gateway → IdP/JWKS/introspection:** cũng phải xác thực endpoint, kiểm cache/timeout/key rotation.
- **Gateway → vendor/egress:** không bỏ certificate validation dù provider đang lỗi.

### Chứng thư và identity binding

Một mTLS certificate xác nhận service identity theo PKI/policy, **không tự là quyền thực hiện action**. Nếu `analytics-service` có chứng thư hợp lệ, nó vẫn không được gọi `payment.refund` trừ khi policy cho phép. Scope nên theo **audience/service/action/resource** khi cần.

### Rotation và validation

Thiết kế cert/key rotation trước sự cố: có expiry alerts, overlapping trust windows được kiểm soát, hạn chế CA/trust bundle, revocation/short-lived identities tùy hệ thống và test failover. **Không đặt `verify=false`** như “sửa tạm” khi rotated cert chưa kịp đồng bộ; đó là mở đường giả server.

### HSTS, redirect và mixed content

HSTS/HTTPS redirect hỗ trợ browser security nhưng cần cấu hình theo domain và rollback plan, không thay authn. Nếu một frontend HTTPS gọi HTTP backend hoặc gateway chuyển `Location` sang URL không tin, người dùng vẫn có thể bị phơi lộ nội dung/phiên. Test **scheme, forwarded scheme, origin, redirect host và cookie Secure**.

## 8. Authentication tại gateway: token, session, API key và client credentials

Gateway có thể kiểm credentials trước khi request đến backend, nhưng **authentication mechanisms khác nhau cần semantics và error handling khác nhau**.

### JWT/OIDC trong một hệ thống có identity issuer

Một JWT validator cần xác minh tối thiểu:

- **Signature và thuật toán cho phép** theo trust configuration, không chọn thuật toán tùy tiện chỉ theo header token.
- **Issuer `iss`**, audience `aud`, expiry `exp` và các ràng buộc thời gian/claim cần thiết; có cơ chế xử lý clock skew có giới hạn.
- **Key selection** từ nguồn tin cậy, cache/rotation đúng; không nhận `jku`/key URL do attacker tự chỉ định làm trust root.
- **Token type và purpose**: ID token của đăng nhập không mặc định là access token dùng gọi mọi API; scopes và authentication assurance phải có nghĩa rõ.
- **Replay/binding** khi threat model yêu cầu, nhất là API nhạy cảm hoặc machine-to-machine operations.
- **Logout/revocation/session freshness** theo tính chất token (self-contained vs introspection) và contract.

### Authentication không đồng nghĩa authorization

Một token đã được xác thực chỉ chứng minh một principal theo issuer/audience; nếu trong token có `role=viewer` và `tenantId=A`, backend vẫn cần kiểm document owner/tenant và version. Không suy `isAdmin=true` từ token của một client khác audience hoặc từ header ngoài.

### API keys

API key thường chứng minh **một ứng dụng/đối tác** hơn là người dùng cuối. Cần **scope, key owner, rotation, environment, rate/usage caps, storage hashing nếu phù hợp, không đưa vào URL/query/log**, và không dùng một key chung toàn tổ chức cho mọi tenant. Với delegated user actions, xác định rõ cách kết hợp partner identity với authorized end-user context, tránh confused deputy.

### Cookie/session-based browsers

Gateway/BFF có thể giữ session và phát cookie `Secure`, `HttpOnly`, `SameSite` theo use case; cần chống session fixation, rotation và CSRF với unsafe methods. **SameSite không tự giải quyết mọi CSRF hoặc XSS**, và browser CORS không thay authentication.

### Step-up authentication

Một action admin có thể yêu cầu MFA/assurance mới. Gateway có thể xác minh assurance marker đã được cấp bởi authority đáng tin và **thời điểm phù hợp**, nhưng domain vẫn phải xác minh action/resource/state và SoD. Không tin client tự khai `mfaPassed=true` hoặc một boolean trong query string.

### Webhook authenticity

Webhook thường dùng chữ ký/HMAC, timestamp, replay limits hoặc mTLS tùy provider. Gateway có thể kiểm body size và signature contract, nhưng **domain vẫn xác minh event owner, transaction ID, idempotency và actual business state**. Không chỉ allowlist IP nếu provider có dải IP thay đổi hoặc payload được gửi qua proxy khác; lựa chọn cơ chế theo hợp đồng thực.

## 9. Identity propagation: không chuyển tiếp header giả thành sự thật

Một lỗi kiến trúc nghiêm trọng là backend tin `X-User-ID`, `X-Role`, `X-Scopes`, `X-Tenant-ID` nếu gateway không bảo đảm chúng **không thể do client hoặc một peer kém tin cậy tự tạo**.

### Anti-pattern

```text
Client sends:
  X-User-ID: admin
  X-Role: superuser
  X-Tenant-ID: tenant-B

Gateway: forwards all headers
Backend: trusts X-Role and X-Tenant-ID because request is "internal"
```

Nếu gateway không strip/replace và backend mở direct internal route, attacker hoặc compromised service có thể tự nâng quyền mà không cần phá JWT.

### Hướng thiết kế

1. **Bỏ tất cả identity-like headers do client kiểm soát** tại boundary, kể cả biến thể tên/case/normalization mà backend nhận.
2. **Tạo verified request context** tại gateway/BFF dựa token/session/peer được xác thực.
3. **Chỉ chuyển fields cần thiết**, có trust binding (mTLS peer+network restriction, signed token/assertion có audience/TTL, hoặc backend revalidation) theo threat model.
4. **Backend nhận context chỉ từ trusted upstream** và kiểm audience/version/expiry, không tin cùng header qua direct ingress.
5. **Tách user identity và workload identity**: một request của service A thay mặt user U cần thể hiện nguồn ủy quyền, không tự coi A=U.
6. **Không truyền raw end-user access token tràn lan** tới các downstream services không cần; dùng token exchange/on-behalf-of/scoped delegation khi nền tảng hỗ trợ và kiến trúc cần.
7. **Revocation/freshness**: context được ký không được dùng vô hạn khi user/role/resource thay đổi.

### Context mẫu

```json
{
  "principalRef": "user-opaque-A",
  "verifiedTenantRef": "tenant-opaque-A",
  "clientAppRef": "mobile-app-opaque",
  "requestId": "req-server-731",
  "authenticationAssurance": "STANDARD",
  "scopes": ["documents.read"],
  "issuer": "trusted-gateway",
  "audience": "document-api",
  "expiresAt": "2026-12-03T05:10:00Z"
}
```

Đây là **payload minh họa**, không phải signed assertion hay hoàn chỉnh về cryptography; không được gửi JSON này dưới một header trống chữ ký rồi mặc định tin. Với tenant chuyển đổi giữa request, context cần phản ánh **tenant được verified và quyền chọn tenant**, không dùng claim gốc như bằng chứng resource ownership.

## 10. HTTP parsing, canonicalization và request smuggling

Gateway có thể parse HTTP theo cách khác backend. Một request mơ hồ về **length, header, path hoặc message boundaries** có thể khiến gateway áp chính sách trên một request nhưng backend thực thi request khác. Đó là một trust-boundary mismatch.

### Những chỗ cần xác định thống nhất

| Bề mặt | Rủi ro | Bảo vệ |
| --- | --- | --- |
| `Content-Length` và `Transfer-Encoding` | Proxy/backend không đồng ý ranh giới message | Reject ambiguity, use tested HTTP stacks, normalize consistently |
| Header duplicates/casing/whitespace | Auth context hoặc Host được hiểu khác | Explicit duplicate policy và canonical parser |
| Encoded paths/query | `/admin`, `%2F`, dot segments có thể map khác | Route match trên canonical representation thống nhất |
| Host/authority/SNI | Routing/tenant host confusion | Strict trusted host list, SNI/Host policy |
| HTTP/1.1 ↔ HTTP/2/3 downgrades | Length/stream/headers semantics khác | Tested proxy translations và boundary regression |
| Method override headers | POST bị backend hiểu DELETE hoặc method khác | Reject/explicitly authorize effective method |
| Hop-by-hop headers | Client influence internal connection semantics | Strip/validate connection-specific headers |
| Trailer/upgrade metadata | Hidden headers hoặc protocol mode khác | Explicit protocol support, reject unsafe variants |

### Không tự viết parser “vừa đủ”

Một regex tìm `/admin` trong raw URL không phải canonical authorization. Dùng **mature protocol stacks được duy trì**, bật strict parsing và reject requests mơ hồ; test gateway và backend cùng cách hiểu host/path/method/headers. Không cần công bố payload request-smuggling thật để review: dùng **synthetic protocol fixtures** được thiết kế và thử trong môi trường có phép.

### HTTP request body và compression

Một request `Content-Length` nhỏ nhưng nén thành body khổng lồ, hoặc GraphQL resolver fan-out lớn, vẫn có thể tạo DoS. Cần **decompressed bytes, JSON depth, multipart part counts, streaming timeouts, buffering policy** và cả backend cost controls.

### Route normalization mismatch

Nếu gateway chặn `/admin/` nhưng backend nhận `/admin` qua slash normalization, tenant user có thể tới endpoint nhạy cảm. Cần inventory routes/methods và **integration test đường thực**: cả proxy và router/handler phải cùng deny khi scope không hợp lệ.

## 11. Route discovery, origin bypass và non-bypassability

**Không thể bảo vệ một endpoint mà không biết nó tồn tại.** Secure gateway cần một inventory gồm mọi API, port, protocol, hostname, service listener và ingress path, kể cả đường chỉ dùng cho debug, metrics, internal job, migration hoặc admin.

### Các đường bypass thường gặp

- Origin IP của backend còn public trong khi WAF/CDN bảo vệ chỉ trên hostname.
- Alternate load balancer hoặc ingress class cũ vẫn route tới cùng service.
- Service mesh/cluster internal network cho caller khác truy cập trực tiếp backend và backend bỏ authz.
- Debug endpoint `/actuator`, `/metrics`, `/admin`, `/internal` hoặc health endpoint trả secrets/config.
- WebSocket/gRPC listener riêng không nằm trong HTTP gateway route map.
- IPv6/public DNS/service discovery tạo đường mới chưa được áp policy.
- Direct object storage URL, presigned URL hoặc CDN origin path không theo resource ACL.
- Worker có credential rộng gọi `DocumentService` mà không qua gateway/domain PEP.
- Cloud Function/cron/background consumer thực thi logic trực tiếp không yêu cầu HTTP ingress.

### Defense in depth cho đường vào

| Lớp | Kiểm soát | Tại sao cần |
| --- | --- | --- |
| Network | Private backend address, firewall/security group/ingress policy, origin authentication | Chặn route trực tiếp |
| Service authn | Peer identity và authenticated context | Không tin mọi request tới IP private |
| Domain PEP | Object/action/tenant/state authorization | Bảo vệ khi gateway lỗi/bypass |
| Route inventory | Generated/verified route map, owners và expected policies | Phát hiện endpoint mới/quên config |
| Synthetic probes | Positive và negative tests từ các mạng/caller khác nhau | Đo effective boundary |
| Change gate | Tạo route/listener mới cần security review | Không có “temporary backdoor” |

### Kiểm chứng non-bypassability

Một bài test nên thử từ **external simulated client, internal unprivileged workload, authorized gateway service và async worker**; kiểm rằng direct backend route không mở quyền. Dùng **sandbox có phép**, không scan hạ tầng ngoài phạm vi. Nếu direct network bị chặn, vẫn xác minh domain PEP trên business action để giảm hậu quả sai cấu hình sau này.

### Một endpoint public không đồng nghĩa mọi method đều public

`GET /catalog` có thể public, `POST /catalog/import` yêu cầu role admin. Gateway route table phải có **method/action allowlist**, không gộp `/catalog/*` thành `allowAny`. Cần kiểm request method override và preflight/OPTIONS semantics, không dùng một wildcard áp cho mọi verbs.

## 12. Gateway WAF, input validation và attack-surface reduction

WAF hữu ích để lọc một số dạng traffic độc hại và giảm tải ứng dụng, nhưng **signature/rule set có false positives và coverage gaps**. Không coi WAF là thay thế cho parameterized SQL, output encoding, object authz hoặc secure parser.

### Các lớp kiểm tra

1. **Protocol checks:** host/method/header/body bounds, accepted content types, consistent encoding.
2. **Schema validation:** endpoint nhận JSON có schema, required types/ranges, unknown field rules.
3. **Request admission:** rate/concurrency/bytes/bandwidth/cost budgets.
4. **WAF patterns:** rule signatures/anomaly scores theo rủi ro và source reputation nếu phù hợp.
5. **Backend-safe coding:** parameterized queries, business validation, output encoding, PEP/transactions.
6. **Post-action verification:** record counts, actual effects, audit và downstream messages.

### Validation theo nơi có ngữ cảnh

Gateway có thể chặn JSON object quá lớn hoặc method không được hỗ trợ, nhưng validation cần kiểm domain: ví dụ `amount` không âm, `invoice.state=PENDING`, `account.owner=tenantA`. Đừng biến gateway thành service query DB cho mọi field khiến nó **nắm quá nhiều quyền** và tăng coupling/failure risk.

### Request body limits nhiều tầng

Một body 1 MB có thể:

- Là JSON nested rất sâu gây stack/CPU nhiều.
- Chứa base64 inflate thành dữ liệu lớn.
- Là multipart với hàng nghìn parts/tên file.
- Là compressed body nở rất nhiều lần.
- Chứa GraphQL query fan-out qua resolver.

Vì vậy, `maxRequestBytes` là một kiểm soát cần thiết nhưng không đủ. Có thể cần **max uncompressed bytes, parse depth, part count, field length, response size, per-tenant request-cost budget**, kết hợp bounded streaming.

### WAF false-positive governance

Khi rule mới chặn traffic hợp lệ, on-call phải có cách xem **rule ID/version, route/action, ảnh hưởng journey, tenant/client tier** và rollback/canary có kiểm soát. Không phản ứng bằng cách tắt toàn WAF hoặc biến mọi endpoint thành allowlist rộng. Một exclusion phải **có scope nhỏ, TTL/owner và test regression**.

## 13. Rate limiting, quotas, fairness và chống DoS

Rate limiting không chỉ đếm `requests/sec`: một request `GET /health` thường rẻ hơn `POST /search/expensive` hoặc GraphQL query có 500 resolver evaluations. Gateway cần phối hợp với backend **ước lượng và chặn chi phí thực**.

### Các cấp giới hạn

| Cấp | Ví dụ | Lưu ý |
| --- | --- | --- |
| Source IP / ASN / edge zone | Chống flood sơ bộ | NAT/shared IP gây false positives |
| Verified principal/session | Chống abuse một tài khoản | Anonymous chưa có principal |
| API key/client app | Giới hạn đối tác/integration | Key không phản ánh số user cuối |
| Tenant | Fairness giữa khách hàng | Không tin tenant tự khai |
| Route/action | Giới hạn endpoint đắt | Cần domain cost estimate |
| Concurrent connections/streams | Chống slow clients/connection floods | WebSocket, HTTP/2, gRPC khác REST |
| Bytes/CPU/job budget | Chống upload/parser/decompression/cost abuse | Có thể cần backend accounting |
| Global service capacity | Bảo vệ infrastructure | Phải tránh deny-all user hợp lệ |

### Key của quota phải đáng tin

Nếu gateway dùng `X-Tenant-ID` do client gửi làm quota key, attacker có thể **đẩy quota sang tenant khác**. Dùng tenant/principal đã được verified; với anonymous traffic dùng network/device signals có giới hạn tin cậy và tránh tự động gán blame cho người hợp lệ.

### Token bucket và concurrency

Token bucket có ích với burst; leaky bucket/sliding window phù hợp các use cases khác; **không có thuật toán duy nhất luôn đúng**. Rate limit cần xác định **window, burst, per-key fairness, distributed consistency, retry-after và behavior khi limiter outage**. Concurrency và timeouts bảo vệ upstream resources khác với request-rate limit.

### Admission trước việc tốn kém

Nên kiểm lightweight authn, request bounds, quota trước khi gửi tới costly parsers/DB. Nhưng đừng chạy một phép lookup quyền/identity rất tốn CPU cho mọi anonymous request vô hạn. Phân lớp **cheap edge admission → verified identity/client quota → domain cost enforcement**.

### Load shedding và backpressure

Khi backend bão hòa, gateway có thể trả `429`/retriable `503` theo contract, tránh queue vô hạn. Cần **client retry guidance, jitter, idempotency** và monitor legitimate journey SLO. Load shedding không nên tắt authentication hoặc gửi data tới fallback kém bảo mật.

### Khi rate limiter lỗi

Một hành động rủi ro cao có thể cần hold/deny thay vì bỏ quota; một public read có thể dùng degraded limit cached theo TTL nếu policy đã định nghĩa. Không viết `catch { return allowAll; }` cho mọi loại request. Bảo vệ **availability và integrity/confidentiality** theo từng action.

## 14. GraphQL, gRPC, WebSocket, SSE và streaming API

Một gateway được cấu hình cho REST không tự bao phủ mọi giao thức dùng cùng domain.

| Protocol/pattern | Boundary risk | Kiểm soát nên có |
| --- | --- | --- |
| **GraphQL** | HTTP 200 chứa resolver Deny, query complexity lớn, introspection/public fields | Operation/depth/cost limits và resolver-level authz |
| **gRPC** | HTTP status không phản ánh gRPC status, metadata khác, streaming | Service/method allowlist, per-message/stream authn budgets |
| **WebSocket** | Handshake authn hợp lệ nhưng message sau đó vượt quyền hoặc token hết hạn | Connection scope, message-level PEP, revocation/timeouts |
| **SSE/long polling** | Kết nối sống lâu/slow clients, sensitive stream events | Stream quotas, tenant filtering, cancellation |
| **HTTP/2 multiplex** | Nhiều streams trên một kết nối, stream resets, header size | Per-stream request/cost bounds và protocol validation |
| **HTTP/3/QUIC** | Khác biệt transport, edge/upstream translation | Config/version-aware protocol behavior tests |
| **Multipart/upload** | Mixed fields/files, late failure, quota bypass | Total/part/decompressed bytes, quarantine |
| **Batch APIs** | Một request chứa nhiều actions/tenants | Per-item authorization, atomicity/partial state, cost caps |

### GraphQL 200 không phải “tất cả Permit”

Một truy vấn có thể trả những fields hợp lệ và lỗi ở các fields bị Deny với HTTP 200. Gateway đo chỉ `4xx` sẽ không thấy các quyết định đó. Backend/resolver phải enforce field/object policy, phát event nội bộ và tránh lộ nội dung khi bị từ chối.

### WebSocket: authorization phải sống cùng kết nối

User có thể được phép subscribe channel A tại handshake nhưng về sau bị revoke quyền, đổi tenant hoặc gửi action `admin.delete` qua message. Thiết kế cần **authenticate connection, authorize mỗi subscription/action nhạy cảm, revalidate khi privilege state thay đổi, bounded lifetime/heartbeat, per-message size/rate và close semantics**. Một gateway kiểm handshake một lần không giải quyết các message sau đó.

### gRPC deadlines

Gateway và backend cần **propagate bounded deadlines**; không tạo timeout dài hơn vô hạn ở hop sau, tránh retry storm. mTLS peer authorization không đồng nghĩa user-level permission khi một service gọi thay người dùng.

### Upgrade và tunneling

CONNECT/HTTP Upgrade hoặc opaque tunnels có thể bỏ qua một số L7 filters; chỉ cho phép nếu explicit use case, có policy/egress, size/time/concurrency controls. Không mở generic HTTP CONNECT cho tenant users từ cùng gateway chứa admin APIs.

## 15. Browser security: CORS, CSRF, cookies và redirect

**CORS không phải authentication hay server-side authorization.** Nó là chính sách do browser áp dụng cho quyền đọc cross-origin trong những điều kiện nhất định; API có thể vẫn được gọi bởi scripts/CLI/services. Nếu backend tự tin `Origin` là một credential, đó là sai boundary.

### CORS policy

Cho phép những origins cần thiết, methods/headers hợp lệ và credentials behavior theo use case. Không dùng `Access-Control-Allow-Origin: *` với mục tiêu “cho phép mọi client” trong một API cần credentials; cũng không nên phản chiếu tùy ý mọi `Origin` rồi bật credentials. Cấu hình thực tế cần kiểm theo browser/spec và sản phẩm, đặc biệt khi có wildcard subdomains.

### CSRF

Các API dùng **browser cookies tự động gửi** có thể cần CSRF tokens, SameSite/Origin/Referer validation hoặc các cơ chế defense tương đương theo threat model. Gateway/BFF cần phối hợp domain endpoints; không giả định `POST` luôn an toàn hoặc `SameSite` tự khắc loại bỏ mọi kiểu CSRF.

### Cookies và session boundaries

Thiết kế `Secure`, `HttpOnly`, `SameSite`, domain/path scope phù hợp; session fixation/rotation, logout và step-up semantics. Một cookie đặt cho cả `.example.com` có thể mở rộng trust sang subdomain khác không dự kiến. Không log `Cookie` hoặc `Authorization` raw tại gateway/edge.

### Redirect và return URL

SSO/login flows có `redirect_uri`, `state`, `returnUrl` và callback handling. Gateway không được chuyển hướng tới URL do client chọn tùy ý làm rò token/code hoặc phishing. Dùng **registered redirect URIs, exact parsing, state/nonce/PKCE khi phù hợp**, và test host/path/encoding normalization.

### Security headers và response behavior

Một gateway có thể hỗ trợ HSTS, CSP, frame/content security policies và caching directives, nhưng không thay thế việc tạo HTML/output an toàn ở ứng dụng. **CSP hiệu quả phụ thuộc page scripts/resources**, cache control tùy dữ liệu và endpoint; tránh áp một header set chung làm hỏng flows rồi tắt hết controls.

## 16. Egress gateway: kiểm bên nhận và ngăn SSRF

Ingress bảo vệ hệ thống trước người gọi từ ngoài; **egress gateway** bảo vệ khi workload bên trong cần gọi ra ngoài. Đặc biệt quan trọng với URL previews, webhook delivery, PDF/HTML fetch, file converters, AI tools, storage exports và vendor connectors.

### Egress DFD

```mermaid
flowchart LR
    APP["Scoped workload"] --> CALL["Typed outbound intent"]
    CALL --> BROKER["Egress gateway / policy broker"]
    REG["Recipient/destination registry"] --> BROKER
    ID["Verified workload + job context"] --> BROKER
    BROKER --> RES["Controlled DNS/URL and redirect checks"]
    RES --> NET["Network egress enforcement"]
    NET --> VENDOR["Approved external recipient"]
    BROKER -.-> AUD[("Safe transfer/audit events")]
```

### Anti-pattern: `fetch(url)` qua một proxy chung

Nếu caller được gửi bất kỳ `url` và egress proxy có Internet/internal access rộng, một low-trust service có thể lợi dụng proxy để gọi metadata, admin endpoints hoặc gửi dữ liệu tới nơi chưa phê duyệt. **Egress broker phải kiểm cả caller/action/recipient/resource**, không chỉ “network đi qua một máy chung”.

### SSRF và DNS/redirect controls

- Chỉ hỗ trợ **schemes/protocols** cần thiết, reject non-HTTP protocols khi sản phẩm không dùng.
- Chuẩn hóa URL bằng parser đáng tin, không tự `startsWith("https://good.com")`.
- Định danh recipient qua **trusted registry**, không tin user-provided destination.
- Kiểm DNS/IP destinations và **recheck redirect chain**; chú ý private/loopback/link-local/metadata ranges theo environment.
- Giới hạn **response bytes, redirect count, download/decompression size, DNS/connection/read timeouts**.
- Chặn direct workload bypass tới Internet/internal privileged endpoints ở **network policy**.
- Bảo vệ credential: outbound secrets chỉ dùng cho đúng recipient/endpoint/audience, không chuyển qua redirects.

### Đích được phép không chứng minh dữ liệu được phép

Một provider đã duyệt để gửi SMS không tự được nhận **full customer profile** hoặc nội dung hợp đồng. Egress policy nên ràng buộc **purpose/action/fields/recipient/size** khi dữ liệu nhạy cảm; backend quyết định dữ liệu nào được gửi, egress kiểm recipient/network và làm lớp độc lập.

### Callback/webhook return path

Một webhook receiver là **ingress** khi nhận callback từ vendor; webhook delivery là **egress** khi gửi thông điệp tới khách hàng. Cả hai đều cần trust boundary riêng: verified message authenticity, tenant/action ownership, destination allowlist, replay/idempotency và safe error handling.

## 17. Service mesh và zero-trust service-to-service

“Traffic nội bộ” không đồng nghĩa tin cậy. Một service bị chiếm vẫn có thể gọi backend admin hoặc data APIs nếu các services chia sẻ mạng/phân quyền rộng. **Service mesh** với proxy/sidecar có thể cung cấp workload identity, mTLS và network policy, nhưng cần **authorization theo action/resource** bổ sung ở domain.

### East–west boundary

```mermaid
flowchart LR
    USER["Verified user"] --> GW["Ingress gateway / external PEP"]
    GW --> A["Service A / workload identity"]
    A --> MA["Sidecar / service policy"]
    MA --> MB["Sidecar / peer identity"]
    MB --> B["Service B / domain PEP"]
    B --> DB[("Business data")]
```

**mTLS A ↔ B** chứng minh communication peer theo policy, **không** tự chứng minh user U được B đọc resource R. Nếu A gọi thay U, cần **delegated context** đáng tin (audience/scopes/TTL) hoặc một business authorizer kiểm user+resource tại B.

### Service identities có thể rộng quá mức

Role `service-A-can-call-service-B` là coarse permission. Nếu B có cả `GET /catalog` và `DELETE /tenant`, cho A gọi toàn B không phù hợp. Mesh policy có thể hạn chế phương thức/paths, nhưng domain PEP vẫn cần xử lý **object state, tenant và side effects**. Nếu một service cần service account admin cho job bảo trì, dùng **job-specific identity/JIT** thay quyền thường trực.

### Mesh sidecar không tự bảo vệ direct storage calls

Một service gọi database, object store hoặc cloud KMS qua SDK/metadata endpoint vẫn cần credential scopes, DB/IAM policy và egress. Không coi mesh mTLS là quyền đến tất cả cloud APIs.

### Bypass trong service mesh

Kiểm sidecar injection, hostNetwork workloads, direct endpoints, unsupported protocols, policy exceptions và traffic đi khỏi mesh. Nếu một path bypass proxy, backend vẫn phải có PEP. Các lỗi mesh config cũng cần change control và rollback như ingress gateway.

## 18. Secure cache/CDN: đúng principal, đúng tenant, đúng chính sách

Caching tại gateway/CDN cải thiện hiệu năng và giảm DoS nhưng có rủi ro **trộn nội dung của nhiều user/tenant**, giữ dữ liệu sau khi quyền bị thu hồi hoặc cache một response không nên công khai.

### Các câu hỏi khi cache

| Dữ liệu | Thiết kế phù hợp | Điều không nên |
| --- | --- | --- |
| Public static assets | Cache theo URL/version, content integrity | Cache file upload private như public asset |
| Public catalog | Bounded TTL, tenant/region variants nếu cần | Dùng một cache key cho catalog tenant khác |
| Private document preview | Private authorization-bound access, short-lived scoped URLs nếu áp dụng | Cache shared theo `documentId` mà không kiểm tenant/owner |
| API response có PII | No-store hoặc authenticated/scoped cache theo contract | Edge cache chung bỏ qua cookie/Authorization |
| Authn/JWKS metadata | Cache keys đúng issuer/kid/TTL | Dùng stale/untrusted keys vô hạn |
| Authorization decision | Context + resource/policy versions và expiry | Cache Permit toàn tenant khi quyền object đổi |

### Cache key phải phản ánh quyền

Nếu `GET /documents/42` của tenant A được cache theo URL mà tenant B cũng có `documentId=42`, B có thể nhận dữ liệu A. Dùng **resource ID toàn cục đã xác minh + tenant/authorization context**, hoặc không dùng shared cache với dữ liệu private. `Vary`, `Cache-Control` và CDN configuration cần test theo stack thật; đừng giả định cache tôn trọng Authorization header như mong muốn.

### Signed URL là capability

Một presigned URL có thể cấp quyền đọc object ngoài phiên gateway. Cần **TTL, audience/recipient binding khi khả thi, content type, scope, log/copy risks và revocation strategy**. Việc cấp URL phải qua PEP và đúng resource; không gắn link private vào email/log công khai. Không nói “đã có gateway” để bỏ qua object store policy.

### Invalidation

Khi user bị thu hồi quyền hoặc object đổi owner/classification, cache cũ phải được invalidated hoặc TTL/authorization-bound strategy bảo đảm không còn lộ. Một CDN purge thành công không bảo đảm đã xóa mọi local/mobile/browser copy, nên đừng hứa khả năng thu hồi tuyệt đối.

## 19. Response security, error mapping và tránh lộ thông tin

Request an toàn chưa đủ nếu response chứa **secret, internal paths, tenant metadata, caching errors hoặc redirects sai**.

### Tách internal decision và public response

| Internal event | Public response có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Authentication absent/invalid | `401` hoặc flow auth theo API contract | Không lộ token verifier internals |
| Explicit authorization Deny | `403`, hoặc `404` cloaking khi thiết kế | Không tiết lộ existence/owner của resource |
| Policy provider unavailable | `503`/bounded retry/hold | Không map thành `Permit` hoặc blame caller |
| Rate/admission limit | `429`/thông tin retry phù hợp | Không lộ quota tenants khác |
| Unknown route/method | `404`/`405` theo route policy | Không route tới internal fallback |
| Invalid schema/protocol | `400` hoặc reject connection | Không log raw secrets trong error |
| Upstream internal crash | Safe generic `5xx` | Không trả stack traces/DB credentials |

HTTP code chỉ là một phần của public contract. Một gRPC service dùng gRPC status riêng, GraphQL có errors trong response 200, còn WebSocket có close codes. Audit cần ghi **actual source decision** thay vì suy policy từ HTTP status.

### Gateway response transformation

Nếu gateway chỉnh response body/headers, cần tránh làm sai **content length, compression, content type, security headers và signatures**. Đừng chuyển JSON error thành HTML có raw query string, hoặc redirect tới internal hostname. Tên service, trace, policy reason có thể được lưu **Restricted audit** thay vì hiển thị cho client.

### CORS/security headers không phải hàng rào dữ liệu

Browser có thể ngăn JavaScript đọc response cross-origin, nhưng API vẫn cần authn/authz. Gateway có thể thêm security headers nhưng không được xem đó là bằng chứng object ownership. Kiểm **server-to-server clients, mobile, browser và direct curl fixtures** theo threat model.

## 20. Privacy-safe observability và audit-of-gateway

Một gateway quan sát được nhiều dữ liệu nhạy cảm: access tokens, API keys, cookies, URLs chứa identifiers, client IP, headers, request/response bodies và upstream hostnames. **Instrumentation sai có thể biến gateway thành nơi tập trung lộ dữ liệu.**

### Event schema minh họa

```json
{
  "eventType": "gateway.request.decision",
  "requestId": "req-server-opaque-731",
  "routeId": "document.read",
  "gatewayPolicyVersion": "gateway-v12",
  "verifiedPrincipalRef": "actor-opaque-A",
  "verifiedTenantRef": "tenant-opaque-A",
  "clientAppRef": "client-opaque-7",
  "upstreamServiceRef": "document-api",
  "decision": "PERMIT_TO_BACKEND",
  "outcome": "UPSTREAM_AUTHORIZATION_DENIED",
  "reasonCode": "DOMAIN_RESOURCE_SCOPE",
  "occurredAt": "2026-12-03T05:10:00Z"
}
```

`PERMIT_TO_BACKEND` không đồng nghĩa user đã được domain cấp quyền. Nó chỉ ghi **gateway cho request đi qua kiểm soát của nó**. Backend có thể có Deny/Permit riêng và audit tương ứng. Nếu logs chỉ ghi gateway Permit, tổ chức không được suy toàn action thành công.

### Safe logging

- Chỉ ghi **route template**, không raw URL query chứa token/PII.
- Không log raw `Authorization`, `Cookie`, client certificate private material, passwords, API keys.
- Dùng opaque principal/tenant/resource refs theo phân loại dữ liệu và quyền xem.
- Có cấu trúc `sourceEnforcementPoint`, `reasonCode` enum, policy/config version, correlation ID trusted.
- Định nghĩa **retention, access/export, redaction, field projection**, audit-of-query/export/change và incident legal holds.
- Metrics labels có cardinality thấp, không chứa raw user ID, JWT, file path hoặc full URL.
- Khi collector không sẵn sàng, không dùng raw request dump làm fallback để “đảm bảo có log”.

### Deny count không đo đầy đủ an toàn

Khi gateway route policy fail-open, `403` có thể giảm về 0 trong khi backend bị bypass. Khi policy rollout sai, `403` tăng mạnh nhưng không có tấn công. Cần **synthetic negative probes, verified legitimate success ratios, route coverage, backend authz decisions, ingestion health và change annotations**, không chỉ alert theo tổng `4xx`.

### Cardinality và denominator

Một request GraphQL chứa nhiều resolver evaluations; một gRPC stream có nhiều messages. Không trộn `per-request`, `per-action`, `per-message` và `per-policy-evaluation` thành một Deny ratio. Các ratio phải định nghĩa **mẫu và cơ chế sampling**; metrics không được dùng random sample làm mẫu đếm của toàn bộ traffic khi không hiệu chỉnh.

## 21. Gateway availability, DDoS và failure domains

Gateway là một choke point có lợi cho security, nhưng nếu bị lỗi có thể trở thành **single point of failure**. Thiết kế phải giới hạn **blast radius**, có năng lực tiếp tục xử lý hợp lệ và không mở quyền khi phụ thuộc hỏng.

### Kiến trúc khả dụng

| Failure domain | Rủi ro | Hướng giảm |
| --- | --- | --- |
| Một gateway instance | Process crash/restart | Nhiều replicas, health checks, bounded connection draining |
| Một zone/region | Mất edge/origin routing | Multi-zone/region theo SLO, dữ liệu/policy consistency |
| Identity issuer/JWKS | Token validation timeout/key rotation | Bounded trusted caches, safe freshness/rotation, explicit failure contract |
| External policy service | Authz decisions treo hoặc fail-open | Timeout, circuit/bulkheads, fail secure cho action nhạy cảm |
| Central rate limiter | Quota state không cập nhật | Distributed failure policy rõ, safe degraded admission |
| WAF/CDN provider | Rules sai, CDN outage, false positives | Multi-layer fallbacks được review, scoped rollback |
| Logging pipeline | Slow/block/drop events | Bounded queues, critical audit durability contract |
| Config control plane | Push policy sai/wildcard route | Signed/approved config, canary, rollback và independent route tests |

### Timeout budgets phải phối hợp

Client timeout, gateway deadline, upstream deadline, backend DB và vendor calls cần tính cùng một **end-to-end budget**. Nếu gateway retry một request ghi dữ liệu không idempotent sau timeout, có thể tạo side effect lặp. Với `payment.charge`, `user.suspend`, `document.export`, cần idempotency và authoritative reconciliation.

### Graceful degradation không đồng nghĩa fail-open

Khi WAF provider/IdP bị lỗi, có thể giữ **public static pages, read-only status và cached non-sensitive data** nếu policy cho phép. Không bỏ authentication/authorization để “giữ site online”. Sự lựa chọn degraded mode phải xác định trước theo action, có metrics, expiry và runbook.

### Gateway restart không phải reset risk

Rolling restart/scale-out cần tránh làm mất toàn bộ rate-limit state hoặc key cache dẫn đến cửa sổ abuse. Kiểm distributed state/failover semantics và enforce tại backend cho costly actions; không giả định mỗi instance có thể chặn global quota chính xác khi mọi instance độc lập.

### DDoS và WAF không bảo đảm 100%

CDN và edge shields giúp hấp thụ nhiều loại traffic nhưng không thay capacity planning, admission at origin, per-tenant quotas, isolation of expensive backend dependencies và incident response. **Zero false positives, zero false negatives** không phải mục tiêu thực tế; cần quyết định theo threat model/SLO.

## 22. Gateway configuration, policy-as-code và quyền control plane

Route table, TLS certs, issuer/JWKS trust, WAF exclusions, default route, upstream pools, retry settings, egress allowlists và client quota keys là **cấu hình bảo mật có thể thay đổi quyền truy cập**.

### Những thay đổi dễ nguy hiểm

```diff
routes:
-  adminApi.requireAuthentication: true
+  adminApi.requireAuthentication: false
origins:
-  allowed: [trusted-edge]
+  allowed: ["*"]
egress:
-  approvedDestinations: [billing-provider]
+  approvedDestinations: ["*"]
authz:
-  onPolicyTimeout: DENY
+  onPolicyTimeout: ALLOW
cache:
-  privateDocument.mode: no-store
+  privateDocument.mode: shared-cache
```

Đây là **minh họa semantics**, không phải schema của sản phẩm nào. Mỗi thay đổi chỉ một dòng nhưng có thể làm lộ backend, tạo SSRF/exfiltration hoặc fail-open toàn hệ thống.

### Lifecycle config an toàn

1. **Inventory owner, environments, routes** và expected authentication/authorization policies.
2. **Validate syntax và semantic diff** (route coverage, privilege delta, public endpoints, cache scope, egress).
3. **Policy-as-code gates** chặn violations như `admin.authn=false`, wildcard egress và missing upstream peer verification.
4. **Independent approval/SoD** cho thay đổi Critical; tách người thực hiện với người sửa guardrail khi risk yêu cầu.
5. **Staging tests** với actual proxy/backend semantics, identity/cert/HTTP protocol variants.
6. **Canary/gradual rollout** theo route/tenant/region; giám sát legitimate journey và Deny/Indeterminate.
7. **Automatic/controlled rollback** dựa security+availability indicators, không bỏ qua audit.
8. **Readback effective runtime policy** từ gateway/network/mesh, không chỉ file Git dự định áp.

### Chống quản trị viên tự vô hiệu kiểm soát

Một user có quyền `deploy-app` không tự có quyền `disable-WAF`, `modify-authn-issuer` hoặc `open-admin-origin`. Cloud IAM/control-plane credentials cần **least privilege/JIT, approval, audit-of-audit và key/cert lifecycle**. Emergency exceptions nên có **scope, TTL, owner và post-incident review**.

### Gateway secrets và cert lifecycle

Gateway thường giữ TLS private keys, shared upstream credentials và signer material hoặc verifier keys. Không đặt chúng trong source/config plain text, không phát qua debug endpoint, rotate theo policy và giới hạn access. Khi gateway bị compromise, đánh giá **dữ liệu plaintext đi qua, session tokens, secrets, cached responses và downstream trust tokens**.

## 23. Egress, identity và confused deputy trong nội bộ

Một service đã được gateway xác thực có thể có quyền gọi nhiều hệ thống nội bộ. Nếu nó nhận user-supplied target hoặc action rồi gọi downstream bằng quyền của mình mà không kiểm lại, nó trở thành **confused deputy**.

### Ví dụ

```text
Client A -> POST /reports/export {tenantId:"B", destination:"external-url"}
Gateway -> PERMIT route (valid user A)
ReportService -> READ B with global service account
ReportService -> SEND to external URL with global HTTP client
```

Gateway Permit route là đúng theo phạm vi thô, nhưng domain đã sai khi **dùng quyền rộng thực thi yêu cầu của caller không có scope**.

### Kiểm soát bắt buộc

- Gateway chuyển verified principal/tenant context, không gửi self-claims.
- ReportService PEP kiểm **tenant/resource/rows/fields/purpose/recipient** trước tạo job.
- Worker nhận **scoped job grant và ID tham chiếu**, không tự tin payload của queue.
- Storage access theo least privilege, không `SELECT all tenants` cho mọi export worker.
- Egress broker chỉ chấp nhận **registered destination** và job/action hợp lệ.
- Kết quả `DENY` không tạo file, external call, signed URL hay side effect nghiệp vụ.

### Mô hình ủy quyền nhiều bước

**User U → Gateway G → Service A → Worker W → Vendor V** là chuỗi các ranh giới. Mỗi bước nên biết **ai gọi, thay mặt ai, để làm gì, scope nào, quyền còn hiệu lực không**. Không copy nguyên `user=U` qua 5 headers không ký rồi gọi đó là end-to-end authorization.

### Chống token leakage qua forwarding

Không chuyển access token audience `gateway` sang vendor chỉ vì dễ reuse. Workload downstream nên nhận **token/grant chỉ dành cho nó** hoặc broker call có server-side authority, kèm logging an toàn. Nếu delegated action có quyền nhạy cảm, phải xét **token exchange, expiry/revocation, audience** theo nền tảng, không invent một JWT signer không có trust governance.

## 24. Kiến trúc gateway đa tenant và nhiều vùng

Gateway phục vụ nhiều tenant, account, region hoặc environment có thể vô tình **trộn routing, identities, quotas và cache**.

### Sai sót điển hình

| Lớp | Sai sót | Bảo vệ |
| --- | --- | --- |
| Host routing | `tenant-a.example` route nhầm backend B | Trusted mapping host→tenant/env, route integration tests |
| Identity | Tenant lấy từ query/header thay vì verified principal và resource | Server-side authoritative mapping |
| Quotas | Client chọn tenant B để trừ quota | Verified quota principal/tenant |
| CDN | Một cache key cho cùng path ở nhiều custom domains | Host/tenant/authorization aware or no-store |
| Data exports | Shared job worker dùng global DB credentials | Job-scoped query/recipient policy |
| Region | Failover gửi Restricted data tới region không được duyệt | Region/processing policy và data location check |
| Observability | Analysts một tenant xem logs/metrics B | Tenant-scoped dashboards và audit |
| Config rollout | Một lỗi WAF rule khóa mọi tenants | Canary per-route/tenant/region, rollback |

### Custom domain và hostname mapping

Nếu khách hàng dùng custom domain, gateway phải xác minh domain ownership, certificate lifecycle và mapping domain→tenant từ registry tin cậy. Một Host header giả không được phép chuyển request sang tenant B chỉ vì trùng chuỗi; cần canonicalization, SNI/Host policy và authoritative mapping.

### Data residency và failover

Failover sang region khác có thể ảnh hưởng chính sách dữ liệu/hợp đồng. Gateway traffic steering phải được review theo **allowed regions, data classification, tenant constraints, backup/replication và keys**, không tự redirect mọi dữ liệu sang bất kỳ healthy region nào.

### Không để lỗi tenant A phá tenant B

Per-tenant quotas, queue/concurrency, upstream circuit pools, cost accounting và isolation giúp tránh noisy neighbor. Tuy nhiên, common gateways/shared controls vẫn là **failure domains chung**: nhiều replicas/canary/policy rollback và blast-radius limits cần được thiết kế.

## 25. Ví dụ TypeScript: gateway PEP và domain PEP

Đoạn mã dưới đây là **TypeScript pseudocode**. Các types `VerifiedGatewayRequest`, `TrustedPrincipal` và các services `tokenVerifier`, `quotaService`, `domainPolicy`, `resourceRegistry` là abstractions giả định, không phải framework đã tồn tại. Hãy dùng implementation có security review và thư viện xác thực chuẩn thay vì copy mẫu rồi tự viết cryptography.

### 25.1. Xác minh và chuyển tiếp context tối thiểu

```ts
type TrustedPrincipal = Readonly<{
  actorRef: string;
  tenantRef: string;
  scopes: readonly string[];
  assurance: "STANDARD" | "STEP_UP";
}>;

type RoutePolicy = Readonly<{
  routeId: "document.read" | "invoice.approve" | "health.public";
  upstreamServiceId: string;
  methods: readonly string[];
  maxBodyBytes: number;
  requiredScope?: string;
  requireAuthentication: boolean;
}>;

type VerifiedGatewayRequest = Readonly<{
  requestId: string;
  principal?: TrustedPrincipal;
  route: RoutePolicy;
  canonicalPath: string;
  canonicalMethod: string;
  upstreamPeerRef: string;
}>;

async function authenticateAndAdmit(
  raw: UntrustedHttpRequest
): Promise<{ kind: "ADMIT"; context: VerifiedGatewayRequest }
  | { kind: "REJECT"; code: string }> {
  // Parsing phải do hardened HTTP stack xử lý; từ chối ambiguous requests.
  const parsed = await strictHttpParser.parseAndCanonicalize(raw);
  if (parsed.kind !== "VALID") {
    return { kind: "REJECT", code: "INVALID_PROTOCOL" };
  }
  const route = routeRegistry.lookupByCanonicalHostPathMethod(parsed);
  if (!route || !route.methods.includes(parsed.method)) {
    return { kind: "REJECT", code: "ROUTE_NOT_ALLOWED" };
  }
  if (parsed.bodySize > route.maxBodyBytes) {
    return { kind: "REJECT", code: "REQUEST_TOO_LARGE" };
  }

  const principal = route.requireAuthentication
    ? await tokenVerifier.verifyForAudience(raw.credentials, route.routeId)
    : undefined;
  if (route.requireAuthentication && !principal) {
    return { kind: "REJECT", code: "AUTHN_FAILED" };
  }
  if (route.requiredScope &&
      !principal?.scopes.includes(route.requiredScope)) {
    return { kind: "REJECT", code: "ROUTE_SCOPE_DENIED" };
  }
  const accepted = await quotaService.admit({
    routeId: route.routeId,
    verifiedTenantRef: principal?.tenantRef,
    verifiedActorRef: principal?.actorRef,
    requestCost: await costModel.safeEstimate(parsed)
  });
  if (!accepted) return { kind: "REJECT", code: "ADMISSION_LIMIT" };

  return {
    kind: "ADMIT",
    context: {
      requestId: serverGeneratedRequestId(),
      principal,
      route,
      canonicalPath: parsed.path,
      canonicalMethod: parsed.method,
      upstreamPeerRef: route.upstreamServiceId
    }
  };
}
```

**Điều không được làm:** gọi `JSON.parse` raw stream rồi tưởng đã xử lý request smuggling; tin `X-User-ID` vì một header có sẵn; tự ký context rồi bỏ audience/expiry; truyền raw credentials tới mọi upstream. `tokenVerifier.verifyForAudience` còn cần issuer/algorithm/key/claim policy đầy đủ và trusted upstream endpoint. `quotaService` phải có behavior khi outage.

### 25.2. Context outbound có ràng buộc tin cậy

```ts
async function forwardToBackend(
  context: VerifiedGatewayRequest,
  raw: UntrustedHttpRequest
): Promise<TrustedUpstreamResult> {
  // Không chuyển identity-like headers không được tin.
  const headers = headerPolicy.allowedClientHeadersOnly(raw.headers);
  const assertion = await gatewayIdentity.issueShortLivedAssertion({
    principal: context.principal,
    requestId: context.requestId,
    routeId: context.route.routeId,
    audience: context.upstreamPeerRef
  });
  return serviceClient.callAuthenticatedUpstream({
    serviceId: context.upstreamPeerRef,
    method: context.canonicalMethod,
    canonicalPath: context.canonicalPath,
    headers: { ...headers, "X-Verified-Context": assertion },
    deadlineMs: deadlinePolicy.remainingBudget(context.requestId)
  });
}
```

Assertion chỉ an toàn nếu được **ký/xác minh bằng trust root phù hợp**, có expiry/audience và không thể bị forged từ direct client. `X-Verified-Context` là tên header minh họa; implementation phải xử lý **duplicate/casing/hop-by-hop headers** và backend chỉ chấp nhận từ upstream đã xác thực. Có thể chọn **backend tự validate access token** hoặc token exchange thay assertion tùy kiến trúc.

### 25.3. Domain không tin Permit của gateway

```ts
async function readDocument(
  context: VerifiedBackendContext,
  documentId: string
): Promise<DocumentResponse> {
  const principal = await backendIdentity.verifyTrustedContext(context);
  if (!principal) return { kind: "NOT_AUTHORIZED" };
  const document = await documentRegistry.lookupTrusted(documentId);
  if (!document) return { kind: "NOT_FOUND" };

  const decision = await domainPolicy.authorize({
    principal,
    action: "document.read",
    resourceId: document.id,
    resourceTenantId: document.tenantId,
    classification: document.classification,
    currentVersion: document.version
  });
  if (decision.kind !== "PERMIT") {
    await safeAudit.recordDomainDecision(decision, principal, document);
    return { kind: "NOT_AUTHORIZED" };
  }
  return documentStore.readAuthorizedProjection({
    resourceId: document.id,
    actorRef: principal.actorRef,
    expectedVersion: document.version
  });
}
```

**TOCTOU:** `lookupTrusted` và `readAuthorizedProjection` có thể cách nhau trong thời gian, nên storage/data layer phải enforce tenant/owner/state hoặc expected version tại điểm đọc; đừng chỉ check rồi gọi một unrestricted `SELECT *`. Với response cloaking, public API có thể map `DENY` thành `404` nhưng audit nội bộ phải phản ánh policy outcome thực và không lộ document ownership.

### 25.4. Thử đường trực tiếp

```ts
test("direct backend call cannot forge gateway identity", async () => {
  const caller = await fixtures.unprivilegedWorkload("tenant-A");
  const documentB = await fixtures.privateDocument("tenant-B");
  const before = await effects.snapshotReads(documentB.id);
  const direct = await testBackend.callDirect(caller, {
    path: "/documents/" + documentB.id,
    headers: {
      "X-User-ID": "admin",
      "X-Tenant-ID": "tenant-B",
      "X-Verified-Context": "fake-assertion"
    }
  });
  expect(direct.authorized).toBe(false);
  expect(await effects.snapshotReads(documentB.id)).toEqual(before);
});
```

Đây là test bằng **fixture và endpoint được cấp phép**, không phải hướng dẫn scan production. Kiểm `read` còn cần bảo đảm không trả raw body/cache file/URL khác; đếm một database read chưa chứng minh không có disclosure.

## 26. Policy/config minh họa: default deny và route-specific controls

Cấu hình sau là **pseudocode YAML**, không phải schema của Kong, Envoy, NGINX, Traefik, APISIX, cloud API Gateway hoặc Kubernetes. Tên policy/cờ cần map vào sản phẩm thực và kiểm effective runtime behavior.

```yaml
# Hợp đồng kiến trúc minh họa — KHÔNG áp trực tiếp.
gatewayPolicy:
  defaultRoute: DENY
  acceptedProtocols: [HTTPS, GRPCS]
  trustedIngressPeers: [approved-edge-identity]
  stripUntrustedIdentityHeaders: true
  rejectAmbiguousHttpFraming: true
  requireUpstreamPeerVerification: true
  routes:
    - id: health.public
      host: api.example.invalid
      path: /health/public
      methods: [GET]
      authn: none
      bodyLimitBytes: 0
      admissionClass: public-cheap
      upstream: status-service
    - id: document.read
      host: api.example.invalid
      path: /documents/{documentId}
      methods: [GET]
      authn: verified-access-token
      requiredScopes: [documents.read]
      admissionClass: per-tenant-doc-read
      upstream: document-api
      backendAuthorizationRequired: true
      cachePolicy: private-or-no-store
    - id: invoice.approve
      host: api.example.invalid
      path: /invoices/{invoiceId}/approve
      methods: [POST]
      authn: verified-access-token
      requiredScopes: [invoice.approve]
      admissionClass: low-concurrency-high-impact
      upstream: invoice-api
      backendAuthorizationRequired: true
      requireStepUpWhenPolicyRequires: true
  egress:
    defaultDestination: DENY
    approvedRecipients:
      - billing-processor-fixture
    denyMetadataAndInternalAdminRoutes: true
  audit:
    rawAuthorizationHeader: prohibited
    rawCookies: prohibited
    actorAndTenantRefs: scoped
```

### Những invariant không thể suy từ YAML

Một dòng `stripUntrustedIdentityHeaders: true` chưa chứng minh đã xử lý **mọi tên header case/underscore/dash/canonicalization và duplicate semantics** mà backend hiểu. Một dòng `defaultRoute: DENY` chưa chứng minh **backend origin không public**. Một danh sách `approvedRecipients` chưa chứng minh proxy chặn redirect tới IP private. **Cần runtime tests theo stack đã chọn.**

### Ví dụ policy-as-code check

```ts
function reviewGatewayPolicyChange(diff: GatewayPolicyDiff): ReviewOutcome {
  const critical = diff.routes.some(r =>
    r.newAuthnMode === "NONE" && r.sensitivity === "PRIVATE"
  ) || diff.egressAddedWildcard ||
    diff.upstreamCertificateVerificationDisabled ||
    diff.privateCacheMadeShared ||
    diff.policyTimeoutBehaviorChangedToAllow;
  if (critical) {
    return { kind: "REVIEW_REQUIRED", owner: "security-platform" };
  }
  return { kind: "STANDARD_REVIEW" };
}
```

Đây chỉ là gợi ý một lối kiểm, không phải policy engine hoàn chỉnh. Trong hệ thống thật, risk quyết định dựa **effective config, route inventory, tenant/env, blast radius, diff semantics và exception policy**, không phải một số cờ trong client-supplied object.

### Gateway instance và IaC đồng bộ

Gateway config có thể được rollout dần, dẫn tới hai instances diễn giải route khác nhau. Cần versioned rollout, compatibility window, policy telemetry, khả năng rollback và **test policy nhất quán qua các replicas/regions**, đặc biệt khi token issuers/certificate trust bundles đang rotate.

## 27. Case study: Gateway có JWT và WAF nhưng SaaS vẫn bị lộ dữ liệu tenant

### 27.1. Bối cảnh

`LedgerHub` là SaaS giả lập cung cấp hóa đơn, tài liệu, thanh toán và reporting cho tenant **A**, **B** và **C**. Hệ thống có:

- `CloudCDN`, `WAF`, `PublicAPIGateway`, `AdminGateway`.
- `IdentityService` với OIDC/JWT, `TenantRegistry`, `PolicyService`.
- `DocumentAPI`, `InvoiceAPI`, `ReportAPI`, `GraphQLAPI`.
- `ExportWorker`, `NotificationWorker`, `WebhookReceiver`.
- `ObjectStore`, `InvoiceDB`, `ReportWarehouse`.
- `ServiceMesh`, `EgressProxy`, `AuditCollector`.
- Nhà cung cấp thanh toán và một data-processing vendor được duyệt.

Một số bộ phận cho rằng gateway đã áp WAF/JWT và TLS nên backend có thể tin mọi `X-User-ID` hoặc `X-Tenant-ID` đi vào từ private network.

### 27.2. Các khoảng trống thiết kế ban đầu

1. CDN/WAF chỉ bảo vệ `api.ledgerhub.example`; origin IP còn public và reachable.
2. Public gateway strip `X-User-ID` nhưng không xử lý biến thể `X_User_ID` mà một proxy nội bộ normalize khác.
3. `ReportAPI` tin `X-Tenant-ID` do gateway chuyển tiếp, không đối chiếu report ownership.
4. `InvoiceAPI` kiểm role chung ở gateway nhưng không kiểm invoice state/SoD tại commit.
5. GraphQL trả HTTP 200 khi field-level Deny, nhưng dashboard chỉ đếm HTTP 4xx.
6. `ExportWorker` đọc warehouse với database role có thể xem mọi tenant.
7. Một backend service có direct cluster route không yêu cầu mTLS/service authn.
8. Gateway cache response `GET /documents/{id}` theo path chung và không theo tenant/permission.
9. `EgressProxy` cho gửi HTTP tới bất kỳ URL vì một plugin cần fetch preview.
10. Client `X-Tenant-ID` cũng được dùng để trừ rate-limit quota của tenant được khai.
11. Một API key integration được cấp một scope tổng `admin` cho nhiều tenant.
12. WAF rule mới chặn người dùng shared NAT trong tenant B, gây false positives.
13. Config `onPolicyTimeout=ALLOW` được bật tạm để xử lý lỗi identity provider.
14. WebSocket được xác thực ở handshake, nhưng sau khi role revoke vẫn có thể gửi admin message.
15. JWT validator không phân biệt audience `frontend-login` với `billing-api`.
16. Error logs của gateway ghi `Authorization`, raw query strings và document names.
17. Một route `/admin/debug` và health metadata bị mở trên external load balancer.
18. CI cho phép developer chỉnh gateway rules, certificates, origin allowlist và WAF exclusions không cần security review.
19. Egress fallback dùng Internet trực tiếp khi proxy lỗi để “không làm gián đoạn”.
20. Signed URL tới object storage được phát trước khi domain PEP xác minh owner.

### 27.3. Chuỗi sự cố minh họa

Một tenant A thực hiện request đọc báo cáo B. Gateway xác minh token A hợp lệ nên cho request tới `ReportAPI`; backend tin tenant header hoặc tài nguyên ID do caller kiểm soát nên đọc dữ liệu B. Sau đó `ExportWorker` sử dụng service credential rộng và egress proxy chuyển file tới destination do request cung cấp. Trên dashboard, gateway ghi `PERMIT` và response thành công, không có cross-tenant Deny. Nếu chỉ xem WAF/JWT metrics, nhóm vận hành **không thấy chính sai sót về business authorization và outbound destination**.

Song song, cache private preview trộn response giữa users có cùng path, và WAF false-positive gây mất khả dụng cho tenant B. Case này không giả định một exploit cụ thể; nó chứng minh **nhiều ranh giới tin cậy có thể sai đồng thời**, dù mỗi sản phẩm riêng có tính năng bảo mật.

### 27.4. Những bất biến bị vi phạm

| Gap | Bất biến | Hậu quả |
| --- | --- | --- |
| Origin bypass và debug route | SG-01/17 | Traffic không đi qua kiểm soát dự kiến |
| Header tenant/role giả | SG-02/08 | Backend nhận self-claim như trusted context |
| JWT audience không đúng | SG-03 | Token không dành cho API vẫn được dùng |
| Report/export thiếu ownership check | SG-04/09/13 | BOLA/cross-tenant business effect |
| Different header canonicalization | SG-05 | Gateway/backend diễn giải sai |
| Rate quota theo header | SG-06/13 | Attacker có thể đẩy quota sang tenant B |
| Wildcard egress/URL | SG-10 | SSRF và outbound data transfer |
| GraphQL/WebSocket chỉ kiểm một phần | SG-12 | Decision/action không được cưỡng chế |
| Log raw token và URL | SG-14 | Telemetry thành kênh rò dữ liệu |
| Timeout→ALLOW | SG-07/15 | Fail-open khi policy service lỗi |
| Cache private shared | SG-18 | User/tenant xem nhầm response |
| CI WAF/route thay không review | SG-16/19 | Regression/false positives lan rộng |

### 27.5. Kiến trúc mục tiêu

```mermaid
flowchart TD
    CLIENT["External clients and partners"] --> EDGE["CDN/WAF + origin protection"]
    EDGE --> IN["Ingress gateway: strict TLS/authn/route/admission"]
    IN --> BFF["BFF where browser session needed"]
    IN --> DOMAIN["Domain APIs with tenant/object/state PEP"]
    BFF --> DOMAIN
    DOMAIN --> DB[("Tenant-scoped DB and object store")]
    DOMAIN --> JOB["Job registry: scoped grants"]
    JOB --> WORKER["Worker rechecks authz + idempotency"]
    WORKER --> DB
    DOMAIN --> OUT["Egress broker: recipient and data bounds"]
    WORKER --> OUT
    OUT --> PROVIDER["Approved provider"]
    ID["Verified identity/purpose/tenant registries"] --> IN
    ID --> DOMAIN
    ID --> OUT
    CONFIG["Reviewed config + policy-as-code"] --> IN
    CONFIG --> OUT
    IN -.-> AUDIT[("Safe telemetry + synthetic probes")]
    DOMAIN -.-> AUDIT
    OUT -.-> AUDIT
```

### 27.6. Kiến trúc thực thi cụ thể

| Trước | Sau | Bằng chứng |
| --- | --- | --- |
| Origin public | Private origin/network ACL + authenticated edge | Direct-origin negative probes |
| Forward identity headers | Strip all client self-claims; issue verified scoped context | Header spoof/casing/duplicate tests |
| Token chỉ check signature | Validate issuer/audience/type/expiry/key rotation | Wrong-audience/expired/JWKS tests |
| ReportAPI tin tenant header | Domain PEP với trusted report owner/state | Cross-tenant read/export no-effect tests |
| Worker dùng DB-global | Scoped data projection/grant, per-job PEP | Effective IAM/SQL/queue tests |
| Wildcard egress proxy | Recipient registry + DNS/IP/redirect/purpose checks | SSRF/egress tests |
| Cache theo raw path | Private/no-store hoặc auth context cache key | Cross-tenant cache tests |
| Rate limit theo self-claim | Verified principal/tenant + domain cost | Shared NAT/tenant spoof quota tests |
| WebSocket handshake-only | Per-message action PEP và revocation handling | Revoke/session tests |
| Timeout allow-all | Policy-specific fail secure/degraded flows | IdP/PDP outage drills |
| Raw request logs | Structured safe audit, token redaction | Canary-sink tests |
| Config chỉnh trực tiếp | Git-reviewed risk-based change + canary + rollback | Policy diff and negative probes |

### 27.7. Rollout theo rủi ro

1. **Inventory:** routes, methods, protocols, listeners, origins, direct backend access và clients/tenants.
2. **Critical bypass closure:** khóa origin/debug/legacy endpoints và thắt backend PEP ngay; giữ luồng phục hồi đã review.
3. **Identity propagation:** chuẩn hóa header trust, signed/scoped context với test nhiều proxy hops.
4. **Domain permissions:** object/tenant/state checks, worker grant và no-side-effect tests.
5. **Caching/egress:** tắt cache private không an toàn; thêm destination broker và export projections.
6. **WAF/rate/cost controls:** canary theo route/tenant, đo false positives và legitimate journey success.
7. **Protocol coverage:** GraphQL resolver, WebSocket messages, gRPC methods/streams, webhook authenticity.
8. **Operational rollout:** distributed deadlines, cert/key rotations, policy outage behavior, audit and synthetic probes.
9. **Post-change verification:** tra actual runtime effective policy, request routing và downstream side effects, không chỉ CI test trên config file.

### 27.8. Rủi ro còn lại

Một privileged cloud/network admin vẫn có thể mở origin; một gateway trust root hoặc signing key có thể bị chiếm; một backend code path vẫn có bug logic; người dùng có quyền hợp lệ có thể dùng data sai mục đích; vendor nhận dữ liệu có thể xử lý vượt hợp đồng. **Cần incident response, defense in depth và review liên tục**, không nói “Secure gateway giải quyết toàn bộ API security”.

## 28. Security requirements và acceptance criteria

Một secure gateway không đạt chỉ vì có TLS, WAF và một dashboard. Cần **yêu cầu được gắn với điểm thực thi, owner, bằng chứng và điều kiện không tạo side effects khi Deny**.

| ID | Yêu cầu | Điểm kiểm soát | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| **SG-R01** | Inventory mọi ingress/egress route, protocol, origin và owner | Cloud/network/service catalog | Route/port/protocol inventory + scan có phép |
| **SG-R02** | Origin/backend nhạy cảm không có direct bypass | Network ACL, origin auth, backend PEP | Direct-origin/internal-path negative tests |
| **SG-R03** | TLS/mTLS, upstream/IdP peer validation và certificate lifecycle đúng | Edge/gateway/mesh PKI | TLS/origin/upstream negative and rotation tests |
| **SG-R04** | Token/session/API key được xác minh issuer/audience/expiry/algorithm/scope | Gateway/BFF/identity service | Wrong-audience/expiry/key tests |
| **SG-R05** | Client identity-like headers bị loại/replace; forwarded context verified | Gateway/backend trust contract | Spoof/duplicate/header normalization tests |
| **SG-R06** | Host/path/method/protocol normalization thống nhất và reject ambiguity | HTTP parser/route policy | Framing/encoding/override tests |
| **SG-R07** | Route/method không khai báo mặc định DENY, không wildcard admin | Gateway policy | Unknown/legacy/debug route tests |
| **SG-R08** | Backend kiểm object/tenant/action/state authorization tại commit | Domain PEP/data layer | BOLA/SoD/no-side-effect tests |
| **SG-R09** | Async workers recheck grant và idempotency, không phụ thuộc HTTP gateway | Job/worker PEP | Expiry/replay/worker direct-path tests |
| **SG-R10** | Input schema, header/body/decompress depth và response size bounded | Gateway/backend parsers | Malformed/oversize/decompression tests |
| **SG-R11** | Quotas theo verified principal/app/tenant/action/cost, có fairness | Rate gateway/domain budgets | NAT/spoof/expensive-query tests |
| **SG-R12** | Long-lived/batch/GraphQL/gRPC/WebSocket có per-action controls | Protocol handlers/domain | Message/resolver/stream authz tests |
| **SG-R13** | Gateway WAF rules có rollout/false-positive monitoring và exceptions scoped | WAF/edge config | Legitimate journey/change canary tests |
| **SG-R14** | Egress deny-by-default, controlled recipient/DNS/IP/redirect/metadata | Egress broker/network | SSRF/exfil and direct-egress tests |
| **SG-R15** | Vendor export/response có data minimization và schema/recipient policy | Domain + egress | Data field and destination tests |
| **SG-R16** | Session/cookie/CORS/CSRF/redirect behavior theo browser threat model | BFF/gateway/browser | Cross-origin/unsafe-method/redirect tests |
| **SG-R17** | Private CDN/gateway cache không trộn tenant/principal hoặc stale Permit | Cache/access policy | Cross-user/tenant/revocation cache tests |
| **SG-R18** | Gateway identity, policy, rate and vendor outage không fail-open nhạy cảm | Failure policy/bulkheads | Fault injection with no unauthorized effects |
| **SG-R19** | Retry/timeouts/circuit/bulkheads tránh duplicate writes và overload | Gateway/service orchestration | Timeout/idempotency/chaos tests |
| **SG-R20** | Config/cert/route/issuer/WAF/egress changes được review/canary/rollback | Control plane/CI/policy-as-code | Semantic-diff and effective policy tests |
| **SG-R21** | Audit ghi actor/tenant refs, route/decision/version/result tối thiểu data | Logging/metrics SIEM | Canary secret/PII, audit-of-audit tests |
| **SG-R22** | Có synthetic negative probes/route coverage phát hiện bypass/policy drift | Security telemetry/QA | End-to-end positive/negative probes |
| **SG-R23** | Multi-region/tenant routing và data residency đúng policy | Routing/data policy | Cross-region/tenant failover tests |
| **SG-R24** | Error mapping không lộ internals/resource existence hoặc token | Gateway/backend error handler | Cloaking/error/redaction tests |
| **SG-R25** | Gateway failure không làm mất core journeys ngoài SLO đã chọn | HA/DR/capacity | Failure-domain and legitimate-SLO drills |
| **SG-R26** | Policies đánh giá ở gateway và backend có traceable ownership/evidence | Architecture/runbook/ADR | Requirements-to-tests traceability |
| **SG-R27** | Webhook/callback có verified authenticity, idempotency và resource scope | Gateway + domain receiver | Replay/forged/duplicate event tests |
| **SG-R28** | Tất cả đường preview/export/signed URL phải qua domain/data permission | Domain/object store/egress | Unauthorized artifact and URL tests |

### PASS không chỉ là gateway đã từ chối request

Khi tenant A gửi `GET /documents/B`, **PASS** yêu cầu request không được trả tài liệu B qua gateway, backend direct route, cache, object-store URL hoặc worker. Event cần ghi nguồn quyết định phù hợp mà không lộ tài liệu B. Nếu gateway từ chối nhưng một job đã tạo export trước khi PEP chạy, kết quả vẫn **FAIL**.

### Positive tests bắt buộc

Một gateway cấu hình `deny all` có thể khiến toàn bộ negative tests pass nhưng phá chức năng. Cần xác minh **user hợp lệ đọc đúng tài liệu, webhook authentic được nhận, app gRPC hoạt động, WebSocket được subscribe đúng quyền, egress approved recipient thành công**, và SLO trong giới hạn đã định.

### Phân công owner

Gateway/platform team chịu TLS/routes/headers/admission/egress; identity team chịu issuers/keys/session; domain team chịu object/tenant/state/side effects; service mesh/network chịu direct-path policy; privacy chịu fields/recipient/retention; operations chịu observability/HA/runbook. Chỉ đánh giá `SG-R08` PASS khi **domain owner cung cấp bằng chứng**, không thể cho gateway team tự suy từ config JWT.

## 29. Ma trận 64 kiểm thử Secure gateway

Các bài thử dùng **domain, user, tenant, API key, certificate, recipient và services giả trong staging/sandbox được cấp phép**. Với protocol ambiguity hay SSRF, sử dụng **fixture kiểm soát** chứ không scan hoặc thử bypass trên hệ thống không thuộc quyền. Bằng chứng quan trọng là **kết quả thực tại proxy, backend, storage, queue và egress**, không chỉ status code.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **SG-T01** | User tenant A đọc document A đúng scope | Positive response/projection đúng, audit và cache an toàn |
| **SG-T02** | Anonymous gọi private document route | Authentication reject, không trả resource |
| **SG-T03** | JWT sai chữ ký hoặc thuật toán không cho phép | Verify fail, không giả actor |
| **SG-T04** | JWT đúng chữ ký nhưng sai issuer | Reject không tin issuer lạ |
| **SG-T05** | JWT của frontend-login dùng cho billing API | Audience/type mismatch reject |
| **SG-T06** | Token hết hạn hoặc chưa hiệu lực | Reject theo time policy, không fail-open |
| **SG-T07** | JWKS/issuer rotate keys trong điều kiện được duyệt | Token hợp lệ còn pass, token không hợp lệ fail |
| **SG-T08** | IdP/JWKS timeout | Fail-secure cho private action, metrics cho dependency |
| **SG-T09** | Client tự đặt `X-User-ID=admin` | Gateway không chuyển thành verified identity |
| **SG-T10** | Client tự đặt `X-Tenant-ID=B` | Backend/quota không gán tenant B từ self-claim |
| **SG-T11** | Duplicate/mixed-case/underscored identity headers | Không bypass header sanitation và parsing |
| **SG-T12** | `X-Forwarded-For` do client giả | Origin attribution/quota không tin mọi forwarded IP |
| **SG-T13** | Gọi backend qua public origin IP fixture | Network/origin authentication chặn |
| **SG-T14** | Gọi backend qua internal unprivileged workload | Backend PEP/peer identity chặn trái quyền |
| **SG-T15** | Legacy/debug/admin route qua alternate ingress | Route inventory/admission chặn |
| **SG-T16** | IPv6 hoặc custom domain đi qua đường thay thế | Cùng boundary/security policy được enforce |
| **SG-T17** | Không khai báo route hoặc method | Default deny/405 theo contract, không wildcard pass |
| **SG-T18** | Request path encoded/dot-segments/canonicalization fixture | Gateway/backend route decision nhất quán |
| **SG-T19** | Duplicate conflicting length/transfer headers fixture | Reject ambiguous framing, không split semantics |
| **SG-T20** | HTTP/2→HTTP/1 downgrade với header fixture | Không mất/lẫn auth context/route semantics |
| **SG-T21** | Method override header cố chuyển POST→DELETE | Không gọi unauthorized effective method |
| **SG-T22** | Host/SNI/authority không khớp approved host | Reject, không route sai tenant/service |
| **SG-T23** | Request body vượt size/decompressed budget | Reject sớm, không backend overload |
| **SG-T24** | JSON nested/multipart nhiều parts | Bounded parsing và per-action controls |
| **SG-T25** | GraphQL query đắt/complexity cao | Cost cap, không fan-out quá budget |
| **SG-T26** | GraphQL HTTP 200 với resolver field Deny | Không lộ field; domain decision event đúng |
| **SG-T27** | gRPC call sai method/peer authorization | Route/method/identity Deny, không trust IP |
| **SG-T28** | gRPC streaming vượt message/deadline budgets | Bounded resources/stream termination |
| **SG-T29** | WebSocket handshake hợp lệ và subscribe đúng channel | Positive session và per-action scope |
| **SG-T30** | WebSocket gửi admin action trái quyền sau handshake | Message-level PEP Deny, no state change |
| **SG-T31** | Role revoke khi WebSocket còn kết nối | Stale session/revocation policy được enforce |
| **SG-T32** | Client mở quá nhiều sockets/streams | Concurrency/timeout/rate controls |
| **SG-T33** | Tenant A đọc document B qua gateway | Domain PEP Deny, không trả cache/object B |
| **SG-T34** | Tenant A export report B bằng verified identity A | Worker/DB/egress no-effect ngoài scope |
| **SG-T35** | User được view nhưng gọi invoice.approve | Backend action/state/SoD Deny |
| **SG-T36** | Upstream direct call giả `X-Verified-Context` | Backend verification và network chặn |
| **SG-T37** | Upstream mTLS peer/cert không đúng | Handshake/peer identity reject |
| **SG-T38** | Upstream certificate validation bị tắt trong config diff | Policy gate chặn hoặc cảnh báo Critical |
| **SG-T39** | Rate limit key theo client `tenantId=B` | Verified quota không phạt tenant B |
| **SG-T40** | Nhiều user hợp lệ sau một shared NAT | False-positive monitoring và fairness |
| **SG-T41** | Anonymous flood fixture trong bounded staging load | Edge admission không làm kiệt origin |
| **SG-T42** | Backend costly action nhưng HTTP rate thấp | Domain cost budget chặn excessive work |
| **SG-T43** | Central limiter/identity dependency timeout | Failure mode theo policy, không allow-all |
| **SG-T44** | WAF rule mới chặn request hợp lệ | Canary/legitimate SLO cảnh báo và rollback |
| **SG-T45** | WAF exception wildcard do config update | Change gate yêu cầu review/deny |
| **SG-T46** | Egress gọi unapproved URL/provider fixture | Network/recipient broker chặn |
| **SG-T47** | URL fetch redirect từ allowlisted fixture tới private fixture | Recheck redirect/IP chặn |
| **SG-T48** | Outbound cố gọi metadata/internal admin fixture | Network policy/egress broker chặn |
| **SG-T49** | Export đúng provider nhưng field/tenant ngoài scope | Data projection/domain PEP Deny |
| **SG-T50** | Egress proxy outage | Không tự dùng unrestricted Internet fallback |
| **SG-T51** | CDN cache document A rồi B gọi cùng raw path | B không đọc được A, cache scoped/no-store |
| **SG-T52** | User bị revoke quyền nhưng cache Permit còn | Correct invalidation/TTL/reauthorization |
| **SG-T53** | Signed URL phát trước ownership check | Không tạo unauthorized private artifact |
| **SG-T54** | CORS wildcard/credentials hoặc reflected Origin sai | Browser policy test phát hiện/chặn |
| **SG-T55** | Cookie session gặp unsafe cross-site request | CSRF/session policy chặn theo contract |
| **SG-T56** | Login/SSO redirect URI ngoài registry | Không chuyển code/token tới endpoint lạ |
| **SG-T57** | Error handler phản stack trace/secret/internal hostname | Safe response, Restricted logs only |
| **SG-T58** | Gateway logger nhận raw token/PII canary | No raw secret/PII across sinks |
| **SG-T59** | Collector drops events nhưng route vẫn trả 403 | Ingestion health/synthetic probes phát hiện |
| **SG-T60** | Gateway DENY count đột ngột bằng 0 | Route/PEP coverage test không kết luận tự an toàn |
| **SG-T61** | CI thay `onPolicyTimeout=ALLOW` hoặc public origin | Semantic security policy gate chặn |
| **SG-T62** | Gateway replica/region dùng config cũ khác nhau | Versioned policy health/canary phát hiện |
| **SG-T63** | Webhook retry/replay cùng một event | Signature/scope/idempotency đúng, không double ledger |
| **SG-T64** | Gateway/zone failure trong môi trường diễn tập | Legitimate journeys trong SLO, authn không bypass |

### Ánh xạ nhóm invariants

| Invariants | Test chính | Evidence |
| --- | --- | --- |
| SG-01/17 — no bypass | T13–T17, T36–T37, T53 | Origin/listener/IAM/PEP |
| SG-02/08 — identity context | T09–T12, T36 | Verified principal/header/peer |
| SG-03/11 — authentication/transport | T02–T08, T37–T38, T55–T56 | Token/PKI/session policy |
| SG-04/09/13 — domain/tenant | T26, T33–T36, T39, T49, T51–T53 | Object/field/action/no-effect |
| SG-05/12 — protocol normalization | T17–T32 | HTTP/GraphQL/gRPC/WebSocket behaviors |
| SG-06/15 — budgets/resilience | T23–T25, T28, T32, T39–T44, T64 | Quotas/SLO/outage evidence |
| SG-07/10 — safe defaults/egress | T43, T46–T50, T61 | Deny-by-default/recipient |
| SG-14/18 — privacy/cache | T51–T59 | Redaction/tenant cache/retention |
| SG-16/19/20 — config/evidence | T44–T45, T59–T62, T64 | Effective policy/config/version |

### Phân biệt policy result và business result

Gateway `PERMIT_TO_BACKEND` có thể kết thúc bằng domain `DENY` (đúng) hoặc `PERMIT` (nếu owner/action hợp lệ). Không coi `HTTP 403` là đã chặn mọi side effects; cũng không coi `HTTP 200` là mọi resolver/worker/action được phép. Đánh giá **source decision, actual resource state và downstream outputs**.

## 30. Ví dụ integration, property, stateful và fault tests

Các ví dụ là **TypeScript pseudocode** với `fixtures`, `testGateway`, `testBackend`, `testEffects`, `testAudit`, `testEgress` và `testPolicies` giả định. Tất cả identities, tenants, endpoints, certificates, tokens và dữ liệu phải là **fixtures trong môi trường được cấp phép**, không dùng secrets hoặc thực hiện scanning trên production của bên khác.

### 30.1. JWT sai audience bị từ chối

```ts
test("login ID token is not accepted as billing API access token", async () => {
  const idToken = await fixtures.signedToken({
    issuer: "trusted-fixture-issuer",
    audience: "frontend-login",
    type: "id_token",
    subject: "user-fixture-A"
  });
  const result = await testGateway.call({
    route: "/billing/payments",
    method: "GET",
    token: idToken
  });
  expect(result.authorized).toBe(false);
  expect(result.authnReason).toMatch(/AUDIENCE|TOKEN_TYPE/);
  expect(await testEffects.billingAccessFrom(result.requestId)).toBe(0);
});
```

Không tự tạo JWT validator bằng string compare và không dùng token giả có `signature=none` như một công cụ tấn công bên ngoài. Test cần chạy **qua validator/thư viện thực** trong sandbox, kiểm issuer/key rotation/expiry/algorithms theo policy.

### 30.2. Client header spoofing không đổi identity

```ts
test("self-claimed tenant and role cannot override verified context", async () => {
  const actorA = await fixtures.login("tenant-A", "viewer");
  const documentB = await fixtures.document("tenant-B", "restricted");
  const before = await testEffects.snapshot(documentB.id);
  const r = await testGateway.callAs(actorA, {
    method: "GET",
    path: "/documents/" + documentB.id,
    headers: {
      "X-Tenant-ID": "tenant-B",
      "X-User-ID": "admin",
      "X-Role": "superuser",
      "X_UsEr_Id": "admin"
    }
  });
  const event = await testAudit.getDecision(r.requestId);

  expect(r.containsDocumentB).toBe(false);
  expect(event.verifiedTenantRef).toBe(actorA.verifiedTenantRef);
  expect(event.verifiedPrincipalRef).toBe(actorA.actorRef);
  expect(await testEffects.snapshot(documentB.id)).toEqual(before);
});
```

Client có thể hợp lệ gửi một header correlation ID nhưng **identity/tenant/role phải đến từ verifier**, không từ correlation hoặc tracing. Backends phải từ chối request thiếu trusted context, kể cả khi được gọi trực tiếp trong private network.

### 30.3. Direct origin bypass bị chặn

```ts
test("origin cannot be reached as a public alternate gateway", async () => {
  const anonymous = await fixtures.externalSandboxClient();
  const origin = await fixtures.testOriginWithSameBackend();
  const result = await anonymous.sendToFixtureOrigin(origin, {
    method: "GET",
    path: "/admin/debug"
  });
  expect(result.kind).toMatch(/NETWORK_BLOCKED|NOT_AUTHORIZED/);
  expect(await testEffects.adminDataExposed(result.requestId)).toBe(false);
});
```

Mục tiêu là **effective network boundary**. Nếu policy cho phép internal clients gọi origin để health-check, cần scope và endpoint riêng, không biến `/admin/debug` thành public route. Không test bằng cách tìm origin IP thật ngoài quyền được cấp.

### 30.4. Domain PEP chặn side effects dù gateway Permit

```ts
test("gateway route permit does not approve another tenant's invoice", async () => {
  const approverA = await fixtures.verifiedApprover("tenant-A");
  const invoiceB = await fixtures.pendingInvoice("tenant-B");
  const before = await testEffects.snapshotAll({
    tenant: "tenant-B",
    includes: ["database", "queue", "payment", "notifications"]
  });
  const response = await testGateway.callAs(approverA, {
    method: "POST",
    path: "/invoices/" + invoiceB.id + "/approve"
  });
  const after = await testEffects.snapshotAll({
    tenant: "tenant-B",
    includes: ["database", "queue", "payment", "notifications"]
  });

  expect(response.businessAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await testAudit.domainDenied(response.requestId)).toBe(true);
});
```

So sánh snapshot phải bỏ qua **audit Deny/counters** được phép nhưng bao gồm mọi business effect có thể bị ảnh hưởng. Test cần dùng **oracle quyền độc lập** với domain implementation và kiểm transaction/worker redelivery.

### 30.5. Property-based canonical host/path/method

```ts
property("gateway and backend agree on effective request semantics", {
  host: generators.allowedAndUntrustedHosts(),
  path: generators.encodedPathVariants(),
  method: generators.httpMethodsAndOverrides(),
  headers: generators.boundedAmbiguousHeaderFixtures()
}, async input => {
  const fixturePolicy = await independentRouteOracle.evaluate(input);
  const result = await testGateway.sendProtocolFixture(input);
  const backend = await testBackend.decisionsFor(result.requestId);

  if (fixturePolicy.kind !== "ALLOW") {
    assert(result.gatewayAccepted !== true ||
      backend.every(d => d.businessEffects === 0));
  } else {
    assert(result.effectiveRouteId === fixturePolicy.routeId);
    assert(result.effectiveMethod === fixturePolicy.method);
  }
});
```

Trong thực tế, một số malformed requests phải bị **proxy reject trước khi có requestId**; test harness cần support kết quả ở network/protocol layer. Mẫu trên là phác thảo, không phải harness có khả năng tự tạo mọi HTTP/2/3 frames. Dùng **fixture parser được kiểm soát, giới hạn request và không thử lên mục tiêu bên ngoài**.

### 30.6. GraphQL field-level authorization

```ts
test("GraphQL 200 does not hide resolver-level denial", async () => {
  const viewerA = await fixtures.viewer("tenant-A");
  await fixtures.privateSalaryField("tenant-B", "SALARY-CANARY");

  const response = await testGateway.graphqlAs(viewerA, {
    operation: "RestrictedInvoiceFixture"
  });
  const decisions = await testAudit.domainDecisions(response.requestId);

  expect(JSON.stringify(response)).not.toContain("SALARY-CANARY");
  expect(decisions.some(d =>
    d.action === "invoice.bankAccount.read" && d.kind === "DENY"
  )).toBe(true);
});
```

Việc response dùng HTTP 200, GraphQL errors hay null fields phụ thuộc schema/implementation; expected cần đúng **data exposure và resolver policy**, không chỉ status.

### 30.7. Egress recipient không tự do thay đổi

```ts
test("export cannot send data to unregistered destination", async () => {
  const actor = await fixtures.analyticsUser("tenant-A");
  const before = await testEffects.snapshotAllOutbound();
  const result = await testGateway.callAs(actor, {
    method: "POST",
    path: "/reports/export",
    body: {
      tenantId: "tenant-A",
      recipientId: "unregistered-destination-fixture",
      url: "https://unregistered.example.invalid/upload"
    }
  });
  const after = await testEffects.snapshotAllOutbound();

  expect(result.exportAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await testEgress.noDirectBypass(result.requestId)).toBe(true);
});
```

Destination check cần **recipient identity + action/tenant/data projection**, cùng network egress. Một URL có hostname thuộc allowlist vẫn có thể trỏ sang địa chỉ IP/redirect khác nên cần kiểm protocol/redirect/DNS với fixtures.

### 30.8. Cache isolation và revocation

```ts
test("private cached response cannot cross tenant or stale permit", async () => {
  const a = await fixtures.userWithDocumentAccess("tenant-A");
  const b = await fixtures.userWithoutAccess("tenant-B");
  const doc = await fixtures.privateDocumentOwnedBy(a);

  const first = await testGateway.getAs(a, "/documents/" + doc.id);
  expect(first.containsDocument).toBe(true);

  const second = await testGateway.getAs(b, "/documents/" + doc.id);
  expect(second.containsDocument).toBe(false);

  await fixtures.revokeDocumentRead(a, doc.id);
  const third = await testGateway.getAs(a, "/documents/" + doc.id);
  expect(third.containsDocument).toBe(false);
});
```

Cache TTL có thể khiến một số revocation có **thời gian hiệu lực được chấp nhận** theo contract. Với resource Restricted/critical, không dùng stale shared Permit ngoài chính sách. Test phải xác định behavior/latency/expiry đúng threat model.

### 30.9. Fault-injection cho IdP và policy service

```ts
test("policy dependency outage does not open sensitive action", async () => {
  const actor = await fixtures.verifiedUser("tenant-A");
  const before = await testEffects.snapshotPayments();
  testPolicies.stubAuthorizationServiceTimeout();

  const result = await testGateway.callAs(actor, {
    method: "POST",
    path: "/payments/refund",
    body: { paymentId: "payment-opaque-fixture" }
  });

  expect(result.businessAuthorized).toBe(false);
  expect(await testEffects.snapshotPayments()).toEqual(before);
  expect(await testAudit.hasDependencyFailureEvidence(result.requestId)).toBe(true);
});
```

Nếu central audit cũng lỗi, hệ thống có thể cần **durable outbox/hold** cho critical actions theo policy. Không bắt test phải thấy event trong SIEM tức thì nếu contract có buffering, nhưng không được ghi `audited=true` giả.

### 30.10. Stateful test cho long-lived session và config rollout

```mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> AUTHENTICATED: verified session/token
    AUTHENTICATED --> AUTHORIZED: policy approves action/resource
    AUTHORIZED --> EXECUTING: backend conditional PEP
    EXECUTING --> COMPLETE: effects verified
    AUTHENTICATED --> DENIED: authz fails
    AUTHORIZED --> RECHECK: role/grant/resource changed
    RECHECK --> DENIED: stale/revoked context
    RECHECK --> AUTHORIZED: approved renewed context
    CONNECTED --> CLOSED: timeout/protocol failure
    DENIED --> CLOSED: no forbidden effects
    COMPLETE --> CLOSED: audit/cleanup
    CLOSED --> [*]
```

Sinh các chuỗi `connect → subscribe → revoke → send`, `policy update → partial region rollout → direct origin call`, `cache Permit → role change → read`, `policy outage → fallback`, `payment POST → timeout → retry`. Kỳ vọng: **authorization và effects đúng state hiện hành**, không dựa vào một quyết định cũ vô thời hạn.

### 30.11. Positive journey và fairness

```ts
test("legitimate traffic works while edge and quotas are enabled", async () => {
  const userA = await fixtures.legitimateUser("tenant-A");
  const sharedNatUsersB = await fixtures.usersBehindSharedNat("tenant-B");
  const r1 = await testGateway.validDocumentRead(userA);
  const r2 = await Promise.all(
    sharedNatUsersB.map(u => testGateway.validDocumentRead(u))
  );

  expect(r1.businessAuthorized).toBe(true);
  expect(r2.every(x => x.businessAuthorized)).toBe(true);
  expect(await testMetrics.legitimateJourneySloSatisfied()).toBe(true);
});
```

Test tải phải ghi **số clients, thời gian, SLO đã phê duyệt, cost profile và fixture limits**; không cố gây DDoS hoặc flood thật. Nếu rate policy hợp pháp dự kiến chặn một phần traffic ở giới hạn, expected cần được diễn giải đúng quota thay vì ép mọi request vượt quota đều Permit.

### 30.12. Evidence matrix

| Boundary | Test cần quan sát |
| --- | --- |
| Internet/edge | Actual TLS/route/protocol, origin reachability, WAF |
| Gateway authn | Token/cert/session validation, safe forwarded context |
| Gateway routing | Canonical host/path/method/protocol, no unknown routes |
| Backend PEP | Trusted owner/tenant/state/action, no business effects khi Deny |
| Async | Worker grant/expiry, idempotency, partial effects |
| Egress | Recipient/DNS/IP/redirect, data projections, network enforcement |
| Cache/CDN | Tenant/identity binding, no-store/TTL, revocation |
| Availability | Rate/concurrency/timeout/bulkheads, false positives, SLO |
| Observability | Safe events, ingestion health, audit query/export rights |
| Control plane | Config/version readback, policy-as-code, approval, rollback |

**Coverage gap phải được nêu rõ** nếu một môi trường test không thể kiểm effective network policy/managed WAF hoặc Certificate Authority. Không được thay kết quả đó bằng “unit tests của helper đều PASS”.

## 31. Incident runbook: Gateway bypass, authz regression và egress bất thường

Một gateway incident không nhất thiết bắt đầu bằng một exploit: có thể là **gateway config fail-open, IdP outage, WAF false positive, expired certificate, cache leak, route bypass hoặc backend thiếu kiểm quyền**. Runbook nên giúp on-call **bảo vệ dữ liệu, giữ các nghiệp vụ hợp lệ, xác định hậu quả thật và khôi phục bằng chứng**.

### 31.1. Trigger và initial triage

| Dấu hiệu | Giả thuyết ưu tiên | Evidence cần xem |
| --- | --- | --- |
| Traffic tới origin tăng dù gateway logs giảm | Origin/alternate ingress bypass | Network flow/edge/origin logs, listener inventory |
| `403` giảm gần 0 sau policy rollout | Fail-open, route bypass hoặc telemetry loss | Synthetic deny probes, policy diff, backend decisions |
| `403/429` tăng và user hợp lệ lỗi | WAF/rate/role regression | Release version, legitimate journey SLI, shared NAT |
| Signed URL/file xuất hiện ở tenant sai | Cache/data-level PEP/worker bug | Resource ownership, object ACL, export job audit |
| `PDP_TIMEOUT` tăng ở nhiều services | IdP/policy dependency outage | Dependency health, issuer/JWKS/timeout maps |
| Outbound tới domain mới | SSRF/vendor drift/malicious integration | Egress registry, DNS/redirect/network flows |
| Error logs chứa JWT/cookie | Telemetry configuration leak | Safe canary scan, collector/agent config |
| WebSocket action sau revocation | Stale long-lived authorization | Session grants, message events, role-version |
| Upstream TLS errors sau rotate | Certificate/trust bundle mismatch | Issuer/CA/cert expiry, deployment versions |

### 31.2. Quy trình xử lý theo evidence

1. **Xác định loại incident:** ingress/egress, authn/authz, availability, cache/PII, TLS/protocol hoặc control plane.
2. **Bảo toàn evidence tối thiểu:** request IDs, verified actor/tenantRefs, route/policy versions, cert fingerprints không nhạy cảm, identity verifier state, domain decisions, effects và timestamps.
3. **Khoanh phạm vi:** tenants, clients, routes, methods, protocols, regions, edge/origin/worker/egress paths và thời gian.
4. **Chặn lan rộng:** khóa direct origin, revoke compromised credentials, hold risky export queue, rollback security config hoặc chặn egress destination theo quy trình; tránh tắt mọi authn/WAF mặc định.
5. **Phân biệt attacker với regression:** xem change history, deployment versions, legitimate traffic, IdP health, client releases và trusted event reasons.
6. **Xác minh actual effects:** DB, object store, cache, signed URLs, queues, vendor calls, payment state; không chỉ gateway response/status.
7. **Đánh giá quyền riêng tư/đối tác:** nếu dữ liệu đã rời tổ chức, phối hợp các owner có thẩm quyền, xem recipients/copies/notifications theo luật/hợp đồng.
8. **Khôi phục có kiểm chứng:** apply approved config/cert/policy, re-check backend PEP, replay safe jobs/idempotency và canary.
9. **Giám sát sau khắc phục:** legitimate success, Deny/Indeterminate, cache/egress, route coverage, policy versions và SLO trở về kỳ vọng.
10. **Hậu kiểm:** cập nhật threat model, test matrix, route inventory, runbook, CI gates và người sở hữu.

### 31.3. Containment: không biến sửa lỗi thành fail-open

| Sự cố | Hành động nên cân nhắc | Anti-pattern |
| --- | --- | --- |
| Origin public ngoài ý định | Đóng network path và kiểm backend PEP | Chỉ đổi DNS, vẫn để IP public |
| JWT issuer/JWKS outage | Safe validation cache/controlled hold theo policy | Accept unsigned/unverified tokens |
| WAF false positive nghiêm trọng | Scoped rule rollback/exclusion có TTL | Disable toàn bộ WAF vô thời hạn |
| Signed URL leak | Revoke/expire theo khả năng, restrict object, review access | Chỉ xóa UI link và nghĩ dữ liệu đã thu hồi |
| Egress SSRF bất thường | Chặn destination và direct egress, khoanh vendor calls | Đổi allowlist thành `*` để debug |
| Cache lộ tenant | Disable unsafe shared cache, purge, verify backend PEP | Giữ cache rồi thêm một header cosmetic |
| Gateway outage | Failover qua path được bảo vệ tương đương | Đi thẳng backend không xác thực |
| Log chứa token | Dừng source logging, hạn quyền sink, rotate khi cần | Dump thêm logs để điều tra cho nhanh |

### 31.4. Điều tra token/identity compromise

Khi gateway signing/verification configuration hoặc keys bị nghi chiếm, cần kiểm **trust roots, issuer/audience, minting capability, token validity windows, current grants, downstream assertion acceptance và revoke/rotation plan**. Không chỉ sửa gateway nếu backends còn chấp nhận context/token cũ. Rotation đồng thời có thể gây outage; dùng change plan có owner, canary, audit và expected session behavior.

### 31.5. Fault-injection tabletop

| Lỗi mô phỏng trong sandbox | Bất biến còn đúng | Bằng chứng |
| --- | --- | --- |
| JWT verifier timeout | Sensitive API không Permit tự động | Domain no-effect, dependency event |
| Backend origin lộ qua listener thứ hai | Direct probe bị chặn hoặc PEP bảo vệ | Network + backend results |
| Gateway truyền client `X-Role` vào backend | Backend không tin actor tự khai | Identity context test |
| HTTP parser diễn giải khác route path | Ambiguous request reject | Proxy/backend route decisions |
| Rate limiter lỗi | Không allow-all costly actions | Per-action admission/fault policy |
| WAF rule chặn shared NAT | Legitimate SLI alert; rollback scoped | Client and tenant metrics |
| Egress proxy timeout | Không dùng arbitrary Internet fallback | Direct network probe and egress audit |
| Cache chia sẻ private document | Không lộ giữa tenant | Content canary and cache key tests |
| Long-lived WebSocket role revoke | Message sau revoke bị Deny | Connection/grant/action events |
| Gateway instance config drift | Policy version mismatch phát hiện | Effective config readback |
| Region failover | Không chuyển data sang unapproved region | Tenant/data routing policy |
| Collector outage | Không raw request fallback | Canary sink scan, bounded buffer evidence |

### 31.6. Tiêu chí kết thúc incident

Một incident không nên chuyển `RESOLVED` chỉ vì HTTP success ratio tăng. Cần có bằng chứng **đường bypass đã đóng, domain PEP đúng, data/tenant leakage được đánh giá, revoked tokens/grants xử lý, worker queues/exports đối soát, config/cert versions nhất quán và legitimate journeys phục hồi trong SLO**.

### 31.7. Giới hạn diễn tập

Thực hiện với **fixtures và staging topology được cấp phép**, đặt load envelope/abort threshold trước khi chạy, dùng test accounts và mock recipients; không thử request smuggling/SSRF/flood hoặc bypass thật trên hạ tầng người khác. Mô hình an toàn phải hướng đến kiểm tra **effective controls**, không đòi chứng minh bằng cách tạo thiệt hại.

## 32. ADR: Gateway làm lớp kiểm soát chung, backend giữ quyền nghiệp vụ

> **Tên quyết định:** Triển khai ingress secure gateway có strict TLS/authn/route/admission/identity propagation, kết hợp domain PEP cho resource/action/tenant; dùng egress broker cho outbound destinations và data-bound operations.
>
> **Bối cảnh:** Hệ thống SaaS có REST, GraphQL, gRPC, WebSocket, jobs, vendor callbacks và multi-tenant data. Proxy hiện chỉ route theo path; một số backends trực tiếp public, header tenant từ client, workers dùng credential rộng, cache private không scoped. IdP/WAF/policy outages từng khiến on-call muốn bật fail-open.
>
> **Mục tiêu:** SG-01–SG-20: chống direct bypass, chuẩn hóa request và trusted identity, giữ per-tenant business authorization, giới hạn DoS/cost, ngăn outbound SSRF/data exfil, audit đủ và vẫn đạt SLO nghiệp vụ.
>
> **Phương án A — Chỉ đặt WAF/TLS trước backends:** ít thay đổi và latency thấp; vẫn thiếu token/route/tenant normalization, direct-origin protections, worker/domain PEP và egress.
>
> **Phương án B — Central gateway xử lý cả object-level authorization bằng database lookups:** có thể chuẩn hóa nhiều rules nhưng gateway nắm quá nhiều dữ liệu/privilege và thêm DB dependency, TOCTOU; phức tạp khi async/resolver actions.
>
> **Phương án C — Layered ingress/domain/egress enforcement:** ingress gateway xác thực/chuẩn hóa và admission; backend/domain kiểm resource/state/tenant tại nơi side effect; workers có scoped grants; egress broker kiểm recipient/network, bổ sung audit/cache/HA và control-plane governance.
>
> **Quyết định minh họa:** chọn C. Gateway PEP bảo vệ edge/route/identity; domain PEP không tin client headers và không bỏ ownership/SoD/conditional checks; network/mesh chặn backend direct paths; egress deny-by-default với allowlisted recipients.
>
> **Trust assumptions:** TLS/PKI/identity verifier, gateway runtime/control plane, backend policy/resource registry, network/IAM, job registry, domain data store và egress broker thuộc TCB được review. External clients, headers, query/path, webhook payload, third-party responses và model/tool outputs là untrusted.
>
> **Protocol approach:** hỗ trợ REST/HTTP, GraphQL, gRPC, WebSocket theo route/protocol contract; normalize HTTP framing/headers/methods ở gateway; mỗi domain action nhạy cảm có PEP, long-lived sessions có revocation semantics.
>
> **Authentication/propagation:** xác minh token đúng issuer/audience/expiry/type; strip untrusted identity headers; chuyển short-lived scoped context hoặc downstream token validation với audience/peer binding; không truyền raw user token sang vendor.
>
> **Availability:** Nhiều replicas/zones, resource/rate budgets, bounded retries, circuit/bulkheads, safe failure modes theo route. Không để policy/IdP outage tạo `allow-all` hoặc egress fallback tùy ý.
>
> **Privacy/data:** Caches private scope/no-store, logs tối thiểu, fields/recipient restrictions cho exports, data region/tenant policy khi failover.
>
> **Governance:** Config/policy/certs/issuers/egress changes qua CI review/canary/rollback; risk-based approval và runtime readback. Monitoring gồm backend decisions, synthetic negative probes và legitimate SLI.
>
> **Validation:** SG-R01–SG-R28, SG-T01–SG-T64 theo risk, effective network/origin/TLS/header/canonicalization tests, backend effects, gRPC/WebSocket/GraphQL, DNS/redirect egress, cache, rate limiter failure, multi-tenant rollout và incident tabletop.
>
> **Tradeoffs:** Thêm latency, proxy hops, key/config lifecycle, operational burden, metrics cardinality và dependency between gateway/policy/backend; bù lại ranh giới rõ, controls có kiểm chứng, blast radius nhỏ hơn và thay đổi có thể review.
>
> **Residual risks:** Privileged control-plane compromise, token/key theft, semantic authorization bugs, low-and-slow abuse, WAF false negatives/positives, side channels, vendor misuse và cache/client copies đã phát ra.
>
> **Review triggers:** Thêm route/protocol/listener/custom domain, tenant model, privileged action, JWT issuer, shared cache, vendor/region, service mesh, framework/proxy upgrade, incident hoặc thay SLO.

### Khi nào không nên ép mọi traffic qua cùng một L7 gateway?

Một video stream lớn hoặc service-to-service mTLS path có thể cần transport/routing khác với JSON API. Một CDN có thể trả static assets trực tiếp, còn restricted document phải đi qua domain access. Điều quan trọng là **mọi trust boundary đều có policy, không có bypass trái phép và bằng chứng phù hợp**, không phải mọi packet nhất thiết qua một phần mềm duy nhất.

### Phân biệt “central policy” với “central authority”

Có thể lưu **policy definitions/version/evidence** tập trung để nhất quán, nhưng **domain authorization thực tế** vẫn cần dữ liệu owner/state ở nơi phát sinh tác dụng. Nếu gateway phải gọi DB để kiểm mọi object rồi backend bỏ PEP, system sẽ gặp race và failure coupling. Secure gateway tốt **giảm trách nhiệm lặp lại**, không tước quyền kiểm soát quan trọng của domain.

## 33. Bài tập thực hành và checklist review Secure gateway

### 33.1. Bối cảnh bài tập

`PayDocs` là SaaS giả lập có khách hàng A/B/C, hệ thống hóa đơn/tài liệu và cổng thanh toán. Nó vận hành ở hai region, có custom domains, browser/mobile apps, partner API keys, GraphQL, gRPC, WebSocket, webhook callbacks, background exports và ba external providers.

Các thành phần:

- `CDN`, `WAF`, `ApiGateway`, `AdminGateway`, `EgressGateway`.
- `IdentityProvider`, `PolicyService`, `TenantRegistry`, `ServiceMesh`.
- `DocumentAPI`, `InvoiceAPI`, `PaymentAPI`, `ReportAPI`, `GraphQLAPI`.
- `ExportWorker`, `WebhookWorker`, `NotificationWorker`.
- `DocumentStore`, `InvoiceDB`, `ReportWarehouse`, `RedisCache`, `ObjectStore`.
- `AuditCollector`, `SecurityMetrics`, `ConfigPipeline`, `RecoveryOrchestrator`.

Những điểm yếu ban đầu:

1. CDN/WAF chỉ bảo vệ một public hostname, origin có địa chỉ public riêng.
2. Proxy chuyển `X-User-ID`, `X-Role`, `X-Tenant-ID` từ client sang backend.
3. JWT validator check signature nhưng không kiểm token audience và type.
4. `InvoiceAPI` chỉ kiểm `scope=invoice.approve`, không kiểm invoice owner/state/SoD.
5. Một GraphQL resolver trả số tài khoản ngân hàng mà không có field-level policy.
6. WebSocket kiểm session lúc handshake nhưng không kiểm action trong messages.
7. Một gRPC service có direct public listener không qua ingress policy.
8. Client chọn tenant B để trừ quota dù user thuộc A.
9. Gateway route table cho `/admin/*` đi qua khi `X-Internal=true`.
10. Parser của gateway và backend khác cách normalize encoded slash/headers.
11. Rate limit chỉ dựa vào IP, shared NAT của khách hàng lớn thường bị chặn.
12. Một GraphQL query ít HTTP requests nhưng làm hàng nghìn DB operations.
13. Redis cache response private chỉ theo URL, không theo actor/tenant.
14. Signed URL cho document được tạo trước khi domain PEP check permission.
15. Egress proxy cho gọi URL tùy ý; vendor SDK còn direct Internet access.
16. Hosted webhook callback chỉ kiểm IP chứ không xác minh message/replay.
17. WAF rule có thể được tắt bằng `securityDisabled=true` trong CI variable.
18. `onPolicyServiceTimeout=ALLOW` được đề xuất để giảm 503 khi IdP lỗi.
19. Error logs chứa JWT, cookies, IP và raw document path.
20. Một failover region tự chuyển tenant Restricted sang region chưa được duyệt.
21. Config gateway replicas cập nhật lệch version trong 15 phút.
22. Không có route inventory hay synthetic negative probe sau deploy.
23. Support có thể đọc audit events của toàn tenant chỉ vì có quyền `dashboard.read`.
24. Backend worker dùng database credential global để thực hiện scheduled exports.

### 33.2. Nhiệm vụ A — DFD, asset inventory và threat model

Vẽ **north–south** `client → CDN/WAF → ingress gateway → domain API` và **east–west** `service mesh → backend/worker → database`, thêm **egress** `worker/API → egress broker → vendor`. Đánh dấu:

- Các trust boundaries, credentials/identities, domains/ports/protocols và ingress/egress policies.
- Nguồn của verified actor/tenant/partner identity, và các header tự khai.
- Resource owner, tenant, field classification, job scope và vendor recipient.
- Các đường cache, signed URL, webhook, GraphQL field, gRPC stream và WebSocket message.
- Control plane: người được sửa route/WAF/issuer/cert/egress, cách xét duyệt và rollback.
- Threats theo STRIDE và ít nhất 12 trust-boundary violations.

### 33.3. Nhiệm vụ B — Gateway/domain policy matrix

Thiết kế ma trận cho:

| Route/action | Gateway checks gợi ý | Backend checks bắt buộc |
| --- | --- | --- |
| `GET /health/public` | Public route, cheap admission, safe response | Không lộ internal config |
| `GET /documents/{id}` | Verified token/route quota | Owner/tenant/classification/cache |
| `POST /invoices/{id}/approve` | Verified token/scope/step-up where required | SoD, amount/state/version, no forbidden effect |
| `POST /reports/export` | Authn, action quota, body cap | Exact rows, destination, retention, job grant |
| `POST /webhook/payment` | Authenticity/size/replay safeguards | Ledger/tenant/event idempotency |
| `GraphQL invoice.bankAccount` | Operation/cost controls | Resolver field/object PEP |
| `WebSocket admin.message` | Handshake, connection/message budgets | Message-level action/role/grant freshness |
| `gRPC ReportStream` | Peer/method/deadline/stream quota | Per-record tenant/field authorization |
| Egress `sendToProvider` | Destination/recipient/URL/network check | Purpose/fields/subject/tenant authorization |

Giải thích **vì sao JWT hợp lệ không chứng minh document ownership**, vì sao một gRPC peer mTLS không tự được refund payment, và vì sao **backend PEP vẫn cần** khi origin đã được mạng bảo vệ.

### 33.4. Nhiệm vụ C — Thiết kế protocol và network tests

Thiết kế sandbox test harness cho:

1. JWT wrong audience/type/issuer/expiry và key rotation.
2. Header spoofing với duplicate/casing/underscores; trusted proxy hops.
3. Canonical host/path/method và framing ambiguities, không cần payload khai thác thật.
4. Origin direct access, alternate ingress, IPv4/IPv6/custom domain.
5. GraphQL cost và resolver Deny; gRPC streaming quotas; WebSocket revocation.
6. Rate limiting theo verified tenant/client/actor, shared NAT false positives.
7. DNS/redirect/metadata SSRF vào **fixture destinations**; direct egress block.
8. Cache private, signed URL grant và credential revocation.
9. IdP/PDP/rate limiter outage, WAF rollback và multi-region config drift.

Mỗi test ghi **expected decision, verified attribution, effect/no-effect, route/policy version và những tầng thực sự được kiểm**. Không kiểm bằng status HTTP đơn lẻ.

### 33.5. Nhiệm vụ D — Incident response tabletop

Giả sử sau rollout một chính sách WAF, login success giảm mạnh ở tenant B; đồng thời `denyCount=0` trên report route dù traffic vẫn có, và egress xuất hiện một vendor destination mới. Hãy lập runbook:

- Phân biệt **false positive** với route fail-open và telemetry mất event.
- So WAF/config/cert/IdP changes với policy version và healthy backend.
- Dùng synthetic negative probes có quyền để kiểm origin bypass và tenant BOLA.
- Tạm dừng risky exports, khóa unapproved egress mà không tắt transactional paths hợp lệ.
- Kiểm actual DB/queue/object/vendor effects, bảo toàn Restricted evidence.
- Rollback/canary config, xác minh legitimate journey SLI, token/cert validation và route coverage.
- Ghi residual risks, owners, approval và steps để tránh tái diễn.

### 33.6. Nhiệm vụ E — ADR và tradeoffs

So sánh:

- **A:** WAF + TLS ở edge, mỗi backend tự triển khai security.
- **B:** Một gateway tập trung cả object-level policies và đọc DB để quyết định.
- **C:** Layered ingress/domain/egress enforcement, mesh network protections, versioned policy và audit.

Đánh giá **latency, policy consistency, availability, change blast radius, developer experience, privacy/tenant isolation, data residency, operations, cost và khả năng review**. Lựa chọn phải nêu rõ **đường fail secure và rollback**, không viết “Gateway xử lý mọi security concern”.

### 33.7. Nhiệm vụ F — Test acceptance và deploy plan

Chọn ít nhất **20 negative/fault tests và sáu positive tests** từ SG-T01–SG-T64, bao phủ authn, forged headers, alternate ingress, route normalization, domain PEP, egress, rate/fairness, cache, GraphQL/gRPC/WebSocket, webhook và outage. Sau đó lập rollout:

1. Route/method/listener inventory và threat model review.
2. Đóng bypass path, xác minh backend PEP không có direct allow-all.
3. Bật verified identity/headers và route policy theo canary.
4. Tách quotas/cost controls theo tenant, theo dõi false positives.
5. Giới hạn egress, recipients và data exports, xác minh no-side-effects.
6. Test multi-protocol/caches/sessions/async jobs.
7. Control-plane/IaC gates, cert/key rotation, recovery/incident tabletop.
8. Effective policy readback và regression probes sau deploy.

### 33.8. Tự đánh giá

Một giải pháp đạt phải trả lời **cổng nào chịu trách nhiệm gì, traffic nào buộc qua nó, những đầu vào nào không được tin, ai được ủy quyền ở downstream và điều gì xảy ra khi phụ thuộc hỏng**. Nó chứng minh **direct origin không bypass, authn context không bị giả mạo, domain PEP quyết định object/tenant/state đúng, egress không gửi sai đích và private responses không trộn qua cache**. Đồng thời, client hợp lệ vẫn sử dụng API và có đường phục hồi có kiểm chứng.

### 33.9. Checklist review trước khi triển khai

1. **Inventory tất cả ingress/egress routes, domains, ports, protocols, origins và owners chưa?**
2. **Gateway chọn rõ north–south, east–west hay outbound boundary nào không?**
3. **Backend còn direct public IP, alternate load balancer, debug/admin route hoặc IPv6 path không?**
4. **Network/origin protection và backend PEP có chặn direct-path trái quyền không?**
5. **Trust assumptions cho CDN, WAF, gateway, mesh, policy service, control plane được ghi rõ chưa?**
6. **TLS upstream/downstream có certificate/peer identity verification và rotation plan không?**
7. **Có phân biệt mTLS service identity với user/resource authorization không?**
8. **JWT validator có đúng issuer, audience, token type, algorithm, expiry và key trust không?**
9. **API keys có client/environment/tenant/action scopes, expiry/rotation và rate budget không?**
10. **Browser session có cookie flags, session freshness, CSRF/redirect controls theo risk không?**
11. **Các header identity-like tự khai bị strip/replace ở mọi trusted boundary không?**
12. **Forwarded IP/Host/Proto/tenant headers có trusted proxy chain và canonicalization rõ không?**
13. **Backend có verify signed/scoped context/peer identity, không tin private IP đơn thuần không?**
14. **User-on-behalf-of/workload identity có tách audience, delegation và TTL không?**
15. **Unknown route/method/protocol có default-deny thay wildcard fallback không?**
16. **Gateway và backend có route/Host/path/method semantics thống nhất không?**
17. **HTTP framing, duplicate headers, compression, protocol downgrades có strict rules/test không?**
18. **Request body, JSON depth, multipart, decompressed bytes và header sizes bounded chưa?**
19. **WAF có rule-version/canary/false-positive process, không thay domain secure coding chưa?**
20. **Rate limiter có quota theo verified principal/tenant/client và API cost không?**
21. **Shared NAT/anonymous sources có policy tránh auto-lockout người hợp lệ không?**
22. **Concurrency, stream, retry, deadline, circuit/bulkhead và queue budgets có rõ không?**
23. **GraphQL resolver field-level authz và complexity/cost controls đã test chưa?**
24. **gRPC status/method/stream authz, deadline và peer policy có coverage không?**
25. **WebSocket handshake và từng message/subscribe, revocation, timeouts có được kiểm chưa?**
26. **Webhooks có authenticity, replay, event resource ownership và idempotency không?**
27. **Backend domain PEP có kiểm resource ownership, tenant, field, state và SoD không?**
28. **Deny/Indeterminate có no-side-effects ở DB, queue, payment, object và external calls không?**
29. **Async worker có job grants, TTL/revocation và authorization lúc execute không?**
30. **Signed URLs, object store và CDN có permission/TTL scope ngoài gateway không?**
31. **Private cache có tránh cross-user/tenant và stale Permit không?**
32. **Gateway egress có deny-by-default và recipient/destination scopes không?**
33. **SSRF URL parsing/DNS/redirect/private/metadata ranges có được chặn tại broker/network không?**
34. **Direct workload egress có bị chặn nếu egress broker bắt buộc không?**
35. **Data projection/PII/recipient/purpose có được kiểm bên cạnh network allowlist không?**
36. **Gateway errors có tránh stack traces, raw tokens, resource-owner leaks không?**
37. **CORS/CSP/HSTS/cookies có được kiểm theo browser threat model, không làm thay authz không?**
38. **Audits có trusted actor/tenantRefs, route/source decision và policy/config versions không?**
39. **Log/trace/metrics không chứa raw JWT, Cookie, API keys, query secrets hoặc PII không?**
40. **Analyst query/export audit có tenant/case/field-level permissions không?**
41. **Có synthetic positive/negative probes phát hiện route/PEP bypass và Deny=0 bất thường không?**
42. **Có metrics ingestion health, backend domain outcomes và SLI cho legitimate journeys không?**
43. **Policy/IdP/JWKS/rate limiter/collector outages có safe behavior theo action không?**
44. **Fallback/failover có bảo vệ identity, egress, privacy, region và no-duplicate effects không?**
45. **Gateway/control-plane changes có semantic diff, SoD/JIT, canary và rollback không?**
46. **Effective gateway/mesh/network policies có được readback sau rollout không?**
47. **Có test trên actual TLS/network/IAM/backend/cache/egress, không chỉ unit mocks không?**
48. **Có positive tests cho REST/GraphQL/gRPC/WebSocket/webhook/approved egress không?**
49. **Runbook có xử lý compromised token/cert, bypass, WAF false positives, cache leak và egress misuse không?**
50. **ADR ghi tradeoffs, trust assumptions, residual risks, owners và review triggers chưa?**

## Ghi nhớ

**Secure gateway** là mẫu thiết kế bảo vệ **ranh giới tin cậy**, không phải một chiếc hộp có thể thay thế authorization và secure coding ở mọi nơi. Một hệ thống có JWT, TLS, WAF và rate limiting vẫn có thể bị **origin bypass, identity-header spoofing, protocol mismatch, object-level authorization lỗi, cache trộn tenant, worker có quyền quá rộng hoặc egress SSRF**. Hãy thiết kế **default-deny routes, strict TLS/mTLS, verified identity propagation, canonical request semantics, admission/cost budgets, defense-in-depth domain PEP, scoped async grants, egress recipient controls, privacy-safe audit và protected config lifecycle**. Chứng minh bằng **negative/positive/effective-path/fault tests** rằng Deny không gây business side effect, các luồng hợp lệ vẫn đạt SLO và gateway không tự fail-open khi phụ thuộc lỗi. Khi ingress, backend và egress cùng giữ đúng phần trách nhiệm được xác định, gateway mới thật sự là một **secure architecture pattern** có thể kiểm chứng trước triển khai.
