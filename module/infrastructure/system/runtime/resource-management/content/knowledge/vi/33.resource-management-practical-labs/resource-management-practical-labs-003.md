# Đo CPU hot path và giới hạn song song cho tác vụ tính toán

## 1. Mục tiêu của bài thực hành

Một tác vụ tính toán có thể chiếm CPU lâu hơn dự kiến, làm request khác phải chờ, executor queue tăng và latency p95/p99 xấu đi. Tăng số thread thường không giải quyết được vấn đề nếu CPU đã bão hòa; nó có thể làm runnable thread, context switch và queueing tăng thêm.

Bài thực hành này hướng dẫn quy trình:
1. Tạo workload tính toán đại diện và đo baseline.
2. Dùng profiler để tìm hot path tiêu thụ CPU.
3. Phân biệt CPU time với wall-clock wait.
4. Xác nhận bottleneck bằng benchmark có kiểm soát.
5. Tính concurrency ban đầu theo CPU capacity thực tế của container.
6. Đặt giới hạn song song bằng bounded executor hoặc admission control.
7. So sánh throughput, latency và tài nguyên trước/sau.

Trong module RUNTIME_RESOURCE_MANAGEMENT, mục tiêu là quản lý CPU cùng thread, heap, queue và deadline. Kết quả cần là một cấu hình có giới hạn, có metric và có thể kiểm chứng dưới tải đại diện.

## 2. CPU hot path là gì?

Hot path là đoạn code được thực thi thường xuyên hoặc tiêu thụ phần lớn CPU trong workload. Một method có thể không tốn nhiều CPU mỗi lần gọi nhưng trở thành hot path nếu được gọi hàng triệu lần.

Ví dụ:
- Parse/serialize JSON lặp lại.
- Tính hash, checksum hoặc chữ ký.
- Regex trên payload lớn.
- Compression/encryption.
- Mapping object và copy buffer.
- Sorting/filtering collection lớn.
- Vòng lặp tính toán có allocation không cần thiết.
- Lock hoặc atomic contention làm CPU tăng.

Không kết luận hot path chỉ dựa trên số lần gọi. Cần xem self CPU (thời gian CPU trực tiếp trong method) và total/inclusive CPU (method cùng các method con). Một method cha có total CPU cao nhưng self CPU thấp có thể chỉ gọi một dependency nóng ở bên dưới.

## 3. Phân biệt CPU time và wall-clock time

Hai loại thời gian trả lời câu hỏi khác nhau:

- **CPU time:** thời gian thread thực sự được CPU thực thi.
- **Wall-clock time:** thời gian trôi qua từ lúc bắt đầu tới lúc kết thúc, bao gồm cả lúc thread chờ hoặc bị scheduler deschedule.

Ví dụ một task mất 500 ms wall time nhưng chỉ dùng 40 ms CPU và 460 ms chờ database. Đây không phải CPU hot path; tăng CPU worker không giải quyết được pool wait.

Ngược lại, task mất 500 ms wall time và gần 480 ms CPU có khả năng CPU-bound.

Đo cả hai:
- Thread CPU time hoặc profiler CPU samples.
- Task wall duration.
- Queue wait.
- Lock wait/I/O wait nếu có.
- CPU utilization và throttling của container.

Không dùng wall latency đơn lẻ để quyết định tăng hoặc giảm CPU parallelism.

## 4. Tạo workload đại diện

Workload phải giống công việc thực tế về:
- Kích thước input và phân phối kích thước.
- Tỷ lệ request/task.
- Số lần gọi method.
- Loại thuật toán và data shape.
- Cache warm/cold.
- Tỷ lệ success/error.
- Số tác vụ đồng thời.
- Payload và object graph được giữ trong lúc xử lý.

Một vòng lặp benchmark trên input nhỏ có thể nằm hoàn toàn trong CPU cache và không đại diện cho production. Dùng dataset đủ lớn, seed cố định và nhiều trường hợp dữ liệu.

Ví dụ một tác vụ CPU-bound đơn giản để kiểm tra pipeline:

    long checksum(byte[] input) {
        long value = 0xcbf29ce484222325L;
        for (byte b : input) {
            value ^= (b & 0xff);
            value *= 0x100000001b3L;
        }
        return value;
    }

Đây chỉ là workload mẫu. Khi điều tra ứng dụng thật, profile operation thực tế như transform payload, validation, compression hoặc tính toán nghiệp vụ.

## 5. Đo baseline trước khi tối ưu

Ghi lại trước khi thay đổi:
- Build/commit và JVM version.
- Container CPU quota, memory limit và replica count.
- Số worker và queue capacity hiện tại.
- Offered/accepted/completed task rate.
- CPU usage và throttled time.
- Task wall duration và CPU time.
- Queue wait p50/p95/p99.
- Request latency p50/p95/p99.
- Error, timeout và rejection rate.
- Allocation rate, GC pause và heap usage.
- Thread count và context switch nếu có.

Chạy warmup trước khi lấy số liệu vì class loading, JIT compilation và cache initialization có thể làm kết quả ban đầu khác steady state.

Lưu raw result và cấu hình. Không chỉ ghi "CPU 90%" hoặc "xử lý nhanh hơn 20%"; cần có tải vào, throughput ra và latency tương ứng.

## 6. Dùng JFR để quan sát CPU

Java Flight Recorder (JFR) có thể thu thập execution samples, thread scheduling, lock, allocation và nhiều sự kiện runtime. Có thể bắt đầu recording:

    jcmd <pid> JFR.start name=cpu-lab settings=profile duration=60s filename=cpu-lab.jfr

Sau khi recording hoàn tất, mở file bằng Java Mission Control hoặc công cụ tương thích để xem:
- Method hot theo CPU samples.
- Call tree và stack trace.
- Thread nào tiêu thụ CPU.
- Lock contention và thread park.
- Allocation pressure/GC liên quan.
- Compilation và runtime event.

Tên event và mức chi tiết tùy JDK/version. Profile settings có overhead; đánh giá overhead và bảo vệ file recording vì có thể chứa stack trace hoặc thông tin nhạy cảm.

## 7. Dùng profiler sampling và flame graph

Profiler sampling lấy mẫu stack trace định kỳ thay vì instrument mọi method call. Với CPU profiling, sample phản ánh thread đang chạy trên CPU tại thời điểm lấy mẫu.

Một flame graph thường đọc như sau:
- Trục ngang biểu diễn tổng số sample của stack path, không phải timeline.
- Khối rộng cho thấy path xuất hiện trong nhiều sample.
- Trục dọc là call stack.
- Self time nằm ở frame trực tiếp; inclusive time bao gồm phần con.

Công cụ như async-profiler có thể tạo CPU flame graph. Chọn event CPU khi cần tìm hot path; chọn wall/lock/allocation event khi câu hỏi là chờ đợi, contention hoặc allocation.

Không tối ưu method chỉ vì nó nằm trên flame graph. Xem self time, tần suất, input size và tác động tới request SLO.

## 8. Thread CPU time và công cụ JVM

Có thể dùng `ThreadMXBean` để đọc CPU time của thread nếu JVM/OS hỗ trợ và tính năng được bật:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();
    if (bean.isThreadCpuTimeSupported()
            && !bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    long cpuNanos = bean.getThreadCpuTime(threadId);

Giá trị có thể là -1 nếu không hỗ trợ hoặc không có dữ liệu. Đọc CPU time trước/sau task để ước lượng CPU consumed, nhưng cần lưu ý thread pool worker được tái sử dụng nên phải đặt boundary đo quanh từng task.

Các công cụ khác:
- `jcmd <pid> Thread.print` để xem stack của thread.
- JFR để xem execution/lock/allocation events.
- async-profiler hoặc profiler tương thích để tạo CPU flame graph.
- `top -H`, `pidstat -t` hoặc công cụ OS tương ứng để xem thread CPU.
- Container metrics để xem CPU quota và throttling.

## 9. Phân biệt CPU hot path với các dạng nghẽn khác

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng tiếp theo |
|---|---|---|
| CPU cao, runnable thread nhiều | CPU saturation | CPU profile, cgroup throttling |
| CPU thấp, wall latency cao | I/O hoặc pool wait | Trace span, thread dump |
| CPU cao, throughput không tăng | Lock contention hoặc oversubscription | Lock profile, context switch |
| CPU tăng cùng allocation/GC | Allocation hot path | Allocation profile, GC log |
| Một thread chiếm CPU nổi bật | Hot loop hoặc shard skew | Per-thread CPU, flame graph |
| Nhiều thread RUNNABLE nhưng CPU quota bị throttle | Container CPU limit | cpu.stat, throttled periods |
| Task wall duration cao, thread CPU thấp | Task chờ resource | DB/HTTP acquire, lock, queue wait |

Thread state RUNNABLE không có nghĩa thread đang chạy CPU liên tục; nó có thể sẵn sàng chạy nhưng đang chờ scheduler. Kết hợp profiler với OS/container metrics.

## 10. Xác định CPU capacity thực tế của container

Số CPU host nhìn thấy không nhất thiết là số CPU container được dùng. Với Linux cgroup v2:
- `cpu.max` thể hiện quota và period.
- `cpu.stat` có usage và throttling counters.
- `cpuset.cpus.effective` cho biết tập CPU được phép chạy nếu cấu hình cpuset áp dụng.

Ví dụ:

    150000 100000

có nghĩa quota 150.000 microseconds trong period 100.000 microseconds, tương đương khoảng 1,5 CPU trong dài hạn. Đây là quota trung bình; container vẫn có thể chạy đồng thời trên nhiều core trong một phần period rồi bị throttle.

Cgroup v1 có file và semantics khác. Runtime, orchestrator và JVM version có thể ảnh hưởng cách CPU limit được nhận diện.

## 11. availableProcessors và container awareness

`Runtime.getRuntime().availableProcessors()` trả về số processor mà JVM nhận diện. Trên JDK hiện đại có container support, giá trị này có thể phản ánh quota/cpuset thay vì toàn bộ host, nhưng cần xác minh trên đúng vendor/version và runtime.

Không mặc định giá trị này là số nguyên CPU quota chính xác trong mọi môi trường. Ghi lại:
- availableProcessors.
- cpu.max hoặc CPU limit của container.
- cpuset effective.
- CPU throttling.
- JVM flags liên quan container support.
- Số replica và workload khác trong cùng node.

Nếu quota là 1,5 CPU nhưng availableProcessors trả 2, đó không nhất thiết là sai; nó có thể biểu diễn số processor logic được JVM chọn để sizing. Hãy benchmark pool size quanh vùng này.

## 12. Ước lượng concurrency cho CPU-bound task

Với tác vụ CPU-bound thuần, số worker chạy đồng thời thường nên gần với CPU capacity mà process được phép sử dụng, có điều chỉnh theo:
- CPU quota/cpuset.
- CPU cần dành cho request handling, GC, JIT và runtime.
- Workload khác trong cùng container.
- Mức CPU utilization mục tiêu.
- Variance của task và latency SLO.
- Replica density trên node.

Một công thức khởi đầu để thử nghiệm:

    cpuWorkers ≈ max(1, round(effectiveCpuCores × targetUtilization))

Đây là điểm bắt đầu cho benchmark, không phải công thức bảo đảm tối ưu. Nếu service có phần request handling trên cùng CPU, có thể cần reserve capacity. Nếu quota fractional hoặc workload có nhiều task cost khác nhau, thử một vài mức lân cận rồi chọn theo throughput và tail latency.

Không lấy số request đồng thời làm số CPU worker. Một request có thể tạo nhiều child task; tổng concurrency phải được giới hạn ở boundary tính toán.

## 13. Oversubscription và context switching

Oversubscription xảy ra khi có nhiều runnable CPU-bound thread hơn số CPU capacity thực tế. Ví dụ 32 worker CPU-bound trên container quota 2 CPU.

Hậu quả có thể gồm:
- Context switch tăng.
- Runnable queue dài.
- CPU throttling tăng.
- Cache locality kém.
- Lock contention tăng.
- Task wall time tăng dù CPU time không đổi.
- P95/p99 latency xấu hơn.
- Throughput không tăng hoặc giảm.

Không phải mọi số thread lớn hơn core count đều sai; I/O-bound task có thể cần nhiều thread chờ I/O. Nhưng CPU-bound worker nên được giới hạn theo CPU capacity và benchmark thực tế.

## 14. Giới hạn song song bằng ThreadPoolExecutor

Một CPU executor nên có:
- Số worker hữu hạn.
- Queue bounded.
- Rejection policy rõ.
- Metric active/queue/completed/rejected.
- Task deadline và cancellation.
- Shutdown lifecycle.

Ví dụ:

    int workers = configuredCpuWorkers;

    ThreadPoolExecutor cpuExecutor =
        new ThreadPoolExecutor(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );

Fixed worker count giúp giới hạn CPU concurrency; bounded queue giới hạn số task chờ và retained memory. AbortPolicy làm overload hiển thị cho caller để có thể reject, retry có budget hoặc shed load theo contract.

Không dùng unbounded queue. Không dùng CallerRunsPolicy trên event loop hoặc request thread nhạy latency vì task CPU-bound có thể chạy trực tiếp trên thread submit.

## 15. Admission control bằng Semaphore

Nếu nhiều executor hoặc code path cùng gọi một CPU-intensive operation, giới hạn concurrency ở operation boundary bằng semaphore:

    if (!cpuPermits.tryAcquire()) {
        throw new RejectedExecutionException("CPU budget exhausted");
    }

    try {
        return cpuExecutor.submit(() -> {
            try {
                return compute(input);
            } finally {
                cpuPermits.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        cpuPermits.release();
        throw rejected;
    }

Ví dụ này giả định permit được acquire trước khi submit và được release khi task kết thúc hoặc submit bị reject. Nếu hỗ trợ cancel task trước khi worker start, task wrapper phải quản lý state QUEUED/RUNNING/CANCELLED bằng atomic transition: cancel thắng khi task còn QUEUED thì remove task và release permit; nếu worker đã chuyển sang RUNNING thì chỉ đường finally của worker release permit. Cả hai đường phải dùng cùng một state/guard để không double-release hoặc rò permit. Chỉ gọi Future.cancel() rồi chờ run() tự release là không đủ nếu task đã bị remove khỏi queue và sẽ không bao giờ chạy.

Nếu permit chỉ giới hạn running computation, acquire permit bên trong worker; nếu permit giới hạn tổng accepted work gồm cả queued task, acquire trước submit như ví dụ. Hai policy tạo ra budget khác nhau và phải được ghi rõ.

## 16. Bounded queue và task deadline

Queue bounded bảo vệ heap nhưng task vẫn có thể chờ lâu. Gắn deadline/expiry vào task:
- Nếu deadline hết trước khi worker start, bỏ task và trả kết quả expired.
- Không bắt đầu CPU work mà caller không còn chờ và task không có contract background riêng.
- Kiểm tra remaining budget trước khi submit và trước khi bắt đầu.
- Đo queue wait và oldest task age.
- Giới hạn retained bytes, không chỉ số lượng task.

Nếu queue capacity 200 nhưng mỗi task giữ payload 5 MiB, queue vẫn có thể giữ khoảng 1 GiB payload. Dùng payload reference nhỏ, byte budget hoặc giới hạn input size nếu task cost/memory biến động lớn.

## 17. Chia nhỏ CPU task và cooperative cancellation

Một task tính toán dài nên chia thành chunk nếu có thể:
- Kiểm tra cancellation giữa các chunk.
- Kiểm tra deadline trước chunk tiếp theo.
- Trả kết quả partial theo contract hoặc hủy toàn bộ.
- Không giữ lock lâu quanh cả tác vụ.
- Giải phóng buffer/intermediate data sau chunk.

Ví dụ:

    for (int offset = 0; offset < input.length; offset += chunkSize) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException();
        }
        processChunk(input, offset, chunkSize);
    }

Không interrupt giữa một invariant đang cập nhật dở. Định nghĩa điểm checkpoint an toàn và cleanup trong finally.

## 18. ForkJoinPool và parallel streams

ForkJoinPool phù hợp với nhiều bài toán chia nhỏ thành task con và work stealing. Tuy nhiên:
- Common pool có thể được nhiều thư viện và parallel stream dùng chung.
- Blocking I/O trong worker có thể làm giảm parallelism.
- Một workload CPU nặng có thể ảnh hưởng tác vụ khác dùng chung pool.
- Parallel stream không tự cung cấp admission control cho toàn ứng dụng.

Dùng common pool khi workload và ownership phù hợp. Với CPU workload quan trọng, cân nhắc pool riêng có parallelism hữu hạn và queue/admission policy rõ. Không dùng ForkJoinPool để che một tác vụ blocking dài; tách I/O-bound work sang executor phù hợp.

Virtual threads cũng không làm tăng CPU capacity. Chúng giúp quản lý nhiều task có thời gian chờ I/O, nhưng phần CPU-intensive vẫn cần concurrency limit.

## 19. Tối ưu hot path sau khi có bằng chứng

Khi profiler chỉ ra method nóng:
1. Xác nhận method thuộc workload đại diện.
2. Xem self CPU và call tree.
3. Xem input size, call count và allocation.
4. Kiểm tra thuật toán/độ phức tạp trước micro-optimization.
5. Giảm công việc lặp, copy hoặc parse không cần thiết.
6. Tối ưu data structure và memory locality.
7. Giảm allocation trong inner loop nếu profiler xác nhận.
8. Xem lock/atomic contention.
9. Benchmark thay đổi với cùng dữ liệu và JVM config.
10. Chạy load test để xác nhận lợi ích ở end-to-end SLO.

Không tối ưu dựa trên cảm giác hoặc chỉ nhìn một flame graph. Một thay đổi làm method nhanh hơn nhưng tăng allocation, lock contention hoặc memory retention có thể làm toàn hệ thống chậm hơn.

## 20. Benchmark đúng cách với JMH

JMH phù hợp cho microbenchmark JVM:
- Có warmup iterations.
- Có measurement iterations.
- Có nhiều forks để giảm ảnh hưởng trạng thái JVM.
- Dùng input không bị constant-folding.
- Dùng Blackhole hoặc trả kết quả để tránh dead-code elimination.
- Kiểm soát thread count và benchmark mode.
- Tránh tự viết vòng lặp System.nanoTime() đơn giản làm benchmark duy nhất.

Benchmark method nhỏ giúp so sánh thuật toán, nhưng không thay thế load test service. Kết quả JMH không tự phản ánh queue, network, database, CPU quota hay GC behavior của toàn ứng dụng.

## 21. Thí nghiệm giới hạn concurrency

Chạy cùng workload và input với các mức worker khác nhau, ví dụ:
- 1 worker.
- 2 workers.
- 4 workers.
- 8 workers.
- 16 workers.

Không mặc định phải thử tất cả mức; chọn quanh effective CPU capacity và thêm mức cao hơn để thấy oversubscription. Giữ queue capacity, dataset, JVM flags và generator rate nhất quán.

Ghi:
- Completed tasks/second.
- CPU utilization và throttled time.
- Task CPU time và wall duration.
- Queue wait p95/p99.
- Active workers, queue depth và rejection.
- Context switch/runnable thread.
- Request latency và error rate.
- Allocation/GC nếu workload tạo object.

Chọn worker count tại điểm throughput đạt plateau hoặc SLO bắt đầu xấu đi, có headroom cho runtime và các workload khác. Không chọn cấu hình chỉ vì CPU utilization cao nhất.

## 22. Bài lab từng bước

**Bước 1 — Tạo baseline**

- Chọn một CPU-bound operation thực tế.
- Chuẩn bị dataset cố định và nhiều kích thước input.
- Chạy warmup.
- Đo throughput, CPU time, wall time, latency và allocation.
- Lưu JVM/container configuration.

**Bước 2 — Profile**

- Ghi JFR hoặc CPU profile trong steady state.
- Tạo flame graph.
- Tìm method có self CPU lớn hoặc call path có tổng CPU cao.
- Xác nhận method không chỉ xuất hiện do synthetic workload sai lệch.

**Bước 3 — Tối ưu hot path**

- Thử một thay đổi thuật toán hoặc giảm work/allocation.
- Chạy JMH nếu thay đổi ở method nhỏ.
- Chạy lại workload service với cùng input.
- So sánh CPU/task, throughput và tail latency.

**Bước 4 — Thử concurrency**

- Chạy pool size quanh effective CPU capacity.
- Thử một mức thấp hơn và một số mức cao hơn.
- Theo dõi throttling, queue wait và context switch.
- Xác định điểm throughput plateau.

**Bước 5 — Áp giới hạn**

- Dùng fixed CPU executor và bounded queue.
- Chọn rejection policy phù hợp contract.
- Thêm deadline/cancellation.
- Giới hạn accepted work bằng semaphore nếu nhiều producer dùng chung CPU budget.

**Bước 6 — Xác minh**

- Chạy load test ở target traffic.
- Chạy stress test có stop condition.
- Kiểm tra request latency và error/rejection.
- Xác nhận queue không tăng vô hạn.
- Xác nhận CPU throttling và memory còn trong budget.
- Lặp lại sau restart để kiểm tra tính ổn định.

## 23. Metrics và dashboard cần có

| Metric | Loại | Câu hỏi |
|---|---|---|
| process/container CPU usage | Gauge/rate | CPU đang dùng bao nhiêu? |
| CPU quota/throttled periods | Counter/rate | Có bị cgroup giới hạn không? |
| per-thread CPU time | Counter/delta | Thread nào tiêu thụ CPU? |
| cpu_executor_active | Gauge | Bao nhiêu computation đang chạy? |
| cpu_executor_queue_depth | Gauge | Bao nhiêu task đang chờ? |
| cpu_executor_rejected_total | Counter | Có task bị từ chối không? |
| task_cpu_seconds | Histogram/counter | Mỗi task dùng CPU bao lâu? |
| task_wall_seconds | Histogram | Task hoàn tất sau bao lâu? |
| queue_wait_seconds | Histogram | Task chờ worker bao lâu? |
| runnable_threads | Gauge | Có nhiều thread tranh CPU không? |
| context_switches | Counter/rate | Scheduler switching có tăng không? |
| allocation_rate/GC pause | Rate/histogram | CPU có bị allocation/GC ảnh hưởng không? |
| request_latency/error_rate | Histogram/counter | User-visible SLO có giữ không? |

Metric label phải có cardinality hữu hạn như executor name và workload class. Không dùng request ID, task ID hoặc user ID làm label.

## 24. Tiêu chí hoàn thành và cảnh báo

Một lần tối ưu/giới hạn concurrency chỉ được coi là đạt khi đáp ứng các acceptance criteria đã đặt trước:
- Hot path được xác nhận bằng profiler hoặc benchmark đại diện.
- Kết quả nghiệp vụ không thay đổi.
- Throughput đạt mục tiêu.
- p95/p99 latency không vượt SLO.
- CPU throttling nằm trong guardrail.
- Queue depth/oldest age không tăng liên tục.
- Rejection có chủ đích và producer xử lý đúng.
- Thread count và context switching không tăng bất thường.
- Heap/native memory và allocation/GC trong budget.
- Cancellation/shutdown không làm permit hoặc resource bị leak.

Alert có thể dựa trên CPU throttling kéo dài, runnable queue tăng, queue age vượt deadline, rejection rate bất thường hoặc p99 latency tăng cùng CPU saturation. Một metric đơn lẻ như CPU 90% không đủ kết luận sự cố nếu throughput và SLO vẫn ổn.

## 25. Những lỗi thường gặp

1. Dùng wall time thay cho CPU time để kết luận hot path.
2. Tối ưu method không nằm trên critical workload.
3. Chỉ nhìn total CPU mà không xem self CPU.
4. Profile trong warmup hoặc workload không đại diện.
5. Dùng microbenchmark tự viết có dead-code elimination.
6. Coi availableProcessors luôn bằng quota thực tế.
7. Tạo worker bằng số thread request hoặc số virtual user.
8. Tăng thread khi CPU đã bão hòa.
9. Dùng queue unbounded cho CPU task.
10. Dùng CallerRunsPolicy trên event loop.
11. Để nhiều executor cùng tiêu thụ một CPU budget không có admission control.
12. Dùng parallel stream/common pool cho workload nặng mà không xét shared usage.
13. Cho rằng virtual thread tăng khả năng CPU parallelism.
14. Giữ payload lớn trong queue mà chỉ giới hạn số task.
15. Cancel task nhưng không release semaphore permit.
16. Đo CPU utilization mà bỏ qua CPU throttling.
17. Chọn worker count theo CPU usage cao nhất thay vì throughput/SLO.
18. Chỉ benchmark method mà không chạy load test end-to-end.

## 26. Checklist vận hành

Trước khi đưa CPU-bound executor vào production, xác nhận:
- Workload và input đại diện đã được xác định.
- CPU hot path được profile ở steady state.
- CPU time tách khỏi wall time và queue wait.
- JFR/profiler overhead được đánh giá.
- CPU quota, cpuset và availableProcessors được đối chiếu.
- Worker count được benchmark quanh effective CPU capacity.
- Executor có worker count hữu hạn và queue bounded.
- Rejection policy có contract rõ.
- Event loop không chạy task CPU nặng khi overload.
- Queue age, task duration, CPU throttling và rejection được đo.
- Deadline/cancellation có cleanup và permit release đúng một lần.
- Virtual threads không bị dùng thay cho CPU concurrency limit.
- Load test xác nhận throughput, p95/p99 và resource budget.
- Có headroom cho GC/JIT, request handling và workload khác.

Đo CPU hot path cần bắt đầu từ workload đại diện và profiler, không phải từ việc tăng thread. Khi đã xác định đoạn code tiêu thụ CPU, tối ưu thuật toán rồi benchmark lại; sau đó giới hạn CPU-bound concurrency quanh capacity thực tế của container bằng executor hữu hạn, queue bounded và admission policy rõ. Kết quả tốt phải đồng thời giữ throughput, tail latency, CPU throttling và resource budget trong giới hạn đã đặt.

