# Tổng hợp giả thuyết, môi trường, workload và lỗi đã gây

Một báo cáo reliability test cần giúp người đọc hiểu chính xác điều gì đã được giả định, hệ thống nào đã được thử, tải nào đã chạy, lỗi nào thực sự được tiêm và hệ thống phản ứng ra sao. Nếu báo cáo chỉ ghi “đã chạy chaos test, kết quả PASS” thì người đọc không thể biết kết luận có áp dụng cho topology, tải và failure mode cần quan tâm hay không.

Phần tổng hợp phải liên kết bốn yếu tố: **giả thuyết**, **môi trường**, **workload** và **fault thực tế**. Từ đó, báo cáo mới giải thích được các chỉ số SLI/SLO, thời gian phục hồi, RTO/RPO, invariant dữ liệu và giới hạn của bằng chứng. Mỗi kết luận cần truy ngược được về một lần chạy, một cửa sổ thời gian, một nguồn telemetry và một tiêu chí đã định trước.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`. Module tập trung vào SLI/SLO, chạy dài hạn, fault injection, failover, lỗi dependency, quá tải, tính nhất quán dữ liệu và khôi phục sau sự cố. Bài học hướng dẫn cách tổng hợp các yếu tố đó thành một báo cáo có thể kiểm tra, so sánh và dùng để ra quyết định kỹ thuật.

## 1. Vai trò của phần tổng hợp trong báo cáo reliability test

Một reliability test không chỉ tạo ra số liệu. Nó kiểm tra một giả thuyết về hành vi hệ thống dưới điều kiện cụ thể. Ví dụ: “Khi một replica database mất kết nối trong 60 giây, các request đọc vẫn đáp ứng SLO, write được chuyển sang replica hợp lệ, và dữ liệu hội tụ trong giới hạn đã định sau khi kết nối phục hồi.”

Để đánh giá giả thuyết, báo cáo cần trả lời:

- **Vì sao chạy test?** Giả thuyết, rủi ro và hành vi mong đợi là gì?
- **Thử ở đâu?** Phiên bản ứng dụng, topology, cấu hình và dependency nào đã được dùng?
- **Tải nào đang chạy?** Request mix, arrival rate, concurrency, thời lượng và dữ liệu ra sao?
- **Đã gây lỗi gì?** Fault nào, target nào, mức độ và thời điểm thực tế?
- **Điều gì đã xảy ra?** Timeline, SLI/SLO, lỗi, failover, convergence và recovery ra sao?
- **Bằng chứng ở đâu?** Log, metric, trace, fault event, trạng thái dữ liệu và artifact nào hỗ trợ kết luận?
- **Kết luận áp dụng đến đâu?** Giới hạn, sai lệch, điều kiện chưa được thử và mức độ tin cậy là gì?

Phần tổng hợp không thay thế phân tích chuyên sâu ở các mục sau của báo cáo. Nó tạo một bức tranh thống nhất để người đọc hiểu các phép đo và kết luận được đặt trong đúng bối cảnh.

## 2. Bắt đầu từ giả thuyết có thể kiểm chứng

Giả thuyết cần mô tả một hành vi quan sát được khi có tải và fault cụ thể. Tránh giả thuyết chung chung như “hệ thống có độ tin cậy cao” hoặc “failover hoạt động tốt”.

Một giả thuyết tốt nêu rõ:

1. **Điều kiện ban đầu:** trạng thái hệ thống, topology, workload và dependency.
2. **Sự kiện gây lỗi:** thành phần nào bị lỗi, loại lỗi, mức độ và thời lượng.
3. **Hành vi kỳ vọng:** hệ thống giữ phục vụ, degrade, failover, retry hay phục hồi như thế nào.
4. **Tiêu chí đo:** SLI/SLO, latency, error rate, data invariant, convergence time hoặc RTO/RPO.
5. **Phạm vi:** hành trình, tenant, region, partition hoặc loại dữ liệu nào nằm trong kết luận.

Ví dụ:

> Với workload 1.500 request/giây trên ba application instance, khi một dependency trả lỗi 503 trong 90 giây, retry budget và circuit breaker phải giữ origin trong giới hạn capacity; success rate của hành trình quan trọng không thấp hơn SLO đã duyệt; sau khi dependency phục hồi, backlog phải drain và dữ liệu phải hội tụ trong convergence objective.

Giả thuyết này có thể được kiểm tra vì có tải, fault, hành vi, ngưỡng và phạm vi. Các con số trong ví dụ chỉ minh họa; báo cáo thực tế phải dùng mục tiêu được chủ dịch vụ phê duyệt.

### 2.1. Phân biệt giả thuyết, mục tiêu và tiêu chí chấp nhận

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Giả thuyết | Hệ thống được dự đoán sẽ hành xử thế nào? | Circuit breaker ngăn retry storm khi dependency lỗi |
| Mục tiêu test | Muốn đánh giá rủi ro nào? | Xác minh dependency degradation không làm sập request path |
| SLI | Đại lượng nào phản ánh hành vi? | Tỷ lệ request thành công, p99 latency, origin QPS |
| SLO | Mức dịch vụ cần đạt là bao nhiêu? | 99,9% request thành công trong cửa sổ đã định |
| Acceptance criteria | Điều kiện nào làm test PASS/FAIL? | p99 dưới ngưỡng và không có side effect trùng |

Không dùng SLO như một câu giả thuyết. SLO là mục tiêu đo lường; giả thuyết giải thích quan hệ dự kiến giữa điều kiện thử và hành vi hệ thống.

### 2.2. Nêu invariant bắt buộc riêng với SLI

Một số điều kiện correctness không nên được hòa vào tỷ lệ thành công trung bình. Ví dụ, một giao dịch thanh toán bị tạo hai lần có thể rất hiếm nhưng vẫn là vi phạm nghiêm trọng. Báo cáo cần ghi riêng invariant như:

- Không mất write đã ACK theo durability contract.
- Không tạo side effect trùng cho cùng idempotency key.
- Số dư hoặc ledger giữ quy tắc cân bằng.
- Không có dữ liệu sai tenant hoặc sai quyền.
- Version không quay lùi sau failover.
- Message đã ACK phải có bằng chứng xử lý bền vững.

Một test chỉ PASS khi cả SLI/SLO và các invariant bắt buộc đều đạt.

## 3. Ghi nhận môi trường thử nghiệm

Môi trường là một phần của kết quả. Cùng một fault và workload có thể tạo ra hành vi khác nhau nếu số replica, giới hạn CPU, phiên bản database hoặc network path thay đổi.

Thông tin môi trường nên gồm:

| Nhóm | Thông tin cần tổng hợp | Vì sao quan trọng |
|---|---|---|
| Ứng dụng | Commit, build ID, artifact/image digest, config revision | Xác định code và cấu hình đã chạy |
| Runtime | JDK/vendor/build, JVM flags, GC, runtime version | Ảnh hưởng scheduling, memory, pause và network behavior |
| Compute | Instance/pod count, CPU/memory request/limit, architecture | Xác định capacity và resource contention |
| Topology | Zone/region, replica, shard, leader, routing | Xác định fault domain và failover path |
| Database | Engine/version, replication mode, pool, durability settings | Ảnh hưởng write, read, failover và convergence |
| Broker | Version, partition, consumer group, retention, ACK semantics | Ảnh hưởng delivery, replay và backlog |
| Cache | Version, shard, TTL, eviction, namespace | Ảnh hưởng hit ratio, cold start và stale data |
| Network | Proxy, service mesh, DNS, latency/loss policy | Xác định đường đi và phạm vi fault |
| Công cụ | Load generator, fault injector, collector và parser versions | Ảnh hưởng workload, fault và cách đo |
| Dữ liệu | Fixture version, schema, volume, seed và trạng thái ban đầu | Ảnh hưởng phân bố và tính đại diện |

### 3.1. Phân biệt cấu hình dự kiến và cấu hình thực tế

Manifest triển khai hoặc file cấu hình trong repository chỉ mô tả cấu hình khai báo. Runtime có thể nhận thêm biến môi trường, secret reference, command-line override, admission mutation hoặc giá trị từ config server.

Báo cáo nên phân biệt:

- `declared_config`: cấu hình được yêu cầu trong source/config repository.
- `effective_config`: cấu hình sau khi resolve override và default.
- `runtime_facts`: thông tin thu trực tiếp từ process/platform.
- `unknown_or_unavailable`: giá trị không thể quan sát, kèm lý do.

Không suy đoán phiên bản hoặc cấu hình thực tế từ tên image tag có thể thay đổi. Ưu tiên digest, build ID và runtime query. Nếu managed dependency không công khai build cụ thể, ghi chính xác thông tin quan sát được và nêu phần không biết.

### 3.2. Chụp topology tại thời điểm test

Topology có thể thay đổi trong lúc test do autoscaling, rescheduling, failover hoặc deployment. Báo cáo cần snapshot trước và sau test, đồng thời ghi các thay đổi trong timeline:

- Số instance/replica ban đầu và cuối cùng.
- Leader/primary trước và sau failover.
- Node/zone/region nhận traffic.
- Partition assignment và consumer group membership.
- Dependency endpoint và routing revision.
- Resource limits và throttling thực tế.

Nếu autoscaler thêm replica trong lúc test, kết quả không còn là phép đo của topology ban đầu. Đây không nhất thiết là lỗi; cần ghi rõ scaling event để diễn giải capacity và recovery.

## 4. Tổng hợp workload đã chạy

Workload mô tả cách hệ thống được sử dụng trong lúc quan sát. Một báo cáo chỉ ghi “load test 1.500 RPS” là chưa đủ nếu không nói đó là offered rate hay achieved throughput, request mix thế nào và tải có được giữ qua fault/recovery hay không.

Các thuộc tính cần ghi:

- Workload model: open-loop, closed-loop hoặc arrival process khác.
- Offered arrival rate và achieved throughput.
- Concurrency, worker count và connection count.
- Ramp-up, warm-up, steady-state, fault window và recovery window.
- Request/operation mix và tỷ lệ từng loại.
- Payload size, key distribution, tenant distribution và data volume.
- Think time, timeout, retry và client-side deadline.
- Số lần chạy, seed và khoảng thời gian lấy mẫu.
- Generator CPU/memory, scheduling delay và dấu hiệu generator saturation.

### 4.1. Offered load khác achieved throughput

Offered load là lượng công việc load generator dự định gửi. Achieved throughput là lượng công việc hệ thống thực sự xử lý được. Khi service chậm hoặc generator bị nghẽn, hai giá trị có thể khác nhau.

Nếu báo cáo chỉ dùng achieved throughput, một hệ thống quá tải có thể trông như đang ổn vì generator tự gửi ít request hơn khi response chậm. Vì vậy, ghi cả offered rate, achieved rate, queueing/scheduling delay và dropped request.

### 4.2. Workload phải tiếp tục qua fault và recovery nếu mục tiêu yêu cầu

Với bài test resilience, workload thường cần tiếp tục khi fault được tiêm và khi hệ thống phục hồi. Nếu dừng tải ngay khi fault kết thúc, nhóm không biết hệ thống có thể vừa xử lý request mới vừa drain backlog hay không.

Báo cáo cần phân chia cửa sổ:

1. Baseline trước fault.
2. Fault injection và impact.
3. Fault giữ ổn định (steady fault window).
4. Fault removal.
5. Recovery và backlog drain.
6. Post-recovery steady state.

Nếu workload được giảm hoặc dừng vì điều kiện an toàn, ghi thời điểm, lý do và lượng tải thực tế còn lại. Không so sánh recovery run với baseline mà bỏ qua thay đổi offered load.

## 5. Tổng hợp fault đã gây, không chỉ fault dự kiến

Fault plan là điều nhóm định gây; fault event là điều thực tế đã xảy ra. Hai thứ có thể khác nhau. Ví dụ, injector được cấu hình chặn traffic trong 60 giây nhưng rule chỉ áp dụng cho một chiều kết nối hoặc chỉ một instance nhận traffic.

Mỗi fault record nên có:

- `fault_id` và loại fault.
- Target, scope và failure domain.
- Injector/tool version và config checksum.
- Trigger condition và thời điểm dự kiến.
- Thời điểm bắt đầu/kết thúc thực tế.
- Duration, intensity, rate hoặc mức độ tác động.
- Hướng traffic/operation bị ảnh hưởng.
- Bằng chứng fault thực sự được áp dụng.
- Thời điểm fault được loại bỏ và trạng thái target sau đó.

| Fault type | Thông tin cần nêu | Cách xác minh thực tế |
|---|---|---|
| Dependency error | Dependency, mã lỗi, tỷ lệ lỗi, duration | Log/metric ở caller và dependency |
| Network delay/loss | Path, direction, latency/loss rate, duration | Probe, packet/flow telemetry hoặc proxy metric |
| Process kill/restart | Instance, signal/action, lifecycle time | Process exit event, orchestrator event và restart log |
| CPU pressure | CPU target, quota/throttle và intensity | CPU usage/throttling và scheduler metric |
| Memory pressure | Giới hạn, allocation/pressure condition | RSS, heap, OOM event và GC evidence |
| Database failover | Primary/replica, trigger và election | Leader epoch, replication position và connection event |
| Broker disruption | Partition/consumer/leader và thời lượng | Rebalance, offset, lag và delivery event |
| Cache cold start | Namespace/shard/key scope | Hit/miss, entry age và origin QPS |

Không viết “đã gây network partition” nếu chỉ có log injector. Cần bằng chứng độc lập rằng đường mạng mục tiêu thực sự bị ảnh hưởng. Nếu fault không được xác minh, test có thể là INCONCLUSIVE dù hệ thống không có lỗi.

## 6. Liên kết giả thuyết, môi trường, workload và fault

Bốn yếu tố phải mô tả cùng một thí nghiệm, không phải bốn danh sách rời rạc.

Ví dụ:

| Yếu tố | Nội dung |
|---|---|
| Giả thuyết | Một application instance restart không làm mất write đã ACK; các instance còn lại giữ SLO và instance mới chỉ nhận traffic sau readiness |
| Môi trường | 4 application instances trên 2 zone, database primary/replica, broker 3 nodes; JDK/build và resource limits được pin |
| Workload | 1.000 request/giây, 70% read/30% write, open-loop, tiếp tục qua drain/restart/recovery |
| Fault | Restart một instance đang có in-flight request; fault ID và lifecycle timestamp được ghi |
| Quan sát | Request success, p99, in-flight count, DB pool, consumer lag, restart-to-ready time |
| Invariant | Không mất write đã ACK, không tạo side effect trùng, message chưa ACK được replay an toàn |
| Acceptance | SLO đạt, RTO trong giới hạn và reconciliation không phát hiện mất/trùng |

Nếu environment khác topology production hoặc workload không chứa hành trình quan trọng, kết luận phải giới hạn theo phạm vi thực sự đã thử. Không mở rộng kết luận từ một instance restart sang mất cả region.

## 7. Xây timeline thống nhất

Timeline là xương sống để liên kết fault, log, metric, trace và trạng thái dữ liệu. Mỗi event quan trọng cần timestamp, run ID, fault ID hoặc operation ID tương ứng.

Các mốc phổ biến:

- `run_started`, `baseline_started`, `baseline_stable`.
- `fault_armed`, `fault_injected`, `fault_verified`.
- `first_impact_observed`, `degradation_peak`.
- `failover_started`, `new_leader_elected`, `traffic_rerouted`.
- `fault_removed`, `dependency_healthy`.
- `service_ready`, `sli_restored`, `queue_drained`.
- `data_reconciled`, `invariants_verified`, `run_completed`.

Ví dụ timeline rút gọn:

```text
10:00:00  baseline stable; offered load = 1,500 RPS
10:05:00  fault injected: dependency-503-01
10:05:08  error rate crosses alert threshold
10:05:15  circuit breaker opens
10:06:30  fault removed
10:06:42  dependency health restored
10:07:10  request success rate returns to SLO
10:08:05  retry queue drained
10:08:20  final data reconciliation passed
```

Các mốc trên chỉ là ví dụ minh họa. Báo cáo thực tế phải dùng timestamp từ run và ghi rõ clock source/time zone. Nếu các host lệch clock, dùng sequence/offset/monotonic duration để xác định thứ tự và nêu clock skew.

## 8. Liên kết log, metric, trace và artifact

Mỗi lần chạy nên có `test_run_id` duy nhất. Các thành phần có thể dùng thêm:

- `scenario_id`: định danh kịch bản.
- `fault_id`: định danh fault event.
- `operation_id` hoặc `request_id`: định danh thao tác nghiệp vụ.
- `trace_id`: liên kết các span của một hành trình.
- `instance_id`: process/pod/node liên quan.
- `attempt_id`: lần thử/retry cụ thể.

Báo cáo cần nêu cách tìm bằng chứng:

| Kết luận | Log | Metric | Trace/khác |
|---|---|---|---|
| Dependency lỗi | Caller error và dependency response | Error rate, latency, connection count | Span dependency có status/latency |
| Circuit breaker mở | State transition event | Open/half-open count | Request trace cho thấy fast-fail |
| Failover xảy ra | Election/connection/routing log | Leader change, replica lag | Request trace trước/sau reroute |
| Queue drain | Consumer processing/ACK log | Lag, oldest age, throughput | Message ID và offset |
| Data convergence | Version/sequence/reconciliation log | Replication lag, projection watermark | Read probe theo operation ID |
| RTO đạt | Lifecycle và readiness event | Time to ready, SLI restored | Synthetic journey sau recovery |

Không đính kèm toàn bộ log vào phần thân báo cáo nếu khối lượng lớn. Dùng artifact index với path/reference, time range, checksum và mô tả nội dung. Báo cáo phải đủ thông tin để người đọc truy cập đúng bằng chứng.

## 9. Tổng hợp SLI/SLO và tác động người dùng

Không chỉ báo cáo tài nguyên nội bộ. Một reliability test cần giải thích người dùng hoặc hành trình nghiệp vụ bị ảnh hưởng ra sao.

Các SLI thường dùng:

- Availability/success rate theo hành trình.
- Latency p50/p95/p99 hoặc histogram phù hợp.
- Error/timeout rate và retry rate.
- Freshness/staleness và convergence duration.
- Queue age, consumer lag và time to drain.
- Tỷ lệ thao tác hoàn tất đúng, không trùng và không mất.
- Recovery time của service và dependency.

Mỗi SLI cần có unit, population, denominator, window, exclusion và source. Ví dụ, “99,9% success” phải làm rõ request nào nằm trong mẫu số, timeout client có tính là lỗi không, health check có được loại không và cửa sổ đo kéo dài bao lâu.

### 9.1. Trình bày theo từng cửa sổ

Một giá trị trung bình toàn run có thể che giấu thời điểm fault. Nên tổng hợp riêng:

| Cửa sổ | Nội dung cần báo cáo |
|---|---|
| Baseline | SLI ổn định trước fault, throughput và resource headroom |
| Impact | Mức suy giảm lớn nhất, số request lỗi, latency tail và phạm vi ảnh hưởng |
| Steady fault | Hệ thống duy trì degraded mode ra sao khi fault còn tồn tại |
| Recovery | Thời gian trở lại SLO, backlog, retry và convergence |
| Post-recovery | Có regression, leak, restart loop hoặc residual backlog không |

Ghi cả giá trị tuyệt đối và chênh lệch so với baseline. Nếu SLO không được xác định trước test, báo cáo không nên tự đặt ngưỡng sau khi nhìn thấy kết quả.

## 10. Báo cáo failover và recovery bằng các mốc riêng

Failover là một chuỗi sự kiện, không phải một timestamp duy nhất. Báo cáo nên tách:

1. Failure detection.
2. Election/selection of new leader hoặc target.
3. Client discovery/routing update.
4. Connection pool refresh/reconnect.
5. Readiness và write path restored.
6. Replication catch-up và queue drain.
7. Data reconciliation và invariant verification.

RTO cần có start predicate và end predicate rõ. Ví dụ, start tại thời điểm fault bắt đầu; end khi hành trình quan trọng đạt lại SLO liên tục trong cửa sổ xác nhận. Nếu dùng thời điểm process mới chạy làm end, đó chỉ là startup duration, chưa phải service RTO.

RPO phải được đánh giá từ dữ liệu đã xác nhận và trạng thái có thể phục hồi. Ghi sequence/LSN cuối cùng đã commit trước fault, điểm phục hồi sau failover, các write đã ACK nhưng không tìm thấy và kết quả reconciliation. Không suy ra RPO bằng cách chỉ nhìn replication lag dashboard.

Các mốc nên báo cáo riêng:

- `time_to_detect`.
- `time_to_failover`.
- `time_to_ready`.
- `time_to_sli_restore`.
- `time_to_converge`.
- `time_to_drain_backlog`.
- `time_to_reconcile`.

Những duration này giúp tìm bottleneck recovery và tránh nhầm lẫn giữa availability với consistency.

## 11. Đánh giá dữ liệu và invariant cuối cùng

Một dịch vụ có thể trả response thành công nhưng vẫn làm sai dữ liệu. Báo cáo cần nêu invariant đã kiểm tra, nguồn chuẩn và kết quả đối soát.

Ví dụ invariant:

- Mọi request đã ACK có operation/resource record tương ứng.
- Không có duplicate transaction cho cùng idempotency key.
- Không có event bị mất giữa outbox và consumer theo contract.
- Event replay không tạo side effect thứ hai.
- Version không quay lùi sau failover.
- Tồn kho/số dư/ledger tuân thủ quy tắc nghiệp vụ.
- Cache/read model hội tụ trong freshness bound.
- Tenant và authorization scope không bị trộn.

Đối soát nên dùng nguồn độc lập hoặc truy vấn có thẩm quyền. Chỉ dùng metric do chính code path đang thử tạo ra có thể làm sai lệch kết luận nếu code đó có lỗi.

Nếu invariant không thể kiểm tra vì thiếu quyền truy cập hoặc nguồn dữ liệu, ghi `NOT_VERIFIED` thay vì coi như PASS. Nếu invariant là acceptance criteria bắt buộc, thiếu bằng chứng có thể khiến kết quả INCONCLUSIVE hoặc FAIL theo policy.

## 12. Tổng hợp giới hạn và sai lệch của phép thử

Một báo cáo đáng tin cậy phải ghi rõ điều kiện làm giảm khả năng khái quát kết quả:

- Topology nhỏ hơn production hoặc chỉ thử một zone.
- Workload không đại diện cho peak, burst hoặc tenant distribution.
- Dataset nhỏ, cache đã nóng hoặc không có key cardinality thực tế.
- Dependency được mock thay vì dùng service thật.
- Fault injector chỉ tác động một chiều traffic hoặc một subset instance.
- Load generator bị CPU-bound hoặc không đạt offered rate.
- Telemetry sampling bỏ lỡ spike ngắn.
- Clock skew làm timeline không đủ chính xác.
- Một số invariant hoặc RPO không thể xác minh.
- Autoscaling/config drift xảy ra trong lúc chạy.

Phân biệt **limitation** (giới hạn thiết kế của test), **deviation** (điều kiện thực tế lệch kế hoạch) và **missing evidence** (bằng chứng không thu được). Ba nhóm này có tác động khác nhau đến kết luận.

Không che giấu deviation bằng cách chỉ ghi cấu hình dự kiến. Nếu workload thực tế thấp hơn kế hoạch, báo cáo phải ghi mức đạt được và giải thích liệu test còn đủ điều kiện kết luận hay không.

## 13. Cấu trúc báo cáo tổng hợp đề xuất

Một phần tổng hợp có thể dùng cấu trúc sau:

1. **Experiment identity:** test run, scenario, owner, thời gian và version.
2. **Hypothesis and scope:** giả thuyết, mục tiêu, hành trình và failure domain.
3. **Environment:** ứng dụng, runtime, topology, dependency, resource limits và data state.
4. **Workload:** model, offered/achieved rate, concurrency, request mix, duration và seed.
5. **Faults applied:** fault plan, fault event thực tế, target, intensity, duration và verification.
6. **Timeline:** baseline, impact, failover, fault removal, recovery và reconciliation.
7. **SLI/SLO summary:** baseline, impact, recovery, post-recovery và error budget.
8. **Data correctness:** invariant, missing/duplicate, consistency và convergence.
9. **Recovery objectives:** RTO/RPO và từng mốc phục hồi.
10. **Evidence index:** log, metric, trace, dump, event và checksum.
11. **Limitations/deviations:** phần chưa thử, sai lệch và telemetry thiếu.
12. **Conclusion:** PASS/FAIL/INCONCLUSIVE theo acceptance criteria đã định.

Độ dài phần tổng hợp nên phù hợp với độ phức tạp. Một thử nghiệm đơn giản có thể trình bày trong một bảng và vài đoạn; một failover đa vùng cần timeline, topology và nhiều artifact reference.

## 14. Ví dụ thực hành: dependency timeout trong khi workload tiếp tục

Một service xử lý đơn hàng gọi Inventory Service để giữ chỗ. Giả thuyết là circuit breaker, bounded retry và idempotency giúp hệ thống duy trì SLO khi Inventory Service timeout ngắn hạn.

**Giả thuyết và acceptance:** request tạo đơn không tạo reservation trùng; success rate của hành trình nằm trong SLO hoặc trả trạng thái pending rõ ràng; retry không vượt budget; backlog xử lý xong trong recovery objective.

**Môi trường:** ghi application commit, JDK build, JVM flags, 4 application instances, database topology, Inventory Service version, connection pool, circuit breaker config, retry policy và load generator version.

**Workload:** open-loop 1.200 request/giây, 60% read và 40% create/update; payload và tenant distribution được cố định; workload chạy qua baseline, fault và recovery. Ghi offered rate, achieved throughput và generator delay.

**Fault thực tế:** proxy trả timeout cho 40% request tới Inventory Service trong 75 giây. Fault event lưu target, tỷ lệ lỗi, thời gian bắt đầu/kết thúc và bằng chứng từ proxy metric. Nếu chỉ một instance bị ảnh hưởng, báo cáo phải ghi đúng phạm vi.

**Quan sát:** error rate, p99, circuit state, retry attempts, Inventory QPS, connection pool wait, pending order count và reservation ID. Timeline xác định lúc circuit mở, fault kết thúc, dependency khỏe lại và backlog drain.

**Kiểm tra cuối:** đối chiếu order ID, idempotency key và reservation ID; không có reservation trùng; mọi pending order có trạng thái cuối hợp lệ; SLI/SLO và recovery objective đạt.

Kết luận PASS chỉ khi fault được xác minh, workload đủ, các tiêu chí đạt và dữ liệu được đối soát. Nếu proxy không thực sự áp lỗi hoặc load generator không giữ được arrival rate, kết quả phải được phân loại theo evidence thay vì mặc định PASS.

## 15. Mẫu tổng hợp experiment dưới dạng YAML

```yaml
reliability_experiment_report:
  identity:
    test_run_id: reliability-run-0042
    scenario_id: dependency-timeout-under-load
    service: VALIDATION_TESTING_TYPE_RELIABILITY_TEST
    started_at: recorded_timestamp
    completed_at: recorded_timestamp
  hypothesis:
    statement: approved_testable_hypothesis
    scope: critical_order_creation_journey
    acceptance_criteria:
      - user_sli_within_target
      - retry_within_budget
      - no_duplicate_reservation
      - recovery_within_objective
  environment:
    application_revision: recorded_commit_or_digest
    java_runtime: full_vendor_version_build
    jvm_config_reference: artifact_reference
    topology_reference: artifact_reference
    dependency_versions: artifact_reference
    resource_limits: artifact_reference
    data_fixture_revision: recorded_revision
  workload:
    model: open_loop
    offered_rate: recorded_rate
    achieved_throughput: measured_rate
    concurrency: recorded_count
    request_mix: artifact_reference
    duration_by_phase: artifact_reference
    random_seed: recorded_seed
    generator_version: pinned_version
  faults:
    - fault_id: inventory-timeout-01
      type: dependency_timeout
      target: inventory_service_path
      planned_intensity: approved_rate
      actual_intensity: measured_rate
      started_at: recorded_timestamp
      ended_at: recorded_timestamp
      verification_evidence: artifact_reference
  observations:
    timeline: artifact_reference
    sli_summary: artifact_reference
    slo_result: measured_result
    convergence_time: measured_duration
    rto: measured_duration
    rpo: measured_result
    invariant_report: artifact_reference
  evidence:
    logs: artifact_reference
    metrics: artifact_reference
    traces: artifact_reference
    fault_events: artifact_reference
    artifact_index: artifact-index.json
    checksums: checksums.sha256
  limitations:
    - explicit_scope_or_missing_evidence
  conclusion:
    status: PASS_FAIL_OR_INCONCLUSIVE
    rationale: evidence_based_reason
```

Các giá trị `recorded_*`, `measured_*` và `artifact_reference` là placeholder để thay bằng dữ liệu thực tế. Không điền số liệu giả vào báo cáo. Nếu một trường không có, ghi rõ `unknown`, `not_measured` hoặc `not_applicable` cùng lý do.

## 16. PASS, FAIL và INCONCLUSIVE cho phần tổng hợp

**PASS** khi:

- Giả thuyết và acceptance criteria được xác định trước khi chạy.
- Environment, topology, dependency và runtime được mô tả đủ để hiểu phạm vi.
- Workload ghi rõ offered/achieved rate, request mix, duration và generator health.
- Fault thực tế được xác minh, không chỉ có fault plan.
- Timeline liên kết được fault, impact, failover, recovery và data verification.
- SLI/SLO, RTO/RPO và invariant được báo cáo theo định nghĩa rõ.
- Evidence index trỏ tới artifact có thể truy xuất và gắn với đúng run.
- Limitations/deviations được công khai; kết luận phù hợp với bằng chứng.

**FAIL** khi test vi phạm acceptance criteria đã định, ví dụ SLO không đạt, recovery vượt objective, dữ liệu mất/trùng hoặc fault handling làm hỏng invariant. Thiếu trường báo cáo bắt buộc cũng là lỗi quy trình nếu trường đó cần thiết để chứng minh kết luận.

**INCONCLUSIVE** khi fault không được xác minh, workload không đạt, telemetry thiếu, environment drift không kiểm soát hoặc không có nguồn chuẩn để đối soát; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì báo cáo có đủ heading hoặc artifact có tên file. Cần xác minh nội dung phản ánh đúng run, timestamp, config và kết quả thực tế.

## 17. Những sai lầm thường gặp

- **Chỉ ghi tên kịch bản.** Không nêu giả thuyết hoặc hành vi cần kiểm chứng.
- **Ghi topology dự kiến thay cho topology thực tế.** Bỏ qua autoscaling, failover hoặc rescheduling.
- **Chỉ ghi một con số RPS.** Không phân biệt offered rate với achieved throughput.
- **Ghi fault plan như fault đã xảy ra.** Injector có thể không tác động đúng target.
- **Gộp baseline, impact và recovery thành một percentile.** Spike và thời gian phục hồi bị che khuất.
- **Không liên kết artifact bằng run/fault/operation ID.** Người đọc không truy được bằng chứng cho kết luận.
- **Chỉ báo cáo SLI mà bỏ invariant.** Giao dịch trùng hoặc mất có thể bị success rate che giấu.
- **Đồng nhất process ready với service restored.** Dependency, backlog và data convergence có thể chưa xong.
- **Không nêu limitation/deviation.** Kết luận bị mở rộng quá phạm vi đã thử.
- **Điền số liệu ước đoán.** Làm báo cáo mất khả năng kiểm chứng.
- **Không ghi clock source hoặc clock skew.** Timeline có thể sai thứ tự.
- **Kết luận PASS khi thiếu bằng chứng quan trọng.** Kết quả phải là INCONCLUSIVE nếu không thể xác minh tiêu chí.

## 18. Checklist trước khi phát hành báo cáo

- [ ] Giả thuyết, scope và acceptance criteria đã được xác định trước test.
- [ ] Environment phản ánh phiên bản và topology thực tế.
- [ ] Workload có offered rate, achieved throughput, request mix và duration.
- [ ] Generator không bị nghẽn hoặc sai lệch chưa được giải thích.
- [ ] Fault plan và fault event thực tế được phân biệt.
- [ ] Fault target, intensity, duration và verification evidence có đầy đủ.
- [ ] Timeline dùng chung run ID/fault ID và clock source rõ ràng.
- [ ] SLI/SLO được chia theo baseline, impact, recovery và post-recovery.
- [ ] RTO/RPO dùng start/end predicate và nguồn dữ liệu rõ ràng.
- [ ] Invariant cuối cùng được đối soát với nguồn chuẩn.
- [ ] Artifact index có log, metric, trace, fault event và checksum cần thiết.
- [ ] Limitation, deviation và missing evidence được công khai.
- [ ] Kết luận PASS/FAIL/INCONCLUSIVE khớp acceptance criteria.

Tổng hợp giả thuyết, môi trường, workload và lỗi đã gây là bước nối mục tiêu kiểm thử với bằng chứng quan sát. Khi bốn yếu tố được liên kết bằng một timeline và một `test_run_id`, người đọc có thể hiểu kết quả SLI/SLO, đánh giá failover/recovery, kiểm tra invariant và xác định giới hạn kết luận. Báo cáo tốt không làm số liệu trông đẹp hơn; nó giúp người khác truy ngược chính xác điều kiện đã thử và tự đánh giá xem bằng chứng có đủ để tin vào kết luận hay không.
