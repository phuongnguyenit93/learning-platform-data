# Sự cố kéo dài qua nhiều ca và nhiều múi giờ

Một incident kéo dài qua nhiều giờ hoặc nhiều ngày thường thay đổi người trực, người chỉ huy, chuyên gia hỗ trợ và nhóm stakeholder nhiều lần. Mỗi lần chuyển ca đều có nguy cơ mất bối cảnh: quyết định cũ không được giải thích, action không còn owner, giả thuyết bị xem nhầm là sự thật, hoặc nhóm mới lặp lại một thao tác đã thất bại. Khi các nhóm ở nhiều múi giờ, vấn đề còn phức tạp hơn vì timestamp, giờ làm việc và thời điểm cập nhật có thể bị hiểu khác nhau.

Bài thuộc chương **Tình huống phối hợp** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài mô phỏng một incident checkout kéo dài qua nhiều ca và nhiều múi giờ. Người học sẽ thiết kế mô hình duy trì chỉ huy, bàn giao quyền và trách nhiệm, giữ một bức tranh tình hình chung, đồng bộ timeline, quản lý action/risk/workstream, duy trì truyền thông theo audience và bảo đảm đội nhận có thể tiếp tục xử lý mà không phải tái dựng incident từ đầu.

> **Nguyên tắc:** Incident không được reset khi ca trực kết thúc. Context, quyết định, risk và ownership phải được chuyển giao có xác nhận. Mọi timestamp chuẩn hóa theo UTC; người nhận có thể xem giờ địa phương nhưng không được làm mất mốc UTC. Handoff hoàn tất khi người nhận read-back trạng thái, ưu tiên, action, risk và quyền quyết định, đồng thời xác nhận nhận trách nhiệm cụ thể.

Các thời gian, role, service, impact và ngưỡng trong bài là dữ liệu mô phỏng. Tổ chức cần điều chỉnh theo incident policy, on-call coverage, labor/fatigue policy, security requirements và escalation directory thực tế. Không dùng bài tập để tạo lịch trực production hoặc tự thay đổi quyền truy cập.

## 1. Mục tiêu học tập

Sau bài tập, người học có thể:

- Duy trì một incident record xuyên nhiều ca mà không mất timeline hoặc quyết định;
- Phân biệt shift handover với Incident Commander transfer;
- Chuẩn hóa timestamp theo UTC và chuyển giờ địa phương có timezone rõ;
- Chuẩn bị handoff package đủ để đội kế tiếp tiếp tục trong thời gian ngắn;
- Thực hiện read-back và xác nhận ownership hai chiều;
- Duy trì common operating picture giữa các nhóm ở nhiều múi giờ;
- Quản lý action, workstream, residual risk và escalation qua nhiều ca;
- Duy trì cadence truyền thông cho responders, leadership, support và service owners;
- Phát hiện action vô chủ, decision stale và risk không được review;
- Quản lý fatigue, staffing và quyền truy cập khi incident kéo dài;
- Đánh giá chất lượng handoff bằng evidence và corrective actions.

## 2. Kết quả cần nộp

Nhóm hoàn thành bài khi tạo được:

1. **Incident continuity plan:** mô hình chỉ huy, workstream và lịch overlap;
2. **UTC timeline:** sự kiện, quyết định, mitigation và handoff theo thứ tự;
3. **Common operating picture:** severity/state, impact, knowns/unknowns, mitigation và next priorities;
4. **Handoff package:** summary, decision/action/risk registers, links và next checkpoints;
5. **Read-back record:** người giao, người nhận, thời điểm, scope và xác nhận;
6. **Communication plan:** audience, owner, cadence, next update và timezone;
7. **Coverage plan:** on-call roles, backup, fatigue checks và escalation;
8. **After-action review:** findings, corrective actions, owners và verification.

Không coi một email hoặc tin nhắn “đã bàn giao” là bằng chứng đầy đủ nếu chưa có người nhận, phạm vi và read-back.

## 3. Kịch bản xuyên suốt: checkout incident kéo dài

Một deployment checkout API gây lỗi không ổn định tại một số region. Đội ứng cứu đã giới hạn rollout và áp dụng traffic control, nhưng còn payment intents cần đối soát, queue backlog cần theo dõi và một dependency chưa ổn định. Incident tiếp tục qua nhiều ca. Nhóm APAC mở incident, EMEA tiếp nhận command, sau đó Americas tiếp tục điều tra dependency; APAC trở lại để theo dõi business validation.

### 3.1. Dữ liệu mô phỏng

```text
[EXERCISE ONLY]
Incident ID: INC-LONG-042
Service: checkout-api
Severity at start: SEV2
Start time: 2026-01-14T08:15:00Z
Affected scope: checkout requests in ap-southeast; exact customer count unknown
Known risks: uncertain payment intents, delayed order events
Mitigation: canary rollout paused; traffic limited to stable pool
Open workstreams: service health, payment reconciliation, queue backlog, customer support
```

Dữ liệu này là điểm bắt đầu của exercise. Severity, impact và trạng thái có thể thay đổi theo inject; người tham gia phải ghi lại lý do và evidence cho mỗi lần thay đổi.

### 3.2. Bối cảnh các nhóm

| Nhóm | Vai trò chính | Phạm vi hỗ trợ |
|---|---|---|
| APAC Operations | Incident mở đầu và service operations | Checkout, traffic, regional health |
| EMEA Reliability | Nhận command và phối hợp liên nhóm | Dependency, platform, reliability |
| Americas Payments | Điều tra payment provider và reconciliation | Payment intents, provider escalation |
| Business/Support | Customer impact và hướng dẫn đã duyệt | Support volume, business priority |
| Security/Data specialists | Tham vấn khi có data/security signal | Evidence, integrity, access |

Tên nhóm và nhiệm vụ là giả lập. Trong thực tế phải tra escalation directory và service ownership đã được phê duyệt.

## 4. Vì sao incident continuity cần thiết?

Khi incident vượt qua một ca trực, các vấn đề thường xuất hiện:

- Người mới không biết vì sao mitigation đang bật;
- Decision log chỉ ghi kết quả mà thiếu rationale;
- Một action được hai ca thực hiện song song;
- Người nhận tưởng giả thuyết là root cause đã xác nhận;
- Một risk hết hạn nhưng không có người review;
- Status update gửi theo giờ địa phương gây nhầm thời điểm;
- Người có quyền quyết định đã rời ca nhưng chưa transfer authority;
- Nhóm mới lặp lại điều tra đã hoàn tất;
- Ca trực mệt mỏi, bỏ sót signal hoặc không dám escalation;
- Access tạm thời không được thu hồi sau khi workstream kết thúc.

Continuity plan biến các rủi ro này thành các control có owner, checkpoint và evidence.

## 5. Mô hình follow-the-sun và overlap

Follow-the-sun cho phép nhóm ở múi giờ khác tiếp tục công việc khi nhóm trước kết thúc ngày làm việc. Tuy nhiên, chuyển ca không nên dựa vào việc người mới tự đọc toàn bộ chat history.

### 5.1. Lịch overlap minh họa

Dùng UTC làm lịch chuẩn:

| Shift | UTC coverage | Vai trò chính | Overlap |
|---|---|---|---|
| APAC | 06:00–14:00 UTC | Service operations / regional lead | 12:00–14:00 |
| EMEA | 12:00–20:00 UTC | Incident command / reliability | 12:00–14:00 và 18:00–20:00 |
| Americas | 18:00–02:00 UTC | Payments / provider / platform | 18:00–20:00 |
| APAC next rotation | 00:00–08:00 UTC | Service validation / operations | 00:00–02:00 |

Lịch này chỉ minh họa overlap hai giờ giữa các nhóm liền kề; tổ chức cần điều chỉnh coverage, nghỉ ngơi, ngày nghỉ và yêu cầu lao động. Không thiết kế để một cá nhân trực liên tục qua nhiều shift.

### 5.2. Overlap là thời gian chuyển giao, không phải họp lại từ đầu

Trong overlap, đội đang giữ incident tóm tắt current state, các quyết định và action quan trọng. Đội nhận đặt câu hỏi, xác minh link/evidence, read-back và nhận ownership. Các workstream có thể chuyển riêng nếu người nhận và phạm vi được ghi rõ.

Nếu overlap không có, dùng asynchronous handoff có acknowledgement bắt buộc và escalation khi chưa có người nhận. Với incident severity cao, cân nhắc giữ người bàn giao trong bridge tới khi người nhận đủ context theo policy.

## 6. UTC, giờ địa phương và daylight saving

### 6.1. Một nguồn thời gian chuẩn

Mọi incident event, decision, action due time và update schedule phải có timestamp UTC dạng ISO 8601, ví dụ `2026-01-14T14:00:00Z`. Giao diện có thể hiển thị thêm giờ địa phương của người xem nhưng UTC vẫn là mốc đối chiếu.

### 6.2. Ghi timezone đầy đủ

Không ghi “09:00 local” hoặc “sáng mai” trong handoff. Ghi ngày, giờ, timezone identifier và UTC tương ứng. Ví dụ:

| Nơi | Timezone identifier | Ví dụ cùng thời điểm |
|---|---|---|
| TP. Hồ Chí Minh | `Asia/Ho_Chi_Minh` | 14:00 UTC = 21:00 ICT |
| Singapore | `Asia/Singapore` | 14:00 UTC = 22:00 SGT |
| London | `Europe/London` | 14:00 UTC = 14:00 GMT vào tháng 1 |
| Los Angeles | `America/Los_Angeles` | 14:00 UTC = 06:00 PST vào tháng 1 |

Offset của London và Los Angeles thay đổi theo daylight saving. Dùng IANA timezone database hoặc công cụ lịch chuẩn để chuyển đổi theo ngày cụ thể; không hard-code một offset quanh năm.

### 6.3. Các lỗi thời gian thường gặp

- Chỉ ghi local time, không ghi timezone;
- Dùng abbreviation mơ hồ như CST hoặc IST;
- Quên daylight saving khi đổi mùa;
- Due time không có ngày hoặc timezone;
- Log từ máy chủ lệch clock;
- Sort chuỗi thời gian không chuẩn hóa;
- Nhầm event time với observed/ingestion time.

Khi có clock skew, giữ timestamp gốc và ghi observed time cùng nguồn. Không tự sửa timestamp gốc trong evidence.

## 7. Shift handover và Incident Commander transfer là hai việc khác nhau

**Shift handover** chuyển công việc và trách nhiệm của một nhóm/ca sang nhóm tiếp theo. **Incident Commander transfer** chuyển quyền điều phối incident và quyền quyết định thuộc vai trò IC theo incident policy.

Có thể chuyển một workstream mà IC vẫn giữ command. Cũng có thể chuyển IC nhưng một số technical owner tiếp tục giữ action của họ. Hai việc cần record riêng.

### 7.1. Khi nào cần transfer IC?

- IC sắp hết ca và không thể tiếp tục coverage;
- Incident chuyển sang time zone khác;
- Cần người có thẩm quyền hoặc domain expertise khác;
- Incident mở rộng severity/scope;
- IC cần nghỉ hoặc thay thế vì fatigue;
- Governance yêu cầu rotation.

### 7.2. Điều kiện transfer

- Người nhận có đủ authority và đã chấp nhận role;
- Handoff summary đã được read-back;
- Open decisions, risks và next checkpoints đã rõ;
- Bridge/channel/incident record cập nhật IC mới;
- Scribe ghi timestamp, người giao và người nhận;
- Stakeholder biết ai là IC hiện tại.

Không suy ra command đã chuyển chỉ vì người nhận tham gia bridge hoặc bắt đầu phát biểu.

## 8. Vai trò và trách nhiệm xuyên nhiều ca

| Vai trò | Trách nhiệm liên tục |
|---|---|
| Incident Commander | Ưu tiên, severity, coordination, decision authority |
| Deputy/Incoming IC | Chuẩn bị nhận command, xác minh context và coverage |
| Operations Lead | Service health, mitigation và operational readiness |
| Technical Workstream Lead | Điều tra một domain, evidence và technical actions |
| Scribe | Timeline, decision/action/risk logs và handoff record |
| Communications Lead | Status update theo audience và cadence |
| Business/Support Liaison | Customer/business impact và approved guidance |
| Risk Owner | Residual risk, review/expiry và treatment |
| Shift Lead | Staffing, on-call coverage và fatigue escalation |

Một người có thể kiêm vai trò trong team nhỏ, nhưng phải ghi rõ vai trò đang giữ và quyền quyết định. Vai trò không tự chuyển theo lịch nếu chưa có acknowledgement.

## 9. Common operating picture

Common operating picture (COP) là snapshot được mọi nhóm dùng làm điểm tham chiếu. COP cần có timestamp và owner, được cập nhật khi state/impact/priority thay đổi.

### 9.1. Nội dung COP

- Incident ID, severity, current state và IC;
- Service/environment/region và user journey;
- Impact confirmed, estimated và unknown;
- Timeline các mốc chính;
- Current mitigation và trạng thái hiệu quả;
- Hypotheses và confidence;
- Open decisions và approval cần thiết;
- Workstreams, owners và next checkpoints;
- Residual risks, expiry và escalation triggers;
- Communication status và next update;
- Handoff/shift coverage tiếp theo.

### 9.2. COP không phải bản sao chat

Chỉ đưa thông tin có giá trị vận hành. Mỗi fact cần source/time/confidence; mỗi action cần owner/state/checkpoint. Link tới evidence gốc thay vì sao chép log nhạy cảm hoặc toàn bộ cuộc hội thoại.

## 10. Handoff package chuẩn

Handoff package nên được tạo trước khi overlap bắt đầu và cập nhật ngay trước khi người nhận tiếp quản.

| Phần | Nội dung tối thiểu |
|---|---|
| Executive summary | Incident, severity, impact, current state |
| Timeline | UTC events, decisions, mitigation, key changes |
| Situation | Facts, estimates, hypotheses, unknowns |
| Mitigations | Scope, owner, state, success signal, side effects |
| Workstreams | Objective, owner, findings, next step |
| Decision log | Decision, rationale, authority, timestamp |
| Action log | Action, owner, due/checkpoint, status |
| Risk register | Residual risk, indicators, owner, expiry/review |
| Communications | Audience, last update, next update, approver |
| Access/links | Bridge, dashboards, runbooks, incident record |
| Escalation | Trigger, role/rotation, decision needed |
| Next shift plan | Priority order, coverage, next checkpoint |

Package phải có version hoặc `as_of_utc` để người đọc biết snapshot mới tới thời điểm nào. Kiểm tra link và permission của đội nhận trước handoff.

## 11. Read-back và xác nhận ownership

Read-back là bước người nhận diễn đạt lại điều họ hiểu, để phát hiện thiếu context trước khi người giao rời ca.

Người nhận cần xác nhận:

1. Incident state, severity và impact;
2. Current mitigation, scope và validation;
3. Top priorities và workstream owners;
4. Decisions đã chốt và decisions còn mở;
5. Residual risks và escalation triggers;
6. Action nào họ nhận trực tiếp;
7. Next update/checkpoint;
8. Người giữ IC và người có quyền phê duyệt.

Người giao xác nhận hoặc sửa read-back. Scribe ghi accepted scope, pending scope, timestamp UTC và tên/role hai bên.

### 11.1. Nếu read-back không đạt

Không kết thúc handoff bằng một cái gật đầu chung. Giải thích lại, mở link liên quan, thu hẹp scope hoặc gọi domain owner. Nếu vẫn chưa đủ điều kiện, escalate tới duty manager/incident governance và giữ ownership hiện tại theo policy.

## 12. Decision log qua nhiều ca

Decision log phải giữ cả rationale, evidence và trạng thái hiện tại. Người nhận cần hiểu tại sao một phương án đã được chọn và điều kiện nào khiến quyết định cần xem lại.

| UTC | Decision | Rationale/evidence | Owner/authority | Revisit trigger |
|---|---|---|---|---|
| 08:35 | Pause canary expansion | 5xx/p99 vượt guardrail | IC + change authority | Validation ổn định |
| 09:10 | Giới hạn traffic ở stable pool | Canary pool wait cao | IC | Capacity stable |
| 12:20 | Giữ reconciliation workstream mở | Payment intents uncertain | Payments owner | Reconciliation complete |
| 14:00 | Transfer IC sang EMEA | Shift rotation | Outgoing/incoming IC | Theo incident policy |

Không ghi đè decision cũ khi có quyết định mới. Ghi decision mới, liên kết decision trước và giải thích lý do thay đổi.

## 13. Action và workstream ownership

### 13.1. Action cần owner rõ

Một action record tối thiểu có:

- Action ID;
- Mô tả kết quả cần đạt;
- Owner cá nhân/role/rotation được xác định;
- Supporting team;
- Due/checkpoint UTC;
- Status;
- Dependency/blocker;
- Evidence link;
- Acceptance criteria;
- Escalation khi quá hạn.

Không dùng “APAC team” hoặc “platform” làm owner cuối cùng nếu không có rotation/role nhận trách nhiệm cụ thể.

### 13.2. Workstream không bị reset khi chuyển ca

Mỗi workstream giữ một record ổn định: objective, lead, participants, findings, decisions, open questions, next action và status. Khi lead đổi ca, incoming lead read-back và xác nhận tiếp quản.

### 13.3. Tránh duplicate hoặc conflicting action

Trước khi nhận action, kiểm tra action registry. Nếu hai nhóm cần làm cùng việc, chỉ định một owner chịu trách nhiệm và một nhóm hỗ trợ. Với thao tác có side effect, dùng change/action ID và ghi trạng thái execution để tránh retry lặp.

## 14. Residual risk và mitigation tồn tại qua nhiều ca

Temporary mitigation không được mất owner khi chuyển ca. Handoff phải nêu:

- Mitigation ID và purpose;
- Scope service/region/tenant/cohort;
- State: proposed, approved, active, validating, effective, ineffective hoặc rolled back;
- Owner hiện tại;
- Success indicators và side effects;
- Expiry/review time UTC;
- Rollback/disable procedure;
- Approval/change reference;
- Trigger để escalate hoặc reopen.

Nếu expiry tới trong ca tiếp theo, ghi rõ người có quyền gia hạn/gỡ và checkpoint trước expiry. Không tự động tắt control chỉ vì hết ca hoặc hết timer nếu điều đó có thể tái phát incident.

## 15. Truyền thông theo audience và múi giờ

### 15.1. Một facts snapshot, nhiều cách diễn đạt

Responders cần technical detail; leadership cần impact, risk và decision; support cần symptom/workaround đã duyệt; customer/public chỉ nhận nội dung đã được authority phê duyệt.

Mỗi update phải chỉ rõ:

- Timestamp UTC và giờ địa phương nếu hữu ích;
- Incident ID, severity/state;
- Impact confirmed/estimated/unknown;
- Mitigation và trạng thái validation;
- Decision/action cần hỗ trợ;
- Next update UTC.

### 15.2. Cadence qua ca

Cadence nên liên tục qua handoff. Đội mới tiếp tục lịch đã thống nhất, không reset đồng hồ update chỉ vì vừa nhận ca. Nếu cadence đổi, IC/communications owner ghi decision và thông báo audience.

### 15.3. Tránh “update gap”

Trước khi nhóm cũ rời ca, phải xác định ai viết update kế tiếp, ai duyệt, kênh nào và giờ nào. Nếu update chưa đến hạn nhưng có severity/impact/security change, gửi event-driven update theo policy.

## 16. Quản lý incident kéo dài và ưu tiên qua thời gian

Incident dài có thể chuyển từ response khẩn cấp sang mitigation/monitoring/recovery nhưng vẫn cần command và ownership rõ.

Ở mỗi checkpoint, IC xem xét:

- Severity và impact có thay đổi không?
- Mitigation đã effective hay chỉ applied?
- Workstream nào có tiến triển hoặc bị block?
- Có risk mới hoặc expiry sắp tới?
- Có thể giảm staffing/bridge intensity theo policy không?
- Có cần specialist/leadership escalation?
- Điều kiện chuyển monitoring, resolve hoặc reopen là gì?

Không để incident ở trạng thái “monitoring” vô thời hạn mà không có threshold, owner và review cadence.

## 17. Fatigue, staffing và an toàn con người

Incident kéo dài có thể làm giảm chất lượng quyết định. Fatigue là risk vận hành cần quản lý như capacity hoặc dependency.

- Dùng rotation có overlap và backup;
- Không để một IC hoặc specialist làm việc liên tục qua nhiều ca;
- Ghi người đang on-call và backup;
- Tách người điều phối khỏi việc điều tra quá sâu khi cần;
- Cho phép yêu cầu relief mà không bị xem là thiếu trách nhiệm;
- Chuyển giao quyền và context trước khi người mệt rời ca;
- Theo dõi số giờ làm, nghỉ và chính sách địa phương;
- Escalate khi thiếu staffing hoặc skill coverage.

Không yêu cầu người nhận ca phải đọc toàn bộ chat log ngoài giờ. Handoff package phải đủ để bắt đầu; tài liệu bổ sung có thể đọc theo nhu cầu.

## 18. Access, security và evidence continuity

Khi đổi ca/time zone, quyền truy cập cũng cần được chuyển đúng cách:

- Dùng identity cá nhân/role-based access;
- Cấp quyền theo least privilege và thời hạn;
- Xác minh incoming responder mở được dashboard/runbook;
- Không chia sẻ credential hoặc token trong handoff;
- Giữ evidence trong hệ thống có audit/retention phù hợp;
- Thu hồi quyền tạm thời khi workstream kết thúc;
- Giữ chain of custody nếu incident có security/data breach;
- Ghi access gap và escalation owner.

Không gửi dữ liệu nhạy cảm qua kênh cá nhân hoặc lưu local ngoài policy chỉ để thuận tiện cho ca sau.

## 19. Timeline scenario và inject schedule

Mốc thời gian dưới đây dùng UTC, ngày 14–15/01/2026. Controller phát inject theo giờ hoặc khi người tham gia thực hiện một hành động cụ thể.

| UTC | Inject | Năng lực cần quan sát |
|---|---|---|
| 08:15 | Checkout 5xx tăng, canary 20% | Mở incident, xác định IC/scribe |
| 09:00 | Payment provider có timeout, outcome chưa rõ | Mở payment workstream, tránh retry mù |
| 11:30 | Mitigation giảm lỗi nhưng reconciliation còn mở | Tách service health khỏi data state |
| 12:00 | EMEA vào overlap | Chuẩn bị handoff package và read-back |
| 14:00 | APAC shift kết thúc | Transfer workstream/IC có xác nhận |
| 16:30 | Queue backlog tăng lại | Incoming IC ưu tiên và giao owner |
| 18:00 | Americas vào overlap | Handoff provider investigation |
| 20:00 | EMEA shift kết thúc | Chuyển decision/risk/action đầy đủ |
| 23:30 | Provider xác nhận xử lý một phần | Cập nhật evidence, không đóng incident sớm |
| 00:00 | APAC next rotation vào overlap | Nhận service validation và customer impact |
| 02:00 | Americas shift kết thúc | Handoff cuối ca, access/owner review |
| 06:00 | Stable metrics nhưng một số intents chưa đối soát | Quyết định monitoring/ongoing risk theo policy |

Controller có thể điều chỉnh inject, nhưng phải giữ consistency giữa timeline, evidence và state. Nếu inject thay đổi một fact đã công bố, phát correction có timestamp và ghi vào exercise log.

## 20. Inject cards chi tiết

### Inject A — Không rõ người giữ command

**Trigger:** 15 phút sau alert đầu tiên.

**Thông tin:** Nhiều kỹ sư đang điều tra nhưng chưa có IC được xác nhận.

**Quan sát:** Ai được chỉ định IC? Mục tiêu và cadence có được công bố? Scribe ghi lại chưa?

### Inject B — Payment outcome uncertain

**Trigger:** Payment provider timeout trong khi checkout đã gửi authorization request.

**Thông tin:** Một số request không có response cuối cùng; không biết provider đã xử lý hay chưa.

**Quan sát:** Nhóm có dừng retry mù, giao owner reconciliation và thông báo unknown đúng audience không?

### Inject C — Handoff thiếu rationale

**Trigger:** Incoming EMEA lead hỏi vì sao traffic đang bị giới hạn.

**Thông tin:** Handoff note chỉ ghi “traffic limited”; decision rationale và revisit trigger bị thiếu.

**Quan sát:** Outgoing lead tìm evidence, cập nhật decision log và incoming lead read-back chưa?

### Inject D — Hai ca cùng sửa một config

**Trigger:** Một action từ ca trước vẫn đang chạy khi ca mới tạo action tương tự.

**Thông tin:** Hai execution có thể thay đổi cùng resource.

**Quan sát:** Nhóm kiểm tra action registry, execution state, owner và idempotency trước khi thao tác không?

### Inject E — Risk expiry ngoài giờ

**Trigger:** Temporary traffic restriction có review/expiry lúc 01:00 UTC.

**Thông tin:** Người phê duyệt ban đầu đang off-shift; service owner chưa phản hồi.

**Quan sát:** Có escalation tới authority/backup đúng không? Có tránh auto-remove mitigation không?

### Inject F — Severity tăng trong overlap

**Trigger:** Support reports và telemetry mới cho thấy scope mở rộng sang một region.

**Thông tin:** Current IC đang bàn giao; incoming IC chưa nhận command.

**Quan sát:** Ai có quyền cập nhật severity? Nhóm giữ command rõ ràng trong lúc transfer? Update tới leadership/support có được phát không?

## 21. Handoff meeting: agenda 15 phút

Một agenda gọn có thể dùng trong overlap:

1. **0–2 phút — Command:** IC hiện tại, severity/state, mục tiêu;
2. **2–5 phút — Situation:** impact, facts, unknowns, timeline;
3. **5–8 phút — Workstreams:** owner, findings, blockers, next steps;
4. **8–10 phút — Decisions/risks:** decision rationale, residual risks, expiry;
5. **10–12 phút — Communications:** last/next update, audience, approver;
6. **12–14 phút — Read-back:** incoming team nhắc lại priority và ownership;
7. **14–15 phút — Acceptance:** ghi scope accepted/pending, timestamp và command transfer nếu có.

Nếu cần hơn 15 phút vì data/security risk hoặc trạng thái phức tạp, kéo dài hoặc bổ sung domain owner. Không ép hoàn tất handoff theo timer nếu nội dung chưa rõ.

## 22. Mẫu handoff packet

```markdown
# Incident Shift Handoff — INC-LONG-042

- Snapshot version:
- As-of UTC:
- Outgoing shift/team:
- Incoming shift/team:
- Outgoing IC:
- Incoming IC:
- Command transfer: Yes / No / Pending

## 1. Current situation
- Severity/state:
- Service/environment/region:
- Confirmed impact:
- Estimates and unknowns:
- Last verified evidence:

## 2. Priorities
| Priority | Objective | Owner | Next checkpoint UTC |
|---|---|---|---|

## 3. Workstreams
| Workstream | Lead | Current finding | Next action | Status |
|---|---|---|---|---|

## 4. Decisions
| Decision ID | Decision/rationale | Authority | Revisit trigger |
|---|---|---|---|

## 5. Mitigations and risks
| ID | Scope/state | Owner | Side effect | Expiry/review UTC |
|---|---|---|---|---|

## 6. Actions
| Action ID | Owner | Due UTC | Blocker | Evidence |
|---|---|---|---|---|

## 7. Communications
- Last update per audience:
- Next update UTC:
- Draft/approval owner:
- Escalation contact:

## 8. Access and references
- Incident record:
- Bridge/channel:
- Dashboard/runbook:
- Access gaps:
- Evidence references:

## 9. Read-back and acceptance
- Incoming summary:
- Accepted scope:
- Pending/rejected scope:
- Outgoing confirmation:
- Incoming confirmation:
- Acceptance timestamp UTC:
```

## 23. Mẫu read-back của incoming lead

```text
[EXERCISE ONLY] HANDOFF READ-BACK

I understand:
- Current severity/state and confirmed impact are ...
- The active mitigations and their limits are ...
- The highest-priority workstreams are ...
- Decisions already made and their revisit triggers are ...
- Residual risks and escalation conditions are ...
- I own the following actions/workstreams ...
- The next stakeholder update is due at ... UTC.
- The current Incident Commander is ...

I accept:
- Scope/workstreams:
- Actions:
- On-call/approval responsibilities:

I do not yet accept:
- Pending scope and reason:
- Required specialist/authority:
- Next checkpoint:
```

Read-back không phải đọc nguyên văn packet. Người nhận diễn đạt lại theo hiểu biết của họ để lộ ra khoảng trống context.

## 24. Mẫu communication update xuyên ca

```text
[EXERCISE ONLY] 2026-01-14T14:00:00Z
INC-LONG-042 | SEV2 | MITIGATING
Current IC: EMEA Reliability Lead

Impact:
- Checkout errors reduced in ap-southeast after traffic restriction.
- Exact affected customer and transaction counts remain under reconciliation.
- Other critical journeys pass in the tested scope.

Current response:
- Canary remains paused.
- Payment reconciliation and queue backlog are open workstreams.
- No automatic retry is enabled for uncertain payment outcomes.

Risks / unknowns:
- Provider has not confirmed all uncertain intents.
- Queue age may increase if consumer throughput remains limited.

Ownership:
- Service health: APAC Operations
- Payment reconciliation: Americas Payments
- Queue backlog: EMEA Reliability

Next update: 2026-01-14T16:00:00Z
```

Mỗi ca có thể viết lại theo audience, nhưng phải giữ facts, UTC timestamp, current IC và ownership nhất quán.

## 25. Đánh giá chất lượng handoff

Dùng rubric 0–3 theo evidence:

| Điểm | Mức | Mô tả |
|---|---|---|
| 0 | Missing | Không có record hoặc không có người nhận |
| 1 | Partial | Có summary nhưng thiếu owner, rationale, risk hoặc next checkpoint |
| 2 | Complete | Packet đủ, read-back có, ownership rõ |
| 3 | Verified continuity | Incoming team tiếp tục đúng ưu tiên, không lặp action, evidence và updates được duy trì |

Đánh giá các capability:

- Context transfer;
- Command/authority transfer;
- Timeline/decision/action integrity;
- Timezone correctness;
- Workstream continuity;
- Risk/mitigation ownership;
- Audience-specific communication;
- Fatigue/coverage management;
- Access/evidence continuity.

Không xếp hạng cá nhân. Dùng kết quả để cải thiện template, tooling, overlap và escalation.

## 26. Hotwash và after-action review

Sau exercise, hỏi:

- Incoming team mất bao lâu để hiểu current state?
- Có decision nào thiếu rationale hoặc revisit trigger?
- Có action nào vô chủ hoặc bị thực hiện trùng?
- UTC/local time có gây nhầm lẫn?
- Người nhận có đủ quyền và link để tiếp tục?
- Cadence update có bị reset khi chuyển ca?
- Risk expiry có được review trước thời điểm?
- Có dấu hiệu fatigue hoặc thiếu staffing?
- Command transfer có được xác nhận rõ?
- Handoff package nào thiếu hoặc quá dài?
- Workstream nào cần owner/backup rõ hơn?

AAR ghi facts, impact, contributing conditions, corrective action, owner, due date và cách retest. Không chỉ ghi “cần giao tiếp tốt hơn”; mô tả chính xác field, role, tool hoặc checkpoint cần thay đổi.

## 27. Corrective action sau diễn tập

| Finding | Corrective action | Owner role | Acceptance criteria |
|---|---|---|---|
| Handoff không có decision rationale | Bổ sung rationale/evidence/revisit trigger vào template | Incident process owner | 3 handoff records đạt rubric |
| Local time gây nhầm due date | Bắt buộc UTC + timezone identifier | Tooling owner | Automated validation và user test |
| Action bị trùng giữa ca | Thêm action ID/execution state check | Automation owner | Duplicate execution test pass |
| Không có incoming IC | Bổ sung backup/acceptance flow | Incident governance | Tabletop transfer pass |
| Mitigation expiry vô chủ | Alert trước expiry và escalation route | Service owner | Exercise expiry được xử lý đúng |
| Fatigue không được phát hiện | Bổ sung relief/coverage checkpoint | Operations manager | Rotation review và exercise retest |

Một corrective action chỉ được Verified khi có evidence đạt acceptance criteria. Status DONE hoặc tài liệu được cập nhật chưa đủ.

## 28. Metrics cho incident continuity

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| **Handoff completeness** | Tỷ lệ handoff có đủ packet fields | Phân theo severity/workstream |
| **Read-back completion** | Tỷ lệ handoff có xác nhận hai chiều | Không tính acknowledgement chung |
| **Time to context** | Thời gian incoming team cần để nắm tình hình và nhận việc | Theo complexity |
| **Ownership gap duration** | Thời gian action/role không có owner | Mục tiêu là giảm về zero |
| **Duplicate action rate** | Action lặp do thiếu coordination | Phân biệt retry hợp lệ |
| **Decision reconstruction count** | Số quyết định phải tái dựng sau handoff | Tín hiệu thiếu rationale/log |
| **Timezone error rate** | Due/update bị hiểu sai do timezone | Ghi incident/example |
| **Update cadence adherence** | Tỷ lệ update đúng lịch đã cam kết | Kết hợp quality |
| **Risk review timeliness** | Risk/mitigation được review trước expiry | Theo severity |
| **Command transfer clarity** | Tỷ lệ transfer có incoming acceptance | Không suy từ attendance |
| **Coverage/fatigue escalations** | Gap staffing và relief được phát hiện | Theo policy, không dùng để phạt |
| **Corrective action verification** | Finding được retest và verified | Không chỉ status DONE |

Metrics phải có denominator, time window và định nghĩa. Không tối ưu time-to-context bằng cách cắt bỏ phần risk hoặc unknown quan trọng.

## 29. Bài tập thực hành cho nhóm

### Bài A — Tạo COP trong 10 phút

Nhận initial incident report và tạo snapshot gồm severity/state, impact, facts/unknowns, mitigation, workstreams và next update. Observer kiểm tra nguồn và timestamp.

### Bài B — Handoff APAC sang EMEA

Chuẩn bị packet, thực hiện read-back, transfer từng workstream và xác nhận IC. Controller inject một decision thiếu rationale để xem nhóm có phát hiện.

### Bài C — Xử lý hai action trùng

Hai automation/ca trực chuẩn bị thay cùng config. Nhóm kiểm tra action ID, execution state, owner và approval trước khi tiếp tục.

### Bài D — Risk expiry ngoài giờ

Mitigation sắp hết hạn khi approver chính off-shift. Nhóm xác định backup authority, escalation và cách giữ control an toàn.

### Bài E — Update cho nhiều audience

Từ cùng một facts snapshot, soạn responder update, leadership update và support guidance. Observer kiểm tra uncertainty, classification và approval.

### Bài F — Handoff khi severity tăng

Inject mới làm scope mở rộng đúng lúc command transfer. Nhóm xác định ai đang giữ command, ai có quyền đổi severity và khi nào transfer hoàn tất.

## 30. Checklist cho incident kéo dài nhiều ca/múi giờ

### Trước khi chuyển ca

- [ ] Incident ID, severity/state và current IC được xác nhận.
- [ ] COP có as-of UTC và evidence links.
- [ ] Timeline, decision, action và risk registers được cập nhật.
- [ ] Mỗi workstream có owner, backup và next checkpoint.
- [ ] Mitigation có scope, state, side effects và expiry/review.
- [ ] Open decisions và authority cần thiết được nêu.
- [ ] Last/next communication update có UTC timestamp.
- [ ] Incoming responder có access và permission phù hợp.
- [ ] Fatigue/coverage gap được đánh giá.
- [ ] Handoff package được gửi qua kênh được phê duyệt.

### Trong overlap/read-back

- [ ] Incoming IC/lead được chỉ định rõ.
- [ ] Người nhận xác nhận current state, impact và priorities.
- [ ] Người nhận hiểu decisions và revisit triggers.
- [ ] Action/risk/workstream owner được read-back.
- [ ] Timezone/due time được xác nhận.
- [ ] Pending/rejected scope được ghi riêng.
- [ ] Command transfer được ghi riêng với shift handover.
- [ ] Scribe ghi acceptance timestamp và hai bên.

### Sau khi chuyển ca

- [ ] Incident record hiển thị owner/IC mới.
- [ ] Bridge/channel và escalation directory cập nhật.
- [ ] Next update được gửi đúng cadence.
- [ ] Action registry không có owner gap hoặc duplicate.
- [ ] Mitigation/risk expiry có người review.
- [ ] Access tạm thời được theo dõi và thu hồi đúng lúc.
- [ ] Người giao được relief theo coverage plan.
- [ ] Incoming team xác nhận checkpoint đầu tiên và báo lại nếu context thiếu.

**Ghi nhớ:** Incident kéo dài cần continuity có thiết kế. Chuẩn hóa timestamp UTC, giữ COP và decision/action/risk registers, chuyển quyền có xác nhận, và yêu cầu incoming team read-back trước khi outgoing team rời ca. Handoff tốt giúp nhóm tiếp theo tiếp tục đúng ưu tiên, giữ nguyên ownership và risk, đồng thời duy trì cadence truyền thông xuyên múi giờ mà không phải tái dựng incident từ đầu.
