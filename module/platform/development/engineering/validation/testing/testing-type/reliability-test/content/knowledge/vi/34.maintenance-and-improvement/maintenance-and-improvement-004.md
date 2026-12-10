# Điều chỉnh kịch bản khi workload hoặc mục tiêu dịch vụ thay đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận biết khi nào workload profile, kiến trúc hoặc SLI/SLO đã thay đổi đủ lớn để cần xem lại kịch bản reliability test.
- Cập nhật mô hình tải theo arrival rate, concurrency, payload mix, tenant, mùa vụ và hành vi retry thực tế.
- Chuyển mục tiêu dịch vụ mới thành tiêu chí đo, ngưỡng pass/fail và guardrail kiểm thử.
- Điều chỉnh phạm vi fault injection, thời lượng, số mục tiêu và recovery criteria theo mức rủi ro mới.
- Giữ khả năng so sánh giữa kết quả cũ và mới bằng baseline, versioning và ghi nhận thay đổi.
- Ưu tiên kịch bản theo critical journey, error budget, failure mode và thay đổi có tác động lớn.
- Xác minh kịch bản đã cập nhật phản ánh đúng điều kiện vận hành và vẫn đo được độ tin cậy theo SLI/SLO.

## 1. Vì sao kịch bản reliability test phải được cập nhật

Một kịch bản kiểm thử được thiết kế dựa trên giả định về workload, topology, dependency, dữ liệu và mục tiêu dịch vụ tại thời điểm xây dựng. Những giả định đó có thể thay đổi khi sản phẩm tăng người dùng, thêm tenant lớn, ra mắt tính năng mới, chuyển region, đổi database, thay đổi traffic mix hoặc điều chỉnh SLO.

Nếu tiếp tục chạy kịch bản cũ mà không xem lại các giả định, kết quả có thể không còn đại diện. Ví dụ, một bài load test từng chạy ổn ở 300 request/giây có thể không còn phù hợp khi traffic tăng lên 1.000 request/giây và tỷ lệ ghi tăng gấp đôi. Một bài failover từng đạt RTO 5 phút có thể không còn đủ nếu dịch vụ mới cam kết RTO 2 phút. Ngược lại, giữ ngưỡng cũ quá chặt sau khi SLO được thay đổi có thể tạo cảnh báo nhiễu và làm đội kiểm thử tập trung sai chỗ.

Điều chỉnh kịch bản không chỉ là tăng RPS hoặc thay một con số timeout. Cần xem lại mối quan hệ giữa:

- **Workload:** hệ thống đang nhận loại công việc nào, từ ai, với nhịp độ và phân bố ra sao.
- **Service objective:** mức availability, latency, correctness, RTO/RPO hoặc freshness cần đạt.
- **Architecture:** service, dependency, capacity, failure domain và luồng dữ liệu đã thay đổi như thế nào.
- **Failure model:** lỗi nào có khả năng xảy ra, mức độ ảnh hưởng và cách hệ thống cần phản ứng.
- **Evidence:** metric, trace, ledger và phép đo nào chứng minh kết quả.

Một kịch bản chỉ có giá trị khi các yếu tố này được cập nhật cùng nhau. Nếu workload tăng nhưng chỉ tăng tải mà không điều chỉnh capacity, timeout và guardrail, bài test có thể đo một tình huống không còn gắn với mục tiêu vận hành. Nếu SLO thay đổi nhưng không sửa cửa sổ đo hoặc mẫu số, kết quả có thể không so sánh được.

## 2. Những tín hiệu cho thấy cần xem lại kịch bản

Không phải mọi thay đổi nhỏ đều cần thiết kế lại toàn bộ test suite. Hãy dùng trigger rõ ràng để quyết định phạm vi cập nhật.

| Thay đổi | Vì sao ảnh hưởng | Kịch bản cần xem lại |
| --- | --- | --- |
| Request rate hoặc concurrency tăng đáng kể | Nhu cầu CPU, connection, queue và dependency thay đổi. | Load, stress, overload và capacity test. |
| Tỷ lệ read/write hoặc loại API thay đổi | Mẫu truy cập database/cache và transaction khác trước. | Workload mix, database saturation, consistency test. |
| Thêm tenant lớn hoặc key nóng | Traffic phân bố không đều, một nhóm có thể chiếm tài nguyên. | Multi-tenant isolation, noisy-neighbor và fairness test. |
| Thêm service/dependency | Đường request và failure propagation thay đổi. | Dependency timeout, circuit breaker, retry và failover test. |
| Thay đổi kiến trúc hoặc region | Failure domain, network path, replica và recovery flow thay đổi. | Zone/region failover, RTO/RPO và DR exercise. |
| Thay đổi SLO/SLI | Ngưỡng đánh giá và error budget thay đổi. | Pass/fail threshold, alert validation và soak test. |
| Thay đổi RTO/RPO | Recovery criteria và bằng chứng dữ liệu cần chặt hơn hoặc khác đi. | Backup/restore, failover, replay và reconciliation. |
| Thêm tính năng hoặc luồng nghiệp vụ quan trọng | Critical journey và side effect mới xuất hiện. | End-to-end reliability và business correctness test. |
| Runtime, database hoặc cache được nâng cấp | Scheduling, connection, GC, replication hoặc persistence có thể đổi. | Baseline, long-running, resource và compatibility test. |
| Incident hoặc near miss mới | Failure model hiện tại chưa bao phủ cơ chế vừa quan sát. | Regression scenario dựa trên RCA. |
| Thay đổi lịch batch, campaign hoặc mùa vụ | Traffic peak và tranh chấp tài nguyên khác trước. | Peak/burst, background workload và capacity test. |

Các trigger có thể đến từ product roadmap, telemetry production, SLO review, capacity forecast, incident review, vendor change hoặc thay đổi hạ tầng. Nên đưa việc rà soát kịch bản vào quy trình release/architecture change thay vì chờ tới khi test bắt đầu thất bại.

## 3. Duy trì baseline workload có thể kiểm chứng

### 3.1 Workload profile không chỉ là một con số RPS

Một workload profile cần mô tả cách hệ thống thực sự được sử dụng. Ít nhất nên có:

- Arrival rate theo thời gian, gồm steady state, peak, burst và trough.
- Concurrency, số session và think time.
- Tỷ lệ request theo endpoint hoặc business operation.
- Tỷ lệ đọc/ghi, cập nhật, truy vấn và background job.
- Payload size, dữ liệu nhỏ/lớn và phân bố key.
- Tenant/user cohort, tenant lớn và mức độ skew.
- Cache hit/miss, dữ liệu nóng/lạnh và cache warm-up.
- Dependency call count, fan-out và thời gian chờ.
- Retry, timeout, cancellation và request bị từ chối.
- Lịch batch, scheduled job, backup, index rebuild và maintenance.

Nếu chỉ ghi “500 RPS”, hai lần test có thể rất khác nhau: một lần gồm toàn request đọc cache, lần khác gồm nhiều transaction ghi và gọi ba dependency. Tải danh nghĩa giống nhau nhưng CPU, database I/O, lock contention và network khác đáng kể.

### 3.2 Dùng telemetry để cập nhật phân bố

Khi có dữ liệu vận hành, lấy mẫu theo các cửa sổ đại diện thay vì chỉ dùng trung bình ngày. Xem các khoảng giờ cao điểm, campaign, cuối tháng, batch window và tenant lớn. Bảo vệ dữ liệu cá nhân bằng cách tổng hợp hoặc ẩn danh; test cần phân bố và đặc tính truy cập, không cần sao chép dữ liệu nhạy cảm.

Nên so sánh:

- p50/p95/p99 của arrival rate và payload size.
- Tỷ trọng operation theo endpoint/transaction.
- Số request đồng thời và thời gian session.
- Traffic theo region, tenant và loại client.
- Tần suất retry và tỷ lệ request bị timeout.
- Dependency fan-out và latency distribution.
- Queue depth/age và background processing rate.

Không dùng một giai đoạn bất thường ngắn làm baseline mới nếu chưa xác định đó là hành vi thường xuyên hay một incident. Ghi rõ nguồn dữ liệu, khoảng thời gian và mức độ đại diện.

### 3.3 Open workload và closed workload

Với **open workload**, generator phát request theo arrival schedule độc lập với thời gian phản hồi. Mô hình này phù hợp khi traffic thực tế tiếp tục đến dù service đang chậm, chẳng hạn API nhận event hoặc upstream gửi theo tốc độ cố định.

Với **closed workload**, số user/session được giữ cố định và mỗi user thường chờ response trước khi gửi thao tác tiếp theo. Khi service chậm, tốc độ phát sinh request tự giảm. Mô hình này hữu ích cho user journey có think time, nhưng có thể che giấu overload nếu dùng để mô phỏng nguồn traffic không chờ phản hồi.

Khi workload thực tế thay đổi, cần xác định lại mô hình generator. Nếu chuyển từ user-driven traffic sang event-driven ingestion, chỉ tăng số virtual users không tái hiện đúng arrival behavior.

## 4. Cập nhật workload theo thay đổi sản phẩm

### 4.1 Thay đổi tỷ lệ thao tác

Một tính năng mới có thể làm tăng tỷ lệ write, search hoặc fan-out. Ví dụ, trước đây 90% request chỉ đọc cache và 10% ghi database; sau khi thêm audit/history, mỗi thao tác có thể tạo thêm hai write và một event. RPS tổng không đổi nhưng số operation ở database/broker tăng đáng kể.

Khi đó cần:

1. Cập nhật operation mix và transaction graph.
2. Đo số dependency call trên mỗi business operation.
3. Cập nhật payload, index và dữ liệu test.
4. Thêm assertion cho event, outbox và side effect.
5. Đánh giá connection pool, queue và database capacity.

### 4.2 Thay đổi tenant và phân bố dữ liệu

Khi có tenant lớn, workload có thể lệch mạnh. Một tenant chiếm phần lớn request hoặc truy cập một nhóm key nóng có thể làm partition, cache shard hoặc database index bị nóng.

Kịch bản nên bao gồm:

- Phân bố tenant bình thường và skewed.
- Một tenant burst trong khi tenant khác giữ tải nền.
- Rate limit và quota theo tenant.
- Fairness: một tenant không chiếm toàn bộ worker/connection.
- Data isolation: lỗi hoặc quá tải của tenant này không làm lộ hoặc làm hỏng dữ liệu tenant khác.

### 4.3 Thay đổi tính mùa vụ hoặc peak

Nếu hệ thống có campaign, ngày thanh toán, kỳ chốt sổ hoặc sự kiện theo mùa, baseline cần thể hiện peak ngắn và tải kéo dài. Một bài test steady-state 30 phút có thể không đại diện cho burst 5 phút hoặc tải cao liên tục 8 giờ.

Thiết kế các profile riêng:

- Normal: tải thường ngày.
- Peak: mức đỉnh dự kiến với mix đại diện.
- Burst: tăng nhanh trong khoảng ngắn.
- Sustained peak: giữ tải cao đủ lâu để phát hiện leak, queue growth và resource exhaustion.
- Recovery: giảm tải và quan sát backlog drain, cache warm-up và SLI trở lại bình thường.

## 5. Chuyển mục tiêu dịch vụ thành tiêu chí test

### 5.1 SLI, SLO và error budget

SLI là phép đo thực tế của chất lượng dịch vụ; SLO là mục tiêu cần đạt trong một cửa sổ đo. Khi SLO thay đổi, test cần cập nhật định nghĩa metric, phạm vi endpoint/operation, cửa sổ và threshold.

Ví dụ:

| SLI | Định nghĩa cần chốt | Dạng assertion trong test |
| --- | --- | --- |
| Availability | Request đủ điều kiện nào được tính thành công? | Tỷ lệ success trong cửa sổ và theo endpoint. |
| Latency | Đo từ đâu tới đâu; p95 hay p99; loại request nào? | Percentile không vượt ngưỡng dưới workload xác định. |
| Correctness | Kết quả nghiệp vụ và side effect nào phải đúng? | Không missing/duplicate/state mismatch trong ledger. |
| Freshness | Dữ liệu được phép cũ tối đa bao lâu? | Stale age hoặc replication lag trong giới hạn. |
| Recovery | Mốc bắt đầu/kết thúc và business criteria là gì? | RTO thực tế không vượt mục tiêu. |
| Data loss | Recovery point và giao dịch confirmed được đối chiếu ra sao? | RPO và transaction gap nằm trong giới hạn. |

Không nên đổi threshold mà không đổi measurement contract. Nếu định nghĩa success thay đổi, kết quả trước và sau có thể không còn so sánh trực tiếp.

### 5.2 SLO chặt hơn không đồng nghĩa chỉ giảm latency threshold

Khi latency SLO giảm, cần xem toàn bộ request path: queue wait, CPU, dependency, network, serialization và client overhead. Nếu chỉ đổi assertion p99 từ 500 ms xuống 200 ms mà không thay workload hoặc observability, test chỉ báo fail mà không giúp xác định cơ chế.

Khi availability SLO tăng, cần xem error budget và mức lỗi hiếm. Một test ngắn không đủ chứng minh availability dài hạn; cần kết hợp soak, fault injection, historical telemetry và mô hình thống kê phù hợp.

Khi correctness SLO được bổ sung, cần có ledger độc lập, idempotency key, reconciliation và assertion nghiệp vụ. HTTP 2xx không thay thế correctness check.

### 5.3 Error budget và ưu tiên kịch bản

Error budget thể hiện lượng lỗi có thể chấp nhận trong cửa sổ SLO. Khi budget bị tiêu thụ nhanh, ưu tiên kiểm thử các failure mode có thể làm dịch vụ mất khả năng phục vụ hoặc gây tác động lớn. Khi budget còn nhiều, có thể ưu tiên capacity, long-running hoặc cải thiện độ tin cậy dài hạn.

Không dùng error budget như lý do để bỏ qua correctness hoặc an toàn dữ liệu. Một giao dịch sai hoặc mất dữ liệu có thể không được phản ánh đầy đủ trong availability SLI.

## 6. Điều chỉnh kịch bản khi RTO/RPO thay đổi

Nếu RTO được rút ngắn, cần đo lại từng giai đoạn phát hiện, quyết định, provisioning, restore, replay, validation và cutover. Cắt giảm một timeout đơn lẻ không chứng minh recovery nhanh hơn nếu reconciliation hoặc phê duyệt vẫn chiếm phần lớn thời gian.

Nếu RPO chặt hơn, cần xem backup frequency, log shipping, replication mode, durability acknowledgment và consistency point. Bài test phải đối chiếu transaction ledger và watermark, không chỉ kiểm tra backup job hoàn tất.

Khi mục tiêu thay đổi, cập nhật:

- Mốc bắt đầu và kết thúc phép đo.
- Recovery point và nguồn watermark.
- Số giao dịch confirmed có thể thiếu.
- Phạm vi nguồn dữ liệu: database, object, broker, workflow và side effect.
- Thời gian replay/reconciliation và business validation.
- Điều kiện go/no-go, fencing và cutover.

RTO/RPO có thể khác theo tier dịch vụ hoặc loại dữ liệu. Không gán một mục tiêu duy nhất cho toàn bộ hệ thống nếu criticality khác nhau.

## 7. Cập nhật fault model khi kiến trúc thay đổi

Một thay đổi kiến trúc có thể thêm failure mode hoặc loại bỏ một failure mode cũ. Ví dụ chuyển database sang managed service có thể thay đổi failover semantics; thêm region thứ hai tạo ra yêu cầu kiểm tra replication và split-brain; chuyển queue provider làm thay đổi visibility timeout và acknowledgment behavior.

Hãy cập nhật dependency graph và failure model theo các câu hỏi:

- Thành phần mới nào được thêm hoặc loại bỏ?
- Failure domain có thay đổi không?
- Dependency nào dùng chung giữa các region hoặc tenant?
- Retry, timeout, connection pool và circuit breaker đã thay đổi không?
- Có thêm asynchronous event, outbox, cache hoặc state tạm không?
- Recovery path, backup chain và key management có khác không?
- Những giả định cũ nào không còn đúng?

Từ đó cập nhật fault injection matrix. Không tiếp tục chạy fault cũ chỉ vì nó có sẵn nếu kiến trúc đã thay đổi, đồng thời không bỏ các regression scenario đã phát hiện trong incident trước.

## 8. Ma trận liên kết thay đổi với kịch bản

Một ma trận giúp tránh bỏ sót phần cần cập nhật:

| Thay đổi | Workload model | SLI/SLO | Fault/recovery | Data/evidence |
| --- | --- | --- | --- | --- |
| Traffic tăng 2 lần | Tăng arrival rate, concurrency và peak window | Giữ hoặc cập nhật latency/error threshold | Overload, CPU/queue saturation | Throughput, queue age, resource pressure |
| Tỷ lệ write tăng | Tăng transaction và event mix | Correctness, commit latency | DB lock, connection exhaustion, failover | Ledger, LSN, outbox, duplicate check |
| Thêm tenant lớn | Skewed tenant distribution | Per-tenant latency/availability | Noisy neighbor, quota exhaustion | Tenant isolation, fairness metrics |
| Thêm dependency | Tăng fan-out và dependency latency distribution | End-to-end latency/availability | Timeout, 5xx, partial outage | Trace, retry ratio, circuit breaker |
| SLO latency chặt hơn | Giữ workload đại diện, thêm tail cases | Cập nhật percentile và window | Dependency slow, queueing, CPU saturation | Span timing, queue wait, percentile |
| RTO giảm | Thêm điều kiện phục hồi theo deadline mới | Recovery SLI | Failover/restore/replay/cutover | Timeline, recovery watermark, ledger |
| RPO giảm | Giữ transaction rate đại diện quanh sự cố | Data loss objective | Replication interruption, log gap | Confirmed transaction reconciliation |
| Chuyển region | Traffic theo region và network path mới | Regional availability/latency | Zone/region failure, split-brain | Fencing, replication lag, cross-region consistency |
| Thêm background job | Kết hợp online và batch workload | Online SLO và job completion objective | CPU/DB contention, worker restart | Checkpoint, queue, job ledger |

Mỗi ô không nhất thiết cần một test độc lập. Có thể một scenario bao phủ nhiều mục tiêu, nhưng phải giữ được khả năng xác định nguyên nhân khi test fail.

## 9. Quy trình điều chỉnh kịch bản có kiểm soát

### Bước 1: Ghi nhận thay đổi và lý do

Tạo change record mô tả nguồn thay đổi: product launch, telemetry trend, SLO review, architecture change, incident action hoặc capacity forecast. Ghi ngày hiệu lực và owner.

### Bước 2: So sánh giả định cũ với điều kiện mới

Liệt kê workload, topology, dependency, dữ liệu, SLI/SLO, RTO/RPO và failure model trước/sau. Đánh dấu từng giả định là còn đúng, đã thay đổi, không còn áp dụng hoặc chưa biết.

### Bước 3: Xác định mục tiêu kiểm thử bị ảnh hưởng

Không phải mọi scenario đều cần cập nhật. Xác định scenario nào đang kiểm tra mục tiêu bị thay đổi và mức độ ảnh hưởng. Giữ các scenario không liên quan để tránh thay đổi không cần thiết.

### Bước 4: Cập nhật workload và dữ liệu

Điều chỉnh arrival schedule, concurrency, operation mix, tenant distribution, payload, cache state và background jobs. Ghi rõ nguồn số liệu và mức đại diện.

### Bước 5: Cập nhật assertion và guardrail

Định nghĩa lại SLI, SLO threshold, cửa sổ, mẫu số, percentile, correctness invariant, RTO/RPO và điều kiện dừng. Đảm bảo metric thực sự được thu thập trong test.

### Bước 6: Cập nhật fault và recovery path

Thêm hoặc bỏ fault theo dependency graph mới. Kiểm tra blast radius, fencing, replay, reconciliation và recovery criteria.

### Bước 7: Chạy baseline và kiểm tra tính hợp lệ của generator

Chạy tải thấp để xác minh generator, test data, instrumentation và hệ thống đích. Đảm bảo generator không trở thành bottleneck và không có sai lệch do cấu hình test.

### Bước 8: Chạy scenario theo guardrail

Tăng tải hoặc fault theo từng nấc; ghi lại điều kiện thực tế, không chỉ cấu hình dự kiến. Dừng khi đạt mục tiêu hoặc chạm ngưỡng an toàn.

### Bước 9: So sánh trước/sau và ghi giới hạn

Giữ lại kết quả baseline cũ. Giải thích thay đổi do workload/SLO hay do kiến trúc/code. Nếu measurement contract thay đổi, đánh dấu không thể so sánh trực tiếp và cung cấp cách quy đổi nếu có cơ sở.

### Bước 10: Phê duyệt và lên lịch tái chạy

Owner của service/SLO xác nhận mục tiêu; owner test xác nhận scenario và bằng chứng. Gắn scenario vào pipeline hoặc lịch định kỳ phù hợp với mức rủi ro.

## 10. Versioning để giữ khả năng so sánh

Mỗi lần cập nhật scenario nên có version hoặc revision riêng. Một bản ghi tối thiểu gồm:

| Trường | Nội dung |
| --- | --- |
| Scenario ID | Định danh ổn định của kịch bản. |
| Scenario version | Phiên bản workload, fault và assertion. |
| Service release | Image/build/config revision được thử. |
| Workload profile version | Nguồn dữ liệu, mix và arrival distribution. |
| SLI/SLO revision | Định nghĩa metric, threshold và measurement window. |
| Environment/topology | Region, node, replica, dependency và resource limit. |
| Test data revision | Dataset, seed, volume và trạng thái ban đầu. |
| Fault profile | Loại, cường độ, thời lượng và target. |
| Tool/generator version | Phiên bản công cụ và cấu hình phát tải. |
| Result/evidence reference | Report, trace, metric và ledger có thể truy vết. |

Không ghi đè kết quả cũ bằng scenario mới. Giữ lịch sử để biết thay đổi nào làm kết quả khác đi. Nếu SLO đổi từ p99 500 ms sang 250 ms, báo cáo nên thể hiện cả threshold cũ và mới hoặc chạy lại cùng workload với cả hai assertion để tách ảnh hưởng của mục tiêu khỏi thay đổi hệ thống.

## 11. Ví dụ: workload tăng và SLO latency thay đổi

Giả sử API quản lý đơn hàng ban đầu có workload:

- 300 RPS steady state.
- 80% read, 20% write.
- Một region, ba replica.
- SLO p99 dưới 700 ms trong cửa sổ 30 phút.
- RTO mục tiêu 15 phút cho database failover.

Sau khi ra mắt tính năng theo dõi trạng thái đơn hàng:

- Traffic dự kiến tăng lên 900 RPS peak.
- Tỷ lệ read tăng lên 90%, nhưng mỗi read gọi thêm một event/status dependency.
- Có burst 2.000 RPS trong 2 phút sau notification.
- SLO p99 được siết xuống 350 ms.
- Hệ thống được triển khai ở hai region và RTO mục tiêu giảm còn 8 phút.

Không thể chỉ tăng load generator từ 300 lên 900 RPS. Kịch bản mới cần:

1. Cập nhật request mix và fan-out tới status dependency.
2. Thêm profile steady, peak và burst.
3. Kiểm tra cache hit/miss và dependency latency tail.
4. Cập nhật assertion p99 350 ms theo đúng endpoint và cửa sổ SLO.
5. Thêm fault dependency slow/unavailable và kiểm tra circuit breaker.
6. Thêm test zone/region failover, replication lag và fencing.
7. Đo RTO từ disruption tới business recovery trong mục tiêu 8 phút.
8. Đối chiếu transaction ledger và watermark để xác minh RPO.
9. Kiểm tra sau burst: queue drain, p99 và error rate trở lại mục tiêu.
10. Version scenario và workload profile để so sánh với baseline cũ.

Kết quả có thể cho thấy p99 vượt 350 ms trong burst nhưng vẫn đạt ở steady state. Báo cáo phải nêu rõ profile nào đạt và profile nào không; không gộp thành một pass/fail chung che mất điều kiện peak.

## 12. Điều chỉnh ngưỡng pass/fail mà không tạo false confidence

Khi SLO thay đổi, có thể cần cập nhật ngưỡng test. Nhưng không nên nới ngưỡng chỉ để test pass hoặc siết ngưỡng mà không hiểu measurement noise.

Hãy kiểm tra:

- Threshold có khớp SLO chính thức và đúng service boundary không?
- Percentile, aggregation window và exclusion rule có thống nhất không?
- Load generator và instrumentation có đủ độ chính xác không?
- Số lượng request/exposure có đủ để đánh giá mục tiêu không?
- Có khoảng tin cậy hoặc biến động tự nhiên cần xét không?
- Một nhóm endpoint/tenant quan trọng có bị che bởi số trung bình không?
- Điều kiện dừng có bảo vệ môi trường và dữ liệu không?

Nếu SLO availability rất cao, một test ngắn không thể chứng minh đạt mục tiêu dài hạn. Có thể dùng test để xác minh cơ chế và đo failure rate trong điều kiện cụ thể, sau đó kết hợp production telemetry và thống kê. Không suy ra “không có lỗi trong test” nghĩa là xác suất lỗi bằng zero.

## 13. Điều chỉnh thời lượng và tần suất chạy

Workload và failure mode mới có thể yêu cầu thay đổi thời gian test:

- **Smoke/baseline:** ngắn, xác minh instrumentation, functional correctness và cấu hình.
- **Load/capacity:** đủ lâu ở từng nấc để latency, queue và resource metric có ý nghĩa.
- **Soak/long-running:** đủ dài để đi qua chu kỳ GC, cache expiry, credential rotation, scheduled job hoặc leak dự kiến.
- **Fault injection:** kéo dài đủ để quan sát detection, containment, recovery và backlog drain.
- **DR/restore:** bao gồm provisioning, restore, replay, reconciliation và business validation.
- **Regression:** chạy lại khi release, dependency, workload hoặc SLO thay đổi có liên quan.

Tần suất chạy phụ thuộc rủi ro và chi phí. Scenario smoke có thể chạy mỗi pull request; load profile lớn có thể chạy theo release hoặc lịch; DR exercise có thể theo quý hoặc theo yêu cầu quản trị. Cần xác định lịch dựa trên tác động và khả năng phát hiện drift, không dùng một cadence cho mọi test.

## 14. Đánh giá kết quả khi workload hoặc SLO thay đổi

Khi so sánh kết quả, phân biệt ba nguyên nhân:

1. **Workload changed:** cùng hệ thống nhưng demand/mix khác.
2. **System changed:** code, topology, resource, dependency hoặc config khác.
3. **Objective/measurement changed:** threshold, SLI definition hoặc window khác.

Nếu cả ba cùng thay đổi trong một lần chạy, khó quy kết nguyên nhân. Khi có thể, giữ hai yếu tố cố định để tách ảnh hưởng. Ví dụ:

- Chạy cùng release và cùng workload cũ với SLO mới để xem mức độ đáp ứng mục tiêu mới.
- Chạy workload mới trên release cũ và release mới để so sánh tác động code.
- Giữ measurement contract cố định khi đánh giá capacity change.

Nếu không thể tách, báo cáo phải nêu rõ thay đổi đồng thời và giới hạn suy luận. Dùng bảng trước/sau:

| Thành phần | Baseline trước | Kịch bản mới | Lý do thay đổi |
| --- | --- | --- | --- |
| Arrival rate | 300 RPS | 900 RPS peak | Forecast traffic mới. |
| Operation mix | 80/20 read/write | 90/10 read/write + dependency fan-out | Tính năng mới. |
| Latency objective | p99 700 ms | p99 350 ms | SLO được siết. |
| Topology | 1 region | 2 region | Thay đổi DR architecture. |
| RTO | 15 phút | 8 phút | Business continuity objective mới. |
| Evidence | API metric | API + dependency trace + ledger + watermark | Bổ sung correctness và recovery proof. |

## 15. Những lỗi thường gặp khi cập nhật kịch bản

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ tăng RPS theo dự báo | Bỏ qua payload, operation mix, tenant skew và fan-out. | Cập nhật đầy đủ workload profile từ telemetry/forecast. |
| Dùng closed workload cho nguồn open arrival | Generator tự giảm tốc khi service chậm, che giấu overload. | Chọn mô hình phát tải đúng với hành vi nguồn. |
| Đổi SLO nhưng không đổi measurement contract | Kết quả không thể so sánh hoặc threshold sai. | Cập nhật định nghĩa SLI, window, mẫu số và threshold cùng nhau. |
| Nới threshold để test pass | Tạo false confidence và che giấu regression. | Gắn threshold với SLO được phê duyệt và ghi lý do. |
| Siết threshold mà không xem noise | Flaky test và false alarm. | Đánh giá exposure, measurement error và biến động tự nhiên. |
| Không cập nhật failure model sau thay đổi kiến trúc | Bỏ sót dependency hoặc failure domain mới. | Cập nhật dependency graph và fault matrix. |
| Gộp mọi profile thành một kết quả | Peak hoặc tenant quan trọng bị che bởi trung bình. | Báo riêng steady, peak, burst và cohort. |
| Ghi đè scenario/result cũ | Mất khả năng truy vết nguyên nhân thay đổi. | Versioning workload, objective và test artifact. |
| Không cập nhật recovery criteria | Process online bị nhầm là business recovery. | Định nghĩa lại RTO/RPO và business validation. |
| Không kiểm tra generator | Đo giới hạn generator thay vì hệ thống đích. | Theo dõi tài nguyên generator và actual arrival rate. |

## 16. Checklist trước khi phê duyệt kịch bản mới

- [ ] Lý do cập nhật và nguồn thay đổi được ghi rõ.
- [ ] Workload profile phản ánh arrival, concurrency, operation mix, payload và tenant distribution.
- [ ] Open/closed workload model phù hợp với nguồn traffic.
- [ ] Dependency graph, topology và failure domain đã được cập nhật.
- [ ] SLI/SLO có định nghĩa, mẫu số, percentile và cửa sổ đo rõ ràng.
- [ ] RTO/RPO có mốc đo và bằng chứng dữ liệu phù hợp nếu liên quan.
- [ ] Fault profile, target, cường độ, thời lượng và guardrail được xác định.
- [ ] Test data và ledger đủ để kiểm tra correctness.
- [ ] Baseline cũ được giữ lại và scenario mới có version riêng.
- [ ] Generator và instrumentation đã được kiểm tra bằng baseline run.
- [ ] Pass/fail threshold gắn với mục tiêu đã phê duyệt, không điều chỉnh tùy tiện.
- [ ] Kết quả steady, peak, burst và tenant cohort được báo cáo phù hợp.
- [ ] Giới hạn, giả định và thay đổi đồng thời được nêu rõ.
- [ ] Có owner, lịch chạy lại và điều kiện xem xét scenario tiếp theo.

## Kết luận

Kịch bản reliability test cần theo kịp workload, kiến trúc và mục tiêu dịch vụ. Khi một trong các yếu tố này thay đổi, hãy kiểm tra lại giả định, cập nhật workload profile và measurement contract, điều chỉnh fault/recovery criteria, rồi version hóa kịch bản để giữ khả năng so sánh. Kết quả đáng tin phải chỉ rõ điều kiện steady/peak/burst đã thử, SLI/SLO hoặc RTO/RPO được đo, bằng chứng dữ liệu và giới hạn áp dụng. Nhờ đó, test suite tiếp tục phản ánh rủi ro vận hành hiện tại và hỗ trợ quyết định cải tiến có cơ sở.
