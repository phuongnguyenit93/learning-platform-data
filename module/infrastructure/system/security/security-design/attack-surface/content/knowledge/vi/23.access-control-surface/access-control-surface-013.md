# Administrative bypass

Administrative bypass là tình huống một người gọi có thể truy cập chức năng quản trị mà không đi qua đầy đủ các bước xác thực, kiểm tra quyền, kiểm soát thiết bị hoặc quy trình phê duyệt mà hệ thống yêu cầu. Bypass có thể xuất hiện ở một route quản trị bị thiếu middleware, một API cũ không được bảo vệ, một hostname nội bộ có thể truy cập từ Internet, một header tin cậy do client tự đặt, hoặc một luồng hỗ trợ khẩn cấp được cấu hình quá rộng.

Chức năng quản trị thường có tác động lớn: thay đổi người dùng và vai trò, đọc dữ liệu nhạy cảm, sửa cấu hình, tạo credential, quản lý tenant, điều khiển workload, triển khai phần mềm hoặc thay đổi chính sách bảo mật. Vì vậy, chỉ một đường truy cập quản trị bị bỏ sót cũng có thể làm mất hiệu lực của các lớp kiểm soát chính. Một trang admin không có liên kết trên giao diện vẫn có thể được gọi trực tiếp; một backend chỉ dự kiến nhận traffic từ gateway vẫn có thể bị truy cập qua load balancer, service port hoặc đường mạng khác.

Cần phân biệt administrative bypass với một cơ chế truy cập khẩn cấp được thiết kế và phê duyệt. Break-glass access có thể cần thiết khi hệ thống identity chính gặp sự cố, nhưng phải có điều kiện kích hoạt, danh tính riêng, phạm vi quyền giới hạn, thời hạn ngắn, audit độc lập và quy trình thu hồi. Một tài khoản dùng chung, mật khẩu tĩnh hoặc header đặc biệt không có giám sát không phải là break-glass control an toàn.

Trong quản lý attack surface, cần xem chức năng quản trị như một nhóm tài sản và điểm vào có mức đặc quyền cao. Bài học này hướng dẫn cách kiểm kê mọi đường truy cập quản trị; phân loại principal và quyền; bảo vệ gateway, backend, network và control plane; phát hiện trust confusion, alternate route, debug interface và support impersonation; thiết kế step-up authentication, privileged access management, break-glass và audit; đồng thời kiểm thử các đường bypass trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích administrative bypass và phân biệt với break-glass access được kiểm soát.
- Xác định chức năng, route, API, host, port và control plane có quyền quản trị.
- Lập inventory theo principal, permission, authentication, authorization và entry point.
- Nhận diện bypass qua gateway, reverse proxy, direct backend, alternate hostname và legacy API.
- Đánh giá rủi ro từ trusted header, forwarded identity và network-based trust.
- Thiết kế default-deny, explicit admin policy và separation of duties.
- Áp dụng MFA, step-up authentication, privileged access management và just-in-time access.
- Bảo vệ support impersonation, service account và emergency access.
- Kiểm soát admin session, credential, token, device và network context.
- Ghi audit event có thể truy vết và cảnh báo hành vi đặc quyền bất thường.
- Kiểm thử admin route với anonymous, user thường, token thiếu scope và alternate path.
- Xây dựng quy trình containment và review khi phát hiện bypass.

## 1. Administrative bypass trong attack surface

Administrative bypass xảy ra khi caller đạt được khả năng quản trị mà không thỏa mãn policy dự kiến. Bypass có thể là hoàn toàn không cần xác thực, hoặc chỉ cần một điều kiện yếu hơn đáng kể so với yêu cầu như MFA, role cụ thể, tenant boundary hay approval.

Ví dụ về chức năng quản trị:

- Tạo, khóa, xóa hoặc khôi phục tài khoản.
- Gán role, permission hoặc membership.
- Đọc dữ liệu người dùng hoặc tenant khác.
- Thay đổi billing, payment, quota hoặc subscription.
- Tạo API key, service account hoặc certificate.
- Thay đổi cấu hình security, network hoặc identity provider.
- Xem log, trace, backup hoặc dữ liệu vận hành.
- Chạy command, job, migration hoặc deployment.
- Quản lý container, cluster, cloud resource hoặc database.
- Bật feature flag, tắt kiểm soát hoặc thay đổi release channel.

### 1.1. Administrative surface rộng hơn trang admin

Không chỉ giao diện web admin mới là điểm vào quản trị. Inventory cần bao gồm:

- Admin UI và API mà UI gọi.
- API version cũ và endpoint tương thích ngược.
- Internal API và service management endpoint.
- CLI, automation endpoint và deployment interface.
- Cloud console, control plane và provider API.
- Kubernetes API, dashboard, admission webhook và operator.
- Database management endpoint và backup console.
- Identity provider, SSO administration và directory sync.
- Support portal, impersonation và account recovery.
- Debug, diagnostics, profiling và maintenance endpoint.
- Job runner, scheduler, message broker và task management.
- Feature flag, remote configuration và secret management.

Một giao diện admin có thể gọi nhiều service phía sau. Mỗi service và từng API action cần có policy riêng; không suy luận rằng quyền truy cập vào UI tự động chứng minh mọi backend call đã được bảo vệ.

### 1.2. Các dạng bypass

| Dạng bypass | Ví dụ | Nguyên nhân thường gặp |
|---|---|---|
| Missing authentication | API quản trị nhận request không token | Middleware thiếu hoặc route bị mount ngoài nhóm bảo vệ |
| Missing authorization | User đã đăng nhập gọi được admin action | Chỉ kiểm tra authenticated, không kiểm tra permission |
| Alternate route | API cũ hoặc host phụ bỏ qua policy | Inventory không đầy đủ |
| Gateway bypass | Truy cập trực tiếp backend | Backend tin gateway nhưng network vẫn cho truy cập |
| Header trust | Client tự gửi header xác nhận admin | Tin forwarded identity không có nguồn xác thực |
| Network trust | Bất kỳ host nội bộ nào cũng được xem là admin | Dựa vào vị trí mạng thay identity |
| Session bypass | Token cũ hoặc session yếu vẫn thực hiện thao tác nhạy cảm | Không step-up hoặc revoke đúng |
| Support impersonation | Nhân viên support truy cập tài khoản mà không có approval | Quyền impersonation rộng và audit thiếu |
| Emergency access abuse | Tài khoản khẩn cấp tồn tại lâu dài | Break-glass không có expiry và review |
| Control-plane exposure | Admin port hoặc management API public | Network boundary hoặc firewall sai |
| Configuration bypass | Feature flag tắt kiểm tra quyền | Cấu hình thay đổi không có policy guard |

### 1.3. Bypass có thể nằm ở nhiều lớp

~~~mermaid
flowchart LR
    C[Caller] --> W[Internet / corporate network]
    W --> E[CDN / WAF]
    E --> G[API gateway]
    G --> B[Application backend]
    B --> S[Admin service]
    S --> D[Database / cloud control plane]
    C --> A[Alternate host / legacy API]
    A --> B
    C --> N[Direct network path]
    N --> S
    I[Identity provider and policy] --> G
    I --> B
    P[Privileged access controls] --> S
    L[Independent audit] <-->|Events| G
    L <-->|Events| B
    L <-->|Events| S
~~~

Nếu gateway yêu cầu MFA nhưng backend cho phép request trực tiếp dựa trên header do client gửi, policy ở gateway không còn là hàng rào đủ tin cậy. Tương tự, nếu UI ẩn một chức năng nhưng API không kiểm tra quyền, việc ẩn nút không ngăn được caller gọi API.

## 2. Xác định chức năng và principal quản trị

Bắt đầu bằng việc xác định hành động nào được xem là administrative. Phân loại theo tác động và phạm vi quyền thay vì chỉ dựa trên tên route hoặc role label.

### 2.1. Nhóm hành động

| Nhóm | Ví dụ | Mức nhạy cảm cần xem xét |
|---|---|---|
| Identity administration | Tạo user, reset MFA, gán role | Có thể chiếm hoặc mở rộng tài khoản |
| Tenant administration | Đổi owner, cấu hình tenant, export dữ liệu | Có thể vượt ranh giới tenant |
| Security configuration | Thay policy, allowlist, auth setting | Có thể vô hiệu hóa kiểm soát |
| Data administration | Query, export, restore, delete | Có thể đọc hoặc phá dữ liệu lớn |
| Infrastructure administration | Quản lý host, network, cluster | Có thể kiểm soát workload |
| Release administration | Deploy, rollback, sign, publish | Có thể đưa code vào production |
| Financial administration | Refund, payout, billing adjustment | Có thể gây tổn thất tài chính |
| Support operations | Impersonate, unlock, recover | Có thể truy cập dữ liệu user |
| Observability administration | Log search, trace, profiler | Có thể lộ secret hoặc dữ liệu cá nhân |

### 2.2. Principal và quyền

Các principal có thể bao gồm:

- Human administrator.
- Operator hoặc site reliability engineer.
- Security responder.
- Support agent.
- Tenant administrator.
- Workload/service identity.
- CI/CD deployment identity.
- Cloud role hoặc federated principal.
- Emergency/break-glass identity.
- Automation bot hoặc scheduled job.

Mỗi principal cần có owner, purpose, authentication method, permission scope, environment, expiry hoặc review cycle. Không gộp mọi loại principal vào một nhóm admin chung. Support agent có thể cần xem trạng thái ticket nhưng không cần export dữ liệu toàn tenant; deployment identity có thể cần cập nhật một service nhưng không cần thay IAM policy.

### 2.3. Role không phải policy đầy đủ

Role-based access control (RBAC) có thể giúp quản lý quyền theo nhóm, nhưng role label không đủ để quyết định mọi hành động. Cần xét:

- Action: read, create, update, delete, approve, deploy.
- Resource: user, tenant, project, cluster, secret.
- Scope: một object, một tenant, một region hay toàn tổ chức.
- Context: environment, device posture, network, time, ticket.
- Relationship: ownership, delegated administration, approval.
- State: action có đang trong trạng thái cho phép hay không.

Một user có role admin ở tenant A không tự động có quyền admin tenant B hoặc toàn hệ thống.

## 3. Administrative route inventory

Inventory phải bao gồm đường đi thực tế của request, không chỉ route được khai báo trong một repository.

### 3.1. Trường dữ liệu cần ghi

| Nhóm | Trường |
|---|---|
| Route | ID, host, path, method, version |
| Function | Hành động quản trị và business impact |
| Entry point | UI, API, gateway, ingress, CLI, provider API |
| Backend | Service, port, protocol, direct reachability |
| Identity | Principal type, issuer, audience, auth method |
| Authorization | Role, permission, scope, resource policy |
| Step-up | MFA, re-authentication, approval requirement |
| Network | Allowed source, private endpoint, service mesh |
| Credential | Token type, secret reference, lifetime |
| Session | Idle timeout, absolute timeout, revocation |
| Audit | Event type, actor, target, outcome, correlation ID |
| Owner | Business owner, technical owner, approver |
| Lifecycle | Active, deprecated, emergency, last review |
| Test | Anonymous test, low-privilege test, bypass test |

Không lưu mật khẩu, token, private key hoặc session cookie trong inventory. Dùng reference tới secret manager hoặc principal identifier.

### 3.2. Thu thập từ nhiều nguồn

Đối chiếu:

- Application router và controller.
- OpenAPI/GraphQL schema.
- API gateway, ingress và reverse proxy configuration.
- Cloud IAM policy và provider control-plane API.
- Kubernetes RBAC, RoleBinding, ClusterRoleBinding và admission policy.
- Admin UI network calls.
- CLI command và automation workflow.
- Support portal và impersonation flow.
- CI/CD workflow, deployment job và runner identity.
- Firewall, security group, private endpoint và service mesh.
- Runtime access log và network flow log.

Static route inventory có thể bỏ sót route được tạo động, plugin endpoint, cloud API hoặc endpoint do framework tự cung cấp. Runtime evidence giúp phát hiện đường truy cập chưa được ghi trong source manifest.

### 3.3. Access matrix

Ma trận mẫu:

| Hành động | Anonymous | User thường | Support | Tenant admin | Platform admin |
|---|---:|---:|---:|---:|---:|
| Đọc nội dung public | Allow | Allow | Allow | Allow | Allow |
| Đọc hồ sơ của chính mình | Deny | Own | Theo ticket | Theo tenant | Theo policy |
| Đọc hồ sơ tenant khác | Deny | Deny | Có approval, giới hạn | Deny | Có kiểm soát |
| Gán role platform admin | Deny | Deny | Deny | Deny | Approval riêng |
| Xem secret production | Deny | Deny | Deny | Deny | JIT, audited |
| Deploy service | Deny | Deny | Deny | Theo scope | Deployment permission |
| Dùng break-glass | Deny | Deny | Deny | Deny | Điều kiện khẩn cấp |

Các giá trị trong bảng là ví dụ. Phải xác định quyền theo nhiệm vụ thực tế, resource scope và approval workflow. Không nên cấp quyền rộng chỉ vì một nhóm cần xử lý một số ticket hiếm gặp.

## 4. Default-deny và policy enforcement

Administrative access nên mặc định bị từ chối nếu không có policy cho phép rõ ràng. Policy phải được áp dụng tại nơi thực thi hành động, kể cả khi đã có gateway hoặc UI enforcement.

### 4.1. Nguyên tắc

- Mỗi admin action có permission cụ thể.
- Không có policy hoặc policy lookup lỗi thì từ chối.
- Không dùng role name từ request body để quyết định quyền.
- Không tin thông tin identity do client tự gửi.
- Backend tự xác minh identity hoặc xác minh assertion được ký từ issuer tin cậy.
- Tách permission đọc, sửa, xóa, approve và deploy.
- Kiểm tra tenant/resource scope tại thời điểm thực thi.
- Thay đổi quyền đặc quyền cần audit và review.
- Không để feature flag thông thường tắt authorization.
- Policy change phải được version hóa và kiểm thử.

### 4.2. Kiểm tra tại handler/service layer

Ví dụ pseudocode:

~~~text
function updateAdminSetting(request):
    principal = verifyIdentity(request.credential)

    if principal is missing:
        deny("authentication_required")

    if not policy.allows(
        principal,
        action = "settings:update",
        resource = request.target,
        context = request.security_context
    ):
        deny("permission_denied")

    requireStepUpIfSensitive(principal, request.target)
    validateBusinessRules(request.body)
    recordAdminAudit(principal, request.target, "settings:update")
    applyChange(request.body)
~~~

Đây là logic tham chiếu, không phải code dùng trực tiếp. Hàm verifyIdentity phải kiểm tra chữ ký, issuer, audience, expiry và các ràng buộc liên quan. Policy phải được thực thi phía server và không phụ thuộc trạng thái nút hoặc menu trên giao diện.

### 4.3. Separation of duties

Một số hành động cần người tạo và người phê duyệt khác nhau, ví dụ:

- Tạo và phê duyệt quyền platform administrator.
- Tạo secret và phê duyệt việc đưa secret vào production.
- Đề xuất và thực hiện thay đổi IAM policy.
- Tạo release và phê duyệt production deployment.
- Yêu cầu export dữ liệu lớn và chấp thuận export.
- Kích hoạt break-glass và review phiên truy cập.

Không để cùng một principal tự tạo, tự phê duyệt và tự xóa dấu vết của hành động nhạy cảm.

## 5. Bypass qua gateway, reverse proxy và backend

Một gateway có thể xác thực user, áp dụng MFA hoặc kiểm tra role trước khi chuyển request. Tuy nhiên, nếu backend có đường truy cập khác, attacker có thể bỏ qua gateway.

### 5.1. Direct backend access

Kiểm tra:

- Backend có public IP hoặc public load balancer không.
- Service port có thể truy cập từ subnet không cần thiết không.
- Kubernetes NodePort, LoadBalancer hoặc ingress phụ có mở không.
- Internal DNS có thể resolve từ mạng ngoài không.
- Alternate hostname hoặc legacy listener có cùng handler không.
- Admin service có bind trên mọi interface không.
- Firewall/security group có allow source quá rộng không.
- Service mesh có policy xác thực workload identity không.

Backend cần xác minh identity và authorization độc lập theo threat model. Nếu gateway phát hành assertion cho backend, backend chỉ chấp nhận assertion được ký bởi issuer đã cấu hình, kiểm tra audience/service target, expiry và chống replay. Không chấp nhận một header tên như X-Admin-User chỉ vì request đến từ một địa chỉ IP được cho là nội bộ.

### 5.2. Gateway policy mismatch

Một route có thể được bảo vệ ở gateway nhưng không được bảo vệ ở backend do:

- Path rewrite trước hoặc sau khi policy được đánh giá.
- Method override.
- Route wildcard hoặc alias.
- Khác biệt trailing slash, percent-encoding hoặc case.
- Host-based routing không đồng nhất.
- Một gateway instance có cấu hình cũ.
- Header identity bị giữ nguyên từ client.
- Backend chấp nhận request không có gateway signature.

Kiểm tra request path ở từng lớp và xác định canonical route/method mà application thực sự xử lý.

### 5.3. Internal network không đồng nghĩa trusted

Một máy trong corporate network, VPN hoặc cluster có thể bị compromise. Network location chỉ nên là một tín hiệu context, không thay thế identity, authorization và workload authentication. Dùng segmentation, mTLS hoặc workload identity, egress controls và policy theo service.

## 6. Bypass qua trusted header và identity propagation

Một số hệ thống dùng reverse proxy để xác thực rồi truyền identity tới backend bằng header. Thiết kế này chỉ an toàn nếu backend chỉ nhận traffic từ proxy tin cậy và header được proxy ghi đè.

### 6.1. Rủi ro header spoofing

Các header nhạy cảm có thể gồm:

- X-Authenticated-User.
- X-User-Id.
- X-Role hoặc X-Admin.
- X-Forwarded-User.
- X-Remote-User.
- X-Original-URL.
- X-Forwarded-For và X-Forwarded-Host.

Nếu client có thể gửi header này và backend tin giá trị đó, caller có thể tự nhận là admin hoặc thay đổi context được dùng trong authorization.

### 6.2. Kiểm soát

- Proxy phải xóa header identity do client gửi trước khi ghi header đã xác minh.
- Backend chỉ chấp nhận traffic từ proxy/service identity được xác thực.
- Dùng signed assertion hoặc token có audience dành riêng cho backend khi phù hợp.
- Xác minh issuer, signature, audience, expiry và key rotation.
- Không dùng source IP đơn lẻ làm bằng chứng identity.
- Tách header dùng cho logging khỏi claim dùng cho authorization.
- Không cho client chọn user ID hoặc role trong header để thay principal.
- Kiểm tra mọi đường truy cập backend ngoài proxy.

### 6.3. Forwarded header và trusted proxy chain

Chỉ tin số hop và proxy đã cấu hình. Nếu ứng dụng chọn phần tử đầu tiên của X-Forwarded-For mà không xác định proxy chain, client có thể giả source IP. Không dùng forwarded IP để cấp quyền admin. Có thể dùng nó cho rate limit hoặc điều tra khi nguồn header được xác minh đúng.

## 7. Alternate host, path, port và protocol

Administrative bypass thường xuất hiện ở entry point ít được biết đến hơn.

Các biến thể cần inventory:

- admin.example.test và api.example.test.
- Host cũ còn trỏ tới backend.
- HTTP listener bên cạnh HTTPS.
- Port management hoặc debug.
- Internal DNS name.
- Service IP, node IP hoặc pod port.
- API version cũ.
- Path alias hoặc rewrite.
- GraphQL endpoint dùng chung.
- RPC/gRPC management method.
- WebSocket hoặc streaming admin channel.
- CLI/automation endpoint.
- Provider-specific management API.

### 7.1. Host header và virtual host

Không cho Host header tùy ý chọn virtual host hoặc tenant context. Chỉ chấp nhận host được cấu hình; xử lý redirect canonical rõ ràng. Kiểm tra reverse proxy và application không diễn giải host khác nhau. Không dùng hostname không công khai như bằng chứng xác thực.

### 7.2. HTTP và TLS

Management endpoint cần TLS và cấu hình certificate phù hợp. Không để HTTP nội bộ không xác thực chỉ vì traffic nằm trong subnet riêng. Nếu dùng mTLS, quản lý certificate issuance, identity mapping, expiry, rotation và revocation.

### 7.3. Path normalization

Test slash kép, encoded separator, dot segment, case sensitivity, Unicode normalization và rewrite. Các lớp phải thống nhất cách chuẩn hóa và không được áp policy trên một path nhưng dispatch tới handler khác.

## 8. Admin UI, API và frontend-only restriction

Ẩn menu, nút hoặc route trên frontend chỉ cải thiện trải nghiệm. Nó không phải access control.

### 8.1. Frontend không phải enforcement point

Không dựa vào:

- Menu chỉ hiện với role admin.
- Nút disabled trong browser.
- JavaScript kiểm tra role trước khi gửi request.
- Route guard phía client.
- URL khó đoán.
- Hidden field hoặc local storage flag.
- Feature flag chỉ được kiểm tra ở UI.

Attacker có thể gọi API trực tiếp hoặc thay đổi client state. Mọi thao tác phải được kiểm tra ở server.

### 8.2. Admin API

Mỗi API action cần permission riêng. Không dùng một quyền admin chung cho toàn bộ endpoint nếu các hành động có tác động khác nhau. Đặc biệt, các thao tác đọc dữ liệu nhạy cảm, thay đổi role, export, delete, deploy và quản lý credential cần được phân quyền riêng.

### 8.3. GraphQL và RPC

Với GraphQL, bảo vệ từng resolver/mutation và object, không chỉ endpoint /graphql. Với gRPC/RPC, áp dụng policy theo service/method và xác minh metadata identity. Một endpoint chung có thể chứa cả thao tác public lẫn admin; kiểm tra route-level đơn thuần không đủ.

## 9. Privileged session và step-up authentication

Admin session có thể tồn tại lâu hoặc được dùng cho nhiều hành động. Cần kiểm soát vòng đời session và yêu cầu xác thực mạnh hơn khi thực hiện hành động nhạy cảm.

### 9.1. MFA và step-up

Yêu cầu MFA hoặc re-authentication theo risk và mức ảnh hưởng, ví dụ:

- Thay đổi MFA, email hoặc phương thức recovery.
- Gán role admin hoặc tạo service principal.
- Đọc/export dữ liệu nhạy cảm quy mô lớn.
- Thay đổi security policy hoặc identity provider.
- Xem hoặc rotate production secret.
- Thực hiện payout, refund hoặc thay đổi billing quan trọng.
- Deploy hoặc rollback production.
- Kích hoạt break-glass.

Step-up cần gắn với hành động cụ thể, có thời hạn ngắn và được ghi audit. Không xem việc đã đăng nhập từ đầu phiên là đủ cho mọi hành động đặc quyền.

### 9.2. Session controls

- Idle timeout và absolute lifetime.
- Re-authentication cho hành động rủi ro cao.
- Token audience và scope giới hạn.
- Secure, HttpOnly, SameSite cookie phù hợp.
- Session revocation khi role thay đổi hoặc thiết bị bị mất.
- Không dùng chung session admin giữa nhiều người.
- Kiểm soát concurrent session.
- Gắn session với principal, device và authentication strength.
- Không ghi session token vào log hoặc URL.

### 9.3. Device và context

Có thể yêu cầu thiết bị được quản lý, posture phù hợp, VPN hoặc trusted access proxy cho một số hành động. Các tín hiệu này bổ sung cho identity và authorization. Nếu device posture service không khả dụng, quyết định fail-safe phải được xác định trước; không tự động hạ quyền mà không audit.

## 10. Privileged Access Management và just-in-time access

Privileged Access Management (PAM) giúp kiểm soát việc cấp, sử dụng và thu hồi quyền cao. Just-in-time (JIT) access cấp quyền trong khoảng thời gian cần thiết thay vì duy trì quyền thường trực.

### 10.1. JIT workflow

1. Người dùng yêu cầu quyền với resource và action cụ thể.
2. Hệ thống kiểm tra identity, role nền và điều kiện truy cập.
3. Người phê duyệt xem lý do, scope và thời lượng.
4. Policy engine cấp quyền ngắn hạn.
5. Session được ghi audit và theo dõi.
6. Quyền tự hết hạn hoặc bị thu hồi khi công việc kết thúc.
7. Review sau truy cập nếu hành động có rủi ro cao.

### 10.2. Giới hạn JIT

- Scope theo resource, action, tenant và environment.
- Expiry ngắn, có thể gia hạn qua approval.
- Không cấp quyền rộng hơn ticket hoặc change request.
- Revoke khi user rời nhóm hoặc incident kết thúc.
- Không cho requester tự approve quyền của chính mình.
- Ghi lý do và reference tới ticket/change.
- Theo dõi quyền thực tế đã sử dụng.

### 10.3. Privileged workstation và session broker

Với quyền quản trị hạ tầng, có thể dùng privileged access workstation, bastion hoặc session broker. Kiểm soát cần gồm identity, device posture, MFA, session recording phù hợp, command policy, egress restriction và audit. Bastion chỉ là điểm kiểm soát bổ sung; không biến mọi kết nối từ bastion thành đáng tin mà bỏ qua authorization ở target.

## 11. Support impersonation và delegated administration

Support staff đôi khi cần xem trải nghiệm của người dùng hoặc hỗ trợ tenant admin. Đây là chức năng nhạy cảm vì có thể cho phép truy cập dữ liệu dưới danh nghĩa người khác.

### 11.1. Rủi ro

- Impersonation không cần ticket hoặc approval.
- Support role có quyền đọc quá rộng.
- Không có banner cho biết đang impersonate.
- Session impersonation không hết hạn.
- Có thể thực hiện giao dịch hoặc thay đổi credential.
- Actor gốc không được ghi trong audit.
- User bị impersonate không được thông báo khi policy yêu cầu.
- Support có thể thay đổi quyền hoặc xóa dấu vết.

### 11.2. Kiểm soát

- Yêu cầu ticket, purpose và approval phù hợp.
- Giới hạn tenant, user, data field và thời lượng.
- Ưu tiên read-only impersonation.
- Chặn hành động nhạy cảm như thay password, MFA, payout hoặc gán role.
- Hiển thị rõ trạng thái impersonation.
- Ghi cả support principal và target principal.
- Audit mọi read/write và export.
- Có thể kết thúc session và revoke ngay.
- Review mẫu và phát hiện hành vi bất thường.
- Thông báo cho khách hàng theo chính sách và cam kết dịch vụ.

### 11.3. Delegated administration

Tenant admin có thể được phép quản lý user trong tenant của mình. Authorization phải ràng buộc tenant từ identity đã xác minh và resource relationship, không lấy tenant ID tùy ý từ request. Không để delegated admin dùng endpoint global hoặc sửa membership của tenant khác.

## 12. Break-glass và emergency access

Break-glass là cơ chế dự phòng cho tình huống hệ thống xác thực hoặc quy trình thường ngày không khả dụng. Cơ chế này cần được thiết kế trước, diễn tập và audit.

### 12.1. Điều kiện thiết kế

- Chỉ dùng cho tình huống được định nghĩa.
- Có owner và người phê duyệt hoặc cơ chế dual control.
- Credential riêng, không dùng chung hằng ngày.
- MFA hoặc hardware-backed factor nếu có thể.
- Credential được lưu trong vault có kiểm soát.
- Thời hạn ngắn và rotate sau khi dùng.
- Alert tức thời khi kích hoạt.
- Log gửi tới hệ thống audit độc lập.
- Scope tối thiểu để khôi phục dịch vụ.
- Review sau sự kiện và xác nhận thu hồi.

### 12.2. Emergency identity

Emergency identity không nên là một account admin thường trực được dùng thay cho SSO. Nếu cần credential offline, bảo quản theo quy trình kiểm soát vật lý, dual custody và kiểm tra định kỳ. Không đặt password trong wiki, source code, script hoặc file cấu hình.

### 12.3. Khi identity provider bị lỗi

Quy trình cần xác định:

- Điều kiện xác nhận outage.
- Người có thẩm quyền kích hoạt.
- Hệ thống và action được phép.
- Cách xác minh người sử dụng emergency identity.
- Cách ghi audit khi log trung tâm không khả dụng.
- Cách đồng bộ evidence sau khi hệ thống phục hồi.
- Cách rotate/revoke credential.
- Điều kiện kết thúc break-glass.

Không biến outage tạm thời thành lý do mở admin API công khai hoặc tắt authorization toàn hệ thống.

## 13. Cloud control plane và infrastructure administration

Cloud control plane có thể thay đổi identity, network, compute, storage, key management và logging. Bảo vệ application admin UI mà bỏ qua cloud IAM vẫn để lại đường quản trị quan trọng.

### 13.1. Cloud IAM

- Dùng role theo nhiệm vụ thay quyền owner/admin toàn account.
- Hạn chế wildcard action và resource.
- Dùng federation/SSO thay credential dài hạn khi phù hợp.
- Bật MFA cho human privileged access.
- Dùng workload identity cho automation.
- Giới hạn cross-account/tenant trust.
- Review trust policy và assume-role condition.
- Ghi audit cho policy change và privilege escalation.
- Dùng permission boundary hoặc guardrail phù hợp.
- Tách quyền quản lý log/audit khỏi quyền quản trị workload.

### 13.2. Cloud metadata và instance identity

Không để application hoặc SDK có thể lấy credential đặc quyền không cần thiết từ metadata service. Dùng role riêng cho workload, giới hạn action/resource và bảo vệ metadata endpoint theo khuyến nghị nền tảng. Kiểm tra SSRF hoặc local access có thể lấy credential.

### 13.3. Control plane endpoint

Management API, console, database admin và cloud provider endpoint cần identity, scope và audit. Private endpoint giúp giới hạn network exposure nhưng không thay thế IAM. Không dùng IP allowlist làm kiểm soát duy nhất cho quyền quản trị.

## 14. Kubernetes và container administration

Kubernetes API là control plane có thể tạo workload, mount secret, thay đổi RBAC và truy cập node. Quyền cluster-admin cần được cấp rất hạn chế.

Rà soát:

- API server endpoint và network reachability.
- Authentication mode và identity provider.
- Role/ClusterRole và binding.
- Service account token và automount.
- Admission controller và policy.
- Secrets access và namespace scope.
- Node access, kubelet và debug endpoint.
- Dashboard, metrics và management add-on.
- CI/CD deploy identity.
- Break-glass kubeconfig và certificate.
- Audit policy và retention.

Không cấp cluster-admin cho pipeline chỉ để deploy một workload. Dùng Role theo namespace, action và resource; giới hạn quyền tạo pod nếu điều đó có thể dẫn tới mount secret hoặc dùng service account mạnh hơn.

## 15. Service account và automation identity

Service account thường chạy lâu dài và không có người theo dõi trực tiếp. Một service identity có quyền admin rộng có thể trở thành đường bypass khó phát hiện.

### 15.1. Quy tắc

- Một identity cho một workload hoặc purpose khi có thể.
- Không chia sẻ key giữa môi trường dev, staging và production.
- Dùng short-lived token hoặc federation.
- Giới hạn audience, scope, action và resource.
- Rotate/revoke credential theo policy.
- Ghi owner, consumer và expiry.
- Không dùng human admin token trong CI.
- Không để service identity tự cấp thêm quyền.
- Theo dõi hành vi ngoài baseline.
- Xóa identity khi workload ngừng hoạt động.

### 15.2. CI/CD privileged access

Tách pipeline build, test, sign, publish và deploy. Job chạy code từ pull request không tin cậy không được truy cập signing key hoặc production deployment token. Dùng protected environment, approval, workload identity và artifact provenance.

## 16. Credential, token và secret của admin

Credential quản trị có giá trị cao vì có thể mở rộng quyền. Cần quản lý vòng đời và tránh rò rỉ qua log, browser, CLI, shell history hoặc artifact.

Kiểm soát:

- Không hardcode admin password/API key.
- Dùng secret manager hoặc PAM vault.
- Token ngắn hạn và audience cụ thể.
- Tách credential theo user, service, environment.
- Không gửi secret qua query string.
- Không lưu token trong local storage nếu có lựa chọn phù hợp hơn.
- Redact Authorization header, cookie và command output.
- Rotate khi có nghi ngờ compromise.
- Revoke session và refresh token khi role bị thu hồi.
- Theo dõi key creation, access và deletion.
- Không cho phép token admin dùng như token ứng dụng thông thường.

### 16.1. Credential discovery

Kiểm tra source repository, build artifact, container image, CI variable, log, crash dump, backup và local configuration theo quy trình được phê duyệt. Khi phát hiện secret, coi nó là đã lộ cho tới khi xác minh được phạm vi; revoke/rotate theo incident process và tìm nơi credential đã được sử dụng.

## 17. Audit trail và detection

Administrative action phải có audit event đủ để trả lời: ai thực hiện, dùng identity nào, hành động gì, trên resource nào, từ đâu, khi nào, theo approval nào và kết quả ra sao.

### 17.1. Audit fields

- Event ID và timestamp đồng bộ.
- Actor principal và actor type.
- Target resource và tenant.
- Action và permission được đánh giá.
- Authentication strength và step-up result.
- Source entry point, device/session reference.
- Request/correlation ID.
- Approval/ticket/change reference.
- Before/after summary đã giảm nhạy cảm.
- Outcome, error code và reason.
- Service identity hoặc delegated actor nếu có.

Không ghi password, token, private key hoặc raw secret. Before/after record cần loại bỏ dữ liệu nhạy cảm không cần cho audit.

### 17.2. Audit độc lập

Admin không nên có quyền sửa hoặc xóa audit trail của chính hành động mình thực hiện. Gửi log tới hệ thống tách biệt, có access control, retention và integrity protection. Cảnh báo khi log pipeline ngừng hoạt động hoặc có khoảng trống.

### 17.3. Detection signals

| Tín hiệu | Điều cần xác minh |
|---|---|
| Admin action từ anonymous principal | Có thể thiếu authentication |
| User thường gọi admin API thành công | Authorization bypass |
| Admin API được gọi từ host/port mới | Alternate entry point |
| Trusted identity header từ client | Header spoofing |
| Direct backend access ngoài gateway | Gateway bypass |
| Role được nâng đột ngột | Privilege escalation hoặc workflow lỗi |
| Break-glass được kích hoạt | Emergency access cần review |
| Support impersonation ngoài ticket | Misuse hoặc approval gap |
| Service account gọi action lạ | Credential compromise |
| Audit event bị thiếu hoặc gián đoạn | Tampering hoặc logging failure |
| Admin session kéo dài bất thường | Session control weakness |
| Cloud IAM wildcard policy mới | Privilege expansion |

## 18. Kiểm thử administrative bypass trong phạm vi được duyệt

Kiểm thử phải dùng environment, test identities, target và action đã được phê duyệt. Ưu tiên kiểm tra policy bằng request vô hại và resource test; không thử thay đổi tài khoản, secret hoặc cấu hình production.

### 18.1. Principal matrix

Với mỗi admin route/action, kiểm tra:

- Anonymous caller.
- User thường đã đăng nhập.
- Tenant admin ở tenant khác.
- Support principal không có ticket/approval.
- Service identity không đúng audience.
- Token hết hạn hoặc bị revoke.
- Token hợp lệ nhưng thiếu scope.
- Admin principal không có step-up cho action yêu cầu.
- Break-glass identity ngoài điều kiện kích hoạt.

Xác minh mỗi trường hợp bị từ chối hoặc chỉ được phép trong scope đã định.

### 18.2. Alternate entry point

Trong test environment, so sánh:

- Request qua gateway.
- Request tới backend qua đường test được phép.
- Hostname chính và alias.
- API version mới và legacy.
- HTTP method khác nhau.
- Route rewrite và trailing slash.
- Management port và internal listener.
- Admin UI request và direct API call.

Không dò quét host hoặc port ngoài scope. Chỉ dùng danh sách entry point đã được cung cấp hoặc xác nhận.

### 18.3. Header trust tests

Gửi request test có header identity giả như X-User-Id hoặc X-Admin. Xác minh proxy xóa/ghi đè header và backend không coi giá trị client cung cấp là principal. Test cả đường direct backend nếu nằm trong scope.

### 18.4. Session và step-up tests

- Token hết hạn không thể thực hiện admin action.
- Role bị thu hồi làm session/token không còn quyền theo policy.
- Action nhạy cảm yêu cầu step-up đúng cách.
- Step-up hết hiệu lực sau thời gian cấu hình.
- Session logout/revoke chặn request tiếp theo.
- Device hoặc context không đạt policy bị từ chối.

### 18.5. Support và break-glass tests

Dùng test identity và ticket giả lập:

- Impersonation cần approval.
- Read-only mode không thể thay đổi dữ liệu.
- Scope và expiry được thực thi.
- Actor và target đều được ghi audit.
- Break-glass tạo alert và yêu cầu review.
- Credential được rotate/revoke sau bài diễn tập.

### 18.6. Audit tests

Xác minh success, denial, approval, role change, secret access và emergency access đều tạo audit event. Thử tình huống log sink unavailable trong môi trường test để kiểm tra hành vi fail-safe và khả năng phục hồi evidence.

### 18.7. Điều kiện dừng

Dừng kiểm thử nếu phát hiện truy cập được dữ liệu hoặc chức năng production ngoài scope, thay đổi quyền thật, tạo credential thật, deploy workload, xóa dữ liệu, hoặc làm gián đoạn control plane. Dừng khi test request tạo side effect ngoài dự kiến. Ghi route/action ID, principal test, source path, correlation ID và thời điểm; không lưu secret. Báo đầu mối theo Rules of Engagement.

## 19. Ứng phó khi phát hiện administrative bypass

Khi xác nhận một đường truy cập quản trị bỏ qua policy, cần ngăn sử dụng và giữ evidence để xác định phạm vi ảnh hưởng.

### 19.1. Containment

1. Xác định route, host, method, service và resource bị ảnh hưởng.
2. Chặn đường truy cập ngoài dự kiến ở gateway, firewall hoặc service policy.
3. Bổ sung authorization tại backend nếu thiếu.
4. Thu hồi token, session, key hoặc certificate có thể bị lạm dụng.
5. Tạm dừng support impersonation hoặc emergency path nếu cần.
6. Bảo toàn gateway, application, identity và cloud audit logs.
7. Không xóa log hoặc cache trước khi thu thập evidence.

### 19.2. Scope analysis

- Xác định thời gian bypass tồn tại.
- Tìm request anonymous hoặc principal không đủ quyền đã thành công.
- Xác định action và resource đã bị truy cập.
- Tìm role/permission được thay đổi.
- Kiểm tra service account, API key và session được tạo.
- Xác định tenant, user và dữ liệu bị ảnh hưởng.
- Tìm downstream service và cloud resource.
- Kiểm tra audit trail có khoảng trống không.

### 19.3. Recovery

- Sửa policy và loại bỏ alternate entry point.
- Rotate/revoke credential liên quan.
- Revalidate admin role và service identity.
- Rebuild hoặc redeploy cấu hình đã sửa theo change process.
- Re-test gateway và direct backend.
- Kiểm tra support, break-glass và JIT workflow.
- Theo dõi hành vi sau remediation.
- Cập nhật inventory, threat model và incident record.

### 19.4. Lessons learned

Xác định nguyên nhân gốc: thiếu inventory, middleware order, header trust, network exposure, permission quá rộng, session yếu, emergency process hay audit gap. Tạo action có owner và deadline; thêm test tự động để ngăn lỗi tái diễn.

## 20. Ví dụ: bảo vệ admin API

Một service có API cập nhật cấu hình hệ thống. Chỉ platform administrator được phép thay đổi, và thao tác production cần step-up cùng change approval.

~~~yaml
admin_route:
  id: platform-settings-update
  host: admin-api.example.test
  path: /v1/platform/settings
  methods:
    - PATCH
  exposure: private
  authentication:
    required: true
    accepted_identity: workforce_oidc
    mfa: required
  authorization:
    permission: platform.settings.update
    resource_scope: approved_environment
    default: deny
  step_up:
    required: true
    max_age_minutes: 5
  approval:
    required_for:
      - production
    separation_of_duties: true
  network:
    allowed_entry: managed_access_proxy
    backend_direct_access: denied
  session:
    idle_timeout_minutes: 15
    absolute_timeout_minutes: 60
  audit:
    required: true
    independent_sink: security_audit
  owner: platform-security
~~~

Các field là metadata tham chiếu. Cần ánh xạ sang identity provider, API gateway, backend policy, access proxy, approval system và audit platform thực tế. Một cấu hình YAML không tự bảo vệ route nếu application không thực thi các policy đó.

### 20.1. Request flow

1. Admin truy cập qua managed access proxy.
2. Identity provider xác thực principal và MFA.
3. Gateway xác minh token, audience, host và route.
4. Backend xác minh assertion/token và policy.
5. Policy engine kiểm tra permission và environment scope.
6. Step-up xác nhận còn hiệu lực.
7. Approval workflow kiểm tra change reference và separation of duties.
8. Handler validate business rule và thực hiện thay đổi.
9. Audit event được gửi tới sink độc lập.
10. Session và JIT permission hết hạn theo policy.

### 20.2. Failure behavior

Nếu identity, policy hoặc approval service không khả dụng, action production cần bị từ chối theo fail-safe policy đã định. Không tự động bỏ qua step-up hoặc approval để giữ tính sẵn sàng. Nếu cần emergency access, dùng break-glass workflow riêng có audit.

## 21. Sai lầm thường gặp

**Chỉ ẩn admin UI.** API vẫn có thể được gọi trực tiếp. Bảo vệ từng backend action.

**Tin rằng internal network là đủ.** Host nội bộ có thể bị compromise. Xác thực workload và kiểm tra quyền ở service.

**Tin header X-Admin do proxy hoặc client gửi.** Header có thể bị spoof nếu không xóa/ghi đè và giới hạn đường truy cập. Dùng signed identity assertion hoặc token đã xác minh.

**Chỉ bảo vệ gateway.** Alternate host hoặc direct backend có thể bỏ qua gateway. Hạn chế network path và enforce policy tại backend.

**Dùng một role admin cho mọi hành động.** Một quyền rộng tạo blast radius lớn. Tách permission theo action/resource/scope.

**Không kiểm tra legacy API.** Route cũ có thể không có middleware mới. Inventory và test mọi version/alias.

**Cấp quyền thường trực cho automation.** Credential lâu dài có thể bị lạm dụng. Dùng workload identity, scope hẹp và token ngắn hạn.

**Support impersonation không có audit.** Khó xác định ai đã truy cập dữ liệu. Ghi actor gốc, target, ticket, scope và thời gian.

**Break-glass là tài khoản dùng chung.** Không thể quy trách nhiệm và credential dễ tồn tại lâu. Dùng identity riêng, dual control, expiry và review.

**MFA chỉ ở lúc đăng nhập.** Session dài có thể thực hiện hành động nhạy cảm sau nhiều giờ. Dùng step-up theo hành động.

**Admin có thể xóa log của chính mình.** Evidence không độc lập. Tách quyền audit và gửi log tới sink bảo vệ.

**Cloud private endpoint được xem như authorization.** Network privacy không chứng minh principal có quyền. Enforce IAM và resource policy.

**Kubernetes deploy pipeline có cluster-admin.** Compromise build có thể chiếm toàn cluster. Dùng Role tối thiểu và tách release identity.

**Không kiểm tra thay đổi permission.** Quyền có thể tăng qua role binding hoặc policy update. Audit và cảnh báo privilege expansion.

## 22. Quy trình rà soát administrative bypass

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê mọi chức năng quản trị và mức ảnh hưởng của từng action.
2. Thu thập route, API, host, port, control plane, CLI, support và automation entry point.
3. Phân loại human, support, tenant, service, CI/CD và emergency principal.
4. Lập access matrix theo action, resource, tenant, environment và context.
5. Kiểm tra default-deny, backend authorization và separation of duties.
6. Rà soát gateway, reverse proxy, direct backend, alternate host/path/port và legacy API.
7. Kiểm tra trusted header, forwarded identity, host rewrite và network trust.
8. Đánh giá MFA, step-up, session lifetime, JIT/PAM và credential storage.
9. Review support impersonation, delegated administration và break-glass.
10. Kiểm tra cloud IAM, Kubernetes RBAC, service account và CI/CD privilege.
11. Xác minh audit trail độc lập, detection và alert cho admin action.
12. Kiểm thử anonymous, low-privilege, invalid token, alternate path và header spoofing trong scope.
13. Khắc phục bypass, revoke credential, xác định impact và cập nhật inventory.
14. Đưa test policy vào CI hoặc security regression suite.

Mỗi administrative action cần có owner, permission, resource scope, authentication strength, approval requirement, entry point và audit evidence. Khi inventory quản trị được đối chiếu giữa application, gateway, network, cloud control plane và runtime logs, tổ chức có thể tìm ra các đường truy cập thay thế trước khi chúng trở thành điểm leo thang đặc quyền.

## Kết luận

Administrative bypass xảy ra khi chức năng quản trị có thể được gọi qua một đường không thực thi đầy đủ identity, authorization hoặc các kiểm soát đặc quyền đã định. Nguyên nhân thường nằm ở alternate route, direct backend access, trusted header, network trust, legacy API, support impersonation, service account hoặc break-glass không được quản lý. Phòng vệ cần inventory đầy đủ, default-deny tại backend, permission theo action/resource, MFA và step-up, JIT/PAM, separation of duties, emergency access có thời hạn, cùng audit độc lập. Kiểm thử phải bao gồm cả entry point thay thế và principal không đủ quyền. Khi mọi đường quản trị được quản lý như một phần của attack surface, tổ chức có thể giảm nguy cơ vượt quyền và giới hạn tác động khi một lớp kiểm soát bị cấu hình sai.
