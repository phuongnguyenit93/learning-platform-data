# Ghi nhận sự kiện miền mà không để entity biết message broker

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt domain event với message của broker.
- Tạo sự kiện từ hành vi nghiệp vụ của aggregate bằng kiểu dữ liệu thuần.
- Lưu trạng thái aggregate và outbox record trong cùng transaction.
- Phát sự kiện sau commit bằng relay adapter, không gọi broker từ entity.
- Xử lý giao message lặp bằng idempotent consumer và kiểm thử ranh giới này.

## 1. Domain event là sự kiện nghiệp vụ đã xảy ra

Domain event diễn đạt một sự thật trong miền: đơn hàng đã được đặt, tài khoản đã bị khóa, hoặc đăng ký đã được xác nhận. Nó trả lời **điều gì đã xảy ra**, không mô tả cách hệ thống gửi thông tin.

Ví dụ:

- Domain event: OrderPlaced — đơn hàng đã được đặt.
- Broker message: payload JSON gửi lên topic orders.v1.
- Transport metadata: partition, offset, delivery tag, retry count.

Entity có thể tạo domain event nhưng không cần biết Kafka, RabbitMQ, topic, queue, JSON serializer hay credential. Những chi tiết đó thuộc adapter.

Không phát event chỉ vì một method được gọi. Event phải phản ánh **chuyển đổi nghiệp vụ đã được chấp nhận**. Nếu đơn hàng bị từ chối do hết hàng, không tạo OrderPlaced.

## 2. Event thuần và aggregate

Domain event là kiểu bất biến, mang dữ liệu cần để hiểu sự kiện tại thời điểm nó xảy ra. Không nhúng entity ORM, HTTP request, broker headers hoặc SDK object vào event.

~~~java
// domain/DomainEvent.java
package example.domain;

import java.time.Instant;

public interface DomainEvent {
    String eventId();
    Instant occurredAt();
}
~~~

~~~java
// domain/OrderPlaced.java
package example.domain;

import java.time.Instant;

public record OrderPlaced(
    String eventId,
    String orderId,
    String customerId,
    long totalMinor,
    String currency,
    Instant occurredAt
) implements DomainEvent {
    public OrderPlaced {
        if (eventId == null || eventId.isBlank()
            || orderId == null || orderId.isBlank()
            || customerId == null || customerId.isBlank()
            || totalMinor <= 0 || currency == null || currency.isBlank()
            || occurredAt == null) {
            throw new IllegalArgumentException("INVALID_ORDER_PLACED_EVENT");
        }
    }
}
~~~

~~~java
// domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, PLACED, CANCELLED }

    private final String id;
    private final String customerId;
    private final long totalMinor;
    private final String currency;
    private Status status;

    public Order(
        String id, String customerId,
        long totalMinor, String currency
    ) {
        if (id == null || id.isBlank()
            || customerId == null || customerId.isBlank()
            || totalMinor <= 0 || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        this.id = id;
        this.customerId = customerId;
        this.totalMinor = totalMinor;
        this.currency = currency;
        this.status = Status.DRAFT;
    }

    public OrderPlaced place(String eventId, Instant now) {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("ORDER_NOT_DRAFT");
        }
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("EVENT_ID_REQUIRED");
        }
        Objects.requireNonNull(now);
        status = Status.PLACED;
        return new OrderPlaced(
            eventId, id, customerId, totalMinor, currency, now
        );
    }

    public String id() { return id; }
    public String customerId() { return customerId; }
    public long totalMinor() { return totalMinor; }
    public String currency() { return currency; }
    public Status status() { return status; }
}
~~~

Aggregate chỉ tạo OrderPlaced sau khi kiểm tra trạng thái và chuyển sang PLACED. Event chứa snapshot dữ liệu cần thiết, không chứa tham chiếu tới Order đang thay đổi.

Event ID và thời điểm được truyền vào từ application qua dependency thuần (ID source và Clock). Entity không tự gọi UUID.randomUUID(), đọc system clock hoặc truy cập container; nhờ đó test có thể xác định trước ID và thời gian.

## 3. Lưu aggregate và event một cách nguyên tử

Nếu use case lưu đơn hàng vào database rồi gọi broker trực tiếp, hai hệ thống không cùng transaction:

1. Database commit thành công.
2. Broker tạm ngừng hoạt động.
3. Use case lỗi trước khi publish.
4. Đơn hàng tồn tại nhưng event đã mất.

Nếu publish trước rồi database rollback, consumer có thể nhận một sự kiện cho đơn hàng chưa từng được commit.

**Transactional outbox** giải quyết khoảng trống này: lưu aggregate và bản ghi outbox trong cùng transaction database. Một worker độc lập đọc outbox và gửi message sau commit.

~~~mermaid
flowchart LR
    UC["PlaceOrder use case"] --> PORT["OrderPersistence port"]
    PORT --> TX["DB transaction"]
    TX --> ORD[("orders table")]
    TX --> OUT[("outbox table")]
    RELAY["Outbox relay adapter"] --> OUT
    RELAY --> BROKER[("Message broker")]
    BROKER --> CONSUMER["Consumer adapter"]
~~~

~~~java
// application/OrderPersistence.java
package example.application;

import example.domain.DomainEvent;
import example.domain.Order;

public interface OrderPersistence {
    // Contract: aggregate và event được commit cùng một transaction.
    void saveAndEnqueue(Order order, DomainEvent event);
}
~~~

Port thể hiện hậu điều kiện mà use case cần. Implementation ở persistence adapter có thể ghi orders và outbox trong cùng transaction JDBC/JPA. Application không biết tên bảng, JSON schema, broker hoặc cách relay hoạt động.

~~~java
// adapter/persistence/TransactionalOrderPersistence.java
// Ví dụ minh họa: hai DAO phải dùng cùng DataSource/transaction manager.
@Transactional
public void saveAndEnqueue(Order order, DomainEvent event) {
    orderRows.insert(
        order.id(), order.customerId(), order.totalMinor(),
        order.currency(), order.status().name()
    );
    outboxRows.insert(
        event.eventId(), eventTypes.externalName(event),
        1, serializer.serialize(event)
    );
}
~~~

Đây là adapter code; annotation transaction, DAO và serializer không được chuyển vào domain/application. Nếu lần insert outbox thất bại, exception phải làm rollback cả lần insert order. Trong triển khai thật, ánh xạ event type bằng registry/schema đã quản lý, không phụ thuộc tên class Java.

## 4. Use case tạo event, không publish event

~~~java
// application/PlaceOrder.java
package example.application;

import example.domain.Order;
import java.time.Clock;
import java.util.Objects;

public final class PlaceOrder {
    private final OrderPersistence persistence;
    private final EventIdSource eventIds;
    private final Clock clock;

    public PlaceOrder(
        OrderPersistence persistence, EventIdSource eventIds, Clock clock
    ) {
        this.persistence = Objects.requireNonNull(persistence);
        this.eventIds = Objects.requireNonNull(eventIds);
        this.clock = Objects.requireNonNull(clock);
    }

    public void execute(PlaceOrderCommand command) {
        Order order = new Order(
            command.orderId(), command.customerId(),
            command.totalMinor(), command.currency()
        );
        var event = order.place(eventIds.nextId(), clock.instant());
        persistence.saveAndEnqueue(order, event);
    }
}
~~~

~~~java
// application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(
    String orderId, String customerId,
    long totalMinor, String currency
) {}
~~~

~~~java
// application/EventIdSource.java
package example.application;

public interface EventIdSource {
    String nextId();
}
~~~

PlaceOrderCommand là input DTO thuần của application. Use case gọi một output port với aggregate và event. Nó không inject KafkaTemplate, RabbitTemplate hay ApplicationEventPublisher.

Contract saveAndEnqueue phải thật sự nguyên tử. Nếu adapter chỉ ghi aggregate rồi ghi outbox bằng hai transaction riêng, thiết kế vẫn có lỗ hổng mất event. Kiểm thử integration cần xác minh rollback cả hai khi một trong hai thao tác thất bại.

## 5. Outbox relay và message mapping nằm ở adapter

Outbox row thường lưu event ID ổn định, loại event, payload đã serialize, thời điểm tạo, số lần thử và trạng thái gửi. Serializer và schema broker thuộc adapter; domain event vẫn là kiểu thuần.

Relay thực hiện:

1. Claim một nhóm outbox row bằng lock/lease để nhiều worker không xử lý cùng lúc.
2. Chuyển domain event data thành message envelope và publish.
3. Khi broker xác nhận, đánh dấu row đã gửi.
4. Khi lỗi tạm thời, lên lịch retry có backoff; khi lỗi vĩnh viễn, đưa vào trạng thái cần can thiệp/dead-letter.

~~~java
// Adapter pseudocode, không phải domain code.
var rows = outbox.claimBatch(workerId, leaseDuration);
for (var row : rows) {
    try {
        broker.publish(
            row.eventId(),
            row.destination(),
            serializer.toMessage(row)
        );
        outbox.markPublished(row.eventId());
    } catch (TransientBrokerFailure ex) {
        outbox.scheduleRetry(
            row.eventId(), retryPolicy.nextAttempt(row.attempts())
        );
    }
}
~~~

Relay có thể publish thành công rồi chết trước khi đánh dấu row đã gửi. Lần chạy sau sẽ publish lại cùng event ID. Vì vậy outbox thường cung cấp **at-least-once delivery**, không tự bảo đảm exactly-once.

Message envelope có thể chứa event ID, event type, schema version, occurredAt và payload. Không dùng broker offset làm event ID nghiệp vụ: offset thuộc một partition/topic cụ thể và thay đổi theo lần publish.

## 6. Consumer phải xử lý message lặp an toàn

Broker có thể giao lại message khi consumer đã xử lý nhưng chưa ACK, hoặc khi worker restart. Consumer nên dùng event ID làm khóa deduplication. Bản ghi inbox và thay đổi projection/business state phải được commit cùng transaction nội bộ.

~~~java
// application/OrderProjection.java
package example.application;

public interface OrderProjection {
    // Atomically: nếu eventId đã xử lý thì không áp dụng lại;
    // nếu chưa, cập nhật projection và ghi inbox marker cùng transaction.
    boolean applyPlacedOnce(String eventId, String orderId, String customerId);
}
~~~

~~~java
// adapter/messaging/OrderPlacedMessage.java
package example.adapter.messaging;

public record OrderPlacedMessage(
    String eventId, String orderId, String customerId,
    long totalMinor, String currency, int schemaVersion
) {}
~~~

~~~java
// adapter/messaging/OrderPlacedConsumer.java
package example.adapter.messaging;

import example.application.OrderProjection;

public final class OrderPlacedConsumer {
    private final OrderProjection projection;

    public OrderPlacedConsumer(OrderProjection projection) {
        this.projection = projection;
    }

    public void onMessage(OrderPlacedMessage message) {
        projection.applyPlacedOnce(
            message.eventId(), message.orderId(), message.customerId()
        );
        // ACK chỉ sau khi transaction xử lý hoàn tất thành công.
    }
}
~~~

OrderPlacedMessage là DTO transport do adapter sở hữu; adapter giải mã và xác thực schema trước khi gọi application port. Unique constraint trên inbox.event_id bảo vệ cả trường hợp hai consumer xử lý đồng thời. Nếu projection update thất bại, inbox marker phải rollback để broker có thể giao lại.

Nếu consumer cần gọi một dịch vụ ngoài (ví dụ gửi email), không đánh dấu inbox hoàn tất rồi gọi email trong cùng transaction database và giả định hai hệ thống nguyên tử. Hãy ghi một outbox khác trong transaction consumer; worker gửi email với idempotency key ổn định hoặc cơ chế dedup của provider.

## 7. Hợp đồng sự kiện cần ổn định

- **Tên event ở ngôn ngữ nghiệp vụ:** OrderPlaced, không đặt theo tên class ORM hoặc tên topic.
- **Payload tối thiểu:** chỉ mang dữ liệu consumer cần; tránh phát thông tin cá nhân/nhạy cảm nếu không cần thiết.
- **Schema version:** khi đổi cấu trúc, xác định tương thích ngược và cách consumer đọc version cũ.
- **Thứ tự:** broker chỉ đảm bảo ordering trong phạm vi nhất định (thường partition/key); nếu thứ tự theo aggregate quan trọng, dùng aggregate ID làm message key và có sequence/version.
- **Event bất biến:** event mô tả sự thật đã xảy ra; không sửa event cũ để phản ánh trạng thái mới.
- **Không phát object nội bộ:** adapter ánh xạ domain event thành envelope công khai, không serialize thẳng entity hoặc lazy proxy.

Event là sự thật đã xảy ra; command là yêu cầu thực hiện điều gì đó. Không đặt tên một yêu cầu chưa được chấp nhận thành OrderPlaced. Nếu cần thông báo yêu cầu đặt hàng, đó là PlaceOrderRequested và có semantics khác.

## 8. Kiểm thử các ranh giới quan trọng

### Domain test

~~~java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
@Test
void placingDraftOrderCreatesDomainEvent() {
    var order = new Order("o-1", "c-1", 2500, "VND");

    var event = order.place(
        "evt-1", Instant.parse("2026-12-10T10:00:00Z")
    );

    assertEquals("o-1", event.orderId());
    assertEquals("evt-1", event.eventId());
    assertEquals(Order.Status.PLACED, order.status());
}

@Test
void placingAlreadyPlacedOrderDoesNotCreateAnotherEvent() {
    var order = new Order("o-1", "c-1", 2500, "VND");
    order.place("evt-1", Instant.EPOCH);

    assertThrows(
        IllegalStateException.class,
        () -> order.place("evt-2", Instant.EPOCH)
    );
}
}
~~~

### Application test

Dùng fake OrderPersistence để xác minh use case gọi saveAndEnqueue đúng một lần với aggregate PLACED và event cùng order ID. Khi domain từ chối chuyển trạng thái, port không được gọi.

### Integration test bắt buộc

| Tình huống | Bằng chứng |
| --- | --- |
| Lưu aggregate thành công | Order và outbox row cùng tồn tại sau commit |
| Ghi outbox lỗi | Order rollback, không có trạng thái nửa vời |
| Relay publish rồi crash trước mark | Lần sau gửi lại cùng event ID |
| Consumer nhận cùng event hai lần | Projection chỉ cập nhật một lần |
| Hai consumer xử lý đồng thời | Inbox unique constraint chỉ cho một lần áp dụng |
| Consumer lỗi giữa xử lý | Inbox marker và projection cùng rollback |

Mock broker có thể kiểm tra adapter gọi đúng API, nhưng không chứng minh delivery guarantee, ACK timing hoặc transaction thật. Dùng database/broker test environment phù hợp cho các ca tích hợp.

## 9. Lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Entity gọi KafkaTemplate/RabbitTemplate | Domain phụ thuộc broker và có side effect trong entity | Entity trả domain event; adapter phát message |
| Publish trước khi database commit | Consumer thấy event cho dữ liệu chưa commit | Transactional outbox |
| Ghi database rồi publish trực tiếp | Có thể mất event khi broker lỗi | Outbox trong cùng transaction |
| Tin rằng broker exactly-once giải quyết mọi thứ | Side effect ở database/provider vẫn có thể lặp | Inbox/dedup và idempotent side effect |
| Serialize entity ORM trực tiếp | Lộ schema nội bộ, lazy loading và coupling | Map event sang message DTO versioned |
| Dùng broker offset làm event ID | Không ổn định qua topic/partition | Event ID bền vững trong outbox |

## Ghi nhớ

**Aggregate ghi nhận sự kiện miền; persistence adapter lưu sự kiện cùng trạng thái; relay adapter chuyển sự kiện thành message và gửi broker.** Entity không biết broker tồn tại. Outbox bảo vệ khoảng trống giữa commit database và publish; inbox/idempotency bảo vệ consumer trước delivery lặp.

Thiết kế này thường cung cấp at-least-once delivery với business processing idempotent. Hãy kiểm thử rollback, relay redelivery và consumer dedup trên hạ tầng thật; không tuyên bố exactly-once chỉ dựa vào một cờ ACK hoặc transaction database.
