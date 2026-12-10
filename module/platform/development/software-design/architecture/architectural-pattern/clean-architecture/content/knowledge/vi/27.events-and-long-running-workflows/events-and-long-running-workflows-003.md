# Xác định thời điểm phát sự kiện trước hoặc sau commit và hệ quả thất bại

## 1. Khi nào một sự kiện trở thành sự thật bên ngoài?

Một người học đăng ký khóa học. Use case chuyển Enrollment từ PENDING sang CONFIRMED, rồi hệ thống cần thông báo cho billing, analytics và email service.

Nếu phát EnrollmentConfirmed **trước commit**, consumer có thể nhận sự kiện trong khi transaction sau đó rollback. Consumer tin rằng đăng ký đã được xác nhận, nhưng database lại không có trạng thái đó.

Nếu chỉ phát sự kiện **sau commit**, database đã lưu thành công nhưng process có thể crash trước khi gửi message. Trạng thái Enrollment tồn tại, nhưng các hệ thống khác không bao giờ biết.

Vì vậy, câu hỏi không chỉ là “phát trước hay sau commit”, mà là **điều gì phải nguyên tử, điều gì có thể eventual, và hệ thống phục hồi ra sao khi lỗi xảy ra giữa hai thao tác**.

Bài thuộc chương **Sự kiện và luồng dài** của Clean Architecture. Sau bài, người học có thể:

- Phân biệt domain event với integration event.
- Giải thích hệ quả của phát event trước commit và sau commit.
- Chọn handler cùng transaction, callback sau commit hay transactional outbox.
- Giữ event và thay đổi nghiệp vụ nhất quán qua transaction.
- Thiết kế relay/consumer chịu được duplicate và retry.
- Kiểm thử rollback, commit, publish failure và idempotency.

## 2. Domain event, integration event và message

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Domain event | Sự kiện nghiệp vụ phát sinh trong domain model | EnrollmentConfirmed |
| Integration event | Hợp đồng công bố cho hệ thống/bounded context khác | EnrollmentConfirmedV1 |
| Message | Đơn vị truyền tải qua broker/queue | Envelope có event ID, type, payload |
| Callback | Tín hiệu trong process sau một lifecycle point | Handler chạy sau commit |

Domain event thường được tạo khi aggregate thực hiện transition hợp lệ. Nó có thể tồn tại trong bộ nhớ trước khi transaction commit. **Tạo event trong domain không đồng nghĩa đã publish event ra bên ngoài.**

Integration event nên biểu đạt một fact đã được commit và có contract ổn định. Nó không nên là JPA entity, ORM proxy hoặc object nội bộ chứa mọi field của aggregate.

Ví dụ envelope:

~~~json
{
  "eventId": "evt-901",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 1,
  "aggregateId": "enr-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-10T09:00:00Z",
  "payload": {
    "studentId": "stu-7",
    "courseId": "course-42"
  }
}
~~~

occurredAt là thời điểm nghiệp vụ xảy ra; publishedAt là thời điểm relay gửi message. Hai thời điểm có thể khác nhau đáng kể.

## 3. Phát event trước commit: rủi ro phantom event

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant B as Broker
    participant C as Consumer
    U->>DB: BEGIN
    U->>DB: UPDATE Enrollment = CONFIRMED
    U->>B: Publish EnrollmentConfirmed
    B->>C: Deliver event
    U->>DB: COMMIT
    Note over DB: COMMIT thất bại / rollback
    C->>C: Consumer đã xử lý event
~~~

Nếu broker nhận event trước khi database commit, consumer có thể hành động dựa trên trạng thái chưa tồn tại. Billing có thể phát hành hóa đơn hoặc email báo thành công dù transaction bị rollback.

**Không publish integration event ra hệ thống ngoài trước commit** nếu event tuyên bố thay đổi đã thành công.

### Handler trước commit có thể hợp lệ trong phạm vi hẹp

Handler chạy đồng bộ trong **cùng local transaction** có thể cập nhật projection/bảng khác trong cùng database. Nếu handler thất bại, transaction rollback cả thay đổi gốc và phần handler.

Điều kiện:
- Handler dùng cùng transaction/resource manager.
- Side effect chỉ nằm trong transaction đó.
- Không gọi email, HTTP API hoặc broker không tham gia cùng atomic transaction.
- Handler không tạo vòng lặp khó kiểm soát hoặc kéo dài transaction quá mức.

Đây là cơ chế điều phối nội bộ, chưa phải integration event đã được công bố.

## 4. Phát trực tiếp sau commit: tránh event giả nhưng có thể mất event

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant B as Broker
    U->>DB: BEGIN
    U->>DB: UPDATE Enrollment
    U->>DB: COMMIT
    U->>B: Publish event
    B-->>U: ACK
~~~

Ưu điểm: consumer chỉ nhận event sau khi trạng thái gốc đã commit.

Nhưng có hai cửa sổ lỗi:

1. Database commit thành công, process crash trước khi publish: **mất event**.
2. Publish thành công, process crash trước khi ghi nhận đã gửi: lần phục hồi có thể publish lại, tạo **duplicate**.

Callback kiểu afterCommit bảo đảm thứ tự callback trong lifecycle transaction, nhưng callback trong memory không phải durable queue. Nếu event quan trọng, không thể chỉ dựa vào callback.

Dùng callback sau commit cho tác vụ best-effort có thể chấp nhận mất, ví dụ refresh cache có TTL hoặc metric phụ. Với integration event ảnh hưởng billing, inventory, entitlement hoặc workflow khác, cần lưu event bền vững cùng transaction.

## 5. Transactional outbox: state và event cùng commit

Outbox giải quyết dual-write giữa database và broker bằng cách **chỉ thực hiện một commit trong database**:

~~~mermaid
flowchart TD
    UC["Use case / domain transition"] --> TX["One database transaction"]
    TX --> A[("Enrollment state")]
    TX --> O[("Outbox event")]
    O --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> C["Consumer"]
~~~

Trong một transaction:
1. Lưu Enrollment ở trạng thái CONFIRMED.
2. Ghi một outbox row chứa integration event.
3. Commit.

Nếu transaction rollback, cả state và outbox đều không tồn tại. Nếu commit thành công, relay có thể gửi lại event sau khi process phục hồi.

Outbox không yêu cầu database và broker tham gia distributed transaction. Nó tạo **durable handoff**: database lưu event cần phát; relay chuyển event sang broker.

Schema PostgreSQL minh họa:

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    claim_owner TEXT,
    lease_until TIMESTAMPTZ
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(next_attempt_at, occurred_at)
    WHERE published_at IS NULL;
~~~

Payload là integration contract đã serialize, không phải object persistence. Lưu schema version để consumer xử lý phiên bản message.

## 6. Ghi domain change và outbox qua cùng transaction boundary

Application sở hữu các port:

~~~java
public interface TransactionRunner {
    <T> T inTransaction(java.util.function.Supplier<T> work);
}

public interface EnrollmentRepository {
    Enrollment load(UUID enrollmentId);
    void save(Enrollment enrollment);
}

public interface Outbox {
    void append(IntegrationEvent event);
}
~~~

Domain aggregate tạo event khi transition hợp lệ:

~~~java
public final class Enrollment {
    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private long version;

    public EnrollmentConfirmed confirm(Clock clock) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
        status = Status.CONFIRMED;
        version++;
        return new EnrollmentConfirmed(
            id, studentId, courseId, version, clock.instant()
        );
    }
}
~~~

Use case:

~~~java
public final class ConfirmEnrollment {
    private final TransactionRunner transactions;
    private final EnrollmentRepository enrollments;
    private final Outbox outbox;
    private final Clock clock;

    public ConfirmEnrollment(
        TransactionRunner transactions,
        EnrollmentRepository enrollments,
        Outbox outbox,
        Clock clock
    ) {
        this.transactions = transactions;
        this.enrollments = enrollments;
        this.outbox = outbox;
        this.clock = clock;
    }

    public void execute(UUID enrollmentId) {
        transactions.inTransaction(() -> {
            Enrollment enrollment = enrollments.load(enrollmentId);
            EnrollmentConfirmed event = enrollment.confirm(clock);

            enrollments.save(enrollment);
            outbox.append(EnrollmentConfirmedV1.from(event));
            return null;
        });
    }
}
~~~

Điều kiện quan trọng: EnrollmentRepository và Outbox phải tham gia **cùng transaction** do composition root/adapter cấu hình. Outbox.append chỉ insert row, không gửi broker. Nếu hai adapter dùng hai database/transaction manager khác nhau, ví dụ này không còn atomic.

Một lựa chọn khác là application thu thập domain events rồi transaction-aware mapper chuyển chúng thành outbox records. Dù cách nào, integration event phải được persist cùng transaction với state mà nó mô tả.

## 7. Relay gửi sau commit và chấp nhận at-least-once

Relay chọn các row chưa publish, claim chúng bằng lease trong transaction ngắn, commit claim, rồi gửi đến broker. Với PostgreSQL, nhiều relay có thể dùng FOR UPDATE SKIP LOCKED:

~~~sql
BEGIN;

WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND next_attempt_at <= now()
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY occurred_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET claim_owner = :worker_id,
    lease_until = now() + interval '30 seconds'
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING o.event_id, o.event_type, o.payload;

COMMIT;
~~~

Sau commit, relay publish các row đã claim ngoài transaction database. Khi broker ACK, relay cập nhật published_at và xóa lease với điều kiện event_id và claim_owner vẫn thuộc worker hiện tại. Khi gửi thất bại, relay tăng attempts, đặt next_attempt_at theo backoff và xóa lease. Nếu relay crash, lease hết hạn để worker khác claim lại. Không giữ row lock/DB transaction trong lúc chờ network.

Nếu publish kéo dài quá lease, worker khác có thể claim lại và gửi duplicate. Chọn lease phù hợp, gia hạn lease khi cần và vẫn giữ consumer idempotent; lease giảm xử lý đồng thời nhưng không thay thế deduplication.

Một crash có thể xảy ra sau khi broker đã nhận event nhưng trước khi relay đánh dấu published_at. Relay sẽ gửi lại cùng event ID. Đây là **at-least-once delivery**.

Outbox không bảo đảm exactly-once end-to-end. Consumer phải chịu được duplicate.

Đối với nhiều event của cùng aggregate, nếu thứ tự quan trọng, cần partition theo aggregate ID, lưu aggregate version/sequence, và consumer phát hiện event đến sai thứ tự hoặc bị thiếu. ORDER BY occurred_at đơn thuần không bảo đảm thứ tự giữa nhiều relay/partition.

## 8. Consumer idempotency bằng inbox/deduplication

Consumer lưu event ID đã xử lý trong cùng transaction với thay đổi local:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Pseudo flow:

~~~java
void handle(EnrollmentConfirmedV1 event) {
    transactions.inTransaction(() -> {
        boolean firstDelivery =
            inbox.tryInsert("billing-projection", event.eventId());

        if (!firstDelivery) {
            return null; // Duplicate: không áp dụng side effect lần nữa.
        }

        billingProjection.recordEnrollment(event);
        return null;
    });
}
~~~

tryInsert phải dùng unique constraint và trả false khi event đã tồn tại; với PostgreSQL có thể dùng INSERT ... ON CONFLICT DO NOTHING và kiểm tra số row được insert. Insert inbox và cập nhật projection phải cùng transaction. Nếu xử lý thất bại, cả hai rollback để message có thể được giao lại.

Nếu consumer gọi external provider, inbox transaction không thể atomically bao phủ provider. Consumer cần truyền event ID/idempotency key sang provider hoặc tạo outbox riêng cho side effect tiếp theo.

## 9. Failure matrix: mỗi thời điểm thất bại có hệ quả khác nhau

| Thời điểm | State database | Event/message | Cách phục hồi |
| --- | --- | --- | --- |
| Trước khi transaction commit | Rollback | Outbox không có | Retry command theo idempotency |
| Commit state + outbox thành công | Đã lưu | Chưa gửi | Relay đọc outbox |
| Relay crash trước publish | Đã lưu | Chưa gửi | Retry relay |
| Broker nhận, relay crash trước mark | Đã lưu | Đã gửi nhưng chưa đánh dấu | Gửi lại; consumer dedupe |
| Consumer xử lý rồi crash trước ACK | Local state đã commit | Broker có thể giao lại | Inbox dedupe |
| Consumer lỗi trước commit | Local state rollback | Message chưa ACK | Retry/DLQ theo policy |
| Broker ngừng lâu | Outbox tồn đọng | Chưa giao | Backlog monitoring, retry và alert |

Message trong dead-letter queue không đồng nghĩa nghiệp vụ đã được giải quyết. Cần replay có kiểm soát hoặc manual recovery, giữ event ID và audit trail.

## 10. Chọn before-commit, after-commit hay outbox?

| Cơ chế | Dùng khi | Rủi ro cần hiểu |
| --- | --- | --- |
| Handler trước commit trong cùng transaction | Cập nhật dữ liệu local cần atomic với aggregate | Handler làm transaction dài; không gọi external service |
| Callback sau commit trong process | Side effect best-effort, mất có thể chấp nhận | Process crash làm callback mất; lỗi callback không rollback commit |
| Transactional outbox | Event phải được phát bền vững sang hệ thống khác | Relay at-least-once; consumer cần idempotency |
| Distributed transaction/2PC | Các resource manager hỗ trợ và yêu cầu atomic thực sự | Vận hành/phụ thuộc phức tạp; không phải lựa chọn mặc định |

Framework có hook AFTER_COMMIT hoặc transaction synchronization. Hook bảo đảm thứ tự callback trong lifecycle transaction, **không tự biến callback thành durable delivery**.

Không phát event trước commit rồi hy vọng consumer sẽ đợi database. Không publish sau commit bằng một lệnh độc lập rồi cho rằng event chắc chắn không mất.

## 11. Kiểm thử thời điểm phát và failure windows

### Rollback không được để lại outbox event

Integration test với database thật:
1. Bắt đầu transaction.
2. Lưu Enrollment CONFIRMED.
3. Insert outbox event.
4. Ném exception trước commit.
5. Đọc bằng connection mới: Enrollment chưa đổi và outbox không có row.

### Commit phải tạo cả state và outbox

Chạy use case thành công; đọc bằng connection mới và xác minh Enrollment CONFIRMED cùng một outbox event có aggregate ID/version tương ứng.

### Broker failure không làm mất event

Fake broker ném lỗi:
- Outbox row vẫn pending.
- Attempts/next retry được cập nhật theo policy.
- Khi broker phục hồi, relay gửi event với **cùng event ID**.
- Sau ACK, row được đánh dấu published.

### Duplicate delivery không áp dụng side effect hai lần

Gửi cùng event ID hai lần tới consumer; inbox chỉ có một record và projection chỉ tăng một lần.

### Crash window sau publish

Giả lập broker ACK thành công rồi dừng relay trước khi update published_at. Cho relay chạy lại; broker có thể nhận duplicate, consumer vẫn chỉ áp dụng side effect một lần.

### Không kiểm tra bằng mock duy nhất

Mock có thể xác minh use case gọi Outbox.append, nhưng không chứng minh hai repository dùng cùng transaction. Cần integration test rollback/commit với cùng database transaction manager.

## 12. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Publish integration event trước commit | Consumer thấy fact chưa commit | Outbox trong transaction |
| Callback sau commit được coi là durable | Crash làm mất event | Outbox/queue bền vững |
| Ghi state rồi publish bằng lệnh độc lập | Dual-write có cửa sổ mất event | State + outbox atomic |
| Giữ transaction DB khi publish broker | Lock dài, connection exhaustion | Commit trước, relay ngoài transaction |
| Consumer giả định message chỉ đến một lần | Duplicate side effect | Inbox/idempotency |
| Gọi mọi domain event là integration event | Lộ model nội bộ, contract không ổn định | Map sang integration schema |
| Payload chứa ORM entity | Lazy loading, schema coupling, PII | Explicit versioned DTO |
| Dùng occurred_at để bảo đảm ordering | Timestamp không đủ bảo đảm thứ tự | Aggregate version/partition |
| Xóa event ngay khi publish | Mất khả năng audit/replay | Retention/archival policy |
| Dead-letter rồi bỏ quên | Workflow mắc kẹt | Alert, replay và manual recovery |

Checklist review:
- Event là domain event hay integration event?
- Nó mô tả fact đã xảy ra hay command yêu cầu làm gì?
- Consumer có được phép nhìn thấy event trước commit không?
- Handler trước commit có dùng cùng local transaction không?
- Callback after-commit có chấp nhận mất khi process crash không?
- Nếu cần delivery bền vững, state và outbox có cùng transaction?
- Relay có retry với cùng event ID?
- Consumer có dedupe cùng transaction với local side effect?
- Có version/schema evolution và ordering strategy?
- Có theo dõi outbox backlog, retry count và dead-letter?
- Có test rollback, commit, broker failure, duplicate và crash window?

## 13. Tổng kết

**Phát trước commit** có nguy cơ công bố sự kiện mà transaction chưa thành công. **Phát trực tiếp sau commit** tránh event giả nhưng có thể mất event nếu process crash giữa commit và publish.

Với integration event quan trọng, transactional outbox thường là lựa chọn cân bằng: ghi business state và event trong cùng transaction, relay phát sau commit, consumer xử lý idempotently. Handler trước commit chỉ phù hợp cho tác động local cùng transaction; callback sau commit phù hợp khi chấp nhận best-effort hoặc đã có cơ chế durable khác.

Trong Clean Architecture, domain tạo business fact, application điều phối transaction và các port, persistence adapter ghi state/outbox, relay adapter gửi message, consumer adapter xác minh/dedupe. **Thời điểm phát event là quyết định về tính nhất quán và khả năng phục hồi, không chỉ là vị trí gọi hàm publish.**
