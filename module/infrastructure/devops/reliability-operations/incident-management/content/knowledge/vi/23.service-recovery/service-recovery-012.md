# Bàn giao rủi ro và biện pháp tạm thời cho đội vận hành

Khi dịch vụ đã ổn định sau một incident, công việc chưa kết thúc. Một số biện pháp giảm thiểu có thể vẫn đang bật; dữ liệu có thể còn cần đối soát; một dependency có thể đang chạy với capacity thấp; một feature có thể bị tắt; hoặc một bước xử lý thủ công có thể đang được dùng để bảo vệ khách hàng. Nếu đội ứng cứu rời đi mà không bàn giao rõ ràng, đội vận hành sẽ phải tự tìm hiểu vì sao các giới hạn tồn tại, khi nào được gỡ, dấu hiệu nào cần escalation và ai có quyền chấp nhận rủi ro còn lại.

Bài thuộc chương **Phục hồi dịch vụ** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn chuẩn bị và thực hiện bàn giao rủi ro cùng biện pháp tạm thời cho đội vận hành sau incident. Trọng tâm là phân biệt service recovery, incident resolution và operational acceptance; lập residual risk register; quản lý temporary mitigation có owner, expiry, rollback và guardrails; cập nhật runbook/monitoring/access/change records; tổ chức handoff; xác nhận acceptance; xử lý partial/rejected handoff; và duy trì theo dõi tới khi rủi ro được loại bỏ hoặc chấp nhận chính thức.

> **Nguyên tắc:** Bàn giao không phải là chuyển một danh sách việc còn dang dở sang đội khác. Đó là quá trình chuyển giao có kiểm chứng về bối cảnh, quyền hạn, rủi ro, hành động và trách nhiệm. Mỗi biện pháp tạm thời phải có người sở hữu, mục tiêu, phạm vi, dấu hiệu thất bại, thời hạn xem xét và cách rollback. Đội nhận phải hiểu và xác nhận phần trách nhiệm họ có thể đảm nhiệm.

Các vai trò, thời hạn và ví dụ trong bài mang tính đào tạo. Tổ chức cần áp dụng incident policy, risk acceptance authority, change management, security/privacy và operational readiness criteria hiện hành. Không tự đặt thời hạn hoặc chấp nhận rủi ro thay người có thẩm quyền.

## 1. Phân biệt phục hồi dịch vụ, kết thúc incident và bàn giao vận hành

Ba mốc này liên quan nhưng không nhất thiết xảy ra cùng lúc:

| Mốc | Ý nghĩa | Bằng chứng |
|---|---|---|
| **Service recovery** | Service/journey trở lại tiêu chí hoạt động đã định trong phạm vi xác minh | SLI, synthetic journey, error/latency, functional checks |
| **Incident resolution/closure** | Incident Commander xác nhận response đạt điều kiện kết thúc theo policy | Resolution summary, timeline, decision, monitoring window |
| **Operational handoff/acceptance** | Đội vận hành nhận bối cảnh, ownership, residual risk và temporary controls | Handoff package, named owner, acceptance record |

Service có thể phục hồi trong khi temporary mitigation vẫn còn. Incident có thể được resolve theo policy nhưng postmortem actions và residual risk vẫn mở. Bàn giao có thể diễn ra trước khi incident đóng nếu cần chuyển ca hoặc chuyển ownership, nhưng phải ghi rõ phần nào đã nhận và phần nào còn thuộc response team.

Không dùng một trạng thái “resolved” để ngụ ý mọi rủi ro đã được loại bỏ.

## 2. Mục tiêu của handoff

Một handoff hoàn chỉnh giúp đội vận hành trả lời được:

1. Điều gì đã xảy ra, tác động tới ai và trong khoảng thời gian nào?
2. Service hiện ở trạng thái nào; phạm vi nào đã được xác minh?
3. Biện pháp tạm thời nào đang tồn tại và tại sao cần giữ?
4. Rủi ro còn lại là gì, khả năng/tác động ra sao và dấu hiệu nào cho thấy rủi ro đang tăng?
5. Ai sở hữu từng mitigation, risk, follow-up và quyết định?
6. Runbook, dashboard, alert, access và change record ở đâu?
7. Khi nào cần review, rollback, remove hoặc escalate?
8. Ai có thẩm quyền chấp nhận residual risk?
9. Điều kiện nào khiến incident phải mở lại hoặc kích hoạt response mới?

Nếu người nhận không thể trả lời các câu hỏi này từ hồ sơ và buổi bàn giao, package chưa đủ.

## 3. Vai trò và trách nhiệm

### 3.1. Các vai trò chính

| Vai trò | Trách nhiệm trong handoff |
|---|---|
| **Incident Commander (IC)** | Xác nhận trạng thái incident, quyết định response exit/handoff và unresolved risks |
| **Technical/Operations Lead** | Giải thích kiến trúc, mitigation, rollback, telemetry và failure modes |
| **Service Owner** | Chịu trách nhiệm về service health, backlog và operational ownership |
| **Receiving Operations Lead** | Xác nhận năng lực tiếp nhận, staffing, runbook, monitoring và escalation |
| **Risk Owner** | Theo dõi residual risk, review date và risk treatment |
| **Risk Acceptance Authority** | Chấp nhận rủi ro trong phạm vi thẩm quyền |
| **Security/Data/Business Owner** | Xác nhận các yêu cầu thuộc domain của họ |
| **Scribe/Incident Coordinator** | Ghi handoff, action, owner, due date và acceptance evidence |

Một người có thể giữ nhiều vai trò, nhưng phải ghi rõ vai trò và quyền quyết định tại thời điểm bàn giao.

### 3.2. RACI minh họa

| Hoạt động | IC | Technical lead | Service owner | Ops lead | Risk authority |
|---|---|---|---|---|---|
| Tóm tắt incident | A | R | C | C | I |
| Giải thích mitigation/rollback | A | R | C | C | I |
| Xác nhận runbook/monitoring | C | R | A | R | I |
| Nhận operational ownership | C | C | A | R | I |
| Theo dõi residual risk | C | C | R | R | A |
| Chấp nhận risk vượt ngưỡng | C | C | R | C | A |

R = thực hiện; A = chịu trách nhiệm cuối cùng; C = tham vấn; I = được thông báo. RACI thực tế cần khớp với governance của tổ chức.

## 4. Chuẩn bị trước khi bàn giao

Không đợi tới phút cuối mới gom thông tin. Ngay khi mitigation được áp dụng, ghi lại:

- Lý do và người phê duyệt;
- Phạm vi service/region/tenant/journey;
- Thời điểm bật và trạng thái hiện tại;
- Metric hoặc điều kiện chứng minh nó đang giúp;
- Side effects và giới hạn;
- Rollback/disable procedure;
- Owner và review/expiry time;
- Alert/dashboard/runbook liên quan;
- Change/config/feature flag reference;
- Dependency và các action đang mở.

Nếu các thông tin này được ghi trong incident timeline khi thao tác xảy ra, handoff sẽ chính xác hơn việc tái dựng từ trí nhớ.

## 5. Điều kiện sẵn sàng bàn giao

### 5.1. Service readiness

- Critical user journeys đã được kiểm tra trong phạm vi đã xác định;
- Error rate, latency, traffic và saturation ổn định qua monitoring window theo policy;
- Queue/backlog/replication lag ở mức có owner và kế hoạch;
- Data integrity/reconciliation đã xác minh hoặc residual được ghi riêng;
- Degraded mode và feature limitations được thông báo;
- Dependency/provider health được đánh giá.

### 5.2. Operational readiness

- Có service owner và receiving operations owner cụ thể;
- On-call route và escalation path hoạt động;
- Runbook đủ để người trực thực hiện kiểm tra/rollback an toàn;
- Dashboard/alert có link đúng scope và freshness;
- Access/permissions cần thiết đã được cấp theo least privilege;
- Temporary mitigation có owner, expiry và rollback;
- Open tasks có owner, deadline và acceptance criteria;
- Handoff meeting hoặc acknowledgement đã được ghi nhận.

### 5.3. Khi chưa đạt readiness

Không che giấu gap để đạt trạng thái handoff. Có thể thực hiện partial handoff nếu receiving team chấp nhận rõ phần đã nhận và phần chưa nhận; hoặc giữ response ownership, kéo dài monitoring và escalation. Mỗi gap cần owner, next checkpoint và điều kiện thoát.

## 6. Phân loại residual risk

Residual risk là rủi ro còn tồn tại sau khi mitigation/recovery đã được thực hiện. Có thể phân loại:

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| **Known and treated** | Rate limit đang bảo vệ dependency | Giữ control, theo dõi hiệu quả |
| **Known and untreated** | Capacity chưa được khôi phục | Owner, due date, escalation |
| **Accepted temporarily** | Feature bị tắt trong thời gian chờ fix | Risk authority, expiry/review |
| **Uncertain/unknown** | Một số giao dịch chưa đối soát | Điều tra, containment, checkpoint |
| **Transferred/owned elsewhere** | Provider đang xử lý một lỗi upstream | Named contact, evidence, escalation |
| **Deferred improvement** | Alert/runbook cần nâng cấp | Remediation backlog và risk review |

Không dùng “accepted” nếu chưa có người có thẩm quyền, lý do, phạm vi và thời hạn. Không gọi risk là transferred chỉ vì đã gửi email cho một team khác.

## 7. Đánh giá residual risk có cấu trúc

Mỗi risk record nên có:

- Risk ID và incident reference;
- Mô tả điều có thể xảy ra;
- Root condition hoặc exposure đang tồn tại;
- Service/domain/region/tenant bị ảnh hưởng;
- Likelihood và impact theo risk framework;
- Existing controls và control gaps;
- Indicators/alerts;
- Risk owner và treatment owner;
- Acceptance authority nếu chấp nhận;
- Treatment plan, due date và dependency;
- Review/expiry date;
- Trigger để escalate/reopen;
- Evidence và decision history.

Likelihood/impact phải theo thang đánh giá của tổ chức. Nếu chưa đủ dữ liệu, ghi uncertainty và kế hoạch xác minh thay vì tự gán điểm chính xác giả tạo.

## 8. Temporary mitigation register

### 8.1. Vì sao cần register riêng?

Temporary mitigation có thể nằm rải rác trong feature flags, config, traffic routing, queue controls, manual procedures hoặc provider settings. Một register giúp vận hành biết control nào còn bật, ai sở hữu và khi nào cần review.

### 8.2. Trường bắt buộc

| Field | Câu hỏi |
|---|---|
| Mitigation ID | Định danh duy nhất? |
| Purpose | Giảm symptom/risk nào? |
| Scope | Service, region, tenant, journey nào? |
| State | Proposed, active, validating, rolled back, removed? |
| Activated at/by | Khi nào, ai thực hiện? |
| Approved by | Ai cho phép? |
| Owner | Ai theo dõi sau handoff? |
| Success indicators | Metric/journey nào chứng minh control có tác dụng? |
| Side effects | Điều gì bị giới hạn hoặc có thể hỏng? |
| Rollback | Cách tắt/hoàn tác và điều kiện? |
| Expiry/review | Khi nào phải xem xét lại? |
| Change reference | Change/config/flag ID? |
| Escalation | Khi nào gọi lại IC/on-call? |

### 8.3. Không để mitigation trở thành cấu hình vĩnh viễn ngoài ý muốn

Mỗi temporary control cần expiry hoặc review date. Nếu hết hạn mà chưa có quyết định, tạo escalation; không tự tắt control quan trọng nếu điều đó có thể làm tái phát incident. Việc gia hạn phải có owner, lý do, đánh giá risk và approval theo policy.

## 9. Các loại biện pháp tạm thời thường gặp

| Mitigation | Mục tiêu | Rủi ro/side effect cần bàn giao |
|---|---|---|
| Rate limit/throttle | Giảm tải dependency | Request bị từ chối hoặc tăng latency |
| Feature flag off | Tắt đường code gây lỗi | Mất chức năng hoặc trải nghiệm giảm |
| Traffic shift/canary hold | Tránh vùng/version lỗi | Capacity ở pool còn lại bị tăng |
| Read-only mode | Bảo vệ data integrity | Người dùng không thể ghi |
| Queue pause/DLQ | Ngăn xử lý sai hoặc lan rộng | Backlog, age và replay risk |
| Retry reduction/circuit breaker | Giảm retry storm | Request fail-fast hoặc delayed |
| Manual reconciliation | Xử lý giao dịch uncertain | Sai sót thao tác và backlog |
| Capacity override | Bù thiếu tài nguyên | Chi phí và dependency saturation |
| Temporary access restriction | Giới hạn exposure | Người dùng/đội bị khóa ngoài |
| Provider fallback | Dùng dependency khác | Data divergence hoặc behavior khác |

Với từng control, giải thích mục tiêu và giới hạn cụ thể của service đang bàn giao; không chỉ ghi tên kỹ thuật.

## 10. Guardrails, rollback và expiry

### 10.1. Guardrails

Temporary mitigation cần có:

- Scope rõ, tránh tác động rộng hơn cần thiết;
- Metric/alert để phát hiện side effect;
- Limit/rate/capacity phù hợp;
- Kill switch hoặc rollback procedure;
- Approval/change reference;
- Owner theo dõi;
- Review/expiry time;
- Audit cho mọi thay đổi.

### 10.2. Rollback không phải lúc nào cũng là lựa chọn an toàn

Ví dụ bật lại feature có thể làm duplicate payment; resume queue có thể phát lại side effect; gỡ rate limit có thể làm dependency quá tải. Runbook phải nêu preconditions, validation và rollback consequences.

### 10.3. Expiry decision

Trước expiry, owner phải chọn một trong các kết quả:

1. Remove control sau khi permanent fix và validation đạt;
2. Extend có thời hạn, lý do và approval;
3. Replace bằng control khác;
4. Escalate vì risk chưa được xử lý;
5. Reopen incident nếu symptom/impact tái xuất hiện.

Không để expiry trôi qua mà không có người quyết định.

## 11. Runbook phải đủ để vận hành sau khi response team rời đi

Runbook handoff nên bao gồm:

- Mục đích, service scope và owner;
- Symptom/alert liên quan;
- Prechecks và access prerequisites;
- Dashboard/log/trace links;
- Current mitigation và cách kiểm tra trạng thái;
- Điều kiện giữ, mở rộng, thu hẹp hoặc rollback;
- Các lệnh/thao tác đã được duyệt và expected output;
- Failure modes và stop conditions;
- Escalation contact/rotation;
- Recovery/data validation;
- Temporary controls, expiry và review;
- Known gaps và manual workaround.

Các lệnh thay đổi production cần approval và context. Nếu thao tác có thể phá hủy dữ liệu hoặc tạo side effect, nêu rõ precondition và yêu cầu dual control theo policy.

## 12. Monitoring và alert ownership sau handoff

### 12.1. Alert phải theo dõi cả service và mitigation

Ngoài SLI chính, cân nhắc alert cho:

- Temporary flag/rate limit vẫn bật quá hạn;
- Capacity override hoặc traffic imbalance;
- Queue age/backlog tăng;
- Replication/CDC/reconciliation lag;
- Failed/uncertain transactions;
- Circuit breaker liên tục mở;
- Error rate tăng sau rollback/feature enable;
- Manual task quá hạn;
- Evidence/telemetry stale hoặc mất.

### 12.2. Owner và response path

Mỗi alert có service/team owner, severity, runbook, paging route và escalation. Alert mới tạo ra trong incident không nên route về channel đã archive hoặc người không còn trực.

### 12.3. Kiểm tra alert sau handoff

Thử alert rule bằng test/synthetic hoặc controlled signal theo policy. Xác nhận notification tới đúng on-call và link/runbook mở được. Không coi alert tồn tại trong repository là bằng chứng nó hoạt động.

## 13. Access, credentials và quyền vận hành

Đội nhận cần đủ quyền để quan sát và xử lý, nhưng không nên kế thừa quyền rộng của incident responders một cách tự động.

Handoff cần xác nhận:

- Read access tới dashboard/log/trace;
- Quyền xem incident và change records;
- Quyền quản lý feature flag/config trong phạm vi;
- Quyền thực hiện rollback hoặc escalation;
- Break-glass process;
- Credential/service identity owner;
- Secret rotation/expiry nếu có;
- Audit trail và separation of duties.

Không chia sẻ token hoặc secret trong handoff document/chat. Dùng vault reference và quy trình cấp quyền. Thu hồi temporary elevated access khi không còn cần thiết.

## 14. Change management và permanent remediation

Temporary mitigation có thể yêu cầu change để duy trì hoặc gỡ. Permanent fix cần đi qua code/config/schema/infrastructure review, test, approval, rollout, validation và rollback plan.

Liên kết rõ:

- Incident → mitigation/change;
- Mitigation → owner/expiry;
- Change → approver/implementation;
- Deployment → runtime evidence;
- Validation → acceptance criteria;
- Residual risk → risk treatment task;
- Postmortem → corrective action.

Task DONE hoặc deployment success không tự chứng minh risk đã được loại bỏ. Cần kiểm tra outcome trong môi trường và phạm vi liên quan.

## 15. Handoff package

Một package có thể gồm các phần sau:

1. Incident summary và severity history;
2. Impact/scope đã xác minh, time window và unknowns;
3. Current service state và recovery evidence;
4. Mitigation register;
5. Residual risk register;
6. Runbook và operational procedures;
7. Monitoring/alerts/dashboard;
8. Open tasks, owners, due dates và dependencies;
9. Access/permissions và break-glass path;
10. Change/deployment references;
11. Escalation contacts và trigger;
12. Handoff decision, acceptance và review date.

Package cần có version/as-of timestamp. Link phải mở được với quyền của receiving team; không chỉ gửi URL mà không kiểm tra permission.

## 16. Handoff meeting: agenda đề xuất

Một buổi handoff ngắn nên đi theo trình tự:

1. **Context:** incident, impact, timeline, severity history;
2. **Current state:** service/data status và recovery validation;
3. **Mitigations:** từng control, scope, owner, expiry, rollback;
4. **Residual risks:** likelihood/impact, indicators, acceptance authority;
5. **Operations:** runbook, dashboard, alerts, on-call, access;
6. **Open work:** remediation, dependency, deadline;
7. **Escalation:** điều kiện reopen/page và ai cần gọi;
8. **Read-back:** đội nhận nhắc lại risk, owner, action và next review;
9. **Acceptance:** ghi người nhận, thời gian, phạm vi và phần chưa nhận.

Read-back giúp kiểm tra hiểu biết thực tế. Chỉ gửi tài liệu rồi yêu cầu “ack” mà không xác nhận nội dung có thể để lại gap quan trọng.

## 17. Operational acceptance và risk acceptance

### 17.1. Hai loại chấp nhận khác nhau

- **Operational acceptance:** đội vận hành xác nhận họ nhận ownership, có runbook, access, monitoring, staffing và escalation phù hợp.
- **Risk acceptance:** người có thẩm quyền chấp nhận residual risk trong giới hạn được giao, với rationale, scope và expiry/review.

Receiving operations team không tự động trở thành risk acceptance authority. IC cũng không thể chấp nhận rủi ro vượt thẩm quyền chỉ vì incident cần đóng.

### 17.2. Acceptance record

Ghi:

- Incident ID và handoff version;
- Receiving team/individual và vai trò;
- Scope đã nhận;
- Mitigation/risk IDs;
- Những phần chưa nhận hoặc có điều kiện;
- Operational readiness gaps;
- Risk acceptance reference/authority nếu có;
- Acceptance timestamp;
- Next review/expiry;
- Escalation contacts.

### 17.3. Không ép nhận khi thiếu điều kiện

Nếu receiving team không có quyền, người trực, runbook hoặc khả năng quan sát, họ có thể từ chối hoặc nhận một phần. Ghi rõ lý do và owner xử lý gap. Giữ response ownership hoặc escalated duty manager cho đến khi có phương án được chấp thuận.

## 18. Partial handoff, rejected handoff và escalation

### 18.1. Partial handoff

Có thể bàn giao service monitoring nhưng giữ risk/data reconciliation ở response team hoặc domain owner. Tách từng workstream, owner và state. Không ghi một trạng thái accepted chung cho mọi phần.

### 18.2. Rejected handoff

Các lý do phổ biến:

- Không có owner hoặc staffing;
- Runbook thiếu bước an toàn;
- Alert/paging không hoạt động;
- Access chưa cấp;
- Mitigation không có expiry/rollback;
- Residual risk vượt appetite;
- Evidence không đủ để xác nhận recovery;
- Data/security validation còn thiếu.

Mỗi rejection cần reason, owner, next action và checkpoint.

### 18.3. Escalation

Nếu không thể đạt handoff trước khi response team kết thúc ca, escalate tới service owner/duty manager/incident governance theo policy. Không để trách nhiệm rơi vào khoảng trống giữa hai team.

## 19. Theo dõi sau handoff

### 19.1. Day-2 operations

Trong giai đoạn sau bàn giao, theo dõi:

- SLI/SLO và customer journey;
- Temporary mitigation state;
- Expiry/review dates;
- Queue/backlog/reconciliation;
- Capacity/dependency health;
- Open remediation tasks;
- Alert noise và paging quality;
- Access/credential expiry;
- Residual risk indicators.

### 19.2. Review cadence

Review theo mức risk và policy. Risk cao hoặc mitigation có side effect cần review thường xuyên hơn. Lịch review phải có owner và reminder/escalation. Không dùng một cadence chung cho mọi risk.

### 19.3. Loại bỏ mitigation

Chỉ remove khi permanent fix đã được triển khai, validation đạt, rollback plan sẵn sàng, impact được theo dõi và owner phê duyệt. Tháo từng control có kiểm soát, quan sát kết quả rồi mới tháo bước tiếp theo nếu các control phụ thuộc nhau.

## 20. Khi nào phải mở lại incident hoặc kích hoạt response mới?

Các trigger có thể gồm:

- Symptom vượt lại threshold;
- Critical journey thất bại;
- Data mismatch hoặc uncertain transactions tăng;
- Temporary mitigation hết hạn hoặc bị vô hiệu;
- Rollback gây impact;
- Blast radius mở rộng;
- Residual risk vượt ngưỡng đã chấp nhận;
- Alert/paging không tới đúng owner;
- Security/privacy indicator mới;
- Handoff assumptions không còn đúng.

Ghi trigger, source, threshold, owner và response path. Không tự reopen chỉ vì task follow-up quá hạn nếu chưa có service impact; dùng escalation/risk workflow tương ứng.

## 21. Tự động hóa handoff có kiểm soát

Automation có thể:

- Tạo handoff package từ incident record;
- Tổng hợp mitigation/risk registers;
- Kiểm tra field bắt buộc, owner và expiry;
- Kiểm tra link/permission;
- Tạo work items và reminders;
- Lên lịch review và expiry notifications;
- Ghi acceptance event và audit;
- Tạo escalation khi owner không phản hồi.

Không tự đánh dấu accepted, risk accepted hoặc remove mitigation chỉ dựa trên việc tài liệu đã được tạo hay người nhận mở link.

### 21.1. Kiến trúc tham khảo

```mermaid
flowchart TD
    A["Incident approaching resolution"] --> B["Build handoff package"]
    B --> C["Validate evidence, runbook, access and owners"]
    C --> D{"Readiness complete?"}
    D -->|"No"| E["Record gaps, assign owners, extend response"]
    E --> C
    D -->|"Yes"| F["Handoff review + read-back"]
    F --> G{"Ops accepts scope?"}
    G -->|"Partial"| H["Record accepted and retained workstreams"]
    G -->|"No"| I["Escalate / remediate gaps"]
    G -->|"Yes"| J["Record operational acceptance"]
    H --> K["Risk owner / review schedule"]
    J --> K
    K --> L["Monitor mitigation expiry and residual risk"]
    L --> M["Remove control / treat risk / reopen"]
```

### 21.2. Idempotency và versioning

Dùng incident ID + handoff generation + package version làm khóa. Nếu handoff được cập nhật, append version mới và diff các risk/mitigation changes. Không ghi đè acceptance cũ hoặc xóa history.

## 22. Ví dụ residual risk và mitigation register

YAML minh họa:

```yaml
incident_id: INC-2026-042
handoff_version: 3
as_of: "2026-12-01T11:30:00Z"

service_state:
  status: stable_with_guardrails
  validation_window: "30m"
  evidence_ref: "dashboard://checkout/production"

receiving_operations:
  team: service-operations
  owner_role: operations-lead
  acceptance_state: pending_readback

temporary_mitigations:
  - id: MIT-014
    name: "Limit traffic to stable pool"
    state: active
    scope:
      service: checkout-api
      region: ap-southeast
    purpose: "Avoid instances with elevated 5xx"
    owner: service-operations
    activated_at: "2026-12-01T10:38:00Z"
    change_ref: "change-1042"
    success_indicators:
      - "Checkout error ratio"
      - "Canary synthetic journey"
    side_effects:
      - "Reduced available capacity"
    rollback:
      procedure_ref: "runbook://checkout/restore-routing"
      precondition: "Full pool passes validation"
    review_at: "2026-12-01T14:00:00Z"

residual_risks:
  - id: RISK-008
    description: "Reduced capacity may cause saturation during traffic peak"
    likelihood: medium
    impact: high
    owner: service-owner
    treatment_task: "WORK-204"
    indicators:
      - "CPU and queue saturation"
      - "p95/p99 latency"
    acceptance:
      state: pending
      authority: "service-risk-owner"
    review_at: "2026-12-01T14:00:00Z"

open_actions:
  - id: ACT-021
    action: "Validate full pool and remove traffic restriction"
    owner: platform-operations
    due_at: "2026-12-01T13:30:00Z"

handoff:
  accepted_scope: []
  rejected_or_pending_scope:
    - "Residual capacity risk pending review"
  next_review_at: "2026-12-01T14:00:00Z"
```

Đây là ví dụ cấu trúc. Thang likelihood/impact, timestamp, team/role và approval phải theo hệ thống thật; không xem trạng thái pending là risk accepted.

## 23. Mẫu biên bản handoff

```markdown
# Operational Handoff — INC-2026-042

## Incident context
- Service / environment / region:
- Severity history:
- Impact confirmed:
- Recovery evidence:
- Remaining unknowns:

## Current operations
- Service state:
- Data state:
- Monitoring window:
- On-call / escalation:

## Temporary mitigations
| ID | Scope | Owner | State | Expiry/review | Rollback |
|---|---|---|---|---|---|

## Residual risks
| ID | Description | Impact | Owner | Treatment | Acceptance authority | Review |
|---|---|---|---|---|---|---|

## Open actions
| Action | Owner | Due | Acceptance criteria |
|---|---|---|---|

## Operational readiness
- Runbook:
- Dashboard/alerts:
- Access:
- Change references:
- Failure/rollback procedure:

## Acceptance
- Receiving owner:
- Accepted scope:
- Partial/rejected scope:
- Risk acceptance reference:
- Timestamp:
- Next review:
```

## 24. Tám tình huống luyện tập

### Tình huống A — Service ổn định nhưng traffic restriction còn bật

**Quan sát:** Error rate bình thường trong canary; pool capacity còn giảm.

**Xử lý:** Ghi mitigation owner, capacity risk, monitoring indicator, review time và rollback preconditions. Không remove control chỉ vì metric ngắn hạn xanh.

### Tình huống B — Đội vận hành chưa có quyền rollback

**Quan sát:** Runbook yêu cầu chỉnh traffic routing nhưng receiving team chỉ có read access.

**Xử lý:** Ghi readiness gap, xác định approver/access owner, cấp quyền theo least privilege hoặc giữ response ownership cho tới khi có phương án.

### Tình huống C — Residual payment transactions chưa đối soát

**Quan sát:** Service đã phục hồi nhưng một số payment intent còn uncertain.

**Xử lý:** Tách data risk khỏi service state; giao data/payment owner, reconciliation procedure, customer/support guidance và escalation trigger.

### Tình huống D — Mitigation không có expiry

**Quan sát:** Feature flag bị tắt từ incident trước nhưng không có review date.

**Xử lý:** Tạo mitigation record, xác định side effect, owner, expiry/review, permanent fix và quy trình bật lại có kiểm soát.

### Tình huống E — Receiving team từ chối nhận

**Quan sát:** Alert route sai và runbook thiếu rollback validation.

**Xử lý:** Ghi rejection reason, assign gap owners, giữ response ownership/escalate duty manager, đặt checkpoint và criteria để thử handoff lại.

### Tình huống F — Temporary mitigation hết hạn ngoài giờ

**Quan sát:** Rate limit có expiry trong khi dependency vẫn chưa ổn định.

**Xử lý:** Dùng reminder/escalation trước expiry; chỉ gia hạn hoặc remove theo approval và evidence. Không để scheduler tự tắt control nguy hiểm.

### Tình huống G — Task remediation DONE nhưng risk còn tồn tại

**Quan sát:** Code đã merge nhưng chưa rollout/verify.

**Xử lý:** Work item status là implemented; risk vẫn open cho tới khi deployment và validation đạt, risk owner cập nhật acceptance.

### Tình huống H — Symptom tái phát sau handoff

**Quan sát:** Error rate vượt trigger và traffic restriction không còn đủ hiệu quả.

**Xử lý:** Page theo response policy, kích hoạt reopen/new incident decision, giữ mitigation history và thông báo receiving/response owners.

## 25. Diễn tập và postmortem

### 25.1. Sáu bài tabletop

**Bài tập A — Handoff khi mitigation còn active.** Nhóm lập register, xác định owner, expiry, side effect và rollback.

**Bài tập B — Risk acceptance vượt thẩm quyền.** Nhóm phân biệt operational acceptance với risk acceptance, tìm đúng authority và ghi pending state.

**Bài tập C — Partial handoff.** Nhóm bàn giao service monitoring nhưng giữ data reconciliation ở domain owner, ghi scope riêng.

**Bài tập D — Missing runbook/access.** Nhóm phát hiện readiness gap, tạo action và quyết định giữ response ownership.

**Bài tập E — Expiry/rollback.** Nhóm đánh giá control hết hạn, preconditions, approval và hậu quả nếu remove.

**Bài tập F — Recurrence sau handoff.** Nhóm kích hoạt alert/reopen, nối lại timeline và cập nhật risk/mitigation owner.

### 25.2. Câu hỏi postmortem

- Service recovery, incident closure và operational acceptance có bị gộp thành một mốc?
- Residual risks có owner, impact, indicator, treatment và review date?
- Temporary mitigations có purpose, scope, approval, expiry và rollback?
- Runbook có được thử bởi receiving team?
- Dashboard, alert và escalation route có hoạt động?
- Receiving team có đủ staffing/access/authority?
- Risk acceptance có đúng người và giới hạn thẩm quyền?
- Partial/rejected handoff có được ghi và escalate?
- Open work items có owner, due date và acceptance criteria?
- Expiry/removal có guardrails và notification?
- Reopen trigger có rõ và có người nhận page?
- Có metric đo thời gian tồn tại của temporary controls và overdue risk?

Hành động cải tiến cần owner, deadline và tiêu chí nghiệm thu: mitigation registry, risk register, runbook review, access readiness, operational acceptance checklist, expiry alerts, escalation route và handoff tabletop định kỳ. Tập trung cải tiến quy trình và hệ thống, không quy lỗi cho cá nhân.

## 26. Checklist bàn giao cho đội vận hành

- [ ] Incident summary, severity history, impact và recovery evidence đầy đủ.
- [ ] Service state và data state được ghi riêng khi cần.
- [ ] Known facts, unknowns và residual risks được phân biệt.
- [ ] Mỗi risk có owner, impact/likelihood, indicators, treatment và review date.
- [ ] Mỗi temporary mitigation có ID, purpose, scope, state và approval.
- [ ] Mitigation có success indicators, side effects, rollback và expiry/review.
- [ ] Không có temporary control vô chủ hoặc tự hết hạn không kiểm soát.
- [ ] Runbook mô tả prechecks, thao tác, stop conditions và escalation.
- [ ] Dashboard/alerts đúng scope, fresh và có owner.
- [ ] On-call route, staffing và escalation path đã được kiểm tra.
- [ ] Receiving team có access tối thiểu cần thiết và break-glass path.
- [ ] Change/config/feature flag/deployment references được liên kết.
- [ ] Open tasks có owner, due date, dependency và acceptance criteria.
- [ ] Risk acceptance do đúng authority phê duyệt, có scope và expiry.
- [ ] Operational acceptance có người nhận, thời gian và phạm vi.
- [ ] Partial/rejected items có owner và checkpoint.
- [ ] Handoff meeting có read-back và record.
- [ ] Trigger reopen/escalation được ghi và kiểm thử.
- [ ] Review reminders và expiry alerts có hoạt động.
- [ ] Retention/audit/access policy được tuân thủ.
- [ ] Package có version/as-of time và link được xác minh.
- [ ] Sau handoff có lịch review cho tới khi mitigation được gỡ và risk được xử lý.

**Ghi nhớ:** Bàn giao thành công khi đội vận hành biết dịch vụ đang ở trạng thái nào, biện pháp tạm thời nào còn hiệu lực, rủi ro nào còn tồn tại, ai sở hữu từng việc và khi nào cần hành động tiếp. Operational acceptance và risk acceptance phải được ghi riêng; temporary mitigation phải có owner, guardrails, expiry và rollback. Nếu thiếu người nhận, quyền, runbook hoặc bằng chứng, hãy ghi rõ phần chưa sẵn sàng và tiếp tục escalation cho tới khi trách nhiệm được xác lập.
