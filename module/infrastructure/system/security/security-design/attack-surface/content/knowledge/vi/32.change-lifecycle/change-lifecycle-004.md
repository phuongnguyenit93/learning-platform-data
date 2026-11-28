# New endpoint review: đánh giá bảo mật trước khi đưa endpoint mới vào vận hành

New endpoint review là quá trình đánh giá một điểm truy cập mới hoặc thay đổi đáng kể của API/service trước khi endpoint được phát hành. Endpoint có thể là REST route, GraphQL field, gRPC method, webhook receiver, WebSocket channel, file upload/download, admin interface, event consumer hoặc cloud function trigger. Mỗi endpoint bổ sung một cách để client, user, workload hoặc hệ thống bên ngoài tương tác với ứng dụng, vì vậy có thể mở rộng attack surface và tạo thêm yêu cầu về identity, authorization, input validation, data handling, logging và lifecycle.

Một endpoint có thể được bảo vệ ở API gateway nhưng vẫn thiếu authorization ở service; có thể yêu cầu đăng nhập nhưng cho phép user truy cập object của tenant khác; có thể chỉ trả vài field trên giao diện nhưng response API chứa toàn bộ entity; hoặc có thể hoạt động đúng trong test nhưng bị public qua ingress sau khi deploy. Review cần đi theo toàn bộ đường đi từ nơi endpoint được khai báo đến nơi request được xử lý và dữ liệu được trả về.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần review endpoint theo owner, purpose, exposure, protocol, method, authentication, authorization, input/output schema, data classification, dependency, abuse control và evidence. Mục tiêu là endpoint mới có business purpose rõ ràng, chỉ mở cho caller phù hợp, chỉ xử lý dữ liệu cần thiết, có giới hạn tài nguyên, được quan sát và có kế hoạch version/deprecation.

## 1. Endpoint là gì và vì sao cần review?

Endpoint là một điểm giao tiếp mà một client hoặc hệ thống khác có thể gọi để yêu cầu dữ liệu, thực hiện hành động hoặc gửi sự kiện. Endpoint không chỉ là URL. Nó bao gồm protocol, method, route, message type, identity, schema, permission và hành vi xử lý.

Ví dụ:

- REST: GET /v1/orders/{id}, POST /v1/orders.
- GraphQL: field query.customer, mutation.updateProfile.
- gRPC: OrderService.GetOrder hoặc BillingService.CreateCharge.
- Webhook: endpoint nhận sự kiện từ payment provider.
- WebSocket: channel nhận lệnh hoặc stream dữ liệu.
- File API: upload document hoặc download report.
- Admin API: thay đổi feature flag, role hoặc cấu hình.
- Event consumer: subscription nhận message từ broker.
- Cloud function: trigger qua HTTP, queue hoặc storage event.

Endpoint review cần xác định endpoint mới làm thay đổi điều gì:

- Có thêm caller hoặc trust boundary mới không?
- Có thêm dữ liệu được truy cập hoặc truyền đi không?
- Có quyền mới hoặc side effect mới không?
- Có thay đổi public/private exposure không?
- Có thể tạo tải, chi phí hoặc side effect không giới hạn không?
- Có route cũ hoặc policy cũ bị bypass không?
- Có ảnh hưởng tenant, audit, retention hoặc compliance không?

## 2. Phạm vi của một endpoint review

Một endpoint cần được review ở nhiều lớp:

1. **Contract:** method, path, schema, status code và behavior.
2. **Exposure:** public, private, internal, partner hoặc management.
3. **Authentication:** caller chứng minh danh tính bằng cách nào?
4. **Authorization:** caller được phép làm gì trên resource cụ thể?
5. **Input handling:** dữ liệu đầu vào được parse, validate và normalize ra sao?
6. **Output/data handling:** field nào được trả, lưu, log hoặc chuyển tiếp?
7. **Business logic:** state transition, approval, idempotency và side effect.
8. **Abuse resistance:** rate limit, quota, pagination, timeout và resource limits.
9. **Dependencies:** service, database, queue, file store và third party.
10. **Operations:** audit, metrics, alert, versioning, rollback và deprecation.

Không nên chỉ review API specification. Cần đối chiếu specification với code, security middleware, gateway/ingress và runtime configuration.

## 3. Các loại endpoint và đặc điểm bảo mật

| Loại endpoint | Rủi ro cần review |
|---|---|
| Public read API | Enumeration, excessive data exposure, scraping, cache |
| Authenticated user API | BOLA/IDOR, field authorization, tenant isolation |
| Admin/management API | Privilege escalation, destructive action, audit |
| Webhook receiver | Signature validation, replay, source identity, idempotency |
| GraphQL | Field authorization, query complexity, alias/batch abuse |
| gRPC | Service identity, method authorization, message size |
| WebSocket | Handshake auth, origin, message authorization, long-lived session |
| File upload | Content validation, storage isolation, malware scanning |
| File download | Object authorization, signed URL expiry, content disclosure |
| Event consumer | Producer trust, schema, replay, poison message |
| Internal service API | Workload identity, direct route, confused deputy |
| Cloud function trigger | Trigger policy, execution role, event source trust |

Một endpoint internal vẫn có thể bị gọi bởi workload đã compromise. Không dùng nhãn internal để bỏ qua authentication, authorization hoặc input validation.

## 4. Endpoint inventory và owner

Trước khi review, ghi nhận endpoint vào inventory.

| Trường | Nội dung |
|---|---|
| Endpoint ID | Định danh duy nhất |
| Service/API | Tên service hoặc API |
| Method/protocol | HTTP method, GraphQL operation, gRPC method hoặc event type |
| Path/route | URL/path hoặc channel |
| Owner | Team và technical owner |
| Business purpose | Use case và consumer |
| Exposure | Public, private, internal, partner, admin |
| Environment | Development, staging, production |
| Authentication | Session, OAuth/OIDC, mTLS, workload identity hoặc signature |
| Authorization | Role, scope, object, field, tenant và business rule |
| Input schema | Field, type, size, enum và validation |
| Output schema | Field trả về và data classification |
| Side effects | Database write, queue, email, payment, file hoặc config |
| Dependencies | Downstream service, data store và third party |
| Abuse controls | Rate, quota, timeout, pagination và concurrency |
| Audit/monitoring | Event, metrics, request ID và alert |
| Lifecycle | Version, rollout, deprecation và removal |
| Evidence | API spec, code, tests, policy và runtime route |

Endpoint không có owner hoặc business purpose cần được làm rõ trước khi mở exposure.

## 5. Phát hiện endpoint mới và thay đổi route

Endpoint có thể được tạo ở nhiều nơi:

- Controller/router trong source code.
- GraphQL schema và resolver.
- gRPC service definition và server registration.
- API gateway route hoặc reverse proxy config.
- Ingress/Gateway API và service mesh.
- Webhook configuration trong third-party console.
- Cloud function trigger hoặc event subscription.
- Plugin, module hoặc framework tự đăng ký route.
- Admin/debug endpoint từ dependency.

### 5.1. Review theo diff

So sánh phiên bản trước và sau:

- Route mới hoặc method mới.
- Route cũ đổi exposure hoặc authentication.
- Thêm field vào request/response.
- Thêm resolver hoặc nested relationship.
- Thay đổi middleware/filter chain.
- Thêm dependency hoặc downstream call.
- Thay đổi port, ingress, gateway hoặc DNS.
- Thay đổi role/scope hoặc service account.

Không chỉ tìm file mới. Một thay đổi một dòng trong route config hoặc security matcher có thể làm endpoint cũ trở nên public.

### 5.2. Route shadowing và normalization

Review các trường hợp:

- Hai route trùng hoặc gần trùng nhau.
- Method override hoặc fallback route.
- Path normalization khác nhau giữa proxy và application.
- Case sensitivity và trailing slash.
- Encoded path separator hoặc double decoding.
- Wildcard route vô tình bao phủ admin path.
- API version prefix hoặc rewrite rule.

Gateway và backend cần hiểu path/method nhất quán. Một policy bảo vệ /admin/* có thể không đủ nếu proxy rewrite hoặc router chuẩn hóa path khác nhau.

## 6. Exposure và network path

Xác định endpoint được công bố ở đâu:

- Internet/public load balancer.
- Private load balancer hoặc private endpoint.
- API gateway/reverse proxy.
- Kubernetes Ingress/Gateway/Service.
- Service mesh internal route.
- VPN/bastion/admin network.
- Direct backend/host port.
- Third-party callback route.

Kiểm tra:

- Có đường truy cập trực tiếp bypass gateway không?
- Có IPv4 và IPv6 exposure không?
- Có DNS alias hoặc alternate hostname không?
- Có route staging/dev bị trỏ nhầm vào production?
- Có port management hoặc debug được publish không?
- Firewall/security group có giới hạn source và destination không?
- TLS/mTLS được áp dụng trên từng hop cần thiết không?

Private network không thay authentication. Public endpoint không mặc nhiên không an toàn nếu được thiết kế đúng, nhưng cần threat model và controls tương ứng.

## 7. Authentication: xác minh caller

Endpoint cần xác định caller type:

- Anonymous/public user.
- Authenticated end user.
- Partner/client application.
- Internal service/workload.
- Operator/admin.
- Webhook provider hoặc event producer.

Chọn cơ chế theo caller:

- Session cookie cho browser/BFF.
- OAuth/OIDC access token cho API.
- mTLS hoặc workload identity cho service-to-service.
- Signature verification cho webhook.
- Short-lived signed URL cho file access khi phù hợp.
- Strong authentication/MFA cho management action.

Kiểm tra issuer, audience, expiry, signature, token type, scope, client identity và authentication context theo protocol. Không chấp nhận ID token như access token. Không tin identity header do client gửi nếu chưa được trusted proxy xác minh và loại bỏ header giả.

### 7.1. Anonymous endpoint

Nếu endpoint cho phép anonymous:

- Ghi rõ lý do nghiệp vụ.
- Giới hạn dữ liệu public.
- Không trả thông tin nội bộ hoặc object có thể suy ra danh tính.
- Áp dụng rate limit và abuse detection.
- Kiểm tra cache/CDN và CORS behavior.
- Không cho anonymous thực hiện side effect nhạy cảm.

### 7.2. Service identity

Service endpoint cần identity riêng theo workload. Không dùng shared API key hoặc một credential quản trị cho nhiều service. Giới hạn audience, scope, lifetime và network path.

## 8. Authorization theo function, object, field và tenant

Authentication chỉ xác minh caller. Authorization xác định caller được phép thực hiện hành động nào trên resource nào.

Kiểm tra:

- Function/endpoint permission.
- Object/record ownership.
- Field/property read/write permission.
- Tenant/organization boundary.
- Relationship, assignment và purpose.
- Workflow state và separation of duties.
- Downstream authorization khi service gọi service khác.

Ví dụ user được gọi GET /orders/{id} không có nghĩa user được xem mọi order. Server phải kiểm tra order thuộc user/tenant hợp lệ. Response chỉ trả field user được phép xem.

### 8.1. Read và write

Không suy ra quyền write từ quyền read. POST, PUT, PATCH và DELETE cần policy riêng. Dùng input DTO allowlist; không bind trực tiếp request body vào entity có field role, tenant, owner, status hoặc approval.

### 8.2. Nested resource

Nếu endpoint trả nested customer, payment, attachment hoặc admin metadata, kiểm tra object và field con riêng. Quyền truy cập parent không tự động cấp quyền cho mọi child object.

## 9. Input validation và schema

Mọi input từ client, partner hoặc message producer đều phải được xem là không tin cậy.

Review:

- Required/optional field.
- Type, format, range và length.
- Enum/allowlist.
- Unknown field behavior.
- Nested object depth và collection size.
- Unicode, normalization và canonicalization.
- Numeric overflow, precision và date/time zone.
- File size, content type và file signature.
- Path, URL, hostname và redirect target.
- Request body size và parser limits.

Validation cần thực hiện phía server. Client-side validation chỉ hỗ trợ trải nghiệm, không phải security boundary.

### 9.1. Injection và unsafe interpretation

Kiểm tra endpoint có dùng input để tạo:

- SQL/NoSQL query.
- Shell/process argument.
- Template/expression.
- LDAP/filter query.
- File path hoặc archive extraction.
- URL/network request.
- HTML/JavaScript output.
- Deserialization hoặc dynamic class loading.

Dùng parameterized query, safe API, allowlist và output encoding theo context. Không xây query hoặc command bằng cách nối chuỗi input.

### 9.2. SSRF và callback URL

Endpoint nhận URL, webhook destination, import source hoặc image URL cần kiểm soát:

- Scheme và hostname allowlist.
- DNS resolution và IP range.
- Redirect handling.
- Private/link-local/metadata address.
- Egress policy.
- Timeout, response size và content type.
- Rebinding và DNS change trong quá trình request.

Không cho endpoint fetch URL tùy ý từ caller nếu use case không cần.

## 10. Output, data minimization và response handling

Endpoint chỉ nên trả dữ liệu cần thiết cho use case:

- Dùng response DTO/projection allowlist.
- Áp dụng field-level authorization.
- Mask/omit/tokenize field nhạy cảm.
- Không trả stack trace, internal hostname hoặc debug detail.
- Giới hạn error detail và phân biệt lỗi nội bộ/public.
- Kiểm tra pagination, sorting, filtering và aggregation.
- Đặt Cache-Control phù hợp với dữ liệu cá nhân.
- Không để response riêng tư vào shared cache.

Review cả response lỗi, header, redirect, metadata, file name và content disposition.

## 11. Abuse resistance: rate, quota và resource limits

Endpoint có thể bị lạm dụng ngay cả khi authentication và authorization đúng.

Kiểm soát:

- Rate limit theo principal, client, tenant và IP khi phù hợp.
- Quota theo business operation.
- Request/body size limit.
- Pagination và maximum page size.
- Query complexity/depth cho GraphQL.
- Timeout và concurrency limit.
- Upload/download size và bandwidth.
- Throttling cho expensive operation.
- Idempotency key cho thao tác tạo side effect.
- Circuit breaker và bounded retry.

Không chỉ dựa vào IP rate limit vì nhiều user có thể dùng chung NAT hoặc attacker có thể phân tán nguồn. Với endpoint nhạy cảm, ưu tiên identity-aware quota.

## 12. CSRF, CORS và browser behavior

Nếu endpoint sử dụng cookie/session:

- Bảo vệ request thay đổi trạng thái bằng CSRF token hoặc cơ chế phù hợp.
- Cookie có Secure, HttpOnly và SameSite phù hợp.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Xác minh Origin/Referer khi phù hợp.

CORS kiểm soát việc browser cho phép JavaScript đọc response từ origin khác; CORS không phải authentication hay authorization và không ngăn mọi dạng CSRF.

Nếu endpoint dành cho browser:

- Allowlist origin cụ thể.
- Không phản chiếu Origin tùy ý khi gửi credential.
- Hạn chế method/header.
- Không bật wildcard credentials.
- Kiểm tra preflight và cache behavior.

## 13. Webhook, callback và event endpoint

Webhook receiver cần xác minh nguồn gửi và chống replay:

- Signature/HMAC hoặc asymmetric signature theo provider contract.
- Key rotation và secret storage.
- Timestamp tolerance và replay protection.
- Event ID/idempotency.
- Schema validation và versioning.
- Payload size limit.
- Source identity/network control nếu provider hỗ trợ.
- Retry và duplicate delivery behavior.
- Không tin field user/tenant chỉ vì nằm trong payload đã ký; vẫn kiểm tra mapping nghiệp vụ.

Callback endpoint cần state/nonce hoặc correlation token phù hợp với protocol. Không chấp nhận redirect hoặc callback URL tùy ý.

## 14. File upload và download endpoint

### 14.1. Upload

- Giới hạn size, số file và số request đồng thời.
- Kiểm tra extension, MIME và file signature.
- Không tin tên file hoặc path do client gửi.
- Lưu ngoài web root hoặc trong object storage riêng.
- Quét malware và xử lý file không tin cậy.
- Giới hạn archive expansion và decompression bomb.
- Không execute hoặc render file upload ngay lập tức.
- Kiểm tra quyền object và tenant trước khi lưu.

### 14.2. Download

- Kiểm tra quyền theo từng object/file.
- Signed URL có expiry ngắn và scope cụ thể.
- Không dùng predictable path làm authorization.
- Kiểm tra Content-Disposition và content type.
- Không cache file nhạy cảm ở CDN/shared cache.
- Audit download và bulk export.

## 15. GraphQL, gRPC và WebSocket

### 15.1. GraphQL

- Authorization tại field resolver, bao gồm nested field.
- Giới hạn depth, complexity, alias và batch size.
- Kiểm tra fragment và subscription.
- Không dựa vào schema introspection để bảo vệ field.
- Áp dụng tenant/object policy ở resolver/data access.

### 15.2. gRPC

- Xác minh service identity và mTLS khi phù hợp.
- Authorization theo method và resource.
- Giới hạn message size, deadline và concurrency.
- Kiểm tra reflection service có được expose không.
- Validate protobuf semantic constraints và nested collection.
- Không tin metadata/header do client tự khai báo làm identity.

### 15.3. WebSocket

- Authentication tại handshake và refresh/re-auth theo session lifecycle.
- Kiểm tra Origin.
- Authorization cho từng message/action, không chỉ lúc mở socket.
- Giới hạn frame size, message rate và connection count.
- Xử lý session revoke và user disable trên connection đang mở.
- Không phát broadcast data sang tenant/channel không đúng.

## 16. Business logic và side effect

Endpoint cần mô tả rõ state transition:

- Tạo, sửa, hủy, approve, refund, transfer hoặc publish.
- Idempotency và duplicate request.
- Optimistic locking/version.
- Transaction boundary và partial failure.
- Separation of duties.
- Approval và step-up authentication.
- Replay và time-of-check/time-of-use.

Một endpoint trả 403 sau khi đã enqueue job hoặc ghi một phần dữ liệu vẫn có side effect. Kiểm tra authorization trước side effect và bảo đảm transaction/compensation theo contract.

## 17. Downstream dependency và confused deputy

Endpoint có thể dùng service identity mạnh hơn caller để truy cập database, storage hoặc provider. Đây là đường confused deputy nếu service không giữ actor, tenant và purpose.

Kiểm tra:

- Downstream nào được gọi?
- Service identity có quyền gì?
- Token được forward hay exchange?
- Audience và scope có giới hạn không?
- User/actor gốc được giữ trong audit không?
- Có thể gọi direct backend bypass gateway không?
- Input có thể điều khiển resource hoặc URL đích không?
- Timeout/retry có gây duplicate side effect không?

Chỉ cấp service identity quyền cần thiết và xác minh authorization ở nơi resource được truy cập.

## 18. Logging, audit và monitoring

Endpoint mới cần log metadata đủ để điều tra:

- Endpoint ID, method/operation và version.
- Principal, client/workload và tenant.
- Resource reference và action.
- Allow/deny, policy version và reason code an toàn.
- Request ID, trace ID, timestamp và source.
- Latency, response status, payload size và quota.
- Downstream service và side effect reference.

Không log Authorization header, cookie, token, secret, password, full PII hoặc payload nguyên vẹn. Dùng redaction và structured logging.

Tạo alert cho:

- Tăng 401/403 bất thường.
- Enumeration hoặc access denied lặp lại.
- Request rate/size bất thường.
- Export/download lớn.
- Endpoint admin được gọi từ source mới.
- Thay đổi route/exposure ngoài change window.
- Validation error hoặc schema probing tăng đột biến.

## 19. API versioning, rollout và deprecation

Endpoint mới cần lifecycle rõ:

- API version và compatibility policy.
- Feature flag hoặc staged rollout khi phù hợp.
- Canary/limited audience.
- Rollback path.
- Consumer inventory.
- Deprecation notice và sunset date.
- Monitoring adoption và error rate.
- Removal plan cho route, permission và credential cũ.

Khi thay đổi route hoặc schema, review cả consumer cũ, mobile client chưa nâng cấp, partner integration và background job.

## 20. Kiểm thử endpoint trước release

Test plan cần bao gồm:

- Authentication positive/negative.
- Authorization theo role, object, field và tenant.
- Input schema, boundary values và malformed input.
- Rate, quota, timeout, pagination và resource exhaustion.
- CSRF/CORS nếu có browser cookie.
- SSRF/redirect nếu endpoint nhận URL.
- Webhook signature/replay nếu là callback.
- File validation nếu có upload/download.
- Downstream identity, audience và side effect.
- Logging redaction và audit.
- Cache behavior và error response.
- Direct backend bypass và network exposure.

Dùng test identity, tenant và dữ liệu giả lập. Không thử privilege escalation hoặc tải dữ liệu khách hàng thật trên production nếu chưa có phạm vi được phê duyệt.

## 21. Ví dụ thực tế: endpoint export báo cáo mới

Một nhóm bổ sung POST /v2/reports/export để người dùng tải báo cáo đơn hàng. Endpoint nhận date range, tenant ID và danh sách field; backend tạo job bất đồng bộ, lưu file vào object storage rồi trả download URL.

### 21.1. Rủi ro cần review

- Caller có thể gửi tenant ID khác.
- Field list có thể yêu cầu email, phone hoặc internal note.
- Date range quá rộng có thể tạo job tốn tài nguyên.
- Job chạy bằng service identity có quyền đọc nhiều tenant.
- Event queue có thể chứa toàn bộ filter/payload.
- Download URL có thể sống lâu hoặc không gắn với user/tenant.
- File có thể bị cache hoặc giữ lại sau khi quyền bị thu hồi.

### 21.2. Thiết kế kiểm soát

1. Lấy tenant từ authenticated context và kiểm tra membership.
2. Allowlist field theo role và purpose.
3. Giới hạn date range, record count và concurrent export.
4. Worker dùng identity riêng, query theo tenant scope.
5. Queue message chỉ chứa job reference và context đã xác minh.
6. File lưu private, mã hóa và có retention.
7. Download URL ngắn hạn, scope cho đúng file và principal.
8. Audit người tạo job, người tải, field group và record count.
9. Revalidate quyền khi job thực thi nếu policy có thể thay đổi.
10. Xóa file và revoke URL theo retention/incident policy.

## 22. Hồ sơ review endpoint

| Trường | Nội dung |
|---|---|
| Review ID | Định danh review |
| Endpoint ID | Service, method, path hoặc operation |
| Owner | Team chịu trách nhiệm |
| Purpose/consumer | Use case và caller |
| Exposure | Public/private/internal/partner/admin |
| Identity | Authentication mechanism và principal |
| Authorization | Function/object/field/tenant/workflow |
| Input/output | Schema, classification và validation |
| Dependencies | Downstream, database, queue, third party |
| Abuse controls | Rate, quota, timeout, size, idempotency |
| Data handling | Cache, log, retention, export và deletion |
| Evidence | Spec, code, policy, test và deployment config |
| Findings | Risk, severity, owner và due date |
| Decision | Approve, approve with conditions, reject |
| Lifecycle | Version, rollout, rollback và deprecation |

## 23. Quy trình New endpoint review

1. **Nhận yêu cầu:** purpose, owner, consumer và business action.
2. **Đọc contract:** method, path, protocol, schema và response.
3. **Xác minh exposure:** gateway, ingress, load balancer, direct route và environment.
4. **Review identity:** caller type, authentication, token/certificate và audience.
5. **Review authorization:** function, object, field, tenant và workflow.
6. **Review input/output:** schema, validation, data minimization và error handling.
7. **Review abuse:** rate, quota, size, timeout, pagination và idempotency.
8. **Review dependencies:** downstream identity, network, secret, queue và third party.
9. **Review operations:** logging, alert, metrics, versioning, rollback và deprecation.
10. **Chạy test matrix:** positive/negative và abuse cases trong phạm vi.
11. **Ghi quyết định:** findings, conditions, owner và evidence.
12. **Xác minh sau deploy:** route runtime, exposure, audit và behavior thực tế.

## 24. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Endpoint có owner và purpose | Có record và consumer |
| Public route | Có business need và policy phù hợp |
| Anonymous caller | Chỉ truy cập dữ liệu public và chức năng được duyệt |
| Token sai issuer/audience/expiry | Bị từ chối |
| User truy cập object tenant khác | Bị từ chối |
| Field không được phép trong request | Bị từ chối hoặc xử lý theo contract rõ |
| Response DTO | Không lộ field ngoài allowlist |
| Nested object | Authorization được kiểm tra riêng |
| Input malformed/oversized | Bị từ chối có kiểm soát |
| Query/URL input | Không tạo injection hoặc SSRF path |
| Cookie-authenticated mutation | CSRF protection hoạt động |
| CORS | Chỉ origin được duyệt |
| Webhook | Signature, timestamp và replay được kiểm tra |
| File upload/download | Size, content, object access và retention được kiểm soát |
| Rate/complexity | Có quota và giới hạn tài nguyên |
| Downstream call | Workload identity, audience và scope đúng |
| Direct backend route | Không bypass policy của gateway |
| Logs/traces | Không chứa token hoặc secret |
| Cache | Không chia sẻ response riêng tư sai principal |
| Rollback/deprecation | Có owner, version và kế hoạch |

## 25. Sai lầm thường gặp

- **Chỉ review OpenAPI/GraphQL schema:** bỏ sót gateway, middleware và runtime route.
- **Chỉ yêu cầu đăng nhập:** không kiểm tra object, field và tenant.
- **Tin client-side validation:** request có thể bị sửa.
- **Serialize entity trực tiếp:** field mới có thể tự động bị lộ.
- **Forward token đến mọi downstream:** sai audience và privilege coupling.
- **Coi internal endpoint là trusted:** workload nội bộ vẫn có thể bị compromise.
- **Dùng CORS thay authorization:** CORS không xác minh quyền resource.
- **Không kiểm tra side effect:** request bị từ chối nhưng job/write đã xảy ra.
- **Bỏ qua WebSocket/message consumer:** authorization chỉ được kiểm tra ở handshake hoặc lúc subscribe.
- **Không giới hạn expensive operation:** endpoint hợp lệ vẫn có thể gây resource exhaustion.
- **Không review cache và export:** dữ liệu đi ra ngoài response path.
- **Không kiểm tra route bypass:** backend có thể được gọi trực tiếp.
- **Không có owner/lifecycle:** endpoint cũ tiếp tục tồn tại sau khi consumer biến mất.

## 26. Tự kiểm tra

1. Endpoint bao gồm những thành phần nào ngoài URL?
2. Vì sao endpoint mới làm tăng attack surface?
3. Cần review exposure và direct backend route như thế nào?
4. Authentication và authorization khác nhau ra sao?
5. Vì sao phải kiểm tra object, field và tenant?
6. Input schema cần kiểm tra type, size, normalization và unknown field thế nào?
7. CORS và CSRF giải quyết những vấn đề khác nhau nào?
8. Webhook cần signature, replay protection và idempotency ra sao?
9. GraphQL, gRPC và WebSocket có các điểm review riêng nào?
10. Làm thế nào phát hiện confused deputy ở downstream call?
11. Endpoint export cần bảo vệ queue, file và download URL như thế nào?
12. Sau deploy cần xác minh những gì ngoài việc test code pass?

Khi trả lời được các câu hỏi này, bạn có thể review một endpoint từ contract đến runtime, xác định caller và trust boundary, kiểm tra authorization trên resource/field/tenant, giới hạn input và abuse, bảo vệ downstream và dữ liệu, đồng thời lập kế hoạch giám sát và deprecation. Endpoint mới chỉ nên được đưa vào vận hành khi có owner, purpose, policy, evidence và lifecycle rõ ràng.
