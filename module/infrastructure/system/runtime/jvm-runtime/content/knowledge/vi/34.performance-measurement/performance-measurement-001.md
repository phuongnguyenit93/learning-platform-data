# Chọn mục tiêu độ trễ, thông lượng, bộ nhớ và chi phí CPU

Một dịch vụ Java có thể nhanh hơn theo một chỉ số nhưng kém đi theo một chỉ số khác. Tăng số thread có thể làm throughput tăng trong một khoảng tải nhưng khiến p99 latency và memory footprint xấu hơn. Tăng heap có thể giảm GC frequency nhưng làm container gần memory limit. Chọn collector ưu tiên pause ngắn có thể dùng thêm CPU và native memory. Vì vậy, câu hỏi đầu tiên khi đo hiệu năng không phải là “JVM cần flag nào?”, mà là “dịch vụ cần đạt kết quả nào, dưới workload nào và với ngân sách tài nguyên bao nhiêu?”.

Độ trễ (latency), thông lượng (throughput), bộ nhớ (memory) và chi phí CPU là bốn góc nhìn bổ sung cho nhau. Latency mô tả thời gian một operation hoàn thành. Throughput mô tả lượng công việc hoàn thành trong một đơn vị thời gian. Memory mô tả tài nguyên cần để giữ trạng thái và xử lý workload. CPU cost mô tả lượng năng lực tính toán cần cho mỗi operation hoặc trong một khoảng thời gian. Một quyết định runtime tốt phải cân bằng chúng theo mục tiêu sản phẩm, SLO, giới hạn hạ tầng và chi phí vận hành.

Bài học thuộc chương **Đo hiệu năng** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt latency, response time, throughput, concurrency và capacity.
- Chọn percentile latency phù hợp với trải nghiệm người dùng và SLO.
- Hiểu queueing, saturation, Little’s Law và quan hệ giữa concurrency với throughput.
- Đo CPU utilization, CPU time/request và chi phí CPU trên đơn vị công việc.
- Phân biệt heap used, live set, committed, RSS và container memory.
- Hiểu allocation rate, GC overhead, direct memory và native memory.
- Chọn mục tiêu ưu tiên theo kiểu workload và business requirement.
- Thiết kế workload, baseline, benchmark và load test phù hợp.
- Đọc trade-off khi tối ưu một metric làm metric khác xấu đi.
- Viết một performance objective và guardrail có thể kiểm chứng.

## 1. Bắt đầu từ mục tiêu dịch vụ

Hiệu năng là thuộc tính của một dịch vụ trong điều kiện sử dụng cụ thể. Cùng một ứng dụng có thể cần profile khác nhau theo môi trường: API tương tác cần phản hồi nhanh; batch worker cần hoàn thành dữ liệu trước deadline; stream processor cần duy trì throughput ổn định; utility process cần footprint thấp và startup nhanh.

Hãy mô tả mục tiêu bằng kết quả mà người dùng hoặc hệ thống phụ thuộc:

- Người dùng cần nhận response trong bao lâu?
- Hệ thống phải xử lý bao nhiêu request hoặc record mỗi giây?
- Peak traffic và burst có thể lớn đến mức nào?
- Một request hoặc một record được phép tiêu thụ bao nhiêu CPU?
- Process được cấp bao nhiêu memory và CPU?
- Dịch vụ cần scale lên/xuống hoặc khởi động lại trong bao lâu?
- Khi tải vượt capacity, hệ thống phải từ chối, queue hay degrade theo cách nào?

### Mục tiêu phải có điều kiện

“p99 dưới 200 ms” chưa đầy đủ nếu không nói endpoint, traffic mix, concurrency, region, dependency và cửa sổ đo. “10.000 request/second” cũng chưa đủ nếu không nêu error rate, payload, latency và tài nguyên tiêu thụ.

Một mục tiêu có thể kiểm chứng thường gồm:

1. Metric và đơn vị.
2. Phạm vi operation hoặc service.
3. Workload và môi trường.
4. Ngưỡng hoặc khoảng mục tiêu.
5. Cửa sổ quan sát.
6. Guardrail correctness, reliability và cost.

## 2. Latency, response time và các thành phần của một request

**Latency** là thời gian một operation cần để hoàn tất theo điểm bắt đầu/kết thúc đã định nghĩa. Với API, người dùng thường quan tâm thời gian từ lúc gửi request đến lúc nhận response. Trong hệ thống nội bộ, cần phân biệt thời gian xử lý tại service với thời gian end-to-end qua nhiều service.

Một request có thể đi qua nhiều giai đoạn:

~~~text
Client
  |
  v
Network / gateway
  |
  v
Queue wait
  |
  v
Application processing
  |       |        |
  |       |        +--> CPU / JIT / allocation / GC
  |       +-----------> Lock / executor wait
  +-------------------> Database / downstream I/O
  |
  v
Serialization / response
  |
  v
Network back to client
~~~

Tổng response time có thể bao gồm network, gateway, queueing, application work, dependency wait và serialization. Tối ưu CPU trong JVM chỉ tác động tới một phần của tổng thời gian.

### Phân rã latency

Dùng tracing hoặc instrumentation để đo các span quan trọng:

- Queue wait trước khi worker bắt đầu.
- Thời gian chạy code trong service.
- Thời gian chờ lock hoặc executor.
- Thời gian gọi database/broker/downstream.
- Thời gian serialize/deserialize.
- Network và gateway overhead.

Không cộng các span lồng nhau một cách tùy tiện vì một số span có thể bao gồm thời gian của span con. Cần hiểu cách tracing tool tính duration.

### Latency của operation và latency của dependency

Một endpoint có thể có p99 cao dù method Java chỉ tiêu thụ vài millisecond CPU, vì request chờ connection pool hoặc database. Khi đó, micro-optimization của method có thể không thay đổi trải nghiệm người dùng.

## 3. Percentile: p50, p95, p99 và tail latency

Latency thường có phân phối lệch: phần lớn request nhanh nhưng một số request rất chậm. Average không mô tả đầy đủ phần đuôi.

- **p50:** 50% operation hoàn thành trong hoặc dưới giá trị này; thường đại diện trải nghiệm trung vị.
- **p95:** 95% operation hoàn thành trong hoặc dưới giá trị này; hữu ích để theo dõi nhóm request chậm.
- **p99:** 99% operation hoàn thành trong hoặc dưới giá trị này; nhạy với tail behavior.
- **p99.9:** tập trung sâu hơn vào các request rất chậm, cần lượng mẫu đủ lớn.
- **Maximum:** request chậm nhất trong cửa sổ; rất nhạy với outlier và kích thước mẫu.

### Vì sao percentile quan trọng?

Ví dụ, một API có p50 là 35 ms, p95 là 90 ms và p99 là 900 ms. Average có thể vẫn trông chấp nhận được, nhưng một nhóm nhỏ người dùng gặp response gần một giây. Nếu SLO đặt ở p99, tối ưu average không đủ.

### Cần đủ mẫu

Percentile ở phần đuôi cần đủ số lượng request. Nếu chỉ có vài trăm request, p99 được ước lượng từ rất ít quan sát và dễ dao động. Hãy ghi sample count và thời gian đo cùng percentile.

### Không lấy trung bình percentile của các instance

p99 của instance A và p99 của instance B không thể cộng hoặc lấy trung bình đơn giản để ra p99 toàn fleet. Cần gộp histogram hoặc raw observations theo cách đúng.

### Histogram và bucket

Histogram cho phép gộp latency distribution giữa instance. Bucket cần đủ độ phân giải quanh SLO threshold. Bucket quá rộng có thể che khuất regression nhỏ nhưng có ý nghĩa.

## 4. Throughput và capacity

**Throughput** là số operation hoàn thành trong một đơn vị thời gian, ví dụ requests/second, records/second hoặc jobs/hour.

Cần phân biệt:

- Offered load: lượng công việc được gửi tới hệ thống.
- Accepted rate: lượng công việc được hệ thống chấp nhận.
- Completion throughput: lượng công việc hoàn tất.
- Successful throughput: lượng công việc hoàn tất đúng, không tính lỗi theo định nghĩa nghiệp vụ.

Nếu hệ thống trả lỗi nhanh, completion rate có thể cao nhưng successful throughput thấp.

### Capacity

Capacity là mức tải hệ thống có thể xử lý trong khi vẫn giữ các SLO và guardrail. Capacity không đơn giản là throughput cao nhất từng đạt được. Nếu throughput tăng nhưng p99 vượt SLO hoặc error rate tăng mạnh, đó không phải capacity hữu ích.

### Throughput curve

Khi offered load tăng, throughput thường tăng cho tới khi một tài nguyên bão hòa. Sau điểm đó, throughput có thể đi ngang hoặc giảm trong khi queue và latency tăng.

~~~text
Throughput
   ^
   |                 _________
   |              __/
   |           __/
   |        __/
   |_______/____________________> Offered load
                    saturation
~~~

Đường cong chỉ minh họa hình dạng phổ biến. Mỗi hệ thống có điểm saturation và hành vi overload khác nhau.

### Đo throughput đúng

- Đếm operation hoàn tất, không chỉ operation được gửi.
- Phân biệt success/error/timeout/retry.
- Giữ workload mix ổn định khi so sánh.
- Ghi tài nguyên tiêu thụ cùng throughput.
- Theo dõi queue depth và backlog.
- Đo cả peak và steady-state.

## 5. Concurrency, queueing và Little’s Law

Concurrency là số operation đang được xử lý hoặc tồn tại đồng thời trong hệ thống. Concurrency cao có thể giúp che thời gian chờ I/O, nhưng cũng làm tăng queueing, memory retention, lock contention và áp lực dependency.

Little’s Law mô tả quan hệ trong hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- L là số operation trung bình đang ở trong hệ thống.
- λ là throughput/arrival rate trung bình trong trạng thái ổn định.
- W là thời gian trung bình một operation ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn tất 500 request/second và thời gian trung bình trong hệ thống là 0,2 giây, số request trung bình đang tồn tại xấp xỉ 100.

Đây là quan hệ thống kê cho hệ thống ổn định, không phải công thức để tự chọn thread pool size. Nó giúp hiểu vì sao latency tăng sẽ kéo số request đang tồn tại và lượng state cần giữ tăng theo.

### Queueing và saturation

Khi arrival rate gần hoặc vượt service capacity, queue có thể tăng nhanh. Request giữ payload, context, future, buffer hoặc object graph trong thời gian chờ, làm memory tăng. Queue dài cũng làm latency xấu dù CPU chưa chắc bận hết.

### Bounded queue và backpressure

Một queue không giới hạn có thể biến overload thành memory exhaustion. Dùng queue có giới hạn, timeout, rejection hoặc backpressure theo semantics của dịch vụ. Khi không thể xử lý thêm, từ chối sớm có kiểm soát thường an toàn hơn giữ vô hạn request.

## 6. Open-loop và closed-loop workload

Mô hình phát request ảnh hưởng cách load test phản ánh hệ thống.

### Closed-loop

Client gửi request tiếp theo sau khi request trước hoàn thành. Khi service chậm, tốc độ gửi giảm theo response time. Mô hình này phù hợp một số hệ thống có số client cố định, nhưng có thể che overload vì load generator tự giảm offered load.

### Open-loop

Load generator phát request theo arrival rate đã định, độc lập hơn với response time. Mô hình này phù hợp để mô phỏng traffic đến liên tục và quan sát queueing khi service không theo kịp.

### Coordinated omission

Nếu load generator chỉ phát request mới sau khi request cũ hoàn tất, khoảng thời gian service bị chậm có thể không được phản ánh đầy đủ trong latency sample. Đây là coordinated omission: phép đo bỏ qua những request đáng lẽ đã được gửi trong thời gian hệ thống bị stall.

Chọn tool và mode có thể ghi nhận scheduled send time, actual send time và response time phù hợp. Báo cáo cần nói rõ cách đo latency.

### Chọn mô hình theo câu hỏi

- API nhận traffic từ nhiều client độc lập: cân nhắc open-loop.
- Worker pool xử lý một tập task hữu hạn: closed-loop có thể mô tả concurrency thực tế.
- Hệ thống tương tác theo số user đang hoạt động: mô hình user/session có think time có thể phù hợp.
- Batch job: đo records/second, completion time và backlog.

## 7. CPU utilization và CPU cost

CPU utilization cho biết CPU đang bận ở mức nào trong một khoảng thời gian. Nó không cho biết một request tiêu tốn bao nhiêu CPU và cũng không tự chứng minh CPU là bottleneck.

### Các metric CPU cần phân biệt

- Process CPU utilization: phần CPU process đang dùng.
- Container CPU usage: CPU được cgroup ghi nhận.
- Host CPU utilization: mức dùng CPU toàn máy.
- CPU time: thời gian CPU thực sự chạy cho process/thread.
- CPU throttling: thời gian container bị hạn chế do quota.
- CPU per request: CPU time phân bổ cho mỗi operation hoàn tất.
- CPU per record/job: chi phí tính toán cho đơn vị công việc.

### CPU cost per operation

Một cách đo hiệu quả là:

\[
CPU/op = \frac{\text{CPU time trong cửa sổ}}{\text{số operation hoàn tất trong cửa sổ}}
\]

Đơn vị có thể là CPU-milliseconds/request hoặc CPU-seconds/1.000 records. Cần tính theo operation thành công nếu mục tiêu là cost cho công việc hữu ích.

### Vì sao utilization đơn lẻ dễ gây hiểu nhầm?

- CPU 100% có thể là application code, GC, JIT, spin loop hoặc agent.
- CPU 30% có thể vẫn bị throttling nếu container chỉ được cấp một phần core hoặc có quota burst behavior.
- CPU thấp cùng latency cao có thể chỉ ra I/O wait, lock wait, queueing hoặc dependency bottleneck.
- CPU utilization giảm có thể do throughput giảm, không phải code hiệu quả hơn.

### CPU-seconds và cost

Nếu hai phiên bản xử lý cùng lượng request, phiên bản dùng ít CPU-seconds hơn có thể giảm chi phí compute. Nhưng cần kiểm tra latency, error rate, memory footprint và số replica cần thiết.

## 8. CPU quota và throttling trong container

Container có thể bị giới hạn CPU bởi quota/period hoặc cpuset. Số CPU host nhìn thấy không nhất thiết là số CPU process được phép sử dụng.

### Các yếu tố cần ghi

- CPU request và limit trong orchestration.
- cgroup quota/period.
- cpuset.
- JVM available processors.
- Container CPU usage.
- Throttled periods và throttled time.
- Host CPU pressure.

### JVM container awareness

HotSpot có thể đọc một số giới hạn container tùy JDK/vendor/version và cgroup. Xác minh JVM nhận biết số processor và memory limit nào bằng runtime diagnostics, VM.info và metrics. Không suy ra từ YAML deployment một cách máy móc.

### ActiveProcessorCount

Tùy chọn ActiveProcessorCount có thể điều khiển số processor JVM dùng trong một số quyết định nội bộ. Nó không tạo thêm CPU và không bỏ quota của cgroup. Chỉ đặt khi đã chứng minh JVM nhận sai CPU capacity hoặc cần giới hạn concurrency nội bộ có chủ đích.

### Throttling làm sai lệch benchmark

Nếu candidate bị throttling nhiều hơn baseline, throughput/latency khác nhau có thể do quota hoặc noisy neighbor. Ghi throttled time cùng CPU/request và kết quả ứng dụng.

## 9. Memory: không chỉ là heap

Memory là một budget gồm nhiều thành phần. Java heap chứa object; process JVM còn dùng metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, memory-mapped files và shared libraries.

### Các metric khác nhau

| Metric | Ý nghĩa |
|---|---|
| Heap used | Object memory đang được sử dụng theo metric JVM |
| Live set | Object còn reachable sau collection phù hợp |
| Heap committed | Heap JVM đã commit để sử dụng |
| Heap max | Giới hạn heap tối đa |
| Metaspace | Class metadata ngoài heap |
| Direct memory | Backing memory cho direct buffers |
| RSS | Resident pages của process theo OS |
| PSS | Shared resident pages được phân bổ theo tỷ lệ |
| Cgroup memory | Memory accounting ở phạm vi container/cgroup |

Không cộng các metric khác phạm vi để tạo một tổng memory giả. Hãy biết nguồn đo và định nghĩa.

### Heap used thấp nhưng RSS cao

Có thể do direct buffer, thread stacks, metaspace, code cache, native library, mapped files hoặc shared pages. Đối chiếu JMX, BufferPoolMXBean, NMT, smaps và cgroup metrics.

### GC không bảo đảm RSS giảm

GC thu hồi object nhưng JVM/allocator có thể giữ vùng committed để tái sử dụng. RSS có thể không giảm ngay. Đây không tự động là memory leak.

## 10. Allocation rate, live set và GC overhead

Hai ứng dụng có cùng heap max có thể có hành vi GC rất khác nhau.

- Allocation rate: lượng object memory được tạo trong một đơn vị thời gian.
- Live set: object còn reachable sau collection.
- Promotion rate: lượng object được chuyển sang vùng sống lâu hơn theo mô hình collector.
- GC frequency: tần suất collection.
- Pause time: thời gian ứng dụng bị dừng do collection/safepoint liên quan.
- GC CPU: CPU dành cho công việc collector.
- Reclaimed bytes: dung lượng được thu hồi theo metric/log của collector.

### Allocation rate cao

Nhiều object ngắn hạn có thể làm young collection diễn ra thường xuyên. Giảm allocation có thể giảm GC work, nhưng cần kiểm tra code change có làm tăng retained heap hoặc CPU cost không.

### Live set cao

Object còn reachable chiếm heap sau GC. Tăng Xmx không loại bỏ retention; có thể chỉ trì hoãn thời điểm chạm giới hạn. Dùng heap dump, dominator tree và path to GC roots để tìm nguyên nhân khi cần.

### GC overhead

Không chỉ đo pause. Collector concurrent có thể giảm stop-the-world pause nhưng tiêu thụ thêm CPU và native memory. Một profile latency tốt hơn có thể đổi bằng CPU cost hoặc capacity thấp hơn.

## 11. Chi phí CPU, memory và latency liên hệ với nhau thế nào?

Một thay đổi runtime thường tạo hiệu ứng dây chuyền.

| Thay đổi | Lợi ích có thể có | Chi phí/rủi ro có thể có |
|---|---|---|
| Tăng heap | Ít collection hơn trong một số workload | RSS/commit tăng, container OOM |
| Đổi collector | Pause/throughput thay đổi theo workload | GC CPU, native memory, tuning complexity |
| Tăng thread count | Che thời gian I/O wait, tăng concurrency | Stack memory, queueing, context switch, downstream overload |
| Tăng queue capacity | Hấp thụ burst ngắn | Request retention, tail latency, memory growth |
| Thêm cache | Giảm CPU/I/O khi hit | Retained heap, invalidation, contention |
| Dùng direct buffer | Giảm copy hoặc phù hợp I/O API | Native memory, lifecycle/cleanup |
| Giảm allocation | Có thể giảm GC work | Code complexity hoặc object retention |
| Tăng batch size | Giảm overhead per record | Peak memory, latency từng batch, recovery cost |

### Tối ưu cục bộ có thể làm tổng thể xấu đi

Giảm latency của method có thể làm request đến database nhanh hơn, nhưng nếu concurrency tăng và database không tăng capacity, queue ở downstream có thể dài hơn. Tối ưu một component cần đo toàn request path.

### Bottleneck dịch chuyển

Khi một bottleneck được loại bỏ, bottleneck tiếp theo có thể trở nên nổi bật. Sau khi giảm CPU parsing, service có thể trở thành database-bound. Sau khi giảm GC pause, p99 có thể bị chi phối bởi lock hoặc network.

## 12. SLO, SLA và error budget cho hiệu năng

SLO là mục tiêu nội bộ có thể đo; SLA là cam kết với khách hàng hoặc đối tác; error budget là mức vi phạm cho phép trong một cửa sổ theo chính sách tổ chức.

### Ví dụ SLO

- 99% request của endpoint quan trọng hoàn tất dưới 300 ms trong cửa sổ 30 ngày.
- Successful throughput tối thiểu 800 request/second ở peak profile đã định.
- Error rate dưới 0,1%.
- Peak container memory dưới 80% limit trong workload chuẩn.
- CPU-seconds trên 1.000 request không vượt budget.
- Startup-to-ready dưới 20 giây.

Các ngưỡng chỉ là ví dụ. Dùng yêu cầu thật của dịch vụ để chọn.

### Không tối ưu một SLO riêng lẻ

Nếu p99 cải thiện nhưng error rate tăng, dịch vụ có thể không đạt SLO tổng thể. Nếu throughput tăng nhưng CPU cost gấp đôi, chi phí vận hành có thể không chấp nhận được.

### Guardrail

Guardrail là metric phải giữ trong giới hạn khi thử một tối ưu. Ví dụ, p99 phải giảm nhưng error rate, peak memory và CPU/request không được vượt ngưỡng. Đặt guardrail trước experiment để tránh chọn metric thuận lợi sau khi đã thấy kết quả.

## 13. Chọn metric ưu tiên theo kiểu dịch vụ

Không có thứ tự ưu tiên duy nhất. Hãy chọn metric dẫn dắt theo tác động nghiệp vụ, rồi đặt các metric khác làm guardrail.

| Kiểu dịch vụ | Metric dẫn dắt | Guardrail quan trọng |
|---|---|---|
| API tương tác | p95/p99 latency | Error rate, throughput, CPU/request, memory |
| API public theo traffic lớn | Successful throughput | p99, saturation, cost/request |
| Batch worker | Completion time hoặc records/second | Correctness, peak memory, retry/recovery |
| Stream processor | Events/second và consumer lag | Processing latency, duplicate/loss, CPU/memory |
| Cache service | Hit ratio và request latency | Memory, eviction, consistency, CPU |
| Search/indexing | Query p99 hoặc indexing throughput | Heap/live set, disk I/O, CPU |
| Startup-sensitive service | Time-to-ready và first-request latency | Steady-state throughput, footprint |
| Cost-sensitive worker | CPU-seconds/record và memory-hours | Deadline, error rate, backlog |

### API tương tác

Người dùng cảm nhận thời gian response và lỗi. Ưu tiên latency percentiles và successful response rate. Throughput vẫn quan trọng để biết service chịu được peak traffic mà không tạo queue dài.

### Batch worker

Batch thường được đánh giá bằng completion time hoặc records/second. Một batch có thể chấp nhận latency cao hơn API nếu deadline hoàn thành được giữ và memory peak an toàn. Đo checkpoint, retry và thời gian phục hồi khi worker restart.

### Stream processor

Throughput cao không đủ nếu consumer lag tăng liên tục. Theo dõi processing latency, lag, ordering, duplicate/loss và thời gian catch up sau burst.

### Cost-sensitive service

Nếu mục tiêu là giảm chi phí, đo CPU-seconds và memory-hours trên đơn vị công việc hữu ích. Đừng giảm replica hoặc heap đến mức error rate và tail latency vi phạm SLO.

## 14. CPU cost per request và cost per unit of work

CPU cost giúp so sánh hiệu quả tài nguyên giữa hai phiên bản hoặc hai cấu hình.

### Công thức cơ bản

Nếu trong cửa sổ đo process dùng 120 CPU-seconds và hoàn tất 60.000 request thành công:

\[
CPU/request = \frac{120}{60\,000} = 0.002 \text{ CPU-seconds}
\]

Tức khoảng 2 CPU-milliseconds cho mỗi request thành công.

Có thể chuẩn hóa:

\[
CPU/1000\ requests = \frac{CPU\ seconds}{successful\ requests} \times 1000
\]

### Phải tính cùng output hữu ích

Nếu candidate trả lỗi nhanh hơn, CPU/request có thể giảm nhưng successful throughput cũng giảm. Vì vậy, denominator nên là operation thành công theo định nghĩa nghiệp vụ, đồng thời báo cáo error/timeout riêng.

### Phân bổ CPU

Với nhiều process trong cùng container, cần tách process hoặc dùng cgroup metrics đúng phạm vi. Với service nhiều instance, tổng CPU cost có thể tính theo fleet nhưng phải dùng cùng cửa sổ và cùng loại workload.

### CPU utilization và CPU cost có thể đi ngược

Candidate có thể dùng CPU utilization cao hơn nhưng hoàn tất nhiều request hơn, khiến CPU/request giảm. Hoặc utilization thấp hơn vì throughput tụt. Chỉ nhìn utilization sẽ kết luận sai.

## 15. Memory cost per request và footprint

Memory có nhiều cách nhìn:

- Footprint cố định khi process idle.
- Peak memory trong warm-up hoặc traffic burst.
- Heap live set sau GC.
- Allocation bytes/request.
- Native/direct memory.
- RSS/PSS và cgroup memory.
- Memory-hours theo replica và thời gian.

### Allocation bytes/request

\[
Allocation/request = \frac{\text{bytes allocated trong cửa sổ}}{\text{request hoàn tất}}
\]

Metric này giúp nhận biết code tạo nhiều object cho mỗi request. Tuy nhiên, allocation không bằng retained memory. Object có thể được thu hồi nhanh; ngược lại, cache hoặc queue có thể giữ object lâu dù allocation rate thấp.

### Memory-hours

Một service chạy 10 replica, mỗi replica giữ trung bình 2 GiB trong 24 giờ tiêu thụ xấp xỉ 480 GiB-hours theo cách tính dung lượng nhân thời gian. Cách quy đổi chi phí tiền tệ phụ thuộc nền tảng và loại instance.

### Peak quan trọng với giới hạn

Container OOM thường liên quan peak hoặc memory pressure, không chỉ average. Theo dõi peak cgroup memory và headroom khi warm-up, GC, batch, cache fill và traffic burst.

### RSS không phải heap

Đối chiếu heap used/committed với metaspace, code cache, thread stacks, direct buffer, JNI/native, mapped files và shared pages. Nếu heap ổn định nhưng RSS tăng, mở rộng điều tra sang off-heap và OS mappings.

## 16. Cost efficiency và capacity planning

Capacity planning trả lời hệ thống cần bao nhiêu tài nguyên để đáp ứng workload mục tiêu. Cost efficiency đo lượng tài nguyên cần cho một đơn vị công việc.

### Một số metric hiệu quả

- CPU-seconds / 1.000 request thành công.
- GiB-hours / 1 triệu record.
- Cost / transaction hoàn tất.
- Successful requests / vCPU.
- Records / GiB-hour.
- Peak memory / replica.
- Throughput tại p99 latency giới hạn.

### Capacity không chỉ là điểm throughput tối đa

Chọn operating point trước khi saturation khiến hệ thống còn headroom cho burst, GC, noisy neighbor và sự cố dependency. Chạy liên tục ở 100% CPU hoặc queue đầy có thể làm latency và reliability suy giảm nhanh.

### Headroom

Headroom là phần capacity dự phòng. Mức cần thiết phụ thuộc traffic variability, autoscaling delay, recovery time, dependency limits và SLO. Không dùng một tỷ lệ phần trăm chung cho mọi service.

### Autoscaling

Autoscaler có thể phản ứng theo CPU, memory, queue depth hoặc custom metrics. Nếu scale signal chậm hơn traffic burst, queue có thể tăng trước khi replica mới sẵn sàng. Cần đo startup-to-ready và thời gian warm-up cùng scaling behavior.

## 17. Thiết kế workload đo phù hợp

Kết quả benchmark chỉ có ý nghĩa trong phạm vi workload đã thử.

### Mô tả workload

Ghi rõ:

- Request/operation mix.
- Payload size và phân bố.
- Dataset và cardinality.
- Cache warm/cold.
- Arrival rate, concurrency và burst.
- Read/write ratio.
- Error/retry ratio.
- Dependency latency và connection pool.
- Duration, warm-up và steady-state window.

### Workload đại diện và workload biên

Thử workload bình thường, peak, burst, payload lớn, cardinality cao, cache cold, dependency chậm và failure/retry path. Một tối ưu có thể tốt với input phổ biến nhưng gây memory spike ở input lớn.

### Open-loop/closed-loop

Chọn load model theo traffic pattern. Ghi offered rate, actual completion rate, queue depth và coordinated omission handling. Đảm bảo load generator đủ capacity để không trở thành bottleneck.

### Reproducibility

Lưu artifact, JDK, flags, container limits, dataset, command, tool version và raw results. Chạy baseline và candidate trong điều kiện tương đương.

## 18. JMH, load test và production measurement

Ba cách đo phục vụ ba câu hỏi khác nhau.

| Phương pháp | Câu hỏi phù hợp | Giới hạn |
|---|---|---|
| JMH microbenchmark | Method/operation Java nào nhanh hơn? | Không mô phỏng đầy đủ service/dependency/queue |
| Load test | Service hoạt động thế nào dưới traffic? | Phụ thuộc workload, environment và load generator |
| Production telemetry | Hành vi thật trong traffic thực tế? | Khó kiểm soát biến số và cần rollout an toàn |

### JMH

Dùng JMH để so sánh code path hẹp, kiểm soát warm-up, fork, measurement và tránh dead-code elimination. Không suy ra trực tiếp p99 của toàn API từ một microbenchmark.

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class TransformBenchmark {
    private byte[] input;

    @Setup(Level.Trial)
    public void setup() {
        input = createRepresentativeInput();
    }

    @Benchmark
    public int transform() {
        return transformInput(input);
    }
}
~~~

Đây là skeleton minh họa; hàm createRepresentativeInput và transformInput đại diện logic ứng dụng. Kết quả cần được tiêu thụ để tránh compiler loại bỏ công việc không quan sát được.

### Load test

Dùng workload gần production để đo latency distribution, throughput, CPU, memory, queue và dependency. Cố định môi trường hoặc ghi lại sai khác.

### Production telemetry

Dùng canary/A-B hoặc rollout theo tỷ lệ nhỏ để xác minh trên traffic thật. So sánh cùng nhóm endpoint, tenant, region, instance class và traffic mix. Có rollback threshold trước khi bắt đầu.

## 19. Warm-up, JIT và phân biệt cold-start với steady-state

Java runtime thay đổi theo thời gian sau khi process khởi động.

Cold-start có thể bao gồm:

- JVM process startup.
- Class loading và initialization.
- Dependency injection và framework scanning.
- Kết nối database/broker.
- TLS setup.
- JIT compilation và profile collection.
- Cache population.

Steady-state đo sau khi các cơ chế này đã ổn định hơn.

### Không trộn hai câu hỏi

Nếu service sống lâu, steady-state throughput có thể là mục tiêu chính. Nếu process scale-to-zero hoặc job chạy ngắn, startup và first-request latency có thể quan trọng ngang steady state.

### Warm-up phải đại diện

Warm-up với input nhỏ hoặc một loại request có thể tạo JIT profile không giống production. Dùng workload gần phân bố thật và ghi rõ thời gian warm-up.

### Fork và process isolation

JMH fork giúp cô lập JVM state giữa các lần đo. Load test service cũng nên có baseline process mới hoặc quy trình warm-up nhất quán khi so candidate.

## 20. Phân tích kết quả và tránh kết luận sai

Khi so sánh hai cấu hình, không nhìn một metric đơn lẻ.

### Ví dụ bảng kết quả

| Metric | Baseline | Candidate | Đánh giá |
|---|---:|---:|---|
| p50 latency | 40 ms | 38 ms | Tốt hơn |
| p99 latency | 180 ms | 240 ms | Xấu hơn |
| Successful throughput | 900 req/s | 980 req/s | Tốt hơn |
| Error rate | 0,05% | 0,08% | Xấu hơn |
| CPU/request | 2,4 ms | 2,1 ms | Tốt hơn |
| Peak cgroup memory | 4,8 GiB | 5,7 GiB | Xấu hơn |

Candidate có throughput và CPU/request tốt hơn nhưng p99, error rate và peak memory xấu hơn. Quyết định phụ thuộc SLO và guardrail; nếu p99 hoặc memory vượt ngưỡng, không thể chỉ dựa vào throughput để giữ cấu hình.

### Noise và effect size

Lặp lại benchmark/load test. Xem phân phối và biến thiên. Mức cải thiện nhỏ hơn noise không phải bằng chứng chắc chắn.

### So sánh đúng cửa sổ

Baseline và candidate cần cùng thời lượng, warm-up, request mix, cache state và dependency conditions. Nếu một lần chạy có traffic dễ hơn, kết luận bị bias.

### Correlation không phải nguyên nhân

CPU tăng cùng latency không chứng minh CPU gây latency. Dùng profile/trace để xác định request dành thời gian ở đâu. GC pause xảy ra cùng lúc với p99 spike cũng cần kiểm tra xem pause có đủ dài và đủ phổ biến để giải thích spike không.

## 21. Ví dụ: chọn mục tiêu cho API tương tác

Giả sử một API phục vụ người dùng có SLO p99 dưới 300 ms, error rate dưới 0,1% và peak 1.000 successful request/second.

### Baseline

Đo p50/p95/p99, throughput, error rate, CPU/request, throttling, heap live set, allocation, GC pause, RSS, direct memory và database latency.

Giả sử p99 tăng lên 700 ms khi peak traffic, CPU chỉ 55%, GC pause thấp, queue wait và database connection wait tăng.

### Giả thuyết

Bottleneck chính có thể nằm ở connection pool hoặc concurrency vượt capacity database, không phải collector.

### Thay đổi thử nghiệm

- Giới hạn concurrency và queue.
- Điều chỉnh connection pool trong giới hạn database.
- Thêm timeout và backpressure phù hợp.
- Giữ collector/heap hiện tại trong experiment đầu.

### Metric quyết định

p99, successful throughput, error rate, queue wait, pool wait, database utilization, CPU/request và memory peak.

Nếu p99 giảm và successful throughput giữ mục tiêu mà error/memory không xấu, giữ thay đổi. Nếu throughput giảm dưới mục tiêu, tiếp tục tìm operating point hoặc tăng capacity dependency.

## 22. Ví dụ: chọn mục tiêu cho batch worker

Một worker xử lý file lớn cần hoàn thành trong 45 phút. Mục tiêu chính là records/second và completion time; memory peak không được vượt 5 GiB container limit.

### Baseline

Ghi records/second, completion time, CPU-seconds/record, allocation bytes/record, heap live set, GC CPU, pause, direct buffer, RSS/cgroup peak và downstream rate.

### Các lựa chọn

- Batch size tăng: có thể giảm overhead per record nhưng tăng peak memory.
- Worker count tăng: có thể tăng throughput nhưng tăng queue, stack và dependency load.
- Giảm allocation: có thể giảm GC work nhưng cần tránh code phức tạp hoặc giữ object lâu.
- Đổi collector: chỉ nên thử khi GC evidence cho thấy collector chi phối completion time.

### Metric quyết định

Completion time, successful records/second, CPU-seconds/record, peak cgroup memory, GC overhead, error/retry và checkpoint recovery time.

Chọn cấu hình đạt deadline với headroom an toàn. Không chọn batch size lớn nhất nếu nó khiến OOM kill hoặc làm recovery quá tốn kém.

## 23. Ví dụ: cost-sensitive service

Một worker chạy liên tục, có throughput đủ cao nhưng chi phí compute lớn.

### Mục tiêu

Giảm CPU-seconds trên 1.000 record thành công và memory-hours trên 1 triệu record, trong khi giữ completion deadline và error rate.

### Cách đo

- Ghi tổng CPU time và successful records.
- Đo memory footprint theo thời gian.
- Đo allocation, GC CPU và direct memory.
- Theo dõi replica count và autoscaling.
- Ghi workload mix và dependency latency.

### Trade-off

Giảm concurrency có thể giảm peak memory và throttling nhưng kéo dài completion time. Tăng batch size có thể giảm CPU overhead nhưng tăng memory peak. Cần so sánh cost per unit cùng deadline, không tối ưu một phía.

## 24. Quy trình chọn và ưu tiên mục tiêu

1. **Xác định người dùng và business outcome.** Người dùng cần phản hồi nhanh, batch cần hoàn thành đúng hạn hay hệ thống cần giảm chi phí?
2. **Viết SLO và guardrail.** Chọn latency percentile, successful throughput, error rate, memory peak và CPU cost.
3. **Mô tả workload.** Request mix, payload, concurrency, arrival model, cache, dependency và peak.
4. **Đo baseline.** Dùng cùng artifact/JDK/environment và ghi đủ metric.
5. **Tìm bottleneck.** Kết hợp trace, JFR, GC log, thread dump, heap/NMT và OS metrics.
6. **Chọn một mục tiêu dẫn dắt.** Các metric còn lại làm guardrail.
7. **Thử thay đổi có kiểm soát.** Một yếu tố chính, cùng workload, nhiều lần đo.
8. **Đánh giá lợi ích và chi phí.** Xem percentile, throughput, CPU/request, memory peak, correctness và noise.
9. **Rollout có kiểm soát.** Canary, dashboard, stop criteria và rollback.
10. **Ghi quyết định.** Lưu cấu hình, bằng chứng, trade-off và lý do giữ/loại.

## 25. Checklist chọn metric

### Trước khi đo

- [ ] Mục tiêu nghiệp vụ được mô tả.
- [ ] SLO và guardrail có metric, đơn vị và cửa sổ.
- [ ] Workload, payload, concurrency và arrival model rõ.
- [ ] Dependency và resource limits được ghi.
- [ ] Baseline có JDK, flags, image và artifact identity.
- [ ] Load generator đủ capacity.

### Trong khi đo

- [ ] Latency có p50/p95/p99 và sample count.
- [ ] Throughput phân biệt offered, completed và successful.
- [ ] Error/timeout/retry được ghi.
- [ ] CPU utilization đi cùng CPU/request và throttling.
- [ ] Heap/live set/allocation/GC được theo dõi.
- [ ] RSS/PSS/direct/native/cgroup memory được phân biệt.
- [ ] Queue depth, concurrency và dependency wait được quan sát.
- [ ] Cold-start và steady-state được đo riêng khi cần.

### Khi ra quyết định

- [ ] Kết quả lặp lại và vượt noise.
- [ ] Metric dẫn dắt đạt mục tiêu.
- [ ] Guardrail không bị vi phạm.
- [ ] Correctness và business outcome được giữ.
- [ ] Chi phí CPU/memory và capacity được tính.
- [ ] Có canary, rollback threshold và decision record.

## 26. Bài tập tự kiểm tra

### Bài 1: Average tốt nhưng p99 xấu

Một API có average latency giảm 15%, nhưng p99 tăng từ 250 ms lên 900 ms.

**Câu hỏi:** Vì sao không thể kết luận candidate tốt hơn? Những metric và trace nào cần xem?

**Gợi ý:** Queue wait, lock, GC, dependency tail, histogram và error rate.

### Bài 2: Throughput cao nhưng error tăng

Candidate xử lý 1.500 request/second so với 1.200 của baseline, nhưng error rate tăng từ 0,05% lên 2%.

**Câu hỏi:** Successful throughput là bao nhiêu? Có đạt capacity mục tiêu không?

**Gợi ý:** Phân biệt offered/completed/successful throughput và áp dụng error guardrail.

### Bài 3: CPU utilization thấp nhưng latency cao

CPU chỉ 35%, p99 vượt SLO và queue depth tăng.

**Câu hỏi:** Những bottleneck nào có thể giải thích hiện tượng? Cần dùng thread dump/JFR/trace ra sao?

**Gợi ý:** I/O wait, connection pool, lock, downstream và executor queue.

### Bài 4: CPU cost giảm nhưng memory tăng

Candidate giảm CPU-seconds/request 20%, nhưng RSS tăng 1,5 GiB và container gần limit.

**Câu hỏi:** Cần kiểm tra những vùng memory nào? Khi nào trade-off có thể chấp nhận?

**Gợi ý:** Heap live set, direct buffers, metaspace, thread stacks, native memory và peak cgroup usage.

### Bài 5: Chọn load model

Service nhận traffic từ nhiều client độc lập. Closed-loop load test không tạo queue dù production thường bị overload.

**Câu hỏi:** Vì sao? Bạn sẽ thay đổi load model và cách ghi latency như thế nào?

**Gợi ý:** Open-loop, arrival rate độc lập và coordinated omission.

### Bài 6: Cost-sensitive batch worker

Batch hoàn thành trong 30 phút nhưng dùng nhiều CPU. Giảm worker count làm CPU cost thấp hơn nhưng batch mất 60 phút, vượt deadline 45 phút.

**Câu hỏi:** Cấu hình nào đạt mục tiêu? Cần tối ưu metric nào tiếp?

**Gợi ý:** Deadline là guardrail; thử batch size/algorithm/allocation thay vì chỉ giảm concurrency.

### Bài 7: Viết performance objective

Chọn một dịch vụ Java và viết mục tiêu gồm latency hoặc completion time, successful throughput, memory peak, CPU cost, workload và guardrail.

**Câu hỏi:** Làm sao chứng minh mục tiêu đạt được trong staging và production?

**Gợi ý:** Baseline, load model đại diện, nhiều lần đo, canary và telemetry sau deploy.

## 27. Ghi nhớ khi chọn mục tiêu hiệu năng

Bốn nhóm metric trả lời bốn câu hỏi khác nhau:

1. **Latency:** Một operation mất bao lâu và phần đuôi phân phối có đáp ứng trải nghiệm/SLO không?
2. **Throughput:** Hệ thống hoàn thành bao nhiêu công việc hữu ích trong một đơn vị thời gian và còn headroom tới saturation không?
3. **Memory:** Process/cgroup cần bao nhiêu bộ nhớ ở steady state và peak, gồm heap lẫn native/off-heap?
4. **CPU cost:** Mỗi operation thành công tiêu thụ bao nhiêu năng lực tính toán và chi phí đó có phù hợp capacity/budget không?

Không chọn mục tiêu từ một dashboard hoặc một lần benchmark. Hãy bắt đầu từ business outcome, mô tả workload và giới hạn môi trường, đo baseline bằng metric có định nghĩa rõ, rồi chọn một mục tiêu dẫn dắt cùng guardrail. Một cấu hình chỉ thực sự tốt khi latency, successful throughput, memory và CPU cost đáp ứng ưu tiên dịch vụ mà correctness, reliability và khả năng vận hành vẫn được giữ vững.
