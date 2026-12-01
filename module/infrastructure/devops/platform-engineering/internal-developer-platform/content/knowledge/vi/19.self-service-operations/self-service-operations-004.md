# Kiểm soát truy cập tương tác vào tiến trình hoặc môi trường sản xuất

## Mục tiêu, phạm vi và tình huống

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta xây dựng **Internal Developer Platform (IDP)** như một **sản phẩm nội bộ**: developer tự tạo dịch vụ và cấp tài nguyên bằng template, service catalog và self-service API; triển khai qua golden paths; thực thi chính sách bảo vệ; và đo chất lượng trải nghiệm theo kết quả người dùng đạt được. Đối với chương **Vận hành tự phục vụ**, một câu hỏi khó xuất hiện sau khi ứng dụng đã có người dùng và dữ liệu thật: **Ai được mở một phiên tương tác trực tiếp vào tiến trình, container, máy chủ, runtime hay môi trường production, trong điều kiện nào, và bằng chứng gì cho thấy phiên đó được kiểm soát?**

Quyền tương tác có thể bao gồm:

- Mở shell hoặc terminal tới một container, máy ảo hay môi trường chạy.
- Thực hiện lệnh trong tiến trình/container đang chạy thông qua cơ chế như Kubernetes exec.
- Attach vào stdin/stdout của tiến trình, tương tác với một console đang hoạt động.
- Mở cổng truy cập tạm như port-forward, tunnel hoặc một phiên kết nối tới endpoint chỉ nội bộ.
- Chạy debugger hoặc công cụ phân tích động có quyền quan sát bộ nhớ, tiến trình và kết nối.
- Tạo một môi trường chẩn đoán tạm/ephemeral debugger ở gần workload production.
- Mở console tương tác tới managed database/queue hoặc công cụ quản trị có tác động đến dữ liệu.

Những khả năng này **khác** hành động chỉ xem log, metric, trace hay chạy phép diagnostic có kiểu và được giới hạn. Một terminal cho phép người dùng chọn lệnh và đối tượng theo thời gian thực; dù dự định ban đầu là đọc, người dùng có thể sửa file, thay trạng thái, xem secrets, tạo tải, thực hiện network call hoặc ảnh hưởng nghiệp vụ. Do đó **“read-only shell” không phải mặc nhiên là một quyền chỉ đọc an toàn**.

Bài này giúp bạn:

1. Xác định khi nào thật sự cần truy cập tương tác, khi nào nên dùng telemetry, diagnostic actions hoặc một bản sao an toàn.
2. Phân loại session shell/exec/attach/port-forward/debugger theo **khả năng thực tế** thay vì tên nút.
3. Thiết kế một luồng **request → xét quyền/rủi ro → phê duyệt → phiên có giới hạn → giám sát → thu hồi → hậu kiểm**.
4. Áp dụng xác thực danh tính, MFA/SSO, just-in-time (JIT) access, least privilege, scope theo service/environment và separation of duties.
5. Thiết kế **session broker**, credential isolation, kiểm soát runtime, ràng buộc network, audit và giới hạn thời gian.
6. Hiểu những điều Kubernetes RBAC và session recording **có thể và không thể bảo đảm**.
7. Kiểm soát break-glass, dữ liệu nhạy cảm, thao tác làm thay đổi state và tình huống công cụ truy cập bị lỗi.
8. Viết thử nghiệm âm tính, mô hình phản hồi lỗi và chỉ số đánh giá khả năng khôi phục/sửa lỗi mà không phải cấp quyền quản trị thường trực.

**Tình huống xuyên suốt:** Dịch vụ **inventory-api** thuộc **team-inventory** chạy trên production, được tạo từ HTTP API golden path. Sau một release, một nhóm request lỗi nhưng metrics và logs chưa cho biết nguyên nhân. Developer đề nghị “cho tôi mở terminal vào pod production để kiểm tra”. IDP phải giúp họ đi theo **con đường chẩn đoán ít quyền nhất**; nếu thật sự cần truy cập tương tác, phải có người chịu trách nhiệm, phạm vi phiên, kiểm soát tác động và cách đóng phiên. Một tình huống thứ hai về **notification-worker** minh họa rủi ro khi attach/restart vào tiến trình xử lý message có state.

Các tên sản phẩm, endpoint, action ID, mã lỗi và con số dưới đây là **ví dụ thiết kế**, không phải quyền hay cấu hình thực tế của tổ chức. Triển khai phải căn cứ policy, threat model, runtime và yêu cầu bảo vệ dữ liệu tại nơi sử dụng.

## 1. Vì sao truy cập tương tác vào production khác các hành động day-2 thông thường?

### 1.1. Mô hình rủi ro tăng theo quyền thực tế

Một nút “Xem log” được thiết kế đúng có thể giới hạn service, thời gian, field, số bản ghi, export và làm sạch dữ liệu. Một nút “Run connectivity check” có thể chấp nhận dependency đã đăng ký và chạy read-only probe với timeout, egress policy. **Terminal tương tác không có giới hạn ngữ nghĩa tương tự nếu backend chỉ chuyển tiếp phiên shell**.

| Năng lực | Quyền và tác động thông thường | Điều phải xem xét |
|---|---|---|
| Xem metrics/health | Đọc tín hiệu tổng hợp | Phạm vi, metadata nhạy cảm, độ đầy đủ |
| Xem logs đã lọc | Đọc event/payload có thể nhạy cảm | Authz, redaction, retention, export |
| Chạy diagnostic có schema | Chạy một phép thử đã định nghĩa | Target allowlist, timeout, rate, output, policy |
| Đọc trạng thái runtime qua API | Xem deployment/config/resource | RBAC/ABAC, dữ liệu secret, resource scope |
| Exec/interactive shell | Có thể đọc/ghi file, chạy chương trình, dùng quyền runtime identity | Secret exposure, tampering, network access, service disruption |
| Attach vào tiến trình | Có thể can thiệp I/O, làm thay đổi hành vi chương trình | Tương tác không dự đoán được, state, độ tin cậy |
| Port-forward/tunnel | Tạo đường truy cập từ client tới service nội bộ | Bỏ qua lớp kiểm soát dự kiến, mở dữ liệu/admin endpoint |
| Interactive debugger | Đọc bộ nhớ/điều khiển luồng xử lý | Độ nhạy dữ liệu, pause process, thời gian đáp ứng |
| Console quản trị DB/queue | Có thể tác động trực tiếp dữ liệu hoặc message | Tính nhất quán, audit, approval, recovery |

Một quyền được quảng bá “để debug” không có nghĩa nó chỉ dùng cho debug. **Hãy đánh giá bằng những gì principal, process và network thực sự cho phép**, không bằng ý định hoặc tên nút.

### 1.2. Quy tắc leo thang từ ít quyền tới nhiều quyền

Khi inventory-api lỗi, nên ưu tiên theo thứ tự:

1. Xem **service catalog**, health, owner, deployment timeline và runbook.
2. Xem logs/metrics/traces theo quyền, kết hợp request/trace/operation ID.
3. Chạy **diagnostic có kiểu**: kiểm tra config revision, resource, dependency health, quyền kết nối.
4. Thử tái hiện trên **staging/sandbox**, dùng dữ liệu phù hợp và artifact tương đương.
5. Nếu chưa đủ, đề xuất **một khả năng debug hạn chế hơn shell**: snapshot diagnostics đã lọc, heap/thread metrics đã được phê duyệt, read-only API của runtime.
6. Chỉ khi có bằng chứng cần thiết, yêu cầu **interactive session có phạm vi hẹp** theo quyền JIT và risk policy.
7. Nếu cần thay đổi trạng thái, xem xét dùng **day-2 action có hợp đồng**, không biến session debug thành kênh vận hành thường lệ.

Đây là **escalation ladder**, không phải hàng rào khiến điều tra sự cố bất khả thi. Trong một incident nghiêm trọng, quy trình có thể đi thẳng tới quyền khẩn cấp đã được phê duyệt từ trước; dù vậy vẫn phải giới hạn scope, audit và hậu kiểm.

### 1.3. Khi nào có thể biện minh cho interactive access?

Một đề xuất nên trả lời được:

- **Vấn đề nào chưa giải quyết?** Ví dụ cần xác định một điều kiện runtime mà telemetry hiện tại không ghi.
- **Vì sao cơ chế ít quyền hơn không đủ?** Đã thử những signal hoặc diagnostic nào; kết quả ra sao?
- **Cần thao tác gì?** Quan sát process state, chạy debugger được kiểm soát hay kiểm tra filesystem metadata?
- **Target cụ thể ở đâu?** Service ID, environment, deployment revision, instance và data classification.
- **Ai cần truy cập và trong bao lâu?** Danh tính, team/role, incident/change ID, TTL.
- **Khả năng thực tế là gì?** Process identity, network reachability, file permissions, possible write paths.
- **Nếu sai sẽ xảy ra gì?** Downtime, dữ liệu nhạy cảm lộ, thay đổi config trái GitOps, loss/duplicate work.
- **Ai giám sát và xử lý hậu quả?** Approver, on-call, owner của workload và platform.
- **Bằng chứng cần lưu?** Access grant, session events, audit, thay đổi phát sinh và kết quả điều tra.

Không chấp nhận lý do “vì nhanh hơn” làm căn cứ duy nhất để cấp shell production vĩnh viễn. Một lần được duyệt cũng không tạo tiền lệ cho quyền thường trực.

## 2. Ranh giới ownership, môi trường và dữ liệu

### 2.1. Service catalog là điểm vào, không phải chứng nhận quyền

Người dùng chọn **inventory-api/production** trên portal. Catalog có thể cho biết:

- Service ID, owner team, criticality, lifecycle và support boundary.
- Golden path/workload type, runtime adapter, deployment/cluster/namespace.
- Environment, region, data classification và compliance boundary.
- Current artifact digest/version, instance IDs, change/incident timeline.
- Alert/SLI, logs/traces/diagnostics, runbook và escalation.
- Existing access policies, session capabilities được hỗ trợ và owner phê duyệt.

**Catalog metadata có thể stale**. Trước khi tạo session, broker phải resolve resource từ nguồn có thẩm quyền, xác nhận resource binding tới service/environment/tenant và dùng ID cụ thể của runtime. Không dựa vào tên hiển thị hoặc một input namespace tự khai báo để mở production access.

### 2.2. Ai sở hữu cái gì?

| Đối tượng | Trách nhiệm điển hình | Không tự động được phép |
|---|---|---|
| Application/service owner | Code nghiệp vụ, trạng thái và runbook ứng dụng | Quản trị cluster hoặc truy cập dữ liệu của team khác |
| On-call được ủy quyền | Điều tra và giảm tác động sự cố trong phạm vi | Quyền vĩnh viễn hoặc bypass policy bảo mật |
| Platform/runtime owner | Broker, cluster controls, runtime capability, session support | Đọc toàn bộ dữ liệu khách hàng nếu không có quyền dữ liệu |
| Data/security owner | Quyền dữ liệu, bảo mật, audit, các trường hợp nhạy cảm | Tự sửa release nghiệp vụ ngoài quy trình |
| Incident commander/change approver | Điều phối quyền khẩn cấp và phê duyệt theo chính sách | Tự động có quyền shell hoặc đọc secrets |
| IAM/PAM owner | Danh tính, JIT, thu hồi quyền, policy lifecycle | Ra quyết định nghiệp vụ thay service owner |

Các vai trò có thể do cùng một người thực hiện trong tổ chức nhỏ, nhưng **trách nhiệm phê duyệt và quyền thực thi vẫn phải được thiết kế để tránh tự cấp quyền trái chính sách**.

### 2.3. Scope phiên là tập hợp nhiều chiều

Một request mở phiên nên ràng buộc:

~~~text
session_scope = {
  actor, team, role, approval_reference,
  service_id, environment, tenant, region,
  resource_id, runtime_instance_id,
  capability: observe | constrained_exec | interactive_shell | ...
  data_classification, network_policy_profile,
  requested_duration, incident_or_change_reference,
  recording_and_audit_policy
}
~~~

Đây là biểu diễn **khái niệm**, không phải token format hoặc policy language chuẩn. Một grant ghi “production access” mà thiếu target, capability và TTL quá rộng để làm cơ sở an toàn.

### 2.4. Tách quyền xem log, exec, attach và port-forward

Một principal có quyền xem logs không nên suy ra được exec. Một principal có quyền exec vào một pod cũng không nên tự động được port-forward tới mọi service nội bộ. Ví dụ:

| Permission ID minh họa | Năng lực | Rủi ro chính |
|---|---|---|
| **service.logs.read** | Truy vấn log theo service/environment | Dữ liệu nhạy cảm, query scope |
| **service.runtime.status.read** | Xem metadata, health, deployment | Metadata/owner/secret reference |
| **service.diagnostic.run** | Chạy check đã allowlist | Tác động probe, SSRF nếu thiết kế sai |
| **service.process.exec.constrained** | Chạy công cụ xác định trên instance được duyệt | Lệnh ngoài phạm vi, sai target |
| **service.process.shell.interactive** | Mở terminal tương tác có scope | Ghi/xóa, secret, networking, identity |
| **service.process.attach** | Attach vào luồng I/O/process | State và availability |
| **service.network.portforward** | Mở tunnel tới target/port được phê duyệt | Data exfiltration và mở đường admin access |
| **service.debug.ephemeral** | Tạo môi trường debugger tạm thời | Namespace/process view, privileges và cleanup |

Permission riêng không có nghĩa mọi runtime đều hỗ trợ. Với serverless hoặc managed services không có shell, IDP cần cung cấp **diagnostic đã quản lý**, không giả vờ có interactive access đồng nhất.

## 3. Mô hình đe dọa cho production interactive access

### 3.1. Những tài sản và đường rủi ro

Tài sản cần bảo vệ gồm: dữ liệu nghiệp vụ và khách hàng, token workload identity, secrets, config/release integrity, network access tới dependency, availability, audit trail và sự tin cậy vào chính sách nền tảng.

| Nguy cơ | Ví dụ hậu quả | Kiểm soát trọng tâm |
|---|---|---|
| **Excess privilege** | Developer dùng quyền cluster admin để vào workload ngoài team | Scoped access, least privilege, no standing admin |
| **Confused deputy** | Broker có quyền mạnh thực hiện target/command do user tự chọn | Typed intent, verified target, server-side authz |
| **Secret exposure** | Shell đọc env/volume chứa credential, debugger xem process memory | Isolate privileged paths, data policy, explicit high-risk approval |
| **Untracked mutation** | Sửa file/runtime trực tiếp rồi bị GitOps ghi đè hoặc gây drift | Prefer declarative actions; audit và detect mutations |
| **Session hijack** | Token/session URL bị sử dụng lại từ thiết bị khác | Short-lived scoped credentials, binding/revocation, strong auth |
| **Data exfiltration** | Copy data qua tunnel hoặc stdout của lệnh | Egress controls, output limits/inspection phù hợp, export policy |
| **Availability harm** | Debugger pause process, kill/restart hoặc làm cạn tài nguyên | Capacity guardrails, session limits, approval |
| **Lateral movement** | Từ container truy cập mạng/control plane rộng hơn ý định | Network segmentation, workload identity, minimal host privileges |
| **Audit gaps** | Biết có phiên nhưng không biết lệnh/side effect | Multi-layer audit, session events, detection and review |
| **Unrevoked access** | IAM role hoặc SSH key vẫn hiệu lực sau incident | TTL, live session termination, credential invalidation, verification |
| **Bypass via alternate path** | Người dùng không có nút portal nhưng vẫn gọi kube API/SSH trực tiếp | Enforcement at control plane, IAM, network boundaries |

**Không có một lớp kiểm soát đơn lẻ giải quyết tất cả.** Ví dụ session recording không chặn người dùng đọc secret trong bộ nhớ; Kubernetes RBAC không thể giới hạn lệnh cụ thể bên trong một exec; MFA không ngăn thao tác sai của principal đã đăng nhập.

### 3.2. Quyền trong container khác quyền trong cluster, nhưng vẫn nguy hiểm

Một session exec vào container có thể không có quyền root trên host hoặc Kubernetes admin. Tuy nhiên nó vẫn có thể:

- Đọc file/env/secret được mount cho tiến trình.
- Gửi request qua network identity và chính sách egress của workload.
- Truy cập service account token nếu token được mount và đủ quyền.
- Ghi những đường filesystem cho phép, hoặc ảnh hưởng file socket/process.
- Gây tải CPU/memory và ảnh hưởng đến instance production.

Bởi vậy **“chỉ vào container của service mình” không bảo đảm an toàn**. Thiết kế workload identity, secret delivery, container hardening, admission policy và network segmentation vẫn quan trọng. Với một số hệ thống nhạy cảm, chính sách có thể **cấm interactive shell production hoàn toàn**, thay bằng diagnostic hoặc isolated copy.

### 3.3. Kiểu truy cập và khả năng audit

| Khả năng | Cấp quyền dễ kiểm soát tới đâu? | Hạn chế audit thực tế |
|---|---|---|
| Read-only API được chuẩn hóa | Khá rõ theo resource/action | Cần bảo đảm log đầy đủ và data scope |
| Diagnostic action có schema | Có thể ràng buộc target/args và result | Không chứng minh mọi effect của probe nếu adapter sai |
| One-shot constrained command | Có thể giới hạn command/arguments nếu không dùng shell tự do | Side effects vẫn có thể phụ thuộc binary và runtime |
| Full interactive shell | Khó kiểm soát lệnh/đường file bằng IAM đơn thuần | TTY, binary I/O, command chaining, subshell làm transcript không đầy đủ |
| Attach/debugger | Khó hiểu toàn bộ tương tác với process | Runtime audit không tự ghi ngữ nghĩa thao tác |
| Port-forward/tunnel | Có thể giới hạn target/port và thời lượng | Lưu lượng bên trong tunnel có thể khó quan sát hoặc thuộc dữ liệu nhạy cảm |

Không hứa “record session = biết mọi hành động”. Tùy giao thức, TTY và công cụ, recording có thể ghi output nhưng không bao quát mọi side effect hoặc lượng dữ liệu đi qua tunnel. Cần kết hợp **control-plane audit, access logs, runtime/application telemetry, provider logs** và các biện pháp phòng ngừa, kèm những giới hạn đã công bố.

## 4. Thiết kế trải nghiệm JIT: quyền ngắn, phạm vi hẹp, mục tiêu rõ

### 4.1. Hành trình người dùng

~~~mermaid
flowchart TD
    Need["Developer / on-call cần điều tra production"] --> Alternatives["Portal gợi ý logs, traces, typed diagnostics, staging"]
    Alternatives --> Necessary{"Cần interactive access thật?"}
    Necessary -- "Không" --> Safe["Dùng self-service diagnostic và lưu evidence"]
    Necessary -- "Có" --> Request["Chọn service/env/instance, capability, lý do, TTL"]
    Request --> Validate["SSO/MFA, device policy, owner, risk, target resolution"]
    Validate --> Approve{"Policy + approval đạt?"}
    Approve -- "Không" --> Deny["Deny có lý do và escalation"]
    Approve -- "Có" --> Grant["Cấp JIT grant ngắn hạn, ràng buộc scope"]
    Grant --> Broker["Session broker mở phiên được kiểm soát"]
    Broker --> Monitor["Theo dõi thời lượng, hành vi bất thường, audit"]
    Monitor --> End["Đóng phiên / hết TTL / revoke"]
    End --> Verify["Kiểm tra quyền đã thu hồi, target state, audit và aftercare"]
~~~

Nút **“Request interactive access”** nên hiển thị trước khi mở: khả năng được cấp, quyền có thể dùng, dữ liệu nhạy cảm có thể xuất hiện, phạm vi session, thời hạn, approvals, session recording và trách nhiệm người truy cập.

### 4.2. JIT grant khác standing access

- **Standing access:** tồn tại lâu dài, mở rộng blast radius nếu thông tin đăng nhập bị lộ hoặc người dùng rời team.
- **Just-in-time access:** yêu cầu khi có nhu cầu, ràng buộc đúng target/role/capability và tự hết hạn.
- **Just-enough access:** dù JIT, vẫn phải hạn chế các hành động được phép theo khả năng runtime. Cấp quyền admin toàn cluster trong 15 phút vẫn là quyền rất mạnh.
- **Break-glass:** đường khẩn cấp khi luồng chuẩn không đáp ứng thời gian ứng cứu, có scope/audit/hậu kiểm mạnh hơn, không phải cách mặc định.

Quyền có thể được thực thi qua IAM/PAM, session broker, Kubernetes API authorization, SSH certificate hoặc các cơ chế tương đương. **Tùy runtime, một JWT hoặc approval record không tự tạo hiệu lực tại control plane**; broker cần tích hợp enforcement thật.

### 4.3. Input hợp đồng yêu cầu phiên

~~~yaml
# Platform AccessRequest minh họa; không phải Kubernetes CRD chuẩn.
apiVersion: platform.example/v1
kind: InteractiveAccessRequest
metadata:
  requestId: access-req-309
spec:
  serviceId: inventory-api
  environment: production
  target:
    kind: application-instance
    selectorRef: deployment/dep-502
  capability: constrained-process-debug
  purpose:
    category: incident-investigation
    incidentRef: INC-321
    explanation: "Inspect runtime state after non-invasive checks"
  requestedDurationMinutes: 20
  dataScope: operational-only
  restrictions:
    allowPortForward: false
    allowPrivilegeEscalation: false
    allowArbitraryHostAccess: false
  evidenceRefs:
    - diag/diag-441
    - trace/trace-159
~~~

Các cờ hạn chế trong request chỉ là **mong muốn/khai báo**. Không thể bảo đảm chặn port-forward hoặc privilege escalation bằng việc ghi hai trường boolean; các quyết định phải được chuyển thành policy ở IAM, broker, runtime, network và admission layers.

### 4.4. Quy tắc phê duyệt theo rủi ro

| Trường hợp | Mức rủi ro điển hình | Cách xử lý đề xuất |
|---|---|---|
| Xem logs redacted của service staging | Thấp tới trung bình | Standing scoped permission hoặc JIT nhẹ theo policy |
| Chạy managed diagnostic read-only trên production | Thấp/trung bình nếu đã chứng nhận | Policy-based grant, budget và audit |
| Constrained exec trên một instance production | Cao hơn | JIT, preflight, owner/on-call approval khi cần |
| Interactive shell production có thể truy cập secret | Cao | Hạn chế nghiêm, duyệt độc lập, thời hạn ngắn; có thể không hỗ trợ |
| Port-forward tới admin endpoint hoặc database | Cao | Không cấp qua shell chung; capability chuyên biệt hoặc từ chối |
| Debugger đọc memory hoặc pause tiến trình | Rất cao tùy dữ liệu/SLO | Review an toàn, maintenance/incident plan, có thể cấm |
| Host-level privileged debug hoặc cluster-admin | Rất cao | Quy trình SRE/security đặc biệt; không thuộc self-service mặc định |

Không đặt mọi request vào hàng chờ duyệt thủ công giống nhau. Một phép kiểm tra an toàn và có điều kiện có thể tự cấp quyền sau policy checks; quyền tương tác cao cần ít nhất một cơ chế phê duyệt theo rủi ro. Ngược lại, việc “ai cũng có thể tự duyệt quyền admin” làm mất ý nghĩa kiểm soát.

## 5. Session broker: cấp quyền, kết nối và thu hồi ở một cửa

### 5.1. Các thành phần chính

~~~mermaid
flowchart LR
    User["Developer / on-call"] --> Portal["IDP portal / CLI"]
    Portal --> Access["Access API + Request/Approval state"]
    Access --> ID["SSO, MFA, device posture"]
    Access --> Catalog["Catalog, owner, target resolver"]
    Access --> Policy["Policy engine / PAM / JIT"]
    Policy --> Broker["Session broker / controlled gateway"]
    Broker --> Runtime["Runtime API / bastion / debug adapter"]
    Runtime --> Target["Approved production target"]
    Broker --> Audit["Session events / audit pipeline"]
    Runtime --> Audit
    Audit --> Review["Security/on-call review + retention"]
    Access --> History["Grant history + incident link"]
    Audit --> History
~~~

**Session broker** là điểm truy cập được quản lý, không nhất thiết một sản phẩm cụ thể. Nó có thể:

- Xác thực danh tính người dùng và ngữ cảnh MFA/device policy phù hợp.
- Xác minh actor, approval, scope, runtime resource và các ràng buộc.
- Thiết lập credential/session **ngắn hạn**, không trả secret admin thô về trình duyệt.
- Mở kết nối tới đúng target qua adapter, không cho người dùng tự nhập host.
- Giới hạn thời lượng, số phiên và khả năng (nếu runtime thực thi được).
- Gắn session ID, actor, target, timestamps và policy decision vào audit.
- Ngắt session đang hoạt động khi revoke/hết hạn nếu cơ chế phía dưới hỗ trợ.
- Cung cấp trạng thái phiên, kết quả và đường báo lỗi có owner.

Không nên cho quyền admin thường trực phía sau broker rồi giả định broker là lớp bảo vệ duy nhất. **Đường truy cập trực tiếp ngoài broker phải được khóa hoặc kiểm soát ở IAM/network/runtime tương đương**.

### 5.2. Phân biệt control plane và data plane

**Control plane** của JIT: nhận request, xác thực, phê duyệt, tạo grant, ghi lịch sử và thu hồi.

**Session data plane:** luồng terminal/attach/port-forward giữa người dùng và target qua gateway hoặc API. Nó cần bảo vệ kênh, xử lý cắt kết nối, TTL, data classification và audit riêng.

Một request đã được APPROVED không đồng nghĩa session thực tế tồn tại hoặc được ràng buộc đúng target. Cần đo **grant issued → session opened → session ended → access revoked** như các mốc độc lập.

### 5.3. Kiểu credential và rủi ro của phiên

Mẫu ưu tiên:

- **Federated identity và credential thời hạn ngắn** hơn key tĩnh có thể chia sẻ.
- **Session-scoped authorization** theo user/service/environment/action, không tái sử dụng cho resource khác.
- **No raw credential distribution** tới client nếu broker có thể thiết lập phiên thay.
- **Strong authentication:** MFA/identity assurance theo chính sách, device posture khi phù hợp.
- **Session TTL và idle timeout:** cả khi browser mất kết nối phải có quy tắc ngắt/thu hồi.
- **Revocation:** kill active session, invalidate token/cert và xác minh role/binding đã hết hiệu lực.
- **Concurrency limits:** không cho quá nhiều phiên hoặc target cùng bị debug khi ảnh hưởng reliability.

Các cơ chế này khác nhau giữa Kubernetes exec, SSH và các managed services. Không hứa hỗ trợ tính năng mà API/runtime hiện tại không cung cấp.

### 5.4. Kiểm soát cô lập giữa nhiều team

Một access grant dành cho inventory-api không được trở thành quyền vào pricing-api vì chúng ở cùng cluster hoặc namespace. Nên:

1. Resolve target từ service catalog và resource inventory.
2. Kiểm tra ownership/team/tenant trên **resource ID thực**, không chỉ label do user tự viết.
3. Giới hạn credential/role và network policy ở cluster/namespace/resource phù hợp.
4. Với quyền native quá rộng, dùng **broker/adapter có enforcement bổ sung hoặc từ chối**.
5. Revalidate khi pod/container được recreate hoặc deployment thay version trong lúc chờ.
6. Ghi đủ target binding vào session history để điều tra các trường hợp resource thay đổi.

Một Role namespace trong Kubernetes không tự tạo isolation giữa hai service cùng namespace. Nếu target-level isolation không khả thi với cơ chế đang dùng, cần điều chỉnh kiến trúc namespace, policy hoặc hỗ trợ một diagnostic khác an toàn hơn.

## 6. Kubernetes: đọc trạng thái khác exec, attach, port-forward và debug

### 6.1. Các subresource có ý nghĩa khác nhau

Trong Kubernetes, API có nhiều subresource liên quan đến quá trình điều tra. Quyền với object Pod **không đồng nghĩa** quyền với các subresource tương tác:

| Resource / subresource | Năng lực thường gặp | Cảnh báo |
|---|---|---|
| **pods** với get/list/watch | Xem thông tin, trạng thái, tên container, Pod spec | Metadata vẫn có thể nhạy cảm; list cả namespace không phải luôn cần |
| **pods/log** với get | Đọc log container theo API | Log có thể lộ dữ liệu; quyền query khác redaction policy |
| **pods/exec** | Chạy tiến trình/lệnh trong container | Có thể thực thi tùy ý trong giới hạn process identity |
| **pods/attach** | Attach vào một tiến trình/container đang chạy | Có thể tương tác stdin/I/O, không phải chỉ đọc log |
| **pods/portforward** | Kết nối/tạo tunnel đến port của Pod | Mở đường tới nội bộ không qua lớp policy ứng dụng dự kiến |
| **pods/ephemeralcontainers** | Cập nhật tập ephemeral containers để debug, khi hỗ trợ | Có thể tăng khả năng quan sát process/network; policy image/privileges rất quan trọng |

**Lưu ý về HTTP verb và phiên bản client:** các thao tác tương tác có thể dùng những phương thức kết nối khác nhau tùy client và phiên bản Kubernetes. Một số tương ứng quyền tạo (create) trên subresource; không nên suy quyền từ chữ “get” hay “create” theo cảm giác. Hãy kiểm tra request và audit thực tế của client trong environment được hỗ trợ. Quyền RBAC phải theo **những API request thật sự được thực thi**, kèm chính sách bổ sung.

### 6.2. RBAC tối thiểu để quan sát, không cấp exec

Ví dụ một Role **minh họa** cho xem trạng thái Pod và log trong một namespace dành cho một team; đây không phải role hoàn chỉnh để chạy trên cụm có dữ liệu nhạy cảm:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: service-runtime-observer
  namespace: inventory-staging
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Role này **không cấp pods/exec, pods/attach, pods/portforward hoặc pods/ephemeralcontainers**. Tuy nhiên nó vẫn có thể cho phép đọc log của nhiều Pod trong namespace và xem metadata mà team không nên thấy nếu namespace dùng chung. Cần đảm bảo namespace isolation hoặc dùng query broker theo service với filter/authorization mạnh hơn. Ngoài ra, Role tự nó không cấp quyền: cần RoleBinding đúng subject. Mọi manifest thực phải được kiểm tra với kiến trúc RBAC, admission, network và chính sách dữ liệu của tổ chức.

Không cấp các quyền như **secrets get/list**, **impersonate** hoặc wildcard verbs/resources chỉ để xem log và status. Tránh gộp nhóm read-only và privileged debugging vào cùng Role mặc định.

### 6.3. Vì sao Kubernetes RBAC chưa đủ để kiểm soát shell?

RBAC có thể quyết định principal được gọi API resource/subresource với verb và namespace nào. Nó **không mặc nhiên giới hạn**:

- Command cụ thể được chạy trong exec.
- Nội dung stdin trong TTY hoặc các lệnh con phát sinh sau khi shell mở.
- Những file/secret mà user của process trong container có thể đọc.
- Mọi network destination mà workload identity có thể truy cập.
- Thời lượng phiên đang mở nếu runtime không tích hợp kiểm soát session.
- Số lượng byte đưa ra/vào, hành vi copy data trong kênh tương tác.
- Việc người dùng ghi file hoặc gây side effects qua một binary vốn được phép.

Đặc biệt, cơ chế giới hạn theo **resourceNames** của RBAC không thể được dùng làm giải pháp chung để mô tả command, image, pod selector hay scope động; hỗ trợ phụ thuộc API operation và tính khả thi của việc khóa đích. Đừng giả định một rule quyền namespace là đủ cô lập từng service. Nếu cần target-specific enforcement chặt hơn, hãy sử dụng broker, segregated namespaces, short-lived credentials, policy tại lớp runtime hoặc từ chối loại phiên không thể kiểm soát.

### 6.4. Những lớp kiểm soát bổ sung

Một mô hình phòng thủ nhiều lớp cho exec trên Pod production:

1. **Identity:** user SSO, MFA và JIT grant có subject cụ thể.
2. **Policy:** owner/service/environment, incident context, TTL, risk approval.
3. **Target resolution:** chỉ chọn Pod/container thuộc deployment/service đã được xác minh.
4. **Kubernetes authorization:** role/binding hoặc proxy authorization trong scope tối thiểu được hỗ trợ.
5. **Admission/runtime hardening:** Pod Security Standards/admission policy thích hợp, user không root khi khả thi, read-only filesystem, secret isolation, không có host privileges không cần.
6. **Network:** egress policy và quyền workload identity; không mặc định mọi Pod có thể gọi control plane hoặc metadata endpoints.
7. **Session:** gateway/broker đặt TTL, idle timeout, audit và termination.
8. **Aftercare:** xem runtime drift, sự kiện thay đổi, secret exposure risk và chủ sở hữu escalation.

Không có lớp nào bù hoàn toàn cho lớp khác. Một container được harden tốt vẫn có thể chứa dữ liệu ứng dụng nhạy cảm trong memory, trong khi một session có recording vẫn có thể làm service gián đoạn.

### 6.5. Exec, attach và port-forward không nên là một quyền

**Exec** tạo một tiến trình lệnh mới trong container. **Attach** nối vào I/O của tiến trình đang chạy. **Port-forward** thiết lập kênh dữ liệu giữa client và port nội bộ. Các chức năng này có failure modes khác nhau:

- Attach vào một tiến trình nhạy cảm có thể ảnh hưởng stdin, terminal hay hành vi.
- Port-forward tới database/admin port có thể làm vô hiệu kỳ vọng truy cập qua gateway/boundary của ứng dụng.
- Một debug process mới có thể tiêu tốn resource hoặc đọc cùng filesystem/network context.
- Log viewer thông thường không cần bất kỳ quyền nào ở trên.

Vì thế action catalog nên có **capability ID và approval policy riêng**, không coi một role “debugger” là tự động bao gồm tất cả khả năng. Một phiên được duyệt để xem thông tin process không được tự mở tunnel tới dependency khác.

### 6.6. Ephemeral debug containers: tiện nhưng không miễn trừ policy

Kubernetes có khái niệm **ephemeral containers** để hỗ trợ debug trong một số trường hợp khi container ứng dụng không có công cụ cần thiết. Đây không phải sandbox mặc định biệt lập và không được tự xem là “chỉ đọc”.

Trước khi cho tạo ephemeral debugger trên production:

- Image phải từ registry/phạm vi đã duyệt, có provenance và quét theo policy.
- Xác định user, capabilities, privilege escalation, namespaces, volumes, process access.
- Giới hạn resource impact và số phiên khi runtime hỗ trợ.
- Xác minh Pod, target container, admission/security policies và quyền tạo subresource.
- Ghi rõ việc debug có thể truy cập thông tin process/network và dữ liệu nhạy cảm.
- Ghi audit creator, image, Pod UID, thời điểm và mục đích.
- Hiểu cơ chế cleanup: không giả định có thể xóa mọi dấu vết ephemeral container khỏi Pod spec ngay khi đóng session.
- Không mở quyền tạo arbitrary privileged debugger dưới danh nghĩa hỗ trợ developer.

Nếu yêu cầu quan sát process có thể được thỏa mãn bằng **snapshot/tracing/metrics** từ agent được quản lý, cách đó thường có blast radius nhỏ hơn.

## 7. SSH, bastion, VM và managed services

### 7.1. Shell vào máy ảo cần cùng hợp đồng JIT

Với VM hoặc hệ điều hành không chạy Kubernetes, tương đương của interactive exec có thể là SSH hoặc remote management session. Các cơ chế tổ chức có thể dùng:

- SSO/federated identity thay key chia sẻ lâu dài.
- SSH certificate hoặc credential ngắn hạn theo policy.
- Bastion/session gateway được quản lý, không phơi SSH port trực tiếp ra Internet nếu không cần.
- Host identity và role có scope theo server/service, không mặc định sudo/root.
- Session TTL, audit và ngắt phiên khi grant bị thu hồi.
- Chính sách egress/firewall và phân quyền dữ liệu tại OS.
- Patch/hardening của host, monitoring cho hành vi rủi ro.

Một bastion với shared root account và một file private key chung **không tương đương truy cập theo danh tính cá nhân**. Nếu audit chỉ thấy người dùng generic, khả năng truy trách nhiệm và thu hồi theo người sẽ kém.

### 7.2. Production không phải môi trường cho interactive experimentation

Một kỹ sư muốn thử một command dài hoặc debugger nặng nên ưu tiên:

- Bản sao đã được làm sạch dữ liệu trong staging/sandbox.
- Canary hoặc representative workload có phạm vi được kiểm soát khi phù hợp.
- Reference service dùng cùng image/runtime profile.
- Diagnostic capture đã kiểm chứng không làm pause process.
- Hệ thống replay/test sử dụng dữ liệu tổng hợp, không tự sao chép customer payload.

Đưa một lệnh đã thử thành công trên staging lên production vẫn cần **đánh giá dữ liệu, tải và khác biệt cấu hình**. Một bản sao có dữ liệu thật phải được quản lý theo chính sách data handling, không mặc định an toàn vì ở staging.

### 7.3. Managed service và serverless có thể không cho shell

Trong nhiều managed services, người dùng không có quyền đăng nhập host hoặc attach process. Đây có thể là **giới hạn bảo mật có chủ đích**, không phải tính năng còn thiếu.

Nền tảng nên cung cấp:

- Provider-specific health/diagnostic API có permission rõ.
- Logs/traces/metrics gắn service/version và deployment.
- Cách tăng mức debug logging được giới hạn theo thời gian/dữ liệu.
- Snapshot hoặc support bundle đã làm sạch nếu policy cho phép.
- Quy trình escalation tới capability owner/provider support.
- Phương án thử trên bản sao/tài nguyên cô lập.

**Không ép tạo quyền SSH cho một managed database để “đồng nhất trải nghiệm”**. Sự thống nhất nên nằm ở **cách yêu cầu quyền, giải thích giới hạn, trả evidence và hỗ trợ**, không ở một giao thức truy cập duy nhất.

### 7.4. Port-forward và tunnel là quyền mạng, không phải công cụ vô hại

Port-forward có thể mở đường truy cập vào những endpoint vốn chỉ dùng trong cluster/private network. Nếu buộc phải hỗ trợ:

- Chỉ target đã đăng ký, port/protocol được allowlist và owner đúng.
- Cấp scope thời hạn ngắn theo actor/service/environment.
- Không cho người dùng thay target thành DB/admin UI ngoài hợp đồng.
- Dùng network segmentation, egress/ingress controls phù hợp.
- Ràng buộc session token với client/broker theo khả năng thực tế.
- Giới hạn concurrent sessions, bandwidth hoặc traffic khi cần.
- Audit session start/end, target, byte counts; xử lý nội dung lưu lượng theo chính sách dữ liệu.
- Khi hết hạn, terminate đường kết nối thực chứ không chỉ ẩn nút.

Đặc biệt, **recording terminal không quan sát đầy đủ nội dung giao thức đi qua tunnel**. Muốn kiểm soát data-plane cần chính sách và công cụ đúng tầng; không dựa vào transcript của CLI để phát hiện mọi truy cập dữ liệu.

## 8. Thiết kế phiên: trạng thái, thời hạn và thu hồi

### 8.1. Luồng trạng thái đầy đủ

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> DENIED: Sai scope / policy
    VALIDATING --> AWAITING_APPROVAL: Risk yêu cầu duyệt
    VALIDATING --> GRANTING: Đủ điều kiện tự duyệt
    AWAITING_APPROVAL --> GRANTING: Approved, revalidate
    AWAITING_APPROVAL --> DENIED: Rejected / expired
    GRANTING --> GRANTED: Credential / entitlement issued
    GRANTING --> GRANT_FAILED: Broker/IAM error
    GRANTED --> ACTIVE: Session opened on verified target
    GRANTED --> EXPIRED: Không sử dụng trong TTL
    ACTIVE --> CLOSING: User end / TTL / revoke
    ACTIVE --> INTERRUPTED: Network/broker failure
    INTERRUPTED --> CLOSING: Revoke, terminate or reconcile
    CLOSING --> CLOSED: Session ended and grant revoked
    CLOSING --> REVOCATION_PENDING: Could not verify revocation
    REVOCATION_PENDING --> CLOSED: Reconciled / verified
    DENIED --> [*]
    GRANT_FAILED --> [*]
    EXPIRED --> [*]
    CLOSED --> [*]
~~~

**Thành công của grant khác thành công của session.** Tương tự, **TTL hết** không tự chứng minh quyền đã hết hiệu lực nếu token, SSH key hoặc role binding vẫn tồn tại và phiên TCP/stream chưa bị ngắt. Cần có bước **revoke/terminate và verify**.

### 8.2. Phân biệt các loại timeout

- **Grant TTL:** thời gian quyền được phép bắt đầu phiên mới.
- **Session maximum duration:** thời gian tối đa một phiên đã mở được hoạt động.
- **Idle timeout:** ngắt khi không có tương tác nếu runtime hỗ trợ phát hiện phù hợp.
- **Approval TTL:** thời điểm phải xin xét duyệt lại nếu chưa sử dụng.
- **Credential expiration:** thời hạn token/cert thực tế được control plane công nhận.
- **Reauthorization interval:** trong phiên dài, có cần xác minh lại danh tính/quyền/incident không.

Những thời hạn này **không nên được xem là cùng một đồng hồ**. Ví dụ grant ngừng cho phiên mới sau 15 phút nhưng phiên đã thiết lập vẫn tiếp tục thêm một giờ nếu không có cơ chế termination. Vì vậy không thể chỉ đặt expiry timestamp trong database của portal rồi tuyên bố an toàn.

### 8.3. Thu hồi quyền phải có bằng chứng

Khi hết hạn hoặc user bị đổi role:

1. Không chấp nhận session mới theo grant cũ.
2. Ngắt phiên đang mở theo cơ chế adapter hỗ trợ.
3. Thu hồi hoặc vô hiệu hóa credential/JIT binding.
4. Kiểm tra control plane/runtime không còn quyền hiệu lực ngoài policy.
5. Ghi sự kiện revoke reason, timestamps, target và kết quả.
6. Nếu không xác minh được, đặt **REVOCATION_PENDING**, alert owner và xử lý theo runbook.

Không cần claim revoke tuyệt đối tức thì nếu hệ thống có propagation delay; phải công bố và theo dõi rủi ro này. Với credential đã được copy ra ngoài và thời hạn dài, không có bảo đảm thu hồi chỉ bằng cách đóng portal.

### 8.4. Revalidate khi target thay đổi

Giữa lúc request được duyệt và lúc phiên bắt đầu, Pod có thể bị recreate, deployment mới được phát hành hoặc service chuyển owner. Cần:

- Bind session với target resource identity/revision cụ thể khi phù hợp.
- Re-resolve/reauthorize trước khi tạo kết nối.
- Từ chối hoặc yêu cầu phê duyệt mới nếu target/environment/owner thay đổi có ý nghĩa.
- Không cho một session tự “follow” tới pod khác ngoài scope ban đầu.
- Ghi actual target ID khi bắt đầu và khi kết thúc phiên.

Một access request “inventory-api production” không nên trở thành quyền mở bất kỳ Pod nào có label inventory nếu label không đáng tin hoặc có thể bị giả mạo.

## 9. Session recording, audit và bảo vệ bằng chứng

### 9.1. Audit tối thiểu

Dù không thể record toàn bộ lệnh, tối thiểu phải có:

| Loại evidence | Nội dung cần có |
|---|---|
| **Request** | Request ID, actor/team, target/service/env, purpose, incident/change |
| **Identity** | Authentication context, role, MFA assurance, device policy result nếu dùng |
| **Policy** | Policy version, access decision, scope và lý do |
| **Approval** | Approver identity, thời điểm, TTL, giới hạn, người không được tự duyệt |
| **Grant** | Grant ID, capability, credential reference, thời hạn |
| **Connection** | Session ID, broker, runtime target, start/end, transport type |
| **Runtime audit** | Control-plane API calls và những tác động được theo dõi |
| **Recording** | Transcript/stream reference nếu được phép, integrity, redaction và retention |
| **Revocation** | Termination/credential revocation result, expiry, exceptions |
| **Aftercare** | Notes, findings, liên kết sự cố, follow-up/possible drift |

Audit phải đáng tin và giới hạn quyền sửa/xóa. Không chỉ lưu history trong một database do cùng người có shell production có thể sửa mà không có lớp bảo vệ khác.

### 9.2. Những gì transcript không chứng minh được

Một transcript terminal có thể ghi ký tự nhập và xuất trong phiên, nhưng:

- Command có thể gọi script hoặc tạo process con với side effects khó thấy.
- TTY/binary streams/interactive full-screen programs khiến parse transcript khó.
- Secrets có thể xuất hiện trong output, tạo **một nguồn dữ liệu nhạy cảm mới**.
- Kết nối mạng và port-forward không nhất thiết lộ payload trong transcript.
- Copy file có thể xảy ra qua đường phụ trợ khác ngoài terminal.
- Một số hoạt động qua direct API khi người dùng có quyền không đi qua broker.
- Audit có thể mất đoạn khi agent hoặc network lỗi.

Vì vậy **session recording là evidence bổ trợ, không phải sandbox hay cơ chế ngăn chặn**. Cần phòng ngừa bằng quyền, network, runtime controls và phát hiện side effects trên ứng dụng.

### 9.3. Bảo vệ recordings và dữ liệu cá nhân

Recordings có thể chứa source code, thông tin hệ thống, dữ liệu khách hàng và thông tin cá nhân của kỹ sư. Phải:

- Thông báo và công bố mục đích ghi lại phiên theo chính sách.
- Hạn chế ai được xem, tìm kiếm, export hoặc tải recording.
- Mã hóa khi lưu và truyền; quản lý retention, residency, xóa và legal hold.
- Lọc hoặc tránh lưu secrets và dữ liệu nhạy cảm ở mức có thể.
- Kiểm soát integrity/tamper evidence và access audit của chính recording.
- Không biến recordings thành công cụ giám sát hiệu suất cá nhân ngoài mục đích đã công bố.
- Có quy trình xử lý rò dữ liệu nếu transcript chứa secret bất ngờ.

Tránh tuyên bố có thể “redact 100%” bằng pattern matching. Nếu session có thể đọc credential thô, cách phòng ngừa chính là **giảm khả năng truy cập đó**, không chỉ cố che sau khi đã ghi.

### 9.4. Khi recording bị lỗi giữa phiên

Nên có một **policy quyết định trước**:

- Với session nhạy cảm đòi recording bắt buộc, không mở phiên nếu audit/recording chưa hoạt động.
- Nếu recording đứt giữa phiên, phát hiện và quyết định kết thúc an toàn theo cơ chế đã công bố, đồng thời alert.
- Với break-glass trong incident nghiêm trọng, có thể có phương án audit dự phòng nếu chính sách cho phép; không mặc định bỏ qua mọi ghi nhận.
- Sau sự kiện, reconcile session history, access grant và runtime audit; ghi rõ khoảng trống evidence.

Không che mất recording bằng một trạng thái “Completed” xanh. Chất lượng audit là một phần của support contract.

## 10. Break-glass cho sự cố khẩn cấp: một đường đặc biệt, không phải mặc định

### 10.1. Khi nào hợp lý?

Break-glass có thể phù hợp khi sự cố nghiêm trọng cần giảm tác động ngay mà luồng JIT/approval chuẩn không khả dụng hoặc không đáp ứng thời gian, theo quy tắc tổ chức. Nó **không dành cho**:

- Xem logs mà portal đã hỗ trợ.
- Bypass quota/cấm network tùy tiện.
- Tránh một approval chỉ vì developer không muốn giải thích lý do.
- Thử công nghệ hoặc câu lệnh chưa kiểm chứng trên production.
- Cấp quyền lâu dài cho một nhóm “trực đêm”.

### 10.2. Kiểm soát bắt buộc khi có break-glass

Một chương trình có trách nhiệm nên xác định:

1. **Eligibility:** vai trò được ủy quyền, incident class và các điều kiện.
2. **Identity assurance:** xác thực mạnh và account không dùng chung.
3. **Scope:** target/resource/capability hẹp nhất khả thi.
4. **Timebox:** TTL thấp, không tự gia hạn vô hạn; expiry và session termination.
5. **Justification:** incident ID, lý do và mục đích có thể review.
6. **Notifications:** thông báo tới owner/security/on-call theo chính sách.
7. **Audit:** access decision, session events, evidence/revocation.
8. **Post-use review:** ai làm gì, có side effects/drift không, quyền đã đóng chưa.
9. **Recovery:** xử lý nếu IAM/broker/control plane bị lỗi.
10. **Guardrails bất khả vượt:** chính sách dữ liệu và bảo mật không có quyền bỏ qua trừ khi quy định có một đường ngoại lệ hợp pháp.

Nếu tổ chức chọn một emergency account, cần quản lý credential cực kỳ chặt chẽ, cách cấp phát/thu hồi và audit identity người sử dụng; không biến mật khẩu chung thành phương pháp vận hành hằng ngày.

### 10.3. Self-service trong incident không đồng nghĩa zero approval

Có thể có những **recovery actions được phê duyệt trước** cho on-call: lấy support bundle đã làm sạch, xem advanced metrics, chạy debug check read-only hoặc rollback trong guardrail. Các action này có thể nhanh hơn và an toàn hơn shell.

Interactive access tác động cao vẫn có thể cần approval/monitoring độc lập, trừ đường khẩn cấp đã được quy định. **Tối ưu thời gian khôi phục** bằng cách xây các hành động có kiểu và bằng chứng, thay vì mặc định mở admin shell khi sự cố.

## 11. Hợp đồng self-service API cho tương tác production

### 11.1. Tách request, approval, grant và session

Một API không nên trả ngay cluster-admin kubeconfig hoặc SSH credential chỉ vì người dùng bấm “Mở terminal”. Cần phân biệt:

- **Access request:** mục đích, actor, target, capability và thời lượng.
- **Policy evaluation:** identity, risk, data classification, owner và các constraints.
- **Approval:** người duyệt được ủy quyền, scope và thời hạn gắn request.
- **Access grant:** quyền được cấp cho subject và target cụ thể, thường ngắn hạn.
- **Session:** kết nối thực đã mở, có start/heartbeat/end/termination.
- **Revocation verification:** đã chấm dứt kết nối và vô hiệu hóa quyền chưa?

Một grant được duyệt không đồng nghĩa session đã mở; session đã ngắt khỏi browser không đồng nghĩa credential hết hiệu lực.

### 11.2. Yêu cầu truy cập minh họa

~~~http
POST /platform/v1/interactive-access/requests
Content-Type: application/json

{
  "serviceId": "inventory-api",
  "environment": "production",
  "target": {
    "selectorRef": "deployment/dep-502",
    "containerRole": "application"
  },
  "capability": "constrained-process-debug",
  "requestedDurationMinutes": 20,
  "reason": {
    "category": "incident-investigation",
    "incidentRef": "INC-321",
    "summary": "Inspect runtime state not visible through approved diagnostics"
  },
  "evidenceRefs": ["diag/diag-441", "trace/trace-159"]
}

HTTP/1.1 202 Accepted
Location: /platform/v1/interactive-access/requests/access-req-309
Content-Type: application/json

{
  "requestId": "access-req-309",
  "state": "PENDING_EVALUATION",
  "statusUrl": "/platform/v1/interactive-access/requests/access-req-309"
}
~~~

Đây là **API giả định của IDP**, không phải endpoint chuẩn Kubernetes/SSH/Backstage. Phía server phải resolve target và xác minh quyền; không tin một host, namespace, role hay container do client tự chọn.

### 11.3. Kết quả xét policy/approval

~~~json
{
  "requestId": "access-req-309",
  "state": "AWAITING_APPROVAL",
  "resolvedTarget": {
    "serviceId": "inventory-api",
    "environment": "production",
    "workloadType": "http-service",
    "deploymentId": "dep-502",
    "resourceRevision": "rv-502"
  },
  "grantedCapabilityIfApproved": "constrained-process-debug",
  "effectiveRestrictions": {
    "maxDurationMinutes": 15,
    "allowPortForward": false,
    "allowHostAccess": false,
    "requiresRecording": true,
    "requiresSessionBroker": true
  },
  "approval": {
    "policy": "production-interactive-high-risk",
    "requiredApproverRole": "authorized-production-responder",
    "expiresAt": "2027-01-15T10:30:00Z"
  }
}
~~~

Các trường hạn chế trong JSON **không tự trở thành enforcement**; broker/IAM/runtime/network phải biến quyết định thành quyền thực. Approval cần chống chỉnh sửa/tái sử dụng, gắn actor, target, capability, tham số và TTL. Khi owner/deployment/policy thay đổi, cần revalidation hoặc approval mới.

### 11.4. Tạo session từ grant

Bước mở phiên nên:

1. Xác minh lại subject, MFA/device posture và grant chưa hết hạn.
2. Resolve và kiểm tra target revision thực tế.
3. Bảo đảm broker, audit/recording và runtime adapter sẵn sàng.
4. Cấp kết nối với credential ngắn hạn và scope theo grant.
5. Không trả credential có quyền cao vào browser/CLI nếu broker có thể giữ an toàn.
6. Giới hạn number of sessions, TTL, idle timeout và transport type.
7. Ghi session ID, actor, target, audit reference và thời điểm bắt đầu.

~~~http
POST /platform/v1/interactive-access/requests/access-req-309/sessions
Content-Type: application/json

{
  "requestedMode": "constrained-process-debug",
  "acknowledgedRestrictions": true
}

HTTP/1.1 201 Created
Location: /platform/v1/interactive-access/sessions/sess-781
Content-Type: application/json

{
  "sessionId": "sess-781",
  "state": "CONNECTING",
  "serviceId": "inventory-api",
  "environment": "production",
  "expiresAt": "2027-01-15T10:42:00Z",
  "connectionRef": "broker-session/sess-781",
  "auditRef": "audit/sess-781"
}
~~~

Nếu connectionRef được biểu diễn bằng signed URL hoặc token, đó là **credential nhạy cảm**: cần TLS, TTL, subject/session binding và chống replay khi khả thi. Không coi một URL đoán được như cơ chế authorization.

### 11.5. Kết thúc phiên và thu hồi

~~~http
POST /platform/v1/interactive-access/sessions/sess-781/terminate
Content-Type: application/json

{
  "reason": "Investigation completed"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/interactive-access/sessions/sess-781
~~~

**202 Accepted** chỉ là nhận yêu cầu chấm dứt, không phải đã đóng kết nối. Một trạng thái cuối có thể là CLOSED hoặc REVOCATION_PENDING. Không hiển thị thành công khi credential vẫn hoạt động.

~~~json
{
  "sessionId": "sess-781",
  "requestId": "access-req-309",
  "state": "CLOSED",
  "openedAt": "2027-01-15T10:27:00Z",
  "endedAt": "2027-01-15T10:38:00Z",
  "terminationReason": "USER_REQUEST",
  "accessGrantRevoked": true,
  "runtimeConnectionClosed": true,
  "auditEvidenceRef": "audit/sess-781",
  "targetStateReview": "PENDING"
}
~~~

History phải kiểm soát quyền đọc; không lưu plaintext credential trong response, transcript hoặc approval metadata.

## 12. Chính sách phòng thủ nhiều lớp và hành động được hỗ trợ

### 12.1. Quyết định cần thực thi ở nhiều thời điểm

| Giai đoạn | Kiểm tra | Rủi ro nếu bỏ |
|---|---|---|
| Request | Identity, team, service, data class, reason, capability | Sai scope hoặc tiết lộ metadata |
| Approval | Approver độc lập, target, TTL, policy version | Tự phê duyệt hoặc grant quá rộng |
| Grant | JIT credential/role bị giới hạn | Được quyền vượt intention |
| Session creation | Revalidate resource revision, actor, device, broker/audit readiness | Time-of-check/time-of-use race |
| During session | Runtime/egress controls, idle/max duration, monitoring | Session kéo dài và thao tác ngoài scope |
| Termination | Ngắt active session, revoke credential, verify | Quyền còn hiệu lực sau khi UI báo closed |
| Aftercare | Audit, incident link, drift/secret exposure review | Side effects không được phát hiện |

Mô hình policy khái niệm:

~~~text
decision = evaluate(
    verified_actor_identity,
    verified_team_and_role,
    identity_assurance_and_device_context,
    requested_capability,
    service_id_and_environment,
    resolved_runtime_target,
    data_classification_and_criticality,
    incident_or_change_reference,
    requested_duration,
    approval_and_policy_version,
    telemetry_and_audit_readiness
)
~~~

Không tin role, environment, incident severity hoặc resource ownership do client tự khai báo. Hệ có thẩm quyền phải xác nhận chúng.

### 12.2. Capability profiles tránh một quyền shell duy nhất

| Profile | Việc làm được | Enforcement cần chứng minh |
|---|---|---|
| **observability-read** | Logs/traces/metrics theo scope | Data redaction, query/auth scope |
| **runtime-diagnostic** | Health/config/dependency check có schema | Typed adapter, no arbitrary command |
| **process-snapshot** | Thu process metadata có giới hạn | Dữ liệu bộ nhớ, CPU/time budget, approval |
| **constrained-exec** | Chạy công cụ cố định với input kiểu | Broker kiểm soát binary/args; không cấp full exec ngoài đường này |
| **interactive-shell-jit** | Shell có khả năng thực tế rộng | Risk approval, hardened target, broker, audit/revocation |
| **network-tunnel-jit** | Kênh tới target/port được duyệt | Destination/port, traffic controls, TTL |
| **privileged-debug** | Truy cập sâu host/process namespaces | Quy trình platform/security đặc biệt |

**Một nhãn constrained-exec ở UI không biến Kubernetes pods/exec thành quyền chỉ chạy một command.** Nếu không thể enforce ở runtime hoặc broker, không nên cung cấp profile dưới tên đó.

### 12.3. Error codes hữu ích

| Code | Ý nghĩa |
|---|---|
| TARGET_NOT_FOUND | Không tìm được resource đúng service/environment |
| TARGET_CHANGED | Deployment/owner/revision đã thay sau approval |
| ACTION_UNSUPPORTED | Runtime/policy không hỗ trợ mode đó |
| APPROVAL_REQUIRED / APPROVAL_EXPIRED | Cần duyệt hoặc xin duyệt lại |
| ACCESS_DENIED | Actor không có quyền target/capability |
| IDENTITY_ASSURANCE_INSUFFICIENT | Cần MFA/device assurance phù hợp |
| AUDIT_UNAVAILABLE | Không thể mở session khi recording/audit bắt buộc đang lỗi |
| SESSION_LIMIT_EXCEEDED | Vượt số phiên/budget |
| BROKER_UNAVAILABLE | Không thiết lập được kênh được quản lý |
| REVOCATION_PENDING | Đã yêu cầu thu hồi nhưng chưa xác minh xong |

Không lộ internal hostnames, token hoặc logic policy nhạy cảm trong error messages. Mỗi lỗi nên có **đường xử lý hợp lệ** hoặc owner hỗ trợ.

### 12.4. Chặn đường vòng của broker

Kiểm kê mọi đường vào production: kubeconfig và Kubernetes API, SSH/VPN/bastion, cloud console, service-account tokens, CI/CD robot credentials, debug endpoints, port-forward, database admin consoles và emergency accounts. Khi người dùng có thể đi vòng qua broker, kiểm soát ở portal là không đủ.

Mỗi đường phải có **identity, scope, timebox, enforcement và audit tương đương**, hoặc được ngắt khi không còn hợp lệ. Tránh giữ các credential lâu dài không có owner/review.

### 12.5. Quyền debug không đồng nghĩa quyền thay đổi cấu hình

Nếu phiên điều tra cho thấy cấu hình sai, người dùng nên **ghi bằng chứng và chuyển sang day-2 action** như update config/GitOps, rollback release, rotate secret hoặc IAM request. Một interactive grant chỉ để quan sát không tự cấp quyền thực hiện thay đổi ngoài hợp đồng.

Khi thay đổi khẩn cấp trong phiên là điều không thể tránh và được policy cho phép, cần **incident ID, authorization rõ, audit của thay đổi, verification và reconciliation với source of truth**, không để Pod/VM bị chỉnh tay thành một trạng thái không thể lặp lại.

## 13. Case study: inventory-api lỗi production sau release

### 13.1. Diễn biến

Inventory-api thuộc team-inventory có lỗi HTTP 503 theo từng đợt. Logs/traces cho thấy một số connection pool checkouts kéo dài; metrics không đủ để phân biệt leak trong runtime và lỗi dependency.

Developer đề nghị “Mở terminal vào Pod production, xem trực tiếp rồi sửa”.

### 13.2. Lộ trình chẩn đoán trước khi cấp quyền

1. Catalog xác nhận owner, environment, deployment và artifact digest.
2. Developer xem metrics, trace, logs đã lọc theo deployment, request ID.
3. Chạy diagnostic được chứng nhận cho database connectivity và config diff.
4. Thử reproducing trên staging nếu dữ liệu/test phù hợp.
5. Nếu chưa đủ, dùng process snapshot có giới hạn và redaction trước.
6. Chỉ khi vẫn cần, request một interactive capability với incident ID và evidenceRefs.

Đội nền tảng không nên bắt người dùng mở shell khi một check có schema đã đủ; cũng không nên cấm một đường hỗ trợ hợp pháp mà không cung cấp escalation.

### 13.3. Luồng JIT được kiểm soát

| Giai đoạn | Hành động | Kết quả/bằng chứng |
|---|---|---|
| Request | Developer nêu reason, env, target, duration, diagnostic evidence | access request có identity và correlation |
| Policy | Xác minh owner/on-call, MFA, classification, risk | Policy decision và required approval |
| Approval | Người có thẩm quyền duyệt đúng scope | Audit approver, TTL và contract |
| Grant | Broker tạo credential ngắn, target đã resolve | Grant ID/expiry, credential không xuất raw |
| Session | Chỉ mode được duyệt, giới hạn thời gian, monitor/audit | Session ID, actual target, start/end |
| Result | Lưu findings đã làm sạch, link incident | Đủ evidence; không copy secret vào ticket |
| Aftercare | Terminate/revoke, check drift và quyền còn lại | CLOSED hoặc REVOCATION_PENDING trung thực |

### 13.4. Khi cần sửa cấu hình

Nếu xác định setting connection pool sai, dùng action cập nhật config qua **schema và GitOps/source of truth**, rồi verify rollout và SLI. Không sửa file trực tiếp trong Pod rồi rời phiên: thay đổi có thể mất sau recreate, gây drift hoặc thiếu audit change.

Khi production runtime không có shell hoặc policy cấm process memory access, trả **UNSUPPORTED_BY_RUNTIME/POLICY_DENIED**, gợi ý managed diagnostic, support bundle đã lọc hoặc phối hợp capability owner. Không hướng dẫn “tắt security” để vượt hợp đồng.

### 13.5. Outcome đúng nghĩa

Kết quả mong muốn của developer là **tìm nguyên nhân, sửa theo đường được hỗ trợ và khôi phục ứng dụng với bằng chứng**, không phải “đã vào được container”. Nếu triage hoàn tất mà không cần shell, đó thường là thành công của IDP.

## 14. Case study: notification-worker và truy cập vào tiến trình có trạng thái

### 14.1. Tại sao không áp nguyên cách debug HTTP API?

Một **notification-worker** nhận message từ queue, có thể giữ lease/offset hoặc đang thực hiện side effect trên một nhà cung cấp downstream. Developer thấy queue lag tăng và muốn attach debugger trực tiếp vào consumer.

Rủi ro không chỉ nằm ở quyền đọc tiến trình. Attach, pause, sửa memory hoặc restart sai thời điểm có thể:

- Làm message lease hết hạn và broker giao lại cùng message.
- Gây duplicate side effects khi downstream đã xử lý nhưng ack chưa hoàn tất.
- Kích hoạt rebalance của consumer group, làm lag tăng đột ngột.
- Bỏ dở tác vụ chưa checkpoint và cần recovery có kiểm soát.
- Làm retry/DLQ tăng hoặc gây tải tiếp lên dependency đang lỗi.
- Truy cập message payload nhạy cảm khi debugger xem memory.

Do đó, một capability interactive-shell được hỗ trợ cho HTTP API stateless **không tự động được hỗ trợ** cho queue worker. Support matrix phải xét runtime và semantics của workload.

### 14.2. Đường điều tra ít quyền nhất

1. Xem lag, processing rate, retry, DLQ, consumer group state và deployment timeline.
2. Lọc logs theo message correlation ID đã loại dữ liệu nhạy cảm.
3. Chạy queue health/consumer status checks qua capability adapter với quyền chỉ đọc.
4. Kiểm tra downstream latency, quyền consumer, config và resource saturation.
5. Dùng synthetic messages trong test queue hoặc sandbox khi cần tái hiện.
6. Nếu vẫn cần debug tương tác, xác định trước khả năng pause/drain/checkpoint và ngưỡng gián đoạn.
7. Nếu mục tiêu là retry/replay/purge hoặc restart consumer, chuyển sang **day-2 state-changing action** riêng.

### 14.3. Điều kiện bổ sung nếu phải tương tác

| Điều kiện | Lý do |
|---|---|
| Broker delivery và ack semantics được ghi rõ | Không suy rằng message được xử lý đúng một lần |
| Idempotency/transaction boundary được xác minh | Có đường xử lý duplicate side effects |
| Graceful drain và pause/resume được thử | Không làm cả consumer group dừng vô hạn |
| Queue lag/DLQ có monitor | Nhận ra debugger gây suy giảm |
| Session TTL và process limits | Không pause tiến trình tới khi hết lease quá lâu |
| Data classification trên message payload | Không expose dữ liệu khách hàng trong memory/transcript |
| Incident runbook và owner | Có người xử lý khi worker không resume được |
| Target/network scope hẹp | Không dùng worker identity quét service khác |
| Recovery path | Có khả năng resume/restart/replay hợp lệ khi thất bại |

**Đôi khi quyết định đúng là không cấp debugger trên production**. Một bản sao có dữ liệu giả và diagnostic có schema có thể mang lại bằng chứng đủ, giảm rủi ro cho xử lý giao dịch.

### 14.4. Dependency ownership là ranh giới độc lập

Team sở hữu notification-worker không tự có quyền vào database hoặc queue console với admin credential. Các thao tác **purge, replay, manual ack, sửa dữ liệu** có thể có side effects nghiệp vụ và cần approval, idempotency và audit riêng. Đừng biến session chẩn đoán thành kênh gián tiếp thực hiện chúng.

## 15. Kiểm thử production interactive access trước khi công bố Supported

Đường interactive access có nhiều tác động tiềm tàng; không thể chứng minh an toàn chỉ bằng việc một kỹ sư bấm “Connect” thành công trên staging. Phải kiểm thử **quyền, scope, runtime isolation, session lifecycle, kết quả audit và cách thất bại**.

### 15.1. Ma trận kiểm thử theo lớp

| Kiểm thử | Đường hợp lệ | Negative/failure case |
|---|---|---|
| **Identity** | User SSO/MFA, đúng role | Token hết hạn, MFA chưa đủ, user bị thu hồi |
| **Catalog/target** | Service/env/resource đã resolve | Team khác, tên trùng, Pod recreated |
| **Approval** | Người duyệt đúng vai trò và scope | Tự duyệt trái policy, approval reused hoặc expired |
| **Grant** | JIT theo actor/target/capability | Grant mở được resource khác hoặc tồn tại sau TTL |
| **Kubernetes authz** | Subresource đúng permission | Exec/attach/portforward ngoài allowlist |
| **Capability** | Constrained action thực sự constrained | Profile hạn chế nhưng shell vẫn tùy ý |
| **Network** | Chỉ route/port được duyệt | Tunnel tới dependency/admin endpoint khác |
| **Session lifecycle** | Connect, heartbeat, close, revoke | Browser disconnect, worker crash, orphaned session |
| **Timeouts** | TTL/idle/maximum duration được enforce | Session còn hoạt động sau expiry |
| **Recording/audit** | Sự kiện đầy đủ, bảo vệ dữ liệu | Recorder mất kết nối, audit gaps |
| **Data protection** | Không lộ dữ liệu ngoài scope | Synthetic secret trong file/env/recording |
| **Availability** | Debug không vi phạm guardrails | Pause process, memory/CPU spike |
| **Break-glass** | Incident scope và hậu kiểm | Không lý do, không TTL, scope rộng |
| **Aftercare** | Revoke và drift check | IAM binding còn hiệu lực, config đổi ngoài GitOps |

### 15.2. Bộ negative tests ưu tiên

1. User thuộc team-orders xin exec inventory-api production mà không có quyền → **DENIED** trước khi cấp grant.
2. Developer chỉ được đọc logs nhưng gọi trực tiếp pods/exec hoặc port-forward → runtime/control plane từ chối; frontend hiding không được xem là bảo vệ.
3. Request được duyệt cho staging sau đó đổi environment thành production → approval không còn hợp lệ.
4. Approval dành cho actor A bị actor B dùng lại qua request ID → không mở được phiên.
5. Deployment được recreate sau phê duyệt → target revision/UID mismatch, phải revalidate.
6. User xin constrained diagnostics nhưng đòi interactive shell hoặc privileged container → bị từ chối.
7. MFA/device context không đạt yêu cầu → phải xác thực theo luồng hợp lệ, không fallback quyền thấp an ninh.
8. Audit/recording bắt buộc bị ngắt → policy fail-closed hoặc phương án emergency đã công bố.
9. Port-forward tới target/port ngoài allowlist → không có data-plane connection.
10. Hai service cùng namespace: user của service A cố dùng Role để exec service B → phải phát hiện ranh giới bất khả thi và thay policy/kiến trúc.
11. Session còn mở khi JIT grant hết hạn → broker/adapter chấm dứt hoặc báo rủi ro nếu không thể.
12. Client browser mất kết nối → cleanup/TTL và thu hồi credential hoạt động.
13. Nhiều phiên đồng thời vượt giới hạn → rate/concurrency control thực thi.
14. Broker restart khi có phiên đang hoạt động → reconcile sessions, không để orphaned access.
15. Request ephemeral debug image không được duyệt → admission và image policy chặn.
16. Synthetic secret xuất hiện trong output → recording/export policy bảo vệ và test phát hiện rò rỉ.
17. Role bị thu hồi giữa phiên → ngắt session và ghi control-plane audit phù hợp.
18. Break-glass không có incident context hợp lệ → bị từ chối theo chính sách.
19. Thu hồi không xác minh được → **REVOCATION_PENDING**, alert owner; không báo CLOSED.
20. User sửa config qua debug session dù chỉ được duyệt quan sát → defense-in-depth, detection và follow-up phải phát hiện/hạn chế.
21. Approval bị thay TTL hoặc resource ở client → server kiểm tra request fingerprint.
22. Session token từ thiết bị/actor khác được sử dụng → policy ràng buộc token/chứng thực chặn theo khả năng thực tế.
23. Target chuyển owner trong lúc chờ approval → reauthorization trước khi grant.
24. Recorder ghi đoạn chứa nội dung nhạy cảm → xử lý retention/access và quy trình incident dữ liệu.

**Không thực hiện các thử nghiệm phá hoại, xâm nhập trái phép hoặc đọc dữ liệu thật trong production.** Dùng sandbox có ủy quyền, workload giả, synthetic credentials và fault injection được kiểm soát. Những trường hợp runtime không thể bảo đảm hạn chế capability cần **được ghi thành giới hạn hỗ trợ**, không che bằng một test xanh giả.

### 15.3. Thử chịu lỗi của hạ tầng truy cập

- Broker có thể khởi động lại khi nhiều session hoạt động mà không làm mất audit?
- Policy/approval service chậm có làm request bị timeout nhưng grant vẫn phát ra không?
- Session channel bị mất mạng có reconnect không; reconnect có yêu cầu lại quyền và kiểm tra TTL?
- IAM/role binding bị gỡ nhưng connection vẫn tồn tại: hệ có phát hiện và terminate không?
- Control plane không thể xác minh revoke: có alert/escalation và quy trình cô lập?
- Recording storage hết quota: hệ có mở phiên mới trái yêu cầu ghi lại không?
- Audit collector tới chậm/out-of-order: event correlation theo session ID có đúng không?
- Một debugger process tăng CPU/memory: hệ có giới hạn/quy trình dừng và bảo vệ availability?
- Khi broker lỗi trong incident, có con đường chẩn đoán ít quyền và escalation đáng tin không?

**Outcome của fault test** không chỉ là lỗi được xử lý, mà là **không mở rộng quyền, không tạo session vô chủ và không báo thu hồi thành công khi chưa có bằng chứng**.

### 15.4. Điều kiện Supported/GA

Trước khi đánh dấu năng lực là Supported cho production, nên yêu cầu:

1. User job và support scope rõ theo workload/runtime/environment.
2. Threat model, data classification và risk review đúng quy trình.
3. Identity, target resolution, policy/approval và IAM enforcement thực sự được thử.
4. JIT grant, active session termination và revocation verification có bằng chứng.
5. Audit/recording/retention được cấu hình và các giới hạn được công bố.
6. Negative tests cross-team, bypass, stale target, privilege escalation, audit failure.
7. Support owner, on-call, runbook và phương án khi broker/identity provider lỗi.
8. API contract/version, compatibility matrix, deprecation và đường migration.
9. Pilot với developer/on-call thật trong phạm vi được phép; phản hồi UX và an toàn.
10. Chỉ số theo dõi incident impact, number of sessions, access exceptions và revocation lag.

Một terminal chạy được trên staging **không đủ để tuyên bố interactive production access đã có cam kết hỗ trợ**.

## 16. Đánh giá khả năng tự phục vụ bằng kết quả người dùng và rủi ro

### 16.1. North-star không phải số lần mở shell

Nếu đội nền tảng báo cáo “500 production terminal sessions mỗi tháng”, con số này có thể là dấu hiệu **DX đang thiếu log/diagnostic tốt** chứ không phải thành công. Mục tiêu hợp lý hơn:

> Developer/on-call **xác định được nguyên nhân và khôi phục dịch vụ bằng đường được hỗ trợ**, với quyền tối thiểu, thời gian và tác động được kiểm soát, không cần cấp credential dài hạn hoặc truy cập ngoài phạm vi.

Không cần và không nên tối đa hóa interactive sessions. Một golden path có observability và diagnostic chuẩn có thể giúp **giảm nhu cầu shell**.

### 16.2. Chỉ số sản phẩm và an toàn

| Nhóm | Chỉ số | Cách dùng |
|---|---|---|
| **Task outcome** | Tỷ lệ triage jobs đạt evidence đủ để ra quyết định | Đo người dùng giải quyết được việc |
| **Self-service** | Tỷ lệ job xử lý không cần platform engineer thao tác thay | Giảm phụ thuộc thủ công |
| **Time to evidence** | Thời gian đến bằng chứng hữu ích theo incident/workload | Tìm UX bottleneck |
| **Escalation ladder** | Tỷ lệ job giải quyết bằng logs/diagnostics trước shell | Cải thiện công cụ ít quyền |
| **JIT hygiene** | Tỷ lệ quyền ngắn hạn vs standing privileged grants | Theo dõi phạm vi rủi ro |
| **Grant lifecycle** | Pending/approved/denied, session opening latency | Cải thiện policy/approval UX |
| **Revocation** | Thời gian từ close/expiry tới confirmed revoke | Đo rủi ro orphaned access |
| **Policy conformance** | Unauthorized access blocked, target mismatch, audit completeness | Đảm bảo guardrails hiệu lực |
| **Session reliability** | Connect success, broker errors, lost audit, orphan sessions | Vận hành công cụ truy cập |
| **Side effects** | Incident/drift/data exposure liên quan access | Rủi ro cần review ưu tiên |
| **Developer confidence** | Người dùng hiểu quyền, giới hạn và cách giải quyết không? | Nghiên cứu task/feedback |
| **Total support cost** | Công sức approval và hậu kiểm có giá trị so với giảm downtime? | Cân đối đầu tư sản phẩm |

**Không dùng số lần bị DENIED đơn thuần để đánh giá kém:** một denial đúng có thể bảo vệ dữ liệu. Cần phân loại vì sao bị chặn: chính sách bắt buộc, catalog sai owner, thiếu quyền hợp lệ, UX khó hiểu hoặc nhu cầu chưa được hỗ trợ.

### 16.3. Công thức đo theo user job

~~~text
self_service_triage_completion_rate =
  số triage jobs hợp lệ được developer tự thu evidence và hoàn tất DoD
  / số triage jobs hợp lệ đủ thời gian quan sát

interactive_escalation_rate =
  số triage jobs phải dùng production interactive session
  / số triage jobs hợp lệ đủ thời gian quan sát

confirmed_revocation_rate =
  số sessions đã có bằng chứng kết thúc connection và thu hồi quyền
  / số sessions tới hạn kết thúc trong cửa sổ quan sát

revocation_latency =
  thời điểm xác minh quyền đã thu hồi
  - thời điểm hết hạn / yêu cầu kết thúc theo định nghĩa
~~~

Không biến mỗi client retry thành một job, và không ép các job pending cuối kỳ vào nhóm thất bại. Những session không thể xác minh thu hồi phải xuất hiện thành **risk backlog**, không bị loại khỏi mẫu số để làm dashboard đẹp hơn.

### 16.4. Ví dụ dữ liệu giả định

Giả sử có 100 triage jobs production hợp lệ và đủ thời gian theo dõi, bao gồm:

| Cách hoàn tất hoặc tình trạng | Số job |
|---|---:|
| Tự hoàn tất qua logs/metrics/diagnostics không cần interactive access | 57 |
| Tự hoàn tất có dùng JIT interactive session đúng phạm vi | 13 |
| Hoàn tất nhưng cần platform/SRE làm thay | 18 |
| Chưa đạt outcome điều tra | 12 |
| **Tổng** | **100** |

Tỷ lệ hoàn tất triage là **88%**; tự phục vụ là **70%**. Interactive escalation trong ví dụ là **13%** trên tất cả jobs. Đây là dữ liệu minh họa; nó **không chứng minh** 88% incident đã khôi phục, vì outcome ở đây là khoanh vùng và thu evidence.

Nếu 13 phiên đã được mở nhưng chỉ 12 phiên có bằng chứng revoke, confirmed revocation rate là **12/13 ≈ 92,3%** trong cohort đó. Một phiên chưa xác minh cần điều tra, không thể tự xem là hết quyền vì đã hết giờ trên UI.

### 16.5. Cẩn trọng khi diễn giải

- **Incidents khác nhau:** sự cố dependency đơn giản và sự cố dữ liệu phức tạp cần thời gian khác.
- **Selection bias:** on-call giàu kinh nghiệm có thể được giao các sự cố khó nhất.
- **Metric gaming:** giảm shell sessions bằng cách tắt nút mà không cung cấp diagnostic làm MTTR tăng.
- **Missing audit:** không được coi “không có record” là “không ai truy cập”.
- **Incident severity:** phải phân cohort theo mức độ và data classification, không so thời gian trung bình vô điều kiện.
- **Privacy:** không dùng session recordings để chấm điểm cá nhân trái mục đích; phân tích theo job/team/cohort khi phù hợp.

Scorecard phải đặt **DX outcome và security/reliability guardrails cạnh nhau**. Tăng tốc triage nhưng tăng dữ liệu lộ hoặc làm production mất ổn định không phải cải tiến chấp nhận được.

## 17. Những anti-pattern thường gặp và cách thay thế

| Anti-pattern | Vì sao nguy hiểm hoặc kém trải nghiệm | Thiết kế tốt hơn |
|---|---|---|
| **Mọi developer có kubeconfig production** | Standing privileges, khó revoke và audit theo job | SSO/JIT qua broker, permission theo service/capability |
| **Một nhóm debug có cluster-admin** | Có thể tác động mọi tenant và control plane | Role tối thiểu, segregated scopes, privileged procedure riêng |
| **Chỉ ẩn nút Terminal trên portal** | API/SSH direct vẫn cho phép truy cập | Enforce tại IAM, Kubernetes/runtime, network và broker |
| **Read-only shell bằng nhãn UI** | Shell thực có thể đọc secret/ghi file/gọi mạng | Typed read-only diagnostics; không quảng bá sai quyền |
| **Một Role namespace dùng cho nhiều service nhạy cảm** | Có thể truy cập Pod khác cùng namespace | Tenant isolation, target enforcement hoặc thiết kế namespace lại |
| **Cấp exec đồng nghĩa cấp attach và port-forward** | Capabilities có tác động khác nhau | Phân permission/action và approval riêng |
| **Dùng chung root/SSH private key** | Không truy ra actor, khó thu hồi cá nhân | Federated/short-lived identities và audit |
| **JIT token hết hạn nhưng session vẫn hoạt động** | Quyền thật có thể tồn tại sau thời hạn | Active session terminate + confirmed revocation |
| **Approval reuse cho target mới** | Bỏ qua review rủi ro và quyền | Bind approval với actor/target/action/revision/TTL |
| **Khởi chạy vào Pod theo label user nhập** | Target spoofing, namespace/tenant confusion | Resolve UID/reference đáng tin và revalidate |
| **Bắt mọi người xin shell để xem log** | Tăng ticket và quyền không cần thiết | Catalog log viewer, typed diagnostics, runbook |
| **Port-forward được coi là chỉ đọc** | Có thể mở đường admin/data exfil | Destination/port scope, network controls, data-plane audit |
| **Ephemeral debug image tùy ý** | Bỏ qua provenance, privilege hardening, resource constraints | Approved image/profile và admission |
| **Recording được xem là sandbox** | Transcript không ngăn lệnh và không thấy mọi side effect | Prevention ở runtime/network/IAM + audit nhiều lớp |
| **Lưu raw recordings không giới hạn** | Sinh kho dữ liệu bí mật lớn khó quản lý | Retention, encryption, access control, redaction policy |
| **Gửi transcript thô vào ticket chung** | Lộ code, credential hoặc dữ liệu khách hàng | Link có quyền và metadata/evidence đã lọc |
| **Break-glass không incident/TTL** | Trở thành admin access thường trực | Scope, TTL, strong auth, alert và hậu kiểm |
| **Cấm mọi interactive access nhưng thiếu phương án chẩn đoán** | Developer tự tạo đường vòng, MTTR tăng | Escalation ladder, managed diagnostics và support |
| **Sửa config production trong shell** | Drift, mất thay đổi sau recreate, thiếu review | Self-service config/GitOps action có contract |
| **Đánh dấu CLOSED khi browser đóng** | Credential/runtime connection có thể còn | Revoke, terminate, verify và REVOCATION_PENDING |
| **Quyền service owner = quyền đọc mọi customer data** | Vượt data classification và privacy policy | Data authorization riêng, least privilege |
| **Đo số terminal sessions là thành công** | Khuyến khích dùng quyền mạnh thay vì giải quyết job | Task outcomes, safe diagnostics và revocation hygiene |
| **Fail-open khi audit/broker lỗi** | Mất kiểm soát đúng thời điểm cần nhất | Fail-closed theo policy hoặc emergency fallback đã thiết kế |
| **Một công cụ debug duy nhất cho mọi workload** | Bỏ qua state, broker semantics, managed services | Support matrix theo runtime/workload/capability |

### 17.1. “Không cho shell” chưa đủ nếu quyền đã tồn tại

Một đội nền tảng có thể ngừng cung cấp nút interactive access nhưng vẫn để mọi developer có token cluster-admin trước đó. Khi ấy sản phẩm **trông an toàn hơn** nhưng quyền thực tế không đổi. Việc triển khai cần inventory các credential/role/SSH keys/bastion access tồn tại, có owner, review và phương án loại bỏ đường thừa.

### 17.2. “Cho shell nhưng ghi lại mọi thứ” cũng chưa đủ

Recording giúp điều tra nhưng có thể tạo thêm nguồn dữ liệu nhạy cảm và không chặn side effects. Trước khi hỗ trợ shell, phải trả lời **quyền process, filesystem, network, data và host** trong session thực sự là gì. Nếu không thể giới hạn đủ, nên cung cấp managed diagnostics hoặc bản sao an toàn.

## 18. Lộ trình triển khai kiểm soát truy cập tương tác

### Giai đoạn 1 — Phát hiện nhu cầu và các đường truy cập đang tồn tại

1. Phỏng vấn developer/on-call về những lần phải vào production; xác định công việc họ thật sự cần.
2. Đọc incident tickets, logs và runbooks để tìm điểm thiếu observability/diagnostics.
3. Inventory các đường production access: Kubernetes, SSH, cloud console, IAM roles, CI credentials, port-forward, debug consoles.
4. Phân loại target, data classification, owner, runtime và các loại side effects có thể xảy ra.
5. Viết threat model, mô tả những hard constraints tổ chức không được bỏ qua.
6. Chọn một hoặc hai tình huống cần interactive access thật sự, còn lại ưu tiên self-service diagnostics.

**Đầu ra:** access inventory, phân loại user jobs và threat model với owner.

### Giai đoạn 2 — Định nghĩa contract, policy và hỗ trợ từng runtime

1. Thiết kế permission/action IDs cho read-only, diagnostic, constrained exec, full shell, attach, port-forward và privileged debug.
2. Ghi scope: actor, service/environment, target, data class, incident, TTL và device assurance.
3. Chọn JIT/PAM/SSO/broker pattern phù hợp từng runtime.
4. Xác định approval theo risk, separation of duties, break-glass và đường support.
5. Thiết kế API request/approval/grant/session/terminate và error taxonomy.
6. Chốt các giới hạn có thể enforcement thực: network, OS, Kubernetes RBAC, admission, credential scope.
7. Viết support matrix; công bố những capability không thể an toàn cung cấp.

**Đầu ra:** versioned access contract và policy có thể kiểm chứng.

### Giai đoạn 3 — Xây broker và kiểm thử ranh giới

1. Kết nối catalog/resource resolver với nguồn runtime đáng tin, dùng resource UID/revision khi phù hợp.
2. Tích hợp identity/MFA, grants ngắn hạn và approval records.
3. Xây session gateway, audit, recording nếu bắt buộc và session lifecycle.
4. Chặn hoặc kiểm soát những đường direct access bypass broker.
5. Thêm TTL, idle timeout, session limit, revoke/terminate và reconcile orphaned sessions.
6. Chạy negative/fault tests, thử stale target và policy changes.
7. Kiểm tra quyền data access và khả năng làm lộ secret qua process/debugger.
8. Tài liệu hóa runbook broker outage, audit failure và revocation pending.

**Đầu ra:** một đường access trên sandbox/staging được chứng minh cả success lẫn denial/revocation.

### Giai đoạn 4 — Pilot production theo rủi ro

1. Chọn cohort on-call, service và runtime đại diện, có monitoring/incident response.
2. Mở **một capability ít quyền nhất** trong support matrix, không bật full shell đồng loạt.
3. Kiểm chứng identity, approval, actual target, recording, TTL và revoke trên đường production được phép.
4. Thu phản hồi: user có hiểu quyền, giới hạn, sự khác biệt giữa logs và shell không?
5. Theo dõi denied requests, policy issues, session errors, orphaned grants và access-related incidents.
6. Rà soát data/privacy, support owner và khả năng chấm dứt session khi broker lỗi.
7. Chỉ mở thêm capabilities dựa trên bằng chứng nhu cầu và mức rủi ro chấp nhận được.

**Đầu ra:** quyết định Supported/Conditional/Preview hoặc Unsupported rõ ràng theo runtime/environment.

### Giai đoạn 5 — Cải tiến sản phẩm và giảm nhu cầu shell

1. Phân loại các phiên production theo lý do và evidence gaps, không dùng để chấm điểm cá nhân.
2. Biến các thao tác lặp lại thành logs/metrics/traces/typed diagnostics hoặc safe day-2 actions.
3. Đo time to evidence, self-service diagnosis và interactive escalation rate.
4. Loại bỏ credential/roles không dùng, quyền hết hạn nhưng chưa thu hồi và đường bypass cũ.
5. Version policy/API/adapter, công bố deprecation và migration khi behavior thay đổi.
6. Review break-glass, audit quality, recording retention, runtime isolation định kỳ.
7. Cập nhật golden path để service mới xuất phát với telemetry và runbook đủ tốt.

**Đầu ra:** IDP giúp on-call giải quyết được công việc **với ít quyền và ít thao tác trực tiếp vào production hơn**.

### 18.1. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Platform product owner** | Chọn nhu cầu, phạm vi sản phẩm, trade-off và đo outcome |
| **IAM/PAM owner** | Identity assurance, JIT grants, TTL và revocation |
| **Runtime/platform owner** | Broker/adapter, Kubernetes/SSH/cloud authz, audit, availability |
| **Service owner / developer** | Chứng minh nhu cầu, target, an toàn ứng dụng và kết quả điều tra |
| **On-call / incident commander** | Điều phối phiên trong incident, bảo vệ SLO và aftercare |
| **Security/data owner** | Risk review, policy về dữ liệu/secrets, break-glass và recording |
| **Compliance/privacy owner khi cần** | Retention, residency, audit access và mục đích dữ liệu |
| **SRE/support** | Runbook, troubleshooting, theo dõi broker và xử lý phiên chưa thu hồi |

Không nhất thiết là tám nhóm độc lập. Điều quan trọng là mỗi quyết định được **giao đúng owner** và không có lỗ hổng giữa người cấp quyền, người truy cập, người chịu trách nhiệm resource và người xử lý khi revoke thất bại.

## 19. Checklist đánh giá một đường interactive access

### 19.1. Nhu cầu và support scope

- [ ] Có user job cụ thể và bằng chứng vì sao logs/typed diagnostics chưa đủ.
- [ ] Đã phân loại cần constrained diagnostics, shell, attach, port-forward hay debugger.
- [ ] Non-goals và những trường hợp bị cấm được công bố.
- [ ] Service catalog ghi owner, environment, runtime type, version, sensitivity và support contacts.
- [ ] Target resource được resolve từ nguồn có thẩm quyền; không tin tên hay label client tùy chọn.
- [ ] Support matrix theo path/runtime/environment/capability rõ và có owner.
- [ ] Có cách điều tra an toàn thay thế khi interactive access không được hỗ trợ.

### 19.2. Xác thực, phân quyền, cấp và thu hồi

- [ ] Danh tính cá nhân được xác thực bằng SSO/MFA theo risk.
- [ ] Quyền xét actor, team, service, environment, data classification và capability.
- [ ] Access grant có TTL, approval và purpose/incident reference phù hợp.
- [ ] Không cấp standing cluster admin hoặc shared root credentials mặc định.
- [ ] Approval không thể tái sử dụng cho actor/target/action khác.
- [ ] Có revalidation khi target/owner/revision đổi trước khi mở phiên.
- [ ] Broker/gateway thực sự enforce scope, không chỉ một nhãn trong UI.
- [ ] Direct kube API/SSH/cloud console paths được kiểm soát tương đương.
- [ ] Quyền exec, attach và port-forward được phân tách.
- [ ] Session maximum duration và idle timeout được thực thi khi hỗ trợ.
- [ ] Có active session termination và credential revocation verification.
- [ ] Nếu không xác minh được revoke, không báo CLOSED giả; có owner/escalation.

### 19.3. Runtime, dữ liệu và sự ổn định

- [ ] Đã đánh giá process identity, root/privilege escalation, mount và secret access.
- [ ] Runtime/network egress có scope phù hợp; không mở admin endpoints ngoài hợp đồng.
- [ ] Ephemeral debugger image/provenance/privileges được quản lý nếu dùng.
- [ ] Có resource/session budgets và giới hạn tác động tới workload.
- [ ] Data classification áp dụng cho terminal output, memory, recording và export.
- [ ] Không dựa vào recording như cơ chế ngăn side effects.
- [ ] Có phương án nếu audit/recording bắt buộc không hoạt động.
- [ ] Runtime không hỗ trợ interactive access được mô tả rõ thay vì tạo đường vòng.
- [ ] Có runbook khi debug gây pause, restart, lag hoặc hiện tượng drift.

### 19.4. Audit, kiểm thử và vận hành

- [ ] Log access request, identity, policy/approval, grant, session, terminate, revoke và aftercare.
- [ ] Audit/recordings có quyền truy cập, retention, integrity và privacy policy.
- [ ] Có negative tests cho cross-team, stale target, privilege and session bypass.
- [ ] Có fault tests cho broker crash, mất mạng, mất audit và revoke pending.
- [ ] Hợp đồng API và state machine có error codes rõ.
- [ ] Có support owner/on-call cho broker và runbook xử lý sự cố cấp quyền.
- [ ] Có phương án review break-glass và quyền chưa thu hồi.
- [ ] Có KPI triage completion, escalation, revocation latency và safety incidents.
- [ ] STEP QA chuyên môn sẽ đánh giá tính đúng/kịch bản; bài này chỉ mô tả khung thiết kế.

## 20. Bài tập thực hành

### Bài tập A — Đánh giá yêu cầu shell production

Developer của **inventory-api** báo lỗi HTTP 503, yêu cầu kubeconfig production với cluster-admin trong 24 giờ để “debug cho tiện”.

Hãy đề xuất:

1. Những câu hỏi job-to-be-done và evidence cần thu trước.
2. Escalation ladder từ logs/traces/diagnostics tới interactive access.
3. AccessRequest hợp lệ: subject, service, environment, target, capability, duration, incident và approval.
4. Các quyền tuyệt đối không nên cấp cùng quyền đọc logs.
5. Cách revalidate nếu deployment được recreate sau approval.
6. Cách đóng phiên, thu hồi JIT grant và xác minh không còn quyền.
7. Ba trường hợp bị từ chối và đường hỗ trợ thích hợp.

**Tiêu chí đạt:** giải quyết nhu cầu triage mà không cấp cluster-admin thường trực hoặc quyền vượt phạm vi service.

### Bài tập B — Kubernetes RBAC không phải command policy

Một nhóm được cấp quyền đọc Pod và logs ở namespace inventory-staging. Họ muốn chạy một command chẩn đoán trong container. Hãy:

- Phân biệt pods, pods/log, pods/exec, pods/attach và pods/portforward.
- Giải thích vì sao role đọc logs không nên tự bao gồm exec.
- Nêu khả năng và hạn chế của native RBAC khi cần giới hạn command cụ thể.
- Đề xuất typed diagnostic action có output schema và timeout nếu có thể thay shell.
- Trình bày một rủi ro khi namespace chứa Pod của nhiều service.
- Mô tả kiểm thử denial khi caller dùng Kubernetes API trực tiếp ngoài portal.
- Giải thích vì sao ephemeral debugger không mặc nhiên an toàn chỉ vì tạm thời.

### Bài tập C — Thiết kế JIT broker và lifecycle

Dùng một kiến trúc có portal, catalog, policy engine, broker, Kubernetes API và audit store. Thiết kế:

1. State machine từ REQUESTED tới CLOSED hoặc REVOCATION_PENDING.
2. Hợp đồng request/approval/grant/session gắn actor và target cụ thể.
3. Grant TTL, session duration, idle timeout và revocation handling.
4. Một flow khi user bị thu hồi role giữa phiên.
5. Một flow khi browser mất mạng nhưng session còn sống.
6. Cách bảo vệ recording và trường hợp audit đứt giữa session.
7. Tối thiểu sáu negative/fault tests chứng minh broker không để orphaned privileged access.

**Tiêu chí đạt:** thời hạn trong portal phải trùng với khả năng chấm dứt và xác minh **quyền thực**.

### Bài tập D — Debug queue worker có state

Notification-worker có queue lag tăng và đang xử lý message liên quan giao dịch. Một on-call muốn attach debugger vào mọi consumer production để xem trạng thái.

Hãy viết một bản đánh giá:

- Những signal log/metric/trace/queue health nào cần xem trước?
- Phép read-only diagnostic nào thay thế được debugger?
- Pause/attach gây rủi ro gì với lease, ack, retry, duplicate side effects và DLQ?
- Khi nào phải cấm hoặc hoãn debugger?
- Nếu cho phép một phiên hạn chế, cần những runbook/owner/monitor nào?
- Vì sao quyền debug worker không cho phép purge/replay queue?
- Điều gì là DoD của cuộc điều tra, khác việc session mở thành công?

### Bài tập E — Sửa số liệu và phát hiện lỗ hổng JIT

Một hệ thống có 100 triage jobs production: 57 hoàn tất không cần interactive session, 13 tự hoàn tất với JIT session, 18 cần platform operator thao tác thay, 12 chưa hoàn tất. Trong 13 session, chỉ 12 có bằng chứng thu hồi quyền.

Hãy:

1. Tính triage completion rate và self-service completion rate.
2. Tính interactive escalation rate trên toàn bộ jobs.
3. Tính confirmed revocation rate và nêu tại sao một phiên còn thiếu là vấn đề.
4. Giải thích vì sao “13/13 session UI đã đóng” không chứng minh an toàn.
5. Đề xuất workflow xử lý REVOCATION_PENDING và chủ sở hữu.
6. Chọn hai cải tiến observability có thể giảm nhu cầu shell trong kỳ sau.
7. Đặt một security guardrail không thể bị bỏ qua để cải thiện KPI thời gian.

*Gợi ý:* 88/100 = **88%** triage completion; (57+13)/100 = **70%** self-service; 13/100 = **13%** interactive escalation; 12/13 ≈ **92,3%** confirmed revocation trong nhóm session này. Đây là dữ liệu giả định, không phải kết quả vận hành thực.

### Câu hỏi tự kiểm tra

1. Vì sao “read-only shell” không tự bảo đảm chỉ đọc?
2. Khi nào nên dùng telemetry hoặc typed diagnostic thay vì interactive shell?
3. Service catalog giúp chọn resource, nhưng vì sao không đủ để cấp quyền?
4. Những capability nào cần tách khỏi pods/log trong Kubernetes?
5. Vì sao native RBAC không phải công cụ allowlist command bên trong shell?
6. Port-forward có thể gây rủi ro gì dù không thay manifest?
7. Ephemeral debugger có thể tiếp cận process/secret qua đường nào theo runtime?
8. JIT grant TTL, session TTL, idle timeout và credential expiry khác nhau thế nào?
9. Tại sao closing browser không chứng minh phiên và credential đã bị thu hồi?
10. Approval đã duyệt có được dùng cho Pod khác khi deployment recreate không?
11. Session recording có những điểm mù nào?
12. Vì sao bản recording cũng là dữ liệu cần bảo vệ nghiêm ngặt?
13. Khi nào break-glass được dùng, ai có trách nhiệm hậu kiểm?
14. Vì sao một debug session không tự cho quyền thay config production?
15. Làm sao tránh cấp quyền team khác khi nhiều service chia namespace?
16. On-call phải làm gì nếu broker không xác minh được revocation?
17. Một diagnostic kết luận INCONCLUSIVE có ích hơn PASS giả ở điểm nào?
18. Tại sao giảm số terminal sessions bằng cách tắt nút chưa chắc cải thiện DX?
19. Làm sao đo triage completion mà không giám sát hiệu suất cá nhân?
20. Điều kiện nào cần đạt trước khi gọi interactive capability là Supported?

**Tiêu chí hoàn thành:** thiết kế phải nối **developer job → evidence/alternative → actor và target được xác minh → permission/grant JIT → phiên có giới hạn → audit → confirmed revoke → kết quả điều tra**, có guardrails cho dữ liệu và availability.

## Kết luận

**Kiểm soát truy cập tương tác vào tiến trình hoặc môi trường sản xuất** là bài toán bảo mật, vận hành và trải nghiệm nhà phát triển cùng lúc. Một IDP coi developer là người dùng sản phẩm sẽ không bắt họ xin quyền admin chỉ để đọc log; nhưng cũng không biến terminal production thành nút tự phục vụ không giới hạn.

Con đường tốt bắt đầu từ **service catalog, logs, traces và diagnostics có kiểu**. Khi cần tương tác sâu, platform phải cấp quyền đúng người, đúng service/environment, đúng khả năng, đúng thời hạn; dùng SSO/MFA, JIT, policy theo rủi ro, session broker, runtime/network controls và audit. Các khả năng như **Kubernetes exec/attach, port-forward, SSH hoặc ephemeral debugger có giới hạn và side effects khác nhau**, nên không gom thành một quyền “debug” duy nhất. **Đóng giao diện không đồng nghĩa thu hồi quyền**; phải xác minh active session đã kết thúc và credential thực đã mất hiệu lực.

Giá trị cuối cùng không nằm ở số phiên shell được mở, mà ở việc developer/on-call **tự thu được bằng chứng, khôi phục hoặc đưa ra bước xử lý có trách nhiệm, giảm thời gian sự cố mà vẫn bảo vệ dữ liệu và tính toàn vẹn production**. Đo đúng kết quả và liên tục chuyển các nhu cầu lặp lại thành hành động chẩn đoán an toàn là cách IDP trưởng thành như một sản phẩm nội bộ.





