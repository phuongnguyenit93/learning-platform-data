# Phân biệt xác thực, phân quyền và kiểm tra chính sách hành động

Internal Developer Platform (IDP) cho phép developer tự tạo service, yêu cầu tài nguyên, cấu hình môi trường và triển khai phần mềm qua những lộ trình chuẩn. Những thao tác này có thể tạo database, cấp secret, thay đổi network route, deploy workload hoặc truy cập dữ liệu vận hành. Vì vậy, nền tảng phải xác định đúng ai hoặc workload nào đang gửi yêu cầu, họ được phép thực hiện hành động gì và hành động đó có đáp ứng các điều kiện an toàn tại thời điểm thực thi hay không.

Ba khái niệm cần phân biệt là **xác thực (authentication)**, **phân quyền (authorization)** và **đánh giá chính sách hành động (policy evaluation)**. Xác thực xác minh danh tính của chủ thể đang gọi hệ thống. Phân quyền xác định chủ thể đó có quyền thực hiện một hành động trên một tài nguyên cụ thể hay không. Đánh giá chính sách xem xét thêm ngữ cảnh và điều kiện như môi trường, mức độ nhạy cảm, trạng thái phê duyệt, thời gian, quota, rủi ro và trạng thái hệ thống để quyết định có cho phép hành động ngay lúc này hay không.

Một developer đăng nhập thành công vào portal chưa có nghĩa họ được phép tạo database production. Họ có thể đã được xác thực nhưng không thuộc team sở hữu service; hoặc có role yêu cầu database nhưng request vượt quota, chọn region bị cấm hay chưa có approval. IDP cần kiểm tra đủ ba lớp và thực thi quyết định tại đúng ranh giới, từ portal/API tới cloud IAM, Kubernetes, secret manager và database.

## 1. Ba câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Đầu vào chính | Kết quả |
|---|---|---|---|
| Authentication | Ai đang gọi? | Credential, token, certificate, session hoặc workload identity | Principal đã được xác minh hoặc từ chối |
| Authorization | Principal có quyền làm hành động này trên resource này không? | Principal, action, resource, permission/role và quan hệ sở hữu | Allow hoặc deny theo quyền |
| Policy evaluation | Hành động có đáp ứng mọi điều kiện hiện tại không? | Authorization context, environment, risk, approval, quota, time, resource state | Quyết định, lý do và obligations |

Ba lớp thường được thực hiện trong cùng một request flow nhưng có mục tiêu riêng. Một hệ thống có thể dùng cùng token làm đầu vào cho authorization và policy evaluation, nhưng không được coi token hợp lệ là bằng chứng cho mọi quyền.

### 1.1. Ví dụ đơn giản

Developer Alice đăng nhập qua identity provider bằng MFA. IDP xác minh token và nhận diện principal là user:alice. Đây là authentication.

Alice thuộc team Commerce và có role service-developer trên order-api. Role cho phép xem service, cập nhật cấu hình development và yêu cầu resource trong quota team. Khi Alice yêu cầu database cho order-api, authorization kiểm tra role, service ownership và action database:create.

Request đang nhắm tới production, nhưng Alice chỉ có quyền yêu cầu database ở development và staging. Hơn nữa, production cần approval và quota reservation. Policy evaluation từ chối request vì môi trường và approval chưa đáp ứng điều kiện, dù Alice đã đăng nhập thành công và có role developer.

### 1.2. Tách biệt giúp tìm đúng nguyên nhân

Nếu gộp ba lớp, lỗi thường hiển thị chung chung như “Access denied”. Khi tách biệt, IDP có thể trả lời:

- Authentication failed: token hết hạn hoặc issuer không tin cậy.
- Authorization denied: principal không có quyền deploy trên service.
- Policy denied: quyền có tồn tại nhưng release chưa được phê duyệt hoặc vượt quota.

Thông báo cần đủ rõ để người dùng biết cách xử lý nhưng không tiết lộ thông tin nhạy cảm về policy hoặc resource mà họ không được phép xem.

## 2. Các thành phần của mô hình danh tính

Để xác thực và phân quyền nhất quán, IDP cần mô hình hóa các đối tượng sau:

- **Identity:** danh tính của con người, nhóm, service hoặc workload.
- **Principal/subject:** thực thể được hệ thống xem là bên thực hiện request.
- **Credential:** bằng chứng dùng để xác minh identity, ví dụ password, passkey, certificate hoặc token.
- **Session:** trạng thái đăng nhập hoặc tương tác có thời hạn.
- **Role:** tập hợp quyền gắn với một trách nhiệm hoặc chức năng.
- **Permission:** quyền thực hiện một action trên một loại hoặc instance resource.
- **Resource:** đối tượng được bảo vệ như service, environment, database, secret, deployment hoặc cluster.
- **Policy:** quy tắc quyết định action có được phép trong một ngữ cảnh cụ thể không.
- **Context:** thông tin bổ sung tại thời điểm request như environment, device posture, source network, approval và resource state.

Principal có thể là người dùng hoặc workload. Một CI runner, deployment controller hay service account cũng cần identity riêng và quyền giới hạn. Không nên dùng danh tính của developer để đại diện cho mọi automation.

### 2.1. Human identity và workload identity

Human identity thường được quản lý qua identity provider của tổ chức, hỗ trợ SSO, MFA, lifecycle nhân sự và group membership.

Workload identity đại diện cho service hoặc automation. Nó có thể được cấp qua:

- Kubernetes service account token được federation với cloud IAM.
- OIDC token từ CI/CD runner.
- SPIFFE/SPIRE identity hoặc certificate workload.
- Managed identity của cloud platform.
- Client certificate hoặc cơ chế workload authentication được quản lý.

Workload identity nên có issuer, subject, audience, expiry và scope rõ. Không dùng một API key tĩnh dùng chung cho nhiều service nếu có thể cấp token ngắn hạn và định danh riêng.

### 2.2. Identity không phải username

Username, email hoặc tên hiển thị có thể thay đổi và không nhất thiết là định danh ổn định. Hệ thống nên dùng subject ID hoặc immutable principal ID do identity provider cấp. Email phù hợp cho giao diện, nhưng không nên là khóa duy nhất trong audit hoặc authorization database nếu email có thể đổi.

### 2.3. Group và membership

Group giúp quản lý quyền theo team hoặc chức năng. Tuy nhiên, membership cần có nguồn tin cậy, owner và quy trình cập nhật. Khi nhân viên chuyển team hoặc rời tổ chức, quyền cũ phải được thu hồi theo lifecycle thay vì chờ người dùng tự đăng xuất.

IDP cần xác định:

- Hệ thống nào là nguồn chuẩn của team/group.
- Membership được đồng bộ theo event hay định kỳ.
- Thời gian tối đa để quyền bị thu hồi có hiệu lực.
- Cách xử lý token/session chứa group claim cũ.
- Ai được phép tạo group và thay đổi membership.

## 3. Authentication: xác minh danh tính

Authentication kiểm tra bằng chứng cho thấy caller thực sự là principal mà họ khai báo. Trong IDP, người dùng thường đăng nhập qua SSO; service và CI runner dùng workload identity.

### 3.1. Các phương thức xác thực

| Phương thức | Cách hoạt động | Lưu ý |
|---|---|---|
| Password | Người dùng cung cấp bí mật đã đăng ký | Cần chống phishing, credential stuffing và reuse |
| MFA | Kết hợp nhiều yếu tố xác minh | Tăng bảo vệ, nhưng không phải mọi MFA đều chống phishing |
| Passkey/WebAuthn | Khóa mật mã gắn với origin | Hỗ trợ chống phishing tốt khi triển khai đúng |
| OIDC/OAuth access token | Caller gửi token do issuer cấp | Cần xác minh issuer, audience, signature, expiry và claims |
| Client certificate/mTLS | Xác minh certificate của client | Cần quản lý issuance, rotation và revocation |
| Workload federation | Token từ môi trường chạy được đổi lấy identity/credentials | Cần ràng buộc subject, audience và trust condition |

### 3.2. SSO và OIDC

OpenID Connect (OIDC) xây dựng trên OAuth 2.0 để cung cấp lớp identity. Trong luồng đăng nhập, ứng dụng chuyển người dùng tới identity provider; sau khi xác thực, ứng dụng nhận ID token và/hoặc access token theo flow.

ID token mô tả authentication event và identity claims cho client. Access token được dùng để truy cập API theo audience và scope. Không nên dùng ID token thay cho access token khi gọi API chỉ vì cả hai đều là JWT.

API cần xác minh token theo cấu hình issuer tin cậy:

- Signature theo key và thuật toán được phép.
- Issuer (iss) đúng.
- Audience (aud) dành cho API hiện tại.
- Expiration (exp) và thời điểm hợp lệ (nbf) nếu có.
- Token type và claims theo profile.
- Scope hoặc authorization context cần thiết.

Không chỉ decode JWT rồi tin các claims. Decode không chứng minh chữ ký hợp lệ.

### 3.3. MFA và mức độ bảo đảm

MFA làm tăng độ tin cậy của authentication, nhưng không tự cấp quyền. Một người dùng đã MFA vẫn chỉ có các quyền được cấp và vẫn phải qua policy evaluation.

Một số hành động nhạy cảm có thể yêu cầu step-up authentication, ví dụ:

- Thay đổi quyền owner hoặc admin.
- Truy cập secret production.
- Thực hiện break-glass.
- Phê duyệt release có rủi ro cao.
- Xóa resource production.

Step-up nên gắn với action và thời gian cụ thể. Không nên coi việc người dùng đã MFA khi đăng nhập nhiều giờ trước là đủ cho mọi hành động nhạy cảm.

### 3.4. Token, session và credential lifecycle

Token nên có thời hạn ngắn phù hợp mục đích, audience cụ thể và scope tối thiểu. Refresh token hoặc session cần được bảo vệ, thu hồi và quản lý theo chính sách. Credential phải được rotation; token bị lộ cần có khả năng revoke hoặc giảm thời gian tồn tại.

Không ghi token, password, cookie hoặc private key vào logs. Audit nên ghi principal ID, token issuer, client ID hoặc session reference khi cần, không ghi raw credential.

### 3.5. Authentication của workload

Một deployment controller cần chứng minh nó là workload được tin cậy trước khi gọi cloud API. Ví dụ, Kubernetes service account có thể được dùng để lấy OIDC token với audience cụ thể, sau đó cloud IAM ánh xạ token đó tới role giới hạn.

Không nên chỉ tin tên pod hoặc label do workload tự đặt. Trust cần dựa trên issuer và claims được platform kiểm soát, ví dụ namespace, service account, cluster identity và audience.

## 4. Authorization: xác định quyền của principal

Sau khi xác thực, hệ thống có principal. Authorization kiểm tra principal có quyền thực hiện action trên resource cụ thể hay không.

Một authorization request thường có dạng:

~~~json
{
  "principal": "user:alice",
  "action": "environment:create",
  "resource": {
    "type": "service",
    "id": "svc-order"
  }
}
~~~

Kết quả cần trả lời allow hoặc deny và có thể kèm reason code. Việc kiểm tra phải diễn ra ở server-side. Không tin role hoặc permission do frontend gửi lên.

### 4.1. Permission cần cụ thể

Quyền quá rộng như admin=true hoặc can_manage=true khó kiểm soát. Nên biểu diễn theo action và resource:

- service:read
- service:configure
- environment:create
- environment:delete
- deployment:promote
- secret:read
- secret:rotate
- access:grant
- policy:manage

Action cần phân biệt mức tác động. Quyền đọc service metadata không đồng nghĩa đọc secret; quyền tạo development environment không đồng nghĩa tạo production; quyền deploy không đồng nghĩa thay cluster policy.

### 4.2. Resource hierarchy

IDP có thể tổ chức resource theo phân cấp:

**Organization → Domain → Team → Service → Environment → Resource**

Quyền ở cấp cha có thể được kế thừa xuống cấp con theo policy. Ví dụ team owner quản lý service trong team, còn service owner có quyền quản lý environment của service đó.

Kế thừa cần được định nghĩa rõ: quyền nào inherited, quyền nào không, deny có ghi đè allow hay không và cách xử lý resource được chuyển owner.

### 4.3. Role-Based Access Control (RBAC)

RBAC gán permissions vào role; principal nhận role trực tiếp hoặc qua group. Ví dụ:

| Role | Quyền điển hình | Phạm vi |
|---|---|---|
| Service Viewer | Xem metadata, deployment status | Service được cấp |
| Service Developer | Cập nhật cấu hình dev, yêu cầu resource trong quota | Service/team |
| Service Owner | Quản lý owner, cấu hình và release theo policy | Service |
| Environment Operator | Xem trạng thái, restart hoặc rollback được phép | Environment cụ thể |
| Platform Operator | Quản lý capability và vận hành nền tảng | Platform scope |
| Security Administrator | Quản lý policy và access baseline | Security/platform scope |
| Auditor | Xem audit evidence | Read-only theo phạm vi |

RBAC dễ hiểu và dễ review, nhưng role có thể tăng nhanh nếu mỗi service và environment cần một biến thể riêng. Có thể kết hợp role với resource scope để tái sử dụng.

### 4.4. Attribute-Based Access Control (ABAC)

ABAC quyết định dựa trên thuộc tính của principal, resource, action và environment. Ví dụ:

- Principal thuộc team owner của service.
- Resource thuộc domain Commerce.
- Action là environment:create.
- Environment là staging.
- Data classification là internal.
- Request đến từ workload hoặc device đạt yêu cầu.

ABAC linh hoạt nhưng cần quản lý schema và nguồn thuộc tính. Nếu team ID hoặc resource owner có thể bị caller tự khai báo, policy có thể bị giả mạo. Attribute phải đến từ nguồn tin cậy hoặc được xác minh.

### 4.5. Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ giữa principal và resource. Ví dụ Alice là member của team Commerce; team Commerce sở hữu order-api; order-api có environment staging. Từ quan hệ đó, policy xác định Alice có thể xem deployment của staging hay không.

ReBAC hữu ích với catalog có nhiều resource và quan hệ ownership. Cần quản lý graph quan hệ, propagation, cache và thời gian cập nhật khi owner hoặc membership thay đổi.

### 4.6. Kết hợp RBAC, ABAC và ReBAC

Một mô hình thực tế thường kết hợp:

- RBAC xác định loại trách nhiệm.
- ReBAC xác định quan hệ với service/team/resource.
- ABAC giới hạn theo môi trường, data classification, thời gian hoặc risk.

Ví dụ, Alice có role service-developer, có quan hệ member với team sở hữu order-api và chỉ được thao tác trên development/staging. Production yêu cầu role khác và approval.

## 5. Policy evaluation: đánh giá điều kiện của hành động

Authorization có thể cho biết principal có quyền tổng quát, nhưng hành động cụ thể vẫn phải tuân thủ policy tại thời điểm thực thi. Policy evaluation kết hợp quyền với context và trạng thái hiện tại.

Các input thường gồm:

- Principal: ID, role, group, authentication strength.
- Action: loại hành động, operation type.
- Resource: ID, owner, environment, classification, state.
- Context: thời gian, source network, device posture, region.
- Request: kích thước tài nguyên, TTL, purpose, requested settings.
- Approval: change request, approver, approval status và expiry.
- Quota/capacity: mức sử dụng, reservation và giới hạn.
- Risk: vulnerability status, deployment risk hoặc policy exception.

Policy engine có thể trả:

- allow: cho phép thực hiện.
- deny: từ chối.
- require_approval: cần approval trước.
- step_up_auth: cần xác thực mạnh hơn.
- obligations: điều kiện phải thực hiện kèm theo, ví dụ giới hạn TTL, bắt buộc audit hoặc dùng profile an toàn.

### 5.1. Ví dụ policy cho tạo môi trường

Alice có role developer trên order-api. Policy có thể cho phép:

- Development: tạo environment tự động nếu quota còn.
- Staging: tạo environment nếu service owner đã đăng ký và quota/capacity đạt.
- Production: chỉ cho phép khi có role production operator, change approval hợp lệ, profile được phép và maintenance window phù hợp.

Nếu request vượt quota, policy có thể từ chối hoặc chuyển sang hàng đợi. Nếu request dùng profile có isolation thấp hơn mức tối thiểu, policy từ chối. Nếu cần approval, IDP tạo operation ở trạng thái chờ thay vì thực hiện một phần.

### 5.2. Policy không nên phụ thuộc vào client

Frontend có thể ẩn nút tạo production environment với developer không có quyền, nhưng API vẫn phải kiểm tra lại. Caller có thể gọi endpoint trực tiếp hoặc sửa payload. Mọi quyết định có ảnh hưởng bảo mật phải được thực hiện server-side tại enforcement point.

### 5.3. Policy decision và policy enforcement

Một mô hình thường dùng:

- **Policy Administration Point (PAP):** nơi quản lý và version hóa policy.
- **Policy Information Point (PIP):** cung cấp thuộc tính/context đáng tin cậy.
- **Policy Decision Point (PDP):** đánh giá policy và đưa ra quyết định.
- **Policy Enforcement Point (PEP):** chặn hoặc cho phép hành động theo quyết định.

PDP có thể là policy service trung tâm hoặc library được nhúng trong service. PEP có thể nằm ở API gateway, IDP backend, Kubernetes admission controller, cloud IAM hoặc database proxy.

~~~mermaid
flowchart TD
    A["Caller"] --> B["PEP: API/Controller"]
    B --> C["Authentication"]
    C --> D["Build principal, action, resource, context"]
    D --> E["PDP: Policy decision"]
    F["PIP: Identity, ownership, quota, approval, risk"] --> E
    G["PAP: Versioned policies"] --> E
    E --> H{"Decision"}
    H -- "Allow + obligations" --> I["PEP enforces obligations"]
    H -- "Deny" --> J["Reject and audit"]
    H -- "Approval/step-up" --> K["Pause and request required action"]
    I --> L["Execute operation"]
    L --> M["Record outcome"]
~~~

Tách PDP và PEP giúp dùng policy nhất quán ở nhiều điểm, nhưng hệ thống phải xử lý timeout, cache, version và fail mode rõ ràng.

## 6. Quyết định allow/deny và nguyên tắc bảo vệ

### 6.1. Deny by default

Nếu không có rule cho phép rõ ràng, mặc định từ chối. Cách này tránh việc resource hoặc action mới tự động mở quyền vì policy chưa được cập nhật.

### 6.2. Least privilege

Chỉ cấp quyền tối thiểu theo action, resource, environment và thời hạn cần thiết. Developer không cần cluster-admin để deploy service; CI runner không cần quyền đọc mọi secret; auditor không cần quyền sửa policy.

### 6.3. Separation of duties

Một số hành động cần tách người yêu cầu và người phê duyệt. Ví dụ developer tạo release request, service owner hoặc change approver duyệt production. Người yêu cầu không tự phê duyệt chính request của mình nếu policy yêu cầu độc lập.

### 6.4. Explicit deny và policy precedence

Nếu có nhiều policy, cần quy định precedence. Một mô hình phổ biến là explicit deny luôn thắng allow. Tuy nhiên, hệ thống phải xử lý rõ conflict và không dựa vào thứ tự ngẫu nhiên của rule.

### 6.5. Fail closed và availability

Nếu policy service không phản hồi, hành động nhạy cảm thường nên fail closed: không thực hiện khi chưa có quyết định. Với một số thao tác read-only hoặc low-risk, tổ chức có thể định nghĩa cached decision có thời hạn ngắn.

Không nên dùng một fail mode cho mọi action. Policy cần phân loại risk và quy định:

- Hành động nào bắt buộc có quyết định trực tuyến.
- Hành động nào được dùng cache.
- Cache tối đa bao lâu và invalidation ra sao.
- Khi nào được phép break-glass.
- Cách ghi audit khi policy engine unavailable.

## 7. Kiểm tra quyền ở từng lớp thực thi

Một request có thể đi qua nhiều lớp. Mỗi lớp có trách nhiệm khác nhau và không nên giả định lớp trước đã kiểm tra đủ.

| Lớp | Kiểm tra cần thiết |
|---|---|
| Portal/UI | Hiển thị chức năng theo quyền để cải thiện trải nghiệm |
| API gateway | Xác minh token, audience, rate limit và coarse-grained scope |
| IDP service API | Kiểm tra principal, action, resource ownership và policy |
| Workflow/controller | Kiểm tra operation state, approval, quota và idempotency |
| Cloud IAM | Giới hạn API provider mà workload identity được gọi |
| Kubernetes RBAC/admission | Giới hạn namespace, resource type và field được phép |
| Secret manager | Xác minh workload identity và secret scope |
| Database/service | Xác minh database principal, role và row/tenant boundary nếu cần |

### 7.1. Defense in depth

IDP backend có thể cho phép tạo deployment, nhưng Kubernetes admission vẫn chặn container privileged. Cloud IAM có thể giới hạn runner vào một project, còn database role chỉ cho phép thao tác trên schema của service.

Mỗi lớp cần policy phù hợp với dữ liệu mà nó biết. Không nên sao chép một bộ rule phức tạp vào mọi nơi nếu điều đó tạo inconsistency. Có thể dùng policy service trung tâm cho quyết định nghiệp vụ và enforcement native tại provider cho giới hạn kỹ thuật.

### 7.2. Object-level authorization

Một lỗi thường gặp là chỉ kiểm tra người dùng có role service-developer rồi cho phép họ truy cập mọi service. API cần kiểm tra quyền trên từng object. Nếu Alice gửi serviceId=svc-payments trong khi cô chỉ thuộc team Commerce, server phải từ chối.

Không tin resource owner hoặc tenant ID do caller gửi. Lấy ownership từ catalog hoặc authoritative database và kiểm tra quan hệ trước khi thực hiện.

### 7.3. Tenant isolation

Trong IDP multi-tenant, tenant scope cần được xác định từ principal và resource ownership đáng tin cậy. Không cho client tự chọn tenant tùy ý để truy vấn logs, secrets hoặc deployments. Mọi query, export và mutation cần áp dụng tenant boundary ở backend.

## 8. Authorization cho API và self-service workflow

Self-service API cần kiểm tra quyền trên từng action:

- service:create
- service:read
- service:update
- environment:create
- environment:delete
- resource:provision
- deployment:promote
- secret:bind
- access:grant
- policy:exception:request

Một API request cần xác định principal từ credential đã xác thực, lấy resource metadata từ nguồn tin cậy và dựng authorization context ở server.

### 8.1. Ví dụ API

~~~http
POST /platform/v1/services/svc-order/environments
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: env-order-dev-2026-004
~~~

~~~json
{
  "environment": "development",
  "profile": "team-dev-standard",
  "purpose": "feature-integration",
  "ttl": "72h",
  "resources": {
    "database": {
      "engine": "postgres",
      "sizeProfile": "small"
    }
  }
}
~~~

Server thực hiện:

1. Xác minh token và audience.
2. Xác định principal ID.
3. Đọc service owner và team từ catalog.
4. Kiểm tra Alice có role/relationship phù hợp.
5. Đánh giá profile, TTL, quota, region và policy.
6. Tạo operation hoặc trả lý do từ chối.
7. Ghi audit decision và operation ID.

Không chấp nhận trường ownerTeamId trong payload như bằng chứng quyền sở hữu. Nếu schema cần trường đó để chọn team, server vẫn phải kiểm tra membership.

### 8.2. Phân biệt authentication failure và authorization failure

HTTP status code nên nhất quán:

- 401 Unauthorized: thiếu hoặc credential không hợp lệ.
- 403 Forbidden: đã xác thực nhưng không được phép thực hiện action.
- 404 Not Found: có thể dùng khi không muốn tiết lộ sự tồn tại của resource, theo policy API.
- 202 Accepted: request được tiếp nhận và đang chờ approval/provisioning.
- 409 Conflict: trạng thái resource hoặc operation không cho phép action hiện tại.

Response không nên tiết lộ tên policy nội bộ, role của người khác hoặc dữ liệu resource ngoài phạm vi.

## 9. Delegation và quyền thay mặt người dùng

Một số workflow bắt đầu từ hành động của developer nhưng được thực hiện bởi automation. Ví dụ Alice yêu cầu tạo database; IDP worker gọi cloud provider. Cần phân biệt:

- **Requester:** người khởi tạo yêu cầu.
- **Executor:** workload thực hiện thao tác kỹ thuật.
- **Approver:** người phê duyệt nếu cần.
- **Resource owner:** team/service chịu trách nhiệm với tài nguyên.

Không nên ghi mọi thao tác của worker như thể chính Alice gọi cloud API. Audit cần giữ cả requester identity và executor identity, cùng operation ID liên kết.

### 9.1. Delegated token và service identity

Có thể dùng token exchange hoặc delegated credentials để workload thực hiện hành động trong phạm vi cho phép. Delegation phải giới hạn audience, scope, thời gian và resource. Không chuyển access token của developer cho worker nếu workload identity riêng có thể thực hiện nhiệm vụ.

Một mô hình an toàn:

1. Alice gửi request đã xác thực.
2. IDP ghi requester và kiểm tra quyền.
3. Policy engine cho phép operation.
4. Worker nhận workload identity ngắn hạn với scope resource cụ thể.
5. Worker gọi provider.
6. Audit liên kết requester, decision, executor và outcome.

### 9.2. Impersonation

Impersonation cho phép operator hoặc service thực hiện hành động dưới identity của người khác. Đây là năng lực nhạy cảm và cần hạn chế. Nếu được hỗ trợ, cần approval, thời hạn, reason, audit và hiển thị rõ actor thực tế.

Không nên dùng impersonation để che giấu automation hoặc làm audit trông như người dùng đã trực tiếp thực hiện thao tác.

## 10. Workload identity và quyền tối thiểu

IDP thường có nhiều automation: CI runner, provisioning worker, GitOps controller, telemetry collector và service broker. Mỗi workload nên có identity riêng theo nhiệm vụ.

| Workload | Quyền gợi ý |
|---|---|
| CI build runner | Đọc source, chạy checks, push artifact vào repository được cấp |
| Deployment controller | Đọc release/config và deploy vào environment được giao |
| Provisioning worker | Tạo resource qua provider role có scope theo service/environment |
| GitOps controller | Đọc config repo và reconcile target cluster scope |
| Telemetry collector | Gửi telemetry tới tenant/dataset được phép |
| Secret sync controller | Đọc secret được cấp và đồng bộ tới namespace được phép |

### 10.1. Ràng buộc identity với workload

Claims hoặc certificate cần ràng buộc với:

- Issuer tin cậy.
- Subject hoặc service account cụ thể.
- Audience của API/provider.
- Namespace, cluster hoặc repository/project.
- Thời hạn ngắn.
- Environment hoặc deployment context.

Không cấp role quản trị cloud chung cho mọi worker chỉ vì chúng chạy trong cùng cluster.

### 10.2. Credential rotation và revocation

Credentials cần rotation và có quy trình revoke. Khi service account bị xâm nhập, platform team phải có thể thu hồi identity hoặc giảm quyền mà không cần thay toàn bộ credentials của tổ chức.

Token ngắn hạn giúp giảm cửa sổ rủi ro, nhưng revocation có thể không tức thời với JWT tự xác minh. Với action nhạy cảm, cần kiểm tra session/credential status hoặc dùng token lifetime đủ ngắn cùng deny-list/centralized introspection nếu phù hợp.

## 11. Just-in-Time access và quyền tạm thời

Không phải mọi quyền production cần được cấp thường trực. Just-in-Time (JIT) access cho phép người dùng yêu cầu quyền nâng cao trong một khoảng thời gian, theo lý do và approval.

Một workflow:

1. Người dùng chọn resource và action cần thực hiện.
2. IDP kiểm tra baseline eligibility.
3. Người dùng cung cấp incident/change reference và thời hạn.
4. Approver xác nhận mục đích và phạm vi.
5. Hệ thống cấp grant ngắn hạn.
6. Người dùng thực hiện action trong thời gian được phép.
7. Grant tự hết hạn hoặc bị thu hồi sớm.
8. Audit lưu request, approval, usage và revocation.

JIT grant cần gắn với principal, resource, action và expiry. Không cấp role admin rộng nếu chỉ cần đọc một secret hoặc restart một workload.

### 11.1. Break-glass

Break-glass dành cho tình huống khẩn cấp khi quy trình thông thường không đáp ứng được. Nó cần:

- Eligibility và cơ chế xác minh mạnh.
- Lý do bắt buộc và incident reference.
- Scope tối thiểu có thể.
- Thời hạn ngắn và tự hết hạn.
- Alert ngay khi sử dụng.
- Audit độc lập và review sau sự kiện.
- Rotation/revocation nếu credential khẩn cấp được sử dụng.

Break-glass không nên trở thành đường đi thường xuyên để né approval hoặc policy.

## 12. Policy lifecycle và quản lý thay đổi

Policy là code hoặc dữ liệu có phiên bản. Cần có quy trình authoring, review, test, rollout và rollback.

Một lifecycle tham khảo:

1. Xác định mục đích và resource/action cần bảo vệ.
2. Viết policy và mô tả rule.
3. Tạo test cases cho allow, deny, boundary và missing attributes.
4. Chạy shadow/audit mode để đánh giá tác động.
5. Review bởi owner và security khi cần.
6. Publish policy version.
7. Rollout theo môi trường hoặc nhóm service.
8. Theo dõi decision metrics và false positives.
9. Rollback hoặc sửa policy khi có tác động ngoài dự kiến.

### 12.1. Policy as Code

Policy as Code giúp review và test rule như code thông thường. Ví dụ pseudo-policy:

~~~text
permit(
  principal in team("commerce"),
  action == "environment:create",
  resource.service == "svc-order"
)
when
  resource.environment in ["development", "staging"]
  and request.profile in allowedProfiles(resource.service)
  and quota.available(resource.ownerTeam)
  and principal.authenticationStrength >= "mfa";
~~~

Đây là pseudo-code minh họa logic, không phải cú pháp của một policy engine cụ thể. Policy thật cần định nghĩa semantics, type, missing attribute và conflict resolution rõ ràng.

### 12.2. Missing attributes

Nếu thiếu team owner, environment classification hoặc approval status, policy không nên mặc định cho phép. Cần quy định rõ cách xử lý unknown/null. Với hành động nhạy cảm, thiếu dữ liệu tin cậy thường dẫn tới deny hoặc require review.

### 12.3. Shadow mode

Trước khi enforce policy mới, có thể chạy shadow mode để ghi nhận quyết định giả định mà không chặn request. Cần so sánh kết quả với hành vi hiện tại, xác định false positives và thông báo owner. Shadow mode không được thực thi side effect.

## 13. Audit và giải thích quyết định

Một authorization decision có thể ảnh hưởng tới dữ liệu và hạ tầng. IDP cần ghi lại đủ thông tin để điều tra:

- Decision ID và request/operation ID.
- Principal ID và principal type.
- Authentication method/assurance level, không lưu credential.
- Action và resource ID.
- Policy ID/version.
- Attributes hoặc context đã dùng ở mức cần thiết.
- Decision: allow, deny, require approval, step-up.
- Reason code và obligations.
- Approver và approval reference nếu có.
- Thời điểm và enforcement point.
- Kết quả thực thi sau quyết định.

### 13.1. Không ghi dữ liệu nhạy cảm vào audit

Không ghi raw access token, password, secret value hoặc toàn bộ payload request. Chỉ ghi identifier và metadata cần thiết. Audit record cần được bảo vệ khỏi sửa/xóa trái phép, có retention và access policy riêng.

### 13.2. Explainability

Người dùng nên nhận lý do có thể hành động, ví dụ:

- “Bạn không thuộc team sở hữu service này.”
- “Role hiện tại không cho phép tạo resource trong production.”
- “Request cần approval của service owner.”
- “Quota team đã đạt giới hạn.”
- “Phiên xác thực cần step-up MFA.”

Thông tin chi tiết về rule nội bộ, resource khác hoặc security posture không nên hiển thị cho caller không đủ quyền. Có thể cung cấp reason code và đường dẫn yêu cầu access.

## 14. Cache, consistency và thu hồi quyền

Authorization thường dùng group membership, role assignment và resource relationship được cache để giảm độ trễ. Cache có thể khiến quyền đã thu hồi vẫn còn hiệu lực trong một khoảng thời gian.

Thiết kế cần xác định:

- TTL của identity/group cache.
- Khi nào invalidate khi nhân sự đổi team hoặc nghỉ việc.
- Cách xử lý token chứa group claim cũ.
- Cache policy decision có key theo principal, action, resource và context không.
- Quyền production có cần check trực tuyến không.
- Cách xử lý khi policy version thay đổi.

Không cache quyết định allow quá rộng. Nếu decision phụ thuộc quota, approval hoặc resource state, cache lâu có thể tạo quyền vượt điều kiện. Cache key cần bao gồm mọi thuộc tính có ảnh hưởng tới quyết định.

### 14.1. Revocation

Khi revoke role hoặc credential:

1. Cập nhật nguồn quyền có thẩm quyền.
2. Phát event invalidation.
3. Thu hồi session/token nếu cơ chế hỗ trợ.
4. Xóa cache liên quan.
5. Kiểm tra grant đang hoạt động.
6. Thu hồi workload credential hoặc JIT grant nếu cần.
7. Ghi audit và xác minh enforcement point đã nhận thay đổi.

Revocation cần có mục tiêu thời gian rõ. Đối với quyền nguy hiểm, không nên phụ thuộc vào chu kỳ đồng bộ group quá dài.

## 15. Kiểm thử authentication, authorization và policy

Kiểm thử cần bao phủ cả đường cho phép và đường từ chối.

### 15.1. Authentication tests

- Token hợp lệ từ issuer tin cậy.
- Token hết hạn.
- Sai audience hoặc issuer.
- Signature không hợp lệ.
- Thiếu claim bắt buộc.
- Token bị revoke hoặc session bị khóa.
- Workload token có subject/namespace không hợp lệ.

### 15.2. Authorization tests

- Principal đúng team và đúng service.
- Principal thuộc team khác.
- Role thiếu permission.
- Resource owner thay đổi.
- Tenant mismatch.
- Action read so với write/admin.
- Resource không tồn tại hoặc không được phép tiết lộ.

### 15.3. Policy tests

- Development so với production.
- Quota còn so với vượt quota.
- Approval hợp lệ, hết hạn hoặc thiếu.
- MFA/step-up đủ và không đủ.
- Request ngoài maintenance window.
- Data classification và region không tương thích.
- Thiếu attribute hoặc PIP unavailable.
- Policy engine timeout.
- Exception hết hạn.

### 15.4. Negative testing và bypass

Thử sửa payload, thay resource ID, gọi API trực tiếp, dùng token cho audience khác, replay request và truy cập qua endpoint phụ. Đảm bảo frontend hiding không phải lớp kiểm soát duy nhất.

## 16. Ví dụ end-to-end: yêu cầu tạo database production

Giả sử Alice thuộc team Commerce và muốn tạo database cho order-api trong production.

**Bước 1: Authentication.** Alice đăng nhập SSO và hoàn tất MFA. IDP xác minh token issuer, audience, signature và expiry, sau đó xác định principal ID.

**Bước 2: Authorization.** IDP đọc team membership và service ownership từ nguồn tin cậy. Alice có role service-developer trên order-api nhưng role này chỉ cho phép tạo resource development/staging. Production create không nằm trong permission hiện tại.

**Bước 3: Policy evaluation.** Nếu Alice gửi request production, policy trả require_approval hoặc deny tùy role và quy trình. Policy kiểm tra data classification, region, profile, quota, capacity, change window và approval.

**Bước 4: Approval.** Nếu quy trình cho phép yêu cầu production, service owner và approver độc lập xác nhận request. Approval có scope database cụ thể và expiry.

**Bước 5: Workload execution.** IDP tạo operation và cấp workload identity ngắn hạn cho provisioning worker. Worker chỉ có quyền tạo database trong project và region đã được phê duyệt.

**Bước 6: Enforcement.** Cloud IAM giới hạn API provider; network policy giới hạn kết nối; secret manager cấp credential cho workload được phép.

**Bước 7: Audit.** Hệ thống ghi requester Alice, approver, policy version, executor identity, resource ID, operation ID và kết quả. Không ghi token hoặc secret value.

**Bước 8: Verification.** IDP xác minh database tồn tại, encryption/backup policy được áp dụng và service binding được cấp đúng namespace.

~~~mermaid
sequenceDiagram
    participant Alice as Developer Alice
    participant IdP as Identity Provider
    participant API as IDP API/PEP
    participant PDP as Policy Decision Point
    participant Approver as Service Owner
    participant Worker as Provisioning Worker
    participant Cloud as Cloud Provider
    Alice->>IdP: SSO + MFA
    IdP-->>Alice: Access token
    Alice->>API: Create production database
    API->>API: Verify token and principal
    API->>PDP: Principal, action, resource, context
    PDP-->>API: Require approval
    API->>Approver: Approval request
    Approver-->>API: Approve scoped request
    API->>PDP: Re-evaluate with approval
    PDP-->>API: Allow + obligations
    API->>Worker: Start operation with workload identity
    Worker->>Cloud: Provision approved database
    Cloud-->>Worker: Resource ID
    Worker-->>API: Result and verification
    API-->>Alice: Operation status and database binding
~~~

Ví dụ cho thấy authentication xác minh Alice; authorization kiểm tra role và ownership; policy evaluation quyết định request có đáp ứng production controls không; workload identity và provider IAM giới hạn thao tác thực tế.

## 17. Những sai lầm thường gặp

- **Coi đăng nhập thành công là có quyền:** authentication không thay thế authorization.
- **Dùng role ở frontend làm kiểm soát:** API có thể bị gọi trực tiếp.
- **Chỉ kiểm tra role mà không kiểm tra resource ownership:** dễ dẫn tới truy cập chéo service/tenant.
- **Dùng email làm principal ID ổn định:** email có thể đổi hoặc được tái sử dụng.
- **Dùng một service account chung:** khó truy vết và thu hồi quyền riêng.
- **Cấp cluster-admin cho deployment pipeline:** tăng blast radius khi credential bị lộ.
- **Tin claims chưa xác minh:** decode JWT không đồng nghĩa verify signature.
- **Không kiểm tra audience:** token hợp lệ cho API khác có thể bị dùng sai chỗ.
- **Không tính approval/quota vào policy:** request hợp lệ về role vẫn có thể gây rủi ro.
- **Cache allow decision quá lâu:** quyền đã thu hồi hoặc điều kiện đã đổi vẫn được chấp nhận.
- **Thiếu xử lý unknown attribute:** dữ liệu context không có vẫn vô tình được allow.
- **Không audit decision và executor:** khó điều tra ai yêu cầu, ai thực thi và vì sao.
- **Dùng impersonation để che actor:** làm mất tính chính xác của audit.
- **Break-glass không tự hết hạn:** quyền khẩn cấp trở thành quyền thường trực.
- **Policy thay đổi không có test/shadow mode:** có thể chặn nhầm hoặc mở quyền ngoài dự kiến.

## 18. Checklist thiết kế

Trước khi đưa một action self-service vào vận hành, hãy xác nhận:

- [ ] Principal được xác định từ identity provider tin cậy.
- [ ] Authentication kiểm tra issuer, audience, signature, expiry và token type.
- [ ] Human identity và workload identity được tách biệt.
- [ ] Action và resource có định danh cụ thể.
- [ ] Authorization kiểm tra permission và resource ownership ở server-side.
- [ ] RBAC/ABAC/ReBAC có schema, owner và nguồn attribute tin cậy.
- [ ] Policy evaluation kiểm tra environment, quota, approval, risk và resource state.
- [ ] Unknown/missing attribute có hành vi được định nghĩa.
- [ ] PDP/PEP và enforcement point được xác định.
- [ ] Deny-by-default, least privilege và separation of duties được áp dụng.
- [ ] API, Kubernetes, cloud IAM và secret manager đều có enforcement phù hợp.
- [ ] Delegation ghi cả requester và executor.
- [ ] Workload credentials ngắn hạn, có scope và rotation/revocation.
- [ ] JIT và break-glass có approval, expiry và audit.
- [ ] Policy có version, tests, rollout và rollback.
- [ ] Cache và revocation có mục tiêu consistency rõ.
- [ ] Audit decision không chứa raw credentials hoặc secret.
- [ ] Negative tests bao gồm direct API call, IDOR, tenant mismatch và replay.
- [ ] Error response không làm lộ thông tin ngoài phạm vi.
- [ ] Có metrics về authentication failure, authorization deny và policy decision.

## 19. Lộ trình triển khai trong IDP

Có thể triển khai năng lực identity và access theo các giai đoạn:

1. **Chuẩn hóa principal model:** phân biệt human, group, service và workload identity; dùng immutable IDs.
2. **Tích hợp identity provider:** SSO, OIDC, MFA và lifecycle membership.
3. **Xác định permission catalog:** chuẩn hóa action/resource cho service, environment, deployment, secret và platform capability.
4. **Triển khai RBAC:** bắt đầu với role và scope rõ ràng theo team/service/environment.
5. **Bổ sung ABAC/ReBAC:** thêm context và ownership relationship khi có nhu cầu thực tế.
6. **Xây policy decision flow:** xác định PAP/PIP/PDP/PEP, decision schema và reason code.
7. **Thực thi tại API và hạ tầng:** backend authorization, Kubernetes RBAC/admission, cloud IAM và secret manager.
8. **Tách workload identity:** cấp danh tính riêng cho CI, GitOps, provisioning và telemetry.
9. **Bổ sung JIT/break-glass:** quyền tạm thời có scope, approval, expiry và audit.
10. **Thiết lập governance:** policy as code, test, shadow mode, versioning và change review.
11. **Đo lường và rà soát:** theo dõi deny reasons, stale grants, token failures, policy latency và access review coverage.

Nên bắt đầu với một vài action có ranh giới rõ như xem service, tạo development environment và deploy staging. Sau khi xác minh ownership và policy enforcement, mở rộng sang production, secret access và các thao tác quản trị có blast radius lớn.

## 20. Kết luận

Authentication, authorization và policy evaluation là ba lớp quyết định khác nhau nhưng phối hợp trong mọi thao tác của IDP. Authentication xác minh principal; authorization kiểm tra principal có quyền thực hiện action trên resource; policy evaluation xem xét điều kiện hiện tại như môi trường, approval, quota, risk và trạng thái resource.

Một IDP an toàn cần dùng identity đáng tin cậy cho cả con người và workload, permission cụ thể theo action/resource, policy có version và enforcement ở server-side cùng các lớp hạ tầng. Khi áp dụng least privilege, deny by default, delegation có audit, JIT access và quy trình thu hồi quyền rõ ràng, nền tảng có thể duy trì self-service thuận tiện mà vẫn bảo vệ tài nguyên và dữ liệu theo đúng trách nhiệm.
