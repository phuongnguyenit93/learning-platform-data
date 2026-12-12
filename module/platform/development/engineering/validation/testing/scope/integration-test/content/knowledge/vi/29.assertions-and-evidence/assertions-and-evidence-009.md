# Giữ bằng chứng ngay cả khi setup hoặc cleanup thất bại

## 1. Khi test chưa chạy hoặc đã chạy xong, lỗi vẫn có thể phá bằng chứng

Một kiểm thử tích hợp tạo đơn hàng thường phải:

1. Khởi động PostgreSQL Testcontainers, Kafka và HTTP provider stub.
2. Nạp migration, tạo fixture, đợi ứng dụng và listener sẵn sàng.
3. Gửi request vào API, đọc lại row đã commit và event được xử lý.
4. Thu thập response, database state, broker metadata và provider journal.
5. Dọn fixture, dừng consumer/container, đóng client, giải phóng tài nguyên.

Nếu **setup** lỗi ngay khi khởi động PostgreSQL, phương thức `@Test` có thể chưa thực thi; test không có cơ hội ghi ảnh chụp response hoặc query business DB. Nếu test thất bại vì payment bị gọi hai lần, nhưng `@AfterEach` gọi `payment.resetAll()` trước khi lưu request journal, bằng chứng quan trọng nhất biến mất. Nếu cleanup ném lỗi khác, báo cáo CI có thể nổi bật ngoại lệ dọn dẹp thay vì assertion về double payment đã phát hiện trước đó.

Trong chương **Assertion và bằng chứng** thuộc module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Bài này giải quyết một vấn đề hẹp nhưng quan trọng: **bằng chứng phải tồn tại ngay cả khi test fixture chưa sẵn sàng hoặc không được dọn thành công**. Không cần đạt mức “mọi lỗi đều có đủ log”: khi nguồn dữ liệu chưa khởi động thì không thể query nó. Điều cần đạt là **không làm mất bằng chứng đang có, không che lỗi gốc, ghi rõ những gì không thể thu được và lưu artifacts cho CI**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt thất bại ở provision, setup, test body, assertion, snapshot, cleanup và artifact upload.
- Thiết kế **evidence contract** áp dụng ngay cả khi chưa vào `@Test`.
- Giữ **primary failure**, ghi cleanup/snapshot failures như lỗi phụ hoặc suppressed exceptions.
- Thu thập response, database readback, outbox, Kafka, WireMock và container logs **trước** khi teardown phá trạng thái.
- Tổ chức JUnit 5 lifecycle, test fixture và extension sao cho lỗi setup không bỏ qua phần dọn dẹp đã được sở hữu.
- Giải thích giới hạn của `TestWatcher` và các callback JUnit khi lỗi xảy ra trước khi test chạy.
- Dùng `try/finally`, `try-with-resources`, `AutoCloseable` và guarded cleanup an toàn.
- Giữ artifact trong CI khi lệnh test trả exit code khác 0, đồng thời không công khai secrets.
- Viết failure-injection integration tests để chứng minh cơ chế lưu bằng chứng không tạo false green.

## 2. “Bằng chứng” bao gồm những gì?

Bằng chứng không chỉ là stack trace. Một lỗi integration ở ranh giới phân tán cần trả lời: **đã chạy tới đâu, kết quả nào đã được xác nhận, tài nguyên nào sẵn sàng và trạng thái nào có thể đã commit?**

| Loại bằng chứng | Ví dụ | Giá trị điều tra |
|---|---|---|
| Kết quả test | JUnit assertion failure, exception type, root cause | Test thất bại vì điều gì |
| Kết quả setup | PostgreSQL/Kafka readiness, migration error, port allocation | Có đủ môi trường để chạy hay chưa |
| HTTP | Status, sanitized headers/body, correlation ID | API nói gì với client |
| Database | Rows đã commit, idempotency/outbox/inbox state | Side effects có bền vững không |
| Messaging | Topic/partition/offset, eventId, DLT, group assignment | Publish/consume tới bước nào |
| HTTP dependency | WireMock request journal, stub mappings, provider fake state | Adapter gửi gì, provider ghi nhận gì |
| Runtime | Spring context failure, bounded thread dump, app/container logs | Tìm deadlock, pool leak, startup issue |
| Cleanup | Tài nguyên nào đóng được, tài nguyên nào còn rò | Hỗ trợ lần chạy sau và vận hành CI |
| CI | JUnit XML, console logs, sanitized evidence bundle, run metadata | Có thể truy hồi sau khi runner biến mất |

Một artifact tốt ghi **đúng mức kết luận**. WireMock request journal xác minh một HTTP request đã tới fake server; nó không tự chứng minh payment provider đã tạo một authorization. Kafka producer ACK không chứng minh consumer đã ghi projection. Khi chỉ có evidence ở mức transport, report phải nói chính xác như vậy.

### Evidence không nhất thiết giống nhau trong mọi failure

Khi PostgreSQL chưa start, không có database readback hợp lệ. Khi WireMock chưa tạo instance, không có request journal. Khi application context fail, không có `@Autowired JdbcTemplate` để query. **Ghi “unavailable: PostgreSQL did not become ready”** tốt hơn ghi file rỗng rồi diễn giải là “zero rows”.

## 3. Vòng đời của một integration test và điểm mất dấu

```mermaid
flowchart TD
    A["CI job starts"] --> B["Provision containers / external stubs"]
    B --> C["Spring context + migrations"]
    C --> D["BeforeEach fixtures"]
    D --> E["Test action + assertions"]
    E --> F["Capture evidence snapshot"]
    F --> G["AfterEach cleanup"]
    G --> H["AfterAll / stop resources"]
    H --> I["CI artifact upload"]
    B -.-> X["Setup may fail here"]
    C -.-> X
    D -.-> X
    E -.-> Y["Test may fail here"]
    F -.-> Z["Snapshot may fail here"]
    G -.-> W["Cleanup may fail here"]
    H -.-> W
    I -.-> V["Upload may fail or job may be cancelled"]
```

Một lỗi ở bất kỳ mốc nào cũng không nên làm biến mất thông tin đã tồn tại từ các mốc trước.

### Bốn nguyên tắc vận hành

1. **Record ownership before use:** ghi nhận resource ngay khi tạo/đăng ký được để còn dọn nếu bước tiếp theo fail.
2. **Snapshot before destructive cleanup:** chụp trạng thái trước khi xóa row, reset stub, purge topic hoặc stop container.
3. **Preserve the primary failure:** lỗi trong capture/cleanup là thông tin phụ, không được tự động thay thế lỗi assertion.
4. **Graceful degradation of evidence:** nếu DB down, vẫn có thể giữ application log/stack trace, proxy status và test run metadata.

Đây là nguyên tắc thứ tự thao tác, không phải đề xuất dùng một mutex toàn hệ thống hoặc giữ transaction mở để “đảm bảo logs luôn đủ”.

## 4. Phân loại failure trước khi quyết định ghi gì

| Điểm thất bại | Ví dụ | Điều có thể lưu | Điều thường không nên suy diễn |
|---|---|---|---|
| Provision | Docker daemon unavailable | Startup exception, runtime versions, runner ID | Ứng dụng có bug transaction |
| Container startup | Kafka chưa ready, PostgreSQL crash | Container logs nếu handle còn dùng được, image/config đã sanitize | Kafka đã nhận event |
| Spring context | Bean cycle, migration fail | Root cause + Spring startup log | HTTP service đã chạy |
| `@BeforeEach` | Fixture seed lỗi | IDs đã sinh, SQL error, transaction state nếu query được | Test body đã chạy |
| Test action | API 500, broker timeout | HTTP details, JDBC, outbox, request journal | Side effect vắng mặt vì response lỗi |
| Assertion | Expected 1 row, actual 2 | Expected/actual, rows theo operationId, provider ledger | Cleanup thành công |
| Snapshot | PostgreSQL query diagnostics timeout | Lỗi capture + HTTP/log evidence khác | Query “0 rows” |
| Cleanup | Delete fixture bị FK constraint | Nguyên nhân cleanup, resource IDs, trạng thái còn lại | Assertion trước đó không quan trọng |
| Upload | Storage/quota/network fail | Console/JUnit output còn lại | Artifact đã được lưu thành công |

### Setup failure khác product failure

Nếu Docker chưa chạy, Testcontainers không tạo DB: đây là **environment/setup blocker** cho bài test có điều kiện Docker; không được xem là bằng chứng business logic sai. Nếu ứng dụng fail migration trên PostgreSQL thật vì SQL sai, có thể là **application integration defect**. Report nên lưu **raw cause** và phân loại sau dựa trên evidence, không áp nhãn chắc chắn chỉ từ status code.

## 5. Evidence contract: biết cần giữ gì trước khi chạy

Tạo một “hợp đồng bằng chứng” riêng cho test class hoặc scenario:

```text
Required always, if process reaches test runner:
  test class / display name / run ID
  phase reached and failure cause
  runner/JDK/test dependency versions
  sanitized console/JUnit XML

When application HTTP was started:
  requestId, operationId
  status + safe response excerpt
  application log correlation

When PostgreSQL is reachable:
  query results for this operationId
  orders/outbox/inbox/transaction status
  schema version if relevant

When Kafka is reachable:
  eventId, topic-partition-offset
  consumer group assignment and relevant DLT state

When HTTP provider stub is alive:
  sanitized request journal
  stub/provider fake state
  retry count and idempotency key scope

When cleanup starts:
  cleanup attempts and failures
  which resources remain allocated
```

Không biến phần “when reachable” thành exception mới làm che primary failure. Evidence contract cần phân biệt:

- `CAPTURED`: dữ liệu thu được và còn nguyên.
- `UNAVAILABLE`: nguồn không tồn tại hoặc đang down, kèm lý do.
- `FAILED_TO_CAPTURE`: có thử capture nhưng gặp lỗi.
- `NOT_APPLICABLE`: test không sử dụng boundary ấy.
- `REDACTED`: nguồn có dữ liệu nhưng đã cắt thông tin nhạy cảm theo policy.

Một file không tồn tại không mang cùng ý nghĩa với “đã kiểm tra và không có row”. Đây là khác biệt cực kỳ quan trọng cho negative assertions.

## 6. Test outcome và evidence outcome là hai trục độc lập

| Test outcome | Evidence outcome | Báo cáo có ý nghĩa |
|---|---|---|
| PASS | CAPTURED | Đúng expectation, có diagnostics (nếu policy giữ) |
| FAIL | CAPTURED | Có bằng chứng điều tra đủ theo boundary |
| FAIL | PARTIAL | Lỗi thật, evidence một số nguồn không khả dụng |
| SETUP_ERROR | PARTIAL | Test chưa chạy, cần tìm lý do setup |
| CLEANUP_ERROR | CAPTURED | Assertions có thể pass, nhưng lifecycle không sạch |
| FAIL + CLEANUP_ERROR | CAPTURED/PARTIAL | Giữ cả primary failure lẫn cleanup failure |
| UNKNOWN (job terminated) | MISSING/PARTIAL | Không được ngụy tạo PASS từ artifacts thiếu |

**Không chuyển FAIL thành PASS chỉ vì diagnostics được lưu thành công.** Ngược lại, lưu evidence lỗi thất bại không tự làm test business pass; đây là một vấn đề quan sát và vận hành cần theo dõi độc lập.

## 7. Bảo vệ nguyên nhân đầu tiên khi cleanup ném lỗi

Ví dụ dễ xảy ra:

```java
@Test
void orderIsNotDuplicated() {
    try {
        assertThat(orderCount()).isEqualTo(1L);
    } finally {
        wireMock.stop(); // Ném exception, có thể che assertion gốc.
    }
}
```

Nếu `assertThat(...)` thất bại vì có hai orders, nhưng `stop()` cũng ném lỗi, báo cáo có thể hiển thị cleanup exception là failure chính nếu code không bảo toàn nguyên nhân.

### Cách tiếp cận: primary + suppressed

Trong Java, `Throwable.addSuppressed(Throwable)` cho phép đính kèm lỗi thứ cấp vào lỗi gốc. `try-with-resources` sử dụng cơ chế này trong một số tình huống: khi body ném lỗi, còn `close()` cũng ném lỗi, lỗi close có thể được lưu dưới `getSuppressed()` của exception ban đầu.

Một quy tắc tốt:

1. Test/action failure đầu tiên là primary, nếu nó xảy ra.
2. Diagnostic failure/cleanup failure được ghi vào evidence và đính kèm primary khi phù hợp.
3. Nếu test body đã thành công nhưng cleanup thất bại, **cleanup failure phải khiến test thất bại**.
4. Không nuốt lỗi vì muốn giữ build xanh.
5. Nếu có nhiều cleanup failures, cố gắng dọn các tài nguyên còn lại, rồi aggregate/lưu đủ nguyên nhân.

### Tránh “first exception wins” máy móc

Lỗi gốc thường quan trọng nhất, nhưng nếu xảy ra `OutOfMemoryError` hoặc process bị kill, không thể bảo đảm snapshot hay suppressed đầy đủ. Đừng hứa cơ chế Java có thể xử lý mọi fatal JVM failure. Mục tiêu là bảo toàn tối đa trong các failure windows có thể kiểm soát.

## 8. Java `try-with-resources` và suppressed exceptions

Một ví dụ độc lập:

```java
final class FaultyResource implements AutoCloseable {
    @Override
    public void close() throws Exception {
        throw new Exception("cleanup failed");
    }
}

@Test
void preservesPrimaryWithTryWithResources() {
    Exception result = assertThrows(Exception.class, () -> {
        try (FaultyResource resource = new FaultyResource()) {
            throw new Exception("business assertion simulation");
        }
    });

    assertThat(result.getMessage())
        .isEqualTo("business assertion simulation");
    assertThat(result.getSuppressed())
        .extracting(Throwable::getMessage)
        .contains("cleanup failed");
}
```

Trong mã production/test thật, không nên cố tình catch exception rồi assert success nếu đây là tình huống failure cần làm fail CI. Ví dụ trên **chỉ minh họa thứ tự exception** bằng JUnit `assertThrows`. Một test tích hợp thật cần để lỗi đi tới JUnit, kèm suppressed cleanup failures.

### Vì sao không dùng catch rồi print?

```java
try {
    cleanup();
} catch (Exception e) {
    System.out.println(e);
}
```

Code này vừa có thể để lại resource rò vừa khiến test xanh dù cleanup bắt buộc fail. Log message không giữ đầy đủ context/cause chain, và CI có thể không giữ stdout. Dùng structured logging, suppressed hoặc aggregated exception và artifact retention theo policy.

## 9. Một helper cleanup bảo toàn lỗi chính

Đây là helper minh họa dùng cho một **test body điều khiển trực tiếp lifecycle**:

```java
@FunctionalInterface
interface CheckedAction {
    void run() throws Exception;
}

static void runCleanup(
        Throwable primary,
        CheckedAction action
) throws Exception {

    try {
        action.run();
    } catch (Exception cleanupError) {
        if (primary != null) {
            primary.addSuppressed(cleanupError);
        } else {
            throw cleanupError;
        }
    }
}
```

Ví dụ sử dụng:

```java
@Test
void failureRetainsCleanupError() throws Throwable {
    Throwable primary = null;

    try {
        performBusinessRequestAndAssert();
    } catch (Throwable failure) {
        primary = failure;
        throw failure;
    } finally {
        runCleanup(primary, this::closeConsumerSafely);
    }
}
```

Ở đây `catch (Throwable)` chỉ dùng để **ghi nhận và ném lại nguyên trạng**, bao gồm `AssertionError`; không được dùng nó để swallow fatal errors. Nếu cleanup ném `Error` thay vì `Exception`, helper này không bao phủ trường hợp ấy. Với test harness chuyên dụng có thể thiết kế aggregator xử lý `Throwable` ở ranh giới cuối, luôn rethrow primary và tuân thủ chính sách fatal errors.

### Hạn chế của helper một hành động

Nếu có ba actions và cleanup đầu thất bại khi `primary == null`, `throw` ngay sẽ bỏ qua hai hành động sau. Vì vậy với nhiều resources cần **collector** ghi lỗi từng action, tiếp tục cleanup khả thi, và chỉ throw sau cùng. Không dừng đóng mọi tài nguyên vì stop một server báo lỗi.

## 10. Thu thập bằng chứng phải xảy ra trước cleanup phá hủy

Một thứ tự sai:

```text
AfterEach:
  truncate orders/outbox
  reset WireMock journal
  stop Kafka consumer/container
  capture evidence
```

Đến lúc capture, dữ liệu đã bị xóa. Kể cả test body đã fail vì duplicate payment, journal có thể trở về 0 requests và gây kết luận sai.

Thứ tự nên là:

```text
AfterEach:
  1. Freeze scenario identity (testId, orderId, eventId).
  2. Stop new scenario work if policy permits (no destructive reset).
  3. Capture HTTP response and available runtime context.
  4. Capture DB/outbox/inbox, broker metadata and provider journal.
  5. Mark unavailable sources with reason.
  6. Cleanup resources in reverse acquisition order.
  7. Record cleanup result; attach secondary exceptions.
  8. Ensure JUnit/CI retains artifact path.
```

**Lưu ý bất đồng bộ:** dừng consumer **trước khi** chụp snapshot có thể thay đổi state hoặc làm pending work ngừng tiến; phải lựa chọn một evidence barrier hợp lý. Ví dụ đợi một terminal state được phép hoặc tạo test-only pause để chụp snapshot nhất quán. “Capture first” không có nghĩa query DB và Kafka trong một global transaction nguyên tử; ghi timestamps và correlation giúp đọc đúng trạng thái tại mỗi boundary.

## 11. Thiết kế `EvidenceCollector` không che lỗi sản phẩm

Một interface rõ:

```java
interface EvidenceCollector {
    void capture(
        String testId,
        String phase,
        Throwable primary
    ) throws Exception;
}
```

Đây không phải class có sẵn của Spring/JUnit. Implementation có thể đọc:

- HTTP request/response đã được giữ trong memory.
- PostgreSQL qua `JdbcTemplate` khi datasource có thể mở connection.
- Outbox/inbox state theo `operationId`.
- WireMock `findAll(...)` nếu server còn chạy.
- Kafka record metadata, group assignment hoặc DLT query bounded.
- Logs của containers nếu handle còn hợp lệ.
- Setup metadata, resource names, phase đạt tới, root cause chain.

### Nguyên tắc thiết kế collector

| Yêu cầu | Cách làm |
|---|---|
| Best-effort | Mỗi nguồn được try riêng; nguồn A lỗi không chặn nguồn B |
| Bounded | Query timeouts, số dòng/log bytes tối đa |
| Non-destructive | Không truncate/reset/ack hoặc seek Kafka khi capture |
| Scoped | Filter theo testId/operationId/tenant thay vì lấy toàn database |
| Safe | Redact secrets, PII và tokens |
| Explicit | Ghi nguồn nào unavailable và vì sao |
| Independent | Không phụ thuộc bean Spring khi context chưa khởi động |
| Durable enough | Ghi kết quả vào thư mục CI artifacts nếu writer còn dùng được |
| Honest | Không biến failure-to-capture thành “không có side effect” |

Nếu collector tự dùng một transaction dài và gây lock contention với application, nó có thể làm thay đổi điều đang đo. Ưu tiên query read-only, ngắn, có timeout, limit và correlation filter.

## 12. Evidence bundle: có manifest trước cả khi test chạy

Một cấu trúc artifact **minh họa** của CI:

```text
build/
  test-results/
    integrationTest/TEST-...xml
  reports/
    tests/integrationTest/index.html
  evidence/
    <run-id>/
      manifest.json
      test-failures.jsonl
      setup-diagnostics.txt
      order-test-<test-id>/
        http-summary.json
        db-snapshot.json
        outbox-snapshot.json
        kafka-summary.json
        provider-requests.json
        container-logs.txt
        cleanup-summary.json
```

Đây là ví dụ về cấu trúc do **test harness tương lai** có thể tạo, không phải yêu cầu tự tạo file trong bài học hiện tại.

### Manifest tối thiểu

```json
{
  "schemaVersion": 1,
  "runId": "ci-5287-attempt-2",
  "testId": "OrderIT.invalidPayment",
  "phaseReached": "ASSERTION",
  "outcome": "FAILED",
  "primaryFailure": {
    "type": "AssertionError",
    "message": "Expected 1 authorization but found 2"
  },
  "sources": {
    "http": "CAPTURED",
    "postgresql": "CAPTURED",
    "wiremock": "CAPTURED",
    "kafka": "UNAVAILABLE"
  },
  "cleanup": "FAILED",
  "redacted": true
}
```

Đừng đưa đầy đủ SQL connection strings có password, authorization header hoặc nội dung thẻ thanh toán vào manifest. `UNAVAILABLE` nên kèm reason trong bản thực tế, ví dụ Kafka broker chưa start. Nếu capture chưa chạy vì process chết trước đó, manifest có thể không xuất hiện; vẫn cần console/runner-level logs.

## 13. Dùng JUnit lifecycle theo đúng giới hạn

Các hook thường gặp trong JUnit Jupiter:

| Hook | Thời điểm chính | Điểm cần nhớ |
|---|---|---|
| `@BeforeAll` | Setup trước tests trong class | Có thể fail trước khi tạo test instance/inject dependencies |
| `@BeforeEach` | Setup trước từng test | Lỗi tại đây có thể ngăn test method chạy |
| `@Test` | Action/assertions | Không chạy nếu setup abort |
| `@AfterEach` | Teardown từng test | Không nên giả định mọi resource đã được khởi tạo |
| `@AfterAll` | Teardown cấp class | Phải chịu được partial class setup |
| `BeforeEachCallback` | Extension setup | Có lifecycle riêng và ordering giữa extensions |
| `AfterEachCallback` | Extension teardown | Cẩn thận thứ tự với các extension khác |
| `TestExecutionExceptionHandler` | Ngoại lệ từ test method | Không bao quát mọi setup/context failure |
| `LifecycleMethodExecutionExceptionHandler` | Ngoại lệ từ lifecycle methods được hỗ trợ | Có thể xử lý lỗi @BeforeEach/@AfterEach; không bắt mọi lỗi third-party extension |
| `TestWatcher` | Theo dõi kết quả test ở thời điểm callback | Không đủ cho mọi setup/cleanup failure và có giới hạn theo JUnit version/lifecycle |

**Không áp dụng một cam kết “@AfterEach luôn cứu được mọi setup failure”**: nếu JVM crash, container bị kill, class initialization fail, extension chain bị hỏng hoặc Spring context không tạo, nhiều hook không thể chạy. Thiết kế nhiều lớp bằng chứng: test-level, class-level và CI runner-level.

### Thứ tự các callback quan trọng

Jupiter có quy tắc wrapping cho extension callbacks và lifecycle; nhưng thứ tự thực tế còn liên quan registration, Spring extension, container extension và resource ownership. Không nên assume “TestWatcher chạy trước khi Testcontainers stop” nếu chưa kiểm chứng. Khi cần chụp state trước teardown, **đặt collector trong owner của resource** hoặc có một explicit cleanup stage được kiểm thử.

## 14. `TestWatcher` hữu ích nhưng không phải cứu hộ toàn năng

Một extension đơn giản:

```java
class FailureReporter implements TestWatcher {

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        String label = context.getDisplayName();
        System.err.println(
            "TEST FAILED " + label + ": "
                + cause.getClass().getSimpleName()
        );
    }
}
```

`TestWatcher` có thể phục vụ metadata/reporting; tuy nhiên không nên dựa hoàn toàn vào callback này để:

- Chụp container đã dừng sau teardown.
- Bắt mọi lỗi `@BeforeAll`, `@BeforeEach` hoặc context startup.
- Chuyển trạng thái FAIL thành PASS/FAIL mới bằng cách ném exception trong watcher.
- Dựa trên DI field chưa được khởi tạo.
- Bảo đảm watcher luôn nhận failure khi test instance lifecycle hoặc extension ordering thay đổi.

**Một collector muốn giữ bằng chứng lúc setup fail phải có điểm thu thập ở chính setup boundary**, ví dụ wrapper quanh quá trình start resource hoặc JUnit lifecycle exception handler thích hợp. TestWatcher là lớp **bổ sung**, không phải bảo hiểm duy nhất.

## 15. Partial setup: tài nguyên nào đã tạo thì tài nguyên ấy phải có owner

Ví dụ setup:

```text
1. Start PostgreSQL: SUCCESS
2. Start Kafka: SUCCESS
3. Start WireMock: FAIL (port conflict)
4. Build Spring ApplicationContext: NOT RUN
5. Execute @Test: NOT RUN
```

Nếu code chỉ đăng ký teardown sau khi cả ba `start()` thành công, PostgreSQL và Kafka có thể còn chạy, mất log và rò tài nguyên.

### Pattern: resource scope sở hữu từng phần

```java
final class IntegrationRig implements AutoCloseable {

    private PostgreSQLContainer<?> postgres;
    private WireMockServer provider;

    static IntegrationRig start() throws Throwable {
        IntegrationRig rig = new IntegrationRig();
        Throwable primary = null;

        try {
            rig.postgres =
                new PostgreSQLContainer<>("postgres:16-alpine");
            rig.postgres.start();

            rig.provider = new WireMockServer(
                wireMockConfig().dynamicPort()
            );
            rig.provider.start();

            return rig;
        } catch (Throwable startupFailure) {
            primary = startupFailure;
            rig.captureAvailableEvidence(startupFailure);

            try {
                rig.close();
            } catch (Throwable cleanupFailure) {
                primary.addSuppressed(cleanupFailure);
            }
            throw primary;
        }
    }

    void captureAvailableEvidence(Throwable cause) {
        // Best effort. Catch/report errors per evidence source.
        // Do not throw and replace startupFailure.
    }

    @Override
    public void close() throws Exception {
        Exception cleanupFailure = null;

        if (provider != null) {
            try {
                provider.stop();
            } catch (Exception ex) {
                cleanupFailure = ex;
            }
        }

        if (postgres != null) {
            try {
                postgres.stop();
            } catch (Exception ex) {
                if (cleanupFailure == null) {
                    cleanupFailure = ex;
                } else {
                    cleanupFailure.addSuppressed(ex);
                }
            }
        }

        if (cleanupFailure != null) {
            throw cleanupFailure;
        }
    }
}
```

Đây là **khung minh họa**: imports, `wireMockConfig`, lifecycle và error capture implementation cần bổ sung. Một container `start()` có thể throw trước khi handle đầy đủ; `captureAvailableEvidence` phải chấp nhận trường hợp không có ID/log. Resource đóng **ngược thứ tự acquire** trong ví dụ: provider rồi postgres. Nếu một `stop()` ném `Error` thay vì `Exception`, helper minh họa không bắt; test harness chuyên dụng có thể bổ sung policy cho fatal failures nhưng không nên giấu chúng.

### Điều quan trọng ở mẫu trên

- Gán resource vào field trước khi gọi `start()`.
- Capture trước khi `stop()`.
- Thử đóng các resources đã bắt đầu/kịp tạo dù bước tiếp theo fail.
- Giữ startup failure làm primary, cleanup failure là suppressed.
- Không truy cập `ApplicationContext` nếu chưa được tạo.

## 16. Khi `@BeforeEach` thất bại, fixture phải biết state chưa khởi tạo

Một `@AfterEach` kiểu:

```java
@AfterEach
void tearDown() {
    consumer.stop();
    provider.resetAll();
    jdbc.execute("TRUNCATE TABLE orders");
}
```

có thể ném `NullPointerException` nếu `consumer` chưa tạo được, hoặc xóa bằng JDBC khi datasource chưa kết nối. Nó còn xóa mất bằng chứng trước khi capture.

### Một fixture an toàn hơn

```java
final class ScenarioResources {

    private AutoCloseable consumerHandle;
    private WireMockServer payment;
    private UUID operationId;

    void setConsumerHandle(AutoCloseable handle) {
        this.consumerHandle = handle;
    }

    void setPayment(WireMockServer server) {
        this.payment = server;
    }

    void setOperationId(UUID id) {
        this.operationId = id;
    }

    void snapshotBeforeCleanup() {
        // Check resource availability, capture each source safely.
    }

    void cleanup() throws Exception {
        Exception failure = null;

        if (consumerHandle != null) {
            try {
                consumerHandle.close();
            } catch (Exception ex) {
                failure = ex;
            }
        }

        if (payment != null) {
            try {
                payment.stop();
            } catch (Exception ex) {
                if (failure == null) failure = ex;
                else failure.addSuppressed(ex);
            }
        }

        if (failure != null) throw failure;
    }
}
```

Bổ sung state ownership/ordering ở ứng dụng thực. **Đừng coi `null` là “not applicable” nếu setup đáng ra phải tạo resource**: report ghi rõ resource missing ở phase nào. Chỉ dùng null-check để cleanup không tự phá dữ liệu, không để test pass khi setup không đầy đủ.

## 17. Một test có thể ghi lại primary mà không làm JUnit che mất nó

Khi test method sở hữu toàn bộ test-specific resources, có thể dùng trực tiếp `try-with-resources`:

```java
@Test
void orderCreationPreservesEvidenceOnFailure()
        throws Exception {

    try (ScenarioHarness scenario = ScenarioHarness.open()) {
        scenario.seedCommittedFixture();
        scenario.executeOrderApi();

        try {
            scenario.assertOrderAndOutbox();
        } finally {
            scenario.snapshotSafely();
        }
    }
}
```

`ScenarioHarness` là abstraction test tự định nghĩa. `snapshotSafely()` cần **không throw thay primary assertion**; có thể ghi capture errors vào collector. `close()` của `AutoCloseable` khi ném exception sẽ được Java attach suppressed vào lỗi từ body theo try-with-resources.

### Hạn chế cần nêu rõ

Nếu `ScenarioHarness.open()` ném trước khi trả về object, `try-with-resources` chưa sở hữu resource ấy và không gọi `close()`. Vì vậy factory `open()` phải tự có `try/catch` để chụp evidence và dọn những phần đã khởi tạo, giống `IntegrationRig.start()` ở mục trước.

Nếu `snapshotSafely()` thực sự throw từ finally, nó có thể che assertion; tên “safely” không thay việc triển khai đúng.

## 18. Thiết kế guard cho evidence capture: cố gắng hết, không ngừng ở nguồn đầu

Một report collector tốt có danh sách sources và xử lý từng source độc lập:

```java
@FunctionalInterface
interface EvidenceProbe {
    void capture() throws Exception;
}

static void collectProbe(
        String name,
        EvidenceProbe probe,
        List<String> diagnostics) {

    try {
        probe.capture();
        diagnostics.add(name + "=CAPTURED");
    } catch (Exception error) {
        diagnostics.add(
            name + "=FAILED_TO_CAPTURE:"
                + error.getClass().getSimpleName()
        );
    }
}
```

`collectProbe` ghi trạng thái nhưng **không đủ một mình**: cần lưu exceptions/cause vào artifact đã sanitize (không chỉ class name). Sau đó gọi độc lập:

```java
List<String> diagnostics = new ArrayList<>();

collectProbe(
    "http", () -> evidence.captureHttp(), diagnostics
);
collectProbe(
    "postgresql", () -> evidence.captureDatabase(), diagnostics
);
collectProbe(
    "wiremock", () -> evidence.captureProvider(), diagnostics
);
collectProbe(
    "kafka", () -> evidence.captureKafka(), diagnostics
);
collectProbe(
    "container", () -> evidence.captureContainerLogs(), diagnostics
);
```

Nếu database đang down, `captureDatabase()` fail nhanh theo timeout, còn HTTP/provider/container evidence vẫn được ghi. Không dùng một transaction ôm toàn bộ probes: nó có thể treo và làm mất cả bundle.

### Ghi kết quả atomically khi khả thi

Nếu file artifact được tạo trong test harness, có thể ghi dữ liệu vào file tạm **trong cùng thư mục** rồi atomic move/replace theo khả năng filesystem, bảo đảm reader không thấy JSON dở dang. Không nên giả định `ATOMIC_MOVE` luôn được hỗ trợ trên mọi CI filesystem; fallback phải ghi trạng thái lỗi rõ. Nếu runner bị kill ngay trước flush/sync, không thể bảo đảm artifact đã durable; CI-level stdout vẫn là tuyến dự phòng.

## 19. PostgreSQL: chụp dữ liệu đúng operation trước khi xóa

Một test checkout có `operationId=R`. Bản chụp SQL nên lọc đúng phạm vi:

```sql
SELECT order_id, tenant_id, request_id,
       status, total_amount, created_at
FROM orders
WHERE request_id = :operationId;

SELECT event_id, aggregate_id, event_type,
       created_at, published_at
FROM outbox_event
WHERE payload->>'operationId' = :operationId;

SELECT event_id, consumer_name, processed_at
FROM consumed_event
WHERE event_id IN (
    SELECT event_id FROM outbox_event
    WHERE payload->>'operationId' = :operationId
);
```

Các tên bảng/cột là ví dụ thiết kế, không phải schema có sẵn trong project. Query thực cần prepared parameters, schema phù hợp, quyền read-only và giới hạn dữ liệu. Nếu `outbox_event.payload` không chứa `operationId`, dùng aggregate ID/correlation key được lưu thực tế; không thêm dữ liệu sản xuất chỉ vì snapshot thuận tiện nếu privacy policy không cho phép.

### Không nhầm query fail với zero rows

Nếu PostgreSQL connection refused, kết quả là `FAILED_TO_CAPTURE`. Không được viết:

```java
long count;
try {
    count = queryOrderCount();
} catch (SQLException ex) {
    count = 0; // SAI: biến outage thành "không có order".
}
```

Thay vào đó ghi lỗi kết nối và giữ nguyên primary assertion. Nếu test đang khẳng định không có order sau rollback, một DB outage làm assertion **không xác minh được**, không được coi là PASS.

### Đọc sau commit

Trong test dùng `@SpringBootTest(RANDOM_PORT)`, HTTP server xử lý ở thread/transaction khác. `@Transactional` trên test thread không rollback dữ liệu server. Query sau response nên dùng connection đã thấy committed state. Không chỉ đọc entity từ JPA first-level cache: nó có thể phản ánh unflushed/uncommitted changes.

## 20. Tái dựng transaction boundary sau setup failure

Khi migration fail trước application startup, test không có repository injected. Điều vẫn có thể giữ:

- Flyway/Liquibase migration name/version và SQLSTATE được sanitize.
- PostgreSQL container logs/startup output.
- Spring bean creation exception chain.
- Config profile, container image/tag, driver version.
- Phase: `DATABASE_STARTED` nhưng `SCHEMA_NOT_READY`.
- Các IDs tài nguyên đã tạo để dọn.

Không nên cố gọi `jdbc.query(...)` từ `@AfterEach` nếu `@Autowired JdbcTemplate` chưa được inject. Bằng chứng setup thuộc owner của Spring context/test runtime/CI; không thuộc một bean mà context chưa tạo.

### Khi migration đã thay đổi một phần schema

Nếu tool migration/DDL có semantics transaction khác nhau, không mặc định mọi bước rollback. Chỉ test truy vấn schema state khi connection còn khả dụng, phân biệt ứng dụng schema không sẵn sàng với “business data rỗng”. Đừng tự xóa schema đang cần điều tra trước khi lưu log version history.

## 21. WireMock: giữ journal và stub state trước `resetAll()`

WireMock giúp mô phỏng HTTP dependency qua socket thật. Hai nguồn bằng chứng:

1. **Request journal:** requests nào đến endpoint, headers/body theo chính sách redaction.
2. **Stub mappings/scenario state:** response đã cấu hình, 503/timeout/sequence nào được kích hoạt.

```java
List<ServeEvent> events = payment.getAllServeEvents();

List<String> paths = events.stream()
    .map(e -> e.getRequest().getUrl())
    .toList();

assertThat(paths)
    .contains("/authorizations");
```

Đoạn Java minh họa API WireMock ở phiên bản hỗ trợ `getAllServeEvents()`; property/method access có thể khác theo version. Khi xuất journal, không ghi thẳng authorization header hoặc card payload; tạo bản sanitized có event ID, method, URL path, status/timing và idempotency key đã hash nếu cần.

### Cleanup đúng thứ tự

```text
1. Snapshot request journal and scenario mappings.
2. Snapshot fake provider ledger if stateful.
3. Restore proxy faults if any.
4. Reset journal/stubs.
5. Stop fake server when owner lifecycle requires.
```

Nếu `resetAll()` fail, vẫn có thể thử `stop()`; lưu hai lỗi riêng. Nếu collector chỉ chụp sau `resetAll()` thì kết luận “zero calls” không có ý nghĩa.

### Shared WireMock giữa tests song song

Không reset global journal của tests khác. Dùng server riêng per test/class hoặc filter theo correlation/idempotency key và kiểm soát lifecycle. Test evidence không được gây race với tests đang chạy khi chụp hoặc xóa journal.

## 22. Kafka: những bằng chứng dễ biến mất trong cleanup

Kafka integration thường có:

- Topic/partition/offset của event vừa publish.
- Producer ACK/RecordMetadata nếu đã nhận.
- Consumer group assignment và committed offset.
- Inbox/projection row do consumer commit.
- Dead-letter topic hoặc retry topic.
- Consumer error handler logs/rebalance status.

Một cleanup vội:

```text
delete test topic
close consumer
truncate projection
collect evidence
```

sẽ phá nguồn quan sát. Thay vào đó:

- Chụp `eventId`/`operationId` liên quan.
- Query projection/inbox sau commit, trước truncate.
- Nếu muốn đọc broker record, dùng consumer/assignment được cô lập; không commit offset của business group chỉ để capture.
- Ghi DLT/retry state có liên quan.
- Sau đó mới đóng consumer/delete topic nếu test sở hữu nó.

### Phân biệt delivery và effect

Một event E có thể được publish hai lần do outbox relay retry. Evidence hợp lệ có thể là:

```text
outbox intention E:          1
Kafka transport records E:   2
consumer attempts:           2
inbox marker E:              1
business projection effect:  1
```

Đừng coi event count trên broker `2` là bug nếu contract at-least-once. Ngược lại, Kafka committed offset tiến không chứng minh projection đã commit. Snapshot cả event identity và business row.

### Broker chưa khởi động

Khi Kafka container fail lúc setup, không thể query consumer lag/DLT. Lưu Testcontainers exception, startup log, image/port/advertised listeners đã sanitize; status `UNAVAILABLE` cho broker state, và giữ JUnit XML với setup failure.

## 23. Spring TestContext: context chưa khởi tạo thì tránh phụ thuộc bean

Các lỗi trước `@Test`:

- Không tìm thấy bean hoặc bean cycle.
- `DataSource` không lấy được connection.
- Flyway migration syntax error.
- Security/client config sai.
- Test property động trỏ tới container port đã đóng.
- Bean initialization làm remote call khi dependency chưa ready.

Nếu một evidence extension được viết bằng cách inject `@Autowired OrderRepository`, nó có thể không chạy vì chính context đã fail. Thiết kế **hai tầng**:

1. **Outside-context evidence:** runner metadata, exception/cause chain, Testcontainers logs, static test harness status.
2. **Inside-context evidence:** JdbcTemplate, repositories, Micrometer metrics, HTTP clients, Kafka listeners khi context đã sẵn sàng.

Không cố khởi tạo một Spring context thứ hai trong cleanup để thu log của context cũ; điều đó có thể thay đổi resource state, gây port conflict và kéo dài CI mà vẫn không phục hồi được evidence ban đầu.

### Dynamic properties và context cache

`@DynamicPropertySource` phải trỏ tới tài nguyên còn sống trong đúng lifecycle. Nếu WireMock/Kafka server dừng sau class A nhưng Spring context cache được tái sử dụng cho class B, client có thể vẫn giữ URL cũ. Khi lifecycle khác nhau, dùng `@DirtiesContext` khi cần, hoặc tổ chức shared container lifecycle đồng bộ với cache. Hãy lưu property name và masked host/port để điều tra; không log URL chứa credentials.

## 24. Testcontainers: startup evidence và container logs

`@Container` quản lý startup/stop, nhưng có trường hợp container chưa ready và test body không được chạy. Để giữ bằng chứng tốt:

- Pin image/tag phù hợp với build.
- Ghi Docker availability/test environment status.
- Ghi container logical name và available container ID khi có.
- Giữ startup exception/cause chain và wait-strategy message.
- Capture logs khi handle cho phép, trước khi container bị gỡ.
- Phân biệt container chưa tạo ID với container đã start nhưng readiness fail.
- Không đọc log vô hạn; bounded tail, max bytes và redact secrets.
- Nếu nguyên nhân là Docker/quyền truy cập, báo setup blocker thay vì business failure.
- Không tái sử dụng container state từ test khác không có isolation.

### Tính thật của readiness

Database container `isRunning()` không chứng minh migration đã chạy, datasource đã connect hoặc business write hoạt động. Vì vậy nếu test fail setup ở bước schema, evidence nên ghi `CONTAINER_RUNNING` và `SCHEMA_FAILED` là hai trạng thái khác nhau. Đừng chụp mỗi “container xanh” và tuyên bố test harness sẵn sàng.

## 25. Race giữa snapshot và hệ thống đang xử lý

Một consumer có thể đang xử lý event E khi test assertion fail. Snapshot ở các thời điểm khác nhau có thể thấy:

```text
T0 HTTP 201
T1 Outbox event E committed
T2 Assertion of projection fails (too early)
T3 Snapshot DB: projection missing
T4 Consumer commits projection E
T5 Snapshot Kafka group: offset advanced
```

Đây không nhất thiết là bug nhất quán dữ liệu; có thể là lỗi test đã assert quá sớm so với eventual consistency contract.

### Chiến lược tránh suy luận sai

1. Ghi `captureAt` và `observedPhase` cho mỗi source.
2. Chỉ assert synchronous DB state ngay sau response nếu contract yêu cầu.
3. Với async effect, đợi terminal state bằng Awaitility trước khi kết luận thất bại.
4. Khi timeout, chụp state **tại deadline** cùng eventId và pending queues.
5. Nếu phải snapshot nhất quán một thời điểm, dùng test-only pause/barrier có kiểm soát, tránh “stop mọi container” bất chấp transaction đang mở.
6. Không gộp nhiều nguồn trong một “global exact snapshot” giả tạo; DB/Kafka/provider không chia sẻ một transaction.

Evidence là dữ liệu quan sát tại các mốc cụ thể. Report phải tránh biến “projection chưa thấy ở T3” thành “event chắc chắn mất vĩnh viễn”.

## 26. Timeout và budget cho việc thu thập bằng chứng

Nếu test đã fail vì PostgreSQL timeout, collector lại query DB không timeout, suite có thể treo dài và CI kill job trước khi kịp upload artifacts.

### Phân bổ budget minh họa

| Probe | Deadline ví dụ | Fallback khi vượt |
|---|---:|---|
| HTTP response snapshot | 0.5 giây | Giữ in-memory fields sẵn có |
| JDBC read-only query | 2 giây | Record query timeout, không mặc định zero rows |
| WireMock journal | 1 giây | Container/app logs |
| Kafka metadata/group | 2 giây | Producer/consumer logs và event IDs |
| Container logs | 2 giây hoặc số byte tối đa | Last known startup log |
| Cleanup từng resource | 3 giây | Report leaking resource, escalate |
| Artifact flush | Theo CI policy | Console fallback |

Đây chỉ là **giá trị minh họa**, không phải universal defaults. Budget phải dựa trên môi trường thực, số nguồn và deadline CI. Tổng capture+cleanup phải có giới hạn, nhưng không dùng timeout quá ngắn tạo false-negative vì CI quá tải.

### Không dùng một global lock cho toàn evidence collector

Khi một query chờ connection pool, nguồn khác như HTTP in-memory snapshot vẫn phải được ghi. Independent probes và bounded timeouts giúp giữ được phần bằng chứng còn có thể thu.

## 27. Cleanup cũng có thể làm thay đổi trạng thái sản phẩm

Cleanup không phải thủ tục vô hại:

- Xóa order trong khi Kafka consumer sắp tạo projection → orphan row.
- Reset WireMock làm request retry đang bay nhận 404 → test khác fail.
- Stop Kafka consumer trước khi commit offset → record replay.
- Cancel future không đúng → background thread tiếp tục ghi database sau test.
- Truncate một bảng trong khi nhiều tests dùng chung schema → mất dữ liệu.
- Drop container/scheme trong khi Spring context vẫn cached → connection errors ở class sau.

### Cleanup nên có hợp đồng riêng

- Resource do test nào sở hữu?
- Khi nào được phép dọn?
- Async workers đã terminal/quiescent chưa?
- Dọn theo reverse acquisition order có hợp lý không?
- Cleanup idempotent không (gọi hai lần có phá khác biệt)?
- Cleanup failure ảnh hưởng tests khác thế nào?
- Evidence đã chụp **trước** khi destructive cleanup chưa?
- Sau cleanup còn leakage nào cần report?

Không thực thi `DELETE ALL FROM orders` trong môi trường tích hợp chia sẻ. Dùng test scope/UUID/schema/container riêng; nếu test fail cleanup vẫn bảo toàn thông tin resource còn sót để pipeline có thể dọn ở cấp cao hơn.

## 28. Một `CleanupReport` tách lỗi sản phẩm và lỗi dọn dẹp

Ví dụ record minh họa:

```java
record CleanupStep(
    String resource,
    String action,
    boolean succeeded,
    String failureType
) {}

record CleanupReport(
    String testId,
    List<CleanupStep> steps,
    boolean complete
) {}
```

Report có thể cho biết:

```json
{
  "testId": "OrderIT.sameKeyRetries",
  "complete": false,
  "steps": [
    {
      "resource": "kafka-consumer-evidence-it",
      "action": "close",
      "succeeded": true,
      "failureType": null
    },
    {
      "resource": "wiremock-payment",
      "action": "stop",
      "succeeded": false,
      "failureType": "IOException"
    },
    {
      "resource": "postgres-evidence-it",
      "action": "stop",
      "succeeded": true,
      "failureType": null
    }
  ]
}
```

Khi dọn lỗi, nên giữ original exception stack trong restricted artifact, và chỉ đưa loại lỗi đã sanitize vào summary công khai. Một cleanup report thất bại **không được** biến assertion failure ban đầu thành “chỉ lỗi cleanup” trong dashboard.

## 29. CI: giữ artifact dù test task trả exit code khác 0

Ví dụ workflow GitHub Actions minh họa:

```yaml
name: integration-tests
on:
  pull_request:
  workflow_dispatch:

jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run integration tests
        run: ./gradlew integrationTest

      - name: Upload test reports and evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-evidence
          path: |
            **/build/test-results/**
            **/build/reports/tests/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 7
```

Đây là ví dụ **khi dự án có Gradle task `integrationTest`**. Nếu chỉ có `test` hoặc Maven Failsafe, cần đổi command và paths theo build thực. Không chạy workflow này trong bước soạn tài liệu.

### Vì sao `if: always()` quan trọng?

Nếu lệnh test fail, bước upload theo mặc định có thể bị skip khi không có điều kiện phù hợp. `if: always()` cho phép thực hiện bước upload trong nhiều trường hợp failure. **Không bảo đảm** artifact luôn có khi job bị hủy trước khi bước upload chạy, runner mất máy, quyền upload bị từ chối hoặc file chưa từng được tạo.

### Quy tắc CI đáng tin

- Test command phải trả exit code thất bại khi assertions/setup/cleanup fail.
- Upload artifacts nên chạy dù test task fail.
- Đừng `continue-on-error: true` để che test failure chỉ nhằm giữ workflow xanh.
- Nếu cần tiếp tục upload, dùng điều kiện ở **upload step**, không chuyển test outcome thành pass.
- Có giới hạn retention/size và access permissions theo policy.
- Ghi tên run + attempt để tránh nhầm artifacts từ lần rerun.
- Nếu upload thất bại, vẫn giữ exit code test và cảnh báo rõ artifact unavailable.
- Kiểm tra JUnit XML có test cases được discovery, không coi report rỗng là suite pass.

## 30. JUnit XML và báo cáo lỗi lifecycle

JUnit XML do Gradle/Maven test runner tạo là bằng chứng quan trọng vì setup failure thường vẫn được ghi nhận ở runner level. Tuy nhiên, cách trình bày `@BeforeAll`, test aborted, setup errors và suppressed exceptions có thể khác theo runner/version.

### Điều nên kiểm tra

- Test/task có thực sự được chạy và được discovery?
- `tests`, `failures`, `errors`, `skipped` có số lượng phù hợp?
- Lỗi setup/cleanup xuất hiện rõ với full cause chain?
- Suppressed cleanup failures có trong stack trace hoặc artifact riêng?
- Khi JVM/process chết đột ngột, XML có thể thiếu/cụt hay không?
- Console/test task có báo process exit code và cuối cùng đã run bao nhiêu tests?

Không viết parser CI phụ thuộc cố định mọi setup failure sẽ thành một testcase `<error>` theo cùng format; JUnit platform, Gradle và Maven có khác biệt. Khi cần điều kiện “không có required IT được chạy”, kiểm tra task discovery và report thực tế.

## 31. Bảo mật dữ liệu khi capture thất bại

Một integration test chạy authentication, payments và database có thể chụp dữ liệu nhạy cảm:

| Nguồn | Rủi ro | Biện pháp |
|---|---|---|
| HTTP headers | Bearer token, session cookie | Mask hoặc bỏ hẳn |
| JSON body | PII, card data, địa chỉ | Whitelist fields, sample tối thiểu |
| JDBC rows | Customer names/email/payment refs | Query theo ID, redact columns |
| Connection URL | DB password, user/password query params | Sanitize trước khi ghi |
| Kafka payload | PII/events của test khác | Filter event ID, redact payload |
| Container env | Secrets trong environment variables | Không dump toàn bộ env |
| Exception/log | Stack trace chứa URLs/token values | Sanitized copy ở public artifact |
| CI artifact | Retention quá dài, quyền xem rộng | Limited access và expiration |

**Không vì “giữ tất cả bằng chứng” mà dump secrets.** Test evidence nên giữ IDs, event types, counts, status codes và business fields không nhạy cảm; thông tin private nếu thật sự cần phải ở restricted storage theo policy.

### Tránh phá bằng chứng do redaction thất bại

Nếu sanitizer fail, không tự upload raw payload với hy vọng “tốt hơn mất bằng chứng”. Ghi status `REDACTION_FAILED`, giữ safe metadata và failure cause; chặn xuất raw file. Secret leaks là sự cố bảo mật độc lập với test failure.

## 32. Trường hợp process bị kill: không phải mọi hook đều chạy

Các tình huống:

- JVM `System.exit(...)` hoặc crash native.
- Out-of-memory cực nặng.
- Runner/cgroup OOMKill.
- CI timeout cắt process.
- Máy chủ Docker mất kết nối.
- Job bị người dùng cancel trong lúc setup.

Khi đó `@AfterEach`, `@AfterAll`, shutdown hooks hoặc reporter extension **có thể không chạy**. Thiết kế tuyến dự phòng:

1. Ghi console structured checkpoints từ đầu test run.
2. Tạo manifest sớm khi writer sẵn sàng.
3. Flush incremental evidence tại các boundary quan trọng nếu chi phí hợp lý.
4. Để test runner/platform giữ stdout/stderr và exit reason.
5. Có bước CI upload “always” khi job còn đủ điều kiện chạy.
6. Đặt timeout/limits hợp lý để tránh mất mọi log do tiến trình bị kill.
7. Khi không có artifact, báo `MISSING_DUE_TO_PROCESS_TERMINATION` nếu có bằng chứng, không suy đoán kết quả test.

Không thể hứa mọi evidence tồn tại sau một hard kill; mục tiêu là **giảm khoảng mất dấu** và minh bạch giới hạn.

## 33. Phân biệt cleanup failure với flaky test

Một test pass business assertions nhưng `WireMockServer.stop()` fail có thể để cổng bận và làm test tiếp theo fail. Vì vậy:

- Cleanup failure là failure thực của test harness, không nên chỉ in warning nếu nó ảnh hưởng isolation.
- Có thể retry **cleanup idempotent** với deadline hữu hạn nếu lỗi transient và contract cho phép.
- Không retry một lệnh xóa dữ liệu không an toàn hoặc dọn vượt resource scope.
- Ghi cả initial cleanup error và final status, không xóa dấu vết chỉ vì retry sau thành công.
- Nếu resource leak có thể ảnh hưởng các tests khác, quarantine fixture/container hoặc dừng suite thay vì tiếp tục với trạng thái bẩn.
- Nếu cleanup failure chỉ là idempotent “already stopped” được contract chấp nhận, phân loại là expected/no-op nhưng vẫn có diagnostics nếu cần.

**Không coi rerun tự động làm bằng chứng test đầu tiên không có bug.** Lần rerun có thể chạy với state khác; giữ artifacts của từng attempt, phân biệt `runId` và `attemptId`.

## 34. Failure-injection test của chính test harness

Một hệ thống lưu bằng chứng cần được kiểm chứng chứ không chỉ “được tin là hoạt động”.

### Ma trận fault injection

| Inject lỗi ở đâu | Expected test outcome | Evidence tối thiểu | Cleanup |
|---|---|---|---|
| PostgreSQL startup | SETUP_ERROR | Startup cause + container/runner logs | Stop partial resources |
| Kafka readiness | SETUP_ERROR | Listener/broker diagnostics | Close resources đã tạo |
| Spring context bean creation | SETUP_ERROR | Context exception chain | Container owner cleanup |
| `@BeforeEach` fixture insert | SETUP_ERROR | SQL/fixture IDs, phase reached | Partial cleanup không NPE |
| Test assertion | FAIL | Assertion expected/actual + DB/provider snapshot | Cleanup theo scope |
| JDBC evidence query | FAIL + PARTIAL_EVIDENCE | Query error và evidence nguồn khác | Tiếp tục cleanup |
| WireMock journal capture | FAIL + PARTIAL_EVIDENCE | Capture failure, DB/HTTP còn lại | Không che primary |
| `@AfterEach` cleanup | CLEANUP_ERROR | Cleanup exception + trước đó evidence | Thử cleanup resources khác |
| `@AfterAll` container stop | CLEANUP_ERROR | Container failure metadata | Report leak / ownership |
| CI upload | FAILED/UNKNOWN evidence | Console/test XML nếu có | Không chuyển test PASS |
| JVM abrupt kill | Process failure | Runner exit/log checkpoints | Hooks không bảo đảm |

### Chạy riêng harness tests

Không cần khiến mọi pull request phải crash Kafka process trong mỗi test method. Có thể tách nhóm resilience/harness-verification theo schedule hoặc pipeline riêng, nhưng **ít nhất** nên có unit/integration tests cho collector/cleanup aggregator và một số setup/teardown failure windows quan trọng.

## 35. Ví dụ end-to-end: assertion lỗi và cleanup cũng lỗi

Giả định test checkout:

- API trả 201, nhưng provider fake ledger có **hai** authorizations cho cùng operationId.
- Assertion phát hiện expected 1, actual 2.
- Evidence collector query DB/outbox và request journal.
- `payment.stop()` ném IOException vì socket failure.

### Kết quả đúng

```text
PRIMARY FAILURE:
  AssertionError: expected 1 authorization, found 2
  testId: checkout-idempotency-IT
  operationId: K

EVIDENCE:
  http.status=201
  orders.rows=1
  outbox.events=1
  provider.httpAttempts=2
  provider.ledgerAuthorizations=2
  kafka.capture=UNAVAILABLE (broker not in scenario)

SECONDARY FAILURE:
  IOException: payment fake-server cleanup failed
  attached as suppressed or reported separately

FINAL RESULT:
  TEST=FAIL
  CLEANUP=FAILED
  EVIDENCE=PARTIAL/CAPTURED according to probes
```

**Sai:** chỉ báo IOException cleanup và không còn ledger vì reset sớm. **Sai:** catch cả assertion và IOException rồi return PASS. **Đúng:** giữ cả hai lỗi, bằng chứng ở nguồn độc lập và trạng thái CI failure.

## 36. Một collector nhỏ: API và transaction boundaries (khung)

Ví dụ các thành phần để xây trong **test code của dự án**, không phải thay cho cấu hình sẵn có:

```java
record EvidenceIdentity(
    String testId,
    UUID operationId,
    UUID eventId
) {}

record ProbeResult(
    String source,
    String status,
    String detail
) {}

interface EvidenceSink {
    void write(
        EvidenceIdentity identity,
        ProbeResult probe
    ) throws Exception;
}
```

Một probe database:

```java
ProbeResult captureOrders(
        JdbcTemplate jdbc,
        EvidenceIdentity identity) {

    try {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
              FROM orders
             WHERE operation_id = ?
            """,
            Long.class,
            identity.operationId()
        );

        return new ProbeResult(
            "postgres.orders",
            "CAPTURED",
            "rowCount=" + count
        );
    } catch (DataAccessException error) {
        return new ProbeResult(
            "postgres.orders",
            "FAILED_TO_CAPTURE",
            error.getClass().getSimpleName()
        );
    }
}
```

`JdbcTemplate`, `DataAccessException`, DTOs, schema và sink lifecycle là giả định; cần imports, parameter binding, redaction/structured error handling trong implementation thực. Khi database query thất bại, returning `FAILED_TO_CAPTURE` là đúng; returning `CAPTURED: rowCount=0` là sai.

### Sink không được làm test pass giả

Nếu `EvidenceSink.write` không ghi được file vì disk full, report capture failure và giữ primary. Nếu test business pass nhưng policy yêu cầu artifact mandatory, test/harness có thể đánh dấu infrastructure failure thay vì PASS. Hãy định nghĩa quy tắc này trước, không tự động swallow mọi lỗi ghi file.

## 37. Tái hiện lỗi bằng metadata, không lưu mọi dữ liệu thô

Một artifact hữu dụng cho việc tái hiện gồm:

- Test class/method, code revision/build version.
- JDK, framework, PostgreSQL/Kafka container image tags.
- Random seed nếu fixture dùng dữ liệu random có thứ tự.
- Test run ID/attempt, tenant/test namespace.
- Operation ID, order ID, event ID và provider reference đã sanitize.
- Feature flags và cấu hình phi nhạy cảm liên quan.
- Fault injection type/activation time.
- Synchronous vs asynchronous completion deadline.
- Expected/actual assertion chi tiết.
- Cleanup outcome và tài nguyên còn tồn tại.

Không cần lưu toàn DB dump để tái hiện một double charge; tốt hơn là business IDs, dữ liệu đã sanitize, schema version và request timeline. Artifact quá lớn có thể làm bước upload fail và khiến mất cả thông tin quan trọng.

### Tránh hard-code clock không đúng

Dùng `Instant`/UTC cho capture timestamps; đo latency bằng monotonic timer khi phù hợp. Không dùng thời gian từ hai máy khác nhau để kết luận thứ tự tuyệt đối nếu không có đồng bộ clock được bảo đảm. Correlation IDs và sequence/event metadata thường đáng tin hơn để xác định luồng.

## 38. Bài thực hành A: setup lỗi trước `@Test`

**Bối cảnh:** `OrderEvidenceIT` dùng PostgreSQL Testcontainers và Spring Boot migration.

**Given:** một migration intentionally invalid chỉ bật trong test profile đặc biệt, hoặc PostgreSQL startup bị fault injection có kiểm soát.

**When:** Spring context không khởi tạo xong.

**Then:**

1. Test task trả nonzero/SETUP_ERROR, không báo PASS.
2. JUnit/runner logs giữ bean/migration root cause chain.
3. Evidence manifest ghi phase đạt tới, PostgreSQL ready/unavailable.
4. Container startup logs được lưu nếu handle cho phép.
5. Không gọi repository bean chưa được tạo.
6. Đóng được resources đã khởi tạo; nếu cleanup fail, lưu secondary failure.
7. CI vẫn cố upload JUnit XML/console/evidence với policy phù hợp.

**Bằng chứng không hợp lệ:** một file `orders-empty.json` được ghi chỉ vì không query được DB.

## 39. Bài thực hành B: assertion lỗi rồi provider cleanup lỗi

**Given:** API checkout có lỗi khiến provider fake ghi hai authorizations, HTTP trả 201.

**When:** JUnit assertion `authorizationCount == 1` thất bại; đồng thời test-only provider `close()` ném lỗi.

**Then:**

1. Primary failure vẫn là AssertionError về authorization count.
2. Provider ledger/journal chụp trước reset/stop.
3. PostgreSQL order/outbox snapshot được chụp nếu DB còn sống.
4. Cleanup failure được attach suppressed/record secondary.
5. Các tài nguyên độc lập khác vẫn được thử đóng.
6. Final test fail và cleanup fail được phân biệt.
7. CI artifact upload vẫn được thử khi test task fail.

**Nhiệm vụ mở rộng:** viết unit test cho `CleanupCollector` và xác minh thứ tự `snapshot → close provider → close PostgreSQL`, kể cả khi close provider throw.

## 40. Bài thực hành C: Kafka consumer chưa ready và timeout

**Given:** container Kafka đang start nhưng listener chưa được assigned partition.

**When:** test cố gửi event E và đợi projection, deadline hết.

**Then:**

- Error report chỉ ra listener assignment/group state nếu probe được.
- Không kết luận “consumer code làm mất record” khi topic/listener chưa ready.
- Kafka broker logs + available offset/metadata được chụp bounded.
- DB projection/inbox theo eventId E được chụp; nếu query không được, ghi failure-to-capture.
- Cleanup đợi hoặc dừng listener theo lifecycle đã định nghĩa, không truncate trước evidence.
- Nếu setup requirement của test là “listener assigned before action”, test nên fail ngay ở readiness barrier, không chạy test body trong điều kiện sai.

**Bài học:** evidence phải giúp phân biệt **test setup race** với **consumer business logic bug**.

## 41. Bài thực hành D: negative side effect và cleanup race

**Given:** payload không hợp lệ phải bị reject trước khi enqueue event.

**When:** API trả 400 và worker queue có thể còn đang xử lý một event từ lần chạy trước.

**Then:**

- Assertions filter theo `operationId` mới, không đếm toàn topic/table.
- Không có order/outbox/provider effect cho operationId này sau rejection boundary.
- Snapshot trước khi cleanup; không vì xóa queue mà làm test nhìn “không có event” sai.
- Nếu async processing có thể xảy ra sau response, chờ terminal/no-work condition hoặc use-case barrier trước absence conclusion.
- Cleanup không ảnh hưởng test khác chạy song song.

## 42. Phiếu bằng chứng dùng trong code review

| Boundary | Expected | Evidence source | Khi source fail | Khi cleanup fail |
|---|---|---|---|---|
| Runner/setup | Test suite được discovery | JUnit XML, setup cause | Report SETUP_ERROR | Preserve root cause |
| Spring context | Bean/migration ready | Startup logs/context status | Log exception chain | Không ép tạo context mới |
| HTTP | Status/body theo contract | Client snapshot | Ghi transport exception | Giữ response trước reset |
| PostgreSQL | Rows committed đúng | JDBC query theo operationId | FAILED_TO_CAPTURE, không count=0 | Query trước truncate/stop |
| Outbox | Durable publish intent | Outbox row/eventId | Snapshot unavailable | Không xóa trước capture |
| Kafka | Publish/consume đúng | Record metadata, group, inbox | Broker logs + source status | Snapshot trước delete topic |
| Payment | Authorization/void đúng | Fake provider ledger/journal | Provider unreachable + request info | Save journal trước stop |
| Retry/idempotency | Một logical effect | DB unique + ledger | Reconciliation pending | Không sinh key mới |
| Cleanup | Resource đã đóng | Cleanup report | Leak details | Continue independent actions |
| CI retention | Artifact có thể truy hồi | Upload result/URL | Upload failure | Test exit code vẫn đúng |

Trước khi merge, mỗi required evidence source nên có fallback rõ và chủ sở hữu cleanup xác định.

## 43. Checklist review trước khi merge

- [ ] Đã định nghĩa evidence contract cho setup/test/cleanup/CI?
- [ ] Có `runId`, `testId`, `operationId` hoặc `eventId` để correlation?
- [ ] Primary failure không bị cleanup/snapshot exception che?
- [ ] Cleanup errors được lưu suppressed/aggregated hoặc report secondary rõ?
- [ ] Nếu test body pass mà cleanup bắt buộc fail, JUnit vẫn fail?
- [ ] Resource ownership được đăng ký ngay khi acquire, kể cả partial setup?
- [ ] Setup failure có capture/log path không phụ thuộc Spring bean đã inject?
- [ ] Không giả định `TestWatcher` bắt mọi `@BeforeAll`/context failure?
- [ ] Snapshot chạy trước `resetAll`/TRUNCATE/stop/delete topic?
- [ ] Nếu một evidence probe fail, những probes độc lập còn lại vẫn chạy?
- [ ] Có deadline/row limit/log byte limit cho diagnostic probes?
- [ ] Query PostgreSQL theo operationId và đánh dấu FAILED_TO_CAPTURE đúng?
- [ ] Không biến DB inaccessible thành “zero rows” hoặc test PASS?
- [ ] Bằng chứng response khác invocation/transport/business effect?
- [ ] WireMock request journal được lưu trước khi reset, có redaction?
- [ ] Kafka eventId/offset/inbox/projection được phân biệt đúng?
- [ ] Outbox intent không bị coi là consumer completion?
- [ ] HTTP server/Kafka transaction không bị hiểu nhầm sẽ rollback theo JUnit?
- [ ] Async work có terminal boundary/barrier trước cleanup?
- [ ] Cleanup là idempotent hoặc có policy xử lý partial cleanup rõ?
- [ ] Không xóa/stop tài nguyên của tests khác đang chạy song song?
- [ ] Docker/Testcontainers setup error được phân biệt product assertion error?
- [ ] CI upload artifacts vẫn được cố gắng khi test task fail?
- [ ] Test exit code không bị ép PASS chỉ để upload logs?
- [ ] Có JUnit XML/console fallback khi application context không tạo?
- [ ] Hard process kill được nhận diện là giới hạn, không hứa hooks luôn chạy?
- [ ] Evidence manifest lưu source status CAPTURED/UNAVAILABLE/FAILED_TO_CAPTURE?
- [ ] Redaction chặn bearer tokens, secrets, payment/PII data?
- [ ] Có test injection riêng cho lỗi setup, snapshot và cleanup?
- [ ] Có thể tái hiện case thất bại với metadata/IDs đã sanitize?
- [ ] Không chạy test harness retry che mất artifacts từ attempt đầu?
- [ ] CI giữ bằng chứng theo retention và quyền truy cập phù hợp?

## 44. Câu hỏi tự kiểm tra

**1. Vì sao JUnit assertion failure có thể biến mất khỏi báo cáo?** Vì cleanup trong finally/@AfterEach ném lỗi khác hoặc evidence bị reset trước khi ghi; cần giữ primary và attach secondary.

**2. Có thể luôn query DB khi `@BeforeAll` thất bại không?** Không. Spring context/datasource có thể chưa được tạo; cần runner/container-level evidence.

**3. Vì sao `TestWatcher` không đủ?** Nó không bảo đảm bắt mọi setup/context/teardown failure hoặc chạy trước resource teardown; cần owner-level capture và lifecycle exception handling.

**4. Khi nào nên capture WireMock journal?** Trước reset/stop và trước khi một test khác dùng chung server thay đổi journal.

**5. Khi PostgreSQL query snapshot timeout, rowCount phải là bao nhiêu?** Không có giá trị quan sát hợp lệ; ghi FAILED_TO_CAPTURE, không gán 0.

**6. Lỗi cleanup có làm test fail nếu business assertions pass không?** Có nếu cleanup là phần bắt buộc của test lifecycle và resource leak/teardown failure không được policy coi là benign.

**7. `try-with-resources` làm gì nếu body và close đều throw?** Thường giữ exception từ body làm primary và attach close exception dưới suppressed.

**8. Vì sao resource phải được ghi nhận trước `start()`?** Vì start có thể fail sau khi đã tạo một phần resource và cần dọn/giữ logs.

**9. Có nên reset WireMock trước capture để test sạch hơn không?** Không. Reset có thể xóa requests chứng minh bug.

**10. Kafka producer ACK có chứng minh consumer commit DB không?** Không. Cần projection/inbox/offset assertions ở boundary sau.

**11. Vì sao một evidence collector không nên phụ thuộc hoàn toàn `@Autowired`?** Vì context startup failure khiến bean injection unavailable.

**12. CI bước upload có thể chạy sau Gradle test fail bằng cách nào?** Dùng upload step condition như `if: always()`, không che exit code của test.

**13. `if: always()` bảo đảm artifact tồn tại sau job bị hard-kill không?** Không. Runner có thể chết trước upload, artifact chưa được ghi hoặc upload bị lỗi.

**14. Vì sao cần bounded capture?** Để collector không treo khi dependency đang down và khiến CI kill trước khi lưu mọi nguồn khác.

**15. Cleanup nên làm gì khi stop WireMock fail nhưng PostgreSQL còn cần stop?** Ghi lỗi WireMock, tiếp tục stop PostgreSQL nếu an toàn, rồi aggregate/report.

**16. Khi test rollback database, payment ngoài vẫn còn authorization thì sao?** Cần evidence provider và compensation/reconciliation; DB rollback không undo remote effect.

**17. Negative assertion “không có row” ngay sau 202 có đủ không?** Không khi worker async chưa xong; cần terminal boundary, outbox/job state hoặc observation window hợp lệ.

**18. Khi JVM crash, @AfterEach có luôn chạy không?** Không. Cần CI/runner logs và các checkpoints đã ghi trước crash làm dự phòng.

**19. Vì sao không nên dump toàn bộ database và HTTP headers?** Có thể lộ secrets/PII, vượt artifact limits và làm mất bằng chứng quan trọng vì upload quá lớn.

**20. Câu hỏi quan trọng nhất khi thiết kế evidence retention là gì?** **Nếu test fail tại bất kỳ mốc nào, ta còn biết nguyên nhân gốc, phase cuối cùng đã đạt, side effect nào được xác nhận và nguồn nào không thể thu thập hay không?**

**Kết luận:** Bằng chứng của kiểm thử tích hợp cần sống sót qua những failure windows của chính test harness, không chỉ qua lỗi sản phẩm. Muốn làm vậy, hãy xác định primary failure, chụp snapshot trước destructive cleanup, sở hữu tài nguyên từ lúc partial setup, ghi nguồn evidence unavailable thay vì giả dữ liệu rỗng, bảo toàn cleanup errors ở suppressed/secondary report, và bố trí CI giữ JUnit XML/console/evidence dù test task trả nonzero. JUnit, Spring TestContext, Testcontainers, WireMock, PostgreSQL và Kafka có lifecycle khác nhau, nên không một `@AfterEach` hay `TestWatcher` đơn lẻ bảo đảm đủ mọi tình huống. Thiết kế các lớp evidence phù hợp từng boundary, có giới hạn thời gian/kích thước, correlation và redaction, sẽ giúp phát hiện và tái hiện lỗi thật ngay cả khi setup hoặc cleanup của test cũng thất bại.
