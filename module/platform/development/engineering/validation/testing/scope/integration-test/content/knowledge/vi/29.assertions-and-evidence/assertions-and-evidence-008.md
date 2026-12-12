# Thông báo assertion nêu rõ điều kiện chờ và giá trị thực tế

> **Chương:** Assertion và bằng chứng  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định, dễ chẩn đoán trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết thông báo assertion mô tả **đối tượng**, **điều kiện cần đạt**, **giá trị thực tế**, **nguồn quan sát** và **thời gian chờ** thay vì chỉ báo `expected/actual` thiếu ngữ cảnh.
2. Phân biệt **assertion về giá trị tức thời** với **assertion về trạng thái phải đạt được trong một deadline** và **assertion về trạng thái phải duy trì ổn định**.
3. Dùng AssertJ `as(...)`, `withFailMessage(...)`, JUnit `assertAll(...)` và Awaitility `alias(...)`/`untilAsserted(...)` đúng vai trò.
4. Ghi nhận **last observed state** qua mỗi lần polling mà không che lỗi thật, không biến failed business state thành một “timeout” mơ hồ.
5. Báo lỗi rõ khi kết quả đến từ HTTP response, PostgreSQL row, outbox event, Kafka consumer hay external HTTP provider, không trộn các ranh giới thành một oracle.
6. Tạo integration test Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers với một worker bất đồng bộ được điều khiển bằng test gate; kiểm từ HTTP 202 tới terminal state.
7. Tiêm lỗi vào worker và xác minh `FAILED` cùng error code an toàn, business effect không tồn tại; xây failure message có ích khi deadline hết.
8. Viết assertion âm về **không có side effect** với phạm vi và mốc thời gian đúng, tránh coi “không thấy sau 100 ms” là “không bao giờ xảy ra”.
9. Thiết kế diagnostics cho Kafka/WireMock, retry/idempotency, concurrency, SQL transaction và eventual consistency để CI failure có thể tái hiện.
10. Giới hạn thông tin trong failure report: dùng synthetic IDs, không tiết lộ credential, access token, secret hoặc dữ liệu cá nhân.

## 1. Khi integration test đỏ, thông báo cần giúp trả lời điều gì?

Giả sử API nhận yêu cầu tạo báo cáo:

```text
POST /report-jobs
    -> HTTP 202 Accepted + jobId
    -> PostgreSQL report_jobs: PENDING
    -> background worker: RUNNING
    -> PostgreSQL report_artifacts: output committed
    -> report_jobs: SUCCEEDED
GET /report-jobs/{jobId}
    -> PENDING | RUNNING | SUCCEEDED | FAILED
```

Một bài test kiểm thử bất đồng bộ có thể viết:

```java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(getStatus(jobId)).isEqualTo("SUCCEEDED"));
```

Khi thất bại, một số phiên bản thư viện có thể in phần assertion `expected: SUCCEEDED, actual: RUNNING`. Đây là điểm bắt đầu, nhưng người điều tra CI còn cần biết:

- **Job nào?** `jobId`/`requestId` synthetic của test.
- **Điều kiện nào?** Trạng thái terminal phải là `SUCCEEDED` và artifact đã commit.
- **Chờ bao lâu?** Deadline 10 giây; elapsed thực tế 10.2 giây hay 1 giây?
- **Quan sát qua đâu?** `GET /report-jobs/{id}`, query PostgreSQL hay Kafka?
- **Giá trị thực tế cuối cùng?** `PENDING`, `RUNNING`, `FAILED`, HTTP 503 hay response body rỗng?
- **Có trạng thái trung gian nào?** PENDING→RUNNING; có tiến triển hay dừng yên?
- **Đã polling bao nhiêu lần?** Có cần kiểm tra service bị treo hoặc dependency chưa ready?
- **Lỗi business terminal hay chỉ chậm?** FAILED + `WORKER_FAILED` là một kết quả khác với RUNNING quá deadline.
- **Bằng chứng nào chưa được kiểm?** Job SUCCEEDED không tự chứng minh Kafka consumer downstream đã xử lý.

Ví dụ một thông báo **có khả năng hành động**:

```text
Job convergence assertion failed
jobId=7a80105c-5e4b-4cda-9cdb-f3fe971d48a2
source=GET /report-jobs/{jobId}
expected=state SUCCEEDED within 10s
lastObservedHttp=200
lastObservedState=RUNNING
lastObservedErrorCode=<none>
pollAttempts=51
elapsedMs=10124
scope=public job-status API
nextCheck=worker logs by synthetic jobId; DB lock/queue status
```

Các giá trị trên **chỉ minh họa** một failure report. Test thật phải lấy `actual`, attempts và elapsed từ quan sát; **không hardcode** chúng trong thông báo để trông “rõ ràng”.

## 2. Sáu mảnh của thông báo assertion tốt

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject/identity** | Đang kiểm tài nguyên nào? | `jobId=...` hoặc `requestId=...` |
| **Expected condition** | Chính xác điều gì phải đúng? | `state=SUCCEEDED AND artifactCount=1` |
| **Actual observation** | Giá trị gần nhất thực sự nhìn thấy? | `state=RUNNING, artifactCount=0` |
| **Source/boundary** | Đọc ở đâu, có quyền kết luận gì? | `HTTP GET /report-jobs/{id}` |
| **Time/retry context** | Đã đợi/poll bao lâu, tối đa bao lâu? | `elapsed=10.1s, deadline=10s, polls=51` |
| **Safe diagnostic context** | Có ID/error code/fault marker giúp tìm nguyên nhân? | `errorCode=DB_TIMEOUT, requestId=...` |

Một mẫu ngắn:

```text
<subject> expected <business condition>
within <deadline> at <source>;
last observed <actual> after <elapsed>/<polls>;
correlation=<synthetic identifier>
```

**Không phải assertion nào cũng cần cả sáu mảnh.** Một phép kiểm synchronous `remaining=0` chỉ cần resource ID, expected/actual và nguồn DB. Một test eventual consistency thường cần thời gian và last-observed snapshot để tránh “Timed out waiting for condition” vô nghĩa.

### 2.1. Giá trị quan sát được phải là giá trị thật

Sai:

```java
assertThat(status)
    .as("Job must be SUCCEEDED; actual should be SUCCEEDED")
    .isEqualTo("SUCCEEDED");
```

Mô tả chỉ lặp điều kỳ vọng, không chứa `status` đã đọc. Tốt hơn:

```java
assertThat(status)
    .as("jobId=%s, expected state=SUCCEEDED, actual state=%s",
        jobId, status)
    .isEqualTo("SUCCEEDED");
```

AssertJ thường đã hiển thị expected/actual cho `isEqualTo`. Phần `as` chủ yếu bổ sung **business identity và nguồn**, không nhất thiết phải copy lại giá trị nếu framework đã in rõ. Nhưng trong polling qua nhiều trạng thái, snapshot cuối vẫn rất hữu ích.

### 2.2. Đừng xây failure message từ lần đọc thứ hai

Nguy hiểm:

```java
assertThat(readStatus(jobId))
    .as("actual=%s", readStatus(jobId))
    .isEqualTo("SUCCEEDED");
```

Hai lời gọi `readStatus` có thể trả **hai trạng thái khác nhau** vì worker tiến triển giữa chúng. Thông báo nói actual=SUCCEEDED trong khi assertion đã so RUNNING, hoặc ngược lại.

Đúng:

```java
String observed = readStatus(jobId);

assertThat(observed)
    .as("jobId=%s, source=job-status API", jobId)
    .isEqualTo("SUCCEEDED");
```

**Chụp một snapshot và dùng cùng snapshot để assert, ghi log, hoặc xây thông báo.**

## 3. Phân biệt ba dạng assertion theo thời gian

| Loại | Điều kiện | Kỹ thuật | Bẫy |
| --- | --- | --- | --- |
| **Now/immediate** | Giá trị **hiện tại** phải đúng | AssertJ/JUnit trực tiếp | Đọc async state trước khi hội tụ |
| **Eventually** | Giá trị **phải đạt** trong deadline | Awaitility `untilAsserted`/`until` | Không lưu last actual, timeout mơ hồ |
| **Always/continuously** | Giá trị **phải giữ** trong một cửa sổ quan sát | Awaitility `during`/controlled observation | Thấy đúng một lần ≠ luôn đúng |
| **Never within bounded window** | Không quan sát effect trong một khoảng xác định | Controlled consumer/worker + window | Không chứng minh “không bao giờ” |
| **Terminal transition** | Trạng thái kết thúc SUCCEEDED/FAILED/CANCELLED phải xuất hiện | State-machine-aware polling | Coi FAILED như PENDING và đợi hết deadline |
| **Atomicity at commit** | Sau transaction kết thúc, state phải nhất quán | Query DB sau commit | Nhầm flush với commit |

### 3.1. Synchronous assertion

Sau `POST` synchronous mà contract hứa transaction đã commit trước response:

```java
assertThat(response.getStatusCode())
    .as("POST /enrollments for requestId=%s", requestId)
    .isEqualTo(HttpStatus.CREATED);

int count = jdbc.queryForObject("""
    SELECT COUNT(*) FROM enrollments
    WHERE request_id = ?
    """, Integer.class, requestId);

assertThat(count)
    .as("committed enrollment rows for requestId=%s",
        requestId)
    .isEqualTo(1);
```

Không cần Awaitility chỉ để đợi một transaction đã hoàn tất **nếu** không có asynchronous read model/replica trong scope.

### 3.2. Eventually assertion

Sau `202 Accepted`, worker chạy ở thread khác:

```java
await()
    .alias("job " + jobId + " must reach SUCCEEDED")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(150))
    .untilAsserted(() -> {
        JobView observed = getJob(jobId);
        assertThat(observed.state())
            .as("jobId=%s source=GET /report-jobs, actual=%s",
                jobId, observed.state())
            .isEqualTo("SUCCEEDED");
    });
```

`untilAsserted` gọi lại lambda khi assertion chưa đạt, theo cấu hình polling. Deadline của Awaitility là **deadline chờ trong test**, không tự chứng minh p95 latency hoặc SLO production.

### 3.3. Trạng thái phải duy trì

Đôi khi yêu cầu là “trong khoảng 1 giây, sau khi job terminal không được quay lại RUNNING” hoặc “capacity không bao giờ âm trong một cửa sổ quan sát”.

Với Awaitility phiên bản hỗ trợ `during`:

```java
JobAssertions.awaitState(
    http, jobId, "SUCCEEDED", Duration.ofSeconds(10));

await()
    .alias("jobId=" + jobId + " remains SUCCEEDED")
    .during(Duration.ofSeconds(1))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(100))
    .until(() ->
        "SUCCEEDED".equals(getJob(jobId).state()));
```

**Giới hạn:** đây là kiểm tra các mẫu được polling trong khoảng thời gian, không phải phép chứng minh toán học cho mọi thời điểm giữa hai polls. Với invariant DB nghiêm ngặt, constraint/transaction oracle là bằng chứng mạnh hơn; test `during` có thể bổ sung giám sát.

### 3.4. Test âm với async không được nói quá

“Không đọc được record trong 300 ms” chỉ cho biết **không quan sát thấy record trong cửa sổ đó**. Nếu muốn chứng minh không thể phát event sau invalid request, có thể kiểm không có outbox record đã commit tại nguồn, không có pending task cho business key và worker lifecycle đã kết thúc. Đừng ghi failure message “event never published” khi oracle chỉ poll trong một thời gian ngắn.

## 4. AssertJ và JUnit: công cụ viết thông báo sáng rõ

### 4.1. AssertJ `as` mô tả assertion subject

```java
assertThat(response.getStatusCode())
    .as("requestId=%s: POST /enrollments status", requestId)
    .isEqualTo(HttpStatus.CREATED);

assertThat(body.enrollmentId())
    .as("requestId=%s: enrollment ID in response", requestId)
    .isNotNull();
```

`as` thường đặt mô tả trước expected/actual do AssertJ in thêm. Hãy để mô tả nêu **ý nghĩa nghiệp vụ** chứ không lặp lại “assert equals”.

### 4.2. AssertJ `withFailMessage` khi cần toàn quyền diễn đạt

```java
assertThat(actualCount)
    .withFailMessage(
        "requestId=%s expected 1 committed outbox event, " +
        "actual=%d; source=PostgreSQL outbox_events",
        requestId, actualCount)
    .isEqualTo(1);
```

`withFailMessage` có thể thay thế message mặc định của AssertJ cho assertion này. Nếu không cần cấu trúc tùy biến, ưu tiên `as` để giữ expected/actual hiển thị tự nhiên. Tránh message mơ hồ như `"Test failed"`.

### 4.3. JUnit `assertEquals` message supplier

```java
assertEquals(
    "SUCCEEDED",
    actualState,
    () -> "jobId=" + jobId +
          " expected SUCCEEDED; actual=" + actualState +
          "; source=job status API");
```

Supplier trì hoãn xây message đến khi cần (tùy assertion overload), hữu ích khi message hơi tốn chi phí. Không đặt một query DB/network khác bên trong supplier: sau lúc assert, state có thể đã thay đổi và gây mâu thuẫn với actual gốc.

### 4.4. `assertAll`: gộp bằng chứng cùng snapshot

```java
JobView view = readJob(jobId);

assertAll(
    "job status snapshot for " + jobId,
    () -> assertEquals("SUCCEEDED", view.state()),
    () -> assertNotNull(view.resultRef()),
    () -> assertNull(view.errorCode()));
```

`assertAll` giúp thấy nhiều vấn đề của **cùng snapshot**. Đừng gọi `readJob` trong từng lambda rồi gộp kết quả của nhiều thời điểm khác nhau.

### 4.5. `SoftAssertions` trong polling

Có thể dùng AssertJ `SoftAssertions.assertSoftly` để đánh giá nhiều trường cùng một poll, nhưng mỗi poll phải có **soft assertions object mới** và `assertAll()` tương ứng. Nếu dùng một collector dùng chung giữa các polls, lỗi của poll cũ có thể tồn tại sau khi condition đã đạt, khiến test fail sai.

Với Awaitility, một hoặc vài assertions độc lập trong `untilAsserted` thường dễ hiểu hơn một khối soft assertions phức tạp.

### 4.6. “Assertion message” không chỉ nằm ở exception cuối cùng

Khi test lỗi:

- **Tên test** phải nói scenario (ví dụ `failsWithObservedStateWhenWorkerNeverCompletes`).
- **Awaitility alias** nói điều kiện chờ.
- **AssertJ description** nêu resource/snapshot.
- **Terminal message** tổng hợp expected, actual, elapsed và source.
- **Structured logs/traces** cho phép điều tra bằng synthetic IDs.
- **CI artifact** nên có cả nguyên nhân gốc/stacktrace của test harness khi cần, không thay bằng câu “timeout” làm mất cause.

## 5. Cấu trúc polling giúp không mất giá trị thực tế cuối

### 5.1. Vấn đề: chỉ biết hết thời gian, không biết cuối cùng thấy gì

Một mã dạng này chạy được:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() ->
        "SUCCEEDED".equals(getJob(jobId).state()));
```

Nhưng biểu thức trả boolean, nên message timeout có thể chỉ nói điều kiện vẫn false. Test không ghi lại `RUNNING`, `FAILED`, error code hay HTTP status. Người điều tra phải chạy lại hoặc lục log để tìm nguyên nhân.

### 5.2. Giải pháp: một immutable observation mỗi poll

Mỗi lần poll, tạo một snapshot:

```java
record JobObservation(
    int httpStatus,
    String state,
    String resultRef,
    String errorCode) {
}
```

Chụp từ **một** `GET /report-jobs/{id}`:

```java
ResponseEntity<JobView> response = http.getForEntity(
    "/report-jobs/" + jobId, JobView.class);

JobView body = response.getBody();

JobObservation observed = new JobObservation(
    response.getStatusCode().value(),
    body == null ? "<no-body>" : body.state(),
    body == null ? null : body.resultRef(),
    body == null ? null : body.errorCode());
```

Lưu snapshot cuối vào `AtomicReference<JobObservation>` để khi timeout có thể in đúng giá trị đã thấy, kể cả lúc `untilAsserted` thực hiện nhiều polls.

### 5.3. Không kéo diagnostics qua boundary làm sai tình huống

Nếu bài test kiểm **public HTTP status API**, mỗi poll nên gọi HTTP thật. Không trộn một `GET` rồi lấy `actual` từ DB riêng mà gắn nhãn “actual from HTTP”, vì replication/cache/serialization có thể khiến chúng khác nhau.

Khi cần so nhiều boundary, ghi rõ từng nguồn:

```text
publicApi.state=RUNNING
primaryDb.state=SUCCEEDED
observedAt=<timestamp>
interpretation=possible stale read path or cache
```

Hai values khác nhau chưa chắc bug: phải xét consistency contract và thời điểm đo.

### 5.4. Không biến observability thành tác động phụ

- Snapshot function nên **read-only**, không sửa state hoặc trigger retry.
- Đừng poll endpoint `POST` để “hỏi kết quả”.
- Không gọi external provider hàng trăm lần chỉ để in diagnostic.
- Poll interval cần giới hạn; 1 ms polling có thể tự tạo DB contention.
- Không ghi mọi UUID vào metric labels high-cardinality.
- Không gắn token/password/PII vào assertion message.

## 6. Thiết kế bài thực hành: job trạng thái và artifact

### 6.1. Contract

Ứng dụng cho phép:

```http
POST /report-jobs HTTP/1.1

HTTP/1.1 202 Accepted
Location: /report-jobs/9d10df48-ab52-4264-8442-862da07364cb
Content-Type: application/json

{"jobId":"9d10df48-ab52-4264-8442-862da07364cb"}
```

Client poll:

```http
GET /report-jobs/9d10df48-ab52-4264-8442-862da07364cb

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"9d10df48-ab52-4264-8442-862da07364cb",
  "state":"RUNNING",
  "resultRef":null,
  "errorCode":null
}
```

State machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    PENDING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Contract minh họa:

- `POST` tạo một `jobId` mới và ghi `PENDING` bền vững **trước** khi trả 202.
- Worker chạy async, có thể chuyển `RUNNING` rồi `SUCCEEDED` hoặc `FAILED`.
- Khi `SUCCEEDED`, một `report_artifacts` row tồn tại trong PostgreSQL và `resultRef` có giá trị.
- Khi `FAILED` trước artifact commit, không có artifact; `errorCode` thuộc tập mã an toàn.
- `GET` trả state mới nhất từ database primary trong ví dụ (không có replica/cache).
- Test không giả định HTTP 202 nghĩa là job đã xong.
- Test sẽ dùng **gate do test sở hữu** để giữ worker ở PENDING một cách deterministic; production gate không chặn.
- Để đơn giản, worker chạy trong cùng JVM và task executor in-memory. Bài không tuyên bố durability qua process crash; production cần durable job queue/claim/recovery phù hợp.

### 6.2. PostgreSQL migration

```sql
CREATE TABLE report_jobs (
    job_id      UUID PRIMARY KEY,
    state       VARCHAR(20) NOT NULL
                CHECK (state IN (
                    'PENDING','RUNNING','SUCCEEDED','FAILED')),
    result_ref  VARCHAR(240),
    error_code  VARCHAR(80),
    created_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE report_artifacts (
    job_id      UUID PRIMARY KEY
                REFERENCES report_jobs(job_id),
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP
);
```

Một business requirement có thể cần index theo `state`/`updated_at` để tìm stuck jobs; schema này chỉ minh họa observability và transaction. Migration cần chạy bằng Flyway/Liquibase trong test, không giả định schema thủ công tồn tại.

### 6.3. DTO/contract và test-only interfaces

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

record JobAccepted(UUID jobId) {}

record JobView(
    UUID jobId,
    String state,
    String resultRef,
    String errorCode) {}

interface WorkerGate {
    void beforeWork(UUID jobId);
}

interface WorkerFailureProbe {
    void beforeArtifactWrite(UUID jobId);
}

@Component
class NoopWorkerGate implements WorkerGate {
    @Override
    public void beforeWork(UUID jobId) { }
}

@Component
class NoopWorkerFailureProbe
        implements WorkerFailureProbe {
    @Override
    public void beforeArtifactWrite(UUID jobId) { }
}
```

Các classes trong ví dụ giả định nằm cùng một package trong project Java 17+, imports Spring `@Component`/các imports liên quan được bổ sung khi tách thành file riêng. `WorkerGate` và `WorkerFailureProbe` là các seams được production dùng no-op; implementation test override bằng `@Primary`. Chúng không phải tính năng của public API.

### 6.4. Executor hữu hạn thay vì sinh thread thủ công mỗi request

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class ReportWorkerConfig {

    @Bean("reportWorkerExecutor")
    ThreadPoolTaskExecutor reportWorkerExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("report-worker-");
        return executor; // Spring khởi tạo và quản lý lifecycle.
    }
}
```

Đây là demo in-memory executor; **nếu process dừng sau khi POST ghi PENDING nhưng trước khi thread chạy**, job có thể kẹt PENDING. Để làm job bền vững cần outbox/durable queue, recovery và worker lease. Test ở bài này cố ý kiểm message quality của trạng thái quan sát **trong một process sống**.

### 6.5. Service: tách transaction RUNNING và transaction SUCCEEDED

```java
import java.util.UUID;
import java.util.concurrent.Executor;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class ReportJobService {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final Executor executor;
    private final WorkerGate gate;
    private final WorkerFailureProbe probe;

    ReportJobService(
            JdbcTemplate jdbc,
            TransactionTemplate tx,
            @Qualifier("reportWorkerExecutor") Executor executor,
            WorkerGate gate,
            WorkerFailureProbe probe) {
        this.jdbc = jdbc;
        this.tx = tx;
        this.executor = executor;
        this.gate = gate;
        this.probe = probe;
    }

    UUID submit() {
        UUID jobId = UUID.randomUUID();

        // Không ở trong một test-level/business @Transactional:
        // JDBC autocommit ghi PENDING trước khi schedule task.
        jdbc.update("""
            INSERT INTO report_jobs(job_id, state)
            VALUES (?, 'PENDING')
            """, jobId);

        executor.execute(() -> process(jobId));
        return jobId;
    }

    private void process(UUID jobId) {
        try {
            // Test có thể block trước RUNNING, không sleep.
            gate.beforeWork(jobId);

            tx.executeWithoutResult(status ->
                jdbc.update("""
                    UPDATE report_jobs
                    SET state='RUNNING',
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                    """, jobId));

            // Transaction riêng cho artifact và terminal status.
            tx.executeWithoutResult(status -> {
                probe.beforeArtifactWrite(jobId);

                jdbc.update("""
                    INSERT INTO report_artifacts(job_id, payload)
                    VALUES (?, ?::jsonb)
                    """, jobId, "{\"rows\":1}");

                jdbc.update("""
                    UPDATE report_jobs
                    SET state='SUCCEEDED',
                        result_ref=?,
                        error_code=NULL,
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                    """, "artifact:" + jobId, jobId);
            });
        } catch (RuntimeException failure) {
            // Chỉ ghi status lỗi ở transaction mới.
            // Không lộ exception message/stacktrace qua HTTP.
            tx.executeWithoutResult(status ->
                jdbc.update("""
                    UPDATE report_jobs
                    SET state='FAILED',
                        error_code='WORKER_FAILED',
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                      AND state <> 'SUCCEEDED'
                    """, jobId));
        }
    }

    JobView find(UUID jobId) {
        return jdbc.query("""
            SELECT job_id, state, result_ref, error_code
            FROM report_jobs
            WHERE job_id=?
            """,
            rs -> rs.next()
                ? new JobView(
                    rs.getObject("job_id", UUID.class),
                    rs.getString("state"),
                    rs.getString("result_ref"),
                    rs.getString("error_code"))
                : null,
            jobId);
    }
}
```

Đặc điểm cần nắm:

- `submit` ghi PENDING qua JDBC auto-commit rồi enqueue worker. Code giả định không có outer transaction; nếu caller bọc `submit` bằng `@Transactional`, logic phải chuyển sang after-commit scheduling hoặc durable outbox để tránh race với uncommitted fixture.
- `RUNNING` được commit riêng, nên GET có thể quan sát trạng thái trung gian. Nếu chuyển RUNNING và SUCCEEDED trong cùng transaction, bên ngoài thường chỉ thấy PENDING→SUCCEEDED.
- Artifact insert và `SUCCEEDED` commit/rollback cùng nhau. Nếu `probe` ném exception trước insert, transaction đó rollback và transaction xử lý lỗi đánh dấu FAILED.
- Nếu lỗi hạ tầng xảy ra sau artifact/SUCCEEDED commit nhưng trước method return, catch branch không được ghi đè SUCCEEDED do `WHERE state <> 'SUCCEEDED'`. Trong production, lost DB commit response vẫn có thể tạo UNKNOWN và cần reconciliation.
- Nếu process bị kill, caught exception không chạy và row có thể đứng RUNNING; cần scheduler/reconciler ngoài scope.
- Nếu executor từ chối task ngay sau INSERT PENDING, demo chưa rollback/mark failed; production phải xử lý rejection/durable recovery.
- Test code không cố mô phỏng broker/network timing; chủ đề là thông báo assertion có đúng **giá trị quan sát thật** hay không.

### 6.6. Controller: response công khai

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/report-jobs")
class ReportJobController {

    private final ReportJobService jobs;

    ReportJobController(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @PostMapping
    ResponseEntity<JobAccepted> submit() {
        UUID jobId = jobs.submit();

        return ResponseEntity.accepted()
            .location(URI.create("/report-jobs/" + jobId))
            .body(new JobAccepted(jobId));
    }

    @GetMapping("/{jobId}")
    JobView status(@PathVariable UUID jobId) {
        JobView view = jobs.find(jobId);
        if (view == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Job not found");
        }
        return view;
    }
}
```

Nếu cần security, ownership hoặc tenant scoping, implement và test các boundary đó riêng. Demo chỉ sử dụng synthetic job IDs, không gửi PII. Hợp đồng HTTP ở đây có thể trả 202 khi worker hoàn thành cực nhanh; test vẫn không assume PENDING nếu không có controlled gate.

## 7. Test gate và failpoint để quan sát deterministic

### 7.1. Vì sao phải dùng gate thay vì `Thread.sleep`?

Một test cố tình đợi 100ms rồi assert PENDING có thể fail trên máy nhanh (worker xong trước 100ms) hoặc trên máy chậm (HTTP chưa đến server). Gate cho phép JUnit **biết chắc worker đã đến điểm chặn** và chưa được release.

### 7.2. Gate với hai latches và deadline

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ControlledWorkerGate implements WorkerGate {

    private volatile CountDownLatch entered =
        new CountDownLatch(1);
    private volatile CountDownLatch release =
        new CountDownLatch(1);

    void reset() {
        entered = new CountDownLatch(1);
        release = new CountDownLatch(1);
    }

    @Override
    public void beforeWork(UUID jobId) {
        CountDownLatch localEntered = entered;
        CountDownLatch localRelease = release;

        localEntered.countDown();

        try {
            if (!localRelease.await(
                    12, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "test gate not released");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "test worker interrupted", ex);
        }
    }

    boolean awaitWorkerEntered(Duration timeout)
            throws InterruptedException {
        return entered.await(
            timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    void releaseWorker() {
        release.countDown();
    }
}
```

Timeout 12 giây ngăn worker thread bị chặn vô hạn, không phải SLO của tính năng tạo báo cáo. Khi test fail, phải `releaseWorker()` trong `finally` để teardown không giữ executor threads. Nếu JUnit chạy parallel nhiều jobs trong cùng context, cần gate keyed theo jobId hoặc context riêng; ví dụ mặc định chỉ phục vụ các tests tuần tự.

### 7.3. Failpoint một lần

```java
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

final class FailNextArtifactWrite
        implements WorkerFailureProbe {

    private final AtomicBoolean next =
        new AtomicBoolean(false);

    void failNext() {
        next.set(true);
    }

    void reset() {
        next.set(false);
    }

    @Override
    public void beforeArtifactWrite(UUID jobId) {
        if (next.compareAndSet(true, false)) {
            throw new IllegalStateException(
                "synthetic artifact failure");
        }
    }
}
```

Failpoint ném lỗi **trước artifact INSERT** và sau RUNNING commit. Trạng thái business cuối được mong đợi: `FAILED` + error code `WORKER_FAILED`, không có artifact. Đây là **application failpoint**, không được gọi là PostgreSQL connection reset hay Kafka failure.

### 7.4. Chỉ test class override no-op hooks

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class ReportFaultTestBeans {

    @Bean
    @Primary
    ControlledWorkerGate controlledWorkerGate() {
        return new ControlledWorkerGate();
    }

    @Bean
    @Primary
    FailNextArtifactWrite failNextArtifactWrite() {
        return new FailNextArtifactWrite();
    }
}
```

Hai beans test được chọn thay no-op qua `@Primary`. Bảo đảm worker test context không bật thêm scheduler từ suite khác cùng dùng gate hoặc failpoint mutable.
## 8. Xây một helper Awaitility lưu last observed state

### 8.1. Nguyên tắc thiết kế

Một helper kiểm `jobId` đạt trạng thái `expected` cần:

1. Dùng **public status API** để đọc một snapshot mỗi poll.
2. Ghi lại HTTP status, job state, resultRef và safe errorCode của snapshot đó.
3. Cập nhật số polls và elapsed tính bằng `System.nanoTime()`.
4. Assert đúng expectation trong `untilAsserted`; không trả boolean đơn thuần làm mất actual.
5. Nếu gặp một **terminal FAILED** trong khi chờ SUCCEEDED, dừng sớm với thông báo terminal failure, không chờ hết 10s rồi báo timeout.
6. Khi deadline hết mà chưa đạt expected, báo cả expected, last actual, source, elapsed, deadline, polls, safe IDs.
7. Giữ cause `ConditionTimeoutException` trong lỗi mới để stack trace còn thông tin thư viện.
8. Không gọi lại GET chỉ để tạo thông báo timeout: giá trị mới có thể khác last actual từng được assert.

### 8.2. Helper `JobAssertions.awaitState`

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.awaitility.core.ConditionTimeoutException;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

final class JobAssertions {

    private JobAssertions() {}

    private record JobObservation(
            int httpStatus,
            String state,
            String resultRef,
            String errorCode) {

        static JobObservation from(
                ResponseEntity<JobView> response) {
            JobView body = response.getBody();
            return new JobObservation(
                response.getStatusCode().value(),
                body == null ? "<no-body>" : body.state(),
                body == null ? null : body.resultRef(),
                body == null ? null : body.errorCode());
        }
    }

    static JobView awaitState(
            TestRestTemplate http,
            UUID jobId,
            String expectedState,
            Duration deadline) {

        AtomicReference<JobObservation> last =
            new AtomicReference<>(
                new JobObservation(
                    -1, "<not-observed>", null, null));

        AtomicReference<JobView> successfulBody =
            new AtomicReference<>();

        AtomicInteger polls = new AtomicInteger();
        long startedNanos = System.nanoTime();

        try {
            await()
                .alias("jobId=" + jobId +
                       " expectedState=" + expectedState)
                .atMost(deadline)
                .pollInterval(Duration.ofMillis(150))
                .untilAsserted(() -> {
                    ResponseEntity<JobView> response =
                        http.getForEntity(
                            "/report-jobs/" + jobId,
                            JobView.class);

                    JobObservation observed =
                        JobObservation.from(response);

                    last.set(observed);
                    polls.incrementAndGet();

                    assertThat(response.getStatusCode())
                        .as("jobId=%s status GET response; " +
                            "source=GET /report-jobs/{jobId}",
                            jobId)
                        .isEqualTo(HttpStatus.OK);

                    JobView body = response.getBody();

                    assertThat(body)
                        .as("jobId=%s has a JSON status body",
                            jobId)
                        .isNotNull();

                    // FAILED là terminal của demo.
                    // Nếu muốn SUCCEEDED, không poll vô ích
                    // cho đến deadline khi đã thấy FAILED.
                    if ("FAILED".equals(body.state())
                            && !"FAILED".equals(expectedState)) {
                        throw new JobTerminalFailure(
                            "jobId=" + jobId +
                            " expected=state " + expectedState +
                            "; actual=FAILED" +
                            "; errorCode=" + body.errorCode() +
                            "; source=GET /report-jobs/{jobId}");
                    }

                    assertThat(body.state())
                        .as("jobId=%s expectedState=%s; " +
                            "actualState=%s; source=GET job status",
                            jobId, expectedState, body.state())
                        .isEqualTo(expectedState);

                    successfulBody.set(body);
                });
        } catch (ConditionTimeoutException timeout) {
            JobObservation observed = last.get();

            long elapsedMs = TimeUnit.NANOSECONDS
                .toMillis(
                    System.nanoTime() - startedNanos);

            throw new AssertionError(
                "Job-state convergence assertion timed out: " +
                "jobId=" + jobId +
                "; source=GET /report-jobs/{jobId}" +
                "; expected=state " + expectedState +
                " within " + deadline +
                "; lastObservedHttp=" + observed.httpStatus() +
                "; lastObservedState=" + observed.state() +
                "; lastObservedResultRef=" +
                    observed.resultRef() +
                "; lastObservedErrorCode=" +
                    observed.errorCode() +
                "; polls=" + polls.get() +
                "; elapsedMs=" + elapsedMs,
                timeout);
        }

        return successfulBody.get();
    }

    private static final class JobTerminalFailure
            extends IllegalStateException {
        JobTerminalFailure(String message) {
            super(message);
        }
    }
}
```

### 8.3. Điều helper làm đúng

- `JobObservation` là immutable snapshot của **một HTTP GET**.
- `last.set(observed)` diễn ra trước assertions, nên cả lần poll không đạt trạng thái đều để lại actual để in ở timeout.
- `AtomicReference` phù hợp vì Awaitility có thể thực thi polling trên thread khác theo cấu hình; không giả định local variable mutable đủ visibility.
- `AtomicInteger` đếm số **lần đọc HTTP thành công tới bước tạo snapshot**, không phải toàn bộ mạng retries/attempts ở client.
- `System.nanoTime()` dùng đo elapsed monotonic; không dùng `Instant.now()` để đo duration trong môi trường đồng hồ hệ thống thay đổi.
- `ConditionTimeoutException` được wrap với cause; message cuối có nguồn, expected, actual, deadline, elapsed và polls.
- Khi gặp `FAILED` terminal (mà không mong FAILED), helper ném một `IllegalStateException` có ý nghĩa, không chờ hết deadline.
- Khi test **mong** FAILED, helper vẫn trả về body có errorCode để assert tiếp.
- Không đọc DB ngầm trong helper rồi gắn nhãn HTTP; source là rõ ràng.

### 8.4. Giới hạn và những điều cần tùy chỉnh khi áp dụng

- Helper giả định `JobView.state()` chỉ thuộc `PENDING/RUNNING/SUCCEEDED/FAILED`; nếu có `CANCELLED/TIMED_OUT/UNKNOWN`, cần mở rộng logic terminal theo state machine thực.
- Nếu status API trả HTTP 404 lúc mới enqueue vì eventual read model, cần định nghĩa 404 trong cửa sổ đầu có được retry hay là lỗi contract; hiện tại helper sẽ retry assertion không đạt HTTP 200 tới deadline.
- Nếu status API trả 401/403, nên coi đó là lỗi security **fail-fast**, không retry đến deadline.
- HTTP I/O exception từ `getForEntity` có thể thoát ngay. Điều này giữ nguyên signal thay vì dùng `ignoreExceptions()` cho mọi loại lỗi. Nếu policy cho phép retry transient 503, hãy phân loại riêng, ghi last error và bounded retry.
- Khi worker FAILED mà caller chờ FAILED, helper trả trạng thái terminal đúng. Cần assert cả error code và **business side effects** bên ngoài helper.
- Message cuối chỉ có safe fields. Nếu resultRef hoặc errorCode có thể chứa user input/secret, cần redact hoặc dùng mã đã chuẩn hóa.
- `JobTerminalFailure` xảy ra **ngoài** nhánh AssertionError, nên Awaitility thông thường không retry nó. Không bật `ignoreExceptions()` rộng hoặc cấu hình bắt mọi exception nếu muốn fail-fast giữ ý nghĩa.
- Nếu muốn hỗ trợ multi-stage conditions (ví dụ `SUCCEEDED AND artifactCount=1`), helper nên nhận predicate/assertion riêng và snapshot cùng phiên quan sát, thay vì hardcode status-only.

### 8.5. Ví dụ failure message do helper tạo

Nếu worker chưa được release khỏi gate:

```text
Job-state convergence assertion timed out:
jobId=<synthetic UUID>;
source=GET /report-jobs/{jobId};
expected=state SUCCEEDED within PT0.65S;
lastObservedHttp=200;
lastObservedState=PENDING;
lastObservedResultRef=null;
lastObservedErrorCode=null;
polls=5;
elapsedMs=667
```

Cấu trúc `PT0.65S` là dạng `Duration.toString()` theo Java, không phải format bắt buộc. Poll count và elapsed là giá trị **thực tế của run**, không nên assert chúng bằng con số cố định.

Nếu worker FAILED sớm, thông báo terminal:

```text
jobId=<synthetic UUID>;
expected=state SUCCEEDED;
actual=FAILED;
errorCode=WORKER_FAILED;
source=GET /report-jobs/{jobId}
```

Như vậy người điều tra không mất thời gian đọc một dòng “Condition timed out” khi hệ thống thực ra đã biết công việc kết thúc thất bại.

## 9. Integration test JUnit với worker điều khiển được

### 9.1. Test configuration

Ví dụ dùng Spring Boot 3.1+ (`@ServiceConnection`), JUnit Jupiter, AssertJ, Awaitility, Spring MVC/JDBC và PostgreSQL Testcontainers. Migration ở mục 6 cần được đưa vào Flyway/Liquibase thực. Các classes `ReportJobService`, `ReportJobController`, `ReportWorkerConfig`, `ReportFaultTestBeans`, `JobAssertions` cùng package phù hợp.

### 9.2. Test class: HTTP 202, PENDING có kiểm soát và SUCCEEDED

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ReportFaultTestBeans.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ReportJobAssertionEvidenceIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ControlledWorkerGate gate;
    @Autowired FailNextArtifactWrite failureProbe;

    private final List<UUID> ownedJobIds =
        new CopyOnWriteArrayList<>();

    @BeforeEach
    void resetTestSeams() {
        gate.reset();
        failureProbe.reset();
    }

    private UUID startJobViaHttp() {
        ResponseEntity<JobAccepted> response =
            http.postForEntity(
                "/report-jobs",
                null,
                JobAccepted.class);

        assertThat(response.getStatusCode())
            .as("POST /report-jobs must acknowledge submission")
            .isEqualTo(HttpStatus.ACCEPTED);

        assertThat(response.getBody())
            .as("POST /report-jobs response body")
            .isNotNull();

        UUID jobId = response.getBody().jobId();
        ownedJobIds.add(jobId);

        assertThat(response.getHeaders().getLocation())
            .as("jobId=%s public status URL", jobId)
            .isNotNull();

        assertThat(response.getHeaders().getLocation().getPath())
            .isEqualTo("/report-jobs/" + jobId);

        return jobId;
    }

    private int artifactCount(UUID jobId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM report_artifacts
            WHERE job_id = ?
            """, Integer.class, jobId);
    }

    @Test
    void waitsForSuccessAndReportsActualJobState()
            throws Exception {
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5)))
                .as("jobId=%s worker reached controlled gate",
                    jobId)
                .isTrue();

            ResponseEntity<JobView> pending =
                http.getForEntity(
                    "/report-jobs/" + jobId,
                    JobView.class);

            assertThat(pending.getStatusCode())
                .isEqualTo(HttpStatus.OK);
            assertThat(pending.getBody().state())
                .as("jobId=%s is still gated before work",
                    jobId)
                .isEqualTo("PENDING");

            // Không dùng Thread.sleep để đoán khi nào
            // worker bắt đầu.
            gate.releaseWorker();

            JobView finished = JobAssertions.awaitState(
                http,
                jobId,
                "SUCCEEDED",
                Duration.ofSeconds(10));

            assertThat(finished.resultRef())
                .as("jobId=%s resultRef on SUCCEEDED",
                    jobId)
                .isEqualTo("artifact:" + jobId);

            assertThat(finished.errorCode())
                .as("jobId=%s errorCode on SUCCEEDED",
                    jobId)
                .isNull();

            assertThat(artifactCount(jobId))
                .as("jobId=%s committed artifact rows",
                    jobId)
                .isEqualTo(1);
        } finally {
            gate.releaseWorker();
        }
    }

    @Test
    void failedWorkerShowsTerminalCodeAndNoArtifact()
            throws Exception {
        failureProbe.failNext();
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5)))
                .as("jobId=%s worker must reach failure gate",
                    jobId)
                .isTrue();

            gate.releaseWorker();

            JobView failed = JobAssertions.awaitState(
                http,
                jobId,
                "FAILED",
                Duration.ofSeconds(10));

            assertThat(failed.errorCode())
                .as("jobId=%s expected failure category",
                    jobId)
                .isEqualTo("WORKER_FAILED");

            assertThat(failed.resultRef())
                .as("jobId=%s should not have resultRef",
                    jobId)
                .isNull();

            assertThat(artifactCount(jobId))
                .as("jobId=%s artifact must rollback on failure",
                    jobId)
                .isZero();
        } finally {
            gate.releaseWorker();
        }
    }

    @Test
    void timeoutMessageContainsExpectedAndObservedValues()
            throws Exception {
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5))).isTrue();

            // Worker chưa được release, nên trạng thái
            // vẫn PENDING một cách có kiểm soát.
            assertThatThrownBy(() ->
                JobAssertions.awaitState(
                    http,
                    jobId,
                    "SUCCEEDED",
                    Duration.ofMillis(650)))
                .isInstanceOf(AssertionError.class)
                .hasMessageContaining(
                    "expected=state SUCCEEDED")
                .hasMessageContaining(
                    "lastObservedState=PENDING")
                .hasMessageContaining(
                    "source=GET /report-jobs/{jobId}")
                .hasMessageContaining(
                    jobId.toString());

            // Hoàn tất thật, không để job tiếp tục
            // giữ worker thread sau test.
            gate.releaseWorker();

            JobAssertions.awaitState(
                http,
                jobId,
                "SUCCEEDED",
                Duration.ofSeconds(10));
        } finally {
            gate.releaseWorker();
        }
    }

    @AfterEach
    void cleanupAfterTerminalState() {
        gate.releaseWorker();

        for (UUID jobId : ownedJobIds) {
            // Chỉ cleanup nếu job đã terminal.
            // Không xóa fixture khi worker vẫn đang ghi.
            await()
                .alias("jobId=" + jobId +
                       " terminal before fixture cleanup")
                .atMost(Duration.ofSeconds(12))
                .pollInterval(Duration.ofMillis(150))
                .until(() -> {
                    ResponseEntity<JobView> r =
                        http.getForEntity(
                            "/report-jobs/" + jobId,
                            JobView.class);
                    if (r.getBody() == null) {
                        return false;
                    }

                    String state = r.getBody().state();
                    return "SUCCEEDED".equals(state)
                        || "FAILED".equals(state);
                });

            jdbc.update("""
                DELETE FROM report_artifacts
                WHERE job_id = ?
                """, jobId);

            jdbc.update("""
                DELETE FROM report_jobs
                WHERE job_id = ?
                """, jobId);
        }

        ownedJobIds.clear();
        failureProbe.reset();
    }
}
```

### 9.3. Vì sao ba test có giá trị khác nhau?

| Test | Điều kiện được kiểm | Expected observation | Ý nghĩa message |
| --- | --- | --- | --- |
| `waitsForSuccessAndReportsActualJobState` | Gate đang giữ worker, rồi release | PENDING→SUCCEEDED, artifact=1 | Nếu fail, biết jobId, state cuối, API source, DB artifact |
| `failedWorkerShowsTerminalCodeAndNoArtifact` | Failpoint trước artifact INSERT | FAILED + WORKER_FAILED, artifact=0 | Phân biệt failure terminal với timeout |
| `timeoutMessageContainsExpectedAndObservedValues` | Không release gate trong một cửa sổ 650ms | AssertionError có expected và last actual PENDING | Xác minh **chất lượng thông báo lỗi**, sau đó cho worker hoàn tất |

Test thứ ba **cố tình kích hoạt assertion timeout trong một test**, rồi assert nội dung lỗi, nên **bản thân JUnit test cuối cùng vẫn PASS**. Nó không đo SLO tốc độ worker; 650ms chỉ phục vụ việc thử helper ở trạng thái bị chặn.

### 9.4. Không assert số polls/elapsed bằng giá trị chính xác

Trên máy CI, một deadline 650ms có thể có 3, 4 hoặc 5 polls tùy scheduling. Test chỉ kiểm các **trường quan trọng** xuất hiện và last state là PENDING do gate. Không assert `polls=5` hoặc `elapsedMs=667`, vì các con số đó không phải contract.

### 9.5. Cleanup có trách nhiệm

Teardown chủ động release gate, chờ job terminal bằng deadline rồi mới xóa `report_artifacts` và `report_jobs` theo FK. Nếu worker không terminal trong deadline, teardown **fail rõ ràng** và không xóa dữ liệu khi worker còn đang thao tác. Container được test class sở hữu và sẽ kết thúc theo lifecycle.

Điểm cần nâng cấp cho suite lớn: hỗ trợ nhiều jobs chạy parallel bằng gate map theo `jobId`, không dùng một `AtomicBoolean` shared cho nhiều requests; quản lý rejected tasks/recovery theo durable queue, và bảo đảm test fixture cleanup khi process crash.

### 9.6. Một chi tiết quan trọng về `@Transactional`

Không đặt `@Transactional` trên JUnit test method của ví dụ HTTP `RANDOM_PORT` rồi giả định transaction đó rollback mọi INSERT của worker. JUnit và worker/server dùng threads/transactions khác nhau. Test fixture phải visible/committed trước request; assertions DB đọc sau terminal commit.

## 10. Assertion message khi có nhiều điều kiện cùng phải đạt

### 10.1. SUCCEEDED chưa đủ nếu artifact không tồn tại

Nếu requirement là **“job completed và artifact đã commit”**, chỉ chờ `state=SUCCEEDED` là một oracle chưa đủ. Có thể thêm:

```java
await()
    .alias("jobId=" + jobId +
           " must succeed with durable artifact")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        JobView state = readStatusViaHttp(jobId);

        Integer artifactCount = jdbc.queryForObject("""
            SELECT COUNT(*) FROM report_artifacts
            WHERE job_id=?
            """, Integer.class, jobId);

        assertThat(state.state())
            .as("jobId=%s public status actual=%s",
                jobId, state.state())
            .isEqualTo("SUCCEEDED");

        assertThat(artifactCount)
            .as("jobId=%s DB committed artifact rows=%s",
                jobId, artifactCount)
            .isEqualTo(1);
    });
```

Đây là một **mảnh method body** sử dụng helper `readStatusViaHttp` giả định từ test class và `JdbcTemplate`. Nó đồng thời quan sát HTTP và database, nhưng hai reads không phải một atomic snapshot nếu không chung consistency mechanism; khi có trạng thái thay đổi giữa hai reads, kết luận cần xét contract.

### 10.2. Khi nào cần `assertAll` trong polling?

Có thể gộp các assertions của cùng snapshot:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        JobView state = readStatusViaHttp(jobId);

        assertAll(
            "job " + jobId + " terminal snapshot",
            () -> assertEquals("SUCCEEDED", state.state()),
            () -> assertNotNull(state.resultRef()),
            () -> assertNull(state.errorCode()));
    });
```

Nếu một trong các điều kiện chưa đạt, `assertAll` ném `MultipleFailuresError` được Awaitility thử lại trong `untilAsserted`. **Không** lặp read HTTP trong mỗi lambda, vì sẽ trộn những thời điểm khác nhau.

### 10.3. Có nên fail-fast khi gặp FAILED?

Có, **nếu state machine định nghĩa FAILED là terminal** và mục tiêu của test là SUCCEEDED. Chờ thêm 10s không thể biến FAILED trở lại SUCCEEDED theo contract đó.

Tuy nhiên, nếu hệ thống có retry/recovery chuyển FAILED → RETRYING → SUCCEEDED hợp lệ, không nên fail-fast ở FAILED. Phải dựa vào **trạng thái terminal thật của nghiệp vụ**, không suy chỉ từ tên trạng thái.

### 10.4. Composite assertion message nên ưu tiên lý do chính

Thông báo tốt:

```text
jobId=<synthetic ID>
expected: HTTP status SUCCEEDED AND committed artifactCount=1
actual:   HTTP state SUCCEEDED, DB artifactCount=0
source:   status API + PostgreSQL primary
deadline: 12s, last poll after 12.1s
possible boundary: worker terminal update and artifact transaction
```

Thông báo yếu:

```text
Condition timeout.
```

Nếu test assert nhiều conditions, có thể ghi từng condition actual để tránh “last assert failed” che phần còn lại, nhưng không nên dump toàn bộ JSON/DB nếu chứa secrets hoặc log quá lớn.

## 11. Test lỗi khác: tại sao retry mù quáng làm mất bằng chứng?

### 11.1. `ignoreExceptions()` không phải thuốc chữa flaky test

Một số test dùng:

```java
await()
    .ignoreExceptions()
    .atMost(Duration.ofSeconds(10))
    .until(() -> riskyReadStatus(jobId).isSucceeded());
```

Cách này có thể che `NullPointerException` do bug, `401 Unauthorized`, JSON parsing failure hoặc database misconfiguration, khiến cuối cùng chỉ còn “timeout”.

Tốt hơn:

- Quyết định **loại lỗi nào thực sự transient** theo contract.
- Với status API có thể trả 503 khi service bắt đầu, kiểm HTTP status và lưu mã status thật.
- Nếu được phép retry `ResourceAccessException`, giới hạn rõ attempts/deadline và báo last exception category.
- Không ignore security errors hoặc NPE trong code.
- Terminal business failure phải fail-fast nếu state machine quy định.

### 11.2. Đừng wrap mọi exception thành `AssertionError("Timed out")`

Nếu helper bắt `Exception` hoặc `Throwable` rồi tạo một lỗi mới không cause, nó có thể che lỗi hạ tầng, JVM error hoặc lỗi assertion gốc. Helper mục 8 chỉ wrap `ConditionTimeoutException` — **chính xác một loại lỗi** có nghĩa là đã hết deadline chờ điều kiện. Các lỗi khác giữ nguyên loại để dễ phân biệt.

### 11.3. Khi HTTP trả 404 trong polling

Có hai hợp đồng khác nhau:

- **Hợp đồng A:** 202 chỉ trả sau khi `report_jobs` đã commit trên primary, nên GET ngay sau 202 phải có 200. Nếu thấy 404, đó là bug contract.
- **Hợp đồng B:** API dùng read model eventual consistency, 404 tạm thời được phép trong một cửa sổ. Khi đó test có thể retry 404, nhưng message timeout phải ghi rõ last HTTP 404 và deadline.

Đừng lập trình “404 luôn retry” cho mọi test. Định nghĩa expected consistency trước.

### 11.4. Khi security trả 401/403

Nếu status API yêu cầu authentication, `401/403` có thể là terminal lỗi quyền truy cập, **không** phải một trạng thái chờ SUCCEEDED. Thông báo assertion nên nêu HTTP status và principal synthetic/test scope, không in Authorization bearer token.

### 11.5. Lỗi “FAILED” không giống “PENDING quá hạn”

- `FAILED + WORKER_FAILED`: worker đã cố xử lý và báo lỗi terminal.
- `PENDING sau deadline`: worker có thể chưa được schedule, queue full hoặc resource chưa sẵn sàng.
- `RUNNING sau deadline`: worker có thể đang chờ DB lock, provider timeout hoặc bị stuck.
- `SUCCEEDED nhưng artifactCount=0`: có khả năng transaction/consistency bug.
- HTTP 500/503 khi GET status: status API/dependency read path bị lỗi; chưa đủ chứng minh job FAILED.
- HTTP 404: xem consistency/ownership contract.

Một báo cáo có các giá trị thực giúp điều tra đi **đúng hướng** thay vì chạy lại test nhiều lần.
## 12. Thông báo assertion ở PostgreSQL: đã commit điều gì?

### 12.1. Kết quả hiện tại khác đối tượng trong bộ nhớ

Một JPA entity còn được quản lý hoặc `repository.save()` đã trả về không tự chứng minh DB đã commit. Với persistence integration test, hãy gọi Spring service qua proxy/HTTP thật, chờ transaction kết thúc rồi đọc lại bằng connection khác hoặc public GET theo consistency contract.

Ví dụ kiểm business row và outbox ở cùng PostgreSQL transaction:

```java
int businessRows = jdbc.queryForObject("""
    SELECT COUNT(*) FROM enrollments
    WHERE request_id = ?
    """, Integer.class, requestId);

int eventRows = jdbc.queryForObject("""
    SELECT COUNT(*) FROM outbox_events
    WHERE request_id = ?
      AND event_type = 'EnrollmentCreated'
    """, Integer.class, requestId);

assertThat(businessRows)
    .as("requestId=%s source=PostgreSQL.enrollments; " +
        "expected one committed enrollment, actual=%d",
        requestId, businessRows)
    .isEqualTo(1);

assertThat(eventRows)
    .as("requestId=%s source=PostgreSQL.outbox_events; " +
        "expected one durable event intent, actual=%d",
        requestId, eventRows)
    .isEqualTo(1);
```

Oracle phải độc lập: nếu `businessRows=0` và `eventRows=0`, phép so `businessRows==eventRows` vẫn xanh dù hai rows bắt buộc đã không được ghi.

### 12.2. Khi rollback, báo cả hai bảng

```java
assertThatThrownBy(() ->
    enrollmentService.createWithInjectedFailure(requestId))
    .isInstanceOf(InjectedBeforeCommit.class);

int business = countEnrollments(requestId);
int outbox = countOutboxEvents(requestId);

assertAll(
    "requestId=" + requestId + " rollback evidence",
    () -> assertEquals(0, business,
        "business row must not be committed"),
    () -> assertEquals(0, outbox,
        "outbox event intent must not be committed"));
```

Đây là method-body ví dụ, cần service/failpoint/migrations tương ứng. Lỗi application **sau SQL INSERT nhưng trước COMMIT** khác với network timeout trong `COMMIT`. Với commit outcome ambiguous, không tuyên bố row chắc chắn rollback chỉ vì caller thấy exception: cần query durable state theo business key.

### 12.3. HTTP API và PostgreSQL có thể cho hai observations khác

```text
requestId=<synthetic UUID>
expected=GET enrollment 200 after synchronous create
observedHttp=404
observedPrimaryDbRows=1
sources=public HTTP read API; PostgreSQL primary
investigate=GET query/route, tenant filter, cache/replica consistency
```

Thông báo mô tả **hai giá trị và hai nguồn**, không trộn thành “database không có enrollment”. Nếu GET dùng replica eventual, việc tạm 404 có thể thuộc contract, cần polling/deadline và giải thích.

## 13. Thông báo lỗi tại HTTP boundary

### 13.1. Response có nhiều thành phần độc lập

Khi POST đồng bộ tạo resource, điều kiện có thể là:

```text
HTTP status = 201
Content-Type is compatible with application/json
Location identifies same resource as response body
body.courseId equals input fixture
GET Location returns public resource state
```

Assertion nên nói rõ **điều nào sai**:

```java
assertThat(response.getStatusCode())
    .as("requestId=%s POST /enrollments status", requestId)
    .isEqualTo(HttpStatus.CREATED);

assertThat(response.getHeaders().getLocation())
    .as("requestId=%s Location must point to resource",
        requestId)
    .isNotNull();

assertThat(body.courseId())
    .as("requestId=%s expected courseId=%s; actual=%s",
        requestId, expectedCourseId, body.courseId())
    .isEqualTo(expectedCourseId);
```

Đây là snippet minh họa trong một test có response/DTO/fixture phù hợp. Không dựa vào raw JSON property order, exact random UUID hoặc timestamp tới millisecond nếu contract không hứa.

### 13.2. 202 Accepted không phải job completed

Nếu API trả 202 + `jobId`, chỉ biết command đã được chấp nhận; muốn chứng minh report thực sự tạo xong phải poll terminal state và artifact/read API. Message rõ ràng:

```text
jobId=<synthetic UUID>
expected=SUCCEEDED with resultRef within 15s
lastObserved=RUNNING, resultRef=null
source=GET /report-jobs/{jobId}
```

Không đặt `assert status 202 AND job SUCCEEDED immediately` nếu API công bố asynchronous processing.

### 13.3. Khi response là lỗi

Nếu API dùng Problem Details:

```json
{
  "status": 409,
  "code": "COURSE_FULL",
  "title": "Conflict"
}
```

Khi contract thực sự định nghĩa `code=COURSE_FULL`, assert HTTP 409 và code. Không match full stacktrace, raw SQL constraint name hoặc câu lỗi động có thể chứa PII. HTTP 400/401/403 cũng nên có negative side-effect assertion nếu scope của bài là “invalid/unauthorized request không được ghi dữ liệu”.

## 14. WireMock: actual là HTTP requests thật được stub nhận

### 14.1. Transport attempts khác logical business effects

Khi RestClient gọi WireMock trên dynamic port, test có thể kiểm endpoint, headers, JSON và retry count. Nếu policy là 503 attempt đầu, 201 attempt thứ hai:

```java
var calls = provider.findAll(
    postRequestedFor(urlEqualTo("/v1/holds")));

assertThat(calls)
    .as("requestId=%s source=WireMock /v1/holds; " +
        "expected 2 transport attempts, actual=%d",
        requestId, calls.size())
    .hasSize(2);

for (var call : calls) {
    assertThat(call.getHeader("Idempotency-Key"))
        .as("requestId=%s expected stable key across retries",
            requestId)
        .isEqualTo(requestId.toString());
}
```

Thông báo “actual=0 matched requests” giúp kiểm cấu hình base URL/dynamic port; “actual=3” có thể chỉ retry chồng nhiều layers. `provider.resetAll()` giữa tests tránh request journal của test khác gây sai.

### 14.2. Kiểm semantic JSON thay raw body

```java
provider.verify(2, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader("Idempotency-Key",
        equalTo(requestId.toString()))
    .withRequestBody(
        matchingJsonPath("$.courseId",
            equalTo(courseId.toString()))));
```

Test nên có message “expected POST /v1/holds for courseId C, actual matched 0” và nếu cần unmatched requests an toàn; tránh dump Authorization hoặc raw payload nhạy cảm vào CI.

### 14.3. Timeout sau POST: không khẳng định chưa side effect

```text
requestId=<synthetic UUID>
expected=client read timeout per policy
actualException=ResourceAccessException
providerJournalMatchedRequests=1
remoteBusinessEffect=UNKNOWN
```

WireMock thấy request không có nghĩa provider production đã commit reservation. Muốn test “effect đã commit trước response lost”, dùng stateful fake/sandbox có ledger và query theo idempotency key. Message phải nêu **actual source=provider ledger** nếu thật sự có quan sát đó.

## 15. Kafka: lưu last matching event, không chỉ poll cho đến timeout

### 15.1. Ba ranh giới cần tách

```mermaid
flowchart LR
    A["Application TX"] --> O[("PostgreSQL outbox")]
    O --> R["Relay"]
    R --> K["Kafka topic"]
    K --> C["Consumer"]
    C --> P[("Projection DB")]
```

- **Outbox row:** ý định gửi event đã commit; chưa chứng minh broker nhận.
- **Kafka record:** broker có record; chưa chứng minh consumer đã apply.
- **Consumer projection/inbox:** downstream effect đã commit nếu consumer transaction đúng.

Thông báo nên nêu **source** và **điều kiện cụ thể**: `eventId`, key, eventType, courseId, và deadline.

### 15.2. Bounded Kafka poll

```java
long startedNanos = System.nanoTime();
long timeoutNanos = Duration.ofSeconds(15).toNanos();

AtomicInteger observedTotal = new AtomicInteger();
AtomicReference<String> lastMatchingType =
    new AtomicReference<>("<none>");

ConsumerRecord<String, String> found = null;

while (System.nanoTime() - startedNanos < timeoutNanos
        && found == null) {

    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(200));

    for (ConsumerRecord<String, String> record : records) {
        observedTotal.incrementAndGet();

        JsonNode event = mapper.readTree(record.value());
        if (enrollmentId.toString().equals(
                event.path("enrollmentId").asText())) {

            lastMatchingType.set(
                event.path("eventType").asText());

            if ("EnrollmentCreated".equals(
                    event.path("eventType").asText())) {
                found = record;
                break;
            }
        }
    }
}

assertThat(found)
    .as("enrollmentId=%s expected Kafka " +
        "EnrollmentCreated within 15s; " +
        "actual matching event type=%s, " +
        "total records polled=%d",
        enrollmentId,
        lastMatchingType.get(),
        observedTotal.get())
    .isNotNull();
```

Đoạn này thuộc test có Kafka Testcontainers, consumer subscribe/assigned, ObjectMapper và imports cần thiết. Không bỏ qua JSON parsing lỗi rồi đợi như thể không có event. Không đồng nhất 40 records đã poll với 40 producer attempts; chúng có thể từ nhiều keys và retries khác nhau.

### 15.3. Sai event type nên fail sớm khi có bằng chứng chắc

Nếu event khớp `eventId` nhưng `eventType=EnrollmentCancelled` thay vì `EnrollmentCreated`, test có thể báo ngay mismatch với actual type/record locator, không đợi event đúng tình cờ xuất hiện sau đó để che bug. Nếu chỉ khớp `enrollmentId` và có nhiều loại sự kiện hợp lệ trong cùng workflow, cần filter theo event ID/sequence phù hợp để không fail sai.

### 15.4. Consumer redelivery phải kiểm một business effect

Sau Kafka redelivery cùng `eventId`, thông báo có thể ghi:

```text
eventId=<synthetic UUID>
expected=one processed_events marker and one entitlement effect
actualProcessedRows=1
actualEntitlementRows=2
source=consumer PostgreSQL
meaning=inbox marker alone does not prove business idempotency
```

Physical Kafka record count có thể lớn hơn một vì at-least-once, nhưng một logical event không được tạo nhiều business effects khi contract yêu cầu idempotency.

## 16. Concurrent assertions: expected là invariant, không phải thread order

Giả sử hai requests khác `Idempotency-Key` cùng tranh một suất:

```java
assertThat(List.of(statusA, statusB))
    .as("courseId=%s, capacity=1; " +
        "actual outcomes A=%s, B=%s",
        courseId, statusA, statusB)
    .containsExactlyInAnyOrder(
        HttpStatus.CREATED,
        HttpStatus.CONFLICT);

assertThat(remaining)
    .as("courseId=%s expected remaining=0 after commits",
        courseId)
    .isZero();

assertThat(reservationCount)
    .as("courseId=%s expected one committed reservation",
        courseId)
    .isEqualTo(1);
```

Không assume A luôn thắng. Nếu latch gate chờ 2 arrivals nhưng chỉ 1 đến sau 6 giây, message nên ghi `source=HTTP test gate, expectedArrivals=2, actualArrivals=1`. Điều đó có thể là server thread starvation/test harness, **chưa chứng minh DB deadlock**.

Với PostgreSQL serialization failure/`40P01` deadlock, báo SQLSTATE, transaction attempt và DB invariant sau rollback/retry. Không bắt mọi Exception rồi tuyên bố race đã được xử lý.

## 17. Deadline thuộc tầng nào?

| Deadline | Ranh giới | Message cần ghi |
| --- | --- | --- |
| HTTP connect timeout | Network setup | client endpoint/category, connect budget |
| HTTP read timeout | Chờ response | read timeout, request có tới provider chưa? |
| Kafka poll deadline | Broker/test consumer | expected event key/type, last matching record |
| Hikari acquisition timeout | Connection pool | active/pending connections, wait budget |
| PostgreSQL lock timeout | Transaction | row/resource key, SQLSTATE, lock policy |
| Retry operation deadline | Toàn chuỗi attempts | total attempts, last exception/category |
| Awaitility deadline | Test observer | expected condition, last actual, polls, elapsed |
| Business cutoff/TTL | Clock nghiệp vụ | Instant cutoff, now-from-Clock, timezone |

`await().atMost(10s)` là deadline **test quan sát**, không phải một tuyên bố p95/p99 nghiệp vụ. Khi đo elapsed, dùng `System.nanoTime()`; nếu muốn đo từ `POST submission` đến completion, bắt đầu đồng hồ **trước POST**, không phải chỉ trước Awaitility.

Không dùng `Thread.sleep` để canh “job chắc đã xong”. Polling có deadline dừng sớm khi đạt condition; khi fail vẫn giữ last actual. Đọc trạng thái qua GET/SELECT, không poll bằng việc POST lại tác vụ tạo side effect.

## 18. Báo cáo CI đủ chẩn đoán nhưng không rò dữ liệu

Một report ví dụ:

```text
test=ReportJobAssertionEvidenceIT.waitsForSuccess
jobId=<synthetic UUID>
source=GET /report-jobs/{jobId}
expected=state SUCCEEDED within PT10S
actual=state RUNNING
lastHttp=200
safeErrorCode=<none>
pollAttempts=49
elapsedMs=10050
dbArtifactAssertion=NOT_EVALUATED
environment=PostgreSQL Testcontainers
result=FAIL
```

Nếu `dbArtifactAssertion` chưa chạy vì test đã timeout, ghi `NOT_EVALUATED`, không tự gán PASS. Nếu có DB observation riêng, ghi `primaryDb.state` và thời điểm đọc để người xem không tưởng đó là value từ HTTP.

**Không đưa vào message/log:** Bearer/JWT, session cookies, database passwords, API secrets, raw payment data, learner email/phone hoặc unredacted response body. UUID synthetic có thể làm correlation trong logs/traces theo policy; không dùng mỗi UUID làm metric label cardinality cao.

## 19. Bảng chẩn đoán failure message kém chất lượng

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Chỉ thấy “Condition timed out” | `until` trả boolean, không lưu state | Dùng snapshot + `untilAsserted`/last observed |
| Actual trong message khác assert | Gọi GET lần hai để in log | Lưu một snapshot mỗi poll |
| FAILED terminal bị báo timeout sau 30s | Không phân loại terminal states | Fail-fast FAILED theo state machine |
| Awaitility che 401/403/NullPointer | `ignoreExceptions()` quá rộng | Retry chỉ lỗi transient được cho phép |
| HTTP 202 nhưng test đòi SUCCEEDED ngay | Nhầm accepted với completion | Poll GET status theo deadline |
| GET 404 dù DB có row | Read replica/cache/route issue | Ghi HTTP + primary DB là hai nguồn |
| Kafka event sai schema bị xem “không có event” | Lọc/parse sai, swallow error | Fail mismatch với actual event fields |
| WireMock verify 0 | Client trỏ nhầm base URL | Log safe endpoint và request journal |
| Last observed null dù có response | Body deserialization/null handling | Ghi HTTP status và body presence |
| Test fail khi JUnit parallel | Shared gate/failpoint/fixture | Isolate theo test ID/context |
| Timeout lúc gate chờ 2 arrivals | Executor/HTTP pool starvation | Ghi actual arrivals/pool config |
| Postgres row count sai ngẫu nhiên | Count toàn bảng hoặc fixture shared | Query theo requestId/tenant |
| Cleanup xóa khi worker còn chạy | Không wait terminal | Release latches, wait futures/terminal |
| Message che lỗi gốc | Catch Throwable rồi “timeout” | Chỉ wrap đúng timeout, giữ cause |
| CI log chứa token/PII | Dump raw headers/body | Safe structured fields, redaction |
| Test chỉ so hai outputs cùng sai | Oracle không độc lập | Expected từ fixture/biz rule |

## 20. Mẫu thông báo có thể tái sử dụng theo loại assertion

### 20.1. Synchronous HTTP contract

```text
Subject: POST /enrollments requestId=K
Source: HTTP response
Expected: 201 Created, Location points to enrollment E
Actual: 200 OK, Location=<missing>
Meaning: response contract mismatch
Not proven: database transaction committed / downstream consumed
```

Một message tốt **không phải** chỉ là `Expected 201 but was 200`; nó nên nói endpoint và command identity. Tuy nhiên nếu test không thuộc scope DB, không cần query DB chỉ để làm message dài hơn.

### 20.2. PostgreSQL atomicity

```text
Subject: requestId=K / enrollment=E
Source: PostgreSQL primary
Expected: businessRows=1 AND outboxRows=1 after COMMIT
Actual: businessRows=1, outboxRows=0
Meaning: business/outbox atomicity or write path inconsistent
```

Đừng hiển thị dữ liệu cá nhân từ enrollment trong CI. Đối với test rollback, expected hai count=0 sau khi transaction kết thúc.

### 20.3. Asynchronous state transition

```text
Subject: jobId=J
Source: GET /report-jobs/J
Expected: state SUCCEEDED in 10s
Actual: HTTP 200, state RUNNING
Timing: deadline 10s, elapsed 10.1s, 47 polls
Next investigation: worker lease, DB lock, queue, safe error code
```

Nếu actual đã `FAILED` terminal, không chỉ ghi timeout: ghi failure code và state. Khi có Kafka/consumer bên dưới, chỉ thêm các quan sát thật sự đã đọc.

### 20.4. Kafka event contract

```text
Subject: enrollmentId=E, eventId=V
Source: Kafka topic enrollment.events.v1
Expected: EnrollmentCreated key=E within 15s
Actual: matched event type=EnrollmentCancelled, eventId=V
Timing: observed after 3.1s
Meaning: wrong event type, not missing event
```

Không giả định Kafka offset của event này bằng offset dự kiến nếu topic có producers khác. Kafka topic/partition/offset là **vị trí physical record**, không phải idempotency key.

### 20.5. Outbound HTTP retry

```text
Subject: requestId=K
Source: WireMock request journal
Expected: 2 HTTP POST /v1/holds attempts; same Idempotency-Key
Actual: 3 matched requests; attempt 3 uses a different key
Meaning: retry amplification / unstable idempotency identity
```

Số attempts khác một logical effect: muốn kết luận provider chỉ tạo một hold thì phải quan sát stateful fake/provider sandbox theo contract idempotency.

### 20.6. Concurrency invariant

```text
Subject: courseId=C
Source: HTTP responses + committed PostgreSQL
Expected: statuses {201,409}; remaining=0; enrollmentRows=1
Actual: statuses {201,201}; remaining=0; enrollmentRows=2
Meaning: overbooking/lost-update risk
```

Không dựa vào request A luôn thắng, cũng không gọi đây là performance test. Hai requests được đồng bộ đúng boundary và oracle DB sau commit đủ để phát hiện một dạng race.

### 20.7. Thông báo không nên khẳng định điều mình chưa thấy

Một mẫu hữu ích khi test dừng giữa chừng:

```text
expected=SUCCEEDED with artifactCount=1
actualHttpState=RUNNING
artifactCount=NOT_EVALUATED
consumerState=NOT_IN_SCOPE
timeBudget=10s
```

Phân biệt `UNKNOWN`, `NOT_EVALUATED` và `NOT_IN_SCOPE`:

- `UNKNOWN`: có hoạt động nhưng không xác định outcome sau failure window.
- `NOT_EVALUATED`: assertion/observation chưa được thực thi vì test dừng trước đó.
- `NOT_IN_SCOPE`: ranh giới cố ý không được test.
- `NULL`: một giá trị thật sự null được đọc từ response/schema.
- `MISSING`: response không có field theo parser/contract.

Đây là các trạng thái **khác nhau**; dùng đúng từ giúp CI report không làm người đọc hiểu nhầm.

## 21. Ma trận thiết kế thông báo assertion theo integration scenario

| Case | Điều kiện chờ/expected | Actual cần lưu | Ranh giới | Không được suy |
| --- | --- | --- | --- | --- |
| M01 | 201 + Location sau POST | HTTP code, Location, body ID | HTTP | Kafka done |
| M02 | GET trả resource mới | HTTP code, resource ID/status | Public read API | DB primary unavailable |
| M03 | Business + outbox cùng commit | Hai committed row counts | PostgreSQL | Broker ack |
| M04 | Rollback trước COMMIT | Row counts đều 0 | PostgreSQL | Network commit failure |
| M05 | Job PENDING→SUCCEEDED | Last HTTP status/state/resultRef, polls | Status API | p95 latency |
| M06 | Job terminal FAILED | Actual FAILED, errorCode | Status API | Timeout do DB |
| M07 | Worker blocked tại gate | Entered/released, deadline | Test gate | DB deadlock |
| M08 | Không có artifact khi FAILED | Count=0 sau terminal | PostgreSQL | Không có future async work ngoài scope |
| M09 | Provider 503 rồi 201 | Matched attempts, keys/body | WireMock | Provider production đã commit |
| M10 | Provider response timeout | Exception, provider journal, ledger nếu có | HTTP provider | Remote chắc rollback |
| M11 | Kafka event xuất hiện | Topic/key/eventId/type, poll count | Kafka broker | Consumer applied |
| M12 | Kafka sai event type | Expected/actual type/schema | Kafka record | Không có record |
| M13 | Consumer dedup | Inbox count, business effect count | Consumer DB | Chỉ một physical Kafka record |
| M14 | Concurrent capacity=1 | 201/409 unordered, remaining/count | HTTP + DB | A luôn thắng |
| M15 | Unique constraint duplicate key | SQLSTATE, API response, DB count | PostgreSQL + HTTP | API replay đúng nếu chỉ row unique |
| M16 | Read replica lag | Actual GET 404/old state, primary value | API + primary | Transaction chắc rollback |
| M17 | OAuth 401/403 | Status/error code, no side effect | Security boundary | Transient 503 |
| M18 | Hikari pool timeout | Acquisition timeout, active/pending | JDBC pool | DB itself deadlocked |
| M19 | Awaitility deadline | Last snapshot, elapsed, polls | Observer | Production SLO failed |
| M20 | Cleanup sau async | Terminal state, futures done, IDs | Test resources | Không có worker còn chạy nếu chưa đợi |

Một failure message tốt tương ứng với **một case và một oracle đã định nghĩa**, không đổ tất cả fields trong bảng vào mỗi exception.

## 22. Bài tập thực hành: nâng cấp thông báo của một test flaky

### 22.1. Đề bài

Cho test cũ:

```java
@Test
void reportIsReady() throws Exception {
    UUID id = createReportJob();
    Thread.sleep(3000);

    assertTrue(getStatus(id).equals("SUCCEEDED"));
}
```

CI thỉnh thoảng thất bại:

```text
org.opentest4j.AssertionFailedError:
expected: <true>
but was: <false>
```

Hãy cải tiến để khi fail biết:

1. Job nào và endpoint nào đã được gọi.
2. Expected terminal state và deadline là gì.
3. Last actual state là gì, HTTP status bao nhiêu.
4. Job đã FAILED terminal hay chỉ PENDING/RUNNING.
5. Thời gian thực đã chờ, số polls.
6. Artifact DB đã commit chưa, nếu đó là contract.
7. Có lỗi security/network riêng hay không.
8. Không có token hoặc PII trong message.
9. Teardown release mọi test gates và đợi worker terminal.
10. Không biến deadline Awaitility thành latency SLO.

### 22.2. Hướng làm

- Bỏ `Thread.sleep`.
- Cấp synthetic `jobId` qua POST 202 và kiểm `Location`.
- Dùng Awaitility `alias/atMost/pollInterval/untilAsserted`.
- Trong mỗi poll, đọc một `JobView` từ HTTP và lưu immutable `JobObservation`.
- Assert expectedState bằng cùng snapshot; dùng `AtomicReference` giữ last actual.
- Với FAILED là terminal, fail-fast bằng safe `errorCode`; không đợi hết deadline.
- Khi `ConditionTimeoutException` xảy ra, wrap bằng `AssertionError` có message expected/actual/elapsed/polls/source và giữ cause.
- Sau terminal, query `report_artifacts` bằng jobId để kiểm durable effect nếu scope cần.
- Dùng controlled gate/failpoint khi kiểm thông báo timeout/FAILED để kết quả có thể tái lập.
- Cleanup sau khi worker xong, không xóa DB fixture trong lúc async write còn chạy.

### 22.3. Mẫu lời giải tinh gọn

```java
AtomicReference<String> last =
    new AtomicReference<>("<not-observed>");

AtomicInteger polls = new AtomicInteger();
long started = System.nanoTime();

try {
    await()
        .alias("job " + jobId + " reaches SUCCEEDED")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            JobView view = getJobViaHttp(jobId);
            String actual = view.state();

            last.set(actual);
            polls.incrementAndGet();

            assertThat(actual)
                .as("jobId=%s source=GET /report-jobs; " +
                    "expected SUCCEEDED, actual=%s",
                    jobId, actual)
                .isEqualTo("SUCCEEDED");
        });
} catch (ConditionTimeoutException e) {
    throw new AssertionError(
        "jobId=" + jobId +
        " expected=SUCCEEDED within 10s" +
        " actual=" + last.get() +
        " polls=" + polls.get() +
        " elapsedMs=" +
        TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started) +
        " source=GET /report-jobs/{jobId}",
        e);
}
```

Đây là **bản tối giản để học message design**; khi copy sang production-grade test nên dùng helper đầy đủ ở mục 8: ghi HTTP status/errorCode, xử lý null body, fail-fast terminal states, phân loại lỗi network/security và có teardown phù hợp.

### 22.4. Các biến thể

**Biến thể A — Không có worker:** Test giữ gate không release trong khoảng 650 ms. Kỳ vọng helper ném AssertionError có `expected=SUCCEEDED` và `lastObservedState=PENDING`, sau đó test release worker và hoàn tất.

**Biến thể B — Worker thất bại:** Failpoint trước artifact insert; kỳ vọng status `FAILED`, `WORKER_FAILED`, artifact count 0. Nếu test đang chờ SUCCEEDED, message nên báo **terminal FAILED** thay vì timeout.

**Biến thể C — HTTP status API trả 401:** Không retry như PENDING; assertion phải nói `actualHttp=401` và nguồn HTTP boundary. Không in Bearer token.

**Biến thể D — Kafka event sai:** Producer phát `EnrollmentCancelled` thay vì `EnrollmentCreated` cho cùng eventId. Message phải báo expected/actual type, không nói “Kafka event never arrived”.

**Biến thể E — Hai request tranh suất:** Kỳ vọng `{201,409}`, một enrollment và remaining 0. Nếu thực tế `{201,201}` và hai rows, message nêu **overbooking invariant** đã bị vi phạm.

### 22.5. Tiêu chí hoàn thành bài tập

Bài đạt khi lỗi bất kỳ có thể trả lời ít nhất:

- **Điều gì phải đúng?**
- **Giá trị nào thật sự được quan sát?**
- **Quan sát ở boundary nào?**
- **Tài nguyên nào thuộc bài test?**
- **Đã đợi bao lâu, với deadline nào?**
- **Lỗi là kết quả nghiệp vụ, lỗi hạ tầng hay test harness?**
- **Bằng chứng nào chưa được kiểm?**

## 23. Câu hỏi tự kiểm tra

1. Vì sao “expected true, actual false” không đủ để chẩn đoán một async job?
2. Thông báo assertion nên có những trường tối thiểu nào?
3. Khi nào cần thêm elapsed/poll attempts, khi nào chỉ cần expected/actual?
4. Vì sao không nên gọi GET lần hai để xây message?
5. Khác biệt giữa `as(...)` và `withFailMessage(...)` của AssertJ?
6. Vì sao `assertAll` nên dùng cùng một snapshot?
7. Trong `untilAsserted`, vì sao cần snapshot last actual thay vì chỉ predicate boolean?
8. `ConditionTimeoutException` khác terminal `FAILED` như thế nào?
9. Khi nào có thể fail-fast ở FAILED, khi nào không?
10. Vì sao `ignoreExceptions()` có thể làm test xanh hoặc timeout sai nguyên nhân?
11. Điều gì nên xảy ra khi GET status trả 401?
12. POST trả 202 nghĩa gì, và chưa chứng minh điều gì?
13. Assert artifact count=1 có nên xảy ra trước khi worker terminal không?
14. Vì sao `@Transactional` trên JUnit test không rollback server worker transaction?
15. Khác nhau giữa một entity managed, flush và commit?
16. Vì sao business row và outbox row cùng bằng 0 không chứng minh atomic success?
17. WireMock request count có phải số logical reservations không?
18. Khi Kafka poll thấy sai event type, nên báo timeout hay mismatch?
19. Một Kafka record có chứng minh consumer applied business effect chưa?
20. Vì sao “không thấy event 100ms” không chứng minh “never published”?
21. Test two concurrent HTTP requests có chứng minh performance ở 200 RPS không?
22. Khi nào cần báo SQLSTATE trong CI report?
23. Vì sao phải phân biệt `NOT_EVALUATED` và `NOT_IN_SCOPE`?
24. Tại sao UUID synthetic tốt cho log correlation nhưng không nên là metric label?
25. Làm thế nào biết lỗi là DB deadlock hay starvation của server test gate?
26. Khi nào nên assert exact attempts, khi nào ưu tiên một logical business effect?
27. Awaitility `atMost(10s)` có tự chứng minh latency SLO p99 dưới 10s không?
28. Nếu helper catch `Throwable` rồi báo timeout, thông tin gì có thể mất?
29. Vì sao test có message tốt vẫn cần oracle độc lập từ fixture?
30. Những ranh giới nào sẽ ghi `NOT_IN_SCOPE` khi test chỉ kiểm public job status API và PostgreSQL?

## 24. Checklist cho assertion message có ích trong CI

### 24.1. Định nghĩa điều kiện chờ

- [ ] Expected condition được viết bằng trạng thái/business invariant rõ ràng, không chỉ `true`.
- [ ] Subject có jobId/requestId/eventId/resourceId synthetic để đối chiếu.
- [ ] Ranh giới quan sát được nêu rõ: HTTP, primary DB, Kafka, WireMock hay consumer.
- [ ] Điều kiện now/eventually/always được chọn đúng theo contract.
- [ ] Timeout/deadline có lý do và hữu hạn.
- [ ] Terminal failure states được phân loại, không bị ngụy trang thành timeout.
- [ ] Test observation deadline không bị mô tả như performance SLO.

### 24.2. Snapshot và expected/actual

- [ ] Cùng một snapshot được dùng cho assert và message trong mỗi poll.
- [ ] Last observed status/body/error code được lưu nếu test có polling.
- [ ] Message chứa expected và **giá trị actual thật**, không copy expected.
- [ ] Nếu response body null, message có `<no-body>` thay vì NullPointerException.
- [ ] HTTP status 401/403/404/500 được phân loại theo consistency/security contract.
- [ ] Elapsed được đo bằng monotonic clock, poll count không bị hardcode.
- [ ] Nếu nhiều conditions, các actual values được nêu đúng source/time.
- [ ] Không assert chính xác số polls/elapsed trên CI do scheduling variability.

### 24.3. Transaction và sự kiện

- [ ] Query DB diễn ra sau commit/rollback nếu assertion nói về durability.
- [ ] Không lấy ORM first-level cache làm bằng chứng commit.
- [ ] Business + outbox được assert với expected counts từ contract, không chỉ so bằng nhau.
- [ ] Outbox row không được gọi là Kafka broker acknowledgement.
- [ ] Kafka event type/key/payload/schema được đối chiếu với fixture độc lập.
- [ ] Consumer inbox marker và business effect được assert cùng transaction scope.
- [ ] WireMock attempts được xem là transport observations, không phải provider effect nếu thiếu ledger.
- [ ] Retry cùng idempotency key được kiểm đúng khi cần tránh double effect.
- [ ] Khi timeout sau POST, outcome ambiguous không bị gán “chắc failed” vô căn cứ.

### 24.4. Isolation, teardown và an toàn

- [ ] Không dùng `Thread.sleep` để canh worker, DB lock hoặc Kafka consumer.
- [ ] Barrier/failpoint được release/reset trong `finally` hoặc teardown.
- [ ] Worker/futures terminal trước khi xóa fixtures có thể còn bị chạm.
- [ ] Test parallel không dùng chung mutable gate hoặc job IDs.
- [ ] PostgreSQL/Kafka/Testcontainers lifecycle được cô lập, migration hoàn tất.
- [ ] Không xóa DB/topic của CI runner khác; chỉ cleanup resource mình sở hữu.
- [ ] Không swallow NullPointerException/security errors để polling qua deadline.
- [ ] Root cause của timeout được giữ làm cause khi wrap AssertionError.
- [ ] Message không chứa secret, auth token, cookie, raw sensitive payload hay PII.
- [ ] Safe requestId/correlationId dùng cho trace/log, không làm metric tags cardinality cao.
- [ ] Report ghi `NOT_EVALUATED`/`NOT_IN_SCOPE` trung thực cho những observation chưa có.
- [ ] Nếu test xanh, kết luận chỉ giới hạn ở những boundaries thật sự được kiểm.

## 25. Ghi nhớ

Một thông báo assertion chất lượng không chỉ nói **“test thất bại”**: nó phải giúp người khác biết **đang chờ điều kiện gì**, **tài nguyên nào**, **đọc ở ranh giới nào**, **giá trị thực tế cuối cùng là gì** và **đã chờ bao lâu**. Với test đồng bộ, dùng AssertJ/JUnit để gắn business identity và oracle độc lập vào expected/actual. Với test bất đồng bộ, dùng Awaitility có deadline, snapshot mỗi poll, fail-fast khi gặp trạng thái terminal không mong đợi và giữ cause khi hết thời gian. Với PostgreSQL, Kafka hoặc HTTP provider, không trộn các loại bằng chứng: **commit**, **broker delivery** và **consumer effect** là những mốc khác nhau. Khi mọi thông báo vừa chính xác, vừa không lộ dữ liệu nhạy cảm, lại gắn với fixture Testcontainers và correlation IDs được cô lập, integration test sẽ dễ chẩn đoán, ít flaky và có giá trị hơn trong CI.





