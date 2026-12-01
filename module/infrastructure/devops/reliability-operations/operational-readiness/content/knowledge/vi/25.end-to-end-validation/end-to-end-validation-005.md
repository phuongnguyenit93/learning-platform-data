# Mô phỏng lỗi có giới hạn phạm vi và điều kiện dừng an toàn

Một dịch vụ có thể vượt qua kiểm thử chức năng, tải và triển khai nhưng vẫn thất bại khi một dependency chậm, một node mất kết nối hoặc một vùng hạ tầng không còn khả dụng. Tài liệu kiến trúc thường mô tả cơ chế retry, failover, circuit breaker và autoscaling; tuy nhiên, chỉ đọc cấu hình không chứng minh các cơ chế đó hoạt động đúng trong điều kiện thực tế. Mô phỏng lỗi có kiểm soát giúp nhóm kiểm tra cách hệ thống và người vận hành phản ứng khi một giả định về độ tin cậy bị phá vỡ.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, mô phỏng lỗi phải được thiết kế như một thí nghiệm có giả thuyết, phạm vi, giới hạn tác động, quan sát và điều kiện dừng rõ ràng. Nhóm cần biết chính xác lỗi nào sẽ được tạo, trên tài nguyên nào, trong bao lâu, metric nào chứng minh hệ thống vẫn ở trạng thái an toàn và ai có quyền dừng ngay lập tức. Kết quả phải giúp xác nhận hoặc bác bỏ một giả thuyết về khả năng chịu lỗi, đồng thời tạo action item khi phát hiện khoảng trống.

## Phân biệt mô phỏng lỗi, fault injection và chaos engineering

Các thuật ngữ có liên quan nhưng không hoàn toàn đồng nghĩa:

- **Fault simulation:** tạo một tình huống lỗi có chủ đích để quan sát cách hệ thống xử lý. Tình huống có thể được mô phỏng ở tabletop, test harness hoặc môi trường kỹ thuật.
- **Fault injection:** chủ động đưa một lỗi cụ thể vào một thành phần hoặc đường đi, chẳng hạn tăng network latency, dừng một pod hoặc làm một dependency trả lỗi.
- **Chaos engineering:** phương pháp thực nghiệm có hệ thống để kiểm tra các giả định về hành vi của hệ thống phân tán trong điều kiện nhiễu hoặc lỗi. Phương pháp bắt đầu từ trạng thái ổn định, đặt giả thuyết, chạy thí nghiệm có kiểm soát và dùng kết quả để cải thiện khả năng phục hồi.
- **Resilience testing:** nhóm hoạt động kiểm tra khả năng duy trì chức năng, chịu lỗi, phục hồi và vận hành khi có thành phần suy giảm hoặc mất.

Fault injection là một kỹ thuật có thể dùng trong chaos engineering. Một bài mô phỏng lỗi đơn lẻ không tự động trở thành chương trình chaos engineering nếu không có giả thuyết, kiểm soát rủi ro, đo lường và học hỏi.

### Các lớp mô phỏng

| Lớp | Cách mô phỏng | Điều có thể kiểm tra |
|---|---|---|
| Tabletop | Đưa tình huống giả định cho người tham gia, không thay đổi hệ thống | Quyết định, vai trò, escalation và communication |
| Application/test harness | Dùng mock, proxy hoặc test double để tạo lỗi | Retry, timeout, circuit breaker và xử lý response |
| Component/environment | Dừng process, pod hoặc node trong môi trường cô lập | Restart, rescheduling, health check và recovery |
| Network/dependency | Tạo latency, packet loss, timeout hoặc lỗi DNS có giới hạn | Timeout budget, retry storm, failover và dependency isolation |
| Data/storage | Làm chậm I/O hoặc mô phỏng lỗi đọc/ghi trên dữ liệu thử | Queueing, backpressure, consistency và recovery |
| Platform/region | Mô phỏng mất zone hoặc một phần capacity | Redundancy, traffic shifting và DR decision |
| Operational process | Mô phỏng không có người nhận page, thiếu quyền hoặc tool outage | On-call, runbook, escalation và continuity |

Không phải mọi lớp đều phù hợp với production. Bắt đầu ở lớp có mức tác động thấp nhất đủ để kiểm tra giả thuyết. Chỉ tăng độ thực tế khi nhóm đã hiểu phạm vi, có guardrails và chứng minh được khả năng dừng/khôi phục.

## Bắt đầu bằng giả thuyết có thể kiểm chứng

Một thí nghiệm cần trả lời một câu hỏi cụ thể. Tránh mục tiêu chung như “kiểm tra hệ thống có chịu lỗi không”. Giả thuyết nên mô tả trạng thái ổn định, lỗi được tạo, hành vi mong đợi và tiêu chí thành công.

Ví dụ:

> Khi một pod của orders-api bị dừng trong lúc traffic bình thường, Kubernetes sẽ tạo pod thay thế trong thời gian mục tiêu; request success rate và p95 latency vẫn nằm trong guardrails; không có đơn hàng bị mất hoặc ghi nhận trùng.

Giả thuyết này có thể kiểm chứng bằng trạng thái pod, thời gian phục hồi, SLI API và business transaction. Nếu pod được tạo lại nhưng request thất bại kéo dài hoặc đơn hàng bị duplicate, thí nghiệm không đạt.

### Xác định steady state

Steady state là trạng thái bình thường mà nhóm muốn hệ thống duy trì trước, trong và sau thí nghiệm. Không chỉ dùng CPU hoặc trạng thái process; nên ưu tiên các chỉ số phản ánh hành vi mà người dùng và nghiệp vụ cảm nhận.

Ví dụ steady state cho một API:

- Tỷ lệ request thành công trong ngưỡng SLO.
- p95/p99 latency trong giới hạn đã xác định.
- Tỷ lệ hoàn tất giao dịch nghiệp vụ không suy giảm.
- Queue backlog và oldest message age ổn định.
- Database replication lag và connection pool trong giới hạn.
- Không có tăng đột biến duplicate, timeout hoặc retry.
- Error budget burn rate không vượt ngưỡng cảnh báo.

Định nghĩa baseline và cửa sổ quan sát trước khi inject lỗi. Nếu hệ thống đã không ổn định trước thí nghiệm, kết quả sẽ khó diễn giải và có thể làm tăng impact. Không bắt đầu chỉ vì một dashboard đang hiển thị màu xanh; cần xác nhận đủ metric, không có incident đang mở và dependency ở trạng thái phù hợp.

### Viết giả thuyết và tiêu chí thành công

Một giả thuyết nên có:

1. **Context:** service, environment, dependency và trạng thái tải.
2. **Steady state:** metric hoặc business outcome phải được duy trì.
3. **Injected fault:** lỗi nào sẽ được tạo và ở đâu.
4. **Expected behavior:** cơ chế nào phải phản ứng.
5. **Success criteria:** ngưỡng, thời gian và bằng chứng.
6. **Failure criteria:** điều gì chứng minh giả thuyết sai.
7. **Safety condition:** điều gì buộc phải dừng.

Ví dụ khác:

| Thành phần | Giả thuyết |
|---|---|
| Cache | Khi cache node không phản hồi, API vẫn phục vụ request trong giới hạn latency nhờ fallback; database không bị quá tải |
| Payment provider | Khi provider timeout, client retry có giới hạn, circuit breaker mở và không tạo payment duplicate |
| Message broker | Khi một broker replica mất kết nối, producer/consumer tiếp tục theo semantics đã định nghĩa và backlog phục hồi trong thời gian mục tiêu |
| DNS | Khi một resolver không khả dụng, workload chuyển sang resolver dự phòng mà không gây lỗi diện rộng |
| Node pool | Khi một node bị loại khỏi pool, workload được reschedule mà capacity và queue age vẫn trong giới hạn |
| On-call | Khi primary không ACK, secondary và escalation route nhận page trong thời gian đã cam kết |

## Thiết kế phạm vi và giới hạn blast radius

Blast radius là phạm vi tối đa có thể bị ảnh hưởng nếu thí nghiệm diễn ra không như dự kiến. Phạm vi phải được giới hạn bằng target cụ thể, không dựa vào mô tả chung như “một vài instance”.

Trước khi chạy, xác định:

- Service, component và dependency liên quan.
- Environment, account/project, cluster, namespace, region và zone.
- Resource ID, workload label hoặc selector chính xác.
- Tenant, user cohort hoặc phần trăm traffic có thể bị tác động.
- Loại request, dữ liệu và transaction nằm trong phạm vi.
- Số instance tối đa bị tác động đồng thời.
- Thời lượng inject và thời điểm tự động kết thúc.
- Những thành phần được loại trừ khỏi thí nghiệm.
- Đường đi của traffic và dependency dùng chung.

### Giới hạn theo nhiều chiều

| Chiều giới hạn | Cách kiểm soát | Ví dụ |
|---|---|---|
| Môi trường | Chỉ cho phép environment được duyệt | Staging trước production |
| Tài nguyên | Selector theo ID/label cụ thể, tránh wildcard | Một pod canary trong namespace orders |
| Số lượng | Giới hạn instance hoặc node đồng thời | Tối đa một node mỗi zone |
| Traffic | Giới hạn cohort hoặc phần trăm request | 1–5% traffic nội bộ |
| Thời gian | TTL và timeout tự động | Inject tối đa 2 phút |
| Loại lỗi | Chỉ một fault type trong một thử nghiệm ban đầu | Network latency, chưa kết hợp packet loss |
| Dữ liệu | Chỉ dùng dữ liệu thử hoặc thao tác không phá hủy | Không xóa volume chứa dữ liệu production |
| Quyền | Principal riêng, scope nhỏ và thời hạn ngắn | Experiment runner chỉ tác động một namespace |

Các tỷ lệ và thời lượng trong ví dụ không phải mặc định an toàn cho mọi hệ thống. Mức phù hợp phụ thuộc traffic, redundancy, dependency, SLO và khả năng phục hồi. Một lỗi chỉ tác động một pod vẫn có thể gây outage nếu pod đó giữ state duy nhất hoặc nhận toàn bộ traffic.

### Mở rộng phạm vi theo từng cấp

Một cách tiếp cận thận trọng:

1. Kiểm thử logic lỗi bằng mock hoặc test harness.
2. Chạy trong sandbox/lab.
3. Chạy trên staging có topology và dependency tương đương.
4. Chạy canary trên một resource hoặc cohort production nhỏ nếu được phê duyệt.
5. Mở rộng có điều kiện sau khi từng cấp đạt tiêu chí.

Không tăng phạm vi chỉ vì thí nghiệm đầu tiên không gây lỗi. Có thể thí nghiệm không kích hoạt đúng failure mode hoặc metric chưa đủ nhạy. Trước mỗi lần mở rộng, kiểm tra lại giả thuyết, baseline, dependency và trạng thái production.

## Phân loại lỗi có thể mô phỏng

Chọn fault type theo rủi ro thực tế và giả định cần kiểm chứng.

### Process và workload failure

- Dừng một process hoặc container.
- Kill một pod để kiểm tra rescheduling.
- Làm readiness probe fail trong thời gian giới hạn.
- Tạo restart hoặc crash có kiểm soát trên workload thử.
- Làm worker ngừng nhận job mới nhưng hoàn tất job đang xử lý.

Kiểm tra restart policy, replica redundancy, graceful shutdown, readiness, queue redelivery và duplicate handling. Không force kill stateful process nếu chưa hiểu nguy cơ corruption.

### Network fault

- Tăng latency giữa hai thành phần.
- Tạo packet loss hoặc giới hạn bandwidth.
- Tạm thời từ chối kết nối đến một dependency.
- Mô phỏng DNS lookup chậm hoặc resolver không phản hồi.
- Tạo connection reset hoặc timeout.

Kiểm tra timeout budget, retry policy, connection pool, circuit breaker, fallback và khả năng tránh retry storm. Network fault có thể ảnh hưởng nhiều service nếu áp dụng ở node hoặc subnet dùng chung; phải xác định đúng điểm inject.

### Dependency failure

- Mock một provider trả HTTP 5xx hoặc timeout.
- Làm cache không khả dụng.
- Mô phỏng broker chậm hoặc từ chối publish.
- Làm một replica database không thể nhận connection.
- Giả lập API bên ngoài trả response không hợp lệ.

Kiểm tra bulkhead, fallback, queue buffering, idempotency, dead-letter handling và cách phục hồi khi dependency hoạt động trở lại. Không tạo giao dịch thật với bên ngoài nếu chưa có cơ chế sandbox hoặc approval phù hợp.

### Resource pressure

- Giới hạn CPU hoặc memory trong container thử.
- Làm disk I/O chậm hoặc tăng latency storage.
- Giới hạn connection hoặc file descriptor trong test environment.
- Tạo queue backlog có kiểm soát.
- Giảm capacity của một node pool trong giới hạn.

Kiểm tra autoscaling, backpressure, admission control, load shedding và capacity headroom. Không cố tình lấp đầy disk hoặc memory của host dùng chung nếu không có cách giới hạn và dừng đáng tin cậy.

### Platform và availability zone

- Làm một node hoặc replica không khả dụng.
- Mô phỏng một zone không nhận traffic.
- Kiểm tra chuyển traffic đến vùng dự phòng.
- Mô phỏng control-plane API chậm trong lab.
- Kiểm tra service khi observability hoặc deployment tool tạm thời không khả dụng.

Các thí nghiệm cấp region/zone có blast radius lớn và thường cần change approval, business coordination, incident commander và kế hoạch phục hồi riêng. Không dùng production như môi trường thử nghiệm đầu tiên cho một kịch bản chưa được diễn tập.

### Human và operational failure

Không phải mọi lỗi cần inject vào hệ thống kỹ thuật. Có thể mô phỏng:

- Primary on-call không ACK.
- Người trực không có quyền cần thiết.
- Dashboard hoặc runbook link không truy cập được.
- Deployment approval bị chậm hoặc không có người phê duyệt.
- Vendor support không phản hồi trong thời gian dự kiến.
- Kênh liên lạc chính bị outage.
- Handover giữa ca trực thiếu thông tin.

Các bài này kiểm tra ownership, escalation, continuity và khả năng ra quyết định khi công cụ hoặc con người không sẵn sàng.

## Guardrails và điều kiện dừng an toàn

Guardrails là giới hạn mà thí nghiệm phải tôn trọng. Stop conditions là điều kiện buộc phải ngừng inject hoặc bắt đầu phục hồi. Cả hai phải được xác định trước, có metric, nguồn dữ liệu, ngưỡng và người có quyền kích hoạt.

### Guardrails nên bao gồm

- Error rate, latency và business completion.
- SLO burn rate và error budget.
- Queue backlog, oldest message age và retry rate.
- Database connection, replication lag và storage health.
- CPU, memory, disk, network và capacity headroom.
- Số replica/node healthy và quorum.
- Số tenant hoặc phần trăm traffic bị ảnh hưởng.
- Thời lượng inject tối đa.
- Giới hạn số lỗi hoặc số lần retry.
- Không có thay đổi production khác đang diễn ra trong cùng failure domain.

### Ví dụ stop conditions

| Điều kiện | Hành động |
|---|---|
| Error rate vượt ngưỡng đã duyệt trong cửa sổ quan sát | Dừng inject và phục hồi traffic/workload |
| p95/p99 latency vượt SLO hoặc ngưỡng guardrail | Ngắt thí nghiệm, kiểm tra dependency |
| Business transaction thất bại hoặc có dấu hiệu duplicate/loss | Dừng ngay, bảo toàn evidence và gọi service owner |
| Queue age hoặc replication lag vượt giới hạn | Ngừng tạo tải/lỗi, đánh giá data safety |
| Healthy replica giảm dưới redundancy floor | Dừng fault injection |
| Một tenant ngoài cohort bị ảnh hưởng | Abort và xử lý như incident |
| Không thu được metric hoặc mất liên lạc với observer | Dừng thí nghiệm vì không còn khả năng kiểm soát |
| Inject vượt TTL hoặc cleanup không xác nhận hoàn tất | Kích hoạt kill switch và escalation |
| Xuất hiện incident production không liên quan | Hủy hoặc dừng bài tập theo policy |

Ngưỡng phải được service owner và người chịu trách nhiệm reliability phê duyệt dựa trên SLO và baseline. Không lấy các con số minh họa từ bài viết làm ngưỡng áp dụng trực tiếp.

### Cửa sổ quan sát và thời gian phục hồi

Mỗi experiment cần có:

- Baseline window trước khi inject.
- Injection duration.
- Observation window trong lúc lỗi diễn ra.
- Recovery window sau khi dừng inject.
- Thời gian tối đa để xác nhận steady state trở lại.

Không kết luận thành công ngay khi fault đã được tắt. Hệ thống có thể cần thời gian drain queue, hoàn tất retry, đồng bộ dữ liệu hoặc tái lập redundancy. Xác minh cả trạng thái sau phục hồi.

## Kill switch, cleanup và khả năng phục hồi

Thí nghiệm phải có cách dừng rõ ràng và có thể thực hiện ngay cả khi automation gặp lỗi. Không dựa vào một script duy nhất nếu chính script đó có thể mất kết nối hoặc bị ảnh hưởng bởi fault đang thử.

### Kill switch

Kill switch có thể là:

- Nút abort trong experiment controller.
- Lệnh disable experiment hoặc thu hồi fault rule.
- TTL tự động làm hết hiệu lực injection.
- Feature flag hoặc policy chặn experiment runner.
- Quy trình thủ công độc lập do operator có quyền thực hiện.

Kill switch phải được thử trước khi chạy thí nghiệm có tác động. Người điều phối và observer phải biết cách kích hoạt; quyền phải tồn tại và được kiểm tra trước khi bắt đầu.

### Cleanup

Sau khi inject dừng, xác minh:

- Fault rule, network policy hoặc chaos resource đã bị gỡ.
- Pod/node/process đã trở lại trạng thái mong muốn.
- Traffic route, feature flag và dependency configuration đã phục hồi.
- Queue backlog, retry và replication lag trở lại ngưỡng.
- Experiment runner không còn quyền hoặc session tạm thời.
- Không còn resource tạm, job hoặc scheduled action có thể tiếp tục inject.
- Alert silence/maintenance window được gỡ đúng lúc.
- Hệ thống đạt steady state trong recovery window.

Cleanup phải idempotent và có thể chạy lại an toàn. Nếu cleanup thất bại, không đóng experiment; chuyển sang incident hoặc recovery runbook phù hợp.

### Phân biệt abort và rollback

Abort dừng thí nghiệm và ngăn tạo thêm lỗi. Rollback đưa thay đổi hoặc cấu hình về trạng thái trước nếu có thể. Hai hành động có thể khác nhau: dừng network delay không tự động hoàn nguyên một deployment đã xảy ra trong lúc thử. Experiment plan cần chỉ rõ cả hai.

Không giả định mọi fault đều có thể đảo ngược. Nếu mô phỏng làm phát sinh side effect như message đã gửi, transaction đã commit hoặc credential đã rotate, cần có compensation/reconciliation plan.

## Quan sát hệ thống trong suốt thí nghiệm

Thí nghiệm không có telemetry đáng tin cậy sẽ không chứng minh được điều gì. Trước khi inject, xác nhận dashboard, logs, traces và alert hoạt động; observer có thể truy cập; timestamp đồng bộ; metric có độ phân giải phù hợp với thời lượng fault.

### Kết hợp ba loại telemetry

- **Metrics:** cho biết mức độ và xu hướng ảnh hưởng, như request rate, error rate, latency, saturation, queue age và replica health.
- **Logs:** cung cấp chi tiết lỗi, retry, timeout, restart, failover và cleanup.
- **Traces:** cho thấy request đi qua dependency nào, thời gian chờ ở đâu và lỗi lan truyền thế nào.

Thêm business signals khi cần: số đơn hoàn tất, payment success, dữ liệu ghi nhận, số giao dịch duplicate hoặc thời gian xử lý workflow.

### Quan sát từ bên ngoài service

Đừng chỉ dựa vào metric nội bộ của thành phần đang được thử. Một pod có thể báo Ready trong khi người dùng không thể hoàn tất giao dịch. Dùng synthetic transaction hoặc canary request từ góc nhìn client, kết hợp business outcome và dependency telemetry.

### Ghi timestamp và timeline

Lưu các mốc:

- Experiment approved và start.
- Baseline capture.
- Fault injection started.
- Metric/alert threshold reached.
- Abort/stop requested.
- Fault removed và cleanup completed.
- Service steady state restored.
- Experiment closed.

Timeline giúp tính thời gian phát hiện, phản ứng, phục hồi và phân tích sự kiện. Đồng bộ clock giữa experiment controller, monitoring và incident tool để tránh sai lệch.

## Phê duyệt và điều kiện sẵn sàng trước khi chạy

Thí nghiệm có tác động production cần được xem như một change có rủi ro. Mức phê duyệt phụ thuộc phạm vi và loại fault.

Trước khi bắt đầu, xác nhận:

- Hypothesis, steady state và success criteria được ghi.
- Target selector và blast radius đã được review độc lập.
- Service owner, experiment owner và approver đã xác nhận.
- Incident commander hoặc operations lead biết thời gian thực hiện nếu impact có thể đáng kể.
- Không có incident hoặc maintenance xung đột trong cùng failure domain.
- Dashboard, alert, logs và observer sẵn sàng.
- Guardrails, stop conditions và kill switch đã được thử.
- Cleanup/rollback/recovery procedure có thể thực hiện.
- Quyền của experiment runner giới hạn đúng resource và có thời hạn.
- Business owner và support được thông báo khi cần.
- Có kênh liên lạc dự phòng và người có quyền dừng.
- Có plan xử lý nếu fault lan ra ngoài phạm vi.

### Quyền và separation of duties

Experiment runner nên dùng principal riêng, chỉ được inject loại lỗi đã phê duyệt lên resource được chọn. Không cấp quyền cluster-admin hoặc quyền quản trị toàn cloud nếu experiment chỉ cần thao tác một namespace hoặc một service.

Với thí nghiệm rủi ro cao, tách vai trò:

- Experiment owner thiết kế giả thuyết và chịu trách nhiệm kết quả.
- Approver đánh giá phạm vi và rủi ro.
- Operator thực thi hoặc giám sát công cụ.
- Observer theo dõi metric và ghi timeline.
- Abort authority có quyền dừng mà không cần chờ người viết experiment.

Một người có thể giữ nhiều vai trò trong bài tập nhỏ, nhưng quyền dừng phải luôn rõ và không bị chặn bởi quy trình phê duyệt kéo dài.

## Chọn công cụ và điểm inject

Công cụ phải phù hợp với môi trường và loại lỗi. Có thể dùng test harness, proxy, service mesh, orchestrator hoặc nền tảng chaos chuyên dụng. Một số hệ sinh thái có công cụ như Chaos Mesh, LitmusChaos hoặc AWS Fault Injection Service; việc chọn công cụ cần dựa trên khả năng giới hạn target, audit, TTL, cleanup, RBAC và tích hợp observability.

Đánh giá công cụ theo:

- Có thể giới hạn chính xác namespace, workload, tag hoặc resource ID không?
- Có hỗ trợ thời gian sống (TTL) và tự động cleanup không?
- Có kill switch độc lập và trạng thái experiment rõ không?
- Có audit trail cho người tạo, approver và operator không?
- Có thể giới hạn quyền theo loại fault và resource không?
- Có dry-run hoặc preview target trước khi inject không?
- Có hỗ trợ lịch, concurrency limit và chống chạy trùng không?
- Có tích hợp metric/alert để abort theo điều kiện không?
- Khi control plane của công cụ lỗi, fault có thể tiếp tục tồn tại không?

Điểm inject cần nằm đúng ranh giới mà giả thuyết muốn kiểm tra. Nếu muốn kiểm tra timeout giữa API và payment provider, inject ở proxy hoặc test endpoint của dependency có thể chính xác hơn việc làm lỗi toàn node chứa nhiều workload khác.

Không chạy đồng thời nhiều fault type trong thí nghiệm đầu tiên nếu chưa biết tác động riêng lẻ. Khi đã hiểu từng failure mode, có thể thử kịch bản kết hợp để kiểm tra tương tác, nhưng cần thiết kế giả thuyết và guardrails mới.

## Quy trình thực hiện một thí nghiệm

Một quy trình mẫu:

~~~mermaid
flowchart TD
    A[Đặt giả thuyết và success criteria] --> B[Chọn target, scope và blast radius]
    B --> C[Review risk, approval và quyền]
    C --> D[Kiểm tra baseline, telemetry và kill switch]
    D --> E{Sẵn sàng?}
    E -- Không --> X[Hoãn và khắc phục điều kiện]
    E -- Có --> F[Bắt đầu fault injection]
    F --> G[Quan sát steady state và guardrails]
    G --> H{Stop condition?}
    H -- Có --> I[Abort, cleanup và recovery]
    H -- Không --> J[Đạt thời lượng/tiêu chí?]
    J -- Không --> G
    J -- Có --> K[Ngừng inject và cleanup]
    K --> L[Xác minh steady state phục hồi]
    I --> M[Đánh giá và lưu evidence]
    L --> M
    M --> N[Action item và cập nhật runbook]
~~~

### Trước thí nghiệm

1. Viết hypothesis, steady state, success/failure criteria.
2. Chốt target bằng resource ID hoặc selector cụ thể.
3. Tính blast radius và xác định dependency có thể bị ảnh hưởng.
4. Xác nhận change/experiment approval và người có quyền abort.
5. Kiểm tra baseline, dashboard, alert, logs và synthetic checks.
6. Thử kill switch và cleanup trong môi trường phù hợp.
7. Xác nhận quyền, TTL, thời gian và communication channel.
8. Ghi experiment ID và thời điểm bắt đầu.

### Trong thí nghiệm

1. Chụp baseline và xác nhận steady state vẫn đạt.
2. Bắt đầu một fault theo đúng target và duration.
3. Observer theo dõi metric, business signal và alert.
4. So sánh kết quả với guardrails trong từng observation window.
5. Dừng ngay khi stop condition xảy ra hoặc observer mất khả năng kiểm soát.
6. Không mở rộng scope trong lúc đang xử lý một kết quả bất ngờ.
7. Ghi timeline, quyết định và hành động.

### Sau thí nghiệm

1. Gỡ fault và xác nhận cleanup.
2. Theo dõi hệ thống đến khi steady state trở lại.
3. Xác minh data integrity, queue, retry, replication và business transaction.
4. Thu hồi quyền/session tạm thời và gỡ maintenance silence.
5. So sánh metric trước, trong và sau thí nghiệm.
6. Ghi giả thuyết được xác nhận, bị bác bỏ hoặc chưa đủ bằng chứng.
7. Tạo action item, owner và deadline.
8. Cập nhật runbook, alert hoặc architecture khi cần.

## Ví dụ: mô phỏng một pod orders-api bị dừng

Một dịch vụ đơn hàng chạy nhiều replica trong Kubernetes. Nhóm muốn kiểm tra rằng khi một pod mất đột ngột, workload được reschedule và người dùng vẫn có thể hoàn tất giao dịch.

### Giả thuyết

Khi một pod thuộc canary replica set bị dừng, deployment controller tạo pod thay thế; request success rate vẫn trong SLO, p95 latency không vượt guardrail và không có order bị mất hoặc duplicate.

### Phạm vi

- Chỉ một pod canary trong namespace orders của môi trường đã phê duyệt.
- Không tác động database, message broker hoặc payment provider.
- Không chạy nếu replica healthy thấp hơn redundancy floor.
- Thời lượng fault có giới hạn và có cleanup tự động.
- Traffic và tenant cohort được xác định trước.

### Guardrails

- Request success rate không giảm dưới ngưỡng đã phê duyệt.
- p95 latency không vượt ngưỡng trong observation window.
- Không có business transaction duplicate hoặc lost.
- Số replica healthy không thấp hơn mức tối thiểu.
- Queue age và retry rate không vượt giới hạn.

### Thực hiện và xác minh

Trước khi inject, xác minh pod thuộc đúng workload và không phải pod duy nhất giữ state. Kiểm tra deployment replica count, readiness, PDB, node health, queue và dashboard. Bắt đầu fault trên một target; theo dõi pod termination, replacement scheduling, readiness và synthetic order flow.

Nếu pod mới không Ready trong timeout hoặc business metric suy giảm, abort thí nghiệm và gọi service on-call. Khi thí nghiệm kết thúc, xác minh replica count, endpoint routing, request success, queue và dữ liệu đơn hàng. Lưu timeline cùng experiment ID.

### Kết quả có thể xảy ra

- **Pass:** pod thay thế sẵn sàng trong mục tiêu, SLI và business flow ổn định.
- **Fail:** pod thay thế chậm, request lỗi vượt ngưỡng hoặc transaction không đúng.
- **Inconclusive:** telemetry thiếu, baseline không ổn định hoặc fault không được inject đúng target.

Inconclusive không được ghi thành Pass. Cần sửa instrumentation hoặc experiment design rồi chạy lại.

## Ví dụ: mô phỏng payment provider timeout

Orders service gọi payment provider qua một client có timeout, retry và circuit breaker. Nhóm muốn kiểm tra provider chậm không làm cạn connection pool hoặc tạo payment duplicate.

Thiết kế:

- Dùng sandbox provider hoặc proxy test có thể tạo timeout.
- Chỉ áp dụng cho request test/canary đã được đánh dấu.
- Không gửi giao dịch thật đến provider production nếu chưa có phê duyệt và cơ chế bảo vệ.
- Giới hạn tỷ lệ request và thời gian inject.
- Kiểm tra idempotency key, retry budget, circuit breaker và fallback.

Success criteria:

- Timeout không vượt budget của request tổng thể.
- Retry có giới hạn và có jitter theo policy.
- Circuit breaker mở khi điều kiện đạt, sau đó half-open/close theo cơ chế dự kiến.
- Connection pool và worker capacity không bị cạn.
- Không có payment duplicate.
- Order chuyển sang trạng thái pending/reconciliation đúng quy tắc.
- Khi provider phục hồi, backlog được xử lý và trạng thái giao dịch được đối soát.

Stop conditions:

- Giao dịch test có side effect ngoài dự kiến.
- Phát hiện payment duplicate hoặc trạng thái dữ liệu không rõ.
- Error rate của cohort ngoài phạm vi tăng.
- Retry rate hoặc queue age vượt giới hạn.
- Proxy không thể gỡ fault hoặc không xác minh được target.

Thí nghiệm này kiểm tra cả resilience kỹ thuật lẫn tính đúng đắn nghiệp vụ. Một API trả lỗi 503 đúng như dự kiến chưa đủ để kết luận thành công nếu đơn hàng bị ghi sai trạng thái.

## Xử lý khi thí nghiệm tạo ra incident thật

Thí nghiệm có thể gây impact ngoài dự kiến. Khi đó, ưu tiên kiểm soát incident và bảo vệ người dùng; trạng thái “đang thử nghiệm” không phải lý do trì hoãn xử lý.

### Quy trình ứng phó

1. Abort experiment bằng kill switch.
2. Ngừng mọi injection hoặc rollout liên quan.
3. Gỡ fault và xác minh cleanup; nếu cleanup thất bại, chuyển sang recovery runbook.
4. Thông báo service on-call/incident commander và mở incident record.
5. Đánh giá impact thực tế, phạm vi, dữ liệu và dependency.
6. Thực hiện mitigation/rollback theo quyết định của incident commander.
7. Bảo toàn timeline, logs, experiment config và audit evidence.
8. Xác minh steady state và data integrity trước khi đóng incident.
9. Hủy các experiment tiếp theo cùng failure domain cho đến khi review.

### Phân biệt experiment abort với incident resolution

Abort chỉ dừng thí nghiệm. Incident chỉ được resolve khi dịch vụ và nghiệp vụ đã được xác minh phục hồi theo tiêu chí. Nếu lỗi đã tạo ra message, transaction hoặc data corruption, cần xử lý reconciliation và kiểm tra dữ liệu trước khi đóng.

Sau incident, không chạy lại cùng thí nghiệm chỉ để chứng minh nó có thể pass. Trước hết cần review nguyên nhân, cập nhật scope/guardrails và phê duyệt lại.

## Ghi nhận kết quả và học hỏi

Experiment record nên lưu:

- Experiment ID, service, environment và owner.
- Hypothesis, steady state và success criteria.
- Fault type, target selector, resource IDs và blast radius.
- Approval, operator, observer và abort authority.
- Thời gian baseline, injection, abort/stop, cleanup và recovery.
- Metric trước/trong/sau, alert và business signal.
- Các hành động và quyết định trong timeline.
- Kết quả pass/fail/inconclusive.
- Incident link nếu có.
- Finding, action owner, due date và verification method.
- Phiên bản runbook/architecture/alert được cập nhật.

Không ghi secret, token hoặc dữ liệu khách hàng vào experiment record. Chỉ lưu link đến hệ thống có kiểm soát quyền.

### Phân loại finding

- **Resilience gap:** hệ thống không chịu được lỗi theo giả thuyết.
- **Detection gap:** lỗi xảy ra nhưng metric/alert không phát hiện hoặc phát hiện quá muộn.
- **Recovery gap:** cơ chế phục hồi chậm hoặc không hoạt động.
- **Operational gap:** người trực không biết bước xử lý, thiếu quyền hoặc escalation sai.
- **Scope/control gap:** selector quá rộng, TTL không hoạt động hoặc cleanup thiếu.
- **Data correctness gap:** transaction, ordering, consistency hoặc idempotency không được bảo đảm.
- **Evidence gap:** thiếu telemetry hoặc timestamp để kết luận.

Mỗi finding cần severity, impact, owner, deadline, action và cách xác minh. Nếu finding nghiêm trọng ảnh hưởng đến giả thuyết chịu lỗi cốt lõi, cần xem xét lại production readiness và điều kiện go-live.

## Mẫu experiment record

Một record có thể được quản lý bằng YAML hoặc công cụ experiment:

~~~yaml
experiment:
  id: EXP-ORDERS-2026-014
  service: orders-api
  environment: staging
  owner: orders-reliability
  hypothesis: >
    One canary pod termination is recovered within the target
    while API and order-completion SLI remain within guardrails.
  steady_state:
    request_success_rate_min: 0.999
    p95_latency_max_ms: 500
    order_duplicate_count_max: 0
  fault:
    type: pod_termination
    target:
      namespace: orders
      workload: orders-api
      cohort: canary
      max_targets: 1
    duration_seconds: 60
  safety:
    max_duration_seconds: 120
    require_healthy_replicas_min: 3
    abort_on:
      - request_success_rate_below_guardrail
      - p95_latency_above_guardrail
      - order_data_integrity_failure
      - observer_or_telemetry_unavailable
    kill_switch: experiment-controller-abort
    cleanup_required: true
  approvals:
    service_owner: approved
    change_record: CHG-2026-014
  roles:
    operator: sre-oncall
    observer: reliability-engineer
    abort_authority: incident-commander
  result:
    status: planned
    evidence_location: experiments/EXP-ORDERS-2026-014
~~~

Đây là cấu trúc minh họa, không phải schema dùng trực tiếp cho mọi chaos tool. Tên metric, selector, TTL và trạng thái phải khớp với công cụ thực tế. Ví dụ dùng staging; nếu chuyển sang production, cần đánh giá và phê duyệt lại phạm vi, guardrails, communication và recovery plan.

## Kiểm thử chính thí nghiệm trước khi chạy

Một experiment controller hoặc script cũng có thể lỗi. Trước khi dùng, kiểm tra:

- Selector preview đúng target và số lượng.
- Dry-run không thay đổi tài nguyên.
- TTL tự kết thúc injection.
- Abort/kill switch hoạt động.
- Cleanup loại bỏ tất cả fault resource.
- Quyền không vượt scope được duyệt.
- Audit log ghi actor và thời điểm.
- Retry của controller không tạo nhiều fault trùng lặp.
- Mất kết nối đến controller không khiến fault tồn tại vô thời hạn.
- Không thể vô tình áp dụng experiment vào production từ cấu hình staging.

Với automation, dùng allowlist environment, resource label và policy validation. Tránh selector rộng như toàn cluster hoặc wildcard không giới hạn. Nếu target count khác dự kiến, từ chối chạy thay vì tự điều chỉnh phạm vi.

## Những sai lầm thường gặp

- **Không có giả thuyết:** tạo lỗi nhưng không biết điều gì cần chứng minh.
- **Không định nghĩa steady state:** không thể phân biệt lỗi mới với tình trạng đã xấu trước đó.
- **Scope quá rộng:** một experiment tác động nhiều service hoặc tenant ngoài dự kiến.
- **Inject nhiều lỗi cùng lúc:** không xác định được nguyên nhân khi hệ thống suy giảm.
- **Không có stop condition:** tiếp tục thí nghiệm dù SLI hoặc data correctness đã xấu.
- **Không thử kill switch:** khi cần dừng thì operator không có cách can thiệp.
- **Dựa vào cleanup tự động duy nhất:** controller lỗi khiến fault tồn tại.
- **Chỉ nhìn metric hạ tầng:** bỏ qua business transaction và dữ liệu.
- **Không có observer:** người thực thi vừa vận hành vừa bỏ lỡ tín hiệu cần dừng.
- **Chạy production trước staging:** dùng người dùng thật để phát hiện lỗi thiết kế thí nghiệm.
- **Coi abort là phục hồi:** fault đã dừng nhưng service/data chưa trở lại trạng thái an toàn.
- **Kết luận Pass từ dữ liệu thiếu:** không phân biệt inconclusive với thành công.
- **Không cập nhật runbook:** finding lặp lại trong lần diễn tập sau.
- **Không kiểm tra target selector:** nhầm environment hoặc áp dụng sai workload.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Experiment có mục tiêu, giả thuyết, steady state và success criteria rõ.
- Loại fault và điểm inject phù hợp với failure mode cần kiểm tra.
- Target, environment, resource ID, tenant/cohort và exclusions được xác định.
- Blast radius, số lượng target, traffic và duration có giới hạn.
- Baseline, dashboard, alert, logs, traces và business signals sẵn sàng.
- Guardrails và stop conditions có metric, ngưỡng, cửa sổ và hành động cụ thể.
- Kill switch, TTL, cleanup và recovery path đã được thử.
- Experiment runner có quyền tối thiểu và thời hạn phù hợp.
- Owner, approver, operator, observer và abort authority được chỉ định.
- Change approval, communication và incident process phù hợp với mức tác động.
- Experiment controller có selector preview, dry-run, audit và chống chạy trùng.
- Kết quả có timeline, metric trước/trong/sau và trạng thái pass/fail/inconclusive.
- Data integrity, queue, retry, replication và business transaction được xác minh.
- Finding có owner, deadline và cách kiểm chứng sau khắc phục.
- Có quy trình chuyển experiment thành incident khi impact vượt phạm vi.
- Production experiment có lý do, phạm vi nhỏ, safety gate và bằng chứng staging phù hợp.

Nếu không có cách dừng độc lập, không thể xác định chính xác target hoặc không quan sát được tác động đến người dùng và dữ liệu, thí nghiệm chưa đủ điều kiện chạy. ORR cần ghi rõ khoảng trống, service bị ảnh hưởng và điều kiện phải hoàn tất trước khi chấp nhận khả năng vận hành.

## Duy trì chương trình mô phỏng lỗi sau go-live

Service owner chịu trách nhiệm về giả thuyết và SLI của service; SRE/reliability engineer thiết kế và đánh giá thí nghiệm; platform owner kiểm soát công cụ, quyền và failure domain; operations/on-call thực hành runbook và escalation; security/IAM review quyền của experiment runner; business owner xác nhận giới hạn impact và transaction; incident commander có quyền dừng khi bài tập tạo ra incident thật.

Bắt đầu với các thí nghiệm nhỏ, lặp lại có kiểm soát và mở rộng theo bằng chứng. Chạy lại sau khi kiến trúc, dependency, retry policy, autoscaling, deployment topology hoặc ownership thay đổi. Sau mỗi thí nghiệm, kiểm tra action item đã được xác minh, cập nhật runbook và alert, rồi mới đưa kịch bản vào lịch lặp lại. Không để experiment cũ chạy theo lịch khi target hoặc kiến trúc đã đổi.

Mô phỏng lỗi có giới hạn phạm vi và điều kiện dừng an toàn giúp kiểm tra các giả định về khả năng chịu lỗi bằng bằng chứng thực tế. Khi giả thuyết rõ, target nhỏ, blast radius có kiểm soát, telemetry đầy đủ, kill switch hoạt động và kết quả được chuyển thành cải tiến có owner, tổ chức có cơ sở để đánh giá resilience trong Operational Readiness Review.
