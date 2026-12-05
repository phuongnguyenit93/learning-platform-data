# Lập timeline và xác định tài nguyên bão hòa đầu tiên

## 1. Mục tiêu của việc lập timeline

Khi một dịch vụ chậm, timeout hoặc không nhận thêm công việc, nhiều chỉ số thường xấu đi cùng lúc. CPU có thể tăng, queue dài ra, connection pool đầy, GC chạy dày và client retry. Nếu chỉ nhìn dashboard tại thời điểm sự cố đạt đỉnh, rất dễ kết luận nhầm rằng chỉ số cao nhất là nguyên nhân đầu tiên.

Điều tra cạn tài nguyên cần trả lời ba câu hỏi theo thứ tự:

1. **Điều gì thay đổi trước khi sự cố bắt đầu?** Ví dụ traffic tăng, downstream chậm, deploy, cấu hình pool thay đổi hoặc một job nền bắt đầu.
2. **Tài nguyên hoặc capacity budget nào bão hòa đầu tiên?** Ví dụ CPU quota, worker slots, heap/native memory, file descriptors, socket, database connections hoặc queue capacity.
3. **Các triệu chứng sau đó lan truyền qua những thành phần nào?** Ví dụ pool waiters tăng, request latency tăng, timeout xuất hiện, retry tạo thêm tải và container bị OOM.

Timeline giúp đặt các sự kiện vào cùng trục thời gian để phân biệt trigger, điểm bão hòa đầu tiên và các hậu quả dây chuyền. Đây là cách điều tra dựa trên bằng chứng thay vì chọn một metric nổi bật rồi suy đoán.

## 2. Phân biệt trigger, bottleneck và symptom

Ba khái niệm này có liên quan nhưng không giống nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Trigger | Sự kiện làm hệ thống bắt đầu lệch khỏi trạng thái bình thường | Database latency tăng sau một thay đổi query plan |
| Tài nguyên bão hòa đầu tiên | Capacity budget đầu tiên chạm giới hạn hoặc bắt đầu tạo hàng chờ rõ rệt | Connection pool đạt maximum và pending acquisition tăng |
| Symptom | Biểu hiện quan sát được ở các tầng khác | API p99 tăng, timeout, retry, CPU tăng |

Một database chậm có thể là trigger. Connection pool của ứng dụng có thể là tài nguyên đầu tiên bão hòa. Request timeout và queue tăng có thể là symptom xuất hiện sau đó.

Cũng có trường hợp trigger và điểm bão hòa nằm trong cùng một thành phần. Ví dụ, một đợt traffic tăng đẩy CPU quota tới giới hạn; throttling xuất hiện trước khi request latency tăng.

Không mặc định metric có giá trị phần trăm cao nhất là bottleneck đầu tiên. CPU 95% có thể là hậu quả của retry storm; queue đầy có thể do downstream đã chậm trước đó. Cần xác định thứ tự thời gian và quan hệ cơ chế.

## 3. Xây dựng một trục thời gian đáng tin cậy

### 3.1. Chuẩn hóa timestamp

Tạo timeline chung theo UTC hoặc một timezone thống nhất. Mỗi mốc nên ghi:

- Timestamp sự kiện.
- Nguồn dữ liệu.
- Instance, pod, container hoặc process liên quan.
- Metric/event và giá trị.
- Độ chính xác của timestamp.
- Ghi chú về clock skew hoặc độ trễ thu thập.

Log từ nhiều máy có thể lệch đồng hồ. Kiểm tra NTP/chrony hoặc clock synchronization của node. Nếu clock lệch 2 giây, việc so sánh một pause 100 ms với request timeout có thể sai thứ tự.

Trong process, monotonic clock như System.nanoTime() phù hợp để đo elapsed duration. Nó không phải wall-clock timestamp và không thể so trực tiếp với timestamp của log. Khi cần đối chiếu, ghi cả wall-clock time và duration/monotonic measurement.

### 3.2. Phân biệt event time và observation time

Event time là lúc sự kiện xảy ra trong ứng dụng hoặc kernel. Observation time là lúc metrics/log pipeline nhận và hiển thị dữ liệu.

Metrics scrape mỗi 15 giây có thể chỉ cho biết CPU đã tăng trong một khoảng, không xác định chính xác giây đầu tiên. Log event có timestamp chính xác hơn nhưng có thể bị buffer hoặc gửi trễ. Alert firing time thường đến sau khi điều kiện đã tồn tại đủ lâu.

Ghi rõ nguồn của từng mốc. Không coi thời điểm alert gửi tới chat/on-call là thời điểm sự cố bắt đầu.

### 3.3. Chọn độ phân giải cửa sổ

Dùng cửa sổ phù hợp với tốc độ của sự cố:

- 1–5 giây cho spike ngắn nếu hệ thống có sampling đủ dày.
- 10–30 giây để xem sự thay đổi của request rate, pool waiters và queue.
- 1–5 phút để đánh giá xu hướng CPU, allocation, GC và backlog.
- 15–60 phút để so sánh baseline, lịch batch và thay đổi cấu hình.

Một scrape interval dài có thể bỏ lỡ burst vài giây. Ngược lại, lấy mẫu quá dày làm tăng chi phí metrics và tạo nhiều nhiễu. Giữ raw event/log để điều tra chi tiết khi cần.

### 3.4. Đánh dấu thay đổi hệ thống

Đưa các sự kiện sau vào timeline ngay cả khi chưa biết chúng có liên quan:

- Deploy, rollback, restart hoặc JVM restart.
- Thay đổi replica, autoscaling hoặc node replacement.
- Thay đổi CPU/memory limit, JVM flags hoặc pool size.
- Thay đổi feature flag, traffic routing hoặc rate limit.
- Batch, cron, backup, compaction hoặc migration bắt đầu/kết thúc.
- Downstream incident, network change hoặc database failover.
- Cấu hình retry, timeout hoặc circuit breaker thay đổi.

Thay đổi gần thời điểm sự cố là manh mối, chưa phải bằng chứng nguyên nhân.

## 4. Thu thập baseline trước khi xem sự cố

Cần biết trạng thái bình thường để nhận ra điểm bất thường. Với cùng loại workload, lưu baseline cho:

- Request rate, concurrency, p50/p95/p99 latency và error rate.
- CPU usage, CPU quota, throttling và run queue.
- Heap used, after-GC occupancy, allocation rate và GC pause.
- RSS, cgroup memory, direct memory và native memory nếu có.
- Platform thread count, virtual thread count nếu ứng dụng dùng, pids usage.
- File descriptor count và process open-file limit.
- Socket count, connection states và listen backlog.
- Active/idle/pending database hoặc HTTP connections.
- Executor active workers, queue depth, queue age và rejection.
- Disk throughput/latency, I/O pressure và network throughput/retransmits.

Baseline nên được phân nhóm theo giờ, ngày, loại request và tải tương ứng. Một batch chạy lúc nửa đêm có thể tạo GC/IO pattern khác hẳn traffic tương tác ban ngày.

Không lấy một giá trị trung bình duy nhất làm baseline cho mọi instance. Pod có traffic lệch, cache state khác hoặc node khác nhau có thể có mức sử dụng khác nhau.

## 5. Đọc đúng loại metric và tính delta

### 5.1. Gauge, counter và histogram

| Loại | Ví dụ | Cách đọc |
|---|---|---|
| Gauge | Heap used, active connections, queue depth | Giá trị tại thời điểm scrape |
| Counter | CPU seconds, GC count, bytes read, timeout total | Tính delta/rate giữa các mẫu |
| Histogram | Request latency, GC pause duration | Đọc phân bố và quantile theo cửa sổ |
| State/event | OOMKilled, restart, circuit open | Đối chiếu timestamp và lifecycle |

Không tính rate trực tiếp trên gauge. Không dùng giá trị counter tích lũy làm tốc độ tức thời.

Với counter, lấy hai mẫu C1 và C2 trong khoảng Δt:

\[
rate = \frac{C_2 - C_1}{\Delta t}
\]

Nếu counter reset do process restart, không coi delta âm là tốc độ âm. Bắt đầu baseline mới và dùng process/container identity để phân biệt incarnation.

### 5.2. Dùng percentile thay cho chỉ average

Average có thể che giấu một số instance hoặc request rất chậm. Đọc p95/p99 latency, max pause và queue age lâu nhất bên cạnh average.

Khi gộp histogram từ nhiều instance, phải cộng bucket/count/sum đúng cách rồi mới tính quantile. Không lấy trung bình các p99 riêng lẻ để tạo p99 toàn hệ thống.

### 5.3. Không gộp mất khác biệt giữa các instance

Một pod có thể bão hòa trong khi các pod khác còn rảnh. Dashboard tổng hợp có thể làm mức sử dụng trung bình trông bình thường.

Luôn có drill-down theo:

- Pod/container/process.
- Node/availability zone.
- Endpoint hoặc operation class.
- Tenant/workload class.
- Dependency hoặc pool name.

Giữ metric label có cardinality hữu hạn. Request ID và job ID nên nằm trong log/trace, không dùng làm label metric.

### 5.4. Ví dụ PromQL

Tên metric tùy exporter và phiên bản. Các biểu thức sau minh họa cách phân tích, cần thay bằng metric thực tế của hệ thống.

    rate(process_cpu_seconds_total[5m])

    rate(container_cpu_usage_seconds_total[5m])

    increase(container_cpu_cfs_throttled_periods_total[5m])
      /
    clamp_min(increase(container_cpu_cfs_periods_total[5m]), 1)

    histogram_quantile(
      0.99,
      sum by (le, service) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

    max by (pod) (jvm_threads_live_threads)

Đọc biểu thức cùng label và scope. Một số runtime dùng tên metric cgroup v2 hoặc exporter khác; nếu metric không tồn tại, kiểm tra pipeline trước khi kết luận giá trị bằng zero.

## 6. Lập timeline từ đầu đến cuối sự cố

### 6.1. Chọn mốc bắt đầu và kết thúc

Mốc bắt đầu có thể là:

- First deviation: metric đầu tiên lệch khỏi baseline.
- First user impact: request đầu tiên vi phạm SLO hoặc error rate tăng.
- First saturation: resource budget đầu tiên đạt giới hạn hoặc tạo waiter/backlog.

Ghi riêng cả ba mốc. Chúng thường không trùng nhau.

Mốc kết thúc không nhất thiết là lúc alert resolved. Ghi thời điểm resource usage trở về baseline, queue drain xong, error rate ổn định và retry/backlog không còn tăng.

### 6.2. Bảng timeline

Một dòng timeline nên ngắn và có bằng chứng:

| Thời điểm UTC | Thành phần | Quan sát | Diễn giải tạm thời |
|---|---|---|---|
| 10:02:00 | Ingress | Request rate tăng 40% | Tải đầu vào tăng |
| 10:02:15 | Database | Query p99 tăng | Dependency bắt đầu chậm |
| 10:02:25 | DB pool | Active đạt max, pending tăng | Pool bắt đầu bão hòa |
| 10:02:40 | API | Request p99 tăng | Caller phải chờ connection |
| 10:03:05 | API | Timeout tăng | Deadline bị tiêu thụ trong lúc chờ |
| 10:03:20 | Client | Retry tăng | Có nguy cơ khuếch đại tải |
| 10:04:00 | CPU | CPU tăng | Có thể là hậu quả của retry/serialization |
| 10:07:00 | Mitigation | Background concurrency giảm | Tải dependency giảm |
| 10:10:00 | DB pool | Pending về 0 | Pool phục hồi |
| 10:12:00 | API | p99 trở về baseline | User impact kết thúc |

Đây là ví dụ minh họa. Timeline thực tế phải dùng timestamp và dữ liệu của incident đang điều tra. Không điền mốc không có bằng chứng.

### 6.3. Đánh dấu mức độ chắc chắn

Có thể gắn nhãn cho từng dòng:

- **Observed**: trực tiếp thấy trong metric, log hoặc event.
- **Correlated**: thay đổi cùng thời điểm nhưng chưa chứng minh quan hệ.
- **Inferred**: suy luận dựa trên cơ chế và thứ tự.
- **Confirmed**: được kiểm chứng bằng thử nghiệm, trace hoặc thay đổi có kiểm soát.

Không chuyển một giả thuyết thành confirmed chỉ vì nó hợp lý.

## 7. Xác định tài nguyên bão hòa đầu tiên

Một resource thường được xem là bão hòa khi có cả giới hạn/capacity và dấu hiệu nhu cầu vượt khả năng phục vụ. Ví dụ, pool active đạt max cùng pending waiters tăng có ý nghĩa hơn chỉ thấy active connection cao.

| Tài nguyên | Dấu hiệu bão hòa | Dữ liệu cần đối chiếu |
|---|---|---|
| CPU | Usage chạm quota, throttling tăng, runnable work chờ | cpu.stat, cpu.max, cpuset, run queue |
| Heap/GC | After-GC live set cao/tăng, pause hoặc allocation stall tăng | GC logs/JFR, heap pools, allocation |
| Native/container memory | memory.current sát limit, pressure hoặc OOM event | cgroup memory, RSS, direct/native memory |
| Threads/PIDs | Thread count sát limit, tạo thread thất bại | JVM thread metrics, pids.current/max, RLIMIT |
| File descriptors | FD count sát soft/hard limit, open/socket lỗi | /proc/PID/fd, /proc/PID/limits |
| Sockets/network | Socket/backlog/ephemeral port hoặc retransmits tăng | ss, TCP metrics, conntrack và network stats |
| Connection pool | Active = max, pending/wait time tăng | Pool metrics, acquisition latency, DB latency |
| Executor/queue | Active workers đạt cap, queue age/depth/reject tăng | Executor metrics, task duration, queue bytes |
| Disk/I/O | I/O latency/pressure tăng, queue thiết bị dài | io.stat, PSI, device metrics |
| Downstream capacity | Dependency latency/error tăng trước caller wait | Trace, dependency metrics, connection lifecycle |

### 7.1. Quy tắc xác định mốc bão hòa đầu tiên

Với mỗi resource budget, tìm ba loại bằng chứng trong cùng khoảng thời gian:

1. **Capacity**: giới hạn cấu hình hoặc mức tối đa thực tế, chẳng hạn CPU quota, memory.max, pids.max, pool maximum hoặc queue capacity.
2. **Demand**: mức sử dụng tiến sát giới hạn hoặc chạm giới hạn, chẳng hạn active connection bằng maximum hay CPU usage plateau ở quota.
3. **Pressure**: nhu cầu không được phục vụ ngay, thể hiện qua waiter, queue age, throttling, rejection, allocation stall, OOM event hoặc lỗi tạo resource.

Mốc bão hòa đáng tin cậy là khoảng đầu tiên có capacity và demand chạm nhau cùng pressure tăng. Nếu chỉ có utilization cao mà không có waiter, throttling, backlog hoặc latency tăng, ghi nhận là near-saturation thay vì khẳng định đã bão hòa.

Không dùng một ngưỡng phần trăm chung cho mọi tài nguyên. Với pool, active = max và pending > 0 là bằng chứng trực tiếp. Với CPU quota, usage plateau cùng throttled time tăng là bằng chứng mạnh. Với memory, current sát hard limit kèm pressure/OOM events đáng tin hơn một heap gauge cao. Nếu scrape interval dài, ghi mốc trong một khoảng (ví dụ 10:02:15–10:02:30) thay vì khẳng định chính xác một giây.

Tài nguyên có thể là logical budget trong ứng dụng, không chỉ là CPU/RAM của máy. Worker slots, queue capacity, semaphore permits và connection pool đều là resource budget có thể bão hòa.

## 8. Điều tra CPU saturation

### 8.1. CPU usage và CPU throttling

CPU usage cao không tự động chứng minh CPU là bottleneck. So sánh CPU time thực tế với quota/cpuset, throttling, runnable threads và latency.

Trong container có CPU quota, usage có thể plateau gần số core được cấp. CPU throttling tăng cho thấy cgroup bị giới hạn CPU time trong các period. Cần xem cả cgroup leaf và ancestor.

### 8.2. Run queue và thread state

Nếu nhiều thread runnable nhưng không được schedule, CPU contention có thể làm request chờ. Thread dump giúp phân biệt RUNNABLE CPU work với BLOCKED/WAITING do lock hoặc I/O.

Một thread ở trạng thái RUNNABLE không có nghĩa nó đang dùng CPU liên tục; cần đối chiếu CPU profile/JFR hoặc sampling profiler.

### 8.3. CPU do ứng dụng hay do retry/GC?

So sánh CPU profile theo stack và thời điểm:

- Business computation hoặc serialization.
- GC worker/concurrent GC.
- Retry loop hoặc logging.
- Compression/encryption.
- Lock contention làm tăng spinning.
- Sidecar/process khác trong cùng cgroup.

Nếu CPU tăng sau khi timeout/retry tăng, CPU có thể là hậu quả khuếch đại tải. Tìm thay đổi đầu tiên trong timeline.

## 9. Điều tra heap, native memory và container memory

### 9.1. Heap pressure

Theo dõi heap used trước/sau GC, old-generation occupancy, allocation rate, pause và full collection. Heap used cao trước GC nhưng giảm về baseline sau GC có thể là allocation churn bình thường.

After-GC occupancy tăng qua nhiều chu kỳ cùng workload cần điều tra retained references, cache, queue và task lifetime. Heap dump hoặc JFR có thể giúp tìm dominator/path to GC roots.

### 9.2. Native và off-heap pressure

Heap ổn định nhưng RSS hoặc cgroup memory tăng có thể đến từ direct buffers, JNI/native libraries, thread stacks, mapped files hoặc page cache.

Đối chiếu BufferPoolMXBean, Native Memory Tracking nếu đã bật, process RSS, cgroup memory.current và memory.stat. Không quy mọi memory growth cho Java heap.

### 9.3. Container limit và OOM

Nếu memory.current tiến sát memory.max, headroom giảm nhanh hoặc memory.events OOM counters tăng, container có nguy cơ bị kernel OOM kill. Xác định đúng cgroup scope: container hay pod; kiểm tra ancestor và sidecar.

Exit code 137 chỉ gợi ý SIGKILL, không tự chứng minh cgroup OOM. Xác minh container state, pod events, kernel/runtime evidence và memory counters.

## 10. Điều tra threads, file descriptors và sockets

### 10.1. Thread/PID exhaustion

So sánh JVM live thread count với pids.current/max và process limits. Nếu thread count tăng dần, kiểm tra thread pool không giới hạn, task bị block, thread-per-request hoặc thread leak.

Lỗi unable to create native thread cũng có thể do thiếu native memory cho stack hoặc OS limit khác. Không kết luận chỉ từ một exception.

### 10.2. File descriptor exhaustion

Đếm FD của process và so sánh với soft/hard limit. Xem loại FD tăng: socket, file, pipe, eventfd hoặc log. Một FD leak thường thể hiện số lượng tăng theo thời gian và không giảm sau khi workload kết thúc.

Ví dụ lệnh Linux để chụp snapshot:

    cat /proc/<pid>/limits
    ls /proc/<pid>/fd | wc -l
    ls -l /proc/<pid>/fd

Không chạy lệnh liệt kê toàn bộ FD lặp dày trên process rất lớn nếu không cần; có thể tạo thêm overhead và output lớn.

### 10.3. Socket exhaustion

Kiểm tra số socket theo trạng thái, kết nối tới từng peer, listen backlog, ephemeral port usage, retransmits và connection churn. TIME_WAIT cao không đồng nghĩa socket leak; cần xem connection lifecycle, port range và pattern tạo/đóng kết nối.

Dùng ss hoặc công cụ hệ điều hành tương ứng trong đúng network namespace. Host-level socket count có thể khác container scope.

## 11. Điều tra pool, executor và queue saturation

### 11.1. Connection pool

Các tín hiệu quan trọng:

- Active connections chạm maximum.
- Pending borrowers/waiters tăng.
- Acquisition latency tăng.
- Connection hold time dài.
- Idle connections thấp hoặc bằng zero.
- Timeout khi lấy connection.

Pool đầy có thể do query chậm, transaction dài, connection leak hoặc concurrency tăng. Đối chiếu trace để biết thời gian bị giữ nằm ở query, lock, remote call hay code ứng dụng.

### 11.2. Executor và queue

Nếu active workers đạt maximum và queue depth/age tăng, executor đã hết khả năng nhận thêm công việc ngay. Rejected task tăng là tín hiệu admission control đang kích hoạt.

Queue depth thấp không chứng minh hệ thống khỏe nếu queue bị giới hạn rất nhỏ và reject cao. Theo dõi cả accepted/rejected, oldest task age, task duration và in-flight count.

### 11.3. Queue age thường hữu ích hơn depth đơn lẻ

Một queue 100 task có thể bình thường nếu drain trong 20 ms; queue 10 task có thể gây timeout nếu mỗi task chờ 5 giây. Đối chiếu age, deadline còn lại và tốc độ consumer.

Nếu producer rate lớn hơn consumer throughput trong thời gian dài, backlog sẽ tăng. Nếu queue không bounded, backlog có thể chuyển thành heap exhaustion.

## 12. Phân biệt bottleneck trong ứng dụng và downstream

Một request chậm có thể đang chờ ở nhiều lớp:

- Executor queue trước khi bắt đầu chạy.
- Semaphore hoặc rate limiter.
- Connection pool acquisition.
- DNS/connect/TLS.
- Database lock hoặc query.
- Remote API.
- Disk/network I/O.
- GC pause hoặc scheduler delay.

Dùng distributed trace để chia latency theo span. So sánh server-side duration với client-side duration; nếu client span dài nhưng server span ngắn, vấn đề có thể ở network, pool acquisition hoặc caller.

Đối với dependency, đo cả latency, error rate, concurrency, queue/waiter và quota. Một service downstream có CPU thấp nhưng lock hoặc connection pool đã bão hòa vẫn có thể chậm.

## 13. Ví dụ: database chậm làm pool bão hòa rồi API timeout

Một service có pool database tối đa 40 connection. Trước incident, active connections thường 15–22, pending borrowers gần 0, query p99 ổn định.

Timeline minh họa:

| Mốc | Sự kiện quan sát | Ý nghĩa |
|---|---|---|
| 09:30:00 | Database query p99 tăng từ 40 ms lên 300 ms | Trigger ở dependency |
| 09:30:12 | Connection hold time tăng | Mỗi connection bị giữ lâu hơn |
| 09:30:25 | Active pool đạt 40/40 | Pool chạm capacity |
| 09:30:30 | Pending borrowers tăng | Connection acquisition bắt đầu chờ |
| 09:30:45 | API p99 tăng | Thời gian chờ pool đi vào request latency |
| 09:31:10 | API timeout tăng | Deadline bị tiêu thụ |
| 09:31:25 | Client retry tăng | Tải lên service/database tiếp tục tăng |

Trong trường hợp này, trigger là database latency tăng; tài nguyên ứng dụng bão hòa đầu tiên là connection pool; timeout và retry là hậu quả. Nếu chỉ nhìn CPU lúc 09:31, có thể nhầm CPU thành nguyên nhân vì retry và logging đã làm CPU tăng sau đó.

Mitigation phù hợp có thể gồm giảm background query concurrency, ngừng retry không cần thiết, dùng circuit breaker hoặc khôi phục query plan. Tăng pool maximum mà không kiểm tra database capacity có thể chuyển sự cố từ pool sang database.

## 14. Ví dụ: CPU quota là giới hạn đầu tiên

Một service chạy trong container có quota 1,5 CPU. Khi batch bắt đầu, CPU usage nhanh chóng plateau gần quota, throttled periods tăng, runnable thread count tăng và request p99 bắt đầu xấu đi. Heap after-GC, DB pool waiters và downstream latency vẫn ổn định ở giai đoạn đầu.

Timeline cho thấy CPU quota/throttling xuất hiện trước pool wait và timeout. Khi giảm background CPU concurrency, throttling giảm và API latency hồi phục.

Tài nguyên bão hòa đầu tiên là CPU quota. Trigger là batch CPU-bound bắt đầu trong giờ traffic cao. Queue/rejection có thể xuất hiện sau đó khi worker không xử lý kịp.

## 15. Quy trình điều tra thực tế

1. **Xác định phạm vi ảnh hưởng**: service, endpoint, tenant, pod, node, region và thời điểm bắt đầu.
2. **Chọn baseline**: so với cùng giờ/ngày và mức traffic tương đương.
3. **Gom sự kiện**: deploy, scaling, config, batch, downstream incident, restart và alert.
4. **Chuẩn hóa timestamp**: UTC, clock skew, scrape interval và event delay.
5. **Lập timeline**: first deviation, first saturation, first user impact, mitigation và recovery.
6. **Xác định resource budget**: CPU, memory, thread/PID, FD/socket, pool, executor/queue, disk/network và downstream.
7. **Tìm bằng chứng capacity**: limit/maximum, usage, waiter/backlog, rejection, throttling hoặc OOM event.
8. **Đối chiếu trace/log**: xem request đã chờ ở đâu và dependency nào chậm trước.
9. **Xây giả thuyết cạnh tranh**: ít nhất xem xét một nguyên nhân thay thế hợp lý.
10. **Kiểm chứng an toàn**: thay đổi một biến có kiểm soát hoặc dùng fault/load test trong môi trường phù hợp.
11. **Ghi kết luận**: trigger, tài nguyên bão hòa đầu tiên, symptom chain, confidence và bằng chứng còn thiếu.
12. **Xác nhận phục hồi**: resource usage, queue age, latency, error và retry trở về baseline.

## 16. Thu thập snapshot khi incident đang diễn ra

Một snapshot hữu ích nên có timestamp, process identity và cùng một cửa sổ lấy mẫu. Ví dụ trên Linux, sau khi xác định PID và đúng container namespace:

    date -u
    cat /proc/<pid>/limits
    cat /proc/<pid>/status
    ls /proc/<pid>/fd | wc -l
    cat /proc/self/cgroup

Với JVM, nếu công cụ JDK có sẵn và việc attach được cho phép:

    jcmd <pid> VM.version
    jcmd <pid> GC.heap_info
    jcmd <pid> Thread.print
    jcmd <pid> VM.native_memory summary

VM.native_memory summary chỉ hữu ích nếu Native Memory Tracking đã được bật khi JVM khởi động. Thread dump và jcmd có thể tạo overhead; lấy số snapshot cần thiết, lưu timestamp và tránh lặp dày. Không chạy heap dump hoặc class histogram nặng như bước đầu tiên nếu chưa cân nhắc disk, pause và memory headroom.

Đọc cgroup CPU/memory/pids files tương ứng với v1/v2 và kiểm tra ancestor. Chụp pool/executor metrics cùng thời điểm để có thể đối chiếu với process snapshot.

## 17. Những sai lầm khi dựng timeline

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Lấy thời điểm alert làm thời điểm bắt đầu | Bỏ lỡ first deviation | Tìm lại metrics/events trước alert |
| Dùng timestamp máy chưa đồng bộ | Sắp xếp sự kiện sai | Chuẩn hóa UTC và kiểm tra clock skew |
| Chỉ xem average toàn fleet | Che giấu một pod bão hòa | Drill-down theo instance/pod |
| Coi metric scrape là thời điểm event | Độ phân giải bị hiểu sai | Ghi observation interval và event time |
| Coi counter tích lũy là rate | Đọc sai tốc độ tăng | Tính delta/rate và xử lý reset |
| Chỉ xem CPU/heap | Bỏ sót pool, FD, queue hoặc PID limit | Dùng resource inventory đầy đủ |
| Coi usage cao là saturation | Có thể còn headroom và không có waiter | Tìm capacity, queue/wait và latency |
| Coi symptom xuất hiện cuối là root cause | Nhầm hậu quả thành trigger | Tìm tín hiệu đầu tiên và cơ chế lan truyền |
| Coi tương quan là nhân quả | Chọn mitigation sai | Kiểm chứng bằng trace/test/change |
| Chỉ lưu ảnh dashboard | Mất raw values và label | Xuất dữ liệu, query và timestamp |
| Bỏ qua restart/counter reset | Tạo rate âm hoặc timeline đứt | Gắn process/container incarnation |
| Không ghi mitigation timestamp | Không biết điều gì làm hệ thống hồi phục | Đánh dấu mọi thay đổi và thời điểm áp dụng |

## 18. Checklist kết luận incident

- [ ] Xác định first deviation, first saturation và first user impact riêng biệt.
- [ ] Timeline có UTC timestamp, nguồn và instance/pod cụ thể.
- [ ] Clock skew và sampling delay đã được ghi nhận.
- [ ] Có baseline theo tải tương đương.
- [ ] Counter đã được tính delta và xử lý reset.
- [ ] Percentile/histogram được đọc đúng cách.
- [ ] Đã xem từng instance, không chỉ số liệu toàn fleet.
- [ ] Đã kiểm tra CPU quota/throttling và run queue.
- [ ] Đã kiểm tra heap, GC, native memory và cgroup limit.
- [ ] Đã kiểm tra thread/PID, FD, socket và network.
- [ ] Đã kiểm tra connection pool, executor, queue và waiter age.
- [ ] Đã kiểm tra downstream latency và trace.
- [ ] Trigger được phân biệt với tài nguyên bão hòa đầu tiên.
- [ ] Symptom chain được hỗ trợ bởi timestamp/trace/metrics.
- [ ] Có giả thuyết thay thế và bằng chứng xác nhận hoặc bác bỏ.
- [ ] Mitigation và recovery được đánh dấu trên timeline.
- [ ] Sau phục hồi, queue/backlog và retry đã trở về baseline.

## 19. Kết luận

Lập timeline là bước trung tâm để điều tra sự cố cạn tài nguyên. Nó giúp phân biệt trigger, resource budget bão hòa đầu tiên và symptom lan truyền qua hệ thống. Một kết luận tốt cần dựa trên timestamp đáng tin cậy, baseline phù hợp, metric đúng loại và bằng chứng ở cả ứng dụng, JVM, hệ điều hành/container lẫn dependency.

Khi điều tra:

1. Chuẩn hóa thời gian và đánh dấu thay đổi hệ thống.
2. Ghi riêng first deviation, first saturation và first user impact.
3. Tìm giới hạn cùng waiter/backlog/rejection/throttling để chứng minh saturation.
4. Đối chiếu từng instance và dependency bằng trace, log và metrics.
5. Phân biệt trigger với resource đầu tiên cạn capacity.
6. Kiểm chứng giả thuyết bằng thay đổi có kiểm soát hoặc thử nghiệm an toàn.
7. Ghi mitigation và recovery để xác nhận cơ chế gây sự cố.

Mục tiêu cuối cùng là chỉ ra tài nguyên nào bão hòa trước, bằng chứng nào xác nhận điều đó và chuỗi sự kiện nào biến nó thành ảnh hưởng người dùng. Khi timeline rõ ràng, nhóm có thể chọn biện pháp giảm tải hoặc tăng capacity đúng điểm thay vì chỉ xử lý metric đang cao nhất.

