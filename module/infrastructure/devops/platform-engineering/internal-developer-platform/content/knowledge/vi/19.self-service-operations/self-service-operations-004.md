# Kiểm soát truy cập tương tác vào tiến trình hoặc môi trường sản xuất

Khi một ứng dụng chạy trong production, kỹ sư đôi khi cần truy cập trực tiếp vào tiến trình hoặc môi trường để điều tra sự cố, kiểm tra trạng thái, thu thập bằng chứng hoặc thực hiện một thao tác khẩn cấp. Những đường truy cập này có thể là shell trong container, lệnh exec vào pod, SSH/RDP vào máy ảo, console của cloud provider, database client, port-forward, debugger hoặc công cụ gửi tín hiệu tới process. Chúng hữu ích khi cần chẩn đoán nhanh, nhưng cũng có thể vượt qua pipeline triển khai, thay đổi trạng thái đang chạy và mở rộng quyền đọc dữ liệu.

Kiểm soát truy cập tương tác production là tập hợp chính sách, quy trình và cơ chế kỹ thuật quyết định ai được truy cập, truy cập vào đâu, vì mục đích gì, trong thời gian bao lâu, bằng công cụ nào và những hành động nào được phép. Mục tiêu là giúp người có trách nhiệm xử lý công việc hợp lệ trong phạm vi được cấp, đồng thời giữ được khả năng truy vết, giới hạn tác động và thu hồi quyền ngay khi phiên kết thúc.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, self-service không có nghĩa mọi developer đều có quyền mở shell production bất cứ lúc nào. IDP cần cung cấp một lối truy cập có kiểm soát: người dùng chọn service và environment, khai báo lý do cùng thời lượng, nhận approval theo policy, xác thực lại, kết nối qua broker hoặc access gateway và được giám sát trong phiên. Quyền được cấp tạm thời, gắn với identity cá nhân, resource cụ thể và một mục đích đã ghi nhận.

## 1. Vì sao truy cập tương tác production cần được kiểm soát?

Truy cập tương tác cho phép con người thao tác trực tiếp với runtime hoặc tài nguyên đang phục vụ người dùng. Khả năng này có thể giải quyết tình huống mà dashboard, log hoặc deployment pipeline chưa cung cấp đủ thông tin. Ví dụ, kỹ sư có thể cần kiểm tra file descriptor, thread, network connection, process state hoặc một cấu hình runtime để xác định nguyên nhân lỗi.

Tuy nhiên, cùng một phiên truy cập cũng có thể:
- Đọc dữ liệu production hoặc thông tin bí mật.
- Thay đổi file, process, database hoặc cấu hình đang chạy.
- Tạo tài khoản, credential hoặc đường truy cập mới.
- Dừng workload, xóa dữ liệu hoặc làm gián đoạn traffic.
- Bỏ qua review, policy và audit của pipeline chuẩn.
- Tạo khác biệt giữa trạng thái thực tế và trạng thái khai báo.
- Làm mất bằng chứng nếu thao tác không được ghi nhận.
- Tạo một lối truy cập tồn tại lâu hơn nhu cầu ban đầu.

Rủi ro không chỉ đến từ hành động cố ý. Một lệnh chẩn đoán có thể tạo tải lớn; một thao tác sửa nóng có thể bị ghi đè ở lần deploy sau; một port-forward có thể vô tình mở đường truy cập từ máy cá nhân; một shell chạy với quyền root có thể tác động ra ngoài phạm vi service dự kiến.

Kiểm soát truy cập cần cân bằng hai yêu cầu: xử lý công việc vận hành đúng lúc và giữ ranh giới an toàn cho production. Nếu quy trình quá chậm, kỹ sư có thể tìm đường vòng; nếu quá rộng, quyền truy cập dễ trở thành thường trực và khó kiểm soát.

## 2. Phân biệt các loại truy cập

Không phải mọi thao tác production đều cần một shell tương tác. Trước khi cấp quyền, IDP cần hiểu người dùng thực sự cần làm gì.

| Loại truy cập | Ví dụ | Mức kiểm soát thường cần |
|---|---|---|
| Read-only observability | Xem log, metric, trace, event | Quyền theo service/environment và data classification |
| Runtime inspection | Xem process, thread, socket hoặc file metadata | Phiên tạm, resource scope và audit |
| Interactive shell/exec | Mở shell trong container hoặc VM | JIT access, approval theo risk, session logging |
| Remote administration | SSH/RDP hoặc cloud console | PAM/bastion, MFA, credential ngắn hạn |
| Database access | Query hoặc console quản trị database | Database role riêng, query scope, approval và audit |
| Network debugging | Port-forward, packet capture hoặc kết nối endpoint | Egress/inbound scope, thời hạn và kiểm soát dữ liệu |
| Process control | Gửi signal, restart process hoặc thay runtime flag | Quyền thao tác cụ thể, change/incident context |
| Production mutation | Sửa config, file, dữ liệu hoặc resource | Change workflow, approval và verification |
| Break-glass | Truy cập khẩn cấp khi cơ chế thường không đáp ứng | Quyền khẩn cấp giới hạn, cảnh báo và review sau sự kiện |

Read-only cũng không đồng nghĩa không có rủi ro. Log có thể chứa token, email hoặc dữ liệu cá nhân; trace có thể lộ header; database read có thể truy xuất lượng lớn dữ liệu. Quyền đọc cần theo data classification và purpose.

### 2.1. Access path và target

Một yêu cầu nên chỉ rõ cả đường truy cập lẫn mục tiêu:

- Target: service, environment, cluster, namespace, pod, VM, process hoặc database.
- Access path: portal, session broker, bastion, cloud console, Kubernetes API hoặc database proxy.
- Session type: read-only, shell, admin, database, debug hoặc break-glass.
- Permission set: các thao tác cụ thể được phép.
- Duration: thời điểm bắt đầu và kết thúc.
- Purpose: incident, diagnosis, maintenance hoặc approved change.
- Evidence: ticket, incident ID, change ID hoặc request reference.

Không nên cấp quyền chung như “production access” nếu có thể xác định chính xác service, namespace, database role hoặc nhóm lệnh cần thiết.

## 3. Các nguyên tắc kiểm soát

Một mô hình access production nên dựa trên các nguyên tắc sau:

1. **Identity cá nhân:** mọi phiên tương tác gắn với danh tính của người thực hiện, không dùng tài khoản chia sẻ.
2. **Least privilege:** chỉ cấp quyền cần thiết cho target và hành động đã khai báo.
3. **Just-in-time:** quyền được cấp khi có nhu cầu, hết hạn tự động và không trở thành membership thường trực.
4. **Purpose-bound:** quyền gắn với incident, change hoặc công việc cụ thể.
5. **Explicit approval:** các thao tác nhạy cảm cần người có thẩm quyền phê duyệt.
6. **Strong authentication:** MFA và step-up authentication cho phiên có rủi ro cao.
7. **Controlled path:** truy cập qua gateway hoặc broker được quản lý, không mở đường trực tiếp tùy tiện.
8. **Session accountability:** ghi nhận ai, khi nào, vào đâu, bằng quyền gì và đã thực hiện loại thao tác nào.
9. **Time-bound access:** giới hạn thời lượng, idle timeout và thời điểm thu hồi.
10. **Separation of duties:** requester, approver và executor được tách theo policy.
11. **Reversible operation:** ưu tiên thao tác có thể kiểm tra, giới hạn blast radius và có phương án phục hồi.
12. **Post-session review:** quyền, thay đổi và bằng chứng được rà soát sau phiên, nhất là production mutation và break-glass.

Các nguyên tắc này cần được thực thi bằng policy và hệ thống kỹ thuật. Một checkbox xác nhận “tôi sẽ cẩn thận” không thay thế identity, access broker, audit hay kiểm tra quyền thực tế.

## 4. Mô hình identity và xác thực

### 4.1. Danh tính con người

Người truy cập production cần dùng identity cá nhân từ hệ thống identity provider của tổ chức. Identity phải liên kết với nhân viên/nhà thầu, team, trạng thái employment và cơ chế thu hồi khi người dùng rời tổ chức hoặc đổi vai trò.

Không dùng một tài khoản admin chung cho cả nhóm. Shared account làm mất khả năng xác định ai thực hiện lệnh và gây khó khăn khi cần thu hồi quyền riêng một người.

### 4.2. MFA và step-up authentication

MFA giúp giảm rủi ro khi mật khẩu bị lộ. Với thao tác có impact cao, có thể yêu cầu step-up authentication ngay trước khi mở phiên hoặc thực hiện action nhạy cảm.

MFA nên dựa trên phương thức được tổ chức phê duyệt, ưu tiên phishing-resistant authentication khi khả thi. Không coi việc đăng nhập portal trước đó là đủ cho mọi phiên production kéo dài.

### 4.3. Device posture

Tổ chức có thể yêu cầu thiết bị đáp ứng posture trước khi mở phiên:
- Thiết bị được quản lý hoặc đăng ký.
- OS và security patch còn trong support window.
- Endpoint protection hoạt động.
- Disk encryption được bật.
- Screen lock và credential protection được áp dụng.
- Không có dấu hiệu compromise đang được xử lý.

Device posture là một tín hiệu policy, không phải bằng chứng tuyệt đối rằng thiết bị an toàn. Với truy cập nhạy cảm, cần kết hợp identity, MFA, target scope và session controls.

### 4.4. Workload identity và người dùng

Identity của người truy cập khác identity của process hoặc workload. Người dùng được xác thực để mở phiên; broker có thể dùng một workload identity riêng để tạo kết nối đến target. Cần giữ mapping giữa người dùng, request, broker identity và target operation.

Không nhúng credential production vào laptop của developer. Broker nên lấy credential ngắn hạn từ secret manager hoặc identity federation và chỉ dùng trong phạm vi session.

## 5. JIT access và Privileged Access Management

Just-in-time (JIT) access cấp quyền trong một khoảng thời gian giới hạn khi có nhu cầu. Privileged Access Management (PAM) quản lý quyền đặc quyền, credential, session và bằng chứng sử dụng.

Một mô hình JIT/PAM có thể gồm:
- Request portal để khai báo mục đích và target.
- Policy engine để đánh giá risk và approval.
- Identity provider để xác thực người dùng.
- Entitlement service để cấp role tạm thời.
- Session broker/bastion để thiết lập kết nối.
- Credential vault để lấy secret hoặc certificate ngắn hạn.
- Session recorder để ghi metadata và nội dung được phép ghi.
- Audit store để lưu bằng chứng chống sửa đổi.
- Revocation controller để thu hồi quyền khi hết hạn.

### 5.1. Cấp quyền theo session

Thay vì thêm user vào nhóm admin production lâu dài, hệ thống tạo entitlement tạm có:
- Subject: identity người dùng.
- Target: service/resource cụ thể.
- Role hoặc action set: quyền được cấp.
- Purpose và request ID.
- Valid-from và expires-at.
- Approval record.
- Policy version.
- Session ID.
- Điều kiện device/MFA.

Khi phiên kết thúc hoặc hết hạn, entitlement phải bị thu hồi và broker đóng kết nối. Nếu token hoặc certificate đã phát hành còn hiệu lực, cần đảm bảo lifetime của credential không vượt thời hạn cho phép hoặc có cơ chế revoke tương ứng.

### 5.2. JIT không chỉ là thời hạn

Một role admin được cấp trong 15 phút vẫn quá rộng nếu người dùng chỉ cần xem trạng thái một process. JIT cần kết hợp thời lượng với scope, permission và purpose. Cấp quyền ngắn hạn không bù được cho quyền quá mức.

## 6. Session broker, bastion và access gateway

Broker là điểm trung gian kiểm soát kết nối đến target. Người dùng đăng nhập vào portal hoặc client được phê duyệt; broker xác thực request, lấy credential ngắn hạn và thiết lập session.

~~~mermaid
flowchart LR
    USER[Engineer identity] --> IDP[Developer portal / access request]
    IDP --> POLICY[Policy and approval engine]
    POLICY -->|Approved entitlement| BROKER[Session broker / bastion]
    BROKER --> VAULT[Credential vault / workload identity]
    VAULT --> BROKER
    BROKER --> TARGET[Production process or environment]
    BROKER --> REC[Session metadata and recording]
    TARGET --> AUDIT[Target audit events]
    REC --> STORE[(Protected audit store)]
    AUDIT --> STORE
    POLICY --> REVOKE[Expiry and revocation controller]
    REVOKE --> BROKER
~~~

Broker giúp tập trung:
- Authentication và authorization.
- Network path và target allowlist.
- Credential injection hoặc short-lived certificate.
- Session timeout và connection termination.
- Recording hoặc command/event logging.
- Approval context và session metadata.
- Revocation và audit.

### 6.1. Bastion không tự động giải quyết mọi rủi ro

Một bastion chỉ tạo điểm vào có kiểm soát. Nếu người dùng có quyền root toàn bộ host, có thể chuyển sang một target khác hoặc tải dữ liệu không giới hạn, blast radius vẫn lớn. Cần giới hạn network, identity, target, command và data access theo use case.

### 6.2. Direct access exception

Một số hệ thống legacy hoặc provider control plane có thể không hỗ trợ broker. Khi đó cần ghi nhận đường truy cập ngoại lệ, giới hạn account và network, dùng credential cá nhân/ngắn hạn, bật audit tại target và có thời hạn để thay thế. Không để exception trở thành lối truy cập thường trực không được review.

## 7. Approval theo mức độ rủi ro

Không phải mọi phiên truy cập đều cần cùng một quy trình phê duyệt. Policy có thể dùng risk tier dựa trên target, role, environment, dữ liệu và action.

| Mức truy cập | Ví dụ | Approval |
|---|---|---|
| Read-only telemetry | Xem metric hoặc trace đã mask | Theo service ownership và data access policy |
| Runtime inspection hạn chế | Xem process metadata trong namespace | Có thể tự phục vụ nếu user thuộc nhóm được phép |
| Shell trong production container | Mở shell để chẩn đoán | Owner/incident approver theo policy |
| VM administration | SSH/RDP vào production host | JIT approval và MFA |
| Database privileged access | Query hoặc thay đổi schema/data | Data owner/DB owner và change approval phù hợp |
| Production mutation | Sửa cấu hình hoặc dữ liệu đang phục vụ | Change/incident approval và pre/post-check |
| Break-glass | Emergency access | Quy trình khẩn cấp, cảnh báo tức thời và retrospective review |

### 7.1. Approval phải gắn với request revision

Approval record cần gắn với:
- Request ID và revision.
- Requester identity.
- Target và environment.
- Role/action set.
- Purpose và incident/change reference.
- Thời lượng và thời điểm hết hạn.
- Approver identity và timestamp.
- Policy version.
- Điều kiện bổ sung như MFA hoặc device posture.

Nếu requester đổi target từ staging sang production, mở rộng quyền từ read-only sang shell hoặc kéo dài session, approval cũ không tự động có hiệu lực. Policy cần đánh giá lại và yêu cầu approval mới khi scope thay đổi đáng kể.

### 7.2. Approver độc lập

Với quyền đặc quyền hoặc production mutation, approver nên là owner hoặc người được ủy quyền độc lập với requester theo separation-of-duties policy. Không để một người vừa yêu cầu vừa tự phê duyệt hành động nhạy cảm nếu tổ chức yêu cầu kiểm soát kép.

## 8. Permission model: role, action và target scope

RBAC (role-based access control) hữu ích để quản lý nhóm quyền, nhưng production access thường cần thêm thuộc tính target, purpose, time và context. Có thể kết hợp RBAC với ABAC (attribute-based access control).

Ví dụ, policy có thể cho phép một kỹ sư thuộc team Commerce mở runtime inspection trên service checkout-api trong production khi:
- Người dùng đang active và MFA thành công.
- Device posture đạt yêu cầu.
- Có incident đang mở hoặc request được phê duyệt.
- Target thuộc service mà team có trách nhiệm.
- Session chỉ có quyền đọc process metadata.
- Thời lượng tối đa 20 phút.
- Session được ghi metadata và audit.

### 8.1. Quyền theo action

Tách các quyền thay vì gom vào một role admin:
- View process metadata.
- Read application logs.
- Open shell.
- Execute approved diagnostic command.
- Read database.
- Write database.
- Restart workload.
- Modify runtime configuration.
- Port-forward to target.
- Capture packet.
- Upload/download file.
- Escalate privilege.

Mỗi action cần policy riêng và target scope. Ví dụ quyền xem process list không tự bao gồm quyền đọc environment variable, vì biến môi trường có thể chứa secret.

### 8.2. Scope theo resource

Scope có thể giới hạn ở:
- Một service.
- Một environment.
- Một cluster/namespace.
- Một workload hoặc pod.
- Một VM/host.
- Một database/schema.
- Một thời gian hoặc incident.

Tránh cấp quyền toàn cluster hoặc toàn cloud account nếu nhu cầu chỉ liên quan đến một service. Khi target thay đổi do pod replacement hoặc autoscaling, broker cần dùng selector đã xác minh và ghi lại chính xác resource instance mà phiên đã chạm tới.

## 9. Phân loại thao tác trong phiên

Có thể chia hoạt động thành các lớp để quyết định mức kiểm soát.

### 9.1. Quan sát

Ví dụ:
- Xem process ID, uptime và resource usage.
- Xem thread dump hoặc stack trace.
- Kiểm tra file metadata và mount.
- Đọc log đã được lọc hoặc mask.
- Xem network connection metadata.

Ngay cả thao tác quan sát cũng cần hạn chế dữ liệu nhạy cảm. Thread dump, heap dump hoặc file descriptor có thể chứa token, payload hoặc thông tin cá nhân.

### 9.2. Chẩn đoán có tác động thấp

Ví dụ:
- Chạy health check đã được phê duyệt.
- Kiểm tra DNS resolution hoặc connectivity tới endpoint allowlist.
- Đọc cấu hình runtime đã mask.
- Kiểm tra disk usage hoặc process limits.

Nên cung cấp command catalog hoặc diagnostic action có tham số được validate. Điều này giúp developer xử lý nhanh mà không cần shell rộng.

### 9.3. Thay đổi trạng thái

Ví dụ:
- Restart process hoặc workload.
- Gửi signal.
- Thay feature flag.
- Sửa file cấu hình.
- Thay permission.
- Ghi dữ liệu hoặc chạy migration.

Những thao tác này cần change/incident context, approval theo risk và post-check. Nếu thao tác có thể thực hiện qua pipeline hoặc control plane chuẩn, ưu tiên đường đó vì có review và provenance.

### 9.4. Thu thập dữ liệu lớn

Heap dump, core dump, packet capture và database export có thể chứa dữ liệu nhạy cảm hoặc tạo tải đáng kể. Cần policy riêng cho:
- Phạm vi và thời lượng capture.
- Nơi lưu trữ và encryption.
- Người được truy cập artifact.
- Data masking/redaction.
- Retention và deletion.
- Giới hạn kích thước và rate.
- Approval và evidence.

Không lưu diagnostic artifact vào máy cá nhân hoặc bucket không được quản lý.

## 10. Session lifecycle

Một session có vòng đời độc lập với request access. Cần state machine để broker, policy engine và audit cùng hiểu trạng thái.

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Người dùng đang tạo request |
| Submitted | Request đã gửi |
| Assessing | Policy đang đánh giá |
| AwaitingApproval | Chờ approver |
| Approved | Request revision đã được chấp thuận |
| ProvisioningAccess | Đang cấp entitlement/credential |
| Ready | Broker đã sẵn sàng mở session |
| Active | Phiên đang hoạt động |
| Idle | Phiên không có hoạt động trong ngưỡng |
| Terminating | Đang đóng kết nối và thu hồi quyền |
| Expired | Hết thời hạn |
| Revoked | Bị thu hồi do policy hoặc incident |
| Denied | Request bị từ chối |
| Failed | Không thể thiết lập hoặc đóng session |
| Closed | Session kết thúc và evidence đã được lưu |

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Assessing
    Assessing --> AwaitingApproval
    Assessing --> Denied
    AwaitingApproval --> Approved
    AwaitingApproval --> Denied
    Approved --> ProvisioningAccess
    ProvisioningAccess --> Ready
    ProvisioningAccess --> Failed
    Ready --> Active
    Active --> Idle
    Idle --> Active
    Active --> Terminating
    Idle --> Terminating
    Active --> Revoked
    Active --> Expired
    Terminating --> Closed
    Revoked --> Closed
    Expired --> Closed
    Failed --> Closed
    Closed --> [*]
~~~

### 10.1. Session timeout

Cần có:
- Maximum session duration.
- Idle timeout.
- Re-authentication interval.
- Token/credential expiry.
- Maximum concurrent sessions.
- Connection termination khi user bị disable hoặc incident yêu cầu.
- Graceful termination để người dùng lưu kết quả chẩn đoán hợp lệ.

Không để terminal mở vô thời hạn chỉ vì TCP connection còn tồn tại. Broker cần theo dõi session heartbeat và thời hạn entitlement.

### 10.2. Renewal

Gia hạn session phải kiểm tra lại identity, target, purpose, approval và policy. Không tự động gia hạn một phiên privileged chỉ vì người dùng còn hoạt động. Với incident đang xử lý, có thể cho phép renewal có giới hạn hoặc yêu cầu incident commander xác nhận.

### 10.3. Thu hồi quyền

Khi session kết thúc:
- Đóng kết nối broker.
- Thu hồi temporary role/entitlement.
- Revoke certificate/token nếu có thể.
- Hủy credential cache.
- Gỡ temporary network rule.
- Đóng port-forward/tunnel.
- Xác nhận không còn process phụ do session tạo ra.
- Lưu kết quả thu hồi và lỗi nếu có.

Nếu credential không thể revoke ngay, lifetime phải đủ ngắn và hệ thống cần đánh dấu trạng thái residual risk cho đến khi hết hiệu lực.

## 11. Session recording và audit

Audit cần đủ để tái dựng ai đã truy cập gì và theo cơ chế nào. Tuy nhiên, ghi toàn bộ nội dung terminal có thể thu thập secret hoặc dữ liệu cá nhân. Policy phải xác định mức ghi phù hợp và cách bảo vệ bản ghi.

### 11.1. Session metadata tối thiểu

- Session ID và access request ID.
- Identity người dùng và team.
- Target resource identity.
- Environment và service.
- Access path và broker identity.
- Role/action set được cấp.
- Purpose, incident ID hoặc change ID.
- Approver và approval revision.
- Start/end time, duration và source device.
- MFA/device posture result.
- Kết quả session termination và entitlement revocation.
- Link tới audit event của target.

### 11.2. Các mức ghi nhận

| Mức | Ghi nhận | Phù hợp |
|---|---|---|
| Metadata only | Ai, lúc nào, target, role, duration | Read-only hoặc thao tác có dữ liệu nhạy cảm cao |
| Command/event log | Lệnh hoặc action được thực hiện, kết quả cơ bản | Diagnostic command catalog |
| Session recording | Nội dung terminal/remote desktop theo policy | Phiên privileged được phép ghi |
| Target audit | Log do OS, database, Kubernetes hoặc cloud API phát ra | Bằng chứng bổ sung độc lập |

Không giả định session recording thay thế target audit. Một số thao tác có thể được thực hiện ngoài terminal hoặc qua API; target audit giúp xác nhận thay đổi thực tế.

### 11.3. Bảo vệ bản ghi

Session recording có thể chứa dữ liệu nhạy cảm. Cần:
- Encryption at rest và in transit.
- Access control riêng cho audit viewer.
- Immutable/WORM storage khi policy yêu cầu.
- Retention và deletion schedule.
- Masking hoặc redaction theo khả năng.
- Audit cho việc xem/tải bản ghi.
- Tách người quản trị hệ thống ghi hình khỏi người duyệt nội dung khi cần.
- Không cho người dùng phiên tự xóa hoặc sửa evidence.

### 11.4. Command logging có giới hạn

Command log không phải lúc nào cũng ghi được đầy đủ semantics. Một shell script có thể ghép nhiều lệnh; ứng dụng có thể truyền command qua API; terminal recording có thể không biết một thao tác là read hay write. Vì vậy, cần kết hợp policy giới hạn command, target audit và change record.

## 12. Hạn chế shell và cung cấp diagnostic action

Một cách giảm quyền rộng là cung cấp action được định nghĩa trước thay cho shell tổng quát.

Ví dụ:
- Xem process list đã lọc.
- Thu thập thread dump với giới hạn kích thước.
- Kiểm tra DNS/connectivity tới một dependency allowlist.
- Xem resource usage.
- Lấy application configuration đã mask.
- Kiểm tra trạng thái certificate hoặc connection pool.
- Restart một workload theo workflow đã phê duyệt.

Một diagnostic action cần:
- Schema tham số và validation.
- Target scope.
- Permission cần thiết.
- Timeout và resource limit.
- Output schema và redaction.
- Audit event.
- Version và owner.
- Kiểm thử trên môi trường non-production.
- Failure behavior và rate limit.

Không cho tham số tùy ý trở thành đường thực thi shell ẩn. Nếu action cần gọi một lệnh, command và argument phải được xây dựng từ giá trị đã validate; không nối chuỗi input trực tiếp vào shell.

## 13. Kiểm soát riêng cho Kubernetes và container runtime

### 13.1. Exec vào container

Kubernetes exec có thể mở process trong container đang chạy. Quyền cần được giới hạn theo namespace, workload và verb/resource cụ thể. Một quyền exec ở namespace production có thể cho phép đọc filesystem, process memory hoặc secret được mount tùy cấu hình container.

Cần cân nhắc:
- Tách quyền get/list pod khỏi quyền exec.
- Không cấp exec rộng cho mọi namespace.
- Hạn chế container chạy root hoặc privileged.
- Dùng ephemeral debug container theo policy khi cần.
- Ghi Kubernetes audit event.
- Giới hạn access đến secret và service account token.
- Theo dõi file write và process creation khi có khả năng.
- Đóng session và thu hồi entitlement khi hết hạn.

### 13.2. Ephemeral debug container

Ephemeral container có thể hỗ trợ chẩn đoán network hoặc process mà không thay image chính. Nhưng nó có thể chia sẻ namespace hoặc quan sát tài nguyên của target tùy cấu hình. Cần approval, image đã scan, registry được phê duyệt, capability tối thiểu và cleanup sau phiên.

### 13.3. Port-forward

Port-forward có thể tạo đường từ máy developer đến service nội bộ hoặc database. Policy nên xác định:
- Target port và destination allowlist.
- Có được truy cập dữ liệu production hay không.
- Thời lượng tối đa.
- Có cần approval riêng.
- Có ghi metadata và source device.
- Có chặn port-forward đến control plane, metadata endpoint hoặc service nhạy cảm không.

### 13.4. Kubernetes audit

Audit policy nên ghi các thao tác nhạy cảm như exec, attach, port-forward, secret read, role binding change và workload mutation. Cần bảo vệ log và liên kết với session ID của broker để điều tra được actor.

## 14. Kiểm soát riêng cho VM, host và cloud console

### 14.1. SSH/RDP

- Dùng certificate hoặc credential ngắn hạn.
- Không chia sẻ private key.
- Chỉ truy cập qua bastion hoặc gateway được quản lý.
- Giới hạn host allowlist và account.
- MFA và device posture theo risk.
- Disable password login nếu policy và môi trường cho phép.
- Giới hạn sudo/administrator privilege.
- Ghi session metadata và target audit.
- Thu hồi certificate và role khi kết thúc.

### 14.2. Cloud console

Cloud console có thể cung cấp quyền rộng đến nhiều resource. Dùng role tạm và permission set hẹp, không dùng permanent administrator key. Các thao tác có impact lớn như IAM change, network exposure, key deletion hoặc database snapshot export cần approval riêng.

### 14.3. Sudo và privilege escalation

Nếu cần privilege escalation, nên cấp theo action hoặc command set cụ thể. Không mặc định cấp root vì người dùng cần xem một log file. Sudo event cần được audit và liên kết với session ID.

## 15. Kiểm soát truy cập database production

Database thường chứa dữ liệu nhạy cảm và có thể bị ảnh hưởng trực tiếp bởi query hoặc DDL.

Nên tách:
- Read-only role.
- Application runtime role.
- Support/diagnostic role.
- Schema migration role.
- Database administrator role.

### 15.1. Read-only không có nghĩa truy cập không giới hạn

Một role SELECT toàn bộ database vẫn có thể export hàng triệu bản ghi. Có thể giới hạn schema, table, row-level security, query timeout, statement limit hoặc chỉ cho truy vấn qua read replica tùy use case.

### 15.2. Write và DDL

Write data hoặc DDL production cần change context, approval và migration tool có audit. Tránh dùng interactive SQL console để thực hiện thay đổi schema không được version hóa. Nếu cần thao tác khẩn cấp, ghi rõ câu lệnh/operation plan, phạm vi, precondition, rollback/compensation và người xác nhận.

### 15.3. Query audit và data exposure

Ghi nhận principal, database, role, query class và thời gian. Tránh lưu raw parameter chứa PII hoặc secret trong log nếu không có kiểm soát. Bản ghi query cần quyền truy cập riêng và retention theo policy.

## 16. Break-glass access

Break-glass là cơ chế truy cập khẩn cấp khi quy trình thường không đáp ứng được thời gian xử lý hoặc control plane chính không khả dụng. Đây không phải cách bỏ qua trách nhiệm; nó là một đường đặc biệt có guardrail và hậu kiểm.

Một break-glass process nên có:
- Lý do emergency và incident reference nếu có.
- Identity cá nhân và MFA.
- Target/permission scope tối thiểu có thể dùng được.
- Credential hoặc entitlement có thời hạn rất ngắn.
- Cảnh báo tức thời đến incident commander/security/on-call.
- Session metadata và target audit.
- Giới hạn số người có quyền khởi động.
- Quy trình revoke và xác minh sau phiên.
- Retrospective review trong thời hạn đã định.
- Bổ sung ticket/change record nếu thao tác tạo thay đổi lâu dài.

### 16.1. Khi nào dùng break-glass?

Ví dụ:
- Identity provider hoặc access broker gặp outage và sự cố production cần xử lý ngay.
- Một incident gây mất khả năng truy cập control plane thông thường.
- Cần thu thập bằng chứng trước khi process hoặc node bị thay thế.
- Cần thực hiện một thao tác khẩn cấp để ngăn thiệt hại tiếp diễn.

Không dùng break-glass cho công việc thường ngày, tiện lợi cá nhân hoặc để tránh chờ approval trong một maintenance đã biết trước.

### 16.2. Credential break-glass

Credential khẩn cấp cần được bảo vệ bằng vault, custody và audit. Có thể dùng dual control hoặc sealed credential theo mô hình tổ chức. Sau khi sử dụng, phải rotate/revoke theo policy và xác minh không còn session/token tồn tại.

### 16.3. Hậu kiểm

Sau incident:
1. Xác định ai đã dùng quyền khẩn cấp và trong khoảng thời gian nào.
2. Đối chiếu session record với target audit.
3. Kiểm tra mọi thay đổi runtime, data, identity và network.
4. Đưa thay đổi cần giữ về source of truth.
5. Revert thay đổi tạm không còn cần.
6. Thu hồi credential và quyền còn lại.
7. Đánh giá vì sao đường truy cập thường không đáp ứng.
8. Ghi follow-up action và owner.

## 17. Workflow truy cập self-service trong IDP

Một workflow chuẩn có thể hoạt động như sau:

~~~mermaid
sequenceDiagram
    participant Eng as Engineer
    participant Portal as IDP portal
    participant Policy as Policy engine
    participant Approver as Service/incident owner
    participant Broker as Session broker
    participant Vault as Credential service
    participant Prod as Production target
    participant Audit as Audit store

    Eng->>Portal: Request scoped access
    Portal->>Policy: Evaluate identity, target, purpose and risk
    Policy->>Approver: Request approval when required
    Approver-->>Policy: Approve request revision
    Policy-->>Portal: Issue time-bound entitlement
    Eng->>Broker: Start session with MFA
    Broker->>Policy: Validate entitlement and device
    Broker->>Vault: Obtain short-lived credential
    Vault-->>Broker: Credential/token
    Broker->>Prod: Establish scoped session
    Broker->>Audit: Record session metadata/events
    Prod-->>Audit: Target audit events
    Eng->>Broker: End session
    Broker->>Prod: Close connection
    Broker->>Policy: Revoke entitlement
    Policy->>Audit: Record closure and revocation
~~~

Các bước cơ bản:

1. Người dùng chọn service, environment và access type.
2. Portal hiển thị lý do, target, permission, duration và policy.
3. Policy engine kiểm tra identity, team ownership, data classification và risk.
4. Nếu cần, hệ thống yêu cầu approver phù hợp.
5. Sau approval, entitlement tạm được cấp.
6. Người dùng xác thực lại và broker kiểm tra MFA/device posture.
7. Broker thiết lập session tới đúng target.
8. Session metadata và target audit được ghi nhận.
9. Khi hết hạn hoặc người dùng kết thúc, broker đóng session và thu hồi quyền.
10. Hệ thống lưu kết quả và mở post-session review nếu cần.

### 17.1. Request form cần đủ ngữ cảnh

Một access request nên chứa:
- Service và environment.
- Target resource hoặc selector.
- Access type và action set.
- Business/operational purpose.
- Incident/change/ticket reference.
- Thời lượng dự kiến.
- Data sensitivity.
- Output/artifact cần thu thập.
- Requester identity và team.
- Risk classification do policy xác định.

Portal có thể gợi ý thời lượng mặc định, nhưng policy phải enforce maximum duration. Người dùng không tự đặt risk tier hoặc tự chọn approver.

### 17.2. Policy decision cần giải thích được

Khi request bị từ chối, portal nên nói rõ điều kiện không đạt, ví dụ:
- Không phải owner hoặc on-call của service.
- Target không thuộc scope được phép.
- Chưa có incident/change reference.
- Thiếu MFA hoặc device posture.
- Role yêu cầu approval bổ sung.
- Environment đang ở trạng thái freeze.
- Request vượt maximum session duration.

Thông tin giải thích không nên tiết lộ rule nội bộ nhạy cảm theo cách giúp người dùng dò tìm lỗ hổng policy.

## 18. Cấu hình policy minh họa

Policy dưới đây chỉ minh họa cách biểu diễn rule. Schema và engine thực tế phụ thuộc nền tảng tổ chức.

~~~yaml
apiVersion: platform.example.internal/v1
kind: InteractiveAccessPolicy
metadata:
  name: production-runtime-inspection
  version: 3
spec:
  targets:
    environments:
      - production
    services:
      - owned-by-requester-team
  access:
    type: runtime-inspection
    actions:
      - view-process-metadata
      - read-approved-diagnostics
    deny:
      - read-secret
      - write-filesystem
      - privileged-escalation
  identity:
    requireMfa: true
    requireManagedDevice: true
  approval:
    required: true
    approver:
      - service-owner
      - incident-commander
  session:
    maxDuration: 20m
    idleTimeout: 5m
    maxConcurrent: 1
    recording: metadata-and-command-events
  audit:
    targetAuditRequired: true
    retentionClass: privileged-session
~~~

Policy cần có test case cho allowed, denied và edge case. Thay đổi policy phải được version hóa, review và triển khai theo quy trình change control. Không dựa vào một YAML file chưa được validate để cấp quyền production trực tiếp.

## 19. Ngăn truy cập kéo dài và quyền tồn dư

Một trong những lỗi phổ biến là quyền tạm được chuyển thành quyền thường trực vì thiếu cơ chế thu hồi.

Kiểm soát nên bao gồm:
- Entitlement có expires_at bắt buộc.
- Token/certificate lifetime ngắn.
- Session broker kiểm tra expiry liên tục.
- Job thu hồi role và network rule.
- Reconciliation định kỳ với identity provider và target.
- Alert khi entitlement quá hạn vẫn tồn tại.
- Disable user/session ngay khi identity bị suspend.
- Review membership của nhóm production định kỳ.
- Phát hiện credential không thuộc vault hoặc access path được duyệt.

Nếu broker bị lỗi trong lúc session đang mở, cần có cơ chế fail-closed phù hợp với risk: session privileged có thể bị đóng khi không xác minh được entitlement; các thao tác an toàn hơn có thể được xử lý theo policy dự phòng. Không để broker outage vô tình tạo quyền vô thời hạn.

## 20. Quản lý thay đổi phát sinh trong phiên

Một kỹ sư có thể cần sửa nóng để khôi phục dịch vụ. Thay đổi đó cần được ghi nhận để không tạo drift không kiểm soát.

Mỗi production mutation nên ghi:
- Resource và field bị thay đổi.
- Giá trị trước/sau nếu có thể.
- Lý do và incident/change ID.
- Actor và session ID.
- Approval reference.
- Thời điểm và command/API operation.
- Cách xác minh.
- Có cần giữ thay đổi hay revert.
- Pull request hoặc source-of-truth update tương ứng.

Sau phiên:
- Nếu thay đổi là tạm thời, revert khi an toàn.
- Nếu cần giữ, đưa thay đổi vào IaC/configuration source qua review.
- Chạy drift detection để xác nhận trạng thái.
- Cập nhật runbook nếu phát hiện thiếu capability hoặc lỗi thiết kế.
- Ghi follow-up owner và deadline.

Không dùng session access để thay đổi production config lâu dài mà không cập nhật nguồn khai báo.

## 21. Multi-tenancy và blast radius

Production access cần tôn trọng ranh giới tenant và service. Một kỹ sư có quyền trên service A không mặc nhiên có quyền truy cập database dùng chung hoặc service B.

Các lớp scope:
- Organization/account.
- Cluster/namespace.
- Service.
- Environment.
- Resource instance.
- Data domain.
- Action set.

Với shared resource, cần owner và policy riêng. Access broker phải xác minh target identity thực tế, không chỉ dựa vào tên hiển thị hoặc tag có thể bị giả mạo.

Giảm blast radius bằng:
- Namespace hoặc account separation.
- Dedicated node/host cho workload nhạy cảm.
- Read-only replica cho chẩn đoán database.
- Network allowlist.
- Command catalog.
- Query timeout và row limit.
- Session concurrency limit.
- Break-glass scope riêng.
- Rate limit cho diagnostic action.

## 22. Incident response và quyền truy cập theo ca trực

On-call engineer cần có đường truy cập nhanh nhưng vẫn phải được kiểm soát. IDP có thể liên kết access policy với lịch trực và incident management.

Một quy trình hợp lý:
1. Xác minh người dùng đang là on-call hoặc được incident commander phân công.
2. Liên kết access request với incident ID.
3. Tự động đề xuất target service từ incident context.
4. Cấp quyền tối thiểu phù hợp với loại điều tra.
5. Yêu cầu approval bổ sung khi cần mutation hoặc privilege escalation.
6. Ghi session và action vào incident timeline.
7. Thu hồi quyền khi incident đóng hoặc assignment kết thúc.
8. Tạo retrospective review cho thay đổi production.

Lịch trực chỉ là bằng chứng về trách nhiệm trong khoảng thời gian, không phải quyền admin vô hạn. Policy vẫn phải giới hạn target, action và duration.

## 23. Observability và audit cho access control

Cần theo dõi cả trải nghiệm truy cập và mức độ tuân thủ.

| Chỉ số | Ý nghĩa |
|---|---|
| Access request volume | Số yêu cầu theo service, team và environment |
| Approval latency | Thời gian từ request đến quyết định |
| Session establishment time | Thời gian từ approval đến khi session sẵn sàng |
| Denial rate | Tỷ lệ request bị policy từ chối |
| JIT entitlement duration | Thời gian quyền tạm tồn tại |
| Expired entitlement count | Quyền đã hết hạn nhưng chưa thu hồi |
| Concurrent privileged sessions | Số phiên đặc quyền đồng thời |
| Session termination latency | Thời gian đóng phiên và thu hồi quyền |
| Break-glass frequency | Tần suất dùng quyền khẩn cấp |
| Unapproved access attempts | Lượt truy cập bị chặn hoặc bất thường |
| Recording coverage | Tỷ lệ phiên cần ghi nhận có evidence |
| Post-session review completion | Tỷ lệ phiên nhạy cảm được hậu kiểm |
| Policy exception age | Tuổi của exception chưa hết hạn |
| Direct-access exception count | Số đường truy cập ngoài broker |

### 23.1. Alert

Có thể cảnh báo khi:
- Một user mở nhiều session privileged bất thường.
- Session tồn tại quá maximum duration.
- Entitlement hết hạn nhưng target vẫn cho phép truy cập.
- Có direct access ngoài access gateway.
- Break-glass được sử dụng.
- Có thay đổi IAM, network hoặc secret trong session.
- Session recording hoặc target audit bị gián đoạn.
- Một account không hoạt động lâu bất ngờ truy cập production.
- Người dùng truy cập service ngoài team scope.

Alert cần gắn với incident response và owner; không chỉ tạo thêm dashboard mà không có người xử lý.

## 24. Ví dụ end-to-end: điều tra lỗi trong production container

Một service checkout-api có tỷ lệ lỗi tăng sau khi deploy. On-call engineer cần xem process state và network connection trong một pod production.

1. Engineer mở service trong portal và chọn runtime inspection.
2. Portal tự điền environment production, service owner, incident ID và target selector.
3. Policy xác nhận engineer đang on-call, MFA đạt và device được quản lý.
4. Vì action chỉ đọc process metadata và diagnostics đã duyệt, policy cấp quyền JIT trong 20 phút theo rule của service.
5. Broker xác định pod instance hiện tại, mở session giới hạn và ghi session metadata.
6. Engineer chạy diagnostic action để xem process/thread/socket metadata; output được mask theo policy.
7. Nếu cần shell rộng hoặc packet capture, engineer gửi request nâng scope; approval bổ sung được yêu cầu.
8. Engineer kết thúc phiên; broker đóng kết nối, thu hồi entitlement và lưu audit.
9. Incident commander đối chiếu session event với deployment và application telemetry.
10. Nếu phát hiện cần sửa cấu hình, team tạo change qua pipeline hoặc incident change workflow.
11. Sau incident, review xác nhận không còn credential, tunnel hoặc quyền tạm.

~~~mermaid
flowchart TD
    INC[Production incident] --> REQ[On-call requests runtime inspection]
    REQ --> AUTH[Identity, MFA and device checks]
    AUTH --> POLICY[Evaluate target, action and purpose]
    POLICY --> APPROVE{Additional approval needed?}
    APPROVE -->|Yes| REVIEW[Owner / incident commander approval]
    APPROVE -->|No| GRANT[Issue JIT entitlement]
    REVIEW --> GRANT
    GRANT --> SESSION[Broker opens scoped session]
    SESSION --> OBS[Run approved diagnostics]
    OBS --> END[Close session and revoke access]
    END --> AUDIT[Store evidence and review]
    AUDIT --> CHANGE[Create reviewed change if mutation is needed]
~~~

Ví dụ cho thấy diagnostic access có thể tự phục vụ trong phạm vi nhỏ; quyền mở rộng hoặc mutation cần đánh giá và approval riêng.

## 25. Những sai lầm thường gặp

### 25.1. Dùng tài khoản admin chia sẻ

Không thể xác định chính xác actor và khó thu hồi quyền riêng từng người. Dùng identity cá nhân và entitlement tạm.

### 25.2. Cấp quyền production vĩnh viễn cho on-call

On-call là một assignment có thời hạn. Quyền cần được đánh giá theo ca trực, service và action, sau đó tự thu hồi.

### 25.3. Xem MFA là đủ

MFA xác thực người dùng nhưng không xác định họ được làm gì trên target nào. Cần authorization, scope, purpose, approval và session controls.

### 25.4. Dùng bastion nhưng cấp quyền root toàn hệ thống

Bastion chỉ kiểm soát đường vào. Quyền trong phiên vẫn phải được giới hạn theo target và action.

### 25.5. Chỉ ghi session recording mà không có target audit

Recording có thể thiếu API action hoặc thao tác ngoài terminal. Liên kết broker session với Kubernetes, OS, database và cloud audit.

### 25.6. Ghi mọi thứ mà không bảo vệ recording

Bản ghi có thể chứa secret, PII và dữ liệu production. Cần encryption, access control, redaction, retention và audit khi xem.

### 25.7. Cấp shell khi chỉ cần một diagnostic

Shell tổng quát làm tăng quyền và blast radius. Cung cấp action catalog có schema, timeout và output redaction.

### 25.8. Không thu hồi token và tunnel

Đóng terminal không bảo đảm credential, port-forward hoặc process nền đã dừng. Cleanup cần kiểm tra broker, identity, network và target.

### 25.9. Dùng break-glass cho công việc thường xuyên

Điều này làm mất ý nghĩa emergency path và giảm khả năng hậu kiểm. Phân tích nguyên nhân để cải thiện đường truy cập chuẩn.

### 25.10. Sửa production mà không cập nhật source of truth

Thay đổi sẽ tạo drift và có thể bị ghi đè ở lần deploy sau. Ghi incident/change và đưa cấu hình cần giữ về repository qua review.

## 26. Lộ trình triển khai trong IDP

1. **Inventory access path:** liệt kê SSH/RDP, Kubernetes exec, cloud console, database client, port-forward và direct credential.
2. **Phân loại action:** tách read-only, diagnostic, privileged mutation và break-glass.
3. **Chuẩn hóa identity:** identity cá nhân, MFA, device posture và lifecycle offboarding.
4. **Xây access request model:** service, environment, target, action, purpose, duration và incident/change reference.
5. **Định nghĩa policy:** RBAC/ABAC, approval tier, maximum duration, separation of duties và exception.
6. **Tích hợp JIT/PAM:** entitlement tạm, vault, session broker và revocation.
7. **Bật audit:** session metadata, target audit, recording và protected retention.
8. **Tạo diagnostic catalog:** thay shell rộng bằng các action có schema khi phù hợp.
9. **Triển khai break-glass:** emergency identity, alert, credential rotation và retrospective review.
10. **Pilot với một service:** kiểm tra request, approval, session, revoke và audit end-to-end.
11. **Mở rộng theo risk tier:** ưu tiên production access path có impact cao.
12. **Đo và cải tiến:** approval latency, expired entitlement, break-glass rate, recording coverage và user experience.

Nên bắt đầu bằng inventory và read-only/runtime inspection. Sau khi identity, broker, audit và revocation hoạt động tin cậy, mới mở rộng sang shell, database administration và production mutation.

## 27. Checklist trước khi mở truy cập tương tác production

- [ ] Người dùng có identity cá nhân và MFA.
- [ ] Device posture đáp ứng policy nếu loại truy cập yêu cầu.
- [ ] Service, environment và target resource được xác định cụ thể.
- [ ] Purpose và incident/change reference được ghi nhận.
- [ ] Action set và permission tối thiểu được xác định.
- [ ] Approval đúng cấp và gắn với request revision.
- [ ] JIT entitlement có thời điểm hết hạn.
- [ ] Credential được cấp qua vault/federation và không lưu trên máy người dùng.
- [ ] Session đi qua broker/bastion được quản lý.
- [ ] Maximum duration và idle timeout được enforce.
- [ ] Target audit và session metadata được ghi.
- [ ] Recording được bật theo policy và bảo vệ đúng cách.
- [ ] Có cách đóng session và thu hồi token/tunnel/network rule.
- [ ] Break-glass có alert, scope và hậu kiểm.
- [ ] Production mutation có change/incident record và verification.
- [ ] Exception có owner, lý do và expiry.
- [ ] Có alert cho entitlement tồn dư và direct access.
- [ ] Có quy trình review sau phiên nhạy cảm.

## 28. Nguyên tắc thực hành

- Dùng identity cá nhân; không chia sẻ tài khoản admin.
- Phân biệt telemetry, runtime inspection, shell, remote admin, database và mutation.
- Cấp JIT theo target, action, purpose và duration.
- Dùng MFA, step-up authentication và device posture theo risk.
- Đưa session qua broker/bastion có credential ngắn hạn.
- Tách quyền xem, chẩn đoán, restart, write và privilege escalation.
- Ưu tiên diagnostic action có schema thay cho shell tổng quát khi đáp ứng được nhu cầu.
- Gắn approval với request revision và yêu cầu phê duyệt lại khi scope thay đổi.
- Ghi session metadata, target audit và recording theo policy.
- Bảo vệ bản ghi như dữ liệu nhạy cảm.
- Thu hồi entitlement, credential, tunnel và temporary network rule sau phiên.
- Giới hạn break-glass, cảnh báo tức thời và hậu kiểm.
- Đưa production mutation cần giữ về source of truth qua change review.
- Theo dõi access latency, entitlement tồn dư, break-glass và recording coverage.
- Review định kỳ các direct-access exception và nhóm có quyền production.

Kiểm soát truy cập tương tác production giúp developer và on-call xử lý sự cố trong một ranh giới có thể kiểm chứng. Identity cá nhân xác định ai đang truy cập; policy xác định target và action được phép; approval xác nhận mục đích và rủi ro; broker giới hạn đường kết nối; session audit ghi lại hoạt động; revocation thu hồi quyền khi công việc kết thúc. Khi IDP cung cấp các bước này như một workflow thống nhất, tổ chức có thể giữ tốc độ vận hành mà vẫn kiểm soát được quyền đặc biệt, dữ liệu production và thay đổi runtime.

