# Ranh giới giữa lời gọi khởi tạo và công việc chạy nền

## 1. Một lời gọi trả về chưa có nghĩa công việc đã hoàn thành

Một API nhận yêu cầu xuất báo cáo có thể trả HTTP 202 rất nhanh:

~~~text
POST /reports
  → validate request
  → create report job in PostgreSQL
  → enqueue work
  → return 202 Accepted

Background worker
  → claim job
  → query data
  → render file
  → store artifact
  → mark job COMPLETED
~~~

Một test chỉ kiểm tra:

~~~java
mvc.perform(post("/reports").content(request))
    .andExpect(status().isAccepted());

verify(reportService).generate(any());
~~~

có thể xanh dù worker chưa chạy, executor đã từ chối task, task bị mất khi process restart, transaction chưa commit nên worker không nhìn thấy dữ liệu, hoặc file chưa từng được tạo.

**Lời gọi khởi tạo (trigger/submission) và công việc chạy nền (background execution) là hai ranh giới khác nhau.** Integration test phải xác minh đúng contract ở mỗi ranh giới: request được chấp nhận hoặc bị từ chối theo policy; công việc được lưu bền vững nếu yêu cầu; worker thực thi; kết quả được commit; lỗi/retry/shutdown có semantics rõ.

Bài thuộc chương **Tác vụ nền và theo lịch**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi module là học thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trigger, submission, acceptance, execution, completion và durable result.
2. Xác định HTTP/API contract khi task được chạy bất đồng bộ hoặc theo lịch.
3. Kiểm tra @Async/executor, queue, scheduler, database job table và message broker qua integration boundary.
4. Viết test không phụ thuộc vào timing ngẫu nhiên, dùng latch/barrier hoặc bounded polling.
5. Xác minh task chỉ bắt đầu sau transaction commit và không bị mất khi restart.
6. Kiểm tra idempotency, retry, duplicate triggers, lease/claim, timeout và concurrent workers.
7. Kiểm tra scheduled tasks theo clock/time zone và chống chạy trùng.
8. Kiểm tra exception handling, security context propagation và graceful shutdown.
9. Phân biệt test execution thật với test chỉ verify method invocation.
10. Thiết kế fixture, cleanup và CI để không còn background threads/jobs chạy sót sau test.

## 2. Sáu mốc của một background workflow

| Mốc | Ý nghĩa | Bằng chứng phù hợp |
| --- | --- | --- |
| Trigger | Có hành động yêu cầu công việc | HTTP request, domain event, timer tick |
| Submission | Công việc được gửi tới executor/queue | Future/queue acceptance, broker ack |
| Acceptance | Hệ thống cam kết nhận yêu cầu theo contract | 202 + durable job ID hoặc persisted command |
| Execution | Worker thực sự bắt đầu xử lý | Job state/attempt record, controlled probe |
| Completion | Công việc kết thúc thành công hoặc terminal failure | DB state + output artifact/result |
| Recovery | Công việc có thể retry/resume sau lỗi/restart | Retry metadata, lease expiry, outbox |

Không phải ứng dụng nào cũng có sáu bước tách biệt. Một `@Async` method có thể được gọi trực tiếp sau HTTP request và không có durable acceptance; một scheduler có thể tạo job record rồi worker claim. Điều quan trọng là contract nói rõ **thời điểm nào được coi là chấp nhận** và **ai chịu trách nhiệm khi process dừng**.

### 2.1. HTTP 202 không đồng nghĩa worker hoàn tất

HTTP 202 thường diễn đạt server đã chấp nhận request để xử lý sau. Response có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /reports/jobs/8f2e6c7a
Content-Type: application/json

{
  "jobId": "8f2e6c7a",
  "status": "QUEUED"
}
~~~

Client có thể poll GET job status hoặc nhận callback/event khi hoàn thành. Không trả 200/202 rồi để người dùng tưởng file đã sẵn sàng nếu response contract không nói điều đó.

### 2.2. Future hoàn tất và business job hoàn tất là hai việc

`CompletableFuture` có thể complete khi method async return, nhưng nếu method chỉ enqueue bước tiếp theo thì future đó chưa đại diện cho toàn workflow. Ngược lại, một API có thể trả 202 trước khi worker start; đó là behavior đúng nếu job đã được lưu bền vững.

Đặt tên rõ:

- `submissionFuture`: kết quả gửi task vào executor.
- `executionFuture`: kết quả thực thi task cụ thể.
- `jobStatus`: trạng thái nghiệp vụ được lưu và đọc qua API.
- `artifactReady`: file/result đã durable và có thể truy cập.

Đừng dùng một Future không định nghĩa semantics làm oracle duy nhất.

## 3. Phân biệt các mô hình chạy nền

| Mô hình | Cách khởi động | State/queue | Rủi ro chính |
| --- | --- | --- | --- |
| In-process async | Service gọi executor/@Async | Memory queue/Future | Mất task khi process chết |
| Durable job table | API ghi job row, worker poll/claim | PostgreSQL | Claim trùng, stuck lease |
| Message broker | Outbox/producer publish, consumer xử lý | Kafka/RabbitMQ | Duplicate delivery, lost ack |
| Scheduled trigger | Cron/fixed delay/fixed rate | Scheduler registry | Overlap, time-zone, multi-instance duplicate |
| Batch workflow | Job/step execution engine | Metadata store | Restartability, partial step |
| External orchestrator | Workflow engine/cloud scheduler | External state | Callback/retry/authorization |

Chọn test topology theo kiến trúc thật. Một bài kiểm tra `@Async` không tự chứng minh job durable; một bài kiểm tra outbox không tự chứng minh cron trigger không chạy hai lần.

### 3.1. In-process executor

~~~mermaid
sequenceDiagram
    participant API
    participant S as Service
    participant E as Executor
    participant W as Worker
    API->>S: submit(command)
    S->>E: execute(task)
    E-->>S: accepted/rejected
    S-->>API: response
    E->>W: run task later
    W-->>E: success/failure
~~~

Task nằm trong memory của process. Nếu JVM dừng sau khi executor nhận task nhưng trước khi chạy, task có thể mất. Đây có thể là thiết kế hợp lệ cho work best-effort; không nên tuyên bố “accepted durably” nếu không có persistent queue/job record.

### 3.2. Durable job table

~~~mermaid
flowchart LR
    A[API trigger] --> DB[(jobs table)]
    DB --> P[Worker poller]
    P --> C[Claim job]
    C --> W[Execute]
    W --> DB
    DB --> S[Status API]
~~~

Job row có thể lưu `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, attempt count, next run time, lease owner và output reference. Nếu process restart, worker khác có thể reclaim job sau lease expiry.

### 3.3. Broker-backed work

~~~mermaid
flowchart LR
    A[Command] --> DB[(Business row + outbox)]
    DB --> R[Outbox relay]
    R --> B[Broker]
    B --> W[Consumer]
    W --> DB2[(Result/ledger)]
~~~

Outbox giữ ý định gửi cùng business transaction. Broker/consumer vẫn có duplicate/retry semantics; handler cần idempotent. Broker ack không đồng nghĩa job đã hoàn tất nghiệp vụ.

## 4. Viết contract cho trigger và worker riêng biệt

Một job export có thể có contract:

**Trigger contract**

- User được quyền yêu cầu export.
- Input được validate và scope theo tenant.
- Một idempotency key tạo tối đa một job.
- Response trả job ID và status QUEUED sau khi job record commit.
- Nếu không thể lưu durable job, request không được báo accepted.
- Trigger không chờ render file xong.

**Execution contract**

- Worker chỉ claim job ở trạng thái đủ điều kiện.
- Một job không được hai workers cùng tạo business output độc lập.
- Worker ghi result/artifact trước khi mark SUCCEEDED theo transaction/storage protocol.
- Lỗi retryable tăng attempt và lên lịch lại; lỗi terminal chuyển FAILED.
- Restart/lease expiry có thể phục hồi job.
- Worker không vượt tenant/actor permissions đã được ghi nhận và kiểm tra theo policy.

**Completion contract**

- GET status trả SUCCEEDED chỉ khi artifact/result đã tồn tại và truy cập được.
- FAILED có reason/code đã redacted và retry policy rõ.
- Download endpoint kiểm tenant/owner và artifact readiness.
- Completion event được phát theo durable mechanism nếu downstream phụ thuộc nó.

### 4.1. Acceptance nên là một trạng thái bền vững

Nếu API trả 202 trước khi persist job, server có thể crash và quên yêu cầu. Với contract “accepted means durable”, cần transaction:

~~~sql
BEGIN;

INSERT INTO report_jobs(
    id, tenant_id, request_id, status, created_at
) VALUES (
    :jobId, :tenantId, :requestId, 'QUEUED', NOW()
);

INSERT INTO job_outbox(
    event_id, job_id, event_type, payload
) VALUES (
    :eventId, :jobId, 'ReportRequested', :payload
);

COMMIT;
~~~

Unique constraint trên `(tenant_id, request_id)` có thể bảo vệ idempotency. API chỉ trả accepted sau commit thành công; nếu commit fail, trả error theo contract và không tạo job nửa vời.

### 4.2. Nếu chỉ dùng @Async, hãy nói đúng mức guarantee

Một `@Async` method thường gửi task vào executor trong process. Nếu API response 202 chỉ có nghĩa “executor đã nhận vào memory queue”, durability sau process crash không được bảo đảm. Nếu yêu cầu business không cho mất task, chuyển sang durable job table/broker hoặc thêm persistence/outbox; không dùng test chờ method chạy để che gap kiến trúc.

## 5. Spring @Async: proxy, executor và exception boundary

### 5.1. Cấu hình async có tên rõ

~~~java
@Configuration
@EnableAsync
public class AsyncConfig {

    @Bean(name = "reportExecutor")
    public ThreadPoolTaskExecutor reportExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("report-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        executor.initialize();
        return executor;
    }
}
~~~

Ví dụ này dùng executor có bounded queue và shutdown policy minh họa. Production cần cấu hình rejection policy, queue capacity, metrics và timeout theo workload. Unbounded queue có thể biến overload thành memory exhaustion; caller-runs policy có thể khiến “async” task chạy ngay trên request thread.

### 5.2. Gọi qua Spring proxy

~~~java
@Service
public class ReportSubmissionService {

    private final ReportWorker worker;

    public ReportSubmissionService(ReportWorker worker) {
        this.worker = worker;
    }

    public UUID submit(ReportCommand command) {
        UUID jobId = UUID.randomUUID();
        worker.generate(jobId, command);
        return jobId;
    }
}

@Service
public class ReportWorker {

    @Async("reportExecutor")
    public void generate(
            UUID jobId, ReportCommand command) {
        // Generate output and persist result.
    }
}
~~~

Tách worker thành Spring bean riêng giúp lời gọi đi qua proxy. Phản mẫu:

~~~java
@Service
public class BrokenReportService {

    public void submit(ReportCommand command) {
        this.generate(command);
    }

    @Async("reportExecutor")
    public void generate(ReportCommand command) {
        // ...
    }
}
~~~

Trong proxy mode thông dụng, self-invocation qua `this` không đi qua Spring AOP proxy nên `@Async` có thể không được áp dụng. Test cần xác minh thread/execution boundary thực, không chỉ reflection thấy annotation.

### 5.3. Exception handling khác theo return type

- `void @Async`: exception không thể trả qua caller; cần `AsyncUncaughtExceptionHandler`/logging/job state.
- `Future`/`CompletableFuture`: exception được lưu trong future; caller phải quan sát completion.
- Durable job worker: lỗi cần cập nhật attempt/status/retry state bền vững.
- Scheduler: exception có thể ảnh hưởng lần chạy tiếp theo tùy scheduler/config; phải xác định error handler.

Một test chỉ chờ “thread không còn chạy” không chứng minh exception đã được xử lý đúng hoặc status job đã FAILED.

## 6. Thread pool: acceptance, rejection và backpressure

Một executor bounded có thể từ chối khi queue đầy. Đó là một business boundary:

~~~text
Request A → executor accepts task.
Request B → executor accepts task.
Request C → queue full → RejectedExecutionException.
~~~

Cần quyết định API trả 429/503, persist job rồi chờ capacity, hoặc áp một queue durable khác. Không trả 202 nếu task bị reject mà không có durable record/recovery.

### 6.1. Test queue saturation có kiểm soát

Dùng executor test nhỏ, ví dụ một worker và queue capacity một; block worker bằng latch:

~~~text
1. Submit task A; worker enters and blocks at latch.
2. Submit task B; queue holds B.
3. Submit task C; executor is saturated.
4. Assert C follows configured rejection contract.
5. Release latch; await A and B completion.
6. Shutdown executor in finally.
~~~

Không dùng sleep để hy vọng queue đầy. Latch/barrier tạo trạng thái xác định. Test cần phân biệt task đã vào executor queue với job đã được persist.

### 6.2. CallerRunsPolicy có thể thay đổi API latency

Với `CallerRunsPolicy`, task có thể chạy trên thread gọi submit khi executor quá tải. Test phải kiểm thread name/request latency theo contract nếu đây là policy; không mặc định `@Async` luôn chạy trên thread khác.

### 6.3. Queue capacity không phải job durability

Một queue in-memory giữ task qua thời gian ngắn khi process sống; nó không phải persistent queue. Nếu app restart, queued tasks có thể mất. Test shutdown/restart phải xác định rõ đó là behavior chấp nhận được hay lỗi nghiêm trọng.

## 7. @Scheduled: trigger time không phải execution completion

Spring Scheduler có thể kích hoạt theo cron, fixed delay hoặc fixed rate:

| Trigger | Ý nghĩa | Điều cần test |
| --- | --- | --- |
| Cron | Chạy theo lịch/time zone | Tính đúng lần đến hạn |
| Fixed delay | Chờ khoảng delay sau khi lần trước hoàn tất | Không overlap theo semantics scheduler/task |
| Fixed rate | Theo chu kỳ từ thời điểm bắt đầu | Có thể overlap tùy scheduler/pool/config |
| One-shot delayed | Chạy một lần tại thời điểm tương lai | Task registration và cancellation |

Ví dụ:

~~~java
@Component
public class ExpiredReportScheduler {

    private final ExpiredReportService service;

    public ExpiredReportScheduler(ExpiredReportService service) {
        this.service = service;
    }

    @Scheduled(
        cron = "0 */5 * * * *",
        zone = "UTC")
    public void trigger() {
        service.enqueueExpiredReports();
    }
}
~~~

Phương thức scheduler ở đây **trigger/enqueue** công việc; nó không nên được xem là bằng chứng tất cả report đã render xong. Nếu `enqueueExpiredReports()` chạy dài và scheduler gọi lại, phải có overlap/idempotency policy.

### 7.1. Fixed delay và fixed rate khác nhau

- Fixed delay đo khoảng nghỉ sau khi một invocation hoàn tất.
- Fixed rate lên lịch theo cadence; khi execution kéo dài, overlap phụ thuộc scheduler implementation/pool/annotation processing.
- Nhiều application instances đều có thể chạy cùng cron; một `@Scheduled` method không mặc định là distributed singleton.
- DST/time zone có thể làm một cron time xảy ra thiếu/trùng theo local clock.

Test phải nêu rõ scheduler đơn instance hay cluster, zone nào và expected overlap behavior.

### 7.2. Không chờ cron thật trong test

Không viết test đợi 5 phút đến giờ cron. Tách logic “đến hạn cần enqueue” thành service có thể gọi trực tiếp, dùng injected `Clock`/scheduler abstraction để kiểm lịch, hoặc test scheduler với trigger controllable. Một test riêng có thể xác minh annotation/cron config nếu đó là contract cần bảo vệ, nhưng không phải đợi đồng hồ production.

## 8. Scheduled jobs trong môi trường nhiều instance

Một ứng dụng có ba replicas, mỗi replica đều có bean `@Scheduled`. Nếu không có distributed coordination, cùng cron trigger có thể chạy ba lần:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Instance C
    participant DB as PostgreSQL
    A->>DB: find expired reports
    B->>DB: find expired reports
    C->>DB: find expired reports
    DB-->>A: same 100 rows
    DB-->>B: same 100 rows
    DB-->>C: same 100 rows
    A->>DB: enqueue jobs
    B->>DB: enqueue duplicate jobs
    C->>DB: enqueue duplicate jobs
~~~

Một method scheduler đơn giản không tự là distributed lock. Cần lựa chọn một trong các contract:

- Mọi instance có thể trigger nhưng enqueue idempotent theo unique key.
- Chỉ một instance được quyền trigger qua distributed lock/leader election.
- Nhiều instances claim rows bằng cơ chế atomic như `FOR UPDATE SKIP LOCKED`.
- Scheduler chỉ phát một message có deduplication key, consumer xử lý idempotent.

### 8.1. Không chỉ test scheduler chạy một lần trên một JVM

Test đơn instance với một `@Scheduled` bean có thể xanh nhưng production chạy nhiều pods sẽ enqueue trùng. Nếu deployment nhiều instance, integration tests phải mô phỏng ít nhất hai scheduler/worker instances hoặc hai independent transactions trên cùng PostgreSQL/broker.

### 8.2. Distributed lock cần semantics

Nếu dùng ShedLock hoặc DB advisory lock, kiểm tra:

- Lock name/scope có định danh đúng task không?
- Lease/lockAtMostFor có hết hạn khi task chạy lâu hơn không?
- LockAtLeastFor có trì hoãn lần kế tiếp theo policy không?
- Process chết có giải phóng lock hoặc chờ expiry?
- Clock skew giữa hosts ảnh hưởng lock timestamps không?
- Lock được giữ xuyên suốt execution hay chỉ trong lúc trigger/enqueue?

Đừng chỉ verify `lockProvider.lock()` được gọi. Chạy hai scheduler instances đồng thời và kiểm số durable jobs/business effects.

## 9. Clock và timezone: kiểm lịch mà không chờ thời gian thật

Logic “đã đến hạn” nên phụ thuộc `Clock` hoặc một time provider có thể inject:

~~~java
@Component
public class ExpiryPolicy {

    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !expiresAt.isAfter(clock.instant());
    }
}
~~~

Production bean:

~~~java
@Bean
Clock systemClock() {
    return Clock.systemUTC();
}
~~~

Test có thể cấp fixed clock:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-06-01T10:00:00Z"),
    ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T09:59:59Z"))).isTrue();

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T10:00:01Z"))).isFalse();
~~~

Đây là unit/policy test cho time boundary. Integration test scheduler vẫn cần kiểm trigger registration và wiring; không nhất thiết phải đợi đồng hồ thực.

### 9.1. Cron timezone phải được khai báo

`0 0 9 * * MON-FRI` không có nghĩa giống nhau nếu timezone khác. Với UTC, lịch 09:00 UTC; với một timezone địa phương, DST có thể đổi offset. Đưa timezone vào cấu hình có chủ đích, tránh phụ thuộc timezone mặc định của container/host.

### 9.2. DST: thời gian địa phương có thể thiếu hoặc lặp

Khi đồng hồ chuyển sang DST:

- Một local time có thể không tồn tại vào ngày chuyển giờ.
- Một local time có thể xuất hiện hai lần khi đồng hồ quay lùi.
- Cron scheduler có thể áp semantics riêng khi tính next execution.

Nếu lịch nghiệp vụ dùng local business time, test quanh DST transitions với `ZoneId`/`ZonedDateTime`, xác định chính sách skip/run-once/run-twice. Không hardcode giả định mọi ngày đều có 24 giờ.

### 9.3. Clock test không điều khiển thread scheduler tự động

Thay bean `Clock` không nhất thiết thay internal clock của `TaskScheduler`/Quartz. Để test scheduler, có thể gọi service trigger qua một test-controlled scheduler/trigger, hoặc cấu hình scheduler với clock/test hook được hỗ trợ. Đừng giả định fixed Clock đã làm `@Scheduled` tự chạy tức thì.

## 10. Durable job table: trạng thái, claim và lease

Nếu công việc không được mất khi process restart, một job table có thể chứa:

~~~sql
CREATE TABLE background_jobs (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    job_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'QUEUED', 'RUNNING', 'RETRY_WAIT',
            'SUCCEEDED', 'FAILED', 'CANCELLED'
        )),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(80),
    result_reference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, job_type, idempotency_key)
);

CREATE INDEX idx_background_jobs_ready
    ON background_jobs(available_at, created_at)
    WHERE status IN ('QUEUED', 'RETRY_WAIT');
~~~

Schema là ví dụ; production có thể cần attempt table riêng, priority, schedule time, heartbeat, cancellation request và retention/archive policy. Không lưu secrets/raw PII trong payload nếu không cần.

### 10.1. State machine của job

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: claim
    RETRY_WAIT --> RUNNING: due + claim
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> RETRY_WAIT: retryable failure
    RUNNING --> FAILED: terminal/exhausted
    QUEUED --> CANCELLED: cancel
    RETRY_WAIT --> CANCELLED: cancel
    RUNNING --> RETRY_WAIT: lease expired/reclaim
~~~

Các transitions phải được kiểm tra atomically. Ví dụ worker không được chuyển một job đã CANCELLED sang SUCCEEDED chỉ vì một thread cũ hoàn tất muộn, trừ khi cancellation contract cho phép “too late to cancel”.

### 10.2. Claim rows với SKIP LOCKED

Một worker có thể claim một nhóm jobs trong transaction:

~~~sql
WITH candidates AS (
    SELECT id
    FROM background_jobs
    WHERE status IN ('QUEUED', 'RETRY_WAIT')
      AND available_at <= NOW()
    ORDER BY available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batchSize
)
UPDATE background_jobs j
SET status = 'RUNNING',
    lease_owner = :workerId,
    lease_until = NOW() + INTERVAL '60 seconds',
    attempt_count = attempt_count + 1,
    updated_at = NOW()
FROM candidates c
WHERE j.id = c.id
RETURNING j.*;
~~~

Đây là pattern PostgreSQL minh họa; cần chạy trong transaction và điều chỉnh lease/batch theo workload. `SKIP LOCKED` giúp workers khác lấy rows khác đang không bị lock. Nó không tự bảo vệ side effect sau khi lease hết hạn, cũng không bảo đảm worker cũ đã dừng.

### 10.3. Lease và heartbeat

~~~text
Worker A claim job J, lease 60s.
A xử lý 75s nhưng không renew.
Sau 60s worker B reclaim J.
A và B cùng tạo artifact/payment.
~~~

Cần heartbeat/lease renewal hoặc chia task thành steps ngắn. Nhưng kể cả lease hoạt động, network pause/process pause có thể làm worker A thức dậy sau khi lease hết hạn. Dùng fencing token/version để downstream từ chối stale owner khi side effect yêu cầu exclusivity.

### 10.4. Fencing token khác lease owner string

Mỗi lần claim có thể tăng `lease_version`/fencing token. Downstream write chỉ chấp nhận token mới hơn token đã ghi. Nếu chỉ so `lease_owner='worker-A'`, worker A có thể claim lại job và token không phân biệt hai ownership epochs. Token phải monotonic theo job/lock scope và được downstream enforcement; chỉ ghi token ở job table mà không check nơi side effect không tạo fencing thực.

## 11. Job idempotency và at-least-once execution

Một worker có thể xử lý task, commit kết quả rồi crash trước khi đánh dấu job SUCCEEDED. Sau restart, job bị reclaim và chạy lại:

~~~text
A claims J.
A writes artifact/result.
A commits result.
A crashes before marking SUCCEEDED.
Lease expires.
B claims J and runs again.
~~~

Đây là at-least-once execution. Nếu output là file có tên ngẫu nhiên mỗi lần, retry có thể tạo hai artifacts; nếu gửi email, có thể gửi hai lần. Cần idempotency key/business effect ledger hoặc operation có thể overwrite an toàn.

### 11.1. Tạo result theo job ID

Nếu một job tạo một báo cáo logic, storage key có thể deterministic theo job ID/version:

~~~text
reports/{tenantId}/{jobId}/result-v1.pdf
~~~

Retry có thể ghi đè/verify cùng artifact theo contract. Không tạo object key ngẫu nhiên mới mỗi lần mà không có cleanup/manifest; nếu artifact versioning là yêu cầu, lưu output generation riêng và chỉ publish một pointer authoritative.

### 11.2. Không đánh dấu SUCCEEDED trước result durability

Phản mẫu:

~~~text
UPDATE background_jobs SET status='SUCCEEDED';
COMMIT;
write artifact to object storage;
~~~

Process crash sau DB commit nhưng trước upload khiến API báo SUCCEEDED mà file không tồn tại. Một protocol có thể upload vào temporary key, verify durable object, rồi commit result reference + SUCCEEDED; hoặc dùng result state `FINALIZING`/reconciliation. Test phải quan sát object storage stub/MinIO thật theo scope, không chỉ status row.

### 11.3. Side effects remote cần idempotency riêng

Job có thể gửi webhook, email hoặc charge provider. Job idempotency không tự làm external API idempotent. Gửi cùng job hai lần cần cùng provider idempotency key/business event ID; test remote simulator ledger để chứng minh effect không lặp.

## 12. Retry, backoff và terminal failure

Một job thường phân loại lỗi:

| Loại lỗi | Ví dụ | Hành vi |
| --- | --- | --- |
| Retryable | HTTP 503, connection reset, transient DB deadlock | Tăng attempt, backoff, thử lại |
| Terminal | Input invalid, unsupported file type, forbidden operation | FAILED, không retry tự động |
| Unknown outcome | Provider timeout sau khi có thể đã xử lý | Reconcile/idempotent retry |
| Cancellation | User yêu cầu dừng | CANCELLED nếu chưa qua point-of-no-return |
| Worker crash | Process chết, lease hết hạn | Reclaim/restart theo policy |

Backoff có thể là exponential với jitter, nhưng cần cap và max attempts. Không dùng delay cố định quá ngắn khiến downstream bị retry storm; không retry mãi lỗi terminal.

### 12.1. Test retry không chờ nhiều phút

Inject một `Clock`/retry scheduler hoặc cấu hình test backoff nhỏ, đồng thời giữ semantics production. Test:

~~~text
Attempt 1 → stub 503 → RETRY_WAIT.
Advance controllable clock / trigger due retry.
Attempt 2 → stub 503 → RETRY_WAIT.
Attempt 3 → stub 200 → SUCCEEDED.
Assert attempt_count=3 and one business result.
~~~

Nếu retry scheduling phụ thuộc `Instant.now()` trực tiếp, khó test deterministic; inject Clock. Đừng sleep theo backoff production trong CI.

### 12.2. Jitter không làm assertion ngẫu nhiên

Với full-jitter, actual delay nằm trong một range. Test policy nên kiểm giá trị trong bounds bằng seeded random/test source hoặc kiểm `available_at` nằm trong expected interval; không assert một exact random duration. Với integration test end-to-end, dùng test strategy có deterministic delay/clock.

### 12.3. Dead-letter và operator retry

Khi max attempts hết, job FAILED hoặc chuyển queue/DLQ. Nếu có manual retry, nó cần một command mới/attempt generation được audit; không sửa status tùy tiện rồi tạo duplicate external effects. Test operator retry sau terminal failure và xác minh idempotency/attempt history.

## 13. Transaction boundary: worker không đọc dữ liệu chưa commit

Một lỗi thường gặp:

~~~java
@Transactional
public UUID createOrderAndSchedule() {
    Order order = repository.save(new Order(...));
    worker.processAsync(order.getId());
    return order.getId();
}
~~~

Worker chạy trên thread/transaction khác có thể query trước khi transaction tạo order commit. Nó thấy not found hoặc xử lý thiếu dữ liệu. Nếu caller rollback, task vẫn có thể đã chạy và tạo side effects cho order không tồn tại.

### 13.1. Cách đồng bộ với commit

Một lựa chọn là trigger worker sau commit:

~~~java
@Transactional
public UUID createOrder() {
    Order order = repository.save(new Order(...));
    applicationEventPublisher.publishEvent(
        new OrderCreated(order.getId()));
    return order.getId();
}

@Component
public class OrderCreatedListener {

    @Async("reportExecutor")
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void onCreated(OrderCreated event) {
        worker.process(event.orderId());
    }
}
~~~

`@TransactionalEventListener(AFTER_COMMIT)` giúp listener chỉ chạy khi transaction commit. Nhưng event in-memory có thể mất nếu process crash sau commit trước listener execution; nó **không** thay transactional outbox khi yêu cầu durable delivery.

### 13.2. Integration test rollback

Scenario:

1. Mở transaction tạo order và publish domain event.
2. Cố tình rollback transaction.
3. Xác minh worker không tạo report/notification/charge cho order đó.
4. Kiểm event listener không thực thi sau rollback.
5. Chạy happy path commit và xác minh worker có thể thấy row đã commit.

Dùng real Spring transaction manager/DB, không mock `TransactionSynchronizationManager`. Test event listener phải chờ/observe completion với deadline và cleanup executor.

### 13.3. Outbox nếu không được phép mất

Nếu process crash giữa DB commit và in-memory listener execution, outbox row vẫn còn để relay phục hồi. Bài test crash/restart cần kiểm outbox persistence và eventual job execution, không chỉ `@TransactionalEventListener` invocation.

## 14. Test @Async qua Spring context và executor thật

Integration test cho `@Async` cần đi qua Spring proxy và dùng executor thật nếu mục tiêu là kiểm wiring, queue và lifecycle. Không thay executor bằng mock khi muốn chứng minh execution boundary.

### 14.1. Probe có latch

~~~java
@Component
public class AsyncProbe {
    private final CountDownLatch started = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicReference<String> threadName =
            new AtomicReference<>();

    @Async("reportExecutor")
    public CompletableFuture<String> run() throws InterruptedException {
        threadName.set(Thread.currentThread().getName());
        started.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Probe timeout");
        }
        return CompletableFuture.completedFuture("DONE");
    }

    public boolean awaitStarted(Duration timeout)
            throws InterruptedException {
        return started.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    public void release() { release.countDown(); }
    public String threadName() { return threadName.get(); }
}
~~~

Test gọi qua bean Spring được inject:

~~~java
@Test
void asyncMethodRunsOnConfiguredExecutor() throws Exception {
    CompletableFuture<String> future = probe.run();
    try {
        assertThat(probe.awaitStarted(Duration.ofSeconds(3))).isTrue();
        assertThat(probe.threadName()).startsWith("report-");
    } finally {
        probe.release();
    }
    assertThat(future.get(3, TimeUnit.SECONDS)).isEqualTo("DONE");
}
~~~

Cần imports JUnit, Spring, AssertJ và concurrency classes. Latch xác nhận worker đã bắt đầu; không dùng `Thread.sleep`. Luôn release latch trong `finally`, đặt timeout cho future và shutdown executor/context. Nếu assertion fail trước khi release, thread có thể giữ Spring context khiến CI treo.

### 14.2. Proxy và exception

Tách worker thành Spring bean riêng giúp lời gọi đi qua proxy. Self-invocation qua `this` trong proxy mode có thể bỏ qua `@Async`. Với return type `CompletableFuture`, exception được lưu trong future; caller phải quan sát completion. Với `void @Async`, cần kiểm AsyncUncaughtExceptionHandler, job state hoặc error channel vì exception không quay lại caller.

### 14.3. Test executor rejection

Cấu hình test executor một thread và queue capacity một. Dùng latch block task A trong worker, submit B để chiếm queue, submit C để kích saturation. Assert C bị reject hoặc caller-runs theo policy; API không được báo accepted nếu không có durable job record. Release A và đợi A/B hoàn thành; shutdown executor trong finally.

## 15. Durable job integration test với PostgreSQL Testcontainers

Nếu job table là nguồn acceptance, test cần chứng minh trigger ghi durable record, worker claim và result/status commit. Dùng PostgreSQL Testcontainers với migrations thật, không thay repository bằng mock.

### 15.1. API trả 202 sau khi job record commit

~~~java
@Test
void acceptedResponseHasDurableJob() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();

    MvcResult result = mvc.perform(post("/api/reports")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"tenantId":"%s","format":"CSV"}
                """.formatted(tenantId)))
        .andExpect(status().isAccepted())
        .andReturn();

    UUID jobId = UUID.fromString(
        JsonPath.read(result.getResponse().getContentAsString(),
                      "$.jobId"));

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM background_jobs
        WHERE id=? AND tenant_id=?
        """, Integer.class, jobId, tenantId);

    assertThat(count).isEqualTo(1);
}
~~~

Đây là fragment; cần imports, authentication/tenant fixture, DTO, migration và JSONPath dependency. Worker có thể chuyển status QUEUED sang RUNNING/SUCCEEDED trước assertion; vì vậy kiểm row tồn tại và trạng thái hợp lệ, hoặc pause worker nếu cần snapshot acceptance.

### 15.2. Worker không đọc dữ liệu chưa commit

~~~text
Thread A:
  BEGIN
  INSERT business row + job row
  signal inserted-but-uncommitted
  wait for test release
  COMMIT

Worker B:
  attempt claim/read while A transaction is open
  must not observe uncommitted job

Test:
  verify B has not executed before A commit
  release A to commit
  wait B claims and completes
~~~

Với PostgreSQL READ COMMITTED, worker B không thấy row chưa commit. Nếu code enqueue in-memory task trước commit, test có thể tái hiện worker đọc missing row; after-commit/outbox design chỉ để worker thấy job sau commit.

### 15.3. Kiểm completion và artifact

~~~sql
SELECT status, attempt_count, result_reference,
       lease_owner, lease_until
FROM background_jobs
WHERE id = :jobId;
~~~

Kỳ vọng SUCCEEDED, attempt count hợp lệ, result reference có giá trị và lease được release/expired theo contract. Nếu job tạo file, HEAD/read artifact ở storage test thật (ví dụ MinIO) để chứng minh file tồn tại và metadata/content đúng. Status row một mình không đủ.

### 15.4. Restart và lease reclaim

1. Worker A claim job và commit RUNNING + lease.
2. Dừng A tại checkpoint trước side effect hoặc sau side effect idempotent.
3. Advance controllable Clock hoặc làm lease hết hạn theo test config.
4. Worker B reclaim bằng transaction mới.
5. Assert B tiếp tục theo checkpoint/idempotency contract.
6. Assert không duplicate artifact/email/payment.
7. Xác minh job cuối cùng terminal.

Không sleep theo lease production; inject Clock/lease duration nhỏ trong test, giữ nguyên state transition logic.

## 16. Concurrent claim: hai workers không cùng sở hữu một job

Một integration test chạy hai worker instances hoặc hai transactions độc lập trên cùng PostgreSQL Testcontainer:

~~~text
Seed one QUEUED job J.
Start transaction A and B concurrently.
Both execute claim query using SKIP LOCKED.
Expected:
  exactly one worker returns J.
  other worker returns no J (or a different job).
  persisted lease owner/version belongs to winner.
~~~

Với nhiều jobs, mỗi worker có thể nhận rows khác nhau. Oracle là **một job không có hai concurrent valid owners** trong cùng lease epoch.

### 16.1. Lease expiry và stale worker

~~~text
A claims token 4 and pauses before result write.
Lease expires.
B claims token 5 and writes result + SUCCEEDED.
A resumes and attempts write with token 4.
Expected: stale write rejected; B result remains.
~~~

Chỉ kiểm job table có token 5 mà không truyền/check token ở result store chưa chứng minh fencing. Downstream side effect cần nhận và từ chối stale token.

## 17. Scheduled trigger integration test không đợi cron wall clock

Tách logic tìm due jobs và enqueue ra service:

~~~java
@Service
public class ReminderTrigger {
    private final Clock clock;
    private final ReminderJobRepository repository;

    public ReminderTrigger(
            Clock clock, ReminderJobRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }

    public int enqueueDueReminders() {
        return repository.enqueueDueBefore(clock.instant());
    }
}
~~~

Unit test fixed Clock kiểm boundary; integration test dùng PostgreSQL thật để kiểm query due-time và uniqueness:

~~~java
@Test
void triggerEnqueuesOnlyDueReminders() {
    Instant now = Instant.parse("2026-06-01T10:00:00Z");
    insertReminder("due-1", now.minusSeconds(1));
    insertReminder("due-2", now);
    insertReminder("future-1", now.plusSeconds(1));

    int enqueued = trigger.enqueueDueReminders();

    assertThat(enqueued).isEqualTo(2);
    assertThat(countJobs("due-1")).isEqualTo(1);
    assertThat(countJobs("due-2")).isEqualTo(1);
    assertThat(countJobs("future-1")).isZero();
}
~~~

Helpers/schema cần map theo dự án. Boundary `<= now` phải nhất quán với policy. Test gọi trigger service trực tiếp; smoke test riêng có thể kiểm scheduler bean/cron/timezone mà không chờ giờ thật.

### 17.1. Hai triggers đồng thời

Seed một reminder due, gọi trigger từ hai transactions/instances cùng lúc. Database unique key có thể là `(reminder_id, schedule_occurrence)` hoặc idempotency key đại diện occurrence. Sau khi cả hai hoàn tất, chỉ có một job cho occurrence đó.

### 17.2. Schedule occurrence cần identity

~~~text
(reminderId, scheduledForInstant)
(reminderId, businessDate, timezone)
(reportType, tenantId, scheduleWindow)
~~~

Nếu cron chạy lại do restart, cùng occurrence không tạo job thứ hai; occurrence kế tiếp vẫn phải được tạo bình thường.

## 18. Security context và tenant context qua background boundary

HTTP request có principal, security context và tenant context gắn với request thread. Async executor chạy thread khác; `ThreadLocal` không tự truyền an toàn.

Cần quyết định background job chạy dưới identity nào:

- **Actor-bound:** job lưu actor/tenant, worker revalidate quyền hoặc dùng policy snapshot.
- **Service principal:** worker dùng workload identity có quyền giới hạn.
- **System job:** job hệ thống có scope explicit, audit và tenant iteration.
- **Delegated action:** lưu authorization grant/consent cần thiết và expiry/revocation semantics.

Không truyền nguyên SecurityContext mutable giữa threads như cách tắt kiểm tra; không mặc định user role hiện tại vẫn đúng nhiều giờ sau khi job được tạo.

### 18.1. Test không phụ thuộc request ThreadLocal

~~~text
Given:
  User A của tenant A tạo export job J.
When:
  HTTP request kết thúc, worker thread thực thi J.
Then:
  Worker dùng tenant/actor policy đã được thiết kế.
  Không dùng principal của request B trên thread tái sử dụng.
  Không truy cập dữ liệu tenant khác.
  Audit ghi đúng initiator/service actor.
~~~

Tạo hai users/tenants, gửi jobs đồng thời, kiểm file/output và DB scope theo tenant. Thread pool reuse rất quan trọng: worker xử lý job A rồi B, không được giữ ThreadLocal/MDC/tenant context từ A sang B.

### 18.2. SecurityContext propagation có chủ đích

Spring Security có wrappers như `DelegatingSecurityContextExecutor`, nhưng propagation chỉ phù hợp nếu policy muốn thực thi dưới principal đó và context lifecycle được clear. Với durable job chạy sau request hoặc restart, lưu principal ID/tenant ID/authorization context có kiểm soát thường phù hợp hơn việc cố truyền SecurityContext trong memory.

Test cần phản ánh production model, không chỉ dùng `@WithMockUser` trên test thread.

### 18.3. MDC/tracing context

Correlation ID/trace context cần được truyền qua task để logs liên kết được, rồi clear sau execution. Test worker reuse thread:

1. Submit task A với trace A.
2. Submit task B với trace B.
3. Verify logs/probe B không mang trace A.
4. Submit task không có trace và xác minh không kế thừa context cũ.

Không log raw token hoặc PII trong MDC.

## 19. Cancellation, timeout và graceful shutdown

Cancellation không phải lúc nào cũng dừng được công việc đã bắt đầu:

- QUEUED: thường có thể cancel trước khi claim.
- RUNNING: cancellation là cooperative; worker phải kiểm flag/interruption.
- Side effect đã commit: không thể giả vờ rollback bằng cách cancel future.
- SUCCEEDED: cancellation quá muộn, cần compensation nếu domain hỗ trợ.
- Shutdown: hệ thống có thể drain, persist pending work hoặc abandon best-effort task theo contract.

### 19.1. Test cancel queued job

Seed QUEUED job, gửi cancel trước khi worker claim. Sau đó trigger poller và xác minh job không thực thi side effect, status CANCELLED. Nếu worker và cancel race, dùng lock/conditional update để chỉ một transition thắng.

### 19.2. Test cancel running job

~~~text
Worker claims J → RUNNING → signals started → waits.
API cancel J → sets cancellation_requested.
Test releases worker.
Worker checks cancellation token at safe point.
Worker records CANCELLED or compensation state.
Assert no later side effects.
~~~

Nếu worker không cooperative hoặc đang gọi external provider không hỗ trợ cancellation, API có thể trả “cancellation requested” chứ không tuyên bố CANCELLED ngay. Test phải phân biệt acceptance của yêu cầu cancel và completion thực tế.

### 19.3. Graceful shutdown

Một ứng dụng khi shutdown có thể:

- Ngừng nhận jobs mới.
- Drain tasks đang chạy trong grace period.
- Persist/release lease cho jobs chưa chạy.
- Cho phép lease expiry/reclaim sau restart.
- Chặn shutdown vượt deadline.

Test cần xác minh worker thread kết thúc, job state không bị đánh dấu SUCCEEDED sai và pending jobs có recovery path. `waitForTasksToCompleteOnShutdown=true` chỉ chờ executor tasks theo cấu hình; nó không tự persist in-memory queue.

### 19.4. Test shutdown không để thread sống sót

Sau mỗi integration test, stop owned schedulers/listeners/executors và await termination. Không dùng daemon threads để che resource leak. Test có thể kiểm executor terminated và không còn job-owned side effects sau teardown; không assert toàn JVM không còn threads vì Spring/container có background threads riêng.

## 20. Retry và unknown outcome của background job

Một job gọi HTTP provider có thể timeout sau khi remote đã xử lý. Phân loại:

| Outcome | Cách xử lý |
| --- | --- |
| Lỗi trước side effect | Retry thường an toàn theo policy |
| Remote trả 503 chắc chắn chưa xử lý | Retry bounded |
| Timeout/connection reset không biết remote đã xử lý chưa | Query status/reconcile hoặc idempotent retry |
| Side effect thành công, DB mark thất bại | Retry phải nhận diện kết quả cũ |
| Payload không hợp lệ | Terminal failure/quarantine |
| Max attempts exhausted | FAILED + alert/manual repair nếu cần |

### 20.1. Test unknown outcome

Stateful HTTP stub ghi nhận effect rồi drop response. Worker retry cùng idempotency key. Oracle kiểm provider ledger có một business effect, job không tạo output duplicate và cuối cùng đạt outcome theo policy.

### 20.2. Attempt count và business effect count khác nhau

Một job có thể chạy 4 attempts nhưng chỉ tạo một report artifact hoặc một charge. Đừng assert `attempt_count=1` khi retry là behavior hợp lệ; hãy kiểm attempts theo retry policy và business effects theo invariant.

### 20.3. Retry phải có giới hạn

Kiểm max attempts, backoff cap, jitter bounds, next run time, error classification và dead-letter/manual repair. Không để một poison job liên tục chiếm executor thread hoặc làm scheduler không xử lý được các jobs khác.

## 21. Scheduled jobs trong môi trường nhiều instance

Một ứng dụng có ba replicas, mỗi replica đều có bean `@Scheduled`. Nếu không có distributed coordination, cùng cron trigger có thể chạy ba lần:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Instance C
    participant DB as PostgreSQL
    A->>DB: find due reminders
    B->>DB: find due reminders
    C->>DB: find due reminders
    DB-->>A: same rows
    DB-->>B: same rows
    DB-->>C: same rows
    A->>DB: enqueue jobs
    B->>DB: enqueue duplicate jobs
    C->>DB: enqueue duplicate jobs
~~~

Một method scheduler đơn giản không tự là distributed lock. Chọn contract rõ:

- Mọi instance có thể trigger nhưng enqueue idempotent theo unique key.
- Chỉ một instance có quyền trigger qua distributed lock/leader election.
- Nhiều instances claim rows bằng cơ chế atomic như `FOR UPDATE SKIP LOCKED`.
- Scheduler phát message có deduplication key và consumer xử lý idempotent.

### 21.1. Test nhiều scheduler instances

Seed một reminder đến hạn. Khởi động hai scheduler/trigger instances độc lập, cùng dùng PostgreSQL Testcontainer và cùng gọi enqueue. Sau khi hai transactions hoàn tất, chỉ có một job cho occurrence đó; không có duplicate notifications/artifacts. Một unique key có thể là `(reminder_id, schedule_occurrence)`.

Test đơn instance trên một JVM có thể xanh trong khi production chạy nhiều pods lại enqueue ba lần. Nếu deployment nhiều instance, test phải mô phỏng concurrency thực hoặc kiểm idempotency ở database boundary.

### 21.2. Distributed lock cần semantics

Nếu dùng ShedLock hoặc DB advisory lock, kiểm:

- Lock name/scope đúng task.
- Lease/lockAtMostFor có hết hạn khi task chạy lâu không.
- LockAtLeastFor có trì hoãn lần sau không.
- Process chết có giải phóng lock hoặc chờ expiry.
- Clock skew ảnh hưởng timestamps thế nào.
- Lock giữ trong suốt execution hay chỉ lúc trigger/enqueue.

Đừng chỉ verify `lockProvider.lock()` được gọi. Chạy hai lock clients đồng thời và kiểm durable jobs/business effects.

### 21.3. Lease expiry khi task vẫn chạy

~~~text
Instance A lấy lock, task A block ở barrier.
Lease hết hạn.
Instance B lấy lock và bắt đầu cùng task.
A vẫn chưa dừng.
~~~

Lock hết hạn không giết process A. Nếu task có side effect, cần idempotency hoặc fencing token được downstream kiểm. Test dùng latch để điều khiển A/B, không dùng sleep đoán lease expiry.

## 22. Clock, timezone và DST

Logic “đã đến hạn” nên phụ thuộc `Clock`:

~~~java
@Component
public class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !expiresAt.isAfter(clock.instant());
    }
}
~~~

Production bean có thể là:

~~~java
@Bean
Clock systemClock() {
    return Clock.systemUTC();
}
~~~

Test dùng fixed Clock:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-06-01T10:00:00Z"),
    ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T09:59:59Z"))).isTrue();

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T10:00:01Z"))).isFalse();
~~~

Đây là unit/policy test cho time boundary. Thay bean `Clock` không nhất thiết thay internal clock của `TaskScheduler`/Quartz; test scheduler nên dùng controllable trigger hoặc scheduler test hook phù hợp.

### 22.1. Cron phải có timezone

Cron `0 0 9 * * MON-FRI` không có cùng nghĩa trên mọi timezone. Với UTC, lịch 09:00 UTC; với timezone địa phương, DST có thể đổi offset. Đưa `ZoneId` vào cấu hình rõ ràng, không phụ thuộc timezone mặc định của host/container.

### 22.2. DST có thể làm local time thiếu hoặc lặp

Một local time có thể không tồn tại khi đồng hồ tiến lên, hoặc xuất hiện hai lần khi quay lùi. Nếu lịch nghiệp vụ dùng local business time, test quanh DST transitions bằng `ZoneId`/`ZonedDateTime` và xác định skip/run-once/run-twice. Không giả định mọi ngày có đúng 24 giờ.

### 22.3. Schedule occurrence cần identity

~~~text
(reminderId, scheduledForInstant)
(reminderId, businessDate, timezone)
(reportType, tenantId, scheduleWindow)
~~~

Nếu cron chạy lại do restart, cùng occurrence không tạo job thứ hai; occurrence kế tiếp vẫn phải được tạo bình thường. Không dùng reminder ID đơn độc làm idempotency key nếu nghiệp vụ cần chạy mỗi ngày/giờ.

## 23. Security context và tenant context qua background boundary

HTTP request có principal, security context và tenant context gắn với request thread. Async executor chạy thread khác; `ThreadLocal` không tự truyền an toàn.

Cần xác định worker chạy dưới identity nào:

- **Actor-bound:** lưu actor/tenant; worker revalidate quyền hoặc dùng authorization snapshot có expiry.
- **Service principal:** workload identity có quyền giới hạn.
- **System job:** scope tenant rõ, audit và iteration có kiểm soát.
- **Delegated action:** grant/consent được lưu có expiry/revocation semantics.

Không truyền nguyên SecurityContext mutable giữa threads như cách tắt kiểm tra; không mặc định user role hiện tại vẫn đúng nhiều giờ sau khi job được tạo.

### 23.1. Test tenant isolation và thread reuse

~~~text
Given:
  User A tenant A tạo export job JA.
  User B tenant B tạo export job JB.
When:
  Một worker thread xử lý JA rồi JB.
Then:
  Output JA chỉ chứa dữ liệu A.
  Output JB chỉ chứa dữ liệu B.
  Audit ghi đúng initiator/service actor.
  JB không kế thừa ThreadLocal/MDC/tenant context của JA.
~~~

Tạo hai users/tenants và kiểm output + DB scope theo tenant. Spring Security có wrappers như `DelegatingSecurityContextExecutor`, nhưng chỉ dùng nếu policy yêu cầu principal propagation và context được clear. Với durable jobs sau restart, lưu principal ID/tenant ID/authorization context có kiểm soát thường phù hợp hơn truyền SecurityContext trong memory.

### 23.2. MDC/tracing context

Correlation ID/trace context cần được truyền qua task rồi clear sau execution. Test worker reuse thread: task A mang trace A, task B mang trace B, task không trace không được kế thừa trace trước. Không log raw token hoặc PII trong MDC.

## 24. Cancellation, timeout và graceful shutdown

Cancellation không phải lúc nào cũng dừng được công việc đã bắt đầu:

- QUEUED: thường có thể cancel trước khi claim.
- RUNNING: cancellation là cooperative; worker phải kiểm flag/interruption.
- Side effect đã commit: không thể giả vờ rollback bằng cách cancel future.
- SUCCEEDED: cancellation quá muộn, cần compensation nếu domain hỗ trợ.
- Shutdown: drain, persist pending work hoặc abandon best-effort theo contract.

### 24.1. Test cancel queued job

Seed QUEUED job, gửi cancel trước khi worker claim. Trigger poller và xác minh job không tạo side effect, status CANCELLED. Nếu worker và cancel race, dùng lock/conditional update để chỉ một transition thắng.

### 24.2. Test cancel running job

~~~text
Worker claims J → RUNNING → signals started → waits.
API cancel J → sets cancellation_requested.
Test releases worker.
Worker checks cancellation token at safe point.
Worker records CANCELLED or compensation state.
Assert no later side effects.
~~~

Nếu worker không cooperative hoặc đang gọi external provider không hỗ trợ cancellation, API có thể trả “cancellation requested” chứ không tuyên bố CANCELLED ngay. Test phân biệt acceptance của yêu cầu cancel và completion thực tế.

### 24.3. Graceful shutdown

Ứng dụng có thể ngừng nhận jobs mới, drain tasks trong grace period, persist/release lease cho jobs chưa chạy và cho phép lease expiry/reclaim sau restart. Test xác minh worker thread kết thúc, job state không bị đánh dấu SUCCEEDED sai và pending jobs có recovery path.

`waitForTasksToCompleteOnShutdown=true` chỉ chờ executor tasks theo cấu hình; nó không tự persist in-memory queue. Sau test, stop owned schedulers/listeners/executors và await termination. Không dùng daemon threads để che resource leak; không assert toàn JVM không còn threads vì Spring/container có background threads riêng.

## 25. Retry và unknown outcome của background job

Một job gọi HTTP provider có thể timeout sau khi remote đã xử lý:

| Outcome | Cách xử lý |
| --- | --- |
| Lỗi trước side effect | Retry thường an toàn theo policy |
| Remote trả 503 chắc chắn chưa xử lý | Retry bounded |
| Timeout không biết remote đã xử lý chưa | Query status/reconcile hoặc idempotent retry |
| Side effect thành công, DB mark thất bại | Retry nhận diện kết quả cũ |
| Payload không hợp lệ | Terminal failure/quarantine |
| Max attempts exhausted | FAILED + alert/manual repair |

### 25.1. Test unknown outcome

Stateful HTTP stub ghi nhận effect rồi drop response. Worker retry cùng idempotency key. Oracle kiểm provider ledger có một business effect, job không tạo output duplicate và cuối cùng đạt outcome theo policy.

### 25.2. Attempts và business effects khác nhau

Một job có thể chạy 4 attempts nhưng chỉ tạo một report artifact hoặc một charge. Đừng assert `attempt_count=1` khi retry là behavior hợp lệ; kiểm attempts theo retry policy và business effects theo invariant.

### 25.3. Retry có giới hạn

Kiểm max attempts, backoff cap, jitter bounds, next run time, error classification và dead-letter/manual repair. Không để poison job chiếm executor vô hạn hoặc làm scheduler không xử lý được jobs khác.

## 26. Artifact và business result phải durable trước khi báo SUCCEEDED

Một job export có thể tạo file CSV/PDF, object storage key, checksum và metadata. Thứ tự nên có contract:

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant S as Object Storage
    participant D as PostgreSQL
    W->>S: Upload temporary artifact
    S-->>W: Durable object reference
    W->>S: Verify metadata/checksum
    W->>D: Save result reference + SUCCEEDED
    D-->>W: COMMIT
~~~

Nếu upload thành công nhưng DB update fail, retry có thể kiểm object deterministic key rồi tiếp tục. Nếu DB mark SUCCEEDED trước upload, API có thể báo file không tồn tại.

### 26.1. Test với MinIO/Testcontainers

Nếu storage boundary thuộc yêu cầu, dùng MinIO container hoặc local object storage emulator:

- Worker chạy job với dữ liệu synthetic.
- Chờ job status SUCCEEDED.
- Đọc object bằng key trong result reference.
- Kiểm content type, size, checksum và file content.
- Kiểm object thuộc đúng tenant/job namespace.
- Retry sau lỗi không tạo nhiều artifacts ngoài policy.

Không chỉ mock `ObjectStorage.put()`. Nếu provider không có Testcontainers phù hợp, dùng local HTTP stub/stateful storage fake qua socket và ghi rõ giới hạn.

### 26.2. Failure giữa upload và DB commit

Inject lỗi sau khi object upload thành công nhưng trước khi DB transaction ghi result. Sau recovery, job không được báo SUCCEEDED khi thiếu result reference hợp lệ; object tạm có thể được reuse hoặc cleanup bởi reconciler. Test kiểm cả DB row và storage state, không chỉ exception.

### 26.3. Download là một boundary khác

Job SUCCEEDED không tự cấp quyền tải file. Download endpoint phải xác minh tenant/owner, artifact readiness và signed URL TTL. Test user tenant B không đọc file tenant A dù biết job ID/object key.

## 27. Email/webhook và các side effects ngoài transaction

Một worker có thể ghi DB, gửi email, publish event và gọi webhook. Một DB transaction không bao hết các effects đó.

~~~text
Invoice row + EmailOutbox row COMMIT together.
Email relay sends with stable message ID.
Provider accepts email.
Relay crashes before marking sent.
Relay retries.
~~~

SMTP thông thường không bảo đảm idempotency toàn cục chỉ vì dùng cùng Message-ID. Nếu provider không hỗ trợ dedup, hệ thống phải chấp nhận/giảm rủi ro duplicate hoặc thiết kế reconciliation. Test quan sát email simulator ledger, không chỉ verify `mailSender.send`.

### 27.1. Transactional event và crash window

`@TransactionalEventListener(AFTER_COMMIT)` giúp tránh worker đọc dữ liệu chưa commit, nhưng listener in-memory vẫn có crash window sau commit. Với task phải bền vững, job row/outbox nên được ghi cùng transaction. Hai scenario khác nhau:

- Rollback: không có job/outbox và không có worker side effect.
- Commit + process crash trước trigger: durable job/outbox còn để relay khôi phục.

Test rollback không thay test crash-after-commit.

### 27.2. Manual retry và audit

Operator retry job FAILED phải tạo attempt generation hoặc retry command có audit; không sửa status tùy tiện rồi lặp external effect. Kiểm actor, reason, permission, idempotency key và history. Một manual retry không được làm mất evidence của các attempts trước.

## 28. Ma trận failure scenarios

| Failure point | Trạng thái có thể quan sát | Bất biến cần kiểm |
| --- | --- | --- |
| Request validation fail | Không có job | No phantom acceptance |
| Job insert/transaction fail | Không có durable job/outbox | Không trả accepted sai |
| Executor rejects task | Không có durable acceptance nếu in-memory | Rejection contract rõ |
| Process crash sau enqueue memory | Task có thể mất | Best-effort hoặc durable guarantee |
| DB commit job, worker chưa claim | QUEUED | Recover sau restart |
| Worker claim rồi crash | RUNNING + lease | Lease expiry/reclaim |
| Worker tạo artifact rồi crash | Artifact có thể tồn tại, job chưa SUCCEEDED | Retry không tạo duplicate |
| Provider effect thành công, response mất | Unknown remote outcome | Idempotency/reconciliation |
| DB result commit rồi worker crash | Result durable, status có thể chưa terminal | Resume không lặp side effect |
| Scheduler hai instances | Duplicate trigger | One occurrence/job |
| Lock hết hạn khi task chạy | Hai workers có thể overlap | Fencing/idempotency |
| Cancel và claim đồng thời | Một transition thắng | Không chạy job đã cancel trái policy |
| Shutdown giữa task | Partial work | Graceful drain/reclaim |
| Retry attempts exhausted | FAILED/DLQ | No infinite retry |
| Tenant bị revoke sau enqueue | Actor state thay đổi | Revalidate/snapshot policy |
| DST/timezone transition | Cron ambiguity | Schedule occurrence contract |

### 28.1. Trigger failure và worker failure là hai tests

DB không lưu job là acceptance failure; worker timeout sau khi claim là execution failure. Hai lỗi có status/API behavior, retry và observability khác nhau. Một test trigger không thay bài test worker.

## 29. Phản mẫu thường gặp

| Phản mẫu | Vì sao chưa chứng minh? | Cách kiểm đúng |
| --- | --- | --- |
| HTTP 202 rồi test kết thúc | Chỉ biết trigger trả accepted | Kiểm job persisted và result |
| Verify async method được gọi | Không chứng minh proxy/executor chạy | Spring context + latch + outcome |
| Self-invocation @Async | Proxy có thể bị bypass | Tách worker bean |
| @Async void, bỏ exception | Caller không nhận lỗi | Error handler/job failure state |
| Executor queue không giới hạn | Overload tích tụ trong memory | Saturation/rejection test |
| Executor nhận task = durable | Process crash có thể mất | Job table/outbox/broker |
| Cron chạy một lần trong test | Production có nhiều replicas | Multi-instance/idempotent occurrence |
| Chờ cron thật bằng sleep | Chậm/flaky | Inject Clock/trigger |
| Clock fixed nhưng scheduler dùng system clock | Trigger không được điều khiển | Controlled TaskScheduler |
| Worker chạy trước DB commit | Đọc missing/partial data | AFTER_COMMIT hoặc outbox |
| Verify lockProvider.lock | Không chứng minh lock exclusivity | Two instances + shared store |
| Lease owner string không fencing | Stale worker ghi sau reclaim | Monotonic token được downstream check |
| Mark SUCCEEDED trước artifact upload | API báo hoàn tất sai | Verify artifact durability trước status |
| Retry tạo object key ngẫu nhiên | Duplicate artifacts | Deterministic key/idempotency |
| Job idempotency coi như provider idempotency | Remote effect vẫn duplicate | External simulator ledger |
| Cancel future = rollback side effect | Remote work có thể đã commit | Cooperative cancellation/compensation |
| Shutdown executor không drain | In-memory task có thể mất | Shutdown/reclaim contract |
| ThreadLocal giữ tenant giữa tasks | Cross-tenant data leak | Context propagation/cleanup test |
| Cleanup DB khi worker còn chạy | Late write tạo lại rows | Stop/await worker trước cleanup |
| Test-managed transaction che visibility | Worker không thấy fixture | Commit fixture trước execution |

## 30. Bài tập thực hành

### Bài 1 — HTTP 202 nhưng task không chạy

API trả 202 và verify worker method được gọi, nhưng file không tồn tại.

**Yêu cầu:** xác định boundary còn thiếu và oracle completion.  
**Gợi ý:** job status, worker execution, artifact storage và bounded polling.

### Bài 2 — @Async self-invocation

Một method gọi method khác trong cùng bean có annotation @Async; test thread vẫn là request thread.

**Yêu cầu:** giải thích proxy boundary và sửa kiến trúc.  
**Gợi ý:** worker bean riêng, Spring proxy, latch test.

### Bài 3 — Executor saturation

Executor có một thread và queue capacity một. Ba requests tới khi task đầu block.

**Yêu cầu:** thiết kế deterministic test cho request thứ ba.  
**Gợi ý:** CountDownLatch, rejection policy và API acceptance semantics.

### Bài 4 — Worker chạy trước commit

Request transaction tạo order rồi submit async worker; worker không tìm thấy order.

**Yêu cầu:** mô tả failure window và test rollback/commit.  
**Gợi ý:** worker thread khác transaction, AFTER_COMMIT hoặc outbox.

### Bài 5 — Scheduler nhiều replicas

Ba instances cùng cron và tạo ba jobs cho một reminder occurrence.

**Yêu cầu:** thiết kế invariant và test.  
**Gợi ý:** unique occurrence key, distributed lock hoặc atomic claim; hai independent contexts.

### Bài 6 — Clock và DST

Cron chạy 09:00 local time nhưng host timezone khác, ngày DST đổi giờ.

**Yêu cầu:** xác định timezone contract và test boundaries.  
**Gợi ý:** ZoneId, injected Clock, scheduled occurrence identity.

### Bài 7 — Lease expiry và stale worker

Worker A pause; lease hết hạn, B reclaim và hoàn thành; A thức dậy ghi result.

**Yêu cầu:** test fencing.  
**Gợi ý:** monotonic fencing token được kiểm ở downstream write.

### Bài 8 — Artifact có nhưng status RUNNING

Worker upload file rồi crash trước DB status update.

**Yêu cầu:** thiết kế retry/reconciliation không tạo file trùng.  
**Gợi ý:** deterministic storage key, checksum và FINALIZING state.

### Bài 9 — Status SUCCEEDED nhưng file thiếu

DB cập nhật SUCCEEDED trước upload; process crash.

**Yêu cầu:** sửa thứ tự và viết integration assertion.  
**Gợi ý:** verify durable object trước result reference/SUCCEEDED.

### Bài 10 — Remote provider timeout

Email/payment provider xử lý thành công nhưng response mất; job retry.

**Yêu cầu:** phân biệt attempts và business effects.  
**Gợi ý:** stateful simulator ledger và stable idempotency key.

### Bài 11 — Cancel và claim race

Worker claim cùng lúc user cancel QUEUED job.

**Yêu cầu:** xác định transition nào thắng và side effect có được chạy không.  
**Gợi ý:** conditional update/row lock, state machine, deterministic barrier.

### Bài 12 — ThreadLocal tenant bị rò

Worker xử lý tenant A rồi tenant B trên cùng thread, task B truy cập nhầm A.

**Yêu cầu:** test và khắc phục.  
**Gợi ý:** context propagation có chủ đích, clear context, DB queries scoped.

### Bài 13 — Shutdown khi job đang chạy

Ứng dụng shutdown sau khi worker ghi một phần result.

**Yêu cầu:** phân biệt drain, retry và compensation.  
**Gợi ý:** graceful timeout, lease/reclaim, idempotent side effects.

### Bài 14 — Manual retry job FAILED

Operator retry job đã gửi webhook một lần.

**Yêu cầu:** bảo vệ không gửi webhook duplicate hoặc tạo attempt history sai.  
**Gợi ý:** retry generation, idempotency contract, provider journal.

### Bài 15 — Chọn test phù hợp

Team chỉ dùng unit test cho cron và mock executor cho async worker.

**Yêu cầu:** đề xuất test matrix.  
**Gợi ý:** clock policy, Spring proxy, PostgreSQL job claim, multi-instance scheduler, artifact/provider boundary.

## 31. Checklist review background và scheduled integration tests

- [ ] Phân biệt trigger, submission, acceptance, execution, completion và recovery.
- [ ] HTTP 202 chỉ được trả theo acceptance contract; durable acceptance có persisted job/outbox.
- [ ] In-process executor được mô tả đúng mức durability.
- [ ] @Async test đi qua Spring proxy; không dựa vào self-invocation.
- [ ] Executor có bounded capacity, rejection/backpressure policy và saturation test.
- [ ] Async exception được quan sát qua Future/error handler/job state.
- [ ] Latch/future/polling có timeout và cleanup trong finally.
- [ ] Scheduler logic tách khỏi wall-clock trigger để test được.
- [ ] Clock/timezone/cron/DST có contract rõ.
- [ ] Multi-instance scheduler được test hoặc enqueue idempotent theo occurrence.
- [ ] Distributed lock/lease có expiry, crash và stale-owner semantics.
- [ ] Durable job table có state machine, attempts, lease và recovery.
- [ ] Worker claim dùng transaction/atomic query; concurrency test dùng connections độc lập.
- [ ] Lease fencing token được downstream enforcement nếu cần.
- [ ] Worker không đọc fixture chưa commit.
- [ ] Outbox/job record được ghi cùng business transaction khi task không được phép mất.
- [ ] Job result/artifact durable trước khi status SUCCEEDED.
- [ ] Retry/unknown outcome dùng idempotency cho external effects.
- [ ] Max attempts, backoff, jitter và terminal failure được kiểm.
- [ ] Cancellation phân biệt requested và completed; side effects đã commit có compensation policy.
- [ ] Graceful shutdown không làm mất recovery path hoặc đánh dấu success sai.
- [ ] Security/tenant context được truyền hoặc revalidate đúng; ThreadLocal/MDC được clear.
- [ ] Worker không dùng principal cũ để vượt quyền đã revoke.
- [ ] Artifact/download endpoint kiểm tenant/owner và readiness.
- [ ] Testcontainers dùng schema/migrations thật và endpoints test-owned.
- [ ] Parallel tests có IDs/resources riêng, không xóa shared jobs/queues.
- [ ] Cleanup dừng scheduler/worker/executor trước khi xóa fixtures.
- [ ] CI phát hiện 0 integration tests và lưu job/event diagnostics.
- [ ] Deadline CI hữu hạn; không sleep chờ cron/backoff production.
- [ ] Kết luận chỉ giới hạn trong durability/execution contract đã quan sát.

## 32. Tổng kết

**Ranh giới giữa lời gọi khởi tạo và công việc chạy nền là ranh giới giữa “hệ thống đã nhận trách nhiệm” và “hệ thống đã tạo ra kết quả”.** Một HTTP 202, lời gọi `@Async`, cron tick, executor acceptance hoặc broker acknowledgment đều chưa tự chứng minh worker đã hoàn tất nghiệp vụ.

Hãy kiểm từng mốc: trigger được xác thực và idempotent; acceptance được lưu bền vững nếu contract yêu cầu; worker claim và thực thi theo lease/ownership policy; transaction và external side effects có recovery; result/artifact durable trước trạng thái SUCCEEDED; retry/cancel/shutdown không tạo duplicate hoặc mất việc. Với scheduler, thêm clock/timezone, DST và multi-instance coordination. Với worker, thêm context propagation, tenant security, backpressure và cleanup.

JUnit, Spring TestContext, Testcontainers, PostgreSQL, broker/storage test doubles có trạng thái, latch/barrier và bounded polling giúp kiểm chứng cả trigger lẫn execution. **Test chỉ được coi là hoàn tất khi nó chứng minh đúng contract của cả hai ranh giới, với bằng chứng quan sát được và có thể lặp lại trong CI.**
