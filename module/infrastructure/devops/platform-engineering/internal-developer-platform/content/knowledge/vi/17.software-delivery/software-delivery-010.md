# Tách quyền thay đổi môi trường sản xuất khỏi quyền chỉnh giao diện nền tảng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Developer portal là điểm tương tác để người dùng khám phá service catalog, điền biểu mẫu, gửi yêu cầu và theo dõi workflow. Trong khi đó, môi trường production chứa workload và dữ liệu phục vụ người dùng thật. Hai phạm vi này có mức ảnh hưởng khác nhau và cần được bảo vệ bằng quyền riêng.

Người được phép chỉnh giao diện portal không mặc nhiên được thay đổi deployment, cấu hình runtime, network, secret hoặc dữ liệu production. Ngược lại, người có quyền triển khai service production không nhất thiết được sửa menu, nội dung hướng dẫn, biểu mẫu hoặc cấu hình hiển thị của portal. Tách biệt quyền giúp giảm nguy cơ một thay đổi giao diện vô tình mở rộng quyền, thay đổi hành vi provisioning hoặc ảnh hưởng workload đang chạy.

Điểm cần phân biệt là **thay đổi presentation** với **thay đổi hành vi nền tảng**. Sửa màu sắc, bố cục, nhãn và liên kết tài liệu thường là thay đổi giao diện. Sửa schema biểu mẫu, template, workflow, policy hoặc action phía backend có thể thay đổi tài nguyên được tạo và cách hệ thống thực thi; các thay đổi này cần quyền và kiểm soát tương ứng với tác động của chúng.

## 1. Hai phạm vi thay đổi có rủi ro khác nhau

### Chỉnh giao diện nền tảng

Thay đổi giao diện nền tảng (portal presentation change) tác động đến cách người dùng nhìn và tương tác với IDP. Ví dụ:

- Sửa tiêu đề, mô tả, logo, màu sắc hoặc bố cục trang.
- Sắp xếp menu, nhóm danh mục và liên kết tài liệu.
- Cập nhật nội dung hướng dẫn, tooltip và thông báo trợ giúp.
- Điều chỉnh cách hiển thị trạng thái workflow hoặc metadata trong catalog.
- Thay đổi nhãn, thứ tự trường hoặc hướng dẫn trên biểu mẫu nếu không làm thay đổi hợp đồng backend.

Những thay đổi này có thể ảnh hưởng trải nghiệm nhiều người dùng, khả năng truy cập và độ chính xác của thông tin. Tuy nhiên, chúng không nên tự cấp quyền hoặc thực hiện thay đổi tài nguyên production.

### Thay đổi môi trường production

Thay đổi production (production environment change) tác động đến hệ thống đang phục vụ người dùng thật. Ví dụ:

- Triển khai hoặc rollback phiên bản ứng dụng.
- Thay đổi replica, CPU/memory, autoscaling hoặc runtime profile.
- Cập nhật network route, ingress, firewall hoặc service mesh.
- Thay đổi database schema, storage, backup hoặc retention.
- Cấp, thu hồi hoặc sửa quyền truy cập và workload identity.
- Thay đổi secret reference, certificate hoặc cấu hình kết nối.
- Chỉnh policy admission, security guardrail hoặc pipeline release.

Những hành động này có thể gây downtime, mất dữ liệu, mở rộng quyền, tăng chi phí hoặc ảnh hưởng dịch vụ phụ thuộc. Chúng cần authorization riêng, kiểm tra policy và audit theo mức độ rủi ro.

### Thay đổi giao diện có thể làm thay đổi hành vi

Ranh giới không phải lúc nào cũng chỉ nằm ở file CSS hoặc cấu hình trang. Ví dụ, sửa nhãn của trường `environment` là thay đổi presentation; thêm lựa chọn `production` vào biểu mẫu hoặc đổi default từ `development` sang `production` có thể làm thay đổi hành vi request. Tương tự, sửa liên kết nút “Deploy” có thể làm người dùng gọi một action khác.

Vì vậy, cần phân loại theo **tác động thực tế**, không chỉ theo nơi lưu file hoặc tên màn hình:

| Loại thay đổi | Ví dụ | Phạm vi quyền cần có |
|---|---|---|
| Presentation-only | Logo, màu, bố cục, nhãn, nội dung trợ giúp | Portal UI editor |
| Catalog content | Mô tả service, liên kết runbook, owner hiển thị | Catalog editor theo phạm vi được giao |
| Form contract | Thêm trường, đổi kiểu, enum hoặc default gửi tới API | Template/schema maintainer và review |
| Workflow behavior | Thêm bước provision, đổi thứ tự, retry hoặc action | Workflow maintainer và approval phù hợp |
| Policy/security | Thay điều kiện quyền, guardrail hoặc approval | Policy/security administrator với kiểm soát tăng cường |
| Production operation | Deploy, scale, migrate, đổi network hoặc secret | Production deployer/operator theo môi trường và service |

## 2. Nguyên tắc phân tách quyền

Thiết kế quyền nên tuân theo một số nguyên tắc nền tảng:

1. **Least privilege:** mỗi principal chỉ có quyền tối thiểu cần cho nhiệm vụ của mình.
2. **Separation of duties:** người thay đổi nội dung hoặc cấu hình có ảnh hưởng lớn không tự phê duyệt và thực thi thay đổi đó khi policy yêu cầu độc lập.
3. **Environment scoping:** quyền được giới hạn theo môi trường, service, namespace, account hoặc resource cụ thể.
4. **Action scoping:** quyền đọc, chỉnh sửa giao diện, sửa template, phê duyệt và triển khai là các action khác nhau.
5. **Backend enforcement:** API và control plane phải kiểm tra quyền; ẩn nút trên giao diện không phải là cơ chế bảo mật.
6. **Auditable changes:** mọi thay đổi nhạy cảm cần actor, thời điểm, đối tượng, lý do và kết quả.
7. **Time-bound elevation:** quyền đặc biệt chỉ có hiệu lực trong thời gian và phạm vi cần thiết.
8. **Independent approval:** với thay đổi production rủi ro cao, người phê duyệt cần có thẩm quyền và không đồng nhất với người yêu cầu nếu policy quy định.

Separation of duties không nhất thiết yêu cầu mỗi action do một người khác nhau thực hiện trong mọi trường hợp. Với thao tác rủi ro thấp, workflow có thể tự động cho phép theo policy. Với thay đổi production quan trọng, tổ chức có thể yêu cầu service owner hoặc release approver xác nhận trước khi pipeline thực thi.

## 3. Mô hình vai trò và phạm vi quyền

Không nên tạo một role duy nhất như `platform-admin` rồi cấp cho mọi người cần chỉnh một phần portal. Nên tách vai trò theo trách nhiệm và phạm vi.

| Vai trò | Quyền điển hình | Không mặc nhiên có quyền |
|---|---|---|
| Portal UI editor | Chỉnh presentation, menu, nhãn, bố cục và nội dung trợ giúp | Sửa template thực thi, policy, secret hoặc deploy production |
| Catalog editor | Cập nhật metadata catalog trong phạm vi được giao | Sửa runtime resource hoặc quyền production |
| Template maintainer | Sửa template/schema và ví dụ khởi tạo | Tự phê duyệt thay đổi có ảnh hưởng production |
| Workflow maintainer | Sửa định nghĩa workflow và step logic | Chạy tùy ý workflow trên production nếu không có quyền deploy |
| Service owner | Quản lý metadata, cấu hình và vòng đời service thuộc phạm vi sở hữu | Quản trị portal toàn cục hoặc mọi service khác |
| Production deployer | Khởi tạo deployment đã được policy cho phép trong môi trường được giao | Sửa policy hoặc tự phê duyệt thay đổi của chính mình khi cần độc lập |
| Production approver | Phê duyệt thay đổi production theo phạm vi và điều kiện | Sửa artifact hoặc payload đã được gửi duyệt |
| Platform operator | Vận hành control plane, xử lý sự cố và thực hiện thao tác được ủy quyền | Mặc nhiên chỉnh mọi nội dung portal hoặc truy cập dữ liệu ứng dụng |
| Security/policy administrator | Quản lý policy và guardrail theo quy trình bảo vệ | Tự ý deploy ứng dụng production ngoài quy trình |

Một người có thể giữ nhiều vai trò khi quy mô tổ chức nhỏ, nhưng các quyền phải được gán rõ và các quy tắc xung đột phải được thực thi. Ví dụ, nếu người dùng vừa là workflow maintainer vừa là production approver, policy có thể yêu cầu một approver thứ hai độc lập cho thay đổi do chính họ tạo.

### Phạm vi quyền (scope)

Role chỉ cho biết loại action; scope xác định action được áp dụng ở đâu. Scope có thể là:

- Toàn bộ portal hoặc một khu vực giao diện.
- Một nhóm catalog hoặc một service.
- Một template ID và version.
- Một workflow definition.
- Một team hoặc namespace.
- Một môi trường `development`, `staging` hoặc `production`.
- Một cloud account, cluster, project hoặc resource.

Ví dụ, `production-deployer` cho `orders-api` trong `production` không nên tự động cho phép deploy `payments-api` hoặc chỉnh cấu hình production của cả cluster.

## 4. RBAC và ABAC trong IDP

RBAC (Role-Based Access Control) gán quyền thông qua vai trò. Nó dễ quản lý khi tổ chức có các nhóm trách nhiệm ổn định như portal editor, service owner và production deployer.

ABAC (Attribute-Based Access Control) quyết định quyền dựa trên thuộc tính của principal, resource, action và context. Ví dụ, một developer chỉ được tạo deployment vào staging nếu họ thuộc team owner; production cần thêm approval hợp lệ và artifact đã qua kiểm tra.

### Kết hợp role và thuộc tính

Một quyết định có thể xét:

- **Principal:** người dùng hoặc workload identity đang gọi API.
- **Role/group:** vai trò và nhóm được gán.
- **Resource:** service, environment, cluster hoặc portal component.
- **Action:** `edit_ui`, `update_catalog`, `modify_template`, `approve_release`, `deploy` hoặc `change_runtime`.
- **Context:** thời gian, ticket, risk level, trạng thái approval, artifact digest và policy result.

Ví dụ policy minh họa:

```text
ALLOW edit_ui
  IF principal has role portal-ui-editor
  AND resource.scope is within principal.assigned_portal_scope

ALLOW deploy
  IF principal has role production-deployer
  AND resource.environment == "production"
  AND resource.service in principal.assigned_services
  AND request.approval.status == "approved"
  AND request.artifact.scan_status == "passed"

DENY deploy
  IF request.approval.requested_by == request.approval.approved_by
  AND policy.requires_independent_approval == true
```

Đây là pseudo-policy để giải thích logic, không phải cú pháp của một policy engine cụ thể. Trong triển khai thật, policy cần được kiểm thử với cả trường hợp cho phép và từ chối, đồng thời phải có default-deny cho action nhạy cảm.

### Tránh suy diễn quyền từ giao diện

Việc người dùng nhìn thấy nút “Deploy production” không chứng minh họ có quyền deploy. Tương tự, việc ẩn nút không ngăn được request trực tiếp tới API. Backend phải xác thực token, kiểm tra scope, policy và trạng thái workflow ở mỗi action quan trọng.

## 5. Tách API và credential theo loại thao tác

API của IDP nên phân biệt endpoint và permission cho presentation, catalog, template, workflow và production operation. Cách tổ chức endpoint có thể khác nhau, nhưng authorization cần thể hiện ranh giới.

Ví dụ về nhóm API:

| Nhóm API | Action minh họa | Scope/token permission |
|---|---|---|
| Portal configuration | Đọc/cập nhật theme và navigation | `portal.read`, `portal.ui.write` |
| Catalog | Đọc/cập nhật metadata service | `catalog.read`, `catalog.metadata.write` |
| Template registry | Publish template version | `template.read`, `template.publish` |
| Workflow registry | Publish workflow definition | `workflow.read`, `workflow.publish` |
| Request API | Tạo và theo dõi request | `request.create`, `request.read` |
| Approval API | Approve/reject release | `release.approve` |
| Deployment API | Triển khai vào môi trường cụ thể | `deployment.execute:<environment>` |
| Runtime control API | Scale, restart hoặc thay đổi resource | `runtime.change:<scope>` |

Các permission string trên là ví dụ. Token cần audience và scope phù hợp; không dùng một token quản trị toàn quyền cho portal frontend. Token của browser không nên chứa credential dài hạn để gọi trực tiếp cloud provider.

### Tách danh tính người dùng và workload

Người dùng khởi tạo request không nhất thiết là identity thực thi từng bước. Workflow có thể dùng workload identity riêng để gọi source control, cloud API hoặc Kubernetes. Hệ thống cần lưu cả:

- `requestedBy`: người hoặc principal đã gửi yêu cầu.
- `executedBy`: service/workload identity thực hiện action.
- `approvedBy`: principal phê duyệt nếu có.
- `onBehalfOf`: danh tính hoặc team mà workflow đang phục vụ nếu có delegation.

Việc tách danh tính giúp audit trả lời được ai yêu cầu, ai duyệt và identity nào đã thay đổi tài nguyên. Workload identity cần quyền tối thiểu, credential ngắn hạn và scope giới hạn theo loại workflow.

## 6. Approval và separation of duties cho production

Production change cần được đánh giá theo rủi ro. Một số thay đổi có thể tự động triển khai khi đáp ứng policy; thay đổi khác cần approval của service owner, release manager, SRE hoặc security reviewer.

### Khi nào cần approval?

Ví dụ về thay đổi thường cần checkpoint:

- Deploy release production có thay đổi hành vi đáng kể.
- Database migration hoặc thay đổi storage/retention.
- Thay đổi network exposure, ingress hoặc firewall.
- Cấp quyền rộng, thay đổi workload identity hoặc secret binding.
- Thay đổi runtime profile có thể ảnh hưởng capacity hoặc availability.
- Thay đổi policy, guardrail hoặc workflow có khả năng mở đường thực thi mới.
- Thao tác có blast radius lớn hoặc khó rollback.

Không phải mọi lần deploy đều phải có phê duyệt thủ công. Có thể dùng risk-based policy: patch đã qua kiểm tra, deployment vào service ít rủi ro và nằm trong release window có thể tự động; thay đổi có migration hoặc quyền nhạy cảm cần approval bổ sung.

### Approval phải gắn với nội dung cụ thể

Approval cần gắn với request revision, artifact digest, environment, service, config diff và execution plan. Nếu bất kỳ trường quan trọng nào thay đổi sau khi được duyệt, hệ thống cần đánh giá lại và có thể yêu cầu approval mới.

Ví dụ record:

```json
{
  "requestId": "req-93a2",
  "revision": 4,
  "service": "orders-api",
  "environment": "production",
  "artifactDigest": "sha256:example",
  "requestedBy": "user-184",
  "approval": {
    "required": true,
    "approvedBy": "user-552",
    "decision": "approved",
    "approvedAt": "2026-12-01T10:30:00Z"
  }
}
```

Đây là ví dụ minh họa. Approval không nên chỉ gắn với một request ID nếu request có thể bị sửa nội dung. Revision và digest giúp xác định chính xác nội dung đã được xem xét.

### Không cho người tạo tự phê duyệt khi cần độc lập

Nếu policy yêu cầu separation of duties, người gửi yêu cầu không thể tự approve cùng một thay đổi. Với một số thay đổi, approver cũng không nên là người sửa policy hoặc artifact duy nhất. Quy tắc cần phù hợp với mức rủi ro và tránh tạo bottleneck không cần thiết.

## 7. Bảo vệ thay đổi giao diện và nội dung portal

Quyền chỉnh giao diện có rủi ro thấp hơn production deployment nhưng vẫn cần kiểm soát. Một nội dung sai có thể khiến developer chọn nhầm môi trường, hiểu sai policy hoặc gọi nhầm action.

### Quy trình thay đổi presentation

Một quy trình có thể gồm:

1. Portal UI editor tạo thay đổi trong nhánh hoặc bản draft.
2. Preview được dựng trong môi trường portal preview hoặc staging.
3. Kiểm tra nội dung, liên kết, accessibility, responsive layout và localization.
4. Người có trách nhiệm review nếu thay đổi ảnh hưởng nhiều team hoặc hướng dẫn thao tác nhạy cảm.
5. Publish bản giao diện đã được review.
6. Theo dõi lỗi hiển thị, phản hồi và khả năng rollback.

Presentation config nên được version hóa và có audit. Với portal hỗ trợ cấu hình động, cần giới hạn component hoặc template được phép chỉnh sửa; không cho phép chèn script tùy ý nếu không có cơ chế kiểm duyệt bảo mật.

### Phân biệt nội dung và cấu hình thực thi

Một số trường trong portal có vẻ chỉ là UI nhưng thực tế quyết định hành vi. Ví dụ:

- `label`: thường chỉ đổi nội dung hiển thị.
- `defaultValue`: có thể thay đổi tham số request nếu người dùng không sửa.
- `enum/options`: có thể mở thêm lựa chọn tài nguyên hoặc môi trường.
- `actionUrl`: có thể thay đổi API được gọi.
- `workflowRef`: có thể chuyển request sang workflow khác.
- `policyRef`: có thể thay đổi điều kiện thực thi.

Những trường sau cần được xem như cấu hình hành vi hoặc policy, không giao toàn quyền cho portal UI editor. Nếu một thay đổi làm thay đổi request payload hoặc execution path, cần schema review và quyền tương ứng.

### Kiểm tra trước khi publish

Các kiểm tra có thể gồm:

- Schema và component allowlist hợp lệ.
- Link không trỏ tới endpoint không tin cậy.
- Không có secret hoặc dữ liệu nội bộ bị lộ.
- Text mô tả đúng môi trường và hành động.
- Form field không tự mở rộng quyền hoặc default production ngoài policy.
- Accessibility và keyboard navigation hoạt động.
- Preview hiển thị đúng trên các kích thước màn hình được hỗ trợ.

## 8. Bảo vệ thay đổi workflow, template và policy

Workflow, template và policy có thể quyết định tài nguyên nào được tạo và action nào được thực thi. Quyền sửa chúng cần được phân biệt với quyền chỉnh presentation.

### Template

Template có thể tạo repository, pipeline, namespace, identity binding hoặc cấu hình runtime. Thay đổi template cần:

- Review source và generated output.
- Validate schema và naming rule.
- Kiểm tra quyền, secret reference và default bảo mật.
- Test tạo tài nguyên trong môi trường cô lập.
- Version hóa template và công bố migration nếu breaking change.
- Xác định template version nào được phép dùng cho production.

### Workflow

Workflow có thể gọi provider API hoặc chạy action có side effect. Thay đổi cần:

- Review action và identity mà workflow sử dụng.
- Xác định step nào có thể thay đổi production.
- Kiểm tra dependency, retry, timeout, compensation và idempotency.
- Chạy integration test với provider sandbox.
- Ràng buộc approval với workflow version và request revision.
- Phát hành theo version và theo dõi execution.

### Policy

Policy quyết định quyền, guardrail và approval. Thay đổi policy có thể ảnh hưởng toàn bộ tổ chức nên cần owner, test matrix, review độc lập và quy trình rollback. Một policy change không nên được publish trực tiếp từ giao diện người dùng thông thường.

### Ma trận phân loại thay đổi

| Thành phần | Có thể preview độc lập? | Kiểm tra cần thiết | Quyền publish |
|---|---|---|---|
| Theme/layout | Có | UI/accessibility/link checks | Portal UI publisher |
| Catalog text | Có | Owner/content validation | Catalog publisher |
| Form schema/default | Có | Schema, contract và behavior test | Template/schema maintainer |
| Template implementation | Có | Security, integration và generated output | Template publisher |
| Workflow definition | Có | Action review, sandbox và policy test | Workflow publisher |
| Authorization policy | Có | Positive/negative tests và independent review | Policy administrator |
| Production runtime change | Có execution plan | Approval, precondition, postcondition và audit | Production deployer qua workflow |

## 9. Kiến trúc kiểm soát đầu-cuối

Ranh giới quyền nên được thực thi từ giao diện đến API và lớp điều khiển tài nguyên.

```mermaid
flowchart TD
    USER["Người dùng"] --> PORTAL["Developer Portal"]
    PORTAL --> UIAUTH["Authorization: portal scope"]
    UIAUTH -->|portal-ui-editor| UICHANGE["Presentation config service"]
    UIAUTH -->|requester| REQUEST["Self-service request API"]
    REQUEST --> AUTHZ["Backend authorization + policy"]
    AUTHZ -->|Không đạt| DENY["Deny + audit"]
    AUTHZ -->|Cần duyệt| APPROVAL["Independent approval"]
    AUTHZ -->|Tự động được phép| PLAN["Execution plan"]
    APPROVAL --> PLAN
    PLAN --> DEPLOY["Deployment workflow"]
    DEPLOY --> WID["Scoped workload identity"]
    WID --> PROD["Production control plane"]
    UICHANGE --> UIPREVIEW["Portal preview / publish"]
    UIPREVIEW --> UIAUDIT["UI config audit + version"]
    PROD --> PRODAUDIT["Production change audit"]
```

Hai luồng có thể dùng chung identity provider, policy engine và audit platform, nhưng cần action, resource scope và execution path riêng. Portal UI publish không nên có credential gọi production control plane. Production deploy workflow không nên có quyền sửa cấu hình giao diện toàn cục.

## 10. Ví dụ ma trận quyền

Ma trận dưới đây minh họa quyền theo action và môi trường:

| Action | Developer | Portal UI editor | Service owner | Production approver | Production deployer |
|---|---:|---:|---:|---:|---:|
| Xem portal và catalog | Có | Có | Có | Có | Có |
| Chỉnh theme/menu | Không | Có | Không mặc định | Không | Không |
| Chỉnh mô tả service sở hữu | Không mặc định | Không mặc định | Có | Không | Không |
| Publish form schema/template | Không | Không | Theo quyền maintainer riêng | Không | Không |
| Tạo request development | Có | Không mặc định | Có | Không | Theo scope |
| Deploy staging | Theo policy | Không | Theo scope | Không cần nếu policy tự động | Có thể |
| Approve production | Không | Không | Theo policy | Có | Không mặc định |
| Deploy production | Không mặc định | Không | Không mặc định | Không | Có sau approval/policy |
| Sửa policy production | Không | Không | Không | Không | Không |

Ma trận thực tế cần được điều chỉnh theo tổ chức. Dấu “Có” vẫn phải chịu ràng buộc scope, policy và điều kiện bổ sung; không có nghĩa quyền trên toàn bộ tài nguyên.

## 11. Audit trail và khả năng truy vết

Audit cần giúp trả lời:

- Ai đã thay đổi giao diện hoặc cấu hình portal?
- Thay đổi nào đã được publish và version nào đang hoạt động?
- Ai đã sửa template, workflow hoặc policy?
- Ai gửi request production, ai phê duyệt và ai thực thi?
- Artifact digest, config revision và execution plan nào đã được triển khai?
- Kết quả thực thi là gì và có rollback hay compensation không?

Một audit event có thể chứa:

```json
{
  "eventId": "evt-71c2",
  "eventType": "production.deployment.started",
  "actor": "user-184",
  "executedBy": "idp-deployer-orders-prod",
  "resource": "orders-api/production",
  "requestId": "req-93a2",
  "artifactDigest": "sha256:example",
  "approvalRef": "approval-441",
  "timestamp": "2026-12-01T10:42:00Z",
  "result": "accepted"
}
```

Ví dụ này minh họa cấu trúc. Audit log cần được bảo vệ khỏi sửa/xóa trái phép, đồng bộ thời gian, có retention theo policy và chỉ cho phép người có quyền truy cập. Không ghi token, password hoặc secret thô vào audit event.

Portal presentation change và production deployment nên có event type khác nhau để truy vấn, cảnh báo và kiểm toán không nhầm lẫn. Cần liên kết cả hai khi một thay đổi giao diện có ảnh hưởng tới form hoặc workflow behavior.

## 12. Break-glass và quyền khẩn cấp

Trong sự cố production, có thể cần quyền khẩn cấp để khôi phục dịch vụ khi quy trình approval thông thường không đáp ứng thời gian. Break-glass không phải tài khoản dùng chung hoặc quyền thường trực.

Một cơ chế break-glass có kiểm soát nên có:

- Điều kiện kích hoạt rõ, ví dụ incident severity hoặc hệ thống approval không khả dụng.
- Danh tính cá nhân được xác thực mạnh và có MFA khi phù hợp.
- Quyền tạm thời với scope tối thiểu, chỉ trên service/environment cần xử lý.
- Thời hạn tự hết hiệu lực và cơ chế thu hồi.
- Lý do, incident ID và người chịu trách nhiệm.
- Audit đầy đủ mọi action.
- Review sau sự cố bởi người độc lập.
- Báo cáo những thay đổi cần chuẩn hóa lại sau khi khẩn cấp kết thúc.

Không nên dùng break-glass để chỉnh giao diện hoặc thực hiện công việc thường ngày. Nếu quyền khẩn cấp được dùng để sửa policy hoặc workflow, cần review kỹ vì thay đổi đó có thể ảnh hưởng các request tiếp theo.

## 13. Kiểm thử và xác minh phân quyền

Phân quyền cần được kiểm thử như một phần của sản phẩm IDP. Test không chỉ xác nhận người được phép có thể thao tác mà còn phải chứng minh người không được phép bị từ chối.

### Positive và negative authorization tests

Ví dụ test matrix:

| Principal | Action | Resource | Kết quả mong đợi |
|---|---|---|---|
| Portal UI editor | `edit_ui` | Portal scope được giao | Allow |
| Portal UI editor | `deploy` | `orders-api/production` | Deny |
| Production deployer | `deploy` | Service production được giao, approval hợp lệ | Allow |
| Production deployer | `edit_ui` | Portal global config | Deny nếu không có role riêng |
| Service owner | `approve_release` | Service mình sở hữu | Theo policy; có thể cần approver độc lập |
| Developer | `deploy` | Production không có approval | Deny |
| Template maintainer | `publish_template` | Template trong scope | Allow sau kiểm tra |
| Template maintainer | `change_policy` | Global production policy | Deny nếu không có policy-admin role |

### Kiểm thử đường gọi trực tiếp API

Test cần gọi API trực tiếp với token của từng role, không chỉ thao tác qua portal. Cần thử:

- Sửa URL hoặc resource ID để truy cập scope khác.
- Gửi payload chứa `environment: production` từ role chỉ được phép development.
- Gọi endpoint deploy dù nút đã bị ẩn.
- Dùng token hết hạn hoặc sai audience/scope.
- Thay đổi request sau khi approval đã được cấp.
- Tái sử dụng approval cho artifact digest hoặc revision khác.
- Thử dùng workload identity của portal UI để gọi production API.

Những kiểm thử này phát hiện lỗi authorization ở backend và lỗi confused-deputy, khi một thành phần có quyền cao thực hiện action thay cho người gọi mà không kiểm tra đúng phạm vi ủy quyền.

### Kiểm thử thay đổi cấu hình giao diện

Khi portal config thay đổi, pipeline cần xác minh rằng thay đổi chỉ ảnh hưởng phạm vi được khai báo. Ví dụ, thay label không được làm thay đổi request payload; thay CSS không được thêm script tùy ý; thay default hoặc enum phải kích hoạt contract test và review quyền cao hơn.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Cấp `platform-admin` cho mọi người chỉnh portal | Người sửa nội dung có thể thay đổi production hoặc policy | Tách role và scope theo action |
| Xem ẩn nút là authorization | API vẫn có thể bị gọi trực tiếp | Enforce quyền ở backend/control plane |
| Dùng chung token portal và deploy | Portal compromise có thể dẫn tới production change | Tách audience, scope và workload identity |
| Gộp UI, form schema và workflow vào một quyền | Thay đổi hiển thị có thể vô tình thay đổi hành vi | Phân loại theo tác động và quyền publish riêng |
| Cho người tạo tự approve thay đổi rủi ro cao | Mất separation of duties | Independent approval theo policy |
| Approval không gắn với artifact/config revision | Nội dung sau duyệt có thể khác nội dung đã xem | Bind approval với revision, digest và execution plan |
| Không audit portal config | Khó truy nguyên thay đổi gây nhầm lẫn | Version hóa và ghi audit event riêng |
| Dùng credential quản trị lâu dài cho workflow | Phạm vi ảnh hưởng lớn khi bị lộ | Workload identity, least privilege và credential ngắn hạn |
| Break-glass không có expiry | Quyền khẩn cấp trở thành quyền thường trực | TTL, review sau sự cố và thu hồi tự động |
| Chỉ test allow case | Không phát hiện privilege escalation | Positive, negative và direct API tests |

## Câu hỏi tự kiểm tra

1. Vì sao quyền chỉnh presentation của portal cần tách khỏi quyền deploy hoặc thay đổi runtime production?
2. Thay đổi nào được xem là presentation-only và thay đổi nào thực chất sửa form contract hoặc execution behavior?
3. Role và scope khác nhau như thế nào? Vì sao chỉ có role `production-deployer` là chưa đủ?
4. RBAC và ABAC bổ trợ nhau ra sao trong việc giới hạn quyền theo service, môi trường và context?
5. Vì sao ẩn nút trên giao diện không thay thế được backend authorization?
6. Làm thế nào để tách danh tính requester, approver và workload identity thực thi?
7. Approval production cần gắn với revision, artifact digest và execution plan như thế nào?
8. Khi nào cần separation of duties và làm sao tránh tạo bottleneck approval?
9. Những kiểm thử nào phát hiện portal UI editor có thể gọi trực tiếp production API?
10. Break-glass cần điều kiện, scope, thời hạn và review nào?
11. Audit event cần lưu gì để phân biệt thay đổi giao diện, thay đổi workflow và production deployment?

Tách quyền chỉnh giao diện nền tảng khỏi quyền thay đổi production giúp IDP duy trì ranh giới trách nhiệm rõ ràng. Khi presentation, catalog, template, workflow, policy và production operation có role, scope, identity và audit riêng, nhóm nền tảng có thể cải thiện trải nghiệm portal mà không mở rộng quyền vận hành ngoài ý muốn; các thay đổi production vẫn đi qua quy trình được kiểm soát và có thể truy vết.
