# Bổ sung kiểm soát thay đổi từ bài học của sự cố

Sau một incident production, nhóm thường xác định được một số điều kiện góp phần: thay đổi thiếu kiểm thử tương thích, canary không đo business SLI, approval không rõ phạm vi, rollback chưa được diễn tập, alert không phát hiện cohort bị ảnh hưởng hoặc một thao tác khẩn cấp không được hòa giải vào source of truth. Postmortem có thể ghi những phát hiện đó rất rõ, nhưng nếu kết quả chỉ dừng ở một danh sách “cần cẩn thận hơn”, incident tương tự vẫn có thể lặp lại.

**Bổ sung kiểm soát thay đổi từ bài học của sự cố** là quá trình chuyển bằng chứng trong incident thành các rào chắn vận hành và kỹ thuật có owner, điều kiện kích hoạt, tín hiệu hiệu quả và cách kiểm thử. Kiểm soát có thể nằm trong code review, CI/CD, test, policy, feature flag, deployment controller, observability, quyền truy cập, runbook hoặc cách tổ chức phê duyệt.

Bài **“Bổ sung kiểm soát thay đổi từ bài học của sự cố”** thuộc chương **Ứng phó thay đổi**, module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung nối postmortem không đổ lỗi với cải tiến change management: xác định failure mode, thiết kế preventive/detective/containment/recovery controls, phân quyền owner, tự động hóa kiểm tra, đo hiệu lực, quản lý ngoại lệ và diễn tập để chứng minh kiểm soát thực sự hoạt động.

> **Nguyên tắc:** Một bài học chỉ trở thành kiểm soát khi nó làm thay đổi một quyết định hoặc hành vi có thể quan sát, có người sở hữu và có phép thử chứng minh. “Nhắc mọi người cẩn thận” không phải một control đủ mạnh.

Các ví dụ, ngưỡng, vai trò và cấu hình trong bài là minh họa học tập, không thay thế chính sách hoặc kiến trúc của tổ chức. Kiểm soát thực tế phải phù hợp rủi ro, dữ liệu, bảo mật, thẩm quyền và khả năng vận hành của hệ thống.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Chuyển finding trong postmortem thành **failure scenario, control objective và control** có thể kiểm chứng.
2. Phân biệt nguyên nhân trực tiếp, điều kiện góp phần, lỗ hổng phòng vệ và tín hiệu phát hiện.
3. Thiết kế preventive, detective, containment và recovery controls cho thay đổi production.
4. Chọn kiểm soát tương xứng rủi ro, tránh tạo gate nặng cho mọi thay đổi hoặc để thao tác nguy hiểm không có rào chắn.
5. Gắn mỗi control với owner, phạm vi, trigger, evidence, failure behavior, expiry và phép thử.
6. Bổ sung kiểm tra vào code review, CI/CD, canary, feature flags, schema/event compatibility, IAM và runbook.
7. Đo **hiệu lực của kiểm soát**, không chỉ đếm số ticket hoặc tỷ lệ hoàn thành.
8. Quản lý ngoại lệ, emergency bypass, control drift và các kiểm soát bị tắt tạm thời.
9. Đưa control vào vòng đời vận hành, review định kỳ và diễn tập incident.
10. Xây dựng action items blameless có thứ tự ưu tiên, deadline và tiêu chí đóng dựa trên bằng chứng.

## 2. Từ postmortem tới một kiểm soát có thể hoạt động

Postmortem thường chứa nhiều loại phát hiện. Không phải phát hiện nào cũng cần thêm một approval gate. Một số cần sửa telemetry; một số cần đổi thiết kế dữ liệu; một số cần preauthorization; một số cần giảm blast radius hoặc cải tiến recovery.

Chuỗi chuyển đổi hữu ích:

~~~mermaid
flowchart TD
    A["Evidence và timeline của incident"] --> B["Failure scenario / điều kiện góp phần"]
    B --> C["Control objective: điều gì phải được bảo vệ?"]
    C --> D["Chọn control: prevent / detect / contain / recover"]
    D --> E["Owner, scope, trigger, evidence và failure behavior"]
    E --> F["Triển khai vào code, pipeline, policy hoặc runbook"]
    F --> G["Test control và diễn tập"]
    G --> H{"Control hoạt động trong tình huống đại diện?"}
    H -- "Không" --> I["Sửa thiết kế, scope hoặc telemetry"]
    I --> F
    H -- "Có" --> J["Theo dõi hiệu lực và review định kỳ"]
    J --> K["Cập nhật postmortem, runbook và risk register"]
~~~

### 2.1. Ví dụ chuyển đổi

Finding: “Canary checkout v8.2 gây duplicate payment; alert chỉ theo HTTP 5xx nên không phát hiện business error.”

Không nên dừng ở action item: “Thêm cảnh báo tốt hơn.”

Chuyển thành:

| Thành phần | Nội dung |
|---|---|
| **Failure scenario** | Canary có thể tạo duplicate transaction nhưng HTTP vẫn trả 200 |
| **Control objective** | Phát hiện business invariant bị vi phạm trước khi promotion mở rộng |
| **Control** | Theo dõi duplicate-payment invariant theo version/cohort và chặn promotion khi vượt guardrail |
| **Owner** | Payment Service Owner + Observability Owner |
| **Trigger** | Mỗi canary stage và sau deploy |
| **Evidence** | Metric/ledger reconciliation, sample, version label, alert event |
| **Failure behavior** | Không đủ telemetry thì không promote; duplicate vượt ngưỡng thì pause/abort và mở incident |
| **Effectiveness test** | Fault injection tạo duplicate giả lập và xác nhận pipeline không promote |

### 2.2. Control phải giải quyết điều kiện, không chỉ triệu chứng

Nếu incident xảy ra vì hai nhóm cùng sửa config, thêm một câu “nhớ báo nhau” không xử lý được vấn đề ownership. Có thể cần:
- Change ledger chung.
- Lock/lease hoặc ownership cho resource thay đổi.
- Audit event và cảnh báo khi có writer thứ hai.
- Quy trình phối hợp parallel actions.
- Drill về partial apply và concurrent changes.

Nếu incident xảy ra vì approval chậm, thêm một tầng phê duyệt có thể làm tình hình tệ hơn. Có thể cần ma trận authority, preapproved runbook và tuyến dự phòng.

## 3. Phân biệt fact, cause, contributing condition và control gap

Một postmortem tốt không biến mọi sự kiện trong timeline thành nguyên nhân. Cần phân loại để chọn control đúng.

| Loại phát hiện | Câu hỏi | Ví dụ |
|---|---|---|
| **Fact** | Điều gì đã quan sát được? | Config revision 47 có retry=5 lúc 09:12 |
| **Direct mechanism** | Cơ chế nào tạo ra triệu chứng? | Retry tăng làm provider calls/transaction tăng |
| **Contributing condition** | Điều gì khiến tác động lớn hoặc kéo dài? | Canary không có business SLI |
| **Control gap** | Rào chắn nào đáng lẽ ngăn/phát hiện/giới hạn? | Promotion vẫn mở rộng khi duplicate rate tăng |
| **Recovery gap** | Vì sao phục hồi chậm hoặc khó? | Rollback chưa test với schema mới |
| **Detection gap** | Vì sao phát hiện muộn? | Alert chỉ theo 5xx và không có cohort label |
| **Coordination gap** | Vì sao các nhóm tạo thay đổi xung đột? | Không có owner/change ledger chung |

### 3.1. Tránh kết luận “con người là nguyên nhân”

“Người trực bấm deploy sai” mô tả một hành động nhưng chưa giải thích:
- Giao diện có hiển thị đúng environment/region?
- Có xác nhận artifact và scope?
- Quyền có cho phép một người thay đổi toàn fleet?
- Pipeline có kiểm tra compatibility?
- Rollback path có sẵn và đã test?
- Áp lực thời gian hoặc thiếu thông tin có ảnh hưởng quyết định?

Control cần làm cho thao tác đúng dễ thực hiện, thao tác nguy hiểm khó xảy ra hoặc lỗi được phát hiện và giới hạn sớm.

### 3.2. Tách control gap khỏi policy gap

- **Policy gap:** quy tắc không rõ, mâu thuẫn, thiếu owner hoặc không phù hợp rủi ro.
- **Implementation gap:** policy có nhưng pipeline/tool không thực thi.
- **Adoption gap:** công cụ có nhưng người dùng không biết hoặc không thể dùng.
- **Evidence gap:** không có log/metric chứng minh control đã chạy.
- **Effectiveness gap:** control chạy nhưng không bắt failure mode.

Mỗi gap cần một hướng cải tiến khác nhau. Viết thêm policy không sửa được pipeline thiếu enforcement; thêm alert không sửa được schema incompatibility.

## 4. Bốn lớp kiểm soát trong change lifecycle

Một hệ thống change an toàn thường dùng nhiều lớp, vì không có một control đơn lẻ nào ngăn được mọi lỗi.

| Loại control | Mục tiêu | Ví dụ |
|---|---|---|
| **Preventive** | Ngăn change không an toàn trước khi apply | Required review, schema compatibility test, policy-as-code |
| **Detective** | Phát hiện sai lệch hoặc regression nhanh | Canary business SLI, config drift alert, audit anomaly |
| **Containment** | Giới hạn blast radius khi change gây hại | Progressive rollout, rate limit, scoped feature flag, pause promotion |
| **Recovery** | Khôi phục trạng thái dịch vụ/dữ liệu an toàn | Tested rollback, fix-forward, backup/restore, reconciliation |

### 4.1. Một failure mode nên có nhiều lớp bảo vệ

Ví dụ release thay schema không tương thích:
- Preventive: contract test giữa writer mới và reader cũ.
- Detective: canary query/error theo schema/version.
- Containment: rollout theo cohort, giữ old reader compatible.
- Recovery: expand/contract migration, restore/forward-fix có checkpoint.

Nếu chỉ có preventive test, một trường hợp test bỏ sót có thể lọt production. Nếu chỉ có alert, người dùng đã chịu tác động trước khi phát hiện. Nếu chỉ có rollback, rollback có thể không đọc được dữ liệu mới.

### 4.2. Chọn control theo vị trí trong chuỗi sự cố

- Trước thay đổi: approval, test, compatibility, risk assessment.
- Khi apply: staged rollout, ownership, audit, stop condition.
- Sau apply: telemetry, SLI, data invariant, alert.
- Khi phát hiện lỗi: pause, flag-off, route shift, rate limit.
- Khi phục hồi: rollback/fix-forward, reconcile, data repair, handoff.
- Sau incident: review control effectiveness và drill.

## 5. Thiết kế control objective trước khi chọn công cụ

Không bắt đầu bằng “cần mua tool nào” hoặc “thêm bước approval nào”. Hãy xác định điều gì phải đúng.

Một control objective nên:
- Gắn với failure scenario có bằng chứng.
- Nêu trạng thái cần bảo vệ.
- Có phạm vi rõ (service, data, environment, tenant, release type).
- Có tiêu chí đo hoặc điều kiện đạt.
- Nêu hậu quả nếu không đạt.
- Có owner và quyền quyết định.

### 5.1. Ví dụ control objectives

| Failure scenario | Control objective |
|---|---|
| Artifact lỗi được promote khi telemetry thiếu | Không promotion nếu guardrail không có đủ dữ liệu đáng tin |
| Emergency config bị GitOps ghi đè | Desired state và runtime phải được hòa giải trước reconcile |
| Hai người cùng đổi resource | Một owner điều phối writer và audit mọi mutation |
| Rollback binary không đọc schema mới | Release phải chứng minh old-reader/new-data compatibility |
| Flag-off không tắt allowlist | Effective targeting phải được kiểm chứng theo cohort |
| Pending payment bị replay trùng | Unknown transaction phải được phân loại/idempotency trước retry |
| Break-glass còn quyền sau incident | Quyền tạm có TTL, revoke và audit xác nhận |
| Freeze giữ quá lâu | Change hold có scope, expiry, owner và review |

### 5.2. Control objective tốt không quy định sớm một cách triển khai duy nhất

“Chỉ cho phép deploy lúc 10:00” có thể không giải quyết failure mode nếu release lúc 10:00 vẫn thiếu test. “Bắt buộc hai approver” có thể không tăng an toàn nếu cả hai không xem evidence. Hãy xác định outcome cần bảo vệ trước, rồi chọn cơ chế phù hợp.

## 6. Chọn độ mạnh của kiểm soát theo rủi ro

Không phải mọi thay đổi đều cần cùng số gate. Nếu control nặng áp dụng cho mọi thao tác, người dùng có thể tìm đường vòng hoặc thời gian phục hồi tăng. Nếu control quá nhẹ cho thay đổi khó đảo ngược, tổ chức chấp nhận rủi ro không cần thiết.

### 6.1. Các yếu tố đánh giá

- **Blast radius:** số người dùng, service, region, tenant, dependency.
- **Data impact:** có thể mất, ghi trùng, sai trạng thái hoặc không tương thích?
- **Security impact:** quyền, secret, exposure và audit.
- **Reversibility:** rollback dễ, cần compensation hay không thể đảo?
- **Uncertainty:** mức hiểu về cơ chế và chất lượng evidence.
- **Change velocity:** mức độ tự động, tần suất, nhiều writer.
- **Detectability:** lỗi có thể nhận ra nhanh không?
- **Recovery readiness:** có rollback, backup, owner và runbook?

### 6.2. Ví dụ risk tiers

| Tier tham khảo | Loại change | Kiểm soát phù hợp |
|---|---|---|
| **Low** | Docs, dashboard, thay đổi không tác động production runtime | Review nhẹ, CI cơ bản, audit |
| **Moderate** | Config service nhỏ, dễ đảo, scope hẹp | Owner, automated tests, staged apply, monitoring |
| **High** | Auth, routing, payment logic, shared dependency | Risk review, approval theo policy, canary, business SLI, rollback plan |
| **Critical** | Schema/data repair, writer failover, IAM broad, destructive action | Authority chuyên biệt, independent review khi cần, dry-run/checkpoint, audit chặt, reconciliation/restore plan |

Tên tier chỉ là ví dụ. Tổ chức cần định nghĩa ngưỡng theo kiến trúc và quy định. **Không đánh giá risk chỉ theo số dòng diff hoặc số phút deploy.**

### 6.3. Đánh giá rủi ro trước và sau control

Control làm giảm rủi ro nhưng không loại bỏ hoàn toàn. Ghi:
- Inherent risk: trước kiểm soát.
- Control design: kiểm soát dự kiến giảm điều gì.
- Residual risk: sau khi control vận hành.
- Evidence confidence: bằng chứng cho thấy control thật sự hoạt động.

Nếu residual risk vẫn cao, cần giảm scope, thêm control hoặc chấp nhận rủi ro qua authority đúng quyền. Không tự đổi nhãn “high” thành “low” chỉ vì đã tạo ticket control.

## 7. Control owner, operator và verifier

~~~mermaid
flowchart TD
    A["Postmortem finding"] --> B["Failure scenario"]
    B --> C["Control objective"]
    C --> D["Prevent / Detect / Contain / Recover"]
    D --> E["Owner + enforcement + evidence"]
    E --> F["Test normal và failure behavior"]
    F --> G{"Đạt trong drill?"}
    G -- "Không" --> H["Sửa control và test lại"]
    H --> F
    G -- "Có" --> I["Monitor effectiveness và review"]
~~~

Mỗi control phải có một người/nhóm chịu trách nhiệm vòng đời, ngay cả khi một tool tự động thực hiện.

| Vai trò | Trách nhiệm |
|---|---|
| **Control Owner** | Thiết kế objective, scope, policy, risk và review hiệu lực |
| **Control Operator** | Chạy hoặc duy trì control trong quy trình hàng ngày |
| **Verifier/Assurance** | Kiểm tra độc lập hoặc theo cơ chế đã định rằng control hoạt động |
| **Service Owner** | Chấp nhận rủi ro vận hành trong phạm vi được giao |
| **Change Authority** | Quyết định approval/exception theo thẩm quyền |
| **Platform/Tool Owner** | Duy trì enforcement, availability, audit và version của tool |
| **Incident Commander** | Điều phối sử dụng control trong incident và phản hồi gap |
| **Postmortem Owner** | Theo dõi action item đến khi có bằng chứng hiệu lực |

Trong đội nhỏ, vai trò có thể kiêm nhiệm. Với thay đổi có rủi ro dữ liệu/bảo mật cao, cần xem xét tách người thực hiện khỏi người xác minh nếu chính sách yêu cầu.

### 7.1. Một control cần có “hộ chiếu”

| Thuộc tính | Ví dụ |
|---|---|
| ID/name | CTRL-DEP-014 — Canary business guardrail |
| Objective | Chặn promotion khi duplicate payment tăng |
| Scope | Checkout production canary |
| Trigger | Mỗi stage và post-deploy |
| Owner | Payment Service Owner |
| Mechanism | Analysis job + policy gate |
| Evidence | Metric query, sample count, pipeline decision |
| Fail behavior | Hold/pause promotion khi missing hoặc vượt threshold |
| Exception | Change Authority + Data Owner theo policy |
| Expiry/review | Review mỗi quý hoặc sau incident liên quan |
| Test | Inject duplicate signal trong sandbox |
| Last verified | Timestamp và link evidence |

## 8. Chuyển postmortem action item thành control thực tế

Một action item tốt cần đi qua các bước để tránh bị đóng chỉ vì đã tạo tài liệu hoặc ticket.

### 8.1. Sáu bước chuyển đổi

1. **Viết failure scenario:** tình huống nào đã xảy ra hoặc có thể lặp?
2. **Xác định control objective:** trạng thái nào phải được bảo vệ?
3. **Chọn cơ chế:** prevention, detection, containment hay recovery?
4. **Xác định owner và enforcement point:** control nằm ở đâu, ai duy trì?
5. **Định nghĩa evidence và failure behavior:** kiểm soát không đạt thì hệ thống làm gì?
6. **Test và đo hiệu lực:** có thể chứng minh control bắt đúng failure mode không?

### 8.2. Ví dụ chuyển finding thành control

| Finding trong incident | Action item còn yếu | Control có thể kiểm chứng |
|---|---|---|
| Canary không phát hiện lỗi theo tenant | “Cải thiện monitoring” | Business SLI theo tenant/version, missing label chặn promotion |
| GitOps ghi đè emergency fix | “Cập nhật tài liệu deploy” | Reconcile gate so desired/effective state và yêu cầu review diff |
| Rollback không tương thích schema | “Test rollback tốt hơn” | Contract test old-reader/new-data trong CI và rollback rehearsal |
| Hai nhóm cùng sửa config | “Tăng giao tiếp” | Change ledger, resource owner và cảnh báo concurrent writer |
| Emergency access còn mở | “Nhắc thu hồi quyền” | TTL bắt buộc, expiry alert và audit revoke |
| Pending transaction bị replay trùng | “Cẩn thận khi retry” | Idempotency invariant, reconciliation gate và controlled replay |
| Alert bị mute không expiry | “Nhớ bật alert lại” | Silence owner/expiry inventory và alert khi quá hạn |
| Approval không rõ scope | “Yêu cầu manager duyệt” | Approval record có action, scope, authority, condition và timestamp |

### 8.3. Mẫu action item chất lượng

**Chưa đủ:**

> Tăng cường kiểm thử rollback.

**Tốt hơn:**

> Với các release thay đổi schema payment, CI phải chạy contract suite xác minh binary stable đọc được dữ liệu do candidate version ghi trong trạng thái expand migration. Nếu test fail hoặc không chạy được, pipeline không được promote. Owner: Payment Platform. Hiệu lực được xác minh bằng một test fixture chứa enum mới và một lần rollback rehearsal trong sandbox. Review sau mỗi thay đổi schema lớn.

Action item tốt mô tả **điều kiện, enforcement, owner, failure behavior và phép thử**.

### 8.4. Chia nhỏ action items theo lớp

Một finding lớn có thể cần nhiều control:
- Một preventive control trong CI.
- Một detective control trong production.
- Một containment control để pause rollout.
- Một recovery control để rollback/reconcile.

Không gom tất cả vào ticket “cải thiện release safety” không có tiêu chí đóng rõ.

## 9. Đưa kiểm soát vào change lifecycle

Kiểm soát hiệu quả được đặt đúng điểm nơi failure có thể được ngăn, phát hiện hoặc giới hạn.

| Điểm trong lifecycle | Câu hỏi kiểm soát | Ví dụ |
|---|---|---|
| **Yêu cầu change** | Mục tiêu, risk và scope có rõ? | Risk classification, service/dependency map |
| **Thiết kế** | Tương thích và failure mode đã được xem xét? | API/schema/event contract, threat model |
| **Review** | Có người phù hợp kiểm tra rủi ro? | CODEOWNERS, domain/security reviewer |
| **Build/test** | Có bằng chứng test đáng tin? | Unit/integration/contract/migration tests |
| **Approval** | Đúng authority và scope? | Policy-based approval, preauthorization |
| **Deploy** | Blast radius có giới hạn? | Canary, progressive delivery, rate limit |
| **Observe** | Regression có được phát hiện? | SLI, invariant, cohort telemetry |
| **Promote** | Có đủ evidence để tăng rollout? | Automated analysis, human gate theo risk |
| **Recover** | Có thể dừng/rollback/fix-forward? | Tested rollback, feature flag, backup |
| **Close** | Emergency state và residual work đã xử lý? | Reconcile, access cleanup, handoff |

### 9.1. Control ở đúng enforcement point

Ví dụ nếu lỗi là thiếu schema compatibility, thêm câu hỏi trong change ticket không đủ. Kiểm soát mạnh hơn là contract test được chạy tự động trên artifact thực tế và chặn promotion khi fail.

Nếu lỗi là không biết ai đang thay đổi route, thêm một mục trong postmortem không đủ. Có thể cần ownership và audit ở routing control plane.

### 9.2. Tránh nhiều gate trùng nhau nhưng không tăng an toàn

Ba approval cùng hỏi “đã test chưa?” không tốt bằng một automated test có evidence, một reviewer có chuyên môn cho rủi ro đặc thù và một promotion gate dựa trên tín hiệu production. Mỗi control nên có **mục tiêu riêng**; nếu hai control không tạo thêm khả năng phát hiện/giảm hại, xem xét đơn giản hóa.

## 10. Kiểm soát yêu cầu change và phân loại rủi ro

Một yêu cầu change nên đủ thông tin để xác định control phù hợp trước khi bắt đầu.

### 10.1. Trường dữ liệu nên có

- Service, environment, region, tenant/cohort.
- Mục tiêu nghiệp vụ và lý do thay đổi.
- Artifact/config/schema/route/security resources liên quan.
- Dependency và owner.
- Risk category, data/security impact, reversibility.
- Test evidence và rollout plan.
- Expected signals, stop condition, fallback.
- Approval/preauthorization theo policy.
- Monitoring/handover owner.

### 10.2. Tự động phân loại theo tín hiệu

Một số điều kiện có thể yêu cầu review nâng cao:
- Thay đổi database schema hoặc data mutation.
- Thay đổi authentication/authorization/IAM.
- Thay đổi writer, failover hoặc replication.
- Thay đổi payment, order, billing hoặc entitlement logic.
- Thay đổi shared dependency ảnh hưởng nhiều service.
- Tắt monitoring, security policy hoặc audit.
- Không có rollback path rõ.
- Không có telemetry đủ để đo kết quả.
- Release trong lúc service đang có incident hoặc change hold.

Không nên dựa hoàn toàn vào người gửi ticket tự chọn “low risk”. Có thể dùng policy-as-code, metadata ownership và diff analysis để gợi ý hoặc bắt buộc phân loại.

### 10.3. Không tự động hóa việc chấp nhận rủi ro ngoài thẩm quyền

Automation có thể xác định change thuộc tier nào, kiểm tra test và chặn điều kiện. **Quyết định chấp nhận residual risk** vẫn phải thuộc người/authority có quyền khi policy yêu cầu. Một bot pass không thể phê duyệt data loss hoặc security exception ngoài scope được giao.

## 11. Kiểm soát code review và thiết kế

Incident có thể cho thấy review thiếu góc nhìn về vận hành, compatibility hoặc blast radius.

### 11.1. Review checklist theo failure mode

- Change có tác động retry/timeout/concurrency?
- Có thay đổi schema, enum, event hoặc API contract?
- Có thay đổi idempotency, transaction boundary hoặc external side effect?
- Có thay đổi authentication, authorization, secret, certificate hoặc WAF?
- Có thay đổi default behavior, fallback hoặc feature flag?
- Có thay đổi logging/metrics labels làm mất khả năng quan sát?
- Có dependency version hoặc runtime compatibility?
- Có thể deploy từng phần và rollback/fix-forward?
- Có thay đổi resource usage hoặc connection limits?
- Có side effects với queue/cron/background workers?

### 11.2. CODEOWNERS và domain review

Có thể yêu cầu domain owner review khi thay đổi nằm trong vùng rủi ro:
- Payment ledger và reconciliation.
- Authentication/session.
- Data migrations.
- Routing/failover.
- Shared platform/IAM.
- Observability/alerting critical.
- Deployment controller và policy.

CODEOWNERS chỉ giúp định tuyến review; không tự chứng minh reviewer đã kiểm tra đúng nội dung. Cần ghi evidence hoặc branch protection phù hợp.

### 11.3. Review dựa trên diff và runtime impact

Một diff nhỏ có thể thay đổi default cho toàn bộ fleet. Review nên xem:
- Diff code/config.
- Số lượng service/region/cohort chịu tác động.
- Traffic/transaction semantics.
- Dependency fan-out.
- Rollout strategy và rollback compatibility.
- Test có bao phủ trạng thái hỗn hợp giữa phiên bản cũ/mới.

## 12. Kiểm soát CI/CD và policy-as-code

Pipeline là một vị trí tốt để biến bài học thành enforcement lặp lại.

### 12.1. Những guard có thể tự động hóa

- Không deploy artifact chưa có provenance/digest.
- Bắt buộc test theo risk category.
- Chặn migration nếu compatibility check fail.
- Yêu cầu reviewer theo CODEOWNERS cho vùng nhạy cảm.
- Không promote khi SLI/telemetry thiếu.
- Kiểm tra change freeze/hold và approval scope.
- Phát hiện stale approval khi commit/artifact đổi.
- Chặn promotion của artifact đã quarantine.
- Kiểm tra rollback/fallback artifact có tồn tại.
- Yêu cầu canary analysis trước khi mở rộng.

### 12.2. Ví dụ policy-as-code giả định

~~~yaml
# Illustrative policy model; not a ready-to-run CI/CD policy.
release_policy:
  production:
    require:
      - artifact_provenance
      - required_tests_pass
      - owner_review
      - change_scope
      - rollback_or_fix_forward_plan
    if:
      schema_change: require_contract_compatibility
      payment_logic_change: require_domain_approval
      iam_or_security_change: require_security_review
      service_under_change_hold: require_explicit_exception
    promotion:
      require_business_sli: true
      require_telemetry_freshness: true
      require_minimum_sample: true
      on_missing_evidence: hold
      on_guardrail_failure: pause_or_abort
~~~

Policy này minh họa cấu trúc. Tên trường và enforcement phải được thiết kế theo công cụ thực tế. Một policy cần test, version control, audit và owner; không deploy policy mới trực tiếp vào production mà chưa kiểm tra tác động.

### 12.3. Kiểm thử policy

- Unit test cho từng điều kiện.
- Negative test: artifact thiếu digest, approval stale, telemetry missing.
- Boundary test: change nhỏ nhưng risk tier cao.
- Exception test: người không có quyền không thể bypass.
- Regression test: release low-risk hợp lệ không bị chặn vô lý.
- Dry-run/report-only trước khi enforce nếu có thể.
- Audit test để chứng minh policy đã quyết định ra sao.

### 12.4. Fail closed hay fail open?

Không có một lựa chọn chung cho mọi gate:
- Với data integrity, security và artifact provenance critical, thiếu evidence thường phải **hold/fail closed**.
- Với một metric phụ trợ không ảnh hưởng safety, có thể dùng nguồn thay thế hoặc manual review được ủy quyền.
- Nếu policy service bị unavailable, cần đường emergency có scope/audit thay vì mặc định cho mọi release đi qua.

Quyết định fail-open phải được đánh giá và phê duyệt theo risk; không để timeout của policy engine vô tình thành bypass.

## 13. Kiểm soát test và compatibility

Test phải tái hiện failure mode mà incident đã phơi bày, không chỉ tăng coverage percentage.

### 13.1. Test theo rủi ro

| Failure mode | Test/control |
|---|---|
| Binary cũ không đọc schema mới | Old-reader/new-data contract test |
| Producer mới phát event consumer cũ không hiểu | Consumer-driven contract/version compatibility |
| Retry gây duplicate side effect | Idempotency/concurrency test |
| Feature flag tắt giữa transaction | State-machine and fallback test |
| Queue replay tạo side effect lần hai | Deduplication/replay safety test |
| Config chỉ apply một phần | Multi-instance propagation/consistency test |
| Route shift làm stable quá tải | Capacity/load test và staged traffic simulation |
| Failover tạo split-brain | Writer fencing/replication test |
| IAM policy quá rộng | Least-privilege/policy test |
| Alert mất label | Telemetry contract/label presence test |

### 13.2. Test trạng thái mixed-version

Production thường có khoảng thời gian phiên bản cũ và mới cùng tồn tại. Test nên bao gồm:
- Old writer → new reader.
- New writer → old reader nếu rollout cho phép.
- Old client → new API.
- New client → old API.
- Event version mới → consumer cũ.
- Config mới → worker cũ.
- Rollback sau khi dữ liệu mới đã được ghi.

### 13.3. Test failure behavior, không chỉ happy path

- Telemetry missing.
- Controller unavailable.
- Partial deployment.
- Timeout sau khi side effect đã commit.
- Provider chậm/đứt.
- Queue backlog.
- Approval stale.
- Rollback artifact thiếu.
- Feature flag service không truy cập được.
- Security control chặn nhầm traffic hợp lệ.

Một control chỉ được chứng minh khi đội biết **nó phản ứng thế nào khi điều kiện không đạt**.

## 14. Kiểm soát progressive delivery và blast radius

Incident thường cho thấy một thay đổi được phát hành quá rộng hoặc quá nhanh. Cần kiểm soát cách mở rộng exposure.

### 14.1. Progressive delivery

- Internal/staging trước production.
- Canary theo cohort đại diện.
- Tăng theo stage có checkpoint.
- Dùng business SLI và technical SLI.
- Giới hạn traffic, tenant, region hoặc feature exposure.
- Pause/abort tự động khi guardrail fail.
- Có owner theo dõi và quyền dừng.
- Không promote khi sample/telemetry không đủ.

### 14.2. Cohort không chỉ là phần trăm traffic

Một canary 1% có thể gồm tenant lớn, giao dịch rủi ro cao hoặc một region đặc thù. Cần biết:
- Ai được gán vào cohort?
- Gán theo request, session, tenant hay transaction?
- Có sticky assignment?
- Có user/client offline hoặc cache flag?
- Cohort có đại diện các luồng nghiệp vụ không?
- Có cách loại trừ cohort bị ảnh hưởng khi cần?

### 14.3. Giới hạn blast radius nhiều lớp

| Lớp | Control |
|---|---|
| Service | Rollout riêng theo service |
| Region | Staged region rollout, capacity checks |
| Tenant | Allowlist/denylist có audit và expiry |
| User cohort | Percentage rollout với effective exposure |
| Request | Rate limit/circuit breaker |
| Data | Read/write guard, transaction isolation, checkpoint |
| Dependency | Bulkhead, timeout/retry budget, quota |
| Control plane | Scoped permissions và promotion ownership |

### 14.4. Không để canary guardrail chỉ nhìn lỗi HTTP

Nên kết hợp:
- Business success/failure.
- Duplicate/missing/invalid transitions.
- Latency và saturation.
- Provider/dependency outcomes.
- Queue age/retry/DLQ.
- Sample count và traffic distribution.
- Version/cohort labels.
- Synthetic end-to-end.

## 15. Kiểm soát rollback, fix-forward và recovery readiness

Postmortem có thể cho thấy rollback không hoạt động, nhưng giải pháp không phải lúc nào cũng “thêm nút rollback”.

### 15.1. Chọn phương án phục hồi theo loại change

| Loại change | Recovery control |
|---|---|
| Config | Versioned config, previous known-good, effective-state verification |
| Feature flag | Kill switch đã test, fallback semantics và cohort verification |
| Application image | Immutable artifact, digest, rollback compatibility |
| Schema/data migration | Expand/contract, checkpoint, backup, reconciliation, forward-fix |
| Queue/consumer | Pause assignment, safe drain, idempotent replay |
| Routing/failover | Traffic shift plan, capacity, fencing, session handling |
| IAM/secret | Rotation/overlap plan, scoped revoke, audit |
| External side effect | Idempotency, compensation/reconciliation, owner |

### 15.2. Rollback rehearsal

Một bài rehearsal nên xác minh:
- Artifact/version đích thực tồn tại và đáng tin.
- Runtime có thể nhận trạng thái đích.
- Dữ liệu mới tương thích.
- Config/flag/routing không bị controller ghi đè.
- Queue/session/in-flight work có kế hoạch.
- User journey được kiểm tra sau rollback.
- Stop condition và người quyết định rõ.

### 15.3. Fix-forward khi rollback không an toàn

Nếu dữ liệu đã chuyển schema hoặc side effect không thể đảo, fix-forward có thể phù hợp hơn:
- Giữ trạng thái dữ liệu và viết adapter.
- Sửa logic đọc/ghi.
- Disable feature có phạm vi.
- Reconcile giao dịch theo source of truth.
- Tách luồng mới khỏi pending work.
- Kiểm chứng từng bước trước khi mở rộng.

Không dùng “rollback” như từ đồng nghĩa với “quay mọi thứ về trước”.

## 16. Đo hiệu lực kiểm soát

Một control có thể tồn tại trên giấy và vẫn không giảm rủi ro. Cần đo **control design, control operation và control outcome**.

### 16.1. Ba câu hỏi đánh giá

1. **Designed:** control có giải quyết đúng failure scenario và đặt đúng enforcement point?
2. **Operating:** control có chạy đúng, đúng scope, có evidence và không bị bypass ngoài ý muốn?
3. **Effective:** khi failure mode xuất hiện, control có ngăn, phát hiện hoặc giới hạn tác động như dự kiến?

### 16.2. Chỉ số tham khảo

| Chỉ số | Điều có thể cho biết | Giới hạn |
|---|---|---|
| % release có required tests | Mức độ thực thi quy trình test | Test có thể không bao phủ failure mode |
| % canary có business SLI | Độ bao phủ quan sát nghiệp vụ | Metric có thể sai hoặc thiếu sample |
| Tỷ lệ promotion bị pause bởi guardrail | Control có phát hiện điều kiện bất thường | Tăng/giảm không tự chứng minh tốt/xấu |
| Thời gian từ regression tới detection | Khả năng phát hiện sớm | Phụ thuộc telemetry và định nghĩa start time |
| % emergency changes được reconcile | Khả năng đưa trạng thái khẩn về source of truth | Reconcile sai vẫn có thể đạt tỷ lệ cao |
| % rollback rehearsal pass | Mức sẵn sàng phục hồi được kiểm tra | Sandbox có thể không đại diện production |
| Số lần policy bypass | Áp lực/điểm yếu trong control | Cần phân loại bypass hợp lệ và không hợp lệ |
| Control failure rate trong drill | Khả năng kiểm soát khi thử failure mode | Drill cần thực tế và cập nhật |
| Incident recurrence theo failure mode | Kết quả dài hạn | Có thể chịu tác động từ thay đổi traffic/kiến trúc |
| % action items có effectiveness evidence | Mức độ hoàn thành theo kết quả | Evidence cần review chất lượng |

### 16.3. Đừng tối ưu chỉ số dễ đếm

Nếu đặt mục tiêu “100% change phải có hai approval”, đội có thể thêm người ký mà không tăng kiểm tra. Nếu đặt “không có production incident”, có thể làm mọi người ngại báo cáo. Chỉ số cần kết hợp:
- Độ bao phủ.
- Chất lượng evidence.
- Failure rate của control.
- Tác động tới người dùng.
- Khả năng phục hồi.
- Chi phí/độ trễ mà control tạo ra.

### 16.4. Control effectiveness test

Một test tốt phải:
- Kích hoạt failure mode đại diện.
- Chứng minh control nhận ra điều kiện.
- Xác nhận hành vi khi fail đúng (hold, alert, pause, block).
- Kiểm tra owner nhận tín hiệu và biết xử lý.
- Kiểm tra audit/evidence.
- Đo false positives và khả năng release hợp lệ vẫn đi qua.
- Được chạy lại sau thay đổi policy/tool/architecture.

## 17. Quản lý exception và bypass

Không thể tránh mọi ngoại lệ. Một control có thể cần bypass để ứng phó incident hoặc để sửa một lỗi trong chính control. Nhưng exception phải được coi là **một thay đổi có rủi ro**, không phải lối tắt vô hình.

### 17.1. Một exception cần những gì?

- Control ID và failure reason.
- Service/resource/environment/cohort trong scope.
- Lý do không thể đáp ứng control thông thường.
- Rủi ro nếu bypass và biện pháp bù trừ.
- Người có thẩm quyền chấp thuận.
- Người thực hiện và người giám sát.
- Thời điểm bắt đầu, expiry hoặc review checkpoint.
- Evidence/audit.
- Cách khôi phục control và xác minh sau đó.

### 17.2. Bypass không nên tự trở thành mặc định

Ví dụ:
- Test suite chậm nên mọi release bỏ qua test.
- Approval service lỗi nên mọi người dùng admin.
- Canary metric thiếu nên promotion cứ tiếp tục.
- WAF false positive nên tắt toàn bộ WAF.
- Emergency config được sửa tay rồi không bao giờ đưa vào Git.

Những điều này cho thấy control design hoặc availability cần cải tiến. Nếu bypass lặp lại, phải mở một postmortem/control review riêng.

### 17.3. Exception register

| Exception | Owner | Scope | Authority | Expiry/review | Compensating control |
|---|---|---|---|---|---|
| WAF rule hẹp | Security Owner | Một endpoint/region | Security Authority | 18:00 cùng ngày | Alert abuse + rate limit |
| Canary metric tạm thiếu | SRE Owner | Internal cohort | Change Authority | Sau khi instrumentation fix | Manual verification và không mở customer cohort |
| Break-glass access | IAM Owner | Một identity/resource | Emergency authority | TTL ngắn theo policy | Session audit và revoke |
| GitOps pause | Platform Owner | Một service | Release Authority | Sau reconcile | Runtime drift monitoring |

Không ghi secret/token hoặc PII vào exception register; dùng reference tới audit store được phân quyền.

## 18. Control drift và kiểm soát bị suy yếu theo thời gian

Một control có thể hoạt động khi mới triển khai nhưng dần mất hiệu lực:
- Threshold được nới sau nhiều alert.
- Test bị skip vì flaky.
- Approval rule có ngoại lệ mới.
- CODEOWNERS không còn đúng owner.
- Dashboard đổi label nhưng canary query chưa cập nhật.
- Feature flag kill switch không còn được test.
- Runbook trỏ tới công cụ cũ.
- Break-glass TTL bị tăng mà không review.
- Manual override tồn tại lâu hơn expiry.

### 18.1. Tín hiệu control drift

- Tỷ lệ bypass tăng.
- Alert thường xuyên bị silence.
- Test fail được retry cho tới khi pass mà không điều tra.
- Approval exception không có expiry.
- Ownership/roster không còn đúng.
- Control không có lần kiểm chứng gần đây.
- Policy và runtime behavior khác nhau.
- Action item đóng nhưng incident cùng failure mode vẫn tái diễn.

### 18.2. Kiểm soát drift

- Inventory control có owner và review date.
- Version control cho policy, threshold, alert và runbook.
- Alert khi exception quá hạn hoặc control bị disable.
- Periodic test/drill theo rủi ro.
- Review sau architecture/service ownership changes.
- Audit control execution và bypass.
- Xóa control trùng/lỗi thời khi có bằng chứng thay thế.

### 18.3. Không coi mọi control cũ là cần giữ mãi

Control quá chặt hoặc không còn phù hợp có thể gây friction và bypass. Khi kiến trúc thay đổi, review xem objective còn cần, cơ chế còn đúng và control có thể được thay thế bằng cơ chế đơn giản hơn mà vẫn giữ outcome.

## 19. Governance: biến bài học thành tiêu chuẩn vận hành

Một control cần được duy trì sau khi người viết postmortem chuyển nhóm hoặc incident đã đóng.

### 19.1. Vòng đời control

| Giai đoạn | Việc cần làm |
|---|---|
| **Proposed** | Finding và failure scenario có bằng chứng |
| **Designed** | Objective, mechanism, owner, scope và failure behavior |
| **Reviewed** | Risk, security, data và operational review |
| **Implemented** | Code/policy/tool/runbook đã cập nhật |
| **Verified** | Test/drill chứng minh control hoạt động |
| **Monitored** | Theo dõi bypass, failure, false positives và drift |
| **Reviewed/retired** | Cập nhật hoặc gỡ control theo thay đổi hệ thống |

### 19.2. Ưu tiên action items

Không phải mọi finding đều có cùng mức ưu tiên. Có thể xếp hạng theo:
- Mức độ nghiêm trọng nếu failure tái diễn.
- Khả năng tái diễn/tần suất thay đổi.
- Blast radius.
- Data/security impact.
- Khả năng phát hiện.
- Recovery time.
- Mức độ phụ thuộc vào con người.
- Chi phí triển khai và rủi ro của chính control.

Một control ngăn mất dữ liệu hoặc quyền truy cập trái phép có thể ưu tiên cao hơn một cải tiến tài liệu dù cả hai đều được ghi trong postmortem.

### 19.3. Definition of Done cho control action

Một action item chỉ nên đóng khi:
- Objective và failure scenario rõ.
- Control đã được triển khai đúng scope.
- Owner nhận bàn giao vận hành.
- Evidence/test được lưu.
- Failure behavior đã được kiểm tra.
- Exception/expiry/monitoring có owner.
- Tài liệu/runbook được cập nhật.
- Có kế hoạch review hiệu lực.

“Code merged” hoặc “ticket Done” chỉ là một mốc, không phải bằng chứng cuối.

### 19.4. Review liên chức năng

Những control ảnh hưởng nhiều service cần review bởi:
- Service/domain owner.
- Platform/release engineering.
- SRE/observability.
- Security/IAM.
- Data governance khi có dữ liệu.
- Change authority hoặc risk owner.

Không tạo hội đồng mới cho mọi thay đổi. Review theo rủi ro và phạm vi; dùng owner hiện hữu nếu phù hợp.

## 20. Case study A: thêm business guardrail sau duplicate payment

**Tình huống giả định:** Một canary checkout tạo duplicate payment nhưng HTTP status vẫn 200. Incident chỉ được phát hiện qua reconciliation sau 18 phút.

### 20.1. Finding

- Alert chỉ theo 5xx.
- Canary analysis không có metric duplicate transaction.
- Version label không được giữ trong ledger event.
- Promotion tiếp tục tăng cohort khi business outcome đã xấu.

### 20.2. Control design

| Lớp | Control |
|---|---|
| Preventive | Contract/idempotency test cho payment flow |
| Detective | Duplicate invariant theo release/version/cohort |
| Containment | Pause promotion nếu duplicate vượt guardrail hoặc telemetry thiếu |
| Recovery | Reconciliation workflow, payment owner và customer-support process |

### 20.3. Effectiveness test

1. Trong sandbox, inject duplicate event có kiểm soát.
2. Xác nhận metric gắn đúng version/cohort.
3. Xác nhận pipeline hold/pause stage.
4. Xác nhận IC/on-call nhận alert có runbook.
5. Kiểm tra reconciliation không tự replay giao dịch unknown.
6. Chạy một release hợp lệ để bảo đảm guardrail không chặn nhầm.

### 20.4. Bài học

Một alert mới chỉ có giá trị khi nó có đúng mẫu số, version attribution, người nhận và hành động. “Có dashboard duplicate” chưa đủ nếu pipeline vẫn promote và không ai chịu trách nhiệm.

## 21. Case study B: kiểm soát config drift sau emergency change

**Tình huống giả định:** Trong incident, on-call chỉnh retry policy qua console. Service phục hồi. Một ngày sau GitOps reconcile giá trị cũ và lỗi tái diễn.

### 21.1. Control gap

- Không có inventory emergency overrides.
- Desired/effective state không được so sánh.
- GitOps resume không yêu cầu review diff.
- Không có expiry/owner cho manual change.

### 21.2. Controls bổ sung

- Change ledger ghi revision, actor, resource và scope.
- Emergency override tự tạo reconciliation task.
- GitOps preflight phát hiện drift và hold apply ở resource có incident marker.
- Source of truth được cập nhật hoặc override được hoàn tác có kiểm chứng.
- Alert khi emergency override quá expiry.
- Drill mô phỏng controller ghi đè fix.

### 21.3. Failure behavior

Nếu source of truth không rõ hoặc diff có nguy cơ đưa lỗi trở lại, controller phải hold resource trong phạm vi được thiết kế và thông báo owner; không hold vô thời hạn mọi resource không liên quan.

### 21.4. Bài học

Config drift không chỉ là vấn đề “quản lý file”. Nó là rủi ro vận hành khi desired state có thể làm mất mitigation đã được xác minh.

## 22. Case study C: kiểm soát approval và quyền khẩn

**Tình huống giả định:** Một kỹ sư dùng quyền admin chung để sửa IAM trong SEV1. Incident được giảm tác động nhưng audit không xác định được ai thực hiện; quyền admin vẫn tồn tại sau sự cố.

### 22.1. Controls cần bổ sung

- Danh tính cá nhân và scoped elevation.
- Break-glass trigger/authority được định nghĩa.
- TTL và automatic expiry.
- Session/audit logging.
- Alert khi quyền cao được kích hoạt.
- Cleanup/revoke checklist.
- Diễn tập ngoài giờ và đường approver dự phòng.

### 22.2. Kiểm chứng

- Người không đủ quyền không thể mở elevated access.
- User được phép chỉ truy cập resource trong scope.
- Session ghi nhận actor và hành động.
- Quyền tự hết hạn hoặc được thu hồi có audit.
- Alert đến đúng Security/On-call.
- Một emergency action hợp lệ không bị chặn vì không có approver chính, nếu preauthorization/break-glass policy cho phép.

### 22.3. Bài học

Không chỉ hỏi “có approval không?”. Cần biết **ai dùng quyền gì, vào resource nào, trong bao lâu và quyền đã được thu hồi chưa**.

## 23. Case study D: test gate gây bypass thường xuyên

**Tình huống giả định:** Pipeline yêu cầu integration suite chạy 50 phút. Suite flaky và thường timeout. Team liên tục dùng bypass để deploy hotfix, khiến test gate mất tác dụng.

### 23.1. Phân tích

- Control objective có thể đúng: kiểm tra tích hợp trước production.
- Cơ chế không ổn định: test chậm/flaky.
- Failure behavior không phù hợp: bypass quá dễ và không có evidence.
- Control tạo chi phí cao, người dùng có động lực đi vòng.

### 23.2. Cải tiến

- Phân tích test flaky và tách suite theo risk/critical path.
- Chạy fast smoke/contract checks trước, full suite theo policy.
- Parallelize test độc lập.
- Cache/build reproducibility và test environment ổn định.
- Exception có owner, scope, expiry và compensating check.
- Đo false positives, test duration và bypass rate.
- Review định kỳ để bảo đảm không giảm coverage của failure mode quan trọng.

### 23.3. Bài học

Một control chỉ mạnh khi **đủ tin cậy và có thể vận hành**. Nếu control thường xuyên chặn release hợp lệ vì lỗi của chính nó, tổ chức sẽ bình thường hóa bypass.

## 24. Tạo control library và tái sử dụng bài học

Một incident có thể xảy ra ở nhiều service vì dùng chung pipeline, config service, database platform hoặc cách phân quyền. Thay vì mỗi nhóm tạo một control riêng, tổ chức có thể xây **control library** để tái sử dụng objective, policy, test và runbook.

### 24.1. Control library nên chứa gì?

- Control ID, objective và failure scenario.
- Risk tier và phạm vi áp dụng.
- Cơ chế enforcement (pipeline, runtime, policy, alert, runbook).
- Owner/backup và authority.
- Required evidence và audit reference.
- Failure behavior và exception path.
- Test suite, drill scenario và kết quả gần nhất.
- Version, review date, expiry hoặc retirement criteria.

### 24.2. Ví dụ thư viện kiểm soát

| Control | Áp dụng | Bằng chứng |
|---|---|---|
| Artifact provenance gate | Mọi production release | Digest/signature/provenance result |
| Schema compatibility gate | Service có migration | Contract suite result |
| Canary business SLI | Luồng payment/order/identity | Cohort SLI + sample + pipeline decision |
| Emergency change ledger | Incident có production mutation | Change IDs, actor, scope, outcome |
| Config drift gate | GitOps/IaC managed services | Desired/observed/effective diff |
| Break-glass expiry | Elevated access | Session/audit/revoke event |
| Queue replay safety | Consumer/replay operations | Idempotency and range approval |
| Silence expiry | Critical alerts | Owner/expiry inventory and alert |
| Rollback rehearsal | High/critical release | Rehearsal evidence and data compatibility |

### 24.3. Tái sử dụng không có nghĩa áp cùng cấu hình ở mọi nơi

Một control library cần **profile theo service/risk**. Payment có data invariants khác search; authentication có security requirements khác static website. Tái sử dụng objective và framework, nhưng threshold, scope, owner và failure behavior cần phù hợp từng hệ thống.

### 24.4. Versioning và retirement

- Mỗi thay đổi control có review/test.
- Lưu lý do và backward compatibility.
- Xác định service nào đang dùng phiên bản cũ.
- Có migration/retirement plan.
- Không xóa control đang được service khác phụ thuộc mà chưa có thay thế.
- Review sau incident mới và architecture changes.

## 25. Tự động hóa evidence và audit

Nhiều incident cho thấy evidence bị thiếu vì phải thu thập thủ công trong lúc căng thẳng. Có thể tự động liên kết dữ liệu từ CI/CD, change system, runtime, observability và audit store.

### 25.1. Các liên kết hữu ích

- Incident ID ↔ change/decision ID.
- Commit ↔ build ↔ artifact digest.
- Artifact ↔ deployment job ↔ environment/region.
- Change approval ↔ approver identity/authority.
- Deployment ↔ runtime revision/instance inventory.
- Canary stage ↔ SLI/traffic/sample/analysis decision.
- Rollback ↔ artifact/schema compatibility evidence.
- Emergency override ↔ source-of-truth reconciliation task.
- Exception ↔ owner/expiry/revoke event.

### 25.2. Một change record có thể được sinh tự động

~~~yaml
# Illustrative evidence record, not a production schema.
change_evidence:
  incident_id: INC-EXAMPLE-1010
  change_id: CHG-1010-04
  source:
    repository: checkout-service
    commit: "a1b2c3d4"
    artifact_digest: "sha256:example"
  approval:
    authority: "production-change-authority"
    decision_id: DEC-1010-04
    scope: "checkout-api / region-a"
    recorded_at: "2026-12-01T10:20:00+07:00"
  tests:
    contract: passed
    security: passed
    integration: passed
  rollout:
    stage: canary
    cohort: "internal-and-2-percent"
    promotion_decision: hold
  runtime:
    desired_revision: "48"
    observed_revision: "48"
    effective_coverage: "verified for declared inventory"
  outcome:
    user_sli: "under observation"
    data_invariants: "passed in current sample"
    owner: "checkout-service-owner"
~~~

Giá trị ví dụ không phải evidence thật. Trong production, record cần được tạo từ nguồn có thẩm quyền, tránh copy thủ công số liệu hoặc secret.

### 25.3. Giữ audit có thể truy vết nhưng bảo vệ dữ liệu

- Không đưa token, secret, session cookie, payment data hoặc PII vào change record chung.
- Dùng ID/hash/secure link có quyền truy cập.
- Bảo toàn timestamp, actor và event source.
- Phân biệt event time với ingestion time.
- Không cho phép người thao tác sửa lịch sử audit.
- Áp dụng retention theo policy và nghĩa vụ liên quan.

## 26. Bảo đảm control không tạo false confidence

Một control có thể cho kết quả “pass” trong khi failure mode vẫn còn.

### 26.1. Các kiểu false confidence

- Test pass nhưng fixture không chứa enum/state mới.
- Canary pass vì không có traffic ở cohort bị ảnh hưởng.
- Approval tồn tại nhưng approver không có authority.
- Rollback button có nhưng binary cũ không đọc schema mới.
- Alert hoạt động nhưng route tới pager đã lỗi.
- GitOps diff sạch nhưng process đang dùng environment override.
- Feature flag off nhưng allowlist rule vẫn bật.
- Backup job thành công nhưng restore chưa từng được thử.
- Change ticket đóng nhưng exception vẫn chưa expiry.

### 26.2. Kiểm chứng từ đầu đến cuối

Một test control nên đi qua chuỗi:
1. Tạo điều kiện/failure signal giả lập.
2. Control nhận đúng signal và scope.
3. Enforcement thực hiện hành vi đã thiết kế.
4. Người/nhóm chịu trách nhiệm nhận notification.
5. Audit lưu bằng chứng đầy đủ.
6. Recovery path hoạt động.
7. Không chặn nhầm trường hợp hợp lệ.

### 26.3. Độc lập giữa control và bằng chứng

Nếu cùng một code path vừa thực hiện change vừa tự báo “đã an toàn”, cần xem có nguồn xác minh độc lập phù hợp không. Ví dụ:
- Deployment job success được đối chiếu runtime inventory.
- Config saved được đối chiếu process effective value.
- Flag service response được đối chiếu actual exposure.
- Restore job success được đối chiếu data invariants.
- Approval record được đối chiếu identity/authority.

Không phải lúc nào cũng cần người thứ hai; nhưng với rủi ro cao, bằng chứng độc lập hoặc verifier tách vai có thể là kiểm soát quan trọng.

## 27. Runbook: bổ sung kiểm soát từ bài học incident

~~~text
RUNBOOK — Convert incident learning into effective change controls

PURPOSE
  Turn incident evidence into controls that prevent, detect, contain
  or recover from recurring change-related failure modes.

TRIGGER
  A postmortem, incident review, near miss or control failure identifies
  a gap in change safety or operational recovery.

1. COLLECT EVIDENCE
   - Preserve timeline, impact, change IDs, artifacts and runtime state.
   - Separate verified facts, hypotheses and unknowns.
   - Identify direct mechanisms and contributing conditions.

2. DEFINE FAILURE SCENARIO
   - State what could happen, under which conditions and to whom.
   - Include data/security/dependency effects and blast radius.
   - Avoid person-only conclusions.

3. DEFINE CONTROL OBJECTIVE
   - State the outcome that must be protected.
   - Identify scope, risk tier and acceptable residual risk.
   - Choose prevention, detection, containment and/or recovery layers.

4. DESIGN THE CONTROL
   - Select enforcement point: review, CI/CD, policy, runtime, alert or runbook.
   - Assign control owner, operator, verifier and authority.
   - Define trigger, evidence, failure behavior, exception and expiry.

5. IMPLEMENT AND REVIEW
   - Update code, policy, pipeline, telemetry or operating procedure.
   - Review security/data/service dependencies.
   - Version the control and preserve traceability.

6. TEST THE CONTROL
   - Positive, negative, boundary and failure-mode tests.
   - Simulate missing telemetry, partial apply and stale approval.
   - Verify hold/pause/alert/recovery behavior and audit evidence.
   - Check false positives and valid release paths.

7. ROLL OUT SAFELY
   - Use report-only/shadow mode when appropriate.
   - Apply by service/cohort/risk tier.
   - Monitor false positives, bypasses and operational load.
   - Define rollback/disable path for the control itself.

8. VERIFY EFFECTIVENESS
   - Confirm control operated in representative scenarios.
   - Measure prevention/detection/containment/recovery outcome.
   - Record evidence, owner, date and residual gaps.

9. GOVERN AND MAINTAIN
   - Add to control library and service ownership.
   - Set review/expiry and drift alerts.
   - Review after incidents, architecture or dependency changes.
   - Retire redundant controls only with a verified replacement.

10. CLOSE THE POSTMORTEM ACTION
   - Close only when implementation and effectiveness evidence exist.
   - Update runbook, training and tabletop scenarios.
   - Communicate remaining risk and ownership.
~~~

### 27.1. Mẫu control review

~~~text
CONTROL EFFECTIVENESS REVIEW

Control ID / version:
Related incident / finding:
Failure scenario:
Control objective:
Scope and risk tier:
Owner / operator / verifier:
Enforcement point:
Trigger and expected behavior:
Evidence source and freshness:
Positive test:
Negative / failure-mode test:
Observed false positives / bypasses:
Exceptions and expiry:
Residual risk:
Last verified / next review:
Decision: keep / improve / replace / retire
Action owner and due date:
~~~

## 28. Diễn tập: từ finding đến control có hiệu lực

### 28.1. Tabletop tám lượt

**Lượt 1 — Finding:** postmortem cho biết canary gây duplicate nhưng HTTP 5xx không tăng. Người học viết failure scenario và control objective.

**Lượt 2 — Đề xuất alert:** nhóm đề xuất dashboard duplicate. Người học xác định sample, version attribution, owner và action khi vượt threshold.

**Lượt 3 — Promotion gate:** pipeline vẫn promote khi telemetry missing. Người học định nghĩa fail behavior và policy test.

**Lượt 4 — False positive:** metric duplicate có noise do event replay hợp lệ. Người học điều chỉnh semantics/mẫu số và test release hợp lệ.

**Lượt 5 — Exception:** emergency release cần bypass một gate. Người học xác định authority, scope, expiry và compensating control.

**Lượt 6 — Control drift:** CODEOWNER đã chuyển nhóm, approval route không còn người nhận. Người học phát hiện owner drift và cập nhật roster.

**Lượt 7 — Incident tái diễn:** một duplicate signal xuất hiện trên canary. Người học kiểm tra control phát hiện, pause promotion, audit và runbook.

**Lượt 8 — Effectiveness review:** action item đã triển khai nhưng drill không bắt được failure. Người học không đóng ticket, sửa control và chạy lại test.

### 28.2. Diễn tập kỹ thuật trong sandbox

- Tạo pipeline có policy gate và metric giả lập.
- Inject business invariant failure nhưng giữ HTTP 200.
- Làm telemetry label missing ở một cohort.
- Giả lập approval stale sau khi artifact digest đổi.
- Tạo một exception có expiry rồi kiểm tra cảnh báo/revoke.
- Làm config controller ghi đè emergency value.
- Kiểm tra audit evidence và control owner notification.
- Chạy release hợp lệ để đo false positive.
- Đưa control vào report-only rồi enforce theo scope.
- Xác minh rollback/disable control không làm mất audit.

Không thực hiện destructive changes, dùng secret thật hoặc tạo giao dịch khách hàng trong diễn tập.

### 28.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| **Evidence reasoning** | Phân biệt fact, mechanism, contributing condition và gap |
| **Objective** | Control objective gắn đúng failure mode |
| **Design** | Có preventive/detective/containment/recovery phù hợp |
| **Ownership** | Owner/operator/verifier và authority rõ |
| **Enforcement** | Control đặt đúng điểm, có failure behavior |
| **Testing** | Positive/negative/boundary/failure-mode tests |
| **Exception** | Scope, expiry, compensating control và audit |
| **Effectiveness** | Drill chứng minh control bắt failure mode |
| **Governance** | Version, review, drift và retirement |
| **Learning** | Postmortem action đóng theo evidence |

## 29. Bài tập áp dụng có lời giải

### Bài A — Action item quá chung

Postmortem ghi “cải thiện monitoring sau canary”. Không có owner hoặc metric cụ thể.

**Câu hỏi:** Chuyển thành control như thế nào?

**Gợi ý:** Viết failure scenario, chọn business invariant, version/cohort label, sample/freshness, owner, promotion hold behavior và fault-injection test.

### Bài B — Approval thêm một tầng

Incident do thiếu schema compatibility test. Nhóm đề xuất yêu cầu ba manager approval cho mọi release.

**Câu hỏi:** Control có đúng gap?

**Gợi ý:** Không trực tiếp. Cần contract test old-reader/new-data ở CI và chặn promotion khi fail; approval theo risk có thể bổ sung nhưng không thay test.

### Bài C — Dashboard có nhưng không có hành động

Một dashboard duplicate-payment được tạo, nhưng pipeline không đọc metric và on-call không được alert.

**Câu hỏi:** Đây là control nào?

**Gợi ý:** Mới là visibility/observation, chưa phải detective control hoàn chỉnh. Cần threshold, owner, notification, action và kiểm thử end-to-end.

### Bài D — Telemetry missing

Canary analysis không nhận được metric trong 5 phút nhưng pipeline mặc định coi lỗi bằng 0.

**Câu hỏi:** Điều chỉnh failure behavior?

**Gợi ý:** Với metric critical, thiếu evidence phải hold/pause hoặc chuyển sang manual verification được ủy quyền; không biến missing thành pass.

### Bài E — Control false positive

Một policy chặn mọi release có thay đổi database config, kể cả tăng connection pool trong scope nhỏ.

**Câu hỏi:** Cải tiến?

**Gợi ý:** Phân loại risk theo scope/capacity/data impact, thêm review/threshold phù hợp và test release hợp lệ; không bỏ gate dữ liệu critical.

### Bài F — Exception vô thời hạn

WAF exception được tạo trong incident, không có expiry, người tạo đã chuyển nhóm.

**Câu hỏi:** Cần control gì?

**Gợi ý:** Exception register có owner/backup/expiry, alert trước/sau expiry, Security review và kiểm tra traffic trước khi gỡ.

### Bài G — Test rollback không đại diện

Rollback rehearsal chỉ chạy với database rỗng, trong khi production có enum mới và queue message mới.

**Câu hỏi:** Bằng chứng đã đủ?

**Gợi ý:** Chưa. Bổ sung fixture old-reader/new-data, event compatibility, pending transactions và side effects; test trên trạng thái hỗn hợp.

### Bài H — CODEOWNERS cũ

File payment được CODEOWNER là kỹ sư đã nghỉ, branch protection không còn reviewer hợp lệ.

**Câu hỏi:** Control có hoạt động?

**Gợi ý:** Không. Cần owner mapping có review/expiry, alert ownership drift và test branch protection.

### Bài I — Approval stale

Artifact digest thay đổi sau approval nhưng pipeline vẫn dùng approval cũ.

**Câu hỏi:** Control cần gì?

**Gợi ý:** Gắn approval với commit/digest/scope; invalidation tự động khi source/artifact/scope đổi; negative test stale approval.

### Bài J — Canary theo phần trăm

Canary 1% gồm toàn bộ một tenant enterprise, chiếm 35% giao dịch.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Phần trăm request không phản ánh blast radius. Cần exposure theo tenant/transaction, cohort guardrail và tenant-aware rollback/flag.

### Bài K — Break-glass audit

Break-glass access có TTL nhưng session log không lưu actor/action.

**Câu hỏi:** Đủ control chưa?

**Gợi ý:** Chưa. Cần identity-bound session, audit event và verifier/revoke evidence; test cả expiry và hành động trong session.

### Bài L — GitOps reconcile

Incident fix được sửa tay; GitOps tự ghi đè sau khi controller resume.

**Câu hỏi:** Control objective?

**Gợi ý:** Không reconcile emergency resource nếu desired/effective state chưa được hòa giải; thêm drift detection, review diff và source-of-truth update gate.

### Bài M — Control đã merged

Ticket ghi “policy code merged”, nhưng chưa chạy negative test.

**Câu hỏi:** Có thể đóng action?

**Gợi ý:** Chưa. Phải kiểm tra enforcement, failure behavior, audit, exception path và release hợp lệ; cần evidence test/drill.

### Bài N — Control quá nhiều bypass

Integration test thường flaky, đội dùng bypass gần như mỗi ngày.

**Câu hỏi:** Xử lý ra sao?

**Gợi ý:** Phân tích flaky root cause, giảm thời gian và cải thiện môi trường, chia suite theo risk; exception có owner/expiry và compensating control; đo bypass rate.

### Bài O — Alert không ai nhận

Metric đã alert nhưng pager routing trỏ tới team đã giải thể.

**Câu hỏi:** Control gap thuộc loại nào?

**Gợi ý:** Implementation/ownership/evidence gap. Cần roster sync, route test, owner review và synthetic alert test.

### Bài P — Hai controls trùng nhau

Hai approval gate đều hỏi “test pass?” nhưng không xem loại test hoặc risk.

**Câu hỏi:** Có nên giữ cả hai?

**Gợi ý:** Review mục tiêu và assurance độc lập. Có thể hợp nhất hoặc thay một gate bằng automated evidence và domain review có chuyên môn.

### Bài Q — Action item đóng nhưng incident lặp lại

Một incident tương tự xảy ra dù action item “thêm alert” đã Done.

**Câu hỏi:** Hậu kiểm gì?

**Gợi ý:** Alert có phát hiện không, có label/sample không, ai nhận, có hành động pause không, threshold đúng không, control có bị bypass/drift? Reopen action với effectiveness gap.

### Bài R — Chọn control cho direct data repair

Một incident yêu cầu sửa 500 payment records. Nhóm đề xuất chỉ thêm approval checkbox.

**Câu hỏi:** Cần các lớp control nào?

**Gợi ý:** Preventive: source-of-truth/invariant, dry-run, exact scope, independent review theo policy. Detective: before/after counts/checksums/reconciliation. Containment: safe stop/checkpoint, giới hạn batch. Recovery: compensation/restore/reconciliation và owner. Approval là một phần, không phải toàn bộ.
## 30. Checklist: từ finding tới control có hiệu lực

Trước khi đóng action item trong postmortem, kiểm tra:

- [ ] **Evidence:** Finding dựa trên timeline/log/metric/audit nào? Fact và hypothesis đã tách?
- [ ] **Failure scenario:** Đã mô tả điều kiện, tác động, blast radius và đối tượng chịu ảnh hưởng?
- [ ] **Control objective:** Đã nêu trạng thái cần bảo vệ và tiêu chí đạt?
- [ ] **Control layer:** Đã chọn preventive, detective, containment, recovery hay tổ hợp?
- [ ] **Risk fit:** Độ mạnh của control phù hợp data/security/reversibility và blast radius?
- [ ] **Enforcement point:** Control nằm đúng chỗ có thể ngăn/phát hiện failure?
- [ ] **Owner:** Control Owner, Operator, Verifier và authority được xác định?
- [ ] **Scope:** Service, environment, region, tenant, release type và dependency rõ?
- [ ] **Trigger:** Biết lúc nào control phải chạy?
- [ ] **Evidence:** Có nguồn log/metric/audit, freshness và secure reference?
- [ ] **Failure behavior:** Không đạt thì hold, alert, pause, abort hay manual review?
- [ ] **Exception:** Có authority, scope, expiry, compensating control và audit?
- [ ] **Testing:** Positive, negative, boundary và failure-mode tests đã chạy?
- [ ] **Operational readiness:** On-call biết nhận tín hiệu và runbook hướng dẫn hành động?
- [ ] **False positives:** Release hợp lệ có đi qua được mà không tạo bypass thường trực?
- [ ] **Effectiveness:** Drill chứng minh control bắt đúng scenario?
- [ ] **Governance:** Version, review date, expiry và drift monitoring có?
- [ ] **Handover:** Owner nhận duy trì và có thời gian/nguồn lực?
- [ ] **Residual risk:** Phần rủi ro còn lại được chấp nhận đúng thẩm quyền?
- [ ] **Postmortem closure:** Action chỉ đóng khi có evidence hiệu lực, không chỉ khi code/ticket merged?

Năm câu hỏi ngắn khi review control:

> **Failure mode nào được ngăn, phát hiện, giới hạn hoặc phục hồi?**  
> **Control chạy ở đâu, ai sở hữu và bằng chứng nào chứng minh nó đã chạy?**  
> **Nếu control không chạy hoặc evidence thiếu, hệ thống sẽ làm gì?**  
> **Đã thử tình huống thất bại, exception và release hợp lệ chưa?**  
> **Ai duy trì control, review drift và chịu trách nhiệm khi kiến trúc thay đổi?**

## 31. Kết luận thực hành

Bổ sung kiểm soát thay đổi từ bài học của sự cố là bước biến kinh nghiệm vận hành thành khả năng phòng vệ lâu dài. Postmortem cung cấp evidence và bối cảnh; control design chuyển chúng thành objective, cơ chế, owner, enforcement, failure behavior và phép thử.

Một hệ thống change trưởng thành kết hợp nhiều lớp: review và compatibility test trước thay đổi; risk-based approval và progressive delivery khi apply; business SLI, data invariants và drift detection sau deploy; pause/containment, rollback/fix-forward khi có regression; reconciliation và handoff sau incident. Không có một approval gate hoặc dashboard duy nhất thay thế được toàn bộ chuỗi này.

Control cũng phải được duy trì. Exception có expiry, owner thay đổi cần được cập nhật, policy được test, alert được xác minh, rollback được diễn tập và action item được đóng bằng evidence. Nếu control tạo quá nhiều false positives hoặc bị bypass thường xuyên, đó là tín hiệu cần cải tiến thiết kế chứ không phải lý do bỏ kiểm soát âm thầm.

**Một bài học chỉ thật sự được chuyển hóa khi lần thay đổi tiếp theo có xác suất gây cùng failure mode thấp hơn, hoặc tổ chức phát hiện và giới hạn tác động nhanh hơn — và có thể chứng minh điều đó bằng kiểm thử, diễn tập và dữ liệu vận hành.**
