# Giới hạn pool, số waiter và timeout lấy tài nguyên

## 1. Vì sao pool cần giới hạn cả tài nguyên lẫn người chờ?

Ứng dụng thường tái sử dụng những tài nguyên đắt đỏ hoặc có số lượng hữu hạn: socket, HTTP connection, channel, buffer trực tiếp, worker thread, file handle hoặc session tới một dịch vụ bên ngoài. Pool giữ một số tài nguyên đã tạo để cấp phát lại khi cần, tránh chi phí khởi tạo liên tục.

Pool không tự tạo ra capacity vô hạn. Nếu mọi tài nguyên đang được mượn, request mới phải chờ, bị từ chối hoặc dùng một fallback. Nếu chỉ giới hạn số resource mà không giới hạn số waiter, hàng nghìn thread/request vẫn có thể xếp hàng, giữ stack, context, payload và deadline trong heap. Nếu không có acquisition timeout, waiter có thể chờ vô thời hạn khi resource bị leak hoặc dependency ngừng phản hồi.

Một pool vận hành an toàn cần ba giới hạn độc lập:

1. **Pool capacity:** số resource tối đa được tạo hoặc cho phép sử dụng đồng thời.
2. **Waiter capacity:** số request tối đa được phép chờ resource.
3. **Acquisition timeout:** thời gian tối đa một request được phép chờ để lấy resource.

Khi hết capacity và hết waiter slot, ứng dụng phải từ chối hoặc áp dụng overload policy đã định nghĩa. Việc từ chối sớm thường giữ hệ thống ổn định hơn để mọi request tiếp tục chờ trong khi tài nguyên đã cạn.

## 2. Pool tài nguyên ngoài JDBC là gì?

Pool ngoài JDBC quản lý vòng đời của tài nguyên không phải database connection. Ví dụ:

| Loại pool | Tài nguyên được quản lý | Giới hạn cần quan tâm |
|---|---|---|
| HTTP connection pool | TCP/TLS connection tới downstream | Tổng connection, connection theo route, idle lifetime, pending acquire |
| Socket/channel pool | Socket hoặc channel có thể tái sử dụng theo protocol | Số socket, trạng thái health, timeout và owner |
| Buffer pool | `ByteBuffer`, direct buffer hoặc vùng nhớ tái sử dụng | Tổng byte, kích thước buffer, số lease, thời gian giữ |
| Worker/thread pool | Worker thread thực thi task | Số thread, queue capacity, số task chờ, rejection policy |
| File/resource handle pool | Handle hoặc object I/O tái sử dụng được | Số handle, số file mở, thời gian mượn |
| Client/SDK pool | Client hoặc session quản lý transport | Số client, connection nội bộ, executor và lifecycle |
| Native resource pool | Native context, codec, GPU/session hoặc handle thư viện | Số instance, native memory, cleanup và giới hạn driver |

Không phải mọi tài nguyên đều nên được pool. Pool chỉ phù hợp khi việc tái sử dụng có lợi và resource có contract mượn/trả rõ ràng. Một số tài nguyên nên được tạo theo request rồi đóng ngay; ví dụ file stream thông thường. Dùng pool cho chúng có thể làm ownership phức tạp hơn lợi ích thu được.

## 3. Phân biệt capacity, active, idle và waiter

Với pool có `maxTotal` resource:

- `created`: tổng resource vật lý hiện pool quản lý, gồm cả active và idle.
- `active`: resource đang được borrower giữ.
- `idle`: resource sẵn sàng được mượn.
- `waiters`: borrower đang chờ resource khả dụng.
- `maxTotal`: giới hạn resource vật lý tối đa.
- `maxIdle`: số resource tối đa được giữ rảnh sau khi trả về.
- `maxWaiters`: số borrower tối đa được phép chờ.

Các bất biến cơ bản:

\[
0 \le active \le created \le maxTotal
\]

\[
0 \le idle \le created, \quad active + idle \approx created
\]

\[
0 \le waiters \le maxWaiters
\]

Quan hệ `active + idle = created` đúng trong pool đơn giản không có resource đang tạo hoặc hủy. Pool thực tế có thể cần thêm trạng thái `creating`, `validating`, `returning` và `destroying`; khi đo metrics, phải định nghĩa rõ các trạng thái này.

Waiter không phải resource của pool. Waiter là một request hoặc thread đang đợi quyền mượn resource. Vì vậy tăng `maxTotal` và tăng `maxWaiters` giải quyết hai vấn đề khác nhau: capacity của dependency và số yêu cầu được phép chờ.

## 4. Pool capacity phải dựa trên ngân sách tài nguyên

Không chọn `maxTotal` chỉ vì muốn giảm thời gian chờ. Mỗi resource có chi phí và giới hạn riêng:

- Socket/connection tiêu thụ FD, kernel memory, ephemeral port và capacity phía server.
- Direct buffer tiêu thụ native memory ngoài heap.
- Worker thread tiêu thụ stack, scheduler time và context-switch overhead.
- File handle tiêu thụ FD/handle và có thể giữ dung lượng đĩa nếu file còn mở.
- Client/SDK có thể sở hữu connection pool, selector, executor và cache riêng.

Ví dụ, nếu process có ngân sách 600 FD dành cho HTTP transport, mỗi connection chiếm một socket FD, thì giới hạn lý thuyết theo FD không thể vượt 600. Nhưng vẫn phải dành headroom cho log, file, DNS, metrics, database và các socket khác. Giới hạn thực tế phải thấp hơn con số lý thuyết.

Với direct buffer, cần tính theo byte chứ không chỉ theo số buffer. Mười buffer 1 MB và mười buffer 32 MB có cùng số object nhưng khác xa về memory budget.

Với thread pool, `maxThreads` cần dựa trên CPU, thời gian chờ I/O, stack memory và downstream capacity. Tăng thread không làm dependency xử lý nhanh hơn nếu bottleneck nằm ở server hoặc disk.

## 5. Waiter cũng tiêu thụ tài nguyên

Một waiter có thể giữ:

- Thread stack và trạng thái scheduler.
- Request context, tracing/span và security context.
- Payload, buffer hoặc object graph đã tạo trước khi lấy resource.
- Deadline, callback, future và các reference tới service.
- Một slot trong executor queue hoặc semaphore wait queue.

Nếu 5.000 request cùng chờ một pool có 20 resource, pool vẫn chỉ giữ 20 resource nhưng application có thể phải giữ hàng nghìn waiter. Heap và số thread tăng, latency kéo dài, timeout dây chuyền và retry có thể làm tải tăng thêm.

Vì vậy, `maxWaiters` phải được thiết kế như một giới hạn tải. Khi số waiter đạt trần, request mới bị reject nhanh, trả lỗi quá tải hoặc được chuyển sang một queue bounded khác có owner và deadline rõ ràng.

Không tạo một thread mới cho mỗi waiter nếu không có giới hạn. Với hệ thống async, có thể giữ waiter dưới dạng future/callback thay vì thread blocking, nhưng waiter vẫn giữ memory và vẫn cần capacity limit.

## 6. Acquisition timeout và deadline tổng

Acquisition timeout là thời gian tối đa caller được phép chờ để mượn resource. Timeout hết không có nghĩa resource đã hỏng; nó chỉ nói rằng pool không cấp được resource trong budget đó.

Ví dụ, request có deadline 500 ms. Nếu request đã mất 180 ms cho authentication và routing, nó chỉ còn 320 ms để lấy resource và thực hiện công việc. Không nên cấp thêm 500 ms chờ pool, vì tổng thời gian sẽ vượt deadline của request.

Hãy truyền deadline tổng bằng đồng hồ monotonic:

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

Đây là helper minh họa cho budget có kích thước thực tế, không vượt giới hạn tràn của phép cộng. Thư viện dùng chung cần xử lý overflow và duration quá lớn tường minh. `System.nanoTime()` dùng để đo khoảng thời gian, không dùng `currentTimeMillis()` vì đồng hồ lịch có thể bị điều chỉnh.

Khi lấy resource, dùng phần thời gian còn lại:

```java
long remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("Request deadline expired");
}

Resource resource = pool.borrow(remaining, TimeUnit.NANOSECONDS);
```

Nếu pool có timeout riêng, timeout thực tế nên là giá trị nhỏ hơn giữa acquisition budget được cấu hình và remaining request deadline.

## 7. Phân biệt ba kết quả khi lấy resource

Một API borrow nên phân biệt ít nhất ba kết quả:

| Kết quả | Ý nghĩa | Hành động caller |
|---|---|---|
| Acquired | Đã nhận resource hợp lệ | Dùng trong scope và trả đúng một lần |
| Timed out | Đã được phép chờ nhưng hết budget | Trả lỗi timeout hoặc fallback phù hợp |
| Rejected | Không được nhận vào hàng chờ vì đã đạt `maxWaiters`, pool đóng hoặc quá tải | Trả lỗi overload nhanh, không retry tức thì |

Không gộp timeout và rejection thành cùng một metric. Timeout thường chỉ ra resource bị giữ lâu hoặc capacity không đủ; rejection cho biết admission limit đã bảo vệ hệ thống khỏi tích lũy thêm waiter.

Một số pool còn có kết quả invalid resource, creation failure hoặc validation failure. Những lỗi này cần được phân loại riêng để tránh biến lỗi cấu hình hoặc lỗi dependency thành một chuỗi timeout khó chẩn đoán.

## 8. Thiết kế giới hạn waiter

Một pool có thể duy trì bộ đếm waiter độc lập với queue resource. Quy trình tổng quát:

1. Thử lấy resource khả dụng ngay.
2. Nếu chưa có, đăng ký một waiter bằng thao tác atomic.
3. Nếu waiter count vượt `maxWaiters`, bỏ đăng ký và reject.
4. Nếu được nhận, chờ tối đa phần deadline còn lại.
5. Khi nhận resource, timeout, interruption hoặc lỗi, giảm waiter count đúng một lần.
6. Nếu timeout/cancel, không để waiter tiếp tục giữ slot hoặc nhận resource muộn mà caller không còn sử dụng.

Việc tăng/giảm waiter count phải được bảo vệ bởi atomic operation hoặc lock để nhiều thread không cùng vượt trần. Khi borrower bị interrupt, nó phải rời hàng chờ và truyền `InterruptedException` hoặc khôi phục interrupt theo contract của tầng gọi.

Nếu dùng `BlockingQueue`, queue capacity có thể giới hạn số waiter/task được lưu trong queue, nhưng nó không nhất thiết bằng số thread đang block ở một pool khác. Phải đo đúng hàng đợi đang giới hạn.

## 9. Ví dụ Semaphore giới hạn số operation đồng thời

Semaphore phù hợp khi mục tiêu là giới hạn số operation được phép sử dụng một loại tài nguyên cùng lúc. Nó không phải pool tái sử dụng object; nó chỉ cấp permit. Ví dụ sau giới hạn số tác vụ đồng thời gọi một native SDK hoặc dùng một nhóm buffer do component khác quản lý.

```java
final class ResourceGate {
    private final Semaphore permits;
    private final AtomicInteger waiters = new AtomicInteger();
    private final int maxWaiters;

    ResourceGate(int maxActive, int maxWaiters) {
        if (maxActive <= 0 || maxWaiters < 0) {
            throw new IllegalArgumentException("Invalid limits");
        }
        this.permits = new Semaphore(maxActive, true);
        this.maxWaiters = maxWaiters;
    }

    Lease acquire(Duration timeout)
            throws InterruptedException, TimeoutException {
        long started = System.nanoTime();
        long budget = timeout.toNanos();
        if (budget < 0) {
            throw new IllegalArgumentException("timeout must not be negative");
        }

        boolean acquired = permits.tryAcquire(0, TimeUnit.NANOSECONDS);
        if (!acquired) {
            int current = waiters.incrementAndGet();
            if (current > maxWaiters) {
                waiters.decrementAndGet();
                throw new RejectedExecutionException("Too many resource waiters");
            }

            try {
                long elapsed = System.nanoTime() - started;
                long remaining = Math.max(0L, budget - elapsed);
                acquired = permits.tryAcquire(remaining, TimeUnit.NANOSECONDS);
            } finally {
                waiters.decrementAndGet();
            }
        }

        if (!acquired) {
            throw new TimeoutException("Timed out acquiring resource permit");
        }
        return new Lease(permits);
    }

    static final class Lease implements AutoCloseable {
        private final Semaphore permits;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(Semaphore permits) {
            this.permits = permits;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                permits.release();
            }
        }
    }
}
```

Sử dụng:

```java
try (ResourceGate.Lease ignored = gate.acquire(Duration.ofMillis(200))) {
    nativeClient.performOperation();
}
```

Ví dụ thể hiện ba cơ chế: giới hạn active permit, giới hạn waiter và timeout acquisition. Lease bảo đảm permit chỉ được trả một lần khi `close()` được gọi. `tryAcquire(0, unit)` được dùng để tôn trọng fairness của semaphore; `tryAcquire()` không timeout có thể bỏ qua hàng chờ trong semaphore fair.

Đây là gate giới hạn concurrency, không tạo hoặc tái sử dụng resource vật lý. Với pool object thực sự, cần thêm idle queue, tạo resource có reservation để không vượt `maxTotal`, validation khi borrow/return và destroy resource lỗi. `Duration.toNanos()` có thể overflow với duration cực lớn; code production cần validate/catch `ArithmeticException` và dùng deadline helper dùng chung.

### 9.1. ThreadPoolExecutor: queue capacity cũng là giới hạn waiter

`ThreadPoolExecutor` quản lý worker thread và task queue, không phải pool object theo kiểu borrow/return. Tuy vậy, cùng nguyên tắc capacity, waiter và overload áp dụng cho executor:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());
```

Với cấu hình này, executor ưu tiên tạo worker đến `corePoolSize=8`. Khi các core worker bận, task mới được đưa vào queue có sức chứa 64. Khi queue đầy, executor mới tạo worker vượt core cho đến `maximumPoolSize=16`; nếu vẫn không nhận được task, `AbortPolicy` ném `RejectedExecutionException`.

Nếu dùng queue không giới hạn, task thường tiếp tục được enqueue sau khi core thread đã bận, nên `maximumPoolSize` hầu như không có tác dụng tăng worker vượt core. Queue không giới hạn cũng cho phép task chờ và giữ payload/context tăng theo tải. Queue bounded giúp giới hạn lượng công việc chờ; rejection policy quyết định cách phản ứng khi hết capacity.

`CallerRunsPolicy` có thể tạo backpressure bằng cách chạy task ngay trên thread submit, nhưng thread request có thể bị block bởi công việc dài. Chỉ dùng khi caller được phép thực thi task và deadline/latency của caller đã được tính. Không dùng discard policy cho công việc bắt buộc nếu không có cơ chế ghi nhận task bị bỏ.

Queue capacity của executor là số task đang chờ worker, còn `maxWaiters` của resource pool là số borrower đang chờ resource. Một request có thể nằm trong executor queue rồi mới trở thành pool waiter; nếu cả hai tầng đều có queue lớn, tổng backlog vẫn có thể vượt ngân sách. Cần giới hạn và đo từng queue riêng.

## 10. Vòng đời borrow/return của pool tái sử dụng

Pool object thực sự thường có vòng đời:

```mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Idle: tạo thành công
    Creating --> Destroyed: tạo thất bại
    Idle --> Validating: borrower yêu cầu
    Validating --> Active: resource hợp lệ
    Validating --> Destroyed: resource lỗi
    Active --> Returning: borrower trả
    Returning --> Idle: reset/validate thành công
    Returning --> Destroyed: lỗi hoặc pool đóng
    Idle --> Destroyed: eviction/shutdown
    Active --> Destroyed: invalidation khi trả
```

Pool phải bảo đảm:

- Không tạo quá `maxTotal` resource kể cả khi nhiều thread cùng borrow.
- Không cấp cùng một resource cho hai borrower đồng thời.
- Resource được reset trước khi trở lại idle nếu có state mutable.
- Resource lỗi được loại bỏ, không trả lại idle.
- Mỗi lease chỉ được trả đúng một lần.
- Pool đóng sẽ từ chối borrow mới và xử lý resource idle/active theo policy.

Một thuật toán thường dùng là reserve một slot tạo bằng atomic counter trước khi khởi tạo resource ngoài lock; nếu tạo thất bại thì trả reservation. Nếu không reserve trước, nhiều thread có thể đồng thời thấy `created < maxTotal` và cùng tạo resource vượt giới hạn.

## 11. Max total, max idle và min idle

Ba tham số thường bị nhầm:

- `maxTotal`: tổng resource vật lý pool được phép quản lý.
- `maxIdle`: số resource rảnh tối đa được giữ sau khi borrower trả.
- `minIdle`: mức resource rảnh pool cố gắng duy trì nếu có cấu hình warm-up/evictor.

Ví dụ `maxTotal=40`, `maxIdle=10`, `minIdle=3`: pool không quản lý quá 40 resource; khi tải giảm, pool có thể chỉ giữ tối đa 10 resource idle; nếu hỗ trợ maintenance, pool cố gắng duy trì ít nhất 3 resource idle.

`maxIdle` thấp giúp giảm resource giữ lâu nhưng có thể làm tăng churn nếu traffic burst thường xuyên. `minIdle` cao giúp giảm latency khi burst nhưng tiêu thụ resource ngay cả lúc tải thấp. Cần chọn theo chi phí tạo mới và ngân sách hệ thống.

## 12. Tính pool size từ workload

Một cách ước lượng ban đầu dùng định luật Little:

\[
L = \lambda \times W
\]

Trong đó:

- `L`: số operation trung bình đang sử dụng resource.
- `λ`: throughput (operation/giây).
- `W`: thời gian giữ resource trung bình (giây).

Ví dụ, downstream nhận 120 operation/giây và mỗi operation giữ resource trung bình 0,15 giây:

\[
L = 120 \times 0.15 = 18
\]

Pool size 18 chỉ đáp ứng mức trung bình theo giả định. Thực tế cần tính burst, tail latency, phân bố thời gian giữ resource và giới hạn downstream. Không lấy p99 duration nhân thẳng với throughput trung bình rồi coi là sizing chính xác; hãy load test và quan sát active/pending.

Pool size còn bị chặn bởi ngân sách tài nguyên:

\[
maxTotal \le \min(C_{FD}, C_{memory}, C_{CPU}, C_{downstream})
\]

Các `C` là capacity theo từng giới hạn sau khi trừ baseline và reserve. Với nhiều loại resource, mỗi pool có budget riêng và tổng các pool phải nằm trong ngân sách process/container.

## 13. Tính maxWaiters và acquisition timeout

`maxWaiters` không nên được chọn tùy ý theo số thread hiện có. Hãy xác định số request có thể chờ mà vẫn hoàn thành trong deadline và không giữ quá nhiều memory.

Ví dụ, nếu service có thể dành tối đa 80 request context cho việc chờ một pool, đặt `maxWaiters=80` cho hàng đợi đó. Request thứ 81 bị reject sớm. Đây chỉ là giới hạn ví dụ; nếu waiter giữ payload 2 MB, ngân sách memory cần thấp hơn nhiều so với waiter chỉ giữ một ID nhỏ.

Acquisition timeout nên là phần ngân sách còn lại sau các giai đoạn trước đó. Nếu pool thường xuyên hết resource lâu hơn timeout, tăng timeout chỉ kéo dài latency và giữ waiter lâu hơn. Hãy điều tra resource hold time, leak, pool size và downstream latency.

Không đặt timeout bằng 0 hoặc quá nhỏ mà không cân nhắc burst: pool có thể có capacity sắp được trả nhưng caller liên tục bị timeout. Ngược lại, timeout quá dài có thể khiến retry từ client chồng lên request cũ.

Các thư viện pool có thể diễn giải timeout bằng milliseconds, `Duration`, giá trị âm hoặc giá trị đặc biệt theo cách khác nhau; ví dụ một số API dùng giá trị âm để biểu thị chờ vô hạn. Không suy ra semantics chỉ từ tên tham số. Xác minh tài liệu đúng phiên bản và tránh cấu hình “vô hạn” trong request path.

## 14. Overload policy khi pool cạn

Khi không còn resource và waiter slot, hệ thống cần một chính sách cụ thể:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Fail fast | Trả lỗi ngay nếu không lấy được resource tức thì | Latency nghiêm ngặt, operation không nên chờ |
| Bounded wait | Chờ trong giới hạn waiter và timeout | Burst ngắn, resource thường sớm được trả |
| Queue bounded | Đưa công việc vào queue hữu hạn có consumer riêng | Workload batch có thể xử lý bất đồng bộ |
| Shed load | Từ chối một phần traffic theo priority | Hệ thống cần bảo vệ request quan trọng |
| Fallback | Dùng cache, stale data hoặc kết quả suy giảm | Nghiệp vụ cho phép dữ liệu thay thế |

Không retry ngay lập tức khi bị reject. Retry đồng bộ có thể tạo một đợt waiter mới và làm overload nặng hơn. Nếu retry được phép, dùng backoff, jitter, giới hạn số lần và deadline tổng.

Đối với request interactive, trả lỗi overload rõ ràng thường tốt hơn giữ request trong queue quá lâu rồi timeout. Đối với batch, có thể ghi trạng thái pending vào queue bền vững nếu hệ thống có khả năng drain và quota.

## 15. Fairness và nguy cơ starvation

Pool fair cố gắng cấp resource theo thứ tự chờ; pool non-fair có thể cho borrower mới lấy resource trước waiter cũ để tăng throughput. Fairness giảm nguy cơ starvation nhưng có thể giảm throughput trong một số workload do head-of-line waiting.

Không nên bật fairness chỉ theo cảm tính. Đo wait duration theo percentile, số waiter lâu nhất và throughput. Nếu một nhóm request quan trọng bị chặn bởi tác vụ dài, có thể cần tách pool theo workload class hoặc giới hạn riêng thay vì chỉ đổi fairness.

Không để một borrower giữ resource lâu hơn cần thiết. Fairness của queue không thể khắc phục resource hold time dài, deadlock hoặc borrower bị treo.

## 16. Timeout, interruption và cancellation khi đang chờ

Acquisition wait cần phản ứng với interruption. Nếu thread bị interrupt khi chờ semaphore/queue, nó nên thoát khỏi hàng chờ, giảm waiter count và truyền `InterruptedException` hoặc khôi phục cờ interrupt theo tầng abstraction.

Không nuốt `InterruptedException` rồi tiếp tục chờ. Làm vậy khiến shutdown/cancellation không thể giải phóng waiter và thread tiếp tục giữ request context.

Với API async, cancellation phải hủy đăng ký waiter hoặc callback để nó không nhận resource sau khi caller đã hết deadline. Một race cần xử lý là resource được trả đúng lúc waiter bị cancel: pool phải quyết định ai nhận resource và bảo đảm không làm thất thoát lease. Future cancelled không đủ chứng minh waiter đã được tháo khỏi pool queue; cần contract rõ ràng của API.

## 17. Resource hold time và leak detection

Pool có thể hết capacity dù không có request tăng đột biến nếu borrower giữ resource quá lâu hoặc quên trả.

Các biện pháp:

- Trả resource trong `finally` hoặc try-with-resources lease.
- Không thực hiện network call, sleep hoặc xử lý CPU dài khi đang giữ resource nếu không cần.
- Đặt operation timeout để giới hạn thời gian sử dụng.
- Ghi thời điểm borrow và thời gian hold; cảnh báo lease vượt ngưỡng.
- Ghi owner/operation ID trong log/trace để tìm borrower giữ lâu.
- Có invalidation path khi resource bị lỗi thay vì trả lại pool.

Leak detector chỉ nên cảnh báo hoặc thu thập stack trace. Không tự động thu hồi resource đang được sử dụng nếu không có protocol an toàn; đóng cưỡng bức có thể làm hỏng operation và gây lỗi dữ liệu.

## 18. Validation, reset và eviction

Resource đã idle lâu có thể stale. Ví dụ socket đã bị peer đóng, channel không còn hợp lệ, native handle đã bị dispose hoặc buffer pool có object ở trạng thái mutable không sạch.

Pool có thể validate khi borrow hoặc return:

- Kiểm tra resource còn mở/usable theo API.
- Reset state trước khi cấp cho borrower mới.
- Loại resource vượt max lifetime hoặc idle timeout.
- Destroy resource sau lỗi fatal hoặc validation failure.
- Giới hạn concurrency của background evictor.

Validation tốn thời gian và có thể tạo thêm I/O. Không ping network cho mọi borrow nếu pool có cách theo dõi health hiệu quả hơn. Cần tránh race giữa validation và peer đóng connection ngay sau khi validate; borrower vẫn phải xử lý lỗi I/O.

## 19. Shutdown pool an toàn

Khi application shutdown:

1. Ngừng nhận borrower mới.
2. Đánh thức waiter để chúng nhận trạng thái pool closed và thoát.
3. Cho active lease một grace period để trả resource.
4. Đóng resource idle.
5. Với active lease quá hạn, áp dụng forced-close policy theo contract của resource.
6. Đóng evictor/maintenance thread và executor thuộc pool.
7. Báo cáo resource còn active hoặc waiter chưa thoát.

Không đóng resource đang được borrower dùng nếu operation vẫn cần hoàn tất, trừ khi shutdown policy yêu cầu cưỡng bức và borrower biết xử lý lỗi. Một pool cần phân biệt graceful close với immediate shutdown.

Nếu resource pool là dependency của worker pool khác, shutdown theo thứ tự: dừng producer, ngừng nhận task mới, drain/cancel task, chờ borrower trả resource rồi đóng pool. Đóng pool trước khi worker dừng có thể làm task đang chạy thất bại giữa chừng.

## 20. Pool cục bộ và tổng capacity toàn hệ thống

Giới hạn của một pool thường chỉ áp dụng trong một process. Nếu có 8 replica, mỗi replica cấu hình `maxTotal=50`, tổng số resource có thể lên tới 400.

Với connection tới một downstream, phải tính:

\[
capacity_{fleet} = replicas \times maxTotal_{per\ process}
\]

Con số này chưa tính rollout overlap, autoscaling burst, worker phụ hoặc client khác cùng gọi downstream. Nếu downstream chỉ chịu được 200 connection, cấu hình 8 replica × 50 có thể vượt capacity dù từng process riêng lẻ không vi phạm.

Giải pháp có thể gồm giới hạn pool mỗi replica theo fleet budget, quota phía gateway/service, admission control phân tán hoặc giới hạn autoscaling. Không giả định semaphore trong JVM bảo vệ được quota của toàn cluster.

## 21. Metrics và cảnh báo

Một pool nên cung cấp metrics đủ để phân biệt thiếu capacity, waiter overload, timeout và leak:

| Metric | Ý nghĩa |
|---|---|
| `pool_created` | Tổng resource vật lý được pool quản lý |
| `pool_active` | Resource đang được mượn |
| `pool_idle` | Resource sẵn sàng |
| `pool_waiters` | Borrower đang chờ |
| `pool_max_total` | Giới hạn tổng resource |
| `pool_max_waiters` | Giới hạn waiter |
| `pool_acquire_total` | Tổng lần acquire |
| `pool_acquire_timeout_total` | Số lần hết acquisition timeout |
| `pool_acquire_rejected_total` | Số lần bị từ chối do waiter/pool limit |
| `pool_acquire_duration` | Thời gian chờ lấy resource |
| `pool_hold_duration` | Thời gian borrower giữ resource |
| `pool_create_failure_total` | Số lần tạo resource thất bại |
| `pool_validation_failure_total` | Số resource không vượt qua validation |
| `pool_return_failure_total` | Số lỗi khi trả/reset resource |
| `pool_destroy_total` | Số resource bị loại bỏ |
| `pool_leak_suspected_total` | Số lease vượt hold-time threshold |

Theo dõi cả số tuyệt đối và tỷ lệ sử dụng. `pool_active == maxTotal` trong thời gian ngắn có thể là burst bình thường; active chạm trần kéo dài cùng waiter/timeout tăng mới là dấu hiệu nghẽn. Waiter count thấp nhưng acquisition timeout cao có thể do timeout quá nhỏ hoặc resource creation/validation chậm.

Đặt cảnh báo cho active saturation kéo dài, waiter gần max, acquisition timeout tăng, hold duration p99 tăng và pool creation/validation failure. Tránh dùng borrower ID hoặc resource ID làm label metric có cardinality cao.

## 22. Kiểm thử giới hạn và timeout

Một bộ test nên xác minh các giới hạn bằng concurrency có điều khiển:

1. **Pool capacity:** giữ tất cả resource và xác nhận không thể tạo vượt `maxTotal`.
2. **Waiter limit:** giữ pool cạn, cho đúng `maxWaiters` borrower chờ và xác nhận borrower tiếp theo bị reject.
3. **Acquisition timeout:** không trả resource và xác nhận waiter thoát gần deadline đã cấu hình.
4. **Interruption:** interrupt waiter và xác nhận waiter count giảm, thread thoát đúng contract.
5. **Return:** trả resource và xác nhận đúng một waiter nhận lease.
6. **Double close:** đóng lease hai lần không làm tăng permit hoặc phát resource trùng.
7. **Creation race:** nhiều thread cùng acquire khi pool trống nhưng `created` không vượt max.
8. **Creation failure:** resource factory ném exception thì reservation/counter được hoàn lại.
9. **Invalid resource:** resource lỗi bị destroy, không quay lại idle.
10. **Cancellation race:** waiter cancel cùng lúc resource được trả; không mất resource và không cấp lease cho caller đã cancel.
11. **Shutdown:** waiter được đánh thức, active lease được drain hoặc forced close theo policy.
12. **Fleet budget:** tổng capacity nhiều replica không vượt downstream quota.

Dùng `CountDownLatch`, `CyclicBarrier` hoặc test hook để kiểm soát thứ tự; tránh dựa vào `Thread.sleep()` ngẫu nhiên. Mọi test phải có timeout tổng để CI không treo nếu waiter không được đánh thức.

## 23. Những sai lầm thường gặp

- **Chỉ giới hạn pool size:** hàng nghìn request vẫn có thể chờ. Giới hạn waiter riêng.
- **Dùng queue vô hạn:** waiter/task giữ memory và latency tăng mãi. Dùng queue bounded hoặc reject.
- **Không đặt acquisition timeout:** waiter giữ thread/context vô thời hạn. Dùng deadline tổng.
- **Tăng maxTotal để hết timeout:** có thể làm downstream quá tải. Kiểm tra fleet budget và hold time.
- **Tăng maxWaiters để không reject:** chỉ trì hoãn overload và làm heap/thread pressure tăng. Chọn giới hạn theo memory/deadline.
- **Coi semaphore là object pool:** semaphore chỉ giới hạn permit, không tạo/reuse/validate resource. Dùng abstraction pool thực sự khi cần tái sử dụng.
- **Trả permit trước khi resource đóng/reset:** resource cũ vẫn đang tồn tại nhưng slot đã cấp lại. Cleanup xong rồi mới release.
- **Không giảm waiter count khi timeout/interruption:** metrics và admission bị kẹt. Dùng `finally` cho deregistration.
- **Nuốt InterruptedException:** waiter không thể được cancel/shutdown. Truyền hoặc khôi phục interrupt.
- **Không xử lý double return:** một resource có thể được cấp cho hai borrower. Lease cần exactly-once close.
- **Không validate resource stale:** borrower nhận socket/channel hỏng. Có validation/invalidation phù hợp.
- **Đóng pool trước worker:** task còn active mất resource. Shutdown theo dependency order.
- **Chỉ tính capacity mỗi JVM:** nhiều replica cộng lại vượt quota downstream. Tính fleet-wide budget.

## 24. Checklist cấu hình pool

- Resource có thực sự cần tái sử dụng hay chỉ cần mở/dùng/đóng theo request?
- `maxTotal` có dựa trên FD, memory, CPU và downstream capacity không?
- `maxIdle` và `minIdle` có phù hợp chi phí tạo mới và traffic burst không?
- Số waiter tối đa đã được đặt riêng chưa?
- Waiter có giữ payload lớn hoặc thread stack không?
- Acquisition timeout có dùng remaining request deadline không?
- Khi hết waiter slot, hệ thống reject/fallback thế nào?
- Cancellation/interruption có tháo waiter khỏi queue không?
- Lease có được trả đúng một lần sau cleanup/reset không?
- Resource stale có được validate và destroy không?
- Pool có graceful shutdown và xử lý active lease không?
- Tổng capacity toàn fleet có nằm trong quota downstream không?
- Metrics có phân biệt active, idle, waiters, timeout, rejection và hold duration không?
- Đã kiểm thử saturation, race, interruption, creation failure và shutdown chưa?

## 25. Kết luận

Pool ngoài JDBC cần giới hạn cả số resource được tạo, số borrower được phép chờ và thời gian chờ lấy resource. `maxTotal` bảo vệ tài nguyên vật lý; `maxWaiters` bảo vệ thread, heap và request context; acquisition timeout ngăn waiter giữ hệ thống vô thời hạn. Ba giới hạn này phải gắn với deadline, overload policy và ownership của lease.

Hãy sizing pool theo resource budget và workload đo được, giữ queue bounded, reject sớm khi hết waiter capacity, xử lý interruption/cancellation, trả resource đúng một lần và đóng pool theo lifecycle. Với nhiều replica, tính tổng capacity toàn fleet để không vượt quota downstream. Theo dõi active/idle/waiters, acquire/hold duration, timeout và rejection để phân biệt thiếu capacity với leak hoặc consumer giữ resource quá lâu.
