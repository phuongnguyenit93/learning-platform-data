# Retry, skip và xử lý bản ghi lỗi theo chính sách ứng dụng

> **Chương:** Tác vụ nền và theo lịch  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Một job nhập dữ liệu chạy lúc 02:00 có thể xử lý 9.999 bản ghi thành công rồi gặp bản ghi thứ 10.000 có ngày tháng sai. Nếu job thất bại hoàn toàn, hệ thống có thể không hoàn tất công việc còn lại; nếu cấu hình `skip(Exception.class)`, nó có thể **nuốt cả lỗi kết nối database, lỗi thanh toán hoặc lỗi code**, làm báo cáo trông như đã thành công. Nếu thử lại mọi lỗi vô hạn, một dòng dữ liệu vĩnh viễn sai có thể giữ một worker mãi. Nếu ghi “đã xử lý” trước khi transaction commit, lần chạy lại sẽ bỏ qua dữ liệu chưa được lưu.

**Retry, skip và xử lý bản ghi lỗi theo chính sách ứng dụng** là bài toán quyết định **lỗi nào có thể hồi phục, lỗi nào được phép bỏ qua có kiểm toán, lỗi nào buộc dừng job, và tác dụng phụ nào phải nguyên tử hoặc idempotent khi chạy lại**. Bài học không chỉ xét số lần retry mà đi xuyên các ranh giới: scheduler, Spring Batch step, chunk transaction, database, file/API nguồn, message broker, kho lưu lỗi, checkpoint/restart và CI.

Ví dụ xuyên suốt là một batch job nhập các dòng giao dịch từ bảng staging vào bảng `invoice_entries`. Một số dòng sai nghiệp vụ cần được cách ly trong `import_rejections`; kết nối PostgreSQL có thể lỗi tạm thời và được thử lại có giới hạn; bất kỳ lỗi cấu hình, mất tính nhất quán dữ liệu hoặc vượt tỷ lệ bản ghi lỗi đều phải dừng job để con người xử lý.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **retry** (thử lại), **skip** (chấp nhận bỏ qua có điều kiện), **fail** (dừng) và **quarantine/dead-letter** (lưu bản ghi lỗi để xử lý tiếp).
2. Thiết kế bảng quyết định dựa trên nguyên nhân lỗi, business criticality, tính idempotent và error budget.
3. Giải thích retry ở các tầng scheduler, job/step, chunk, item, JDBC, HTTP client và message listener khác nhau ra sao.
4. Cấu hình Spring Batch 5+ `faultTolerant().retry(...).retryLimit(...).skip(...).skipLimit(...)` với exception classes có chọn lọc.
5. Thiết kế reader, processor, writer, skip listener và kho lưu lỗi sao cho không mất dữ liệu trong transaction rollback/restart.
6. Phân biệt read skip, process skip, write skip, giới hạn skip tổng và các hệ quả khi writer hoặc transaction thất bại.
7. Thiết kế idempotency/unique constraints, JobRepository, JobParameters, restartability và cơ chế chống hai scheduled runs chồng nhau.
8. Kiểm thử bằng JUnit 5, `spring-batch-test`, Spring TestContext và PostgreSQL Testcontainers: transient retry thành công, permanent skip, vượt ngưỡng thất bại, rollback và restart.
9. Xác minh cách xử lý lỗi khi gọi HTTP, S3, Kafka hoặc một hệ thống khác không tham gia transaction PostgreSQL.
10. Xây dựng bộ test CI ổn định với failure injection tất định, đồng hồ/attempt counters rõ ràng, error report và quan sát không chứa dữ liệu nhạy cảm.

## 1. Tình huống xuyên suốt: nhập dữ liệu giao dịch theo ngày

Một ứng dụng có scheduler phát lệnh chạy job mỗi đêm. Job đọc `staging_invoice_rows` do một pipeline upstream đã tạo và được gắn một `import_id` cố định; validate từng dòng, chuẩn hóa và ghi `invoice_entries` vào PostgreSQL. Với những dòng sai nội dung, job lưu lý do vào `import_rejections`; các lỗi hạ tầng có thể retry hoặc khiến job dừng.

```mermaid
flowchart LR
    SCH["Scheduler @Scheduled / JobLauncher"] --> JOB["Spring Batch Job"]
    JOB --> R["ItemReader: staging rows"]
    R --> P["ItemProcessor: validate + normalize"]
    P --> W["ItemWriter: insert invoice entries"]
    W --> DB[("PostgreSQL")]
    P -.->|"Skip được phép"| Q["SkipListener / rejection row"]
    Q --> DB
    JOB --> REPO[("Spring Batch JobRepository")]
    DB -.-> OUT["Outbox events nếu cần Kafka"]
```

Giả sử đầu vào:

| row_key | import_id | amount | currency | Tình huống |
|---|---|---:|---|---|
| R-001 | import-2026-12-11 | 125000 | VND | Hợp lệ |
| R-002 | import-2026-12-11 | -50 | VND | Sai nghiệp vụ, có thể quarantine |
| R-003 | import-2026-12-11 | 230000 | VND | Hợp lệ; insert có thể gặp deadlock tạm |
| R-004 | import-2026-12-11 | 99999 | XXX | Currency không được chấp nhận |
| R-005 | import-2026-12-11 | 500000 | VND | Hợp lệ |

**Điều kiện nghiệp vụ cần làm rõ:** “Được skip” không có nghĩa bỏ dữ liệu không để lại dấu vết. Với dữ liệu thanh toán hoặc kế toán quan trọng, chính sách có thể yêu cầu **job FAILED nếu có bất kỳ dòng sai**, hoặc cho phép nhập phần đúng nhưng giữ rejection có trạng thái cần phê duyệt. Quy tắc trong bài là **ví dụ**, không thay thế yêu cầu của hệ thống thật.

### Hợp đồng đầu ra

Với ví dụ này, một job chỉ được công bố `COMPLETED_WITH_REJECTIONS` ở **báo cáo nghiệp vụ riêng** khi: tất cả dòng đã được phân loại, các rows hợp lệ đã commit, các rows lỗi cho phép bỏ qua đã được lưu bền vững, số lượng/tỷ lệ lỗi dưới ngưỡng và không còn lỗi hạ tầng. Spring Batch `BatchStatus.COMPLETED` **không tự biểu thị tất cả điều kiện đó**; cần job listener/report/metrics và guard cuối.

## 2. Bốn hành động khác nhau

| Hành động | Định nghĩa | Khi nào phù hợp? | Nếu dùng sai |
|---|---|---|---|
| **Retry** | Thử lại thao tác thất bại vì điều kiện có thể tự thay đổi | Timeout ngắn, deadlock, `429/503` theo contract | Lặp vô hạn, nhân đôi side effect |
| **Skip** | Chấp nhận không xử lý một item theo quy tắc đã phê duyệt | Dòng CSV bị lỗi dữ liệu, record không hợp lệ với ngân sách skip | Âm thầm mất dữ liệu quan trọng |
| **Fail / stop** | Chặn tiếp tục, đánh dấu job/step thất bại | DB không phục hồi, schema mismatch, security/invariant lỗi | Tắc nghẽn nếu mọi lỗi nhỏ đều fail |
| **Quarantine** | Lưu payload/ID, nguyên nhân, thời điểm, trạng thái để xử lý riêng | Lỗi vĩnh viễn có thể kiểm toán/re-drive | Dữ liệu lỗi bị chôn trong log hoặc DLQ không có owner |

“Retry rồi skip” có thể hợp lý cho một lỗi **theo bản ghi** được retry có giới hạn và sau đó chấp nhận bỏ qua. Nhưng retry một **lỗi DB toàn cục** rồi skip bản ghi hiện tại thường nguy hiểm: thất bại thật thuộc về hạ tầng chung chứ không phải nội dung của item.

### Không có một policy chung cho mọi exception

```java
// Anti-pattern: nuốt mọi sự cố, kể cả dữ liệu bị ghi thiếu.
stepBuilder.faultTolerant()
    .retry(Exception.class)
    .retryLimit(10)
    .skip(Exception.class)
    .skipLimit(1000);
```

Khi `skip(Exception.class)`, một lỗi `NullPointerException` trong processor hoặc `DataAccessResourceFailureException` trong writer có thể bị báo thành “dòng dữ liệu bẩn” và công việc tiếp tục sai. Phải dựa trên taxonomy **nguyên nhân và vùng side effect**, không chỉ tên lớp `Exception` chung chung.

## 3. Đơn vị của retry: cùng một từ nhưng khác phạm vi

```mermaid
flowchart TB
    SCH["Scheduler trigger"] --> J["JobExecution"]
    J --> ST["StepExecution"]
    ST --> CH["Chunk transaction"]
    CH --> ITEM["Item read/process/write"]
    ITEM --> HTTP["HTTP/JDBC/storage attempt"]
    ITEM -.-> Q["Skip/quarantine nếu được phép"]
```

| Tầng | Điều được thử lại | Ai quyết định? | Rủi ro chính |
|---|---|---|---|
| Scheduler | Khởi chạy job lần tiếp theo | Cron/fixedDelay/Quartz/orchestrator | Hai runs chồng nhau; cùng input xử lý lại |
| Job | Toàn job hoặc phần chưa hoàn tất | JobRepository/JobLauncher, JobParameters, restart | Input không ổn định, side effect lặp |
| Step | Step thất bại hay một partition | Spring Batch repository/restart | Steps đã commit khác không rollback cùng |
| Chunk | Một nhóm items trong transaction | Spring Batch retry/rollback | Processor/writer có thể được gọi lại |
| Item | Một row lỗi | `RetryPolicy`/`SkipPolicy` | Lần sau phải dùng cùng business identity |
| JDBC operation | Statement/transaction gặp lỗi | DB/client/Spring Retry | Connection/transaction đã aborted; cần transaction mới |
| HTTP call | Request tới provider | HTTP client/resilience layer | POST không idempotent có thể tạo side effect trùng |
| Kafka record | Message chưa ack/offset commit | Broker/listener error handler | Delivery at-least-once, duplicate effects |

Nếu mỗi HTTP call retry 3 lần, chunk retry 3 lần và scheduler tự chạy lại 4 lần, **số attempts thực tế có thể nhân lên** thay vì cộng lại. Tùy cấu hình, một logical operation có thể tới provider nhiều chục lần. Cần **overall time/attempt budget** và quan sát mọi tầng.

## 4. Phân loại lỗi trước khi viết cấu hình

Hãy thiết lập một bảng chính sách do application/domain sở hữu:

| Nhóm | Ví dụ | Retry? | Skip? | Lưu lỗi? | Kết quả mong muốn |
|---|---|---|---|---|---|
| **Validation cố định** | amount âm, currency không hợp lệ | Không | Có thể, trong hạn mức | Có, kèm row ID/lý do | Item quarantined, job tiếp |
| **Format parse lỗi** | CSV field sai ngày, thiếu cột bắt buộc | Không, nếu dữ liệu bất biến | Có thể nếu biết line/row | Có | Không lệch mapping dòng kế |
| **DB deadlock/serialization retryable** | Transaction bị chọn làm nạn nhân deadlock | Có, giới hạn | **Không** coi là lỗi dòng | Có operational metric | Retry transaction/abort nếu hết hạn |
| **DB connection mất** | Connection refused, pool/DB down | Có trong budget hạ tầng | **Không** | Incident/metrics | Job FAILED/STOPPED nếu không hồi phục |
| **Constraint unique do duplicate logical item** | Row đã import trong lần trước | Thường không | Không nhất thiết; no-op idempotent | Có audit nếu khác payload | Một business effect |
| **Constraint referential integrity** | Không tồn tại account | Tùy contract và khả năng chờ dữ liệu | Tùy policy | Có | Không bỏ qua nếu làm sai ledger |
| **Provider rate limit** | HTTP 429 có `Retry-After` | Có hạn mức | Tùy nghiệp vụ, thường không | Log/trạng thái pending | Retry bounded, có checkpoint |
| **Provider lỗi 503** | Service bảo trì | Có giới hạn | Thường không | Có | Job có thể dừng và restart |
| **Provider HTTP 400** | Payload permanent invalid | Không tự retry | Có thể quarantine theo domain | Có | Người sở hữu sửa |
| **Lỗi lập trình** | NPE, mapping bug, serialization sai assumptions | Không mặc định | Không | Incident/stack trace sanitized | Job FAILED để sửa code |
| **Không được phép truy cập** | 401/403, sai service credential | Không retry mù | Không | Security alert | Dừng và sửa cấu hình/quyền |
| **Schema version chưa hỗ trợ** | Event v9 trên processor v1 | Không | Theo policy quarantine, thường fail gate | Có | Không giải thích nhầm thành “bad row” |

**Một ngoại lệ cùng tên chưa chắc cùng chính sách:** `DataIntegrityViolationException` có thể là unique duplicate hợp lệ (nếu business key và payload khớp), foreign-key lỗi do dữ liệu sai, hoặc bug thứ tự ghi. Không skip toàn bộ exception class mà chưa kiểm soát SQLState/constraint name/bối cảnh nghiệp vụ.

## 5. Giới hạn retries, backoff, jitter và deadline tổng

Retry nên có:

- **Max attempts:** số lần thử tối đa, gồm lần đầu theo semantics API đang sử dụng.
- **Backoff:** thời gian giữa attempts, ví dụ exponential có upper bound.
- **Jitter:** xê dịch thời gian giữa workers, tránh tất cả retry đồng loạt.
- **Overall deadline:** không kéo dài quá ngân sách của job/chunk/operation.
- **Retry condition:** chỉ những lỗi có khả năng hồi phục; không retry validation lỗi vĩnh viễn.
- **Idempotency:** giữ cùng `business_operation_id` khi gọi lại.
- **Circuit breaker / rate limit:** bảo vệ provider khi lỗi lan rộng, không làm mục tiêu “thử cho đến khi thành công” bất tận.

Ví dụ số để tư duy:

```text
maxAttempts = 4 (attempt đầu + tối đa 3 retries)
delay = min(250 ms * 2^(retryNumber - 1), 2_000 ms)
jitter = random 0..100 ms mỗi lần
deadlineRemaining = jobDeadline - elapsed
Stop nếu no attempts/deadline remain.
```

Các số minh họa không phải cấu hình mặc định Spring Batch. `retryLimit(3)` ở Spring Batch cần hiểu theo semantics của **retry limit/attempt counting** trong version sử dụng; test nên assert số lần callback thực tế thay vì suy từ tên property. Một số tầng Spring Retry dùng `maxAttempts` tính cả lần đầu; tránh trộn API trong báo cáo.

### Vì sao không dùng `Thread.sleep` trong processor?

Ngủ trong processor có thể giữ chunk transaction, JDBC connection hoặc worker thread, làm dài timeout và gây lỗi khác. Với retry/backoff, dùng cơ chế được framework hỗ trợ và đo budget theo thực tế; nếu muốn trì hoãn hàng giờ, **đưa item về durable pending queue với `next_attempt_at`** thay vì giữ một thread ngủ.

## 6. Retry phải tôn trọng transaction boundary

Trong chunk-oriented Spring Batch, chunk items thường được xử lý trong một transaction cho reader/processor/writer theo cấu hình Step/transaction manager. Khi writer gặp exception và transaction rollback:

1. Các DB writes thuộc transaction ấy phải rollback.
2. Framework có thể **đọc lại hoặc process lại items** để retry/skip theo fault-tolerant strategy.
3. Processor có thể bị gọi lại đối với cùng item; side effects trong processor **không nên là HTTP mutation không idempotent**.
4. Khi một item bị skip ở writer, Spring Batch có thể phải xác định item lỗi bằng các lần thử/write lại; dự đoán chính xác số lần writer được gọi là vấn đề thuộc version/config và transaction behavior.
5. Khi transaction cuối cùng commit, JobRepository cập nhật trạng thái/đếm theo Spring Batch metadata. Không mặc định Kafka/HTTP/S3 cũng rollback theo.

```mermaid
sequenceDiagram
    participant S as Spring Batch Step
    participant DB as PostgreSQL
    participant API as External provider
    S->>DB: BEGIN chunk transaction
    S->>DB: INSERT valid row A
    S->>API: POST non-idempotent operation B
    API-->>S: Committed remotely
    S->>DB: INSERT row C => SQL failure
    S->>DB: ROLLBACK chunk (A,C)
    Note over S,API: Remote POST B không rollback
    S->>DB: BEGIN retry chunk
    S->>API: POST B một lần nữa
    Note over S,API: Duplicate external effect nếu thiếu idempotency
```

**Quy tắc thực hành:** dùng processor để validate/transform dữ liệu thuần, writer để ghi transactionally vào một database hoặc sinh outbox intent; đưa external HTTP/payment/email/Kafka publish ra một ranh giới retry/idempotency riêng. Nếu phải gọi provider từ writer, cần thiết kế status/reconciliation và test response-lost scenario, không tin `@Transactional` bảo vệ provider.

## 7. Retryable không đồng nghĩa skippable

Một phép thử hạ tầng hợp lệ:

```text
row R-003 valid
writer attempt #1 -> transient deadlock
transaction rollback
writer attempt #2 -> success
commit row
expected rejected rows for R-003 = 0
```

Ngược lại:

```text
row R-002 amount=-50
processor validation throws InvalidInvoiceRowException
no network/DB retry
skip according to approved budget
record rejection for R-002
continue processing R-003
```

Khi vượt quota skip, Step phải **FAILED** (hoặc state theo policy) và phần chưa commit có khả năng được chạy lại; không được viết listener bắt mọi exception, log rồi return khiến framework nghĩ item xử lý thành công. Nếu ứng dụng cần “dừng ngay khi có dòng sai”, policy đúng là fail-fast, không có skip.

## 8. Thiết kế schema PostgreSQL: input ổn định, output idempotent, lỗi có dấu vết

Đầu vào được đưa vào bảng staging **trước khi chạy job**. Một import được nhận diện bằng `import_id`; mỗi record có `row_key` ổn định. Đây là điều kiện cần để job restart sau failure mà vẫn nói về cùng tập dữ liệu.

```sql
CREATE TABLE staging_invoice_rows (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    account_id VARCHAR(80) NOT NULL,
    amount_text VARCHAR(80) NOT NULL,
    currency VARCHAR(8) NOT NULL,
    PRIMARY KEY (import_id, row_key)
);

CREATE TABLE invoice_entries (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    account_id VARCHAR(80) NOT NULL,
    amount NUMERIC(19, 2) NOT NULL
        CHECK (amount > 0),
    currency VARCHAR(8) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (import_id, row_key)
);

CREATE TABLE import_rejections (
    import_id VARCHAR(80) NOT NULL,
    row_key VARCHAR(80) NOT NULL,
    reason_code VARCHAR(80) NOT NULL,
    reason_message VARCHAR(500) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (import_id, row_key)
);

CREATE INDEX idx_import_rejections_reason
    ON import_rejections(import_id, reason_code);
```

**Vai trò của ba bảng:**

- `staging_invoice_rows` lưu input; đối với mỗi `import_id` **không được sửa/xóa/chen** rows trong thời gian Step đọc hoặc restart, trừ khi thiết kế snapshot/version rõ.
- `invoice_entries` chứa business effects với composite primary key `(import_id,row_key)`; nếu cùng chunk được ghi lại sau restart, lệnh idempotent có thể không tạo row trùng.
- `import_rejections` lưu lỗi vĩnh viễn được phép bỏ qua, có unique key; không để một retry tạo 5 bản ghi lỗi cho một row.

### Trạng thái job không phải trạng thái nghiệp vụ

Spring Batch có các bảng metadata riêng như `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, `BATCH_STEP_EXECUTION_CONTEXT`. Chúng lưu trạng thái Job/Step, counts và checkpoint của Spring Batch; **không thay thế** bảng `import_rejections` hoặc quy tắc nghiệp vụ xác nhận dữ liệu đã nhập hợp lệ. Schema metadata phải được khởi tạo bằng migration hoặc Boot/test setup phù hợp; không tự sửa trực tiếp các bảng đó để ép job “COMPLETED”.

### Constraint là tầng phòng vệ cuối

Nếu writer chỉ kiểm tra `SELECT exists` trước khi insert, hai job/partitions có thể cùng thấy false rồi insert trùng. Khóa unique thực trong PostgreSQL bảo vệ cạnh tranh; câu lệnh `ON CONFLICT DO NOTHING` có thể dùng cho **exactly same logical input**, nhưng phải xác định điều gì xảy ra khi payload với cùng key **đã thay đổi**. Nếu dùng immutable input snapshot, payload mismatch là bug/incident, không nên tự bỏ qua như duplicate bình thường.

## 9. Model item và lỗi validation có kiểu cụ thể

Ví dụ dùng record Java (Java 17+):

```java
import java.math.BigDecimal;

public record SourceInvoiceRow(
    String importId,
    String rowKey,
    String accountId,
    String amountText,
    String currency
) {}

public record InvoiceEntry(
    String importId,
    String rowKey,
    String accountId,
    BigDecimal amount,
    String currency
) {}

public final class InvalidInvoiceRowException
        extends RuntimeException {
    private final String reasonCode;

    public InvalidInvoiceRowException(
            String reasonCode, String message) {
        super(message);
        this.reasonCode = reasonCode;
    }
    public String reasonCode() { return reasonCode; }
}
```

`reasonCode` là mã ổn định để báo cáo và xử lý lại, ví dụ `INVALID_AMOUNT`, `UNSUPPORTED_CURRENCY`, `MISSING_ACCOUNT`. `message` nên là thông tin đã được làm sạch, không chứa toàn bộ PII hoặc raw CSV line; nếu cần giữ raw payload để sửa, đặt tại vùng dữ liệu bị giới hạn quyền và có retention policy.

## 10. ItemProcessor: phân biệt lỗi dữ liệu với lỗi hệ thống

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.stereotype.Component;

@Component
public class InvoiceRowProcessor
        implements ItemProcessor<SourceInvoiceRow, InvoiceEntry> {

    @Override
    public InvoiceEntry process(SourceInvoiceRow input) {
        if (input.accountId() == null ||
            input.accountId().isBlank()) {
            throw new InvalidInvoiceRowException(
                "MISSING_ACCOUNT", "Account id is missing");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(input.amountText());
        } catch (NumberFormatException | NullPointerException e) {
            throw new InvalidInvoiceRowException(
                "INVALID_AMOUNT", "Amount is not numeric");
        }

        if (amount.signum() <= 0 ||
            amount.scale() > 2 ||
            amount.precision() > 19) {
            throw new InvalidInvoiceRowException(
                "INVALID_AMOUNT",
                "Amount must be positive and fit NUMERIC(19,2)");
        }

        if (!"VND".equals(input.currency())) {
            throw new InvalidInvoiceRowException(
                "UNSUPPORTED_CURRENCY",
                "Currency is not supported for this import");
        }

        return new InvoiceEntry(
            input.importId(), input.rowKey(), input.accountId(),
            amount.setScale(2, RoundingMode.UNNECESSARY),
            input.currency());
    }
}
```

**Điều kiện:** Đây là chính sách dữ liệu ví dụ; trong thực tế VND có thể dùng amount không có phần thập phân, giới hạn precision/scale theo domain và cần currency whitelist có version/đơn vị rõ. Parser cố ý chuyển lỗi input thành **`InvalidInvoiceRowException`**, còn lỗi lập trình khác đi ra ngoài để Step FAILED; tránh `catch(Exception)` rồi gán “INVALID_AMOUNT” cho mọi sự cố.

### Vì sao processor nên gần như pure function?

Trong chunk rollback, Spring Batch có thể gọi lại processor cho cùng item. Nếu `process` gửi email, ghi một ledger ở DB khác hoặc gọi `POST /payments` không có idempotency, retry sẽ nhân đôi side effect. Processor mẫu chỉ validate và tạo `InvoiceEntry`, không có side effect. Nếu cần tra account DB, nên thiết kế lookup/transaction/cache nhất quán và kiểm thử transient errors, nhưng không gọi external mutation ngay trong processor.

### Dữ liệu skip là dữ liệu **có chủ đích**

Với bản ghi R-002, processor ném `InvalidInvoiceRowException("INVALID_AMOUNT",...)`. Nó chỉ được skip nếu Step policy cho phép và chưa vượt skip budget. Với bản ghi R-003, một exception kết nối DB từ writer **không** được biến thành `InvalidInvoiceRowException` chỉ để job chạy tiếp; đó là lỗi hạ tầng có thể retry hoặc fail.

## 11. ItemReader: giữ thứ tự và dataset ổn định để restart

`JdbcCursorItemReader` phù hợp khi đọc các rows staging theo thứ tự xác định; nó giữ cursor/kết nối trong vòng Step, cần cấu hình datasource/timeout/lifecycle đúng.

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceReaderConfiguration {
    @Bean
    @StepScope
    JdbcCursorItemReader<SourceInvoiceRow> invoiceReader(
            DataSource dataSource,
            @Value("#{jobParameters['importId']}") String importId) {
        return new JdbcCursorItemReaderBuilder<SourceInvoiceRow>()
            .name("invoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT import_id, row_key, account_id,
                       amount_text, currency
                  FROM staging_invoice_rows
                 WHERE import_id = ?
                 ORDER BY row_key
                """)
            .preparedStatementSetter(ps ->
                ps.setString(1, importId))
            .rowMapper((rs, rowNum) -> new SourceInvoiceRow(
                rs.getString("import_id"),
                rs.getString("row_key"),
                rs.getString("account_id"),
                rs.getString("amount_text"),
                rs.getString("currency")))
            .saveState(true)
            .build();
    }
}
```

**Ranh giới cần nhớ:** `saveState(true)` cho phép reader lưu checkpoint trong `ExecutionContext` theo framework; để restart đúng phải có **JobRepository persistent**, tên reader ổn định và dữ liệu input không đổi vị trí/ordering ngoài dự kiến. `ORDER BY row_key` cần total/deterministic order; khi paginating nhiều partitions, tránh overlap/gap. Một cursor reader không tự cung cấp snapshot xuyên nhiều lần job run nếu staging bị cập nhật.

### Khi đọc CSV thay vì staging database

Với `FlatFileItemReader`, parse error có thể là `FlatFileParseException` chứa line number; khi skip read error, `onSkipInRead(Throwable)` không có typed item. Muốn quarantine, phải định nghĩa format/source file ID/line number và cách lấy raw record an toàn; không giả định một item object tồn tại sau parser failure. Hơn nữa khi skip malformed multi-line CSV/quoted records, reader có thể mất đồng bộ với dữ liệu tiếp theo nếu parser không xử lý record boundaries đúng.

Trong ví dụ code chính, ta **không skip lỗi read**: reader đọc String columns thô vào `SourceInvoiceRow`, rồi processor phân loại validation; lỗi JDBC/read infrastructure làm job FAIL theo policy.

## 12. ItemWriter: ghi trong transaction và chịu được chạy lại

```java
import java.sql.PreparedStatement;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class InvoiceEntryWriter
        implements ItemWriter<InvoiceEntry> {
    private final JdbcTemplate jdbc;

    public InvoiceEntryWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends InvoiceEntry> chunk) {
        if (chunk.isEmpty()) return;

        jdbc.batchUpdate("""
            INSERT INTO invoice_entries
                (import_id, row_key, account_id, amount, currency)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (import_id, row_key) DO NOTHING
            """,
            chunk.getItems(),
            chunk.size(),
            (PreparedStatement ps, InvoiceEntry e) -> {
                ps.setString(1, e.importId());
                ps.setString(2, e.rowKey());
                ps.setString(3, e.accountId());
                ps.setBigDecimal(4, e.amount());
                ps.setString(5, e.currency());
            });
    }
}
```

Trong Spring Batch 5+, `ItemWriter.write(Chunk<? extends T>)` thay cho các signatures cũ dựa trên `List`; đoạn code dùng `JdbcTemplate.batchUpdate(String,Collection<T>,int,ParameterizedPreparedStatementSetter<T>)` với generic inference, yêu cầu Spring JDBC tương thích. Lệnh `ON CONFLICT` là **PostgreSQL-specific**; không lấy kết quả H2 làm bằng chứng PostgreSQL SQL dialect/locking đúng.

### Hai điều không được suy từ `ON CONFLICT DO NOTHING`

1. Khi row đã tồn tại nhưng có `amount` khác, đây có thể là **input collision** cần cảnh báo, không phải retry hợp lệ. Nếu business cho phép, thêm checksum/fingerprint/version vào business key và khi conflict so sánh payload; không âm thầm bỏ qua dữ liệu khác.
2. Lệnh được phép no-op trên duplicate chỉ khi bản ghi cũ đã được commit theo contract. Nếu transaction trước rollback, unique row chưa tồn tại và lần này phải insert.

### Writer exception khác processor validation

Ví dụ `DataIntegrityViolationException` do foreign key thiếu có thể phát sinh vì account ID trong staging không còn hợp lệ hoặc vì schema/migration sai. Đừng thêm `.skip(DataIntegrityViolationException.class)` chung chung. Nếu mục tiêu là lỗi dữ liệu account, hãy validate/chọn điều kiện rõ và quarantine một record **trước writer**, hoặc có policy xác nhận đúng constraint/SQLState và audit đầy đủ.

## 13. SkipListener: lưu rejection mà không để transaction “chặn sai”

Một skip không được tính là “đã xử lý” nếu hệ thống không thể truy vết bản ghi bị bỏ. Trong Spring Batch, `SkipListener` cung cấp callback tương ứng với read/process/write skip. Đối với ví dụ này, chỉ process validation error là skippable:

```java
import org.springframework.batch.core.SkipListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class InvoiceRejectionListener
        implements SkipListener<SourceInvoiceRow, InvoiceEntry> {
    private final JdbcTemplate jdbc;

    public InvoiceRejectionListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void onSkipInProcess(
            SourceInvoiceRow row, Throwable error) {
        if (!(error instanceof InvalidInvoiceRowException e)) {
            throw new IllegalStateException(
                "Unexpected skip reason", error);
        }

        jdbc.update("""
            INSERT INTO import_rejections
                (import_id, row_key, reason_code, reason_message)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (import_id, row_key)
            DO UPDATE SET
                reason_code = EXCLUDED.reason_code,
                reason_message = EXCLUDED.reason_message
            """,
            row.importId(), row.rowKey(),
            e.reasonCode(), e.getMessage());
    }
}
```

### Vì sao nên dùng cùng transaction manager?

Spring Batch có cơ chế gọi skip listener ở những thời điểm được thiết kế để đảm bảo thông báo skip trước commit, với các bảo đảm theo loại listener/version và fault-tolerant chunk transaction. Với `JdbcTemplate` dùng **cùng DataSource và PlatformTransactionManager** như business writer, rejection row có thể commit cùng chunk. Điều này cần được **kiểm chứng bằng integration test rollback/duplicate/restart**, không khẳng định mọi listener hay external HTTP logging đều tự atomic.

Nếu listener dùng `REQUIRES_NEW` hoặc gửi rejection sang **DB khác/Kafka/HTTP** rồi transaction nghiệp vụ rollback, rejection có thể tồn tại dù item vẫn sẽ được retry. Đó có thể là audit attempt hợp lệ, nhưng không tương đương “bản ghi đã bị skip vĩnh viễn”. Phân biệt **attempt log** với **terminal rejection record**.

### Lỗi lưu rejection có được bỏ qua không?

Không. Nếu chính `import_rejections` không ghi được do PostgreSQL lỗi, policy có thể yêu cầu **job fail**; không nên return success mà bỏ mất bản ghi cần điều tra. Nếu khối lượng rejection lớn, có thể dùng durable error outbox/table cùng transaction và worker xuất báo cáo sau, nhưng không giảm tính bền vững chỉ vì callback “nên nhanh”.

### Skip listener không sửa được exception phân loại sai

Nếu toàn Step dùng `skip(Exception.class)`, listener sẽ được gọi cho cả lỗi hệ thống và có thể cố ghi reason `UNKNOWN`; đó vẫn là policy sai. Trước hết cần `SkipPolicy`/exception allowlist đúng, sau đó mới bảo đảm reporting của skip.

## 14. Spring Batch 5+: cấu hình Job, Step và fault tolerance

Ví dụ theo phong cách Spring Batch 5+:

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class InvoiceImportJobConfiguration {
    @Bean
    Step importInvoiceStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<SourceInvoiceRow> invoiceReader,
            InvoiceRowProcessor processor,
            ItemWriter<InvoiceEntry> writer,
            InvoiceRejectionListener rejections) {

        return new StepBuilder("importInvoiceStep", jobRepository)
            .<SourceInvoiceRow, InvoiceEntry>chunk(
                25, transactionManager)
            .reader(invoiceReader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .skip(InvalidInvoiceRowException.class)
            .skipLimit(10)
            .listener(rejections)
            .build();
    }

    @Bean
    Job invoiceImportJob(
            JobRepository jobRepository, Step importInvoiceStep) {
        return new JobBuilder(
                "invoiceImportJob", jobRepository)
            .start(importInvoiceStep)
            .build();
    }
}
```

**Điểm version:** API `StepBuilder(...).chunk(int, PlatformTransactionManager)` dùng với Spring Batch 5.x. Với Spring Batch phiên bản khác, signature và module đã thay đổi; không copy một class config cũ dùng `StepBuilderFactory` vào Spring Batch mới mà không xem compatibility. Đoạn ví dụ là khung cần đưa vào project có dependency/config JobRepository/JobLauncher/Spring Batch schema.

### Ý nghĩa chính xác của cấu hình

- `retry(TransientDataAccessException.class)`: chỉ các errors được Spring JDBC phân loại là transient mới nằm trong allowlist; một vài lỗi transient khác hoặc lỗi transaction manager có thể dùng exception type khác. Cần dựa trên **cause classification thực tế** và test.
- `retryLimit(3)`: giới hạn Spring Batch retry behavior; xác minh attempt counts trong version/config đang dùng.
- `skip(InvalidInvoiceRowException.class)`: chỉ lỗi đã được processor phân loại là dữ liệu sai mới cho skip.
- `skipLimit(10)`: tối đa 10 skip theo semantics tính **tổng skip counts** của Step, không phải mỗi chunk được phép skip 10.
- `listener(rejections)`: ghi audit của record bị process skip; nếu reader parse lỗi hoặc writer lỗi được skip, cần listener tương ứng và schema error contract khác.

**Phạm vi job:** Nếu có 12 dòng sai trên một triệu dòng, Step có thể FAILED sau khi vượt giới hạn 10; các chunks **đã commit trước đó không tự rollback** chỉ vì job cuối thất bại. Điều này là kết quả có chủ đích của chunk processing, cần được nói rõ cho người sử dụng dữ liệu và hỗ trợ restart.

### Không tự thêm `noRollback` chỉ để tăng throughput

Spring Batch cho phép cấu hình rollback classification/`noRollback(...)` trong một số trường hợp, nhưng làm sai có thể khiến một item gây lỗi vẫn để lại side effect một phần hoặc checkpoint không phù hợp. Trước khi dùng, phải chứng minh writer/processor không có side effect không nguyên tử và có integration tests cho failure chính xác.

## 15. JUnit + PostgreSQL Testcontainers: kiểm tra retry, skip và rejection có commit

Bài kiểm thử đầu tiên giữ **PostgreSQL thật và Spring Batch JobRepository thật**, nhưng dùng fault injector có kiểm soát để tạo transient exception trước khi writer ghi DB. Như vậy ta chứng minh retry wiring mà không phải đợi database ngẫu nhiên gặp deadlock.

### Test setup và fault injection

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import javax.sql.DataSource;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBatchTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false",
    "spring.batch.jdbc.initialize-schema=always"
})
@Import(InvoiceBatchPostgresIT.RetryProbeConfig.class)
@Execution(ExecutionMode.SAME_THREAD)
class InvoiceBatchPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("invoice_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class RetryProbeConfig {
        @Bean AtomicBoolean failFirstWriterCall() {
            return new AtomicBoolean(false);
        }

        @Bean AtomicInteger writerCallCount() {
            return new AtomicInteger();
        }

        @Bean
        @Primary
        ItemWriter<InvoiceEntry> instrumentedWriter(
                InvoiceEntryWriter jdbcWriter,
                AtomicBoolean failFirstWriterCall,
                AtomicInteger writerCallCount) {
            return items -> {
                writerCallCount.incrementAndGet();
                if (failFirstWriterCall.compareAndSet(true, false)) {
                    throw new TransientDataAccessResourceException(
                        "Synthetic transient failure before JDBC write");
                }
                jdbcWriter.write(items);
            };
        }
    }

    @Autowired Job invoiceImportJob;
    @Autowired JobLauncherTestUtils jobs;
    @Autowired JdbcTemplate jdbc;
    @Autowired AtomicBoolean failFirstWriterCall;
    @Autowired AtomicInteger writerCallCount;
    final List<String> imports = new ArrayList<>();

    @BeforeEach
    void setup() {
        jobs.setJob(invoiceImportJob);
        failFirstWriterCall.set(false);
        writerCallCount.set(0);
    }

    String freshImportId() {
        String id = "it-" + UUID.randomUUID();
        imports.add(id);
        return id;
    }

    void seed(String importId, String rowKey,
            String account, String amount, String currency) {
        jdbc.update("""
            INSERT INTO staging_invoice_rows
                (import_id, row_key, account_id, amount_text, currency)
            VALUES (?, ?, ?, ?, ?)
            """, importId, rowKey, account, amount, currency);
    }

    long rows(String table, String importId) {
        String sql = switch (table) {
            case "invoice_entries" ->
                "SELECT count(*) FROM invoice_entries WHERE import_id = ?";
            case "import_rejections" ->
                "SELECT count(*) FROM import_rejections WHERE import_id = ?";
            default -> throw new IllegalArgumentException(table);
        };
        return jdbc.queryForObject(sql, Long.class, importId);
    }

    JobExecution launch(String importId) throws Exception {
        return jobs.launchJob(new JobParametersBuilder()
            .addString("importId", importId, true)
            .toJobParameters());
    }

    @Test
    void skipsPermanentValidationErrorsAndPersistsReasons()
            throws Exception {
        String id = freshImportId();
        seed(id, "R-001", "acct-a", "100.00", "VND");
        seed(id, "R-002", "acct-b", "-50", "VND");
        seed(id, "R-003", "acct-c", "230.00", "VND");
        seed(id, "R-004", "acct-d", "999.00", "XXX");

        JobExecution run = launch(id);

        assertThat(run.getStatus()).isEqualTo(BatchStatus.COMPLETED);
        assertThat(rows("invoice_entries", id)).isEqualTo(2);
        assertThat(rows("import_rejections", id)).isEqualTo(2);

        Long badAmount = jdbc.queryForObject("""
            SELECT count(*) FROM import_rejections
             WHERE import_id = ? AND row_key = ?
               AND reason_code = ?
            """, Long.class, id, "R-002", "INVALID_AMOUNT");
        assertThat(badAmount).isEqualTo(1);
        assertThat(run.getStepExecutions()).hasSize(1);
        assertThat(run.getStepExecutions()
            .iterator().next().getProcessSkipCount()).isEqualTo(2);
    }

    @Test
    void transientWriterFailureRetriesWithoutRejectingRow()
            throws Exception {
        String id = freshImportId();
        seed(id, "R-101", "acct-x", "400.00", "VND");
        seed(id, "R-102", "acct-y", "500.00", "VND");
        failFirstWriterCall.set(true);

        JobExecution run = launch(id);

        assertThat(run.getStatus()).isEqualTo(BatchStatus.COMPLETED);
        assertThat(writerCallCount.get()).isGreaterThanOrEqualTo(2);
        assertThat(rows("invoice_entries", id)).isEqualTo(2);
        assertThat(rows("import_rejections", id)).isZero();
    }

    @Test
    void overSkipBudgetFailsStepInsteadOfPretendingSuccess()
            throws Exception {
        String id = freshImportId();
        for (int i = 0; i < 11; i++) {
            seed(id, "BAD-" + String.format("%03d", i),
                "acct", "-1", "VND");
        }

        JobExecution run = launch(id);
        assertThat(run.getStatus()).isEqualTo(BatchStatus.FAILED);
        assertThat(run.getStepExecutions()).hasSize(1);
        // Không gán kỳ vọng cứng cho số rejection đã commit
        // trong chunk bị rollback khi skip limit bị vượt.
    }

    @AfterEach
    void cleanupOwnedRows() {
        for (String id : imports) {
            jdbc.update(
                "DELETE FROM import_rejections WHERE import_id = ?", id);
            jdbc.update(
                "DELETE FROM invoice_entries WHERE import_id = ?", id);
            jdbc.update(
                "DELETE FROM staging_invoice_rows WHERE import_id = ?", id);
        }
        imports.clear();
    }
}
```

### Các điều kiện để ví dụ có thể chạy

Đây là **mẫu tích hợp minh họa**, chưa được compile hay chạy trên repository hiện tại. Cần Spring Boot compatible với Spring Batch 5+, `spring-batch-test`, Spring Batch JDBC metadata schema, Spring JDBC, PostgreSQL driver, JUnit 5, Testcontainers PostgreSQL, AssertJ và các classes ở mục 9–14. Migrations tạo ba bảng nghiệp vụ phải được áp dụng trước JobExecution; `spring.batch.jdbc.initialize-schema=always` chỉ liên quan tới **Spring Batch metadata** trong setup thử nghiệm, không tự tạo `staging_invoice_rows`/`invoice_entries`/`import_rejections`.

`@SpringBatchTest` cung cấp hỗ trợ test như `JobLauncherTestUtils` khi phù hợp phiên bản và cấu hình JobLauncher/JobRepository. `@DirtiesContext(AFTER_CLASS)` tránh cache một Spring context có datasource tới PostgreSQL container đã dừng; nó **không tự xóa** rows đã commit. Nếu một project có nhiều Job beans, `jobs.setJob(invoiceImportJob)` cho biết test muốn chạy job nào.

**Đặc biệt:** test class dùng một `@Primary` writer decorator để injection **một lỗi transient tổng hợp**; nó chứng minh **Spring Batch retry behavior với PostgreSQL thật**, không chứng minh PostgreSQL đã thực sự deadlock hay connection đã reset. Muốn kiểm tra error translation từ DB, tạo scenario SQLState/lock/connection lỗi thật hoặc dùng Testcontainers Toxiproxy phù hợp.

### Kết quả có thể kết luận

| Bằng chứng | Kết luận đúng |
|---|---|
| Job `COMPLETED`, DB 2 invoice rows, 2 rejection rows | Dòng hợp lệ được commit, invalid theo policy đã ghi rejection |
| `processSkipCount=2` | Spring Batch Step nhận diện hai process skips |
| Writer bị throw transient trước ghi, sau đó gọi lại và DB đúng | Retry configuration cho phép hồi phục trong test |
| 11 invalid rows làm Job `FAILED` | Skip budget không bị hiểu là “bỏ qua vô hạn” |
| `@Transactional` service/Step làm DB rows committed | Chỉ nếu test đang quan sát committed rows từ JDBC ngoài transaction của job |
| Không chạy HTTP/Kafka | Không được tuyên bố external provider hoặc consumer đã được retry/skip đúng |

Không định nghĩa test “retry thành công” chỉ bằng exception bị bắt. Phải đồng thời xem **attempts thực, trạng thái Job/Step, DB rows và số rejection**. Một “thành công” chỉ đến từ việc lỗi bị nuốt sẽ bị phát hiện bởi thiếu row hoặc status không nhất quán.

## 16. Skip limit là giới hạn tổng: đọc, xử lý và ghi

Spring Batch theo dõi các số liệu như `readCount`, `writeCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `rollbackCount`, `filterCount`. Tùy Step and reader/writer behavior, counts có thể không bằng số lần callback vật lý được gọi do retry/rollback.

**Ví dụ:** `skipLimit(10)` không có nghĩa mỗi nhóm 25 rows có thể skip 10. Nếu Step có 6 process skips, 3 read skips và 1 write skip, tổng skip count đã đạt 10. Lỗi skippable tiếp theo có thể khiến Step FAILED theo policy/version. Vì vậy hãy quan sát cả ba counters, không chỉ `processSkipCount`.

### Skip khác filter

`ItemProcessor.process(...)` có thể **return `null`** để filter item ra khỏi writer. Spring Batch coi đó là **filtered item**, không tự coi là error/skip; `SkipListener` không được gọi cho một filter thông thường. Nếu code dùng `return null` để “bỏ qua” amount âm mà không ghi rejection, Step có thể `COMPLETED` với `filterCount>0` nhưng **không có dấu vết lỗi**.

Quy tắc:

- Filter hợp lệ: loại một bản ghi **theo nghiệp vụ**, chẳng hạn một dòng được xác nhận không nằm trong phạm vi import, có reporting riêng nếu cần.
- Skip lỗi: exception thuộc allowlist, có reason/identity, tăng skip count và lưu rejection.
- Fail: dữ liệu hoặc hạ tầng không được phép mất, cần can thiệp hoặc restart.

### Read skip khó hơn process skip

Reader có thể lỗi **trước khi tạo object**, ví dụ CSV parser không biết convert một dòng. `SkipListener.onSkipInRead(Throwable)` chỉ nhận exception, không nhận `SourceInvoiceRow` đã parse. Nếu cần lưu raw line, record source ID/line number/offset theo cách an toàn và bảo đảm restart không đọc lệch sang record tiếp theo; không gán giả một row key cho exception thiếu identity.

### Write skip có thể được gọi sau nhiều lượt writer

Khi một item trong chunk khiến writer lỗi skippable, Spring Batch có thể rollback chunk và thử lại từng item/nhóm để xác định bản ghi lỗi. Với writer gọi external API, điều này đặc biệt nguy hiểm vì **mỗi lần write** có thể tạo side effect. Với writer DB thuần trong transaction, rollback + unique constraints/idempotency giảm rủi ro; vẫn cần kiểm thử thật để chứng minh.

## 17. Phân loại exception theo **giai đoạn** chứ không chỉ theo class

Trong một hệ thống có stage pipeline, cùng một loại `IOException` có thể xuất hiện khi reader đọc S3, writer xuất CSV báo cáo hoặc HTTP client tải thông tin đối soát. Chúng **không nhất thiết** có cùng chính sách.

| Giai đoạn | Exception hoặc dấu hiệu | Phương án hợp lý | Cần tránh |
|---|---|---|---|
| Read file header/schema | Header thiếu bắt buộc | Fail toàn import | Skip từng row mà schema lệch |
| Read một dòng malformed | `FlatFileParseException` xác định được line | Skip có kiểm soát nếu policy cho phép | Mất record boundary, bỏ qua vô hạn |
| Process validation | `InvalidInvoiceRowException` | Skip/quarantine có audit | Retry vì input bất biến |
| Process lookup tham chiếu | Account API 503 | Retry bounded hoặc fail job | Đánh dấu invalid account khi lookup down |
| Writer JDBC deadlock | `DeadlockLoserDataAccessException`/transient family theo version | Rollback transaction rồi retry | Skip item mất nghiệp vụ |
| Writer unique collision | PostgreSQL unique constraint | Đánh giá idempotency/payload | Skip mọi SQLIntegrity errors |
| Writer storage disk full | `IOException`/device error | Fail/stop và alert | Retry liên tục không giải quyết disk |
| Notification HTTP 400 | Request payload sai | Quarantine/fail theo contract | Retry 10 lần không thay đổi |
| Notification HTTP 429 | Rate limit | Theo `Retry-After`/budget | Đồng loạt retry dồn tải |
| JobRepository metadata error | DB metadata không commit | Fail execution | Đánh dấu job COMPLETED từ ứng dụng |

Nếu cần xử lý logic phức tạp hơn `skip(Class)`/`retry(Class)`, cấu hình `SkipPolicy`/`RetryPolicy` theo nguyên nhân/phase và có **unit decision tests**; sau đó có integration tests chứng minh config thực sự gắn vào Step. Không dùng exception name pattern chung chung để nuốt lỗi phát sinh từ mọi tầng.

## 18. Chính sách theo số lượng **và tỷ lệ** bản ghi lỗi

`skipLimit(10)` là giới hạn số bản ghi lỗi, nhưng quy trình nhập hàng triệu rows đôi khi cần một **tỷ lệ lỗi** tối đa, hoặc cả hai:

```text
Absolute skip budget: <= 100 rows
Percentage budget: <= 0.5% of all rows examined
Critical tenant/customer/account: zero skips allowed
Validation errors must be categorized and audited
Job is publishable only if both budgets and review gates pass
```

Đây là **chính sách minh họa**, không phải giá trị mặc định. Một job xử lý 100 rows có 1 lỗi là 1%, còn 100.000 rows có 20 lỗi là 0,02%. Nếu đánh giá tỷ lệ sớm khi job mới đọc 10 rows, có thể dừng quá sớm theo denominator nhỏ; policy cần chỉ định kiểm tra khi nào, ví dụ sau một minimum sample, khi hết job hoặc theo rolling window.

### Đặt gate ở đâu?

- **Trước job:** xác minh schema/input metadata, tenant, expected totals nếu có.
- **Trong Step:** skip theo allowlist và giới hạn tuyệt đối để ngăn hàng loạt dữ liệu hỏng.
- **Sau Step nhưng trước publish:** so sánh `read/write/skip/filter` counts với expected rows, tỷ lệ rejection, số business entries và các invariants.
- **Sau Job:** tạo báo cáo có trạng thái `NEEDS_REVIEW`/`ACCEPTED`; không nên gửi downstream `ImportCompleted` nếu chỉ Step `BatchStatus.COMPLETED` mà policy chất lượng chưa đạt.

Nếu một job đã commit các chunks rồi mới bị quality gate từ chối, phải giữ trạng thái **không được publish** và có cơ chế rollback logic/compensating workflow nếu domain yêu cầu “không có kết quả cho tới khi duyệt”. Không thể tự rollback toàn bộ chunks đã commit bằng cách đổi Job `ExitStatus`.

## 19. JobParameters và JobInstance: “retry job” không đồng nghĩa tạo job mới

Trong Spring Batch, **JobInstance** được định danh bởi job name và **identifying JobParameters**. Mỗi lần thực thi thuộc một `JobExecution`; một JobInstance thất bại có thể được restart theo policy, còn một instance đã `COMPLETED` thông thường **không được chạy lại** bằng cùng identifying parameters.

```mermaid
flowchart TB
    J["Job: invoiceImportJob"]
    J --> I["JobInstance(importId=2026-12-11)"]
    I --> E1["Execution #1: FAILED, 25 rows committed"]
    I --> E2["Execution #2: restart -> COMPLETED"]
    J --> I2["JobInstance(importId=2026-12-12)"]
    I2 --> E3["Execution #3: new import"]
```

| Thao tác | Parameters | Kết quả mong muốn |
|---|---|---|
| Chạy import ngày 11/12 lần đầu | `importId=D11` là identifying | Tạo JobInstance D11 |
| Restart cùng import sau FAILED | **Cùng `importId=D11`** | Execution mới trong cùng instance, dùng checkpoint |
| Launch lại D11 đã COMPLETED | **Cùng identifying params** | Bị từ chối/không chạy lại như job mới |
| Chạy ngày 12/12 | `importId=D12` | JobInstance mới |
| Replay cố ý D11 bản sửa lỗi | `importId=D11, revision=2` identifying và policy rõ | JobInstance mới, business dedup/rebuild có chủ đích |
| Thêm `run.id` timestamp khác mọi lần scheduler tick | Mỗi tick tạo instance mới | **Nguy hiểm** nếu lặp cùng input mà không có idempotency |

Nếu scheduler thêm timestamp hiện tại làm identifying parameter để “né JobInstanceAlreadyCompleteException”, nó có thể khiến cùng file/staging dataset được xử lý lại toàn phần. Chỉ làm vậy khi business contract **đòi một lần chạy mới** và idempotency keys/side effects chịu được replay.

### Metadata checkpoint cần khớp input

Reader `saveState(true)` dựa vào `ExecutionContext` và thứ tự đọc. Khi restart, dữ liệu staging dùng cho cùng `importId` cần được giữ ổn định: không sửa `row_key`/sort order hoặc xóa các rows đầu trước khi restart. Nếu input là S3/CSV object, dùng **immutable object key/version/ETag** và kiểm tra source không đổi; không dựa vào đường dẫn chứa file bị người khác ghi đè.

### Chạy lại không được mặc định xóa mọi kết quả cũ

Vì chunk processing có thể commit 25.000 rows trước khi Step FAILED, restart phải tiếp tục hoặc áp dụng idempotency để ghi lại các rows đó an toàn. Một “cleanup” xóa toàn bảng `invoice_entries` trước mỗi execution có thể phá dữ liệu đã được các services khác đọc, và làm lệch JobRepository checkpoint. Thiết kế ownership theo `importId` và trạng thái publish giúp phân biệt dữ liệu tạm với dữ liệu đã được chấp nhận.

## 20. Integration test restart sau khi một chunk đã commit

Để chứng minh restart, cần fault injector **kéo dài đủ lâu để Job FAIL**, rồi loại bỏ lỗi và launch lại **cùng identifying JobParameters**. Lỗi chỉ xảy ra một lần và tự hồi phục trong cùng execution là **retry test**, không phải restart test.

### Tạo lỗi chỉ khi writer gặp chunk chứa R-026

Trong một test class **riêng**, thay `RetryProbeConfig` ở mục 15 bằng decorator sau (không đăng ký hai `@Primary ItemWriter` cùng lúc):

```java
@TestConfiguration(proxyBeanMethods = false)
static class OutageProbeConfig {
    @Bean AtomicBoolean storageOutage() {
        return new AtomicBoolean(false);
    }

    @Bean
    @Primary
    ItemWriter<InvoiceEntry> instrumentedWriter(
            InvoiceEntryWriter delegate,
            AtomicBoolean storageOutage) {
        return chunk -> {
            boolean secondChunk = chunk.getItems().stream()
                .anyMatch(item ->
                    "R-026".equals(item.rowKey()));
            if (secondChunk && storageOutage.get()) {
                throw new TransientDataAccessResourceException(
                    "Synthetic downstream outage on second chunk");
            }
            delegate.write(chunk);
        };
    }
}
```

Test:

```java
@Test
void failedSecondChunkRestartsWithoutDuplicatingFirst()
        throws Exception {
    String id = freshImportId();
    for (int i = 1; i <= 26; i++) {
        String key = "R-" + String.format("%03d", i);
        seed(id, key, "acct-a", "100.00", "VND");
    }
    storageOutage.set(true);

    JobExecution first = launch(id);
    assertThat(first.getStatus()).isEqualTo(BatchStatus.FAILED);
    assertThat(rows("invoice_entries", id)).isEqualTo(25);

    storageOutage.set(false);
    JobExecution restart = launch(id); // CÙNG identifying importId.
    assertThat(restart.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);
    assertThat(rows("invoice_entries", id)).isEqualTo(26);
    assertThat(rows("import_rejections", id)).isZero();

    Long distinct = jdbc.queryForObject("""
        SELECT count(DISTINCT row_key)
          FROM invoice_entries
         WHERE import_id = ?
        """, Long.class, id);
    assertThat(distinct).isEqualTo(26);
}
```

**Đây là snippet mở rộng trong test class có các helper giống mục 15**, cộng `@Import(OutageProbeConfig.class)` và `@Autowired AtomicBoolean storageOutage`. Nó không phải một Java class hoàn chỉnh độc lập. `chunkSize=25` và `ORDER BY row_key` giúp mục tiêu fault nằm ở chunk 2. Khi JobRepository và business DB dùng transaction manager/config thực, test kỳ vọng chunk 1 commit, chunk 2 rollback, restart sau đó hoàn tất.

### Điều cần quan sát để tránh kết luận sai

1. Execution đầu **FAILED**; không phải scheduler không hề chạy.
2. Sau execution đầu, **25** business rows đã commit, row R-026 chưa có.
3. Execution thứ hai thuộc **cùng JobInstance** với identifying `importId`, không tạo instance mới.
4. Sau restart, có **26 unique rows**, không duplicate/thiếu rows.
5. Reader state và input snapshot ổn định; writer idempotency không biến dữ liệu khác nội dung thành duplicate hợp lệ.

Nếu JobRepository metadata và business DB nằm trên **hai datasources** với hai transaction managers, không được mặc định checkpoint metadata commit nguyên tử với business rows. Cần một kiến trúc restart/idempotency phù hợp, và test riêng **crash giữa hai commits**. Ví dụ này nhấn mạnh trường hợp một PostgreSQL datasource và cấu hình Spring Batch transaction được thống nhất.

### Restart sau process bị kill khác retry nội bộ

Test ở trên không kill JVM; nó mô phỏng **failed execution có metadata bền vững** rồi gọi JobLauncher lần nữa. Muốn kiểm chứng crash/restart thật:

- Chạy worker trong process/container riêng cùng PostgreSQL đã được giữ lại.
- Insert checkpoint/commit một chunk, phát signal sau commit.
- Kill process và khởi động lại process với **cùng job name/JobParameters**.
- Assert JobRepository cho phép khôi phục đúng policy; có thể cần xử lý execution đã nằm ở trạng thái `STARTED` do crash và đánh dấu/recover trước khi launch.
- Assert dữ liệu không trùng/thiếu, không restart bằng cách xóa metadata.

**Không dùng `@DirtiesContext` làm mô phỏng process crash** nếu test chỉ xây lại bean nhưng không có trạng thái execution đang chạy hoặc offset/checkpoint thật.

## 21. `@Scheduled`: policy trigger khác policy xử lý item

Spring `@Scheduled` phù hợp cho scheduler tương đối đơn giản trong một instance. Nó **không tự cung cấp distributed locking, durable fire history hay exactly-once launch** khi deploy nhiều replicas.

Ví dụ kết hợp `Clock` để kiểm tra business date:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InvoiceImportScheduler {
    private final JobLauncher launcher;
    private final Job invoiceImportJob;
    private final Clock clock;

    public InvoiceImportScheduler(
            JobLauncher launcher, Job invoiceImportJob, Clock clock) {
        this.launcher = launcher;
        this.invoiceImportJob = invoiceImportJob;
        this.clock = clock;
    }

    @Scheduled(
        cron = "${jobs.invoice.cron}",
        zone = "${jobs.invoice.zone:UTC}")
    public void trigger() throws Exception {
        LocalDate targetDate = LocalDate
            .now(clock.withZone(ZoneId.of("UTC")))
            .minusDays(1);
        String importId = "daily-" + targetDate;

        JobParameters params = new JobParametersBuilder()
            .addString("importId", importId, true)
            .toJobParameters();
        launcher.run(invoiceImportJob, params);
    }
}
```

Code này **chỉ minh họa launch**: cần bean `Clock` và bật scheduling `@EnableScheduling` ở application phù hợp; `JobLauncher.run` có thể ném các exceptions liên quan JobInstance đã complete, JobExecution đang chạy hoặc không restartable. Production scheduler phải **phân loại những trường hợp đó**, có alert/metrics, và không retry mù cùng job đang chạy. Khi time zone/biz date quan trọng, dùng `Clock` cùng zone nhất quán và test giờ giao ngày/DST.

### Scheduler không tự chọn lại “ngày hôm qua” khi bị trễ

Nếu job ngày D gặp outage hai ngày và scheduler luôn lấy `today-1`, khi phục hồi nó có thể **bỏ lỡ D**, chỉ chạy dữ liệu ngày mới. Cần durable backlog/import manifest hoặc catch-up mechanism tra những ngày/`importId` chưa hoàn tất, chứ không suy trạng thái từ cron tick hiện tại.

### Multi-instance: tránh hai pods khởi chạy cùng import

Hai instances của `@Scheduled` đều có thể phát cùng `importId`. Spring Batch JobRepository có các cơ chế đồng bộ JobInstance/JobExecution khi metadata DB được cấu hình đúng, nhưng **không nên dựa duy nhất vào một check `findRunningExecutions` rồi launch** vì race giữa hai pods. Với yêu cầu single active run cho một business dataset:

- Dùng JobRepository unique constraints/launch semantics có kiểm chứng, hoặc một **distributed lock/lease** (Quartz clustered store, DB advisory/lease table, scheduler orchestrator) theo topology.
- Sử dụng **stable identifying parameters** và business unique keys kể cả khi lock mất hiệu lực.
- Nếu dùng lease, cần expiry/heartbeat/fencing để worker cũ không tiếp tục commit sau khi lease bị chiếm bởi worker mới.
- Test hai scheduler instances đồng thời, không chỉ hai threads trong một singleton.

### `fixedRate`, `fixedDelay`, cron: khác kỳ vọng

- `fixedDelay` đo khoảng trễ sau khi lần chạy trước hoàn tất theo scheduler semantics.
- `fixedRate` đặt chu kỳ cố định, có thể tạo áp lực khi execution chậm hoặc dùng nhiều scheduler threads; không mặc định bảo đảm không chồng job across pods.
- Cron theo lịch/time zone, có thể gặp DST, missed triggers và duplicate launches khi nhiều nodes.

**Không gộp “scheduler không chạy trùng” với “writer chịu được chạy lại”**: cả hai cần test riêng. Ngay cả khi scheduler có lock tốt, network/restart vẫn có thể khiến item/chunk bị xử lý lại.

## 22. Khi retry cần giữ hàng giờ: durable pending task thay vì giữ transaction

Một item cần đợi provider mở lại dịch vụ sau 2 giờ không phù hợp với chunk transaction dài và backoff `Thread.sleep` lặp. Có thể thiết kế **durable task queue** trong PostgreSQL hoặc broker:

```sql
CREATE TABLE background_work_items (
    id UUID PRIMARY KEY,
    business_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING','IN_PROGRESS','COMPLETED','FAILED','QUARANTINED'
        )),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    error_code TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_work_ready
    ON background_work_items(status, next_attempt_at);
```

Worker claim những rows đến hạn với **row lock**/`FOR UPDATE SKIP LOCKED` hoặc thiết kế claim/lease nguyên tử; xử lý từng item trong transaction ngắn, cập nhật attempts và `next_attempt_at` khi transient failure, chuyển `QUARANTINED` khi permanent error. Các lỗi cần được công bố cho owner và có re-drive policy.

### Cẩn trọng với lease/fencing

Nếu worker A chiếm lease trong 30 giây nhưng gọi provider chậm 40 giây, worker B có thể nhận lại item khi lease hết hạn. Cả A và B có thể còn chạy. Một unique `business_key` ở DB và idempotency token/provider hỗ trợ sẽ giúp; nếu cần ngăn A cũ commit, sử dụng fencing token/optimistic version và kiểm tra trước durable transition. Không coi `lease_until` một mình là bảo đảm “chỉ một worker” trong thế giới có pause/network partition.

### Retry scheduled task không phải Spring Batch skip

Với worker `@Scheduled` quét bảng `background_work_items`, ứng dụng tự quản lý `attempts/status/next_attempt_at`. Không có `skipLimit` hoặc `SkipListener` mặc định. Nếu muốn dùng Spring Batch cho công việc đó, cần map policy/metadata cho đúng; đừng viết một `catch(Exception)` rồi gọi tên nó “skip”.

## 23. Kho lưu bản ghi lỗi: rejection phải có thể điều tra và chạy lại

Một bảng `import_rejections` chỉ có `reason_message` thường chưa đủ cho vận hành dài hạn. Khi cần re-drive, audit và data ownership, bổ sung thông tin như:

| Field | Mục đích | Chú ý |
|---|---|---|
| `import_id`/`source_id` | Bản nhập nào sinh lỗi | Dùng immutable source version |
| `row_key`/`line_number` | Xác định item gốc | Không tạo key ngẫu nhiên khi retry cùng row |
| `reason_code` | Phân loại ổn định | Không đưa exception class name làm contract nghiệp vụ |
| `message_sanitized` | Hướng dẫn người sửa | Không chứa PII/secrets/raw token |
| `schema_version` | Hiểu cấu trúc dữ liệu gốc | Quan trọng khi replay sau deployment |
| `payload_reference`/`digest` | Tham chiếu nguồn gốc có kiểm soát | Encrypt/ACL/retention theo chính sách |
| `rejected_at` | Thời điểm terminal rejection | Tách khỏi attempt timestamps |
| `job_execution_id` | Liên hệ Spring Batch metadata | Không dùng làm business dedup key |
| `retry_count`/`last_error_code` | Phân tích transient attempts | Có thể nằm ở bảng attempt riêng |
| `owner`/`resolution_status` | Ai có trách nhiệm sửa | OPEN/RESOLVED/REDRIVEN/SUPPRESSED |
| `replay_revision` | Lần chạy lại sau khi sửa | Tránh xóa audit cũ |

### Phân biệt attempt log với terminal rejection

```text
row R-003:
  attempt #1: DB deadlock (transient)
  attempt #2: success
  terminal rejection? NO

row R-002:
  attempt #1: INVALID_AMOUNT
  allowed process skip
  terminal rejection? YES, reason INVALID_AMOUNT

row R-004:
  attempt #1: unexpected NullPointerException in writer
  Step FAILED
  terminal rejection? NO (incident; không gắn lỗi dữ liệu)
```

Nếu mỗi lần exception đều insert `import_rejections` rồi writer retry thành công, report sẽ dán nhãn bản ghi tốt thành “rejected”. Thiết kế terminal status nên dựa vào **quyết định skip cuối cùng**, không chỉ mọi lần một callback thất bại.

### Re-drive phải có quyền và audit

Khi người vận hành sửa input R-002, không nên xóa `import_rejections` âm thầm rồi đánh dấu job cũ `COMPLETED`. Hãy tạo một **revision/new import ID** có nguồn và người phê duyệt rõ, idempotency key/version, báo cáo kết quả mới, giữ audit ban đầu (theo retention). Với nghiệp vụ có side effects đã publish, cần kiểm tra những mục đã hoàn thành để không gửi lại Kafka/email/payment sai mục đích.

## 24. HTTP, Kafka, S3 và những tác dụng phụ không rollback cùng chunk

Với ví dụ chính, writer chỉ ghi PostgreSQL nên transaction có thể bảo vệ entries và rejection. Trong hệ thống thật, job có thể:

- Gọi HTTP để xác minh account hoặc gửi một lệnh xử lý tài chính.
- Đọc một file từ S3 rồi ghi metadata.
- Publish `InvoiceImported` vào Kafka.
- Gửi email kết quả nhập cho người dùng.

Những thao tác ấy thường **không tự tham gia cùng PostgreSQL transaction**.

```mermaid
sequenceDiagram
    participant B as Spring Batch chunk
    participant DB as PostgreSQL
    participant K as Kafka
    participant P as HTTP payment provider
    B->>DB: BEGIN TX
    B->>DB: INSERT invoice R-001
    B->>K: Publish InvoiceImported R-001
    K-->>B: Ack record
    B->>P: POST /charge R-001
    P-->>B: Effect completed, response lost
    B->>DB: INSERT R-002 -> SQL error
    B->>DB: ROLLBACK TX
    Note over K,P: Kafka record/remote charge vẫn có thể tồn tại
    B->>DB: Retry transaction
    Note over B,P: Các side effects có nguy cơ lặp
```

### Thiết kế thay thế: outbox hoặc durable work intent

Trong một DB transaction:

```sql
BEGIN;

INSERT INTO invoice_entries (...)
VALUES (...)
ON CONFLICT (import_id, row_key) DO NOTHING;

INSERT INTO invoice_outbox (
    event_id, aggregate_key, event_type, payload, published
) VALUES (..., ..., 'InvoiceImported', ..., false)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
```

Đây là **mẫu SQL giả định**, không phải migration có thể chạy nguyên văn vì có dấu `...`. Mấu chốt là business row + outbox trong cùng PostgreSQL transaction; outbox publisher gửi Kafka **sau commit** và có thể retry. Consumer bên kia phải idempotent hoặc có inbox/business uniqueness vì publisher có thể gửi lại sau khi Kafka ack nhưng trước khi đánh dấu outbox.

### HTTP POST với kết quả chưa biết

Nếu provider đã commit payment nhưng TCP reset trước response, retry có thể tạo payment thứ hai. Không được coi `IOException` là “provider chưa làm gì”. Khi bắt buộc gọi lại, dùng **cùng idempotency key**, durable operation state và provider-specific reconciliation/query API nếu có. Nếu provider không hỗ trợ, phải chấp nhận một lựa chọn nghiệp vụ/điều tra thủ công thay vì tuyên bố exactly-once.

### S3 upload

Một job ghi object thành công nhưng sau đó DB chunk rollback có thể để lại object orphan. Với multipart S3, còn có thể bỏ dở uploaded parts. Thiết kế state `PENDING/READY/FAILED` hoặc cleanup intent, và test storage complete-before-DB-fail riêng; không dùng `@Transactional` để “rollback S3”.

### Kafka consumer error handling khác Spring Batch skip

`@KafkaListener` có `DefaultErrorHandler`/retry/DLT semantics của Spring Kafka; nó **không dùng `skipLimit` của Spring Batch** nếu không chạy trong Step. Khi một scheduled batch job đọc từ Kafka, phải xác định rõ ai sở hữu offset/ack và ai ghi checkpoint; không đơn giản dùng `reader.next()` rồi ack ngay trước DB commit.

## 25. Scheduled task không qua Spring Batch: exception phải có trạng thái bền vững

Đôi khi một job nhỏ dùng `@Scheduled` để quét những work items có `next_attempt_at`; không có `JobRepository` hay skip listener. Một cấu trúc an toàn hơn:

```java
@Scheduled(fixedDelayString = "${jobs.work-poller.delay-ms}")
public void poll() {
    // Claim có giới hạn, ví dụ 20 PENDING items đến hạn.
    // Mỗi item được xử lý ở một transactional service bean riêng.
    for (WorkItem item : workQueue.claimReadyItems(20)) {
        try {
            worker.processOne(item.id());
        } catch (RetryableWorkException e) {
            workQueue.scheduleRetry(
                item.id(), sanitizedCode(e));
        } catch (PermanentWorkException e) {
            workQueue.quarantine(
                item.id(), sanitizedCode(e));
        }
        // Lỗi lập trình/hạ tầng không phân loại thì propagate
        // hoặc chuyển job-wide FAILED/incident theo contract.
    }
}
```

Đây là **pseudocode Java thuộc một class có các dependencies giả định**, không phải API có sẵn của Spring. `claimReadyItems` cần lease/row locking thực; `scheduleRetry` phải cập nhật attempt count và thời điểm retry **bền vững**, `quarantine` cần terminal reason/audit. Nếu worker và trạng thái nằm ở transaction khác nhau, test phải bao phủ cửa sổ crash và xử lý lại.

### Tránh lỗi `@Transactional` self-invocation

Nếu method `poll()` gọi `this.processOne(...)` trong cùng class, `@Transactional` trên `processOne` có thể không được Spring AOP áp dụng vì không qua proxy. Chuyển `processOne` sang một Spring bean riêng, hoặc sử dụng transaction management API có chủ đích. Kiểm thử transaction rollback bằng PostgreSQL thật, không chỉ dựa vào annotation có mặt.

### Scheduled error không phải HTTP error

Một exception ném từ `@Scheduled` không có HTTP client để nhận 500. Tùy scheduler/error handler, lỗi có thể bị log rồi lịch tiếp tục, hoặc tác vụ cụ thể dừng. Muốn giám sát/điều phối, phải có metric/alert/status store và test behavior sau exception; đừng dựa vào console log như bằng chứng job đã xử lý hay retry.

### `@Async` không tự bảo đảm delivery

`@Async` chỉ đưa tác vụ tới executor trong cùng process (trừ khi bạn xây thêm hệ thống durable). Nếu JVM chết trước khi task hoàn tất, queued work có thể biến mất; exception của `void @Async` cần handler riêng. Với nghiệp vụ không được mất, nên dùng durable queue/outbox/JobRepository thay vì chỉ có in-memory `Executor`. Retry trong `@Async` cũng cần idempotency và bounded pool.

## 26. Transaction propagation và kho lỗi: phép thử quyết định

Giả sử listener lưu rejection trong `REQUIRES_NEW`:

```text
chunk TX-A: BEGIN
  processor row R-002 -> InvalidInvoiceRowException
  skip listener starts TX-B (REQUIRES_NEW)
  TX-B: INSERT rejection R-002
  TX-B: COMMIT
  chunk TX-A: later FAIL/ROLLBACK due to another item
result:
  rejection may be recorded, but original chunk did not commit
```

Với semantics trên, bảng rejection phản ánh **attempt** hoặc provisional decision, không phải terminal skip ở một chunk đã commit. Nếu làm báo cáo “row bị loại vĩnh viễn” dựa vào nó, có thể sai. Với kho lỗi cùng datasource, ưu tiên ghi bền vững **trong transaction gắn với quyết định skip terminal**, hoặc thiết kế state machine có phân biệt provisional/final.

### Test rollback phải đối chiếu nhiều bảng

Kịch bản fault:

1. Reader trả R-001 hợp lệ, R-002 invalid, R-003 hợp lệ.
2. Processor skip R-002, listener dự kiến tạo rejection.
3. Writer bị inject lỗi SQL không retryable, khiến chunk rollback.
4. Từ kết nối JDBC khác, kiểm tra business rows của chunk và rejection rows có commit hay chưa.
5. Restart job, kiểm tra R-001/R-003 và rejection R-002 được xử lý đúng mà không duplicate.

Nếu listener nằm cùng transaction nhưng event callback chỉ chạy ở commit boundary, thứ tự chính xác phụ thuộc fault-tolerant step implementation. Cần **quan sát DB sau failure**, không suy từ log “onSkipInProcess called” rằng rejection đã commit.

### Vì sao không có một transaction cho cả import?

Chunk size 25 nghĩa là một Step 100.000 rows thường có nhiều transaction commits. Nếu chunk thứ 300 bị fail, các chunks trước đó đã được commit; Job FAILED không tự rollback dữ liệu đã commit. Với yêu cầu “chỉ public dữ liệu khi toàn file pass”, dùng staging/import version + trạng thái `DRAFT/ACCEPTED` hoặc atomic publish pointer khi quality gate đạt, thay vì cố giữ transaction 100.000 rows/chờ HTTP provider rất lâu.

## 27. Thử lỗi PostgreSQL thật thay vì chỉ throw exception giả

Fault injector trước writer hữu ích cho test cấu hình retry, nhưng không chứng minh:

- PostgreSQL SQLState error được Spring JDBC translate thành subclass `TransientDataAccessException` mong đợi.
- Transaction sau deadlock đã rollback và được mở mới.
- Pool connection phục hồi sau TCP reset.
- JobRepository metadata và business transaction luôn nhất quán khi DB chập chờn.

### Deadlock/serialization thật

Một tình huống gồm hai transactions cập nhật hai hàng theo thứ tự ngược nhau:

```sql
-- T1
BEGIN;
UPDATE counters SET value = value + 1 WHERE id = 1;
-- chờ T2 giữ id=2
UPDATE counters SET value = value + 1 WHERE id = 2;

-- T2 (concurrent, thứ tự ngược)
BEGIN;
UPDATE counters SET value = value + 1 WHERE id = 2;
-- chờ T1 giữ id=1
UPDATE counters SET value = value + 1 WHERE id = 1;
```

Đây là **minh họa cách hình thành deadlock**, không phải script chạy tuần tự. Để test deterministically, cần hai connections độc lập và barrier điều phối sau statement đầu; PostgreSQL sẽ chọn một transaction làm deadlock victim. Transaction bị abort phải rollback, sau đó retry **trong transaction mới**. Assert final counters theo số transactions đã commit, không chỉ assert exception type.

### Network fault bằng Toxiproxy/Testcontainers

Có thể đặt proxy giữa application datasource và PostgreSQL để inject connection refused, latency hoặc reset theo test scenario. Cần:

1. Đảm bảo app/JobRepository **thực sự kết nối qua proxy**, không dùng direct mapped JDBC URL.
2. Đợi Step thực sự bắt đầu/đang xử lý trước khi inject fault; không làm DB không thể khởi động ngay từ đầu nếu mục tiêu là mid-chunk failure.
3. Thu status/exception cause chain, rollback/committed rows và pool recovery metrics.
4. Bỏ fault trong `finally`, không để suite khác dùng proxy đang lỗi.
5. Restart với cùng identifying parameters khi failure đã được xử lý.

Không phải mọi network fault đều đưa ra `TransientDataAccessException` hay được Spring Batch retry như mong muốn; driver/connection pool/transaction manager có thể bọc exception khác. Cần **xem exception thực**, phân loại cho rõ rồi bổ sung allowlist có tests.

### Khi nào dùng test harness thay DB fault thật?

Đối với policy “retry 2 lần rồi thành công”, một fault injector trước writer vừa nhanh vừa tất định. Đối với claim “PostgreSQL deadlock tự rollback và Spring mở transaction mới”, cần PostgreSQL thật và concurrent transactions. Đối với claim “restart sau process kill”, cần job process/container riêng với metadata DB giữ lại. Các mức bổ sung nhau; không thay thế lẫn nhau.

## 28. Ma trận kiểm thử: policy nào cần bằng chứng ở tầng nào?

Một bộ tích hợp tốt không chỉ có happy path, mà chỉ rõ **tầng đang thực thi policy, điều kiện fault và oracle về trạng thái bền vững**.

| ID | Scenario | Fault/input | Oracle bắt buộc |
|---|---|---|---|
| `BATCH-01` | Dòng hợp lệ | 5 valid rows | Job COMPLETED, 5 entries, 0 rejections |
| `BATCH-02` | Validation lỗi | Amount âm | Process skip=1, rejection có reason, không có entry lỗi |
| `BATCH-03` | Invalid currency | Unsupported currency | Không retry vô ích, rejection lưu đúng row |
| `BATCH-04` | Transient writer | Inject một lỗi trước JDBC | Writer gọi lại, cuối cùng 1 effect/row |
| `BATCH-05` | Retry exhausted | Lỗi transient kéo dài | Step/Job FAILED, không tự skip |
| `BATCH-06` | Vượt skipLimit | 11 invalid với limit 10 | Job FAILED, không “COMPLETED” giả |
| `BATCH-07` | Read malformed | CSV parse fail có line number | Read skip + audit nếu được policy cho phép |
| `BATCH-08` | Reader infrastructure lỗi | DB cursor connection drop | Job FAILED/restart theo config, không coi bad row |
| `BATCH-09` | Writer unique duplicate cùng payload | Rerun chunk/attempt | Business row không tăng |
| `BATCH-10` | Duplicate key, payload khác | Cùng import/row key khác amount | Alert/invariant, không silent no-op |
| `BATCH-11` | Reader/processor repeat | Chunk rollback sau processing | Không external side effects trùng |
| `BATCH-12` | Skip listener failure | Rejection insert fail | Không báo job hoàn thành mất audit |
| `BATCH-13` | Chunk rollback sau skip callback | Inject writer DB failure | Không terminal rejection sai hoặc reconciliation rõ |
| `BATCH-14` | Process vs filter | Processor return `null` | FilterCount khác SkipCount, report riêng |
| `BATCH-15` | Checkpoint restart | Fail ở chunk 2, chunk 1 committed | Restart cùng params không nhân đôi 25 rows đầu |
| `BATCH-16` | Completed instance rerun | Same identifying parameters | Không chạy lại như JobInstance mới |
| `BATCH-17` | Scheduler cron tick chồng | Hai launch cùng business date | At-most-one active execution theo lock/JobRepository policy |
| `BATCH-18` | Missing day after outage | Scheduler không chạy D | Catch-up backlog khởi động D đúng |
| `BATCH-19` | Quarantine re-drive | Sửa R-002 theo revision | Audit bản cũ còn, chỉ effect hợp lệ được tạo |
| `BATCH-20` | Payment response lost | Provider commit nhưng TCP reset | Idempotency key/reconciliation, không double charge |
| `BATCH-21` | Kafka publish after DB | Producer send ack rồi publisher crash | Outbox retry + consumer dedup |
| `BATCH-22` | S3 write success, DB rollback | Storage object còn | Orphan cleanup/compensation |
| `BATCH-23` | DB deadlock thật | Hai transactions chờ vòng | Victim rollback, retry transaction mới, final state đúng |
| `BATCH-24` | DB network reset | Toxiproxy fault giữa Step | Fail/retry theo phân loại thực, pool hồi phục |
| `BATCH-25` | Error budget theo tỷ lệ | 1% lỗi với ngưỡng 0.5% | Publish gate reject/NEEDS_REVIEW |
| `BATCH-26` | DLT/source malformed | Record thiếu key/schema version | Quarantine an toàn; không gán thành processed |
| `BATCH-27` | Multi-instance scheduled work | Hai pods claim same work | DB lease/fencing/idempotency giữ một logical effect |
| `BATCH-28` | Worker crash giữa durable claim và success | Restart worker | Reclaim sau lease, không bỏ mất item |
| `BATCH-29` | Sensitive rejection | Payload chứa dữ liệu khách hàng | Logs/DLT không lộ PII, ACL/retention đúng |
| `BATCH-30` | Suite parallelism | N tests/containers cùng môi trường | Unique IDs, isolated JobRepository/DB, không flaky |

### Các oracle dễ bị bỏ sót

| Tầng | Dữ liệu quan sát | False positive nếu bỏ qua |
|---|---|---|
| Spring Batch metadata | `JobExecution.status`, `StepExecution.status`, ExitStatus, skip/retry/rollback counters | Dùng mỗi log “finished” |
| Business PostgreSQL | Rows committed, key/value/tenant, distinct business operations | Job COMPLETED dù writer bị mock |
| Rejection store | Reason code, source ID, số terminal rejections | SkipCount tăng nhưng mất bản ghi lỗi |
| Fault injector | Số attempts và thứ tự lỗi | Không chắc retry thật sự được kích hoạt |
| Restart | Cùng JobInstance + new Execution, checkpoint | Thực ra chạy một job mới với timestamp |
| External API | Request IDs, provider-side outcome | Mockito verify chỉ chứng minh method được gọi |
| Scheduler | Scheduled trigger time + claim/execution state | Một instance pass nhưng hai pods cùng chạy |
| CI | JUnit test cases executed, elapsed, container readiness | Build xanh nhưng 0 tests |

### Không suy “skip đúng” chỉ từ việc ghi rejection

Rejection row có thể được ghi ở một attempt rồi transaction xử lý bị rollback. Cần phối hợp **skip count, commit/transaction state và reason**. Ngược lại, job có thể COMPLETED mà không ghi rejection vì processor đã `return null` để filter item. Đánh giá số liệu ở đúng tầng trước khi kết luận.

## 29. CI isolation: tách thời gian, data, job metadata và background threads

### Nguồn không ổn định và cách khắc phục

| Vấn đề | Nguyên nhân | Cách tạo test đáng tin |
|---|---|---|
| Job auto-run trước khi seed | Spring Boot tự launch Batch Jobs lúc context startup | `spring.batch.job.enabled=false` rồi launch chủ đích |
| Test chạy theo cron thật | Time zone/đến giờ/OS scheduling | Gọi `trigger()` với injected `Clock` hoặc test scheduler riêng |
| “Chạy lại” nhưng Job đã COMPLETED | Identifying params trùng | Dùng importId riêng cho test mới, giữ nguyên khi kiểm restart |
| Test sau gặp duplicate rows | Cleanup bỏ sót committed chunks | Delete theo importId/namespace, không truncate toàn DB |
| PostgreSQL container stop nhưng context cached | Lifecycle class/static Testcontainers | Container/context lifecycle thống nhất hoặc `@DirtiesContext` |
| Skip listener chập chờn | Shared datasource khác, transaction timing | Test DB commit, không assert callback log đơn thuần |
| Retry count thay đổi | Chunk rollback/writer re-invocation implementation | Assert bounded attempts/side effects, không quá ràng buộc số không được contract hóa |
| “Transient” không giống thực tế | Mock throw exception type khác JDBC translation | Test SQLState/DB/Toxiproxy riêng |
| Data source pool hết connection | Concurrent jobs/long transactions | Giới hạn pool/worker/chunk, monitor pending/leased |
| Scheduler job chạy trùng nhiều pods | `@Scheduled` là local trigger | Shared lock/lease/JobRepository unique, test race |
| Error store chứa PII | Raw exception/payload logging | Sanitization, encryption/ACL/retention |
| DLT topic/message bị nhận nhầm | Shared group/offset/topic giữa suites | Dynamic topic/group/keys, broker Testcontainers |
| Test `@Transactional` tự rollback | JUnit context che real committed state | Không dùng test-managed TX cho commit/restart scenarios |
| Step restart input đổi | CSV/staging bị cập nhật hoặc sắp xếp khác | Immutable `importId` snapshot + deterministic ordering |
| Context config lệch phiên bản | Batch 4/5/6 APIs khác nhau | Pin dependencies và test đúng runtime thực tế |

### Mẫu cấu hình Spring Boot cho integration test

```properties
spring.batch.job.enabled=false
spring.batch.jdbc.initialize-schema=always
spring.datasource.hikari.maximum-pool-size=12
logging.level.org.springframework.batch=INFO
```

**Điều kiện:** `initialize-schema=always` chỉ thích hợp với **database thử nghiệm riêng**; production nên quản lý Spring Batch metadata schema qua migrations/config có kiểm soát, không reset bảng runtime vô ý. Worker trong hướng dẫn này **không** chạy project build hay sửa cấu hình; đây chỉ là đoạn tham khảo để học viên tích hợp.

### Clock có thể inject, cron không nên là oracle của logic nghiệp vụ

```java
@TestConfiguration
class TestClockConfiguration {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T02:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Nếu test business date cho scheduler, một `Clock.fixed` giúp kiểm tra `targetDate=2026-12-11` mà không cần đợi 02:00. Nhưng nó **không chứng minh cron scheduler sẽ tự kích hoạt đúng giờ trong cluster hoặc DST**. Muốn kiểm tra trigger thật, dùng integration test với scheduler hoặc công cụ clock/trigger abstraction có kiểm soát và không phụ thuộc vào thời gian máy CI.

### Ưu tiên đầu vào tất định và feedback sau mỗi failure

Tạo test rows theo `importId` random nhưng **row_key cố định trong từng scenario**. Khi inject lỗi writer, dùng `AtomicBoolean`/`AtomicInteger` để fail đúng attempt theo điều kiện, không dùng “một trong 100 lần có thể DB timeout”. Gọi JobLauncher đồng bộ khi muốn quan sát terminal `JobExecution`; nếu application dùng async launcher, chờ JobRepository đạt terminal status bằng Awaitility có timeout thay vì assert ngay sau `launch`.

### Bảo vệ CI khỏi retry storm

Một test lỗi provider 503 có thể vô tình retry trên nhiều tầng với backoff vài phút, làm worker build treo. Trong test profile, cấu hình retry delay/attempt count nhỏ nhưng **giữ nguyên logic phân loại lỗi**, dùng virtual/test clock khi phù hợp, overall test timeout và teardown/close clients. Không được làm test pass bằng cách bỏ timeout/skip limit vốn là yêu cầu cần kiểm chứng.

### Đo metrics phục vụ vận hành

| Metric/trace | Ý nghĩa | Cardinality/PII |
|---|---|---|
| `batch_job_runs_total{job,status}` | Tần suất completed/failed/stopped | Không dùng importId random làm label |
| `batch_step_skip_total{phase,reason}` | Read/process/write skips theo loại | Reason code ổn định, không raw message |
| `batch_retry_attempts_total{operation,errorClass}` | Retry theo tầng và nguyên nhân | Tránh đưa row ID vào metric label |
| `batch_chunk_rollback_total` | Dấu hiệu DB transaction bất ổn | Đo cùng DB error rate |
| `batch_rejections_open` | Số terminal errors chưa xử lý | Phân nhóm theo nguồn/tenant khi phù hợp |
| `batch_job_duration_seconds` | Thời gian job hoàn tất hoặc thất bại | Có phân biệt reruns/restarts |
| `batch_pending_work_age_seconds` | Durable backlog stuck | Quan trọng nếu job catch-up |
| `batch_retry_deadline_exceeded_total` | Timeout tổng khi retry nhiều tầng | Phân biệt business deadline |
| `batch_external_side_effect_reconciliations_total` | Provider response lost/uncertain outcome | Không ghi raw token/PII |

Các tên trên chỉ là **đề xuất instrumentation**; không giả định Spring Batch tự export tất cả các tên. Tùy Micrometer/Prometheus/Spring Batch version phải cấu hình collectors hoặc listeners. Logs cần có `jobExecutionId`, `importId`, `rowKey` dạng đã bảo vệ, attempt/reason code, nhưng không ghi cả dữ liệu khách hàng hoặc credentials.

### Tách suite theo chi phí

| Suite | Mục tiêu | Dependencies |
|---|---|---|
| `InvoicePolicyUnitTest` | Taxonomy/ratio/SkipPolicy decisions | Không Docker |
| `InvoiceBatchPostgresIT` | Spring Batch config + JobRepository + DB commit/rollback | PostgreSQL Testcontainers |
| `InvoiceRestartIT` | Partial commit và restart cùng params | PostgreSQL durable metadata |
| `InvoiceScheduleIT` | Trigger identity/date, overlap/catch-up | Fixed Clock + repository/locking |
| `InvoiceDbFailureIT` | Deadlock/connection-reset real | PostgreSQL + optional Toxiproxy |
| `InvoiceProviderIT` | HTTP 429/503/timeouts/idempotency | HTTP server stub/sandbox |
| `InvoiceOutboxKafkaIT` | DB outbox→Kafka + consumer dedup | PostgreSQL + Kafka Testcontainers |
| `InvoiceCrashRecoveryIT` | Process kill/restart/resume | Process/container orchestration |

Không cần chạy tất cả trong mỗi local save. Nhưng PR thay `SkipPolicy`, transaction boundaries hoặc JobParameters phải có đúng suite đủ bằng chứng; những bài test “có tên integration” nhưng vẫn mock DB/JobRepository không được coi như kiểm thử DB restart thật.

## 30. Bài thực hành theo kịch bản có hướng dẫn và đáp án định hướng

**Bối cảnh:** Công ty nhập báo cáo giao dịch hàng ngày từ một nguồn ngoài vào PostgreSQL. Một Scheduler phát job theo ngày, mỗi job đọc staging, chuẩn hóa rồi ghi ledger và báo cáo lỗi. Một số trạng thái mới sẽ kích hoạt outbox event cho Kafka. Yêu cầu là không mất dòng hợp lệ, mọi dữ liệu bị bỏ phải có dấu vết, và khi hệ thống lỗi tạm thì restart không ghi trùng.

### Bài 1 — Phân loại 12 tình huống lỗi

Với mỗi tình huống, chọn `RETRY`, `SKIP/QUARANTINE`, `FAIL` hoặc một workflow đặc biệt:

| Tình huống | Chính sách đề xuất | Vì sao |
|---|---|---|
| Amount âm trong một row | SKIP có audit nếu business cho phép | Dữ liệu cố định, retry vô nghĩa |
| PostgreSQL deadlock | RETRY transaction có giới hạn | Có thể hồi phục sau rollback |
| PostgreSQL mất kết nối 20 phút | FAIL/STOP + restart sau outage | Không thể skip như bad row |
| Tên currency `XYZ` ngoài allowlist | SKIP/QUARANTINE hoặc FAIL theo criticality | Sai nội dung, không phải hạ tầng |
| `NullPointerException` trong writer | FAIL + incident | Có thể là bug, không “invalid record” |
| HTTP 429 + Retry-After | Bounded RETRY/deferred work | Provider giới hạn tải |
| HTTP 400 invalid payload | Quarantine/FAIL theo domain | Thường permanent |
| HTTP POST payment response mất | Reconcile/idempotent retry | Kết quả provider chưa biết |
| Kafka publisher ack rồi crash | Outbox retry + consumer inbox | Gửi lại event, consumer cần dedup |
| CSV header thiếu cột | FAIL toàn import | Không thể parse row identity đáng tin |
| Account reference tạm chưa đồng bộ | Delay/retry hoặc quarantine theo SLA | Cần phân biệt pending dữ liệu với account thực không tồn tại |
| Hết skip budget | FAIL job + report | Không được bỏ dữ liệu ngoài mức cho phép |

**Bài làm:** xây bảng theo ý nghiệp vụ thực của bạn, bổ sung `maxAttempts`, max delay, owner, rejection retention và cách khôi phục. Đáp án không thể chỉ là “retry tất cả 3 lần”; phải có lý do theo khả năng hồi phục và side effects.

### Bài 2 — Processor validation và skip đúng loại

Cho dữ liệu:

```text
R-001: 125000.00 VND  valid
R-002: -50.00 VND     invalid amount
R-003: abc VND        invalid amount
R-004: 999.00 XXX     invalid currency
R-005: 500.00 VND     valid
```

Yêu cầu:

1. Triển khai processor ném `InvalidInvoiceRowException` có reason cụ thể.
2. Cấu hình `skip(InvalidInvoiceRowException.class)` và `skipLimit(3)`.
3. Chạy Job qua PostgreSQL Testcontainers.
4. Kiểm tra Job COMPLETED, 2 entries, 3 rejections, `processSkipCount=3`.
5. Thêm R-006 invalid, chạy với importId mới và xác nhận Job FAILED vì vượt hạn mức.

**Đáp án định hướng:** Validation sai không retry; rejection ghi trong transaction đúng. Nếu processor trả `null` thay vì ném exception, những rows này được tính là **filter**, không phải skip; test cần phát hiện khác biệt.

### Bài 3 — Không biến lỗi hạ tầng thành skip

Cho một writer wrapper ném `TransientDataAccessResourceException` trong 3 attempts đầu. Cấu hình cho retry có giới hạn nhưng **không thêm transient exception vào skip list**.

Hãy kiểm chứng:

1. Nếu lỗi hết ở attempt được policy cho phép, Job COMPLETED và DB có đúng một row.
2. Nếu lỗi kéo dài quá retry budget, Job FAILED và không có terminal rejection gắn `INVALID_AMOUNT`.
3. Vì sao `skip(Exception.class)` khiến kết quả nghiệp vụ khó tin cậy?
4. Vì sao `writerCallCount` là bằng chứng retry tốt hơn việc chỉ thấy `COMPLETED`?

**Đáp án định hướng:** Tránh dựa vào một con số attempts cố định nếu `retryLimit` version/phase semantics chưa được xác nhận; kiểm tra số attempts trong phạm vi và kết quả DB không trùng. Bản ghi hợp lệ không được “bị loại” vì database đang mất kết nối.

### Bài 4 — Transaction rollback khi rejection đang được ghi

Cho chunk R-001 valid, R-002 invalid, R-003 valid. Sau khi R-002 được chọn để skip, inject writer SQL failure trước chunk commit.

Yêu cầu:

- Từ JDBC connection độc lập, query `invoice_entries` và `import_rejections` sau failure.
- Xác nhận không có partial business effects/rejections terminal sai do transaction rollback; nếu thiết kế rejection ở transaction riêng, giải thích trạng thái provisional phải được lưu.
- Loại bỏ failure, restart cùng JobInstance; assert 2 entries và 1 rejection.
- Bảo đảm `SkipListener` có thể được gọi theo lifecycle framework nhưng **có callback không đồng nghĩa row đã commit**.

**Đáp án định hướng:** Test phải dựa trên committed DB state; không assert chỉ bằng Mockito verify(listener) hoặc log. Nếu dùng `REQUIRES_NEW` cho rejection audit, phải có phân biệt attempt/terminal như mục 26.

### Bài 5 — Restart đúng JobInstance

Chuẩn bị 26 rows hợp lệ, `chunk(25, transactionManager)`, injector làm writer fail ở R-026 đến khi job exhausted retry.

1. JobExecution #1 FAILED, 25 entries đã commit.
2. Cấu hình injector hết outage.
3. Launch **cùng identifying importId** để restart.
4. JobExecution #2 COMPLETED, tổng 26 distinct rows, không duplicate.
5. Kiểm tra metadata có **một JobInstance và hai JobExecutions** theo policy.
6. Giải thích vì sao thêm `run.id=random` thành identifying parameter làm mất bằng chứng restart.

**Đáp án định hướng:** Input snapshot bất biến, checkpoint đúng, business unique constraint vẫn bảo vệ khi có reprocessing. Nếu job đã COMPLETED rồi cùng params launch lại, framework thường từ chối thay vì coi là execution mới.

### Bài 6 — Quality gate theo tỷ lệ

Một import có 1.000 rows, skip limit tuyệt đối 100 nhưng tỷ lệ tối đa được chấp nhận là 0,5%. Job có 10 validation rejections.

- `skipLimit(100)` cho Step COMPLETED hay FAILED nếu không có lỗi khác? (Đủ điều kiện skip, Step có thể COMPLETED.)
- Tỷ lệ 10/1000 = 1%, vượt quality gate hay không? (Có.)
- Nếu toàn bộ rows hợp lệ đã commit vào `invoice_entries`, làm sao không công bố dataset chưa đạt? (Giữ import state `NEEDS_REVIEW`, publish pointer/READY flag sau gate, không gửi outbox “ImportAccepted”.)
- Cần báo cáo gì? (Rejected count, reasons, source version, owner, approval workflow.)

**Đáp án định hướng:** Spring Batch BatchStatus và **trạng thái chấp nhận dữ liệu nghiệp vụ** không phải một. Nếu muốn Step FAILED khi ratio vượt, cần explicit policy gate; số skip limit chỉ là ngưỡng tuyệt đối.

### Bài 7 — Hai scheduler instances cùng trigger

Deploy hai pods `scheduler-A` và `scheduler-B`. Cả hai tính `importId=daily-2026-12-11` và gọi JobLauncher gần như đồng thời.

Yêu cầu:

1. Chọn JobRepository/cluster lock/lease strategy và nêu ranh giới tin cậy.
2. Chứng minh **không có hai active writers thiếu kiểm soát** trên cùng import.
3. Dùng database unique constraints để bảo vệ output ngay cả khi lease/lock bị mất.
4. Nếu scheduler xuống 2 ngày, thiết kế backlog catch-up cho các `importId` bị bỏ lỡ.
5. Khi một pod giữ lease rồi pause lâu quá hạn, xử lý stale worker bằng fencing hoặc idempotency.

**Đáp án định hướng:** `@Scheduled` đơn thuần trong hai JVM sẽ có hai triggers; một `synchronized` trong Java không ngăn pod còn lại. Test hai instances/processes với cùng PostgreSQL JobRepository mới là bằng chứng cluster-wide.

### Bài 8 — Poison record, DLT và nguồn không thể parse

Trong một file CSV, dòng số 120 chứa quote chưa đóng, khiến parser không xác định được record boundary.

- `onSkipInRead` có nhận được `SourceInvoiceRow` hay không? (Không bắt buộc; chỉ throwable.)
- Có nên skip rồi tiếp tục ở “dòng tiếp theo” nếu parser đã lệch boundary? (Không nếu không xác định được record an toàn.)
- Nên làm gì với source? (Fail file/job, quarantine file/line range, yêu cầu sửa và replay theo version.)
- Nếu đầu vào là Kafka record malformed, DLT semantics nào cần test? (Serialize error metadata, recoverer publish thành công, offset/ack sau recover, không mất record.)

**Đáp án định hướng:** Không dùng `skip(Exception.class)` để biến mọi parse failure thành một dòng bẩn đã bỏ qua. Phải xác định nguồn, vị trí, thứ tự và tính toàn vẹn.

### Bài 9 — HTTP request được provider thực hiện nhưng response mất

Một Batch writer gọi `POST /payments` cho R-005, provider tạo charge rồi cắt TCP trước response. Spring Batch rollback DB chunk.

Yêu cầu:

1. Vẽ timeline hai transaction domains: PostgreSQL và provider.
2. Dùng `idempotencyKey=importId+rowKey+operationType` ổn định trên retries; kiểm tra provider contract hỗ trợ key đó.
3. Assert số **logical charges** từ provider stub/sandbox vẫn bằng 1 dù HTTP attempts có thể ≥2.
4. Nếu provider không có idempotency/query endpoint, mô tả trạng thái `UNKNOWN`/reconciliation/manual review.
5. Giải thích vì sao `@Transactional` trên writer không rollback payment.

**Đáp án định hướng:** Bất kỳ “retry POST” nào phải xuất phát từ contract về side effect/idempotency, không dựa vào `IOException` và hy vọng request trước chưa tới server.

### Bài 10 — Lưu lỗi mà không làm mất PII

Cho rejection chứa raw email, account number và lỗi SQL:

```text
R-102: account=0123456789, email=alice@example.test
reason="violated unique constraint ... account ..."
```

Yêu cầu:

- Lưu `row_key/import_id/reason_code`, thông báo an toàn, nguồn tham chiếu có ACL.
- Không ghi raw payload vào log hoặc metric labels.
- Phân tách terminal rejection với transient attempt records.
- Có quyền re-drive, approval, audit và retention phù hợp.
- Test đọc rejection với quyền khác không lộ payload nhạy cảm.

**Đáp án định hướng:** Kho lưu lỗi cũng là dữ liệu nghiệp vụ/bảo mật, không phải thư mục “đổ tất cả exceptions” không kiểm soát.

### Bài 11 — Dùng Spring Batch hoặc durable polling queue?

Cho ba nhu cầu:

1. Import file 2 triệu rows mỗi đêm, restart theo checkpoint, quality gate.
2. Gửi 200 SMS nhỏ mỗi vài phút, mỗi SMS có next retry sau 30 phút.
3. Consumer Kafka nhận events liên tục và xử lý theo offset/group.

**Đáp án định hướng:** (1) chunk-oriented Spring Batch với JobRepository và lỗi có kiểm soát; (2) durable work queue + scheduler/lease/attempt state hoặc batch framework nếu workflow phù hợp; (3) Spring Kafka listener/error handler/inbox theo broker semantics, không tự áp dụng `skipLimit` của Batch nếu không có Step.

Hãy ghi rõ vì sao **retry ở tầng được chọn** không nhân số attempts ở tầng khác và side effect được bảo vệ như thế nào.

### Bài 12 — Viết một báo cáo coverage có thể review

```text
Requirement: JOB-RETRY-SKIP-006
Test: InvoiceBatchPostgresIT.transientWriterFailureRetries...
Input: immutable staging importId=it-UUID, 2 valid rows
Real:
  Spring Batch JobLauncher/Step/JobRepository,
  Spring transaction manager, PostgreSQL Testcontainers,
  JDBC reader/processor/writer and business/rejection tables
Injected:
  Test-only writer decorator throws a transient exception once
Observed:
  writer attempts >= 2, Job COMPLETED,
  invoice_entries=2, import_rejections=0
Excluded:
  Real PostgreSQL deadlock, external HTTP, Kafka, multi-pod scheduler,
  process kill and restart
Residual risk:
  JDBC SQLState translation, multi-instance locking, provider idempotency
```

**Tiêu chí đạt:** người review xác định được lỗi được tạo **trước hay sau transaction commit**, những dependencies nào chạy thật, tác dụng phụ nào được bảo vệ và phần nào cần test khác; không kết luận “DB deadlock recovery đã được chứng minh” chỉ vì fault injector ném một subclass transient.

### Bảng nghiệm thu phần thực hành

| Nhóm | Bằng chứng tối thiểu |
|---|---|
| Policy | Bảng quyết định retry/skip/fail theo error class và business context |
| Process skip | Rejection record đúng ID/reason và Step skip count |
| Transient retry | Attempts đo được, Step cuối đúng và không duplicate DB effect |
| Skip limit | Vượt ngưỡng làm FAILED, không silent success |
| Transaction | Rollback và rejection storage được kiểm tra qua DB commit |
| Restart | Cùng JobInstance/JobParameters, committed rows không bị nhân |
| Scheduler | Clock deterministic, chống overlap/catch-up được kiểm chứng ở scope phù hợp |
| External systems | Idempotency/outbox/reconciliation ở commit domain riêng |
| CI | PostgreSQL Testcontainers, fixtures/metadata isolation và reports executed |

## 31. Checklist trước khi chấp nhận policy retry, skip và xử lý lỗi

- [ ] Đã định nghĩa **đơn vị nghiệp vụ** của item, import ID, row key và unique identity.
- [ ] Đã phân biệt scheduler retry, job restart, chunk retry, item retry và HTTP/Kafka retry.
- [ ] Không dùng `retry(Exception.class)` hoặc `skip(Exception.class)` mặc định để che lỗi.
- [ ] Có taxonomy lỗi dữ liệu permanent, lỗi hạ tầng transient, lỗi lập trình và lỗi bảo mật.
- [ ] `InvalidInvoiceRowException` chỉ phát sinh từ validation đúng nghiệp vụ, không wrap mọi Throwable.
- [ ] Processors không tạo side effects ngoài DB transaction hoặc đã có idempotency.
- [ ] Retry có attempts, backoff/jitter, overall deadline và rate-limit policy rõ.
- [ ] Không giữ transaction/chunk thread ngủ hàng giờ; long-delay retry chuyển durable pending work.
- [ ] `skipLimit` được hiểu là tổng skip của Step theo framework/version, không reset mỗi chunk.
- [ ] Đã phân biệt `filterCount` với `readSkipCount/processSkipCount/writeSkipCount`.
- [ ] Lỗi reader/CSV parser được quyết định dựa trên record boundary và khả năng xác định nguồn.
- [ ] Lỗi writer SQL được phân loại theo constraint/SQLState/domain; không skip lỗi hạ tầng.
- [ ] Rejection row lưu `importId/rowKey/reasonCode`, không chỉ log tự do.
- [ ] Lưu rejection và business write đúng transaction hoặc có state machine phân biệt provisional/terminal.
- [ ] Listener ghi rejection thất bại không bị nuốt rồi báo job success.
- [ ] Có test skip listener + chunk rollback để xác nhận committed rejection semantics.
- [ ] Writer có unique business key hoặc idempotency key ổn định qua attempts/restarts.
- [ ] Duplicate cùng key nhưng payload khác có policy phát hiện, không tự bỏ qua.
- [ ] PostgreSQL Testcontainers thực sự chạy migrations/schema và transactions cần thiết.
- [ ] Spring Batch JobRepository dùng persistent metadata đúng với checkpoint/restart.
- [ ] Reader `saveState`, tên bean và input ordering/source version ổn định.
- [ ] JobParameters identifying thể hiện business import, không thêm timestamp ngẫu nhiên để né completed instance.
- [ ] Có test Job FAILED ở chunk sau khi chunk trước đã commit; restart không mất/trùng data.
- [ ] Không đặt `@Transactional` trên JUnit test method để vô tình rollback/che committed effects của job.
- [ ] Có test retry một lần thành công, retry exhausted và skip budget exceeded.
- [ ] Những test dùng fault injector được báo rõ không phải real DB deadlock/network recovery.
- [ ] Khi claim về SQLState/transient rollback, có PostgreSQL/deadlock/Toxiproxy test thật.
- [ ] `@Scheduled` trigger có time zone, business date, catch-up và multi-instance overlap policy.
- [ ] Không dùng JVM `synchronized` như distributed lock giữa nhiều pods.
- [ ] Nếu có lease, đã xét expiry/stale worker/fencing/idempotency.
- [ ] Scheduled poller có durable attempts/status/nextAttemptAt khi cần retry lâu dài.
- [ ] `@Async` không được xem là durable queue hoặc guaranteed execution.
- [ ] Outbox/inbox được dùng khi Kafka/DB có commit domains khác nhau.
- [ ] HTTP POST/payment có idempotency key/reconciliation nếu response có thể mất.
- [ ] S3/external storage không được coi rollback cùng PostgreSQL chunk.
- [ ] Quality gate có absolute skip count, tỷ lệ, critical exceptions và publish/review state.
- [ ] Trạng thái Spring Batch COMPLETED không bị nhầm với “dataset đã được phê duyệt”.
- [ ] Kho rejection có quyền truy cập/retention/audit/re-drive, không log secrets/PII.
- [ ] Jobs/suites sử dụng unique import IDs, cleanup theo ownership, không truncate shared data.
- [ ] Spring TestContext và container lifecycle không reuse datasource/broker đã stop.
- [ ] Test async launcher chờ terminal state bằng poll có timeout, không đo trước khi job hoàn tất.
- [ ] CI xác nhận test methods thực sự executed, không phải skipped/0 tests.
- [ ] Báo cáo nêu rõ ranh giới đã kiểm chứng và residual risk của provider, scheduler cluster, process kill, Kafka.

## 32. Tổng kết

**Retry, skip và xử lý bản ghi lỗi theo chính sách ứng dụng** không phải là bật một vài annotation hay cấu hình `retryLimit`/`skipLimit` rồi xem job có trả COMPLETED hay không. Chính sách đúng bắt đầu từ việc xác định **nguyên nhân lỗi, tính hồi phục, quyền được bỏ dữ liệu, tác dụng phụ có thể lặp và trạng thái bền vững khi job thất bại**. Trong Spring Batch, chunk rollback và restart có thể khiến item được đọc, process hoặc write nhiều lần; vì vậy dữ liệu phải có identity ổn định, writer phải idempotent hoặc có business constraints, và mọi skip nghiệp vụ phải được ghi lại đủ để xử lý tiếp.

Kiểm thử tích hợp nên giữ đúng các ranh giới rủi ro: JUnit + PostgreSQL Testcontainers cho transaction/JobRepository/rejection/restart; fault injection để kiểm tra retry wiring; PostgreSQL/Toxiproxy thật khi cần kiểm tra deadlock và connection failures; HTTP/Kafka/S3 adapters thật hoặc protocol servers khi có external side effects. **Scheduler trigger, JobInstance restart và message redelivery là ba cơ chế khác nhau**, mỗi cơ chế cần một chiến lược kiểm soát duplicate và một oracle riêng.

Nếu hệ thống cho phép skip, hãy luôn trả lời **skip bao nhiêu, vì sao, ai chịu trách nhiệm sửa, có lưu đủ bằng chứng và có được công bố dữ liệu chưa đạt hay không**. Nếu hệ thống retry, hãy trả lời **thử lại ở tầng nào, bao nhiêu lần, trong bao lâu và có thể gây side effect trùng ở đâu**. Khi mọi câu trả lời đều được chứng minh bằng transaction/metadata/state và test results thay vì chỉ bằng log, bạn đã xây được nền tảng kiểm thử ổn định cho các tác vụ nền và theo lịch trong CI.

**Câu hỏi tự đánh giá:** Một writer deadlock có được tính là bản ghi “bad data” để skip không? Nếu chunk 1 commit rồi chunk 2 fail, có thể rollback cả job bằng `@Transactional` trên Step không? Nếu hai scheduler pods khởi cùng import ID, khóa nào bảo vệ dữ liệu? Nếu HTTP provider đã thực hiện lệnh nhưng trả về timeout, retry sẽ dùng cùng idempotency key hay làm lại một tác dụng phụ? Và nếu Job COMPLETED với 2% rows bị loại trong khi policy chỉ cho 0,5%, dataset đã đủ điều kiện phát hành chưa? Một bộ integration test tốt cần chứng minh từng câu bằng **đường thực thi, commit và policy cụ thể**.
