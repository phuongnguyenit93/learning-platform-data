# Review calendar

**Review calendar** trong chương **Governance** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** là lịch quản trị giúp một tổ chức **lập kế hoạch, kích hoạt, giao trách nhiệm, thực hiện, chứng minh và theo dõi kết quả các kỳ rà soát** đối với cách dữ liệu được phân loại, thu thập, sử dụng, chia sẻ, masking, lưu giữ, xóa và sao chép. Một lịch tốt không chỉ là lời mời họp lặp lại; nó là cơ chế bảo đảm mỗi policy, data asset, mục đích xử lý, kiểm soát bảo vệ, bản sao và ngoại lệ **được xem lại đúng thời điểm rủi ro thay đổi**, có người phê duyệt, có bằng chứng và có công việc khắc phục sau đánh giá.

Ngữ cảnh toàn module là: *thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời*. Vì vậy, review calendar phải liên kết **data inventory, sensitivity label, purpose/recipient, field-level controls, retention schedule, disposal, logging/telemetry, backups, test artifacts, third parties và AI pipelines**, thay vì chỉ rà một văn bản “Data Protection Policy” mỗi năm.

Ví dụ giả lập: hệ thống giao hàng có bảng orders, API xem tiến độ, topic DeliveryStatusChanged, warehouse, Redis, support SaaS, dữ liệu lưu trữ DR và RAG support assistant. Lịch mỗi quý yêu cầu data owner xác nhận purpose và nhãn của các trường liên hệ người nhận. Nhưng giữa hai kỳ có một bản nâng cấp API trả thêm supportNote và một vendor mới nhận raw CSV. Nếu bộ máy chỉ dựa vào **đúng ngày họp quý sau**, dữ liệu thừa có thể được chia sẻ hàng tuần mà không ai phát hiện. Review calendar trưởng thành dùng **cả nhịp rà soát định kỳ và sự kiện kích hoạt ngay** cho thay đổi rủi ro.

> **Nguyên tắc:** Một kỳ review chỉ hoàn thành khi **đúng đối tượng, đúng chính sách/phiên bản, đúng người có thẩm quyền, có bằng chứng đủ mới và quyết định có thể kiểm toán**. “Đã gửi lời mời”, “đã có cuộc họp”, “người nhận nhấn Complete”, “scanner không báo lỗi” hoặc “ticket đã đóng” **không tự là proof** dữ liệu được kiểm soát đúng.

Các chu kỳ, chỉ số, field, vai trò và mốc thời gian trong bài là **ví dụ học tập**, không phải lịch bắt buộc hay hạn pháp lý chung. Trong thực tế, yêu cầu từ pháp luật, hợp đồng, records schedule, incident procedure, data subjects' rights, vận hành và nguồn lực phải được cơ quan/owner có thẩm quyền xác định trước. **SPECIAL_NOTE được giao rỗng**, vì vậy bài không giả định yêu cầu bổ sung.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa review calendar, phân biệt **cadence**, **review window**, **due date**, **trigger**, **escalation**, **evidence** và **remediation**.
2. Xác định các đối tượng cần review trong chuỗi **inventory → classification → purpose → access/sharing → lifecycle → monitoring**.
3. Thiết kế chu kỳ theo **risk tier, biến động nội dung, môi trường, yêu cầu có thẩm quyền và mức độ quan sát được**; không áp một tần suất máy móc.
4. Kết hợp **review định kỳ** với **event-driven review** cho schema changes, label overrides, new recipients, retention/hold changes, vendor changes và incident findings.
5. Lập RACI giữa data owner, steward, application/platform owners, security, privacy/records, vendor sponsor và independent verifier.
6. Thiết kế review task có scope, population, snapshotRef, owner, evidence links, decision, due date, status và next review trigger.
7. Phân biệt **review completed**, **control compliant**, **issue accepted with expiry**, **remediation verified** và **unknown/unreviewed**.
8. Thiết kế lịch hằng tuần/tháng/quý/năm minh họa nhưng cho phép **risk-specific override** và quy tắc business calendar/timezone.
9. Xây dữ liệu và ví dụ **YAML, PostgreSQL SQL, JSON, Java/Spring Boot scheduling, Mermaid và Prometheus** theo nguyên tắc ít dữ liệu.
10. Theo dõi **on-time review, overdue, coverage, evidence freshness, open findings, exception expiry, trigger-to-review lag và orphaned owners**.
11. Viết negative/positive tests cho lịch, timezone, idempotency, escalation, owner changes, policy version và quyền truy cập evidence.
12. Áp dụng checklist bàn giao để review dẫn tới **quyết định bảo vệ dữ liệu có thể kiểm chứng**, không chỉ một cuộc họp.

## 2. Review calendar là gì và không phải gì?

**Review calendar** là một phần của governance operating model: nó tạo **review obligations** từ policies/risk, lập lịch, chỉ định ownership, thu thập evidence và ghi nhận outcomes. Các khái niệm liên quan:

| Khái niệm | Câu hỏi | Lưu ý |
|---|---|---|
| Review cadence | Bao lâu phải xem lại? | Theo policy/impact, không tự mặc định |
| Review window | Khoảng nào được thực hiện review? | Có openedAt/dueAt/calendar |
| Review task | Ai phải xác minh gì? | Một data scope có reviewer cụ thể |
| Review trigger | Điều gì làm review phát sinh sớm? | Schema, policy, vendor, incident |
| Evidence snapshot | Bằng chứng thuộc phiên bản/thời điểm nào? | Không tự là evidence hiện hành |
| Decision | Approve, change required, reject, escalate? | Authority + reason |
| Remediation item | Cần sửa gì sau review? | Owner, due, verified closure riêng |
| Risk acceptance | Ngoại lệ được ai chấp thuận và đến khi nào? | Không đồng nghĩa control passed |
| Effective review coverage | Bao nhiêu population được rà soát? | Phải biết denominator |
| Calendar health | Scheduler/notifications có hoạt động? | Không đồng nghĩa data protection pass |

### 2.1. Review khác scan

Scanner có thể phát hiện field phone xuất hiện trong logs; **review** đánh giá phép xử lý có cần thiết/hợp lệ theo purpose, nhãn và policy, quyết định action và owner. Scanner healthy không tự đảm bảo reviewer đã ra quyết định.

### 2.2. Review khác audit

Audit độc lập có thể đánh giá evidence và hiệu quả kiểm soát ở mức khác. Review định kỳ thường là hoạt động của first/second line owners, với audit trail đủ để hỗ trợ audit; không tuyên bố một calendar tự thay thế independent audit.

### 2.3. Review khác remediation

Data owner xác nhận API đang trả dư raw fields = review đã phát hiện issue. Remediation vẫn mở cho tới khi server projection, ACL, logs và copies được xử lý theo acceptance criteria. Không đóng finding chỉ vì review meeting đã kết thúc.

### 2.4. Review không nên chỉ tồn tại trong calendar invite

Lời mời Outlook/Google Calendar không đủ lưu policy version, approved data scope, evidence, decisions, hold dispositions và remediation outcome. Cần **source-of-truth review register**, còn calendar chỉ hỗ trợ nhắc/mời.

## 3. Vì sao cần lịch rà soát quản trị dữ liệu?

Một nhãn Restricted có thể đúng hôm nay nhưng sai sau khi producer thêm schema field, data owner đổi role, customer purpose thay, vendor mở OAuth scope hoặc backup restore dữ liệu từ năm trước. Cần lịch để:

- **Ngăn nhãn lỗi thời**: invalidation khi schema/source/lineage đổi.
- **Chống mục đích trôi**: dữ liệu được dùng cho analytics/AI ngoài purpose ban đầu.
- **Kiểm quyền chia sẻ**: direct grants, public links, external recipients, service accounts.
- **Đánh giá minimization**: form/API/event/log có thu/trả fields thật cần?
- **Giữ retention minh bạch**: schedules, legal hold, deletion windows và restore gates.
- **Bao phủ bản sao**: log sink, CI artifact, warehouse, RAG index, partner download, backup.
- **Duy trì accountability**: mỗi data asset có steward, owner, reviewer, escalation.
- **Giải quyết ngoại lệ**: không có allow-all hoặc exception vĩnh viễn.
- **Hướng cải tiến**: review findings tạo owner/priority/tests thay vì chỉ “ghi nhận”.
- **Bảo vệ bằng chứng**: audit access và retention cho chính review reports.

### 3.1. Rủi ro giữa hai kỳ

Lịch hằng quý có thể bỏ lỡ một public CSV tồn tại vài giờ. Do đó **continuous control monitoring/event-driven triggers** không được thay bằng review cố định.

### 3.2. Reviews quá nhiều gây review fatigue

Nếu mọi field Public được bắt manually approve hằng ngày, người phê duyệt có thể tick bừa. Risk-tier/capability-based cadence và grouping tasks làm review hữu ích hơn, miễn không loại High/Unknown khỏi scope.

### 3.3. Reviews quá ít có thể làm lạc hậu evidence

Nhãn của static documentation có thể ổn định lâu hơn than dynamic API logs. Tần suất nên dựa trên update rate, sensitivity, access exposure, obligation và reliability of automated controls.

## 4. Phạm vi review: đối tượng nào có lịch?

| Nhóm review | Đối tượng | Câu hỏi bắt buộc |
|---|---|---|
| Data inventory | Data source, asset, owner, lineage | Có nguồn/copy mới chưa kiểm kê? |
| Classification | Dataset/field/document labels | Nhãn có đúng, trusted và đủ mới? |
| Data purpose | Process, use case, purpose register | Dữ liệu còn cần cho mục đích duyệt? |
| Collection | Form, SDK, API input | Có thu thêm fields không cần? |
| Processing | Jobs, SQL, feature pipelines | Có đọc/giữ raw dữ liệu dư không? |
| Sharing | API output, exports, recipients | Recipient/action được phép? |
| Access | RBAC/ABAC, direct grants, accounts | Effective access còn phù hợp? |
| Masking/redaction | UI, API, field roles | Raw có rò qua network/log/export? |
| DLP | Policies, detectors, overrides | Rules còn phủ đúng channel? |
| Logging/telemetry | App/gateway/APM/SIEM | Có raw PII/token trong attributes? |
| Copies/backups | Replicas, snapshots, archives | Copy ownership/ACL/retention/restore? |
| Development/test | CI fixtures, debug dumps, previews | Có production data không được phép? |
| Retention | Record families, TTL, hold | Schedule và actual disposition đúng? |
| Deletion/correction | Rights request, tombstones, propagation | Copies có outcome verified/pending/held/unknown? |
| Analytics/AI | Warehouse features, RAG, prompts | Derived label, purpose, ACL, vendor? |
| SaaS/vendor | External app, DPA/contract, region | Người nhận/phạm vi/retention còn duyệt? |
| Security operations | Findings/incidents/exception | Có overdue/reopened/control regression? |
| Monitoring health | Connectors, schema discovery, labels | Dashboard có blind spots? |

### 4.1. Không gộp mọi thứ vào một review task

Một policy classification global có thể review hằng năm, nhưng field-level labels ở data products dynamic có trigger khi schema change; backup restore phải test theo DR program; vendor contract có renewal review riêng. Có thể đặt trong cùng **calendar portfolio**, không cùng một checklist.

### 4.2. C/I/A và nghĩa vụ độc lập

Classification về confidentiality không tự giải quyết data integrity, availability, retention, residency, lawful basis hay contract conditions. Review form nên có applicable dimensions và UNKNOWN khi thiếu thông tin.

### 4.3. Nguồn chưa quan sát vẫn là đối tượng

Một SaaS connector 403 hoặc archived repository chưa scan là gap/unknown, không tự loại khỏi review population để tỷ lệ đạt 100%.

## 5. Đơn vị review và identity

Review task phải có **reviewSubjectRef**, subject type, environment, tenant/business scope, policyRef và version, data owner, review type, due window và unique cycle/trigger reference.

| Độ hạt | Ví dụ | Vì sao cần tách |
|---|---|---|
| Policy | CLASSIFICATION_POLICY_V3 | Approval cho taxonomy/rules |
| System | Order Service prod | Overall ownership/purpose |
| Dataset | orders, customer_support | Label/retention lineage |
| Field/profile | recipientPhone on status API | Field-level exposure |
| Copy | Backup v42, exported CSV | Distinct access/disposition |
| Flow/edge | Source → partner webhook | Recipient/purpose agreement |
| Control | READ_RAW authorization | Effective access review |
| SaaS tenant | Helpdesk app + OAuth scopes | External copies/permissions |
| Request cohort | Rights-request batch | Statutory/contract clock riêng |
| Exception | Scoped public export waiver | Expiry/reapproval |
| Change event | Schema v5 introduces rawNote | Immediate triggered review |

### 5.1. Không đồng nhất logical asset với physical copy

Một dataset có label nhưng 5 copies nằm ở region/vendors khác nhau. Dataset-level review có thể là một task; copy lifecycle review cần 5 scopes nếu mỗi copy có retention/ACL khác.

### 5.2. Versioned identity tránh review nhầm

Một API endpoint v1/v2 có fields khác. Review v2 không tự xác minh v1 hay cached responses. SubjectRef và schemaVersion giúp biết evidence áp cho cái gì.

### 5.3. Không để raw data trong review identifier

Không dùng customerEmail, phone, payment token hoặc object path chứa PII làm calendar title, event ID, metric label hoặc ticketRef. Dùng opaque IDs và controlled mapping ở catalog.

## 6. Cadence: nhịp rà soát theo risk, volatility và obligations

Không có một chu kỳ chung áp được cho mọi chủ đề. Một model minh họa:

| Risk/change pattern | Đặc điểm | Cách review gợi ý |
|---|---|---|
| High impact, exposed, rapidly changing | Public-facing API, sensitive exports | On-change triggers + frequent evidence checks |
| High impact, relatively static | Credentials/regulated archives, backup controls | Review khi thay policy/access/restore và periodic assurance |
| Medium impact, routine changes | Internal data products | Scheduled sampling + on-schema-change |
| Low impact, stable content | Static approved documentation | Longer periodic cadence + exception triggers |
| Unknown or unscannable | Vendor/file formats không quan sát được | Owner review + compensating controls + escalation |
| Legal/contract-controlled deadline | Rights requests, hold/retention | Hạn theo nguồn thẩm quyền, không tự chọn |
| External contract renewal | SaaS/DPA, subprocessors | Trước renewal và khi recipient change |
| Incident/regression | Data exposure, label downgrade | Event-triggered immediate triage |

### 6.1. Calendar policy phải nêu “theo điều kiện nào?”

Một policy có thể định nghĩa cadence=quarterly cho source ổn định, nhưng “new external recipient” trigger review ngay. Quy tắc effective next review nên lấy **mốc sớm phù hợp** giữa periodic due và activated trigger due theo severity/authority.

### 6.2. Frequency không thay risk management

Kiểm mỗi ngày vẫn có thể sai nếu reviewer không xem actual ACLs/fields và chỉ tick “No change”. Chất lượng evidence và completion gates quan trọng ngang nhịp.

### 6.3. Tự động hóa để giảm thao tác, không tự phê duyệt

Scanner có thể chuẩn bị evidence snapshot, diff, population và gợi ý findings; **human/authorized policy engine** mới ra quyết định theo governance. Auto-close khi “no alerts” có thể che blind spot.

## 7. Periodic vs event-driven vs continuous assurance

Ba cơ chế bổ sung nhau:

| Cơ chế | Ví dụ | Vai trò |
|---|---|---|
| **Periodic review** | Data owner xác nhận nhãn và purpose theo kỳ | Tái khẳng định governance |
| **Event-driven review** | Schema thêm field; vendor đổi subprocessor | Xử lý thay đổi giữa kỳ |
| **Continuous assurance** | Monitor raw logs, public links, runtime auth | Phát hiện điều kiện đang sai |
| **Incident response** | Public Restricted object/active secret leak | Contain ngay, không chờ review window |
| **Exception expiry review** | Waiver sắp hết hạn | Không biến exemption thành vĩnh viễn |
| **Post-change verification** | Sau migrate label/access/retention | Kiểm kết quả data plane |

### 7.1. Không xem periodic review là đủ cho Critical

Nếu scanner báo Restricted data public, trigger incident review theo authority ngay. Recurring meeting có thể dùng cho root-cause learning, không thay containment.

### 7.2. Event-driven cần idempotency

Một schema change phát nhiều events không nên tạo hàng trăm reviews giống nhau. Khóa theo subjectRef + policyVersion + triggerType + eventEpisodeRef trong một cửa sổ phù hợp; vẫn giữ log occurrence.

### 7.3. Events có thể bị mất

Webhook delivery/queue có thể drop, cloud audit disabled, vendor không publish thay đổi. Kết hợp **periodic reconciliation** và source-health alerts, không hứa mọi change event đều đến.

## 8. Vai trò và RACI trong review calendar

| Vai trò | Trách nhiệm chính | Hạn chế |
|---|---|---|
| Accountable data owner | Approve purpose, classification, recipient context | Không tự xóa record khỏi production khi thiếu authority |
| Data steward | Chuẩn bị catalog, label lineage và review set | Không tự hạ nhãn Restricted ngoài authority |
| Application owner | Xác minh API/DB/event/log paths và sửa kỹ thuật | Không tự tuyên bố sharing purpose hợp lệ |
| IAM/platform owner | Grants/ABAC/effective access, backups, KMS | Không tự quyết legal hold |
| Security reviewer | Risk, DLP, incident/control evidence | Không đòi giữ raw evidence vô hạn |
| Privacy/records/legal (khi áp dụng) | Retention, hold, rights request, obligation | Không tự tạo app grants |
| Vendor sponsor | External recipient, contract, copy follow-up | Vendor “Accepted” không là verified deleted |
| QA/independent verifier | Kiểm acceptance và readback | Không tự đổi requirement để pass |
| Governance coordinator | Portfolio calendar, scheduling, escalation và metrics | Không được biến meeting completion thành policy approval |
| Auditor | Scoped evidence review độc lập | Không sửa outcome/history |

### 8.1. Một task cần accountable owner và reviewer

Task người nhận không rõ có thể bị bỏ quên qua organizational change. Resolve owner từ authoritative inventory và đặt backup/escalation group theo policy.

### 8.2. Separation of duties theo rủi ro

Với high-risk label downgrade, external raw sharing hoặc hold change, người đề xuất có thể cần independent approver. Developer tự merge code rồi tự đánh review “Approved” không đủ nếu policy yêu cầu phân vai.

### 8.3. Vendor không thay accountable sponsor nội bộ

Nếu provider chưa phản hồi deletion/retention review, internal sponsor vẫn phải theo dõi, báo Pending/Unknown và escalation. Không để task bị “closed vì phụ thuộc bên ngoài”.

## 9. Review lifecycle và state machine

Một review có thể đi qua:

~~~mermaid
flowchart TD
    A["REVIEW_DUE / EVENT_TRIGGERED"] --> B["SCOPE_AND_OWNER_CONFIRMED"]
    B --> C["EVIDENCE_COLLECTING"]
    C --> D{"Evidence complete and current?"}
    D -->|No| E["BLOCKED_OR_PARTIAL"]
    E --> F["Escalate gap, owner and next action"]
    F --> C
    D -->|Yes| G["IN_REVIEW"]
    G --> H{"Decision"}
    H -->|Control matches policy| I["APPROVED_WITH_EVIDENCE"]
    H -->|Gap detected| J["REMEDIATION_REQUIRED"]
    H -->|Exception request| K["EXCEPTION_REVIEW"]
    K --> L["APPROVED_EXPIRING_EXCEPTION or REJECTED"]
    J --> M["Issue owner + due + verify gate"]
    M --> N["FOLLOW_UP_REVIEW"]
    N --> G
    I --> O["CYCLE_COMPLETED + NEXT_REVIEW_SCHEDULED"]
    L --> O
~~~

### 9.1. Review status và control status khác nhau

Một cycle có thể COMPLETE với finding OPEN, nếu reviewer đã ra quyết định và tạo remediation có owner/next action; **không** báo underlying control “compliant”. “Completed with findings” và “Approved compliant” là outcomes khác.

### 9.2. Có evidence nhưng stale vẫn không pass

Một screenshot policy từ năm cũ không chứng minh IAM hiện tại, logging SDK mới hoặc OAuth scope sau update. Evidence phải có source, time, tested scope, applicable policyVersion và freshness.

### 9.3. Review có thể không chờ issue xử lý xong

Nếu cycle đã đánh giá và ghi action chính xác, trạng thái REVIEW_COMPLETE_WITH_ACTIONS có thể hợp lệ; remediation được theo dõi bằng lifecycle riêng. Nếu policy đòi post-fix verification, mở follow-up task, không xóa finding.

### 9.4. Review due không tự bằng overdue

OPEN/IN_REVIEW trong review window còn thời gian khác OVERDUE khi qua effectiveDueAt. Calendar phải xử lý business day rules và approved extension history nếu cần.

## 10. Review task: dữ liệu tối thiểu bắt buộc

Một review task có thể được tạo bởi lịch tuần/tháng/quý, asset registration, policy change hoặc finding; nó phải đủ cụ thể để reviewer biết cần kiểm gì và để auditor tái lập kết luận.

| Field | Ví dụ | Ý nghĩa |
|---|---|---|
| reviewTaskRef | REV-2026-EXAMPLE-042 | Opaque identity |
| reviewType | FIELD_LABEL_AND_PURPOSE | Khía cạnh được xét |
| subjectRef / subjectVersion | DATASET-ORDERS-V3 | Exact review subject |
| tenant/businessScopeRef | BUSINESS-UNIT-SCOPE | Ranh giới quyền |
| environment | production | Tránh lẫn staging |
| schedulePolicyRef | REVIEW-CALENDAR-V3 | Cadence/trigger source |
| triggerRef / triggerType | SCHEMA-CHANGE-EVT-17 | Vì sao phát sinh |
| openedAt / dueAt | ISO timestamp | Review window |
| lastCompletedAt | timestamp hoặc NULL | Lịch sử |
| accountableOwnerRef | data owner role | Owner chịu trách nhiệm |
| assignedReviewerRef | assigned steward | Người xử lý |
| independentApproverRef | security reviewer | Phân vai theo risk |
| classification / riskTier | Restricted / High | Ưu tiên |
| purposeRef / recipientRef | VIEW_DELIVERY / CUSTOMER | Necessary scope |
| evidencePlanRef | PLAN-REV-42 | Những facts phải kiểm |
| evidenceRefs | Controlled references | Không chứa raw data |
| policyVersionRef | TAXONOMY-V5 | Tính so sánh |
| decision / state | ACTION_REQUIRED / COMPLETE | Outcome rõ |
| findingRefs | FND-321 | Remediation links |
| exceptionRef / holdRef | khi áp dụng | Không tự compliant |
| nextReviewAt / nextTrigger | timestamp / event list | Renewal |
| calendarTimezone | Asia/Ho_Chi_Minh | Presentation/recurrence |
| auditEventRef | eventRef | Accountability |

### 10.1. Không lưu raw identifiers vào review calendar

Không tạo title kiểu “Review số CMND 123…” hay attendee description chứa customer data. Dùng subjectRef an toàn và link đến catalog có authorization; calendar invite chỉ nên là metadata đã kiểm soát.

### 10.2. Task không phải một câu hỏi Yes/No

Một reviewer cần checklist context-specific, actual evidence/ref, limits, classification decision, finding category, approver và remediation route. “No changes” phải được chứng minh bằng scoped diff và source health, không là tick box trống.

### 10.3. Đa tenant và delegated reviewers

Một steward được xem portfolio chung không tự được mở raw evidence tenant khác. Resolve scope theo verified identity; assignment không vượt access to controlled details.

## 11. Quy tắc chọn ngày đến hạn và cửa sổ review

Một review event có thể xuất phát từ periodic rule hoặc trigger event. Định nghĩa:

- **period anchor**: last approved completion, fixed calendar boundary hoặc effective date của policy.
- **window opens at**: mốc có thể bắt đầu review và lấy evidence.
- **effective due at**: hạn được approved owner/policy tính theo calendar/timezone.
- **escalation at**: ngưỡng nhắc/route review cấp trên, có thể trước hoặc sau due theo tier.
- **max evidence age**: độ mới của bằng chứng, độc lập từ thời điểm task được tạo.
- **trigger effective date**: mốc event được quan sát/confirmed, có thể khác occurredAt.
- **exception expiry**: mốc waiver phải rà lại, thường không tự tạo gia hạn.

### 11.1. Fixed cadence vs completion-based

Nếu policy review hàng quý theo ngày cố định, hoàn thành review trễ vào tháng tiếp không nên tự đẩy lịch quý sau vô hạn. Nếu policy tính “mỗi 90 ngày từ verified completion”, cần khai rõ; hai lịch không giống nhau.

### 11.2. Calendar day và business day khác nhau

Một window có 5 **calendar days** không tương đương 5 **working days**. Lễ, cuối tuần, timezone, DST trong phạm vi địa lý và approved business calendar phải được tính khi policy chỉ định. Không hardcode Việt Nam có/không holiday nào nếu source calendar chưa được quản trị.

### 11.3. Store timestamps theo UTC/Instant

Lưu occurredAt/openedAt/dueAt như UTC instants hoặc offset-aware; lưu timezone ID riêng cho recurrence và hiển thị. Khi user thay múi giờ, không làm due instant thay đổi trừ policy yêu cầu.

### 11.4. Tránh double execution ở ranh giới ngày

Một scheduler chạy 23:59 và 00:01, DST change hoặc retry ở queue có thể tạo duplicate task. Dùng deterministic schedule key + unique constraints + idempotent insert/upsert.

### 11.5. Overdue không đồng nghĩa chưa có evidence

Task có thể được collect evidence nhưng chưa được reviewer/approver quyết định; trạng thái OVERDUE vẫn đúng khi quá effectiveDueAt. Ngược lại đủ evidence không tự APPROVED.

## 12. Tạo calendar portfolio hằng tuần, tháng, quý, năm — ví dụ

Bảng sau **minh họa cách phân tầng**, không là cadence bắt buộc:

| Tần suất gợi ý | Review portfolio | Triggers phá lịch |
|---|---|---|
| Hằng ngày/near-real-time | Critical data exposure alerts, connector health, exception expiries gần hạn | Public link, credential, incident |
| Hằng tuần | High-risk open findings/overdue, new data source registrations, API field drifts | New restricted field, API error leakage |
| Hằng tháng | Privileged access review theo applicable systems, DLP false-negative QA, log minimization spot-check | New IAM grant, APM SDK change |
| Hằng quý | Data owner classification/purpose, external recipient, sensitive field profile, nonprod/CI data copies | Schema/purpose/vendor change |
| Nửa năm | Data map completeness, backup restore policy/test evidence, high-impact AI data flows | DR change, model training dataset change |
| Hằng năm | Taxonomy, global minimization policies, records schedule, vendor inventory/contract renewal alignment | Law/contract/policy change |
| Theo sự kiện | Incident/exception/deletion/hold/restore/vendor/schema trigger | Khi bất kỳ điều kiện xảy ra |

### 12.1. Đọc bảng đúng cách

“Quarterly” là minh họa của governance program giả định, không có nghĩa Restricted data luôn được chờ tới quý mới. Nếu risk cần review nhanh hơn, hoặc legal/contract có lịch khác, dùng requirement cụ thể.

### 12.2. Lịch review khác lịch thi hành retention job

Một deletion job có thể chạy hằng ngày, nhưng governance review việc job tuân thủ schedule theo cadence khác. Nếu job fails và dữ liệu quá hạn còn, incident/finding được trigger ngay, không đợi audit lịch.

### 12.3. Buffer cho dependencies

Vendor cần 30 ngày cung cấp access report? Lên lịch yêu cầu evidence trước due review, có follow-up và escalation; không đặt ngày họp trùng ngày vendor mới gửi dữ liệu và tự gọi compliant.

## 13. Review data inventory và data map

Review inventory gồm **planned/known sources, owner, environment, regions, sensitive classes, data flows, vendors, copies, retention schedules và scan capability**.

### 13.1. Checklist

- Source đã đăng ký có còn hoạt động, owner còn đúng?
- Có new cloud accounts/buckets/SaaS OAuth integrations, local exports, nonprod data?
- Dòng chảy producer→consumer có thêm recipients hoặc derived outputs?
- Có tables/columns/JSON paths mới, schema versions, topics và DLQs?
- Catalog có physical copies, backups, warehouse, test fixtures và AI indexes?
- Connector scans đầy đủ hay chỉ metadata/partial?
- Unreachable sources/403/vendor API limitations đã có owner?
- Xóa/decommission source có còn retained copies không?

### 13.2. Snapshot denominator

Khi review coverage, denominator phải lấy từ **authoritative planned scope**, không chỉ successful scanner results. Một nguồn bị mất quyền scan không tự biến mất khỏi review population.

### 13.3. Unknown không thành Public

Nếu phát hiện bucket không owner/label và không đọc content được, đưa vào Unknown/partial review với next action, không đánh Public để hoàn tất calendar.

### 13.4. Kết quả review

Có thể quyết: INVENTORY_VERIFIED_WITHIN_SCOPE, INVENTORY_GAP_REMEDIATION, SOURCE_NOT_IN_SCOPE_APPROVED hoặc NEEDS_AUTHORITY_REVIEW. Mỗi kết quả cần evidence và scope; không viết “tất cả data được biết” khi vẫn còn shadow apps ngoài khả năng quan sát.

## 14. Review nhãn phân loại và quy tắc kế thừa

Một classification review cần trả lời **nhãn hiện còn đúng không, ai xác minh và bằng chứng có đủ mới so với thay đổi source/content không**.

### 14.1. Trạng thái nhãn cần phân biệt

- DIRECT_VERIFIED: owner/approved rule xác minh field/source.
- INHERITED_VALID: propagation có trusted parent/rule/version.
- AUTO_PROPOSED: detector/ML đề nghị, chưa được approval nếu yêu cầu.
- STALE: source/policy/schema thay sau verification.
- CONFLICTED: source và sink labels không nhất quán.
- UNKNOWN/UNSCANNABLE: chưa có nội dung/provenance tin cậy.
- EXEMPT_APPROVED: ngoại lệ có scope/expiry, không coi verified.

### 14.2. Thay schema làm invalidation review

Một table đã Confidential nhưng vừa thêm supportNote không tự chứng minh field mới Confidential hoặc Public. Trigger field-level review, policy purpose/retention và downstream API/event projection.

### 14.3. Nhãn inherited không tự là content scan

Folder Restricted có thể gắn cho files con; nhưng copy sang object storage, CSV export, RAG chunks có thể mất tags. Rà propagation và conservative controls; không báo full field coverage từ một label ở parent.

### 14.4. Declassification cần authority

Nếu Restricted → Internal/Public, reviewer cần reason, applicable transformation evidence, owner approval và independent review khi policy yêu cầu. Không tự dùng detector no-match để hạ label.

### 14.5. C/I/A và obligation metadata

Nếu Confidentiality đã duyệt nhưng Integrity/Availability hoặc hold/retention/purpose còn Unknown, review outcome phải ghi thiếu chiều nào; không gọi “classification complete” theo mọi tiêu chuẩn.

## 15. Review mục đích xử lý và data minimization

Đối với mỗi data product/use case, data owner xác nhận **mục đích**, actor, allowed action, necessary fields, collection method, transformations, recipients và retention.

### 15.1. Khi nào purpose review cần diễn ra?

- Tính năng mới thu ngày sinh, sức khỏe hoặc location.
- Một dataset vận hành được dùng cho BI/marketing/AI training.
- Công cụ support thêm auto-logging request/response.
- Partner mới nhận event/topic/export.
- Retention period hoặc legal/contract basis thay.
- Thay đối tượng user/tenant access hoặc role READ_RAW/EXPORT.

### 15.2. Tránh kiểm "all fields" quá trừu tượng

Gắn purpose vào endpoint/action, query projection, event schema, log attribute allowlist và data recipient. Một phone có thể cần cho courier task nhưng dư với customer status API.

### 15.3. Kiểm cả input và output

Frontend không hiển thị phone không chứng minh server không thu; DTO mới bỏ raw field khỏi JSON output không bảo đảm repository đã ngừng SELECT *. Review nên có boundary matrix: client input, DB read, API response, event egress, telemetry và copies.

### 15.4. Necessary-field completeness

Review loại data dư cũng phải bảo vệ Integrity/Availability: không xóa currencyCode, status hoặc audit category nếu làm sai nghiệp vụ/bảo mật. Kết quả tốt là **đúng fields cần, không dư, đúng scope**, không phải giảm field count bằng mọi giá.

### 15.5. Tách measures

Có thể đo số fields giảm, current excess, classification coverage, raw-field exposure, record/copy disposition và necessary-field completeness. Không gọi tất cả là một "privacy score".

## 16. Review access, ABAC, masking và exports

### 16.1. Effective access chứ không chỉ policy text

Có thể có RBAC group memberships, resource ACL, OAuth grants, signed links, direct IAM trust, service accounts, third-party local roles. Review phải xác minh **effective rights** theo actor/resource/action, không chỉ đọc một đoạn IaC.

### 16.2. Field-level actions cần tách

READ_MASKED, REVEAL_RAW, COPY_RAW, EXPORT, UPDATE, DELETE là quyền khác nhau. Một support role có thể xem masked phone nhưng không được raw bulk export; calendar phải rà sensitive actions.

### 16.3. UI masking không đủ

Review actual network responses, caches, browser preview, print/PDF/download, clipboard, search suggestions, GraphQL nested fields, error paths; CSS blur/hidden fields không làm raw data biến mất khỏi client.

### 16.4. Positive/negative tests

Một review effective access cần test denial của actor không có quyền **và** business use case đúng quyền vẫn chạy. Không để “deny all” thành thành tích bảo vệ dữ liệu mà phá operational requirements.

### 16.5. Mức độ đủ của evidence

Một negative test user A bị 403 tại resource R trong context C chỉ chứng minh C, không đảm bảo mọi role, signed URL và external downloads đều đã chặn. Ghi tested contexts, unknown paths và controls cần rà thêm.

## 17. Review chia sẻ nội bộ, SaaS và third-party processors

Review đối tượng nhận dữ liệu là một trong những phần dễ bị bỏ sót vì quyền và copies nằm ngoài database gốc.

### 17.1. Data flow review

Data owner xác định source class, purpose, data minimization, recipient, field allowlist, output representation, region, contract/processor terms, retention và onward transfers, theo chính sách có thẩm quyền.

### 17.2. Sự kiện trigger bắt buộc xét

- New vendor hoặc subprocessor.
- OAuth scope tăng; sharing link chuyển public.
- Thay tenant/region/location xử lý.
- New export template, event consumer hoặc partner webhook.
- DLP override/exception cho raw fields.
- Data sharing contract, purpose hoặc consent/legal basis liên quan thay.

### 17.3. Bản sao đã tải khác future access

Revoke link chặn lần tải tiếp theo, nhưng CSV đã được tải ở vendor có thể còn. Review copy ledger, recipient reports và evidence; **Accepted** hoặc email “đã ghi nhận” không là VERIFIED_DISPOSED.

### 17.4. Không kết luận vendor không có dữ liệu vì API không expose

Vendor thiếu audit/export/delete API là coverage gap. Ghi Unknown, internal sponsor, mitigations và next review/escalation; không xóa source khỏi denominator.

## 18. Review retention, legal hold và deletion

Review retention khác execution schedule. Governance calendar phải nối approved retention schedule với actual disposition status, hold logic và copies.

### 18.1. Những gì cần rà

- Mỗi record family có owner/purpose/scheduleRef và lawful/contract context phù hợp?
- TTL jobs đang chạy, có failed batches, skipped archives hoặc missing keys?
- Hold scopes có validity/approver/expiry review không?
- Data subject requests hoặc corrections đang Pending/Overdue?
- Source delete có propagate sang Redis, search, analytics, event/DLQ và vendor?
- Backup immutable có approved retention/access/restore restrictions?
- Restore/replay đã áp current deletion tombstones trước khi serve?

### 18.2. Phân biệt statuses per copy

VERIFIED_DISPOSED, VERIFIED_RESTRICTED, PENDING, FAILED, HELD, UNKNOWN và NOT_APPLICABLE_APPROVED. HELD là một disposition constraint có approval, không phải physical deletion; UNKNOWN không là verified.

### 18.3. Không xóa dữ liệu trái hold để hoàn tất calendar

Xóa backup key hoặc phá immutable archive có thể vi phạm hold hoặc Availability objectives. Chọn scoped control và evidence phù hợp, schedule disposition sau hold release.

### 18.4. Mỗi quyền yêu cầu có clock riêng

Rights request hoặc statutory deadline phải lấy từ nguồn luật/chính sách áp dụng, không tự dùng lịch quý. Kỳ review portfolio không được trì hoãn action có hạn cụ thể.

## 19. Review logging, test data, AI và backups

### 19.1. Logging/telemetry

Xác minh application/gateway/APM/SIEM không capture raw request body, Authorization header, SQL bind values, support notes, personal IDs hoặc prompts ngoài mục đích. Canary/test synthetic và structured field allowlist giúp tìm regressions. Một log stream gắn Internal không chứng minh không có token.

### 19.2. CI/test/developer copies

Test fixture, screenshots, heap dumps, build artifacts, local data exports, preview environments và remote dev workspaces có inventory/owner/expiry phù hợp? Nếu đã dùng production-like data, cần provenance/minimization, de-identification review, access và cleanup.

### 19.3. Backup/DR

Review labels, access, KMS role, backup immutability, snapshot retention, restore testing và replay of deleted records. Không yêu cầu destructive operations trực tiếp trên production chỉ để tạo evidence; dùng isolated restore test theo policy.

### 19.4. AI/RAG và derived data

RAG chunks/embeddings, model prompts, tool outputs, inference logs và training data có source lineage, current ACL, purpose, recipient, retention và derived-label review? Prompt nói “đừng lộ PII” không thay tool authorization. Xóa training CSV không chứng minh model đã unlearned.

### 19.5. Review calendar của các công cụ giám sát

Chính DLP/content classifiers, OCR/NER, schema scanners, catalog connectors và telemetry exporters cần version/coverage/precision/recall/health review. Không có alerts khi scanner chết **không** chứng minh an toàn.

## 20. Bộ evidence chuẩn cho một kỳ review

Một calendar invite là thông báo; **review evidence package** mới là cơ sở để đánh giá. Gói evidence cần tối thiểu đủ để tái lập kết quả, không phải sao nguyên PII vào ticket.

| Nhóm evidence | Ví dụ metadata an toàn | Kiểm soát |
|---|---|---|
| Identity & scope | taskRef, subjectRef, sourceVersion, tenantScope | RBAC/ABAC tới catalog |
| Policy context | taxonomyRef, purposeRef, retentionRuleRef | Registry current version |
| Scan health | connectorRef, scanMode, watermark, status | Unreachable/partial riêng |
| Data class | label state, provenance, reviewedAt | Trusted source/reviewer |
| Field minimization | approved allowlist, schema diff counts | Actual API/SQL contracts |
| Effective access | tested actor/action, pass/deny, ACLRef | No raw credentials |
| DLP/sharing | ruleVersion, recipient scope, decision counts | No matched value |
| Lifecycle | copyRef, holdRef, disposition outcome | Actual readback when possible |
| AI/analytics | source labels, transformation/ACLRef | Inference/purpose checks |
| Decision | approverRef, decisionCode, reason, occurredAt | Immutable audit trail |
| Follow-up | findingRef, remediation owner, duePolicyRef | Independent verification |

### 20.1. Evidence mới không đồng nghĩa đầy đủ

Một scanner chạy hôm nay nhưng chỉ kiểm metadata không đủ xác minh toàn PDF encrypted; một API contract pass nhưng error response chưa test vẫn partial. Lưu **capability và known limitations**.

### 20.2. Không copy raw datasets để “đủ hồ sơ”

Một review thường chỉ cần report field categories/counters, ref tới source được kiểm quyền và synthetic test evidence. Nếu forensic access tới raw data thật cần, phải có scope/authority, audit, retention và cleanup riêng.

### 20.3. Không dùng evidence quá cũ

Nếu snapshot được scan trước khi source schema v6 ra mắt, review task cho v6 không thể dùng kết luận từ v5. Dùng sourceVersion, policyVersion, lastScanAt và invalidation triggers.

### 20.4. Kết quả đánh giá có độ bất định

Decision có thể là APPROVED_WITHIN_VERIFIED_SCOPE, ACTION_REQUIRED, INSUFFICIENT_EVIDENCE hoặc EXCEPTION_REQUESTED. Tránh chữ “COMPLIANT” không kèm phạm vi khi data flows/recipients chưa được kiểm.

## 21. Quyết định review và tiêu chí hoàn tất

Một mẫu tiêu chí hoàn tất:

1. **Subject in scope:** review đúng source/field/flow/version/environment/recipient.
2. **Owner authority:** reviewer được giao, có approval phù hợp policy.
3. **Fresh evidence:** data/control snapshots đủ mới so với event source thay đổi.
4. **Reviewed population:** không drop Unknown/partial/failed connectors.
5. **Decision recorded:** approved / remediation / exception / defer with reason.
6. **Findings linked:** những vấn đề được ghi vào remediation backlog với priority, owner, dueRef, verification criteria.
7. **Exceptions isolated:** accepted risk có justification/scope/expiry, không gọi verified fix.
8. **Audit history preserved:** actor, time, rule/policy, evidence refs, changes.
9. **Next review scheduled:** periodic due và event-driven triggers được duy trì.
10. **No raw evidence leaks:** review record không chứa sensitive matched strings.

### 21.1. Cycle-complete with findings

Một review cycle có thể “COMPLETED_WITH_ACTIONS” khi người có thẩm quyền đã đánh giá và giao công việc, **nhưng control vẫn FAIL/OPEN_FINDING**. Dashboard phải tách tỷ lệ completed reviews với tỷ lệ controls passed/remediations verified.

### 21.2. Deferral không phải approval

Nếu reviewer thiếu evidence vì SaaS API outage, task có thể BLOCKED/DEFERRED_BY_APPROVED_PROCESS cùng owner và next action; nó không nên được tính vào verified-review numerator.

### 21.3. Automated no-change có điều kiện

Đối với review low-risk có policy chấp nhận automated attestation, phải có full source health, stable policy/version và evidence current; nếu một precondition fail, escalate to human review. Không auto-close high-risk chỉ vì zero DLP alerts.

## 22. Ngoại lệ, accepted risk và review calendar

Ngoại lệ cho phân loại hoặc xử lý dữ liệu là một đối tượng phải **có lịch hết hạn, review trigger và quyền phê duyệt**.

### 22.1. Trường bắt buộc của exception

exceptionRef, applicable policyRef, affected field/asset/recipient scope, justification, residual risk, compensating controls, approverRef, approvedAt, expiresAt, nextReviewAt, renewal constraints và remediation option.

### 22.2. Không đồng nhất exemption với data classification

Nếu một bucket không được scan vì vendor hạn chế, việc có approved exception không làm nội dung trong bucket Public hay verified. Review outcome phải ghi coverage limitation và mitigations.

### 22.3. Before-expiry reminders

Một lịch tốt có reminders trước expiresAt, owner review và escalation nếu overdue. Sau expiry, exception không tự tiếp tục hiệu lực; policy phải chỉ rõ xử lý access/action hoặc review escalation.

### 22.4. Renewal có điều kiện

Một exception có thể được gia hạn theo authority nếu lawful/contractual framework cho phép; phải đánh giá lại risk, copies, controls và source evidence. Không clone ticket rồi đặt một expiresAt xa vô hạn.

### 22.5. Hold không phải exception to leak

Legal hold có thể yêu cầu giữ dữ liệu, nhưng **không** cấp quyền chia sẻ raw data cho mọi người. Review vẫn kiểm access restrictions, restore gates và disposition khi hold release.

## 23. Policy governance: review quy tắc, không chỉ reviews trên assets

Review calendar cần bao gồm việc rà các **quy tắc sinh ra reviews**, để ngăn lịch lỗi thời khi risk landscape đổi.

### 23.1. Những policy cần xem phiên bản

- Taxonomy cho sensitivity và C/I/A.
- Quy tắc label inheritance/override.
- Field-level minimization, masking, output profiles.
- DLP matching/confidence/override workflow.
- Data sharing/third-party recipient approvals.
- Access control PDP/PEP attributes và auth design.
- Retention/disposition schedules, legal holds, deletion/restore.
- Logging, telemetry, security audit event allowlists.
- Backup/DR and test-data policy.
- AI training/retrieval/provider/derived data policy.
- Evidence retention and incident response.
- Review calendar cadence, scope/exception rules.

### 23.2. Taxonomy đổi phải mở ảnh hưởng downstream

Ví dụ label Internal đổi ý nghĩa hoặc regulated category mới được thêm. Data owner cần reclassify affected assets/fields, kiểm DLP/ABAC/masking/retention mappings và chia sẻ. Không chờ annual cycle nếu policy change hiệu lực ngay.

### 23.3. Controlled change and version pinning

Review task lưu policyVersion đang dùng và evaluator version, để có thể giải thích vì sao decision năm trước khác decision hiện nay. Khi requirement thay, trigger re-review hoặc invalidate evidence theo impact.

### 23.4. Reviewer guideline/version cũng là control

Một checklist thay item nhưng hệ thống vẫn gửi template cũ có thể khiến reviewer bỏ qua external export. Theo dõi checklistVersion, training/acknowledgment và regression tests khi update.

## 24. Liên kết remediation backlog và review calendar

Một review finding thường cần xử lý qua workflow độc lập:

~~~mermaid
flowchart LR
    A["Review task"] --> B{"Finding?"}
    B -->|No| C["Decision + next periodic/event trigger"]
    B -->|Yes| D["Canonical remediation finding"]
    D --> E["Severity and accountable owner"]
    E --> F["Contain if active exposure"]
    F --> G["Source fix and historical copy scope"]
    G --> H["Runtime verification and independent review"]
    H --> I{"Acceptance criteria passed?"}
    I -->|No| E
    I -->|Yes| J["Verified remediation"]
    J --> K["Review recurrence and next cycle"]
    C --> K
~~~

### 24.1. Calendar action ≠ remediation done

Review completedAt có thể trước remediation verifiedAt. Tính hai metrics riêng; nếu issue Critical đã contain nhưng chưa xử lý partner copy, incident/remediation status vẫn phải phản ánh residual risk.

### 24.2. One-to-many mapping

Một review của dataset có thể phát hiện API excessive fields, APM raw logging và backup stale label: ba remediation tasks với các owners khác nhau; task review có thể complete with actions, không mất linkage.

### 24.3. Recurrence liên kết review mới

Nếu một field Restricted bị reintroduced sau khi DTO đã sửa, tạo triggered review/recurrence finding, giữ prior firstSeen/remediation history, không đặt một review như lần đầu rồi reset tuổi rủi ro.

### 24.4. High-impact work không chờ cycle meeting

Một leak đang diễn ra trigger incident theo policy ngay, dù task review kỳ sau mới đến hạn. Lịch được bổ sung bởi continuous alerting và on-call process.

## 25. Tổng quan mô hình lịch bằng sơ đồ

~~~mermaid
flowchart TD
    P["Approved schedule policies"] --> S["Periodic review planner"]
    T["Schema/purpose/recipient/incident events"] --> E["Event-driven trigger engine"]
    I["Data inventory and ownership registry"] --> S
    I --> E
    S --> Q["Durable review queue"]
    E --> Q
    Q --> R["Scope + owner resolution"]
    R --> X["Evidence plan and current snapshot"]
    X --> H{"Evidence sufficiently current?"}
    H -->|No| G["Coverage gap / blocker"]
    G --> Q
    H -->|Yes| A["Authorized reviewer and decision"]
    A --> D["Immutable decision record"]
    A --> F["Remediation or exception"]
    D --> N["Next review and reminders"]
    F --> N
    N --> S
    N --> E
    Q --> M["Health, overdue, coverage metrics"]
~~~

### 25.1. Source of truth và notification channels

Review queue/database là nguồn trạng thái chính. Email, calendar invites, chat reminders và dashboards chỉ là projections; không coi sự kiện calendar được xóa là review đã cancel hoặc completed.

### 25.2. Reconciliation với inventory

Nếu một data asset mới được tạo nhưng không có review task, scheduler cần kiểm inventory→expected obligations so với actual queue và tạo gap. Không chỉ tạo tasks cho subjects đã từng review.

### 25.3. Event health

Nếu event bus thiếu event schema-changed, periodic reconciliation vẫn phải phát hiện source version drift. Calendar monitoring bao gồm missed events, lag và failed subscriptions.

## 26. Mẫu JSON metadata-only cho review task

Ví dụ sau là thông điệp nội bộ đã giới hạn dữ liệu, không có raw customer data.

~~~json
{
  "reviewTaskRef": "REV-DEMO-2026-001",
  "reviewType": "CLASSIFICATION_AND_PURPOSE",
  "reviewSubjectRef": "ORDER_STATUS_API-V3",
  "subjectKind": "api_response_profile",
  "environment": "production",
  "tenantScopeRef": "opaque-domain-scope",
  "ownerRoleRef": "order-domain-data-owner",
  "reviewerRoleRef": "data-steward",
  "approverRoleRef": "data-security-reviewer",
  "riskTier": "HIGH",
  "policyVersionRef": "GOVERNANCE-REVIEW-V3",
  "taxonomyVersionRef": "DATA-LABELS-V5",
  "purposeRef": "VIEW_DELIVERY_STATUS",
  "recipientRef": "AUTHORIZED_CUSTOMER",
  "trigger": {
    "kind": "SCHEMA_CHANGED",
    "eventRef": "SCHEMA-EVT-00077",
    "observedAt": "2026-11-30T08:10:00Z"
  },
  "openedAt": "2026-11-30T08:10:00Z",
  "effectiveDueAt": null,
  "duePolicyRef": "RISK_BASED_REVIEW_RULE_PENDING_RESOLUTION",
  "calendarTimezone": "Asia/Ho_Chi_Minh",
  "workflowState": "EVIDENCE_COLLECTING",
  "evidenceCoverage": "PARTIAL",
  "coverageLimitations": [
    "ERROR_PATH_NOT_SCANNED",
    "OLD_CLIENT_VERSION_NOT_REVIEWED"
  ],
  "evidenceRefs": [
    "CONTROLLED-CONTRACT-EVIDENCE-12"
  ],
  "findings": [],
  "decision": null,
  "nextAction": "RESOLVE_DUE_RULE_AND_COMPLETE_VARIANT_TESTS",
  "dataValueSamplesIncluded": false
}
~~~

### 26.1. effectiveDueAt null là governance gap

Chỉ dùng giá trị null để minh họa một policy pending, không có nghĩa High risk được vô hạn. Owner/platform phải resolve rule và escalation theo approved authority; nếu có active exposure, incident process độc lập.

### 26.2. Evidence refs có scope

Ref không được là bearer URL có quyền đọc raw file cho bất kỳ ai. Detail view cần authorize actor/tenant/purpose/action, audit và retention; ngay metadata/field paths cũng có thể nhạy cảm.

### 26.3. Không tự cho reviewer sửa policy version

Nếu client thay taxonomyVersion hoặc riskTier để pass gate, review không còn tin cậy. Server resolve from authoritative registries, actor identity và event source.

## 27. YAML review calendar policy minh họa

YAML mô tả **định hướng quản trị**, không phải cấu hình đã được một framework tự áp dụng. Production cần implementation, approval/versioning, security, monitoring và tests.

~~~yaml
policy_id: DATA_PROTECTION_REVIEW_CALENDAR_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Governance
lesson: Review calendar

governance:
  owner_registry_ref: APPROVED_DATA_OWNER_REGISTRY
  inventory_registry_ref: TRUSTED_SOURCE_INVENTORY
  taxonomy_registry_ref: APPROVED_DATA_LABELS
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_AND_HOLD
  legal_contract_deadline_source_ref: AUTHORIZED_OBLIGATIONS_REGISTRY
  independent_review_when_high_risk: true
  self_approval_for_high_risk: prohibited

review_subjects:
  - source_inventory
  - label_and_inheritance
  - purpose_and_necessary_field_profiles
  - access_masking_and_data_exports
  - dlp_detectors_and_overrides
  - log_telemetry_and_security_audit
  - data_retention_and_deletion
  - backups_and_restore_controls
  - development_test_and_ci_copies
  - saas_and_external_processors
  - analytics_ai_rag_context
  - monitoring_connectors_and_metrics
  - exceptions_and_accepted_risk

cadence:
  rule_registry_ref: APPROVED_RISK_TIER_CADENCE
  fixed_calendar_period_for_policy_reviews: supported
  last_verified_completion_based_for_some_controls: supported
  high_risk_change_trigger_overrides_periodic_wait: true
  no_global_default_legal_deadline: true
  timezone_ref: REVIEW_CALENDAR_TIMEZONE
  business_calendar_ref: APPROVED_WORKING_DAY_CALENDAR
  expired_exception: requires_authorized_action_not_auto_renew

triggers:
  - source_or_field_schema_changed
  - data_classification_downgraded
  - purpose_or_recipient_changed
  - new_external_vendor_or_oauth_scope
  - public_link_or_raw_sensitive_export
  - access_grant_or_role_changed
  - new_logging_apm_or_dlp_version
  - data_copied_to_nonproduction
  - retention_hold_or_deletion_rule_changed
  - restore_or_event_replay
  - new_ai_training_or_rag_index
  - incident_or_control_regression
  - owner_unavailable_or_departed
  - reviewer_exception_expired
  - scanner_unreachable_or_partial

workflow:
  review_task_requires_owner_scope_and_evidence_plan: true
  evidence_freshness_by_control_registry_ref: APPROVED_EVIDENCE_TTL
  review_completion_not_equal_remediation_verified: true
  blocked_or_partial_review_not_auto_approved: true
  complete_with_actions_is_distinct_from_control_pass: true
  approved_exceptions_require_scope_reason_and_expiry: true
  preserve_original_due_and_first_seen_history: true
  idempotency_key:
    - review_subject_ref
    - review_policy_version
    - cycle_or_event_episode_ref
    - review_type
  notification_does_not_change_review_state: true

evidence:
  no_raw_sensitive_value_in_calendar_or_notification: true
  controlled_evidence_ref_only: true
  source_scan_capability_and_watermark: required
  policy_and_subject_version: required
  review_decision_and_authorized_actor: required
  unknown_copy_or_source: explicit
  historical_copies_not_implicitly_deleted: true
  audit_and_retention_registry_ref: REVIEW_EVIDENCE_SCHEDULE

metrics:
  review_subject_coverage: required
  due_and_overdue_by_risk: required
  completed_with_actions: separate_from_compliant
  trigger_to_triage_latency: required
  evidence_freshness_and_partial: required
  orphaned_owner_and_expiring_exception: required
  reviewer_load_and_alert_health: required
  findings_to_verified_remediation: tracked_separately
~~~

### 27.1. Không hardcode tần suất từ YAML minh họa

cadence.rule_registry_ref trỏ approved risk-specific rules; tài liệu không xác định số ngày cố định cho mọi labels/records. Khi policy chưa được duyệt, tạo POLICY_UNKNOWN finding, không tự đặt dueAt giả.

### 27.2. Trigger không tự phê duyệt thay đổi

Một producer báo schema changed chỉ nên tạo subject for review, không tự gắn Public hoặc approve external sharing. Dùng trusted owner decision/controls.

### 27.3. Sự khác biệt approved exception và unresolved risk

Một exception có quyền và expiry cần reporting riêng; nó không là bằng chứng affected data đã được xóa hoặc ACL đã phù hợp. Calendar trigger ngay trước expiry và khi risk condition đổi.

## 28. PostgreSQL: mô hình lưu schedule policies và review tasks

Một implementation review calendar cần immutable scheduled rules, materialized tasks và audit events. DDL dưới là **ví dụ PostgreSQL**; production cần composite tenant keys, transaction/isolation, RLS/ABAC, outbox, indexes, retention, idempotent ingest và policy approvals.

~~~sql
CREATE TABLE governance_review_rules (
    rule_ref               TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    review_type            TEXT NOT NULL,
    subject_type           TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    cadence_kind           TEXT NOT NULL,
    recurrence_rule_ref    TEXT NOT NULL,
    calendar_timezone     TEXT NOT NULL,
    business_calendar_ref  TEXT,
    evidence_policy_ref    TEXT NOT NULL,
    approval_state         TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    effective_from         TIMESTAMPTZ NOT NULL,
    effective_until        TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE governance_review_tasks (
    task_ref               TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    rule_ref               TEXT NOT NULL,
    review_subject_ref     TEXT NOT NULL,
    subject_version_ref    TEXT NOT NULL,
    cycle_or_episode_ref   TEXT NOT NULL,
    trigger_type           TEXT NOT NULL,
    trigger_ref            TEXT,
    owner_role_ref         TEXT,
    reviewer_role_ref      TEXT,
    approver_role_ref      TEXT,
    risk_tier              TEXT NOT NULL,
    workflow_state         TEXT NOT NULL,
    decision_code          TEXT,
    evidence_coverage      TEXT NOT NULL,
    evidence_ref           TEXT,
    policy_version_ref     TEXT NOT NULL,
    opened_at              TIMESTAMPTZ NOT NULL,
    effective_due_at       TIMESTAMPTZ,
    reviewed_at            TIMESTAMPTZ,
    completed_at           TIMESTAMPTZ,
    next_review_at         TIMESTAMPTZ,
    updated_at             TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (rule_ref)
      REFERENCES governance_review_rules(rule_ref),
    UNIQUE (
      tenant_scope_ref, review_subject_ref,
      rule_ref, cycle_or_episode_ref, trigger_type
    )
);

CREATE TABLE governance_review_events (
    event_ref           TEXT PRIMARY KEY,
    task_ref            TEXT NOT NULL,
    tenant_scope_ref    TEXT NOT NULL,
    actor_ref           TEXT NOT NULL,
    previous_state      TEXT,
    new_state           TEXT NOT NULL,
    reason_code         TEXT NOT NULL,
    evidence_ref        TEXT,
    occurred_at         TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (task_ref)
      REFERENCES governance_review_tasks(task_ref)
);

CREATE TABLE governance_review_findings (
    finding_ref          TEXT PRIMARY KEY,
    task_ref             TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    category             TEXT NOT NULL,
    risk_tier            TEXT NOT NULL,
    accountable_owner_ref TEXT,
    remediation_ref      TEXT,
    workflow_state       TEXT NOT NULL,
    evidence_ref         TEXT,
    detected_at          TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Idempotency và concurrency

Unique key giúp chống duplicate periodic/event tasks theo scope, nhưng collision giữa trigger events phải được thiết kế theo episode semantics. Upsert/transaction lock/optimistic versioning cần đúng policy; không reset dueAt khi scheduler retry.

### 28.2. Multi-tenancy chưa đầy đủ trong DDL minh họa

Foreign keys chỉ theo rule_ref/task_ref chưa bảo đảm child và parent tenant khớp nếu app bug. Production cần composite tenant-aware FKs, RLS và verified actor authorization, không coi WHERE tenant_ref từ client là đủ.

### 28.3. Audit trail

Không overwrite previous reviewer decision một cách âm thầm; append review_events với actor/time/reason/evidence. Current row chỉ phục vụ query, event history bảo vệ accountability và có retention/hold policies.

### 28.4. Policy change và lịch cũ

Nếu risk cadence version đổi, cần migration plan cho scheduled tasks: giữ lịch sử old rule, đánh tasks cần rebaseline, tạo triggered review khi cần; không update old history để che overdue.

## 29. PostgreSQL: due, overdue, owner và review coverage

Một dashboard quản trị nên hiện **tổng review obligations đến hạn**, completed-on-time, completed-with-actions, unknown/partial, overdue và no-owner. Truy vấn sau áp dụng tới tasks có thật trong bảng và **không thay thế expected-subject reconciliation**.

~~~sql
WITH scoped AS (
    SELECT
        task_ref,
        review_subject_ref,
        risk_tier,
        workflow_state,
        evidence_coverage,
        owner_role_ref,
        opened_at,
        effective_due_at,
        completed_at,
        decision_code
    FROM governance_review_tasks
    WHERE tenant_scope_ref = :authorized_tenant_scope_ref
      AND opened_at <= :snapshot_at
)
SELECT
    risk_tier,
    COUNT(*) AS generated_tasks,
    COUNT(*) FILTER (
      WHERE workflow_state IN (
        'REVIEW_DUE',
        'SCOPE_AND_OWNER_CONFIRMED',
        'EVIDENCE_COLLECTING',
        'IN_REVIEW',
        'BLOCKED_OR_PARTIAL',
        'REMEDIATION_REQUIRED'
      )
    ) AS active_tasks,
    COUNT(*) FILTER (
      WHERE owner_role_ref IS NULL
    ) AS unowned_tasks,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NULL
    ) AS missing_due_rule_tasks,
    COUNT(*) FILTER (
      WHERE completed_at IS NULL
        AND effective_due_at < :snapshot_at
    ) AS overdue_tasks,
    COUNT(*) FILTER (
      WHERE completed_at IS NOT NULL
        AND effective_due_at IS NOT NULL
        AND completed_at <= effective_due_at
    ) AS completed_on_time_tasks,
    COUNT(*) FILTER (
      WHERE decision_code = 'ACTION_REQUIRED'
    ) AS action_required_tasks,
    COUNT(*) FILTER (
      WHERE evidence_coverage IN ('PARTIAL', 'UNKNOWN')
    ) AS incomplete_evidence_tasks
FROM scoped
GROUP BY risk_tier
ORDER BY risk_tier;
~~~

### 29.1. Time-to-review và evidence freshness

Một task completed trước dueAt có thể dựa trên snapshot quá cũ. Tỷ lệ on-time cần kiểm **eligible evidence quality**, không chỉ completed_at.

### 29.2. Ngoại lệ nằm đâu?

RISK_ACCEPTED_WITH_EXPIRY có thể nằm ở portfolio quản trị riêng; không đếm là compliant review. Report exception owner, expiry, last decision và current risk separately.

### 29.3. Zero tasks không chứng minh không có obligations

Nếu scheduler không tạo task do 403 hoặc registry thiếu sources, query trả 0; phải đối chiếu **expected reviews from authoritative inventory/rules**, health và backlog.

### 29.4. Status enum mới cần contract update

Nếu workflow thêm WAITING_VENDOR mà SQL active list chưa thêm, dashboard giảm giả. Contract tests phải fail khi unknown status không được mapping, không silently exclude.

## 30. SQL: tìm review bị bỏ sót khỏi lịch

Một trong những phép đo quan trọng nhất là **expected review coverage**. Không nên chỉ đếm những task đã được tạo thành công.

Giả sử có view được một service có thẩm quyền chuẩn hóa từ active scope registry + applicable policies, mỗi dòng là một obligation kỳ review với key xác định:

~~~sql
-- Illustrative governed view populated from authoritative scope.
-- Columns: tenant_scope_ref, rule_ref, review_subject_ref,
-- subject_version_ref, cycle_or_episode_ref, trigger_type.
SELECT
    e.review_subject_ref,
    e.rule_ref,
    e.cycle_or_episode_ref,
    e.trigger_type
FROM governed_expected_review_obligations e
LEFT JOIN governance_review_tasks t
  ON t.tenant_scope_ref = e.tenant_scope_ref
 AND t.rule_ref = e.rule_ref
 AND t.review_subject_ref = e.review_subject_ref
 AND t.cycle_or_episode_ref = e.cycle_or_episode_ref
 AND t.trigger_type = e.trigger_type
WHERE e.tenant_scope_ref = :authorized_tenant_scope_ref
  AND t.task_ref IS NULL;
~~~

### 30.1. View không được tự suy từ tasks

Nếu expected obligations được suy từ tasks đã tồn tại, missing tasks không bao giờ xuất hiện. Cần authoritative sources/rules/owner registry và state của connector.

### 30.2. Status của source bị unreachable

Nếu một SaaS connector mất quyền, expected obligation vẫn tồn tại khi source nằm trong approved scope. Tạo coverage gap và accountable platform owner, không xóa source để tỷ lệ đẹp.

### 30.3. Chênh lệch policy version

Một subject có thể được review theo taxonomy cũ nhưng hiện yêu cầu policy version mới; diff expected task keys và sourceVersion, mở re-review hoặc mark stale.

### 30.4. Một review không thể bao phủ mọi source copy

Nếu một dataset sinh 4 physical copies, expected obligations có thể phải bao gồm 4 copy-specific tasks theo risk/retention; đừng coi một task source label đại diện toàn lifecycle.

## 31. SQL: review decisions, follow-ups và trạng thái ngoại lệ

Các decision categories giúp tránh gộp mọi “Complete” thành Compliant.

~~~sql
SELECT
    risk_tier,
    decision_code,
    evidence_coverage,
    COUNT(*) AS tasks
FROM governance_review_tasks
WHERE tenant_scope_ref = :authorized_tenant_scope_ref
  AND opened_at >= :window_start
  AND opened_at < :window_end
GROUP BY risk_tier, decision_code, evidence_coverage
ORDER BY risk_tier, decision_code, evidence_coverage;
~~~

### 31.1. Link đến remediation

Một review hoàn tất ACTION_REQUIRED chưa sửa gì; cần join findings → remediation records/verified closure từ hệ thống nguồn. Nếu ticket đã DONE trong ITSM nhưng không có data-plane readback, báo REMEDIATION_UNVERIFIED.

### 31.2. Event-sourced metrics

Lịch sử review_due, owner changes, reminder sent, completed, re-open, exception renewal nên dựa append-only events. Current-state snapshot không đủ tính time-to-review và rework nếu bị overwrite.

### 31.3. Không đánh giá reviewer chỉ theo số completed

Nếu KPI thưởng “review 1.000 assets trong 1 ngày”, reviewer dễ tick all-green. Báo coverage/evidence freshness, findings quality, high-risk delays, rate of reopens và actual risk reduction.

### 31.4. Trùng findings cần canonical lineage

Một source mislabel có thể sinh nhiều reviewers/alerts; tránh 10 tickets trùng bằng canonical findingRef, nhưng không merge mất affected copies/recipients.

## 32. Lịch và múi giờ: recurrence đúng nghĩa

### 32.1. UTC instant và local calendar rule

Lưu **dueAt** bằng UTC và **calendarTimezone** bằng IANA timezone ID. Với policy “ngày làm việc cuối tháng theo nơi của owner”, việc cộng Duration.ofDays(30) **không** tương đương tính tháng lịch.

### 32.2. DST và ngày giờ không tồn tại

Một timezone có DST có thể có local time bị bỏ qua hoặc lặp. Dùng timezone-aware scheduler/calendar library và policy về ambiguous local times; không tính bằng cách cộng millis cố định vào last run.

### 32.3. Asia/Ho_Chi_Minh là ví dụ, không là default toàn cầu

Module tiếng Việt có thể dùng dữ liệu ngoài Việt Nam. Mỗi review rule cần vùng thẩm quyền/owner calendar đã duyệt, không hardcode timezone cho vendor hoặc region khác.

### 32.4. Month-end anchor

Một lịch review vào ngày cuối tháng không đồng nghĩa ngày 31 mỗi tháng. Review recurrence cần business calendar, month-end semantics và policyVersion. Giữ fixed annual/quarterly anchors nếu policy dùng fixed periods.

### 32.5. Ngày nghỉ và SLA

Nếu policy nói working days, cần authoritative holiday calendar có version; không tự trừ weekend/holiday khi policy nói calendar days. Nếu statutory deadlines không cho gia hạn theo holiday, engine phải dùng đúng source rule.

### 32.6. DueAt đã phát hành phải có lịch sử

Nếu policy thay và dueAt được điều chỉnh, giữ oldDueAt/newDueAt, reason, authority, policyVersion và effectiveAt. Không làm overdue history biến mất bằng một UPDATE âm thầm.

## 33. Spring Boot: scheduler chỉ phát tín hiệu, không tự phê duyệt

Trong một Spring Boot application, bộ lập lịch có thể chạy định kỳ để **materialize expected review tasks** rồi để workflow owner xử lý. Không dùng scheduler quyết “Approved/Compliant”.

Mẫu sau là skeleton Java/Spring Boot 3 minh họa. Policy planner ở phía server là nguồn due rules có approved timezone/business calendar; adapter phải bảo đảm idempotency và concurrency.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record DueReviewObligation(
    String tenantScopeRef,
    String ruleRef,
    String reviewSubjectRef,
    String subjectVersionRef,
    String cycleOrEpisodeRef,
    String triggerType,
    Instant openedAt,
    Instant effectiveDueAt,
    String policyVersionRef
) {}

interface ApprovedReviewPlanner {
    // Reads approved scope, policy, owners and calendar rules.
    List<DueReviewObligation> findDueObligations(Instant at);
}

interface ReviewTaskWriter {
    // Must be idempotent by governed obligation identity,
    // transactional and safe across concurrent workers.
    boolean insertIfAbsent(DueReviewObligation obligation);
}

interface ReviewSchedulerAudit {
    void recordMaterialization(String category, long count);
}

@Component
public final class GovernanceReviewScheduler {
    private final ApprovedReviewPlanner planner;
    private final ReviewTaskWriter writer;
    private final ReviewSchedulerAudit audit;
    private final Clock clock;

    public GovernanceReviewScheduler(
        ApprovedReviewPlanner planner,
        ReviewTaskWriter writer,
        ReviewSchedulerAudit audit,
        Clock clock
    ) {
        this.planner = planner;
        this.writer = writer;
        this.audit = audit;
        this.clock = clock;
    }

    // Illustrative scan cadence only. The approved domain
    // calendar, not this cron expression, determines dueAt.
    @Scheduled(cron = "0 */15 * * * *", zone = "UTC")
    public void materializeDueReviews() {
        Instant now = clock.instant();
        long created = 0;
        for (DueReviewObligation obligation
                : planner.findDueObligations(now)) {
            if (writer.insertIfAbsent(obligation)) {
                created++;
            }
        }
        audit.recordMaterialization(
            "REVIEW_TASKS_CREATED", created
        );
    }
}
~~~

### 33.1. Chạy mỗi 15 phút không nghĩa review 15 phút một lần

Cron chỉ là nhịp scheduler kiểm due obligations. Business cadence có thể khác và được giải bằng ApprovedReviewPlanner. Các case yêu cầu near-real-time incident vẫn cần event-driven listener.

### 33.2. Tránh double create khi multi-node

Hai app nodes chạy @Scheduled cùng lúc có thể race. Unique key ở DB + transactional insert-on-conflict/idempotency event key là điều kiện; cron không giải quyết concurrency.

### 33.3. Không để planner tự tạo policy mới

Nếu risk-tier rule missing hoặc owner không xác định, tạo governance gap/escalation; không đặt dueAt=now+90days để scheduler chạy đẹp.

### 33.4. Outbox/notification delivery

Tạo task trong DB và gửi email/calendar invite là hai hệ thống. Dùng transactional outbox/retry hoặc tương đương để tránh task được tạo nhưng notification mất; notification failure không tự xóa task.

### 33.5. Scheduler health cũng cần được đo

Nếu cron job ngừng chạy, số overdue mới có thể không tăng. Bổ sung heartbeat, lastSuccessAt, planned scope reconciliation và alert khi missed schedule.

## 34. Java: policy resolver cho due time — không hardcode 90 ngày

Một anti-pattern phổ biến:

~~~java
// Incorrect for risk- and calendar-driven governance:
// Instant nextDue = lastCompleted.plus(Duration.ofDays(90));
~~~

Cách phù hợp hơn là mô hình interface với rules được phê duyệt:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.util.Optional;

record ReviewRuleContext(
    String ruleRef,
    String riskTier,
    String reviewType,
    String policyVersionRef,
    ZoneId timezoneId,
    String businessCalendarRef
) {}

record ReviewDueDecision(
    Instant windowOpensAt,
    Instant effectiveDueAt,
    String ruleVersionRef,
    String reasonCode
) {}

interface ApprovedReviewCalendarPolicy {
    ReviewDueDecision calculatePeriodicDue(
        ReviewRuleContext context,
        Instant policyPeriodAnchor
    );

    Optional<ReviewDueDecision> calculateTriggeredDue(
        ReviewRuleContext context,
        String eventCategory,
        Instant trustedEventAt
    );
}
~~~

### 34.1. Fixed anchor vs last completion

Interface cố ý không tự chọn quy tắc: implementation phải nhận approved policy context và được kiểm nghiệm calendar semantics. Có thể cần thêm policyPeriodAnchor/lastCompletion khác nhau tùy cadence.

### 34.2. Trigger review không tự đổi periodic anchor

Schema change giữa quý có thể tạo một review sớm, nhưng **không mặc nhiên đẩy lịch quý tiếp theo**. Chỉ policy có authority mới quy định cách reset cycle.

### 34.3. Không có rule không là “never due”

Nếu calculate returns unknown vì thiếu approved calendar, tạo gap và escalation; đừng ghi effectiveDueAt null rồi coi ticket không overdue vô hạn.

### 34.4. Approver khác executor

ReviewRuleContext/riskTier phải đến từ trusted policy/source, không lấy một JSON field do reviewer tự thay để được deadline dài hơn.

## 35. Event-driven triggers: schema/recipient/label thay đổi

Một triggered review có thể được tạo bởi data contract diff, access grant, DLP alert, new SaaS subprocessor, backup restore hoặc policy change.

~~~json
{
  "eventRef": "GOVERNANCE-EVENT-2026-004",
  "eventType": "DATA_SCHEMA_CHANGED",
  "sourceRef": "order-service-production",
  "subjectRef": "ORDER_STATUS_RESPONSE-V3",
  "changeCategory": "NEW_UNREVIEWED_FIELD",
  "riskHint": "HIGH_REVIEW",
  "trustedObservedAt": "2026-11-30T08:10:00Z",
  "schemaVersionRef": "ORDER-STATUS-V3",
  "policyVersionRef": "MINIMIZATION-GOVERNANCE-V3",
  "evidenceRef": "CONTROLLED-SCHEMA-DIFF-004",
  "payloadContainsRawPersonalValues": false
}
~~~

### 35.1. Event ingest xác thực provenance

Không tin client tự gửi field riskTier=LOW hoặc “review passed”. Trigger receiver xác thực producer identity, version/signature/authorization tùy topology và resolve current labels/policy từ trusted sources.

### 35.2. Partial delivery và reconciliation

Idempotent consumer ngăn duplicates nhưng không bảo đảm event không mất. Periodic schema registry diff, inventory audit và alerting consumer lag giúp phát hiện missed events.

### 35.3. Repeated schema change

Nếu cùng source thêm hai sensitive fields trong một release, một review task có thể bao phủ cùng episode nhưng phải lưu cả affected fieldRefs và reviewer checklist. Không merge unrelated source exposures làm một green closure.

### 35.4. Event severity floor

Một public Restricted object hoặc active secret leak phải đi incident route theo policy, không chỉ tạo review task để chờ approver hôm sau.

## 36. Calendar export và lời mời: phụ trợ cho review register

Lời mời sự kiện hữu ích để nhắc owner, nhưng metadata của lịch có thể bị forward hoặc hiển thị trên thiết bị cá nhân. Không đưa raw identifiers, sensitive findings hoặc signed evidence URLs vào invite.

Một ví dụ **iCalendar (.ics) tối giản** với opaque subjectRef, thời gian UTC minh họa:

~~~text
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Example Data Governance//Review Calendar//VI
CALSCALE:GREGORIAN
BEGIN:VEVENT
UID:review-demo-2026-001@example.invalid
DTSTAMP:20261130T090000Z
DTSTART:20261202T020000Z
DTEND:20261202T023000Z
SUMMARY:Data Governance Review - controlled reference
DESCRIPTION:Review task REV-DEMO-2026-001. Open authorized workspace.
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR
~~~

### 36.1. iCalendar không là source of truth

Thay đổi hoặc hủy invite không tự thay đổi state/policy dueAt trong review register. Tạo event từ approved task version; giữ mapping UID và reschedule history.

### 36.2. Đừng gửi sensitive context trong SUMMARY/DESCRIPTION

Một title kiểu “Xóa data bệnh án khách XYZ” có thể xuất hiện ngoài hệ thống kiểm soát, đồng bộ email, notifications trên thiết bị. Dùng generic title và controlled link/access.

### 36.3. UTC giờ không có nghĩa mọi reviewer đều ở UTC

DTSTART/DTEND được ghi UTC để dễ interoperable; thời gian hiển thị do client/calendar timezone quyết định. Quy tắc recurrence thực nên ở approved policy engine với timezone và business-day calendar, không tự nhân bản qua file .ics.

### 36.4. Bảo vệ attendee list

Danh sách người tham dự có thể cho biết ai quản lý sensitive systems hoặc investigation. Chỉ mời đúng reviewer role, tránh public calendar và automatic external sharing.

## 37. Metrics: review coverage, timeliness và evidence quality

Đo review calendar không chỉ là đếm số cuộc họp. Cần **metric contracts** với scope, numerator, denominator và freshness.

| Chỉ số | Định nghĩa | Sai lầm hay gặp |
|---|---|---|
| Expected review obligations | Số subjects×rules×cycles đang eligible | Chỉ đếm tasks đã tạo |
| Task materialization coverage | Generated expected tasks / expected obligations | Scheduler lỗi bị che |
| Review completion rate | Validly completed reviews / due reviews trong window | Gộp approved và completed-with-actions |
| On-time completion | Reviews completed trước applicable due / eligible due reviews | Đổi dueAt để KPI đẹp |
| Overdue count | Due reviews chưa completed khi snapshot>dueAt | NULL dueAt bị coi on-time |
| Evidence completeness | Required proofs present/current / applicable evidence items | 200 HTTP = full scan |
| Owner coverage | Eligible tasks có accepted owner / eligible tasks | Unowned sources bị bỏ |
| Trigger-to-triage | Time between trusted event detection and acknowledged review | Dùng event ingestion time thay true occurrence |
| Findings rate | Reviews tạo confirmed findings / reviews đủ evidence | Review fatigue/scan scope |
| Remediation verified rate | Findings thực sự verified remediated / actionable findings | Ticket Done = fixed |
| Exception renewal age | Thời gian từ last approved re-review | Chỉ gửi nhắc rồi auto-renew |
| Source health | Healthy expected connectors / planned connectors | Nguồn lớn fail nhưng count 9/10 vẫn đẹp |
| Policy freshness | Tasks được review theo current policyVersion | Taxonomy đổi nhưng results cũ được tái dùng |
| Reviewer workload | Active reviews/owner theo risk tier | Thưởng reviewer tick nhanh |
| Recurrence | Previously verified issues reappear | Xóa history và new ID |
| Unknown scope count | Planned subjects/copies chưa thể verify | Unknown bị mặc định Public |

### 37.1. Công thức review completion trong population

Gọi \(O_t\) là tập expected review obligations đã đến hạn tại thời điểm \(t\) theo approved scope/policy, \(C_t\subseteq O_t\) là cycles **đã có decision hợp lệ, evidence và owner**, khi đó:

\[
ReviewCompletion(t)=\frac{|C_t|}{|O_t|}.
\]

Nếu \(|O_t|=0\) thì **N/A**, không suy 100%. Nếu source registry chưa đủ, tỷ lệ chỉ có nghĩa trong known/planned scope và phải đi cùng source coverage/unknown.

### 37.2. Completed-with-findings khác compliant

Một cycle có quyết định ACTION_REQUIRED và remediation đang mở có thể nằm trong \(C_t\) nếu metric contract cho phép **review complete with findings**. Nhưng nó **không** thuộc compliant-control numerator. Báo hai số riêng.

### 37.3. Completion rate chưa phản ánh severity

100 Low reviews completed, 1 Critical public exposure chưa review. Tổng tỷ lệ rất cao nhưng risk quan trọng. Dashboard có risk-tier count, oldest critical, overdue-age và active incident candidates.

### 37.4. Metrics có timestamp và policy version

Nếu schedule cadence đổi từ quarterly sang monthly, denominator tăng dù review team không kém đi. Hiển thị policy/scope change annotations và like-for-like comparisons.

## 38. Prometheus: aggregate review metrics không chứa raw identifiers

Chỉ publish counts theo bounded dimensions như review_type, environment, risk_tier, status và source_type. Không đưa fieldRef, customer ID, ticketRef, path có PII hoặc reviewer email vào timeseries labels.

~~~text
governance_review_expected{environment="production",risk_tier="high"} 120
governance_review_completed{environment="production",risk_tier="high"} 105
governance_review_overdue{environment="production",risk_tier="high"} 7
governance_review_missing_owner{environment="production",risk_tier="high"} 3
governance_review_insufficient_evidence{environment="production",risk_tier="high"} 9
governance_review_completed_with_findings{environment="production",risk_tier="high"} 18
governance_review_source_health{environment="production",source_type="saas",status="unreachable"} 1
governance_review_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 38.1. Review completion ratio

~~~promql
sum by (environment, risk_tier) (
  governance_review_completed
)
/
sum by (environment, risk_tier) (
  governance_review_expected
)
~~~

Ví dụ gauge đếm **cumulative eligible tasks trong cùng snapshot**, không reset khác nhau giữa numerator/denominator. Nếu exporter phát multiple snapshots trên same labels, ratio có thể không nhất quán; publish atomic snapshot hoặc watermark consistency.

### 38.2. Kiểm snapshot stale

~~~promql
time() -
governance_review_snapshot_timestamp_seconds{
  environment="production"
}
~~~

Ngưỡng stale do monitoring objective của hệ thống quyết; không tự xem một giá trị giây cố định là chuẩn pháp lý.

### 38.3. On-time và pending review không là gauge duy nhất

Muốn đo timeliness theo historical cohorts, cần event history/task facts, approved due rule và timezone. Đừng dùng current completedCount trừ current overdueCount rồi gọi “on-time rate”.

### 38.4. Missing data khác zero overdue

Nếu nguồn metrics mất, Prometheus không có series không đồng nghĩa overdue=0. Alert absent exporter, snapshot old, failed source feed và reconcile expected obligations.

### 38.5. Không dùng rate trên snapshot gauge

governance_review_completed có thể giảm khi scope/version đổi hoặc review stale, không phải monotonic counter. Nếu muốn review completions/second, thêm independent event counter và idempotent episode semantics.

## 39. Dashboard quản trị và hàng công việc

### 39.1. Executive/leadership view

- Reviews due/completed/on-time theo risk tier và business domain.
- High-impact unreviewed/overdue và unknown subjects.
- Review decisions: approved, completed with actions, exceptions, insufficient evidence.
- Open remediation/incident items và verified fixes, không gộp với attendance.
- Vendor/copy/retention/hold risks và expiry pipeline.
- Coverage/health của source scanners, inventory và event ingestion.

### 39.2. Data owner work queue

- SubjectRef, review type, policy version, dueAt, last reviewedAt, priority/risk.
- Checklist applicable, missing evidence, reviewer/approver, next action.
- Impacted fields/recipients/copies qua controlled catalog links.
- Blocked dependencies, vendor expected reply, exception expiry.
- Findings và remediation owner/ref, next triggered review.
- Ability to attest/approve chỉ trong authorized scope.

### 39.3. Security/privacy/records view

- Label downgrade, public sensitive exports, raw sharing outside purpose.
- Data subject requests/retention overdue và hold constraints.
- External vendor/subprocessor changes, RAG/AI prompt data flows.
- Access grants, DLP policy/overrides, logging/test data copies.
- High-risk review gaps và incomplete effective control evidence.

### 39.4. Data quality/operations view

- Missing source owners, unknown policy rules, wrong checklist versions.
- Scheduler heartbeat, queue lag, failed idempotent writes, missed events.
- Scan capability, pagination completeness, collector errors.
- Tasks generated without corresponding expected obligations.
- Stale evidence used for current policies.
- Metrics/cardinality/storage safety of calendar records.

### 39.5. Dashboard exports phải có quyền

Read-only dashboard access không tự cho phép bulk export review subjects, vendor names, security findings hoặc evidence. Có scoped action EXPORT_REPORT, audit và data minimization cho file xuất.

## 40. Review scheduler test strategy

Các tests phải xác minh cả **lịch sinh tasks** và **các state transitions/approvals**. Đặc biệt tránh tạo false-green khi scheduler/connector lỗi.

### 40.1. Unit tests cho cadence resolver

- Fixed monthly/quarterly anchors, last day of month và leap-year.
- Calendar-day vs business-day theo versioned holiday calendar.
- DST gap/overlap ở timezone có DST; UTC instant correct.
- Window open, due, escalation với risk-tier policy.
- No cadence rule → POLICY_UNKNOWN, không default 90 days.
- Schema trigger đến giữa kỳ → independent triggered review.
- Trigger review không tự reset fixed periodic cycle.
- Exception expiry tạo review/escalation, không auto-renew.
- Due extension có approval/audit và không xóa oldDueAt.
- Policy version update tạo re-evaluation đúng scope.

### 40.2. Integration tests cho persistence/concurrency

- Hai scheduler nodes cùng chạy không tạo duplicate.
- Retry/replayed schema event idempotent theo episode key.
- Transaction rollback khi DB insert/audit outbox fail.
- Task created, notification failed → task không mất; retry delivery.
- Subject reclassified High đang có Low schedule → re-evaluate.
- Orphaned owner → escalation, không assign ngẫu nhiên.
- Tenant A cannot read/update tenant B review/evidence.
- Audit events append-only, actor/decision authority được kiểm.
- Unknown status enum fail metric mapping, không silently exclude.
- Planned sources without task được detection via reconciliation.
- Deleted/decommissioned sources with retained copies không tự exclude.

### 40.3. Runtime/integration evidence tests

- API field profile reviewer thấy đúng schema/purpose/version.
- IAM grants và effective permissions có test positive/negative.
- DLP/secret canaries không lọt logs, evidence notifications.
- Source connector 403/429/partial pagination → insufficient evidence.
- Backup restore có current deletion/correction gate.
- SaaS vendor Accepted không auto verified-disposed.
- Compliance decision không được approved bằng stale evidence.
- Broken endpoint không được tính successful minimization.
- Scheduled cycle completed with actions không báo controls compliant.

### 40.4. Chỉ dùng synthetic data

Test fixtures tạo subjectRefs giả, fake tenants, fake tokens/canaries, mock vendor responses. Không dùng production PII trong CI stdout, email invite hay screenshot để chứng minh approval.

## 41. JUnit: scheduler retry vẫn idempotent

Các ví dụ Java của mục 33 có interfaces, nên có thể dùng in-memory writer để kiểm scheduler không tạo duplicate tasks. Test không thay transaction unique constraints thực tế.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

public class GovernanceReviewSchedulerTest {

    @Test
    void runningSchedulerTwiceDoesNotDuplicateObligation() {
        Instant now = Instant.parse("2026-11-30T09:00:00Z");
        DueReviewObligation due = new DueReviewObligation(
            "tenant-synthetic",
            "review-rule-synthetic",
            "subject-synthetic",
            "v3",
            "cycle-synthetic-2026-q4",
            "PERIODIC",
            now.minusSeconds(100),
            now.plusSeconds(86400),
            "governance-policy-v3"
        );

        ApprovedReviewPlanner planner = at -> List.of(due);

        Set<String> taskKeys = new HashSet<>();
        ReviewTaskWriter writer = obligation ->
            taskKeys.add(
                obligation.tenantScopeRef() + ":"
                + obligation.ruleRef() + ":"
                + obligation.reviewSubjectRef() + ":"
                + obligation.cycleOrEpisodeRef() + ":"
                + obligation.triggerType()
            );

        List<Long> createdCounts = new java.util.ArrayList<>();
        ReviewSchedulerAudit audit = (category, count) -> {
            if ("REVIEW_TASKS_CREATED".equals(category)) {
                createdCounts.add(count);
            }
        };

        var scheduler = new GovernanceReviewScheduler(
            planner, writer, audit,
            Clock.fixed(now, ZoneOffset.UTC)
        );

        scheduler.materializeDueReviews();
        scheduler.materializeDueReviews();

        assertEquals(1, taskKeys.size());
        assertEquals(List.of(1L, 0L), createdCounts);
    }
}
~~~

### 41.1. In-memory uniqueness không thay DB

Trong multi-node runtime, HashSet test không giải quyết distributed concurrency. Production cần DB unique constraint và transactional insert-if-absent, với outbox/notification idempotency.

### 41.2. Test calendar resolver riêng

Test trên chỉ chứng minh scheduler gọi planner và writer, **không chứng minh** recurrence dates được tính đúng hay evidence đủ. Thêm test policy resolver với approved business calendar/timezone, boundaries và expiry scenarios.

### 41.3. Không để test giả trở thành policy thật

Review-rule-synthetic và cycle key là fixtures, không tuyên bố tổ chức có quarterly legal requirement hoặc chính sách due một ngày mặc định.

## 42. Ma trận kiểm thử review calendar

| Tình huống | Kết quả mong đợi |
|---|---|
| Periodic rule valid, subject eligible | Một task có cycle key |
| Scheduler chạy hai lần cùng cycle | Không duplicate |
| Two nodes cùng tạo review | DB uniqueness/transaction protects |
| Source scanner trả 403 | Coverage gap, không auto approved |
| SaaS API chỉ trả trang đầu | PARTIAL, không full evidence |
| Inventory source chưa có owner | Escalate owner discovery |
| Risk tier Unknown | Conservative review, không auto Low |
| Nhãn source thay sau review | Trigger re-review/invalidate evidence |
| New API field outside allowlist | Trigger purpose/field review |
| New GraphQL nested raw field | Control review và tests |
| New partner webhook | Recipient/purpose/data flow review |
| New external subprocessor | Vendor governance review |
| OAuth app tăng scopes | Sharing/access review |
| Public link trên Restricted data | Incident priority, không chờ kỳ |
| Active token xuất trong APM logs | Incident/rotation review |
| Unknown file encrypted/unsupported | Incomplete evidence và owner |
| Policy taxonomy version upgraded | Affected subjects re-review |
| Review dùng last year snapshot | Stale evidence fail |
| Reviewed source v2 nhưng v1 vẫn active | Scope gap retained |
| Parent label inherited nhưng child copy mất label | Propagation finding |
| DLP detector nhiều false negatives | QA/rule review |
| Label downgraded không authority | Review fail/escalate |
| Approved declassification with evidence | Scoped decision recorded |
| Data owner rời tổ chức | Reassign via authoritative registry |
| Reviewer tự approve high-risk exception | SoD violation |
| Risk acceptance không có expiry | Reject policy gate |
| Exception expiry đến hạn | Re-review, không auto renewal |
| Legal hold đang hiệu lực | Keep held, restrict, no forced delete |
| Hold release | Trigger disposition re-review |
| Source row deleted but DLQ still raw | Copy review pending |
| Backup restore revives deleted record | Restore gate failure |
| Vendor accepted deletion API 202 | Pending, not Verified |
| Partner copy không thấy được | Unknown, sponsor follow-up |
| Dashboard đọc denied tenant khác | RBAC/ABAC fail |
| Email invite chứa raw customer ID | Calendar data leak finding |
| Evidence URL là long-lived bearer link | Access control finding |
| Notification delivery failed | Task persists, retry notification |
| Event queue dropped schema change | Periodic reconciliation finds gap |
| Scheduler heartbeat missing | Monitoring health alert |
| Review dueAt null with required rule | Governance gap |
| Reviewer dời dueAt không authority | Audit/authorization violation |
| SLA business day vs calendar day | Due correctly computed |
| Leap-year February period | Correct month-end semantics |
| DST spring-forward gap | Zoned recurrence stable |
| DST fall-back overlap | No duplicate cycle |
| Review done before due but outdated evidence | Not valid completion |
| Completed with actions | Review completion, not control compliant |
| Remediation ticket marked Done, no readback | Still unverified control |
| Scan healthy but review missed source | Expected obligation reconciliation |
| Zero expected review denominator | N/A, not 100% |
| Coverage expands to new SaaS | Scope delta explains lower rate |
| Exception expired during blocked vendor review | Escalation, not silent renewal |
| One Critical overdue and 99 Low on time | Priority view surfaces Critical |
| High-risk field removed but API breaks | Necessary-field/positive test fail |
| New RAG index without source ACL | AI lineage/authorization review |
| AI training uses operational support notes | Purpose/recipient review |
| Test fixture production data in CI | Nonprod data protection review |
| Logging SDK update captures body | Event-driven log review |
| Backup snapshot ACL changes | Effective access/restore review |
| New schema dynamic map unsupported | UNKNOWN paths, not verified |
| Review event retry overwrites historical decision | Audit integrity fail |
| Reviewer click Complete from calendar app | No policy decision without evidence |

### 42.1. Tests phải có scope/test identity

Mỗi test ghi policyVersion, subjectRef, environment, synthetic principal, expected state và evidence type. Không dùng real phone, credentials, customer support text trong test reports.

### 42.2. Không chấm pass nếu source không quan sát được

Một verification query trả no rows do permission denied không phải chứng minh không có dữ liệu. Source-health checks là điều kiện để chấp nhận review evidence.

### 42.3. Workflow hợp lệ vẫn phải chạy

Một review dẫn đến “deny all external exports” có thể vi phạm business/contract requirement hợp lệ. Test cả allowed use case và denied inappropriate paths.

## 43. Runbook: khi review calendar có task overdue hoặc stale evidence

1. **Xác định loại:** task periodic, triggered, exception-expiry hay incident-related; lấy taskRef, riskTier, purpose, ruleVersion và due.
2. **Kiểm nguồn/owner:** source còn in-scope? owner nghỉ việc? inventory hoặc connector mất quyền? Ghi UNKNOWN thay vì tự đóng.
3. **Xác minh due semantics:** timezone, business calendar, start anchor, policy changes và approved extensions; không sửa firstDueAt không audit.
4. **Đánh giá exposure:** public Restricted link, active secret, unlawful processing hoặc deletion violation có thể cần incident escalation ngay.
5. **Tìm evidence:** current schema, label, fields, effective access, recipient copy/hold; xem capability và freshness.
6. **Triaging thiếu bằng chứng:** 403/partial scan/vendor reply → assign platform sponsor, deadline và compensating controls.
7. **Giao reviewer/approver:** data owner, steward, security/records theo risk; independent reviewer khi cần.
8. **Thực hiện review:** necessity, sharing, controls, retention/copies và functional tests trong approved scope.
9. **Ghi decision:** approved with evidence, actions required, exception review hoặc insufficient evidence; actor/time/version.
10. **Tạo/điều chỉnh findings:** owner, severity, duePolicyRef, acceptance criteria, per-copy outcomes; không gộp review completion và remediation verification.
11. **Theo dõi follow-up:** re-scan/source readback sau fix, linked remediation, reviewer approval và recurrence triggers.
12. **Khôi phục calendar health:** resolve missing owner/connector/scheduler bug, rerun expected-obligation reconciliation, fix reminders.
13. **Báo cáo:** overdue age, affected high-risk subjects, reasons, unknown/blocked, next review due, residual risk; không tuyên bố mọi data protected vì task đã Done.

### 43.1. Não trạng đúng về due date

DueAt là hệ quả của approved policy. Thay dueAt để “đạt SLA” là manipulation nếu không có authority/history. Nếu pháp luật/hợp đồng quy định hạn khác, tuân thủ nguồn thẩm quyền thay vì linh động theo nhịp họp.

### 43.2. Calendar health là một lỗ hổng độc lập

Nếu scheduler không chạy, review tasks có thể không được tạo nên overdueCount=0. Luôn có heartbeat, reconciliation expected tasks và alert missing source health.

### 43.3. Review không được sao raw data qua email

Chỉ gửi opaque subjectRef/category và controlled access link; không attach full API log, PII CSV hoặc secrets. Việc lưu evidence cũng có data minimization và retention.

## 44. Case study: lịch review cho nền tảng giao hàng

### 44.1. Kiến trúc và bối cảnh

Nền tảng giả lập gồm Order Service (Spring Boot), PostgreSQL, Redis, Kafka, Data Warehouse, Support SaaS, Partner Webhook, API Gateway/APM, Backup Vault, CI pipeline và RAG support assistant.

Các trường ví dụ:

| Data element | Phân loại minh họa | Purpose và control |
|---|---|---|
| orderRef/status/ETA | Internal/linkable | Customer view theo record quyền |
| recipientPhone/address | Confidential | Courier task, masked support |
| paymentCredentialRef | Restricted | Payment workflow, không raw export |
| supportNote | Unknown/unstructured | Owner review, hạn log/AI |
| internalRiskScore | Derived/sensitive | Restricted recipient/purpose |
| customerEmail | Confidential | Approved notification flow |
| raw tokens/headers | Secret | Không log, quản lý secret |
| delivery aggregates | Derived, context-specific | BI, small-cell checks |

### 44.2. Lịch review được thiết kế

Chương trình quản trị giả định có các review classes:

- **Data inventory và classification:** owner rà catalog/lineage, new fields và inherited labels theo cadence approved.
- **API minimization:** mỗi change trong OrderStatusView trigger check necessary-field allowlist; periodic reconciling source schema và active client versions.
- **Access and masking:** effective READ_RAW/EXPORT grants, support/courier roles và cross-tenant negative tests.
- **Kafka/event schema:** producer/consumer contract change trigger review, cùng old DLQ/replay copies.
- **Logging/APM:** khi instrumentation SDK thay; canary và source omission checks.
- **SaaS/partner:** new vendor/OAuth scope/data recipient/contract renewal trigger review.
- **Retention/deletion:** disposition batch failure, legal hold expiry và restoration create follow-up.
- **CI/test:** production-like fixture or secret finding triggers nonprod review.
- **RAG/AI:** new index/model provider/training purpose and source ACL changes trigger review.
- **Governance policy:** taxonomy/purpose/retention rule versions thay trigger affected subjects.

Lịch định kỳ ở đây **không có số tháng mặc định**: mỗi risk cohort dùng approved rule tương ứng. Critical exposures trigger incident process ngay, không chờ cuộc họp.

### 44.3. Một kỳ có 20 expected obligations

Giả sử tại snapshot cuối kỳ, expected registry tạo 20 obligations trong approved scope:

| Outcome theo review | Số lượng | Ý nghĩa |
|---|---:|---|
| Approved with fresh evidence | 13 | Scope/control reviewed |
| Completed with actions | 4 | Review done, remediation còn open |
| Incomplete evidence/blocked | 2 | Scanner/vendor chưa đủ |
| Unreviewed and overdue | 1 | Owner escalation |
| **Tổng** | **20** | Expected population |

Khi metric contract công nhận cả completed-with-actions có decision hợp lệ:

\[
C_{\mathrm{review}}=(13+4)/20=85\%.
\]

Nhưng **13/20 = 65%** chỉ có thể gọi là “approved-with-evidence share of expected obligations” **trong scope này**, không tự gọi 65% enterprise compliance. Có **4 completed with unresolved remediation** và **3 incomplete/unreviewed**, nên “85% review completion” **không** có nghĩa 85% data protection controls đã pass.

### 44.4. Sự kiện bất ngờ giữa hai kỳ

Sau kỳ review, API v3 thêm supportNote vào order-status response. Event-driven schema diff tạo review task cho profile VIEW_DELIVERY_STATUS ngay dù review định kỳ tiếp theo chưa đến. Data owner xác nhận supportNote không cần cho purpose, security verifier thấy endpoint error path cũng log note raw. Các tasks:

1. Chặn raw supportNote ở output boundary, không chỉ CSS hide.
2. Kiểm repository query projection; bỏ SELECT * nếu không cần.
3. Sửa gateway/APM logs, canary/positive-negative tests.
4. Xác minh event consumers/warehouse/RAG derived copies.
5. Lập per-copy ledger nếu dữ liệu đã phát ra: Redis, logs, vendor, backup.
6. Ghi review decision ACTION_REQUIRED và linked remediation; không tự đánh compliant.

### 44.5. Một vendor mới mở OAuth scope

Support SaaS mở thêm scope đọc attachments; policy kích hoạt recipient/purpose/security review độc lập với cycle quarterly. Nếu vendor không thể enumerate historical file downloads, ghi UNKNOWN_EXTERNAL_COPIES và sponsor follow-up; không cấp phép chỉ vì OAuth app cũ đã từng được duyệt.

### 44.6. Backup và legal hold

Records owner xác định một backup đang theo approved retention và hold có hiệu lực. Calendar outcome là HELD_WITH_RESTORE_RESTRICTIONS, không phải VERIFIED_DELETED; khi hold release sẽ có trigger re-evaluate disposition. Source delete không tự xóa archive.

### 44.7. Report đầy đủ sau review

Một báo cáo chất lượng ghi: 20 expected obligations, 17 completed decisions (13 approved, 4 actions), 2 incomplete evidence, 1 overdue; review source coverage, classifier health, high-risk findings, owners, due policy, copy Unknown/HELD và next follow-up. Không công bố 100% protection khi còn unresolved issues.

### 44.8. Lợi ích lớn nhất

Không phải số cuộc họp, mà là mọi thay đổi quan trọng đều có **review đúng authority**, owner biết việc gì cần làm, các exposures đang diễn ra được contain theo incident workflow, và historical copies/retention được phân biệt minh bạch.

## 45. Anti-patterns khiến Review calendar trở thành hình thức

| Anti-pattern | Hậu quả | Thiết kế tốt hơn |
|---|---|---|
| Mỗi quý chỉ tick “No change” | Schema/vendor change bị bỏ | Periodic + event-driven triggers |
| Calendar invite = approved review | Không có evidence/decision | Source-of-truth review register |
| Đếm attendees thay completed controls | Metric không ý nghĩa | Evidence/decision states |
| Scanner không có findings = compliant | Scanner có thể chết | Source health + known limitations |
| Denominator chỉ tasks đã tạo | Missing obligations biến mất | Expected scope reconciliation |
| Risk High/Unknown chuyển thành Low | KPI đẹp giả | Trusted taxonomy/owner |
| Một cadence 90 ngày cho tất cả | Không hợp impact/obligations | Approved risk-specific rules |
| Reset due từ ngày review hoàn tất trễ | Lịch trượt mãi | Fixed vs completion-based contract |
| Scheduler chạy multi-node không unique keys | Task trùng/alert storm | Idempotent DB insert |
| Calendar UI cho tự đổi deadline | Thao túng overdue | Policy/authority/audit history |
| NULL dueAt coi là on time | Governance gap bị che | Missing due alerts |
| Business day tính bằng 24h | Sai deadline/timezone | Approved calendar resolver |
| Không test DST/month-end | Duplicates/missing cycles | Zoned calendar boundary tests |
| Scheduled review reset triggered review | Bỏ event gap | Independent cycle/episode |
| Auto-approve khi no scanner alerts | False compliance | Trusted evidence gates |
| Reviewer tự approve label downgrade high-risk | SoD yếu | Independent approval |
| Đánh exception như compliant | Residual risk biến mất | Expiry + risk portfolio |
| Risk acceptance tự renew | Permanent bypass | Scoped re-review |
| Review xong thì đóng remediation | Source/copies vẫn lỗi | Separate backlog and verified closure |
| Source row deleted = all copies erased | DLQ/backup/vendor còn | Per-copy outcomes |
| Backup HELD coi là deleted | Sai lifecycle | Hold/restore controls |
| Vendor 202 Accepted = verified disposed | Không có readback | Pending/verified separation |
| Review catalog label mà không xem API | Output raw vẫn rò | Boundary/field authorization |
| Mask UI đủ | Network/cache raw | Backend profile and tests |
| Chỉ test success HTTP | Error paths leaking | Positive/negative variants |
| Remove audit fields để giảm data | Mất Integrity/security | Necessary audit allowlist |
| RAG index không theo source ACL | Cross-tenant leakage | Retrieval policy/lineage review |
| Không thấy nonprod copies | CI/laptop raw data | Test artifact/source registry |
| Email invite chứa raw customer details | Secondary leak | Opaque refs + controlled link |
| Export dashboard cho mọi viewer | Bulk sensitive metadata exposure | Independent export authorization |
| Evidence sống mãi vì “compliance” | Data accumulation | Approved evidence retention |
| KPI chỉ chấm reviewer throughput | Rubber-stamping | Quality/risk/finding metrics |
| Không kiểm owner nghỉ việc | Unowned overdue | Authoritative owner registry |
| Review khi scanner 403 vẫn approved | Missing evidence | Blocked/partial and escalation |
| Policy đổi nhưng task chưa re-evaluate | Stale decisions | Versioned invalidation |
| Không test event loss | Missed schema/recipient changes | Periodic reconciliation |
| Chỉ review current object version | Old raw versions còn | Version/copy-aware scope |
| Không theo dõi exceptions/hard holds | Outdated residual risk | Expiry/review triggers |

## 46. Bài tập tình huống kèm gợi ý

### A. Review quý vừa xong, schema thêm rawPhone

**Hỏi:** Có chờ quý tiếp theo?

**Gợi ý:** Không nếu policy trigger schema change. Tạo triggered review và đánh purpose/recipient output profile ngay theo severity.

### B. 30 tasks đã tạo, 25 completed, còn 10 expected assets chưa có task

**Hỏi:** Tỷ lệ completion có phải 25/30?

**Gợi ý:** Tỷ lệ trên generated tasks là 25/30, nhưng **review obligation coverage** phải xét expected population 40. Có gap materialization/inventory; không gọi 83,3% enterprise reviewed.

### C. Reviewer nhấn Complete, remediation vẫn Pending

**Hỏi:** Review và control state là gì?

**Gợi ý:** Có thể COMPLETED_WITH_ACTIONS nếu decision/evidence hợp lệ; underlying control/remediation vẫn chưa Verified.

### D. High-risk exception đã hết hạn

**Hỏi:** Có tự gia hạn khi owner nghỉ việc?

**Gợi ý:** Không. Re-review/escalate tới authorized backup owner, giữ original history và residual risk; không auto-approve.

### E. Vendor trả HTTP 202 cho deletion

**Hỏi:** Đã VERIFIED_DISPOSED?

**Gợi ý:** Chưa; provider accepted là Pending. Cần actual evidence theo scope, hoặc ghi Unknown và sponsor follow-up.

### F. Backup đang legal hold

**Hỏi:** Lịch yêu cầu delete overdue, có xóa backup không?

**Gợi ý:** Không tự destructive; kiểm hold authority, restricted access, restore gate, next review sau hold release và report HELD.

### G. Monitoring không gửi schema events vì queue outage

**Hỏi:** Review tasks không phát sinh có phải không có thay đổi?

**Gợi ý:** Không. Source health alert, periodic reconciliation với authoritative schemas, tạo missed-task findings.

### H. Review due vào cuối tháng ở timezone có DST

**Hỏi:** Dùng plus 30 days có ổn không?

**Gợi ý:** Không mặc định; resolve monthly anchor và timezone/business calendar theo policy, test gap/overlap.

### I. Developer tự nâng nhãn Public cho field để pass review

**Hỏi:** Control nào thiếu?

**Gợi ý:** Trusted label provenance, independent declassification approval, source/field content evidence và audit history.

### J. Support UI che rawPhone nhưng JSON trả nguyên

**Hỏi:** Review masking pass?

**Gợi ý:** Không. Backend field-level projection/authorization và network negative tests phải đạt.

### K. Client mới có thêm approved deliveryWindow

**Hỏi:** Current field count tăng thì minimization thất bại?

**Gợi ý:** Chưa chắc. Necessary field set/purpose version có thể đổi hợp lệ; rebaseline và test correct behavior.

### L. Một source cũ decommission nhưng logs còn

**Hỏi:** Có loại khỏi calendar hoàn toàn không?

**Gợi ý:** Source active review có thể kết thúc, nhưng retained-copy/retention/deletion/hold review còn theo schedule; cần verified disposition.

### M. Chatbot RAG dùng supportNote cho purpose mới

**Hỏi:** Review nào trigger?

**Gợi ý:** Purpose/AI data flow, source labels/ACL, provider/retention và derived index copies.

### N. Data owner thiếu evidence vì scanner không OCR PDF

**Hỏi:** Kết luận file Public được không?

**Gợi ý:** Không. Content modality unknown, owner/manual review và compensating controls theo risk.

### O. Annual taxonomy review thay definition Restricted

**Hỏi:** Có sửa mọi historical review thành Compliant theo taxonomy mới?

**Gợi ý:** Không. Preserve historical policyVersions, trigger affected subjects re-review và rebaseline metrics.

### P. KPI review completion=100%, một Critical raw export public đang mở

**Hỏi:** Có thể tuyên bố data protected?

**Gợi ý:** Không. Risk/incident and remediation state độc lập review completion; phải contain và xử lý affected copies.

## 47. Lộ trình triển khai và mức trưởng thành

### 47.1. Giai đoạn 0 — lịch họp rời rạc

Nhóm có email/reminders nhưng không biết toàn bộ sources/owners, không có review population và decision evidence. Bắt đầu bằng authoritative inventory, owner registry, review types và risk policies, không xây dashboard 100% dựa trên số meetings.

### 47.2. Giai đoạn 1 — review obligations và audit tối thiểu

Mỗi subject/rule/cycle có reviewTaskRef, accountable owner, reviewer, dueAt, evidencePlan và decision. Calendar invites chỉ là projection; không chứa raw data. Có overdue/ownership alerts.

### 47.3. Giai đoạn 2 — risk-tier cadence và triggered reviews

Áp approved cadence policies, schema/vendor/label/exception events, idempotent task creation, reconciliation khi event loss, đúng timezone/business calendar và versioned decision rules.

### 47.4. Giai đoạn 3 — full data lifecycle reviews

Mở rộng sang API/SQL/events, effective rights/masking, logs, copies/backup, nonprod, SaaS, analytics/AI, retention/deletion and restore. Per-copy statuses và remediation backlog được liên kết.

### 47.5. Giai đoạn 4 — continuous assurance và closed-loop quality

Automated evidence snapshots có scan capability/freshness, approval gates, false-negative QA, synthetic negative tests, scheduler and event health, incident integration, verified remediation and recurring exception governance. Vẫn báo Unknown/Partial và residual risk.

### 47.6. Triển khai từ High-risk

Ưu tiên data paths đang exposed, external recipients, raw fields và deletion/hold deadlines. Sau đó mở rộng stable low-risk assets, tối ưu số tasks và review fatigue nhưng giữ transparency of population.

## 48. Checklist thiết kế Review calendar

### 48.1. Policy và scope

- [ ] Review types đầy đủ cho inventory, classification, purpose, controls, lifecycle và copies.
- [ ] Mỗi review subject có canonical opaque identity và version.
- [ ] Cadence theo approved risk rule, không dùng một chu kỳ cho tất cả.
- [ ] Periodic anchor và event-trigger semantics được mô tả chính xác.
- [ ] Business calendar/timezone/day-count semantics có nguồn authority.
- [ ] Source registry gồm sources unreachable, unowned và hidden copies cần follow-up.
- [ ] C/I/A, recipients, purpose, retention/hold obligations không bị gộp vào một field label.
- [ ] Exception/accepted risk có owner, scope, reason, expiry và review trigger.

### 48.2. Review task và approval

- [ ] Task có owner, reviewer, approver, dueAt, evidencePlan, policyVersion.
- [ ] Reviewer được phân quyền theo scope/tenant; SoD áp dụng nếu high-risk.
- [ ] Decision khác nhau: approved, action required, insufficient evidence, exception.
- [ ] Completed-with-actions không được gọi control compliant.
- [ ] Evidence có observedAt, source capability, trusted provenance và limitations.
- [ ] Owner nghỉ việc/role đổi tạo reassignment/escalation.
- [ ] OldDueAt và transition events còn đầy đủ khi extensions/reopens.
- [ ] Không đóng task dựa trên invitation acceptance hoặc “no alerts” đơn lẻ.

### 48.3. Technical implementation

- [ ] Expected obligation registry có nguồn ngoài task table.
- [ ] Scheduler idempotent, multi-node safe và có heartbeat.
- [ ] Event-driven triggers không làm mất fixed periodic cycle.
- [ ] Periodic reconciliation bắt missed/duplicate events.
- [ ] JSON/REST/queue metadata không chứa raw values/credentials.
- [ ] Calendar exports không lộ source names nhạy cảm hay signed evidence URL.
- [ ] Database tenant-aware authorization, audit/retention và secure exports.
- [ ] Tests bao gồm month-end/leap year/DST/holiday rules.
- [ ] Monitoring reports overdue/unknown/partial, không tô xanh khi feed chết.
- [ ] Policy changes invalidate stale reviews và trigger re-evaluation.

### 48.4. Data-control evidence

- [ ] Source labels và provenance được review sau schema/content changes.
- [ ] Field minimization, API/event/error/log outputs có positive/negative tests.
- [ ] Effective IAM/ABAC/masking/export rights có actual evidence.
- [ ] DLP rules, override, detector QA và scan health được xem xét.
- [ ] SaaS/vendor scope/region/recipient and copies có sponsor.
- [ ] CI/test/log/APM/AI/RAG and backup copies có lifecycle review.
- [ ] Retention/deletion/hold có source/copy outcomes đúng nghĩa.
- [ ] Restore/replay không re-serve deleted/corrected records trái policy.
- [ ] Không tuyên bố universal deletion khi chỉ xác minh primary source.
- [ ] Evidence và review attachments cũng có own retention/deletion controls.

## 49. Checklist vận hành và tổng kết

### 49.1. Trước kỳ review

- [ ] Chốt expected population và subject owners.
- [ ] Xác minh applicable policies, taxonomy, purposes và version.
- [ ] Xác nhận window/due theo đúng calendar/region/risk.
- [ ] Request evidence đủ sớm với vendors/platform owners.
- [ ] Kiểm scanner/connector health, pagination, modality, freshness.
- [ ] Lọc duplicate review episodes, giữ canonical lineage.
- [ ] Kiểm reviewer authority và independent approval khi cần.
- [ ] Không gửi PII/secrets trong meeting invite hoặc email.

### 49.2. Trong review

- [ ] Xác minh data needs, classified fields, C/I/A và obligations.
- [ ] Kiểm effective access, output projections, masking và data sharing.
- [ ] Bao gồm source, backup, logs, test, warehouse, external and AI copies.
- [ ] Ghi Unknown/Partial khi thiếu khả năng quan sát.
- [ ] Đánh giá purpose/recipient changes và incident triggers.
- [ ] Kết luận scoped decision từ current evidence.
- [ ] Tạo remediation finding với owner, risk, acceptance criteria và due rule.
- [ ] Không đánh APPROVED nếu chỉ có 0 scanner alerts hoặc bare checkbox.

### 49.3. Sau review

- [ ] Lưu decision/event history, approver và evidence refs an toàn.
- [ ] Follow-up remediation theo trạng thái Verified/Pending/Held/Unknown.
- [ ] Giữ residual risk/exception portfolio riêng.
- [ ] Recompute next periodic due đúng policy, không tự đẩy anchor.
- [ ] Event-driven triggers và alerts tiếp tục hoạt động.
- [ ] Owner/vendor/dependency gaps có escalation.
- [ ] Dashboard tách completed reviews, control passed và verified remediations.
- [ ] Metrics nêu expected denominator, source health, overdue và risk tiers.
- [ ] Review evidence có retention/hold/access/export policies.
- [ ] Nếu policy/source/recipient đổi, trigger re-review kịp thời.
- [ ] Báo rõ giới hạn kiểm chứng và việc còn cần xử lý.
- [ ] Hoàn thành bài STEP 4 không tự được gọi là Content QA học thuật hoặc production compliance audit.

---

**Điểm cần ghi nhớ:** **Review calendar** là cơ chế vận hành quản trị dữ liệu **theo lịch định kỳ lẫn theo sự kiện**, kết nối **data inventory → classification/label provenance → purpose/field minimization → effective access/masking/DLP/sharing → logs/test/AI/vendor/backup → retention/deletion/restore**. Một kỳ review có giá trị khi có **subject/scope/version, accountable owner, approved due rule, current evidence, authorized decision và action closure path**, chứ không phải vì cuộc họp đã diễn ra. Cần tách bạch **review completion, control compliance, risk acceptance, remediation verified, copy disposition Pending/Held/Unknown**; không coi deadline bị sửa, scanner ngừng gửi findings hoặc nguồn unreachable là thành tích. Lịch có thể đặt nhịp riêng cho từng risk tier, nhưng **incident và thay đổi quan trọng phải tạo trigger ngay**, còn scheduler/event ingestion phải được kiểm bằng idempotency, timezone và reconciliation. Cuối cùng, chính calendar, dashboard, notifications và evidence cũng phải **tối thiểu hóa thông tin nhạy cảm, phân quyền và có retention**, để công tác governance không tạo thêm rủi ro dữ liệu.





