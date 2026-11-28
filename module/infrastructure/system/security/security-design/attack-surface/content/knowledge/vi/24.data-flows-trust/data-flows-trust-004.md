# Trusted service

Trusted service là service được một hệ thống khác chấp nhận giao tiếp hoặc thực hiện một số hành động dựa trên danh tính, quyền và điều kiện bảo mật đã xác minh. Trong kiến trúc phân tán, service thường gọi service khác để đọc dữ liệu, xử lý giao dịch, phát sự kiện, truy cập storage hoặc điều khiển workload. Mỗi kết nối tạo ra một trust relationship: caller cần chứng minh danh tính; callee cần quyết định hành động nào được phép; cả hai cần bảo vệ dữ liệu và bằng chứng của request.

Một service không trở nên đáng tin chỉ vì nó nằm trong cùng VPC, cluster, subnet hoặc organization. Mạng nội bộ có thể chứa workload bị compromise, misconfiguration, service account dùng chung hoặc endpoint bị giả mạo. Tương tự, việc một service có certificate hợp lệ chỉ chứng minh nó sở hữu private key tương ứng với identity được cấp; nó không tự động có quyền gọi mọi API hoặc đọc mọi dữ liệu.

Trust cần được thiết lập theo từng quan hệ service-to-service, có phạm vi, mục đích, thời hạn và owner. Cần biết service nào gọi service nào, dùng identity nào, dữ liệu gì đi qua, action nào được phép, endpoint nào là nguồn chính thức và cách thu hồi trust khi workload bị compromise. Trust cũng không nên tự động lan truyền qua nhiều hop: service A được phép gọi B không có nghĩa B được phép chuyển nguyên quyền của A sang C.

Bài học này hướng dẫn cách lập service trust inventory và data flow; xác minh workload identity bằng mTLS, certificate hoặc token; giới hạn audience, scope và resource; thiết kế authorization tại service đích; kiểm soát service mesh, gateway, broker và third-party integration; bảo vệ credential, endpoint và egress; phát hiện trust abuse; đồng thời kiểm thử identity, authorization, replay và trust boundary trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích trusted service và phân biệt network reachability với service identity.
- Lập inventory service-to-service theo caller, callee, purpose, data và owner.
- Vẽ data flow và xác định trust boundary qua nhiều service.
- Thiết kế workload identity và xác minh service principal.
- Sử dụng mTLS, certificate, token audience và scope đúng mục đích.
- Phân biệt authentication, authorization và delegation giữa các service.
- Giới hạn quyền của service account và workload identity.
- Bảo vệ message broker, event bus, queue và asynchronous consumer.
- Kiểm soát third-party service, webhook và external API.
- Phát hiện confused deputy, token forwarding, identity spoofing và trust transitivity.
- Quản lý certificate, token, secret rotation và revocation.
- Kiểm thử service trust, direct access, replay và authorization trong môi trường được duyệt.

## 1. Service trust trong kiến trúc phân tán

Service là thành phần phần mềm cung cấp chức năng qua API, RPC, message queue hoặc giao thức khác. Một service có thể chạy trong VM, container, Kubernetes, serverless platform, appliance hoặc môi trường của nhà cung cấp.

Ví dụ về service relationship:

- Web frontend gọi backend API.
- Order service gọi inventory và payment service.
- Application gọi identity provider.
- Worker nhận message từ broker rồi ghi dữ liệu.
- Service gọi cloud storage hoặc managed database.
- CI/CD deployment service gọi cloud control plane.
- Internal application gọi SaaS hoặc external API.

### 1.1. Trusted service không phải trusted network

Network policy quyết định đường kết nối có thể được thiết lập. Service identity xác định workload hoặc principal nào đang kết nối. Authorization quyết định principal đó được phép làm gì.

| Lớp | Câu hỏi | Cơ chế ví dụ |
|---|---|---|
| Network reachability | Có thể kết nối tới endpoint không? | Firewall, security group, NetworkPolicy |
| Service identity | Caller là workload nào? | mTLS, workload identity, signed token |
| Authentication | Bằng chứng identity có hợp lệ không? | Certificate/token verification |
| Authorization | Caller được phép action/resource nào? | RBAC, ABAC, policy engine |
| Data protection | Dữ liệu có được bảo vệ không? | TLS, encryption, minimization |
| Audit | Ai gọi gì, khi nào và kết quả? | Structured logs, traces, audit events |

Một kết nối thành công chỉ chứng minh đường mạng hoạt động. Nó không chứng minh caller có identity hợp lệ hoặc có quyền truy cập resource.

### 1.2. Service trust graph

~~~mermaid
flowchart LR
    U[User or client] --> F[Frontend service]
    F --> A[API service]
    A --> O[Order service]
    O --> I[Inventory service]
    O --> P[Payment service]
    O --> Q[Message broker]
    Q --> W[Worker service]
    W --> D[Data store]
    A --> ID[Identity provider]
    P --> X[External payment provider]
    T[Trust policy and identity] -.-> A
    T -.-> O
    T -.-> I
    T -.-> P
    L[Audit and telemetry] <-->|Events| A
    L <-->|Events| O
    L <-->|Events| W
~~~

Mỗi mũi tên là một quan hệ cần được mô tả. Cần ghi protocol, identity, token/certificate, action, data classification, endpoint, owner và cách thu hồi quyền.

### 1.3. Trust boundary

Trust boundary là ranh giới nơi mức tin cậy, quyền hoặc trách nhiệm bảo vệ thay đổi. Ví dụ:

- Public client tới frontend.
- Frontend tới internal API.
- Application tới payment provider.
- Service tới message broker.
- Workload tới cloud metadata hoặc control plane.
- Service account tới database.
- Organization tới SaaS provider.
- Production workload tới shared platform service.

Khi request vượt boundary, callee cần xác minh identity và authorization theo policy của chính nó. Không mặc định rằng request đã được một service trước đó kiểm tra đầy đủ.

## 2. Service inventory và trust contract

Không thể kiểm soát trust nếu tổ chức không biết service nào đang giao tiếp và vì sao.

### 2.1. Trường inventory

| Nhóm | Thông tin |
|---|---|
| Service identity | Service ID, workload identity, namespace |
| Ownership | Team owner, on-call, business owner |
| Runtime | VM, container, Kubernetes, serverless, SaaS |
| Environment | Dev, test, staging, production |
| Caller/callee | Source service và destination service |
| Purpose | Business action và use case |
| Protocol | HTTPS, gRPC, AMQP, Kafka, database protocol |
| Endpoint | DNS, service name, port, region |
| Authentication | mTLS, OIDC token, signed request, API key |
| Authorization | Action, resource, scope, tenant |
| Data flow | Data category, direction, volume, retention |
| Trust boundary | Internal, external, privileged, regulated |
| Credential | Certificate/key/secret reference, expiry |
| Network | Egress/ingress policy, private endpoint |
| Resilience | Timeout, retry, circuit breaker |
| Observability | Trace, audit event, alert |
| Lifecycle | Created, reviewed, deprecated, revoked |

Không ghi raw secret, token hoặc private key vào inventory. Dùng reference tới secret manager, certificate identifier hoặc principal ID.

### 2.2. Trust contract

Trust contract là thỏa thuận kỹ thuật và vận hành giữa caller và callee. Nó nên trả lời:

- Caller identity nào được chấp nhận?
- Identity được cấp bởi issuer hoặc authority nào?
- Caller được phép gọi action nào?
- Resource và tenant scope ra sao?
- Data nào được gửi hoặc nhận?
- Có cần user delegation hoặc approval không?
- Token/certificate có thời hạn bao lâu?
- Endpoint và protocol nào được phép?
- Timeout, retry và idempotency được thiết kế thế nào?
- Audit event và owner nào chịu trách nhiệm?
- Cách revoke trust khi một service bị compromise?

Contract cần được version hóa và review khi service, API, data classification hoặc permission thay đổi.

### 2.3. Service registry

Service registry hoặc catalog có thể lưu service ID, owner, endpoint và metadata. Cần bảo vệ quyền đăng ký và cập nhật để attacker không thể đăng ký service giả hoặc chiếm tên. DNS/service discovery cần xác thực nguồn cấu hình và giới hạn ai có thể thay đổi endpoint.

Không dùng tên DNS hoặc service label đơn lẻ làm bằng chứng identity. Tên chỉ giúp tìm endpoint; certificate/token mới cung cấp bằng chứng danh tính có thể xác minh.

## 3. Workload identity

Workload identity là danh tính gắn với service, process hoặc workload thay vì con người. Nó giúp service xác thực với service khác mà không cần dùng credential người thật hoặc shared password.

### 3.1. Identity attributes

Một workload identity có thể chứa:

- Subject/service principal ID.
- Issuer hoặc trust domain.
- Audience/destination.
- Namespace, workload hoặc runtime identity.
- Environment và deployment context.
- Expiry và key/certificate version.
- Scope hoặc role được policy liên kết.
- Attestation hoặc device/workload attributes nếu có.

Identity cần ổn định đủ để quản lý policy nhưng không nên gắn chặt với IP hoặc hostname có thể thay đổi.

### 3.2. Cấp phát identity

- Chỉ workload được xác minh mới được nhận identity.
- Dùng control plane hoặc identity provider được bảo vệ.
- Tách identity theo service và environment.
- Không tái sử dụng private key giữa workload.
- Dùng token/certificate ngắn hạn khi có thể.
- Ghi owner và purpose.
- Thu hồi identity khi workload bị xóa hoặc compromise.
- Giám sát việc tạo principal và thay đổi trust relationship.

### 3.3. SPIFFE/SPIRE và các hệ thống tương đương

SPIFFE định nghĩa mô hình identity cho workload, thường biểu diễn bằng SPIFFE ID và SVID. SPIRE là một implementation có thể xác minh workload và cấp SVID. Những hệ thống tương tự có thể cung cấp workload identity qua certificate hoặc token.

Khi dùng, cần quản lý trust domain, registration entry, selector, attestation, rotation và trust bundle. Không cấp identity rộng cho mọi workload trong một namespace nếu mỗi service có nhiệm vụ khác nhau.

## 4. Mutual TLS và certificate trust

Mutual TLS (mTLS) cho phép cả client và server xác minh certificate của phía còn lại trong quá trình thiết lập TLS. Nó giúp bảo vệ kênh và xác minh identity ở mức transport.

### 4.1. mTLS flow

~~~mermaid
sequenceDiagram
    participant A as Caller service
    participant B as Callee service
    participant CA as Trust authority
    A->>CA: Request workload certificate
    CA-->>A: Short-lived client certificate
    B->>CA: Obtain server certificate
    CA-->>B: Server certificate
    A->>B: TLS ClientHello
    B-->>A: Server certificate and proof
    A->>B: Client certificate and proof
    Note over A,B: Hai bên xác minh certificate và identity của peer
    A->>B: Authenticated application request
    B->>B: Apply authorization policy
~~~

mTLS bảo vệ kênh và xác minh peer identity. Service vẫn cần authorization ở application layer.

### 4.2. Certificate validation

Kiểm tra:

- Certificate chain tới trust anchor được phê duyệt.
- SAN/URI identity khớp service dự kiến.
- Certificate còn hiệu lực.
- Key usage và extended key usage phù hợp.
- Revocation hoặc trust bundle update được xử lý.
- Server/client không chấp nhận certificate từ CA không được tin cậy.
- Rotation không làm gián đoạn service.
- Private key được lưu trong secure storage hoặc HSM phù hợp.

Không chỉ kiểm tra certificate có chữ ký hợp lệ. Cần xác minh identity và mục đích certificate có phù hợp với service relationship không.

### 4.3. Trust bundle và CA lifecycle

Tổ chức có thể có nhiều trust domain hoặc CA cho môi trường khác nhau. Tách trust bundle theo environment và purpose. Khi CA bị compromise, cần có quy trình thu hồi, phát hành lại certificate và cập nhật trust bundle. Tránh một root CA có quyền cấp mọi identity trên toàn hệ thống nếu không cần.

## 5. Token-based service authentication

OAuth 2.0 client credentials hoặc workload identity federation thường được dùng để cấp access token cho service-to-service request. Token cần được giới hạn cho destination và action cụ thể.

### 5.1. Token validation

Callee cần kiểm tra:

- Signature hoặc introspection result.
- Issuer.
- Audience.
- Expiry và not-before.
- Scope/role.
- Subject/client identity.
- Token type và intended use.
- Tenant/resource binding nếu có.
- Revocation hoặc policy version theo khả năng.

Không chỉ decode JWT rồi tin claim. Decode không xác minh chữ ký. Không chấp nhận token có audience dành cho service khác.

### 5.2. Audience restriction

Audience giúp giới hạn token tới resource server cụ thể. Nếu token dành cho inventory service được dùng tại payment service, có thể xảy ra token substitution hoặc confused deputy. Mỗi service nên yêu cầu audience của chính nó và không chấp nhận token được cấp cho API khác.

### 5.3. Scope và permission

Scope nên phản ánh action cụ thể, ví dụ:

- inventory.read
- order.status.update
- payment.authorize
- document.metadata.read

Scope cần gắn với resource và tenant policy. Một token có scope rộng như admin:* làm tăng blast radius. Không cấp quyền đọc và ghi toàn hệ thống cho service chỉ cần một action nhỏ.

### 5.4. Token exchange và delegation

Nếu service A gọi B thay mặt user, cần phân biệt:

- A gọi B bằng identity của A.
- A gọi B với delegated user context.
- A truyền một user token nguyên bản.
- A đổi token qua token exchange để tạo token dành cho B.

Không chuyển token người dùng nguyên bản qua nhiều service nếu không cần. Token exchange cần giữ actor chain, subject, audience, scope và expiry. Callee phải biết cả service caller và user subject khi policy cần cả hai.

## 6. Authentication khác authorization

Authentication xác minh caller là service nào. Authorization quyết định service đó được phép làm gì.

Ví dụ, inventory service có thể xác thực order service qua mTLS. Điều đó không tự động cho phép order service xóa mọi inventory item. Cần policy cụ thể như đọc trạng thái stock cho SKU thuộc order đang xử lý.

### 6.1. Authorization dimensions

- Principal: service identity và delegated user nếu có.
- Action: read, write, approve, publish, delete.
- Resource: object, collection, tenant, topic, database.
- Context: environment, request purpose, time, risk.
- Relationship: service owner, workload group, tenant membership.
- Data classification: public, internal, confidential, restricted.

### 6.2. Policy enforcement point

Enforce authorization ở service đích hoặc policy enforcement point được service đích tin cậy. Gateway có thể thực hiện coarse-grained check nhưng không nên thay object-level authorization ở callee.

### 6.3. Default-deny

Nếu identity không rõ, token invalid, policy lookup lỗi hoặc resource scope không khớp, từ chối. Không fallback sang anonymous/internal trust chỉ để request tiếp tục.

## 7. Service mesh

Service mesh có thể cung cấp mTLS, service identity, traffic policy, telemetry và retry. Nó giảm nhu cầu tự triển khai một số control ở từng service nhưng không thay thế application authorization.

### 7.1. Mesh controls

- mTLS strict mode khi phù hợp.
- Service identity theo workload.
- AuthorizationPolicy theo principal, namespace, method và path.
- Egress gateway cho external traffic.
- Certificate rotation tự động.
- Telemetry và access log.
- Policy rollout có kiểm thử.
- Control plane được bảo vệ và audit.

### 7.2. Mesh bypass

Rà soát:

- Workload có thể truy cập trực tiếp port của application không?
- Sidecar có bị bỏ qua bởi hostNetwork hoặc excluded port không?
- Node hoặc host có thể gọi service mà không qua mesh không?
- External load balancer có route thẳng tới pod không?
- Policy có áp dụng cho mọi namespace và workload không?
- Service có listener phụ không được mesh bảo vệ không?

Nếu service tin rằng mesh đã xác thực caller, cần bảo đảm mọi đường tới listener đều nằm trong trust model. Không giả định sidecar tồn tại là mọi traffic đã được bảo vệ.

### 7.3. Application authorization vẫn cần thiết

Mesh policy có thể cho phép order service gọi inventory service, nhưng application vẫn cần kiểm tra SKU, tenant và business action. Mesh thường không có đầy đủ ngữ cảnh object-level để quyết định mọi quyền.

## 8. Service trust qua message broker và event bus

Asynchronous communication có trust boundary khác request-response. Producer gửi message, broker lưu/chuyển tiếp và consumer xử lý sau đó. Identity của producer và message origin cần được bảo vệ.

### 8.1. Producer và consumer identity

- Xác thực producer với broker.
- Xác thực consumer và giới hạn topic/queue.
- Tách quyền publish và consume.
- Giới hạn topic theo business domain.
- Dùng TLS/mTLS hoặc cơ chế identity của broker.
- Không dùng shared broker admin credential trong ứng dụng.
- Audit ACL và topic configuration.

### 8.2. Message integrity và provenance

Message nên có schema/version, event ID, producer identity hoặc provenance metadata phù hợp. Nếu message đi qua nhiều broker hoặc bridge, cần xác định trust boundary và giữ lại thông tin origin. Không tin header do producer không xác thực tự khai báo.

### 8.3. Replay và duplicate

Message có thể được giao lại, consumer có thể retry và event có thể bị replay. Dùng event ID, idempotency, timestamp/expiry hoặc sequence policy phù hợp. Không giả định broker delivery exactly-once cho mọi hệ thống.

### 8.4. Consumer authorization

Consumer cần xác minh message thuộc topic và producer được phép. Không thực hiện side effect nhạy cảm chỉ dựa trên payload. Nếu event yêu cầu thay đổi quyền hoặc giao dịch, xác minh provenance, schema, signature nếu cần và business invariant.

## 9. Third-party và external service

Service bên ngoài không nằm trong cùng trust domain. Một API key hợp lệ hoặc TLS connection không chứng minh vendor xử lý dữ liệu theo đúng purpose.

### 9.1. Vendor trust review

- Vendor identity và security contact.
- API endpoint và domain ownership.
- Data processing purpose.
- Data classification và residency.
- Subprocessor và onward transfer.
- Authentication và authorization model.
- Credential rotation và revocation.
- Incident notification.
- Availability, retry và rate limit.
- Logging, audit và support access.
- Contract, retention và deletion.

### 9.2. External API controls

- Egress allowlist hoặc proxy.
- TLS certificate validation.
- Token scope và quota.
- Request signing nếu giao thức yêu cầu.
- Timeout và response size limit.
- Validate response schema.
- Không tin redirect tới arbitrary host.
- Không đưa secret hoặc PII vào URL.
- Redact request/response log.
- Circuit breaker và retry budget.

### 9.3. Webhook trust

Webhook inbound cần xác minh signature theo raw body và thuật toán vendor công bố, timestamp và replay protection. Không chỉ tin source IP hoặc User-Agent. Webhook secret cần riêng theo endpoint/environment và được rotate.

## 10. Trust transitivity và confused deputy

Trust transitivity xảy ra khi service được tin bởi một service khác rồi quyền đó được truyền tiếp mà không có kiểm tra độc lập. Confused deputy xuất hiện khi service có quyền cao bị caller thuyết phục dùng quyền của chính nó cho mục đích caller không được phép.

### 10.1. Ví dụ confused deputy

Một reporting service có quyền đọc dữ liệu của nhiều tenant. User gọi reporting API và truyền tenant ID trong request. Nếu service dùng credential rộng của chính nó mà không kiểm tra user có quyền với tenant đó, service trở thành confused deputy và trả dữ liệu vượt quyền.

### 10.2. Kiểm soát delegation

- Phân biệt actor service và subject user.
- Giới hạn token audience và scope.
- Không dùng credential của service thay quyền user nếu chưa có policy.
- Kiểm tra tenant/resource relationship tại callee.
- Ghi delegation chain và approval.
- Không tin tenant ID hoặc role do caller tự gửi.
- Giới hạn service identity theo resource/action cần thiết.
- Tránh token forwarding không có mục đích.

### 10.3. Trust chain

Với chuỗi A → B → C, cần xác định:

- B gọi C bằng identity của B hay delegated identity của A?
- C có cần biết actor ban đầu không?
- Scope nào được giữ lại?
- Token có audience cho C không?
- B có thể mở rộng quyền của A không?
- Audit có thể truy vết A → B → C không?

Không tự động truyền toàn bộ quyền của A sang C chỉ vì A được phép gọi B.

## 11. Endpoint discovery, DNS và network trust

Service discovery tìm endpoint để kết nối. Endpoint có thể thay đổi do autoscaling, failover, DNS, load balancer hoặc deployment. Cần bảo vệ cả discovery và kết nối.

### 11.1. DNS và service registry

- Giới hạn ai được đăng ký hoặc cập nhật service.
- Xác minh registry source và authentication.
- Kiểm tra DNS record change và ownership.
- Không coi hostname là identity.
- Dùng certificate identity khớp service name/trust domain.
- Theo dõi endpoint thay đổi ngoài deployment.
- Bảo vệ internal DNS và split-horizon configuration.

### 11.2. Egress control

Service chỉ nên kết nối tới dependency cần thiết. Giới hạn egress theo domain/service, port và protocol. Dùng egress gateway/proxy khi phù hợp. Theo dõi DNS lookup và outbound destination mới.

### 11.3. SSRF và metadata service

Nếu service nhận URL từ user hoặc service khác, nó có thể bị lợi dụng để gọi internal service, metadata endpoint hoặc management API. Validate destination, chặn private/link-local/metadata ranges theo policy, xử lý redirect an toàn và áp egress restriction. Không để một service có quyền truy cập metadata credential rộng hơn use case.

### 11.4. Network segmentation

Tách management plane, data plane và public ingress. Network segmentation giảm khả năng kết nối nhưng không thay service authentication. Một workload trong cùng subnet vẫn phải chứng minh identity.

## 12. Credential và key lifecycle

Service trust dựa trên certificate, token, API key hoặc secret. Cần quản lý phát hành, lưu trữ, rotation và thu hồi.

### 12.1. Key management

- Dùng CA hoặc identity provider được phê duyệt.
- Private key không được nhúng trong source/image.
- Lưu key trong secure storage/HSM khi cần.
- Tách key theo service và environment.
- Dùng short-lived certificate/token.
- Rotate theo policy và khi có compromise.
- Revoke identity ngay khi workload bị xóa hoặc nghi ngờ bị xâm nhập.
- Audit issuance, renewal và revocation.

### 12.2. Rotation không đồng bộ

Khi rotate certificate, caller và callee có thể cập nhật ở thời điểm khác nhau. Hỗ trợ overlap window có kiểm soát, nhưng không duy trì certificate cũ quá lâu. Theo dõi phiên bản cert đang được dùng và thu hồi đúng thời điểm.

### 12.3. Secret bootstrap

Bootstrap secret cần dùng một lần hoặc có expiry. Sau khi workload nhận operational identity, thu hồi bootstrap secret. Không để bootstrap credential có quyền admin lâu dài.

## 13. Data flow và data protection

Trusted service thường trao đổi dữ liệu nhạy cảm. Trust relationship cần xác định loại dữ liệu và cách xử lý.

Ghi nhận:

- Data source và destination.
- Data category/classification.
- Purpose và legal/business basis.
- Fields cần thiết.
- Encryption in transit và at rest.
- Retention và deletion.
- Redaction/tokenization.
- Region/residency.
- Downstream service và subprocessor.
- Error/log/trace exposure.

### 13.1. Data minimization

Chỉ gửi field cần cho use case. Không truyền toàn bộ user object, credential hoặc internal metadata cho service không cần. Nếu service chỉ cần biết user đủ điều kiện hay không, có thể gửi decision hoặc minimal attribute thay vì toàn bộ hồ sơ.

### 13.2. Response trust

Response từ service khác vẫn là input không tin cậy cho business logic. Validate schema, range, enum và invariant. Xử lý timeout, malformed response, duplicate, stale data và unexpected status. Không dùng response từ external service để trực tiếp thực thi privileged command nếu chưa có validation.

### 13.3. Logs và traces

Distributed tracing có thể đưa header, user ID, token hoặc payload vào span attribute. Redact secret, PII và request body nhạy cảm. Dùng correlation ID không chứa credential và kiểm soát ai có thể xem trace.

## 14. Resilience và trust failure

Một service dependency không khả dụng có thể khiến ứng dụng chọn fallback không an toàn.

Cần xác định:

- Timeout và deadline.
- Retry count, backoff và jitter.
- Circuit breaker.
- Idempotency key.
- Queueing và dead-letter queue.
- Stale data policy.
- Fail-open/fail-closed decision.
- Fallback identity và authorization.
- Error response và sensitive detail.
- Dependency health và alert.

Với authorization, payment, identity hoặc secret service, không nên tự động fail-open khi policy service lỗi nếu hành động có thể gây vượt quyền. Xác định hành vi theo risk và business continuity, có emergency process riêng.

## 15. Logging, audit và monitoring

Service-to-service audit cần trả lời ai gọi ai, bằng identity nào, action nào, dữ liệu hoặc resource nào và kết quả ra sao.

### 15.1. Event fields

- Timestamp và event ID.
- Caller service principal.
- Callee service ID.
- Issuer, audience và authentication method.
- Action, scope và resource identifier đã giảm nhạy cảm.
- Request/correlation/trace ID.
- Source workload/namespace/environment.
- Policy decision và reason.
- Token/certificate key ID, không ghi secret.
- Response status, latency và retry count.
- Delegated user/actor chain nếu có.
- Egress destination hoặc broker topic khi phù hợp.

### 15.2. Detection signals

| Tín hiệu | Ý nghĩa cần điều tra |
|---|---|
| Unknown workload identity | Service mới hoặc identity giả |
| Certificate từ CA ngoài trust domain | Trust configuration sai |
| Token audience mismatch | Token substitution hoặc client config lỗi |
| Service gọi action ngoài scope | Privilege misuse |
| Caller mới xuất hiện trong service graph | Dependency hoặc endpoint drift |
| Direct backend traffic ngoài mesh/gateway | Trust boundary bypass |
| Egress tới domain mới | Endpoint substitution hoặc exfiltration |
| Service account dùng ngoài baseline | Credential compromise |
| Message từ producer không được phép | Broker ACL hoặc provenance failure |
| Tăng token exchange bất thường | Delegation abuse |
| Certificate cũ tiếp tục được dùng | Rotation/revocation gap |
| Authorization service fail-open | Policy enforcement weakness |

### 15.3. Metrics

Theo dõi request volume theo service ID, action, environment và outcome. Không dùng token hoặc raw user identifier làm metric label. Dùng logs/traces có access control để điều tra.

## 16. Kiểm thử trusted service trong phạm vi được duyệt

Kiểm thử cần dùng test service, identity và resource được cấp. Không giả mạo service production, thử certificate của bên thứ ba hoặc dò endpoint ngoài scope.

### 16.1. Identity tests

- Service không có certificate/token bị từ chối.
- Certificate hết hạn hoặc bị revoke bị từ chối.
- Certificate từ CA không tin cậy bị từ chối.
- Token sai issuer, audience hoặc signature bị từ chối.
- Workload identity thuộc service khác không được chấp nhận.
- Identity bị thu hồi không thể tạo kết nối mới theo policy.

### 16.2. Authorization tests

- Service chỉ gọi action được cấp.
- Token scope hẹp không gọi được action khác.
- Service không truy cập tenant/resource khác.
- User delegation giữ actor chain và scope.
- Caller không thể truyền role/tenant tùy ý.
- Policy lookup failure có hành vi fail-safe đúng thiết kế.

### 16.3. Network và endpoint tests

- Direct backend access ngoài entry point được phép bị chặn.
- Egress chỉ tới endpoint được duyệt.
- DNS/service registry update có audit.
- TLS validation thất bại khi certificate không hợp lệ.
- Redirect không dẫn tới host ngoài allowlist.
- SSRF test dùng URL nội bộ mô phỏng trong môi trường cô lập.

### 16.4. Broker tests

- Producer không được phép publish bị từ chối.
- Consumer chỉ đọc topic được cấp.
- Message malformed hoặc schema version không hỗ trợ bị quarantine.
- Duplicate/replay được xử lý theo idempotency policy.
- Message provenance được giữ qua bridge theo thiết kế.

### 16.5. Rotation và incident tests

- Certificate/token mới được cấp và sử dụng.
- Credential cũ bị revoke sau overlap window.
- Workload bị xóa làm identity bị thu hồi.
- Egress hoặc caller bất thường tạo alert.
- Incident response xác định được caller, callee và downstream flow.

### 16.6. Điều kiện dừng

Dừng kiểm thử nếu request chạm service hoặc tenant ngoài scope, gây side effect thật, truy cập dữ liệu nhạy cảm không được phép, thay đổi trust policy production hoặc làm gián đoạn broker/control plane. Ghi service ID, identity test, audience, action, endpoint, correlation ID và thời điểm; không lưu secret hoặc private key. Báo đầu mối theo Rules of Engagement.

## 17. Ứng phó khi trusted service bị compromise

Khi một service identity hoặc workload bị compromise, cần xác định trust relationships có thể bị lạm dụng.

### 17.1. Containment

1. Xác định service principal, workload, environment và credential.
2. Cô lập workload hoặc chặn traffic theo incident policy.
3. Revoke certificate, token, key hoặc service account.
4. Chặn egress và các action nhạy cảm liên quan.
5. Giữ audit, trace, broker và network evidence.
6. Kiểm tra token exchange và delegated access.
7. Không xóa workload/log trước khi bảo toàn evidence.

### 17.2. Scope analysis

- Liệt kê service mà workload đã gọi.
- Xác định action và resource được truy cập.
- Tìm token/certificate đã phát hành hoặc exchange.
- Xác định message đã publish và consumer đã xử lý.
- Kiểm tra secret và data store có thể truy cập.
- Tìm lateral movement hoặc privilege expansion.
- Xác định tenant/customer bị ảnh hưởng.
- Kiểm tra trust policy, service registry và DNS change.

### 17.3. Recovery

- Rebuild workload từ image sạch.
- Cấp identity và credential mới.
- Thu hồi mọi credential có thể bị lộ.
- Thu hẹp scope và cập nhật authorization policy.
- Revalidate trust relationship ở caller và callee.
- Replay/reconcile message theo idempotency policy nếu cần.
- Theo dõi egress, token usage và service graph.
- Cập nhật inventory, threat model và incident record.

## 18. Ví dụ: service-to-service trust policy

Một order service cần đọc inventory và yêu cầu payment authorization. Nó không cần quyền thay đổi inventory hoặc quản trị payment provider.

~~~yaml
service_trust:
  caller:
    service_id: order-service
    environment: production
    identity:
      type: workload_certificate
      trust_domain: platform.example
  callee:
    service_id: inventory-service
    audience: inventory-api
    endpoint: inventory.internal.example
    protocol: https
    mtls: required
  authorization:
    allowed_actions:
      - inventory.availability.read
    resource_scope: order_items_only
    tenant_binding: required
    default: deny
  data:
    allowed_fields:
      - sku
      - quantity
    prohibited_fields:
      - payment_secret
      - customer_auth_token
  network:
    egress_destination: inventory-service
    direct_public_access: denied
  credential:
    lifetime: short_lived
    rotation: managed
    revocation: required
  observability:
    audit: required
    trace: enabled
    secret_redaction: required
  owner: commerce-platform
~~~

Các field là metadata tham chiếu, không phải schema chuẩn của service mesh hoặc authorization engine. Cần ánh xạ sang workload identity provider, certificate authority, API policy, network controls và telemetry thực tế.

### 18.1. Request flow

1. Order service nhận request đã được xác thực và kiểm tra quyền user.
2. Workload identity cung cấp certificate/token cho inventory service.
3. Inventory service xác minh issuer, audience, expiry và identity.
4. Authorization kiểm tra action và resource scope.
5. Inventory trả về các field cần thiết.
6. Order service validate response và tiếp tục business flow.
7. Audit/trace ghi caller, callee, action và kết quả.
8. Payment call dùng identity và audience riêng, với permission khác.

Order service không được dùng token dành cho inventory để gọi payment API. Nó cũng không được chuyển toàn bộ quyền của user sang inventory nếu use case chỉ cần kiểm tra availability.

## 19. Sai lầm thường gặp

**Tin service vì nằm trong mạng nội bộ.** Internal workload có thể bị compromise. Xác minh identity và authorization ở từng service.

**Chỉ dùng mTLS rồi bỏ authorization.** Certificate hợp lệ không có nghĩa caller được phép mọi action. Kiểm tra permission và resource.

**Dùng một service account cho nhiều workload.** Không thể cô lập hoặc thu hồi theo từng service. Tách identity theo workload/purpose.

**Không giới hạn token audience.** Token có thể bị dùng tại service khác. Mỗi resource server phải kiểm tra audience.

**Chuyển token người dùng qua mọi hop.** Tăng nguy cơ lộ và mở rộng quyền. Dùng token exchange/delegation có scope khi cần.

**Tin DNS/service name là identity.** Endpoint có thể bị thay đổi. Xác minh certificate hoặc token identity.

**Tin gateway là hàng rào duy nhất.** Direct backend path có thể bỏ qua. Enforce policy ở callee và giới hạn network.

**Service mesh thay thế application authorization.** Mesh không hiểu đầy đủ object/business context. Kiểm tra quyền trong service đích.

**Dùng shared API key cho toàn bộ môi trường.** Một key lộ ảnh hưởng nhiều workload. Tách credential theo service và environment.

**Không bảo vệ message broker.** Producer giả có thể gửi event độc hại. Xác thực producer, ACL topic và kiểm tra provenance.

**Tin response từ service khác.** Service nội bộ hoặc vendor có thể trả dữ liệu lỗi/độc hại. Validate schema và business invariant.

**Retry vô hạn khi dependency lỗi.** Có thể tạo overload hoặc lặp side effect. Dùng timeout, retry budget, idempotency và circuit breaker.

**Không thu hồi trust khi workload bị xóa.** Certificate hoặc token vẫn có thể hoạt động. Tự động revoke identity và dọn ACL.

## 20. Quy trình rà soát trusted service

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê service, workload, broker, external API và owner.
2. Vẽ service graph và data flow theo caller/callee.
3. Xác định trust boundary, data classification và business purpose.
4. Ghi identity issuer, certificate/token, audience và expiry.
5. Kiểm tra mTLS/TLS, trust bundle, DNS và service registry.
6. Rà soát authorization theo action, resource, tenant và delegation.
7. Kiểm tra service account, secret, JIT identity và rotation.
8. Rà soát gateway, service mesh, direct backend, egress và SSRF.
9. Kiểm tra broker producer/consumer ACL, provenance và replay handling.
10. Đánh giá third-party service, webhook, data processing và subprocessor.
11. Xác minh audit, trace, alert và incident containment.
12. Kiểm thử invalid identity, wrong audience, scope mismatch, direct path và replay trong scope.
13. Thu hẹp permission, rotate/revoke credential và cập nhật trust contract.
14. Cập nhật service inventory khi endpoint, identity, data flow hoặc owner thay đổi.

Mỗi trust relationship cần có caller, callee, purpose, identity, action, resource scope, data, endpoint, owner và evidence. Khi service graph được liên kết với identity provider, policy, network telemetry và audit, tổ chức có thể phát hiện service mới, trust drift và đường đi vượt quyền trước khi sự cố lan qua nhiều hệ thống.

## Kết luận

Trusted service là quan hệ tin cậy có phạm vi giữa các workload, được thiết lập bằng identity có thể xác minh và authorization cụ thể. Network location, hostname hoặc certificate hợp lệ không tự cấp quyền truy cập mọi resource. Phòng vệ cần inventory đầy đủ, workload identity riêng, mTLS hoặc token có audience, permission theo action/resource, kiểm soát delegation, broker ACL, egress restriction, credential lifecycle và audit độc lập. Kiểm thử cần xác minh cả identity lẫn quyền, đường direct backend, replay và trust transitivity. Khi từng quan hệ service-to-service có owner, purpose và policy rõ ràng, tổ chức có thể giới hạn lateral movement và giảm tác động khi một workload bị compromise.
