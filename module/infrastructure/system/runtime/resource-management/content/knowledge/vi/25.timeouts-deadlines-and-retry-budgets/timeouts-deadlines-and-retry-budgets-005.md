# Phân biệt hết thời gian chờ kết quả với dừng thực thi

Một request hết timeout không có nghĩa công việc phía sau đã dừng. Caller có thể đã nhận `TimeoutException` hoặc HTTP 504 trong khi worker vẫn chạy, query vẫn chiếm database connection, socket vẫn đang đọc và buffer vẫn được giữ. Nếu ứng dụng coi timeout là bằng chứng operation đã kết thúc rồi trả resource về pool, task cũ có thể tiếp tục dùng resource mà task mới đã nhận.

Cần phân biệt ba sự kiện:

1. **Caller timeout:** caller ngừng chờ kết quả trong thời hạn cho phép.
2. **Cancellation requested:** ứng dụng gửi yêu cầu hủy operation.
3. **Operation terminated:** công việc thực sự đã dừng và không còn truy cập resource của nó.

Ba sự kiện có thể xảy ra gần nhau, nhưng không đồng nghĩa. Cancellation thường chỉ là yêu cầu best-effort; operation phải hợp tác hoặc API phải có cơ chế abort phù hợp. Resource chỉ được giải phóng khi owner xác nhận operation đã kết thúc hoặc đã được abort an toàn.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là quản lý deadline, cancellation và lifetime của resource khi công việc không kết thúc đúng hạn.

## 1. Timeout không tự dừng operation

Timeout thường giới hạn thời gian caller sẵn sàng chờ một bước. Nó không nhất thiết điều khiển vòng đời của công việc đang chạy.

Ví dụ:

~~~text
T=0 ms      Request bắt đầu DB operation
T=100 ms    Caller deadline hết hạn
T=100 ms    Caller trả timeout cho client
T=100+ ms   DB query vẫn chạy, worker vẫn giữ connection
T=800 ms    Query mới hoàn tất hoặc bị hủy thật sự
T=800 ms    Owner rollback/close connection và release buffer
~~~

Nếu ứng dụng trả connection về pool tại T=100 ms trong khi query còn chạy, một borrower khác có thể nhận connection đang được task cũ sử dụng. Điều này có thể gây concurrent use, transaction state sai hoặc dữ liệu không nhất quán.

Timeout vẫn có giá trị: nó giới hạn thời gian chờ, giúp hệ thống trả kết quả lỗi kịp thời và kích hoạt cancellation policy. Nhưng phải theo dõi riêng trạng thái operation sau khi caller timeout.

## 2. Ba trạng thái cần theo dõi

| Trạng thái | Ý nghĩa | Có thể release resource chưa? |
|---|---|---|
| Waiting | Caller đang chờ kết quả | Chưa |
| Timed out | Caller hết thời gian chờ | Chưa, operation có thể còn chạy |
| Cancellation requested | Đã gửi yêu cầu hủy | Chưa, phải chờ operation dừng |
| Cancelled before start | Task chưa bắt đầu và đã bị loại khỏi execution | Có, nếu task không còn được executor chạy |
| Terminated/completed | Operation đã kết thúc và cleanup hoàn tất | Có |
| Aborted/quiescent | API xác nhận operation đã bị dừng và không còn truy cập resource | Có |

`Future.isDone()` hoặc trạng thái future đã completed không phải lúc nào cũng chứng minh underlying I/O hay remote work đã kết thúc. Với `FutureTask`, `cancel(true)` có thể làm future báo cancelled/done sau khi gửi interrupt, trong khi code bên trong vẫn tiếp tục nếu bỏ qua interrupt. Một future cũng có thể chỉ đại diện cho caller view, trong khi operation thật được quản lý ở component khác.

Nên có một state machine hoặc owner duy nhất ghi nhận lifecycle:

~~~text
CREATED -> RUNNING -> COMPLETED -> CLEANED
                |
                +-> TIMEOUT_OBSERVED
                |        |
                |        +-> CANCEL_REQUESTED
                |                  |
                |                  +-> TERMINATED -> CLEANED
                |                  |
                |                  +-> STILL_RUNNING -> wait/abort policy
                |
                +-> FAILED -> CLEANED
~~~

Timeout là một sự kiện quan sát từ phía caller. Nó không được phép tự chuyển resource owner sang `CLEANED`.

## 3. Phân biệt timeout, deadline và cancellation

- **Timeout:** khoảng thời gian tối đa cho một thao tác hoặc một lần chờ, ví dụ connect timeout 500 ms.
- **Deadline:** thời điểm cuối cùng mà toàn bộ công việc còn được phép tiếp tục, ví dụ request phải hoàn tất trong 2 giây tính từ lúc nhận.
- **Cancellation:** yêu cầu dừng công việc trước khi nó tự hoàn tất.
- **Termination:** trạng thái operation đã thực sự dừng.

Timeout thường được cấu hình riêng cho từng lớp. Deadline là ngân sách chung xuyên qua các lớp. Cancellation là hành động được kích hoạt khi deadline hết hoặc caller không còn cần kết quả.

Ví dụ một request có deadline 3 giây:

| Giai đoạn | Ngân sách dự kiến |
|---|---:|
| Chờ admission/queue | tối đa 300 ms |
| Lấy connection | tối đa 300 ms |
| Query | tối đa 1.200 ms |
| Gọi service khác | tối đa 700 ms |
| Serialize/response và headroom | phần còn lại |

Các giá trị chỉ minh họa. Không cộng các timeout độc lập rồi để tổng vượt deadline. Mỗi bước phải dùng thời gian còn lại của deadline chung.

## 4. Deadline phải được truyền xuyên suốt request

Nếu mỗi tầng tự bắt đầu một timeout mới, request có thể kéo dài hơn nhiều so với SLA:

~~~text
API timeout 2 s
  -> queue timeout 2 s
      -> DB timeout 2 s
          -> HTTP timeout 2 s
~~~

Bốn bước nối tiếp có thể tiêu thụ gần 8 giây. Một deadline chung tránh việc mỗi tầng cấp lại toàn bộ ngân sách.

### 4.1. Dùng monotonic clock để đo thời gian còn lại

Trong một process, dùng `System.nanoTime()` để đo elapsed time và tính deadline tương đối. `System.currentTimeMillis()` là wall clock, có thể nhảy khi đồng bộ thời gian hoặc người quản trị chỉnh clock.

~~~java
long startedAt = System.nanoTime();
long budgetNanos = Duration.ofSeconds(2).toNanos();
long deadlineNanos = startedAt + budgetNanos;

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}

if (remainingNanos() <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

Đây là ví dụ minh họa; trong code thật, đặt các biến trong object request context và kiểm tra overflow khi nhận duration cực lớn. Phép trừ giữa hai giá trị `nanoTime` phù hợp để đo khoảng thời gian trong cùng process với ngân sách nhỏ hơn khoảng wrap-around của counter.

Không truyền trực tiếp giá trị `nanoTime` sang process khác vì mỗi process/máy có origin riêng. Qua network, có thể truyền remaining timeout đã tính ở sender hoặc absolute deadline theo clock thống nhất. Receiver cần trừ thời gian đã trôi qua, áp dụng cap local và tính đến clock skew nếu dùng wall-clock deadline.

### 4.2. API nhận deadline hoặc remaining budget

Một API nội bộ nên nhận deadline/budget rõ ràng:

~~~java
Result loadCustomer(CustomerId id, Deadline deadline);
~~~

Mỗi tầng tính remaining time trước khi bắt đầu bước tiếp theo:

~~~java
Duration remaining = deadline.remaining();
if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestDeadlineExceededException();
}
databaseClient.query(sql, remaining);
~~~

Không tạo deadline mới từ `Duration.ofSeconds(2)` ở mỗi tầng. Nếu cần timeout riêng cho một bước, dùng giá trị nhỏ hơn giữa timeout cấu hình của bước và remaining budget tổng.

## 5. Các lớp timeout có tác dụng khác nhau

| Timeout | Giới hạn điều gì? | Không đảm bảo điều gì? |
|---|---|---|
| Admission timeout | Thời gian chờ được nhận vào hệ thống | Không dừng task đã được nhận |
| Queue wait timeout | Thời gian chờ worker/consumer | Không dừng task đang chạy |
| Pool acquisition timeout | Thời gian chờ connection/resource | Không hủy operation sau khi đã mượn |
| DNS/connect timeout | Thời gian phân giải/kết nối | Không giới hạn toàn bộ request |
| TLS handshake timeout | Thời gian bắt tay TLS | Không dừng xử lý sau handshake |
| Socket/read timeout | Khoảng chờ I/O theo semantics API | Không nhất thiết là tổng thời gian operation |
| Query timeout | Thời gian statement được phép chạy theo driver | Không đảm bảo server đã dừng ngay lập tức |
| Transaction timeout | Lifetime transaction theo framework/database | Không tự dừng mọi code ngoài transaction |
| Request deadline | Ngân sách tổng của request | Không tự cleanup resource |
| Shutdown deadline | Thời gian ứng dụng chờ task kết thúc khi đóng | Không bảo đảm task không hợp tác sẽ tự dừng |

Đọc kỹ semantics của client, driver và framework. Cùng tên `readTimeout` ở hai thư viện có thể có hành vi khác nhau: timeout cho một lần đọc, khoảng không có byte mới, hay tổng thời gian response.

## 6. Java interruption là cơ chế hợp tác

`Thread.interrupt()` đặt interrupt status của thread và có thể đánh thức một số thao tác blocking. Nó không cưỡng bức dừng thread ngay lập tức.

Task cần:

- Kiểm tra interrupt ở các điểm an toàn.
- Dùng API blocking có hỗ trợ interruption khi phù hợp.
- Truyền interruption xuống các bước con có thể hủy.
- Dừng tạo công việc mới sau khi nhận cancellation.
- Cleanup resource trong `finally` hoặc try-with-resources.

### 6.1. Không nuốt InterruptedException

~~~java
void processTasks() {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Task task = queue.take();
            process(task);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        // Thoát vòng đời worker sau khi cleanup cần thiết.
    }
}
~~~

Các phương thức như `BlockingQueue.take()` ném `InterruptedException` và clear interrupt status khi ném. Nếu không thể khai báo throws, thường cần restore interrupt bằng `Thread.currentThread().interrupt()` sau khi đã xử lý cleanup. Không bắt exception rồi tiếp tục vòng lặp như chưa có gì xảy ra.

### 6.2. Cancellation-aware task

~~~java
Result process(Input input) throws InterruptedException {
    try (InputStream stream = openStream(input)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }

            int count = readNextChunk(stream);
            if (count < 0) {
                break;
            }
            processChunk();
        }
        return buildResult();
    }
}
~~~

Ví dụ chỉ phản ứng ở các checkpoint. Nếu `readNextChunk()` bị block trong một API không hỗ trợ interrupt, vòng lặp không thể kiểm tra trạng thái cho tới khi lời gọi đó trở về. Cần timeout hoặc close/abort handle theo contract của API để đánh thức I/O.

## 7. Future.get(timeout) không tự cancel task

Với `ExecutorService`, `Future.get(timeout, unit)` giới hạn thời gian caller chờ kết quả. Khi hết hạn, nó ném `TimeoutException`; task có thể vẫn chạy.

~~~java
Future<Result> future = executor.submit(() -> performOperation());

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Gửi yêu cầu interrupt; không chứng minh task đã dừng.
    throw new ServiceTimeoutException(timeout);
}
~~~

`cancel(true)` yêu cầu interrupt thread đang chạy nếu implementation có thể làm vậy. Task phải hợp tác; nếu nó bỏ qua interrupt hoặc đang gọi native/remote operation không thể hủy, công việc có thể tiếp tục.

`cancel(false)` không yêu cầu interrupt task đang chạy. Nếu task chưa bắt đầu, cancellation có thể ngăn nó được thực thi; nếu đã chạy, task có thể tiếp tục.

Với `ThreadPoolExecutor`, một `FutureTask` đã cancel nhưng còn nằm trong work queue có thể tiếp tục giữ payload/captured object cho tới khi worker lấy nó ra. Có thể dùng `remove(task)` hoặc `purge()` khi phù hợp để dọn cancelled task khỏi queue. Nếu task đã reserve connection, buffer hoặc permit trước khi submit, chỉ cleanup reservation sau khi xác nhận task sẽ không còn được chạy; task đang chạy phải tự cleanup trong owner scope.

### 7.1. Giải phóng resource trong owner task

~~~java
Result executeWithTimeout() throws InterruptedException, ExecutionException {
    Callable<Result> task = () -> {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(SQL)) {
            statement.setQueryTimeout(2);
            return executeQuery(statement);
        }
    };

    Future<Result> future = executor.submit(task);
    try {
        return future.get(3, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new ServiceTimeoutException(timeout);
    }
}
~~~

Khi interrupt được xử lý và task thoát khỏi scope, try-with-resources đóng statement/connection. Nếu driver không phản ứng với interrupt và query còn chạy, task vẫn giữ resource cho tới khi driver/API kết thúc hoặc được abort an toàn. Caller timeout không được tự close connection mà task đang sử dụng.

## 8. CompletableFuture timeout không đồng nghĩa hủy supplier

`CompletableFuture.orTimeout()` hoàn tất future bằng `TimeoutException` nếu quá hạn. Nó không tự bảo đảm supplier đang chạy trong executor bị interrupt hoặc dừng.

`completeOnTimeout()` cũng chỉ hoàn tất future bằng giá trị fallback khi quá hạn; underlying operation có thể vẫn chạy.

Nếu future được chia sẻ giữa nhiều caller, một caller timeout không nên tự ý cancel operation chung khi caller khác vẫn cần kết quả.

### 8.1. Tách caller view khỏi shared operation

~~~java
CompletableFuture<Result> sharedOperation = loadOnce();

CompletableFuture<Result> callerView = new CompletableFuture<>();
sharedOperation.whenComplete((value, failure) -> {
    if (failure != null) {
        callerView.completeExceptionally(failure);
    } else {
        callerView.complete(value);
    }
});

return callerView.orTimeout(500, TimeUnit.MILLISECONDS);
~~~

Timeout chỉ hoàn tất `callerView`; nó không trực tiếp hoàn tất hoặc cancel `sharedOperation`. Caller có thể ngừng chờ riêng mình trong khi operation chung tiếp tục cho caller khác hoặc để warm cache. Nếu muốn hủy shared operation khi không còn waiter, cần waiter count và một policy đồng bộ để xác nhận không còn consumer phụ thuộc.

## 9. I/O cần cơ chế hủy theo API cụ thể

Không phải mọi blocking call đều dừng khi thread bị interrupt:

- `Socket` cổ điển có thể được đánh thức bằng cách đóng socket, nhưng việc close phải do owner phối hợp để tránh đóng resource đang được dùng hợp lệ ở nơi khác.
- `SocketChannel` và một số channel hỗ trợ interruption theo semantics riêng; interruption có thể đóng channel và ném `ClosedByInterruptException`.
- Async channel dùng completion/cancellation API; phải chờ operation đạt trạng thái kết thúc trước khi recycle buffer.
- HTTP client có thể cung cấp request cancellation handle, nhưng cần xác minh nó dừng exchange, body publisher/subscriber và socket ở mức nào.
- File/network native call hoặc thư viện bên thứ ba có thể không phản ứng với Java interrupt.

Đóng resource để hủy I/O chỉ an toàn khi cancellation owner kiểm soát lifecycle của resource đó. Không đóng một socket dùng chung bởi nhiều request chỉ vì một caller timeout.

## 10. Database query timeout và Statement.cancel

JDBC có `Statement.setQueryTimeout(seconds)` và `Statement.cancel()`, nhưng hành vi thực tế phụ thuộc driver và database. Query timeout yêu cầu driver hủy statement khi vượt ngưỡng; không phải bảo đảm mọi database dừng tức thì hoặc transaction tự rollback theo đúng mong muốn nghiệp vụ.

Quy trình thường cần:

1. Đặt query timeout nhỏ hơn remaining request deadline.
2. Khi deadline hết, yêu cầu `Statement.cancel()` nếu driver hỗ trợ.
3. Chờ execute/cancel hoàn tất theo contract driver.
4. Rollback transaction nếu trạng thái transaction yêu cầu.
5. Close statement và connection từ owner scope.
6. Theo dõi pool active count và database session/query state.

Không giả định caller thread gọi `cancel()` là query đã dừng. Nếu driver không phản hồi, cần timeout tầng network/driver và cơ chế bảo vệ connection pool; không recycle connection đang có operation chưa kết thúc.

## 11. Remote timeout có thể để lại side effect

Một HTTP request gửi lệnh thanh toán hoặc tạo đơn có thể timeout ở client trong khi server đã thực hiện xong nhưng response bị mất. Client không biết operation thất bại hay thành công.

Đây là **outcome unknown**, không phải bằng chứng server chưa thực hiện.

~~~text
Client sends POST /payments
          |
          v
Server commits payment
          |
          v
Response lost / client timeout
          |
          v
Client sees timeout, server side effect already happened
~~~

Nếu client retry mù, có thể tạo thanh toán hoặc đơn hàng trùng. Với operation có side effect:

- Dùng idempotency key hoặc operation ID ổn định qua các lần retry.
- Cho phép client tra cứu trạng thái operation sau timeout.
- Thiết kế server lưu kết quả theo idempotency key trong transaction phù hợp.
- Không đổi idempotency key mỗi lần retry cùng một logical operation.
- Phân biệt lỗi trước khi gửi request với timeout sau khi request có thể đã tới server.

Cancellation của HTTP client thường chỉ ngừng chờ hoặc đóng transport phía client. Nó không thể rollback side effect đã commit ở server.

## 12. Resource ownership khi timeout và cancellation

Mỗi operation phải có owner chịu trách nhiệm kết thúc resource lifecycle:

| Resource | Owner | Chỉ release khi |
|---|---|---|
| JDBC connection | Task/transaction scope | Statement/query kết thúc, rollback/commit phù hợp và close |
| HTTP response body | Request exchange/body consumer | Body đã consume hoặc exchange được abort theo contract |
| Socket/channel | Component sở hữu channel | I/O đã dừng và không còn borrower hợp lệ |
| ByteBuffer/ByteBuf | Pipeline stage hoặc reference owner | Async I/O/consumer đã hoàn tất; reference của owner được release |
| Queue task payload | Queue/worker theo handoff contract | Task hoàn tất, bị drop hoặc bị cancel trước khi chạy |
| Semaphore permit | Operation đã reserve permit | Operation kết thúc hoặc reservation được hủy trước khi start |

Timeout handler không nên tự release các resource thuộc operation đang chạy. Nó gửi cancellation signal; owner task thực hiện cleanup sau khi dừng. Nếu operation không thể hủy, giữ resource trong giới hạn riêng, đánh dấu orphan/in-flight và áp dụng admission control để không tạo vô hạn công việc mồ côi.

### 12.1. Cancellation phải idempotent

Timeout, client disconnect, shutdown và operator cancel có thể xảy ra gần như đồng thời. Cancellation path cần an toàn khi được gọi nhiều lần:

- Chỉ một transition đổi operation sang cancellation requested.
- Chỉ một owner thực hiện cleanup.
- Completion sau cancellation không release lần hai.
- Resource đã dispose không được dùng lại.
- Callback đến muộn phải nhận biết operation đã terminal.

Có thể dùng atomic state transition hoặc một cancellation coordinator. Tránh nhiều callback độc lập cùng gọi `close()` trên resource không hỗ trợ idempotent close.

## 13. Orphan work: caller đã rời đi nhưng task vẫn chạy

Orphan work là operation vẫn tiêu thụ tài nguyên dù không còn caller cần kết quả. Nó có thể tiếp tục chiếm:

- Worker thread hoặc virtual thread.
- JDBC connection hoặc HTTP connection.
- Socket, file descriptor và native buffer.
- Heap object, request context và tracing span.
- Downstream concurrency và rate limit.

Theo dõi số operation đã timeout nhưng vẫn chạy, tuổi của chúng và resource đang giữ. Nếu orphan work tăng, tăng timeout hoặc retry sẽ làm sự cố nặng hơn.

Các biện pháp:

- Hạn chế số operation in-flight và orphan cùng lúc.
- Propagate cancellation xuống các tầng có hỗ trợ.
- Đặt timeout riêng cho từng blocking dependency.
- Dùng bulkhead để cô lập dependency chậm.
- Không khởi chạy retry mới khi attempt cũ vẫn chưa kết thúc nếu không có idempotency/hedging policy.
- Alert khi operation vượt deadline nhưng vẫn giữ resource quá lâu.

## 14. Retry budget phải nằm trong deadline tổng

Retry là một operation mới hoặc attempt mới sau lỗi. Mỗi attempt tiêu thụ thời gian, connection, thread, buffer và downstream capacity. Nếu không giới hạn, retry có thể làm backend đang lỗi nhận nhiều tải hơn.

Một retry policy nên có:

- **Max attempts:** số lần thử tối đa, tính cả attempt đầu.
- **Max elapsed time:** tổng thời gian tối đa dành cho operation.
- **Per-attempt timeout:** giới hạn từng lần gọi.
- **Backoff:** thời gian chờ tăng dần giữa các lần thử.
- **Jitter:** phân tán retry giữa các client.
- **Retryable error set:** chỉ retry lỗi được xác định là tạm thời.
- **Retry budget:** quota hoặc tỷ lệ retry trong một khoảng thời gian.
- **Idempotency:** bảo vệ side effect khi outcome không rõ.

Tổng retry phải kết thúc trước deadline caller. Nếu remaining time không đủ cho backoff cộng một attempt hữu ích, dừng retry và trả lỗi.

### 14.1. Tính remaining budget trước mỗi attempt

~~~java
Result callWithDeadline(Deadline deadline) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new RequestDeadlineExceededException();
        }

        Duration attemptTimeout = min(remaining, PER_ATTEMPT_TIMEOUT);
        try {
            return remoteCall(attemptTimeout);
        } catch (RetryableException failure) {
            if (attempt == MAX_ATTEMPTS) {
                throw failure;
            }

            Duration delay = backoffWithJitter(attempt);
            if (delay.compareTo(deadline.remaining()) >= 0) {
                throw new RequestDeadlineExceededException(failure);
            }
            sleepInterruptibly(delay);
        }
    }
    throw new IllegalStateException("unreachable");
}
~~~

Đây là pseudocode: `Deadline`, `min`, `backoffWithJitter` và `sleepInterruptibly` là helper của ứng dụng. `remoteCall` phải thực sự nhận và áp dụng attempt timeout; chỉ đặt timeout ở vòng lặp caller không dừng operation bên trong.

### 14.2. Không retry mọi timeout

Timeout có thể xảy ra trước khi request được gửi, trong lúc kết nối, sau khi server nhận request hoặc sau khi server commit side effect. Chỉ retry tự động khi:

- Lỗi được xác định là transient.
- Operation idempotent hoặc có idempotency key.
- Attempt cũ đã kết thúc hoặc policy cho phép overlap có kiểm soát.
- Còn deadline và retry budget.
- Backend không ở trạng thái cần load shedding/circuit open.

Không retry validation error, authentication/configuration error hoặc lỗi nghiệp vụ không thể tự hồi phục.

## 15. Hedged request không phải retry miễn phí

Hedging gửi một bản request thứ hai khi request đầu chậm, nhằm giảm tail latency. Nhưng request đầu có thể vẫn chạy; cả hai attempt có thể đồng thời tiêu thụ connection, CPU và backend capacity.

Chỉ cân nhắc hedging khi:

- Operation idempotent.
- Có giới hạn số hedge đồng thời và tỷ lệ request được hedge.
- Hủy attempt thua cuộc và chờ xác nhận kết thúc trước khi release resource.
- Backend còn headroom; không hedge khi đang quá tải.
- Kết quả được chọn theo một policy rõ và side effect không bị thực hiện hai lần.

Hedging có thể cải thiện latency ở hệ thống còn capacity, nhưng có thể khuếch đại overload khi downstream đã chậm.

## 16. Shutdown và cancellation toàn hệ thống

Khi ứng dụng shutdown:

1. Ngừng nhận request/task mới.
2. Đánh dấu deadline mới không được cấp.
3. Yêu cầu cancellation cho task vượt shutdown deadline.
4. Chờ task hợp tác dừng trong grace period.
5. Đóng dependency/client theo thứ tự để unblock I/O nếu API hỗ trợ.
6. Drain queue và cleanup task chưa chạy.
7. Chỉ dispose resource dùng chung sau khi các borrower đã dừng.
8. Ghi nhận task/resource còn sống sau deadline shutdown.

`ExecutorService.shutdownNow()` gửi interrupt tới task đang chạy và trả về danh sách task chưa bắt đầu; nó không bảo đảm mọi task đang chạy đã kết thúc. Ứng dụng phải cleanup các task còn trong queue và chờ termination theo deadline.

Không đóng pool/socket dùng chung quá sớm trong khi worker vẫn có thể dùng chúng, trừ khi việc đóng đó là cơ chế abort được thiết kế và worker xử lý lỗi tương ứng.

## 17. Metrics để phân biệt timeout với operation còn chạy

| Metric | Câu hỏi trả lời |
|---|---|
| Caller timeout count | Bao nhiêu caller hết thời gian chờ? |
| Cancellation requested count | Bao nhiêu operation đã nhận yêu cầu hủy? |
| Cancellation success/latency | Bao nhiêu operation thực sự dừng và mất bao lâu? |
| Timed-out but running | Có bao nhiêu operation vẫn chạy sau caller timeout? |
| Orphan age | Operation mồ côi lâu nhất đã chạy bao lâu? |
| In-flight operations | Bao nhiêu operation đang thực thi? |
| Resource held after timeout | Connection/buffer/socket nào vẫn bị giữ? |
| Interrupt ignored/late completion | Task có bỏ qua interrupt hoặc hoàn tất muộn không? |
| Queue age/depth | Task đã chờ bao lâu và có bao nhiêu task pending? |
| Retry attempts/budget | Retry có đang khuếch đại tải không? |
| Dependency timeout | Timeout xảy ra ở admission, pool, connect, query hay read? |

Theo dõi timeout theo dependency và phase. Một metric `request_timeout_total` đơn lẻ không cho biết operation đã dừng hay chưa. Không dùng request ID hoặc exception message làm metric label có cardinality cao; dùng trace/log có sampling để liên kết operation cụ thể.

## 18. Quy trình điều tra timeout nhưng tài nguyên vẫn bận

1. Xác định caller timeout ở phase nào: queue, pool acquire, connect, query, read hay tổng deadline.
2. Tìm operation ID và xác định worker/future/I/O operation còn chạy không.
3. Kiểm tra cancellation đã được gửi hay chưa.
4. Xác minh API cancellation có hỗ trợ interrupt/cancel/abort thật không.
5. Lấy thread dump để xem task đang chạy, block hoặc bỏ qua interrupt.
6. Đối chiếu JDBC pool active, socket, buffer và executor metrics.
7. Kiểm tra owner nào có trách nhiệm close/rollback/release.
8. Kiểm tra retry có tạo attempt mới khi attempt cũ vẫn còn chạy không.
9. Kiểm tra remote side effect có outcome unknown và cần idempotency key không.
10. Giới hạn orphan concurrency và admission nếu resource vẫn bị giữ.
11. Sửa cancellation propagation hoặc timeout ở dependency phù hợp.
12. Xác nhận operation thực sự dừng, cleanup hoàn tất và resource metrics trở về baseline.

Không kết luận cancellation thành công chỉ vì caller đã nhận timeout hoặc future đã completed exceptionally. Cần bằng chứng operation không còn thực thi và resource đã được owner thu hồi.

## 19. Load test và fault test

Kiểm thử các tình huống:

1. Caller timeout trong khi task CPU-bound đang chạy.
2. Caller timeout trong khi task block ở queue hoặc lock.
3. Socket read timeout nhưng peer vẫn giữ connection.
4. JDBC query timeout với driver/database chậm phản hồi cancel.
5. HTTP client cancel sau khi server có thể đã commit side effect.
6. `Future.cancel(true)` với task hợp tác và task bỏ qua interrupt.
7. `CompletableFuture.orTimeout()` trong khi supplier vẫn chạy.
8. Shared future có nhiều waiter; một waiter timeout/cancel.
9. Retry trong khi attempt trước chưa kết thúc.
10. Shutdown khi queue còn task và I/O đang pending.
11. Cancellation và completion callback xảy ra đồng thời.
12. Backend phục hồi sau một đợt timeout lớn.

Đo caller latency, operation termination latency, orphan count/age, pool active, pending queue, direct memory, retry rate và downstream concurrency. Xác nhận không có double release, connection bị dùng lại khi query còn chạy hoặc buffer bị recycle trước completion.

## 20. Những sai lầm thường gặp

1. **Coi timeout là cancellation:** caller dừng chờ nhưng operation còn chạy.
2. **Coi cancellation request là termination:** interrupt/cancel thường best-effort.
3. **Release resource ngay khi caller timeout:** task cũ có thể vẫn sử dụng resource.
4. **Tin `Future.isDone()` chứng minh I/O đã dừng:** future có thể chỉ đại diện caller view.
5. **Nuốt InterruptedException:** task không hợp tác với cancellation.
6. **Giả định mọi blocking I/O đều interruptible:** phải xem contract driver/client/channel.
7. **Dùng `orTimeout()` để dừng supplier:** future timeout không tự hủy underlying computation.
8. **Caller hủy shared future:** làm ảnh hưởng caller khác.
9. **Retry timeout không idempotency:** side effect có thể được thực hiện hai lần.
10. **Mỗi tầng reset timeout:** tổng latency vượt deadline request.
11. **Không tính queue wait vào deadline:** task đã hết hạn vẫn chiếm worker.
12. **Không đo orphan work:** thread/connection vẫn bận sau khi client rời đi.
13. **Đóng socket dùng chung từ timeout handler:** request khác bị ảnh hưởng.
14. **ShutdownNow rồi giả định mọi task đã dừng:** task có thể bỏ qua interrupt.
15. **Hedging khi backend quá tải:** nhân đôi công việc và khuếch đại sự cố.

## 21. Checklist timeout, deadline và dừng thực thi

- Phân biệt caller timeout, cancellation requested và operation terminated.
- Mỗi operation có owner rõ cho resource và cleanup.
- Deadline tổng được truyền xuyên qua các tầng.
- Remaining time được tính bằng monotonic clock trong process.
- Timeout từng phase không vượt remaining deadline.
- Queue wait và pool acquisition được tính vào deadline.
- Task xử lý interruption và không nuốt `InterruptedException`.
- I/O cancellation dùng API phù hợp với driver/client/channel.
- `Future.get(timeout)` và `CompletableFuture.orTimeout()` không bị hiểu nhầm là dừng operation.
- Shared operation tách caller view và cancellation policy theo waiter.
- Connection/buffer/socket chỉ release sau khi operation kết thúc hoặc abort an toàn.
- Remote side effect có idempotency key và trạng thái tra cứu khi outcome unknown.
- Retry có max attempts, max elapsed time, backoff, jitter và retry budget.
- Không retry attempt mới vô hạn khi attempt cũ còn chạy.
- Shutdown drain task chưa chạy và chờ task đang chạy trong deadline.
- Metrics theo dõi timed-out-but-running, cancellation latency và resource held after timeout.
- Load test bao gồm interrupt ignored, slow I/O, shared future, retry và shutdown race.

Timeout giới hạn thời gian chờ; cancellation yêu cầu công việc dừng; termination xác nhận công việc đã dừng. Khi deadline được truyền xuyên suốt, task hợp tác với interruption hoặc API abort, resource chỉ được owner giải phóng sau completion thực tế và retry nằm trong ngân sách, ứng dụng tránh được orphan work, resource reuse sai thời điểm và retry storm.
