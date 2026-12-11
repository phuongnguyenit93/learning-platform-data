# Cleanup sau khi test bị timeout hoặc bị hủy

Một test có thể bị timeout khi chờ API, database, message consumer hoặc giao diện; cũng có thể bị hủy vì người dùng dừng job, CI hết thời gian, worker nhận tín hiệu shutdown hoặc một test khác yêu cầu dừng. Khi đó, việc đánh dấu test là failed chưa đủ. Test có thể đã tạo database, mở browser, khởi chạy process, giữ port, thuê tài khoản, ghi message hoặc để lại giao dịch chưa hoàn tất. Nếu những tài nguyên này không được thu hồi đúng cách, test run sau có thể đọc state cũ, tranh chấp tài nguyên hoặc tiếp tục tạo side effect ngoài dự kiến.

**Cleanup sau timeout hoặc cancellation** là quy trình đưa tài nguyên do test sở hữu về trạng thái an toàn sau khi công việc bị dừng, đồng thời giữ lại đủ bằng chứng để phân tích nguyên nhân. Cleanup cần có timeout riêng, có thể chạy lặp lại an toàn và có phương án xử lý khi chính worker không còn sống để thực hiện teardown.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, cleanup là một phần của vòng đời test run: dừng công việc mới, truyền tín hiệu hủy, chờ worker ngừng thay đổi state, thu bằng chứng, giải phóng tài nguyên theo ownership và xác minh trạng thái cuối. Cần phân biệt test đã dừng, process đã dừng và side effect bên ngoài đã được xử lý; ba việc này không phải lúc nào cũng xảy ra cùng lúc.

## 1. Timeout và cancellation có thể để lại những gì?

Giả sử một test tạo đơn hàng, khởi chạy worker gửi thông báo và chờ trạng thái đơn chuyển sang `CONFIRMED`. Test timeout trước khi nhận được kết quả. Tại thời điểm đó:

- HTTP request có thể đã tới server và server có thể đã commit đơn hàng.
- Message `OrderPlaced` có thể đã được publish nhưng consumer chưa xử lý.
- Consumer có thể đang gọi dịch vụ tồn kho hoặc email.
- Database transaction của test có thể còn mở hoặc connection vẫn được giữ trong pool.
- Browser vẫn mở và giữ session đăng nhập.
- Mock server, container hoặc process con vẫn đang chạy.
- File tải xuống, screenshot tạm hoặc log chưa được flush.
- Account lease, distributed lock hoặc port vẫn được giữ.

Nếu chỉ kết thúc test method mà không dừng các hoạt động này, chúng có thể tiếp tục sau khi test đã được báo timeout. Test retry có thể tạo đơn thứ hai trong khi đơn đầu vẫn được xử lý; cleanup của attempt mới có thể xóa dữ liệu mà attempt cũ vẫn đang dùng.

Các tài nguyên thường cần cleanup gồm:

| Nhóm tài nguyên | Ví dụ state còn sót |
|---|---|
| Process và thread | Executor, background worker, server, process con chưa dừng |
| Network | Listening socket, HTTP request đang chạy, WebSocket, port mapping |
| Database | Transaction chưa commit, connection pool, schema/database và test record |
| Message | Message đang in-flight, consumer group, offset, retry queue hoặc DLQ |
| Browser | Browser context, cookie, session, download và trace đang ghi |
| Identity | Account lease, token, refresh session, MFA/session state |
| Filesystem | Temp directory, file chưa hoàn chỉnh, lock file và artifact |
| Infrastructure | Container, namespace, test deployment, volume và cloud resource |
| Coordination | Distributed lock, semaphore, lease hoặc slot trong resource pool |

## 2. Phân biệt các cách test kết thúc

Không phải mọi trường hợp kết thúc đều cho phép cùng một cleanup path.

| Trường hợp | Điều gì xảy ra | Khả năng cleanup trong process |
|---|---|---|
| Assertion/test failure | Test kết thúc do expected và actual khác nhau hoặc exception | Thường có thể chạy teardown/lifecycle hook |
| Operation timeout | Một request hoặc thao tác vượt thời hạn | Có thể hủy thao tác và tiếp tục cleanup nếu timeout được xử lý trong test process |
| Test timeout | Framework kết thúc test sau thời hạn cấu hình | Phụ thuộc framework, thread mode và việc code có phản hồi interruption hay không |
| Explicit cancellation | Người điều phối hoặc test gọi cancel | Có thể cleanup nếu cancellation được truyền tới các tác vụ con |
| Worker shutdown | CI gửi tín hiệu dừng hoặc worker đóng | Chỉ có thời gian cleanup trong shutdown grace period |
| Process kill/crash | Process bị terminate cưỡng bức, crash hoặc máy mất điện | `finally`, teardown và shutdown hook có thể không chạy; cần cleanup bên ngoài |

**Timeout không đồng nghĩa với việc mọi hoạt động đã dừng.** Một Future có trạng thái cancelled không chứng minh code đang chạy bên trong đã ngừng; một HTTP client đã ngừng chờ không chứng minh server chưa xử lý request; một test method kết thúc không chứng minh process con đã thoát.

Vì vậy, quy trình phải có hai lớp: cleanup chủ động trong worker khi còn sống và reconciliation/cleanup bên ngoài để thu hồi tài nguyên còn sót khi worker biến mất.

## 3. Các mục tiêu của cleanup

Một quy trình cleanup tốt cần đạt các mục tiêu sau:

1. **Ngăn phát sinh thêm công việc:** không nhận thêm test, message hoặc request mới cho scope đã bị hủy.
2. **Dừng hoạt động đang chạy:** gửi cancellation tới thread, process, browser, consumer và request do test sở hữu.
3. **Chờ có giới hạn:** cho hoạt động thời gian kết thúc an toàn nhưng không để cleanup treo vô hạn.
4. **Giữ bằng chứng:** lưu log, trace, screenshot, resource ID và trạng thái cuối trước khi xóa tài nguyên cần điều tra.
5. **Giải phóng theo ownership:** chỉ đóng, reset hoặc xóa resource mà run/worker sở hữu.
6. **Bảo vệ dữ liệu:** rollback transaction chưa commit nếu phù hợp; không giả định side effect đã commit có thể hoàn tác.
7. **Có thể chạy lại:** thao tác cleanup lặp lại không gây hỏng thêm hoặc xóa nhầm resource.
8. **Báo cáo rõ:** phân biệt test failure, timeout, cancellation và cleanup failure.
9. **Có phương án dự phòng:** janitor hoặc CI provisioner xử lý resource mồ côi khi worker không thể tự cleanup.

Cleanup không phải là xóa mọi thứ. Có tài nguyên cần giữ lại để phân tích; có side effect cần bù trừ bằng một nghiệp vụ khác; có message cần giữ trong DLQ; có account cần cách ly để điều tra. Quyết định phải theo resource type và chính sách của hệ thống.

## 4. Thứ tự xử lý khi test bị timeout hoặc hủy

Một trình tự tổng quát có thể áp dụng cho nhiều framework:

1. **Đánh dấu scope đang hủy:** ghi run ID, test ID, worker ID, attempt và lý do.
2. **Ngừng cấp việc mới:** ngừng schedule test, producer, retry hoặc message mới trong scope đó.
3. **Truyền cancellation:** interrupt/cancel task, hủy request, dispose subscription hoặc yêu cầu process con dừng.
4. **Chờ quiescence có giới hạn:** xác minh worker không còn thực hiện thao tác có thể thay đổi dữ liệu.
5. **Thu bằng chứng:** lưu log, trace, screenshot, trạng thái DB, message metadata và resource manifest.
6. **Cleanup theo thứ tự phụ thuộc:** dừng consumer/server, đóng client/connection, rollback phần chưa commit, reset hoặc xóa dữ liệu riêng.
7. **Release lease và lock:** chỉ trả tài nguyên sau khi trạng thái đã được reset hoặc đã được đánh dấu cần cách ly.
8. **Xác minh:** kiểm tra process đã dừng, connection đã đóng, resource đã được release hoặc cleanup pending đã được ghi nhận.
9. **Báo cáo:** giữ nguyên nguyên nhân timeout/cancel và đính kèm lỗi cleanup nếu có.

```mermaid
flowchart TD
    A[Test timeout hoặc cancellation] --> B[Đánh dấu run/worker/attempt]
    B --> C[Ngừng nhận việc mới]
    C --> D[Truyền tín hiệu hủy tới task và process con]
    D --> E[Chờ dừng trong grace period]
    E --> F[Thu log, trace và trạng thái cuối]
    F --> G[Cleanup tài nguyên theo ownership]
    G --> H{Đã xác minh release?}
    H -->|Có| I[Ghi cleanup complete]
    H -->|Không| J[Đánh dấu cleanup pending]
    J --> K[Janitor/provisioner xử lý sau]
    I --> L[Báo cáo test và cleanup result]
    K --> L
```

Thứ tự cụ thể có thể thay đổi theo kiến trúc. Ví dụ, cần dừng producer trước khi drain queue; cần dừng process đang ghi database trước khi drop schema; cần lưu screenshot trước khi đóng browser. Hãy mô tả dependency giữa các tài nguyên thay vì dùng một lệnh cleanup tổng quát.

## 5. Phân biệt timeout của thao tác, test và CI job

Timeout cần được phân cấp. Nếu test timeout bằng đúng thời hạn CI job, runner có thể bị kill trước khi teardown và upload artifact hoàn tất.

| Timeout | Phạm vi | Ví dụ |
|---|---|---|
| Operation timeout | Một HTTP request, query hoặc thao tác browser | Chờ API tối đa theo client policy |
| Wait/assertion timeout | Chờ một trạng thái cụ thể | Chờ UI hiển thị trạng thái cuối |
| Test timeout | Tổng thời gian của một test case | Giới hạn test method và fixture theo framework |
| Worker/job timeout | Một process hoặc CI job | Giới hạn thời gian chạy của shard/job |
| Pipeline timeout | Toàn bộ pipeline | Giới hạn tổng thời gian trước khi hệ thống hủy run |
| Cleanup grace period | Phần thời gian dành riêng cho teardown | Dừng process, thu artifact và release resource |

Nên dành một khoảng thời gian cleanup riêng trong ngân sách job. Ví dụ, nếu test execution có deadline 8 phút, job không nên bị hard-kill đúng phút thứ 8; cần thêm thời gian cho cancellation, cleanup và upload report theo giới hạn của nền tảng CI.

Biểu thức lập ngân sách:

```text
job deadline >= execution deadline
               + cancellation grace
               + cleanup budget
               + artifact/report upload margin
```

Các con số phải căn cứ vào SLO, kích thước suite và thời gian thực tế của môi trường. Không đặt timeout lớn tùy tiện; đo thời gian setup, execution, cancellation, cleanup và upload để điều chỉnh.

## 6. Dùng deadline đơn điệu cho thời lượng cleanup

Khi tính thời gian còn lại cho cleanup, không nên dựa vào wall clock có thể bị chỉnh bởi NTP hoặc thao tác quản trị. Trong Java, dùng `System.nanoTime()` để đo elapsed time trong cùng process.

```java
long cleanupStarted = System.nanoTime();
long cleanupBudgetNanos = Duration.ofSeconds(20).toNanos();

long elapsed = System.nanoTime() - cleanupStarted;
long remaining = cleanupBudgetNanos - elapsed;
if (remaining > 0) {
    // Chuyển remaining thành timeout cho bước cleanup kế tiếp.
}
```

Ví dụ này minh họa cách tính ngân sách thời lượng; `nanoTime()` không phải timestamp để ghi log hoặc so sánh giữa máy. Với nhiều bước cleanup, dùng chung một deadline tổng để tránh mỗi bước tự chờ tối đa 20 giây rồi tổng teardown kéo dài không giới hạn.

Nếu cleanup có nhiều resource độc lập, có thể chạy một số bước song song trong ngân sách chung, nhưng phải giữ thứ tự với resource phụ thuộc nhau. Ví dụ, không drop database trong khi worker vẫn có thể ghi vào database đó.

## 7. Cancellation phải được truyền tới tác vụ con

Một test có thể khởi tạo nhiều hoạt động: HTTP request, executor task, browser action, message consumer và process ngoài. Khi test bị hủy, các hoạt động con cần nhận cancellation tương ứng.

Các cơ chế thường gặp:

- Java thread: dùng interruption và yêu cầu code dừng hợp tác.
- `Future`: gọi `cancel(true)` để yêu cầu interrupt thread đang thực thi nếu executor hỗ trợ.
- `ExecutorService`: ngừng nhận task mới, chờ hoàn tất có giới hạn, sau đó yêu cầu dừng các task còn lại.
- HTTP client: gọi API cancel/abort request của client; interruption của caller không phải lúc nào cũng hủy request ở transport.
- Reactive stream: dispose/cancel subscription để ngừng phát và nhận tín hiệu.
- Browser automation: đóng page/context hoặc gọi API cancellation của framework.
- Process con: gửi tín hiệu graceful shutdown, chờ, rồi mới terminate cưỡng bức nếu cần.
- Message consumer: ngừng poll/subscribe, xử lý in-flight message theo semantics và dừng consumer.

Không phải API `cancel()` nào cũng bảo đảm side effect bên ngoài đã dừng. Cancellation thường là yêu cầu hợp tác. Cần có timeout cho bước chờ dừng và kiểm tra trạng thái tài nguyên sau đó.

## 8. Java interruption và giới hạn của `Future.cancel(true)`

Trong Java, `Future.cancel(true)` yêu cầu interrupt thread đang chạy task. Code của task phải phản hồi interruption để kết thúc đúng cách.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
Future<?> future = executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneBoundedUnitOfWork();
    }
});

try {
    future.get(5, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
        // Ghi nhận worker chưa dừng trong cleanup grace period.
    }
}
```

Ví dụ minh họa một task hợp tác bằng cách kiểm tra interrupt flag. Trong code thực tế, `doOneBoundedUnitOfWork()` phải có giới hạn thời gian và không nuốt `InterruptedException`.

Nếu một method bắt `InterruptedException` để thực hiện cleanup rồi tiếp tục, nó nên khôi phục interrupt status bằng `Thread.currentThread().interrupt()` trước khi trả quyền điều khiển nếu không xử lý interruption ở tầng cao hơn. Không dùng vòng lặp vô hạn hoặc catch-and-ignore interruption; worker có thể tiếp tục chạy sau khi test đã timeout.

`CompletableFuture.cancel(true)` cũng không bảo đảm mọi computation hoặc I/O phía dưới bị dừng. Hãy giữ handle của request/task thật và gọi cancellation API tương ứng. Nếu một service bên ngoài đã commit giao dịch, cancellation phía client không hoàn tác giao dịch đó.

## 9. JUnit lifecycle và test timeout

Với JUnit Jupiter, `@AfterEach` và extension callback thường là nơi giải phóng fixture sau một test, kể cả khi test method thất bại. Tuy nhiên, hành vi timeout phụ thuộc cấu hình thread mode và code có phản hồi interruption hay không. Nếu test method chạy trong thread riêng và không dừng khi timeout, nó có thể tiếp tục tác động tài nguyên trong khi teardown của thread điều phối đã bắt đầu.

Ví dụ cấu trúc fixture:

```java
class OrderIntegrationTest {
    private TestEnvironment environment;

    @BeforeEach
    void setUp() {
        environment = TestEnvironment.startForCurrentWorker();
    }

    @Test
    @Timeout(value = 30, unit = TimeUnit.SECONDS)
    void createsOrderAndProcessesEvent() {
        environment.submitOrder();
        environment.awaitOrderConfirmed();
    }

    @AfterEach
    void tearDown() {
        if (environment != null) {
            environment.close();
        }
    }
}
```

Đây là cấu trúc minh họa; `TestEnvironment.close()` cần có timeout nội bộ, idempotent và ghi nhận cleanup failure. Không giả định `@AfterEach` có thể dọn tài nguyên nếu JVM bị kill hoặc runner bị mất. Với test có nhiều resource, có thể dùng `AutoCloseable`/try-with-resources hoặc JUnit extension để ownership và thứ tự teardown rõ ràng.

## 10. Dùng `try-with-resources` để giữ cleanup gần nơi cấp phát

Java `try-with-resources` tự gọi `close()` cho resource triển khai `AutoCloseable`, kể cả khi thân khối ném exception. Đây là cách tốt để quản lý tài nguyên có vòng đời nằm trong một scope.

```java
try (TestEnvironment environment = TestEnvironment.start()) {
    environment.runScenario();
}
```

Nếu `runScenario()` ném exception, Java vẫn gọi `close()`. Khi cả body và `close()` cùng lỗi, exception từ body được giữ làm exception chính và lỗi đóng resource được ghi dưới dạng suppressed exception. Cơ chế này giúp tránh việc cleanup exception che mất nguyên nhân test ban đầu.

`try-with-resources` không thể bảo đảm chạy khi process bị kill cưỡng bức, máy mất điện hoặc JVM crash. Với resource tồn tại bên ngoài process, vẫn cần TTL, owner tag và janitor.

## 11. Không để cleanup che lỗi gốc

Một test timeout là lỗi chính cần được giữ nguyên trong report. Nếu cleanup cũng thất bại, ghi cả hai lỗi:

- **Primary failure:** test timeout, cancellation hoặc assertion failure.
- **Cleanup failure:** browser không đóng, process không dừng, database không drop hoặc lease không release.

Tránh mẫu:

```java
try {
    runTest();
} finally {
    cleanup(); // Nếu ném exception, có thể che lỗi ban đầu.
}
```

Trong code thực tế, có thể dùng try-with-resources hoặc bắt lỗi cleanup riêng rồi gắn nó làm suppressed exception/secondary failure. Không swallow cleanup exception. Nếu cleanup failure có thể ảnh hưởng run sau, cần đánh dấu resource `CLEANUP_PENDING` và tạo alert hoặc artifact để janitor xử lý.

## 12. Dừng theo thứ tự dependency

Cleanup cần theo thứ tự để không xóa tài nguyên mà process khác vẫn đang sử dụng. Một trình tự phổ biến:

1. Ngừng phát request/message mới trong test scope.
2. Dừng scheduler, producer hoặc test driver tạo công việc.
3. Yêu cầu worker/consumer đang xử lý dừng hoặc hoàn tất phần an toàn.
4. Chờ process/task dừng trong grace period.
5. Thu log, trace, screenshot và message/DB state.
6. Đóng browser context, HTTP client, socket và connection pool.
7. Rollback transaction còn mở; xử lý outbox/message theo chính sách.
8. Reset hoặc xóa dữ liệu thuộc namespace test.
9. Dừng container/server và giải phóng port/volume.
10. Reset account/session và trả lease/lock.
11. Xác minh tài nguyên đã release; nếu chưa, ghi cleanup pending.

Thứ tự có thể thay đổi theo kiến trúc. Ví dụ, nếu browser đang ghi download thì cần đóng browser trước khi xóa download directory; nếu process còn ghi DB thì không drop schema trước khi process dừng; nếu message cần giữ để điều tra thì không drain hoặc purge queue trước khi lưu metadata.

## 13. Thu bằng chứng trước khi xóa tài nguyên

Cleanup không nên xóa dấu vết cần cho failure analysis. Trước khi xóa database/schema, container, queue hoặc browser context, thu các bằng chứng phù hợp:

- Test ID, run ID, worker ID, attempt ID và lý do timeout/cancel.
- Thời điểm bắt đầu, deadline, thời điểm cancellation và thời điểm cleanup.
- Stack trace, thread dump hoặc process exit code.
- Screenshot, browser trace, DOM snapshot và console log.
- HTTP request/response metadata đã redact, correlation ID và trace ID.
- Database transaction/status, record ID và migration/seed version.
- Message ID, topic/queue, partition/offset, retry count và DLQ metadata.
- Container/process ID, endpoint/port, resource owner và trạng thái readiness.
- Cleanup action đã thực hiện, thời lượng và exception.

Không lưu password, access token, refresh token, cookie, secret hoặc payload nhạy cảm vào artifact. Dùng dữ liệu giả và redaction. Nếu cần giữ resource để điều tra, gắn owner/TTL và đánh dấu `QUARANTINED` thay vì để resource tồn tại vô thời hạn.

## 14. Cleanup database và transaction

Khi timeout xảy ra trong một transaction chưa commit, rollback và đóng connection thường là bước cleanup phù hợp. Nhưng rollback chỉ tác động tới những thay đổi còn nằm trong transaction đó.

Các tình huống cần phân biệt:

- **Transaction chưa commit:** có thể rollback để giải phóng lock và loại thay đổi chưa commit.
- **Transaction đã commit:** rollback sau đó không thể hoàn tác dữ liệu đã commit.
- **Nhiều connection:** rollback một connection không hoàn tác transaction trên connection khác.
- **Background worker:** consumer hoặc service khác có thể đã commit side effect độc lập.
- **Sequence/identity:** một số bộ đếm có thể không quay lại giá trị trước khi rollback.
- **External side effect:** email, payment, webhook hoặc object storage không nằm trong transaction database thông thường.

Quy trình gợi ý:

1. Ngừng producer/worker có thể ghi thêm vào namespace.
2. Chờ các operation đang chạy dừng hoặc xác định trạng thái commit.
3. Rollback transaction chưa commit.
4. Đóng connection và pool.
5. Thu record ID, transaction error và log trước khi xóa dữ liệu.
6. Xóa database/schema/tenant riêng nếu resource thuộc worker và không cần giữ để điều tra.
7. Nếu resource chưa thể xóa, đánh dấu owner và cleanup pending.

Không chạy `TRUNCATE` hoặc reset database dùng chung trong cleanup của một worker. Nếu thao tác đã commit một side effect nghiệp vụ, cần dùng cơ chế bù trừ được thiết kế cho nghiệp vụ đó thay vì giả định rollback sẽ đảo ngược mọi thứ.

## 15. Cleanup message queue và consumer

Khi test bất đồng bộ timeout, message có thể đã được publish hoặc consumer đang xử lý. Trước khi xóa queue:

- Ngừng producer của test scope.
- Ngừng consumer hoặc yêu cầu consumer dừng sau khi xử lý trạng thái an toàn.
- Ghi message ID, correlation ID, delivery count, offset/delivery tag và trạng thái ack.
- Giữ message lỗi trong DLQ nếu cần điều tra; không purge trước khi lưu bằng chứng.
- Không ack message chỉ để làm queue trống nếu nghiệp vụ chưa xử lý thành công.
- Chỉ drain/delete queue hoặc subscription riêng của test sau khi xác minh owner.
- Không reset offset hoặc xóa topic dùng chung với worker khác.

Nếu consumer bị timeout sau khi đã thực hiện side effect nhưng trước ack, broker có thể giao lại message. Consumer cần idempotent; cleanup không nên xóa dấu deduplication hoặc processed-message record trước khi xác định trạng thái xử lý. Với retry attempt mới, dùng namespace/correlation ID riêng và xác định có cần replay message cũ hay tạo scenario mới.

## 16. Dừng process và container con

Test có thể khởi chạy server, browser driver, mock server, database container hoặc script con. Khi timeout, phải dừng đúng process do test sở hữu.

Với Java, `ProcessHandle` cho phép quan sát process và descendants. Có thể yêu cầu graceful destroy, chờ một khoảng ngắn, rồi mới dùng `destroyForcibly()` nếu process vẫn còn. Khi xử lý process tree, xác minh quan hệ parent/child và ownership; không kill theo tên executable hoặc port đơn thuần vì có thể dừng process của worker khác.

```java
Process process = new ProcessBuilder(command).start();

try {
    process.waitFor(20, TimeUnit.SECONDS);
} catch (InterruptedException interrupted) {
    process.toHandle().descendants().forEach(ProcessHandle::destroy);
    process.destroy();
    Thread.currentThread().interrupt();
}
```

Đây là ví dụ rút gọn. Code thực tế cần chờ descendants thoát trong grace period, kiểm tra process còn sống rồi mới terminate cưỡng bức; đồng thời đóng stdout/stderr streams và xử lý trường hợp process đã kết thúc. Việc gửi destroy không bảo đảm process đã dừng ngay.

Với container, gắn label/run ID/worker ID khi tạo. Cleanup dừng và xóa đúng container, network và volume thuộc run. Tránh lệnh cleanup toàn cục như prune mọi container/volume trên runner dùng chung.

## 17. Cleanup filesystem an toàn

Timeout có thể xảy ra khi file đang được ghi hoặc download chưa hoàn tất. Không xóa thư mục ngay khi một task ghi file chưa dừng.

Quy trình:

1. Hủy task ghi file và chờ nó kết thúc.
2. Flush/close stream nếu process còn sống và API hỗ trợ.
3. Xác định file đã hoàn chỉnh hay chỉ là partial artifact.
4. Copy artifact cần giữ sang vị trí report riêng.
5. Xác minh đường dẫn cleanup nằm trong root do worker sở hữu.
6. Xử lý symlink/reparse point để không xóa ngoài namespace.
7. Xóa file/thư mục riêng hoặc đánh dấu cleanup pending.

Không cleanup bằng wildcard rộng như xóa toàn bộ `test-output` khi nhiều worker dùng chung workspace. Dùng temp directory riêng theo run/worker/attempt và lưu đường dẫn trong resource manifest. Nếu cần artifact khi fail, copy trước khi framework xóa thư mục tạm.

## 18. Release account, lock và lease

Account hoặc resource pool có thể bị giữ sau timeout nếu worker không trả lease. Việc hết TTL không tự động chứng minh worker cũ đã dừng.

Một lease nên có:

- Resource alias và lease ID.
- Owner gồm run ID, worker ID và attempt ID.
- Thời điểm cấp, expiry và trạng thái.
- Fencing token/version nếu resource có thể bị worker cũ sử dụng sau khi lease bị thu hồi.
- Quy trình reset, revoke session và xác minh trước khi tái cấp.

Khi test bị hủy:

1. Ngừng request mới sử dụng account/lock.
2. Hủy browser/session và revoke token nếu chính sách yêu cầu.
3. Reset profile hoặc dữ liệu account có thể thay đổi.
4. Xác minh không còn session hoặc worker đang sử dụng resource.
5. Trả lease nếu reset thành công.
6. Nếu không xác minh được, cách ly account và đánh dấu `QUARANTINED` thay vì cấp cho worker khác.

Không trả account về pool ngay khi test method kết thúc nếu browser hoặc request vẫn có thể dùng session đó. Fencing token giúp resource từ chối thao tác từ owner cũ sau khi lease đã chuyển sang owner mới, nếu hệ thống hỗ trợ cơ chế này.

## 19. Cleanup browser và UI test

Khi UI test timeout, browser có thể còn dialog, download, request hoặc session hoạt động. Thu artifact trước khi đóng context:

- Screenshot và trace của attempt.
- URL hiện tại, viewport và browser version.
- Console/page errors và network failure đã redact.
- Download path và trạng thái download.
- Test ID, worker ID và account alias.

Sau đó đóng page/context/browser theo thứ tự mà framework hỗ trợ. Không dùng browser profile chung cho nhiều worker; cleanup profile chỉ sau khi browser process đã dừng. Nếu browser process bị treo, dùng process/container owner metadata để thu hồi đúng instance.

Nếu test timeout trong lúc click submit, không tự động click lại trong teardown. Request có thể đã được server xử lý. Trước khi retry scenario, kiểm tra trạng thái nghiệp vụ bằng ID/correlation ID hoặc dùng idempotency key theo hợp đồng.

## 20. Cleanup phải idempotent

Cleanup có thể được gọi nhiều lần: `@AfterEach` chạy, rồi shutdown hook cũng chạy; worker cố gắng xóa resource nhưng CI janitor cũng thấy resource đó; retry cleanup sau khi API timeout không biết lần trước đã thành công hay chưa.

Một thao tác cleanup idempotent có thể được gọi lại mà không gây tác động sai. Ví dụ:

- Đóng resource nếu còn mở; nếu đã đóng thì ghi nhận đã release.
- Xóa đúng resource ID nếu tồn tại; nếu đã xóa thì xem là complete.
- Trả lease chỉ khi lease ID và owner vẫn khớp.
- Cập nhật trạng thái từ `IN_USE` sang `CLEANUP_PENDING` rồi `RELEASED` bằng chuyển trạng thái có kiểm tra.
- Không xóa resource mới chỉ vì nó có cùng tên với resource cũ; đối chiếu immutable ID/owner tag.

Không nên chỉ kiểm tra tên resource rồi xóa. Một retry mới có thể đã tạo resource cùng tên hoặc tên có thể được tái sử dụng. Lưu resource ID do provider cấp và fencing/owner metadata để cleanup đúng instance.

## 21. Resource registry và trạng thái cleanup

Với test chạy trên nhiều loại hạ tầng, nên ghi resource vào registry ngay khi tạo thay vì chờ tới cuối mới tổng hợp. Nếu worker crash giữa setup và teardown, registry giúp janitor tìm tài nguyên mồ côi.

Ví dụ manifest:

```yaml
run_id: ci-8421
worker_id: worker-2
attempt_id: attempt-1
status: CLEANUP_PENDING
resources:
  database_id: db-resource-73a1
  container_id: container-4c20
  account_lease_id: lease-9f31
  workspace: artifacts/ci-8421/worker-2/attempt-1
reason: TEST_TIMEOUT
created_at: "2026-12-11T04:00:00Z"
cleanup_deadline: "2026-12-11T04:02:00Z"
```

Đây là ví dụ metadata; không ghi password, token hoặc secret. Resource registry có thể dùng trạng thái như:

| Trạng thái | Ý nghĩa |
|---|---|
| `ALLOCATED` | Resource đã được tạo và gắn owner |
| `READY` | Resource đã sẵn sàng cho test |
| `IN_USE` | Test đang sử dụng resource |
| `CANCEL_REQUESTED` | Đã yêu cầu dừng hoạt động |
| `CLEANUP_PENDING` | Worker chưa xác minh được việc release |
| `QUARANTINED` | Resource bị cách ly, chưa được phép tái sử dụng |
| `RELEASED` | Cleanup đã được xác minh hoàn tất |

Chuyển trạng thái cần kiểm tra owner và resource ID. Không cho janitor chuyển một resource `IN_USE` sang `RELEASED` chỉ vì TTL đã hết mà chưa xác minh worker cũ đã dừng.

## 22. Janitor xử lý resource mồ côi

Janitor là tiến trình bên ngoài worker, định kỳ tìm resource tạm đã quá TTL hoặc thuộc run kết thúc nhưng chưa release. Nó đặc biệt quan trọng khi process bị kill, máy runner bị mất hoặc shutdown hook không chạy.

Quy trình an toàn:

1. Tìm resource có tag/label và owner metadata hợp lệ.
2. Kiểm tra trạng thái pipeline/job/worker tương ứng.
3. Xác minh không còn lease, process, connection hoặc operation đang hoạt động.
4. Chuyển resource sang `CLEANUP_PENDING` hoặc `QUARANTINED` trước khi thu hồi nếu cần.
5. Lưu metadata/bằng chứng tối thiểu cần thiết.
6. Xóa resource theo immutable ID và allowlist loại resource.
7. Ghi kết quả, thời lượng và lỗi cleanup.
8. Retry cleanup có giới hạn hoặc chuyển cho người vận hành khi không an toàn.

TTL là tín hiệu để kiểm tra, không phải giấy phép xóa vô điều kiện. Một test run dài có thể vẫn hợp lệ; janitor cần biết heartbeat/lease và trạng thái job để tránh xóa tài nguyên đang dùng.

## 23. Shutdown signal trong CI và giới hạn của shutdown hook

CI runner có thể gửi tín hiệu dừng trước khi kết thúc process. Trên Unix-like system, thường gặp `SIGTERM` rồi sau grace period là `SIGKILL`; Windows có cơ chế dừng process khác. Hãy dùng cơ chế cancellation/shutdown mà nền tảng hỗ trợ và dành thời gian cho cleanup.

Shutdown hook hoặc signal handler chỉ là cơ hội cleanup best-effort. Chúng không chạy khi process bị kill cưỡng bức, JVM crash hoặc máy tắt đột ngột. Handler nên làm việc ngắn, không chờ vô hạn và không thực hiện thao tác phức tạp có thể deadlock.

Không bắt tín hiệu rồi bỏ qua để tiếp tục test vô hạn. Khi đã nhận cancellation, worker cần ngừng nhận việc mới, dừng task con, thu bằng chứng và cleanup trong grace period. Nếu không đủ thời gian, ghi manifest để janitor xử lý sau.

## 24. Phân biệt cancellation với rollback nghiệp vụ

Hủy test không tự động hủy mọi thao tác nghiệp vụ đã gửi. Một request thanh toán có thể đã được provider xử lý trước khi client timeout; email có thể đã được gửi; message có thể đã tới consumer; database transaction có thể đã commit.

Với side effect đã xảy ra, cần một trong các cách:

- Truy vấn trạng thái theo business ID/correlation ID để xác định kết quả.
- Dùng idempotency key để retry an toàn nếu hợp đồng hỗ trợ.
- Gửi command bù trừ (compensating action) như hủy reservation hoặc refund trong sandbox khi phù hợp.
- Giữ resource trong trạng thái cách ly để điều tra nếu kết quả chưa xác định.
- Đánh dấu test `INCONCLUSIVE`/`BLOCKED` theo quy ước nếu không thể xác định trạng thái cuối.

Không tự động gửi thao tác bù trừ nếu chưa biết side effect đã xảy ra hay chưa; thao tác bù trừ lặp có thể tạo lỗi mới. Cleanup kỹ thuật và compensation nghiệp vụ là hai quy trình liên quan nhưng khác nhau.

## 25. Retry test chỉ sau khi attempt trước đã được xử lý

Retry có thể tạo một attempt mới trong khi attempt cũ vẫn chạy nếu cancellation không được truyền hoàn chỉnh. Hai attempt có thể cùng ghi database, dùng account hoặc nhận cùng message.

Nguyên tắc:

- Mỗi attempt có ID và namespace riêng hoặc có cơ chế reset đã xác minh.
- Trước khi retry, kiểm tra attempt cũ đã dừng hoặc resource đã được fencing.
- Không tái sử dụng account lease, port, queue hoặc database của attempt cũ khi chưa release.
- Dùng idempotency key cho thao tác nghiệp vụ có thể lặp theo hợp đồng.
- Giữ artifact của attempt fail đầu tiên; không ghi đè bằng artifact của retry.
- Report kết quả từng attempt và kết quả cuối; không che timeout ban đầu.
- Nếu cleanup chưa hoàn tất, retry chỉ được chạy trên namespace khác hoặc chờ resource được giải phóng an toàn.

Một retry thành công không chứng minh attempt trước không tạo side effect. Cần đối chiếu business record, message ID và cleanup state để tránh tạo dữ liệu trùng.

## 26. Ví dụ Java: quản lý nhiều resource bằng `AutoCloseable`

Một test environment có thể đóng gói các resource và cleanup theo thứ tự ngược với thứ tự khởi tạo:

```java
final class TestEnvironment implements AutoCloseable {
    private final DatabaseFixture database;
    private final MessageConsumerFixture consumer;
    private final TestServer server;
    private boolean closed;

    private TestEnvironment(
            DatabaseFixture database,
            MessageConsumerFixture consumer,
            TestServer server) {
        this.database = database;
        this.consumer = consumer;
        this.server = server;
    }

    static TestEnvironment start() {
        DatabaseFixture database = DatabaseFixture.start();
        MessageConsumerFixture consumer = MessageConsumerFixture.start(database);
        TestServer server = TestServer.start(database, consumer);
        return new TestEnvironment(database, consumer, server);
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) return;

        Exception cleanupFailure = null;
        cleanupFailure = closeAndAccumulate(server, cleanupFailure);
        cleanupFailure = closeAndAccumulate(consumer, cleanupFailure);
        cleanupFailure = closeAndAccumulate(database, cleanupFailure);

        if (cleanupFailure != null) {
            // Giữ trạng thái chưa đóng để lần gọi sau có thể thử lại.
            throw cleanupFailure;
        }
        closed = true;
    }

    private static Exception closeAndAccumulate(
            AutoCloseable resource, Exception primaryFailure) {
        try {
            resource.close();
        } catch (Exception failure) {
            if (primaryFailure == null) return failure;
            primaryFailure.addSuppressed(failure);
        }
        return primaryFailure;
    }
}
```

Đây là ví dụ cấu trúc, không phải implementation production hoàn chỉnh. Mỗi resource con cần có `close()` idempotent và timeout hữu hạn. `TestEnvironment` đóng theo thứ tự ngược với lúc khởi tạo, gom nhiều lỗi cleanup bằng suppressed exception và chỉ đánh dấu `closed` khi tất cả resource đã đóng thành công. Nếu một bước thất bại, lần gọi sau có thể thử lại; trong triển khai lớn hơn, nên lưu trạng thái riêng cho từng resource để chỉ retry bước còn lỗi.

## 27. Ví dụ xử lý cleanup với primary và suppressed exception

Nếu không dùng try-with-resources, có thể giữ lỗi gốc và gắn lỗi cleanup vào nó:

```java
void testScenario() throws Exception {
    try (TestEnvironment environment = TestEnvironment.start()) {
        environment.runScenario();
    }
}
```

Với `AutoCloseable`, try-with-resources giữ exception từ `runScenario()` làm lỗi chính và gắn lỗi từ `close()` vào danh sách suppressed exceptions. Nếu test không có lỗi nhưng `close()` thất bại, lỗi cleanup trở thành lỗi của test. Cách này tránh phải tự viết `finally` và tránh bắt `Throwable` rộng; với resource cần retry từng bước, hãy bổ sung registry/trạng thái cleanup riêng.

## 28. Ví dụ xuyên suốt: UI test timeout trong lúc tạo đơn

Giả sử UI test nhấn “Tạo đơn”, chờ trạng thái `CONFIRMED` nhưng timeout. Test có thể đã gửi request thành công và backend đang xử lý event.

**Khi timeout được phát hiện**

1. Ghi `run_id`, `worker_id`, `test_id`, `attempt_id` và order reference.
2. Ngừng các thao tác UI tiếp theo; không click “Tạo đơn” lần nữa.
3. Chờ request hiện tại kết thúc trong giới hạn của test; nếu client hỗ trợ, hủy request chờ nhưng ghi nhận rằng server có thể đã xử lý.
4. Lưu screenshot, browser trace, URL, console và request/response metadata đã redact.
5. Truy vấn trạng thái đơn bằng order reference/correlation ID qua API hoặc test backend có thẩm quyền.
6. Nếu đơn đã được tạo, ghi trạng thái thực tế và chạy compensation trong sandbox theo quy trình nếu test cần hoàn nguyên.
7. Nếu chưa xác định được kết quả, giữ dữ liệu trong namespace và đánh dấu cleanup pending/quarantine.
8. Đóng browser context và app client; chờ server/consumer test scope dừng.
9. Thu log broker, outbox và consumer state trước khi cleanup queue/database.
10. Reset account/session và trả lease sau khi xác minh không còn thao tác sử dụng nó.
11. Cleanup namespace của attempt; report timeout và cleanup status riêng.

Retry nên dùng attempt ID mới và kiểm tra order reference cũ trước. Nếu attempt đầu đã tạo đơn, attempt mới không được tạo một đơn thứ hai ngoài ý muốn. Đây là lý do cần idempotency key hoặc trạng thái nghiệp vụ có thể truy vấn.

## 29. Trạng thái báo cáo sau cleanup

Không gộp mọi kết quả thành `FAILED`. Một report vận hành có thể ghi riêng:

| Trường | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| `test_outcome` | `TIMED_OUT` | Test không hoàn tất trong deadline |
| `cancellation_state` | `REQUESTED` / `ACKNOWLEDGED` | Cancellation đã được gửi và có được xác nhận hay chưa |
| `worker_state` | `STOPPED` / `STILL_RUNNING` / `UNKNOWN` | Trạng thái worker sau grace period |
| `cleanup_state` | `RELEASED` / `CLEANUP_PENDING` / `QUARANTINED` | Kết quả cleanup resource |
| `cleanup_duration_ms` | `1840` | Thời lượng cleanup |
| `cleanup_errors` | danh sách mã lỗi | Các bước cleanup thất bại |
| `resource_manifest` | ID/alias đã redact | Những tài nguyên thuộc attempt |
| `evidence_uri` | artifact reference | Nơi lưu bằng chứng của attempt |

Report nên phân biệt “test đã timeout” với “worker đã dừng” và “resource đã được thu hồi”. Nếu chưa xác minh được một bước, ghi `UNKNOWN` hoặc `CLEANUP_PENDING`; không đánh dấu `RELEASED` chỉ vì cleanup API đã được gọi.

## 30. Những anti-pattern cần tránh

- **Chỉ dựa vào `finally` hoặc `@AfterEach`:** process kill/crash có thể khiến hook không chạy.
- **Cho rằng Future cancelled nghĩa task đã dừng:** code có thể không phản hồi interruption.
- **Dùng cleanup không có timeout:** teardown có thể treo lâu hơn cả test.
- **Đặt job timeout bằng test timeout:** CI kill worker trước khi artifact và cleanup hoàn tất.
- **Drop database khi consumer còn chạy:** process có thể tiếp tục ghi hoặc lỗi khó chẩn đoán.
- **Purge queue trước khi thu message metadata:** mất bằng chứng và có thể xóa message của worker khác.
- **Trả account lease ngay khi test method kết thúc:** session hoặc request vẫn có thể hoạt động.
- **Nuốt cleanup exception:** resource mồ côi không được phát hiện.
- **Cleanup theo tên hoặc wildcard:** có thể xóa resource mới hoặc resource của worker khác.
- **Dùng shutdown hook như bảo đảm duy nhất:** hook không chạy khi bị kill cưỡng bức hoặc máy mất điện.
- **Retry ngay khi attempt cũ timeout:** hai attempt có thể cùng tạo side effect.
- **Giả định rollback hoàn tác email/payment/API call:** side effect bên ngoài transaction không được rollback.
- **Xóa toàn bộ artifact khi test fail:** làm mất dữ liệu phục vụ failure analysis.
- **Dùng TTL như lệnh xóa vô điều kiện:** resource có thể vẫn được worker sống sử dụng.
- **Đánh dấu cleanup complete chỉ vì đã gửi lệnh close/delete:** cần xác minh trạng thái cuối.

## 31. Checklist cleanup sau timeout hoặc cancellation

**Khi phát hiện timeout/cancel**

- [ ] Ghi run ID, worker ID, test ID, attempt ID và lý do dừng.
- [ ] Ngừng cấp việc mới trong scope bị hủy.
- [ ] Truyền cancellation tới task, request, subscription, consumer và process con.
- [ ] Dùng grace period hữu hạn để chờ hoạt động dừng.
- [ ] Không bắt đầu retry khi attempt cũ vẫn có thể thay đổi state.

**Thu bằng chứng**

- [ ] Lưu stack trace, thread/process state và thời điểm timeout.
- [ ] Lưu screenshot, trace, network metadata và log đã redact.
- [ ] Lưu DB/message/resource IDs và trạng thái cuối.
- [ ] Giữ artifact cần điều tra trước khi xóa tài nguyên.
- [ ] Không ghi secret, token, cookie hoặc dữ liệu nhạy cảm.

**Cleanup tài nguyên**

- [ ] Dừng producer/worker trước khi xóa database hoặc queue.
- [ ] Rollback transaction chưa commit và đóng connection/pool.
- [ ] Dừng browser/server/container/process theo ownership.
- [ ] Reset account/session rồi mới trả lease.
- [ ] Cleanup đúng namespace và immutable resource ID.
- [ ] Cleanup có timeout, idempotent và giữ lỗi gốc.

**Reconciliation và báo cáo**

- [ ] Xác minh worker/process thực sự đã dừng.
- [ ] Ghi `RELEASED`, `CLEANUP_PENDING` hoặc `QUARANTINED` theo bằng chứng.
- [ ] Resource registry có owner, TTL và trạng thái để janitor xử lý.
- [ ] Janitor kiểm tra run/lease trước khi thu hồi resource mồ côi.
- [ ] Retry dùng attempt namespace riêng hoặc chỉ chạy sau khi cleanup được xác minh.
- [ ] Report tách test outcome, cancellation state và cleanup state.

Cleanup sau timeout hoặc cancellation cần dừng công việc theo ownership, chờ trong giới hạn, giữ bằng chứng và giải phóng tài nguyên theo thứ tự phụ thuộc. `finally`, `@AfterEach` và shutdown hook hữu ích khi worker còn sống, nhưng không thay thế resource registry và janitor khi process bị kill hoặc runner biến mất. Khi cleanup idempotent, có timeout riêng, giữ được lỗi gốc và báo cáo rõ trạng thái release, test suite sẽ tránh rò rỉ tài nguyên và giữ được khả năng tái lập trong CI/CD.
