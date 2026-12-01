# Phân biệt diễn tập bàn giấy, mô phỏng và thử lỗi có kiểm soát

09:00 UTC. Một nhóm vận hành bắt đầu buổi diễn tập xử lý major incident. Facilitator đọc tình huống: tỷ lệ lỗi API tăng, khách hàng không hoàn tất giao dịch và một dependency đang chập chờn. Incident Commander (IC) yêu cầu cập nhật impact, Technical Lead đề xuất mitigation, Communications Lead chuẩn bị thông báo. Sau 20 phút thảo luận, nhóm nhận ra chưa thống nhất ai có quyền phê duyệt thay đổi, kênh liên lạc dự phòng nằm trong hệ thống đang lỗi và không ai biết khi nào cần dừng một thao tác có thể ảnh hưởng dữ liệu.

Buổi này là diễn tập bàn giấy (tabletop). Nó giúp nhóm bộc lộ khoảng trống về vai trò, quyết định, thông tin và phối hợp mà không cần chạm vào hệ thống thật. Nếu mục tiêu là xác nhận người trực có thể dùng dashboard, lệnh, quyền truy cập và runbook, nhóm cần một bài mô phỏng (simulation) với môi trường và dữ liệu kiểm thử. Nếu muốn kiểm tra hệ thống thực sự phản ứng ra sao khi network delay, broker outage hoặc một dependency bị ngắt, nhóm cần thử lỗi có kiểm soát (controlled fault injection) với giới hạn, phê duyệt và cơ chế dừng rõ ràng.

Ba hình thức có thể cùng xuất hiện trong chương trình readiness, nhưng chúng trả lời các câu hỏi khác nhau. Một cuộc thảo luận tốt không chứng minh command chạy đúng. Một mô phỏng thành công không chứng minh production chịu được lỗi thật. Một lần inject lỗi không có mục tiêu và giới hạn có thể gây outage thay vì tạo ra bằng chứng.

**Chọn hình thức diễn tập theo điều cần chứng minh, mức độ chân thực cần thiết và rủi ro có thể chấp nhận.** Bắt đầu từ mục tiêu, xây dựng scenario và acceptance criteria, chọn môi trường phù hợp, đặt safety boundary, rồi mới quyết định có cần mô phỏng hay inject lỗi hay không. Mọi hình thức đều cần facilitator, observer, người có quyền dừng và một vòng debrief biến phát hiện thành hành động cải tiến.

Bài học thuộc chương **Diễn tập và đào tạo** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này giúp lựa chọn và tổ chức tabletop, simulation hoặc controlled fault injection để kiểm tra khả năng ứng phó theo mức độ an toàn và bằng chứng cần thu thập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt mục đích, phạm vi và giới hạn của tabletop, simulation và controlled fault injection.
2. Chọn hình thức phù hợp với câu hỏi readiness cần trả lời.
3. Xác định mục tiêu, phạm vi, giả định, người tham gia và tiêu chí thành công trước buổi diễn tập.
4. Thiết kế scenario và inject theo diễn biến hợp lý, không biến buổi tập thành câu đố.
5. Phân công facilitator, controller, observer, safety officer và người tham gia.
6. Thiết lập quyền, môi trường, dữ liệu, change control và điều kiện dừng.
7. Tổ chức tabletop để kiểm tra command, decision rights, escalation và truyền thông.
8. Tổ chức simulation để kiểm tra quy trình, công cụ, quyền truy cập và thao tác trong môi trường an toàn.
9. Tổ chức fault injection để kiểm tra resilience, failure detection, containment và recovery.
10. Phân biệt lỗi của quy trình/hệ thống với lỗi do thiết kế exercise hoặc thiếu dữ liệu.
11. Đo lường kết quả bằng evidence, timing, decision quality, task completion và safety indicators.
12. Debrief không đổ lỗi, phân loại finding và giao action có owner, deadline, acceptance criteria.
13. Xác định khi nào cần retest, regression hoặc tăng mức độ chân thực.
14. Duy trì lịch diễn tập và kiểm tra lại sau thay đổi hệ thống hoặc sau incident thực tế.

## 2. Ba hình thức diễn tập trả lời ba loại câu hỏi

### 2.1. Diễn tập bàn giấy — Tabletop exercise

Tabletop là buổi thảo luận có điều phối dựa trên scenario. Facilitator cung cấp thông tin theo từng mốc; người tham gia nói họ sẽ làm gì, ai có quyền quyết định, cần liên hệ ai, cần thêm evidence nào và sẽ truyền thông ra sao.

Tabletop phù hợp để kiểm tra:
- Incident Command và role clarity.
- Severity assessment và escalation.
- Decision rights, delegation và approval.
- Stakeholder mapping và communication cadence.
- Handoff, continuity và fallback.
- Phối hợp giữa kỹ thuật, nghiệp vụ, Security, Support và lãnh đạo.
- Runbook có hướng dẫn quyết định và điểm dừng đủ rõ không.

Tabletop thường không chứng minh:
- Lệnh có chạy được hay không.
- Người trực có đúng quyền trên hệ thống hay không.
- Dashboard, bridge, webhook hoặc paging integration có hoạt động.
- Hệ thống có chịu được network partition, broker outage hoặc load spike.

### 2.2. Diễn tập mô phỏng — Simulation

Simulation tạo một môi trường giả lập hoặc staging để người tham gia thực hiện nhiệm vụ gần với công việc thật. Họ có thể dùng dashboard, terminal sandbox, incident tool test tenant, paging simulator, synthetic event hoặc runbook trên dữ liệu giả.

Simulation phù hợp để kiểm tra:
- Findability và usability của runbook.
- Quyền truy cập và quy trình xác thực.
- Kỹ năng triage, thu thập evidence và chọn nhánh.
- Thao tác, workflow và integration trong môi trường an toàn.
- Kết quả sau mitigation và recovery verification.
- Handoff giữa người và hệ thống.

Simulation chỉ chứng minh hành vi trong môi trường đã mô phỏng. Nếu staging khác production về topology, data volume, identity, quota hoặc dependency, cần ghi rõ giới hạn.

### 2.3. Thử lỗi có kiểm soát — Controlled fault injection

Controlled fault injection chủ động tạo một lỗi hoặc điều kiện suy giảm có giới hạn để quan sát hệ thống và đội ứng phó. Ví dụ: delay một request trong test environment, làm một consumer dừng, trả HTTP 503 từ mock provider, chặn một dependency trong staging hoặc tạo synthetic event out-of-order.

Hình thức này phù hợp để kiểm tra:
- Detection và alert routing.
- Failure isolation và blast-radius containment.
- Timeout, retry, circuit breaker và backpressure.
- Redundancy, failover và degraded mode.
- Recovery, backlog drain và reconciliation.
- Cách con người và automation phối hợp khi dependency lỗi.

Fault injection có thể làm hệ thống suy giảm thật trong phạm vi thử nghiệm. Nó đòi hỏi risk assessment, authority, safety controller, stop condition, rollback/restore và kế hoạch thông báo. Không phải cứ ngắt một dependency là đã có một chaos engineering program; controlled fault injection là một kỹ thuật thử nghiệm cần hypothesis, giới hạn và quan sát có chủ đích.

### 2.4. Bảng so sánh

| Tiêu chí | Tabletop | Simulation | Controlled fault injection |
| --- | --- | --- | --- |
| Câu hỏi chính | Nhóm sẽ quyết định và phối hợp thế nào? | Người và quy trình có thực hiện được không? | Hệ thống/đội phản ứng ra sao khi lỗi được tạo ra? |
| Môi trường | Phòng họp hoặc virtual room | Lab, sandbox, staging, test tenant | Lab/staging; production chỉ theo chương trình và phê duyệt riêng |
| Thực thi hệ thống | Không hoặc rất hạn chế | Có thao tác trên môi trường giả lập | Có tạo lỗi/điều kiện suy giảm thực |
| Bằng chứng | Decision, role, timeline, communication | Task result, access, command output, workflow | Telemetry, failure detection, containment, recovery |
| Rủi ro vận hành | Thấp nếu không gửi thông báo thật | Thấp đến trung bình tùy môi trường | Cao hơn; phụ thuộc scope và failure mode |
| Kiểm tra tool integration | Chỉ qua thảo luận hoặc demo | Có thể kiểm tra | Có thể kiểm tra dưới lỗi thực |
| Kiểm tra resilience | Gián tiếp | Một phần | Trực tiếp trong phạm vi inject |
| Cần stop mechanism | Dừng discussion/terminate exercise | Dừng task/reset environment | Bắt buộc có kill/rollback/containment |
| Kết luận có thể rút ra | Quy trình và quyết định có rõ không | Người dùng có thực hiện được trong môi trường test không | Failure behavior đã quan sát trong điều kiện cụ thể |

### 2.5. Các hình thức bổ trợ

- **Walkthrough:** đi từng bước qua runbook hoặc kiến trúc; hữu ích trước tabletop nhưng không thay thế simulation.
- **Game day:** một buổi thực hành có mục tiêu vận hành, thường kết hợp simulation và fault injection; cần scope và authority rõ.
- **Chaos engineering:** chương trình thử nghiệm liên tục, dựa trên giả thuyết về trạng thái ổn định, có blast-radius control và học hỏi lặp lại. Một fault injection đơn lẻ không tự động là chaos engineering.
- **Live incident rehearsal:** diễn tập vai trò, kênh và handoff gần với ca trực thật; không nên giả mạo incident production hoặc gây page thật ngoài phạm vi được duyệt.

## 3. Chọn hình thức theo mục tiêu readiness

### 3.1. Decision matrix

| Mục tiêu cần xác nhận | Hình thức ưu tiên | Bằng chứng cần có |
| --- | --- | --- |
| IC biết khi nào nâng severity và gọi thêm vai trò | Tabletop | Decision timeline, authority và escalation |
| Business Owner biết cách chốt workaround | Tabletop | Decision brief và decision record |
| Support dùng đúng customer script | Tabletop hoặc simulation | Version, audience, ACK và response |
| Người trực tìm đúng dashboard và runbook | Simulation | Task completion, link/access evidence |
| Automation tạo incident record đúng một lần | Simulation/integration test | Correlation ID, record count, audit |
| Consumer xử lý duplicate event an toàn | Simulation + fault injection | Idempotency evidence, single business effect |
| Failover khi broker unavailable | Controlled fault injection | Detection, fallback, recovery/reconciliation |
| Team xử lý mất kênh chat | Tabletop trước, simulation sau | Role/phone tree, bridge, manual log |
| Service chịu được dependency timeout | Fault injection | Timeout, retry budget, circuit breaker, user impact |
| Data recovery không mất/nhân đôi giao dịch | Simulation; fault injection chỉ khi an toàn | Reconciliation và data integrity evidence |

### 3.2. Chọn mức tối thiểu đủ trả lời câu hỏi

Dùng tabletop trước nếu chưa rõ authority, objective hoặc stakeholder. Dùng simulation khi cần chứng minh task và tool. Chỉ dùng fault injection khi câu hỏi liên quan tới phản ứng trước lỗi thực và có cách tạo lỗi an toàn, quan sát được, giới hạn được và khôi phục được.

Không chọn fault injection chỉ vì nó có vẻ “thực tế hơn”. Một phép thử không có safety plan tạo ra nhiều rủi ro hơn bằng chứng.

### 3.3. Chọn theo risk

- Thay đổi liên quan dữ liệu, payment, identity hoặc security cần kiểm soát chặt hơn.
- Failure mode có blast radius rộng cần môi trường cô lập hoặc staged scope.
- Dependency bên thứ ba cần mock/sandbox hoặc phối hợp provider; không tự gây lỗi hệ thống của họ.
- Thao tác destructive cần dry-run/mock và review command, không cần chạy thật để chứng minh runbook có warning.
- Nếu không thể quan sát outcome hoặc dừng an toàn, không thực hiện fault injection.

## 4. Thiết kế chương trình theo các mức tăng dần

Có thể dùng mô hình tiến triển sau:

1. **Walkthrough:** xác nhận tài liệu, role và thuật ngữ.
2. **Tabletop:** kiểm tra decision, escalation và communication.
3. **Simulation:** thực hiện task trong sandbox/staging.
4. **Controlled fault injection:** tạo lỗi giới hạn để xác nhận detection, containment và recovery.
5. **Game day tích hợp:** phối hợp nhiều team và nhiều failure mode trong một cửa sổ được phê duyệt.
6. **Production resilience exercise:** chỉ khi có mục tiêu rõ, authority, risk acceptance, blast-radius controls, observability và rollback/stop đã được kiểm chứng.

Không cần mọi service đi đến mức cuối. Mức độ cần thiết phụ thuộc criticality, lịch sử incident, dependency và chi phí/rủi ro của phép thử.

## 5. Đặt mục tiêu và giả thuyết trước khi diễn tập

### 5.1. Mục tiêu không nên quá rộng

Mục tiêu yếu:
> Kiểm tra khả năng xử lý major incident của toàn tổ chức.

Mục tiêu rõ:
> Xác nhận IC có thể kích hoạt command structure, xác định đúng Business Owner cho quyết định tạm dừng retry, mở kênh dự phòng và duy trì một decision log trong 15 phút đầu của tình huống payment confirmation degraded.

Hoặc:
> Xác nhận consumer khi nhận lại cùng event ID sau crash không tạo incident record hoặc page trùng, đồng thời phát cảnh báo khi backlog vượt ngưỡng đã định trong staging.

### 5.2. Hypothesis cho fault injection

Một giả thuyết có cấu trúc:
- Nếu dependency X không phản hồi trong khoảng đã định,
- circuit breaker và retry budget sẽ ngăn request amplification,
- critical event sẽ được lưu hoặc chuyển sang fallback,
- người trực nhận được tín hiệu và có thể kích hoạt manual process,
- sau khi dependency phục hồi, backlog được xử lý và reconcile mà không tạo duplicate action.

Nêu trước trạng thái ổn định cần bảo vệ, metric và ngưỡng chấp nhận. Nếu không biết trạng thái ổn định, chưa đủ cơ sở để inject lỗi.

### 5.3. Acceptance criteria

Ví dụ:
- IC được chỉ định và roster critical ACK.
- Incident record chỉ được tạo một lần trong correlation scope.
- Paging được delivery/ACK trong response objective của tổ chức.
- Không có event mất hoặc duplicate business action ngoài giới hạn đã định.
- Circuit breaker mở khi condition đạt threshold và phục hồi đúng policy.
- Fallback được kích hoạt trong thời gian mục tiêu.
- Manual action được đánh dấu để automation không lặp.
- Recovery và reconciliation đạt tiêu chí.
- Không có customer impact ngoài scope exercise.
- Không có safety stop bị bỏ qua.

Acceptance criteria phải được viết trước. Không thay tiêu chuẩn sau khi biết kết quả.

## 6. Scenario và inject

### 6.1. Scenario gồm những gì?

- Bối cảnh service và business process.
- Trigger ban đầu: alert, customer report hoặc provider notification.
- Incident ID/test marker.
- Facts ban đầu và unknowns.
- Mức severity dự kiến hoặc thông tin để người tham gia tự đánh giá.
- Vai trò và quyền của người tham gia.
- Dependency và điều kiện môi trường.
- Inject timeline: thông tin mới được đưa vào khi nào.
- Expected decisions/actions/evidence.
- Safety boundaries và stop conditions.
- Kết thúc và tiêu chí debrief.

### 6.2. Inject là thông tin hoặc điều kiện mới

Inject có thể là:
- Một metric tăng hoặc giảm.
- Một customer report mới.
- Một dependency trả timeout.
- Một responder không ACK.
- Một vendor đưa ra ETA không chắc chắn.
- Một dashboard không truy cập được.
- Một event duplicate/out-of-order.
- Một mitigation gây side effect.
- Một thông tin mới làm thay đổi severity hoặc business impact.

Inject phải phục vụ mục tiêu. Không đưa tình tiết bất ngờ chỉ để làm người tham gia thất bại.

### 6.3. Phân biệt inject tabletop và fault injection

- Trong tabletop, facilitator **nói hoặc gửi thông tin giả lập**; hệ thống thật không bị thay đổi.
- Trong simulation, facilitator có thể **đưa dữ liệu synthetic vào môi trường test** hoặc điều khiển trạng thái mô phỏng.
- Trong controlled fault injection, controller **tạo điều kiện lỗi có thật trong phạm vi được phê duyệt**, ví dụ delay traffic staging hoặc dừng một consumer test.

Ghi rõ loại inject trong exercise plan để observer biết đang đo phản ứng của con người, tool hay hệ thống.

## 7. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Exercise Sponsor | Phê duyệt mục tiêu, phạm vi, nguồn lực và risk acceptance theo authority |
| Exercise Director | Chịu trách nhiệm tổng thể, quyết định bắt đầu/hoãn/kết thúc |
| Facilitator/Controller | Đưa scenario/inject, giữ nhịp, không gợi ý đáp án |
| Safety Officer | Theo dõi boundary, có quyền dừng độc lập |
| Technical Operator | Thực hiện fault injection theo change plan đã duyệt |
| Participants | Thực hiện vai trò như trong incident, tuân thủ safety rule |
| Observer/Evaluator | Ghi hành vi, timestamp, decision, evidence và deviation |
| Scribe | Ghi timeline, decisions, actions và communications |
| Service/Business Owner | Xác nhận domain outcome và acceptance criteria |
| Communications Lead | Quản lý thông báo exercise và audience theo plan |
| Recovery/Reset Owner | Khôi phục môi trường, xác minh cleanup và state |

Với tabletop nhỏ, một người có thể kiêm facilitator và scribe. Với fault injection có rủi ro, safety officer không nên đồng thời là người duy nhất thực hiện inject và đánh giá thành công.

## 8. Safety boundary và quyền dừng

### 8.1. Trước khi bắt đầu

- Phê duyệt mục tiêu, môi trường, service, region, tenant và thời gian.
- Xác định hệ thống và người dùng có thể bị ảnh hưởng.
- Kiểm tra blast radius và dependency dùng chung.
- Xác định test data, test identity và quyền tối thiểu.
- Có baseline, dashboard, alert và telemetry.
- Có stop mechanism và người có quyền kích hoạt.
- Có rollback/restore/reset plan đã kiểm tra.
- Thông báo các nhóm có thể nhận alert hoặc page.
- Ngăn notification, email, SMS, payment hoặc customer action thật ngoài scope.
- Có contact path khi exercise control plane bị mất.
- Định nghĩa cách xác nhận môi trường đã sạch sau test.

### 8.2. Stop conditions

Dừng ngay khi:
- Traffic hoặc side effect vượt scope.
- Có dấu hiệu customer impact thật.
- Data integrity hoặc security control bị ảnh hưởng ngoài kế hoạch.
- Mất khả năng quan sát hoặc điều khiển inject.
- Một dependency production không dự kiến bị tác động.
- Có incident thật xảy ra trong cùng môi trường.
- Rollback/restore không còn khả thi.
- Safety Officer, Exercise Director hoặc authority yêu cầu dừng.
- Người tham gia không phân biệt được exercise với incident thật.

Stop không phải thất bại. Một lần dừng đúng lúc là bằng chứng guardrail hoạt động.

### 8.3. Quy tắc cho production exercise

Production exercise chỉ được xem xét khi:
- Có mục tiêu không thể kiểm chứng đủ trong staging.
- Có owner và approver theo change/risk policy.
- Có scope nhỏ, thời gian giới hạn và kill switch.
- Có telemetry và người giám sát đủ năng lực.
- Có rollback/mitigation đã thử.
- Có communication plan và incident escalation path.
- Có phương án dừng nếu hệ thống thật có dấu hiệu bất thường.
- Có review sau exercise và xác nhận không còn side effect.

Không gây lỗi bất ngờ trên production chỉ để “xem hệ thống chịu được đến đâu”. Không thử phá hệ thống bên thứ ba hoặc môi trường không thuộc quyền kiểm soát.

## 9. Tabletop: kiểm tra command và quyết định

### 9.1. Cách tổ chức

1. Chọn 1–3 mục tiêu cụ thể.
2. Xác định người tham gia theo vai trò thực tế.
3. Chuẩn bị timeline và inject cards.
4. Giới thiệu quy tắc: đây là exercise, không có đánh giá cá nhân.
5. Đưa inject theo từng mốc; yêu cầu người tham gia nói quyết định, owner và thông tin cần.
6. Ghi decision, assumption, blocker và thời gian.
7. Kết thúc bằng debrief.
8. Chuyển finding thành action.

### 9.2. Tabletop nên kiểm tra

- Ai tuyên bố incident và xác định severity?
- Ai là IC, deputy và scribe?
- Ai có authority cho rollback/workaround/containment?
- Khi nào gọi Business Owner, Security, Legal hoặc Executive?
- Nếu contact không ACK thì escalation ra sao?
- Ai phát thông báo cho Support/customer?
- Kênh chính lỗi thì fallback là gì?
- Khi nào nhóm dừng thay đổi và đánh giá lại?
- Recovery được xác nhận bằng evidence nào?
- Ai quyết định stand-down và postmortem owner?

### 9.3. Ví dụ inject cards

| Thời điểm | Inject | Câu hỏi facilitator |
| --- | --- | --- |
| T+0 | Alert 5xx tăng ở một region | Ai nhận alert và mở incident? |
| T+5 | Business report cho biết giao dịch pending | Ai đánh giá business impact? |
| T+10 | Technical mitigation có nguy cơ ảnh hưởng dữ liệu | Ai phê duyệt và điều kiện dừng? |
| T+15 | IC không liên lạc được với primary Business Owner | Backup/delegate là ai? |
| T+20 | Chat nội bộ không truy cập được | Kênh dự phòng và source of truth? |
| T+25 | Metric kỹ thuật xanh nhưng reconciliation còn unknown | Có thể tuyên bố recovery chưa? |

## 10. Simulation: kiểm tra thao tác và công cụ

### 10.1. Môi trường

Simulation có thể dùng:
- Staging giống production ở mức cần thiết.
- Incident management test tenant.
- Mock paging provider.
- Synthetic monitoring events.
- Dashboard với dữ liệu giả.
- Sandbox terminal/container.
- Fake customer records hoặc transaction IDs.
- Simulated vendor portal.
- Role-based test accounts.

Không dùng customer data thật nếu không có authority và mục đích rõ. Kiểm tra trước rằng staging không gửi traffic, page hoặc giao dịch tới production.

### 10.2. Task-based simulation

Mỗi task cần:
- Role được giao.
- Input và trạng thái ban đầu.
- Mục tiêu và expected output.
- Tool/permission được phép dùng.
- Acceptance criteria.
- Stop condition.
- Evidence cần ghi.

Ví dụ:
> Dùng incident tool test tenant để tạo incident từ synthetic critical event. Xác nhận service, severity, region và correlation ID. Gửi page tới mock on-call, ghi delivery/ACK state và chứng minh gửi lại cùng event không tạo incident hoặc page trùng.

### 10.3. Quan sát

Observer ghi:
- Người tham gia tìm đúng tài liệu/tool không.
- Có xác nhận environment và identity không.
- Có chọn đúng nhánh và authority không.
- Có hoàn thành task theo acceptance criteria không.
- Có cần trợ giúp không và trợ giúp ở bước nào.
- Có side effect hoặc lỗi safety không.
- Kết quả có evidence độc lập không.

Không dẫn người tham gia tới nút hoặc command đúng khi đang đo khả năng sử dụng. Nếu cần can thiệp vì safety, dừng task và ghi lý do.

## 11. Controlled fault injection: kiểm tra phản ứng trước lỗi

### 11.1. Các failure mode có thể thử

Trong lab/staging và theo kế hoạch được duyệt:
- Network latency hoặc packet loss có giới hạn.
- Một dependency trả timeout/5xx.
- Broker unavailable hoặc throttling.
- Consumer bị dừng hoặc restart.
- Duplicate/out-of-order event.
- Credential test hết hạn hoặc signature invalid.
- Paging/collaboration mock provider không phản hồi.
- Queue backlog synthetic tăng.
- DNS/service discovery test record lỗi.
- Một node test bị cô lập.
- Storage/replication delay giả lập.
- Monitoring signal bị trễ hoặc thiếu.

Chọn một failure mode mỗi lượt nếu mục tiêu cần xác định quan hệ nhân quả. Kết hợp nhiều lỗi chỉ khi đang kiểm tra một scenario tích hợp cụ thể và có đủ observability.

### 11.2. Hypothesis, steady state và guardrail

Trước inject:
- Viết hypothesis có thể bác bỏ.
- Định nghĩa steady state: user journey, error/latency, capacity, data integrity, event delivery.
- Chọn metric và baseline.
- Xác định blast radius.
- Đặt threshold dừng và thời gian inject tối đa.
- Xác định expected detection và recovery behavior.
- Nêu residual risk và điều kiện rollback.

Ví dụ:
> Khi test broker bị unavailable trong staging, producer phải giữ critical event theo durability policy hoặc chuyển sang fallback; queue age không vượt giới hạn của test; khi broker phục hồi, event được xử lý đúng một lần về mặt nghiệp vụ. Dừng inject nếu test environment ảnh hưởng shared service hoặc telemetry không còn đáng tin.

### 11.3. Cách inject an toàn

1. Xác nhận đúng environment, target và test identity.
2. Ghi baseline và xác nhận telemetry.
3. Thông báo controller và participants theo plan.
4. Bật inject trong phạm vi nhỏ.
5. Quan sát signal, blast radius và phản ứng.
6. Dừng khi đạt duration/criteria hoặc stop condition.
7. Khôi phục dependency/test state.
8. Kiểm tra backlog, duplicate, data integrity và residual side effects.
9. Đóng exercise và ghi evidence.

### 11.4. Không inject lỗi tùy tiện

Không:
- Kill production database hoặc broker để thử phản xạ.
- Revoke credential thật không có rotation/restore plan.
- Purge queue hoặc replay transaction thật.
- Tạo traffic gây tải vượt quota của bên thứ ba.
- Tắt logging, audit hoặc security control để “mô phỏng attacker”.
- Gửi page/SMS/customer notification thật ngoài scope.
- Chạy test khi không có người có quyền dừng.
- Tiếp tục inject sau khi đã chạm stop condition.

## 12. Kết hợp ba hình thức trong một chương trình

Một chương trình có thể đi theo chuỗi:

| Giai đoạn | Hình thức | Mục tiêu | Kết quả chuyển tiếp |
| --- | --- | --- | --- |
| 1. Align | Walkthrough | Xác nhận scope, role, tài liệu | Scenario và authority rõ |
| 2. Decide | Tabletop | Kiểm tra command, decisions, comms | Finding về process/ownership |
| 3. Execute | Simulation | Kiểm tra runbook, access, tooling | Finding về usability/operation |
| 4. Resilience | Fault injection | Kiểm tra detection, containment, recovery | Evidence về failure behavior |
| 5. Integrate | Game day | Kiểm tra phối hợp end-to-end | Readiness gaps và action |
| 6. Improve | Retest/tabletop | Xác nhận cải tiến | Approval theo scope |

Không chuyển sang mức rủi ro cao hơn khi findings critical ở mức trước chưa được xử lý hoặc safety boundary chưa đáng tin.

## 13. Đo lường và đánh giá kết quả

### 13.1. Tabletop metrics

- Time to identify IC và critical roles.
- Time to classify severity.
- Decision latency.
- Tỷ lệ decision có owner/authority và rationale.
- Critical stakeholder acknowledgement.
- Handoff completeness.
- Số assumption chưa được kiểm chứng.
- Số conflict hoặc authority gap.

### 13.2. Simulation metrics

- Task completion và independent completion.
- Time on task.
- Wrong-branch/incorrect-target count.
- Assistance count.
- Access/permission failure.
- Evidence completeness.
- Stop/escalation correctness.
- Recovery verification result.

### 13.3. Fault injection metrics

- Time to detect.
- Time to contain.
- Error/latency/queue behavior.
- Retry amplification.
- Failover/fallback activation time.
- Data integrity and reconciliation gap.
- Recovery time và backlog drain.
- Blast-radius containment.
- Unexpected side effect count.
- Time to return to steady state.

### 13.4. Đánh giá theo bằng chứng, không chỉ điểm số

Một exercise có thể đạt nhiều chỉ số nhưng vẫn không đạt nếu xảy ra critical safety violation. Ví dụ: recovery time thấp nhưng test đã tạo side effect ngoài scope. Báo cáo phải giữ cả kết quả tích cực và giới hạn.

Không dùng số lần inject hoặc số lỗi phát hiện để xếp hạng team. Một nhóm phát hiện nhiều vấn đề có thể đang có văn hóa báo cáo tốt hơn, không phải kém hơn.

## 14. Debrief và chuyển phát hiện thành cải tiến

### 14.1. Debrief theo cấu trúc

1. **What was expected?** Mục tiêu và acceptance criteria.
2. **What happened?** Timeline và hành vi quan sát.
3. **Why did it happen?** Tooling, process, dependency, role, assumption.
4. **What worked?** Control, decision, communication, fallback.
5. **What was unsafe or unclear?** Stop, authority, data, blast radius.
6. **What changes?** Action, owner, due date, acceptance criteria.
7. **How to retest?** Scenario và bằng chứng cần thu.

### 14.2. Finding record

| Trường | Nội dung |
| --- | --- |
| Finding ID | Mã duy nhất |
| Exercise/scenario | Buổi và nhánh liên quan |
| Expected | Kết quả dự kiến |
| Observed | Hành vi/kết quả thực tế |
| Evidence | Timestamp, metric, record, note |
| Risk | Impact nếu xảy ra thật |
| Category | People/role, process, tooling, data, security, resilience |
| Severity | Critical/High/Medium/Low theo policy |
| Owner | Vai trò chịu trách nhiệm |
| Due date | Mốc hoàn thành |
| Acceptance criteria | Cách chứng minh đã sửa |
| Retest | Scenario và kết quả xác nhận |

### 14.3. Blameless debrief

Ghi “runbook không nêu owner backup nên nhóm không thể escalation” thay vì “người trực không biết gọi ai”. Ghi “automation retry tạo page trùng khi ACK bị mất” thay vì “operator bấm nút hai lần”. Mục tiêu là hiểu điều kiện tạo ra hành vi và cải thiện guardrail.

### 14.4. Đóng finding

Finding chỉ đóng khi:
- Có thay đổi cụ thể.
- Owner cung cấp evidence.
- Acceptance criteria đạt.
- Retest phù hợp đã hoàn thành.
- Residual risk được chấp thuận đúng authority.
- Tài liệu, tool và training liên quan được cập nhật.

## 15. Ví dụ tích hợp: major incident payment và automation suy giảm

Tình huống giả định.

### 15.1. Mục tiêu

- IC xác định đúng severity và command roles.
- Event alert tạo một incident record.
- Paging tới on-call và có ACK.
- Khi collaboration API lỗi, nhóm chuyển sang kênh dự phòng.
- Duplicate event không tạo page/action trùng.
- Khi provider phục hồi, event và manual action được reconcile.

### 15.2. Tabletop trước

Facilitator cung cấp:
- Alert timeout payment confirmation.
- Một số giao dịch pending.
- Business Owner không ACK.
- Chat nội bộ unavailable.

Nhóm phải xác định authority, fallback, customer guidance và decision log. Không thao tác trên hệ thống.

### 15.3. Simulation tiếp theo

Trong test tenant:
- Phát synthetic alert.
- Xác nhận incident record và correlation ID.
- Gửi page tới mock provider.
- Tạo duplicate event.
- Kiểm tra deduplication.
- Giao action và xác nhận ACK.
- Chạy recovery checklist.

### 15.4. Controlled fault injection cuối

Trong staging được phê duyệt:
- Làm collaboration mock API trả timeout.
- Xác nhận fallback được kích hoạt.
- Consumer nhận duplicate event sau timeout.
- Kiểm tra incident record không nhân đôi.
- Khôi phục mock provider.
- Drain backlog và reconcile manual actions.
- Xác nhận event-to-action latency và audit.

### 15.5. Kết luận hợp lệ

Có thể kết luận:
> Tabletop xác nhận command team đã xác định được fallback và decision authority trong scenario. Simulation xác nhận alert-to-incident-to-page hoạt động trong test tenant. Fault injection staging xác nhận collaboration timeout không làm mất incident record và duplicate event không tạo action trùng trong phạm vi test. Chưa có bằng chứng về hành vi của provider production hoặc mọi failure mode khác.

Không được kết luận “incident response production đã được chứng minh hoàn toàn”.

## 16. Mẫu exercise plan

~~~yaml
exercise:
  id: "EX-INC-2026-04"
  title: "Payment incident and collaboration fallback"
  type:
    - tabletop
    - simulation
    - controlled_fault_injection
  objective:
    - "Verify incident command and decision authority"
    - "Verify alert-to-incident-to-page workflow"
    - "Verify fallback and duplicate-event handling"
  scope:
    environment: "approved-staging"
    services:
      - "payment-test"
      - "incident-tool-test"
      - "collaboration-mock"
    excluded:
      - "production customer traffic"
      - "real payment provider"
  roles:
    sponsor: "Incident Program Owner"
    director: "Exercise Director"
    facilitator: "Exercise Controller"
    safety_officer: "Independent Safety Officer"
    technical_operator: "Integration Test Owner"
    observer: "Reliability Observer"
  safety:
    test_data_only: true
    production_side_effects: false
    stop_conditions:
      - "Unexpected production traffic"
      - "Loss of telemetry or control"
      - "Out-of-scope side effect"
    rollback_plan: "Restore staging dependency and reconcile test events"
  acceptance:
    - "One incident per correlation scope"
    - "Critical page delivered and acknowledged in test"
    - "Duplicate event creates no duplicate business action"
    - "Fallback is activated and manual actions reconciled"
  approval:
    status: "pending"
    approver_role: "Authorized Exercise Sponsor"
  results:
    status: "not_run"
    findings: []
~~~

Các tên và giá trị chỉ là ví dụ; phải thay bằng môi trường, authority và threshold đã được phê duyệt.

## 17. Runbook cho facilitator/controller

~~~markdown
# Incident response exercise controller runbook

## A. Authorization
- Exercise ID:
- Sponsor / authority:
- Exercise Director:
- Safety Officer:
- Date / window UTC:
- Exercise type:
- Approved environment and scope:
- Excluded systems/data:
- Stop/rollback owner:

## B. Objectives and success criteria
- Objective 1:
- Objective 2:
- Objective 3:
- Acceptance criteria:
- Critical safety violations:

## C. Participants
- IC / Deputy:
- Technical Leads:
- Business Owner:
- Security:
- Communications:
- Scribe:
- Operators / observers:

## D. Scenario and injects
| Time UTC | Inject | Delivery method | Expected decision/action | Observer |
| --- | --- | --- | --- | --- |

## E. Safety checks
- Environment verified:
- Test data confirmed:
- Permissions reviewed:
- Notifications isolated:
- Telemetry available:
- Kill/stop tested:
- Rollback/reset tested:
- Real incident conflict check:

## F. Execution log
| Time UTC | Event/inject | Participant response | Evidence | Safety status |
| --- | --- | --- | --- | --- |

## G. Closeout
- Inject disabled:
- Environment restored:
- Backlog/state reconciled:
- No out-of-scope side effects:
- Findings and owners:
- Debrief scheduled:
- Report approver:
- Retest plan:
~~~

## 18. Các anti-patterns thường gặp

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi buổi thảo luận là simulation | Nhầm bằng chứng và mức độ chân thực | Ghi rõ hình thức, môi trường và giới hạn |
| Chọn fault injection vì “thực tế hơn” | Tăng rủi ro không cần thiết | Bắt đầu từ câu hỏi readiness |
| Không có acceptance criteria | Không biết exercise thành công hay không | Định nghĩa trước |
| Scenario tiết lộ root cause | Người tham gia chỉ làm theo đáp án | Cung cấp facts ban đầu và inject theo thời gian |
| Facilitator gợi ý nhánh đúng | Mất tính độc lập | Prompt trung lập và observer |
| Dùng production mà không có stop control | Có thể tạo incident thật | Lab/staging hoặc approved production plan |
| Không thông báo monitoring/on-call | Exercise bị nhầm thành incident | Dùng test marker và coordination |
| Chỉ đo thời gian | Nhanh nhưng sai vẫn được coi là tốt | Đo correctness, safety và evidence |
| Dừng inject nhưng không reconcile | Test để lại backlog/side effect | Recovery owner và closeout checklist |
| Không có quyền dừng độc lập | Áp lực hoàn thành lấn át an toàn | Safety Officer có quyền stop |
| Ghi finding không có owner | Không có cải tiến | Action owner, due date, acceptance |
| Tuyên bố production-ready từ staging | Kết luận vượt bằng chứng | Ghi rõ environment và coverage |

## 19. Checklist lựa chọn và tổ chức diễn tập

**Trước khi chọn hình thức**
- [ ] Mục tiêu readiness cụ thể.
- [ ] Bằng chứng cần thu được xác định.
- [ ] Tabletop, simulation hay fault injection phù hợp câu hỏi.
- [ ] Rủi ro và blast radius đã đánh giá.
- [ ] Acceptance criteria được viết trước.

**Trước khi thực hiện**
- [ ] Sponsor/authority phê duyệt.
- [ ] Facilitator, observer và safety officer được chỉ định.
- [ ] Environment, data, identity và scope đã xác minh.
- [ ] Stop/rollback/reset plan được kiểm tra.
- [ ] Monitoring, on-call và stakeholder được thông báo.
- [ ] Scenario, inject và timeline sẵn sàng.

**Trong diễn tập**
- [ ] Không gợi ý đáp án.
- [ ] Ghi timestamp, decision, action và evidence.
- [ ] Theo dõi safety boundary liên tục.
- [ ] Dừng ngay khi stop condition xuất hiện.
- [ ] Phân biệt exercise action với incident thật.

**Sau diễn tập**
- [ ] Inject được tắt.
- [ ] Environment được khôi phục.
- [ ] Backlog và side effect được reconcile.
- [ ] Debrief không đổ lỗi.
- [ ] Findings có owner/deadline/acceptance criteria.
- [ ] Retest và report có scope/limitation.
- [ ] Runbook/training được cập nhật.

## 20. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Chọn hình thức

Mục tiêu là kiểm tra Business Owner có biết quyết định tạm dừng retry giao dịch pending hay không.

**Đáp án gợi ý:** Tabletop là bước đầu phù hợp vì trọng tâm là authority, facts, options và communication. Simulation có thể bổ sung nếu cần kiểm tra decision workflow trong incident tool. Không cần fault injection.

### Bài tập 2 — Runbook có dùng được không?

Mục tiêu là xác nhận người trực mới có thể tìm dashboard, chạy query read-only và chọn nhánh triage.

**Đáp án gợi ý:** Simulation trong staging hoặc sandbox. Dùng test account, synthetic data, acceptance criteria và observer. Tabletop không chứng minh quyền và command hoạt động.

### Bài tập 3 — Broker outage

Mục tiêu là xác nhận critical event không bị mất khi broker tạm unavailable.

**Đáp án gợi ý:** Controlled fault injection trong môi trường cô lập. Đặt hypothesis, durability expectations, timeout, fallback, stop condition và reconciliation. Không tắt broker production để thử nếu chưa có authority và safety plan riêng.

### Bài tập 4 — Hai nhóm cùng hiểu nhầm quyền

IC nghĩ Technical Lead được phê duyệt rollback; Technical Lead cho rằng Business Owner phải chốt.

**Đáp án gợi ý:** Tabletop để làm rõ delegation và decision path. Cập nhật authority matrix và runbook trước khi simulation kiểm tra workflow.

### Bài tập 5 — Fault injection gây side effect

Trong staging exercise, synthetic event gửi nhầm notification tới email thật.

**Đáp án gợi ý:** Dừng inject, cô lập notification connector, thông báo safety controller và owner, xác định recipients/impact, thu thập evidence, cleanup theo policy. Sửa test isolation rồi retest. Không tiếp tục chỉ vì staging được cho là an toàn.

### Bài tập 6 — Dashboard xanh nhưng user journey lỗi

Trong simulation, service health dashboard xanh nhưng synthetic checkout fail.

**Đáp án gợi ý:** Acceptance criteria cần cả technical signals và business/user journey. Ghi finding về observability và không tuyên bố recovery.

### Bài tập 7 — Người tham gia không biết mình đang diễn tập

Một responder nhận page thật từ test.

**Đáp án gợi ý:** Dừng phần liên quan, xác minh có incident thật hay không, sử dụng exercise marker và thông báo monitoring/on-call trước khi tiếp tục. Không phát page production nếu không được duyệt.

### Bài tập 8 — Staging khác production

Simulation PASS nhưng staging dùng identity provider và network khác production.

**Đáp án gợi ý:** Kết luận chỉ áp dụng cho staging. Ghi dependency chưa kiểm chứng; cân nhắc contract test, configuration parity review hoặc một exercise có scope khác được phê duyệt. Không tự động nâng kết quả thành production PASS.

### Bài tập 9 — Không có stop condition

Team muốn inject network partition nhưng không xác định cách phục hồi khi controller mất kết nối.

**Đáp án gợi ý:** Không bắt đầu. Bổ sung out-of-band control, watchdog/lease hoặc cơ chế tự hết hạn đã thử, stop owner và recovery path. Nếu không thể dừng an toàn, chọn simulation.

### Bài tập 10 — Exercise hoàn thành nhưng finding không đóng

Tabletop phát hiện thiếu backup IC; action được tạo nhưng chưa retest.

**Đáp án gợi ý:** Finding vẫn mở. Cập nhật role/delegate, runbook và contact; chạy tabletop lại để xác nhận người tham gia tìm đúng backup và kích hoạt đúng escalation.

### Diễn tập tổng hợp 45 phút

- **Phút 0–5:** Facilitator công bố mục tiêu, scope, safety và role.
- **Phút 5–15:** Tabletop: alert tăng, impact lan, IC xác định severity và authority.
- **Phút 15–25:** Simulation: tạo incident test record, page mock on-call, giao action và xác nhận ACK.
- **Phút 25–35:** Controlled fault injection staging: collaboration mock API timeout và event duplicate.
- **Phút 35–40:** Khôi phục dependency, reconcile event/action và xác nhận source of truth.
- **Phút 40–45:** Debrief, finding, owner và retest plan.

Chỉ chạy phần fault injection nếu approval, environment và safety gate đã PASS. Nếu chưa, dùng inject giả lập trong simulation và ghi rõ không có fault thực được tạo.

## 21. Đo lường readiness theo chu kỳ

Một chương trình diễn tập nên theo dõi:
- Tỷ lệ critical service có exercise plan và owner.
- Tỷ lệ runbook critical đã được người độc lập kiểm chứng.
- Tỷ lệ exercise đạt acceptance criteria theo từng hình thức.
- Decision latency và critical role ACK trong tabletop.
- Task completion, wrong branch và access failure trong simulation.
- Time to detect/contain/recover và blast-radius control trong fault injection.
- Số finding critical/high còn mở.
- Tỷ lệ action hoàn thành và được retest.
- Tỷ lệ exercise bị dừng vì safety condition và nguyên nhân.
- Coverage của dependency, provider và fallback path.

Không gộp tất cả thành một readiness score duy nhất. Một service có tabletop tốt nhưng chưa test integration phải được ghi nhận đúng mức. Một exercise bị stop vì safety controller phát hiện nguy cơ có thể là kết quả tích cực về governance.

## 22. Ghi nhớ

Tabletop kiểm tra con người, quyết định, vai trò và phối hợp. Simulation kiểm tra người và quy trình có thể thực hiện task trong môi trường mô phỏng hay không. Controlled fault injection kiểm tra hệ thống và đội ứng phó trước một lỗi được tạo có chủ đích, trong phạm vi và điều kiện an toàn đã phê duyệt. Chọn hình thức theo câu hỏi cần trả lời, không theo độ phức tạp hoặc vẻ chân thực.

Mỗi exercise cần objective, hypothesis khi phù hợp, scenario, acceptance criteria, owner, facilitator, observer và safety authority. Fault injection cần baseline, blast-radius limit, telemetry, stop condition, rollback/restore và reconciliation. Không để exercise gửi thông báo hoặc tạo side effect thật ngoài scope. Debrief phải tập trung vào điều kiện hệ thống, công cụ, quy trình và quyền hạn; findings phải có owner, deadline, evidence và retest.

**Diễn tập tốt không phải là buổi tập mà mọi thứ đều diễn ra suôn sẻ. Đó là buổi tập tạo ra bằng chứng đáng tin, phát hiện khoảng trống trước khi incident thật xảy ra và giúp tổ chức sửa được những khoảng trống đó một cách an toàn.**

