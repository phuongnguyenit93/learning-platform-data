# Dọn executor, scheduler và trạng thái job sau khi kiểm tra

## Mục tiêu học tập

Một integration test tạo job xuất báo cáo, kiểm tra API trả `202 Accepted`, rồi kết thúc. Vài giây sau, worker do `@Scheduled` kích hoạt tiếp tục chạy, lấy nhầm fixture đã bị xóa, ghi lại hàng trong PostgreSQL hoặc gửi event vào broker dùng chung. Test thứ hai khi chạy một mình vẫn xanh, nhưng chạy cả suite thì ngẫu nhiên thất bại. Ở trường hợp khác, test tự gọi `executor.shutdown()` trong `@AfterEach` để “dọn sạch”, khiến các test tiếp theo dùng chung Spring ApplicationContext gặp `RejectedExecutionException`. Đây đều là lỗi **quản lý vòng đời tài nguyên của kiểm thử tích hợp**, không nhất thiết là lỗi thuật toán xử lý job.

Bài thuộc chương **Tác vụ nền và theo lịch** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi module là thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI. Bài này tập trung vào công đoạn **hoàn tất, dừng, hủy lịch, thu hồi thread và dọn trạng thái sau mỗi lần kiểm tra**.

Sau bài học, bạn có thể:

- Phân biệt vòng đời của **test method**, **Spring ApplicationContext**, **executor**, **scheduler**, **job trong database** và **consumer/worker ngoài tiến trình**.
- Xác định tài nguyên nào có thể dọn trong `@AfterEach`, tài nguyên nào phải sống đến khi context đóng, và khi nào cần một context riêng.
- Sử dụng `Future`/`ScheduledFuture`, interruption, `shutdown`, `shutdownNow` và bounded `awaitTermination` mà không tạo race hoặc che lỗi.
- Thiết kế một job processor có trạng thái bền vững, lease, retry, cancellation và idempotency để recovery được sau test/crash.
- Dùng Spring `@Scheduled`, `@Async`, `ThreadPoolTaskExecutor`, `ThreadPoolTaskScheduler` và `@PreDestroy` đúng trách nhiệm.
- Viết integration test với **JUnit 5, Spring TestContext, PostgreSQL Testcontainers, Awaitility**, đồng hồ điều khiển được và fault gate để đo rõ khi công việc đã yên ổn.
- Phát hiện thread leak, pending scheduled task, job RUNNING bị treo, duplicate side effect, late write và flaky teardown trong CI.
- Không lầm `@DirtiesContext`, rollback test transaction hoặc cleanup DB với việc hủy mọi task đã chạy.

## 1. Một test có nhiều vòng đời chồng lên nhau

Trong workflow nền, các vòng đời không trùng nhau:

| Tài nguyên | Ai sở hữu? | Có thể tồn tại sau test method? | Điều cần kiểm |
| --- | --- | --- | --- |
| JUnit test method và fixture | JUnit/test | Không nên, trừ fixture chia sẻ có kiểm soát | `@AfterEach`, ID và cleanup |
| Spring ApplicationContext | Spring TestContext cache | **Có**, được tái sử dụng ở class khác | Đừng tự đóng bean dùng chung mỗi test |
| `ThreadPoolTaskExecutor` bean | Spring context | **Có** đến khi context shutdown | Queue, tasks, lifecycle |
| `ThreadPoolTaskScheduler` bean | Spring context | **Có** và vẫn phát tick | Scheduled futures, pause/cancel |
| `@Async` task đang chạy | Executor/worker thread | **Có** nếu test không đợi | Future/terminal state, cooperative cancel |
| `@Scheduled` invocation | Scheduler thread | **Có** kể cả sau assertion cuối | Disable/trigger thủ công hoặc quiesce |
| PostgreSQL `background_jobs` row | Database | **Có** sau request commit | Per-test rows, statuses, lease, cleanup |
| Kafka record/consumer | Broker và group | **Có** theo retention/offset | Event ID/group isolation, bounded drain |
| Remote HTTP operation/file | Dịch vụ phụ thuộc | **Có** dù DB rollback | Reconcile/cleanup theo operation ID |
| JVM thread của container/client | Library/runtime | Có, quản lý bởi driver/client | Close đúng owner, tránh global cleanup |

**Mấu chốt:** “Test kết thúc” không phải “mọi tác vụ bất đồng bộ đã kết thúc”. Vì thế teardown không nên chỉ xóa một row database mà không biết worker nào còn đang giữ reference đến row đó.

### Dấu hiệu đầu tiên của một suite thiếu cleanup

- Chạy riêng test pass; chạy toàn module mới fail.
- Sau test, log tiếp tục ghi với `jobId` của fixture vừa bị dọn.
- Job từ test trước được scheduler nhặt lên trong test sau.
- Thread tên `job-worker-...` còn chạy sau context close.
- Queue tăng dần sau mỗi test, test thứ 30 bị chậm/hết tài nguyên.
- `RejectedExecutionException` xuất hiện sau một test từng gọi `shutdown()`.
- PostgreSQL test fixture đã bị rollback nhưng worker thread khác vẫn commit.
- Kafka consumer nhận message muộn và tái tạo state đã cleanup.

## 2. Luồng ví dụ: API tạo job xuất báo cáo

Bài sử dụng một **Report Export Service**:

1. Client gọi `POST /api/report-exports`.
2. Service tạo row `background_jobs` có status `READY` trong PostgreSQL và trả `202 Accepted` với `jobId`.
3. Một scheduled dispatcher chạy `runDueOnce()`, claim job có điều kiện và gửi nó cho executor.
4. Worker tạo file báo cáo hoặc ghi `job_outputs`, sau đó đánh dấu `SUCCEEDED`.
5. Nếu phụ thuộc ngoài tạm lỗi, worker đánh dấu `RETRY` với `next_run_at`.
6. Client có thể GET `/api/report-exports/{jobId}` để xem state.
7. Test cần đảm bảo job của fixture đã kết thúc/yên ổn trước cleanup.

~~~mermaid
flowchart LR
    U["Client"] --> A["POST /api/report-exports"]
    A --> D["PostgreSQL background_jobs: READY"]
    S["Scheduled dispatcher"] --> C["Claim READY/RETRY bằng tx"]
    D --> C
    C --> Q["Bounded ThreadPoolTaskExecutor"]
    Q --> W["ReportJobWorker"]
    W --> O["File/HTTP/Kafka side effect"]
    W --> F["DB: SUCCEEDED / RETRY / FAILED"]
    T["JUnit test"] --> S
    T --> X["Await terminal + drain + cleanup"]
    F --> X
~~~

**Sơ đồ có các ranh giới quan trọng:** API request và scheduled worker thường chạy trên thread/transaction khác nhau. Row READY phải được **commit trước khi dispatcher đọc**. Một `@Transactional` test method bao phủ MockMvc request có thể khiến worker không nhìn thấy row trong transaction chưa commit.

## 3. Ba kiểu cleanup phải tách riêng

### 3.1. Dọn dữ liệu fixture

Xóa `background_jobs`, `job_outputs`, audit/outbox rows, file tạm và message namespace **chỉ thuộc test hiện tại**. Chỉ làm khi không còn task có thể tạo lại dữ liệu.

### 3.2. Dọn công việc đang hoạt động

Đợi các task mà test khởi tạo hoàn tất, hoặc yêu cầu cancel/stop theo **policy cụ thể**, rồi xác minh task thực sự ngừng. Không kết luận task đã dừng chỉ vì `Future.cancel(true)` trả `true`.

### 3.3. Dọn hạ tầng/lifecycle

Spring-managed executor/scheduler, HTTP client, Kafka consumer và Testcontainers được đóng bởi **owner** ở mức context/test class/suite. Không shutdown một bean dùng chung trong `@AfterEach` nếu test khác còn dùng cùng context.

~~~mermaid
flowchart TD
    A["Test assertions hoàn tất"] --> B["Ngăn tạo thêm work cho fixture"]
    B --> C["Đợi hoặc cancel in-flight tasks"]
    C --> D{"Đã quiescent?"}
    D -->|Chưa, hết deadline| E["Fail test + giữ chẩn đoán"]
    D -->|Có| F["Xóa DB rows / file / message fixture"]
    F --> G["Reset test gates + clock + stubs"]
    G --> H["Context/containers giữ nguyên đến owner lifecycle"]
~~~

**Quiescence** là trạng thái không còn công việc của fixture đang chạy, chờ trong queue hoặc có lịch chắc chắn kích hoạt lại và sửa dữ liệu của fixture. Một row có status `SUCCEEDED` là bằng chứng nghiệp vụ quan trọng nhưng **chưa đủ** nếu task vẫn đang chạy một side effect bên ngoài sau khi ghi trạng thái.

## 4. Phân biệt Executor, Scheduler và Job State

| Thành phần | Trách nhiệm | Không chịu trách nhiệm |
| --- | --- | --- |
| `Executor`/`TaskExecutor` | Chạy công việc trên worker threads | Lưu kết quả bền vững hoặc quyết định job đã retry được |
| `TaskScheduler` | Quyết định thời điểm bắt đầu/tick | Tự bảo đảm business transaction chính xác một lần |
| `Future` | Quan sát/hủy một submission | Đảm bảo remote side effect chưa xảy ra |
| `ScheduledFuture` | Handle để cancel một lịch hẹn có thể hủy | Xóa DB job state |
| `background_jobs` row | Nguồn sự thật về workflow bền vững | Tự dừng Java thread đang chạy |
| `lease_owner`/`lease_until` | Điều phối nhiều workers không claim trùng | Ngăn stale worker tác động bên ngoài nếu không có idempotency |
| `@DirtiesContext` | Cho Spring TestContext bỏ cache context | Hủy mọi external record/operation |
| `@Transactional` test | Có thể rollback JDBC trong test thread | Rollback worker thread, HTTP server thread hay object store |
| `Testcontainers` | Cung cấp DB/broker/runtime cô lập | Thay thế cleanup logic khi context/test dùng chung container |

**Một job đã ở `FAILED` trong database không có nghĩa worker thread đã terminate** nếu code ghi status rồi tiếp tục một task dài. Ngược lại một task đã kết thúc có thể để lại row `RUNNING` nếu process crash trước update status.

## 5. State machine của một background job

Ví dụ trạng thái:

- `READY`: chờ được claim, `next_run_at` đã đến.
- `RUNNING`: có worker owner/token, lease chưa hết.
- `RETRY`: attempt thất bại retryable; chờ thời gian tiếp theo.
- `SUCCEEDED`: business effect hoàn tất và được commit.
- `FAILED`: hết attempts hoặc permanent failure, có mã lỗi/audit.
- `CANCEL_REQUESTED`: có yêu cầu dừng nếu workflow hỗ trợ cancel an toàn.
- `CANCELLED`: đã xác nhận không còn tác vụ cần thực hiện theo policy.

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: claim
    RUNNING --> SUCCEEDED: effect + state commit
    RUNNING --> RETRY: retryable failure
    RUNNING --> FAILED: permanent / budget exhausted
    RUNNING --> CANCEL_REQUESTED: cancel requested
    CANCEL_REQUESTED --> CANCELLED: worker confirms stop
    CANCEL_REQUESTED --> SUCCEEDED: already committed before cancel
    RETRY --> RUNNING: next_run_at reached
    RUNNING --> RUNNING: lease recovery / new owner
    READY --> CANCELLED: cancel before execution
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

### Bất biến để kiểm

1. Không có hai active workers cùng xử lý hiệu ứng không idempotent cho một job.
2. Chỉ worker đang sở hữu **lease token hợp lệ** được đánh dấu hoàn tất; stale worker không overwrite state.
3. `SUCCEEDED` được ghi **sau khi** business effect cần thiết đã commit hoặc provider đã xác nhận theo contract.
4. Một retry với cùng `jobId`/`operationId` không tạo duplicate effect.
5. Job `RUNNING` có lease hết hạn có đường phục hồi; không kẹt vĩnh viễn.
6. `CANCELLED` không được ghi chỉ vì đã gọi `cancel(true)` khi side effect có thể vẫn đang xảy ra.
7. Dọn fixture không được xóa một job vẫn có khả năng chạy lại.
8. Trạng thái terminal không quay lại `READY` do duplicate tick/event.
9. Job của tenant A không được đọc/cancel bởi tenant B.
10. Sau khi test kết thúc, không còn task/queued retry/tick có thể tác động đến `jobId` của test.

## 6. PostgreSQL schema cho trạng thái job có lease

Migration PostgreSQL minh họa:

~~~sql
CREATE TABLE background_jobs (
    job_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    job_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'READY','RUNNING','RETRY',
            'SUCCEEDED','FAILED',
            'CANCEL_REQUESTED','CANCELLED')),
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 3
        CHECK (max_attempts > 0),
    next_run_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(100),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

CREATE INDEX idx_background_jobs_due
    ON background_jobs(next_run_at, job_id)
    WHERE status IN ('READY','RETRY');

CREATE INDEX idx_background_jobs_expired_lease
    ON background_jobs(lease_until)
    WHERE status = 'RUNNING';

CREATE TABLE job_outputs (
    job_id UUID PRIMARY KEY
        REFERENCES background_jobs(job_id),
    content_hash CHAR(64) NOT NULL,
    storage_key VARCHAR(160),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

`job_outputs.job_id` UNIQUE/PK là một **lớp idempotency database**: nếu hai attempts ghi cùng logical output, chỉ có một output row. Với external HTTP/file/object storage, cần một idempotency key hoặc cleanup/reconciliation riêng; uniqueness SQL không tự rollback hay dedupe side effect đã diễn ra ở bên ngoài.

### Trạng thái test cleanup cần lưu

Có thể dùng một `Set<UUID> createdJobIds` riêng cho mỗi test để xác định rows cần dọn. Không dựa vào `DELETE FROM background_jobs` toàn bảng. Nếu có thêm `job_attempts`, `outbox`, audit, retry message hoặc object keys thì cleanup phải xử lý đúng phụ thuộc FK/ownership.

## 7. Claim job bằng transaction ngắn, không giữ lock khi xử lý dài

Chọn một job đã đến hạn bằng PostgreSQL row lock/`SKIP LOCKED` và chuyển sang `RUNNING` **trong cùng transaction**:

~~~sql
WITH picked AS (
    SELECT job_id
    FROM background_jobs
    WHERE (
        status IN ('READY', 'RETRY')
        AND next_run_at <= :now
    )
    OR (
        status = 'RUNNING'
        AND lease_until < :now
    )
    ORDER BY next_run_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE background_jobs AS j
SET status = 'RUNNING',
    attempt_count = j.attempt_count + 1,
    lease_owner = :workerId,
    lease_token = :newToken,
    lease_until = :leaseUntil,
    updated_at = :now
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.lease_token, j.attempt_count;
~~~

Đây là SQL PostgreSQL minh họa để chạy từ Spring JDBC với named parameters hoặc thay dấu `:param` bằng placeholder phù hợp. `SKIP LOCKED` cho phép nhiều dispatcher claim những rows khác nhau mà không chờ row lock của nhau. **Không** giữ transaction này trong suốt quá trình tạo báo cáo, upload file hoặc gọi HTTP.

### Bảo vệ attempt budget khi lease hết hạn

Query ví dụ cần thêm logic giới hạn `attempt_count < max_attempts` hoặc một nhánh đánh dấu `FAILED` cho job hết budget **trước khi claim**. Nếu không, job RUNNING có lease hết hạn sẽ bị claim mãi vô hạn. Hãy coi đây là yêu cầu triển khai bắt buộc và viết test.

Một worker crash có thể để job `RUNNING` đến khi lease hết hạn. Worker khác claim lại với **token mới**. Token cũ phải không còn được phép đánh dấu `SUCCEEDED` hoặc `FAILED` sau khi bị thay thế.

### Clock thống nhất

Trong ví dụ, `next_run_at` và `lease_until` được so sánh với `:now` do application `Clock` cung cấp. Có thể chọn database `CURRENT_TIMESTAMP` làm nguồn thời gian thay thế. **Không trộn** fake `Clock` trong Java với `NOW()` từ database rồi mong test tăng thời gian giả sẽ làm lease hết hạn đúng ý. Chọn một nguồn thời gian theo thiết kế và test nhất quán.

## 8. Worker hoàn tất state bằng lease token

Một worker sau khi thực hiện business effect cần update trạng thái có điều kiện:

~~~sql
UPDATE background_jobs
SET status = 'SUCCEEDED',
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    finished_at = :now,
    updated_at = :now
WHERE job_id = :jobId
  AND status = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_token = :leaseToken;
~~~

Assert `updatedRows == 1` để biết attempt vẫn sở hữu lease. Nếu cập nhật 0 rows, có thể job đã bị owner khác claim do lease hết hạn hoặc cancellation; worker cũ **không được** ghi terminal state đè lên state mới.

### Hai vấn đề cần tránh

- **Stale worker vẫn gây side effect:** kiểm lease token lúc update DB không thể tự hoàn tác email, file upload hoặc payment đã gửi trước đó. External effect phải idempotent bằng `jobId`/`operationId` hoặc được fence/reconcile theo provider contract.
- **Ghi business effect và trạng thái thành công tách transaction:** nếu cùng một PostgreSQL DB, nên commit `job_outputs` và `SUCCEEDED` trong một transaction, dùng token guard để chống stale attempt. Nếu external storage/HTTP, không có atomic rollback với PostgreSQL; dùng outbox/idempotency/reconciliation.

### Một repository method minh họa

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class JobCompletionRepository {
    private final JdbcTemplate jdbc;

    JobCompletionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean markSucceeded(
            UUID jobId, String workerId,
            UUID token, String sha256, Instant now) {

        // Khóa và kiểm token trước khi tạo effect trong DB.
        var current = jdbc.queryForList("""
            SELECT lease_token, status, lease_owner
            FROM background_jobs
            WHERE job_id = ?
            FOR UPDATE
            """, jobId);

        if (current.size() != 1
                || !"RUNNING".equals(current.get(0).get("status"))
                || !workerId.equals(current.get(0).get("lease_owner"))
                || !token.equals(current.get(0).get("lease_token"))) {
            return false;
        }

        jdbc.update("""
            INSERT INTO job_outputs(job_id, content_hash)
            VALUES (?, ?)
            ON CONFLICT (job_id) DO NOTHING
            """, jobId, sha256);

        int updated = jdbc.update("""
            UPDATE background_jobs
            SET status='SUCCEEDED',
                lease_owner=NULL,
                lease_token=NULL,
                lease_until=NULL,
                finished_at=?,
                updated_at=?
            WHERE job_id=?
              AND status='RUNNING'
              AND lease_owner=?
              AND lease_token=?
            """,
            java.sql.Timestamp.from(now),
            java.sql.Timestamp.from(now),
            jobId, workerId, token);

        if (updated != 1) {
            throw new IllegalStateException(
                "Lost lease during completion");
        }
        return true;
    }
}
~~~

Với PostgreSQL, `SELECT ... FOR UPDATE` và update chạy trong cùng transaction; row lock giữ đến commit, sau đó handler ghi output/state. Phần tạo bytes báo cáo hoặc gọi external service nên xảy ra **ngoài** transaction DB lâu, rồi truyền kết quả/digest vào method completion có guard. Khi output có thể đã tồn tại trước đó, `ON CONFLICT DO NOTHING` cần kèm kiểm nội dung/idempotency nếu hai attempts cho ra hashes khác nhau; không được lặng lẽ chấp nhận một output không tương thích.

## 9. Executor Spring: bounded queue và ownership

Dùng một executor rõ tên, kích thước và chính sách shutdown:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class BackgroundExecutorConfiguration {

    @Bean("reportJobExecutor")
    ThreadPoolTaskExecutor reportJobExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("report-job-worker-");

        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);
        executor.initialize();
        return executor;
    }
}
~~~

**Vì sao các lựa chọn này quan trọng:**

- `queueCapacity` có hạn giúp tránh backlog tăng mãi và JVM out-of-memory.
- `AbortPolicy` làm submission khi pool quá tải bị từ chối rõ ràng; application phải ghi nhận/release lease và retry sau. Dùng `CallerRunsPolicy` có thể khiến task chạy ngay trong dispatcher/request thread, thay đổi semantics và gây chặn.
- `ThreadNamePrefix` giúp đo và chẩn đoán thread do module sở hữu, không phải thread pool toàn JVM.
- `setWaitForTasksToCompleteOnShutdown(true)` yêu cầu graceful drain khi shutdown theo lifecycle; `awaitTerminationSeconds` giới hạn khoảng chờ. Đây không phải lời hứa mọi task sẽ dừng đúng hạn nếu task bỏ qua interruption hoặc block ở external I/O.
- Executor là Spring bean. **Spring quản lý shutdown khi context đóng**; không gọi `executor.shutdown()` từ từng test nếu context được cache.

### Nếu test cần executor riêng

Tạo executor với scope thật sự của test và `@AfterEach` có trách nhiệm shutdown, **hoặc** dùng context chuyên biệt với `@DirtiesContext(classMode=AFTER_CLASS)`. Hai lựa chọn không giống nhau: nếu executor được inject thành singleton trong Spring shared context, shutdown nó ở một test sẽ phá các test sau. Dùng dependency injection rõ owner và lifecycle.

## 10. @Async không tự bảo đảm test sẽ chờ

Một service chạy bất đồng bộ:

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ReportJobAsyncWorker {
    private final ReportJobProcessor processor;

    ReportJobAsyncWorker(ReportJobProcessor processor) {
        this.processor = processor;
    }

    @Async("reportJobExecutor")
    public CompletableFuture<Void> run(ClaimedJob claim) {
        processor.process(claim);
        return CompletableFuture.completedFuture(null);
    }
}

record ClaimedJob(
        UUID jobId, UUID leaseToken, String workerId
) {}
~~~

`ReportJobProcessor` là service của ứng dụng gồm logic tạo output, error classification và state update; `process` được gọi trên thread executor nếu `@Async` chạy qua proxy Spring và đã bật `@EnableAsync`. **Self-invocation** (`this.run(...)` bên trong cùng bean) thường bỏ qua proxy và làm code chạy synchronous, khiến test xanh giả.

### Điều phải hiểu về CompletableFuture

- Hàm `@Async` trả `CompletableFuture` có thể được người gọi dùng `get/whenComplete` để quan sát lỗi.
- `CompletableFuture.cancel(true)` **không bảo đảm interrupt underlying worker** trong mọi cách triển khai; đối với `CompletableFuture` thông thường, tham số `mayInterruptIfRunning` không nhất thiết dùng để ngắt thread. Không dùng nó làm bằng chứng job đã dừng.
- Nếu lấy `Future` trực tiếp từ `ExecutorService.submit(...)`, `cancel(true)` thường yêu cầu interrupt task đang chạy, nhưng code vẫn phải phối hợp interruption và tài nguyên bên ngoài không tự rollback.
- Nếu dùng `@Async void`, exception có thể chỉ xuất hiện qua `AsyncUncaughtExceptionHandler`; integration test khó thu thập. Với job quan trọng, lưu outcome trong DB và/hoặc trả Future để quan sát.

### Test một method @Async thực

~~~java
@Test
void asyncWorkerCompletesAndPersistsOutcome()
        throws Exception {
    ClaimedJob claim = seedCommittedReadyThenClaim();

    CompletableFuture<Void> future =
        asyncWorker.run(claim);

    future.get(10, java.util.concurrent.TimeUnit.SECONDS);

    await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(claim.jobId()))
                .isEqualTo("SUCCEEDED"));
}
~~~

`seedCommittedReadyThenClaim`, `asyncWorker` và `jobStatus` là helpers/bins cần có trong test fixture. Test phải chạy qua Spring bean proxy để `@Async` thật sự dùng executor. `future.get` chỉ xác nhận phần code async method hoàn tất; để chứng minh outcome nghiệp vụ, **query DB đã commit** hoặc external effect.

## 11. Scheduler: không để timer tự chạy phá fixture

Một scheduled tick điển hình:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.jobs.scheduler.enabled",
    havingValue = "true",
    matchIfMissing = true)
class ReportJobScheduledTrigger {
    private final ReportJobDispatcher dispatcher;

    ReportJobScheduledTrigger(ReportJobDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(
        fixedDelayString =
            "${app.jobs.scheduler.fixed-delay-ms:10000}")
    public void tick() {
        dispatcher.runDueOnce();
    }
}
~~~

Scheduler tự động có thể chạy **trước khi test gắn fault gate hoặc tạo stub HTTP**; nó cũng có thể chạy giữa hai assertions. Nếu test muốn kiểm nghiệp vụ worker một cách quyết định, cần tắt auto tick và gọi **cùng dispatcher code** bằng phương thức test:

~~~yaml
# application-integration-test.yml
app:
  jobs:
    scheduler:
      enabled: false
      fixed-delay-ms: 10000
~~~

Cấu hình trên đặt trước khi Spring context khởi động; `@ConditionalOnProperty` không tạo trigger bean khi disabled. Test vẫn gọi `dispatcher.runDueOnce()` để kiểm claim + executor + job processor + DB, không mock dispatcher.

### Không tự ý tắt scheduler production rồi tuyên bố đã test @Scheduled

Test với `enabled=false` chứng minh **business path khi được kích hoạt thủ công**, chưa chứng minh annotation `@Scheduled` thực sự trigger đúng lịch. Tạo một hoặc vài test chuyên biệt với scheduler enabled, context riêng, interval nhỏ nhưng có ranh giới deterministic và sau test dừng context đúng owner. Sự tách này giúp phần lớn CI test nhanh, còn scheduler wiring vẫn có bằng chứng.

## 12. TaskScheduler và ScheduledFuture cần được hủy đúng owner

Đối với lịch hẹn đăng ký động, giữ handle rõ:

~~~java
import java.time.Duration;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.stereotype.Component;

import jakarta.annotation.PreDestroy;

@Component
class DynamicReportTicker {
    private final TaskScheduler scheduler;
    private final ReportJobDispatcher dispatcher;
    private final AtomicReference<ScheduledFuture<?>> handle =
        new AtomicReference<>();

    DynamicReportTicker(
            TaskScheduler scheduler,
            ReportJobDispatcher dispatcher) {
        this.scheduler = scheduler;
        this.dispatcher = dispatcher;
    }

    synchronized void start() {
        if (handle.get() != null) return;

        ScheduledFuture<?> scheduled =
            scheduler.scheduleWithFixedDelay(
                dispatcher::runDueOnce,
                Duration.ofSeconds(10));

        handle.set(scheduled);
    }

    synchronized void stop() {
        ScheduledFuture<?> scheduled =
            handle.getAndSet(null);
        if (scheduled != null) {
            scheduled.cancel(false);
        }
    }

    @PreDestroy
    void close() {
        stop();
    }
}
~~~

`ScheduledFuture.cancel(false)` yêu cầu không chạy thêm lần mới theo hợp đồng hủy, nhưng **không ngắt invocation đã chạy**. Nếu muốn quiescence, phải đợi invocation đã chạy xong bằng barrier/monitor riêng. `cancel(true)` có thể yêu cầu interrupt, nhưng không làm external HTTP/DB transaction tự đảo ngược; task phải hợp tác với interrupt và có chính sách phục hồi.

**Rủi ro race:** Sau `stop()`, một tick vừa được scheduler submit có thể đang chạy hoặc dispatcher đã gửi work vào executor. Vì thế stop timer **không thay thế** drain executor và kiểm DB in-flight jobs.

### Cấu hình scheduler nếu cần một bean riêng

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class ReportSchedulerConfiguration {
    @Bean("reportTaskScheduler")
    ThreadPoolTaskScheduler reportTaskScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("report-job-clock-");
        scheduler.setRemoveOnCancelPolicy(true);
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(10);
        scheduler.initialize();
        return scheduler;
    }
}
~~~

`setRemoveOnCancelPolicy(true)` giúp các task đã cancel bị loại khỏi queue của underlying scheduled executor thay vì giữ lại đến deadline. Khi có nhiều TaskScheduler beans, `@Scheduled` cần wiring phù hợp (qualifier/scheduler attribute theo Spring version); không giả định nó sẽ dùng đúng bean nếu không cấu hình.

## 13. Shutdown, shutdownNow, awaitTermination và interrupt

Đối với một `ExecutorService` **do test tự tạo và sở hữu**:

~~~java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void closeOwnedExecutor(
        ExecutorService pool, Duration deadline) {

    pool.shutdown(); // Không nhận task mới; cho task đang có xử lý.
    boolean terminated = false;
    try {
        terminated = pool.awaitTermination(
            deadline.toMillis(), TimeUnit.MILLISECONDS);
        if (!terminated) {
            pool.shutdownNow(); // Yêu cầu interrupt, trả pending tasks.
            terminated = pool.awaitTermination(
                1, TimeUnit.SECONDS);
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw new AssertionError(
            "Interrupted while draining test executor",
            interrupted);
    }

    if (!terminated) {
        throw new AssertionError(
            "Test executor did not terminate within deadline");
    }
}
~~~

**Không dùng helper này trên Spring-managed shared `ThreadPoolTaskExecutor` ở mỗi test.** Nó áp dụng cho executor được khởi tạo trong scope test, chẳng hạn `Executors.newFixedThreadPool(...)` mà test thực sự sở hữu. Nếu Spring context được đóng, framework sẽ shutdown Spring-managed executor; test kiểm leak/termination ở đúng lifecycle.

### Phân biệt ba lệnh

| Lệnh | Ý nghĩa | Không bảo đảm |
| --- | --- | --- |
| `shutdown()` | Không nhận submission mới, cho task hiện có kết thúc theo policy | Tất cả task kết thúc tức thì |
| `shutdownNow()` | Cố gắng interrupt đang chạy, trả danh sách chưa bắt đầu | Task đang chạy thực sự dừng hoặc rollback side effect |
| `awaitTermination(timeout)` | Chờ executor terminated trong khoảng hữu hạn | Một job business có state terminal đúng nếu task bắt lỗi và bỏ qua |
| `Future.cancel(true)` | Yêu cầu hủy/interrupt theo loại Future | Operation bên ngoài chưa được thực thi |
| `Thread.interrupt()` | Đặt cờ interrupt/đánh thức một số blocking operations | Mọi API/IO sẽ dừng ngay |

### Cooperative interruption

~~~java
void generateReport() throws InterruptedException {
    for (int page = 0; page < 1000; page++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Report job cancelled");
        }
        renderPage(page);
    }
}
~~~

Nếu code bắt `InterruptedException` mà muốn dừng, hãy giữ semantics:

~~~java
try {
    blockingCallThatMayInterrupt();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Chuyển sang cancellation/retry state theo policy;
    // không tiếp tục business effect như chưa có chuyện gì.
    throw new JobInterruptedException("Job interrupted", ex);
}
~~~

`JobInterruptedException` là exception ứng dụng. Interrupt không phải phép đảm bảo “job đã bị hủy” — một payment/email/file upload có thể đã thành công ở phía ngoài. Phải reconcile theo stable `jobId`/`operationId`, không giả định rollback.
## 14. Khi executor từ chối nhận job sau khi đã claim

Một race khó phát hiện: dispatcher claim job từ PostgreSQL, chuyển trạng thái sang `RUNNING` rồi `executor.execute(...)` bị từ chối do queue đầy hoặc executor đang đóng. Nếu bỏ qua exception, job vẫn nằm ở RUNNING dù chưa có worker nào bắt đầu; nó chỉ được phục hồi khi lease hết hạn.

~~~java
import java.time.Clock;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class ReportJobDispatcher {
    private final JobClaimStore store;
    private final ReportJobProcessor processor;
    private final ThreadPoolTaskExecutor executor;
    private final Clock clock;

    ReportJobDispatcher(
            JobClaimStore store,
            ReportJobProcessor processor,
            @Qualifier("reportJobExecutor")
                ThreadPoolTaskExecutor executor,
            Clock clock) {
        this.store = store;
        this.processor = processor;
        this.executor = executor;
        this.clock = clock;
    }

    public int runDueOnce() {
        int submitted = 0;
        for (int i = 0; i < 5; i++) {
            var claim = store.claimOne(clock.instant());
            if (claim.isEmpty()) break;

            try {
                executor.execute(
                    () -> processor.process(claim.get()));
                submitted++;
            } catch (TaskRejectedException rejected) {
                store.releaseForRetry(
                    claim.get(), clock.instant(),
                    "EXECUTOR_REJECTED");
            }
        }
        return submitted;
    }
}
~~~

`JobClaimStore` là bean phải được triển khai với các method `@Transactional` ngắn, commit claim **trước khi submit** và release/retry bằng lease token guard. Nếu dùng raw `ExecutorService` thay vì Spring `TaskExecutor`, exception từ chối có thể là `RejectedExecutionException`; bắt đúng loại của interface/runtime đang sử dụng.

| Failure window | DB state có thể còn | Recovery đúng |
| --- | --- | --- |
| Trước claim commit | READY/RETRY | Claim sau |
| Claim commit rồi crash trước execute | RUNNING, lease owner | Lease expiry/reaper |
| Queue đầy từ chối execute | RUNNING chưa có task | Token-guarded release to RETRY |
| Worker throw trước state update | RUNNING | Catch/finally recovery hoặc lease expiry |
| Worker external effect OK, DB update fail | Side effect có thể đã xảy ra | Idempotency/reconciliation |
| Test shutdown shared executor giữa suite | Bean terminated, submit bị reject | Để Spring quản lý bean lifecycle |

Không catch mọi RuntimeException rồi kết luận queue đầy. Một NullPointerException trong dispatcher là lỗi lập trình và cần hiển thị nguyên nhân.

## 15. Job terminal chưa chắc executor đã yên ổn

Có ít nhất hai loại bằng chứng cần đồng thời:

1. **DB/business:** job SUCCEEDED, FAILED hay CANCELLED theo đúng contract và side effect đã commit hoặc được reconcile.
2. **Execution lifecycle:** mọi accepted submission cho fixture đã hoàn tất; không còn worker chạy, queued task hoặc tick có thể kích hoạt lại job đó.

~~~mermaid
flowchart TD
    A["Job state terminal"] --> B{"Accepted submissions đã hoàn tất?"}
    B -->|Không| W["Chưa quiescent"]
    B -->|Có| C{"Scheduler/queue còn khả năng chạy lại fixture?"}
    C -->|Có| W
    C -->|Không| D{"External side effects đã settle?"}
    D -->|Chưa| W
    D -->|Có| E["Có thể cleanup fixture"]
~~~

Một test-only probe nên theo dõi **accepted, started, completed, rejected** theo job ID. Ví dụ:

~~~java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class JobExecutionProbe {
    private final ConcurrentHashMap<UUID, AtomicInteger> accepted =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<UUID, AtomicInteger> finished =
        new ConcurrentHashMap<>();

    void accepted(UUID id) {
        accepted.computeIfAbsent(id,
            key -> new AtomicInteger()).incrementAndGet();
    }

    void finished(UUID id) {
        finished.computeIfAbsent(id,
            key -> new AtomicInteger()).incrementAndGet();
    }

    boolean noAcceptedTasksOutstanding(UUID id) {
        int submitted = accepted.getOrDefault(
            id, new AtomicInteger()).get();
        int completed = finished.getOrDefault(
            id, new AtomicInteger()).get();
        return submitted == completed;
    }

    void forget(UUID id) {
        accepted.remove(id);
        finished.remove(id);
    }
}
~~~

**Cách dùng:** Chỉ tăng accepted khi submission thực sự được executor nhận; trong `Runnable` bọc `try/finally` để tăng finished, kể cả khi processor ném exception. Nếu accepted tăng trước `execute`, phải bù lại khi bị reject. Probe đơn giản này không tự quan sát scheduled timers chưa submit; kết luận quiescence còn yêu cầu **tắt tick hoặc cancel lịch** của fixture trước teardown.

Chỉ assert `executor.getActiveCount()==0` không đủ vì có thể có task đang chờ trong queue; kiểm thêm future/accepted completion, queue backlog và không còn lịch tái kích hoạt.

## 16. Cancellation là một business workflow, không chỉ interrupt

Có ba thời điểm khác nhau:

- **Chưa chạy:** READY/RETRY được chuyển sang CANCELLED bằng DB conditional update; không nên có worker bắt đầu.
- **RUNNING, trước side effect:** chuyển CANCEL_REQUESTED, worker hợp tác kiểm trạng thái ở safe point rồi đánh dấu CANCELLED.
- **Side effect đã gửi:** cần biết kết quả thực và có thể bù trừ; interrupt thread không làm remote HTTP/file/Kafka rollback.

~~~mermaid
sequenceDiagram
    participant T as Test / Client
    participant D as Job DB
    participant W as Worker
    participant P as External API
    T->>D: CANCEL_REQUESTED
    W->>D: Read cancellation before safe step
    alt Chưa có external side effect
        W->>D: Mark CANCELLED by lease token
    else Call đã được gửi đi
        W->>P: Reconcile stable operationId
        P-->>W: Succeeded / Failed / Unknown
        W->>D: Persist actual outcome
    end
~~~

**Không** khẳng định `Future.cancel(true)` làm task bị hủy hoàn toàn. Nó có thể yêu cầu interrupt một thread, nhưng task có thể tiếp tục khi nuốt interrupt, còn HTTP provider có thể đã hoàn tất nghiệp vụ. Test phải quan sát DB state, remote fake state và attempt termination, không chỉ `future.isCancelled()`.

## 17. Clock điều khiển được: test retry/lease không sleep theo phút

Nếu business code dùng `Instant.now()` rải rác, test chỉ có thể `Thread.sleep` để đợi retry/lease. Hãy tiêm `java.time.Clock` vào repository/processor:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant start) {
        this(new AtomicReference<>(start), ZoneId.of("UTC"));
    }

    private AdjustableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    void set(Instant time) {
        current.set(time);
    }

    void advance(Duration step) {
        current.updateAndGet(time -> time.plus(step));
    }

    @Override public Instant instant() {
        return current.get();
    }

    @Override public ZoneId getZone() {
        return zone;
    }

    @Override public Clock withZone(ZoneId zone) {
        return new AdjustableClock(current, zone);
    }
}
~~~

Test một job đến hạn:

~~~java
@Test
void retryIsClaimedOnlyAfterDueTime() {
    UUID id = seedCommittedRetryJob(
        clock.instant().plus(Duration.ofMinutes(5)));

    assertThat(dispatcher.runDueOnce()).isZero();

    clock.advance(Duration.ofMinutes(5));
    assertThat(dispatcher.runDueOnce()).isEqualTo(1);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED"));
}
~~~

`seedCommittedRetryJob` là helper test, không phải API Spring. **Chọn một nguồn thời gian nhất quán:** nếu SQL claim dùng DB `NOW()` thay `Clock` được tiêm, việc advance fake clock sẽ không thay lease/due time. Hoặc dùng cả system DB clock trong test clock integration, hoặc truyền `Instant` vào query như `:now` và assert theo clock đó.

Clock cho **business deadlines** cũng không nhất thiết là clock của `@Scheduled`; để kiểm tick timing thực, tạo scheduler wiring test riêng. Khi Clock singleton dùng chung Spring context, reset ở `@BeforeEach` để không để lại thời gian nhân tạo từ test trước.

## 18. Spring integration test với PostgreSQL thật và scheduler thủ công

Một test class JUnit 5:

~~~java
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class ReportJobLifecycleIT {
    static final Instant BASE =
        Instant.parse("2026-01-01T00:00:00Z");

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration
    static class FixedTime {
        @Bean @Primary
        AdjustableClock jobTestClock() {
            return new AdjustableClock(BASE);
        }
    }

    @Autowired AdjustableClock clock;
    @Autowired JdbcTemplate jdbc;
    @Autowired ReportJobDispatcher dispatcher;
    @Autowired JobExecutionProbe probe;
    @Autowired ThreadPoolTaskExecutor reportJobExecutor;

    private final Set<UUID> jobIds = new HashSet<>();

    @BeforeEach
    void resetTestTime() {
        clock.set(BASE);
    }

    // @Test methods ở các mục sau.
}
~~~

**Điều kiện:** Project phải implement job dispatcher, processor, probe test bean, migrations PostgreSQL và bộ helper fixture. `@ServiceConnection` cần Spring Boot 3.1+ cho PostgreSQL container; dùng Testcontainers JUnit 5 và Java 17+. Không dùng H2 thay PostgreSQL khi claim logic dựa vào JSONB/`SKIP LOCKED`/transaction locking.

### Tại sao disable scheduler ở đa số tests?

`@Scheduled` có thể chạy trước khi test đăng ký stub/fault gate, gây race. Property `app.jobs.scheduler.enabled=false` phải được đọc **trước context startup**, ví dụ khi component `@ConditionalOnProperty` của mục 11 được tạo; test vẫn gọi `dispatcher.runDueOnce()` nên nghiệp vụ claim/executor/processor/DB đều là thật.

Điều này **không kiểm annotation @Scheduled tự tick đúng lịch**. Hãy có một test riêng với scheduler enabled và context riêng, nơi tick được quan sát và context được đóng đúng lifecycle.

Không gắn `@Transactional` lên toàn test class chỉ để rollback fixture: worker chạy thread/transaction khác và external side effects không tự rollback. Seed bằng committed transaction, query outcome sau commit, cleanup tường minh theo ID.

## 19. Test happy path và chứng cứ worker đã hoàn tất

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.time.Duration;

@Test
void completedJobHasPersistedOutputAndNoInflightAttempt() {
    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);

    assertThat(dispatcher.runDueOnce()).isEqualTo(1);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED");
            assertThat(jobOutputCount(id)).isEqualTo(1);
            assertThat(probe.noAcceptedTasksOutstanding(id))
                .isTrue();
        });
}
~~~

Helpers `seedReadyJobCommitted`, `jobStatus` và `jobOutputCount` là một phần của test harness, không có sẵn trong Spring. Khi dùng `JobExecutionProbe`, bảo đảm nó được gọi trước/bao quanh submission và `finally` của worker. Test không cần sleep; Awaitility có timeout hữu hạn và báo trạng thái khi chưa đạt.

**Một điểm kiểm thử quan trọng:** Producer/HTTP future success không chứng minh worker đã commit output. State `SUCCEEDED` không chứng minh task không còn code chạy sau state update. Vì vậy nên đo cả output DB và completion barrier/accepted-vs-finished.

## 20. Test retry và cleanup state qua nhiều attempts

Dùng fault gate gắn với `jobId`, chỉ fail hai attempts đầu:

~~~java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class JobFaultGate {
    private final ConcurrentHashMap<UUID, AtomicInteger> remaining =
        new ConcurrentHashMap<>();

    void failNext(UUID id, int attempts) {
        remaining.put(id, new AtomicInteger(attempts));
    }

    void beforeEffect(UUID id) {
        AtomicInteger count = remaining.get(id);
        if (count == null) return;

        int prev = count.getAndUpdate(
            n -> Math.max(0, n - 1));
        if (prev > 0) {
            throw new RetryableReportException(
                "Injected transient failure");
        }
    }

    void clear(UUID id) {
        remaining.remove(id);
    }
}
~~~

`RetryableReportException` là exception ứng dụng. Gate phải chạy **trước external effect**; nếu fail sau effect, cần idempotency/reconciliation thay vì dựa vào DB rollback.

~~~java
@Test
void retriesAreBoundedAndDoNotDuplicateOutput() {
    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);
    faultGate.failNext(id, 2);

    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("RETRY"));

    clock.advance(Duration.ofMinutes(1));
    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("RETRY"));

    clock.advance(Duration.ofMinutes(2));
    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED");
            assertThat(jobAttemptCount(id)).isEqualTo(3);
            assertThat(jobOutputCount(id)).isEqualTo(1);
        });
}
~~~

**Giả định:** Backoff sau attempt 1 không quá 1 phút, sau attempt 2 không quá 2 phút. Với policy khác, đưa `next_run_at` vào assertions và advance clock đến đúng giá trị, không giả định. Trước mỗi tick, cần đợi attempt trước đã persist RETRY và **đã rời executor**; một row RETRY nhưng worker vẫn đang dùng memory/HTTP có thể bị overlap nếu tick quá sớm.

Dọn `JobFaultGate` theo đúng ID trong `@AfterEach`. Không reset một global fail flag nếu các test khác có thể đang dùng cùng context.

## 21. Test cancel đang chạy cần safe checkpoint

Dùng một test-only gate thay vì sleep để giữ worker trước external effect:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class BeforeEffectCheckpoint {
    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    void stopHere() throws InterruptedException {
        entered.countDown();
        if (!release.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Checkpoint timed out");
        }
    }
}
~~~

Test:

~~~java
@Test
void cancelBeforeSideEffectPreventsOutput()
        throws Exception {

    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);
    var gate = checkpoints.installFor(id);

    try {
        dispatcher.runDueOnce();
        assertThat(gate.entered.await(5, TimeUnit.SECONDS))
            .isTrue();

        cancellationService.requestCancel(id, "tenant-a");

        gate.release.countDown();

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(jobStatus(id))
                    .isEqualTo("CANCELLED");
                assertThat(jobOutputCount(id)).isZero();
                assertThat(probe.noAcceptedTasksOutstanding(id))
                    .isTrue();
            });
    } finally {
        gate.release.countDown();
        checkpoints.remove(id);
    }
}
~~~

`checkpoints`, `cancellationService` là test hooks/service của dự án. **Luôn thả latch trong finally**, kể cả khi assertion fail; nếu không, thread có thể bị giữ qua nhiều test. Nếu worker đã gửi remote call trước checkpoint, cancellation phải reconciliation chứ không tự ghi CANCELLED.

## 22. Test lease hết hạn và stale worker

Thử hai worker A/B trên cùng job:

1. A claim, nhận `lease_token=A` và bị gate giữ tại safe point.
2. Test advance Clock vượt `lease_until`.
3. B claim lại theo rule lease expired, nhận `lease_token=B`.
4. B commit `SUCCEEDED` + output.
5. Thả A; A cố update bằng token cũ; DB phải trả 0 rows.
6. Test đợi **cả A/B thoát**, kiểm output đúng một và không có state regression.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant DB as PostgreSQL
    participant A as Worker A
    participant B as Worker B
    A->>DB: Claim token A
    T->>A: Hold before completion
    T->>T: Advance Clock > leaseUntil
    B->>DB: Reclaim token B
    B->>DB: Commit output + SUCCEEDED
    T->>A: Release
    A->>DB: Complete with stale token A
    DB-->>A: 0 rows, rejected
    T->>DB: Assert one output + final state
~~~

Test không thay thế idempotency ngoài DB: stale worker vẫn có thể gọi external API nếu không có fencing/operation key. Với file object, dùng stable key/checksum và compensation/cleanup; với payment, cần provider idempotency/reconciliation.

Trong `finally` phải thả A và chờ worker thoát; nếu assertion fail mà xóa job ngay, A có thể ghi late data hoặc giữ connection/row lock.

## 23. Thứ tự teardown của fixture là một phần hợp đồng

Một `@AfterEach` đúng phải thực hiện:

1. Ngăn **submission mới** cho job fixture (scheduler disabled hoặc chuyển READY/RETRY sang tombstone/cancel state).
2. Thả/cancel những test-only latches đang giữ worker.
3. Đợi mọi task đã accepted cho fixture kết thúc bằng bounded deadline.
4. Xác minh không còn RUNNING/queued attempt/scheduled retry có thể tác động fixture.
5. Thu thập evidence nếu có task không dừng: jobId, lease owner/token, queue size, attempt count, status, thread name.
6. Dọn external artifacts theo ID (file/object store, HTTP fake state, event namespace) khi an toàn.
7. Xóa audit/outbox/output rows và `background_jobs` trong transaction cleanup riêng theo FK.
8. Reset per-ID fault gates/probes và clock. Không reset context-scoped resources toàn cục khi test khác dùng chung.
9. **Không shutdown Spring executor/scheduler trong @AfterEach.**

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.UUID;

void cleanupFixtureJobs(Set<UUID> fixtureIds) {
    for (UUID id : fixtureIds) {
        checkpoints.releaseIfPresent(id);
        cancellationService.requestCancelIfActive(id);
    }

    for (UUID id : fixtureIds) {
        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(
                    probe.noAcceptedTasksOutstanding(id))
                    .isTrue();
                assertThat(hasInflightOrQueuedAttempt(id))
                    .isFalse();
            });
    }

    for (UUID id : fixtureIds) {
        externalFixtureStore.cleanupForJob(id);
        fixtureCleanupRepository.deleteExactly(id);
        faultGate.clear(id);
        probe.forget(id);
        checkpoints.remove(id);
    }
}
~~~

**Đây là test harness pseudocode:** `hasInflightOrQueuedAttempt` cần dựa trên DB state **và** submission tracking, không đơn giản `status != RUNNING`. `requestCancelIfActive` không được đổi SUCCEEDED thành CANCELLED hoặc hủy một external effect chưa settle. Fixture cleanup phải tính đến consumer/HTTP worker thread ngoài executor này nếu workflow có chúng.

### Khi teardown không đạt deadline

Không xóa row rồi báo pass. Fail test, ghi diagnostics và release mọi latch đã tạo để tránh treo cả suite. Có thể cô lập/destroy context của class nếu bean thực sự hỏng; nhưng `@DirtiesContext` không tự xóa external object hoặc broker messages còn tồn tại. Bằng chứng cleanup thất bại là một regression đáng sửa, không phải noise để suppress.
## 24. JUnit @AfterEach: dọn đúng thứ tự và không che lỗi

`@AfterEach` luôn chạy sau test method ngay cả khi assertion trong method thất bại, nhưng **không có gì bảo đảm worker đã dừng**. Teardown phải có ranh giới thời gian, thông tin chẩn đoán và không xóa dữ liệu của task đang hoạt động.

Một skeleton kết hợp fail-safe cleanup:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;

@AfterEach
void tearDown() {
    Set<UUID> ids = Set.copyOf(jobIds);
    boolean quiescent = false;

    try {
        // 1. Test chỉ được dừng claim/timer thuộc fixture.
        fixtureControl.preventNewAttempts(ids);

        // 2. Không để test hook giữ worker sau assertion fail.
        for (UUID id : ids) {
            checkpoints.releaseIfPresent(id);
        }

        // 3. Đợi outstanding work đã được chấp nhận.
        await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                for (UUID id : ids) {
                    assertThat(
                        probe.noAcceptedTasksOutstanding(id))
                        .isTrue();
                    assertThat(
                        fixtureControl.hasPendingExecution(id))
                        .isFalse();
                }
            });

        quiescent = true;

        // 4. Dọn external resource trước khi xóa DB metadata
        //    có chứa key/operationId dùng cho cleanup.
        for (UUID id : ids) {
            externalFixtureStore.cleanupForJob(id);
        }
        fixtureCleanupRepository.deleteExactly(ids);

    } finally {
        // Không giữ test-only checkpoint/fault map vô thời hạn.
        for (UUID id : ids) {
            checkpoints.releaseIfPresent(id);
            checkpoints.remove(id);
            faultGate.clear(id);
            if (quiescent) {
                probe.forget(id);
            }
        }

        if (!quiescent) {
            diagnostics.capture(
                ids, reportJobExecutor);
            // Không tự xóa DB rows khi task vẫn có thể chạy;
            // báo test failure để điều tra.
        }
        jobIds.clear();
    }
}
~~~

**Đây là code test harness minh họa**, cần implement `fixtureControl`, `externalFixtureStore`, `fixtureCleanupRepository`, `diagnostics` theo use case và security test environment. Nếu cleanup external cũng ném exception, exception được report; production-quality harness nên bảo đảm cleanup các ID còn lại bằng exception aggregation, không âm thầm nuốt lỗi hoặc xóa dữ liệu trong trạng thái chưa biết.

### Một bất biến quan trọng cho teardown

> Chỉ xóa fixture sau khi đã chặn đường tạo thêm work và quan sát mọi accepted attempt của fixture hoàn tất.

Nếu test cần cố tình giữ job ở trạng thái `RETRY` để assert chính sách retry, trước teardown hãy **disable scheduling** và tombstone/cancel pending retry có kiểm soát. Nếu scheduler thật vẫn chạy và bạn xóa row ngay, tick muộn có thể đánh dấu một job mới/replay và làm test kế tiếp thất bại.

### Cleanup đúng thứ tự FK

Ví dụ nếu `job_outputs.job_id` tham chiếu `background_jobs.job_id`:

~~~sql
-- Chỉ chạy trên database test cô lập,
-- chỉ cho tập UUID thuộc fixture đã xác định là yên ổn.
DELETE FROM job_outputs
WHERE job_id = :jobId;

-- Nếu có job_attempts/outbox/audit cùng FK,
-- dọn các bảng con tương ứng trước.

DELETE FROM background_jobs
WHERE job_id = :jobId;
~~~

Không dùng `TRUNCATE ... CASCADE` hay `DELETE FROM background_jobs` vô điều kiện trên database/test suite chia sẻ; chúng có thể xóa dữ liệu của test khác. Với PostgreSQL Testcontainers per-class/per-suite, reset toàn schema có thể hợp lý ở lifecycle container riêng, nhưng không được làm trong lúc worker đang chạy.

## 25. @DirtiesContext và Spring TestContext cache không thay quiescence

Spring TestContext **cache ApplicationContext** giữa các test classes có cùng configuration key. Vì vậy:

- Bean `ThreadPoolTaskExecutor` có thể sống qua nhiều test methods và classes.
- `@Scheduled` trigger trong một context được cache có thể tiếp tục tick sau khi test method kết thúc.
- `@AfterEach` không phải signal để Spring tự hủy scheduled tasks.
- `@MockBean`/`@MockitoBean` hoặc test-specific bean setup có thể ảnh hưởng context caching và lifecycle, tùy framework version.

### Khi nào dùng @DirtiesContext?

~~~java
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "app.jobs.scheduler.enabled=true",
    "app.jobs.scheduler.fixed-delay-ms=200"
})
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class RealSchedulerWiringIT {
    // Verify @Scheduled thật tạo tick và xử lý
    // test-owned job rồi kết thúc class.
}
~~~

Sau test class, Spring TestContext sẽ loại context khỏi cache và đóng nó theo lifecycle; Spring-managed executor/scheduler có thể được shutdown. Tuy nhiên:

1. `@DirtiesContext` không tự cancel một external HTTP request đã được gửi.
2. Nó không xóa Kafka records, DB rows, file/object store hoặc job ở Quartz DB khác.
3. Một task bỏ qua interrupt hoặc block vô hạn có thể không dừng kịp thời.
4. Nếu scheduler/worker không thật sự là Spring-managed bean hoặc tạo bằng `new Thread(...)` ngoài context, Spring không biết để đóng.
5. Dùng `@DirtiesContext` sau **mỗi test method** có thể khiến suite chậm, tăng container/context startup và che lỗi về tài nguyên.

**Cách chọn:** Đa số tests tắt auto scheduler và reuse context; chỉ một số scheduler lifecycle/wiring tests bật lịch thật trong context riêng và destroy sau class. Vẫn dùng bounded wait để chứng minh không còn fixture/job hoạt động.

### Context close không phải job result

Khi context đóng, in-flight task có thể bị interrupted hoặc drain tùy chính sách. Job DB có thể vẫn RUNNING cho tới lease expiry. Nếu service restart, job recovery phải hoạt động độc lập với test. Vì vậy test riêng tình huống “shutdown giữa job” phải kiểm **lease recovery và idempotency**, không chỉ test Spring bean destroy.

## 26. Scheduler wiring test riêng và sự khác nhau giữa @Scheduled, Quartz, Spring Batch

### Spring @Scheduled smoke test

Mục tiêu wiring: với scheduler enabled, một job READY được xử lý mà không gọi `dispatcher.runDueOnce()` trực tiếp.

Quy trình:

1. Context test riêng có `app.jobs.scheduler.enabled=true` và delay ngắn hợp lý.
2. Seed một job có ID riêng ở transaction đã commit.
3. Dùng Awaitility đợi job `SUCCEEDED` cùng output.
4. Xác minh scheduler thực sự tick bằng counter/metrics hoặc audit (không chỉ gọi handler trực tiếp).
5. Đợi attempt hoàn tất; đảm bảo không còn fixture bị scheduler claim lại.
6. Context đóng sau class; khi context close, xác minh Spring-managed resources được xử lý theo policy.
7. Nếu startup scheduler chạy trước fixture, nó không được tác động data của test khác; dùng DB/schema riêng.

Không viết smoke test dựa vào `Thread.sleep(200)` rồi assert đúng số ticks tuyệt đối. Lịch `@Scheduled` chịu ảnh hưởng thread scheduling, startup latency và GC; kiểm **eventual outcome + bounded timeout**. Với cron timezone/DST, dùng unit test cron expression và test integration một số mốc cụ thể, không cố đợi lịch nửa đêm bằng thời gian thật.

### Quartz JobStore

Nếu production dùng Quartz persistent scheduler, chỉ xóa `background_jobs` của ứng dụng **chưa đủ**. Quartz còn có jobs, triggers, fire instances, locks và misfire policies trong scheduler store.

- Dùng `JobKey`/`TriggerKey` riêng cho test.
- Cân nhắc `scheduler.standby()` hoặc pause scope test khi có quyền ownership; không pause toàn bộ shared scheduler trong test song song.
- Unschedule/delete đúng các keys do test tạo, đợi executing jobs quiescent.
- Đảm bảo misfire không bắn job trễ sang test sau; kiểm JDBCJobStore khi production dùng PostgreSQL.
- Không truncate trực tiếp các bảng `QRTZ_*` của scheduler đang chạy, vì có thể làm hỏng trigger/lock state.

### Spring Batch

Spring Batch có `JobRepository`/`JobExecution`/`StepExecution` cùng metadata thực thi, và có thể có job chạy lại do parameters. `@AfterEach` xóa business row không đồng nghĩa xóa batch executions. Dùng job parameters unique cho test, launch/await completion hoặc stop theo Spring Batch lifecycle; dọn metadata bằng cơ chế test-only có hiểu FK/transaction và không xóa execution đang chạy. Đừng dùng `@DirtiesContext` thay thế việc xử lý batch repository.

### Kubernetes CronJob hoặc external scheduler

Nếu lịch do Kubernetes/Cloud Scheduler/Airflow kích hoạt, Spring không sở hữu lịch đó. Một integration test chạy local chỉ kiểm handler/HTTP endpoint hoặc fake trigger. Test orchestration thật phải chạy trong environment riêng và dọn external schedule/job resource bằng API/provider theo namespace; không kết luận từ `@Scheduled` test.

## 27. Thread leak, queue leak và cách đo mà không tạo false positive

### Quan sát Spring-owned executor

`ThreadPoolTaskExecutor` cung cấp các thông tin hỗ trợ:

~~~java
ThreadPoolTaskExecutor executor = reportJobExecutor;

int active = executor.getActiveCount();
int queueDepth =
    executor.getThreadPoolExecutor().getQueue().size();
int poolSize = executor.getPoolSize();

// Ghi các giá trị này cùng jobId, lease token,
// nhưng đừng assert poolSize == 0 khi context vẫn sống.
~~~

Với một executor sống trong shared context, pool threads có thể ở trạng thái idle và được tái sử dụng hợp lệ. **Không** yêu cầu số thread toàn JVM trở về 0 sau mỗi test.

### Điều kiện kiểm tốt hơn

| Tín hiệu | Cách hiểu |
| --- | --- |
| Accepted tasks của fixture == completed tasks | Không còn accepted attempt của fixture đang chạy/queued |
| Active count của executor = 0 sau drain | Pool không còn executing task tại thời điểm đo |
| Queue depth = 0 sau drain | Không còn pending tasks lúc quan sát |
| ScheduledFuture cancelled | Lịch đó không tiếp tục phát lần mới theo cancel semantics |
| DB không còn test-owned RUNNING lease | Không có attempt dở thuộc fixture |
| Không có test-owned READY/RETRY có lịch lại | Không còn job sẽ bật dậy sau test |
| Không còn open file/HTTP stream | Đã close tài nguyên I/O |
| Thread tên prefix sau context close không tồn tại | Tín hiệu phát hiện leak, cần xét timing/framework internals |

### Phát hiện thread leak

Có thể chụp danh sách thread names/states trước và sau **một context/executor do test sở hữu riêng** và lọc prefix `report-job-worker-`/`report-job-clock-`. Tuy nhiên:

- Sampling threads không đồng bộ với lifecycle, có thể false positive/negative.
- Thread name không phải unique ID tuyệt đối nếu nhiều context dùng cùng prefix.
- Thread từ JVM GC, Testcontainers, Kafka và HTTP client là nền tảng có lifecycle khác.
- Assert queue/probe/termination của **executor instance cụ thể** đáng tin hơn kiểm tổng `Thread.activeCount()`.

Khi test cleanup thất bại, lưu thread dump có filter, stack trace và tên thread vào diagnostics theo chính sách nội bộ; không log secret/payload nhạy cảm. Không cần tạo thread dump lặp liên tục trong mỗi poll.

### ThreadLocal và MDC

Nếu worker dùng `ThreadLocal`/MDC/security context/tenant context, thread được tái sử dụng từ pool có thể làm **rò context của job trước sang job sau** nếu không dọn trong `finally`. Test gửi tuần tự hai jobs tenant A/B qua cùng executor và assert headers/logging/authorization không mang tenant A ở job B. Cleanup `MDC.clear()` hoặc restore context theo task decorator/security integration, không chỉ xóa job rows.

## 28. CI isolation: PostgreSQL, Kafka, HTTP fake, file và time

| Nguồn nhiễm | Hành vi thất bại | Thiết kế cô lập |
| --- | --- | --- |
| Shared Spring context | Test A shutdown executor; B bị reject | Không shutdown shared bean mỗi test |
| Shared DB bảng jobs | Tick nhặt fixture test khác | Per-run job IDs/tenant/schema hoặc scheduler disabled |
| @Transactional rollback | Worker không thấy READY hoặc ghi trễ | Commit fixture, explicit cleanup |
| Clock singleton bị advance | Retry/due time của test sau sai | Reset clock hoặc context riêng |
| Mutable fault flag global | Một test làm fail job của test khác | Fault gate scoped theo jobId |
| Shared CountDownLatch | Worker A/B cùng kẹt | Per-job gate và finally release |
| Kafka group/topic dùng chung | Message trễ tạo lại output | Test-owned event ID, group/topic namespace |
| External HTTP fake | Stub từ test trước bắt request test sau | Reset per-test hoặc isolate server |
| Local file/object store | File cũ còn hoặc bị xóa nhầm | Key prefix/temporary root riêng, exact cleanup |
| In-flight listener | Test xóa DB rồi consumer ghi lại | Wait/quiesce tất cả consumers liên quan |
| Scheduler context cache | Test kết thúc nhưng tick vẫn chạy | Disable auto tick hoặc context riêng |
| Executor queue không giới hạn | CI memory tăng, test treo | Bounded capacity và rejection policy |
| Job lease dùng DB NOW, test Clock fake | Không hết lease như mong đợi | Một clock source cho logic due/lease |
| Parallel suites chung resources | Các worker nhận job của nhau | Partition namespace/DB hoặc disable parallel |

### Không chạy background cleanup trên DB production

Các helper xóa fixture job ID nên có guard rõ môi trường test. Không dùng `DELETE FROM background_jobs WHERE status = 'RUNNING'` khi ứng dụng đang hoạt động; có thể xóa job hợp lệ của hệ thống. Dùng riêng DB Testcontainers hoặc schema/tenant dành cho kiểm thử.

### Dùng Testcontainers có giới hạn

PostgreSQL Testcontainers giúp cô lập database và chạy migrations thật. Nếu có Kafka consumer/producer, dùng Kafka Testcontainers để kiểm message redelivery/offset/cleanup path; nếu có HTTP API đối tác, dùng WireMock/MockWebServer với fault theo jobId; nếu có file/object storage, dùng temporary path hoặc container storage test-only. Không nhất thiết mọi test đều khởi động tất cả hệ thống; phân nhóm theo ranh giới cần kiểm.

## 29. Ma trận kiểm thử executor/scheduler/job cleanup

| Case | Cách kích hoạt | Bằng chứng đạt |
| --- | --- | --- |
| Một READY job thành công | Manual dispatcher, DB thật | SUCCEEDED + một output + attempt xong |
| No due jobs | Dispatcher tick | Không có claim/task side effect |
| Retry có backoff | Fault gate + test Clock | RETRY→SUCCEEDED đúng attempts |
| Hết retry budget | Fault gate luôn fail | FAILED terminal, không vòng vô hạn |
| Queue full/rejection | Bounded executor bão hòa có kiểm soát | Lease được release/retry, không stuck |
| Claim rồi crash trước submit | Skip submit sau DB claim | Lease expiry/recovery |
| Worker throw bất ngờ | Exception injected | State/reaper policy, không leak worker |
| Worker cancel trước effect | Latch + CANCEL_REQUESTED | CANCELLED, không output, attempt thoát |
| Cancel sau external effect | Stateful fake provider | Outcome/reconcile đúng, không success giả |
| Lease A hết rồi B claim | Clock + latch + 2 workers | Stale A không ghi đè B |
| Duplicate scheduled tick | Gọi dispatcher đồng thời | Không claim cùng job hai lần ngoài policy |
| Two jobs cùng tenant | Executor chạy song song | Không trộn output/idempotency |
| Two jobs khác tenant | Thread reuse/MDC | Không rò tenant/security context |
| Test fail giữa worker checkpoint | Throw assertion rồi @AfterEach | Latch được thả, worker không kẹt |
| @AfterEach cleanup dữ liệu | Tạo job + output + audit | Chỉ ID fixture mất, không xóa job khác |
| Teardown khi RETRY còn pending | Scheduler disabled/cancel | Không retry muộn sau cleanup |
| @Scheduled enabled wiring | Context riêng, tick thật | Eventual processing, context close |
| Shared context reuse | 2 test methods | Không RejectedExecutionException |
| Executor owned by test | shutdown + await termination | No owned thread left |
| Spring-managed executor shutdown | Close isolated context | Theo lifecycle, không treo |
| Kafka result arrives late | Delay injected message | Không tái tạo fixture đã dọn |
| HTTP timeout + eventual callback | Fake provider state | Stable operation ID + reconciliation |
| PostgreSQL transaction rollback | Fail while completing | Marker/output không nửa commit |
| Re-run suite nhiều lần | CI | Không tăng thread/queue/rows mồ côi |

Không nhất thiết tạo một test method cho mỗi hàng; nhóm smoke, transaction, concurrency, cancellation và resource lifecycle theo chi phí. Những rủi ro cao phải có **ít nhất một integration test thực** ở ranh giới liên quan.

## 30. Bài thực hành

**Bối cảnh:** Report Export Service nhận yêu cầu qua API, tạo `background_jobs` READY ở PostgreSQL, `@Scheduled` dispatcher claim job và gửi cho `ThreadPoolTaskExecutor`, worker tạo output/đẩy lên storage rồi cập nhật state.

Hãy thực hiện:

1. Vẽ sơ đồ vòng đời test method, Spring context, executor, scheduler, job row và external output; ghi owner của mỗi tài nguyên.
2. Viết migration PostgreSQL như mục 6, có status, attempt_count, next_run_at, lease owner/token/until.
3. Implement claim qua `FOR UPDATE SKIP LOCKED` hoặc SQL CAS; commit trước khi submit task.
4. Implement worker completion có lease token guard, transactional output+state trong một DB khi có thể.
5. Cấu hình bounded `ThreadPoolTaskExecutor`, rejection policy, thread names và graceful shutdown.
6. Cấu hình `@Scheduled` component có property enabled, để đa số integration tests gọi dispatcher thủ công.
7. Tạo `AdjustableClock` test và đảm bảo retry/lease dùng một nguồn thời gian nhất quán.
8. Dùng PostgreSQL Testcontainers, JUnit 5, Spring TestContext và Awaitility; tránh `@Transactional` quanh full async test.
9. Viết test READY→SUCCEEDED có output DB và accepted-vs-finished barrier.
10. Viết test retryable failure hai lần rồi thành công; assert attempts, next_run_at và một output.
11. Viết test executor queue rejection, bảo đảm job không mắc ở RUNNING vô thời hạn.
12. Viết test claim rồi “crash” trước submit, advance Clock và reclaim bằng owner mới.
13. Viết test cancel dùng latch ở safe point, luôn release trong finally.
14. Viết test stale worker A/B, lease mới không bị A ghi đè.
15. Implement `@AfterEach` fixture cleanup theo thứ tự stop submissions → release gates → await quiescence → cleanup external/DB → reset probes.
16. Viết test class riêng bật scheduler thật và dùng `@DirtiesContext(AFTER_CLASS)`, kiểm tick và lifecycle.
17. Nếu có Kafka/HTTP/storage, thêm test late message, timeout và idempotency; không tin DB rollback làm mất external effects.
18. Chạy suite hai lần với thứ tự ngẫu nhiên và kiểm không có REJECTED vì executor bị shutdown sai, không có jobs mồ côi hoặc threads tăng tích lũy.

**Tiêu chí hoàn thành:** Không job fixture nào có thể tiếp tục ghi sau teardown; mọi attempt accepted đều được quan sát đã thoát; pending retry/cancellation được xử lý theo policy; Spring-managed resources chỉ bị đóng bởi lifecycle owner; các ca crash/overlap không tạo output trùng hoặc state sai. Khi cleanup fail, test **báo lỗi và giữ chứng cứ**, không xóa dữ liệu bừa bãi để tạo kết quả xanh giả.

## 31. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt lifecycle test/context/executor/job? | Sơ đồ owner và cleanup scope |
| Có trạng thái DB job rõ READY/RUNNING/RETRY/terminal? | Migration, state machine |
| Claim job có transaction và lease token? | PostgreSQL claim/reclaim test |
| Có bảo vệ stale worker completion? | Token CAS/guard |
| Có idempotency cho external effects? | Stable operation ID + reconciliation |
| Executor có bounded queue và rejection policy? | Config + rejection test |
| Queue bị từ chối có release lease? | Không stuck RUNNING |
| @Async gọi qua Spring proxy? | Thread/proxy path, no self-invocation |
| Scheduler tự chạy có được tắt ở phần lớn tests? | Test properties và manual dispatcher |
| Có test riêng scheduler wiring thật? | Enabled context, bounded completion |
| ScheduledFuture có được cancel đúng owner? | Handle/cancel và không tick mới |
| Có đợi in-flight invocation sau cancel timer? | Barrier/attempt probe |
| @AfterEach có release latches trong finally? | Failing assertion scenario |
| Có đo accepted-vs-finished cả queued tasks? | Probe/queue/future evidence |
| Có phân biệt Future.cancel với task thực sự dừng? | Cooperative cancellation tests |
| Shutdown/awaitTermination có bounded deadline? | Test-owned executor lifecycle |
| Có tránh shutdown Spring shared executor mỗi test? | Context reuse test |
| Có tránh dùng @DirtiesContext để che cleanup? | Cleanup fixture độc lập |
| Có dùng Clock điều khiển retry/lease? | No multi-minute sleeps |
| Java/DB có dùng cùng nguồn thời gian? | Due/lease tests |
| Có dùng PostgreSQL Testcontainers? | Migration/lock/transaction evidence |
| Có tránh rollback test-managed transaction che commit? | Read after worker commit |
| Có cleanup rows/output/outbox theo test ID? | Exact FK-safe delete |
| Có xử lý job READY/RETRY có thể chạy muộn? | Disable/tombstone then drain |
| Có bảo vệ tenant và ThreadLocal/MDC giữa tasks? | Cross-tenant worker reuse test |
| Có test late Kafka/HTTP worker nếu use case cần? | Event/fake provider state |
| Có đo thread/queue leak đúng scope? | Executor instance + thread prefix diagnostics |
| Có phân biệt Quartz/Batch/external scheduler lifecycle? | Technology-specific cleanup strategy |
| Khi cleanup fail có báo test failure? | Diagnostics, không silent suppression |
| CI có fixture và dependency namespaces riêng? | Per-job/test-run IDs |
| Suite chạy lặp lại mà không tích lũy resources? | Repeated-run evidence |

**Ghi nhớ:** Với background jobs và scheduled tasks, một assertion đúng chưa có nghĩa môi trường test đã sạch. Muốn bộ integration test bền vững, phải **ngăn công việc mới, chờ hoặc hủy công việc đang chạy theo đúng semantics, xác minh job state và side effects, sau đó dọn fixture theo phạm vi sở hữu**. Executor/scheduler là tài nguyên của Spring context hoặc của test đã tạo ra chúng; database và external systems có vòng đời riêng. Teardown đúng làm cho test tiếp theo bắt đầu từ trạng thái rõ ràng, thay vì phụ thuộc may rủi vào lịch thread và timer.




