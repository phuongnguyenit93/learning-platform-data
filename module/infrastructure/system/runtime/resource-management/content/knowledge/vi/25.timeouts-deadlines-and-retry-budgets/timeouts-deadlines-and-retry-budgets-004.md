# Giới hạn thời gian chờ queue, lock, permit và connection

## Vì sao phải giới hạn từng lần chờ?

Một request có thể phải chờ nhiều loại capacity trước khi thực sự làm việc: đợi task queue có chỗ, đợi lock, đợi semaphore permit hoặc đợi connection từ pool. Mỗi lần chờ đều giữ request context, thread hoặc một phần tài nguyên. Nếu không có giới hạn, backlog có thể tăng, thread bị giữ lâu và request cũ vẫn tiêu thụ capacity dù caller đã bỏ cuộc.

Đặt timeout riêng cho từng bước là cần thiết, nhưng chưa đủ. Nếu request chờ queue 2 giây, lock 2 giây, permit 2 giây và connection 2 giây, tổng thời gian chờ đã có thể là 8 giây. Request có deadline 3 giây không thể cấp lại 3 giây cho mỗi bước.

Thiết kế đúng có hai lớp:

- **Timeout của phase**: giới hạn thời gian tối đa cho một lần acquire hoặc một thao tác cụ thể.
- **Deadline tổng**: giới hạn thời gian còn lại cho toàn bộ request; mọi phase dùng chung một ngân sách giảm dần.

Mỗi lần chờ phải kết thúc bằng một trong các kết quả rõ ràng: lấy được resource, hết thời gian, bị interrupt/cancel hoặc gặp lỗi. Không được tiếp tục giữ slot, permit hay connection sau khi request đã hết deadline.

## 1. Timeout, deadline và remaining budget

### 1.1. Timeout là khoảng thời gian của một thao tác

Timeout thường được truyền vào một API như queue poll, lock tryLock, semaphore tryAcquire hoặc pool acquire. Nó trả lời câu hỏi: thao tác này được phép chờ tối đa bao lâu?

| Phase | Ví dụ timeout | Điều được giới hạn |
|---|---:|---|
| Queue admission | 100 ms | Thời gian chờ chỗ trong queue |
| Lock acquisition | 50 ms | Thời gian chờ lấy lock |
| Permit acquisition | 200 ms | Thời gian chờ capacity của semaphore |
| Connection acquisition | 500 ms | Thời gian chờ connection từ pool |
| Query execution | 1 s | Thời gian statement chạy theo driver |

Các giá trị trên chỉ là ví dụ. Chúng phải được chọn từ latency budget và SLO của service.

### 1.2. Deadline là thời điểm request phải kết thúc

Deadline mô tả giới hạn chung. Ví dụ request có tổng budget 2 giây. Sau 300 ms chờ queue, 100 ms chờ permit và 400 ms lấy connection, phần còn lại chỉ còn khoảng 1,2 giây cho query, xử lý và response.

Remaining budget bằng deadline trừ thời điểm hiện tại, nhưng không bao giờ nhỏ hơn zero. Mỗi phase nhận remaining budget hiện tại, không nhận lại timeout gốc.

### 1.3. Dùng monotonic clock để đo thời gian

Trong cùng một process, đo elapsed time bằng System.nanoTime(), không dùng System.currentTimeMillis() để tính deadline. Wall clock có thể nhảy do đồng bộ NTP, chỉnh giờ hoặc thay đổi timezone; monotonic clock được thiết kế để đo khoảng thời gian.

Không lưu một giá trị nanoTime thành timestamp để gửi sang process khác. Giá trị nanoTime chỉ có ý nghĩa trong clock domain của process hiện tại. Khi truyền deadline qua network, truyền remaining duration hoặc một deadline wall-clock có chính sách clock-skew rõ ràng; phía nhận phải chuyển thành monotonic deadline cục bộ.

### 1.4. Deadline object trong Java

Ví dụ sau giữ thời điểm bắt đầu và timeout duration, sau đó tính remaining budget mỗi lần sử dụng:

    import java.time.Duration;

    final class Deadline {
        private final long startedAtNanos;
        private final long timeoutNanos;

        private Deadline(long startedAtNanos, long timeoutNanos) {
            this.startedAtNanos = startedAtNanos;
            this.timeoutNanos = timeoutNanos;
        }

        static Deadline after(Duration timeout) {
            if (timeout.isNegative()) {
                throw new IllegalArgumentException("timeout must be non-negative");
            }
            long nanos;
            try {
                nanos = timeout.toNanos();
            } catch (ArithmeticException overflow) {
                nanos = Long.MAX_VALUE;
            }
            return new Deadline(System.nanoTime(), nanos);
        }

        long remainingNanos() {
            long elapsed = System.nanoTime() - startedAtNanos;
            if (elapsed >= timeoutNanos) {
                return 0;
            }
            return timeoutNanos - elapsed;
        }

        boolean isExpired() {
            return remainingNanos() == 0;
        }
    }

Deadline này là ví dụ cho một process và một request scope. Timeout bằng zero có nghĩa không được chờ; Duration âm bị từ chối. Với timeout cực lớn, phép chuyển sang nanosecond được saturate để tránh overflow.

### 1.5. Không reset deadline ở mỗi tầng

Không tạo deadline mới từ original timeout trong từng service hoặc từng lần retry. Làm vậy sẽ cấp lại ngân sách mới và biến deadline tổng thành timeout riêng lẻ. Tạo deadline tại boundary nhận request rồi truyền cùng deadline hoặc remaining budget tới các tầng bên trong.

## 2. Phân bổ ngân sách cho các phase

Giả sử request có deadline 2.000 ms:

| Phase | Thời gian đã dùng | Remaining sau phase |
|---|---:|---:|
| Nhận request và validate | 100 ms | 1.900 ms |
| Chờ queue | 150 ms | 1.750 ms |
| Chờ lock | 50 ms | 1.700 ms |
| Chờ permit | 200 ms | 1.500 ms |
| Chờ connection | 300 ms | 1.200 ms |
| Query và xử lý | 900 ms | 300 ms |
| Serialize và trả response | tối đa 300 ms | 0 ms |

Đây là một ví dụ phân bổ, không phải các timeout cố định cần cấu hình ở mọi service. Phase trước dùng nhiều thời gian thì phase sau tự động có ít thời gian hơn.

### 2.1. Phase timeout và overall deadline cùng tồn tại

Một phase có thể có cap riêng nhỏ hơn deadline tổng. Phase budget là giá trị nhỏ hơn giữa phase timeout và remaining deadline.

Ví dụ lock wait có cap 50 ms. Nếu request còn 1 giây thì lock vẫn chỉ được chờ tối đa 50 ms. Nếu request chỉ còn 10 ms thì lock chỉ được chờ 10 ms.

### 2.2. Reserve thời gian cho cleanup và response

Không tiêu hết deadline vào acquire hoặc retry. Một request cần thời gian để rollback, đóng stream, trả permit, ghi trạng thái và gửi response lỗi. Có thể dành một cleanup reserve nhỏ hoặc dừng bắt đầu công việc mới khi remaining budget thấp hơn ngưỡng cần thiết.

Cleanup phải có giới hạn riêng nếu có thể block. Không giữ connection hoặc lock trong khi cố gửi response lỗi ra client.

## 3. Giới hạn thời gian chờ queue

### 3.1. Queue admission và queue wait là hai việc khác nhau

Queue admission là chờ một slot để submit công việc. Queue wait là thời gian task đã được nhận nhưng chưa được worker thực thi. Cả hai đều có thể làm request chậm.

Một bounded queue giới hạn số task chờ, nhưng không tự đặt deadline cho task. Task có thể nằm trong queue tới khi worker rảnh dù caller đã timeout. Task cần mang deadline và kiểm tra nó trước khi bắt đầu công việc.

### 3.2. Timed offer và poll

BlockingQueue hỗ trợ offer(item, timeout, unit) để chờ slot và poll(timeout, unit) để chờ item:

    boolean accepted = queue.offer(task, waitNanos, TimeUnit.NANOSECONDS);
    if (!accepted) {
        throw new RejectedExecutionException("Queue admission timed out");
    }

    Task next = queue.poll(waitNanos, TimeUnit.NANOSECONDS);
    if (next == null) {
        // Hết thời gian chờ hoặc queue vẫn rỗng.
    }

Trong request path, waitNanos phải là giá trị nhỏ hơn giữa queue phase cap và deadline.remainingNanos(). Nếu không được phép chờ, dùng offer/poll không blocking.

Trước khi enqueue một task mới, kiểm tra deadline tổng vẫn còn hiệu lực. Nếu request đã hết deadline, reject ngay cả khi queue đang có slot; không tạo thêm công việc đã hết thời gian hữu ích.

### 3.3. Không dùng queue vô hạn để né timeout

Queue vô hạn chỉ chuyển overload thành memory growth. Khi producer nhanh hơn consumer, pending task và payload tăng liên tục. Dùng queue bounded, admission timeout ngắn hoặc reject sớm. Một task bị reject nên được phản ánh bằng metric và response overload rõ ràng.

### 3.4. Task hết deadline khi còn nằm trong queue

Khi worker lấy task, kiểm tra deadline trước khi chiếm thêm resource:

    void runTask(Task task) {
        if (task.deadline().isExpired()) {
            task.completeAsTimedOut();
            return;
        }
        execute(task);
    }

Nếu task đã hết hạn, bỏ qua thay vì chạy công việc vô ích. Nếu task đã bị cancel và vẫn còn trong queue, có thể remove theo task identity hoặc để worker loại bỏ khi dequeue; chọn cách phù hợp với queue implementation và chi phí remove.

### 3.5. Executor queue không mặc nhiên cung cấp timed submit

Executor.execute() thường không cho caller truyền timeout để chờ queue slot. Với ThreadPoolExecutor, dùng bounded queue và rejection policy; nếu cần timed admission, thiết kế admission gate/semaphore hoặc queue riêng có timed offer. Không block event-loop thread để chờ queue.

CallerRunsPolicy có thể tạo backpressure trong một số ứng dụng đồng bộ, nhưng có thể chạy công việc nặng ngay trên request/event-loop thread và làm nghẽn cả tầng gọi. Chọn rejection policy theo loại thread và latency budget.

## 4. Giới hạn thời gian chờ lock

### 4.1. lock() có thể chờ vô hạn

ReentrantLock.lock() đợi cho tới khi lấy được lock hoặc thread bị interrupt theo semantics của lock; nó không nhận timeout. Nếu request có deadline, dùng tryLock(timeout, unit) với remaining budget.

    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline expired before lock acquisition");
    }
    boolean acquired = lock.tryLock(remaining, TimeUnit.NANOSECONDS);

    if (!acquired) {
        throw new TimeoutException("Timed out waiting for lock");
    }

    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }

Lock chỉ được unlock bởi thread sở hữu nó. Không unlock nếu acquire thất bại.

### 4.2. Interrupt phải được xử lý đúng

tryLock(timeout, unit) có thể ném InterruptedException. Nếu method có thể truyền exception lên caller, giữ nguyên semantics interrupt. Nếu cần chuyển sang exception khác, khôi phục interrupt flag trước khi ném:

    try {
        return lock.tryLock(timeoutNanos, TimeUnit.NANOSECONDS);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new CancellationException("Interrupted while waiting for lock");
    }

Không bắt InterruptedException rồi bỏ qua. Làm vậy khiến shutdown/cancellation khó dừng thread.

### 4.3. Lock timeout không giải quyết deadlock

Timeout giúp thread không chờ vô hạn, nhưng không tự loại bỏ deadlock hoặc lock-order inversion. Nếu nhiều lock cần được lấy, mọi code path nên dùng thứ tự acquire thống nhất. Tránh giữ lock khi chờ network, queue, permit hoặc connection pool.

### 4.4. Không giữ lock qua I/O

Một thread giữ lock trong lúc gọi database hoặc HTTP có thể làm các thread khác chờ lâu dù database không liên quan tới shared state được bảo vệ. Chỉ giữ lock quanh thao tác cập nhật state ngắn; sao chép dữ liệu cần thiết ra ngoài rồi thực hiện I/O sau khi unlock.

## 5. Giới hạn thời gian chờ semaphore permit

Semaphore thường dùng để giới hạn concurrency hoặc số đơn vị tài nguyên. acquire() có thể chờ vô hạn; tryAcquire(timeout, unit) cho phép chờ có giới hạn.

    int permits = 3;
    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline expired before permit acquisition");
    }
    boolean acquired = semaphore.tryAcquire(permits, remaining, TimeUnit.NANOSECONDS);

    if (!acquired) {
        throw new TimeoutException("Permit budget exhausted");
    }

    try {
        callDownstream();
    } finally {
        semaphore.release(permits);
    }

### 5.1. Acquire và release phải cân bằng

Nếu acquire thành công, release đúng số permit trong finally. Nếu acquire thất bại, không release. Release quá nhiều làm semaphore cấp capacity vượt giới hạn thiết kế; quên release làm capacity giảm dần tới zero.

Khi permit đại diện resource thật, lease wrapper có thể bảo đảm release-once. Không để hai nhánh callback cùng release một reservation.

### 5.2. Weighted permit

Nếu operation tiêu thụ lượng tài nguyên khác nhau, có thể xin nhiều permit theo weight. Ví dụ upload lớn xin 4 permit, upload nhỏ xin 1 permit. Cần giới hạn permit request không lớn hơn tổng capacity và tránh một request lớn chờ mãi trong khi các request nhỏ liên tục lấy permit.

Fair semaphore có thể giảm starvation nhưng giảm throughput trong một số workload. Fairness không thay thế deadline; request vẫn phải có timeout.

### 5.3. Tránh giữ permit trong lúc chờ resource khác

Nếu lấy permit rồi mới chờ connection, permit đang bảo vệ downstream concurrency nhưng bị giữ trong lúc chưa có connection. Ngược lại, lấy connection rồi chờ permit sẽ giữ connection pool slot rảnh. Chọn acquisition order theo resource được bảo vệ và tránh chờ lồng nhau; nếu cần phối hợp nhiều resource, dùng deadline chung và rollback mọi reservation đã lấy khi bước sau thất bại.

## 6. Giới hạn thời gian chờ connection từ pool

### 6.1. Connection acquisition là một phase riêng

DataSource.getConnection() trong ứng dụng dùng pool thường chờ tới khi có logical connection lease. Khi pool cạn, request mới có thể nằm pending dù database vẫn hoạt động. Thời gian chờ pool phải được giới hạn riêng và tính vào deadline tổng.

| Timeout | Tầng áp dụng |
|---|---|
| Pool acquire timeout | Chờ lấy connection từ pool |
| Login/connect timeout | Mở physical connection/session mới |
| Query timeout | Statement thực thi SQL |
| Network timeout | Chờ phản hồi network/database theo JDBC driver |
| Transaction timeout | Giới hạn transaction |

Trong JDBC, Connection.setNetworkTimeout() nhận millisecond; driver quyết định mức hỗ trợ và hành vi khi timeout. Network timeout không thay thế pool acquire timeout hoặc query timeout.

Pool acquire timeout không dừng query đã chạy; query timeout không giới hạn thời gian chờ pool.

### 6.2. JDBC chuẩn không có timeout riêng cho mỗi getConnection()

DataSource.getConnection() không nhận timeout parameter. JDBC cung cấp DataSource.setLoginTimeout() cho việc thiết lập login/connect timeout ở mức DataSource/driver, nhưng đó không phải pool acquire timeout per-call.

DataSource.setLoginTimeout() nhận đơn vị giây. Với HikariCP, connectionTimeout được cấu hình theo millisecond và áp dụng chung ở cấp pool; đây vẫn là giới hạn acquire của pool, không phải login timeout.

Pool như HikariCP có connectionTimeout cấu hình ở cấp pool. Nó giới hạn thời gian borrower chờ connection, nhưng thường không cho truyền remaining deadline khác nhau cho từng request qua API chuẩn getConnection().

Vì vậy:

- Cấu hình pool acquire timeout nhỏ hơn hoặc bằng maximum wait mà service chấp nhận.
- Trước khi gọi getConnection(), kiểm tra request deadline còn đủ thời gian.
- Nếu cần deadline per-request nghiêm ngặt, dùng pool/framework có API timed acquire hoặc một admission adapter được thiết kế và kiểm thử cho mục đích đó.
- Không submit getConnection() vào executor rồi timeout Future và bỏ mặc worker đang block; task đó vẫn có thể lấy connection sau khi caller đã bỏ cuộc.

### 6.3. Không dùng semaphore ngoài pool một cách tùy tiện

Một semaphore có thể giới hạn số borrower trước khi gọi pool, nhưng phải đồng bộ capacity với pool maximum size và mọi đường lấy connection. Nếu code khác bỏ qua semaphore, giới hạn không còn đúng. Nếu permit bị giữ sau khi acquire connection thất bại hoặc không release khi close, semaphore và pool sẽ lệch nhau.

Nếu dùng gate, tạo lease wrapper gắn với logical connection; close connection phải trả permit đúng một lần. Xử lý cả lỗi khi tạo connection, cancellation, close exception và shutdown.

### 6.4. Query timeout sau khi lấy connection

Sau khi acquire connection thành công, tính remaining deadline lại trước khi tạo statement. Statement.setQueryTimeout(seconds) nhận số giây nguyên và semantics phụ thuộc driver. Nó là timeout cho statement, không phải deadline chính xác cho toàn bộ request.

Nếu remaining budget nhỏ hơn một giây, JDBC query timeout dạng giây không thể biểu diễn chính xác khoảng đó. Có thể cần driver/network timeout hoặc cancellation API được hỗ trợ; vẫn phải giữ overall deadline và xử lý trường hợp driver không dừng query đúng hạn.

### 6.5. Đóng connection khi deadline hết

Khi query timeout hoặc request cancellation, đóng ResultSet/Statement và rollback transaction nếu phù hợp trước khi trả connection lease. Không trả connection về pool trong khi driver vẫn đang dùng nó cho query chưa kết thúc, trừ khi driver/pool contract quy định cách cancel/abort an toàn.

## 7. Truyền deadline qua nhiều service

### 7.1. Truyền remaining duration

Trong một request đi qua nhiều service, mỗi hop cần biết phần thời gian còn lại. Có thể truyền một header timeout duration hoặc deadline protocol field. Phía nhận trừ thời gian xử lý local và network budget theo chính sách.

Không gửi raw System.nanoTime() giữa các process vì monotonic clock của mỗi process không cùng epoch. Nếu gửi wall-clock deadline, phải tính clock skew và không tin dữ liệu do caller tùy ý tăng budget.

### 7.2. Không để downstream reset timeout

Service A còn 700 ms thì gọi service B với tối đa 700 ms, trừ phần reserve cần giữ lại cho xử lý response. Service B không được tự cấp 2 giây mới chỉ vì cấu hình local là 2 giây.

Nếu downstream không hỗ trợ deadline propagation, đặt timeout local không vượt remaining budget và giới hạn thời gian chờ ở client. Ghi rõ đây là best-effort nếu underlying API không hỗ trợ cancel thực sự.

### 7.3. Deadline không thay thế giới hạn tải

Deadline ngắn giúp giải phóng request chậm, nhưng không ngăn hàng nghìn request đồng thời cùng vào queue. Vẫn cần bounded queue, semaphore, connection pool cap, rate limit và admission control.

## 8. Retry phải nằm trong deadline và retry budget

Retry là một lần thực thi mới và tiêu thụ thêm thời gian, connection, CPU và downstream capacity. Không bắt đầu retry khi remaining budget không đủ cho backoff và một attempt có ý nghĩa.

### 8.1. Không reset deadline mỗi lần retry

Ví dụ request có 1 giây. Attempt đầu dùng 400 ms, backoff 100 ms; attempt tiếp theo chỉ còn 500 ms. Không cấp lại 1 giây cho attempt thứ hai.

### 8.2. Backoff với jitter

Exponential backoff làm khoảng chờ tăng theo số lần thử:

    Backoff(n) = min(BackoffMax, Base * 2^n)

Thêm jitter để các client không retry đồng thời sau một sự cố:

    Delay(n) = random(0, Backoff(n))

Trước khi ngủ, so sánh delay với remaining deadline. Nếu không còn thời gian, dừng retry. Không giữ connection, lock hoặc permit trong lúc backoff.

### 8.3. Retry budget theo service

Ngoài max attempts cho mỗi request, service có thể có retry token bucket theo thời gian. Chỉ retry khi còn token; khi token cạn, trả lỗi gốc hoặc overload response. Cách này ngăn retry storm khuếch đại sự cố downstream.

Retry budget nên tính theo dependency/operation và có metric riêng. Đặt global retry cap, per-tenant cap khi cần fairness và giới hạn concurrency của retry.

### 8.4. Chỉ retry lỗi phù hợp

Retry lỗi transient như connection reset hoặc throttling chỉ khi operation có thể chạy lại an toàn. Không retry validation error, authorization failure hoặc lỗi nghiệp vụ không thể tự phục hồi.

Với write request, dùng idempotency key hoặc cơ chế deduplication. Nếu response bị mất sau commit, client không biết operation đã thành công hay chưa; retry mù có thể tạo side effect hai lần.

## 9. Cancellation, interruption và giải phóng resource

Timeout chỉ có ý nghĩa nếu công việc thực sự dừng hoặc không còn giữ tài nguyên. Ném TimeoutException ở caller không tự dừng một thread đang block trong driver hoặc native I/O.

### 9.1. Interruption

Các API blocking như queue poll, lock tryLock và semaphore tryAcquire có thể ném InterruptedException. Hãy truyền interrupt lên trên hoặc khôi phục interrupt flag khi chuyển đổi exception. Không swallow interrupt.

### 9.2. Future timeout không nhất thiết dừng underlying task

CompletableFuture.orTimeout() hoàn tất future bằng TimeoutException khi quá thời gian; nó không bảo đảm underlying blocking I/O hoặc JDBC query bị dừng. Future.cancel(true) cũng chỉ yêu cầu cancellation/interruption theo implementation; thư viện bên dưới có thể không phản ứng.

API async cần cancellation hook thực sự: cancel request, đóng channel/stream, gọi Statement.cancel() nếu driver hỗ trợ và chờ completion/cleanup trước khi trả resource.

### 9.3. Cleanup theo thứ tự ngược

Khi một bước acquire thất bại, trả lại mọi resource đã acquire trước đó theo thứ tự ngược. Ví dụ đã lấy permit rồi mới lấy connection thất bại thì release permit trong finally. Nếu đã lấy lock, không chờ queue hoặc network trong lúc giữ lock.

Mỗi lease nên có owner và release-once semantics. Timeout path, success path và exception path không được cùng release hai lần hoặc bỏ quên release.

## 10. Thứ tự acquire nhiều resource và tránh deadlock

Một request có thể cần lock, permit và connection. Nếu các code path lấy theo thứ tự khác nhau, deadlock hoặc starvation có thể xảy ra:

- Path A lấy lock rồi chờ connection.
- Path B lấy connection rồi chờ lock.
- Mỗi path giữ một resource và chờ resource do path kia giữ.

Chọn thứ tự acquire thống nhất, ví dụ admission/queue, sau đó permit, connection và cuối cùng lock ngắn trong vùng cập nhật nếu semantics cho phép. Trả theo thứ tự ngược. Không có thứ tự chung phù hợp mọi hệ thống; hãy xác định dependency graph và tránh giữ resource trong lúc chờ resource khác.

Nếu bước sau không lấy được resource trước deadline, rollback toàn bộ reservation đã có. Đừng giữ permit để thử lại connection nhiều lần.

## 11. Virtual threads không loại bỏ wait budget

Virtual threads làm chi phí chờ thread thấp hơn trong nhiều trường hợp, nhưng không tạo thêm database connection, file descriptor, socket, lock capacity hoặc downstream throughput.

Hàng trăm nghìn virtual threads cùng chờ pool vẫn có thể tạo pending backlog lớn, giữ request state và gây latency. Vẫn phải giới hạn active operations, queue depth, connection pool, permits và deadline. Đừng dùng số virtual thread làm capacity limit cho database.

## 12. Cấu hình timeout theo phase

Một bảng cấu hình nên ghi rõ tên, tầng, đơn vị, default, owner và quan hệ với deadline:

| Setting | Ví dụ | Phạm vi |
|---|---:|---|
| Request deadline | 2.000 ms | Toàn request |
| Queue admission | 100 ms | Chờ slot queue |
| Lock wait | 50 ms | Chờ lock |
| Permit wait | 200 ms | Chờ semaphore |
| Pool connection wait | 500 ms | Chờ logical connection |
| Query timeout | 1 s | Statement theo driver |
| Cleanup reserve | 100 ms | Dọn resource và trả response |

Ví dụ trên cần được điều chỉnh sao cho tổng phase không vượt request deadline. Vì remaining budget giảm dần, mỗi lần chờ phải dùng giá trị nhỏ hơn giữa phase cap và remaining.

Không dùng cùng một biến tên timeout cho login, pool acquire, query và network timeout. Đặt tên theo phase để người vận hành hiểu lỗi xảy ra ở đâu.

## 13. Metrics và chẩn đoán wait saturation

Theo dõi riêng từng loại chờ:

| Metric | Điều cần biết |
|---|---|
| Queue depth/capacity | Backlog hiện tại và mức đầy |
| Queue admission wait | Producer mất bao lâu để được nhận |
| Queue wait duration | Task nằm chờ worker bao lâu |
| Queue rejected/expired tasks | Task bị từ chối hoặc hết deadline trước khi chạy |
| Lock wait duration/timeout | Lock nào gây contention |
| Permit wait duration/timeout | Resource gate nào đang bão hòa |
| Pool active/idle/pending | Connection pool còn capacity không |
| Connection acquire latency/timeout | Request chờ connection bao lâu |
| Deadline exhausted by phase | Phase nào tiêu hết ngân sách |
| Interrupt/cancel count | Công việc dừng do shutdown/caller cancel |
| Retry attempts/tokens consumed | Retry có khuếch đại tải không |

Gắn metric với resource name/dependency ổn định. Tránh label theo request ID, raw SQL hoặc tenant ID vô hạn vì cardinality cao.

### 13.1. Đọc dấu hiệu

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Queue depth tăng và task hết deadline trước khi chạy | Worker thiếu capacity hoặc downstream chậm | Service time, worker count, queue bound |
| Lock wait cao nhưng CPU thấp | Critical section dài hoặc lock convoy | Thread dump, lock owner, I/O trong lock |
| Permit wait cao | Downstream concurrency cap đầy | Active calls, latency và cap |
| Pool pending cao, active chạm max | Query/transaction giữ connection lâu | Usage duration, DB lock, query latency |
| Timeout nhiều ở nhiều phase | Deadline quá ngắn hoặc overload tổng thể | Phase budget và saturation |
| Retry token cạn | Dependency đang lỗi hoặc retry quá nhiều | Error class, retry policy, circuit breaker |

Không chỉ tăng timeout khi thấy timeout count cao. Nếu resource đang bão hòa, tăng timeout có thể làm backlog sống lâu hơn và tăng số request đồng thời đang giữ tài nguyên.

## 14. Kiểm thử timeout và deadline

Các tình huống cần kiểm thử:

1. Queue đầy và offer timeout đúng remaining budget.
2. Task hết deadline khi còn nằm trong queue không được thực thi.
3. Lock bị giữ lâu hơn lock wait cap.
4. Semaphore hết permit và acquire timeout.
5. Connection pool cạn và acquire timeout theo cấu hình.
6. Deadline ngắn hơn pool timeout; request không được tiếp tục chờ vô hạn.
7. Query timeout và request deadline xảy ra ở các thời điểm khác nhau.
8. Interrupt trong lúc chờ queue, lock và permit.
9. Cancellation khi JDBC/network operation đang chạy.
10. Acquire permit thành công nhưng connection acquire thất bại; permit được release.
11. Retry backoff tiêu thụ remaining budget và không giữ resource.
12. Clock wall-time thay đổi nhưng monotonic deadline vẫn đúng.
13. Nhiều request đồng thời hết deadline; queue và pending count được giải phóng.
14. Virtual threads chờ pool; connection cap vẫn được tôn trọng.

Test nên đo thời gian thực tế với tolerance phù hợp scheduler/OS; timeout không phải lịch hẹn chính xác tới nanosecond. Quan trọng là operation không tiếp tục chờ vô hạn và resource được trả đúng.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Mỗi phase reset timeout gốc | Tổng request vượt deadline | Truyền remaining deadline |
| Dùng currentTimeMillis để đo elapsed | Clock adjustment làm timeout sai | Dùng nanoTime trong process |
| Queue vô hạn | Memory/backlog tăng | Bounded queue và timed admission |
| Task hết deadline vẫn chạy sau dequeue | Tốn CPU và downstream vô ích | Kiểm tra deadline trước khi execute |
| lock() trong request có deadline | Chờ lock không có cap | tryLock(timeout) |
| acquire() semaphore vô hạn | Giữ thread/request vô thời hạn | tryAcquire(timeout) |
| Nhầm pool acquire với query timeout | Chờ pool không bị giới hạn đúng | Timeout riêng từng phase |
| Future timeout nhưng task vẫn chạy | Resource tiếp tục bị giữ | Cancellation hook và cleanup thực sự |
| Timeout rồi release buffer/connection quá sớm | Concurrent access/use-after-release | Chờ operation dừng theo contract |
| Retry khi hết deadline | Kéo dài tải và tăng backlog | Kiểm tra remaining trước backoff/attempt |
| Retry write không idempotent | Side effect trùng lặp | Idempotency key/deduplication |
| Giữ lock/permit trong lúc backoff | Làm cạn capacity | Release trước khi retry |
| Tăng timeout để chữa saturation | Backlog sống lâu hơn | Sửa capacity, admission và service time |

## 16. Checklist review

Trước khi đưa code chờ resource vào production, xác nhận:

1. Request có deadline tổng được tạo một lần ở boundary không?
2. Deadline dùng monotonic clock trong process không?
3. Mỗi phase có cap riêng và dùng giá trị nhỏ hơn giữa phase cap và remaining không?
4. Queue bounded và task hết hạn được bỏ qua trước khi chạy không?
5. Lock dùng timed tryLock và unlock đúng owner không?
6. Semaphore acquire có timeout và release-once không?
7. Pool acquire timeout được phân biệt với login/query/network timeout không?
8. JDBC pool có hỗ trợ deadline per-call không; nếu không, giới hạn được ghi rõ chưa?
9. Cancellation có dừng underlying operation hoặc có nêu best-effort không?
10. Interrupt có được truyền/khôi phục đúng không?
11. Retry/backoff có nằm trong remaining deadline và retry budget không?
12. Resource đã acquire có được trả khi phase tiếp theo thất bại không?
13. Không giữ lock/permit/connection khi chờ network hoặc backoff không?
14. Metrics có wait duration, timeout, pending, rejection và deadline exhaustion theo phase không?
15. Đã test saturation, cancellation, timeout race và shutdown chưa?

## Kết luận

Queue, lock, permit và connection đều là tài nguyên hữu hạn. Mỗi lần chờ cần timeout riêng, nhưng mọi phase phải dùng chung deadline tổng và remaining budget giảm dần. Dùng monotonic clock cho deadline trong process; dùng timed offer/poll, tryLock và tryAcquire; cấu hình pool acquire timeout riêng với login, query và network timeout.

Timeout ở caller không tự dừng underlying task. Cancellation phải đi tới API thực thi, interrupt được xử lý đúng và resource chỉ được trả khi operation không còn sử dụng nó. Retry/backoff cũng tiêu thụ deadline và retry budget; không giữ lock, permit hoặc connection trong lúc retry. Kết hợp bounded queue, admission control, deadline propagation và metrics theo từng phase để request kết thúc có kiểm soát khi runtime bão hòa.
