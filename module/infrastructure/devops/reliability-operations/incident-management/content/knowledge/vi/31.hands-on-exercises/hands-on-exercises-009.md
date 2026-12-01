# Bàn giao giữa hai ca trong khi sự cố còn đang mở

06:55 UTC. Một major incident ảnh hưởng luồng xác nhận thanh toán đã kéo dài gần ba giờ. Ca trực hiện tại đã giảm được tỷ lệ lỗi, nhưng một số giao dịch vẫn pending và nhóm đang theo dõi khả năng xử lý trùng. Incident Commander (IC) của ca sáng phải rời nhiệm vụ lúc 07:00. Người nhận ca vừa tham gia đội trực, chưa dự bridge trước đó và chỉ có 10 phút để tiếp nhận trước khi ca cũ kết thúc.

Trong incident channel có hàng trăm tin nhắn. Một kỹ sư nói rollback đã hoàn tất; một người khác cho biết chỉ mới rollback một phần traffic. Decision log ghi Business Owner đã phê duyệt tạm dừng retry cho một cohort, nhưng chưa ghi điều kiện bật lại. Có hai action đang chạy, một action bị block vì thiếu quyền, Security đang chờ kết quả kiểm tra audit log, và Support đã được hứa cập nhật tiếp theo lúc 07:15 UTC. Dashboard tổng thể đang xanh hơn, nhưng reconciliation chưa hoàn tất. Nếu người nhận ca chỉ nghe “tình hình ổn hơn, tiếp tục theo dõi”, họ có thể vô tình bật lại retry, bỏ lỡ deadline hoặc tuyên bố khôi phục quá sớm.

Bàn giao ca trong incident đang mở là một hoạt động chuyển giao quyền điều phối, context, trách nhiệm và các cam kết còn hiệu lực. Nó không chỉ là đọc lại timeline. Người giao cần truyền đạt điều gì đã xác minh, điều gì vẫn chưa biết, quyết định nào đang có hiệu lực, hành động nào còn mở, rủi ro nào có thể thay đổi ưu tiên và ai cần được cập nhật tiếp theo. Người nhận phải có cơ hội đặt câu hỏi, đọc lại các điểm quan trọng và xác nhận rõ thời điểm họ nhận quyền điều phối.

**Một ca chỉ được xem là bàn giao khi người nhận hiểu trạng thái hiện tại, chấp nhận ownership, biết hành động tiếp theo và có thể truy cập nguồn thông tin chuẩn.** Việc người nhận có mặt trong bridge hoặc nhấn ACK không tự động chứng minh họ đã tiếp nhận đầy đủ. Handoff phải có cấu trúc, có đối thoại và có record để truy nguyên.

Bài học thuộc chương **Bài thực hành** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài thực hành này giúp người học thực hiện bàn giao giữa hai ca khi incident vẫn đang mở, không làm mất quyết định, trì hoãn action hoặc tạo thêm rủi ro trong quá trình chuyển quyền.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Chuẩn bị một gói handoff ngắn, chính xác và có thể truy cập từ nguồn thông tin chuẩn.
2. Tóm tắt impact, severity, trạng thái dịch vụ và xu hướng kể từ lần cập nhật trước.
3. Phân biệt facts đã xác minh, giả thuyết, unknowns và thông tin đã lỗi thời.
4. Chuyển giao decision đang có hiệu lực cùng authority, rationale, scope và điều kiện xem xét lại.
5. Bàn giao action với owner, trạng thái, deadline, blocker và acceptance criteria.
6. Nêu rõ rủi ro, stop conditions, rollback/forward-fix và các thay đổi cần tránh.
7. Chuyển giao stakeholder, audience, thông điệp đã phát và cam kết cập nhật tiếp theo.
8. Xác nhận ai đang giữ vai trò IC, Deputy, Technical Lead, Scribe và các liaison.
9. Thực hiện read-back để người nhận chứng minh đã hiểu các điểm có rủi ro cao.
10. Chuyển quyền điều phối đúng thời điểm và ghi lại ACK của cả hai bên.
11. Xử lý tình huống người nhận chưa sẵn sàng, không đồng ý với assessment hoặc không thể liên lạc.
12. Duy trì continuity khi thiếu thời gian, mất công cụ hoặc có thay đổi impact ngay trong lúc bàn giao.

## 2. Nguyên tắc bàn giao khi incident chưa đóng

### 2.1. Chuyển giao quyền và trách nhiệm, không chỉ chuyển thông tin

Trong một incident đang mở, người nhận ca cần biết họ đang tiếp nhận vai trò nào và có quyền gì. Với Incident Commander, việc chuyển giao bao gồm quyền điều phối incident theo policy, ưu tiên workstream, triệu tập vai trò, escalation và duy trì communication cadence. Quyền phê duyệt kỹ thuật, business risk, security containment hoặc privacy/legal notification vẫn thuộc authority tương ứng.

Không dùng câu “từ giờ bạn phụ trách” nếu chưa nói rõ:
- Người nhận tiếp nhận vai trò nào?
- Thời điểm chuyển quyền chính xác là khi nào?
- Ai là backup/deputy?
- Quyết định nào đang có hiệu lực?
- Decision nào vẫn chờ domain owner?
- Có action nào không được tự ý tiếp tục hoặc đảo ngược?

### 2.2. Một nguồn thông tin chuẩn

Người nhận phải biết nơi xem:
- Incident record và severity hiện tại.
- Timeline và event log.
- Decision register.
- Action register.
- Technical workstream status.
- Stakeholder/communication log.
- Evidence hoặc dashboard reference.
- Runbook và change records liên quan.

Chat có thể chứa trao đổi nhanh nhưng không nên là nơi duy nhất lưu quyết định hoặc action. Nếu incident tool đang unavailable, phải chỉ rõ temporary source of truth và cách đồng bộ lại sau recovery.

### 2.3. Tách facts, hypotheses và unknowns

| Loại thông tin | Cách trình bày | Ví dụ |
| --- | --- | --- |
| CONFIRMED | Đã có evidence và owner xác nhận | Tỷ lệ lỗi checkout đã giảm trong cửa sổ đo gần nhất |
| HYPOTHESIS | Giải thích đang được kiểm tra | Queue backlog có thể liên quan tới consumer concurrency |
| UNKNOWN | Chưa đủ evidence để kết luận | Chưa xác nhận toàn bộ giao dịch pending đã được đối soát |
| DECIDED | Có decision owner và record | Business Owner đã phê duyệt hold retry cho cohort xác định |
| IN_PROGRESS | Action có owner đang thực hiện | Database On-call đang kiểm tra replication lag |
| BLOCKED | Action không thể tiếp tục và có blocker | Chờ quyền read-only từ Data Owner |
| VERIFIED | Acceptance criteria đã được kiểm tra | Synthetic checkout và reconciliation sample đạt tiêu chí đã định |

Không biến “chưa có alert” thành “đã khôi phục”, hoặc biến giả thuyết của ca trước thành fact để ca sau tiếp tục dựa vào.

### 2.4. Handoff là hai chiều

Người giao trình bày; người nhận hỏi, đọc lại và xác nhận. Nếu người nhận không hiểu hoặc không có quyền, đó là gap cần giải quyết trước khi chuyển quyền. Nếu không thể giải quyết trong cửa sổ bàn giao, phải kích hoạt deputy/escalation và duy trì một owner rõ ràng.

## 3. Khi nào cần bàn giao và ai tham gia?

### 3.1. Trigger bàn giao

- Đến giờ đổi ca theo roster.
- IC, Technical Lead hoặc key responder sắp hết thời gian trực.
- Người giữ vai trò phải rời nhiệm vụ vì fatigue, sức khỏe hoặc tình huống khẩn cấp.
- Incident kéo dài qua nhiều múi giờ hoặc ngày làm việc.
- Một workstream chuyển sang owner/nhóm khác.
- Vai trò được thay thế do escalation hoặc thay đổi severity.

Không đợi incident resolved mới bàn giao. Việc kéo dài ca vô thời hạn có thể làm tăng fatigue và nguy cơ thao tác sai.

### 3.2. Vai trò trong handoff

| Vai trò | Trách nhiệm trong bàn giao |
| --- | --- |
| Outgoing IC | Chuẩn bị summary, trình bày assessment, decision, risk và cam kết; chuyển quyền đúng thời điểm |
| Incoming IC | Đọc trước tài liệu, đặt câu hỏi, read-back, xác nhận ownership và next checkpoint |
| Outgoing Technical Lead | Bàn giao workstream, technical facts, change đang chạy, dependency và stop condition |
| Incoming Technical Lead | Xác nhận trạng thái, owner kỹ thuật, evidence cần thu và thứ tự action |
| Scribe | Giữ timeline, decision/action register, ghi thời điểm và ACK handoff |
| Communications Liaison | Bàn giao audience, nội dung/version đã phát và next update commitment |
| Business/Security/Other Liaison | Bàn giao quyết định chuyên môn và action thuộc domain |
| Exercise Facilitator/Observer | Trong buổi tập, cung cấp inject và đánh giá handoff; không thay người nhận làm task |

Với incident nhỏ, một người có thể giữ nhiều vai trò. Tuy nhiên, quyền phê duyệt và ownership phải được nói rõ theo policy.

## 4. Chuẩn bị trước giờ đổi ca

### 4.1. Trách nhiệm của người giao

Bắt đầu chuẩn bị trước giờ đổi ca một khoảng phù hợp với severity và tốc độ thay đổi của incident. Với major incident, không đợi đến phút cuối mới viết summary.

Người giao cần:
1. Cập nhật incident record và timestamp UTC.
2. Xác nhận severity, scope, impact và trend hiện tại.
3. Rà soát timeline từ lần handoff trước.
4. Đối chiếu decision register với các quyết định đã thực sự được phê duyệt.
5. Rà soát action register: owner, status, due time, blocker và next step.
6. Xác định các change đang chạy và trạng thái thực tế của từng change.
7. Ghi rõ residual risk, unknowns, stop conditions và điều không được làm.
8. Cập nhật stakeholder/communication log và cam kết chưa hoàn tất.
9. Kiểm tra người nhận có quyền truy cập các công cụ và tài liệu cần thiết.
10. Chuẩn bị một phần trình bày ngắn và thời gian cho read-back.

### 4.2. Trách nhiệm của người nhận

Trước hoặc khi bắt đầu handoff:
- Đọc incident summary và các record liên kết.
- Kiểm tra roster, authority và contact path.
- Xác nhận có mặt của Technical Lead, Scribe và liaison cần thiết.
- Kiểm tra quyền truy cập vào incident tool, dashboard, bridge và runbook.
- Nêu rõ nếu đang xử lý incident khác hoặc không đủ capacity.
- Chuẩn bị câu hỏi về impact, decision, action và risk.

Người nhận không cần đọc hàng trăm tin nhắn từ đầu nếu timeline và source of truth đầy đủ. Nhưng họ phải có khả năng truy ngược evidence khi cần.

### 4.3. Không bàn giao bằng bản tóm tắt lỗi thời

Mỗi summary phải có:
- As-of timestamp.
- Người cập nhật.
- Severity và scope.
- Link/reference tới record chuẩn.
- Next update time.
- Các điểm chưa xác minh.

Nếu impact thay đổi trong lúc đang chuẩn bị, cập nhật summary hoặc nói rõ sự thay đổi trong buổi handoff. Không dùng bản draft trước đó như trạng thái hiện tại.

## 5. Gói handoff tối thiểu

Một gói handoff tốt cần bao phủ các nhóm thông tin sau:

| Nhóm | Nội dung cần chuyển |
| --- | --- |
| Identity | Incident ID, title, severity, start time, current status |
| Command | Outgoing/incoming IC, deputy, Technical Lead, Scribe, liaison |
| Impact | Service, region, tenant/cohort, user/business impact, trend |
| Current state | Mitigation đang chạy, service health, recovery confidence |
| Facts/unknowns | Confirmed facts, hypotheses, unknowns và evidence |
| Timeline | Các mốc quan trọng kể từ handoff trước |
| Decisions | Decision, owner/authority, rationale, scope, conditions |
| Actions | Owner, status, due time, blocker, acceptance criteria |
| Changes | Change ID, approver, implementer, current state, stop/rollback |
| Risks | Residual risk, stop conditions, side effects, dependency |
| Communications | Audience đã nhận, message version, next update commitment |
| Escalation | Ai cần gọi, backup/delegate và trigger |
| Next 30–60 minutes | Ưu tiên, checkpoint và expected output |
| Source of truth | Incident record, dashboard, logs/evidence, runbook |
| Handoff confirmation | Read-back, ACK, thời điểm chuyển quyền |

Không phải mọi incident đều cần đủ chi tiết như nhau. Các trường critical phải được điền hoặc đánh dấu UNKNOWN/N/A kèm lý do, không để trống khiến người nhận tự đoán.

## 6. Kịch bản thực hành: Payment confirmation vẫn đang degraded

Tình huống dưới đây là giả định. ID, số liệu, thời gian và role chỉ dùng để thực hành, không đại diện cho hệ thống thực.

### 6.1. Bối cảnh

- Incident ID: INC-EX-204.
- Severity: Major theo policy giả định của exercise.
- Bắt đầu: 04:10 UTC.
- Hiện tại: 06:50 UTC.
- Dịch vụ: Payment Confirmation.
- Tác động: một cohort giao dịch có trạng thái pending; một số request timeout.
- Mitigation: retry tự động đã được hold có giới hạn cho cohort xác định.
- Trạng thái: error rate giảm, nhưng reconciliation chưa hoàn tất.
- Outgoing IC: IC-A.
- Incoming IC: IC-B.
- Technical Lead: TL-Payments.
- Scribe: SCR-1.
- Business Owner: BO-Payments.
- Security Liaison: SEC-1.
- Support Liaison: SUP-1.

### 6.2. Facts đã xác minh

1. Alert timeout tăng từ 04:10 UTC.
2. Một cohort giao dịch có trạng thái pending cần đối soát.
3. Error rate đã giảm sau mitigation và vẫn đang được theo dõi.
4. Business Owner đã phê duyệt hold retry cho cohort được xác định.
5. Technical Lead xác nhận mitigation đang còn hiệu lực.
6. Reconciliation chưa hoàn tất; chưa đủ cơ sở xác nhận toàn bộ giao dịch đúng trạng thái.

### 6.3. Hypotheses và unknowns

- Hypothesis: backlog và replication lag có thể góp phần kéo dài trạng thái pending.
- Unknown: số giao dịch cần reconciliation cuối cùng.
- Unknown: liệu tất cả downstream confirmation đã đồng bộ hay chưa.
- Unknown: thời điểm an toàn để bật lại retry.

### 6.4. Decisions đang có hiệu lực

| Decision ID | Quyết định | Authority | Điều kiện/giới hạn |
| --- | --- | --- | --- |
| D-01 | Hold retry cho cohort đã xác định | Business Owner | Chỉ thay đổi khi reconciliation và risk review đạt tiêu chí |
| D-02 | Giữ mitigation hiện tại | Technical Owner | Theo dõi error, queue age và database saturation |
| D-03 | Chưa tuyên bố full recovery | IC theo recovery policy | Chờ data/business verification |

Incoming IC không tự bật lại retry chỉ vì dashboard xanh. D-01 vẫn có hiệu lực cho đến khi decision owner thay đổi hoặc thu hồi.

### 6.5. Actions đang mở

| Action ID | Owner | Status | Due UTC | Next step |
| --- | --- | --- | --- | --- |
| A-11 | Payments Operations | IN_PROGRESS | 07:10 | Đối soát cohort pending và báo số record |
| A-12 | Database On-call | BLOCKED | 07:05 | Chờ quyền read-only được cấp qua quy trình |
| A-13 | Technical Lead | IN_PROGRESS | 07:00 | Xác minh error/queue trend và capacity |
| A-14 | Security Liaison | IN_PROGRESS | 07:20 | Kiểm tra audit event liên quan theo scope |
| A-15 | Support Liaison | READY | 07:15 | Phát update đã duyệt khi có kết quả reconciliation |

### 6.6. Risks và điều không được làm

- Không bật lại retry khi chưa có decision mới của Business Owner.
- Không replay hoặc purge queue để giảm backlog.
- Không chạy data repair khi chưa có approval của Data/Database Owner.
- Nếu duplicate/missing transaction signal xuất hiện, báo IC và Business Owner ngay.
- Nếu dashboard mất khả năng quan sát, dừng mở rộng mitigation và escalation theo runbook.
- Nếu phát hiện security anomaly, dùng restricted channel và quy trình Security.

### 6.7. Next checkpoint

- 07:05 UTC: xác nhận quyền read-only và database evidence.
- 07:10 UTC: cập nhật reconciliation.
- 07:15 UTC: Support update theo nội dung đã duyệt.
- 07:20 UTC: Security Liaison báo kết quả kiểm tra.
- 07:25 UTC: IC review impact, severity, mitigation và recovery criteria.

Các mốc này là dữ liệu scenario. Trong incident thật, deadline phải được cập nhật theo trạng thái và policy.

## 7. Quy trình bàn giao từng bước

### 7.1. Bước 1 — Mở handoff và xác nhận vai trò

Outgoing IC nêu:
- Incident ID và severity.
- Thời gian hiện tại.
- Người đang giữ từng vai trò.
- Ai sẽ nhận vai trò nào.
- Thời điểm dự kiến chuyển quyền.

Incoming IC xác nhận mình sẵn sàng tiếp nhận hoặc nêu blocker ngay. Nếu incoming IC không thể nhận, gọi deputy/backup theo roster; không để khoảng trống command.

### 7.2. Bước 2 — Tóm tắt impact và trạng thái

Dùng cấu trúc:
- Điều gì đang hỏng hoặc degraded?
- Ai/dịch vụ/region/cohort nào bị ảnh hưởng?
- Impact tăng, giảm hay ổn định?
- Mitigation nào đang hoạt động?
- Recovery đã đạt tiêu chí nào?
- Điều gì còn unknown?

Bắt đầu bằng impact và current state, không kể lại toàn bộ lịch sử từ lúc alert đầu tiên.

### 7.3. Bước 3 — Trình bày timeline và evidence

Chỉ chọn các mốc làm thay đổi:
- Severity hoặc scope.
- Giả thuyết điều tra.
- Decision.
- Mitigation/change.
- Customer/business impact.
- Recovery state.

Với mỗi mốc, nêu timestamp UTC, event, owner và reference. Người nhận cần biết nơi mở evidence, không nhất thiết đọc toàn bộ log trong buổi handoff.

### 7.4. Bước 4 — Đọc lại decisions

Outgoing IC lần lượt trình bày:
- Decision đang có hiệu lực.
- Decision owner/authority.
- Rationale và evidence.
- Scope, condition và expiry/review trigger.
- Ai đã được thông báo.
- Điều gì cần xin quyết định mới.

Incoming IC read-back các decision có rủi ro cao, đặc biệt các giới hạn như hold retry, no replay, no rollback hoặc security containment. Nếu decision record thiếu authority hoặc condition, đánh dấu gap và liên hệ owner để xác minh.

### 7.5. Bước 5 — Chuyển giao actions

Với mỗi action đang mở, xác nhận:
- Owner hiện tại và người nhận tiếp theo.
- Status thực tế.
- Deadline UTC.
- Output/evidence cần nộp.
- Blocker và người có thể gỡ blocker.
- Stop condition hoặc escalation trigger.
- Người xác nhận hoàn thành.

Không đổi owner chỉ bằng cách sửa tên trong bảng. Incoming owner phải ACK và hiểu task. Nếu chưa ACK, action vẫn ở trạng thái chưa được tiếp nhận.

### 7.6. Bước 6 — Rủi ro, changes và điều kiện dừng

Nêu các thay đổi đang chạy, trạng thái thực tế, approver, implementer và verifier. Chỉ rõ:
- Change nào đã hoàn tất.
- Change nào đang thực hiện.
- Change nào bị hold hoặc blocked.
- Điều kiện nào buộc dừng.
- Rollback/forward-fix có an toàn không.
- Component/dependency nào đang được nhiều workstream sử dụng.

Không mô tả một change là “done” nếu chưa có evidence hoặc chưa được verifier xác nhận.

### 7.7. Bước 7 — Stakeholder và cam kết truyền thông

Bàn giao:
- Audience nào đã nhận update.
- Message/version nào hiện hành.
- Ai đã ACK.
- Decision/action nào cần thông báo.
- Next update time và owner.
- Cam kết nào đã đưa ra với Support, Business, Executive hoặc partner.
- Kênh nào được phép dùng và kênh dự phòng.

Không để ca sau vô tình gửi thông tin mâu thuẫn hoặc bỏ lỡ một cam kết đã hứa.

### 7.8. Bước 8 — Read-back và xác nhận chuyển quyền

Incoming IC đọc lại:
- Current impact/severity.
- Decision quan trọng và điều không được làm.
- Top actions, owner và deadline.
- Rủi ro/stop conditions.
- Next checkpoint.
- Source of truth và escalation path.

Outgoing IC sửa các hiểu nhầm, sau đó hai bên xác nhận thời điểm chuyển quyền. Scribe ghi lại timestamp và ACK. Chỉ sau thời điểm này, incoming IC mới được ghi là owner command mới theo policy.

## 8. Read-back: xác nhận người nhận hiểu chứ không chỉ đã nghe

### 8.1. Read-back cho critical decisions

Ví dụ:
> “Tôi xác nhận D-01 vẫn hold retry cho cohort được chỉ định. Tôi không bật lại retry khi chưa có decision mới từ Payments Business Owner sau reconciliation review. Nếu duplicate signal xuất hiện, tôi sẽ báo IC và Business Owner ngay.”

### 8.2. Read-back cho actions

Ví dụ:
> “A-11 vẫn do Payments Operations giữ, deadline 07:10 UTC. Output là số record pending đã đối soát, trạng thái từng nhóm và evidence reference. Nếu phát hiện mismatch, không sửa dữ liệu; escalate cho Data Owner và IC.”

### 8.3. Read-back cho risk

Ví dụ:
> “Chưa có bằng chứng full recovery vì reconciliation chưa hoàn tất. Dashboard xanh không đủ để đóng incident. Tôi giữ incident ở trạng thái monitoring/validation và review lại lúc 07:25 UTC.”

### 8.4. Khi read-back không đạt

- Dừng chuyển quyền cho đến khi điểm critical được làm rõ.
- Mở decision/action/evidence record để xác minh.
- Gọi domain owner nếu quyền hạn hoặc quyết định chưa rõ.
- Nếu không thể giải quyết trước giờ kết thúc ca, kích hoạt deputy/escalation.
- Ghi rõ phần chưa được xác nhận và người chịu trách nhiệm tạm thời.
- Không ép người nhận ACK một nội dung họ chưa hiểu.

## 9. Handoff khi tình hình thay đổi ngay trong lúc chuyển ca

### 9.1. Impact tăng hoặc severity thay đổi

Nếu xuất hiện impact mới:
1. Tạm dừng phần bàn giao đang nói.
2. IC hiện tại xử lý escalation theo policy.
3. Cập nhật severity/scope và thông báo người cần biết.
4. Đánh giá lại incoming IC có đủ role/capacity không.
5. Tiếp tục handoff trên trạng thái mới và ghi timestamp.

### 9.2. Một mitigation thất bại

- Báo rõ change/action nào thất bại.
- Nêu actual state và side effect.
- Dừng mở rộng nếu stop condition xuất hiện.
- Không để người nhận tưởng mitigation vẫn đang hoạt động.
- Xác nhận owner xử lý tiếp và decision authority.

### 9.3. Người nhận không thể tiếp nhận

- Kích hoạt backup/deputy theo roster.
- Escalate tới incident authority nếu không có backup.
- Giữ current IC làm owner tạm thời trong phạm vi thời gian và policy cho phép.
- Không để command ownership mơ hồ hoặc cùng lúc có hai IC không thống nhất.
- Ghi lại ai được liên hệ, kết quả và next checkpoint.

### 9.4. Công cụ hoặc kênh chính unavailable

- Dùng approved fallback channel.
- Dùng temporary source of truth được bảo vệ.
- Ghi incident ID, timestamp, decisions và actions offline theo runbook.
- Khi tool phục hồi, reconcile trước khi tiếp tục automation.
- Không gửi dữ liệu nhạy cảm vào kênh cá nhân hoặc kênh chưa được duyệt.

## 10. Bàn giao theo vai trò chuyên môn

Handoff IC không thay thế handoff của workstream. Các vai trò cần chuyển giao chi tiết phù hợp.

### 10.1. Technical Lead

- Component/service đang degraded.
- Facts, hypotheses và evidence.
- Changes đã chạy và đang chạy.
- Dependency, capacity và side effects.
- Stop conditions và rollback/forward-fix.
- Owner kỹ thuật, next test và expected output.
- Dashboard/log/trace reference.

### 10.2. Business Owner

- Customer/business impact.
- Decision đang có hiệu lực.
- Workaround hoặc policy tạm thời.
- Transaction/customer cohort cần theo dõi.
- Residual risk và điều kiện thay đổi decision.
- Next business checkpoint và người cần thông báo.

### 10.3. Security Liaison

- Security concern và classification.
- Evidence location và access restriction.
- Containment đang áp dụng.
- Những gì không được chia sẻ qua kênh rộng.
- Decision/approval đang chờ.
- Chain of custody hoặc audit requirement nếu có.

### 10.4. Communications/Support Liaison

- Audience đã nhận thông báo.
- Message version hiện hành.
- Facts đã xác minh và claims cần tránh.
- Customer/staff script đã duyệt.
- Next update commitment.
- Escalation contact và câu hỏi đang chờ.

### 10.5. Scribe

- Timeline được cập nhật đến timestamp nào.
- Decision/action registers có đồng bộ không.
- Record nào còn thiếu owner/approval.
- Handoff note đã được lưu ở source of truth chưa.
- Incoming Scribe đã ACK chưa.
- Temporary notes cần reconcile khi tool phục hồi.

## 11. Mẫu handoff note

~~~markdown
# Open incident shift handoff

## A. Incident identity
- Incident ID:
- Title / severity:
- Started at UTC:
- Handoff as-of UTC:
- Current status:
- Source of truth:

## B. Command roles
- Outgoing IC:
- Incoming IC:
- Deputy / backup:
- Technical Lead:
- Scribe:
- Business / Security / Communications Liaison:

## C. Impact and current state
- Affected service / region / tenant / cohort:
- User/business impact:
- Trend since last update:
- Mitigation currently active:
- Recovery criteria achieved:
- Recovery criteria outstanding:

## D. Facts / hypotheses / unknowns
- Confirmed facts:
- Hypotheses:
- Unknowns:
- Evidence references:

## E. Timeline highlights
| UTC | Event / decision / change | Owner | Evidence |
| --- | --- | --- | --- |

## F. Decisions in force
| ID | Decision | Authority | Scope / conditions | Review trigger |
| --- | --- | --- | --- | --- |

## G. Open actions
| ID | Task / expected output | Owner | Status | Due UTC | Blocker / next step |
| --- | --- | --- | --- | --- | --- |

## H. Changes and risks
- Active changes:
- Changes completed and verified:
- Changes held/blocked:
- Stop conditions:
- Rollback / forward-fix:
- Residual risks:

## I. Stakeholder communications
- Audiences informed:
- Message/version:
- ACK status:
- Next update / owner:
- Open commitments:

## J. Next priorities
1.
2.
3.

## K. Handoff confirmation
- Incoming read-back:
- Questions resolved:
- Unresolved gaps and temporary owner:
- Outgoing IC ACK:
- Incoming IC ACK:
- Transfer effective at UTC:
~~~

## 12. Ví dụ handoff hoàn chỉnh cho scenario

~~~text
[OPEN INCIDENT HANDOFF]
Incident: INC-EX-204 — Payment Confirmation degraded
Severity: Major (exercise policy)
As of: 06:55 UTC
Transfer target: 07:00 UTC
Outgoing IC: IC-A
Incoming IC: IC-B
Source of truth: Incident record INC-EX-204

IMPACT / STATE
- Một cohort giao dịch pending; request timeout đã giảm.
- Error rate đang thấp hơn peak nhưng vẫn theo dõi.
- Reconciliation chưa hoàn tất.
- Chưa đủ evidence để tuyên bố full recovery.

CONFIRMED
- D-01 hold retry cho cohort xác định đã được Payments Business Owner phê duyệt.
- Mitigation hiện tại vẫn active theo Technical Lead.
- Support đã nhận hướng dẫn tạm thời đã duyệt.

HYPOTHESIS / UNKNOWN
- Queue backlog và replication lag có thể liên quan.
- Chưa biết số giao dịch cuối cùng cần reconciliation.
- Chưa có approval bật lại retry.

DECISIONS IN FORCE
- D-01: tiếp tục hold retry; chỉ Payments Business Owner thay đổi.
- D-02: giữ mitigation; theo dõi capacity/queue/error.
- D-03: chưa tuyên bố full recovery khi reconciliation còn mở.

OPEN ACTIONS
- A-11 Payments Operations: reconciliation cohort, due 07:10 UTC.
- A-12 Database On-call: read-only evidence, BLOCKED chờ quyền.
- A-13 Technical Lead: trend/capacity check, due 07:00 UTC.
- A-14 Security Liaison: audit review, due 07:20 UTC.
- A-15 Support Liaison: update đã duyệt sau checkpoint, due 07:15 UTC.

DO NOT
- Không bật lại retry.
- Không replay/purge queue.
- Không chạy data repair nếu chưa có approval.
- Không tuyên bố full recovery khi chưa reconcile.

NEXT CHECKPOINT
07:05 access; 07:10 reconciliation; 07:15 Support; 07:20 Security; 07:25 IC review.

READ-BACK
Incoming IC xác nhận D-01, A-11/A-12 ownership, no-retry/no-replay restrictions, unknown data-integrity state và 07:25 checkpoint.

TRANSFER
Outgoing IC ACK:
Incoming IC ACK:
Effective transfer time: 07:00 UTC
Scribe record reference:
~~~

Đây là mẫu cho scenario. Trong incident thật, chỉ ghi những trạng thái đã được xác minh và liên kết tới evidence thực tế.

## 13. Các lỗi handoff phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ nói “tình hình ổn hơn” | Người nhận không biết impact và residual risk | Nêu facts, trend và recovery criteria |
| Kể lại toàn bộ chat | Mất thời gian, bỏ lỡ quyết định quan trọng | Dùng timeline highlights và source of truth |
| Không nói decision owner | Người nhận có thể thay đổi ngoài authority | Ghi decision, authority và condition |
| Giao action không có ACK | Task bị bỏ trống hoặc hai người cùng làm | Incoming owner read-back và accept |
| Không nêu deadline UTC | Múi giờ khác gây nhầm | Ghi timestamp và timezone |
| Gọi dashboard xanh là recovery | Bỏ qua data/business verification | Tách technical health và business/data state |
| Không nói điều không được làm | Người nhận có thể undo mitigation | Nêu explicit restrictions và stop conditions |
| Không chuyển stakeholder commitment | Lỡ hẹn update hoặc gửi thông tin sai | Bàn giao audience, version và next update |
| Người nhận không có quyền truy cập | Mất thời gian xin quyền trong incident | Kiểm tra access trước handoff |
| Hai IC cùng điều phối | Mệnh lệnh xung đột | Ghi thời điểm transfer và một command owner |
| Chuyển quyền khi chưa read-back | Người nhận không nắm rủi ro | Read-back critical facts/decisions/actions |
| Không có backup nếu người nhận vắng mặt | Command gap | Dùng roster/delegate và escalation |
| Ghi handoff sau khi kết thúc | Timeline và ownership không rõ | Scribe ghi tại thời điểm chuyển quyền |
| Không cập nhật khi impact thay đổi | Summary nhanh chóng lỗi thời | Có as-of timestamp và update ngay |
| Bàn giao qua kênh không được duyệt | Lộ dữ liệu hoặc mất audit | Dùng approved channel/source of truth |

## 14. Bài tập role-play 25 phút

### 14.1. Vai trò

- Người giao ca: Outgoing IC.
- Người nhận ca: Incoming IC.
- Technical Lead.
- Scribe/Observer.
- Business Owner hoặc facilitator đóng vai stakeholder.

### 14.2. Nhiệm vụ

Người giao có 7 phút trình bày handoff. Người nhận có 5 phút hỏi và read-back. Scribe ghi gaps. Facilitator sau đó đưa một inject mới: reconciliation phát hiện một nhóm transaction mismatch. Incoming IC phải cập nhật priority, owner, stakeholder và next checkpoint.

### 14.3. Các task bắt buộc

1. Nêu incident identity, severity và as-of time.
2. Tóm tắt impact, trend và recovery status.
3. Phân biệt ít nhất hai facts, một hypothesis và một unknown.
4. Read-back decision đang có hiệu lực và authority.
5. Nhận ownership tối thiểu hai action với deadline.
6. Nêu ít nhất hai điều không được làm.
7. Xác định stakeholder cần update và next update time.
8. Xác nhận source of truth và transfer time.

### 14.4. Acceptance criteria

- Không bỏ sót critical decision hoặc stop condition.
- Không có action quan trọng thiếu owner hoặc deadline.
- Incoming IC không nhận quyền phê duyệt ngoài delegation.
- Recovery state không bị mô tả cao hơn evidence.
- Người nhận xác nhận source of truth và next checkpoint.
- Handoff record có ACK của hai bên và timestamp.
- Khi inject mới xuất hiện, người nhận biết cách cập nhật impact/action và truyền thông.

## 15. Rubric đánh giá handoff

| Tiêu chí | 0 — Thiếu | 1 — Một phần | 2 — Đạt |
| --- | --- | --- | --- |
| Incident identity | Không rõ ID/severity | Có nhưng thiếu as-of/status | Đủ ID, severity, time và source |
| Impact/current state | Không nêu impact | Nêu nhưng thiếu trend/unknown | Impact, trend, mitigation và recovery state rõ |
| Facts/unknowns | Trộn lẫn hoặc suy đoán | Có phân biệt nhưng thiếu evidence | Phân biệt rõ và có reference |
| Decisions/authority | Bỏ sót hoặc sai authority | Nêu decision nhưng thiếu condition | Có owner, scope, rationale và trigger |
| Actions | Không owner/deadline | Có owner nhưng thiếu output/blocker | Owner, status, due, next step và acceptance |
| Risks/stop conditions | Không nêu | Nêu chung chung | Cụ thể, actionable và gắn runbook |
| Communications | Không bàn giao | Có audience nhưng thiếu version/commitment | Audience, message, ACK, next update rõ |
| Read-back/transfer | Chuyển quyền mơ hồ | Có ACK nhưng không read-back | Read-back và transfer timestamp được ghi |
| Source of truth/access | Không rõ | Có link nhưng không kiểm tra quyền | Nguồn chuẩn và access được xác nhận |

Điểm tối đa là 18. Ngưỡng đạt do chương trình đào tạo quy định. Bất kỳ lỗi critical nào như bỏ sót no-replay restriction, bật lại retry trái authority hoặc không có command owner đều phải được xử lý riêng, không bù bằng điểm cao ở tiêu chí khác.

## 16. Observer sheet và debrief

### 16.1. Observer sheet

~~~text
[SHIFT HANDOFF OBSERVATION]
Exercise ID:
Incident ID:
Outgoing role:
Incoming role:
Start/end UTC:

Observed:
- Impact summary complete?:
- Facts/hypotheses/unknowns distinguished?:
- Critical decisions read back?:
- Action owners/deadlines accepted?:
- Stop conditions stated?:
- Stakeholder commitments transferred?:
- Source of truth/access confirmed?:
- Transfer timestamp and ACK recorded?:

Gaps:
- Missing information:
- Ambiguous authority:
- Unowned action:
- Conflicting status:
- Access/tooling issue:
- Safety risk:

Evidence references:
Finding IDs:
Observer:
~~~

### 16.2. Debrief không đổ lỗi

Hỏi người tham gia:
- Phần nào khó hiểu hoặc khó xác minh nhất?
- Có thông tin nào chỉ người giao mới biết mà không có trong record?
- Quyết định nào thiếu authority, rationale hoặc condition?
- Action nào không có owner rõ hoặc deadline phù hợp?
- Có điểm nào người nhận cảm thấy áp lực phải ACK dù chưa hiểu?
- Handoff có đủ thời gian và kênh phù hợp không?
- Tool hoặc template nào làm chậm việc tiếp nhận?
- Nếu impact tăng trong lúc bàn giao, command continuity có rõ?
- Điều gì nên được thay đổi trong runbook, roster hoặc incident tooling?

Không đánh giá người giao là “thiếu trách nhiệm” chỉ vì summary chưa đủ. Tìm nguyên nhân trong workload, template, tooling, role design và quy trình.

## 17. Finding và action sau bài tập

| Finding | Cải tiến | Owner role | Acceptance criteria |
| --- | --- | --- | --- |
| Decision log không ghi condition | Bổ sung field scope/review trigger | Scribe/Incident Program | Handoff retest đọc lại đúng condition |
| Action không có incoming ACK | Thêm owner acceptance vào handoff | Operations Owner | Không còn critical action unowned |
| Không rõ backup IC | Cập nhật roster/delegate | Incident Manager | Tabletop gọi đúng backup |
| Recovery bị tuyên bố quá sớm | Tách technical/data/business gates | Service/Business Owner | Scenario unknown data state không đóng incident |
| Summary quá dài | Tạo one-page current state + references | Incident Coordinator | Incoming IC xác định ưu tiên trong thời gian mục tiêu |
| Stakeholder update bị lỡ | Gắn next update owner/deadline | Communications Lead | Exercise phát đúng version và checkpoint |
| Người nhận không có access | Pre-shift access check | Tool/Service Owner | Incoming role mở được critical source trước handoff |
| Handoff chỉ qua chat | Bổ sung structured record | Scribe/Tool Owner | Record có timeline, ACK và transfer time |

Mỗi action cần due date, evidence và người xác nhận. Không đóng finding chỉ vì template mới đã được tạo; phải retest với người nhận chưa tham gia viết template.

## 18. Biến thể tình huống để luyện thêm

### 18.1. Handoff khi severity tăng

Ngay trước thời điểm chuyển ca, lỗi lan sang region thứ hai. Người nhận cần xác nhận lại severity, command structure, staffing và stakeholder. Không tiếp tục handoff dựa trên summary cũ.

### 18.2. Handoff khi người giao phải rời ngay

Outgoing IC không thể hoàn tất buổi nói chuyện. Scribe dùng current source of truth, deputy nhận command theo policy, người giao bổ sung note nếu có thể. Ghi rõ unknowns và không giả định đã có read-back.

### 18.3. Handoff khi incident tool unavailable

Dùng approved offline log, voice bridge và contact tree. Chỉ định temporary source of truth và owner reconcile sau recovery. Không để các bản ghi cá nhân trở thành nguồn chuẩn không kiểm soát.

### 18.4. Handoff có security restriction

Incoming IC cần đủ context để điều phối nhưng không mặc nhiên có quyền đọc toàn bộ restricted evidence. Security Liaison xác nhận access theo need-to-know, bàn giao decision và action cần thiết, đồng thời giữ evidence trong restricted store.

### 18.5. Handoff khi có nhiều workstream

Technical Lead, Security Liaison và Business Owner có thể cần handoff riêng theo domain. IC đảm bảo các bản handoff thống nhất về incident state, priority, decision và next checkpoint.

## 19. Checklist dùng trong incident thật

**Trước handoff**
- [ ] Incident ID, severity, status và as-of UTC đã cập nhật.
- [ ] Impact, trend, facts, hypotheses và unknowns rõ.
- [ ] Timeline và evidence reference đầy đủ.
- [ ] Decision register phản ánh quyết định thực tế.
- [ ] Action register có owner, status, due time và blocker.
- [ ] Change/risk/stop conditions được ghi.
- [ ] Stakeholder, message version và next update commitment được chuyển.
- [ ] Incoming role và quyền truy cập được xác nhận.

**Trong handoff**
- [ ] Outgoing IC trình bày current state và priority.
- [ ] Incoming IC đặt câu hỏi.
- [ ] Critical decisions và restrictions được read-back.
- [ ] Open actions được nhận ownership rõ.
- [ ] Risk, stop conditions và escalation được xác nhận.
- [ ] Next checkpoint và source of truth được thống nhất.

**Sau handoff**
- [ ] Scribe ghi ACK và effective transfer time.
- [ ] Incoming IC cập nhật incident channel/source of truth.
- [ ] Stakeholder biết contact/IC mới nếu cần.
- [ ] Outgoing IC chỉ rời command sau transfer theo policy.
- [ ] Open questions có owner và deadline.
- [ ] Không có hai command owner cùng lúc.

## 20. Ghi nhớ

Bàn giao ca trong incident đang mở là chuyển giao command, context và accountability. Người giao cần trình bày impact, trạng thái, facts, unknowns, decisions, actions, risks, communications và next priorities. Người nhận phải read-back các điểm quan trọng, xác nhận authority, nhận ownership và biết nơi tìm evidence. Scribe ghi lại thời điểm chuyển quyền và ACK của hai bên.

Đừng dùng dashboard xanh để thay thế recovery verification; đừng biến hypothesis thành fact; đừng để action thiếu owner; đừng thay đổi decision ngoài authority; đừng để cam kết truyền thông biến mất khi đổi ca. Nếu người nhận chưa sẵn sàng, kích hoạt backup và giữ command ownership rõ ràng. Nếu công cụ unavailable, dùng fallback đã duyệt và reconcile sau khi phục hồi.

**Một handoff tốt giúp ca sau tiếp tục từ trạng thái đã được xác minh, thay vì phải tái dựng sự cố trong lúc thời gian và rủi ro vẫn đang tăng.**

