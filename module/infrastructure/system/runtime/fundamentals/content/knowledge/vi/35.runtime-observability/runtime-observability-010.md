# Thiết lập đường cơ sở và đối chiếu nhiều tín hiệu trước khi kết luận

Khi một chương trình chậm, tăng lỗi hoặc tiêu thụ tài nguyên bất thường, một biểu đồ riêng lẻ hiếm khi đủ để xác định nguyên nhân. CPU tăng có thể là hệ quả của lưu lượng cao, vòng lặp tốn CPU, retry dồn dập hoặc một dependency phản hồi chậm khiến nhiều công việc cùng tồn đọng. Latency tăng có thể đến từ queue, scheduler, garbage collection, I/O, network hoặc chính logic xử lý. Nếu chỉ nhìn một chỉ số rồi kết luận, đội vận hành dễ sửa nhầm thành phần và bỏ sót nguyên nhân thật.

**Đường cơ sở** (*baseline*) mô tả hành vi thông thường của runtime trong một điều kiện xác định: workload, thời điểm, môi trường, phiên bản phần mềm và cấu hình tương ứng. Baseline không phải một con số cố định cho mọi tình huống. Một service có thể có latency khác nhau giữa giờ cao điểm và ban đêm; một worker có thể dùng CPU cao khi xử lý batch nhưng bất thường khi nhận cùng loại request tương tác.

Quan sát runtime hiệu quả cần đối chiếu nhiều tín hiệu có liên hệ về thời gian và phạm vi: metrics cho biết xu hướng định lượng, logs ghi sự kiện và ngữ cảnh, traces cho thấy đường đi của một request hoặc công việc, profiles cho biết tài nguyên được tiêu thụ ở đâu, còn deployment/configuration events giúp nhận diện thay đổi xảy ra trước sự cố. Những tín hiệu này bổ sung cho nhau nhưng không tự động chứng minh quan hệ nhân quả.

Bài học thuộc chương **Quan sát runtime** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là xây dựng baseline phù hợp, so sánh các tín hiệu trong cùng bối cảnh và đưa ra kết luận dựa trên bằng chứng có thể kiểm tra.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích baseline runtime và phân biệt baseline với ngưỡng cảnh báo.
2. Xây dựng baseline theo workload, thời gian, phiên bản, cấu hình và môi trường.
3. Phân biệt metrics, logs, traces, profiles và events.
4. Chọn tín hiệu phù hợp để quan sát latency, throughput, errors, saturation và runtime internals.
5. Đọc phân vị, histogram, rate và dữ liệu chuẩn hóa theo đơn vị công việc.
6. Đối chiếu tín hiệu ở cùng time window, scope và correlation context.
7. Phân biệt tương quan, thứ tự thời gian và quan hệ nhân quả.
8. Lập giả thuyết, tìm bằng chứng ủng hộ và bằng chứng phản chứng.
9. Nhận diện sampling bias, cardinality, clock skew và giới hạn instrumentation.
10. Thiết kế dashboard, alert và quy trình điều tra không kết luận vội.
11. Đánh giá một thay đổi bằng baseline trước/sau và workload đại diện.
12. Viết kết luận có mức độ tin cậy, giới hạn và bước xác minh tiếp theo.

## 1. Đường cơ sở runtime là gì?

Baseline là mô tả định lượng và định tính về hành vi thường thấy của một thành phần trong một phạm vi điều kiện đã nêu. Nó có thể bao gồm latency, throughput, tỷ lệ lỗi, mức tiêu thụ tài nguyên, queue depth, thời gian chờ scheduler, số lần collection, hoạt động I/O và các đặc điểm của request.

Baseline trả lời câu hỏi: **Trong điều kiện tương tự, hệ thống thường hoạt động như thế nào?**

Nó không tự trả lời câu hỏi: **Điều gì đã gây ra sự cố hiện tại?** Muốn trả lời câu hỏi thứ hai cần kết hợp baseline với timeline, traces, logs, profiles, thay đổi cấu hình và kiểm tra giả thuyết.

### 1.1. Baseline phụ thuộc bối cảnh

Một baseline có ý nghĩa phải nêu rõ:
- Thành phần được đo: process, service, worker, host, container hoặc dependency.
- Workload: loại request/job, kích thước input, concurrency và tỷ lệ từng nhóm.
- Môi trường: OS, kiến trúc, runtime version, resource limit và topology.
- Phiên bản artifact, dependency và cấu hình.
- Khoảng thời gian quan sát.
- Điều kiện tải: cold start, warmup, steady state, batch hoặc burst.
- Metric definition, đơn vị, aggregation và sampling policy.

So sánh hai con số không cùng bối cảnh có thể tạo kết luận sai. Ví dụ latency trung bình của request đọc cache không nên so trực tiếp với latency của request phải truy vấn database.

### 1.2. Baseline không phải một con số duy nhất

Một baseline thường là phân bố hoặc dải giá trị:
- Median và các percentile.
- Khoảng biến thiên bình thường.
- Tỷ lệ lỗi theo loại request.
- Throughput theo mức concurrency.
- Mức CPU hoặc memory trên mỗi đơn vị công việc.
- Hành vi theo giờ/ngày hoặc theo giai đoạn workload.
- Các trạng thái hiếm nhưng hợp lệ như startup hoặc failover.

Dùng một giá trị trung bình duy nhất có thể che giấu tail latency hoặc một nhóm request nhỏ nhưng quan trọng.

### 1.3. Baseline, threshold và target

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Baseline | Hành vi thường thấy trong điều kiện xác định là gì? | p95 latency thường nằm trong một dải khi tải chuẩn. |
| Threshold | Giá trị nào kích hoạt cảnh báo hoặc hành động? | Error rate vượt ngưỡng trong một khoảng thời gian. |
| SLO/target | Mức dịch vụ nào cần đạt theo cam kết? | Tỷ lệ request thành công trong kỳ đo. |
| Capacity limit | Hệ thống bắt đầu bão hòa ở mức nào? | Queue tăng liên tục khi concurrency vượt khả năng xử lý. |

Baseline có thể thay đổi theo mùa vụ hoặc sau một nâng cấp được chấp nhận. Threshold và SLO cần được quản lý theo mục tiêu vận hành, không tự động thay đổi chỉ vì baseline mới xấu đi.

### 1.4. Baseline tốt phải có điều kiện áp dụng

Một baseline không có nhãn workload và môi trường dễ bị dùng sai. Hãy ghi rõ baseline áp dụng cho loại traffic nào, phiên bản nào, mức concurrency nào và khoảng thời gian nào. Nếu điều kiện khác biệt đáng kể, hãy tạo cohort hoặc baseline riêng thay vì gộp tất cả thành một con số.

## 2. Các tín hiệu quan sát bổ sung cho nhau

Observability thường kết hợp nhiều loại tín hiệu. Mỗi loại trả lời một nhóm câu hỏi khác nhau.

### 2.1. Metrics

Metrics là các phép đo có timestamp, tên, đơn vị và tập nhãn. Chúng thích hợp để theo dõi xu hướng và so sánh theo thời gian:
- Request rate và job completion rate.
- Latency histogram và percentile.
- Error count/rate.
- CPU, memory, disk và network.
- Queue depth, worker utilization và thread count.
- GC pause, allocation rate và heap occupancy.
- Connection pool usage, timeout và retry count.

Metrics thường được tổng hợp theo cửa sổ thời gian. Chúng tiết kiệm hơn việc lưu mọi sự kiện, nhưng có thể làm mất chi tiết của từng request.

### 2.2. Logs

Logs là bản ghi sự kiện có ngữ cảnh:
- Một request bị từ chối vì validation.
- Một dependency timeout.
- Một cấu hình mới được activate.
- Một worker được restart.
- Một lần retry hoặc fallback.
- Một lỗi ở boundary giữa hai thành phần.

Log hữu ích để biết điều gì đã xảy ra và với đối tượng nào. Log cần timestamp, severity, component identity, correlation ID hoặc request/job ID khi phù hợp. Log không có cấu trúc hoặc không đồng bộ thời gian sẽ khó đối chiếu.

### 2.3. Traces

Trace mô tả đường đi của một request/job qua nhiều operation hoặc service. Span có thể ghi thời gian bắt đầu/kết thúc, parent-child relationship, dependency, status và một số thuộc tính.

Trace giúp xác định thời gian được tiêu thụ ở bước nào, nhưng trace được sampling có thể không chứa mọi request. Một trace chậm cũng chưa chứng minh span dài là nguyên nhân gốc; span đó có thể đang chờ một tài nguyên bị nghẽn ở nơi khác.

### 2.4. Profiles

Profile cho biết thời gian CPU, allocation hoặc các tài nguyên khác được tiêu thụ ở đâu:
- Function hoặc code region nóng.
- Call stack thường xuất hiện.
- Allocation site.
- Lock contention.
- Blocked time hoặc scheduler wait nếu profiler hỗ trợ.
- Heap object distribution.

Profile có thể giải thích vì sao CPU hoặc allocation cao, nhưng cần được thu đúng workload và khoảng thời gian. Profile CPU không tự giải thích network latency hoặc thời gian chờ bên ngoài.

### 2.5. Events

Events ghi lại thay đổi hoặc mốc quan trọng:
- Deployment, restart và rollout.
- Config generation thay đổi.
- Feature flag được bật/tắt.
- Dependency failover.
- Autoscaling hoặc resource limit thay đổi.
- JIT compilation, GC mode change hoặc worker pool resize.
- Certificate rotation hoặc credential refresh.

Events giúp đặt các tín hiệu vào timeline. Thời điểm một deployment trùng với sự cố là đầu mối điều tra, chưa phải bằng chứng rằng deployment gây ra sự cố.

### 2.6. Signal matrix

| Tín hiệu | Mạnh ở câu hỏi nào? | Giới hạn thường gặp |
| --- | --- | --- |
| Metrics | Điều gì tăng/giảm, khi nào và ở phạm vi nào? | Aggregation làm mất chi tiết từng request. |
| Logs | Sự kiện cụ thể nào đã xảy ra? | Có thể thiếu, trùng, sampling hoặc chứa ngữ cảnh không nhất quán. |
| Traces | Request tiêu tốn thời gian qua các bước nào? | Sampling và propagation có thể làm thiếu span. |
| Profiles | CPU/allocation/lock time nằm ở đâu? | Chỉ phản ánh loại tài nguyên và workload được profile. |
| Events | Có thay đổi nào xảy ra gần thời điểm đó? | Trùng thời gian không chứng minh quan hệ nhân quả. |

## 3. Chọn tín hiệu runtime cần quan sát

Không phải mọi metric đều hữu ích cho mọi câu hỏi. Hãy bắt đầu từ triệu chứng và mô hình thực thi của thành phần.

### 3.1. Golden signals: latency, traffic, errors và saturation

Bốn nhóm tín hiệu thường hữu ích cho service:
- **Latency:** thời gian hoàn thành operation hoặc request.
- **Traffic:** số request, job hoặc byte được xử lý trong một đơn vị thời gian.
- **Errors:** tỷ lệ hoặc số lượng operation thất bại, timeout, reject.
- **Saturation:** mức độ tài nguyên hoặc hàng đợi tiến gần giới hạn.

Một hệ thống có thể tăng latency mà traffic không tăng; khi đó cần xem saturation và dependency. Nếu traffic tăng cùng error rate và queue depth, có thể hệ thống đang vượt năng lực xử lý.

### 3.2. CPU và scheduler

Có thể quan sát:
- CPU utilization theo process/container/host.
- CPU time trên mỗi request/job.
- Run queue hoặc runnable thread count.
- Scheduler wait và context switch nếu có.
- Thread/worker utilization.
- Thời gian blocked hoặc waiting.
- CPU throttling do quota.

CPU utilization thấp không có nghĩa process rảnh. Nó có thể đang chờ network, disk, lock, timer hoặc worker khác. CPU cao cũng chưa chắc là nguyên nhân; nó có thể là hệ quả của retry hoặc workload tăng.

### 3.3. Memory và garbage collection

Tùy runtime, theo dõi:
- Resident memory và virtual memory.
- Heap occupancy và committed/reserved size.
- Allocation rate.
- Live object estimate.
- Collection count và pause duration.
- Promotion hoặc fragmentation.
- Native memory, mapped memory và handle count.
- Out-of-memory event.

Một biểu đồ heap sau collection có thể tăng do live set lớn; allocation rate cao có thể đến từ request volume lớn. Cần chuẩn hóa theo request/job và xem cả pause, throughput lẫn memory pressure.

### 3.4. Threads, locks và queues

Các tín hiệu hữu ích:
- Số thread/worker đang hoạt động.
- Queue depth và tuổi của item lâu nhất.
- Queue enqueue/dequeue rate.
- Lock wait/hold time.
- Contention count.
- Worker idle/busy ratio.
- Rejected task và backpressure.
- Deadlock hoặc thread starvation event.

Queue depth tăng liên tục trong khi completion rate không tăng thường cho thấy throughput xử lý thấp hơn tốc độ nhận việc. Tuy nhiên, cần biết queue có bounded hay không và có producer/consumer nào bị pause.

### 3.5. I/O và network

Theo dõi:
- Disk read/write latency và throughput.
- IOPS, queue depth và error.
- File descriptor/handle usage.
- Network throughput, retransmission, connection reset.
- DNS resolution latency.
- TLS handshake duration.
- Connection pool wait.
- Dependency request latency và timeout.
- Socket queue hoặc buffer pressure nếu có.

Một service có CPU thấp nhưng latency cao có thể bị chặn ở I/O hoặc dependency. Trace span và network metrics giúp phân biệt chờ ở client pool, network hay server.

### 3.6. Runtime-specific signals

Tùy runtime, có thể quan sát:
- Interpreter/JIT execution count và compile time.
- Code cache usage và deoptimization.
- Event loop lag.
- Timer lateness và callback delay.
- Async task count và pending operation.
- GC pause và allocation.
- Module load/unload.
- Native handle/resource count.
- Exception/error rate.
- Runtime startup và warmup duration.

Không phải runtime nào cũng có cùng internal metrics. Chỉ thu những tín hiệu có ý nghĩa với kiến trúc đang vận hành.

## 4. Xây dựng baseline có phương pháp

Baseline cần được tạo từ dữ liệu đủ đại diện và metric definition ổn định.

### 4.1. Chọn cohort

Chia workload thành nhóm có semantics tương đồng:
- Loại request hoặc operation.
- Kích thước input.
- Tenant/region nếu policy cho phép.
- Sync/async hoặc interactive/batch.
- Cache hit/miss.
- Thành phần hoặc endpoint.
- Mức concurrency.
- Phiên bản runtime và artifact.

Tránh tạo label có giá trị duy nhất cho từng user/request nếu không cần thiết; cardinality quá cao có thể làm tăng chi phí metrics và gây lộ dữ liệu.

### 4.2. Thu thập trong điều kiện bình thường

Chọn khoảng thời gian bao phủ:
- Chu kỳ traffic thường gặp.
- Startup/warmup và steady state nếu cả hai quan trọng.
- Peak và off-peak.
- Các loại request chính.
- Sự kiện vận hành bình thường như scale hoặc rotation.

Không dùng giai đoạn đang có incident làm baseline bình thường nếu chưa phân loại rõ.

### 4.3. Dùng thống kê phù hợp

Với latency, hãy xem median và tail percentile như p90, p95 hoặc p99 tùy mục tiêu. Với count/rate, cần xác định cửa sổ và cách xử lý counter reset. Với memory, cần phân biệt gauge hiện tại, peak và rate thay đổi.

Trung bình có thể hữu ích nhưng không thay thế phân bố. Một nhóm request rất chậm có thể bị che bởi số lượng lớn request nhanh.

### 4.4. Histogram và percentile

Histogram giữ phân bố theo bucket, có thể tổng hợp giữa instance nếu bucket boundaries tương thích. Percentile tính từ histogram có thể là ước lượng. Không nên lấy trung bình các p95 của từng instance rồi coi đó là p95 toàn hệ thống.

Nếu cần percentile tổng hợp, hãy dùng histogram/count phù hợp hoặc dữ liệu thô với phương pháp thống kê đúng.

### 4.5. Chuẩn hóa theo đơn vị công việc

Một metric tổng có thể tăng chỉ vì workload tăng. Hãy xem thêm:
- CPU time trên mỗi request thành công.
- Allocation bytes trên mỗi job.
- Disk bytes trên mỗi record xử lý.
- Retry trên mỗi operation.
- Error rate theo request type.
- Queue wait trên mỗi task.

Chuẩn hóa giúp phân biệt “nhiều việc hơn” với “mỗi việc tốn kém hơn”.

### 4.6. Baseline theo thời gian

Workload có thể có tính chu kỳ theo giờ, ngày trong tuần hoặc mùa vụ. So sánh giờ cao điểm với giờ thấp điểm mà không điều chỉnh có thể tạo anomaly giả.

Có thể xây baseline theo time-of-day/day-of-week hoặc so với kỳ tương đương trước đó. Cần ghi rõ cách tính và tránh tự động xem mọi biến động mùa vụ là bất thường.

### 4.7. Gắn baseline với version và environment

Khi runtime, artifact, config hoặc dependency đổi, baseline cũ có thể không còn phù hợp. Lưu metadata về:
- Build/artifact digest.
- Runtime version và flags.
- OS/architecture.
- Resource quota.
- Config generation.
- Dependency version.
- Deployment topology.

Sau thay đổi được chấp nhận, có thể tạo baseline mới nhưng cần giữ lịch sử để nhận diện regression.

## 5. So sánh hiện tại với baseline

So sánh đúng cần cùng định nghĩa, scope và điều kiện gần tương đương.

### 5.1. Kiểm tra tính tương đương

Trước khi so sánh, hãy hỏi:
- Cùng loại request/job chưa?
- Cùng đơn vị và aggregation chưa?
- Cùng số instance hoặc đã normalize chưa?
- Cùng resource quota và concurrency chưa?
- Cùng artifact/runtime/config chưa?
- Có thay đổi sampling hoặc instrumentation không?
- Khoảng thời gian có cùng đặc điểm traffic không?

Nếu câu trả lời là không, cần điều chỉnh cohort hoặc ghi rõ khác biệt.

### 5.2. So sánh theo nhiều chiều

Không chỉ xem tổng service. Hãy drill down theo:
- Instance/pod/host.
- Endpoint/operation.
- Region/zone.
- Request size class.
- Dependency.
- Runtime version.
- Config generation.
- Worker pool hoặc queue.
- Error category.

Một instance bất thường có thể bị che khi lấy trung bình toàn fleet.

### 5.3. So sánh rate và tổng count

Nếu traffic tăng gấp đôi, tổng error count có thể tăng dù error rate không đổi. Ngược lại, error count nhỏ có thể tương ứng error rate lớn khi traffic rất thấp.

Luôn xem count, rate và denominator. Khi denominator bằng zero hoặc quá nhỏ, tỷ lệ có thể không có ý nghĩa thống kê.

### 5.4. So sánh phân bố và tail

Latency median ổn định nhưng p99 tăng có thể cho thấy chỉ một nhóm request bị ảnh hưởng. Cần xem histogram, trace mẫu, kích thước input và dependency path của nhóm tail đó.

Không nên kết luận toàn service chậm chỉ từ một outlier, cũng không nên bỏ qua tail nếu SLO quan tâm tới p99 hoặc timeout.

### 5.5. Baseline drift

Nếu baseline thay đổi dần, hãy xác định:
- Workload có thay đổi không?
- Có deployment hoặc config change không?
- Resource quota có thay đổi không?
- Dependency có tăng latency không?
- Instrumentation hoặc metric definition có đổi không?
- Có regression tích lũy hay capacity limit mới không?

Không cập nhật baseline tự động để hấp thụ mọi suy giảm, vì như vậy có thể biến regression thành trạng thái được xem là bình thường.

## 6. Đối chiếu metrics, logs, traces và profiles

Đối chiếu nhiều tín hiệu nghĩa là nối chúng bằng thời gian, component identity và operation context, rồi kiểm tra xem chúng có kể cùng một câu chuyện hay không.

### 6.1. Metrics chỉ ra nơi và thời điểm cần xem

Ví dụ metrics cho thấy p95 latency tăng ở endpoint A từ 200 ms lên 900 ms, trong khi endpoint B ổn định. Đây là dấu hiệu phạm vi, chưa phải nguyên nhân.

Bước tiếp theo là xem trace của endpoint A, log lỗi tương ứng và resource metrics của các dependency được gọi.

### 6.2. Trace phân rã latency

Một request trace có thể cho thấy:
- 40 ms ở ingress/queue.
- 30 ms xử lý nội bộ.
- 700 ms chờ database.
- 80 ms serialize/response.

Điều này thu hẹp vùng điều tra về database path, nhưng vẫn cần xem connection pool wait, database metrics, query plan hoặc network để biết vì sao span database kéo dài.

### 6.3. Logs xác nhận sự kiện

Logs có thể cho thấy cùng thời điểm:
- Connection pool bắt đầu timeout.
- Retry count tăng.
- Một config generation mới được activate.
- Dependency endpoint chuyển sang node khác.

Các sự kiện này giúp dựng timeline. Cần kiểm tra log có cùng request ID, instance và clock basis hay không.

### 6.4. Profile giải thích CPU path

Nếu CPU tăng, profile có thể cho thấy thời gian tập trung ở:
- Compression/serialization.
- Regex hoặc parser.
- Hashing/encryption.
- Retry loop.
- Lock contention.
- Allocation-heavy code.

Nếu trace cho thấy request chờ database nhưng profile CPU không tăng, đó là bằng chứng chống lại giả thuyết CPU-bound cho nhóm request đó.

### 6.5. Event timeline nối các thay đổi

Đặt deployment, config update, autoscaling, dependency failover và certificate rotation lên cùng timeline với metrics. Hãy kiểm tra sự cố bắt đầu trước hay sau thay đổi, có instance nào chưa nhận update và nhóm không bị thay đổi có gặp cùng triệu chứng không.

### 6.6. Sơ đồ đối chiếu tín hiệu

```mermaid
flowchart TD
    A["Triệu chứng: latency/error/resource"] --> B["Metrics: phạm vi và thời điểm"]
    B --> C["Trace: bước tốn thời gian"]
    B --> D["Logs: sự kiện và ngữ cảnh"]
    B --> E["Profiles: CPU/allocation/lock"]
    B --> F["Events: deploy/config/dependency"]
    C --> G["Timeline chung + giả thuyết"]
    D --> G
    E --> G
    F --> G
    G --> H["Kiểm tra bằng chứng ủng hộ và phản chứng"]
    H --> I["Kết luận có mức độ tin cậy"]
```

## 7. Tương quan không đồng nghĩa quan hệ nhân quả

Hai tín hiệu thay đổi cùng lúc có thể cùng chịu ảnh hưởng của yếu tố thứ ba. Ví dụ traffic tăng làm CPU và latency cùng tăng; điều đó chưa chứng minh CPU là nguyên nhân duy nhất gây latency.

### 7.1. Các mẫu diễn giải sai thường gặp

- CPU tăng cùng latency tăng, nên kết luận CPU là root cause.
- Deployment xảy ra trước incident, nên kết luận deployment gây lỗi.
- GC pause tăng cùng request timeout, nên kết luận GC là nguyên nhân.
- Error log xuất hiện nhiều, nên cho rằng lỗi log là lỗi chính.
- Một dependency span dài, nên cho rằng dependency đó có lỗi mà không xem pool wait hoặc network.
- Restart làm hệ thống hồi phục, nên kết luận memory leak đã được chứng minh.

Mỗi quan sát là một đầu mối. Cần tìm cơ chế có thể giải thích cả triệu chứng và các tín hiệu liên quan.

### 7.2. Kiểm tra thứ tự thời gian

Nguyên nhân giả định thường phải xuất hiện trước hoặc trong quá trình tạo ra hậu quả. Nếu latency bắt đầu tăng trước khi CPU tăng, CPU cao có thể là hệ quả của retry hoặc queue backlog.

Timestamp cần được đồng bộ hoặc hiểu rõ clock skew. Trong hệ thống phân tán, timestamp từ hai host có thể lệch nhau.

### 7.3. Tìm bằng chứng phản chứng

Một giả thuyết tốt phải có điều kiện có thể kiểm tra. Ví dụ giả thuyết “CPU-bound” dự đoán:
- CPU time trên mỗi request tăng.
- Profile tập trung ở code path cụ thể.
- Giảm workload hoặc tối ưu path đó có thể giảm latency.
- Dependency wait không chiếm phần lớn thời gian.

Nếu profile cho thấy phần lớn request đang blocked trên I/O và CPU thấp, giả thuyết CPU-bound yếu đi.

### 7.4. Counterfactual và can thiệp có kiểm soát

Có thể kiểm tra giả thuyết bằng:
- So sánh instance đã nhận và chưa nhận deployment.
- Tắt một feature ở staging hoặc canary.
- Giới hạn retry trong một nhóm thử nghiệm.
- Thay đổi pool size có kiểm soát.
- Replay cùng workload trên version cũ và mới.
- Dùng fault injection trong môi trường kiểm thử.

Can thiệp cần có phạm vi, rollback và metric đánh giá rõ. Không nên thay nhiều biến cùng lúc vì sẽ khó biết yếu tố nào tạo khác biệt.

## 8. Quy trình điều tra có cấu trúc

Một quy trình thống nhất giúp đội vận hành tránh nhảy ngay tới giải pháp.

### 8.1. Bước 1: Xác định triệu chứng và phạm vi

Ghi rõ:
- Người dùng hoặc operation nào bị ảnh hưởng?
- Bắt đầu lúc nào?
- Kéo dài bao lâu?
- Tỷ lệ ảnh hưởng là bao nhiêu?
- Có phải mọi instance/region không?
- Chỉ một loại input hay mọi workload?
- Có lỗi, timeout, latency hay throughput thay đổi?

Phân biệt triệu chứng quan sát được với lời giải thích đang giả định.

### 8.2. Bước 2: Chọn baseline tương ứng

Chọn baseline cùng workload, version, config, resource limit và time pattern. Nếu không có baseline tương đương, hãy nói rõ dữ liệu so sánh yếu ở điểm nào và dùng nhóm gần nhất có thể giải thích.

### 8.3. Bước 3: Dựng timeline

Ghép:
- Metric anomaly start.
- Log event.
- Trace timestamps.
- Deployment/config changes.
- Dependency incidents.
- Scaling/resource events.
- Runtime events như GC, JIT, worker restart.

Kiểm tra clock skew và độ trễ ingest của telemetry.

### 8.4. Bước 4: Đặt nhiều giả thuyết

Ví dụ latency tăng có thể do:
- Queue wait.
- CPU saturation.
- Lock contention.
- GC pause.
- Connection pool exhaustion.
- Dependency/network latency.
- Input size thay đổi.
- Retry amplification.
- Runtime configuration change.

Đừng giới hạn vào giả thuyết đầu tiên xuất hiện trên dashboard.

### 8.5. Bước 5: Dự đoán tín hiệu nếu giả thuyết đúng

Mỗi giả thuyết cần nêu:
- Metric nào phải thay đổi?
- Trace span nào phải dài hơn?
- Log/event nào có thể xuất hiện?
- Profile hoặc resource signal nào sẽ hỗ trợ?
- Nhóm nào bị ảnh hưởng và nhóm nào không?
- Điều gì sẽ bác bỏ giả thuyết?

### 8.6. Bước 6: Thu bằng chứng theo cùng phạm vi

Dùng cùng request type, instance, time window và generation khi có thể. Tránh so trace của một request với metrics tổng fleet mà không giải thích khác biệt phạm vi.

### 8.7. Bước 7: Thử nghiệm có kiểm soát

Nếu cần can thiệp, thay đổi một yếu tố tại một thời điểm trong canary/staging hoặc nhóm an toàn. Định nghĩa trước success metric, guardrail và rollback condition.

### 8.8. Bước 8: Kết luận và ghi giới hạn

Kết luận nên nêu:
- Triệu chứng đã xác nhận.
- Baseline và khoảng so sánh.
- Bằng chứng chính từ từng tín hiệu.
- Giả thuyết được ủng hộ hoặc bị loại.
- Mức độ tin cậy.
- Những điều chưa biết.
- Hành động đã thử và kết quả.
- Bước xác minh tiếp theo.

## 9. Ví dụ điều tra: latency tăng nhưng CPU không tăng

Giả sử p95 latency của một API tăng từ 250 ms lên 1,2 giây. CPU utilization vẫn quanh mức cũ, throughput không giảm nhiều và error rate bắt đầu tăng nhẹ.

### 9.1. Các giả thuyết

1. CPU-bound: code xử lý nội bộ tốn CPU hơn.
2. Dependency-bound: request chờ database hoặc service ngoài.
3. Pool saturation: request chờ connection trước khi gửi query.
4. Queue/scheduler delay: công việc chờ worker được chạy.
5. Retry amplification: retry làm tăng thời gian và tải.

### 9.2. Đối chiếu tín hiệu

| Tín hiệu | Quan sát minh họa | Ý nghĩa |
| --- | --- | --- |
| Metrics latency | p95 tăng mạnh, median tăng ít. | Có thể một nhóm request bị ảnh hưởng. |
| CPU per request | Gần như không đổi. | Chưa ủng hộ CPU-bound. |
| Queue wait | Tăng ở worker pool. | Có thời gian chờ trước khi xử lý. |
| Trace | Span chờ connection pool dài. | Thu hẹp về pool/dependency path. |
| Logs | Connection acquisition timeout xuất hiện. | Xác nhận pool có vấn đề. |
| Database metrics | Query duration tương đối ổn định. | Pool wait có thể là phần lớn latency. |
| Events | Config mới giảm pool size trước incident. | Đầu mối cần kiểm chứng. |

### 9.3. Kết luận có điều kiện

Các tín hiệu cùng chỉ về connection pool wait sau một thay đổi cấu hình. Điều này ủng hộ giả thuyết pool capacity giảm so với concurrency hiện tại. Tuy nhiên, cần xác nhận bằng cách so sánh generation cũ/mới hoặc rollback có kiểm soát, đồng thời kiểm tra connection leak và thay đổi workload.

Không nên chỉ tăng pool size ngay lập tức mà bỏ qua giới hạn database connection và tác động lên dependency.

## 10. Ví dụ điều tra: CPU và allocation cùng tăng

Một worker xử lý batch có CPU time và allocation rate tăng sau một release. Throughput giảm dù số job nhận vào gần như không đổi.

### 10.1. Đối chiếu

- Metrics cho thấy CPU/job và allocated bytes/job tăng.
- Trace cho thấy thời gian ở bước parse/transform dài hơn.
- Profile cho thấy allocation tập trung ở object trung gian và copy buffer.
- Logs không có dependency timeout.
- Event timeline cho thấy release mới thay đổi cách chuẩn hóa dữ liệu.

Các tín hiệu tạo thành giả thuyết rằng code path mới tạo nhiều object/copy hơn. Có thể kiểm tra bằng benchmark cùng input, profile trước/sau và canary với bản cũ.

### 10.2. Điều cần tránh

Không nên kết luận GC là nguyên nhân chỉ vì collection count tăng. GC có thể đang phản ứng với allocation tăng. Muốn biết GC có phải bottleneck cần xem pause, concurrent CPU, promotion, live set và phần thời gian thực tế bị dừng.

## 11. Chất lượng tín hiệu và giới hạn đo lường

Telemetry cũng là một hệ thống phần mềm và có thể sai, thiếu hoặc gây overhead.

### 11.1. Metric definition

Mỗi metric cần xác định:
- Tên và ý nghĩa.
- Unit.
- Counter/gauge/histogram.
- Reset behavior.
- Aggregation window.
- Label dimensions.
- Source và instrumentation version.

Metric cùng tên nhưng đổi unit hoặc cách tính có thể làm baseline mất ý nghĩa.

### 11.2. Cardinality

Label như request ID, user ID hoặc raw URL có thể tạo số lượng time series rất lớn. Điều này tăng storage/query cost và có thể lộ dữ liệu nhạy cảm.

Dùng label có tập giá trị giới hạn; đưa identifier duy nhất vào trace/log khi cần và kiểm soát retention/access.

### 11.3. Sampling bias

Trace hoặc log sampling có thể bỏ sót nhóm lỗi hiếm. Sampling chỉ theo request ngẫu nhiên có thể không giữ đủ các request chậm hoặc thất bại.

Có thể dùng tail-based sampling, error/latency-aware sampling hoặc tăng sampling tạm thời trong incident nếu hệ thống hỗ trợ và chi phí cho phép. Cần ghi rõ sampling policy khi diễn giải dữ liệu.

### 11.4. Clock skew và ingest delay

Timestamp event có thể đến từ nhiều host hoặc collector. Clock lệch và telemetry ingest trễ có thể làm thứ tự sự kiện nhìn sai.

Nên đồng bộ clock theo cơ chế nền tảng, ghi source timestamp và observed/ingest timestamp khi cần, đồng thời xem span parent-child để hiểu quan hệ nhân quả độc lập với thứ tự timestamp tuyệt đối.

### 11.5. Missing data

Không có metric/log/trace không đồng nghĩa sự kiện không xảy ra. Có thể do:
- Agent/collector lỗi.
- Sampling.
- Buffer overflow.
- Network partition.
- Process crash trước khi flush.
- Label hoặc query sai.
- Instrumentation không bao phủ path.

Hãy coi khoảng trống telemetry là giới hạn bằng chứng.

### 11.6. Instrumentation overhead

Metrics, tracing và profiling có thể tiêu thụ CPU, memory, network và storage. Instrumentation dày đặc có thể làm thay đổi workload đang đo.

Cần đo overhead, chọn sampling phù hợp và tránh bật profiler nặng trên toàn fleet nếu không cần thiết.

### 11.7. Dữ liệu nhạy cảm

Không đưa password, token, private data hoặc payload nhạy cảm vào metric label, span attribute hay log message. Dùng identifier có kiểm soát, redaction và access policy.

## 12. Dashboard, alert và baseline vận hành

Dashboard nên giúp người xem hiểu trạng thái, phạm vi và xu hướng thay vì chỉ xếp nhiều biểu đồ cạnh nhau.

### 12.1. Bố cục dashboard

Một dashboard runtime có thể chia:
- User-facing outcome: latency, throughput, errors, SLO.
- Capacity/saturation: CPU, memory, queue, connection pool.
- Runtime internals: GC, scheduler, threads, event loop, JIT.
- Dependencies: latency, errors, pool wait, network.
- Changes: deployment, config generation, scaling, failover.
- Breakdown: endpoint, region, instance, workload class.

Các biểu đồ nên dùng cùng time range hoặc cho phép đối chiếu rõ ràng.

### 12.2. Alert dựa trên triệu chứng và bối cảnh

Alert tốt thường gắn với impact:
- Error budget burn.
- Tail latency vượt SLO trong thời gian đủ dài.
- Queue backlog tăng và tuổi item vượt giới hạn.
- Dependency timeout ảnh hưởng request.
- Process restart hoặc crash loop.
- Memory pressure có nguy cơ OOM.

Một metric đơn lẻ vượt ngưỡng có thể chỉ là biến động bình thường. Alert cần có duration, scope, rate hoặc kết hợp tín hiệu tùy tình huống.

### 12.3. Baseline không thay thế SLO

Baseline cho biết điều thường xảy ra; SLO cho biết mức dịch vụ mong muốn. Nếu baseline hiện tại vốn đã không đạt SLO, không nên lấy baseline đó làm lý do hạ mục tiêu.

### 12.4. Alert fatigue

Quá nhiều cảnh báo không có action rõ làm giảm khả năng phản ứng. Hãy ưu tiên alert có impact, owner và runbook; dùng dashboard để khám phá thay vì biến mọi anomaly thành paging alert.

## 13. Thiết kế quy trình kết luận dựa trên bằng chứng

Một kết luận kỹ thuật nên có thể được người khác kiểm tra lại.

### 13.1. Hypothesis ledger

Có thể ghi từng giả thuyết theo cấu trúc:

```text
Hypothesis:
Expected signals if true:
Observed supporting evidence:
Observed contradicting evidence:
Scope and time window:
Test or intervention:
Result:
Confidence:
Remaining unknowns:
```

Cách ghi này giúp phân biệt dữ kiện, suy luận và điều chưa biết.

### 13.2. Mức độ tin cậy

Có thể dùng các mức mô tả:
- **Confirmed:** có thử nghiệm hoặc bằng chứng trực tiếp đủ mạnh, kết quả lặp lại.
- **Strongly supported:** nhiều tín hiệu độc lập cùng ủng hộ và chưa có phản chứng đáng kể.
- **Plausible:** giải thích được một phần triệu chứng nhưng còn thiếu bằng chứng.
- **Unlikely:** bằng chứng quan trọng mâu thuẫn với giả thuyết.
- **Unknown:** telemetry hoặc điều kiện chưa đủ để đánh giá.

Đây là quy ước giao tiếp, không phải xác suất thống kê mặc định. Nên ghi lý do cho mức tin cậy.

### 13.3. Phân biệt fact, inference và action

- Fact: p95 tăng trong khoảng thời gian X trên endpoint Y.
- Inference: thời gian chờ connection pool có vẻ đóng góp phần lớn tail latency.
- Action: thử rollback pool config trên một canary và so sánh.
- Result: p95 giảm, pool wait trở về baseline, workload không đổi đáng kể.

Viết tách các phần giúp người đọc không nhầm suy luận thành dữ kiện đã xác minh.

### 13.4. Kết luận có thể thay đổi

Khi có telemetry mới, giả thuyết có thể cần điều chỉnh. Kết luận tốt ghi thời điểm và bằng chứng hiện có, không khẳng định vượt quá dữ liệu. Sau incident, cập nhật instrumentation hoặc baseline nếu phát hiện thiếu tín hiệu.

## 14. Kiểm thử baseline và điều tra nhiều tín hiệu

Quy trình quan sát cũng cần được kiểm thử trước khi xảy ra incident.

### 14.1. Kiểm thử metric

- Unit và semantics chính xác.
- Counter reset được xử lý.
- Histogram bucket phù hợp với latency range.
- Denominator đúng khi tính rate.
- Label cardinality nằm trong giới hạn.
- Metric không biến mất khi component restart.

### 14.2. Kiểm thử trace và log correlation

- Trace context được truyền qua async boundary.
- Parent/child span đúng.
- Request/job ID nhất quán.
- Timestamp có timezone hoặc chuẩn thống nhất.
- Error path vẫn phát ra event cần thiết.
- Sampling policy không loại bỏ toàn bộ nhóm lỗi quan trọng.

### 14.3. Kiểm thử baseline

- Baseline chỉ lấy từ workload được xác định.
- Version/config/environment metadata được gắn.
- Cold start và steady state được phân biệt.
- Peak/off-peak được so sánh phù hợp.
- Thay metric definition tạo baseline version mới.
- Regression không tự động được hấp thụ thành normal range.

### 14.4. Kiểm thử incident scenario

Trong staging hoặc môi trường kiểm thử, tạo tình huống có kiểm soát:
- CPU saturation.
- Queue backlog.
- Dependency latency/timeout.
- Connection pool exhaustion.
- Allocation spike hoặc GC pressure.
- Worker starvation.
- Error burst.
- Config/deployment change.

Xác minh dashboard và trace giúp phân biệt được các tình huống, alert có impact phù hợp và runbook không dẫn tới kết luận dựa trên một tín hiệu đơn lẻ.

### 14.5. Kiểm thử overhead và failure mode

- Collector ngừng hoạt động.
- Exporter mất kết nối.
- Trace sampling tăng/giảm.
- Log buffer đầy.
- Metrics backend chậm.
- Profiler bật/tắt.
- Process crash trước khi flush.

Ứng dụng cần tiếp tục hoạt động theo policy khi observability backend gặp lỗi, trừ khi telemetry là thành phần bắt buộc của một yêu cầu an toàn cụ thể.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Baseline là một con số cố định." | Baseline phụ thuộc workload, time window, version, config và môi trường. |
| "Vượt baseline nghĩa là có incident." | Baseline mô tả điều thường thấy; cần xem impact, threshold và SLO. |
| "CPU tăng chứng minh CPU là root cause." | CPU có thể là nguyên nhân hoặc hệ quả của traffic, retry hay backlog. |
| "Latency trung bình ổn nghĩa là không có vấn đề." | Tail percentile có thể tăng mạnh dù median/average ít đổi. |
| "Hai biểu đồ cùng tăng chứng minh quan hệ nhân quả." | Chúng có thể cùng chịu ảnh hưởng của yếu tố thứ ba. |
| "Trace cho biết toàn bộ request." | Trace sampling và propagation có thể bỏ sót span/request. |
| "Không có log nghĩa là không có lỗi." | Collector, sampling, crash hoặc instrumentation có thể làm mất event. |
| "Profile CPU giải thích mọi latency." | Profile CPU không giải thích đầy đủ network, disk hoặc blocked wait. |
| "Lấy trung bình p95 từng instance là p95 toàn fleet." | Percentile không cộng/trung bình theo cách đó; cần histogram hoặc dữ liệu tổng hợp đúng. |
| "Metric càng nhiều càng tốt." | Cardinality, storage, query cost và privacy có thể trở thành vấn đề. |
| "Restart làm hệ thống hồi phục chứng minh có memory leak." | Restart thay đổi nhiều trạng thái; cần bằng chứng về growth và lifetime. |
| "Deployment xảy ra trước incident nên deployment gây lỗi." | Cần so sánh cohort, timeline và thử nghiệm để kiểm tra giả thuyết. |
| "Không có thay đổi code thì không thể có regression." | Workload, dependency, config, resource quota và external state cũng thay đổi. |
| "Cập nhật baseline để hết cảnh báo là đủ." | Baseline mới có thể che regression; cần giữ SLO và lịch sử. |

## 16. Bài tập tự kiểm tra

### Bài 1. Chọn baseline phù hợp

Một service xử lý request đọc cache và request truy vấn database. Latency của hai nhóm khác nhau rõ rệt.

- Có nên gộp thành một baseline không?
- Những dimension nào cần tách?
- Cần thống kê nào ngoài average?

**Gợi ý:** Tách theo operation/workload class và cache hit/miss; xem median, tail percentile và histogram, đồng thời giữ traffic denominator.

### Bài 2. Latency tăng, CPU ổn định

p95 latency tăng nhưng CPU per request không đổi. Trace cho thấy span chờ dependency dài hơn.

- Giả thuyết nào được ủng hộ?
- Cần kiểm tra metrics/logs nào tiếp?
- Vì sao chưa thể kết luận dependency server là root cause?

**Gợi ý:** Dependency-bound hoặc pool/network wait. Kiểm tra pool wait, connection count, network, dependency server metrics và trace span; thời gian chờ có thể xảy ra trước khi request tới server.

### Bài 3. CPU và GC cùng tăng

CPU utilization và collection count cùng tăng sau một release.

- Những giả thuyết nào có thể giải thích?
- Profile cần tìm điều gì?
- Dữ liệu nào phân biệt allocation tăng với GC là bottleneck?

**Gợi ý:** Allocation-heavy code, workload tăng hoặc GC pressure. Xem allocation bytes/job, allocation sites, pause time, live set và CPU trong collector.

### Bài 4. Deployment và incident

Một deployment xảy ra trước khi error rate tăng. Một số instance mới lỗi, instance cũ không lỗi.

- Đây là bằng chứng gì?
- Cần so sánh các cohort nào?
- Thử nghiệm nào có thể tăng độ tin cậy?

**Gợi ý:** Cohort correlation mạnh hơn sự trùng thời gian đơn thuần. So artifact/config/dependency và workload; canary rollback hoặc traffic shift có kiểm soát giúp kiểm tra.

### Bài 5. Percentile tổng hợp

Mỗi instance báo p95 latency. Dashboard lấy trung bình các p95 để hiển thị fleet p95.

- Cách tổng hợp này có vấn đề gì?
- Cần thu loại dữ liệu nào?
- Khi traffic giữa instance khác nhau thì cần chú ý gì?

**Gợi ý:** Percentile không tuyến tính; trung bình percentile không phải percentile tổng. Dùng histogram bucket/count hoặc raw samples; weighted distribution phải phản ánh số request.

### Bài 6. Missing telemetry

Trong lúc incident, trace backend không có trace của request lỗi nhưng error counter tăng.

- Có thể giải thích khoảng trống bằng những nguyên nhân nào?
- Có nên xem thiếu trace là bằng chứng request không đi qua path đó?
- Cần kiểm tra instrumentation nào?

**Gợi ý:** Sampling, exporter outage, propagation failure, buffer drop hoặc crash. Không; kiểm tra trace context, sampling policy, collector health và error-path instrumentation.

### Bài 7. Tương quan hay nhân quả

Traffic, CPU và latency cùng tăng vào giờ cao điểm. CPU profile cho thấy code xử lý vẫn như cũ, queue wait tăng.

- Yếu tố nào có thể là nguyên nhân gần?
- CPU tăng có thể là hệ quả nào?
- Cần thử nghiệm gì để xác nhận capacity limit?

**Gợi ý:** Queue backlog do arrival rate vượt service rate có thể làm latency tăng. CPU có thể tăng do nhiều việc hơn; thử load test có kiểm soát và so throughput/queue/latency khi tăng capacity.

### Bài 8. Viết kết luận

Một trace chậm, một log timeout và một deployment gần thời điểm incident cùng xuất hiện.

- Fact nào đã xác nhận?
- Inference nào còn cần kiểm tra?
- Kết luận nên ghi confidence và unknowns ra sao?

**Gợi ý:** Tách sự kiện quan sát được khỏi nguyên nhân giả định; đối chiếu cùng request/instance/time window, kiểm tra dependency và deployment cohort, ghi rõ bằng chứng phản chứng và giới hạn telemetry.

## Ghi nhớ

- Baseline mô tả hành vi thường thấy trong điều kiện cụ thể, không phải một con số chung cho mọi workload.
- Baseline khác threshold, SLO và capacity limit; không dùng baseline xấu để hạ mục tiêu dịch vụ.
- Metrics, logs, traces, profiles và events trả lời những câu hỏi khác nhau và cần được đối chiếu.
- Latency, traffic, errors và saturation là điểm bắt đầu hữu ích; runtime còn có CPU, memory, GC, scheduler, queue, I/O và network signals.
- Dùng histogram và percentile phù hợp để nhìn tail; không lấy trung bình các percentile để tạo percentile tổng.
- Chuẩn hóa theo request/job và so sánh cùng scope, workload, version, config và time window.
- Tương quan không chứng minh nhân quả; cần timeline, giả thuyết, dự đoán, bằng chứng phản chứng và thử nghiệm có kiểm soát.
- Sampling, cardinality, clock skew, missing telemetry và instrumentation overhead là giới hạn cần ghi rõ.
- Kết luận nên phân biệt fact, inference, action, result, confidence và unknowns.
- Baseline và observability cần được kiểm thử, version hóa và cập nhật có kiểm soát để không che giấu regression.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
