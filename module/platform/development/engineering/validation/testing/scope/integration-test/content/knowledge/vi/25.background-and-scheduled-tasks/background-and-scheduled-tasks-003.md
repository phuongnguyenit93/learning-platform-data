# Quan sát trạng thái bắt đầu, hoàn thành và thất bại của job

> **Chương:** Tác vụ nền và theo lịch  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học thực hành JUnit, Spring TestContext, PostgreSQL/Testcontainers, transaction, fixture, deadline và cô lập dữ liệu để kiểm tra job thực sự **bắt đầu, hoàn thành hoặc thất bại** một cách quan sát được trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt một **lần scheduler kích hoạt**, một **lần chạy job**, một **attempt**, một **business operation** và một **side effect**.
2. Định nghĩa trạng thái `RUNNING`, `SUCCEEDED`, `FAILED`, `UNKNOWN` (và `QUEUED`/`RETRYING` nếu hệ thống cần), kèm bất biến về thời điểm bắt đầu, kết thúc và kết quả.
3. Giải thích vì sao log “job started” hay việc method `@Scheduled` trả về **không đủ** chứng minh dữ liệu đã commit và consumer/downstream đã hoàn tất.
4. Thiết kế bảng `job_runs` bền vững và kiểm tra **start record**, business transaction, terminal status trong các transaction đúng ranh giới.
5. Viết integration test Spring Boot/JUnit/PostgreSQL Testcontainers để xác minh cả thành công, xử lý **0 phần tử**, thất bại trước commit, retry và trạng thái mồ côi sau crash.
6. Biết cách **tiêm lỗi xác định** ở giữa transaction, tránh dựa vào `Thread.sleep` hoặc thời điểm cron chạy ngẫu nhiên.
7. Quan sát scheduler, worker, database và messaging bằng **metrics, structured logs, trace/correlation IDs** nhưng tránh nhãn metric có cardinality cao hoặc thông tin nhạy cảm.
8. Phân biệt deadline của test, timeout của một attempt, lịch chạy cron, retry/backoff và `lease` khi có nhiều instance.
9. Hiểu bẫy Spring `@Scheduled`, `@Async`, AOP `@Transactional`, exception handler, Quartz/Kubernetes CronJob và worker process restart.
10. Thiết kế checklist CI thể hiện rõ **ranh giới thực sự được kiểm thử**, trạng thái không chắc chắn và những trường hợp chưa thể kết luận.

## 1. Một job “đã chạy” nghĩa là gì?

Giả sử nền tảng học tập có một job định kỳ: đánh dấu `Enrollment` quá hạn thành `EXPIRED` để dịch vụ khác ngừng cấp quyền học tập.

Luồng ví dụ:

```text
Spring scheduler: mỗi 5 phút
  -> EnrollmentExpirySchedule.tick()
  -> EnrollmentExpiryRunner.runOnce(runId, cutoff)
       -> Ghi job_runs: RUNNING
       -> EnrollmentExpiryWorker.expireBefore(cutoff)
            -> PostgreSQL: UPDATE enrollments
            -> COMMIT transaction
       -> Ghi job_runs: SUCCEEDED, processed_count=N
  -> Scheduler tiếp tục chu kỳ kế tiếp
```

Trong production, tác vụ có thể mở rộng thêm transactional outbox để phát `EnrollmentExpired` tới Kafka. Nhưng bản thân một dòng log `"Job started"` không cho biết:

- Scheduler **đã đến lịch** hay chỉ có một thread được khởi tạo?
- Có thực sự vào method worker hay bị lock/feature flag bỏ qua?
- Worker có xử lý dòng dữ liệu nào không?
- Có exception bị bắt rồi nuốt không?
- Transaction của worker đã commit, rollback hay kết quả commit **chưa rõ** do mất kết nối?
- Status đã được ghi bền vững trước khi process chết chưa?
- Nếu job phát event, Kafka broker/consumer đã xử lý hay chưa?
- Hai pod cùng chạy job có ghi đè nhau hoặc thực hiện cùng một side effect hai lần không?

Muốn kiểm thử đáng tin cậy, cần **định nghĩa quan sát được điều gì tại từng ranh giới** thay vì quy ước “method trả về là xong” cho mọi kiến trúc.

## 2. Phân biệt trigger, job run, attempt và business effect

| Khái niệm | Định nghĩa | Ví dụ | Dễ nhầm với |
| --- | --- | --- | --- |
| **Schedule/trigger** | Tín hiệu yêu cầu xem xét thực thi | Cron 00:05 UTC | Không bảo đảm job bắt đầu |
| **Job definition** | Loại công việc phải làm | `enrollment-expiry` | Không phải một lần chạy |
| **Job run** | Một lần thực thi logic có `runId` riêng | Run R-42 | Không phải toàn bộ lịch sử job |
| **Attempt** | Một lần thử của run/operation, có thể retry | Attempt 2 sau timeout | Không luôn là job run mới |
| **Business key** | Đối tượng/ý định xử lý | Enrollment ID | Không thay bằng runId |
| **Side effect** | Tác động đã commit hoặc bên ngoài đã nhận | UPDATE DB, Kafka event, email | Không đồng nghĩa “job SUCCEEDED” |
| **Correlation ID** | Định danh liên kết log/hop | `it-job-42` | Không phải authentication/idempotency |
| **Trace ID/span ID** | Distributed tracing context | Một trace gồm nhiều spans | Không dùng làm business key |

Một scheduler có thể kích hoạt hai lần mà worker chỉ chạy một lần vì distributed lock. Ngược lại, một run có thể gồm ba attempts vì retry. Khi báo cáo metrics và trạng thái, hãy ghi rõ **đang đếm thứ gì**.

### 2.1. Lịch bị lỡ có thể không tạo job run

Nếu ứng dụng tắt lúc 02:00, một `@Scheduled` cron trong process thường **không tự lưu** mọi lần kích hoạt bị lỡ để chạy bù khi khởi động lại. Một bảng `job_runs` chỉ có các run đã được tạo không đủ chứng minh lịch được tuân thủ.

Muốn kiểm tra “đúng lịch” cần thêm quan sát:

- Lịch cấu hình và timezone thực tế.
- `scheduler.trigger`/`scheduler.skip` metrics hoặc audit riêng.
- Lần chạy gần nhất thành công và `expected_next_run_at` (nếu quy định).
- Missed-trigger/latency alert, hoặc một job scheduler **durable** với misfire policy như Quartz.
- Nếu dùng Kubernetes CronJob, quan sát lịch controller và các Job/Pod, không chỉ bảng trong application.

## 3. Máy trạng thái: bắt đầu, hoàn thành, thất bại, chưa rõ

### 3.1. Máy trạng thái tối thiểu

```mermaid
stateDiagram-v2
    [*] --> RUNNING: insert job_runs + commit
    RUNNING --> SUCCEEDED: worker transaction commit + status commit
    RUNNING --> FAILED: lỗi biết chắc rollback + status commit
    RUNNING --> UNKNOWN: crash/commit outcome ambiguous/recovery
    UNKNOWN --> SUCCEEDED: reconcile xác nhận thành công
    UNKNOWN --> FAILED: reconcile xác nhận thất bại
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Ở đây `UNKNOWN` không phải “job chắc chắn thất bại”. Nó ghi nhận **chưa đủ bằng chứng** để kết luận; có thể tồn tại effect đã commit nhưng status chưa kịp ghi.

Những hệ thống khác có thể cần `QUEUED`, `CLAIMED`, `RETRYING`, `CANCELLED`, `TIMED_OUT` hoặc `ABANDONED`. Không có bộ tên trạng thái bắt buộc cho mọi ứng dụng. Quan trọng là chuyển trạng thái có ý nghĩa ổn định và không đảo kết quả trái phép.

### 3.2. Bất biến trạng thái

| Bất biến | Điều cần kiểm |
| --- | --- |
| Mỗi `runId` duy nhất | Không có hai dòng `job_runs` với cùng run ID |
| `RUNNING` có `started_at` | Start đã được ghi bền vững |
| `RUNNING` chưa có `finished_at` | Không tự coi còn chạy mãi nếu process chết |
| `SUCCEEDED` có `finished_at` và kết quả | Worker đã commit và terminal update được xác nhận |
| `FAILED` có error code phù hợp và end time | Lỗi đã phân loại, không dump exception/secret |
| `UNKNOWN` không được hiển thị như `FAILED` chắc chắn | Cần recovery/reconciliation |
| Không chuyển lại trạng thái terminal thành RUNNING tùy tiện | Tránh chạy lại cùng run làm sai audit |
| `processed_count = 0` có thể là `SUCCEEDED` | Không có dữ liệu cần xử lý không phải lỗi |
| Không đánh dấu success trước DB commit | Tránh “xanh giả” nếu transaction rollback |
| Một business effect không bị nhân đôi khi retry | Idempotency ở DB/provider/message boundary |

### 3.3. Start không đồng nghĩa nhận việc đã thành công

Nếu scheduler gọi `runOnce` nhưng database đang unavailable, thậm chí dòng `RUNNING` có thể **chưa được tạo**. Đây là lỗi ở **bước quan sát bắt đầu**, không phải business worker đã thất bại.

Ngược lại, nếu ghi `RUNNING` trước rồi worker không chạy được vì dependency chết, bảng job_runs phải phản ánh run đã bắt đầu nhưng kết thúc bằng `FAILED` hoặc `UNKNOWN` theo bằng chứng. Không ghi giả `SUCCEEDED` chỉ vì trigger method kết thúc mà không ném exception.

## 4. Timeline chuẩn và các khoảng trống cần test

### 4.1. Success path

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant R as JobRunner
    participant A as JobRunStore
    participant W as ExpiryWorker
    participant DB as PostgreSQL
    S->>R: runOnce(runId, cutoff)
    R->>A: start RUNNING
    A->>DB: INSERT job_runs + COMMIT
    R->>W: expireBefore(cutoff)
    W->>DB: UPDATE enrollments
    DB-->>W: COMMIT business transaction
    W-->>R: processedCount=N
    R->>A: succeeded(runId, N)
    A->>DB: UPDATE job_runs + COMMIT
    R-->>S: SUCCEEDED
```

Chỉ sau **cả business commit và terminal status commit** ta mới có bằng chứng bền vững `SUCCEEDED` của run trong thiết kế này.

### 4.2. Failure trước business commit

```text
start RUNNING: COMMITTED
    |
business UPDATE enrollments (transaction còn mở)
    |
failpoint ném runtime exception
    |
business transaction ROLLBACK
    |
mark FAILED: transaction khác COMMITTED
    |
run có status FAILED, enrollment vẫn ACTIVE
```

Test phải assert **cả hai điều**: business effect rollback và failure record vẫn còn. Nếu ghi `FAILED` trong **cùng transaction bị rollback**, status này cũng bị mất — đó là một lỗi thiết kế audit phổ biến.

### 4.3. Crash sau commit trước terminal status

```text
start RUNNING: committed
business UPDATE: committed
          |
          X crash trước mark SUCCEEDED
          |
database: enrollment đã EXPIRED
job_runs: vẫn RUNNING
```

Không thể kết luận `FAILED` chỉ vì run ở trạng thái RUNNING lâu. Recovery cần đối chiếu dữ liệu authoritative, lease/heartbeat, job semantics và bằng chứng downstream để chuyển `UNKNOWN` rồi reconcile.

### 4.4. Status terminal update lỗi

Nếu worker commit xong nhưng `UPDATE job_runs SET status='SUCCEEDED'` fail vì database outage, **không** được bắt lỗi đó và ghi `FAILED` như thể business worker đã rollback. Trạng thái job có thể là RUNNING/UNKNOWN, còn business effect đã xảy ra.

Đây là khác biệt quan trọng giữa “thất bại **xử lý nghiệp vụ**” và “thất bại **ghi nhận kết quả**”.

## 5. Mô hình dữ liệu để quan sát trạng thái bền vững

### 5.1. PostgreSQL migration ví dụ

```sql
CREATE TABLE enrollments (
    id           UUID PRIMARY KEY,
    learner_sub  VARCHAR(160) NOT NULL,
    course_id    VARCHAR(120) NOT NULL,
    status       VARCHAR(30) NOT NULL
                    CHECK (status IN ('ACTIVE','EXPIRED')),
    expires_at   TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ
);

CREATE INDEX ix_enrollments_expiry_due
    ON enrollments(expires_at, id)
    WHERE status = 'ACTIVE';

CREATE TABLE job_runs (
    run_id          UUID PRIMARY KEY,
    job_name        VARCHAR(120) NOT NULL,
    trigger_source  VARCHAR(50) NOT NULL,
    status          VARCHAR(20) NOT NULL
                      CHECK (status IN (
                        'RUNNING','SUCCEEDED','FAILED','UNKNOWN')),
    cutoff_time     TIMESTAMPTZ NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL
                      DEFAULT CURRENT_TIMESTAMP,
    finished_at     TIMESTAMPTZ,
    processed_count INTEGER NOT NULL DEFAULT 0
                      CHECK (processed_count >= 0),
    error_code      VARCHAR(80),
    attempt         INTEGER NOT NULL DEFAULT 1
                      CHECK (attempt >= 1),
    correlation_id  VARCHAR(160) NOT NULL
);

CREATE INDEX ix_job_runs_recent
    ON job_runs(job_name, started_at DESC);

CREATE INDEX ix_job_runs_incomplete
    ON job_runs(job_name, started_at)
    WHERE status IN ('RUNNING','UNKNOWN');
```

Đây là schema giảng dạy. Production có thể thêm `next_retry_at`, `leased_until`, `worker_id`, `heartbeat_at`, `error_category`, `input_hash`, aggregate key, execution parameters hoặc correlation metadata khác.

### 5.2. Không lưu exception raw vào trạng thái

Một `error_code` ổn định như `BUSINESS_RULE`, `DEPENDENCY_TIMEOUT`, `DATABASE_UNKNOWN`, `CANCELLED` hữu ích cho dashboard hơn là nguyên văn exception message. Message có thể chứa SQL parameter, endpoint với secret, PII hoặc token.

Stacktrace chi tiết (đã redact) nằm trong log/access-controlled telemetry theo retention policy, **không phải một field tự do trong DB được trả về cho mọi caller**.

### 5.3. Timestamp không nên bị hiểu sai

- `started_at`: khi start record commit, theo clock database nếu dùng `CURRENT_TIMESTAMP`.
- `cutoff_time`: thời điểm dữ liệu nghiệp vụ được đánh giá, nên được truyền cố định vào run.
- `finished_at`: khi terminal status được ghi.
- `duration`: chênh lệch giữa các mốc có ý nghĩa; nếu cần chính xác thời gian thực thi, dùng monotonic timer trong process và/hoặc Micrometer timer.
- `heartbeat_at`: dấu hiệu liveness, không bảo đảm transaction đã commit.
- `next_scheduled_at`: dự kiến scheduler kích hoạt, không phải started_at.

Không dùng đồng hồ JVM bị chỉnh (wall-clock) để tính duration nhạy với clock jumps; `System.nanoTime` hoặc metrics Timer phù hợp hơn. Nếu so DB timestamp và Java `Instant.now`, cần tính đến clock skew/timezone.

## 6. Spring scheduler chỉ là điểm kích hoạt

### 6.1. @Scheduled dạng cron

Trong ứng dụng Spring Boot Servlet, có thể cấu hình:

```java
import java.time.Clock;
import java.util.UUID;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "jobs.enrollment-expiry",
    name = "enabled",
    havingValue = "true")
public class EnrollmentExpirySchedule {

    private final EnrollmentExpiryJobRunner runner;
    private final Clock clock;

    public EnrollmentExpirySchedule(
            EnrollmentExpiryJobRunner runner,
            Clock clock) {
        this.runner = runner;
        this.clock = clock;
    }

    @Scheduled(
        cron = "${jobs.enrollment-expiry.cron:0 */5 * * * *}",
        zone = "UTC")
    public void tick() {
        runner.runOnce(
            UUID.randomUUID(), clock.instant(), "CRON");
    }
}
```

Để annotation được quét, app phải bật scheduling (ví dụ `@EnableScheduling`) trong cấu hình phù hợp. Đồng hồ `Clock` có thể là bean:

```java
@Configuration
class JobClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Nếu ứng dụng đã có `Clock` bean, không tạo bean trùng tùy tiện.

### 6.2. Test không nên đợi đến cron thật

Trong integration test, **tắt duy nhất scheduler trigger**, không mock/thay thế runner hay worker:

```java
@SpringBootTest(properties = {
    "jobs.enrollment-expiry.enabled=false"
})
class EnrollmentExpiryJobIT {
    // Gọi runner.runOnce(...) chủ động với runId/cutoff cố định.
}
```

Cách này cho phép kiểm thật transaction, database và trạng thái nhưng không phụ thuộc việc thời điểm test có trúng phút thứ 5 hay không. Nó không chứng minh scheduler cron được kích hoạt đúng; thêm một bài scheduler configuration/trigger integration riêng nếu đó là mục tiêu.

### 6.3. Cron, fixedRate và fixedDelay không tương đương

| Cơ chế | Ý nghĩa khái quát | Rủi ro |
| --- | --- | --- |
| `@Scheduled(cron=...)` | Chạy theo lịch giờ/ngày, theo timezone/config | Missed fire khi app down; DST/timezone |
| `fixedDelay` | Khoảng chờ sau khi lần thực thi trước kết thúc | Không phải thời điểm lịch tuyệt đối |
| `fixedRate` | Nhắm tới khoảng cách đều theo mốc bắt đầu | Có thể dồn/overlap tùy scheduler/executor |
| Spring scheduler trong mỗi replica | Mỗi instance có lịch của chính nó | N pod có thể chạy N lần |
| Quartz persistent job store | Lưu trigger/job metadata theo cấu hình | Misfire/locking/cluster config phức tạp hơn |
| Kubernetes CronJob | Controller tạo K8s Jobs/Pods theo lịch | Job Pods có thể trùng hoặc bị thiếu theo policy |

Spring cron thường dùng **sáu trường** (giây, phút, giờ, ngày trong tháng, tháng, thứ), khác với cron năm trường ở một số công cụ khác. `zone="UTC"` làm rõ interpretation của lịch; không tự giải quyết việc một job cần run-once trên nhiều pod.

### 6.4. @Async có thể làm báo success quá sớm

Sai nếu status được đánh dấu khi một future mới được tạo:

```java
@Async
public CompletableFuture<Void> processLater() {
    return CompletableFuture.runAsync(this::doBusinessWork);
}

public void tick() {
    markStarted();
    processLater(); // Không await completion.
    markSucceeded(); // Có thể đánh dấu trước khi work thực sự xong.
}
```

Ngoài việc tạo một executor không kiểm soát bằng `runAsync`, ví dụ còn cho thấy **completion của lời gọi** khác completion của tác vụ.

Nếu chọn async execution, status SUCCEEDED phải dựa vào **completion signal sau khi side effect commit**; exception phải đi qua future/error handler đúng, không bị bỏ qua. `@Async` gọi nội bộ cùng bean có thể bị AOP self-invocation bypass. Với `void @Async`, exception có thể đi vào `AsyncUncaughtExceptionHandler` chứ không ném về scheduler caller.

## 7. JobRunStore: ghi start và kết quả trong transaction riêng

### 7.1. Nguyên tắc

**JobRunStore** là Spring bean riêng để các method `@Transactional(REQUIRES_NEW)` được gọi qua Spring proxy, không phải self-invocation trong cùng class.

- `start` commit một dòng RUNNING trước khi worker thực hiện thay đổi nghiệp vụ.
- `succeeded` chạy sau khi worker business transaction đã commit.
- `markUnsuccessful` ghi FAILED hoặc UNKNOWN sau khi xử lý lỗi, không phụ thuộc vào transaction business đã rollback.
- Mỗi update terminal chỉ áp dụng khi row còn ở RUNNING.
- Một lỗi DB trong terminal update phải được báo ra và reconciler sẽ phát hiện run chưa kết thúc.

### 7.2. Triển khai minh họa

```java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class JobRunStore {

    private final JdbcTemplate jdbc;

    public JobRunStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void start(
            UUID runId, String jobName,
            String trigger, Instant cutoff) {

        jdbc.update("""
            INSERT INTO job_runs(
                run_id, job_name, trigger_source,
                status, cutoff_time, correlation_id)
            VALUES (?, ?, ?, 'RUNNING', ?, ?)
            """,
            runId, jobName, trigger,
            Timestamp.from(cutoff),
            "job-" + runId);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void succeeded(UUID runId, int processedCount) {
        int updated = jdbc.update("""
            UPDATE job_runs
            SET status = 'SUCCEEDED',
                finished_at = CURRENT_TIMESTAMP,
                processed_count = ?,
                error_code = NULL
            WHERE run_id = ?
              AND status = 'RUNNING'
            """, processedCount, runId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Cannot mark job run as SUCCEEDED");
        }
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markUnsuccessful(
            UUID runId, String status, String errorCode) {

        if (!"FAILED".equals(status)
                && !"UNKNOWN".equals(status)) {
            throw new IllegalArgumentException(
                "Unsupported terminal status");
        }

        // errorCode là mã đã whitelist, không là raw exception.
        int updated = jdbc.update("""
            UPDATE job_runs
            SET status = ?,
                finished_at = CURRENT_TIMESTAMP,
                error_code = ?
            WHERE run_id = ?
              AND status = 'RUNNING'
            """,
            status, errorCode, runId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Cannot update job outcome");
        }
    }
}
```

**Vì sao sử dụng REQUIRES_NEW?** Để start/failure audit transaction **không bị rollback cùng business transaction**. Ví dụ có giả định runner không mở transaction bao quanh toàn bộ quy trình; khi caller đã có transaction, `REQUIRES_NEW` tạm dừng transaction đó theo manager/resource phù hợp.

**Giới hạn:** Mã này chưa xử lý nhiều attempts, heartbeat/lease, run collision, retention hoặc multi-tenant authorization. Phần `markUnsuccessful` chỉ nhận status trong tập cho phép và error code nên được chuẩn hóa ở application, không nhận trực tiếp từ request công khai.

### 7.3. Vì sao status FAILED không luôn chính xác?

Nếu một lỗi nghiệp vụ có kiểm soát được ném **trong worker transaction trước commit**, worker rollback và runner có thể ghi `FAILED`.

Nhưng nếu mất kết nối đúng lúc database commit đang diễn ra, kết quả transaction có thể không chắc chắn. Nếu worker method ném exception trong tình huống này, **không mặc nhiên kết luận business chưa commit**. Ghi `UNKNOWN` rồi đối chiếu dữ liệu authoritative là phương án an toàn hơn.

### 7.4. Failure record cũng có thể thất bại

Giả sử worker rollback nhưng database vẫn unavailable nên `markUnsuccessful` fail. Job vẫn có thể ở RUNNING. Do đó:

- Giữ/surface exception gốc, đồng thời log/metric lỗi ghi status.
- Dùng reconciler phát hiện RUNNING quá hạn, không dựa vào status đúng ngay lập tức trong mọi outage.
- Không retry vô hạn status update trong scheduler thread không có deadline.
- Không chuyển SUCCEEDED thành FAILED chỉ vì cập nhật metric hoặc HTTP response sau đó gặp lỗi.

## 8. Worker transaction: xử lý nghiệp vụ thật và failpoint xác định

### 8.1. Một worker xử lý các enrollment quá hạn

Điều kiện nghiệp vụ:

- Chỉ `ACTIVE` mới chuyển thành `EXPIRED`.
- `expires_at <= cutoff` với cutoff được đóng băng cho một run.
- `EXPIRED` sẵn có không được cập nhật lại.
- Một run có `processed_count = 0` vẫn thành công nếu không có row cần xử lý.
- Lỗi sau UPDATE nhưng **trước commit** phải rollback tất cả thay đổi của transaction worker.

### 8.2. Failpoint interface

```java
public interface JobFailureProbe {
    void afterExpiryUpdate();
}

@Component
class NoopJobFailureProbe implements JobFailureProbe {
    @Override
    public void afterExpiryUpdate() {
        // Không làm gì trong production.
    }
}

// Mã lỗi thuộc nhóm biết chắc được ném trước commit.
public class KnownJobFailure extends RuntimeException {
    public KnownJobFailure(String message) {
        super(message);
    }
}
```

`JobFailureProbe` là seam **có thể kiểm soát trong test**. Nó không phải cách giả lập mọi sự cố; nó cho phép test chính xác “UPDATE đã chạy nhưng worker transaction chưa commit”.

### 8.3. Worker transaction thật

```java
import java.sql.Timestamp;
import java.time.Instant;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentExpiryWorker {

    private final JdbcTemplate jdbc;
    private final JobFailureProbe probe;

    public EnrollmentExpiryWorker(
            JdbcTemplate jdbc, JobFailureProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public int expireBefore(Instant cutoff) {
        int changed = jdbc.update("""
            UPDATE enrollments
            SET status = 'EXPIRED',
                processed_at = CURRENT_TIMESTAMP
            WHERE status = 'ACTIVE'
              AND expires_at <= ?
            """, Timestamp.from(cutoff));

        // Test có thể ném KnownJobFailure ở đây.
        // Khi exception xảy ra trước commit,
        // Spring transaction interceptor rollback.
        probe.afterExpiryUpdate();

        return changed;
    }
}
```

Đây là implementation minh họa Spring JDBC. SQL `UPDATE ... WHERE status='ACTIVE'` giúp xử lý lại cùng cutoff mà không tăng số processed một cách giả tạo. Nếu domain cần ghi **một event EnrollmentExpired cho mỗi row**, cần thiết kế thêm transactional outbox với row IDs/versions được lấy bền vững; không chỉ UPDATE rồi publish Kafka trực tiếp.

### 8.4. Không tự gọi method @Transactional cùng bean

Ví dụ tự gọi:

```java
public void run() {
    this.expireBefore(Instant.now()); // Self-invocation.
}

@Transactional
public void expireBefore(Instant cutoff) {
    // ...
}
```

có thể bypass Spring AOP proxy trong mô hình proxy-based transaction. Tách runner và worker ra hai Spring beans như trên giúp invocation qua bean/proxy đúng. Với một số loại transaction khác hoặc AspectJ weaving, cơ chế có thể khác; integration test phải chứng minh transaction commit/rollback thực, không chỉ nhìn annotation.

## 9. Orchestrator: chỉ ghi SUCCEEDED sau business commit

### 9.1. Vì sao tách try/catch theo ranh giới?

Sai:

```java
try {
    worker.expireBefore(cutoff);
    runs.succeeded(runId, processed);
} catch (Exception error) {
    runs.markUnsuccessful(runId, "FAILED", "ANY_ERROR");
}
```

Nếu worker **đã commit**, nhưng `runs.succeeded` lỗi, catch trên sẽ ghi FAILED, tạo trạng thái sai. Cần phân biệt **lỗi worker** và **lỗi ghi terminal status**.

### 9.2. Runner minh họa

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;

public record JobRunResult(
        UUID runId, String status, int processedCount) {}

@Service
public class EnrollmentExpiryJobRunner {

    private static final String JOB_NAME = "enrollment-expiry";

    private final JobRunStore runs;
    private final EnrollmentExpiryWorker worker;

    public EnrollmentExpiryJobRunner(
            JobRunStore runs,
            EnrollmentExpiryWorker worker) {
        this.runs = runs;
        this.worker = worker;
    }

    // Không @Transactional ở runner. Mỗi boundary dùng
    // Spring bean/transaction của riêng mình.
    public JobRunResult runOnce(
            UUID runId, Instant cutoff, String trigger) {

        runs.start(runId, JOB_NAME, trigger, cutoff);

        final int changed;
        try {
            // Trở về sau khi worker @Transactional đã commit.
            changed = worker.expireBefore(cutoff);
        } catch (KnownJobFailure knownRollback) {
            // Failpoint/business exception ném trước commit:
            // transaction worker đã rollback.
            recordSafely(
                runId, "FAILED", "KNOWN_ROLLBACK", knownRollback);
            throw knownRollback;
        } catch (RuntimeException unknownOutcome) {
            // Commit/network outcome có thể chưa chắc chắn:
            // không mặc định ghi FAILED.
            recordSafely(
                runId, "UNKNOWN", "PROCESSING_UNKNOWN", unknownOutcome);
            throw unknownOutcome;
        }

        // Chỉ thực hiện khi business work đã commit.
        // Nếu update terminal này fail, KHÔNG ghi FAILED.
        // Reconciler cần tìm RUNNING quá lâu.
        runs.succeeded(runId, changed);

        return new JobRunResult(
                runId, "SUCCEEDED", changed);
    }

    private void recordSafely(
            UUID runId, String state, String errorCode,
            RuntimeException original) {
        try {
            runs.markUnsuccessful(runId, state, errorCode);
        } catch (RuntimeException auditFailure) {
            original.addSuppressed(auditFailure);
            // Production cần logger/metric alert riêng,
            // tránh lộ dữ liệu nhạy cảm trong logs.
        }
    }
}
```

**Nguyên tắc cốt lõi:**

- `runs.start` ở trước worker và commit riêng.
- Worker thay đổi enrollment trong transaction của nó.
- Sau khi worker return qua proxy thành công, business commit đã hoàn tất theo semantics thông thường.
- `runs.succeeded` commit một terminal status riêng.
- `KnownJobFailure` là lỗi đã biết được ném **trước worker commit** nên có thể ghi FAILED.
- Các RuntimeException khác được phân loại thận trọng thành UNKNOWN; cần recovery.
- Nếu terminal status update fail sau business commit, run có thể còn RUNNING và cần reconciliation. Không ghi thất bại giả.

**Giới hạn:** Việc phân loại `KnownJobFailure` là cách dạy về failpoint có thể kiểm chứng. Hệ thống production cần error taxonomy cụ thể (business validation, infrastructure/commit ambiguous, cancellation, timeout) và contract rollback cho từng loại exception. Một generic RuntimeException không tự chứng minh transaction chưa commit.

### 9.3. Exception được bắt trong worker nhưng không ném lại

Một code path có thể làm:

```java
try {
    callProvider();
} catch (Exception error) {
    log.warn("Provider failed");
}
return processedCount;
```

Runner sẽ thấy worker “thành công” và có thể ghi SUCCEEDED, dù provider action thất bại. Nếu job cho phép partial success, phải định nghĩa status/báo cáo riêng (`PARTIAL`) cùng counters và retry policy. Nếu không, exception phải được propagate hoặc được chuyển thành kết quả có cấu trúc mà runner hiểu.

Không nuốt exception chỉ để scheduler không in lỗi.

## 10. Integration test: JUnit + Spring Boot + PostgreSQL Testcontainers

### 10.1. Điều kiện để bài test có ý nghĩa

Ví dụ này giả định project có:

- Spring Boot 3.1+, Java 17+, Spring JDBC và transaction manager.
- Flyway/Liquibase chạy migration như mục 5.
- `JobRunStore`, `EnrollmentExpiryWorker`, `EnrollmentExpiryJobRunner` là Spring beans thật.
- `JobFailureProbe` production và `KnownJobFailure` như trên.
- Một bean `Clock` nếu scheduler cần chạy trong production.
- PostgreSQL Testcontainers (không H2 thay PostgreSQL nếu mục tiêu là transaction/SQL thực).
- Scheduler bị tắt trong class test để tránh một lần cron thật chạy xen vào fixtures.

Không chạy toàn bộ Spring server HTTP nếu chỉ cần job service/DB boundary; `@SpringBootTest(webEnvironment=NONE)` vẫn tạo Spring TestContext và connection tới PostgreSQL thật.

### 10.2. Dependency tham khảo

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Nếu dùng version Flyway mới cần module PostgreSQL riêng, khai báo đúng theo BOM/build hiện có. Đây là danh sách tham khảo, không yêu cầu chạy Gradle trong bước biên soạn bài học.

### 10.3. Failpoint chỉ bật trong Spring test context

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

public class ControllableJobFailureProbe
        implements JobFailureProbe {

    private final AtomicBoolean failNext =
            new AtomicBoolean(false);

    void failNextRun() {
        failNext.set(true);
    }

    void reset() {
        failNext.set(false);
    }

    @Override
    public void afterExpiryUpdate() {
        if (failNext.compareAndSet(true, false)) {
            throw new KnownJobFailure(
                "Injected failure before business commit");
        }
    }
}

@TestConfiguration(proxyBeanMethods = false)
class JobFailureProbeTestConfig {

    @Bean
    @Primary
    ControllableJobFailureProbe testJobFailureProbe() {
        return new ControllableJobFailureProbe();
    }
}
```

Test-only bean có `@Primary` để Spring chọn nó thay vì production `NoopJobFailureProbe`. Không đặt behavior tiêm lỗi này vào production profile. `AtomicBoolean` trong ví dụ phù hợp **test chạy tuần tự trong một context**; với JUnit parallel, dùng failpoint theo `runId`/test key hoặc context cô lập để không cướp failure của test khác.

### 10.4. Test class với ba tình huống quan trọng

```java
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@Import(JobFailureProbeTestConfig.class)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = "jobs.enrollment-expiry.enabled=false")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentExpiryJobIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired EnrollmentExpiryJobRunner runner;
    @Autowired JdbcTemplate jdbc;
    @Autowired ControllableJobFailureProbe probe;

    // Cutoff cố định, không phụ thuộc giờ CI.
    static final Instant CUTOFF =
        Instant.parse("2026-12-12T00:00:00Z");

    private final List<UUID> ownedEnrollmentIds =
        new ArrayList<>();
    private final List<UUID> ownedRunIds =
        new ArrayList<>();

    @BeforeEach
    void resetProbe() {
        probe.reset();
    }

    @AfterEach
    void cleanupOwnedRows() {
        probe.reset();
        // Nếu schema thật có outbox/FK, cleanup các row
        // test sở hữu theo thứ tự dependency phù hợp.
        for (UUID runId : ownedRunIds) {
            jdbc.update(
                "DELETE FROM job_runs WHERE run_id = ?", runId);
        }
        for (UUID enrollmentId : ownedEnrollmentIds) {
            jdbc.update(
                "DELETE FROM enrollments WHERE id = ?",
                enrollmentId);
        }
    }

    private UUID insertEnrollment(
            String state, Instant expiresAt) {
        UUID id = UUID.randomUUID();
        ownedEnrollmentIds.add(id);

        jdbc.update("""
            INSERT INTO enrollments(
                id, learner_sub, course_id, status, expires_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            id,
            "learner-it-" + id,
            "course-it-" + id,
            state,
            Timestamp.from(expiresAt));
        return id;
    }

    private UUID newRunId() {
        UUID id = UUID.randomUUID();
        ownedRunIds.add(id);
        return id;
    }

    private String enrollmentState(UUID id) {
        return jdbc.queryForObject("""
            SELECT status FROM enrollments WHERE id = ?
            """, String.class, id);
    }

    private Map<String, Object> runRow(UUID runId) {
        return jdbc.queryForMap("""
            SELECT status, started_at, finished_at,
                   processed_count, error_code
            FROM job_runs
            WHERE run_id = ?
            """, runId);
    }

    @Test
    void successRecordsStartAndTerminalAfterBusinessCommit() {
        UUID overdueA = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));
        UUID overdueB = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofMinutes(1)));
        UUID future = insertEnrollment(
            "ACTIVE", CUTOFF.plus(Duration.ofDays(1)));
        UUID alreadyExpired = insertEnrollment(
            "EXPIRED", CUTOFF.minus(Duration.ofDays(2)));
        UUID runId = newRunId();

        JobRunResult result = runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST");

        assertThat(result.status()).isEqualTo("SUCCEEDED");
        assertThat(result.processedCount()).isEqualTo(2);

        Map<String, Object> state = runRow(runId);
        assertThat(state.get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(state.get("started_at")).isNotNull();
        assertThat(state.get("finished_at")).isNotNull();
        assertThat(((Number) state.get("processed_count"))
                    .intValue())
            .isEqualTo(2);
        assertThat(state.get("error_code")).isNull();

        assertThat(enrollmentState(overdueA))
            .isEqualTo("EXPIRED");
        assertThat(enrollmentState(overdueB))
            .isEqualTo("EXPIRED");
        assertThat(enrollmentState(future))
            .isEqualTo("ACTIVE");
        assertThat(enrollmentState(alreadyExpired))
            .isEqualTo("EXPIRED");
    }

    @Test
    void zeroRowsIsSuccessfulNotFailed() {
        UUID future = insertEnrollment(
            "ACTIVE", CUTOFF.plus(Duration.ofDays(1)));
        UUID runId = newRunId();

        JobRunResult result = runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST");

        assertThat(result.status())
            .isEqualTo("SUCCEEDED");
        assertThat(result.processedCount()).isZero();
        assertThat(runRow(runId).get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(enrollmentState(future))
            .isEqualTo("ACTIVE");
    }

    @Test
    void failureBeforeCommitRollsBackWorkButPersistsFailedRun() {
        UUID overdue = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));
        UUID runId = newRunId();

        // Chỉ fail đúng một invocation trong transaction worker.
        probe.failNextRun();

        assertThatThrownBy(() -> runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST"))
            .isInstanceOf(KnownJobFailure.class);

        // Business transaction đã rollback.
        assertThat(enrollmentState(overdue))
            .isEqualTo("ACTIVE");

        // JobRunStore đã ghi status trong transaction riêng.
        Map<String, Object> state = runRow(runId);
        assertThat(state.get("status"))
            .isEqualTo("FAILED");
        assertThat(state.get("started_at")).isNotNull();
        assertThat(state.get("finished_at")).isNotNull();
        assertThat(state.get("error_code"))
            .isEqualTo("KNOWN_ROLLBACK");
        assertThat(((Number) state.get("processed_count"))
                    .intValue())
            .isZero();
    }

    @Test
    void secondRunDoesNotCountExpiredRowsAgain() {
        UUID overdue = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));

        UUID firstRun = newRunId();
        UUID secondRun = newRunId();

        JobRunResult first = runner.runOnce(
            firstRun, CUTOFF, "MANUAL_TEST");
        JobRunResult second = runner.runOnce(
            secondRun, CUTOFF, "MANUAL_TEST");

        assertThat(first.processedCount()).isEqualTo(1);
        assertThat(second.processedCount()).isZero();
        assertThat(second.status()).isEqualTo("SUCCEEDED");
        assertThat(enrollmentState(overdue))
            .isEqualTo("EXPIRED");
        assertThat(runRow(firstRun).get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(runRow(secondRun).get("status"))
            .isEqualTo("SUCCEEDED");
    }
}
```

### 10.5. Vì sao đây là integration test?

- PostgreSQL thực chạy trong Testcontainers, không mock `JdbcTemplate`.
- `@Transactional` worker và `REQUIRES_NEW` của JobRunStore chạy qua Spring proxies thật.
- Lỗi được ném **sau SQL UPDATE nhưng trước transaction commit** để test rollback xác định.
- Assertions query database **sau khi runner đã hoàn tất/throw**, không chỉ so object trong memory.
- Success cần cả business state và job_runs terminal record.
- Failure cần business rollback và status FAILED **vẫn tồn tại**.
- 0 phần tử cần xử lý cũng là một kết quả thành công.
- Run thứ hai chứng minh rule UPDATE không nhân đôi các thay đổi đã thực hiện.

**Những điều chưa được chứng minh:** Cron thật đã bắn đúng giờ, nhiều pod cùng chạy, crash giữa business commit và status update, Kafka/outbox publish hoặc external provider. Chúng có các test riêng ở phần tiếp.

### 10.6. Transaction và test cleanup

Test method **không** có `@Transactional`. Dữ liệu fixture được JDBC commit trước invocation, và runner commit/rollback qua các transactions riêng. Nếu thêm `@Transactional` vào JUnit method, transaction test thread có thể làm fixture chưa commit hoặc làm `REQUIRES_NEW`/worker behavior khó suy luận.

Trong code, test cleanup xóa rows thuộc chính run/enrollment IDs được tạo. Nếu ứng dụng có outbox/projection với FK, phải xóa các rows test sở hữu theo dependency order hoặc tạo schema/namespace cô lập. Không `TRUNCATE CASCADE` cơ sở dữ liệu dùng chung giữa CI runners.

`@DirtiesContext(AFTER_CLASS)` giúp giảm nguy cơ cached Spring context giữ DataSource trỏ vào container đã được Testcontainers dừng; đánh đổi thời gian startup.

## 11. Quan sát trạng thái RUNNING thật khi job đang xử lý

### 11.1. Bài test chỉ nhìn sau hoàn tất chưa chứng minh trạng thái trung gian

Test mục 10 query sau khi runner kết thúc, có thể xác nhận thời điểm start/end trong DB. Nhưng muốn chứng minh **RUNNING có thể được nhìn thấy trong khi business worker chưa commit**, cần điều khiển một ranh giới giữa hai bước.

### 11.2. Dùng barrier thay sleep

Một `BlockingJobProbe` test-only có thể:

1. Dùng `CountDownLatch entered` báo worker đã đến failpoint sau UPDATE.
2. Dùng `CountDownLatch release` giữ worker transaction chưa commit.
3. Chạy `runner.runOnce` trong executor riêng.
4. Đợi `entered.await(timeout)` thành công.
5. Query bảng `job_runs` bằng connection khác; phải thấy RUNNING/start time.
6. Query `enrollments` bằng connection khác ở isolation phù hợp; chưa được thấy update chưa commit.
7. Giải phóng latch, đợi future hoàn thành; query SUCCEEDED và enrollment EXPIRED.

```java
// Phác thảo method test; cần ExecutorService/probe chuyên biệt.
Future<JobRunResult> future = executor.submit(() ->
    runner.runOnce(runId, CUTOFF, "MANUAL_TEST"));

assertThat(probe.awaitEntered(Duration.ofSeconds(5)))
    .isTrue();

// JobRunStore.start đã commit trước worker nên visible.
assertThat(runRow(runId).get("status"))
    .isEqualTo("RUNNING");

// Đảm bảo release trong finally để không treo CI.
probe.release();
JobRunResult result = future.get(10, TimeUnit.SECONDS);
assertThat(result.status()).isEqualTo("SUCCEEDED");
```

**Đừng dùng `Thread.sleep(1000)`** để đoán worker đã đến chỗ cần quan sát. Barrier/latch với deadline là bằng chứng chính xác hơn.

### 11.3. Lưu ý connection pool

Test giữ một transaction worker mở trong lúc query DB từ test thread, nên pool phải có **đủ connection**. Một test chạy trên pool size 1 có thể deadlock/chờ timeout dù application logic đúng. Đây là vấn đề fixture/environment setup, không phải bằng chứng tính năng sai.

### 11.4. Long-running job và heartbeat

Với job chạy hàng giờ, một record RUNNING mà `started_at` đã lâu chưa đủ để biết nó đang chạy hay đã chết. Có thể thêm:

```sql
ALTER TABLE job_runs
    ADD COLUMN heartbeat_at TIMESTAMPTZ,
    ADD COLUMN leased_until TIMESTAMPTZ,
    ADD COLUMN worker_id VARCHAR(120);
```

Một worker có thể cập nhật heartbeat trong transaction ngắn riêng theo chính sách. Reconciler kiểm lease/heartbeat overdue để đánh dấu `UNKNOWN` rồi quyết định recovery. **Heartbeat mới nhất không chứng minh effect đã commit** và **heartbeat cũ không luôn chứng minh job thất bại**; worker có thể dừng vì GC pause, process freeze hoặc network partition.

## 12. Bốn cửa sổ lỗi quan trọng và cách kiểm

### 12.1. Trước start record commit

Failure injection: PostgreSQL không chấp nhận INSERT vào `job_runs` hoặc connection unavailable.

Kỳ vọng:

- Worker **không được gọi** nếu runner thiết kế `runs.start` là bước chặn bắt buộc.
- Không có row RUNNING nếu start insert rollback.
- Scheduler ghi metric/log “unable to start” với job name/error category.
- Hệ thống có alert nếu lỗi này lặp và các trigger kỳ vọng bị bỏ qua.

Không thể đòi query DB phản ánh được lỗi nếu chính DB đang unavailable; cần kênh observability phụ (logs/metrics/alerts).

### 12.2. Sau start, trước business commit

Đây là case failpoint ở mục 10:

- RUNNING được commit.
- Worker UPDATE được thực hiện nhưng chưa commit.
- KnownJobFailure dẫn tới rollback.
- JobRunStore.markUnsuccessful ghi FAILED trong REQUIRES_NEW.
- No business effect remains.

Nếu worker gọi HTTP provider **trước** lỗi, DB rollback không hoàn tác request bên ngoài. Cần idempotency/reconciliation/saga riêng, không cho test tuyên bố “mọi side effect đều rollback”.

### 12.3. Sau business commit, trước SUCCEEDED

Có thể tiêm lỗi test-only ngay trước `runs.succeeded` hoặc làm terminal status DB update fail. Cần phân biệt:

- Business row có thể đã được cập nhật và commit.
- Job status có thể vẫn RUNNING.
- Runner có thể throw, nhưng **không** được gắn business rollback sai.
- Recovery đối chiếu dữ liệu/operation ID để xác định SUCCEEDED/UNKNOWN.
- Retry phải idempotent để không gây duplicate.

Đây là lý do một bảng job_runs thuần không tự bảo đảm exactly-once business effect.

### 12.4. Sau SUCCEEDED, trước downstream effect

Nếu worker ghi outbox:

```text
Worker transaction:
  UPDATE enrollment -> EXPIRED
  INSERT outbox EnrollmentExpired
  COMMIT

JobRunStore:
  status SUCCEEDED
  COMMIT

Outbox relay:
  publish Kafka (có thể đang pending)

Consumer:
  update entitlement/read model (có thể đang pending)
```

`SUCCEEDED` ở đây chỉ có nghĩa **worker DB transaction và job status đã commit**. Nó **không** có nghĩa Kafka đã phát hoặc consumer đã xử lý xong. Nếu business muốn success gồm cả downstream, cần định nghĩa workflow end state khác và test với Kafka/consumer thật.

## 13. Job failure qua HTTP/Kafka phụ thuộc ngoài

Nhiều job gửi email, gọi payment provider hoặc xuất report ra object storage. Các thao tác này không nằm trong PostgreSQL transaction trừ khi có cơ chế phối hợp cụ thể.

### 13.1. Provider timeout không đồng nghĩa chưa xử lý

Ví dụ job gọi hệ thống thông báo:

```text
Job -> Notification API: POST send-email
Provider gửi email thành công
Response bị mất
Job nhận read timeout
```

Nếu retry bằng key mới, email có thể được gửi hai lần. Status có thể là UNKNOWN, không phải chắc chắn FAILED. Cần giữ provider idempotency key, lưu provider reference và reconciliation khi hỗ trợ.

### 13.2. Transactional outbox cho side effect message

Nếu job phải phát `EnrollmentExpired`:

- Cùng DB transaction cập nhật enrollment và ghi outbox record có `eventId` ổn định.
- Relay publish Kafka sau commit.
- Retry có thể gửi trùng logical event, nên consumer dùng inbox/idempotency.
- Job SUCCEEDED phản ánh DB work; đo outbox backlog/Kafka consumer lag như observability riêng.
- Nếu Kafka publish fail, event vẫn pending trong outbox chứ không xóa trạng thái business.

### 13.3. Tác vụ hoàn tất một phần

Job xử lý 1000 enrollments theo batch có thể commit 600 rows rồi thất bại. Trường hợp này **không giống** ví dụ một SQL UPDATE atomic.

Nếu thiết kế partial commits, cần:

- Per-item/per-batch checkpoint và các counters `processed`/`succeeded`/`failed`.
- Job state `PARTIAL` hoặc `FAILED` với progress metadata được định nghĩa.
- Retry chỉ phần chưa hoàn tất, idempotent đối với phần đã commit.
- Không ghi `processed_count=1000` chỉ vì đã quét 1000 rows.
- Không hiển thị SUCCEEDED chỉ vì scheduler method không ném exception khi bên trong đã nuốt lỗi một số item.

## 14. Retry, idempotency và multiple schedulers

### 14.1. RunId và retry identity

Có hai mô hình hợp lệ nhưng cần công bố:

**Mô hình A — mỗi retry là một run mới:**

```text
runId=R1 status=FAILED
runId=R2 status=SUCCEEDED
business operation key=K (giữ nguyên)
```

**Mô hình B — một run có nhiều attempts:**

```text
runId=R1
attempt 1 FAILED_RETRYABLE
attempt 2 SUCCEEDED
final run status=SUCCEEDED
```

Nếu dùng mô hình B, cần `job_attempts` riêng hoặc state/counters đủ mô tả từng attempt. Không overwrite lịch sử attempt đầu tiên rồi giả như chưa từng lỗi.

### 14.2. Nhiều Spring Boot pods cùng có @Scheduled

Nếu có ba pod đều chạy `@Scheduled(cron=...)`, mỗi pod có thể tự gọi runner. `@Scheduled` **không tự cung cấp cluster-wide singleton execution**.

Các lựa chọn:

- Distributed lock có lease/timeout an toàn (ví dụ thư viện đã được kiểm tra và backend phù hợp).
- Job table/claim bằng row lock, `FOR UPDATE SKIP LOCKED` và token ownership.
- Quartz JDBC clustered scheduler nếu phù hợp.
- Kubernetes CronJob concurrency policy (khi job chạy dưới K8s).
- Thiết kế business operation **idempotent** ngay cả nếu vẫn có overlap.

Lock chỉ giảm số lần chạy trùng trong điều kiện bình thường; network partition, lease expiry hoặc GC pause có thể khiến hai workers cùng tin mình sở hữu lock. Side effect vẫn cần idempotency/version guard.

### 14.3. Claim và lease không thay trạng thái completion

```text
TRIGGERED
  -> CLUSTER LOCK ACQUIRED
  -> RUNNING
  -> BUSINESS COMMITTED
  -> SUCCEEDED
  -> RELEASE LOCK
```

Nếu lock không lấy được, tùy contract có thể ghi `SKIPPED`/metric `lock_miss`, không ghi `FAILED`. Nếu pod chết sau business commit nhưng trước release, lease sẽ hết hạn và run khác có thể thực thi. Test nên kiểm business idempotency.

### 14.4. Idempotent SQL không đủ cho mọi side effect

`UPDATE enrollments SET status='EXPIRED' WHERE status='ACTIVE'` làm giảm duplicate update, nhưng nếu hệ thống publish Kafka message **mỗi lần quét** mà không có outbox/unique event key, vẫn có thể phát trùng. Cần business effect idempotency tại từng resource: database unique constraint, outbox event ID, Kafka consumer inbox hoặc provider idempotency.

## 15. Metrics, logs và traces: ba lớp observability bổ sung nhau

### 15.1. Metrics nên có

| Metric/measurement | Ý nghĩa | Nhãn phù hợp |
| --- | --- | --- |
| `jobs.runs.started` counter | Số run đã bắt đầu theo định nghĩa | `job_name`, `trigger_source` |
| `jobs.runs.completed` counter | Số run terminal SUCCEEDED | `job_name`, `outcome=success` |
| `jobs.runs.failed` counter | Số run FAILED theo taxonomy | `job_name`, `failure_category` |
| `jobs.runs.unknown` counter/gauge | Unknown outcomes | `job_name` |
| `jobs.run.duration` timer | Thời gian attempt/run theo định nghĩa | `job_name`, `outcome` |
| `jobs.running` gauge | Số runs RUNNING hiện tại | `job_name` |
| `jobs.last_success_age` gauge | Thời gian từ lần thành công gần nhất | `job_name` |
| `jobs.backlog.count` gauge | Số enrollment còn quá hạn cần xử lý | `job_name` |
| `jobs.backlog.oldest_age` gauge | Tuổi phần việc cũ nhất | `job_name` |
| `jobs.scheduler.missed` counter | Trigger bị lỡ theo scheduler policy | `job_name`, `reason` |

Các tên trên là **quy ước minh họa**, không phải danh sách metric Spring Boot tự sinh. Nếu dùng Micrometer, bảo đảm tính chất counter/gauge/timer và tên tag phù hợp hệ thống monitoring hiện hữu.

### 15.2. Không dùng runId làm metric tag

Sai:

```text
jobs.run.duration{job="expiry", runId="<UUID>"}
```

Mỗi lần chạy tạo một time series mới, làm tăng **cardinality** và chi phí metrics. RunId/correlationId thuộc **structured logs/traces**, còn metrics chỉ nên dùng tập nhãn cardinality thấp như job name, outcome, error category hoặc environment.

### 15.3. Micrometer Timer minh họa

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "unknown";

try {
    JobRunResult result = runner.runOnce(
        runId, cutoff, "MANUAL");
    outcome = "succeeded";

    meterRegistry.counter(
        "jobs.runs.completed",
        "job", "enrollment-expiry").increment();
} catch (KnownJobFailure failure) {
    outcome = "failed";
    meterRegistry.counter(
        "jobs.runs.failed",
        "job", "enrollment-expiry",
        "category", "known_rollback").increment();
    throw failure;
} finally {
    sample.stop(Timer.builder("jobs.run.duration")
        .tag("job", "enrollment-expiry")
        .tag("outcome", outcome)
        .register(meterRegistry));
}
```

Đoạn này minh họa instrumentation ở **một lớp wrapper riêng**; cần dependency Micrometer, registry và imports. Không đặt metric success trong `finally`, vì cuối method có thể kết thúc bằng exception. Nếu lỗi infrastructure unknown, cần phát metric `unknown`/alert riêng. Timer đo thời lượng từ đầu wrapper, không thay thế `started_at`/`finished_at` đã commit trong DB.

### 15.4. Structured log

Ví dụ log hữu ích nhưng không chứa PII:

```text
event=job_started
job=enrollment-expiry
runId=03b71b32-72b3-433f-888d-865fa4729073
trigger=CRON
cutoff=2026-12-12T00:00:00Z
correlationId=job-03b71b32-72b3-433f-888d-865fa4729073

event=job_succeeded
job=enrollment-expiry
runId=03b71b32-72b3-433f-888d-865fa4729073
processedCount=42
durationMs=728

event=job_failed
job=enrollment-expiry
runId=4de4a989-e03b-4d7e-972b-322c8c3b7c24
errorCode=KNOWN_ROLLBACK
durationMs=124
```

Không log raw authentication headers, access token, database credentials hoặc hàng loạt learner IDs. Trace/log retention và access controls cũng cần tuân thủ chính sách.

### 15.5. Trace context trong background job

Một `@Scheduled` trigger **không mặc nhiên nằm trong trace của HTTP request**. Scheduler có thể tạo root span/trace mới cho mỗi run. Nếu job được kích hoạt bởi Kafka event hoặc HTTP request, có thể truyền context được xác minh theo trust policy.

Khi dùng Micrometer Observation/OpenTelemetry:

- Tạo một span cho job run, có attributes low sensitivity như job name, runId (trong trace, không metric).
- Tạo child spans cho DB, Kafka, HTTP provider theo instrumentation.
- Nếu relay chạy lâu sau HTTP request, business correlation ID có thể giữ nguyên nhưng distributed trace relationship cần được thiết kế rõ.
- Không sao chép bừa `traceparent` cũ hoặc đưa token/PII vào baggage.
- Đừng assert outbound `traceparent` bằng inbound byte-for-byte nếu instrumentation tạo child span đúng.

## 16. Đo trạng thái đúng khi job có Kafka hoặc background queue

### 16.1. Job được enqueue không đồng nghĩa job đã bắt đầu

Nếu HTTP endpoint nhận yêu cầu chạy report:

```http
POST /reports/jobs HTTP/1.1
Content-Type: application/json

{"reportType":"monthly"}
```

Phản hồi có thể là:

```http
HTTP/1.1 202 Accepted
Location: /reports/jobs/a35d6ee1-4a90-4d90-88b5-f0d43ee7da99

{"runId":"a35d6ee1-4a90-4d90-88b5-f0d43ee7da99","status":"QUEUED"}
```

`202 Accepted` nghĩa là request được nhận để xử lý theo contract; **không** chứng minh job bắt đầu hoặc hoàn tất. Client phải poll status endpoint/nhận callback theo thiết kế. Việc API trả `200 OK` cũng không tự chứng minh background worker done nếu contract không nói vậy.

### 16.2. Khi worker lấy message từ Kafka

```text
HTTP -> enqueue Kafka message (QUEUED)
Kafka consumer -> claim job, RUNNING
Worker -> DB/side effects
Worker -> SUCCEEDED/FAILED/UNKNOWN
Consumer -> offset commit theo policy
```

Nếu consumer DB commit success nhưng crash trước Kafka offset commit, message có thể được giao lại. Cần:

- Idempotency theo business key và job run/attempt identity.
- Durable claim/lease để không khởi tạo công việc trùng vô hạn.
- Xử lý duplicate message cho run đã terminal theo policy.
- Quan sát DLT, retry và dead-letter conditions riêng.
- Không coi offset commit là bằng chứng workflow đã hoàn tất trừ khi consumer transaction/workflow cho phép kết luận đó.

### 16.3. Job xử lý đến outbox vẫn có eventual consistency

Trong job expiration:

```text
RUNNING
  -> UPDATE enrollments + INSERT outbox (commit)
  -> SUCCEEDED
  -> relay phát EnrollmentExpired sau
  -> consumer cập nhật entitlement sau nữa
```

Khi status job là SUCCEEDED, điều được xác nhận có thể chỉ là **DB transaction nội bộ**. Nếu SLO yêu cầu entitlement downstream cập nhật sau X giây, cần metric consumer lag, outbox age và integration test riêng cho eventual consistency.

## 17. Phát hiện stuck job và thiết kế reconciler

### 17.1. RUNNING quá lâu là một tín hiệu, không phải kết luận

Một query có thể tìm candidate:

```sql
SELECT run_id, job_name, started_at,
       heartbeat_at, leased_until
FROM job_runs
WHERE status = 'RUNNING'
  AND started_at < CURRENT_TIMESTAMP - INTERVAL '30 minutes';
```

Query này giả định schema đã bổ sung heartbeat/lease ở mục 11. Nó chỉ tìm **run nghi ngờ**. Reconciler không được đổi tất cả thành FAILED ngay nếu worker có thể vẫn sống hoặc business transaction đã commit.

### 17.2. Recovery theo bằng chứng

Với enrollment-expiry job:

1. Xác định run cũ và worker lease/heartbeat.
2. Kiểm tra liệu worker hiện đang giữ lease hợp lệ hay đang xử lý batch.
3. Đối chiếu enrollment states, cutoff, processed count/checkpoints, outbox rows nếu có.
4. Chuyển run sang UNKNOWN nếu outcome chưa rõ.
5. Nếu có bằng chứng đầy đủ, kết thúc SUCCEEDED hoặc FAILED; nếu không, tạo retry attempt có idempotency.
6. Ghi rõ reconciliation decision và người/hệ thống thực hiện; không xóa trạng thái cũ không dấu vết.

### 17.3. Đừng tạo một race mới ở reconciler

Nếu reconciler và worker cùng update job_runs:

- Dùng `UPDATE ... WHERE status='RUNNING' AND leased_until < now()` hoặc version/CAS theo thiết kế.
- Kiểm số row update trước khi tuyên bố đã sở hữu transition.
- Nếu worker vừa hoàn tất, reconciler không được ghi đè SUCCEEDED bằng UNKNOWN.
- Dùng fencing token/lease generation khi nhiều worker có khả năng giữ lock cũ.
- Reconcile business effects theo durable ID, không dựa duy nhất vào pod name.

## 18. Kiểm thử thời gian và tính ổn định CI

### 18.1. Có nhiều “thời gian chờ” độc lập

| Tham số | Phạm vi | Cách test |
| --- | --- | --- |
| Cron/fixedDelay | Khi nào trigger | Fake clock/scheduler test hoặc xác minh config riêng |
| Business cutoff | Enrollment nào hết hạn | `Instant` cố định trong input |
| Worker transaction timeout | Thời gian tối đa của DB work | Fault/slow query có kiểm soát |
| HTTP provider timeout | Chờ dependency ngoài | Stub với delay/connection fault |
| Lease/heartbeat timeout | Phát hiện worker mất liveness | Thao tác dữ liệu lease/Clock có kiểm soát |
| Retry backoff | Lịch attempt tiếp theo | Fake Clock, test state |
| JUnit/Awaitility deadline | Giới hạn quan sát của test | Polling bounded theo runId |
| Kafka eventual consistency | Khi message/consumer hội tụ | Poll broker/DB với correlation ID |

Đừng đổi Kafka timeout chỉ để chữa test “job chưa tới giờ cron”, hoặc đặt `Thread.sleep(60_000)` để kiểm business cutoff.

### 18.2. Awaitility cho trạng thái async

Khi job thực sự chạy async:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Map<String, Object> row = jdbc.queryForMap("""
            SELECT status, finished_at
            FROM job_runs WHERE run_id = ?
            """, runId);

        assertThat(row.get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(row.get("finished_at")).isNotNull();
    });
```

Dùng `runId` riêng và query DB authoritative. Đừng poll log string như nguồn duy nhất; log có thể buffering, sampling hoặc logging sink delay.

Nếu có async Kafka/outbox, đợi **đúng trạng thái** (Kafka record, consumer projection) ở test tương ứng; không dùng job status SUCCEEDED như proxy cho mọi downstream.

### 18.3. Test âm “không có side effect” cần có ranh giới

Một query database ngay sau khi throw có thể xác nhận transaction đã rollback nếu tất cả DB writes nằm trong cùng transaction và method đã kết thúc. Nhưng với background worker còn chạy hoặc relay bất đồng bộ, “chưa thấy effect sau 100ms” không chứng minh nó sẽ không xuất hiện.

Hãy kiểm soát scheduler/worker lifecycle, chờ completion/rollback, dùng transaction assertions, rồi mới kết luận trong phạm vi test.

### 18.4. Isolation và cleanup

- Mỗi run dùng `UUID runId`, mỗi fixture có enrollment ID và learner subject synthetic.
- Tắt cron trong class integration test, gọi runner chủ động.
- Nếu cần test scheduler thật, chạy trong context/namespace riêng, tránh can thiệp tests khác.
- Database migration tạo schema; không giả định bảng tồn tại sẵn.
- `@ServiceConnection`/`@DynamicPropertySource` đăng ký endpoints/credentials do container cung cấp, không hardcode ports.
- Cleanup row theo IDs test sở hữu và quan hệ FK; không `TRUNCATE` shared DB.
- Nếu có Kafka, topic/group/event ID cần cô lập; không xóa topic của runner khác.
- Với static `@Container` theo class, quản lý Spring context cache/lifecycle cho đúng.
- Nếu chạy parallel, không dùng chung mutable `AtomicBoolean` failpoint cho nhiều test threads; dùng per-run keyed control.
- Test phải có timeout hữu hạn và hiển thị error category đủ chẩn đoán.

## 19. Bảng chẩn đoán những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Không có dòng job_runs dù cron được khai báo | Scheduler disabled, chưa bật @EnableScheduling, trigger không tới hoặc start DB lỗi | Config, timezone, scheduler logs, start-failure metrics |
| Có RUNNING nhưng không bao giờ xong | Worker crash, deadlock, status update fail hoặc mất lease | Heartbeat/lease, DB transaction, error metrics |
| Job SUCCEEDED nhưng enrollment vẫn ACTIVE | Worker xử lý sai cutoff/WHERE hoặc mark success quá sớm | Fixed-cutoff fixture, query DB sau commit |
| Job FAILED nhưng enrollment đã EXPIRED | Lỗi terminal status sau business commit bị phân loại sai | Tách try/catch worker và status update |
| Business rollback làm mất cả FAILED audit | Ghi job_runs trong cùng transaction | @Transactional(REQUIRES_NEW) ở bean riêng |
| Test fail ngẫu nhiên | Đợi cron/fixedDelay bằng sleep, shared fixtures | Manual trigger, Clock, UUID, Awaitility |
| 0 rows bị báo FAILED | Đánh đồng no-op với lỗi | Success contract cho processed_count=0 |
| Test @Transactional không thấy start row | Test thread giữ tx/fixture chưa commit | Bỏ @Transactional JUnit, transaction boundaries rõ |
| Hai pods cùng xử lý một batch | Mỗi pod có @Scheduled, không có cluster coordination | Lock/claim metrics, idempotency |
| Job retry gửi email hai lần | Không có provider idempotency key | Stub/provider reconciliation test |
| DB commit nhưng job_runs vẫn RUNNING | Crash trước terminal update | Reconciler RUNNING→UNKNOWN |
| @Async method lỗi nhưng caller báo success | Không await future, exception handler bị bỏ qua | Completion signal/error handling test |
| Consumer nhận message nhưng report chưa cập nhật | Outbox/Kafka async, consumer lag | Poll downstream projection với deadline |
| Alert không thấy job thất bại | Error bị swallow/logged rồi return | Test failure injection, failure counters |
| Metrics monitoring bị quá tải | Tag chứa runId/learner ID | Low-cardinality tags |
| Status endpoint lộ stacktrace/PII | Raw exception lưu trong job_runs | Safe error code, redact log |
| RUNNING heartbeat vẫn mới nhưng task đứng | Heartbeat thread sống trong khi business stuck | Progress checkpoint, duration SLA, lease/fencing |
| Đổi trạng thái FAILED cho job đã success | Reconciler race/stale worker | Conditional UPDATE/CAS/version |

## 20. Bài tập thực hành: job xuất báo cáo tiến độ học tập

**Bối cảnh:** Hệ thống có job `LearnerProgressSnapshotJob` chạy định kỳ tổng hợp tiến độ học viên từ PostgreSQL, ghi snapshot và outbox `ProgressSnapshotReady` cho Reporting Service. Một số snapshot được xử lý theo batch và có thể gặp lỗi trong khi chạy.

### 20.1. Hợp đồng bài tập

- `job_name=learner-progress-snapshot`.
- Mỗi lần chạy có `runId` UUID, `cutoff_time`, `trigger_source`, `correlationId`.
- Khi bắt đầu: ghi `RUNNING` có `started_at`.
- Khi success: business snapshot + outbox commit, sau đó ghi `SUCCEEDED` và `finished_at`.
- Khi ném lỗi trước commit: snapshot/outbox rollback, ghi `FAILED` với error code đã chuẩn hóa.
- Khi timeout ở thời điểm commit hoặc crash sau commit trước final status: đánh dấu/khôi phục `UNKNOWN` dựa trên bằng chứng, không báo rollback giả.
- Khi không có học viên cần tổng hợp: `SUCCEEDED` với `processed_count=0`.
- Khi relay Kafka chạy sau commit: job SUCCEEDED **không** có nghĩa Reporting Service đã nhận event.
- Khi retry: không duplicate snapshot cho cùng business key/cutoff và không sinh outbox logical event mới ngoài policy.
- Khi nhiều workers chạy: có claim/lease/fencing hoặc business operation idempotency.

### 20.2. Ma trận kiểm thử

| Case | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| J01 | 1 batch hợp lệ | RUNNING xuất hiện; sau commit SUCCEEDED, count đúng |
| J02 | Không có dữ liệu đủ điều kiện | SUCCEEDED, count 0, không giả failure |
| J03 | Failpoint sau INSERT snapshot trước commit | Snapshot + outbox rollback, run FAILED |
| J04 | Crash sau worker commit trước mark success | Effect đã có; run RUNNING/UNKNOWN; reconciler không kết luận FAILED bừa |
| J05 | Không thể ghi start audit | Worker không chạy; metric start failure |
| J06 | DB hết connection khi update terminal | Không ghi FAILED giả; alert/recovery |
| J07 | Async future lỗi | Không báo SUCCEEDED trước future completion |
| J08 | Hai trigger đồng thời | Lock/claim và idempotency, không double count |
| J09 | Run retry sau fail known | Checkpoint/idempotent restart đúng |
| J10 | Outbox relay chưa chạy | Snapshot committed, outbox pending, job SUCCEEDED theo contract |
| J11 | Relay publish duplicate event | Consumer inbox chỉ tạo một downstream effect |
| J12 | Reporting consumer chậm | Job SUCCEEDED nhưng downstream lag được quan sát riêng |
| J13 | Provider storage timeout sau upload | UNKNOWN/reconcile hoặc stable idempotency key |
| J14 | Cron disabled trong test | Manual runner vẫn hoạt động |
| J15 | Reconciler race với worker success | Terminal state không bị ghi đè |
| J16 | Retry DLT của Kafka lỗi không thể recover | Job/error metrics phân biệt với consumer failure |

### 20.3. Các bước thực hiện

1. Viết migration cho `job_runs`, `progress_snapshots` và `outbox_events`.
2. Tách `Scheduler`, `Runner`, `Worker`, `JobRunStore` và `OutboxRelay` thành các beans/ranh giới rõ.
3. Dùng `@Scheduled` cho trigger production nhưng disable trigger trong JUnit integration class.
4. Dùng PostgreSQL Testcontainers và fixture học viên synthetic.
5. Tạo `runId`/`cutoff` riêng, chủ động gọi runner, đọc trạng thái RUNNING bằng barrier và trạng thái SUCCEEDED sau commit.
6. Tiêm lỗi giữa business transaction; kiểm row rollback nhưng FAILED audit vẫn còn.
7. Tiêm lỗi sau business commit; chứng minh không kết luận FAILED sai và có cơ chế UNKNOWN/reconciliation.
8. Thêm metrics counters/timer/gauge, log theo runId/correlationId không nhạy cảm.
9. Thêm Kafka Testcontainers nếu muốn chứng minh outbox relay và consumer thật.
10. Kiểm duplicate event, consumer inbox/idempotency và downstream projection khi retry.
11. Thực hành concurrent trigger với lease/fencing và idempotency keys.
12. Tạo checklist CI về isolation, deadlines, cleanup và failure category.

### 20.4. Hướng giải

```text
scheduler tick
  -> capture runId, cutoff, triggerSource, correlationId
  -> jobRuns.start() REQUIRES_NEW COMMIT
       status = RUNNING
  -> worker.process(cutoff) @Transactional
       write progress snapshots + outbox
       COMMIT or ROLLBACK
  -> if committed:
       jobRuns.succeeded() REQUIRES_NEW COMMIT
  -> if known rollback:
       jobRuns.failed() REQUIRES_NEW COMMIT
  -> if ambiguous:
       jobRuns.unknown() if possible
       reconcile by snapshot/outbox business key
  -> publish metrics/logs
  -> outbox relay (asynchronously, separate)
       Kafka ack -> mark published
  -> consumer (asynchronously, separate)
       inbox/idempotent projection + commit
```

### 20.5. Câu hỏi tự đánh giá

1. **`@Scheduled` được gọi có nghĩa run đã bắt đầu bền vững không?** Chưa; start record có thể fail hoặc scheduler có thể bỏ qua vì lock.
2. **Vì sao start audit nên commit riêng?** Để không mất lịch sử RUNNING/FAILED khi business transaction rollback.
3. **Vì sao SUCCEEDED chỉ nên ghi sau business commit?** Để tránh báo thành công cho dữ liệu chưa commit hoặc đã rollback.
4. **Worker đã commit nhưng terminal status update fail thì ghi FAILED được không?** Không; outcome của business đã có thể thành công, cần UNKNOWN/reconciliation.
5. **Processed count 0 có nhất thiết là thất bại không?** Không; nếu không có dữ liệu đủ điều kiện thì là success hợp lệ.
6. **`@WithMockUser` hoặc Mockito worker mock có chứng minh DB rollback không?** Không; cần real transaction/DB integration.
7. **Vì sao không đợi cron bằng Thread.sleep?** Tạo flaky tests; gọi runner chủ động và test scheduler riêng.
8. **`@Async` có thể khiến job thành công giả thế nào?** Caller return trước khi future hoàn tất/throw.
9. **Hai Spring Boot pods đều có @Scheduled được bảo đảm một run toàn cluster không?** Không; cần coordination/idempotency.
10. **RUNNING quá 30 phút có chắc FAILED không?** Không; worker có thể còn chạy hoặc đã commit nhưng chưa ghi terminal status.
11. **Job SUCCEEDED có nghĩa Kafka consumer cập nhật xong không?** Không khi outbox/consumer chạy async.
12. **Vì sao metrics không nên gắn runId vào tags?** Cardinality rất cao, tốn memory/cost và làm monitor kém hiệu quả.
13. **Chỗ nào cần Kafka Testcontainers?** Khi mục tiêu bao gồm broker publish, consumer offset, redelivery hoặc downstream effect.
14. **Nếu provider timeout sau request, có thể retry với key mới không?** Không an toàn nếu provider có thể đã xử lý; cần idempotency/reconciliation.
15. **Một bài test âm assert status FAILED đã đủ chưa?** Chưa; phải kiểm business rollback/side effects theo ranh giới.
16. **Tại sao cần reconciler cho UNKNOWN?** Crash/timeout có thể khiến kết quả thực tế không khớp audit status.
17. **Tại sao cần last_success_age?** Job có thể không chạy lần nào nên không có FAILED record; cảnh báo dựa vào lần thành công cuối hữu ích hơn.
18. **Tại sao job run ID không thay business idempotency key?** Một operation có thể retry qua nhiều runs/attempts nhưng vẫn là một ý định nghiệp vụ.

## 21. Checklist trước khi đưa job-observability integration test vào CI

- [ ] Tôi phân biệt trigger, run, attempt, business operation và side effect.
- [ ] `RUNNING` được ghi bền vững với `runId` và `started_at` trước worker theo contract.
- [ ] Scheduler trigger và job start được đo riêng; missed cron có monitoring độc lập.
- [ ] `SUCCEEDED` chỉ được ghi sau business transaction commit theo ranh giới được công bố.
- [ ] `FAILED` chỉ dùng khi có bằng chứng xử lý thất bại/rollback theo taxonomy.
- [ ] `UNKNOWN` được xử lý khi transaction commit outcome hoặc terminal status không chắc chắn.
- [ ] Job status không bị xem là bằng chứng Kafka consumer/HTTP provider đã hoàn tất ngoài phạm vi.
- [ ] `processed_count=0` được coi là success khi không có dữ liệu đủ điều kiện.
- [ ] `@Transactional` nằm trên Spring bean/method được gọi qua proxy thật; không self-invocation vô ý.
- [ ] Start/failure audit dùng transaction riêng khi cần survive business rollback.
- [ ] Failure status/metrics không nuốt original exception hoặc lộ raw secrets.
- [ ] Integration test dùng PostgreSQL Testcontainers và migration thật, không mock JdbcTemplate.
- [ ] Scheduler được disable trong test worker; manual invocation theo `runId`/cutoff cố định.
- [ ] Có test start record, success sau commit, rollback + FAILED audit, no-op, idempotent repeat.
- [ ] Có test RUNNING trong lúc worker đang xử lý bằng latch/barrier với deadline nếu cần.
- [ ] Có failure injection sau worker commit trước mark success để bảo vệ UNKNOWN logic.
- [ ] Reconciler không tự chuyển run stale thành FAILED khi chưa có bằng chứng.
- [ ] CAS/version/lease/fencing ngăn reconciler ghi đè terminal success.
- [ ] Nếu nhiều pods, scheduling/lock/claim strategy được test; không giả định @Scheduled cluster-wide.
- [ ] Retry attempts và logical business idempotency key được mô hình hóa riêng.
- [ ] Async job completion được await/observed thật; exception không bị swallow.
- [ ] Metric có counter, timer, gauge/backlog; tags cardinality thấp.
- [ ] Logs/traces có runId/correlationId nhưng không chứa token, learner PII hay raw exception nhạy cảm.
- [ ] Clock/cron timezone/lease/timeout/backoff và Awaitility deadline được phân biệt.
- [ ] Polling query state authoritative theo run ID, không rely vào log flush hay Thread.sleep cố định.
- [ ] DB fixtures là synthetic IDs riêng, đã commit trước worker, cleanup chỉ xóa dữ liệu test sở hữu.
- [ ] Không TRUNCATE/drop resource dùng chung giữa CI runners.
- [ ] Nếu job dùng outbox/Kafka, có test riêng với Kafka Testcontainers, event ID, consumer idempotency và downstream lag.
- [ ] Nếu dùng provider bên ngoài, timeout ambiguous có idempotency/reconciliation và sandbox contract.
- [ ] Spring context cache/Testcontainers lifecycle, port động và startup readiness được cấu hình đúng.
- [ ] Kết luận ghi rõ đã kiểm scheduler trigger, DB job state, worker transaction, Kafka hay external effect đến đâu.

## Ghi nhớ

Quan sát job đúng nghĩa là theo dõi **từng ranh giới bền vững**: scheduler kích hoạt, start record được commit, worker xử lý và commit, terminal status được ghi, rồi các side effect bất đồng bộ tiếp tục hội tụ. `RUNNING` không bảo đảm job đang sống, `FAILED` không luôn có nghĩa mọi side effect đã rollback, và `SUCCEEDED` không tự chứng minh Kafka consumer hay provider đã hoàn tất. Hãy dùng **JobRunStore với transaction riêng, worker @Transactional thật, trạng thái UNKNOWN khi kết quả mơ hồ, JUnit + PostgreSQL Testcontainers, failpoint, latch và polling có deadline**. Kết hợp metrics cardinality thấp, structured logs, correlation IDs, retry idempotent và reconciler để bộ test phản ánh tình trạng thực của job ổn định trong CI.
