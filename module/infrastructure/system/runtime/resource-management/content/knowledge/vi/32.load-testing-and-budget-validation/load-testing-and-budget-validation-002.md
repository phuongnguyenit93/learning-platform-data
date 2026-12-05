# Đo baseline sau warm-up và cố định điều kiện so sánh

Baseline là bộ kết quả đo đại diện cho hành vi của ứng dụng trong một workload và môi trường được xác định rõ. Nó dùng làm mốc để so sánh thay đổi code, JVM flags, container limits, connection pool, queue hoặc dependency. Một baseline đáng tin cậy phải được đo sau warm-up, khi hệ thống đã đạt trạng thái ổn định đủ lâu, và phải giữ các điều kiện so sánh nhất quán giữa các lần chạy.

Nếu đo ngay sau startup, số liệu có thể phản ánh class loading, JIT compilation, cache lạnh, connection creation và allocation ban đầu thay vì hành vi steady state. Nếu lần chạy sau dùng dataset, concurrency, CPU quota hoặc dependency khác, chênh lệch kết quả không thể quy hoàn toàn cho thay đổi đang thử nghiệm. Vì vậy, cần xác định trước workload, môi trường, warm-up criteria, measurement window, metric và cách lặp lại.

## 1. Baseline trả lời câu hỏi nào?

Một baseline tốt trả lời:
- Với workload cụ thể, service đạt throughput bao nhiêu?
- Latency p50/p95/p99 và error ratio là bao nhiêu?
- CPU, heap, allocation, GC, direct memory và thread sử dụng thế nào?
- Connection pool, executor và queue có saturation không?
- Mức sử dụng tài nguyên trên mỗi request hoặc mỗi transaction là bao nhiêu?
- Kết quả biến động giữa các lần chạy đến mức nào?
- Thay đổi mới cải thiện hay làm xấu metric nào, với độ tin cậy ra sao?

Baseline không phải một con số cố định cho mọi môi trường. Nó gắn với phiên bản ứng dụng, cấu hình, dataset, traffic mix, topology và thời điểm đo. Khi một trong các yếu tố này thay đổi đáng kể, cần ghi nhận baseline mới hoặc đánh dấu lần so sánh không tương đương.

### 1.1. Baseline khác capacity test

| Loại kiểm thử | Mục tiêu | Kết quả chính |
| --- | --- | --- |
| Baseline | Ghi lại hành vi trong điều kiện chuẩn đã chọn | Throughput, latency, error và resource footprint |
| Load test | Kiểm tra ứng dụng ở một mức tải dự kiến | SLO và resource behavior dưới tải |
| Stress test | Tìm giới hạn khi tăng tải vượt mức dự kiến | Saturation point, failure mode, recovery |
| Capacity test | Tìm tải tối đa thỏa SLO và ngân sách tài nguyên | Sustainable throughput/capacity |
| Soak test | Chạy tải lâu để tìm xu hướng tích lũy | Leak, drift, pool/queue growth, degradation |

Một baseline có thể được đo tại mức tải đại diện, sau đó dùng làm điểm tham chiếu cho load/capacity test. Không nhầm baseline của một workload nhỏ với capacity tối đa của hệ thống.

## 2. Xác định điều kiện so sánh trước khi chạy

Trước khi chạy benchmark, ghi lại một test manifest. Manifest mô tả các yếu tố phải giữ nguyên và các yếu tố được phép thay đổi.

### 2.1. Phiên bản ứng dụng và runtime

Cố định:
- Git commit hoặc artifact digest.
- Build profile và compiler options.
- JDK vendor, version và build number.
- JVM flags: heap, GC, JIT, container support, direct memory, stack size.
- Framework/library versions.
- Native libraries, agents và profiler.
- Feature flags và application configuration.
- Logging level và telemetry instrumentation.

Không so sánh hai build nếu một build có debug logging hoặc profiler nặng hơn mà không ghi rõ. Những thay đổi instrumentation cũng có thể làm baseline khác đi.

### 2.2. Hạ tầng và giới hạn tài nguyên

Ghi lại:
- CPU model/architecture và số core khả dụng.
- Container CPU request/limit và cgroup quota.
- Container memory request/limit.
- JVM heap max và các cap native quan trọng.
- OS/kernel và cgroup version.
- Pod/VM instance type, node class và storage.
- Network path, bandwidth và latency.
- Number of replicas và autoscaling policy.
- File descriptor/PID limits.
- Placement/affinity và co-location với workload khác.

CPU quota, noisy neighbor hoặc memory pressure từ node có thể làm kết quả khác dù code không đổi. Nếu chạy trên Kubernetes, cố định resource requests/limits và số replica trong phép so sánh; nếu autoscaling được bật có chủ đích, phải ghi rõ policy và quan sát replica count theo thời gian.

### 2.3. Dataset và trạng thái dữ liệu

Cố định:
- Dataset snapshot/version.
- Kích thước bảng/index/cache.
- Phân bố key và payload size.
- Tỷ lệ read/write/update/delete.
- Data skew và hot keys.
- Cache state: cold, warm hay preloaded.
- Database schema, index và statistics.
- Message backlog và partition assignment.
- File size/distribution nếu workload dùng file.

Cùng số lượng row chưa chắc là cùng workload nếu phân bố key, index selectivity hoặc cache hit ratio khác nhau. Nên dùng snapshot hoặc fixture tái tạo được.

### 2.4. Workload và traffic mix

Ghi lại:
- Request/operation mix.
- Payload size distribution.
- Arrival rate hoặc concurrency.
- Think time nếu có.
- Burst pattern và ramp profile.
- Read/write ratio.
- Authentication/session behavior.
- Retry policy.
- Connection reuse/keep-alive.
- Tenant/partition distribution.

Dùng cùng workload script và seed. Không sửa load generator giữa hai lần chạy mà không tạo phiên bản test mới.

### 2.5. Dependency và network

Ghi lại:
- Database version, pool size, query plan và dataset.
- HTTP dependency version/configuration.
- Broker version, partition count, consumer group và prefetch.
- Cache configuration và hit ratio.
- DNS/TLS/connect behavior.
- Network latency và packet loss.
- Rate limit hoặc quota của dependency.
- Test doubles/stubs nếu có.

Nếu dependency dùng chung với workload khác, kết quả có thể nhiễu. Ưu tiên môi trường cô lập hoặc đo tải nền để biết mức nhiễu.

## 3. Test manifest: lưu điều kiện để tái lập

Một manifest giúp người khác chạy lại đúng phép đo. Ví dụ:

~~~yaml
run_id: baseline-api-2026-12-05-a
application:
  artifact: sha256:example-digest
  commit: 4f8c2a1
  jdk: "21.0.x"
  flags_profile: "prod-baseline-v3"
infrastructure:
  cpu_limit: "2"
  memory_limit: "2Gi"
  replicas: 2
  node_class: "compute-standard"
dataset:
  snapshot: "orders-fixture-v7"
  records: 500000
  cache_state: "warm"
workload:
  profile: "checkout-mix-v4"
  arrival_rate_per_second: 120
  duration: "15m"
  payload_profile: "p50-2KiB-p95-16KiB"
warmup:
  minimum_duration: "5m"
  steady_state_window: "2m"
measurement:
  duration: "15m"
  repetitions: 5
~~~

Các giá trị trên chỉ minh họa. Manifest thực tế cần có thêm dependency versions, query mix, load generator version, clock/timezone, scrape interval, measurement labels và test operator.

### 3.1. Không ghi secret vào manifest

Manifest nên lưu tên secret reference hoặc version identifier, không lưu password, token, private key hay connection string có credential. Có thể lưu config digest để xác nhận cấu hình giống nhau mà không lộ giá trị nhạy cảm.

### 3.2. Version hóa workload

Đặt version cho kịch bản tải, dữ liệu và script. Một thay đổi nhỏ trong request mix hoặc payload size có thể làm CPU, allocation và database work thay đổi đáng kể.

## 4. Warm-up là gì?

Warm-up là giai đoạn chạy workload trước khi bắt đầu measurement để hệ thống đi qua các hoạt động startup và đạt trạng thái gần steady state.

Trong Java, startup/warm-up có thể bao gồm:
- Class loading và verification.
- JIT compilation và code cache population.
- Framework initialization và dependency injection.
- Connection pool creation.
- DNS/TLS/session establishment.
- Cache population.
- Lazy initialization.
- Allocator arena/chunk growth.
- GC adaptation theo allocation pattern.
- Loading configuration và metadata.

Nếu đo quá sớm, latency và CPU có thể cao hơn hoặc thấp hơn steady state tùy hoạt động startup. Cần định nghĩa warm-up bằng cả thời gian tối thiểu và điều kiện ổn định, không chỉ đợi một khoảng cố định.

### 4.1. Warm-up duration không phải con số phổ quát

Một ứng dụng nhỏ có thể ổn định sau vài phút; ứng dụng có nhiều route, JIT-heavy code, cache lớn hoặc connection pool lớn có thể cần lâu hơn. Warm-up duration phải được xác định qua quan sát và giữ nhất quán cho các lần so sánh.

### 4.2. Warm-up phải dùng workload đại diện

Nếu chỉ gọi health endpoint, JIT và cache cho đường xử lý chính có thể chưa warm. Dùng cùng request mix hoặc một warm-up profile gần với workload đo. Nếu có route hiếm nhưng quan trọng, đưa nó vào warm-up có kiểm soát.

### 4.3. Không tính warm-up vào measurement

Tách rõ:
1. Startup.
2. Warm-up.
3. Steady-state validation.
4. Measurement.
5. Cooldown/cleanup.

Lưu metrics trong toàn bộ quá trình để hiểu warm-up đã kết thúc lúc nào, nhưng đánh dấu measurement window riêng. Không xóa dữ liệu warm-up khỏi hồ sơ; chỉ không gộp nó vào kết quả baseline steady state.

## 5. Xác định steady state sau warm-up

Steady state là khoảng thời gian mà các metric quan trọng dao động trong phạm vi bình thường, không có xu hướng tăng/giảm liên tục và workload đã đạt mức mục tiêu.

Không có một metric duy nhất xác định steady state. Nên theo dõi nhiều tín hiệu:
- Throughput/arrival rate ổn định.
- Request mix và payload distribution ổn định.
- Latency không còn xu hướng giảm do JIT/cache warm-up.
- CPU usage và throttling ổn định.
- Allocation rate ổn định theo workload.
- Heap occupancy sau GC không tăng đều.
- GC frequency/pause không có xu hướng drift.
- Connection pool active/idle và pending ổn định.
- Executor queue depth/age không tăng liên tục.
- Cache hit ratio ổn định.
- Dependency latency và error rate ổn định.

### 5.1. Dùng cửa sổ ổn định

Có thể chia thời gian thành các cửa sổ, ví dụ mỗi cửa sổ 1–2 phút, rồi so sánh:
- Mean/median throughput.
- p95 latency.
- CPU cores consumed.
- Allocation bytes/second.
- Post-GC heap occupancy.
- Queue depth/oldest age.
- Connection acquire p95.

Nếu các giá trị thay đổi nhỏ quanh baseline và không có slope đáng kể trong vài cửa sổ liên tiếp, có thể bắt đầu measurement.

Ngưỡng ổn định cần được định nghĩa theo workload. Ví dụ, yêu cầu throughput giữa ba cửa sổ liên tiếp nằm trong ±3% và p95 không có trend giảm đáng kể. Đây là ví dụ policy, không phải quy tắc áp dụng cho mọi service.

### 5.2. Không đợi queue về 0 nếu workload có steady backlog hợp lệ

Trong hệ thống streaming hoặc consumer liên tục, queue có thể có backlog bình thường. Điều cần kiểm tra là queue depth/age không tăng không kiểm soát và arrival rate cân bằng với completion rate. Steady state không đồng nghĩa tất cả queue phải rỗng.

### 5.3. GC cần ổn định theo chu kỳ

Không nhất thiết phải ép Full GC trước khi đo. Full GC làm thay đổi heap state, pause và cache locality, khiến điều kiện không giống production. Thay vào đó:
- Chạy đủ lâu để quan sát nhiều chu kỳ GC đại diện.
- So sánh post-GC live set.
- Theo dõi allocation và promotion.
- Ghi nhận collector và flags.
- Không gọi System.gc() chỉ để làm heap usage thấp trước baseline.

### 5.4. Khi không đạt steady state

Nếu throughput, queue age, memory hoặc latency tiếp tục drift:
- Kiểm tra workload generator có ramp ổn định không.
- Kiểm tra cache đang tiếp tục warm.
- Kiểm tra GC hoặc compilation.
- Kiểm tra dependency throttling.
- Kiểm tra autoscaling/replica change.
- Kiểm tra memory leak hoặc queue backlog.
- Dừng run và ghi rõ steady state không đạt; không tự chọn một đoạn thuận lợi làm baseline.

## 6. Open workload và closed workload

Cách phát tải ảnh hưởng kết quả latency và saturation.

### 6.1. Closed workload

Closed workload giữ số client/concurrency cố định. Một client thường gửi request, chờ response rồi mới gửi tiếp.

Ưu điểm:
- Dễ mô phỏng số user đồng thời.
- Dễ kiểm soát concurrency.
- Phù hợp một số workload tương tác.

Hạn chế:
- Khi service chậm, client tự giảm tốc độ gửi request.
- Arrival rate giảm theo response time.
- Có thể che saturation và tạo coordinated omission.

### 6.2. Open workload

Open workload phát request theo arrival rate độc lập với response time của server, ví dụ 100 request/giây.

Ưu điểm:
- Mô phỏng traffic đến theo tốc độ định trước.
- Phát hiện backlog và saturation khi service không theo kịp.
- Phù hợp kiểm tra capacity theo arrival rate.

Hạn chế:
- Cần giới hạn pending requests và memory của load generator.
- Khi service chậm, backlog phía client có thể tăng.
- Cần policy khi generator không thể giữ đúng arrival rate.

### 6.3. Chọn model phù hợp

| Câu hỏi | Model gợi ý |
| --- | --- |
| Bao nhiêu user đồng thời với think time? | Closed workload |
| Hệ thống chịu được 500 request/giây không? | Open workload |
| Queue tăng khi arrival vượt service rate? | Open workload |
| Tương tác theo session và người dùng chờ response? | Closed workload hoặc hybrid |
| Cần kiểm tra overload behavior? | Open workload có rate ramp |

Ghi rõ model trong manifest. Không so sánh kết quả open-load với closed-load như cùng một điều kiện.

### 6.4. Tránh coordinated omission

Coordinated omission xảy ra khi load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất. Khi server bị chậm, generator cũng gửi ít request hơn, khiến histogram bỏ sót khoảng thời gian mà request lẽ ra phải đến và phải chờ.

Cách giảm:
- Dùng open-loop/constant-arrival-rate khi mục tiêu là kiểm tra arrival rate.
- Chọn công cụ có correction cho coordinated omission nếu dùng closed-loop.
- Ghi scheduled time và actual start time.
- Tách queue delay phía load generator khỏi service latency.
- Kiểm tra generator có giữ được target arrival rate không.

Không chỉ tin latency histogram nếu generator bị nghẽn hoặc không phát đủ tải.

## 7. Cố định tải và load generator

Load generator cũng là một hệ thống có CPU, memory, network và connection limit.

Cần theo dõi:
- CPU utilization và throttling.
- Memory và GC.
- Network throughput.
- Open sockets và ephemeral ports.
- Active/pending virtual users.
- Request scheduled vs actually sent.
- Client-side queue.
- Client errors/timeouts.
- Connection reuse.
- DNS/TLS behavior.

Nếu generator CPU 100% hoặc network bão hòa, server có thể trông như đang chịu tải thấp hơn mục tiêu. Dùng generator riêng hoặc nhiều generator có capacity đã kiểm tra.

### 7.1. Không đặt generator trên cùng node nếu gây nhiễu

Nếu load generator và server cùng node, chúng cạnh tranh CPU, memory, network và disk. Có thể dùng topology riêng hoặc cố định placement để giảm nhiễu. Nếu mục tiêu là test cả node-level contention, ghi rõ đó là một phần của scenario.

### 7.2. Kiểm tra target arrival rate thực tế

So sánh:
- Target scheduled rate.
- Actual request start rate.
- Server received rate.
- Completed rate.
- Error/retry rate.
- In-flight requests.

Nếu actual start rate thấp hơn target, kết quả không đại diện cho tải dự kiến. Không coi số request hoàn tất thấp là throughput limit của server nếu generator không phát đủ.

## 8. Bộ metric baseline cho runtime resources

Baseline nên ghi cả hiệu năng và resource footprint. Tối thiểu cần những nhóm sau.

### 8.1. Throughput và latency

- Requests/operations per second.
- Completed throughput.
- p50/p90/p95/p99 latency.
- Error ratio theo loại lỗi.
- Timeout/retry ratio.
- Queue wait và dependency latency.
- Payload size distribution.

Không chỉ lưu average latency. Tail latency thường phản ánh pool wait, GC pause, lock contention và queue saturation.

### 8.2. CPU

- Process/container CPU seconds và cores consumed.
- CPU quota utilization.
- Throttled periods/time.
- Runnable thread count.
- CPU profile/hot methods khi cần.
- CPU per request/transaction.

CPU per operation:

~~~text
CPU cost per operation
    = CPU seconds consumed / completed operations
~~~

So sánh trong cùng measurement window và cùng workload. Nếu completed operations gần 0 hoặc có retry amplification, ratio cần được diễn giải cẩn thận.

### 8.3. Heap và GC

- Heap used/committed/max.
- Post-GC live set.
- Allocation bytes/second.
- GC count và pause duration.
- Full/concurrent cycle count theo collector.
- Promotion rate.
- GC CPU hoặc mutator utilization nếu có.

Không dùng heap used tức thời làm kết luận leak. Ghi cả post-GC trend và allocation rate.

### 8.4. Off-heap và native

- Direct/mapped buffer pool bytes.
- Native Memory Tracking categories nếu bật.
- Process RSS.
- Container cgroup memory usage/limit.
- Native allocation failure.
- Netty allocator active/reserved metrics nếu dùng.
- Memory headroom.

Heap có thể ổn định trong khi direct/native memory tăng. Baseline cần lưu cả JVM và cgroup view.

### 8.5. Thread, executor và queue

- Live platform thread count.
- Virtual thread count nếu có.
- Executor active/max workers.
- Queue depth/remaining capacity.
- Queue wait p95/p99 và oldest age.
- Rejected tasks.
- Blocked/runnable/waiting thread.
- Semaphore waiters.
- Task completion rate.

### 8.6. File, socket và connection pool

- Open file descriptor count/limit.
- Socket count và state distribution.
- Connection pool active/idle/max.
- Pending acquire.
- Acquire latency p95/p99.
- Connection lease duration.
- Connect/reset/timeout errors.
- FD/socket growth rate.

### 8.7. Dependency và data plane

- Database query latency và throughput.
- Connection pool wait.
- HTTP dependency latency/error.
- Broker lag/unacked/prefetch.
- Cache hit/miss/eviction.
- Storage/network throughput.
- Retry rate và circuit breaker state.

Nếu dependency là bottleneck, baseline của application CPU có thể thấp dù end-to-end latency cao.

## 9. Measurement window và cách chạy lặp

Sau khi steady state được xác nhận, bắt đầu measurement window có độ dài cố định.

Ví dụ:
- Warm-up tối thiểu 5 phút.
- Xác nhận steady state trong 3 cửa sổ liên tiếp.
- Measurement 15 phút.
- Cooldown 2 phút.
- Lặp lại 5 lần.

Đây chỉ là mẫu. Chọn thời lượng đủ để bao phủ chu kỳ GC, periodic task, cache behavior và workload pattern.

### 9.1. Vì sao cần lặp lại?

Một lần chạy có thể bị ảnh hưởng bởi:
- Node noisy neighbor.
- JIT compilation còn sót.
- Background compaction/backup.
- Network jitter.
- GC timing.
- Cache variation.
- Dependency contention.
- Scheduler placement.

Chạy nhiều lần giúp ước lượng biến động. Nếu kết quả thay đổi mạnh giữa các lần, baseline chưa đủ ổn định hoặc môi trường chưa được kiểm soát.

### 9.2. Số lần chạy

Có thể bắt đầu với ít nhất 3–5 lần chạy độc lập cho benchmark thông thường. Với kết quả gần ngưỡng SLO hoặc có variance cao, cần nhiều lần hơn. Không có một số lần cố định đảm bảo độ tin cậy; quyết định dựa trên độ biến động và mức thay đổi tối thiểu cần phát hiện.

### 9.3. Nghỉ giữa các lần chạy

Sau một run:
- Dừng load generator.
- Chờ background queue/cleanup về trạng thái đã định.
- Khôi phục cache/data state theo test plan.
- Kiểm tra process/Pod không còn drift.
- Đảm bảo database/broker không còn backlog do run trước.
- Ghi nhận cooldown duration.

Không xóa cache hoặc restart giữa các run nếu production scenario cần warm cache liên tục. Điều quan trọng là cùng một policy cho tất cả run.

### 9.4. Thứ tự chạy A/B

Nếu so sánh build A và B, chạy theo thứ tự xen kẽ hoặc randomized để giảm ảnh hưởng thời gian và môi trường, ví dụ A-B-B-A hoặc random order. Không luôn chạy A vào buổi sáng và B vào giờ dependency bận hơn.

Nếu có thể, chạy trên hai environment tương đương hoặc dùng canary/paired runs với cùng fixture.

## 10. Tổng hợp thống kê và xác định biến động

Không chỉ lưu một con số trung bình. Với mỗi metric, ghi:
- Median giữa các lần chạy.
- Min/max hoặc range.
- Standard deviation hoặc coefficient of variation.
- Confidence interval khi phù hợp.
- p50/p95/p99 trong từng run.
- Số request/sample thực tế.
- Outlier và nguyên nhân đã biết.

### 10.1. Coefficient of variation

CV là độ lệch chuẩn chia trung bình:

~~~text
CV = standard deviation / mean
~~~

CV thấp cho thấy kết quả ít biến động tương đối; CV cao cho thấy run-to-run noise lớn. CV không phù hợp khi mean gần 0 hoặc phân phối có đặc tính bất thường; khi đó dùng median, IQR hoặc thống kê robust.

### 10.2. Không lấy trung bình các p99

p99 của mỗi run không nên được cộng rồi chia để tạo p99 tổng. Nếu có raw observations hoặc histogram buckets tương thích, tổng hợp phân phối theo đúng semantics. Nếu chỉ có quantile per-run, báo cáo median/range của p99 theo run và ghi rõ đó là thống kê giữa các run, không phải p99 gộp.

### 10.3. Confidence interval và sample size

Latency p99 cần đủ số lượng request để có ý nghĩa. Với 100 request, p99 gần như phụ thuộc vào một observation cuối và rất không ổn định. Tăng measurement duration hoặc traffic sample để tail percentile có đủ dữ liệu.

Có thể bootstrap confidence interval cho median/mean hoặc dùng phương pháp thống kê phù hợp với phân phối. Không báo precision giả tạo khi sample size thấp.

### 10.4. So sánh thay đổi tương đối

Ví dụ:
~~~text
relative change
    = (candidate - baseline) / baseline × 100%
~~~

Với latency thấp hơn là tốt hơn, giá trị âm là cải thiện. Với throughput cao hơn là tốt hơn, giá trị dương là cải thiện. Luôn ghi rõ hướng tốt/xấu của metric.

## 11. Kiểm soát các yếu tố làm sai phép so sánh

### 11.1. Autoscaling và replica count

Scale-out làm tổng capacity tăng và có thể giảm latency; scale-in làm tải trên mỗi replica tăng. Nếu baseline cần so sánh một instance, cố định replica count. Nếu muốn kiểm tra autoscaling, coi policy, trigger, stabilization window và max replicas là một phần workload scenario.

### 11.2. CPU throttling và node contention

Ghi quota và throttled time. Một run có throttling cao hơn run khác không thể so sánh CPU efficiency trực tiếp nếu không chuẩn hóa hoặc giải thích khác biệt.

### 11.3. GC và heap state

Cố định JDK, collector, heap flags và warm-up. Không ép System.gc() giữa các run để tạo heap trống nếu production không làm vậy. Ghi post-GC live set và GC event để hiểu state.

### 11.4. Cache state

Phân biệt rõ:
- Cold cache: cache rỗng sau restart/flush.
- Warm cache: cache đã được nạp bằng workload warm-up.
- Production-like cache: state được dựng từ snapshot hoặc traffic replay.

Không so sánh cold-cache baseline với warm-cache candidate.

### 11.5. Database plan và background jobs

Query plan có thể thay đổi do statistics, parameter distribution hoặc index. Background vacuum/compaction/backup có thể làm latency thay đổi. Ghi lại DB version, plan hash và background activity nếu ảnh hưởng workload.

### 11.6. Telemetry overhead

JFR, profiler, verbose logging, high-cardinality metrics và tracing có thể làm CPU/memory tăng. Cố định instrumentation profile giữa các run. Nếu đo overhead của telemetry, đó phải là một experiment riêng.

## 12. Baseline cho từng loại workload

### 12.1. CPU-bound

- Warm-up code path để JIT đạt trạng thái ổn định.
- Cố định CPU quota và core placement nếu có.
- Dùng input/data giống nhau.
- Đo operations/second và CPU seconds/operation.
- Theo dõi allocation và GC để tránh benchmark chỉ đo GC.
- Kiểm tra load generator không trở thành bottleneck.

### 12.2. I/O-bound

- Cố định dependency, network path và connection pool.
- Warm-up connection/TLS/DNS theo đúng scenario.
- Đo acquire wait, remote latency và local queue wait riêng.
- Giữ cùng concurrency/arrival rate.
- Theo dõi connection reuse và retry.

### 12.3. Memory/GC-bound

- Dùng dataset/payload distribution giống nhau.
- Chạy đủ lâu qua nhiều GC cycles.
- Ghi allocation rate và post-GC live set.
- Theo dõi direct/native và cgroup memory.
- Không chỉ đo heap used tại cuối run.

### 12.4. Queue/streaming workload

- Cố định partition count, prefetch, consumer count và backlog ban đầu.
- Đo arrival rate, completion rate, lag, oldest age và bytes.
- Chạy đủ lâu để quan sát backlog equilibrium.
- Không coi queue depth bằng 0 là điều kiện bắt buộc nếu steady backlog là bình thường.

### 12.5. Mixed workload

- Cố định tỷ lệ request class.
- Cố định tenant/key distribution.
- Đo latency theo operation class.
- Theo dõi resource contention giữa CPU, DB, HTTP và background tasks.
- Đo fairness và starvation, không chỉ throughput tổng.

## 13. Baseline report

Một report baseline nên có cấu trúc nhất quán:

| Nhóm | Nội dung |
| --- | --- |
| Identity | Run ID, commit, artifact digest, ngày giờ |
| Runtime | JDK, JVM flags, framework, collector |
| Infrastructure | CPU/memory quota, node, replica, OS/cgroup |
| Dataset | Snapshot, size, cache state, key/payload distribution |
| Workload | Model, arrival rate/concurrency, mix, duration |
| Warm-up | Duration, steady-state criteria và thời điểm đạt |
| Measurement | Start/end, repetitions, sample count |
| Performance | Throughput, p50/p95/p99, error/retry ratio |
| CPU | Cores consumed, throttling, CPU/op |
| Memory | Heap, post-GC live set, direct/native, RSS/cgroup |
| Runtime resources | Threads, FD, sockets, pools, queues |
| Dependencies | DB/HTTP/broker/cache latency và saturation |
| Variability | Median, range, CV/CI và outlier |
| Decision | Baseline accepted/rejected và lý do |

### 13.1. Ví dụ kết quả baseline

| Metric | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Throughput (req/s) | 118 | 121 | 119 | 119 |
| p95 latency (ms) | 142 | 139 | 145 | 142 |
| p99 latency (ms) | 280 | 271 | 291 | 280 |
| CPU cores consumed | 1.32 | 1.35 | 1.34 | 1.34 |
| Allocation (MiB/s) | 84 | 86 | 83 | 84 |
| Post-GC heap (MiB) | 410 | 414 | 412 | 412 |
| Pool pending (avg) | 0 | 0 | 1 | 0 |

Số liệu là ví dụ minh họa. Không suy luận statistical significance chỉ từ ba lần chạy; cần xem sample count, variance và mức thay đổi cần phát hiện.

## 14. Tiêu chí chấp nhận baseline

Baseline có thể được chấp nhận khi:
- Manifest đầy đủ và có thể tái lập.
- Warm-up hoàn tất theo tiêu chí đã định.
- Measurement window không có deploy/config change.
- Target load được phát đủ.
- Load generator không bão hòa.
- Replica count và dependency state đúng kịch bản.
- Metrics không có missing interval đáng kể.
- Không có background incident đã biết làm nhiễu.
- Run-to-run variance nằm trong ngưỡng chấp nhận hoặc được giải thích.
- Có đủ sample size cho percentile/SLO cần đánh giá.

Nếu không đạt, đánh dấu run invalid hoặc inconclusive và ghi nguyên nhân. Không loại outlier chỉ vì kết quả xấu; chỉ loại khi có nguyên nhân ngoài phạm vi test được chứng minh và ghi lại.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo ngay sau startup | JIT/cache/connection warm-up làm lệch baseline | Tách warm-up và measurement |
| Warm-up chỉ gọi health endpoint | Code path chính chưa warm | Dùng workload đại diện |
| Chỉ chờ đủ số phút | Có thể vẫn đang drift | Kiểm tra steady-state metrics |
| Dùng dataset khác nhau | Cache/query selectivity thay đổi | Snapshot/fixture versioned |
| Thay CPU quota hoặc replica count | Capacity khác nhau | Cố định hoặc ghi thành scenario |
| So sánh open và closed workload | Arrival behavior khác | Dùng cùng load model |
| Load generator bị nghẽn | Server nhận thiếu tải | Đo generator và actual arrival rate |
| Coordinated omission | Tail latency bị đánh giá thấp | Open-loop hoặc correction |
| Chỉ chạy một lần | Nhiễu môi trường chi phối | Repeated runs |
| Lấy average của p99 | Percentile tổng hợp sai | Histogram hoặc báo per-run distribution |
| Ép Full GC trước đo | Heap state không production-like | Đo post-GC trend tự nhiên |
| Không tính telemetry overhead | So sánh instrumentation khác nhau | Cố định profiling/metrics profile |
| Chọn bỏ outlier tùy ý | Kết quả thiên lệch | Quy tắc loại run được định trước |
| Không lưu manifest | Không tái lập được | Version hóa test conditions |

## 16. Checklist đo baseline sau warm-up

- [ ] Ghi commit/artifact digest và JDK/runtime versions.
- [ ] Ghi JVM flags, GC, heap và native caps.
- [ ] Cố định CPU/memory request-limit, replica và node class.
- [ ] Cố định dataset, cache state và dependency configuration.
- [ ] Version hóa workload script, seed và payload distribution.
- [ ] Chọn open/closed workload phù hợp mục tiêu.
- [ ] Xác minh load generator đủ capacity.
- [ ] Định nghĩa warm-up workload và minimum duration.
- [ ] Định nghĩa steady-state criteria bằng nhiều metric.
- [ ] Tách startup, warm-up, measurement và cooldown.
- [ ] Đo throughput, latency percentiles và error/retry ratio.
- [ ] Đo CPU/quota/throttling và CPU per operation.
- [ ] Đo heap, post-GC live set, allocation, GC và native memory.
- [ ] Đo thread, executor, queue, FD, socket và connection pool.
- [ ] Cố định telemetry/profile và scrape settings.
- [ ] Chạy lặp lại đủ số lần và ghi variance.
- [ ] Lưu raw results, manifest và measurement window.
- [ ] Định nghĩa trước tiêu chí invalid/outlier.
- [ ] Chỉ chấp nhận baseline khi steady state và target load được xác nhận.

Baseline đáng tin cậy bắt đầu từ điều kiện có thể tái lập, không phải từ một biểu đồ đẹp. Hãy warm-up bằng workload đại diện, xác nhận steady state bằng throughput, latency, allocation, GC, queue và dependency metrics, rồi mới mở measurement window. Giữ cố định code, runtime, tài nguyên, dataset, cache, load model và telemetry; chạy lặp lại và báo cáo cả median lẫn biến động. Nhờ vậy, thay đổi hiệu năng có thể được đánh giá trên cùng một cơ sở và khác biệt do môi trường không bị nhầm thành cải thiện hoặc regression của ứng dụng.
