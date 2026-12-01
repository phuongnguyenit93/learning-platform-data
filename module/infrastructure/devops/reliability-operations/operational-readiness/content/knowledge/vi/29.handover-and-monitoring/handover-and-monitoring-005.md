# Lập giai đoạn hỗ trợ tăng cường sau phát hành (hypercare)

Một bản phát hành có thể hoàn tất về mặt kỹ thuật nhưng dịch vụ vẫn chưa ổn định trong môi trường production. Người dùng bắt đầu tạo ra workload thực, dữ liệu và traffic thay đổi theo giờ cao điểm, các dependency bên ngoài phản hồi khác staging, còn những vấn đề ít xuất hiện trong kiểm thử có thể lộ ra sau vài chu kỳ nghiệp vụ. Nếu đội dự án rời đi ngay khi deployment thành công, đội vận hành thường phải tiếp nhận sự cố khi chưa có đủ ngữ cảnh, người xử lý hoặc quyền truy cập.

**Hypercare** là giai đoạn hỗ trợ tăng cường có thời hạn sau khi phát hành hoặc chuyển đổi lớn. Trong giai đoạn này, nhóm triển khai và nhóm vận hành phối hợp theo một mô hình hỗ trợ đã định trước, theo dõi dịch vụ sát hơn, xử lý nhanh các vấn đề phát sinh, xác nhận dữ liệu và workflow, cập nhật runbook rồi chuyển dần trách nhiệm sang vận hành thường nhật. Hypercare cần có phạm vi, thời điểm bắt đầu/kết thúc, người trực, kênh escalation, chỉ số theo dõi và tiêu chí thoát rõ ràng.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hypercare nối kế hoạch go-live với bàn giao production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy giai đoạn này phải kiểm tra khả năng vận hành dưới tải thật, chất lượng alert/on-call, mức ổn định của dependency, backlog, data correctness và khả năng đội vận hành tự xử lý. Hypercare hoàn tất khi dịch vụ đáp ứng tiêu chí ổn định và đội nhận bàn giao chứng minh có thể chịu trách nhiệm theo mô hình hỗ trợ bình thường.

## 1. Mục tiêu và phạm vi hypercare

Hypercare giảm rủi ro trong khoảng chuyển tiếp từ triển khai sang vận hành. Mục tiêu không phải là duy trì một trạng thái “đặc biệt” vô thời hạn, mà là dùng thời gian có kiểm soát để phát hiện vấn đề sớm, khắc phục gap và xác nhận ownership.

Các mục tiêu chính:

- Phát hiện regression về availability, latency, error rate, completion và data correctness.
- Theo dõi capacity, saturation, queue/backlog và dependency trong workload production.
- Rút ngắn thời gian triage nhờ sự hiện diện của nhóm triển khai và domain specialist.
- Xử lý incident, defect và support ticket theo severity/escalation đã thống nhất.
- Xác nhận runbook, alert routing, dashboard và quyền truy cập có thể dùng thực tế.
- Đối soát dữ liệu, transaction và workflow sau migration/cutover.
- Cập nhật tài liệu từ những gì quan sát được trong production.
- Chuyển tri thức, quyền sở hữu và trách nhiệm sang đội vận hành thường nhật.
- Kết thúc hypercare dựa trên evidence, không chỉ dựa vào ngày dự kiến.

### 1.1. Hypercare khác gì với các hoạt động liên quan?

| Hoạt động | Trọng tâm | Mối liên hệ với hypercare |
|---|---|---|
| Go-live/change window | Thực hiện triển khai và cutover theo kế hoạch | Hypercare bắt đầu sau hoặc ngay khi go-live được tuyên bố |
| Hypercare | Hỗ trợ tăng cường và xác nhận ổn định sau phát hành | Có thời hạn, staffing và exit criteria riêng |
| Incident management | Điều phối và khôi phục khi có sự cố | Áp dụng trong hypercare như mô hình incident bình thường, có thêm chuyên gia hỗ trợ |
| Warranty/defect period | Trách nhiệm sửa lỗi theo hợp đồng hoặc cam kết dự án | Có thể dài hơn hypercare và không tự động đồng nghĩa với trực vận hành tăng cường |
| Operations as usual | Vận hành theo lịch trực, SLA/SLO và quy trình chuẩn | Là trạng thái tiếp nhận sau khi hypercare đạt exit criteria |
| Post-implementation review | Đánh giá kết quả, bài học và thay đổi sau triển khai | Có thể diễn ra trong hoặc sau hypercare |

Hypercare không thay thế incident process, security process hay nghĩa vụ support của vendor. Mọi incident trong giai đoạn này vẫn cần severity, incident commander, timeline, communications và post-incident follow-up theo policy.

### 1.2. Xác định scope

Ghi rõ:

- Service, release/version và capability vừa phát hành.
- Environment, region, tenant hoặc cohort được hỗ trợ.
- API, workflow, batch job, queue và data pipeline liên quan.
- Dependency nội bộ, cloud platform và vendor cần phối hợp.
- Nhóm người dùng/khách hàng bị ảnh hưởng.
- Những thành phần chưa được chuyển giao hoặc còn do project team giữ.
- Các rủi ro/exception đang mở tại thời điểm bắt đầu.

Không dùng một tuyên bố chung “hypercare cho toàn hệ thống” nếu chỉ một phần service hoặc một cohort vừa được đưa vào production.

## 2. Xác định thời lượng và mức hỗ trợ theo rủi ro

Không có một thời lượng hypercare phù hợp cho mọi dịch vụ. Thời gian cần dựa trên criticality, workload cycle, data migration, mức thay đổi, dependency và bằng chứng ổn định.

### 2.1. Yếu tố quyết định thời lượng

- Service tier và business impact nếu gián đoạn.
- Mức độ mới của kiến trúc, platform hoặc vendor integration.
- Phạm vi traffic/cohort/region đã chuyển.
- RTO/RPO và khả năng phục hồi dữ liệu.
- Số lượng transaction cần đối soát.
- Chu kỳ tải: peak hour, end-of-day, weekly batch, payroll hoặc billing cycle.
- Mức độ phức tạp của dependency và external provider.
- Số lượng incident/defect và xu hướng của chúng.
- Khả năng đội nhận bàn giao tự xử lý mà không cần project team.

Một dịch vụ có workload theo tháng có thể cần quan sát qua một chu kỳ nghiệp vụ quan trọng; một API stateless có traffic đều và migration nhỏ có thể đạt tiêu chí sớm hơn. Không kết thúc chỉ vì đã hết số ngày kế hoạch nếu chưa quan sát được workload đại diện.

### 2.2. Mức hỗ trợ tham khảo

| Mức | Mô hình hỗ trợ | Ví dụ áp dụng |
|---|---|---|
| Tăng cường cao | Coverage theo ca hoặc 24/7 trong cửa sổ đã phê duyệt; project/domain experts sẵn sàng tham gia; review nhiều lần mỗi ngày | Service critical, migration dữ liệu lớn, cutover phức tạp |
| Tăng cường tiêu chuẩn | On-call hiện hữu cộng với specialist escalation; daily review và theo dõi sát SLI | Service production có thay đổi đáng kể nhưng rollback/recovery đã được chứng minh |
| Tăng cường giới hạn | Giờ hỗ trợ mở rộng hoặc office hours; alert/on-call bình thường vẫn hoạt động | Release nhỏ, blast radius hẹp, ít dependency mới |

Các mức trên là mô hình lập kế hoạch. Lịch trực, response target và thời gian hỗ trợ phải theo service tier, hợp đồng và chính sách nội bộ.

### 2.3. Thời gian tối thiểu và điều kiện kéo dài

Kế hoạch nên có ngày bắt đầu, ngày review dự kiến và ngày kết thúc mục tiêu. Đồng thời ghi điều kiện kéo dài, ví dụ:

- SLI chưa ổn định hoặc error budget burn bất thường.
- Incident severity cao còn mở hoặc có tái diễn.
- Data reconciliation chưa đạt hoặc còn transaction unknown.
- Backlog chưa drain hoặc scheduled workload chưa chạy qua chu kỳ.
- Alert/on-call/runbook chưa được đội nhận bàn giao thực hiện độc lập.
- Capacity headroom hoặc vendor quota chưa được xác nhận.
- Action item critical chưa hoàn tất.

Kéo dài hypercare cần có owner, lý do, phạm vi hỗ trợ, chi phí/nguồn lực và ngày review mới. Không tự động gia hạn mà không đánh giá trạng thái rủi ro.

## 3. Điều kiện bắt đầu hypercare

Hypercare cần một handoff point rõ ràng. Trước khi bắt đầu, xác nhận các điều kiện sau hoặc ghi exception theo thẩm quyền.

### 3.1. Go-live và change status

- Change/deployment có record và approval phù hợp.
- Release/version/config được ghi lại.
- Traffic/cutover scope thực tế khớp kế hoạch hoặc có deviation được ghi.
- Không còn thao tác triển khai chưa rõ owner.
- Rollback/roll-forward decision và point of no return đã được ghi.
- Launch lead xác nhận giai đoạn deployment kết thúc và hypercare bắt đầu.

### 3.2. Ownership và staffing

- Service Owner và Operations Owner được chỉ định.
- Primary/secondary on-call có lịch và contact hoạt động.
- Project/engineering specialist có escalation commitment trong hypercare.
- Incident Commander và người có quyền quyết định được xác định.
- Data Owner/DBA, platform, security và vendor contact sẵn sàng khi cần.
- Có backup nếu người chủ chốt vắng mặt hoặc chuyển ca.

### 3.3. Monitoring và operational tooling

- Dashboard hiển thị SLI/SLO, capacity, dependency và cohort/version.
- Alert route đúng team và đã kiểm tra notification.
- Synthetic checks và telemetry pipeline hoạt động.
- Incident bridge, ticketing và change tooling truy cập được.
- Runbook, service map và dependency inventory có link đúng.
- Người trực có quyền đọc/ghi cần thiết và break-glass theo policy.

### 3.4. Data và business validation

- Baseline, migration watermark và reconciliation result được lưu.
- Critical workflow được smoke/business test.
- Queue/backlog/DLQ và scheduled jobs có trạng thái rõ.
- Transaction unknown hoặc mismatch có owner và kế hoạch xử lý.
- Customer/support team biết cách ghi nhận vấn đề phát sinh.

### 3.5. Điều kiện chưa đạt

Nếu một điều kiện critical chưa đạt, cần quyết định rõ: không bắt đầu hypercare vì go-live chưa được tuyên bố; bắt đầu có điều kiện theo risk acceptance; hoặc giới hạn scope/traffic. Không dùng hypercare như cách thay thế approval hoặc bỏ qua một control bắt buộc.

## 4. Tổ chức đội hypercare

Hypercare cần một cấu trúc phối hợp đơn giản để mọi người biết ai xử lý, ai quyết định và ai được thông tin.

### 4.1. Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Hypercare Lead | Điều phối lịch hỗ trợ, review, action và handoff |
| Service Owner | Chịu trách nhiệm tổng thể về service, SLI/SLO và readiness |
| Operations Owner | Tiếp nhận vận hành thường nhật và xác nhận khả năng tự xử lý |
| Incident Commander | Điều phối incident, severity, workstream và communication |
| Engineering/Project Lead | Cung cấp ngữ cảnh release, sửa defect và hỗ trợ rollback/roll-forward |
| SRE/Platform Lead | Theo dõi reliability, capacity, alerting và platform dependency |
| Data Owner/DBA | Đối soát dữ liệu, transaction, replication và recovery |
| Customer/Service Desk Lead | Phân loại phản hồi, ticket và thông tin khách hàng |
| Security/Privacy contact | Tham gia khi có access, security hoặc data incident |
| Vendor Coordinator | Mở/escalate case và theo dõi cam kết support của vendor |
| Scribe/Coordinator | Ghi timeline, decision, action owner và status |

Một người có thể giữ nhiều vai trò ở service nhỏ, nhưng incident commander và người thực hiện hành động high-impact cần tuân thủ separation of duties theo policy.

### 4.2. RACI tham khảo

| Hoạt động | Hypercare Lead | Service Owner | Operations | Engineering | Business/Data Owner |
|---|---|---|---|---|---|
| Lập lịch và điều phối hypercare | A/R | C | C | C | I |
| Theo dõi SLI và alert | C | A | R | C | I |
| Triage incident | C | C | R | R | C |
| Quyết định thay đổi/rollback | C | A theo authority | R/C | R/C | C hoặc A theo policy |
| Data reconciliation | I | C | C | R | A/R theo data domain |
| Xác nhận workflow nghiệp vụ | I | C | C | C | A/R |
| Cập nhật runbook | C | A | R | R | C |
| Chấp nhận bàn giao | C | A | R | C | C |
| Đóng hypercare | R | A | C | C | C |

`A` là người chịu trách nhiệm cuối cùng, `R` là người thực hiện, `C` là người được tham vấn và `I` là người được thông tin. Thay vai trò theo authority matrix của tổ chức.

### 4.3. Lịch trực và coverage

Kế hoạch coverage cần ghi:

- Ngày/giờ và timezone của từng ca.
- Primary/secondary responder.
- Specialist escalation theo domain.
- Response/acknowledgement target theo severity.
- Handoff giữa ca và cách ghi trạng thái.
- Kênh dự phòng khi paging/chat/identity platform lỗi.
- Khoảng thời gian vendor support có thể phản hồi.

Không dựa vào việc một kỹ sư “sẽ để ý chat” để thay cho lịch trực và paging chính thức.

## 5. Thiết kế mô hình hỗ trợ và escalation

Hypercare không nên tạo một quy trình incident song song. Dùng incident process chuẩn và bổ sung cách gọi project/domain specialist.

### 5.1. Các tầng hỗ trợ

- **L1/Service Desk:** tiếp nhận ticket, xác minh thông tin và phân loại theo symptom.
- **L2/Operations:** kiểm tra dashboard/log, chạy runbook đã được phê duyệt và điều phối on-call.
- **L3/Engineering/Platform/Data:** xử lý lỗi code, kiến trúc, migration hoặc dependency chuyên sâu.
- **Vendor support:** xử lý phần thuộc trách nhiệm nhà cung cấp theo support contract.
- **Incident leadership:** quyết định severity, ưu tiên, communication và điều phối nhiều nhóm.

Tầng hỗ trợ là mô hình tham khảo; với team nhỏ có thể gộp L1/L2 nhưng vẫn phải rõ người nhận trách nhiệm và thời điểm escalation.

### 5.2. Severity và response target

Severity nên dựa trên impact, số người dùng, critical workflow, data/security consequence và mức suy giảm SLO. Ghi response target theo policy hiện hành.

| Mức minh họa | Tác động | Phản ứng hypercare |
|---|---|---|
| SEV-1 | Mất dịch vụ critical, data integrity/security nghiêm trọng hoặc ảnh hưởng rộng | Kích hoạt incident command, paging ngay, specialist và business escalation |
| SEV-2 | Suy giảm lớn, nhiều người dùng/workflow bị ảnh hưởng | On-call điều tra ưu tiên cao, cập nhật stakeholder theo cadence |
| SEV-3 | Tác động giới hạn, có workaround | Ghi ticket, xử lý theo priority và theo dõi tái diễn |
| SEV-4 | Vấn đề nhỏ hoặc câu hỏi vận hành | Ghi backlog/support ticket và xử lý theo lịch |

Không dùng bảng này thay cho severity policy. Security/privacy incident có thể cần phân loại riêng ngay cả khi availability vẫn bình thường.

### 5.3. Escalation trigger

Escalate khi:

- SLI vượt ngưỡng hoặc error budget burn tăng nhanh.
- Incident không được acknowledge trong response target.
- Runbook không giải quyết được hoặc thao tác vượt quyền.
- Có data mismatch, duplicate hoặc transaction unknown.
- Dependency/vendor lỗi hoặc support entitlement không đáp ứng.
- Capacity/queue/backlog vượt guardrail.
- Sự cố tái diễn sau mitigation.
- Cần quyết định rollback, failover, disable feature hoặc chấp nhận risk.

### 5.4. Incident bridge và decision log

Với incident đáng kể, ghi:

- Incident ID, severity và thời điểm phát hiện.
- Incident Commander và các workstream owner.
- Scope/impact và SLI hiện tại.
- Các giả thuyết có bằng chứng và phần chưa biết.
- Hành động đã thử, kết quả và người thực hiện.
- Quyết định/approval và authority basis.
- Thời điểm cập nhật stakeholder tiếp theo.
- Recovery evidence và follow-up.

## 6. Monitoring trong giai đoạn hypercare

Theo dõi cần bao phủ cả hệ thống và trải nghiệm nghiệp vụ. Một dashboard tổng hợp nên giúp nhóm nhìn thấy thay đổi so với baseline và cohort ổn định.

### 6.1. Nhóm chỉ số kỹ thuật

- Availability, request success và error rate.
- p50/p95/p99 latency theo critical operation.
- CPU, memory, garbage collection, thread/connection pool.
- Storage capacity, IOPS, database lock/replication lag.
- Network error, DNS/TLS và connection establishment.
- Queue depth, consumer lag, oldest message age và DLQ.
- Cache hit/miss, eviction và warm-up.
- Autoscaling, pod/node restart và deployment health.
- Vendor API availability, latency, 429/5xx và quota.

### 6.2. Nhóm chỉ số nghiệp vụ

- Số workflow/order/payment/job được tạo và hoàn tất.
- Tỷ lệ failed, pending, duplicate hoặc manual review.
- Data reconciliation mismatch và transaction unknown.
- Backlog age và thời gian xử lý tồn đọng.
- Tỷ lệ customer support ticket theo loại vấn đề.
- Tác động theo tenant, region, customer segment hoặc operation.

### 6.3. Operational readiness indicators

- Alert delivery và on-call acknowledgement time.
- Incident count/severity và thời gian triage/mitigation.
- Runbook usage và số lần cần specialist hỗ trợ.
- Action item overdue và exception sắp hết hạn.
- Coverage của dashboard/alert và telemetry freshness.
- Tỷ lệ thao tác được đội vận hành thực hiện độc lập.

### 6.4. So sánh với baseline và SLO

Đặt baseline trước go-live và so sánh cùng loại workload/time window. Không kết luận regression chỉ từ một spike nếu đó là traffic pattern bình thường; cũng không bỏ qua sustained degradation vì tổng trung bình vẫn đẹp. Dùng SLO, error budget và business threshold đã phê duyệt làm guardrail.

### 6.5. Kiểm tra telemetry freshness

Hypercare phải phát hiện cả trường hợp monitoring bị đứt. Theo dõi collector heartbeat, scrape/ingest lag, dropped events và alert pipeline. Dashboard không có dữ liệu mới không được hiển thị như trạng thái khỏe mạnh.

## 7. Lịch review và nhịp điều phối

Nhịp review phụ thuộc severity và giai đoạn. Có thể dùng daily review trong giai đoạn ổn định, và nhiều lần mỗi ngày trong những ngày đầu hoặc khi có incident.

### 7.1. Daily hypercare review

Agenda tham khảo:

1. Tình trạng service và SLI/SLO so với baseline.
2. Incident mới, incident mở và vấn đề tái diễn.
3. Alert noise, missed alert và on-call response.
4. Capacity, dependency, queue/backlog và data reconciliation.
5. Customer/support ticket và business workflow.
6. Defect/action item, owner, priority và due date.
7. Risk/exception đang có và trigger đánh giá lại.
8. Staffing, vendor support và lịch trực tiếp theo.
9. Quyết định tiếp tục, tăng/giảm coverage hoặc chuẩn bị exit.

### 7.2. Launch-day review

Trong ngày phát hành, review theo từng gate/traffic step thay vì chờ cuối ngày. Ghi traffic share, cohort, data state, SLI và quyết định continue/hold/abort.

### 7.3. Handoff giữa ca

Handoff phải có:

- Service status và active incident.
- SLI/capacity/dependency trend.
- Ticket/action đang mở và next action.
- Data reconciliation/backlog state.
- Change/feature flag/temporary mitigation đang hoạt động.
- Risk/exception và thời hạn.
- Vendor case và escalation contact.
- Người nhận đã xác nhận bàn giao.

Không chỉ gửi link dashboard mà thiếu diễn giải điều gì cần theo dõi và khi nào cần hành động.

## 8. Quản lý incident, defect và support ticket

Hypercare thường tạo ra nhiều loại issue khác nhau. Cần phân loại đúng để không biến mọi ticket thành incident hoặc ngược lại.

### 8.1. Phân loại

- **Incident:** gián đoạn hoặc suy giảm service cần khôi phục.
- **Defect/bug:** lỗi phần mềm cần sửa qua quy trình engineering/change.
- **Data issue:** mismatch, duplicate, missing hoặc transaction unknown cần Data Owner tham gia.
- **Configuration issue:** sai config/feature flag/permission cần kiểm soát change.
- **Support request:** câu hỏi hoặc yêu cầu người dùng không làm suy giảm service.
- **Known issue:** vấn đề đã biết, có workaround và owner.
- **Enhancement:** yêu cầu cải tiến ngoài phạm vi khôi phục hiện tại.

Một defect có thể gây incident; ticket và incident record cần liên kết để giữ timeline và ownership.

### 8.2. Ưu tiên xử lý

Ưu tiên dựa trên impact, urgency, số người dùng, data/security risk, workaround và khả năng tái diễn. Không chỉ dựa vào số lượng ticket: một lỗi hiếm nhưng làm sai ledger có thể nghiêm trọng hơn nhiều lỗi UI nhỏ.

### 8.3. Defect triage

Mỗi defect cần:

- Mô tả symptom và cách tái hiện.
- Version/config/environment.
- Impact và affected cohort.
- Log/trace/request ID đã mask.
- Workaround và giới hạn.
- Severity/priority và owner.
- Fix version, test plan và release/change reference.
- Regression check và cách xác minh sau sửa.

Không sửa trực tiếp production ngoài change/incident process chỉ để đóng ticket nhanh.

### 8.4. Known-error/workaround register

Ghi symptom, điều kiện xuất hiện, workaround, rủi ro của workaround, người được phép áp dụng, expiry và liên kết tới defect. Workaround có thể tạo thêm operational burden hoặc security exposure; cần review định kỳ.

## 9. Quản lý dữ liệu và backlog sau phát hành

Sau cutover, dữ liệu và công việc bất đồng bộ có thể cần thời gian để đạt trạng thái ổn định.

### 9.1. Data reconciliation

- So sánh source/target theo watermark nhất quán.
- Phân loại matched, missing, extra, duplicate và mismatch.
- Đối chiếu transaction với ledger/provider khi phù hợp.
- Ghi unknown transaction và owner điều tra.
- Xác định cách replay/repair có idempotency.
- Không xóa source data hoặc migration evidence trước khi sign-off.

### 9.2. Backlog và queue drain

Theo dõi queue depth, oldest age, consumer lag, DLQ và drain rate. Ước lượng thời gian xử lý còn lại, capacity và downstream quota. Không tăng concurrency thiếu kiểm soát nếu có thể gây overload hoặc duplicate.

### 9.3. Data correction

Data correction cần approval theo data ownership, audit trail và kiểm tra trước/sau. Với dữ liệu tài chính hoặc record quan trọng, dùng reconciliation/compensating transaction đã được phê duyệt; không chỉnh trực tiếp database mà không có record và review.

## 10. Quản lý thay đổi trong hypercare

Giai đoạn hypercare không có nghĩa mọi thay đổi đều bị cấm, nhưng cần kiểm soát chặt để tránh nhiều biến số làm khó điều tra.

### 10.1. Change policy

- Giữ ổn định version/config sau go-live nếu không có lý do cần thay đổi.
- Ưu tiên change cần thiết để khôi phục, giảm rủi ro hoặc hoàn tất readiness.
- Change thường lệ cần ticket, impact, test, approval và rollback.
- Emergency change đi theo emergency change policy và post-review.
- Ghi feature flag, temporary route, silence và mitigation đang hoạt động.
- Tránh deploy nhiều thay đổi không liên quan cùng lúc.

### 10.2. Change freeze có phạm vi

Có thể áp dụng freeze cho một component hoặc thời gian cụ thể để giữ baseline trong khi quan sát. Freeze phải có owner, scope, start/end và ngoại lệ được phê duyệt. Không freeze các security fix hoặc reliability action critical nếu policy yêu cầu xử lý ngay.

### 10.3. Rollback/roll-forward

Nếu incident liên quan release, sử dụng decision path đã chuẩn bị. Trước rollback, kiểm tra data write, side effect và point of no return. Nếu rollback không an toàn, dùng roll-forward hoặc containment theo authority. Ghi decision và evidence.

## 11. Customer support và truyền thông

Người dùng có thể phát hiện vấn đề trước dashboard. Kênh support cần kết nối với incident/defect triage.

### 11.1. Chuẩn bị service desk

- Product/service overview và known issue.
- Symptom intake template và thông tin cần thu thập.
- Cách xác định tenant, region, operation và request reference.
- Severity/escalation matrix.
- Workaround đã được phê duyệt.
- Thông tin nào được phép chia sẻ với khách hàng.
- Contact của incident/customer communications lead.

### 11.2. Customer impact update

Thông báo nên nêu phạm vi ảnh hưởng, capability bị tác động, workaround nếu có, trạng thái xử lý và thời điểm cập nhật tiếp theo. Phân biệt điều đã xác nhận với giả thuyết. Không cam kết thời gian phục hồi hoặc tình trạng dữ liệu khi chưa có evidence.

### 11.3. Internal stakeholder update

Business owner, support, sales/account team và management cần nhận thông tin theo cadence phù hợp. Với incident nghiêm trọng, dùng communications plan chính thức và một nguồn trạng thái thống nhất.

## 12. Knowledge transfer và hoàn thiện tài liệu

Hypercare là thời điểm kiểm tra tài liệu bằng tình huống thật. Những bước mà chuyên gia phải giải thích nhiều lần cần được chuyển thành runbook hoặc troubleshooting guide.

### 12.1. Tài liệu cần bàn giao

- Service overview, architecture và dependency map.
- Ownership, on-call schedule và escalation contacts.
- SLI/SLO, error budget và dashboard.
- Alert catalog, routing và silence policy.
- Runbook/playbook và recovery procedure.
- Capacity profile, quota và scaling behavior.
- Data flow, schema, migration/reconciliation và backup/restore.
- Vendor contract/support reference và renewal owner.
- Access model, privileged workflow và break-glass process.
- Known issues, workaround, open defects và risk register.
- Deployment, configuration, feature flag và rollback instructions.
- Customer support FAQ và communications path.

### 12.2. Kiểm tra khả năng sử dụng tài liệu

Không chỉ kiểm tra tài liệu tồn tại. Một operator của đội nhận bàn giao nên thực hiện một thao tác đại diện bằng runbook, ví dụ kiểm tra dependency health, xác định queue backlog, triage alert hoặc chạy một recovery exercise an toàn. Ghi lại link hỏng, quyền thiếu, bước mơ hồ và expected result chưa rõ.

### 12.3. Shadow và reverse-shadow

- **Shadow:** đội nhận bàn giao quan sát project/engineering team xử lý.
- **Reverse-shadow:** đội nhận bàn giao tự thực hiện, project/engineering team quan sát và hỗ trợ khi cần.

Reverse-shadow là bằng chứng tốt hơn về khả năng tự vận hành. Cần chọn thao tác đại diện và không để người học tự thực hiện action high-impact ngoài quyền được cấp.

## 13. Exit criteria và chuyển về vận hành thường nhật

Hypercare phải có tiêu chí thoát được thống nhất trước hoặc ngay khi bắt đầu.

### 13.1. Nhóm exit criteria

| Nhóm | Tiêu chí tham khảo |
|---|---|
| Reliability | SLI nằm trong guardrail trong observation window phù hợp; không có incident critical chưa xử lý |
| Performance/capacity | Capacity headroom, latency và saturation đáp ứng tải đại diện |
| Data | Reconciliation đạt ngưỡng; transaction unknown có owner/plan được chấp nhận; backlog trong giới hạn |
| Monitoring | Dashboard/alert/notification và telemetry freshness hoạt động; không có gap critical |
| Incident response | On-call nhận/acknowledge alert, thực hiện triage và escalation theo policy |
| Operations | Đội nhận bàn giao thực hiện được thao tác đại diện bằng runbook |
| Ownership | Service/Operations Owner, support tier và escalation path được xác nhận |
| Documentation | Runbook, architecture, dependency và known issue được cập nhật |
| Risk/actions | Không còn gap chặn; exception còn lại có risk owner, authority, deadline và guardrail |
| Business | Critical workflow và customer support đạt tiêu chí đã thống nhất |

### 13.2. Exit không có nghĩa mọi defect đã đóng

Một số defect mức thấp có thể chuyển sang backlog vận hành nếu có workaround, owner, priority và deadline. Tuy nhiên, incident critical đang mở, data integrity issue chưa rõ, alert path không hoạt động hoặc thiếu quyền/on-call ownership thường là lý do chưa nên thoát hypercare cho service critical.

### 13.3. Handoff acceptance

Đội nhận bàn giao xác nhận:

- Đã nhận tài liệu và access cần thiết.
- Biết service boundary, dependency và escalation.
- Có thể vận hành theo lịch trực bình thường.
- Có thể xử lý alert/runbook đại diện.
- Biết issue/risk còn lại và điều kiện escalation.
- Chấp nhận ownership theo phạm vi được ghi.

Service Owner hoặc người có thẩm quyền xác nhận exit theo governance. Không ép Operations nhận trách nhiệm khi thiếu quyền, thiếu tài liệu hoặc thiếu coverage mà chưa có risk decision.

### 13.4. Kéo dài, giảm dần hoặc kết thúc

Có thể giảm coverage từng bước nếu evidence cho thấy service ổn định: từ specialist trực thường xuyên sang escalation on-demand, sau đó về lịch vận hành chuẩn. Nếu exit criteria chưa đạt, gia hạn với lý do và ngày review mới. Nếu rủi ro vượt ngưỡng, có thể hạn chế feature/traffic hoặc quay lại decision path của release.

## 14. Metrics để đánh giá hypercare

Đo xu hướng và khả năng tự vận hành, không chỉ đếm số ngày đã hỗ trợ.

| Nhóm | Metric/indicator | Ý nghĩa |
|---|---|---|
| Reliability | Availability, error rate, latency, SLO attainment | Service có ổn định không? |
| Incident | Incident count/severity, recurrence, time to detect/ack/mitigate | Vấn đề có giảm và được xử lý kịp không? |
| Alerting | Missed page, false positive, delivery failure, escalation success | Alert có đến đúng người và hữu ích không? |
| Capacity | CPU/memory/IOPS/network/pool headroom | Tải production có nằm trong khả năng không? |
| Data | Reconciliation mismatch, duplicate, unknown transaction | Dữ liệu và workflow có chính xác không? |
| Async | Queue depth, oldest age, consumer lag, DLQ | Công việc nền có được xử lý đúng hạn không? |
| Support | Ticket volume, category, reopen rate, customer impact | Người dùng gặp vấn đề gì? |
| Operations | Runbook success, specialist dependency, independent response | Đội nhận bàn giao đã tự xử lý được chưa? |
| Actions | Open/overdue action, remediation lead time | Gap còn lại có được quản lý không? |
| Readiness | Handoff checklist completion, access/doc coverage | Điều kiện chuyển giao đã đạt chưa? |

### 14.1. Xu hướng quan trọng hơn một snapshot

So sánh số liệu theo ngày/ca và workload cycle. Ticket giảm có thể do người dùng ngừng sử dụng tính năng; cần đối chiếu traffic và completion. Alert giảm có thể do silence bị quên; cần kiểm tra alert coverage và telemetry. Không kết luận ổn định chỉ từ một metric.

### 14.2. Theo dõi specialist dependency

Ghi số lần đội vận hành cần project/engineering specialist để xử lý, loại thao tác và lý do. Mục tiêu là giảm phụ thuộc cho các tác vụ thường lệ, không phải loại bỏ escalation chuyên môn cần thiết.

## 15. Quy trình daily review và decision log

Một daily review nên kết thúc bằng quyết định và action rõ.

### 15.1. Status snapshot

Ghi:

- Thời điểm và phạm vi báo cáo.
- SLI/SLO và trend.
- Incident/defect/support ticket theo severity.
- Capacity, dependency và data/backlog state.
- Alert/on-call performance.
- Open risk/exception và action overdue.
- Coverage/staffing và vendor case.

### 15.2. Decision log

Mỗi quyết định cần có:

- Decision ID và thời gian.
- Vấn đề/evidence liên quan.
- Các lựa chọn đã xem xét.
- Quyết định: continue, hold, change, rollback, extend hypercare hoặc exit.
- Người đề xuất và người phê duyệt theo authority.
- Điều kiện, scope và thời điểm review lại.
- Action owner/deadline.

### 15.3. Action tracking

Phân biệt action chặn exit, action cần hoàn thành trong hypercare và action có thể chuyển sang backlog. Mỗi action có priority, owner, due date, acceptance criteria và evidence đóng. Không để action không có owner trong meeting notes.

## 16. Mẫu kế hoạch hypercare

```yaml
hypercare:
  id: HC-[service]-[release]
  service: "[service name]"
  release: "[version/change reference]"
  scope:
    environments: [production]
    regions: ["[region list]"]
    cohorts: ["[tenant/cohort] "]
    capabilities: ["[critical workflows]"]
  schedule:
    starts_at: "[UTC timestamp]"
    target_exit_at: "[UTC timestamp]"
    review_cadence: daily
    coverage_model: "[approved coverage model]"
  owners:
    hypercare_lead: "[role/team]"
    service_owner: "[role/team]"
    operations_owner: "[role/team]"
    engineering_escalation: "[team/contact reference]"
    incident_commander: "[role/schedule]"
    business_owner: "[role/team]"
  support:
    primary_on_call: "[schedule reference]"
    secondary_on_call: "[schedule reference]"
    vendor_escalation: "[support reference]"
    incident_bridge: "[channel/reference]"
  monitoring:
    dashboard: "[dashboard reference]"
    sli_slo: ["[SLI/SLO references]"]
    critical_alerts: ["[alert IDs] "]
    data_reconciliation: "[report/query reference]"
  exit_criteria:
    - "[measurable reliability criterion]"
    - "[data/business validation criterion]"
    - "[operations handoff criterion]"
  open_risks:
    - risk_id: "[risk reference]"
      owner: "[risk owner]"
      expiry: "[UTC timestamp]"
  status: planned
```

Đây là mẫu kế hoạch tham khảo, không phải schema bắt buộc. Thay coverage, severity, cadence và exit threshold bằng policy/service tier thực tế. Không ghi credential, dữ liệu khách hàng hoặc contact cá nhân nhạy cảm; dùng reference có kiểm soát quyền.

## 17. Mẫu daily hypercare report

| Mục | Nội dung cần ghi |
|---|---|
| Report window | Ngày, giờ, timezone và release |
| Service status | Healthy/degraded/at risk và scope |
| SLI/SLO | Giá trị, trend, error budget và deviation |
| Incidents | ID, severity, impact, owner, next update |
| Defects/tickets | Priority, affected cohort, workaround và due date |
| Data/backlog | Reconciliation, unknown transaction, queue age và DLQ |
| Capacity/dependency | Headroom, quota, saturation và provider status |
| Alert/on-call | Missed/false page, acknowledgement và escalation |
| Open actions/risks | Owner, deadline, status và blocker |
| Decisions | Continue/hold/rollback/extend/exit và authority |
| Next shift | Người nhận, next action và contact |

## 18. Mẫu handoff acceptance record

```yaml
handover:
  service: "[service name]"
  release: "[version]"
  hypercare_id: "[reference]"
  accepted_scope:
    environments: [production]
    regions: ["[region list]"]
    capabilities: ["[capabilities] "]
  receiving_team: "[operations team]"
  service_owner: "[service owner]"
  accepted_at: "[UTC timestamp]"
  evidence:
    runbook_test: "[exercise reference]"
    alert_oncall_test: "[test reference]"
    sli_stability: "[dashboard/report reference]"
    data_reconciliation: "[report reference]"
    access_verification: "[access review reference]"
  remaining_items:
    - id: "[defect/risk/action ID]"
      priority: "[priority]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      workaround: "[approved workaround or none]"
  acceptance:
    operations_representative: "[role/identity]"
    service_owner: "[role/identity]"
    status: pending
    conditions: ["[handoff condition if any]"]
```

Handoff record cần ghi đúng phạm vi được nhận và các mục còn mở. Việc ký nhận không tự động chuyển trách nhiệm của risk owner hoặc business owner nếu governance quy định khác.

## 19. Ví dụ thực hành: hypercare cho service xử lý đơn hàng

Một `order-platform` vừa chuyển traffic của các tenant đầu tiên sang phiên bản mới. Database schema đã expand, CDC đồng bộ dữ liệu và worker mới đã được bật theo cohort.

### 19.1. Ngày đầu

- Launch Lead bàn giao change status, version, traffic share và decision log.
- Operations xác nhận dashboard, paging, runbook và quyền truy cập.
- Engineering/Data Owner trực theo lịch specialist escalation.
- Nhóm theo dõi order creation, payment status, p95 latency, error rate, queue age và reconciliation mismatch.
- Mỗi traffic increase có gate review riêng.

### 19.2. Khi xuất hiện vấn đề

Nếu order creation thành công nhưng payment status pending tăng:

1. Mở incident/ticket theo impact và xác định cohort.
2. Kiểm tra trace, provider response, outbox/consumer lag và transaction state.
3. Không retry payment mù khi trạng thái provider chưa rõ.
4. Data Owner đối chiếu payment reference và ledger.
5. Operations dùng runbook đã phê duyệt; Engineering hỗ trợ nếu cần code/config fix.
6. Ghi workaround, customer impact và điều kiện dừng rollout.
7. Sau mitigation, xác minh order/payment workflow và reconciliation.

### 19.3. Điều kiện thoát

Chỉ thoát hypercare khi các cohort đã chuyển ổn định qua workload đại diện, không còn incident critical, transaction unknown được xử lý hoặc có risk decision hợp lệ, alert/on-call được kiểm chứng, Operations thực hiện được triage/runbook đại diện và mọi open item có owner/deadline.

## 20. Ví dụ thực hành: hypercare cho nền tảng nội bộ

Một nền tảng nội bộ phát hành portal và API cho một nhóm người dùng ban đầu. Workload không yêu cầu 24/7 specialist coverage nhưng phụ thuộc identity provider và data warehouse.

Mô hình hỗ trợ có thể gồm:

- Office hours mở rộng trong tuần đầu.
- Primary on-call hiện hữu nhận alert production.
- Identity/Data Platform specialist tham gia theo escalation.
- Daily review ticket, login success, API latency và data freshness.
- Theo dõi user access issue và quyền vượt scope.
- Reverse-shadow để Operations tự xử lý alert, restart service stateless và kiểm tra pipeline.
- Exit khi workflow chính ổn định, tài liệu/quyền đầy đủ và ticket còn lại chuyển backlog có owner.

Mức hỗ trợ thấp hơn service critical nhưng vẫn cần lịch, contact và tiêu chí thoát rõ.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không có ngày bắt đầu/kết thúc | Hypercare kéo dài hoặc kết thúc tùy cảm tính | Lịch, review date và exit criteria rõ |
| Chỉ project team trực | Operations không học được service | Shadow/reverse-shadow và chuyển ownership theo bước |
| Không có on-call schedule chính thức | Alert bị bỏ lỡ | Primary/secondary, paging và handoff |
| Chỉ theo dõi hạ tầng | Business workflow/data issue bị bỏ sót | Kết hợp SLI kỹ thuật và business indicators |
| Không theo dõi telemetry freshness | Dashboard cũ bị hiểu là healthy | Alert cho ingest lag/collector heartbeat |
| Mọi ticket đều thành incident | Nhiễu và khó ưu tiên | Phân loại incident/defect/data/support request |
| Sửa production ngoài change process | Tạo regression và mất audit | Change/incident governance và decision log |
| Không đối soát dữ liệu | Mismatch/unknown transaction tồn tại sau release | Reconciliation owner và exit gate |
| Workaround không có expiry | Rủi ro tạm thời thành lâu dài | Known-issue register, owner và review date |
| Không kiểm tra runbook bằng người nhận | Tài liệu có nhưng không dùng được | Reverse-shadow và thao tác đại diện |
| Exit theo lịch dù tiêu chí chưa đạt | Operations nhận service chưa ổn định | Extend/reduce scope/escalate theo evidence |
| Không ghi open risk/action | Mất trách nhiệm sau khi project team rời đi | Handoff record với owner, deadline và authority |

## 22. Checklist ORR cho hypercare và handover

Reviewer cần xác nhận:

1. Hypercare scope, start/end target, coverage model và review cadence được xác định.
2. Thời lượng dựa trên criticality, workload cycle, migration và dependency.
3. Hypercare Lead, Service Owner, Operations Owner, on-call và specialist escalation được chỉ định.
4. Primary/secondary coverage, timezone, response target và vendor contact hoạt động.
5. Incident process, severity, bridge, decision log và communications path được thống nhất.
6. Dashboard bao phủ SLI/SLO, capacity, dependency, data, queue và business workflow.
7. Alert routing, notification, telemetry freshness và runbook được kiểm tra.
8. Incident/defect/support ticket có phân loại, priority, owner và escalation.
9. Data reconciliation, transaction unknown, backlog và DLQ có owner/exit criteria.
10. Change policy, freeze scope, emergency change và rollback/roll-forward path rõ.
11. Customer support có intake template, known issue và escalation contact.
12. Runbook, architecture, dependency, access và known-error documentation được cập nhật.
13. Operations đã thực hiện shadow/reverse-shadow hoặc thao tác đại diện phù hợp.
14. Exit criteria đo được cho reliability, data, monitoring, operations, ownership và business.
15. Open defect/risk/action có owner, deadline, workaround và acceptance authority.
16. Handoff acceptance record ghi scope, evidence, remaining items và người nhận.
17. Có quy trình kéo dài, giảm coverage hoặc kết thúc hypercare dựa trên evidence.

Các thiếu sót có thể chặn việc thoát hypercare gồm: không có Operations Owner hoặc lịch on-call; alert critical không route đúng; incident critical/data integrity issue còn mở; đội nhận bàn giao không truy cập được runbook/tooling; chưa có khả năng xử lý độc lập các thao tác thường lệ; hoặc residual risk chưa có owner/thẩm quyền chấp nhận. Nếu cần chuyển giao có điều kiện, ghi rõ scope, mitigation, expiry và người phê duyệt.

## 23. Tiêu chí hoàn thành

Giai đoạn hypercare sẵn sàng kết thúc khi nhóm có thể chứng minh:

- Dịch vụ đã ổn định qua workload và chu kỳ nghiệp vụ đại diện.
- SLI/SLO, capacity và dependency nằm trong guardrail đã thống nhất.
- Incident critical đã được giải quyết; vấn đề còn lại có phân loại, owner và kế hoạch.
- Dữ liệu, backlog và transaction được đối soát hoặc có risk decision hợp lệ.
- Alert, notification, on-call và escalation hoạt động đúng.
- Đội vận hành có quyền, tài liệu và kỹ năng để xử lý các tác vụ thường lệ.
- Service Owner và Operations Owner xác nhận phạm vi bàn giao.
- Open risk/exception có risk owner, authority, guardrail và expiry.
- Handoff record, dashboard, runbook và decision log có thể truy cập.
- Mô hình support sau hypercare và đường escalation chuyên sâu đã được xác nhận.

Hypercare có giá trị khi kết thúc bằng một lần chuyển giao có bằng chứng. Khi dịch vụ ổn định, đội vận hành có thể tự xử lý theo quy trình chuẩn, các vấn đề còn lại được giao owner rõ ràng và trách nhiệm sau phát hành đã được chấp nhận đúng thẩm quyền, service mới thực sự sẵn sàng bước vào vận hành thường nhật.
