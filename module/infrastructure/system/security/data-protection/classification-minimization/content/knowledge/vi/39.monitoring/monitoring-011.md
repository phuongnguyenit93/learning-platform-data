# Remediation backlog

Trong chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Remediation backlog** là tập các phát hiện, sai lệch và nghĩa vụ xử lý dữ liệu **chưa được giải quyết hoặc chưa có bằng chứng xác minh kết quả**, được quản trị xuyên suốt các hệ thống, chủ sở hữu, biện pháp kiểm soát và thời hạn. Đây không chỉ là danh sách bug để lập trình viên sửa: backlog phải giúp tổ chức hiểu **dữ liệu nào chịu ảnh hưởng, rủi ro nằm ở đâu, ai được quyền quyết định, bước nào đang bị chặn, việc khắc phục tác động đến những bản sao nào và mức độ tin cậy của kết quả**.

Phạm vi module là **phân loại dữ liệu từ kiểm kê và gắn nhãn nhạy cảm, tối thiểu hóa theo mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời**. Vì vậy, một backlog item có thể bắt nguồn từ cột chưa phân loại, endpoint trả dư dữ liệu, nhãn sai, quyền export quá rộng, bản sao CI chứa PII, DLQ không được xóa, log lưu token, hoặc nhà cung cấp chưa xác nhận disposition. Mỗi nhóm có nghĩa vụ kỹ thuật, bằng chứng và quy trình phê duyệt khác nhau.

Ví dụ giả lập: một hệ thống giao hàng xóa thông tin người nhận khỏi database chính. Team đóng ticket DELETE_CUSTOMER vì truy vấn trả 404, nhưng Redis còn cache, Kafka DLQ chứa event cũ, đối tác đã tải CSV và backup có thể phục hồi record. Nếu backlog chỉ cập nhật một checkbox “source deleted”, tổ chức vừa **bỏ sót các bản sao** vừa công bố sai mức hoàn thành. Backlog tốt phải ghi riêng **source row verified disposed**, **cache pending**, **DLQ pending**, **partner response unknown**, **backup retained under approved schedule/restore gate**, và chỉ nói hoàn tất đúng phần có chứng cứ.

> **Nguyên tắc cốt lõi:** **Phát hiện → ưu tiên theo rủi ro → xử lý đúng thẩm quyền → kiểm tra trên data plane → xác minh theo từng đối tượng/bản sao → theo dõi tái phát.** “Ticket closed”, “pull request merged”, “provider returned Accepted” và “scan không còn cảnh báo” đều **không tự là bằng chứng một vấn đề đã được khắc phục hoàn toàn**.

Toàn bộ policy, tên trường, nhãn, ngưỡng, thời hạn, vai trò và ví dụ code trong bài là minh họa cho học tập, **không phải chính sách của một tổ chức, ngưỡng SLO mặc định hoặc quy định pháp lý áp dụng phổ quát**. Cần đối chiếu data owner, security/privacy/legal khi phù hợp, records management, contracts và cấu hình vendor thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của remediation backlog trong **monitoring, data classification, minimization, DLP, access, retention, deletion và lifecycle**.
2. Phân biệt **detection, finding, vulnerability, incident, task, remediation plan, exception, accepted risk và verified closure**.
3. Xây một ticket có **source/field/copy scope, classification, purpose, owner, finding evidence, desired control, dependencies, due policy và verification criteria**.
4. Thiết kế **state machine**, điều kiện chuyển trạng thái, phân quyền, re-open, SLA/OLA, hold và deadline history.
5. Ưu tiên theo **risk tier, exposure, exploitability, volume, time, confidence, owner readiness**, không coi mọi ticket bằng nhau.
6. Duy trì **duplicate/correlation/parent–child ticket graph**, không đếm gian khi split/merge/reassign.
7. Viết playbook cho backlog nhãn sai, thiếu classification, thừa dữ liệu API, masking, DLP, logs, SaaS, AI/RAG, event, backup và nonprod.
8. Phân biệt **source fix, containment, temporary mitigation, compensating control, durable remediation, accepted exception và per-copy verified disposition**.
9. Tính và diễn giải **backlog size, aging, time-to-triage, time-to-remediate, overdue, inflow/outflow, reopen, burn-down và risk exposure time**.
10. Xây **SQL fact tables/queries, YAML policy, JSON ticket, Java service và biểu đồ Mermaid**, đồng thời hiểu các giới hạn dữ liệu.
11. Thiết kế **alerts, dashboards, runbook, incident escalation, audit, evidence and least privilege** mà không để backlog trở thành kho raw PII.
12. Áp dụng **unit/integration/E2E/contract tests** để xác minh kết quả và tránh tái phát, không kết thúc ở “có commit sửa lỗi”.

## 2. Remediation backlog là gì, không phải gì?

Backlog tập trung vào **những công việc có action, owner và tiêu chí kết thúc kiểm chứng được**. Một phát hiện có thể mở ra nhiều bước: hạn public access trước, cập nhật label, sửa pipeline, xử lý các copies, kiểm thử và xác minh lại.

| Đối tượng | Ý nghĩa | Điều không thể suy |
|---|---|---|
| **Detection signal** | Bộ quét/giám sát nhận thấy dấu hiệu | Đã xác minh chính xác |
| **Finding** | Vấn đề có scope và evidence đã phân loại | Đã có kế hoạch hoàn chỉnh |
| **Remediation ticket** | Work item với owner, action, priority | Fix đã được áp dụng |
| **Incident** | Sự cố cần ứng phó theo process | Có thể chờ sprint backlog |
| **Containment** | Giảm tiếp diễn/tiếp xúc tức thời | Root cause và copies đã xử lý |
| **Root-cause fix** | Sửa cơ chế sinh lỗi | Old data/leaked copies biến mất |
| **Compensating control** | Giảm rủi ro khi chưa sửa gốc | Tương đương durable remediation |
| **Risk exception/acceptance** | Quyết định có thẩm quyền trong scope | Issue được xác minh đã sửa |
| **Verification evidence** | Kết quả đo/readback từ data plane | Không còn unknown outside scope |
| **Closure** | Kết luận theo contract, có evidence | Mọi copy trên thế giới không còn |

### 2.1. Backlog có thể chứa technical debt và data obligations

Một missing label là governance debt; một public Restricted export có thể là incident; một vendor copy pending deletion là lifecycle obligation; một stale access grant là security finding. Không ép tất cả vào một loại bug code.

### 2.2. Không dùng backlog thay incident response

Khi phát hiện credential đang bị lộ, endpoint public chứa Restricted records hoặc thay đổi quyền trái thẩm quyền, có thể cần **containment và incident escalation ngay**, sau đó backlog theo dõi durable fix và copies. Không chờ quy trình xếp sprint thông thường.

### 2.3. Không biến backlog thành data lake

Ticket chỉ cần controlled refs, loại finding, status, owner, severity, evidenceRef và summaries an toàn; **không đính raw phone, card number, token, full log, email body hoặc CSV** để chứng minh lỗi.

## 3. Phạm vi: các loại tồn đọng bảo vệ dữ liệu

Backlog có thể bao phủ:

| Loại | Ví dụ |
|---|---|
| Inventory gap | SaaS app/bucket/topic không có owner hoặc connector |
| Classification gap | Field mới UNKNOWN, file không nhãn |
| Misclassification | Raw contact gắn Public, nhãn conflict |
| Label propagation | ETL/RAG index mất classification/ACL |
| Collection overreach | Form bắt trường không cần |
| Processing overreach | Job đọc/giữ raw input sau khi đã đủ aggregate |
| Access/ABAC | Role có thể đọc raw data ngoài purpose |
| Masking | UI che nhưng API vẫn trả raw |
| Sharing/DLP | CSV nhạy cảm tới wrong recipient/public link |
| API/event contract | Full entity phát trên shared topic |
| Logs/telemetry | Request body/credential trong gateway/APM |
| Test/development | Production data xuất vào CI/local laptop |
| Retention | Quá hạn chưa xử lý; job bị lỗi |
| Deletion/correction | Source đã xóa, search/warehouse chưa |
| Backup/restore | Restore có nguy cơ hồi sinh tombstoned record |
| Third-party/SaaS | Provider chưa xác nhận cleanup |
| Analytics/AI | Dataset/model prompt dùng data ngoài purpose |
| Quality/accuracy | Field nguồn sai tạo decisions sai |
| Monitoring coverage | Connector 403, partial scans, QA false negatives |

### 3.1. Nhiều findings có thể chung một root cause

Một ORM entity serializing toàn bộ có thể gây overexposure ở REST, logs và event. Có parent remediation sửa root cause nhưng **không bỏ child work** cần xử lý từng bản đã xuất và từng recipient.

### 3.2. Không có lỗ hổng đã quan sát khác không có nghĩa an toàn

Một scanner bị mất quyền có thể không phát hiện vấn đề mới. Missing telemetry và unobserved copy paths là finding hợp lệ, không tự đóng vì “zero incidents”.

### 3.3. Prioritize high-risk trước khi đẹp dashboard

Một public Restricted object có thể cần xử lý trước hàng nghìn Internal fields chưa có nhãn. Backlog giúp phối hợp nguồn lực theo **hậu quả và khả năng đang phơi nhiễm**, không chỉ theo số item.

## 4. Đơn vị quản lý và phạm vi finding

Một finding phải có **đối tượng và điều kiện** đủ cụ thể để owner sửa và verifier kiểm.

| Finding unit | Identity minh họa | Cách xác minh |
|---|---|---|
| Field/schema path | sourceRef + fieldPathRef + version | Label readback, schema diff |
| API operation | serviceRef + operationRef + profile | Actual response + auth tests |
| Object/version | storageRef + opaqueObjectRef + version | Effective ACL/label/retention |
| Sharing edge | sourceRef → recipientRef + purpose | Recipient scope/contract |
| Event field | topicRef + eventType + schemaVersion + path | Payload contract/broker ACL |
| Log stream | emitterRef + eventSchemaRef | No raw field + sink inspection |
| Data copy | copyRef + sourceVersion + location | Disposition/readback |
| IAM grant | principalRef + resourceRef + action | Effective access after change |
| Retention job | recordFamilyRef + scheduleRef | Job outcomes and exceptions |
| Connector gap | sourceRef + scan capability | Complete scan + health |
| AI/RAG index | indexRef + sourceSet + policyVersion | Current ACL/label/lineage |
| Incident effect | incidentRef + affected scope | Approved response milestones |

### 4.1. Một issue quá rộng rất khó đóng đúng

“Xóa PII trong hệ thống” không có kết quả đo được. Tách theo source, copy, operation, tenant scope, recipient và risk tier, có parent để phối hợp.

### 4.2. Một issue quá nhỏ có thể tạo ticket storm

Nếu một misconfigured logger sinh 50.000 matching log events, parent ticket sửa logger và child copy-disposition plan có thể hiệu quả hơn 50.000 tickets trùng; vẫn giữ counts/affected scope và evidence.

### 4.3. Unknown membership

Một lineage edge cho biết warehouse dataset *có thể* chứa dữ liệu bị ảnh hưởng, không chứng minh từng row cụ thể. Ticket ghi CANDIDATE_COPY/UNKNOWN, yêu cầu membership resolution trước destructive action.

## 5. Finding taxonomy và severity taxonomy tách biệt

**Finding category** nói sai cái gì; **severity** nói hậu quả/khẩn cấp trong bối cảnh hiện tại; **priority** nói thứ tự xử lý dựa vào risk và nguồn lực.

### 5.1. Loại sai lệch

- MISSING_LABEL, INVALID_LABEL, STALE_LABEL, LABEL_DOWNGRADE, LABEL_CONFLICT.
- UNINVENTORIED_SOURCE, UNOBSERVABLE_CONNECTOR, PARTIAL_SCAN, UNOWNED_ASSET.
- EXCESSIVE_COLLECTION, EXCESSIVE_RESPONSE_FIELD, UNAUTHORIZED_RECORD_ACCESS.
- UNMASKED_RAW_FIELD, UNAPPROVED_SHARE, PUBLIC_SENSITIVE_OBJECT.
- RAW_SECRET_IN_LOG, SQL_BIND_CAPTURE, EVENT_PAYLOAD_OVEREXPOSURE.
- RETENTION_EXPIRED_UNDISPOSED, UNVERIFIED_DELETION, STALE_REPLICA.
- UNCONTROLLED_TEST_COPY, AI_CONTEXT_OUTSIDE_PURPOSE, RESTORE_RESURRECTION.
- MISSING_AUDIT, UNKNOWN_VENDOR_COPY, UNSUPPORTED_DATA_MODALITY.

### 5.2. Severity theo tác động, không theo tên detector

Một missing label trên documentation Public không giống một missing label trên file chứa credentials có public link. Sử dụng classification dự kiến, access/effective exposure, environment, volume, Integrity/Availability impact và obligations.

### 5.3. Cẩn trọng với confidence

Detector confidence thấp không tự giảm hậu quả nếu object public có dấu hiệu chứa credential. Có thể tạo REVIEW_HIGH_IMPACT và containment nếu policy cho phép; tránh khóa hành động vào một ngưỡng ML không calibrated.

### 5.4. Không dùng severity để mặc định deadline pháp lý

Thời hạn xử lý có thể đến từ policy nội bộ, contract, regulator hoặc incident plan. Ví dụ S1/S2 và giờ trong bài là minh họa, không tự thay approved requirements.

## 6. Một remediation ticket đủ “actionable” cần những gì?

Một template gợi ý:

| Field | Chức năng | Lưu ý an toàn |
|---|---|---|
| findingRef/ticketRef | Identity, dedup | Opaque, không raw PII |
| findingCategory | Tên vi phạm chuẩn | Enum, không free-text input |
| sourceRef/unitRef/version | Đối tượng cần sửa | Mapping có quyền |
| scope/environment/tenantCompartment | Độ phủ | Không đưa tenant secrets |
| classification/riskTier | Ưu tiên | Trusted evidence |
| dataPurpose/recipientScope | Context | Có owner approval |
| detectedAt/firstSeenAt | Aging | Phân biệt event vs scan time |
| evidenceRef/detectorRef | Tái hiện | Không đính raw matches |
| observedControlState | Thực trạng | Có scan mode/limitations |
| requiredEndState | Acceptance | Có measurable criteria |
| accountableOwner/executor/reviewer | Trách nhiệm | RACI/SoD |
| severity/priority/reason | Triage | Theo approved scoring |
| duePolicyRef/effectiveDueAt | Timeliness | History/version |
| dependencies/parentRef | Work graph | Chống vòng phụ thuộc |
| state/stateChangedAt | Workflow | Append-only transitions |
| remediationPlanRef/changeRef | Cách sửa | Scope và rollback |
| exception/hold refs | Ngoại lệ | Không tự biến thành Verified |
| verificationPlanRef | Test/readback | Trước khi đóng ticket |
| actualOutcome/evidenceAt | Kết quả | Verified/Pending/Held/Unknown |
| recurrenceRef | Tái phát | Không reset lịch sử |

### 6.1. Ticket cần cả expected và actual

“Chặn public download” là mục tiêu; **đã thấy effective access DENY cho anonymous principal trên object/version đúng scope** mới là một phần bằng chứng. Kết quả một lần test không đảm bảo mọi alternate path; ghi limitations.

### 6.2. Không paste sample sensitive values

Dùng category “payment credential found in gateway telemetry” và controlled evidenceRef, không ghi raw JWT hoặc 4 số đầu/cuối card trong title/chat.

### 6.3. Ticket description nên dùng ngôn ngữ hành động

Thay “sửa dữ liệu nhạy cảm” bằng “bỏ raw recipientPhone khỏi response OrderStatusView, thêm negative tests và đánh giá retained API gateway logs”.

## 7. State machine của remediation backlog

Một state machine minh họa với hai hướng riêng cho finding và kết quả xử lý copy:

~~~mermaid
flowchart TD
    A["DETECTED"] --> B["TRIAGE"]
    B --> C{"Valid finding?"}
    C -->|No, verified false positive| X["FALSE_POSITIVE_CLOSED"]
    C -->|Yes| D["OWNED_AND_SCOPED"]
    D --> E["PLANNED"]
    E --> F["IN_REMEDIATION"]
    F --> G["READY_FOR_VERIFICATION"]
    G --> H{"Evidence passes?"}
    H -->|Yes, complete scope| I["VERIFIED_CLOSED"]
    H -->|No| J["REOPENED"]
    J --> D
    D --> K["BLOCKED_OR_DEPENDENT"]
    K --> E
    D --> L["EXCEPTION_REVIEW"]
    L --> M["RISK_ACCEPTED_WITH_EXPIRY"]
    M --> N["REVIEW_AT_EXPIRY"]
    N --> D
    F --> O["INCIDENT_ESCALATED"]
    O --> F
~~~

### 7.1. Trạng thái cần định nghĩa semantics chặt

DETECTED không đồng nghĩa confirmed; TRIAGE có thể tìm duplicate/false positive; READY_FOR_VERIFICATION là executor khẳng định fix deployed và gửi evidence; VERIFIED_CLOSED chỉ do verifier đủ thẩm quyền xác nhận theo acceptance.

### 7.2. Closure types phải tách

FALSE_POSITIVE_CLOSED có lý do/evidence; DUPLICATE_LINKED chuyển về canonical ticket; RISK_ACCEPTED_WITH_EXPIRY không phải remediation; VERIFIED_CLOSED là kết quả xử lý theo contract. Dashboard phân biệt, không gọi tất cả là “fixed”.

### 7.3. Không reset tuổi finding khi reopen

Nếu một finding mở từ tháng trước rồi bị đóng sai, reopen phải giữ originalFirstSeenAt và incident/copy history. Không tạo ticket mới để reset SLA.

### 7.4. Incident escalation là event, không necessarily end state

Một critical public exposure cần incident workflow đồng thời; backlog lưu durable tasks và recovery evidence, không đẩy incident vào “blocked” rồi chờ sprint.

## 8. Quy tắc chuyển trạng thái và kiểm soát thẩm quyền

| Transition | Actor được ủy quyền | Evidence/điều kiện |
|---|---|---|
| Detected → Triage | Scanner/rules/triage bot | SourceRef, category, observedAt |
| Triage → Confirmed | Qualified triager | Scope, confidence, control evidence |
| Triage → False positive | Independent reviewer theo risk | Reason, validation evidence |
| Confirmed → Owned | Accountable owner assignment | Owner acceptance/route |
| Owned → Planned | Executor + owner | Scoped remediation plan/rollback |
| Planned → In progress | Executor | Work item/changeRef |
| In progress → Ready to verify | Executor | Deployed config/version, tests |
| Ready → Verified closed | Authorized verifier | Actual readback, checks, copy outcomes |
| Ready → Reopened | Verifier/monitor | Failed acceptance, evidenceRef |
| Any active → Blocked | Owner/triager | Dependency, blocker reason, next action |
| Active → Exception review | Approved risk authority | Scope, justification, expiry |
| Exception → Risk accepted | Independent authority | Mitigations, residual risk, review date |
| Expired exception → Active | Policy/reviewer | Updated risk re-triage |
| Active → Incident escalation | Security/incident trigger | IncidentRef, containment decision |

### 8.1. Separation of duties

Đối với high-risk, người viết fix không nên tự kiểm và đóng ticket nếu policy yêu cầu independent verification. Data owner quyết classification, IAM owner kiểm effective permissions, records/legal xét hold/retention.

### 8.2. Không chuyển sang CLOSED từ pull request merged

PR merged, deployment green hoặc Jira resolution Done chỉ là workflow progress. Check actual production/staging output theo deployment environment và copied data trong scope.

### 8.3. Mọi transition có history

Lưu actor, state before/after, occurredAt, policyVersion, reason/category, evidenceRef. Không sửa overwritten state history khi đổi owner, priority hoặc due date.

## 9. Severity, priority, urgency và SLA/OLA

Bốn khái niệm thường bị nhầm:

- **Severity:** Mức tác động tiềm ẩn/đang diễn ra theo sensitivity, exposure, Integrity/Availability và obligations.
- **Urgency:** Tính cấp bách theo thời gian phơi nhiễm, thời điểm deadline, access public hoặc business event.
- **Priority:** Thứ tự xử lý xét severity, urgency, dependency, cost/risk reduction và organizational policy.
- **SLA/OLA/SLO:** Cam kết/thỏa thuận/mục tiêu về response hoặc remediation với nguồn thẩm quyền cụ thể; không tự từ severity sinh ra thời hạn luật định.

### 9.1. “Critical” có thể cần incident, không chờ backlog

Một data export public chứa authentication credentials có thể phải kích hoạt immediate containment và credential rotation theo incident protocol. Ticket backlog ghi nguyên nhân gốc và cleanup.

### 9.2. Một task Medium có thể block Critical

Một missing API gateway audit permission (Medium) khiến không thể xác minh đã chặn export Restricted (Critical). Task Medium có thể được ưu tiên theo dependency critical path, dù severity bản thân không đổi.

### 9.3. Timebox không phải phép xóa nghĩa vụ

Risk acceptance có expiry không làm yêu cầu phân loại/deletion hết tồn tại nếu nghĩa vụ pháp lý/contract không cho phép exception. Authority cần xét hard constraints.

## 10. Mô hình chấm điểm rủi ro có giải thích

Một score nội bộ minh họa hỗ trợ sắp backlog, **không thay đánh giá của owner hoặc incident triggers**:

~~~text
Inputs (bounded, controlled):
  impactTier           = 1..5
  effectiveExposure    = 1..5
  exploitationEase     = 1..5
  affectedScope        = 1..5
  evidenceUncertainty  = 1..5
  timeCriticality      = 1..5

examplePriorityScore =
    4 * impactTier
  + 3 * effectiveExposure
  + 2 * exploitationEase
  + 2 * affectedScope
  + 1 * evidenceUncertainty
  + 3 * timeCriticality
~~~

### 10.1. Score là heuristic, không phải xác suất tổn thất

Các hệ số 4,3,2 chỉ để minh họa. Không đưa con số này vào báo cáo như expected financial loss hay risk probability; cần approved policy, validation và bias review.

### 10.2. Không xếp UNKNOWN vào mức LOW

Một source chưa quét có thể chứa Restricted data. Evidence uncertainty có thể tăng review priority nhưng không thay việc phải biết true classification. Khi chưa đủ cơ sở, dùng conservative risk tier và uncertainty flag.

### 10.3. Hard override

Một số điều kiện cần priority floor hoặc incident escalation độc lập score: publicly exposed Restricted data, leaked active credential, unauthorized bulk export, hold violation, restoration of deleted data.

### 10.4. Không tối ưu chỉ theo “sửa nhanh”

Nếu ưu tiên theo số ticket đóng trong tuần, đội có thể xử lý 200 issues Low mà bỏ 1 Critical. Báo risk-weighted exposure reduction song song throughput.

## 11. Due date, aging và SLA clock

Một ticket có ít nhất **detectedAt/firstSeenAt, triagedAt, assignedAt, startedAt, readyAt, verifiedAt, effectiveDueAt**. Để diễn giải backlog aging, không thay firstSeenAt mỗi lần split hoặc reassign.

### 11.1. Age của issue đang mở

\[
A_i(t)=\max(0,\;t-\mathrm{firstSeenAt}_i)
\]

Có thể dùng firstConfirmedAt làm metric riêng, nhưng không âm thầm thay clock giữa các báo cáo. Chỉ số Age thể hiện thời gian issue tồn tại trong scope, không tự là thời gian công việc đang được thực hiện.

### 11.2. Response time vs remediation time

Time-to-triage = triagedAt - firstSeenAt; Time-to-owner = ownerAcceptedAt - firstSeenAt; Time-to-verify = verifiedAt - firstSeenAt. Với incident, containment time có clock riêng. Không so 4 metric như cùng một SLA.

### 11.3. Clock khi BLOCKED/HOLD

Blocked do vendor chưa phản hồi vẫn là thời gian rủi ro tồn tại; có thể tính “active engineering time” riêng, nhưng **đừng xóa blocked age khỏi total exposure**. Legal hold ảnh hưởng việc disposition được phép, không làm classification/exposure tự an toàn.

### 11.4. Due date policy và lịch sử sửa

effectiveDueAt cần source policy, start condition, priority at decision, approved extension và full audit. Không sửa firstSeenAt để làm ticket hết overdue; extensions phải có authority và residual risk.

### 11.5. Business calendar, timezone và leap conditions

Một SLA 3 business days khác 72 giờ. Implement calendar/time-zone/holiday version theo approved process; timestamp lưu UTC/offset và hiển thị local phù hợp. Không tự suy ngày từ string.

## 12. Ownership và RACI cho remediation

| Vai trò | Quyền/quyết định | Không tự được làm |
|---|---|---|
| Data owner | Purpose, classification, declassification approval | Chạy production deletion không có operator |
| Data steward | Inventory, label lineage, policy consistency | Hạ nhãn Restricted không đúng authority |
| Application owner | Sửa API/DTO/event/storage logic | Tự cho phép external raw sharing |
| IAM/platform owner | ACL/effective access, service identities | Quyết record retention thay records owner |
| SRE/operations | Deploy, monitor, validate availability | Đóng privacy finding thiếu data evidence |
| Security reviewer | Incident triage, threat/control validation | Dùng incident làm lý do giữ raw vô hạn |
| Privacy/records/legal khi áp dụng | Obligations, retention/hold, rights requests | Cấp quyền runtime mặc định cho mọi staff |
| Vendor/partner sponsor | Contract, external copy follow-up | Tuyên bố nhà cung cấp xóa hết khi chưa chứng minh |
| QA/verifier | Check acceptance in scoped environment | Tự đổi policy để test qua |
| Program/backlog manager | Priorities, dependencies, aging, escalation | Đổi severity chỉ để đạt KPI |
| Auditor | Read-only scoped evidence | Sửa ticket history hoặc raw source |

### 12.1. Accountable owner không giống assignee thực thi

Data owner có thể quyết nhãn; developer thực thi PR; IAM owner sửa grants; verifier kiểm output; program manager theo dõi. Ticket phải phân biệt accountability và execution.

### 12.2. Ownership gap cũng là finding

Một bucket không owner không nên chuyển thành CLOSED_BY_DEFAULT. Tạo UNOWNED_ASSET/OWNER_ESCALATION với accountable group/timeline và conservative access controls.

### 12.3. Third-party dependency vẫn cần sponsor nội bộ

Không để ticket “chờ vendor” mà không có owner, expected next contact, response evidence và deadline review. Internal sponsor chịu trách nhiệm theo dõi, dù không trực tiếp điều khiển provider.

## 13. Nguồn finding và pipeline ingest vào backlog

Một remediation backlog không nên chỉ nhận tickets do người dùng gõ. Nó cần tiếp nhận các luồng có **provenance và completeness metadata** từ hệ thống quản trị dữ liệu và vận hành.

| Producer | Finding điển hình | Điều cần kiểm |
|---|---|---|
| Data catalog/inventory | Missing label, unknown owner | Scope, last scan, stale status |
| DLP/content classifier | Sensitive content in wrong location | Confidence, false positives, match handling |
| IAM/access review | Overprivileged service account, public link | Effective permissions, role trust |
| API/contract CI | Response field không allowlist | Serializer/runtime behavior |
| Database schema diff | New JSON field/column | Source label and consumers |
| Object storage scan | Public sensitive export, versioned copy | Source/version, real ACL |
| SaaS inventory | Unapproved app/guest/link | Provider API limitations |
| Logging/APM detector | Raw body, token, customer ID | Detector provenance, downstream copies |
| Messaging broker | Unreviewed consumer, DLQ retention | Historical schema versions |
| Retention/deletion service | Disposal failed/pending | Hold, copy evidence, restore |
| Backup/DR exercise | Stale ACL/tombstone on restore | Isolated validation |
| Analytics/RAG/ML | Index without source label/purpose | Linkage, rights, derived outputs |
| CI/test scanner | Production-like fixture, secret in git | Incident/credential handling |
| Human report | Incorrect label or sharing | Safe evidence, independent validation |

### 13.1. Một producer không tạo data truth tuyệt đối

Scanner thấy tên field "phone" có thể đoán PII, nhưng không chắc content; API detector có thể thiếu error paths; SaaS inventory có thể không liệt kê local exports. Ghi observedAt, scanning mode, confidence và source limitations.

### 13.2. Idempotent ingest

Một job chạy lại 10 lần không nên tạo 10 tickets cho cùng vấn đề. Chuẩn hóa fingerprint theo finding type, source/version, affected rule và tenant scope; nhưng đừng gộp hai sự cố khác thời điểm chỉ vì same path.

### 13.3. Không drop lỗi ingest như không có finding

Khi connector 403, queue đầy, throttling hay pagination incomplete, tạo monitoring-coverage gap với owner. Không tuyên bố backlog "giảm" vì finding producer chết.

### 13.4. Source event không có raw match

DLP matcher có thể tìm số thẻ/secret nhưng backlog ingest chỉ cần category, sourceRef, policyRef, occurrence count và controlled evidenceRef. Tránh lưu matched string vào Jira/Slack.

## 14. Chuẩn hóa, deduplication, clustering và recurrence

### 14.1. Fingerprint phải phản ánh vấn đề thực

Một normalized fingerprint gợi ý:

~~~text
fingerprint = H(
    findingCategory,
    canonicalResourceRef,
    tenantScopeRef,
    affectedFieldOrPolicyRef,
    ruleVersion
)
~~~

H() chỉ là phép băm/synthetic ID internal, **không biến đầu vào thành anonymous**; các refs vẫn linkable và phải được quản trị. Không dùng raw PII làm thành phần fingerprint.

### 14.2. Khi nào merge?

Merge các alerts trùng cùng root cause và scope nếu một fix/readback có thể bao phủ; vẫn lưu occurrence window, affected count và all detected versions. Đừng merge "phone lộ ở API" với "phone lộ trong backup" thành một closure nếu backends cần action riêng.

### 14.3. Khi nào split?

Split nếu mỗi recipient/copy có owner, permission, hold hoặc validation riêng. Parent có thể nói “loại raw body capture”, children gồm gateway config, APM vendor purge, CI artifacts và old SIEM exports.

### 14.4. False positive không bằng duplicate

False positive có approved evidence chứng minh detector sai hoặc data condition không có; duplicate là cùng underlying finding đã được ticket khác quản lý. Cả hai phải có closure reason và linked canonicalRef.

### 14.5. Recurrence sau khi Verified

Một issue tái xuất sau lần xác minh phải tạo recurrence link/episodeRef và giữ lịch sử prior incident; không được reset old firstSeen hoặc biến hiệu quả remediation lịch sử thành “có lỗi lặp không rõ nguồn”.

## 15. Parent–child backlog và công việc theo bản sao dữ liệu

Một primary misconfiguration có thể để lại nhiều bản sao, vì vậy một parent "fix source" chưa đủ để mô tả kết quả.

~~~mermaid
flowchart TD
    P["Parent: raw contact in delivery status output"] --> S["Fix source DTO projection"]
    P --> G["Review API gateway historical logs"]
    P --> C["Invalidate scoped client/cache copies"]
    P --> E["Audit event/DLQ historical payload"]
    P --> W["Reconcile warehouse materializations"]
    P --> V["Partner/SaaS recipient follow-up"]
    P --> B["Backup and restore constraints"]
    S --> T["Regression tests for future outputs"]
    G --> X["Actual evidence per copy"]
    C --> X
    E --> X
    W --> X
    V --> X
    B --> X
    T --> Z["Review parent closure readiness"]
    X --> Z
~~~

### 15.1. Closure predicate của parent

Tùy scope được phê duyệt, một parent chỉ được Verified Closed khi tất cả mandatory children có kết quả hợp lệ như VERIFIED_DISPOSED, VERIFIED_RESTRICTED hoặc HELD_APPROVED theo contract; child PENDING/UNKNOWN không được âm thầm chuyển thành success.

### 15.2. Không tự phá backup để đóng parent

Một backup immutable phải giữ theo legal/contract retention có thể không thể xóa tức thời. Parent có thể chuyển sang trạng thái có scoped hold/exception được duyệt; không báo universal erase, phải kiểm restore gate và lịch disposition.

### 15.3. Dangling dependencies

Một child “vendor copy disposition” cần internal sponsor. Nếu vendor không hỗ trợ delete, báo policy limitations và approved risk/contract escalation, không đánh No Action Needed không có người duyệt.

### 15.4. Scope creep và new copies

Trong khi fix, một support engineer có thể export toàn bộ logs sang CSV để điều tra, làm sinh bản sao mới. Copy ledger và change control phải theo dõi secondary artifacts.

## 16. Dependency graph và critical path

Một remediation có thể phải đi theo thứ tự: **chặn egress đang lộ → định danh ảnh hưởng → sửa nguồn → kiểm thử regression → xử lý copies → xác minh**. Không nhất thiết việc nào có severity thấp nhất được làm sau cùng.

### 16.1. Phân loại dependency

- **Technical:** SDK/client version, schema migration, deployment window, cache key change.
- **Authorization:** data owner approval, IAM permission, security review.
- **External:** provider ticket, contract, deletion API, region/location.
- **Lifecycle:** legal hold, retention expiry, backup rotation.
- **Evidence:** missing connector, source readback, scanner calibration.
- **Business:** partner migration, supported client upgrade, DR availability.

### 16.2. Blocker không làm dừng clock rủi ro

Một ticket bị BLOCKED vì vendor outage vẫn có thể có data đang public; theo dõi blocked_duration và total_open_exposure_age riêng. Có thể đánh giá temporary containment và escalations.

### 16.3. Thực thi song song an toàn

Source fix và historical log review có thể chạy song song, nhưng deletion action cần record membership/hold checks. Không để batch purge tiến hành trước khi approval và scope được xác minh.

### 16.4. Graph có vòng phụ thuộc

Nếu “data owner chờ classification từ scanner” trong khi “scanner cần quyền do owner cấp”, backlog manager phải nhận diện circular dependencies và chuyển escalation. Không để ticket đứng "Waiting" vô hạn.

### 16.5. Critical-path visibility

Dashboard hiển thị task chặn Critical/High parent và earliest safe action. Một Medium connector fix có thể là prerequisite cho High deletion verification.

## 17. Triage: từ phát hiện thô tới công việc có thể làm

Một buổi triage chuẩn có thể kiểm:

1. Finding từ nguồn nào, raw evidence có thật hay chỉ inference?
2. Đối tượng hiện còn tồn tại, thuộc scope hiện hành hay stale?
3. Dữ liệu được phân loại thế nào, dự kiến rủi ro nào nếu Unknown?
4. Có active exposure, public link, unauthorized access, secrets hay deletion violation không?
5. Có phải incident, cần containment ngay không?
6. Root cause và affected data flows/copies có sơ bộ chưa?
7. Có duplicate hoặc parent remediation đang mở không?
8. Ai là accountable owner và executor, verifier độc lập khi cần?
9. Required end state và test để đóng là gì?
10. SLA/priority theo policy nào và có deadline khác phải giữ không?
11. Dependencies nào chưa được giải quyết?
12. Cần reviewer records/privacy/security/vendor nào?
13. Nguy cơ từ bản thân evidence/ticket/log collector là gì?
14. Có short-term mitigation nào không làm mất Integrity/Availability?
15. Nếu không đủ dữ liệu, trạng thái Unknown nào được tạo và ai xử lý?

### 17.1. Missing owner không là lý do không triage

Dùng default accountable group theo source inventory, escalations và ownership discovery. Một public storage asset không owner vẫn phải được contain theo incident policy nếu có quyền.

### 17.2. Chất lượng detector ảnh hưởng triage, không xóa rủi ro

Một finding từ regex có thể false positive. Với high-impact exposure, vẫn ưu tiên kiểm soát access trước nếu có lý do phù hợp, rồi xác minh nội dung bằng workflow có thẩm quyền.

### 17.3. Không ghi raw sample khi đánh giá

Nếu human reviewer cần kiểm nội dung, xem trong source/evidence vault theo quyền, không copy vào backlog. Ghi resultRef và validation type.

## 18. Kiểu khắc phục và tiêu chí Verified

| Loại hành động | Ví dụ | Cần xác minh |
|---|---|---|
| **Contain** | Tắt public read trên bucket | Effective denial/readback |
| **Correct classification** | Restricted thay nhãn Public sai | Source label + downstream propagation |
| **Minimize collection** | Bỏ mandatory raw DOB khỏi form | No payload field + server drop |
| **Minimize processing** | Filter sớm, không SELECT * | Query/trace/row scope |
| **Output projection** | DTO bỏ raw contact | Actual API response negative tests |
| **Enforce authorization** | ABAC tenant/field checks | Cross-tenant/raw export denied |
| **Mask/redact** | Backend masked representation | Raw không tới unapproved client |
| **DLP/block sharing** | Export policy ngăn file Restricted | Policy decision + egress tests |
| **Stop raw logging** | Disable body/header/SQL bind capture | App/gateway/APM sinks tests |
| **Expire/delete** | Dispose expired log/cache | Per-copy readback and holds |
| **Restrict retained copy** | Backup access isolation | IAM/effective access + restore gate |
| **Reclassify derived data** | RAG index source label | ACL, labels and retrieval tests |
| **Fix scanner** | Repair 403 and pagination | Full eligible scan, watermark |
| **Vendor disposition** | Partner purge request | Receiver evidence/limitations |
| **Change process** | CI regression gate | Passing automated test + owner adoption |

### 18.1. "Fixed in code" là bước, không là outcome

Source code đổi nhưng deployment fail hoặc old version còn chạy thì data plane chưa sửa. Ticket cần deploymentRef/environment/testRef, không chỉ commit hash.

### 18.2. Đánh giá retention/hold trước destructive action

Dữ liệu quá hạn chưa chắc được xóa ngay nếu legal hold có hiệu lực. Action có thể phải restrict, preserve in hold store và ghi scheduled disposition khi hold release.

### 18.3. Nêu rõ scope Verified

“API v2 không còn trả raw phone trong đã kiểm 3 operations/2 roles” là claim có kiểm chứng; “phone đã biến mất khỏi mọi nơi” là overclaim nếu chưa kiểm logs, cache và partners.

## 19. Classification backlog: missing, invalid, stale và conflicting labels

### 19.1. Missing label

Data owner xác định trusted classification và applicable purposes theo source; có thể dùng detector proposal để hỗ trợ, nhưng không auto-approve PUBLIC khi chưa scan thấy PII.

### 19.2. Incorrect lower label

Nếu source có credentials mà gắn Internal, cần approved correction Restricted và xem downstream propagation; với active sharing có thể cần incident review. Label downgrade cần authority/justification.

### 19.3. Stale label sau schema change

Một dataset từng verified nhưng thêm column unstructured không tự giữ Verified trên mọi field. Backlog có child task classify new field, validate parent inherited policy và update consumer profiles.

### 19.4. Conflict giữa hệ thống

Source Restricted nhưng copy sang warehouse Internal. Không tự nâng/giảm theo so string: có thể có approved transformation (aggregation/redaction) nhưng phải có evidence và owner; nếu raw copied, treat conflict high-risk.

### 19.5. Unit and denominator

Một field bị thiếu nhãn ở hai table versions có thể là hai eligible units. Tránh đóng một ticket generic nếu runtime v1/v2/backup chưa được rà; cập nhật coverage metrics theo scope/version.

### 19.6. Verification

Readback trusted source label/version, source-to-sink mapping, owner approval và, khi applicable, policy enforcement (ACL/masking/DLP). “Catalog mới có tag” không chứng minh runtime downstream đúng.

## 20. Data minimization backlog: bỏ dữ liệu thừa trong collection và API

Một issue minimization thường có business trade-off: developer cần bảo đảm feature vẫn chạy sau khi không thu/trả raw fields.

### 20.1. Collection overreach

Form thu phone/address để hiển thị trạng thái đơn dù đã có session/userRef. Xác định necessity per purpose, bỏ field khỏi input DTO, form, validation, storage và downstream pipeline khi không cần.

### 20.2. Processing overreach

Một ETL đọc full customer table để tính tổng số đơn. Đổi sang projection/aggregation ở source với tenant/purpose scope; test không SELECT * và không tạo intermediate raw dataset.

### 20.3. API excessive response

Server trả ORM entity rồi UI che raw field. Sửa DTO và repository projection, field authorization; test actual JSON (happy/error), GraphQL nested fields, gRPC responses và cache behaviors.

### 20.4. Event payload over-sharing

Topic DeliveryStatusChanged phát full address/phone cho analytics consumer. Tạo minimal event schema và kiểm consumer migration, outbox/DLQ/backfill/replay; wire compatibility không là privacy approval.

### 20.5. Verification cần functional positive tests

Nếu bỏ data khiến delivery process lỗi, fix chưa đạt end state. Test legitimate recipient/workflow theo quyền cùng negative leak tests. Không chọn cách "deny everything" để đẩy backlog xuống 0.

## 21. Masking, ABAC và sensitive access remediation

### 21.1. UI masking không thay backend access

Nếu frontend hiển thị ******* nhưng JSON vẫn có raw value, ticket chưa được xử lý. Thay representation trước ranh giới backend→client.

### 21.2. Field/action separation

READ_MASKED, REVEAL_RAW, COPY_RAW, EXPORT, UPDATE, DELETE là actions khác nhau. Một role có READ không mặc định được EXPORT; thêm tests với users/tenants/cases.

### 21.3. ABAC theo nhãn cần trusted inputs

Không tin request "classification":"PUBLIC" hoặc tenantRef do client khai. Resolve current label/owner/purpose từ trusted policy registry và actor/session từ verified identity; test spoofing.

### 21.4. Effective access có nhiều đường

IAM group membership, resource policy, signed URL, OAuth scopes, external guest, service account impersonation, backup restore privileges và SaaS local roles đều có thể cấp quyền. Một test 403 với user A chưa chứng minh mọi đường đã đóng.

### 21.5. Readback và drift monitoring

Sau khi sửa grant, evaluate effective permissions và external recipient paths theo platform; thêm canary/periodic access review, không chỉ xem IaC diff.

## 22. DLP, sharing và external recipient backlog

Một DLP finding có thể là data **đã bị chia sẻ**, không chỉ "policy thiếu". Khắc phục phải phân biệt ngăn tương lai và xử lý copies đã phát ra.

### 22.1. Scope đầu vào

Data class, owner/purpose, recipient type, share method (email, SaaS link, API, USB, partner webhook), action decision, observed exposure, time window và existing copies.

### 22.2. Controls ở ranh giới egress

- Block/restrict/warn/justify/approve theo policy.
- Hạn recipient domain, tenant/record scope, link ACL/expiry.
- Encrypt where applicable, nhưng encryption không tự hợp thức hóa sharing sai purpose.
- Quotas/bulk export permissions theo action.
- Event topic/consumer ACL và data contract allowlist.

### 22.3. False positives, overrides và exceptions

DLP matcher có thể nhầm format dữ liệu. False-positive closure phải có verified evidence; override của data owner cần scope/expiry, không dùng allow all để dashboard xanh.

### 22.4. Partner đã tải dữ liệu

Revoke link chặn download mới có thể không xóa downloaded files. External recipient follow-up/contract/retention và actual evidence là child tasks. Không mark "leak resolved globally" vì revoke thành công.

### 22.5. AI provider và external processors

Gửi raw prompt/records cho model provider là egress. Có approved field profile, purpose, region, retention/consumer contract và evidence; loại raw khỏi new calls không chứng minh historical provider copies đã mất.

## 23. Logging, telemetry và secret leakage remediation

### 23.1. Source capture trước collector

Nếu Spring controller log toàn request DTO, gate chỉ scrub tại vendor collector chưa bảo vệ in-process/stdout/sidecar copies. Fix tại source: structured metadata-only logs, no body/header/token/SQL bind values.

### 23.2. Những producers thường bị quên

API gateway, WAF, service mesh, HTTP wire debug, ORM bind logger, exception cause, distributed trace baggage, APM SDK, Kafka consumer errors, CI test reports và support ticket attachments.

### 23.3. Credential leak là incident candidate

Nếu bearer token thật xuất hiện trong logs, cần đánh giá rotation/revocation, affected sessions/recipients, vendor export và copies. Không paste token vào remediation ticket để xác nhận match.

### 23.4. Sampling không thay minimization

Một percent sampling rất nhỏ vẫn giữ raw secrets ở một số records. Test synthetic canary qua sinks, kiểm cấu hình actual production-like và source omission; không dùng metric bytes reduction làm proof.

### 23.5. Historical log copies

Source fix ngăn tương lai, nhưng backend index, cold storage, alert email, dashboard export và backup có lifecycle riêng. Ghi disposition/restriction outcomes theo copy và scope.

### 23.6. Closure criteria

Đối với việc sửa logging: source code/config deployed + safe log schema + canary no raw output trong tested paths + historical copy decision/evidence + no required security audit loss. Không đóng chỉ từ unit test của một logger.

## 24. Retention, deletion, correction và restore backlog

### 24.1. Retention expired vs delete approved

Một record past retention trigger có thể cần disposition, nhưng legal hold, contractual requirement, investigation scope và recovery policy có thể thay action. Không tự xóa trước khi xét source schedule/hold.

### 24.2. Các trạng thái per-copy

- **PENDING:** đang chờ action/confirmation.
- **RESTRICTED:** đã chặn serving theo approved control, chưa chắc physical deletion.
- **VERIFIED_DISPOSED:** có actual readback/evidence disposal trong scope.
- **HELD:** giữ theo scoped legal hold.
- **FAILED:** action hoặc verification thất bại.
- **UNKNOWN:** không đủ bằng chứng/không nhìn thấy recipient.
- **NOT_APPLICABLE_APPROVED:** đã xét và có authority chứng minh copy không nằm trong phạm vi.

### 24.3. Source DELETE khác universal erasure

Một row bị xóa khỏi DB chính nhưng Redis, Kafka outbox/DLQ, warehouse, search/vector index, export object, partner và backups có thể còn. Parent ticket chỉ mô tả affected graph; mỗi child copy cần outcome.

### 24.4. Correction propagation

Sửa địa chỉ sai ở source chưa đủ nếu decision systems, BI, RAG và partner caches vẫn dựa vào dữ liệu lỗi thời. Track propagate and verify hoặc explicit limitation.

### 24.5. Backup restore gate

Một backup được giữ hợp lệ vẫn có thể chứa deleted record. Khi restore, phải áp current deletion/correction tombstones, label/ACL/purpose policies và verify trước serving. Không tự phá DR copies để “đạt KPI xóa”.

### 24.6. External provider reported vs verified

HTTP 202 Accepted hoặc email "đã ghi nhận" là PENDING/RECIPIENT_REPORTED, không là VERIFIED_DISPOSED. Nếu provider không thể xác minh, ghi Unknown và owner/next action; không báo hết nghĩa vụ giả.

## 25. Backlog cho môi trường development, test và CI/CD

Nonproduction không mặc định là vùng dữ liệu Public. Một production snapshot được copy sang staging hoặc laptop có thể giữ raw contact, support notes, payment references và secrets.

### 25.1. Những findings điển hình

- Developer dùng production database dump để debug một lỗi serialization.
- Synthetic fixture vô tình dùng email/phone thật khiến test gửi thông báo ra người thật.
- CI runner in environment variables hoặc JWT trong build logs.
- Screenshot của browser test chứa customer account details.
- Preview app dùng production service credentials hoặc public bucket.
- Git history giữ secret dù file đã được xóa khỏi HEAD.
- Remote developer workspace và backup/sync giữ raw CSV.
- Test data được hash phone nhưng vẫn linkable qua timestamp/ZIP/orderRef.

### 25.2. Root cause vs copy cleanup

Thay fixture synthetic hoặc dùng secret manager giúp ngăn tái diễn, nhưng git clones, CI artifacts, exported datasets và screenshot attachments cũ phải được đánh giá riêng. Đừng đóng finding chỉ khi .gitignore đã thêm đúng tên file.

### 25.3. Quyền truy cập nonprod

Nếu cần representative dataset cho performance/ML test, có owner/purpose approval, field/record minimization, re-identification review, region, ACL, retention và deletion/hold plan. Sampling 1% production không tự de-identify.

### 25.4. Tiêu chí xác minh

CI secret scan không có findings trong scope, test chạy trên synthetic data, preview environment không còn production bindings, old artifacts có disposition evidence và không làm mất vận hành legitimate tests.

## 26. Analytics, AI/RAG và model-derived copies

### 26.1. Training-purpose drift

Một warehouse chứa supportNote cho CS operations nhưng sau đó được AI training job dùng trực tiếp. Missing purpose approval và overcollection là findings riêng, dù dataset đã gắn Confidential.

### 26.2. RAG label/ACL propagation

Một document Restricted được chunk, embed và index với nhãn Internal. Remediation cần source lineage, current document/tenant ACL, vector index policy, retrieval authorization và reindex/disposition của stale chunks; không đủ chỉ sửa label document gốc.

### 26.3. Tool/function access

AI agent được dùng tool SQL_QUERY_ALL_TABLES dù chỉ cần OrderStatus. Fix bằng scoped service API, row/field/purpose authorization, bounded tool schema và activity audit; prompt instruction không là quyền runtime.

### 26.4. Prompt và inference logs

Provider/APM có thể lưu raw prompt/context/tool output; việc tắt log ở app không tự hủy copies tại vendor. Cần review recipients/subprocessors, logging defaults, retention, contract và follow-up evidence.

### 26.5. Model deletion limitations

Xóa một training file không chứng minh một model đã unlearned dữ liệu từ training. Backlog có thể cần model impact assessment, retrain/retire/restrict decision và evidence từ model owner; không mark "all influence erased" thiếu kiểm chứng.

### 26.6. Derived sensitivity

Một aggregate nhỏ hoặc risk score có thể suy ra thuộc tính cá nhân. Đừng tự chuyển label sang Public chỉ vì dữ liệu đã transformed, tokenized hoặc hashed.

## 27. SaaS, cloud và external vendor backlog

### 27.1. Technical control nằm ngoài đội phát triển

Một SaaS app có local roles/direct shares/OAuth grants không phản ánh đầy đủ qua corporate IdP. Một cloud account có resource policies, role trust, signed URLs, service accounts và backup restore permissions. Remediation cần effective state theo provider, không chỉ Jira checkbox.

### 27.2. Internal sponsor là owner dù vendor chậm

Ticket có vendorCaseRef, contactedAt, nextExpectedResponseAt, contract obligations, provider-reported status, authority và unresolved evidence. "Blocked by vendor" không được biến mất khỏi aged backlog.

### 27.3. Recipient contract changes

Một vendor thay region/subprocessor hoặc OAuth scope là thay đổi recipient/data flow. Mở review finding khi policy yêu cầu, và kiểm dữ liệu nào thực sự gửi, không chỉ service name.

### 27.4. SaaS deletion proof

Provider trả 202 Accepted hoặc nói scheduled deletion; status là Pending. Khi backend xác nhận actual deletion theo scope, có thể Verified trong khả năng chứng minh, nhưng historical external exports/unmanaged copies vẫn là limitation.

### 27.5. Cloud retention và backup

Đừng tự disable object versioning hoặc xóa shared encryption key để chốt ticket, có thể gây mất Availability hoặc vi phạm hold. Dùng owner-reviewed disposition/recovery plan.

## 28. Metric contract cho remediation backlog

Nếu không định nghĩa **population và sự kiện**, số lượng backlog sẽ bị hiểu sai.

| Metric | Mẫu số/tập | Ý nghĩa | Cảnh báo |
|---|---|---|---|
| Active backlog count | Canonical active findings | Số vấn đề còn mở | Dedupe/split ảnh hưởng |
| Active high-risk count | Active Critical/High | Tập ưu tiên | Severity version |
| Unknown owner count | Active without accepted owner | Ownership gap | Không tự xóa |
| Overdue count | Active past effectiveDueAt | Timeliness | Due date history |
| Aged backlog | Active với age > policy band | Exposure duration | Clock definition |
| Inflow | New distinct confirmed findings/window | Arrival rate | Detector coverage changes |
| Verified outflow | Tickets genuinely verified closed/window | Successful closure | Không cộng accepted risk |
| Reopen rate | Verified/closed issues re-open | Fix durability | Episode identity |
| False-positive rate | Findings validated false / reviewed | Detector quality | Review bias |
| Exception exposure | Accepted-risk tickets active | Residual risk | Không là fixed |
| Blocked count/age | Active blocked items | Dependencies | Risk vẫn tồn tại |
| Time-to-triage | First seen → triaged | Detection workflow | Event time accuracy |
| Time-to-contain | Exposure found → contained | Incident responsiveness | Not durable fix |
| Time-to-verify | First seen → verified | End-to-end lead time | Censored open tickets |
| WIP/throughput | In-progress / verified per window | Capacity/process | Không thay risk reduction |
| Verified copy fraction | Per-copy Verified/eligible | Disposition progress | Holds/Unknown separate |
| Recurrent root cause | Same issue reappears | Fix quality | Preserve history |
| Risk exposure time | Impact-weighted open duration | Priority focus | Heuristic policy |
| Coverage gap rate | Sources unreadable/partial | Detection confidence | 0 issues ≠ clean |

### 28.1. Event time vs report time

Một finding thực sự xuất hiện thứ Hai nhưng scanner phát hiện thứ Năm. firstObservedAt, detectorReportedAt và confirmedAt có nghĩa khác. Không tự sửa event time để SLO đẹp; lưu source capability/lag.

### 28.2. Candidate vs confirmed backlog

Có thể tách DETECTED_UNTRIAGED, CONFIRMED_ACTIVE và RISK_ACCEPTED_ACTIVE. Nếu gộp, trend bị biến động theo detector noise. Công bố rõ những nhóm đưa vào denominator.

### 28.3. Closed ticket không đồng nghĩa verified remediation

FALSE_POSITIVE, DUPLICATE, RISK_ACCEPTED, CANCELLED, SUPERSEDED và VERIFIED_CLOSED là outcomes khác nhau. Không gọi tổng số Closed là "issues fixed".

### 28.4. Zero population không tự đạt 100%

Nếu không có eligible copy nào, verified copy percentage là N/A. Nếu scanner/ingest chết, backlog active=0 là **unknown telemetry state**, không là zero risk.

## 29. Backlog flow: inflow, outflow và tính nhất quán

Với một định nghĩa thống nhất về canonical active tickets:

\[
B_{t}=B_{t-1}+N_t+R_t+S^\mathrm{in}_t-
V_t-F_t-D_t-S^\mathrm{out}_t
\]

Trong đó:

- \(B_t\): active backlog cuối window.
- \(N_t\): newly confirmed active findings.
- \(R_t\): reopened findings trở lại active.
- \(S^\mathrm{in/out}_t\): điều chỉnh có audit do migration, scope transfer hoặc split/merge theo **cùng ticket-equivalent unit**.
- \(V_t\): verified remediated exits.
- \(F_t\): verified false-positive exits.
- \(D_t\): duplicate-linked/cancelled exits **có lý do**.

### 29.1. Không đưa risk accepted thành verified

Nếu tổ chức định nghĩa exception/risk accepted không còn là "active engineering queue", có thể tách \(E_t\) sang **residual risk portfolio** chứ không đưa vào \(V_t\). Báo \(E_t\) riêng với expiry/owner, tránh risk biến mất khỏi dashboard.

### 29.2. Split/merge làm mất tính cộng được

Một parent split thành 5 children khiến ticket count tăng 4 dù underlying exposure không đổi. Dùng canonical issueRef/episode, work-unit count và exposure-weighted metrics riêng; document adjustments.

### 29.3. Reopen không phải new discovery

Nếu remediation fail sau closure, reopen với original lineage, time and evidence. Chỉ dùng new finding episode nếu rủi ro thực sự mới phát sinh và parent relation vẫn rõ.

### 29.4. Arrival rate tăng có thể là tin tốt

Bổ sung connector mới có thể phát hiện 200 hidden issues; inflow tăng nhưng detection coverage cải thiện. Trend nên đi kèm scope/connector changes và classification accuracy.

### 29.5. Little's Law cần điều kiện

Quan hệ \(L\approx\lambda W\) có thể giúp suy luận flow khi hệ ổn định, arrival/output và time windows thống nhất. Backlog có priority queues, incidents, bursty scans và policy scopes đổi nên không dùng như định luật SLA cố định.

## 30. Aging, burn-down/burn-up và risk-weighted backlog

### 30.1. Age bands

Ví dụ các nhóm "new", "aging", "overdue" chỉ xác định theo approved risk-tier due policy. Một ticket Low 30 ngày có thể không overdue, trong khi Critical vài giờ đã quá ngưỡng. Dashboard hiện both exact age and policy-specific overdue status.

### 30.2. Burn-down

Burn-down thể hiện active backlog trong một scope cố định theo thời gian. Nếu scope mở rộng (thêm SaaS/Cloud), số active tăng có thể vì discovery tốt hơn; cần scope delta chứ không chấm team kém chỉ dựa count.

### 30.3. Burn-up minh bạch hơn trong population thay đổi

Plot cumulative discovered confirmed findings và cumulative verified remediations; khoảng cách giữa hai series gần với active backlog sau khi xét exceptions/transfers. Ghi source coverage change và split/merge adjustments.

### 30.4. Risk-weighted open exposure

Một chỉ số ưu tiên minh họa:

\[
R_{\mathrm{open}}(t)=
\sum_{i \in \mathrm{Active}(t)}w_i
\]

Trong đó \(w_i\) là trọng số có approval dựa vào impact/exposure tier, **không phải số tiền thiệt hại dự báo**. Theo dõi weight policyVersion và avoid double count parent+children cùng rủi ro.

### 30.5. Area under open-risk curve

Để nhìn exposure kéo dài, có thể tích phân \(R_{\mathrm{open}}(t)\) theo thời gian:

\[
X_{[t_0,t_1]}=\int_{t_0}^{t_1}R_{\mathrm{open}}(t)\,dt
\]

Đơn vị là weight × thời gian, chỉ là heuristic để so các window/phương án trong cùng policy; không coi risk score calibrated probability hay legal damage.

### 30.6. Risk reduction không phải ticket closure

Một incident đã chặn public access có thể giảm exposure tức thời trước khi durable fix và copy cleanup xong. Theo dõi contained risk vs unresolved residual risk, đừng đóng khi có mitigation tạm.

## 31. Cảnh báo và escalations cho backlog

| Alert type | Trigger theo policy | Hành động |
|---|---|---|
| Critical incident candidate | Active Restricted exposure/credential | Incident response ngay |
| No accountable owner | Critical/High finding chưa nhận | Route/escalate owner |
| Time-to-triage breached | Triage clock overdue | On-call/data steward |
| Remediation overdue | Effective dueAt qua, chưa verified | Owner escalation |
| Aged blocked | Vendor/permission dependency quá hạn | Sponsor escalation |
| Expiring risk exception | Exception sắp hết hiệu lực | Reassess/renew or remediate |
| High-risk reopen | Verified fix regression | Re-triage root cause |
| Repeated false positives | Detector tạo nhiều noise | Detection QA |
| Finding ingestion unhealthy | Scanner/queue mất visibility | Monitoring coverage incident |
| Stale verification evidence | Label/control changed after closure | Reopen/re-evaluate |
| Deletion copy pending | Recipient/data copy chưa xác nhận | Lifecycle owner follow-up |
| Backup restore resurrection | Deleted record served again | Block restore and incident |
| Unexpected public link | Sensitive object shared | Immediate access review |
| SLA clock manipulated | Due date/firstSeen edited không authority | Governance audit |

### 31.1. Severity floor và incident override

Không đợi backlog percent đỏ hoặc average aging tăng khi vừa phát hiện public high-risk object. Dùng direct event trigger cho critical conditions và parent ticket cho durable work.

### 31.2. Alert không gửi raw PII

Alert nên có ticketRef, category, severity, owner group, policyRef, age và controlled evidenceRef; không paste phone/secret, full object path chứa user data hoặc unmasked screenshot.

### 31.3. Noise suppression phải có expiry

Dedupe/snooze có owner, reason, scope, expiry và vẫn nằm trong báo cáo exposure. Suppress forever có thể ẩn leak recurring.

### 31.4. Scanner health là tín hiệu bắt buộc

Một dashboard backlog xanh khi feed từ DLP bị lỗi là rủi ro. Alert on silence, last scan timestamp, partial pagination, exporter drops và missing source coverage.

## 32. Dashboard: nhìn cả số lượng, rủi ro và chất lượng dữ liệu

### 32.1. Leadership view

- Active backlog theo risk tier, business area và trend.
- Critical/high overdue và incident candidates.
- Inflow vs verified outflow, annotate scope discovery changes.
- Risk accepted/expiring exceptions tách riêng.
- Containment progress và residual risk.
- Source connector coverage và Unknown data flows.

### 32.2. Owner work queue

- TicketRef, category, severity, dueAt, age, owner, dependencies.
- Next action với expected outcome/test và changeRef.
- Blocked age, vendor expected reply, exception review.
- Evidence status: planned/deployed/ready/verified.
- Parent/child graph và affected copies.
- Reopen/recurrence history.

### 32.3. Security/privacy and records view

- Public sensitive exposure, unapproved recipients.
- Missing/stale labels và risky declassifications.
- Unauthorized raw field/export, DLP blockers.
- Data subject requests, retention overdue, legal holds.
- Verified vs Pending/Held/Unknown copy disposition.
- Event/AI/log/test data exposure lifecycle.

### 32.4. Quality and confidence view

- False-positive/duplicate/confirmation rates.
- Coverage by sourceType and detector capability.
- Unreachable/partial connector count and scan watermark.
- Quality of verification evidence/readback.
- Duplicate/split-adjusted flow rates.
- Retention of evidence/ticket attachments.

### 32.5. Drill-down phải có quyền riêng

Summary count có thể xem rộng hơn controlled evidence/raw asset detail. RBAC/ABAC, tenant scope, audit query/export và current authorization; không biến một URL với signed token thành bypass.

### 32.6. Graph không tự giải thích nguyên nhân

Backlog giảm vì scanner outage khác backlog giảm do verified remediation. Mỗi biểu đồ cần annotate changes in source coverage, sampling, taxonomy/policy version và ticket workflow.

## 33. PostgreSQL: mô hình ticket và event history

DDL sau minh họa **PostgreSQL**, không phải schema production được kiểm chứng. Thực tế cần indexes, typed enums, tenant-aware foreign keys, RLS, transactions, authorization, audit-integrity, retention và versioned policies.

~~~sql
CREATE TABLE governed_remediation_tickets (
    ticket_ref               TEXT PRIMARY KEY,
    canonical_finding_ref    TEXT NOT NULL,
    tenant_scope_ref         TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    unit_ref                 TEXT NOT NULL,
    finding_category         TEXT NOT NULL,
    risk_tier                TEXT NOT NULL,
    priority_band            TEXT NOT NULL,
    workflow_state           TEXT NOT NULL,
    owner_role_ref           TEXT,
    executor_role_ref        TEXT,
    verification_role_ref    TEXT,
    policy_version_ref       TEXT NOT NULL,
    evidence_ref             TEXT,
    required_outcome_ref     TEXT NOT NULL,
    parent_ticket_ref        TEXT,
    first_seen_at            TIMESTAMPTZ NOT NULL,
    confirmed_at             TIMESTAMPTZ,
    effective_due_at         TIMESTAMPTZ,
    ready_for_verify_at      TIMESTAMPTZ,
    verified_closed_at       TIMESTAMPTZ,
    exception_ref            TEXT,
    updated_at               TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (parent_ticket_ref)
      REFERENCES governed_remediation_tickets(ticket_ref)
);

CREATE TABLE governed_remediation_state_events (
    event_ref              TEXT PRIMARY KEY,
    ticket_ref             TEXT NOT NULL,
    tenant_scope_ref       TEXT NOT NULL,
    previous_state         TEXT,
    new_state              TEXT NOT NULL,
    actor_ref              TEXT NOT NULL,
    reason_code            TEXT NOT NULL,
    change_or_evidence_ref TEXT,
    policy_version_ref     TEXT NOT NULL,
    occurred_at            TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (ticket_ref)
      REFERENCES governed_remediation_tickets(ticket_ref)
);

CREATE TABLE governed_remediation_copy_outcomes (
    ticket_ref           TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    copy_ref             TEXT NOT NULL,
    copy_category        TEXT NOT NULL,
    action_state         TEXT NOT NULL,
    hold_ref             TEXT,
    retention_rule_ref   TEXT NOT NULL,
    actual_evidence_ref  TEXT,
    verified_at          TIMESTAMPTZ,
    PRIMARY KEY (ticket_ref, copy_ref)
);

CREATE TABLE governed_remediation_dependencies (
    ticket_ref             TEXT NOT NULL,
    dependency_ticket_ref  TEXT NOT NULL,
    dependency_kind        TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (ticket_ref, dependency_ticket_ref),
    CHECK (ticket_ref <> dependency_ticket_ref)
);
~~~

### 33.1. Composite tenant integrity

Một foreign key chỉ theo ticket_ref không tự chặn child row tenant B tham chiếu ticket tenant A nếu code sai. Production cần tenant-aware composite FKs, actor authorization và row-level security. DDL minh họa chưa bảo đảm các điều đó.

### 33.2. State history không được overwrite

Event history append-only theo logic, database grants và retention phải ngăn sửa trái quyền. current_state phục vụ query; history phục vụ audit với quyền và lifecycle riêng.

### 33.3. Dependency graph cần phát hiện chu trình

CHECK ticket_ref <> dependency_ticket_ref chỉ chặn self-reference. Production cần cycle validation, depth limits, transaction integrity và owner escalation.

### 33.4. Không lưu raw evidence vào ticket

Chỉ lưu evidenceRef và metadata; raw PII/credential nếu thật cần giữ phải ở approved evidence vault theo scope. Ngay source/unitRefs có thể linkable.

### 33.5. Lifecycle cho backlog

Ticket events, attachments, exports, alert messages và audit cũng có classification, purpose và retention; không giữ dữ liệu nhạy cảm vô thời hạn chỉ vì phục vụ compliance.

## 34. SQL: active, overdue, owner và age metrics

Truy vấn minh họa trên schema ở mục 33 dùng :authorized_tenant_scope_ref lấy từ verified identity; không tin tenant do client khai. Hệ thống thực cần parameter binding và áp row/tenant access tại backend.

~~~sql
WITH active AS (
    SELECT
        ticket_ref,
        tenant_scope_ref,
        finding_category,
        risk_tier,
        workflow_state,
        owner_role_ref,
        first_seen_at,
        effective_due_at,
        EXTRACT(EPOCH FROM (
            :snapshot_at::timestamptz - first_seen_at
        )) / 3600.0 AS age_hours
    FROM governed_remediation_tickets
    WHERE tenant_scope_ref = :authorized_tenant_scope_ref
      AND workflow_state IN (
        'DETECTED',
        'TRIAGE',
        'OWNED_AND_SCOPED',
        'PLANNED',
        'IN_REMEDIATION',
        'READY_FOR_VERIFICATION',
        'REOPENED',
        'BLOCKED_OR_DEPENDENT',
        'EXCEPTION_REVIEW'
      )
)
SELECT
    risk_tier,
    COUNT(*) AS active_count,
    COUNT(*) FILTER (
      WHERE owner_role_ref IS NULL
    ) AS unowned_count,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NULL
    ) AS missing_due_count,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NOT NULL
        AND effective_due_at < :snapshot_at::timestamptz
    ) AS overdue_count,
    COUNT(*) FILTER (
      WHERE age_hours >= :aging_threshold_hours
    ) AS aged_count,
    MAX(age_hours) AS oldest_age_hours
FROM active
GROUP BY risk_tier
ORDER BY risk_tier;
~~~

### 34.1. Risk accepted được báo riêng

Query không đếm RISK_ACCEPTED_WITH_EXPIRY trong engineering active queue; residual-risk register phải có report/expiry alerts riêng. Không đưa accepted risk vào verified fixes.

### 34.2. DueAt NULL không tự "on time"

Một High ticket chưa có due date có thể là governance gap. Truy vấn có missing_due_count, dùng review/exception process để bổ sung.

### 34.3. Reopen giữ original firstSeenAt

Một issue reopen cần giữ tuổi gốc; có thể dùng currentEpisodeStartAt riêng cho active engineering cycle. Không cập nhật first_seen_at để giảm overdue.

### 34.4. Threshold chỉ là parameter

aging_threshold_hours không phải một SLA áp cho mọi risk. Business calendars, policy versions, region/timezone và due extension cần được xử lý riêng.

## 35. SQL: per-copy outcomes và verified flow events

### 35.1. Kiểm bản sao còn unresolved

~~~sql
SELECT
    t.ticket_ref,
    t.risk_tier,
    COUNT(c.copy_ref) AS known_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state = 'VERIFIED_DISPOSED'
    ) AS verified_disposed_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state IN (
            'PENDING', 'FAILED', 'UNKNOWN'
        )
    ) AS unresolved_copies,
    COUNT(c.copy_ref) FILTER (
        WHERE c.action_state = 'HELD'
    ) AS held_copies
FROM governed_remediation_tickets t
LEFT JOIN governed_remediation_copy_outcomes c
  ON c.ticket_ref = t.ticket_ref
 AND c.tenant_scope_ref = t.tenant_scope_ref
WHERE t.tenant_scope_ref = :authorized_tenant_scope_ref
  AND t.ticket_ref = :authorized_ticket_ref
GROUP BY t.ticket_ref, t.risk_tier;
~~~

Nếu known_copies=0, không suy rằng copy không tồn tại. Kiểm completeness của inventory, external vendors, archives và source-lineage capability. HELD khác disposed.

### 35.2. Sự kiện verified đóng backlog

~~~sql
SELECT
    DATE_TRUNC('day', occurred_at) AS day_bucket,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'VERIFIED_CLOSED'
    ) AS verified_close_events,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'REOPENED'
    ) AS reopen_events,
    COUNT(DISTINCT ticket_ref) FILTER (
      WHERE new_state = 'RISK_ACCEPTED_WITH_EXPIRY'
    ) AS accepted_risk_events
FROM governed_remediation_state_events
WHERE tenant_scope_ref = :authorized_tenant_scope_ref
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY DATE_TRUNC('day', occurred_at)
ORDER BY day_bucket;
~~~

### 35.3. Đây không phải net outflow nếu ticket đóng/mở nhiều lần

COUNT(DISTINCT ticket_ref) theo ngày có thể đếm cùng ticket ở các ngày khác nhau. Tính net backlog flow phải xét full history, canonical episode, transfers và parent/child splits; đừng lấy tổng từ query này làm distinct-ever-fixed toàn thời gian.

### 35.4. Reporting timezone và history

DATE_TRUNC dùng timezone session của database đối với timestamptz; nếu business day tính theo timezone cụ thể, chuẩn hóa báo cáo. Giữ event occurredAt UTC và eventRef idempotency.

### 35.5. State enum mới là thay đổi metric contract

Nếu quy trình thêm một state như WAITING_VENDOR mà query chưa tính active, dashboard sẽ báo giảm giả. Contract test phải phát hiện missing states và enforce metrics/schema compatibility.

## 36. JSON: ticket metadata-only có trạng thái copies

~~~json
{
  "ticketRef": "RMD-DEMO-00047",
  "canonicalFindingRef": "FND-DEMO-290",
  "parentTicketRef": "RMD-DEMO-00040",
  "findingCategory": "UNVERIFIED_DELETION",
  "sourceRef": "order-platform-production",
  "unitRef": "opaque-record-family-ref",
  "environment": "production",
  "tenantScopeRef": "tenant-opaque-scope",
  "classificationRef": "CONFIDENTIAL_APPROVED",
  "riskTier": "HIGH",
  "priorityBand": "P1_POLICY_DEFINED",
  "evidenceConfidence": "SOURCE_VERIFIED_COPY_UNKNOWN",
  "detectedAt": "2026-11-30T08:00:00Z",
  "firstSeenAt": "2026-11-30T08:00:00Z",
  "triagedAt": "2026-11-30T08:15:00Z",
  "effectiveDueAt": null,
  "duePolicyRef": "APPROVED_POLICY_RULE_PENDING",
  "ownerRoleRef": "data-lifecycle-owner",
  "executorRoleRef": "messaging-platform-owner",
  "verifierRoleRef": "independent-data-security-review",
  "workflowState": "BLOCKED_OR_DEPENDENT",
  "requiredOutcomeRef": "ALL_KNOWN_COPIES_EVALUATED",
  "copyOutcomes": [
    {
      "copyRef": "primary-db-ref",
      "state": "VERIFIED_DISPOSED",
      "actualEvidenceRef": "evidence-controlled-100"
    },
    {
      "copyRef": "kafka-dlq-ref",
      "state": "PENDING",
      "actualEvidenceRef": null
    },
    {
      "copyRef": "partner-external-ref",
      "state": "UNKNOWN",
      "actualEvidenceRef": null
    },
    {
      "copyRef": "backup-archive-ref",
      "state": "HELD",
      "actualEvidenceRef": "hold-controlled-13"
    }
  ],
  "blockerCategory": "VENDOR_CONFIRMATION_PENDING",
  "nextAction": "RECONFIRM_RECIPIENT_COPY_STATUS",
  "evidenceRef": "evidence-controlled-101",
  "policyVersionRef": "DATA-DISPOSITION-V3",
  "notesRedacted": true
}
~~~

### 36.1. No raw record values

Ticket không chứa customerPhone, address, payment ID hoặc event payload. Nếu cần xem record, sử dụng approved evidence view có current authorization, không paste raw JSON vào issue tracker.

### 36.2. Due date chưa xác định là governance gap

effectiveDueAt là null do duePolicyRef còn pending trong ví dụ. Điều này **không** cho phép một issue High tồn tại vô thời hạn; owner cần quyết policy/incident route và ghi approval.

### 36.3. Parent readiness

DLQ Pending và partner Unknown nghĩa là chưa thể nói complete disposition; backup HELD cần scope/hold justification, expiry review và restore gate theo policy.

### 36.4. Timestamp không là proof absence

Provider 202 Accepted hoặc system log SUCCESS có thể cần readback. Ghi verified theo đúng copy/scope/tested path, không tuyên bố tất cả external backups đã được xử lý nếu không thể quan sát.

## 37. YAML: policy-as-code quản trị backlog

Đây là một **mô hình policy minh họa** để data/security/platform owners thảo luận rồi chuyển thành controls trong ITSM, data catalog, incident service và CI/CD. YAML này **không tự được Spring, Jira, Prometheus hay hệ thống DLP thực thi**. Phải có parser, authoritative policy registry, tested enforcement và approval riêng.

~~~yaml
policy_id: REMEDIATION-BACKLOG-GOVERNANCE-DEMO
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
lesson: Remediation backlog

governance:
  accountable_owner_registry_ref: APPROVED_DATA_OWNERS
  data_classification_registry_ref: TRUSTED_LABEL_CATALOG
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  required_reviewer_roles:
    - security_review_when_high_risk
    - data_owner_for_classification
    - records_owner_for_retention_and_hold
  high_risk_independent_verification: true
  unknown_owner: escalate_not_auto_close

ingest:
  sources:
    - discovery_and_classification
    - dlp_and_egress
    - api_and_schema_contract_tests
    - log_and_apm_canaries
    - iam_effective_access
    - retention_and_disposition
    - backups_and_restore
    - saas_vendor_and_partner
    - analytics_ai_rag
    - ci_test_data_scanners
  unique_finding_scope: category_resource_policy_episode
  connector_failure: create_observability_gap
  raw_sensitive_match_in_ticket: prohibited
  evidence_payload: metadata_and_controlled_reference_only

workflow:
  require_confirmed_scope_before_implementation: true
  preserve_original_first_seen_at: true
  preserve_state_history: true
  false_positive_closure_requires_evidence: true
  duplicate_closure_requires_canonical_reference: true
  reopen_retains_original_history: true
  fixed_in_code_does_not_equal_verified: true
  high_risk_incident_escalation: independent_from_queue
  approved_risk_acceptance:
    counts_as_verified_fix: false
    needs_scope_owner_justification_and_expiry: true
  blocked_ticket:
    retains_aging_and_exposure_metrics: true
    requires_owner_next_action_and_review_date: true

closure:
  current_policy_version_required: true
  approved_source_readback_required: true
  runtime_negative_and_positive_tests: required_when_applicable
  independent_verifier_for_high_risk: true
  scope_and_connector_coverage_must_be_recorded: true
  affected_copy_inventory_review: required
  pending_or_failed_required_copy: prevents_verified_closure
  unknown_required_copy: prevents_unqualified_erase_claim
  held_copy:
    verify_hold_scope_and_restore_gate: required
    not_equivalent_to_deleted: true
  vendor_accepted_deletion: not_automatically_verified
  evidence_retention_ref: APPROVED_REMEDIATION_EVIDENCE_SCHEDULE

prioritization:
  source_policy_ref: APPROVED_RISK_AND_ESCALATION_POLICY
  unknown_sensitive_data: conservative_review
  public_high_risk_exposure: incident_priority_floor
  active_credential_leak: incident_priority_floor
  out_of_purpose_bulk_export: immediate_security_review
  work_queue_order:
    - incident_priority
    - residual_risk_and_deadline
    - blocking_dependencies
    - sustainable_root_cause_fix
  risk_score_is_not_probability_of_loss: true

metrics:
  - active_backlog
  - active_high_risk_backlog
  - unowned_issues
  - untriaged_age
  - overdue_by_policy
  - inflow_confirmed
  - verified_outflow
  - reopened_count
  - blocked_age
  - risk_acceptance_with_expiry
  - verified_copy_disposition
  - unknown_external_copies
  - remediation_evidence_coverage
  - detection_connector_health
  exclude_false_positive_from_fixed_count: true
  export_aggregate_labels_only: true
  preserve_policy_and_snapshot_version: true

data_protection:
  do_not_log_raw_identifiers_or_credential_values: true
  issue_description: bounded_categories_and_evidence_refs
  dashboard_access: role_tenant_purpose_scoped
  raw_evidence_vault: separately_authorized
  export_requires_explicit_permission: true
  alerts_without_raw_matches: true
  tracking_copy_has_own_retention_and_disposal: true

review_triggers:
  - source_or_schema_changed
  - label_or_purpose_changed
  - new_data_recipient
  - role_or_effective_access_changed
  - new_copy_or_restore
  - deletion_or_hold_changed
  - policy_exception_expired
  - source_fix_failed_regression
  - detector_connector_unhealthy
~~~

### 37.1. Một YAML không tự bảo đảm thực thi

Control “pending_required_copy prevents closure” chỉ có ý nghĩa nếu write API kiểm actual trusted copy states và current policy. Không gửi cấu hình file để rồi cho UI tự quyết được Verified.

### 37.2. No raw evidence by default

Nếu evidenceRef dẫn tới tài liệu có PII, evidence vault phải kiểm current actor/purpose, expiration, retention và audit. Không biến opaqueRef thành signed URL tồn tại vĩnh viễn.

### 37.3. Không dùng policy như luật áp chung

Risk thresholds, SLA, hold, exceptions và retention phải lấy approved schedules/regulations/contracts tương ứng. Nếu chưa rõ, ghi PENDING_POLICY_REVIEW, không invent number.

## 38. Java: evaluator điều kiện VERIFIED_CLOSED

Ví dụ Java sau minh họa logic quyết định với **facts đã được hệ thống xác thực** (verified actor, trusted evidence service, copy inventory), chứ không phải dữ liệu do HTTP client tự khai. Nó không chạy destructive deletion và không thay transaction/security implementation production.

~~~java
import java.util.List;
import java.util.Objects;

enum RemediationKind {
    CLASSIFICATION, API_DATA_LEAK, LOGGING, ACCESS, DATA_DISPOSITION
}

enum CopyState {
    PENDING, FAILED, UNKNOWN, HELD,
    VERIFIED_DISPOSED, VERIFIED_RESTRICTED,
    NOT_APPLICABLE_APPROVED
}

record VerifiedReviewer(
    String actorRef,
    boolean authorizedToVerify,
    boolean independentHighRiskReviewer
) {}

record TrustedCopyFact(
    String copyRef,
    CopyState state,
    boolean policyAndEvidenceValidated,
    boolean holdScopeAndRestoreGateValidated
) {}

record TrustedRemediationFacts(
    String ticketRef,
    String executorActorRef,
    RemediationKind kind,
    boolean highRisk,
    boolean currentPolicyResolved,
    boolean sourceFixDeployedAndReadBack,
    boolean requiredPositiveAndNegativeTestsPassed,
    boolean applicableControlsVerified,
    boolean affectedCopyInventoryComplete,
    boolean verificationEvidenceCurrent,
    List<TrustedCopyFact> affectedCopies
) {}

record ClosureEvaluation(
    boolean mayCloseVerified,
    String reasonCode
) {}

public final class RemediationClosurePolicy {
    public ClosureEvaluation evaluate(
        VerifiedReviewer reviewer,
        TrustedRemediationFacts facts
    ) {
        Objects.requireNonNull(reviewer);
        Objects.requireNonNull(facts);

        if (!reviewer.authorizedToVerify()) {
            return deny("VERIFIER_NOT_AUTHORIZED");
        }
        if (facts.highRisk()
            && (!reviewer.independentHighRiskReviewer()
                || reviewer.actorRef().equals(facts.executorActorRef()))) {
            return deny("INDEPENDENT_REVIEW_REQUIRED");
        }
        if (!facts.currentPolicyResolved()) {
            return deny("CURRENT_POLICY_UNKNOWN");
        }
        if (!facts.sourceFixDeployedAndReadBack()) {
            return deny("SOURCE_FIX_NOT_VERIFIED");
        }
        if (!facts.requiredPositiveAndNegativeTestsPassed()) {
            return deny("REQUIRED_TESTS_NOT_VERIFIED");
        }
        if (!facts.applicableControlsVerified()) {
            return deny("CONTROL_STATE_UNVERIFIED");
        }
        if (!facts.verificationEvidenceCurrent()) {
            return deny("EVIDENCE_STALE");
        }

        if (facts.kind() == RemediationKind.DATA_DISPOSITION) {
            if (!facts.affectedCopyInventoryComplete()) {
                return deny("COPY_SCOPE_INCOMPLETE");
            }
            if (facts.affectedCopies() == null
                || facts.affectedCopies().isEmpty()) {
                return deny("COPY_MEMBERSHIP_UNVERIFIED");
            }
            for (TrustedCopyFact copy : facts.affectedCopies()) {
                if (!copy.policyAndEvidenceValidated()) {
                    return deny("COPY_EVIDENCE_MISSING");
                }
                if (copy.state() == CopyState.HELD) {
                    if (!copy.holdScopeAndRestoreGateValidated()) {
                        return deny("HOLD_OR_RESTORE_GATE_UNVERIFIED");
                    }
                    // HELD can be an approved disposition outcome
                    // only when the ticket's end-state contract allows it.
                    continue;
                }
                if (copy.state() != CopyState.VERIFIED_DISPOSED
                    && copy.state() != CopyState.VERIFIED_RESTRICTED
                    && copy.state() != CopyState.NOT_APPLICABLE_APPROVED) {
                    return deny("REQUIRED_COPY_STILL_UNRESOLVED");
                }
            }
        }

        return new ClosureEvaluation(true, "VERIFIED_WITHIN_SCOPE");
    }

    private static ClosureEvaluation deny(String reason) {
        return new ClosureEvaluation(false, reason);
    }
}
~~~

### 38.1. Code chỉ là gate sơ bộ

Nó không có verified auth source, case policy resolver, transaction, persisted evidence, copy-membership engine hoặc state-transition API. Đặc biệt một HELD copy chỉ có thể là acceptable **khi exact required outcome cho phép giữ**, có reviewer/hold/restore evidence. Production cần evaluate end-state contract thay vì mặc định continue như snippet.

### 38.2. Không tin booleans client gửi

Một caller tự POST sourceFixDeployedAndReadBack=true là không đáng tin. TrustedRemediationFacts phải được server dựng từ deployment registry, test results, source readback, current hold/retention policy, identity và scoped copy inventory.

### 38.3. Không gửi raw finding data trong error reason

ReasonCode có enum bounded. Không đưa source object name, customer identifiers hoặc secret matches vào exception; diagnostic logs chỉ chứa ticketRef/category an toàn.

### 38.4. False positives và accepted risks có workflow riêng

Evaluate VERIFIED_CLOSED không dùng cho FALSE_POSITIVE_CLOSED hoặc RISK_ACCEPTED_WITH_EXPIRY. Cần policy gates độc lập, với approved authority, reasons và expiry.

## 39. Java/Spring Boot: service đóng ticket có audit và concurrency

Một endpoint "mark closed" phải kiểm trạng thái hiện tại và gọi evaluator từ mục 38 sau khi load trusted facts. Logic minh họa sau chỉ là **service skeleton**, không chứa storage adapters thực.

~~~java
import org.springframework.stereotype.Service;

interface AuthenticatedReviewerResolver {
    VerifiedReviewer requireReviewer();
}

interface RemediationTicketRepository {
    TrustedRemediationFacts loadTrustedFactsForUpdate(String ticketRef);
    void updateToVerifiedClosed(String ticketRef, String reasonCode);
}

interface RemediationEvidenceWriter {
    void appendVerifiedTransition(
        String ticketRef,
        String reviewerRef,
        String reasonCode
    );
}

@Service
public final class RemediationVerificationService {
    private final AuthenticatedReviewerResolver reviewers;
    private final RemediationTicketRepository tickets;
    private final RemediationEvidenceWriter evidence;
    private final RemediationClosurePolicy policy;

    public RemediationVerificationService(
        AuthenticatedReviewerResolver reviewers,
        RemediationTicketRepository tickets,
        RemediationEvidenceWriter evidence,
        RemediationClosurePolicy policy
    ) {
        this.reviewers = reviewers;
        this.tickets = tickets;
        this.evidence = evidence;
        this.policy = policy;
    }

    // Production: wrap state read/update/evidence write in a
    // transaction with tenant-scoped locking/version checks.
    public ClosureEvaluation tryVerify(String ticketRef) {
        VerifiedReviewer reviewer = reviewers.requireReviewer();
        TrustedRemediationFacts facts =
            tickets.loadTrustedFactsForUpdate(ticketRef);

        ClosureEvaluation decision = policy.evaluate(reviewer, facts);
        if (!decision.mayCloseVerified()) {
            return decision;
        }

        tickets.updateToVerifiedClosed(
            ticketRef, decision.reasonCode()
        );
        evidence.appendVerifiedTransition(
            ticketRef, reviewer.actorRef(), decision.reasonCode()
        );
        return decision;
    }
}
~~~

### 39.1. Không để repository tự chọn tenant từ caller input

TicketRef có thể bị đoán; repository phải enforce verified principal, authorized tenant/record/finding scope, current work state, evidence membership và read permissions. Hình minh họa chưa có điều này.

### 39.2. TOCTOU và state races

Một HOLD có thể xuất hiện giữa read và update. Production cần optimistic locking/transaction, revalidation gần action time và idempotent event emission hoặc outbox theo domain.

### 39.3. Audit không nên để thất bại âm thầm

Nếu update state thành CLOSED nhưng append audit fail, có gap accountability. Dùng cùng transaction/outbox hoặc transactional event pattern và kiểm delivery, không hứa exactly-once trên external sinks.

### 39.4. Không tự đóng parent

Nếu ticket có children, evaluator cần verified closure contract cho child statuses. Không rely trên một boolean sourceDeployed khi DLQ/partner cleanup còn Pending.

### 39.5. Readback ở data plane

Cần actual API response/ACL/label/retention-provider readback theo use case. Commit merged hoặc database ticket status=Done không là evidence.

## 40. REST/event data contract cho remediation workflow

Một remediation platform có API cho tickets và events. Contract phải tách **thông tin vận hành an toàn** khỏi raw evidence.

### 40.1. Ví dụ request/response shape

~~~json
{
  "request": {
    "ticketRef": "RMD-DEMO-00047",
    "expectedWorkflowState": "READY_FOR_VERIFICATION",
    "verificationPlanRef": "PLAN-CONTROLLED-5"
  },
  "response": {
    "ticketRef": "RMD-DEMO-00047",
    "decision": "REJECT",
    "reasonCode": "REQUIRED_COPY_STILL_UNRESOLVED",
    "reviewedAt": "2026-11-30T09:00:00Z"
  }
}
~~~

### 40.2. Không tin request tự khai verifier/evidence

ActorRef đến từ authentication. Verification planRef chỉ là lookup key có authorize; test outputs/evidence/versions phải được xác minh từ controlled systems.

### 40.3. Event envelope

~~~json
{
  "eventRef": "evt-remediation-00047",
  "eventType": "REMEDIATION_VERIFICATION_REJECTED",
  "schemaVersion": "1",
  "ticketRef": "RMD-DEMO-00047",
  "reasonCode": "REQUIRED_COPY_STILL_UNRESOLVED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "policyVersionRef": "REMEDIATION-V3"
}
~~~

Event không gửi raw customer data, source payload hoặc attached logs sang all consumers. Topic ACL, retention, replay/dedup và consumer approvals cần thiết.

### 40.4. PATCH state có controlled transitions

Không cho client gửi state=VERIFIED_CLOSED cùng arbitrary evidence và ghi thẳng DB. REST update phải gọi authorization + state machine + current-policy verification; field-level mutation whitelist ngăn mass assignment.

### 40.5. API errors và monitoring

Khi verification fail, trả safe reason codes và requestRef; không echo secret match. Diagnostic metrics theo event category/severity/state, không dùng ticketRef như high-cardinality Prometheus label.

### 40.6. Data contract evolution

Thêm rawFieldSample hoặc arbitraryAttributes vào ticket JSON là thay đổi recipient/privacy, dù optional và backward compatible về parser; cần data owner/security review.

## 41. CI/CD và runtime guardrails cho remediation

~~~mermaid
flowchart TD
    A["Detection or code/policy change"] --> B["Affected finding and field scope"]
    B --> C["Owner, risk and purpose review"]
    C --> D["Ticket + acceptance criteria"]
    D --> E["Source fix and migration"]
    E --> F["Static schema/secret/access checks"]
    F --> G["Contract and negative authorization tests"]
    G --> H["Synthetic data/copy/restore tests"]
    H --> I{"Required evidence ready?"}
    I -->|No| J["Keep active, assign next action"]
    I -->|Yes| K["Deploy staged with rollback"]
    K --> L["Runtime source/control readback"]
    L --> M["Reconcile affected copies and holds"]
    M --> N{"Verifier approves scope?"}
    N -->|No| J
    N -->|Yes| O["Verified closure + recurrence watch"]
~~~

### 41.1. Developer merge không tự đóng

CI có thể verify DTO tests hoặc IaC policy syntax, nhưng production gateway/CDN/SaaS config chưa chắc đã áp. Cần rolloutRef/environment và runtime checks.

### 41.2. Test synthetic leak paths

Dùng fake contact, fake secret/canary trong API errors, logs, events và screenshots để test no forbidden fields; không gửi real customer data vào CI.

### 41.3. Registry và policy changes

Khi classification nâng từ Internal lên Restricted, CI/schema diff phát hiện downstream field profiles cần review. Không để static test cũ hợp thức hóa raw export hiện không còn hợp lệ.

### 41.4. Trách nhiệm verification độc lập

Đối với rủi ro cao, data owner/security verifier review actual evidence; executor không tự sửa ticket + approval policy để qua gate.

### 41.5. Rollback cũng có risk

Deploy rollback có thể khôi phục raw endpoint hoặc misconfigured logger. Rollback plan phải đánh current classification, data contracts và retained-copy impact, không chỉ khôi phục binary cũ.

## 42. Evidence standards: thế nào là “đã xử lý”?

### 42.1. Bằng chứng đầu vào

Trusted finding report với sourceRef/version/scope, observed label/ACL/field path, detectionAt, scan capability, policyVersion và evidenceRef. Raw sensitive match chỉ mở trong vault theo thẩm quyền nếu thật cần.

### 42.2. Bằng chứng hành động

ChangeRef, deploymentRef/config diff, approved owner/action, time, environment/tenant scope và rollback reference. PR merge chứng minh change được chấp nhận vào codebase, không phải chạy thành công.

### 42.3. Bằng chứng kiểm chứng

- Source label/ACL/effective permission readback.
- Actual API/event payload fields so contract.
- Positive/negative tests và synthetic canaries.
- Log/APM/vendor sinks khi đúng scope.
- Retention/deletion/hold decisions và per-copy actual outcomes.
- Connector/data lineage coverage, unknown recipients.
- Independent verifier decision and time.
- Freshness/version controls và post-close recurrence watch.

### 42.4. Chứng cứ không phải một file chứa tất cả raw data

Một JSON log với secrets có thể được giữ nhầm trong Jira. Metadata-only artifacts + scoped evidence vault giúp giảm thu thập/chia sẻ; log access/export evidence cũng cần audit.

### 42.5. UNKNOWN không là kết quả hỏng đáng xấu hổ

Nếu vendor không cho readback hoặc scanner không nhìn thấy historical exports, báo UNKNOWN và owner/next action. Đó là trung thực về giới hạn hệ thống; không được đổi UNKNOWN thành VERIFIED để đạt KPI.

### 42.6. Quyết định từng copy vẫn phải hợp pháp/vận hành được

Không ép physical deletion của immutable backup đang hold hoặc làm mất DR availability. Có thể VERIFIED_RESTRICTED/HELD_APPROVED trong phạm vi end-state contract hợp lệ, cùng restore gate và thời điểm review; không gọi “đã xóa vật lý”.

### 42.7. Evidence stale có thể reopen

Một hệ thống đổi label, service serializer, partner, consent/purpose, retention hoặc export quyền sau closure; regression monitoring có thể phát hiện new exposure. Link recurrence và re-triage, không xóa history.

## 43. Chiến lược kiểm thử cho remediation backlog

Không nên chỉ test UI hiển thị trạng thái Closed. Cần kiểm tra **nền tảng ingest, policy, state machine, access, evidence, metrics và lifecycle**, kể cả khi scanner, vendor hoặc backup đang lỗi.

### 43.1. Unit tests

- Risk/priority classifier dùng taxonomy/rules đúng phiên bản.
- Finding dedup không mất exposure episodes và parent/child scope.
- Age/time-to-triage/overdue theo clock definition.
- Reopen giữ original firstSeenAt, exception không tự reset SLA.
- Blocked time vẫn được báo trong total exposure.
- SourceFixDeployed không tự đủ để Verified.
- Copy PENDING, FAILED, UNKNOWN chặn claim hoàn tất khi required.
- HELD được tách khỏi disposed và kiểm restore gate.
- Independent reviewer khi high-risk.
- False-positive, duplicate và risk-acceptance closure semantics riêng.
- Null dueAt là review gap, không on-time.
- Unknown connector trạng thái không báo zero findings.
- Priority floor cho public Restricted/active credential.
- Audit event history có controlled reason code, không raw data.
- Zero population = N/A chứ không đạt 100%.

### 43.2. Java/JUnit: test closure policy

Giả định các records/enums ở mục 38 được khai báo trong cùng module/test source tương thích Java. Test dùng synthetic refs, không dùng production data.

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class RemediationClosurePolicyTest {
    private final RemediationClosurePolicy policy =
        new RemediationClosurePolicy();

    private VerifiedReviewer reviewer() {
        return new VerifiedReviewer(
            "verified-reviewer-demo", true, true
        );
    }

    private TrustedRemediationFacts dataDisposition(
        List<TrustedCopyFact> copies,
        boolean inventoryComplete
    ) {
        return new TrustedRemediationFacts(
            "ticket-demo",
            "separate-executor-demo",
            RemediationKind.DATA_DISPOSITION,
            true,   // high risk
            true,   // current policy resolved
            true,   // source readback verified
            true,   // positive and negative tests pass
            true,   // applicable controls verified
            inventoryComplete,
            true,   // evidence current
            copies
        );
    }

    @Test
    void pendingCopyPreventsVerifiedClosure() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            ),
            new TrustedCopyFact(
                "copy-b",
                CopyState.PENDING,
                true, false
            )
        ), true);

        ClosureEvaluation result = policy.evaluate(
            reviewer(), facts
        );
        assertFalse(result.mayCloseVerified());
        assertEquals(
            "REQUIRED_COPY_STILL_UNRESOLVED",
            result.reasonCode()
        );
    }

    @Test
    void incompleteInventoryPreventsClosure() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            )
        ), false);

        assertEquals(
            "COPY_SCOPE_INCOMPLETE",
            policy.evaluate(reviewer(), facts).reasonCode()
        );
    }

    @Test
    void independentVerificationRequiredForHighRisk() {
        var sameExecutor = new VerifiedReviewer(
            "separate-executor-demo", true, false
        );
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            )
        ), true);

        assertEquals(
            "INDEPENDENT_REVIEW_REQUIRED",
            policy.evaluate(sameExecutor, facts).reasonCode()
        );
    }

    @Test
    void eligibleCopiesMayCloseWithinVerifiedScope() {
        var facts = dataDisposition(List.of(
            new TrustedCopyFact(
                "copy-a",
                CopyState.VERIFIED_DISPOSED,
                true, false
            ),
            new TrustedCopyFact(
                "copy-b",
                CopyState.VERIFIED_RESTRICTED,
                true, false
            )
        ), true);

        assertTrue(
            policy.evaluate(reviewer(), facts).mayCloseVerified()
        );
    }
}
~~~

### 43.3. Giới hạn của unit test

Các booleans đã được set bằng tay nên tests chỉ kiểm **closure decision logic**. Production phải xây trusted adapters trả evidence thật, enforce tenant, hold/end-state contract, transaction, copy membership và independent review. Kết quả code mẫu không chứng minh privacy compliance.

### 43.4. Integration tests

- Scanner/ITSM ingest idempotent khi retry và out-of-order.
- Canonical identity, merge/split/reopen history.
- IAM/resource/tenant permission đối với ticket và evidence lookup.
- Source label/ACL/config readback từ provider thực hoặc sandbox đủ fidelity.
- API/event/logging/CI synthetic regression paths.
- Parent–child dependency graph, cycle handling và blocked tasks.
- Vendor accepted vs actual verified response.
- Retention/hold transition và immutable backup restoration.
- Event outbox transaction, audit append và idempotent status update.

### 43.5. End-to-end scenario

Một Restricted synthetic object được public để test trong sandbox được duyệt; detector tìm → incident route → ticket → owner → contain → verify effective access → source root cause fix → lineage copies → outcomes → independent verifier → close → simulate recurrence. Test không dùng real personal data hoặc publish test object public ngoài kiểm soát.

## 44. Ma trận kiểm thử Remediation backlog

| Test case | Kết quả cần kiểm |
|---|---|
| Detector báo event nhưng chưa verify | DETECTED/TRIAGE, không fixed |
| Scanner gửi lại cùng eventRef | Ingest idempotent |
| Scanner mất pagination | PARTIAL/coverage gap |
| Scanner 403 | Unknown connector và owner |
| Source không có owner | Escalation, không auto close |
| Finding chứa raw token trong title | Reject/sanitize; no leak |
| Label UNKNOWN trên sensitive source | Conservative review |
| ML confidence thấp với public sensitive asset | High-impact review/containment |
| False-positive confirmed | Evidence + FALSE_POSITIVE_CLOSED |
| Duplicate same root cause | CanonicalRef liên kết |
| Two physical copies differ in hold | Child scope riêng |
| Parent has unresolved child | Parent chưa Verified |
| Ticket split thành nhiều child | Preserve risk/flow history |
| Ticket merge làm count giảm | Report adjustment |
| Reopen từ Verified | Original firstSeen giữ nguyên |
| Reopened issue bị tạo mới để reset due | Governance finding |
| Critical public object | Incident escalation |
| Active credential leak | Rotation/response path |
| High-risk ticket thiếu assignee | Owner escalation |
| Blocked vendor ticket overdue | Sponsor + aged exposure |
| Medium task blocks Critical fix | Dependency priority override |
| Dependency cycle A↔B | Validation fail/escalation |
| Fixed source commit not deployed | Not ready for verification |
| Deployed fix but negative test fails | Reopen/keep active |
| UI masked phone, API raw | Finding active |
| GraphQL nested raw field accessible | ABAC/control failure |
| Support READ_MASKED can EXPORT_RAW | Action authorization finding |
| SQL projection SELECT * | Minimization review |
| Event producer emits whole entity | Payload over-sharing finding |
| Kafka DLQ retains old raw payload | Copy disposition unresolved |
| Partner accepted deletion only | PENDING, not Verified |
| Partner nonresponse | UNKNOWN, owner follow-up |
| Source row deleted, Redis still has data | Partial progress |
| Backup held lawfully | HELD + scope/restore check |
| Hold expires and no disposition scheduled | New lifecycle finding |
| Restore resurrects tombstoned record | Gate fail/incident |
| Data correction source only | Downstream propagation pending |
| API logging fixed, APM body still captured | Finding active |
| Synthetic canary in gateway logs | High-risk regression |
| Secret removed from HEAD, still git history | Copy cleanup pending |
| CI screenshot contains personal record | Test-data leak finding |
| AI provider receives raw support note | Purpose/recipient review |
| RAG chunk loses source ACL | Classification/authorization issue |
| Reviewer equals executor for high risk | Reject Verified closure |
| Low-risk independent verifier optional per policy | Allowed if policy permits |
| Current policy version unknown | Cannot verified close |
| Current evidence stale | Reverify |
| Source fix deployed but inventory incomplete | Cannot universal close |
| Copy inventory empty though lineage points to export | Unknown, not success |
| Copy HELD treated as deleted | Metric/control fail |
| Risk accepted marked as Fixed | False reporting |
| Risk exception has no expiry | Policy violation |
| Exception expires | Reopen/review trigger |
| Ticket dueAt null with rule required | Governance gap |
| SLA clock pauses while exposure still active | Report total age |
| Business-day vs elapsed-hour deadline | Correct calendar calculation |
| Critical task marked Low for queue | Priority review |
| Score weights change without version | Incomparable trend |
| 100 Low closed, 1 Critical open | Risk-tier reporting |
| Backlog decreases when detector stops | Monitoring coverage alert |
| Inflow grows after connector addition | Annotate discovery change |
| Parent/child double count risk exposure | Canonical risk adjustment |
| Auditor can modify ticket evidence | Access violation |
| Cross-tenant ticketRef lookup | Denied |
| Export user has read-only dashboard role | Denied without export right |
| Ticket history overwritten | Audit integrity fail |
| Alert posts raw match in chat | Evidence spill |
| Evidence signed URL never expires | Authorization concern |
| Vendor report Accepted, old export unknown | No universal erase claim |
| Source deleted but topic replay restores it | Restore/replay gate failure |
| Manual classification correction with approval | Label readback + downstream |
| Public link revoked, downloaded CSV persists | Copy lifecycle open |
| Compensating control deployed but root cause remains | Residual risk tracked |
| Verified negative tests but legitimate feature broken | Positive/Availability tests fail |
| Missing metrics time series | N/A/health alert, not zero risk |
| Zero issues but discovery unreachable | Unknown coverage |
| False-positive rate jumps after detector upgrade | QA and rule review |
| SLO green after moving due date without approval | SLA history violation |
| High-risk issue age 0 because reopened | Original age preserved |
| Closure for one tenant accidentally applied to all | Tenant scope failure |
| External provider no delete API | Limitations/approval follow-up |
| DR shared key destroyed to close finding | Availability risk, not acceptable |
| Remediation completed but required audit missing | Closure evidence gap |
| New schema version revives raw field | Regression and recurrence |
| Corrected output label but consumer still stores raw | Downstream child unresolved |
| Time-to-contain short, time-to-verify long | Separate measured stages |
| Ticket create leaks customer email via ID | Minimize identifier |
| Latest scanner has blank findings due to outage | Source health must prevent clean claim |
| Production policy forbids deletion under hold | Hold-aware disposition; no destructive action |

### 44.1. Test objective cần gắn end-state

Không chỉ assert state=VERIFIED_CLOSED, phải kiểm observable source/control/copies theo scope và đúng principal. Nếu backend bị 403, test phải FAIL/UNKNOWN, không coi absence of data là evidence.

### 44.2. Test với synthetic fixtures

Dùng synthetic contact, fake JWT-like canaries, reserved domains, dummy tenants và isolated object buckets; không copy production secrets/PII vào CI report.

### 44.3. Test SLA và risk metrics bằng events lịch sử

Một ticket close/reopen/close, bị merge rồi split, hoặc đổi priority phải cho kết quả nhất quán theo metric contract. Không dùng current-state-only query cho trend history rồi suy sai.

## 45. Runbook khi gặp backlog item Critical hoặc Active leak

### 45.1. Tín hiệu kích hoạt

Một DLP rule phát hiện raw recipientPhone trong public file export, hoặc CI canary phát hiện active bearer token trong API gateway logs. Remediation backlog phải phối hợp incident, không chờ weekly triage.

### 45.2. Các bước thực hiện

1. **Validate source signal:** detectorRef, observedAt, affected source/copy/operation, classification, confidence, exposure path và limitation.
2. **Mở incident theo policy:** ưu tiên on-call/security/data owner, ghi incidentRef. Không paste raw secret/PII vào ticket.
3. **Contain trong quyền:** revoke public link/disable wrong endpoint/stop raw log capture theo approved response; không tự thực hiện destructive action vượt authority.
4. **Bảo vệ credentials nếu liên quan:** xác định issuer và authority rotate/revoke token, không thử publish token trong diagnostic log.
5. **Tạo remediation parent:** root cause, affected scope, owner, severity, required outcome và dependencies.
6. **Tạo child copies:** cache, logs/APM, event/DLQ, warehouse, exports, backup, partner/AI provider, local/CI artifacts.
7. **Xem obligations:** purpose, data class, retention, legal hold, vendor contract và current deletion policy; data owner/records reviewer tham gia.
8. **Sửa nguồn:** DTO projection, ABAC, masking, DLP, secret management, logging sanitizer, IAM hoặc schema validation tùy nguyên nhân.
9. **Deploy kiểm soát:** staged changes, verify access/output với negative và positive tests, current version và rollback gate.
10. **Reconcile copies:** với mỗi candidate, chứng minh membership/authority, xử lý appropriate disposition/restriction/hold và ghi outcomes.
11. **Evidence:** source readback, timeline, affected recipients, test cases, policyVersion, proof/limitations theo từng scope.
12. **Independent verification:** reviewer được ủy quyền kiểm next-state, không chỉ tin executor/commit.
13. **Close đúng scope:** nếu còn Pending/Unknown, ghi rõ residual risk và tiếp tục workflow; không tuyên bố universal erase.
14. **Postmortem/recurrence:** tìm upstream control gap, detector blind spot, missing CI test và alert/sourcing failure; update guardrails.

### 45.3. Containment không được phá Integrity/Availability

Ví dụ không tự xóa backup vault/key để “cắt leak” nếu phá recovery hoặc hold. Có thể dùng IAM isolation, disable sharing, rotate scoped credentials hoặc suspend exporter theo approved incident plan.

### 45.4. Bằng chứng về không bị truy cập có giới hạn

Access logs thiếu coverage/sampling không chứng minh chưa có external download. Ghi exact periods, sources, audit health và unknown. Một negative access test sau containment không cho biết historical copies.

### 45.5. Khác biệt giữa incident closure và remediation closure

Incident có thể được ổn định sau containment, trong khi durable fix, third-party cleanup và audit/disposition tiếp tục ở backlog. Liên kết hai lịch sử và không đồng nhất ngày đóng.

## 46. Case study: giao hàng, 42 tồn đọng và một vấn đề nghiêm trọng bị che

### 46.1. Kiến trúc giả lập

Order Service (Spring Boot), Delivery Service, API Gateway, PostgreSQL, Redis, Kafka, Data Warehouse, Support SaaS, Partner Gateway, APM, backup vault, CI runners và RAG chatbot.

Các fields: orderRef/status/estimatedDeliveryAt thuộc profile vận hành; recipientPhone/address là Confidential; paymentCredentialRef Restricted; supportNote Unknown unstructured; raw API tokens là secrets. Nhãn minh họa, không phải phân loại có giá trị pháp lý chung.

### 46.2. Baseline backlog

Tại snapshot T, dashboard ghi 42 active findings từ 10 sources, gồm:

| Category | Số active | Risk tier/ghi chú |
|---|---:|---|
| Missing/stale labels | 14 | Phần lớn Low/Medium |
| Overbroad sharing/ABAC | 8 | 2 High |
| Logging/telemetry | 5 | 1 Critical suspected |
| Retention/deletion copies | 7 | 3 High |
| Test/CI/raw exports | 4 | 1 High |
| AI/RAG purpose/label | 2 | 1 High |
| Connector/coverage gap | 2 | Unknown risk |
| **Tổng** | **42** | Scanned/known scope |

Trong 2 connector gaps, một SaaS app bị 403 và một file-share scanner bỏ pagination, vì vậy 42 **không là toàn bộ vấn đề có thể tồn tại**.

### 46.3. Một public Restricted object không biến mất khi tỷ lệ chung tốt

Một object export chứa recipientPhone/addresses nằm public. Dù 28/42 tickets chỉ là missing labels, finding này cần incident priority theo policy. Team khẩn chặn public read, nhưng vẫn phải review old signed links, CDN cache, logs và downloaded files.

### 46.4. Parent–child remediation plan

Parent **RMD-CASE-001** yêu cầu ngăn API/event over-share và xử lý ảnh hưởng. Children:

| Child | Responsible role | Bằng chứng/tiến độ |
|---|---|---|
| Bỏ rawPhone khỏi OrderStatusView | Application owner | Deployed, API tests pass |
| Xác minh ABAC raw reveal/export | Security/app owner | Negative tests pending |
| Kafka v1 DLQ cleanup | Messaging owner | Pending, retention review |
| Redis cache old values | Cache owner | Invalidation verified within scope |
| Warehouse BI extract | Analytics owner | Copy membership unresolved |
| SaaS partner export | Partner sponsor | Vendor ticket acknowledged, unknown deletion |
| APM raw logs | Observability owner | Source capture stopped, old copies review |
| Backup restored dataset | Infra/records owner | Held under schedule, restore gate planned |

### 46.5. Vì sao chưa thể đóng Verified

Source DTO deployed không xử lý DLQ/warehouse/partner. Một child “source fix verified” có thể được đóng đúng scope, parent vẫn active với dependencies. Nếu có legitimate hold trên backup, ghi HELD và điều kiện restore; không gọi đã xóa.

### 46.6. Flow tuần minh họa

Đầu tuần \(B_0=42\). Trong tuần có 12 findings confirmed mới, 3 reopens, 9 verified closures, 4 false-positive closures và 2 duplicate exits có evidence, không split/merge transfers. Theo định nghĩa ở mục 29:

\[
B_1=42+12+3-9-4-2=42
\]

Backlog cuối tuần vẫn 42, **nhưng đã xử lý thực sự 9** và discovery tăng 12. Sẽ sai nếu chỉ nhìn “không giảm”. Cần theo dõi high-risk aging, confirmed inflow, quality, residual risk và new source coverage.

### 46.7. Risk accepted không gộp vào fixed

Một partner không thể xóa bản cũ lập tức, data owner/security/records authority có thể xem quyết định và compensating control theo obligations. Nếu có approved time-bound exception, ghi riêng residual-risk portfolio; không cộng như một verified fix.

### 46.8. Kiểm chứng sau triển khai

Positive delivery status vẫn hoạt động, negative cross-tenant/raw-export tests pass, synthetic phone không vào HTTP response/events/logs, Redis key đúng scope, restore không re-serve deleted synthetic records, external copies còn Pending/Unknown được ghi nhận.

### 46.9. Báo cáo đúng

“Trong 10 nguồn đã kết nối, backlog active 42, 9 verified fixes trong tuần, còn 1 public exposure đã contain nhưng chưa xong copy disposition; 2 sources chưa hoàn thành scan, provider copies Pending/Unknown.” Không viết “42 issues open nhưng không còn nguy cơ” hoặc “mọi PII đã được xóa”.

## 47. Bài tập tình huống dành cho người học

### A. Ticket Closed sau PR merged

**Hỏi:** Đã Verified chưa?

**Gợi ý:** Chưa nếu chưa có deployed runtime readback và acceptance tests, copied data chưa giải quyết. State READY_FOR_VERIFICATION phù hợp hơn.

### B. High-risk issue BLOCKED bởi vendor 20 ngày

**Hỏi:** Có dừng aging?

**Gợi ý:** Total exposure age vẫn tăng; track blocked days và sponsor escalation, containment/exception theo quyền.

### C. Source field Restricted được đổi nhãn Public

**Hỏi:** Có thể tính là remediation?

**Gợi ý:** Chỉ khi classification/declassification authority và transformation evidence hợp lệ; không hạ nhãn để KPI đẹp.

### D. Một lỗi logging tạo 2.000 alerts

**Hỏi:** Cần 2.000 tickets không?

**Gợi ý:** Canonical root-cause parent + copied data scope/occurrences; không bỏ historical copies khi dedupe.

### E. Không có ticket mới vì scanner bị 403

**Hỏi:** Dashboard xanh hơn có ý nghĩa?

**Gợi ý:** Không. Monitoring coverage unknown, connector finding và không báo zero risk.

### F. Vendor gửi email “đã nhận yêu cầu xóa”

**Hỏi:** Đặt copy status gì?

**Gợi ý:** Pending/Recipient-reported; verified cần actual evidence theo scope/policy.

### G. Backup đang hold hợp lệ

**Hỏi:** Có xóa để parent closed không?

**Gợi ý:** Không. Hold-scoped disposition, access restrictions và restore/tombstone gate; report held, không disposed.

### H. Developer sửa API mask rawPhone bằng CSS

**Hỏi:** Acceptance test nào fail?

**Gợi ý:** Actual network response vẫn raw; negative field-contract test và backend authorization phải fail.

### I. Backlog giảm 50% sau merge tickets

**Hỏi:** Có phải team đã giảm exposure 50%?

**Gợi ý:** Không. Identity/split/merge adjustments, canonical risk/flow và actual verified outflow.

### J. One High finding chặn bởi Medium dependency

**Hỏi:** Thứ tự xử lý?

**Gợi ý:** Priority có thể nâng task Medium nằm critical path; severity của task Medium không phải đổi thành Critical giả.

### K. Support agent có quyền xem dashboard nhưng tải CSV raw evidence

**Hỏi:** Thiếu gì?

**Gợi ý:** Export action/tenant/purpose ABAC và evidence vault; dashboard read không tự cho export.

### L. Old Kafka event bị replay sau deletion

**Hỏi:** Parent task đã source-delete có đóng được không?

**Gợi ý:** Không nếu old event materializes deleted data; current tombstone/restore gate và copy handling.

### M. ML detector báo false-positive nhiều hơn sau upgrade

**Hỏi:** Backlog tăng có là rủi ro tăng?

**Gợi ý:** Cần detector precision/recall và scan coverage/version context; chưa kết luận cho tới khi triage.

### N. Exception hết hạn nhưng ticket vẫn marked accepted

**Hỏi:** Workflow?

**Gợi ý:** Trigger re-review/reopen theo policy, giữ original history và owner/next action.

### O. Một ticket đã Verified nhưng 404 error path vẫn trả raw exception

**Hỏi:** Hành động?

**Gợi ý:** Reopen/regression finding, bổ sung negative error-path tests và logs/APM copy review.

### P. High-risk ticket không có dueAt

**Hỏi:** Có thể coi chưa overdue?

**Gợi ý:** Không được bỏ qua; due policy gap phải có owner/escalation. Không tự đặt thời hạn luật định.

## 48. Anti-patterns trong quản trị remediation backlog

| Anti-pattern | Hậu quả | Thay thế |
|---|---|---|
| Done = PR merged | Data plane chưa verify | Runtime readback |
| Closed = fixed | FP/duplicate/risk acceptance trộn | Outcome taxonomy |
| Không có ticket = không có rủi ro | Feed có thể chết | Connector health/unknown |
| Chỉ đếm ticket count | High-risk bị che | Risk tiers/aging/exposure |
| Gán Public để đóng missing label | Sai phân loại | Owner/provenance review |
| Hạ severity để đạt SLO | Metric gaming | Audit reason/approval |
| Reset firstSeen khi reopen | Che exposure age | Immutable timeline |
| Đổi dueAt tùy ý | Báo on-time giả | Policy/ref/approval history |
| Blocked không tính age | Vendor delays biến mất | Total vs active work age |
| Risk acceptance = verified | Residual risk bị xóa khỏi báo cáo | Separate accepted-risk register |
| Parent đóng khi child Pending | Copy chưa xử lý | Parent closure predicate |
| Source DELETE = all erased | Backup/SaaS/DLQ còn | Per-copy outcomes |
| Hold = disposed | Giữ vật lý còn | Held + restore gate |
| Provider Accepted = Verified | Không có actual evidence | Readback/limitations |
| Role Reader cấp raw export | Over-sharing | Action/field ABAC |
| UI mask đủ | Network vẫn có raw | Backend projection |
| Chỉ test happy path | BOLA/error leaks | Negative/positive E2E |
| Dùng raw match làm ticket evidence | Backlog tự rò dữ liệu | Metadata-only evidenceRef |
| Signed evidence URL mãi hạn | Bypass IAM | Authorized detail view |
| Merge mọi alerts bất kể scope | Bỏ sót recipients | Parent/child + copy ledger |
| Split để tăng số closure | Ticket gaming | Canonical issue/flow adjustments |
| Chỉ dùng auto risk score | Critical override bị bỏ | Risk policy + incident trigger |
| Không theo dõi root-cause recurrence | Fix kém bền vững | Reopen/episode history |
| Conflate incident and sprint backlog | Chậm containment | Independent incident process |
| Xóa backup key để đóng | Availability/hold damage | Scoped controls/recovery policy |
| Export source to personal laptop để điều tra | Secondary PII copies | Controlled scoped investigation |
| Dashboard metrics label ticketRef/raw object path | Cardinality/metadata leak | Aggregated series |
| Snapshot thay mà không version | Trends không so được | Metric contract/version |
| Scanner không có quyền nhưng báo 0 findings | False green | Unknown coverage |
| Overdue only by total count | Priorities sai | Risk-weighted/age bands |
| Evidence stale vẫn accepted | Regression không phát hiện | Current policy/retest |
| Vendor có local copy không kiểm soát | Universal erasure claim sai | Recipient tracking + unknown |
| Không có owner khi source orphaned | Issues đứng mãi | Accountable escalation |
| Test data chứa prod credentials | New security incident | Synthetic fixtures |
| Một exception vĩnh viễn | Bypass lâu dài | Timebound scope and review |

## 49. Checklist triển khai và bàn giao Remediation backlog

### 49.1. Phạm vi và chất lượng finding

- [ ] Backlog nhận inventory/classification/DLP/IAM/API/log/backup/vendor/AI/test sources phù hợp.
- [ ] Có authoritative source registry và detector health, kể cả 403/partial/unknown.
- [ ] Finding có canonical ID, category, source/unit/version, severity và observedAt.
- [ ] Data class/purpose/recipient được truy xuất từ trusted sources; Unknown không là Public.
- [ ] Raw matched personal data/secrets không nằm trong ticket/chat/alert.
- [ ] Duplicates và recurrence có canonicalRefs/history, không tự mất affected scope.
- [ ] Evidence scanner có confidence, capability, policyVersion và limitations.

### 49.2. Triage và governance

- [ ] Critical exposure vào incident pathway, không chờ sprint.
- [ ] Có data owner, executor, verifier và escalation cho orphaned assets.
- [ ] Severity, priority, due policy và clock definitions có nguồn approved.
- [ ] High-risk có independent review theo policy.
- [ ] Blocked/vender tasks có owner, next action, review date.
- [ ] Dependencies không có vòng; critical path được ưu tiên.
- [ ] Split/merge không reset firstSeen hoặc cải thiện metric giả.
- [ ] Risk exceptions có authority/scope/expiry/residual-risk report.

### 49.3. Remediation và evidence

- [ ] Root-cause fix và historical copies được theo dõi tách.
- [ ] Positive business behavior vẫn hoạt động sau fix.
- [ ] Negative tests bắt cross-tenant/field/export/PII leaks.
- [ ] Source code merged chỉ là progress, cần deployment + runtime readback.
- [ ] API/event/log payloads không còn forbidden fields trong tested paths.
- [ ] Outbox/DLQ/cache/warehouse/exports/vendor/backups có copy outcomes.
- [ ] Legal hold/retention/restore gate được xem trước destructive action.
- [ ] Accepted/provider-reported khác VERIFIED_DISPOSED.
- [ ] Parent closure xét mandatory child scopes và Unknown limitations.
- [ ] Verification evidence không stale và từ trusted services.
- [ ] Không tuyên bố universal deletion hay absence khi ngoài observation scope.

### 49.4. Metrics và monitoring

- [ ] Active backlog count và risk tier count có stable population.
- [ ] Verified outflow tách FP, duplicate và accepted risk.
- [ ] Reopen, blocked age, overdue, no-owner và exceptions được báo.
- [ ] Backlog flow có audit adjustments cho split/merge/transfers.
- [ ] Có high-risk exposure và time-to-contain/verify theo policy.
- [ ] Missing due dates, missing telemetry và scanner outage không tô xanh.
- [ ] Metrics dùng bounded dimensions, không raw identifiers/paths.
- [ ] Trends annotate changes in detection/source coverage và taxonomy/policy.
- [ ] Dashboards/evidence exports có RBAC/ABAC/tenant/purpose scope.
- [ ] Ticket/event history và verification artifacts có retention riêng.

### 49.5. Khi đóng và theo dõi tái phát

- [ ] Đúng closure type: Verified, FP, Duplicate, Accepted risk hay Escalated.
- [ ] Mọi mandatory acceptance criteria có observed evidence theo scope.
- [ ] Current policy, hold và approved recipient context được áp.
- [ ] Independent verifier đã phê duyệt nếu policy yêu cầu.
- [ ] Ticket retains original firstSeen/reopen and change history.
- [ ] Có recurrence monitor, canary/contract/CI guardrail sau fix.
- [ ] Unknown/Pending/Held được hiển thị trung thực và có owner/next action.
- [ ] Incident đã contain không làm durable backlog tự biến mất.
- [ ] Báo cáo phản ánh đúng nguồn đã quét, phạm vi copy, giới hạn evidence.
- [ ] STEP 4 technical completion không tự được gọi là Content QA hay production acceptance.

---

**Điểm cần ghi nhớ:** **Remediation backlog** là một hệ thống kiểm soát **rủi ro dữ liệu còn tồn tại**, không phải bảng đếm ticket Done. Nó phải kết nối **phát hiện/nguồn bằng chứng → phân loại rủi ro → owner và deadline → containment → sửa root cause → xử lý bản sao → readback → xác minh độc lập → phát hiện tái phát**. Với dữ liệu được phân loại, tối thiểu hóa, masking, DLP, logs, retention, deletion, backup, test và AI/SaaS, trạng thái **Verified chỉ có ý nghĩa trong phạm vi có evidence và applicable controls thật sự đã đáp ứng**. **Accepted risk, Held, Pending và Unknown không phải “đã sửa”**, và backlog có vẻ nhỏ hơn có thể do scanner mất quyền hoặc ticket bị merge, không phải rủi ro giảm. Dashboard cần hiển thị **severity, age, inflow/outflow, blocked dependencies, residual risk, coverage gap và per-copy outcomes**; chính ticket/evidence cũng phải tránh lưu raw PII và secrets. Một chương trình remediation trưởng thành đo **khả năng chặn phơi nhiễm, khắc phục bền vững và chứng minh chính xác** thay vì tối đa hóa số thẻ trạng thái xanh.
