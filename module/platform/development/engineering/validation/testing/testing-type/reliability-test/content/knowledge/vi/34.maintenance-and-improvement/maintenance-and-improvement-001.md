# Chuyển sự cố thực tế thành giả thuyết và kịch bản hồi quy

*Chương: Bảo trì và cải tiến*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy không dừng ở việc tạo lỗi và quan sát hệ thống. Mỗi sự cố thực tế cần được chuyển thành hiểu biết có thể kiểm chứng, một giả thuyết về cơ chế gây lỗi và một hoặc nhiều kịch bản hồi quy đủ ổn định để phát hiện lỗi tái xuất hiện. Khi làm đúng, sự cố trở thành đầu vào cho việc cải thiện thiết kế, cảnh báo, vận hành và năng lực phục hồi.

Một báo cáo incident thường chứa nhiều loại thông tin: triệu chứng người dùng nhìn thấy, metric bất thường, log, trace, thay đổi triển khai, hành động xử lý, dữ liệu bị ảnh hưởng và những giả định ban đầu. Các thông tin này không tự động tạo thành nguyên nhân gốc. Ví dụ, latency tăng cùng lúc với CPU cao chưa chứng minh CPU là nguyên nhân; timeout không chứng minh transaction chưa commit; việc restart làm dịch vụ hoạt động lại không chứng minh restart là biện pháp khắc phục đúng.

Nhiệm vụ của nhóm là xây dựng một chuỗi có thể truy xuất:

**Sự cố và bằng chứng → mô hình failure → giả thuyết có thể bác bỏ → tái hiện có kiểm soát → kịch bản hồi quy → tiêu chí pass/fail → theo dõi sau sửa lỗi.**

Bài học này hướng dẫn cách đi qua chuỗi đó, lựa chọn mức kiểm thử phù hợp, tạo reproducer tối thiểu, đưa fault vào đúng cửa sổ, xác minh invariant dữ liệu và giữ kịch bản hồi quy hữu ích qua các lần thay đổi hệ thống.

## 1. Vì sao phải chuyển incident thành regression test?

Một incident đã được xử lý có thể tái diễn khi:
- Một nhánh code cũ được gọi lại.
- Một dependency chậm hoặc mất kết nối.
- Tải tăng làm lộ race condition.
- Một cấu hình hoặc credential thay đổi.
- Process restart đúng lúc có request/message đang xử lý.
- Failover chuyển sang replica có dữ liệu chưa đồng bộ.
- Retry hoặc replay làm phát sinh tác dụng phụ trùng.
- Một bản sửa lỗi vô tình làm hỏng hành vi ở đường đi khác.

Nếu chỉ ghi incident report và triển khai hotfix, nhóm vẫn có thể lặp lại cùng lỗi trong một release khác. Regression test lưu lại điều kiện làm lỗi xuất hiện và hành vi cần được bảo vệ. Nó giúp xác minh rằng bản sửa lỗi vẫn đúng khi code, dependency, cấu hình hoặc tải thay đổi.

### 1.1. Incident report và regression test trả lời câu hỏi khác nhau

| Artifact | Câu hỏi chính | Kết quả mong đợi |
|---|---|---|
| Incident timeline | Điều gì đã xảy ra và khi nào? | Chuỗi sự kiện có nguồn và timestamp |
| Impact assessment | Ai hoặc dữ liệu nào bị ảnh hưởng? | Phạm vi và mức độ ảnh hưởng |
| Root-cause analysis | Cơ chế nào giải thích bằng chứng? | Nguyên nhân đã xác nhận hoặc giả thuyết còn mở |
| Corrective action | Cần thay đổi điều gì? | Code, config, vận hành hoặc kiến trúc được giao owner |
| Regression scenario | Làm sao phát hiện lỗi quay lại? | Điều kiện tái hiện và assertion tự động |
| Monitoring/alert | Làm sao phát hiện trong vận hành? | SLI, signal, threshold và response |
| DR/recovery exercise | Làm sao chứng minh phục hồi? | Bằng chứng RTO/RPO và data reconciliation |

Một regression test không thay thế monitoring hoặc runbook. Nó kiểm tra trước khi phát hành rằng một failure mode đã biết được xử lý đúng trong phạm vi test. Monitoring phát hiện vấn đề trong production; runbook hỗ trợ khôi phục; DR exercise kiểm chứng cả chuỗi phục hồi.

### 1.2. Mục tiêu không phải tái tạo mọi chi tiết của incident

Một incident có thể kéo dài nhiều giờ, liên quan nhiều team và hàng trăm tín hiệu. Regression test nên giữ lại những điều kiện cần thiết để kích hoạt cơ chế lỗi và assertion quan trọng để chứng minh bản sửa.

Ví dụ, nếu lỗi do client retry không giới hạn khi dependency trả 503, test không cần tái tạo toàn bộ traffic production. Có thể dùng dependency giả lập trả 503 theo một lịch xác định, gửi một nhóm request có ID riêng và xác minh retry budget, circuit breaker, deadline cùng số tác dụng phụ.

Giữ test nhỏ giúp chạy nhanh và ổn định. Nếu failure chỉ xuất hiện ở mức tích hợp, tải cao hoặc failover thật, vẫn cần test ở mức đó; hãy bổ sung test đơn giản hơn cho các quy tắc có thể kiểm chứng ở tầng thấp.

## 2. Thu thập bằng chứng trước khi viết giả thuyết

### 2.1. Tạo incident evidence set

Tập hợp artifact có liên quan trực tiếp đến failure:

- Incident ID, thời gian bắt đầu/kết thúc và các mốc phát hiện.
- Service, build, commit, config version và feature flag.
- Topology, dependency và failure domain.
- SLI/SLO trước, trong và sau incident.
- Metrics theo cửa sổ thời gian phù hợp.
- Logs, traces, error code và correlation ID.
- Request ID, transaction ID, message ID, offset hoặc business key.
- Fault injection hoặc operator action nếu có.
- Deployment, migration, credential rotation và config change.
- Backup, snapshot, replication position và kết quả restore.
- Queue depth, oldest message age và consumer lag.
- Kết quả đối soát dữ liệu và danh sách giao dịch chưa rõ trạng thái.
- Runbook đã thực hiện, người thực hiện và kết quả từng bước.

Không cần sao chép toàn bộ log hoặc payload vào báo cáo. Lưu query/reference, thời gian, filter, sampling rate và nơi chứa artifact theo quyền truy cập. Che token, password, private key và dữ liệu cá nhân không cần thiết.

### 2.2. Phân biệt quan sát, suy luận và giả định

Mỗi phát biểu trong phân tích nên được đánh dấu theo độ chắc chắn:

- **Observed:** được log, metric, trace, database hoặc event chứng minh trực tiếp.
- **Inferred:** suy luận hợp lý từ nhiều bằng chứng nhưng chưa quan sát trực tiếp.
- **Assumed:** giả định cần kiểm chứng.
- **Unknown:** chưa có dữ liệu đủ để kết luận.

Ví dụ:

| Phát biểu | Phân loại | Bằng chứng hoặc việc cần làm |
|---|---|---|
| Error rate tăng trong 4 phút | Observed | Metric theo thời gian và mẫu số |
| Dependency timeout làm request chậm | Inferred | Trace cho thấy thời gian chờ dependency |
| Retry tạo ra tải gấp ba | Assumed | Cần đối chiếu attempt count và ingress |
| Transaction đã commit trước khi client timeout | Unknown | Tra cứu transaction ID và commit log |

Không nâng một giả định thành root cause chỉ vì nó phù hợp với câu chuyện ban đầu. Nếu bằng chứng mâu thuẫn, giữ nhiều giả thuyết và thiết kế phép thử để phân biệt.

### 2.3. Chuẩn hóa timeline

Dùng một timeline chung để nối sự kiện:

| Mốc | Thành phần | Sự kiện | Nguồn |
|---|---|---|---|
| T0 | Client/API | Bắt đầu request hoặc workload | Access log/trace |
| T1 | Dependency | Latency hoặc error bắt đầu tăng | Metric/log dependency |
| T2 | Service | Retry/timeout/circuit breaker thay đổi | Application metric |
| T3 | Data store | Commit, rollback hoặc replication lag | Transaction log/DB metric |
| T4 | Operator | Mitigation/failover/restart | Audit/event |
| T5 | Service | Probe nghiệp vụ thành công trở lại | Synthetic probe |
| T6 | Data pipeline | Backlog và replica lag trở về ngưỡng | Broker/replication metric |

Ghi timezone, độ chính xác và clock skew. Với duration trong một process, dùng monotonic clock; với correlation xuyên host, dùng UTC và ghi sai lệch đồng hồ nếu biết.

### 2.4. Xác định impact theo nghiệp vụ

Không chỉ báo cáo số lượng HTTP error. Xác định:
- Request nào thất bại hoặc bị timeout.
- Giao dịch nào đã được xác nhận với người dùng.
- Giao dịch nào commit nhưng response bị mất.
- Message nào chưa ack, redelivered hoặc dead-lettered.
- Bản ghi nào thiếu, trùng hoặc không nhất quán.
- Tenant, user hoặc business flow nào bị ảnh hưởng.
- SLI/SLO nào bị vi phạm và trong khoảng thời gian nào.
- RTO/RPO mục tiêu và thực tế nếu có phục hồi.

Impact giúp chọn assertion cho regression. Nếu incident gây duplicate payment, test phải kiểm tra business effect và provider reference; chỉ kiểm tra HTTP status không đủ.

## 3. Từ triệu chứng đến failure model

### 3.1. Mô tả failure theo điều kiện và cơ chế

Một failure model hữu ích nêu rõ:
- Thành phần hoặc ranh giới bị lỗi.
- Điều kiện kích hoạt.
- Loại lỗi và phạm vi.
- Trạng thái hệ thống ngay trước failure.
- Cơ chế lỗi lan truyền.
- Triệu chứng quan sát được.
- Hậu quả đối với SLI, dữ liệu hoặc khả năng phục hồi.
- Cơ chế bảo vệ được kỳ vọng.

Ví dụ:

> Khi service gọi inventory với deadline ngắn hơn thời gian xử lý thực tế, client retry request trong khi lần gọi đầu vẫn đang chạy. Vì thao tác giữ hàng không có idempotency key ổn định, hai attempt có thể tạo hai reservation. Người dùng chỉ thấy một lần timeout nhưng tồn kho bị giữ hai lần.

Mô tả này chỉ rõ trigger, concurrency, thiếu cơ chế bảo vệ và hậu quả nghiệp vụ. Nó tốt hơn câu “inventory đôi khi bị lỗi”.

### 3.2. Phân loại failure mode

Có thể phân loại theo các nhóm sau:

| Nhóm | Ví dụ | Cơ chế cần điều tra |
|---|---|---|
| Dependency failure | Timeout, 5xx, throttling | Timeout, retry, circuit breaker, fallback |
| Resource exhaustion | CPU, memory, connection pool, disk | Admission control, limits, backpressure |
| Process/runtime | Crash, hang, restart loop | Supervisor, readiness, checkpoint |
| Network | Packet loss, partition, DNS/TLS | Reconnect, quorum, routing, deadline |
| Concurrency | Race, lock contention, duplicate work | Atomicity, unique constraint, lease/fencing |
| Data consistency | Missing/duplicate write, stale replica | Transaction boundary, replication, reconciliation |
| Time/configuration | Token/certificate expiry, clock skew | Refresh, rotation, versioning |
| Deployment/schema | Incompatible version hoặc migration | Compatibility, rollout, rollback |
| Recovery | Backup hỏng, restore sai thứ tự | Recovery dependency, RTO/RPO |
| Long-running | Leak, drift, backlog tăng dần | Soak, trend, cleanup và capacity |

Failure mode có thể thuộc nhiều nhóm. Ví dụ certificate hết hạn làm connection mới thất bại; pool cạn dần; retry tăng; queue backlog tăng. Test nên phân tách cơ chế theo từng tầng trước khi ghép lại thành kịch bản end-to-end.

### 3.3. Xây dựng causal chain

Dùng chuỗi nguyên nhân có thể kiểm chứng:

**Trigger → trạng thái nội bộ → hành vi dependency → triệu chứng → impact.**

Ví dụ:

1. Dependency bắt đầu trả 429.
2. Client không tôn trọng Retry-After và retry đồng bộ.
3. Số attempt tăng nhanh.
4. Connection pool và queue bị chiếm.
5. Latency p99 tăng và request mới timeout.
6. SLO availability/latency bị vi phạm.

Mỗi mũi tên cần một bằng chứng hoặc phép thử. Nếu không có dữ liệu về attempt count, không nên khẳng định retry là nguyên nhân duy nhất.

## 4. Viết giả thuyết có thể kiểm chứng và bác bỏ

### 4.1. Cấu trúc giả thuyết

Một giả thuyết kỹ thuật nên có cấu trúc:

> Khi [điều kiện/trigger] xảy ra trong [phạm vi và trạng thái], [thành phần] sẽ [hành vi có thể quan sát] vì [cơ chế dự kiến], dẫn đến [hậu quả]. Nếu áp dụng [biện pháp], hệ thống phải [kết quả đo được] trong [giới hạn].

Ví dụ:

> Khi payment provider commit giao dịch nhưng response bị mất, service thanh toán phải tra cứu hoặc retry với cùng idempotency key. Trong mọi lần chạy, một payment intent chỉ được liên kết với tối đa một charge hợp lệ và trạng thái cuối phải được xác định trong 30 giây.

Giả thuyết cần nói được điều gì sẽ khiến nó sai. Nếu không có kết quả quan sát có thể bác bỏ, đó chỉ là một mong muốn chung.

### 4.2. Tách giả thuyết nguyên nhân và giả thuyết sửa lỗi

Có hai câu hỏi khác nhau:

- **Root-cause hypothesis:** điều kiện nào làm incident xảy ra?
- **Fix hypothesis:** thay đổi nào ngăn failure hoặc giới hạn impact?

Ví dụ:
- Nguyên nhân giả thuyết: hai worker cùng xử lý một message do ack bị mất.
- Giả thuyết sửa lỗi: inbox record với unique message ID được commit cùng business effect sẽ khiến redelivery không tạo tác dụng phụ lần hai.

Một test có thể chứng minh fix hoạt động mà chưa chứng minh nguyên nhân lịch sử duy nhất. Báo cáo cần phân biệt hai kết luận này.

### 4.3. Nêu giả thuyết cạnh tranh

Một triệu chứng có thể có nhiều nguyên nhân:

- Latency tăng do service CPU cao.
- Latency tăng do connection pool wait.
- Latency tăng do network retransmission.
- Latency tăng do dependency chậm.
- Latency tăng do generator không phát đúng lịch.

Thiết kế test để phân biệt bằng cách thay đổi một biến hoặc thêm instrumentation. Ví dụ, nếu server-side latency ổn định nhưng client-side latency tăng, hãy điều tra generator, DNS, TLS hoặc network path trước khi kết luận service xử lý chậm.

### 4.4. Ví dụ giả thuyết tốt và yếu

| Giả thuyết yếu | Vì sao yếu | Viết lại có thể kiểm chứng |
|---|---|---|
| Service phải ổn định hơn | Không định nghĩa điều kiện hay phép đo | Khi dependency trả 503 trong 60 giây, error rate của luồng đọc không vượt ngưỡng X và circuit breaker mở trong Y giây |
| Không được mất dữ liệu | Không chỉ rõ dữ liệu nào, mốc nào | Mọi write đã được xác nhận trước failover phải có trong primary mới hoặc được phân loại theo RPO đã công bố |
| Retry phải hoạt động | Không nói retry khi nào và giới hạn nào | Với lỗi 429 có Retry-After, client retry tối đa N lần, giữ cùng operation key và không vượt deadline |
| Khởi động lại phải nhanh | Không có mốc bắt đầu/kết thúc | Sau khi process crash, probe nghiệp vụ thành công trong X giây và không có duplicate message effect |
| Cảnh báo phải tốt | Không nêu tín hiệu | Alert phát trong Y phút khi oldest message age vượt ngưỡng và có runbook reference |

## 5. Xác định invariant và tiêu chí thành công

Invariant là điều kiện phải luôn đúng dù hệ thống đang bình thường, suy giảm hoặc phục hồi. Regression test cần bảo vệ invariant quan trọng hơn việc khớp chính xác một chuỗi log.

### 5.1. Invariant nghiệp vụ

Ví dụ:

- Một payment intent không có nhiều charge thành công ngoài quy tắc nghiệp vụ.
- Một order submission chỉ tạo một order aggregate.
- Số dư không âm nếu nghiệp vụ không cho phép.
- Tổng dòng hàng khớp tổng đơn theo quy tắc làm tròn.
- Mỗi message ID chỉ tạo tối đa một business effect.
- Một transaction đã commit không biến mất sau failover ngoài RPO.
- Event sequence không bị bỏ qua khi consumer tiếp tục.
- Một thao tác đã xác nhận không bị rollback âm thầm.

### 5.2. Invariant vận hành

- Retry có giới hạn và nằm trong deadline tổng.
- Circuit breaker không mở/đóng liên tục ngoài policy.
- Queue/backlog không tăng vô hạn.
- Readiness không thành công khi hard dependency chưa sẵn sàng.
- Replica/leader duy nhất có quyền ghi theo kiến trúc.
- Credential bị revoke không còn được sử dụng.
- Sau recovery, replication lag và backlog về ngưỡng.
- Alert có tín hiệu đủ để người vận hành hành động.

### 5.3. Tiêu chí SLI/SLO

Nếu incident ảnh hưởng availability, latency hoặc correctness, ghi rõ:
- SLI nào được đo.
- Mẫu số và phạm vi request.
- Cửa sổ thời gian và aggregation.
- Ngưỡng SLO hoặc degraded target.
- Kết quả baseline và treatment.
- Error budget impact nếu tổ chức sử dụng.

Không kết luận SLO đạt chỉ từ một probe thành công. Một request đơn lẻ không đại diện cho availability trong toàn cửa sổ. Ngược lại, không kết luận test fail chỉ từ một metric thiếu dữ liệu nếu instrumentation chưa được xác minh; phân loại inconclusive khi không thể đo đáng tin cậy.

### 5.4. Tiêu chí RTO/RPO

Khi incident liên quan recovery, định nghĩa:
- Mốc bắt đầu tính RTO.
- Mốc service restored: probe nghiệp vụ và SLI đạt.
- Mốc fully recovered: backlog, replica và đối soát hoàn tất.
- Mốc disruption dùng để tính RPO.
- Snapshot/log position và acknowledged write inventory.
- Giao dịch mất, trùng, pending hoặc unknown.

RTO không nên kết thúc ở thời điểm process running. RPO không thể chỉ suy ra từ timestamp backup; cần đối chiếu transaction/log position và acknowledged writes.

## 6. Chọn mức kiểm thử hồi quy phù hợp

Không phải mọi incident cần một bài chaos test lớn. Chọn tầng nhỏ nhất có thể kiểm tra cơ chế và thêm tầng cao hơn khi failure phụ thuộc vào runtime, tải, topology hoặc thời gian.

| Mức | Khi phù hợp | Ví dụ assertion |
|---|---|---|
| Unit | Logic retry, state machine, expiry, validation | Giới hạn attempt, trạng thái chuyển đúng |
| Component | Pool, circuit breaker, worker, cache | Không retry storm, không giữ resource quá hạn |
| Contract | Error semantics hoặc response dependency | 429/503/invalid token được phân loại đúng |
| Integration | Transaction, database, broker, outbox/inbox | Commit và dedup nguyên tử |
| System/E2E | Luồng nghiệp vụ xuyên nhiều service | Không duplicate, SLI đạt |
| Load/stress | Failure xuất hiện khi tải cao | Throughput, latency và saturation |
| Soak | Leak, drift, backlog hoặc expiry theo thời gian | Tài nguyên và queue ổn định |
| Fault injection/chaos | Process, network, dependency, failover | Hệ thống phát hiện và phục hồi đúng |
| DR/restore | Backup, recovery dependency và dữ liệu | RTO/RPO, integrity và service restored |

Một regression suite có thể gồm nhiều test nhỏ thay vì một test duy nhất mô phỏng toàn bộ incident. Giữ test unit/integration nhanh ở mỗi pull request; chạy fault injection, soak và DR ở pipeline hoặc lịch phù hợp.

## 7. Tái hiện incident với reproducer tối thiểu

### 7.1. Giảm bài toán

Tạo một reproducer tối thiểu bằng cách loại bỏ yếu tố không cần thiết nhưng giữ điều kiện kích hoạt:
- Một request hoặc message đại diện.
- Một dependency giả lập hoặc môi trường cô lập.
- Một loại fault chính.
- Một lịch thời gian xác định.
- Một tập dữ liệu nhỏ có ID rõ ràng.
- Một assertion trực tiếp trên business state.

Nếu lỗi chỉ xuất hiện khi nhiều instance cùng chạy, không thể giảm xuống một instance mà vẫn giữ race condition. Có thể giảm số worker đến mức nhỏ nhất vẫn tái hiện race.

### 7.2. Làm điều kiện kích hoạt xác định

Tránh phụ thuộc vào sleep cố định hoặc thời điểm ngẫu nhiên nếu có cách dùng barrier/event/checkpoint. Ví dụ:
- Dùng latch để dừng worker ngay trước commit.
- Dùng test hook để drop response sau commit.
- Dùng proxy test để tạo latency hoặc reset ở một request ID cụ thể.
- Dùng fake clock cho token expiry trong unit/component test.
- Dùng broker test fixture để kiểm soát ack/offset.
- Dùng deterministic seed cho workload ngẫu nhiên.

Sleep có thể hữu ích trong một số test tích hợp nhưng dễ flaky khi CI chậm. Ưu tiên đợi điều kiện có thể quan sát với timeout hữu hạn.

### 7.3. Giữ nguyên semantics quan trọng

Reproducer phải giữ:
- Cùng loại transaction boundary.
- Cùng retry policy và deadline.
- Cùng ordering/concurrency cần kiểm tra.
- Cùng message delivery semantics.
- Cùng loại connection hoặc protocol nếu liên quan.
- Cùng invariant dữ liệu.

Mock có thể làm mất failure mode. Ví dụ, mock database trả timeout ngay lập tức không kiểm tra được trường hợp transaction commit nhưng response bị mất. Khi giả thuyết liên quan commit ambiguity, cần test integration hoặc fault proxy đặt sau commit.

### 7.4. Tái lập nhiều lần

Chạy reproducer lặp lại với seed hoặc điều kiện cố định. Nếu lỗi chỉ xuất hiện ngẫu nhiên, lưu:
- Seed.
- Concurrency.
- Timing/barrier sequence.
- Runtime/build/config.
- Fault ID.
- Worker/instance ID.
- Trace và transaction reference.

Một test không tái hiện được incident không chứng minh incident không thể xảy ra. Có thể thiếu điều kiện, thiếu observability hoặc sai tầng kiểm thử.

## 8. Chuyển reproducer thành regression scenario

Một regression scenario cần chứa ít nhất:

1. **Tên và ID:** liên kết với incident hoặc failure mode.
2. **Mục tiêu:** điều gì cần được bảo vệ.
3. **Precondition:** build, config, dữ liệu, topology và dependency.
4. **Workload:** request/message, rate, concurrency và duration.
5. **Fault:** điểm inject, loại, cường độ, trigger và thời lượng.
6. **Expected behavior:** hành vi cho phép và hành vi bị cấm.
7. **Assertions:** dữ liệu, metric, event và trạng thái cuối.
8. **Timeout/stop condition:** giới hạn test và cách dừng.
9. **Cleanup:** khôi phục fixture, connection, queue và config.
10. **Evidence:** log, trace, metric, transaction inventory và run ID.

### 8.1. Preconditions

Precondition phải kiểm tra được trước khi inject. Ví dụ:
- Database primary đúng role.
- Replica lag dưới ngưỡng.
- Queue rỗng hoặc có số message đã biết.
- Credential còn hạn đủ lâu.
- Build và config version đúng.
- Generator đạt calibration.
- Data fixture có business key duy nhất.
- Monitoring và fault injector hoạt động.

Nếu precondition không đạt, test nên fail-fast hoặc inconclusive; không tiếp tục inject rồi đưa ra kết luận sai.

### 8.2. Expected behavior

Mô tả cả trạng thái trung gian và cuối:
- Khi dependency lỗi, client timeout trong deadline.
- Circuit breaker mở theo threshold.
- Request mới bị từ chối hoặc degraded theo policy.
- Khi dependency phục hồi, circuit breaker half-open rồi đóng.
- Request đã commit không tạo effect lần hai.
- Backlog giảm về ngưỡng trong thời hạn.
- SLI trở lại target.
- Alert được đóng hoặc chuyển trạng thái phù hợp.

### 8.3. Assertion theo dữ liệu, không chỉ theo log

Log “retry succeeded” không chứng minh dữ liệu đúng. Assertion nên truy vấn business state hoặc dùng API kiểm tra:
- Số order/payment/reservation duy nhất.
- Idempotency record.
- Transaction commit state.
- Inbox/outbox event.
- Consumer offset.
- Replica position.
- Checksum/invariant.
- Acknowledged write inventory.

Log và trace giải thích cơ chế; dữ liệu cuối xác minh tác dụng nghiệp vụ.

## 9. Ví dụ 1: Retry storm sau dependency timeout

### 9.1. Sự cố

Một service gọi inventory. Trong đợt dependency latency tăng, client timeout sau 500 ms và retry ngay ba lần. Nhiều request đồng thời tạo lượng call tăng mạnh. Connection pool đầy, request mới chờ và p99 tăng. Availability của luồng checkout giảm.

### 9.2. Bằng chứng cần kiểm tra

- Client timeout và attempt count theo request.
- Inventory latency/error rate.
- Connection pool active/waiting.
- Retry delay và deadline tổng.
- Request arrival rate so với completed rate.
- Circuit breaker state.
- Business operation ID và số reservation.

### 9.3. Giả thuyết

Khi inventory latency vượt deadline client, retry tức thì không có jitter làm tăng số attempt đồng bộ. Số call phát sinh vượt khả năng dependency và làm pool cạn, khiến latency lan sang request không bị lỗi ban đầu.

### 9.4. Regression scenario

- Dùng inventory stub hoặc test service có thể giữ response lâu hơn deadline.
- Gửi workload có concurrency xác định.
- Cho một tỷ lệ request trả timeout/503 trong cửa sổ cố định.
- Xác minh retry có giới hạn, backoff/jitter và tổng deadline.
- Xác minh circuit breaker chuyển trạng thái theo policy.
- Xác minh số call không vượt retry budget.
- Xác minh request không tạo reservation trùng.
- Khôi phục dependency và kiểm tra circuit breaker cùng SLI trở lại bình thường.

### 9.5. Assertion

| Assertion | Kết quả cần chứng minh |
|---|---|
| Retry attempts | Không vượt giới hạn |
| Total deadline | Không vượt policy |
| Dependency call amplification | Trong budget |
| Pool wait | Không tăng vô hạn |
| Circuit breaker | Chuyển state đúng |
| Reservation | Tối đa một effect cho mỗi operation |
| Recovery | SLI trở về target sau khi dependency phục hồi |

## 10. Ví dụ 2: Message redelivery tạo tác dụng phụ trùng

### 10.1. Sự cố

Consumer ghi đơn hàng vào database rồi process crash trước khi ack message. Broker giao lại message. Consumer mới xử lý lần hai và tạo một shipment request khác.

### 10.2. Giả thuyết

Nếu consumer commit business effect và inbox record trong cùng transaction, message redelivery với cùng message ID sẽ không tạo shipment thứ hai. Nếu inbox record không được commit nguyên tử, duplicate có thể xảy ra.

### 10.3. Regression scenario

- Tạo message với ID cố định và business order ID.
- Dừng consumer tại barrier sau business write nhưng trước ack.
- Xác nhận transaction commit và ack chưa được ghi.
- Khởi động consumer lại để broker redeliver.
- Xác minh inbox nhận diện message đã xử lý.
- Đối chiếu shipment, order và event.
- Kiểm tra offset cuối và backlog.

### 10.4. Assertion

- Một message ID có một processed record.
- Một order chỉ có một shipment effect theo business rule.
- Redelivery được ghi nhận nhưng không tạo effect mới.
- Consumer tiếp tục xử lý message tiếp theo.
- Không có message bị mất hoặc dead-letter ngoài dự kiến.

## 11. Ví dụ 3: Failover làm mất acknowledged write

### 11.1. Sự cố

Database primary failover. Một số request trước sự cố đã trả success nhưng record không có trên primary mới. Replica lag hoặc recovery point không đáp ứng RPO.

### 11.2. Giả thuyết

Primary trả success trước khi write đạt durability boundary được yêu cầu, hoặc replication policy cho phép failover sang replica thiếu acknowledged transaction. Nếu điều này đúng, transaction inventory sẽ có acknowledged write không tồn tại sau failover.

### 11.3. Regression scenario

- Tạo một tập transaction có ID duy nhất.
- Ghi nhận request/ack và commit position.
- Tạo fault làm primary mất khả năng phục vụ.
- Thực hiện failover theo runbook.
- Truy vấn từng transaction trên primary mới.
- Đối chiếu log position, replica state và business invariant.
- Ghi RTO/RPO và trạng thái pending.

### 11.4. Assertion

- Mọi acknowledged write nằm trong durability contract còn tồn tại.
- Transaction không xác định được trạng thái được tra cứu, không bị đánh dấu mất tùy tiện.
- Không có split-brain hoặc hai primary cùng nhận ghi.
- RPO không vượt mục tiêu.
- Service restored và fully recovered có timestamp riêng.

## 12. Ví dụ 4: Credential hết hạn làm consumer ngừng hoạt động

### 12.1. Sự cố

Certificate mTLS của consumer hết hạn. Connection hiện tại vẫn hoạt động cho đến khi bị đóng; reconnect thất bại. Consumer rời group, backlog tăng và job nền không hoàn tất.

### 12.2. Giả thuyết

Consumer không reload certificate mới từ secret store trước khi connection cần được tạo lại. Vì vậy, một lần reconnect sau expiry làm toàn bộ connection mới thất bại.

### 12.3. Regression scenario

- Dùng CA/certificate thử có TTL ngắn.
- Chạy consumer và ghi version certificate đang dùng.
- Cấp certificate mới, phân phối đến một số instance.
- Chủ động đóng một connection để buộc reconnect.
- Xác minh instance dùng certificate mới và tham gia group.
- Theo dõi offset, backlog và message redelivery.
- Thu hồi certificate cũ theo policy.
- Đối soát business effects.

### 12.4. Assertion

- Tất cả consumer chuyển sang certificate version mới trước deadline.
- TLS handshake mới thành công.
- Không có instance stale sau thời điểm revoke.
- Offset/checkpoint hợp lệ.
- Backlog giảm theo năng lực đã định.
- Không mất hoặc tạo duplicate business effect.

## 13. Thiết kế test deterministic và tránh flaky

### 13.1. Nguyên nhân test flaky

- Dựa vào sleep cố định.
- Dùng shared environment có traffic không kiểm soát.
- Không reset database/queue giữa các lần chạy.
- Dựa vào thứ tự thread không được đồng bộ.
- Dùng clock thật cho test expiry.
- Dùng random seed không lưu.
- Timeout quá ngắn so với CI variance.
- Assertion dựa vào log đến không theo thứ tự.
- Không chờ eventual consistency đến deadline hợp lý.
- Generator hoặc telemetry trở thành bottleneck.

### 13.2. Biện pháp ổn định

- Dùng fixture riêng và cleanup idempotent.
- Tạo barrier tại đúng điểm race cần kiểm tra.
- Dùng fake clock hoặc test issuer cho time-based logic.
- Lưu random seed và workload configuration.
- Đợi trạng thái bằng polling có deadline thay vì sleep tùy ý.
- Dùng correlation ID và transaction ID duy nhất.
- Kiểm tra eventual consistency theo bounded deadline.
- Tách test logic nhanh khỏi test chaos/soak dài.
- Calibration load generator trước khi đánh giá SUT.
- Giới hạn concurrency và quota của test environment.

### 13.3. Không retry test vô hạn khi fail

Tự động rerun một test flaky cho đến khi pass có thể che giấu lỗi thật. Khi test fail:
- Lưu artifact và seed.
- Phân loại product failure, test harness failure hoặc environment failure.
- Chỉ rerun khi có lý do xác định.
- Ghi tỷ lệ flaky và owner sửa test.
- Không đánh dấu pass nếu lần đầu có failure chưa giải thích.

## 14. Xây dựng fault injection theo failure window

Một incident thường xảy ra tại một điểm cụ thể của lifecycle. Chọn fault window phù hợp:

| Window | Ví dụ fault | Assertion |
|---|---|---|
| Trước request ingress | Drop request | Retry thực hiện thao tác đúng một lần |
| Sau ingress, trước business commit | Process crash | Transaction rollback hoặc tiếp tục theo contract |
| Sau commit, trước response | Drop response | Retry trả kết quả cũ, không duplicate |
| Sau business commit, trước message ack | Consumer crash | Redelivery không tạo effect lặp |
| Sau outbox publish, trước publisher checkpoint | Ack mất | Event có thể gửi lại nhưng consumer dedup |
| Trong leader transition | Network partition | Không split-brain, write policy đúng |
| Khi credential sắp hết hạn | Refresh timeout | Refresh có backoff, service degrade an toàn |
| Trong restore/replay | Process hoặc dependency fault | Checkpoint và replay không làm mất/trùng dữ liệu |

Fault injection phải có:
- Target selector chính xác.
- Run ID và fault ID.
- Trigger xác định.
- Magnitude/duration.
- Blast radius tối đa.
- Stop condition.
- Cách disable/rollback.
- Evidence tại điểm inject.

Không chạy nhiều fault cùng lúc khi chưa biết tác động riêng. Khi test fault kết hợp, phải nêu giả thuyết tương tác và giữ được khả năng xác định nguyên nhân.

## 15. Chuyển kết quả incident thành test suite nhiều tầng

Một incident có thể tạo ra nhiều regression test:

- Unit test cho state transition hoặc retry classification.
- Component test cho circuit breaker, refresh coordinator hoặc connection pool.
- Integration test cho transaction, inbox/outbox và database constraint.
- Contract test cho 429, 503, invalid token hoặc schema mismatch.
- E2E test cho business outcome.
- Load test cho amplification và saturation.
- Soak test cho leak, drift hoặc backlog.
- Fault injection test cho crash, network partition và failover.
- DR exercise cho restore, RTO/RPO và data reconciliation.

Đặt test ở tầng thấp nhất có thể chứng minh logic một cách đáng tin cậy. Dùng tầng cao hơn để kiểm tra integration hoặc runtime behavior mà tầng thấp không mô phỏng được.

### 15.1. Chia test theo tần suất chạy

| Tầng | Tần suất gợi ý | Mục tiêu |
|---|---|---|
| Unit/component | Mỗi commit/PR | Logic nhanh và deterministic |
| Integration/contract | Mỗi PR hoặc build chính | Ranh giới database/broker/API |
| E2E/smoke | Mỗi release candidate | Luồng nghiệp vụ quan trọng |
| Load/stress | Theo pipeline hoặc lịch | Capacity và saturation |
| Soak | Theo lịch, trước release lớn | Drift và resource leak |
| Fault injection | Theo lịch hoặc release gate | Resilience theo failure model |
| DR/restore | Theo lịch đã định và sau thay đổi lớn | Khả năng phục hồi thật |

Tần suất phải dựa vào thời gian chạy, chi phí môi trường và mức độ rủi ro. Không nên đưa một chaos test nhiều phút vào mọi PR nếu nó không thể chạy ổn định ở tầng đó.

### 15.2. Traceability giữa incident và test

Mỗi regression test nên tham chiếu:
- Incident ID.
- Failure mode ID.
- Hypothesis ID.
- Fix/change reference.
- Test scenario ID.
- Owner.
- Ngày thêm và lần xác minh gần nhất.

Khi incident được đóng, không chỉ đóng ticket. Cần biết test nào bảo vệ behavior đã sửa và pipeline nào thực thi test đó.

## 16. Đánh giá kết quả: pass, fail hay inconclusive

### 16.1. PASS

Chỉ pass khi:
- Precondition đúng.
- Fault được áp dụng đúng và có bằng chứng.
- Workload đạt điều kiện đã định.
- Assertion dữ liệu và vận hành đều đạt.
- Không có failure ngoài phạm vi bị che giấu.
- Cleanup hoàn tất.
- Artifact đủ để tái lập.

### 16.2. FAIL

Fail khi:
- Incident behavior tái xuất hiện.
- Invariant nghiệp vụ bị vi phạm.
- SLI/SLO vượt ngưỡng.
- Retry, failover hoặc recovery vượt giới hạn.
- Có duplicate/missing effect.
- Hệ thống không phát hiện hoặc không phục hồi theo contract.

### 16.3. INCONCLUSIVE

Inconclusive khi:
- Fault injector không chứng minh đã tác động.
- Generator không tạo đủ offered load.
- Telemetry thiếu hoặc clock skew làm timeline không đáng tin.
- Precondition không đạt.
- Dependency test environment không ổn định.
- Không thể xác định transaction outcome.
- Artifact dữ liệu không đủ để đối soát.

Không đổi inconclusive thành pass chỉ vì test không báo lỗi. Không đổi environment failure thành product failure nếu không có bằng chứng; lưu riêng lý do và sửa harness/environment.

## 17. Quản lý vòng đời regression test

### 17.1. Khi nào thêm test?

Thêm regression test khi:
- Incident đã có failure mode và expected behavior rõ.
- Có reproducer hoặc bằng chứng đủ để xây scenario.
- Fix thay đổi behavior cần được bảo vệ.
- Một near-miss cho thấy test hiện tại thiếu điều kiện.
- Một thay đổi kiến trúc làm xuất hiện failure mode mới.

Nếu nguyên nhân chưa rõ, có thể thêm test quan sát hoặc test bảo vệ invariant, nhưng cần ghi rõ đây là coverage cho symptom hay root cause hypothesis.

### 17.2. Khi nào sửa hoặc loại bỏ test?

Sửa khi:
- Contract nghiệp vụ thay đổi.
- Failure mode thay đổi do kiến trúc mới.
- Test fixture không còn đại diện.
- Instrumentation thay đổi nhưng assertion vẫn cần giữ.
- Test quá flaky hoặc quá chậm.

Chỉ loại bỏ khi:
- Failure mode không còn khả thi theo kiến trúc đã xác minh.
- Một test khác bao phủ assertion tương đương tốt hơn.
- Rủi ro được chuyển sang cơ chế bảo vệ khác và có bằng chứng.
- Owner và lý do được ghi lại.

Không xóa test chỉ vì nó bắt được một regression khó sửa hoặc làm pipeline đỏ. Thay đổi test cần giữ traceability với incident gốc.

### 17.3. Tránh test trùng lặp và test quá rộng

Nhiều test có thể kiểm tra cùng một invariant ở các tầng khác nhau. Điều đó hữu ích nếu mỗi tầng chứng minh một điều riêng. Tránh tạo nhiều E2E test gần giống nhau, cùng phụ thuộc một môi trường mong manh.

Một test quá rộng có thể fail vì nhiều nguyên nhân, mất nhiều thời gian điều tra. Tách assertion theo cơ chế để lỗi chỉ ra failure mode cụ thể.

## 18. Mẫu incident-to-regression record

Mẫu dưới đây kết nối incident, giả thuyết, test và bằng chứng. Chỉ điền dữ liệu đã xác nhận; không đưa secret hoặc payload nhạy cảm vào artifact.

~~~yaml
incident:
  incident_id: "<incident-id>"
  service: "<service-name>"
  detected_at_utc: "<timestamp>"
  resolved_at_utc: "<timestamp>"
  impact_summary: "<user-visible-and-data-impact>"
  build: "<commit-or-version>"
  config_version: "<reference>"

evidence:
  timeline: "<artifact-reference>"
  metrics: ["<metric-query-reference>"]
  logs_traces: ["<redacted-artifact-reference>"]
  request_ids: ["<request-id>"]
  transaction_ids: ["<transaction-id>"]
  message_ids_offsets: ["<message-reference>"]
  data_reconciliation: "<report-reference>"
  unknowns: ["<unverified-fact>"]

failure_model:
  component: "<service-or-dependency>"
  boundary: "<call-process-container-network-data>"
  trigger: "<observable-condition>"
  mechanism: "<failure-propagation>"
  symptom: "<observed-symptom>"
  impact: "<business-or-slo-impact>"

hypothesis:
  id: "<hypothesis-id>"
  statement: "<condition-mechanism-prediction>"
  falsification_condition: "<what-would-disprove-it>"
  alternatives: ["<competing-hypothesis>"]
  confidence: "low | medium | high"
  evidence_needed: ["<missing-evidence>"]

regression:
  scenario_id: "<test-id>"
  level: "unit | component | integration | e2e | load | soak | fault-injection | dr"
  preconditions: ["<verified-precondition>"]
  workload: "<rate-concurrency-duration-and-data>"
  fault:
    target: "<target-selector>"
    type: "<fault-type>"
    trigger: "<deterministic-trigger>"
    duration: "<bounded-duration>"
  expected_behavior: ["<observable-behavior>"]
  invariants: ["<business-or-operational-invariant>"]
  assertions: ["<query-metric-or-probe>"]
  stop_conditions: ["<threshold>"]
  cleanup: "<reset-and-recovery-procedure>"

assessment:
  result: "pass | fail | inconclusive"
  rto_observed: "<duration-or-not-applicable>"
  rpo_observed: "<duration-or-not-applicable>"
  evidence_bundle: "<run-artifact-reference>"
  owner: "<team-or-role>"
  last_verified_at: "<timestamp>"
  limitations: ["<known-gap>"]
~~~

## 19. Checklist chuyển incident thành regression

- [ ] Incident ID, impact và timeline được lưu.
- [ ] Evidence có nguồn, timestamp, query và correlation ID.
- [ ] Observed, inferred, assumed và unknown được phân biệt.
- [ ] Failure mode xác định component, boundary, trigger và propagation.
- [ ] Có giả thuyết nguyên nhân và giả thuyết sửa lỗi riêng.
- [ ] Giả thuyết có thể bác bỏ và có alternative hypothesis.
- [ ] Invariant nghiệp vụ và vận hành được xác định.
- [ ] SLI/SLO, RTO/RPO có định nghĩa và mốc đo rõ.
- [ ] Chọn tầng test phù hợp với failure mode.
- [ ] Reproducer tối thiểu giữ được semantics gây lỗi.
- [ ] Fault injection có target, trigger, duration và stop condition.
- [ ] Precondition và workload được kiểm tra trước khi chạy.
- [ ] Assertion kiểm tra business state, không chỉ log/status.
- [ ] Test deterministic, lưu seed và cleanup được.
- [ ] PASS/FAIL/INCONCLUSIVE được phân loại theo bằng chứng.
- [ ] Incident ID và hypothesis ID liên kết với test.
- [ ] Test được đưa vào pipeline/lịch chạy phù hợp.
- [ ] Owner, thời điểm xác minh và giới hạn coverage được ghi.
- [ ] Regression suite không bị xóa chỉ vì gây khó chịu khi phát hiện lỗi.

## 20. Tiêu chí kết luận

Một incident được chuyển thành regression có chất lượng khi:

1. Bằng chứng và tác động được lưu đủ để người khác hiểu sự cố.
2. Failure model mô tả được điều kiện và cơ chế, không chỉ nhắc lại triệu chứng.
3. Giả thuyết nêu rõ trigger, prediction và điều kiện có thể bác bỏ.
4. Test tái hiện được failure mode hoặc bảo vệ invariant có liên quan.
5. Fault được inject tại đúng ranh giới và có bằng chứng xác nhận.
6. Assertion kiểm tra hành vi người dùng, dữ liệu và SLI/SLO phù hợp.
7. RTO/RPO được đo nếu incident liên quan recovery.
8. Test chạy ổn định, có cleanup và có thể tái lập.
9. Test được gắn với incident, fix và pipeline có owner.
10. Các giới hạn coverage và giả định còn mở được ghi rõ.

Một regression test không cần tái tạo toàn bộ production incident để có giá trị. Nó cần tái hiện đúng điều kiện quan trọng hoặc kiểm tra invariant đã bị đe dọa, đồng thời cung cấp bằng chứng đủ để phát hiện khi lỗi quay lại. Khi nhóm phân biệt quan sát với suy luận, viết giả thuyết có thể bác bỏ, chọn tầng kiểm thử phù hợp và giữ traceability từ incident đến test, mỗi sự cố thực tế sẽ cải thiện dần năng lực reliability của hệ thống.
