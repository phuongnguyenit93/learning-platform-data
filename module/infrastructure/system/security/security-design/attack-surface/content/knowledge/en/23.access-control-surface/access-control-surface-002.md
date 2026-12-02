# Authenticated route

## Mục tiêu bài học

Sau bài này, bạn có thể lập inventory các route yêu cầu danh tính đã xác thực; phân biệt authentication với authorization; xác định đúng ranh giới thực thi policy giữa gateway, middleware và handler; đánh giá rủi ro từ token, session, route matching, proxy header và tenant context; đồng thời thiết kế kiểm soát theo nguyên tắc deny-by-default, least privilege và kiểm tra quyền trên từng tài nguyên. Bạn cũng sẽ biết cách xử lý lỗi xác thực an toàn, bảo vệ route cho browser/API/service-to-service, giám sát thay đổi và kiểm thử trong phạm vi được phê duyệt.

## 1. Authenticated route là gì?

**Authenticated route** là endpoint hoặc tuyến xử lý chỉ được phép tiếp tục khi request mang một danh tính hợp lệ theo cơ chế xác thực đã được hệ thống chấp nhận. Route có thể là HTTP endpoint, RPC method, WebSocket handshake hoặc một operation được expose qua API gateway.

Ví dụ:

- `GET /me` trả thông tin của người dùng hiện tại.
- `GET /orders/{id}` chỉ cho phép người dùng đã đăng nhập đọc đơn hàng mà họ có quyền xem.
- `POST /admin/users` yêu cầu danh tính nhân viên và quyền quản trị phù hợp.
- `POST /internal/jobs` chỉ nhận request từ service identity được phép.
- `WS /notifications` yêu cầu xác thực trước khi thiết lập WebSocket connection.

Authenticated route là một phần quan trọng của access-control surface. Nếu route bị bỏ sót khỏi middleware, dùng sai loại token, tin header do client tự gửi hoặc chỉ xác thực mà không kiểm tra quyền trên object, dữ liệu và chức năng có thể bị truy cập trái phép.

Một route được gọi là “protected” trong tài liệu hoặc UI chưa chắc đã được bảo vệ ở runtime. Cần xác minh request thực tế đi qua router nào, middleware nào, policy nào và handler nào.

## 2. Authentication và authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication (xác thực):** request thuộc về ai hoặc workload nào? Ví dụ user `sub=123`, service account `billing-worker` hoặc client certificate tương ứng một workload.
- **Authorization (ủy quyền):** danh tính đó được phép thực hiện hành động nào trên tài nguyên nào, trong tenant hoặc ngữ cảnh nào?

Xác thực thành công không đồng nghĩa request được phép. Một người dùng đã đăng nhập vẫn có thể không có quyền xem đơn hàng của người khác, sửa cấu hình quản trị hoặc đọc dữ liệu tenant khác.

| Câu hỏi | Kiểm soát tương ứng | Ví dụ |
|---|---|---|
| Ai đang gọi? | Authentication | Validate session hoặc access token |
| Token/session có còn hiệu lực? | Credential validation | Kiểm tra chữ ký, issuer, audience, expiry hoặc session state |
| Người gọi có quyền gì? | Authorization | Role, permission, scope hoặc policy |
| Có quyền trên object cụ thể không? | Object-level authorization | Kiểm tra owner/tenant của order ID |
| Có được thực hiện ngay lúc này không? | Contextual policy | MFA gần đây, thiết bị, network zone hoặc trạng thái tài khoản |

Một hệ thống an toàn cần cả hai lớp. Không dùng việc route yêu cầu đăng nhập làm bằng chứng rằng dữ liệu phía sau đã được phân quyền đúng.

## 3. Bề mặt tấn công của authenticated route

Route được bảo vệ liên quan đến nhiều thành phần hơn một dòng khai báo middleware:

- Router, route table, method và path matching.
- Authentication middleware, guard, filter hoặc dependency.
- Identity provider, session store, JWKS hoặc token introspection service.
- API gateway, reverse proxy, ingress và service mesh.
- Authorization policy, role, permission, scope và object ownership.
- Cookie, bearer token, API key, client certificate và service credential.
- Tenant resolver, user context và identity propagation.
- Cache, rate limiter, audit log và error handler.
- WebSocket, streaming, GraphQL hoặc RPC adapter nếu có.
- Deployment configuration, feature flag và route registration.

Các lỗi thường gặp:

- Route mới được thêm nhưng không gắn authentication guard.
- Router cha được bảo vệ nhưng một subrouter hoặc alternate method không đi qua guard.
- Middleware chạy sau handler hoặc chỉ chạy trên một nhánh route.
- JWT được giải mã nhưng không xác minh chữ ký hoặc audience.
- Hệ thống tin `X-User`, `X-Role` hoặc `X-Tenant-ID` do client gửi.
- Token hợp lệ nhưng không kiểm tra quyền trên object.
- Route admin dùng chung policy với route user thông thường.
- CORS được cấu hình như thể nó thay thế authentication.
- Cache trả dữ liệu của người dùng trước cho người dùng sau.
- Lỗi identity provider khiến hệ thống fail open.

## 4. Inventory route và phân loại truy cập

Trước khi đánh giá, cần biết mọi route thực tế được expose, bao gồm route do framework, plugin, gateway hoặc service mesh tạo ra.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Route ID | Định danh ổn định của endpoint |
| Method | GET, POST, PUT, PATCH, DELETE, OPTIONS hoặc method khác |
| Path/template | Đường dẫn và tham số route |
| Service/version | Service, API version và deployment |
| Exposure | Public, internal, partner-only hoặc management network |
| Access class | Public, authenticated, privileged hoặc service-to-service |
| Authentication | Session, OAuth access token, API key, mTLS hoặc cơ chế khác |
| Identity source | IdP, issuer, session store hoặc workload identity |
| Authorization | Role, scope, permission, object/tenant policy |
| Data/action | Dữ liệu trả về và side effect có thể thực hiện |
| Middleware chain | Guard, validator, rate limiter và handler theo thứ tự |
| Exception policy | 401/403/404, retry, fallback và error handling |
| Owner | Team chịu trách nhiệm route và dữ liệu |
| Tests/last review | Test coverage và thời điểm review gần nhất |

Nguồn khám phá gồm route declaration, framework router, API specification, gateway route, ingress config, service mesh policy, OpenAPI schema, runtime route dump và access log. So sánh route inventory trong source với route thực tế sau triển khai để tìm route được đăng ký động hoặc route cũ còn tồn tại.

### 4.1. Phân loại route

- **Public:** không yêu cầu danh tính; chỉ dùng cho chức năng thực sự công khai như health check tối giản hoặc trang công khai.
- **Authenticated:** yêu cầu danh tính hợp lệ nhưng có thể cho phép mọi user đã đăng nhập thực hiện một số hành động giới hạn.
- **Privileged:** yêu cầu role/permission đặc biệt, step-up authentication hoặc approval.
- **Service-to-service:** yêu cầu workload identity, mTLS hoặc token dành riêng cho service.
- **Internal-only:** giới hạn network exposure nhưng vẫn cần authentication và authorization theo threat model.

Không suy ra rằng route private hoặc internal thì không cần xác thực. Mạng nội bộ có thể bị xâm nhập, cấu hình sai hoặc mở rộng qua VPN, peering và cluster routing.

## 5. Deny-by-default và route policy rõ ràng

Thiết kế an toàn bắt đầu bằng mặc định từ chối. Route mới không tự động được công khai chỉ vì chưa có middleware khai báo.

Nguyên tắc:

- Đặt authentication guard ở router group hoặc lớp chung có thể kiểm soát.
- Public route phải được khai báo rõ trong allowlist.
- Route không có policy hoặc policy không xác định phải bị từ chối.
- Route nhạy cảm yêu cầu permission riêng thay vì chỉ cần login.
- Thêm route mới phải có owner, access class và test tương ứng.
- Không dùng wildcard exemption rộng cho cả prefix nếu chỉ một endpoint cần public.
- Kiểm tra mọi method của cùng path; GET được bảo vệ không có nghĩa POST/DELETE cũng được bảo vệ.

Một pattern dễ review là chia router theo access class: public router, authenticated user router, privileged admin router và service router. Mỗi router có guard và policy rõ ràng. Nếu framework hỗ trợ route metadata hoặc annotation, cần bảo đảm metadata được enforcement thực sự ở runtime và không thể bị bỏ qua do cấu hình sai.

## 6. Route matching, thứ tự middleware và đường bypass

Framework có thể hỗ trợ static route, parameter route, wildcard, nested router, version prefix và fallback handler. Thứ tự đăng ký và quy tắc matching có thể ảnh hưởng route nào được gọi và middleware nào chạy.

Kiểm tra:

- Route cụ thể có bị wildcard hoặc fallback route bắt trước không?
- Router con có kế thừa authentication middleware từ router cha không?
- Route được mount ở nhiều prefix có cùng policy không?
- Method override hoặc alternate HTTP method có bỏ qua guard không?
- Trailing slash, case sensitivity và path normalization có tạo route khác không?
- API version cũ hoặc alias endpoint có còn hoạt động không?
- Error handler, static file handler hoặc debug route có vô tình expose dữ liệu không?
- Middleware có thực thi trước handler và trước mọi side effect không?

### 6.1. Path normalization

Proxy, gateway và application framework có thể chuẩn hóa path khác nhau. Các dạng như slash lặp, percent-encoding, encoded separator, dot segment hoặc trailing slash có thể khiến lớp ngoài kiểm tra một path trong khi router bên trong chọn path khác.

Hãy thống nhất cách chuẩn hóa path giữa gateway và application; từ chối dạng mơ hồ nếu không cần; và kiểm thử các biến thể trong môi trường test. Không tự viết path decoder riêng nếu framework đã cung cấp parser chuẩn.

### 6.2. Method và content negotiation

Authorization cần áp dụng cho từng operation, không chỉ path. Kiểm tra GET, POST, PUT, PATCH, DELETE, HEAD và OPTIONS theo chức năng thực tế. Method không hỗ trợ nên bị từ chối rõ ràng. Không để method override header hoặc form field thay đổi operation mà không được đưa vào policy.

## 7. Authentication middleware và guard

Authentication middleware thường trích xuất credential, xác minh nó và tạo principal/context cho phần xử lý tiếp theo.

Một chuỗi xử lý điển hình:

```mermaid
flowchart TD
    R[Incoming request] --> N[Normalize route and method]
    N --> C[Extract credential]
    C --> V[Validate session/token/certificate]
    V --> I[Build trusted principal]
    I --> P[Authorize route permission]
    P --> O[Authorize object and tenant]
    O --> H[Handler executes]
    V -->|Invalid| E401[401 response]
    P -->|Denied| E403[403 response]
    O -->|Not visible| E404[404 or policy response]
```

Middleware cần:

- Chạy trước handler và mọi thao tác có side effect.
- Tạo principal từ credential đã xác minh, không từ request field tùy ý.
- Xóa hoặc ghi đè identity header không đáng tin nếu gateway có cơ chế truyền identity.
- Không tự động chuyển sang anonymous khi token validation lỗi.
- Xử lý exception của IdP/session store theo fail-closed policy cho route được bảo vệ.
- Đảm bảo async handler và nested route không làm mất security context.
- Ghi nhận kết quả xác thực mà không log credential.

### 7.1. Middleware order

Thứ tự thường cần xem xét gồm request size/rate limit, routing, credential extraction, authentication, route authorization, object authorization, validation, handler và audit. Một số kiểm soát như coarse rate limit có thể chạy trước authentication; rate limit theo user cần principal đã được xác minh.

Không đặt business handler trước authorization hoặc để exception middleware biến lỗi xác thực thành request anonymous. Kiểm tra cả đường return sớm, redirect, retry và async callback.

### 7.2. Fail closed

Nếu token introspection, session store hoặc policy service không khả dụng, route nhạy cảm nên từ chối request thay vì bỏ qua guard. Nếu hệ thống có chế độ degraded, phải định nghĩa rõ endpoint nào được phép hoạt động, dữ liệu nào có thể truy cập và thời gian tối đa. Không để timeout biến thành allow.

## 8. Bearer token và JWT validation

API route thường dùng OAuth 2.0 access token hoặc token opaque. JWT là định dạng token phổ biến nhưng việc decode payload không đồng nghĩa xác thực token.

Khi xác minh JWT, kiểm tra tối thiểu:

- Chữ ký bằng key được tin cậy và thuật toán nằm trong allowlist.
- `iss` khớp issuer được cấu hình.
- `aud` chứa đúng API/resource server đang nhận token.
- `exp` chưa hết hạn và `nbf` đã có hiệu lực nếu có.
- Token type/purpose phù hợp; không dùng ID token thay access token.
- `sub` hoặc client identity có định dạng và ý nghĩa được định nghĩa.
- Scope/role claim được diễn giải theo policy của API.
- `kid` chỉ chọn key từ JWKS/metadata đã tin cậy; không lấy URL key từ token header tùy ý.

Không chấp nhận thuật toán do token tự khai báo mà không kiểm tra policy. Không dùng `jku`, `x5u` hoặc URL trong header token làm nguồn key tùy ý. Cache JWKS cần có TTL và xử lý rotation; unknown `kid` không được khiến hệ thống bỏ qua chữ ký.

### 8.1. Access token và ID token

ID token thường dành cho client để biết kết quả đăng nhập của người dùng; access token dành cho resource server để cấp quyền truy cập API. Không nhận ID token ở API chỉ vì nó có chữ ký hợp lệ. Kiểm tra audience, issuer, token type và contract của IdP.

### 8.2. Opaque token và introspection

Opaque token không mang claim có thể tự xác minh tại resource server. API có thể dùng introspection hoặc gateway đã xác thực để kiểm tra trạng thái token. Bảo vệ kết nối đến introspection service, giới hạn cache và xử lý outage theo fail-closed policy. Không cache kết quả active vô thời hạn vì token có thể bị revoke.

### 8.3. Token lifetime và revocation

Access token ngắn hạn giảm thời gian sử dụng sau khi bị lộ. Với thao tác nhạy cảm, cân nhắc introspection, revocation check, session version hoặc step-up. Refresh token chỉ nên được gửi đến authorization server và cần rotation/reuse detection theo khả năng của IdP.

Không đưa bearer token vào URL query string vì URL có thể xuất hiện trong access log, browser history, proxy và referrer. Dùng Authorization header qua TLS hoặc cơ chế credential được thiết kế cho protocol.

## 9. Session và cookie cho browser route

Web application có thể dùng server-side session hoặc cookie chứa token. Cookie là credential tự động được browser gửi theo domain/path policy, nên cần bảo vệ cả session và CSRF.

Các kiểm soát:

- Cookie session dùng `Secure` để chỉ gửi qua HTTPS.
- Dùng `HttpOnly` để hạn chế JavaScript đọc cookie.
- Chọn `SameSite` phù hợp; không coi SameSite là thay thế toàn diện cho CSRF defense.
- Giới hạn `Domain` và `Path`; tránh cookie domain quá rộng.
- Rotate session ID sau login, MFA hoặc thay đổi privilege để chống session fixation.
- Đặt idle timeout và absolute lifetime phù hợp.
- Invalidate session ở server khi logout, revoke hoặc tài khoản bị khóa.
- Bảo vệ session store và encryption key.
- Re-authenticate hoặc step-up cho thao tác nhạy cảm.

### 9.1. CSRF

Với cookie-based authentication, browser có thể tự gửi cookie khi người dùng truy cập trang do attacker kiểm soát. Route thay đổi trạng thái cần CSRF protection phù hợp, ví dụ synchronizer token hoặc signed double-submit pattern, cùng SameSite và kiểm tra Origin/Referer khi phù hợp.

GET không nên tạo side effect. Không dựa vào việc request có cookie hợp lệ để kết luận người dùng chủ động thực hiện thao tác.

### 9.2. XSS và token storage

HttpOnly cookie giảm khả năng JavaScript đọc session cookie nhưng không ngăn XSS thực hiện request thay mặt người dùng trong browser. Bearer token lưu trong localStorage có thể bị đọc bởi script chạy cùng origin. Chọn token/session storage theo threat model, áp dụng CSP, output encoding, dependency hygiene và session protection.

## 10. Authorization ở route, function và object level

Authorization có nhiều lớp:

- **Route/function-level:** principal có được gọi operation này không?
- **Object-level:** principal có quyền trên resource ID cụ thể không?
- **Field-level:** principal có được đọc hoặc sửa field cụ thể không?
- **Tenant-level:** resource có thuộc tenant mà principal đang hoạt động không?
- **Contextual:** quyền có phụ thuộc trạng thái, thời gian, thiết bị hoặc approval không?

Ví dụ, `GET /orders/123` có thể yêu cầu scope `orders:read`, nhưng vẫn cần kiểm tra order `123` thuộc tenant hoặc user mà principal được phép truy cập. Chỉ kiểm tra scope là chưa đủ.

Ví dụ minh họa bằng Python/FastAPI-style pseudocode:

```python
@router.get("/orders/{order_id}")
async def get_order(
    order_id: UUID,
    principal: Principal = Depends(require_access_token),
):
    order = await order_service.find_visible_order(
        order_id=order_id,
        tenant_id=principal.tenant_id,
        subject_id=principal.subject,
    )
    if order is None:
        raise HTTPException(status_code=404)
    return order
```

`require_access_token` phải xác minh token đầy đủ; `find_visible_order` phải enforce quyền trên object và tenant ở server side. Đây là ví dụ cấu trúc, không phải triển khai hoàn chỉnh cho mọi framework.

### 10.1. IDOR/BOLA

Insecure Direct Object Reference (IDOR) hoặc Broken Object Level Authorization (BOLA) xảy ra khi API nhận ID object nhưng không kiểm tra người gọi có quyền trên object đó. ID khó đoán hoặc UUID không thay thế authorization.

Luôn truy vấn resource trong phạm vi principal đã được xác minh, ví dụ lọc theo tenant/user ngay tại data access layer. Tránh tải object bất kỳ rồi chỉ kiểm tra một số field ở client.

### 10.2. Field-level authorization và mass assignment

Một user có thể được sửa tên hiển thị nhưng không được sửa `role`, `tenant_id`, `owner_id`, `is_admin` hoặc trạng thái thanh toán. Dùng input schema/DTO allowlist field có thể thay đổi và áp dụng policy riêng cho field nhạy cảm. Không bind toàn bộ JSON body trực tiếp vào domain model có quyền cao.

## 11. Role, permission, scope và policy

Route có thể sử dụng RBAC, permission-based access, OAuth scope hoặc ABAC.

- **RBAC:** quyền gắn với role như `support-agent`, `billing-admin`.
- **Permission-based:** quyền nhỏ như `invoice:read`, `invoice:refund`.
- **OAuth scope:** quyền được cấp cho access token trong một resource server/API.
- **ABAC:** policy dựa trên thuộc tính principal, resource và environment.
- **Relationship-based:** quyền dựa trên quan hệ như owner, member hoặc delegated access.

Không nên chỉ dựa vào tên role trong client request. Role/permission phải đến từ nguồn đã xác minh và được cập nhật theo vòng đời identity. Với hệ thống có nhiều service, định nghĩa permission nhất quán và tránh mỗi service tự diễn giải cùng một claim theo cách khác nhau.

### 11.1. Least privilege

Chỉ cấp quyền cần thiết cho nhiệm vụ. Tách quyền đọc, tạo, sửa, xóa, export và quản trị. Route admin hoặc destructive action cần permission riêng và có thể yêu cầu approval/step-up.

### 11.2. Permission change và cache

Nếu permission được cache trong token hoặc application cache, thay đổi quyền có thể chưa có hiệu lực ngay. Xác định thời gian stale tối đa, cơ chế revoke/session version và cách xử lý khi tài khoản bị khóa. Không cache authorization decision quá lâu cho route nhạy cảm hoặc tài nguyên thay đổi quyền thường xuyên.

## 12. Multi-tenant route và tenant context

Trong SaaS, authenticated route thường hoạt động trong tenant context. Tenant context cần được xác định từ danh tính hoặc membership đã xác minh, không chỉ từ header/path/body do client gửi.

Nguyên tắc:

- Xác định tenant từ membership/organization mapping phía server.
- Nếu client gửi tenant selector, xác minh principal là thành viên và có quyền switch context.
- Gắn tenant context vào principal sau khi xác minh.
- Dùng tenant context trong mọi truy vấn và cache key.
- Kiểm tra tenant ở background job và downstream service, không chỉ ở HTTP edge.
- Không cho client tự ghi `tenant_id` vào object nếu không được phép.
- Audit thao tác switch tenant và truy cập cross-tenant.
- Test user thuộc nhiều tenant và user bị thu hồi membership.

Một lỗi phổ biến là route xác thực user đúng nhưng query database không lọc tenant, hoặc cache dùng key chỉ gồm resource ID. Khi đó dữ liệu của tenant A có thể được trả cho user tenant B dù cả hai đều đăng nhập hợp lệ.

## 13. API gateway, reverse proxy và identity propagation

Gateway có thể xác thực token ở edge rồi chuyển identity đến backend. Cách này giúp tập trung policy, nhưng backend phải hiểu chính xác gateway nào đáng tin và request có thể đến backend qua đường nào khác.

Kiểm tra:

- Gateway xác minh issuer, audience, signature và expiry theo policy nào?
- Header identity do gateway thêm có bị xóa giá trị cùng tên do client gửi không?
- Backend chỉ chấp nhận identity header từ gateway được xác thực không?
- Có thể gọi trực tiếp backend qua ClusterIP, NodePort, internal LB hoặc service mesh route không?
- Identity header có được ký hoặc bảo vệ bằng mTLS giữa gateway và backend không?
- Tenant, role và scope được truyền như thế nào và có thể bị sửa trên đường đi không?
- Gateway và backend có cùng định nghĩa về path/method normalization không?
- Policy gateway có được đồng bộ với authorization ở backend không?

Nếu backend có thể được gọi trực tiếp, nó cần tự xác thực credential hoặc bảo đảm network/service identity đủ mạnh. Không tin header `X-Authenticated-User` chỉ vì header đó xuất hiện trong request.

### 13.1. Forwarded identity

Một pattern an toàn là gateway xóa mọi header identity do client gửi, xác minh token và tạo header mới trên kết nối backend được bảo vệ. Backend chỉ tin header từ gateway có danh tính mTLS hoặc network path được xác định. Với dữ liệu có tác động cao, backend vẫn nên kiểm tra authorization và object ownership.

### 13.2. Proxy chain và client IP

`X-Forwarded-For` và `Forwarded` không phải identity. Chỉ tin các proxy hop được cấu hình; không dùng IP header do client kiểm soát để quyết định quyền truy cập duy nhất. IP có thể hỗ trợ risk signal hoặc network policy bổ sung.

## 14. Service-to-service authenticated route

Route nội bộ cũng cần xác định workload caller. Các lựa chọn gồm mTLS/service mesh identity, OAuth client credentials, workload identity hoặc signed request theo giao thức.

Nguyên tắc:

- Mỗi workload có identity riêng, không dùng chung static API key rộng.
- Token có audience dành riêng cho service nhận.
- Chỉ cấp scope cần thiết cho operation cụ thể.
- Dùng credential ngắn hạn và rotation tự động.
- Xác minh caller identity ở service nhận; không chỉ tin network location.
- Giới hạn east-west traffic bằng network policy như lớp bổ sung.
- Không forward end-user token đến mọi downstream service nếu không cần.
- Nếu dùng delegated user context, xác định rõ on-behalf-of semantics và audience.

### 14.1. Workload identity và mTLS

mTLS xác thực certificate của hai phía và mã hóa kênh. Cần kiểm tra certificate chain, SAN/SPIFFE ID hoặc identity mapping, expiry và rotation. Một certificate hợp lệ cho workload A không nên tự động cấp quyền tương tự workload B.

### 14.2. Delegation và confused deputy

Service trung gian có thể có quyền rộng hơn user gọi nó. Nếu service dùng credential riêng để thực hiện thao tác theo yêu cầu user mà không truyền/kiểm tra authorization context, nó có thể trở thành confused deputy. Backend cần phân biệt quyền của service và quyền được delegate từ user.

## 15. Route đặc biệt: WebSocket, streaming và GraphQL

Không phải mọi API đều kết thúc request sau một HTTP response thông thường.

- **WebSocket:** xác thực trong handshake hoặc quy trình token riêng; kiểm tra quyền cho từng subscription/action và xử lý token/session hết hạn trong connection dài.
- **Server-Sent Events/streaming:** kiểm tra quyền trước khi mở stream; revalidate khi session/permission thay đổi nếu stream kéo dài.
- **GraphQL:** xác thực request ở entry point nhưng authorization cần áp dụng cho resolver, field và object; một endpoint duy nhất có thể expose nhiều operation.
- **gRPC/RPC:** xác minh metadata/credential ở interceptor và kiểm tra permission trên từng method/resource.
- **File download/upload:** xác thực route và kiểm tra quyền object/file; URL ký tạm thời cần scope, expiry và không thay thế kiểm tra quyền trước khi phát hành.

Không giả định một route `/graphql` chỉ cần một permission chung cho mọi query/mutation. Tương tự, WebSocket đã handshake thành công không có nghĩa mọi message về sau đều được phép.

## 16. CORS không phải authentication

Cross-Origin Resource Sharing (CORS) là cơ chế browser kiểm soát JavaScript từ origin khác có thể đọc response hay không. CORS không ngăn client ngoài browser, curl, mobile app hoặc server-to-server caller gọi endpoint.

Không dùng `Access-Control-Allow-Origin` làm access-control policy. Route vẫn phải xác thực và authorization độc lập. Nếu dùng credentialed CORS, không kết hợp wildcard origin; chỉ cho phép origin được phê duyệt và cấu hình cookie/CSRF phù hợp.

OPTIONS preflight có thể không mang credential theo cách giống request thực tế. Cần cấu hình riêng cho preflight nhưng không để method thật hoặc alternate method đi qua mà thiếu authentication.

## 17. 401, 403 và 404

Response status nên nhất quán và không tiết lộ thông tin nhạy cảm:

- **401 Unauthorized:** request thiếu credential, credential không hợp lệ hoặc không còn hiệu lực. Với bearer token, cung cấp challenge phù hợp khi cần.
- **403 Forbidden:** danh tính hợp lệ nhưng không có quyền thực hiện hành động.
- **404 Not Found:** có thể dùng khi policy yêu cầu không tiết lộ sự tồn tại của object; cần áp dụng nhất quán.
- **429 Too Many Requests:** vượt rate limit hoặc quota.

Không trả stack trace, claim nội bộ, session ID, secret hoặc chi tiết policy cho client. Log nội bộ có thể ghi reason code và correlation ID với quyền truy cập phù hợp.

Không chuyển lỗi token invalid thành anonymous access cho route protected. Nếu route public và protected dùng chung handler, cần tách logic rõ để credential lỗi không vô tình làm thay đổi cách xử lý.

## 18. Rate limit và abuse control theo identity

Sau khi xác thực, hệ thống có thể áp dụng quota theo subject, client, tenant, role hoặc permission. Trước xác thực, vẫn cần giới hạn theo IP/network hoặc listener để bảo vệ parser và IdP khỏi DoS.

Kiểm soát:

- Rate limit theo route và operation, không chỉ toàn API.
- Quota theo user/client/tenant sau khi identity được xác minh.
- Giới hạn concurrency và request body/response size.
- Giới hạn chi phí query, export, search và bulk operation.
- Bảo vệ token validation/introspection khỏi request flood.
- Tránh lockout dễ bị lợi dụng để gây DoS tài khoản người khác.
- Không dùng client-supplied user ID làm quota identity.

Rate limit không thay thế authorization. Một user có quota lớn vẫn không được phép truy cập resource ngoài quyền.

## 19. Audit, logging và phát hiện bất thường

Authenticated route cần log đủ để điều tra ai đã gọi endpoint, với identity nào, route/method nào và kết quả ra sao, đồng thời tránh lưu credential hoặc dữ liệu nhạy cảm không cần thiết.

Các trường hữu ích:

- Request/correlation ID.
- Route template và HTTP method.
- Service, API version và environment.
- Subject/client identity đã xác minh (dùng ID phù hợp, có thể pseudonymize).
- Tenant reference đã xác minh.
- Authentication method và result.
- Authorization decision/reason code.
- Resource type/ID theo policy dữ liệu.
- Response status, latency và rate-limit result.
- Step-up/MFA event và privileged action reference.

Không log Authorization header, access token, refresh token, session cookie, private key hoặc password. Tránh log toàn bộ body; redact PII và secret. Audit cho thao tác quản trị cần được lưu ở hệ thống có quyền truy cập tách biệt.

### 19.1. Tín hiệu bất thường

Theo dõi:

- Tăng đột biến 401, 403 hoặc token validation failure.
- Một principal thử truy cập nhiều object ID không thuộc phạm vi.
- User đổi tenant hoặc role bất thường.
- Token audience/issuer không đúng hoặc client dùng token sai loại.
- Route admin được gọi từ network/device không thường lệ.
- Session cũ tiếp tục hoạt động sau logout/revoke.
- Service identity gọi method ngoài scope.
- Authorization service timeout và fallback behavior bất thường.
- Route mới xuất hiện mà không có owner/policy/test.

Kết hợp identity provider log, gateway access log, application audit và data access log để xác minh. Một lượng 401 cao có thể do client bug hoặc key rotation; cần xem context trước khi kết luận compromise.

## 20. Quản lý thay đổi và route drift

Authenticated route thay đổi khi thêm API version, route, method, role, scope, IdP, middleware hoặc gateway policy. Mọi thay đổi có thể mở rộng hoặc thu hẹp access surface.

Nên theo dõi:

- Route/method mới hoặc route cũ bị bỏ protection.
- Authentication middleware/guard được thêm, bỏ hoặc đổi thứ tự.
- Public allowlist, wildcard exemption và fallback route thay đổi.
- Token issuer, audience, algorithm, JWKS endpoint và cache policy thay đổi.
- Session lifetime, cookie attribute, CSRF và logout policy thay đổi.
- Role, permission, scope, tenant mapping và object policy thay đổi.
- Gateway header forwarding, direct backend path và service identity thay đổi.
- CORS origin/method/credential policy thay đổi.
- Route test bị skip, disable hoặc đổi source.
- API spec khác runtime route inventory.

Đưa route policy và access metadata vào version control. Dùng policy-as-code hoặc static checks để phát hiện route không khai báo access class, route public ngoài allowlist hoặc handler thiếu guard. So sánh OpenAPI/API catalog với runtime route list để phát hiện drift.

## 21. Kiểm thử authenticated route có kiểm soát

Kiểm thử cần xác định service, route, method, environment, test identity, tenant, object fixture và loại side effect được phép. Không dùng tài khoản thật của người khác hoặc truy cập dữ liệu production ngoài phạm vi.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê route, method, API version, gateway, backend và owner.
2. **Inventory access class:** xác định route public, authenticated, privileged và service-to-service.
3. **Kiểm tra anonymous:** gọi route protected không có credential và xác minh bị từ chối.
4. **Kiểm tra credential invalid:** dùng token giả/hết hạn/sai audience trong test để xác minh fail closed.
5. **Kiểm tra credential hợp lệ:** dùng test user có quyền thấp để xác minh authentication thành công nhưng authorization vẫn được áp dụng.
6. **Kiểm tra role/scope:** xác minh permission thiếu bị từ chối và permission đúng chỉ mở đúng operation.
7. **Kiểm tra object/tenant:** dùng hai test tenant và resource giả để xác minh không truy cập chéo.
8. **Kiểm tra method/path:** thử method không được phép, alternate path, trailing slash và version alias trong môi trường test.
9. **Kiểm tra middleware order:** xác minh guard chạy trước handler, file access, database write và mọi side effect.
10. **Kiểm tra session/token lifecycle:** logout, revoke, expiry, key rotation và permission change.
11. **Kiểm tra proxy/gateway:** xác minh client không thể giả mạo identity header và backend không có đường bypass ngoài policy.
12. **Kiểm tra browser control:** xác minh CSRF và CORS theo kiến trúc cookie/browser.
13. **Kiểm tra logging:** xác minh identity và decision được ghi nhưng token/cookie/secret không bị log.
14. **Kiểm tra rate limit:** dùng tải nhỏ trong test plan để xác minh quota theo route/user/tenant.
15. **Retest:** xác minh remediation trên gateway và backend sau triển khai.

Ưu tiên test account, test token, dữ liệu giả và staging. Không thử token production, không dò ID của người dùng thật và không thực hiện thao tác xóa/thanh toán thật để chứng minh thiếu authorization. Có thể dùng fixture thuộc hai tenant do tổ chức kiểm soát để xác minh object isolation.

## 22. Ghi nhận phát hiện và ưu tiên xử lý

Một finding authenticated route nên ghi route/method, environment, access class, middleware chain, identity type, permission, object/tenant scope, bằng chứng và owner. Che token, session ID và dữ liệu cá nhân.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Route protected thiếu authentication guard | Truy cập anonymous | Deny-by-default và test route coverage |
| Middleware chạy sau handler | Side effect trước khi xác thực | Đưa guard vào trước mọi xử lý |
| JWT chỉ decode, không verify | Giả mạo principal | Xác minh signature, issuer, audience và thời hạn |
| Dùng ID token cho API | Nhầm mục đích token và audience | Chỉ chấp nhận access token phù hợp |
| Tin identity header từ client | Giả mạo user/role/tenant | Xóa header client và xác thực proxy identity |
| Có scope nhưng không kiểm tra object | IDOR/BOLA | Object-level và tenant-level authorization |
| CORS được coi là bảo vệ API | Caller ngoài browser vẫn truy cập | Authentication/authorization server-side |
| Cookie route thiếu CSRF defense | Request thay đổi trạng thái ngoài ý muốn | CSRF token, SameSite và Origin policy |
| Backend có đường gọi trực tiếp bỏ qua gateway | Bypass identity/policy ở edge | Network/service identity và auth tại backend |
| Cache key không có principal/tenant | Rò rỉ dữ liệu chéo người dùng | Cache partition và authorization-aware key |
| IdP outage làm route fail open | Truy cập trái phép khi dependency lỗi | Fail closed và degraded mode có giới hạn |

Ưu tiên theo dữ liệu và side effect mà route có thể truy cập, exposure, privilege, tenant count và khả năng khai thác. Route admin hoặc export dữ liệu nhạy cảm có mức tác động cao hơn endpoint chỉ trả metadata công khai.

## 23. Ví dụ: authenticated route cho ứng dụng SaaS

Một ứng dụng SaaS có route `GET /api/v1/orders/{id}`, `POST /api/v1/orders/{id}/refund` và `GET /api/v1/admin/audit`. Người dùng đăng nhập qua OIDC; API nhận access token. Hệ thống có nhiều tenant và một số support agent được phép hỗ trợ khách hàng.

Thiết kế kiểm soát:

- API chỉ chấp nhận access token từ issuer đã cấu hình, có audience đúng, chữ ký hợp lệ và thời hạn còn hiệu lực.
- Router mặc định yêu cầu authentication; public endpoint được khai báo riêng.
- `GET /orders/{id}` yêu cầu `orders:read` và kiểm tra order thuộc tenant hiện tại.
- `POST /refund` yêu cầu `orders:refund`, kiểm tra trạng thái order và có thể yêu cầu step-up/approval.
- `GET /admin/audit` yêu cầu admin permission riêng và ghi audit.
- Tenant context được xác định từ membership phía server, không lấy trực tiếp từ body.
- Gateway xóa identity header do client gửi, xác minh token và kết nối backend qua mTLS.
- Backend không có public path khác để bỏ qua gateway; vẫn kiểm tra object/tenant authorization.
- Cache key bao gồm tenant và resource scope; dữ liệu nhạy cảm không được cache dùng chung.
- Cookie-based browser session có CSRF protection; CORS chỉ cho phép origin cần thiết.

Trong review, nhóm phát hiện route refund có authentication nhưng chỉ kiểm tra role `user`, chưa kiểm tra order thuộc tenant hiện tại. Họ bổ sung object-level policy, test hai tenant và audit cho thao tác refund. Nhóm cũng phát hiện backend tin `X-User-ID` do gateway forward mà không xóa header cùng tên từ client; họ cập nhật gateway để overwrite header và yêu cầu mTLS từ gateway đến backend.

Sau remediation, nhóm dùng test token có audience sai, token hết hạn, user thiếu scope và user thuộc tenant khác. Các request bị từ chối trước side effect; request hợp lệ chỉ truy cập đúng resource và audit không ghi token.

## 24. Những hiểu lầm thường gặp

- **“Route yêu cầu login là đã an toàn.”** Cần authorization theo function, object, field và tenant.
- **“JWT decode được là hợp lệ.”** Phải xác minh chữ ký, issuer, audience, expiry và token purpose.
- **“UUID khó đoán nên không cần kiểm tra owner.”** ID không thay thế object-level authorization.
- **“API nội bộ không cần auth.”** Network nội bộ không phải ranh giới tin cậy tuyệt đối.
- **“Gateway đã xác thực nên backend không cần kiểm tra.”** Cần bảo vệ identity propagation và ngăn direct backend path.
- **“CORS chặn client trái phép.”** CORS chủ yếu điều khiển browser; caller khác vẫn có thể gọi API.
- **“SameSite cookie loại bỏ mọi CSRF.”** Cần đánh giá browser flow và thao tác thay đổi trạng thái.
- **“Role trong request body có thể dùng để phân quyền.”** Role phải đến từ identity/policy đã xác minh.
- **“Một middleware ở router cha bảo vệ mọi route con.”** Cần kiểm tra mount, fallback, alternate method và exception.
- **“IdP lỗi thì cho qua để tăng availability.”** Fail open có thể biến outage thành bypass access control.
- **“Trace ID hoặc request ID là danh tính.”** Correlation identifier không phải credential.
- **“Một token dùng cho mọi service tiện hơn.”** Audience và scope riêng giúp giới hạn blast radius.

## 25. Checklist authenticated route review

- [ ] Đã inventory mọi route, method, version và exposure thực tế chưa?
- [ ] Mỗi route có access class và owner rõ ràng chưa?
- [ ] Default policy là deny; public route được khai báo bằng allowlist hẹp chưa?
- [ ] Authentication middleware chạy trước handler và mọi side effect chưa?
- [ ] Nested router, wildcard, fallback, alternate method và legacy route có cùng policy không?
- [ ] JWT/session/certificate được xác minh đầy đủ theo đúng token purpose chưa?
- [ ] Issuer, audience, signature, expiry, key rotation và revocation được xử lý chưa?
- [ ] Authentication failure và IdP outage có fail closed cho route protected không?
- [ ] Authorization được kiểm tra ở function, object, field và tenant level chưa?
- [ ] Tenant context được xác định từ server-side membership/identity chưa?
- [ ] Route admin/destructive/export có permission riêng và step-up phù hợp không?
- [ ] Gateway xóa header client và backend chỉ tin identity từ proxy được xác thực chưa?
- [ ] Backend không có đường bypass gateway hoặc service mesh policy chưa?
- [ ] Cookie có Secure/HttpOnly/SameSite, session rotation và CSRF defense phù hợp không?
- [ ] CORS không bị dùng thay authentication/authorization chứ?
- [ ] WebSocket, streaming, GraphQL và RPC có policy cho từng operation/message không?
- [ ] Rate limit/quota được áp dụng theo route và principal đã xác minh chưa?
- [ ] Cache được partition theo principal/tenant và không trả dữ liệu chéo user không?
- [ ] Audit ghi route, identity, tenant và authorization decision mà không log credential chưa?
- [ ] Kiểm thử anonymous, invalid token, insufficient permission, cross-object và cross-tenant bằng dữ liệu giả chưa?
- [ ] Route inventory/API spec khớp với runtime và thay đổi policy được review chưa?

## Kết luận

Authenticated route là ranh giới nơi hệ thống biến credential thành principal và dùng principal đó để quyết định quyền truy cập. Bảo vệ route đòi hỏi inventory đầy đủ, deny-by-default, middleware chạy đúng thứ tự, xác minh token/session nghiêm ngặt, authorization theo function/object/field/tenant, identity propagation đáng tin và kiểm soát riêng cho browser, service-to-service và route đặc quyền. Khi policy được kiểm tra ở backend, log có thể truy vết và test bao phủ cả trường hợp từ chối, hệ thống giảm được nguy cơ route bypass, token misuse, IDOR/BOLA và truy cập chéo tenant.
