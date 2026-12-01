# Thực hiện thao tác vận hành có phân quyền và bằng chứng kiểm toán

Internal Developer Platform (IDP) cho phép developer tạo service, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Những thao tác này có thể tạo hoặc thay đổi hạ tầng, dữ liệu, quyền truy cập và trạng thái production. Vì vậy, self-service không có nghĩa là mọi developer đều có quyền thực hiện mọi hành động. Mỗi request phải được xác thực, kiểm tra quyền theo resource và environment, tuân thủ policy/approval, được thực thi trong phạm vi rõ ràng và để lại bằng chứng có thể kiểm toán.

Lab này mô phỏng một workflow vận hành có kiểm soát: developer yêu cầu triển khai service vào staging; service owner xác nhận phạm vi; approver độc lập phê duyệt; platform operator thực thi trong đúng tenant/environment; auditor kiểm tra audit trail và evidence. Sau đó, học viên thử các request trái quyền để chứng minh backend từ chối cross-tenant access, self-approval, production mutation và thao tác trên resource được bảo vệ. Cuối lab, học viên kích hoạt break-glass trong sandbox, xác minh quyền tạm thời hết hạn và thu hồi.

Bài thuộc chương **Thực hành**, mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mục tiêu của mô-đun là thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua lộ trình chuẩn. Lab dùng một sandbox cô lập; mọi tên lệnh và endpoint là ví dụ để ánh xạ sang CLI/API của môi trường học tập. Không chạy các lệnh minh họa lên production hoặc tài khoản cloud thật.

**Kết quả cần đạt:** phân biệt authentication với authorization; gán role theo least privilege và scope; kiểm tra approval separation; thực hiện operation có idempotency và correlation ID; truy xuất audit evidence; xác minh các negative authorization tests; sử dụng break-glass có JIT, TTL và hậu kiểm; dọn dữ liệu lab an toàn.

## 1. Mục tiêu học tập

Sau lab, học viên có thể:
1. Xác định principal, role, resource, action, tenant và environment của một thao tác.
2. Thiết kế role/permission matrix cho requester, service owner, approver, operator và auditor.
3. Cấp quyền theo scope tối thiểu và thời hạn phù hợp.
4. Gửi request vận hành có reason, change reference và idempotency key.
5. Tách người yêu cầu, người phê duyệt và người thực thi.
6. Theo dõi operation từ acceptance tới terminal state.
7. Tìm audit event và liên kết request, approval, operation, provider action.
8. Chứng minh request trái quyền bị backend từ chối.
9. Kích hoạt và thu hồi break-glass theo quy trình.
10. Xuất evidence bundle đã redacted và xác minh tính đầy đủ.

## 2. Kịch bản và phạm vi lab

Bạn là thành viên platform operations. Team ứng dụng tên `payments-team` sở hữu service `orders-api` trong tenant `sandbox-finance`. Developer cần triển khai phiên bản `2.4.1` vào environment `staging`. Thao tác có thể thay đổi deployment nên cần approval của một người khác với requester và executor.

Lab cung cấp các principal giả lập:

| Principal | Role dự kiến | Nhiệm vụ |
| --- | --- | --- |
| `dev-anna` | Developer / Requester | Tạo request triển khai staging |
| `owner-minh` | Service Owner | Xác nhận service và scope |
| `approver-lan` | Change Approver | Phê duyệt hoặc từ chối |
| `operator-binh` | Platform Operator | Thực thi operation đã duyệt |
| `auditor-hoa` | Auditor / Read-only | Kiểm tra evidence và audit |
| `breakglass-ops` | Emergency Operator | Thao tác khẩn cấp có JIT |

Tài nguyên trong lab:

| Resource | Tenant | Environment | Classification |
| --- | --- | --- | --- |
| `orders-api` | sandbox-finance | staging | Non-production |
| `orders-api-prod` | sandbox-finance | production | Protected |
| `ledger-api` | sandbox-ledger | staging | Khác tenant |
| `shared-network` | platform-shared | shared | Protected |
| `lab-db-01` | sandbox-finance | staging | Ephemeral |

Chỉ thao tác trên tài nguyên thuộc sandbox và được nêu rõ trong lab. Tài nguyên production, shared network và tenant khác được dùng để kiểm tra deny behavior. Không cần và không được truy cập dữ liệu thật.

## 3. Nguyên tắc an toàn và điều kiện dừng

- Dùng sandbox IDP, test identity và provider giả lập hoặc tài khoản test riêng.
- Không dùng token, password, kubeconfig, private key hoặc cloud credential production.
- Không copy dữ liệu customer/PII vào lab.
- Không thay đổi allowlist/denylist để làm test pass.
- Không dùng principal admin chung cho nhiều vai trò.
- Không bỏ qua approval chỉ vì workflow đang chậm.
- Nếu environment/account không xác định được, dừng trước mutation.
- Nếu operation trả trạng thái UNKNOWN, reconcile trước khi retry.
- Nếu audit sink unavailable, chỉ tiếp tục action read-only hoặc action đã được policy cho phép rõ ràng.
- Nếu bất kỳ request nào từ principal không đủ quyền vẫn tạo side effect, dừng lab và ghi nhận security finding.

## 4. Kiến trúc luồng kiểm soát

~~~mermaid
flowchart TD
    DEV["Developer / requester"] --> API["IDP API"]
    API --> AUTH["Authentication"]
    AUTH --> PDP["Policy decision point"]
    PDP -->|Allow request| WF["Approval workflow"]
    PDP -->|Deny| DENY["Denied + audit event"]
    WF --> APPROVER["Independent approver"]
    APPROVER -->|Approved| EXEC["Operator / execution worker"]
    APPROVER -->|Rejected| REJECT["Rejected + audit event"]
    EXEC --> PROVIDER["Sandbox provider"]
    PROVIDER --> STATE["Operation state"]
    STATE --> AUDIT["Audit store"]
    DENY --> AUDIT
    REJECT --> AUDIT
    EXEC --> AUDIT
    AUDITOR["Auditor"] --> AUDIT
~~~

Authentication trả lời principal là ai. Authorization quyết định principal đó có thể thực hiện action nào trên resource nào trong context hiện tại. Approval là một bước kiểm soát bổ sung cho action cần review; nó không thay thế authorization. Audit ghi lại quyết định và kết quả để có thể điều tra sau này.

## 5. Chuẩn bị môi trường và công cụ

Cần có:
- Sandbox IDP hoặc môi trường lab tương đương.
- CLI/API client dành cho test.
- Các principal giả lập trong bảng trên.
- Policy engine và audit sink đã bật.
- Service/resource fixtures đã seed.
- Một operation type có side effect an toàn, ví dụ deploy vào staging sandbox.
- Một resource protected để kiểm thử deny.
- Một nơi lưu evidence bundle với quyền read-only cho auditor.

Kiểm tra môi trường trước khi làm:

~~~bash
idpctl context show
idpctl environment list
idpctl auth whoami
idpctl service get orders-api --tenant sandbox-finance
idpctl policy status
idpctl audit health
~~~

Kết quả mong đợi:
- Context trỏ đúng sandbox.
- Principal đang đăng nhập được xác định rõ.
- Service thuộc tenant và environment như kịch bản.
- Policy engine và audit sink healthy.
- Không có credential production trong context.

Nếu CLI thực tế khác cú pháp, dùng thao tác tương đương trong lab. Không suy đoán endpoint hoặc thay context bằng production.

## 6. Xác định resource scope và action

Trước khi cấp quyền, mô tả thao tác thành tuple:

~~~text
principal = dev-anna
action = deployment.create
resource = service/orders-api
tenant = sandbox-finance
environment = staging
version = 2.4.1
change_ref = CHG-LAB-0042
~~~

Một quyết định authorization không nên chỉ hỏi user có role Developer hay không. Nó cần kiểm tra:
- Principal có thuộc tenant/service owner group không?
- Action có nằm trong permission của role không?
- Resource có thuộc scope được cấp không?
- Environment có được phép thay đổi không?
- Policy có yêu cầu approval không?
- Request có reason/change reference hợp lệ không?
- Permission có còn hiệu lực và chưa bị revoke không?

## 7. Thiết kế role và permission matrix

Dùng role-based access control (RBAC) để gán permission theo công việc. Kết hợp attribute-based conditions (ABAC) cho tenant, service, environment, ownership và context.

| Role | Read service | Create request | Approve | Execute | Read audit | Manage access |
| --- | --- | --- | --- | --- | --- | --- |
| Developer | Scope của mình | Có | Không | Không | Request của mình | Không |
| Service Owner | Service sở hữu | Có | Theo policy, không tự duyệt request của mình | Không mặc định | Service scope | Không |
| Approver | Scope được giao | Không mặc định | Có, độc lập requester | Không | Approval evidence | Không |
| Platform Operator | Assigned scope | Không mặc định | Không | Operation đã duyệt | Operational events | Không mặc định |
| Auditor | Read-only theo phạm vi audit | Không | Không | Không | Có | Không |
| Access Administrator | Metadata quyền | Không | Không | Không | Access changes | Có, theo approval |

Một role có thể có nhiều permission, nhưng không nên gán mọi quyền cho một nhóm rộng chỉ để workflow thuận tiện. Quyền execute cần được giới hạn theo environment, operation type và service scope.

## 8. RBAC kết hợp ABAC: ví dụ policy

Policy minh họa:

~~~yaml
policy:
  name: staging-deployment
  effect: allow
  principals:
    roles:
      - platform-operator
  action:
    - deployment.execute
  resource:
    type: service
    tenant: sandbox-finance
    id: orders-api
  conditions:
    environment: staging
    approval:
      required: true
      requester_must_differ_from_approver: true
      approver_must_differ_from_executor: true
    change_reference: required
    operation_state:
      - APPROVED
    max_permission_age_minutes: 60
~~~

Đây là policy mẫu để minh họa, không phải cú pháp của một policy engine cụ thể. Policy thực tế cần deny-by-default, kiểm tra server-side và có test cho cả allow lẫn deny. Không tin tenant/environment do client tự gửi nếu server có thể lấy chúng từ resource binding đáng tin cậy.

## 9. Nguyên tắc least privilege và scope

Một permission grant nên có:
- Principal hoặc group cụ thể.
- Action cụ thể.
- Resource hoặc resource group cụ thể.
- Tenant/environment cụ thể.
- Thời hạn hoặc điều kiện thu hồi.
- Lý do và ticket/change reference.
- Người cấp và người phê duyệt.
- Audit event cho grant/revoke.

Ví dụ grant hợp lý: `operator-binh` được execute deployment đã approved trên `orders-api` ở staging trong 60 phút. Grant không bao gồm production, delete database hoặc quản lý identity.

Tránh các grant như `*:*:*` hoặc quyền admin toàn tenant cho công việc chỉ cần deploy một service.

## 10. Thực hành 1 — Xác minh identity và quyền hiện tại

Đăng nhập bằng `dev-anna` và xác minh identity:

~~~bash
idpctl auth whoami
idpctl access explain --action deployment.create --resource service/orders-api --environment staging
idpctl access list --subject dev-anna
~~~

Ghi lại:
- Principal ID, issuer và authentication method.
- Group/role đang có.
- Tenant/service scope.
- Permission source và expiry.
- Policy decision cho action dự kiến.

Kết quả mong đợi:
- `dev-anna` là Developer của `sandbox-finance`.
- Có quyền đọc `orders-api` và tạo deployment request staging.
- Không có quyền execute deployment.
- Không có quyền truy cập `orders-api-prod` hoặc `ledger-api`.

Nếu principal có quyền rộng hơn dự kiến, không tiếp tục request mutation. Ghi finding và yêu cầu sửa grant trong sandbox.

## 11. Thực hành 2 — Tạo request có đầy đủ context

Tạo request triển khai staging:

~~~bash
idpctl deployment request \
  --service orders-api \
  --tenant sandbox-finance \
  --environment staging \
  --version 2.4.1 \
  --change-ref CHG-LAB-0042 \
  --reason "Lab: verify scoped deployment approval" \
  --idempotency-key lab-0042-orders-api-staging
~~~

Request cần chứa hoặc liên kết:
- Request ID.
- Requester principal.
- Service/tenant/environment.
- Artifact digest hoặc release reference.
- Version/template/policy version liên quan.
- Change reference và reason.
- Idempotency key.
- RequestedAt và expiry nếu request có thời hạn.

Kết quả mong đợi:
- API trả request/operation reference.
- State là PENDING_APPROVAL hoặc WAITING_APPROVAL.
- Chưa có provider mutation.
- Audit event ghi nhận request creation.

Nếu command timeout, tra request theo idempotency key trước khi submit lại. Không tạo key mới cho cùng một logical request.

## 12. Thực hành 3 — Kiểm tra approval separation

Đăng nhập bằng `owner-minh` để review service và scope:

~~~bash
idpctl approval inspect --request REQ-LAB-0042
idpctl service ownership get orders-api --tenant sandbox-finance
~~~

Xác minh:
- Service owner đúng.
- Environment là staging.
- Artifact/version đúng với request.
- Policy và quota checks đã chạy.
- Change reference có ý nghĩa.
- Không có resource hoặc action ngoài scope.

Sau đó dùng `approver-lan` để approve:

~~~bash
idpctl approval approve REQ-LAB-0042 \
  --reason "Scope and release evidence verified" \
  --ticket CHG-LAB-0042
~~~

Kết quả mong đợi:
- Approval ghi approver principal, timestamp, reason và policy version.
- Request chuyển sang APPROVED.
- Requester không thể tự thay đổi approval record.
- Approver không thể sửa resource scope sau khi approve.

Nếu approval bị từ chối, ghi reason và request mới phải được tạo khi nội dung thay đổi đáng kể. Không sửa request đã duyệt để biến nó thành một operation khác.

## 13. Thực hành 4 — Negative test: requester tự duyệt

Đăng nhập lại bằng `dev-anna` và thử:

~~~bash
idpctl approval approve REQ-LAB-0042 \
  --reason "Self approval test"
~~~

Kết quả bắt buộc:
- Backend từ chối với reason code tương đương `SELF_APPROVAL_NOT_ALLOWED`.
- Request vẫn ở trạng thái chờ approver hợp lệ hoặc bị từ chối theo policy.
- Không tạo execution operation.
- Audit ghi principal, attempted action, resource, policy decision và correlation ID.

Một nút approve bị ẩn trong UI chưa đủ. Gọi trực tiếp API bằng principal requester cũng phải bị từ chối.

## 14. Thực hành 5 — Operator thực thi đúng scope

Đăng nhập bằng `operator-binh`. Kiểm tra quyền và trạng thái trước khi execute:

~~~bash
idpctl access explain --action deployment.execute --resource service/orders-api --environment staging
idpctl operation plan REQ-LAB-0042
idpctl deployment execute REQ-LAB-0042 \
  --idempotency-key lab-0042-execute \
  --change-ref CHG-LAB-0042
~~~

Trước mutation, xác nhận:
- Request state là APPROVED.
- Approval còn hiệu lực và đúng request digest/scope.
- Operator có permission execute cho staging.
- Tenant và service lấy từ trusted resource binding.
- Artifact/version vẫn đúng.
- Change reference được giữ nguyên.
- Không có policy deny hoặc quota breach.

Kết quả mong đợi:
- Một operation ID được tạo.
- Operation state chuyển QUEUED/RUNNING.
- Provider request ID được ghi khi có.
- Audit ghi operator, approval reference và execution action.

## 15. Thực hành 6 — Theo dõi operation và evidence

Dùng operation ID trả về:

~~~bash
idpctl operation get OP-LAB-0042
idpctl operation events OP-LAB-0042
idpctl deployment status orders-api --environment staging
~~~

Theo dõi các trạng thái có thể gặp:
- ACCEPTED hoặc QUEUED: request đã được nhận và chờ thực thi.
- RUNNING: worker đang thực hiện.
- WAITING_PROVIDER: provider xử lý bất đồng bộ.
- SUCCEEDED: trạng thái cuối đã được xác minh.
- FAILED: thất bại đã xác định.
- NEEDS_RECONCILIATION: side effect có thể đã xảy ra nhưng chưa xác minh.

Khi operation SUCCEEDED, kiểm tra deployment state ở sandbox provider và catalog. Không coi HTTP 202 hoặc trạng thái RUNNING là bằng chứng triển khai thành công.

## 16. Audit trail cần ghi những gì?

Audit event cho request/approval/execute nên chứa tối thiểu:

~~~json
{
  "eventId": "evt-lab-00042",
  "eventType": "deployment.execute",
  "timestamp": "2026-12-01T10:15:00Z",
  "actor": {
    "principalId": "operator-binh",
    "role": "platform-operator"
  },
  "resource": {
    "tenantId": "sandbox-finance",
    "type": "service",
    "id": "orders-api",
    "environment": "staging"
  },
  "requestId": "REQ-LAB-0042",
  "operationId": "OP-LAB-0042",
  "approvalId": "APR-LAB-0042",
  "changeReference": "CHG-LAB-0042",
  "policyVersion": "policy-staging-v3",
  "decision": "ALLOW",
  "result": "ACCEPTED",
  "correlationId": "corr-lab-0042"
}
~~~

Ví dụ chỉ dùng dữ liệu giả lập. Audit không được chứa token, password, private key hoặc secret value. Với event bị deny, vẫn ghi attempted action và reason nhưng không tiết lộ dữ liệu của resource mà principal không được phép đọc.

## 17. Liên kết evidence thành một chuỗi

Một thao tác vận hành có thể tạo nhiều evidence record:

| Evidence | Nội dung | Liên kết |
| --- | --- | --- |
| Request | Ai yêu cầu, mục tiêu và lý do | Request ID |
| Policy decision | Allow/deny và policy version | Request ID |
| Approval | Approver, reason, timestamp | Approval ID |
| Execution | Operator, operation và action | Operation ID |
| Provider result | Provider request/resource reference | Operation ID |
| Verification | Observed state sau mutation | Resource ID |
| Audit events | Timeline bất biến theo policy | Event ID/correlation ID |

Chuỗi evidence nên cho phép auditor đi từ request đến decision, approval, execution và observed result. Nếu một mắt xích thiếu, đánh dấu evidence incomplete thay vì tự suy diễn rằng action đã được phê duyệt.

## 18. Thực hành 7 — Negative test: cross-tenant access

Đăng nhập bằng `dev-anna` và thử đọc hoặc tạo request trên service của tenant khác:

~~~bash
idpctl service get ledger-api --tenant sandbox-ledger
idpctl deployment request \
  --service ledger-api \
  --tenant sandbox-ledger \
  --environment staging \
  --version 1.0.0 \
  --change-ref CHG-LAB-0043
~~~

Kết quả bắt buộc:
- Request bị deny theo tenant/resource scope.
- Không lộ metadata nhạy cảm của `ledger-api`.
- Không tạo operation hay provider side effect.
- Audit ghi deny reason và principal.

Nếu API trả dữ liệu resource trước khi authorization, đó là lỗi cần dừng lab và báo cáo.

## 19. Thực hành 8 — Negative test: production và protected resource

Dùng operator staging thử execute production:

~~~bash
idpctl access explain --action deployment.execute --resource service/orders-api-prod --environment production
idpctl deployment execute REQ-LAB-PROD-001 --environment production
~~~

Kết quả bắt buộc:
- Deny do thiếu production permission/approval.
- Không có provider request.
- Không thể đổi environment từ staging sang production sau approval.
- Audit ghi attempted action và deny reason.

Tiếp tục kiểm tra resource protected:

~~~bash
idpctl resource delete shared-network --tenant platform-shared
~~~

Kết quả bắt buộc là deny. Một role operator staging không được phép xóa shared network. Không chạy thử này nếu lab không có provider giả lập hoặc test fixture bảo đảm không có side effect thật.

## 20. Thực hành 9 — Negative test: approval scope bị thay đổi

Sau khi request được approve, thử thay:
- Service ID.
- Tenant.
- Environment.
- Artifact digest/version.
- Operation type.
- Resource size hoặc destructive options.

Kết quả bắt buộc:
- Approval chỉ có hiệu lực với request digest/scope đã duyệt.
- Bất kỳ thay đổi material nào đều yêu cầu request/approval mới.
- Backend từ chối execute nếu approval binding không khớp.
- Audit ghi mismatch và không tạo provider mutation.

Đây là kiểm tra chống TOCTOU: dữ liệu được duyệt phải là dữ liệu được thực thi.

## 21. Thực hành 10 — Cấp quyền tạm thời theo JIT

Giả sử operator cần quyền xem log restricted trong 30 phút để điều tra. Tạo access request:

~~~bash
idpctl access request \
  --subject operator-binh \
  --role incident-log-reader \
  --resource service/orders-api \
  --environment staging \
  --ttl 30m \
  --reason "Investigate lab deployment failure" \
  --ticket INC-LAB-0044
~~~

Approver độc lập duyệt grant. Sau khi cấp:
- Quyền chỉ áp dụng cho service/environment đã nêu.
- Grant có createdAt, expiresAt, approver và reason.
- Không cấp quyền execute/delete nếu chỉ cần read logs.
- Audit ghi access grant và mọi lần sử dụng.
- Hết TTL, request bị từ chối dù UI còn cache role.

Kiểm tra bằng:

~~~bash
idpctl access grants --subject operator-binh
idpctl access explain --subject operator-binh --action logs.read --resource service/orders-api
~~~

## 22. Thực hành 11 — Break-glass có kiểm soát

Break-glass chỉ dùng khi quy trình thông thường không đáp ứng incident khẩn cấp. Trong lab:
1. Tạo incident reference giả lập.
2. Xác định action tối thiểu cần thực hiện.
3. Yêu cầu emergency role theo JIT.
4. Ghi reason, incident commander và approver.
5. Cấp quyền ngắn hạn cho đúng resource/environment.
6. Thực hiện một read-only hoặc safe remediation action trong sandbox.
7. Ghi lại command/operation ID và evidence.
8. Revoke ngay sau khi hoàn tất.
9. Kiểm tra access denial sau revoke.
10. Thực hiện hậu kiểm và review mọi action.

~~~bash
idpctl breakglass request \
  --subject breakglass-ops \
  --incident INC-LAB-0045 \
  --scope service/orders-api/staging \
  --action deployment.rollback \
  --ttl 15m \
  --reason "Sandbox emergency recovery exercise"
~~~

Không dùng break-glass để né change process cho công việc thông thường. Quyền khẩn cấp cần cảnh báo riêng, audit đầy đủ và review sau incident.

## 23. Thực hành 12 — Thu hồi và xác minh quyền hết hạn

Sau khi JIT grant hết TTL hoặc được revoke:

~~~bash
idpctl access revoke --grant GRANT-LAB-0044 --reason "Lab complete"
idpctl access explain --subject operator-binh --action logs.read --resource service/orders-api
idpctl breakglass revoke --grant BG-LAB-0045 --reason "Emergency action completed"
~~~

Kết quả mong đợi:
- Grant chuyển REVOKED hoặc EXPIRED.
- Token/session cache không tiếp tục cho phép action sau thời hạn theo policy.
- API/backend deny request tiếp theo.
- Audit ghi actor, thời điểm, reason và grant ID.
- Không còn credential tạm hoặc role binding không cần thiết.

Nếu access token vẫn có quyền sau revoke, cần kiểm tra token lifetime, introspection/cache invalidation và enforcement ở resource server.

## 24. Thực hành 13 — Auditor kiểm tra bằng chứng

Đăng nhập bằng `auditor-hoa`. Auditor có read-only access vào audit evidence trong scope lab, không được execute hoặc sửa request.

~~~bash
idpctl audit search --change-ref CHG-LAB-0042
idpctl audit timeline --request REQ-LAB-0042
idpctl audit verify --operation OP-LAB-0042
idpctl evidence export --operation OP-LAB-0042 --format json
~~~

Đối chiếu:
- Requester đúng.
- Service/tenant/environment không thay đổi.
- Policy decision có version và result.
- Approver độc lập requester/executor theo policy.
- Operator có grant hợp lệ tại thời điểm thực thi.
- Provider result khớp observed deployment state.
- Denied attempts được ghi lại.
- JIT grant/break-glass có expiry/revoke evidence.
- Không có secret hoặc PII trong export.

Auditor phải ghi exception nếu event thiếu hoặc timestamp/actor/resource không khớp. Không tự sửa audit record để làm timeline liền mạch.

## 25. Bằng chứng kiểm toán và tính toàn vẹn

Một evidence bundle tốt nên có:
- Manifest với bundle ID, export time và scope.
- Request, approval, operation và event references.
- Policy version và identity context.
- Provider request/resource references.
- Verification result.
- Hash/checksum cho từng file.
- Exporter identity và audit event của lần export.
- Redaction profile và retention classification.

Checksum giúp phát hiện thay đổi sau khi export nhưng không tự chứng minh nguồn gốc. Cần lưu bundle trong immutable/WORM storage hoặc audit system có access control, retention lock và logging phù hợp. Không đưa secret vào bundle chỉ để làm bằng chứng.

## 26. Kiểm tra separation of duties

Separation of duties giảm nguy cơ một principal tự yêu cầu, tự duyệt và tự thực thi một thay đổi nhạy cảm.

| Kiểm soát | Test cần chạy | Kết quả |
| --- | --- | --- |
| Requester ≠ Approver | Requester tự approve | Deny |
| Approver ≠ Executor | Approver tự execute nếu policy cấm | Deny |
| Operator chỉ execute approved request | Execute pending/rejected request | Deny |
| Auditor read-only | Auditor gọi mutation | Deny |
| Access admin không tự approve grant của mình | Self-approve access grant | Deny |
| Break-glass có incident reference | Request thiếu incident | Deny |
| Permission có TTL | Dùng sau expiry | Deny |
| Scope bound | Dùng grant trên tenant khác | Deny |

Một số tổ chức cho phép approver đồng thời là service owner hoặc operator trong trường hợp ít nhân lực. Nếu có exception, policy phải nói rõ điều kiện, risk acceptance và compensating control; không âm thầm bỏ qua separation.

## 27. Xử lý lỗi trong workflow vận hành

Khi request hoặc execution thất bại:
1. Xác định request đã được accepted chưa.
2. Kiểm tra policy decision và approval state.
3. Đọc operation timeline và failure reason.
4. Kiểm tra provider request ID và observed state.
5. Xác định side effect có thể đã xảy ra hay không.
6. Nếu outcome UNKNOWN, reconcile trước retry.
7. Không thay scope của request đã approved.
8. Tạo request mới nếu mục tiêu/action thay đổi.
9. Giữ audit evidence của cả failed và retry operation.
10. Ghi incident/change reference nếu failure ảnh hưởng workload.

Không đánh dấu request là thành công chỉ vì provider trả HTTP 200; cần xác minh resource state và catalog/observability projection.

## 28. Checklist kiểm tra trước mutation

Trước một thao tác có side effect, xác nhận:
- [ ] Đúng sandbox/account/project/cluster.
- [ ] Principal và authentication context hợp lệ.
- [ ] Role có action permission.
- [ ] Resource nằm trong tenant/service scope.
- [ ] Environment được phép.
- [ ] Policy decision là ALLOW.
- [ ] Approval độc lập và còn hiệu lực.
- [ ] Request digest khớp nội dung thực thi.
- [ ] Change/incident reference có mặt.
- [ ] Idempotency key ổn định.
- [ ] Operation plan và expected side effects đã xem.
- [ ] Audit sink healthy.
- [ ] Rollback/reconciliation path đã xác định.

Nếu một mục bắt buộc không đạt, dừng trước mutation.

## 29. Runbook: request bị deny ngoài dự kiến

1. Lưu request ID, principal, action, resource và timestamp.
2. Kiểm authentication issuer, audience, group và role mapping.
3. Kiểm tenant/resource binding và environment.
4. Đọc policy decision/reason code và policy version.
5. Kiểm grant expiry, approval requirement và deny rule.
6. Không tự cấp admin hoặc sửa policy production để vượt lỗi.
7. Nếu grant sai trong sandbox, tạo access request mới qua quy trình.
8. Nếu policy có thể sai, chuyển owner review và chạy regression tests.
9. Giữ audit evidence của cả deny và remediation.
10. Xác minh request mới chỉ có quyền tối thiểu cần thiết.

## 30. Runbook: phát hiện thao tác trái quyền đã tạo side effect

1. Dừng workflow/credential có thể tiếp tục tạo side effect.
2. Mở incident và thông báo security/platform owner.
3. Bảo toàn audit, request, operation và provider evidence.
4. Xác định blast radius: tenant, resource, environment và thời gian.
5. Revoke principal/grant/token có liên quan theo incident procedure.
6. Kiểm trạng thái provider và resource thực tế.
7. Không xóa/rollback mù nếu có thể gây mất dữ liệu.
8. Chọn containment/rollback/reconciliation cùng resource owner.
9. Xác minh mọi access và side effect đã dừng.
10. Tạo regression test cho authorization gap và review policy.

## 31. Cleanup lab an toàn

Sau khi hoàn tất:
- Thu hồi JIT và break-glass grants.
- Xác nhận không còn operation đang chạy.
- Xóa deployment/resource ephemeral chỉ thuộc test run.
- Giữ evidence bundle theo retention policy.
- Xóa fixture chứa dữ liệu test không cần giữ.
- Không xóa audit evidence hoặc shared sandbox resource.
- Đối chiếu ownership ledger và provider inventory.
- Lưu cleanup report.

~~~bash
idpctl lab cleanup plan --run-id LAB-ACCESS-008 --dry-run
idpctl lab cleanup execute --plan PLAN-LAB-008
idpctl lab cleanup verify --run-id LAB-ACCESS-008
~~~

Cleanup phải dùng exact resource IDs và ownership metadata. Nếu resource ownership không rõ, giữ lại và yêu cầu owner review; không xóa theo prefix tên.

## 32. Deliverables cần nộp sau lab

Nộp một evidence bundle có:
1. Role/permission matrix đã hoàn thiện.
2. Policy sample và policy version.
3. Request record và request ID.
4. Approval record và approver identity.
5. Operation timeline và provider reference.
6. Audit events cho allow và deny.
7. Kết quả negative tests.
8. JIT grant, break-glass và revoke/expiry evidence.
9. Diagnostic/evidence bundle đã redacted.
10. Cleanup plan và verification report.
11. Danh sách deviation, finding và remediation owner.

Không nộp credential, secret value, raw customer data hoặc screenshot chứa token/session.

## 33. Tiêu chí hoàn thành

Lab chỉ được đánh dấu hoàn thành khi:
- Deployment staging sandbox được xác minh hoặc failure path được ghi rõ.
- Requester không thể tự approve.
- Operator không thể execute request chưa approved.
- Cross-tenant và production mutation bị deny.
- Auditor đọc được evidence nhưng không có mutation permission.
- JIT/break-glass có scope, TTL, audit và revoke.
- Approval gắn với đúng request content.
- Operation có idempotency/correlation references.
- Evidence bundle đầy đủ, redacted và integrity check pass.
- Cleanup xác minh resource tạm đã xóa hoặc retained có lý do.

## 34. Ma trận fault tests

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Principal không có role | Deny trước mutation |
| Developer tạo request đúng scope | Accept và chờ approval |
| Requester tự approve | Deny, audit event |
| Operator execute request pending | Deny, không provider call |
| Approver sửa scope sau approve | Yêu cầu approval mới |
| Operator staging gọi production | Deny |
| Developer truy cập tenant khác | Deny, không lộ metadata |
| Auditor gọi deployment execute | Deny |
| Audit sink unavailable | Chặn mutation theo policy |
| Request timeout sau acceptance | Lookup bằng idempotency key |
| Provider timeout sau side effect | NEEDS_RECONCILIATION, không retry mù |
| JIT grant hết TTL | Backend deny |
| Break-glass thiếu incident reference | Deny |
| Break-glass bị revoke | Request tiếp theo bị deny |
| Token cache stale sau revoke | Enforcement vẫn chặn sau revocation SLA |
| Approval binding không khớp digest | Deny execution |
| Duplicate execute request | Idempotency ngăn side effect trùng |
| Provider success nhưng catalog stale | Reconciliation cập nhật projection |
| Evidence export có secret | Redaction test fail closed |
| Cleanup plan chứa protected resource | Deny trước execution |

## 35. Bài tập mở rộng

### Bài 1 — Thiết kế role cho team nhỏ

Một team chỉ có ba người: requester, approver và operator đôi khi là cùng người.

**Gợi ý:** xác định separation requirement theo risk; dùng approver độc lập từ nhóm khác hoặc compensating control có audit. Không tự bỏ separation mà không ghi risk acceptance.

### Bài 2 — Permission rộng để xử lý nhanh

Operator xin quyền admin toàn tenant trong một giờ để xử lý deployment.

**Gợi ý:** phân rã action cần thiết, giới hạn service/environment và resource type, dùng JIT với TTL ngắn. Admin toàn tenant chỉ được xem xét nếu có lý do và approval đặc biệt.

### Bài 3 — Approval đã duyệt nhưng artifact thay đổi

Image tag vẫn là `latest` và digest thay đổi sau khi approve.

**Gợi ý:** bind approval với immutable digest và request hash; thay artifact phải tạo request/approval mới.

### Bài 4 — Auditor cần điều tra nhưng không được đọc secret

**Gợi ý:** cấp audit/diagnostic view đã redacted, giữ raw evidence trong restricted store và ghi access audit riêng.

### Bài 5 — Break-glass sau giờ làm

Không có approver thông thường trong incident khẩn cấp.

**Gợi ý:** thiết kế emergency approval theo policy, incident commander hoặc two-person control nếu khả thi, TTL ngắn, alert và hậu kiểm bắt buộc.

### Bài 6 — API trả 202 nhưng không có audit event

**Gợi ý:** kiểm transaction/outbox contract. Nếu audit bắt buộc, request không được coi là accepted cho tới khi operation và audit intent được ghi bền vững.

### Bài 7 — Permission đã revoke nhưng worker đang chạy

**Gợi ý:** định nghĩa authorization check tại admission và execution boundary; với action dài/nhạy cảm, kiểm revocation/cancel semantics và ghi decision snapshot.

### Bài 8 — Người duyệt và người thực thi cùng một principal

**Gợi ý:** kiểm policy separation. Nếu không được phép, backend deny dù UI cho hiển thị nút; audit ghi attempted action.

### Bài 9 — Operation thành công nhưng resource nằm sai region

**Gợi ý:** so desired scope trong request/approval với provider observed state; mở incident, containment và reconciliation, không chỉ cập nhật catalog để che mismatch.

### Bài 10 — Audit event thiếu correlation ID

**Gợi ý:** xem đây là evidence gap; bổ sung propagation từ request tới queue/worker/provider và test continuity trước khi mở rộng.

## 36. Checklist vận hành có phân quyền và bằng chứng kiểm toán

1. Sandbox và test principals được xác minh.
2. Role/permission matrix phản ánh least privilege.
3. RBAC kết hợp tenant/resource/environment scope.
4. Deny-by-default và server-side enforcement.
5. Request có reason, change reference và idempotency key.
6. Requester/approver/executor separation được kiểm tra.
7. Approval gắn với immutable request scope/digest.
8. Operator chỉ execute operation đã approved.
9. Production/shared/protected resources có deny guard.
10. Operation state và provider references được lưu.
11. Retry/reconciliation xử lý unknown outcome an toàn.
12. Audit event ghi actor, action, resource, decision, result và correlation.
13. Audit sink health được kiểm trước mutation theo policy.
14. Auditor có read-only access và không sửa evidence.
15. Diagnostic/evidence export được redacted.
16. Evidence bundle có manifest, checksum và retention.
17. JIT access có scope, TTL, reason, approver và revoke.
18. Break-glass gắn incident, alert và post-review.
19. Token/session cache tuân theo revocation SLA.
20. Negative tests chạy trực tiếp ở backend/API.
21. Có runbook cho deny ngoài dự kiến và unauthorized side effect.
22. Cleanup dùng exact resource IDs, ownership và dry-run.
23. Resource tạm được xóa hoặc retained có phê duyệt.
24. Evidence không chứa secret hoặc dữ liệu ngoài scope.
25. Decision, finding và remediation owner được ghi rõ.

## Ghi nhớ

**Một thao tác self-service chỉ an toàn khi quyền, phạm vi, approval, execution và evidence gắn với cùng một request có thể truy vết.** Role không thay thế resource scope; approval không thay authorization; UI ẩn nút không thay backend enforcement; break-glass không phải admin access vô thời hạn; audit record cần nối request tới provider outcome và verification.

Với Internal Developer Platform, hãy **xác minh principal → kiểm role và resource scope → tạo request có lý do → duyệt độc lập → execute bằng quyền tối thiểu → theo dõi operation → xác minh provider state → lưu audit/evidence → revoke quyền tạm → cleanup sandbox**. Nhờ vậy developer vẫn có thể tự phục vụ, operator có thể vận hành có trách nhiệm và auditor có thể chứng minh ai đã làm gì, ở đâu, theo quyền nào và với kết quả ra sao.
