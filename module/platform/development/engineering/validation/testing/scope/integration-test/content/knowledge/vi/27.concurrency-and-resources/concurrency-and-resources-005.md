# Connection pool, thread pool và giới hạn đồng thời

## 1. Bài toán: xử lý đồng thời không có nghĩa là có vô hạn tài nguyên

Một nền tảng học tập có API ghi danh khóa học, endpoint xuất báo cáo và worker gửi thông báo. Khi 300 học viên cùng nhấn “Đăng ký”, các HTTP requests đi qua server thread, security filter, service transaction và PostgreSQL; một số requests còn gửi thông điệp Kafka hoặc gọi HTTP đến dịch vụ thanh toán.

Ban đầu một bài kiểm thử với một request thường chạy xanh. Nhưng dưới tải đồng thời, sự cố mới xuất hiện:

- 100 request threads cùng chờ 10 connections trong HikariCP; timeout tăng dù CPU còn nhàn.
- Một transaction mở để chờ HTTP bên ngoài giữ connection/row lock quá lâu.
- Executor có hàng đợi rất lớn nên thời gian chờ tăng đến hàng phút, trong khi API vẫn trả `202`.
- Một `@Async` method chạy ở pool khác và không nhìn thấy transaction/fixture chưa commit của test.
- Nhiều thread cùng kiểm tra “chưa tồn tại” rồi ghi một row, gây duplicate hoặc unique violation.
- Một tác vụ không đóng JDBC cursor/connection hoặc không release semaphore, làm pool cạn dần.
- Nhiều application instances mỗi instance cho 20 workers, tổng cộng 200 concurrent jobs đổ vào database chỉ chịu được 50.

**Kiểm thử tích hợp về đồng thời và tài nguyên** không chỉ đo thời gian xử lý, mà cần xác minh: giới hạn nào thực sự được thực thi, điều gì xảy ra khi vượt giới hạn, transaction và resource được trả đúng khi success/error/cancel, và hệ thống có phục hồi sau khi tải giảm hay không.

Bài này thuộc chương **Đồng thời và tài nguyên** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP request thread, application worker thread, reactive event loop và JDBC connection.
2. Giải thích `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime` và metrics HikariCP.
3. Thiết kế thread pool hữu hạn, queue capacity, rejection policy và concurrency bulkhead phù hợp.
4. Tính gần đúng capacity từ tốc độ xử lý, latency, connection budget và số instances.
5. Dùng PostgreSQL Testcontainers kiểm tra connection contention, row locks và commit thực.
6. Viết các test có `CountDownLatch`, `Phaser`, `Awaitility`, deadline và teardown không rò tài nguyên.
7. Phân biệt Spring `@Transactional` với `@Async` và transaction của test JUnit.
8. Kiểm tra timeout, resource release và phục hồi sau saturation mà không dựa vào `Thread.sleep`.
9. Kiểm tra tương tác giữa pool, Kafka/RabbitMQ consumer concurrency và HTTP client limits.
10. Tạo matrix test và checklist cho CI, bao gồm chạy song song và Spring context cache.

## 2. Mô hình các tài nguyên trên đường đi của request

```mermaid
flowchart LR
    HTTP["HTTP clients"] --> TOM["Servlet HTTP connector<br/>maxThreads / connections"]
    TOM --> SEC["Filter / Controller"]
    SEC --> SVC["Service / @Transactional"]
    SVC --> HIKARI["HikariCP<br/>bounded JDBC connections"]
    HIKARI --> PG[("PostgreSQL<br/>sessions / locks")]
    SEC --> ASYNC["ThreadPoolTaskExecutor<br/>workers + queue"]
    ASYNC --> HIKARI
    ASYNC --> REMOTE["HTTP client connection pool"]
    ASYNC --> MSG["Kafka / RabbitMQ"]
    TEST["JUnit / Spring TestContext"] -. "HTTP status + timing" .-> TOM
    TEST -. "worker / queue counts" .-> ASYNC
    TEST -. "active + pending JDBC" .-> HIKARI
    TEST -. "committed DB oracle" .-> PG
```

Một request có thể chiếm nhiều tài nguyên **ở những thời điểm khác nhau**:

1. Socket được chấp nhận bởi HTTP connector; điều này không đồng nghĩa request có worker thread riêng suốt vòng đời.
2. Controller/service chạy ở một thread hoặc event loop tùy web stack.
3. Khi cần query, thread mượn JDBC `Connection` từ pool; nếu hết connections sẽ đợi tối đa thời gian được cấu hình.
4. Transaction có thể giữ connection sau query cho đến khi commit/rollback.
5. Task được chuyển sang executor khác có thể cần **một connection khác** vì transaction/thread context không tự được mang sang.
6. Khi gọi downstream, còn có network client pool, rate limit và timeout.

**Số thread khác số connection**: một thread có thể đang chờ connection mà không giữ connection; một transaction có thể giữ connection trong lúc thread chờ network. Tăng threads không tạo thêm database connections hay capacity CPU một cách kỳ diệu.

### Bảng phân biệt

| Resource | Một đơn vị biểu thị | Ai sở hữu / quản lý? | Hạn chế đặc trưng |
| --- | --- | --- | --- |
| Servlet request thread | Thread thực thi logic request | Servlet container/async dispatch | Thread count/queue |
| Spring application worker | Thread chạy background job | TaskExecutor | Core/max threads, queue |
| JDBC pooled connection | Session/socket JDBC được mượn | HikariCP | Maximum pool size, timeout |
| DB backend session | Session trong PostgreSQL | PostgreSQL | `max_connections`, locks, CPU |
| Reactor event loop | Thread chạy nhiều I/O callbacks | Reactor Netty | Không block dài |
| HTTP outbound connection | Socket tới dependency | HTTP client pool | Max total/per-route, timeout |
| Kafka consumer | Group member đọc partitions | Client/listener container | Partition assignment, poll timing |
| RabbitMQ consumer | Broker delivery subscription | AMQP listener container | Prefetch, acks, consumer concurrency |

## 3. Concurrency, parallelism và throughput là ba đại lượng khác nhau

**Concurrency** là số tác vụ cùng tồn tại/chưa kết thúc; **parallelism** là số tác vụ thực sự đang chạy đồng thời trên CPU hoặc hạ tầng; **throughput** là số tác vụ hoàn tất mỗi đơn vị thời gian.

Ví dụ, 40 HTTP threads chờ PostgreSQL locks không có nghĩa database xử lý 40 transactions song song hiệu quả. Tăng concurrency có thể làm throughput **giảm** do lock contention, context switching và timeout.

### Công thức định hướng

Giả sử tốc độ đến `λ` requests/giây và thời gian xử lý trung bình trong hệ là `W` giây. Trong điều kiện ổn định phù hợp, Little's law cho `L = λ × W`, với `L` là concurrency trung bình. Đây là **quan hệ quan sát**, không bảo đảm latency cho burst hay hệ đang quá tải.

Ví dụ:

```text
Incoming rate:             40 requests/s
Average in-system latency:  0.20 s
Estimated concurrency:     ~8 requests

Nếu downstream latency tăng lên 2 s:
Estimated concurrency:     ~80 requests
```

Với database, một ước lượng thực dụng cho connection demand dựa trên **thời gian connection thực sự được giữ**, không phải toàn bộ HTTP latency:

```text
Estimated DB active connections
  ≈ DB-bound request rate × average connection hold time
```

Không lấy một công thức đơn giản làm sizing production cuối cùng: phân phối p95/p99, transaction locks, retry, scheduler bursts, số app instances và background consumers có thể làm nhu cầu cao hơn. Cần load test, tracing và metrics.

### Capacity budget trên nhiều instances

```text
App instances:                   5
Hikari maximumPoolSize/instance: 12
Maximum potential app sessions:  60

PostgreSQL max_connections:      80
Reserved/admin/other services:   >= 20
```

Đây chỉ là budget minh họa. Mỗi replica có pool riêng; không tính `maximumPoolSize=12` thành giới hạn toàn cụm. Nếu còn reporting workers, migration tools và monitoring connections, cần trừ chúng khỏi ngân sách trước khi chọn size.

## 4. HikariCP: một pool kết nối JDBC không phải kho connection vô hạn

HikariCP quản lý các JDBC connections được tạo/reuse thay vì mỗi query tạo connection mới. Spring Boot thường dùng HikariCP khi có JDBC trên classpath và không bị thay datasource.

### 4.1. Những property quan trọng

| Property Hikari | Ý nghĩa | Điều cần test |
| --- | --- | --- |
| `maximumPoolSize` | Số connections tối đa có thể tồn tại trong pool, bao gồm borrowed/idle | Giới hạn active dưới saturation |
| `minimumIdle` | Mức idle mà pool cố gắng duy trì | Không nhầm với số connections active |
| `connectionTimeout` | Thời gian tối đa chờ lấy connection từ pool trước khi timeout | Từ chối/failure hữu hạn |
| `idleTimeout` | Thời gian giữ idle vượt nhu cầu, tùy cấu hình | Không assert mọi idle connection biến mất tức thì |
| `maxLifetime` | Giới hạn tuổi tối đa của connection trong pool | Không dựa vào connection sống vĩnh viễn |
| `keepaliveTime` | Kiểm tra giữ kết nối idle còn hợp lệ theo cấu hình | Tránh stale connections |
| `validationTimeout` | Giới hạn validation connection | Timeout khi broker/DB/network lỗi |
| `leakDetectionThreshold` | Log cảnh báo nếu connection bị giữ quá lâu | Cảnh báo ≠ proof connection leak |
| `poolName` | Tên phân biệt pool trong logs/metrics | Quan sát đúng datasource |

Một số property có ràng buộc/ngưỡng hợp lệ và hành vi phụ thuộc phiên bản HikariCP. Trong test, đọc lại `HikariConfigMXBean`/config thực tế thay vì giả định YAML property chắc chắn đã được binder áp dụng.

### 4.2. Active, idle, total, threads awaiting

```text
TotalConnections = ActiveConnections + IdleConnections

ActiveConnections = connections đang được mượn
IdleConnections   = connections có sẵn trong pool
ThreadsAwaitingConnection = threads đang chờ borrow
```

Đây là quan hệ khái niệm tại một thời điểm, nhưng metrics JMX được đọc không atomic giữa nhiều threads; không bắt buộc tổng chính xác từng microsecond trong test concurrent. Hãy kiểm tra **bounds** và trạng thái đã được đồng bộ bằng latch thay vì so số liệu trong race không được kiểm soát.

### 4.3. Pool nhỏ không đồng nghĩa query chậm

Một connection pool `maximumPoolSize=1` có thể phục vụ nhiều requests nhanh nếu mỗi transaction chỉ giữ connection vài mili giây. Ngược lại pool `maximumPoolSize=30` vẫn có thể nghẽn nếu 30 transactions cùng chờ row lock.

## 5. Cấu hình HikariCP trong Spring Boot

Một profile chỉ dùng trong test để ép contention:

```yaml
spring:
  datasource:
    hikari:
      pool-name: it-small-pool
      maximum-pool-size: 2
      minimum-idle: 0
      connection-timeout: 1000
      leak-detection-threshold: 0
```

**Đây là YAML minh họa trong bài, không phải yêu cầu tạo file `application-test.yml` trong workspace hiện tại.** `connection-timeout` ở đây tính bằng milliseconds. Đặt timeout khoảng một giây giúp phát hiện connection starvation trong test, nhưng CI quá chậm vẫn có thể cần ngưỡng lớn hơn; không dùng con số này làm SLA production.

### Tách ứng dụng và kiểm thử

Với `@SpringBootTest(properties = {...})`, có thể ép property trong một test class mà không chỉnh cấu hình production:

```java
@SpringBootTest(properties = {
    "spring.datasource.hikari.maximum-pool-size=1",
    "spring.datasource.hikari.minimum-idle=0",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.scheduled-jobs.enabled=false"
})
class JdbcPoolSaturationIT {
    // PostgreSQL Testcontainer, service và assertions.
}
```

Nếu ứng dụng tự tạo `HikariDataSource` hoặc dùng nhiều datasources, cần biết property nào đang gắn với pool cần kiểm tra; Boot auto-config properties không tự điều khiển datasource được dựng thủ công bằng cấu hình khác.

## 6. Borrow, use, return: vòng đời connection

```mermaid
sequenceDiagram
    participant App as Service thread
    participant Pool as HikariCP
    participant DB as PostgreSQL
    App->>Pool: dataSource.getConnection()
    Pool-->>App: Borrowed Connection
    App->>DB: SELECT / UPDATE
    DB-->>App: Result
    App->>Pool: connection.close()
    Note over Pool,DB: close() trả connection về pool;<br/>không nhất thiết đóng socket vật lý
```

Trong JDBC pool, gọi `Connection.close()` lên proxy thường trả connection về pool. Một connection không được trả đúng có thể làm cạn pool dù PostgreSQL không lỗi.

### Dùng try-with-resources

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT count(*) FROM enrollments WHERE course_id = ?")) {

    statement.setObject(1, courseId);
    try (ResultSet rs = statement.executeQuery()) {
        rs.next();
        return rs.getLong(1);
    }
}
```

Trong Spring, nên ưu tiên `JdbcTemplate`/repositories và transaction management để framework đóng resources đúng, thay vì tự mượn connection trong domain service rồi bỏ quên `close()`. Tuy nhiên, integration test vẫn phải kiểm tra code tùy biến, cursor, stream, listener và error paths thực sự release resource.

### Leak detection có thể cảnh báo sai

Hikari `leakDetectionThreshold` log nếu một connection được giữ quá lâu; một query/transaction hợp lệ nhưng rất chậm có thể gây cảnh báo. Ngược lại, không thấy cảnh báo không chứng minh mọi connection đều được trả. Test có oracle tốt hơn: release workers, đợi `activeConnections` về baseline, và thực hiện borrow/query mới thành công.

## 7. Transaction giữ connection trong bao lâu?

Một service sử dụng `@Transactional`:

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final ExternalPaymentClient paymentClient;

    @Transactional
    public EnrollmentResult enroll(EnrollmentRequest request) {
        Enrollment enrollment = repository.save(
            Enrollment.from(request));

        paymentClient.authorize(request.paymentToken());
        return EnrollmentResult.from(enrollment);
    }
}
```

Ví dụ cố ý cho thấy **rủi ro**: nếu transaction đã lấy DB connection và gọi payment API chậm trong phạm vi transaction, connection/row lock có thể bị giữ cho đến commit/rollback. Dời HTTP call ra ngoài transaction cần cân nhắc consistency, idempotency/outbox/compensation; không đơn giản sắp xếp lại hai dòng code rồi tuyên bố atomicity vẫn giữ nguyên.

### Mốc khác nhau

```text
Request thread enters @Transactional method
    → transaction context established
    → connection may be acquired lazily depending on stack
    → SQL uses connection
    → remote call blocks while transaction context still open
    → commit/rollback
    → connection returned to pool
```

**Không khẳng định mọi `@Transactional` lập tức mượn connection khi vào method**: datasource proxy, Hibernate connection handling mode, isolation và transaction manager ảnh hưởng thời điểm acquisition. Test cần đo connection borrow/transaction thực tế nếu thời điểm đó quan trọng.

### Query hết transaction có thể vẫn giữ resource

Nếu method trả `Stream<T>` từ JPA/JDBC mà caller chưa đóng stream, result set/connection có thể còn sống. Test có thể chạy một stream query qua resource thật, cancel/close và xác minh connection trở lại. Không rely vào finalizer/GC để đóng cursor.

## 8. Propagation và connection starvation: REQUIRES_NEW không miễn phí

Spring `@Transactional(propagation = Propagation.REQUIRES_NEW)` tạo một **transaction độc lập** với transaction hiện tại. Khi có transaction ngoài, Spring suspend context cũ và bắt đầu transaction mới; với `DataSourceTransactionManager` và tài nguyên JDBC cụ thể, điều này có thể cần **một connection bổ sung** trong khi connection ngoài vẫn đang được giữ.

### Ví dụ nguy hiểm

```java
@Service
class EnrollmentOrchestrator {
    private final AuditService audit;
    private final EnrollmentRepository repository;

    @Transactional
    public void process(UUID enrollmentId) {
        repository.markProcessing(enrollmentId);
        audit.recordAttempt(enrollmentId);
        repository.markProcessed(enrollmentId);
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID enrollmentId) {
        // INSERT audit record trong transaction độc lập.
    }
}
```

Giả sử 5 threads đã giữ 5 connections của pool size 5 ở transaction ngoài. Cả 5 đồng thời gọi `recordAttempt()` và đợi connection cho transaction mới. Không connection nào còn trống vì connections ngoài chưa được trả. Kết quả thường là pool acquisition timeout, không phải một deadlock SQL kinh điển.

### Những điểm cần phân biệt

| Propagation | Ý nghĩa | Tác động resource có thể có |
| --- | --- | --- |
| `REQUIRED` | Join transaction hiện tại hoặc mở mới | Có thể dùng cùng transaction-bound JDBC connection |
| `REQUIRES_NEW` | Suspend transaction ngoài, bắt đầu transaction độc lập | Có thể cần thêm connection |
| `NESTED` | Savepoint trong transaction hiện có khi manager hỗ trợ | Thường không cần một connection ngoài riêng; hỗ trợ tùy transaction manager |
| `NOT_SUPPORTED` | Chạy không có transaction hiện tại | Transaction ngoài bị suspend; JDBC call có thể mượn connection theo riêng |
| `SUPPORTS` | Có transaction thì join, không thì chạy không có | Phụ thuộc caller |

Không tự suy propagation chỉ từ annotation: Spring AOP proxy/self-invocation, loại transaction manager và method visibility ảnh hưởng việc advice có thực sự chạy. Khi test resource starvation, gọi qua bean proxy thực.

### Invariant cho integration test

1. Xác minh cấu hình `REQUIRES_NEW` thực sự tạo transaction độc lập.
2. Giữ các outer transactions bằng latch trên nhiều threads, ép pool nhỏ.
3. Quan sát inner transactions timeout hoặc tiến triển theo capacity đã cấp.
4. Release toàn bộ outer transactions trong `finally`.
5. Đợi Hikari active/pending về baseline và query DB tiếp thành công.

Không dùng kiểu test này trong database/schema đang được worker khác chia sẻ vì nó cố ý chiếm connections.

## 9. ThreadPoolExecutor: core, maximum và queue capacity

`ThreadPoolExecutor` quyết định nhận task theo trình tự chung:

1. Chưa đạt `corePoolSize`: tạo core worker cho task.
2. Đã đủ core workers: thử đưa task vào work queue.
3. Queue đầy, chưa đạt `maximumPoolSize`: có thể tạo thêm worker.
4. Queue đầy và đã đạt max workers, hoặc executor đã shutdown: gọi rejection handler.

### Một cấu hình dễ hiểu

```text
corePoolSize = 2
maximumPoolSize = 4
queueCapacity = 3

Task 1-2: chạy trên core workers (nếu chưa có core workers).
Task 3-5: có thể xếp hàng khi core workers đang bận.
Task 6-7: có thể tạo thêm workers khi queue đã đầy.
Task 8: bị từ chối nếu 4 workers vẫn bận và queue có 3 items.
```

Đây là tình huống được **đồng bộ để các workers giữ bận**, không phải bảo đảm thứ tự scheduling tuyệt đối trong mọi runtime. Nếu tasks hoàn thành trong lúc submit, queue có thể được drain và task 8 được nhận.

### Mối quan hệ với queue type

| Queue | Đặc trưng | Rủi ro |
| --- | --- | --- |
| `LinkedBlockingQueue` có capacity | FIFO bounded | Latency đợi tăng khi gần đầy |
| `LinkedBlockingQueue` không chỉ định capacity | Có giới hạn mặc định rất lớn theo JDK | Gần như unbounded, dễ giữ quá nhiều tasks |
| `ArrayBlockingQueue` | FIFO bounded theo array | Phù hợp test saturation |
| `SynchronousQueue` | Handoff trực tiếp, không chứa tasks chờ | Khi workers bận, tăng worker tới max hoặc reject |
| `PriorityBlockingQueue` | Ưu tiên theo comparator | Không tự bounded, starvation item ưu tiên thấp |

**Tăng `maximumPoolSize` không có nghĩa executor lập tức mở nhiều threads** nếu work queue còn chỗ. Với queue capacity quá lớn, tasks thường xếp hàng thay vì tăng threads sau core.

## 10. Spring ThreadPoolTaskExecutor và lifecycle

Một bean service minh họa:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EnrollmentWorkerConfiguration {

    @Bean("enrollmentExecutor")
    ThreadPoolTaskExecutor enrollmentExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(10);
        executor.setThreadNamePrefix("enrollment-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

Đây là con số minh họa, không phải sizing production. **Để Spring quản lý lifecycle initialization** của bean, không gọi `initialize()` thủ công trong factory method nếu container đã làm điều đó. Ngược lại, trong một unit/integration test tự tạo executor bằng `new ThreadPoolTaskExecutor()` ngoài context, cần `initialize()` trước khi `execute()`.

### Spring có thể dịch exception

Với JDK executor, `AbortPolicy` báo `RejectedExecutionException`. Với `ThreadPoolTaskExecutor`, Spring TaskExecutor API có thể dịch sang `TaskRejectedException`. Hãy test exception thực tế của bean và phiên bản Spring, không hardcode một class nếu code dùng interface khác.

### Các policy phổ biến

| Policy | Khi pool và queue đầy | Lời khuyên kiểm thử |
| --- | --- | --- |
| `AbortPolicy` | Throw rejection rõ | Assert caller thấy lỗi, task không chạy |
| `CallerRunsPolicy` | Chạy task trên thread submit nếu executor chưa shutdown | Assert thread identity và HTTP latency/timeout policy |
| `DiscardPolicy` | Bỏ task im lặng | Không dùng cho work cần bảo đảm xử lý; test nhận diện loss |
| `DiscardOldestPolicy` | Bỏ task chờ đầu queue rồi thử enqueue mới | Dễ vi phạm business ordering; cần business contract cho phép |

`CallerRunsPolicy` có thể biến HTTP request thread thành worker nặng; nếu đó là Reactor event-loop, blocking JDBC/CPU task sẽ ảnh hưởng những requests khác. Nó không phải giải pháp tổng quát cho backpressure.

### Virtual threads không loại bỏ mọi giới hạn

Các phiên bản Java/Spring mới có thể sử dụng virtual threads cho tác vụ blocking theo cấu hình. Virtual threads giúp xử lý số lượng tác vụ blocked lớn hơn với ít platform threads hơn trong nhiều trường hợp, **nhưng vẫn mượn JDBC connections, dùng DB locks, memory và downstream quotas**. Test vẫn cần giới hạn concurrency phù hợp tài nguyên; không tăng vô hạn work chỉ vì thread creation rẻ hơn.

## 11. @Async, transaction và thread context

`@Async` chạy method qua một executor nếu được gọi qua Spring proxy và async support được bật.

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class GradeProjectionService {
    private final GradeRepository grades;

    GradeProjectionService(GradeRepository grades) {
        this.grades = grades;
    }

    @Async("enrollmentExecutor")
    @Transactional
    public CompletableFuture<Void> recordGrade(
            UUID submissionId, int score) {
        grades.upsertScore(submissionId, score);
        return CompletableFuture.completedFuture(null);
    }
}
```

Đây là ví dụ framework wiring với repository giả định. Nếu bean khác gọi method qua proxy, transactional advice có thể bắt đầu transaction **trong worker thread**; không tự kế thừa transaction hiện tại của caller thread.

### Bẫy khi caller cũng @Transactional

```java
@Transactional
public void submit(Submission submission) {
    submissionRepository.save(submission);
    gradeProjectionService.recordGrade(submission.id(), 80);
}
```

Nếu transaction caller chưa commit mà worker query submission ở một connection/transaction khác, worker có thể **không thấy row mới** hoặc bị block bởi lock, tùy DB isolation. Worker cũng có thể hoàn tất/commit trước caller rollback, gây side effect sai.

**Cách thiết kế thay thế:** phát sự kiện hậu commit, transactional outbox, hoặc durable work row được commit cùng transaction; worker chỉ xử lý khi dữ liệu đã visible. Chọn theo yêu cầu consistency. Không thêm `Thread.sleep(100)` trong worker để “đợi transaction commit”.

### Self-invocation và proxy

Gọi `this.recordGrade(...)` từ method cùng class có thể bỏ qua `@Async` proxy; test chỉ thấy method chạy trên HTTP thread nhưng vẫn xanh. Dùng bean riêng hoặc gọi qua proxy đúng cấu trúc; trong test, assert thread/correlation và transaction-bound behavior nếu đó là invariant.

### Kết quả Future

`CompletableFuture` từ `@Async` có thể completed exceptionally khi execution fail; submission rejection có thể phát sinh ngay khi gọi proxy. Test phải kiểm tra cả hai thời điểm và release resources trong `finally`.

## 12. Servlet thread pool khác HTTP connections và async requests

Trong Spring MVC chạy embedded servlet container như Tomcat, thường có nhiều giới hạn:

- Max HTTP worker threads (ví dụ Tomcat `server.tomcat.threads.max`).
- Số kết nối HTTP tối đa và accept backlog (ví dụ `server.tomcat.max-connections`, `server.tomcat.accept-count`, tùy version/connector).
- Connection timeout, keep-alive settings, HTTP/2 multiplexing.
- Async servlet request lifecycle khi sử dụng `DeferredResult`, `Callable` hoặc `SseEmitter`.
- Application `TaskExecutor` riêng cho background tasks.

**Không đồng nhất HTTP socket và Java worker thread.** Một keep-alive connection có thể xử lý nhiều requests theo thời gian; một asynchronous request có thể giải phóng servlet worker thread trong lúc chờ nhưng vẫn chiếm connection, response state và tài nguyên khác.

### Một kịch bản test

```text
Given:
  WebEnvironment.RANDOM_PORT.
  HTTP requests A và B cùng gọi service cần DB.
  Worker A giữ DB connection trong transaction có latch.
  Hikari pool=1, connectionTimeout hữu hạn.

When:
  Request B đi vào service, thử borrow connection.

Then:
  B nhận timeout/error mapping theo hợp đồng, không treo vô hạn.
  HTTP thread không biến thành leak sau khi B kết thúc.
  Release A; request C tiếp theo thành công.
```

Không bắt mọi lỗi connection acquisition thành HTTP 429. Đây thường là **internal resource exhaustion**, nên API có thể trả 503 theo hợp đồng. Không lộ database password, stack trace hoặc SQL statement có PII trong error body.

### Test @WebMvcTest không kiểm tra server pool

`@WebMvcTest` với `MockMvc` hữu ích kiểm tra controller/error mapping nhưng không đi qua TCP connector/Tomcat real thread pool. Nếu mục tiêu là giới hạn HTTP threads/connection accept queue, dùng HTTP server thật qua `RANDOM_PORT` và client tạo parallel requests.

## 13. Reactor Netty và thread pools blocking

Spring WebFlux trên Reactor Netty dùng event-loop để phục vụ nhiều I/O operations. **Không chạy JDBC blocking, `Thread.sleep` hoặc xử lý CPU dài trực tiếp trên event-loop** chỉ vì method trả `Mono`/`Flux`.

Một pattern tách blocking call:

```java
Mono<Enrollment> findEnrollment(UUID id) {
    return Mono.fromCallable(() -> blockingJdbcRepo.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Ví dụ chỉ cho thấy chuyển blocking work khỏi event loop; `boundedElastic` có giới hạn thread và queue được cấu hình/phiên bản quyết định, **không** làm database connection pool tăng capacity. Nếu cần strict concurrency budget hoặc sự cách ly workload, dùng scheduler/executor chuyên biệt hoặc semaphore bên cạnh giới hạn Hikari.

### Reactive backpressure không giải phóng connection theo phép màu

Một reactive publisher kiểm soát `request(n)` có thể giảm số item đang xử lý, nhưng:

- JDBC driver truyền thống vẫn dùng blocking connections nếu code gọi nó.
- Một R2DBC connection pool có cấu hình khác HikariCP.
- Hot sinks có thể có buffer/overflow semantics riêng.
- HTTP client và Kafka sender còn có buffers/in-flight requests.
- Cancel stream phải release connection/transaction hoặc driver resources theo đúng API.

**Không dùng Hikari metrics để kết luận về R2DBC pool**: chúng là hai loại connection pool khác nhau. Nếu dự án dùng R2DBC, chọn đúng pool metrics và transactional model.

## 14. Outbound HTTP connection pool cũng giới hạn concurrency

Khi một worker gọi API thanh toán/chấm bài bên ngoài, có thể đồng thời chịu:

1. Thread budget của worker.
2. Connection pool HTTP client (max total/per host).
3. Connect timeout, read/response timeout và acquire timeout của client.
4. Concurrency/rate quota do remote service áp dụng.

### Kịch bản WireMock

```text
Given:
  HTTP client thực, maximum connections per route = 1.
  WireMock response A được giữ cho đến khi test thả latch/
  fault proxy được cấu hình cho độ trễ xác định.

When:
  Request B cũng gọi cùng host.

Then:
  B chờ đến khi connection free, hoặc fail theo pool acquire timeout.
  Error được map thành retryable/bulkhead exception đúng contract.
  Sau release A, request C thành công.
```

WireMock có thể giả latency/HTTP response code và request journal, nhưng để test socket-level pool acquire contention chính xác, cần cấu hình client pool thật và điều khiển request A đúng điểm; không chỉ dùng `Thread.sleep` trong test. Nếu đối tác chậm, caller nên có deadline và retry budget để không giữ app worker mãi.

## 15. Bulkhead và Semaphore: giới hạn tác vụ đang vào phụ thuộc

Nếu downstream chịu tối đa 4 calls đồng thời, có thể dùng semaphore bulkhead dù executor có 20 threads. Nó bảo vệ dependency theo **in-flight operations** thay vì đơn thuần số threads.

```java
import java.time.Duration;
import java.util.concurrent.Semaphore;

final class BoundedGradeGateway {
    private final Semaphore permits = new Semaphore(4);
    private final GradeRemoteClient client;

    BoundedGradeGateway(GradeRemoteClient client) {
        this.client = client;
    }

    GradeResult grade(UUID submissionId) {
        if (!permits.tryAcquire()) {
            throw new GradingCapacityExceededException();
        }
        try {
            return client.grade(submissionId);
        } finally {
            permits.release();
        }
    }
}
```

`GradeRemoteClient`, `GradeResult` và custom exception là application types giả định. `tryAcquire()` ở đây **fail-fast**, không xếp hàng. Nếu muốn chờ có giới hạn, dùng `tryAcquire(timeout, unit)` và xử lý `InterruptedException` đúng; không giữ permit nếu chưa acquire thành công.

### Bốn invariant

- Tối đa 4 calls vào remote dependency cùng lúc.
- Request thứ năm nhận typed rejection nếu cả 4 permits đang được giữ.
- Success, exception và cancellation đều không rò permits.
- Sau khi 4 calls hoàn thành, request tiếp theo có thể chạy.

`Semaphore` trong mỗi JVM chỉ bảo vệ một instance. Khi có 10 replicas, mỗi replica có 4 permits có thể tạo 40 concurrent calls toàn hệ. Muốn **giới hạn toàn cụm**, cần cơ chế shared/quota/distributed coordinator đúng hợp đồng.

## 16. Giới hạn đồng thời trên nhiều instances

Các giới hạn “per-instance” thường bị nhầm với giới hạn toàn hệ thống.

```text
5 application instances
  × 8 worker threads per instance
  = up to 40 active workers in the cluster

5 Hikari pools
  × 10 connections per instance
  = up to 50 connections toward PostgreSQL

1 shared external grading API
  allowed concurrency = 20
```

Nếu tất cả worker đều gọi grading API, `8 threads/instance` không đảm bảo giới hạn toàn cụm 20. Cần service-level quota, centralized scheduling, distributed semaphore/leases hoặc load balancer admission policy phù hợp. Redis/DB-backed distributed semaphores cũng có failure modes: lease hết hạn, network partition, worker giữ permit quá lâu và fencing.

### Test đúng cấp độ

| Giới hạn | Mức áp dụng | Cần bao nhiêu process/instances để chứng minh? |
| --- | --- | --- |
| `ThreadPoolTaskExecutor.maxPoolSize` | Một bean trong JVM | Một application context đủ cho behavior cục bộ |
| Hikari `maximumPoolSize` | Một datasource pool | Một context đủ cho pool, nhiều contexts cho tổng ngân sách |
| Tenant quota trong DB | Theo tenant trên nhiều instances | Ít nhất hai concurrent transactions/clients |
| Distributed lock/lease | Toàn cụm dùng shared store | Hai independent actors/contexts, cùng DB/Redis |
| Kafka consumer group partition assignment | Các consumers trong một group | Hai consumer members đủ để test sharing |
| HTTP connection cap server | Theo connector instance | Một server thật để test cục bộ, nhiều khi kiểm tra LB |

Không gọi thử hai methods từ cùng instance dưới `synchronized` rồi kết luận hệ thống đã chặn concurrent jobs trên Kubernetes. Mutex trong JVM không xuyên process.

## 17. JUnit xác định concurrency bằng CountDownLatch và Phaser

Để test được một giới hạn, phải khiến các workers **cùng đi tới điểm kiểm thử**. Chỉ bắn một loạt `CompletableFuture.supplyAsync(...)` rồi đo `activeCount` là dễ flaky vì tasks có thể kết thúc trước khi quan sát.

### Một mẫu kiểm tra giới hạn active workers

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ExecutorCapacityIT {

    @Test
    void allowsOneRunningAndOneQueuedThenRejectsNext()
            throws Exception {

        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(1);
        pool.setMaxPoolSize(1);
        pool.setQueueCapacity(1);
        pool.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        pool.setWaitForTasksToCompleteOnShutdown(true);
        pool.setAwaitTerminationSeconds(10);
        pool.initialize(); // Tạo thủ công ngoài Spring context.

        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);
        CountDownLatch secondFinished = new CountDownLatch(1);
        AtomicInteger rejectedExecuted = new AtomicInteger();

        try {
            pool.execute(() -> {
                workerStarted.countDown();
                try {
                    if (!releaseWorker.await(
                            10, TimeUnit.SECONDS)) {
                        throw new AssertionError(
                            "Worker was never released");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(workerStarted.await(
                5, TimeUnit.SECONDS)).isTrue();

            pool.execute(secondFinished::countDown);
            assertThat(pool.getThreadPoolExecutor()
                .getQueue().size()).isEqualTo(1);

            assertThatThrownBy(() -> pool.execute(
                rejectedExecuted::incrementAndGet))
                .isInstanceOf(TaskRejectedException.class);

            assertThat(rejectedExecuted.get()).isZero();
        } finally {
            releaseWorker.countDown();
            pool.shutdown();
        }

        assertThat(secondFinished.getCount()).isZero();
        assertThat(rejectedExecuted.get()).isZero();
    }
}
```

Đây là bài test cho **Spring TaskExecutor thật**, chưa qua HTTP hoặc database. Với bean do Spring quản lý, không tự initialize/shutdown trong mỗi request; dùng context lifecycle. `setWaitForTasksToCompleteOnShutdown(true)` và `setAwaitTerminationSeconds` giúp test không thoát khi task hai vẫn chạy.

### Tại sao việc kiểm tra queue size đáng tin ở ví dụ này?

Task đầu đã báo `workerStarted` rồi đợi `releaseWorker`. Vì `core=max=1`, không có worker khác lấy task hai khỏi queue. Task hai đã được `execute` chấp nhận, nên queue hiện có đúng một item. Task ba phải bị từ chối. Nếu không khóa worker như vậy, `queue.size()==1` chỉ đúng ở một khoảnh khắc may rủi.

### Dùng Phaser khi kiểm tra max concurrency

Với N workers, `Phaser` giúp tất cả worker đến cùng một barrier trước khi rời critical section. Test ghi `inFlight.incrementAndGet()` khi vào và giảm trong `finally`, đồng thời cập nhật `maxObserved.accumulateAndGet(value, Math::max)`. Nếu dùng semaphore limit=4 nhưng tạo 20 concurrent tasks, assert `maxObserved <= 4` và mọi accepted task kết thúc trong deadline.

Phaser dễ làm suite treo nếu một task không tham gia; mọi barrier phải có cancellation/timeout/cleanup plan. Khi chỉ cần giữ một worker, `CountDownLatch` đơn giản hơn.

## 18. PostgreSQL Testcontainers: kiểm tra pool thật bị cạn

Để kiểm tra Hikari acquisition timeout, không cần giả lập SQL lỗi bằng Mockito. Ta có thể dùng **PostgreSQL container thật** và một datasource pool chỉ cho một connection.

### 18.1. Test fixture Spring Boot

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.zaxxer.hikari.HikariDataSource;

@Tag("integration")
@Tag("resources")
@Testcontainers
@SpringBootTest(properties = {
    "spring.datasource.hikari.maximum-pool-size=1",
    "spring.datasource.hikari.minimum-idle=0",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.scheduled-jobs.enabled=false"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class JdbcPoolCapacityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired HikariDataSource dataSource;

    // Test method ở mục 18.2.
}
```

Giả định Boot đang tạo đúng một HikariDataSource; nếu ứng dụng dùng routing datasource hoặc pool khác, test cần inject đúng bean bằng qualifier. Docker engine phải khả dụng; Flyway/Liquibase migrations cần chạy xong trước khi test sử dụng domain tables. `@DirtiesContext` ở đây có chủ đích để context không bị tái sử dụng sau khi class-scoped container dừng; không cần nó cho mỗi method chỉ để cleanup dữ liệu.

### 18.2. Mượn hết connection và chờ timeout

Thêm method sau vào class ở trên:

```java
import java.sql.Connection;
import java.sql.SQLTransientConnectionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void timesOutAtCapacityAndRecoversAfterConnectionReturn()
        throws Exception {
    CountDownLatch connectionBorrowed = new CountDownLatch(1);
    CountDownLatch releaseConnection = new CountDownLatch(1);
    ExecutorService holder = Executors.newSingleThreadExecutor();

    Future<?> hold = holder.submit(() -> {
        try (Connection connection = dataSource.getConnection()) {
            connectionBorrowed.countDown();
            if (!releaseConnection.await(
                    10, TimeUnit.SECONDS)) {
                throw new AssertionError("Borrow holder timed out");
            }
        } catch (Exception failure) {
            throw new RuntimeException(failure);
        }
    });

    try {
        assertThat(connectionBorrowed.await(
            5, TimeUnit.SECONDS)).isTrue();

        assertThat(dataSource.getHikariPoolMXBean()
            .getActiveConnections()).isEqualTo(1);

        assertThatThrownBy(() -> {
            try (Connection ignored =
                     dataSource.getConnection()) {
                // maxPoolSize=1, connection đã bị giữ.
            }
        }).isInstanceOf(SQLTransientConnectionException.class);
    } finally {
        releaseConnection.countDown();
        try {
            hold.get(10, TimeUnit.SECONDS);
        } finally {
            holder.shutdownNow();
        }
    }

    try (Connection recovered = dataSource.getConnection()) {
        assertThat(recovered.isValid(2)).isTrue();
    }

    assertThat(dataSource.getHikariPoolMXBean()
        .getActiveConnections()).isZero();
}
```

**Ý nghĩa bằng chứng:** một thread đã mượn connection, thread khác không lấy được connection thứ hai và nhận lỗi trong deadline, sau khi trả connection thì pool vẫn phục vụ một borrow/query mới. Test không dùng `Thread.sleep`; timeout `connectionTimeout` là timeout của chính Hikari đang được kiểm tra.

### 18.3. Những giới hạn của ví dụ

- Đoạn test không chứng minh transaction rollback: nó giữ một connection **raw JDBC**, không có `@Transactional`. Muốn kiểm tra transaction/cursor leak, chạy service qua Spring proxy và đồng bộ đúng vị trí.
- Không cần assert `getThreadsAwaitingConnection()==1` ở mọi thời điểm: metric là snapshot và test thread đang block khó quan sát bằng lệnh tuần tự. Có thể dùng thread thứ ba và Awaitility khi đó là invariant.
- Nếu một scheduler/listener khác tự dùng datasource trong lúc test, sẽ nhiễu. Disable các background workers ngoài scope và cô lập context.
- Nếu Hikari acquisition timeout bị bọc trong một `DataAccessException` ở tầng repository, test controller/service phải assert **exception translation** của tầng đó chứ không nhất thiết `SQLTransientConnectionException` trực tiếp.

## 19. Test transaction thật với row lock

Connection pool starvation và database lock contention thường cho cùng triệu chứng “request chậm”, nhưng là hai nguyên nhân khác nhau.

### PostgreSQL row lock

```sql
-- Session A:
BEGIN;
UPDATE seats
SET reserved_count = reserved_count + 1
WHERE course_id = '22222222-2222-4222-8222-222222222222';
-- Giữ transaction mở, chưa COMMIT.

-- Session B:
BEGIN;
SET LOCAL lock_timeout = '500ms';
UPDATE seats
SET reserved_count = reserved_count + 1
WHERE course_id = '22222222-2222-4222-8222-222222222222';
-- Có thể bị lock timeout nếu A vẫn giữ row lock.
```

Test cần tạo table fixture và seed row trước, dùng **hai connections/transactions độc lập**, có latch xác nhận Session A đã thực sự cập nhật row rồi giữ transaction chưa commit. Session B mới chạy update; kiểm tra SQLSTATE/exception đúng lock timeout. Cuối cùng thả A/rollback hoặc commit theo scenario, rồi xác minh dữ liệu bằng query độc lập.

### Không trộn các loại timeout

| Loại timeout | Thời điểm | Ví dụ |
| --- | --- | --- |
| Hikari `connectionTimeout` | Chưa borrow được JDBC connection | Pool cạn |
| PostgreSQL `lock_timeout` | Chờ acquire lock quá lâu | Row bị transaction khác giữ |
| PostgreSQL `statement_timeout` | SQL statement chạy quá lâu | Query/lock wait |
| Spring transaction timeout | Transaction vượt timeout policy | Cách enforcement phụ thuộc transaction manager |
| HTTP response timeout | Downstream chậm trả response | External call |
| Executor queue wait | Task chưa được worker chạy | Pool đã bận |

Nếu bài test chỉ mong “có timeout” mà không phân biệt nguyên nhân, một pool cạn có thể khiến test lock contention xanh giả **trước khi SQL lock được truy cập**.

## 20. Race condition: check-then-insert không được giải quyết bằng nhiều threads

Tình huống ghi danh:

```text
Thread A: SELECT enrollment WHERE user_id=U AND course_id=C → none
Thread B: SELECT enrollment WHERE user_id=U AND course_id=C → none
Thread A: INSERT (U,C)
Thread B: INSERT (U,C)
```

Nếu bảng không có unique constraint, hai rows trùng có thể cùng commit. Nếu có constraint, một transaction sẽ thất bại hoặc upsert theo chính sách. `synchronized` ở một service instance không bảo vệ requests đi vào nhiều JVMs.

### Database invariant

```sql
ALTER TABLE enrollments
ADD CONSTRAINT ux_enrollment_user_course
UNIQUE (user_id, course_id);
```

Đây là schema minh họa; nếu nghiệp vụ cho phép user đăng ký lại sau khi hủy hoặc có nhiều lần đăng ký theo kỳ, unique key phải gắn đúng domain semantics (có thể là partial unique index theo status).

### Kịch bản integration test

1. Seed `userId`/`courseId` duy nhất, commit fixture.
2. Dùng hai threads hoặc hai HTTP clients cùng gọi API, barrier để requests bắt đầu gần nhau.
3. Cho service/DB phải tranh trên cùng business key; nếu cần tái tạo race ổn định, dùng hook/test fixture tại điểm sau khi kiểm tra tồn tại và trước insert.
4. Đợi cả requests kết thúc trong deadline.
5. Query PostgreSQL ở transaction độc lập thấy **không quá một active enrollment**.
6. Kiểm tra HTTP statuses đúng policy: một `201`, yêu cầu còn lại `200` idempotent hoặc `409`, tùy hợp đồng.
7. Outbox/audit event không bị nhân đôi ngoài business semantics.

**Không chỉ assert count method repository calls.** Hai calls có thể xảy ra, nhưng điều cần bảo vệ là committed database state và external effects.

### Optimistic locking

Với `@Version` JPA, hai updates cùng entity version có thể gây `OptimisticLockException`/translated concurrency exception. Test dùng hai transactions đọc cùng version, đồng bộ trước update/flush và kiểm tra một commit được chấp nhận theo policy, transaction còn lại fail/retry; không để first-level persistence context che DB state.

### Pessimistic locking

`SELECT ... FOR UPDATE` có thể serialize các cập nhật vào cùng row nhưng giữ lock lâu làm giảm throughput. Test cần kiểm tra lock timeout và có chiến lược tránh deadlock khi lock nhiều rows theo thứ tự khác nhau.

## 21. Transaction trong test JUnit và những “pass giả”

Spring TestContext hỗ trợ `@Transactional` trên test method. Với một số loại integration test, transaction của test tự rollback sau test; điều này hữu ích cho cleanup nhưng dễ làm hiểu sai concurrency/commit.

### 21.1. Test transaction không truyền sang thread khác

```java
@Test
@Transactional
void thisTestTransactionDoesNotCoverWorkerThread() {
    repository.save(new Enrollment(...));
    asyncService.handle(...);
    // Worker chạy ở thread khác; dữ liệu test có thể chưa commit.
}
```

Ví dụ là skeleton minh họa. Spring transactions thường gắn với thread hiện tại qua transaction synchronization; `@Async` workers, HTTP server thread trong `RANDOM_PORT` và threads tạo bằng `Executors` không tự join test-managed transaction. Worker có thể:

- Không thấy row fixture vừa save vì transaction test chưa commit.
- Timeout khi tranh lock với transaction test.
- Commit side effect riêng rồi còn đó dù test transaction rollback.

Vì thế, với test concurrency qua HTTP/worker, hãy **seed fixture đã commit trước khi phát request**, hoặc dùng `TransactionTemplate`/`TestTransaction` có chủ đích. Dọn dữ liệu theo correlation/business ID hoặc database/schema riêng.

### 21.2. MockMvc đồng bộ có khác biệt

`MockMvc` có thể thực thi MVC request trong test thread với transaction test vẫn active; service `@Transactional(REQUIRED)` có thể join test transaction. Một query trong test cùng persistence context có thể thấy write chưa commit và test vẫn xanh, trong khi API thật qua socket chạy ở thread khác có commit boundary khác.

Muốn chứng minh committed state sau HTTP, dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` và một HTTP client thật, sau đó query DB độc lập; hoặc đảm bảo service transaction riêng đã kết thúc rồi mới assert.

### 21.3. EntityManager cache cũng che lỗi

JPA first-level persistence context có thể trả entity cũ nếu test không `flush()/clear()` khi muốn đọc database state. Đối với race/locking test, dùng query độc lập qua `JdbcTemplate` trên kết nối/transaction mới sau khi tất cả futures hoàn tất.

### 21.4. Test timeout không phải transaction timeout

`assertTimeoutPreemptively` của JUnit có thể chạy executable trên thread khác, gây bất ngờ với Spring test-managed transaction/thread-bound context. Ưu tiên latch/future deadlines, Awaitility hoặc `assertTimeout` phù hợp và teardown có kiểm soát; nếu dùng preemptive timeout, hiểu rõ thread/transaction consequences.

## 22. Kafka consumers: listener concurrency phải phù hợp partitions và DB pool

Trong một service xử lý `EnrollmentCreated`, Spring Kafka listener có thể cấu hình concurrency=8. Nhưng topic chỉ có 3 partitions, nên một consumer group thường chỉ có tối đa 3 members cùng lúc được assign partitions đó. Đồng thời mỗi record handler có thể cần một JDBC connection.

```mermaid
flowchart TD
    K[("Kafka topic: 3 partitions")] --> LC["Spring Kafka listener container<br/>concurrency=8"]
    LC --> P0["Assigned consumer for partition 0"]
    LC --> P1["Assigned consumer for partition 1"]
    LC --> P2["Assigned consumer for partition 2"]
    P0 --> PG[("Hikari pool / PostgreSQL")]
    P1 --> PG
    P2 --> PG
```

### Các giới hạn khác nhau

| Cấu hình | Kiểm soát | Không kiểm soát trực tiếp |
| --- | --- | --- |
| `@KafkaListener(concurrency=...)` hoặc container concurrency | Số child consumers trong group | Global number of consumers across replicas |
| Topic partitions | Parallel assignment cho group | SQL connections, CPU |
| `max.poll.records` | Số records tối đa trả về mỗi `poll` | Số records còn lưu ở broker |
| Consumer `pause()/resume()` | Tạm ngừng fetch theo partitions | Producer tiếp tục ghi log |
| Hikari pool size | Concurrent borrowed JDBC connections | Kafka lag và group assignment |
| Consumer ack mode | Thời điểm commit offset | Atomic commit vào DB ngoài Kafka |

### Failure mode

Một listener lấy batch 500 records, rồi gọi `CompletableFuture.runAsync` cho từng record vào một executor không giới hạn. Điều đó có thể làm Hikari pool cạn, trong khi offset được commit sớm. Nếu process chết sau commit offset nhưng trước DB side effect, event bị mất ở consumer application.

**Thiết kế test:** ghi record IDs duy nhất, giữ worker DB bằng latch, đo `activeConnections`, pending queue và consumer lag; kiểm tra ack/commit theo chính sách sau DB commit. Khi thả workers, mọi event cần đạt committed state idempotently. Không suy từ Kafka producer ack rằng Spring Kafka consumer đã chạy xong.

### Hai instances cùng group

Nếu muốn test concurrency thực của consumer group, chạy hai listener containers/contexts cùng group và topic; ghi nhận partition assignment. Test không nên đòi cả hai consumers nhận **cùng** record nếu họ cùng group. Muốn fan-out tới projection và analytics độc lập, dùng hai group IDs.

## 23. RabbitMQ: consumer concurrency, prefetch và tài nguyên

Spring AMQP listener container có thể chạy nhiều consumers để xử lý một queue. Với `prefetchCount=20` và 5 consumers, có thể có nhiều unacknowledged deliveries đồng thời; con số chính xác phụ thuộc container/AMQP version, channel và broker policy.

### Những ngưỡng cần phối hợp

- `concurrentConsumers`, `maxConcurrentConsumers` hoặc concurrency configuration.
- `prefetchCount`, ack mode `AUTO`/`MANUAL`, message conversion.
- DB pool `maximumPoolSize`.
- Worker timeout, retry/requeue, dead-letter strategy.
- Queue maximum length/overflow policy nếu broker backlog cần bounded.

**Prefetch không giới hạn kích thước queue trong broker.** Một consumer chậm có thể làm ready messages tăng; prefetch giới hạn in-flight unacked deliveries của consumer theo semantics áp dụng. Nhiều consumers × prefetch quá cao có thể dẫn đến unfair distribution và giữ nhiều deliveries chưa xử lý.

### Test một consumer đang giữ message

```text
Given:
  RabbitMQ Testcontainer, queue/binding thật.
  Consumer A nhận event E1 nhưng bị giữ trước ack bằng latch.
  Consumer prefetch và concurrency được pin trong test.

When:
  Publish E2, E3...

Then:
  Ready/unacked counts phù hợp policy được cấu hình.
  Không có thêm DB workers active vượt bulkhead/Hikari cap.
  Khi A được thả, message được ack hoặc nack đúng policy.
  Khi consumer chết trước ack, redelivery được xử lý idempotently.
```

Đừng gọi `RabbitTemplate.receiveAndConvert` ở **cùng queue** trong lúc production `@RabbitListener` đang consume rồi kỳ vọng test luôn nhận message; hai consumers có thể cạnh tranh. Tạo probe queue riêng/binding riêng hoặc kiểm tra consumer side effects ở database.

### Consumer concurrency vs queue fairness

Tăng consumer count có thể cải thiện throughput nếu tác vụ I/O độc lập, nhưng cũng có thể làm DB connection pool và downstream dependency bão hòa. Test throughput nên đo throughput/latency và connection pressure; test contract chỉ cần chứng minh không vượt giới hạn và xử lý đúng khi bão hòa.

## 24. Spring Batch, scheduler và những tác vụ nền dùng chung pool

Một ứng dụng có thể vừa phục vụ HTTP, vừa chạy `@Scheduled` reconciliation mỗi phút, vừa xử lý Spring Batch và Kafka listeners. Chúng thường cùng dùng PostgreSQL nhưng **không** cùng dùng ThreadPoolTaskExecutor trừ khi được cấu hình.

### Một cấu hình xấu

```text
Hikari max = 8
HTTP requests có thể giữ 8 JDBC connections
Scheduled report dùng 4 workers, cần 4 connections
Kafka listener concurrency = 6, mỗi listener cần 1 connection
Batch step concurrency = 4, mỗi step cần 1 connection

Potential concurrent demand > 8 connections
```

Pool cạn không chứng minh Hikari lỗi; đây là **resource budget bị thiết kế thiếu**. Không bắt buộc tổng max của mọi executor phải nhỏ hơn Hikari max nếu không phải mọi task mượn connection đồng thời, nhưng phải định lượng connection hold times, peak concurrency, ưu tiên và workload isolation.

### Tách ngân sách theo workload

| Workload | Ưu tiên | Giới hạn gợi ý về mặt thiết kế |
| --- | --- | --- |
| HTTP ghi danh | Cao | Giữ connection ngắn, hạn chế contention |
| Kafka consumer projection | Trung bình/cao | Listener concurrency theo partitions và DB budget |
| Scheduled reconciliation | Thấp | Chạy ngoài peak, semaphore/bulkhead |
| CSV export | Thấp | Paging/cursor resource quản lý chặt |
| Long-running partner HTTP calls | Trung bình | HTTP client pool riêng, timeout, circuit breaker |

Đây là các nguyên tắc lựa chọn, không phải số liệu capacity cố định.

### Integration test

1. Start application với scheduler **disabled theo test profile** nếu scheduler không thuộc scope.
2. Cho HTTP request và Kafka listener cùng dùng PostgreSQL Testcontainer thật.
3. Giữ một workload bằng latch; kiểm tra workload khác fail-fast hoặc có reserve capacity đúng hợp đồng.
4. Release, xác minh các business effects và connection count trở lại baseline.
5. Test riêng scheduler và Batch jobs để đảm bảo concurrency limits của chúng được thực thi.

`@Scheduled` chạy trên nhiều application replicas không tự có distributed lock. Cần claim/lease/database lock hoặc scheduler tập trung khi nghiệp vụ yêu cầu một run toàn cluster; Hikari pool limit chỉ giới hạn connections, không ngăn duplicate business processing.

## 25. Timeouts: deadline phải đi xuyên nhiều lớp

Một request có thể chịu nhiều deadlines:

```mermaid
flowchart LR
    C["Client timeout"] --> H["HTTP handler deadline"]
    H --> Q["Executor queue wait"]
    Q --> DBB["JDBC pool acquire timeout"]
    DBB --> SQL["SQL statement/lock timeout"]
    H --> O["Outbound HTTP acquire/connect/read timeout"]
    H --> K["Kafka producer delivery timeout"]
```

### Hợp đồng deadline

Nếu client chỉ sẵn sàng chờ tổng cộng 2 giây nhưng worker có thể xếp hàng 10 giây trước khi mượn DB connection, response có thể đã timeout trước khi backend làm gì. Nếu backend sau đó commit side effect, client retry và có thể tạo duplicate.

Đối với synchronous API, nên có **end-to-end deadline** và các sub-timeouts hợp lý. Đối với asynchronous jobs, trả `202` đúng nghĩa accepted (thường cần durable acceptance) và cung cấp status endpoint/correlation ID, không giả vờ công việc đã hoàn tất trong thời gian HTTP response.

### Bảng timeout

| Timeout | Giá trị được đo | Trạng thái mong đợi |
| --- | --- | --- |
| Executor admission wait | Chờ slot để nhận task | Rejection rõ khi hết budget |
| Executor queue wait | Chờ worker bắt đầu | Pending state hoặc expiry theo contract |
| JDBC pool acquisition | Chờ borrow connection | Resource acquisition failure |
| SQL lock/statement | Thời gian query/lock | DB error/rollback |
| HTTP client connection acquire | Chờ socket outbound | Timeout/retryable client error |
| HTTP response/read | Chờ downstream trả data | Timeout, release resource |
| Kafka delivery | Producer không nhận xác nhận hợp lệ trong budget | Failed future/pending outbox retry |
| Rabbit publisher confirm | Chờ broker confirm | Không mark event published giả |

### Timeout không tự cancel side effect

Khi client timeout, server worker/transaction có thể còn chạy. Khi `Future.get(timeout)` ném `TimeoutException`, future/task không tự dừng nếu caller không cancel và code không hợp tác. Test cần phân biệt **caller ngừng chờ** với **task đã ngừng** và **transaction đã rollback**.

## 26. Resource cleanup ở mọi nhánh: success, error, timeout, cancel

Một test concurrency đúng phải xác nhận hệ thống **trả tài nguyên**, không chỉ có exception mong muốn.

### Với semaphore

```java
if (!permits.tryAcquire()) {
    throw new TooManyConcurrentJobsException();
}

try {
    performWork();
} finally {
    permits.release();
}
```

Nếu `performWork()` ném exception, `finally` vẫn release permit. Không release trước khi công việc hoàn tất, không release khi `tryAcquire()` chưa thành công. Với async callback, permit cần được release ở terminal callback (success/error/cancel) đúng một lần, tránh double release.

### Với JDBC

- `try-with-resources` cho connection, statement, result set khi dùng raw JDBC.
- `JdbcTemplate`/JPA transaction management cho common paths.
- Không giữ `Stream<T>` từ repository vượt quá lifecycle cần thiết.
- Không giữ transaction trong lúc chờ thread khác cũng cần connection từ pool quá nhỏ.
- Sau rollback/exception, query độc lập và borrow mới thành công.

### Với HTTP clients

Đóng response body/stream theo client API. Một `ClientResponse`/input stream chưa được consume/release có thể làm connection pool outbound cạn dù service method đã return.

### Với Reactor

`doFinally(...)` có thể quan sát COMPLETE/ERROR/CANCEL; cleanup resource có thể dùng `usingWhen` hoặc API scoped tương ứng. Không chỉ cleanup ở `doOnComplete`, vì client cancel/error có thể bỏ qua callback này.

### Với executor

Shutdown đúng policy ở cuối test; thả latches trong `finally` trước khi chờ pool termination. Không leave background threads sống làm suite treo. Nếu task đang block ở network, timeout/cancel/interrupt semantics phải được test riêng.

## 27. Quan sát và chẩn đoán: metric nào chứng minh pool đang nghẽn?

### HikariCP

```java
HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

int active = pool.getActiveConnections();
int idle = pool.getIdleConnections();
int total = pool.getTotalConnections();
int waiting = pool.getThreadsAwaitingConnection();
```

Hikari pool MXBean là nguồn quan sát runtime; Spring Boot/Micrometer/Actuator cũng có thể expose metrics pool nếu instrumentation được bật. Các số liệu là snapshot; trong test xác định timing bằng latches để tránh race khi so ngưỡng.

### ThreadPoolTaskExecutor

```java
int active = executor.getActiveCount();
int currentSize = executor.getPoolSize();
int queued = executor.getThreadPoolExecutor().getQueue().size();
int remaining = executor.getThreadPoolExecutor()
    .getQueue().remainingCapacity();
```

Những metrics này chỉ thể hiện **executor cụ thể**, không bao gồm tất cả HTTP workers/Kafka consumer threads. Đừng lấy một `activeCount=0` rồi kết luận toàn hệ không còn background work nếu còn scheduler/broker threads khác.

### Những gì cần theo dõi cùng nhau

| Metric | Phân biệt được | Không chứng minh trực tiếp |
| --- | --- | --- |
| Hikari active/pending | DB pool bị giữ/chờ | Query đúng nghiệp vụ |
| Executor active/queued/rejected | Worker saturation | DB connection đã commit |
| Tomcat busy threads/active connections | HTTP concurrency/socket pressure | Executor background có idle |
| DB `pg_stat_activity`/lock wait | Session đang chờ locks/queries | Business operation đã hoàn tất |
| Kafka group lag | Backlog chưa commit theo group offset | Producer buffer đầy |
| Rabbit ready/unacked | Queue backlog/in-flight deliveries | Event consumer DB đã commit |
| Job oldest pending age | Độ trễ workflow | HTTP API latency |
| JVM threads/heap/GC | Process resource pressure | Tại sao một SQL query lỗi |

**Cần kết hợp tracing/correlation ID**, DB query sau commit và network/broker oracle để kết luận nghiệp vụ. Không dùng `userId`/`jobId` làm labels metrics với cardinality vô hạn; ghi các IDs đó trong logs/traces đã được kiểm soát và mask PII.

## 28. Ma trận integration test cho connection pool và thread pool

Không phải mọi bài test phải khởi động Kafka, RabbitMQ, HTTP server và PostgreSQL cùng lúc. Chọn **phạm vi tối thiểu chứng minh được invariant**.

| # | Tình huống | Scope/fixture | Oracle |
| --- | --- | --- | --- |
| 1 | Executor còn worker | `ThreadPoolTaskExecutor` thật | Task đầu chạy, success |
| 2 | Worker bận, queue còn chỗ | Executor core=max=1, queue=1, latch | Task hai được queued, không chạy sớm |
| 3 | Worker bận, queue đầy | Cùng fixture | Task ba bị `TaskRejectedException` |
| 4 | Worker hoàn tất | Release latch | Task hai chạy; queue depth về 0 |
| 5 | Task lỗi | Worker ném exception | Pool vẫn usable, resource release |
| 6 | CallerRunsPolicy | Executor + caller thread identity | Task quá tải chạy ở caller theo policy, không silent |
| 7 | HTTP mapping | `RANDOM_PORT` + executor thật | 503/`Retry-After` hoặc domain status |
| 8 | HTTP async accepted | HTTP + durable DB | 202 chỉ khi accepted state commit |
| 9 | Hikari pool cạn | PostgreSQL Testcontainer + maxPoolSize=1 | Borrow thứ hai timeout hữu hạn |
| 10 | Hikari phục hồi | Return connection | Borrow/query mới thành công |
| 11 | JDBC connection leak | Error/cancel/query stream | Active connections về baseline |
| 12 | Row-lock contention | Hai PostgreSQL sessions | Lock timeout, rollback/commit đúng |
| 13 | Unique constraint race | Hai concurrent API/service calls | Một active enrollment, outbox đúng |
| 14 | `REQUIRES_NEW` pressure | Outer + inner transactions, pool nhỏ | Acquisition contention được phát hiện |
| 15 | `@Async` không nhìn thấy uncommitted row | Caller transaction + worker | Behavior đúng, test không pass giả |
| 16 | Semaphore bulkhead | 5 calls, 4 permits | Max in-flight <= 4, reject hoặc wait policy |
| 17 | Outbound HTTP pool full | HTTP client + WireMock/controlled latency | Acquire timeout và release |
| 18 | Kafka listener concurrency | Kafka topic partitions + real listener | Assignment và DB pressure theo budget |
| 19 | Rabbit prefetch | Rabbit queue + listener | Ready/unacked theo config, DB effect |
| 20 | Spring Batch parallel step | Batch/DB | Idempotent commits và step status |
| 21 | Scheduler multi-instance | 2 claimers + PostgreSQL | Không double claim/business effects |
| 22 | Cluster resource budget | N contexts/instances | Tổng concurrency theo policy |
| 23 | Recovery after overload | Release tất cả blockers | Worker/connection pool không leak |
| 24 | CI parallel run | Namespaced fixtures | Không chia sẻ mutable state ngoài ý muốn |

### Thứ tự các lớp test hợp lý

1. Unit/component: toán tử concurrency, semaphore, request validation.
2. Integration hẹp: Spring executor thật, Hikari + PostgreSQL, HTTP client pool.
3. Integration full: Controller → service → PostgreSQL/worker, một số job/broker examples.
4. Reliability/load riêng: nhiều instances, fault injection, soak và performance.

Nếu chỉ kiểm tra SQL transaction, không mock PostgreSQL. Nếu chỉ kiểm tra HTTP mapping và không cần DB, có thể mock service; nhưng không được ghi kết luận “đã kiểm tra Hikari pool”.

## 29. Anti-pattern: vì sao test xanh nhưng production vẫn nghẽn?

| Anti-pattern | Vì sao tạo kết luận sai? | Thay bằng |
| --- | --- | --- |
| `Thread.sleep(1000)` trước khi đọc `activeCount` | Worker có thể đã kết thúc hoặc chưa chạy | Latch/barrier + deadline |
| Dùng `Executors.newCachedThreadPool()` cho mọi workload | Thread count có thể tăng rất lớn | Bounded executor/bulkhead |
| Thread pool `max=100` nhưng queue capacity cực lớn | Queue đầy chậm nên hiếm mở workers ngoài core | Chọn queue/sizing theo latency budget |
| Tăng Hikari max để “chữa” mọi timeout | Tăng DB sessions/lock contention | Đo connection hold time/SQL locks |
| Không đặt pool acquisition timeout | Request chờ lâu, làm cascade | Timeout hữu hạn, recovery oracle |
| Coi thread count bằng DB concurrent queries | Threads có thể chờ pool/network | Hikari metrics và DB sessions |
| Coi `@Transactional` luôn mượn connection ngay | Acquisition có thể lazy | Đo borrow/SQL boundary |
| Gọi `@Async` method bằng `this.method()` | Có thể bỏ qua Spring proxy | Gọi qua bean thực, assert thread context |
| Tin transaction test JUnit truyền sang worker | Transactions thường gắn với thread | Seed committed fixture và query độc lập |
| Dùng H2 cho PostgreSQL row-lock/`SKIP LOCKED` | Dialect/locks khác | PostgreSQL Testcontainers |
| Test một request và suy ra race đã được loại bỏ | Không có contention | Hai clients/transactions có barrier |
| Dựa vào `exists()` trước `insert()` | TOCTOU race | DB unique constraint/upsert |
| Chỉ kiểm tra status 503 | Có thể đã ghi accepted row | Query side effects theo requestId |
| Khởi tạo quá nhiều consumers mà topic ít partitions | Consumers rảnh, không tăng throughput | Kiểm tra assignment + partition count |
| Tin Rabbit prefetch là max broker queue length | Prefetch chỉ điều tiết unacked deliveries | Broker queue policy + metrics |
| Đặt semaphore per-instance, quảng cáo global limit | N replicas nhân limit | Shared admission/distributed lock |
| Bỏ qua Future completion/error | Task accepted không đồng nghĩa thành công | Await terminal state / DB commit |
| Không đóng `ResultSet`/response body | Leak connection JDBC/HTTP | try-with-resources và cleanup test |
| Cleanup chỉ trong happy path | Leak permit khi exception/cancel | `finally`/`doFinally` |
| Dùng `@DirtiesContext` để xóa mọi trạng thái | Chậm, không xóa broker/DB fixture | Cleanup theo resource ownership |
| Testcontainers class-scoped, cached context trỏ vào container đã dừng | Connection refused ở class sau | Đồng bộ container/context lifecycle |
| Dùng global `TRUNCATE` trong tests song song | Xóa dữ liệu fixture test khác | UUID/source IDs riêng hoặc schema riêng |
| Dùng JUnit preemptive timeout bất cẩn | Chuyển thread, phá test transaction | Await/future deadline, teardown |
| Assert throughput p99 tuyệt đối trên CI chia sẻ | CPU/scheduler biến động | Tách load benchmark, contract tests |
| Quá ít diagnostics | Không phân biệt queue wait với SQL lock | Metrics, correlation IDs, pg_stat_activity |

## 30. Quy trình chẩn đoán sự cố tài nguyên

```mermaid
flowchart TD
    A["Request chậm hoặc timeout"] --> B{"Queue executor đang tăng?"}
    B -->|Có| C["Xem core/max/queue, active,<br/>rejection và blocking task"]
    B -->|Không| D{"Hikari awaiting connection > 0?"}
    C --> D
    D -->|Có| E["Connection hold time,<br/>transaction boundaries, leaks"]
    D -->|Không| F{"DB lock wait / query slow?"}
    E --> F
    F -->|Có| G["PostgreSQL locks, execution plan,<br/>SQL/transaction timeout"]
    F -->|Không| H{"Outbound dependency chậm?"}
    H -->|Có| I["HTTP pool/connect/read,<br/>broker ack, circuit breaker"]
    H -->|Không| J{"HTTP connector/Event-loop pressure?"}
    J -->|Có| K["Tomcat busy threads, sockets,<br/>Netty blocking / backpressure"]
    J -->|Không| L["Kiểm tra clock, fixture,<br/>log correlation và test timing"]
```

### Triệu chứng cụ thể

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Hikari active=max, idle=0, waiting tăng | Connections giữ lâu hoặc leak | Borrow duration, transaction stacks |
| Hikari active thấp nhưng requests chậm | SQL/query/HTTP connector/worker queue hoặc CPU | Executor queue, traces |
| PostgreSQL `lock_timeout` nhưng Hikari còn idle | Row lock contention | `pg_stat_activity`/locks |
| Executor queue tăng, active thấp | Core nhỏ, queue rộng, scheduling policy | core/max/queue/thread dumps |
| Executor bị reject dù DB rảnh | Thread limit/queue capacity ở application | Rejection handler và active tasks |
| Tests race đôi khi không tái hiện lỗi | Latch không giữ đúng điểm tranh chấp | Barrier tại read/insert/commit boundary |
| `@Async` không tìm thấy fixture mới | Test/caller chưa commit | Thread/transaction boundary |
| Restart worker, DB còn PENDING nhưng không chạy | Claim/lease/scheduler lỗi | Work state và ownership |
| Kafka lag tăng nhưng DB ít active | Consumer không assigned/paused hoặc app lỗi | Group assignments, listener logs |
| Rabbit queue tăng, consumers idle | Listener chưa subscribe/routing sai | Queue/binding/startup |
| Connection vẫn active sau test error | Response/stream/transaction chưa close | Resource owner lifecycle |
| Một service instance vượt remote global quota | Per-instance limit không phải global | Replica count/quota |

### Chẩn đoán theo event ID và transaction

Gắn một `requestId` hoặc `correlationId` từ HTTP đến task, SQL audit/outbox và broker headers. Trong logs, ghi thời điểm request accepted, task queued/started, connection acquired/released, transaction committed và message acknowledged nếu nằm trong contract. Không log credentials, tokens, full SQL bind parameters có dữ liệu nhạy cảm hoặc entire customer payload.

## 31. Bài thực hành: giao dịch ghi danh dưới 20 requests đồng thời

### Bối cảnh

Service ghi danh có endpoint `POST /api/courses/{courseId}/enrollments`. PostgreSQL lưu enrollments với unique user–course key; outbox phát sự kiện `EnrollmentCreated` cho Kafka. Một job đối soát theo lịch cũng đọc cùng bảng.

Thiết kế giả định:

- HTTP server dùng Spring MVC, embedded servlet container.
- HikariCP max 4 connections **trong test profile**.
- Executor riêng `enrollmentExecutor` core=2, max=3, queue=2.
- Chỉ khi admission thành công/transaction commit, HTTP mới được báo trạng thái chấp nhận theo API contract.
- Outbox publisher chạy riêng, không gửi Kafka trước commit.
- Các requests trùng user/course được idempotent/409 theo policy.

### Nhiệm vụ

1. Dùng PostgreSQL Testcontainers và migrations ứng dụng.
2. Viết test JUnit executor `core=max=1, queue=1` để chắc chắn bắt rejection.
3. Viết test giữ một connection trong Hikari max=1 rồi chứng minh borrow timeout và phục hồi.
4. Viết test HTTP `RANDOM_PORT` gửi nhiều concurrent requests đến cùng business key.
5. Kiểm tra DB chỉ còn một active enrollment và outbox không nhân đôi.
6. Thử một transaction giữ row lock; request thứ hai phải chờ/fail theo deadline và rollback đúng.
7. Viết test `@Async` consumer thấy fixture chỉ sau commit, không dựa vào test-managed transaction.
8. Gây lỗi trong task và chứng minh semaphore/connection được release.
9. Đưa Kafka listener vào với topic partition count phù hợp, kiểm tra DB connection pressure.
10. Chạy hai scheduler/claimers cùng nguồn dữ liệu để kiểm tra duplicate job claim.
11. Chạy test song song với hai import IDs, không dùng `TRUNCATE` toàn bảng.
12. Theo dõi Hikari/Executor active, pending, rejected và cleanup sau mỗi test.

### Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `rejectsExecutorWorkAtCapacity` | Một worker bị giữ và queue đầy | Submit task nữa | Rejected rõ, task không chạy |
| `recoversJdbcPoolAfterTimeout` | Pool size 1, connection bị giữ | Borrow thêm | Timeout hữu hạn, sau release query thành công |
| `doesNotDoubleEnroll` | Cùng user/course | Hai POST đồng thời | Một row committed, status theo contract |
| `rollsBackSecondTransactionOnLockTimeout` | Session A giữ lock | B update row | B timeout/rollback, A commit tùy policy |
| `doesNotSeeUncommittedSubmission` | Caller transaction chưa commit | Async worker query | Behavior đúng isolation, không pass giả |
| `limitsRemoteCalls` | Bốn permits đã giữ | Gọi lần thứ năm | Typed reject hoặc bounded wait |
| `cleansResourcesOnFailure` | Worker lỗi bên trong | Retry work khác | Permits/pool không leak |
| `keepsBatchDistinctFromHttpBudget` | Report job đang chạy | HTTP request đến | Capacity/reservation policy đúng |
| `consumerLoadRespectsDbBudget` | Kafka/Rabbit events và Hikari nhỏ | Consumers xử lý | Không vượt in-flight contract |
| `contextDoesNotReuseStoppedContainer` | Two test classes | Context startup/teardown | Không trỏ datasource tới container đã dừng |

### Kịch bản phát hiện lỗi

Trong một nhánh thực hành, cố ý lần lượt:

- Đổi queue capacity từ 1 thành một queue rất lớn.
- Thêm `@Transactional` quanh cả method JUnit rồi assert SQL bằng cùng `EntityManager`.
- Gọi `@Async` qua `this`, làm method chạy đồng bộ.
- Bỏ `Connection.close()` trong một error path.
- Bỏ `finally` release semaphore.
- Đổi `REQUIRED` thành `REQUIRES_NEW` khi Hikari pool chỉ có một connection.
- Tăng `@KafkaListener(concurrency=20)` với topic 2 partitions và bỏ giới hạn DB calls.
- Xóa unique constraint trên user–course.
- Dùng shared global fixture IDs giữa hai tests song song.
- Xem `HTTP 202` là bằng chứng DB transaction đã commit.

Mỗi mutation cần khiến một test **thất bại tại invariant liên quan**, không phải chỉ timeout vì fixture không được cleanup. Khôi phục code sau khi thực hành.

## 32. Câu hỏi tự đánh giá

1. Vì sao tăng HTTP threads không tự tăng database throughput?
2. Thread pool và JDBC connection pool khác nhau về đơn vị resource thế nào?
3. `maximumPoolSize` và `minimumIdle` của Hikari khác nhau ra sao?
4. `connectionTimeout` khác SQL `lock_timeout` ở ranh giới nào?
5. Vì sao `Connection.close()` không nhất thiết đóng socket vật lý?
6. Khi nào `@Transactional` bắt đầu mượn JDBC connection?
7. Gọi HTTP partner bên trong transaction có thể làm pool nghẽn như thế nào?
8. `REQUIRES_NEW` có thể khiến pool cạn dù `REQUIRED` vẫn chạy được tại sao?
9. Một queue rất lớn ảnh hưởng việc tăng worker từ core tới maximum thế nào?
10. `AbortPolicy` và `CallerRunsPolicy` khác nhau khi server đầy ra sao?
11. Vì sao virtual threads không loại bỏ giới hạn Hikari/database?
12. `@Async` có tự mang transaction của caller sang worker không?
13. Tại sao `this.asyncMethod()` có thể không chạy trên executor?
14. Test `@Transactional` của JUnit có thể làm worker không thấy fixture như thế nào?
15. MockMvc và `RANDOM_PORT` khác nhau về thread/HTTP boundary ra sao?
16. Vì sao `Mono` không làm blocking JDBC biến thành non-blocking I/O?
17. Khi nào semaphore bulkhead hữu ích hơn chỉ tăng thread pool?
18. Semaphore trong mỗi replica có giới hạn tổng cluster concurrency không?
19. Vì sao dùng `Thread.sleep` để tạo saturation dễ flaky?
20. Làm thế nào test Hikari max=1 mà không cần mock datasource?
21. Row lock contention khác pool starvation ở đâu?
22. Unique constraint cần thiết thế nào với check-then-insert race?
23. Vì sao optimistic locking cần transaction/persistence context độc lập trong test?
24. Kafka consumer concurrency=8 nhưng topic chỉ 3 partitions nghĩa là gì?
25. RabbitMQ prefetch có giới hạn số messages tồn trong queue không?
26. Hai HTTP requests nhận 202 có chứng minh cả hai DB writes đã commit không?
27. Làm sao chứng minh permit/connection được trả sau exception?
28. Vì sao thread-local MDC/security context cần xử lý khi dispatch worker?
29. Cần quan sát metrics nào để phân biệt executor queue và Hikari pool đang nghẽn?
30. Đâu là oracle mạnh nhất cho việc enrollment hoàn tất dưới concurrent requests?

## 33. ThreadLocal, SecurityContext, MDC và nguồn rò rỉ khó quan sát

Một thread pool **tái sử dụng threads** cho nhiều tasks. Nếu ứng dụng lưu dữ liệu request trong `ThreadLocal`, MDC logging context, security context hoặc tenant context mà không cleanup đúng, task sau có thể nhìn thấy dữ liệu từ task trước.

### Một ví dụ nguy hiểm

```java
static final ThreadLocal<UUID> CURRENT_TENANT =
    new ThreadLocal<>();

void runJob(UUID tenantId) {
    CURRENT_TENANT.set(tenantId);
    processJob();
    // Thiếu CURRENT_TENANT.remove() nếu processJob ném exception.
}
```

Nếu worker thread được tái sử dụng sau exception, tenant context có thể còn từ job trước, gây lỗi isolation hoặc thậm chí rò dữ liệu xuyên tenant.

### Cleanup đúng ở biên sở hữu

```java
void runJob(UUID tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        processJob();
    } finally {
        CURRENT_TENANT.remove();
    }
}
```

Đối với Spring Security, cần dùng mechanism propagation/clearing của security context phù hợp (ví dụ delegated security-context executor khi thật sự cần) thay vì tự sao chép thread-local bằng tay. Với MDC, `TaskDecorator` có thể capture/copy/restore logging context theo task boundaries; phải cleanup khi task kết thúc và khi exception.

### Test tái sử dụng chính một thread

1. Cấu hình executor `core=max=1`.
2. Task A set tenant context, cố ý ném exception.
3. Task B được submit **vào cùng executor**, không set tenant.
4. Trong task B, assert tenant context trống/đúng tenant B theo contract.
5. Assert context của main test thread không bị làm bẩn.

Một executor có hai threads không đảm bảo B chạy trên thread của A, nên lỗi có thể bị bỏ sót. Với một worker, thread reuse được kiểm tra rõ hơn. Tuy nhiên, cần đợi task A terminal và tránh shutdown executor giữa A và B.

### Không propagating transaction context một cách tùy tiện

Transaction của Spring gắn với thread/resource lifecycle. Không nên cố đem `TransactionSynchronizationManager` từ HTTP thread sang worker thread qua TaskDecorator để “dùng chung connection”; điều đó có thể phá concurrency safety và transaction ownership. Nếu worker cần dữ liệu đã commit, dùng transaction mới hoặc event/outbox sau commit theo thiết kế.

## 34. Thiết kế test có thể chạy song song mà không phá tài nguyên nhau

### 34.1. Isolation matrix

| Resource | Cách cô lập | Dọn khi nào? |
| --- | --- | --- |
| PostgreSQL rows | Unique `userId`/`courseId`/`requestId` | Sau test, theo IDs hoặc schema riêng |
| PostgreSQL schema | Schema/database theo class/suite nếu cần | Sau khi consumers đã dừng |
| Hikari datasource | Một Spring context/container được kiểm soát | Khi context close, không tắt trong test khác |
| Spring executor | Bean theo context hoặc executor test-local | Khi không còn tasks, release latches rồi shutdown |
| Kafka topic/group | Tên riêng test class, event ID riêng | Sau khi listeners stop; xóa có đợi metadata |
| RabbitMQ queue/binding | Namespace riêng, không purge queue chung | Theo ownership khi container còn sống |
| HTTP client pool | Client scoped to class/application context | Đóng client/response sau test |
| `ThreadLocal`/MDC | Clear trong `finally`/decorator | Sau mỗi task |
| Scheduler/Batch job | Disable ngoài scope, identifying parameters riêng | Dừng scheduler, không xóa metadata giữa restart |

### 34.2. Spring TestContext cache và container lifecycle

Spring TestContext có thể reuse `ApplicationContext` giữa các test classes có cấu hình giống nhau. JUnit Testcontainers extension có thể dừng `@Container static` khi class kết thúc. Nếu cached context còn giữ `HikariDataSource` hoặc Kafka consumer trỏ vào container đã dừng, class sau có thể báo `Connection refused` dù logic test không sai.

Chọn một trong các chiến lược có chủ đích:

- Container có vòng đời đủ dài cho các contexts được reuse.
- Tách context khi endpoint của container khác nhau.
- Dùng `@DirtiesContext` ở đúng boundary cần đóng context khi container dừng.

Không dùng `@DirtiesContext` để thay thế transaction cleanup hoặc resource naming. Context có thể đóng rồi tạo lại nhưng broker queue/topic hoặc PostgreSQL schema bên ngoài vẫn còn dữ liệu nếu container được chia sẻ.

### 34.3. Preflight trong test

Trước khi ép pool cạn:

1. Đảm bảo context đã startup, migrations hoàn tất.
2. Disable scheduler/listener không thuộc scope để tránh tranh datasource.
3. Đặt capacity và timeout bằng test properties, xác nhận actual config.
4. Seed fixture ở transaction **đã commit**.
5. Khởi tạo latches và event IDs riêng.
6. Chỉ bắt đầu assertions khi holder worker đã báo readiness.

### 34.4. Teardown tránh làm suite treo

Trong `finally`, release mọi latch trước, sau đó đợi futures với deadline, rồi shutdown executors/clients; đọc metrics sau khi workers đã terminal. Tránh thứ tự ngược lại (shutdown chờ worker, worker vẫn đợi latch chỉ main test nắm), vì có thể gây self-deadlock của test fixture.

Nếu test bị interrupt, nên restore interrupt flag khi đúng ngữ cảnh và không nuốt exception khiến CI báo test thành công. Tạo báo cáo rõ khi deadline bị vượt.

## 35. Checklist review kiểm thử connection pool, thread pool và giới hạn đồng thời

- [ ] Xác định ranh giới: HTTP thread, executor, JDBC pool, DB locks, HTTP client và broker.
- [ ] Đã phân biệt concurrency, parallelism, throughput và latency.
- [ ] Có resource budget cho mỗi application instance và toàn cluster.
- [ ] Hikari `maximumPoolSize`, `minimumIdle`, `connectionTimeout` được cấu hình/test đúng.
- [ ] Kiểm tra runtime datasource thực sự là Hikari nếu dùng Hikari metrics.
- [ ] Test có oracle connection active/pending và khả năng borrow/query sau recovery.
- [ ] Raw JDBC connections, streams, statements, response bodies được đóng đúng lifecycle.
- [ ] Không giữ transaction vô tình trong khi chờ HTTP/worker/lock dài.
- [ ] Có test `REQUIRES_NEW` và nested/outer transaction nếu dùng và pool có nguy cơ cạn.
- [ ] JDBC connection timeout được phân biệt với SQL lock/statement timeout.
- [ ] PostgreSQL Testcontainers chạy migration, constraint và transaction thật khi cần.
- [ ] Test race dùng hai independent transactions/clients và barrier có deadline.
- [ ] Không chỉ check `exists()` trước insert; database unique/idempotency bảo vệ concurrent writes.
- [ ] JPA first-level persistence context không che committed DB state.
- [ ] Test-managed `@Transactional` không bị nhầm là HTTP/worker transaction.
- [ ] Executor core/max/queue capacity hữu hạn, phù hợp workload.
- [ ] Rejection policy được xác định, không silent drop business-critical tasks.
- [ ] Test executor saturation dùng latch thay vì `Thread.sleep`.
- [ ] Assert rejected task không tạo business side effect và recovery nhận task tiếp theo.
- [ ] `@Async` được gọi qua Spring proxy; exception submission và execution đều có oracle.
- [ ] Async worker không giả định nhìn thấy fixture/chưa commit của caller transaction.
- [ ] Không block Reactor event-loop bằng JDBC/CPU dài.
- [ ] Virtual threads không được xem là cách bỏ qua DB/downstream capacity.
- [ ] HTTP `RANDOM_PORT` được dùng khi cần kiểm tra servlet connector/real threads.
- [ ] Outbound HTTP client pool, response close và timeout có test khi nằm trong scope.
- [ ] Bulkhead/semaphore release cả success, error và cancel.
- [ ] Không dùng semaphore per-instance để tuyên bố giới hạn toàn cluster.
- [ ] Kafka listener concurrency được cân đối với partitions và DB pool.
- [ ] RabbitMQ consumer count/prefetch được tách khỏi queue max-length.
- [ ] Spring Batch/scheduler background concurrency được quản lý độc lập với HTTP.
- [ ] Có timeout budget cho queue wait, DB borrow, SQL, remote calls và producer ack.
- [ ] `Future.get(timeout)` không bị nhầm là task tự động cancel/rollback.
- [ ] ThreadLocal/MDC/SecurityContext được cleanup giữa các tasks trên thread tái sử dụng.
- [ ] Resource IDs, PostgreSQL fixtures, topic/group/queue namespace cô lập khi CI chạy parallel.
- [ ] Spring TestContext cache và Testcontainers lifecycle không gây stale connections.
- [ ] Mọi latches/futures/executors được release/close trong `finally` và có deadline.
- [ ] Metrics cho Hikari active/pending, executor active/queue/reject, DB lock wait có thể quan sát.
- [ ] CI có test discovery, count, logs/diagnostics đã mask secrets và không dựa vào benchmark tuyệt đối của runner chia sẻ.

## 36. Tổng kết

**Connection pool, thread pool và giới hạn đồng thời là các ngân sách tài nguyên độc lập nhưng ảnh hưởng lẫn nhau.** Một request nhanh ở unit test có thể chậm khi nhiều clients cùng mượn Hikari connections, khi `REQUIRES_NEW` cần thêm connections, khi tasks xếp hàng trước executor, hoặc khi SQL bị khóa bởi transaction khác. Tăng một giới hạn thường chỉ chuyển nút thắt sang một giới hạn khác.

Trong integration test, hãy dùng **PostgreSQL Testcontainers** để quan sát JDBC borrow/commit/lock thật, **Spring TestContext** để chạy đúng beans/proxies và hiểu transaction theo thread, **JUnit CountDownLatch/Phaser/Awaitility** để tạo contention có thể lặp lại, và **HTTP server/broker thật** khi giới hạn của chúng thuộc hợp đồng. Assert cả phản hồi, trạng thái queue/pool, committed database rows, task termination và resource cleanup. Đặc biệt, sau khi thả workload bị giữ, hệ thống phải nhận và xử lý được công việc mới.

Giới hạn concurrency đáng tin không chỉ có nghĩa “tối đa N threads”; nó bao gồm **ai được phép sử dụng tài nguyên, công việc nào bị từ chối/đợi, side effects nào đã commit và tài nguyên nào được giải phóng**. Thiết kế kiểm thử theo các bất biến đó sẽ giúp bắt lỗi starvation, race, timeout, deadlock, duplicate effects và leaks trước khi chúng xuất hiện trong CI hoặc production.
