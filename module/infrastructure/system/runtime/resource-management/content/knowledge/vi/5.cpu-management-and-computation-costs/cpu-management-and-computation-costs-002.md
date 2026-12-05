# Giới hạn song song cho công việc CPU-bound

Công việc CPU-bound tiêu tốn phần lớn thời gian để tính toán: mã hóa, nén, giải nén, biến đổi ảnh, phân tích dữ liệu, tính toán thống kê hoặc xử lý thuật toán. Khi tăng số tác vụ chạy đồng thời, throughput có thể tăng cho đến khi CPU được sử dụng gần hết công suất. Sau điểm đó, thêm thread thường chỉ làm tăng tranh chấp CPU, chuyển ngữ cảnh, hàng đợi runnable và bộ nhớ dành cho thread.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, giới hạn song song là cách kiểm soát ngân sách CPU và thread của ứng dụng. Mục tiêu là chọn số tác vụ CPU-bound được chạy cùng lúc phù hợp với số CPU mà tiến trình thực sự được phép sử dụng, đồng thời giới hạn lượng công việc chờ để hệ thống giữ được latency, bộ nhớ và khả năng phục hồi trong mức cho phép.

## 1. Phân biệt song song và đồng thời

Hai khái niệm thường bị dùng thay thế nhau:

- **Đồng thời (concurrency):** nhiều công việc cùng tồn tại và tiến triển trong một khoảng thời gian. Chúng có thể thay phiên nhau trên cùng một CPU.
- **Song song (parallelism):** nhiều công việc thực sự được thực thi cùng thời điểm trên các CPU hoặc lõi xử lý khác nhau.

Một hệ thống có 4 CPU khả dụng có thể chạy tối đa khoảng 4 luồng tính toán nặng cùng lúc mà không phải chia sẻ thời gian CPU với các luồng tính toán nặng khác. Nó vẫn có thể quản lý hàng trăm công việc đang chờ, nhưng không nên để tất cả cùng tranh CPU.

Công việc CPU-bound thường có đặc điểm:

- Thread runnable trong phần lớn thời gian xử lý.
- CPU time chiếm tỷ lệ lớn so với wall-clock time.
- Tăng số worker giúp tăng throughput ở giai đoạn đầu, sau đó lợi ích giảm dần.
- Khi vượt công suất CPU, độ trễ và thời gian chờ lập lịch tăng.
- Các tác vụ có thể cạnh tranh cache CPU, băng thông bộ nhớ và garbage collector.

Công việc I/O-bound có hành vi khác: thread thường chờ mạng, đĩa, database hoặc dịch vụ khác. Có thể cần nhiều công việc đồng thời hơn số CPU để che thời gian chờ. Vì vậy, không nên áp dụng một giới hạn thread giống nhau cho cả công việc CPU-bound và I/O-bound.

Một request thực tế có thể gồm cả hai loại. Ví dụ, API đọc dữ liệu từ database rồi tính toán báo cáo. Có thể tách giai đoạn I/O và giai đoạn tính toán thành hai nhóm executor có giới hạn riêng, tránh để các request đang chờ database chiếm hết worker dành cho CPU.

## 2. Xác định số CPU thực sự khả dụng

Điểm khởi đầu là số CPU mà JVM nhìn thấy:

```java
int availableCpus = Runtime.getRuntime().availableProcessors();
```

Giá trị này thường phản ánh số bộ xử lý logic mà JVM được phép sử dụng. Trong môi trường container, kết quả phụ thuộc vào phiên bản JVM và cách runtime nhận biết giới hạn CPU/cgroup. Một số cấu hình hoặc môi trường cũ có thể khiến JVM nhìn thấy số CPU của host thay vì quota được cấp cho container.

Không nên mặc định số CPU vật lý, số lõi vật lý và số CPU logic là một. Hyper-threading hoặc SMT có thể cung cấp nhiều CPU logic trên cùng lõi vật lý. Một workload có thể hưởng lợi từ các CPU logic đó, nhưng mức cải thiện phụ thuộc vào khả năng tận dụng pipeline, cache và băng thông bộ nhớ.

Hãy kiểm tra ba thông tin:

1. Số CPU JVM nhận biết qua `availableProcessors()`.
2. CPU quota hoặc giới hạn CPU của container/orchestrator.
3. CPU thực tế ứng dụng sử dụng và thời gian bị throttling trong lúc tải.

Nếu JVM nhận biết sai giới hạn, cần điều chỉnh cấu hình runtime hoặc JVM theo môi trường triển khai. Một số JVM cung cấp tùy chọn điều khiển số processor mà JVM sử dụng cho tính toán và ergonomics; hãy xác minh tùy chọn đó với phiên bản đang chạy thay vì đặt một giá trị cố định không dựa trên quota.

**Số CPU khả dụng là điểm khởi đầu để chọn parallelism, không phải bằng chứng rằng mọi workload sẽ đạt hiệu năng tốt nhất ở đúng con số đó.** Chi phí đồng bộ, GC, bộ nhớ và các tiến trình khác cùng dùng quota có thể khiến mức song song tối ưu thấp hơn.

## 3. Ước lượng nhu cầu CPU từ chi phí công việc

Có thể ước lượng số lõi CPU cần thiết bằng tốc độ công việc đến và CPU time trung bình trên mỗi công việc:

**CPU cores cần ≈ tasks/second × CPU seconds/task**

Ví dụ, dịch vụ nhận 500 tác vụ mỗi giây. Mỗi tác vụ tiêu tốn trung bình 0,004 CPU giây:

**500 × 0,004 = 2 CPU cores**

Nếu muốn giữ mức sử dụng mục tiêu ở 70% để còn chỗ cho GC, tác vụ nền và biến động traffic:

**vCPU lập kế hoạch ≈ 2 / 0,70 ≈ 2,86**

Có thể bắt đầu đánh giá trên cấu hình khoảng 3 vCPU. Đây là ước lượng công suất cho workload đã đo, không phải quy tắc cấp phát cứng. Nếu mỗi tác vụ có chi phí rất khác nhau, nên phân tích theo loại tác vụ hoặc phân phối CPU time thay vì chỉ dùng một giá trị trung bình.

Cũng cần phân biệt CPU time và wall-clock time:

- **CPU time:** thời gian CPU thực sự thực thi code của tác vụ.
- **Wall-clock time:** thời gian từ lúc bắt đầu đến lúc hoàn tất, bao gồm cả thời gian chờ lập lịch, lock, I/O và tài nguyên khác.

Với tác vụ CPU-bound thuần túy, CPU time và wall-clock time thường gần nhau khi chạy một mình. Khi nhiều tác vụ tranh CPU, wall-clock time có thể tăng mạnh trong khi CPU time cho cùng phép tính gần như không đổi.

## 4. Chọn mức song song ban đầu

Với công việc CPU-bound thuần túy, hãy bắt đầu với số worker gần số CPU khả dụng. Sau đó đo các cấu hình lân cận, chẳng hạn:

- max(1, P - 1) worker nếu cần chừa CPU cho tác vụ nền hoặc thành phần khác.
- P worker để tận dụng số CPU khả dụng.
- P + 1 worker để kiểm tra workload có hưởng lợi từ việc che các khoảng chờ ngắn hay không.
- Một mức cao hơn trong bài benchmark có kiểm soát để thấy rõ điểm bão hòa.

Ở đây P là số CPU hiệu dụng mà ứng dụng có thể dùng. Không nên coi 2P hoặc một tỷ lệ cố định khác là cấu hình mặc định. Khi tác vụ thuần CPU, tăng worker vượt quá số CPU thường làm các thread tranh nhau thời gian xử lý. Một số workload vẫn có thể hưởng lợi từ mức cao hơn do cache miss, GC hoặc thời gian chờ ngắn, nhưng cần số liệu chứng minh.

Nếu ứng dụng chạy nhiều nhóm công việc CPU-bound, cần tính ngân sách tổng. Ví dụ, hai executor mỗi executor có 8 worker không có nghĩa ứng dụng chỉ dùng 8 worker; tổng cộng có thể có 16 tác vụ tranh CPU. Hãy đặt giới hạn trên toàn tiến trình hoặc phân chia quota giữa các nhóm.

Nếu nhiều replica cùng chạy trên một node, giới hạn cần được tính ở cấp node/container scheduler. Mỗi replica tự chọn worker bằng số CPU nhìn thấy có thể gây oversubscription nếu các replica cùng chia sẻ một quota hoặc CPU host.

## 5. Giới hạn số worker và kích thước hàng đợi

Giới hạn số worker chỉ giới hạn số tác vụ đang chạy. Nó không tự giới hạn số tác vụ đang chờ.

Ví dụ, `Executors.newFixedThreadPool(n)` tạo pool với số worker cố định nhưng dùng hàng đợi không giới hạn. Khi tốc độ nhận việc cao hơn tốc độ xử lý, queue có thể tăng liên tục, giữ object, payload và các tham chiếu trong heap. CPU vẫn bận tối đa nhưng latency, memory và thời gian chờ tăng không giới hạn.

Với dịch vụ cần kiểm soát tải, nên xác định cả:

- **Worker limit:** số tác vụ CPU-bound chạy đồng thời.
- **Queue capacity:** số tác vụ được phép chờ.
- **Admission policy:** hành vi khi worker và queue đều đầy.
- **Deadline/timeout:** thời gian tối đa một tác vụ còn hữu ích để chờ hoặc xử lý.

Một queue quá nhỏ có thể từ chối công việc trong những đợt traffic ngắn. Một queue quá lớn giữ backlog lâu, tăng memory và có thể khiến công việc hết hạn trước khi được chạy. Dung lượng queue cần dựa trên ngân sách bộ nhớ và thời gian chờ được phép.

Ước lượng đơn giản cho queue:

**Queue memory ≈ queue size × bytes retained per task**

Nếu mỗi task giữ payload trung bình 64 KiB và queue chứa 1.000 task, payload đang chờ có thể chiếm khoảng 62,5 MiB, chưa tính object header, wrapper, closure và dữ liệu tham chiếu khác.

Có thể ước lượng thời gian chờ gần đúng khi queue FIFO và tốc độ xử lý tương đối ổn định:

**Queue wait ≈ tasks ahead / completion rate**

Đây chỉ là phép ước lượng. Nếu task có chi phí rất khác nhau, queue theo số lượng có thể không phản ánh đúng thời gian chờ; cần cân nhắc phân loại công việc hoặc giới hạn theo tổng chi phí ước lượng.

## 6. Dùng ThreadPoolExecutor với queue có giới hạn

Ví dụ dưới đây tạo một pool chuyên xử lý tác vụ CPU-bound với số worker cố định, queue hữu hạn và chính sách từ chối rõ ràng:

```java
int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

int queueCapacity = 200; // Ví dụ; cần chọn theo memory và deadline.

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Với cấu hình này:

- Tối đa `parallelism` worker chạy cùng lúc.
- Tối đa `queueCapacity` task chờ trong queue.
- Khi pool bận và queue đầy, `AbortPolicy` ném `RejectedExecutionException`.
- Caller có thể chuyển trạng thái quá tải thành phản hồi phù hợp, retry có backoff hoặc ghi nhận công việc để xử lý theo cơ chế khác.

Ví dụ gửi một task:

```java
try {
    Future<Result> future = cpuExecutor.submit(
            () -> calculate(input));
    handleResultLater(future);
} catch (RejectedExecutionException overloaded) {
    recordOverload();
    throw new ServiceOverloadedException(overloaded);
}
```

Trong ví dụ, `Result`, `calculate`, `handleResultLater`, `recordOverload` và `ServiceOverloadedException` là kiểu hoặc hàm do ứng dụng định nghĩa; các import Java được lược bỏ để tập trung vào cấu hình pool và cách xử lý từ chối.

Không nên bắt `RejectedExecutionException` rồi âm thầm bỏ task nếu nghiệp vụ cần bảo đảm xử lý. Từ chối cần được thể hiện thành kết quả có thể quan sát và xử lý ở tầng gọi.

Đối với pool sống cùng ứng dụng, hãy tạo pool ở tầng quản lý vòng đời service và đóng khi service shutdown. Không tạo một executor mới cho từng request vì việc đó làm mất tác dụng giới hạn tổng song song.

Khi shutdown một pool dùng cho batch hoặc ứng dụng:

```java
cpuExecutor.shutdown();

if (!cpuExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
    List<Runnable> notStarted = cpuExecutor.shutdownNow();
    recordTasksNotStarted(notStarted);
}
```

Các task chưa bắt đầu cần được xử lý theo hợp đồng nghiệp vụ: hủy, retry hoặc lưu lại. Nếu task đang giữ tài nguyên như buffer hay file, cơ chế cleanup phải bao phủ cả task bị trả về khi shutdown.

## 7. Chọn chính sách khi quá tải

Khi worker và queue đều đầy, hệ thống phải có hành vi xác định. Không có chính sách phù hợp cho mọi loại công việc.

| Chính sách | Hành vi | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Abort/reject | Từ chối ngay task mới | API tương tác cần phản hồi quá tải rõ ràng | Caller phải xử lý lỗi từ chối |
| Caller-runs | Thread gửi task tự thực thi | Có thể tạo backpressure ở producer | Request thread có thể bị chậm hoặc dùng CPU ngoài dự kiến |
| Blocking admission | Producer chờ đến khi có chỗ | Pipeline nội bộ cho phép chờ có giới hạn | Có thể giữ thread và làm lan truyền nghẽn |
| Drop có chủ đích | Bỏ công việc được phép mất | Metric, refresh hoặc công việc thay thế được | Phải ghi nhận số lượng và phạm vi bị bỏ |
| Durable queue | Lưu công việc để xử lý sau | Batch hoặc tác vụ cần độ bền | Cần giới hạn backlog, dung lượng lưu và thời hạn |

Với API đồng bộ, trả lỗi quá tải nhanh thường giúp tránh giữ request và tài nguyên trong thời gian dài. Với pipeline nội bộ, blocking admission có thể tạo backpressure nhưng cần timeout để producer không chờ vô hạn.

`CallerRunsPolicy` có thể làm giảm tốc độ submit vì thread gửi cũng phải thực thi task. Tuy nhiên, nếu thread gửi là event loop hoặc request thread có deadline ngắn, chính sách này có thể làm chậm nhiều request khác. Cần biết rõ thread nào sẽ chạy task khi bị quá tải.

Không nên dùng `DiscardPolicy` hoặc `DiscardOldestPolicy` cho công việc bắt buộc hoàn tất nếu không có cơ chế lưu lại, báo trạng thái hoặc cleanup task bị bỏ. Khi task giữ tài nguyên, việc bỏ task phải đi kèm giải phóng tài nguyên đúng ownership.

## 8. Chọn Executor phù hợp với loại công việc

### ThreadPoolExecutor

Phù hợp khi cần số worker cố định, queue có giới hạn, thread factory và rejection policy rõ ràng. Đây là lựa chọn dễ kiểm soát cho service xử lý tác vụ CPU-bound có dạng submit/complete.

### ForkJoinPool

Phù hợp với công việc có thể chia thành nhiều phần nhỏ độc lập rồi hợp nhất kết quả. Fork/join dùng work stealing: worker nhàn rỗi có thể lấy task từ hàng đợi của worker khác để cân bằng tải.

Ví dụ minh họa phép tính tổng theo chia để trị:

```java
final class SumTask extends RecursiveTask<Long> {
    private final long[] values;
    private final int start;
    private final int end;
    private final int threshold;

    SumTask(long[] values, int start, int end, int threshold) {
        this.values = values;
        this.start = start;
        this.end = end;
        this.threshold = threshold;
    }

    @Override
    protected Long compute() {
        if (end - start <= threshold) {
            long sum = 0;
            for (int i = start; i < end; i++) {
                sum += values[i];
            }
            return sum;
        }

        int middle = (start + end) >>> 1;
        SumTask left = new SumTask(values, start, middle, threshold);
        SumTask right = new SumTask(values, middle, end, threshold);

        left.fork();
        long rightResult = right.compute();
        return left.join() + rightResult;
    }
}

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

ForkJoinPool pool = new ForkJoinPool(parallelism);
try {
    long total = pool.invoke(
            new SumTask(values, 0, values.length, 10_000));
} finally {
    pool.shutdown();
}
```

Threshold quyết định khi nào dừng chia nhỏ và tính trực tiếp. Nếu task quá nhỏ, chi phí tạo task, lập lịch và join có thể lớn hơn phần tính toán. Nếu task quá lớn, worker có thể mất cân bằng vì một nhánh giữ phần lớn công việc. Cần đo threshold trên dữ liệu đại diện.

### Parallel Stream

Parallel Stream có thể thuận tiện cho phép biến đổi dữ liệu có thể chia nhỏ, nhưng thường sử dụng common ForkJoinPool. Việc gọi `parallel()` không tạo ra một giới hạn riêng cho từng request. Nhiều request cùng chạy parallel stream có thể tranh chấp common pool và gây khó kiểm soát tổng parallelism.

Không nên dùng parallel stream cho tác vụ có blocking I/O, side effect khó đồng bộ hoặc chi phí rất nhỏ mà không đo benchmark. Nếu ứng dụng cần giới hạn CPU rõ ràng theo service, hãy dùng executor có ngân sách riêng và tránh để nhiều pipeline không liên quan cùng tranh một common pool.

### Virtual threads

Virtual thread giúp quản lý số lượng lớn tác vụ chờ I/O với chi phí thấp hơn platform thread trong nhiều trường hợp. Chúng không làm tăng số CPU có sẵn. Với tác vụ CPU-bound, hàng nghìn virtual thread vẫn tranh cùng số CPU logic; cần giới hạn số phép tính nặng đang chạy bằng executor hoặc semaphore có giới hạn.

## 9. Tránh trộn CPU-bound và I/O-bound trong cùng pool

Giả sử một pool có 8 worker. Một số task thực hiện phép tính CPU-bound, trong khi một số task khác chờ database hoặc HTTP. Nếu các task I/O giữ worker trong lúc chờ, công việc CPU có thể không được chạy dù CPU còn nhàn. Ngược lại, nếu CPU task chiếm hết worker, các task I/O hoàn tất có thể không được xử lý kịp.

Một thiết kế thường dễ vận hành hơn là tách hai nhóm:

- **CPU executor:** worker gần số CPU hiệu dụng, queue hữu hạn, từ chối khi quá tải.
- **I/O executor hoặc cơ chế I/O bất đồng bộ:** concurrency dựa trên giới hạn kết nối, dịch vụ phụ thuộc, timeout và bộ nhớ.

Tách pool không làm tăng công suất phần cứng. Nó giúp phân bổ ngân sách và ngăn một loại công việc chiếm hết worker của loại khác. Cần tiếp tục giới hạn connection pool và downstream; mở rộng I/O concurrency quá mức có thể làm database hoặc dịch vụ khác quá tải.

## 10. Chia nhỏ công việc và tránh overhead

Tăng parallelism chỉ hữu ích khi mỗi task có đủ lượng tính toán để bù chi phí điều phối. Có ba trường hợp:

- **Task quá nhỏ:** chi phí enqueue, tạo object, đồng bộ và join có thể lớn hơn thời gian tính toán.
- **Task quá lớn:** ít task để phân phối, một worker có thể giữ phần lớn công việc trong khi worker khác nhàn rỗi.
- **Task không đồng đều:** số lượng phần tử bằng nhau chưa chắc tương ứng với CPU time bằng nhau.

Hãy chọn kích thước batch dựa trên thời gian tính toán thực tế, không chỉ số lượng record. Nếu dữ liệu có độ phức tạp khác nhau, cân nhắc chia theo ước lượng chi phí hoặc dùng work stealing để phân phối động.

Tránh tạo thread mới cho từng phần tử hoặc từng request. Tạo thread liên tục làm tăng stack memory, chi phí khởi tạo, context switching và khó kiểm soát số lượng tác vụ chạy cùng lúc. Dùng executor được quản lý theo vòng đời ứng dụng.

Ngoài CPU, các task song song có thể cùng cấp phát nhiều object hoặc buffer. Nếu tăng worker từ 4 lên 16, allocation đồng thời có thể tăng và gây áp lực heap/GC. Vì vậy, cần đo memory và allocation cùng với throughput CPU.

## 11. Theo dõi dấu hiệu oversubscription và bão hòa CPU

Oversubscription xảy ra khi có nhiều tác vụ runnable hơn khả năng CPU có thể phục vụ hiệu quả. Một số dấu hiệu:

- CPU usage đã ở gần quota hoặc giới hạn được cấp.
- Số runnable thread và thời gian chờ lập lịch tăng.
- Context switch tăng nhanh khi thêm worker.
- Throughput gần như không tăng nhưng p95/p99 latency tăng.
- CPU throttling tăng trong container.
- Queue depth và queue wait time tăng.
- GC pause hoặc allocation pressure tăng do nhiều task cùng hoạt động.
- Các service khác trên cùng node bị giảm hiệu năng vì tranh CPU.

Nên theo dõi những metric sau:

| Nhóm | Metric | Cách sử dụng |
|---|---|---|
| CPU | Process/container CPU usage, CPU quota, throttled time | Xác định mức sử dụng và giới hạn thực tế |
| Thread | Worker active, runnable, blocked, tổng thread | Phân biệt worker đang tính toán với worker đang chờ |
| Executor | Pool size, active count, queue depth, completed, rejected | Kiểm tra giới hạn và tình trạng backlog |
| Latency | Queue wait, task execution time, p50/p95/p99 | Tách thời gian chờ khỏi thời gian tính toán |
| JVM | Allocation rate, GC pause, heap occupancy | Phát hiện chi phí bộ nhớ phát sinh khi tăng song song |
| Hệ điều hành | Context switch, load/run queue, file/socket nếu liên quan | Tìm cạnh tranh tài nguyên ở cấp host/container |

CPU usage cao không nhất thiết là lỗi nếu throughput và latency vẫn đáp ứng mục tiêu. Ngược lại, CPU thấp nhưng queue tăng có thể chỉ ra lock contention, dependency chậm, pool khác bị nghẽn hoặc tác vụ không thực sự CPU-bound.

Hãy xem metric theo từng executor và từng loại task. Một con số CPU tổng của JVM không cho biết pool nào đang tạo áp lực hoặc task nào có chi phí tính toán cao.

## 12. Benchmark và chọn giới hạn bằng số liệu

Đừng chọn số worker chỉ dựa trên số lõi hoặc cảm giác. Hãy benchmark với dữ liệu, kích thước task và môi trường gần production.

Một quy trình thực hành:

1. Đo phiên bản chạy tuần tự để biết CPU time và throughput cơ sở.
2. Đo số CPU hiệu dụng và quota trong môi trường thực tế.
3. Chạy lần lượt các mức worker quanh P, ví dụ max(1, P - 1), P, P + 1 và một mức cao hơn để quan sát điểm bão hòa.
4. Giữ nguyên dữ liệu, thời gian warm-up, số lần lặp và điều kiện JVM giữa các lần đo.
5. Ghi throughput, CPU usage, p95/p99, queue wait, context switch, throttling, allocation và GC.
6. Chạy với queue hữu hạn và kiểm tra hành vi khi producer gửi nhanh hơn công suất xử lý.
7. Chạy bài soak đủ dài để xem thread, heap và queue có ổn định không.
8. Kiểm tra shutdown, từ chối task và xử lý công việc chưa bắt đầu.

Không chỉ đo tổng thời gian của một lần chạy. Cần tách thời gian warm-up JIT, thời gian xử lý ổn định và thời gian chờ queue. Khi so sánh các mức song song, dùng nhiều lần đo và xem phân phối kết quả để tránh kết luận từ một lần chạy bất thường.

Ví dụ bảng ghi kết quả benchmark khi P = 4:

| Worker | Throughput | p95 latency | CPU | Queue wait | Nhận xét |
|---:|---:|---:|---:|---:|---|
| 2 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Mức song song thấp |
| 4 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | So sánh với số CPU hiệu dụng |
| 5 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Kiểm tra thêm một worker |
| 8 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Quan sát oversubscription |

Đây là mẫu bảng cần điền bằng kết quả đo thật, không phải số liệu giả định. Chọn mức worker có throughput đáp ứng nhu cầu trong khi latency, CPU quota và bộ nhớ vẫn nằm trong ngân sách.

## 13. Ví dụ xử lý khi tải vượt công suất

Giả sử CPU executor có 4 worker và xử lý trung bình 100 tác vụ/giây mỗi worker. Công suất tổng xấp xỉ 400 tác vụ/giây. Producer gửi 600 tác vụ/giây trong một đợt kéo dài.

Nếu hệ thống nhận mọi task vào queue không giới hạn, backlog tăng khoảng 200 task mỗi giây. Sau 60 giây, queue có thể tăng thêm khoảng 12.000 task nếu công suất xử lý không đổi và không có task bị hủy hoặc từ chối.

Tăng worker từ 4 lên 12 không bảo đảm throughput tăng gấp ba, vì CPU chỉ có 4 đơn vị xử lý hiệu dụng. Trong trường hợp CPU đã bão hòa, worker bổ sung chủ yếu làm tăng tranh chấp và số task runnable.

Cách xử lý:

- Giữ worker trong giới hạn CPU đã kiểm chứng.
- Đặt queue capacity theo memory budget và thời gian chờ tối đa.
- Khi queue đầy, từ chối hoặc áp dụng backpressure có timeout.
- Nếu công việc có thể trì hoãn, ghi vào durable queue có giới hạn dung lượng và deadline.
- Nếu có thể bỏ qua, chỉ drop loại công việc được nghiệp vụ cho phép và ghi metric.
- Tối ưu thuật toán hoặc giảm chi phí mỗi task nếu nhu cầu dài hạn vượt công suất hiện tại.
- Mở rộng CPU hoặc replica khi có ngân sách hạ tầng và dependency đủ khả năng đáp ứng.

Nếu sau spike producer giảm xuống 300 task/giây, pool 4 worker vẫn có khoảng 100 task/giây công suất dư để xử lý backlog. Thời gian drain lý tưởng cho 12.000 task khoảng 120 giây, giả định mỗi worker giữ công suất như trước và không có thêm overhead. Thực tế có thể lâu hơn do task không đồng đều, GC, retry và thay đổi tải.

## 14. Checklist thiết kế giới hạn song song

- [ ] Xác định công việc thực sự CPU-bound bằng profiling hoặc CPU time.
- [ ] Đo số CPU JVM nhìn thấy và CPU quota thực tế của container.
- [ ] Chọn parallelism ban đầu quanh số CPU hiệu dụng rồi benchmark các mức lân cận.
- [ ] Tính tổng worker của mọi executor trong tiến trình và các replica trên cùng node.
- [ ] Dùng pool có số worker giới hạn và queue hữu hạn.
- [ ] Chọn rejection/backpressure policy phù hợp với nghiệp vụ.
- [ ] Tách CPU-bound và I/O-bound khi chúng có nhu cầu tài nguyên khác nhau.
- [ ] Không dựa vào common ForkJoinPool hoặc parallel stream nếu cần ngân sách riêng rõ ràng.
- [ ] Không coi virtual thread là cách tăng công suất CPU.
- [ ] Theo dõi CPU throttling, runnable threads, context switch, queue wait và p95/p99.
- [ ] Đo heap, allocation và GC khi tăng số worker.
- [ ] Có đường shutdown, từ chối, hủy và xử lý task chưa bắt đầu.
- [ ] Kiểm thử steady-state, spike, soak và recovery với dữ liệu đại diện.

Giới hạn song song cho công việc CPU-bound là cách phân phối công suất CPU có chủ đích. Khi số worker, queue và chính sách admission được thiết kế cùng nhau, ứng dụng có thể tận dụng CPU hiệu quả, giữ thời gian chờ trong giới hạn và tránh biến một đợt tăng tải thành tình trạng oversubscription kéo dài.

