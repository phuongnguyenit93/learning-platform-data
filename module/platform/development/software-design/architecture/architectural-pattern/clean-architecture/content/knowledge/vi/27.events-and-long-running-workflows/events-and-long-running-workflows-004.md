# Sử dụng outbox khi cần gắn thay đổi dữ liệu với việc công bố sự kiện

## 1. Vấn đề dual write

Use case đặt hàng cần lưu đơn vào database và công bố sự kiện `OrderPlaced` lên message broker để kho, thanh toán và thông báo tiếp tục xử lý. Hai thao tác liên tiếp không an toàn:

- Commit database trước rồi publish: process có thể dừng giữa hai bước; đơn đã tồn tại nhưng event bị mất.
- Publish trước rồi commit database: consumer có thể nhận event cho đơn hàng chưa được lưu.

Đây là vấn đề **dual write**: database và broker không cùng một transaction nguyên tử. **Transactional Outbox** giải quyết bằng cách ghi thay đổi nghiệp vụ và một bản ghi event chờ gửi vào **cùng transaction database**. Một relay riêng đọc outbox sau commit rồi publish lên broker.

```mermaid
flowchart TB
    REQUEST["Place order request"]
    UC["PlaceOrder use case"]
    TX["One database transaction"]
    ORDER[("Orders table")]
    OUTBOX[("Outbox table")]
    RELAY["Outbox relay"]
    BROKER[("Message broker")]
    CONSUMERS["Consumers"]
    REQUEST --> UC --> TX
    TX --> ORDER
    TX --> OUTBOX
    OUTBOX --> RELAY --> BROKER --> CONSUMERS
```

Nếu transaction commit, cả order và outbox event đều tồn tại. Nếu rollback, cả hai đều không tồn tại. Relay có thể thử publish lại sau sự cố mà không cần client gửi lại request đặt hàng.

Bài thuộc chương **Sự kiện và luồng dài** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể nhận diện dual write, thiết kế output port ghi event cùng aggregate, xây dựng relay có claim/lease/retry, hiểu at-least-once delivery và thiết kế consumer idempotent.

## 2. Outbox bảo đảm điều gì?

| Tình huống | Kết quả |
| --- | --- |
| Ghi order thất bại | Transaction rollback; không có outbox event |
| Ghi outbox thất bại | Transaction rollback; order không được commit một mình |
| Commit thành công, relay tạm dừng | Order và event chờ vẫn nằm trong database |
| Publish thất bại trước broker acknowledgement | Relay retry theo chính sách |
| Broker nhận event nhưng relay chết trước khi đánh dấu published | Event có thể được publish lần nữa |
| Consumer nhận cùng event nhiều lần | Consumer deduplicate bằng event ID |

Outbox bảo đảm tính nguyên tử **giữa business write và việc lưu ý định publish**. Nó không tạo distributed transaction nguyên tử giữa database và broker. Vì relay có thể gửi lại sau crash, mô hình phổ biến là **at-least-once delivery**. Không nên gọi đây là exactly-once end-to-end; consumer phải chịu được duplicate.

Outbox cũng không tự chống việc client gửi lặp lệnh đặt hàng. Nếu request create-order có thể retry sau timeout, use case cần idempotency key riêng cho command để tránh tạo hai order và hai event khác nhau.

## 3. Đặt ranh giới trong Clean Architecture

Application sở hữu use case và các output port:

- `OrderStore` lưu aggregate.
- `OutboxStore` ghi event cần công bố.
- `PlaceOrderUnitOfWork` thực thi các lệnh ghi trong cùng transaction.
- `OutboxRelayStore` claim và cập nhật trạng thái event.
- `EventPublisher` gửi event tới broker.

Database adapter hiện thực store và transaction boundary. Message broker adapter hiện thực publisher. Relay là một tiến trình nền (driving adapter) gọi use case publish batch. Application không import JDBC, JPA, Kafka, RabbitMQ hay Spring transaction API. Composition root nối các implementation ở runtime.

## 4. Ghi aggregate và outbox event trong cùng transaction

Ví dụ dùng Java 17. Mỗi khối code tương ứng một tệp trong package được ghi ở comment.

### 4.1. Domain và application contract

```java
// example/domain/Order.java
package example.domain;

public record Order(String id, String customerId, long totalMinor) {
    public Order {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || totalMinor <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
    }
}
```

```java
// example/application/OrderPlaced.java
package example.application;

import java.time.Instant;

/** Event contract trung lập, không phải DTO của broker. */
public record OrderPlaced(
        String eventId,
        String orderId,
        String customerId,
        long totalMinor,
        Instant occurredAt) {}
```

Event có ID ổn định, loại event rõ và dữ liệu đủ để consumer xử lý. Không đưa password, token hoặc toàn bộ entity graph vào payload. Nếu contract được nhiều service sử dụng, hãy version hóa có chủ đích và tránh đổi nghĩa field đã phát hành.

```java
// example/application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(String customerId, long totalMinor) {
    public PlaceOrderCommand {
        if (customerId == null || customerId.isBlank() || totalMinor <= 0) {
            throw new IllegalArgumentException("Thông tin đặt hàng không hợp lệ");
        }
    }
}
```

```java
// example/application/OrderStore.java
package example.application;

import example.domain.Order;

public interface OrderStore {
    void save(Order order);
}
```

```java
// example/application/OutboxStore.java
package example.application;

public interface OutboxStore {
    void append(OrderPlaced event);
}
```

```java
// example/application/PlaceOrderUnitOfWork.java
package example.application;

import java.util.function.Supplier;

public interface PlaceOrderUnitOfWork {
    String execute(Supplier<String> work);
}
```

`PlaceOrderUnitOfWork` là contract hẹp cho use case này; adapter hiện thực nó bằng transaction manager. Hai store phải tham gia cùng transaction.

### 4.2. Interactor

```java
// example/application/PlaceOrderInteractor.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;
import java.util.UUID;

public final class PlaceOrderInteractor {
    private final OrderStore orders;
    private final OutboxStore outbox;
    private final PlaceOrderUnitOfWork unitOfWork;
    private final Clock clock;

    public PlaceOrderInteractor(
            OrderStore orders,
            OutboxStore outbox,
            PlaceOrderUnitOfWork unitOfWork,
            Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.outbox = Objects.requireNonNull(outbox);
        this.unitOfWork = Objects.requireNonNull(unitOfWork);
        this.clock = Objects.requireNonNull(clock);
    }

    public String execute(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        return unitOfWork.execute(() -> {
            String orderId = UUID.randomUUID().toString();
            Order order = new Order(
                    orderId, command.customerId(), command.totalMinor());
            orders.save(order);

            OrderPlaced event = new OrderPlaced(
                    UUID.randomUUID().toString(),
                    order.id(),
                    order.customerId(),
                    order.totalMinor(),
                    clock.instant());
            outbox.append(event);
            return orderId;
        });
    }
}
```

`orders.save()` và `outbox.append()` chạy bên trong cùng `unitOfWork.execute()`. Adapter phải bảo đảm hai port ghi vào **cùng database và cùng transaction**. Nếu chúng dùng hai database hoặc hai transaction manager độc lập, contract này không bảo đảm atomicity.

### 4.3. Transaction adapter

Ví dụ với Spring `TransactionTemplate`:

```java
// example/adapter/persistence/SpringPlaceOrderUnitOfWork.java
package example.adapter.persistence;

import example.application.PlaceOrderUnitOfWork;
import java.util.Objects;
import java.util.function.Supplier;
import org.springframework.transaction.support.TransactionTemplate;

public final class SpringPlaceOrderUnitOfWork
        implements PlaceOrderUnitOfWork {
    private final TransactionTemplate transactions;

    public SpringPlaceOrderUnitOfWork(TransactionTemplate transactions) {
        this.transactions = Objects.requireNonNull(transactions);
    }

    @Override
    public String execute(Supplier<String> work) {
        return transactions.execute(status -> work.get());
    }
}
```

`OrderStore` và `OutboxStore` phải dùng cùng `DataSource`/transaction manager. Nếu dùng Spring Data/JPA, bảo đảm cả hai repository tham gia cùng transaction thay vì tự mở connection/transaction riêng. Không publish broker message bên trong transaction này: broker không tự rollback khi database rollback, còn giữ transaction mở trong lúc chờ mạng sẽ làm tăng thời gian giữ lock.

## 5. Lưu outbox theo schema bền vững

Một schema thực tế cần event ID, aggregate ID, loại event, payload, thời điểm tạo và trạng thái gửi. Với relay chạy song song, thêm lease/claim và retry metadata:

```sql
CREATE TABLE outbox_event (
    event_id          VARCHAR(80) PRIMARY KEY,
    aggregate_id      VARCHAR(80) NOT NULL,
    event_type        VARCHAR(160) NOT NULL,
    payload           JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    next_attempt_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempts          INTEGER NOT NULL DEFAULT 0,
    lease_owner       VARCHAR(100),
    lease_until       TIMESTAMPTZ,
    dead_lettered_at  TIMESTAMPTZ,
    last_error_code   VARCHAR(100)
);

CREATE INDEX outbox_ready_idx
    ON outbox_event (next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_lettered_at IS NULL;
```

Ví dụ dùng PostgreSQL `JSONB`; database khác có kiểu JSON/JSON text tương đương. Adapter chuyển `OrderPlaced` thành JSON bằng serializer của nó. Application chỉ biết event contract, không biết Jackson hay cấu trúc bảng.

Adapter có thể dùng `JdbcTemplate` để tham gia transaction do Spring quản lý:

```java
// example/adapter/persistence/JdbcOutboxStore.java
package example.adapter.persistence;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import example.application.OrderPlaced;
import example.application.OutboxStore;
import java.sql.Timestamp;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcOutboxStore implements OutboxStore {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public JdbcOutboxStore(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = Objects.requireNonNull(jdbc);
        this.json = Objects.requireNonNull(json);
    }

    @Override
    public void append(OrderPlaced event) {
        try {
            jdbc.update("""
                    INSERT INTO outbox_event (
                        event_id, aggregate_id, event_type,
                        payload, occurred_at
                    ) VALUES (?, ?, ?, CAST(? AS JSONB), ?)
                    """,
                    event.eventId(),
                    event.orderId(),
                    "OrderPlaced",
                    json.writeValueAsString(event),
                    Timestamp.from(event.occurredAt()));
        } catch (JsonProcessingException ex) {
            // Lỗi serialize phải làm transaction nghiệp vụ rollback.
            throw new IllegalStateException("Không thể serialize outbox event", ex);
        }
    }
}
```

Đây là adapter PostgreSQL vì dùng `CAST(? AS JSONB)`. `JdbcTemplate` dùng cùng transaction manager/`DataSource` với order repository để lệnh insert tham gia transaction đang mở. Trong hệ thống thực, hãy dịch lỗi ghi/serialize sang lỗi adapter/application có ý nghĩa và log nguyên nhân nội bộ; không trả SQL hoặc payload nhạy cảm ra client.

Không xóa event ngay sau publish nếu cần audit/replay. Có thể lưu published rows trong một khoảng retention rồi archive/purge theo chính sách vận hành. Theo dõi kích thước outbox và độ trễ của event cũ nhất.

## 6. Relay đọc, claim và publish

Relay là một tiến trình nền kích hoạt application use case theo lịch hoặc polling loop. Nó không giữ database transaction mở trong lúc gọi broker.

### 6.1. Output ports cho relay

```java
// example/application/OutboxMessage.java
package example.application;

import java.time.Instant;

public record OutboxMessage(
        String eventId,
        String aggregateId,
        String eventType,
        String payload,
        Instant occurredAt,
        int attempts) {}
```

```java
// example/application/OutboxRelayStore.java
package example.application;

import java.time.Instant;
import java.util.List;

public interface OutboxRelayStore {
    /** Claim một batch trong transaction ngắn và trả về lease đã commit. */
    List<OutboxMessage> claim(
            String workerId, Instant now, Instant leaseUntil, int limit);
    void markPublished(String eventId, String workerId, Instant publishedAt);
    void scheduleRetry(
            String eventId, String workerId,
            Instant nextAttemptAt, String safeErrorCode);
    void deadLetter(String eventId, String workerId, String safeErrorCode);
}
```

```java
// example/application/EventPublisher.java
package example.application;

public interface EventPublisher {
    /** Trả về sau khi broker xác nhận đã nhận message. */
    void publish(OutboxMessage message);
}
```

Broker adapter dịch exception của Kafka/RabbitMQ/cloud queue thành lỗi application:

```java
// example/application/RetryablePublishFailure.java
package example.application;

public final class RetryablePublishFailure extends RuntimeException {
    public RetryablePublishFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/PermanentPublishFailure.java
package example.application;

public final class PermanentPublishFailure extends RuntimeException {
    public PermanentPublishFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Không để use case phân tích exception của broker SDK. Adapter quyết định lỗi nào tạm thời và lỗi nào không thể khắc phục; chỉ chuyển mã lỗi an toàn lên application.

### 6.2. Relay use case

```java
// example/application/PublishOutboxBatchInteractor.java
package example.application;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PublishOutboxBatchInteractor {
    private final OutboxRelayStore outbox;
    private final EventPublisher publisher;
    private final Clock clock;
    private final Duration leaseDuration;
    private final Duration initialBackoff;
    private final Duration maxBackoff;
    private final int maxAttempts;

    public PublishOutboxBatchInteractor(
            OutboxRelayStore outbox,
            EventPublisher publisher,
            Clock clock,
            Duration leaseDuration,
            Duration initialBackoff,
            Duration maxBackoff,
            int maxAttempts) {
        this.outbox = Objects.requireNonNull(outbox);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
        this.leaseDuration = Objects.requireNonNull(leaseDuration);
        this.initialBackoff = Objects.requireNonNull(initialBackoff);
        this.maxBackoff = Objects.requireNonNull(maxBackoff);
        if (leaseDuration.isNegative() || leaseDuration.isZero()
                || initialBackoff.isNegative() || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0
                || maxAttempts < 1) {
            throw new IllegalArgumentException("Relay policy không hợp lệ");
        }
        this.maxAttempts = maxAttempts;
    }

    public int publishBatch(String workerId, int limit) {
        if (workerId == null || workerId.isBlank() || limit < 1) {
            throw new IllegalArgumentException("Worker hoặc batch limit không hợp lệ");
        }
        Instant now = clock.instant();
        var messages = outbox.claim(
                workerId, now, now.plus(leaseDuration), limit);
        int published = 0;

        for (OutboxMessage message : messages) {
            try {
                publisher.publish(message);
            } catch (PermanentPublishFailure ex) {
                outbox.deadLetter(
                        message.eventId(), workerId, "PERMANENT_PUBLISH_FAILURE");
                continue;
            } catch (RetryablePublishFailure ex) {
                if (message.attempts() >= maxAttempts) {
                    outbox.deadLetter(
                            message.eventId(), workerId, "MAX_ATTEMPTS_EXCEEDED");
                } else {
                    outbox.scheduleRetry(
                            message.eventId(), workerId,
                            now.plus(backoffFor(message.attempts())),
                            "RETRYABLE_PUBLISH_FAILURE");
                }
                continue;
            }

            // Nếu publish thành công nhưng mark thất bại, lease hết hạn sẽ
            // cho phép gửi lại; consumer phải deduplicate eventId.
            outbox.markPublished(
                    message.eventId(), workerId, clock.instant());
            published++;
        }
        return published;
    }

    private Duration backoffFor(int attempts) {
        Duration delay = initialBackoff;
        for (int i = 1; i < attempts && delay.compareTo(maxBackoff) < 0; i++) {
            if (delay.multipliedBy(2).compareTo(maxBackoff) > 0) {
                return maxBackoff;
            }
            delay = delay.multipliedBy(2);
        }
        return delay.compareTo(maxBackoff) > 0 ? maxBackoff : delay;
    }
}
```

Đây là backoff có giới hạn; production thường bổ sung jitter để nhiều worker không retry đồng loạt, timeout cho broker call, metric và giới hạn batch. `attempts` được tăng khi claim, nên adapter và use case phải thống nhất đây là số lần claim hiện tại.

Chỉ lỗi từ `publisher.publish()` được phân loại retry/dead-letter ở đây. Nếu `markPublished()` thất bại sau khi broker đã nhận event, exception phải nổi lên để vận hành quan sát; lease hết hạn và event có thể được gửi lại. Không đánh dấu published trước broker acknowledgement.

### 6.3. Claim batch an toàn khi có nhiều worker

Với PostgreSQL, adapter có thể claim batch trong transaction ngắn bằng `FOR UPDATE SKIP LOCKED`:

```sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND dead_lettered_at IS NULL
      AND next_attempt_at <= :now
      AND (lease_until IS NULL OR lease_until < :now)
    ORDER BY created_at, event_id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS event
SET lease_owner = :worker_id,
    lease_until = :lease_until,
    attempts = attempts + 1
FROM candidates
WHERE event.event_id = candidates.event_id
RETURNING event.event_id, event.aggregate_id, event.event_type,
          event.payload, event.occurred_at, event.attempts;
```

Transaction claim commit ngay sau câu lệnh. Relay publish sau khi transaction kết thúc; mỗi lần đánh dấu kết quả là một transaction ngắn khác. Điều kiện lease cho phép worker khác tiếp quản khi worker cũ chết.

Các placeholder dạng `:now`, `:batch_size` và `:worker_id` là named parameters do adapter bind (ví dụ `NamedParameterJdbcTemplate`); thay bằng placeholder phù hợp nếu dùng JDBC positional parameters.

Các thao tác hoàn tất cần kiểm tra ownership:

```sql
UPDATE outbox_event
SET published_at = :published_at,
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND lease_owner = :worker_id
  AND published_at IS NULL;
```

Nếu số row cập nhật bằng 0, lease có thể đã hết hạn hoặc event đã được worker khác tiếp quản. Adapter phải báo stale lease; worker cũ không được ghi đè trạng thái mới. `scheduleRetry` cũng cần điều kiện `event_id + lease_owner`, đặt `next_attempt_at` rồi xóa lease. `deadLetter` đặt `dead_lettered_at` và xóa lease theo cùng điều kiện.

Ví dụ cập nhật retry có điều kiện ownership:

```sql
UPDATE outbox_event
SET next_attempt_at = :next_attempt_at,
    last_error_code = :error_code,
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND lease_owner = :worker_id
  AND published_at IS NULL
  AND dead_lettered_at IS NULL;
```

Nếu row count bằng 0, worker đã mất lease và không được ghi đè trạng thái hiện tại.

Lease phải dài hơn timeout publish dự kiến hoặc được gia hạn khi xử lý lâu. Dù vậy, worker chậm vẫn có thể publish trùng sau khi lease hết hạn; idempotency phía consumer vẫn cần thiết.

### 6.4. Retry và dead-letter

- Lỗi tạm thời (broker timeout, unavailable): tăng backoff và thử lại có giới hạn.
- Lỗi không thể khắc phục (event type không được hỗ trợ, payload không hợp lệ): chuyển dead-letter để điều tra.
- Hết số lần thử: giữ event và error code an toàn, phát cảnh báo và cung cấp quy trình replay sau khi sửa nguyên nhân.

Không lưu nguyên exception message tùy ý từ SDK nếu nó có thể chứa credential, endpoint nội bộ hoặc dữ liệu nhạy cảm. Dùng mã lỗi đã chuẩn hóa; log chi tiết đã lọc ở telemetry.

## 7. Consumer cần idempotent

Relay có thể publish một event hai lần nếu broker đã nhận nhưng relay chết trước `markPublished`. Consumer cần lưu event ID đã xử lý cùng business update của nó:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer mở transaction, insert inbox marker theo unique key, rồi mới áp dụng thay đổi nghiệp vụ. Nếu event đã tồn tại, bỏ qua như duplicate. Inbox marker và business write phải commit cùng nhau; nếu không, crash giữa hai thao tác có thể làm mất xử lý hoặc lặp side effect.

Nếu consumer gọi API bên ngoài, transaction database không thể rollback API call. Dùng idempotency key do consumer truyền, outbox thứ hai, saga hoặc giao thức có thể phục hồi.

Broker adapter nên truyền `eventId` trong message header/envelope để consumer deduplicate. Nếu cần giữ thứ tự theo aggregate, dùng `aggregate_id` làm message key/partition key khi broker hỗ trợ; đây là một phần của contract tích hợp, không phải logic của use case đặt hàng.

## 8. Ordering và vận hành

Nhiều worker có thể publish các event của cùng aggregate không đúng thứ tự. Nếu thứ tự là yêu cầu nghiệp vụ:

- Gắn `aggregate_id` và `aggregate_version` vào event.
- Publish theo partition key `aggregate_id` nếu broker hỗ trợ.
- Không claim event version sau khi event trước của cùng aggregate chưa được publish.
- Consumer kiểm tra version và xử lý event đến muộn/trùng theo contract.

Không giả định `created_at` là thứ tự tuyệt đối giữa các transaction đồng thời. Nếu thứ tự quan trọng, dùng version/sequence được tăng nguyên tử trong aggregate transaction.

Theo dõi số event pending/dead-letter, tuổi của event pending lâu nhất, tỷ lệ publish lỗi/retry, thời gian từ commit tới broker acknowledgement, số duplicate và lease hết hạn. Outbox table cần index, retention/archival, giới hạn batch và cảnh báo; không xóa event chưa publish.

## 9. Kiểm thử

### 9.1. Test use case ghi order và event qua cùng unit of work

```java
// example/application/PlaceOrderInteractorTest.java — JUnit 5
package example.application;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderInteractorTest {
    @Test
    void savesOrderAndOutboxEventInsideUnitOfWork() {
        AtomicBoolean inTransaction = new AtomicBoolean();
        AtomicBoolean orderSaved = new AtomicBoolean();
        AtomicBoolean eventSaved = new AtomicBoolean();

        OrderStore orders = order -> {
            assertTrue(inTransaction.get());
            orderSaved.set(true);
        };
        OutboxStore outbox = event -> {
            assertTrue(inTransaction.get());
            assertTrue(orderSaved.get());
            assertEquals("C-1", event.customerId());
            eventSaved.set(true);
        };
        PlaceOrderUnitOfWork unitOfWork = work -> {
            inTransaction.set(true);
            try {
                return work.get();
            } finally {
                inTransaction.set(false);
            }
        };
        var useCase = new PlaceOrderInteractor(
                orders, outbox, unitOfWork,
                Clock.fixed(Instant.parse("2026-12-10T10:00:00Z"),
                        ZoneOffset.UTC));

        String id = useCase.execute(new PlaceOrderCommand("C-1", 25_000));

        assertFalse(id.isBlank());
        assertTrue(orderSaved.get());
        assertTrue(eventSaved.get());
    }

    @Test
    void outboxFailurePropagatesToTransactionBoundary() {
        AtomicBoolean rollbackPathObserved = new AtomicBoolean();
        PlaceOrderUnitOfWork unitOfWork = work -> {
            try {
                return work.get();
            } catch (RuntimeException ex) {
                rollbackPathObserved.set(true);
                throw ex;
            }
        };
        var useCase = new PlaceOrderInteractor(
                order -> {},
                event -> { throw new IllegalStateException("outbox unavailable"); },
                unitOfWork,
                Clock.systemUTC());

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(new PlaceOrderCommand("C-1", 25_000)));
        assertTrue(rollbackPathObserved.get());
    }
}
```

Fake unit of work chỉ xác nhận use case gọi cả hai port trong phạm vi transaction và truyền lỗi ra ngoài. Nó **không chứng minh database rollback thật**. Cần integration test với database/transaction manager thực để xác nhận khi insert outbox thất bại, order cũng không được commit.

### 9.2. Test relay publish, retry và dead-letter

```java
// example/application/PublishOutboxBatchInteractorTest.java — JUnit 5
package example.application;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PublishOutboxBatchInteractorTest {
    private final Instant now = Instant.parse("2026-12-10T10:00:00Z");
    private final OutboxMessage message = new OutboxMessage(
            "evt-1", "order-1", "OrderPlaced", "{}", now, 1);

    @Test
    void publishesThenMarksMessage() {
        boolean[] marked = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void markPublished(String id, String worker, Instant at) {
                marked[0] = true;
            }
        };
        EventPublisher publisher = ignored -> assertFalse(marked[0]);
        assertEquals(1, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(marked[0]);
    }

    @Test
    void schedulesRetryForTransientFailure() {
        boolean[] retried = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void scheduleRetry(
                    String id, String worker, Instant next, String code) {
                retried[0] = true;
                assertEquals("RETRYABLE_PUBLISH_FAILURE", code);
                assertTrue(next.isAfter(now));
            }
        };
        EventPublisher publisher = ignored -> {
            throw new RetryablePublishFailure("broker unavailable", null);
        };
        assertEquals(0, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(retried[0]);
    }

    @Test
    void deadLettersPermanentFailure() {
        boolean[] deadLettered = {false};
        OutboxRelayStore store = new RecordingStore(message) {
            @Override
            public void deadLetter(String id, String worker, String code) {
                deadLettered[0] = true;
            }
        };
        EventPublisher publisher = ignored -> {
            throw new PermanentPublishFailure("unsupported event", null);
        };
        assertEquals(0, relay(store, publisher).publishBatch("worker-1", 10));
        assertTrue(deadLettered[0]);
    }

    private PublishOutboxBatchInteractor relay(
            OutboxRelayStore store, EventPublisher publisher) {
        return new PublishOutboxBatchInteractor(
                store, publisher, Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30), Duration.ofSeconds(2),
                Duration.ofMinutes(1), 5);
    }

    private static class RecordingStore implements OutboxRelayStore {
        private final OutboxMessage message;
        RecordingStore(OutboxMessage message) { this.message = message; }
        public List<OutboxMessage> claim(
                String worker, Instant at, Instant leaseUntil, int limit) {
            return List.of(message);
        }
        public void markPublished(String id, String worker, Instant at) {}
        public void scheduleRetry(
                String id, String worker, Instant next, String code) {}
        public void deadLetter(String id, String worker, String code) {}
    }
}
```

Các test relay xác nhận nhánh điều phối. Adapter claim/lease và unique constraint cần integration test với database thật, đặc biệt khi hai worker claim đồng thời hoặc lease hết hạn.

## 10. Lỗi thiết kế thường gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Commit aggregate rồi publish trực tiếp | Crash giữa hai bước làm mất event | Ghi aggregate và outbox trong cùng transaction |
| Publish trước khi commit database | Consumer thấy dữ liệu chưa tồn tại | Chỉ relay sau commit |
| Publish broker bên trong DB transaction | Giữ lock lâu; broker không rollback theo DB | Commit outbox trước, publish ngoài transaction |
| Đánh dấu published trước broker acknowledgement | Event có thể mất | Mark sau khi broker xác nhận |
| Coi relay là exactly-once | Crash sau publish có thể tạo duplicate | At-least-once + consumer idempotency |
| Dedupe bằng memory | Không an toàn khi nhiều instance/restart | Unique constraint bền vững |
| Không có lease/claim | Nhiều worker gửi cùng row đồng thời | Atomic claim, lease owner và expiry |
| Không có retry/dead-letter | Event lỗi bị kẹt vô hạn | Backoff, giới hạn attempts, cảnh báo và replay |
| Không giữ aggregate version | Event cùng aggregate có thể sai thứ tự | Version/sequence và partition strategy |

## 11. Checklist triển khai

1. Business write và outbox append có cùng database transaction?
2. Application chỉ phụ thuộc output port; serialization và broker SDK nằm ở adapter?
3. Event có ID ổn định, schema/version và payload tối thiểu?
4. Relay claim batch atomically và commit lease trước khi publish?
5. Broker publish diễn ra ngoài database transaction?
6. Chỉ mark published sau acknowledgement và kiểm tra lease owner?
7. Retry có backoff/jitter, max attempts và dead-letter workflow?
8. Consumer deduplicate event ID cùng transaction với business update?
9. Có chiến lược ordering nếu các event cùng aggregate phải tuần tự?
10. Có metric, alert, retention và integration test cho crash/rollback/concurrency?

## 12. Bài tập tự đánh giá

**Bài tập A — Dual write.** Vì sao hai lệnh lưu order và publish event liên tiếp không bảo đảm nhất quán?

*Gợi ý:* Hai hệ thống không chia sẻ transaction; process có thể dừng giữa hai lệnh hoặc một lệnh thất bại.

**Bài tập B — Transaction boundary.** Những thao tác nào phải nằm trong cùng database transaction khi đặt hàng?

*Gợi ý:* Lưu aggregate và append outbox record; broker publish diễn ra sau commit bởi relay.

**Bài tập C — Duplicate.** Broker đã nhận event nhưng relay chết trước khi đánh dấu published. Consumer phải làm gì?

*Gợi ý:* Có thể nhận lại event; dùng event ID làm idempotency key và commit inbox marker cùng business update.

**Bài tập D — Nhiều worker.** Vì sao cần claim/lease và `SKIP LOCKED`?

*Gợi ý:* Ngăn worker cùng claim một row đồng thời; lease cho phép phục hồi khi worker chết.

## 13. Ghi nhớ

**Transactional Outbox gắn business write với ý định publish bằng một database transaction.** Use case lưu aggregate và event qua hai output port trong cùng unit of work; relay claim event đã commit, publish ngoài transaction rồi đánh dấu thành công hoặc lên lịch retry.

Thiết kế này tránh mất event giữa database và broker nhưng chấp nhận duplicate khi relay crash ở thời điểm không chắc chắn. Vì vậy cần event ID ổn định, consumer idempotent, lease/retry/dead-letter, kiểm soát ordering khi cần và integration test với database thật. Application giữ hợp đồng nghiệp vụ; database và broker được nối ở các adapter theo Dependency Rule.
