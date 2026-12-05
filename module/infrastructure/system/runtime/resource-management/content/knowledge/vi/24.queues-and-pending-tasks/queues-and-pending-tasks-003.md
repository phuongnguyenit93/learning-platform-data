# Chính sách block, reject, drop và timeout khi hàng đợi đầy

Hàng đợi hấp thụ chênh lệch tạm thời giữa tốc độ nhận công việc và tốc độ xử lý. Khi queue đầy, hệ thống phải quyết định có chờ thêm, từ chối công việc mới, bỏ một công việc đang chờ hay hết thời gian chờ rồi trả lỗi. Mỗi lựa chọn tạo ra tác động khác nhau lên latency, throughput, thread, heap, tính đúng đắn nghiệp vụ và khả năng phục hồi khi dependency chậm.

Một queue có giới hạn chỉ bảo vệ runtime khi chính sách lúc đầy được thiết kế rõ. Nếu producer block vô thời hạn, thread và request context có thể bị giữ. Nếu drop tùy tiện, dữ liệu nghiệp vụ có thể mất. Nếu reject nhưng caller retry ngay, tải có thể tăng thành retry storm. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần chọn chính sách theo loại công việc, deadline, khả năng mất dữ liệu và ngân sách tài nguyên.

## 1. Queue đầy nghĩa là gì?

Một queue bounded có capacity hữu hạn. Khi số phần tử đang chờ đạt capacity, thao tác thêm phần tử không thể thành công ngay.

Cần phân biệt:

- **Queue capacity:** số phần tử tối đa được phép chờ.
- **Active workers:** số tác vụ đang được xử lý.
- **Pending tasks:** số tác vụ đã được nhận nhưng chưa bắt đầu.
- **In-flight work:** tác vụ đang chạy cộng với tác vụ đang chờ.
- **Admission:** quyết định có nhận công việc mới vào hệ thống hay không.

Ví dụ executor có 8 worker và queue capacity 100. Khi cả 8 worker đang chạy và queue có 100 task, tổng cộng 108 task đã được nhận. Task thứ 109 cần đi qua rejection policy hoặc admission gate.

Queue capacity không bao gồm task đang chạy. Vì vậy, khi đặt ngân sách cần tính cả worker đang hoạt động và phần tử chờ.

## 2. Queue bounded và unbounded

Queue bounded giới hạn số phần tử chờ. Khi đầy, producer phải chờ, bị từ chối hoặc làm rơi công việc theo policy.

Queue unbounded không có capacity hữu hạn do ứng dụng đặt. Trong thực tế, nó vẫn bị giới hạn bởi heap, cấu trúc dữ liệu và giới hạn process. Khi producer liên tục nhanh hơn consumer, queue có thể tăng đến khi latency không thể chấp nhận hoặc JVM hết bộ nhớ.

| Loại queue | Lợi ích | Rủi ro |
|---|---|---|
| Bounded | Giới hạn pending memory và tạo điểm overload rõ | Cần policy khi đầy |
| Unbounded | Producer ít gặp rejection trong tải bình thường | Backlog tăng, latency và heap tăng, có thể OOM |
| Synchronous handoff | Không giữ phần tử chờ; producer phải gặp consumer hoặc worker sẵn sàng | Dễ reject/block khi không có worker rảnh |

Không coi unbounded queue là cách tránh lỗi queue full. Nó thường chuyển lỗi từ một rejection có kiểm soát thành backlog khó quan sát và memory exhaustion.

## 3. Bốn chính sách chính khi queue đầy

| Policy | Hành vi khi đầy | Tác động chính |
|---|---|---|
| Block | Producer chờ đến khi có chỗ hoặc hết timeout | Backpressure, nhưng giữ thread/caller |
| Reject | Từ chối task mới ngay | Fail-fast, caller phải xử lý overload |
| Drop | Bỏ task mới hoặc task đang chờ | Giữ giới hạn tài nguyên, chấp nhận mất việc |
| Timed wait | Chờ trong một khoảng hữu hạn rồi reject/timeout | Cân bằng chờ ngắn và bảo vệ deadline |

Timeout là giới hạn thời gian cho một thao tác chờ hoặc cho task. Nó không nhất thiết là policy độc lập: có thể dùng timed block rồi reject, hoặc dùng deadline để drop task đã quá hạn trước khi bắt đầu.

## 4. Block: producer chờ đến khi queue có chỗ

Block có nghĩa producer không thể enqueue ngay nên chờ cho đến khi consumer lấy bớt phần tử. Khi consumer tạo thêm capacity, producer tiếp tục.

Một BlockingQueue hỗ trợ các thao tác khác nhau:

~~~java
BlockingQueue<Task> queue = new ArrayBlockingQueue<>(100);

queue.put(task); // Chờ vô hạn đến khi có chỗ.
~~~

put() có thể giữ thread producer trong thời gian dài. Nếu producer là request thread, request context và stack của nó vẫn tồn tại trong lúc chờ. Nếu producer là event-loop thread, việc block có thể làm dừng xử lý nhiều connection khác.

Block chỉ phù hợp khi producer có thể chờ an toàn và có giới hạn thời gian tổng. Tránh block trên thread dùng chung cho I/O event loop, scheduler hoặc callback cần tiếp tục tiến triển để giải phóng queue.

## 5. Block tạo backpressure nhưng có thể lan truyền ngược

Backpressure là cơ chế làm chậm nguồn phát khi downstream không đủ khả năng tiếp nhận. Block producer có thể tạo backpressure tự nhiên: queue đầy thì upstream ngừng gửi thêm.

Tuy nhiên, nếu block lan qua nhiều tầng, một bottleneck có thể chiếm hết thread của cả hệ thống:

1. Worker chậm khi gọi database.
2. Queue của database task đầy.
3. Request thread block khi enqueue.
4. Request thread pool cạn.
5. Health check hoặc endpoint khác cũng không có thread để chạy.

Đây là thread starvation do backpressure không được giới hạn. Backpressure cần được truyền qua cơ chế phù hợp với từng tầng, như demand trong reactive stream, bounded semaphore hoặc timed admission.

## 6. Reject: từ chối công việc mới

Reject là trả kết quả thất bại khi queue không còn chỗ hoặc hệ thống đã đạt concurrency limit. Caller có thể nhận exception, status hoặc kết quả admission thất bại để quyết định retry, trả lỗi hoặc degrade.

Với Java ThreadPoolExecutor, AbortPolicy ném RejectedExecutionException khi executor không thể nhận task:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);

executor.execute(task);
~~~

Reject giúp overload trở nên quan sát được và không giữ thêm caller chờ vô hạn. Ở tầng HTTP, service có thể chuyển thành 429 khi giới hạn theo client hoặc 503 khi service tạm thời không đủ capacity, tùy contract API.

Không bắt RejectedExecutionException rồi bỏ qua. Mỗi rejection phải có chính sách nghiệp vụ rõ ràng và metric riêng.

## 7. Drop newest: bỏ công việc mới đến

Drop newest giữ các task đã nằm trong queue và bỏ task vừa đến khi queue đầy.

Cách này phù hợp với dữ liệu best-effort mà task cũ vẫn có giá trị hơn task mới, hoặc khi việc giữ thứ tự nhận là quan trọng. Ví dụ, một số sự kiện telemetry có thể được bỏ khi hệ thống quá tải nếu dashboard vẫn có thể hoạt động với dữ liệu thiếu.

Rủi ro là task mới nhất có thể chứa trạng thái mới quan trọng hơn. Nếu queue chứa snapshot trạng thái, drop newest có thể khiến consumer tiếp tục xử lý dữ liệu cũ.

Nếu drop, phải tăng counter, ghi nhận lý do và cân nhắc có cần sample/log metadata hay không. Không log toàn bộ payload nhạy cảm chỉ để ghi nhận drop.

## 8. Drop oldest: bỏ task cũ nhất đang chờ

Drop oldest loại phần tử ở đầu queue để dành chỗ cho task mới. Chính sách này có thể phù hợp với workload ưu tiên trạng thái mới nhất, ví dụ cập nhật dashboard hoặc refresh cache mà dữ liệu cũ mất giá trị khi đã có snapshot mới.

Không dùng drop oldest cho lệnh phải thực hiện đúng một lần, giao dịch tài chính, audit event hoặc công việc có thứ tự nghiệp vụ bắt buộc.

Trong Java, DiscardOldestPolicy của ThreadPoolExecutor loại task ở đầu queue rồi thử submit task mới. Đây là policy lossy: task cũ bị loại mà caller không nhất thiết nhận được thông báo trực tiếp về task đã mất. Nếu executor shutdown, handler không đảm bảo task mới được chạy.

Không nhầm DiscardOldestPolicy với một cơ chế lưu trữ bền vững hoặc dead-letter queue.

## 9. Các rejection handler chuẩn của ThreadPoolExecutor

ThreadPoolExecutor cung cấp bốn handler phổ biến:

| Handler | Hành vi |
|---|---|
| AbortPolicy | Ném RejectedExecutionException |
| CallerRunsPolicy | Chạy task trên thread gọi execute(), nếu executor chưa shutdown |
| DiscardPolicy | Bỏ task mới một cách im lặng |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới, nếu executor chưa shutdown |

Các handler này có semantics khác nhau. CallerRunsPolicy tạo backpressure bằng cách bắt caller tự chạy task. DiscardPolicy dễ che mất dữ liệu nếu không có metric riêng. DiscardOldestPolicy có thể bỏ công việc cũ đang chờ. AbortPolicy làm rejection rõ ràng nhất.

Khi executor shutdown, CallerRunsPolicy và các discard policy chuẩn có thể không thực hiện task; caller không nên suy luận rằng execute() không ném exception nghĩa là task chắc chắn sẽ chạy. Nếu cần bảo đảm xử lý, hãy dùng handler phù hợp và quản lý trạng thái shutdown rõ ràng.

## 10. CallerRunsPolicy không phải lúc nào cũng an toàn

CallerRunsPolicy chạy task trên thread đã gọi execute(). Điều này làm tốc độ producer chậm lại và có thể giảm áp lực lên queue.

Nhưng task có thể chạy trên:

- HTTP request thread.
- Event-loop thread.
- Scheduler thread.
- Thread giữ lock hoặc transaction.
- Thread có deadline ngắn.

Nếu task block trên database hoặc gọi dependency chậm, caller thread cũng bị giữ. Nếu task submit tiếp vào cùng executor hoặc cần lock mà caller đang giữ, có thể tạo deadlock hoặc reentrancy khó đoán.

Chỉ dùng CallerRunsPolicy khi thread gọi có thể thực hiện task đó an toàn. Với event loop, thường nên reject nhanh và trả tín hiệu overload cho upstream.

## 11. Timed block: chờ trong giới hạn thời gian

Nếu muốn cho queue một cơ hội giải phóng capacity nhưng không chờ vô hạn, dùng timed offer:

~~~java
boolean accepted = queue.offer(
        task,
        200,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    throw new RejectedExecutionException(
            "Queue remained full after admission timeout");
}
~~~

offer() với timeout chờ tối đa khoảng thời gian được chỉ định rồi trả false nếu queue vẫn đầy. Nếu thread bị interrupt, thao tác ném InterruptedException; caller nên bảo toàn interrupt status khi chuyển exception lên tầng cao hơn.

Đoạn code áp dụng cho BlockingQueue được ứng dụng quản lý trực tiếp. ThreadPoolExecutor.execute() không cung cấp tham số timeout cho việc enqueue. Không tự gọi queue.put() từ rejection handler mà không xử lý shutdown, cancellation và deadlock.

## 12. Timed wait khác với task execution timeout

Có nhiều mốc thời gian riêng:

| Giới hạn | Bắt đầu tính từ | Kết thúc khi |
|---|---|---|
| Admission/enqueue timeout | Caller yêu cầu đưa task vào queue | Task được nhận hoặc bị từ chối |
| Queue wait timeout | Task được enqueue | Task bắt đầu hoặc hết hạn |
| Execution timeout | Task bắt đầu chạy | Task hoàn tất hoặc bị yêu cầu hủy |
| Request deadline | Request bắt đầu | Toàn bộ request kết thúc |
| Shutdown grace period | Service bắt đầu draining | Hết thời gian chờ shutdown |

Một task có thể được enqueue thành công nhưng nằm trong queue quá lâu. Admission timeout không giới hạn thời gian chờ sau khi enqueue. Cần kiểm tra deadline khi worker lấy task để bỏ task đã hết hạn trước khi tiêu thụ tài nguyên downstream.

Execution timeout cũng không tự dừng code đang chạy. Cancellation hoặc interrupt chỉ là yêu cầu; task phải hợp tác và resource phải được cleanup đúng ownership.

## 13. Queue wait timeout và deadline propagation

Nếu request có deadline tổng, thời gian chờ queue phải tiêu thụ một phần của deadline đó. Khi task bắt đầu, thời gian còn lại dành cho thực thi sẽ ít hơn.

Dùng System.nanoTime() để tính thời lượng còn lại:

~~~java
long deadlineNanos = System.nanoTime()
        + requestBudget.toNanos();

long remainingNanos =
        deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

System.nanoTime() phù hợp để đo duration vì không phụ thuộc đồng hồ lịch. Không reset deadline mới ở mỗi tầng nếu muốn bảo vệ một request end-to-end.

Truyền deadline hoặc remaining budget qua queue, worker, database và HTTP client. Nếu task bắt đầu sau deadline, nên bỏ hoặc hủy theo policy thay vì tiếp tục công việc đã không còn giá trị.

## 14. ThreadPoolExecutor quyết định enqueue và reject theo thứ tự nào?

Khi gọi execute(), ThreadPoolExecutor thường áp dụng thứ tự:

1. Nếu số worker hiện tại nhỏ hơn corePoolSize, thử tạo worker mới chạy task.
2. Nếu đã đạt corePoolSize, thử đưa task vào queue.
3. Nếu queue không nhận task, thử tạo worker mới cho tới maximumPoolSize.
4. Nếu không thể tạo thêm worker hoặc executor đã shutdown, gọi rejection handler.

Vì vậy, queue capacity và maximumPoolSize cùng ảnh hưởng concurrency. Queue lớn có thể làm executor tiếp tục enqueue lâu trước khi mở rộng số worker vượt corePoolSize.

Với LinkedBlockingQueue không chỉ định capacity, queue gần như unbounded trong giới hạn integer và memory; executor thường ít khi tăng worker vượt corePoolSize. Dùng ArrayBlockingQueue hoặc queue bounded khác khi cần giới hạn pending tasks rõ ràng.

## 15. Không dùng queue capacity để thay thế giới hạn in-flight

Queue capacity chỉ giới hạn số task đang chờ. Khi worker đang chạy, mỗi task có thể giữ thêm:

- Request context và trace span.
- Buffer, payload hoặc object graph.
- Socket hoặc connection lease.
- Future/callback và reference tới caller.
- Transaction hoặc lock.
- Thread stack nếu task đang chạy.

Ngân sách in-flight cần tính cả task active và pending. Nếu muốn giới hạn tổng số task được nhận, dùng admission semaphore hoặc một cơ chế tương đương ở trước executor.

Không chỉ nhìn queue size để kết luận hệ thống còn capacity. Queue rỗng nhưng tất cả worker có thể đang bị block vô hạn.

## 16. Bounded admission bằng Semaphore

Một admission gate có thể giới hạn tổng số task đang chạy cộng đang chờ. Ví dụ dưới đây giả định mọi submission đi qua cùng một gate và executor dùng AbortPolicy:

~~~java
final class PermitTask implements Runnable {
    private final Runnable delegate;
    private final Semaphore permits;
    private final AtomicBoolean claimed = new AtomicBoolean();

    PermitTask(Runnable delegate, Semaphore permits) {
        this.delegate = delegate;
        this.permits = permits;
    }

    @Override
    public void run() {
        if (!claimed.compareAndSet(false, true)) {
            return;
        }

        try {
            delegate.run();
        } finally {
            permits.release();
        }
    }

    void discardBeforeRun() {
        if (claimed.compareAndSet(false, true)) {
            permits.release();
        }
    }
}
~~~

Hàm submit chờ permit trong một khoảng hữu hạn:

~~~java
void submitBounded(
        ThreadPoolExecutor executor,
        Semaphore permits,
        Runnable task,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    if (!permits.tryAcquire(timeout, unit)) {
        throw new RejectedExecutionException(
                "Admission capacity unavailable");
    }

    PermitTask wrapped = new PermitTask(task, permits);
    try {
        executor.execute(wrapped);
    } catch (RejectedExecutionException rejected) {
        wrapped.discardBeforeRun();
        throw rejected;
    }
}
~~~

Nếu task được nhận, PermitTask release permit trong finally sau khi task thực sự chạy xong. Nếu executor reject, discardBeforeRun() release permit vì task sẽ không chạy. Semaphore nên có số permit tương ứng với tổng in-flight budget mong muốn, thường không lớn hơn maximum worker cộng queue capacity.

Ví dụ giả định executor sử dụng AbortPolicy; không thay bằng DiscardPolicy hoặc DiscardOldestPolicy vì handler có thể bỏ task mà không báo lỗi cho wrapper. Nếu task đã được enqueue rồi bị remove trước khi chạy, coordinator phải gọi discardBeforeRun() cho wrapper đã remove. Khi shutdownNow() trả về danh sách task pending, cần cleanup permit cho các PermitTask chưa bắt đầu. Không release permit của task đã bắt đầu; worker sẽ release trong finally.

## 17. Blocking rejection handler có thể gây deadlock

Một số triển khai custom rejection handler gọi queue.put(task) để chờ capacity. Cách này có vẻ đơn giản nhưng tạo các rủi ro:

- Executor có thể shutdown sau khi handler kiểm tra trạng thái.
- Task có thể được enqueue sau khi worker đã dừng, không còn ai xử lý.
- Worker của cùng executor submit task con rồi block chờ queue, trong khi tất cả worker đều đang chờ.
- Thread event loop hoặc request thread bị block.
- Cancellation và deadline của caller không được truyền vào thao tác put().

Nếu cần block có timeout, đặt admission gate bên ngoài executor hoặc dùng một queue/dispatcher có lifecycle được quản lý rõ. Không biến rejection handler thành một hàng đợi thứ hai không giới hạn.

## 18. Drop chỉ phù hợp khi mất công việc được chấp nhận

Drop là policy nghiệp vụ, không chỉ là tối ưu hiệu năng. Trước khi drop, hãy xác định:

- Task có thể tái tạo từ trạng thái mới hơn không?
- Có thể mất sự kiện mà không phá tính đúng đắn không?
- Có yêu cầu audit hoặc delivery guarantee không?
- Caller có biết task đã bị drop không?
- Có thể ghi vào durable queue hoặc dead-letter queue không?
- Có cần metric và alert khi tỷ lệ drop tăng không?

Telemetry best-effort, progress update hoặc cache refresh có thể chấp nhận drop. Lệnh chuyển tiền, ghi đơn hàng, audit trail, message command và event cần xử lý chính xác không nên drop im lặng.

## 19. Reject trong message broker khác reject trong executor

Với message broker, reject có thể có nghĩa từ chối message, negative acknowledge, requeue hoặc chuyển dead-letter. Các lựa chọn có ảnh hưởng tới delivery semantics:

- Requeue ngay có thể tạo vòng lặp nóng khi consumer luôn bận.
- Requeue có delay/backoff giúp giảm retry storm.
- Dead-letter giữ message để điều tra hoặc xử lý riêng.
- Reject không requeue có thể làm message bị loại khỏi luồng chính.
- Ack chỉ sau khi xử lý thành công giúp tránh mất message nhưng có thể dẫn tới redelivery.

Consumer có thể nhận lại cùng message nếu process crash sau khi thực hiện side effect nhưng trước khi ack. Vì vậy, handler cần idempotency hoặc deduplication khi broker cung cấp delivery ít nhất một lần.

Không dùng drop policy của executor để mô phỏng semantics của broker; message delivery cần tuân theo contract của hệ thống messaging.

## 20. Prefetch và consumer concurrency là các giới hạn khác

Trong message broker, prefetch thường giới hạn số message broker giao cho consumer nhưng chưa được acknowledge. Consumer concurrency giới hạn số handler đang xử lý. Queue phía ứng dụng có thể là một tầng bổ sung.

Nếu prefetch quá lớn, consumer có thể giữ nhiều message payload trong memory và message age tăng. Nếu prefetch quá nhỏ, worker có thể thiếu việc khi network latency cao.

Tính tổng message đang unacked, pending trong application queue và đang xử lý. Không chỉ nhìn broker queue depth vì message đã giao cho consumer có thể không còn nằm trong broker queue nhưng vẫn chiếm heap và thời gian xử lý.

## 21. Timeout khi queue đầy phải có ý nghĩa nghiệp vụ

Khi timed admission hết hạn, ứng dụng cần chọn kết quả rõ:

- Trả lỗi overload để caller thử lại sau.
- Từ chối request có thể retry theo deadline.
- Drop task best-effort và ghi nhận.
- Lưu công việc vào durable queue nếu cần xử lý sau.
- Chuyển sang degraded path hoặc dữ liệu cache.
- Hủy request nếu deadline tổng đã hết.

Không trả success chỉ vì request đã được nhận vào queue nếu hệ thống không bảo đảm sẽ xử lý sau đó. Nếu API là asynchronous acceptance, cần có acknowledgement/id để caller tra cứu trạng thái và biết semantics của accepted.

## 22. Queue age quan trọng hơn queue depth trong nhiều workload

Queue depth cho biết có bao nhiêu phần tử đang chờ, nhưng không cho biết task cũ nhất đã chờ bao lâu.

Ví dụ queue depth 20 có thể bình thường nếu worker xử lý nhanh. Nhưng 20 task đã chờ 30 giây có thể đã hết deadline và không còn giá trị.

Theo dõi:

- Thời gian chờ trung bình và p95/p99.
- Tuổi task cũ nhất.
- Thời gian từ enqueue đến start.
- Tỷ lệ task hết deadline trước khi chạy.
- Task bị drop/reject do quá hạn.
- Execution time sau khi bắt đầu.

Có thể gắn enqueue timestamp hoặc deadline vào task metadata. Tránh dùng wall-clock để đo duration nếu đồng hồ hệ thống có thể bị điều chỉnh; dùng monotonic time trong process.

## 23. Sizing queue theo latency budget

Queue không nên lớn chỉ vì heap còn chỗ. Một cách ước lượng ban đầu dùng Little’s Law:

~~~text
average queue length = arrival rate x average queue wait
~~~

Nếu hệ thống nhận trung bình 200 task mỗi giây và muốn thời gian chờ trung bình khoảng 100 ms:

~~~text
200 x 0.1 = 20 pending tasks
~~~

Đây là ước lượng cho trạng thái ổn định, không phải capacity chính xác cho burst. Queue size cần được kiểm tra bằng load test với phân phối service time và burst thực tế.

Nếu arrival rate lớn hơn service rate trong thời gian dài, backlog sẽ tăng cho đến khi queue đầy. Tăng capacity chỉ kéo dài thời gian trước khi overload, không sửa thiếu throughput.

## 24. Ước lượng thời gian queue bị lấp đầy

Nếu tốc độ đến là λ task/giây và tốc độ xử lý là μ task/giây, khi λ lớn hơn μ, backlog tăng gần bằng λ - μ task/giây trong điều kiện đơn giản.

~~~text
time to fill queue
    ~= remaining queue slots / (arrival rate - service rate)
~~~

Ví dụ queue còn 300 slot, producer đến 500 task/giây và consumer xử lý 400 task/giây:

~~~text
300 / (500 - 400) = 3 seconds
~~~

Đây là ước lượng gần đúng, giả định tốc độ ổn định. Nó cho thấy queue chỉ hấp thụ burst ngắn; nếu overload kéo dài, cần giảm admission, tăng capacity downstream hoặc bỏ/đẩy việc sang durable storage theo nghiệp vụ.

## 25. Fairness và starvation

Queue FIFO thường giữ thứ tự enqueue, nhưng không bảo đảm mọi tenant hoặc priority đều được phục vụ công bằng nếu một nguồn tạo task liên tục.

Các rủi ro:

- Tenant tải lớn chiếm hết queue.
- Task dài chặn task ngắn.
- Priority thấp không bao giờ được chạy.
- Retry task chiếm chỗ của task mới.
- Một dependency chậm làm worker bị giữ và các nhóm khác bị đói tài nguyên.

Có thể dùng per-tenant quota, queue riêng, weighted fair scheduling hoặc concurrency bulkhead theo dependency. Nhưng nhiều queue riêng phải có tổng capacity budget và chính sách ưu tiên rõ; không nhân bản queue unbounded.

## 26. Queue priority có thể tạo starvation

Priority queue cho phép task quan trọng chạy trước task thường. Tuy nhiên, nếu task priority cao đến liên tục, task priority thấp có thể chờ vô hạn.

Cần cân nhắc aging (tăng priority theo thời gian chờ), quota theo priority hoặc reserved worker capacity. Không dùng priority chỉ dựa vào dữ liệu caller tự khai báo nếu caller có thể lạm dụng để chiếm tài nguyên.

Nếu task có thứ tự nghiệp vụ, priority queue có thể làm đảo thứ tự. Đảm bảo thứ tự được quy định rõ ở tầng domain.

## 27. Cancellation và task đã nằm trong queue

Khi caller hủy request, task có thể vẫn còn trong queue. Nếu không loại bỏ hoặc đánh dấu expired, worker có thể chạy công việc đã không còn người nhận kết quả.

Có hai cách phổ biến:

- **Remove pending task:** nếu executor/queue hỗ trợ và task chưa được worker lấy, remove rồi cleanup metadata/permit/resource.
- **Mark cancelled/expired:** giữ task trong queue nhưng worker kiểm tra trạng thái trước khi chạy và bỏ qua nếu đã hết hạn.

Remove task có thể tốn chi phí tìm kiếm trong queue; mark cancelled đơn giản hơn nhưng task vẫn chiếm slot đến khi worker lấy ra. Với task giữ buffer hoặc lease, cancellation path phải release resource theo owner.

Không giải phóng resource của task chỉ vì Future đã cancelled nếu task thực tế đang chạy và còn truy cập resource.

## 28. Shutdown: drain, reject hoặc discard pending tasks

Graceful shutdown thường có các bước:

1. Ngừng nhận task mới.
2. Chờ queue drain trong grace period.
3. Cho task đang chạy hoàn tất trong deadline cho phép.
4. Hết grace period thì cancel hoặc discard task còn pending theo policy.
5. Cleanup resource và permit của task chưa chạy.
6. Ghi nhận số task hoàn tất, pending bị bỏ và task bị interrupt.

ThreadPoolExecutor.shutdown() ngừng nhận task mới nhưng cho task đã nhận có cơ hội hoàn tất. shutdownNow() yêu cầu interrupt worker và trả về các task chưa bắt đầu trong queue; nó không bảo đảm task đang chạy dừng ngay.

Các task được trả về từ shutdownNow() cần được xử lý theo ownership contract. Nếu task giữ permit, buffer hoặc lease trước khi bắt đầu, coordinator phải cleanup những resource đó.

## 29. Retry sau reject có thể tạo retry storm

Nếu mọi caller nhận reject rồi retry ngay, tải mới có thể lớn hơn tải ban đầu. Retry cần:

- Exponential backoff và jitter.
- Số lần thử tối đa.
- Deadline tổng.
- Phân biệt lỗi quá tải với lỗi tạm thời có thể retry.
- Giới hạn số retry đồng thời.
- Idempotency cho thao tác có side effect.
- Circuit breaker hoặc load shedding khi dependency chưa hồi phục.

Không retry ngay trong cùng thread bằng vòng lặp sát nhau. Retry là công việc mới và phải đi qua admission policy giống request ban đầu.

## 30. Chính sách theo loại workload

| Workload | Policy thường phù hợp | Lý do |
|---|---|---|
| HTTP request tương tác | Timed wait ngắn rồi reject | Giữ latency trong SLA |
| Event telemetry best-effort | Drop hoặc sample có metric | Có thể chấp nhận thiếu một phần dữ liệu |
| Cache refresh snapshot | Drop oldest/coalesce theo key | Trạng thái mới thay thế trạng thái cũ |
| Lệnh nghiệp vụ quan trọng | Reject có thông báo hoặc durable queue | Không được mất lệnh im lặng |
| Background batch | Bounded wait hoặc durable queue | Có thể chờ lâu hơn nếu có deadline |
| Message consumer | Broker backpressure, bounded prefetch, retry/dead-letter | Giữ delivery semantics |
| Event-loop task | Reject nhanh hoặc async backpressure | Không block event loop |
| CPU-bound task | Queue nhỏ, bounded concurrency | Tránh backlog giữ heap và tăng latency |

Đây là hướng lựa chọn, không phải cấu hình mặc định. Xác minh yêu cầu mất dữ liệu, thứ tự và deadline của từng nghiệp vụ.

## 31. Metrics cho queue và overload policy

Một dashboard nên có:

| Metric | Ý nghĩa |
|---|---|
| queue_depth | Số task đang chờ |
| queue_capacity | Capacity tối đa |
| queue_remaining_capacity | Số slot còn lại |
| queue_oldest_age_seconds | Tuổi task chờ lâu nhất |
| queue_wait_seconds | Thời gian enqueue đến start |
| queue_enqueue_total | Tổng task được nhận |
| queue_block_seconds | Thời gian producer bị block |
| queue_rejected_total | Số task bị reject |
| queue_dropped_total | Số task bị drop |
| queue_expired_total | Task hết deadline trước khi chạy |
| queue_cancelled_total | Task bị hủy khi pending |
| task_active | Số task đang chạy |
| task_execution_seconds | Thời gian thực thi |
| task_completed_total | Task hoàn tất |
| executor_active_threads | Worker đang hoạt động |
| executor_pool_size | Tổng worker hiện tại |

Phân biệt reject, drop, expire và cancel. Chúng có ý nghĩa khác nhau và cần label reason có cardinality thấp. Không đưa task ID, user ID hoặc payload vào metric label.

Đặt alert khi queue gần đầy kéo dài, oldest age vượt deadline, reject/drop tăng, worker active bão hòa hoặc execution latency tăng. Queue depth đơn lẻ không đủ để đánh giá tình trạng.

## 32. Quy trình xử lý khi queue bắt đầu đầy

1. **Xác nhận bottleneck:** worker thiếu, task chậm, dependency chậm hay producer burst?
2. **Đo queue age:** xác định task có còn giá trị khi bắt đầu không.
3. **Kiểm tra worker:** active count, execution time, blocked thread và exception.
4. **Kiểm tra downstream:** database pool, HTTP pool, CPU, file/socket và rate limit.
5. **Áp dụng admission:** timed wait hoặc reject theo deadline.
6. **Giảm tải:** load shedding, coalesce, sample hoặc tạm dừng producer.
7. **Xử lý pending:** cancel/expire task không còn giá trị; giữ durable task theo contract.
8. **Khôi phục:** tăng capacity chỉ khi downstream có headroom.
9. **Kiểm tra retry:** bảo đảm backoff/jitter không khuếch đại tải.
10. **Theo dõi recovery:** queue depth, oldest age, reject, drop và latency trở lại bình thường.

Không tăng queue size hoặc thread count một cách tự động khi queue đầy. Nếu database hoặc service đích đã bão hòa, tăng worker có thể làm downstream tệ hơn.

## 33. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng unbounded queue để tránh reject | Heap và latency tăng đến mức không kiểm soát | Bounded queue và admission |
| Block vô hạn trên request/event-loop thread | Thread starvation và deadlock | Timed wait hoặc reject |
| Dùng CallerRuns trên event loop | Block toàn bộ event loop | Reject nhanh hoặc async backpressure |
| Drop im lặng task nghiệp vụ | Mất dữ liệu không phát hiện | Reject hoặc durable queue |
| Drop oldest cho command cần thứ tự | Mất lệnh cũ | Giữ thứ tự hoặc durable storage |
| Retry ngay sau reject | Retry storm | Backoff, jitter và retry budget |
| Chỉ đặt enqueue timeout | Task vẫn có thể chờ quá lâu sau khi accepted | Deadline/queue-age check |
| Cancel Future rồi release resource ngay | Worker có thể còn đang truy cập | Cleanup theo owner thực tế |
| Clear queue khi shutdown | Resource của pending task bị leak | Drain và cleanup từng task |
| Chỉ theo dõi queue depth | Bỏ sót task quá cũ hoặc worker bị block | Theo dõi oldest age, wait và execution time |
| Tăng queue để che downstream chậm | Kéo dài thời gian overload | Sửa bottleneck hoặc load shed |

## 34. Checklist review

- [ ] Queue có capacity hữu hạn phù hợp với heap và latency budget.
- [ ] Đã tính cả active tasks và pending tasks trong in-flight budget.
- [ ] Policy khi đầy được xác định rõ: block, reject, drop hay timed wait.
- [ ] Block không xảy ra trên event loop hoặc thread cần tiến triển để giải phóng queue.
- [ ] Reject được truyền tới caller và có metric.
- [ ] Drop chỉ áp dụng cho workload cho phép mất dữ liệu và có counter.
- [ ] Timed admission không bị nhầm với queue wait hoặc execution timeout.
- [ ] Deadline được truyền từ request tới worker và downstream.
- [ ] Task quá hạn được bỏ trước khi thực thi nếu nghiệp vụ cho phép.
- [ ] ThreadPoolExecutor rejection handler phù hợp với lifecycle và shutdown.
- [ ] Permit/resource được release khi submit reject hoặc task bị remove trước khi chạy.
- [ ] Cancellation không release resource khi task vẫn đang truy cập.
- [ ] Shutdown drain/discard pending task và cleanup resource.
- [ ] Retry có backoff, jitter, deadline và giới hạn concurrency.
- [ ] Có metrics queue depth, oldest age, wait, reject, drop, expire và execution time.
- [ ] Load test có burst, slow consumer, dependency outage, cancellation và shutdown.

Queue đầy là tín hiệu rằng tốc độ nhận công việc đã chạm giới hạn tạm thời hoặc kéo dài của consumer. Block có thể tạo backpressure nhưng giữ thread; reject bảo vệ hệ thống bằng fail-fast; drop chỉ phù hợp khi nghiệp vụ chấp nhận mất dữ liệu; timed wait giúp giới hạn thời gian chờ nhưng phải gắn với deadline tổng. Hãy dùng queue bounded, giới hạn cả active lẫn pending work, cleanup task bị hủy trước khi chạy và theo dõi queue age cùng tỷ lệ reject/drop để giữ runtime trong ngân sách tài nguyên.

