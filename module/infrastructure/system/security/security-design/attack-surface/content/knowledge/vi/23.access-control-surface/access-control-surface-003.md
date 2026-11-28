# Privileged route

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích privileged route và phân biệt route đặc quyền với route nghiệp vụ thông thường.
- Xác định route, method, action, principal và resource có khả năng thay đổi quyền hoặc trạng thái nhạy cảm.
- Thiết kế authentication và authorization theo action, resource, tenant và environment.
- Phát hiện nguy cơ vertical privilege escalation, horizontal access và confused deputy.
- Bảo vệ thứ tự middleware, route matching, method handling và API version để tránh bypass kiểm soát.
- Áp dụng least privilege, deny by default, separation of duties và step-up authentication.
- Bảo vệ browser session, token, CSRF, CORS và service-to-service privileged route.
- Thiết kế audit, rate limit, error handling và monitoring cho thao tác đặc quyền.
- Kiểm thử route bằng ma trận role/resource/action và xác minh không có đường truy cập thay thế.
- Ứng phó khi privileged route bị truy cập hoặc sử dụng trái phép.

## 1. Privileged route là gì?

**Privileged route** là một route hoặc endpoint cho phép thực hiện hành động có quyền cao hoặc tác động nhạy cảm lên hệ thống, dữ liệu, danh tính hay cấu hình. Route có thể là HTTP endpoint, RPC method, GraphQL mutation, controller action hoặc internal service route. Nó thường phục vụ quản trị, vận hành, hỗ trợ khách hàng, security operations hoặc automation.

Ví dụ về privileged route:

- Thay đổi role, permission hoặc membership của người dùng.
- Tạo, thu hồi hoặc rotation API key, certificate và service credential.
- Xem hoặc export dữ liệu nhạy cảm của tenant.
- Thay đổi cấu hình security, firewall, identity provider hoặc access policy.
- Khóa tài khoản, thu hồi session hoặc reset yếu tố xác thực.
- Deploy, rollback, restart hoặc thực hiện maintenance.
- Xóa dữ liệu, restore backup hoặc thay đổi retention.
- Truy cập chức năng support có thể impersonate người dùng.
- Thực hiện hành động trên nhiều tenant hoặc resource.

Một route có thể mang tên bình thường nhưng vẫn có đặc quyền. Ví dụ endpoint cập nhật hồ sơ có thể cho phép sửa owner, tenant, role hoặc trạng thái xác minh nếu server bind toàn bộ request vào model nội bộ. Ngược lại, route có tiền tố /admin không tự động an toàn chỉ vì tên của nó cho thấy mục đích quản trị.

Privileged route là một phần của **access control attack surface**. Rủi ro nằm ở danh tính được chấp nhận, policy được áp dụng, resource được chọn, thứ tự xử lý request và các đường truy cập thay thế có thể bỏ qua kiểm soát.

### 1.1. Privilege là quyền thực tế

Không chỉ xem role hoặc tên route. Cần xác định hành động thực tế mà route có thể thực hiện và quyền hiệu lực của principal phía sau route. Một route chỉ đọc có thể vẫn đặc quyền nếu nó tiết lộ secret, dữ liệu cross-tenant hoặc thông tin giúp chiếm quyền.

### 1.2. Vì sao route đặc quyền có blast radius lớn?

Một route có thể thực hiện thay đổi trên nhiều resource, gọi downstream service bằng service identity mạnh hơn caller hoặc thay đổi chính sách dùng để bảo vệ các route khác. Nếu authorization sai, tác động có thể lan ra toàn hệ thống.

## 2. Phân loại route và mức độ đặc quyền

Phân loại route giúp xác định mức kiểm soát cần thiết.

| Nhóm route | Ví dụ | Rủi ro chính |
|---|---|---|
| Public | Login, public content, health endpoint đã giới hạn | Abuse, enumeration, information disclosure |
| Authenticated user | Xem hồ sơ hoặc dữ liệu của chính user | Horizontal access, IDOR |
| Tenant operator | Quản lý resource trong một tenant | Cross-tenant access |
| Privileged operator | Thay đổi cấu hình hoặc quyền | Vertical escalation, destructive action |
| Security/admin | Quản lý identity, policy, key hoặc audit | Control-plane compromise |
| Internal service | RPC/API giữa các workload | Confused deputy, identity spoofing |
| Break-glass | Emergency access | Quyền tồn tại lâu, thiếu audit |

### 2.1. Phân loại theo action

- Read: xem trạng thái hoặc dữ liệu.
- Write: tạo hoặc sửa resource.
- Approve: phê duyệt thay đổi.
- Execute: chạy job hoặc thao tác.
- Grant/revoke: cấp hoặc thu hồi quyền.
- Export: trích xuất dữ liệu.
- Delete/purge: xóa hoặc hủy dữ liệu.
- Impersonate: thực hiện hành động thay user khác.

Cùng một resource có thể có nhiều action với mức rủi ro khác nhau. Quyền đọc không nên tự động bao gồm quyền sửa, và quyền sửa không nên tự động bao gồm quyền cấp quyền cho người khác.

### 2.2. Route inventory

Với mỗi route, ghi:

- Method, path, protocol và API version.
- Controller/handler và downstream service.
- Business action và mức tác động.
- Authentication mechanism.
- Authorization policy và principal type.
- Resource/tenant/environment scope.
- Input ảnh hưởng resource hoặc quyền.
- Middleware và thứ tự thực thi.
- Network exposure và gateway.
- Audit event, rate limit và owner.

### 2.3. Phát hiện route không được khai báo

Route có thể được tạo bởi framework convention, plugin, router tự động, GraphQL resolver, RPC registration hoặc legacy controller. Cần đối chiếu route inventory với runtime route map và gateway configuration. Không chỉ tìm chuỗi /admin trong source code.

## 3. Privilege boundary và trust model

Một privileged route thường nằm tại ranh giới giữa caller và một hệ thống có quyền cao hơn.

~~~text
Human / Service caller
          |
          v
Gateway / Router
          |
          v
Authentication
          |
          v
Authorization policy
          |
          v
Action + resource validation
          |
          v
Privileged handler
          |
          v
Service identity / Control plane
          |
          v
Audit + result
~~~

### 3.1. Caller và execution identity

Caller có thể là user, support agent, administrator, scheduled job hoặc service. Handler có thể dùng service account để gọi database, cloud API hoặc identity provider. Nếu route không kiểm tra quyền của caller trên resource cụ thể, nó có thể trở thành confused deputy: dùng quyền mạnh của service để thực hiện yêu cầu mà caller không được phép làm.

### 3.2. Trust boundary cần xác định

- Browser/mobile client và API gateway.
- Gateway và application router.
- Authentication provider và session/token validation.
- Authorization engine và resource service.
- Privileged handler và downstream service identity.
- Tenant context và data store.
- Human operator và support tooling.
- Internal network và service-to-service route.
- Audit pipeline và log storage.

### 3.3. Threat modeling questions

- Ai có thể gọi route?
- Principal nào được dùng để thực thi hành động phía sau?
- Route có thay đổi quyền hoặc security control không?
- Caller có thể chọn user, tenant, resource hoặc environment không?
- Authorization có kiểm tra quyền trên resource cụ thể không?
- Có thể gọi cùng hành động qua route, method hoặc API version khác không?
- Middleware nào chạy trước handler?
- Request có thể bị gửi từ browser mà không có CSRF protection không?
- Policy service lỗi thì route từ chối hay cho phép?
- Có audit đủ để xác định actor và tác động không?

## 4. Authentication cho privileged route

Authentication xác minh danh tính caller. Privileged route cần kiểm tra danh tính mạnh và đúng ngữ cảnh.

### 4.1. Human identity

Ưu tiên identity provider tập trung, SSO và MFA theo mức rủi ro. Với thao tác thay đổi quyền, credential, policy hoặc dữ liệu diện rộng, cân nhắc step-up authentication hoặc phương thức phishing-resistant.

### 4.2. Token validation

Với bearer token hoặc JWT, kiểm tra:

- Signature theo thuật toán và key được tin cậy.
- Issuer và audience.
- Expiration và not-before.
- Subject/principal.
- Scope và claim cần thiết.
- Token revocation/session status theo kiến trúc.
- Tenant hoặc organization context đã xác minh.

Không chấp nhận token chỉ vì payload decode được. Không tự tin thuật toán hoặc key identifier do request chọn.

### 4.3. Session assurance

Session được xác thực từ lâu không nhất thiết đủ cho thao tác nhạy cảm hiện tại. Step-up nên gắn với action, resource và thời hạn ngắn. Khi tài khoản bị khóa, role bị thu hồi hoặc có dấu hiệu compromise, session và refresh token liên quan cần được xử lý theo policy.

### 4.4. Authentication không thay authorization

Một administrator đã đăng nhập vẫn cần bị giới hạn theo phạm vi được giao. Authentication mạnh không hợp thức hóa việc truy cập mọi tenant hoặc mọi resource.

## 5. Authorization theo action và resource

Authorization phải kiểm tra hành động cụ thể trên resource cụ thể.

### 5.1. Action-level policy

Policy cần mô tả principal nào được thực hiện action nào. Tránh chỉ kiểm tra một role chung như admin rồi cho phép mọi handler. Các quyền như view-audit, export-data, rotate-key, grant-role và delete-resource nên được phân biệt.

### 5.2. Resource-level policy

Kiểm tra quyền trên object được yêu cầu. Không giả định rằng biết ID hoặc có thể đoán ID nghĩa là có quyền. Với route nhận resource ID, server phải resolve resource và kiểm tra ownership, tenant, project hoặc scope tương ứng.

### 5.3. Tenant boundary

Tenant context phải đến từ session/token đã xác minh hoặc server-side mapping. Không tin tenant ID do client gửi. Nếu operator có quyền cross-tenant, quyền đó cần được biểu diễn rõ trong policy, giới hạn theo mục đích và audit.

### 5.4. Deny by default

Nếu policy thiếu, không xác định được resource owner hoặc authorization engine không trả lời, privileged action phải bị từ chối an toàn. Không fallback sang role mặc định rộng.

### 5.5. Policy centralized và testable

Dùng policy engine hoặc authorization layer thống nhất khi phù hợp. Tránh mỗi route tự viết điều kiện role khác nhau. Policy cần có test allow/deny, versioning, owner và audit khi thay đổi.

## 6. Vertical và horizontal privilege escalation

Hai dạng escalation thường gặp trong route đặc quyền.

### 6.1. Vertical privilege escalation

User có quyền thấp gọi route hoặc sửa request để thực hiện action chỉ dành cho role cao hơn. Ví dụ user thường gọi endpoint cấp role hoặc thay đổi MFA policy.

Biện pháp:

- Kiểm tra permission cho từng action phía server.
- Không dựa vào nút hoặc menu ẩn ở frontend.
- Không tin role trong request body hoặc header do client tự đặt.
- Kiểm tra authorization ở handler và service boundary.
- Test role thấp với route đặc quyền.

### 6.2. Horizontal privilege escalation

User có quyền hợp lệ nhưng truy cập resource của user/tenant khác cùng mức role. Ví dụ support operator của tenant A đọc credential metadata của tenant B.

Biện pháp:

- Kiểm tra object ownership và tenant scope.
- Dùng query scope phía server.
- Kiểm tra nested relation và bulk operation.
- Không dựa vào UUID hoặc ID khó đoán.
- Test thay ID, tenant context và parent resource.

### 6.3. Privilege chaining

Một route có thể không nguy hiểm riêng lẻ nhưng kết hợp với route khác tạo escalation. Ví dụ route tạo API key cộng với route gán role có thể tạo credential mới với quyền rộng. Threat model cần xem chuỗi hành động và quyền tích lũy.

## 7. Middleware order và route guard

Thứ tự xử lý request có thể quyết định authorization có được áp dụng hay không.

### 7.1. Chuỗi xử lý khuyến nghị

~~~text
Request
  |
  v
TLS / trusted proxy handling
  |
  v
Route resolution + method validation
  |
  v
Authentication
  |
  v
CSRF validation (browser session)
  |
  v
Authorization
  |
  v
Input + resource validation
  |
  v
Privileged handler
  |
  v
Audit + response
~~~

Thứ tự cụ thể phụ thuộc framework, nhưng route không được thực thi trước authentication và authorization. Audit nên ghi cả request bị từ chối ở mức phù hợp.

### 7.2. Fail-open middleware

Lỗi trong middleware, policy lookup hoặc dependency có thể khiến handler được gọi mà không có quyết định quyền hợp lệ. Kiểm tra exception path, timeout, missing claim và null principal. Với action đặc quyền, lỗi policy phải dẫn tới deny hoặc trạng thái chờ an toàn.

### 7.3. Route guard nhất quán

Không chỉ gắn guard vào router cha nếu có thể tồn tại route con, route alias hoặc handler được đăng ký ngoài nhóm. Dùng kiểm tra tự động để phát hiện route nhạy cảm không có guard bắt buộc.

### 7.4. Authorization ở service layer

Nếu cùng một service method được gọi từ HTTP route, job hoặc message consumer, policy quan trọng nên được bảo vệ tại service boundary hoặc một lớp dùng chung. Tuy nhiên, service layer vẫn cần nhận actor/context đáng tin và không được bỏ qua route-specific control.

## 8. Route matching, HTTP method và bypass

Framework và proxy có thể diễn giải route khác nhau. Sai khác này tạo ra đường bypass ngoài dự kiến.

### 8.1. Path normalization

Kiểm tra cách gateway và application xử lý:

- Chữ hoa/chữ thường.
- Slash kép hoặc slash cuối.
- URL encoding và percent-encoding.
- Dot segment và path traversal normalization.
- Unicode hoặc ký tự tương đương.
- Prefix rewrite và path base.
- Duplicate route hoặc route alias.

Gateway và application nên có cách canonicalize nhất quán. Không để gateway bảo vệ một path nhưng backend nhận path tương đương khác.

### 8.2. HTTP method

Authorization cần gắn với method/action. Một route GET không nên vô tình thay đổi trạng thái; HEAD, OPTIONS, PUT, PATCH, DELETE và method override cần được kiểm soát. Không cho phép method override header nếu gateway và application không áp dụng policy tương ứng.

### 8.3. Content negotiation và alternate handler

Cùng path có thể đi tới handler khác theo content type, API version hoặc header. Kiểm tra mọi handler tương ứng và bảo đảm policy giống nhau hoặc được định nghĩa riêng.

### 8.4. Route fallback

Fallback route, wildcard route hoặc static file handler không được làm lộ endpoint quản trị. Không dùng route catch-all trước khi route guard hoàn tất.

## 9. API version, legacy route và alternate path

Route cũ thường tồn tại lâu sau khi chức năng mới được phát hành. Nếu policy mới chỉ áp dụng cho version mới, attacker có thể dùng route legacy.

### 9.1. Inventory mọi version

Kiểm kê URL versioned, unversioned, internal alias, beta, deprecated và route được gateway rewrite. Kiểm tra route có còn reachable trong production hay không.

### 9.2. Policy parity

Route cũ phải có authorization tương đương hoặc bị vô hiệu hóa. Không để endpoint legacy giữ quyền rộng vì client cũ chưa migrate.

### 9.3. Deprecation và removal

Có owner, deadline, telemetry sử dụng và kế hoạch chuyển client. Sau khi tắt route, xác minh gateway, backend và cache không còn phục vụ route đó.

### 9.4. Shadow endpoint

Debug, diagnostics, internal callback hoặc endpoint thử nghiệm có thể bị expose ngoài dự kiến. Chỉ bật trong môi trường cần thiết, xác thực rõ và không chứa bypass flag có thể bật từ request.

## 10. Browser session, cookie và CSRF

Privileged route được gọi từ browser bằng cookie session có thể bị khai thác thông qua Cross-Site Request Forgery (CSRF) nếu browser tự gửi credential theo cơ chế cookie.

### 10.1. CSRF protection

- Dùng anti-CSRF token cho request thay đổi trạng thái.
- Kiểm tra Origin/Referer theo policy khi phù hợp.
- Dùng cookie Secure, HttpOnly và SameSite phù hợp.
- Không dùng GET cho hành động thay đổi trạng thái.
- Không dựa vào CORS như biện pháp chống CSRF.
- Step-up authentication cho action nhạy cảm.

### 10.2. SameSite không phải kiểm soát duy nhất

SameSite có thể giảm một số kiểu request cross-site nhưng không thay thế CSRF token và kiểm tra server-side. Cần đánh giá subdomain, browser behavior và flow SSO.

### 10.3. Confirmation và intent binding

Với thao tác xóa hoặc cấp quyền, confirmation flow cần gắn với action, target và parameter cụ thể. Một trang xác nhận có thể bị lừa submit nếu thiếu CSRF protection hoặc request context.

## 11. CORS, browser origin và trusted proxy

CORS quyết định browser JavaScript có thể đọc response cross-origin trong một số trường hợp. Nó không thay thế authentication hoặc authorization và không ngăn mọi request cross-site được gửi.

### 11.1. CORS policy

- Allowlist origin cần thiết.
- Không phản chiếu Origin tùy ý.
- Không dùng wildcard cùng credentialed request.
- Giới hạn method và header.
- Xử lý preflight nhất quán.
- Không coi CORS deny là authorization deny.

### 11.2. Origin và Host validation

Với route nhạy cảm, xác minh host/origin theo kiến trúc và bảo vệ khỏi host header injection hoặc URL generation sai. Không tin forwarded host từ proxy không được xác thực.

### 11.3. Trusted proxy headers

Chỉ nhận forwarded identity, client IP hoặc scheme từ proxy đã xác minh. Proxy phải xóa header do client gửi và tự đặt lại. Nếu backend có thể truy cập trực tiếp, header giả có thể bypass IP-based policy hoặc audit attribution.

## 12. Service-to-service privileged route

Internal route vẫn cần authentication và authorization. “Internal network” không chứng minh service caller đáng tin.

### 12.1. Workload identity

Dùng identity riêng cho từng service, workload hoặc environment. Ưu tiên mTLS hoặc token federation phù hợp với kiến trúc. Xác minh issuer, audience, subject và trust condition.

### 12.2. Service authorization

Service A được gọi API của Service B không có nghĩa nó được thực hiện mọi action của B. B cần kiểm tra service principal, action và resource scope. Không tin tên service trong header do client tự gửi.

### 12.3. Confused deputy

Nếu một service có quyền rộng thay mặt caller, nó phải giữ caller context và kiểm tra delegated permission. Không cho phép caller dùng service identity để truy cập resource ngoài quyền của caller.

### 12.4. Network segmentation

Hạn chế route quản trị theo network và workload identity. Network control là lớp bổ sung; không thay authorization ở ứng dụng.

## 13. Delegation, impersonation và support access

Một số hệ thống cho phép support agent hoặc administrator thao tác thay người dùng khác. Đây là chức năng đặc quyền cao.

### 13.1. Delegation scope

- Xác định ai được delegate và cho mục đích gì.
- Giới hạn tenant, user, action và thời hạn.
- Không cho phép delegation tự nâng quyền.
- Phân biệt view-as với act-as.
- Yêu cầu approval hoặc ticket cho thao tác nhạy cảm.
- Hiển thị rõ identity gốc và identity được đại diện.

### 13.2. Impersonation audit

Audit cần ghi operator gốc, subject được impersonate, action, resource, lý do và session/job ID. Không ghi nhận hành động như thể user cuối đã tự thực hiện.

### 13.3. Không cấp credential của user

Impersonation nên dùng delegated context có kiểm soát, không đọc hoặc tiết lộ password, refresh token hay private key của user.

## 14. Input binding và mass assignment

Một privileged route có thể bị lạm dụng nếu request body được bind trực tiếp vào domain model có các field nội bộ.

### 14.1. Allowlist field

Tạo request DTO/command riêng cho action. Chỉ nhận field cần thiết. Các field như role, owner, tenant, approved, isAdmin, securityLevel hoặc credentialState không được sửa nếu caller không có quyền cụ thể.

### 14.2. Server-owned field

Server tự xác định actor, tenant context, approval status, timestamp và resource owner. Không lấy các giá trị này từ request body hoặc header tùy ý.

### 14.3. Validate transition

Không chỉ kiểm tra kiểu dữ liệu. Kiểm tra state transition hợp lệ, ví dụ tài khoản bị khóa không thể tự bật lại qua route profile; credential đã revoke không thể được kích hoạt lại bằng update thông thường.

### 14.4. Nested object và bulk update

Nested relation hoặc bulk payload có thể chứa field nhạy cảm sâu bên trong. Validate từng object và từng target, không chỉ kiểm tra top-level schema.

## 15. Privileged action, approval và step-up

Một số action cần kiểm soát bổ sung ngoài role thông thường.

### 15.1. Khi nào cần step-up?

Cân nhắc yêu cầu xác thực lại hoặc step-up cho:

- Cấp quyền administrator hoặc security role.
- Tạo hoặc export credential.
- Thay đổi MFA/identity provider.
- Xóa dữ liệu hoặc backup.
- Thay trust root, signing key hoặc policy.
- Mở network access rộng.
- Impersonate user hoặc thực hiện cross-tenant action.

### 15.2. Approval binding

Approval cần gắn với actor, action, resource, parameter, environment và thời hạn. Nếu request thay đổi sau khi duyệt, approval không còn hợp lệ.

### 15.3. Separation of duties

Người yêu cầu không nên tự phê duyệt các hành động có impact cao. Tách role request, approve và execute khi phù hợp. Audit phải ghi đủ các bước.

### 15.4. Break-glass

Emergency route cần identity riêng, MFA, expiry, scope hẹp, alert và post-review. Không để break-glass bỏ qua audit hoặc trở thành route thường dùng.

## 16. Rate limit, abuse và availability

Privileged route có thể bị lạm dụng để khóa tài khoản hàng loạt, tạo credential, export dữ liệu hoặc kích hoạt job nặng.

### 16.1. Rate và concurrency

Giới hạn theo principal, action, resource, tenant và environment. Không chỉ dựa vào IP vì nhiều operator có thể đi qua cùng gateway hoặc attacker có thể phân tán nguồn.

### 16.2. Action-specific quota

Đặt quota riêng cho export, role change, key rotation, password reset, account lock, purge và bulk operation. Một action nhạy cảm có thể cần quota thấp hoặc approval.

### 16.3. Idempotency

Với action có side effect, hỗ trợ idempotency key hoặc request ID. Retry không được tạo nhiều credential, job hoặc thay đổi lặp lại.

### 16.4. Abuse detection

Theo dõi action ngoài baseline, nhiều target bất thường, role escalation liên tiếp, export spike và truy cập từ network/device lạ. Kết hợp rate limit với alert và quy trình điều tra.

## 17. Error handling và information disclosure

Error response của privileged route không nên tiết lộ thông tin giúp attacker dò role, resource hoặc topology.

### 17.1. Error contract

- Trả mã lỗi ổn định và thông điệp phù hợp.
- Không trả stack trace, raw SQL, command hoặc secret.
- Không tiết lộ resource tồn tại nếu caller không được biết.
- Cung cấp correlation ID để support tra cứu.
- Phân biệt validation, authentication, authorization, conflict và server error.

### 17.2. Enumeration

Khác biệt status, body hoặc timing có thể cho biết user, tenant, key hoặc resource có tồn tại. Dùng response policy phù hợp với sensitivity. Không che lỗi đến mức làm mất khả năng vận hành; log nội bộ cần đủ chi tiết nhưng có access control và redaction.

### 17.3. Fail closed

Nếu authorization, approval hoặc identity provider không khả dụng, privileged action phải bị từ chối hoặc chuyển sang trạng thái chờ an toàn. Không cho phép vì policy lookup timeout.

## 18. Audit, monitoring và alert

Privileged route cần audit có thể truy vết từ caller tới hành động thực tế.

### 18.1. Audit fields

- Actor/principal và authentication context.
- Role, scope và policy decision.
- Method, route, API version và action.
- Resource ID, tenant và environment.
- Request/correlation ID.
- Approval, ticket hoặc incident reference.
- Parameter đã redacted/canonicalized.
- Thời điểm, kết quả và error category.
- Downstream service identity hoặc job ID.

### 18.2. Bảo vệ audit trail

Tách quyền ghi log khỏi quyền sửa/xóa log. Dùng centralized hoặc tamper-resistant storage khi phù hợp. Bảo vệ retention, integrity, time synchronization và access control. Không ghi token, password hoặc private key.

### 18.3. Dấu hiệu cần cảnh báo

- User thường gọi route đặc quyền.
- Role hoặc permission thay đổi ngoài change window.
- Một principal truy cập nhiều tenant.
- Nhiều lần denied access vào route nhạy cảm.
- Token audience/issuer bất thường.
- Break-glass hoặc impersonation ngoài incident đã ghi nhận.
- Admin route được gọi từ public network hoặc direct backend path.
- Audit pipeline bị gián đoạn.
- Một request tạo nhiều side effect hoặc export lớn.

### 18.4. Correlation

Liên kết API request với approval, job, downstream audit event và resource change. Nhờ đó có thể xác định ai yêu cầu, policy nào cho phép và service identity nào thực thi.

## 19. Kiểm thử privileged route có phạm vi

Kiểm thử cần xác định route, method, API version, role, tenant, resource và environment. Dùng account/resource thử nghiệm; không thực hiện thao tác phá hủy hoặc truy cập dữ liệu production ngoài phạm vi được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Request thiếu/sai token | Bị từ chối |
| Token | Sai issuer/audience/expiry | Bị từ chối |
| Vertical access | User role thấp gọi privileged action | Bị từ chối |
| Horizontal access | User đổi resource ID sang owner khác | Bị từ chối |
| Tenant boundary | Thay tenant context | Không truy cập chéo tenant |
| Action scope | Role chỉ được read nhưng gọi write/export | Bị từ chối |
| Route alias | Gọi qua alias hoặc API version cũ | Policy tương đương hoặc route bị tắt |
| Method | Dùng method override hoặc method khác | Không bypass authorization |
| Middleware | Policy service timeout/exception | Fail closed |
| Path normalization | Encoded path, slash hoặc case variation | Không bypass route guard |
| CSRF | Browser session gửi state-changing request cross-site | Bị chặn |
| CORS | Origin không được phép | Không được cấp quyền đọc response; auth vẫn bắt buộc |
| Proxy header | Giả mạo forwarded identity/IP | Bị bỏ qua hoặc từ chối |
| Mass assignment | Gửi field role/owner/tenant ngoài schema | Bị loại hoặc từ chối |
| Delegation | Impersonate ngoài scope/expiry | Bị từ chối và audit |
| Approval | Thay target/parameter sau approval | Approval mất hiệu lực |
| Rate limit | Lặp action nhạy cảm | Throttling/quota hoạt động |
| Idempotency | Retry cùng request | Không lặp side effect |
| Audit | Privileged action thành công/thất bại | Actor, scope, action và result được ghi |
| Error | Resource ngoài quyền hoặc handler lỗi | Không lộ dữ liệu nội bộ |
| Network | Truy cập trực tiếp bỏ qua gateway | Bị chặn |

### 19.1. Ma trận role/action

Tạo ma trận kiểm thử cho từng route:

| Principal | Read | Update | Grant role | Export | Delete |
|---|---:|---:|---:|---:|---:|
| Anonymous | Deny | Deny | Deny | Deny | Deny |
| Regular user | Own scope | Own fields | Deny | Own data nếu được phép | Deny |
| Tenant operator | Tenant scope | Tenant scope | Theo policy | Tenant scope/approval | Theo policy |
| Security admin | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Approval nếu nhạy cảm | Dual control nếu cần |
| Automation | Job scope | Job scope | Chỉ khi được cấp | Job scope | Explicit allowlist |

Ma trận phải phản ánh policy thực tế; không mặc định mọi security admin hoặc automation đều được phép mọi hành động.

### 19.2. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm route, method, resolver hoặc API version.
- Thay router, gateway, reverse proxy hoặc middleware order.
- Thay identity provider, token claim hoặc session policy.
- Thay RBAC/ABAC, role mapping hoặc tenant model.
- Thêm support impersonation hoặc delegation.
- Thay privileged action, approval hoặc break-glass.
- Thay request DTO, resource selector hoặc bulk endpoint.
- Thay audit, rate limit, network exposure hoặc policy engine.

Mỗi finding cần gắn route, method, principal, action, resource, tenant, policy, evidence và kết quả retest.

## 20. Ví dụ: route cấp quyền quản trị cho thành viên tenant

Một ứng dụng SaaS có route cho phép tenant owner cấp role cho thành viên. Route nhận member ID và role mới.

### 20.1. Thiết kế có rủi ro

- Server chỉ kiểm tra caller đã đăng nhập.
- Request body có thể gửi tenant ID, member ID và role bất kỳ.
- Model binding cập nhật trực tiếp trường role.
- Không kiểm tra caller có phải owner của tenant đó.
- Không giới hạn role được cấp.
- Route legacy dùng middleware khác.
- Không có audit hoặc approval cho role nhạy cảm.

Attacker có thể sửa tenant/member ID, cấp role cao hơn quyền của mình hoặc gọi route legacy để bypass policy.

### 20.2. Thiết kế an toàn hơn

- Xác thực caller và yêu cầu step-up cho role đặc quyền.
- Lấy tenant context từ identity đã xác minh.
- Resolve member trong tenant phía server.
- Kiểm tra caller có permission grant-role trên member đó.
- Allowlist role mà caller được phép cấp; không cho tự cấp role cao hơn.
- Dùng command DTO chỉ nhận member ID và role hợp lệ.
- Kiểm tra state transition và separation of duties.
- Route legacy bị tắt hoặc áp dụng policy tương đương.
- Audit actor, tenant, member, old/new role, approval và kết quả.
- Alert khi role nhạy cảm được cấp hoặc có nhiều lần bị từ chối.

### 20.3. Luồng tham khảo

~~~text
Authenticated tenant owner
          |
          v
Step-up authentication
          |
          v
Resolve tenant from trusted identity
          |
          v
Resolve member within tenant
          |
          v
Authorize grant-role action
          |
          v
Validate allowed role transition
          |
          v
Approval if privileged role
          |
          v
Update membership + audit
~~~

### 20.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Identity | SSO, MFA và session assurance |
| Route | Method/path canonicalization và middleware guard |
| Authorization | Action, resource, tenant và role ceiling |
| Input | DTO allowlist và server-owned context |
| Workflow | Step-up, approval và separation |
| Service | Recheck policy và atomic state transition |
| Operations | Audit, alert, rate limit và incident response |

## 21. Sai lầm thường gặp

- **Chỉ ẩn route trên frontend:** attacker vẫn có thể gọi trực tiếp endpoint.
- **Chỉ kiểm tra đăng nhập:** authenticated không đồng nghĩa authorized.
- **Dựa vào tên /admin:** route có tên quản trị vẫn có thể thiếu policy.
- **Chỉ kiểm tra role chung:** bỏ qua action và resource scope.
- **Tin resource ID hoặc tenant ID từ client:** có thể dẫn tới horizontal escalation.
- **Dùng service identity quá rộng:** route trở thành confused deputy.
- **Middleware fail-open:** policy service lỗi nhưng handler vẫn chạy.
- **Chỉ bảo vệ API version mới:** legacy route trở thành đường bypass.
- **Cho GET thay đổi trạng thái:** tăng nguy cơ CSRF và cache side effect.
- **Coi CORS là authorization:** CORS không quyết định quyền nghiệp vụ.
- **Tin forwarded header:** client có thể giả mạo identity/IP nếu proxy không làm sạch.
- **Bind trực tiếp domain model:** mass assignment có thể thay role hoặc owner.
- **Approval không gắn parameter:** target có thể thay sau khi duyệt.
- **Không audit read/export:** bỏ sót hoạt động trích xuất dữ liệu.
- **Không giới hạn rate:** một route có thể khóa user hoặc export dữ liệu hàng loạt.
- **Không kiểm tra alternate route:** alias, method override hoặc path normalization có thể bỏ qua guard.

## 22. Checklist rà soát Privileged route

- [ ] Privileged route được inventory theo method, path, action, version và owner.
- [ ] Route được phân loại theo mức tác động và loại dữ liệu.
- [ ] Authentication xác minh identity, issuer, audience, expiry và session state.
- [ ] MFA/step-up áp dụng cho action có impact cao.
- [ ] Authorization kiểm tra action và resource cụ thể.
- [ ] Tenant/environment context lấy từ nguồn server-side đáng tin.
- [ ] Vertical và horizontal privilege escalation được kiểm thử.
- [ ] Service-to-service route xác minh workload identity và delegated scope.
- [ ] Middleware chạy theo thứ tự an toàn và fail closed.
- [ ] Route matching, path normalization và HTTP method không tạo bypass.
- [ ] Legacy/API version/alias có policy tương đương hoặc đã bị tắt.
- [ ] Browser session có CSRF protection cho state-changing action.
- [ ] CORS không được dùng thay authentication/authorization.
- [ ] Trusted proxy header được làm sạch và chỉ nhận từ proxy tin cậy.
- [ ] Request DTO allowlist, server-owned field và state transition được kiểm soát.
- [ ] Delegation/impersonation có scope, expiry và audit.
- [ ] Privileged action có step-up, approval hoặc dual control khi cần.
- [ ] Break-glass có identity riêng, expiry, alert và post-review.
- [ ] Rate limit, quota và idempotency được cấu hình.
- [ ] Error response không lộ secret, stack trace hoặc resource nhạy cảm.
- [ ] Audit ghi actor, action, resource, tenant, approval và kết quả.
- [ ] Audit log có integrity, retention và quyền truy cập tách biệt.
- [ ] Có alert cho escalation, cross-tenant access, export và policy drift.
- [ ] Có runbook revoke session/token, disable route và điều tra sự cố.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Privileged route là đường truy cập có thể thay đổi quyền, dữ liệu hoặc trạng thái hệ thống với tác động lớn. Bảo vệ route cần xác thực mạnh, authorization theo action và resource, tenant isolation, kiểm soát middleware và loại bỏ đường bypass qua alias, method hoặc API version cũ. Service identity, delegation, approval và break-glass phải có scope và thời hạn rõ. Audit, rate limit, error handling và kiểm thử theo ma trận role/action giúp phát hiện việc cấp quyền sai hoặc sử dụng route trái phép. Khi mỗi request được gắn với principal, action, resource và policy decision cụ thể, tổ chức có thể giảm nguy cơ privilege escalation và giới hạn blast radius của control plane.

