# Sửa runbook, quyền truy cập và quy trình phối hợp bị thiếu

Sau một incident, postmortem có thể ghi ba hành động: cập nhật runbook vì responder không biết bước kiểm tra tiếp theo; sửa quyền truy cập vì người trực không thể xem log hoặc thực hiện thao tác được phê duyệt; và xác định lại owner vì hai nhóm cùng chờ nhóm kia xử lý dependency. Nếu chỉ viết ba action item chung chung rồi đóng incident, các thiếu sót có thể lặp lại ở lần ứng cứu sau.

Một runbook được bổ sung vài dòng nhưng không có người sở hữu, không có cách xác minh và chứa đường dẫn đã lỗi thời vẫn không giúp responder. Một quyền truy cập được cấp rộng để giải quyết sự cố có thể tạo rủi ro lâu dài nếu không giới hạn thời gian và không thu hồi. Một sơ đồ phối hợp có tên các đội nhưng không có decision owner, escalation path và quy tắc handoff vẫn để lại khoảng trống khi incident xảy ra ngoài giờ.

**Sửa runbook, quyền truy cập và quy trình phối hợp là biến bài học sau incident thành năng lực ứng cứu có thể sử dụng, được kiểm thử và duy trì.** Mỗi cải tiến cần xuất phát từ bằng chứng, xử lý nguyên nhân hệ thống, có owner và deadline, xác định tiêu chí đạt, rồi được kiểm chứng bằng walkthrough, tabletop hoặc Game Day.

Bài thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **sửa runbook, quyền truy cập và quy trình phối hợp bị thiếu** để giảm thời gian chờ, giảm thao tác sai và giúp các vai trò phối hợp có trách nhiệm rõ ràng.

> **Nguyên tắc:** Không coi việc viết tài liệu, cấp quyền hoặc tổ chức một cuộc họp là kết quả cuối. Kết quả là responder có thể thực hiện đúng hành động trong phạm vi được phép, biết ai quyết định, biết cách xác minh và biết cách dừng hoặc escalates khi điều kiện không an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển bằng chứng từ incident và postmortem thành gap cụ thể trong runbook, access model hoặc coordination process.
2. Phân biệt symptom, contributing condition, process gap và corrective action.
3. Viết runbook có trigger, scope, preconditions, safety checks, steps, verification, rollback và escalation.
4. Quản lý runbook lifecycle qua owner, version control, review, test và retirement.
5. Thiết kế quyền truy cập theo least privilege, role, time-bound/JIT access và audit.
6. Xử lý break-glass access có phê duyệt, guardrails, logging và thu hồi.
7. Xác định RACI, service ownership, decision authority, escalation path và handoff.
8. Cải thiện phối hợp giữa SRE, application, platform, security, data, business, support và vendor.
9. Ưu tiên action theo risk reduction, recurrence likelihood, blast radius và effort.
10. Định nghĩa acceptance criteria, evidence, owner, due date và verification cho mỗi action.
11. Kiểm thử cải tiến bằng walkthrough, tabletop, access drill và Game Day.
12. Đo mức sử dụng, độ tin cậy và hiệu quả của cải tiến sau khi triển khai.

## 1. Bắt đầu từ bằng chứng sau incident

Một action tốt bắt đầu bằng câu hỏi: điều gì đã ngăn hệ thống hoặc đội ứng cứu xử lý an toàn và kịp thời?

### Các loại gap thường gặp

| Nhóm gap | Dấu hiệu trong incident | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Runbook gap** | Responder không biết bước tiếp theo, làm sai thứ tự hoặc thiếu verification. | Hướng dẫn thiếu, sai, khó tìm hay chưa được thử? |
| **Access gap** | Không xem được telemetry, không có quyền thao tác hoặc phải chờ approver. | Vai trò, quyền, quy trình cấp và fallback có phù hợp? |
| **Ownership gap** | Không rõ đội nào chịu trách nhiệm service/dependency. | Có owner duy nhất và escalation path không? |
| **Coordination gap** | Hai nhóm chờ nhau, task trùng hoặc handoff mất context. | Ai điều phối, ai quyết định và ai xác nhận hoàn tất? |
| **Tooling gap** | Thiếu dashboard, automation, audit hoặc contact roster. | Công cụ có hỗ trợ workflow thực tế? |
| **Governance gap** | Action đóng nhưng không ai kiểm tra hiệu quả. | Ai review, đo và duy trì thay đổi? |

### Dùng evidence, tránh suy đoán

Ví dụ:
- Fact: responder không đọc được log vì role thiếu quyền vào log workspace.
- Inference: access model không bao phủ vai trò on-call của service.
- Hypothesis: thiếu quyền này làm detection/diagnosis chậm.
- Action: xác định role cần thiết, giới hạn resource, thêm JIT grant và kiểm thử trong drill.

Không ghi “kỹ sư cần chủ động hơn” nếu evidence cho thấy quyền, tài liệu hoặc ownership không cho phép họ hành động.

## 2. Tách symptom, cause, gap và action

Một incident có thể biểu hiện symptom rõ nhưng action cần sửa điều kiện nền.

| Thành phần | Ví dụ |
| --- | --- |
| **Symptom** | Responder mất 12 phút để tìm lệnh kiểm tra queue lag. |
| **Evidence** | Runbook cũ trỏ tới dashboard đã bị thay thế; alert không có link. |
| **Contributing condition** | Không có owner review tài liệu sau khi đổi dashboard. |
| **System gap** | Runbook không có owner, review date và automated link check. |
| **Corrective action** | Cập nhật link, gán owner, thêm link validation vào docs CI và test trong Game Day. |
| **Verification** | Responder mới tìm được dashboard và hoàn tất triage trong thời gian mục tiêu. |

Action không nên dừng ở symptom như “thêm link dashboard”. Hãy sửa cơ chế khiến link cũ tồn tại hoặc khiến thay đổi service không cập nhật tài liệu.

## 3. Quy trình chuyển finding thành corrective action

~~~mermaid
flowchart TD
    A["Incident evidence and postmortem finding"] --> B["Describe operational gap"]
    B --> C["Identify risk and contributing conditions"]
    C --> D["Choose control: runbook / access / coordination"]
    D --> E["Define owner, scope and acceptance criteria"]
    E --> F["Implement change with review"]
    F --> G["Test: walkthrough / access drill / Game Day"]
    G --> H{"Criteria passed?"}
    H -->|No| I["Revise action and retest"]
    I --> F
    H -->|Yes| J["Deploy and communicate"]
    J --> K["Measure adoption and effectiveness"]
    K --> L["Review, maintain or retire"]
~~~

### Mỗi action cần có

- finding/evidence reference;
- risk addressed;
- expected behavior after change;
- owner chịu trách nhiệm;
- contributors/reviewers;
- deadline và priority;
- implementation location;
- acceptance criteria;
- verification method;
- evidence of completion;
- follow-up measurement;
- review date hoặc trigger để xem lại.

Không đóng action chỉ vì pull request đã merge hoặc quyền đã được cấp. Phải kiểm tra người dùng mục tiêu thực hiện được workflow và guardrails hoạt động.

## 4. Ưu tiên cải tiến theo rủi ro

Không phải mọi thiếu sót đều có mức ưu tiên như nhau.

| Mức | Tiêu chí | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **P0 — Critical control gap** | Có thể dẫn tới mất dữ liệu, security exposure, thao tác phá hoại hoặc incident đang tái diễn. | Break-glass không audit; runbook có bước có thể xóa dữ liệu sai scope. | Xử lý ngay bằng containment/control tạm thời và owner cấp cao. |
| **P1 — High operational risk** | Làm chậm response đáng kể hoặc có khả năng lặp ở service critical. | On-call không có quyền xem telemetry cần thiết; không có escalation owner. | Đưa vào ưu tiên gần nhất, deadline rõ và test bắt buộc. |
| **P2 — Medium** | Tạo ma sát, thao tác thủ công hoặc lỗi ít ảnh hưởng. | Dashboard link cũ, handoff template thiếu trường. | Lên backlog có owner và kỳ review. |
| **P3 — Improvement** | Tăng khả năng sử dụng hoặc giảm effort nhưng không tạo rủi ro cấp bách. | Bổ sung sơ đồ, chuẩn hóa thuật ngữ. | Gộp vào maintenance cycle. |

Ưu tiên phải xét impact, exposure, recurrence likelihood, blast radius, detectability và effort. Một action nhỏ có thể giảm rủi ro lớn; một tài liệu dài có thể không giảm rủi ro nếu không ai dùng.

## 5. Runbook là gì và khác tài liệu tham khảo thế nào?

Runbook là hướng dẫn vận hành để một vai trò thực hiện một workflow cụ thể trong điều kiện xác định. Nó phải giúp người đọc trả lời:
- Khi nào dùng?
- Ai được phép thực hiện?
- Cần kiểm tra gì trước?
- Thực hiện theo thứ tự nào?
- Kết quả mong đợi là gì?
- Khi nào dừng?
- Nếu thất bại thì làm gì?
- Khi nào gọi người khác?
- Làm sao xác minh hoàn tất?

Tài liệu kiến trúc giải thích hệ thống hoạt động ra sao; troubleshooting guide giúp chẩn đoán; policy định nghĩa quyền và giới hạn; runbook biến những điều đó thành hành động có kiểm soát. Một runbook có thể liên kết tới các tài liệu này nhưng không nên bắt responder tự tìm các quy tắc an toàn quan trọng.

## 6. Cấu trúc tối thiểu của runbook

| Phần | Nội dung |
| --- | --- |
| **Title and owner** | Tên workflow, service, owner và backup. |
| **Purpose** | Vấn đề/run condition mà runbook xử lý. |
| **Trigger** | Alert, symptom, incident state hoặc request cụ thể. |
| **Scope** | Environment, region, service, tenant và exclusions. |
| **Severity/impact** | Khi nào cần IC, escalation hoặc business owner. |
| **Required access** | Role, system, approval, JIT/break-glass path. |
| **Preconditions** | Health checks, evidence, dependencies và maintenance state. |
| **Safety checks** | Blast radius, data integrity, authorization và stop conditions. |
| **Procedure** | Các bước đánh số, owner và expected output. |
| **Verification** | SLI, synthetic, business outcome và observation window. |
| **Rollback/recovery** | Cách quay lại trạng thái an toàn và tiêu chí. |
| **Escalation** | Ai nhận khi bước thất bại hoặc ngoài phạm vi. |
| **Communication** | Kênh, update cadence và stakeholder. |
| **Evidence/audit** | Những gì phải ghi vào timeline/change record. |
| **Closure** | Điều kiện kết thúc và follow-up. |
| **Revision history** | Version, reviewer, effective date và change summary. |

### Runbook phải bắt đầu bằng điều kiện sử dụng

Không đặt một chuỗi lệnh ở đầu mà không nói khi nào được chạy. Responder cần biết runbook áp dụng cho đúng symptom, service, environment và trạng thái incident hay không.

## 7. Viết bước thao tác rõ và an toàn

Mỗi bước nên gồm:
1. **Mục đích:** vì sao cần làm.
2. **Vai trò:** ai thực hiện và ai phê duyệt.
3. **Điều kiện trước:** dữ liệu, quyền, trạng thái cần có.
4. **Hành động:** thao tác cụ thể, target và scope.
5. **Expected result:** kết quả bình thường cần thấy.
6. **Verification:** kiểm tra bằng nguồn độc lập khi phù hợp.
7. **Stop condition:** dấu hiệu phải dừng.
8. **Next step/escalation:** hướng xử lý khi kết quả khác dự kiến.

### Ví dụ bước mơ hồ và bước tốt

| Mơ hồ | Tốt hơn |
| --- | --- |
| Kiểm tra queue. | Mở dashboard queue của đúng environment/region; xác nhận oldest message age, backlog, consumer lag và DLQ trong cửa sổ 15 phút. Ghi query reference vào incident timeline. |
| Restart service. | Chỉ xem xét restart sau khi xác định instance/region, kiểm tra in-flight transaction và được Operator/IC phê duyệt theo emergency change policy. Nếu có trạng thái payment unknown, dừng và gọi Payments Owner. |
| Cấp quyền cho kỹ sư. | Xác định role và resource tối thiểu, tạo JIT grant theo ticket/incident ID, đặt expiry, ghi approver và xác minh quyền đã thu hồi sau incident. |
| Báo Platform. | Gọi Platform On-call theo service escalation roster; gửi incident ID, symptom, impact, evidence, việc đã thử và câu hỏi cần họ quyết định. |

Không viết các thao tác có thể phá hoại thành lệnh copy-paste không có target confirmation, approval hoặc stop condition.

## 8. Safety guardrails trong runbook

### Guardrails nên có

- xác nhận production/staging và region trước thao tác;
- xác nhận resource ID/tenant/cluster cụ thể;
- kiểm tra blast radius;
- bảo vệ transaction đang xử lý;
- xác nhận backup/restore point khi thao tác dữ liệu;
- kiểm tra idempotency và retry semantics;
- nêu điều kiện cần approval;
- ghi command/change reference;
- yêu cầu readback trước hành động irreversible;
- xác định rollback/stop condition;
- xác minh outcome bằng telemetry và business evidence;
- ghi rõ thao tác không được phép.

### Stop conditions

Ví dụ:
- target/environment không khớp;
- không xác định được transaction state;
- quyền hiện tại vượt scope được phê duyệt;
- telemetry cần thiết không có hoặc stale;
- thao tác có thể làm tăng data loss;
- dependency/region không phải phạm vi runbook;
- kết quả bước trước không đạt expected result;
- có dấu hiệu security incident cần quy trình chuyên trách.

Stop condition không phải thất bại. Nó ngăn responder tiếp tục khi assumptions không còn đúng.

## 9. Verification phải đo kết quả, không chỉ thao tác

Runbook không hoàn tất khi command trả exit code 0 hoặc dashboard chuyển xanh trong một sample.

### Ba lớp verification

- **Technical:** health, error rate, latency, capacity, dependency và restart stability.
- **User journey:** synthetic hoặc transaction test cho workflow quan trọng.
- **Business/data:** order/payment/ledger/queue/reconciliation, entitlement và data integrity.

### Ví dụ

Sau khi chuyển traffic sang region B:
- xác minh route và workload thực tế đã chuyển;
- kiểm tra error rate/latency qua observation window;
- chạy synthetic journey phù hợp;
- kiểm tra pending/unknown transaction và queue backlog;
- xác nhận cohort bị ảnh hưởng đã phục hồi;
- theo dõi recurrence trước khi đóng incident.

Phân biệt mitigation applied, mitigation verified, service recovered và business recovered. Mỗi event có timestamp và evidence riêng.

## 10. Thiết kế runbook theo failure mode và decision point

Runbook không nên là một danh sách tuyến tính dài nếu workflow có nhiều nhánh.

### Dùng decision tree

- Nếu alert là telemetry pipeline failure, kiểm tra collector/agent trước.
- Nếu service có error nhưng dependency khỏe, kiểm tra app/runtime.
- Nếu provider lỗi, dùng provider-specific fallback và business policy.
- Nếu transaction state unknown, dừng retry và gọi domain owner.
- Nếu có security indicator, chuyển Security Incident Lead.
- Nếu blast radius vượt scope, escalates IC và mở incident command.

### Giữ nhánh có thể điều hướng

Đầu mỗi nhánh nên ghi:
- trigger;
- evidence required;
- owner;
- allowed action;
- verification;
- exit/escalation.

Không buộc responder chạy tất cả bước khi chỉ một failure mode phù hợp.

## 11. Runbook cho người mới vào ca trực

Một runbook tốt cần hoạt động được với responder không phải tác giả.

### Kiểm tra khả năng sử dụng

- thuật ngữ được giải thích;
- link mở được với quyền on-call;
- dashboard có filter mặc định đúng scope;
- tên service/region/environment rõ;
- mỗi bước có expected output;
- không phụ thuộc kiến thức truyền miệng;
- có ví dụ healthy/unhealthy;
- contact và escalation roster cập nhật;
- có cách nhận biết runbook không áp dụng;
- có đường dẫn tới chuyên gia khi cần.

Hãy thử runbook với người mới hoặc responder từ team lân cận. Nếu chỉ tác giả hiểu, tài liệu chưa hoàn thành.

## 12. Ownership và lifecycle của runbook

Mỗi runbook cần một owner chịu trách nhiệm duy trì nội dung, không chỉ một người viết.

### Ownership model

- **Service Owner:** chịu trách nhiệm tính đúng theo service behavior.
- **Runbook Owner:** cập nhật, review và theo dõi usage/feedback.
- **Platform/SRE Owner:** xác nhận tooling, telemetry và operational pattern.
- **Security Owner:** review quyền, secrets và thao tác nhạy cảm.
- **Business/Data Owner:** xác nhận business verification/transaction semantics.
- **Reviewer:** kiểm tra nội dung trước khi merge/publish.

### Lifecycle

1. Draft sau khi có finding.
2. Technical review.
3. Security/access review khi liên quan.
4. Test trong sandbox hoặc controlled environment.
5. Publish với version và owner.
6. Announce thay đổi tới on-call.
7. Verify usage trong drill/incident.
8. Review theo lịch hoặc trigger.
9. Deprecate khi workflow thay đổi.
10. Archive theo retention policy.

### Review triggers

- service architecture hoặc dependency thay đổi;
- dashboard/alert/route thay đổi;
- deployment platform đổi;
- permission model thay đổi;
- incident phát hiện hướng dẫn sai;
- vendor/API thay đổi;
- contact roster hoặc escalation policy đổi;
- runbook không được dùng lâu hoặc có feedback xấu.

## 13. Version control và kiểm tra tài liệu tự động

Runbook nên nằm trong hệ thống có review history và version control phù hợp.

### Kiểm tra tự động có thể áp dụng

- Markdown/YAML lint;
- link validation;
- required metadata/owner fields;
- heading/anchor validation;
- code block/fence balance;
- secret scanning;
- stale link detection;
- duplicate title/slug;
- policy references;
- test fixture/schema validation;
- generated navigation consistency.

Automated checks không xác nhận runbook đúng về nghiệp vụ. Chúng phát hiện lỗi cấu trúc và drift; domain owner vẫn phải review nội dung và kiểm thử hành động.

### Thay đổi nguy hiểm

Các bước production, data repair, access grant và failover cần review bổ sung. Không tự động chạy lệnh production chỉ vì code block xuất hiện trong tài liệu.

## 14. Đo chất lượng runbook

Không đánh giá runbook chỉ bằng số trang hoặc số lần mở.

| Chỉ số | Câu hỏi |
| --- | --- |
| **Coverage** | Failure mode critical nào có runbook đã review? |
| **Findability** | Responder mất bao lâu để tìm đúng runbook? |
| **Task completion** | Người dùng có hoàn thành workflow an toàn không? |
| **Step failure rate** | Bước nào thường sai hoặc không đạt expected result? |
| **Staleness** | Bao nhiêu link/owner/reference đã lỗi thời? |
| **Drill pass rate** | Các bước có hoạt động trong exercise? |
| **Time to first useful action** | Runbook có giúp responder bắt đầu đúng hành động nhanh hơn? |
| **Safety deviation** | Có bước nào bị bỏ qua hoặc vượt guardrail? |
| **Feedback closure** | Feedback từ incident/drill được xử lý bao nhiêu? |

Không tối ưu findability bằng cách tạo nhiều bản copy khác nhau. Dùng một nguồn chính thức, search/navigation rõ và versioned links.

## 15. Quyền truy cập là một phần của response readiness

Responder có thể biết chính xác phải làm gì nhưng vẫn không hành động được nếu access model không phù hợp.

### Các loại access gap

- thiếu quyền đọc dashboard/log/trace;
- không xem được incident/change record;
- không có quyền gọi workflow approved;
- quyền phụ thuộc cá nhân đã nghỉ/đổi đội;
- role mapping không theo service ownership;
- quyền chỉ hoạt động giờ hành chính;
- emergency access không có người phê duyệt;
- access grant không có expiry hoặc audit;
- quyền quá rộng do workaround cũ;
- secrets không được cấp qua cơ chế an toàn.

Access readiness cần được thiết kế trước incident, không đợi responder xin quyền trong lúc tác động đang tăng.

## 16. Least privilege và role-based access

### Nguyên tắc

- cấp đúng quyền cần cho nhiệm vụ;
- scope theo service, environment, region và resource;
- tách read, diagnose, approve và execute;
- dùng role/team thay vì cấp cá nhân rời rạc khi phù hợp;
- quyền nhạy cảm có approval và audit;
- quyền tạm thời có expiry;
- quyền production tách khỏi non-production;
- review membership khi chuyển vai trò/đội;
- thu hồi quyền khi không còn nhu cầu.

### Role mẫu

| Role | Quyền điển hình | Guardrail |
| --- | --- | --- |
| **Observer** | Xem dashboards, logs và incident timeline được phép. | Không sửa production. |
| **Responder** | Triage và thao tác chẩn đoán trong scope. | Execute cần policy/approval phù hợp. |
| **Operator** | Thực hiện action đã phê duyệt. | Target readback, change record, audit. |
| **Approver** | Phê duyệt action theo authority. | Không tự coi approval là execution. |
| **Security Responder** | Truy cập evidence/security tooling theo incident. | Restricted scope, chain of custody. |
| **Break-glass Admin** | Quyền khẩn cấp có giới hạn thời gian. | MFA, reason, approval/notification, audit, revoke. |

Role cụ thể phải theo hệ thống identity/access của tổ chức. Không tạo role rộng chỉ để giảm số lần xin quyền.

## 17. JIT access: cấp quyền đúng lúc và có thời hạn

Just-in-time access giúp responder có quyền khi cần và tự hết hạn sau khoảng được phê duyệt.

### Quy trình JIT mẫu

1. Responder nêu incident ID, task và resource cần truy cập.
2. Hệ thống xác định role tối thiểu và scope.
3. Approver phù hợp xác nhận nếu policy yêu cầu.
4. Access broker cấp quyền có expiry.
5. Responder xác minh identity, resource và phạm vi.
6. Mọi thao tác được audit.
7. Khi task kết thúc hoặc incident đóng, quyền được revoke/expire.
8. Access Owner kiểm tra kết quả thu hồi.

### JIT request nên ghi

- requester/identity;
- incident ID;
- service/environment/region;
- role/permission;
- resource scope;
- purpose/task;
- approver;
- start/expiry;
- session/audit reference;
- revoke status.

Không ghi password, token hoặc private key trong ticket, chat hay runbook.

## 18. Break-glass access có kiểm soát

Break-glass dành cho trường hợp access bình thường không đủ đáp ứng incident khẩn cấp và việc chờ quy trình chuẩn tạo rủi ro lớn hơn.

### Guardrails

- policy định nghĩa rõ điều kiện sử dụng;
- identity mạnh và MFA;
- scope tối thiểu có thể thực hiện;
- time-bound access;
- approval trước hoặc emergency approval path theo policy;
- thông báo Security/Access Owner;
- session/command audit;
- reason và incident ID bắt buộc;
- review ngay sau sử dụng;
- revoke/rotate/reconcile sau incident.

### Không biến break-glass thành access thường trực

Nếu break-glass được dùng thường xuyên, đó là tín hiệu role model hoặc JIT workflow cần sửa. Không lưu credentials dùng chung trong runbook hoặc password vault không có ownership/audit.

### Khi cần hành động ngay

Nếu policy cho phép emergency use trước approval, responder phải ghi lý do, scope và action; thông báo đúng owner ngay sau đó; thực hiện retrospective approval/review theo policy. Không tự tạo ngoại lệ ngoài thẩm quyền.

## 19. Access review và thu hồi quyền sau incident

Một quyền cấp trong incident có thể tồn tại lâu hơn nhu cầu nếu không có cleanup.

### Checklist thu hồi

- JIT grant đã hết hạn/revoke?
- break-glass session đã kết thúc?
- temporary role/member đã bị xóa?
- token/key/certificate tạm đã rotate/revoke nếu cần?
- service account permission có bị mở rộng ngoài scope?
- vendor/contractor access có expiry?
- emergency firewall/network rule có được đóng?
- audit logs được giữ theo policy?
- approver và access owner đã xác nhận?

### Access review định kỳ

Review theo:
- critical services;
- production admin roles;
- break-glass usage;
- inactive accounts;
- team/role changes;
- vendor accounts;
- service accounts;
- permission drift;
- grants không có owner/expiry.

Không chỉ review danh sách người dùng; cần kiểm tra permission thực tế và resource scope.

## 20. Secrets và credential handling trong runbook

Runbook không được chứa:
- password;
- API token;
- private key;
- session cookie;
- recovery code;
- database connection string có secret;
- shared admin credential.

Thay vào đó, hướng dẫn:
- dùng identity provider/secret manager đã phê duyệt;
- role nào được phép đọc secret;
- cách xin JIT access;
- cách xác minh secret version/target;
- cách rotate/revoke nếu có exposure;
- nơi ghi audit reference.

Nếu secret bị paste vào ticket/chat hoặc runbook, coi đó là potential exposure: báo Security Owner và xử lý theo secret incident playbook, không chỉ xóa dòng text rồi bỏ qua.

## 21. Phối hợp liên nhóm: ownership phải cụ thể

Incident thường đi qua nhiều nhóm. Một danh sách tên đội chưa đủ; cần biết ai chịu trách nhiệm cho từng service, dependency, quyết định và verification.

### Ownership map

| Miền | Primary owner | Backup/escalation | Output cần cung cấp |
| --- | --- | --- | --- |
| Application | Service Owner | App On-call/TL | Runtime state, logs, mitigation. |
| Platform | Platform On-call | Platform Lead | Cluster/network/capacity evidence. |
| Observability | Observability Owner | SRE Lead | Alert, SLI, query và data freshness. |
| Database | DB Owner | Data Platform Lead | Transaction, lock, replication, recovery. |
| Security | Security Incident Lead | Security Manager | Containment, evidence, access decision. |
| Business | Business Owner | Operations Lead | Impact, priority, business recovery. |
| Payments/Data | Domain Owner | Finance/Data Lead | Transaction state, reconciliation. |
| Communications | Comms Lead | PR/Customer Support | Approved updates and audience. |
| Vendor | Vendor Manager/Technical Owner | Contract Owner | Provider status, escalation and ETA. |

Mỗi miền cần primary, backup, contact method, time coverage và authority boundary. Nếu không có owner, gán action để xác định ownership trước khi incident tiếp theo.

## 22. RACI và decision authority

RACI giúp xác định ai làm, ai chịu trách nhiệm cuối, ai được tham vấn và ai cần được thông báo.

| Hoạt động | IC | TL/Service | Security | Business | Comms | Scribe |
| --- | --- | --- | --- | --- | --- | --- |
| Declare/coordinate incident | A/R | C | C | C | I | R |
| Technical investigation | A | R | C | I | I | C |
| Security containment | C | C | A/R | I | C | C |
| Business impact assessment | C | C | C | A/R | I | C |
| Production mitigation | A | R | C | C | I | C |
| Customer communication approval | C | C | C | A | R | I |
| Timeline/decision recording | A | C | C | C | I | R |
| Recovery verification | A | R | C | R | I | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Ma trận này chỉ là ví dụ; tổ chức phải điều chỉnh theo authority, service criticality và policy. Một hoạt động chỉ nên có một accountable owner rõ ràng.

### Decision authority

Tách:
- ai đề xuất;
- ai đánh giá risk;
- ai phê duyệt;
- ai thực hiện;
- ai xác minh;
- ai được thông báo.

Không để cùng một người tự phê duyệt và thực hiện hành động nhạy cảm nếu policy yêu cầu separation of duties.

## 23. Escalation path và contact roster

Một escalation path phải hoạt động ngoài giờ và khi người chính không phản hồi.

### Mỗi entry nên có

- service/team;
- primary on-call;
- secondary/fallback;
- team lead/manager;
- incident commander escalation;
- security/legal/business escalation khi cần;
- vendor contact path;
- supported hours/timezone;
- expected acknowledgement window;
- backup channel;
- last verified date.

### Kiểm thử

- gọi/paging sandbox tới primary;
- xác nhận secondary nhận sau timeout;
- kiểm tra roster override/holiday;
- xác nhận vendor escalation contact;
- kiểm tra link và phone routing;
- kiểm tra khi primary đang xử lý incident khác;
- ghi kết quả và owner cho lỗi.

Không đưa số điện thoại cá nhân hoặc thông tin nhạy cảm vào tài liệu công khai; dùng directory/roster có access control.

## 24. Handoff giữa nhóm và giữa ca trực

Handoff phải chuyển cả ownership lẫn context.

### Handoff tối thiểu

- incident ID, severity và status;
- current impact và affected scope;
- known facts/hypotheses/unknowns;
- actions taken và kết quả;
- active risks/stop conditions;
- current owner và next owner;
- tasks đang mở, priority và deadline;
- access grants còn hiệu lực;
- decisions/approvals;
- next checkpoint;
- explicit acceptance từ người nhận.

### Handoff workflow

1. Người giao chuẩn bị context.
2. Người nhận xác nhận scope và capacity.
3. Hai bên đọc lại action/risk/owner.
4. IC hoặc team lead xác nhận transfer nếu policy yêu cầu.
5. Update incident timeline và task system.
6. Thu hồi quyền của người giao nếu không còn cần.
7. Escalate nếu không có người nhận phù hợp.

Một tin nhắn “đã bàn giao” không đủ nếu người nhận chưa chấp nhận.

## 25. Phối hợp với vendor và dependency owner

Vendor có thể là dependency critical nhưng không thuộc command structure nội bộ.

### Chuẩn bị trước incident

- contract/support tier và escalation route;
- customer/account identifier an toàn;
- service status page và support case path;
- technical contact và backup;
- data cần cung cấp;
- response objective/contractual SLA;
- communication channel;
- privacy/security constraints;
- fallback/degraded mode nội bộ;
- process xác minh vendor claim.

### Trong incident

- chỉ định một vendor liaison;
- gửi symptom, timestamps, request IDs đã redacted và impact;
- ghi case ID, contact, response và ETA source;
- phân biệt vendor estimate với verified fact;
- không để vendor tự giao task trực tiếp cho responders;
- đánh giá workaround theo risk và business authority.

## 26. Runbook, access và coordination phải liên kết với nhau

Một runbook có thể hướng dẫn thao tác đúng nhưng không hữu ích nếu responder không có quyền. Access model có thể đúng nhưng không hiệu quả nếu không biết ai phê duyệt. Ownership map có thể rõ nhưng không đủ nếu runbook không ghi khi nào cần gọi owner.

### Cross-link bắt buộc

- runbook trỏ tới access role/JIT workflow;
- access policy trỏ tới service owner và approver;
- service catalog trỏ tới runbook và escalation roster;
- incident template trỏ tới request/decision/handoff logs;
- vendor runbook trỏ tới support contract/escalation;
- security runbook trỏ tới evidence handling;
- recovery runbook trỏ tới business verification.

Khi một phần thay đổi, owner cần biết những artifact liên quan để cập nhật đồng bộ.

## 27. Ví dụ: responder không có quyền xem log

### Finding

Trong SEV-2, responder được paging nhưng không có quyền vào production log workspace. Người này phải nhờ một kỹ sư khác truy vấn, làm triage chậm 14 phút.

### Cải tiến

- xác định log workspace và field cần xem;
- tạo Observer/Responder role scope theo service và environment;
- cấp qua group/JIT theo on-call roster;
- bảo đảm redaction và tenant isolation;
- ghi audit cho query/access;
- kiểm tra quyền hoạt động ngoài giờ;
- cập nhật runbook và access request path;
- thu hồi quyền tạm sau incident nếu grant không tự hết hạn.

### Acceptance criteria

- on-call đủ điều kiện mở dashboard/log được chỉ định;
- không xem được dữ liệu ngoài service/tenant scope;
- không có quyền sửa/xóa production logs;
- JIT expiry/revoke được xác minh;
- Game Day xác nhận responder mới hoàn tất triage mà không cần nhờ người khác cấp quyền thủ công.

## 28. Ví dụ: runbook thiếu verification và rollback

### Finding

Operator chuyển traffic sang region B. Lệnh hoàn tất nhưng không có bước kiểm tra business transaction; incident được resolve khi một cohort vẫn có payment pending.

### Cải tiến

- thêm precondition về region capacity và dependency health;
- yêu cầu xác nhận exact traffic scope;
- phân biệt command execution với route verification;
- thêm SLI/synthetic observation window;
- thêm transaction reconciliation và pending/unknown checks;
- ghi stop condition nếu payment state không xác định;
- xác định Business Owner và Payments Owner;
- thêm rollback condition nếu region B quá tải;
- test trong sandbox/Game Day.

### Acceptance criteria

Responder thực hiện được workflow, xác minh technical và business recovery, biết dừng khi transaction unknown và ghi evidence vào timeline.

## 29. Ví dụ: không rõ ai chịu trách nhiệm dependency

### Finding

Application team cho rằng Platform quản lý DNS; Platform team cho rằng service owner quản lý record. Incident kéo dài vì hai đội chờ nhau.

### Cải tiến

- xác định ownership theo resource và change boundary;
- chỉ định accountable owner cho DNS record/service;
- tạo backup/escalation roster;
- thêm dependency map vào service catalog;
- cập nhật runbook với trigger và evidence cần cung cấp;
- xác định ai có quyền change và ai verify;
- kiểm tra vendor/registrar path nếu external.

### Acceptance criteria

Trong tabletop, responder xác định đúng owner trong thời gian mục tiêu, request có đủ context, và decision/action được ghi nhận.

## 30. Ví dụ: break-glass được dùng nhưng không thu hồi

### Finding

Một temporary admin grant được cấp trong incident nhưng vẫn tồn tại sau khi response kết thúc.

### Cải tiến

- inventory mọi grant/session liên quan incident;
- revoke quyền đã hết nhu cầu;
- kiểm tra session/audit và rotate credential nếu có exposure;
- thiết lập expiry mặc định;
- cảnh báo khi break-glass grant quá hạn;
- yêu cầu incident ID và approver;
- thêm post-incident access reconciliation vào closure checklist.

### Acceptance criteria

Drill tạo grant, sử dụng trong scope, revoke/expire đúng hạn và tạo được audit evidence; không còn quyền tạm ngoài danh sách được duyệt.

## 31. Đo hiệu quả của corrective actions

Action completion rate chỉ cho biết công việc đã được đánh dấu hoàn tất, không chứng minh rủi ro đã giảm.

### Các nhóm chỉ số

| Nhóm | Metric gợi ý |
| --- | --- |
| **Delivery** | Action completion by due date, overdue critical actions. |
| **Runbook** | Drill pass rate, task completion, stale link count, time to find. |
| **Access** | JIT success, grant expiry/revoke success, break-glass review completion. |
| **Coordination** | Time to identify owner, handoff acceptance, unowned task duration. |
| **Effectiveness** | Repeat incident rate, recurrence of same failure mode, response delay attributable to gap. |
| **Safety** | Guardrail deviation, unauthorized action, access scope violation. |
| **Adoption** | Runbook use, feedback closure, owner review freshness. |

### Đo trước và sau

- ghi baseline;
- định nghĩa cohort và window;
- xác định metric owner/source;
- xem median và tail;
- kiểm tra volume/seasonality/severity;
- tránh gán quan hệ nhân quả khi có nhiều thay đổi cùng lúc;
- ghi limitation và confidence.

Không dùng “không có incident tái diễn trong 30 ngày” làm bằng chứng duy nhất nếu failure hiếm hoặc exposure thấp.

## 32. Quản lý action backlog và tránh action đóng giả

### Trạng thái action đề xuất

- Proposed;
- Triaged;
- Approved;
- In progress;
- Blocked;
- Implemented;
- Verification pending;
- Verified;
- Closed;
- Deferred with accepted risk;
- Rejected with rationale.

### Điều kiện đóng

- change đã triển khai;
- owner xác nhận;
- acceptance criteria đạt;
- test evidence đính kèm;
- tài liệu/role/roster liên quan đã cập nhật;
- người dùng mục tiêu được thông báo;
- monitoring/alert nếu cần đã hoạt động;
- residual risk được ghi;
- action có review/expiry nếu là control tạm.

Không chuyển thẳng từ In progress sang Closed chỉ vì code/document đã merge.

## 33. Governance: duy trì sau khi incident đóng

### Cadence quản trị

- review action P0/P1 thường xuyên tới khi verified;
- review runbook critical theo lịch và sau change;
- review production access và break-glass theo policy;
- kiểm thử escalation roster sau thay đổi nhân sự/ca trực;
- review vendor contact/contract;
- tổng hợp recurrence và action effectiveness;
- retire tài liệu/role cũ có kiểm soát.

### Trigger review ngoài lịch

- incident mới dùng runbook nhưng gặp lỗi;
- service ownership thay đổi;
- access policy/identity provider thay đổi;
- deployment/platform migration;
- dependency/vendor thay đổi;
- security finding;
- action quá hạn hoặc control không được sử dụng;
- Game Day phát hiện nhánh không hoạt động.

Governance cần owner, lịch và evidence. Không tạo một cuộc review chỉ để cập nhật trạng thái trên bảng.

## 34. Game Day: kiểm thử runbook, access và coordination

Phân vai IC, responder mới, Service Owner, Platform, Security, Business Owner, Access Approver, Scribe và Vendor Liaison. Người hướng dẫn đưa inject:

1. **Phút 0:** Alert báo queue backlog tăng ở production region A.
2. **Phút 3:** Responder mở runbook nhưng dashboard link đã thay đổi.
3. **Phút 6:** Responder có quyền xem metrics nhưng thiếu quyền đọc logs.
4. **Phút 9:** JIT request cần approver; primary approver không phản hồi.
5. **Phút 12:** Secondary approver nhận request nhưng scope đề xuất quá rộng.
6. **Phút 15:** Runbook yêu cầu restart consumer, nhưng queue có payment message trạng thái unknown.
7. **Phút 18:** Application và Platform không thống nhất owner cho broker partition.
8. **Phút 21:** Vendor support cần request ID và timestamp; dữ liệu hiện có thiếu correlation.
9. **Phút 24:** IC chỉ định đúng owner, dừng thao tác không an toàn và chọn mitigation được phê duyệt.
10. **Phút 27:** Responder xác minh technical/business outcome và revoke JIT grant.
11. **Phút 30:** Nhóm cập nhật runbook, access path, ownership map và action log.

### Tiêu chí đánh giá

- Runbook có chỉ ra đúng scope và stop condition?
- Responder biết xin quyền ở đâu và ai phê duyệt?
- JIT scope có tối thiểu và expiry?
- Break-glass có audit/revoke?
- Ownership/escalation có hoạt động ngoài giờ?
- Handoff có explicit acceptance?
- Vendor request có đủ evidence?
- Technical recovery và business recovery được xác minh?
- Action có owner, deadline, acceptance criteria và retest?

## 35. Checklist trước khi đóng corrective action

### Runbook

- [ ] Trigger, scope, owner và preconditions rõ.
- [ ] Bước thao tác có expected result và verification.
- [ ] Approval, safety guardrail và stop condition rõ.
- [ ] Rollback, escalation và communication được nêu.
- [ ] Link, dashboard và contact được kiểm tra.
- [ ] Version/reviewer/review date có đủ.
- [ ] Responder mục tiêu đã walkthrough hoặc drill.

### Access

- [ ] Role/resource scope tối thiểu.
- [ ] JIT/time-bound grant có expiry.
- [ ] Break-glass có MFA, approval/notification, audit và revoke.
- [ ] Secrets không nằm trong tài liệu/ticket/chat.
- [ ] Production/non-production tách rõ.
- [ ] Temporary grants đã thu hồi.
- [ ] Access review và owner được xác định.

### Coordination

- [ ] Primary/backup owner và contact path rõ.
- [ ] RACI và decision authority được thống nhất.
- [ ] Escalation timeout/fallback được test.
- [ ] Handoff có context và explicit acceptance.
- [ ] Vendor/business/security owner được nối đúng.
- [ ] Request/decision/action logs có owner và status.

### Verification

- [ ] Acceptance criteria đo được.
- [ ] Test evidence được lưu.
- [ ] Residual risk được ghi.
- [ ] User/on-call audience được thông báo.
- [ ] Effectiveness metric và review date được xác định.
- [ ] Action được đóng sau verification.

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Runbook chỉ có lệnh. | Responder không biết scope, risk hoặc expected result. | Trigger, precondition, guardrail, verification và stop condition. |
| Tài liệu không có owner. | Nội dung lỗi thời. | Owner, backup, review trigger và version. |
| Runbook chỉ tác giả dùng được. | On-call mới không thể thực hiện. | Walkthrough với responder mục tiêu. |
| Cấp quyền admin rộng để xử lý nhanh. | Blast radius và exposure tăng. | Least privilege, JIT và scope cụ thể. |
| Break-glass không expiry. | Quyền khẩn cấp thành quyền thường trực. | Time-bound, audit, review và revoke. |
| Để secret trong runbook. | Credential exposure. | Secret manager và identity-based access. |
| Handoff chỉ là message. | Owner mới thiếu context hoặc chưa nhận trách nhiệm. | Explicit acceptance và structured handoff. |
| Nhiều đội cùng accountable. | Không ai quyết định cuối. | Một accountable owner cho từng hoạt động. |
| Vendor contact không được test. | Escalation thất bại ngoài giờ. | Roster verification và drill. |
| Đóng action khi merge PR. | Không chứng minh workflow hoạt động. | Acceptance criteria và verification evidence. |
| Chỉ đo completion rate. | Action đóng nhưng risk vẫn còn. | Drill pass, recurrence và control effectiveness. |
| Cấp quyền tạm rồi quên thu hồi. | Access drift. | Closure checklist và automated expiry. |
| Runbook không cập nhật sau architecture change. | Hướng dẫn có thể gây incident mới. | Change-triggered review và ownership integration. |

## 37. Postmortem: biến gap thành hệ thống phòng ngừa

Postmortem nên mô tả điều kiện khiến responder khó làm đúng, không đánh giá phẩm chất cá nhân.

### Câu hỏi hậu kiểm

1. Responder cần thực hiện workflow nào và runbook có chỉ đúng không?
2. Bước nào thiếu precondition, expected result, verification hoặc stop condition?
3. Người trực có quyền cần thiết trong đúng scope không?
4. Có phải chờ approval hoặc access grant không cần thiết?
5. Có quyền nào quá rộng hoặc không được thu hồi?
6. Service/dependency owner có rõ và có backup?
7. Escalation path có hoạt động ngoài giờ?
8. Handoff có explicit acceptance và context đầy đủ?
9. Vendor/business/security owner được gọi đúng lúc?
10. Runbook có được kiểm thử với người không phải tác giả?
11. Action có acceptance criteria và verification?
12. Metric có cho thấy cải thiện thực tế?
13. Có action nào đang blocked/deferred và residual risk là gì?
14. Ai chịu trách nhiệm duy trì control sau incident?

### Action mẫu

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Runbook link cũ. | Link validation và named owner. | Docs CI + responder walkthrough. |
| Thiếu business recovery check. | Thêm transaction reconciliation DoD. | Payment recovery Game Day. |
| On-call thiếu log access. | Role/JIT grant theo service scope. | Access drill + scope test. |
| Break-glass không thu hồi. | Expiry, revoke automation và review. | Grant/revoke audit test. |
| Không rõ dependency owner. | Ownership catalog và backup roster. | Escalation tabletop. |
| Handoff mất context. | Structured handoff template và acceptance. | Shift-change drill. |
| Vendor escalation chậm. | Verified contact path và evidence packet. | Vendor escalation exercise. |
| Action đóng khi merge. | Verification state bắt buộc trước Closed. | Workflow audit. |

Mỗi action cần owner, deadline, priority, acceptance criteria, evidence và review date. Nếu action bị deferred, ghi người chấp nhận rủi ro, phạm vi, thời hạn và điều kiện xem xét lại.

## 38. Ghi nhớ

**Cải tiến phòng ngừa chỉ hoàn tất khi runbook, quyền truy cập và phối hợp thực sự giúp responder hành động an toàn, đúng thẩm quyền và đúng lúc.** Bắt đầu từ evidence của incident; phân biệt symptom với system gap; viết runbook có trigger, scope, preconditions, guardrails, steps, verification, rollback và escalation. Duy trì owner, version, review và test. Thiết kế access theo least privilege, role, JIT và break-glass có time limit, approval, audit và revoke; không lưu secrets trong tài liệu. Làm rõ ownership, RACI, decision authority, escalation, handoff và vendor path. Mỗi action phải có owner, deadline, acceptance criteria, test evidence và đo hiệu quả sau triển khai. **Không đóng action chỉ vì đã viết tài liệu, merge thay đổi hoặc cấp quyền; hãy kiểm thử với responder mục tiêu và xác nhận rủi ro thực sự đã giảm.**

## 39. Mẫu corrective action record

Mẫu dưới đây giúp action có thể theo dõi từ finding đến verification. Các giá trị minh họa cần được thay bằng owner, deadline và evidence thực tế của tổ chức.

~~~yaml
action_id: "PA-2026-014"
incident_id: "INC-801"
finding: "On-call responder could not read production logs"
evidence:
  - "incident-timeline:EV-801-014"
  - "access-audit:REQ-991"
risk: "Diagnosis delayed while customer impact continued"
control_type: "access-and-runbook"
priority: "P1"
owner: "Service Owner"
contributors:
  - "Observability Owner"
  - "Access Management"
due_date: "2026-12-15"
acceptance_criteria:
  - "On-call role can read logs for the assigned service and environment"
  - "Access to unrelated services and write operations remains denied"
  - "JIT grant expires and produces an audit record"
verification:
  method: "access-drill"
  evidence_ref: "restricted://evidence/PA-2026-014"
status: "verification-pending"
residual_risk: "None identified after scope test"
review_date: "2027-01-15"
~~~

## 40. Mẫu runbook skeleton

Đây là cấu trúc khởi đầu. Owner cần điền nội dung theo service, environment và policy thật; không sao chép một thao tác production từ ví dụ nếu chưa xác minh target, quyền và điều kiện an toàn.

~~~yaml
runbook_id: "RB-CHECKOUT-QUEUE-01"
title: "Investigate checkout queue backlog"
service: "checkout"
owner: "Checkout Service Owner"
backup_owner: "Platform On-call"
version: 1
reviewed_at: "2026-12-01"
trigger:
  - "Oldest message age exceeds the service threshold"
  - "Checkout completion SLI is below target"
scope:
  environment: "production"
  regions: ["region-a"]
required_roles:
  - "Observer: checkout dashboards and redacted logs"
  - "Responder: approved diagnostic workflow"
preconditions:
  - "Confirm incident ID, region and affected operation"
  - "Check telemetry freshness and queue ownership"
safety:
  - "Do not replay payment messages with unknown transaction state"
  - "Stop if resource scope or business state cannot be verified"
steps:
  - id: "inspect"
    action: "Inspect backlog, oldest message age and consumer health"
    expected_result: "Affected queue and consumer group identified"
  - id: "escalate"
    action: "Engage queue owner if lag or ownership is outside service scope"
    expected_result: "Named owner accepts the task"
verification:
  technical: "Queue lag and checkout SLI remain within target window"
  business: "Pending and unknown transactions are reconciled by the domain owner"
rollback_or_stop: "Stop on unknown transaction state or unexpected scope"
escalation: "Incident Commander and Payments Owner"
~~~
