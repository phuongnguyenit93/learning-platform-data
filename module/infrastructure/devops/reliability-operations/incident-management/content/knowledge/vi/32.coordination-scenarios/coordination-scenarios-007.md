# Sự cố tái diễn ngay sau khi được đóng

Incident vừa được đánh dấu Resolved. Incident Commander thông báo kết thúc bridge, các responder bàn giao lại ca trực và support chuẩn bị gửi thông tin cuối. Chỉ vài phút sau, alert cùng loại lại phát. Checkout success giảm, queue oldest age tăng và khách hàng tiếp tục báo giao dịch pending. Một số người cho rằng đây là incident mới vì ticket cũ đã đóng; người khác muốn mở lại incident cũ để giữ nguyên lịch sử. Service owner nghi ngờ mitigation trước đó chỉ có tác dụng tạm thời. Leadership hỏi vì sao nhóm tuyên bố phục hồi quá sớm.

Đây là một tình huống phối hợp khó vì tổ chức phải xử lý đồng thời hai vấn đề: **khôi phục dịch vụ đang bị ảnh hưởng lần nữa và xác định chính xác mối quan hệ giữa lần tái diễn với incident trước**. Nếu chỉ tranh luận ticket nào cần mở, response sẽ chậm. Nếu gộp mọi sự cố có cùng symptom vào một incident, timeline và ownership sẽ rối. Nếu đóng incident cũ rồi tạo record mới mà không liên kết, tổ chức có thể mất dấu recurrence và lặp lại điều tra.

Không có một quy tắc duy nhất phù hợp mọi hệ thống để quyết định reopen hay tạo incident mới. Quyết định cần dựa trên continuity của impact, failure mechanism, service scope, thời gian phục hồi ổn định, policy incident record và khả năng giữ được audit history. Dù chọn cách nào, **response phải được kích hoạt ngay theo impact hiện tại; phân loại record có thể hoàn thiện sau khi containment đã bắt đầu**.

Bài học thuộc chương **Tình huống phối hợp** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Nhận diện recurrence và kích hoạt response mà không trì hoãn vì tranh luận ticket.
- Phân biệt incident reopened, new incident và linked recurrence.
- Bảo toàn timeline, closure event, impact intervals và metric semantics.
- Tái lập Incident Command, severity và vai trò khi incident tái diễn.
- Phối hợp service, SRE, data, security, support, vendor và leadership.
- Kiểm tra vì sao recovery/closure criteria trước đó chưa đủ.
- Truyền thông minh bạch về recurrence, uncertainty và residual impact.
- Tổ chức tabletop với injects, decision points và debrief.

## 1. Vì sao recurrence ngay sau closure đặc biệt khó?

Khi incident tái diễn, tổ chức thường chịu nhiều áp lực cùng lúc:

- **Operational:** user impact đã quay lại và cần containment.
- **Coordination:** responder cũ có thể đã rời bridge, ca trực đã đổi hoặc owner đang xử lý việc khác.
- **Information:** incident record trước có thể chứa giả thuyết, workaround và residual risk chưa được hiểu đầy đủ.
- **Governance:** status Resolved/Closed đã được thông báo tới leadership hoặc khách hàng.
- **Trust:** người nhận có thể nghi ngờ nhóm đã tuyên bố phục hồi quá sớm.
- **Metrics:** reopen có thể làm thay đổi MTTR, incident count và recurrence rate.

### 1.1. Không để record classification chặn response

Nếu impact hiện tại đạt severity threshold, kích hoạt response theo policy ngay. Trong lúc đó:

1. Gọi on-call/service owner.
2. Xác minh signal và scope hiện tại.
3. Bảo toàn evidence mới.
4. Chỉ định IC hoặc xác nhận IC cũ tiếp tục.
5. Tạm ghi nhận đây là recurrence suspected, chưa cần kết luận record strategy.

### 1.2. Recurrence là tín hiệu về recovery confidence

Một incident quay lại ngay sau closure có thể cho thấy:

- Observation window quá ngắn.
- Recovery criteria không bao phủ cohort bị ảnh hưởng.
- Mitigation chỉ che symptom.
- Backlog/data state chưa phục hồi.
- Dependency chưa ổn định.
- Alert/synthetic coverage thiếu.
- Closure decision không có owner xác nhận.

Đây là các giả thuyết cần kiểm tra, không phải bằng chứng tự động rằng người đóng incident đã sai.

### 1.3. Hai câu hỏi phải được xử lý song song

- **Response question:** Làm gì để bảo vệ users và khôi phục service ngay bây giờ?
- **Record question:** Lần tái diễn này liên tục với incident cũ, hay là một incident mới có quan hệ?

Không để câu hỏi thứ hai trì hoãn câu hỏi thứ nhất.

## 2. Phân biệt reopen, new incident và linked recurrence

Ba cách xử lý thường gặp:

| Cách phân loại | Khi phù hợp | Record/history |
|---|---|---|
| **Reopen existing incident** | Impact thực tế chưa chấm dứt hoặc recovery chỉ là khoảng xanh ngắn/flapping theo policy; cùng incident response còn tiếp diễn. | Giữ một incident canonical, ghi reopened event và các impact intervals. |
| **Create new incident** | Service đã phục hồi ổn định theo criteria; sau đó xuất hiện một event/impact mới cần response độc lập. | Tạo incident ID mới và liên kết với incident trước nếu có quan hệ. |
| **New linked recurrence** | Có incident mới về mặt operational record nhưng cùng failure mechanism, mitigation gap, deployment hoặc dependency. | Hai records riêng, link recurrence/cause/related change. |

### 2.1. Dấu hiệu nghiêng về reopen

- Impact chưa thực sự dừng; metric chỉ tạm về ngưỡng trong một khoảng ngắn.
- Service chưa đạt observation window đã định.
- Cùng symptom và cùng impact interval bị chia cắt do alert flapping.
- Incident response chưa được bàn giao/kết thúc theo policy.
- Closure record được tạo do nhầm trạng thái hoặc thao tác hành chính.

### 2.2. Dấu hiệu nghiêng về new incident

- Service đã đạt recovery criteria và duy trì đủ observation window.
- Một trigger mới xuất hiện sau thời điểm recovery được xác nhận.
- Scope hoặc failure mechanism khác đáng kể.
- Cần Incident Command/response độc lập.
- Incident cũ đã được handoff residual actions theo policy.

### 2.3. Dấu hiệu cần link recurrence

- Cùng code/config change hoặc mitigation.
- Cùng dependency/failure mode.
- Cùng customer journey/cohort.
- Action khắc phục trước đó chưa được verify effectiveness.
- Incident mới làm lộ một systemic condition được phát hiện lần đầu ở incident cũ.

### 2.4. Không dùng khoảng thời gian cố định như luật phổ quát

Một số tổ chức đặt cửa sổ reopen 30 phút, 1 giờ hoặc 24 giờ. Đây là policy lựa chọn, không phải định luật. Window cần phản ánh:

- SLO/recovery observation window.
- Retry/backoff horizon.
- Cache TTL và propagation.
- Queue drain/batch/settlement cycles.
- Traffic seasonality.
- Service-specific failure dynamics.

Nếu recurrence xuất hiện ngoài cửa sổ, vẫn có thể link với incident cũ nếu evidence chỉ ra quan hệ.

## 3. Quyết định classification bằng evidence

Không phân loại chỉ dựa trên ticket đã đóng hay tên alert giống nhau.

### 3.1. Evidence cần so sánh

- Service/user journey và cohort bị ảnh hưởng.
- Impact onset, recovery time và thời gian ổn định.
- SLI/SLI coverage, synthetic và telemetry freshness.
- Error signatures, trace patterns và dependency state.
- Deployment/config/feature flag changes.
- Mitigation đã áp dụng và expiry/rollback state.
- Backlog, pending/unknown operations và data reconciliation.
- Root cause/contributing mechanisms đã xác nhận hoặc còn giả thuyết.

### 3.2. Decision table

| Impact continuity | Mechanism relation | Gợi ý xử lý |
|---|---|---|
| Không có sustained recovery | Cùng/không rõ | Reopen hoặc tiếp tục incident theo policy; response ngay. |
| Sustained recovery chưa được xác minh | Cùng symptom | Tạm coi là recurrence suspected; IC quyết định reopen/linked sau khi kiểm tra. |
| Sustained recovery đạt | Cùng mechanism | New incident linked as recurrence. |
| Sustained recovery đạt | Mechanism độc lập | New incident; chỉ link nếu có quan hệ quản trị cần thiết. |
| Evidence chưa đủ | Chưa rõ | Chọn record tạm thời theo policy, giữ uncertainty và tiếp tục điều tra. |

### 3.3. Classification có thể cập nhật

Initial classification có thể là recurrence suspected. Khi evidence đủ:

- Reopen existing.
- New linked recurrence.
- New unrelated incident.

Ghi ai thay đổi, lúc nào, dựa trên evidence nào. Không sửa âm thầm record.

## 4. Giữ nguyên lịch sử khi reopen hoặc tạo incident mới

Incident record là audit history và nguồn học tập. Không xóa closure event hoặc viết lại timeline để làm số liệu dễ nhìn.

### 4.1. Khi reopen

Giữ:

- Original impact start.
- Original contained/mitigated/restore events.
- Original resolved/closed event.
- Reopened timestamp và reason.
- Impact interval mới.
- Severity history.
- Decision/owner history.

Tùy tooling, có thể biểu diễn incident state quay lại Active nhưng vẫn giữ resolved/closed event cũ như event history.

### 4.2. Khi tạo incident mới

Ghi:

- New incident ID.
- Previous incident ID.
- Relationship type: recurrence, same change, same dependency, suspected common cause.
- Evidence link.
- New impact start/scope.
- Current severity/IC.

### 4.3. Không gộp hai impact intervals thành một khoảng liên tục nếu đã có recovery thật

Nếu service phục hồi 2 giờ rồi lại lỗi, tổng downtime có thể là tổng hai intervals. First impact đến final recovery là elapsed span khác. Cả hai metric có thể hữu ích nhưng không giống nhau.

### 4.4. Giữ record cũ có thể truy xuất

Không xóa incident cũ, duplicate tickets hoặc decision logs. Merge/alias theo canonical ID nếu công cụ hỗ trợ và giữ mapping lịch sử.

## 5. Kích hoạt lại Incident Command

Khi recurrence có user impact đáng kể, response cần command structure rõ ngay cả khi incident trước vừa đóng.

### 5.1. Ai làm IC?

- Nếu IC cũ vẫn trực, có context và workload phù hợp, họ có thể tiếp tục hoặc tái nhận vai trò.
- Nếu ca đã bàn giao, chỉ định IC mới và thực hiện handoff ngắn.
- Nếu IC cũ không sẵn sàng, không chờ họ quay lại mới declare.
- Incident Commander phải được công bố rõ trong incident channel/record.

### 5.2. Tái lập roles

| Vai trò | Nhiệm vụ khi recurrence |
|---|---|
| **IC** | Declare/reassess severity, set priorities, coordinate response, decide record linkage theo policy. |
| **Technical lead** | So sánh evidence hiện tại với incident trước; đề xuất investigation/mitigation. |
| **Scribe** | Ghi recurrence timestamp, decisions, impact intervals và changes từ incident trước. |
| **Communications lead** | Cập nhật recurrence status cho internal/support/leadership audiences. |
| **Service owner** | Xác nhận service recovery criteria, residual risks và rollback/mitigation choices. |
| **Data/security liaison** | Kiểm tra residual data/security exposure nếu liên quan. |
| **Previous incident owner** | Cung cấp context/handoff; không mặc nhiên là IC mới. |

### 5.3. Không giả định mọi responder cũ đều còn available

Gọi đúng người theo on-call schedule hiện tại. Người tham gia incident trước có thể hỗ trợ context async nếu không còn trực. Tránh gọi cả đội cũ một cách không chọn lọc và tạo overload.

## 6. Severity và response priority khi tái diễn

Severity phải dựa trên impact hiện tại và potential impact theo policy, không dựa trên severity cũ một cách máy móc.

### 6.1. Reassess severity

Kiểm tra:

- User/customer count và critical journeys.
- Region/tenant scope.
- Error/latency/availability.
- Data correctness và financial/security impact.
- Duration và tốc độ lan rộng.
- Mitigation effectiveness.

### 6.2. Recurrence có thể nghiêm trọng hơn lần trước

Một mitigation có thể đã hết hạn hoặc tạo failure mode mới. Recurrence có thể:

- Lan sang nhiều regions.
- Tạo backlog tích lũy từ lần trước.
- Làm mất niềm tin vào fallback.
- Tạo duplicate/missing data effects.
- Cho thấy failure mode có thể tái diễn liên tục.

### 6.3. Không giữ severity thấp để bảo vệ closure decision

Severity là quyết định vận hành hiện tại. Nếu impact đạt SEV-1, phải nâng theo policy dù incident trước được đóng ở SEV-2.

## 7. Rebuild situational awareness từ incident trước

Nhóm mới không nên đọc lại toàn bộ hàng trăm tin nhắn trước khi hành động. Cần một concise recurrence brief.

### 7.1. Recurrence brief

Gồm:

- Previous incident ID/state.
- Closure time và recovery criteria đã dùng.
- Last known service state.
- Mitigations/configs còn hiệu lực.
- Open risks/residual work.
- Known root cause/contributing factors.
- Hypotheses chưa xác nhận.
- Current impact/scope.
- New evidence khác lần trước.
- Next decision/owner.

### 7.2. Current state quan trọng hơn lịch sử dài

Bắt đầu bằng current facts và current impact. Sau đó link tới previous timeline, postmortem và action records. Không để responder mất thời gian đọc toàn bộ history trong khi impact đang tăng.

### 7.3. Handoff từ incident cũ

Nếu incident trước có residual action:

- Action đã hoàn thành và evidence.
- Action chưa hoàn thành/blocked.
- Temporary mitigation và expiry.
- Risk được chấp nhận và decision owner.
- Condition để reopen/escalate.

Nếu không có các thông tin này, đó là finding cần ghi nhận sau khi containment.

## 8. Kiểm tra closure criteria của incident trước

Recurrence ngay sau closure là cơ hội kiểm tra xem service đã thực sự đạt recovery criteria chưa.

### 8.1. Đọc lại điều kiện phục hồi đã dùng

- SLI nào được dùng?
- Observation window kéo dài bao lâu?
- Cohort/region/client nào đã được kiểm tra?
- Sample size và telemetry freshness có đạt?
- Queue/backlog đã về ngưỡng chưa?
- Data operations pending/unknown còn không?
- Dependency có ổn định hay chỉ vừa hồi phục?
- Temporary mitigation có expiry không?
- Ai đã xác nhận service restored và incident resolved?

### 8.2. Phân biệt recovery signal và closure signal

Một dashboard xanh có thể là recovery signal. Closure còn cần:

- Scope đã được xác nhận.
- Observation window đã đạt.
- Residual risk được ghi và owner chấp nhận.
- Follow-up có owner/due date.
- Support/customer communications được cập nhật.
- IC/service owner xác nhận theo policy.

### 8.3. Kiểm tra no-data và partial coverage

Nếu telemetry ở region B stale, không thể dùng dashboard region A để kết luận toàn service healthy. Nếu mobile sample không đủ, ghi rõ cohort chưa được xác minh.

### 8.4. Xem xét mitigation có còn hiệu lực

Temporary concurrency cap, feature flag, traffic shift hoặc circuit breaker override có thể:

- Hết hạn tự động.
- Bị rollout khác ghi đè.
- Chỉ áp dụng một cohort.
- Bị rollback sau closure.
- Tạo capacity/data debt.

So sánh expected state với actual runtime state.

### 8.5. Closure review không được biến thành blame review

Hỏi “criteria nào không bao phủ recurrence?” thay vì “ai đóng quá sớm?”. Mục tiêu là cải thiện policy, telemetry, handoff và decision support.

## 9. Phân tích failure mechanism của lần tái diễn

Cùng symptom không chứng minh cùng root cause. Cần so sánh failure mechanism bằng evidence.

### 9.1. So sánh hai lần incident

| Dimension | Incident trước | Recurrence hiện tại |
|---|---|---|
| Trigger | Provider latency? | Có cùng dependency signal? |
| Service/cohort | Region A web | Region A web + mobile? |
| Error signature | Timeout | Cùng error code/trace path? |
| Deployment/config | Version/config trước | Có thay đổi sau closure? |
| Mitigation | Concurrency cap | Cap còn hiệu lực? |
| Backlog/data | Unknown operations | Residual unknown còn từ lần trước? |
| Detection | CPU alert | SLI/synthetic phát hiện? |
| Recovery | Checkout SLI green | Có sustained window? |

### 9.2. Hypotheses thường gặp

- Mitigation chỉ giảm symptom nhưng không loại bỏ trigger.
- Rollback không áp dụng hết region/instance.
- Feature flag hoặc config propagation không đồng nhất.
- Dependency recovery chỉ tạm thời.
- Queue backlog làm hệ thống tái quá tải khi traffic tăng lại.
- Retry/backoff policy tạo oscillation.
- Cache/TTL khiến lỗi quay lại sau một khoảng thời gian.
- Data reconciliation hoặc replay tạo tải phụ.
- Alerting chỉ theo resource metric, bỏ sót user journey.

### 9.3. Dùng hypothesis register

| Hypothesis | Evidence ủng hộ | Evidence phản bác | Next test | Owner |
|---|---|---|---|---|
| Temporary cap đã bị ghi đè | Runtime config khác incident note | Một số pods vẫn giữ cap cũ | Compare config by pod/region | Service owner |
| Provider latency tái tăng | Provider p95 tăng cùng thời điểm | Chưa có status update chính thức | Compare trace and provider telemetry | Dependency owner |
| Backlog cũ tạo retry burst | Oldest age tăng trước error spike | Một số partitions mới không backlog | Segment by partition/time | Queue owner |

### 9.4. Không khóa vào root cause cũ

Root cause trước có thể vẫn đúng nhưng không nhất thiết giải thích toàn bộ recurrence. Giữ hypothesis cũ ở trạng thái đã xác nhận/chưa xác nhận theo evidence mới; không mặc định copy kết luận.

### 9.5. Kiểm tra change history

Xem:

- Deployment/rollback sau closure.
- Config/feature flag changes.
- Autoscaling events.
- Credential/secret rotation.
- Dependency/vendor status.
- Traffic/routing changes.
- Data replay/reconciliation jobs.

Không giả định change gần nhất là nguyên nhân chỉ vì nó gần về thời gian.

## 10. Điều phối response trong 15 phút đầu

Mục tiêu của 15 phút đầu là xác lập command, impact, safety và next actions. Thời gian minh họa; severity/policy có thể yêu cầu nhanh hơn.

### 10.1. 0–3 phút: acknowledge và declare

- On-call acknowledge alert.
- Kiểm tra current impact và scope.
- Declare/reopen theo policy hoặc ghi recurrence suspected.
- Chỉ định IC và scribe.
- Mở incident channel/bridge nếu cần.
- Link incident trước.

### 10.2. 3–7 phút: restore context

- Đọc concise recurrence brief.
- Xác định mitigation còn hiệu lực.
- Kiểm tra closure criteria trước đó.
- Chỉ định technical lead và service owner.
- Ghi current knowns/unknowns.

### 10.3. 7–12 phút: containment decision

- Xác định failure path hiện tại.
- Kiểm tra preconditions và impact bounds.
- Chọn containment ít rủi ro nhất.
- Ghi stop/rollback criteria.
- Xác nhận data/security constraints.

### 10.4. 12–15 phút: communicate and checkpoint

- Cập nhật status/scope.
- Giao action owner và due time.
- Thông báo support/leadership theo audience.
- Hẹn next update.
- Xác định checkpoint để quyết định reopen/new linked record nếu còn pending.

### 10.5. Không dùng mốc 15 phút làm SLA chung

Đây là nhịp điều phối gợi ý cho tabletop. Severity, service criticality, incident policy và tốc độ impact quyết định cadence thực tế.

## 11. Phân công công việc và tránh duplicate investigation

Recurrence thường kéo nhiều người cũ quay lại. Nếu không chia nhiệm vụ rõ, mọi người cùng kiểm tra một dashboard trong khi các rủi ro khác bị bỏ quên.

### 11.1. Workstreams

- **Current impact:** xác định service, region, cohort và user journey.
- **Previous incident context:** tổng hợp timeline, decisions, mitigations và residual risks.
- **Technical investigation:** so sánh traces, config, deployment và dependency.
- **Data/business state:** kiểm tra pending/unknown, duplicate/missing effects.
- **Mitigation:** đề xuất containment và kiểm tra guardrails.
- **Communications:** internal, support và leadership updates.
- **Incident record:** reopen/new/link decision, timestamps và evidence.

### 11.2. Mỗi workstream có một owner

Một owner chịu trách nhiệm cập nhật kết quả, nhưng có thể phân công nhiều người thực hiện. Ghi rõ:

- Owner.
- Task.
- Expected output.
- Due/checkpoint.
- Dependency.
- Escalation condition.

### 11.3. Không để previous incident owner trở thành bottleneck

Người xử lý lần trước có context quý giá, nhưng không phải mọi decision đều phải chờ họ. Chỉ định người hiện tại chịu trách nhiệm và dùng previous owner như advisor nếu cần.

### 11.4. Giữ decision log chung

Ghi decision, authority, timestamp, evidence, options, risk và review condition. Không để quyết định quan trọng chỉ nằm trong DM hoặc cuộc gọi riêng.

## 12. Truyền thông khi incident vừa tái diễn

Thông điệp đầu tiên phải thừa nhận impact hiện tại, nêu quan hệ với incident trước ở mức certainty phù hợp và cho biết response đã được kích hoạt.

### 12.1. Mẫu internal update

~~~text
RECURRENCE UPDATE — [current timestamp UTC]

Current status:
[Investigating / Mitigating / Monitoring]

Previous incident:
[Previous ID and closure time]

Current impact:
[Service, region, cohort, user journey, start estimate]

What is confirmed:
- [Current fact + source]

What is not yet confirmed:
- [Whether this is continuous impact or a new recurrence]
- [Whether the previous failure mechanism is involved]

Response:
- IC: [name/role]
- Technical lead: [name/role]
- Current containment: [action/owner]

Record handling:
[Reopened / new linked incident / recurrence suspected]

Next update:
[Time + timezone]
~~~

### 12.2. Không tuyên bố “lỗi cũ đã quay lại” khi chưa có evidence

Cách diễn đạt phù hợp:

> Một degradation tương tự đã được phát hiện sau khi incident INC-123 được đóng. Nhóm đang xác minh liệu đây là impact liên tục hay recurrence mới và so sánh failure mechanism. Response đã được kích hoạt theo severity hiện tại.

### 12.3. Correction nếu thông tin closure trước đó không còn đúng

Nếu thông báo cũ nói “fully recovered” nhưng cohort chưa được kiểm tra:

- Nêu claim cũ và timestamp.
- Nêu evidence mới.
- Nêu scope hiện tại.
- Giải thích phần chưa được xác minh.
- Nêu action và next update.

Không xóa hoặc âm thầm sửa lịch sử.

## 13. Phối hợp với Support và Customer Success

Support thường là nơi nhận phản hồi đầu tiên khi người dùng thấy impact tái diễn. Họ cần hướng dẫn rõ để tránh đưa ra lời hứa hoặc action không an toàn.

### 13.1. Support cần biết

- Incident mới hay recurrence đang được xác minh.
- User cohorts/regions bị ảnh hưởng.
- Hành vi người dùng nên/không nên thực hiện.
- Payment/order/data states chưa xác định.
- Escalation route.
- Next update time.

### 13.2. Mẫu support update

> Chúng tôi đang điều tra tình trạng checkout degradation được phát hiện lại sau lần phục hồi trước đó. Một số giao dịch có thể đang ở trạng thái xử lý; vui lòng không hướng dẫn khách hàng gửi lại giao dịch đang pending/unknown trước khi kiểm tra trạng thái theo quy trình payment support. Chúng tôi sẽ cập nhật khi phạm vi và trạng thái giao dịch được xác minh.

### 13.3. Không đổ trách nhiệm cho khách hàng

Không nói “khách hàng thao tác sai” nếu hệ thống chưa xác định được transaction state. Dùng stable reference và escalation runbook.

### 13.4. Đồng bộ lời nhắn với facts

Support có thể nhận bản ngắn hơn technical team nhưng scope, uncertainty, recovery status và next update phải nhất quán.

## 14. Phối hợp với Leadership

Leadership cần hiểu mức độ tái diễn, rủi ro còn lại và quyết định cần thiết.

### 14.1. Executive brief

~~~text
Incident:
Previous incident / closure:
Current severity / status:
Current confirmed impact:
What changed since previous closure:
Residual risk from previous incident:
Containment and expected effect:
Decision/resource needed:
Next checkpoint:
~~~

### 14.2. Câu hỏi leadership có thể đặt

- Vì sao incident được đóng?
- Có phải cùng root cause không?
- Có data/customer impact mới không?
- Có cần thông báo khách hàng/regulator?
- Có cần vendor escalation hoặc additional capacity?
- Khi nào có thể tuyên bố restored lần nữa?

### 14.3. Trả lời bằng evidence và uncertainty

Không suy đoán nguyên nhân để làm câu trả lời nghe dứt khoát. Tách:

- Điều đã biết.
- Điều đang kiểm tra.
- Quyết định đã đưa ra.
- Rủi ro còn lại.
- Thời điểm cập nhật tiếp.

### 14.4. Không biến câu hỏi “vì sao đóng?” thành blame

Đánh giá recovery criteria, evidence coverage, decision rights và handoff. Nếu có lỗi quy trình, ghi thành system improvement.

## 15. Data, Security và Privacy khi recurrence

Lần tái diễn có thể làm lộ residual impact từ incident trước mà chưa được phát hiện.

### 15.1. Data liaison kiểm tra

- Pending/unknown operations từ incident trước còn không?
- Có duplicate/missing effects?
- Replay/reconciliation job có chạy lại?
- Stable references và audit records có đầy đủ?
- Data invariants đã được xác nhận?

### 15.2. Security liaison kiểm tra

- Mitigation trước đó có thay đổi access controls?
- Temporary credentials/permissions đã hết hạn?
- Security monitoring có telemetry gap?
- Recurrence có thể liên quan cùng attack path?
- Evidence preservation có bị ảnh hưởng?

### 15.3. Không gộp data/security status vào service health

Checkout SLI xanh không chứng minh ledger đúng hoặc không có security exposure. Báo các workstreams và owners riêng.

### 15.4. Bảo vệ evidence

Giữ incident IDs, audit logs, event timestamps và access-controlled evidence links. Không sao chép secrets/PII vào channel rộng.

## 16. Phối hợp vendor và dependency owners

Nếu incident trước liên quan provider, recurrence cần xác minh dependency state hiện tại và trạng thái action từ lần trước.

### 16.1. Vendor escalation package

- Previous/current incident reference.
- UTC time windows.
- Request/trace correlation IDs đã được phép chia sẻ.
- Error/latency/throttle metrics.
- Expected vs actual behavior.
- Questions cần vendor trả lời.
- Business/customer impact.
- Next checkpoint.

### 16.2. Không đợi vendor mới containment

Trong lúc chờ, kiểm tra safe local controls: concurrency cap, queue admission, fallback hoặc degraded mode theo policy.

### 16.3. Dependency owner

Chỉ định một owner nội bộ theo dõi:

- Vendor response.
- Quota/status.
- Contract/timeout semantics.
- Mitigation recommendation.
- Evidence và decision implications.

## 17. Quyết định mitigation sau recurrence

Không mặc định lặp lại đúng mitigation đã dùng trước. Trước khi áp dụng, kiểm tra vì sao nó không duy trì được hiệu quả.

### 17.1. Questions trước action

- Mitigation cũ còn active không?
- Nó có thực sự giảm propagation?
- Có expiry/automation overwrite?
- Có tạo side effect hoặc capacity debt?
- Trigger lần này có giống lần trước?
- Có data state chưa được reconcile?
- Target/scope/preconditions có đúng?
- Stop/rollback và verification là gì?

### 17.2. Chọn action theo failure mechanism

Ví dụ:

- Nếu temporary cap bị ghi đè: sửa source of truth/config ownership trước khi áp lại.
- Nếu provider throttling: tránh scale concurrency mù.
- Nếu queue backlog cũ: bounded drain/reconciliation theo rate.
- Nếu alert coverage thiếu: thêm synthetic/SLI coverage song song với containment.
- Nếu failover chưa an toàn: giữ state và escalate database owner.

### 17.3. Bắt đầu bằng smallest safe step

Chọn scope nhỏ, đo outcome và chỉ mở rộng sau khi verification đạt. Recurrence không phải lý do bỏ qua preconditions hoặc approval.

### 17.4. Tách containment khỏi permanent fix

Containment bảo vệ người dùng ngay lúc này. Permanent fix có thể cần design change, test và rollout sau incident. Ghi owner và residual risk rõ ràng.

## 18. Handoff giữa hai ca khi incident vừa tái diễn

Recurrence thường xảy ra sau khi người xử lý incident trước đã rời ca. Handoff phải cung cấp current state và context cần thiết mà không buộc người nhận đọc toàn bộ history.

### 18.1. Handoff package

- Current incident ID/state và previous incident link.
- Severity hiện tại và impact scope.
- Current IC, technical lead, scribe và communications owner.
- Recovery criteria lần trước và evidence đã dùng.
- Current knowns/unknowns.
- Mitigation/config còn hiệu lực và expiry.
- Hypotheses đang kiểm tra.
- Data/security residual risks.
- Actions, owners, due times và stop conditions.
- Next update/checkpoint.

### 18.2. Read-back

Người nhận tóm tắt lại:

- Impact hiện tại.
- Vì sao incident được coi là recurrence.
- Điều gì đã được xác nhận và chưa xác nhận.
- Action nào đang chạy.
- Quyết định nào đang chờ.
- Điều kiện escalation/rollback.

### 18.3. Không chuyển giao quyền ngầm

IC cũ phải xác nhận người tiếp nhận role và thời điểm handoff. Không giả định người mới biết mình đã trở thành IC vì được thêm vào channel.

### 18.4. Handoff nếu incident đã resolve nhưng follow-up còn mở

Nếu response được kết thúc và residual actions chuyển sang normal work:

- Tạo owner/ticket rõ.
- Nêu risk nếu action trễ.
- Định nghĩa trigger tái kích hoạt incident.
- Có escalation route.
- Link với incident canonical.

## 19. Timeline case study: recurrence sau closure

### 19.1. Incident lần đầu

Payment provider latency làm checkout degradation tại region A. Nhóm giảm outbound concurrency và rollback một config. Checkout SLI trở lại ngưỡng trong 5 phút; incident được đóng sau 10 phút monitoring. Một số payment operations vẫn pending nhưng được giao cho reconciliation queue.

**Timeline giả định:**

| Thời điểm UTC | Event |
|---|---|
| 09:00 | Impact bắt đầu ở checkout region A. |
| 09:04 | Alert phát. |
| 09:08 | Incident declared SEV-2. |
| 09:20 | Concurrency cap được áp dụng. |
| 09:28 | Checkout SLI trở lại target. |
| 09:38 | Incident được đánh dấu Resolved sau 10 phút monitoring. |
| 09:42 | IC kết thúc bridge; residual reconciliation tiếp tục với owner riêng. |

### 19.2. Recurrence

Lúc 09:47, checkout errors tăng trở lại. Alert cùng dependency phát; queue oldest age tăng. Runtime config cho thấy một autoscaling controller đã ghi đè concurrency cap ở một số worker. Mobile cohort cũng bắt đầu bị ảnh hưởng.

| Thời điểm UTC | Event |
|---|---|
| 09:47 | Alert recurrence phát. |
| 09:49 | On-call acknowledge và xác minh impact. |
| 09:52 | IC được chỉ định; incident trước được link. |
| 09:55 | Current scope xác nhận region A web + mobile. |
| 10:02 | Config drift được phát hiện ở worker subset. |
| 10:08 | Bounded cap được áp dụng sau khi sửa source of truth. |
| 10:18 | Checkout SLI trở lại target; monitoring tiếp tục. |
| 10:45 | Observation window đạt; incident response chuyển sang recovery verification. |
| 11:30 | Reconciliation hoàn tất cho affected cohort. |

### 19.3. Phân loại record

Evidence cho thấy service đã đạt observation window theo policy trong lần đầu? Cần kiểm tra xem 10 phút có đúng policy không. Nếu policy yêu cầu 15 phút, incident trước có thể chưa đạt recovery criteria; reopen có thể phù hợp. Nếu 10 phút đã đạt policy và recurrence bắt đầu sau closure, tạo incident mới linked recurrence có thể phù hợp hơn.

Trong cả hai trường hợp:

- Giữ nguyên original timeline.
- Ghi recurrence timestamp.
- Link previous incident.
- Cập nhật current severity/scope.
- Ghi finding về autoscaling overwrite.

### 19.4. Vì sao không chỉ rollback lần nữa?

Rollback config mà không sửa source of truth có thể chỉ tạo khoảng xanh tạm thời. Cần phối hợp service owner/platform owner để:

- Xác định controller nào ghi đè.
- Chọn authoritative config.
- Ngăn drift trong rollout.
- Kiểm tra tất cả replicas/regions.
- Thêm detection cho config mismatch.
- Exercise recurrence scenario.

## 20. Decision flow cho recurrence classification và response

~~~mermaid
flowchart TD
    A["New alert / user report after closure"] --> B["Validate current impact and scope"]
    B --> C{"Impact meets response threshold?"}
    C -->|Yes| D["Activate IC and current response"]
    C -->|No| E["Monitor / investigate under normal process"]
    D --> F["Link previous incident and build recurrence brief"]
    F --> G{"Was sustained recovery criteria met before? "}
    G -->|No / unknown| H["Reopen or keep same response per policy"]
    G -->|Yes| I{"Same failure mechanism or related change?"}
    I -->|Yes| J["Create new linked recurrence"]
    I -->|No| K["Create new incident; link only if useful"]
    H --> L["Preserve original events and add recurrence interval"]
    J --> M["Preserve both records and relationship"]
    K --> M
    L --> N["Contain, verify recovery, assign residual actions"]
    M --> N
    E --> O["Record evidence and escalation trigger"]
~~~

### 20.1. Decision flow không thay policy

Sơ đồ giúp tổ chức cuộc thảo luận. Incident tooling, severity policy và audit requirements của tổ chức quyết định cách biểu diễn chính thức.

### 20.2. Response có thể tiến hành trước khi classification hoàn tất

Nếu current impact cần containment, thực hiện response trong authority hiện tại. Classification được cập nhật sau khi có evidence về recovery interval và mechanism.

## 21. Tabletop exercise: điều phối recurrence

### 21.1. Mục tiêu

- Kích hoạt response nhanh sau closure.
- Phân biệt reopen/new/linked.
- Khôi phục situational awareness.
- Phân công workstreams.
- Kiểm tra closure criteria.
- Giao tiếp minh bạch.

### 21.2. Thành phần

- Incident Commander.
- On-call responder.
- Service owner.
- Platform/config owner.
- Data liaison.
- Support liaison.
- Scribe.
- Facilitator/controller.

### 21.3. Brief ban đầu

Incident INC-204 vừa được đóng 8 phút trước sau khi checkout SLI ổn định. Một alert cùng loại phát lại. Có 3% checkout attempts lỗi tại region A. Chưa rõ đây là impact liên tục hay event mới.

### 21.4. Inject 1 — IC cũ đã offline

Người điều phối cho biết IC trước đã kết thúc ca và không trả lời ngay.

**Decision:** chỉ định IC hiện tại theo on-call policy; không chờ IC cũ. Giao một người lấy recurrence brief.

### 21.5. Inject 2 — Mitigation bị ghi đè

Runtime config khác với giá trị được ghi trong incident record.

**Decision:** xác định source of truth, owner và phạm vi config drift; không chỉ áp lại config bằng thao tác tạm.

### 21.6. Inject 3 — Scope mở rộng

Mobile cohort và region B có telemetry stale.

**Decision:** cập nhật scope đã xác nhận; coi region B là unknown cho tới khi có evidence; phân công regional owner.

### 21.7. Inject 4 — Payment unknown

Support báo 80 giao dịch pending; một số khách hàng hỏi có nên submit lại.

**Decision:** không hướng dẫn retry mù; giao payment/data owner reconciliation và phát approved support wording.

### 21.8. Inject 5 — Leadership hỏi vì sao incident đã đóng

**Decision:** cung cấp closure criteria/evidence trước đó, nói rõ điều đang xác minh và action hiện tại; không đổ lỗi hoặc sửa lịch sử.

### 21.9. Inject 6 — Recurrence được containment

Checkout SLI cải thiện sau khi config source of truth được sửa, nhưng queue/data recovery còn pending.

**Decision:** tách service restore khỏi data recovery; giữ monitoring/reconciliation owner và closure criteria rõ.

## 22. Điều phối tabletop: observer checklist

Facilitator quan sát:

- Response có bị trì hoãn vì tranh luận reopen/new không?
- IC hiện tại có được chỉ định rõ?
- Severity được reassess theo impact hiện tại?
- Previous incident context có được tóm tắt ngắn?
- Current facts tách khỏi hypotheses?
- Mitigation cũ và expiry có được kiểm tra?
- Workstreams có owner riêng?
- Data/support/security có được gọi đúng lúc?
- Scope unknown/no-data có được nêu?
- Closure criteria trước đó có được review?
- Decision log có authority/rationale?
- Next update/checkpoint có rõ?

### 22.1. Failure signals trong exercise

- Chờ IC cũ online mới hành động.
- Đóng/mở ticket trước khi containment.
- Giả định cùng alert nghĩa là cùng root cause.
- Reuse mitigation không kiểm tra preconditions.
- Không link previous incident.
- Không bảo toàn original closure timestamp.
- Tuyên bố full recovery khi một cohort chưa có telemetry.
- Hướng dẫn khách hàng retry payment unknown.

### 22.2. Scoring không chỉ dựa vào tốc độ

Đánh giá response quality, safety, role clarity, evidence, communication và audit. Một nhóm dừng đúng lúc vì thiếu precondition có thể làm tốt hơn nhóm hành động nhanh nhưng mở rộng blast radius.

## 23. Recurrence metrics và cách đọc

Recurrence cần được đo để phát hiện systemic weaknesses, nhưng metric phải có definition rõ.

### 23.1. Reopen rate

Tỷ lệ incident đã resolved rồi được reopen theo policy trong một reporting cohort:

\[
\text{Reopen rate} =
\frac{\text{Resolved incidents reopened}}
{\text{Resolved incidents eligible for observation}}
\]

Denominator cần đủ observation window. Incident vừa đóng chưa có đủ thời gian theo dõi không nên tự động được coi là non-reopened.

### 23.2. Recurrence rate

Tỷ lệ incident mới có link recurrence với một incident trước trong một window được định nghĩa. Đây là metric khác reopen rate.

### 23.3. Time to recurrence

Thời gian từ service restore/incident resolution tới recurrence đầu tiên. Ghi rõ start event và recurrence definition.

### 23.4. Repeat failure mechanism

Đếm recurrence theo failure category, service, dependency, mitigation hoặc action type. Tránh chỉ nhóm theo alert title vì một alert có thể phản ánh nhiều mechanisms.

### 23.5. Closure quality signals

- Recovery criteria completeness.
- Observation window adherence.
- Residual risk ownership.
- Reopen/recurrence within defined window.
- Data recovery completion.
- Temporary mitigation expiry compliance.

### 23.6. Không dùng reopen rate như KPI cá nhân

Reopen có thể phản ánh service phức tạp, failure khó phát hiện hoặc policy conservative. Dùng để tìm gap hệ thống, không quy trách nhiệm người đóng incident.

## 24. Metric semantics khi incident reopen

Reopen có thể làm MTTR và incident counts sai nếu tooling ghi đè timestamp.

### 24.1. Giữ nhiều intervals

Ví dụ:

- Impact interval 1: 09:00–09:28.
- Recovery gap: 09:28–09:47.
- Impact interval 2: 09:47–10:18.

Các metric khác nhau:

- Total impacted time: 28 + 31 = 59 phút.
- First impact to final recovery elapsed: 78 phút.
- Time to first restore: 28 phút.
- Time to final sustained restore: 78 phút từ initial impact.

Ghi rõ metric nào đang được báo.

### 24.2. Reopen event

Không xóa resolved_at cũ. Thêm reopened_at và recurrence interval; service_restored_at có thể có nhiều events hoặc versioned restore events.

### 24.3. Incident count

Nếu reopen cùng record, incident count không tăng nhưng reopen count tăng. Nếu tạo new linked incident, incident count tăng và recurrence relationship được ghi. Dashboard nên hiển thị cả hai.

### 24.4. Không so sánh MTTR nếu semantics thay đổi

Trước/sau khi đổi policy reopen, báo cáo cần annotate definition change và nếu có thể tính lại lịch sử.

## 25. Ngăn recurrence: closure gate và monitoring handoff

Không thể bảo đảm incident sẽ không tái diễn. Có thể giảm xác suất bằng closure gate có evidence và owner.

### 25.1. Closure gate

Trước khi chuyển sang Resolved:

- Service recovery criteria đạt.
- Observation window phù hợp.
- Cohort/region scope được kiểm tra.
- Telemetry freshness/coverage đạt.
- Mitigation/config state được ghi.
- Backlog/data unknown có owner và status.
- Residual risks được chấp nhận bởi authority phù hợp.
- Monitoring owner và escalation trigger rõ.
- Support/leadership update đã đồng bộ.

### 25.2. Monitoring owner sau closure

Chỉ định:

- Ai theo dõi metric nào?
- Trong bao lâu?
- Threshold nào kích hoạt reopen/escalation?
- Ai nhận page?
- Ai chịu trách nhiệm temporary mitigation expiry?

### 25.3. Monitoring không phải việc không người sở hữu

Không ghi “the team will monitor”. Ghi owner/role, signal, time window và action nếu threshold bị vượt.

### 25.4. Residual action không chặn closure nếu đã handoff đúng

Không phải mọi postmortem action phải hoàn tất trước khi đóng incident. Nhưng residual risk phải được ghi, có owner, due date, priority và escalation trigger.

## 26. Runbook nhanh khi incident tái diễn sau closure

~~~text
1. RESPOND TO CURRENT IMPACT
   Acknowledge, validate scope, reassess severity and appoint current IC.

2. LINK PREVIOUS CONTEXT
   Capture previous ID, closure time, recovery criteria and mitigations.

3. PRESERVE HISTORY
   Do not erase resolved/closed events or original impact timestamps.

4. CLASSIFY PROVISIONALLY
   Reopen, new linked recurrence or suspected recurrence per policy.

5. CHECK CURRENT STATE
   Verify SLI, cohorts, telemetry freshness, queue and data outcomes.

6. REVIEW PREVIOUS CLOSURE
   Observation window, residual risk, temporary changes and owners.

7. COMPARE FAILURE MECHANISM
   Trigger, traces, config, deployment, dependency and mitigation behavior.

8. ASSIGN WORKSTREAMS
   Impact, technical investigation, data/security, mitigation, communications.

9. CONTAIN SAFELY
   Verify preconditions, authority, blast radius, stop and rollback.

10. COMMUNICATE
    State recurrence status, facts, unknowns, actions and next update.

11. VERIFY RECOVERY
    Service, backlog, data/business state and sustained observation.

12. CLOSE OR HAND OFF
    Preserve links, recurrence metrics, residual owners and monitoring triggers.
~~~

### 26.1. Mẫu decision record

~~~text
Previous incident:
Current incident:
Classification:
Decision owner:
Decision timestamp:
Impact continuity evidence:
Recovery criteria previously met?:
Failure mechanism relationship:
Record linkage:
Current response owner:
Next review checkpoint:
~~~

### 26.2. Mẫu closure/monitoring handoff

~~~text
Service recovery evidence:
Observation window:
Scope/cohorts verified:
Data/business recovery:
Residual risks:
Temporary mitigations and expiry:
Monitoring owner:
Signals and thresholds:
Escalation/reopen trigger:
Next review:
~~~

## 27. Những anti-pattern khi incident tái diễn

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Tranh luận reopen/new trước khi respond | Impact tiếp tục tăng. | Kích hoạt response trước, phân loại song song. |
| Xóa closure history | Mất audit và metric integrity. | Append reopened/recurrence events. |
| Cùng alert = cùng root cause | Điều tra bị khóa sai hướng. | So sánh evidence và change history. |
| Chờ IC cũ | Response delay. | Chỉ định IC hiện tại theo policy. |
| Gọi toàn bộ responders cũ | Tạo noise/overload. | Gọi đúng owners theo current on-call. |
| Lặp lại mitigation cũ | Có thể bị overwrite hoặc gây side effect. | Xác minh source of truth và preconditions. |
| Không kiểm tra data backlog | User service xanh nhưng business state sai. | Data recovery workstream riêng. |
| Đổ lỗi người đóng incident | Giảm psychological safety. | Review criteria, evidence và process. |
| Reopen rate làm KPI cá nhân | Khuyến khích né reopen. | Dùng metric để cải thiện hệ thống. |
| Đóng lần hai ngay khi metric xanh | Recurrence lặp lại. | Sustained window và closure gate. |
| Không link incidents | Mất recurrence pattern. | Canonical IDs và relationship type. |
| Không có monitoring owner | Temporary state drift, alert không ai nhận. | Named owner, thresholds và expiry. |

## 28. Checklist cho Incident Commander

### Kích hoạt

- [ ] Current impact được xác minh?
- [ ] Severity được reassess theo policy?
- [ ] IC/current response roles được công bố?
- [ ] Previous incident được link?
- [ ] Record classification không làm chậm containment?

### Context và investigation

- [ ] Recurrence brief có current facts/unknowns?
- [ ] Closure criteria lần trước được kiểm tra?
- [ ] Mitigations/config/expiry được xác minh?
- [ ] Failure mechanism được kiểm tra bằng evidence mới?
- [ ] Workstreams có owner và checkpoint?

### Coordination và communication

- [ ] Service/data/security/support owners được gọi đúng lúc?
- [ ] Decision log có authority/rationale?
- [ ] Support/leadership nhận cùng facts và uncertainty?
- [ ] Next update time rõ?
- [ ] Handoff/read-back hoàn tất khi đổi ca?

### Recovery và closure

- [ ] Service recovery criteria đạt trong observation window?
- [ ] Cohorts/regions và telemetry coverage được xác minh?
- [ ] Data/business recovery được kiểm tra riêng?
- [ ] Residual risk có owner/expiry/escalation?
- [ ] Recurrence relationship và impact intervals được ghi?
- [ ] Monitoring owner nhận bàn giao?

## 29. Bài tập tự kiểm tra và đáp án

### Bài 1 — Reopen hay new?

Incident được đóng nhưng SLI chỉ xanh 2 phút, sau đó lỗi quay lại. Policy yêu cầu 15 phút sustained recovery. Nên làm gì?

**Đáp án:** Kích hoạt response và xử lý như impact chưa đạt recovery criteria; reopen/continue incident theo policy, giữ nguyên closure event và ghi recurrence interval.

### Bài 2 — New linked recurrence

Service đạt recovery criteria 2 giờ trước. Cùng dependency và failure mechanism gây impact lần nữa. Record phù hợp?

**Đáp án:** Thường tạo incident mới linked recurrence, nếu policy phân biệt event mới sau sustained recovery.

### Bài 3 — Cùng alert, khác nguyên nhân

Alert checkout latency giống lần trước nhưng trace cho thấy database lock thay vì provider timeout. Có nên gộp root cause?

**Đáp án:** Không. Dùng evidence hiện tại; có thể là incident mới hoặc linked theo service/impact nhưng mechanism khác.

### Bài 4 — IC cũ offline

IC lần trước không trả lời. Có nên chờ?

**Đáp án:** Không. Chỉ định IC hiện tại theo on-call policy và lấy context từ incident record/previous owner async.

### Bài 5 — Severity

Incident trước SEV-2, recurrence ảnh hưởng thêm region và payment state unknown. Giữ SEV-2?

**Đáp án:** Reassess theo current impact và severity policy; nâng severity nếu criteria đạt.

### Bài 6 — Closure criteria

Checkout SLI xanh nhưng mobile cohort không có sample. Có thể tuyên bố full service restored?

**Đáp án:** Không. Nêu coverage gap, xác minh mobile cohort hoặc giới hạn claim vào scope đã kiểm tra.

### Bài 7 — Mitigation bị ghi đè

Concurrency cap đã áp dụng nhưng autoscaling controller ghi đè sau closure. Action nào cần thiết?

**Đáp án:** Xác định source of truth/controller, sửa ownership/config policy, kiểm tra rollout scope và thêm drift detection; không chỉ áp lại cap thủ công.

### Bài 8 — Data backlog

Service restored nhưng payment unknown còn 80 operations. Ai cần tham gia?

**Đáp án:** Payment/data owner cùng support liaison; giữ data recovery riêng và không hướng dẫn retry mù.

### Bài 9 — Handoff

Ca mới chỉ nhận ticket ID và status “reopened”. Thông tin nào còn thiếu?

**Đáp án:** Current impact, previous closure/recovery criteria, mitigations, unknowns, owners, actions, data/security risks và next checkpoint.

### Bài 10 — Metrics

Reopen cùng incident record làm incident count không tăng. Metric nào bổ sung?

**Đáp án:** Reopen rate/count, recurrence intervals và time-to-recurrence; giữ incident count theo canonical record semantics.

### Bài 11 — Không có evidence

Nhóm chưa biết recurrence có cùng root cause. Cách truyền thông?

**Đáp án:** Gọi là recurrence suspected/similar degradation; nói rõ đang so sánh mechanisms, không kết luận nguyên nhân.

### Bài 12 — Support instruction

Khách hàng hỏi có nên submit lại payment đang pending. Nên hướng dẫn thế nào?

**Đáp án:** Không retry mù; kiểm tra stable reference/provider status theo payment support runbook.

### Bài 13 — Leadership

Leadership hỏi “Ai đã đóng incident quá sớm?”. IC nên trả lời gì?

**Đáp án:** Trình bày recovery criteria/evidence đã dùng, evidence mới, gap đang điều tra và action hiện tại; tránh kết luận blame khi chưa phân tích.

### Bài 14 — Incident relationship

Recurrence xuất hiện sau 24 giờ, cùng config change nhưng policy reopen window là 1 giờ. Có link không?

**Đáp án:** Có thể tạo incident mới linked recurrence. Reopen window không cấm liên kết systemic mechanism ngoài window.

### Bài 15 — Record history

Có nên thay resolved_at cũ bằng timestamp lần phục hồi thứ hai?

**Đáp án:** Không. Giữ event cũ, thêm reopened/recurrence và restore events mới.

### Bài 16 — Temporary mitigation

Traffic shift còn hiệu lực nhưng không có expiry/owner. Điều phối cần làm gì?

**Đáp án:** Xác định actual state, gán owner, expiry/review và rollback/exit criteria; đánh giá risk nếu giữ.

### Bài 17 — Hết observation window?

Service đạt SLI trong 15 phút nhưng queue drain cần 45 phút. Có thể đóng?

**Đáp án:** Có thể service restore nếu criteria tách biệt và backlog không còn gây user impact; data/queue recovery phải có owner và trạng thái riêng. Closure policy quyết định incident response có thể kết thúc hay tiếp tục monitoring.

### Bài 18 — Tabletop stop

Trong exercise, nhóm tranh luận record classification 10 phút trong khi inject cho biết impact đang lan rộng. Facilitator nên đánh giá gì?

**Đáp án:** Response bị trì hoãn bởi thủ tục. Dạy nhóm activate IC/containment trước, classification song song.

### Bài 19 — Reopen rate

Team A có reopen rate cao hơn team B. Có thể kết luận team A vận hành kém?

**Đáp án:** Không. Xem severity/service complexity, policy, observation window, reporting population và willingness to reopen safely.

### Bài 20 — Decision tổng hợp

Incident cũ đóng 5 phút trước; SLI chỉ xanh 3 phút; config cap bị autoscaling ghi đè; mobile cohort bắt đầu lỗi. Bước phối hợp đầu tiên?

**Đáp án:** Kích hoạt response theo impact, chỉ định IC hiện tại, xác minh scope/severity, link incident trước và giao owner kiểm tra config drift. Theo policy nhiều khả năng cần reopen/continue vì sustained recovery chưa đạt; không chờ tranh luận ticket mới containment.

## 30. Kết luận

Khi incident tái diễn ngay sau closure, tổ chức phải ưu tiên response theo impact hiện tại, đồng thời giữ được mối liên hệ và lịch sử của incident trước. Reopen, new incident và linked recurrence là các lựa chọn quản lý record dựa trên continuity của impact, sustained recovery, failure mechanism và policy; chúng không được trở thành lý do trì hoãn containment.

Incident Commander cần tái lập vai trò, severity, workstreams và situational awareness nhanh. Service, platform, data, security, support, vendor và leadership phải nhận thông tin nhất quán về facts, unknowns, owners và next checkpoint. Mitigation cũ cần được kiểm tra về runtime state, expiry, source of truth và side effects trước khi áp dụng lại.

Giữ nguyên closure events, thêm recurrence/reopen events và các impact intervals; đo reopen rate, recurrence rate và time-to-recurrence với denominator rõ. Trước lần closure tiếp theo, xác minh sustained recovery, cohort coverage, data/business state, residual risk và monitoring ownership. Mục tiêu không phải tránh việc phải reopen incident; mục tiêu là **phản ứng đúng lúc, phân loại trung thực, giữ lịch sử đáng tin cậy và ngăn failure mechanism tiếp tục lặp lại**.
