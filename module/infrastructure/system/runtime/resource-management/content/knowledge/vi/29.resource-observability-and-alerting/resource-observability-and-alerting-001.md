# Thiết kế bộ chỉ số utilization, saturation và error

Quản lý tài nguyên runtime cần trả lời ba câu hỏi: tài nguyên đang được sử dụng đến mức nào, công việc đang phải chờ bao nhiêu vì tài nguyên không đủ, và hệ thống đã gặp lỗi gì do giới hạn hoặc cạn tài nguyên. Mô hình USE (Utilization, Saturation, Errors) tổ chức việc quan sát theo ba câu hỏi đó. Nó áp dụng được cho CPU, memory, thread, file descriptor, socket, connection pool, executor và queue.

Một dashboard chỉ có CPU usage và heap usage thường không giải thích được vì sao latency tăng. CPU có thể chưa cao nhưng run queue hoặc throttling đã lớn; heap có thể còn thấp nhưng direct memory hoặc thread creation đã chạm giới hạn; connection pool có thể vẫn có connection nhưng nhiều request đang chờ acquire. Vì vậy, mỗi tài nguyên cần có metric utilization, saturation và error phù hợp, kèm latency, queue age và context để người vận hành biết cần làm gì.

## 1. Mô hình USE

USE là phương pháp kiểm tra từng tài nguyên theo ba chiều:

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Utilization | Tài nguyên bận hoặc đã dùng bao nhiêu phần capacity? | CPU quota usage 75%, heap occupancy 68%, pool active 18/24 |
| Saturation | Có bao nhiêu công việc không được phục vụ ngay và phải chờ? | CPU run queue, pool pending acquire, executor queue depth |
| Errors | Có lỗi hoặc thao tác thất bại nào liên quan tài nguyên? | OOM kill, rejected task, acquire timeout, FD exhaustion |

### 1.1. Utilization

Utilization mô tả mức sử dụng capacity trong một khoảng thời gian hoặc tại một thời điểm. Cần định nghĩa rõ:
- Numerator là lượng đang dùng, thời gian bận hay số slot active?
- Denominator là capacity cấu hình, capacity runtime hay quota thực tế?
- Đây là gauge hiện tại hay tỷ lệ trung bình trong một cửa sổ?
- Metric đo ở process, container, node hay toàn fleet?

Ví dụ, số connection active chia maximum pool size là utilization theo slot. CPU usage chia CPU quota là utilization theo quota container. Heap used chia heap max là tỷ lệ heap occupancy.

### 1.2. Saturation

Saturation mô tả nhu cầu vượt khả năng phục vụ tức thời và tích lũy thành chờ đợi. Các biểu hiện:
- Run queue hoặc CPU pressure.
- Queue depth và queue age.
- Pending connection acquire.
- Thread blocked/waiting.
- Semaphore waiter.
- Broker unacknowledged/prefetched messages.
- Request bị trì hoãn vì rate limit.

Một resource có utilization cao chưa chắc đã bão hòa nếu vẫn phục vụ đủ nhanh. Ngược lại, utilization trung bình thấp có thể che một số thời điểm saturation rất cao. Vì thế phải đo queue, wait duration và timeout cùng utilization.

### 1.3. Errors

Errors là các thất bại liên quan đến tài nguyên:
- OOM, allocation failure, native thread creation failure.
- Connection acquire timeout, connection reset, pool validation failure.
- Executor rejection hoặc queue overflow.
- File descriptor exhaustion, socket connect/read failure.
- Buffer allocation/release failure.
- Deadline exceeded do resource wait.
- GC overhead hoặc latency vượt SLO do memory pressure.

Không gộp mọi HTTP 4xx/5xx hoặc business validation error vào resource errors. Cần phân loại theo nguyên nhân và dependency.

## 2. Thiết kế metric trước khi làm dashboard

Một metric tốt cần có tên, đơn vị, loại dữ liệu, scope và cách diễn giải rõ.

### 2.1. Chọn loại metric phù hợp

| Loại | Dùng cho | Ví dụ |
| --- | --- | --- |
| Gauge | Giá trị hiện tại có thể tăng/giảm | heap used, active connections, queue depth |
| Counter | Tổng sự kiện tăng đơn điệu | rejected tasks, OOM events, acquire timeouts |
| Histogram | Phân bố thời gian hoặc kích thước | queue wait, acquire latency, GC pause |
| Summary | Quantile do client/library tính | Latency quantiles trong một số hệ thống |
| Info/state metric | Trạng thái cấu hình hoặc trạng thái rời rạc | breaker open, runtime version, cgroup version |

Counter cần được truy vấn bằng rate/increase theo cửa sổ, không đọc giá trị tích lũy như tốc độ. Gauge không được cộng qua thời gian; cần dùng last value, max/min hoặc average theo mục đích.

### 2.2. Đặt tên và đơn vị

Ưu tiên tên thể hiện resource, trạng thái và đơn vị:
- process_cpu_seconds_total
- container_memory_working_set_bytes
- jvm_memory_used_bytes
- jvm_gc_pause_seconds
- executor_queue_depth
- connection_pool_pending
- file_descriptors_open
- resource_acquire_duration_seconds

Dùng byte cho memory, seconds cho duration, count cho số lượng và ratio từ 0 đến 1 hoặc percent nhất quán. Không đặt tên memory_usage nếu không rõ đó là byte, ratio, heap hay container.

### 2.3. Ghi rõ scope

Mỗi metric phải xác định nó đo ở đâu:
- JVM process.
- Container/cgroup.
- Pod.
- Node.
- Dependency/client pool.
- Executor instance.
- Service/fleet.

Không cộng metric ở nhiều scope nếu chúng mô tả cùng một tài nguyên. Ví dụ, không cộng memory của các container với working set Pod đã bao gồm chúng rồi.

### 2.4. Capacity denominator phải đúng

Tỷ lệ utilization chỉ có ý nghĩa nếu denominator phản ánh giới hạn thực:
- CPU: quota/period của cgroup, không chỉ số core host.
- Heap: max thực tế của heap, không phải container memory limit.
- Direct memory: configured/runtime cap hoặc capacity allocator có thể báo.
- Connection pool: max pool size.
- Executor: worker capacity và queue capacity cần tách riêng.
- File descriptors: soft limit hoặc effective limit áp dụng cho process.
- Queue: configured capacity hoặc byte budget.

Nếu denominator thay đổi theo autoscaling hoặc runtime configuration, ghi nhận capacity như metric riêng và tính ratio tại thời điểm tương ứng.

## 3. Bộ metric tổng quan theo từng tài nguyên

| Tài nguyên | Utilization | Saturation | Errors |
| --- | --- | --- | --- |
| CPU/container | CPU usage / quota | run queue, CPU PSI, throttled time | throttling kéo dài, deadline do CPU, process bị kill |
| Heap | used / max, post-GC live set | allocation pressure, GC work/pause | Java heap OOME, allocation failure |
| Direct/native | direct/mapped bytes, NMT categories | allocator pressure, native allocation wait/failure | direct buffer OOME, native allocation failure |
| Threads | live/platform thread count / budget | runnable/blocked/waiting, queue of submitted work | unable to create native thread, rejected task |
| File descriptors | open FD / soft limit | accept/open wait, FD near limit | EMFILE/ENFILE, open failure |
| Sockets | established/open sockets, state distribution | connect backlog, pending connect/read, TIME_WAIT pressure | connect/reset/timeout errors |
| Connection pool | active/max, idle/max | pending borrowers, acquire wait | acquire timeout, validation/create failure |
| Executor | active workers / max | queue depth/age, task wait | rejected tasks, task failure |
| Application queue | pending items/bytes / budget | oldest age, consumer lag | overflow/drop/dead-letter |

Bảng này là khung bắt đầu. Mỗi service cần bổ sung resource-specific metrics từ thư viện đang sử dụng và loại workload thực tế.

## 4. CPU và container CPU

### 4.1. Utilization theo CPU quota

Trong container, CPU quota giới hạn lượng CPU time được phép dùng trong một chu kỳ. Đo CPU usage của cgroup và chuẩn hóa theo quota:

~~~text
CPU utilization ratio
    = CPU cores consumed / CPU cores quota
~~~

Ví dụ container có quota 2 CPU và đang tiêu thụ trung bình 1.5 CPU:

~~~text
1.5 / 2 = 0.75 = 75%
~~~

Nếu chỉ nhìn host CPU utilization, container có thể bị throttling dù node còn CPU tổng thể. Cần hiển thị quota/effective CPU capacity bên cạnh usage.

### 4.2. Saturation của CPU

Theo dõi:
- Runnable thread count.
- Run queue length hoặc scheduler pressure.
- CPU pressure stall information (PSI) nếu kernel expose.
- Cgroup throttled periods và throttled time.
- CPU throttling ratio.
- CPU usage theo process/container.
- CPU quota và CPU request.

Throttling cho biết cgroup bị giới hạn CPU; PSI cho biết thời gian workload bị stall do thiếu CPU hoặc memory/I/O pressure. Các metric này bổ sung cho utilization.

### 4.3. Errors và symptom

CPU saturation thường không tạo một exception riêng. Nó biểu hiện qua:
- Request deadline exceeded.
- Scheduled task chạy trễ.
- Timeout tăng.
- Queue age tăng.
- Health check chậm.
- Retry tăng vì downstream timeout.

Không alert chỉ vì CPU vượt một ngưỡng ngắn. Kết hợp throttling, run queue, latency và queue age để phân biệt burst bình thường với saturation kéo dài.

### 4.4. Ví dụ PromQL minh họa

Tên metric cgroup phụ thuộc exporter/runtime. Nếu exporter cung cấp usage và quota tương ứng:

~~~promql
rate(container_cpu_usage_seconds_total[5m])
/
(
  container_spec_cpu_quota
  / container_spec_cpu_period
)
~~~

Biểu thức trả về tỷ lệ CPU cores consumed so với quota. Cần lọc đúng container và kiểm tra metric quota có đơn vị/semantics tương ứng ở exporter đang dùng.

## 5. Heap và garbage collection

### 5.1. Utilization

Theo dõi:
- Heap used.
- Heap committed.
- Heap max.
- Old generation occupancy.
- Post-GC live set.
- Allocation rate.
- TLAB allocation nếu có.
- Heap occupancy theo pool/generation.

Tỷ lệ heap occupancy:

~~~text
heap utilization = heap used / heap max
~~~

Tỷ lệ này là chỉ báo áp lực tổng quát, không phải kết luận leak. Heap có thể tăng tạm thời trong burst rồi giảm sau GC.

### 5.2. Saturation

Các tín hiệu:
- Allocation rate tăng nhanh.
- GC frequency tăng.
- GC pause p95/p99 tăng.
- Concurrent GC cycle kéo dài hoặc liên tục.
- Old-gen sau GC tăng qua nhiều chu kỳ.
- Promotion rate cao.
- Mutator utilization giảm.
- Request queue age tăng trùng thời gian GC pause.

Post-GC live set tăng đều qua nhiều chu kỳ là tín hiệu đáng điều tra hơn heap used tức thời. Cần so sánh cùng workload và sau warmup.

### 5.3. Errors

Theo dõi:
- OutOfMemoryError: Java heap space.
- GC overhead limit exceeded.
- Allocation failure.
- Evacuation failure hoặc humongous allocation issue tùy collector.
- Application deadline/timeout tăng trong GC pause.

Không chỉ đếm OOME. Một JVM có thể gần OOM trong thời gian dài mà chưa phát sinh exception.

### 5.4. Metric và truy vấn

Ví dụ PromQL với metric kiểu Micrometer/Prometheus để xem tỷ lệ theo từng heap pool:

~~~promql
jvm_memory_used_bytes{area="heap"}
/
jvm_memory_max_bytes{area="heap"}
~~~

Mỗi series có thể tương ứng một pool qua label id; không đọc một series pool như tỷ lệ của toàn heap. Với pool mà max không xác định hoặc bằng giá trị sentinel, không chia trực tiếp. Nếu cần tỷ lệ toàn heap, aggregate used và max từ cùng tập pool có semantics cộng được, sau khi xác minh exporter mapping. Theo dõi post-GC live set qua GC metrics/logs.

## 6. Direct, mapped và native memory

Heap metrics không nhìn thấy toàn bộ memory ngoài heap.

### 6.1. Utilization

Theo dõi:
- Direct buffer pool used bytes và total capacity.
- Mapped buffer pool bytes.
- Netty allocator active/reserved metrics.
- NMT categories như Thread, Class, Code, GC, Compiler, Internal và Other.
- Process RSS và cgroup anonymous/file memory.

Phân biệt active allocation với reserved memory của pool. Allocator có thể giữ vùng memory để reuse sau khi buffer được release; reserved bytes không nhất thiết đồng nghĩa leak.

### 6.2. Saturation

Theo dõi:
- Direct memory gần cap.
- Allocator arena/chunk pressure.
- Allocation latency hoặc retry.
- Buffer giữ lâu.
- Native memory growth không giải thích được.
- Cgroup memory.current gần memory.max dù heap còn thấp.

Nếu direct memory tăng cùng số ByteBuf in-flight và queue bytes, kiểm tra backpressure, retain/release và payload lifetime.

### 6.3. Errors

Theo dõi:
- OutOfMemoryError: Direct buffer memory.
- Native allocation failure.
- JNI/native library allocation error.
- Netty allocation failure hoặc leak report.
- Cgroup OOM kill.

Không dùng heap dump như nguồn duy nhất khi nghi native leak. Kết hợp NMT, BufferPoolMXBean, allocator metrics, RSS và cgroup.

## 7. Threads và executor

### 7.1. Utilization

Đối với executor, theo dõi:
- Active workers.
- Current pool size và maximum pool size.
- Completed task rate.
- Live platform thread count.
- Virtual thread count nếu ứng dụng expose.
- Semaphore permits đang dùng.
- Connection/worker slots đang active.

Tỷ lệ active workers:

~~~text
executor worker utilization = active workers / max workers
~~~

Không trộn worker utilization với queue utilization; chúng trả lời hai câu hỏi khác nhau.

### 7.2. Saturation

Theo dõi:
- Executor queue depth.
- Queue remaining capacity.
- Queue wait duration p50/p95/p99.
- Oldest task age.
- Runnable/blocked/waiting thread count.
- Semaphore waiters.
- Long-running task count.
- Task deadline expired before start.
- Thread starvation hoặc pool deadlock symptoms.

Queue depth cao cùng queue age tăng là dấu hiệu saturation rõ hơn active worker count đơn lẻ.

### 7.3. Errors

Theo dõi:
- RejectedExecutionException.
- Task cancellation/rejection trước khi chạy.
- OutOfMemoryError: unable to create native thread.
- Thread creation failure.
- Scheduled task delay.
- Task failure theo loại lỗi.

Không dùng thread count làm utilization denominator duy nhất nếu thread budget chưa được xác định. Một process có 300 thread có thể bình thường hoặc nguy hiểm tùy stack size, workload và PID limit.

## 8. File descriptors và sockets

### 8.1. Utilization của file descriptor

Theo dõi:
- Open FD count.
- Effective soft/hard FD limit.
- FD count theo loại nếu có thể: socket, file, pipe, eventfd.
- FD growth rate.
- FD count theo process.

Tỷ lệ:

~~~text
FD utilization = open FD count / effective FD limit
~~~

Dùng limit thực sự áp dụng cho process, không dùng con số mặc định từ tài liệu hoặc node nếu container có ulimit khác.

### 8.2. Saturation của FD/socket

Theo dõi:
- FD utilization gần limit.
- Số socket ở ESTABLISHED, TIME_WAIT, CLOSE_WAIT và SYN states.
- Connect pending/backlog.
- Accept queue overflow.
- Socket wait/read/write duration.
- Socket count tăng không giảm.
- Connection churn và ephemeral port pressure.

Nhiều CLOSE_WAIT có thể chỉ ra ứng dụng chưa đóng socket sau khi peer đóng. TIME_WAIT cao có thể phản ánh churn hoặc pattern kết nối; không tự kết luận leak nếu chưa xem workload.

### 8.3. Errors

Theo dõi:
- Too many open files / EMFILE.
- ENFILE ở mức system-wide.
- Socket connect failure.
- Connection reset/refused.
- Read/write timeout.
- Bind failure hoặc ephemeral port exhaustion.

Phân loại lỗi local FD exhaustion với lỗi remote service. Tăng FD limit không sửa được socket leak nếu application không đóng handle.

## 9. Connection pool

Connection pool thường là điểm quan sát quan trọng vì nó phản ánh cả capacity của client và tải của dependency.

### 9.1. Utilization

Theo dõi:
- Active/leased connections.
- Idle/available connections.
- Maximum pool size.
- Connection creation/destruction rate.
- Connection age/lifetime.
- Validation failure.

Tỷ lệ active:

~~~text
pool utilization = active connections / max pool size
~~~

Một pool utilization 100% trong thời gian ngắn có thể là burst bình thường; nếu kéo dài cùng pending wait và timeout, pool đã bão hòa.

### 9.2. Saturation

Theo dõi:
- Pending borrowers/waiters.
- Acquire latency p50/p95/p99.
- Oldest pending acquire.
- Pool wait duration.
- Connection lease duration.
- Number of callers waiting.
- Timeout khi chờ acquire.

Pending > 0 liên tục và acquire p99 tăng là tín hiệu pool không đáp ứng nhu cầu. Lease duration cao có thể do query chậm, response body chưa đóng hoặc code giữ connection trong backoff.

### 9.3. Errors

Theo dõi:
- Acquire timeout.
- Connection validation failure.
- Connection creation failure.
- Broken connection count.
- Leak detection warning nếu pool hỗ trợ.
- Database/remote connection errors.
- Connection reset và TLS handshake failures.

Không alert chỉ dựa trên active/max. Kết hợp pending, acquire latency và dependency latency để xác định pool quá nhỏ hay downstream đang chậm.

## 10. Queue và backpressure

### 10.1. Utilization

Theo dõi:
- Queue depth.
- Queue capacity.
- Pending bytes.
- Active consumers/workers.
- Consumer lag.
- Prefetch/in-flight items.

Tỷ lệ queue:

~~~text
queue utilization = queue depth / queue capacity
~~~

Nếu queue có payload kích thước khác nhau, cần thêm queue bytes / byte budget. Count utilization có thể thấp trong khi byte budget đã cạn.

### 10.2. Saturation

Theo dõi:
- Oldest item age.
- Queue wait duration p95/p99.
- Arrival rate so với completion rate.
- Consumer lag tăng.
- Prefetch slots đang được giữ.
- Retry/delayed queue backlog.
- Backpressure pause duration.
- Time spent at high-water mark.

Queue tăng liên tục khi arrival rate lớn hơn service rate. Buffer chỉ hấp thụ burst hữu hạn; không giải quyết được mất cân bằng kéo dài.

### 10.3. Errors

Theo dõi:
- Queue overflow.
- Rejected task/message.
- Dropped/discarded item.
- Dead-letter count.
- Expired-before-start task.
- Consumer processing failure.
- Cleanup failure khi discard/cancel.

Drop không phải lúc nào cũng là error nếu policy cho phép mất telemetry; nhưng phải đo và phân loại rõ. Với command hoặc event nghiệp vụ, drop có thể là lỗi nghiêm trọng.

## 11. Error metrics phải có denominator

Counter lỗi tích lũy cần được chuyển thành rate hoặc ratio theo cùng operation population.

Ví dụ:

~~~text
resource error ratio
    = resource-related failed operations
      / total resource-dependent operations
~~~

Cần phân biệt:
- Failure count.
- Failure rate trên thời gian.
- Error ratio trên số operation.
- Timeout ratio.
- Rejection ratio.
- Retry ratio.
- Cleanup failure ratio.

Một error count tăng có thể chỉ do traffic tăng. Error ratio tăng dù traffic thấp có thể cho thấy resource degradation rõ hơn. Với ratio theo logical operation, đếm tối đa một kết quả terminal cho mỗi operation trong cả numerator và denominator; giữ counter riêng cho các lỗi phase/attempt để điều tra. Nếu một request có nhiều lỗi phase, không cộng chúng thành nhiều failed logical request.

### 11.1. Phân loại error theo phase

Một request dùng nhiều tài nguyên có thể fail ở:
- Admission.
- Queue wait.
- Connection acquire.
- Connect/TLS.
- Remote processing.
- Response read.
- Decode/transform.
- Commit/ack.
- Cleanup.

Gắn failure phase giúp xác định resource bị bão hòa. Ví dụ, pool acquisition timeout khác database query timeout; cả hai đều có thể hiện ra ngoài thành HTTP 503 nhưng cần cách xử lý khác.

### 11.2. Timeout không đồng nghĩa dependency error

Timeout có thể xảy ra ở local queue, executor, pool acquire, network hoặc downstream execution. Dùng metric riêng cho từng phase và ghi timeout origin. Không gộp thành request_timeout_total duy nhất nếu cần điều tra nguyên nhân.

## 12. Histogram, percentile và aggregation

Latency và queue wait thường có phân bố lệch. Average có thể che p99 rất cao.

### 12.1. Dùng histogram cho duration

Các duration nên có histogram:
- Queue wait.
- Connection acquire.
- Connection lease.
- HTTP connect/request/response.
- JDBC acquire/query/transaction.
- GC pause.
- Cleanup duration.
- Task execution.

Histogram cho phép tổng hợp theo fleet khi bucket boundaries đồng nhất. Summary quantiles thường khó aggregate chính xác giữa replicas.

### 12.2. Không lấy average của percentile

Không tính p99 fleet bằng cách lấy trung bình p99 của từng Pod. Dùng histogram buckets rồi tính quantile trên tổng rate/count:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(resource_acquire_duration_seconds_bucket[5m])
  )
)
~~~

Metric và label trong ví dụ cần thay bằng tên thực tế của instrumentation.

### 12.3. Phân biệt per-instance và fleet aggregation

Giữ dashboard:
- Per instance/container để tìm outlier.
- Per workload class hoặc dependency.
- Fleet aggregate để đánh giá tổng tải.
- Maximum/oldest age để thấy một instance xấu bị average che khuất.

Không chỉ xem sum: một Pod có thể bão hòa trong khi tổng fleet còn dư capacity.

## 13. Labels, cardinality và metric hygiene

Metric label phải có tập giá trị hữu hạn và ổn định:
- service.
- environment.
- cluster.
- namespace.
- pod hoặc instance khi cần drill-down.
- resource type.
- pool/executor name từ cấu hình.
- dependency name từ danh sách kiểm soát.
- operation class.
- result/reason có enum hữu hạn.

Tránh label:
- request ID.
- user ID/email.
- raw URL/path chứa ID.
- exception message.
- SQL query text.
- file path tùy ý.
- tenant ID không giới hạn.
- resource handle hoặc connection ID.

Cardinality cao làm tăng RAM, CPU và storage của hệ thống metrics; chính observability có thể trở thành nguồn tiêu thụ tài nguyên.

### 13.1. Dùng logs và traces cho chi tiết

Metric cho xu hướng và alert; trace cho đường đi của một request; log cho sự kiện cụ thể. Khi cần debug một connection hoặc task cụ thể, dùng trace/span ID hoặc structured log thay vì biến ID đó thành label metric.

### 13.2. Exemplars

Nếu hệ thống hỗ trợ exemplars, gắn trace ID mẫu vào histogram observation để từ latency spike có thể mở trace tương ứng mà không tạo label cardinality cao.

## 14. Dashboard USE theo tầng

Một dashboard vận hành nên có các tầng:

### 14.1. Service overview

- Request rate và success/error ratio.
- p50/p95/p99 latency.
- CPU utilization/quota và throttling.
- Container memory usage/limit.
- Heap used/max và post-GC live set.
- Direct/native memory.
- Active/pending connection.
- Executor queue depth/age.
- Resource errors và rejected work.

### 14.2. Resource drill-down

Mỗi resource có ba nhóm panel:
1. Utilization: current, ratio và capacity.
2. Saturation: queue, wait, age và pressure.
3. Errors: timeout, reject, allocation failure và cleanup failure.

Hiển thị limit/capacity trên cùng biểu đồ với usage để người xem biết khoảng còn lại.

### 14.3. Dependency view

Theo từng DB, HTTP service, Redis hoặc broker:
- Active connections/streams.
- Pending acquire.
- Request rate và attempt rate.
- Latency/error ratio.
- Retry budget.
- Circuit breaker state.
- Pool lease duration.
- Consumer lag/prefetch/unacked.

### 14.4. Fleet và instance view

Fleet aggregate giúp biết tổng capacity; per-instance view giúp tìm hotspot. Khi autoscaling, hiển thị replica count và tổng configured capacity vì tổng concurrency có thể tăng theo số replica.

## 15. Alerting: từ triệu chứng đến nguyên nhân

Alert nên phản ánh user impact hoặc nguy cơ cạn tài nguyên sắp xảy ra. Tránh alert cho mọi gauge vượt một ngưỡng ngắn.

### 15.1. Alert theo ba lớp

| Lớp | Ví dụ | Hành động |
| --- | --- | --- |
| Symptom/SLO | Request p99 cao, error ratio tăng | Xác định service/dependency bị ảnh hưởng |
| Resource saturation | Pool pending, queue age, CPU throttling tăng | Kiểm tra capacity và wait path |
| Resource failure | OOMKilled, FD exhaustion, task rejection tăng mạnh | Xử lý sự cố và bảo vệ hệ thống |

Alert symptom thường ưu tiên hơn alert utilization đơn lẻ vì nó gắn trực tiếp với trải nghiệm người dùng.

### 15.2. Kết hợp ngưỡng và thời gian

Một CPU utilization 90% trong 10 giây có thể là burst bình thường. 90% kéo dài cùng throttling và p99 tăng là tình huống khác.

Alert có thể yêu cầu:
- Threshold vượt liên tục một khoảng.
- Error ratio cao với số request tối thiểu.
- Queue age vượt deadline/SLO.
- Pending acquire tồn tại kéo dài.
- Memory gần limit cùng xu hướng tăng.
- OOM event hoặc rejection critical xảy ra.

Chọn window theo tốc độ biến động và SLO. Dùng nhiều cửa sổ ngắn/dài để tránh cả false positive lẫn phát hiện quá muộn.

### 15.3. Không alert chỉ vì pool utilization cao

Pool active 100% nhưng không pending, acquire latency thấp và request latency tốt có thể là utilization hiệu quả. Alert nên xem pending wait, acquire timeout và lease duration.

### 15.4. Không alert chỉ vì heap used cao

Heap used cao ngay trước GC có thể bình thường. Theo dõi post-GC live set, GC pause, allocation rate, direct memory và container headroom.

## 16. Ví dụ PromQL cho các tín hiệu USE

Các tên metric dưới đây mang tính minh họa; cần điều chỉnh theo exporter, Micrometer registry và version.

### 16.1. Connection pool utilization

~~~promql
pool_active_connections
/
pool_max_connections
~~~

Nếu max có thể bằng 0 hoặc không tồn tại, xử lý điều kiện denominator trước khi alert.

### 16.2. Executor queue saturation

~~~promql
executor_queue_depth
/
executor_queue_capacity
~~~

Kết hợp queue wait histogram và rejected counter:

~~~promql
sum by (executor) (
  rate(executor_rejected_total[5m])
)
~~~

### 16.3. Acquire timeout ratio

~~~promql
sum by (pool) (rate(pool_acquire_timeout_total[5m]))
/
clamp_min(
  sum by (pool) (rate(pool_acquire_attempts_total[5m])),
  1e-9
)
~~~

Denominator phải đếm mọi lần acquire được yêu cầu, bao gồm cả lần thành công và thất bại. Không dùng counter chỉ tăng khi acquire thành công, vì khi pool hỏng ratio có thể sai hoặc vượt 100%. Tên metric trong ví dụ là tên instrumentation đề xuất; điều chỉnh theo thư viện thực tế.

### 16.4. Container memory utilization

~~~promql
container_memory_working_set_bytes
/
container_spec_memory_limit_bytes
~~~

Đây là tỷ lệ working set so với limit, không thay thế cgroup memory.current/max. Cần loại bỏ container không có limit hoặc metric sentinel.

### 16.5. CPU throttling ratio

Nếu exporter cung cấp số periods bị throttled và tổng periods:

~~~promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
clamp_min(
  rate(container_cpu_cfs_periods_total[5m]),
  1e-9
)
~~~

Đây là tỷ lệ chu kỳ có throttling, không phải tỷ lệ CPU time bị mất. Có thể theo dõi thêm throttled seconds và CPU quota utilization.

### 16.6. p99 resource wait

~~~promql
histogram_quantile(
  0.99,
  sum by (le, pool) (
    rate(pool_acquire_duration_seconds_bucket[5m])
  )
)
~~~

## 17. Ví dụ bộ alert theo USE

Tên metric và ngưỡng chỉ là ví dụ. Ngưỡng production phải dựa trên baseline, SLO, capacity và load test.

| Alert | Điều kiện gợi ý | Severity |
| --- | --- | --- |
| Container memory near limit | cgroup usage > 90% limit kéo dài và trend tăng | Warning/Critical theo headroom |
| Container OOM event | OOM kill counter tăng hoặc Pod OOMKilled | Critical |
| Heap pressure | post-GC live set > 85% heap max qua nhiều chu kỳ và GC pause tăng | Warning |
| Direct memory pressure | direct used gần cap và allocation failure xuất hiện | Critical |
| CPU saturation | quota utilization cao cùng throttling/PSI và latency tăng | Warning/Critical |
| Pool saturated | active=max, pending > 0 và acquire p99 vượt budget | Warning |
| Pool acquire errors | acquire timeout ratio vượt SLO | Critical |
| Executor saturated | queue age vượt task deadline hoặc reject tăng | Warning/Critical |
| FD exhaustion | FD ratio gần soft limit cùng EMFILE | Critical |
| Cleanup backlog | oldest cleanup age vượt SLA và queue bytes tăng | Warning |
| Resource error burst | native/thread/connection errors tăng đột biến | Critical theo loại |

### 17.1. Alert phải có runbook

Mỗi alert nên kèm:
- Resource và scope.
- Metric/query và cửa sổ đánh giá.
- Capacity/limit hiện tại.
- Tác động user-facing.
- Dashboard drill-down.
- Bước kiểm tra đầu tiên.
- Hành động giảm tải an toàn.
- Owner/escalation path.

Alert CPU high không đủ để người trực biết nên tăng CPU, giảm batch, xem throttling hay tìm busy loop.

## 18. Liên kết metric với trace và log

Một request có thể đi qua nhiều resource:
- Chờ executor.
- Chờ connection pool.
- Gọi HTTP dependency.
- Đọc response body.
- Decode buffer.
- Ghi database.

Trace nên có span hoặc event cho từng phase và attributes:
- queue wait duration.
- pool acquire duration.
- connection reuse/new.
- attempt number.
- deadline remaining.
- resource class.
- cancellation reason.
- payload size bucket.
- dependency name.

Không ghi secret, token hoặc payload nhạy cảm vào span. Dùng structured log để ghi cleanup failure, resource generation và error cause khi cần.

## 19. Thiết kế instrumentation trong Java

Micrometer hoặc OpenTelemetry có thể giúp chuẩn hóa metric, nhưng cần đặt tên và tag có chủ đích.

Ví dụ gauge cho active connection và counter cho timeout:

~~~java
Gauge.builder("resource.pool.active", pool, Pool::activeCount)
        .tag("pool", "primary-db")
        .register(registry);

Counter acquireTimeouts = Counter.builder("resource.pool.acquire.timeout")
        .tag("pool", "primary-db")
        .register(registry);
~~~

Khi acquire timeout, gọi acquireTimeouts.increment() đúng một lần cho mỗi event được đếm.

Đo duration bằng Timer/histogram:

~~~java
Timer acquireTimer = Timer.builder("resource.pool.acquire")
        .tag("pool", "primary-db")
        .publishPercentileHistogram()
        .register(registry);

ConnectionLease acquire() {
    return acquireTimer.record(() -> pool.acquire());
}
~~~

Đoạn mã minh họa API style; tên method/return type cần điều chỉnh theo pool và phiên bản Micrometer. Không tạo meter mới theo request ID hoặc key động.

### 19.1. Counter tăng theo sự kiện, không đặt lại

Counter cho acquire timeout, rejected task hoặc OOM event nên tăng đơn điệu trong vòng đời process. Backend sẽ tính rate/increase. Khi process restart, counter reset là bình thường; query cần xử lý reset.

### 19.2. Gauge phải có owner sống đủ lâu

Gauge giữ reference đến object hoặc supplier. Không đăng ký gauge theo từng request rồi để callback capture object không còn lifecycle rõ. Đăng ký một lần cho pool/executor owner và gỡ khi owner shutdown nếu registry yêu cầu.

### 19.3. Không để instrumentation làm chậm hot path

Tránh:
- Label cardinality cao.
- Synchronous remote export trong request path.
- Logging stack trace cho mọi timeout lặp.
- Histogram với quá nhiều bucket.
- Scrape quá dày so với lợi ích.
- Tạo meter động liên tục.

Metrics phải nhẹ và bounded như chính resource mà chúng giám sát.

### 19.4. Nguồn dữ liệu JVM, Linux và container

Kết hợp instrumentation trong ứng dụng với số liệu từ JVM và hệ điều hành:

| Nguồn | Dữ liệu phù hợp |
| --- | --- |
| Micrometer/application metrics | Pool, executor, queue, operation latency, rejection và timeout |
| JMX/BufferPoolMXBean | Heap pools, direct/mapped buffers, thread và GC |
| JFR | Allocation, GC, thread contention, socket/file I/O và event theo thời gian |
| Native Memory Tracking | Các nhóm native memory do JVM theo dõi |
| cgroup files | CPU quota/throttling, memory usage/limit/events và PSI nếu có |
| /proc và OS tools | FD, process RSS, thread, socket state và process limits |
| Broker/database/client metrics | Consumer lag, unacked, connection và dependency-side saturation |

Ví dụ trên Linux, tùy quyền và namespace của container:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
ss -s
~~~

Đường dẫn cgroup v1 khác cgroup v2; một số file PSI hoặc thống kê không có trên mọi kernel. Với socket chi tiết, dùng công cụ hệ điều hành phù hợp và lọc theo process/network namespace. Không scrape lệnh shell nặng ở mỗi request; thu thập theo chu kỳ hợp lý hoặc dùng exporter chuyên dụng.

## 20. Quy trình điều tra theo USE

Khi latency hoặc error tăng:

1. Xác định user-facing symptom và service/instance bị ảnh hưởng.
2. Chọn resource nghi ngờ theo dependency path.
3. Kiểm tra utilization so với capacity đúng scope.
4. Kiểm tra saturation: queue depth, oldest age, wait duration, pressure.
5. Kiểm tra error counters theo phase.
6. So sánh per-instance với fleet aggregate.
7. Đối chiếu trace để xác định thời gian nằm ở queue, acquire, I/O hay compute.
8. Kiểm tra log cho exception và resource lifecycle.
9. Giảm admission hoặc concurrency nếu dependency đang bão hòa.
10. Chỉ tăng capacity khi CPU, memory, dependency và node còn headroom.
11. Xác minh sau thay đổi: latency, errors, queue age và resource usage cùng cải thiện.

### 20.1. Ví dụ: CPU thấp nhưng request chậm

Có thể:
- Worker đang block I/O.
- Connection pool hết slot.
- Executor queue dài.
- Lock contention.
- Downstream latency tăng.

Kiểm tra pool pending, executor queue age, thread dump và trace. Không tăng CPU request chỉ vì latency tăng.

### 20.2. Ví dụ: heap ổn định nhưng container memory tăng

Có thể:
- Direct buffer hoặc native allocation tăng.
- Thread count tăng.
- mmap/page cache tăng.
- Process phụ tăng memory.
- Cgroup kernel memory tăng.

Đối chiếu NMT, BufferPoolMXBean, RSS và cgroup memory.stat.

### 20.3. Ví dụ: pool active không cao nhưng acquire timeout tăng

Có thể:
- Max pool size metric sai scope.
- Connection bị reserve hoặc pending validation.
- Connection creation chậm.
- Pool lock/contention.
- Timeout quá ngắn.
- Connection leak ở một subset hoặc pool partition.

Xem pending count, acquire histogram, create/validation duration và pool configuration.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đo utilization | Không thấy queue/wait | Thêm saturation metrics |
| Chỉ đo CPU và heap | Bỏ sót FD, direct, native, pool | USE theo từng resource |
| Dùng request làm CPU/memory capacity | Ratio sai | Dùng quota/limit thực thi |
| Gộp mọi timeout thành một counter | Không biết phase lỗi | Phân loại timeout origin |
| Chỉ xem average | p99 và outlier bị che | Histogram và per-instance view |
| Alert pool active=max ngay lập tức | False positive khi không có waiter | Kết hợp pending và acquire latency |
| Alert heap used cao trước GC | False positive | Post-GC live set và pause |
| Dùng raw URL/user ID làm label | Cardinality explosion | Label hữu hạn, chi tiết ở trace/log |
| Cộng metric ở nhiều scope | Double count | Xác định process/container/Pod/node |
| Không đo capacity denominator | Ratio vô nghĩa | Export limit/configuration metric |
| Chỉ xem fleet average | Che instance bão hòa | Per-instance max/percentile |
| Alert không có runbook | Khó hành động | Gắn owner, dashboard và bước xử lý |

## 22. Checklist bộ metric USE

- [ ] Liệt kê mọi tài nguyên runtime cần quản lý.
- [ ] Xác định scope và capacity denominator của từng metric.
- [ ] Có utilization cho CPU, heap, direct/native, threads, FD, pool và queue.
- [ ] Có saturation cho run queue, PSI, GC pressure, pending acquire, queue age và waiters.
- [ ] Có errors cho OOM, rejection, timeout, allocation, FD/socket và cleanup failure.
- [ ] Dùng gauge/counter/histogram đúng semantics.
- [ ] Đo duration bằng histogram để tổng hợp percentile.
- [ ] Có item count và byte budget cho queue/pending payload.
- [ ] Có per-instance và fleet view.
- [ ] Label có cardinality hữu hạn, không chứa ID động.
- [ ] Liên kết metric với trace/log mà không đưa dữ liệu nhạy cảm vào label.
- [ ] Alert kết hợp symptom, saturation và resource errors.
- [ ] Alert có cửa sổ, threshold theo SLO và runbook.
- [ ] Theo dõi cả heap và off-heap/cgroup memory.
- [ ] Kiểm thử instrumentation dưới burst và dependency degradation.
- [ ] Đảm bảo telemetry không tạo tải hoặc cardinality quá lớn.

USE giúp chuyển quan sát tài nguyên từ một tập gauge rời rạc thành câu hỏi vận hành có cấu trúc. Với mỗi CPU, vùng memory, thread pool, file descriptor, socket, connection pool và queue, hãy đo utilization so với capacity thực, saturation qua chờ đợi/pressure, và errors theo từng phase. Kết hợp histogram, queue age, per-instance view, fleet aggregation và runbook sẽ giúp phát hiện bottleneck trước khi tài nguyên cạn, phân biệt symptom với nguyên nhân và chọn hành động giảm tải phù hợp.
