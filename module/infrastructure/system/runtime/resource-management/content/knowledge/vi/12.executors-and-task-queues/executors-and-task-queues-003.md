# Giới hạn dung lượng hàng đợi và thời gian chờ nhận tác vụ

Executor tách việc tiếp nhận tác vụ khỏi thread thực thi. Khi tất cả worker đang bận, tác vụ mới thường được đưa vào hàng đợi để chờ. Nếu hàng đợi không có giới hạn, producer có thể gửi công việc nhanh hơn consumer xử lý; queue tăng dần, giữ thêm object và payload trong heap, làm thời gian chờ kéo dài và cuối cùng gây timeout hoặc cạn bộ nhớ.

Vì vậy, hàng đợi cần có **dung lượng hữu hạn và chính sách rõ ràng khi đầy**. Dung lượng phải phù hợp với ngân sách heap, tốc độ xử lý và mục tiêu latency. Thời gian chờ nhận tác vụ cũng cần được giới hạn: một công việc đã nằm trong queue quá lâu có thể không còn giá trị khi bắt đầu chạy. Thiết kế tốt kết hợp bounded queue, admission control, deadline, rejection/backpressure và metric để tải vượt năng lực được xử lý có kiểm soát.

## 1. Hàng đợi nằm ở đâu trong vòng đời tác vụ?

Một tác vụ thường đi qua các trạng thái:

```mermaid
flowchart TD
    A[Producer tạo task] --> B{Có worker rảnh?}
    B -->|Có| C[Worker thực thi]
    B -->|Không| D{Queue còn chỗ?}
    D -->|Có| E[Task chờ trong queue]
    E --> C
    D -->|Không| F[Rejection / backpressure]
    C --> G[Hoàn tất hoặc thất bại]
```

Queue hấp thụ chênh lệch ngắn hạn giữa tốc độ gửi và tốc độ xử lý. Nó không làm tăng năng lực xử lý bền vững của hệ thống. Nếu tốc độ đến trung bình cao hơn tốc độ hoàn tất trong thời gian dài, backlog sẽ tiếp tục tăng cho tới khi queue đầy.

Một queue không giới hạn chỉ trì hoãn thời điểm hệ thống biểu hiện quá tải. Trong thời gian chờ, mỗi task vẫn giữ đối tượng Runnable/Callable, closure, context, dữ liệu request và các object được task tham chiếu. Queue vì thế là một phần của ngân sách heap và concurrency.

## 2. Phân biệt queue capacity, worker count và concurrency

Ba giới hạn này kiểm soát các phần khác nhau:

| Tham số | Kiểm soát | Khi tăng quá mức |
|---|---|---|
| corePoolSize | Số worker nền duy trì theo cấu hình | Nhiều thread và stack hơn; có thể tăng cạnh tranh CPU |
| maximumPoolSize | Số worker tối đa mà executor có thể tạo | Có thể làm CPU, connection hoặc dependency quá tải |
| Queue capacity | Số task được phép chờ | Giữ nhiều object hơn và làm queue wait dài hơn |

Với ThreadPoolExecutor, thứ tự xử lý execute() quan trọng:

1. Nếu số worker hiện tại nhỏ hơn corePoolSize, executor thường tạo worker mới để chạy task.
2. Khi đã đạt core size, executor thử đưa task vào queue.
3. Nếu queue không nhận được task, executor có thể tạo thêm worker cho tới maximumPoolSize.
4. Nếu không thể tạo thêm worker hoặc queue vẫn từ chối, task bị reject theo RejectedExecutionHandler.

Do đó, với queue không giới hạn như new LinkedBlockingQueue<>(), bước enqueue gần như luôn thành công. Executor thường không cần tăng worker vượt corePoolSize; maximumPoolSize vì vậy hầu như không có tác dụng. Queue hữu hạn làm cho giới hạn worker tối đa và rejection có ý nghĩa thực tế.

## 3. Các loại queue thường dùng

| Queue | Dung lượng | Đặc điểm | Trường hợp cân nhắc |
|---|---|---|---|
| ArrayBlockingQueue | Cố định khi tạo | Mảng vòng, capacity rõ ràng, có tùy chọn fairness | Muốn giới hạn bộ nhớ và số task chờ dự đoán được |
| LinkedBlockingQueue(capacity) | Hữu hạn nếu truyền capacity | Node liên kết, có thể tăng tới capacity | Queue cần bounded capacity và thao tác enqueue/dequeue linh hoạt |
| LinkedBlockingQueue() | Gần như không giới hạn (Integer.MAX_VALUE) | Dễ tích lũy backlog lớn | Tránh dùng mặc định cho workload có thể tăng tải không kiểm soát |
| SynchronousQueue | Không lưu task | Handoff trực tiếp giữa producer và worker | Muốn chuyển giao ngay hoặc tăng worker trong giới hạn |
| PriorityBlockingQueue | Không giới hạn theo mặc định | Lấy task theo thứ tự ưu tiên, không bảo đảm FIFO | Chỉ dùng khi có chính sách ưu tiên và cơ chế giới hạn riêng |
| DelayQueue | Không giới hạn theo mặc định | Task chỉ sẵn sàng sau thời điểm delay | Lịch tác vụ trì hoãn; cần quản lý số lượng phần tử |

### 3.1. ArrayBlockingQueue

ArrayBlockingQueue có capacity cố định. Khi queue đầy, offer() trả về false, còn put() chờ cho tới khi có chỗ hoặc thread bị interrupt. ThreadPoolExecutor dùng thao tác enqueue không chặn trong thuật toán execute(), vì vậy queue đầy thường dẫn tới tăng worker (nếu còn dưới maximum) hoặc rejection.

```java
BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(200);
```

Ưu điểm là capacity rõ ràng và không tạo node cho mỗi phần tử như linked queue. Nhược điểm là kích thước cố định và một số thao tác cạnh tranh trên cấu trúc queue có thể trở thành điểm nóng. Fairness có thể thay đổi thứ tự đánh thức producer/consumer và throughput; chỉ bật khi có yêu cầu công bằng cụ thể.

### 3.2. LinkedBlockingQueue có giới hạn

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<>(200);
```

Truyền capacity rõ ràng để tránh queue tăng không kiểm soát. Nếu dùng constructor mặc định, capacity rất lớn và không nên xem đó là giới hạn vận hành hữu ích. Linked queue có chi phí node và tham chiếu bổ sung cho mỗi task; tính dung lượng heap phải tính cả phần overhead này.

### 3.3. SynchronousQueue

SynchronousQueue không giữ task chờ trong một vùng lưu trữ thông thường. Producer phải handoff task trực tiếp cho consumer; nếu không có worker nhận, enqueue không thành công và executor có thể tạo worker thêm tới maximum size.

```java
BlockingQueue<Runnable> queue = new SynchronousQueue<>();
```

Queue kiểu này phù hợp khi muốn hạn chế backlog và ưu tiên chuyển giao ngay. Nó có thể làm executor tạo nhiều worker hơn khi burst; do đó maximumPoolSize và rejection policy phải được đặt cẩn thận. SynchronousQueue không tự giới hạn tổng số task đang chạy nếu producer được phép tạo worker không giới hạn.

## 4. Chọn capacity theo latency và bộ nhớ

Không nên chọn queue capacity chỉ dựa trên một con số tròn hoặc kích thước mặc định. Cần tính ít nhất hai giới hạn: thời gian chờ chấp nhận được và bộ nhớ có thể dành cho task đang chờ.

### 4.1. Giới hạn theo thời gian chờ

Giả sử có c worker, thời gian xử lý trung bình một task là S giây và các worker hoạt động tương đối đồng đều. Năng lực xử lý tổng gần đúng:

\[
\mu \approx \frac{c}{S}
\]

Trong đó \(\mu\) có đơn vị task/giây. Nếu mục tiêu queue wait tối đa là \(W_q\), một ước lượng đơn giản cho số task có thể xếp trước một task mới là:

\[
Q_{latency} \approx \mu \times W_q
\]

Đây chỉ là ước lượng ban đầu. Thời gian xử lý có thể phân bố lệch, task có thể chạy song song không đều, queue thường FIFO và task dài phía trước có thể làm task ngắn phía sau chờ lâu. Hãy xác nhận bằng latency thực tế và phân bố service time.

**Ví dụ:** 4 worker, thời gian xử lý trung bình 40 ms/task:

\[
\mu \approx \frac{4}{0.04} = 100\ \text{task/s}
\]

Nếu ngân sách queue wait là 0,5 giây:

\[
Q_{latency} \approx 100 \times 0.5 = 50\ \text{task}
\]

Capacity khoảng 50 task là điểm bắt đầu để thử nghiệm, không phải bảo đảm mọi task sẽ chờ dưới 500 ms. Khi tải burst, task service time biến động hoặc có head-of-line blocking, queue wait có thể dài hơn.

### 4.2. Giới hạn theo bộ nhớ

Mỗi task trong queue có thể giữ nhiều dữ liệu: object task, closure, request context, payload, kết quả query và các tham chiếu khác. Đo retained heap thực tế của task đại diện để ước lượng:

\[
Q_{memory} \leq \frac{M_{queue\ budget}}{M_{task}}
\]

Trong đó \(M_{queue\ budget}\) là phần heap tối đa dành cho task đang chờ và \(M_{task}\) là retained memory trung bình hoặc giá trị bảo thủ cho một task.

Ví dụ, nếu ngân sách queue là 64 MiB và mỗi task giữ trung bình 256 KiB:

\[
Q_{memory} \leq \frac{64\ \text{MiB}}{0.25\ \text{MiB}} = 256
\]

Nếu kích thước task dao động lớn, không dùng trung bình đơn thuần. Hãy đo p95/p99 hoặc giới hạn payload tối đa; nếu cần, dùng admission theo tổng byte/weight thay vì chỉ đếm số task.

### 4.3. Chọn giới hạn nhỏ hơn

Capacity thực tế nên tuân theo giới hạn chặt hơn:

\[
Q_{max} \leq \min(Q_{latency}, Q_{memory}, Q_{operational})
\]

Q_operational là giới hạn bổ sung do nghiệp vụ, dependency hoặc chính sách vận hành đặt ra. Ví dụ, database chỉ chịu được một backlog nhỏ hoặc task chỉ có giá trị trong vài giây.

Queue capacity lớn không làm tăng throughput bền vững. Nó chỉ cho phép hệ thống giữ nhiều công việc hơn trước khi từ chối; đổi lại, thời gian chờ và lượng heap bị giữ tăng lên.

## 5. Queue chỉ hấp thụ burst ngắn, không sửa được quá tải kéo dài

Gọi \(\lambda\) là tốc độ task đến và \(\mu\) là tốc độ task hoàn tất. Nếu trong thời gian dài:

- \(\lambda < \mu\): hệ thống có khả năng xử lý backlog và queue có thể trở về mức thấp.
- \(\lambda \approx \mu\): queue dễ nhạy với biến động và thời gian chờ có thể tăng nhanh.
- \(\lambda > \mu\): backlog tăng cho tới khi tải giảm, có thêm năng lực hoặc queue đầy.

Với một burst có tốc độ đến \(\lambda_{peak}\) lớn hơn \(\mu\) trong thời gian T, backlog tăng gần đúng:

\[
\Delta Q \approx (\lambda_{peak} - \mu) \times T
\]

Ví dụ, producer gửi 180 task/s trong 10 giây, executor hoàn tất 120 task/s:

\[
\Delta Q \approx (180 - 120) \times 10 = 600\ \text{task}
\]

Nếu queue capacity chỉ là 200, phần backlog vượt sức chứa sẽ phải bị chặn, reject hoặc xử lý theo chính sách khác. Trong hệ thống thật, arrival/service rate biến động nên cần load test burst.

Nếu tốc độ đến luôn lớn hơn tốc độ hoàn tất, tăng queue từ 200 lên 2.000 chỉ kéo dài thời gian trước khi đầy. Cần giảm tải, tăng năng lực xử lý an toàn, giới hạn producer hoặc áp dụng backpressure.

## 6. Cấu hình ThreadPoolExecutor với bounded queue

Ví dụ cấu hình một pool xử lý tác vụ I/O có giới hạn:

```java
int coreThreads = 8;
int maxThreads = 16;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        coreThreads,
        maxThreads,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Ý nghĩa:

- Duy trì tối thiểu theo coreThreads khi cần theo chính sách pool.
- Có thể tăng worker tới maxThreads khi queue không nhận task.
- Task chờ tối đa 200 vị trí.
- Khi hết cả chỗ queue lẫn worker capacity, AbortPolicy ném RejectedExecutionException.

Các con số chỉ minh họa. Sizing phải dựa trên CPU, thời gian chờ I/O, giới hạn dependency, native stack memory và latency mục tiêu.

### 6.1. Vì sao cần rejection policy?

Khi queue đầy và không thể tạo thêm worker, executor phải có hành vi xác định. Rejection là tín hiệu admission control: hệ thống đã đạt giới hạn nhận công việc.

| Policy | Hành vi | Rủi ro/cách dùng |
|---|---|---|
| AbortPolicy | Ném RejectedExecutionException | Rõ ràng; caller cần chuyển thành phản hồi/lỗi phù hợp |
| CallerRunsPolicy | Thread gọi execute() tự chạy task | Tạo backpressure tự nhiên nhưng có thể làm chậm request thread hoặc event loop |
| DiscardPolicy | Bỏ task mới mà không báo lỗi | Dễ mất công việc âm thầm; chỉ dùng khi drop được cho phép và có metric |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Có thể bỏ công việc cũ quan trọng; cần hiểu thứ tự và semantics |

Không có policy tốt cho mọi workload. Với task nghiệp vụ không được mất, thường cần rejection rõ ràng, retry có giới hạn hoặc lưu bền vững. Không retry vô hạn ngay khi queue đầy vì retry có thể làm tải tăng thêm.

### 6.2. CallerRunsPolicy và giới hạn ngữ cảnh caller

CallerRunsPolicy có thể làm producer chậm lại vì caller phải tự thực thi task. Tuy nhiên, nếu caller là servlet request thread, event loop, scheduler hoặc thread giữ lock quan trọng, việc chạy task đồng bộ có thể gây nghẽn lan truyền hoặc deadlock. Chỉ dùng khi caller được phép thực thi công việc đó và thời gian chạy phù hợp.

## 7. Giới hạn thời gian chờ nhận tác vụ

“Thời gian chờ” có nhiều nghĩa; cần đặt tên và metric riêng để tránh nhầm:

| Khoảng thời gian | Bắt đầu/kết thúc | Cần giới hạn vì |
|---|---|---|
| Admission wait | Caller bắt đầu xin slot tới khi được nhận hoặc bị từ chối | Không để producer chờ vô hạn khi hệ thống bão hòa |
| Queue wait | Task được enqueue tới khi worker bắt đầu chạy | Task cũ không nên chiếm chỗ khi deadline đã hết |
| Execution time | Worker bắt đầu tới khi task hoàn tất | Giới hạn tác vụ chạy quá lâu hoặc treo |
| End-to-end deadline | Request/task được tiếp nhận tới khi kết quả cần có | Đảm bảo công việc không vượt mục tiêu nghiệp vụ |

ThreadPoolExecutor.execute() không cung cấp tham số timeout để chờ queue có chỗ. Thuật toán enqueue của executor dùng thao tác không chặn; nếu queue từ chối và không còn worker capacity, task bị reject. Nếu cần caller chờ admission trong một khoảng thời gian, phải thiết kế lớp admission control riêng, ví dụ semaphore hoặc cơ chế submit có timeout, đồng thời bảo đảm giới hạn tổng in-flight.

### 7.1. Đặt deadline khi task được tạo

Một task nên mang deadline tuyệt đối hoặc thời điểm hết hạn được tính từ đồng hồ monotonic (System.nanoTime()), thay vì chỉ lưu timeout tương đối rồi cộng dồn qua nhiều giai đoạn.

```java
record Deadline(long expiresAtNanos) {
    static Deadline after(Duration duration) {
        return new Deadline(System.nanoTime() + duration.toNanos());
    }

    long remainingNanos() {
        return expiresAtNanos - System.nanoTime();
    }

    boolean expired() {
        return remainingNanos() <= 0;
    }
}
```

Worker kiểm tra deadline trước khi bắt đầu công việc:

```java
void runTask(Deadline deadline, Job job) {
    if (deadline.expired()) {
        recordExpiredBeforeStart();
        return;
    }
    job.execute(deadline);
}
```

Nếu task đã hết hạn trong queue, bỏ qua thực thi có thể tiết kiệm CPU và dependency. Tuy nhiên, chỉ bỏ qua khi semantics nghiệp vụ cho phép; với task cần bảo đảm thực hiện, phải chuyển sang lưu bền vững hoặc cơ chế xử lý khác.

### 7.2. Queue wait timeout và admission timeout không giống nhau

Admission timeout giới hạn thời gian caller chờ được nhận task. Queue wait timeout giới hạn thời gian task đã được nhận nhưng chưa được worker chạy. Một task có thể được enqueue ngay rồi nằm chờ quá lâu; admission thành công không có nghĩa deadline còn hợp lệ.

Khi queue wait vượt ngưỡng, hệ thống có thể:

- Từ chối ngay từ đầu nếu dự báo deadline không còn đủ.
- Hủy task đã hết hạn nếu có thể loại khỏi queue an toàn.
- Cho worker kiểm tra deadline và bỏ task trước khi chạy.
- Ghi nhận task expired để điều tra backlog và chất lượng dịch vụ.

### 7.3. Timeout không tự dừng task đang chạy

Future.get(timeout, unit) chỉ giới hạn thời gian caller chờ kết quả. Khi timeout, task không tự động dừng. Future.cancel(true) gửi yêu cầu interrupt; task phải phản hồi interruption và các thao tác I/O phải có timeout riêng. Không được giả định interrupt có thể dừng một native call hoặc thư viện không hợp tác.

Với task đang chạy, deadline cần được kiểm tra giữa các bước và truyền xuống dependency. Với task còn trong queue, cancellation nên loại task khỏi queue khi có thể để giải phóng capacity và object graph.

## 8. Admission control bằng Semaphore

Một cách giới hạn tổng số task đang chạy cộng đang chờ là dùng semaphore. Permit được lấy trước khi submit và trả lại khi task hoàn tất hoặc bị từ chối. Ví dụ đơn giản:

```java
final class BoundedSubmitter {
    private final ThreadPoolExecutor executor;
    private final Semaphore permits;

    BoundedSubmitter(ThreadPoolExecutor executor, int maxInFlight) {
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    boolean submit(Runnable work, Duration admissionTimeout)
            throws InterruptedException {
        if (!permits.tryAcquire(
                admissionTimeout.toNanos(), TimeUnit.NANOSECONDS)) {
            return false;
        }

        try {
            executor.execute(() -> {
                try {
                    work.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            permits.release();
            return false;
        }
    }
}
```

Trong ví dụ, permit đại diện cho một slot in-flight gồm cả task đang chạy và task đang chờ. Nếu executor reject, permit được trả lại; nếu task chạy, finally trả permit khi hoàn tất. maxInFlight nên được phối hợp với worker count và queue capacity để tránh hai giới hạn mâu thuẫn.

Mẫu minh họa giả định executor dùng AbortPolicy hoặc rejection handler luôn báo reject bằng RejectedExecutionException. Không ghép nguyên trạng với DiscardPolicy/DiscardOldestPolicy: handler có thể bỏ task mà không ném exception, khiến submitter tưởng task đã được nhận và permit không được trả đúng lúc. CallerRunsPolicy cũng cần xử lý riêng khi executor đã shutdown, vì policy này có thể không chạy task trong trạng thái đó.

Đây là mẫu minh họa cho Runnable không trả kết quả. Với submit() trả Future, cancellation trước khi task bắt đầu phải bảo đảm permit được trả đúng một lần. Task bị lấy khỏi queue bởi shutdownNow() cũng sẽ không chạy finally của wrapper; lifecycle shutdown phải nhận diện các task chưa chạy và trả permit tương ứng. Trong production, nên dùng wrapper có thao tác release idempotent được bảo vệ nguyên tử hoặc abstraction admission có quản lý đầy đủ các trạng thái accepted, started, completed, cancelled và rejected. Không giải phóng permit hai lần và không để task bị hủy trong queue giữ slot vô thời hạn.

### 8.1. Chờ permit có giới hạn

tryAcquire(timeout, unit) cho phép caller chờ slot trong khoảng thời gian hữu hạn. Nếu hết thời gian, caller nhận kết quả từ chối thay vì chờ vô hạn. Tuy nhiên, không nên chặn event loop hoặc thread điều phối nhạy latency bằng thao tác chờ permit; hãy dùng phản hồi không chặn hoặc admission phù hợp với kiến trúc.

## 9. Backpressure và hành vi khi queue đầy

Backpressure làm chậm producer khi consumer không theo kịp. Nó có thể được triển khai ở nhiều tầng:

- Caller chờ một slot trong thời gian giới hạn.
- Producer giảm tốc độ phát message hoặc tạm dừng polling.
- API trả 429, 503 hoặc lỗi domain phù hợp để client retry có jitter/backoff.
- Consumer điều chỉnh số message được nhận cùng lúc.
- Hệ thống lưu bền vững công việc cần xử lý sau thay vì giữ tất cả trong heap.
- Batch được chia nhỏ hoặc giới hạn số task được tạo mỗi lượt.

Backpressure cần được lan truyền có chủ đích. Nếu một service reject nhưng upstream tự retry ngay lập tức, hệ thống có thể tạo vòng lặp quá tải. Retry cần có deadline, giới hạn số lần, exponential backoff và jitter; không retry các lỗi không thể phục hồi.

### 9.1. Không dùng queue để che giấu dependency chậm

Nếu database xử lý 100 query/s nhưng ứng dụng gửi 300 query/s, tăng queue chỉ làm nhiều query chờ lâu hơn. Cần giới hạn concurrency tới database, điều chỉnh producer, tối ưu query hoặc mở rộng dependency. Queue không thể tăng tốc database.

### 9.2. Tách queue theo loại công việc

Không nên để tác vụ dài hoặc ít quan trọng chiếm hết queue của tác vụ tương tác nhạy latency. Có thể tách executor/queue theo workload:

- Request tương tác cần phản hồi nhanh.
- Batch hoặc báo cáo chạy nền.
- Tác vụ retry hoặc maintenance.
- Tác vụ gọi dependency có giới hạn connection riêng.

Mỗi pool cần ngân sách thread, queue và dependency riêng; tổng các pool vẫn phải nằm trong CPU, memory và PID budget của process/container.

## 10. Hủy task và giải phóng queue

Task bị hủy khi còn trong queue vẫn có thể giữ object graph cho tới khi được loại bỏ. Với ThreadPoolExecutor, có thể gọi remove(Runnable) nếu giữ được đúng object đã enqueue, hoặc gọi purge() để loại các Future đã bị cancel khỏi queue.

Các điểm cần thiết kế:

- Giữ handle task/Future để có thể hủy công việc cụ thể.
- Khi cancel task chưa chạy, loại nó khỏi queue nếu semantics và API cho phép.
- Khi task đang chạy, yêu cầu interrupt và để task cleanup trong finally.
- Ghi nhận số task bị cancel, expired và thời gian chúng nằm trong queue.
- Không xóa task đang chạy hoặc task quan trọng mà không cập nhật trạng thái nghiệp vụ.

Với ScheduledThreadPoolExecutor, có chính sách riêng như setRemoveOnCancelPolicy(true) để loại task định kỳ/đã hủy khỏi queue. Không nhầm tùy chọn này với ThreadPoolExecutor, vốn cần cơ chế remove/purge phù hợp.

## 11. Shutdown và drain queue

Shutdown graceful cần ngừng nhận task mới, cho task đã nhận hoàn tất trong deadline, rồi mới đóng dependency mà task sử dụng:

1. Ngừng admission hoặc đánh dấu service không còn nhận công việc.
2. Gọi executor.shutdown() để từ chối task mới và cho task đã nhận tiếp tục.
3. Chờ awaitTermination() trong thời gian giới hạn.
4. Nếu hết deadline, gọi shutdownNow() để yêu cầu hủy task đang chạy và lấy các task chưa bắt đầu.
5. Xử lý các task chưa chạy theo chính sách nghiệp vụ: lưu lại, requeue hoặc đánh dấu thất bại.
6. Chỉ đóng database client, socket, buffer hoặc tài nguyên dùng chung sau khi worker không còn sử dụng chúng.

shutdownNow() không bảo đảm task đang chạy dừng ngay. Worker cần phản hồi interruption và có timeout cho I/O. Với task chưa bắt đầu được trả về từ shutdownNow(), ứng dụng phải quyết định rõ có lưu lại hay bỏ; không để chúng mất trạng thái nghiệp vụ.

## 12. Metrics cần theo dõi

Theo dõi queue và executor cùng service latency để phát hiện saturation trước khi memory cạn:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Queue size/depth | Số task đang chờ | Tăng liên tục hoặc thường xuyên sát capacity |
| Remaining capacity | Số slot còn lại | Thường xuyên bằng 0 |
| Active worker count | Số worker đang thực thi | Luôn bằng maximum trong thời gian dài |
| Pool size / largest pool size | Số thread hiện tại/cao nhất | Tăng bất thường hoặc chạm giới hạn |
| Completed task count | Số task đã hoàn tất | Không tăng tương ứng với tốc độ submit |
| Rejected task count | Số task bị từ chối | Tăng đột biến hoặc kéo dài |
| Queue wait p50/p95/p99 | Thời gian từ enqueue tới start | Vượt deadline/SLO |
| Task execution duration | Thời gian worker thực thi | Tăng do code hoặc dependency chậm |
| Expired/cancelled count | Task hết hạn hoặc bị hủy | Nhiều task hết hạn trước khi chạy |
| Heap/RSS | Bộ nhớ process | Tăng cùng queue depth |
| CPU/throttling | Năng lực thực thi thực tế | CPU bão hòa hoặc quota bị throttling |

Queue size thấp không luôn có nghĩa hệ thống khỏe: queue có thể được drain nhanh bằng cách reject nhiều task. Cần đọc cùng rejection rate và throughput. Tương tự, active worker count thấp có thể do task đang chờ I/O hoặc executor chưa được cấp đủ worker; hãy xem task duration và dependency latency.

## 13. Ví dụ tính và chọn queue capacity

Giả sử một service có 6 worker xử lý tác vụ I/O, thời gian xử lý trung bình 50 ms/task, queue wait budget 400 ms, mỗi task giữ khoảng 128 KiB retained heap và ngân sách heap tối đa dành cho queue là 32 MiB.

Năng lực xử lý trung bình ước lượng:

\[
\mu \approx \frac{6}{0.05} = 120\ \text{task/s}
\]

Giới hạn theo latency:

\[
Q_{latency} \approx 120 \times 0.4 = 48\ \text{task}
\]

Giới hạn theo bộ nhớ:

\[
Q_{memory} \leq \frac{32\ \text{MiB}}{0.125\ \text{MiB}} = 256\ \text{task}
\]

Trong ví dụ này, latency là giới hạn chặt hơn. Có thể bắt đầu benchmark với capacity khoảng 48 task, sau đó điều chỉnh theo p95/p99 queue wait, service time distribution, burst và kích thước task thực tế. Không nên tăng capacity lên 256 chỉ vì heap budget cho phép; queue đó có thể khiến tác vụ chờ lâu hơn mục tiêu.

Nếu task có kích thước không đồng đều, dùng capacity thấp hơn theo retained size p95/p99 hoặc admission theo byte. Nếu worker phụ thuộc database có giới hạn connection, số worker tối đa cũng phải nằm trong ngân sách connection và khả năng phục vụ của database.

## 14. Những lỗi thiết kế thường gặp

- **Dùng queue không giới hạn.** Backlog giữ heap tăng dần và latency kéo dài.
- **Tăng queue để xử lý tải cao kéo dài.** Chỉ trì hoãn saturation, không tăng throughput bền vững.
- **Tăng maximumPoolSize nhưng dùng unbounded queue.** Executor thường enqueue thành công nên không tăng worker vượt core size.
- **Chọn capacity chỉ theo số task.** Task có retained size khác nhau; queue count không phản ánh chính xác memory.
- **Bỏ qua queue wait.** Task có thể hết deadline trước khi được chạy.
- **Nhầm admission timeout với execution timeout.** Caller được nhận task không có nghĩa task sẽ bắt đầu hoặc hoàn tất đúng hạn.
- **Dùng CallerRunsPolicy trong event loop.** Producer thread nhạy latency có thể bị chặn bởi công việc nặng.
- **Dùng DiscardPolicy cho task bắt buộc.** Công việc bị mất mà caller không biết.
- **Retry ngay khi bị reject.** Retry tạo thêm tải trong lúc hệ thống đã bão hòa.
- **Hủy Future nhưng không loại task khỏi queue.** Task bị cancel vẫn có thể giữ payload cho tới khi queue dọn nó.
- **Đóng dependency trước khi drain worker.** Task đang chạy có thể truy cập client hoặc buffer đã đóng.
- **Chỉ theo dõi queue size.** Cần thêm rejection, queue wait, completed count, active workers, CPU và memory.

## 15. Checklist vận hành

- [ ] Queue có capacity hữu hạn phù hợp với heap budget.
- [ ] Capacity được đối chiếu với queue wait budget và service time thực tế.
- [ ] Worker count phù hợp với CPU, I/O và giới hạn dependency.
- [ ] maximumPoolSize có ý nghĩa với queue strategy đang dùng.
- [ ] Rejection policy được chọn theo semantics nghiệp vụ.
- [ ] Admission wait và queue wait có giới hạn riêng.
- [ ] Task mang deadline và kiểm tra deadline trước khi bắt đầu.
- [ ] Execution timeout và cancellation được xử lý trong task.
- [ ] Task hết hạn/bị hủy được loại khỏi queue khi có thể.
- [ ] Backpressure được truyền về producer/client với retry có giới hạn.
- [ ] Queue depth, remaining capacity, rejection và queue wait được theo dõi.
- [ ] Heap/RSS, CPU/throttling và dependency latency được đối chiếu với queue.
- [ ] Shutdown ngừng nhận task, drain worker rồi mới đóng dependency.
- [ ] Load test bao gồm steady state, burst, dependency chậm và queue saturation.

Hàng đợi là bộ đệm hữu hạn để hấp thụ biến động ngắn hạn giữa producer và worker. Capacity phải thỏa cả giới hạn latency lẫn ngân sách bộ nhớ; khi queue đầy, hệ thống cần reject hoặc tạo backpressure rõ ràng. Hãy tách admission wait, queue wait, execution time và end-to-end deadline; loại task hết hạn khỏi queue khi có thể và drain worker trước khi đóng dependency. Theo dõi queue depth cùng rejection, throughput, CPU, heap và latency để nhận biết saturation sớm và điều chỉnh theo workload thực tế.
