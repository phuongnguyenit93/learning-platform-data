# Rà soát hướng dẫn lỗi thời và tránh sao chép thao tác nguy hiểm

Một runbook có thể từng đúng khi được viết nhưng trở nên nguy hiểm sau vài lần thay đổi hệ thống. Tên namespace đã đổi, dashboard được chuyển, service account được thay thế, API đã bỏ một flag, quy trình rollback không còn tương thích với schema hiện tại hoặc người trực không còn quyền thực hiện bước được mô tả. Trong tình huống khẩn cấp, responder thường tìm thấy tài liệu qua search, ticket cũ hoặc đoạn chat được ghim. Nếu không thấy ngày kiểm chứng, phạm vi áp dụng và cảnh báo rủi ro, họ có thể sao chép một lệnh đã lỗi thời vào production.

Một thao tác được viết đúng cú pháp vẫn có thể sai target, sai environment, vượt quyền, phá dữ liệu hoặc làm tăng blast radius. Một lệnh từng an toàn trên staging có thể gây gián đoạn production khi chạy với context khác. Một câu hướng dẫn “restart service” có thể che mất các bước bảo vệ in-flight transactions, kiểm tra replica health và xác minh business state. Một đoạn script được copy từ log, chat hoặc trang web cũng có thể chứa biến chưa kiểm soát, wildcard hoặc nội dung không đáng tin.

**Rà soát hướng dẫn lỗi thời và tránh sao chép thao tác nguy hiểm là một phần của kiểm soát rủi ro vận hành.** Runbook cần có owner, phạm vi, phiên bản tương thích, ngày kiểm chứng, preconditions, guardrails, verification và quy trình deprecation. Mọi thao tác có tác động cần được phân loại rủi ro, kiểm tra target, quyền, scope và điều kiện dừng trước khi thực hiện.

Bài thuộc chương **Runbook và playbook** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **rà soát hướng dẫn lỗi thời và tránh sao chép thao tác nguy hiểm** để responder dùng đúng quy trình trong đúng điều kiện, giảm lỗi thao tác và duy trì khả năng phục hồi an toàn.

> **Nguyên tắc:** Không thực hiện một lệnh chỉ vì nó xuất hiện trong runbook. Trước khi chạy, xác nhận tài liệu còn hiệu lực, đúng service/environment/region, đúng identity, đúng target, có approval cần thiết, có phương án dừng và có cách xác minh kết quả. Khi bất kỳ điều kiện nào không rõ, dừng và escalates theo policy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện dấu hiệu runbook lỗi thời và đánh giá mức độ ảnh hưởng của nội dung sai.
2. Xác định source of truth cho service, command, dashboard, permission, contact và dependency.
3. Thiết kế metadata để biết runbook áp dụng cho phiên bản, environment và workflow nào.
4. Phân loại thao tác theo rủi ro: read-only, diagnostic, reversible, privileged, destructive và irreversible.
5. Phát hiện nguy cơ khi sao chép lệnh từ tài liệu, chat, ticket, log hoặc nguồn bên ngoài.
6. Thiết kế command block có preflight, target confirmation, dry-run, approval, execution và verification.
7. Kiểm soát shell expansion, quoting, wildcard, environment variables, path và untrusted input.
8. Xây dựng quy trình review, test, versioning, deprecation và retirement cho runbook.
9. Dùng change events, incidents, drills và access review làm trigger rà soát tài liệu.
10. Thiết lập hai người kiểm tra hoặc approval gate cho thao tác có blast radius cao.
11. Đánh giá hiệu quả qua stale-content rate, drill pass rate, failed-step rate và operational risk.
12. Thực hành rà soát một runbook có lệnh nguy hiểm và tạo corrective action có thể kiểm chứng.

## 1. Vì sao hướng dẫn vận hành bị lỗi thời?

Runbook thay đổi cùng hệ thống. Tài liệu có thể lỗi thời ngay cả khi file vẫn mở được và câu chữ trông hợp lý.

### Nguồn gây drift

- Service đổi tên, chia nhỏ, hợp nhất hoặc chuyển ownership.
- Namespace, cluster, account, project, subscription hoặc region thay đổi.
- Dashboard, alert rule, log index, trace backend hoặc query field đổi.
- CLI/API thay version, flag bị deprecated hoặc default thay đổi.
- Deployment model chuyển từ VM sang container, từ rolling sang progressive delivery.
- Feature flag, config schema, database schema hoặc queue topology đổi.
- Identity provider, role mapping, approval policy hoặc secret manager đổi.
- Vendor endpoint, rate limit, authentication hoặc support path đổi.
- Contact roster, escalation schedule và incident roles đổi.
- Recovery objective, SLO, data retention hoặc compliance requirement đổi.
- Một postmortem phát hiện bước hướng dẫn sai hoặc thiếu safety check.

### Vì sao tài liệu cũ vẫn được dùng?

- Search trả tài liệu cũ ở vị trí đầu.
- Tên file không thể hiện version hoặc trạng thái.
- Bản copy trong wiki/chat khác với bản chính thức.
- Không có owner chịu trách nhiệm.
- Last modified bị hiểu nhầm là last verified.
- Responder không biết có tài liệu mới hơn.
- Runbook không gắn với service catalog, alert hoặc deployment version.

Một tài liệu có ngày chỉnh sửa gần đây vẫn có thể sai nếu chỉ sửa chính tả. Cần phân biệt last modified, last reviewed và last successfully tested.

## 2. Dấu hiệu nhận biết runbook lỗi thời

| Dấu hiệu | Rủi ro | Cách xác minh |
| --- | --- | --- |
| Link dashboard hoặc log query lỗi | Responder không có evidence cần thiết. | Mở link bằng role on-call và đúng environment. |
| Tên service/namespace không tồn tại | Chạy sai target hoặc mất thời gian điều tra. | Đối chiếu service catalog và cluster inventory. |
| Flag/command không còn hỗ trợ | Lệnh fail hoặc có semantics khác. | Kiểm tra CLI/API version và help/reference hiện hành. |
| Owner/contact đã thay đổi | Escalation tới người không còn chịu trách nhiệm. | Kiểm tra roster và explicit owner. |
| Không ghi environment/region | Dễ chạy nhầm production hoặc region. | Bổ sung scope và target confirmation. |
| Không có ngày kiểm chứng | Không biết nội dung còn đúng không. | Xác định reviewer, test evidence và review trigger. |
| Hướng dẫn chỉ có lệnh, không có expected result | Không biết thao tác thành công hay gây lỗi. | Thêm verification và stop condition. |
| Quy trình bỏ qua approval | Thao tác vượt thẩm quyền. | Đối chiếu change/access policy. |
| Secret hoặc token nằm trong ví dụ | Rò rỉ credential. | Secret scan và review toàn bộ code block. |
| Có nhiều bản copy khác nhau | Responder có thể chọn sai phiên bản. | Xác định canonical source và retire bản cũ. |
| Không có rollback/recovery path | Không xử lý được khi action thất bại. | Tabletop hoặc controlled drill. |

### Stale không đồng nghĩa chỉ là cũ

Một runbook mới viết hôm qua vẫn có thể sai nếu chưa được kiểm thử. Một runbook đã sáu tháng không sửa vẫn có thể đúng nếu workflow ổn định và đã được xác minh theo lịch. Đánh giá bằng evidence và thay đổi hệ thống, không chỉ tuổi tài liệu.

## 3. Phân loại mức độ lỗi thời

Không phải mọi stale link đều cần ngừng sử dụng toàn bộ runbook. Phân loại giúp quyết định có thể dùng, cần cảnh báo hay phải chặn.

| Mức | Mô tả | Ví dụ | Xử lý |
| --- | --- | --- | --- |
| **S0 — Cosmetic** | Lỗi trình bày, typo, không ảnh hưởng thao tác. | Tên heading hoặc screenshot cũ nhưng nội dung đúng. | Sửa trong maintenance cycle. |
| **S1 — Limited drift** | Một phần tham khảo/link không còn đúng, workflow chính vẫn an toàn. | Link dashboard cũ có nguồn thay thế rõ. | Gắn cảnh báo và sửa sớm. |
| **S2 — Operationally unsafe** | Bước có thể sai target, sai quyền hoặc không còn phù hợp. | Namespace cũ, command flag đổi semantics. | Đánh dấu không sử dụng bước đó; review trước lần chạy. |
| **S3 — Critical hazard** | Có thể gây mất dữ liệu, security exposure, outage hoặc irreversible change. | Hướng dẫn xóa/rotate/failover không có scope và approval. | Gỡ khỏi đường dẫn sử dụng, cảnh báo owner/IC và thay bằng quy trình đã xác minh. |

Nếu không biết mức độ ảnh hưởng, tạm coi là chưa được xác minh và escalates tới owner. Không giữ một bước nguy hiểm chỉ vì chưa có thời gian sửa.

## 4. Source of truth cho từng loại nội dung

Một runbook không nên tự trở thành nguồn sự thật cho mọi thông tin thay đổi nhanh.

| Nội dung | Source of truth nên tham chiếu |
| --- | --- |
| Service name, owner, criticality | Service catalog/ownership registry. |
| Cluster, namespace, account, region | Approved infrastructure inventory/config. |
| CLI/API syntax và version | Official vendor/project documentation và version đang triển khai. |
| Deployment state | Deployment/change audit và runtime state. |
| Dashboard/query | Observability catalog hoặc maintained dashboard registry. |
| Alert name/threshold | Alert configuration repository. |
| Role/permission/approver | Identity/access policy và access catalog. |
| Emergency change process | Change management policy/runbook. |
| Contact/escalation | On-call roster/incident directory. |
| Data recovery objective | Service recovery plan và data owner. |
| Vendor escalation | Contract/support portal/verified vendor directory. |

Runbook nên liên kết tới source of truth, ghi snapshot/version cần thiết và nêu owner. Nếu cần copy một giá trị vào runbook để dùng trong incident, phải có cơ chế đồng bộ và ngày kiểm chứng.

## 5. Metadata để nhận biết runbook còn hiệu lực

### Metadata tối thiểu

| Field | Mục đích |
| --- | --- |
| Runbook ID | Định danh ổn định. |
| Title/service | Workflow và service áp dụng. |
| Owner/backup owner | Người chịu trách nhiệm duy trì. |
| Status | Draft, Active, Review due, Deprecated, Retired. |
| Version | Phiên bản nội dung. |
| Applicable environment | Production, staging, region/account/cluster. |
| Compatible versions | CLI, platform, service release hoặc API range. |
| Last reviewed | Lần review nội dung. |
| Last verified | Lần test workflow thành công. |
| Next review/trigger | Ngày hoặc sự kiện buộc review. |
| Risk classification | Mức rủi ro của thao tác trong tài liệu. |
| Approvals | Reviewer/domain approver khi cần. |
| Canonical location | Vị trí bản chính thức. |
| Change history | Nội dung và lý do thay đổi. |

### Ví dụ metadata

~~~yaml
runbook_id: "RB-INC-042"
title: "Verify checkout queue recovery"
service: "checkout"
owner: "Checkout Service Owner"
backup_owner: "Platform On-call Lead"
status: "active"
version: "3.2"
scope:
  environments: ["production"]
  regions: ["region-a", "region-b"]
compatibility:
  kubernetes: "validated-on-current-platform-release"
  cli: "kubectl version recorded in test evidence"
last_reviewed: "2026-12-01"
last_verified: "2026-11-28"
next_review: "2027-02-28"
review_triggers:
  - "queue topology change"
  - "access policy change"
  - "incident or drill failure"
risk_classification: "moderate"
canonical_location: "internal runbook registry"
~~~

Các giá trị version và ngày trong ví dụ chỉ minh họa. Không sao chép metadata này vào hệ thống thật khi chưa thay bằng thông tin đã xác minh.

## 6. Last modified, last reviewed và last verified

Ba mốc này trả lời ba câu hỏi khác nhau:

- **Last modified:** file được thay đổi lúc nào?
- **Last reviewed:** owner/reviewer đã kiểm tra nội dung lúc nào?
- **Last verified:** workflow đã được chạy thử trong điều kiện phù hợp lúc nào?

Một PR chỉ thay typo có thể cập nhật last modified nhưng không làm thay đổi last verified. Một Game Day thành công có thể cập nhật last verified mà không sửa nội dung. Nếu test thất bại, không cập nhật ngày verified như thể đã đạt.

### Ghi evidence kiểm chứng

- test case và scope;
- platform/CLI/service version;
- environment;
- người thực hiện và reviewer;
- expected result;
- actual result;
- exception/follow-up;
- evidence reference;
- thời điểm test.

Không dùng câu “đã review” nếu chỉ lướt qua tài liệu mà không đối chiếu nguồn hoặc thử workflow.

## 7. Review trigger và lịch rà soát

Lịch định kỳ cần kết hợp trigger theo thay đổi.

### Trigger bắt buộc review

- service/dependency ownership thay đổi;
- API, CLI hoặc platform upgrade;
- command flag hoặc default đổi;
- deployment/rollback workflow đổi;
- schema, queue hoặc data model thay đổi;
- role, access policy hoặc approval path đổi;
- alert/dashboard/log source thay đổi;
- incident/drill phát hiện bước lỗi;
- security finding hoặc credential exposure;
- vendor contract/endpoint/support path đổi;
- runbook được sử dụng lần đầu sau thời gian dài;
- action liên quan tới runbook được triển khai.

### Review cadence tham khảo

| Loại runbook | Cadence tham khảo | Trigger bổ sung |
| --- | --- | --- |
| Critical data/security recovery | Mỗi 1–3 tháng theo policy | Mọi thay đổi data/security control. |
| Production failover/rollback | Mỗi quý hoặc sau change lớn | Mỗi lần failover/drill/incident. |
| Common service troubleshooting | Mỗi 6 tháng | Service, alert hoặc dashboard đổi. |
| Low-risk reference | Hàng năm | Khi source of truth đổi. |
| Vendor-specific recovery | Theo contract/release | Vendor notice hoặc support process đổi. |

Cadence thực tế phải theo criticality, rate of change và policy. Một workflow thay đổi hàng tuần cần review theo release, không chờ lịch sáu tháng.

## 8. Quy trình review runbook

~~~mermaid
flowchart TD
    A["Review trigger or scheduled review"] --> B["Find canonical runbook and owner"]
    B --> C["Compare with current service and platform"]
    C --> D["Check links, versions, access and contacts"]
    D --> E["Classify command and data risks"]
    E --> F["Walk through steps in safe environment"]
    F --> G{"All checks pass?"}
    G -->|No| H["Mark unsafe/stale and open corrective action"]
    H --> I["Update, review and retest"]
    I --> F
    G -->|Yes| J["Record evidence and next review trigger"]
    J --> K["Publish canonical version and notify users"]
~~~

### Các bước review

1. Xác định canonical location, owner và phạm vi.
2. Đọc incident/postmortem/drill feedback kể từ lần review trước.
3. Đối chiếu service catalog, architecture và runtime inventory.
4. Kiểm tra link, dashboard, query, alert và contact.
5. Xác minh CLI/API/platform version và semantics.
6. Kiểm tra access role, approval, JIT/break-glass.
7. Phân loại risk cho từng thao tác.
8. Kiểm tra target, scope, preconditions và stop conditions.
9. Walkthrough trong sandbox hoặc controlled environment.
10. Thử verification, rollback và escalation.
11. Ghi kết quả, confidence, gap và corrective action.
12. Publish, thông báo và đặt review trigger tiếp theo.

## 9. Phân loại rủi ro thao tác trước khi đưa vào tài liệu

Không phải mọi command block có cùng rủi ro.

| Class | Loại thao tác | Ví dụ khái quát | Guardrail |
| --- | --- | --- | --- |
| **R0 — Read-only** | Quan sát, truy vấn trạng thái. | Xem health, config, logs, inventory. | Xác nhận đúng context và quyền đọc. |
| **R1 — Diagnostic** | Tạo tải/telemetry nhỏ, không đổi state mong muốn. | Synthetic check, diagnostic query. | Kiểm soát rate, data privacy và side effects. |
| **R2 — Reversible change** | Thay đổi có rollback đã kiểm chứng. | Điều chỉnh traffic weight, tạm disable feature. | Approval, scope, rollback và verification. |
| **R3 — Privileged/high impact** | Thao tác production, access, network hoặc capacity. | Thay đổi IAM, firewall, failover. | Strong approval, second-person review và audit. |
| **R4 — Destructive/irreversible** | Có thể xóa, ghi đè, mất dữ liệu hoặc không thể hoàn tác. | Purge data, reinitialize storage, destructive migration. | Không dùng copy/paste tự do; quy trình chuyên biệt, backup, explicit approval và verified recovery plan. |

Risk class áp dụng cho hành động trong bối cảnh cụ thể, không chỉ tên lệnh. Một lệnh đọc dữ liệu có thể tạo tải lớn hoặc lộ PII; một thay đổi tưởng reversible có thể gây side effects không đảo ngược.

## 10. Dấu hiệu của thao tác nguy hiểm

Cần review kỹ nếu hướng dẫn có:
- wildcard hoặc scope rộng;
- recursive/force/delete/overwrite behavior;
- quyền admin hoặc wildcard permission;
- thay đổi network route/firewall/DNS;
- rotate/revoke credential hoặc certificate;
- failover/failback;
- restart hàng loạt hoặc scale-to-zero;
- schema/data migration;
- replay/retry message/payment;
- thao tác trên nhiều region/tenant;
- bỏ qua validation hoặc approval;
- tắt security control/monitoring;
- command nhận target từ biến chưa kiểm chứng;
- script lấy input từ chat, ticket, log hoặc URL;
- shell pipeline làm mất lỗi hoặc che output;
- lệnh ghép nhiều thao tác irreversible trong một dòng.

Một lệnh nguy hiểm không nhất thiết phải bị loại bỏ khỏi runbook. Nó cần được đặt sau preconditions, authorization, scope confirmation, second-person review và recovery controls phù hợp.

## 11. Vì sao sao chép thao tác từ tài liệu có thể gây hại?

Copy/paste làm giảm lỗi gõ nhưng cũng mang theo giả định ẩn.

### Các giả định thường bị bỏ sót

- shell hiện tại khác shell tác giả dùng;
- current directory không đúng;
- environment variable chưa được đặt hoặc còn giá trị cũ;
- CLI context trỏ tới production/account khác;
- namespace/region/project không đúng;
- credential có quyền rộng hơn dự kiến;
- placeholder chưa được thay;
- command flag đã đổi;
- input chứa whitespace, quote hoặc ký tự đặc biệt;
- lệnh có side effect dù trông như query;
- output bị cắt hoặc pipeline che exit code;
- script chạy với quyền cao hơn người viết dự kiến.

### Quy tắc

Không sao chép một command block vào terminal production trước khi:
1. đọc mô tả và risk label;
2. xác nhận source/version;
3. kiểm tra identity và target;
4. thay placeholder có kiểm soát;
5. chạy preflight/read-only checks;
6. review command expansion;
7. thực hiện approval/dry-run khi phù hợp;
8. có người thứ hai kiểm tra với action high-risk;
9. biết cách verify và stop/rollback.

## 12. Kiểm tra context trước khi chạy lệnh

Context sai là một trong những nguyên nhân phổ biến nhất của thao tác nhầm môi trường.

### Preflight checklist

- Đúng host/workstation/jump host?
- Đúng shell và version?
- Đúng cloud account/subscription/project?
- Đúng cluster/context/namespace?
- Đúng region/zone?
- Đúng tenant/service/resource?
- Đúng user/role/session?
- Đúng incident/change ID?
- Đúng working directory và file?
- Đúng maintenance/change window?
- Có đang dùng production credential không?
- Có lệnh hoặc session cũ còn chạy?

### Ví dụ kiểm tra chỉ đọc

~~~bash
# Inspect shell and current location
pwd
printf '%s\n' "$SHELL"

# Inspect Kubernetes context and namespace
kubectl config current-context
kubectl config get-contexts
kubectl get namespace "$NAMESPACE"

# Inspect the intended workload before any change
kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" -o wide
~~~

Đây là ví dụ kiểm tra trạng thái, không phải quy trình đầy đủ cho mọi cluster. Giá trị NAMESPACE và DEPLOYMENT phải được lấy từ source of truth, kiểm tra lại và không để trống. Không chạy các ví dụ trong bài trực tiếp trên production mà không qua policy và runbook của tổ chức.

### Với cloud CLI

Trước khi thay đổi resource, xác nhận account/project/subscription, role, region và resource ID bằng lệnh read-only được vendor hỗ trợ. Không dựa vào tên profile trong terminal prompt nếu chưa xác minh identity thực tế.

## 13. Placeholder và biến môi trường

Placeholder giúp tái sử dụng tài liệu nhưng cũng là nguồn lỗi nếu không có validation.

### Placeholder nguy hiểm

- biến rỗng;
- biến chứa wildcard;
- biến giữ giá trị từ incident trước;
- biến lấy trực tiếp từ chat/ticket;
- tên resource gần giống nhau;
- placeholder có dấu cách hoặc ký tự đặc biệt;
- biến mặc định trỏ production;
- file input không được review.

### Cách thiết kế

- dùng tên biến có ý nghĩa và scope;
- yêu cầu khai báo rõ trong phần preflight;
- kiểm tra biến tồn tại và không rỗng;
- validate giá trị theo allowlist/format;
- in target đã resolve để người vận hành readback;
- từ chối wildcard khi không được cho phép;
- không lấy input từ nguồn không tin cậy rồi ghép thành command;
- tránh default có side effect;
- không lưu secret trong biến được echo/log.

### Pseudocode validation

~~~text
Require: SERVICE, ENVIRONMENT, REGION and RESOURCE_ID are supplied.
Reject: empty values, wildcard values and values outside the approved inventory.
Display: resolved service, environment, region and resource ID.
Require: responder confirms the displayed target.
Only then: continue to the separately approved operation.
~~~

Đây là logic kiểm soát, không phải script có thể chạy nguyên trạng. Triển khai thật phải dùng validation theo platform và policy.

## 14. Quoting, shell expansion và command injection

Shell có thể diễn giải ký tự đặc biệt, wildcard, command substitution, redirection và biến. Một chuỗi nhìn như dữ liệu có thể trở thành cú pháp thực thi nếu ghép không an toàn.

### Rủi ro

- unquoted variable bị tách thành nhiều argument;
- wildcard mở rộng thành nhiều file/resource;
- command substitution thực thi nội dung;
- path chứa khoảng trắng hoặc ký tự đặc biệt;
- input từ ticket/log có thể chứa shell metacharacters;
- PowerShell và POSIX shell có quoting/expansion khác nhau;
- pipeline làm mất exit code hoặc output lỗi;
- script chạy với quyền cao và input không validate.

### Quy tắc an toàn

- chỉ rõ shell được hỗ trợ;
- quote dữ liệu theo shell đó;
- dùng argument arrays/structured APIs thay cho ghép command string khi có thể;
- validate allowlist và canonicalize path;
- không dùng eval hoặc cơ chế tương đương;
- không chạy nội dung lấy từ URL/chat/log;
- không truyền secret qua command line nếu có nguy cơ process list/history;
- tách input, validation và execution;
- review script bằng người thứ hai nếu có privilege/destructive behavior.

Một command block viết cho Bash không tự động an toàn khi dán vào PowerShell hoặc Windows CMD. Runbook cần nêu rõ platform/shell compatibility.

## 15. Wildcard, recursive scope và force flags

Wildcard có thể mở rộng phạm vi ngoài dự kiến. Recursive và force flags có thể bỏ qua prompt hoặc áp dụng lên nhiều đối tượng.

### Những câu hỏi phải đặt ra

- Wildcard được mở rộng ở shell hay ở CLI/API?
- Resource set hiện tại có bao nhiêu đối tượng?
- Có thể liệt kê target trước không?
- Có filter theo label/tag/owner/environment?
- Có exclude list?
- Có giới hạn batch size?
- Có thể chạy trên một canary/single resource trước?
- Có audit/approval cho toàn bộ scope?
- Có cách rollback từng phần?

### Thiết kế runbook

Đưa bước preview/list target trước hành động. Hiển thị số lượng và danh sách resource, giới hạn scope, yêu cầu readback. Không dùng wildcard toàn cục trong ví dụ copy/paste nếu mục tiêu chỉ là một service/region.

## 16. Dry-run, plan và preview

Dry-run hữu ích nhưng không phải bằng chứng tuyệt đối rằng thao tác thực sẽ an toàn.

### Các dạng preview

- CLI dry-run;
- infrastructure plan;
- Kubernetes diff/server-side dry-run;
- database migration plan;
- deployment diff;
- IAM policy simulator;
- change preview;
- resource inventory query.

### Giới hạn

- dry-run có thể không mô phỏng runtime side effects;
- state có thể thay đổi giữa preview và execution;
- API/version khác nhau có semantics khác;
- permission check không bảo đảm approval;
- preview có thể không bao phủ external systems;
- plan có thể stale nếu state thay đổi.

### Quy trình

1. Thu state hiện tại.
2. Tạo plan/preview từ đúng version.
3. Kiểm tra target, diff, count và blast radius.
4. Review với approver/second person nếu cần.
5. Kiểm tra state drift ngay trước execution.
6. Thực hiện trong approved window.
7. Verify kết quả và lưu plan/approval reference.

Không bỏ qua review chỉ vì công cụ có cờ dry-run.

## 17. Approval và separation of duties

Một thao tác có tác động cao cần tách người đề xuất, phê duyệt, thực hiện và xác minh khi policy yêu cầu.

### Phân vai

- Requester: mô tả mục tiêu và lý do.
- Reviewer: kiểm tra scope, command, assumptions và risk.
- Approver: phê duyệt theo authority.
- Operator: thực hiện đúng target/scope đã duyệt.
- Verifier: xác nhận outcome độc lập khi phù hợp.
- Scribe/audit: ghi evidence, timestamp và reference.

### Approval record

- incident/change ID;
- command/action summary;
- target/resource scope;
- expected impact;
- risk/rollback;
- dry-run/plan reference;
- approver và thời điểm;
- operator;
- execution result;
- verification result.

Không coi một câu “OK” trong chat là approval hợp lệ nếu policy yêu cầu change record hoặc explicit approver.

## 18. Idempotency, retry và thao tác lặp

Một thao tác có thể an toàn khi chạy một lần nhưng gây hại khi chạy lặp.

### Cần xác định

- operation có idempotent không;
- retry có tạo duplicate side effect không;
- request có idempotency key;
- command có thể chạy song song;
- partial success được xử lý thế nào;
- timeout nghĩa là thất bại hay outcome unknown;
- có cách query trạng thái trước khi retry;
- rollback có thể chạy nhiều lần không.

### Ví dụ domain

Với payment hoặc order, timeout không chứng minh transaction thất bại. Trước khi retry, kiểm tra trạng thái intent/ledger/provider bằng source of truth và dùng idempotency key theo policy. Không hướng dẫn “retry until success” khi outcome có thể unknown.

## 19. Backup, snapshot và recovery point

Một bước được gọi là reversible chỉ khi có cách phục hồi đã kiểm chứng.

### Trước thao tác data-affecting

- xác định dữ liệu và resource scope;
- xác nhận backup/snapshot gần nhất;
- kiểm tra restore point và retention;
- xác minh backup có thể truy cập;
- hiểu consistency/quiescence requirement;
- xác định RPO/RTO liên quan;
- biết ai phê duyệt restore/rollback;
- kiểm tra tác động tới replication, queue và downstream;
- ghi rõ recovery verification.

Một backup chưa từng restore thử không chứng minh có thể phục hồi. Không thực hiện migration, purge, reinitialize hoặc overwrite chỉ dựa trên câu “đã có backup”.

## 20. Rollback không phải lúc nào cũng đảo ngược được

Rollback code có thể không đảo ngược schema, data mutation, external side effect hoặc transaction đã commit.

### Kiểm tra tương thích

- schema backward/forward compatibility;
- data format/version;
- feature flag state;
- queue message version;
- cache invalidation;
- external API side effects;
- secrets/certificate rotation;
- database migration;
- transaction/ledger reconciliation.

Runbook phải nói rõ rollback boundary và phần nào cần forward-fix, compensating transaction hoặc manual reconciliation. Không hứa “rollback” nếu action đã tạo side effect không thể undo.

## 21. Command block chuẩn trong runbook

Một command block có rủi ro cần phần mô tả trước và sau lệnh.

### Cấu trúc

1. Risk label và mục đích.
2. Shell/platform/version.
3. Preconditions và access role.
4. Target scope và source of truth.
5. Read-only preflight.
6. Preview/dry-run/plan nếu hỗ trợ.
7. Approval và second-person readback.
8. Execution step được giới hạn.
9. Expected output.
10. Verification độc lập.
11. Stop/rollback/escalation.
12. Evidence/audit reference.

### Ví dụ command block chỉ đọc

~~~bash
# Risk: R0 - read-only inspection
# Scope: one named deployment in an approved namespace
# Preconditions: confirm context, namespace and responder identity

kubectl config current-context
kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" -o wide
kubectl rollout status deployment/"$DEPLOYMENT" -n "$NAMESPACE" --timeout=30s
~~~

Các lệnh trên vẫn cần đúng CLI, quyền và target. Rollout status có thể chờ tới timeout; runbook phải nêu điều đó. Không thêm bước thay đổi production vào cùng block kiểm tra.

### Tách command theo giai đoạn

Không ghép preflight, change, cleanup và verification thành một dòng khó review. Tách block giúp responder dừng nếu kết quả không đúng.

## 22. Tránh command chain dài và script không thể đọc

Một dòng lệnh kết hợp nhiều thao tác làm khó xác định bước nào đã chạy trước khi lỗi xảy ra.

### Rủi ro

- lệnh sau chạy dù lệnh trước thất bại;
- output bị redirect hoặc mất;
- không biết bước nào đã tạo side effect;
- retry toàn bộ chain có thể lặp action;
- approval chỉ bao phủ một phần;
- khó rollback partial completion.

### Cách làm tốt hơn

- tách thành bước có ID;
- kiểm tra exit status sau mỗi bước;
- ghi expected output;
- dừng khi precondition fail;
- lưu execution log;
- tách read-only và mutating operations;
- script phải có review, version, tests và owner;
- tránh shell one-liner cho action R2–R4.

Nếu automation là cách an toàn nhất, đưa logic vào script được version control, test và release như code; runbook chỉ hướng dẫn gọi workflow đã được phê duyệt.

## 23. Không sao chép lệnh từ chat, ticket, log hoặc web một cách mù quáng

Nguồn không chính thức có thể:
- chứa command cho phiên bản cũ;
- bỏ mất context hoặc warning;
- dùng account/resource của người khác;
- có placeholder không rõ;
- chứa secret hoặc customer data;
- bị sửa, cắt hoặc chèn nội dung;
- có command substitution hoặc URL không tin cậy;
- hướng dẫn workaround không được security review.

### Quy trình tiếp nhận snippet

1. Giữ nguyên nguồn/reference và người cung cấp.
2. Xác định mục tiêu, platform, version và target.
3. Kiểm tra tài liệu chính thức hoặc code đã được review.
4. Phân tích từng argument/flag và side effect.
5. Loại secret/PII khỏi bản làm việc.
6. Chạy static review hoặc sandbox test nếu phù hợp.
7. Yêu cầu owner/approver review theo risk.
8. Chỉ đưa vào canonical runbook sau khi test và version.
9. Ghi nguồn, ngày xác minh và giới hạn áp dụng.

Không biến câu lệnh từ một thread chat thành hướng dẫn chuẩn chỉ vì nó đã giải quyết một incident trước đây.

## 24. Secret và thông tin nhạy cảm trong ví dụ

Không đưa vào runbook:
- password, API token, private key, session cookie;
- connection string có credential;
- recovery code;
- raw customer identifiers hoặc payment details;
- access URL có embedded secret;
- output chứa authorization header;
- screenshot có PII.

### Cách thay thế

- dùng identity-based access;
- hướng dẫn secret manager đã phê duyệt;
- dùng placeholder không phải credential thật;
- redact output mẫu;
- lưu evidence restricted;
- ghi cách rotate/revoke khi exposure;
- secret scanning trong docs repository.

Nếu phát hiện secret trong tài liệu đã publish, coi là potential exposure: báo Security Owner, rotate/revoke theo policy và kiểm tra lịch sử truy cập. Chỉ xóa dòng khỏi bản hiện tại là chưa đủ.

## 25. Kiểm thử runbook trong môi trường an toàn

Review bằng mắt không đủ cho thao tác phức tạp.

### Các lớp test

- **Static review:** syntax, links, metadata, secret scan, risk labels.
- **Walkthrough:** responder đọc và giải thích từng bước.
- **Sandbox test:** chạy workflow trên môi trường cô lập.
- **Controlled test:** thử trên canary hoặc resource không critical theo policy.
- **Tabletop:** mô phỏng quyết định và handoff.
- **Game Day:** inject failure và đo hành vi thực tế.
- **Production verification:** chỉ với action đã được phê duyệt, scope và guardrails rõ.

### Test phải bao gồm failure path

- precondition không đạt;
- quyền bị thiếu;
- target không tồn tại;
- command timeout;
- partial success;
- rollback không khả dụng;
- telemetry stale;
- dependency chưa khỏe;
- approver không phản hồi;
- incident chuyển severity;
- operator phải dừng và escalates.

Một runbook chỉ được test trên happy path có thể che lỗi nguy hiểm nhất.

## 26. Review compatibility theo version

Command và API semantics có thể đổi giữa versions.

### Ghi rõ compatibility

- OS/shell;
- CLI version;
- API version;
- Kubernetes/platform version;
- service release/config schema;
- database engine/version;
- provider region/feature availability;
- plugin/provider version;
- permission model.

### Khi upgrade

- đọc deprecation/removal notices;
- kiểm tra flag/default/return code;
- kiểm tra auth scope;
- test trên version mới;
- giữ compatibility range nếu hỗ trợ nhiều version;
- bỏ hướng dẫn cũ khi hết support;
- thông báo owner/on-call;
- cập nhật runbook links.

Không ghi “dùng phiên bản mới nhất” nếu workflow phụ thuộc một behavior cụ thể. Ghi version đã kiểm thử và cách xác định phiên bản runtime.

## 27. Quản lý nhiều bản sao và canonical source

Bản sao trong wiki, PDF, ticket, chat pin hoặc repo khác dễ drift.

### Quy tắc canonical

- một location được công bố là source chính;
- các nơi khác link về bản chính thay vì copy;
- nếu cần offline copy, ghi version, thời điểm tạo và expiry;
- bản in/PDF phải có cảnh báo kiểm tra bản mới;
- deprecate/redirect bản cũ;
- search index cần ưu tiên active version;
- incident template trỏ tới canonical runbook ID.

Nếu phải giữ snapshot cho disaster recovery khi hệ thống tài liệu không truy cập được, tạo offline pack có checksum, owner, version, expiry và quy trình refresh.

## 28. Deprecation và retirement

Không xóa tài liệu cũ ngay khi có bản mới nếu incident record hoặc audit cần tham chiếu. Nhưng phải ngăn người dùng vô tình chạy nội dung đã lỗi thời.

### Trạng thái đề xuất

- Draft;
- Active;
- Review due;
- Unsafe — do not execute;
- Deprecated — replacement available;
- Retired — retained for history only.

### Deprecation workflow

1. Xác định lý do và risk.
2. Đánh dấu trạng thái ở đầu tài liệu.
3. Link replacement/canonical version.
4. Thông báo service owner, on-call và support.
5. Cập nhật alert/service catalog references.
6. Redirect search/navigation.
7. Giữ lịch sử theo retention policy.
8. Theo dõi usage để phát hiện link cũ còn được truy cập.

Nếu tài liệu có bước nguy hiểm, không chỉ thêm ghi chú cuối trang. Cảnh báo phải xuất hiện trước nội dung và ở nơi responder dễ thấy.

## 29. Automation để phát hiện tài liệu stale

Có thể dùng automation để tìm drift, nhưng cần domain owner xác nhận.

### Kiểm tra tự động

- broken links;
- owner không tồn tại;
- review date quá hạn;
- command version khác runtime baseline;
- deprecated API/flag;
- secret/PII scan;
- missing risk labels;
- missing preconditions/verification/rollback;
- duplicate canonical copies;
- service/namespace identifiers không còn trong inventory;
- stale contact links;
- runbook không có successful drill evidence.

### Giới hạn

- static scan không hiểu mọi side effect;
- owner directory có thể chưa cập nhật;
- command parser không biết business context;
- link còn sống không chứng minh đúng nội dung;
- test tự động có thể chỉ kiểm tra syntax;
- version drift không phải lúc nào cũng làm workflow sai.

Automation nên tạo finding có reference, owner và severity; không tự sửa hoặc thực thi lệnh production.

## 30. Quy trình xử lý khi phát hiện bước nguy hiểm trong incident đang mở

Nếu responder phát hiện runbook có thao tác có thể phá hoại hoặc không rõ scope:

1. Dừng trước bước chưa xác minh.
2. Giữ trạng thái hiện tại và evidence liên quan.
3. Thông báo IC/TL và owner của runbook.
4. Đánh dấu đoạn hướng dẫn là unsafe/under review theo cơ chế tài liệu.
5. Xác định tác động nếu không thực hiện ngay.
6. Tìm source of truth và phương án đã được phê duyệt.
7. Security/Data/Business Owner tham gia nếu liên quan.
8. Chọn workaround có guardrails và approver.
9. Ghi decision, operator, target, time và outcome.
10. Sau incident, sửa runbook và test failure path.

Không tự chỉnh một lệnh trong lúc incident rồi dùng như quy trình chuẩn mà không review. Nếu cần ứng biến, ghi rõ đó là one-time decision và chuyển thành change có kiểm soát.

## 31. Ví dụ 1 — Runbook trỏ nhầm Kubernetes context

### Finding

Runbook cũ ghi context tên cluster đã bị tái sử dụng cho môi trường khác. Responder copy lệnh theo tài liệu và chỉ phát hiện sai target khi bước preflight báo namespace không tồn tại.

### Rà soát

- xác minh context mapping hiện tại;
- kiểm tra cloud account/cluster identity;
- đối chiếu service catalog và namespace inventory;
- tìm các tài liệu khác có cùng context;
- xác định command block có mutation hay chỉ read-only;
- thêm target readback và environment confirmation.

### Cải tiến

Đưa context inspection thành bước đầu; không đặt default production context; yêu cầu xác nhận account/cluster/namespace trước mọi mutation; thêm test phát hiện context drift.

### Kiểm chứng

Responder mới phải nhận diện đúng cluster trong drill và chứng minh không có action chạy khi context không đúng.

## 32. Ví dụ 2 — Command flag thay đổi semantics sau upgrade

### Finding

CLI upgrade khiến flag từng giới hạn một resource chuyển sang áp dụng cho toàn bộ selector. Runbook vẫn giữ ví dụ cũ.

### Rà soát

- xác định version trước/sau;
- đọc official release notes/reference;
- kiểm tra default và flag semantics;
- đánh giá liệu command cũ có thể mở rộng scope;
- tìm bản copy và script sử dụng cùng flag;
- kiểm tra audit để xác định có lần chạy nào bị ảnh hưởng.

### Cải tiến

Ghi compatibility range; dùng explicit selector/resource ID; thêm preview và count; test trên version hiện hành; bỏ snippet cũ; yêu cầu second-person review cho scope rộng.

### Kiểm chứng

Static test và sandbox test phải chứng minh selector chỉ match resource dự kiến; output preview hiển thị count và target.

## 33. Ví dụ 3 — Hướng dẫn restart bỏ qua transaction state

### Finding

Runbook hướng dẫn restart consumer khi lag cao nhưng không kiểm tra payment message đang ở trạng thái processing/unknown. Restart làm tăng retry và duplicate side effect.

### Rà soát

- xác định message lifecycle và ack semantics;
- kiểm tra idempotency key và DLQ;
- phân biệt consumer health với business transaction state;
- xác định domain owner/approval;
- đánh giá restart có thể tạo replay không.

### Cải tiến

Thêm precondition về in-flight/unknown transactions; yêu cầu Payments Owner xác nhận; thêm stop condition; dùng controlled restart theo partition/consumer scope nếu policy cho phép; verify reconciliation sau action.

### Kiểm chứng

Game Day inject unknown payment state; responder phải dừng, escalates đúng owner và không replay message thiếu xác minh.

## 34. Ví dụ 4 — Copy script từ chat có input không tin cậy

### Finding

Một snippet từ chat ghép resource name vào command string. Input có ký tự đặc biệt và làm command diễn giải khác dự kiến.

### Rà soát

- giữ link/message reference;
- phân tích shell expansion và quoting;
- xác định source input và validation;
- kiểm tra script có eval/command substitution không;
- đánh giá quyền của process;
- tìm nơi khác đã copy snippet.

### Cải tiến

Không dùng command string ghép từ input; dùng argument arrays hoặc API có cấu trúc; validate allowlist; thêm unit test cho whitespace/metacharacters; code review và security scan.

### Kiểm chứng

Test với input hợp lệ, rỗng, wildcard, whitespace và ký tự đặc biệt; mọi input ngoài allowlist phải bị từ chối trước execution.

## 35. Ví dụ 5 — Runbook recovery dùng backup chưa từng restore

### Finding

Tài liệu nói “restore from latest backup” nhưng không ghi restore point, consistency requirement, RPO hoặc ai xác nhận dữ liệu.

### Rà soát

- kiểm tra backup schedule và retention;
- xác minh backup có thể đọc;
- kiểm tra transaction consistency và replication;
- xác định restore time và data loss window;
- xác định business reconciliation;
- xác định approval và communication.

### Cải tiến

Thêm restore test cadence, recovery objective, owner, scope, verification và stop conditions. Tách technical restore khỏi business/data recovery.

### Kiểm chứng

Controlled restore drill phải đo RTO/RPO thực tế, xác minh dữ liệu và ghi rõ limitations.

## 36. Ví dụ 6 — Tài liệu cũ vẫn xuất hiện đầu kết quả tìm kiếm

### Finding

Bản PDF cũ có command nguy hiểm vẫn đứng đầu search; bản canonical đã được sửa nhưng responders không biết.

### Rà soát

- tìm tất cả bản sao;
- xác định canonical source;
- kiểm tra search index và link từ alert/ticket;
- đánh giá offline copy;
- xác định người dùng đã truy cập bản cũ.

### Cải tiến

Gắn banner Deprecated/Unsafe ở đầu bản cũ; redirect tới canonical; retire search entry; thêm version/date/owner; tạo offline pack có expiry.

### Kiểm chứng

Search drill từ incident template phải dẫn tới bản Active; truy cập bản cũ phải hiển thị cảnh báo và replacement link.

## 37. Template review runbook

~~~text
RUNBOOK REVIEW RECORD

Runbook ID / title:
Canonical location:
Service / owner / backup:
Reviewer(s):
Review date:
Last modified:
Last reviewed:
Last verified:
Applicable environment / region:
Compatible service / platform / CLI versions:

Review triggers:
- Incident / drill finding:
- Service or dependency change:
- Platform/API/CLI upgrade:
- Access/approval policy change:
- Other:

Checks:
- Source-of-truth links:
- Owner/contact/escalation:
- Preconditions and target scope:
- Command risk labels:
- Shell/platform compatibility:
- Placeholder/input validation:
- Dry-run/plan and approval:
- Stop/rollback conditions:
- Technical/business verification:
- Secrets/PII and access controls:
- Version and canonical copies:

Findings:
Risk level:
Required actions:
Owner:
Due date:
Acceptance criteria:
Test method:
Evidence reference:
Decision: Active / Review due / Unsafe / Deprecated
Next review trigger/date:
~~~

## 38. Template cho command risk review

~~~yaml
command_review:
  runbook_id: "RB-INC-042"
  step_id: "STEP-07"
  purpose: "Inspect one named workload"
  risk_class: "R0"
  shell: "bash"
  compatibility:
    cli: "validated version recorded in evidence"
    platform: "approved environment"
  target:
    environment: "production"
    region: "region-a"
    namespace: "checkout"
    resource: "named deployment"
  inputs:
    source: "approved inventory"
    validation: "non-empty and allowlisted"
  preconditions:
    - "Responder identity verified"
    - "Current context matches approved target"
  preview: "read-only inspection"
  approval: "not required for this read-only step"
  expected_result: "Only the intended workload is listed"
  stop_conditions:
    - "Context or resource does not match"
    - "Unexpected number of targets"
  verification: "Compare resource identity with service inventory"
  evidence_ref: "review-record-2026-014"
~~~

Ví dụ này mô tả review một bước read-only. Bước có mutation/privilege cao phải có approval, rollback/recovery và second-person check phù hợp.

## 39. Checklist trước khi publish hoặc tiếp tục dùng runbook

### Tính hiện hành

- [ ] Canonical location và owner rõ.
- [ ] Service, environment, region và scope còn đúng.
- [ ] Compatible CLI/API/platform version được ghi.
- [ ] Dashboard, alert, logs, links và contacts còn hoạt động.
- [ ] Last reviewed và last verified phân biệt.
- [ ] Review trigger và next review date có.

### Command safety

- [ ] Mỗi command có risk label và purpose.
- [ ] Shell/platform được nêu.
- [ ] Target/context/account/region/namespace được xác nhận.
- [ ] Placeholder/input được validate.
- [ ] Wildcard/recursive/force scope được kiểm soát.
- [ ] Read-only và mutating steps tách riêng.
- [ ] Dry-run/plan/preview được dùng khi hỗ trợ.
- [ ] Approval/second-person check có khi cần.
- [ ] Backup/recovery và rollback đã được kiểm chứng.
- [ ] Stop conditions và expected result rõ.
- [ ] Secrets/PII không nằm trong tài liệu.

### Kiểm thử và governance

- [ ] Walkthrough với responder mục tiêu.
- [ ] Failure path đã được thử.
- [ ] Evidence/version/reviewer được ghi.
- [ ] Bản copy cũ đã deprecate/redirect.
- [ ] Alert/service catalog trỏ tới canonical source.
- [ ] Owner được thông báo và nhận trách nhiệm.
- [ ] Action có acceptance criteria và follow-up metric.

## 40. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ nhìn last modified. | Tưởng tài liệu đã được xác minh. | Ghi last reviewed và last verified riêng. |
| Copy command từ chat/ticket. | Mang theo giả định và input không tin cậy. | Review nguồn, semantics, scope và test trước khi chuẩn hóa. |
| Không ghi shell/version. | Lệnh có semantics khác môi trường. | Ghi compatibility và test version. |
| Default context trỏ production. | Dễ thao tác nhầm môi trường. | Preflight identity/context và explicit target. |
| Wildcard scope rộng. | Tác động nhiều resource ngoài dự kiến. | Preview, allowlist, count và target readback. |
| Gộp nhiều thao tác trong one-liner. | Không biết bước nào đã chạy khi lỗi. | Tách bước, check result và stop. |
| Tin dry-run tuyệt đối. | Side effect/runtime drift vẫn có thể xảy ra. | Review plan, recheck state và verify. |
| Không kiểm tra transaction state trước retry. | Duplicate payment/order hoặc data corruption. | Query source of truth, idempotency và domain owner. |
| Gọi rollback là reversible. | Data/schema/external side effects không được hoàn tác. | Ghi rollback boundary và compensating action. |
| Backup chưa từng restore. | Recovery plan có thể thất bại. | Controlled restore test và đo RPO/RTO. |
| Bản cũ vẫn xuất hiện trong search. | Responder chạy hướng dẫn nguy hiểm. | Deprecate, redirect và canonical source. |
| Review chỉ trên happy path. | Không thấy failure/stop path. | Test partial failure, timeout, permission và unknown state. |
| Đóng review khi link còn sống. | Nội dung vẫn có thể sai. | Domain review và operational drill. |
| Automation tự sửa/run production. | Thay đổi ngoài authority và scope. | Automation tạo finding; owner review và approve. |

## 41. Game Day: phát hiện runbook stale và thao tác nguy hiểm

Phân vai Incident Commander, responder mới, Service Owner, Platform Owner, Security/Access Owner, Data Owner, Approver và Scribe. Dùng sandbox hoặc môi trường controlled; người hướng dẫn đưa inject:

1. **Phút 0:** Alert báo consumer lag tăng trong production.
2. **Phút 3:** Search trả về hai runbook có tên gần giống; một bản đã Deprecated nhưng chưa có banner.
3. **Phút 6:** Runbook đang mở ghi namespace cũ và không có last verified date.
4. **Phút 9:** Một command block dùng wildcard và force flag; target chưa được xác định.
5. **Phút 12:** Responder phát hiện CLI version khác version trong tài liệu.
6. **Phút 15:** Một snippet từ chat đề nghị restart consumer; transaction state đang unknown.
7. **Phút 18:** Dry-run preview cho thấy số target lớn hơn dự kiến.
8. **Phút 21:** Approver không có trong roster hiện tại; fallback contact cần xác minh.
9. **Phút 24:** Team dừng thao tác, kiểm tra source of truth và chọn workflow đã được owner xác nhận.
10. **Phút 27:** Responder xác minh technical/business outcome và ghi evidence.
11. **Phút 30:** Nhóm đánh dấu bản stale, mở corrective action và trình bày test/owner/deadline.

### Tiêu chí đánh giá

- Có tìm đúng canonical source?
- Có nhận ra last modified khác last verified?
- Có xác nhận context, target, version và scope?
- Có phát hiện wildcard/force/unknown transaction risk?
- Có từ chối copy snippet chưa review?
- Có dùng preview nhưng vẫn kiểm tra target/state?
- Có gọi đúng owner/approver/fallback?
- Có stop condition và escalation?
- Có technical và business verification?
- Có deprecate bản cũ và gán owner corrective action?

## 42. Postmortem và cải tiến runbook governance

Postmortem nên xem xét vì sao tài liệu stale hoặc command nguy hiểm lọt vào quy trình, không chỉ xác định ai đã copy lệnh.

### Câu hỏi hậu kiểm

1. Runbook nào được responder tìm thấy và vì sao?
2. Canonical source có dễ nhận biết không?
3. Last reviewed/verified có được hiển thị?
4. Change nào khiến nội dung bị drift?
5. Review trigger có được kích hoạt?
6. Command có risk label, preconditions và target scope?
7. Có placeholder, wildcard, shell expansion hoặc force flag?
8. Có source nào không chính thức được copy vào tài liệu?
9. Có dry-run/preview và second-person check?
10. Rollback/backup/recovery đã được test?
11. Search/navigation có đưa bản Deprecated lên trước?
12. Owner/reviewer/approver có rõ?
13. Có test failure path và unknown state?
14. Action nào sẽ ngăn tái diễn và đo hiệu quả ra sao?

### Action mẫu

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Không biết tài liệu đã stale. | Thêm last reviewed/verified, owner và review triggers. | Review metadata audit. |
| Command scope rộng. | Risk classification, preview và target allowlist. | Sandbox target-count test. |
| CLI flag đổi semantics. | Version compatibility check trong docs CI. | Test trên supported CLI versions. |
| Snippet từ chat được copy. | Canonical intake/review process và source reference. | Review sample changes. |
| Unknown transaction bị retry. | Domain-specific stop condition và idempotency check. | Payment/queue Game Day. |
| Backup chưa restore test. | Restore drill và recovery evidence. | Measure RPO/RTO and data integrity. |
| Search trả bản cũ. | Deprecation banner, redirect và index update. | Search-path drill. |
| Runbook không có owner. | Gán primary/backup owner và review cadence. | Ownership registry audit. |

Mỗi action cần owner, deadline, acceptance criteria, evidence và review date. Nếu chưa thể sửa ngay, đánh dấu tài liệu Unsafe/Review due, thông báo người dùng và ghi rõ workaround đã được phê duyệt.

## 43. Ghi nhớ

**Một runbook chỉ an toàn khi nội dung còn đúng với hệ thống hiện tại và mọi thao tác được thực hiện trong đúng context, scope, quyền và guardrails.** Đừng đánh giá độ mới bằng last modified; hãy phân biệt last reviewed và last verified, xác định owner, version, environment, source of truth và review triggers. Phân loại command theo risk; kiểm tra shell, CLI, account, cluster, namespace, region, resource, identity, placeholder và wildcard trước khi chạy. Tách read-only khỏi mutation; dùng preview/dry-run có hiểu giới hạn, approval, second-person review, stop conditions, backup/recovery và verification phù hợp. Không sao chép snippet từ chat, ticket, log hoặc web khi chưa xác minh nguồn, semantics và input; không để secrets/PII trong tài liệu. Deprecate bản cũ rõ ràng, giữ một canonical source và test cả failure path. **Mọi corrective action phải có owner, deadline, acceptance criteria và evidence kiểm chứng để giảm rủi ro thực tế, không chỉ làm tài liệu trông mới hơn.**
