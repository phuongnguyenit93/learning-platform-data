# Kiểm soát truy cập sản xuất và ghi nhận thao tác đặc quyền

Truy cập production cho phép con người hoặc workload tác động trực tiếp đến dịch vụ đang phục vụ người dùng và dữ liệu thật. Một quyền quản trị rộng, credential dùng chung hoặc phiên truy cập không được giám sát có thể biến lỗi thao tác nhỏ thành sự cố diện rộng, làm mất dữ liệu hoặc mở đường cho hành vi trái phép. Vì vậy, dịch vụ sẵn sàng vận hành cần chứng minh rằng quyền production được cấp đúng người, đúng mục đích, đúng phạm vi và đúng thời hạn; thao tác đặc quyền có thể truy vết; quyền được thu hồi khi không còn cần; và tình huống khẩn cấp có quy trình riêng.

Kiểm soát truy cập sản xuất (production access control) kết hợp quản lý danh tính, xác thực, phân quyền, phê duyệt, cấp quyền tạm thời, kiểm soát phiên và audit. Ghi nhận thao tác đặc quyền (privileged activity logging) cung cấp bằng chứng về ai đã thực hiện hành động nào, trên hệ thống nào, vào thời điểm nào và kết quả ra sao. Logging không thay thế authorization: ghi lại một thao tác không làm cho thao tác trái phép trở thành hợp lệ. Ngược lại, quyền được cấp đúng cũng chưa đủ nếu tổ chức không thể điều tra hoặc chứng minh điều gì đã xảy ra.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nội dung này giúp nhóm đánh giá liệu dịch vụ có thể được vận hành an toàn trong production hay không. Phạm vi bao gồm quyền của nhân viên, nhà thầu, on-call engineer, automation và service identity; truy cập console, cluster, database, network và dữ liệu; quy trình cấp quyền thường ngày và break-glass; cùng yêu cầu lưu trữ, bảo vệ và rà soát audit evidence trong Operational Readiness Review (ORR).

## Mục tiêu và nguyên tắc kiểm soát

Một mô hình kiểm soát tốt cần cân bằng ba yêu cầu: người có trách nhiệm phải xử lý được công việc; quyền truy cập phải giới hạn theo nhiệm vụ; và hoạt động đủ minh bạch để có thể phát hiện, điều tra, giải trình. Các nguyên tắc nền tảng gồm:

- **Least privilege:** cấp quyền tối thiểu cần cho nhiệm vụ, giới hạn resource, action, environment và thời gian.
- **Need to know:** chỉ cho phép truy cập dữ liệu và hệ thống cần thiết cho vai trò.
- **Separation of duties:** tách người yêu cầu, người phê duyệt và người thực hiện khi rủi ro hoặc chính sách yêu cầu.
- **Strong identity:** dùng danh tính cá nhân hoặc workload identity có thể quy về một chủ thể; tránh tài khoản dùng chung không truy vết được.
- **Time-bound access:** ưu tiên quyền có thời hạn, tự hết hiệu lực và có thể thu hồi tức thời.
- **Just-in-time (JIT):** chỉ nâng quyền khi cần và trong khoảng thời gian được phê duyệt.
- **Default deny:** mặc định từ chối quyền không được khai báo hoặc không đáp ứng policy.
- **Traceability:** liên kết thao tác với actor, lý do, ticket/change/incident, target, timestamp và kết quả.
- **Defense in depth:** kết hợp identity, MFA, device posture, network boundary, PAM, policy enforcement và monitoring.
- **Accountability:** mỗi quyền và audit stream có owner, lịch review và quy trình xử lý ngoại lệ.

Không phải mọi thao tác production đều cần quy trình phê duyệt thủ công. Các thao tác đọc ít rủi ro, truy cập qua API được giới hạn và automation đã được kiểm thử có thể vận hành theo policy thường trực. Tuy nhiên, quyền thay đổi dữ liệu, cấu hình bảo mật, IAM, network, encryption key hoặc hạ tầng diện rộng thường cần kiểm soát mạnh hơn.

## Phân loại danh tính và quyền production

Trước khi thiết kế policy, cần biết ai hoặc thành phần nào truy cập production. Danh tính con người và danh tính workload có cách quản lý khác nhau; không nên dùng tài khoản người dùng để chạy automation dài hạn.

### Human identity

Human identity là danh tính của nhân viên, nhà thầu, người trực, quản trị viên hoặc chuyên gia hỗ trợ. Mỗi người cần dùng danh tính riêng được quản lý qua identity provider của tổ chức. Tài khoản cần liên kết với hồ sơ nhân sự/nhà thầu, nhóm, manager, trạng thái làm việc và quy trình offboarding.

Các nhóm người thường cần quyền khác nhau:

| Nhóm | Nhu cầu truy cập điển hình | Kiểm soát cần có |
|---|---|---|
| Developer | Đọc log/metric/trace, xem trạng thái deployment, điều tra lỗi | Read-only mặc định; quyền sửa production theo change hoặc JIT |
| SRE/Operations | Điều tra, điều phối, scale hoặc thực hiện runbook | Role theo service/region; quyền nâng cấp có thời hạn và audit |
| Database administrator | Quản trị database, backup, restore và schema | Tách quyền đọc dữ liệu với quyền quản trị; phê duyệt cho thao tác phá hủy |
| Security engineer | Điều tra sự cố bảo mật, policy, credential và audit | Quyền chuyên biệt, bảo vệ evidence và dual control với hành động nhạy cảm |
| Incident commander | Điều phối sự cố và phê duyệt quyết định theo thẩm quyền | Quyền điều phối; chỉ có quyền kỹ thuật nếu vai trò riêng được cấp |
| Vendor/support | Hỗ trợ một thành phần hoặc ticket cụ thể | Tài khoản riêng, phạm vi hẹp, thời hạn ngắn, giám sát và phê duyệt nội bộ |
| Auditor | Kiểm tra bằng chứng và cấu hình | Read-only, giới hạn dữ liệu, không có quyền thay đổi |

Vai trò trong bảng chỉ là ví dụ. Một người có thể giữ nhiều vai trò, nhưng quyền thực tế phải được cấp theo nhiệm vụ hiện tại và policy của tổ chức, không dựa trên chức danh chung.

### Workload identity và service account

Workload identity đại diện cho ứng dụng, job, pipeline, agent hoặc service-to-service communication. Dùng identity riêng cho từng workload hoặc boundary phù hợp, không nhúng credential cá nhân vào script. Ưu tiên token ngắn hạn, federation hoặc managed identity thay cho access key dài hạn.

Một service identity cần có:

- Owner chịu trách nhiệm và service/component liên quan.
- Mục đích, resource và action được phép.
- Environment và trust boundary được phép truy cập.
- Cách cấp, rotate, thu hồi và phát hiện credential.
- Thời hạn hoặc quy trình review nếu identity tồn tại lâu dài.
- Audit cho lần sử dụng và thay đổi policy.
- Cơ chế ngăn identity dùng ở môi trường không thuộc phạm vi.

Không dùng một service account quyền admin cho nhiều ứng dụng. Nếu nhiều workload dùng chung identity, một workload bị xâm nhập có thể kế thừa quyền của tất cả. Tách identity theo service, môi trường và nhiệm vụ; quyền phải được thu hẹp khi workload không còn hoạt động.

### Tài khoản khẩn cấp và break-glass identity

Break-glass identity là danh tính đặc biệt dùng khi quy trình truy cập bình thường không khả dụng hoặc tình huống cần phản ứng khẩn cấp. Nó không phải tài khoản tiện lợi để tránh chờ phê duyệt. Phải có số lượng hạn chế, lưu trữ credential an toàn, phát hiện mọi lần sử dụng và review sau sự kiện.

Không để break-glass account là một tài khoản admin dùng chung không có kiểm soát. Nếu nền tảng yêu cầu credential dự phòng, cần xác định custodian, cách mở khóa, dual control, thời hạn, cảnh báo tức thì và quy trình rotate sau khi sử dụng.

## Xác thực mạnh và bảo vệ phiên truy cập

Authorization chỉ đáng tin khi hệ thống xác định đúng chủ thể. Production access nên sử dụng identity provider tập trung, MFA và cơ chế xác thực phù hợp mức rủi ro.

### Multi-factor authentication (MFA)

MFA yêu cầu nhiều yếu tố độc lập để xác thực. Với quyền đặc quyền, ưu tiên phương thức chống phishing như passkey hoặc security key theo khả năng của tổ chức. OTP qua SMS có thể yếu hơn trước phishing hoặc SIM swap; không nên mặc định mọi phương thức MFA có mức bảo vệ tương đương.

MFA cần được yêu cầu khi đăng nhập production, nâng quyền, truy cập từ thiết bị hoặc vị trí rủi ro, và thực hiện thao tác nhạy cảm theo policy. Step-up authentication có thể yêu cầu xác thực lại trước hành động như thay đổi IAM, xóa dữ liệu, truy cập key hoặc mở rộng quyền.

### Device posture và session security

Truy cập production có thể bị giới hạn vào thiết bị được quản lý, đã mã hóa ổ đĩa, có endpoint protection và đáp ứng posture policy. Phiên truy cập nên có timeout, re-authentication khi cần, giới hạn concurrent session và khả năng revoke. Với phiên quản trị qua bastion/PAM, cần xác định cách kết thúc phiên và thu hồi credential tạm thời.

Không dựa vào IP allowlist như cơ chế xác thực duy nhất. IP có thể thay đổi, bị chia sẻ hoặc không đại diện cho danh tính. Network restriction là một lớp bổ sung bên cạnh identity, MFA và authorization.

### Privileged Access Management (PAM)

PAM tập trung kiểm soát việc sử dụng quyền cao: cấp quyền tạm thời, checkout credential, proxy phiên, session recording, rotation và audit. Một số tổ chức dùng PAM broker để người vận hành không biết hoặc không cần giữ mật khẩu admin trực tiếp.

PAM nên tích hợp với identity provider, ticket/change system và audit pipeline. Cần kiểm thử rằng khi quyền hết hạn hoặc bị thu hồi, token/session hiện có cũng không tiếp tục cho phép hành động vượt phạm vi. Chỉ xóa role khỏi giao diện không đủ nếu access token dài hạn vẫn còn hiệu lực.

## Role-Based Access Control và Attribute-Based Access Control

RBAC gán quyền theo role; ABAC quyết định quyền dựa trên thuộc tính của subject, resource, action và context. Hai cách có thể kết hợp.

### RBAC

Ví dụ role:

| Role | Quyền ví dụ | Giới hạn |
|---|---|---|
| `prod-observer` | Đọc metric, log đã làm sạch, trạng thái deployment | Không đọc secret, không sửa tài nguyên |
| `prod-deployer` | Khởi chạy release đã được phê duyệt | Chỉ artifact đã ký, namespace/service được phép |
| `prod-operator-jit` | Thực hiện một số runbook vận hành | Cấp tạm thời, gắn ticket/incident, giới hạn resource |
| `prod-db-reader` | Chạy truy vấn đọc đã được cho phép | Không export dữ liệu nhạy cảm tùy ý; không ghi |
| `prod-db-admin-jit` | Quản trị schema hoặc database | Phê duyệt riêng, thời hạn ngắn, audit đầy đủ |
| `security-responder` | Điều tra và xử lý security incident | Quyền theo domain; hành động phá hủy cần dual control nếu policy yêu cầu |

Role cần có owner, mô tả, danh sách permission, đối tượng được gán và lịch review. Tránh tạo role quá rộng như `production-admin` cho mọi kỹ sư. Nếu role cần nhiều ngoại lệ, tách thành các role nhiệm vụ rõ ràng.

### ABAC và điều kiện theo ngữ cảnh

ABAC có thể kiểm tra các thuộc tính như:

- Subject: user/team, employment status, role, on-call assignment, training hoặc approval.
- Resource: service, environment, namespace, database, tenant, data classification.
- Action: read, deploy, restart, scale, change config, query, delete, grant access.
- Context: ticket ID, incident ID, time window, device posture, network zone, authentication strength.

Ví dụ, một kỹ sư chỉ được restart deployment `orders-api` trong production khi đang là on-call hoặc được cấp JIT, có ticket/incident hợp lệ, đăng nhập bằng MFA và truy cập từ thiết bị đạt posture. Cùng người đó có thể chỉ được read-only ở service khác.

Policy nên fail closed khi thuộc tính quan trọng thiếu hoặc không xác minh được. Không tự động cho phép quyền rộng chỉ vì identity provider hoặc ticket system tạm thời không trả lời. Với sự cố khẩn cấp, dùng break-glass workflow được thiết kế riêng.

## Phân tách quyền theo mức độ tác động

Không phải mọi thao tác production có cùng rủi ro. Có thể phân nhóm quyền để thiết kế mức phê duyệt, thời hạn và audit phù hợp.

| Mức thao tác | Ví dụ | Kiểm soát thường cần |
|---|---|---|
| Read-only operational | Xem health, metric, log đã làm sạch, deployment status | Identity riêng, MFA theo policy, giới hạn dữ liệu và audit truy cập nhạy cảm |
| Reversible operational | Restart một replica, scale trong giới hạn, pause một consumer | JIT hoặc role giới hạn, runbook, ticket/incident reference và audit |
| Change production state | Deploy, đổi config, thay routing, bật feature flag | Change approval/pipeline control, artifact verification, peer review và audit |
| Sensitive data access | Truy vấn PII, export dữ liệu, xem payment/customer records | Purpose limitation, field/row scope, approval, masking và audit truy vấn |
| Destructive/high-impact | Drop table, purge queue, xóa bucket, rotate key, thay IAM/network policy | Phê duyệt mạnh, dual control khi phù hợp, backup/recovery plan, JIT rất ngắn và xác minh sau thao tác |
| Security response | Revoke credential, isolate workload, disable account | Quy trình incident/security, authority rõ, audit bất biến và review sau sự kiện |

Phân loại cần phản ánh tác động thật. Một lệnh restart có thể ảnh hưởng toàn bộ dịch vụ nếu target là control plane hoặc singleton. Một truy vấn đọc có thể rủi ro cao nếu export toàn bộ dữ liệu cá nhân. Đánh giá theo resource, phạm vi và khả năng đảo ngược, không chỉ theo tên lệnh.

## Quy trình yêu cầu, phê duyệt và cấp quyền production

Quy trình cấp quyền cần đủ nhanh cho vận hành nhưng phải tạo được bằng chứng. Một yêu cầu hợp lệ nên nêu ai cần truy cập, để làm gì, vào hệ thống nào, cần action gì và trong bao lâu.

### Nội dung của access request

Tối thiểu cần ghi:

- Requester identity và team/manager.
- Service, environment, resource và data scope.
- Role hoặc permission cụ thể được yêu cầu.
- Mục đích công việc và hành động dự kiến.
- Ticket, change, incident hoặc task reference.
- Thời điểm bắt đầu và thời hạn kết thúc.
- Người phê duyệt có thẩm quyền.
- Điều kiện bổ sung: MFA, thiết bị, network, training hoặc dual control.
- Cách xác minh hoàn tất và thu hồi quyền.

Không chấp nhận mô tả chung như “cần admin để debug”. Hãy yêu cầu resource, action và mục tiêu cụ thể. Nếu chưa biết nguyên nhân, có thể cấp quyền read-only để điều tra trước, sau đó yêu cầu JIT riêng cho thao tác thay đổi.

### Luồng cấp quyền tham khảo

```mermaid
flowchart TD
    A[Người dùng gửi access request] --> B[Kiểm tra danh tính, mục đích và phạm vi]
    B --> C{Yêu cầu đủ và đúng policy?}
    C -- Không --> D[Từ chối hoặc yêu cầu bổ sung]
    C -- Có --> E[Owner/approver đánh giá rủi ro]
    E --> F{Được phê duyệt?}
    F -- Không --> G[Ghi lý do từ chối]
    F -- Có --> H[Cấp role/token JIT có thời hạn]
    H --> I[Thực hiện qua kênh được kiểm soát]
    I --> J[Ghi audit và liên kết ticket/change]
    J --> K[Hết hạn hoặc thu hồi quyền]
    K --> L[Review thao tác và đóng request]
```

Phê duyệt cần đến từ resource owner hoặc người được ủy quyền, không mặc định từ bất kỳ đồng nghiệp nào. Với thay đổi ảnh hưởng lớn, người phê duyệt nên độc lập với requester và người thực hiện theo separation-of-duties policy.

### Just-in-time và tự động hết hạn

JIT cấp quyền ngay trước khi thực hiện và thu hồi sau khi hoàn thành hoặc hết thời hạn. Quyền nên có TTL ngắn phù hợp với công việc; không để quyền admin tồn tại vô thời hạn sau một ticket.

Một workflow JIT tốt cần:

1. Xác minh identity và MFA/step-up.
2. Kiểm tra on-call assignment hoặc approval reference.
3. Cấp đúng role, resource và action.
4. Ghi thời điểm cấp, TTL, approver và lý do.
5. Thông báo cho owner khi quyền được kích hoạt.
6. Tự thu hồi role/token/session khi hết hạn.
7. Kiểm tra thu hồi thực tế và ghi nhận lỗi nếu còn session/token hiệu lực.
8. Review audit nếu quyền có thể thực hiện thao tác nhạy cảm.

Nếu công việc cần lâu hơn TTL, requester phải gia hạn với lý do và approval theo policy. Không gia hạn tự động chỉ vì session còn mở.

### Separation of duties và dual control

Separation of duties giảm nguy cơ một người tự yêu cầu, phê duyệt và thực hiện hành động rủi ro cao. Dual control yêu cầu hai người hoặc hai cơ chế độc lập cùng xác nhận một thao tác cụ thể. Có thể áp dụng cho thay đổi IAM cấp cao, xóa dữ liệu diện rộng, hủy encryption key, thay đổi audit pipeline hoặc thao tác có khả năng làm mất khả năng phục hồi.

Không cần áp dụng hai người cho mọi thao tác nhỏ; quá nhiều bước phê duyệt có thể làm chậm phản ứng sự cố. Hãy xác định theo impact, reversibility và yêu cầu của tổ chức. Với incident cần phản ứng ngay, quy trình emergency authorization phải cho phép hành động kịp thời nhưng vẫn giữ audit và review sau đó.

## Kiểm soát truy cập qua các đường vào production

Production có nhiều điểm truy cập. Chỉ bảo vệ cloud console nhưng để database mở trực tiếp từ laptop hoặc cho phép `kubectl exec` không kiểm soát sẽ tạo lỗ hổng trong mô hình.

### Cloud console và control plane

- Dùng SSO/federation và role ngắn hạn thay cho access key cá nhân dài hạn.
- Tách role đọc, deploy, vận hành và quản trị IAM.
- Giới hạn account/project/subscription, region và resource.
- Yêu cầu MFA/step-up cho thao tác nhạy cảm.
- Bật audit log cho API/control-plane action và bảo vệ log khỏi sửa/xóa trái phép.
- Kiểm soát việc tạo credential, policy attachment và thay đổi trust relationship.

### Kubernetes và container platform

Kubernetes RBAC nên giới hạn namespace, resource và verb. Quyền `cluster-admin`, `pods/exec`, `secrets`, `nodes` hoặc sửa admission policy có thể tạo tác động rộng. Không gán `cluster-admin` mặc định cho developer chỉ để debug.

Các biện pháp thường dùng:

- Role/RoleBinding theo namespace và nhiệm vụ; hạn chế ClusterRoleBinding rộng.
- Tách quyền xem Pod/log khỏi quyền exec hoặc sửa resource.
- Kiểm soát `pods/exec`, ephemeral container và port-forward qua JIT/PAM khi cần.
- Hạn chế đọc Kubernetes Secret; dùng secret manager và workload identity.
- Ghi audit event của API server và liên kết với actor/ticket.
- Giới hạn quyền tạo privileged Pod, hostPath, hostNetwork hoặc service account token.
- Dùng admission policy để chặn cấu hình vượt policy.

Ví dụ Role read-only trong một namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: production-observer
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

Đây chỉ là ví dụ minh họa; quyền đọc Pod có thể vẫn để lộ metadata nhạy cảm, và quyền đọc log cần được cấp riêng qua cơ chế phù hợp. Role này không cho phép đọc Secret, exec vào container hoặc thay đổi workload. Cần review quyền hiệu lực và các ClusterRole được kế thừa trước khi áp dụng.

### Database và data warehouse

Tách quyền query đọc, schema migration, backup/restore và database administration. Dùng database identity riêng, TLS, network policy và credential ngắn hạn khi nền tảng hỗ trợ. Truy vấn production nên giới hạn theo schema, bảng, row/column hoặc view; dữ liệu nhạy cảm cần masking hoặc tokenization.

Các kiểm soát cần xem xét:

- Không dùng tài khoản ứng dụng có quyền owner/admin để truy vấn thủ công.
- Không dùng cùng credential cho ứng dụng, DBA và analyst.
- Ghi nhận actor, database, session, statement metadata, thời gian và kết quả phù hợp policy.
- Kiểm soát export, copy, dump và tải dữ liệu ra ngoài.
- Hạn chế quyền DDL/DML và thao tác destructive.
- Có query timeout, resource limit và read replica phù hợp cho điều tra.
- Thực hiện restore/drop/truncate theo change/incident approval và backup verification.

Audit truy vấn cần tránh lưu nguyên giá trị nhạy cảm hoặc literal chứa secret. Có thể ghi query fingerprint, object, user, duration, rows affected và reference đến audit detail được bảo vệ. Với truy vấn dữ liệu cá nhân, cần xác định mục đích truy cập và người phê duyệt theo policy.

### Bastion, VPN và administrative network

Bastion hoặc privileged access gateway có thể cung cấp điểm vào được kiểm soát, nhưng không tự động làm mọi phiên an toàn. Cần xác thực danh tính, MFA, giới hạn target, kiểm soát session, audit và cập nhật hệ thống trung gian. VPN chỉ tạo kết nối mạng; authorization đến từng resource vẫn cần được thực thi.

Không để bastion trở thành một jump host có tài khoản dùng chung và key không rotate. Mỗi người dùng cần identity riêng, session có thời hạn và khả năng thu hồi. Với truy cập vendor, giới hạn target và cửa sổ, đồng thời có người nội bộ chịu trách nhiệm giám sát.

### CI/CD và automation

Pipeline có thể triển khai production mà không cần con người đăng nhập trực tiếp. Identity của pipeline cần quyền đúng repository, environment, artifact và action; không dùng một credential admin chung cho mọi pipeline.

Các biện pháp:

- Dùng workload federation hoặc token ngắn hạn.
- Tách identity giữa build, test, deploy và runtime.
- Chỉ deploy artifact đã qua policy, scanning và approval cần thiết.
- Giới hạn pipeline được phép triển khai service/environment cụ thể.
- Bảo vệ approval gate và environment protection rule.
- Ghi build ID, commit, artifact digest, approver và deployment result.
- Ngăn pipeline tự cấp quyền IAM hoặc sửa audit logging nếu không có approval riêng.
- Rotate/revoke credential và kiểm tra log khi pipeline bị xâm nhập.

Không để developer lấy secret production từ pipeline variable rồi dùng trên laptop nếu có thể thực hiện thao tác qua deployment job hoặc JIT session có kiểm soát.

## Ghi nhận thao tác đặc quyền

Privileged activity logging cần cho biết ai đã làm gì, ở đâu, khi nào, theo quyền nào và kết quả ra sao. Mục tiêu là accountability, phát hiện bất thường, điều tra incident và chứng minh policy được thực thi.

### Những sự kiện cần ghi

Tùy nền tảng và mức rủi ro, audit nên bao gồm:

- Đăng nhập, MFA/step-up, thất bại xác thực và thay đổi session.
- Yêu cầu quyền, phê duyệt, từ chối, cấp JIT, gia hạn và thu hồi.
- Thay đổi role, group, policy, trust relationship và service identity.
- Truy cập cloud console/control plane và API quản trị.
- Kubernetes API action, exec, port-forward, secret access và thay đổi RBAC.
- Database login, DDL/DML nhạy cảm, export, backup/restore và thay đổi quyền.
- Thay đổi network, firewall, DNS, routing, certificate và encryption key.
- Deploy, rollback, feature flag, config change và thao tác production qua pipeline.
- Break-glass activation, người phê duyệt, thời gian, hành động và post-review.
- Tắt, thay đổi hoặc làm gián đoạn chính hệ thống logging/monitoring.

Không phải mọi truy vấn đọc đều cần ghi payload đầy đủ. Chọn mức chi tiết theo rủi ro, quyền riêng tư, dung lượng và yêu cầu tổ chức. Với thao tác nhạy cảm, cần đủ metadata để xác định đối tượng và hành động mà không tạo thêm bản sao dữ liệu nhạy cảm trong log.

### Trường dữ liệu audit tối thiểu

Một audit event nên có các trường phù hợp:

| Trường | Mục đích |
|---|---|
| Event ID | Định danh duy nhất để chống trùng và tham chiếu |
| Timestamp | Thời điểm UTC đồng bộ và độ chính xác phù hợp |
| Actor | User/workload identity và issuer hoặc principal ID |
| Session/request ID | Liên kết các hành động trong một phiên hoặc yêu cầu |
| Source context | Device, network zone, source IP hoặc client theo policy |
| Target | Service, environment, account, resource, database hoặc object |
| Action | API operation, command category, permission hoặc thay đổi |
| Authorization context | Role/policy, JIT request, approval, ticket/change/incident ID |
| Result | Success, denied, failed, partial, timeout hoặc cancelled |
| Change details | Resource/version trước và sau hoặc diff đã làm sạch khi phù hợp |
| Correlation | Release ID, trace ID, incident ID hoặc workflow ID |

Đồng hồ của identity provider, PAM, cloud audit, cluster và database cần đồng bộ để dựng timeline. Nếu timestamp lệch đáng kể, điều tra có thể hiểu sai thứ tự thao tác. Ghi timezone rõ ràng, ưu tiên UTC trong event và hiển thị local time ở giao diện nếu cần.

### Session recording và command logging

Với phiên quản trị qua PAM/bastion, session recording có thể giúp tái dựng thao tác. Tuy nhiên, recording phải tuân thủ policy về quyền riêng tư, thông báo, truy cập và retention. Có thể ghi lệnh, metadata, terminal session hoặc video theo mức rủi ro và khả năng kỹ thuật. Không mặc định ghi mọi bàn phím/màn hình trong mọi tình huống.

Session recording cần:

- Gắn với danh tính và session ID xác thực.
- Có timestamp và target rõ ràng.
- Bảo vệ chống sửa/xóa và giới hạn người xem.
- Có retention và quy trình legal hold nếu áp dụng.
- Tránh hoặc che secret, token, dữ liệu cá nhân và nội dung nhạy cảm.
- Có thể tra cứu theo incident/change mà không cho phép người dùng tự sửa bằng chứng.

Command log không phải lúc nào cũng đủ. Một lệnh có thể gọi script, shell function hoặc API tạo nhiều thay đổi. Cần kết hợp audit từ control plane, database và application để biết kết quả thực tế.

### Bảo vệ audit log

Audit log là bằng chứng quan trọng nên chính người có quyền production không được tùy tiện sửa hoặc xóa log về hoạt động của mình. Tách quyền ghi, đọc, quản trị và xóa; gửi log đến hệ thống tập trung hoặc storage có kiểm soát; dùng retention lock/immutability, integrity check hoặc cơ chế chống sửa theo khả năng nền tảng.

Các kiểm soát cần có:

- Gửi log ra khỏi hệ thống đang được quản trị để giảm nguy cơ attacker xóa dấu vết.
- Giới hạn quyền delete/retention policy và yêu cầu phê duyệt riêng.
- Mã hóa khi truyền và khi lưu; quản lý key độc lập với quyền sửa log.
- Theo dõi khoảng trống ingest, trễ log, lỗi collector và thay đổi cấu hình audit.
- Phát hiện việc tắt logging, đổi sink, giảm retention hoặc thay đổi clock.
- Kiểm tra khả năng tìm kiếm và truy xuất bằng diễn tập điều tra.
- Bảo vệ dữ liệu nhạy cảm trong log bằng masking, filtering và access control.

Không tuyên bố log “bất biến” chỉ vì nó nằm trong bucket riêng. Cần xác minh quyền thực tế, retention lock, account boundary, break-glass path và khả năng quản trị key. Immutability cũng không bảo đảm log đầy đủ nếu source không phát event hoặc collector bị tắt.

## Break-glass và truy cập khẩn cấp

Trong sự cố nghiêm trọng, quy trình cấp quyền thường ngày có thể quá chậm hoặc identity provider chính không khả dụng. Break-glass cung cấp đường truy cập dự phòng nhưng phải có ranh giới rõ ràng để không trở thành cửa hậu thường trực.

### Khi nào được sử dụng?

Chỉ kích hoạt khi đáp ứng điều kiện emergency đã định nghĩa, ví dụ:

- Dịch vụ cốt lõi gián đoạn và cần hành động đặc quyền để khôi phục.
- Identity provider/PAM bình thường không khả dụng nhưng có thể xác minh sự cố qua quy trình dự phòng.
- Có nguy cơ mất dữ liệu, lan rộng sự cố bảo mật hoặc mất quyền quản trị cần can thiệp ngay.
- Quy trình JIT thông thường không đáp ứng được thời gian phản ứng đã xác định.

Không dùng break-glass cho công việc thuận tiện, truy vấn thông thường, tránh audit hoặc né approval. Nếu cần dùng thường xuyên, quy trình truy cập bình thường cần được thiết kế lại.

### Kiểm soát khi kích hoạt

Một workflow break-glass nên:

1. Yêu cầu người dùng xác thực danh tính bằng phương thức dự phòng được phê duyệt.
2. Ghi incident ID, lý do, target, action và phạm vi cần thiết.
3. Yêu cầu approval hoặc dual control nếu có thể mà không làm chậm hành động khẩn cấp vượt mức chấp nhận.
4. Cấp quyền trong phạm vi và thời hạn ngắn nhất có thể.
5. Phát cảnh báo ngay đến Security, service owner hoặc incident commander.
6. Ghi audit độc lập kể cả khi hệ thống logging chính gặp lỗi.
7. Thu hồi quyền/session và rotate credential sau khi sử dụng theo policy.
8. Review toàn bộ hành động, dữ liệu và thay đổi sau incident.

Nếu hệ thống không thể tự cấp TTL, cần có người giám sát và bước thu hồi thủ công có deadline, escalation nếu quá hạn. Không để credential break-glass được sao chép vào ticket, chat hoặc file không được bảo vệ.

### Kiểm thử break-glass

Diễn tập cần xác nhận người được ủy quyền có thể truy cập trong tình huống identity provider chính không khả dụng, audit vẫn được ghi, cảnh báo được gửi và quyền có thể thu hồi. Test phải dùng môi trường hoặc quy trình an toàn, không thực hiện thao tác phá hủy trên production chỉ để chứng minh quyền hoạt động.

Sau mỗi lần sử dụng thật hoặc diễn tập, xác nhận credential đã được rotate/revoke, session kết thúc, audit được review và ngoại lệ được đóng. Break-glass không được xem là hoàn tất chỉ vì người dùng đăng nhập thành công.

## Vòng đời cấp, review và thu hồi quyền

Quyền production cần được quản lý từ lúc onboarding đến khi thay đổi vai trò hoặc rời tổ chức. Access review định kỳ giúp phát hiện quyền tích lũy, role quá rộng và identity không còn owner.

### Onboarding và thay đổi vai trò

Khi một người tham gia team, cấp quyền theo role chuẩn và service ownership. Khi chuyển team, nghỉ trực hoặc thay đổi nhiệm vụ, cập nhật quyền theo trạng thái mới. Không giữ quyền admin cũ chỉ vì người đó từng tham gia một incident.

### Offboarding và thu hồi tức thời

Khi nhân viên/nhà thầu rời tổ chức hoặc có quyết định thu hồi, cần xử lý:

- Disable identity hoặc thu hồi federation/session.
- Thu hồi role, group, access key, token và credential do người đó quản lý.
- Kết thúc session PAM, bastion, VPN và console còn mở.
- Thu hồi quyền trong cloud, cluster, database, source control, CI/CD và vendor portal.
- Chuyển ownership của service account, secret, job và tài liệu.
- Xác minh token hoặc credential đã phát hành trước đó không còn hiệu lực theo TTL/revocation policy.
- Ghi audit về thời điểm và kết quả thu hồi.

Offboarding không chỉ xóa tài khoản ở identity provider. Credential cục bộ, API key, deploy key, certificate và session có thể tồn tại độc lập. Cần inventory và automation để thu hồi toàn bộ phạm vi.

### Access review định kỳ

Owner cần rà soát:

- Người dùng còn thuộc team và còn cần quyền không?
- Role có phù hợp với nhiệm vụ hiện tại không?
- Có quyền admin lâu dài hoặc quyền không được sử dụng không?
- JIT request và exception có bị kéo dài không?
- Service account có owner và workload còn hoạt động không?
- Vendor access có hết hạn đúng lúc không?
- Break-glass account và credential có được kiểm soát không?
- Có tài khoản orphan, dormant hoặc không có MFA không?

Review cần có quyết định keep/reduce/revoke, người phê duyệt, ngày và bằng chứng. Chỉ gửi email yêu cầu manager xác nhận mà không kiểm tra quyền hiệu lực và hoàn tất thu hồi thì chưa phải access review hoàn chỉnh.

## Phát hiện truy cập bất thường và phản ứng

Audit data cần được dùng để phát hiện hành vi khác thường, không chỉ lưu trữ. Tín hiệu có thể gồm:

- Đăng nhập đặc quyền ngoài lịch trực hoặc từ thiết bị/network không được phép.
- Nâng quyền nhiều lần, tạo role admin mới hoặc thay trust policy bất thường.
- Truy cập database hoặc export dữ liệu vượt pattern bình thường.
- Sử dụng break-glass mà không có incident hợp lệ.
- Tắt audit, đổi log sink, giảm retention hoặc xóa evidence.
- Service account dùng từ vị trí hoặc workload không đúng.
- Token/credential được dùng sau khi người sở hữu rời tổ chức.
- Nhiều lần authentication failure hoặc MFA fatigue.
- Một session thực hiện thao tác nhạy cảm ngoài phạm vi ticket/change.

Alert bảo mật cần được định tuyến đến Security/on-call theo policy. Runbook phải nói cách xác minh actor, session, target, scope và các thao tác gần thời điểm đó; cách cô lập hoặc revoke; cách bảo toàn evidence; và cách xác định dữ liệu bị truy cập. Không tự động khóa một tài khoản quan trọng chỉ dựa trên anomaly yếu nếu việc khóa có thể làm gián đoạn khả năng phục hồi; dùng confidence, context và authority theo incident policy.

### Quy trình phản ứng khi nghi ngờ lạm dụng quyền

1. Mở security incident và ghi mốc thời gian, nguồn phát hiện, actor/session/resource.
2. Xác minh danh tính, phương thức xác thực, thiết bị, approval và ticket liên quan.
3. Xác định quyền hiệu lực tại thời điểm thao tác, không chỉ quyền hiện tại.
4. Bảo toàn audit, session recording, cloud event, database log và endpoint evidence.
5. Cô lập hoặc thu hồi credential theo quyết định của Security/incident commander.
6. Kiểm tra các hành động đã thực hiện, dữ liệu đã đọc/thay đổi và persistence còn lại.
7. Rotate secret/key liên quan, kiểm tra service identity và pipeline nếu có khả năng bị ảnh hưởng.
8. Đối soát dữ liệu, khôi phục cấu hình và xác minh không còn session/token hoạt động.
9. Review nguyên nhân, quyền quá rộng, lỗ hổng quy trình và action khắc phục.

Không sửa hoặc xóa audit log để “làm sạch” sau incident. Nếu cần hạn chế truy cập dữ liệu nhạy cảm, dùng quyền điều tra riêng và giữ chain of custody theo policy.

## Bằng chứng và khả năng truy vết

Để chứng minh một thao tác production hợp lệ, cần liên kết nhiều nguồn:

- Access request và approval.
- Identity/session và MFA event.
- JIT/PAM grant, TTL và revoke event.
- Ticket/change/incident reference.
- Cloud/Kubernetes/database audit event.
- Deployment/config revision hoặc resource diff.
- Kết quả thao tác và validation sau thay đổi.
- Người review và quyết định đóng.

Một timeline thống nhất giúp trả lời: ai đã yêu cầu, ai phê duyệt, quyền nào được cấp, thao tác nào đã diễn ra, trên target nào, có thành công không và quyền được thu hồi lúc nào. Nếu thiếu một mắt xích, cần ghi rõ giới hạn bằng chứng.

### Retention và quyền truy cập audit

Thời gian lưu audit cần dựa trên policy, yêu cầu pháp lý/hợp đồng, khả năng điều tra và chi phí. Không có một số ngày chung áp dụng cho mọi tổ chức. Phân loại log theo độ nhạy cảm; giới hạn người đọc; bảo vệ export; có quy trình legal hold và xóa theo retention policy.

Audit log có thể chứa username, IP, resource name, query metadata và thông tin vận hành nhạy cảm. Không coi log là dữ liệu công khai. Cần kiểm soát quyền đọc và tránh ghi secret, token, password, private key hoặc payload nhạy cảm không cần thiết.

## Ví dụ: cấp JIT cho thao tác production trên Kubernetes

Một kỹ sư on-call cần điều tra và restart một deployment `orders-api` trong namespace `orders`. Role mặc định của kỹ sư chỉ cho phép đọc trạng thái và log đã làm sạch.

Quy trình có thể diễn ra như sau:

1. Kỹ sư mở incident/ticket và ghi rõ triệu chứng, namespace, deployment cùng lý do cần restart.
2. Identity provider xác minh danh tính và yêu cầu MFA.
3. Hệ thống JIT kiểm tra người yêu cầu đang trong lịch on-call hoặc được incident commander ủy quyền.
4. Service owner/approver xác nhận phạm vi thao tác theo policy; với incident cấp cao, emergency path được dùng nếu thời gian phê duyệt thông thường không đáp ứng.
5. PAM cấp role có quyền patch đúng deployment trong namespace `orders` với TTL ngắn; không cấp `cluster-admin`.
6. Kỹ sư thực hiện thao tác qua kênh được kiểm soát. Audit ghi actor, session, target, request ID, action, timestamp và kết quả.
7. Kỹ sư kiểm tra rollout, readiness, error rate và hành trình nghiệp vụ.
8. Hết TTL, role/token/session bị thu hồi; hệ thống xác minh không còn quyền hiệu lực.
9. Incident record liên kết approval, audit event và kết quả kiểm tra; owner review nếu thao tác thuộc nhóm rủi ro cao.

Nếu restart không giải quyết được sự cố, kỹ sư không tự mở rộng sang quyền sửa Secret, RBAC hoặc xóa Pod trên toàn cluster. Họ tạo yêu cầu mới hoặc escalation đúng owner. Giới hạn phạm vi giúp thao tác đầu tiên có thể thực hiện nhanh mà không mở quyền quá mức.

## Ví dụ: truy vấn dữ liệu production phục vụ điều tra

Một analyst cần xác định số lượng giao dịch pending trong một khoảng thời gian. Thay vì cấp database admin, nhóm tạo view đã giới hạn cột và dữ liệu, dùng role read-only trên replica phù hợp, có query timeout và giới hạn export. Nếu cần xem một số bản ghi có dữ liệu cá nhân, yêu cầu phải nêu mục đích, scope và approval theo data access policy; kết quả có thể được masking.

Audit ghi actor, database, view/table, query fingerprint, thời gian, số hàng trả về và ticket reference. Log không lưu toàn bộ giá trị PII. Sau điều tra, quyền JIT hết hạn và file export tạm được xử lý theo retention policy. Cách làm này hỗ trợ điều tra mà không cấp quyền ghi hoặc quyền truy cập toàn bộ database.

## Mẫu policy và access request

YAML sau minh họa cấu trúc khai báo quyền JIT. Đây không phải schema chuẩn của một IAM/PAM product cụ thể; tổ chức cần ánh xạ với hệ thống thực tế và review policy trước khi áp dụng.

```yaml
access_policy:
  name: production-operator-jit
  owner: platform-security
  subject:
    identity_type: human
    require_managed_identity: true
    require_mfa: true
    require_managed_device: true
  resource:
    environment: production
    services:
      - orders-api
    namespaces:
      - orders
  permissions:
    allowed_actions:
      - get
      - list
      - watch
      - patch_deployment
    denied_actions:
      - read_secret
      - change_rbac
      - delete_namespace
  conditions:
    require_ticket_or_incident: true
    require_oncall_or_approval: true
    max_session_duration: "short-lived-policy-value"
    require_step_up_for_sensitive_action: true
  audit:
    record_grant_and_revoke: true
    record_actor_target_action_result: true
    record_session_reference: true
    immutable_sink: "approved-audit-destination"
  expiry:
    automatic_revoke: true
    verify_active_sessions_revoked: true
```

Các giá trị `short-lived-policy-value` và tên resource là placeholder. Policy thật cần TTL cụ thể theo công việc, danh sách action được nền tảng hỗ trợ và kiểm thử quyền hiệu lực. Không copy trực tiếp ví dụ vào production.

Một access request có thể được ghi theo cấu trúc:

```yaml
request:
  id: ACCESS-REQ-001
  requester: "user-principal"
  service: "orders-api"
  environment: production
  resource: "namespace/orders/deployment/orders-api"
  role: "production-operator-jit"
  purpose: "Investigate incident and restart one deployment"
  reference:
    type: incident
    id: INC-0001
  requested_actions:
    - "patch deployment/orders-api"
  requested_window:
    start: "YYYY-MM-DDTHH:MM:SSZ"
    end: "YYYY-MM-DDTHH:MM:SSZ"
  approval:
    approver: "service-owner"
    status: approved
  result:
    grant_id: "pam-grant-reference"
    revoked_at: null
    audit_reference: "audit-event-reference"
```

Đây là mẫu minh họa, không phải hệ thống cấp quyền tự động. Không lưu credential, token hoặc nội dung dữ liệu nhạy cảm trong request. Kết quả chỉ được đánh dấu hoàn tất khi quyền đã thực sự bị thu hồi hoặc có ngoại lệ được phê duyệt và theo dõi.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh rằng nhóm có thể truy cập production khi cần, nhưng quyền được kiểm soát và thao tác có thể truy vết. Người đánh giá nên kiểm tra:

1. Có danh mục human identity, workload identity, service account, vendor và break-glass account không?
2. Mỗi identity có owner, purpose, scope và quy trình lifecycle không?
3. Production access dùng SSO/federation, MFA và device/session control phù hợp không?
4. Role có theo least privilege và tách read, deploy, operate, data access, IAM admin không?
5. Có JIT, TTL, automatic revoke và kiểm tra session/token sau thu hồi không?
6. Access request có resource, action, purpose, ticket/incident, thời hạn và approver không?
7. Separation of duties/dual control có áp dụng cho thao tác rủi ro cao theo policy không?
8. Cloud, Kubernetes, database, bastion, CI/CD và vendor path đều được kiểm soát không?
9. Privileged action có audit actor, target, action, timestamp, result và correlation reference không?
10. Audit log được gửi đến nơi tách biệt, bảo vệ chống sửa/xóa và theo dõi ingest gap không?
11. Break-glass có trigger, owner, alert, TTL/revoke, credential rotation và post-review không?
12. Offboarding và access review có bằng chứng thu hồi quyền hiệu lực không?
13. Security alert và runbook có xử lý nghi ngờ lạm dụng quyền, bảo toàn evidence và escalation không?
14. Người trực có thể truy cập công cụ cần thiết mà không phải dùng tài khoản dùng chung hoặc quyền admin thường trực không?

Bằng chứng có thể gồm IAM/RBAC policy, access inventory, JIT request/grant/revoke record, MFA policy, PAM configuration, audit sample đã làm sạch, session recording control, break-glass exercise, access review, offboarding test, security alert và runbook. Bằng chứng phải gắn với đúng môi trường, service, identity và thời điểm.

Nếu nhóm không thể xác định ai đang có quyền production, không chứng minh được quyền đã hết hạn hoặc audit không thể truy vết thao tác đặc quyền, đó là khoảng trống readiness cần được xử lý theo mức rủi ro. Một tài liệu policy chưa được thực thi hoặc kiểm thử không đủ chứng minh kiểm soát đang hoạt động.

## Checklist kiểm soát truy cập production

- [ ] Có inventory human identity, workload identity, service account, vendor và break-glass.
- [ ] Mỗi identity có owner, purpose, resource scope và quy trình cấp/thu hồi.
- [ ] Dùng SSO/federation và MFA phù hợp; quyền đặc quyền có step-up khi cần.
- [ ] Role/permission tuân thủ least privilege, need-to-know và default deny.
- [ ] Tách read-only, deploy, operate, data access và administrative permission.
- [ ] Access request ghi actor, mục đích, resource, action, ticket/incident, thời hạn và approver.
- [ ] JIT grant có TTL, tự thu hồi và kiểm tra session/token còn hiệu lực.
- [ ] Thao tác rủi ro cao có separation of duties/dual control theo policy.
- [ ] Cloud console, Kubernetes, database, bastion, CI/CD và vendor access có kiểm soát nhất quán.
- [ ] Workload identity dùng credential ngắn hạn/federation khi hỗ trợ; không chia sẻ admin account.
- [ ] Audit ghi actor, target, action, timestamp, authorization context và result.
- [ ] Audit sink được bảo vệ, tách quyền quản trị và phát hiện logging gap/tampering.
- [ ] Session recording/command logging tuân thủ policy, bảo vệ evidence và tránh lưu secret không cần thiết.
- [ ] Break-glass có điều kiện, cảnh báo, thời hạn, rotate/revoke và post-incident review.
- [ ] Offboarding thu hồi cả role, token, key, certificate, session và vendor access.
- [ ] Access review có quyết định keep/reduce/revoke, owner, approver và bằng chứng thực thi.
- [ ] Có alert/runbook cho truy cập bất thường, lạm dụng quyền và thay đổi audit pipeline.
- [ ] Diễn tập chứng minh người trực có thể thực hiện thao tác cần thiết và quyền được thu hồi sau đó.

Mục không áp dụng cần ghi lý do. Mục đạt phải có bằng chứng từ policy hiệu lực, audit record hoặc diễn tập. Không đánh dấu đạt chỉ vì đã tạo role hoặc bật MFA; cần kiểm tra quyền thực tế, đường truy cập thay thế và khả năng thu hồi.

## Những sai lầm thường gặp

- **Cấp admin thường trực để debug nhanh:** quyền tích lũy và khó kiểm soát. Dùng read-only mặc định và JIT theo resource/action.
- **Dùng tài khoản dùng chung:** không xác định được actor thực. Dùng identity riêng và PAM cho credential đặc biệt.
- **Chỉ bảo vệ cloud console:** database, cluster, bastion hoặc pipeline có thể là đường vào khác. Lập inventory mọi production access path.
- **Coi VPN/IP allowlist là authorization:** kết nối mạng không chứng minh người dùng có quyền. Kết hợp identity, MFA và policy resource.
- **Cấp quyền JIT nhưng không thu hồi session/token:** role đã hết hạn nhưng credential còn hiệu lực. Kiểm tra revoke end-to-end.
- **Dùng service account admin chung:** một workload bị xâm nhập có thể kiểm soát nhiều hệ thống. Tách workload identity và giới hạn scope.
- **Phê duyệt không gắn mục đích:** khó xác định quyền có phù hợp hay không. Yêu cầu ticket, target, action và thời hạn.
- **Một người tự yêu cầu và phê duyệt thao tác phá hủy:** thiếu kiểm soát độc lập. Áp dụng separation of duties/dual control theo impact.
- **Ghi log nhưng không bảo vệ log:** người có quyền cao có thể xóa dấu vết. Tách audit sink và quyền quản trị, phát hiện logging gap.
- **Ghi toàn bộ payload/secret vào audit:** tạo thêm kho dữ liệu nhạy cảm. Ghi metadata tối thiểu và bảo vệ detail khi cần.
- **Coi session recording thay thế audit:** recording có thể thiếu event từ API/database hoặc khó tìm kiếm. Kết hợp nhiều nguồn audit.
- **Dùng break-glass cho công việc thường ngày:** tạo cửa hậu thường trực. Giới hạn trigger, alert, TTL và review.
- **Chỉ disable user ở identity provider:** token, key, certificate hoặc vendor account vẫn có thể hoạt động. Thu hồi theo inventory và xác minh.
- **Review quyền chỉ bằng email xác nhận:** manager có thể không biết permission hiệu lực. Đối chiếu role thực tế và kiểm tra kết quả revoke.
- **Không kiểm thử đường khẩn cấp:** khi identity provider hỏng, nhóm không thể truy cập hoặc audit không hoạt động. Diễn tập có kiểm soát.

Kiểm soát truy cập production đáng tin cậy kết hợp danh tính rõ ràng, quyền tối thiểu, cấp quyền đúng thời điểm, xác thực mạnh, đường truy cập được quản lý và audit có thể bảo vệ. Khi thao tác đặc quyền gắn với người thực hiện, mục đích, phạm vi, approval và kết quả; quyền tự hết hạn và được review; nhóm có thể vận hành production nhanh chóng mà vẫn giữ khả năng kiểm soát và điều tra. Đây là bằng chứng quan trọng để xác nhận dịch vụ sẵn sàng được bàn giao cho đội vận hành.
