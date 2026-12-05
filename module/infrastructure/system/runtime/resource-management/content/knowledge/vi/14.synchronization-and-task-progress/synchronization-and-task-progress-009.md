# Tránh chờ vòng tròn giữa lock, queue và connection pool

Một ứng dụng đa luồng có thể bị deadlock dù từng thành phần riêng lẻ đều hoạt động đúng. Một thread giữ lock rồi chờ database connection; thread khác giữ connection rồi chờ lock đó. Một consumer giữ lock khi chờ queue có dữ liệu, trong khi producer cần chính lock ấy để enqueue. Một nhóm worker chiếm hết executor rồi chờ task con được submit vào cùng executor. Các trường hợp này có chung một đặc điểm: thread đang giữ một tài nguyên cần thiết cho thread khác, đồng thời chờ tài nguyên mà thread khác đang giữ.

Để xử lý, cần nhìn toàn bộ chuỗi phụ thuộc giữa thread và tài nguyên, thay vì chỉ xem một lock hoặc một connection pool. Wait-for graph giúp biểu diễn ai đang giữ gì và đang chờ gì. Từ đó có thể loại bỏ việc giữ tài nguyên khi chờ, chuẩn hóa thứ tự acquire, đặt timeout/deadline, giới hạn queue và concurrency, đồng thời thu thập thread dump cùng metric của từng pool.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là tránh vòng chờ giữa lock, queue, executor và database connection để tác vụ có thể tiến triển hoặc thất bại có kiểm soát.

## 1. Chờ vòng tròn là gì?

Chờ vòng tròn xảy ra khi một nhóm thread tạo thành chu trình phụ thuộc. Mỗi thread đang đợi một tài nguyên hoặc điều kiện chỉ có thể được giải phóng/tạo ra bởi thread khác trong cùng chu trình.

Ví dụ đơn giản với hai lock:

- Thread A giữ lock X và chờ lock Y.
- Thread B giữ lock Y và chờ lock X.
- A không thể tiếp tục để nhả X; B không thể tiếp tục để nhả Y.

Đây là deadlock cổ điển. Trong ứng dụng thực tế, tài nguyên trong chu trình không chỉ là lock. Nó có thể là:

- Slot worker trong executor.
- Một phần tử hoặc chỗ trống trong bounded queue.
- Database connection từ pool.
- Permit của semaphore.
- Socket/response body hoặc file handle.
- Transaction lock ở database.
- Condition hoặc callback cần thread khác đánh thức.

Một chu trình có thể đi qua nhiều lớp: thread giữ application lock, chờ connection pool; connection đang được giữ bởi transaction khác; transaction đó lại gọi code cần application lock. Không nhìn được cả chu trình thì rất dễ sửa nhầm chỗ.

## 2. Wait-for graph: biểu diễn thread và tài nguyên

Wait-for graph là đồ thị mô tả quan hệ giữ và chờ:

- Nút thread biểu diễn một tác vụ đang chạy.
- Nút tài nguyên biểu diễn lock, permit, connection, queue slot hoặc worker capacity.
- Cạnh từ thread tới tài nguyên biểu diễn thread đang chờ tài nguyên.
- Cạnh từ tài nguyên tới thread biểu diễn tài nguyên đang được thread giữ hoặc chiếm.

Khi đồ thị có chu trình chờ không thể phá vỡ bằng tiến triển độc lập, hệ thống có nguy cơ deadlock.

Ví dụ: hai thread cùng cần lock và database connection.

~~~text
Thread A --holds--> AppLock
Thread A --waits--> DB connection
DB connection --held by--> Thread B
Thread B --waits--> AppLock
~~~

Chu trình là:

~~~text
Thread A -> DB connection -> Thread B -> AppLock -> Thread A
~~~

Tăng số worker hoặc tăng queue capacity không nhất thiết phá được chu trình. Cần bỏ một cạnh chờ, thay đổi thứ tự acquire hoặc không giữ tài nguyên này khi chờ tài nguyên khác.

### 2.1. Bốn điều kiện thường dẫn tới deadlock

Deadlock cổ điển có thể xuất hiện khi đồng thời có:

1. **Mutual exclusion:** một tài nguyên chỉ có một owner tại một thời điểm.
2. **Hold and wait:** thread giữ tài nguyên này trong khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị thu hồi cưỡng bức an toàn từ owner.
4. **Circular wait:** tồn tại chu trình thread chờ lẫn nhau.

Thiết kế có thể ngăn deadlock bằng cách phá ít nhất một điều kiện. Ví dụ, không giữ lock khi chờ connection sẽ phá hold-and-wait giữa hai loại tài nguyên. Áp dụng thứ tự lock nhất quán sẽ phá circular-wait trong nhóm lock đó.

Không phải mọi hệ thống bị chậm đều có deadlock. Cần phân biệt deadlock với starvation, livelock, pool exhaustion và overload.

## 3. Phân biệt deadlock, starvation, livelock và pool exhaustion

| Hiện tượng | Dấu hiệu | Nguyên nhân thường gặp |
|---|---|---|
| Deadlock | Một nhóm thread chờ nhau vô thời hạn; có chu trình phụ thuộc | Lock order ngược, giữ tài nguyên khi chờ tài nguyên khác |
| Starvation | Một thread/task không bao giờ được cấp tài nguyên hoặc worker | Fairness thấp, tác vụ dài chiếm capacity, ưu tiên không phù hợp |
| Livelock | Các thread vẫn hoạt động nhưng liên tục nhường/rollback và không hoàn tất | Retry hoặc backoff đồng bộ, tranh chấp lặp lại |
| Pool exhaustion | Tất cả connection/worker/permit đang bị chiếm; tác vụ mới chờ hoặc bị từ chối | Capacity nhỏ hơn nhu cầu, resource giữ quá lâu hoặc leak |
| Overload | Arrival rate vượt khả năng xử lý; queue và latency tăng | Không có admission control, retry khuếch đại tải |

Pool exhaustion có thể dẫn tới deadlock nếu các owner của connection đang chờ một điều kiện chỉ được giải phóng bởi task đang chờ connection. Nhưng pool đầy tự nó chưa chứng minh có deadlock; có thể chỉ là tải vượt capacity hoặc query chậm.

Starvation cũng không nhất thiết có chu trình. Ví dụ một task ưu tiên thấp liên tục bị task ưu tiên cao chiếm worker. Livelock khác deadlock ở chỗ thread vẫn hoạt động nhưng không tạo tiến triển hữu ích.

## 4. Vòng chờ giữa application lock và database connection

Một lỗi thiết kế phổ biến là giữ application lock trong lúc lấy connection hoặc chạy query.

### 4.1. Ví dụ tạo vòng chờ

Giả sử có hai thread:

- Thread A lấy stateLock, sau đó gọi repository và chờ connection.
- Thread B đã lấy connection trong transaction, sau đó gọi service cần stateLock.

Đồ thị:

~~~text
Thread A: holds stateLock -> waits for DB connection
Thread B: holds DB connection -> waits for stateLock
~~~

Nếu pool không còn connection khác và B không thể nhả connection trước khi lấy lock, A và B có thể chờ nhau vô thời hạn.

### 4.2. Không giữ lock trong lúc truy cập database

Tránh mẫu:

~~~java
synchronized (stateLock) {
    updateLocalState();
    repository.save(entity); // Có thể chờ connection hoặc query.
}
~~~

Phần database call có thể block do pool hết connection, network, lock wait hoặc query chậm. Trong thời gian đó, mọi thread cần stateLock đều bị chặn.

Ưu tiên tách phần đọc/cập nhật trạng thái trong lock khỏi I/O:

~~~java
Entity snapshot;
synchronized (stateLock) {
    updateLocalState();
    snapshot = createSnapshot();
}

repository.save(snapshot);
~~~

Ví dụ giả định snapshot là bản sao bất biến hoặc không còn bị sửa đồng thời sau khi rời critical section. Nếu trạng thái trong bộ nhớ và database phải thay đổi nguyên tử, cần dùng transaction/outbox hoặc một giao thức đồng bộ rõ ràng; không kéo dài application lock qua network call để giả lập tính nguyên tử.

### 4.3. Không giữ connection khi chờ application lock hoặc remote service

Tương tự, tránh lấy connection rồi gọi HTTP hoặc chờ một lock không liên quan trước khi commit/rollback. Connection bị giữ trong suốt thời gian chờ sẽ làm pool mất capacity.

Một transaction nên:

1. Lấy connection trong phạm vi ngắn.
2. Thực hiện query/update cần thiết.
3. Commit hoặc rollback.
4. Đóng connection để trả về pool.
5. Thực hiện công việc không cần transaction sau đó.

Nếu cần gửi message sau khi transaction commit, cân nhắc transactional outbox: ghi sự kiện vào bảng outbox trong cùng transaction, sau đó worker riêng publish message. Cách này tránh giữ connection và transaction trong lúc chờ broker/network.

## 5. Vòng chờ giữa queue và lock

BlockingQueue có thể chờ khi queue rỗng (take) hoặc đầy (put). Các thao tác này có thể block lâu. Nếu gọi chúng trong khi giữ lock mà producer/consumer cũng cần lock đó, ứng dụng có thể tạo deadlock.

### 5.1. Consumer giữ lock khi chờ queue rỗng

Mẫu nguy hiểm:

~~~java
synchronized (stateLock) {
    Item item = queue.take();
    process(item);
}
~~~

Nếu queue đang rỗng, consumer giữ stateLock trong khi chờ item. Producer cần cùng lock để cập nhật trạng thái và enqueue item; producer không thể đưa item vào queue để đánh thức consumer.

### 5.2. Producer giữ lock khi chờ queue đầy

Một biến thể khác:

~~~java
synchronized (stateLock) {
    updateState();
    queue.put(item);
}
~~~

Nếu queue đầy và consumer cần stateLock trước khi lấy item, producer giữ lock chờ chỗ trống còn consumer chờ lock để tạo chỗ trống. Đây là vòng chờ giữa lock và queue capacity.

### 5.3. Thực hiện thao tác queue bên ngoài critical section

Với queue thread-safe, thường không cần bọc put, take, offer hoặc poll bằng cùng một application lock. Tạo dữ liệu cần gửi trong critical section ngắn, sau đó enqueue bên ngoài:

~~~java
Event event;
synchronized (stateLock) {
    event = createImmutableEventFromCurrentState();
}

if (!queue.offer(event, 100, TimeUnit.MILLISECONDS)) {
    handleQueueFull(event);
}
~~~

Ở phía consumer, lấy item trước rồi mới vào lock nếu xử lý cần cập nhật shared state:

~~~java
Item item = queue.poll(100, TimeUnit.MILLISECONDS);
if (item != null) {
    synchronized (stateLock) {
        applyToState(item);
    }
}
~~~

Nếu queue đầy và enqueue thất bại, cần chính sách rõ ràng: từ chối, retry có giới hạn, ghi vào durable store hoặc áp dụng backpressure. Không đánh dấu một sự kiện đã publish trong shared state trước khi chắc chắn có thể giao nó, trừ khi có cơ chế rollback/outbox phù hợp.

## 6. Vòng chờ giữa executor worker và task con

Executor có số worker hữu hạn. Nếu tất cả worker đang chạy task cha, và mỗi task cha submit task con vào cùng executor rồi block chờ Future.get(), task con không có worker để chạy.

Ví dụ với pool hai worker:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Callable<Integer> parent = () -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get();
};

Future<Integer> first = pool.submit(parent);
Future<Integer> second = pool.submit(parent);
~~~

Hai worker đều chạy task cha và chờ task con. Hai task con nằm trong queue, nhưng không còn worker rảnh. Đây là thread-pool starvation/deadlock do capacity, dù không có monitor lock nào bị khóa.

### 6.1. Dùng composition thay cho blocking get

Với CompletableFuture, ghép các stage thay vì block worker để chờ task con:

~~~java
CompletableFuture<Integer> child =
        CompletableFuture.supplyAsync(() -> 42, pool);

CompletableFuture<String> result =
        child.thenApply(value -> "result=" + value);
~~~

Trong ứng dụng thực tế, tạo các future theo đúng quan hệ dữ liệu và truyền executor rõ ràng cho stage async. Không gọi get() hoặc join() bên trong mọi worker chỉ để đợi task được submit vào cùng pool.

Các stage không có hậu tố Async có thể chạy trên thread hoàn tất stage trước. Nếu callback thực hiện blocking hoặc CPU work dài, hãy chỉ định executor phù hợp bằng các stage async có executor.

### 6.2. Tách pool không phải lúc nào cũng đủ

Tách task cha và task con sang hai executor có thể phá starvation do worker slots, nhưng vẫn cần giới hạn queue, timeout và dependency. Nếu task cha giữ connection hoặc lock trong lúc chờ task con, chu trình vẫn có thể tồn tại qua pool khác.

Hãy vẽ toàn bộ wait-for graph sau khi tách pool. Mục tiêu là bỏ quan hệ giữ tài nguyên trong lúc chờ, không chỉ di chuyển điểm chờ sang executor khác.

## 7. Thứ tự acquire lock nhất quán

Nếu một thao tác bắt buộc cần nhiều lock cùng lúc, mọi code path phải lấy chúng theo cùng một thứ tự toàn cục.

Ví dụ, chuyển tiền giữa hai account. Nếu một thread khóa account A rồi B, trong khi thread khác khóa B rồi A, hai thao tác có thể deadlock.

~~~java
void transfer(Account from, Account to, long amount) {
    if (from == to) {
        return;
    }

    Account first = from.id() < to.id() ? from : to;
    Account second = from.id() < to.id() ? to : from;

    first.lock().lock();
    try {
        second.lock().lock();
        try {
            from.debit(amount);
            to.credit(amount);
        } finally {
            second.lock().unlock();
        }
    } finally {
        first.lock().unlock();
    }
}
~~~

Ví dụ giả định ID duy nhất và ổn định. Mọi đường code khóa hai account phải dùng cùng quy tắc thứ tự. Dùng try/finally để bảo đảm nhả lock cả khi logic ném exception.

Với nhiều loại lock, định nghĩa thứ tự rõ ràng trong tài liệu thiết kế và review code. Không tự ý thêm một lock mới vào giữa thứ tự đã có. Nếu có thể, giảm số lock phải giữ cùng lúc bằng immutable snapshot, atomic update, actor/message passing hoặc chia critical section.

## 8. Dùng tryLock và timeout có deadline

synchronized không có API timeout để thử lấy monitor. Nếu cần timeout hoặc hủy chờ, ReentrantLock cung cấp tryLock và lockInterruptibly.

~~~java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new TimeoutException("Không lấy được lock trong thời hạn");
}
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

Timeout không tự sửa thiết kế có vòng chờ. Nó biến một chờ vô hạn thành thất bại có kiểm soát nếu mọi tầng xử lý timeout và giải phóng tài nguyên đúng cách.

### 8.1. Dùng một deadline chung

Không cấp một timeout mới đầy đủ cho mỗi bước vì tổng thời gian có thể vượt SLA. Tạo deadline từ System.nanoTime() và tính thời gian còn lại trước mỗi lần chờ:

~~~java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(500);

long remaining = deadline - System.nanoTime();
if (remaining <= 0 ||
        !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Hết deadline khi chờ lock");
}
try {
    remaining = deadline - System.nanoTime();
    if (remaining <= 0 ||
            !dbPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
        throw new TimeoutException("Hết deadline khi chờ DB permit");
    }
    try {
        executeDatabaseWork();
    } finally {
        dbPermits.release();
    }
} finally {
    lock.unlock();
}
~~~

Đoạn code minh họa cách truyền một deadline qua nhiều bước, nhưng vẫn giữ lock trong lúc chờ DB permit. Trong thiết kế production, nên bỏ việc lồng hai tài nguyên này nếu có thể; ví dụ này chỉ cho thấy timeout tổng thể. Tốt hơn là lấy snapshot dưới lock, nhả lock, rồi acquire permit và truy cập database.

System.nanoTime() phù hợp đo khoảng thời gian vì không phụ thuộc đồng hồ lịch. Không dùng currentTimeMillis() để tính timeout tương đối nếu đồng hồ hệ thống có thể được điều chỉnh.

### 8.2. Timeout ở từng lớp

Đặt timeout phù hợp cho:

- tryLock khi cần lock.
- Semaphore.tryAcquire khi cần permit.
- BlockingQueue.offer/poll khi cần enqueue/dequeue.
- Connection acquisition trong database pool.
- Query/statement timeout ở database.
- Connect/read/response timeout ở HTTP/socket client.
- Future.get(timeout, unit) nếu caller phải chờ kết quả.
- Shutdown executor và chờ worker kết thúc.

Timeout tầng ngoài không tự động hủy thao tác ở tầng trong. Khi deadline hết, cần hủy future/task nếu phù hợp, đóng resource, trả permit và bảo đảm transaction rollback/connection release.

## 9. Không giữ tài nguyên khi chờ tài nguyên khác

Đây là nguyên tắc thiết kế hiệu quả nhất để giảm chu trình:

- Không giữ application lock khi acquire database connection.
- Không giữ database connection khi gọi remote HTTP hoặc chờ queue.
- Không giữ semaphore permit trong lúc chờ một lock không liên quan.
- Không giữ executor worker bằng cách block chờ task con cùng pool.
- Không giữ queue lock khi chờ queue có item hoặc có chỗ trống.
- Không giữ file/socket/resource sau khi tác vụ đã hoàn tất.

Một thao tác có thể cần nhiều resource, nhưng hãy tách thành các giai đoạn:

1. Đọc hoặc chụp trạng thái trong critical section ngắn.
2. Nhả lock.
3. Acquire resource bên ngoài với timeout.
4. Thực hiện I/O hoặc tính toán.
5. Giải phóng resource trong finally/try-with-resources.
6. Nếu cần cập nhật state, vào critical section ngắn lần nữa và xác minh version/state vẫn hợp lệ.

Nếu trạng thái đã thay đổi trong lúc I/O diễn ra, dùng version check, compare-and-set hoặc optimistic concurrency để xử lý. Không giữ lock xuyên suốt I/O chỉ để tránh phải xác minh trạng thái sau đó.

## 10. Semaphore, connection pool và thứ tự cấp phát

Semaphore thường dùng để giới hạn số thao tác đồng thời. Connection pool cũng có capacity hữu hạn. Khi kết hợp, cần tránh một request giữ permit trong lúc chờ connection quá lâu hoặc giữ connection trong lúc chờ permit khác.

Một cách đơn giản là đặt semaphore DB không lớn hơn capacity connection được dành cho workload đó, rồi acquire permit trước khi lấy connection. Khi connection được trả về pool, release permit trong finally.

~~~java
if (!dbPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
    throw new RejectedExecutionException("DB concurrency limit reached");
}
try (Connection connection = dataSource.getConnection()) {
    runQuery(connection);
} finally {
    dbPermits.release();
}
~~~

Nếu connection pool có nhiều consumer khác không đi qua semaphore, permit không thể đảm bảo pool luôn có connection ngay. Vẫn cần acquisition timeout và metric pending borrowers.

Không tạo một semaphore riêng cho từng repository nếu mục tiêu là giới hạn tổng database concurrency. Các repository phải dùng chung quota hoặc pool-level admission control. Nếu có nhiều database hoặc workload class, tạo quota riêng theo resource thực tế.

## 11. Bounded queue, backpressure và chính sách từ chối

Queue không giới hạn có thể làm heap tăng không kiểm soát. Queue bounded ngăn backlog vượt capacity, nhưng khi đầy producer phải có chính sách rõ ràng:

- Block có timeout để tạo backpressure.
- Từ chối task và trả lỗi quá tải.
- Drop task nếu nghiệp vụ cho phép.
- Ghi vào durable queue/store để xử lý sau.
- Giảm tốc producer bằng rate limit.

Không block producer trong khi giữ lock hoặc connection. Nếu producer không thể chờ, dùng offer với timeout hoặc offer không block và xử lý trường hợp thất bại.

### 11.1. Queue capacity phải tính cả thời gian chờ

Queue lớn không làm hệ thống xử lý nhanh hơn. Nó chỉ cho phép nhiều task tồn tại và chờ lâu hơn, giữ object/payload trong heap và tăng tail latency.

Dùng Little's Law để ước lượng số task đang tồn tại trong queue/hệ thống ở trạng thái ổn định:

\[
L = \lambda \times W
\]

Nếu queue nhận 200 task/giây và thời gian chờ trung bình là 2 giây, số task chờ trung bình có thể khoảng 400. Khi service time tăng, queue depth và heap retained có thể tăng dù arrival rate không đổi.

Đặt capacity theo SLA chờ, memory per task và khả năng xử lý khi dependency chậm. Cần đo p95/p99 queue wait, không chỉ average.

### 11.2. Rejection policy cần phù hợp thread gọi

CallerRunsPolicy có thể tạo backpressure bằng cách chạy task trên thread submit. Nhưng nếu thread submit là event-loop, request acceptor hoặc thread giữ lock/connection, policy này có thể làm nghẽn chính thread đó.

AbortPolicy từ chối bằng exception; caller phải chuyển thành phản hồi 429/503 hoặc cơ chế retry có giới hạn. DiscardPolicy và DiscardOldestPolicy có thể làm mất công việc; chỉ dùng khi semantics cho phép và có metric về task bị bỏ.

## 12. Condition và wait/notify đúng cách

Với monitor wait(), thread phải giữ monitor khi gọi, nhưng wait() sẽ nhả monitor trong lúc chờ và reacquire trước khi tiếp tục. Điều kiện cần được kiểm tra trong vòng lặp vì có thể có spurious wakeup hoặc trạng thái thay đổi trước khi thread reacquire lock.

~~~java
synchronized (monitor) {
    while (!conditionIsReady()) {
        monitor.wait();
    }
    consumeReadyState();
}
~~~

Producer cập nhật state dưới cùng monitor rồi gọi notifyAll() hoặc notify() theo giao thức:

~~~java
synchronized (monitor) {
    updateCondition();
    monitor.notifyAll();
}
~~~

Không dùng if thay while quanh wait(). Không chờ điều kiện bên ngoài monitor mà không có cơ chế đánh thức tương ứng. Với code mới, Condition đi kèm ReentrantLock, BlockingQueue, Semaphore hoặc CompletableFuture thường làm giao thức rõ ràng hơn.

## 13. Transaction, lock và message publishing

Một deadlock có thể nằm trong database thay vì JVM. Hai transaction cập nhật các row theo thứ tự ngược có thể tạo database deadlock. Database thường phát hiện và rollback một transaction, nhưng ứng dụng vẫn cần retry có giới hạn và idempotency.

Ví dụ:

- Transaction A khóa row 1 rồi chờ row 2.
- Transaction B khóa row 2 rồi chờ row 1.

Giải pháp:

- Cập nhật row theo thứ tự nhất quán.
- Giữ transaction ngắn.
- Tránh gọi remote service khi transaction đang mở.
- Chỉ retry lỗi deadlock/serialization khi thao tác idempotent hoặc có khóa chống trùng.
- Dùng backoff có jitter và giới hạn số lần retry.

Nếu phải publish event sau khi ghi DB, transactional outbox giúp ghi thay đổi nghiệp vụ và event record trong cùng transaction. Worker publish event sau đó và đánh dấu trạng thái. Cần thiết kế consumer idempotent vì publish có thể được retry.

## 14. Chẩn đoán bằng thread dump và công cụ JVM

Thread dump là điểm bắt đầu để xem thread đang giữ lock nào và đang chờ ở đâu:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Đọc dump theo các nhóm:

- BLOCKED: thread chờ monitor lock.
- WAITING/TIMED_WAITING: thread chờ condition, queue, future, park hoặc timeout.
- Stack trace có DataSource.getConnection, pool borrow hoặc driver call: có thể đang chờ connection.
- Stack trace có BlockingQueue.put/take: đang chờ queue capacity hoặc item.
- Stack trace có Future.get/join: đang chờ task khác.
- Stack trace có socket read hoặc HTTP client: đang chờ I/O.
- Stack trace có ReentrantLock/Condition: kiểm tra owner, waiter và thứ tự acquire.

Chụp nhiều thread dump cách nhau một khoảng để xem thread có tiến triển hay stack/trạng thái không đổi. Một snapshot duy nhất có thể bắt trúng thời điểm chờ bình thường.

### 14.1. ThreadMXBean và giới hạn phát hiện

ThreadMXBean.findDeadlockedThreads() có thể phát hiện deadlock liên quan tới monitor và ownable synchronizer mà JVM quản lý. findMonitorDeadlockedThreads() chỉ tập trung vào monitor.

Các API này không phát hiện đầy đủ mọi vòng chờ logic giữa database connection pool, queue capacity, executor worker slot hoặc remote service. Không có deadlock được báo cáo không có nghĩa hệ thống không bị chờ vòng tròn ở cấp ứng dụng.

Với deadlock giữa các resource khác loại, cần kết hợp thread dump, pool metrics, queue metrics, transaction logs và trace. Dựng wait-for graph từ bằng chứng: thread nào đang giữ resource, thread nào đang chờ nó, và ai có thể giải phóng resource.

### 14.2. Metric cần đối chiếu

| Thành phần | Metric cần xem |
|---|---|
| Lock | Contention count, wait duration, owner/waiter nếu instrument được |
| Executor | Pool size, active worker, queue depth, rejected task, task duration |
| Queue | Size, remaining capacity, enqueue/dequeue rate, oldest item age |
| Database pool | Active/idle/pending connection, acquire latency, timeout |
| Database | Active session, lock wait, deadlock count, transaction duration |
| Semaphore | Permits available/used, wait duration, timeout/rejection |
| Request | In-flight, latency p95/p99, deadline exceeded, cancellation |
| JVM/OS | Thread count, CPU, heap, RSS, file descriptor và socket count |

Đồng bộ timestamp giữa thread dump, JFR, application log, pool metrics và database monitoring. Nếu lấy số liệu ở các thời điểm khác nhau, đồ thị phụ thuộc có thể không phản ánh cùng một trạng thái.

## 15. Quy trình xử lý một vòng chờ trong production

1. **Giảm tốc đầu vào:** áp dụng admission control hoặc rate limit để queue và số request in-flight không tiếp tục tăng.
2. **Chụp bằng chứng:** thread dump nhiều lần, executor/queue/connection pool metrics, DB session/lock wait và request trace.
3. **Xác định resource owner:** tìm thread/transaction đang giữ lock, connection, permit hoặc worker slot.
4. **Xác định wait edge:** tìm tài nguyên hoặc điều kiện mà owner đang chờ.
5. **Vẽ wait-for graph:** nối các thread/resource cho đến khi tìm thấy chu trình hoặc xác định bottleneck không có chu trình.
6. **Phân loại:** deadlock, starvation, livelock, pool exhaustion hay overload.
7. **Phá chu trình:** bỏ việc giữ resource khi chờ, chuẩn hóa thứ tự acquire hoặc tách task dependency.
8. **Thêm deadline và cleanup:** timeout, cancellation, rollback, close và release permit ở mọi đường lỗi.
9. **Kiểm tra retry:** giới hạn số lần, backoff/jitter và idempotency để retry không tạo tải khuếch đại.
10. **Tái hiện có kiểm soát:** dùng concurrency và dependency latency tương tự để xác minh chu trình đã biến mất.
11. **Theo dõi sau sửa:** queue age, connection pending, lock wait, task completion và p95/p99 phải trở về vùng ổn định.

Không tăng thread count, connection pool hoặc queue capacity một cách mù quáng. Tăng capacity có thể che dấu hiệu trong thời gian ngắn nhưng làm số resource đang giữ lớn hơn và khiến sự cố nặng hơn.

## 16. Thiết kế phòng ngừa

Áp dụng các nguyên tắc sau trong code review và thiết kế:

- Critical section ngắn; không thực hiện I/O hoặc chờ tài nguyên bên trong lock.
- Có thứ tự acquire nhất quán khi buộc phải lấy nhiều lock.
- Dùng immutable snapshot/version check để giảm thời gian giữ lock.
- Mỗi executor, connection pool và client có owner/lifecycle rõ ràng.
- Bounded queue và admission control ở nơi nhận task.
- Timeout/deadline xuyên suốt các lớp, không chỉ ở HTTP server.
- Semaphore và connection pool có capacity liên kết rõ ràng.
- Không block worker chờ task con trong cùng pool nếu có thể compose.
- Dùng queue thread-safe trực tiếp; không bọc blocking put/take trong application lock.
- Release lock/permit/connection trong finally hoặc try-with-resources.
- Retry có giới hạn, backoff và idempotency.
- Metric về queue age, pending connection, lock wait và task latency.

## 17. Ví dụ tổng hợp: queue, executor và database cùng nghẽn

Một service có bounded queue, executor 8 worker và database pool 8 connection. Mỗi worker lấy task từ queue, lấy connection rồi giữ connection trong lúc chờ application lock. Thread khác giữ application lock và block khi enqueue vào queue đang đầy. Consumer cần application lock trước khi lấy item mới.

Các cạnh chờ có thể là:

~~~text
Worker A..H --holds--> DB connections
Worker A..H --waits--> AppLock
Producer --holds--> AppLock
Producer --waits--> Queue capacity
Consumer --waits--> AppLock before dequeue
~~~

Queue đầy nên consumer phải dequeue để giải phóng slot; nhưng consumer không lấy được lock. Producer giữ lock chờ queue slot. Worker giữ connection chờ lock. Connection pool cạn, các task khác không thể chạy query.

Hướng sửa theo thứ tự:

1. Consumer dequeue không giữ application lock.
2. Producer tạo event/snapshot dưới lock rồi enqueue bên ngoài lock với timeout.
3. Worker không giữ DB connection khi chờ application lock; chụp state trước hoặc cập nhật state sau transaction bằng version check.
4. Giữ transaction ngắn và không gọi remote service trong transaction.
5. Queue, executor và DB pool có capacity/timeout/rejection rõ ràng.
6. Theo dõi queue age, DB pending borrowers, lock wait và task duration.

Chỉ tăng queue size hoặc pool size không xử lý được chu trình này. Cần bỏ các cạnh giữ/chờ đã tạo thành vòng.

## 18. Những sai lầm thường gặp

1. **Chỉ tìm deadlock giữa hai lock:** bỏ qua connection, queue và worker slot.
2. **Giữ lock khi gọi DB/HTTP:** kéo dài critical section và tạo hold-and-wait.
3. **Giữ connection khi chờ queue hoặc lock:** làm cạn connection pool.
4. **Gọi BlockingQueue.put/take trong synchronized block:** có thể tạo vòng chờ với producer/consumer.
5. **Task cha block chờ task con cùng executor:** gây worker starvation.
6. **Tăng thread/connection/queue để che nghẽn:** có thể làm memory và backlog tăng thêm.
7. **Chỉ đặt timeout ở request ngoài:** thao tác bên trong vẫn có thể tiếp tục giữ resource.
8. **Nuốt InterruptedException:** làm cancellation và shutdown không tiến triển.
9. **Retry ngay lập tức:** khuếch đại tải và tạo livelock.
10. **Dùng ThreadMXBean như bộ phát hiện mọi deadlock:** bỏ sót vòng chờ qua pool/queue/DB.
11. **Không có owner cho resource:** khó biết ai phải close, rollback hoặc release.
12. **Không đồng bộ timestamp:** khó dựng đúng wait-for graph.

## 19. Checklist tránh chờ vòng tròn

- Đã xác định lock, queue, executor, semaphore, connection pool và transaction liên quan.
- Đã vẽ wait-for graph cho các thread/resource đang chờ.
- Không giữ application lock khi chờ DB connection, socket, queue hoặc future.
- Không giữ DB connection khi gọi remote service hoặc chờ application lock.
- Các thao tác nhiều lock tuân theo thứ tự acquire thống nhất.
- Queue put/take không chạy trong critical section có thể chặn producer/consumer.
- Task không block chờ task con trong cùng bounded executor nếu có thể compose.
- Executor, queue và connection pool có giới hạn, timeout và chính sách từ chối.
- Timeout/deadline được truyền qua các bước; cancellation giải phóng resource đúng cách.
- InterruptedException được xử lý và khôi phục interrupt status khi cần.
- Transaction ngắn; retry có giới hạn, backoff và idempotency.
- Thread dump, pool metrics và database lock metrics được đối chiếu cùng timestamp.
- Load test có tình huống dependency chậm, queue đầy và connection pool cạn.

Tránh chờ vòng tròn đòi hỏi nhìn lock, queue, executor và connection pool như một hệ thống tài nguyên liên kết. Khi không giữ một resource trong lúc chờ resource khác, thứ tự acquire nhất quán, queue và pool có giới hạn, cùng timeout/deadline xuyên suốt, ứng dụng sẽ giảm nguy cơ deadlock và có thể từ chối hoặc hủy tác vụ trước khi nghẽn lan rộng.
