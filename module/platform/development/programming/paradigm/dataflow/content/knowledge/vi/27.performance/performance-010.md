# Kiểm tra mức sử dụng CPU, I/O, bộ nhớ và thu gom rác

> **Ý chính:** Tối ưu hiệu năng dataflow bắt đầu bằng việc xác định stage nào đang giới hạn throughput hoặc freshness. CPU utilization cao có thể là tính toán thật, nhưng cũng có thể là serialization, compression hoặc garbage collection. CPU thấp không chứng minh hệ thống rảnh: worker có thể đang chờ network, connection pool, lock hoặc downstream. Heap còn trống cũng không loại trừ memory pressure vì queue, direct buffer, thread stack và native memory có thể làm process/container chạm giới hạn. Cần đo CPU time, wall time, I/O latency, queue wait, allocation rate, live set, GC pause và backlog theo cùng một timeline trước khi thay đổi cấu hình.

Bài học thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Nội dung đặt đo lường tài nguyên vào đồ thị dataflow: source đọc dữ liệu, operator biến đổi, edge/queue chuyển kết quả, scheduler cấp worker và sink ghi dữ liệu. Trọng tâm là phân biệt CPU-bound với I/O-bound, tìm điểm nghẽn theo stage, hiểu heap và native memory, đọc tín hiệu GC, dùng Java Flight Recorder và GC log, rồi điều chỉnh batch, concurrency, queue và executor dựa trên số đo.

## 1. Hiệu năng phải được đo trên toàn graph

Một pipeline có thể có throughput tổng thấp dù phần lớn operator chạy nhanh. Chỉ một stage chậm, một sink giới hạn hoặc một queue tăng liên tục cũng có thể làm cả graph mất freshness.

~~~mermaid
flowchart LR
    S["Source"] --> Q1["Input queue"]
    Q1 --> C["CPU transform"]
    C --> Q2["In-flight / buffer"]
    Q2 --> I["I/O enrichment"]
    I --> Q3["Output queue"]
    Q3 --> K["Sink"]
    C -. "CPU, allocation, GC" .-> M["Runtime metrics"]
    I -. "network, pool wait" .-> M
    K -. "write latency, retry" .-> M
~~~

Mỗi stage cần được quan sát bằng ít nhất bốn nhóm số liệu:
- **Rate:** số phần tử hoặc batch xử lý mỗi giây.
- **Latency:** thời gian chờ và thời gian xử lý.
- **Capacity:** số worker, queue capacity, connection và in-flight task.
- **Resource:** CPU, memory, GC, network và disk.

Không nên chỉ nhìn CPU hoặc tổng job duration. Hãy xác định stage nào có queue tăng, service time cao, retry nhiều hoặc tài nguyên bão hòa.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt CPU time, wall-clock latency và queue wait.
2. Nhận diện CPU-bound, I/O-bound, lock-bound và downstream-bound.
3. Đo throughput, latency, backlog và in-flight work theo stage.
4. Ước lượng memory do heap, queue, buffer, thread stack và native allocation.
5. Đọc allocation rate, live set, GC pause và promotion.
6. Dùng GC unified logging, Java Flight Recorder và profiler để tìm nguyên nhân.
7. Điều chỉnh concurrency, batch, queue và executor theo capacity thật.
8. Thiết kế benchmark và load test để chứng minh cải thiện.

## 2. Phân biệt CPU time và wall-clock time

Hai phép đo thường bị nhầm:

- **CPU time:** thời gian CPU thực sự chạy code của thread hoặc process.
- **Wall-clock time:** thời gian trôi qua từ lúc bắt đầu tới khi kết thúc một operation.

Ví dụ một thao tác HTTP mất 200 ms:
- CPU xử lý request và parse response: 4 ms.
- Chờ network và remote server: 190 ms.
- Queue, scheduling và phần còn lại: 6 ms.

Wall-clock latency là 200 ms, nhưng CPU time chỉ khoảng 4 ms. Tăng số CPU worker không nhất thiết làm HTTP nhanh hơn; cần xem network, remote service và connection pool.

Ngược lại, một phép transform mất 40 ms CPU và gần 40 ms wall time thường là compute-bound nếu không có nhiều thời gian chờ.

### 2.1. Các khoảng thời gian nên tách riêng

Một operation có thể được phân rã gần đúng:

\[
T_{end-to-end} =
T_{queue} + T_{compute} + T_{I/O} + T_{lock} + T_{other}
\]

Đây là mô hình phân tích, không phải phép cộng chính xác trong mọi hệ thống vì một số hoạt động có thể overlap. Với pipeline bất đồng bộ, cần đo cả stage latency và end-to-end latency để thấy thời gian chờ bị chuyển sang đâu.

## 3. Xác định CPU-bound hay I/O-bound

| Dấu hiệu | CPU-bound | I/O-bound |
| --- | --- | --- |
| CPU utilization | Cao và ổn định | Có thể thấp hoặc dao động |
| Thread state | RUNNABLE thường xuyên | WAITING, TIMED_WAITING hoặc socket read/write |
| CPU time / wall time | Tỷ lệ cao | Tỷ lệ thấp |
| Tăng worker | Có thể không tăng throughput sau điểm bão hòa | Có thể tăng throughput tới giới hạn connection/downstream |
| Bottleneck thường gặp | Thuật toán, serialization, compression, lock | Network, database, API, disk, connection pool |
| Chỉ số cần xem | CPU per event, profile hot method | I/O latency, queue wait, pool wait, timeout |

Một pipeline có thể chứa cả hai loại stage. Ví dụ parse và aggregate tiêu thụ CPU, còn enrichment gọi database là I/O-bound. Tách stage và executor giúp giới hạn ảnh hưởng giữa chúng.

### 3.1. CPU thấp chưa chắc là khỏe

CPU thấp cùng throughput thấp có thể do:
- Source không cung cấp đủ dữ liệu.
- Worker chờ connection hoặc rate limit.
- Queue bị chặn bởi backpressure.
- Một lock serialize các task.
- Thread pool không có worker khả dụng.
- Sink ghi chậm.
- Event time hoặc watermark bị giữ bởi input khác.

Hãy ghép CPU với queue depth, thread state, I/O latency và input rate.

## 4. Các chỉ số CPU cần theo dõi

Ở cấp process hoặc worker:
- CPU utilization theo core và toàn process.
- Process CPU time.
- Số thread RUNNABLE và thread bị park.
- Context switch nếu hệ điều hành cung cấp.
- CPU throttling trong container/cgroup.
- CPU time theo stage hoặc operation.
- Throughput trên mỗi core.

Ở cấp ứng dụng:
- CPU milliseconds trên mỗi event.
- CPU time của transform nóng.
- Serialization/compression time.
- Lock contention và monitor blocked time.
- GC CPU time.
- Retry và reprocessing CPU.

### 4.1. CPU quota và container throttling

Trong container, CPU quota có thể thấp hơn số core mà host sở hữu. Một JVM có thể thấy nhiều processor nhưng container chỉ được cấp một phần CPU time. Khi bị throttling:
- CPU utilization trong container có thể chạm quota.
- Runnable thread và queue tăng.
- Wall-clock latency tăng dù code không đổi.
- Tăng số worker có thể làm contention nặng hơn.

Đọc CPU quota/throttling từ container runtime hoặc hệ thống giám sát. Dùng Runtime.availableProcessors() như một tín hiệu về processor JVM nhìn thấy, nhưng xác minh với giới hạn thực tế của deployment và JDK.

## 5. Đo thời gian xử lý theo stage

Nên đo duration bằng System.nanoTime(), vì nó phù hợp đo khoảng thời gian và không phụ thuộc chỉnh đồng hồ hệ thống.

~~~java
long started = System.nanoTime();

Result result = transform(input);

long elapsedNanos = System.nanoTime() - started;
long elapsedMillis =
    TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

PROCESS_TIME_MS.update(elapsedMillis);
output.output(result);
~~~

Trong Beam DoFn, có thể dùng Metrics counter và distribution để ghi số lượng và phân phối thời gian xử lý. Đặt tên metric theo stage cố định; không tạo metric riêng cho từng record hoặc key.

Ví dụ:
- Counter: processed, failed, retried.
- Distribution: process_time_ms, payload_bytes.
- Gauge hoặc snapshot metric: in-flight, queue depth nếu integration hỗ trợ đúng semantics.

Không đo từng operation cực nhỏ nếu chi phí instrumentation lớn hơn lợi ích. Hãy bắt đầu ở boundary có ý nghĩa: batch read, transform, external call, aggregate và sink write.

### 5.1. Đo queue wait riêng với service time

Nếu chỉ đo thời gian trong hàm transform, bạn không thấy thời gian item nằm chờ trước khi được xử lý.

Ghi nhận:
- Thời điểm enqueue.
- Thời điểm dequeue/start.
- Thời điểm completion.

Khi đó:
- Queue wait = start - enqueue.
- Service time = completion - start.
- End-to-end = completion - arrival.

Queue wait tăng trong khi service time ổn định thường báo hiệu thiếu capacity hoặc upstream gửi quá nhanh.

## 6. Throughput, latency và Little's Law

Throughput là số item hoàn tất trong một đơn vị thời gian. Latency là thời gian một item đi qua hệ thống. Hai chỉ số cần xem cùng nhau.

Little's Law:

\[
L = \lambda \times W
\]

Trong đó:
- L là số item trung bình đang ở trong hệ thống.
- lambda là throughput trung bình.
- W là thời gian trung bình trong hệ thống.

Ví dụ throughput 2.000 event/s và thời gian end-to-end trung bình 0,25 s thì số event trung bình đang in-flight gần 500.

Công thức áp dụng cho hệ thống ổn định trong khoảng đo phù hợp. Nếu backlog đang tăng liên tục, giả định steady-state không còn đúng; khi đó cần đo arrival rate, completion rate và tốc độ backlog thay đổi.

### 6.1. Backlog là tín hiệu sớm

Nếu arrival rate lớn hơn completion rate trong thời gian dài:
- Queue tăng.
- Event age tăng.
- Memory giữ nhiều payload hơn.
- Timeout và retry có thể tăng.
- Cuối cùng hệ thống có thể reject hoặc hết tài nguyên.

Không dùng queue vô hạn để che chênh lệch throughput. Dùng queue hữu hạn, admission control và backpressure.

## 7. I/O: phân biệt thời gian network, pool wait và remote service

Một thao tác database hoặc HTTP có thể chậm vì nhiều nguyên nhân:
1. Chờ lấy connection.
2. DNS/TLS hoặc thiết lập connection.
3. Network round trip.
4. Remote service xử lý.
5. Truyền response.
6. Deserialize/parse.
7. Retry hoặc backoff.

Nếu chỉ ghi tổng request duration, không biết phần nào chiếm thời gian.

Nên đo:
- Connection pool acquire latency.
- Connection pool active/idle/pending.
- DNS/TLS/connect latency nếu có.
- Request duration và response size.
- Timeout, retry và status code.
- Network bytes và error.
- Remote service quota/rate limit.
- Queue wait trước I/O stage.

### 7.1. Connection pool là một giới hạn capacity

Nếu có 500 virtual thread nhưng pool database chỉ có 30 connection, phần lớn task có thể chờ connection. Tăng số thread không tăng số query đồng thời tới database.

Cần đặt concurrency theo capacity downstream và đo pool wait. Nếu tăng pool size, xác minh database có thể chịu thêm connection mà không làm latency và lock contention tăng.

## 8. Đo I/O và kiểm tra blocking

Với Java, có thể dùng:
- JFR socket read/write events.
- Thread dump để tìm thread đang chờ.
- Metric của HTTP/database client.
- OS network/disk metric.
- Connection pool metric.
- Trace span cho external dependency.

Không suy luận I/O wait chỉ từ CPU thấp. Thread có thể đang chờ lock, semaphore, queue hoặc scheduler.

### 8.1. Blocking trong dataflow

Một stage xử lý bất đồng bộ nhưng gọi blocking API có thể chiếm worker lâu hơn dự kiến. Hệ quả:
- Executor worker bị giữ.
- Queue chờ tăng.
- Backpressure truyền ngược.
- Tail latency tăng.
- Cancellation khó phản hồi nếu client không hỗ trợ.

Tách blocking I/O khỏi CPU executor khi cần. Nếu dùng virtual thread cho blocking I/O, vẫn phải giới hạn số thao tác tới database/API và đo downstream capacity.

## 9. Bộ nhớ JVM gồm nhiều vùng

Heap chỉ là một phần memory của process.

| Vùng | Chứa gì | Dấu hiệu cần xem |
| --- | --- | --- |
| Heap | Object Java | Used/committed, live set, allocation |
| Metaspace | Class metadata | Used/committed, class loading |
| Thread stack | Stack của từng thread | Thread count và native memory |
| Direct buffer | Buffer ngoài heap | Direct memory usage |
| Code cache | JIT compiled code | Code cache usage |
| Native/JNI | Thư viện native, allocator | RSS và native memory tracking |
| Runtime/GC structures | JVM internal structures | Native memory và GC metric |

Process RSS hoặc container memory có thể cao dù heap used thấp. Khi đó cần xem direct buffer, thread stack, metaspace, native allocation, memory-mapped file và giới hạn container.

### 9.1. Heap used, committed và max

- **Used:** dung lượng heap đang chứa object.
- **Committed:** dung lượng JVM đã xin từ hệ điều hành để có thể dùng.
- **Max:** giới hạn heap tối đa được cấu hình hoặc JVM xác định.

Used giảm sau GC không có nghĩa RSS sẽ giảm tương ứng; JVM có thể giữ committed memory để tái sử dụng.

Không đặt Xmx bằng toàn bộ memory limit container. Cần chừa chỗ cho metaspace, stack, direct buffer, native library, code cache và OS overhead.

## 10. Các nguồn gây tăng memory trong dataflow

Các nguyên nhân phổ biến:
- Queue lớn hoặc không giới hạn.
- Nhiều task in-flight cùng giữ payload.
- Batch quá lớn.
- Fan-out tạo nhiều bản sao hoặc reference.
- GroupByKey/aggregation giữ nhiều value.
- Window và allowed lateness giữ state lâu.
- Cache không có TTL hoặc giới hạn.
- Retry giữ request/response cũ.
- Trace/log buffer tích lũy.
- Direct buffer và serialization buffer.
- Thread quá nhiều, mỗi thread có stack.

### 10.1. Ước lượng memory của queue

Ước lượng đơn giản:

\[
QueueMemory \approx QueueCapacity \times AverageRetainedBytesPerItem
\]

Nếu queue có 20.000 item và mỗi item giữ trung bình 8 KB object graph, memory retained gần 160 MB, chưa tính overhead của queue, wrapper, reference và object được chia sẻ.

Dùng retained size và heap dump để đo thực tế. Shallow size của một object riêng lẻ có thể đánh giá thấp toàn bộ object graph mà queue đang giữ.

### 10.2. In-flight work cũng giữ memory

Nếu 5.000 task đang chờ I/O, mỗi task giữ request, context, future và response buffer, tổng memory có thể lớn dù không có queue lớn nhìn thấy được.

Giới hạn in-flight trước khi submit task; semaphore chỉ giới hạn resource bên trong task không nhất thiết giới hạn số task đã được tạo.

## 11. Allocation rate và live set

Hai chỉ số quan trọng:
- **Allocation rate:** lượng object được tạo mỗi giây.
- **Live set:** lượng object còn được tham chiếu sau GC và cần tiếp tục tồn tại.

Allocation rate cao không tự động là leak. Ứng dụng có thể tạo nhiều object tạm rồi thu gom nhanh. Nhưng allocation cao thường làm GC chạy thường xuyên hơn và tăng CPU.

Live set tăng theo thời gian với workload tương đương có thể báo hiệu:
- Cache không giới hạn.
- Queue/backlog tăng.
- State không cleanup.
- Listener/subscriber bị giữ tham chiếu.
- ThreadLocal giữ object.
- Collection tích lũy.
- Retry hoặc future giữ closure và payload.

### 11.1. Phân biệt allocation churn và memory leak

| Dấu hiệu | Allocation churn | Retained memory/leak |
| --- | --- | --- |
| Allocation rate | Cao | Có thể cao hoặc bình thường |
| Heap sau full/major GC | Có thể ổn định | Có xu hướng tăng |
| Live set | Ổn định | Tăng theo thời gian |
| GC frequency | Có thể cao | Có thể tăng khi heap gần đầy |
| Nguyên nhân | Tạo object tạm quá nhiều | Object còn reachable ngoài ý muốn |

Theo dõi heap sau các chu kỳ GC tương đương, không kết luận leak chỉ từ heap used trước GC.

## 12. Garbage collection làm gì?

GC thu hồi object không còn reachable. Nó tiêu thụ CPU và có thể tạo pause tùy collector, heap và workload.

Một số khái niệm:
- Allocation: tạo object.
- Young generation: vùng thường chứa object mới trong collector phân thế hệ.
- Promotion: object sống lâu được chuyển sang vùng/space quản lý lâu hơn.
- Old generation: vùng giữ object tồn tại lâu.
- Pause: khoảng thời gian ứng dụng bị dừng hoặc bị hạn chế trong một số pha GC.
- Concurrent phase: collector làm việc song song với ứng dụng, vẫn tiêu thụ CPU.

Không phải mọi collector có cùng cấu trúc generation hoặc cùng pause behavior. Hãy hiểu collector thực tế đang dùng trước khi diễn giải metric.

### 12.1. GC pause và tail latency

Một pause ngắn nhưng xảy ra đúng lúc tải cao có thể làm p99 latency tăng. Concurrent GC giảm một số pause nhưng tiêu thụ CPU và memory bandwidth trong lúc ứng dụng chạy.

Theo dõi:
- Pause duration p50/p95/p99/max.
- GC count và time.
- Allocation rate.
- Promotion rate.
- Heap occupancy trước/sau GC.
- Concurrent cycle duration.
- Humongous allocation nếu dùng G1.
- Safepoint duration.
- Application throughput trong lúc GC.

## 13. Đọc GC unified logging

Trên các JDK hiện đại, có thể bật unified logging:

~~~text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Log giúp xem:
- Khi nào GC xảy ra.
- Collector thực hiện pha nào.
- Pause kéo dài bao lâu.
- Heap trước/sau collection.
- Allocation pressure và promotion.
- Safepoint ngoài GC.

Không chỉ nhìn tổng số lần GC. Một hệ thống có nhiều young GC ngắn có thể hoạt động bình thường; một major/full GC kéo dài kèm live set cao cần điều tra sâu hơn.

### 13.1. Không thay đổi collector trước khi hiểu log

Đổi collector hoặc tăng heap có thể che dấu hiệu trong ngắn hạn nhưng không xử lý nguyên nhân như queue tăng, allocation churn hoặc cache leak.

Trước khi đổi:
1. Lưu baseline.
2. Xác định collector/JDK version.
3. Đọc pause và allocation pattern.
4. Kiểm tra live set.
5. Benchmark với cùng workload.
6. So sánh throughput, p99, CPU và memory.

## 14. Java Flight Recorder để tìm nguyên nhân

Java Flight Recorder (JFR) thu thập sự kiện runtime như CPU sampling, allocation, lock, thread park, socket I/O và GC. Nó hữu ích để xác định code path tiêu thụ tài nguyên.

Có thể bắt đầu recording bằng jcmd:

~~~text
jcmd <pid> JFR.start name=DataflowProfile settings=profile duration=5m filename=dataflow-profile.jfr
~~~

Sau khi recording hoàn tất, mở file bằng Java Mission Control hoặc công cụ phân tích JFR tương thích.

Các nhóm event nên xem:
- Execution samples/hot methods.
- Object allocation và allocation stack trace.
- Garbage collection và heap summary.
- Java monitor blocked.
- Thread park/sleep.
- Socket read/write.
- File read/write.
- Exception và error event.
- Thread count và CPU load.

JFR profile settings là điểm bắt đầu, không phải bảo đảm ghi mọi event. Chọn event và thời lượng phù hợp để không tạo overhead hoặc file quá lớn.

### 14.1. JFR và async profiler

JFR tích hợp với JVM và cung cấp góc nhìn rộng về runtime. Async profiler có thể bổ sung flame graph cho CPU, allocation, lock hoặc native code tùy cấu hình.

Dùng profiler để trả lời câu hỏi cụ thể:
- Method nào chiếm CPU?
- Code path nào tạo nhiều object?
- Thread bị block ở đâu?
- Lock nào gây contention?
- Thời gian đang ở trong thư viện native hay Java?

Không profile mọi event trong thời gian dài khi chưa có budget.

## 15. Heap dump và native memory

Khi live set tăng, heap dump có thể giúp tìm object giữ tham chiếu. Ví dụ command:

~~~text
jcmd <pid> GC.heap_dump heap.hprof
~~~

Heap dump có thể chứa payload, token, dữ liệu cá nhân và nội dung nghiệp vụ. Lưu ở nơi hạn chế quyền, mã hóa, không gửi vào ticket/log công khai và xóa theo retention policy.

Nếu heap nhỏ nhưng process RSS lớn, xem Native Memory Tracking nếu JVM đã bật, direct buffer, thread stack, JNI và memory-mapped region.

Có thể dùng:
~~~text
jcmd <pid> VM.native_memory summary
~~~

Native Memory Tracking phải được bật từ lúc JVM khởi động với cấu hình phù hợp; không phải mọi native allocation đều được theo dõi đầy đủ.

## 16. Tuning concurrency và worker count

Tăng worker có thể tăng throughput tới một điểm. Sau đó có thể:
- Tăng context switching.
- Tăng lock contention.
- Tăng memory cho task và queue.
- Tăng số connection tới downstream.
- Làm GC thường xuyên hơn.
- Tăng CPU throttling.

Với CPU-bound stage, bắt đầu gần số CPU core hiệu dụng rồi benchmark. Với I/O-bound stage, concurrency có thể cao hơn nhưng phải giới hạn theo connection pool, API quota, memory và latency.

### 16.1. Ước lượng capacity CPU

Một cận trên đơn giản:

\[
Throughput_{CPU} \leq \frac{N_{effectiveCPU}}{CPUSecondsPerEvent}
\]

Nếu có 8 CPU core hiệu dụng và mỗi event tiêu thụ 0,004 CPU-second, cận lý thuyết gần 2.000 event/s trước khi tính overhead, contention, GC và phần CPU cho hệ thống.

Công thức giúp ước lượng, không thay thế benchmark. Nếu throughput thực tế thấp xa cận, hãy profile hot path và xem queue/IO/lock.

### 16.2. Đặt concurrency theo downstream

Concurrency cho một stage I/O cần cân nhắc:
- Số connection tối đa.
- Rate limit của API.
- Remote service capacity.
- Request timeout và retry.
- Payload memory.
- In-flight task budget.

Không tăng concurrency để che service time cao nếu remote system đã bão hòa.

## 17. Batch size và serialization

Batch lớn có thể:
- Giảm overhead per-item.
- Tăng hiệu quả network và storage.
- Tăng memory peak.
- Tăng latency chờ đủ batch.
- Làm retry tốn kém hơn.
- Tạo GC pressure do buffer lớn.

Batch nhỏ có thể giảm latency và memory nhưng tăng syscall, network request và scheduling overhead.

Đo:
- Batch size distribution.
- Bytes per batch.
- Serialization/deserialization time.
- Compression CPU.
- Request count.
- Retry cost.
- End-to-end latency.

Chọn batch theo cả throughput và latency SLO. Không tối ưu throughput tối đa nếu yêu cầu freshness quan trọng hơn.

## 18. Queue, backpressure và memory safety

Queue là vùng giữ công việc chưa xử lý. Queue vô hạn có thể làm memory tăng khi producer nhanh hơn consumer.

Một thiết kế an toàn cần:
- Capacity hữu hạn.
- Admission control trước khi tạo quá nhiều task.
- Backpressure hoặc reject policy.
- Timeout/deadline.
- Drop policy chỉ khi semantics cho phép.
- Metric queue depth và oldest item age.
- Cleanup khi cancellation/shutdown.

~~~mermaid
flowchart TD
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> D["Downstream"]
    Q -. "Full" .-> R["Wait / reject / persist"]
    W -. "Slow" .-> A
~~~

Không chuyển backlog từ queue này sang queue khác mà không giới hạn. Ví dụ bounded queue trước executor nhưng submit tiếp vào virtual thread không giới hạn vẫn có thể tạo lượng task chờ lớn.

## 19. Direct memory, buffer và native allocation

Network library, NIO và serialization framework có thể dùng direct ByteBuffer ngoài heap. Vì vậy heap graph có thể ổn định trong khi RSS tăng.

Theo dõi:
- Direct buffer count và capacity.
- Native memory summary.
- Thread count và stack.
- Metaspace và class loading.
- Memory-mapped files.
- Container RSS và memory limit.
- Native library allocation.

Nếu dùng pool direct buffer, xác minh lifecycle và release. Không giữ ByteBuffer hoặc native resource lâu hơn cần thiết. Với JNI, cần quản lý ownership/free rõ ràng.

## 20. Garbage collection tuning theo dấu hiệu

Một số hướng điều tra:
- Allocation rate cao: giảm object tạm, boxing, copy và buffer trung gian.
- Live set cao: tìm object giữ tham chiếu, queue, cache và state.
- Pause dài: xem heap occupancy, allocation burst, collector và object graph.
- Promotion cao: xem object sống lâu do queue/cache hoặc batch.
- Humongous allocation với G1: xem object/array lớn và kích thước buffer.
- GC CPU cao nhưng pause thấp: concurrent collector có thể đang dùng nhiều CPU.
- Full GC lặp lại: kiểm tra heap pressure, fragmentation hoặc allocation pattern theo collector.

Không áp dụng cùng một flag GC cho mọi ứng dụng. Thay đổi một tham số mỗi lần và so sánh bằng benchmark lặp lại.

## 21. Một quy trình profiling có thể lặp lại

1. Ghi lại JDK, runner, collector, heap limit và container quota.
2. Chọn workload đại diện, dữ liệu và concurrency cố định.
3. Đo baseline không thay đổi cấu hình.
4. Thu metrics theo stage và end-to-end.
5. Bật GC log trong cùng khoảng đo.
6. Thu JFR recording khi symptom xuất hiện.
7. Xác định hot method, wait point, allocation source hoặc queue.
8. Đưa ra một giả thuyết có thể kiểm chứng.
9. Thay đổi một yếu tố.
10. Chạy lại cùng workload và warm-up.
11. So sánh throughput, p95/p99, CPU, memory, GC và backlog.
12. Giữ thay đổi chỉ khi kết quả lặp lại và không vi phạm semantics.

Nếu thay đổi đồng thời heap, worker count, batch size và collector, sẽ khó biết yếu tố nào tạo ra kết quả.

## 22. Benchmark và load test

### 22.1. Microbenchmark với JMH

JMH phù hợp đo một đoạn code nhỏ như parser, serializer hoặc thuật toán transform. Nó giúp kiểm soát warm-up, fork và measurement iteration.

Không dùng microbenchmark để kết luận throughput end-to-end của pipeline phân tán. Network, queue, runner, sink và checkpoint không được mô phỏng đầy đủ.

### 22.2. Load test toàn graph

Load test nên có:
- Input rate và burst rõ ràng.
- Dataset và phân phối key đại diện.
- Payload size tương đương production.
- Source và sink có capacity thực tế.
- Warm-up và thời gian steady-state.
- Failure/retry và downstream slowdown.
- Theo dõi queue, backlog, event age và resource.
- Kiểm tra recovery sau khi giảm tải.

Đo cả throughput đạt được lẫn độ trễ p50/p95/p99. Một hệ thống tăng throughput nhưng p99 tăng vượt SLO không nhất thiết là cải thiện.

## 23. Ví dụ: đọc CPU và memory theo stage

Ví dụ DoFn minh họa đo processing duration và số byte input ước lượng:

~~~java
public class MeasureStageFn extends DoFn<OrderEvent, OrderEvent> {
    private static final Counter PROCESSED =
        Metrics.counter("orders", "processed");

    private static final Distribution PROCESS_TIME_MS =
        Metrics.distribution("orders", "stage_process_time_ms");

    private static final Distribution INPUT_BYTES =
        Metrics.distribution("orders", "estimated_input_bytes");

    @ProcessElement
    public void process(
        @Element OrderEvent event,
        OutputReceiver<OrderEvent> output
    ) {
        long started = System.nanoTime();

        OrderEvent normalized = normalize(event);

        long elapsedNanos = System.nanoTime() - started;
        PROCESS_TIME_MS.update(
            TimeUnit.NANOSECONDS.toMillis(elapsedNanos)
        );

        INPUT_BYTES.update(estimateEncodedSize(event));
        PROCESSED.inc();

        output.output(normalized);
    }
}
~~~

Đây là instrumentation minh họa:
- process time không bao gồm queue wait trước khi DoFn chạy.
- estimated input bytes phải được định nghĩa nhất quán; không serialize toàn object chỉ để đo size trên mỗi event.
- metric dimensions nên có cardinality thấp.
- runner có thể export metric theo cách khác nhau.

Muốn đo allocation rate hoặc GC pause, dùng JVM/runtime metric và JFR thay vì cố ước lượng bằng một counter trong DoFn.

## 24. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý có thể thử |
| --- | --- | --- |
| CPU cao, throughput thấp | JFR hot methods, CPU throttling, lock | Tối ưu hot path, giảm contention |
| CPU thấp, latency cao | I/O, pool wait, queue wait, thread state | Tăng capacity đúng boundary hoặc sửa dependency |
| Heap sau GC tăng | Heap dump, retained object, queue/cache/state | Giới hạn retention và sửa reference leak |
| RSS cao, heap thấp | Direct memory, stack, metaspace, native | Kiểm tra native allocation và buffer lifecycle |
| GC pause tăng | GC log, allocation burst, live set | Giảm allocation hoặc điều chỉnh heap/collector sau đo |
| Backlog tăng | Arrival vs completion rate, sink capacity | Backpressure, bounded queue, scale đúng stage |
| p99 tăng nhưng p50 ổn | Tail event, lock, retry, GC pause | JFR/trace theo mẫu, giảm tail bottleneck |
| Connection wait tăng | Pool pending/active, DB capacity | Điều chỉnh concurrency hoặc tối ưu query |
| CPU throttling tăng | Container quota và runnable threads | Điều chỉnh quota/worker concurrency |

Bảng này chỉ là điểm bắt đầu. Một triệu chứng có thể có nhiều nguyên nhân; hãy xác nhận bằng ít nhất hai tín hiệu độc lập trước khi thay đổi lớn.

## 25. Những sai lầm thường gặp

### 25.1. Chỉ nhìn CPU utilization

CPU thấp có thể do I/O wait, lock, queue hoặc source starvation. CPU cao có thể là GC hoặc serialization chứ không phải business computation.

### 25.2. Tăng worker khi sink đã bão hòa

Thêm worker làm tăng lượng request chờ và áp lực lên downstream. Đo connection pool và sink latency trước.

### 25.3. Tăng heap để chữa queue vô hạn

Heap lớn chỉ trì hoãn hết bộ nhớ nếu arrival rate vẫn lớn hơn completion rate. Giới hạn queue và in-flight work.

### 25.4. Đổi GC collector theo lời khuyên chung

Collector phù hợp phụ thuộc heap, latency SLO, CPU quota, allocation và JDK. Đo trước khi đổi.

### 25.5. Đo duration nhưng bỏ qua queue wait

Stage service time có thể tốt trong khi item chờ rất lâu trước khi chạy. Đo cả queue wait và end-to-end latency.

### 25.6. Dùng heap used để kết luận process memory

Direct buffer, thread stack và native allocation nằm ngoài heap. Theo dõi RSS và native memory.

### 25.7. Benchmark với workload không đại diện

Payload nhỏ, ít key hoặc sink giả có thể che bottleneck production. Dùng dữ liệu và phân phối tải thực tế.

## 26. Quy trình tối ưu hiệu năng dataflow

1. **Định nghĩa SLO:** throughput, p95/p99, freshness và memory limit.
2. **Vẽ graph:** source, transform, queue, external call và sink.
3. **Đặt metric theo stage:** rate, queue wait, service time và error.
4. **Phân loại bottleneck:** CPU, I/O, lock, memory, GC hay downstream.
5. **Đo baseline:** workload, runner, JDK và resource cố định.
6. **Profile:** JFR, GC log, thread dump hoặc heap dump khi phù hợp.
7. **Ước lượng capacity:** CPU/event, connection, queue và retained bytes.
8. **Đặt giới hạn:** in-flight, queue, batch, pool và rate limit.
9. **Thay đổi một yếu tố:** thuật toán, executor, batch hoặc GC config.
10. **Load test lại:** steady-state, burst, failure và recovery.
11. **Kiểm tra semantics:** ordering, duplicate, timeout, backpressure và late data.
12. **Ghi lại kết quả:** metric trước/sau, cấu hình và giới hạn mới.

## 27. Bài thực hành: điều tra pipeline chậm và GC tăng

Một pipeline xử lý 12.000 event/s:
- CPU worker utilization khoảng 85%.
- p99 latency tăng từ 120 ms lên 900 ms.
- Heap sau GC tăng dần qua mỗi chu kỳ.
- Young GC xảy ra thường xuyên hơn.
- Database pool có 40 connection, 35 connection đang active.
- Queue trước sink tăng.
- Input rate vẫn ổn định.

Hãy trả lời:

1. CPU 85% có chứng minh CPU transform là bottleneck không?
2. Database pool đang gần capacity có thể ảnh hưởng queue thế nào?
3. Vì sao heap sau GC tăng cần được điều tra?
4. Cần phân biệt allocation churn và retained memory bằng cách nào?
5. JFR event nào giúp tìm hot method, allocation và thread wait?
6. GC log cần được đọc theo những trường nào?
7. Tăng worker có thể làm tình hình tệ hơn ra sao?
8. Nên đo queue wait và sink service time như thế nào?
9. Khi nào cần heap dump hoặc native memory summary?
10. Thay đổi nào nên thử đầu tiên và metric nào chứng minh hiệu quả?

<details>
<summary>Gợi ý lời giải</summary>

CPU 85% cho thấy worker đang bận nhưng chưa chứng minh CPU transform là nguyên nhân chính; cần xem CPU profile và GC CPU. Database pool có 35/40 connection active, sink queue tăng và input ổn định gợi ý downstream gần saturation. Worker tiếp tục xử lý sẽ tạo thêm output chờ, giữ payload và làm heap tăng.

So sánh allocation rate với live set sau GC. Nếu allocation cao nhưng live set ổn định, đó có thể là churn. Nếu live set tăng theo thời gian, dùng heap dump để tìm retained object, queue, cache hoặc state. JFR giúp xem execution samples, allocation stack, socket I/O, thread park và lock. GC log cho pause, heap before/after, promotion và collector phase.

Tăng worker có thể làm database nhận nhiều request hơn, tăng connection wait, retry và queue. Trước tiên đo queue wait, sink write latency, pool pending và retry; sau đó kiểm tra query/transaction, giới hạn in-flight và backpressure. Thử một thay đổi có thể rollback, chẳng hạn giới hạn concurrency tới DB hoặc tối ưu query. Chấp nhận khi queue giảm, p99 phục hồi, throughput đạt SLO và heap sau GC ổn định qua nhiều chu kỳ.

</details>

### Câu hỏi tự kiểm tra

1. **CPU time khác wall time thế nào?** CPU time đo thời gian thread dùng CPU; wall time bao gồm cả thời gian chờ.
2. **CPU thấp nhưng latency cao gợi ý điều gì?** I/O, queue, lock, pool wait hoặc source starvation.
3. **Vì sao cần đo queue wait?** Để biết thời gian item chờ trước khi stage bắt đầu xử lý.
4. **Little's Law mô tả gì?** Số item trung bình bằng throughput nhân thời gian trung bình trong hệ thống.
5. **Heap used có bằng process RSS không?** Không; native memory, stack và direct buffer nằm ngoài heap.
6. **Allocation rate cao có luôn là leak không?** Không; cần xem live set sau GC.
7. **GC pause dài ảnh hưởng gì?** Có thể làm tail latency tăng và giảm thời gian xử lý hữu ích.
8. **JFR giúp điều tra gì?** CPU, allocation, lock, thread wait, I/O và GC.
9. **Queue vô hạn nguy hiểm thế nào?** Backlog tăng có thể giữ object và làm cạn memory.
10. **Vì sao không tăng worker ngay?** Downstream có thể đã bão hòa và concurrency thêm sẽ tăng queue.
11. **Khi nào cần heap dump?** Khi cần tìm retained object và reference path gây memory growth.
12. **Benchmark tốt cần gì?** Workload đại diện, baseline lặp lại và đo cả throughput, latency lẫn resource.

## 28. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **CPU time** | Thời gian thread/process thực sự chạy trên CPU |
| **Wall-clock time** | Thời gian trôi qua từ bắt đầu đến kết thúc |
| **Queue wait** | Thời gian item nằm chờ trước khi được xử lý |
| **Throughput** | Số item hoàn tất trên một đơn vị thời gian |
| **Latency** | Thời gian xử lý end-to-end hoặc theo stage |
| **I/O-bound** | Workload chủ yếu chờ network, disk hoặc dependency |
| **CPU-bound** | Workload chủ yếu tiêu thụ CPU |
| **Heap** | Vùng memory chứa object Java |
| **RSS** | Bộ nhớ resident của process trong RAM |
| **Direct buffer** | Buffer ngoài heap, thường dùng cho I/O |
| **Allocation rate** | Lượng object/memory được cấp phát mỗi giây |
| **Live set** | Object còn reachable sau GC |
| **GC pause** | Khoảng thời gian ứng dụng bị dừng hoặc hạn chế trong pha GC |
| **Promotion** | Object sống lâu được chuyển sang vùng quản lý lâu hơn |
| **JFR** | Java Flight Recorder, công cụ ghi sự kiện runtime |
| **Backpressure** | Điều tiết upstream theo khả năng downstream |
| **Little's Law** | Quan hệ giữa số item, throughput và thời gian trong hệ thống |
| **CPU throttling** | Container bị giới hạn thời gian CPU theo quota |

## 29. Kết luận

Đo hiệu năng dataflow cần nhìn toàn graph và phân biệt CPU time, wall-clock latency, queue wait, I/O service time và downstream capacity. CPU utilization cao chưa chắc là business computation; heap ổn định chưa chắc process memory an toàn; GC nhiều chưa chắc là leak. Cần ghép metric theo stage với queue, source/sink, thread state, allocation, live set và GC pause.

Dùng GC unified logging và JFR để tìm bằng chứng, heap dump hoặc native memory tools khi cần, rồi thay đổi từng yếu tố trong một benchmark có thể lặp lại. Giới hạn queue, in-flight work, batch và connection theo capacity thật. Chỉ giữ tối ưu khi throughput, p95/p99, freshness, memory và semantics đều đạt yêu cầu.
