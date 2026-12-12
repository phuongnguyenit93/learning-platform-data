# Checkpoint, restart và tiếp tục sau khi job bị ngắt

Một batch job đọc 500.000 giao dịch từ PostgreSQL, tạo báo cáo và gửi kết quả tới hệ thống khác. Khi xử lý được 320.000 bản ghi, pod bị kill do triển khai phiên bản mới. Sau khi được lên lịch lại, job có nên đọc từ đầu, từ bản ghi thứ 320.001 hay từ một checkpoint trước đó? Điều gì xảy ra nếu **business effect đã commit nhưng tiến độ chưa được lưu**, hoặc **checkpoint đã lưu nhưng business effect lại rollback**? Nếu job chỉ được test với dữ liệu nhỏ và đường chạy thành công, những lỗi này rất dễ lọt qua CI.

**Checkpoint, restart và tiếp tục sau khi job bị ngắt** là thiết kế cách tác vụ nền ghi lại tiến độ **bền vững**, phục hồi đúng trạng thái sau crash/redeploy/timeout và tránh mất hoặc lặp side effect. Đây không chỉ là việc lưu con số “đã xử lý bao nhiêu”. Một checkpoint hữu ích phải trả lời: nó thuộc job execution nào, mô tả ranh giới nào đã commit, work chưa xác định outcome có thể làm lại an toàn không, dữ liệu nguồn đã thay đổi thế nào, và nhiều workers có được phép cùng tiếp tục một job hay không.

Bài thuộc chương **Tác vụ nền và theo lịch** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi học phần là kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI. Ví dụ dùng Java, Spring Boot, PostgreSQL, Spring Batch và các adapter HTTP/messaging; code mẫu thể hiện **ranh giới** cần kiểm, phải được điều chỉnh theo phiên bản thư viện và nghiệp vụ cụ thể.

**Sau bài học, người học có thể:**

- Phân biệt **checkpoint**, **retry**, **restart**, **resume**, **replay**, **rerun** và **recovery/reconciliation**.
- Giải thích vì sao `lastProcessedId` chỉ đáng tin khi gắn với các side effect đã commit.
- Thiết kế checkpoint cho keyset reader, chunk processing, file import, API pagination và jobs dùng repository.
- Sử dụng Spring Batch `JobRepository`, `JobInstance`, `JobExecution`, `StepExecution` và `ExecutionContext` đúng phạm vi.
- Nhận diện cửa sổ lỗi trước/sau commit, trước/sau checkpoint và trước/sau acknowledgment ở hệ ngoài.
- Áp dụng transaction, idempotency key, inbox/outbox, lease/fencing token, optimistic locking và heartbeat khi nhiều workers có thể tranh cùng job.
- Viết integration tests ngắt job rồi chạy lại, assert committed results và đúng tập dữ liệu không bỏ sót/nhân đôi.
- Tổ chức JUnit, Spring TestContext và PostgreSQL Testcontainers để kiểm restart **thực sự dùng state bền vững**, không phụ thuộc bộ nhớ JVM hoặc thứ tự bài test.

## 1. Tình huống nền: job chạy được nửa chừng thì mất process

Giả sử service `billing-export` gửi một triệu ledger entries tới hệ thống báo cáo mỗi đêm:

```text
00:00 Scheduler kích hoạt export ngày 2026-12-11.
00:01 Worker nhận logical job R-17.
00:06 Xử lý thành công các records id <= 40_000.
00:07 Checkpoint = 40_000 được commit.
00:09 Process ghi tiếp records 40_001..47_000.
00:09 Pod bị kill giữa chừng.
00:10 Worker khác tiếp tục job R-17.
```

Có nhiều trạng thái có thể tồn tại khi crash:

1. Records 40.001–47.000 chưa có business effect: có thể làm lại.
2. Một phần đã ghi PostgreSQL, phần khác chưa: cần biết atomicity/chunk boundaries.
3. Gửi HTTP sang reporting thành công nhưng chưa kịp ghi checkpoint: retry có thể gửi trùng.
4. Checkpoint đã tăng nhưng HTTP chưa được gửi: nếu resume sau checkpoint thì có thể **mất** records.
5. Worker cũ thực tế chưa chết và vẫn chạy khi worker mới bắt đầu: có **concurrent writers**.

Mục tiêu không đơn thuần là “khởi chạy lại không throw exception”, mà là **không bỏ sót, không nhân đôi hiệu ứng trái hợp đồng và cuối cùng hội tụ về trạng thái terminal đúng**.

### 1.1. Dòng thời gian một lần xử lý

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant W as Worker
    participant DB as PostgreSQL
    participant EXT as External system
    S->>W: Run job R
    W->>DB: Read next chunk
    DB-->>W: Items 101..200
    W->>EXT: Send results
    EXT-->>W: Success or timeout
    W->>DB: Store progress/checkpoint
    Note over W,DB: Crash có thể xảy ra ở mọi ranh giới
    S->>W: Restart/resume job R
    W->>DB: Reload durable state
    DB-->>W: Last committed checkpoint
    W->>W: Reconcile unknown outcomes
    W->>DB: Continue remaining work
```

## 2. Phân biệt những thuật ngữ dễ bị lẫn

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Checkpoint** | Snapshot/trạng thái tiến độ đã persist để khôi phục | Cursor đã commit tới record 200 |
| **Retry** | Thử lại một operation do lỗi có thể phục hồi | Retry HTTP 503 cho item 201 |
| **Restart** | Execution mới cho **cùng logical job instance** sau thất bại | Spring Batch restart dùng JobRepository |
| **Resume** | Tiếp tục từ trạng thái tiến độ đã lưu | Reader bắt đầu sau last committed key |
| **Replay** | Đọc lại một đoạn/history có chủ đích | Reprocess 101–200 để rebuild projection |
| **Rerun** | Một logical job mới hoặc revision mới theo policy | Xuất lại báo cáo ngày cũ với revision 2 |
| **Recovery** | Khôi phục sau crash/lease expiry/partial failure | Claim job cũ và reconcile orphan |
| **Reconciliation** | Đối chiếu side effect thật với intent/checkpoint | Provider đã nhận chunk chưa? |
| **Idempotency** | Lặp một operation không tạo effect trái hợp đồng | Unique `(reportId, entryId)` |
| **Compensation** | Nghiệp vụ khắc phục effect đã diễn ra nơi khác | Hủy reservation không thể rollback |

**Restart không phải luôn retry từ đầu**; **resume từ cursor không tự chứng minh không mất dữ liệu**. Method `restart()`, status `FAILED` hoặc exit code chỉ có ý nghĩa khi được đối chiếu với persisted state.

### 2.1. Chọn test theo semantics

- Retry unit test: một call lỗi rồi thành công, không cần process restart.
- Checkpoint repository integration: persist/read cursor, version bằng PostgreSQL thật.
- Restart integration: tạo execution/context mới, đọc persisted state và tiếp tục.
- Process crash test: dừng worker process thật hoặc test fault hook tại ranh giới xác định, worker khác đọc DB cũ.
- External recovery test: HTTP stub/outbox/provider sandbox kiểm unknown outcome và idempotency.
- Scheduler concurrency test: hai triggers/workers tranh cùng logical run, kiểm lease/locking.

## 3. Một checkpoint cần lưu những gì?

Checkpoint là **trạng thái đủ để tiếp tục một cách chính xác**, không chỉ một bộ đếm tiến độ.

| Job type | Checkpoint | Điều kiện đúng |
|---|---|---|
| SQL keyset reader | Last committed ID hoặc composite cursor | Thứ tự ổn định, phạm vi input xác định |
| CSV import | Row ordinal/byte offset + file digest/version | Encoding, quoted multiline CSV, file không đổi |
| Paginated REST API | Continuation token + query/snapshot ID | Token expiry, data mutation |
| Kafka consumer | Offset theo partition/group + business ledger | Offset không gộp DB commit tự động |
| Spring Batch chunk | `StepExecution/ExecutionContext` | Commit/chunk/item reader restartability |
| Report generation | Set completed partition/shard IDs | Mỗi output deterministic |
| Bulk HTTP export | Last acknowledged range + operation keys | ACK bền vững, unknown outcome handling |
| S3 multipart upload | UploadId + completed parts/checksums | Complete/abort theo provider |
| Distributed fan-out | Task/shard states + lease epochs | Chống workers cùng commit |
| Long-running workflow | Business step + next action | Compensation, deadline, versioning |

### 3.1. Đã đọc không đồng nghĩa đã xử lý thành công

`rowsRead=10_000` có thể gồm invalid rows đã skip, records đang retry và records chưa commit. Nếu resume theo `rowsRead`, dữ liệu có thể mất. Checkpoint phải phản ánh **đoạn công việc đã đạt outcome bền vững theo contract**.

### 3.2. Stable identity cho logical run

```text
jobName           = billing-export
businessDate      = 2026-12-11
tenantId          = tenant-42
exportRevision    = 1
logicalJobKey     = (jobName, tenantId, businessDate, exportRevision)
runId             = UUID persisted for this logical run
executionAttempt  = 1, 2, 3...
```

`runId` giữ nguyên khi worker restart cùng logical run; `executionAttempt` tăng khi cố gắng chạy lại. Rerun cần revision/snapshot mới nếu nghiệp vụ cho phép. Không coi timestamp scheduler hiện tại luôn đại diện cùng business date — lần retry lúc 00:10 có thể thuộc đợt xuất của ngày trước.

## 4. Vì sao checkpoint trong RAM không đủ?

```java
private long lastProcessedId = 0L;

void run() {
    for (Item item : repository.findAfter(lastProcessedId)) {
        process(item);
        lastProcessedId = item.id();
    }
}
```

Code trên có thể chạy đúng khi JVM sống liên tục, nhưng:

- Process crash/redeploy mất biến.
- Hai pods có biến riêng và cùng xử lý một item.
- Cursor tăng ngay cả khi effect chưa commit.
- Không phân biệt run này với run khác.
- Với sparse/deleted IDs, số lượng records khác cursor.
- Input thay đổi trong lúc chạy có thể gây skip/repeat.

Checkpoint phải được persist trong nguồn bền vững có semantics rõ: PostgreSQL JobRepository hoặc bảng job state; file local chỉ phù hợp khi durable và chia sẻ phù hợp. Redis có thể giữ leases/cache nhưng phải xét persistence, eviction và failover trước khi chọn làm checkpoint duy nhất cho job quan trọng.

## 5. Ranh giới checkpoint phải đi cùng side effect

Nguyên tắc: **không đánh dấu một work item đã hoàn tất nếu effect mà checkpoint đại diện chưa bền vững**.

Nếu output và checkpoint đều ở cùng PostgreSQL, có thể commit trong **một** transaction:

```mermaid
flowchart TD
    R["Read next chunk"] --> T["BEGIN PostgreSQL transaction"]
    T --> E["Apply business effect idempotently"]
    E --> C["Update checkpoint to committed cursor"]
    C --> COMMIT{"COMMIT succeeds?"}
    COMMIT -- Yes --> N["Continue next chunk"]
    COMMIT -- No --> RETRY["Rollback both; retry same chunk"]
```

Nếu output là HTTP/payment/Kafka/object storage ở hệ khác, Spring DB transaction không tự bao phủ external effect. Cần:

- **Outbox** ghi intent cùng local DB effect/checkpoint, relay gửi sau commit có idempotency.
- External provider idempotency key và reconciliation khi response timeout.
- Saga/operation ledger chứa terminal outcome của từng business step.
- Checkpoint bảo thủ, cho phép at-least-once reprocessing; downstream chống duplicate.

### 5.1. Hai thứ tự gây sai

```text
SAI A:
  persist checkpoint(id=200)
  -> output(id=200) thất bại
  -> restart từ 201: item 200 bị mất.

SAI B:
  gửi payment/email(id=200) thành công
  -> chưa persist checkpoint
  -> crash
  -> restart gửi lại id=200: duplicate external effect.
```

Không có thứ tự SQL statements nào atomic hóa hai resource managers độc lập. Job state, idempotency và reconciliation là điều bắt buộc nếu downstream side effect không nằm cùng database transaction.

## 6. Khi nào được xem checkpoint đã commit?

| Điểm xử lý | Được cập nhật tiến độ? | Lưu ý |
|---|---|---|
| Vừa fetch item | Thường chưa | Chưa có effect |
| Đã validate item | Có thể ghi scanned cursor riêng | Không lẫn processed cursor |
| Đã insert output cùng DB TX | Có, nếu checkpoint update cùng TX | Rollback cả hai |
| HTTP provider trả 200 | Theo contract | Không chắc khi timeout |
| Kafka producer `send()` invoked | Chưa | Async send chưa confirmed |
| Kafka send completed | Không đủ cho mọi business | Downstream còn consume |
| Outbox intent commit | Có thể ghi trạng thái queued | Không gọi external completed |
| Async worker ack | Chỉ nếu ack mang đúng durability semantics | ACK không thay business effect |
| Local temp file written | Thường chưa | Chưa fsync/finalize/remote persist |
| JobRepository checkpoint persisted | Theo transaction model | Must align business effect |

Nên tách `itemsRead`, `itemsWritten`, `itemsAcknowledged`, `itemsFinalized` và `lastCommittedCursor`. Một cột `progress` mơ hồ khiến test không biết điều gì đã được xác minh.

## 7. Một bảng job checkpoint trong PostgreSQL

```sql
CREATE TABLE job_runs (
    run_id UUID PRIMARY KEY,
    job_name TEXT NOT NULL,
    tenant_id UUID NOT NULL,
    business_date DATE NOT NULL,
    revision INTEGER NOT NULL,
    status VARCHAR(24) NOT NULL,
    last_committed_id BIGINT NOT NULL DEFAULT 0,
    target_high_watermark BIGINT,
    completed_items BIGINT NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    lease_epoch BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (
        job_name, tenant_id, business_date, revision
    ),
    CONSTRAINT ck_job_run_progress
        CHECK (last_committed_id >= 0),
    CONSTRAINT ck_job_run_count
        CHECK (completed_items >= 0),
    CONSTRAINT ck_job_run_status CHECK (
        status IN (
            'PENDING','RUNNING','STOPPING',
            'FAILED','COMPLETED','CANCELLED'
        )
    )
);
```

Schema là mô hình học tập, chưa có full claim API, failure reason, lease fencing enforcement, retry backoff, audit, snapshot ID, arguments fingerprint và nhiều policy production. Nó không phải thay thế tương đương JobRepository.

### 7.1. Unique logical job key ngăn duplicate schedule

Code kiểu `if (!exists(...)) create(...)` là check-then-act race: hai scheduler transactions có thể cùng thấy chưa có run. Unique constraint trên `(jobName,tenantId,businessDate,revision)` là rào chắn cuối; application xử lý conflict bằng join existing, reject duplicate trigger hoặc tạo revision mới **chỉ khi có chủ đích nghiệp vụ**.

### 7.2. Rủi ro dùng ID như commit-order

Giả sử sequence cấp ID 101 cho transaction T1 nhưng T1 chưa commit. T2 nhận ID 102 và commit trước. Job scan thấy 102, checkpoint 102. Sau đó T1 commit 101: record 101 có thể **bị bỏ sót**. Chỉ lưu `MAX(id)` lúc bắt đầu không giải quyết lỗi này. Cần contract input có snapshot/commit sequence ổn định, materialized work set, CDC log hoặc reconciliation/rescan phù hợp.

## 8. Keyset pagination để resume

Không dùng offset pagination trên bảng mutable khi cần độ tin cậy cao:

```sql
-- Có thể lệch khi rows được insert/delete:
SELECT id, amount_minor
FROM ledger_entries
WHERE tenant_id = :tenant
ORDER BY id
LIMIT 100 OFFSET :rows_already_read;
```

Một keyset cursor tốt hơn trong nguồn có stable ordering:

```sql
SELECT id, amount_minor, currency
FROM ledger_entries
WHERE tenant_id = :tenant
  AND id > :last_committed_id
  AND id <= :target_high_watermark
ORDER BY id
LIMIT :chunk_size;
```

`target_high_watermark` cố định phạm vi khi source contract cho phép; nhưng `MAX(id)` không tự tạo snapshot thật (xem mục 7.2). Nếu nguồn mutable, dùng snapshot token, commit-ordered cursor, work-set materialization hoặc mechanism kiểm skipped items.

### 8.1. Composite cursor khi timestamps trùng nhau

```sql
SELECT created_at, id, payload
FROM source_events
WHERE tenant_id = :tenant
  AND (
        created_at > :last_created_at
        OR (
            created_at = :last_created_at
            AND id > :last_id
        )
      )
ORDER BY created_at, id
LIMIT :chunk_size;
```

Index theo `(tenant_id,created_at,id)`; lưu **cả hai** giá trị trong checkpoint. `created_at` phải immutable hoặc cursor có thể skip/repeat khi row bị update. Test cả trường hợp nhiều rows trùng timestamp.

### 8.2. Page number không phải durable cursor nếu API thay đổi

Remote REST API có `page=500` không nhất thiết giữ cùng records sau inserts/deletes. Continuation token cũng có thể hết hạn. Checkpoint cần query fingerprint, snapshot identity, expiration/recovery policy và idempotent processing. Tránh giả định pagination API nào cũng cho repeatable snapshot.

## 9. Chunk processing: đơn vị commit

```text
Chunk 1: ids 1..500 → commit effect + checkpoint 500
Chunk 2: ids 501..1000 → commit effect + checkpoint 1000
Chunk 3: ids 1001..1500 → crash giữa transaction
Restart: đọc lại từ checkpoint 1000
```

Nếu cả chunk 3 cùng PostgreSQL TX thì rollback và đọc lại an toàn. Nếu đã gửi 200 HTTP calls trong chunk 3 rồi DB rollback, phải có idempotency/reconciliation cho 200 calls ấy.

### 9.1. Chọn chunk size

| Chunk nhỏ | Chunk lớn |
|---|---|
| Checkpoint thường xuyên | Ít commits, có thể throughput cao |
| Restart làm lại ít records | Có thể làm lại nhiều records |
| Lock/transaction ngắn | Resource/lock duration dài |
| Overhead commit nhiều | Memory/rollback cost cao |
| Metrics mịn | Progress update thưa |

Không có chunk size chung đúng cho mọi job. Chọn theo locks, throughput, downstream quotas, checkpoint cost, restart waste budget và CI load.

### 9.2. Skip và retry policy ảnh hưởng checkpoint

Một framework có thể skip invalid record theo policy, retry một item hoặc rollback cả chunk. Checkpoint có thể tiến **qua** item bị skip chỉ nếu contract cho phép và có audit/quarantine. Test nên kiểm `readCount`, `writeCount`, `skipCount` và bản ghi lỗi, không chỉ job status `COMPLETED`.

## 10. Spring Batch: JobInstance, JobExecution và StepExecution

Spring Batch cung cấp mô hình metadata/job repository thay vì buộc mỗi ứng dụng tự lưu checkpoint từ đầu:

```mermaid
flowchart TB
    J["Job definition: billingExportJob"] --> I["JobInstance: identifying JobParameters"]
    I --> E1["JobExecution attempt 1: FAILED"]
    I --> E2["JobExecution attempt 2: COMPLETED"]
    E1 --> S1["StepExecution: exportStep"]
    E2 --> S2["StepExecution: exportStep"]
    S1 --> C1["ExecutionContext at committed chunks"]
    S2 --> C2["Resumed reader/writer state"]
    I --> I2["New instance if identifying params change"]
```

**Các khái niệm cần tách rõ:**

- **Job**: cấu hình pipeline gồm các steps, chưa phải một lần chạy.
- **JobParameters**: tham số để xác định job instance và hành vi; **identifying parameters** quyết định danh tính `JobInstance`.
- **JobInstance**: một logical run của một job với bộ identifying parameters.
- **JobExecution**: mỗi attempt thực thi job instance; một instance có thể có nhiều executions khi restart sau FAILED/STOPPED.
- **StepExecution**: attempt của step trong một `JobExecution`, có status và counters.
- **ExecutionContext**: key-value state được lưu cho job/step, dùng để phục hồi các components biết restart.
- **JobRepository**: nơi persist execution metadata, state và transitions; thường là relational database.
- **JobExplorer/JobOperator**: giao diện quan sát/điều hành job executions theo phiên bản Spring Batch.
- **ItemStream**: interface gồm `open`, `update`, `close`, hỗ trợ reader/writer lưu và nạp trạng thái.
- **JobLauncher**: kích hoạt job execution; sync/async tùy cấu hình executor.

### 10.1. Restart cần cùng identifying parameters

Ví dụ logical run export của tenant T vào ngày D:

```java
JobParameters params = new JobParametersBuilder()
    .addString("tenantId", tenantId, true)
    .addString("businessDate", "2026-12-11", true)
    .addLong("revision", 1L, true)
    .toJobParameters();
```

Cú pháp `addString(..., true)` biểu diễn `identifying=true` trong các Spring Batch versions hỗ trợ overload tương ứng. Nếu cố ý đổi `revision`, đó thường là **JobInstance khác**, không phải restart instance cũ. Nếu job instance đã **COMPLETED**, chạy lại cùng identifying parameters thường báo `JobInstanceAlreadyCompleteException` theo Spring Batch semantics, không tự chạy lại để tạo output trùng.

### 10.2. Tránh thêm timestamp vào mọi launch nếu muốn restart

```java
// Anti-pattern khi ý định là resume logical run cũ:
new JobParametersBuilder()
    .addLong("runAt", System.currentTimeMillis())
    .toJobParameters();
```

Mỗi launch với identifying timestamp mới tạo instance mới, reader có thể bắt đầu từ đầu và output trùng nếu business dedupe không có. Nếu cần execution diagnostics, lưu attempt metadata hoặc non-identifying parameters theo policy thay vì tự đổi logical identity.

### 10.3. ExecutionContext có hai phạm vi

`JobExecution.getExecutionContext()` và `StepExecution.getExecutionContext()` là hai state scopes khác nhau. Reader thường ghi state ở **step ExecutionContext**. Không giả định một key cùng tên ở job scope và step scope tự đồng bộ. Keys cần namespace/unique reader name nếu nhiều streams trong một step. Context phải serialize được theo serializer/version đang cấu hình và không chứa connection/InputStream không thể restore.

## 11. Chunk-oriented Step và checkpoint của ItemStream

Trong Spring Batch 5.x convention, một job có thể dùng chunk step:

```java
@Configuration
class ExportBatchConfiguration {

    @Bean
    Job billingExportJob(
            JobRepository jobRepository,
            Step exportStep) {

        return new JobBuilder(
            "billingExportJob",
            jobRepository
        )
            .start(exportStep)
            .build();
    }

    @Bean
    Step exportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<LedgerEntry> reader,
            ItemProcessor<LedgerEntry, ExportRow> processor,
            ItemWriter<ExportRow> writer) {

        return new StepBuilder(
            "exportStep",
            jobRepository
        )
            .<LedgerEntry, ExportRow>chunk(
                100, transactionManager
            )
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
    }
}
```

Đây là skeleton: `LedgerEntry`, `ExportRow`, reader/processor/writer beans, transaction manager và Spring Batch configuration phải có. Khi reader/writer cần state persistence, chúng phải implement `ItemStream` (hoặc được đăng ký như streams phù hợp); interface `ItemReader` thuần không tự lưu vị trí.

### 11.1. ItemStream checkpoint workflow

```mermaid
sequenceDiagram
    participant B as Spring Batch Step
    participant R as ItemStream Reader
    participant W as ItemWriter
    participant DB as JobRepository + Business DB
    B->>R: open(ExecutionContext)
    Note over R: Load last committed cursor
    B->>R: read items for next chunk
    B->>W: write chunk
    W->>DB: Persist business rows
    B->>R: update(ExecutionContext)
    B->>DB: Persist step state + COMMIT
    Note over DB: Atomicity depends on transaction/data source configuration
    B->>R: close()
```

Trong chunk-oriented processing, Spring Batch điều phối commit/restart metadata theo implementation. **Không suy rằng mọi custom writer đưa effects ra remote HTTP hoặc datasource khác đều atomic với JobRepository**. Khi metadata và business writes nằm khác databases/transaction managers, chúng không tự commit cùng nhau.

### 11.2. Reader có state vẫn có thể restart sai

Một JDBC paging reader có thể lưu số item/page, nhưng query sort key không unique hoặc input đang thay đổi khiến cùng vị trí không còn chỉ cùng row. Khi dùng `JdbcPagingItemReader` hoặc `JdbcCursorItemReader`, cần:

- Query có ordering và stable input set.
- Unique sort key đối với paging reader.
- Reader name duy nhất trong step để keys trong ExecutionContext không va chạm.
- `saveState=true` khi muốn restart và behavior tương ứng với concurrency.
- Reader metadata mở từ checkpoint trong `open`.
- Test insert/delete/update giữa hai attempts.
- Quy trình khi schema và serialized context thay đổi sau deploy.

### 11.3. Partitioned steps có nhiều checkpoints

Khi dùng Spring Batch partitioning, mỗi partition có thể có `StepExecution` và `ExecutionContext` riêng. Restart phải nhận biết partition nào hoàn tất và phần nào cần chạy lại; không dùng một global `lastId` nếu các partitions có những ranges độc lập.

Nếu partition boundaries được tái tính theo tổng số rows lúc restart, work assignments có thể thay đổi và gây skip/duplicate. Lưu stable partition identity, input scope và per-partition progress; test worker restart/chuyển partition thật.

## 12. Spring Batch restart: lỗi khi hiểu sai status

Một số trạng thái điển hình:

| Trạng thái | Điều thường nên làm | Test cần kiểm |
|---|---|---|
| `STARTING`/`STARTED` | Đang chạy hoặc orphan nếu process chết | Không launch trùng mù |
| `STOPPING` | Yêu cầu dừng đã gửi | Chờ bước hiện tại kết thúc/timeout |
| `STOPPED` | Có thể restart nếu job restartable | Tiếp tục từ checkpoint hợp lệ |
| `FAILED` | Có thể restart sau khi sửa lỗi | Không phát lại committed effects |
| `COMPLETED` | Logical run kết thúc | Không restart cùng JobInstance tùy semantics |
| `ABANDONED` | Được đánh dấu không còn restart theo policy | Không tự động resume |
| `UNKNOWN` | Metadata không chắc trạng thái | Operator intervention/reconciliation |

Chi tiết enum/status có thể khác Job/Step/ExitStatus và Spring Batch version. `BatchStatus` phản ánh tiến độ framework, `ExitStatus` mô tả business exit code; chúng không phải một trường. Một step có thể đã commit vài chunks rồi FAILED. Test phải kiểm **StepExecution read/write/commit counters**, **ExecutionContext**, database output và failure reason, không chỉ job status.

### 12.1. Không tự sửa metadata trực tiếp để ép restart

Nếu process bị kill và JobRepository vẫn có `STARTED` execution, một launch mới có thể bị từ chối vì framework cho rằng instance đang chạy. Đừng tự chạy:

```sql
-- Chỉ là anti-pattern; KHÔNG thực hiện mù trong production:
UPDATE BATCH_JOB_EXECUTION
SET STATUS = 'FAILED'
WHERE STATUS = 'STARTED';
```

Cần xác nhận old process đã chết, không còn active step, lock/lease đã được giải phóng, sau đó dùng quy trình recovery/operator tools của Spring Batch version tương ứng. Nếu framework không tự xử lý crash-stale statuses, hãy thiết kế automation/operational recovery có fencing và audit thay vì SQL blanket update.

### 12.2. Stop khác kill process

Một stop request (thông qua JobOperator/management API tùy version) thường được xử lý ở các điểm mà step có thể kiểm tra interrupt/status; nó không bảo đảm immediate kill tại mọi instruction. Một `SIGKILL`/pod OOM không chạy `finally` hoặc Spring shutdown hooks. Test graceful stop và hard crash cần tách biệt; testcase chỉ ném exception từ writer chưa chứng minh JVM kill/rebalance behavior.

## 13. Mẫu checkpoint tự quản lý: effect + progress cùng transaction

Khi job logic đơn giản, một custom repository có thể dùng `JdbcTemplate`/`TransactionTemplate` để kiểm soát chunk. Ví dụ cùng PostgreSQL có input ledger, output report và `job_runs`:

```sql
CREATE TABLE report_entries (
    run_id UUID NOT NULL,
    source_entry_id BIGINT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, source_entry_id)
);

CREATE INDEX idx_source_ledger_export
    ON ledger_entries (tenant_id, id);
```

`PRIMARY KEY (run_id,source_entry_id)` bảo vệ idempotent output khi retry, nhưng **không thay checkpoint atomicity**. Nếu input bị skip vì cursor sai, uniqueness không thể tự tìm missing items.

### 13.1. Xử lý một chunk theo commit boundary rõ

```java
@Service
public class ReportChunkProcessor {

    private final JdbcTemplate jdbc;

    public ReportChunkProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public int processNext(UUID runId, int chunkSize) {

        Long cursor = jdbc.queryForObject(
            """
            SELECT last_committed_id
            FROM job_runs
            WHERE run_id = ?
              AND status = 'RUNNING'
            FOR UPDATE
            """,
            Long.class,
            runId
        );

        if (cursor == null) {
            throw new IllegalStateException("Missing run");
        }

        Long high = jdbc.queryForObject(
            """
            SELECT target_high_watermark
            FROM job_runs
            WHERE run_id = ?
            """,
            Long.class,
            runId
        );

        if (high == null) {
            throw new IllegalStateException(
                "Input snapshot not assigned"
            );
        }

        UUID tenantId = jdbc.queryForObject(
            "SELECT tenant_id FROM job_runs WHERE run_id = ?",
            UUID.class,
            runId
        );

        List<LedgerRow> rows = jdbc.query(
            """
            SELECT id, amount_minor, currency
            FROM ledger_entries
            WHERE tenant_id = ?
              AND id > ?
              AND id <= ?
            ORDER BY id
            LIMIT ?
            """,
            (rs, index) -> new LedgerRow(
                rs.getLong("id"),
                rs.getLong("amount_minor"),
                rs.getString("currency")
            ),
            tenantId, cursor, high, chunkSize
        );

        for (LedgerRow row : rows) {
            jdbc.update(
                """
                INSERT INTO report_entries
                    (run_id, source_entry_id,
                     amount_minor, currency)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (run_id, source_entry_id)
                DO NOTHING
                """,
                runId, row.id(),
                row.amountMinor(), row.currency()
            );
        }

        if (!rows.isEmpty()) {
            long newCursor =
                rows.get(rows.size() - 1).id();

            jdbc.update(
                """
                UPDATE job_runs
                SET last_committed_id = ?,
                    completed_items = completed_items + ?,
                    version = version + 1,
                    updated_at = now()
                WHERE run_id = ?
                """,
                newCursor, rows.size(), runId
            );
        }

        return rows.size();
    }
}
```

**Ví dụ tập trung vào checkpoint**, không phải scheduler/multi-worker-ready code. `LedgerRow` là record/domain class giả định; `ledger_entries` và `report_entries` phải có migrations; `chunkSize` cần giới hạn dương; source input phải có stable snapshot/visibility contract. `processNext` được gọi qua Spring proxy để `@Transactional` có hiệu lực.

### 13.2. Vì sao row lock có ích?

`SELECT ... FOR UPDATE` khóa job-run row trong PostgreSQL transaction. Hai calls `processNext(runId)` có thể bị tuần tự hóa, nên không đồng thời dùng cùng cursor trong một database. Tuy nhiên:

- Khóa DB chỉ giữ **trong transaction**; nó không bảo vệ external HTTP call sau commit.
- Job execution ownership và stale worker vẫn cần **lease/fencing** khi nhiều processes.
- `completed_items + rows.size()` giả định mọi input row qua một lần và tất cả output attempts được tính như processed; nếu `ON CONFLICT DO NOTHING` skip vì prior output, metric cần định nghĩa rõ `processed` vs `inserted`.
- Khi empty rows được trả, cần xác định **đã hết một snapshot bền vững** hay chỉ chưa nhìn thấy rows đang commit.
- Source schema/filter thay đổi khi restart phải được kiểm cùng query fingerprint/snapshot key.

### 13.3. Crash sau commit nhưng trước return

Giả sử transaction `processNext` commit report entries và checkpoint 200; process chết ngay trước khi caller nhận return. Worker mới đọc checkpoint 200 và bắt đầu sau 200; không lặp output. Đây là điểm mạnh của **atomic DB effect + cursor**.

Nếu transaction rollback ngay sau insert report row nhưng trước commit cursor, cả hai rollback, restart xử lý chunk lại. Có thể test rõ hai trường hợp bằng failpoint **bên trong transaction** và failpoint **sau method commit**.

## 14. Trạng thái COMPLETED cũng cần điều kiện chính xác

Không thể chỉ coi `rows.isEmpty()` là “job xong” trong một nguồn có dữ liệu đến muộn hoặc transactions đang commit. Với stable snapshot:

```text
snapshotId = S-001
inputSet   = IDs được materialize hoặc commit-ordered watermark
cursor     = last committed item in S-001

Nếu không còn item nào trong snapshot S-001 sau cursor
và mọi effects / outbox intents đã commit:
    mark COMPLETED.
```

Với nguồn mutable hoặc streaming, job có thể là **continuous** và không bao giờ ở COMPLETED. Lúc đó checkpoint chỉ là resume position; detection of end-of-batch là một business decision.

### 14.1. COMPLETED phải được persist atomically với final effect

Trong cùng DB, có thể cập nhật `status='COMPLETED'` và final summary/outbox `ReportReady` trong transaction cuối cùng; nếu job crash trước commit thì restart lặp lại transition một cách idempotent. Nếu upload file báo cáo sang S3 còn đang chạy, không được công bố COMPLETED chỉ vì DB rows đã được tạo; cần các trạng thái `GENERATING`, `UPLOADING`, `PUBLISHED` và reconciliation khi object đã upload nhưng DB mark chưa commit.

## 15. Fault injection map: điểm crash quyết định điều gì có thể lặp

| Vị trí ngắt | Trạng thái durable | Hành vi restart mong đợi |
|---|---|---|
| Trước fetch input | Không có effect/cursor mới | Lấy lại chunk đầu tiên chưa xử lý |
| Sau fetch, trước process | Không đổi | Đọc lại, không skip |
| Sau một số item writes, trước DB commit | Cùng DB TX rollback | Đọc lại toàn chunk |
| Sau DB checkpoint UPDATE, trước commit | Cùng DB TX rollback | Không tiến cursor giả |
| Sau DB commit, trước trả control | Cursor/effect đều commit | Tiếp tục sau cursor |
| Sau external HTTP success, trước local checkpoint | External effect có thể đã có | Dedupe/reconcile, không gửi trùng |
| Sau outbox INSERT + commit, trước publish | Intent durable | Relay gửi khi restart |
| Sau Kafka publish success, trước mark sent | Broker có thể có event | Republish stable event ID, consumer idempotent |
| Sau multipart object PUT, trước DB finalize | Object có thể tồn tại | HEAD/GET reconcile |
| Sau claim lease, trước processing | Owner đổi/expiry | Claim lại theo fencing |
| Graceful stop giữa chunks | Committed progress giữ nguyên | Restart từ committed boundary |
| Hard SIGKILL trong chunk | Không có shutdown hooks | DB rollback + stale lease/recovery |
| Process sống nhưng mất heartbeat | Stale owner có thể vẫn ghi | Epoch/fencing chặn late commit |

Khi test nói “crash sau checkpoint”, phải xác định checkpoint **đã commit chưa**. Một `JdbcTemplate.update()` chạy trong transaction chưa commit không có nghĩa checkpoint bền vững.

## 16. Side effects ngoài PostgreSQL: checkpoint phải có operation ledger

Job gửi mỗi ledger row sang HTTP reporting service:

```text
POST /reports/{runId}/items/{sourceEntryId}
Idempotency-Key: report:{runId}:{sourceEntryId}
```

Nếu provider hỗ trợ idempotency key, dùng stable key cho **mọi lần retry cùng logical item**, không sinh random key mới. Lưu operation ID/outcome để reconcile khi HTTP timeout:

```sql
CREATE TABLE export_operations (
    run_id UUID NOT NULL,
    source_entry_id BIGINT NOT NULL,
    operation_key TEXT NOT NULL UNIQUE,
    state VARCHAR(20) NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, source_entry_id)
);
```

Có thể dùng state machine `PENDING → SENT → CONFIRMED` hoặc `UNKNOWN_OUTCOME → RECONCILED`. Đừng gọi `SENT` hay `COMPLETED` nếu mới enqueue HTTP request và chưa có durable confirmation. Nếu provider không hỗ trợ idempotency/reconciliation, không thể hứa **exactly once** end-to-end; cần business compensation hoặc quyết định chấp nhận duplicate/loss trade-off.

### 16.1. Outbox giúp phân tách checkpoint và external delivery

Trong cùng DB TX, job có thể insert report result, insert `export_outbox` với stable operation ID, rồi advance checkpoint. Relay gửi outbox tới downstream; nếu relay crash sau send trước marking, message có thể gửi lại. Receiver/provider cần idempotency hoặc query outcome. Như vậy checkpoint biểu diễn **“đã tạo durable delivery intent”**, không đồng nghĩa “downstream đã nhận và xử lý”.

### 16.2. Không giữ transaction DB mở trong network call dài

Gọi HTTP trong khi giữ PostgreSQL row lock làm tăng lock contention, pool exhaustion và deadlocks khi provider chậm. Thường nên commit intent ngắn, gọi external không giữ DB TX, rồi update terminal operation result theo version/CAS. Test phải bao gồm stale response/callback sau retry và worker turnover.

## 17. Checkpoint của file import: byte offset dễ gây lừa

Giả sử import CSV nhiều dòng và job lưu `byteOffset=1_048_576`. Muốn resume đúng cần:

- File immutable và định danh bằng `fileId`/size/digest/version.
- Biết character encoding, BOM, line endings.
- Không seek vào **giữa** một multi-byte Unicode code point.
- CSV quoted fields có thể trải qua nhiều physical lines.
- Parser state như multiline quoted field, escape, header mapping phải được phục hồi.
- Không dựa vào byte offset không tương ứng logical record boundary.
- Nếu file nằm trên remote object store, kiểm Range GET/ETag/version semantics.
- Import output/processed-row IDs idempotent và checkpoint bền vững.

### 17.1. Dùng logical record ordinal khi cần

Một cách đơn giản với file immutable là lưu `lastCommittedRowNumber` rồi restart reader và bỏ qua N logical records bằng parser giống hệt. Có thể chậm cho file lớn nhưng an toàn hơn seek vào byte tùy tiện. Một số parser có stateful checkpoints ở record boundary (offset + parser state); cần test file có multiline quoted fields và UTF-8 characters.

### 17.2. File bị thay trong lúc job chạy

Nếu source file bị overwrite nhưng `fileId` không đổi, checkpoint row 10.000 của version V1 có thể chỉ sang nội dung khác của V2. Trước khi resume, so immutable object version/size/strong digest hoặc snapshot identity; nếu mismatch, fail/quarantine hoặc tạo logical import run mới, không âm thầm tiếp tục.

## 18. Scheduler trigger không phải checkpoint của job

`@Scheduled` trong Spring kích hoạt một method theo cron/fixed delay/fixed rate, nhưng không tự cung cấp **durable checkpoint**, **persistent JobInstance** hoặc **distributed single-owner guarantee**:

```java
@Component
class ExportScheduler {

    private final ExportCoordinator coordinator;

    ExportScheduler(ExportCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(cron = "0 0 1 * * *", zone = "UTC")
    void enqueueDailyExport() {
        coordinator.createOrResume(
            LocalDate.now(ZoneOffset.UTC).minusDays(1)
        );
    }
}
```

`ExportCoordinator` phải xác định business date, unique logical run key, ownership, restart policy và checkpoint bền vững. Khi nhiều pods cùng chạy cron, unique run key và lease/scheduler coordination ngăn duplicate. Business date theo UTC chỉ đúng nếu contract dùng UTC; tenant timezone và DST cần test riêng.

### 18.1. Các công nghệ giải quyết những lớp khác nhau

| Cơ chế | Trách nhiệm | Không tự bảo đảm |
|---|---|---|
| `@Scheduled` | Trigger trong JVM | Persistent job state, distributed lock |
| Quartz JDBC JobStore | Persistent triggers, misfire/clustering | Business checkpoint, external idempotency |
| ShedLock/distributed scheduler lock | Giảm duplicate scheduled invocation | Resume từng item |
| Spring Batch JobRepository | Job/step execution metadata | Transaction với remote HTTP |
| Custom PostgreSQL job_runs | Cursor, lease, status theo design | Retry/recovery nếu chưa implement |
| Kubernetes CronJob | Tạo Jobs theo lịch/policy | Business checkpoint sau pod kill |
| Kafka consumer offsets | Vị trí đọc trong topic partition | Output DB transaction mặc định |

Scheduler có thể fire nhiều lần nếu **cùng logical run key** được tạo/claim idempotent. Đừng chỉ rely vào `concurrencyPolicy=Forbid` hoặc cron lock để bảo vệ manual launch, stale worker và process restart.

### 18.2. Misfire/downtime là vấn đề riêng

Nếu service tắt từ 00:00 đến 04:00, có tạo missed run không? Có cap backlog, skip run quá cũ, hoặc chờ job ngày D-2 xong mới chạy D-1? Test scheduler phải dựa vào **business date và misfire contract**, không chỉ kiểm cron expression “đúng lịch”.

## 19. Lease, heartbeat và fencing cho nhiều workers

Worker A claim job R rồi mất kết nối, không heartbeat. Sau khi lease hết hạn, worker B claim R. Nhưng A có thể vẫn chạy và khi network phục hồi sẽ cố ghi kết quả. **Lease expiry không tự chặn stale owner**; cần fencing token/epoch ở business commit.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job state PostgreSQL
    participant B as Worker B
    A->>DB: Claim R epoch=7
    Note over A: Pause, missed heartbeat
    B->>DB: Claim expired R epoch=8
    DB-->>B: Owner epoch=8
    A->>DB: Commit using epoch=7
    DB-->>A: Rejected by fencing condition
    B->>DB: Commit chunk with epoch=8
    DB-->>B: Success
```

### 19.1. Atomic claim qua PostgreSQL

```sql
UPDATE job_runs
SET lease_owner = :worker_id,
    lease_epoch = lease_epoch + 1,
    lease_until = now() + INTERVAL '30 seconds',
    attempt = attempt + 1,
    status = 'RUNNING',
    version = version + 1,
    updated_at = now()
WHERE run_id = :run_id
  AND status IN ('PENDING','RUNNING','FAILED')
  AND (
      lease_until IS NULL
      OR lease_until < now()
  )
RETURNING lease_epoch;
```

Đây là **minh họa**: tự claim `FAILED` hay `RUNNING` khi expired phải tuân retry/backoff/stop/cancel/recovery policy, không tự cập nhật state production bừa bãi. Lease 30 giây chỉ là ví dụ; chọn theo processing duration, heartbeat và network failure budget. PostgreSQL row update/locking giúp hai claimers cạnh tranh được tuần tự hóa.

### 19.2. Fencing tại điểm commit

```sql
UPDATE job_runs
SET last_committed_id = :new_cursor,
    completed_items = completed_items + :chunk_count,
    version = version + 1,
    updated_at = now()
WHERE run_id = :run_id
  AND lease_owner = :worker_id
  AND lease_epoch = :epoch
  AND status = 'RUNNING'
  AND lease_until > now()
  AND last_committed_id = :expected_cursor;
```

Affected rows phải bằng 1; nếu không, rollback **cả chunk business writes trong cùng transaction**. Nếu output ở hệ ngoài, fencing ở PostgreSQL không tự chặn một payment/HTTP call stale đã gửi — cần external idempotency key, provider preconditions hoặc outbox.

### 19.3. Heartbeat không thay thế fencing

```sql
UPDATE job_runs
SET lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
WHERE run_id = :run_id
  AND lease_owner = :worker_id
  AND lease_epoch = :epoch
  AND status = 'RUNNING';
```

Khi update 0 rows, worker phải coi đã mất quyền. Dùng DB time để giảm clock skew; không chỉ dựa trên thời gian máy pod. Nếu chunk giữ row lock quá lâu, heartbeat ở transaction khác cũng có thể bị block; cần chunks ngắn, deadline hợp lý hoặc tách lease architecture có fencing.

## 20. Resume sau hard crash khác graceful stop

**Graceful stop:** worker nhận STOPPING, kết thúc hoặc rollback chunk hiện tại, checkpoint ở committed boundary rồi chuyển STOPPED.

**Hard crash:** SIGKILL/OOM/node loss không bảo đảm chạy `finally`/shutdown hooks. Transaction đang mở thường rollback khi kết nối được đóng; run status/lease có thể còn RUNNING và cần recovery. Không xem `RUNNING` là bằng chứng process đang sống.

### 20.1. Stop giữa chunk

```text
Chunk 1 (1..100) COMMIT.
Stop request đến khi chunk 2 đang chạy.
Option A: hoàn tất chunk 2, COMMIT rồi STOPPED.
Option B: rollback chunk 2 và STOPPED ở cursor=100.

Không set cursor=150 nếu business effects tương ứng chưa commit.
```

Test dùng latch/probe ở chunk boundary, không dựa vào `Thread.sleep(1000)`, rồi xác minh state/DB sau stop và restart.

### 20.2. Hard crash test thực cần process riêng

1. Khởi tạo PostgreSQL Testcontainer và input/JobRepository bền vững.
2. Chạy worker subprocess/container riêng với cùng DB.
3. Đợi một checkpoint được commit bằng DB query/probe.
4. Kill worker tại điểm được điều phối.
5. Đợi connection cũ đóng, assert DB state sau rollback/commit.
6. Khởi chạy worker process mới, cùng identifying run key.
7. Đợi terminal status; kiểm không thiếu/trùng output.
8. Shutdown process và cleanup theo ownership.

Bài này nặng hơn test exception trong JVM nhưng mới kiểm được việc **memory state thật sự biến mất**. Có thể chọn một số scenarios crash có giá trị cao, không nhất thiết mọi unit test đều spawn process.

### 20.3. Fault hook sau commit vẫn có giá trị

```java
int processed = chunkService.processNext(runId, 100);
// Transactional method qua Spring proxy đã hoàn tất.
faultHook.failOnceAfterCommit(runId);
// Launcher thấy lỗi; DB checkpoint đã commit.
```

Một execution mới có thể tiếp tục sau committed cursor. Đây là mô phỏng **cửa sổ sau commit**, không phải thay thế hoàn toàn test kill pod/connection tear-down.

## 21. Tiến độ job khác Kafka offset và ACK

Một pipeline Kafka → PostgreSQL job → HTTP service có ít nhất ba trạng thái:

1. Kafka offset theo consumer group/topic-partition.
2. PostgreSQL job cursor/ExecutionContext và item business effect.
3. External operation terminal outcome/acknowledgment.

Nếu commit Kafka offset trước DB effect, crash có thể mất work. Nếu DB commit trước offset, redelivery phải idempotent. Nếu output là Kafka publish, producer ack chỉ chứng minh bước broker theo semantics — consumer đích chưa chắc đã áp dụng.

### 21.1. Inbox job events

```sql
CREATE TABLE processed_job_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    run_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Inbox marker + job state transition nên commit cùng PostgreSQL transaction. Nếu Kafka redeliver do offset chưa commit, same event ID không tạo run thứ hai. Same ID nhưng payload mâu thuẫn cần integrity diagnostic, không cứ `ON CONFLICT DO NOTHING` rồi bỏ qua.

### 21.2. Outbox event của job completed

Ghi outbox `ReportGenerated(eventId=E, runId=R)` **cùng transaction** với terminal state và final output pointer nếu ở cùng DB. Relay publish sau commit. Nếu relay crash sau publish trước mark sent, receiver dedupe theo stable eventId; không phát `ReportGenerated` trước khi file báo cáo thật đã sẵn sàng đúng object version.

## 22. Checkpoint format khi triển khai phiên bản mới

Một job đang chạy dở ở ứng dụng V1, sau deploy V2 có thể gặp: `ExecutionContext` serialized format cũ không deserialize được; reader query/filter/order thay đổi; step name/ItemStream name đổi; CSV parser đếm records khác; API pagination token cũ hết hạn; hoặc migration làm input schema khác trước.

### 22.1. Migration policy phải có chủ đích

- Giữ V1 workers xử lý hết jobs cũ; V2 chỉ chạy new runs.
- Viết converter/upcaster của checkpoint và input schema.
- Fail restart rõ, operator chọn replay từ snapshot có audit.
- Lưu job-definition version, checkpoint-schema version và source query fingerprint ngay khi tạo run.
- Giữ stable operation/idempotency keys giữa versions khi vẫn cùng logical run.

**Không tự reset cursor về 0 khi deserialize lỗi.** Điều đó có thể gửi lại payment/email hoặc tạo duplicate. Nếu V2 cam kết resume V1, regression test cần có persisted V1 checkpoint fixture và test load sang V2.

### 22.2. Source schema/version cũng quan trọng

Nếu source table vừa migration, cùng cursor có thể mang nghĩa khác vì query đã đổi join/filter. Metadata nên lưu `inputSchemaVersion`, `queryFingerprint` và `snapshotId`; test restart với dữ liệu đã migrate theo policy.

## 23. Retention, audit và vận hành JobRepository

JobRepository/job state tích lũy nhiều executions; cleanup phải giữ khả năng recovery:

- Không xóa checkpoint của run chưa terminal hoặc còn unknown external effects.
- Completed jobs và error/skip audit có retention theo nghiệp vụ/pháp lý.
- Cleanup theo run owner, tenant/status, không `TRUNCATE` JobRepository trên shared DB.
- Serialized checkpoint cần migration/versioning nếu lưu lâu.
- Lease claim, stop, manual rerun và recovery decisions nên có audit.
- Rerun lịch sử không đồng nghĩa phải giữ raw transient checkpoint mãi, nhưng source/history phải đủ.

### 23.1. Dashboard cần hiển thị

| Trường | Câu hỏi |
|---|---|
| Job name, tenant, business date, revision | Logical run nào? |
| JobInstance/JobExecution IDs | Attempt nào? |
| Status và ExitStatus | FAILED, STOPPED, RUNNING hay COMPLETED? |
| Last committed cursor | Resume từ đâu? |
| Source snapshot/high-water mark | Phạm vi input nào? |
| Read/write/skip counts | Tiến độ thực sự? |
| Lease owner/epoch/heartbeat | Worker nào có quyền? |
| Last error/retry budget | Có tự recovery được? |
| Outbox/unknown outcomes | External effects đã terminal? |
| Start/update/complete timestamps | Có bị kẹt? |
| Checkpoint schema version | Code mới có khôi phục? |
| Reconciliation state | Còn orphan/missing effect? |

Không lưu credentials, raw tokens, PII hoặc payment payload vào `ExecutionContext`/logs; chỉ lưu identifiers/state tối thiểu.

## 24. Side effect phải idempotent theo business operation

| Effect | Stable key | Cần tránh |
|---|---|---|
| Report line | `(runId,sourceEntryId)` | Duplicate row khi restart |
| Charge payment | `paymentOperationId` | New key mỗi retry timeout |
| Notification | `(notificationType,recipientId,eventId)` | Duplicate email |
| Document generation | `(documentId,version)` | Object bytes khác metadata |
| Kafka publish | `eventId` | New event ID trên relay retry |
| Read model | `(projectionName,sourceEventId)` | Replay làm state quay ngược |
| CSV import record | `(fileDigest,logicalRowKey)` | File đổi nhưng dùng same cursor |
| Scheduled run | `(jobName,tenant,businessDate,revision)` | Cron tạo duplicate logical runs |
| Webhook | `(subscriptionId,eventId)` | Receiver không idempotent |

Dedupe theo `runId` không phù hợp nếu nghiệp vụ muốn xuất một revision mới của cùng report. Dedupe `sourceEntryId` toàn hệ thống có thể ngăn hai reports hợp lệ cùng chứa record. Chọn **đúng scope** và test same key/different payload theo policy.

## 25. Timeout, retry/backoff và failure classification

Khi dependency outage hoặc DB deadlock, retry quá nhanh có thể làm job không tiến, lease hết hạn và worker khác claim run. Retry vô hạn che business failure.

```text
Transient database error
  -> retry entire transaction with bounded backoff
  -> nếu recovered: commit same chunk
  -> nếu budget exhausted: FAILED/PENDING_RETRY
  -> giữ last committed cursor
  -> alert với runId + error category
```

| Lỗi | Xử lý | Điều kiện |
|---|---|---|
| SQL deadlock/serialization conflict | Retry transaction có giới hạn | Không duplicate output |
| DB unavailable | Backoff/failure state | Cursor không advance |
| Invalid input schema | Quarantine/skip theo contract | Không retry vô hạn |
| HTTP timeout sau gửi | Unknown outcome | Provider key + reconcile |
| HTTP 429 | Backoff/Retry-After | Honor rate limit |
| Unique conflict vì same operation commit | Idempotent success sau verify | So payload/owner |
| Constraint conflict do dữ liệu khác | Integrity incident | Không tự coi success |
| Disk full/temp file failure | Cleanup/retry sau remediation | Dọn partial data |
| Checkpoint format không tương thích | Fail fast/manual recovery | Không reset cursor mù |
| Lease epoch lost | Dừng worker | Fencing |
| Double scheduler trigger | Join/reject existing run | Unique logical key |
| Job timeout nhưng DB call còn chạy | Cancel/recovery có fencing | Không giả định abort tức thì |

### 25.1. Retry chồng nhiều tầng

Scheduler, Spring Batch retry/skip, service-level `@Retryable`, HTTP client và outbox relay có thể nhân số attempts. Phân định tầng sở hữu retry. Với effect không atomic, giữ cùng operation key qua mọi tầng và reconcile unknown outcomes.

### 25.2. FAILED không có nghĩa mọi effect đều rollback

Job FAILED ở chunk 70 có thể đã commit 69 chunks trước. Lỗi chunk 70 không rollback 69 commits. Test phải kiểm **committed state theo từng chunk**, không mặc định JobExecution FAILED là output rỗng.

## 26. Chọn tầng kiểm thử cho checkpoint và restart

Một bộ test có thể chia theo **ranh giới tin cậy**:

| Tầng | Hạ tầng | Điều chứng minh | Chưa chứng minh |
|---|---|---|---|
| Unit reader/cursor | JUnit + data cố định | Cursor calculation, boundary logic | DB transaction/locking |
| Repository integration | PostgreSQL Testcontainers | Durable checkpoint, unique, CAS, rollback | Process restart/external effects |
| Custom worker integration | Spring TestContext + PostgreSQL | Chunk commit, resume, output uniqueness | Kafka nếu chưa dùng |
| Spring Batch integration | `@SpringBatchTest` + JobRepository SQL | FAILED → execution mới, ExecutionContext restore | JVM hard crash |
| Worker-process test | Two processes + PostgreSQL | Progress sống qua process kill | Provider idempotency nếu chưa test |
| HTTP contract test | Stub provider | Timeout/retry key/unknown outcome | Production provider behavior |
| Broker/outbox test | Kafka/RabbitMQ Testcontainers | Redelivery/retry không duplicate effect | Snapshot input nếu chưa kiểm |
| Scheduler multi-worker test | DB + concurrent workers | Logical run uniqueness, lease/fencing | K8s CronJob deployment |
| Deployment smoke | Real scheduler/network/config | DNS/TLS/operability | Destructive fault injection |

**Không gọi một test chỉ throw exception là hard-kill test.** Fault injection trong JVM có giá trị khi gắn với commit boundary cụ thể.

### 26.1. Scenarios tối thiểu

1. Run từ đầu → output đúng và status terminal.
2. Fail trước chunk commit → output và cursor rollback.
3. Fail sau chunk commit → restart từ cursor mới, không duplicate.
4. Same identifying JobParameters → restart FAILED execution trong cùng JobInstance.
5. Completed instance không bị launch mù.
6. Duplicate scheduler trigger → một logical run.
7. Two workers claim lease → một owner, epoch cũ không commit.
8. HTTP success nhưng local timeout → same key/reconciliation.
9. Input thay đổi khi pause → snapshot/cursor policy không bỏ sót.
10. Checkpoint version không tương thích → migrate/reject rõ, không reset.

## 27. JUnit, Spring TestContext và PostgreSQL Testcontainers

Gradle Kotlin DSL ví dụ với Spring Boot 3.x/Spring Batch 5.x/Testcontainers Java 1.x tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-batch")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.batch:spring-batch-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Dependencies/Java/Testcontainers API có thể đổi giữa major versions. Dùng PostgreSQL thật để kiểm row locks, unique constraints, rollback; H2 không đủ thay thế khi test production SQL semantics.

### 27.1. Spring Boot test context

```java
@Testcontainers
@SpringBootTest(
    classes = BillingExportApplication.class,
    properties = {
        "spring.batch.job.enabled=false"
    }
)
class ExportCheckpointIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkpoint_it");

    @DynamicPropertySource
    static void dbProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReportChunkProcessor processor;

    // Migrations tạo ledger_entries/report_entries/job_runs.
}
```

`BillingExportApplication` và schemas là prerequisites, không tự tồn tại trong snippet. Nếu dùng JobRepository, tạo `BATCH_*` tables bằng migration **hoặc** test-only initialization tương thích, không đồng thời hai cách làm trùng schema. `spring.batch.job.enabled=false` tránh auto-run khi chưa seed fixtures.

### 27.2. Fixture phải commit trước khi worker đọc

```text
tenantId  = UUID riêng cho test
runId     = UUID riêng cho logical run
sourceIds = 8 IDs do DB cấp, ORDER BY id
status    = RUNNING
cursor    = 0
snapshot  = 8 rows đã commit trước job run
```

Tránh `@Transactional` trên toàn JUnit method khi cần chứng minh worker đã commit; dữ liệu seed trong transaction test chưa commit có thể không nhìn thấy từ worker thread. Query committed rows sau handler method hoàn tất.

### 27.3. Assert exact set, không chỉ COUNT

Nếu expected IDs là `{A,B,C,D,E,F,G,H}`, count 8 vẫn có thể che duplicate A và thiếu H khi không có unique constraint. Assert:

- Output source IDs set bằng expected set.
- Count từng `(runId,sourceEntryId)` = 1.
- Amount/currency hoặc checksum đúng source.
- Cursor bằng final key của snapshot.
- Terminal status đúng, không có pending operation.
- Không có output lạc sang tenant/run khác.

### 27.4. Spring context cache và container lifetime

JUnit `@Container static` thường sống theo test class, Spring TestContext có thể reuse cached `ApplicationContext` qua classes. Cached datasource trỏ mapped port của container đã dừng làm toàn suite fail. Cần container/context lifecycle tương thích; `@DirtiesContext` không cleanup rows đã commit trên shared DB.

## 28. Kiểm chunk rollback và restart trong custom worker

Giả sử `ReportChunkProcessor.processNext(runId,chunkSize)` ở mục 13 commit report writes và checkpoint chung PostgreSQL transaction.

### 28.1. Happy path nhiều chunks

```java
@Test
void processesEightRowsInThreeChunks() {
    UUID runId = UUID.randomUUID();
    UUID tenantId = UUID.randomUUID();

    List<Long> ids = seedEightCommittedLedgerRows(
        tenantId
    );

    createRunningJob(
        runId, tenantId, ids.get(ids.size() - 1)
    );

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readCursor(runId)).isEqualTo(ids.get(2));

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readCursor(runId)).isEqualTo(ids.get(5));

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(2);
    assertThat(readCursor(runId)).isEqualTo(ids.get(7));

    assertThat(processor.processNext(runId, 3))
        .isZero();

    assertReportContainsExactly(runId, ids);
}
```

Các helpers `seedEightCommittedLedgerRows`, `createRunningJob`, `readCursor` và `assertReportContainsExactly` phải được implement với DB fixtures thật. `processNext` chưa tự đánh COMPLETED khi empty, nên đây không phải test terminal-state transition.

### 28.2. Fail trước checkpoint: rollback cả output

Thêm interface test hook với no-op production implementation:

```java
interface ChunkFaultHook {
    void beforeCheckpoint(UUID runId);
    void afterCommittedChunk(UUID runId);
}
```

`beforeCheckpoint` được gọi trong `ReportChunkProcessor` **sau insert output, trước checkpoint UPDATE, vẫn trong transaction**. Nó throw unchecked exception đúng một lần.

```java
@Test
void failureBeforeCheckpointRollsBackOutputs() {
    UUID runId = seedRunWithThreeRows();

    faultHook.failOnceBeforeCheckpoint(runId);

    assertThrows(
        SimulatedCrashException.class,
        () -> processor.processNext(runId, 3)
    );

    assertThat(readCursor(runId)).isZero();
    assertThat(readReportCount(runId)).isZero();

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readReportCount(runId)).isEqualTo(3);
}
```

`processor` phải là Spring-managed bean được gọi qua transactional proxy; nếu self-invocation bỏ proxy, test không còn kiểm transaction dự kiến. Hook phải inject vào đúng production code path, không chỉ làm test method throw.

### 28.3. Crash sau commit: tiếp tục từ cursor mới

`afterCommittedChunk` nằm trong coordinator **ngoài** transactional method và chỉ chạy sau `processNext` trả về:

```java
@Test
void failureAfterCommitResumesFromDurableCursor() {
    UUID runId = UUID.randomUUID();
    List<Long> ids = seedEightRowsAndRun(runId);

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);

    faultHook.failOnceAfterCommittedChunk(runId);

    assertThrows(
        SimulatedCrashException.class,
        () -> coordinator.processOneChunk(runId, 3)
    );

    // Coordinator commit chunk thứ hai trước khi throw.
    assertThat(readCursor(runId)).isEqualTo(ids.get(5));

    // New call đọc progress từ PostgreSQL.
    assertThat(processor.processNext(runId, 3))
        .isEqualTo(2);

    assertReportContainsExactly(runId, ids);
}
```

`coordinator.processOneChunk` giả định gọi processor xử lý IDs 4–6 rồi gọi hook sau commit; không tự mở outer transaction. Test này tái hiện logical crash window, chưa phải hard OS kill. Fault hook theo runId để tránh nhiễu khi tests song song.

## 29. Spring Batch restart: hai JobExecutions, một JobInstance

Ví dụ test Spring Batch: source có 8 rows, chunk size 3, reader `ItemStream` lưu state ở `ExecutionContext`. Một test-only writer ném lỗi **lần đầu chunk chứa row thứ 4**, trước khi ghi output chunk này. Execution đầu FAILED sau chunk 1 đã commit; execution thứ hai dùng identifying parameters cũ và tiếp tục.

### 29.1. Fail-once writer

```java
final class FailOnceOnFourthRow
        implements ItemWriter<ExportRow> {

    private final AtomicBoolean firstFailure =
        new AtomicBoolean(true);

    private final JdbcTemplate jdbc;

    FailOnceOnFourthRow(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends ExportRow> chunk) {
        boolean hasFourth = chunk.getItems()
            .stream()
            .anyMatch(item -> item.ordinal() == 4);

        if (hasFourth
                && firstFailure.compareAndSet(true, false)) {
            throw new SimulatedCrashException(
                "Fail second chunk once"
            );
        }

        for (ExportRow row : chunk) {
            jdbc.update(
                """
                INSERT INTO report_entries
                    (run_id, source_entry_id,
                     amount_minor, currency)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (run_id,source_entry_id)
                DO NOTHING
                """,
                row.runId(),
                row.sourceEntryId(),
                row.amountMinor(),
                row.currency()
            );
        }
    }
}
```

`ExportRow.ordinal()` là test fixture row ordinal; writer phải là bean của step và dùng transaction manager/datasource phù hợp. `AtomicBoolean` chỉ phục vụ test **cùng JVM**; hard process restart cần failpoint được điều phối theo attempt bên ngoài memory.

### 29.2. Hai launches cùng identifying parameters

```java
@Test
void failedExecutionRestartsSameJobInstance()
        throws Exception {

    UUID tenant = UUID.randomUUID();
    UUID runId = UUID.randomUUID();

    seedEightCommittedRows(tenant, runId);

    JobParameters params = new JobParametersBuilder()
        .addString("tenantId", tenant.toString(), true)
        .addString("runId", runId.toString(), true)
        .toJobParameters();

    JobExecution first = jobLauncher.run(
        billingExportJob, params
    );

    assertThat(first.getStatus())
        .isEqualTo(BatchStatus.FAILED);
    assertThat(readReportCount(runId))
        .isEqualTo(3L);

    JobExecution second = jobLauncher.run(
        billingExportJob, params
    );

    assertThat(second.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);

    assertThat(second.getJobInstance().getInstanceId())
        .isEqualTo(
            first.getJobInstance().getInstanceId()
        );

    assertThat(second.getId())
        .isNotEqualTo(first.getId());

    assertReportContainsExactlyEightEntries(runId);
}
```

**Test skeleton:** cần `@SpringBatchTest`/`@SpringBootTest`, `JobLauncher`, `billingExportJob`, step-scoped restartable reader, PostgreSQL JobRepository/schema, source fixtures và writer đúng. `JobLauncher.run` có thể trả về trước khi job terminal nếu cấu hình async executor; khi đó dùng `JobExplorer` và Awaitility đợi FAILED/COMPLETED trước khi assert. Với synchronous launcher, các assertions trực tiếp có nghĩa.

### 29.3. Kiểm metadata và output ngoài JobExecution status

- First execution FAILED, first chunk 3 output rows đã commit.
- Step ExecutionContext lưu reader progress sau chunk 1.
- Second execution thuộc **cùng JobInstance**, execution ID mới.
- Reader bắt đầu sau committed chunk, không skip rows 4–8.
- Output chứa **đúng set** tám source IDs, mỗi ID một lần.
- Read/write/commit/rollback counters phản ánh behavior (retry/skip counts khác theo policy).
- Launch lại same completed identifying parameters bị từ chối hoặc không tạo output theo contract.
- Rerun với revision mới có JobInstance khác, test riêng.

**Hai calls `jobLauncher.run` trong cùng context chưa phải JVM crash.** Hard crash test cần tách attempts vào hai worker processes dùng **cùng persisted PostgreSQL**, không dựa vào static/test bean flag.

## 30. Kiểm race: duplicate launch, lease expiry và stale worker

### 30.1. Hai scheduler cùng tạo logical run

Cho hai threads/transactions cùng gọi `createOrResume(jobName,tenant,date,revision)`:

```java
@Test
void duplicateTriggerCreatesOneLogicalRun()
        throws Exception {

    UUID tenantId = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 12, 11);

    List<UUID> runIds = raceTwoCalls(() ->
        coordinator.createOrResume(
            "billing-export", tenantId, day, 1
        )
    );

    assertThat(runIds).hasSize(2);
    assertThat(runIds.get(0))
        .isEqualTo(runIds.get(1));

    assertThat(countRuns(
        "billing-export", tenantId, day, 1
    )).isEqualTo(1L);
}
```

`raceTwoCalls` là helper dùng `ExecutorService`/`CountDownLatch`, không có sẵn trong JUnit. Kỳ vọng hai callers nhận cùng runId chỉ đúng nếu coordinator contract chọn **join existing**; thiết kế khác có thể trả conflict cho caller thua. Invariant quan trọng là **một** logical run record, không ép mọi API có cùng behavior.

### 30.2. Lease takeover và fencing test

```text
Given:
  Worker A claim R -> epoch 7.
  A bị pause trước business commit.
  Lease A hết hạn theo DB clock trong test-owned database.
  Worker B claim R -> epoch 8.

When:
  A cố commit chunk với epoch 7.
  B commit chunk với epoch 8.

Then:
  A transaction bị rollback, không lưu business effect.
  B output và checkpoint commit đúng một lần.
  Cursor tiến theo B, owner=B, epoch=8.
```

Dùng barriers/row locks/fault hook để ép interleaving; không dựa vào `Thread.sleep(15)`. Không thay system clock hoặc làm expired leases của job worker khác trong shared database.

### 30.3. Heartbeat test

- Owner epoch 8 heartbeat thành công → lease_until được gia hạn bằng DB clock.
- Old owner epoch 7 heartbeat → 0 rows.
- Worker A quan sát mất ownership → dừng làm work mới.
- Worker B tiếp tục không trùng effect/cursor.
- Nếu chunk giữ row lock quá lâu khiến heartbeat chậm, test/metrics phát hiện; không chỉ tăng lease vô hạn.

### 30.4. Fencing DB không chặn stale HTTP request

Một kịch bản quan trọng:

1. A gọi external provider với stable key K, provider thành công nhưng A timeout.
2. B takeover job và retry cùng item bằng **K**.
3. Provider stub/API trả cùng logical result, không tạo effect thứ hai.
4. B ghi outcome/reconcile rồi commit cursor.
5. Nếu provider không có idempotency/reconciliation, không khẳng định exactly-once.

## 31. Quan sát checkpoint và tình trạng kẹt

Một job RUNNING nhưng checkpoint không tiến trong nhiều giờ có thể đang retry vô hạn, deadlock, chờ downstream, bị mất heartbeat hoặc worker zombie. Theo dõi business progress:

| Metric | Ý nghĩa |
|---|---|
| `jobs_started_total` | Logical runs/executions bắt đầu |
| `jobs_restarted_total` | Số lần restart |
| `jobs_completed_total` | Terminal success |
| `jobs_failed_total` | Terminal failure |
| `checkpoint_commits_total` | Chunks progress đã commit |
| `last_checkpoint_age_seconds` | Thời gian không tiến |
| `checkpoint_cursor_lag` | Work thuộc snapshot còn lại |
| `chunk_commit_duration_seconds` | Transaction/chunk latency |
| `items_read_total` | Records được đọc |
| `items_written_total` | Output thực commit |
| `items_skipped_total` | Items skip theo policy |
| `replayed_items_total` | Items xử lý lại sau restart |
| `duplicate_effect_prevented_total` | Idempotency hits |
| `lease_takeovers_total` | Số lần đổi worker owner |
| `stale_fence_rejections_total` | Stale workers bị từ chối |
| `outbox_oldest_pending_age` | External delivery backlog |
| `unknown_outcome_operations_total` | Effects cần reconcile |
| `job_recovery_duration_seconds` | Từ lỗi tới hội tụ |
| `orphan_jobs_total` | Metadata RUNNING không có owner sống |

Không dùng raw runId/user ID làm metric labels cho mọi task nếu cardinality cao. Dùng correlation/run ID trong structured logs/traces có retention và redaction, không log secrets/financial payload.

### 31.1. Một log được kiểm soát thông tin

```json
{
  "jobName": "billing-export",
  "runId": "4f6af250-d9f8-4c51-97e7-98d713b89c9d",
  "executionAttempt": 2,
  "workerId": "worker-B",
  "leaseEpoch": 8,
  "chunkFromExclusive": 1000,
  "chunkToInclusive": 1100,
  "commitOutcome": "COMMITTED",
  "checkpointVersion": 23,
  "rowsWritten": 100,
  "restartedFromCheckpoint": true
}
```

Các values minh họa. Log phải phân biệt `WRITING` và `COMMITTED`; một checkpoint UPDATE chạy nhưng transaction chưa commit không phải state bền vững. Khi lỗi, ghi error category, expected/current cursor, lease epoch và operation keys đã redact.

## 32. Cô lập fixture, state và lifecycle trong CI song song

Checkpoint tests có state tồn tại lâu hơn một test method: `job_runs`, Spring Batch `BATCH_*`, input/output/outbox rows, leases/epochs, Kafka offsets, HTTP stub requests, report objects, scheduler triggers, executor threads, cached Spring context và fault hooks.

| Resource | Ownership | Cleanup |
|---|---|---|
| Logical job key | `jobName+tenant+date+revision` per scenario | Chỉ run test-owned |
| `runId` | UUID mới cho logical run | Checkpoint/output theo run |
| JobParameters | Same identifying values khi restart | Metadata đúng JobInstance |
| Source rows | Tenant/snapshot test-owned | Delete theo owner |
| Operation keys | Stable trong same retry, khác giữa runs | Outbox/provider requests |
| Lease owner/epoch | Chỉ của run test | Release/stop đúng worker |
| PostgreSQL DB | Container riêng hoặc schema/tenant riêng | Container teardown/owner delete |
| Scheduler trigger | Test-owned ID | Delete đúng trigger |
| Kafka topic/group | Test-owned nếu broker shared | Không reset offset worker khác |
| HTTP stub | Port/session test-owned | Reset calls theo scenario |
| Report object | Key run/UUID/version riêng | Delete đúng object/version |
| Test fault hook | Map theo runId | Clear sau test |
| Executor/process | Worker riêng của test | Stop/join trước teardown |
| Spring context | Gắn với containers còn sống | Không reuse port đã stop |

### 32.1. Dừng writers trước khi cleanup

Một test có thể delete `report_entries` khi worker đang chạy; worker lại insert rows sau cleanup và làm test kế tiếp lỗi. Thứ tự:

1. Chờ terminal condition hoặc ghi nhận failure có bounded deadline.
2. Stop test-owned workers/relay/retry scheduler và đợi quiescent.
3. Cleanup DB rows theo runId/tenant, tôn trọng FK.
4. Cleanup objects, topics, queues, temp files theo owner.
5. Reset fault hooks/probes/leases và close connections.
6. Đóng containers đúng lifecycle; không để cached Spring context giữ endpoint cũ.

Không `TRUNCATE BATCH_JOB_EXECUTION` hoặc `DELETE FROM job_runs` toàn bảng trong shared DB. Không kill global scheduler/production worker để test.

### 32.2. Một test restart phải tự có cả hai attempts

Không dựa vào test A tạo data cho test B chạy sau qua `@TestMethodOrder`, trừ khi cố ý tổ chức một stateful test workflow được quản lý trong cùng scenario. Mỗi restart integration test nên tự seed input, chạy first attempt, inject fault, chạy second attempt, assert state và cleanup.

### 32.3. Bounded async wait thay sleep

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(readJobStatus(runId))
            .isEqualTo("COMPLETED");
        assertThat(readReportCount(runId))
            .isEqualTo(8L);
    });
```

`20 seconds` là timeout ví dụ, không phải production SLA. Khi timeout, log committed cursor, error category, lease epoch, JobExecution ID, outbox pending và worker status. Không tăng `Thread.sleep` như cách che bug concurrency.

## 33. Ma trận kiểm thử checkpoint/restart/recovery

| ID | Scenario | Assertion |
|---|---|---|
| B01 | Run hết input | COMPLETED, exact output set |
| B02 | Chunk commit thành công | Cursor đúng last committed key |
| B03 | Throw sau fetch trước write | Cursor không đổi |
| B04 | Throw sau some writes trước commit | Output/cursor rollback |
| B05 | Throw sau checkpoint update trước commit | Không có progress giả |
| B06 | Throw sau commit trước response | Resume sau committed cursor |
| B07 | FAILED execution, same identifying params | Same JobInstance, new JobExecution |
| B08 | Launch lại COMPLETED instance | Không rerun mù |
| B09 | Tăng identifying revision | New instance theo contract |
| B10 | Thêm identifying timestamp mỗi launch | Test phát hiện không restart thật |
| B11 | Non-unique sort key | Test phát hiện skipped/duplicate rows |
| B12 | Sparse source IDs | Keyset không lệch |
| B13 | ID nhỏ commit sau ID lớn | Snapshot/CDC policy bảo vệ |
| B14 | Insert/delete khi offset page | Có nguy cơ page shift |
| B15 | Composite timestamp + ID | Không bỏ rows trùng timestamp |
| B16 | Remote cursor token hết hạn | Fail/reconcile, không reset mù |
| B17 | CSV multiline UTF-8 | Resume đúng logical row |
| B18 | CSV source version bị thay | Checkpoint mismatch bị chặn |
| B19 | Duplicate cron triggers | Một logical run |
| B20 | Scheduler downtime | Misfire/business-date policy |
| B21 | Graceful stop trong chunk | STOPPED ở committed boundary |
| B22 | SIGKILL worker giữa transaction | Rollback và restart |
| B23 | Stale STARTED execution metadata | Controlled recovery |
| B24 | Lease takeover | New epoch đúng |
| B25 | Old epoch commit | Fencing rollback cả output |
| B26 | Old epoch heartbeat | Không gia hạn |
| B27 | Long chunk lock | Heartbeat starvation được phát hiện |
| B28 | HTTP success rồi local crash | Một downstream effect qua stable key |
| B29 | HTTP timeout unknown outcome | Query/reconcile |
| B30 | Outbox publish rồi crash | Stable event ID, consumer dedupe |
| B31 | Kafka offset failure sau DB commit | Redelivery an toàn |
| B32 | Kafka offset commit trước DB | Test phát hiện loss risk |
| B33 | ExecutionContext V1→V2 | Migrate hoặc fail rõ |
| B34 | Query/filter đổi sau deploy | Snapshot fingerprint guard |
| B35 | Skip invalid record | Audit + correct checkpoint |
| B36 | Deadlock retry | Không duplicate output |
| B37 | Partitioned step worker fail | Retry incomplete partitions |
| B38 | Object PUT xong, DB fail | Orphan/reconcile |
| B39 | ReportReady khi object chưa sẵn | Terminal ordering đúng |
| B40 | Rerun cùng ngày revision mới | Versioned result không phá run cũ |
| B41 | Four CI workers parallel | Không share jobs/keys ngoài ý muốn |
| B42 | Spring cached context trỏ container stop | Không dead endpoint |
| B43 | Chỉ assert count | Thêm exact set/invariants |
| B44 | Provider không có idempotency | Kết luận giới hạn/compensation |
| B45 | RUNNING nhưng cursor không tiến | Alert checkpoint age |
| B46 | Cleanup trước worker shutdown | Không để writer tái tạo rows |
| B47 | JobRepository/output khác datasources | Không giả atomic transaction |
| B48 | Shared test fault flag | Map theo runId |
| B49 | Same idempotency key, payload khác | Integrity conflict |
| B50 | Cursor completed, outbox còn pending | Phân biệt queued vs delivered |

Không cần chạy cả 50 cases ở full E2E. B01–B16 là core checkpoint, B17–B23 recovery workflow, B24–B31 concurrency/external, B32–B40 schema/partitions và B41–B50 CI/operability.

## 34. Chẩn đoán khi job restart sai

| Triệu chứng | Nghi ngờ | Kiểm chứng |
|---|---|---|
| Restart từ đầu dù đã có checkpoint | Identifying params mới mỗi launch | JobInstance/JobParameters |
| Job báo already complete | Same completed JobInstance | Rerun vs restart |
| Job báo already running | Stale STARTED or live process | JobRepository/lease/process |
| Rows output trùng | Side effect và checkpoint không atomic | DB TX/idempotency |
| Rows thiếu | Cursor advance trước commit | Transaction boundaries |
| Source ID nhỏ bị bỏ sót | Sequence ID không theo commit order | Snapshot/CDC |
| Cursor cũ, external đã nhận | HTTP success trước local crash | Provider ledger |
| FAILED nhưng output không rỗng | Prior chunks commit | StepExecution metadata |
| Count đúng nhưng data sai | Missing rows + duplicate rows | Exact set/hash |
| Graceful stop không có tác dụng | Long chunk/blocked I/O | Worker/stop handling |
| Worker cũ ghi sau lease takeover | No fencing | Epoch conditional SQL |
| Heartbeat timeout khi DB busy | Long row locks | Lease design |
| Report object có, event không gửi | Outbox relay backlog | Outbox pending age |
| FileReady event có nhưng file 404 | Terminal state too early | Storage finalize |
| Restart V2 không deserialize context | Schema/serializer/step name đổi | Migration test |
| File resume giữa CSV quote | Offset sai boundary | Parser state |
| Cron tạo hai jobs cùng business date | Unique logical key/claim thiếu | DB unique constraint |
| Suite lỗi, class chạy riêng xanh | Shared fixtures/context cache | Resource ownership |
| Job stuck RUNNING sau process kill | Missing recovery/lease | Heartbeat/orphan monitor |
| Duplicate emails | Provider idempotency thiếu | Operation key |
| Dùng hai datasources | Checkpoint/effect khác TX | Transaction manager config |

### 34.1. Trình tự điều tra

1. Xác định job name, logical run key, JobInstance/JobExecution hoặc custom runId.
2. Đọc checkpoint và status **đã commit**, time/attempt và error.
3. Đối chiếu input snapshot/query fingerprint và source IDs còn lại.
4. Query output exact set, business idempotency keys, outbox/operation tables.
5. Xác định failpoint trước/giữa/sau DB commit hoặc external timeout.
6. Đối chiếu lease owner, epoch, heartbeat, process state.
7. Với Spring Batch, đọc StepExecution/ExecutionContext/identifying parameters.
8. Với external effects, kiểm provider outcome bằng stable key.
9. Với CI, kiểm container lifetime, shared DB/fixtures và background writers.
10. Thêm regression test đúng boundary, không chỉ nới timeout.

## 35. Bài thực hành tổng hợp: xuất báo cáo có thể restart an toàn

**Bối cảnh:** một ứng dụng Billing có job theo lịch `billing-export`. Mỗi tenant có một report cho business date D. Worker đọc `ledger_entries` từ PostgreSQL theo một input snapshot cố định, tạo `report_entries` và `report_outbox`, rồi relay gửi `ReportGenerated` tới Kafka. Một consumer khác có thể nhận message để tải report từ object storage. CI chạy ba hoặc bốn job tests song song.

### 35.1. Thiết kế dữ liệu đầu vào

```text
tenantId      = T (UUID của test)
runId         = R (UUID của test)
jobName       = billing-export
businessDate  = 2026-12-11
revision      = 1
snapshotId    = S
source items  = L1..L8 (IDs được commit trước khi chạy)
chunkSize     = 3

Expected chunks:
  Chunk A = L1,L2,L3
  Chunk B = L4,L5,L6
  Chunk C = L7,L8
```

`snapshotId`/horizon phải được tạo theo source contract đã được kiểm; trong test đơn giản, seed toàn bộ source rows rồi mới launch và không mutate chúng. Trong production, phải xử lý transaction commits đến muộn/immutable work set như các mục trước.

### 35.2. Scenario A — fail giữa chunk B, trước commit

**Given:** Chunk A đã commit, cursor = L3, output chứa L1–L3.

**When:** Worker đang xử lý chunk B, đã insert L4–L5 trong transaction nhưng fault hook ném unchecked exception trước commit/checkpoint.

**Then:** Chunk B rollback hoàn toàn, cursor vẫn L3, output vẫn chỉ L1–L3. Restart cùng run key xử lý L4–L8 và output cuối có đúng L1–L8, không trùng.

```text
Before failure:
  run R: lastCommitted=L3
  report rows = {L1,L2,L3}

During transaction:
  insert L4, insert L5
  fault before checkpoint -> rollback

After failure:
  run R: lastCommitted=L3
  report rows = {L1,L2,L3}

After restart:
  run R: COMPLETED
  report rows = {L1,L2,L3,L4,L5,L6,L7,L8}
```

### 35.3. Scenario B — commit B xong nhưng process chết

**Given:** Chunk A và B đã commit, cursor L6.

**When:** Process nhận fault ngay **sau DB transaction của B commit** nhưng trước caller ghi nhận success; worker mới restart.

**Then:** Worker mới đọc cursor L6 và chỉ xử lý L7–L8. Nếu framework có thể re-read B trong một failure window khác, unique report key vẫn ngăn double effect. Assert exact ID set, unique constraint, version và terminal status; không chỉ assert count = 8.

### 35.4. Scenario C — Kafka publish rồi relay crash

**Given:** Final job transaction đánh COMPLETED và tạo outbox event `ReportGenerated(eventId=E,runId=R)`.

**When:** Relay publish E vào Kafka thành công rồi crash trước khi mark outbox sent; relay khác publish lại **cùng** E.

**Then:** Kafka có thể chứa hai records nhưng consumer của `ReportGenerated` áp dụng business effect một lần theo event ID. File report đã tồn tại đúng version/digest trước khi consumer được phép công bố. Nếu object chưa ready, job status cần phản ánh `PUBLISHING/PENDING` theo contract, không báo complete business quá sớm.

### 35.5. Scenario D — hai scheduler và lease takeover

**Given:** Hai scheduler triggers cùng logical job key; unique constraint tạo một run R. Worker A claim epoch 7.

**When:** A mất heartbeat; B claim epoch 8 và tiếp tục. A kết nối lại và cố cập nhật checkpoint epoch 7.

**Then:** Conditional SQL reject A, rollback business effect của A trong DB transaction. B commit đúng một output/chunk, không tồn tại hai owners có quyền cùng epoch. Nếu A đã gọi external provider trước takeover, provider idempotency/reconciliation xử lý request cũ.

### 35.6. Scenario E — source file đổi trong lúc pause

**Given:** Job import CSV từ object version V1, checkpoint row 10.000, digest H1.

**When:** File cùng tên bị thay bằng V2/digest H2; job được restart.

**Then:** Job **không** resume V1 checkpoint trên V2 mà không có xác nhận. Nó fail với checkpoint/source-version mismatch hoặc tạo run mới/reprocess theo policy. Không đánh COMPLETED dù byte offset còn hợp lệ về mặt kỹ thuật.

### 35.7. Tiêu chí chấp nhận

- Source snapshot/job identity cố định và được truy vết.
- Checkpoint chỉ đại diện committed effects.
- JobRepository và business datasource có transaction arrangement được kiểm.
- Không có lost/duplicate output records; kiểm exact set và row values.
- External operations có stable keys và đường reconcile timeout.
- Replays, failed attempts và restarts không gây outbox event trùng ý nghĩa.
- Lease epochs chặn stale owners trong DB; external side effects có lớp bảo vệ riêng.
- Test dùng PostgreSQL thật, JUnit/Spring TestContext và container lifecycle phù hợp.
- Test async có bounded waits, diagnostic fields và cleanup theo ownership.
- Không yêu cầu một test khác chạy trước để cung cấp checkpoint.

## 36. Câu hỏi tự đánh giá

1. Checkpoint khác retry và restart ở điểm nào?
2. Vì sao `lastReadId` khác `lastCommittedId`?
3. Nếu checkpoint commit trước DB output, crash gây hậu quả gì?
4. Nếu HTTP charge thành công nhưng DB checkpoint chưa lưu, restart có thể làm gì sai?
5. `JobInstance` khác `JobExecution` và `StepExecution` thế nào?
6. Identifying `JobParameters` quyết định logical run ra sao?
7. Vì sao thêm identifying timestamp vào mỗi launch có thể phá restart?
8. `ExecutionContext` có vai trò gì trong `ItemStream.open/update/close`?
9. JobRepository metadata có atomic với HTTP provider không?
10. Vì sao `BatchStatus.FAILED` không có nghĩa tất cả DB writes rollback?
11. Chunk size ảnh hưởng restart waste và lock contention thế nào?
12. Khi nào `rows.isEmpty()` đủ để coi một batch đã COMPLETED?
13. Tại sao offset-based pagination rủi ro trên source mutable?
14. Cursor `created_at` cần thêm `id` khi có timestamps trùng không?
15. Vì sao sequence ID lớn hơn chưa chắc commit sau ID nhỏ hơn?
16. Trong file CSV có quoted multiline fields, byte offset có an toàn để seek không?
17. Nếu file source bị overwrite V2, có được dùng checkpoint V1 không?
18. Khi hai schedulers cùng fire cron, cơ chế nào chặn hai logical job rows?
19. `@Scheduled` có lưu checkpoint bền vững tự động không?
20. Quartz JobStore và Spring Batch JobRepository giải quyết những nhu cầu khác nhau thế nào?
21. Lease hết hạn có tự làm worker cũ ngừng ghi không?
22. Fencing epoch phải được kiểm ở điểm nào trong DB transaction?
23. Fencing PostgreSQL có ngăn được HTTP call đã gửi trước đó không?
24. Heartbeat dùng DB clock giúp giải quyết vấn đề gì?
25. Vì sao graceful stop và SIGKILL cần test khác nhau?
26. Một test ném exception sau commit có chứng minh JVM process kill không?
27. Để kiểm restart ở process khác, cần giữ những resources nào sống?
28. Vì sao cần query exact output ID set chứ không chỉ `COUNT(*)`?
29. Khi Kafka offset đã commit nhưng DB effect chưa commit, lỗi gì có thể xảy ra?
30. Vì sao outbox publish lại cùng eventId sau relay crash?
31. Spring context cache có thể làm test kết nối tới container đã dừng thế nào?
32. Chạy bốn CI workers cần cô lập job parameters và fault hooks ra sao?
33. Nếu một `ExecutionContext` V1 không parse ở code V2, tự reset cursor có an toàn không?
34. Nếu job COMPLETED nhưng outbox còn pending, status đó mang nghĩa gì?
35. Khi nào dùng provider reconciliation thay vì retry mù?
36. Với invalid source item bị skip, checkpoint có được advance không?
37. Khi nào nên kiểm read model của báo cáo bằng eventual consistency polling?
38. Trong một job partitioned, tại sao không đủ lưu một global lastId?
39. Nếu Redis giữ checkpoint nhưng bị eviction, phải xử lý thế nào?
40. Làm sao chứng minh failed job không làm thay đổi data của tenant khác?

## 37. Checklist trước khi đưa job restart integration tests vào CI

- [ ] Có định danh logical job run theo job name, tenant, business date và revision theo domain.
- [ ] Đã phân biệt restart cùng JobInstance và rerun tạo logical instance mới.
- [ ] Không thay identifying JobParameters tùy tiện trên mỗi attempt.
- [ ] Checkpoint được lưu bền vững, không chỉ trong JVM memory.
- [ ] Tên field checkpoint thể hiện chính xác trạng thái đã commit.
- [ ] Source input có snapshot/commit-order policy phù hợp; không tin max sequence ID mù.
- [ ] SQL reader có unique stable ordering, keyset/composite cursor và index phù hợp.
- [ ] Remote API cursor/query fingerprint/expiry được kiểm theo contract.
- [ ] File import lưu source digest/version và parser-state/record boundary đúng.
- [ ] Output và checkpoint trong cùng DB transaction khi có thể.
- [ ] Một chunk rollback thì cả business effect và cursor rollback.
- [ ] Một chunk đã commit rồi caller crash thì restart không làm mất/trùng.
- [ ] External effect có idempotency key, outbox hoặc reconciliation.
- [ ] Không coi broker ACK/send success là business effect completed.
- [ ] Job terminal state chỉ được công bố sau output đã đạt đúng business boundary.
- [ ] Có kiểm `JobRepository` metadata và `ExecutionContext` ở PostgreSQL thật.
- [ ] Spring Batch reader/writer có restartability và stream names đúng khi cần.
- [ ] FAILED/STOPPED/COMPLETED/ABANDONED recovery policies đã được định nghĩa.
- [ ] Không tự SQL update mọi JobExecution RUNNING thành FAILED trên DB chung.
- [ ] Graceful stop và hard crash được kiểm ở các tầng tương ứng.
- [ ] Có ít nhất một test fault trước commit và sau commit.
- [ ] Có test duplicate launch/unique run key dưới concurrency.
- [ ] Có lease ownership/heartbeat và fencing epoch nếu multi-worker.
- [ ] Stale epoch không thể commit business output + checkpoint trong DB.
- [ ] External calls của stale workers có idempotency/reconcile riêng.
- [ ] Retry/backoff/skip policies có budget, timeout và audit.
- [ ] Job FAILED vẫn được kiểm các chunks đã commit trước đó.
- [ ] Không reset cursor khi serialized context/schema không tương thích.
- [ ] Query filter/source schema version có migration/restart tests.
- [ ] Completed run có retention và cleanup policy tránh mất audit.
- [ ] Bounded polling thay `Thread.sleep` cho async status/outputs.
- [ ] Assertions kiểm exact output ID set, values, uniqueness và tenant ownership.
- [ ] Report object/storage/output version được verify nếu job tạo file.
- [ ] Outbox event ID ổn định qua relay retries; consumer dedupe.
- [ ] Mọi fixture runId/tenant/input IDs/operation keys do test sở hữu.
- [ ] JobParameters dùng lại đúng khi restart, khác khi logical run mới.
- [ ] Fault hooks/test-only probe được scope theo runId, không dùng global flag chung.
- [ ] Scheduler/worker process dừng trước khi cleanup DB/objects/queues.
- [ ] Spring context cache và Testcontainers lifetime được quản lý đồng bộ.
- [ ] Không xóa shared job metadata, reset Kafka offsets hoặc truncate DB người khác.
- [ ] Không dùng credentials/PII/real payment provider trong fixtures.
- [ ] Metrics ghi last checkpoint age, retries, lease takeover và unknown outcomes.
- [ ] Có ít nhất một scenario restart full process nếu hard-crash safety là yêu cầu trọng yếu.
- [ ] Bộ test chạy riêng, toàn suite và song song không phụ thuộc thứ tự.
- [ ] Báo cáo giới hạn rõ điều đã kiểm: retry, SQL transaction, Spring Batch restart, OS kill hay external recovery.

## Kết luận

**Checkpoint đáng tin không phải là “vị trí đọc gần nhất”, mà là bằng chứng có thể phục hồi về phần công việc đã được xử lý theo đúng ranh giới commit.** Khi job bị ngắt, tiến độ phải tồn tại ngoài JVM, gắn với logical run và snapshot dữ liệu đúng. Restart phải tiếp tục từ committed checkpoint hoặc replay phần chưa chắc chắn **một cách idempotent**, thay vì suy đoán theo bộ đếm trong RAM hoặc tạo JobInstance mới mỗi lần chạy.

Spring Batch `JobRepository` và `ExecutionContext` cung cấp nền tảng mạnh cho chunk processing, nhưng không tự atomic hóa HTTP calls, Kafka publishes, object storage hay nhiều database độc lập. Những ranh giới đó cần transaction phù hợp, outbox/operation ledger, provider idempotency, reconciliation, lease và fencing khi nhiều workers có thể chạy cùng job.

Trong **integration test**, hãy dùng **JUnit, Spring TestContext và PostgreSQL Testcontainers** để ngắt execution trước/sau chunk commit, restart đúng identifying parameters, kiểm committed cursor và **exact output set**, rồi bổ sung process-kill, broker và external-provider tests ở những rủi ro trọng yếu. Khi fixtures, job keys, leases và containers có ownership rõ trong CI, bộ test giúp bảo đảm rằng một job bị ngắt có thể tiếp tục đúng chỗ mà không mất dữ liệu hoặc tạo side effect trái hợp đồng.








