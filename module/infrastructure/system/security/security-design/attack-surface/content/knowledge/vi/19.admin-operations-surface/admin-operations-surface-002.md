# Operations API

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Operations API và phân biệt API vận hành/quản trị với API nghiệp vụ dành cho người dùng.
- Kiểm kê endpoint, principal, tài nguyên và hành động đặc quyền trong control plane.
- Thiết kế authentication và authorization cho người vận hành, service account và automation.
- Áp dụng RBAC/ABAC, object-level authorization, separation of duties và least privilege.
- Bảo vệ các thao tác có tác động lớn như restart, deploy, rotate credential, thay policy, export và delete.
- Thiết kế approval workflow, break-glass access, job execution và idempotency an toàn.
- Giảm rủi ro từ network exposure, secret handling, API abuse, lỗi cấu hình và automation token.
- Xây dựng audit trail, monitoring, alert và incident response cho hoạt động quản trị.
- Kiểm thử Operations API trong phạm vi được phê duyệt và xác minh các kiểm soát trước khi phát hành.

## 1. Operations API là gì?

**Operations API** là giao diện lập trình cho phép người vận hành, hệ thống tự động hóa hoặc dịch vụ quản trị quan sát và thay đổi trạng thái của ứng dụng, hạ tầng và nền tảng. API có thể cung cấp chức năng deploy, restart, scale, drain, rotate credential, cập nhật cấu hình, quản lý user/role, chạy job, export dữ liệu, backup/restore hoặc xử lý sự cố.

Operations API thường có quyền rộng hơn API nghiệp vụ thông thường. Một endpoint quản trị có thể thay đổi trạng thái của nhiều service hoặc tài nguyên, tạo credential, mở network access hay xóa dữ liệu. Nếu bị truy cập trái phép, tác động có thể vượt ra ngoài một tài khoản người dùng và ảnh hưởng toàn bộ môi trường.

Operations API là một phần của **admin và operations attack surface**. Phạm vi cần quản lý bao gồm endpoint, gateway, identity, policy, automation token, workflow phê duyệt, job runner, audit log, dashboard và các đường truy cập trực tiếp tới control plane.

### 1.1. Operations API khác business API

| Khía cạnh | Business API | Operations API |
|---|---|---|
| Người gọi | User, customer, partner, app | Operator, SRE, admin, automation |
| Mục đích | Thực hiện nghiệp vụ | Quản lý, vận hành và thay đổi hệ thống |
| Quyền | Thường giới hạn theo user/object/tenant | Có thể tác động nhiều resource hoặc environment |
| Tác động | Dữ liệu/nghiệp vụ cụ thể | Availability, configuration, identity, infrastructure |
| Kiểm soát bổ sung | User authorization, rate limit | MFA, privileged access, approval, audit, break-glass |

Một endpoint không trở thành Operations API chỉ vì URL có chữ `/admin`. Cần phân loại theo hành động, caller, phạm vi quyền và tác động thực tế.

### 1.2. Ví dụ chức năng vận hành

- Đọc trạng thái service, deployment, queue và health.
- Tạo, dừng hoặc rollback deployment.
- Thay đổi replica count, feature flag hoặc runtime configuration.
- Restart hoặc drain workload.
- Cấp, thu hồi hoặc rotation credential.
- Quản lý role, permission và service account.
- Chạy backup, restore, migration hoặc maintenance job.
- Export log, report hoặc dữ liệu hỗ trợ điều tra.
- Quản lý firewall, route, gateway hoặc allowlist.
- Tạo incident action hoặc kích hoạt quy trình recovery.

Mỗi chức năng cần có owner, authorization policy, phạm vi tác động và bằng chứng audit.

## 2. Operations API attack surface và trust boundary

Luồng quản trị thường có nhiều thành phần:

~~~text
Operator / Automation
        |
        v
Identity provider / workload identity
        |
        v
Admin gateway / private access
        |
        v
Operations API
        |
        +------> Authorization / approval
        |
        v
Job runner / controller
        |
        +------> Cloud / cluster control plane
        |
        +------> Database / storage / queue
        |
        v
Audit / logs / monitoring
~~~

### 2.1. Các ranh giới cần xác định

- Human operator và identity provider.
- Automation runner và token/credential provider.
- Internet/VPN/zero-trust access tới admin gateway.
- Gateway tới Operations API.
- Operations API tới authorization/approval service.
- API tới job runner, controller hoặc message queue.
- Runner tới cloud, cluster, database và storage control plane.
- Audit pipeline và nơi lưu log.
- Production, staging, development và tenant boundary.

### 2.2. Threat modeling

Với từng endpoint, trả lời:

- Ai có thể gọi endpoint?
- Endpoint đọc trạng thái hay thay đổi tài nguyên?
- Principal được phép thao tác trên resource nào?
- Có thể truyền target ID, tenant, region hoặc environment từ client không?
- Hành động có thể ảnh hưởng bao nhiêu service hoặc người dùng?
- Có cần approval thứ hai hoặc change window không?
- Có thể gọi lại request để lặp side effect không?
- Có đường truy cập trực tiếp bỏ qua gateway không?
- Log có ghi actor, target, action và kết quả không?
- Khi dependency hoặc policy service lỗi, API fail-open hay fail-closed?

### 2.3. Tài sản cần bảo vệ

- Control plane và Operations API.
- Admin identity, service account và automation token.
- Signing key, deployment credential và cloud role.
- Runtime configuration, secret và policy.
- Deployment artifact, container image và migration script.
- Backup, snapshot, export và dữ liệu điều tra.
- Audit trail, approval record và incident evidence.
- Availability và tính toàn vẹn của production workload.

## 3. Inventory endpoint và phân loại hành động

Không thể bảo vệ Operations API nếu endpoint chỉ được ghi nhận rời rạc trong code hoặc tài liệu vận hành.

### 3.1. Nhóm endpoint

| Nhóm | Ví dụ | Tác động cần đánh giá |
|---|---|---|
| Read-only status | Health, metrics, deployment status | Lộ topology hoặc thông tin nội bộ |
| Configuration | Update config, feature flag | Thay đổi hành vi ứng dụng |
| Deployment | Deploy, rollback, restart, scale | Availability và integrity |
| Identity | Create user, role, service account | Quyền truy cập hệ thống |
| Secret/certificate | Rotate, revoke, issue | Credential và trust |
| Data operations | Export, backup, restore, purge | Confidentiality và data integrity |
| Network | Firewall, route, ingress, allowlist | Public exposure và lateral access |
| Job execution | Run task, migration, maintenance | Thực thi tác vụ có quyền cao |
| Incident response | Isolate, disable, recover | Tác động rộng trong tình huống khẩn cấp |

### 3.2. Endpoint inventory tối thiểu

Ghi cho mỗi endpoint:

- HTTP method, path, protocol và API version.
- Owner kỹ thuật và owner nghiệp vụ.
- Môi trường và resource scope.
- Human/service principal được phép gọi.
- Authentication và authorization mechanism.
- Hành động và mức tác động.
- Input ảnh hưởng target, command hoặc config.
- Approval, change ticket và break-glass requirement.
- Idempotency/retry behavior.
- Rate limit, timeout và concurrency.
- Audit event và retention.
- Network exposure và đường bypass.

### 3.3. Phân loại theo mức tác động

Có thể phân loại:

- **Read:** đọc trạng thái hoặc metadata.
- **Low-impact write:** thay đổi cấu hình có thể đảo ngược, phạm vi nhỏ.
- **Privileged change:** deploy, thay quyền, network policy hoặc credential.
- **Destructive/irreversible:** purge, delete, restore ghi đè hoặc thay trust root.
- **Emergency action:** thao tác khẩn cấp có phạm vi hẹp và kiểm soát riêng.

Phân loại này giúp chọn yêu cầu xác thực, approval, logging và xác minh phù hợp.

## 4. Authentication cho human operator

Operations API cần xác minh danh tính người vận hành trước khi thực hiện thao tác.

### 4.1. Central identity provider

Ưu tiên tích hợp identity provider tập trung qua giao thức và cơ chế được tổ chức phê duyệt, như OIDC hoặc SAML cho human access. Tránh tự xây dựng hệ thống password riêng cho từng admin endpoint nếu không cần.

### 4.2. MFA và phishing-resistant authentication

Với quyền quản trị, yêu cầu MFA phù hợp với mức rủi ro. Với thao tác production hoặc quyền đặc biệt, ưu tiên phương thức phishing-resistant như passkey/security key theo khả năng tổ chức.

MFA không thay thế authorization. Một operator đã xác thực mạnh vẫn chỉ được phép thực hiện các hành động nằm trong role và scope của họ.

### 4.3. Session security

- Access token có lifetime phù hợp.
- Refresh token được bảo vệ và rotation theo policy.
- Session có idle timeout và absolute timeout.
- Thu hồi session khi tài khoản bị khóa hoặc nghi compromise.
- Kiểm tra audience, issuer, signature và thời hạn token.
- Không chấp nhận token từ môi trường hoặc tenant khác.
- Bảo vệ cookie bằng Secure, HttpOnly và SameSite khi dùng browser session.

### 4.4. Step-up authentication

Một số hành động có thể yêu cầu xác thực lại hoặc step-up MFA, ví dụ xóa backup, thay CA, cấp quyền admin hoặc mở network rule rộng. Step-up cần gắn với hành động và session context, có thời hạn ngắn và được ghi audit.

## 5. Service identity và automation authentication

Automation thường chạy không có người tương tác. Credential của nó cần được quản lý như danh tính đặc quyền.

### 5.1. Identity riêng theo nhiệm vụ

- Mỗi pipeline/job/service có identity riêng.
- Không dùng token admin cá nhân trong CI/CD.
- Tách build, deploy, read-status và secret-rotation identity.
- Ràng buộc identity với repository, branch, environment hoặc workload.
- Dùng audience và scope cụ thể.
- Thu hồi identity khi job hoặc service ngừng hoạt động.

### 5.2. Short-lived credential và federation

Ưu tiên workload identity hoặc federation để lấy credential ngắn hạn thay vì lưu static access key. Trust policy cần giới hạn subject, issuer, audience, environment và nguồn workload.

### 5.3. Token scope

Một token chỉ nên có quyền cần cho API và resource cụ thể. Tránh token có quyền wildcard, admin hoặc nhiều audience không cần thiết. Nếu API hỗ trợ delegated scope, kiểm tra cả scope lẫn resource-level authorization.

### 5.4. Secret storage

Không đặt token trong source, image, command line, shell history hoặc log. Dùng secret manager và bảo vệ runner. Masking log không bảo đảm mọi biến đổi hoặc encoding của secret đều được che.

## 6. Authorization: RBAC, ABAC và resource scope

Authentication trả lời “ai đang gọi”; authorization trả lời “người đó được làm gì trên tài nguyên nào”.

### 6.1. RBAC

Role-Based Access Control gán quyền theo vai trò như viewer, operator, deployer, security admin hoặc platform admin. Role cần được định nghĩa theo hành động thực tế, không chỉ tên chức danh.

### 6.2. ABAC

Attribute-Based Access Control có thể dùng thuộc tính như:

- Environment: production, staging, development.
- Resource owner/team.
- Service hoặc resource type.
- Data classification.
- Change window hoặc ticket state.
- Device/session trust.
- Region/account/project.
- Mức rủi ro của action.

ABAC giúp giới hạn role theo ngữ cảnh nhưng policy cần rõ, có test và tránh condition quá rộng.

### 6.3. Resource-level authorization

Không chỉ kiểm tra role chung. Kiểm tra principal có quyền trên resource cụ thể, tenant, cluster, namespace, region hoặc service. Không tin resource ID do client gửi nếu không kiểm tra quyền tương ứng.

### 6.4. Deny by default

Endpoint mới hoặc resource mới không nên tự động được phép chỉ vì caller có role tổng quát. Mặc định từ chối và cấp quyền theo action/resource cần thiết.

### 6.5. Policy consistency

Dùng một lớp policy hoặc thư viện authorization có thể kiểm thử và áp dụng nhất quán. Tránh mỗi controller tự diễn giải role khác nhau. Có regression test cho quyền allow/deny và theo dõi policy drift.

## 7. Privileged workflow và separation of duties

Các thao tác ảnh hưởng lớn nên được thực hiện qua workflow có kiểm soát.

### 7.1. Tách người yêu cầu và người phê duyệt

Với hành động rủi ro cao, người tạo request không nên tự phê duyệt chính request đó. Approval cần gắn với:

- Actor yêu cầu.
- Action và resource cụ thể.
- Môi trường và phạm vi.
- Lý do và change/incident ticket.
- Thời hạn phê duyệt.
- Approver và thời điểm.
- Kết quả thực thi.

### 7.2. Approval không phải token vĩnh viễn

Approval chỉ nên có hiệu lực cho action, target, parameter và khoảng thời gian đã duyệt. Nếu target hoặc tham số thay đổi, cần đánh giá/phê duyệt lại.

### 7.3. Change window

Production change có thể cần maintenance window, freeze period hoặc change advisory process. API cần xác minh policy hiện hành phía server, không chỉ tin cờ `approved=true` do client gửi.

### 7.4. Dual control

Một số hành động như xóa backup, thay root trust, thu hồi identity diện rộng hoặc export dữ liệu nhạy cảm có thể yêu cầu hai người hoặc hai principal độc lập. Thiết kế sao cho một tài khoản bị compromise không đủ tự thực hiện toàn bộ chuỗi.

## 8. Break-glass access

Break-glass là quyền truy cập khẩn cấp khi quy trình bình thường không đáp ứng được sự cố. Đây là cơ chế đặc biệt, không phải đường tắt thường xuyên.

### 8.1. Nguyên tắc

- Chỉ dùng cho tình huống khẩn cấp đã định nghĩa.
- Có identity riêng và quyền tối thiểu cần thiết.
- Yêu cầu strong authentication.
- Thời hạn ngắn và tự hết hạn.
- Ghi lý do, incident ID và người chịu trách nhiệm.
- Gửi alert ngay khi được kích hoạt.
- Review sau sự kiện và thu hồi credential.
- Không dùng chung account break-glass giữa nhiều người.

### 8.2. Không bỏ audit khi khẩn cấp

Nếu hệ thống audit chính bị lỗi, cần có kênh ghi nhận thay thế được bảo vệ và đồng bộ lại sau đó. Không cho phép break-glass xóa log hoặc tự tắt cảnh báo mà không có kiểm soát độc lập.

### 8.3. Kiểm thử định kỳ

Diễn tập quy trình break-glass trong môi trường kiểm soát để xác minh người có quyền, cách truy cập, thời gian cấp quyền, alert và thu hồi. Một credential khẩn cấp không được kiểm thử có thể không hoạt động khi cần hoặc tồn tại quá rộng.

## 9. Kiểm soát input và hành động nguy hiểm

Operations API thường nhận target, parameter, configuration hoặc job specification. Input có thể ảnh hưởng tài nguyên đặc quyền.

### 9.1. Schema validation

- Validate kiểu, range, format và enum.
- Giới hạn độ dài và kích thước payload.
- Reject field không được hỗ trợ nếu contract yêu cầu strict schema.
- Không bind request trực tiếp vào internal model có nhiều field đặc quyền.
- Dùng DTO/command riêng cho từng action.

### 9.2. Allowlist target và operation

Nếu API cho chọn service, cluster, namespace hoặc action, dùng resource registry/allowlist phía server và kiểm tra quyền theo từng target. Không ghép shell command hoặc query trực tiếp từ input.

### 9.3. Command execution

Nếu Operations API khởi chạy command hoặc job, dùng executable và argument cố định theo template được phê duyệt. Không nối chuỗi input vào shell. Chạy trong sandbox/runner có identity riêng, filesystem và network giới hạn.

### 9.4. Destructive action

Các action delete, purge, reset, restore-overwrite và revoke cần xác minh target, scope, impact và approval. Dùng confirmation token hoặc step-up flow gắn với nội dung cụ thể; không dựa vào một nút xác nhận ở UI như biện pháp authorization.

### 9.5. Safe defaults

Nếu parameter thiếu hoặc không hợp lệ, không tự chọn phạm vi rộng nhất. Dùng default an toàn hoặc từ chối request.

## 10. Asynchronous job và idempotency

Operations API thường tạo job bất đồng bộ vì deploy, backup, migration hoặc export có thể mất nhiều thời gian.

### 10.1. Job lifecycle

Một job nên có:

- Job ID do server tạo.
- Actor và principal đã xác minh.
- Action, target và parameter đã canonicalize.
- Approval/change reference.
- Trạng thái queued/running/succeeded/failed/cancelled.
- Thời điểm tạo, bắt đầu và kết thúc.
- Output reference và audit correlation.
- Chính sách timeout, retry và cancellation.

### 10.2. Idempotency

Client có thể retry khi timeout hoặc mất response. Với action tạo resource hoặc thay đổi trạng thái, dùng idempotency key và lưu kết quả theo principal/action/scope. Không để retry vô tình tạo nhiều deployment, user, backup hoặc destructive job.

### 10.3. State transition

Server cần kiểm tra trạng thái hiện tại trước khi chấp nhận action. Ví dụ, không chạy rollback đồng thời với migration hoặc không xóa resource đã được chuyển owner. Không tin status do client gửi.

### 10.4. Job ownership

Chỉ actor hoặc role được phép mới có thể xem output, cancel hoặc retry job. Job output có thể chứa secret, hostname, query hoặc dữ liệu nội bộ; áp dụng authorization và redaction tương tự API chính.

### 10.5. Retry và cancellation

Định nghĩa retryable error, retry budget và timeout. Với job có side effect, cancellation không đồng nghĩa rollback. API cần trả trạng thái chính xác và cung cấp reconciliation khi kết quả không chắc chắn.

## 11. Network exposure và admin gateway

Operations API nên có phạm vi mạng rõ ràng. Nhiều API quản trị chỉ cần truy cập từ private network, VPN, zero-trust access hoặc automation runner được kiểm soát.

### 11.1. Private-by-default

- Không expose admin API trực tiếp ra Internet nếu không có nhu cầu.
- Dùng private endpoint hoặc admin gateway.
- Hạn chế source network và workload identity.
- Tách admin listener khỏi public application listener.
- Không dựa vào IP allowlist làm authentication duy nhất.
- Bảo vệ DNS, TLS certificate và gateway configuration.

### 11.2. Gateway và proxy

Gateway cần xác minh identity, token, rate và route. Không tin header như `X-User`, `X-Role` hoặc `X-Forwarded-For` nếu chúng có thể được gửi trực tiếp từ client. Proxy phải xóa hoặc ghi đè header identity không tin cậy và chỉ nhận forwarded metadata từ proxy đã xác thực.

### 11.3. Direct access và bypass

Kiểm tra service port, debug endpoint, alternate hostname, internal load balancer và node port. Không để đường trực tiếp tới Operations API bỏ qua gateway, MFA hoặc audit.

### 11.4. Network segmentation

Tách control plane, management subnet, application network và data plane theo kiến trúc. Hạn chế egress từ job runner và admin service tới các đích không cần thiết.

## 12. Secret và dữ liệu nhạy cảm

Operations API có thể đọc, tạo hoặc rotation secret. Đây là chức năng đặc quyền và cần kiểm soát riêng.

### 12.1. Không trả secret value khi không cần

API quản lý secret nên ưu tiên trả metadata như ID, version, owner, expiry và trạng thái. Nếu chức năng cần hiển thị secret một lần, cần policy riêng, step-up authentication, no-store cache và audit; tránh lưu trong browser history hoặc log.

### 12.2. Secret input

- Gửi qua TLS.
- Không đặt secret trong URL/query string.
- Không echo lại trong response hoặc validation error.
- Redact request body ở gateway, APM và log.
- Giới hạn quyền đọc sau khi tạo.
- Dùng secret manager và encryption key được quản lý.
- Có rotation/revocation và owner.

### 12.3. Credential rotation

Rotation endpoint cần kiểm tra quyền trên credential và consumer, hỗ trợ staged rollout khi phù hợp và xác minh credential cũ đã bị revoke. Không trả private key hoặc token mới qua audit log.

### 12.4. Export và backup

Export dữ liệu hoặc backup có thể chứa PII, secret và cấu hình nhạy cảm. Cần scope, approval, encryption, destination allowlist, retention và audit. Không cho API export tùy ý tới URL do caller cung cấp.

## 13. Audit trail và non-repudiation

Audit là thành phần thiết yếu của Operations API vì thao tác quản trị có thể thay đổi trạng thái hệ thống.

### 13.1. Trường cần ghi

- Actor/principal và authentication context.
- Role/scope được dùng.
- Action, endpoint và API version.
- Resource ID, environment và tenant.
- Request/correlation/job ID.
- Approval/change/incident reference.
- Parameter đã redacted hoặc canonicalized.
- Thời điểm request, approval và execution.
- Kết quả, error category và trạng thái cuối.
- Source network/device context theo policy.

### 13.2. Bảo vệ audit log

- Tách quyền ghi log khỏi quyền sửa/xóa log.
- Gửi log tới hệ thống tập trung hoặc storage bất biến khi phù hợp.
- Bảo vệ integrity, retention và access control.
- Đồng bộ thời gian để điều tra.
- Không ghi raw token, password, private key hoặc payload nhạy cảm.
- Alert khi audit pipeline bị gián đoạn.

### 13.3. Correlation

Gắn API request với approval, job runner, cloud audit event và resource change. Điều này giúp truy vết từ người yêu cầu tới hành động thực tế. Correlation ID không phải secret và không được dùng làm quyền truy cập.

### 13.4. Audit cho read-only action

Read-only cũng có thể tiết lộ topology, secret metadata hoặc dữ liệu nhạy cảm. Ghi nhận truy cập vào endpoint nhạy cảm, export và query admin theo policy.

## 14. Rate limiting, abuse và availability

Operations API có thể bị lạm dụng để tạo job, restart loop, export lớn hoặc thay đổi cấu hình liên tục.

### 14.1. Rate và concurrency

Giới hạn theo principal, role, action, resource và tenant. Với job nặng, giới hạn concurrency và queue capacity. Không chỉ giới hạn theo IP vì nhiều operator có thể dùng chung gateway hoặc attacker có thể phân tán nguồn.

### 14.2. Action-specific quota

Ví dụ:

- Số lần deploy trong một cửa sổ.
- Số job export đồng thời.
- Số lần rotation credential.
- Số resource có thể thay đổi trong một batch.
- Số lần restart hoặc scale trong một khoảng thời gian.

Quota cần cho phép emergency operation theo workflow riêng mà vẫn giữ audit.

### 14.3. Idempotency và retry budget

Kết hợp idempotency key, exponential backoff, jitter và retry budget. Không retry action không idempotent một cách tự động khi trạng thái thực thi chưa rõ.

### 14.4. Abuse detection

Theo dõi hành vi khác baseline như nhiều lần đọc secret metadata, tạo role, export dữ liệu, thay firewall hoặc chạy job từ identity chưa từng dùng. Tạo alert theo hành động và impact, không chỉ theo số request.

## 15. Error handling và API contract

Operations API không nên tiết lộ chi tiết nội bộ qua error response.

### 15.1. Error response

- Dùng error code ổn định và thông điệp phù hợp.
- Không trả stack trace, raw command, token hoặc connection string.
- Không tiết lộ resource tồn tại nếu caller không được biết.
- Cung cấp correlation ID để support tra cứu.
- Phân biệt validation, authentication, authorization, conflict, rate limit và internal error.

### 15.2. Fail closed

Nếu authorization, approval hoặc policy engine không khả dụng, các action đặc quyền nên từ chối hoặc chuyển sang trạng thái chờ an toàn. Không tự động cho phép vì service policy timeout.

### 15.3. Versioning và compatibility

Version API quản trị cần có deprecation policy và compatibility test. Thay đổi semantics của action có thể ảnh hưởng automation đang chạy. Không giữ endpoint legacy có quyền rộng chỉ vì client cũ chưa migrate; dùng migration plan có thời hạn.

### 15.4. Schema và mass assignment

Không bind JSON request trực tiếp vào object nội bộ có field như `isAdmin`, `owner`, `approved`, `environment` hoặc `permissions` nếu client không được quyền sửa. Dùng command model rõ và xác định field được phép.

## 16. Configuration change và policy integrity

Operations API thường có thể thay đổi cấu hình runtime hoặc security policy. Những thay đổi này cần được quản lý như code có ảnh hưởng production.

### 16.1. Change validation

- Validate schema và giá trị.
- Kiểm tra policy conflict và dependency.
- Xác định blast radius.
- So sánh diff trước/sau.
- Yêu cầu approval theo impact.
- Có canary hoặc staged rollout nếu phù hợp.
- Kiểm tra health sau thay đổi.
- Có rollback hoặc forward fix.

### 16.2. Configuration provenance

Ghi nguồn thay đổi: Git commit, pipeline, operator hoặc automation. So sánh desired state với runtime state để phát hiện drift. Không để API sửa trực tiếp cấu hình production mà không cập nhật nguồn quản lý chính thức.

### 16.3. Guardrail

Dùng policy để chặn cấu hình nguy hiểm như mở admin port ra Internet, tắt audit, cấp wildcard role hoặc xóa backup protection. Ngoại lệ cần approval, scope và expiry.

### 16.4. Preview và dry run

Với thay đổi rủi ro cao, cung cấp preview/diff và dry run có giới hạn. Dry run cần dùng cùng validation và policy path như execution, nhưng không được coi là bằng chứng tuyệt đối nếu trạng thái tài nguyên thay đổi trước khi thực thi.

## 17. Logging, monitoring và incident response

### 17.1. Sự kiện cần theo dõi

- Login, MFA challenge, token issue/revoke và session elevation.
- Role, permission, service account và policy changes.
- Deployment, rollback, restart, scale và config update.
- Secret/certificate create, read, rotate và revoke.
- Export, backup, restore, purge và delete.
- Break-glass activation và expiry.
- Approval request, approve, reject và execution.
- Job create, cancel, retry và state transition.
- Gateway, firewall, route và network allowlist changes.
- Audit pipeline failure và policy engine outage.

### 17.2. Dấu hiệu cần cảnh báo

- Admin action ngoài change window.
- Principal thực hiện action chưa từng dùng.
- Một token gọi nhiều endpoint đặc quyền.
- Role hoặc permission được mở rộng đột ngột.
- Export/download tăng bất thường.
- Break-glass được kích hoạt ngoài incident đã ghi nhận.
- Nhiều restart/deploy/rollback liên tiếp.
- Audit logging bị tắt hoặc có khoảng trống.
- API được gọi từ network/device ngoài baseline.
- Automation token vẫn dùng sau khi job hoặc repository bị thu hồi.

### 17.3. Ứng phó sự cố

1. Xác định actor, token/session, endpoint, action và resource bị tác động.
2. Thu hồi session/token hoặc disable identity nghi bị compromise.
3. Tạm dừng automation/job có thể tiếp tục gây thay đổi.
4. Bảo toàn audit log, approval record, job output đã redacted và cloud event.
5. Đánh giá cấu hình, role, secret và resource đã bị thay đổi.
6. Khôi phục policy/configuration từ nguồn đáng tin.
7. Rotate credential và xác minh consumer.
8. Kiểm tra persistence, account mới, key mới hoặc route mới.
9. Xác minh audit pipeline và alert hoạt động.
10. Review scope, cập nhật guardrail và thực hiện kiểm thử lại.

## 18. Kiểm thử Operations API có phạm vi

Kiểm thử cần xác định API, environment, role, resource, action và cửa sổ thời gian. Dùng resource thử nghiệm và principal không có quyền production; không thực hiện delete, purge hoặc thay đổi diện rộng ngoài kế hoạch được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Request thiếu/sai token hoặc token sai audience | Bị từ chối |
| MFA/step-up | Action đặc quyền không có step-up hợp lệ | Bị từ chối hoặc yêu cầu xác thực lại |
| RBAC | Role không có action permission | Bị từ chối |
| Resource scope | Role hợp lệ nhưng target ngoài scope | Bị từ chối |
| Tenant/environment | Thay tenant hoặc environment trong request | Không vượt boundary |
| Mass assignment | Gửi field đặc quyền ngoài schema | Bị loại hoặc từ chối |
| Approval | Caller tự phê duyệt action cần separation | Bị chặn |
| Approval binding | Thay target/parameter sau approval | Approval không còn hợp lệ |
| Break-glass | Kích hoạt, expiry và revoke | Có alert, audit và tự hết hạn |
| Automation | Token của job khác gọi endpoint | Bị từ chối |
| Command/job | Input ảnh hưởng command hoặc target | Chỉ template/allowlist được chấp nhận |
| Idempotency | Retry cùng request | Không lặp side effect |
| Rate/concurrency | Tạo job/action vượt quota | Bị throttling |
| Network | Truy cập trực tiếp bỏ qua gateway | Bị chặn |
| Secret | Token/password xuất hiện trong URL/log/error | Không bị lộ |
| Audit | Thực hiện privileged action | Actor, scope, approval và kết quả được ghi |
| Error | API lỗi nội bộ | Không lộ stack trace hoặc secret |
| Fail closed | Policy/approval service không khả dụng | Action đặc quyền bị từ chối an toàn |
| Configuration | Thay đổi policy nguy hiểm | Guardrail chặn hoặc yêu cầu exception |
| Incident | Revoke compromised automation token | Token cũ không còn hoạt động |

### 18.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm endpoint hoặc action đặc quyền.
- Thay identity provider, MFA hoặc token validation.
- Thay RBAC/ABAC, role mapping hoặc resource scope.
- Thêm automation, CI/CD runner hoặc service account.
- Thay approval, break-glass hoặc change workflow.
- Thay gateway, DNS, network access hoặc admin listener.
- Thêm job runner, command template hoặc export function.
- Thay audit, retention, alert hoặc policy engine.
- Thay API version, schema hoặc retry/idempotency behavior.

Mỗi phát hiện cần gắn endpoint, principal, action, resource, environment, policy, evidence và kết quả xác minh lại.

## 19. Ví dụ: Operations API cho deployment production

Một nền tảng cung cấp API để deploy service lên Kubernetes production. SRE có thể yêu cầu deployment, xem trạng thái và rollback. CI/CD automation cũng được phép deploy từ release pipeline đã phê duyệt.

### 19.1. Thiết kế có rủi ro

- Một admin token dùng chung cho người và pipeline.
- Endpoint nhận cluster, namespace và image URL tùy ý.
- API chỉ kiểm tra role `operator`, không kiểm tra service scope.
- Người tạo request có thể tự approve.
- Retry request có thể tạo nhiều deployment.
- Job runner có quyền cluster-admin.
- Debug endpoint public và audit chỉ ghi status.
- Image không được xác minh provenance.

### 19.2. Thiết kế an toàn hơn

- Human SRE dùng SSO và phishing-resistant MFA.
- CI/CD dùng workload identity riêng gắn với protected release pipeline.
- Role chỉ deploy service/namespace được giao.
- Image phải thuộc registry và digest đã phê duyệt.
- Production change gắn với approval và change window.
- API tạo job ID và idempotency key.
- Runner dùng service account có quyền đúng namespace và action.
- Gateway private, không có direct bypass.
- Audit ghi actor, artifact digest, target, approval, job ID và kết quả.
- Rollback dùng release đã biết, có health check và policy.

### 19.3. Luồng tham khảo

~~~text
Release pipeline / SRE
          |
          v
Strong authentication
          |
          v
Authorize service + environment
          |
          v
Validate image digest + change
          |
          v
Approval (if required)
          |
          v
Create idempotent deployment job
          |
          v
Scoped deployment runner
          |
          v
Kubernetes namespace/service
          |
          v
Health check + audit + alert
~~~

### 19.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Human identity | SSO, MFA, step-up |
| Automation | Workload identity và short-lived token |
| Authorization | Role + resource/environment scope |
| Change | Approval, change window và separation |
| Artifact | Registry allowlist, digest và provenance |
| Execution | Runner riêng, namespace-scoped permission |
| Network | Private gateway và không có bypass |
| Operations | Idempotency, health check, audit và rollback |

## 20. Sai lầm thường gặp

- **Coi API quản trị là nội bộ nên không cần authentication:** mạng nội bộ không chứng minh caller đáng tin.
- **Dùng một admin token chung:** khó quy trách nhiệm và thu hồi theo consumer.
- **Chỉ kiểm tra role:** bỏ qua resource, tenant, environment và action scope.
- **Tin target ID từ client:** caller có thể chọn resource ngoài quyền.
- **Cho caller tự approve:** phá separation of duties.
- **Approval không gắn parameter:** target có thể bị đổi sau khi duyệt.
- **Dùng token dài hạn trong CI:** tăng thời gian và phạm vi lạm dụng.
- **Cho runner cluster-admin:** một pipeline bị compromise có thể chiếm toàn cluster.
- **Nối input vào shell command:** tạo nguy cơ command injection.
- **Không có idempotency:** retry có thể lặp deployment hoặc destructive action.
- **Expose debug/admin endpoint:** tiết lộ cấu hình và tạo đường bypass.
- **Log raw request:** có thể lưu token, secret và dữ liệu nhạy cảm.
- **Coi dry run là approval:** preview không thay thế authorization và review.
- **Không giám sát break-glass:** quyền khẩn cấp có thể tồn tại lâu dài.
- **Fail-open khi policy service lỗi:** action đặc quyền có thể được thực hiện mà không có kiểm soát.
- **Không kiểm tra automation đã ngừng:** token cũ có thể tiếp tục hoạt động.

## 21. Checklist rà soát Operations API

- [ ] Tất cả Operations API, admin endpoint, job runner và gateway được inventory.
- [ ] Endpoint được phân loại theo read, write, privileged và destructive action.
- [ ] Mỗi endpoint có owner, resource scope và data classification.
- [ ] Human operator dùng identity provider tập trung và MFA phù hợp.
- [ ] Token được xác minh issuer, audience, signature, expiry và scope.
- [ ] Automation dùng identity riêng và credential ngắn hạn/federation.
- [ ] RBAC/ABAC áp dụng least privilege và deny-by-default.
- [ ] Authorization kiểm tra action, resource, tenant và environment.
- [ ] Target ID và parameter được xác minh phía server.
- [ ] Privileged action có step-up, approval hoặc dual control khi cần.
- [ ] Approval gắn với actor, action, target, parameter và thời hạn.
- [ ] Break-glass có identity riêng, expiry, alert, audit và post-review.
- [ ] Input schema strict; không mass assignment hoặc shell interpolation.
- [ ] Job runner có sandbox, identity và network scope phù hợp.
- [ ] Async job có ownership, state transition, idempotency và retry budget.
- [ ] Admin API private-by-default và không có direct bypass.
- [ ] Secret không xuất hiện trong URL, log, image, error hoặc shell history.
- [ ] Export/backup có scope, approval, encryption và retention.
- [ ] Audit ghi actor, action, resource, approval, job và kết quả.
- [ ] Audit log có integrity, retention và quyền tách biệt.
- [ ] Rate limit, concurrency và action-specific quota được cấu hình.
- [ ] Error response không lộ stack trace, secret hoặc topology nhạy cảm.
- [ ] Policy engine/approval outage xử lý fail-closed cho action đặc quyền.
- [ ] Có alert cho privileged change, break-glass, token abuse và audit gap.
- [ ] Có quy trình revoke identity, stop job, restore config và điều tra.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Operations API có thể thay đổi cấu hình, danh tính, dữ liệu và hạ tầng với quyền cao, vì vậy cần được quản lý như control plane đặc quyền. Bảo vệ API đòi hỏi authentication mạnh cho người và automation, authorization theo action/resource/environment, least privilege, approval cho thay đổi rủi ro cao và break-glass có thời hạn. Job runner, secret, network path và audit trail cũng phải nằm trong cùng threat model. Khi mỗi thao tác có actor, target, scope, approval và kết quả có thể truy vết, tổ chức có thể vận hành hệ thống an toàn hơn và giới hạn tác động khi tài khoản hoặc pipeline bị xâm nhập.

