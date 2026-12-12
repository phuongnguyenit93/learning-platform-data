# Chụp trạng thái database hoặc tài nguyên phục vụ chẩn đoán

## 1. Khi một assertion đỏ, điều gì thực sự đã xảy ra?

Hãy xét integration test xác nhận đơn hàng: HTTP API trả `202 Accepted`, PostgreSQL lưu order `PENDING` và outbox, Kafka chuyển event, consumer xử lý tồn kho/thanh toán, cập nhật order `CONFIRMED` rồi Redis projection. Bài test đợi 12 giây và thất bại:

~~~text
ConditionTimeoutException:
Expected order.status = CONFIRMED
but was PENDING after 12 seconds.
~~~

Thông báo này nói được **kỳ vọng** và **trạng thái cuối đã nhìn thấy**, nhưng không trả lời: order có commit không, outbox đã gửi chưa, listener đã được assigned chưa, consumer có rollback không, payment simulator trả 503 hay Redis còn cũ? Một lỗi test còn có thể bị che khi `@AfterEach` xóa fixture trước khi người phát triển xem lại.

**Diagnostic snapshot** (bản chụp bằng chứng) là tập những quan sát có cấu trúc về database và các tài nguyên tích hợp ở thời điểm kiểm thử liên quan, giúp phân biệt các nguyên nhân mà không phỏng đoán từ một dòng assertion. Mục đích không phải dump toàn bộ dữ liệu, cũng không thay assertions bằng logs: bản chụp phục vụ **chẩn đoán vì sao assertion không đạt**.

Bài thuộc chương **Assertion và bằng chứng**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt assertion, observation, evidence snapshot và diagnosis.
2. Chọn nguồn authoritative/projection cần chụp cho từng invariant.
3. Quy định correlation IDs, snapshot window, nguồn, độ nhất quán và phạm vi tenant.
4. Viết các SQL/JDBC probes read-only theo đúng key, không dump `SELECT *`.
5. Chụp evidence khi Awaitility timeout, terminal failure, trước cleanup.
6. Phân biệt data absent, stale và source unavailable; giữ original exception.
7. Đọc metadata có ý nghĩa từ Kafka, Redis, RabbitMQ, object storage và HTTP stub.
8. Giới hạn time/row/byte budget, redaction và retention cho CI artifacts.
9. Dựng timeline có thể điều tra retry, idempotency, concurrency và transaction commit.
10. Nhận biết điều snapshot **không thể chứng minh** về toàn bộ lịch sử phân tán.

## 2. Ví dụ xuyên suốt và bản đồ nguồn chứng cứ

~~~mermaid
flowchart LR
    T[JUnit test] --> A[Order API]
    A --> DB[(PostgreSQL order + outbox)]
    DB --> R[Outbox relay]
    R --> K[(Kafka)]
    K --> C[Order consumer]
    C --> I[Inventory]
    C --> P[Payment HTTP stub]
    C --> DB
    C --> V[(Redis projection)]
    T --> E[Read-only evidence collector]
    E -.-> DB
    E -.-> K
    E -.-> P
    E -.-> I
    E -.-> V
~~~

Mỗi test tạo IDs riêng:

~~~text
testRunId = it-X9
tenantId = T
requestId = K
orderId = O
eventId = E
paymentIntentId = P
sku = SKU-O
kafkaTopic = it.order.X9
consumerGroup = it.handler.X9
expected = CONFIRMED
~~~

Một bản chụp khi timeout có thể chứa:

~~~text
order: O status=RESERVED version=2
outbox: E dispatchedAt=present retries=1
consumer: E lastError=PAYMENT_503 attempts=2
inventory: reservation=ACTIVE quantity=2
payment: intent P successfulCharges=0 requestAttempts=2
redis: O status=PENDING version=0
~~~

Điều này gợi ý điểm nghẽn ở payment retry, nhưng **không chứng minh** Kafka đã xử lý end-to-end: outbox dispatched không đồng nghĩa consumer business commit.

### 2.1. Test nào cần chụp nguồn nào?

| Invariant/test | Nguồn quan sát | Câu hỏi |
| --- | --- | --- |
| HTTP acceptance bền vững | Response + PostgreSQL | Có committed job/order/outbox không? |
| Transaction rollback | PostgreSQL authoritative | Có row lẽ ra phải rollback không? |
| Consumer idempotency | Consumer ledger + business DB | Event được thử mấy lần, business effect mấy lần? |
| No-double-charge | Stateful HTTP provider simulator | Successful charges của intent P là bao nhiêu? |
| Inventory compensation | Reservation ledger/counter | Hàng đã thực trả lại chưa? |
| Cache convergence | Primary DB + Redis/read API | Projection version đang ở đâu? |
| Scheduled trigger | Job table | Có duplicate theo schedule occurrence không? |
| Export artifact | Job row + object storage | SUCCEEDED có file đọc được không? |
| Authorization | Auth context + scoped business rows | Có cross-tenant side effect không? |
| Cleanup | Owned DB rows/keys/topics | Có late writes/orphan resources không? |

**Chỉ thu bằng chứng đáp ứng giả thuyết cần kiểm**, không mặc định một failure phải chụp cả hệ thống.

## 3. Assertion khác observation và khác kết luận nguyên nhân

| Khái niệm | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| Assertion | `status == CONFIRMED` | Tiêu chí pass/fail |
| Observation | Lần đọc thấy `RESERVED` | Dữ liệu tại một thời điểm |
| Snapshot | Order + outbox + payment + timestamps | Tập các observations liên quan |
| Diagnosis | “Payment retry có thể đang stuck” | Giả thuyết cần đối chiếu |

Một snapshot:

~~~json
{
  "scenario": "OrderConfirmationIT",
  "expected": "CONFIRMED",
  "order": {"id": "O", "status": "RESERVED", "version": 2},
  "payment": {"intent": "P", "successfulCharges": 0, "lastHttpStatus": 503}
}
~~~

không tự biết `RESERVED` là sai. Nếu payment đang retry và còn trong deadline, trạng thái có thể hợp lệ; nếu đã hết business SLA mà không có recovery, đó có thể là liveness failure.

### 3.1. Không có row khác với không đọc được row

~~~text
ABSENT             query thành công, 0 row theo exact key
PRESENT(...)       query thành công, đã đọc row
ERROR(42P01)       lỗi SQL/migration, table không tồn tại
UNAVAILABLE        datasource/network timeout
NOT_CAPTURED       snapshot policy không thu nguồn này
TRUNCATED          có thêm rows nhưng giới hạn size
~~~

Không được bắt mọi `Exception` rồi trả `Optional.empty()`, vì như thế một lỗi connection sẽ bị ghi thành “order không tồn tại”.

### 3.2. Snapshot không chứng minh toàn bộ lịch sử

`PENDING → CONFIRMED → RESERVED` có thể diễn ra nhanh giữa hai lần đọc. Snapshot cuối chỉ thấy `RESERVED`. Muốn chứng minh monotonicity hoặc số business effects cần audit/state transition ledger, database constraints hoặc fault-injection test, không tăng polling lên 1 ms rồi giả định bắt mọi state.

### 3.3. Snapshot phân tán không nguyên tử

PostgreSQL được đọc lúc `t1`, Redis lúc `t2`, payment stub lúc `t3`. Worker có thể vẫn chạy giữa các lần đọc. Collector phải ghi capture window và per-source timestamps; không tuyên bố đó là một **distributed transaction snapshot**.

## 4. Chọn thời điểm chụp khi test chạy

Một workflow nhiều giai đoạn có những checkpoint:

~~~text
PREPARED       fixtures committed; dependencies ready
TRIGGERED      POST response/idempotency/orderId
ACCEPTED       job/order/outbox exists in committed DB
PROCESSING     last lightweight state from Awaitility
FAILED         terminal wrong state or bounded timeout
CAPTURED       detailed snapshots before cleanup
CLEANED        owned background work stopped, resources removed
~~~

Các thời điểm hữu ích:

- **Trước trigger:** fixture và readiness để phân biệt lỗi setup.
- **Ngay sau accepted:** giữ response headers, job/event ID, committed rows tối thiểu.
- **Trong vòng chờ:** lưu last immutable observation, không quét nhiều hệ thống mỗi 100 ms.
- **Khi assertion fail:** chụp các nguồn liên quan trước cleanup.
- **Sau cleanup (khi cần):** verify không còn row/key/task thuộc test, không lẫn với evidence của lỗi gốc.

### 4.1. Chụp khi fail, không chụp mọi poll

~~~text
Awaitility every 200ms:
    SELECT status, version WHERE tenant_id=T AND id=O
    save lastOrderSnapshot

On timeout:
    read order + outbox + processed events
    read payment provider journal
    read Redis projection
    optionally read Kafka broker/consumer diagnostics
~~~

Nếu mỗi poll chạy 15 SQL queries và 5 admin calls, observer tự làm chậm hệ thống, khiến timeout xảy ra do chính hoạt động chẩn đoán.

### 4.2. Snapshot trước cleanup

Nếu `@AfterEach` xóa tables/Redis keys rồi `TestWatcher` mới chạy, bằng chứng quan trọng có thể đã mất. Chụp trực tiếp trong catch/finally có điều kiện trước cleanup, hoặc thiết kế JUnit extension/lifecycle rõ. Không giả định tất cả callbacks của extension chạy trước `@AfterEach`.

### 4.3. Timeout không dừng worker

Hết thời gian Awaitility không dừng Kafka consumer. Trong lúc chụp, trạng thái có thể còn thay đổi; nếu test-owned worker có checkpoint có thể pause để chụp ổn định, cần ghi rõ snapshot là **sau khi can thiệp**. Không stop shared Spring context hoặc broker mà parallel tests khác đang dùng.

## 5. Tiêu chuẩn của một evidence snapshot có ích

Một bản chụp phải có:

- **Scope:** exact `tenantId + orderId/jobId/eventId`, tránh reads toàn bảng.
- **Provenance:** source name, database/schema, primary/replica, broker/consumer group.
- **Capture window:** start/end UTC, elapsed test deadline; không gọi đó là thời điểm nguyên tử.
- **Read-only:** không mutate, ack message, enqueue, flush cache hoặc resend.
- **Consistency:** transaction isolation và giới hạn cross-resource rõ.
- **Bounded cost:** SQL timeout, max rows/bytes và total collector budget.
- **Deterministic order:** `ORDER BY` và normalization timestamps/NULL.
- **Redaction:** allowlist fields, không xuất raw payload, secrets hoặc PII.
- **Causal linkage:** correlation IDs giữa HTTP, DB, broker, provider.
- **Fault tolerance:** nguồn nào unavailable thì thể hiện unavailable, không che failure gốc.
- **Retention:** diagnostics chỉ ở môi trường test, theo chính sách CI artifacts.

Ví dụ envelope:

~~~json
{
  "schemaVersion": 1,
  "testRunId": "it-X9",
  "condition": "order O becomes CONFIRMED",
  "capturedAtStartUtc": "2026-12-12T04:00:01Z",
  "capturedAtEndUtc": "2026-12-12T04:00:02Z",
  "sources": {
    "postgres.orders": {"state": "OK", "rows": 1},
    "postgres.outbox": {"state": "OK", "rows": 1},
    "redis.projection": {"state": "UNAVAILABLE", "code": "READ_TIMEOUT"},
    "kafka.consumer": {"state": "NOT_CAPTURED"}
  }
}
~~~

Không có nguồn thì ghi `NOT_CAPTURED`, không đoán giá trị. Một collector vẫn hữu ích khi Redis hỏng nhưng PostgreSQL còn đọc được.

## 6. Schema và SQL probe tập trung theo business key

Schema PostgreSQL minh họa (không phải migration cho mọi ứng dụng):

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, request_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    tenant_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    dispatched_at TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### 6.1. Order row và version

~~~sql
SELECT id, tenant_id, status, version, updated_at
FROM orders
WHERE tenant_id = :tenantId
  AND id = :orderId;
~~~

`version` phát hiện stale read; `updated_at` giúp biết lần application cập nhật gần nhất nhưng **không** là PostgreSQL commit timestamp đáng tin trong mọi kiến trúc.

### 6.2. Outbox pending/dispatched/retries

~~~sql
SELECT event_id, event_type, dispatched_at,
       attempt_count, last_error_code, created_at
FROM order_outbox
WHERE tenant_id = :tenantId
  AND aggregate_id = :orderId
ORDER BY created_at, event_id
LIMIT 20;
~~~

`dispatched_at` thường chỉ là mốc relay đánh dấu gửi theo implementation, **không** chứng minh consumer đã xử lý nghiệp vụ. Ghi count tổng hoặc `truncated=true` nếu cắt danh sách, tránh bỏ mất nhiều events mà không nói.

### 6.3. Consumer processing ledger

~~~sql
SELECT consumer_name, event_id, order_id, processed_at
FROM processed_events
WHERE order_id = :orderId
  AND event_id = :eventId
ORDER BY consumer_name
LIMIT 20;
~~~

Một ledger row không chứng minh external charge chỉ xảy ra một lần nếu side effect nằm ngoài transaction ledger. Thiếu ledger row cũng không khẳng định consumer chưa từng đọc record (có thể crash trước commit).

### 6.4. Duplicate theo idempotency key

~~~sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :tenantId
  AND request_id = :requestId;
~~~

Count theo request key quan trọng hơn chỉ query orderId trả lần đầu, vì duplicate order có thể mang ID khác. Dùng index và exact key; không chạy `COUNT(*)` toàn database.

### 6.5. Không dùng SELECT * hoặc raw event payload

Cột chứa email, token, customer address, payment details, signed URLs hoặc raw JSON có thể xuất hiện trong `SELECT *`. Evidence collector nên có **allowlist**: status, version, error code, attempt count, safe IDs, payload length/schema version/hash khi cần; hash không phải biện pháp ẩn danh tuyệt đối nếu đầu vào đoán được.

## 7. Một transaction đọc cho nhiều bảng PostgreSQL

Khi cần nhìn `orders`, `order_outbox` và `processed_events` ở **một trạng thái nhất quán trong cùng PostgreSQL database**, có thể dùng transaction `REPEATABLE READ READ ONLY`:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '1000ms';

SELECT id, status, version, updated_at
FROM orders
WHERE id = :orderId AND tenant_id = :tenantId;

SELECT event_id, dispatched_at, attempt_count, last_error_code
FROM order_outbox
WHERE aggregate_id = :orderId AND tenant_id = :tenantId
ORDER BY created_at, event_id
LIMIT 20;

SELECT consumer_name, processed_at
FROM processed_events
WHERE order_id = :orderId AND event_id = :eventId
ORDER BY consumer_name
LIMIT 20;

COMMIT;
~~~

Trong PostgreSQL, các queries dưới `REPEATABLE READ` của cùng transaction đọc cùng MVCC snapshot sau khi snapshot được xác lập; không nhìn các commits mới xuất hiện giữa những SELECT đó. Nó hữu ích để tránh ghi nhận order version 3 nhưng outbox query lại dựa trên committed version 4, rồi người debug suy diễn sai.

### 7.1. Read-only không có nghĩa hệ thống đứng yên

Transaction này không khóa mọi writers và không đóng băng Kafka/Redis/payment provider. Worker khác vẫn có thể commit thay đổi sau snapshot đó. Ghi rõ `source=postgres-primary`, `isolation=REPEATABLE_READ`, `readOnly=true`, `capturedAt`; không gọi đó là distributed snapshot.

### 7.2. Không giữ transaction quá lâu

Một transaction mở lâu có thể giữ MVCC snapshot khiến dead tuples chậm được dọn, chiếm connection pool, gây contention hoặc đụng DDL. Snapshot probe phải có budget riêng, lọc theo index, giới hạn rows và kết thúc nhanh. `READ ONLY` không khiến một `SELECT` lớn hoặc join sai tự trở thành nhẹ.

### 7.3. Dùng connection/transaction độc lập với test

Một test method có `@Transactional` có thể chứa fixture chưa commit. Nếu evidence collector dùng cùng transaction/session, nó có thể thấy rows chưa committed không phản ánh điều worker ở thread khác thấy. Với integration test background, cần query trạng thái đã COMMIT qua connection/transaction riêng, ví dụ `TransactionTemplate` propagation `REQUIRES_NEW` khi phù hợp và dùng JdbcTemplate queries read-only.

### 7.4. Spring readOnly flag không phải bảo đảm tuyệt đối

`@Transactional(readOnly=true)` hoặc `TransactionTemplate.setReadOnly(true)` có tác dụng như một hint/optimization và có thể được driver/transaction manager truyền xuống database; mức cưỡng chế tùy stack. Với chẩn đoán có yêu cầu chỉ đọc nghiêm ngặt, sử dụng database account chỉ có SELECT, hoặc transaction `READ ONLY` có xác thực, kết hợp query allowlist. Đừng dựa vào tên annotation để kết luận collector chắc chắn không thể mutate.

## 8. Snapshot JDBC: dữ liệu bất biến và SQL parameter binding

Một probe nên trả về **DTO nhỏ, bất biến**, không trả managed JPA entity. Ví dụ:

~~~java
public record OrderDbSnapshot(
    UUID tenantId,
    UUID orderId,
    String status,
    long version,
    Instant updatedAt
) {}

public record OutboxDbSnapshot(
    UUID eventId,
    String eventType,
    boolean dispatched,
    int attempts,
    String lastErrorCode
) {}
~~~

Một repository read-only:

~~~java
public final class OrderEvidenceDao {
    private final JdbcTemplate jdbc;

    public OrderEvidenceDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderDbSnapshot> order(
            UUID tenantId, UUID orderId) {

        List<OrderDbSnapshot> rows = jdbc.query("""
            SELECT tenant_id, id, status, version, updated_at
            FROM orders
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, n) -> new OrderDbSnapshot(
                rs.getObject("tenant_id", UUID.class),
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("version"),
                rs.getTimestamp("updated_at").toInstant()),
            tenantId, orderId);

        return rows.stream().findFirst();
    }
}
~~~

Đây là Java/JDBC fragment cho bài học; cần imports, datasource bean và migrations đúng schema. Param binding `?` ngăn việc nối raw user input thành SQL. Với `List` nếu invariant có thể có duplicates, không tùy tiện `findFirst()` rồi che số rows: query cardinality riêng theo business key.

### 8.1. Tại sao không dùng JPA entity.toString()?

Entity có thể:

- Lazy-load các relationships khi formatter chạy.
- Chứa password hash, email, payment details hoặc signed URL.
- Thay đổi do dirty tracking/mutable fields.
- Khi bị detached, ném `LazyInitializationException`.
- Có circular references khi stringify/serialize.

DTO snapshot chỉ giữ các fields được phép dùng để chẩn đoán và có semantics rõ. Khi cần một relationship, tạo query cho relationship đó theo exact ID.

### 8.2. Đảm bảo thứ tự kết quả ổn định

~~~sql
SELECT event_id, event_type, created_at, dispatched_at
FROM order_outbox
WHERE aggregate_id = :orderId
ORDER BY created_at, event_id
LIMIT 25;
~~~

`ORDER BY created_at, event_id` giúp snapshots của cùng dữ liệu có thứ tự ổn định hơn khi timestamps trùng. Nếu không ORDER BY, database có thể trả rows theo physical order khác nhau, gây diff nhiễu. `LIMIT 25` là sample; nếu còn dữ liệu, ghi `truncated=true`/`totalCount` nếu truy vấn count đủ rẻ.

### 8.3. Vì sao cần tách read error khỏi ABSENT?

Một collector kiểu:

~~~java
try {
    return Optional.of(jdbc.queryForObject(sql, mapper, id));
} catch (Exception ignored) {
    return Optional.empty(); // SAI
}
~~~

biến `BadSqlGrammarException`, `CannotGetJdbcConnectionException` và `DataAccessResourceFailureException` thành “không có order”. Thiết kế tốt hơn dùng typed outcome, ví dụ `PRESENT/ABSENT/UNAVAILABLE/ERROR` với `errorCode` được sanitize. `EmptyResultDataAccessException` có thể là ABSENT nếu query định nghĩa một row; **các lỗi khác không được tự coi là vắng mặt**.

## 9. Chụp snapshot nhiều nguồn theo cửa sổ thời gian

Một collector có thể lấy lần lượt:

~~~text
capture start = t0 UTC
  PostgreSQL: orders/outbox/processed ledger at t1
  HTTP payment simulator ledger at t2
  Redis projection version at t3
  Broker group metadata at t4
capture end = t5 UTC
~~~

Do không có global transaction, mỗi nguồn cần:

- `sourceName` và endpoint alias không nhạy cảm.
- `capturedAtUtc` hoặc khoảng start/end của probe.
- `status=OK/ABSENT/UNAVAILABLE/ERROR/NOT_CAPTURED`.
- Một `value` đã giới hạn/redacted.
- `elapsedMs` và error type/code an toàn.
- `truncated`/sample limit nếu có.

### 9.1. Dữ liệu “không đồng thời” phải được mô tả đúng

Tại `t1` order còn PENDING, `t2` payment đã SUCCEEDED, `t3` order CONFIRMED. Nếu snapshot in cùng một table với order=PENDING và payment=SUCCEEDED, không nhất thiết có inconsistency vĩnh viễn: có thể worker vừa tiến triển giữa probes. Report phải cho phép diễn giải **timeline** chứ không gắn một timestamp duy nhất lên toàn bộ fields.

### 9.2. Không đợi toàn bộ resources trả lời để giữ một chứng cứ nhỏ

Nếu Redis đang chết, Redis probe có thể timeout. Collector không nên làm mất kết quả PostgreSQL đã thu. Thiết kế per-source timeout/circuit breaker, thu best-effort trong tổng budget nhỏ, và trả trạng thái partial:

~~~text
postgres.orders=OK(CONFIRMED,v3)
postgres.outbox=OK(dispatched=1)
redis.projection=UNAVAILABLE(READ_TIMEOUT)
payment.stub=OK(successfulCharges=1)
broker.group=NOT_CAPTURED
~~~

Lỗi Redis chẩn đoán có thể là nguyên nhân API trả stale, nhưng không có evidence từ Redis thì ghi unavailable, không đoán version.

### 9.3. Tách nội dung phục vụ con người và máy đọc

Một JSON record chuẩn hóa có thể giúp CI diff/summarize; một text summary ngắn giúp developer đọc ngay. Cả hai xuất từ cùng DTO đã sanitized, không viết hai reporters tự chọn fields khác nhau rồi cho kết luận mâu thuẫn.

## 10. Awaitility: giữ last observation, capture khi timeout

Không chụp mọi nguồn mỗi poll. Ví dụ test JUnit 5:

~~~java
AtomicReference<OrderDbSnapshot> last =
    new AtomicReference<>();
AtomicInteger observations = new AtomicInteger();

try {
    await("order O becomes CONFIRMED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderDbSnapshot current =
                evidenceDao.order(tenantId, orderId)
                    .orElse(null);

            last.set(current);
            observations.incrementAndGet();

            assertThat(current).isNotNull();
            assertThat(current.status())
                .isEqualTo("CONFIRMED");
        });
} catch (ConditionTimeoutException timeout) {
    EvidenceSnapshot captured =
        collector.captureBestEffort(
            tenantId, orderId, eventId);

    throw new AssertionError(
        formatter.safeSummary(
            "CONFIRMED", last.get(),
            observations.get(), captured),
        timeout);
}
~~~

`collector`, `formatter` và `EvidenceSnapshot` là classes của ứng dụng test cần triển khai, không có sẵn trong Awaitility. Capture phải có per-source/overall diagnostic deadline. Không gọi `collector.capture()` trong happy path nếu không cần.

### 10.1. AtomicReference cho tình huống khác thread

Awaitility có thể đánh giá condition trên thread khác theo cấu hình/version. `AtomicReference` và `AtomicInteger` giúp test thread sau timeout đọc được last observation an toàn. Không giữ reference tới entity mutable/lazy; DTO bất biến.

### 10.2. Fail-fast khi trạng thái cuối sai

Nếu job đã chuyển `FAILED` hoặc order `CANCELLED` trái kỳ vọng, một `untilAsserted` với assertion `status == SUCCEEDED` có thể retry đến deadline dù state terminal. Dùng exception riêng được cấu hình fail-fast, hoặc cơ chế `failFast` của Awaitility phiên bản đang dùng. Đừng bỏ error code rồi báo timeout chung.

### 10.3. Timeout cùng transaction có thể đọc stale

Nếu JUnit test method có transaction dài/repeatable-read persistence context, cứ poll repository có thể thấy cùng bản ghi PENDING. Collector đọc qua transaction khác đôi khi thấy CONFIRMED; khi đó **mâu thuẫn là dấu hiệu observer của test sai**, không nhất thiết business worker sai. Ghi transaction scope/source ở diagnostics để phát hiện.

## 11. Bảo tồn lỗi assertion gốc nếu collector hỏng

Một collector có thể gặp connection refused, pool exhaustion, Kafka admin timeout hoặc credential error. **Không được để lỗi thu bằng chứng thay thế failure chính**.

Một pattern nhẹ:

~~~java
static void attachEvidence(
        Throwable original,
        Supplier<String> safeCapture) {

    try {
        String summary = safeCapture.get();
        original.addSuppressed(
            new EvidenceNoteException(summary));
    } catch (Exception probeFailure) {
        original.addSuppressed(
            new EvidenceNoteException(
                "Evidence unavailable: " +
                probeFailure.getClass().getSimpleName()));
    }
}
~~~

`EvidenceNoteException` có thể là exception nội bộ không chứa secrets; các JUnit reporters hiển thị suppressed exceptions khác nhau, nên một số suite cần log/attachment độc lập. Đừng bắt/nuốt `Throwable` tùy tiện hoặc chạy diagnostic probes không timeout.

### 11.1. Snapshot chỉ giải thích fail, không đảo kết quả

Nếu Awaitility đã timeout và collector đọc thấy `CONFIRMED` ngay sau đó, test **vẫn timeout**. Bằng chứng báo rõ trạng thái đạt sau deadline và cần điều tra latency/sampling, không tự đổi thành PASS.

### 11.2. Failure snapshot chưa phải fault injection

Chụp một HTTP provider stub có 2 successful charges là evidence rất quan trọng. Nhưng muốn chứng minh nguyên nhân double-charge do response loss, cần một test khác chủ động inject failure point và ghi attempt history. Collector không được gửi thêm request để “thử kiểm lại” vì tạo side effect mới.

### 11.3. Không làm mất diagnostic khi cleanup fail

Nếu `@AfterEach` cleanup cũng ném exception, reporter nên giữ original assertion cause và ghi cleanup failure như suppressed/log riêng; không cho cleanup exception che toàn bộ evidence snapshot. Chụp trước khi cleanup, và không giấu lỗi cleanup vì test sau có thể nhiễm dữ liệu.

## 12. JUnit lifecycle: chụp đúng lúc thay vì chỉ trông chờ TestWatcher

Một lựa chọn là `try/catch` sát assertion:

~~~java
@Test
void orderIsEventuallyConfirmed() {
    UUID orderId = submitOnce();
    try {
        awaitBusinessState(orderId);
    } catch (AssertionError failure) {
        attachEvidence(failure,
            () -> collector.captureSafe(orderId));
        throw failure;
    } finally {
        stopOwnedBackgroundWork();
        cleanupOwnedFixture(orderId);
    }
}
~~~

Đây là **skeleton**: code production test cần bảo vệ cả exception khác `AssertionError` khi muốn capture, cleanup trong finally nên tách/bắt lỗi để không che failure, và callback `stop/cleanup` không tự tạo business effects. Bản ví dụ nhấn mạnh capture **trước** resource teardown.

### 12.1. Khi nào dùng JUnit extension?

Có thể tạo extension reusable thu evidence khi test failed, nhưng phải hiểu thứ tự callbacks `BeforeEach/AfterEach/AfterTestExecution/TestWatcher` và extension registration của đúng JUnit version. Một `TestWatcher` có thể chạy khi cleanup `@AfterEach` đã thực hiện, nên không dùng nó làm bằng chứng duy nhất rằng DB còn fixture. `AfterTestExecutionCallback` hoặc explicit catch sát await có thể phù hợp hơn khi cần chụp trước `@AfterEach`, tùy extension ordering. Không giả định mọi exception từ `TestWatcher` sẽ tự làm test fail.

### 12.2. Đường capture khi test không dùng Awaitility

Nếu `MockMvc` assertion, SQL unique violation, Kafka future hoặc object storage HEAD fail, vẫn cần một hook để chụp. Có thể dùng reusable helper `withEvidence(scope, operation)` bảo toàn exception nguyên gốc, hoặc extension trước cleanup; không ép mọi failure phải biến thành Awaitility timeout mới được lưu.

### 12.3. Không bao cả setup trong cùng capture bừa bãi

Nếu container chưa start hoặc Flyway migration fail, không nên cố query 20 tables rồi làm hỏng thêm. Đường failure của **environment readiness** cần evidence khác (container state, migration error, datasource URL alias), so với failure của **business assertion** (rows, versions, outbox, consumer ledger).

## 13. PostgreSQL locks, blocking và timeout: chụp khi nghi ngờ transaction

Nếu order không đổi trong 12 giây, nguyên nhân có thể là worker bị block trên database lock. Evidence có thể gồm:

- Last business status/version.
- Wait/timeout exception của consumer.
- Transaction/connection pool metrics.
- PostgreSQL wait events hoặc backend activity nếu test role được cấp quyền.
- Lock metadata scoped theo backend/connection liên quan (không dump mọi sessions).

Ví dụ query read-only có chọn lọc (tùy PostgreSQL privileges/version):

~~~sql
SELECT pid, state, wait_event_type, wait_event,
       backend_type, xact_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, pid
LIMIT 30;
~~~

Không lưu raw `query` column vì SQL text có thể chứa literals/PII, cũng không khẳng định output là đầy đủ khi quyền xem thống kê bị hạn chế. PostgreSQL query này nhìn activity chung database, nên trong multi-tenant shared environment cần quy tắc scope nghiêm ngặt; có thể **không chụp** nếu rủi ro tiết lộ dữ liệu của tests khác.

### 13.1. Connection pool exhaustion khác application deadlock

Nếu collector không lấy được connection vì pool cạn, `pg_stat_activity` query cũng có thể thất bại. Khi đó thu HikariCP pool active/idle/pending metrics hoặc data source health có sẵn; không tạo thêm connections để “debug” liên tục. Nếu có một diagnostic datasource riêng hạn mức nhỏ/test-only, bảo đảm nó không vô tình trỏ production.

### 13.2. Lock snapshot chỉ là khoảnh khắc

Một `wait_event=Lock` tại thời điểm chụp không chứng minh deadlock vĩnh viễn; transaction có thể tiếp tục ngay sau đó. Muốn chẩn đoán stuck worker, kết hợp duration, repeated safe samples, DB timeout/error code và transaction traces. Không viết test oracle “có lock = fail” nếu concurrency/locking là behavior expected.

## 14. Kafka: trạng thái broker không đồng nghĩa business completion

Khi Kafka integration test timeout, phân biệt ba mốc:

~~~text
Producer send future completed
  != Consumer received event
  != Consumer DB transaction committed
~~~

Một snapshot có thể ghi:

~~~text
topic=it.order.X9
partition=0
recordOffset=42       (producer ACK metadata)
group=it.handler.X9
consumerAssigned=true
committedOffset=43    (broker-reported)
endOffset=44
consumerLedger(E)=PRESENT
businessState(O)=RESERVED
~~~

`committedOffset`/lag không tự chứng minh handler đã commit business DB: consumer có thể commit offset trước DB write, đó chính là một lỗi cần phát hiện. Ngược lại, DB đã commit nhưng offset chưa commit thì event có thể replay. Business effect phải được kiểm ở DB/provider ledger.

### 14.1. Chụp broker metadata bằng AdminClient

Có thể đọc topic existence, partitions, consumer group members/assignments và committed offsets bằng `AdminClient` với bounded timeout. Với exact topic/group do test sở hữu, tránh truy vấn tất cả topics/groups trong một shared cluster.

Không tạo `KafkaConsumer` observer **cùng group ID** với service handler: nó có thể gây rebalance và cướp assignment. Nếu cần observer record riêng, dùng group khác và offset policy rõ; nếu chỉ cần biết business outcome, đọc DB event ledger thường có ý nghĩa và ít can thiệp hơn.

### 14.2. Kafka ACK và outbox dispatched vẫn chưa là DONE

Producer ACK cho biết broker nhận send theo configuration. `dispatched_at` trong outbox cho biết relay đã ghi checkpoint gửi theo implementation. Neither implies consumer business commit. Nếu E đã gửi nhưng `processed_events` vắng và order vẫn PENDING, điều tra listener readiness, deserialization, transaction rollback và retry/DLT.

### 14.3. Broker logs không phải nơi dump payload

Đừng chụp raw Kafka event payload nếu chứa email, address, access token hoặc payment details. Thường chỉ cần `eventId`, `eventType`, `schemaVersion`, partition/offset và safe error code. Fingerprint/hash payload cũng có thể rò thông tin khi đầu vào có miền giá trị nhỏ; xử lý như dữ liệu nhạy cảm theo policy.

### 14.4. Kafka producer failure phải được phân loại đúng

Nếu `kafkaTemplate.send(...).get(...)` fail, đó là transport/trigger failure, không phải lỗi consumer xử lý chậm. Capture exception class, sanitized topic name, correlation ID, Testcontainers broker readiness. Không poll business outcome như thể record chắc chắn đã gửi.

## 15. RabbitMQ: quan sát queue mà không lấy mất delivery

Một RabbitMQ snapshot có thể chứa:

~~~text
queue=it.orders.X9
messagesReady=0
messagesUnacked=1
consumers=1
deadLetterCount=0
lastHandlerError=DB_CONFLICT
~~~

`messagesReady=0` không đồng nghĩa business đã hoàn tất: record có thể đang unacked, dead-lettered hoặc route sai. `consumerCount=1` không chứng minh handler commit.

### 15.1. Đừng dùng basicGet trên queue của service

~~~java
GetResponse msg =
    channel.basicGet("orders-consumer-queue", false);
~~~

Đây là **hành vi tiêu thụ**. Dù không ACK, message đã được giao cho observer thay vì service listener; requeue cũng làm thay timing. Chụp bằng RabbitMQ management metrics/API read-only, DB business state hoặc app-owned completion probe.

### 15.2. Retry/DLT theo event ID

Nếu cần biết E bị đưa vào DLT, đọc retry/audit table hoặc management metrics có scope; không dùng destructive receive trên shared DLT. Nếu test sở hữu queue riêng và muốn consume sau khi worker hoàn tất, phải ghi rõ đó là **inspection test action**, không còn read-only snapshot thuần túy.

## 16. Redis: value, version, TTL và absence khác unavailable

Với cache key do test sở hữu:

~~~text
order-view:{tenantId}:{orderId}
~~~

Một probe có thể đọc:

~~~redis
TYPE order-view:{T}:{O}
GET order-view:{T}:{O}
PTTL order-view:{T}:{O}
~~~

`GET` chỉ phù hợp nếu key là string; nếu app dùng HASH/JSON/serializer riêng, probe dùng read operation tương ứng. Không in raw value chứa dữ liệu khách hàng; decode status/version an toàn.

| PTTL | Diễn giải |
| --- | --- |
| Số không âm | Milliseconds còn lại xấp xỉ |
| `-1` | Key tồn tại nhưng không có expiry |
| `-2` | Key không tồn tại |
| ERROR/UNAVAILABLE | Lệnh hoặc kết nối lỗi; không phải absent |

Key có thể expire giữa GET và PTTL, nên hai lần đọc không tạo một snapshot atomic. Nếu cần quan sát đồng thời trên cùng Redis server, dùng read-only Lua/script có kiểm tra hoặc protocol phù hợp; không tuyên bố pipeline tuần tự là transaction.

### 16.1. Không dùng KEYS * hoặc FLUSHDB

`KEYS *` quét toàn keyspace và có thể block/overload. `FLUSHDB` xóa dữ liệu, tuyệt đối không thuộc collector. Giữ exact owned key từ fixture. `SCAN` có giới hạn cũng không tạo snapshot keyspace nguyên tử và không nên làm mỗi lần poll.

### 16.2. DB đúng, Redis cũ

~~~text
Primary PostgreSQL: order=CONFIRMED version=3
Redis:             order=RESERVED version=2 ttl=15000ms
HTTP read API:     order=RESERVED version=2
~~~

Đây là evidence hỗ trợ giả thuyết projection/cache chậm, nhưng lỗi thực tế còn phụ thuộc SLA eventual consistency, read-your-writes hoặc monotonic reads. Nếu API đọc qua replica, cần hiểu routing/replication lag.

### 16.3. Cache serialization error khác key absent

Nếu GET có bytes nhưng decode thất bại, ghi `PRESENT_UNREADABLE`/`ERROR(DESERIALIZATION)`, serializer version và safe payload size. Không tự thử keys của tenant khác khi thiếu row, và không map deserialize error thành ABSENT.

## 17. HTTP provider simulator: attempts khác business effects

Một payment intent có thể bị gọi hai lần do client timeout nhưng chỉ thu tiền một lần:

~~~text
paymentIntent=P
httpRequestAttempts=2
successfulCharges=1
providerChargeReference=CR-1
firstAttempt=charge-committed-response-lost
secondAttempt=existing-charge-returned
~~~

Chụp một stateful simulator ledger theo `paymentIntentId`/idempotency key, không chỉ Mockito verify số requests. Nếu local PostgreSQL charge ledger ghi 1 nhưng simulator ghi 2, business invariant có thể đã bị phá.

### 17.1. Read-only inspection API

~~~java
public record PaymentEvidence(
    UUID intentId,
    int requestAttempts,
    int successfulCharges,
    String lastSafeOutcome
) {}

PaymentEvidence snapshot =
    paymentSimulator.snapshot(intentId);
~~~

`snapshot` là test-only API do dự án xây dựng, không phải method có sẵn của WireMock. Simulator cần atomic state read/copy nếu requests còn concurrent, tránh snapshot ledger/tổng counts không nhất quán nội bộ.

### 17.2. Không lấy message/request journal một cách phá hủy

`MockWebServer.takeRequest()` chờ và lấy phần tử khỏi recorded request queue; collector gọi nó có thể khiến một assertion khác mất item hoặc bị block. Thu bằng test-owned recorder không phá dữ liệu hoặc snapshot API có kiểm soát. WireMock request journal có thể filter theo correlation header nhưng phải tính size/retention và sanitizer.

### 17.3. Đừng gọi POST charge để “kiểm tra”

Collector chỉ đọc provider `GET status/by-intent` nếu contract cho phép hoặc đọc journal stub. Lặp `POST /charges` có thể tạo side effect mới. Timeout từ gateway không đủ chứng minh provider đã hay chưa charge: cần authoritative simulated provider ledger hoặc reconciliation semantics.

## 18. Object storage: job SUCCEEDED nhưng file có thật không?

Một job export trả `SUCCEEDED` với object key. Snapshot phải đối chiếu database và storage:

~~~text
jobId=J status=SUCCEEDED
resultKey=reports/T/J/result.csv
objectHEAD.exists=false
~~~

Nếu contract nói SUCCEEDED nghĩa là có file tải được, đây là evidence của inconsistency. Dùng MinIO Testcontainer, S3-compatible emulator hoặc local storage stub có state.

### 18.1. HEAD/bounded reads, không download toàn bộ

Probe chỉ nên dùng exact object key, đọc existence/size/content type/ETag/checksum được contract định nghĩa; nếu cần sample file, giới hạn byte range và redaction. Không list cả bucket hoặc tải file hàng GB vào CI logs. `ETag` không luôn là MD5 nội dung khi multipart/encryption, vì vậy chỉ dùng checksum khi provider/app có semantics rõ.

### 18.2. Object tồn tại chưa chứng minh business result đúng

Artifact CSV có thể tồn tại nhưng chứa dữ liệu tenant khác. Metadata snapshot giúp debug readiness; assertion business content/authorization vẫn cần riêng. HEAD object không thay kiểm download security.

### 18.3. Upload thành công nhưng DB mark failed

Khi upload đã xong nhưng DB chưa ghi result reference, snapshot thấy orphan/temporary object và job RUNNING. Có thể là trạng thái recovery hợp lệ nếu retry/reconciler xử lý được; không tự kết luận bug vĩnh viễn chỉ từ một thời điểm. Chụp attempt, result state và object key để tìm nguyên nhân.

## 19. Testcontainers: container running khác dependency ready

Khi một integration test dùng Testcontainers thất bại, ghi lại health/readiness của các resources **test sở hữu**, nhưng đừng suy luận từ `container.isRunning()` rằng business protocol đã sẵn sàng.

~~~text
postgres:
  containerRunning=true
  JDBC healthy=true
  Flyway migrationsApplied=true
kafka:
  containerRunning=true
  topicPresent=true
  listenerAssigned=false
redis:
  containerRunning=true
  ping=OK
paymentStub:
  endpointListening=true
  providerJournalEntries=2
~~~

Nếu Kafka process chạy nhưng listener chưa assigned, đó là lỗi readiness/ordering chứ không nhất thiết consumer business code sai. Chụp container lifecycle cùng app readiness giúp phân biệt.

### 19.1. Bounded logs

`container.getLogs()` có thể đọc log lớn và chứa secrets. Nên cấu hình test-owned bounded log collector/ring buffer từ lúc container start, chỉ giữ recent relevant safe lines. Nếu cần tail logs sau failure, giới hạn thời gian, bytes, lines và làm redaction. Không biến failure handler thành hành động tải hàng trăm MB Docker logs.

### 19.2. Không coi log “processed” là DB commit

Một consumer có thể log “processed E” trước commit, rồi transaction rollback. Snapshot DB ledger/row mới là bằng chứng committed outcome. Logs giúp tìm stack trace, thread name, retry, deserialization error, nhưng không thay oracle.

### 19.3. Credentials/endpoint alias

Không in JDBC URL có password/query parameters nhạy cảm; dùng `postgres-testcontainer` alias, database/schema sanitized và container image/version (nếu policy cho phép). Không sao chép keystore/secret files từ container. Diagnostic commands cần read-only và timeout; không cho helper thực thi arbitrary shell trên production-like infrastructure.

### 19.4. Context cache và stale ports

Nếu static JUnit `@Container` stop sau class nhưng Spring TestContext cache reuse ApplicationContext với clients trỏ cổng cũ, test sau có thể timeout connection refused. Snapshot nên ghi dependency endpoint alias, container running state, context identity và source error. Sửa container/context lifetime, không tăng timeout làm workaround.

## 20. Read API: đối chiếu HTTP response với database/projection

Một DB snapshot chỉ cho thấy source đúng, nhưng test có thể fail vì Spring MVC filter/cache/authorization response:

~~~text
GET /api/tenants/T/orders/O
expected: HTTP 200 CONFIRMED v3
actual:   HTTP 200 RESERVED v2
primaryDB: CONFIRMED v3
Redis:     RESERVED v2
~~~

Evidence HTTP hữu ích:

- Route template và sanitized path params.
- Status code, safe response fields `status/version/orderId`.
- Correlation/trace ID.
- Expected tenant/actor role ở dạng mô tả, không raw JWT.
- Cache/ETag/version headers nếu contract cần.
- Response exception class/error code nếu 4xx/5xx.
- Read source hint (primary/replica/cache) nếu system có instrumentation.

### 20.1. GET probe phải thật sự read-only

Một status GET có thể vô tình trigger refresh job hoặc retry payment. Nếu read endpoint có side effect, nhiều probes thay workload đang điều tra. Hãy chọn dedicated read-only diagnostic query, hoặc test riêng API contract/refresh side effect. Không dùng một HTTP POST làm “probe”.

### 20.2. 404 không đồng nghĩa database ABSENT

Nếu API đọc eventual projection, HTTP 404 có thể xảy ra trước materialization. Database primary có row, Redis thiếu key, API trả 404 là một snapshot có ý nghĩa; contract quyết định đúng/sai theo deadline. Nếu 403, không tự retry 30 giây như một eventual state nếu actor được kỳ vọng có quyền; chụp authorization context an toàn và fail fast.

### 20.3. Cross-tenant evidence là rủi ro bảo mật

Dù dùng test role có quyền DB toàn cục, collector chỉ query `tenantId` của fixture. Không dump database toàn bộ để “tìm order ID” khi test có thể là multi-tenant. Một thông báo lỗi đẹp nhưng chứa PII của tenant khác là sự cố dữ liệu.

## 21. Chụp trạng thái khi concurrency test thất bại

Giả sử hai HTTP requests cùng `tenantId + idempotencyKey` được thực thi đồng thời qua barrier. Kỳ vọng chỉ một committed order. Nếu thất bại:

~~~text
testRun=X9 tenant=T idempotencyKey=K
POST attempts=2 (barrier synchronized)
ordersByKey=2        // Vi phạm cardinality
orderIds=[O1,O2]
outboxEventsByKey=2
paymentSuccessfulCharges=1
~~~

Với lỗi concurrency, **count + bounded sample** thường giá trị hơn log số lần gọi method.

### 21.1. Chụp sau khi các actor đã settle

Nếu transaction B chưa commit, DB count=1 trong lúc A/B đang chạy không chứng minh invariant được bảo vệ. Test cần chờ cả futures/transactions complete hoặc ghi rõ `capturePhase=DURING_RACE`. Một snapshot lấy ở giữa có thể hữu ích để debug lock, nhưng không được diễn giải như final business outcome.

### 21.2. Dùng nguồn authoritative cho counter và ledger

No-oversell cần đối chiếu reserved counter và `SUM(quantity)` của ACTIVE reservations. Nếu cùng PostgreSQL, chụp trong cùng read-only transaction/snapshot. Nếu inventory ở service khác, ghi separate capture timestamps. Chỉ đọc counter=1 không phát hiện ledger có hai reservations nếu counter update thiếu.

### 21.3. Không chụp bằng SELECT FOR UPDATE

Một diagnostic probe `SELECT ... FOR UPDATE` có thể lock row và thay thứ tự execution của race, khiến lỗi biến mất hoặc thêm deadlock. Dùng MVCC read-only; khi cần checkpoint ổn định, điều khiển test-owned workers bằng latch/barrier rồi ghi `paused=true` trong metadata.

### 21.4. Committed state và uncommitted attempt khác nhau

Nếu concurrent request thứ hai insert rồi rollback vì unique constraint, cuối cùng DB count=1 nhưng logs có hai insert attempts. Đó có thể là behavior đúng. Snapshot nên phân biệt `attempt_count` và `committed_row_count`; đừng tuyên bố double-create chỉ vì repository method chạy hai lần.

## 22. Before/after snapshots: diff theo bất biến

Có thể chụp baseline sau fixture seed nhưng trước trigger và chụp lại sau outcome hoặc failure:

| Dữ kiện | Before | After | Ý nghĩa |
| --- | --- | --- | --- |
| Orders theo request K | 0 | 1 | Một committed order |
| Outbox events cho order O | 0 | 1 | Một durable intent đã tạo |
| Processed ledger E | 0 | 1 | Consumer ledger đã commit |
| Inventory ACTIVE qty cho O | 0 | 2 | Đã giữ 2 đơn vị |
| Provider successful charges P | 0 | 1 | Một charge nghiệp vụ |
| Projection version | ABSENT | 3 | Read model đã có v3 |

### 22.1. Baseline phải dùng cùng định nghĩa/scope

Nếu before count global orders và after count theo tenant, diff không có nghĩa. Mỗi field cần cùng nguồn, query semantics, filter, units. Chụp baseline **sau khi fixture đã commit** nếu muốn đo đúng tác động của trigger chứ không gộp fixture setup vào business effect.

### 22.2. Diff hai thời điểm không chứng minh “never bad”

Before charge=0, after charge=1 không loại trừ khả năng từng có hai charges rồi một charge bị refund/rollback trong hệ thống khác. Đối với no-double-charge cần provider immutable charge ledger hoặc audit history. Snapshot giúp so state, nhưng history/invariant requires evidence khác.

### 22.3. Loại nhiễu nhưng đừng xóa thông tin nhân quả

Timestamps, ephemeral member IDs và connection pool thread names thay đổi hợp lệ giữa runs. Với automated diff, chuẩn hóa thứ tự và lựa chọn fields có ý nghĩa; đồng thời giữ safe timestamps/trace IDs cho human troubleshooting. Không mặc định mọi `updated_at` khác nhau là regression.

## 23. Dựng timeline và phân biệt checkpoint

Một timeline đọc được khi CI fail:

~~~text
T+000ms POST accepted: 202 orderId=O
T+012ms primary DB: order PENDING v0, outbox E pending
T+095ms outbox relay: E marked dispatched
T+123ms Kafka producer ACK: partition=0 offset=24
T+290ms consumer ledger E: not yet committed
T+450ms provider stub: attempt 1 responded 503
T+800ms primary DB: order RESERVED v2
T+12s   Awaitility timeout: expected CONFIRMED, actual RESERVED
T+12.1s evidence snapshot: payment attempts=2, successfulCharges=0
~~~

Dấu `T+...` là monotonic elapsed từ test harness khi có thể; DB/broker timestamps có thể skew, không sắp xếp tất cả events dựa duy nhất trên local wall time từ nhiều machines.

### 23.1. Đặt tên checkpoint chính xác

- `HTTP_202` = API đã trả accepted theo contract.
- `ORDER_COMMITTED` = row được thấy từ transaction/read khác.
- `OUTBOX_DISPATCH_MARKED` = relay ghi trạng thái dispatch.
- `BROKER_ACK` = producer nhận acknowledgment.
- `CONSUMER_LEDGER_COMMITTED` = ledger write visible sau commit.
- `PAYMENT_PROVIDER_EFFECT` = charge thật trong simulator ledger.
- `PROJECTION_VISIBLE` = Redis/read API có state/version.

Một trạng thái chung `done=true` xóa mất sự khác biệt quan trọng giữa các ranh giới.

### 23.2. Correlation phải được tạo trước trigger

Nếu eventId chỉ được sinh lúc diagnostic capture, không thể liên kết message/outbox đã có. Tạo `requestId`, `orderId`, `eventId` từ workflow, lưu vào test scope và truyền trong headers/events/DB theo contract. Không đưa PII vào correlation ID.

### 23.3. Một sự kiện có thể xuất hiện hai lần trong logs

At-least-once delivery dẫn đến duplicate attempts. Timeline phải ghi event identity và attempt/generation, phân biệt một business event replay với hai events khác nhau. Không kết luận double-effect chỉ từ việc thấy cùng eventId hai lần trong consumer logs.

## 24. Bố cục artifact diagnostics trong CI

Nên có hai dạng output từ cùng DTO sanitized:

1. **Summary ngắn trong JUnit failure:** condition, expected, last observed, source errors, correlation IDs, diagnostic hint.
2. **Structured artifact** khi CI/reporting framework hỗ trợ: JSON/text snapshot, sample bounded SQL rows, sanitized timeline, logs gần nhất.

Một envelope minh họa:

~~~json
{
  "schemaVersion": 1,
  "testName": "OrderConfirmationIT",
  "runId": "it-X9",
  "outcome": "TIMEOUT",
  "expected": {"orderStatus": "CONFIRMED"},
  "observed": {"orderStatus": "RESERVED", "orderVersion": 2},
  "sourceErrors": [{"source": "redis", "code": "READ_TIMEOUT"}],
  "capture": {"partial": true, "truncated": false},
  "diagnosticHint": "Check payment retry journal"
}
~~~

Đây chỉ là mẫu dữ liệu trong bài Markdown; worker không tạo file artifact riêng. Trong test runtime thực, CI artifact directory cần đường dẫn test-owned/safe, retention policy và quyền truy cập theo tổ chức.

### 24.1. File name và testRunId an toàn

Artifact filename có thể dùng sanitized test class/method + unique run ID, tránh user input/path traversal:

~~~text
evidence/OrderConfirmationIT-confirmed-it-X9.json
evidence/OrderConfirmationIT-confirmed-it-X9.txt
~~~

Không dùng raw email, OAuth token hay arbitrary request parameter trong file path. Khi parallel tests chạy, tên khác nhau tránh overwrite nhau.

### 24.2. Giới hạn bytes và rows

Một policy ví dụ:

~~~text
Per source timeout = 750ms
Total diagnostic collection = 3s
Max rows per SQL probe = 25
Max safe text per source = 4KiB
Max artifact total = 128KiB
Always emit truncated=true when cap applies
~~~

Giá trị minh họa; chọn theo CI resources và khả năng quan sát thực. Không cắt một JSON string giữa UTF-8 bytes làm artifact invalid: truncation phải xảy ra ở object/field level rồi serialize JSON hợp lệ.

### 24.3. Reports cũng có thể thất bại

Nếu CI artifact upload/attachment fail, giữ textual summary + original assertion. Không đánh dấu bài test đã pass chỉ vì reporter lỗi; nếu evidence retention là requirement compliance, ghi issue riêng nhưng không thay đổi business outcome đã quan sát.

## 25. Bảo mật: evidence artifact là dữ liệu cần quản lý

CI logs và attachments có thể được xem bởi nhiều người, tồn tại lâu hơn database Testcontainers và được tải về máy cá nhân. Một collector thu được quá nhiều dữ liệu có thể tạo **rủi ro bảo mật lớn hơn giá trị chẩn đoán**.

### 25.1. Threat model cơ bản

| Nguồn | Dữ liệu nhạy cảm tiềm ẩn | Chính sách an toàn |
| --- | --- | --- |
| PostgreSQL orders | Email, địa chỉ, payment data | Allowlist columns, filter tenant |
| Outbox payload | Token, phone, business objects | Chỉ event metadata; không raw payload |
| HTTP headers | Authorization, cookies, API keys | Redact toàn bộ secret headers |
| Kafka records | PII trong message body | Event ID/type/version, offset |
| Redis | Session token, cached identity | Exact business key, safe DTO |
| HTTP stub journal | Full request body/credentials | Sanitized attempt counts, status codes |
| Object storage | Nội dung CSV/PDF khách hàng | HEAD/metadata, bounded safe sample |
| Testcontainers logs | DB URLs/passwords | Redacted bounded tail |
| Exception message | SQL literals/raw body | Safe code/class, controlled stack detail |
| Artifact file path | Email/raw user input | Test-generated IDs, normalized filename |

Ngay cả test chỉ dùng synthetic data cũng nên áp chính sách redaction, vì một ngày nào đó staging fixture có thể chứa dữ liệu nhạy cảm hoặc một integration test bị cấu hình sai trỏ endpoint ngoài scope.

### 25.2. Field allowlist tốt hơn blacklist

Blacklist `password`/`token` không bắt được mọi biến thể như `secretKey`, `authorization`, `clientSecret`, `set-cookie` hay giá trị nhạy cảm nằm trong `payload`. Hãy liệt kê **chính xác fields được phép chụp**: status, state, version, attempt count, error code, safe UUID, timestamp, boolean. Với full request/response body, mặc định không thu.

### 25.3. Không dùng hash làm lớp bảo mật duy nhất

Một hash của email hoặc SKU có miền nhỏ có thể bị đoán bằng dictionary attack. Nếu cần correlation mà không muốn lộ IDs thật, có thể dùng per-run random alias hoặc HMAC với key quản lý đúng; không in key vào artifact. Test-generated UUID không chứa PII thường đơn giản hơn nhiều.

### 25.4. Multi-tenant boundary áp dụng cả cho diagnostic role

Có thể test datasource dùng superuser để seed fixtures, nhưng collector nên dùng role read-only/scope rõ khi khả thi. Không cho `SELECT * FROM orders` trên toàn database chỉ vì test fixture “mặc định là local”. Nếu query business row cần tenant, bắt buộc nhận `tenantId` và sử dụng prepared statement; không tự bỏ filter khi query trả 0 rows.

### 25.5. Retention và quyền xem artifacts

Thiết lập thời hạn giữ diagnostics theo pipeline policy, tránh lưu lâu hơn cần thiết. Không tự upload logs/artifacts lên dịch vụ công khai; dùng CI attachments có kiểm soát, redaction trước serialization và hạn chế quyền tải. Tắt artifact capture trên test chạy ngoài môi trường cô lập nếu không có guarantee dữ liệu đã sanitize.

## 26. Collector chịu lỗi: time budget, fallback và không tạo deadlock mới

Evidence collector có thể chạy chính lúc hạ tầng bị thiếu tài nguyên. Do đó nó phải có **failure budget** riêng, nhỏ hơn deadline tổng CI.

~~~text
Business assertion timeout = 12s
PostgreSQL read timeout    = 800ms
Redis read timeout         = 500ms
Provider journal read      = 400ms
Kafka AdminClient timeout  = 700ms
Total collector budget     = 3s
JUnit/CI outer budget      = test + capture + cleanup headroom
~~~

Các con số chỉ minh họa. Nếu per-source timeouts cộng lại vượt budget, collector phải skip một số probes hoặc chạy bounded concurrency có kiểm soát, không tiếp tục tuần tự vô hạn.

### 26.1. Lỗi nguồn phụ không che lỗi test

Nếu `captureRedis()` ném connection timeout, output nên là:

~~~text
orderAssertion=FAILED(expected=CONFIRMED,last=RESERVED)
postgres=OK(...)
redis=UNAVAILABLE(READ_TIMEOUT)
payment=OK(...)
evidencePartial=true
~~~

Đừng biến lỗi chính thành `RedisConnectionFailureException` rồi đánh mất last order state. Catch exception hẹp hoặc best-effort per-source, giữ root cause và ghi status của nguồn lỗi.

### 26.2. Không thử vô hạn khi pool đã cạn

Nếu Hikari connection pool exhausted, evidence JDBC dùng cùng datasource có thể đợi một connection và tự góp phần làm test treo. Nên có connection acquisition timeout hữu hạn, giới hạn diagnostic concurrency và fallback sang existing safe pool metrics. Không tạo nhiều threads không giới hạn để “chạy song song cho nhanh”.

### 26.3. Reporter không nên là một background job không được await

Nếu failure hook khởi động một thread capture rồi test method/CI process kết thúc, artifact có thể mất hoặc ghi dở. Reporter cần hoàn tất trong bounded budget **trước cleanup**, hoặc phải có lifecycle/attachment rõ ràng; không dùng fire-and-forget diagnostics.

### 26.4. Capture trễ vẫn phải gắn nhãn

Nếu PostgreSQL query mất 600 ms và Redis query 900 ms, một số trạng thái có thể thay đổi. Report start/end UTC và per-source observation time; nếu collector pause worker, ghi `captureMode=QUIESCED`. Không gán timestamp của failure cho mọi rows được đọc muộn hơn.

### 26.5. Mọi fallback đều có trạng thái

Nếu provider stub không có snapshot API, báo `NOT_CAPTURED(unsupported)`. Nếu object storage HEAD 403, báo `ERROR(FORBIDDEN)`, không `ABSENT`. Nếu evidence bị truncation, đặt flag và lượng dữ liệu bị bỏ nếu biết. Một collector trung thực tốt hơn collector luôn in ra dữ liệu trông hợp lệ.

## 27. Mẫu tích hợp JUnit 5: tách business failure và evidence capture

Một hướng triển khai đơn giản, không cần extension tùy biến:

~~~java
@Test
void orderMustBeConfirmed() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();
    UUID orderId = commandApi.submit(tenantId, requestId, eventId);

    Throwable primary = null;

    try {
        await("order " + orderId + " confirmed")
            .atMost(Duration.ofSeconds(12))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                OrderDbSnapshot state = evidenceDao.order(
                    tenantId, orderId).orElse(null);

                assertThat(state).isNotNull();
                assertThat(state.status()).isEqualTo("CONFIRMED");
            });
    } catch (AssertionError | ConditionTimeoutException failure) {
        primary = failure;
        throw failure;
    } finally {
        if (primary != null) {
            try {
                EvidenceSnapshot e = collector.captureBestEffort(
                    tenantId, orderId, eventId);
                primary.addSuppressed(
                    new EvidenceNoteException(e.safeSummary()));
            } catch (Exception diagError) {
                primary.addSuppressed(
                    new EvidenceNoteException(
                        "Evidence unavailable: " +
                        diagError.getClass().getSimpleName()));
            }
        }

        stopOwnedWorkers();
        cleanupOwnedFixtures(tenantId, orderId);
    }
}
~~~

**Đây là skeleton, không phải production-ready test class**. Đoạn bắt bao gồm cả `AssertionError` và `ConditionTimeoutException` thường gặp; các lỗi khác như HTTP/DB runtime exception trước hoặc ngoài Awaitility có thể cần wrapper/capture path bổ sung. Không bắt/nuốt fatal JVM errors một cách tùy tiện. `stopOwnedWorkers` hoặc `cleanupOwnedFixtures` cũng có thể ném exception và che lỗi gốc, nên helper thực cần bắt riêng từng cleanup failure và attach suppressed vào `primary` (hoặc ném cleanup exception nếu test chưa có lỗi chính).

### 27.1. Một wrapper tốt hơn phải bảo vệ cause và teardown

Đặt hai nghĩa vụ vào hai lớp:

- **Observation wrapper:** chạy business assertion, khi fail thì capture trước cleanup và giữ cause.
- **Resource owner:** stop/quiesce owned listeners/producers, chờ completion, cleanup exact IDs trong finally, ghi cleanup error riêng.

Thứ tự giữa capture và stop tùy mục tiêu: nếu muốn snapshot failure-state “live”, capture trước stop; nếu muốn quiescent snapshot, pause/stop test-owned actors rồi capture và ghi rõ. Không ngắt shared resources.

### 27.2. Khi nào dùng TestWatcher/AfterTestExecutionCallback

JUnit 5 extensions có thể tự động hóa capture, nhưng thứ tự callback với `@AfterEach` và extension-specific lifecycle phải được kiểm đúng. `TestWatcher` không phải lựa chọn an toàn nếu dữ liệu đã bị cleanup trước thời điểm watcher được gọi. `AfterTestExecutionCallback` hoặc explicit catch gần assertion có thể thu trước teardown; vẫn cần biết test đã tạo IDs nào và context đã ready chưa.

### 27.3. Thất bại trước khi có orderId

Nếu `commandApi.submit` fail trước khi trả `orderId`, không thể capture order by missing ID. Phải giữ `tenantId/requestId` cùng HTTP response/error; collector có thể query order theo idempotency key nếu DB có schema cho phép, hoặc ghi `orderId=UNKNOWN`. Không tự lấy một order ngẫu nhiên từ database rồi gọi là record của test.

### 27.4. Dùng test-owned evidence scope

~~~java
public record EvidenceScope(
    String testRunId,
    UUID tenantId,
    UUID requestId,
    UUID orderId,
    UUID eventId,
    String topic,
    String consumerGroup
) {}
~~~

Đây là tập các IDs đã biết, không phải object cấp quyền tự động. Collector phải validate scope không null khi probe yêu cầu exact key; nếu thiếu ID, skip probe hoặc query bằng một alternate key an toàn theo policy. Không dùng `WHERE 1=1` fallback.

## 28. Chẩn đoán theo triệu chứng: chọn probe tiếp theo

| Triệu chứng | Snapshot tối thiểu | Phép phân biệt tiếp theo |
| --- | --- | --- |
| 202 nhưng order row vắng | HTTP + DB query theo request key | Commit failure hay wrong tenant? |
| Order PENDING, outbox pending | DB order/outbox | Relay chưa chạy hay claim lỗi? |
| Outbox dispatched, order PENDING | Outbox + consumer ledger | Broker/assignment/deserialization/rollback? |
| Kafka ACK, ledger vắng | Kafka topic/group + DB | Consumer chưa assigned hay business rollback? |
| Ledger có, status sai | Ledger + DB transaction/state | Effect write không atomic hay invalid transition? |
| Payment attempts > 1 | Provider ledger | One charge hay double-charge? |
| Order CONFIRMED, Redis RESERVED | DB + Redis + HTTP | Projection lag hay cache invalidation bug? |
| Job SUCCEEDED, HEAD 404 | DB job + storage | Status marked before upload? |
| Hai orders cùng key | DB count/sample + HTTP attempts | UNIQUE constraint thiếu hay scope sai? |
| Inventory reserved vượt capacity | Stock counter + active ledger | Concurrent guarded UPDATE thiếu? |
| API 403 nhưng DB đúng | HTTP safe auth metadata | Actor/tenant/role/routing sai? |
| PG query timeout | DB metrics + safe activity | Pool starvation hay row lock? |
| Test chỉ fail khi chạy suite | Context/container health + IDs | Shared state/cleanup late write? |
| Cleanup fail | Owned resource inventory | Worker vẫn ghi sau teardown? |

### 28.1. Không tự suy diễn status từ một nguồn

Một outbox row `dispatched_at` khác null không chứng minh payment đã xử lý. Rabbit queue ready=0 không chứng minh consumer commit. Redis cache miss không chứng minh order chưa tồn tại. Provider HTTP 503 không chứng minh đã hoặc chưa charge. Mỗi lần nhảy từ observation tới diagnosis cần có contract hoặc bằng chứng bổ sung.

### 28.2. Thời điểm quan sát ảnh hưởng diễn giải

Nếu payment simulator journal cho thấy charge thành công sau khi Awaitility timeout, test vẫn timeout theo deadline; evidence cho biết effect đến muộn. Nếu app có business SLO nghiêm, đó có thể là liveness regression; nếu deadline test quá thấp, cần đo phân phối latency và sửa policy. Không đảo fail thành pass dựa trên snapshot muộn.

### 28.3. Khi nào dừng điều tra thêm?

Nếu ngay từ đầu API trả 401 do test principal sai, không cần Kafka/AdminClient/Redis snapshot. Nếu PostgreSQL migrations fail, report SQLSTATE/migration logs phù hợp, không chạy 20 business queries. Nếu order đã ở terminal FAILED với error code rõ, chụp order/attempt/provider theo domain, dừng sớm. Evidence strategy phải có **nhánh và giới hạn**, không phải checklist probe tất cả mọi lúc.

## 29. Phản mẫu thường gặp khi chụp evidence

| Phản mẫu | Vì sao gây hại | Thiết kế tốt hơn |
| --- | --- | --- |
| Chỉ in “expected X, got Y” | Không biết workflow dừng ở đâu | Last state + checkpoint + correlation |
| Dump toàn database `SELECT *` | Tốn tài nguyên, có thể lộ PII | Allowlist và exact keys |
| Query không có tenantId | Có thể lộ dữ liệu tenant khác | Tenant-scoped SQL |
| Bắt mọi exception rồi trả ABSENT | Lỗi network/schema bị gọi là row missing | PRESENT/ABSENT/ERROR/UNAVAILABLE |
| Chụp sau `@AfterEach` cleanup | Đã mất hiện trường | Capture trước cleanup |
| Poll hàng chục nguồn mỗi 100 ms | Collector tự làm CI chậm | Lightweight last state, detailed capture on failure |
| Dùng một transaction JPA cũ | Thấy stale/dirty entity | Independent committed-state observer |
| So order DB với Redis như một transaction | Không có distributed atomic snapshot | Per-source timestamps và caveat |
| Không ORDER BY sample rows | Diff nhiễu, khó so sánh | Stable ordering, LIMIT và truncated flag |
| `container.isRunning()` = ready | Broker topic/listener có thể chưa sẵn | Readiness checkpoint riêng |
| `Kafka producer ACK` = completed | Consumer chưa chắc COMMIT | Business ledger/DB outcome |
| `outbox.dispatched_at` = processed | Relay marker không bảo đảm handler effect | Event processing evidence |
| Kafka observer cùng group | Tranh partition với listener | DB probe hoặc group riêng |
| RabbitMQ `basicGet` để chụp | Cướp delivery khỏi worker | Management metrics/read-only probe |
| Redis `FLUSHDB` trong collector | Phá dữ liệu và timing | Không có write commands |
| Redis `PTTL=-2` = connection error | Nhầm key absent với unavailable | Phân biệt command result/error |
| HTTP `POST` để kiểm provider | Tạo business effect mới | GET status/stub snapshot |
| Đếm HTTP requests làm charge count | Retry hợp lệ có thể gọi nhiều lần | Stateful successful-charge ledger |
| Chỉ query local payment DB | Remote đã charge nhưng local write fail | Provider-owned journal |
| Job SUCCEEDED mà không HEAD artifact | File có thể thiếu | Storage metadata + DB |
| Log raw request/response | Token/PII rò vào CI | Safe DTO + redaction |
| Hash mọi dữ liệu rồi gọi vô danh | Hash miền nhỏ có thể bị đoán | Safe aliases/HMAC có quản trị |
| Chụp Kafka full payload | Nhạy cảm, artifact phình to | Event metadata/schema/length |
| Kết luận từ một snapshot | Không có full history/causal proof | Timeline + ledger + tests kiểm invariant |
| Collector timeout 60 giây | Che lỗi chính, kéo dài CI | Per-source và total budget |
| Probe SQL `FOR UPDATE` | Lock làm thay đổi concurrency | MVCC read-only |
| Lỗi collector thay lỗi test | Mất assertion root cause | Suppressed evidence error |
| Cleanup exception thay business failure | Khó biết điều gì fail trước | Attach cleanup failure, giữ root |
| Evidence đến sau deadline rồi đảo PASS | Làm mất semantics deadline | Giữ fail, ghi late observation |
| Artifact filename dùng user input | Path traversal/PII | Sanitized run IDs |
| Chạy lại test tới khi xanh | Không giải thích flakiness | Preserve first-failure evidence |

### 29.1. Kiểm tra một collector có thật sự thụ động không

Một phép chụp tốt không khiến:

- Outbox `attempt_count` tăng vì collector gọi retry endpoint.
- Kafka group rebalance vì collector nhập group handler.
- Rabbit delivery bị consumer phụ lấy mất.
- Redis keys bị xóa/expire vì probe có side effects.
- Job `RUNNING` chuyển sang `SUCCEEDED` do status GET thực thi work.
- Inventory reserved count thay đổi khi đọc.
- Logs/metrics bị mất khỏi original listener do destructively draining journal.

Có thể viết integration test riêng cho chính collector: ghi trạng thái các counters quan trọng trước probe, chạy capture và assert không có business changes sau probe.

## 30. Bài tập thực hành

### Bài 1 — Timeout “PENDING” không có nguyên nhân

Một test `OrderConfirmationIT` timeout, chỉ báo last status PENDING.

**Yêu cầu:** chọn bốn nguồn/chỉ số tối thiểu cho bằng chứng, có thứ tự.

**Gợi ý:** primary order row, outbox E, processed_events E, payment stub/consumer error; Kafka group metadata nếu cần.

### Bài 2 — SELECT * bị lộ dữ liệu

Collector dump `orders` gồm email, address và payment metadata vào public CI logs.

**Yêu cầu:** thiết kế query/DTO allowlist và retention policy.

**Gợi ý:** exact tenant/order, status/version/timestamps/error codes; không xuất raw PII hoặc JWT.

### Bài 3 — 0 rows hay datasource down?

`jdbc.queryForObject` ném exception, collector catch tất cả và in `order absent`.

**Yêu cầu:** phân biệt các trạng thái evidence.

**Gợi ý:** ABSENT (query thành công), ERROR(sqlstate), UNAVAILABLE(connection); giữ original failure.

### Bài 4 — Snapshot hai bảng bị lệch

Query order version 3; trong lúc chụp worker commit version 4; query outbox cho version 4.

**Yêu cầu:** chụp nhất quán trong PostgreSQL.

**Gợi ý:** bounded transaction `REPEATABLE READ READ ONLY` với exact keys; vẫn không bao Kafka/Redis.

### Bài 5 — JPA entity stale

Worker đã commit CONFIRMED nhưng collector lặp `findById` trên persistence context cũ và thấy PENDING.

**Yêu cầu:** sửa observer.

**Gợi ý:** new transaction/clear/refresh hoặc JdbcTemplate independent.

### Bài 6 — Kafka ACK rồi mất event

Producer future thành công, consumer group chưa assigned khi record gửi; ledger trống.

**Yêu cầu:** xác định evidence và bug setup.

**Gợi ý:** topic/group assignment, offsets, readiness; không dùng consumer observer cùng group.

### Bài 7 — Rabbit queue ready=0

Test kết luận consumer đã commit vì `messagesReady=0`, nhưng row business chưa đổi.

**Yêu cầu:** bổ sung probe.

**Gợi ý:** unacked/DLT, processed ledger, DB transaction outcome; không basicGet.

### Bài 8 — Redis absent nhưng DB còn row

`PTTL=-2`, primary DB version 3, read API trả 404.

**Yêu cầu:** phân biệt cache miss hợp lệ, projection lag và lỗi routing.

**Gợi ý:** contract eventual visibility, API identity/tenant, Redis serializer/key namespace.

### Bài 9 — Payment request count gấp đôi

HTTP stub nhận 2 requests sau timeout, nhưng ledger successfulCharges=1.

**Yêu cầu:** báo cáo đúng bất biến.

**Gợi ý:** distinguish request attempts vs committed charges; dùng idempotency key.

### Bài 10 — Job SUCCEEDED, storage HEAD 404

Worker đã ghi DB SUCCEEDED trước object upload.

**Yêu cầu:** thiết kế evidence chẩn đoán và sửa protocol.

**Gợi ý:** job/result reference/status + object HEAD, upload durable trước terminal commit.

### Bài 11 — Duplicate orders khi concurrency

Hai threads dùng cùng request key, test thất bại.

**Yêu cầu:** snapshot cardinality và trạng thái theo mốc nào?

**Gợi ý:** đợi cả futures settle, query count theo requestId + sample order IDs + outbox effects.

### Bài 12 — Snapshot chụp quá muộn

`@AfterEach` dọn PostgreSQL rồi `TestWatcher` mới chạy.

**Yêu cầu:** chọn lifecycle/extension hook đúng.

**Gợi ý:** capture trong catch sát assertion hoặc callback trước cleanup; test/JUnit ordering.

### Bài 13 — Collector treo khi DB chết

Business timeout 12 giây, evidence JDBC chờ connection 30 giây và làm CI kẹt.

**Yêu cầu:** thiết kế budget/fallback.

**Gợi ý:** per-call timeout, total collector deadline, partial snapshot, keep root cause.

### Bài 14 — Diff trước/sau sai scope

Baseline đếm toàn bộ database; after đếm orders của tenant T.

**Yêu cầu:** sửa diff semantics.

**Gợi ý:** cùng source/filter/key, baseline sau fixture setup, stable ordering.

### Bài 15 — Snapshot sau deadline thấy success

Awaitility timeout ở giây 12; collector đọc CONFIRMED ở giây 12.4.

**Yêu cầu:** test được đổi PASS không?

**Gợi ý:** không; giữ timeout result, ghi evidence late success và phân tích SLA/CI load.

### Bài 16 — Chụp lỗi authorization

API trả 403, nhưng internal DB query bằng superuser tìm thấy order thuộc tenant khác.

**Yêu cầu:** nêu ranh giới bảo mật và điều có thể kết luận.

**Gợi ý:** user role/tenant scope, no forbidden side effect; không tiết lộ data của tenant khác trong evidence.

### Bài 17 — Lock snapshot của PostgreSQL

Một worker đứng chờ transaction lâu, collector query `pg_stat_activity`.

**Yêu cầu:** tránh tiết lộ SQL text và phân biệt lock bình thường với deadlock.

**Gợi ý:** wait event/transaction duration/errors, restricted permissions, bounded sampling.

### Bài 18 — Bài test chỉ có logs, không có committed evidence

Consumer log “handled event E” nhưng DB rollback.

**Yêu cầu:** oracle nào mới đủ?

**Gợi ý:** processed ledger + business state visible qua committed transaction, failure logs chỉ là phụ trợ.

### Bài 19 — Collector gây thêm failure

Đang debug Kafka consumer, collector tạo KafkaConsumer với cùng group, gây rebalance và business timeout.

**Yêu cầu:** thiết kế read-only broker probe.

**Gợi ý:** AdminClient, observer group riêng hoặc DB ledger.

### Bài 20 — Thiết kế artifact cho CI

Một pipeline có 200 parallel integration tests, mỗi test có thể chụp 100 KB khi fail.

**Yêu cầu:** đặt tên files, retention, max bytes/rows, redaction và collision policy.

**Gợi ý:** sanitized testName/runId, per-source caps, truncated metadata, test-owned artifact dir.

## 31. Checklist review evidence capture

- [ ] Đã nêu assertion/invariant và nguồn authoritative cần chụp.
- [ ] Có exact testRunId, tenantId, requestId, orderId/jobId/eventId.
- [ ] Phân biệt trigger/commit, producer ACK, consumer processing và read projection.
- [ ] Capture trước cleanup và không để `TestWatcher` mất fixture.
- [ ] Last observation trong Awaitility là immutable safe DTO.
- [ ] Terminal failure có thể fail fast và chụp trước timeout.
- [ ] Collector không tạo thêm business command/retry.
- [ ] SQL chỉ SELECT scoped theo exact key, dùng bind params.
- [ ] Không `SELECT *` trên bảng có PII/secret fields.
- [ ] Nếu chụp nhiều bảng cùng DB, isolation/snapshot semantics rõ.
- [ ] Collector dùng committed-state observer, không giữ transaction test cũ.
- [ ] Read-only mode/role được xác minh, không chỉ tin tên annotation.
- [ ] Query timeout, row LIMIT, byte cap và total budget hữu hạn.
- [ ] Stable `ORDER BY` cho bounded samples; truncated được ghi.
- [ ] ABSENT khác ERROR/UNAVAILABLE/NOT_CAPTURED.
- [ ] Source, capture time window, environment alias và schema version được ghi.
- [ ] Cross-source snapshot không được quảng cáo là atomic.
- [ ] Kafka diagnostics không tạo consumer cùng group handler.
- [ ] Kafka ACK/offset/lag không bị gọi là business commit.
- [ ] RabbitMQ diagnostics không `basicGet` message từ service queue.
- [ ] Redis dùng exact key, TYPE/GET/PTTL theo serializer, không KEYS*/FLUSHDB.
- [ ] Cache data được decode/sanitize; PTTL -2 khác connection error.
- [ ] Payment stateful journal đếm successful effects riêng HTTP attempts.
- [ ] Object storage HEAD/checksum metadata thay vì tải nguyên artifact.
- [ ] Testcontainers logs bounded/redacted, running khác readiness.
- [ ] HTTP evidence giữ status/version/safe headers, không raw JWT.
- [ ] Concurrency evidence được gắn phase DURING_RACE hay AFTER_SETTLED.
- [ ] Before/after diff cùng business key/filter/source semantics.
- [ ] Safety history cần ledger/audit, không chỉ hai snapshots.
- [ ] Root assertion/timeout cause được giữ nếu collector fail.
- [ ] Diagnostics unavailable có trạng thái rõ, không suy diễn dữ liệu.
- [ ] Cleanup errors không che primary failure.
- [ ] Logs/attachments không chứa token, PII, signed URLs hoặc raw payload.
- [ ] Files có testRunId riêng, policy retention và quyền truy cập.
- [ ] CI không phải chạy các expensive probes trên mọi happy-path poll.
- [ ] Test fixture/correlation IDs riêng để không đọc nhầm parallel tests.
- [ ] Không sửa dữ liệu khác ngoài owned resource; snapshot test-owned thôi.
- [ ] Bài kiểm thử và reporter có test riêng xác minh “read-only”.
- [ ] Chỉ kết luận điều snapshot thật sự chứng minh, không bịa nguyên nhân.

## 32. Tổng kết

**Một bản chụp trạng thái phục vụ chẩn đoán tốt không cần nhiều dữ liệu; nó cần đúng dữ liệu, đúng scope, đúng thời điểm và đúng semantics.** Khi một integration test fail, hãy tách rõ assertion muốn chứng minh gì, nguồn dữ liệu nào có thẩm quyền, điều gì đã commit, sự kiện nào mới chỉ được ACK, tài nguyên nào unavailable và collector đã chụp trong cửa sổ thời gian nào.

Với PostgreSQL, ưu tiên query read-only theo business IDs, immutable DTO, transaction/snapshot ngắn và mốc committed state. Với Kafka/RabbitMQ, thu metadata không cạnh tranh consumer; với Redis, phân biệt absent/stale/unavailable; với payment simulator, nhìn business effects thay vì request counts; với object storage, kiểm artifact thật trước khi kết luận job SUCCEEDED. Gắn tất cả bằng correlation IDs và một timeline có giới hạn.

Trong JUnit, Spring TestContext, Awaitility và Testcontainers, bộ thu bằng chứng phải **best-effort nhưng trung thực**: fail thì chụp trước cleanup, dữ liệu thiếu phải nói thiếu, collector hỏng không được che lỗi gốc, thông tin nhạy cảm được bảo vệ và artifacts không làm CI quá tải.

Khi thực hiện được các nguyên tắc ấy, test failure không chỉ là một dòng đỏ: nó trở thành **tập bằng chứng có thể đối chiếu để tìm đúng transaction, worker, message hoặc tài nguyên cần điều tra**, mà không làm thay đổi hành vi của hệ thống đang được kiểm thử.

