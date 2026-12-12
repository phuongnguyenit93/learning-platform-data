# Ngăn chạy job trùng hoặc tạo tác dụng phụ hai lần

## 1. Vấn đề thực tế: một công việc, hai lần thực thi

Trong chương **Tác vụ nền và theo lịch** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp bộ test ổn định trong CI.

Giả sử ứng dụng hóa đơn có job định kỳ tìm các hóa đơn vừa phát hành và gọi dịch vụ thông báo:

```text
Invoice INV-42 đã phát hành
  -> job gửi thông báo hóa đơn
  -> HTTP POST /notifications tới provider
  -> cập nhật trạng thái SENT
```

Ở máy phát triển, một `@Scheduled` method có vẻ chỉ chạy một lần. Khi triển khai **ba replicas** hoặc consumer được retry, cùng một hóa đơn có thể được xử lý nhiều lần:

```mermaid
sequenceDiagram
    participant A as App instance A
    participant B as App instance B
    participant DB as PostgreSQL
    participant P as Notification provider
    A->>DB: SELECT invoice WHERE notify_pending
    B->>DB: SELECT invoice WHERE notify_pending
    DB-->>A: INV-42
    DB-->>B: INV-42
    A->>P: POST notification for INV-42
    B->>P: POST notification for INV-42
    P-->>A: 202 Accepted
    P-->>B: 202 Accepted
    Note over P: Khách hàng nhận hai thông báo
```

Chỉ thêm một `synchronized` trong Java không giải quyết được vì hai instance chạy ở hai JVM/process khác nhau. Chỉ dùng distributed lock cũng **không bảo đảm** bên ngoài không nhận hai POST nếu worker crash sau khi provider xử lý nhưng trước khi lưu trạng thái hoàn thành.

**Mục tiêu bài học:** phân biệt phát hiện trùng, khóa/claim job, lease, fencing token, idempotency và deduplication; thiết kế một job scheduler nhiều replicas dựa trên PostgreSQL; dùng JUnit, Spring TestContext, Testcontainers, fake HTTP provider và fault injection để xác minh không tạo **tác dụng phụ nghiệp vụ** hai lần trong các kịch bản quan trọng.

Sau bài, người học cần có thể:

1. Mô tả vì sao `@Scheduled`/cron/retry có thể thực thi trùng trong cluster.
2. Chọn **business identity** cho một công việc và đặt unique constraint thực ở DB.
3. Viết claim cạnh tranh an toàn bằng transaction cùng `FOR UPDATE SKIP LOCKED`.
4. Giải thích lease expiry, heartbeat, stale worker và `fencing token`.
5. Phân biệt **một lần bắt đầu xử lý** với **một lần tác dụng phụ được provider chấp nhận**.
6. Gửi stable idempotency key khi side effect không thuộc PostgreSQL transaction.
7. Kiểm thử concurrency, crash, retry, duplicate message và recovery với dữ liệu/cấu hình thật.
8. Thiết kế điều kiện chờ hữu hạn và CI isolation, không thay race condition bằng `Thread.sleep`.

> **Nguyên tắc:** khóa job giúp giảm thực thi song song; **idempotency ở ranh giới tạo tác dụng phụ** mới bảo vệ được kết quả khi retry/crash xảy ra. Cần hiểu chính xác “một lần” đang nói tới **attempt**, **message delivery**, **DB transition** hay **business operation**.

## 2. Định nghĩa đúng thứ cần ngăn trùng

### 2.1. Bốn loại trùng khác nhau

| Hiện tượng | Ví dụ | Ranh giới cần bảo vệ |
| --- | --- | --- |
| Scheduler trigger trùng | Hai replicas cùng chạy cron lúc 09:00 | Distributed scheduling/claim. |
| Worker xử lý cùng job song song | Hai threads cùng thấy row `READY` | Atomic claim/lease/row lock. |
| Job được thực thi lại sau thất bại | Provider đã nhận POST, worker crash trước khi mark `DONE` | Stable idempotency key + recoverable state. |
| Business command/event bị tạo trùng | API nhận cùng yêu cầu phát hành hóa đơn hai lần | Unique business key/command idempotency, trước cả scheduler. |

Không thể chỉ kiểm tra “method `runJob()` được gọi một lần” rồi kết luận khách hàng nhận đúng một thông báo. Một method có thể được gọi hai lần nhưng provider **deduplicate** theo operation key; ngược lại, method gọi một lần có thể tự gửi hai HTTP requests do SDK retry, logic vòng lặp hoặc callback bị lặp.

### 2.2. At-most-once, at-least-once, effectively-once

- **At-most-once execution:** cố gắng không chạy lại; có thể làm mất công việc nếu crash trước khi hoàn thành.
- **At-least-once execution:** retry khi outcome không chắc; công việc có thể được thực hiện nhiều attempts.
- **Effectively-once business effect:** dù có nhiều attempts, một operation được phía có tác dụng phụ xử lý **một cách idempotent** theo khóa định danh và policy của nó.
- **Exactly-once:** chỉ dùng thuật ngữ khi chỉ rõ phạm vi transaction/giao thức; “exactly-once end-to-end giữa PostgreSQL và HTTP provider” không tự có nhờ bật một tùy chọn Kafka hoặc Spring.

Một thiết kế bền vững thường chọn **at-least-once attempts + idempotent effects + quan sát/reconciliation**, vì tiến trình có thể crash ở bất kỳ dòng nào.

### 2.3. Hai câu hỏi kiểm thử độc lập

**Câu hỏi A – claim:** “Hai workers cùng tranh một `READY` job có thể cùng thắng không?”

**Câu hỏi B – business side effect:** “Nếu worker A đã gửi thông báo nhưng mất kết nối hoặc crash, worker B retry thì provider có tạo thông báo thứ hai không?”

A cần database locking/atomic state transition. B cần idempotency ở external provider, hoặc một giao thức/mô hình nghiệp vụ khác có khả năng reconciliation. **A pass không suy ra B pass.**

## 3. Những nguồn chạy trùng thường gặp

| Nguồn | Tình huống | Vì sao test đơn luồng dễ bỏ sót |
| --- | --- | --- |
| Nhiều replicas | Mỗi JVM có scheduler riêng | Local chỉ một instance. |
| Cron/DST/timezone | Cron kích hoạt khác mong đợi khi đổi giờ/chạy lại deployment | Test chạy một mốc thời gian. |
| Scheduler retry/misfire | Job chạy quá lâu, trigger mới tới; misfire được replay | Test không inject slow execution. |
| Queue redelivery | Worker xử lý xong DB nhưng chưa ACK message | Test broker một lần không có crash. |
| Database lease hết hạn | A đang xử lý, B nhận lại lease | Test method chạy dưới lease duration. |
| Network timeout | Provider đã thực thi nhưng response không về | Mock service trả 200 ngay. |
| Application restart | Job `RUNNING` còn trên DB nhưng worker chết | Test không restart process/context. |
| Manual retry/admin rerun | Người vận hành ấn “Retry” sau khi job đã thành công | Không có test double-trigger. |
| Duplicate business request | Client gửi cùng lệnh vì timeout | Scheduler key được tạo ngẫu nhiên mỗi request. |

Đối với `@Scheduled`:

```java
@Scheduled(cron = "0 */5 * * * *", zone = "UTC")
public void dispatchDueNotifications() {
    // ...
}
```

Spring thường lên lịch method trong **mỗi application instance** có bean scheduling tương ứng. `fixedDelay` mô tả khoảng nghỉ giữa lần chạy của một trigger scheduler cụ thể; nó **không** tạo cluster-wide exclusion. `fixedRate`, cron, repeatable scheduled annotations, `@Async` và executor configuration có thể ảnh hưởng khả năng chồng lấp; cần xem cấu hình thực tế, không khẳng định mọi lịch Spring luôn chạy tuần tự trên toàn hệ thống.

### 3.1. “Chỉ có một instance đang chạy” không phải giả định an toàn

Ngay cả khi deployment hiện tại chỉ một replica, rollout có thể có old/new pods song song; restart, blue-green, failover hoặc operator chạy thủ công tạo khả năng hai schedulers cùng hoạt động. Test cần bảo vệ **bất biến dữ liệu** trước concurrency, không dựa vào topology hôm nay.

## 4. Sơ đồ kiến trúc: tách trigger, claim, effect và completion

```mermaid
flowchart LR
    T["Cron / @Scheduled trên mỗi replica"] --> C["Claim job atomic trong PostgreSQL"]
    C -->|Một owner hợp lệ| W["Job worker"]
    W --> G["POST với Idempotency-Key"]
    G --> P["Provider hỗ trợ idempotency"]
    W --> D["Mark DONE theo lease token + generation"]
    C -->|Không có job| N["Return / no-op"]
    P --> R["Reconcile khi response không rõ"]
    R --> D
```

Có bốn ranh giới cần quan sát bằng integration test:

1. **Enqueue:** một nghiệp vụ tương đương được biểu diễn bằng một `business_key` trong DB.
2. **Claim:** tại một thời điểm, chỉ một worker sở hữu **lease hợp lệ** của mỗi row.
3. **Effect:** các attempts dùng **cùng idempotency key** để provider không phát sinh effect trùng.
4. **Finalize:** chỉ owner còn hợp lệ mới ghi `DONE` hoặc cập nhật trạng thái; stale worker không được ghi đè kết quả mới.

Job lifecycle có thể là:

```mermaid
stateDiagram-v2
    [*] --> READY: Enqueue (unique business key)
    READY --> RUNNING: Claim token + lease
    RUNNING --> DONE: Effect confirmed + valid ownership
    RUNNING --> READY: Retryable failure + release
    RUNNING --> RUNNING: Lease expired, new owner claims
    RUNNING --> NEEDS_REVIEW: Outcome unknown / unsafe to retry
    READY --> DEAD: Max attempts / terminal validation failure
    NEEDS_REVIEW --> DONE: Reconciliation confirms effect
    NEEDS_REVIEW --> READY: Safe retry approved
```

State transitions cần được thiết kế rõ: khi nào retry, khi nào fail-fast, khi nào được người vận hành can thiệp, khi nào nghiệp vụ chấp nhận timeout mà không biết outcome. Không dùng `DONE` chỉ vì method Java kết thúc nếu HTTP provider chưa xác nhận operation theo giao thức.

## 5. Business key là nền tảng của idempotency

### 5.1. Chọn khóa ổn định theo operation

Ví dụ một hóa đơn phát hành đúng một email thông báo:

```text
jobType:      INVOICE_ISSUED_NOTICE
invoiceId:    d92e1e8a-95f0-4d25-a6b9-427024ce8abf
businessKey:  invoice:d92e1e8a-95f0-4d25-a6b9-427024ce8abf:issued-email
```

Khóa phải:

- Ổn định khi API request bị retry.
- Ổn định qua scheduler restart và message redelivery.
- Khác nếu **nghiệp vụ thật sự** muốn một operation khác (ví dụ gửi reminder lần hai có `reminderCycleId` mới).
- Có uniqueness/retention horizon phù hợp hợp đồng, không phụ thuộc `UUID.randomUUID()` tạo cho mỗi attempt.
- Tránh đưa PII như địa chỉ email thô vào key; có thể dùng internal invoice UUID/operation type.

**Phân biệt:** `job_id` có thể là UUID định danh bản ghi công việc; `business_key` định danh **tác dụng phụ nghiệp vụ**. Nếu code tạo hai job rows với ID khác nhau nhưng cùng business key mà DB không ràng buộc, cả hai vẫn có thể gửi email.

### 5.2. Unique constraint ở database, không check-then-insert

Không nên:

```java
if (!repository.existsByBusinessKey(key)) {
    repository.insert(newJob(key));
}
```

Hai threads có thể cùng thấy `false` rồi insert. Hãy dùng constraint/atomic insert ở DB:

```sql
CREATE TABLE delivery_jobs (
    job_id UUID PRIMARY KEY,
    job_type VARCHAR(64) NOT NULL,
    business_key VARCHAR(180) NOT NULL,
    invoice_id UUID NOT NULL,
    run_at TIMESTAMPTZ NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN (
            'READY', 'RUNNING', 'DONE',
            'NEEDS_REVIEW', 'DEAD')),
    attempt INTEGER NOT NULL DEFAULT 0,
    lease_token UUID,
    lease_generation BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    last_error_category VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(job_type, business_key)
);

CREATE INDEX idx_delivery_jobs_due
    ON delivery_jobs (run_at, job_id)
    WHERE state IN ('READY', 'RUNNING');
```

PostgreSQL thật (qua Testcontainers) cần thực sự tạo constraint này bằng migration của ứng dụng. Một H2 test hoặc Mockito repository có thể không tái hiện row locking, SQL dialect và isolation của PostgreSQL.

Enqueue an toàn:

```sql
INSERT INTO delivery_jobs (
    job_id, job_type, business_key, invoice_id,
    run_at, state)
VALUES (
    :jobId, 'INVOICE_ISSUED_NOTICE',
    :businessKey, :invoiceId, now(), 'READY')
ON CONFLICT (job_type, business_key) DO NOTHING;
```

Nếu hai requests enqueue cùng operation, DB chỉ giữ **một** row. Cần có test concurrency **đẩy insert đồng thời**, không chỉ gọi enqueue hai lần tuần tự. Việc `ON CONFLICT DO NOTHING` không báo lỗi không có nghĩa mọi tham số duplicate đều hợp lệ: nếu cùng key nhưng invoice ID/payload khác, cần kiểm tra conflict semantics và cảnh báo mismatch thay vì im lặng bỏ dữ liệu sai.

### 5.3. Retention của idempotency key

Nếu `DONE` rows bị xóa ngay trong cleanup, một business request đến muộn có thể enqueue lại và gửi thông báo lần hai. Hãy xác định **khoảng lưu khóa chống lặp** theo vòng đời nghiệp vụ và thời hạn retry/replay (ví dụ days/weeks nếu hợp đồng cho phép), khác với TTL của distributed lock tính bằng giây.

Một thiết kế lưu dedup ledger hoặc unique domain constraint lâu hơn job runtime có thể cần thiết. Test replay sau khi cleanup có thể phát hiện policy retention quá ngắn.

## 6. Tại sao một distributed lock chưa bảo đảm exactly-once effect?

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job DB / lease
    participant P as External provider
    participant B as Worker B
    A->>DB: Claim lease (token A, generation 1)
    DB-->>A: Owner A
    A->>P: POST invoice notice, key K
    P-->>P: Effect đã thực hiện
    Note over A,P: Response bị mất / A crash trước DONE
    Note over DB: Lease expires
    B->>DB: Claim lease (token B, generation 2)
    DB-->>B: Owner B
    B->>P: Retry POST, cùng key K
    P-->>B: Kết quả cũ nếu provider hỗ trợ idempotency
    B->>DB: DONE nếu token/generation còn hợp lệ
```

Không tồn tại một transaction mặc định bao trùm PostgreSQL job table và HTTP provider. Nếu worker gửi thành công, provider đã commit tác dụng phụ nhưng ứng dụng crash trước khi ghi `DONE`, worker sau **không thể suy từ DB rằng side effect chưa xảy ra**.

Ba giải pháp cần hiểu đúng phạm vi:

| Kỹ thuật | Chặn được gì? | Không chặn được gì? |
| --- | --- | --- |
| DB atomic claim/row lock | Hai workers đồng thời nhận cùng row `READY` trong một lần claim | Crash/retry sau external effect. |
| Lease + fencing token | Stale owner khó ghi đè DB state hoặc gọi resource hiểu fencing | HTTP provider không biết fencing token vẫn có thể làm side effect. |
| Provider idempotency key | Provider có thể khử trùng các retries của cùng business operation | Không bảo đảm nếu provider không hỗ trợ, key khác, TTL dedup hết hoặc payload mâu thuẫn. |
| Transactional outbox | Ghi business DB state và ý định publish cùng local transaction | Không làm Kafka/provider commit nguyên tử với DB. |
| Reconciliation/ledger | Tìm outcome sau timeout/crash khi provider có query API/receipt | Không tự ngăn duplicate khi provider không có idempotency hoặc không thể tra cứu. |

**Không tuyên bố exactly once end-to-end** nếu test chỉ thấy scheduler gọi một lần trong một run bình thường.

## 7. Atomic claim trên PostgreSQL bằng `FOR UPDATE SKIP LOCKED`

Mục tiêu: các workers chạy đồng thời **không cùng lấy một `READY` row**. Không chọn `SELECT` rồi `UPDATE` trong hai transaction rời:

```java
// SAI trong nhiều replicas:
Job row = findFirstReadyJob(); // A/B cùng đọc một row
markRunning(row.id());         // A/B có thể cùng chạy tiếp
sendNotification(row);         // Side effect trùng
```

Với PostgreSQL, một transaction ngắn có thể:

1. Tìm một row đến hạn và **khóa row**.
2. Bỏ qua những row đang bị worker khác khóa bằng `SKIP LOCKED`.
3. Cập nhật `RUNNING`, cấp **lease token** và tăng generation.
4. Commit transaction **trước khi gọi HTTP**.

### 7.1. Query claim có tính nguyên tử

```sql
WITH candidate AS (
    SELECT job_id
    FROM delivery_jobs
    WHERE (
        state = 'READY'
        AND run_at <= clock_timestamp()
    ) OR (
        state = 'RUNNING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY run_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE delivery_jobs AS job
SET state = 'RUNNING',
    lease_token = :newToken,
    lease_generation = job.lease_generation + 1,
    lease_until = clock_timestamp() + INTERVAL '30 seconds',
    attempt = job.attempt + 1,
    updated_at = clock_timestamp()
FROM candidate
WHERE job.job_id = candidate.job_id
RETURNING
    job.job_id,
    job.invoice_id,
    job.business_key,
    job.lease_token,
    job.lease_generation,
    job.attempt;
```

Đây là một PostgreSQL-specific pattern để chia work queue giữa nhiều workers. `SKIP LOCKED` thích hợp với job queue, **không** nên dùng làm cơ chế đọc dữ liệu nghiệp vụ cần snapshot đầy đủ. `ORDER BY run_at` chỉ gợi ý ưu tiên, không bảo đảm fairness tuyệt đối khi locks/transactions cạnh tranh.

**Những điểm quan trọng:**

- Claim **phải chạy trong transaction thật**, tự commit trước khi effect. Transaction cần ngắn, không giữ row lock trong vài chục giây chờ provider.
- Query chỉ claim job `READY` đã đến hạn hoặc `RUNNING` có lease **đã hết hạn**.
- `lease_token` ngẫu nhiên xác định claim attempt; `lease_generation` tăng đơn điệu mỗi lần ownership đổi.
- Nếu không claim được row, trả `Optional.empty()`, scheduler không làm gì.
- Đồng hồ tham chiếu được lấy từ **PostgreSQL**, tránh mỗi JVM dùng một đồng hồ khác nhau để so lease expiry. Vẫn cần xử lý clock adjustment và chọn lease budget hợp lý.
- `lease_until` 30 giây chỉ là ví dụ; nếu HTTP timeout/retry có thể lâu hơn, cần heartbeat/renew lease hoặc điều chỉnh limit. Không xem 30 giây là một khóa vĩnh viễn.

### 7.2. Repository thực bằng Spring JDBC

Ví dụ Java 17+, Spring JDBC, PostgreSQL; method được gọi **qua Spring bean** để `@Transactional` có hiệu lực:

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

public record ClaimedJob(
        UUID jobId,
        UUID invoiceId,
        String businessKey,
        UUID leaseToken,
        long leaseGeneration,
        int attempt) {
}

@Repository
public class JobLeaseRepository {

    private final JdbcTemplate jdbc;

    public JobLeaseRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Optional<ClaimedJob> claimOne() {
        UUID token = UUID.randomUUID();

        List<ClaimedJob> claims = jdbc.query("""
                WITH candidate AS (
                    SELECT job_id
                    FROM delivery_jobs
                    WHERE (state = 'READY'
                           AND run_at <= clock_timestamp())
                       OR (state = 'RUNNING'
                           AND lease_until < clock_timestamp())
                    ORDER BY run_at, job_id
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                UPDATE delivery_jobs AS j
                SET state = 'RUNNING',
                    lease_token = ?,
                    lease_generation = j.lease_generation + 1,
                    lease_until =
                        clock_timestamp() + INTERVAL '30 seconds',
                    attempt = j.attempt + 1,
                    updated_at = clock_timestamp()
                FROM candidate
                WHERE j.job_id = candidate.job_id
                RETURNING j.job_id, j.invoice_id,
                          j.business_key, j.lease_token,
                          j.lease_generation, j.attempt
                """,
                (rs, index) -> new ClaimedJob(
                        rs.getObject("job_id", UUID.class),
                        rs.getObject("invoice_id", UUID.class),
                        rs.getString("business_key"),
                        rs.getObject("lease_token", UUID.class),
                        rs.getLong("lease_generation"),
                        rs.getInt("attempt")),
                token);

        return claims.stream().findFirst();
    }

    @Transactional
    public boolean markDone(ClaimedJob claim) {
        int updated = jdbc.update("""
                UPDATE delivery_jobs
                SET state = 'DONE',
                    lease_token = NULL,
                    lease_until = NULL,
                    updated_at = clock_timestamp()
                WHERE job_id = ?
                  AND state = 'RUNNING'
                  AND lease_token = ?
                  AND lease_generation = ?
                  AND lease_until > clock_timestamp()
                """,
                claim.jobId(),
                claim.leaseToken(),
                claim.leaseGeneration());

        return updated == 1;
    }
}
```

Theo quy tắc Java, một `public record ClaimedJob` và `public class JobLeaseRepository` phải nằm trong **hai file nguồn riêng**, hoặc record trở thành nested type/package-private thích hợp. Chúng được đặt cạnh nhau ở đây để dễ theo dõi bài học, không có ý nghĩa phải dán nguyên cả khối vào một `.java` file.

**Điểm quyết định của `markDone`:** không chỉ `WHERE job_id = ?` mà còn so `lease_token`, `lease_generation` và lease còn hiệu lực. Nếu A hết lease và B đã claim generation mới, A không thể đánh dấu DONE theo claim cũ. Đây là **fencing khi ghi database**, không ngăn A gửi HTTP request tới provider nếu provider không hiểu fencing.

### 7.3. Không dùng transaction dài bao trùm HTTP

Sai:

```java
@Transactional
public void run() {
    ClaimedJob claim = repository.claimOne().orElseThrow();
    notificationHttpClient.send(...); // Chờ network trong DB transaction.
    repository.markDone(claim);
}
```

Nếu `run` là một outer `@Transactional`, `claimOne` và `markDone` có thể tham gia **cùng transaction**, giữ row lock và connection xuyên suốt HTTP request. Điều đó tạo blocking, deadlocks/timeout và có thể giữ trạng thái `RUNNING` chưa commit tới khi provider trả về. Trong bài này:

```text
Transaction A: claim + commit (ngắn)
Outside transaction: HTTP POST / notification
Transaction B: mark DONE + commit (ngắn)
```

Hai local transactions không thể bao trùm atomic effect ở HTTP provider, nên cần stable idempotency key và recovery cho khoảng crash ở giữa. Nếu cần thay đổi hàng loạt rows, xử lý batch nhỏ tránh transactions quá dài và lock contention.

## 8. Lease và fencing: điều gì xảy ra khi worker bị chậm?

Giả sử lease dài 30 giây nhưng worker A bị pause 45 giây:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as PostgreSQL lease
    participant B as Worker B
    participant P as Provider
    A->>DB: Claim token A, generation 1
    DB-->>A: Lease until t+30s
    Note over A: Pause 45s
    B->>DB: Claim expired lease
    DB-->>B: Token B, generation 2
    B->>P: POST key K
    P-->>B: Success
    B->>DB: Mark DONE (token B, gen 2)
    Note over A: A resumes
    A->>P: POST key K (stale worker!)
    P-->>A: Duplicate response / same logical result
    A->>DB: Mark DONE (token A, gen 1)
    DB-->>A: 0 rows updated
```

Mặc dù `markDone` của A thất bại như mong muốn, A vẫn có thể gọi provider ở thời điểm không còn lease. Đó là lý do **fencing token chỉ đủ nếu tài nguyên đích cũng thực thi thứ tự/fencing, hoặc HTTP provider có idempotency**.

### 8.1. Heartbeat/renew lease

Để giảm reclaim khi job chạy lâu, có thể gia hạn có điều kiện:

```sql
UPDATE delivery_jobs
SET lease_until =
        clock_timestamp() + INTERVAL '30 seconds',
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_token = :token
  AND lease_generation = :generation
  AND lease_until > clock_timestamp();
```

Worker chỉ được xem renew thành công khi **affected row count = 1**. Nếu bằng 0, đã mất quyền; worker phải dừng các thao tác mới mà còn có thể dừng được, và ghi lại uncertainty của effects đã phát.

Không renew vô hạn khi worker đã treo vĩnh viễn; cần health checks, max runtime, cancellation và giới hạn số attempts. Với một outbound HTTP request, nếu timeout đã vượt lease TTL thì heartbeat phải có lifecycle rõ, không giữ “quyền sở hữu” chỉ vì một thread đang đợi socket vô hạn.

### 8.2. Token ngẫu nhiên và generation tăng đơn điệu phục vụ hai mục đích

- **Lease token UUID:** phân biệt owner hiện tại với owner cũ, được so equality trong SQL.
- **Lease generation BIGINT:** tăng khi claim lại, hữu ích làm fencing number khi resource đích hỗ trợ reject operation có generation nhỏ hơn đã thấy.

Đừng dùng một timestamp millisecond làm fencing token rồi giả định các process có clock tuyệt đối đồng bộ. Database sequence/generation update atomic là lựa chọn vững hơn cho ownership ở PostgreSQL.

### 8.3. Khác nhau giữa lock, lease và “đã hoàn thành”

Một row đang `RUNNING` không chứng minh job còn chạy khỏe mạnh; có thể worker đã chết. Một lease hết hạn không chứng minh worker cũ đã dừng; có thể nó vẫn đang đợi response. Một row `DONE` không chứng minh người dùng **chỉ nhận một email**, trừ khi semantics provider/idempotency và update trạng thái được test ở đúng boundary.

Vì vậy monitor cần tách `RUNNING count`, `expired lease age`, `attempt count`, `external effect receipt` và `DONE`. Dashboard chỉ đếm job `DONE` có thể che double side effect.

## 9. Idempotency key tại HTTP provider

Giả sử đối tác cung cấp API có hợp đồng:

```http
POST /v1/notifications HTTP/1.1
Content-Type: application/json
Idempotency-Key: invoice:d92e...:issued-email

{"invoiceId":"d92e...","template":"INVOICE_ISSUED"}
```

Trong hợp đồng **giả định**, provider ghi nhận một logical operation cho mỗi `Idempotency-Key`; retries với **cùng key và cùng payload** trả kết quả cũ hoặc response được định nghĩa, không phát sinh thông báo thứ hai.

**Không phải mọi HTTP API đều hỗ trợ idempotency header.** Cần xác nhận tài liệu provider về namespace key, thời hạn dedup, response khi key được dùng với payload khác, concurrency behavior và error code. Tự thêm `Idempotency-Key` vào một provider không có semantics tương ứng **không làm request trở nên idempotent**.

### 9.1. HTTP adapter thật dùng Spring RestClient

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class NotificationHttpClient {

    private final RestClient http;

    public NotificationHttpClient(
            RestClient.Builder builder,
            URI endpoint) {
        this.http = builder
                .baseUrl(endpoint.toString())
                .build();
    }

    public void sendInvoiceIssued(
            UUID invoiceId,
            String businessKey) {

        http.post()
                .uri("/v1/notifications")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", businessKey)
                .body(Map.of(
                        "invoiceId", invoiceId.toString(),
                        "template", "INVOICE_ISSUED"))
                .retrieve()
                .toBodilessEntity();
    }
}
```

`RestClient` cần Spring Framework 6.1+, Spring Web/Jackson converter và client/timeout configuration phù hợp. Ví dụ chưa tự cài retry/backoff. `retrieve()` mặc định xử lý nhiều 4xx/5xx bằng exception; nếu provider trả 202/200 theo hợp đồng, có thể coi call đã được chấp nhận theo nghĩa response protocol — **không tự suy người dùng đã nhận email**.

Để test external effect, dùng MockWebServer hoặc WireMock có request journal. Không mock chính `NotificationHttpClient` nếu mục tiêu là xác minh HTTP method, JSON body và stable key qua nhiều attempts.

### 9.2. Một worker attempt và hai local transactions

```java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class InvoiceNotificationWorker {

    private final JobLeaseRepository leases;
    private final NotificationHttpClient provider;

    public InvoiceNotificationWorker(
            JobLeaseRepository leases,
            NotificationHttpClient provider) {
        this.leases = leases;
        this.provider = provider;
    }

    public boolean runOne() {
        Optional<ClaimedJob> optional = leases.claimOne();
        if (optional.isEmpty()) {
            return false;
        }

        ClaimedJob claim = optional.get();

        // Không đặt @Transactional trên runOne():
        // HTTP effect diễn ra giữa hai DB transactions.
        provider.sendInvoiceIssued(
                claim.invoiceId(), claim.businessKey());

        if (!leases.markDone(claim)) {
            // Có thể lease đã bị worker khác nhận lại.
            // Provider có thể đã thực thi effect;
            // không được giả định tác dụng phụ chưa xảy ra.
            throw new IllegalStateException(
                    "Lost lease after external effect; reconcile job "
                            + claim.jobId());
        }
        return true;
    }
}
```

Đây là **core happy-path để minh họa boundary**, chưa phải retry engine production đầy đủ. Nếu HTTP ném exception, row còn `RUNNING` cho đến lease expiry và có thể được claim lại. Với policy cần retry nhanh hơn, hãy thêm một **transaction release/reschedule có điều kiện token+generation** sau khi phân loại lỗi. Với error có outcome không rõ và provider không hỗ trợ idempotency, chuyển `NEEDS_REVIEW`/reconcile thay vì gửi lặp vô điều kiện.

**Không** bắt exception rồi mark `DONE` để tránh retry: điều đó có thể làm mất thông báo. Cũng không retry với business key mới, vì có thể tạo thông báo thứ hai khi lần đầu đã thành công.

### 9.3. Quy tắc khi provider báo lỗi

| Tình huống | Outcome provider có thể biết? | Hướng xử lý |
| --- | --- | --- |
| Client-side validation fail trước HTTP | Không phát request | Đánh dấu lỗi đầu vào/terminal, không retry vô ích. |
| HTTP 400/422 với lỗi nghiệp vụ rõ | Provider từ chối theo contract | Thường `DEAD`/sửa payload, không retry y hệt mãi. |
| HTTP 409 key conflict/payload mismatch | Có operation cùng key nhưng khác nội dung | Cần điều tra/reconcile, không thay key để “ép success”. |
| HTTP 429/503 tạm | Request có thể được nhận hoặc bị từ chối | Retry theo provider policy/backoff và cùng business key. |
| Connect refused trước khi gửi | Thường không có response HTTP | Retry có giới hạn; vẫn không được khẳng định 100% provider chưa thấy gì khi exception chung chung. |
| Read timeout sau POST | **Outcome không rõ** | Query provider theo operation key/receipt nếu có; retry cùng key nếu contract cho phép. |
| Provider 200/202 nhưng DB mark DONE fail | Provider đã chấp nhận operation | Không tạo key mới; reconciliation/lease recovery. |

Lưu ý `202 Accepted` có thể chỉ nghĩa provider **nhận để xử lý bất đồng bộ**. Nếu business contract yêu cầu “email đã được gửi”, cần callback/status poll hoặc provider receipt thay vì chỉ coi 202 là thành công cuối.

## 10. Scheduler trigger nên mỏng, kiểm thử worker riêng

```java
import org.springframework.boot.autoconfigure.condition
        .ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        name = "invoice.jobs.scheduler-enabled",
        havingValue = "true")
public class InvoiceNotificationPoller {

    private final InvoiceNotificationWorker worker;

    public InvoiceNotificationPoller(
            InvoiceNotificationWorker worker) {
        this.worker = worker;
    }

    @Scheduled(
            fixedDelayString =
                "${invoice.jobs.poll-delay-ms:1000}")
    public void tick() {
        worker.runOne();
    }
}
```

Để annotation `@Scheduled` được kích hoạt, ứng dụng cần `@EnableScheduling` hoặc cấu hình tương đương trong Spring context. Ví dụ trên dùng property để **tắt lịch tự động trong integration tests** và gọi `worker.runOne()` có chủ đích; như vậy không bị scheduler chạy ngẫu nhiên xen vào quá trình fault injection/concurrency test.

Việc disable poller trong những test cơ chế claim **không chứng minh cron production đã được trigger**. Hãy có một test riêng cho scheduler trigger nếu rủi ro yêu cầu, bằng clock/scheduler test phù hợp, còn các test claim/effect chạy deterministic hơn khi chủ động gọi worker.

### 10.1. Cron, timezone, misfire và lần kích hoạt lặp

Với một cron biểu diễn “09:00 theo giờ địa phương”, mốc DST có thể làm 09:00 diễn ra theo lịch khác mong đợi, hoặc mốc giờ lặp/mất tùy timezone. Trong hệ nhiều instance, deployment/restart có thể làm trigger chạy bù hoặc bỏ qua theo cơ chế scheduler. Bất kể policy trigger là gì, **enqueue unique business key** phải quyết định một kỳ nghiệp vụ có cần một job hay nhiều job hợp lệ.

Ví dụ gửi báo cáo mỗi ngày:

```text
businessKey = daily-report:<tenantId>:<business-date>
```

Không dùng:

```text
businessKey = daily-report:<tenantId>:<Instant.now()>
```

vì hai replicas có thể enqueue các keys khác nhau cho **cùng ngày báo cáo**. Nếu nghiệp vụ cần gửi lại một bản sửa, thêm `reportRevision`/`deliveryCycle` có ý nghĩa business và test lại uniqueness policy.

## 11. Test harness: Spring TestContext + PostgreSQL Testcontainers

Để chứng minh hai threads/instances không cùng claim một job, cần **PostgreSQL thật**. Chỉ mock `JobLeaseRepository.claimOne()` để trả `Optional.empty()` cho worker thứ hai là tự viết đáp án, không kiểm tra tính atomic của SQL.

Ví dụ sau sử dụng:

- PostgreSQL Testcontainers: unique constraint, row locking và transaction isolation thật.
- Spring TestContext/`@SpringBootTest`: `@Transactional` repository có hiệu lực qua Spring proxy.
- JUnit Jupiter/AssertJ: chạy concurrent tasks, kiểm tra DB state.
- MockWebServer: giả lập notification provider qua HTTP localhost, có request journal.
- Spring `RestClient` thực: gửi HTTP POST chứa stable `Idempotency-Key`.

### 11.1. Khởi tạo context và infrastructure

```java
import java.io.IOException;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.springframework.web.client.RestClient;

@SpringBootTest(properties = {
        "invoice.jobs.scheduler-enabled=false"
})
@Testcontainers
class InvoiceJobIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username",
                postgres::getUsername);
        registry.add(
                "spring.datasource.password",
                postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired JobLeaseRepository leases;

    MockWebServer provider;
    InvoiceNotificationWorker worker;
    List<UUID> jobIds = new ArrayList<>();

    @BeforeEach
    void setUpProvider() throws IOException {
        provider = new MockWebServer();
        provider.start();

        var httpClient = new NotificationHttpClient(
                RestClient.builder(),
                provider.url("/").uri());
        worker = new InvoiceNotificationWorker(
                leases, httpClient);
    }

    @AfterEach
    void cleanup() throws IOException {
        // Mỗi test chỉ xóa rows do chính nó tạo.
        for (UUID jobId : jobIds) {
            jdbc.update(
                    "DELETE FROM delivery_jobs WHERE job_id = ?",
                    jobId);
        }
        provider.shutdown();
    }

    void insertReadyJob(
            UUID jobId, UUID invoiceId, String businessKey) {
        int rows = jdbc.update("""
                INSERT INTO delivery_jobs(
                    job_id, job_type, business_key,
                    invoice_id, run_at, state)
                VALUES (
                    ?, 'INVOICE_ISSUED_NOTICE', ?,
                    ?, clock_timestamp(), 'READY')
                ON CONFLICT (job_type, business_key)
                DO NOTHING
                """, jobId, businessKey, invoiceId);

        if (rows == 1) {
            jobIds.add(jobId);
        }
    }

    // Các @Test từ mục 12 đến mục 15 thuộc class này.
}
```

**Giả định để chạy:** project có Spring Boot application context và import/scan `JobLeaseRepository`; migration Flyway/Liquibase tạo bảng `delivery_jobs` theo mục 5; JUnit/Testcontainers/AssertJ/Spring Web/MockWebServer 4.x cùng PostgreSQL driver đã có. Trong ví dụ này, `NotificationHttpClient` và `InvoiceNotificationWorker` được dựng **thật** mỗi test để chủ động chọn endpoint MinIO-like HTTP stub; chỉ provider HTTP bên ngoài được thay.

Nếu muốn xác minh Spring wiring của `NotificationHttpClient`/`InvoiceNotificationWorker`, có thể đưa chúng thành beans thật với `@DynamicPropertySource` cho provider base URL, nhưng phải quản lý lifecycle và **Spring context caching** khi URL dynamic thay đổi mỗi class. Đó là phép thử bổ sung cho wiring, khác với kiểm tra concurrent claim.

**Lưu ý quan trọng:** class này không được gắn `@Transactional` vì:

- Test chuẩn bị job ở transaction đã commit để các worker threads khác nhìn thấy.
- `claimOne` và `markDone` dùng Spring-managed transactions riêng.
- Một test-managed transaction làm dữ liệu `READY` chưa commit có thể khiến worker không claim được.

Trong suite thực, cleanup nên dùng `try/finally` hoặc extension sở hữu resources; `@AfterEach` phải được tổ chức sao cho luôn tắt server ngay cả khi DELETE DB thất bại. Khi test chạy song song, nên cấp database/schema riêng hoặc cấu hình scheduling của suite để `claimOne()` không ăn các jobs của test khác.

### 11.2. Không chia sẻ `MockWebServer` request queue giữa các test

Server mới mỗi JUnit method và port động giúp không dính request từ test trước. Trong một test có hai workers đồng thời, **dùng chung đúng một server** để quan sát hai attempts. `takeRequest(timeout)` trả RecordedRequest mà server đã nhận; nó giúp assert header/body thực thay vì chỉ `verify(mockClient).send()`.

### 11.3. Làm sao biết một bài test đã thật sự dùng transaction và SQL?

Trước khi chạy concurrency test, có thể assert:

```java
UUID jobId = UUID.randomUUID();
UUID invoiceId = UUID.randomUUID();
String key = "invoice:" + invoiceId + ":issued-email";

insertReadyJob(jobId, invoiceId, key);

Long count = jdbc.queryForObject("""
        SELECT count(*)
        FROM delivery_jobs
        WHERE job_id = ? AND state = 'READY'
        """, Long.class, jobId);
assertThat(count).isEqualTo(1L);
```

Đây là dữ liệu được ghi vào PostgreSQL Testcontainers thật, không phải một Mockito stub. Nếu context khởi động với datasource khác hoặc migration không chạy, test phải thất bại rõ thay vì dùng in-memory DB “đủ gần” rồi bỏ qua SQL locking của production.

## 12. Integration test A: hai workers tranh một job

Test sau dùng hai threads có tín hiệu bắt đầu chung. Nó không dùng `Thread.sleep` để hy vọng hai requests trùng thời gian.

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void twoWorkersCannotClaimSameReadyJob()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String businessKey =
            "invoice:" + invoiceId + ":issued-email";
    insertReadyJob(jobId, invoiceId, businessKey);

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Optional<ClaimedJob>> attempt = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Test start gate timed out");
        }
        return leases.claimOne();
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Optional<ClaimedJob>> first =
                pool.submit(attempt);
        Future<Optional<ClaimedJob>> second =
                pool.submit(attempt);

        assertThat(ready.await(5, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        Optional<ClaimedJob> a =
                first.get(10, TimeUnit.SECONDS);
        Optional<ClaimedJob> b =
                second.get(10, TimeUnit.SECONDS);

        assertThat(
                (a.isPresent() ? 1 : 0)
                        + (b.isPresent() ? 1 : 0))
                .isEqualTo(1);

        ClaimedJob winner = a.orElseGet(b::get);
        assertThat(winner.jobId()).isEqualTo(jobId);
        assertThat(winner.leaseGeneration())
                .isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                5, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Ý nghĩa:** cả hai threads thực hiện `claimOne` vào cùng PostgreSQL. Unique row lock + conditional update khiến chỉ một có ownership hợp lệ; worker kia trả empty. Các deadlines trên latch/futures ngăn test treo vô hạn, còn `finally` giải phóng threads kể cả khi assertion fail.

**Giới hạn:** trong môi trường test rất nhanh, hai attempts có thể không “đúng một nanosecond”; tuy vậy cả hai được mở từ cùng start gate và kiểm tra ownership trực tiếp trên DB thật. Để tái hiện kịch bản lock contention sâu hơn, có thể giữ một transaction test ở thời điểm row lock được lấy bằng hook/latch ở test harness hoặc dùng PostgreSQL lock diagnostics, không dùng ngủ ngẫu nhiên.

**Không kết luận** “provider được gọi một lần” từ test A vì ở đây ta chưa gọi provider. Đây là bằng chứng của **atomic claim**, một điều kiện cần nhưng chưa đủ để tránh duplicate business effect.

### 12.1. Hai enqueue calls cùng business key

Thử đồng thời hai API calls hoặc hai enqueue service calls có cùng `job_type/business_key`. Expected DB state:

```sql
SELECT count(*)
FROM delivery_jobs
WHERE job_type = 'INVOICE_ISSUED_NOTICE'
  AND business_key = :businessKey;
-- Kỳ vọng đúng 1 row.
```

Để phát hiện race check-then-insert, dùng start latch như test claim nhưng chạy **hai INSERT ... ON CONFLICT DO NOTHING**. Assert affected row counts cộng lại = 1 và DB row count = 1. Cũng kiểm tra retry cùng key nhưng payload/invoice ID khác phải bị phát hiện theo conflict policy, không lặng lẽ coi hai nội dung mâu thuẫn là một yêu cầu hợp lệ.

## 13. Integration test B: worker hết lease không được ghi DONE

Không chờ 30 giây thật để lease hết hạn trong CI. Test có thể **inject trạng thái lease expired trực tiếp vào DB fixture** rồi thử claim lại, bởi điều cần chứng minh là **SQL ownership condition**.

```java
@Test
void staleWorkerCannotFinalizeAfterAnotherClaim()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    insertReadyJob(
            jobId, invoiceId,
            "invoice:" + invoiceId + ":issued-email");

    ClaimedJob oldOwner = leases.claimOne().orElseThrow();

    // Fault injection có chủ đích: mô phỏng thời điểm
    // lease của worker A đã hết, không ngủ 30 giây.
    jdbc.update("""
            UPDATE delivery_jobs
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE job_id = ?
            """, jobId);

    ClaimedJob newOwner = leases.claimOne().orElseThrow();

    assertThat(newOwner.jobId()).isEqualTo(jobId);
    assertThat(newOwner.leaseToken())
            .isNotEqualTo(oldOwner.leaseToken());
    assertThat(newOwner.leaseGeneration())
            .isEqualTo(oldOwner.leaseGeneration() + 1);

    assertThat(leases.markDone(oldOwner))
            .isFalse();
    assertThat(leases.markDone(newOwner))
            .isTrue();

    String state = jdbc.queryForObject("""
            SELECT state
            FROM delivery_jobs
            WHERE job_id = ?
            """, String.class, jobId);
    assertThat(state).isEqualTo("DONE");
}
```

Kết luận: generation/token cũ không thể finalize row sau khi bị claim lại; owner mới có thể finalize. **Chưa chứng minh** stale owner bị chặn gửi HTTP. Nếu worker A đã gửi POST trước/hoặc sau lease expiry, provider vẫn có thể nhìn thấy attempt đó; cần test idempotency/fencing ở đích.

### 13.1. Kiểm thử renew lease

Nếu ứng dụng có `renewLease`:

```text
Given token A, generation 1 đang hợp lệ:
  renewLease(A,1) -> affected rows = 1.
Sau khi B reclaim và generation = 2:
  renewLease(A,1) -> affected rows = 0.
  renewLease(B,2) -> affected rows = 1.
```

Đừng chỉ kiểm tra “timestamp lease tăng” mà không kiểm tra **đúng owner**. Có thể dùng query SQL/DB clock controlled fixture thay vì đợi real time. Khi cần đo timeout thật, đặt test riêng với deadline nhỏ có kiểm soát và bảo đảm môi trường không quá tải.

## 14. Integration test C: HTTP request thực và stable idempotency key

MockWebServer có thể trả 202 và ghi request. Worker `runOne` phải claim, gửi HTTP, mark DONE.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

@Test
void singleJobSendsOneCorrectHttpAttempt()
        throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String key = "invoice:" + invoiceId + ":issued-email";

    insertReadyJob(jobId, invoiceId, key);
    provider.enqueue(new MockResponse()
            .setResponseCode(202));

    assertThat(worker.runOne()).isTrue();
    assertThat(worker.runOne()).isFalse();

    RecordedRequest request =
            provider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/notifications");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo(key);
    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");

    var json = new com.fasterxml.jackson.databind
            .ObjectMapper()
            .readTree(request.getBody().readUtf8());
    assertThat(json.path("invoiceId").asText())
            .isEqualTo(invoiceId.toString());
    assertThat(json.path("template").asText())
            .isEqualTo("INVOICE_ISSUED");

    assertThat(provider.getRequestCount()).isEqualTo(1);

    String finalState = jdbc.queryForObject("""
            SELECT state FROM delivery_jobs
            WHERE job_id = ?
            """, String.class, jobId);
    assertThat(finalState).isEqualTo("DONE");
}
```

Ví dụ này kiểm tra **SDK/RestClient HTTP adapter thực**, key, body, số attempts và DB finalize. Nó chưa kiểm chứng provider cloud thật có dedup theo header: MockWebServer mặc định chỉ trả response theo queue, **không tự thực thi idempotency**. Muốn test kết quả business khi gửi lặp, cần một provider fake có semantics idempotency, hoặc contract/sandbox test ở provider thực.

### 14.1. Concurrent runOne có hai loại bằng chứng

Có thể chạy `worker.runOne()` đồng thời hai lần với start latch; stub server trả `202` cho mọi request, rồi assert:

```text
Two worker attempts
  -> Exactly one claim succeeds
  -> At most one HTTP request for the unexpired job
  -> DB row DONE with one business key
```

Nếu provider fake chỉ được enqueue **một** response, request trùng thứ hai có thể treo vì queue rỗng. Trong concurrency/failure tests, dùng một `Dispatcher` trả response hữu hạn cho mọi attempt và **đếm request thật**, tránh test “đỏ do stub hết response” thay vì phát hiện duplicate.

## 15. Integration test D: provider đã tạo effect, lần đầu trả lỗi, job retry

Đây là failure mode quan trọng nhất: **một effect được tạo bởi attempt A, nhưng worker chưa biết/không lưu được kết quả**. Sau khi retry, hệ thống phải không tạo effect thứ hai nếu contract yêu cầu một notification duy nhất.

### 15.1. Provider giả lập có state và idempotency semantics

`MockWebServer` chỉ ghi nhận request; nó không tự áp đặt idempotency. Ta tạo một `Dispatcher` **có state**:

- Mỗi POST có `Idempotency-Key`.
- Fake provider chỉ tăng `businessEffects` khi thấy key lần đầu.
- Lần đầu nó cố ý trả 503 **sau khi mô phỏng đã tạo effect**.
- Lần sau với cùng key trả 202 nhưng không tăng effect.

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.springframework.web.client.RestClientResponseException;

import static org.assertj.core.api.Assertions.*;

@Test
void retryAfterAmbiguousFailureDoesNotRepeatBusinessEffect()
        throws Exception {

    UUID invoiceId = UUID.randomUUID();
    UUID jobId = UUID.randomUUID();
    String businessKey =
            "invoice:" + invoiceId + ":issued-email";
    insertReadyJob(jobId, invoiceId, businessKey);

    Set<String> seenKeys =
            ConcurrentHashMap.newKeySet();
    AtomicInteger httpAttempts = new AtomicInteger();
    AtomicInteger businessEffects = new AtomicInteger();

    provider.setDispatcher(new Dispatcher() {
        @Override
        public MockResponse dispatch(RecordedRequest request) {
            String key =
                    request.getHeader("Idempotency-Key");
            if (key != null && seenKeys.add(key)) {
                businessEffects.incrementAndGet();
            }

            int attempt = httpAttempts.incrementAndGet();
            return new MockResponse()
                    .setResponseCode(attempt == 1 ? 503 : 202);
        }
    });

    // Effect được provider giả lập ghi nhận nhưng request trả 503.
    assertThatThrownBy(() -> worker.runOne())
            .isInstanceOf(RestClientResponseException.class);
    assertThat(businessEffects.get()).isEqualTo(1);

    // Crash/recovery fixture: DB vẫn RUNNING và lease hết hạn.
    jdbc.update("""
            UPDATE delivery_jobs
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE job_id = ?
            """, jobId);

    assertThat(worker.runOne()).isTrue();

    RecordedRequest first =
            provider.takeRequest(3, TimeUnit.SECONDS);
    RecordedRequest second =
            provider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(first).isNotNull();
    assertThat(second).isNotNull();

    assertThat(first.getHeader("Idempotency-Key"))
            .isEqualTo(businessKey);
    assertThat(second.getHeader("Idempotency-Key"))
            .isEqualTo(businessKey);
    assertThat(first.getMethod()).isEqualTo("POST");
    assertThat(second.getMethod()).isEqualTo("POST");

    var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
    assertThat(mapper.readTree(first.getBody().readUtf8()))
            .isEqualTo(
                    mapper.readTree(second.getBody().readUtf8()));

    assertThat(httpAttempts.get()).isEqualTo(2);
    assertThat(provider.getRequestCount()).isEqualTo(2);
    assertThat(businessEffects.get()).isEqualTo(1);

    String state = jdbc.queryForObject("""
            SELECT state FROM delivery_jobs WHERE job_id = ?
            """, String.class, jobId);
    assertThat(state).isEqualTo("DONE");
}
```

**Điều được chứng minh trong test:**

1. Worker attempt A đã gửi HTTP request thật tới mock provider.
2. Provider giả lập có business effect theo key, dù trả 503.
3. Lease hết hạn cho phép attempt B reclaim đúng cùng job.
4. Hai requests có cùng key và JSON payload nghiệp vụ tương đương.
5. Provider fake áp dụng effect đúng một lần nhờ key; DB cuối cùng là `DONE`.

**Điều chưa được chứng minh:** provider thật có hợp đồng idempotency, TTL dedup và cách xử lý 503 giống fake. Cần kiểm chứng hợp đồng provider/sandbox và xử lý production errors theo tài liệu chính thức. Nếu provider **không hỗ trợ** idempotency, bài test phải chuyển sang thiết kế khác (reconciliation/outcome unknown) chứ không lấy fake làm bằng chứng an toàn.

### 15.2. Thử key khác nhau để thấy nguy cơ

Một negative test trên **fake provider** có thể gửi hai requests cùng invoice nhưng dùng hai keys:

```text
Attempt A: Idempotency-Key = invoice:INV-42:notice:try-1
Attempt B: Idempotency-Key = invoice:INV-42:notice:try-2
```

Fake provider coi đó là hai operations: `businessEffects = 2`. Đó là lý do không được tạo `UUID.randomUUID()` làm idempotency key **ngay trước mỗi HTTP call**. Business key phải có nguồn gốc từ command/job cố định và được lưu bền vững.

### 15.3. “Exactly one request” và “exactly one effect” khác nhau

| Kịch bản | Số HTTP requests | Số provider effects mong muốn |
| --- | ---: | ---: |
| Một attempt thành công | 1 | 1 |
| Request đầu thực thi rồi response timeout, retry cùng key | 2 | 1 |
| Nhiều workers race, chỉ một claim thành công | 1 (khi lease còn hợp lệ) | 1 |
| Worker A stale gửi sau worker B | Có thể 2 | 1 nếu provider dedup/fencing đúng |
| Retry dùng key mới, provider coi là operation khác | 2 | **Có thể 2 — bug** |
| Không provider-side idempotency, effect outcome unknown | 2 | **Không thể bảo đảm** |

Nếu contract cho phép retry, test đòi **HTTP request count = 1 trong mọi tình huống** là quá chặt và thậm chí khuyến khích bỏ retry dẫn tới mất công việc. Hãy assert đúng **logical effect count** và quy tắc key.

## 16. Khi không có provider idempotency: reconcile thay vì gửi bừa

Một số hệ thống ngoài như email gateway cũ, dịch vụ fax hoặc API không có idempotency key không thể bảo đảm một lần effect qua retry đơn giản.

Tình huống:

```text
Worker: POST /send-email -> socket read timeout
Provider: có thể đã gửi email
Database: job RUNNING, chưa DONE
```

Lúc này ta **không biết outcome**. Có các hướng:

1. **Query receipt/status** theo `clientReference` nếu provider hỗ trợ.
2. Chuyển job sang `NEEDS_REVIEW` cho reconciliation/human review nếu duplicate không chấp nhận được.
3. Thiết kế một **business ledger**/outbound operation ID và xử lý callback xác nhận.
4. Chấp nhận duplicate trong nghiệp vụ nếu có sự đồng thuận rõ ràng (ví dụ gửi email nhắc thông tin có thể trùng), nhưng phải đo, cảnh báo và mô tả.
5. Chọn nhà cung cấp có idempotency support nếu side effect mang rủi ro cao (thu tiền, hoàn tiền, cấp quyền, gửi giao dịch).

Không thể chỉ đặt transaction PostgreSQL quanh HTTP call rồi giải quyết triệt để hai hệ độc lập. Không thể mặc định “timeout = provider chưa làm gì”, và không nên thay idempotency key để làm retry vượt qua một 409 conflict.

### 16.1. Reconciliation test nên kiểm tra quyết định nghiệp vụ

```text
Given: HTTP provider trả timeout, receipt chưa biết.
When:  Job retry policy đánh giá trạng thái.
Then:  Không tạo một key mới và gửi tùy tiện;
       job ghi outcome unknown/NEEDS_REVIEW;
       hệ thống có thể truy vấn receipt hoặc đưa vào queue review;
       không báo DONE khi chưa đủ bằng chứng.
```

Nếu provider trả “đã xử lý” với `clientReference`, job có thể mark `DONE` mà không gửi lại; nếu provider xác nhận chắc chắn “chưa xử lý”, có thể gửi request bằng **cùng business key** hoặc theo giao thức được cho phép. Nếu provider không hỗ trợ lookup/receipt, bài test chỉ chứng minh policy xử lý uncertainty, **không chứng minh exactly-once**.

### 16.2. Payment job là trường hợp cần đặc biệt cẩn trọng

Không dùng mô hình gửi email đơn giản rồi áp nguyên cho thanh toán. Payment cần reconciliation theo transaction ID, idempotency window/receipt, ledger và quy tắc compensate/refund; duplicate charge có hậu quả trực tiếp. Các bài test có side effect tài chính thật chỉ được chạy ở môi trường sandbox được kiểm soát, không dùng thẻ/tài khoản production.

## 17. Kafka message, outbox và job queue có thể trùng ở nhiều tầng

Một hệ thống có thể dùng:

```mermaid
flowchart LR
    API["API / Invoice issue"] --> DB[("PostgreSQL invoice + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> KAF[("Kafka: invoice.issued")]
    KAF --> CON["Consumer: enqueue notification job"]
    CON --> JOB[("delivery_jobs unique business key")]
    JOB --> W["Scheduled worker"]
    W --> HTTP["HTTP provider + idempotency key"]
```

Ở mỗi đoạn có nguồn duplicate riêng:

- API có thể phát hành command lặp do client timeout.
- Outbox có thể publish lại sau Kafka ACK nhưng trước khi ghi `published_at`.
- Kafka có thể redeliver khi DB commit thành công nhưng consumer offset chưa commit.
- Consumer có thể enqueue lại job.
- Scheduler nhiều replicas tranh job.
- Worker có thể retry sau lease expiry.
- HTTP SDK hoặc tầng orchestration có thể gửi lại request.

**Mỗi ranh giới cần một bất biến rõ**, không chỉ hy vọng “Kafka configured exactly-once” là đủ.

### 17.1. Consumer enqueue phải idempotent

Một consumer nhận:

```json
{
  "eventId": "a194...-event",
  "invoiceId": "d92e...-invoice",
  "eventType": "INVOICE_ISSUED"
}
```

có thể map thành `businessKey = "invoice:" + invoiceId + ":issued-email"` và gọi `INSERT ... ON CONFLICT DO NOTHING`. Nếu cùng event được giao lại, job table vẫn có một row. Nếu event ID khác nhau nhưng cả hai diễn đạt **cùng business operation**, unique business key vẫn giúp dedup; chỉ unique eventId đôi khi không đủ.

Ngược lại, một email reminder mỗi tháng là operation khác: key cần gồm tháng/kỳ/phiên bản rule. **Không dedup nhầm** các tác vụ hợp lệ khác nhau bằng một key quá rộng.

### 17.2. Transactional outbox và marker phải đúng boundary

Ghi invoice `ISSUED` và event `INVOICE_ISSUED` cùng một DB transaction bảo đảm không commit invoice mà thiếu ý định publish tương ứng, nếu schema/service triển khai đúng. Nhưng **không có atomic commit** giữa PostgreSQL và Kafka chỉ vì dùng outbox. Redelivery phải được xử lý bằng consumer idempotency/unique business key.

Khi test:

1. Dùng PostgreSQL Testcontainers, gọi service thông qua Spring proxy, commit command transaction.
2. Kiểm tra invoice + outbox cùng tồn tại.
3. Dùng Kafka Testcontainers khi muốn kiểm chứng producer/broker/consumer thực.
4. Gửi lại cùng event/payload với test-controlled producer hoặc fault injection.
5. Kiểm tra **job row count = 1** theo business key, không chỉ consumer offset.
6. Chạy worker và kiểm tra provider logical effect count = 1 theo idempotency key.

Không khởi động Kafka Testcontainers chỉ để kiểm tra `FOR UPDATE SKIP LOCKED` của PostgreSQL; giới hạn test ở ranh giới cần thiết để giữ CI nhanh và ít flaky.

### 17.3. Đừng đặt processed-event marker trước side effect rồi gọi là safe

Nếu consumer/job ghi:

```text
processed_events[eventId] = true (commit)
  -> gọi HTTP provider
  -> crash
```

thì redelivery thấy marker và bỏ qua event dù provider có thể **chưa thực hiện** effect. Ngược lại, ghi marker sau effect lại có cửa sổ crash khiến effect bị gọi lại. Local dedup DB một mình không giải quyết được external effect; cần outbox/receipt/idempotency hoặc reconciliation ở đúng boundary.

Nếu side effect chỉ là một DB update **trong cùng PostgreSQL transaction** với `processed_events`, có thể đặt dedup marker và update trong một transaction để chống apply lặp. Nhưng không được suy điều đó chuyển nguyên vẹn sang HTTP/email/payment.

## 18. So sánh các công cụ: database claim, ShedLock, Quartz và CronJob

| Kỹ thuật | Mục tiêu phù hợp | Giới hạn quan trọng |
| --- | --- | --- |
| `synchronized`/`ReentrantLock` | Đảm bảo một thread trong một JVM | Không khóa giữa nhiều replicas/JVM. |
| PostgreSQL `FOR UPDATE SKIP LOCKED` + lease | Phân phối hàng job rows cho nhiều workers, recovery khi crash | Cần token/generation, heartbeat, retry; không tự idempotent HTTP effect. |
| PostgreSQL advisory locks | Khóa theo key với DB session/transaction semantics | Phải quản lý connection/lock ownership; tự nó không cung cấp durable job state. |
| ShedLock với shared store | Hạn chế các instance cùng chạy **một scheduled method** tại một thời điểm | Không bảo đảm mọi job item chỉ xử lý một lần hoặc side effect exactly-once; lease/lockAtMostFor cần đúng. |
| Quartz JDBC clustered JobStore | Lịch phức tạp, persisted triggers và điều phối cluster | Cấu hình cluster/misfire/recovery phải đúng; effect idempotency vẫn cần. |
| Kubernetes CronJob `concurrencyPolicy: Forbid` | Tránh chồng lấp active Jobs thuộc **CronJob đó** theo controller semantics | Không phải distributed lock xuyên nhiều CronJobs/apps; missed/retried Jobs vẫn có thể xảy ra. |
| Kafka consumer group | Phân chia partitions giữa consumers trong một group | Redelivery/offset commit vs DB/HTTP effect không tự atomic. |
| Redis lease/lock | Coordination khi được thiết kế với ownership/timeouts | Lease expiry, stale owner, clock/failover và fencing vẫn cần xem xét. |

### 18.1. ShedLock bảo vệ trigger, không thay business unique constraint

Ví dụ một số dự án dùng `@SchedulerLock` để giảm khả năng hai replicas chạy cùng scheduled callback. Nó phù hợp khi muốn **chỉ một instance quét bảng job tại một thời điểm**. Nhưng:

```text
T0: instance A có lock, gọi provider thành công
T1: A crash trước mark DONE
T2: lock hết hạn, B chạy callback
T3: B gọi provider lại
```

Vì vậy dù có ShedLock vẫn cần business idempotency cho effect. Test cần đo cả lock concurrency và retry-after-crash; không chỉ assert callback `@Scheduled` của A xuất hiện một lần trong logs.

### 18.2. Quartz clustering không phải “no duplicates guaranteed”

Quartz JDBC job store có persistence, trigger/misfire/recovery mechanisms, nhưng callback chứa external side effect vẫn có thể gặp unknown outcome nếu process chết sau side effect trước khi ghi trạng thái job. Kiểm thử phải xác định scheduler-specific semantics và thêm business key/dedup ở ranh giới hiệu ứng.

### 18.3. Kubernetes CronJob và hai cấp trùng

`concurrencyPolicy: Forbid` trên một CronJob không có nghĩa cả hệ thống chỉ có một worker: một deployment riêng, CronJob khác, manual Job hoặc retry cùng business ID vẫn có thể thực thi. Theo thiết kế Kubernetes CronJob, lịch có thể bị bỏ lỡ hoặc tạo nhiều Job trong một số điều kiện; job logic nên idempotent.

**Lựa chọn kiến trúc:** một lịch chỉ gửi “tick/scan”, còn business uniqueness ở DB, thường dễ kiểm chứng hơn việc dựa hoàn toàn vào số lượng scheduler pods. Nếu workload có nhiều jobs đồng thời, lease/`SKIP LOCKED` cũng giúp phân phối công việc thay vì khóa một callback toàn cục quá lâu.

## 19. Retry policy: không chỉ có READY và DONE

Một job có thể gặp nhiều lỗi, và không phải lỗi nào cũng nên retry:

| Loại lỗi | Ví dụ | Xử lý thường phù hợp |
| --- | --- | --- |
| Validation lỗi cố định | Invoice ID không tồn tại, payload trái schema | `DEAD`/operator review; không retry cùng payload mãi. |
| Provider từ chối vĩnh viễn | 400/422 business rule rejection | Ghi error category/receipt, sửa dữ liệu trước khi retry. |
| Rate limit/transient | 429, 503, ngắt kết nối ngắn | Retry có giới hạn và backoff/jitter; key giữ nguyên. |
| Outcome HTTP không rõ | Read timeout hoặc process crash sau POST | Reconcile theo operation key; retry chỉ nếu provider idempotent. |
| Mất lease | Another worker reclaim generation | Không mark DONE bằng token cũ; tránh phát thao tác mới. |
| Poison job sau nhiều lần thử | Luôn fail vì cùng một bug/schema version | `DEAD` hoặc `NEEDS_REVIEW` + alert, không hot loop. |
| Database unavailable | Claim/mark DONE không commit | Không báo completed; retry infrastructure và quan sát DB health. |

### 19.1. Release job có điều kiện và delay

Nếu provider hỗ trợ idempotency và lỗi được phân loại retryable, có thể release/reschedule claim hiện tại. Ví dụ dùng PostgreSQL:

```sql
UPDATE delivery_jobs
SET state = 'READY',
    run_at = clock_timestamp() + INTERVAL '5 seconds',
    lease_token = NULL,
    lease_until = NULL,
    last_error_category = 'PROVIDER_TRANSIENT',
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_token = :token
  AND lease_generation = :generation
  AND lease_until > clock_timestamp();
```

**Quan trọng:** chỉ coi release thành công khi affected rows = 1. Nếu worker cũ mất lease, nó không được chuyển job mà worker mới đang sở hữu về READY. Khi attempt >= max, cập nhật `DEAD` hoặc `NEEDS_REVIEW` theo business rule (vẫn dùng điều kiện ownership tương tự).

Trong thực tế, đừng hardcode mọi retry là 5 giây. Chọn exponential backoff có giới hạn, jitter tránh thundering herd, tôn trọng `Retry-After` khi provider có cung cấp; ghi `next_attempt_at`/`run_at` bền vững ở DB. **Backoff là delay giữa attempts**, không thay thế xử lý duplicate.

### 19.2. Stable payload cũng quan trọng như stable key

Provider có thể từ chối `Idempotency-Key: K` nếu request mới có nội dung khác với request trước. Đừng tự đọc invoice “hiện tại” mỗi retry rồi tạo email có nội dung đã đổi trong khi vẫn dùng key K mà không có policy:

```text
Attempt 1: key K, invoice total = 100
Attempt 2: key K, invoice total = 200
```

Giải pháp thường là lưu **outbound payload snapshot/hash** khi tạo job hoặc reference đến **version** của invoice được định nghĩa, sau đó retry cùng operation với cùng nội dung. Nếu invoice được sửa và cần thông báo mới, tạo business operation mới có revision/idempotency key khác.

Test nên cố ý thay đổi invoice trong DB giữa hai attempts và assert worker vẫn gửi payload snapshot đã được phê duyệt, hoặc **từ chối/reconcile** theo contract. Một fake provider nên trả 409 khi cùng key nhưng payload không tương đương để phát hiện bug thay vì im lặng dedup mọi thứ.

### 19.3. Retry count và điều kiện terminal

Không chỉ tăng `attempt` rồi để job bị claim mãi. Ví dụ:

```text
Max attempts: 5
Attempt 1: 503 -> READY after 1s
Attempt 2: 503 -> READY after 2s
Attempt 3: timeout unknown -> reconcile first
Attempt 4: 429 -> READY after Retry-After/backoff
Attempt 5: permanent failure -> NEEDS_REVIEW / DEAD + alert
```

Đây là bảng ví dụ, không phải policy cố định cho mọi dịch vụ. Khi business side effect nhạy cảm, không nên tự động thử đủ năm lần sau **unknown outcome** nếu provider không có idempotency. Một số lỗi phải rẽ sang reconciliation ngay thay vì tiếp tục attempts.

### 19.4. Tách lỗi công việc với lỗi scheduler

Một job lỗi validation không nên làm toàn bộ scheduler dừng vĩnh viễn. Ngược lại, database schema lỗi hoặc credentials provider sai cho **mọi** job là lỗi hạ tầng/cấu hình, cần alert, rate-limit retry, không tạo storm hàng chục nghìn requests. `@Scheduled` method cũng cần exception handling/observability ở phạm vi thích hợp; một callback ném exception có thể được framework ghi log rồi trigger lại tùy scheduler/error handler, không nên dựa vào default chưa kiểm chứng.

## 20. Đặt điều kiện chờ có giới hạn khi job chạy async

Một integration test job nền thường cần chờ state hội tụ:

```text
Enqueue -> scheduled scan -> claim -> HTTP -> mark DONE
```

**Không nên:**

```java
enqueueJob(invoiceId);
Thread.sleep(3_000);
assertThat(jobState(invoiceId)).isEqualTo("DONE");
```

Vì nếu job hoàn tất sau 20 ms thì lãng phí 3 giây; nếu CI chậm 3,1 giây thì flaky; nếu provider treo, không có diagnostic về state trước timeout.

### 20.1. Awaitility với condition nghiệp vụ cụ thể

```java
import java.time.Duration;
import static org.awaitility.Awaitility.await;

await("invoice notification " + businessKey)
        .atMost(Duration.ofSeconds(15))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String state = jdbc.queryForObject("""
                    SELECT state
                    FROM delivery_jobs
                    WHERE job_type = 'INVOICE_ISSUED_NOTICE'
                      AND business_key = ?
                    """, String.class, businessKey);

            assertThat(state).isEqualTo("DONE");
            assertThat(providerEffects.get()).isEqualTo(1);
        });
```

Snippet giả định scheduler/worker được thực sự kích hoạt ở background, `providerEffects` là **test probe** đếm logical effect của fake provider, và các imports/beans đã có. `untilAsserted` đọc trạng thái từ PostgreSQL thật và đếm business effects, thay vì chỉ nhìn callback count.

**Cẩn thận:** một condition `DONE && effects=1` pass tại một thời điểm không bảo đảm effect thứ hai sẽ không xuất hiện **sau** đó nếu stale worker còn chạy. Với kịch bản duplicate race, phải **xác nhận cả hai attempts đã hoàn tất/rejected** rồi mới assert final count; hoặc kiểm tra invariant trong một cửa sổ được kiểm soát và ràng buộc dedup ở provider/DB. Không suy “một snapshot có count=1” thành chứng minh vĩnh viễn.

### 20.2. Không poll bằng action có side effect

Sai:

```java
await().untilAsserted(() -> {
    worker.runOne(); // Có thể gửi HTTP một lần mỗi poll!
    assertThat(jobState(invoiceId)).isEqualTo("DONE");
});
```

Đúng: thực hiện **trigger một lần**, sau đó condition chỉ đọc:

```java
enqueueJobOnce(invoiceId);
triggerWorkerOnceOrStartScheduler();

await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
                assertThat(jobState(invoiceId))
                        .isEqualTo("DONE"));
```

Polling supplier không nên enqueue job, retry HTTP, gửi Kafka hay tăng counter. Nếu action được gọi nhiều lần, chính test có thể tạo duplicate mà sau đó lại báo là bug của scheduler.

### 20.3. Fail-fast khi đã có lỗi terminal

Nếu job đã chuyển `DEAD`/`NEEDS_REVIEW`, tiếp tục đợi `DONE` đến hết 15 giây chỉ kéo dài thời gian debug. Với Awaitility hỗ trợ `failFast`:

```java
await("notification job " + jobId)
        .atMost(Duration.ofSeconds(15))
        .failFast("terminal job state", () -> {
            String state = readJobState(jobId);
            return state.equals("DEAD")
                    || state.equals("NEEDS_REVIEW");
        })
        .untilAsserted(() ->
                assertThat(readJobState(jobId))
                        .isEqualTo("DONE"));
```

Đây là ví dụ với helper `readJobState` và version Awaitility có `failFast(String, Callable<Boolean>)`. Không coi một lỗi 503 đang được retry là terminal nếu policy còn cho phép hồi phục; phân loại state trước khi fail-fast.

### 20.4. Timeout của test không phải chứng cứ job mất vĩnh viễn

Nếu `atMost(15s)` hết hạn, chắc chắn **predicate chưa được quan sát đúng trong 15 giây**. Có thể worker sẽ hoàn thành ở giây 16, có thể job đã `DEAD`, provider timeout, lease đang hết hạn hoặc scheduler hoàn toàn chưa chạy. Timeout là **failure của tiêu chí test/CI**, không tự chứng minh exactly-once sai hoặc job mất vĩnh viễn.

Khi kết luận performance/SLO, cần đo nhiều samples dưới tải xác định; một test hội tụ trước 15 giây không chứng minh p99 production nhỏ hơn 15 giây. Functional correctness và latency SLO nên có phép đo/gate riêng.

## 21. Mô phỏng lỗi xác định thay vì phụ thuộc timing

| Fault cần tái hiện | Injection có kiểm soát | Assertion có ý nghĩa |
| --- | --- | --- |
| Hai workers claim cùng lúc | `CountDownLatch` start gate và two-thread pool | Chỉ một claim thành công. |
| Lease cũ hết hạn | SQL đặt `lease_until` về quá khứ trên test row | New generation thắng, stale owner không mark DONE. |
| Provider nhận effect nhưng response lỗi | MockWebServer Dispatcher cập nhật effect ledger rồi trả 503 | Hai attempts cùng key, một business effect. |
| Crash sau HTTP trước DB finalization | Test hook/exception sau provider call trước `markDone` | Reclaim/retry không tạo effect trùng và final state có thể reconcile. |
| Job chạy quá lease duration | Gate giữ worker A, force lease expire, cho B claim, release A | Old token không ghi DB; provider dedup/fencing kiểm soát effect. |
| DB mark DONE thất bại | Fault ở transaction B, không fault ở HTTP | Job không được đánh dấu DONE sai; retry cùng key an toàn. |
| Duplicate Kafka message | Phát cùng eventId/business operation hai lần qua broker thực | Một job row, một logical external effect. |
| Scheduler disabled trong test | Property `invoice.jobs.scheduler-enabled=false` | Test gọi worker có chủ đích, không có trigger ngẫu nhiên. |
| Provider 429/503 tạm | Stub HTTP responses theo attempts + backoff clock/hook | Retry bounded, không đổi key/payload. |
| Provider 400/422 vĩnh viễn | Stub trả permanent rejection | Job chuyển state terminal, không hot retry. |

### 21.1. Kiểm thử crash sau side effect

Tình huống:

```text
Given: job READY; mock provider lưu effect theo key K.
When:  A claim, gọi HTTP; provider lưu effect;
       test fault hook ném exception trước khi A mark DONE.
Then:  DB chưa DONE, và effect count đã là 1.
When:  Lease hết hạn; B reclaim, retry với cùng K.
Then:  Provider effect count vẫn 1, DB cuối cùng DONE
       hoặc NEEDS_REVIEW theo policy.
```

**Điểm khác với mock status 503:** fault hook sau HTTP success giúp mô phỏng DB failure/process death đúng vị trí. Không nhất thiết phải kill JVM thật trong mỗi PR; một số integration tests có fault hook xác định, còn restart/resilience test ở pipeline riêng kiểm chứng process-level recovery.

### 21.2. Bằng chứng rằng cả hai attempts thực sự đã tới boundary

Nếu test chỉ assert provider effect count = 1 ngay sau khi gửi request thứ hai, consumer/HTTP async có thể chưa kịp xử lý nó. Với fake provider, chờ đủ **request journal entries** hoặc `CountDownLatch(2)` trong dispatcher cho biết cả hai attempts đã đi qua handler, rồi mới assert effect count. Đừng dùng `Thread.sleep(100)` để “hy vọng đã đủ”.

### 21.3. Inject lỗi SQL đúng nơi

Muốn test transaction rollback:

- Dùng PostgreSQL thật và constraint/trigger test có thể gây failure ở `markDone`.
- Xác minh transaction claim vẫn đã commit nhưng finalize chưa commit.
- Kiểm tra recovery dựa trên lease/token, không tự cho phép stale owner update.
- Nếu dùng test hook ném lỗi, hook phải nằm **giữa các boundary rõ ràng**, không vô tình bỏ qua code cần kiểm chứng.

Không bọc JUnit test trong một `@Transactional` outer rồi suy rollback ở cuối tương đương crash production; điều đó thay đổi transaction topology và visibility cho worker threads.

## 22. Cô lập fixture và tránh flaky trên CI

Một bộ test nhiều threads, PostgreSQL, Kafka và HTTP fake có thể flaky nếu chia sẻ state không được kiểm soát.

### 22.1. Những loại state phải cô lập

| State | Cách cô lập | Dấu hiệu nhiễm bẩn |
| --- | --- | --- |
| `delivery_jobs` rows | UUID `job_id` và unique `business_key` cho mỗi test | `claimOne` lấy job của test khác. |
| Mock provider | Server mới mỗi test, port động | Request count đã >0 trước khi test bắt đầu. |
| Provider idempotency ledger | `ConcurrentHashMap.newKeySet` mới cho test | Key của test khác bị coi là duplicate. |
| Lease/clock state | PostgreSQL clock và SQL fault injection theo jobId | Test chờ lease hết hạn ngoài ý muốn. |
| Scheduler bean | Tắt tự động trong deterministic tests | Background callback claim trước khi test điều khiển. |
| Kafka topics/consumer groups | Group/topic/IDs riêng hoặc container per suite | Offset và events cũ làm enqueue trùng. |
| Spring context cache | Đảm bảo bean/client không giữ endpoint stub đã shutdown | Connection refused tới port cũ. |
| ExecutorService/test threads | Shutdown, await termination, release latches trong `finally` | Test sau bị worker cũ tác động. |

### 22.2. Không dựa vào test order

Test B không nên giả định test A đã đưa một job về DONE. Mỗi test tạo job/business key độc lập; cleanup theo **những ID mà test sở hữu**. Với job worker `claimOne()` không có filter ID, các test trong cùng database dùng chung nên chạy tuần tự hoặc cấp schema/database riêng để ngăn claim jobs của nhau.

Trong production, worker chủ ý claim bất kỳ due job nào. **Không đổi production SQL để giới hạn jobId của một test** nếu không cần; isolation thuộc test harness/database ownership. Ngược lại, nếu cần filter work type/shard thực trong production, nó phải là một phần contract và có test.

### 22.3. Không dùng `Thread.sleep` để tạo race

`Thread.sleep(20)` rồi khởi động worker thứ hai **không đảm bảo** worker đầu đã claim row. Dùng:

- Latch/barrier báo worker đã đến điểm cụ thể.
- Query trạng thái DB nếu checkpoint đã được commit.
- Test-only hook đặt trước/giữa các bước cần race.
- SQL fault injection `lease_until` cho kịch bản expiry.
- Tất cả waits có deadline hữu hạn.

Nếu cần giữ row lock trong một transaction để thử `SKIP LOCKED`, dùng test transaction/session riêng có latch và `try/finally` release, tránh giữ lock qua cả suite.

### 22.4. Không dùng credentials hoặc tác dụng phụ thật

Gửi email/SMS/payment thật chỉ để kiểm tra duplicate là không an toàn với dữ liệu người dùng và rất khó cleanup. Trong PR, dùng local fake provider có HTTP protocol và effect ledger. Với cloud sandbox, dùng tài khoản và recipients giả, giới hạn rate/quota, secrets từ vault, không xuất body/token vào CI logs.

## 23. Observability và vận hành: phát hiện job bị kẹt

Một hệ thống có thể “không gửi trùng” nhưng **không gửi gì cả** vì job `RUNNING` kẹt. Bất biến cần cả safety và liveness:

- **Safety:** một business key không tạo hai tác dụng phụ không được phép.
- **Liveness:** job hợp lệ cuối cùng đạt DONE hoặc terminal/review state có thể xử lý.

Theo dõi:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `ready_jobs_count` | Số công việc đến hạn đang chờ. |
| `oldest_ready_age_seconds` | Mức backlog/lateness của scheduler. |
| `expired_running_leases_count` | Workers chết/chậm hoặc heartbeat lỗi. |
| `claim_conflict/empty_claim` | Cạnh tranh/không có work, cần diễn giải theo traffic. |
| `attempts_per_business_key` | Retry bất thường, khả năng provider/network lỗi. |
| `jobs_done / dead / needs_review` | Outcome vận hành, terminal failure. |
| `provider_retry_statuses` | 429/503/timeout trend và backoff efficiency. |
| `duplicate_requests_deduplicated` | Provider đã nhận nhiều attempts nhưng một logical effect. |
| `lease_lost_after_effect` | Cửa sổ stale worker, cần reconciliation/điều chỉnh TTL. |
| `job_duration_seconds` | Thời gian xử lý, chọn lease/timeout và SLO. |

Không đưa raw invoice/customer email vào metric labels vì gây cardinality cao và lộ dữ liệu. Dùng job type/error category làm labels, correlation/job ID trong logs hoặc tracing có retention/permissions phù hợp.

### 23.1. Bằng chứng nên giữ khi test lỗi

```text
Test:             InvoiceJobIntegrationIT.retryAfterAmbiguousFailure...
Business key:     invoice:<test-uuid>:issued-email
Job state:        RUNNING / DONE / DEAD
Attempt count:    2
Lease generation: 2
Lease token:      <masked>
DB updated rows:  <claim/finalize counts>
HTTP attempts:    2
Provider effects: 1 (test fake ledger)
Last response:    503 then 202
Elapsed wait:     <observed time>
Infrastructure:   PostgreSQLContainer, MockWebServer, Spring/JUnit version
```

Đây là **mẫu log**, không phải kết quả một CI run đã được thực hiện. Không log bearer tokens, provider API keys, payment details, raw customer addresses hay toàn bộ HTTP payload chứa PII. Khi cần đối chiếu request, dùng fixture giả, request ID và digest/hash phù hợp.

### 23.2. Khả năng tự phục hồi cũng cần kiểm chứng

Nếu worker chết sau claim, lease expiry cho phép reclaim nhưng có thể bị giới hạn max attempts. Nếu `NEEDS_REVIEW` tăng, hệ thống cần dashboard/operator workflow. Nếu job đã DONE nhưng business operation chưa có receipt, có thể cần audit/reconciliation job riêng. Điều này nên xuất hiện trong test matrix và alerting, thay vì coi mọi job `DONE` là bằng chứng người nhận đã nhận thành công.

## 24. Ma trận chẩn đoán khi integration test job bị đỏ

| Triệu chứng | Khả năng cao | Bằng chứng cần thu |
| --- | --- | --- |
| Hai workers cùng claim một `READY` row | SELECT và UPDATE rời transaction; không khóa row; SQL thiếu condition | Claimed jobIds/tokens, PostgreSQL locks/transactions, SQL/row counts. |
| Test claim không tìm thấy job | Test-managed transaction chưa commit; row `run_at` tương lai; poller khác đã claim | DB state/`run_at`, transaction boundary, scheduler enabled flag. |
| Worker A có thể mark DONE sau khi B reclaim | Finalization chỉ filter job ID; thiếu token/generation | Row count của stale markDone và generation thực. |
| Job `RUNNING` mãi | Worker crash/HTTP timeout, lease không expire hoặc bị renew sai | `lease_until`, heartbeat, attempt, worker health. |
| Lease bị reclaim dù A còn chạy | TTL ngắn so với p99 job duration, pause/GC/network delay | Event timeline và lease generation, HTTP attempt latency. |
| Hai HTTP requests, provider effect count 1 | At-least-once attempts + idempotency hoạt động | Stable key, request bodies tương đương, fake ledger. |
| Một HTTP request nhưng effect count 2 | Provider giả lập/ứng dụng tạo nhiều effects trong một call | Provider business journal, callback/server behavior. |
| Hai effects cho cùng invoice | Retry dùng key mới; provider không dedup; TTL dedup hết | Raw header **đã che**, key correlation, provider receipt. |
| Job bị retry vô hạn | Không có max attempts/backoff/terminal state | Attempt count, `run_at`, last error category. |
| `DONE` nhưng chưa có tác dụng phụ | Mark DONE trước effect; provider chỉ ACK queue; dedup marker quá sớm | HTTP/receipt boundary, state order, callback. |
| Test chỉ fail khi chạy cả suite | Shared jobs/consumer group/context cache/MockWebServer queue | Unique IDs, DB isolation, port/lifecycle, timing. |
| Postgres lock timeout/deadlock | Long transaction giữ lock xuyên HTTP, thứ tự lock không ổn định | Transaction duration, lock graph, call stack. |
| Test “không duplicate” xanh dù worker B chưa chạy | Assertion count thực hiện quá sớm | B attempt completion probe/journal, latch, finite wait. |
| Retry 503 trong test treo | Mock server không có response cho attempt thứ hai | Dispatcher response policy, request count, client timeouts. |
| Job cùng key nhưng payload khác được chấp nhận | Dedup chỉ so key, không xác minh payload business | Payload hash/version, conflict policy. |
| 0 test chạy nhưng build xanh | JUnit/Gradle test discovery/filter không match `*IT` | Test report số executed tests, CI task config. |

### 24.1. Lỗi timeout cần trả lời ít nhất năm câu hỏi

Khi Awaitility không thấy `DONE`:

1. Job row đã được **commit** chưa, và `run_at` đã đến hạn chưa?
2. Ai đang có lease, token/generation là gì, lease còn hiệu lực hay đã expired?
3. Có bao nhiêu HTTP attempts thật; provider đã trả gì, có receipt hay chỉ network timeout?
4. Retry có dùng **cùng business key + cùng payload** không?
5. Scheduler/worker có tiếp tục chạy hay đã vào `DEAD`/`NEEDS_REVIEW`?

Không chỉ tăng `atMost(15s)` thành 120 giây: nếu `@Scheduled` đã vô hiệu, SQL sai schema hoặc provider từ chối vĩnh viễn, tăng timeout chỉ kéo dài một lỗi không thể tự hồi phục.

## 25. Anti-pattern tạo bộ test xanh giả

1. **Dùng `synchronized` và nghĩ đã khóa toàn cluster.** Hai JVM vẫn chạy song song.
2. **`SELECT READY` rồi `UPDATE RUNNING` mà thiếu atomic claim.** Race giữa hai workers.
3. **Không tạo unique business key.** Hai job IDs khác nhau có thể diễn đạt cùng effect.
4. **Dùng một random UUID mới cho idempotency key mỗi retry.** Provider coi đó là operation mới.
5. **Mark DONE trước khi gọi HTTP.** Crash làm mất effect nhưng DB bảo đã hoàn tất.
6. **Gọi provider trong transaction giữ PostgreSQL row lock dài.** Tạo contention và vẫn không có distributed atomic commit.
7. **Chỉ dùng distributed lock mà không xét crash after effect.** Retry vẫn có thể gây duplicate.
8. **Tin rằng stale worker chắc chắn đã dừng khi lease hết hạn.** Worker có thể resume và gửi HTTP.
9. **Chỉ `WHERE job_id` khi mark DONE.** Owner cũ ghi đè state của generation mới.
10. **Không có renew/timeout phù hợp với job dài.** Lease bị reclaim khi request vẫn xử lý.
11. **Dùng Mockito mock repository để kiểm tra SQL concurrency.** Không có database locking thực.
12. **Đặt `@Transactional` trên test và cho worker thread khác đọc job chưa commit.** Worker không thấy fixture.
13. **Dùng `Thread.sleep` để tạo race hoặc đợi job.** Không xác định, flaky, lãng phí.
14. **Poll bằng method gửi HTTP/enqueue.** Test tự tạo duplicate.
15. **Chỉ assert request count = 1 để chứng minh business idempotency.** Retry hợp lệ có thể gửi hai attempts.
16. **Assert effect count quá sớm trước khi mọi attempts kết thúc.** Bỏ sót late duplicate.
17. **Dùng MockWebServer một response cho concurrency test rồi cho request trùng treo.** Test fail vì stub, không có chẩn đoán duplicate.
18. **Coi Kafka exactly-once config bao trùm HTTP provider.** Ranh giới transaction khác nhau.
19. **Coi 202 Accepted là thông báo đã tới người nhận.** Provider có thể mới enqueue.
20. **Gộp mọi exception thành retryable.** Poison jobs gây storm và backlog.
21. **Xóa dedup ledger ngay khi job DONE.** Replay đến muộn có thể tạo effect mới.
22. **Tắt mọi test concurrency để tránh flaky.** Mất bằng chứng cho race quan trọng nhất.
23. **Tăng lock TTL vô hạn để tránh trùng.** Worker chết khiến job không được phục hồi.
24. **Không bảo vệ secrets và dữ liệu người dùng trong logs.** Thêm rủi ro bảo mật vào CI.
25. **Đổi expected status để test xanh mà không phân biệt DB owner và provider outcome.** Che nguyên nhân gốc.

## 26. Bài tập thực hành và đáp án định hướng

### Tình huống A — Hai replicas cùng chạy cron

Replica A và B cùng chạy `@Scheduled(cron="0 0 9 * * *")`, cả hai `SELECT` được invoice chưa thông báo. Khách nhận hai email.

**Cách xử lý:** ghi job bằng business key duy nhất `invoice:<id>:issued-email`; dùng atomic claim PostgreSQL hoặc scheduler coordination phù hợp; HTTP provider nhận stable idempotency key. Test đồng thời hai threads/instances và assert **một DB ownership** cùng logical effect count đúng.

### Tình huống B — Dùng `synchronized` nhưng vẫn trùng

Method `sendDailyReport` là `synchronized`, local test xanh. Khi scale lên ba pods, mỗi pod vẫn gửi báo cáo.

**Cách xử lý:** khóa trong JVM chỉ bảo vệ threads cùng process. Dùng shared state (database unique key/lease, cluster scheduler) và ổn định operation key theo tenant/ngày báo cáo. Test không chỉ chạy nhiều threads **cùng một instance** mà phải xét shared DB với workers độc lập.

### Tình huống C — Crash sau khi email đã gửi

HTTP POST đã được provider xử lý, worker chết trước khi ghi `DONE`. Sau lease expiry, worker mới gửi lại.

**Cách xử lý:** không bỏ retry vì như vậy có thể mất event ở crash trước HTTP. Dùng stable idempotency key theo invoice/business operation; provider có dedup/receipt contract. Test fake provider thực thi effect rồi trả 503/no-response hoặc fault sau HTTP, retry và assert **hai attempts, một effect**.

### Tình huống D — Lease 30 giây, request chạy 45 giây

Worker A còn đợi response thì B claim job ở giây 31; cả hai gửi HTTP.

**Cách xử lý:** đo job duration, cấu hình API timeout/lease TTL, heartbeat khi cần. Token/generation bảo vệ DB completion, provider idempotency/fencing bảo vệ effect. Test gate A, expire lease, B claim, release A và kiểm tra stale update 0 rows; nếu provider fake hỗ trợ dedup, logical effect = 1.

### Tình huống E — Test dùng `@Transactional` nhưng worker không tìm thấy job

JUnit chèn row `READY` rồi khởi động worker khác thread; worker `claimOne()` trả empty tới hết timeout.

**Cách xử lý:** job fixture cần commit trước khi worker đọc từ transaction độc lập. Không đặt outer transaction trên test hoặc dùng `TestTransaction` để commit rõ; sau đó cleanup dữ liệu đã commit theo ID.

### Tình huống F — Hai requests khác ID nhưng cùng nghiệp vụ

API nhận command duplicate với request IDs khác nhau, enqueue hai jobs có `job_id` khác nhưng cùng invoice.

**Cách xử lý:** unique constraint theo `(job_type,business_key)`; event ID và job ID **không đồng nghĩa** business key. Test concurrent enqueue, DB row count đúng một; nếu duplicate command có payload khác, phải phát hiện conflict.

### Tình huống G — `markDone` của worker cũ ghi đè kết quả mới

Lease A đã hết, B nhận lại, nhưng A hoàn tất muộn và chạy `UPDATE delivery_jobs SET state='DONE' WHERE job_id=?`.

**Cách xử lý:** conditional update bắt buộc matching token/generation/lease validity. Fault-inject lease expiry qua SQL và assert A update 0, B update 1. Với provider, vẫn cần idempotency.

### Tình huống H — Provider không hỗ trợ idempotency key

Provider trả read timeout và không có API tra cứu outcome. Nhóm muốn tự động retry 10 lần để tăng xác suất gửi thành công.

**Cách xử lý:** không thể bảo đảm không trùng với thông tin hiện có. Ghi trạng thái `NEEDS_REVIEW`/outcome unknown, dùng reconciliation/manual action hoặc chấp nhận duplicate theo risk policy. Không quảng bá “exactly-once” dựa trên DB lock.

### Tình huống I — `@Scheduled` chạy trong integration test và lấy mất fixture

JUnit insert job READY rồi chuẩn bị start gate cho hai threads; poller nền tự claim row trước khi test sẵn sàng.

**Cách xử lý:** tắt poller bằng property cho deterministic claim tests, gọi worker trực tiếp; có riêng scheduler wiring test. Không dùng sleep để đoán khi nào poller chạy.

### Tình huống J — Hai HTTP attempts nhưng test thất bại vì kỳ vọng một

Provider giả lập nhận hai POST cùng key, mô phỏng effect một lần. Test assert request count phải bằng 1 và đỏ.

**Cách xử lý:** nếu kịch bản là recovery sau timeout, **hai attempts là hợp lệ**; phải assert key/payload ổn định và effect count = 1. Test khác cho normal single attempt có thể assert request count = 1, vì mục tiêu khác.

### Tình huống K — Daily report bị gửi hai lần ngày đổi DST

Ứng dụng lấy `Instant.now()` làm job business key, hai triggers xảy ra gần nhau hoặc ở hai instances khiến keys khác nhau.

**Cách xử lý:** tính **business date** theo timezone đã định nghĩa, key theo tenant/date/revision, test các mốc DST và duplicate triggers; không chỉ test vào một ngày không có biến cố giờ.

### Tình huống L — Retry giữ key nhưng payload đổi

Attempt đầu gửi thông báo hóa đơn 100 đơn vị; invoice cập nhật lên 200 trước retry. Worker đọc invoice live và gửi cùng key với payload mới.

**Cách xử lý:** snapshot/version nội dung theo operation lúc enqueue, giữ stable request semantics, hoặc chuyển conflict sang review. Provider fake nên từ chối same key/different payload để bắt lỗi thay vì coi mọi request cùng key giống nhau.

### Tình huống M — Duplicate Kafka event tạo hai jobs

Consumer ghi `delivery_jobs` khi nhận `INVOICE_ISSUED`. Event được redeliver sau DB commit nhưng Kafka offset chưa commit.

**Cách xử lý:** dùng business key unique và `ON CONFLICT DO NOTHING` trong transaction xử lý; kiểm tra Kafka Testcontainers redelivery hoặc gửi cùng eventId hai lần, assert một job row. Sau đó kiểm tra worker/provider effect, không chỉ consumer offset.

### Tình huống N — Bài test xanh nhưng job thực tế bị kẹt

Một integration test chỉ xác nhận `markDone` trả false cho stale owner; không có test lease expiry/recovery.

**Cách xử lý:** thêm test worker mới reclaim job có lease hết hạn, chạy provider effect rồi mark DONE hoặc đi terminal/review. Không chỉ bảo vệ safety; cần bảo vệ **liveness**.

### Bài tập tổng hợp: xây một suite ngăn duplicate theo từng ranh giới

Với Spring Boot + PostgreSQL Testcontainers + local HTTP fake provider:

1. **Enqueue:** gửi hai commands cùng business key đồng thời, kiểm tra unique constraint, đúng một job row và payload consistency.
2. **Atomic claim:** chạy hai `claimOne()` cùng start latch, assert chỉ một có `ClaimedJob`.
3. **Finalization:** token/generation owner đúng có thể mark DONE; stale owner không thể update khi lease bị reclaim.
4. **Normal effect:** một job, một HTTP request, idempotency header/payload đúng và DB DONE.
5. **Ambiguous outcome:** provider fake ghi effect nhưng trả 503; expire lease bằng SQL, retry cùng key; assert hai requests và một effect.
6. **No idempotency:** chứng minh không thể suy exactly-once khi provider fake coi hai keys là hai operations; thiết kế `NEEDS_REVIEW` khi response không rõ.
7. **Lease longer than work:** inject paused worker A, cho B reclaim, chứng minh A không được finalize; test effect dedup nếu A vẫn kịp gửi.
8. **Retry classification:** 400/422 permanent, 429/503 transient, timeout unknown; assert retry/backoff/terminal policy và max attempts.
9. **Kafka redelivery:** khi cần, dùng Kafka Testcontainers gửi event trùng và kiểm tra job enqueue không trùng.
10. **Scheduler integration:** bật `@Scheduled` trong một test riêng, await điều kiện thực với deadline, không dùng sleeps cố định.
11. **CI concurrency:** chạy lặp nhiều seeds/cases với fixtures riêng, lưu failure diagnostics không có secrets.
12. **Production gap:** giải thích điều chưa chứng minh về multi-node scheduling, provider live idempotency TTL, network partition và process-level crash.

Với mỗi test, viết rõ **Given – When – Then**; state/transaction boundary, số workers, nguồn uniqueness, provider contract, deadline, negative assertions, cleanup và **điều chưa thể kết luận**. Test được thiết kế để phát hiện race phải có hooks/gates để tạo race xác định, không phụ thuộc tốc độ máy.

## 27. Checklist trước khi đưa job-dedup integration test vào CI

- [ ] Đã phân biệt scheduler trigger trùng, concurrent claim, retry attempt và duplicate business effect.
- [ ] Business operation có **khóa ổn định**; job ID/event ID không bị dùng thay thế tùy tiện.
- [ ] DB có unique constraint hoặc dedup ledger cho `(job_type,business_key)`, tồn tại đủ lâu qua retry/replay.
- [ ] Concurrent enqueue được test trên PostgreSQL thật, không chỉ check-then-insert bằng mock.
- [ ] Worker claim job bằng atomic SQL/transaction, không đọc `READY` rồi update trong hai transaction rời.
- [ ] `FOR UPDATE SKIP LOCKED`, lease token/generation và affected row counts đã được xác minh.
- [ ] Transaction claim/mark DONE ngắn, không giữ DB row lock xuyên network call.
- [ ] Lease TTL/heartbeat phù hợp work duration và có recovery khi worker chết.
- [ ] Stale owner không mark DONE hoặc renew lease sau khi generation mới claim.
- [ ] Nếu external resource hiểu fencing, test stale generation bị từ chối tại **đích**; nếu không, có idempotency/reconcile.
- [ ] HTTP effect dùng **stable idempotency key và payload** qua retries của cùng operation.
- [ ] Có test provider thực thi effect nhưng response bị mất/lỗi; retry không tăng logical effect count.
- [ ] Biết rõ provider sandbox/live có thật sự hỗ trợ idempotency, TTL key và same-key/different-payload semantics không.
- [ ] Nếu provider không idempotent, có policy unknown outcome/`NEEDS_REVIEW` và test tương ứng.
- [ ] HTTP test dùng real adapter + MockWebServer/WireMock request journal, không mock chính client khi mục tiêu là wire contract.
- [ ] Có test normal path với một request, và fault path với nhiều attempts nhưng một logical effect.
- [ ] Đã xác nhận **mọi attempts cần kiểm tra thực sự đã hoàn tất hoặc bị từ chối** trước khi assert effect count.
- [ ] Khi dùng Kafka/outbox, consumer enqueue idempotent; producer ACK không bị đánh đồng với HTTP effect hoàn tất.
- [ ] Có retry classification, max attempts, bounded backoff và terminal/dead-letter path.
- [ ] Scheduler tự động được tắt trong deterministic worker tests, có test scheduler wiring riêng khi cần.
- [ ] Không gắn outer `@Transactional` cho test cần workers khác thread đọc dữ liệu đã commit.
- [ ] PostgreSQL Testcontainers chạy migration/schema thật; test không giả định H2/Mockito mô phỏng được row locking.
- [ ] Mock provider và dữ liệu job có UUID namespace riêng; test không phụ thuộc thứ tự hoặc trạng thái của suite khác.
- [ ] Concurrency gates có timeout và giải phóng ở `finally`; thread pools được shutdown sau test.
- [ ] Không dùng `Thread.sleep` để tạo race hoặc chờ state; dùng latch/await predicate và deadline.
- [ ] Không poll bằng action gây side effect; condition chỉ đọc DB/probe đã xác định.
- [ ] CI logs ghi job type, masked business key, attempt, generation, state, request count và logical effect count khi lỗi.
- [ ] Không đưa secret, email người thật, payment token, raw authorization hoặc PII vào fixtures/logs.
- [ ] Có observability cho job READY backlog, expired leases, retry storm, DEAD/NEEDS_REVIEW và reconciliation.
- [ ] CI báo số test thực thi; test xanh với 0 bài `*IT` không được coi là bằng chứng.
- [ ] Báo cáo nêu phạm vi: local PostgreSQL + HTTP fake, cluster scheduler production và provider live là những mức xác minh khác nhau.

## Kết luận

Ngăn chạy job trùng **không** chỉ là thêm một lock vào `@Scheduled`. Khi ứng dụng có nhiều replicas, crash, timeout, Kafka redelivery hoặc lease hết hạn, cùng một công việc có thể được thực thi nhiều attempts. Thiết kế đáng tin cần **business key duy nhất** được ràng buộc bằng PostgreSQL, **claim nguyên tử** với transaction ngắn, **lease token/generation** để ngăn stale worker ghi đè, và **idempotency hoặc reconciliation tại chính ranh giới gây tác dụng phụ**. Đặc biệt, một HTTP POST đã được provider xử lý nhưng response bị mất tạo cửa sổ không có distributed transaction nào tự khép kín.

Với **JUnit 5, Spring TestContext, PostgreSQL Testcontainers và MockWebServer**, ta có thể kiểm chứng cạnh tranh thật giữa workers, retry sau crash, ổn định idempotency key, số HTTP attempts và số logical provider effects. Test cần dùng fault injection xác định, điều kiện chờ có giới hạn, cô lập dữ liệu và logs đủ chẩn đoán, không dựa vào sleeps hay mocks của chính boundary cần chứng minh. Kết luận quan trọng nhất: **“một job được claim” không đồng nghĩa “một lần tác dụng phụ”; chỉ khẳng định hiệu ứng không trùng khi cơ chế kiểm soát tại đích và các kịch bản failure thực sự đã được kiểm chứng**.
