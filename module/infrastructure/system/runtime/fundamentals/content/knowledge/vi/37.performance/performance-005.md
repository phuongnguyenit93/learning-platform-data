# Xác định nút thắt ở CPU, bộ nhớ, I/O, khóa hoặc hàng đợi

Khi một chương trình chậm, việc đầu tiên thường là nhìn CPU hoặc RAM. Nhưng mức sử dụng của một tài nguyên riêng lẻ không đủ để xác định nguyên nhân. CPU cao có thể là tải tính toán hợp lệ; CPU thấp vẫn có thể đi cùng latency cao nếu các thread đang chờ I/O, lock hoặc worker slot. Bộ nhớ còn nhiều nhưng allocation vẫn có thể chậm vì GC, paging hoặc allocator contention. Disk có throughput thấp nhưng queue wait cao; hàng đợi có thể tăng dù từng operation riêng lẻ không có vẻ bất thường.

**Bottleneck (nút thắt hiệu năng)** là thành phần hoặc giới hạn đang chi phối khả năng xử lý của hệ thống trong workload và thời điểm đang xét. Nó có thể nằm ở CPU, bộ nhớ, I/O, lock, hàng đợi, connection pool, dependency bên ngoài hoặc chính sách tài nguyên. Muốn tìm đúng nút thắt, cần đo thời gian hoàn tất, throughput, mức sử dụng, độ bão hòa và thời gian chờ; sau đó kiểm tra giả thuyết bằng một thay đổi có kiểm soát.

Bài học thuộc chương **Hiệu năng** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho process, service, worker, job nền, ứng dụng native, runtime được quản lý, container và VM; tên công cụ cụ thể phụ thuộc hệ điều hành và nền tảng.

## 1. Bottleneck là gì?

Một hệ thống có nhiều thành phần xử lý nối tiếp hoặc song song. Tốc độ toàn hệ thống bị giới hạn bởi thành phần không thể đáp ứng tốc độ mà phần còn lại yêu cầu.

Ví dụ một request đi qua:

1. Nhận dữ liệu từ network.
2. Đưa request vào queue.
3. Chờ worker.
4. Parse và xử lý CPU.
5. Đọc/ghi dữ liệu.
6. Chờ database.
7. Serialize response và gửi về client.

Request chậm có thể do bất kỳ bước nào, hoặc do tương tác giữa nhiều bước. Tăng CPU capacity không giúp nếu request dành phần lớn thời gian chờ database; tăng worker không giúp nếu tất cả worker cùng chờ một lock.

### 1.1. Bottleneck phụ thuộc workload

Một service có thể bị giới hạn bởi CPU khi chạy báo cáo lớn, bởi database khi xử lý truy vấn, và bởi network khi truyền file. Nút thắt cũng thay đổi theo thời điểm: hệ thống có thể đủ capacity khi tải thấp nhưng bão hòa khi burst traffic tăng.

Vì vậy, không nên gắn nhãn một thành phần là bottleneck vĩnh viễn chỉ từ một lần đo.

### 1.2. Bottleneck và triệu chứng

| Triệu chứng | Nguyên nhân có thể |
| --- | --- |
| Latency tăng | CPU saturation, lock wait, I/O, queueing hoặc dependency chậm |
| Throughput không tăng dù thêm worker | Shared lock, downstream limit, CPU quota hoặc contention |
| CPU cao | Tính toán thật, busy loop, retry loop, GC hoặc spin lock |
| CPU thấp nhưng request chậm | I/O wait, lock wait, queue wait, throttling hoặc dependency |
| Memory tăng | Live data, cache, leak, queue, buffer hoặc native allocation |
| Disk throughput thấp nhưng latency cao | I/O queue, random access, throttling hoặc storage backend |
| Queue tăng liên tục | Arrival rate lớn hơn service rate hoặc worker bị block |

Triệu chứng tạo giả thuyết; phép đo và thử nghiệm mới giúp xác nhận.

## 2. Bốn tín hiệu cần xem cùng nhau

Một cách tiếp cận hữu ích là theo dõi bốn nhóm tín hiệu:

- **Latency:** một operation mất bao lâu, thường xem median và percentile cao như p95/p99.
- **Throughput:** số operation hoàn tất trong một đơn vị thời gian.
- **Utilization:** tài nguyên đang được sử dụng bao nhiêu.
- **Saturation:** có bao nhiêu công việc phải chờ vì tài nguyên không đáp ứng kịp.

Error rate cũng cần theo dõi vì khi hệ thống quá tải, request có thể timeout, bị reject hoặc thất bại trước khi latency được ghi nhận đầy đủ.

### 2.1. Utilization không phải saturation

CPU utilization 90% cho biết CPU đang bận phần lớn thời gian. Nó chưa cho biết workload có phải chờ lâu hay không. Nếu throughput vẫn đạt mục tiêu và queue không tăng, mức sử dụng cao có thể là hiệu quả.

Ngược lại, CPU utilization thấp không loại trừ saturation ở một tài nguyên khác như connection pool, disk queue, lock hoặc worker pool.

### 2.2. Percentile quan trọng hơn chỉ nhìn average

Average latency có thể che giấu một nhóm request rất chậm. Ví dụ phần lớn request hoàn tất nhanh nhưng một số request bị giữ lâu vì lock hoặc GC pause; p99 có thể tăng rõ trong khi average thay đổi ít.

Khi phân tích, nên xem:

- Median/p50 để hiểu request điển hình.
- p95 và p99 để thấy tail latency.
- Maximum cùng outlier để tìm sự cố hiếm.
- Phân phối theo route, tenant, payload size và loại operation.

Không nên so sánh percentile nếu cửa sổ đo, sampling hoặc population khác nhau mà không ghi rõ.

## 3. Quy trình tìm nút thắt

Một quy trình điều tra có thể dùng lặp lại:

1. Xác định triệu chứng và mục tiêu bị vi phạm: latency, throughput, error rate hoặc chi phí.
2. Chọn workload đại diện và cửa sổ thời gian.
3. Ghi baseline trước khi thay đổi.
4. Xác định đường đi của operation và các dependency.
5. Đo CPU, memory, I/O, lock và queue ở cùng khoảng thời gian.
6. Tìm nơi có thời gian chờ hoặc độ bão hòa tăng.
7. Đặt một giả thuyết có thể kiểm chứng.
8. Thay đổi một yếu tố trong môi trường kiểm soát.
9. So sánh kết quả với baseline.
10. Giữ thay đổi chỉ khi hiệu năng cải thiện mà correctness và độ ổn định vẫn được bảo toàn.

### 3.1. Đặt câu hỏi có thể kiểm chứng

Giả thuyết tốt mô tả một quan hệ cụ thể:

- “p99 tăng vì worker chờ Lock X” có thể kiểm tra bằng lock wait duration và owner stack.
- “Request chậm vì disk queue” có thể kiểm tra bằng I/O latency, queue depth và device utilization.
- “Throughput bị giới hạn bởi CPU quota” có thể kiểm tra bằng throttled time và runnable delay.
- “Queue tăng vì database pool hết slot” có thể kiểm tra bằng pool wait và connection utilization.

Giả thuyết “ứng dụng cần tối ưu hơn” quá rộng để dẫn tới phép đo hữu ích.

### 3.2. Đo trước khi tối ưu

Ghi lại cùng lúc:

- Phiên bản artifact, runtime và cấu hình.
- Số instance, worker và concurrency.
- Workload, input size và request mix.
- Latency distribution và throughput.
- Resource utilization và saturation.
- Error, retry, timeout và queue depth.

Nếu không giữ được điều kiện tương đương, khó biết thay đổi có thực sự tạo ra cải thiện hay không.

## 4. Tìm bottleneck ở CPU

CPU bottleneck xảy ra khi workload cần nhiều thời gian xử lý hơn năng lực CPU có thể cung cấp trong mục tiêu latency/throughput.

Dấu hiệu thường gặp:

- CPU utilization cao và kéo dài.
- Run queue hoặc runnable delay tăng.
- Throughput không tăng dù thêm request.
- Latency tăng theo tải.
- CPU quota throttling hoặc host CPU contention.
- Profile cho thấy một số call path chiếm phần lớn CPU time.

### 4.1. CPU utilization cần được đặt trong ngữ cảnh

CPU 100% trên một core có thể chỉ là một thread đơn luồng bão hòa trong khi máy còn nhiều core rảnh. Tổng CPU 40% trên host nhiều core vẫn có thể che giấu một core hoặc một worker nóng.

Nên xem theo:

- Process và thread.
- Core/CPU và NUMA node nếu liên quan.
- Container/VM quota.
- Host và workload khác.
- Khoảng thời gian và burst pattern.

### 4.2. Run queue và runnable delay

Run queue cho biết có bao nhiêu thread/process runnable đang chờ CPU. Runnable delay cao gợi ý CPU contention, quota hoặc scheduling policy.

Phân biệt:

- Thread runnable: có thể chạy nhưng đang chờ CPU.
- Thread blocked: đang chờ lock, I/O hoặc điều kiện khác.
- Thread running: đang được CPU thực thi.

Thêm worker khi CPU đã bão hòa có thể làm run queue và context switching tăng, khiến latency xấu hơn.

### 4.3. CPU throttling và quota

Container hoặc VM có thể bị giới hạn CPU time. Khi quota của chu kỳ đã dùng hết, workload bị throttling dù còn task runnable.

Các metric hữu ích:

- CPU usage.
- Throttled periods/time.
- CPU quota và weight.
- Run queue/runnable delay.
- Host CPU contention.

Nếu throttling cao, cần xem limit ở container và ancestor group trước khi kết luận ứng dụng cần tối ưu instruction.

### 4.4. Profiling CPU

CPU profiler hoặc sampling profiler giúp xác định call path tiêu tốn CPU:

- Hot function hoặc hot loop.
- Serialization/deserialization.
- Compression/cryptography.
- Parsing hoặc validation.
- Garbage collection.
- Retry hoặc polling loop.
- Context switching và scheduler overhead.

Sampling profile là ước lượng theo mẫu; nó hữu ích để tìm vùng nóng nhưng không nhất thiết đếm chính xác mọi lời gọi hoặc mọi instruction.

### 4.5. CPU cao không phải lúc nào cũng là vấn đề

CPU cao có thể là điều mong đợi nếu throughput đạt mục tiêu, tail latency ổn định và còn headroom phù hợp. Tối ưu chỉ để giảm CPU utilization có thể làm tăng memory, I/O hoặc độ phức tạp mà không cải thiện kết quả người dùng.

## 5. Tìm bottleneck ở bộ nhớ

Memory bottleneck có thể xuất hiện khi process cần cấp phát, truy cập hoặc giữ nhiều dữ liệu hơn khả năng đáp ứng của memory subsystem.

Các dạng thường gặp:

- Allocation rate cao.
- Live heap hoặc working set tăng liên tục.
- Garbage collection thường xuyên hoặc pause dài.
- Native memory tăng ngoài heap.
- Memory fragmentation.
- Paging/swap hoặc page fault tăng.
- Memory bandwidth hoặc NUMA locality hạn chế.
- Container memory pressure hoặc OOM.

### 5.1. Phân biệt các số đo memory

| Metric | Ý nghĩa khái quát |
| --- | --- |
| Virtual size | Không gian địa chỉ ảo mà process ánh xạ/reserve |
| RSS | Trang đang resident trong RAM theo accounting OS |
| Working set | Tập trang đang được sử dụng tích cực theo định nghĩa công cụ |
| Heap used | Phần heap đang được allocator/runtime xem là đã dùng |
| Heap committed | Vùng heap đã được commit/cấp cho runtime |
| Native memory | Bộ nhớ cấp phát ngoài managed heap |
| Container charge | Bộ nhớ được tính vào cgroup/container theo semantics nền tảng |
| Host available | Dung lượng còn khả dụng trên máy chủ |

Các metric có thể đếm trùng shared pages hoặc tính cache khác nhau. Không cộng chúng một cách máy móc.

### 5.2. Allocation rate và live set

Allocation rate cao có thể tạo áp lực lên allocator hoặc GC, nhưng không tự chứng minh memory leak. Một workload có thể tạo nhiều object tạm rồi thu gom nhanh.

Live set tăng theo thời gian có thể gợi ý object retention, cache không giới hạn hoặc backlog giữ dữ liệu. Cần xem snapshot theo thời gian, object ownership và workload.

### 5.3. GC pause và memory pressure

Nếu runtime có GC, hãy phân biệt:

- Tổng thời gian chu kỳ GC.
- Stop-the-world pause.
- Concurrent phase.
- Allocation rate.
- Heap trước/sau collection.
- Promotion và pinned objects.

GC cycle dài không đồng nghĩa ứng dụng bị pause suốt chu kỳ. Nếu không có GC, tìm allocator, reference counting, manual lifetime hoặc cơ chế quản lý bộ nhớ thực tế của runtime.

### 5.4. Paging và page fault

Page fault có thể là bình thường khi lần đầu truy cập trang. Hard fault hoặc swap-in cần đọc từ storage có thể làm latency tăng mạnh.

Khi nghi ngờ paging:

- Theo dõi page fault rate và swap activity.
- Kiểm tra memory pressure ở host/container.
- Xem working set có bị thu hẹp hay không.
- Đối chiếu I/O latency cùng thời điểm.
- Kiểm tra memory mapping và cache behavior.

### 5.5. Memory bandwidth và locality

Workload có thể không thiếu dung lượng RAM nhưng vẫn bị giới hạn bởi tốc độ truyền dữ liệu giữa CPU và memory. Truy cập dữ liệu không tuần tự, cache miss cao hoặc NUMA remote access có thể làm giảm throughput.

Đây là vấn đề khác với memory capacity. Cần profiler hoặc hardware counter phù hợp để xác định.

## 6. Tìm bottleneck ở I/O

I/O bao gồm disk, filesystem, network, thiết bị và các dịch vụ bên ngoài. Thread có thể dành phần lớn thời gian chờ I/O dù CPU utilization thấp.

Dấu hiệu:

- I/O latency tăng.
- Queue depth tăng.
- Throughput bị giới hạn.
- Request chờ read/write hoặc response từ dependency.
- CPU thấp trong khi request latency cao.
- Retry và timeout tăng theo tải.

### 6.1. Disk và filesystem

Các chỉ số cần xem:

- Read/write latency.
- IOPS và throughput.
- Queue depth.
- Utilization của thiết bị.
- Cache hit/miss.
- Random/sequential access pattern.
- Filesystem free bytes và inode.
- I/O throttling.

Disk utilization 100% không nhất thiết có nghĩa mọi workload đều chậm như nhau; cần xem latency và queue depth. Ngược lại, thiết bị có utilization trung bình thấp vẫn có thể có latency spike do backend hoặc burst.

### 6.2. Network I/O

Network bottleneck có thể do:

- Bandwidth đã bão hòa.
- Packet loss hoặc retransmission.
- RTT cao.
- DNS lookup.
- TLS handshake.
- Connection pool hoặc socket backlog.
- Proxy/load balancer.
- Server phía bên kia xử lý chậm.

Phân biệt thời gian truyền dữ liệu với thời gian server dependency xử lý. Một request chờ response lâu không có nghĩa NIC của client đang bão hòa.

### 6.3. I/O queue và concurrency

Tăng số request đồng thời có thể làm I/O queue dài hơn. Khi backend đã bão hòa, thêm concurrency thường làm latency tăng mà throughput gần như không đổi.

Giới hạn concurrency, batching hoặc cache có thể giúp giảm áp lực, nhưng phải đo tác động tới freshness, memory và tail latency.

### 6.4. Synchronous và asynchronous I/O

Synchronous I/O thường giữ thread trong lúc chờ. Asynchronous I/O có thể giải phóng thread để làm việc khác, nhưng không làm backend nhanh hơn hoặc tăng vô hạn capacity của nó.

Nếu nhiều task async cùng chờ một database, bottleneck vẫn ở database hoặc pool. Async thay đổi cách dùng thread, không loại bỏ resource limit.

## 7. Tìm bottleneck ở lock và synchronization

Lock bottleneck xuất hiện khi nhiều thread cần cùng một tài nguyên đồng bộ và thời gian chờ lock chiếm tỷ lệ đáng kể trong operation.

Dấu hiệu:

- Lock wait duration cao.
- Một lock có waiter count lớn.
- Thread dump cho thấy nhiều thread chờ cùng owner.
- Throughput không tăng khi tăng worker.
- CPU có thể thấp dù request chậm.
- Critical section dài hoặc chứa I/O/callback.

### 7.1. Wait time và hold time

Hai đại lượng cần phân biệt:

- **Wait time:** thời gian thread chờ để lấy lock.
- **Hold time:** thời gian owner giữ lock.

Wait time cao có thể do hold time dài, nhiều contender hoặc scheduling delay. Nếu hold time ngắn nhưng waiter nhiều, lock có thể bị truy cập quá thường xuyên.

### 7.2. Contention và lock convoy

Khi nhiều thread xếp hàng sau một lock, thread được đánh thức có thể không chạy ngay hoặc lại phải chờ. Một lock owner bị preempt có thể khiến nhiều waiter đứng chờ dù critical section ngắn.

Lock convoy có thể làm throughput giảm và latency biến động.

### 7.3. False sharing và atomic contention

Không phải mọi contention đều đến từ mutex. Nhiều core cập nhật cùng cache line hoặc cùng atomic counter có thể gây cache coherence traffic và giảm throughput.

Hardware counter, profile và benchmark có kiểm soát có thể giúp nhận diện trường hợp này.

### 7.4. Giảm contention

Các hướng có thể thử:

- Rút ngắn critical section.
- Tránh I/O và callback khi giữ lock.
- Giảm số lần truy cập shared state.
- Dùng batching hoặc sharding.
- Dùng immutable snapshot hoặc message passing.
- Tách lock theo partition khi invariant cho phép.
- Giảm worker nếu concurrency chỉ làm tăng tranh chấp.

Không nên bỏ lock hoặc chuyển sang lock-free chỉ vì thấy contention; correctness và memory model vẫn phải được bảo toàn.

## 8. Tìm bottleneck ở hàng đợi

Queue xuất hiện giữa producer và consumer: request queue, worker queue, task queue, connection pool wait queue, message broker hoặc I/O queue.

Queue giúp hấp thụ burst ngắn nhưng nếu arrival rate lâu dài lớn hơn service rate, backlog sẽ tăng liên tục.

### 8.1. Arrival rate và service rate

Gọi:

- λ (lambda) là tốc độ công việc đến.
- μ (mu) là tốc độ công việc được xử lý.

Nếu λ lớn hơn μ trong một khoảng đủ dài, queue có xu hướng tăng. Nếu λ gần μ, một biến động nhỏ cũng có thể làm wait time tăng đáng kể.

### 8.2. Little's Law

Trong một hệ thống ổn định, Little's Law liên hệ số công việc trung bình trong hệ thống (L), tốc độ đến/hoàn tất trung bình (λ) và thời gian trung bình trong hệ thống (W):

[
L = lambda W
]

Ví dụ, nếu hệ thống xử lý trung bình 100 request/giây và mỗi request ở trong hệ thống 0,2 giây, số request trung bình đang ở trong hệ thống là khoảng 20. Đây là quan hệ trung bình trong điều kiện ổn định; không dùng nó để suy ra hành vi burst hoặc tail latency nếu không có thêm dữ liệu.

### 8.3. Queue depth không đủ nếu không biết queue age

Queue depth cho biết số item đang chờ. Queue age cho biết item cũ nhất đã chờ bao lâu. Queue có depth nhỏ nhưng một item chờ rất lâu vẫn có thể vi phạm deadline.

Nên theo dõi:

- Queue depth và tổng bytes.
- Age của item cũ nhất.
- Enqueue-to-start delay.
- Service time.
- Reject/drop count.
- Arrival rate và completion rate.
- Số worker active/idle.

### 8.4. Head-of-line blocking

Một item chậm ở đầu queue có thể làm các item sau phải chờ dù chúng có thể xử lý nhanh. Partition theo key, queue riêng hoặc scheduling theo deadline/priority có thể giảm hiện tượng này, nhưng làm tăng độ phức tạp và cần bảo toàn ordering semantics.

### 8.5. Queue không giới hạn có thể biến burst thành outage

Nếu mọi request đều được nhận và giữ lại, queue có thể chiếm hết memory, làm latency kéo dài và tạo retry storm. Bounded queue, admission control và backpressure giúp giới hạn mức backlog.

## 9. Pool và dependency cũng có thể là nút thắt

Một pool là tài nguyên hữu hạn được chia sẻ: worker, database connection, thread, buffer hoặc session.

Các dấu hiệu:

- Pool utilization gần 100%.
- Wait queue tăng.
- Acquire timeout tăng.
- Worker rảnh nhưng request vẫn chờ ở pool khác.
- Dependency có latency tăng.

### 9.1. Pool wait khác service time

Một request có thể chờ 300 ms để lấy connection rồi chỉ dùng connection 20 ms. Nếu chỉ đo thời gian query, sẽ bỏ sót phần lớn latency.

Đo riêng:

- Acquire wait.
- Hold duration.
- Active/idle count.
- Pending waiter count.
- Connection creation/validation time.
- Downstream service time.

### 9.2. Pool quá nhỏ và pool quá lớn

Pool quá nhỏ tạo queue wait. Pool quá lớn có thể làm database, remote service hoặc host bị quá tải. Tăng pool size chỉ hữu ích nếu dependency còn capacity.

### 9.3. Dependency chậm gây queueing ngược dòng

Database chậm làm connection bị giữ lâu; connection pool đầy; worker chờ pool; request queue tăng; cuối cùng API latency tăng. Bottleneck ban đầu có thể nằm ở database, nhưng triệu chứng lan ra nhiều lớp.

## 10. Phân tích end-to-end latency

Một request thường trải qua nhiều khoảng thời gian:

~~~
Total latency
  = ingress/dispatch
  + queue wait
  + worker scheduling delay
  + lock/pool wait
  + CPU execution
  + I/O/dependency wait
  + serialization/egress
~~~

Các thành phần có thể chồng lấn khi thực hiện song song, vì vậy không phải lúc nào cũng cộng đơn giản được. Mục tiêu là xác định phần thời gian chi phối và đường phụ thuộc.

### 10.1. Trace và span

Distributed trace có thể cho biết request đi qua service nào, span nào dài và dependency nào chờ. Cần phân biệt:

- Wall-clock duration của span.
- CPU time thực sự tiêu thụ.
- Queue wait.
- Lock/pool wait.
- Downstream duration.

Một span dài không đồng nghĩa service đó dùng nhiều CPU; nó có thể dành phần lớn thời gian chờ.

### 10.2. Critical path

Trong workflow có các bước chạy song song, tổng thời gian hoàn tất thường bị chi phối bởi nhánh chậm nhất trên critical path. Tối ưu nhánh không nằm trên critical path có thể không làm giảm end-to-end latency.

### 10.3. Clock và tracing overhead

Khi ghép timestamp giữa process hoặc host, cần lưu ý clock synchronization và clock domain. Sampling, missing span hoặc instrumentation overhead có thể làm trace không đầy đủ hoặc thay đổi timing.

## 11. Các bottleneck có thể tương tác

Một nút thắt có thể tạo ra nút thắt khác:

- CPU chậm làm worker giữ connection lâu hơn.
- Database chậm làm connection pool đầy.
- Pool đầy làm worker queue tăng.
- Queue tăng làm memory usage tăng.
- Memory pressure làm GC/reclaim nhiều hơn.
- GC pause làm worker throughput giảm.
- Throughput giảm tiếp tục làm queue tăng.

Đây là vòng phản hồi. Nếu chỉ sửa một triệu chứng ở cuối chuỗi, hệ thống có thể tạm tốt rồi lại suy giảm.

### 11.1. Ví dụ chuỗi nghẽn

```mermaid
flowchart TD
    A["Database latency increases"] --> B["Connections held longer"]
    B --> C["Connection pool saturates"]
    C --> D["Workers wait for connections"]
    D --> E["Request queue grows"]
    E --> F["Memory usage increases"]
    F --> G["Memory pressure / GC / reclaim"]
    G --> H["Worker throughput falls"]
    H --> E
```

Trong ví dụ, database là nguyên nhân khởi phát; queue và memory pressure là hệ quả khuếch đại. Tăng worker có thể làm nhiều worker chờ connection hơn và tăng memory, khiến tình hình xấu thêm.

## 12. Bottleneck do giới hạn tài nguyên

Workload có thể bị giới hạn bởi policy:

- CPU quota hoặc CPU weight.
- Memory limit hoặc container OOM policy.
- PID/thread limit.
- File descriptor limit.
- I/O bandwidth/IOPS quota.
- Network rate limit.
- Application concurrency cap.
- Tenant quota hoặc global admission policy.

Khi nghi ngờ, đo usage cùng enforcement metrics. CPU usage thấp có thể do process bị throttling theo chu kỳ; memory allocation thất bại có thể do cgroup limit dù host còn RAM.

### 12.1. Phân biệt capacity với quota

Capacity là năng lực vật lý hoặc tổng năng lực có thể cung cấp. Quota là mức workload được phép sử dụng theo policy. Một host còn CPU nhưng container bị quota vẫn có thể bị throttling.

### 12.2. Ancestor limit

Container có thể còn quota cục bộ nhưng group cha hoặc host đã bão hòa. Cần kiểm tra toàn bộ cây limit, không chỉ cấu hình của process cuối.

## 13. Công cụ và nguồn dữ liệu

Chọn công cụ theo câu hỏi:

| Nguồn | Dữ liệu | Dùng để tìm |
| --- | --- | --- |
| Metrics | Latency, throughput, utilization, queue depth | Xu hướng và thời điểm bão hòa |
| CPU profiler | Hot function/call path | CPU-bound work |
| Memory profiler | Allocation, retention, heap/native usage | Memory pressure và object retention |
| I/O tracing | Read/write latency, syscall, device queue | Disk/network wait |
| Thread snapshot | Thread state, stack, lock owner | Lock wait, blocking và starvation |
| Lock profiler | Wait/hold duration, contention | Shared lock bottleneck |
| Queue/pool metrics | Depth, age, acquire wait, active count | Queueing và pool saturation |
| Distributed tracing | Span duration và dependency path | End-to-end latency |
| OS/hypervisor metrics | Run queue, throttling, paging, CPU ready | Host/VM resource constraints |
| Application logs | Error, retry, timeout và operation ID | Liên hệ triệu chứng với request |

Không phải runtime nào cũng cung cấp mọi loại profiler hoặc event. Cần kiểm tra capability và overhead của công cụ trên nền tảng thực tế.

## 14. Đo lường mà không làm sai lệch kết quả

Instrumentation có thể tiêu thụ tài nguyên và thay đổi timing:

- Sampling profiler có thể bỏ lỡ công việc ngắn.
- Allocation tracing chi tiết có thể tăng overhead.
- Thread dump có thể tạm dừng hoặc phối hợp thread.
- Distributed tracing có thể tăng CPU, memory và network traffic.
- Log đồng bộ có thể trở thành I/O bottleneck.

### 14.1. Bắt đầu từ mức quan sát nhẹ

Một chiến lược hợp lý:

1. Thu metrics tổng hợp và latency distribution.
2. Xác định khoảng thời gian/route/instance bất thường.
3. Bật profiler hoặc trace chi tiết có giới hạn.
4. Tập trung vào process, thread, route hoặc resource liên quan.
5. Tắt capture sau khi đủ dữ liệu.

### 14.2. Giữ metadata của phép đo

Ghi:

- Build/runtime version.
- Host/container/VM resource limits.
- Workload và concurrency.
- Capture duration và sampling rate.
- Công cụ và phiên bản.
- Thời điểm, clock source và timezone.
- Những thay đổi đã thực hiện trong phép đo.

Nếu không có metadata, hai profile có thể không so sánh được.

## 15. Thử nghiệm và xác nhận bottleneck

Sau khi có giả thuyết, thay đổi một yếu tố trong điều kiện kiểm soát.

Ví dụ:

- Giảm số worker để kiểm tra lock contention.
- Tăng CPU quota để kiểm tra throttling.
- Giảm payload size để kiểm tra allocation/parse cost.
- Tách I/O khỏi critical section.
- Giới hạn queue để kiểm tra backpressure.
- Thay đổi connection pool trong phạm vi database capacity.

### 15.1. A/B hoặc before/after

So sánh cùng workload, input mix, số instance và cửa sổ đo. Nếu có thể, chạy A/B hoặc canary để tránh biến động môi trường làm sai kết luận.

### 15.2. Một thay đổi tại một thời điểm

Nếu cùng lúc tăng worker, tăng pool, đổi cache và đổi CPU quota, rất khó biết yếu tố nào tạo cải thiện hoặc tác dụng phụ.

Có thể cần nhiều vòng thử nghiệm, nhưng mỗi vòng nên có giả thuyết và tiêu chí thành công rõ ràng.

### 15.3. Correctness và stability

Một tối ưu không được xem là thành công nếu:

- Kết quả sai hoặc mất dữ liệu.
- Error rate tăng.
- Tail latency xấu hơn.
- Memory hoặc storage tăng vượt budget.
- Workload khác bị ảnh hưởng.
- Khả năng phục hồi giảm.

## 16. Đọc kết quả benchmark đúng cách

Benchmark cần đại diện workload thật:

- Request mix và input size.
- Arrival rate và concurrency.
- Warm-up và steady-state.
- Cache cold/warm.
- Số instance và resource limit.
- Dependency latency.
- Error, retry và timeout.

### 16.1. Closed-loop và open-loop load

Closed-loop load generator thường gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm, có thể che giấu overload.

Open-loop generator gửi theo arrival schedule độc lập với response. Nó có thể bộc lộ queue growth và tail latency khi hệ thống không theo kịp, nhưng cần cấu hình hợp lý để không làm generator trở thành bottleneck.

### 16.2. Coordinated omission

Nếu load generator không phát request trong lúc đang chờ một response rất chậm, một phần thời gian chờ có thể không được tính vào latency distribution. Cần dùng phương pháp đo và công cụ hiểu coordinated omission để đánh giá tail latency chính xác hơn.

### 16.3. Lặp lại và khoảng tin cậy

Chạy nhiều lần, kiểm soát noise và so sánh phân phối thay vì chỉ một con số. Cải thiện nhỏ hơn biến động tự nhiên có thể không có ý nghĩa.

## 17. Ví dụ: API chậm khi tăng concurrency

Một API xử lý request bằng worker pool, truy vấn database và ghi audit log. Khi concurrency tăng từ thấp lên cao:

- CPU vẫn ở mức trung bình.
- p99 latency tăng mạnh.
- Worker active gần bằng pool size.
- Connection pool wait tăng.
- Database query duration gần như ổn định.
- Queue age tăng.

Giả thuyết ban đầu: database connection pool là bottleneck. Kiểm tra thêm:

1. Đo acquire wait và connection hold duration.
2. Xác định worker có giữ connection trong khi làm CPU work hoặc ghi log không.
3. Kiểm tra database connection capacity và query throughput.
4. Thử giảm thời gian giữ connection bằng cách đưa xử lý không cần DB ra ngoài transaction.
5. Chạy lại workload cùng concurrency.

Nếu pool wait và p99 giảm trong khi database throughput không đổi và correctness được giữ, giả thuyết được hỗ trợ. Nếu pool wait không giảm, cần xem lock, worker scheduling hoặc downstream khác.

### 17.1. Một ví dụ CPU-bound

Một job nén dữ liệu có CPU utilization cao, run queue tăng và profile cho thấy compression routine chiếm phần lớn CPU time. I/O wait thấp và queue ở downstream không tăng.

Có thể thử:

- Dùng thuật toán hoặc mức nén phù hợp.
- Giảm dữ liệu cần nén.
- Tận dụng vectorized/native implementation nếu tương thích.
- Điều chỉnh concurrency theo core capacity.
- Tách job khỏi request latency-sensitive.

Tăng worker không chắc tăng throughput nếu CPU đã bão hòa.

### 17.2. Một ví dụ lock-bound

Nhiều worker chờ cùng một lock bảo vệ cache toàn cục. CPU thấp, lock wait cao, hold time tăng khi cache refresh. Có thể thử tạo snapshot cache mới ngoài lock rồi publish atomically, hoặc partition cache theo key nếu semantics cho phép.

Sau thay đổi, cần kiểm tra cache consistency, memory overhead của snapshot và lock wait distribution.

## 18. Các sai lầm thường gặp khi tìm bottleneck

**Chỉ nhìn CPU utilization.** Có thể bỏ qua I/O, lock, pool hoặc queue wait.

**Tăng worker ngay khi throughput thấp.** Có thể làm contention, queue và memory tăng.

**Tăng connection pool mà không kiểm tra database.** Có thể chuyển bottleneck sang database và làm downstream quá tải.

**Nhìn average latency.** Có thể bỏ sót tail latency và outlier.

**Coi memory usage cao là memory leak.** Cache hoặc working set lớn có thể là chủ ý; cần xem xu hướng và retention.

**Coi CPU thấp là CPU còn dư.** Process có thể bị quota, blocked hoặc chờ dependency.

**Tối ưu code trước khi xác định critical path.** Có thể giảm một đoạn không chi phối end-to-end latency.

**Chạy benchmark một lần.** Noise, cache state và warm-up có thể làm kết quả sai lệch.

**Thay nhiều tham số cùng lúc.** Không xác định được nguyên nhân cải thiện hoặc suy giảm.

**Bỏ qua observer effect.** Profiler hoặc logging quá chi tiết có thể tự tạo bottleneck.

## 19. Bảng chẩn đoán nhanh

| Dấu hiệu quan sát | Kiểm tra đầu tiên | Hướng giả thuyết |
| --- | --- | --- |
| CPU cao, run queue cao | CPU profile, quota, core-level usage | CPU saturation hoặc hot path |
| CPU thấp, thread blocked | Thread snapshot và wait target | Lock, I/O hoặc dependency wait |
| CPU thấp, queue age cao | Worker/pool availability | Admission, pool saturation hoặc blocked workers |
| RSS/heap tăng liên tục | Allocation/retention profile | Leak, cache hoặc backlog |
| GC pause tăng | Pause events, allocation rate, live heap | Memory pressure hoặc allocation pattern |
| Disk latency cao | Device queue, IOPS, throttling | Storage bottleneck |
| Network RTT/retransmit tăng | Network trace, dependency metrics | Network path hoặc remote service |
| Lock wait cao | Lock owner, hold time, contention profile | Shared-state bottleneck |
| Pool wait cao | Acquire wait, active/idle count | Pool capacity hoặc resource hold quá lâu |
| Throughput đứng, queue tăng | Arrival vs completion rate | Service rate thấp hơn arrival rate |
| Throttled time cao | CPU/memory/I/O quota và ancestor limits | Resource policy bottleneck |
| p99 cao nhưng p50 ổn | Trace outlier và long-tail dependency | Head-of-line, GC, lock hoặc downstream tail |

Bảng này là điểm bắt đầu, không phải quy tắc kết luận tự động. Luôn xác minh bằng dữ liệu cùng thời điểm và thử nghiệm.

## 20. Quy trình điều tra mẫu

Một checklist ngắn có thể dùng khi service chậm:

1. Xác định route/job và percentile latency bị ảnh hưởng.
2. Xác định thời điểm bắt đầu, phạm vi instance và thay đổi gần đó.
3. So sánh arrival rate với completion rate.
4. Xem queue depth, queue age và worker utilization.
5. Xem CPU usage, run queue, throttling và hot path.
6. Xem memory, allocation, GC, paging và OOM events.
7. Xem I/O latency, queue depth, network RTT và dependency time.
8. Xem lock wait/hold, pool wait và thread states.
9. Dựng critical path từ trace hoặc event.
10. Đặt một giả thuyết, thay đổi một yếu tố và benchmark lại.
11. Kiểm tra correctness, tail latency, error rate và tác động tới workload khác.
12. Ghi lại kết luận, bằng chứng và điều kiện áp dụng.

## 21. Các nguyên tắc thiết kế để dễ tìm bottleneck

- **Đo theo operation:** ghi thời gian ở queue, pool, lock, CPU và dependency.
- **Giữ correlation context:** liên kết request, task, worker và trace.
- **Theo dõi percentile:** không chỉ average.
- **Đo saturation:** queue age, wait duration, throttling và rejected work.
- **Tách resource scope:** process, container, VM, host và dependency.
- **Đặt queue hữu hạn:** tránh backlog không giới hạn che giấu service rate thấp.
- **Đo pool wait riêng:** phân biệt thời gian acquire với thời gian sử dụng resource.
- **Có profiler theo yêu cầu:** bật chi tiết trong time window có kiểm soát.
- **Lưu metadata:** build, runtime, config, workload và resource limits.
- **Thử nghiệm có kiểm soát:** một giả thuyết và một thay đổi mỗi vòng.
- **Bảo toàn correctness:** hiệu năng không được đánh đổi tính đúng đắn.
- **Xem toàn critical path:** tối ưu thành phần không chi phối có thể không cải thiện trải nghiệm.

## 22. Tự kiểm tra

**Câu 1.** Bottleneck khác triệu chứng thế nào?

**Trả lời:** Triệu chứng là điều quan sát được như latency tăng; bottleneck là thành phần hoặc giới hạn đang chi phối khả năng xử lý trong workload cụ thể.

**Câu 2.** Vì sao CPU thấp vẫn có thể đi cùng latency cao?

**Trả lời:** Thread có thể chờ I/O, lock, pool slot, queue hoặc bị throttling; thời gian chờ không nhất thiết tiêu thụ CPU.

**Câu 3.** Utilization khác saturation thế nào?

**Trả lời:** Utilization cho biết tài nguyên đang được dùng bao nhiêu; saturation cho biết công việc phải chờ hoặc bị từ chối vì tài nguyên không đáp ứng kịp.

**Câu 4.** Vì sao cần xem p95/p99 thay vì chỉ average?

**Trả lời:** Average có thể che giấu nhóm request rất chậm; percentile cao cho thấy tail latency và outlier.

**Câu 5.** Khi nào thêm worker có thể làm hiệu năng xấu hơn?

**Trả lời:** Khi CPU, lock, pool hoặc downstream đã bão hòa; thêm worker làm tăng contention, queue và memory mà không tăng service rate.

**Câu 6.** Queue tăng liên tục gợi ý điều gì?

**Trả lời:** Trong khoảng quan sát, arrival rate lớn hơn completion/service rate hoặc consumer bị block; cần xem worker, dependency và queue age.

**Câu 7.** Vì sao pool wait cần được đo riêng?

**Trả lời:** Request có thể chờ lâu để acquire connection/worker rồi chỉ sử dụng resource trong thời gian ngắn; đo service time riêng sẽ bỏ sót queue wait.

**Câu 8.** Vì sao một trace span dài không chứng minh CPU bottleneck?

**Trả lời:** Span duration là wall-clock time và có thể bao gồm queue, lock, I/O hoặc remote wait chứ không chỉ CPU execution.

**Câu 9.** Cách xác nhận một giả thuyết bottleneck?

**Trả lời:** Ghi baseline, thay đổi một yếu tố trong điều kiện tương đương, đo lại throughput/latency/saturation và kiểm tra correctness cùng tác động phụ.

**Ghi nhớ:** Xác định bottleneck bằng cách kết hợp latency, throughput, utilization và saturation. CPU, memory, I/O, lock, queue và pool có thể tạo ra triệu chứng giống nhau hoặc khuếch đại lẫn nhau. Đo riêng thời gian thực thi và thời gian chờ; theo dõi percentile, queue age, lock/pool wait, throttling và dependency span. Dùng profiler/trace có chọn lọc, đặt giả thuyết cụ thể và thử từng thay đổi trong điều kiện tương đương. Chỉ giữ tối ưu khi throughput hoặc latency cải thiện mà correctness, độ ổn định và các workload liên quan vẫn được bảo toàn trong runtime của chương trình và phần mềm nói chung.
