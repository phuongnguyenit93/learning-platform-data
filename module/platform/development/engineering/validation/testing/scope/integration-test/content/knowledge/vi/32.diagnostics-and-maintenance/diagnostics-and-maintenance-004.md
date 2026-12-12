# Chạy lại có kiểm soát và giữ bằng chứng của lần thất bại đầu

## 1. Vấn đề: test đỏ lần đầu, xanh sau rerun

Một pipeline integration test của Order Service sử dụng JUnit 5, Spring Boot, PostgreSQL Testcontainers, Kafka và WireMock. Test `paymentShouldCommitBeforeEventIsPublished` thất bại vì không quan sát thấy event `payment.completed` trong 5 giây. Kỹ sư chạy lại test; lần sau PASS. Nếu CI ghi đè log và hiển thị xanh, nhóm không còn biết:

- Kafka consumer chưa subscribe kịp hay producer thực sự không gửi event?
- PostgreSQL đã commit nhưng outbox publisher chưa chạy?
- Kafka có record nhưng consumer group/offset của test không đúng?
- Test khác đang chạy song song dọn mất fixture hoặc reset WireMock?
- Docker container khởi động chậm, hoặc có race condition sản phẩm thực?

**Chạy lại là một biện pháp chẩn đoán, không phải bằng chứng lỗi đã được chữa.** Trong CI, rerun không kiểm soát có thể che một regression ngẫu nhiên hoặc làm mất trạng thái đầu tiên cần điều tra.

Bài học thuộc chương **Chẩn đoán và bảo trì** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module dạy thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo test ổn định trong CI.

Sau bài này, bạn có thể phân biệt các loại retry/rerun; thiết lập giới hạn phạm vi, attempts và elapsed time; bảo toàn lỗi gốc; thu logs/traces/committed state trước teardown; tái hiện lỗi với seed, thời gian và scheduler kiểm soát; phân loại PASS, FAIL, FLAKY và lỗi hạ tầng; quản trị artifacts, quarantine và chất lượng CI.

## 2. Phân biệt retry nghiệp vụ, await và test rerun

| Cơ chế | Đơn vị lặp | Tại sao lặp | Rủi ro |
| --- | --- | --- | --- |
| Application retry | HTTP call, database transaction, message handler | Phục hồi lỗi transient | Side effect trùng, retry storm |
| Await/poll trong test | Đọc một invariant đã commit | Đợi eventual consistency | Che lỗi nếu chờ sai điều kiện |
| JUnit test method rerun | Test invocation | Kiểm tra khả năng tái hiện failure | Fixture không sạch, evidence bị ghi đè |
| Test class rerun | Cả lớp JUnit | Điều tra lifecycle, shared setup | Tác động nhiều tests hơn |
| Suite rerun | Module/toàn pipeline | Điều tra tương tác nhiều tests | Thay đổi interleaving, tốn tài nguyên |
| CI job retry | Một runner/job mới | Điều tra outage runner hoặc process crash | Mất artifacts attempt cũ nếu không tách |

Ví dụ ba tầng:

~~~text
Application: POST /payments -> HTTP 503 -> retry same idempotency key
Test:        POST /payments -> await committed DB state within 10s
CI:          run PaymentFlowIT -> FAIL -> capture evidence -> rerun -> PASS/FAIL
~~~

Chỉ trường hợp cuối là trọng tâm của bài. Business retry cần hạn mức và idempotency riêng; Awaitility dùng polling có deadline không tự tương đương chạy lại cả test.

### 2.1. Một lần FAIL rồi PASS vẫn là một lần thất bại đã quan sát

~~~text
attempt-01  FAIL   Kafka event missing within 5 seconds
attempt-02  PASS
classification  FLAKY / NON_DETERMINISTIC
~~~

CI có thể được cấu hình cho phép merge khi pass-after-rerun, nhưng đó là **quyết định release policy**, không thể tự suy lần thất bại đầu là vô hại. Test không luôn tái hiện có thể đang bắt một race condition nghiêm trọng của production.

## 3. Xác định chính xác lần thất bại đầu

Trong CI chạy parallel, cần ít nhất ba ID:

~~~text
pipelineRunId = ci-4831
logicalTestId = PaymentFlowIT#paymentShouldCommitBeforePublish[arg=case03]
attemptId     = ci-4831/shard03/fork01/attempt01
~~~

- **Logical test ID:** method và parameterized invocation/JUnit unique ID, gắn các attempts tương ứng.
- **Pipeline run ID:** định danh execution CI, không lẫn với run ngày hôm trước.
- **Attempt ID:** mỗi lần thực thi một logical test trong run, đánh số 1, 2, 3...

Nếu test parameterized, chỉ dùng tên method có thể gộp các cases khác nhau. Ghi sanitized invocation ID hoặc fingerprint tham số, không log PII để phân biệt chúng.

### 3.1. Thứ tự và thuật ngữ

**Initial attempt** là lần thực thi đầu; **rerun #1** là attempt 2; **rerun #2** là attempt 3. Nếu tool dùng `maxRetries` hay `rerunFailingTestsCount`, cần hiểu đó là số lần bổ sung hay tổng attempts theo đúng phiên bản công cụ.

**First failure** ở đây là failure đầu tiên của một logical test **trong pipeline run hiện tại**, không phải failure đầu tiên của mọi pipeline. Outcome `SKIPPED`, `ABORTED`, `CANCELLED` phải được phân loại riêng, không tự gộp thành FAIL hay PASS.

### 3.2. Rerun không thể ghi đè attempt đầu

~~~text
artifacts/
  ci-4831/
    payment-flow-case03/
      attempt-01/
        failure.json
        stacktrace.txt
        test.log
        app.log
        context.json
        cleanup.json
      attempt-02/
        result.json
        test.log
      summary.json
~~~

`attempt-01` là bằng chứng bất biến; không dùng `latest.log` hoặc `test-results.xml` chung cho mọi attempts rồi overwrite. Nếu CI tool chỉ xuất một file summary cuối, cần lưu artifacts lần đầu **trước khi** rerun và bổ sung report attempt-level.

## 4. Luồng rerun đúng thứ tự

~~~mermaid
flowchart TD
  A["Execute first attempt"] --> B{"Outcome?"}
  B -->|PASS| C["Report PASS"]
  B -->|FAIL| D["Freeze first-failure metadata"]
  D --> E["Capture live evidence before teardown"]
  E --> F["Persist immutable attempt-01 bundle"]
  F --> G["Quiesce and scoped cleanup"]
  G --> H{"Bounded rerun allowed?"}
  H -->|No| I["Report first failure"]
  H -->|Yes| J["Prepare isolated attempt-02"]
  J --> K["Execute and capture result"]
  K --> L["Link all attempts, classify final state"]
~~~

### 4.1. Capture **trước** khi xóa

Một callback báo test thất bại có thể chạy sau `@AfterEach` tùy framework/extension lifecycle. Nếu `@AfterEach` đã stop WireMock, đóng DB, reset mocks hoặc dọn Kafka, log/request journal/rows trong memory có thể mất. Vì vậy cần hook tại failure boundary trước destructive teardown, hoặc thiết kế teardown đợi capture hoàn tất.

### 4.2. Dừng writer trước khi chụp state ổn định

Có thể cần một barrier: ngừng nhận jobs mới, đánh dấu test FAILED, chụp request/trace checkpoint rồi drain background threads. Đừng hủy những nguồn bằng chứng cần thiết trước khi capture. Nếu ứng dụng vẫn chạy bất đồng bộ, ghi nhận đây là **snapshot tại thời điểm T**, không tuyên bố nó là final state.

### 4.3. Bảo toàn cả capture failure

Nếu logging hoặc artifact upload thất bại, giữ exception gốc và ghi thêm `EVIDENCE_CAPTURE_FAILED`. Không để lỗi capture làm mất stack trace đã có; không báo rerun xanh như thể đã lưu được thông tin lần thất bại đầu.

## 5. Các lớp bằng chứng cần thu

| Lớp | Tài liệu | Câu hỏi |
| --- | --- | --- |
| Assertion | Expected/actual diff, root cause, suppressed exceptions | Điều gì thất bại? |
| Execution metadata | Git SHA, JDK/OS, timezone, flags, profiles, seed | Điều kiện chạy nào? |
| System state | PostgreSQL committed data, HTTP journal, Kafka record/offset | Phụ thuộc thực đã làm gì? |
| Runtime | Thread dump, active requests, pool state, container logs | Có deadlock/timeout/race không? |
| Rerun lineage | Attempt ID, time, mode, results, artifact URLs | Lỗi có tái hiện không? |

**Không phải lần FAIL nào cũng cần thu mọi thứ.** Với assertion đơn giản, diff và stack trace có thể đủ; với timeout giữa DB và Kafka, cần DB/outbox/Kafka evidence. Luôn giữ metadata tối thiểu cho mọi failure và bổ sung theo ranh giới thật của test.

### 5.1. Không log secrets

Ẩn bearer token, API key, JDBC password, payment payload nhạy cảm, customer data và thông tin nhận dạng người dùng. Dùng allowlist/redaction khi tạo bundle, không để raw log lên CI rồi mới cố xóa.

### 5.2. Correlation IDs

Ghi `testRunId`, `testAttemptId`, `orderId`/`operationId` và trace IDs cho HTTP request, DB records, outbox, Kafka events. Đếm event theo correlation ID, không lấy topic-global count của test khác.

### 5.3. Timestamp và đồng hồ

Lưu UTC timestamps để ghép log giữa processes, nhưng clocks các hosts có thể skew. Đo elapsed bằng monotonic ticker trong **cùng process**; không so sánh raw `System.nanoTime()` từ hai JVM. Ghi business `Clock`/cutoff, timezone, DB clock policy nếu ảnh hưởng kết quả.

## 6. Rerun policy: phạm vi, số lần và tổng thời gian

Một policy minh họa:

~~~text
initial attempts: 1
extra reruns: at most 2
total rerun window: 3 minutes
scope: failed logical JUnit test invocations only
data: isolated fixtures for each attempt
publish: all attempts, never overwrite first failure
gate: pass-after-fail is FLAKY and requires explicit policy
~~~

Ba attempts có thể là `FAIL, FAIL, PASS`; không tiếp tục rerun vô hạn để tìm một PASS. Bên cạnh max attempts cần deadline, quota và giới hạn resources. Một test chạy 20 phút mỗi attempt vẫn có thể vượt ngân sách CI dù “chỉ retry 2 lần”.

### 6.1. Chọn lỗi được rerun

| Lỗi | Rerun chẩn đoán? | Nhận định |
| --- | --- | --- |
| Assertion deterministic sai nghiệp vụ | Có thể, nhưng không dùng để che fail | Cần sửa sản phẩm/test |
| Kafka/DB Testcontainer transient unavailable | Có, hữu hạn | Cần giữ startup/container logs |
| Timeout dưới CI contention | Có, hữu hạn | Có thể là performance regression |
| JVM crash/OOM | Có thể rerun sau khi giữ dump | Cần điều tra memory/runtime |
| Compile/schema migration error | Không rerun riêng test | Build/config lỗi có tính hệ thống |
| Race condition nghi ngờ | Rerun có seed/checkpoint/interleaving plan | PASS về sau không giải quyết race |
| Thiếu bằng chứng lần đầu | Có thể, nhưng ghi INCONCLUSIVE evidence | Rerun không khôi phục được state trước đó |

### 6.2. Không thay đổi mọi thứ cùng lúc

Rerun thay JDK, database version, parallelism và fixture cùng lúc có thể PASS nhưng không biết biến nào khiến kết quả thay đổi. Mỗi rerun nên có mục đích và ghi lại tất cả khác biệt so với attempt đầu.

## 7. Clean-room rerun khác deterministic replay

- **Clean-room rerun:** chạy cùng logic với fixture/resources mới, giữ config tương đương; hữu ích để phát hiện state leakage.
- **Controlled replay:** cố giữ seed, fake clock, input, event ordering, fault schedule và snapshot để tái hiện.
- **Stress rerun:** thay concurrency, scheduler/checkpoints có chủ đích để tăng khả năng gặp race.

Chỉ gọi lại method có `UUID.randomUUID()`, `Instant.now()` và Kafka topic khác là rerun, **không phải deterministic replay**. Không thể phát lại chính xác mọi OS thread interleaving từ logs nếu không instrument/checkpoint.

### 7.1. Context metadata minh họa

~~~json
{
  "pipelineRunId": "ci-4831",
  "testId": "PaymentFlowIT#paymentShouldCommitBeforePublish",
  "attempt": 1,
  "randomSeed": 184293,
  "clockInstant": "2026-12-12T10:00:00Z",
  "fixtureVersion": "payment-v3",
  "gitCommit": "abc1234",
  "jdkVersion": "21",
  "springProfiles": ["integration"],
  "namespace": "it-ci-4831-shard03-a1",
  "parallelMode": "classes"
}
~~~

Giá trị là ví dụ. Nếu fixture generation trộn seeded random với UUID ngẫu nhiên, database defaults hoặc clock thật, cần lưu các inputs bổ sung; seed một mình chưa đủ. Schema migrations, image digest và version của test stub có thể ảnh hưởng replay.
## 8. Ghi lỗi gốc dưới dạng có cấu trúc

Thay vì chỉ một dòng “FAIL”, nên có record:

~~~json
{
  "schemaVersion": 1,
  "pipelineRunId": "ci-4831",
  "logicalTestId": "PaymentFlowIT#paymentShouldCommitBeforePublish",
  "attemptIndex": 1,
  "outcome": "FAIL",
  "failureKind": "ASSERTION_TIMEOUT",
  "exceptionType": "org.opentest4j.AssertionFailedError",
  "message": "Expected committed payment event was not found",
  "startedAt": "2026-12-12T10:00:00Z",
  "finishedAt": "2026-12-12T10:00:05Z",
  "elapsedMillis": 5010,
  "traceId": "trace-test-82",
  "artifactManifest": "attempt-01/manifest.json"
}
~~~

Trường `message` cần sanitize. `failureKind` là nhóm được hệ thống triage định nghĩa, không tự chứng minh nguyên nhân. Ghi đầy đủ stack trace, causes và suppressed exceptions, expected/actual diff; nếu rất dài, lưu file riêng có giới hạn quyền truy cập.

### 8.1. Thu bằng chứng đúng boundary

Với lỗi “expected Kafka event but got none”, kèm ít nhất event ID, topic/partition/key, consumer group assignment/offset, outbox row ID, publisher acknowledgement state, thời điểm test chờ và điều kiện await. Nếu provider chưa có consumer assignment, đếm 0 event ở consumer chưa phản ánh producer đã gửi hay chưa.

### 8.2. Manifest có digest và capture status

~~~json
{
  "attemptIndex": 1,
  "captureStatus": "COMPLETE",
  "artifacts": [
    {"name":"stacktrace.txt","sha256":"<digest>","sizeBytes":12045},
    {"name":"app.log","sha256":"<digest>","sizeBytes":85321},
    {"name":"context.json","sha256":"<digest>","sizeBytes":1634}
  ]
}
~~~

Digest/sizes minh họa. SHA-256 giúp phát hiện file thay đổi nhưng không chứng minh log đủ hoặc không bị tạo giả. Nếu container crash trước khi lấy logs, đánh dấu `PARTIAL`; không tự ghi COMPLETE.

## 9. Thu bằng chứng trước teardown JUnit

Nếu `@AfterEach` gọi `deleteAll()`, `WireMock.resetAll()` hoặc đóng container, một callback về test failure chạy sau đó có thể không còn live state. Cần một **capture-before-destructive-cleanup** boundary.

### 9.1. Skeleton ngay trong test

~~~java
@Test
void paymentShouldCommitBeforePublish() throws Throwable {
    TestAttemptContext attempt = newAttemptContext();
    try {
        exercisePaymentFlow(attempt);
        assertCommittedPaymentEvent(attempt);
    } catch (Throwable failure) {
        evidenceCollector.captureSafely(attempt, failure);
        throw failure; // Giữ nguyên lỗi đầu
    } finally {
        resourceOwner.quiesceAndCleanup(attempt);
    }
}
~~~

Đây là teaching skeleton; helpers phải được hiện thực theo ứng dụng. `captureSafely` không được ném exception thay thế `failure`. Nếu capture fail, lưu secondary error. Ví dụ trong method không bắt được failure phát sinh ở `@BeforeEach`/`@AfterEach` hoặc JVM crash; suite cần extension/CI collector bao phủ các nhánh đó.

### 9.2. TestWatcher không luôn đủ

`TestWatcher.testFailed` hữu ích để ghi outcome, nhưng không nên mặc định nó chạy trước mọi `@AfterEach` hoặc Spring context cleanup. Để lấy live DB/journal, cần callback ở vị trí phù hợp trong JUnit lifecycle hoặc cơ chế coordinator cho phép capture trước cleanup. Xác minh callback order bằng focused test với logs/markers.

### 9.3. TestExecutionExceptionHandler (một phần của giải pháp)

~~~java
final class EvidenceOnFailureExtension
        implements TestExecutionExceptionHandler {

    @Override
    public void handleTestExecutionException(
            ExtensionContext context,
            Throwable failure) throws Throwable {
        try {
            findCollector(context).capture(context, failure);
        } catch (Exception captureFailure) {
            failure.addSuppressed(captureFailure);
        }
        throw failure;
    }
}
~~~

`findCollector` là helper giả định. Handler này áp dụng cho test method execution exception; không bao quát lifecycle errors, OOM/process kill hoặc lỗi engine. Dùng lifecycle exception handlers/platform listener/CI wrapper phù hợp để thu các loại còn lại.

### 9.4. Đừng che failure bằng cleanup error

Khi assertion fail và cleanup cũng fail, giữ assertion failure làm chính, attach cleanup failure như suppressed/secondary. Nếu assertion PASS nhưng cleanup FAIL, CI phải ghi cleanup failure thay vì báo xanh và để resources tồn dư.

## 10. CI artifacts phải được publish trước khi rerun

Luồng khuyến nghị:

1. Chạy initial attempt; luôn lưu raw stdout/stderr và JUnit XML/report.
2. Khi FAIL, chụp live evidence và ghi `attempt-01` vào một thư mục/object key riêng.
3. Publish hoặc flush artifact dưới unique ID, kiểm tra ít nhất manifest tồn tại.
4. Dừng writers, dọn resources đúng owner namespace.
5. Nếu policy cho phép, chạy chọn lọc failed invocations.
6. Ghi `attempt-02`/`attempt-03` độc lập; tổng hợp final gate và link đến lần đầu.

### 10.1. Ví dụ CI pseudo workflow

~~~yaml
steps:
  - run: ./gradlew integrationTest
    continueOnFailureForCapture: true
  - capture:
      when: always
      name: first-attempt-evidence
      files:
        - build/test-results/integrationTest/
        - build/reports/tests/integrationTest/
        - build/first-failure/
  - run: ./scripts/controlled-rerun-and-gate.sh
~~~

Đây là **pseudocode workflow** (không phải YAML schema của một CI provider cụ thể). Build script, task và capture implementation phải có thật. Cần đảm bảo bước gate cuối trả exit code theo policy: `continueOnFailureForCapture` **không được** khiến CI thành công giả sau FAIL.

### 10.2. Nếu runner crash trước post-step

Một JVM OOM, host crash hoặc CI container bị kill có thể không chạy callback/upload. Với hệ thống cần điều tra crash, cấu hình external log collector, JVM dump handling hoặc durable log streaming; ghi `CAPTURE_INCOMPLETE` khi không lấy được first-attempt artifact. Không nói “đã lưu bằng chứng” nếu không xác minh file.

### 10.3. Một tên artifact cho mỗi attempt/shard

Đừng cho các forks upload cùng `results/latest.xml`. Dùng pipeline/shard/fork/testHash/attempt ID. Trên nền tảng artifact có semantics overwrite/reject, cần unique key và conditional create; không overwrite khi rerun.

## 11. Gradle: chọn đúng test và hiểu retry plugin

Với dự án đã cấu hình task `integrationTest`:

~~~bash
./gradlew integrationTest --tests 'com.acme.PaymentFlowIT.paymentShouldCommitBeforePublish'
~~~

`--tests` lọc theo tên test (với nuances cho parameterized/dynamic tests), **không** tự tái tạo seed, same fork, schema hoặc Kafka offset. Lưu original invocation ID/arguments và đối chiếu các invocations thật sự rerun.

### 11.1. Plugin retry khác Gradle core

Một plugin Test Retry có thể cung cấp DSL sau (minh họa cho các phiên bản hỗ trợ):

~~~kotlin
tasks.named<Test>("integrationTest") {
    retry {
        maxRetries.set(2)
        failOnPassedAfterRetry.set(true)
    }
}
~~~

Plugin phải được khai báo/áp dụng đúng version; block `retry` không phải property có sẵn của mọi Gradle `Test`. Xác minh config semantics, test framework support, failed invocation selection và cách plugin report từng attempt. `failOnPassedAfterRetry` giúp gate sự kiện flaky; nếu tổ chức chấp nhận pass-after-retry, vẫn giữ first-failure signal và triage.

### 11.2. Gradle task cache và rerun

Nếu task trả UP-TO-DATE hoặc FROM-CACHE, đó không phải một observation test mới. Có thể dùng `--rerun-tasks` để buộc Gradle execute tasks theo semantics của bản Gradle tương ứng, nhưng nó không chứng minh fixture đã reset hay JUnit invocation được cô lập. Kiểm tra process/task start và attempt metadata.

## 12. Maven Surefire/Failsafe: rerun và report

Một số Maven Surefire/Failsafe versions/providers hỗ trợ `rerunFailingTestsCount`. Ví dụ snippet plugin configuration:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <configuration>
    <rerunFailingTestsCount>2</rerunFailingTestsCount>
  </configuration>
</plugin>
~~~

Plugin version, JUnit Platform provider và project lifecycle phải được xác minh. `2` là số reruns thêm theo tính năng này; không đọc nhầm thành 2 attempts tổng. Báo cáo có thể ghi flaky failures/errors với format tùy version/provider.

### 12.1. Preserve XML trước invocation mới

Reports thường nằm dưới `target/surefire-reports` hoặc `target/failsafe-reports` (tùy plugin, cấu hình). Một Maven invocation mới có thể thay hoặc xóa reports. Copy/đẩy first-attempt reports vào immutable attempt path **trước** khi rerun và lưu raw logs.

### 12.2. Failsafe lifecycle

Nếu dự án dùng Failsafe, phase `integration-test` và `verify` có vai trò khác nhau trong lifecycle. Rerun/gate không được bỏ qua failure vì chạy nhầm phase hoặc dùng flag skip tests. Kiểm tra test thực chạy ở plugin/task mong đợi.

### 12.3. RepeatedTest không tự là rerun-on-failure

`@RepeatedTest(20)` là 20 repetitions theo test design, khác retry **chỉ failed invocations**. Nó có ích để stress race nhưng cần mỗi repetition có attempt ID, fixture isolation và lưu first failure; không lấy “19 pass, 1 fail” rồi coi PASS.

## 13. JUnit Platform: callbacks và phạm vi thu bằng chứng

| Hook/cơ chế | Bằng chứng | Giới hạn |
| --- | --- | --- |
| Assertion/exception | Expected/actual, stack trace | Không tự ghi DB/provider state |
| `TestExecutionExceptionHandler` | Exception trong test method execution | Không bao setup/teardown |
| `AfterTestExecutionCallback` | Callback sau test body | Order nhiều extensions cần kiểm chứng |
| `TestWatcher` | Test outcome notification | Có thể tới sau destructive cleanup |
| Platform listener | Test plan, unique IDs, outcomes | Cần nối với per-attempt resources |
| CI process wrapper | Exit code, stdout/stderr, process failure | Không thu được in-memory state nếu crash |

Với `@BeforeEach` failure, collector ở test method không chạy. Với `@AfterEach` failure, capture cleanup error riêng. Một framework hook không thể bảo đảm capture nếu JVM chết bất ngờ; external logs/heap/thread dumps cần owner ở CI/runtime.

## 14. Rerun trong parallel suite

Một test chỉ FAIL khi chạy toàn suite có thể do shared static state, cached Spring Context, singleton mock, Redis namespace, consumer group ID hoặc WireMock mapping bị reset. Rerun method riêng lẻ có thể PASS vì tương tác với test khác không còn.

### 14.1. Metadata cần ghi khi có concurrency

- JUnit parallel mode, threads và test order nếu biết.
- Gradle forks/process reuse, CI shard và CPU/memory limits.
- Spring TestContext cache key, active profiles/properties.
- Kafka consumer group/assignment, Redis prefixes, PostgreSQL schema.
- Active scheduled jobs/async workers, thread-pool sizes.
- Random seed, Clock instant, network proxy/toxic settings.

### 14.2. Single rerun và interference rerun

**Single rerun** hỏi “test này tự FAIL trong môi trường tách biệt không?”. **Interference rerun** hỏi “A FAIL khi B chạy song song vì shared resource nào?”. Nếu lỗi chỉ xuất hiện khi A+B chạy đồng thời, không thể kết luận từ A chạy một mình.

### 14.3. Checkpoint thay sleep để tái hiện

~~~text
T1 fixture committed
T2 background worker starts
T3 payment DB transaction commits
T4 outbox row visible
T5 Kafka producer acknowledged
T6 consumer assigned and reads event
T7 assertion reads committed state
~~~

Nếu nghi race giữa T3 và T7, dùng barriers/latches trên local threads hoặc service test endpoints/IPC cho processes khác nhau; đọc DB bằng independent connection; release checkpoints trong finally. Không dùng `Thread.sleep(500)` để đoán thứ tự.
## 15. PostgreSQL: đọc bằng chứng đã commit thay vì cùng transaction

Khi một test báo “payment chưa được ghi”, phải phân biệt:

1. `repository.save()` đã được gọi.
2. JPA đã `flush()` xuống database nhưng transaction chưa commit.
3. DB transaction đã commit, kết quả visible với connection khác.
4. Một transaction đồng thời đã update hoặc cleanup row.

### 15.1. Snapshot read-only qua connection độc lập

~~~sql
SELECT payment_id, order_id, status, created_at, updated_at
FROM payments
WHERE order_id = :orderId;

SELECT event_id, aggregate_id, event_type, published_at
FROM outbox_events
WHERE aggregate_id = :orderId
ORDER BY created_at;
~~~

Dùng connection/transaction mới với isolation phù hợp để đọc **committed state**. Trong JUnit `@Transactional` test, persistence context hiện tại có thể đọc dữ liệu chưa commit của chính test; đọc như vậy không chứng minh worker hoặc Kafka publisher đã nhìn thấy row.

### 15.2. Ghi đủ thông tin, không chụp toàn DB

Lưu rows theo `testRunId`/`orderId`/event ID, version và transaction status. Không dump cả customer/payment tables: vừa vi phạm phạm vi dữ liệu, vừa khó triage. Nếu cần snapshot SQL, tham số hóa IDs và sanitize JSON payload.

### 15.3. Fault tại COMMIT

Nếu connection mất khi gửi COMMIT, client có thể không biết transaction đã commit hay rollback. Bằng chứng lần đầu phải gồm operation key, SQLSTATE/root cause, connection failure phase và committed DB state qua connection mới. Rerun cùng operation với **idempotency key ổn định** có thể dùng để reconcile; tạo order mới rồi PASS không chứng minh commit ambiguous đã an toàn.

### 15.4. Spring test-managed transaction

Test method có `@Transactional` thường rollback khi kết thúc theo Spring TestContext; nhưng server thread, scheduled task, `@Async` worker, Kafka listener và HTTP server thread có transaction riêng. Sau test failure, teardown không nên giả định JUnit rollback đã dọn các commits của background workers. Chụp state trước cleanup và dọn scoped IDs sau.

## 16. Kafka: tách producer ack, broker record và consumer outcome

Một failure “không nhận event” có thể ở nhiều boundary:

~~~mermaid
flowchart LR
    S["Service commit"] --> O[("Outbox row")]
    O --> P["Publisher send"]
    P --> B[("Kafka topic")]
    B --> C["Consumer poll"]
    C --> D[("Consumer DB effect")]
~~~

### 16.1. Capture tối thiểu

- `eventId` và aggregate ID của expected event.
- Outbox row exists/`published_at`, publisher exception/ack state.
- Topic name, partition, key, offset nếu biết.
- Consumer group ID, assignments, committed offsets.
- Message headers/correlation IDs và consumer processing logs.
- Consumer-side inbox/idempotency ledger, committed outcome.

Producer future success/ack nghĩa record được broker acknowledge theo producer settings; **không** tự chứng minh consumer đã commit business effect. Không suy ngược từ consumer count bằng 0 rằng broker không có record.

### 16.2. Rerun không dùng chung consumer group một cách vô thức

Nếu rerun dùng group ID cũ, offsets có thể đã tiến qua event; consumer mới không thấy record dù event ở topic. Ngược lại, group mới đọc từ earliest có thể đọc cả events lần trước. Chọn unique group per attempt hoặc explicitly reset state theo isolated topic, và ghi effective `auto.offset.reset`/seek policy.

### 16.3. Retry/DLT

Một event có thể chuyển retry topic hoặc dead-letter topic. Rerun test mà không dọn/định danh retry records có thể thấy late event của attempt 1 và PASS giả. Dùng `testAttemptId`/`eventId` riêng, đợi quiescence và chỉ assert event thuộc attempt hiện tại. Trước cleanup, snapshot retry/DLT metadata liên quan để bảo vệ bằng chứng.

### 16.4. Testcontainers startup không đồng nghĩa consumer ready

Kafka container “started” chỉ nói broker có thể sẵn sàng ở mức được Testcontainers kiểm tra. Consumer group chưa chắc đã join/được assign partitions. Bắt đầu publish/test sau readiness checkpoint phù hợp, không chỉ `Thread.sleep(1000)`. Nếu test fail trước consumer readiness, lưu startup/assignment evidence.

## 17. HTTP và WireMock: request journal trước khi reset

Một test HTTP dependency có thể thất bại vì:

- Không có request đi tới stub (base URL sai, proxy bypass, timeout trước connect).
- Request tới nhưng method/path/header/body khác expectation.
- Stub không match, trả fallback response.
- Request đã tới, provider-side effect xong nhưng response bị delay/mất.
- Test khác gọi `resetAll()` trên server dùng chung.

### 17.1. Snapshot request journal

Trước teardown, thu:

~~~json
{
  "attemptId": "ci-4831/a01",
  "stubServerId": "wm-01",
  "requests": [
    {
      "method": "POST",
      "path": "/charges",
      "correlationId": "pay-op-82",
      "responseStatus": 503
    }
  ],
  "unmatchedRequestCount": 0
}
~~~

Ví dụ đã redacted. Với WireMock, dùng request journal APIs phù hợp version, giữ mapping/scenario states khi cần. Nếu server shared, không `resetAll()` trước khi lưu, và không reset mapping thuộc test B.

### 17.2. Request observed khác provider effect

WireMock stateless chỉ chứng minh request tới test server và stub response; nó không chứng minh một provider thật đã commit charge. Nếu lỗi liên quan ambiguous outcome sau HTTP timeout, dùng stateful test provider có ledger/idempotency, rồi snapshot committed state trước rerun.

### 17.3. Toxiproxy

Nếu test cố tình tạo network latency/packet drop, ghi proxy endpoint, active toxics, injection timestamp và phase. Một rerun PASS sau khi proxy đã tự reset không có giá trị so sánh nếu attempt đầu chạy dưới fault khác.

## 18. Testcontainers: giữ logs, identity và cấu hình

Testcontainers mang lại dependencies thật nhưng container startup/teardown có lifecycle không giống mock.

### 18.1. Metadata hữu ích

| Thành phần | Metadata |
| --- | --- |
| PostgreSQL | Image tag/digest, mapped port, schema/migrations, connection failures |
| Kafka | Image/digest, bootstrap endpoints, topic/partition/consumer group |
| Redis | Image/digest, port, key prefix, memory/eviction settings |
| Application | Image/build SHA, active profile, JVM args, service ports |
| Toxiproxy | Proxy endpoint, toxic names/latency/rate settings |

Đừng log database password, auth token hoặc cloud secrets. Port và endpoint có thể là nội bộ; lưu theo access policy.

### 18.2. Docker logs phải được thu trước stop

Nếu container bị stop/remove trong `@AfterAll` hoặc test-managed teardown, về sau không thể chắc chắn lấy được stdout/stderr. Đăng ký log consumer/collector hoặc chụp logs trước stop. Nếu sử dụng shared static containers, scope evidence theo testAttemptId/correlation, không dừng container cho một test method.

### 18.3. Dynamic ports và Spring context cache

Khi rerun, container mới có mapped port khác. Nếu Spring TestContext cache reuse ApplicationContext giữ connection URL cũ, rerun có thể FAIL hoặc PASS vì state bất thường. Đo effective `spring.datasource.url`/bootstrap servers **đã sanitize** và lifecycle owner; không tự kết luận `@DirtiesContext` là đủ khi resource lifecycle không đồng bộ.

### 18.4. Không để rerun tự dọn container lỗi của attempt trước khi evidence đã lưu

Nếu một container crash, ưu tiên lưu logs/crash status và metadata trước khi recreate. Nếu hạ tầng khôi phục tự động và xóa container ngay, giữ external logs hoặc artifact collector thay thế.

## 19. Phân biệt product regression, flaky test và lỗi hạ tầng

| Triệu chứng | Có thể là | Bằng chứng cần |
| --- | --- | --- |
| Same assertion fails ở mọi attempts với same data | Product regression hoặc test expectation sai | Business invariant, expected contract |
| Fail 1/20 khi concurrency cao | Product race hoặc test interference | Checkpoints, DB state, parallel metadata |
| Broker startup connection refused | Infra readiness, config hoặc timeout thấp | Container logs/readiness timeline |
| Test chỉ FAIL khi chạy sau test B | Shared state pollution | Namespace, context cache, cleanup B |
| Fail khi HTTP response mất sau provider commit | Retry/idempotency bug | Provider ledger, stable operation key |
| Failure không còn sau rerun | Non-deterministic symptom | First evidence, rerun differences |
| Runner OOM/killed | Resource/infra failure | OOM diagnostics, memory quota, dumps |
| Assertion chờ sai consumer group | Test harness bug | Group assignment/offset config |

### 19.1. “Flaky” mô tả kết quả, không chốt root cause

Nói `FLAKY` nghĩa cùng logical test có nhiều outcomes trong điều kiện được cho là tương đương. Root cause có thể là production race, test bug, resource leakage hoặc infrastructure. Chỉ khi có bằng chứng mới gắn `ROOT_CAUSE_TEST`, `ROOT_CAUSE_PRODUCT`, `ROOT_CAUSE_INFRA`.

### 19.2. “Infrastructure failure” cũng cần bằng chứng

Một HTTP timeout tới PostgreSQL có thể do container khởi động muộn, resource exhaustion từ code ứng dụng, connection-pool leak hay retry storm. Không gắn INFRA chỉ vì có từ “connection” trong exception.

### 19.3. Khi nào INCONCLUSIVE

Nếu initial attempt mất logs, data đã cleanup trước snapshot và rerun dùng môi trường khác, chỉ biết test đã fail rồi pass; chưa đủ phân loại nguyên nhân. Ghi `INCONCLUSIVE_ROOT_CAUSE`, tạo action item và tăng capture quality ở lần sau.

## 20. Trạng thái tổng hợp: không báo xanh mập mờ

Một pipeline summary nên phản ánh ít nhất:

| Attempt sequence | Initial evidence | Diagnostic classification | Release gate gợi ý |
| --- | --- | --- | --- |
| PASS | Có metadata | PASS | Pass |
| FAIL | Có | FAIL | Fail |
| FAIL → FAIL | Có | REPRODUCIBLE_FAILURE | Fail |
| FAIL → PASS | Có | FLAKY / PASS_AFTER_RERUN | Theo policy, thường require triage |
| FAIL → timeout/crash | Có một phần | FAIL_WITH_RERUN_ERROR | Fail |
| INFRA_FAIL → PASS | Có infra evidence | INFRA_RECOVERED, still incident | Theo infra policy |
| FAIL → PASS, evidence lost | Không đầy đủ | INCONCLUSIVE_EVIDENCE | Không tự coi sạch |
| SKIPPED | Có reason | SKIPPED | Theo policy |

### 20.1. Đừng ép mọi thứ thành boolean

Kết quả pass của lần chạy lại, kết quả initial attempt và mức tin cậy về root cause là ba dimensions khác nhau. Dashboard chỉ hiện một tick xanh bỏ qua thông tin. Cần có link đến first failure và số lần rerun.

### 20.2. Gate theo criticality

Với payment/security/transaction consistency, lần fail đầu có thể cần block ngay cả khi rerun pass. Với một test infrastructure smoke đã xác định nguyên nhân transient, tổ chức có thể cho phép pass-after-rerun có issue và giới hạn. Đây là quyết định governance, không phải property framework có sẵn.

## 21. Quarantine: cách ly có điều kiện, không xóa trách nhiệm

Một test có thể bị quarantine để pipeline chính không bị chặn liên tục khi nhóm sửa nguyên nhân. Tuy nhiên quarantine không đồng nghĩa bỏ test:

- Ghi owner/issue, reason và thời điểm bắt đầu.
- Chạy test trong lane riêng có artifact retention.
- Theo dõi failure rate, lần đầu fail và last successful reproduction.
- Đặt review/expiry date và tiêu chí đưa test trở lại gate.
- Không quarantine hàng loạt để làm build xanh giả.

### 21.1. Cấp độ quarantine

Có thể chuyển test sang nightly/stress lane, mark non-blocking **có thời hạn**, hoặc thay bằng deterministic focused test trong PR trong khi giữ flaky reproduction lane. Không xóa code test hay suppress exception mà không ghi nhận.

### 21.2. Ai chịu trách nhiệm?

Owner có thể là team quản lý service, test infrastructure hay module integration. Classification cần dẫn đến hành động: sửa race, thêm readiness checkpoint, sửa cleanup isolation, tăng tài nguyên CI có số liệu, hoặc cải thiện evidence capture.

## 22. Dùng thống kê rerun đúng cách

Một test 1 FAIL trong 100 lần cho biết đã quan sát failure rate 1% trong cấu hình đó, **không** bảo đảm true failure probability là đúng 1% hoặc an toàn production.

### 22.1. Rerun count tăng khả năng bắt lỗi

Nếu mỗi run có xác suất fail độc lập xấp xỉ p, xác suất không thấy lỗi qua n runs là:

\[
P(\text{no failure})=(1-p)^n
\]

Giả thiết độc lập thường **không đúng hoàn toàn** khi tests chia sẻ cache, CI load và container lifecycle. Chỉ dùng công thức để hiểu tại sao PASS nhiều lần không chứng minh “không flaky”.

### 22.2. Rerun xanh làm nhiễu chỉ số chất lượng nếu không tính initial failures

Dashboard cần các metric tách biệt:

~~~text
first_attempt_failure_rate
pass_after_rerun_rate
reproducible_failure_rate
evidence_capture_success_rate
cleanup_failure_rate
median/p95 test duration per attempt
~~~

Không tính một `FAIL→PASS` là một PASS 100% rồi xóa count failure. Report theo module, test ID và dependency; tránh metric labels có per-attempt UUID cardinality cao.

### 22.3. Chỉ so kết quả trên điều kiện tương đương

Fail trong parallel 16 threads, PASS trong serial là evidence của concurrency sensitivity, không phải hai samples cùng điều kiện. Lưu environment fingerprint và phân nhóm kết quả theo JDK, image, shard, seed, config và parallelism.

## 23. Tránh self-healing giả do fixture và teardown

### 23.1. Rerun trên dữ liệu đã mutate

Attempt 1 tạo Order rồi fail trước cleanup. Attempt 2 dùng cùng order ID có thể gặp status PAID, làm assertion PASS dù logic transition chưa chạy lại; hoặc unique constraint làm FAIL khác. Mỗi attempt cần unique namespace/fixture hoặc kiểm tra rollback/recreate được xác minh.

### 23.2. JUnit transaction rollback không dọn background commits

`@Transactional` test có thể rollback test thread, nhưng Kafka listener, HTTP server và async job commit ở transaction khác. Sau failure, snapshot side effects, dừng workers, cleanup chỉ rows/events thuộc attempt. Không `TRUNCATE` shared tables.

### 23.3. Topics/queues/Redis keys

Attempt 2 có thể đọc event tồn dư attempt 1 hoặc stale cache. Namespace per attempt, correlation ID và test-owned topic/consumer group giúp tránh false PASS. Nếu phải dùng shared topic, lọc event IDs theo attempt và ghi offset window; không reset shared offsets.

### 23.4. Testcontainers reuse

Reusable container có state qua runs; rerun PASS/FAIL có thể do stale DB/cache. Ghi reuse config, data namespace, cleanup verification. Có khi cần fresh container để chẩn đoán; có khi cần giữ failed container trước cleanup để chụp state. Hai mục tiêu khác nhau phải được xử lý có chủ đích.
## 24. Bảo toàn first failure trong hệ thống nhiều forks và shards

Khi CI chia 200 test classes cho 8 workers, có thể xuất hiện:

~~~text
pipeline ci-4831
  shard-01: PASS
  shard-02: PaymentFlowIT FAIL attempt-01
  shard-03: InventoryFlowIT FAIL attempt-01
  shard-04: PASS
  ...
~~~

### 24.1. Manifest per worker

Mỗi shard ghi manifest độc lập với `pipelineRunId`, `shardId`, `forkId`, `testCaseId` và `attemptIndex`. Collector tổng hợp **append-only** theo unique keys; không dùng một file `failure.json` ở thư mục shared writeable giữa 8 processes.

### 24.2. Thứ tự hoàn thành không phải attempt order

Attempt 2 có thể hoàn tất trước khi một writer chậm upload attempt 1. Dựa vào `attemptIndex` và UUID/token cố định, không dựa vào upload timestamp để chọn first failure. Nếu record attempt 1 chưa đến, summary phải chờ bounded window hoặc đánh dấu evidence missing, không lấy attempt 2 làm “first”.

### 24.3. Job retries do CI platform

Một CI platform có thể retry **toàn job** sau thất bại hạ tầng và tạo job execution mới. Nếu job retry dùng same pipeline ID nhưng khác run attempt, lưu `ciJobAttempt`/execution ID; không trộn hai bộ JUnit XML với nhau. Mỗi job attempt có thể chứa method attempts riêng.

### 24.4. Không dùng artifact storage làm resource lock mặc định

Nếu nhiều writers cùng ghi, dùng conditional create/atomic rename hoặc registry có compare-and-set. Ghi file bằng open-write không đồng bộ lên cùng path có thể tạo artifact hỏng dù test execution chính xác.

## 25. Quản lý resource trước rerun: quyền sở hữu và bằng chứng

Một failure bundle có thể cần giữ DB rows hoặc container logs trong vài phút, nhưng rerun cần môi trường sạch. Giải pháp:

1. **Snapshot minimal relevant state** sang durable artifacts có quyền truy cập phù hợp.
2. Đóng đường ghi mới và chờ background workers quiescent nếu cần.
3. Cleanup đúng resources thuộc attempt-01 với run/attempt IDs.
4. Provision new attempt-02 namespace, fixture và external stub.
5. Rerun có bounded deadline và ghi new attempt metadata.

Không dùng “giữ nguyên container cũ” và “chạy lại sạch” làm cùng một thao tác: có thể lưu container/image identity, logs và DB snapshots rồi tạo container khác cho rerun, hoặc clone snapshot có chủ đích.

### 25.1. File/Redis/Kafka/database cleanup

| Resource | Evidence trước cleanup | Cleanup đúng scope |
| --- | --- | --- |
| PostgreSQL | Committed rows, outbox, SQLSTATE, tx log | Delete theo attempt-owned IDs/schema |
| Redis | Key/value/TTL thuộc namespace, lock token | Prefix/key owner compare-and-delete |
| Kafka | Topic/partition/offset/event ID/group state | Stop consumer, delete owned topic/group |
| RabbitMQ | Queue depth/unacked/correlation IDs | Stop consumer, delete owned queue |
| WireMock | Request journal, unmatched requests, mappings | Reset only test-owned server/mappings |
| Object storage | Key/version/upload ID/metadata | Delete owned keys/versions/multipart |
| Filesystem | Logs/fixtures/temp path | Close streams, delete exact owned directory |
| Containers | Logs, exit code, image, mapped ports | Stop only container owner controls |

### 25.2. Evidence retention khác resource leak

Giữ raw PII-containing DB hoặc container mãi để điều tra là không phù hợp. Giữ **sanitized artifacts có retention**, dọn runtime resources sau snapshot. Nếu cần freeze một environment để debug, phải có owner, TTL, quyền truy cập, chi phí và policy cấp phép.

### 25.3. Cleanup failure cũng là evidence

Nếu attempt-01 FAIL do assertion, cleanup sau đó gặp `Permission denied` ở Redis, lưu cả hai, không biến cleanup error thành nguyên nhân của assertion nếu nó xảy ra **sau**. Attempt-02 cần namespace riêng để tránh cleanup lỗi của attempt 1 phá rerun.

## 26. Fault injection và kế hoạch tái hiện không xác định

Để biến symptom ngẫu nhiên thành một test tái hiện được, inject lỗi ở ranh giới:

~~~text
checkpoint A: request accepted by server
checkpoint B: DB transaction committed
checkpoint C: outbox publisher picked event
checkpoint D: Kafka broker acknowledged
checkpoint E: consumer applied DB effect
checkpoint F: test performed assertion
~~~

### 26.1. Pause ở đúng vị trí

Nếu nghi event bị publish trước khi commit, đặt checkpoint sau outbox insert nhưng trước DB commit; cho publisher chạy rồi assert publisher **không** được thấy uncommitted outbox. Sau đó release commit và quan sát event. Muốn test sau-commit callback, checkpoint phải nằm sau transaction thật sự commit, không chỉ sau `saveAndFlush()`.

### 26.2. Tái hiện network ambiguity

Stateful HTTP test provider có thể:

1. Nhận POST charge với operation key K.
2. Commit charge trong provider ledger.
3. Báo checkpoint `charge-committed`.
4. Test cắt/delay response qua proxy.
5. Client timeout và có thể retry cùng K.
6. Assert một provider effect; lưu request/ledger evidence của failure đầu.

Một WireMock stub trả 503 **không tương đương** response loss sau provider commit.

### 26.3. Không tạo test-only behavior làm thay đổi logic nghiệp vụ

Checkpoint/barrier là seam để điều khiển scheduling, không nên đặt logic chỉ dành cho test ảnh hưởng production decisions. Sử dụng instrumentation/callback có cấu hình an toàn hoặc process test server độc lập; test phải phản ánh cùng transaction/protocol semantics.

## 27. Bài tập điều tra thực tế: test chỉ FAIL trong full suite

Giả sử `OrderWorkflowIT` PASS khi chạy riêng nhưng FAIL 5% trên CI.

**Các bước:**

1. Thu first-attempt JUnit unique ID, stack trace, random seed, shard/fork và active profiles.
2. Ghi snapshot `testRunId` cho DB/Redis/Kafka, Spring context cache key và list active jobs.
3. Liên kết failure time với tests khác đang chạy trong same JVM/container.
4. Xây pairwise rerun với `OrderWorkflowIT` và test nghi ngờ `PurgeJobIT`.
5. Dùng barrier cho Purge Job chạy giữa fixture commit và assertion.
6. Kiểm tra cleanup/Purge Job có filter đúng test namespace không.
7. Sửa isolation theo owner; chạy lại pairwise stress với seed/fork settings.
8. Xác minh first failure bundle vẫn lưu và linked issue đã được đóng sau fix.

**Tiêu chí nghiệm thu:** tái hiện race có điều kiện rõ và sửa nguyên nhân, không chỉ tăng Awaitility timeout.

## 28. Xây triage report có ích cho người bảo trì

Một báo cáo ngắn nên trả lời:

~~~text
Test: PaymentFlowIT#paymentShouldCommitBeforePublish
Build: ci-4831 / git abc1234 / shard03
Initial: FAIL at 10:00:05Z, assertion timeout 5 s
Rerun: PASS, attempt02, isolated schema/topic
Classification: FLAKY (root cause under investigation)
Evidence: attempt01 bundle immutable; manifest sha256...
Observations:
  outbox row committed = YES
  Kafka producer ack = YES
  consumer partition assignment = NOT YET
  last consumer poll timestamp = 10:00:07Z
Hypothesis: consumer readiness race
Next check: readiness checkpoint before request
Owner: integration-test team / issue ID
~~~

Giá trị minh họa. Quan sát “consumer chưa assigned trước khi test hết deadline” gợi ý readiness race; chưa loại trừ các lỗi khác. Triage nên tách **quan sát** khỏi **giả thuyết** và **fix đã được kiểm chứng**.

### 28.1. Đừng đổ lỗi theo từ khóa log

“Connection reset” có thể là infrastructure fault, server side restart hoặc application tự đóng connection. “Timeout” có thể do request chưa dispatch, pool queue, Kafka assignment, DB lock hoặc code deadlock. Cần tập trung vào bằng chứng tại boundary.

### 28.2. Failure fingerprint

Có thể nhóm các failures theo normalized exception type, assertion location, root cause chain và dependency category. Tránh ghép theo raw message chứa UUID/timestamp; cùng lỗi có thể tạo hàng nghìn fingerprints khác nhau.

### 28.3. Group không được xóa liên kết từng case

Một group “Kafka Timeout” có thể chứa nhiều root causes. Mỗi occurrence vẫn cần first-attempt artifact, config và correlation ID để xem xét riêng.

## 29. Quan sát và chỉ số bảo trì

| Chỉ số | Ý nghĩa | Bẫy |
| --- | --- | --- |
| First-attempt failure rate | Tần suất test FAIL ban đầu | Không để rerun PASS làm biến mất |
| Pass-after-rerun rate | Tín hiệu nondeterminism | Không phải % “bugs harmless” |
| Evidence capture success | Khả năng điều tra FAIL | Upload step green không đủ |
| Reproduction rate | Khả năng tái hiện trên điều kiện tương đương | Different environment làm sai mẫu |
| Mean time to triage | Hiệu quả chẩn đoán | Không đánh đổi bằng evidence suppression |
| Cleanup failure rate | Resource isolation quality | Rerun có thể tạo orphan |
| Quarantine age | Nợ chất lượng kiểm thử | Quarantine vĩnh viễn làm mất coverage |
| Test elapsed p95 | Ổn định thời gian CI | Không tăng timeout mù |

### 29.1. SLO cho chính harness

Có thể đặt mục tiêu mọi FAIL có summary + stack trace + context, các tests quan trọng có logs và dependency snapshots; cleanup hoàn tất với deadline hữu hạn; rerun phải kết thúc trong một budget. Nếu capture rate giảm, đó là một lỗi test infrastructure cần xử lý.

### 29.2. Đừng dùng labels cardinality quá cao

Metric `test_failure_total{test_class,dependency,failure_kind}` có thể hợp lý. Không đưa mỗi UUID, order ID hoặc trace ID thành metric labels; để per-occurrence detail ở logs/traces/artifacts.

## 30. Phân quyền, dữ liệu nhạy cảm và retention

First-failure bundle có thể chứa database records, request headers, application logs, thread dumps và endpoint addresses. Cần:

- Minimize theo test scope.
- Redact secrets và PII trước khi upload.
- Giới hạn IAM/access ở CI artifact/object storage.
- Thời hạn lưu theo phân loại dữ liệu và compliance.
- Không công bố artifact publicly để debug một test nội bộ.
- Audit người truy cập nếu dữ liệu nhạy cảm.
- Có deletion policy cho artifacts hết hạn và orphaned debug environments.

### 30.1. “Giữ mãi” không phải preservation tốt

Khi lỗi đầu tiên đã được fingerprint/hash và artifact trong retention đủ triage, không cần giữ mọi container/DB clone mãi. Chọn minimum evidence có đủ khả năng tái hiện; quan trọng là **không bị ghi đè bởi lần chạy sau**, không phải giữ vô hạn.

### 30.2. Không ghi password vào context dump

Ghi sanitized effective properties: profile, feature flag, dependency host aliases, timeout, retry count và image tags. Không ghi raw Spring Environment nếu nó chứa credentials/secrets; use allowlist fields.

## 31. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| “Rerun xanh = PASS, bỏ log đỏ” | Mất tín hiệu regression/race | Retain first FAIL, classify FLAKY |
| Retry cả suite vô hạn | Che lỗi và tốn CI | Bounded attempts + elapsed |
| Dùng `Thread.sleep` để “giảm flaky” | Tăng CI time, không sửa race | Deterministic checkpoint/readiness |
| Rerun với cùng unclean DB | False PASS/FAIL do stale state | Scoped cleanup + fresh namespace |
| Cleanup trước capture | Mất outbox/HTTP journal | Capture-first lifecycle |
| `WireMock.resetAll()` trên server shared | Test khác mất mapping | Per-test stub hoặc namespace |
| Xóa Kafka topic/group chung | Phá tests khác | Owned topic/group hoặc event filtering |
| Dừng container shared từ `@AfterEach` | Cả suite fail | Container owner quản lý lifecycle |
| Chỉ nhìn tổng report cuối | Không thấy intermediate FAIL | Per-attempt reports |
| Ghi artifact cùng path mỗi attempt | Overwrite/corruption | Unique immutable attempt paths |
| Log raw secrets để debug | Vi phạm bảo mật | Redaction/allowlist |
| Quarantine không owner/expiry | Test mất hiệu lực lâu dài | Issue, deadline, dedicated lane |
| Tăng timeout vô tội vạ | Che performance regression | Phân tích boundary/queue/locks |
| Gọi rerun khác môi trường là “replay” | Root cause bị nhiễu | Manifest environment deltas |

## 32. Ma trận tình huống kiểm thử rerun và first-failure preservation

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `ATT01` | Initial PASS | CI collects results | No rerun, PASS |
| `ATT02` | Initial FAIL | Rerun PASS | First FAIL preserved, classified FLAKY |
| `ATT03` | FAIL twice | Budget exhausted | REPRODUCIBLE_FAILURE |
| `ATT04` | maxReruns=2 | Third attempt still FAIL | No fourth attempt |
| `ATT05` | Rerun elapsed deadline exceeded | Attempt scheduler | Stops and reports budget |
| `ATT06` | Initial FAIL with capture error | Rerun PASS | Evidence incomplete flag retained |
| `ATT07` | Initial ABORTED | Result aggregation | Not silently PASS |
| `ATT08` | Parameterized test case 2 fails | Rerun selected | Case identity preserved |
| `ART01` | Two attempts same test | Upload artifacts | Immutable attempt-01 path |
| `ART02` | Two shards finish out of order | Aggregate | First by attempt index, not upload time |
| `ART03` | Disk upload fails | Capture | First exception retained, capture failure recorded |
| `ART04` | JVM crash | External collector | Partial logs/exit code accessible |
| `ART05` | Artifact has secret header | Redact/upload | Sensitive value absent |
| `ART06` | Digest mismatch | Verify | Corruption/overwrite detected |
| `JUNIT01` | Test body throws | Extension capture | Original throwable rethrown |
| `JUNIT02` | `@BeforeEach` fails | CI collects | Setup failure captured |
| `JUNIT03` | `@AfterEach` fails | CI gate | Cleanup failure not ignored |
| `JUNIT04` | Watcher after cleanup | Snapshot test | Need earlier capture hook |
| `GRADLE01` | TestRetry enabled | First fails, second passes | Report initial failure |
| `GRADLE02` | Cached test task | Rerun requested | Actual invocation verified |
| `MAVEN01` | Failsafe rerun count 2 | Initial fails | At most 2 extra reruns |
| `MAVEN02` | Reports overwritten by next invocation | Pre-upload | First XML saved |
| `DB01` | JPA save but uncommitted | Snapshot | Committed read distinguishes state |
| `DB02` | Background worker commits | Test rollback | Evidence still contains worker commit |
| `DB03` | Commit connection lost | Reconcile | Operation ID resolves unknown outcome |
| `DB04` | Cleanup uses scoped rows | Rerun | Other attempt rows unaffected |
| `KAFKA01` | Broker record exists | Consumer not assigned | Failure evidence distinguishes cause |
| `KAFKA02` | Producer ack yes | Consumer effect missing | Separate boundaries recorded |
| `KAFKA03` | Attempt 1 retry-topic event arrives late | Attempt 2 | Event ID prevents false PASS |
| `KAFKA04` | Consumer group offset old | Rerun | Effective seek/group state captured |
| `HTTP01` | WireMock unmatched request | Fail | Request journal saved before reset |
| `HTTP02` | Same idempotency key retry | Provider effect | One effect, request count separate |
| `HTTP03` | Response lost after provider commit | Rerun | Ledger snapshot and reconciliation |
| `TC01` | Container crash before test | Rerun | Startup/exit logs saved |
| `TC02` | New container port | Cached Spring context | No stale port reuse |
| `TC03` | Static container shared | Test method cleanup | Container not stopped |
| `PAR01` | Test A alone PASS | Test A+B parallel | Interference hypothesis checked |
| `PAR02` | Fixed seed and clock | Controlled replay | Same inputs documented |
| `PAR03` | Different parallelism | Rerun PASS | Not reported as same-condition replay |
| `PAR04` | Two forks write artifacts | Capture | Unique paths, no overwrite |
| `CI01` | Quarantined test | Nightly lane | Still runs, owner/expiry tracked |
| `CI02` | Failure rate calculated | Rerun PASS | First failure counted |
| `CI03` | Cleanup fails after PASS | Gate | FAIL cleanup, no silent success |
| `CI04` | Process killed | Test resources orphan | Owner manifest/janitor handles |
| `CI05` | Initial failure on critical payment test | Rerun PASS | Critical gate policy applied |

### 32.1. Chọn chi phí phù hợp

- **Fast unit/policy tests:** attempt count, stop conditions, status classification, artifact naming.
- **JUnit extension tests:** exception preservation, lifecycle ordering, cleanup errors.
- **Spring/Testcontainers IT:** DB commit reads, Kafka readiness, request journals.
- **Concurrent/stress lane:** paired tests, race reproduction, repeatability across forks.
- **CI job-level smoke:** artifact upload, runner crash, failing gate, orphan janitor.

Không chạy mọi stress scenario trên mỗi pull request nếu ngân sách không cho phép, nhưng test critical path phải có evidence strategy phù hợp.

## 33. Bài thực hành: từ một FAIL ngẫu nhiên đến bằng chứng tái hiện

### Bài A — Lưu first failure bất biến

**Mục tiêu:** sau hai lần rerun, attempt đầu vẫn truy xuất được.

1. Tạo một JUnit test lúc đầu cố ý fail, sau đó PASS trên fake dependency lần 2.
2. Mỗi lần thực thi cấp `attemptId` và path riêng.
3. Khi FAIL, lưu exception type, stack trace, expected/actual, timestamp UTC và context.
4. Chạy rerun tối đa 2 lần theo policy.
5. Assert attempt-01 artifact vẫn tồn tại và hash không đổi.
6. Assert summary hiển thị `FAIL → PASS` là `FLAKY`, không tự nhận `PASS_FIRST_TRY`.

**Nghiệm thu:** không có file nào của attempt 1 bị overwrite bởi attempt sau.

### Bài B — Kiểm tra callback JUnit trước teardown

**Mục tiêu:** xác định chính xác thời điểm evidence collector còn thấy live resource.

- Tạo test server có request journal và một DB fixture.
- Ghi event timeline cho `@BeforeEach`, test body, exception handler, `@AfterTestExecution`, `@AfterEach`, `TestWatcher`.
- Cho test fail giữa body, thu journal/DB state bằng collector.
- Chỉ sau khi snapshot hoàn tất mới reset/stop stub và cleanup fixture.
- Gây setup failure và teardown failure riêng để kiểm tra collector có giới hạn gì.
- Assert lỗi gốc không bị thay bởi capture/cleanup exception.

**Nghiệm thu:** callback ordering được đo bằng test, không phỏng đoán theo annotation.

### Bài C — PostgreSQL và transaction commit

**Mục tiêu:** phân biệt flush và commit ở failure đầu.

1. Dựng PostgreSQL Testcontainer, apply migrations.
2. Seed order có `testAttemptId`.
3. Service update order + insert outbox trong Spring transaction.
4. Gây failure tại checkpoint trước/sau commit trong hai scenarios riêng.
5. Khi assertion fail, snapshot bằng independent committed read.
6. Cleanup owner-scoped rows, không dùng `TRUNCATE`.
7. Rerun trong schema/namespace mới; đối chiếu DB snapshots attempts.

**Nghiệm thu:** evidence nói đúng đã commit hay chưa, không chỉ dựa vào `saveAndFlush()`.

### Bài D — Kafka event chậm hoặc consumer chưa ready

**Mục tiêu:** không kết luận producer lỗi khi vấn đề ở consumer assignment.

- Dùng Kafka Testcontainer, topic/group riêng cho attempt.
- Tạo scenario consumer assignment bị delay và attempt đầu assertion timeout.
- Trước teardown thu outbox, producer ack, topic/partition/offset, consumer assignment và last poll.
- Rerun có readiness barrier/controlled group setup, assert PASS nếu flow đúng.
- Giữ nguyên attempt-01 evidence và đánh dấu root-cause hypothesis.
- Gửi một event attempt-01 trễ để xác minh attempt-02 không nhận nhầm.

**Nghiệm thu:** event ownership được chứng minh bằng correlation ID và offsets.

### Bài E — HTTP failure và WireMock journal

**Mục tiêu:** giữ request evidence trước `resetAll()`.

1. Dùng WireMock port động, stub request cần header `Idempotency-Key`.
2. Cố ý gửi header sai để test FAIL.
3. Snapshot unmatched requests và mappings của attempt.
4. Teardown reset đúng test server.
5. Rerun với header đúng và assert PASS.
6. Kiểm tra first-failure journal còn ghi header mismatch (giá trị secret đã redacted).

**Nghiệm thu:** rerun PASS không xóa lý do FAIL ban đầu.

### Bài F — Hai tests ảnh hưởng nhau khi chạy song song

**Mục tiêu:** tìm shared-state interference.

- Test A tạo order với namespace A; test B là scheduled purge job.
- Dùng latches/checkpoints để B chạy sau A commit, trước A assert.
- Tái hiện lỗi A một cách xác định.
- Kiểm tra B có cleanup query sai predicate/tenant không.
- Sửa cleanup theo run owner, chạy A+B parallel.
- Assert B không xóa order A và artifacts của failure trước sửa vẫn còn để review.

**Nghiệm thu:** sửa nguyên nhân shared-state, không chỉ chạy riêng A.

### Bài G — CI quality gate trên FAIL→PASS

**Mục tiêu:** báo cáo đúng sự kiện flaky.

1. Viết test fake có outcome FAIL ở attempt 1, PASS ở attempt 2.
2. CI lưu attempt-01 reports rồi mới rerun.
3. Dùng policy: critical test phải fail gate nếu pass-after-rerun; noncritical cần issue/owner.
4. Aggregate summary cho initial outcome, final attempt outcome, diagnostic classification.
5. Chứng minh exit code của job phản ánh gate, không bị `continue-on-error` che.
6. Tắt artifact uploader giả lập và xác minh `CAPTURE_INCOMPLETE` được báo.

**Nghiệm thu:** không mất failure gốc, không có xanh giả.

### Bài H — Tái hiện race với cùng seed và controlled schedule

**Mục tiêu:** chuyển symptom nondeterministic thành bug reproducible.

- Ghi random seed và business clock.
- Tạo hai workers dùng cùng PostgreSQL/Kafka.
- Dùng barrier điều khiển cạnh tranh giữa payment update và expiry/publish.
- Chạy stress 50 repetitions trên namespace riêng từng lần.
- Giữ artifact **lần FAIL đầu tiên**, không chỉ logs của repetition cuối.
- Thêm test deterministic với checkpoint làm regression guard sau khi fix.

**Nghiệm thu:** test không chỉ “giảm xác suất đỏ”, mà kiểm chứng invariant tại race boundary.

### Câu hỏi tự kiểm tra

1. Vì sao FAIL→PASS vẫn cần được ghi là flaky/non-deterministic?
2. Retry HTTP của service khác rerun JUnit test ở những điểm nào?
3. `maxRetries=2` thường tạo bao nhiêu total attempts nếu initial FAIL?
4. Vì sao phải có total rerun deadline bên cạnh attempt count?
5. “First failure” được định danh thế nào trên nhiều CI shards?
6. Vì sao tên method không đủ phân biệt mọi parameterized invocations?
7. First-failure stack trace có thể mất thông tin gì sau teardown?
8. `TestWatcher` có luôn chạy trước `@AfterEach` không?
9. Một exception handler phải làm gì sau khi lưu bằng chứng?
10. Nếu evidence upload thất bại, final report nên ghi gì?
11. Giữa clean-room rerun và replay với cùng seed khác nhau ra sao?
12. Tại sao cùng seed vẫn không tái hiện chính xác thread scheduling?
13. `--tests` của Gradle có đảm bảo container/DB state mới không?
14. Gradle task FROM-CACHE có tạo observation mới về flakiness không?
15. Test case PASS ở rerun mà producer ack trong failure đầu có nghĩa gì?
16. Vì sao Kafka consumer group cũ gây false FAIL/PASS ở rerun?
17. Vì sao đọc từ JPA persistence context cùng transaction không đủ chứng minh commit?
18. Testcontainers container “started” có bảo đảm Kafka consumer assigned không?
19. Quarantine cần owner và expiry như thế nào?
20. Khi nào timeout là lỗi infrastructure, khi nào là lỗi product?
21. Vì sao cần metrics first-attempt failure rate thay vì chỉ final pass rate?
22. Làm thế nào để không upload secrets trong failure bundle?
23. Cleanup resources trước hay sau capture, và tại sao?
24. Làm sao xác minh rerun PASS không bị event tồn dư attempt 1 gây ra?

## 34. Checklist trước khi cho phép chạy lại trong CI

### 34.1. Rerun policy

- [ ] Phân biệt test rerun với application retry và assertion polling.
- [ ] Có định nghĩa initial attempt, max reruns, tổng attempts và total elapsed budget.
- [ ] Chỉ rerun đúng failed test invocation, hoặc ghi rõ khi rerun class/job.
- [ ] Không dùng rerun vô hạn để tìm một PASS.
- [ ] Có policy rõ cho deterministic failure, infrastructure outage và crash.
- [ ] PASS sau FAIL được phân loại riêng và không xóa first-failure count.
- [ ] Gate critical tests có quy tắc pass-after-rerun công khai.

### 34.2. First-failure evidence

- [ ] Có pipeline ID, test ID, invocation ID, shard/fork và attempt index.
- [ ] Raw exception/stack trace/cause chain được lưu trước khi rerun.
- [ ] Timestamp UTC, random seed, Clock, timezone, flags, build SHA và image versions được ghi theo mức cần thiết.
- [ ] Logs/request journal/DB/event state được capture **trước destructive cleanup**.
- [ ] Mọi artifact thuộc attempt 1 có unique immutable path.
- [ ] Có manifest, status capture và checksum nếu cần.
- [ ] Capture error không nuốt assertion failure.
- [ ] Runner crash có external logs hoặc báo PARTIAL/CAPTURE_INCOMPLETE.
- [ ] Không có passwords, tokens, PII hoặc raw payment payload trong artifacts.

### 34.3. Boundary evidence

- [ ] Database snapshot đọc committed rows từ connection/transaction độc lập.
- [ ] Phân biệt save/flush/commit và unknown COMMIT outcome.
- [ ] Kafka evidence tách outbox, producer acknowledgement, broker record và consumer effect.
- [ ] Consumer group assignment/offset/seek policy được ghi khi liên quan.
- [ ] WireMock unmatched requests và scenario state được lưu trước reset.
- [ ] Testcontainers logs/exit code được lưu trước stop/remove.
- [ ] Timeout/network fault proxy settings và fault phase được ghi khi có injection.
- [ ] Tất cả evidence có correlation IDs để lọc theo attempt, không dựa trên global count.

### 34.4. Isolation và teardown

- [ ] Mỗi attempt có namespace/fixture/resources riêng hoặc reset có bằng chứng sạch.
- [ ] Không xóa shared DB tables, Redis DB, Kafka topic/group hoặc Docker containers.
- [ ] Dừng producers/consumers/schedules trước cleanup, chờ in-flight work.
- [ ] Cleanup failure được giữ lại và không che first failure.
- [ ] Không reuse stale Spring context/mapped ports mà không kiểm tra.
- [ ] Artifact của attempt 1 còn truy xuất được sau attempt 2/3 và cleanup.
- [ ] Nếu resource external phải giữ tạm để debug, có owner/TTL/retention.

### 34.5. CI và bảo trì

- [ ] JUnit lifecycle/callback ordering được kiểm chứng bằng focused test.
- [ ] Gradle/Maven retry plugin version/config được xác nhận, report đầy đủ attempts.
- [ ] Test task thật sự chạy, không trả cached/up-to-date result.
- [ ] Job-level retries và method-level attempts không bị gộp nhầm.
- [ ] Parallel artifacts không ghi đè nhau.
- [ ] Quarantine có issue, owner, thời hạn review và dedicated execution.
- [ ] Dashboard theo dõi first-failure rate, pass-after-rerun và evidence capture rate.
- [ ] Triage phân biệt quan sát, giả thuyết và root cause đã được xác minh.
- [ ] CI cuối cùng trả trạng thái phù hợp policy thay vì một PASS mập mờ.

## 35. Tổng kết

**Chạy lại có kiểm soát và giữ bằng chứng của lần thất bại đầu** là hai hoạt động phải được thiết kế cùng nhau. Rerun hữu hạn giúp đánh giá khả năng tái hiện; first-failure artifacts giúp hiểu nguyên nhân. Nếu rerun làm mất logs, DB state, Kafka offset, request journal hoặc exception gốc, nhóm đã đánh đổi bằng chứng quý nhất để lấy một lần PASS có thể chỉ là ngẫu nhiên.

Hãy thiết lập **logical test ID + attempt ID**, bất biến đường lưu attempt-01, giữ exception/cause/context và chụp dependency state **trước teardown**. Sau đó dọn resources theo owner, tạo môi trường cô lập, rerun theo count/time budget và tổng hợp outcomes có nghĩa: PASS, FAIL, REPRODUCIBLE_FAILURE, FLAKY, INFRA_RECOVERED hoặc INCONCLUSIVE. Clean-room rerun, same-seed replay và stress-concurrency rerun trả lời những câu hỏi khác nhau; phải ghi điều kiện thực để kết luận đúng.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, sử dụng **JUnit Platform, Spring TestContext, Gradle/Maven test reporting, Testcontainers, PostgreSQL, Kafka, WireMock và test fixtures có correlation IDs** để giữ bằng chứng từ API/service/DB/messaging/third-party. Khi một test đổi từ đỏ sang xanh, câu hỏi cần đặt không phải “có cho merge chưa?” trước tiên, mà là: **lần đầu đã chứng minh điều gì, bằng chứng còn nguyên không, điều kiện rerun khác gì, outcome có tái hiện không, và có thể biến triệu chứng thành một regression test xác định hay không?**
