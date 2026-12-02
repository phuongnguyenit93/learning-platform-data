# Đồng bộ công cụ quản lý sự cố với hệ thống quản lý công việc

Incident management và work management phục vụ hai mục tiêu khác nhau nhưng cần nối liền trong cùng quy trình. Incident system giúp đội ứng cứu xác định severity, chỉ huy, trạng thái khôi phục, tác động và timeline. Work management system giúp biến những việc cần làm thành work item có owner, deadline, dependency, priority và tiến độ. Nếu hai hệ thống không đồng bộ, action item có thể bị quên sau khi incident đóng; nếu đồng bộ thiếu kiểm soát, một thay đổi trạng thái task có thể vô tình đóng incident hoặc một bản cập nhật cũ có thể ghi đè quyết định mới của Incident Commander.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn thiết kế tích hợp giữa incident management và hệ thống quản lý công việc như Jira, ServiceNow, Azure DevOps, Linear hoặc công cụ nội bộ. Trọng tâm là mô hình entity, liên kết incident/task/problem/change/postmortem action, source of truth theo từng trường, ánh xạ status/severity/priority, ownership và SLA, đồng bộ một chiều/hai chiều, webhook/API/polling, idempotency, retry, conflict resolution, quyền truy cập, audit và vận hành integration.

> **Nguyên tắc:** Incident là hồ sơ điều phối ứng cứu; work item là cam kết thực hiện một hành động. Liên kết chúng để giữ ngữ cảnh và trách nhiệm, nhưng không làm hai trạng thái trở thành một. Mỗi trường cần một nguồn có thẩm quyền, mỗi lần đồng bộ cần correlation/idempotency, và mỗi lỗi tích hợp cần được nhìn thấy, retry hoặc đưa vào hàng chờ xử lý.

Tên công cụ, field, status, SLA và payload trong bài là ví dụ đào tạo. Jira, ServiceNow, Azure DevOps, Linear và các nền tảng nội bộ có mô hình API, quyền và workflow khác nhau. Không áp dụng cấu hình mẫu trực tiếp vào production; cần xác minh schema, connector, quyền, chính sách thay đổi và owner của từng hệ thống.

## 1. Vì sao cần tích hợp incident management với work management?

Trong incident, đội có thể tạo nhiều loại hành động:

- Khắc phục ngay để khôi phục dịch vụ;
- Điều tra nguyên nhân hoặc xác minh giả thuyết;
- Sửa dữ liệu, cấu hình, code hoặc hạ tầng;
- Theo dõi residual risk sau khi service đã ổn định;
- Viết postmortem và thực hiện corrective/preventive actions;
- Cải thiện alert, runbook, test, capacity hoặc quy trình;
- Tạo problem/change request hoặc công việc tuân thủ.

Incident system thường tối ưu cho tốc độ ứng cứu, severity, timeline, commander và communications. Work management system thường tối ưu cho backlog, assignment, sprint/project, dependencies, estimate, due date, approval và báo cáo tiến độ.

Tích hợp đúng giúp mỗi action item có work item theo dõi được; người chịu trách nhiệm và deadline không mất khi incident chuyển resolved; quản lý nhìn thấy remediation backlog và việc quá hạn; responder mở từ incident sang task và quay lại được; postmortem action đo được tỷ lệ hoàn thành; thay đổi liên quan incident đi qua change workflow.

Không phải mọi alert hay ghi chú trong timeline đều cần tạo task. Chỉ tạo work item cho việc cần owner, kết quả và theo dõi sau thời điểm hiện tại.

## 2. Phân biệt các entity trước khi thiết kế mapping

| Entity | Mục đích | Ví dụ |
|---|---|---|
| **Incident** | Điều phối ứng cứu một sự kiện gây hoặc có nguy cơ gây gián đoạn | Checkout SEV2 |
| **Task/Work item** | Một hành động có người thực hiện và kết quả mong đợi | Tăng capacity database |
| **Bug/Defect** | Lỗi sản phẩm hoặc kỹ thuật cần sửa | Retry handler tạo duplicate |
| **Problem** | Điều tra nguyên nhân gốc hoặc nhóm incident lặp lại | Connection pool exhaustion |
| **Change request** | Thay đổi có kiểm soát đối với production | Nâng giới hạn connection |
| **Postmortem action** | Hành động cải tiến sau incident | Thêm alert cho queue age |
| **Epic/Initiative** | Nhóm nhiều work item theo mục tiêu lớn | Reliability improvement Q1 |
| **Release/Deployment** | Đợt phát hành chứa thay đổi | Checkout API v3.8 |

Một incident có thể liên kết nhiều task, problem, change và postmortem action. Một task có thể liên kết nhiều incident nếu nó là remediation chung, nhưng cần ghi rõ quan hệ và không nhân bản công việc chỉ để tạo cảm giác mỗi incident có một task riêng.

## 3. Chọn mô hình liên kết

### 3.1. Incident là parent hay chỉ là reference?

| Mô hình | Cách tổ chức | Phù hợp khi |
|---|---|---|
| **Incident as parent** | Incident trở thành parent/container của các task | Work system hỗ trợ quan hệ parent-child rõ |
| **Linked records** | Incident và work item là entity độc lập, nối bằng relation/reference | Hai hệ thống có workflow và quyền riêng |
| **Incident project/epic** | Tạo project/epic cho một incident lớn, task nằm dưới | Incident kéo dài, nhiều team/workstream |

Không ép incident vào loại issue bug nếu workflow của work system không phản ánh đúng severity, commander và incident state. Tương tự, không dùng epic thay incident nếu cần timeline, paging, impact và audit riêng.

### 3.2. Quan hệ cần được biểu diễn rõ

Một relation có thể là:

- caused_by — incident có liên hệ với defect/problem;
- mitigated_by — task/change đã góp phần giảm tác động;
- remediated_by — work item khắc phục nguyên nhân;
- follow_up — hành động còn lại sau incident;
- documents — work item chứa phân tích/evidence;
- duplicates — task trùng đã được hợp nhất;
- blocks / blocked_by — dependency giữa các công việc.

Tên relation phụ thuộc hệ thống; giữ semantic nhất quán trong integration layer.

### 3.3. Một incident có nhiều task, không phải một task cho mọi alert

Ví dụ incident database có thể có task cho platform, application, data, security và customer communications. Một alert mới cùng nguyên nhân có thể được append vào incident hiện tại mà không tạo thêm một project/task set hoàn toàn mới.

## 4. Xác định source of truth theo từng trường

Đây là quyết định quan trọng nhất trong tích hợp hai chiều. Không nên để hai hệ thống cùng ghi một trường mà không có quy tắc ưu tiên.

| Trường | Nguồn đề xuất | Quy tắc |
|---|---|---|
| Incident severity | Incident system / IC | Work system chỉ hiển thị hoặc nhận snapshot |
| Incident state | Incident system / IC | Không tự đóng incident khi task hoàn tất |
| Commander | Incident system | Có thể map sang assignee/watchers nhưng không thay owner incident |
| Incident impact/scope | Incident system | Work item tham chiếu scope liên quan |
| Work item status | Work management system / task owner | Đồng bộ về incident dưới dạng progress |
| Work item assignee | Work management system / team owner | Không tự đổi commander |
| Due date | Work management system, theo SLA/policy | Incident chỉ hiển thị deadline và overdue |
| Work priority | Work management system | Không suy ra severity incident trực tiếp |
| Postmortem action acceptance | Incident/problem governance | Work item status là evidence tiến độ, không phải approval |
| Change approval | Change management system | Task hoàn thành không thay approval |
| Resolution summary | Incident system | Work item có thể cung cấp implementation notes |

Source of truth có thể khác nhau theo trường. Ghi mapping này trong integration contract và quản lý phiên bản.

### 4.1. Không đồng nhất severity và priority

Severity mô tả mức ảnh hưởng của incident; priority của task mô tả thứ tự xử lý công việc trong backlog. Một incident SEV1 có thể tạo task có priority khác nhau theo deadline, dependency và effort; một task priority cao có thể không liên quan incident đang active.

### 4.2. Không đồng nhất incident state và task status

Incident RESOLVED không có nghĩa mọi remediation task DONE. Task DONE không có nghĩa incident RESOLVED. Postmortem action có thể kéo dài nhiều tuần sau khi service đã ổn định.

## 5. Mapping status giữa hai hệ thống

### 5.1. Tách state machine

Ví dụ state machine incident:

```text
TRIGGERED -> ACKNOWLEDGED -> INVESTIGATING
          -> MITIGATING -> MONITORING -> RESOLVED
                                  \-> REOPENED
```

Ví dụ state machine work item:

```text
BACKLOG -> READY -> IN_PROGRESS -> IN_REVIEW -> DONE
                    \-> BLOCKED
                    \-> CANCELLED
```

Không map trực tiếp RESOLVED = DONE. Một incident có thể resolved trong khi task còn open; một task done có thể chỉ là một phần mitigation.

### 5.2. Mapping nên là projection có ngữ nghĩa

| Incident event/state | Work system action | Ghi chú |
|---|---|---|
| Incident declared | Tạo linked work item nếu có action cụ thể | Không nhất thiết tạo task rỗng |
| Mitigation assigned | Tạo task có owner và target | Liên kết incident ID |
| Incident monitoring | Cập nhật context/impact trên task liên quan | Task vẫn theo workflow riêng |
| Incident resolved | Append resolution reference | Không tự đóng task |
| Postmortem approved | Tạo corrective actions | Có owner/deadline |
| Task blocked | Gửi progress signal về incident/problem record | Không tự đổi incident severity |
| Task done | Ghi completion evidence/link | Không tự kết luận root cause đã được khắc phục |
| Incident reopened | Thông báo và liên kết work item hiện hành | Đánh giá scope, không tạo duplicate vô điều kiện |

### 5.3. State mapping phải hỗ trợ trạng thái không tương đương

Một số work system không có trạng thái MONITORING hoặc REOPENED. Dùng custom field hoặc relation metadata thay vì ép vào IN_PROGRESS mà không ghi lý do.

## 6. Severity, priority, SLA và deadline

### 6.1. Mapping có chủ đích

Có thể định nghĩa policy để gợi ý priority hoặc due date cho task được tạo từ incident, dựa trên severity incident tại thời điểm tạo; business criticality của hệ thống; mức độ rủi ro còn lại; work item type; regulatory/customer commitment; dependency và thời gian cần thiết; change window và release cadence.

Mapping chỉ tạo giá trị khởi đầu. Task owner/manager có thể cần điều chỉnh theo policy; mọi thay đổi phải lưu actor và reason.

### 6.2. Không sao chép deadline một cách mù quáng

Một incident SEV1 không có nghĩa mọi postmortem action đều phải hoàn thành trong một giờ. Tách thời hạn mitigation trong incident; thời hạn corrective action; SLA phản hồi/nhận task; due date theo risk/priority; deadline pháp lý/khách hàng nếu có.

### 6.3. Escalation khi task quá hạn

Quy tắc overdue nên phân biệt task đang active incident và task follow-up. Với task active incident, escalation có thể quay về IC/lead. Với postmortem action, escalation theo action owner, manager hoặc risk owner. Không page on-call mỗi lần backlog task quá hạn nếu policy không yêu cầu.

## 7. Ownership và assignment

### 7.1. Tách vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander** | Điều phối incident, quyết định severity/state và ưu tiên ứng cứu |
| **Incident lead/technical lead** | Phân tích và điều phối mitigation |
| **Work item assignee** | Thực hiện công việc cụ thể |
| **Work item owner/team lead** | Chịu trách nhiệm tiến độ và nguồn lực |
| **Data/business owner** | Chấp nhận kết quả nghiệp vụ/risk |
| **Change approver** | Phê duyệt thay đổi production |
| **Problem manager** | Điều phối điều tra nguyên nhân hệ thống và remediation dài hạn |

Một người có thể giữ nhiều vai trò, nhưng record phải thể hiện rõ vai trò nào đang được đảm nhiệm.

### 7.2. Tránh assignment rỗng

Nếu work item được tạo tự động mà chưa xác định assignee, cần gán owning team/queue và due date triage theo policy. Không gán ngẫu nhiên cho người đang trực incident nếu họ không phải người thực hiện remediation.

### 7.3. Ownership handoff

Khi task chuyển team hoặc assignee, đồng bộ cần giữ lịch sử người giao/nhận, thời điểm, reason và acceptance nếu quy trình yêu cầu. Chỉ thay assignee trong work system không nên âm thầm thay incident commander.

## 8. Tạo work item từ incident và postmortem

### 8.1. Khi nào tạo task?

Tạo task khi có hành động cụ thể; kết quả nghiệm thu; owner hoặc owning team; deadline/target; dependency hoặc approval; evidence hoặc liên kết incident.

Không tạo task cho mọi câu hỏi điều tra tạm thời nếu chưa rõ deliverable. Ghi giả thuyết trong incident timeline; chuyển thành task khi đã có việc cần theo dõi.

### 8.2. Nội dung work item tối thiểu

Một task liên kết incident nên có:

- Tiêu đề theo hành động và kết quả;
- Incident ID và incident link;
- Problem/postmortem reference nếu có;
- Impact/risk cần giảm;
- Acceptance criteria có thể kiểm chứng;
- Owner/team, priority, due date;
- Dependencies và change requirement;
- Evidence/implementation link;
- Update cadence hoặc escalation rule.

Ví dụ tiêu đề tốt: “Thêm kiểm tra idempotency cho payment capture retry”. Tiêu đề mơ hồ như “Fix incident” không đủ để giao việc.

### 8.3. Chuyển postmortem actions thành backlog

Postmortem action nên có loại Prevent recurrence, Reduce blast radius, Improve detection, Improve response, Improve recovery, Improve data integrity hoặc Improve communication/governance.

Mỗi action có expected outcome, owner, due date, priority/risk, verification method và incident reference. Đừng tạo một task “improve reliability” chung chung để thay cho các hành động cụ thể.

## 9. Một chiều hay hai chiều?

### 9.1. One-way sync

Ví dụ: incident system tạo task trong work system và sau đó chỉ nhận status/progress về.

Ưu điểm: ít xung đột, quyền sở hữu rõ, dễ audit. Nhược điểm: một số thay đổi trong work system có thể cần cập nhật thủ công hoặc qua luồng riêng.

### 9.2. Bidirectional sync

Cho phép cập nhật một số field ở cả hai phía. Chỉ dùng khi có source of truth theo từng field; conflict resolution rõ; version/updated_at/actor; idempotency và loop prevention; audit và ownership; đã kiểm thử stale update, duplicate webhook và partial failure.

Không bật đồng bộ hai chiều cho mọi field theo mặc định. Chọn một tập field nhỏ, có semantics rõ.

### 9.3. Field ownership matrix

| Field | Incident → Work | Work → Incident |
|---|---|---|
| Incident ID/link | Create/set | Read-only reference |
| Incident severity | Set snapshot | Không ghi ngược |
| Incident state | Set context | Không ghi ngược |
| Task status | Không quản lý sau create | Sync progress |
| Task assignee | Có thể gợi ý team | Sync assignee nếu policy |
| Task due date | Có thể đề xuất | Sync deadline đã xác nhận |
| Acceptance evidence | Có thể link | Append completion reference |
| Resolution summary | Read-only context | Không tự sửa incident resolution |

### 9.4. Không để sync loop

Nếu Incident system update work item, webhook từ work system quay lại không được tạo thêm một update giống hệt. Dùng integration actor ID, source system, event ID, idempotency key và field-level diff. Bỏ qua event do chính integration vừa phát nếu payload/version không đổi, nhưng vẫn ghi audit theo policy.

## 10. Kiến trúc tích hợp

### 10.1. API/webhook trực tiếp

Phù hợp khi volume thấp hoặc cần tích hợp đơn giản. Cần authentication, schema validation, rate limit, timeout, retry, idempotency và error queue.

### 10.2. Event bus/integration service

Phù hợp khi nhiều incident/work systems, cần decoupling, durable buffering, mapping/versioning tập trung và observability. Cần vận hành consumer, DLQ, replay, ordering và schema registry.

### 10.3. iPaaS/no-code workflow

Phù hợp để nối SaaS nhanh. Cần version workflow, secrets, owner, environment separation, test, error branch, retry và audit. Workflow quan trọng với incident không nên chỉ có một người tạo và không có quy trình review.

### 10.4. Kiến trúc tham khảo

```mermaid
flowchart LR
    I["Incident system"] --> O["Outbox / integration gateway"]
    O --> Q["Durable queue"]
    Q --> M["Mapping + policy service"]
    M --> W["Work management API"]
    W --> H["Webhook / event stream"]
    H --> C["Correlation + idempotency"]
    C --> M
    M --> I
    M --> A["Audit / metrics / DLQ"]
```

Integration gateway giữ mapping và state đồng bộ. Incident và work system vẫn là nguồn dữ liệu gốc cho các trường thuộc quyền sở hữu của chúng.

## 11. Data contract và field mapping

### 11.1. Mapping phải có version

Ví dụ mapping contract:

```yaml
mapping_version: incident-work-v1

entities:
  incident:
    external_type: incident
    key: incident_id
  work_item:
    external_type: task
    key: work_item_id

links:
  - relation: follow_up
    from: incident.incident_id
    to: work_item.work_item_id

field_ownership:
  incident.severity: incident_system
  incident.state: incident_system
  work_item.status: work_system
  work_item.assignee: work_system
  work_item.due_date: work_system

status_projection:
  incident.RESOLVED: append_resolution_reference
  work_item.BLOCKED: append_progress_event
  work_item.DONE: append_completion_evidence

controls:
  idempotency_required: true
  preserve_source_event_id: true
  audit_all_mutations: true
```

Đây là cấu hình minh họa. Schema thật cần validate field type, required/optional, enum, relation, permissions và version compatibility.

### 11.2. Lưu mapping hai chiều một cách rõ ràng

Giữ bảng/link registry gồm internal incident ID, external work item ID, relation type, source system, mapping version, created_at, last_synced_at, last_source_event_id, sync state và error. Không chỉ dựa trên title hoặc URL để tìm lại record.

### 11.3. Custom fields và taxonomy

Định nghĩa các field như incident ID, severity snapshot, affected service, postmortem reference, corrective action type và risk. Tránh tạo quá nhiều custom fields trùng ý nghĩa; dùng controlled vocabulary và owner cho taxonomy.

## 12. Idempotency, retry và xử lý duplicate

### 12.1. Create task phải idempotent

Webhook có thể được gửi lại; API timeout có thể xảy ra sau khi task đã tạo. Trước retry create, tìm theo external correlation key hoặc idempotency key. Một khóa có thể gồm incident ID + action ID + work system project/tenant.

Không dùng task title làm unique key; hai action có thể cùng tên nhưng khác scope.

### 12.2. Retry có backoff và giới hạn

Lỗi mạng/429/5xx có thể retry với exponential backoff và jitter theo retry budget. Lỗi validation/permission/schema thường không tự retry liên tục; chuyển vào DLQ hoặc integration error queue để owner sửa.

### 12.3. Duplicate resolution

Nếu duplicate đã tạo:

1. Giữ lại audit và external IDs;
2. Xác định record canonical;
3. Kiểm tra task nào đã có comment/assignment/progress;
4. Chọn merge/close duplicate theo quyền;
5. Cập nhật link registry;
6. Ghi incident timeline và thông báo owner bị ảnh hưởng.

Không xóa duplicate âm thầm vì có thể mất lịch sử và assignment.

## 13. Conflict resolution và stale updates

### 13.1. Version-aware update

Mỗi event/update nên có source version, updated_at, actor và source system. Nếu nhận update cũ hơn phiên bản đã xử lý, bỏ qua hoặc đưa vào conflict queue theo policy. Timestamp một mình có thể không đủ khi clock skew hoặc hệ thống có eventual consistency.

### 13.2. Field-level merge

Nếu incident state do incident system quản lý và task status do work system quản lý, cập nhật độc lập hai field. Không dùng last-write-wins cho toàn bộ record.

### 13.3. Conflict cần human review khi ảnh hưởng governance

Ví dụ: work system đánh dấu task DONE nhưng acceptance criteria chưa được verifier chấp nhận; task bị đóng do duplicate trong khi incident vẫn cần remediation; incident được reopen sau khi task đã archived. Integration nên ghi conflict và yêu cầu owner xác nhận, không tự suy diễn.

### 13.4. Audit conflict

Lưu giá trị trước/sau, nguồn, actor, timestamp, mapping version, rule đã áp dụng và quyết định giải quyết. Nếu một hệ thống không thể cung cấp actor/version, giảm phạm vi bidirectional sync.

## 14. Webhook, polling và event delivery

### 14.1. Webhook

Webhook giảm độ trễ nhưng có thể duplicate, đến sai thứ tự hoặc timeout. Xác thực signature/OAuth/mTLS, kiểm tra event ID, schema version, timestamp, replay protection và payload size. Acknowledge nhanh sau khi lưu bền vững; xử lý mapping async.

### 14.2. Polling/reconciliation

Polling có thể phát hiện event bị mất hoặc webhook lỗi. Dùng updated_since/cursor/sequence nếu API hỗ trợ, page size và rate limit hợp lý. Không poll toàn bộ backlog quá thường xuyên.

### 14.3. Hybrid

Dùng webhook cho near-real-time, polling định kỳ để reconcile. Ghi last successful cursor, lag và số record kiểm tra. Khi webhook outage, polling phải có thể bắt kịp mà không tạo duplicate.

### 14.4. Ordering và deletion

Không giả định event luôn đến theo thứ tự. Cần version guard. Khi task bị xóa/archive, ghi tombstone/reference và xử lý theo policy; không tự xóa incident link hoặc mất evidence.

## 15. Security, privacy và permission mapping

### 15.1. Least privilege

Integration identity chỉ có quyền cần thiết: tạo task, cập nhật field được phép, thêm relation/comment hoặc đọc status. Không cấp admin token chung cho incident và work systems.

### 15.2. Permission mismatch

Một responder có thể xem incident nhưng không có quyền xem task/project; một task có thể chứa customer data không nên chia sẻ trong incident channel. Kiểm tra audience/role khi tạo link và không copy nội dung nhạy cảm sang hệ thống có quyền rộng hơn.

### 15.3. Data minimization

Chỉ đồng bộ incident ID, summary, service, severity snapshot, impact summary đã được phép, action, acceptance criteria và references. Không sao chép raw logs, secrets, customer payload hoặc toàn bộ timeline sang backlog.

### 15.4. Audit và token lifecycle

Lưu integration actor, token identity/reference, action, target, timestamp, result và request ID. Secret nằm trong vault/secret manager; có rotation, expiry, revocation và alert trước khi credential hết hạn.

## 16. Change management và task execution

Work item có thể yêu cầu production change. Task DONE không đồng nghĩa change đã được approve hoặc triển khai thành công.

Workflow nên liên kết work item tới change request; change request tới approver/risk/maintenance window; change request tới deployment ID; deployment tới runtime version/evidence; incident tới mitigation/result; post-change validation tới task acceptance.

Nếu change bị rollback, work item phải phản ánh outcome và incident record phải nhận evidence. Không tự đóng task chỉ vì pipeline báo success nếu runtime validation chưa đạt.

## 17. Postmortem action lifecycle

### 17.1. Từ finding tới verified completion

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted
    Proposed --> Rejected
    Accepted --> Ready
    Ready --> InProgress
    InProgress --> Blocked
    Blocked --> InProgress
    InProgress --> Implemented
    Implemented --> Verified
    Implemented --> Rework
    Rework --> InProgress
    Verified --> [*]
```

Tên state có thể khác trong work system. Cần phân biệt implementation complete với verified effective.

### 17.2. Acceptance criteria

Ví dụ action “Thêm alert khi CDC lag vượt ngưỡng” cần rule được version control; test alert firing/resolved; routing đúng team; runbook link hợp lệ; tabletop hoặc controlled test chứng minh người trực nhận được; owner xác nhận và evidence được gắn vào work item.

### 17.3. Đo hiệu quả, không chỉ đếm task DONE

Theo dõi recurrence, detection time, blast radius, recovery time, data integrity findings và alert precision sau khi action verified. Một task done nhưng không giảm rủi ro thì cần xem lại.

## 18. Failure handling và vận hành integration

| Failure | Hậu quả | Xử lý |
|---|---|---|
| Incident API unavailable | Không có context nguồn | Buffer outbox, retry, giữ incident ID |
| Work system API unavailable | Task không tạo/cập nhật | Durable queue, DLQ, retry và visible pending |
| Webhook duplicate | Tạo task/comment trùng | Event ID/idempotency registry |
| Schema drift | Mapping fail hoặc mất field | Contract validation, version pinning, quarantine |
| Permission revoked | Sync bị từ chối | Credential alert, owner và controlled rotation |
| Rate limit | Backlog tăng | Backoff, concurrency control, priority queue |
| Partial success | Task tạo nhưng link registry chưa lưu | Reconcile by idempotency/correlation key |
| Conflicting update | Field bị ghi đè | Field ownership, version guard, conflict queue |
| Task archived/deleted | Broken link | Tombstone, archive reference, link health |
| Integration loop | Updates lặp giữa hai hệ thống | Source event ID, integration actor, no-op detection |
| Audit sink unavailable | Không truy vết được thay đổi | Durable spool, alert và hạn chế mutation |

Mọi trạng thái pending/error cần hiển thị trên dashboard integration. Không để task creation fail âm thầm trong lúc incident đang active.

## 19. Runbook xử lý đồng bộ

### 19.1. Quy trình vận hành

1. Xác định incident ID, action ID và external work item ID.
2. Kiểm tra integration health, credentials, rate limit và queue lag.
3. Kiểm tra source of truth của field bị lệch.
4. Tìm event ID/idempotency key để biết đã xử lý hay chưa.
5. Đọc error class: transient, validation, permission, conflict hay permanent.
6. Sửa mapping/permission/schema theo change control nếu cần.
7. Replay event an toàn từ DLQ hoặc reconcile bằng polling.
8. Xác minh link registry, field values, relation và audit.
9. Thông báo owner nếu task/assignment/deadline thay đổi.
10. Ghi incident timeline và đóng integration error khi đã xác minh.

### 19.2. Điều kiện dừng

Pause sync khi phát hiện field source of truth sai, duplicate mutation tăng, mapping version lỗi, token compromise, permission leak, sync loop hoặc audit không ghi được. Giữ event trong durable queue/DLQ và chuyển sang manual workflow đã định nghĩa.

### 19.3. Manual fallback

Khi integration unavailable, tạo work item theo template được duyệt, ghi external ID vào incident record, đánh dấu sync state manual, người thực hiện và thời gian. Khi integration hoạt động lại, reconcile để tránh tạo duplicate. Manual fallback cần audit như automation.

## 20. Chỉ số đánh giá tích hợp

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| **Work item creation latency** | Từ action accepted tới task created | Phân biệt active incident và follow-up |
| **Link coverage** | Tỷ lệ action items có work item/reference hợp lệ | Không tạo task rỗng để tăng tỷ lệ |
| **Sync success rate** | Tỷ lệ event được áp dụng đúng | Tách retry thành công và lỗi |
| **Sync lag** | Độ trễ event → target update | Theo dõi theo hệ thống/priority |
| **Duplicate work item rate** | Task trùng do retry/correlation sai | Phân loại nguyên nhân |
| **Conflict rate** | Field updates xung đột | Đánh giá source-of-truth design |
| **Overdue remediation rate** | Action quá hạn | Phân theo risk/owner |
| **Verified action rate** | Action được kiểm tra hiệu quả | Khác với task status DONE |
| **Integration error age** | Thời gian lỗi sync chưa xử lý | Có escalation và owner |
| **Postmortem action closure** | Tỷ lệ corrective action hoàn thành/verified | Theo dõi recurrence và risk reduction |

Không tối ưu sync success bằng cách bỏ qua event lỗi. Cần đo cả completeness, correctness, timeliness và khả năng truy vết.

## 21. Ví dụ payload tạo work item từ incident

JSON minh họa:

```json
{
  "event_id": "evt-action-204",
  "event_type": "INCIDENT_ACTION_ACCEPTED",
  "incident_id": "INC-2026-EXAMPLE-042",
  "action_id": "ACT-017",
  "mapping_version": "incident-work-v1",
  "source_system": "incident-management",
  "occurred_at": "2026-12-01T11:30:00Z",
  "work_item": {
    "type": "task",
    "title": "Add idempotency guard to payment capture retry",
    "description": "Prevent duplicate capture when provider response is uncertain.",
    "priority": "high",
    "owning_team": "payments-platform",
    "due_at": "2026-12-08T17:00:00Z",
    "acceptance_criteria": [
      "Same business intent cannot create a second capture",
      "Provider reconciliation is recorded",
      "Retry behavior is covered by tests"
    ]
  },
  "links": [
    {
      "relation": "follow_up",
      "target": "INC-2026-EXAMPLE-042"
    }
  ],
  "idempotency_key": "INC-2026-EXAMPLE-042:ACT-017:work-system"
}
```

Payload thực cần xác thực caller, validate enums, escape text, kiểm tra quyền project/team và không chứa raw log/secret/customer payload.

## 22. Tám tình huống luyện tập

### Tình huống A — Incident resolved nhưng task remediation còn open

**Quan sát:** Service ổn định, nhưng action sửa retry handler chưa triển khai.

**Xử lý:** Giữ incident resolved theo policy, task tiếp tục open với owner/deadline và risk; dashboard remediation hiển thị residual work.

### Tình huống B — Task DONE nhưng acceptance chưa được xác minh

**Quan sát:** Developer đóng task sau khi merge code, chưa có production validation.

**Xử lý:** Map status thành implemented, chưa verified; yêu cầu verifier/evidence trước khi đóng corrective action.

### Tình huống C — Webhook gửi lại tạo duplicate task

**Quan sát:** Work API đã tạo task nhưng response timeout; retry tạo bản thứ hai.

**Xử lý:** Query bằng idempotency key/correlation; chọn canonical record, giữ audit và xử lý duplicate theo quyền.

### Tình huống D — Work item priority cao hơn incident severity

**Quan sát:** Task security remediation được đặt highest trong backlog dù incident ban đầu SEV3.

**Xử lý:** Giữ hai taxonomy riêng; không suy ra severity incident từ priority task.

### Tình huống E — Work system ghi đè incident state

**Quan sát:** Bidirectional sync map task Done sang incident Resolved.

**Xử lý:** Dừng rule sai; khôi phục incident state từ nguồn có thẩm quyền; chuyển sang field ownership mapping và audit.

### Tình huống F — Permission mismatch

**Quan sát:** Integration bot tạo task trong project công khai, description chứa impact summary nhạy cảm.

**Xử lý:** Giới hạn access, redaction, đánh giá exposure theo policy, sửa project mapping và token scope.

### Tình huống G — Work system unavailable trong incident SEV1

**Quan sát:** Task API không hoạt động; action item cần theo dõi ngay.

**Xử lý:** Dùng manual fallback template trong incident record, giữ action ID và reconcile sau; không trì hoãn mitigation chỉ vì task chưa tạo.

### Tình huống H — Postmortem action quá hạn và incident tái diễn

**Quan sát:** Corrective action bị blocked nhiều tuần; cùng lỗi xảy ra lại.

**Xử lý:** Escalate owner/risk manager, liên kết incident mới với problem/action cũ, đánh giá priority và hiệu quả governance.

## 23. Diễn tập và postmortem

### 23.1. Sáu bài tabletop

**Bài tập A — Tạo task khi incident đang active.** Nhóm xác định action nào cần task, owner, deadline, relation và acceptance criteria.

**Bài tập B — Incident resolved, remediation chưa xong.** Nhóm chứng minh incident state và task state được giữ riêng, residual risk có owner.

**Bài tập C — Webhook duplicate và stale update.** Nhóm dùng idempotency key, version guard và conflict queue để không tạo task trùng/ghi đè.

**Bài tập D — Work system unavailable.** Nhóm vận hành manual fallback, lưu external reference và reconcile khi hệ thống hoạt động lại.

**Bài tập E — Task DONE nhưng hiệu quả chưa chứng minh.** Nhóm thiết kế verification gate và chỉ số recurrence/risk reduction.

**Bài tập F — Quyền truy cập sai.** Nhóm xử lý data minimization, project permissions, token rotation và audit.

### 23.2. Câu hỏi postmortem

- Incident action có được chuyển thành work item đủ cụ thể?
- Source of truth theo field có được định nghĩa?
- Severity và priority có bị trộn?
- Incident state có bị task status thay đổi?
- Task có owner, acceptance criteria, deadline và dependency?
- Duplicate webhook/partial success có được xử lý idempotent?
- Conflict/stale update có version guard?
- Work item permissions có phù hợp incident data classification?
- Manual fallback có audit và reconcile?
- Postmortem action DONE có được verified?
- Overdue action có escalation và risk owner?
- Integration health/lag/error có dashboard và alert?

Hành động cải tiến nên có owner, deadline và tiêu chí nghiệm thu: mapping contract versioning, idempotency registry, field ownership matrix, task template, manual fallback, access review, conflict dashboard, verified-action gate và remediation governance. Tập trung vào thiết kế hệ thống và quy trình, không quy lỗi cho cá nhân.

## 24. Checklist triển khai

- [ ] Phân biệt incident, task, bug, problem, change, postmortem action và epic.
- [ ] Chọn mô hình parent/link/project phù hợp với hai workflow.
- [ ] Relation có semantic rõ và link registry giữ external IDs.
- [ ] Source of truth được định nghĩa theo từng field.
- [ ] Severity incident tách biệt priority work item.
- [ ] Incident state tách biệt task status.
- [ ] Status mapping hỗ trợ state không tương đương và không tự đóng incident.
- [ ] Task có action, acceptance criteria, owner/team, deadline và incident reference.
- [ ] Postmortem actions có verification criteria và risk owner.
- [ ] Assignment/handoff lưu actor, timestamp và acceptance.
- [ ] One-way/bidirectional sync được chọn có chủ đích.
- [ ] Idempotency, retry/backoff, event ordering và loop prevention được triển khai.
- [ ] Conflict resolution dùng field ownership/version guard.
- [ ] Webhook có polling/reconciliation fallback.
- [ ] DLQ/error queue có owner, dashboard và replay runbook.
- [ ] Integration identity dùng least privilege, secret rotation và audit.
- [ ] Data minimization và project permissions bảo vệ incident context.
- [ ] Change approval/deployment evidence được liên kết đúng lifecycle.
- [ ] Manual fallback hoạt động khi một hệ thống unavailable.
- [ ] Metrics đo sync lag, duplicate, conflict, overdue và verified action.
- [ ] Có contract tests, failure injection, tabletop và canary rollout.
- [ ] Postmortem actions được theo dõi đến khi hiệu quả được xác minh.

**Ghi nhớ:** Tích hợp tốt biến quyết định và bài học trong incident thành công việc có owner, deadline và bằng chứng hoàn tất. Giữ incident và task là hai entity riêng, xác định source of truth theo từng trường, đồng bộ có idempotency/version/audit, và theo dõi corrective action tới khi hiệu quả được xác minh. Một incident có thể đã resolved trong khi remediation còn mở; một task có thể DONE trong khi incident vẫn đang điều tra.
