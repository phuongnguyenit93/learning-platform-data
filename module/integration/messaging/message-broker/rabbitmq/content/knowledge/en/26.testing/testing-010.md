# Kiểm thử xử lý trùng với inbox, outbox và cơ sở dữ liệu thật

Trong hệ thống RabbitMQ, một message có thể đến consumer **nhiều hơn một lần** dù producer chỉ chủ định gửi một lần. Ví dụ, `billing-service` đã ghi nhận thanh toán vào PostgreSQL, nhưng connection đứt trước khi RabbitMQ nhận `basic.ack`. Broker sẽ có thể giao lại cùng message; nếu consumer chỉ chạy câu lệnh `UPDATE balance = balance + amount` thì tài khoản bị cộng tiền hai lần.

Một hướng giải quyết là **transactional inbox**: lưu `eventId` đã xử lý trong **cùng giao dịch cơ sở dữ liệu** với thay đổi nghiệp vụ. Nếu nghiệp vụ còn cần phát ra sự kiện mới, bổ sung **transactional outbox**: lưu sự kiện cần phát trong cùng giao dịch ấy, rồi một relay gửi đến RabbitMQ. Tuy nhiên outbox **không loại bỏ hoàn toàn duplicate**: relay có thể publish thành công nhưng chết trước khi đánh dấu bản ghi đã publish.

Bài này thuộc chương **Kiểm thử** của module RabbitMQ. Mục tiêu không chỉ là học hai pattern mà là **chứng minh bằng kiểm thử trên PostgreSQL thật và RabbitMQ thật** rằng duplicate, concurrency, rollback và các cửa sổ crash được xử lý đúng. Ví dụ dùng Java 17+, Spring JDBC/TransactionTemplate, JUnit 5, Testcontainers và RabbitMQ Java Client AMQP 0-9-1. Những API Spring Boot khác phiên bản có thể khác import nhưng nguyên tắc transaction và xác nhận delivery không đổi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `messageId`/`eventId`, broker redelivery và một thao tác nghiệp vụ cần idempotent.
- Thiết kế bảng **inbox** với unique constraint theo `consumer_name` và `event_id`.
- Đặt **đánh dấu đã xử lý + thay đổi nghiệp vụ + tạo outbox event** trong **một transaction PostgreSQL**.
- Giải thích vì sao commit database và ack RabbitMQ **không phải một transaction phân tán tự động**.
- Viết test duplicate tuần tự, duplicate đồng thời, rollback và consumer crash giữa commit và ack.
- Chứng minh relay outbox **at-least-once**, gồm crash sau publish nhưng trước khi cập nhật `published_at`.
- Viết integration test với `PostgreSQLContainer`, `RabbitMQContainer`, manual ack và assertion trên dữ liệu thật.
- Chọn metrics, health checks và chiến lược giữ/xóa inbox/outbox an toàn.

## 2. Ba nguồn tạo ra duplicate cần mô phỏng

```mermaid
flowchart LR
    P["Producer"] -->|"publish eventId=E1"| MQ[("RabbitMQ queue")]
    MQ -->|"delivery #1"| C["Consumer"]
    C -->|"DB transaction COMMIT"| DB[("PostgreSQL")]
    C -. "connection mất trước ACK" .-> MQ
    MQ -->|"redelivery #2<br/>vẫn eventId=E1"| C
    DB --> IN["Inbox unique key<br/>consumer_name + E1"]
    IN -->|"đã xử lý"| NO["Không thực hiện lại<br/>business side effect"]
```

| Nguồn trùng | Tình huống thực tế | Điều test phải phát hiện |
| --- | --- | --- |
| **Broker redelivery** | Consumer commit DB rồi mất mạng trước khi ack; hoặc consumer crash với delivery chưa ack | Hai lần gọi handler với cùng `eventId` chỉ tạo một cập nhật nghiệp vụ |
| **Producer retry** | Publisher không nhận confirm dù broker đã lưu message và phát lại cùng event | Hai physical message có cùng logical ID không tạo hai tác động |
| **Outbox relay retry** | Relay publish rồi crash trước khi cập nhật `published_at` | Consumer phía sau vẫn xử lý idempotent nếu nhận hai bản cùng outbox event ID |

**At-least-once** là cách giao delivery phổ biến khi dùng message persistence, publisher confirms và consumer acknowledgements: mất kết nối có thể dẫn đến gửi lại. Thậm chí một producer không retry, consumer vẫn có thể thấy duplicate do redelivery.

**Idempotency key phải ổn định** khi gửi lại cùng một sự kiện. Đừng tạo UUID mới ở từng lần retry. Thông thường dùng một `eventId` trong body và sao chép nó vào `MessageProperties.messageId` để dễ truy vết. Trường `redelivered` của RabbitMQ không đủ để xác định mọi duplicate, vì **hai bản publish độc lập** có thể không mang cờ redelivery.

## 3. Inbox và outbox giải quyết vấn đề nào?

### 3.1. Transactional inbox: chống lặp tác động nghiệp vụ

Consumer nhận message `E1`, bắt đầu transaction PostgreSQL, cố chèn vào bảng `processed_messages`. Nếu insert thành công, consumer thực hiện thay đổi nghiệp vụ. Nếu khóa unique đã tồn tại, nó biết sự kiện logic này đã được xử lý và **không thực hiện lại** thao tác.

```mermaid
flowchart TD
    R["RabbitMQ delivery<br/>eventId=E1"] --> T["BEGIN DB transaction"]
    T --> I{"INSERT inbox<br/>ON CONFLICT DO NOTHING"}
    I -->|"Đã tồn tại"| DUP["Kiểm tra fingerprint<br/>không cộng tiền lần nữa"]
    I -->|"Chèn thành công"| UP["UPDATE merchant_totals"]
    UP --> O["INSERT outbox_events"]
    O --> COMMIT["COMMIT DB"]
    DUP --> COMMIT
    COMMIT --> ACK["ACK RabbitMQ sau commit"]
    UP -. "lỗi" .-> RB["ROLLBACK toàn bộ"]
    O -. "lỗi" .-> RB
    RB --> NA["NACK/retry theo chính sách"]
```

Không được tách thành hai transaction như `INSERT inbox; COMMIT` rồi `UPDATE balance`: nếu process chết giữa hai bước, bản ghi inbox nói \"đã xử lý\" nhưng tiền chưa được ghi. Cả **khóa chống trùng và tác động nghiệp vụ** phải commit hoặc rollback **cùng nhau**.

### 3.2. Transactional outbox: tránh dual write DB + broker

Một consumer có thể vừa ghi nghiệp vụ, vừa cần phát `billing.credited`. Cách ngây thơ là:

```text
UPDATE merchant_totals  -> COMMIT DB  -> publish RabbitMQ
```

Nếu chết sau commit nhưng trước publish, nghiệp vụ đã xảy ra mà sự kiện không được gửi. Nếu publish trước DB commit, broker có thể nhận sự kiện dù transaction DB rollback. **Outbox** lưu ý định publish vào PostgreSQL cùng transaction với nghiệp vụ:

```text
BEGIN
  INSERT inbox
  UPDATE merchant_totals
  INSERT outbox_events
COMMIT

Sau đó: relay đọc outbox -> publish -> nhận publisher confirm -> đánh dấu đã gửi
```

Như vậy **business update và outbox event là atomic trong một database**. Nhưng **publish tới RabbitMQ và UPDATE published_at** vẫn ở hai tài nguyên độc lập: nếu relay chết sau confirm nhưng trước khi đánh dấu đã gửi, nó sẽ gửi lại; đây là behavior phải kiểm thử, không phải bug có thể xóa bỏ chỉ bằng outbox.

| Bảo đảm | Inbox | Outbox |
| --- | --- | --- |
| Ngăn lặp cập nhật nghiệp vụ từ một event ID | **Có**, với unique constraint + transaction | Không, tự nó không chặn consumer khác xử lý trùng |
| Không bỏ sót ý định phát event khi business commit | Không, nếu không có record outbox | **Có**, nếu insert outbox cùng DB transaction |
| Broker không giao message trùng | Không | **Không** |
| Xử lý rollback an toàn | Có, khi inbox và nghiệp vụ chung transaction | Có, khi outbox và nghiệp vụ chung transaction |
| Exactly-once end-to-end qua nhiều service | **Không tự bảo đảm** | **Không tự bảo đảm** |

## 4. Thiết kế lược đồ PostgreSQL có ràng buộc thật

Hãy dùng bảng ví dụ cho nghiệp vụ ghi nhận số tiền đã thu. Bảng `merchant_totals` lưu số tiền nguyên theo đơn vị nhỏ nhất; `processed_messages` lưu dấu xử lý; `outbox_events` lưu sự kiện chờ phát.

```sql
CREATE TABLE merchant_totals (
    merchant_id      text PRIMARY KEY,
    received_minor   bigint NOT NULL DEFAULT 0,
    CONSTRAINT received_nonnegative CHECK (received_minor >= 0)
);

CREATE TABLE processed_messages (
    consumer_name  text NOT NULL,
    event_id       uuid NOT NULL,
    payload_sha256 text NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    event_id       uuid PRIMARY KEY,
    aggregate_id   text NOT NULL,
    event_type     text NOT NULL,
    payload        jsonb NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    published_at   timestamptz NULL
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
```

**Vì sao khóa inbox là (`consumer_name`, `event_id`)?** Cùng event có thể cần được nhiều service/handler độc lập xử lý. `billing` và `fraud-detector` có thể mỗi bên xử lý sự kiện một lần theo trách nhiệm riêng. Nếu hệ thống chỉ có một handler, khóa `event_id` duy nhất cũng có thể đủ; dùng tên consumer giúp phạm vi dedup minh bạch.

**Vì sao lưu `payload_sha256`?** Nếu producer vô tình tái sử dụng cùng `eventId` cho **nội dung khác**, chỉ dựa unique constraint sẽ âm thầm bỏ qua một nghiệp vụ mới. Nên tính fingerprint trên biểu diễn dữ liệu **ổn định/canonical** của logical event rồi so với fingerprint đã lưu. Đừng hash raw JSON khác whitespace/key order nếu contract chỉ coi JSON là tương đương về mặt ngữ nghĩa.

Với tài chính, ngoài khóa inbox nên có unique constraint nghiệp vụ như `UNIQUE (payment_id)` nếu mô hình yêu cầu. Inbox chặn xử lý lại *cùng message ID*; khóa nghiệp vụ chặn việc hai event ID khác nhau cùng yêu cầu ghi nhận *một payment*.

### Sử dụng `ON CONFLICT DO NOTHING` một cách chính xác

```sql
INSERT INTO processed_messages (consumer_name, event_id, payload_sha256)
VALUES ('billing', :event_id, :payload_sha256)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

- Nếu affected rows = **1**: đây là lần xử lý đầu tiên cho khóa đó (đang trong transaction).
- Nếu affected rows = **0**: đã có event ID đó được xử lý; có thể kiểm tra fingerprint cũ rồi bỏ qua.
- Nếu transaction đầu tiên **rollback**: bản ghi inbox cũng rollback; lần xử lý tiếp theo được phép thử lại.
- Hai transaction đồng thời cùng chèn khóa sẽ được unique index của PostgreSQL xử lý nhất quán; một có thể chờ transaction kia rồi chỉ một được quyền commit với khóa đó.

Đừng triển khai dedupe bằng `SELECT EXISTS` rồi `INSERT` tách rời không có unique index: hai thread cùng đọc \"chưa có\" rồi đồng thời cập nhật nghiệp vụ.

## 5. Java implementation: một transaction cho inbox, business và outbox

Ví dụ dùng Spring JDBC `JdbcTemplate`, `TransactionTemplate` và PostgreSQL để làm nổi bật ranh giới transaction. Trong Spring Boot có `spring-boot-starter-jdbc`, một `DataSource` và `PlatformTransactionManager` được cấu hình phù hợp; JUnit Testcontainers ở phần sau tạo các đối tượng đó trực tiếp.

**`IdempotentBillingService.java`**

```java
package example.billing;

import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

public final class IdempotentBillingService {
    private final JdbcTemplate db;
    private final TransactionTemplate tx;

    public IdempotentBillingService(JdbcTemplate db, TransactionTemplate tx) {
        this.db = db;
        this.tx = tx;
    }

    public static final class EventIdCollisionException
            extends RuntimeException {
        public EventIdCollisionException() {
            super("eventId reused with different payload");
        }
    }

    // payloadHash là SHA-256 của event được canonicalize bởi caller.
    // Hàm được gọi với dữ liệu đã qua validation.
    public boolean process(
            UUID eventId, String payloadHash, long amountMinor) {

        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(payloadHash, "payloadHash");
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("amountMinor must be > 0");
        }

        return Boolean.TRUE.equals(tx.execute(status -> {
            int claimed = db.update(
                """
                INSERT INTO processed_messages
                    (consumer_name, event_id, payload_sha256)
                VALUES ('billing', ?, ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """, eventId, payloadHash);

            if (claimed == 0) {
                String savedHash = db.queryForObject(
                    """
                    SELECT payload_sha256 FROM processed_messages
                    WHERE consumer_name='billing' AND event_id=?
                    """,
                    String.class, eventId);

                if (!payloadHash.equals(savedHash)) {
                    throw new EventIdCollisionException();
                }
                return false; // Duplicate hợp lệ: KHÔNG cập nhật tiền.
            }

            int changed = db.update(
                """
                UPDATE merchant_totals
                   SET received_minor = received_minor + ?
                 WHERE merchant_id = 'merchant-1'
                """, amountMinor);
            if (changed != 1) {
                throw new IllegalStateException("Merchant not found");
            }

            UUID outgoingEventId = UUID.randomUUID();
            String payload = String.format(
                "{\"eventId\":\"%s\",\"amountMinor\":%d}",
                outgoingEventId, amountMinor);

            db.update(
                """
                INSERT INTO outbox_events
                    (event_id, aggregate_id, event_type, payload)
                VALUES (?, 'merchant-1', 'billing.credited.v1', ?::jsonb)
                """, outgoingEventId, payload);
            return true;
        }));
    }
}
```

Hàm trả `true` khi áp dụng nghiệp vụ lần đầu, `false` khi cùng `eventId`/fingerprint đã có. Nếu cập nhật tiền hoặc insert outbox thất bại, `TransactionTemplate` rollback **cả inbox insert**; message tiếp theo vẫn có thể xử lý lại. Nếu đồng thời có hai bản cùng ID, unique constraint đảm bảo chỉ một transaction có quyền thực hiện cập nhật.

Ví dụ gắn `merchant-1` để tập trung vào semantics của dedupe; trong service thật, merchant ID, amount và event type đến từ **payload đã validate và được xác thực đúng nguồn**. Đừng lấy một `amountMinor` trực tiếp từ message không tin cậy rồi cộng tiền; kiểm tra contract, chữ ký/authorization, business invariant và loại tiền trước khi ghi. Nếu dùng tiền nhiều loại, định nghĩa currency và mức scale rõ ràng.

Trong ví dụ, `outgoingEventId` được sinh **chỉ khi inbox claim thành công** và nằm trong transaction. Nếu handler nhận lại message cũ, không sinh thêm một sự kiện outbox. Nếu transaction rollback, ID mới từng được sinh nhưng không commit vào DB; lần xử lý tiếp theo có thể tạo ID khác, điều này ổn vì không có bản outbox nào được ghi thành công trước đó.

## 6. Vì sao cần PostgreSQL thật thay vì mock repository?

Mock `JdbcTemplate` hay dùng một `Set<UUID>` trong bộ nhớ có thể chứng minh code đã gọi hàm dedupe, nhưng không chứng minh:

- PostgreSQL unique index có thực sự chặn hai giao dịch cùng insert một khóa?
- Một transaction rollback có xóa cả inbox record và thay đổi nghiệp vụ không?
- `ON CONFLICT DO NOTHING` có trả affected-row count đúng như ứng dụng giả định không?
- Hai kết nối đến cùng database xử lý duplicate đồng thời ra sao?
- JSONB, kiểu `uuid`, `timestamptz` và sự phối hợp Spring transaction/JDBC driver có đúng không?

**Testcontainers** tạo PostgreSQL thật trong container dùng cho kiểm thử JUnit. Đây là integration test mức database, không thay thế test RabbitMQ; cả hai loại test đều cần thiết.

### 6.1. Thành phần test

Với Spring Boot 3.x/JUnit 5 có thể sử dụng:

- `spring-jdbc` và `spring-tx` (thường đi qua `spring-boot-starter-jdbc`).
- PostgreSQL JDBC driver `org.postgresql:postgresql`.
- JUnit Jupiter cùng `org.testcontainers:junit-jupiter`.
- Module PostgreSQL của Testcontainers. Ở Testcontainers 1.x, tên artifact phổ biến là `org.testcontainers:postgresql`; ở 2.x tên module/đóng gói có thể là `org.testcontainers:testcontainers-postgresql`. Dùng BOM và API tương ứng với version đang chạy, không tự pha trộn version.
- Docker/Podman container runtime sẵn sàng trong máy CI.

Trong hướng dẫn, các câu lệnh SQL chạy **trên PostgreSQL thật**, không dựa vào H2. H2 có thể khác PostgreSQL ở `ON CONFLICT`, JSONB, isolation/locking và xử lý lỗi transaction.

## 7. JUnit 5 + PostgreSQLContainer: kiểm tra dedupe và rollback

Để ví dụ tự chứa, đoạn test sau tạo schema từ phần 4 trong `@BeforeEach` và reset các bảng trước mỗi test. Ở dự án thật, dùng Flyway/Liquibase chạy **migration production thật** lên container, tránh giữ một schema SQL chỉ dành cho test bị lệch production.

**`InboxOutboxPostgresIT.java`**

```java
package example.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class InboxOutboxPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17-alpine")
                    .withDatabaseName("billing_it");

    private JdbcTemplate jdbc;
    private IdempotentBillingService service;

    @BeforeEach
    void setup() {
        DriverManagerDataSource ds = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
        ds.setDriverClassName("org.postgresql.Driver");

        jdbc = new JdbcTemplate(ds);
        TransactionTemplate tx = new TransactionTemplate(
                new DataSourceTransactionManager(ds));
        service = new IdempotentBillingService(jdbc, tx);

        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS merchant_totals (
                merchant_id text PRIMARY KEY,
                received_minor bigint NOT NULL DEFAULT 0
                    CHECK (received_minor >= 0)
            )
            """);
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS processed_messages (
                consumer_name text NOT NULL,
                event_id uuid NOT NULL,
                payload_sha256 text NOT NULL,
                processed_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (consumer_name, event_id)
            )
            """);
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS outbox_events (
                event_id uuid PRIMARY KEY,
                aggregate_id text NOT NULL,
                event_type text NOT NULL,
                payload jsonb NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now(),
                published_at timestamptz
            )
            """);

        jdbc.execute("""
            TRUNCATE TABLE processed_messages,
                           outbox_events, merchant_totals
            """);
        jdbc.update("""
            INSERT INTO merchant_totals (merchant_id, received_minor)
            VALUES ('merchant-1', 0)
            """);
    }

    private long count(String table) {
        // Chỉ gọi với tên bảng cố định trong test, không lấy từ input ngoài.
        return jdbc.queryForObject(
                "SELECT count(*) FROM " + table, Long.class);
    }

    private long received() {
        return jdbc.queryForObject(
                "SELECT received_minor FROM merchant_totals " +
                "WHERE merchant_id='merchant-1'", Long.class);
    }

    @Test
    void duplicateDeliveryUpdatesBusinessOnce() {
        UUID id = UUID.randomUUID();
        assertTrue(service.process(id, "sha256-A", 1_250));
        assertFalse(service.process(id, "sha256-A", 1_250));

        assertEquals(1_250L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void sameEventIdWithDifferentPayloadIsNotSilentlyIgnored() {
        UUID id = UUID.randomUUID();
        assertTrue(service.process(id, "sha256-A", 500));

        assertThrows(
                IdempotentBillingService.EventIdCollisionException.class,
                () -> service.process(id, "sha256-B", 700));

        assertEquals(500L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void rollbackRemovesInboxClaimAndOutbox() {
        UUID id = UUID.randomUUID();
        jdbc.update("DELETE FROM merchant_totals " +
                    "WHERE merchant_id='merchant-1'");

        assertThrows(IllegalStateException.class,
                () -> service.process(id, "sha256-A", 700));

        assertEquals(0, count("processed_messages"));
        assertEquals(0, count("outbox_events"));

        jdbc.update("""
            INSERT INTO merchant_totals (merchant_id, received_minor)
            VALUES ('merchant-1', 0)
            """);
        assertTrue(service.process(id, "sha256-A", 700));
        assertEquals(700L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void concurrentDuplicatesStillUpdateOnce() throws Exception {
        UUID id = UUID.randomUUID();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> a = pool.submit(() -> {
                start.await();
                return service.process(id, "sha256-A", 900);
            });
            Future<Boolean> b = pool.submit(() -> {
                start.await();
                return service.process(id, "sha256-A", 900);
            });
            start.countDown();

            boolean first = a.get(15, TimeUnit.SECONDS);
            boolean second = b.get(15, TimeUnit.SECONDS);
            assertTrue(first ^ second, "Exactly one claim must win");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }

        assertEquals(900L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }
}
```

**Giải thích kết quả bắt buộc:**

| Test | Điều được chứng minh | Nếu fail thì nghi ngờ |
| --- | --- | --- |
| `duplicateDeliveryUpdatesBusinessOnce` | Gọi cùng một logical message hai lần tạo **một** update và **một** outbox row | Thiếu unique key, cập nhật ngoài transaction |
| `sameEventIdWithDifferentPayload...` | Trùng ID với dữ liệu khác phải được phát hiện | Không đối chiếu canonical fingerprint |
| `rollbackRemovesInboxClaimAndOutbox` | DB lỗi dẫn đến rollback cả inbox/outbox; retry hợp lệ | Commit quá sớm, chia transaction |
| `concurrentDuplicatesStillUpdateOnce` | Hai transaction cạnh tranh vẫn chỉ một được thực hiện | Dùng `SELECT` trước `INSERT` không có unique constraint |

Một chương trình vừa khởi tạo `DataSource` vừa chạy container như ví dụ chỉ dành cho test. Trong production, dùng connection pool (ví dụ HikariCP) và transaction manager đã được Spring Boot cấu hình. Test concurrency với driver tạo connection riêng vẫn hữu ích vì thực thi thực sự trên PostgreSQL, không phải dữ liệu mock.

Các chuỗi `sha256-A`, `sha256-B` trong bài test là **giá trị fingerprint giả lập** để kiểm tra nhánh xử lý. Trong ứng dụng thật phải tính SHA-256 từ event đã được chuẩn hóa theo quy ước contract và kiểm tra tính nhất quán giữa `eventId`, nội dung và khóa nghiệp vụ.

### 7.1. Đừng dùng test rollback bị bao bởi transaction JUnit chung

Nếu một framework test tạo transaction bao quanh **cả test** rồi tự rollback sau khi kết thúc (ví dụ một số bài test dùng `@Transactional` trên method test), bạn có thể vô tình che mất ranh giới commit thực tế của service. Hãy để transaction của `IdempotentBillingService` commit độc lập, dùng query trên connection khác để xác nhận dữ liệu đã lưu. Với bài test trên, **không** đặt `@Transactional` trên test method.

### 7.2. Assertion tốt không chỉ là đếm số dòng inbox

Test phải kiểm tra cả:

- Tổng số tiền/nghiệp vụ thực sự được ghi **một lần**.
- Số bản ghi inbox là **một** theo khóa consumer+event.
- Số bản ghi outbox tương ứng là **một**.
- Trường hợp rollback không để lại inbox **đánh dấu giả**.
- Trường hợp dùng lại event ID với payload khác được phát hiện.
- Trường hợp đồng thời **không** phụ thuộc vào thứ tự thread để pass.

Nếu chỉ kiểm tra inbox count = 1, bug vẫn có thể cộng tiền hai lần ngoài transaction. Nếu chỉ kiểm tra số tiền, bug vẫn có thể tạo hai outbox event gây duplicate downstream.

## 8. RabbitMQ ack nằm **sau commit** như thế nào?

Trong consumer Java Client, có thể dùng `autoAck=false`. Handler chỉ gọi `basicAck` **sau khi phương thức xử lý PostgreSQL trả về thành công** (gồm duplicate đã được ghi nhận từ trước).

```java
// channel nhận delivery từ RabbitMQ; handler chạy cùng luồng
// và service.process(...) commit DB trước khi return.
channel.basicConsume("billing.inbox", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    try {
        // Ví dụ production: parse/validate JSON, canonical hash và ID.
        UUID eventId = parseAndValidateEventId(
                delivery.getProperties().getMessageId());
        String payloadHash = canonicalSha256(delivery.getBody());
        long amountMinor = parseAndValidateAmount(delivery.getBody());

        // Transaction DB trọn vẹn; true = xử lý lần đầu,
        // false = duplicate cùng ID/payload đã hoàn tất trước đó.
        service.process(eventId, payloadHash, amountMinor);
    } catch (MalformedContractException |
             IdempotentBillingService.EventIdCollisionException permanent) {
        // Lỗi vĩnh viễn: không dùng requeue vô hạn.
        channel.basicReject(tag, false); // DLX nếu queue có cấu hình.
        return;
    } catch (Exception transientFailure) {
        // Minh họa: cần giới hạn số lần requeue, backoff/DLQ.
        channel.basicNack(tag, false, true);
        return;
    }
    // Đặt ack NGOÀI catch: ack hỏng do channel/network không đồng
    // nghĩa DB hỏng; không thử nack cùng delivery tag sau ack lỗi.
    channel.basicAck(tag, false);
}, consumerTag -> { });
```

`canonicalSha256`, `parseAndValidateEventId`, `parseAndValidateAmount` và `MalformedContractException` là **hàm/loại nghiệp vụ do ứng dụng định nghĩa**, không phải API có sẵn của RabbitMQ Java Client. Ví dụ nhấn mạnh thứ tự commit/ack; để chạy cần bổ sung codec JSON, canonical hashing, xác thực nguồn và chính sách retry. Một `EventIdCollisionException` phải được cảnh báo/cách ly để điều tra dữ liệu trùng ID nhưng khác payload.

**Lưu ý thread-safety:** Một `Channel` AMQP không nên dùng tùy tiện đồng thời từ nhiều publisher/consumer thread. Đoạn minh họa gắn vào đúng delivery channel; callback nên hạn chế xử lý lâu khi có áp lực tải, giới hạn `basicQos`. Trong Spring AMQP, bạn có thể dùng `@RabbitListener` với `AcknowledgeMode.AUTO`: container ack sau khi method xử lý thành công, **khác** `autoAck=true` của Java Client gốc.

Nhánh `basicNack(tag, false, true)` chỉ minh họa lỗi tạm thời: production phải đặt giới hạn lần xử lý, backoff hoặc retry queue/DLQ; nếu không, một lỗi database vĩnh viễn cũng có thể requeue liên tục. Nếu **lệnh `basicAck`** thất bại do channel/network đã đóng, đừng tiếp tục gửi `basicNack` trên cùng delivery tag; hãy để cơ chế phát hiện connection loss/redelivery cùng inbox xử lý.

### Bốn cửa sổ lỗi quan trọng của consumer

| Thời điểm xảy ra sự cố | Tình trạng PostgreSQL | Tình trạng RabbitMQ | Kết quả cần có |
| --- | --- | --- | --- |
| Trước `BEGIN` | Chưa đổi | Delivery chưa ack | Có thể redeliver và xử lý lần đầu |
| Sau insert inbox nhưng **trước commit** | Transaction rollback khi connection mất | Chưa ack | Delivery lại, được quyền claim |
| **Sau DB commit, trước broker ack** | Inbox, business, outbox đều bền vững | Có thể redeliver | Dedupe khiến không tạo thêm cập nhật/outbox |
| Sau broker nhận ack | DB đã commit | Broker coi delivery đã xử lý | Không cần redeliver; nếu producer gửi bản sao khác vẫn dedupe |

**Không có transaction atomic chung** giữa PostgreSQL `COMMIT` và RabbitMQ `basicAck` trong ví dụ. Đây không phải lỗ hổng nếu đã thiết kế để redelivery an toàn. Đừng gọi `basicAck` **trước khi commit**, vì nếu DB rollback sau ack thì broker đã xóa message và có thể mất công việc.

## 9. Outbox relay: publish xong rồi đánh dấu đã gửi

Relay đọc `outbox_events` chưa có `published_at`, publish sang RabbitMQ, kiểm tra publisher confirm/routing rồi mới cập nhật `published_at`.

```mermaid
sequenceDiagram
    participant DB as PostgreSQL outbox
    participant Relay as Outbox relay
    participant MQ as RabbitMQ
    participant Down as Downstream consumer
    Relay->>DB: SELECT rows WHERE published_at IS NULL
    DB-->>Relay: eventId=O1
    Relay->>MQ: Publish O1, persistent
    MQ-->>Relay: Publisher confirm
    MQ->>Down: Delivery O1
    Note over Relay: Crash trước UPDATE published_at
    Relay->>DB: Restart và đọc lại O1
    DB-->>Relay: O1 vẫn pending
    Relay->>MQ: Publish O1 lần nữa
    MQ->>Down: Delivery O1 lần nữa
    Note over Down: Inbox theo O1 chặn hiệu ứng lặp
    Relay->>DB: UPDATE published_at cho O1
```

**Điểm không thể bỏ qua:** `published_at IS NOT NULL` chỉ có nghĩa relay đã **ghi nhận** một lần publish thành công. Khi confirm đến nhưng update DB bị lỗi, cùng một outbox event ID có thể tới queue đích **hai lần**. Producer outbox phải giữ nguyên `eventId` trên tất cả lần publish của cùng outbox row; downstream cũng phải có inbox/idempotency riêng.

### 9.1. Mã relay tối giản cho thí nghiệm

Để dễ tạo lỗi có kiểm soát, tách tác vụ gửi broker qua interface `ConfirmedPublisher`. Contract của interface: **chỉ trả về bình thường nếu đã xác nhận publish theo yêu cầu của ứng dụng** (publisher confirm, và xử lý unroutable khi bắt buộc phải route).

**`OutboxRelay.java`**

```java
package example.billing;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OutboxRelay {

    public record OutboxRow(
            UUID eventId, String eventType, String payloadJson) {}

    @FunctionalInterface
    public interface ConfirmedPublisher {
        void publish(OutboxRow event) throws Exception;
    }

    private final JdbcTemplate db;
    private final ConfirmedPublisher publisher;

    public OutboxRelay(JdbcTemplate db, ConfirmedPublisher publisher) {
        this.db = db;
        this.publisher = publisher;
    }

    // Bản lab: chỉ chạy MỘT relay instance tại một thời điểm.
    public void drainOnce() throws Exception {
        List<OutboxRow> pending = db.query(
            """
            SELECT event_id, event_type, payload::text AS payload_json
              FROM outbox_events
             WHERE published_at IS NULL
             ORDER BY created_at, event_id
             LIMIT 20
            """,
            (rs, rowNum) -> new OutboxRow(
                rs.getObject("event_id", UUID.class),
                rs.getString("event_type"),
                rs.getString("payload_json")));

        for (OutboxRow event : pending) {
            // Có thể thất bại hoặc kết quả không chắc chắn nếu mạng lỗi.
            // Nếu không chắc đã publish, KHÔNG đánh dấu đã gửi.
            publisher.publish(event);

            // Nếu chết trước hoặc trong UPDATE, lần relay sau gửi lại.
            db.update(
                """
                UPDATE outbox_events
                   SET published_at = now()
                 WHERE event_id = ? AND published_at IS NULL
                """, event.eventId());
        }
    }
}
```

**Giới hạn có chủ đích:** Mã relay trên chỉ đủ cho **một worker test**, không có claim/lease và không an toàn khi nhiều instance relay đồng thời chọn cùng pending row. Trong production, cần cơ chế **claim theo lease/owner**, hoặc dùng `SELECT ... FOR UPDATE SKIP LOCKED` trong một transaction được thiết kế cẩn thận, hoặc CDC (change data capture). Giữ row lock xuyên suốt một lần gửi mạng dài có thể làm tăng contention và ảnh hưởng throughput; **dù dùng khóa DB, publisher confirm và DB update vẫn không trở thành một giao dịch atomic**.

Nếu ordering quan trọng, `ORDER BY created_at` cũng **không bảo đảm** giữ đúng thứ tự commit giữa các transaction hoặc giữa nhiều aggregate khi có nhiều worker relay. Hãy thiết kế sequence theo aggregate, quy tắc partitioning và kiểm thử riêng.

### 9.2. Test cửa sổ crash sau khi broker đã nhận

Thử nghiệm dưới đây dùng **PostgreSQL thật** từ `InboxOutboxPostgresIT` phần 7; chỉ giả lập đường publish để chèn lỗi **đúng thời điểm**. Mục tiêu là chứng minh database vẫn để sự kiện pending khi xảy ra lỗi trước `UPDATE published_at`.

Thêm method và imports tương ứng vào class test đã nêu:

```java
@Test
void crashAfterBrokerAcceptsBeforeMarkSentMustAllowReplay()
        throws Exception {
    UUID requestId = UUID.randomUUID();
    service.process(requestId, "sha256-request", 100);
    assertEquals(1, count("outbox_events"));

    java.util.List<UUID> observed = new java.util.ArrayList<>();
    java.util.concurrent.atomic.AtomicBoolean failOnce =
            new java.util.concurrent.atomic.AtomicBoolean(true);

    OutboxRelay relay = new OutboxRelay(jdbc, event -> {
        observed.add(event.eventId());
        if (failOnce.getAndSet(false)) {
            // Giả lập broker đã nhận message nhưng relay chết/chưa
            // nhận confirm trước khi có thể UPDATE published_at.
            throw new java.io.IOException("simulated crash after accept");
        }
    });

    assertThrows(java.io.IOException.class, relay::drainOnce);

    Long pendingAfterCrash = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events " +
            "WHERE published_at IS NULL", Long.class);
    assertEquals(1L, pendingAfterCrash);

    relay.drainOnce();
    assertEquals(2, observed.size());
    assertEquals(observed.get(0), observed.get(1),
            "Replay must preserve the same outbox event ID");

    Long pendingAfterReplay = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events " +
            "WHERE published_at IS NULL", Long.class);
    assertEquals(0L, pendingAfterReplay);

    assertEquals(100L, received());
    assertEquals(1, count("processed_messages"));
    assertEquals(1, count("outbox_events"));
}
```

Test này **không khẳng định RabbitMQ thật đã nhận hai bản**: biến `observed` đại diện cho hai lần phía relay cố gửi; ta chủ động giả lập lần gửi đầu đã được broker chấp nhận trước khi lỗi báo về. Để xác nhận số physical delivery và việc downstream dedupe, phải có test RabbitMQ thực sự như phần tiếp theo.

### 9.3. Test publisher chưa gửi được

Cần thêm một ca `ConfirmedPublisher.publish` ném exception **trước khi broker nhận message**. Khi đó:

1. Business đã commit và outbox event vẫn tồn tại.
2. `published_at` phải tiếp tục là `NULL`.
3. Relay lần sau thử lại và nếu thành công thì đánh dấu đã gửi.
4. Tuyệt đối không coi `basicPublish()` trả về là đủ chứng minh đã được broker lưu; cần publisher confirm và kiểm tra routing khi cần.

Một publisher dùng RabbitMQ Java Client có thể bật `channel.confirmSelect()` rồi đợi `waitForConfirmsOrDie(...)`; nếu publish với `mandatory=true`, cần xử lý cả `basic.return`, bởi message không được route vẫn có thể nhận publisher confirm. Không được đánh dấu outbox `published_at` chỉ dựa vào confirm khi hợp đồng yêu cầu message phải đến một queue cụ thể.

## 10. Integration test với RabbitMQContainer và PostgreSQLContainer

Đến đây, các test PostgreSQL đã chứng minh ràng buộc database. Bây giờ cần chứng minh **hai bản message độc lập thực sự đi qua RabbitMQ** và consumer vẫn ghi nghiệp vụ một lần.

Ví dụ sau mô tả một test mở rộng lớp `InboxOutboxPostgresIT` ở phần 7. Với **Testcontainers 1.x**, thêm `org.testcontainers.containers.RabbitMQContainer` và `DockerImageName`, cùng một container RabbitMQ:

```java
@Container
static final org.testcontainers.containers.RabbitMQContainer rabbit =
        new org.testcontainers.containers.RabbitMQContainer(
            org.testcontainers.utility.DockerImageName.parse(
                "rabbitmq:4-management"));
```

Sau đó bổ sung method sau vào cùng class (sử dụng setup PostgreSQL ở phần 7):

```java
@Test
void twoRealRabbitMessagesWithSameIdHaveOneDbEffect()
        throws Exception {
    String queue = "it.billing." + UUID.randomUUID();
    UUID eventId = UUID.randomUUID();
    byte[] body = "{\"amountMinor\":800}".getBytes(
            java.nio.charset.StandardCharsets.UTF_8);

    com.rabbitmq.client.ConnectionFactory cf =
            new com.rabbitmq.client.ConnectionFactory();
    cf.setHost(rabbit.getHost());
    cf.setPort(rabbit.getAmqpPort());
    cf.setUsername(rabbit.getAdminUsername());
    cf.setPassword(rabbit.getAdminPassword());

    try (com.rabbitmq.client.Connection connection = cf.newConnection();
         com.rabbitmq.client.Channel channel = connection.createChannel()) {

        // Queue tạm chỉ dùng trong bài kiểm thử.
        channel.queueDeclare(queue, false, false, true, null);
        channel.confirmSelect();

        var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
                .messageId(eventId.toString())
                .contentType("application/json")
                .build();

        // Hai physical message, cùng logical eventId.
        channel.basicPublish("", queue, props, body);
        channel.basicPublish("", queue, props, body);
        channel.waitForConfirmsOrDie(5_000);

        for (int i = 0; i < 2; i++) {
            com.rabbitmq.client.GetResponse delivery =
                    channel.basicGet(queue, false);
            assertNotNull(delivery, "Expected physical RabbitMQ delivery");

            UUID id = UUID.fromString(
                    delivery.getProps().getMessageId());
            service.process(id, "sha256-canonical-event", 800);
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        }
    }

    assertEquals(800L, received());
    assertEquals(1, count("processed_messages"));
    assertEquals(1, count("outbox_events"));
}
```

**Giới hạn test:** `basicGet(...)` chỉ lấy message từ queue và ack thủ công; nó chưa chạy một `@RabbitListener` của Spring. Kiểm thử đầy đủ Spring Boot còn cần listener container thật, `MessageConverter`, validation, retry và DLX/DLQ khi message lỗi.

Ví dụ dùng queue tạm vì cần cô lập test. Để kiểm tra **durability, broker restart, publisher confirms và quorum queue**, phải tạo queue durable/quorum, publish persistent messages và chạy những bài test riêng với restart broker. Không dùng kết quả trên queue không durable làm bằng chứng message sẽ tồn tại sau broker restart.

### 10.1. Kiểm thử redelivery thật: commit rồi đóng channel trước ack

Hai physical message ở phần trên là duplicate từ publisher. Một thử nghiệm khác kiểm tra **broker redelivery**:

1. Publish **một** message với `eventId=E1` vào queue test có manual acknowledgement.
2. `basicGet(queue, false)` để lấy delivery; gọi `service.process(E1, ...)` và xác nhận PostgreSQL đã commit.
3. **Đóng channel/connection mà không gửi `basicAck`** để mô phỏng crash ở cửa sổ **DB committed, broker unacked**.
4. Tạo connection/channel mới, đọc lại queue bằng cơ chế chờ có deadline; message sẽ có khả năng được redeliver (thường có `envelope.isRedeliver()=true`).
5. Gọi `service.process(E1, ...)` lần nữa; xác nhận trả `false`, tiền vẫn chỉ cộng một lần, outbox chỉ có một bản. Cuối cùng ack delivery mới **trên đúng channel mới**.

Không dùng lại delivery tag từ channel cũ. RabbitMQ đánh số delivery tag **theo channel**; ack trên channel khác có thể gây lỗi giao thức `PRECONDITION_FAILED`. Khi kiểm thử bất đồng bộ, chờ có timeout thay vì `Thread.sleep` cố định.

### 10.2. Testcontainers 1.x và 2.x không cùng đường dẫn import

Ví dụ Java phần 7 và 10 cố ý dùng import **Testcontainers 1.x**:

```text
org.testcontainers.containers.PostgreSQLContainer
org.testcontainers.containers.RabbitMQContainer
```

Trong **Testcontainers 2.x**, các module chuyển sang artifact như `testcontainers-postgresql` và `testcontainers-rabbitmq`; package API được khuyến nghị tương ứng:

```text
org.testcontainers.postgresql.PostgreSQLContainer
org.testcontainers.rabbitmq.RabbitMQContainer
```

Không trộn dependency module 2.x với import API cũ chỉ vì IDE có shim deprecated. Hãy dùng Testcontainers BOM phù hợp Spring Boot đang chạy và cập nhật code theo version đã chọn. Khi chạy CI, quản lý image tag/digest cụ thể thay vì sử dụng mãi tag chuyển động `postgres:17-alpine` hoặc `rabbitmq:4-management` trong ví dụ minh họa.

## 11. Ma trận lỗi bắt buộc: cần crash ở **đúng vị trí**

Một test chỉ gọi handler hai lần tuần tự chưa đủ để kết luận hệ thống chống trùng dưới mọi điều kiện. Cần có **failure injection** tại những ranh giới mà hai hệ thống không commit cùng lúc.

| Kịch bản | Điểm chèn lỗi | Kết quả database cần có | Kết quả message cần có |
| --- | --- | --- | --- |
| Consumer lỗi trước transaction | Trước `INSERT inbox` | Không thay đổi business/inbox/outbox | Broker có thể giao lại |
| Consumer rollback trong transaction | Sau inbox insert, trước commit | **0** inbox/outbox mới, không cập nhật tiền | Retry sau đó có thể xử lý thành công |
| Consumer commit nhưng chưa ack | Ngay sau commit, trước `basicAck` | **1** cập nhật, **1** inbox, **1** outbox | Redelivery; xử lý lần hai là no-op nghiệp vụ |
| Consumer xử lý duplicate đồng thời | Hai worker cùng event ID | Chỉ một claim thắng, một lần cập nhật | Cả hai delivery cuối cùng có thể được ack |
| Producer retry sau mất confirm | Broker có thể đã giữ bản đầu | Consumer chỉ một lần tác động trên cùng ID | Có thể có hai physical message |
| Relay chết trước broker nhận publish | Sau đọc outbox, trước publish | Outbox vẫn pending | Lần sau phải gửi được |
| Relay chết sau broker nhận nhưng trước mark | Sau confirm, trước `published_at` | Outbox vẫn pending | Lần sau gửi lại **cùng outbox event ID** |
| Relay đánh dấu sent thành công | Sau xác nhận publish + DB update | `published_at IS NOT NULL` | Không cần gửi lại nếu không có sự cố khác |
| DLQ replay message cũ | Sau sửa nguyên nhân, replay từ DLQ | Được xử lý nếu chưa claim; no-op nếu đã xử lý | Có audit trail và kiểm soát số lần replay |
| Event ID trùng nhưng payload khác | Input mới với cùng ID | **Không** tự cộng tiền hoặc bỏ qua âm thầm | Báo contract/idempotency-key collision |

### Cách cài failure hook có thể test

Thay vì `Thread.sleep(...)` để cố tạo race, hãy cài một seam vào code:

```java
@FunctionalInterface
interface AfterCommitBeforeAckHook {
    void run();
}

// Trong test, hook cố ý ném lỗi hoặc đóng Rabbit channel
// sau khi service.process(...) đã commit.
// Production dùng hook no-op hoặc tách seam này ra khỏi code thật.
```

Với relay outbox, interface `ConfirmedPublisher` ở phần 9 đã là một seam: test có thể giả lập **accept rồi mất confirm** hoặc **publish thất bại ngay** một cách xác định. Nếu dùng Java process riêng, có thể giết worker sau một latch hoặc điểm đồng bộ rõ ràng rồi khởi động lại; đây là kiểm thử crash recovery mạnh hơn nhưng đòi môi trường CI có quyền quản lý process.

**Đừng dùng sự cố ngẫu nhiên làm assertion duy nhất.** Nếu chờ 100 ms rồi giết process, đôi khi lỗi xảy ra trước commit và đôi khi sau commit; test có thể pass/fail thất thường mà không chứng minh đúng cửa sổ. Với test integration, ưu tiên hook/latch và xác nhận trạng thái thật tại từng checkpoint.

## 12. Phân biệt kiểm thử database, broker và end-to-end

Để bộ test không tạo cảm giác an toàn giả, cần biết từng cấp kiểm tra chứng minh điều gì:

| Cấp test | Thật/giả lập | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- | --- |
| Unit handler | Mock DB, mock broker | Logic gọi service, branch duplicate | Unique index/transaction/locking thực tế |
| PostgreSQL Testcontainers | **PostgreSQL thật**, broker giả | Inbox constraint, rollback, concurrent claim, outbox atomicity | Routing, ack, redelivery của RabbitMQ |
| Relay failure injection | DB thật, publisher fake | Pending outbox/mark-after-publish, cùng ID qua replay | Broker thực nhận bao nhiêu bản |
| RabbitMQ + PostgreSQL containers | **Hai hệ thống thật** | Hai physical deliveries, ack, DB idempotency | Nếu chỉ dùng `basicGet` thì chưa chứng minh `@RabbitListener` hoạt động |
| Spring Boot full-context test | Listener container và DB/broker thật | Converter, listener, transaction, ack, retry, DLX | Crash đúng ranh giới nếu không có hook |
| Fault injection/process restart | Broker, DB, app và restart | Hành vi qua process crash, mất connection, replay | Không tự bảo đảm mọi fault path trong production |

Để kiểm thử Spring Boot end-to-end, bổ sung một `@RabbitListener` thực với `AcknowledgeMode.AUTO`, gọi `IdempotentBillingService` và dùng `CountDownLatch`/Awaitility chờ hai delivery. Assert rằng database có một thay đổi nghiệp vụ và một outbox record, không chỉ đếm số lần listener được gọi.

**Không dùng `@Transactional` bao quanh test method** rồi dựa vào rollback cuối test để suy rằng commit của listener đã xảy ra. Test phải quan sát dữ liệu **đã commit** từ connection khác, vì broker ack phụ thuộc thời điểm xử lý thực sự hoàn thành.

## 13. Những sai lầm dễ làm test xanh nhưng production sai

### 13.1. Chỉ dùng cache in-memory để dedupe

`ConcurrentHashMap.newKeySet()` hoặc Redis cache TTL có thể giảm duplicate tạm thời, nhưng nếu JVM restart, cache hết hạn hoặc nhiều replica có trạng thái riêng, cùng event có thể được xử lý lại. Với tác động nghiệp vụ nghiêm trọng, unique constraint trong database **cùng transaction với side effect** thường là cách chứng minh rõ ràng hơn.

Nếu dùng Redis với cơ chế khóa/dedup riêng, vẫn phải phân tích lỗi giữa Redis write và database commit; hai hệ thống không tự trở thành một transaction atomic chỉ vì thao tác nhanh.

### 13.2. Dùng `SELECT` rồi `UPDATE`, không có unique constraint

`SELECT processed_messages WHERE event_id=...` rồi update nghiệp vụ là mô hình kiểm tra trước, ghi sau (check-then-act). Hai consumer có thể cùng thấy event chưa xử lý. Hãy dùng **unique index với insert trong transaction** hoặc concurrency control tương đương; test nhiều thread sẽ chứng minh thiết kế.

### 13.3. Ghi inbox sau khi commit nghiệp vụ

Nếu cập nhật tiền rồi commit, sau đó mới insert inbox, crash giữa hai bước tạo lỗ hổng duplicate. Thứ tự đúng là **atomic transaction chứa cả hai**, không phải chỉ đổi thứ tự SQL mà vẫn commit từng lệnh.

### 13.4. Ack quá sớm

Nếu broker nhận ack trước khi PostgreSQL commit, rollback DB sau đó khiến broker có thể xóa message chưa được xử lý. Với `autoAck=true` trong RabbitMQ Java Client thô, broker coi message đã xử lý ngay khi giao; vì vậy ví dụ dùng `autoAck=false` và ack sau commit.

Spring AMQP `AcknowledgeMode.AUTO` **không giống** `autoAck=true` của raw client: container ack sau khi listener thành công, theo cấu hình của container. Với lỗi trong các transaction đã cấu hình, cần kiểm chứng hành vi rollback/error handler cụ thể.

### 13.5. Bỏ qua sự khác nhau giữa `eventId` và `paymentId`

Hai sự kiện khác ID có thể cùng đại diện cho một payment nếu producer bug hoặc người dùng bấm thanh toán hai lần. Inbox chỉ bảo vệ **một logical event ID**. Nghiệp vụ tài chính còn cần unique constraint/idempotency key theo **business operation** và kiểm tra trạng thái thanh toán; không được coi một event ID là đủ cho mọi trường hợp.

### 13.6. Chỉ nhìn publisher confirm, không kiểm tra routing

RabbitMQ có thể confirm một publish không route tới queue nào. Với sự kiện quan trọng, dùng `mandatory=true` và return callback, hoặc alternate exchange phù hợp; relay chỉ đánh dấu sent khi yêu cầu **được broker chấp nhận và được route theo hợp đồng**. Nếu confirm bị mất, giữ outbox pending và chấp nhận khả năng publish lại.

### 13.7. Dọn inbox quá sớm

Nếu `processed_messages` bị xóa sau 24 giờ nhưng DLQ chứa message từ một tháng trước, replay message cũ có thể gây tác động nghiệp vụ lần hai. Chính sách retention của inbox cần xét:

- Thời gian tối đa message có thể tồn tại/retry trong queue và DLQ.
- Thời gian cần hỗ trợ replay, khôi phục sau sự cố và đối soát.
- Business key/unique constraint bền vững đủ để ngăn xử lý lặp ngoài cửa sổ retention.

Không xóa inbox theo lịch ngắn chỉ để tiết kiệm dung lượng mà chưa chứng minh các ràng buộc trên.

### 13.8. Không xét thứ tự outbox khi relay song song

Với nhiều outbox relay và `SKIP LOCKED`, có thể publish event của cùng aggregate **không theo thứ tự mong muốn**. Nếu business yêu cầu event version 2 phải sau version 1, dùng per-aggregate sequence, cơ chế partition/serialization thích hợp và test concurrency. Một timestamp tạo bản ghi không tự bảo đảm thứ tự commit và delivery end-to-end.

## 14. Quan sát hệ thống và test trong CI

Một hệ thống có inbox/outbox vận hành tốt cần quan sát **cả duplicate có xử lý an toàn lẫn sự kiện đang bị kẹt**.

| Tín hiệu | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `inbox_duplicate_total` | Metric ứng dụng consumer | Tỷ lệ delivery bị nhận trùng |
| `inbox_collision_total` | Consumer | Event ID bị tái sử dụng với payload khác |
| `outbox_pending_count` | Query PostgreSQL | Số sự kiện chờ publish |
| `outbox_oldest_pending_age_seconds` | Query PostgreSQL | Độ trễ của relay/outbox |
| `outbox_publish_retry_total` | Relay | Số lần phải thử publish lại |
| `rabbitmq_messages_unacked` | RabbitMQ | Delivery đang xử lý, chưa được ack |
| `rabbitmq_queue_messages_ready` | RabbitMQ | Backlog đang đợi consumer |
| `dlq_messages_ready` | RabbitMQ | Message lỗi cần kiểm tra/replay |
| `consumer_business_applied_total` | Consumer/DB audit | Số side effect thực sự được commit |

Những tên có hậu tố `_total` hoặc `_seconds` là **gợi ý metric tự định nghĩa** trừ khi adapter giám sát cụ thể xuất tên tương ứng; không khẳng định tất cả là metric mặc định của RabbitMQ hoặc Spring.

### SQL chẩn đoán outbox

```sql
-- Bản ghi đang chờ publish:
SELECT count(*) AS pending_outbox
FROM outbox_events
WHERE published_at IS NULL;

-- Tuổi bản ghi cũ nhất chưa gửi:
SELECT now() - min(created_at) AS oldest_pending_age
FROM outbox_events
WHERE published_at IS NULL;

-- Thống kê inbox của một consumer:
SELECT consumer_name, count(*) AS total_processed
FROM processed_messages
GROUP BY consumer_name;
```

Các truy vấn trên phục vụ quan sát. `count(*)` inbox **không nói lên số lần duplicate** vì mỗi ID chỉ có một row; cần metric ở nhánh `claimed == 0` để đếm duplicate delivery.

### Chiến lược CI

1. Chạy unit test validation, fingerprint và mapping event ID nhanh trên mỗi pull request.
2. Chạy PostgreSQL Testcontainers với migration production, test sequential duplicate, concurrent duplicate, rollback và outbox row atomicity.
3. Chạy RabbitMQ + PostgreSQL Testcontainers, test two physical messages, manual acknowledgement, redelivery qua đóng channel, và publisher confirms.
4. Chạy fault injection quanh DB commit, ack, publish confirm và `published_at` bằng latch/hook có timeout.
5. Chạy lại các ca ở **nhiều consumer/relay instances** nếu production scale-out.
6. Kiểm tra DLQ replay/retention và tính tương thích schema trước khi triển khai phiên bản mới.

**Tính tái lập:** Dùng queue/vhost test cô lập, ID riêng từng test, PostgreSQL schema sạch, image phiên bản được pin, timeout hữu hạn thay vì sleep cố định và không phụ thuộc broker/DB đang chạy trên máy developer. Không đưa password production vào log/test fixtures.

## 15. Bài thực hành có hướng dẫn

### A. Chứng minh transactional inbox

1. Khởi động PostgreSQLContainer, tạo ba bảng với PK và constraint như phần 4.
2. Chạy `duplicateDeliveryUpdatesBusinessOnce`; assert tiền tăng đúng một lần, inbox/outbox đều có một row.
3. Bỏ ràng buộc unique **trong schema test riêng** và thử lại concurrency; quan sát rủi ro hai giao dịch cùng thắng.
4. Khôi phục constraint, chạy `concurrentDuplicatesStillUpdateOnce` ít nhất nhiều lần với những event ID khác nhau và đo độ ổn định.
5. Chạy `rollbackRemovesInboxClaimAndOutbox` rồi sửa dữ liệu DB, xử lý lại đúng event ID để chứng minh rollback không khóa message mãi mãi.

### B. Chứng minh lỗi ở ranh giới DB commit → broker ack

1. Publish một message vào RabbitMQ test với manual acknowledgement.
2. Process và commit PostgreSQL; chưa ack.
3. Đóng channel/connection rồi tạo connection mới; chờ redelivery với deadline.
4. Gọi cùng service với event ID cũ; xác nhận trả duplicate/no-op nghiệp vụ; ack trên channel mới.
5. Kiểm tra tiền, inbox và outbox vẫn chỉ ghi một lần. Thử lặp lại với nhiều worker để đảm bảo không phụ thuộc thứ tự.

### C. Chứng minh outbox không bảo đảm chỉ publish một lần

1. Tạo một outbox row bằng cách gọi `service.process(...)`.
2. Dùng `OutboxRelay` với publisher fake; ở lần đầu, ghi nhận event ID rồi ném lỗi **sau khi giả lập broker accept**.
3. Kiểm tra `published_at IS NULL`. Chạy lại relay, xác nhận cùng event ID được publish lại.
4. Dùng RabbitMQ thật để gửi hai bản đó vào downstream queue test.
5. Cho downstream dùng inbox riêng, xác nhận một side effect dù nhận hai delivery.

### D. Phân biệt lỗi vĩnh viễn và lỗi tạm thời

1. Gửi message có cùng `eventId` nhưng payload/fingerprint khác: kiểm tra không im lặng bỏ qua.
2. Gửi malformed JSON: converter/validation phải reject hoặc DLQ theo chính sách; không retry vô hạn.
3. Mô phỏng database tạm thời không truy cập được: transaction rollback, RabbitMQ không được ack sớm, sau phục hồi xử lý thành công.
4. Mô phỏng RabbitMQ không route được outbox event: relay không được đánh dấu sent chỉ vì có publisher confirm.
5. Thử replay event từ DLQ **sau khi đã có inbox row**: vẫn no-op; xác minh retention phù hợp.

**Tiêu chí đạt:** Bạn có bằng chứng từ PostgreSQL thật rằng **business update, inbox và outbox cùng atomic**, có bằng chứng từ RabbitMQ rằng duplicate/redelivery thực sự có thể xảy ra, và có kiểm thử cho cửa sổ **outbox publish thành công nhưng chưa mark sent**.

## 16. Câu hỏi tự kiểm tra

1. Vì sao `delivery.getEnvelope().isRedeliver()` không đủ để phát hiện mọi duplicate?
2. Nếu cùng `eventId` đến hai lần, tại sao không thể chỉ dùng `HashSet` trong RAM?
3. Inbox insert và update tiền phải nằm trong cùng transaction vì sao?
4. Nếu PostgreSQL rollback sau khi insert inbox, lần redelivery tiếp theo phải làm gì?
5. Unique index của PostgreSQL giúp bảo vệ hai consumer chạy đồng thời ra sao?
6. Vì sao `SELECT EXISTS` rồi `UPDATE` không đủ an toàn khi nhiều consumer?
7. Tại sao outbox insert phải cùng transaction với business update?
8. Relay publish thành công nhưng chết trước `UPDATE published_at` tạo hậu quả gì?
9. Vì sao relay phải giữ **cùng outbox event ID** qua các lần retry?
10. Publisher confirm có đồng nghĩa message đã tới đúng queue business không?
11. Vì sao DB commit và broker ack không tự trở thành atomic transaction?
12. Sau DB commit nhưng trước ack, duplicate sẽ bị xử lý thế nào?
13. Test chỉ dùng fake repository có kiểm tra được transaction isolation/locking của PostgreSQL không?
14. Test `basicGet` trên RabbitMQContainer có chứng minh `@RabbitListener` hoạt động không?
15. Vì sao inbox key cần xét cả `consumer_name`, không chỉ `eventId`?
16. Nếu cùng payment có hai event ID khác nhau, inbox có đủ bảo vệ chống thu tiền hai lần không?
17. Khi nào mới được phép dọn `processed_messages`?
18. Nếu một relay dùng `SKIP LOCKED` với nhiều worker, còn phải kiểm tra vấn đề thứ tự nào?

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ack, redelivery sau channel/connection loss, publisher confirms và tính độc lập của hai cơ chế.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): xác nhận publish, khả năng không route và thiết kế publisher an toàn.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AUTO`, `MANUAL`, prefetch và cơ chế listener container.
- [Spring AMQP — Transaction Support](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): cách quản lý giao dịch, phối hợp với transaction manager bên ngoài và giới hạn của AMQP transaction.
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html): `TransactionTemplate` và transaction rollback.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): sử dụng PostgreSQL thật cho JUnit integration tests.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): dùng RabbitMQ broker cô lập trong integration tests.
- [Testcontainers — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): vòng đời container `@Testcontainers`/`@Container`.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): upsert và giải quyết unique constraint conflict.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): cơ chế khóa và tương tác giữa các transaction đồng thời.
- [AWS Prescriptive Guidance — Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html): vấn đề dual write, relay và duplicate.

**Ghi nhớ:** **Inbox** ngăn cùng event tạo side effect nhiều lần; **outbox** bảo đảm ý định phát event được commit cùng thay đổi nghiệp vụ, nhưng relay vẫn có thể publish trùng. Hai pattern chỉ đáng tin khi được chứng minh với **PostgreSQL thật, RabbitMQ thật, unique constraint, transaction rollback, concurrent consumers và failure injection tại commit/ack/publish**. Thiết kế và kiểm thử theo **at-least-once + idempotent effects**, không giả định broker hay outbox cung cấp exactly-once end-to-end.
