# Chuẩn hóa vòng đời sự cố và mẫu hồ sơ trước khi mở rộng tự động hóa

Một tổ chức có thể mua incident platform, kết nối alert, bật chatbot và tự động tạo ticket trong vài ngày. Nhưng nếu mỗi đội hiểu “incident declared”, “mitigated”, “restored” và “resolved” theo một cách khác nhau, hệ thống mới chỉ tự động hóa sự không nhất quán. Một service có thể đóng ticket khi API trả 200, đội khác chờ queue drain, còn đội thứ ba chỉ resolve sau khi data owner xác nhận reconciliation. Báo cáo tổng hợp vì thế không thể so sánh, workflow tự động có thể chuyển trạng thái sai và các thông báo gửi cho stakeholder có thể mâu thuẫn.

**Chuẩn hóa vòng đời sự cố và mẫu hồ sơ trước khi mở rộng tự động hóa** là bước nền tảng trong lộ trình áp dụng incident management. Tổ chức thống nhất các giai đoạn và trạng thái incident, tiêu chí phân cấp severity, vai trò và quyền quyết định, các mốc thời gian, dữ liệu tối thiểu cần ghi, mẫu communications, recovery criteria và cách đóng hồ sơ. Khi các định nghĩa này được các đội sử dụng ổn định và có bằng chứng, tổ chức mới nên tự động hóa việc tạo hồ sơ, routing, nhắc cập nhật, tổng hợp timeline, kiểm tra completeness và các hành động có rủi ro thấp.

Chuẩn hóa không có nghĩa ép mọi service vào một runbook giống hệt nhau. Cần thống nhất ngôn ngữ, lifecycle, dữ liệu và các control chung; domain owner vẫn định nghĩa recovery criteria, business impact và thao tác kỹ thuật phù hợp với service. Mục tiêu là tạo một quy trình đủ nhất quán để phối hợp và đo lường, đồng thời đủ linh hoạt để phản ánh đặc thù của từng hệ thống.

Bài học thuộc chương **Lộ trình áp dụng** của module DEVOPS_INCIDENT_MANAGEMENT. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung này tập trung vào chuẩn hóa cách vận hành và hồ sơ để tạo nền tảng cho việc mở rộng tự động hóa có kiểm soát.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao phải thống nhất incident lifecycle và record schema trước khi tự động hóa.
2. Phân biệt lifecycle phase, incident status, severity và workstream state.
3. Thiết kế state model với entry/exit criteria, authority và audit trail.
4. Chuẩn hóa severity, impact dimensions, ownership và escalation.
5. Xác định các trường dữ liệu tối thiểu cho incident record và event timeline.
6. Xây dựng các mẫu intake, triage, command, communications, mitigation, recovery và closure.
7. Thiết lập taxonomy, timestamp semantics, evidence references và data quality rules.
8. Xây dựng governance cho template, policy, version và exception.
9. Triển khai roadmap theo discovery, design, pilot, rollout và continuous improvement.
10. Đánh giá automation readiness và chọn workflow có rủi ro phù hợp.

## 1. Vì sao phải chuẩn hóa trước khi tự động hóa?

Tự động hóa làm tăng tốc độ thực hiện một quy trình. Nếu quy trình chưa rõ, nó cũng làm lỗi lan nhanh hơn và trên phạm vi rộng hơn.

### 1.1. Những vấn đề thường xuất hiện khi mỗi đội tự định nghĩa

- Severity SEV-1 ở đội này tương đương SEV-2 ở đội khác.
- Một đội coi mitigation là lúc command được gửi; đội khác coi là lúc impact giảm.
- Incident được đóng khi alert hết; đội khác chờ business journey và data verification.
- Không thống nhất ai có quyền declare, downgrade hoặc resolve.
- Một số hồ sơ thiếu impact onset, affected service hoặc customer scope.
- Status update được viết trong nhiều kênh với thông tin không đồng nhất.
- Postmortem action không có owner, due date hoặc acceptance criteria.
- Automation tạo ticket trùng, gửi page sai team hoặc đóng incident quá sớm.

Các vấn đề này khiến dashboard không đáng tin, handoff khó khăn và việc phân tích xu hướng thiếu cơ sở.

### 1.2. Nguyên tắc thiết kế

Một chuẩn dùng chung nên:

- Định nghĩa thuật ngữ và trạng thái theo cách có thể kiểm tra.
- Phân biệt quy trình bắt buộc với hướng dẫn theo domain.
- Ghi rõ owner, authority và escalation.
- Có dữ liệu tối thiểu đủ để điều phối, audit và phân tích.
- Cho phép unknown/estimated thay vì ép người dùng điền giá trị giả.
- Có audit trail cho thay đổi trạng thái, severity và timestamp.
- Có exception path cho incident đặc biệt.
- Được thử trong pilot và cải tiến từ feedback.

### 1.3. Chuẩn hóa ngôn ngữ trước giao diện

Đừng bắt đầu bằng việc cấu hình field trên một công cụ. Trước hết hãy thống nhất:

- Incident là gì và khi nào cần mở record?
- Khi nào declare incident?
- Những trạng thái nào có ý nghĩa?
- Ai được quyền chuyển trạng thái?
- “Mitigated”, “restored”, “resolved” và “closed” khác nhau ra sao?
- Bằng chứng nào cần có trước mỗi transition?

Sau khi có câu trả lời, mới ánh xạ vào ticketing, paging, chatops hoặc service management platform.

## 2. Phân biệt lifecycle phase, status, severity và workstream

Bốn khái niệm này liên quan nhưng không thay thế nhau.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Lifecycle phase | Incident đang ở giai đoạn hoạt động nào? | Intake, triage, command, mitigation, recovery, post-incident |
| Incident status | Trạng thái tổng thể của hồ sơ là gì? | Open, active, monitoring, resolved, closed |
| Severity | Mức độ nghiêm trọng theo impact/risk là gì? | SEV-1, SEV-2, SEV-3 |
| Workstream state | Một nhánh công việc đang ở đâu? | Investigating, blocked, mitigated, verified |

Một incident có thể ở phase recovery, status Monitoring, severity SEV-2 trong khi workstream payment reconciliation vẫn ở trạng thái Investigating. Không nên ép tất cả workstream phải có cùng trạng thái với incident cha.

### 2.1. Phase không phải state

Phase mô tả hoạt động chính đang diễn ra. Status mô tả lifecycle state của record. Tổ chức có thể dùng tên khác, nhưng cần có mapping rõ ràng.

Ví dụ:

- Phase: Triage.
- Status: Active.
- Severity: SEV-2.
- Workstream: Customer impact assessment — In progress.

### 2.2. Severity không phải priority của task

Severity phản ánh mức độ tác động/rủi ro của incident theo policy. Priority của task phản ánh thứ tự xử lý một action item. Không hạ severity chỉ vì team thiếu người hoặc có việc khác ưu tiên.

### 2.3. Incident status không thay thế business health

Incident record có thể ở Monitoring trong khi service đã đạt SLO; hoặc service metric nhìn chung tốt nhưng một cohort còn impact và incident vẫn Active. State transition phải dựa trên recovery criteria, không chỉ vào trạng thái màu xanh của dashboard.

## 3. Chuẩn hóa vòng đời incident end-to-end

Một lifecycle tham khảo gồm các giai đoạn dưới đây. Tổ chức có thể gộp/tách phase, nhưng phải giữ các decision points và evidence quan trọng.

### 3.1. Detect and intake

Mục tiêu:

- Nhận tín hiệu từ monitoring, support, customer, partner hoặc nhân viên.
- Ghi nhận thời điểm, nguồn và service nghi ngờ.
- Xác định có khả năng là incident hay chỉ là operational event.
- Tạo record hoặc liên kết vào incident hiện có.

Entry criteria: có signal hoặc report cần đánh giá.

Exit criteria: record được tạo/liên kết và có owner intake hoặc on-call nhận xử lý.

### 3.2. Triage and assess

Mục tiêu:

- Xác minh user/business impact.
- Xác định scope, severity và urgency.
- Tìm service owner/dependency liên quan.
- Chọn incident declaration/escalation path.

Entry criteria: signal được tiếp nhận.

Exit criteria: impact/severity ban đầu và next action được ghi; unknowns có owner.

### 3.3. Declare and command

Mục tiêu:

- Declare incident theo policy.
- Chỉ định Incident Commander và các role cần thiết.
- Thiết lập kênh phối hợp, incident record và update cadence.
- Xác định objectives và decision authority.

Entry criteria: severity/impact đạt điều kiện declare hoặc người có authority quyết định.

Exit criteria: command structure hoạt động và các workstream có owner.

### 3.4. Investigate and coordinate

Mục tiêu:

- Xây dựng hypothesis và thu thập evidence.
- Phân công workstream.
- Phối hợp service/dependency/vendor/security/data owners.
- Duy trì situational awareness và decision log.

Exit criteria: có đủ hiểu biết để chọn mitigation, hoặc có quyết định containment tạm thời khi root cause chưa rõ.

### 3.5. Mitigate and contain

Mục tiêu:

- Giảm impact hoặc ngăn lan rộng.
- Thực hiện action trong authority.
- Đo effective state và impact reduction.
- Xác định residual risk.

Exit criteria: impact giảm theo tiêu chí đã định hoặc có quyết định escalation/alternative plan.

### 3.6. Restore and verify

Mục tiêu:

- Khôi phục user journey/service.
- Xử lý queue, data reconciliation và downstream.
- Kiểm tra SLI/SLO, business invariants và cohort.
- Theo dõi stable window.

Exit criteria: recovery criteria đạt và domain owner xác nhận.

### 3.7. Resolve and close

Mục tiêu:

- IC/authority xác nhận incident đã resolved.
- Ghi residual work và follow-up.
- Gửi final status.
- Hoàn thiện record theo closure requirements.

Resolved và Closed có thể là hai trạng thái riêng. Closed không có nghĩa mọi post-incident action đã hoàn thành; action được theo dõi trong backlog riêng.

### 3.8. Post-incident review and improve

Mục tiêu:

- Tổ chức postmortem phù hợp với impact/risk.
- Xây dựng timeline và contributing factors.
- Ghi action có owner, due date và acceptance criteria.
- Cập nhật alert, runbook, architecture và training.
- Theo dõi action tới khi có evidence hoàn tất.

## 4. Thiết kế state model và transition rules

Một state model rõ giúp người dùng và automation biết điều gì được phép xảy ra tiếp theo.

### 4.1. Ví dụ incident status

| Status | Ý nghĩa | Điều kiện vào |
|---|---|---|
| New | Record vừa được tạo, chưa triage | Intake tạo hồ sơ |
| Acknowledged | Có người nhận trách nhiệm xử lý ban đầu | On-call/owner xác nhận |
| Active | Incident đang được điều tra/điều phối/mitigate | Triage xác nhận incident |
| Monitoring | Mitigation/recovery đã có hiệu lực, đang xác minh ổn định | Có recovery evidence ban đầu |
| Resolved | Recovery criteria đạt và authority xác nhận | IC/domain owner phê duyệt |
| Closed | Hồ sơ đã hoàn thiện các closure fields bắt buộc | Closure review hoàn tất |
| Cancelled/Non-incident | Signal không phải incident hoặc record trùng | Có lý do và người xác nhận |

Đây là ví dụ, không phải chuẩn bắt buộc cho mọi tổ chức. Có thể thêm trạng thái Pending vendor, Blocked hoặc Reopened nếu chúng phục vụ workflow. Tránh tạo quá nhiều state chỉ để phản ánh từng task nhỏ.

### 4.2. Transition cần có guard

Mỗi transition nên có:

- Source state.
- Target state.
- Điều kiện vào.
- Role có authority.
- Required fields/evidence.
- Side effect (notification, routing, automation).
- Audit event.
- Cách rollback/reopen nếu chuyển nhầm.

Ví dụ Active → Monitoring yêu cầu mitigation effective timestamp, impact trend và residual risk. Monitoring → Resolved yêu cầu recovery criteria, stable window và owner verification.

### 4.3. Reopen và recurrence

Nếu impact tái phát sau khi resolved:

- Xác định cùng incident/impact episode hay incident mới.
- Liên kết record cũ và record mới.
- Giữ lịch sử resolved transition.
- Ghi recurrence reason và evidence.
- Reopen theo policy, không xóa dấu vết lần resolve trước.

### 4.4. Cancelled/duplicate

Record không phải incident hoặc bị duplicate cần:

- Reason code.
- Link tới record chính nếu duplicate.
- Người xác nhận.
- Timestamp.
- Evidence/nguồn signal.

Không xóa record để làm giảm incident count.

## 5. Chuẩn hóa severity và impact assessment

Severity phải được hiểu thống nhất, nhưng ngưỡng cụ thể cần được tổ chức định nghĩa theo service criticality và business risk.

### 5.1. Impact dimensions

- Availability: chức năng có truy cập được không?
- Correctness/integrity: kết quả và dữ liệu có chính xác không?
- Latency/freshness: phản hồi hoặc dữ liệu có bị chậm không?
- Scope: bao nhiêu user, tenant, region hoặc operation bị ảnh hưởng?
- Business criticality: journey có liên quan thanh toán, login, fulfillment hoặc safety?
- Security/privacy: có dấu hiệu exposure hoặc unauthorized access không?
- Duration/trajectory: impact đang tăng, giảm hay tái phát?
- Workaround: người dùng có cách thay thế chấp nhận được không?

### 5.2. Severity rubric minh họa

| Mức | Mô tả tổng quát | Ví dụ |
|---|---|---|
| SEV-1 | Tác động nghiêm trọng, diện rộng hoặc rủi ro dữ liệu/security cao; cần command ngay | Critical journey ngừng trên nhiều region; integrity/security incident nghiêm trọng |
| SEV-2 | Tác động đáng kể tới một service/cohort quan trọng; workaround hạn chế hoặc không có | Checkout lỗi đáng kể ở một region; queue freshness vượt cam kết |
| SEV-3 | Tác động giới hạn, có workaround hoặc phạm vi nhỏ | Một nhóm tenant bị ảnh hưởng nhưng có phương án thay thế |
| SEV-4 | Tác động thấp, không khẩn cấp hoặc chỉ ảnh hưởng nội bộ | Lỗi dashboard không làm suy giảm user journey |

Severity criteria chính thức cần nêu threshold, ví dụ user percentage, revenue/transaction risk, duration, data impact và service tier. Không dùng bảng minh họa này thay cho policy đã được phê duyệt.

### 5.3. Initial, current và highest severity

Lưu:

- Initial severity.
- Current severity.
- Highest severity.
- Severity change history.
- Reason/evidence và approver.

Không ghi đè initial severity khi incident phát triển. Dữ liệu lịch sử cần phản ánh impact tại từng thời điểm.

### 5.4. Severity và response expectation

Với mỗi severity, định nghĩa:

- Acknowledge expectation.
- Incident declaration/IC requirement.
- Update cadence.
- Required roles.
- Escalation path.
- Postmortem expectation.

Đặt expectation phù hợp với staffing và service criticality. Không ghi thời hạn không có người/nguồn lực để thực hiện.

## 6. Chuẩn hóa vai trò, ownership và authority

Incident record cần làm rõ ai chịu trách nhiệm và ai có quyền quyết định.

### 6.1. Vai trò tối thiểu

| Role | Trách nhiệm |
|---|---|
| Incident Commander | Điều phối, ưu tiên, decision log và recovery declaration |
| Technical Lead | Điều phối điều tra và kỹ thuật |
| Service Owner | Xác nhận service behavior, domain risk và recovery |
| Communications Lead | Status update nội bộ/khách hàng theo policy |
| Scribe | Timeline, action, decision và evidence |
| Vendor Liaison | Làm việc với provider/partner |
| Security/Data Lead | Xử lý security/privacy/integrity concern |
| Support Lead | Tổng hợp customer impact và support response |

### 6.2. Authority matrix

Policy cần nói rõ ai được quyền:

- Declare incident.
- Assign/change severity.
- Approve mitigation có blast radius.
- Invoke failover/rollback.
- Disable feature/operation.
- Authorize data repair/replay.
- Send external/customer communication.
- Resolve/reopen/close incident.

Authority phụ thuộc loại action. IC điều phối không đồng nghĩa có quyền tự phê duyệt mọi thay đổi dữ liệu hoặc security.

### 6.3. Ownership theo service

Mỗi service cần:

- Primary owner/team.
- On-call route.
- Backup/escalation contact.
- Critical dependencies.
- Service tier/criticality.
- Recovery criteria.
- Runbook/playbook links.

Incident platform có thể lấy các thông tin này từ service catalog khi nguồn đã đáng tin và có owner.

## 7. Chuẩn hóa incident record: dữ liệu tối thiểu

Incident record là nguồn sự thật để điều phối và phân tích. Cần đủ dữ liệu để hiểu sự cố mà không biến intake thành một biểu mẫu quá dài.

### 7.1. Trường cốt lõi

| Nhóm | Trường |
|---|---|
| Identity | Incident ID, title, parent/related IDs |
| Classification | Service, environment, incident type, severity |
| Ownership | Reporter, incident owner, IC, on-call team |
| Impact | User journey, affected cohort/region, impact summary |
| Timeline | Detected, acknowledged, declared, mitigated, restored, resolved, closed |
| Coordination | Channel/bridge, workstreams, vendor case IDs |
| Status | Current state, state history, next update |
| Evidence | Dashboard/log/trace/change references |
| Decisions | Decision log and approver |
| Recovery | Criteria, verification evidence, residual risk |
| Closure | Resolution summary, follow-up links, closure owner |

### 7.2. Required vs conditional fields

Không yêu cầu người intake biết ngay root cause, exact impact onset hoặc final recovery time. Dùng field status:

- Required at intake.
- Required before declaration.
- Required before mitigation.
- Required before resolved.
- Required before close.
- Conditional by incident type/severity.

Cho phép unknown/estimated kèm reason. Không ép điền giá trị giả để vượt validation.

### 7.3. Trường không nên là free text duy nhất

Các trường phục vụ báo cáo như severity, service, environment, incident type, state và impact category nên có taxonomy chuẩn. Summary/description vẫn cần free text để giữ bối cảnh.

### 7.4. Không thu thập dữ liệu nhạy cảm không cần thiết

Incident record không nên chứa password, token, private key, raw payment credential hoặc PII ngoài policy. Dùng evidence reference và secure location khi cần.

## 8. Chuẩn hóa event timeline và timestamp

Timeline cần phân biệt event thực tế với thời điểm ghi nhận.

### 8.1. Event types

- impact_onset.
- signal_generated.
- alert_delivered.
- acknowledged.
- triage_started.
- incident_declared.
- ic_assigned.
- mitigation_approved.
- mitigation_applied.
- mitigation_effective.
- impact_reduced.
- service_restored.
- recovery_verified.
- resolved.
- closed.

### 8.2. Timestamp semantics

Mỗi event nên có:

- event_time (khi event xảy ra).
- observed_at (khi hệ thống quan sát).
- recorded_at (khi ghi vào record).
- source/system.
- actor.
- timezone/UTC.
- confidence: confirmed, estimated, approximate hoặc unknown.

### 8.3. Không ghi đè timeline

Nếu timestamp sai:

- Giữ giá trị cũ.
- Ghi giá trị điều chỉnh.
- Nêu reason và evidence.
- Ghi người sửa và thời điểm.
- Giữ audit history.

Incident có nhiều impact wave hoặc cohort cần lưu nhiều interval, không chỉ một start/end duy nhất.

## 9. Chuẩn hóa các mẫu hồ sơ theo lifecycle

Template giúp người tham gia ghi đúng thông tin tại đúng thời điểm. Template phải ngắn gọn, có hướng dẫn field và không yêu cầu thông tin chưa thể biết.

### 9.1. Intake template

Nội dung:

- What happened?
- When first observed?
- Service/environment.
- Signal source.
- User/business symptom.
- Reporter/contact.
- Related alert/change.
- Immediate safety/security concern.
- Initial owner/next action.

### 9.2. Triage template

- Affected journey/cohort/region.
- Known vs unknown impact.
- Severity and rationale.
- Trend: increasing/stable/decreasing.
- Suspected service/dependency.
- Current workaround.
- Required roles/escalation.
- Next assessment time.

### 9.3. Incident command template

- Incident objective.
- IC/Scribe/Technical Lead/Comms/Vendor Liaison.
- Communication channel.
- Workstreams and owners.
- Decision authority.
- Update cadence.
- Known facts/unknowns.
- Next decision/review time.

### 9.4. Mitigation decision template

- Problem and evidence.
- Proposed action.
- Scope/blast radius.
- Preconditions/approval.
- Expected outcome.
- Risks/side effects.
- Stop/rollback criteria.
- Owner.
- Applied/effective timestamps.
- Verification result.

### 9.5. Recovery template

- Critical journeys and recovery thresholds.
- SLI/SLO evidence.
- Queue/backlog/freshness.
- Data reconciliation/invariants.
- Downstream/provider status.
- Stable window.
- Residual impact.
- Domain owner sign-off.
- IC decision.

### 9.6. Closure template

- Resolution summary.
- Impact duration/scope.
- Recovery verification evidence.
- Final severity and history.
- Related change/vendor records.
- Communications completed.
- Postmortem required? rationale.
- Follow-up actions and owners.
- Closure reviewer/date.

## 10. Template governance và versioning

Template có thể trở thành một phần của workflow tự động. Vì vậy, thay đổi schema cần có governance.

### 10.1. Mỗi template cần

- Template ID và version.
- Purpose/scope.
- Owner.
- Required/optional/conditional fields.
- Field definitions and allowed values.
- Lifecycle stage where used.
- Privacy/data classification.
- Change history.
- Migration/deprecation notes.

### 10.2. Thay đổi breaking

Nếu đổi field name, allowed values hoặc state semantics, kiểm tra:

- API/integration.
- Dashboard/report.
- Automation rule.
- Existing records.
- Export/warehouse schema.
- Training and documentation.

Có thể cần schema version và migration window. Không xóa field cũ ngay nếu consumer còn phụ thuộc.

### 10.3. Một nguồn chuẩn

Lưu template chuẩn ở canonical source. Các công cụ incident management, chatops và analytics nên lấy từ source đã version hóa hoặc có quy trình đồng bộ. Tránh duy trì nhiều bản copy không có owner.

## 11. Chuẩn hóa communications và update cadence

Communications template nên dùng chung cấu trúc, nhưng nội dung phải phản ánh confirmed facts.

### 11.1. Internal update

Các thành phần:

- Incident ID, status, severity.
- Impact đã xác nhận.
- Thay đổi kể từ update trước.
- Mitigation/actions và hiệu lực.
- Unknowns/residual risks.
- Workstream owner.
- Next update time.

### 11.2. Customer update

Theo policy, nêu:

- Chức năng bị ảnh hưởng.
- Thời gian/đối tượng bị ảnh hưởng nếu đã xác nhận.
- Trạng thái hiện tại.
- Workaround đã xác minh.
- Thời điểm cập nhật tiếp theo.

Không nêu root cause hoặc ETA chưa được xác nhận.

### 11.3. Update cadence

Cadence có thể theo severity và mức thay đổi impact. Khi không có tiến triển mới, vẫn có thể gửi update ngắn nếu đã hứa thời điểm cập nhật. Nếu cadence thay đổi, ghi ai quyết định và lý do.

### 11.4. Canonical status

Incident record là nguồn status chuẩn; chat channel hỗ trợ phối hợp. Nếu status trong chat khác record, IC/Scribe cần cập nhật và làm rõ nguồn nào hiện hành.

## 12. Chuẩn hóa recovery và closure criteria

Không thể tự động hóa resolve/close nếu không biết “recovered” nghĩa là gì.

### 12.1. Recovery criteria theo service

Service owner định nghĩa:

- Critical user journeys.
- SLI/SLO thresholds.
- Stable observation window.
- Queue/freshness/backlog objectives.
- Data integrity invariants.
- Provider/downstream dependencies.
- Cohort/region coverage.
- Required domain sign-off.

### 12.2. Mitigated, restored, verified, resolved

| Term | Định nghĩa |
|---|---|
| Mitigated | Impact đã giảm/được containment theo tiêu chí |
| Restored | Critical service journey đạt recovery threshold |
| Verified | Data/downstream/monitoring và residual scope đã được kiểm tra |
| Resolved | IC/authority xác nhận incident đáp ứng closure policy |
| Closed | Record hoàn tất metadata và review cần thiết |

### 12.3. Closure không có nghĩa postmortem actions hoàn tất

Incident có thể đóng khi recovery criteria đạt và hồ sơ được hoàn thiện. Action sau incident tiếp tục trong backlog có owner, due date và acceptance criteria. Liên kết action với incident ID để giữ traceability.

### 12.4. Reopen policy

Nếu impact tái phát hoặc recovery verification không còn hợp lệ, có thể reopen hoặc tạo incident liên quan theo policy. Ghi reason và link; không xóa trạng thái resolved trước đó.

## 13. Data governance và chất lượng hồ sơ

Tự động hóa và analytics phụ thuộc vào dữ liệu có cấu trúc và đáng tin.

### 13.1. Data quality rules

- Incident ID duy nhất.
- Service và severity dùng taxonomy được quản lý.
- Timestamp có timezone và semantics.
- Required fields phụ thuộc lifecycle stage.
- State transitions hợp lệ.
- Owner/approver là identity/role hợp lệ.
- Evidence references truy cập được.
- PII/secrets không xuất hiện ngoài policy.
- Duplicate/parent-child relationships rõ.

### 13.2. Không ép completeness bằng dữ liệu giả

Nếu chưa biết impact onset, lưu unknown/estimated và tạo follow-up. Không dùng declaration time để thay thế mà không chú thích. Nếu root cause chưa rõ, ghi “unknown/under investigation” thay vì chọn một nguyên nhân tạm để qua form.

### 13.3. Retention và access

Quy định:

- Ai có thể xem/sửa record.
- Evidence nào cần restricted access.
- Retention period theo policy.
- Cách redaction.
- Audit trail.
- Export/analytics access.

Incident record có thể chứa thông tin security, customer hoặc vendor nhạy cảm; không mặc định mọi participant đều cần quyền xem tất cả evidence.

## 14. Roadmap áp dụng theo giai đoạn

Một rollout hiệu quả đi theo các bước nhỏ, có exit criteria và feedback loop.

### Giai đoạn 0 — Discovery và baseline

Mục tiêu: hiểu quy trình hiện tại và xác định khoảng trống.

Hoạt động:

- Phỏng vấn service owners, SRE, support, security, data và incident commanders.
- Thu thập workflow/templates hiện có.
- Phân tích một mẫu incident đã khử dữ liệu nhạy cảm.
- Liệt kê severity, status, role và field đang được dùng.
- Xác định công cụ, integration và source of truth.
- Đo baseline: missing fields, state inconsistencies, update delays, closure quality.

Deliverables:

- Current-state map.
- Terminology inventory.
- Gap/risk register.
- Stakeholder map.
- Pilot candidate services.

Exit criteria:

- Có owner cho discovery.
- Các khác biệt chính được ghi nhận.
- Sponsor và service owners đồng ý phạm vi thiết kế.

### Giai đoạn 1 — Thiết kế standard tối thiểu

Mục tiêu: tạo minimum viable incident standard.

Hoạt động:

- Chốt lifecycle phases và status model.
- Định nghĩa severity rubric và response expectations.
- Chốt role/authority/escalation.
- Xác định required/conditional fields.
- Viết intake, triage, command, update, mitigation, recovery và closure templates.
- Định nghĩa event/timestamp semantics.
- Xác định privacy, retention và audit requirements.
- Thiết lập exception/reopen/duplicate policy.

Deliverables:

- Incident management standard.
- State transition matrix.
- Severity/authority matrix.
- Incident record schema.
- Template pack.
- Metric definitions.

Exit criteria:

- Domain owners review.
- Security/privacy/data requirements được xác nhận.
- Có ví dụ record hoàn chỉnh và được walkthrough.

### Giai đoạn 2 — Pilot trên phạm vi nhỏ

Mục tiêu: kiểm tra chuẩn trong công việc thực tế.

Hoạt động:

- Chọn 2–3 service có mức độ và kiến trúc khác nhau.
- Đào tạo on-call/IC/support.
- Dùng templates và lifecycle chuẩn trong incident thật theo policy.
- Thu thập friction và missing fields.
- Thực hiện tabletop để kiểm tra state transitions và recovery gates.
- So sánh báo cáo giữa các service.

Deliverables:

- Pilot incident records.
- Feedback log.
- Updated templates/definitions.
- Pilot evaluation.
- Automation candidate list.

Exit criteria:

- Người dùng hiểu state/severity.
- Record đủ dữ liệu cho triage và review.
- Không có blocker nghiêm trọng về authority/privacy.
- Service owners xác nhận recovery criteria khả thi.

### Giai đoạn 3 — Chuẩn hóa và mở rộng adoption

Mục tiêu: đưa standard vào các đội có liên quan.

Hoạt động:

- Version hóa và publish standard/templates.
- Tích hợp vào onboarding/on-call handoff.
- Cập nhật service catalog/runbook links.
- Thiết lập training và champion network.
- Mở rộng theo service tier hoặc business domain.
- Thiết lập review cadence và exception handling.

Deliverables:

- Published standard.
- Service adoption register.
- Training materials.
- Owner/exception register.
- Governance review schedule.

Exit criteria:

- Các service trong scope có owner, severity mapping và recovery criteria.
- Người trực biết cách mở/triage/update/resolve incident.
- Data quality đạt ngưỡng pilot đã thống nhất.

### Giai đoạn 4 — Tự động hóa có kiểm soát

Mục tiêu: giảm thao tác lặp lại mà vẫn giữ authority và safety.

Ưu tiên:

- Auto-create incident từ alert đủ điều kiện.
- Auto-populate service/owner/severity suggestion từ service catalog.
- Auto-link alert, dashboard, change và vendor case.
- Auto-capture event timestamps.
- Nhắc update theo cadence.
- Kiểm tra field completeness trước closure.
- Tạo post-incident action record từ template đã duyệt.

Không tự động:

- Hạ severity chỉ dựa trên một metric.
- Resolve/close khi chỉ alert xanh.
- Thực hiện destructive mitigation không có authority.
- Retry payment/data operation khi outcome unknown.
- Gửi customer communication chưa được phê duyệt.

Exit criteria:

- Data contracts ổn định.
- Owner và exception path rõ.
- Audit/rollback/monitoring cho automation sẵn sàng.
- Human approval được giữ ở decision có rủi ro.

### Giai đoạn 5 — Đo lường và cải tiến liên tục

Mục tiêu: duy trì chất lượng khi hệ thống và tổ chức thay đổi.

Hoạt động:

- Review incident records và transition anomalies.
- Đo TTD/TTA/TTM/TTR và data completeness.
- Phân tích postmortem/action completion.
- Review template/version theo lịch và event trigger.
- Chạy drill cho automation failure và handoff.
- Retire field/workflow không còn phù hợp.

Deliverables:

- Operational scorecard.
- Quarterly standard review.
- Improvement backlog.
- Automation risk review.

## 15. Chọn pilot service và phạm vi rollout

Không nên chọn pilot chỉ vì service có đội ngũ nhiệt tình hoặc ít incident.

### 15.1. Tiêu chí chọn pilot

- Có service owner và on-call rõ.
- Có critical user journey/SLI.
- Có đủ incident examples để kiểm tra workflow.
- Có dependency nội bộ hoặc external để kiểm tra coordination.
- Có người tham gia feedback.
- Có mức độ rủi ro phù hợp để thử quy trình.
- Có thể đo baseline và kết quả.

### 15.2. Portfolio pilot

Một nhóm pilot có thể gồm:

- Một service API đồng bộ.
- Một service xử lý queue/event bất đồng bộ.
- Một journey phụ thuộc vendor.
- Một platform/shared dependency.

Sự đa dạng này giúp kiểm tra standard có đủ linh hoạt trước khi mở rộng.

### 15.3. Không chọn pilot quá lớn

Nếu pilot gồm quá nhiều service và stakeholder, khó xác định vấn đề đến từ standard, tooling hay coordination. Bắt đầu đủ nhỏ để quan sát và đủ đa dạng để kiểm tra các failure mode quan trọng.

## 16. Automation readiness: điều kiện trước khi bật workflow

Mỗi automation cần một readiness assessment riêng. Không phải toàn bộ incident lifecycle phải tự động hóa cùng lúc.

### 16.1. Readiness gates

| Gate | Câu hỏi |
|---|---|
| Definition | Trigger/state/field có định nghĩa ổn định? |
| Ownership | Có owner và backup cho workflow? |
| Data | Input có nguồn tin cậy, timestamp và quality flag? |
| Authority | Action có nằm trong quyền của automation? |
| Safety | Có guardrail, rate limit và stop condition? |
| Idempotency | Retry có gây duplicate record/action không? |
| Observability | Có log, metric và audit cho automation? |
| Recovery | Có rollback/disable path? |
| Human override | Người có thẩm quyền có thể pause/override? |
| Testing | Có unit/integration/simulation/drill? |

### 16.2. Bắt đầu bằng low-risk automation

Ví dụ:

- Prefill service metadata từ catalog.
- Tạo draft incident record từ alert.
- Gắn dashboard/runbook links.
- Ghi event timestamp từ paging system.
- Nhắc người phụ trách cập nhật.
- Phát hiện missing required fields.
- Tạo draft postmortem/action list.

Các workflow này giảm thao tác lặp lại mà không tự đưa ra quyết định recovery có rủi ro cao.

### 16.3. Human-in-the-loop

Giữ người có authority cho:

- Severity override.
- Major mitigation approval.
- Failover hoặc data repair.
- Security containment có ảnh hưởng rộng.
- External/customer communication.
- Resolve/close nếu recovery criteria phức tạp.

Có thể tự động đề xuất hoặc thu thập evidence, nhưng quyền quyết định cần rõ.

### 16.4. Automation failure mode

Chuẩn bị cho:

- Duplicate alert/record.
- Stale service catalog mapping.
- Missing/late telemetry.
- Wrong severity suggestion.
- Notification delivery failure.
- State transition race.
- Retry storm.
- Automation credential expiry.
- Workflow chạy khi incident đã cancelled/resolved.

Mỗi failure mode cần owner, alerting, fallback và cách tắt automation an toàn.

## 17. Đo adoption và hiệu quả chuẩn hóa

Không đo adoption chỉ bằng số lượng người đã tham gia training hoặc số template đã publish.

### 17.1. Adoption metrics

- Tỷ lệ service trong scope có owner và on-call route.
- Tỷ lệ incident dùng lifecycle/status chuẩn.
- Tỷ lệ incident có severity rationale.
- Tỷ lệ record có required fields theo stage.
- Tỷ lệ workstream có owner.
- Tỷ lệ update đúng cadence.
- Tỷ lệ recovery có evidence/domain sign-off.
- Tỷ lệ closure record liên kết follow-up actions.

### 17.2. Process quality

- Thời gian từ alert tới acknowledgement/triage.
- Tỷ lệ state transition hợp lệ.
- Số incident bị reopen/recurrence.
- Tỷ lệ duplicate records.
- Tỷ lệ missing/estimated timestamps.
- Tỷ lệ action có owner/acceptance criteria.
- Action completion và retest rate.

### 17.3. Outcome metrics

- TTD/TTA/TTM/TTR theo severity/service/journey.
- User impact duration.
- SLO/error budget impact.
- Residual data/queue recovery time.
- Recurrence của failure mode.
- Runbook/alert improvement được kiểm chứng.

### 17.4. Không tối ưu adoption bằng cách ép điền

Một record có đủ field nhưng toàn giá trị mặc định không phải record chất lượng. Theo dõi evidence, unknowns, correction rate và feedback. Nếu form quá dài, rút gọn hoặc chuyển field sang conditional.

## 18. Quản trị thay đổi và thúc đẩy adoption

Chuẩn hóa incident management ảnh hưởng đến thói quen, vai trò và cách đánh giá công việc. Cần quản lý thay đổi như một chương trình vận hành.

### 18.1. Stakeholder map

- Engineering/service owners.
- SRE/platform/on-call.
- Support/customer operations.
- Security/privacy.
- Data/finance/payment.
- Vendor management/procurement.
- Leadership/risk/compliance.

Mỗi nhóm có nhu cầu khác nhau. IC cần workflow nhanh; leadership cần status đáng tin; data owner cần recovery proof; support cần customer-safe wording.

### 18.2. Champion network

Chọn champion tại các domain để:

- Thu feedback.
- Hỗ trợ pilot.
- Giải thích severity/state.
- Nhận diện template friction.
- Chia sẻ bài học giữa các đội.
- Báo exception và training gap.

Champion không thay thế policy owner hoặc service owner.

### 18.3. Training theo vai trò

| Nhóm | Nội dung |
|---|---|
| On-call | Intake, triage, severity, record, escalation |
| IC | Command structure, decisions, updates, recovery gates |
| Technical lead | Workstream, evidence, mitigation and verification |
| Communications/Support | Confirmed facts, customer impact, update cadence |
| Service owner | Ownership, recovery criteria, runbook and sign-off |
| Tool/platform admin | Schema, access, automation guardrails, audit |
| Leadership | Severity, escalation, decision authority and status interpretation |

### 18.4. Feedback channel

Cho phép người dùng báo:

- Field khó hiểu.
- Template quá dài.
- Status transition thiếu.
- Alert routing sai.
- Thiếu quyền.
- Recovery criteria không phù hợp.
- Automation gây duplicate hoặc noise.

Review feedback định kỳ và ghi quyết định giữ/sửa/bỏ với lý do.

## 19. Migration từ quy trình cũ

Không cần sửa lịch sử hàng loạt nếu chưa có mapping đáng tin.

### 19.1. Mapping state

Tạo mapping giữa legacy states và standard states:

| Legacy state | Standard state gợi ý | Điều kiện |
|---|---|---|
| New/Reported | New | Chưa triage |
| Assigned | Acknowledged hoặc Active | Tùy đã xác nhận trách nhiệm chưa |
| In Progress | Active | Đang xử lý |
| Workaround | Active/Monitoring | Phụ thuộc impact và recovery evidence |
| Fixed | Monitoring hoặc Resolved | Cần xác minh tiêu chí |
| Done | Closed | Chỉ khi closure requirements đạt |
| Duplicate | Cancelled/Non-incident | Có link tới record chính |

Không map tự động khi legacy value mơ hồ. Ghi Unknown/Needs review.

### 19.2. Mapping severity

So sánh rubric cũ và mới bằng sample incident đã khử dữ liệu. Lưu original severity và mapped severity cùng mapping version. Không dùng mapped severity để thay đổi kết quả lịch sử mà không có audit.

### 19.3. Migration data

- Xác định source of truth.
- Backup/export theo policy.
- Chọn field mapping.
- Kiểm tra duplicate/parent-child.
- Kiểm tra timezone.
- Giữ legacy ID.
- Ghi migration batch/version.
- Validate sample và reconcile counts.
- Có rollback plan.

### 19.4. Coexistence window

Trong giai đoạn chuyển đổi, có thể cần đọc legacy record nhưng chỉ tạo mới ở workflow chuẩn. Nêu rõ ngày cutover, ngoại lệ và cách xử lý incident đang mở qua thời điểm cutover.

## 20. Governance và ownership của standard

Chuẩn phải có người quản lý, lịch review và quy trình exception.

### 20.1. Vai trò governance

- Standard Owner: chịu trách nhiệm nội dung và version.
- Incident Process Council: phê duyệt thay đổi lớn và exception.
- Service Owner: định nghĩa domain impact/recovery criteria.
- Tool Owner: triển khai schema/integration/automation.
- Data Owner: taxonomy, retention và analytics semantics.
- Security/Privacy: access và sensitive data requirements.
- Training Lead/Champions: adoption và feedback.

### 20.2. Review triggers

Review standard khi:

- Incident nghiêm trọng bộc lộ gap.
- State/field gây hiểu nhầm.
- Service portfolio hoặc operating model thay đổi.
- Tool migration/schema change.
- Security/privacy requirement thay đổi.
- Automation gây lỗi hoặc duplicate.
- Exercise cho thấy role/authority không rõ.

### 20.3. Exception policy

Exception cần:

- Lý do.
- Service/scope.
- Risk.
- Compensating control.
- Approver.
- Expiry/review date.
- Migration plan nếu exception tạm thời.

Không để exception vĩnh viễn chỉ vì đội chưa có thời gian áp dụng standard.

## 21. Ví dụ lộ trình 90 ngày

Đây là ví dụ để tổ chức điều chỉnh theo quy mô, không phải deadline mặc định.

| Thời gian | Trọng tâm | Kết quả |
|---|---|---|
| Tuần 1–2 | Discovery và baseline | Current-state map, gap register, sponsor |
| Tuần 3–4 | Thiết kế lifecycle, severity, role và record schema | Draft standard và template pack |
| Tuần 5 | Review liên chức năng và tabletop | Standard được hiệu chỉnh, recovery gates rõ |
| Tuần 6–7 | Pilot trên 2–3 service | Record thật/pilot feedback và friction log |
| Tuần 8 | Điều chỉnh template, taxonomy và training | Candidate standard version 1 |
| Tuần 9–10 | Rollout theo domain/service tier | Owner register và adoption tracking |
| Tuần 11 | Bật low-risk automation | Draft record, metadata, timestamp, reminders |
| Tuần 12–13 | Review outcome và mở rộng có điều kiện | Automation readiness review và roadmap tiếp |

### 21.1. Điều kiện để tiếp tục qua từng giai đoạn

Không mở rộng chỉ vì đã hết tuần. Chuyển giai đoạn khi exit criteria đạt, owner xác nhận và các blocker quan trọng được xử lý hoặc có exception được phê duyệt.

## 22. Mẫu incident record chuẩn

YAML sau minh họa cấu trúc dữ liệu. Điều chỉnh field names và enum theo incident platform của tổ chức.

```yaml
incident:
  id: "INC-EXAMPLE-006"
  schema_version: "1.0"
  title: "Checkout completion degraded in region-a"
  service: "checkout"
  environment: "production"
  incident_type: "dependency_degradation"

  classification:
    severity_initial: "SEV-2"
    severity_current: "SEV-2"
    severity_highest: "SEV-2"
    impact_categories:
      - "availability"
      - "transaction_completion"
    severity_rationale: "Critical checkout journey degraded for one region"

  lifecycle:
    phase: "recovery"
    status: "monitoring"
    declared_at: "2026-12-01T09:30:00Z"
    resolved_at: null
    closed_at: null

  impact:
    onset_at: "2026-12-01T09:20:00Z"
    onset_confidence: "estimated"
    journeys:
      - "checkout"
    regions:
      - "region-a"
    customer_scope: "web checkout cohort"
    summary: "Checkout timeout increased; some payment operations pending"

  ownership:
    incident_commander: "IC-On-Call"
    technical_lead: "Checkout-Service-Owner"
    scribe: "Incident-Scribe"
    communications_lead: "Support-Comms"
    vendor_liaison: "Vendor-Operations"
    service_owner: "Checkout-Team"

  coordination:
    channel: "incident-INC-EXAMPLE-006"
    vendor_case_ids:
      - "VENDOR-CASE-123"
    related_change_ids:
      - "CHG-EXAMPLE-100"

  recovery:
    mitigation_effective_at: "2026-12-01T10:08:00Z"
    service_restored_at: null
    recovery_verified_at: null
    criteria:
      - "Checkout success ratio within target"
      - "Pending payment operations reconciled"
      - "Queue freshness within objective"
    residual_risks:
      - "Four logical operations still unknown"

  closure:
    resolution_summary: null
    postmortem_required: true
    postmortem_ref: null
    follow_up_action_refs: []
```

Không đưa secret, raw payment credentials hoặc PII vào record. Field null/unknown phải được giữ đúng nghĩa, không tự điền bằng giá trị giả.

## 23. Mẫu lifecycle transition matrix

| From | To | Required evidence | Authority | Automation guidance |
|---|---|---|---|---|
| New | Acknowledged | Owner/ack event | On-call/assigned team | Có thể tự ghi ack từ paging audit |
| Acknowledged | Active | Triage xác nhận incident | Incident lead/IC theo policy | Có thể đề xuất, cần xác nhận nếu severity cao |
| Active | Monitoring | Mitigation effective và impact trend | IC + domain owner khi cần | Tạo draft/nhắc evidence; không tự chuyển chỉ từ command success |
| Monitoring | Resolved | Recovery criteria và sign-off | IC/authorized owner | Có thể validate field; quyết định vẫn có authority |
| Resolved | Closed | Closure fields và review | Closure owner | Có thể kiểm tra completeness |
| Resolved | Active/Reopened | Recurrence hoặc recovery invalid | IC/authorized role | Tạo alert/suggest; không xóa history |
| New/Active | Cancelled | Non-incident/duplicate reason | Authorized triage owner | Có thể gợi ý duplicate, cần xác nhận |

## 24. Mẫu internal status update

```text
INCIDENT UPDATE — [UTC timestamp]

Incident: [ID / title]
Status: [New / Active / Monitoring / Resolved]
Severity: [value + rationale]
IC: [role/contact]

Impact:
- [Affected journey, cohort, region]
- [Confirmed user/business symptom and time window]

Current understanding:
- Confirmed facts: [facts and evidence]
- Unknowns: [open questions and owners]

Actions:
- [Mitigation/investigation, owner, current result]

Recovery:
- [Criteria met]
- [Criteria pending / residual risks]

Next update: [UTC time]
```

## 25. Mẫu closure review

```yaml
closure_review:
  incident_id: "INC-EXAMPLE-006"
  reviewer: "Incident Process Owner"
  reviewed_at: "2026-12-02T10:00:00Z"
  checks:
    impact_summary_present: true
    severity_history_present: true
    key_timestamps_have_sources: true
    decisions_and_approvals_linked: true
    recovery_criteria_verified: false
    residual_risk_has_owner: true
    final_communications_linked: true
    postmortem_or_rationale_present: true
  result: "blocked"
  blockers:
    - "Payment reconciliation evidence not attached"
  action_owner: "Payment Domain Owner"
  due_date: "2026-12-03"
```

Closure review minh họa đang blocked vì thiếu evidence. Không chuyển Closed chỉ để hoàn tất workflow.

## 26. Những lỗi thường gặp khi chuẩn hóa và mở rộng

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Bắt đầu bằng cấu hình tool | Tool phản ánh các định nghĩa chưa thống nhất | Chốt lifecycle, role và data semantics trước |
| Trộn phase với status | Workflow khó hiểu và analytics sai | Tách phase/status/severity/workstream |
| Severity không có rubric | Đội phân cấp khác nhau | Dùng impact dimensions và examples |
| Chỉ có một status “resolved” | Không biết mitigation/recovery đang ở đâu | Tách Monitoring, Resolved, Closed theo nhu cầu |
| Required fields quá nhiều lúc intake | Chậm triage, dữ liệu bị bịa | Required theo lifecycle stage |
| Ép timestamp chính xác khi không có evidence | Metrics sai | Cho phép estimated/unknown và confidence |
| Free text cho mọi taxonomy | Khó phân tích | Controlled values cộng narrative |
| Auto-close theo alert green | Bỏ sót queue/data/customer impact | Recovery gates và owner sign-off |
| Auto-lower severity | Che impact | Human authority và audit |
| Không có reopen policy | Recurrence bị mất dấu | Reopen/link và giữ transition history |
| Pilot quá rộng | Không tìm được nguyên nhân friction | Pilot nhỏ nhưng đa dạng |
| Training chỉ một lần | Adoption giảm sau rollout | Role-based training và champions |
| Không có template owner | Schema drift | Versioning và governance |
| Migration ghi đè lịch sử | Mất traceability | Giữ legacy values và mapping version |
| KPI completeness hình thức | Field đầy nhưng không đáng tin | Đo evidence và correction rate |
| Automation không có kill switch | Lỗi lan rộng | Guardrail, monitoring, disable/rollback |
| Exception không hết hạn | Standard bị phân mảnh | Owner, approver và expiry |
| Không đo action effectiveness | Postmortem backlog không cải thiện | Acceptance criteria và retest |

## 27. Tình huống thực hành

**Tình huống A — Hai đội dùng “resolved” khác nhau.** Một đội dùng khi mitigation chạy; đội kia chờ data reconciliation.

*Gợi ý:* Tách Mitigated, Restored, Verified, Resolved và Closed; định nghĩa entry/exit criteria.

**Tình huống B — Tool yêu cầu root cause lúc intake.**

*Gợi ý:* Chuyển root cause thành field conditional/post-incident; intake chỉ cần symptom, impact, source và owner.

**Tình huống C — Severity SEV-1 ở một service nhưng SEV-3 ở service khác cho impact tương tự.**

*Gợi ý:* Xây severity rubric theo impact dimensions và service criticality, review bằng sample incidents.

**Tình huống D — Alert tự tạo nhiều incident record trùng.**

*Gợi ý:* Định nghĩa deduplication key, parent/child link và human review cho ambiguous match.

**Tình huống E — Automation tự đóng incident khi alert hết.**

*Gợi ý:* Tắt auto-close, xác định recovery gates và yêu cầu IC/domain owner xác nhận.

**Tình huống F — Pilot service không có recovery criteria.**

*Gợi ý:* Tạm dừng automation readiness; service owner định nghĩa critical journeys, SLI và data invariants.

**Tình huống G — Migration severity làm thay đổi lịch sử.**

*Gợi ý:* Giữ original value, mapped value và mapping version; không overwrite audit history.

**Tình huống H — Một incident đang mở qua ngày cutover.**

*Gợi ý:* Quy định coexistence mapping, giữ record ID và chuyển state có audit; không tạo record mới không liên kết.

**Tình huống I — Template yêu cầu customer count nhưng chưa có dữ liệu.**

*Gợi ý:* Cho phép unknown/estimated, ghi source/confidence và tạo follow-up.

**Tình huống J — IC có quyền declare nhưng không có quyền data repair.**

*Gợi ý:* Authority matrix tách quyền điều phối khỏi quyền domain; yêu cầu Data Owner approval.

**Tình huống K — Dashboard báo TTR giảm nhưng incident reopen tăng.**

*Gợi ý:* Phân tích recovery criteria, close timing, severity mix và recurrence; không kết luận chỉ từ TTR.

**Tình huống L — Một team muốn exception vĩnh viễn.**

*Gợi ý:* Ghi risk, compensating control, approver và expiry/review date; yêu cầu migration plan.

**Tình huống M — Incident record có raw token trong log excerpt.**

*Gợi ý:* Hạn chế access, xử lý exposure theo policy, redact/rotate nếu cần và sửa evidence handling.

**Tình huống N — Automation gửi customer update từ draft AI-generated.**

*Gợi ý:* Yêu cầu approval và confirmed facts; giới hạn automation ở tạo draft/validation nếu chưa có authority.

**Tình huống O — Service owner thay đổi recovery criteria trong incident.**

*Gợi ý:* Ghi decision, reason, authority và timestamp; không sửa tiêu chí ngầm để đạt resolved.

**Tình huống P — Pilot đạt adoption nhưng on-call phản hồi form quá dài.**

*Gợi ý:* Xem field usage và lifecycle stage, chuyển field sang conditional hoặc auto-populate có nguồn; giữ lại dữ liệu thực sự cần.

## 28. Checklist chuẩn hóa trước tự động hóa

**Lifecycle và severity**

- [ ] Lifecycle phases được định nghĩa.
- [ ] Status có entry/exit criteria và transition authority.
- [ ] Phase, status, severity và workstream được tách rõ.
- [ ] Severity rubric có impact dimensions và examples.
- [ ] Severity changes có history, reason và approver.
- [ ] Reopen, duplicate, cancelled và exception được định nghĩa.

**Roles và recovery**

- [ ] IC, Technical Lead, Scribe, Communications và domain owners rõ.
- [ ] Authority matrix bao gồm declare, mitigation, data/security và resolve.
- [ ] Service owner/on-call route/dependency được quản lý.
- [ ] Critical user journeys và recovery criteria được định nghĩa.
- [ ] Mitigated, restored, verified, resolved và closed được phân biệt.

**Record và templates**

- [ ] Incident ID và schema version ổn định.
- [ ] Required/conditional fields theo lifecycle stage.
- [ ] Taxonomy cho service, type, severity, status và impact.
- [ ] Timeline có event semantics, UTC và confidence.
- [ ] Intake, triage, command, mitigation, recovery, update và closure templates sẵn sàng.
- [ ] Evidence references, privacy và retention được xác định.
- [ ] Template có owner, version và change history.

**Adoption**

- [ ] Current-state map và baseline được thu thập.
- [ ] Pilot có service đa dạng và owner tham gia.
- [ ] Training theo role và champion network.
- [ ] Feedback/exception workflow hoạt động.
- [ ] Migration giữ legacy ID và audit history.
- [ ] Exit criteria được dùng trước khi mở rộng.

**Automation readiness**

- [ ] Trigger/state/data semantics ổn định.
- [ ] Input có source, quality và ownership.
- [ ] Idempotency và duplicate handling được test.
- [ ] Audit, monitoring, kill switch và rollback sẵn sàng.
- [ ] Human approval giữ cho quyết định rủi ro.
- [ ] Automation failure scenarios đã được diễn tập.
- [ ] Closure không chỉ dựa vào alert green.

## Ghi nhớ

**Hãy chuẩn hóa cách tổ chức xử lý và ghi nhận incident trước khi tự động hóa các bước đó.** Thống nhất lifecycle, severity, role/authority, state transitions, timestamps, recovery gates và mẫu hồ sơ; thử bằng pilot có scope rõ; điều chỉnh từ evidence và feedback; sau đó mới mở rộng và tự động hóa từng workflow có rủi ro phù hợp.

Automation readiness đòi hỏi định nghĩa ổn định, dữ liệu có nguồn, owner rõ, audit trail, idempotency, safety guardrails, human override và rollback. Tự động hóa nên bắt đầu từ thu thập metadata, liên kết evidence, nhắc cập nhật và kiểm tra completeness. Các quyết định về severity, mitigation có blast radius, data repair, customer communication và recovery vẫn phải có authority phù hợp. Một quy trình chuẩn chỉ có giá trị khi các đội áp dụng được, dữ liệu phản ánh đúng thực tế và việc cải tiến được kiểm chứng qua incident lẫn diễn tập.
