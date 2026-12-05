# Vòng đời virtual thread và điều kiện hỗ trợ của JDK

## Virtual thread giải quyết vấn đề gì?

Ứng dụng server thường có nhiều tác vụ đồng thời phải chờ database, HTTP service, file hoặc socket. Với platform thread truyền thống, mỗi thread Java thường gắn với một thread do hệ điều hành quản lý. Tạo và giữ quá nhiều platform thread làm tăng native stack, chi phí scheduler và áp lực lên process/container.

Virtual thread là thread được JVM lập lịch ở mức người dùng. Nhiều virtual thread có thể lần lượt chạy trên một số lượng nhỏ platform thread gọi là **carrier thread**. Khi virtual thread thực hiện một thao tác blocking được JDK hỗ trợ, JVM có thể tạm unmount virtual thread khỏi carrier để carrier chạy virtual thread khác. Khi thao tác chờ hoàn tất, virtual thread được đưa vào lịch chạy lại.

Mô hình này giúp viết code đồng bộ, dễ đọc cho workload I/O-bound với số tác vụ lớn. Tuy nhiên, virtual thread không tạo thêm CPU, không tăng capacity của database và không làm cho native memory vô hạn. Ứng dụng vẫn phải giới hạn số tác vụ đang nhận, số kết nối, buffer, file descriptor, CPU work và bộ nhớ mà mỗi tác vụ giữ.

## 1. Điều kiện hỗ trợ của JDK

### 1.1. Các mốc phiên bản

| JDK | Trạng thái virtual threads | Ý nghĩa |
|---|---|---|
| JDK 19 | Preview lần đầu (JEP 425) | Cần bật preview khi compile/run; API và hành vi còn có thể thay đổi |
| JDK 20 | Preview lần hai (JEP 436) | Tiếp tục thử nghiệm trước khi chuẩn hóa |
| JDK 21 | Chính thức (JEP 444) | Có thể dùng API virtual thread ổn định mà không cần `--enable-preview` |
| JDK 21–23 | Có thể pin khi blocking trong một số vùng `synchronized` hoặc khi chạy native/foreign call | Cần nhận diện pinning trong workload |
| JDK 24 trở lên | JEP 491 thay đổi monitor implementation để virtual thread có thể unmount khi block trong `synchronized` | Pinning do giữ monitor trong `synchronized` được loại bỏ trong trường hợp này; native/foreign call vẫn cần lưu ý |

Với ứng dụng mới, JDK 21 trở lên là mốc thực tế để sử dụng virtual thread như tính năng đã được chuẩn hóa. Trên JDK 19/20, đây là API preview và cần bật preview flags tương ứng. Trên JDK cũ hơn, dùng platform thread/executor truyền thống.

Không chỉ kiểm tra JDK trên máy phát triển. Hãy xác nhận cả compiler target, runtime trong container, CI, production image và thư viện/framework. Một ứng dụng biên dịch bằng JDK mới nhưng chạy trên runtime cũ có thể không tìm thấy API hoặc bytecode tương ứng.

### 1.2. API chính từ JDK 21

Các API thường dùng:

- `Thread.ofVirtual()` tạo thread builder cho virtual thread.
- `Thread.startVirtualThread(Runnable)` tạo và khởi chạy một virtual thread.
- `Executors.newVirtualThreadPerTaskExecutor()` tạo executor dùng một virtual thread cho mỗi task được nhận.
- `Thread.currentThread().isVirtual()` kiểm tra thread hiện tại có phải virtual thread không.

Ví dụ tạo trực tiếp:

```java
Thread thread = Thread.ofVirtual()
        .name("invoice-worker")
        .start(() -> processInvoice(123L));

thread.join();
```

Hoặc:

```java
Thread thread = Thread.startVirtualThread(
        () -> processInvoice(123L));
```

Các ví dụ trên dùng API chuẩn từ JDK 21. Không cần `--enable-preview` để dùng virtual thread trên JDK 21 trở lên.

### 1.3. Kiểm tra runtime và dependency

Trước khi chuyển workload, cần xác nhận:

1. Runtime thực tế là JDK 21+ nếu dùng API đã chuẩn hóa.
2. Framework server có hỗ trợ virtual thread trong phiên bản đang triển khai.
3. JDBC driver, HTTP client, logging, tracing và thư viện native xử lý blocking/cancellation đúng.
4. Các API blocking được dùng có thể unmount virtual thread hay có thể pin carrier.
5. Monitoring và thread dump tool có thể hiển thị virtual thread với số lượng lớn.
6. Các `ThreadLocal`, MDC, security context và tracing context có semantics phù hợp khi mỗi task chạy trên một virtual thread riêng.

Không giả định mọi thư viện blocking đều thân thiện với virtual thread. Một thư viện có thể gọi native method, dùng khóa nội bộ hoặc chặn carrier trong thời gian dài. Hãy kiểm tra tài liệu phiên bản và đo trong môi trường gần production.

## 2. Virtual thread, platform thread và carrier thread

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Được lập lịch bởi | Chủ yếu OS scheduler qua JVM | JVM scheduler trên carrier platform thread |
| Quan hệ với OS thread | Thường gắn với một OS thread khi sống | Không gắn cố định; có thể mount/unmount trên carrier |
| Chi phí tạo | Cao hơn, có native stack và cấu trúc OS thread | Thấp hơn đáng kể, stack/continuation được JVM quản lý |
| Phù hợp | CPU-bound, worker pool cố định, tác vụ cần thread affinity | Nhiều tác vụ I/O-bound chờ blocking |
| Số lượng | Thường bị giới hạn ở mức vừa phải | Có thể lớn hơn nhiều, nhưng vẫn cần admission/resource limits |
| CPU throughput | Bị giới hạn bởi CPU và contention | Vẫn bị giới hạn bởi CPU và contention |

**Carrier thread** là platform thread thực thi virtual thread tại một thời điểm. Một virtual thread có thể chạy trên carrier này rồi sau khi unmount tiếp tục trên carrier khác. Vì vậy, không nên dựa vào thread-local state của carrier để lưu trạng thái nghiệp vụ của virtual thread.

Virtual thread không phải một OS thread mới cho mỗi task. JVM quản lý continuation/stack chunk và đưa virtual thread lên carrier khi có thể chạy. Điều này giảm chi phí khi có nhiều tác vụ đang chờ I/O, nhưng object mà task giữ vẫn tiêu thụ heap.

## 3. Vòng đời virtual thread

### 3.1. Các giai đoạn cơ bản

Một virtual thread thường trải qua các giai đoạn:

1. **Tạo**: builder tạo thread ở trạng thái chưa chạy.
2. **Start**: `start()` đưa thread vào lịch thực thi.
3. **Mount**: JVM gắn virtual thread lên một carrier để chạy code.
4. **Unmount**: khi gặp thao tác blocking được hỗ trợ, virtual thread có thể rời carrier trong lúc chờ.
5. **Resume**: khi điều kiện chờ hoàn tất, virtual thread sẵn sàng được mount lại.
6. **Terminate**: `run()` kết thúc bình thường hoặc thoát do exception.

```mermaid
flowchart TD
    A[NEW: virtual thread được tạo] --> B[start]
    B --> C[Runnable: JVM scheduler chọn]
    C --> D[Mount lên carrier platform thread]
    D --> E[Chạy task]
    E --> F{Gặp blocking operation hỗ trợ?}
    F -->|Có| G[Unmount khỏi carrier và chờ]
    G --> H[Điều kiện chờ hoàn tất]
    H --> C
    F -->|Không / tiếp tục tính toán| E
    E --> I[run kết thúc hoặc exception]
    I --> J[TERMINATED]
```

Đây là mô hình khái niệm. `Thread.State` vẫn có các trạng thái Java quen thuộc, nhưng không thể chỉ nhìn trạng thái như với platform thread để suy ra virtual thread đang chiếm carrier hay đã unmount. Khi chẩn đoán, cần dùng công cụ có nhận biết virtual thread và sự kiện mount/unmount/pinning.

### 3.2. Tạo và chạy một virtual thread

```java
Thread thread = Thread.ofVirtual()
        .name("customer-lookup")
        .unstarted(() -> lookupCustomer("C-100"));

// Thread chưa chạy cho đến khi gọi start.
thread.start();

// Chờ thread hoàn tất nếu luồng gọi cần kết quả đồng bộ.
thread.join();
```

`unstarted()` tạo thread nhưng chưa đưa vào scheduler. `start()` chỉ được gọi một lần cho một thread. Gọi `start()` lần thứ hai sẽ ném `IllegalThreadStateException`.

### 3.3. Exception và kết quả

Nếu tạo thread trực tiếp, exception không được ném ngược về thread tạo. Có thể cấu hình `UncaughtExceptionHandler`, ghi log hoặc chuyển kết quả qua một cơ chế đồng bộ. Với tác vụ cần lấy kết quả và lỗi, `ExecutorService.submit()` trả `Future`; exception trong task được quan sát qua `Future.get()` dưới dạng `ExecutionException`.

## 4. Dùng virtual thread theo mô hình one thread per task

Virtual thread được thiết kế để tạo một thread cho mỗi tác vụ, không phải để xây một pool virtual thread cố định như cách pool platform thread truyền thống.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customer = executor.submit(
            () -> loadCustomer("C-100"));
    Future<Account> account = executor.submit(
            () -> loadAccount("C-100"));

    Customer c = customer.get();
    Account a = account.get();
    buildResponse(c, a);
}
```

Trên JDK 21, `ExecutorService` có thể được dùng trong try-with-resources. Khi khối kết thúc, `close()` khởi động shutdown và chờ các task đã submit hoàn tất. Nếu một task có thể chạy rất lâu, cần timeout/cancellation rõ ràng thay vì để request chờ vô hạn.

`newVirtualThreadPerTaskExecutor()` không phải executor có giới hạn concurrency. Nó tạo virtual thread cho mỗi task được nhận. Nếu producer submit nhanh hơn tốc độ hoàn thành, số virtual thread đang sống và lượng object chúng giữ có thể tăng rất lớn.

## 5. Blocking, unmount và pinning

### 5.1. Blocking operation có thể nhường carrier

Với nhiều API JDK hỗ trợ, khi virtual thread chờ I/O, sleep hoặc một số thao tác đồng bộ, JVM có thể unmount virtual thread để carrier thực thi virtual thread khác. Ví dụ:

```java
String fetch(String url) throws Exception {
    // Ví dụ minh họa blocking I/O từ API JDK hỗ trợ virtual thread.
    return java.net.http.HttpClient.newHttpClient()
            .send(
                    java.net.http.HttpRequest.newBuilder(
                            java.net.URI.create(url)).build(),
                    java.net.http.HttpResponse.BodyHandlers.ofString())
            .body();
}
```

Khi một tác vụ chờ response, carrier có thể được dùng cho virtual thread khác. Vì vậy, nhiều request I/O-bound có thể tồn tại mà không cần một platform thread riêng cho mỗi request.

Không phải mọi blocking operation trong mọi thư viện đều unmount được. Native method, foreign function call hoặc một số tương tác runtime có thể giữ carrier bị pin. Cần đo và kiểm tra thư viện thực tế.

### 5.2. Pinning là gì?

Pinning xảy ra khi virtual thread không thể unmount khỏi carrier trong một tình huống nhất định. Khi virtual thread bị pin rồi block, carrier bị giữ trong thời gian chờ; nhiều trường hợp như vậy có thể làm scheduler thiếu carrier và giảm throughput.

Trong JDK 21–23, các tình huống quan trọng gồm:

- Virtual thread block trong khi đang giữ monitor của `synchronized`.
- Virtual thread thực thi native method hoặc foreign function call.

Không phải cứ đi vào `synchronized` là pin. Vấn đề trong các JDK này xuất hiện khi virtual thread cần block trong lúc giữ monitor. Critical section ngắn, không block thường không gây vấn đề tương tự.

### 5.3. Thay đổi từ JDK 24

JEP 491 trong JDK 24 thay đổi cách JVM quản lý monitor để virtual thread có thể unmount ngay cả khi đang giữ monitor của `synchronized`. Do đó, trường hợp pinning do block trong `synchronized` được loại bỏ trong JDK 24 trở lên.

Native method và foreign function call vẫn có thể pin virtual thread vì JVM không thể tùy ý tháo virtual thread khỏi carrier khi đang thực thi native code. Khi dùng JDK 24+, vẫn phải kiểm tra các đoạn JNI/FFM, thư viện native và các thao tác blocking không hỗ trợ unmount.

### 5.4. Cách giảm pinning

- Trên JDK 21–23, tránh thực hiện blocking I/O hoặc chờ lâu bên trong `synchronized`.
- Giữ critical section ngắn; không gọi remote service khi đang giữ monitor.
- Nếu cần chờ trong vùng đồng bộ, cân nhắc `ReentrantLock` và bảo đảm lock lifecycle đúng.
- Kiểm tra native/foreign call và thư viện bên thứ ba.
- Nâng JDK sau khi kiểm tra tương thích, benchmark và thay đổi vận hành.
- Dùng JFR/pinning diagnostics để xác nhận thay đổi có tác dụng.

Không thay toàn bộ `synchronized` bằng `ReentrantLock` một cách máy móc. Trên JDK 24+, monitor không còn gây pinning theo tình huống trên; chỉ thay lock khi có lý do về timeout, interruptibility, fairness hoặc API cần thiết.

## 6. CPU-bound và I/O-bound: chọn execution model phù hợp

### 6.1. Virtual thread phù hợp với nhiều tác vụ I/O-bound

Ví dụ workload I/O-bound:

- Gọi nhiều HTTP service và chờ response.
- Truy vấn database.
- Đọc/ghi file hoặc socket bằng API hỗ trợ.
- Chờ message broker hoặc dịch vụ từ xa.

Trong các trường hợp này, thread thường dành nhiều thời gian chờ. Virtual thread cho phép biểu diễn luồng xử lý theo kiểu tuần tự mà không phải giữ một platform thread trong suốt thời gian chờ được hỗ trợ.

### 6.2. Virtual thread không làm CPU nhanh hơn

Với tác vụ CPU-bound như nén ảnh, mã hóa, tính toán số hoặc xử lý dữ liệu nặng, virtual thread không tạo thêm core. Scheduler vẫn chỉ có số carrier hữu hạn, và tác vụ CPU-bound có thể chiếm carrier trong khi chạy.

Virtual thread scheduler không time-slice CPU-bound virtual thread theo cách bảo đảm chia công bằng cho mọi task. Nếu task không block/yield, nó có thể giữ carrier lâu. Vì vậy:

- Dùng bounded platform-thread pool hoặc cơ chế CPU worker riêng cho tác vụ CPU-bound dài.
- Giới hạn số tác vụ CPU chạy đồng thời theo CPU quota/processor thực tế.
- Chia nhỏ computation dài nếu cần fairness và checkpoint.
- Tránh tạo hàng triệu virtual thread chỉ để thực hiện công việc CPU-bound.

### 6.3. Workload hỗn hợp

Một request có thể vừa gọi database vừa xử lý CPU. Có thể dùng virtual thread để điều phối I/O, nhưng chuyển phần CPU nặng sang executor có giới hạn riêng. Cần truyền deadline/cancellation qua các giai đoạn và không giữ connection lease trong lúc chờ CPU nếu không cần.

## 7. Virtual thread không loại bỏ giới hạn tài nguyên

Virtual thread làm rẻ hơn việc tạo nhiều luồng chờ, nhưng mỗi tác vụ vẫn có thể giữ tài nguyên.

| Tài nguyên | Vì sao vẫn bị giới hạn? | Cơ chế bảo vệ |
|---|---|---|
| CPU | Số core và CPU quota không tăng | CPU executor/semaphore, chunking, admission control |
| Heap | Stack chunk, ThreadLocal, request context và object graph vẫn chiếm heap | Giới hạn in-flight task, payload, queue và cache |
| Database connection | Pool có số connection hữu hạn | Connection pool, semaphore, acquisition timeout |
| HTTP connection/socket | Remote service, FD và connection pool có giới hạn | Connection limit, timeout, bulkhead |
| Direct/native buffer | Buffer và native allocation tiêu thụ memory ngoài heap | Pool có capacity, lease và cleanup |
| File descriptor | OS/container có giới hạn FD | Bounded open files, close đúng lifecycle |
| Pending task | Mỗi virtual thread chờ vẫn giữ context và tham chiếu | Bounded admission, rate limit, deadline |
| Tenant quota | Một tenant có thể gửi quá nhiều task | Per-tenant concurrency/rate quota |

### 7.1. Giới hạn concurrency tới database

Database thường là tài nguyên hữu hạn. Dù ứng dụng có thể tạo hàng chục nghìn virtual thread, database pool có thể chỉ cho phép vài chục connection hoạt động đồng thời.

```java
import java.sql.Connection;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DatabaseService {
    private final javax.sql.DataSource dataSource;
    private final Semaphore dbPermits = new Semaphore(20);

    DatabaseService(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Result query(Query query) throws Exception {
        if (!dbPermits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Database capacity exhausted");
        }

        try {
            try (Connection connection = dataSource.getConnection()) {
                return executeQuery(connection, query);
            }
        } finally {
            dbPermits.release();
        }
    }
}
```

Semaphore giới hạn số thao tác được phép đi vào đoạn database cùng lúc. Connection vẫn được đóng bằng try-with-resources và permit được trả trong `finally`, kể cả khi query ném exception.

Nếu `DataSource` đã có pool giới hạn 20 connection, semaphore có thể trùng một phần chức năng. Nó vẫn hữu ích khi muốn admission sớm hơn hoặc chia quota giữa nhiều đường gọi, nhưng cần đặt acquisition timeout và thống nhất capacity với pool. Không giữ permit khi task không còn thực hiện database operation.

### 7.2. Giới hạn số tác vụ được nhận

Một semaphore đặt bên trong task chỉ giới hạn số task đang dùng một dependency; nó không giới hạn số virtual thread đã được tạo và đang chờ permit. Nếu tạo quá nhiều virtual thread trước khi acquire, chúng vẫn giữ request object và context.

Hãy giới hạn admission ở tầng nhận request trước khi tạo task:

- Bounded request queue hoặc durable queue có giới hạn.
- Rate limit và quota theo tenant.
- Max in-flight request/task.
- Giới hạn kích thước payload trước khi deserialize toàn bộ.
- Deadline để loại task đã hết hạn.
- Reject/backpressure khi vượt capacity.

Nếu dùng permit ở tầng admission, cần trả permit đúng một lần khi task thực sự kết thúc hoặc khi enqueue thất bại. Với cancellation trước khi task bắt đầu, phải có completion/cancellation path riêng để không rò rỉ permit; không release sớm khi task vẫn đang dùng tài nguyên.

### 7.3. Giới hạn CPU-bound task

Có thể dùng một semaphore hoặc bounded CPU executor để chỉ cho phép số computation nặng gần với CPU budget chạy đồng thời. Virtual thread có thể submit phần CPU vào executor riêng, sau đó chờ kết quả; cần tránh tạo chuỗi nested blocking làm cạn pool CPU.

Không chọn concurrency theo số virtual thread có thể tạo. Chọn theo CPU quota, heap budget, downstream pool và SLO.

## 8. Memory và ThreadLocal trong virtual thread

### 8.1. Virtual thread vẫn giữ object graph

Virtual thread có chi phí thấp hơn platform thread nhưng không miễn phí. Một virtual thread đang chờ có thể giữ:

- Request/response object và payload.
- Stack chunk/continuation state.
- `ThreadLocal` và `InheritableThreadLocal` values.
- Future, callback, tracing/security context.
- Connection lease, buffer hoặc handle nếu code chưa trả.

Một số lượng rất lớn virtual thread cùng chờ vẫn có thể làm heap tăng mạnh. Đặc biệt, nếu mỗi task capture một payload lớn trong lambda hoặc giữ request context cho đến khi remote service trả lời, lượng retained heap có thể vượt ngân sách.

### 8.2. ThreadLocal và context propagation

Virtual thread có `ThreadLocal` riêng. Khác với platform worker được tái sử dụng, virtual thread thường kết thúc sau một task nên giá trị ThreadLocal có vòng đời gần với task. Tuy nhiên, trong lúc task chờ I/O, các giá trị đó vẫn được giữ. `InheritableThreadLocal` có thể truyền/copy context từ thread tạo sang virtual thread con, làm tăng chi phí nếu context lớn.

Thực hành:

- Không lưu payload lớn, connection hoặc native resource lâu dài trong ThreadLocal.
- Chỉ truyền context thực sự cần thiết.
- Cân nhắc tắt inheritance nếu task không cần context cha bằng `inheritInheritableThreadLocals(false)` trên builder.
- Dùng cơ chế context propagation được framework hỗ trợ và kiểm tra semantics với virtual thread.
- Với JDK hỗ trợ Scoped Values ổn định, cân nhắc dùng cho context có phạm vi bất biến; kiểm tra phiên bản API trước khi dùng.

Ví dụ tắt kế thừa `InheritableThreadLocal`:

```java
Thread thread = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(this::runTask);
```

Chỉ tắt inheritance khi task không cần security, tracing hoặc request context được truyền từ parent. Không làm mất context cần thiết chỉ để giảm allocation.

## 9. Cancellation, interruption và timeout

### 9.1. Interrupt virtual thread

Virtual thread hỗ trợ interrupt qua API `Thread.interrupt()` như thread Java khác. Nhiều thao tác blocking của JDK được thiết kế để phản hồi interrupt hoặc cancellation; hành vi cụ thể tùy API.

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        performBlockingWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cleanup();
    }
});

// Một thành phần sở hữu lifecycle có thể yêu cầu dừng.
worker.interrupt();
```

Không nuốt `InterruptedException`. Nếu không thể ném tiếp, khôi phục interrupt flag hoặc kết thúc theo hợp đồng task. Task phải kiểm tra cancellation tại các checkpoint, đặc biệt với computation CPU-bound.

### 9.2. Timeout ở từng dependency

Virtual thread làm cho việc chờ blocking rẻ hơn về thread resource, nhưng chờ vô hạn vẫn giữ heap object và có thể giữ permit/connection. Đặt timeout cho:

- Database connection acquisition và query.
- HTTP connect/request/response.
- Socket read/write.
- Lock/semaphore acquisition.
- Future/task completion.
- Toàn bộ request deadline.

Không chỉ đặt timeout ở client mà bỏ quên deadline tổng. Một request có nhiều bước tuần tự phải chia sẻ cùng deadline để tránh mỗi dependency dùng hết timeout riêng rồi tổng thời gian vượt SLO.

### 9.3. Cancellation không đồng nghĩa task đã dừng

Gọi `Future.cancel(true)` yêu cầu interrupt task. Nếu task đang chạy native code hoặc thư viện bỏ qua interrupt, nó có thể tiếp tục giữ resource. Không release connection permit, memory lease hoặc native handle chỉ vì `cancel()` trả về true; cần biết task đã thực sự kết thúc hoặc tài nguyên đã được đóng an toàn.

## 10. Shutdown và vòng đời executor virtual thread

Executor dùng virtual thread vẫn cần owner và lifecycle rõ ràng.

```java
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> callRemoteService());
    handle(future.get());
} // close() shutdown và chờ task đã submit hoàn tất.
```

Nếu service shutdown trong khi request còn chạy:

1. Ngừng nhận task mới ở ingress.
2. Áp dụng deadline cho request đang hoạt động.
3. Gọi shutdown executor và chờ trong thời hạn vận hành.
4. Yêu cầu cancellation/interrupt cho task vượt deadline.
5. Đóng dependency sau khi task đã kết thúc hoặc đã xử lý cancellation an toàn.
6. Kiểm tra task, connection, buffer và lease không còn bị giữ.

Không tạo executor mới cho mỗi request rồi bỏ quên executor cũ. Với `newVirtualThreadPerTaskExecutor()`, executor thường được tạo theo lifecycle của component/service, còn mỗi task có virtual thread riêng.

## 11. Quan sát và chẩn đoán virtual thread

### 11.1. Những metric nên theo dõi

| Nhóm | Metric |
|---|---|
| Virtual thread | Số virtual thread được tạo, đang sống, hoàn tất và bị cancel |
| Carrier | Số carrier, mức sử dụng scheduler và thời gian carrier bị pin |
| Task | Active/in-flight, queue wait, execution time, deadline exceeded |
| CPU | CPU usage, CPU time/task, throttling, runnable pressure |
| Memory | Heap live set, allocation rate, retained payload, ThreadLocal/context size |
| Dependency | DB active/pending, HTTP connection, socket, timeout và retry |
| Admission | Accepted/rejected, per-tenant quota, pending task và oldest age |

Đừng chỉ đo tổng thread count. Virtual thread count có thể lớn hơn nhiều platform/carrier thread; cần theo dõi cả số task đang sống và tài nguyên mà chúng giữ.

### 11.2. JFR và pinning diagnostics

JFR có thể ghi sự kiện liên quan virtual thread, bao gồm pinning trên các JDK hỗ trợ. Event `jdk.VirtualThreadPinned` giúp tìm trường hợp virtual thread bị pin lâu. Event và tên event phụ thuộc phiên bản JDK; kiểm tra danh sách event của runtime đang chạy.

Trên JDK 21–23, có thể dùng tùy chọn chẩn đoán:

```bash
-Djdk.tracePinnedThreads=full
```

Tùy chọn này giúp in stack trace khi pinning theo cơ chế của các JDK tương ứng, nhưng có overhead và không nên bật tùy tiện trong production lâu dài. Trên JDK 24+, pinning do block trong `synchronized` đã được giải quyết bởi JEP 491; vẫn cần theo dõi native/foreign call và các thư viện có thể giữ carrier.

### 11.3. Thread dump

Thread dump truyền thống tập trung vào platform thread có thể không hiển thị đầy đủ hàng chục nghìn virtual thread theo cách dễ đọc. JDK hiện đại cung cấp công cụ dump virtual thread-aware; cú pháp `jcmd` và định dạng phụ thuộc phiên bản JDK. Kiểm tra `jcmd <pid> help Thread.dump_to_file` trước khi dùng trong môi trường thật.

Khi chẩn đoán, cần phân biệt:

- Virtual thread đang chạy CPU-bound và chiếm carrier.
- Virtual thread đã unmount và đang chờ I/O.
- Virtual thread bị pin trong native/foreign call.
- Virtual thread chờ semaphore/connection pool.
- Virtual thread đã hết deadline nhưng chưa được cancel.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ virtual thread là vô hạn | Heap, FD, connection hoặc native memory cạn | Giới hạn admission và tài nguyên theo dependency |
| Pool virtual thread cố định như platform pool | Làm mất mô hình one-thread-per-task | Dùng executor per task; giới hạn tài nguyên riêng |
| Dùng virtual thread để tăng CPU throughput | Carrier bị chiếm bởi computation dài | CPU executor có giới hạn và chunking |
| Tạo task trước khi admission | Nhiều virtual thread chờ và giữ payload | Admission trước khi tạo task |
| Chờ database vô hạn | Virtual thread và request context giữ heap | Acquisition/query timeout và semaphore/bulkhead |
| Dùng native library blocking không kiểm tra | Carrier có thể bị pin | Kiểm tra JDK/library, đo pinning, dùng async/native API phù hợp |
| Cho rằng mọi `synchronized` đều pin trên mọi JDK | Tối ưu không cần thiết hoặc sai phiên bản | Phân biệt JDK 21–23 với JDK 24+ |
| Bỏ qua ThreadLocal inheritance | Mỗi task giữ context lớn | Giảm context, tắt inheritance khi phù hợp |
| Release permit ngay sau cancel request | Task vẫn chạy và dùng tài nguyên | Release khi task/resource thực sự kết thúc |
| Không đặt deadline | Task chờ mãi, giữ object và lease | Deadline tổng và timeout từng dependency |
| Dùng virtual thread cho mọi workload | CPU-bound/lock-heavy workload có thể không phù hợp | Chọn model theo I/O, CPU và tài nguyên |

## 13. Checklist trước khi chuyển workload sang virtual thread

1. Runtime production có phải JDK 21+ không? Nếu dùng preview trên JDK cũ hơn, flags đã được cấu hình đúng chưa?
2. Framework, driver, HTTP client và thư viện native có hỗ trợ workload virtual thread không?
3. Workload chủ yếu I/O-bound hay CPU-bound?
4. Có đoạn native/foreign call hoặc blocking operation có thể pin carrier không?
5. Nếu chạy JDK 21–23, đã kiểm tra blocking trong `synchronized` chưa?
6. Số tác vụ in-flight và pending task có giới hạn không?
7. Database, HTTP, socket, file descriptor và direct buffer có quota/pool giới hạn không?
8. Có timeout và deadline tổng cho từng request không?
9. Cancellation/interrupt có được xử lý hợp tác không?
10. Task có giữ payload, ThreadLocal hoặc context lớn khi chờ không?
11. Executor được tạo/đóng theo lifecycle của component không?
12. Có metric virtual thread, carrier, pinning, dependency wait, heap và rejection không?
13. Đã load test ở concurrency thực tế và so sánh throughput, p99, CPU, memory và downstream saturation chưa?

## Kết luận

Virtual thread là thread do JVM lập lịch trên carrier platform thread, phù hợp với nhiều workload I/O-bound có nhiều thời gian chờ. API đã được chuẩn hóa từ JDK 21; JDK 19/20 là các bản preview. JDK 24 thay đổi monitor để loại bỏ pinning khi virtual thread block trong `synchronized`, nhưng native/foreign call vẫn cần được đánh giá.

Vòng đời virtual thread gồm tạo, start, mount, unmount khi blocking được hỗ trợ, resume và terminate. Dùng mô hình one virtual thread per task, quản lý executor theo lifecycle và xử lý interrupt/timeout rõ ràng. Quan trọng nhất, virtual thread không thay thế giới hạn tài nguyên: hãy admission trước khi tạo quá nhiều task, giới hạn CPU, database, socket, buffer và pending work, đồng thời theo dõi heap, carrier, pinning và dependency saturation trước khi mở rộng concurrency.
