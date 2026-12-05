# ForkJoinPool, parallel stream và cạnh tranh trên common pool

Java cung cấp `ForkJoinPool` để thực hiện các tác vụ có thể chia nhỏ thành nhiều phần độc lập rồi ghép kết quả. Pool dùng cơ chế work-stealing: mỗi worker xử lý task trong hàng đợi riêng và có thể lấy trộm task từ worker khác khi cần. Mô hình này phù hợp với nhiều workload CPU-bound như xử lý mảng, tính toán, biến đổi dữ liệu và các phép reduction có thể chia nhỏ.

Trong các ứng dụng Java thông dụng, `parallelStream()` và nhiều API bất đồng bộ của `CompletableFuture` sử dụng `ForkJoinPool.commonPool()` khi không được chỉ định executor riêng. Common pool là tài nguyên dùng chung trong toàn JVM. Một pipeline parallel stream chạy lâu, một callback CompletableFuture bị block hoặc một tác vụ thư viện khác có thể cạnh tranh worker và CPU với các tác vụ còn lại.

Vì vậy, hiểu ForkJoinPool không chỉ là chọn số worker. Cần biết task có thực sự chia nhỏ tốt không, có block hay không, common pool đang được những thành phần nào dùng chung, và khi nào cần tách workload sang executor riêng. Bài học này thuộc module **RUNTIME_RESOURCE_MANAGEMENT**, tập trung vào ngân sách thread, CPU, queue, timeout và giới hạn tải để tránh một nhóm tác vụ làm nghẽn toàn bộ runtime.

## 1. ForkJoinPool hoạt động như thế nào?

`ForkJoinPool` là một `ExecutorService` được tối ưu cho task có thể chia nhỏ theo kiểu fork/join. Thay vì có một queue trung tâm mà mọi worker cùng lấy task, pool duy trì work queue cho worker và cho phép worker khác lấy trộm task khi rảnh.

Mô hình cơ bản:

1. Một task lớn được chia thành các task con nhỏ hơn (fork).
2. Worker thực hiện một phần công việc và có thể đưa task con vào queue.
3. Worker khác đang rảnh có thể steal task để tiếp tục xử lý.
4. Các kết quả con được ghép lại (join) thành kết quả cuối.

Work-stealing giúp cân bằng tải khi thời gian xử lý mỗi nhánh khác nhau. Worker không phải chờ một queue trung tâm duy nhất; chúng có thể lấy công việc từ các worker khác.

### 1.1. Phù hợp với workload nào?

ForkJoinPool thường phù hợp khi:

- Công việc chủ yếu tiêu thụ CPU.
- Task có thể chia thành các phần độc lập.
- Chi phí chia task và ghép kết quả nhỏ hơn lợi ích của xử lý song song.
- Các nhánh có kích thước tương đối cân bằng hoặc có thể tiếp tục chia nhỏ.
- Task không giữ worker trong thời gian dài để chờ I/O hoặc dependency bên ngoài.

Ví dụ: tổng hợp một mảng lớn, biến đổi ảnh theo từng vùng, xử lý dữ liệu theo partition, tính toán thống kê hoặc reduction trên tập dữ liệu đủ lớn.

### 1.2. Không phù hợp với blocking work kéo dài

ForkJoinPool được thiết kế để tận dụng worker cho các task có thể tiếp tục chia nhỏ hoặc hoàn tất. Nếu worker bị chặn lâu trong HTTP call, JDBC, socket read, `Thread.sleep()` hoặc chờ semaphore, worker đó không còn xử lý task khác.

Nếu nhiều worker cùng block, task còn lại phải chờ dù CPU có thể đang rảnh. Đây là một dạng starvation do thiếu worker hữu dụng. Với I/O blocking kéo dài, nên dùng executor chuyên biệt có giới hạn phù hợp, API bất đồng bộ hoặc virtual thread tùy kiến trúc.

## 2. Work-stealing và cách chia task

Một worker ForkJoinPool thường lấy task của chính nó theo thứ tự phù hợp với chiến lược queue, trong khi worker khác steal từ đầu kia của queue. Chi tiết thứ tự phụ thuộc chế độ pool và implementation; ứng dụng nên dựa vào hợp đồng API thay vì giả định thứ tự thực thi.

Điểm quan trọng là task phải có thể chia nhỏ đủ tốt:

- Task quá lớn khiến một worker bận lâu, trong khi worker khác hết việc.
- Task quá nhỏ tạo overhead cho việc tạo task, enqueue, steal và join.
- Chia nhánh lệch có thể khiến một worker còn nhiều việc trong khi worker khác rảnh.
- Chia quá sâu có thể tạo nhiều task và tăng áp lực heap/queue.

### 2.1. Ví dụ RecursiveTask

Ví dụ sau tính tổng một phần của mảng. Nếu đoạn dữ liệu nhỏ hơn ngưỡng, task xử lý tuần tự; nếu lớn hơn, task chia thành hai nhánh:

~~~java
import java.util.concurrent.RecursiveTask;

final class SumTask extends RecursiveTask<Long> {
    private static final int THRESHOLD = 10_000;

    private final long[] values;
    private final int start;
    private final int end;

    SumTask(long[] values, int start, int end) {
        this.values = values;
        this.start = start;
        this.end = end;
    }

    @Override
    protected Long compute() {
        int length = end - start;
        if (length <= THRESHOLD) {
            long sum = 0;
            for (int i = start; i < end; i++) {
                sum += values[i];
            }
            return sum;
        }

        int middle = start + length / 2;
        SumTask left = new SumTask(values, start, middle);
        SumTask right = new SumTask(values, middle, end);

        right.fork();
        long leftResult = left.compute();
        long rightResult = right.join();
        return leftResult + rightResult;
    }
}
~~~

Mẫu thường gặp là fork một nhánh, thực hiện nhánh còn lại ngay trên worker hiện tại rồi join kết quả. Không nhất thiết fork cả hai nhánh; cách này giảm số lần đưa task vào queue.

Ngưỡng `THRESHOLD` phải được đo bằng benchmark trên dữ liệu đại diện. Ngưỡng quá nhỏ làm tăng overhead; ngưỡng quá lớn làm giảm khả năng cân bằng tải. Với dữ liệu có chi phí mỗi phần tử khác nhau, cần cân nhắc cách chia theo chi phí thay vì chỉ theo số phần tử.

### 2.2. Chạy task trên pool riêng

Có thể tạo một ForkJoinPool riêng cho workload CPU-bound cần cô lập:

~~~java
import java.util.concurrent.ForkJoinPool;

int parallelism = Math.max(
        1, Runtime.getRuntime().availableProcessors() - 1);

ForkJoinPool pool = new ForkJoinPool(parallelism);
try {
    long result = pool.invoke(new SumTask(values, 0, values.length));
    System.out.println(result);
} finally {
    pool.shutdown();
}
~~~

Pool riêng giúp kiểm soát parallelism và lifecycle cho nhóm task này. `shutdown()` ngừng nhận task mới và cho phép task đã submit hoàn tất; trong ứng dụng production cần có quy trình chờ kết thúc có timeout và xử lý task bị hủy nếu shutdown không hoàn tất.

Không tạo một ForkJoinPool mới cho mỗi request. Pool là tài nguyên dùng chung của component; hãy tạo một lần ở lifecycle phù hợp, tái sử dụng và đóng khi component dừng.

## 3. Parallelism không phải giới hạn tổng thread của JVM

Parallelism của ForkJoinPool là mục tiêu số worker xử lý song song. Nó không phải giới hạn số thread của toàn JVM và cũng không nhất thiết là trần cứng cho mọi thread phụ trợ.

Một ứng dụng có thể đồng thời có:

- Worker của common pool.
- Worker của các ForkJoinPool tự tạo.
- Worker của `ThreadPoolExecutor`.
- Thread của HTTP server, database driver, scheduler và message client.
- Thread nền của JVM, GC, JIT, telemetry và agent.

Vì vậy, tăng parallelism common pool có thể làm CPU contention và native thread pressure tăng, nhất là khi ứng dụng đã có nhiều pool khác.

Trong các triển khai OpenJDK/HotSpot phổ biến, parallelism mặc định của common pool thường gần bằng `max(1, availableProcessors() - 1)`. Giá trị thực tế phụ thuộc JDK, cấu hình JVM và môi trường container; hãy đọc `ForkJoinPool.commonPool().getParallelism()` thay vì suy ra từ số core của host.

Nếu JVM không nhận diện đúng CPU quota của container, `availableProcessors()` có thể không phản ánh số CPU mà container thực sự được phép dùng. Xác minh hành vi container-aware của JDK đang triển khai và đối chiếu CPU throttling.

## 4. Common pool là tài nguyên dùng chung toàn JVM

`ForkJoinPool.commonPool()` trả về pool dùng chung của tiến trình. Đây là pool mặc định được nhiều API trong JDK sử dụng cho các thao tác bất đồng bộ nếu ứng dụng không truyền executor riêng.

Những nguồn thường cạnh tranh common pool:

- `parallelStream()` và các pipeline Stream song song.
- `CompletableFuture.supplyAsync()`, `runAsync()` và các async stage không chỉ định executor, trong điều kiện common pool được dùng.
- Các tác vụ thư viện hoặc thành phần ứng dụng tự submit vào common pool.
- Một số hoạt động nội bộ của JDK tùy API và phiên bản.

Điều đó có nghĩa hai thành phần tưởng như độc lập có thể dùng chung worker. Ví dụ, một báo cáo chạy parallel stream CPU-bound có thể chiếm phần lớn worker trong lúc các `CompletableFuture` khác cần thực thi callback.

### 4.1. Common pool không thuộc lifecycle của một component

Common pool được JVM khởi tạo và chia sẻ toàn tiến trình. Một component không sở hữu nó và không nên gọi shutdown để đóng tài nguyên dùng chung. Nếu cần một pool có lifecycle riêng, hãy tạo ForkJoinPool hoặc ExecutorService riêng và quản lý shutdown rõ ràng.

Common pool không có API để một component yêu cầu độc quyền một phần worker. Cấu hình parallelism tác động đến pool dùng chung, nên thay đổi nó có thể ảnh hưởng các thư viện và thành phần khác trong cùng JVM.

### 4.2. Cấu hình common pool

Một số system property của HotSpot/OpenJDK có thể được đặt lúc khởi động JVM, ví dụ:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

Các property liên quan khác có thể gồm thread factory, exception handler và maximum spare workers. Tên property phổ biến:

- `java.util.concurrent.ForkJoinPool.common.parallelism`
- `java.util.concurrent.ForkJoinPool.common.threadFactory`
- `java.util.concurrent.ForkJoinPool.common.exceptionHandler`
- `java.util.concurrent.ForkJoinPool.common.maximumSpares`

Các property cần được đặt trước khi common pool được khởi tạo lần đầu. Giá trị hợp lệ và hành vi chi tiết cần kiểm tra theo JDK mục tiêu. Không chỉnh parallelism chỉ để làm một benchmark đơn lẻ nhanh hơn; phải kiểm tra tác động lên toàn bộ workload trong tiến trình.

## 5. Parallel stream sử dụng common pool như thế nào?

Parallel stream cho phép một pipeline Stream được chia thành các phần và xử lý song song. Trong các JDK OpenJDK thông dụng, các pipeline parallel stream thường dùng common ForkJoinPool. Tuy nhiên, API Stream không cung cấp tham số executor chuẩn để ứng dụng chọn pool cho từng pipeline; không nên phụ thuộc vào thủ thuật implementation để điều khiển pool.

Ví dụ:

~~~java
long total = values.parallelStream()
        .mapToLong(this::expensiveCpuCalculation)
        .sum();
~~~

Đoạn code phù hợp hơn khi:

- Tập dữ liệu đủ lớn để bù overhead chia task.
- Hàm xử lý độc lập giữa các phần tử.
- Hàm chủ yếu tiêu thụ CPU và không block lâu.
- Phép reduction có tính kết hợp (associative) và không phụ thuộc thứ tự ngoài yêu cầu.
- Dữ liệu nguồn có thể chia nhỏ hiệu quả.

### 5.1. Tránh side effect trên shared state

Không sửa một collection dùng chung từ các worker mà không có cơ chế đồng bộ phù hợp:

~~~java
List<Result> results = new ArrayList<>();
values.parallelStream().forEach(value -> {
    results.add(transform(value)); // Không an toàn thread.
});
~~~

Hãy dùng reduction/collector phù hợp:

~~~java
List<Result> results = values.parallelStream()
        .map(this::transform)
        .toList();
~~~

`toList()` yêu cầu JDK có API tương ứng (JDK 16 trở lên). Với JDK cũ hơn, dùng collector phù hợp như `collect(Collectors.toList())`. Kết quả và tính bất biến của list phụ thuộc API/collector được chọn.

Không dùng `synchronized` quanh toàn bộ phép thêm kết quả chỉ để làm code trên chạy đúng; điều đó có thể tuần tự hóa phần quan trọng và làm mất lợi ích song song.

### 5.2. Không phải pipeline nào cũng nên parallel

Parallel stream có overhead chia dữ liệu, tạo task, đồng bộ kết quả và ghép kết quả. Với tập dữ liệu nhỏ hoặc phép biến đổi rất nhẹ, stream tuần tự có thể nhanh hơn.

Các trường hợp cần thận trọng:

- Source khó chia nhỏ hoặc `Spliterator` có đặc tính chia không tốt.
- Mỗi phần tử thực hiện network/database I/O.
- Hàm xử lý dùng lock hoặc shared mutable state.
- Thứ tự kết quả có ý nghĩa và buộc phải giữ nhiều trạng thái.
- Tập dữ liệu quá nhỏ để bù overhead.
- Nhiều pipeline parallel chạy đồng thời và cạnh tranh cùng common pool.

Benchmark trên dữ liệu đại diện và đo cả throughput, latency, CPU, allocation, queue và pool metrics. Không kết luận chỉ từ thời gian chạy một lần trên máy phát triển.

## 6. CompletableFuture và common pool

Các phương thức async của `CompletableFuture` không nhận executor thường sử dụng common pool trong điều kiện thông thường. Ví dụ:

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> calculate());
~~~

Nếu không truyền executor, công việc có thể cạnh tranh với parallel stream và các tác vụ khác dùng common pool. Với tác vụ blocking hoặc workload cần quota riêng, hãy truyền executor.

Theo hợp đồng API của CompletableFuture, nếu common pool không hỗ trợ parallelism tối thiểu là 2, một số async method không có executor có thể tạo thread mới cho từng task thay vì dùng common pool. Vì vậy, đặt common parallelism quá thấp không phải cách an toàn để giảm thread; hãy xác minh hành vi của JDK mục tiêu và luôn truyền executor rõ ràng cho workload cần kiểm soát.

~~~java
ExecutorService ioExecutor = Executors.newFixedThreadPool(16);

CompletableFuture<Response> response =
        CompletableFuture.supplyAsync(
                () -> httpClientCall(),
                ioExecutor
        );
~~~

Trong production, không dùng `newFixedThreadPool()` mặc định nếu cần giới hạn backlog, vì queue của factory này không giới hạn. Hãy tạo `ThreadPoolExecutor` với bounded queue, timeout và rejection policy phù hợp. Ví dụ trên chỉ nhấn mạnh việc chỉ định executor; cần bổ sung lifecycle và giới hạn tải theo hệ thống thực tế.

Các stage không có hậu tố `Async` có thể chạy trên thread hoàn tất stage trước hoặc thread gọi tùy thời điểm. Không giả định mọi callback của CompletableFuture đều chạy trong common pool. Hãy phân biệt rõ stage async có executor và stage đồng bộ.

## 7. Common pool contention và starvation

Common pool contention xảy ra khi nhiều workload cùng cần worker hoặc CPU. Starvation xuất hiện khi worker bị giữ trong tác vụ chờ hoặc blocking, khiến task khác không có worker để chạy.

Một tình huống điển hình:

1. Một số request submit `CompletableFuture.supplyAsync()` để gọi dịch vụ ngoài.
2. Các tác vụ này block chờ response.
3. Cùng lúc, một báo cáo gọi `parallelStream()` để xử lý CPU.
4. Common pool có nhiều worker đang block; báo cáo và callback khác phải chờ.
5. Latency tăng dù CPU usage có thể không đạt 100%, vì worker bị giữ ở I/O.

Nếu CPU usage gần 100% và nhiều worker RUNNABLE, có thể là CPU contention. Nếu CPU thấp nhưng nhiều worker đang chờ socket, lock hoặc `Future.get()`, cần điều tra blocking/starvation.

### 7.1. Không block worker bằng dependency bên ngoài

Tránh gọi HTTP, JDBC hoặc chờ semaphore lâu trong task của common pool. Tách I/O sang executor riêng hoặc dùng API bất đồng bộ thực sự. Khi task I/O hoàn tất, chỉ chuyển phần tính toán CPU-bound sang pool phù hợp.

Không dùng `parallelStream()` để chạy hàng loạt truy vấn database. Cách đó có thể chiếm common pool, đồng thời mở nhiều connection hoặc cạnh tranh connection pool. Nếu cần xử lý nhiều bản ghi, hãy giới hạn concurrency ở tầng query/client và batch dữ liệu.

### 7.2. ManagedBlocker

Nếu một ForkJoinTask bắt buộc phải thực hiện thao tác blocking, `ForkJoinPool.ManagedBlocker` cho phép pool biết worker sắp block để có thể cân nhắc tạo worker bù (compensation).

Ví dụ minh họa với `BlockingQueue.take()`:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ForkJoinPool;

final class QueueTake<T> implements ForkJoinPool.ManagedBlocker {
    private final BlockingQueue<T> queue;
    private T value;

    QueueTake(BlockingQueue<T> queue) {
        this.queue = queue;
    }

    @Override
    public boolean isReleasable() {
        if (value != null) {
            return true;
        }
        value = queue.poll();
        return value != null;
    }

    @Override
    public boolean block() throws InterruptedException {
        if (value == null) {
            value = queue.take();
        }
        return true;
    }

    T value() {
        return value;
    }
}

static <T> T takeWithManagedBlock(BlockingQueue<T> queue)
        throws InterruptedException {
    QueueTake<T> blocker = new QueueTake<>(queue);
    ForkJoinPool.managedBlock(blocker);
    return blocker.value();
}
~~~

ManagedBlocker chỉ thông báo cho ForkJoinPool về thao tác chờ và cho phép pool cố gắng bù worker theo chính sách nội bộ. Nó không làm I/O nhanh hơn, không bảo đảm có thể tạo worker vô hạn và không thay thế timeout/cancellation. Nếu blocking là hoạt động chính của workload, hãy chọn executor hoặc mô hình concurrency phù hợp ngay từ đầu.

## 8. Cách cô lập workload

Hãy phân loại công việc trước khi chọn pool:

| Loại công việc | Executor phù hợp | Lý do |
|---|---|---|
| Tính toán CPU-bound có thể chia nhỏ | ForkJoinPool | Work-stealing cân bằng các task con |
| Parallel stream thông thường | Common pool theo implementation phổ biến | Dễ dùng, nhưng chia sẻ capacity toàn JVM |
| HTTP/JDBC blocking | Executor I/O riêng có giới hạn hoặc virtual thread có admission control | Không giữ worker common pool trong lúc chờ |
| Tác vụ nền có queue và SLA riêng | ThreadPoolExecutor bounded | Kiểm soát worker, queue, rejection |
| Tác vụ định kỳ | ScheduledExecutorService dùng chung theo component | Lifecycle và số worker rõ ràng |
| Công việc CPU cần cô lập với common pool | ForkJoinPool riêng | Có parallelism/lifecycle riêng |

Một ứng dụng có thể dùng nhiều executor, nhưng mỗi pool cần có owner, mục đích, maximum worker, queue capacity, timeout, rejection policy và metric riêng. Tạo quá nhiều pool nhỏ cũng gây phân mảnh capacity và tăng thread/native memory.

### 8.1. Tách CPU và I/O

Một pipeline có thể chia thành hai giai đoạn:

1. I/O executor lấy dữ liệu từ HTTP/database với giới hạn connection và timeout.
2. CPU executor xử lý dữ liệu đã lấy xong bằng ForkJoinPool hoặc executor CPU-bound.

Không giữ connection hoặc response body mở trong lúc chờ CPU queue lâu nếu có thể đọc/stream theo batch và giải phóng tài nguyên sớm. Khi chuyển dữ liệu giữa hai executor, giới hạn queue theo số phần tử và tổng byte để tránh chuyển nghẽn từ thread sang heap.

## 9. Common pool và nested parallelism

Nested parallelism xảy ra khi một parallel stream hoặc ForkJoinTask lại khởi chạy thêm một pipeline parallel khác. Nó không nhất thiết luôn tạo số thread bằng tích của hai parallelism, vì các task có thể dùng chung pool, nhưng vẫn có thể tạo nhiều task, tăng overhead và làm khó dự đoán latency.

Ví dụ cần tránh:

~~~java
orders.parallelStream()
        .forEach(order ->
                order.getLines().parallelStream()
                        .forEach(this::calculateLine));
~~~

Mỗi order lại tạo một pipeline song song cho lines. Workload có thể tạo nhiều task nhỏ và cạnh tranh trên common pool. Thay vào đó, chọn một cấp chia song song chính, hoặc chuyển sang task decomposition có ngưỡng rõ ràng.

Nếu một cấp có số phần tử rất khác nhau, hãy chia theo chi phí ước lượng thay vì lồng parallel stream một cách tự động.

## 10. Exception, cancellation và kết quả task

Task trong ForkJoinPool có thể hoàn tất bình thường, bị hủy hoặc kết thúc do exception. Với `ForkJoinTask.join()`, exception từ task con có thể được truyền lại cho caller dưới dạng runtime exception hoặc error phù hợp với loại lỗi.

Khi thiết kế task:

- Không nuốt exception rồi trả kết quả mặc định nếu caller cần biết thất bại.
- Đặt timeout ở tầng gọi nếu task có thể chờ dependency.
- Dùng cancellation khi kết quả không còn cần thiết, nhưng bảo đảm task kiểm tra trạng thái hoặc interrupt theo hợp đồng.
- Không giả định cancel luôn dừng được native call hoặc I/O đang block.
- Đóng resource trong finally hoặc try-with-resources dù task hoàn tất, lỗi hay bị hủy.

Một task bị cancel nhưng vẫn giữ socket, connection hoặc buffer có thể tiếp tục chiếm tài nguyên. Cancellation cần phối hợp với lifecycle của tài nguyên bên trong task.

## 11. Theo dõi ForkJoinPool

`ForkJoinPool` cung cấp các số liệu gần đúng hữu ích để quan sát tình trạng pool:

| API | Ý nghĩa |
|---|---|
| `getParallelism()` | Parallelism mục tiêu của pool |
| `getPoolSize()` | Số worker hiện tại của pool |
| `getActiveThreadCount()` | Ước lượng số worker đang hoạt động |
| `getRunningThreadCount()` | Ước lượng worker đang không bị block bởi join hoặc managed synchronization |
| `getQueuedTaskCount()` | Ước lượng task đang nằm trong queue của worker |
| `getQueuedSubmissionCount()` | Ước lượng submission bên ngoài đang chờ |
| `getStealCount()` | Tổng số task đã được steal, giá trị ước lượng |
| `isQuiescent()` | Pool có vẻ đang không có hoạt động hay không |

Các API này cung cấp estimate và có thể thay đổi ngay khi lấy mẫu. Không dùng một giá trị đơn lẻ như bằng chứng tuyệt đối về queue hoặc số worker thực sự bận.

Ví dụ:

~~~java
import java.util.concurrent.ForkJoinPool;

static void printPoolStats(ForkJoinPool pool) {
    System.out.printf(
            "parallelism=%d poolSize=%d active=%d running=%d " +
            "queuedTasks=%d queuedSubmissions=%d steals=%d quiescent=%s%n",
            pool.getParallelism(),
            pool.getPoolSize(),
            pool.getActiveThreadCount(),
            pool.getRunningThreadCount(),
            pool.getQueuedTaskCount(),
            pool.getQueuedSubmissionCount(),
            pool.getStealCount(),
            pool.isQuiescent()
    );
}
~~~

Với common pool:

~~~java
ForkJoinPool common = ForkJoinPool.commonPool();
printPoolStats(common);
~~~

### 11.1. Đọc metric theo xu hướng

Một số cách diễn giải:

- Queue submissions tăng liên tục: workload bên ngoài submit nhanh hơn pool xử lý.
- Queued tasks cao và active worker thấp: có thể worker bị block hoặc pool chưa có capacity.
- Active worker cao, CPU cao và queue tăng: có thể CPU-bound contention hoặc task granularity chưa phù hợp.
- Steal count tăng nhanh: work-stealing đang diễn ra; không tự động là vấn đề.
- Pool size lớn hơn parallelism: có thể có spare/compensation worker; cần xem blocking và giới hạn pool.
- Pool quiescent trong khi ứng dụng chậm: tác vụ có thể đang chờ ở executor khác, I/O hoặc dependency.

Luôn đối chiếu pool metrics với CPU usage, CPU throttling, thread dump, request latency, queue của executor khác và connection pool.

## 12. Chẩn đoán bằng thread dump và JFR

Thread dump giúp xem worker ForkJoinPool đang ở stack nào:

~~~bash
jcmd <pid> Thread.print -l
~~~

Tên worker thường có prefix như `ForkJoinPool.commonPool-worker-` hoặc tên pool riêng. Hãy tìm các stack lặp lại:

- `ForkJoinTask`/`ForkJoinPool` và method `join()` cho biết worker đang xử lý hoặc chờ task.
- `CompletableFuture` và `Signaller` có thể cho thấy chờ completion.
- Socket/JDBC client cho thấy blocking I/O.
- `LockSupport.park()` có thể là worker đang chờ task, synchronizer hoặc lock.
- Application method lặp lại ở RUNNABLE có thể là hotspot CPU.

JFR có thể bổ sung CPU sampling, thread park, monitor wait, socket I/O và execution profile tùy recording settings. Dùng cùng timestamp để đối chiếu với pool metrics.

Đừng kết luận pool bị nghẽn chỉ vì nhiều worker WAITING; worker nhàn rỗi thường park để chờ task. Cần xem queue, active/running count và stack trace cùng thời điểm.

## 13. Điều chỉnh parallelism và common pool

Trước khi điều chỉnh, xác định loại nghẽn:

| Triệu chứng | Khả năng | Hướng xử lý |
|---|---|---|
| CPU 100%, worker RUNNABLE nhiều | CPU-bound saturation | Tối ưu thuật toán/task granularity; giới hạn parallelism |
| CPU thấp, worker block ở I/O | Blocking chiếm worker | Tách I/O executor hoặc dùng API async/virtual thread |
| Queue tăng, active worker gần parallelism | Pool không xử lý kịp | Đo task duration, kiểm tra CPU quota và workload mix |
| Common pool bị nhiều thành phần dùng chung | Contention liên ứng dụng | Cô lập workload cần SLA bằng executor riêng |
| Steal nhiều nhưng throughput thấp | Task nhỏ, overhead hoặc mất cân bằng | Tăng ngưỡng chia task, tối ưu source/splitting |
| Worker chờ Future/lock lẫn nhau | Starvation/dependency | Thiết kế lại dependency, tránh blocking join trong cùng pool |
| Pool size/spares tăng khi tải I/O | Blocking/compensation | Kiểm tra ManagedBlocker, timeout và nguồn blocking |

Không tăng `common.parallelism` để chữa một task block. Tăng worker có thể tạo thêm thread nhưng không giải quyết dependency chậm; còn có thể tăng CPU contention, native memory và áp lực lên database/HTTP service.

Nếu common pool đang dùng chung cho workload có SLA khác nhau, giải pháp bền vững là tách workload và truyền executor tường minh cho các API hỗ trợ, thay vì cố tinh chỉnh một global pool cho mọi thành phần trong tiến trình.

## 14. Giới hạn tải và queue quanh ForkJoinPool

ForkJoinPool phù hợp để thực thi task chia nhỏ, nhưng không nên coi nó là admission-control queue bounded cho toàn bộ ứng dụng. Khi producer submit task nhanh hơn tốc độ xử lý, số task chờ và object liên quan có thể tăng.

Các cách kiểm soát:

- Giới hạn số request/tác vụ CPU nặng đang hoạt động.
- Dùng semaphore để giới hạn số batch đang được tính toán.
- Đặt queue bounded ở tầng nhận công việc trước khi submit vào pool.
- Từ chối hoặc trì hoãn producer khi capacity hết.
- Giới hạn kích thước dữ liệu và số task con được tạo.
- Không tạo task cho mỗi phần tử nếu có thể xử lý theo chunk.

Một semaphore có thể giới hạn số tác vụ lớn:

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

Semaphore permits = new Semaphore(4);

void submitLargeJob(Runnable job, Executor executor)
        throws InterruptedException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new RejectedExecutionException("Đã hết capacity");
    }
    AtomicBoolean released = new AtomicBoolean();
    Runnable guardedJob = () -> {
        try {
            job.run();
        } finally {
            if (released.compareAndSet(false, true)) {
                permits.release();
            }
        }
    };
    try {
        executor.execute(guardedJob);
    } catch (RuntimeException rejected) {
        if (released.compareAndSet(false, true)) {
            permits.release();
        }
        throw rejected;
    }
}
~~~

Ví dụ giới hạn số job đang chạy hoặc chờ được submit theo số permit. Cờ atomic bảo đảm permit chỉ được release một lần, kể cả khi executor thực thi task ngay trên thread gọi rồi task ném exception. Ví dụ giả định executor từ chối bằng exception (chẳng hạn ThreadPoolExecutor dùng AbortPolicy); nếu rejection policy âm thầm bỏ task, cần một cơ chế thông báo để trả permit. Trong hệ thống thực tế, cần quản lý interrupt, shutdown và timeout theo hợp đồng. Nếu executor có queue riêng, semaphore cần được đặt sao cho tổng job active + queued không vượt ngân sách.

## 15. Những lỗi thiết kế thường gặp

1. **Dùng common pool cho mọi tác vụ:** các workload không liên quan cạnh tranh worker và CPU.
2. **Chạy I/O blocking trong parallel stream:** worker common pool bị giữ trong lúc chờ dependency.
3. **Tăng parallelism để chữa blocking:** tạo thêm worker nhưng không loại bỏ điểm nghẽn.
4. **Tạo ForkJoinPool theo request:** làm tăng thread và native memory, đồng thời mất lợi ích tái sử dụng.
5. **Coi parallelism là trần thread toàn JVM:** bỏ qua pool khác, thread framework và worker bù.
6. **Dùng parallel stream cho dữ liệu nhỏ:** overhead có thể lớn hơn lợi ích.
7. **Chia task quá nhỏ:** tạo nhiều queue operation, steal và join.
8. **Chia task quá lớn:** worker bị mất cân bằng và một nhánh kéo dài.
9. **Dùng shared mutable state trong parallel stream:** race condition hoặc phải đồng bộ hóa quá mức.
10. **Lồng parallel stream nhiều tầng:** tăng task overhead và khó dự đoán latency.
11. **Dùng common pool như queue bounded:** backlog có thể làm heap tăng.
12. **Không quan sát pool metrics:** khó phân biệt CPU saturation với worker bị block.
13. **Đóng pool riêng quá sớm:** task còn chạy có thể bị interrupt hoặc không hoàn tất.
14. **Không đặt timeout/cancellation:** task giữ worker và resource lâu hơn cần thiết.

## 16. Quy trình chọn và vận hành ForkJoinPool

1. **Phân loại workload:** CPU-bound, blocking I/O, scheduled, event-driven hay batch.
2. **Đo CPU budget:** xác định CPU quota/container và các pool khác đang chạy.
3. **Kiểm tra khả năng chia nhỏ:** đo task size, splitting cost, imbalance và thời gian join.
4. **Chọn pool:** common pool cho parallel work đơn giản nếu chia sẻ capacity là chấp nhận được; pool riêng khi cần cô lập; I/O executor riêng cho blocking work.
5. **Đặt parallelism:** dựa trên CPU quota, benchmark và latency mục tiêu; không dùng số core host một cách máy móc.
6. **Giới hạn admission:** bounded queue/semaphore/rate limit ở tầng nhận công việc.
7. **Quản lý lifecycle:** pool riêng có owner, shutdown và timeout; không đóng common pool.
8. **Theo dõi metric:** parallelism, pool size, active/running, queue, steal, CPU, thread dump và request latency.
9. **Thử tải cạnh tranh:** chạy đồng thời parallel stream, CompletableFuture và workload nền để quan sát common pool contention.
10. **Xác minh thay đổi:** đo throughput, p95/p99 latency, CPU throttling, thread count, queue và heap sau mỗi thay đổi.

Khi thay đổi JDK hoặc container CPU limit, kiểm tra lại default parallelism và hành vi container-aware. Không giả định common pool có cùng số worker giữa các môi trường.

## 17. Checklist chẩn đoán common pool contention

- Đã xác định workload nào dùng `ForkJoinPool.commonPool()`.
- Đã phân biệt `parallelStream()` với `CompletableFuture` async có executor riêng.
- Đã kiểm tra common pool parallelism và pool metrics.
- Đã lấy thread dump/JFR tại thời điểm latency tăng.
- Đã phân biệt worker RUNNABLE CPU-bound với worker block ở I/O/lock/Future.
- Đã kiểm tra CPU quota và throttling của container.
- Đã kiểm tra task granularity, splitting và nested parallelism.
- Đã xác định queue/backlog và giới hạn admission.
- Đã tách blocking workload sang executor phù hợp khi cần.
- Đã kiểm tra timeout, cancellation và cleanup tài nguyên.
- Đã thử tải hỗn hợp để xác nhận các thành phần không còn làm nghẽn lẫn nhau.

## 18. Tiêu chí hoàn thành

Một ứng dụng sử dụng ForkJoinPool hiệu quả khi:

- Workload CPU-bound được chia nhỏ với ngưỡng hợp lý và phép ghép kết quả đúng.
- Blocking I/O kéo dài không chiếm common pool một cách thiếu kiểm soát.
- Nhóm tác vụ có SLA/capacity riêng được cô lập bằng executor phù hợp.
- Parallelism được đặt theo CPU budget thực tế của container.
- Common pool được xem là tài nguyên dùng chung toàn JVM, không bị component tự ý shutdown.
- Parallel stream không dựa vào thủ thuật implementation để chọn executor.
- Queue/admission được giới hạn để task backlog không làm heap tăng vô hạn.
- Có metric pool, thread dump/JFR và CPU metrics để chẩn đoán contention.
- Task có timeout/cancellation và giải phóng tài nguyên đúng lifecycle.
- Load test hỗn hợp xác nhận throughput và latency đạt mục tiêu khi nhiều thành phần dùng chung runtime.

ForkJoinPool và common pool giúp Java khai thác song song hiệu quả cho workload có thể chia nhỏ, nhưng hiệu quả phụ thuộc cách phân loại và cô lập tác vụ. Khi common pool được coi là một ngân sách dùng chung, task CPU-bound được chia hợp lý, blocking I/O có executor riêng và admission được giới hạn, ứng dụng sẽ tránh được tình trạng một pipeline parallel stream hoặc callback bất đồng bộ làm nghẽn các thành phần còn lại.
