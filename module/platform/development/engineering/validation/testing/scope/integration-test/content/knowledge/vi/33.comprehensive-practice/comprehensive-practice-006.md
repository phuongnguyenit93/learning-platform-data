# Kiểm chứng producer, broker, consumer và tác dụng phụ cuối cùng

## 1. Bài thực hành tổng hợp kiểm thử luồng sự kiện, không chỉ kiểm tra một lần gọi hàm

Trong chương **Thực hành tổng hợp** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ta kết hợp JUnit, Spring TestContext, Testcontainers, fixture, transaction, message broker và cơ chế cô lập dữ liệu để kiểm chứng một luồng liên hệ nhiều thành phần. Mục tiêu không phải viết thêm một bài unit test cho `KafkaTemplate`, mà chứng minh từ lúc hệ thống tạo sự kiện đến khi consumer xử lý và **tác dụng phụ nghiệp vụ cuối cùng** đã được commit.

Xét chức năng **xác nhận đơn hàng và cộng điểm thưởng**:

```text
POST /orders/{orderId}/confirm
           |
           v
OrderConfirmationService
           |
           v
PostgreSQL transaction
   orders: NEW -> CONFIRMED
   order_outbox: OrderConfirmed(eventId, orderId, customerId, points)
           |
           | COMMIT
           v
OutboxPublisher -- KafkaTemplate.send() --> Kafka broker
                                              |
                                        order.confirmed topic
                                              |
                                              v
                                     @KafkaListener consumer
                                              |
                                       PostgreSQL transaction
                                       points_ledger INSERT
                                       customers.points_balance += points
                                              |
                                              v
                                 Committed business side effect
```

Đây là **integration test xuyên nhiều ranh giới**. Kết quả đúng không thể được suy ra từ riêng `producer.send()` trả một future thành công: broker có thể nhận record nhưng consumer sai deserializer, đọc sai topic, ném lỗi hoặc ghi DB không commit. Tương tự, `verify(listener).on(...)` chỉ cho thấy một lời gọi Java khi listener bị mock, không chứng minh event đã đi qua Kafka thật.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Định nghĩa hợp đồng xuyên suốt **producer → broker → consumer → side effect** và oracle ở từng hop.
2. Chạy PostgreSQL và Kafka thật qua Testcontainers, nối Spring TestContext bằng dynamic properties.
3. Giữ đường ghi DB, serialize JSON, publish và `@KafkaListener` thật; chỉ điều khiển các boundary bên ngoài khi cần.
4. Tạo fixture và correlation ID riêng, chờ side effect bằng điều kiện **đã commit** thay vì `Thread.sleep`.
5. Kiểm chứng duplicate/redelivery không cộng điểm hai lần, phân biệt message attempt với logical effect.
6. Tạo lỗi có chủ đích để kiểm tra transaction rollback, retry/DLT và hành vi khi broker ACK nhưng DB chưa cập nhật trạng thái outbox.
7. Ghi bằng chứng Kafka record metadata, offsets, message identity, database rows và trạng thái cuối.
8. Tổ chức suite ổn định khi CI chạy riêng, chạy toàn bộ, đảo thứ tự hoặc chạy song song.

### 1.2. Phạm vi được chứng minh và chưa được chứng minh

| Đường đi | Giữ thật trong test | Có thể kết luận |
| --- | --- | --- |
| Order service → PostgreSQL | Spring bean, JDBC, transaction, migration | Đơn hàng và outbox commit cùng transaction. |
| Outbox publisher → Kafka | `KafkaTemplate`, JSON serializer, Kafka Testcontainers | Broker chấp nhận record ở topic/partition/offset phù hợp. |
| Kafka → listener | Broker, group/offset, deserializer, Spring Kafka listener container | Ứng dụng thật có thể nhận và xử lý record được phát. |
| Listener → PostgreSQL | Transaction, unique constraint, SQL update | Ledger và số dư điểm được cập nhật đúng, không nhân đôi theo key. |
| Final HTTP notification (mở rộng) | HTTP client thật tới fake HTTP server | Request method/path/header/JSON theo contract của adapter. |
| Production Kafka cluster/cloud provider | Không chạy trong test local | Chưa chứng minh ACL, network topology, multi-broker failover, provider policy hoặc latency production. |

**Bài test không tự chứng minh “exactly once toàn hệ thống”.** Kafka, database và HTTP provider có transaction boundary riêng. Ta thiết kế **at-least-once delivery + consumer idempotency**, dùng outbox để tránh mất ý định phát event khi commit DB và chấp nhận có thể phải gửi lại cùng event.

## 2. Hợp đồng nghiệp vụ và điều kiện chấp nhận

Giả định một đơn hàng `NEW` có `loyalty_points=40`, thuộc khách hàng C có `points_balance=100`.

```text
Given
  customer C: balance = 100
  order O: status = NEW, loyalty_points = 40
  chưa có outbox/ledger cho order O

When
  confirm(O)
  publish committed outbox event E to Kafka
  consumer receives E and applies loyalty points

Then
  orders[O].status = CONFIRMED
  order_outbox contains exactly one intent E for O
  Kafka broker accepted a record with eventId E / key O
  points_ledger contains exactly one row for E and O
  customers[C].points_balance = 140

And when E is delivered again
  points_ledger still contains exactly one row for O
  balance remains 140 (not 180)
```

### 2.1. Business invariants

| Bất biến | Cơ chế bảo vệ | Oracle |
| --- | --- | --- |
| Một đơn hàng không được confirm hai lần theo cùng workflow | `orders.status` + khóa/conditional update | Một `order_outbox` row theo order ID. |
| DB confirm và outbox intent nguyên tử | Cùng local DB transaction | Rollback cả hai nếu ghi outbox lỗi. |
| Event identity ổn định qua resend | `event_id` lưu trong outbox | Record gửi lại vẫn có cùng `eventId`. |
| Mỗi order chỉ được cộng điểm một lần | `points_ledger.event_id` và `order_id` unique | Một ledger row, balance tăng một lần. |
| Consumer ghi ledger và balance cùng commit | Local transaction | Nếu update balance lỗi thì ledger rollback. |
| Kafka offset không được coi là bằng chứng DB commit nếu listener sai | Transaction/callback/error handling | Query DB đã commit, kiểm tra offset/attempt riêng. |
| Mỗi test chỉ đọc row nó sở hữu | UUID order/customer/event riêng | Assert theo IDs, không count toàn bảng. |

Nếu sản phẩm cho phép nhiều lần thưởng điểm cho cùng order theo các **loại thưởng khác nhau**, unique key phải gồm business operation type. Bài này giả định chỉ một operation `ORDER_CONFIRMED_REWARD` trên mỗi order.

### 2.2. Đơn vị cần quan sát

- **Đơn hàng**: state của source aggregate.
- **Outbox intent**: sự kiện cần phát đã commit, kèm event ID ổn định.
- **Kafka record**: topic, partition, offset, key và JSON payload.
- **Consumer processing**: listener thật, offset group, lỗi deserialize/handler.
- **Ledger**: chứng từ ghi nhận điểm một lần.
- **Số dư**: business effect cuối cùng nhìn thấy sau commit.
- **Event phụ**: notification outbox hoặc HTTP request nếu mở rộng.

Đừng chỉ assert `KafkaTemplate.send` không ném exception hoặc số record trong topic lớn hơn 0. Các assertion đó có thể pass dù consumer ghi sai số dư hoặc ghi cho khách hàng khác.

## 3. Thiết kế đường đi: ranh giới transaction và kịch bản crash

```mermaid
sequenceDiagram
    actor U as Test / API client
    participant S as Order service
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Kafka listener
    U->>S: confirm(orderId)
    S->>DB: BEGIN; update order + insert outbox
    DB-->>S: COMMIT
    S-->>U: eventId
    U->>P: publishOne(eventId)
    P->>DB: Read committed outbox row
    P->>K: send(key=orderId, payload=E)
    K-->>P: RecordMetadata(topic, partition, offset)
    P->>DB: Mark outbox published
    K->>C: Deliver E (may redeliver)
    C->>DB: BEGIN; insert ledger if new + add points
    DB-->>C: COMMIT
    C-->>K: Listener completed; offset may commit
    U->>DB: Await ledger + balance
    DB-->>U: Ledger count=1, balance=140
```

### 3.1. Tại sao dùng transactional outbox?

Nếu `OrderConfirmationService` cập nhật order rồi gọi trực tiếp Kafka trước khi transaction commit:

```text
DB BEGIN
orders.status = CONFIRMED
Kafka send(E) succeeds
DB ROLLBACK

=> Consumer có thể cộng điểm cho order chưa được confirm trong DB.
```

Nếu commit DB xong rồi mới gửi Kafka không có outbox:

```text
DB COMMIT
Process crashes before Kafka send(E)

=> Order đã confirm, nhưng không còn dấu vết bền vững rằng E cần được phát.
```

Với outbox, local transaction commit cả order + ý định phát event. Một worker riêng gửi event đã commit tới broker. Sau khi Kafka ACK, worker mới mark published. Điều này giảm nguy cơ **mất event**, nhưng có cửa sổ duplicate nếu process crash **sau Kafka ACK nhưng trước marker**.

### 3.2. Các điểm dừng cần kiểm thử

| Điểm dừng/lỗi | Trạng thái DB/Kafka mong đợi | Điều phải kiểm tra |
| --- | --- | --- |
| Lỗi trước DB commit | Không order confirmed / không outbox | Không có points effect. |
| DB commit, publisher chưa chạy | Order CONFIRMED, outbox pending, Kafka chưa có event tương ứng | Hệ thống có thể resume publish. |
| Kafka send fail | Outbox vẫn pending | Không mark published sai. |
| Kafka ACK, marker update fail | Có thể gửi lại E | Consumer phải idempotent. |
| Listener ghi ledger rồi DB update fail | Transaction rollback ledger + balance | Offset/error policy dẫn đến retry/DLT rõ ràng. |
| Listener commit DB rồi crash trước offset commit | Kafka có thể redeliver E | Không cộng điểm lần hai. |
| Poison payload/unsupported schema | Không sửa DB sai | Retry/DLT/monitoring theo policy. |

**Không** dựa vào việc Kafka “đảm bảo exactly-once” để bỏ DB idempotency: Kafka transactions/exactly-once processing có phạm vi riêng, không tự làm PostgreSQL và provider HTTP commit nguyên tử.

## 4. Schema PostgreSQL thật: nơi đặt các bất biến cuối cùng

Giả sử migration được quản lý bởi Flyway/Liquibase trong ứng dụng. Các bảng tối thiểu:

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    points_balance BIGINT NOT NULL DEFAULT 0
        CHECK (points_balance >= 0)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    loyalty_points BIGINT NOT NULL CHECK (loyalty_points > 0)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    awarded_points BIGINT NOT NULL CHECK (awarded_points > 0),
    schema_version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_order_outbox_pending
    ON order_outbox (created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE points_ledger (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    delta_points BIGINT NOT NULL CHECK (delta_points > 0),
    applied_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_points_ledger_customer
    ON points_ledger (customer_id, applied_at, event_id);
```

### 4.1. Ranh giới dữ liệu

- `order_outbox.order_id UNIQUE`: một business event confirm cho mỗi order theo bài toán.
- `points_ledger.event_id PRIMARY KEY`: redelivery cùng event ID không tạo thêm ledger.
- `points_ledger.order_id UNIQUE`: event ID khác cho cùng order cũng không cộng điểm lần nữa.
- `points_balance` được cộng bằng SQL atomic update, không đọc số dư stale rồi ghi literal.
- Foreign keys/constraints chạy trên PostgreSQL thật, không mock.
- `TIMESTAMPTZ` lưu mốc tuyệt đối, không tự biểu diễn timezone business ban đầu.

### 4.2. Điều unique constraint không tự nói được

Nếu một event ID đã xử lý được phát lại nhưng payload thay `customerId` hoặc `awardedPoints`, câu `ON CONFLICT DO NOTHING` sẽ bỏ qua insert mà không tự báo **payload mâu thuẫn**. Production nên đối chiếu bản ghi cũ với event trùng, hoặc kiểm tra hash/operation identity và phát cảnh báo khi mâu thuẫn; đừng coi mọi duplicate key là hợp lệ.

### 4.3. Test schema phải dùng migration thật

Không thay schema production bằng `spring.jpa.hibernate.ddl-auto=create-drop` cho integration test rồi tuyên bố đã kiểm chứng unique constraints/foreign keys/index thật. Suite cần chạy migrations tương tự production trong PostgreSQL Testcontainers, chứ không tạo một schema rút gọn chỉ chứa các bảng làm test xanh.

**Thận trọng:** schema tối thiểu trên chỉ phục vụ bài thực hành. Hệ thống thực có thể thêm tenant_id, order_version, claim lease, retry count, error state và optimistic locking. Các field ấy phải tham gia key/guard/fixture nếu hợp đồng multi-tenant hoặc retry workflow yêu cầu.

## 5. Event contract: có identity, version và dữ liệu đủ xử lý

Dùng một record Java 17+, cùng contract JSON cho producer/consumer:

```java
package com.example.orders.events;

import java.util.UUID;

public record OrderConfirmedEvent(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        long awardedPoints,
        int schemaVersion
) {}
```

Ví dụ JSON trên wire:

```json
{
  "eventId": "37f842d0-5005-4c07-b448-7c8c8ad687bc",
  "orderId": "a66b1665-43a5-45d8-9950-b4870e735fe9",
  "customerId": "fa983cde-b1d5-40db-a29d-b6de4628b3e5",
  "awardedPoints": 40,
  "schemaVersion": 1
}
```

### 5.1. Event identity khác business aggregate identity

`eventId` định danh một sự kiện logic và cần giữ nguyên khi resend từ outbox. `orderId` dùng làm Kafka key để các events của cùng aggregate có cơ hội được đặt cùng partition khi partitioner/config không đổi. Điều này **không** tự bảo đảm global ordering trên mọi partitions.

### 5.2. Version tránh “consumer vẫn compile nhưng không còn hiểu payload”

`schemaVersion` giúp consumer chủ động từ chối event chưa hỗ trợ hoặc route tới quy tắc migration/upcast; không mặc định cứ JSON deserialize được là semantics đúng. Test nên assert version và các field bắt buộc trên bản ghi Kafka, không chỉ `eventId`.

### 5.3. Tái gửi phải tái gửi cùng identity/payload

Publisher đọc event đã lưu trong outbox và xây lại payload xác định từ row. Nó không gọi API ngoài để tính lại số điểm vào thời điểm retry; nếu business config đổi từ 40 lên 50, một logical event cũ vẫn phải mang 40. Nếu cần thay đổi kết quả kinh doanh, tạo một **event nghiệp vụ mới** được kiểm soát, không sửa ý nghĩa của event ID cũ.

## 6. Producer-side business service: cập nhật order và ghi outbox trong một transaction

Implementation bằng Spring JDBC để quan sát rõ SQL:

```java
package com.example.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private record EligibleOrder(UUID customerId, long points) {}

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public OrderConfirmationService(
            JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public UUID confirm(UUID orderId) {
        List<EligibleOrder> matches = jdbc.query("""
                SELECT customer_id, loyalty_points
                FROM orders
                WHERE id = ? AND status = 'NEW'
                FOR UPDATE
                """,
                (rs, row) -> new EligibleOrder(
                        rs.getObject("customer_id", UUID.class),
                        rs.getLong("loyalty_points")),
                orderId);

        if (matches.size() != 1) {
            throw new IllegalStateException(
                    "Order is missing or not NEW");
        }

        EligibleOrder current = matches.get(0);
        int changed = jdbc.update("""
                UPDATE orders
                SET status = 'CONFIRMED'
                WHERE id = ? AND status = 'NEW'
                """, orderId);
        if (changed != 1) {
            throw new IllegalStateException(
                    "Concurrent order state change");
        }

        UUID eventId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO order_outbox (
                    event_id, order_id, customer_id,
                    awarded_points, schema_version,
                    created_at, published_at)
                VALUES (?, ?, ?, ?, 1, ?, NULL)
                """,
                eventId,
                orderId,
                current.customerId(),
                current.points(),
                Timestamp.from(clock.instant()));

        return eventId;
    }
}
```

### 6.1. Điều service bảo đảm

- `SELECT ... FOR UPDATE` và `UPDATE` chạy trong **cùng transaction**, không mất lock giữa đọc và ghi.
- Giao dịch thứ hai cùng confirm một order sẽ phải chờ lock/nhìn lại status theo PostgreSQL semantics; không có hai successful confirmations của một `NEW` order.
- Update order và insert outbox cùng commit/rollback.
- Event ID sinh **một lần khi tạo outbox**, không sinh lại ở mỗi lần publish.
- `Clock` là dependency riêng; test có thể dùng `Clock.fixed` để ổn định timestamp mà vẫn giữ SQL thật.

### 6.2. Phải gọi qua Spring proxy

Với Spring transaction management dạng proxy, gọi `confirm` trực tiếp qua injected Spring bean từ test/controller/bean khác mới đi qua advice phù hợp; self-invocation trong cùng object có thể bypass proxy. Test fault rollback phải xác minh **dữ liệu đã commit**, không dựa vào sự hiện diện của annotation.

### 6.3. Cách thử atomicity khi outbox insert lỗi

Tạo fault có chủ đích làm insert outbox bị constraint violation **sau khi order status đã update**. Đợi method ném exception, sau đó query bằng connection/transaction độc lập:

```text
order.status must still be NEW
order_outbox row for O must not exist
points_ledger row for O must not exist
customers.points_balance must be unchanged
```

Nếu test bọc một outer `@Transactional` rồi rollback toàn bộ ở cuối, nó có thể che lỗi service dùng transaction propagation sai. Để kiểm tra atomicity của production service, fixture và observation phải nằm ngoài outer test transaction.

## 7. Producer thực: gửi Kafka record từ outbox đã commit

Publisher dùng `KafkaTemplate` thật và đợi broker ACK trước khi đánh dấu published:

```java
package com.example.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import com.example.orders.events.OrderConfirmedEvent;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Component;

@Component
public class OrderOutboxPublisher {

    private record OutboxRow(
            UUID eventId, UUID orderId,
            UUID customerId, long points, int schemaVersion) {}

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, OrderConfirmedEvent> kafka;
    private final Clock clock;
    private final String topic;

    public OrderOutboxPublisher(
            JdbcTemplate jdbc,
            KafkaTemplate<String, OrderConfirmedEvent> kafka,
            Clock clock,
            @Value("${app.order-events-topic}") String topic) {
        this.jdbc = jdbc;
        this.kafka = kafka;
        this.clock = clock;
        this.topic = topic;
    }

    public RecordMetadata publishOne(UUID eventId) {
        List<OutboxRow> rows = jdbc.query("""
                SELECT event_id, order_id, customer_id,
                       awarded_points, schema_version
                FROM order_outbox
                WHERE event_id = ?
                """,
                (rs, row) -> new OutboxRow(
                        rs.getObject("event_id", UUID.class),
                        rs.getObject("order_id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getLong("awarded_points"),
                        rs.getInt("schema_version")),
                eventId);
        if (rows.size() != 1) {
            throw new IllegalArgumentException(
                    "Outbox event does not exist");
        }

        OutboxRow item = rows.get(0);
        OrderConfirmedEvent payload = new OrderConfirmedEvent(
                item.eventId(), item.orderId(),
                item.customerId(), item.points(),
                item.schemaVersion());

        RecordMetadata brokerAck;
        try {
            SendResult<String, OrderConfirmedEvent> ack =
                    kafka.send(
                            topic,
                            item.orderId().toString(),
                            payload)
                    .get(10, TimeUnit.SECONDS);
            brokerAck = ack.getRecordMetadata();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while publishing", e);
        } catch (ExecutionException | TimeoutException e) {
            throw new IllegalStateException(
                    "Kafka publish has no confirmed ACK", e);
        }

        jdbc.update("""
                UPDATE order_outbox
                SET published_at = ?
                WHERE event_id = ?
                  AND published_at IS NULL
                """,
                Timestamp.from(clock.instant()), eventId);

        return brokerAck;
    }
}
```

**Điểm phải nắm:** hàm trên **không dùng `@Transactional` bao quanh send + mark**. Hai hệ thống không có một local transaction chung. Nếu Kafka send thành công nhưng update marker lỗi, event vẫn có thể tồn tại ở broker; lần sau resend cùng `eventId` là hợp lệ và consumer phải deduplicate.

### 7.1. Producer ACK chứng minh được gì?

`RecordMetadata` chứa topic, partition và offset được broker trả về cho record gửi thành công. Nó chứng minh producer đã nhận acknowledgment theo Kafka producer config (ví dụ `acks=all`), **không** chứng minh:

- Consumer đã chạy;
- Consumer DB transaction đã commit;
- Notification provider đã nhận HTTP;
- Không có redelivery;
- Mọi broker replicas/production cluster behavior đều đã được kiểm tra nếu test chỉ có một broker local.

### 7.2. Vì sao phải giữ original event ID?

Publisher đọc `event_id` từ outbox, không sinh ID mới lúc resend. Nếu sau một crash nó sinh event ID khác, consumer chỉ dedup theo event ID có thể cộng điểm lần hai. Dùng cả constraint `order_id UNIQUE` trong ledger còn chặn lỗi này, nhưng vẫn phải coi sai event identity là vấn đề cần log/alert.

### 7.3. Publisher tối giản chưa phải worker production đầy đủ

`publishOne` trên là API được gọi có chủ đích trong integration test. Một outbox publisher production thường còn có:

- Claim/lease nhiều rows bằng DB lock hoặc cơ chế phân công phù hợp;
- Batch size và backpressure;
- Retry/backoff có giới hạn, error state và metrics;
- Nhiều publisher instances cùng chạy mà tránh gửi thừa không cần thiết;
- Recovery sau crash;
- Kênh điều tra event stuck pending lâu;
- Giám sát age của outbox backlog.

Ngay cả với claim/lease, crash sau Kafka ACK vẫn có thể gây duplicate. **Mục tiêu chính của outbox là không mất intent; dedup tại consumer bảo vệ tác dụng phụ cuối cùng.**

## 8. Consumer thực: transaction cho ledger và balance, idempotent khi redelivery

```java
package com.example.loyalty;

import java.sql.Timestamp;
import java.time.Clock;

import com.example.orders.events.OrderConfirmedEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class LoyaltyEventListener {

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public LoyaltyEventListener(
            JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @KafkaListener(
            topics = "${app.order-events-topic}",
            groupId = "${spring.kafka.consumer.group-id}")
    @Transactional
    public void on(OrderConfirmedEvent event) {
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported event schema version");
        }
        if (event.awardedPoints() <= 0) {
            throw new IllegalArgumentException(
                    "Points must be positive");
        }

        int inserted = jdbc.update("""
                INSERT INTO points_ledger (
                    event_id, order_id, customer_id,
                    delta_points, applied_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT DO NOTHING
                """,
                event.eventId(), event.orderId(),
                event.customerId(), event.awardedPoints(),
                Timestamp.from(clock.instant()));

        if (inserted == 0) {
            // Duplicate event/order: đã có ledger, không cộng nữa.
            // Production nên kiểm tra payload trùng có nhất quán.
            return;
        }

        int updated = jdbc.update("""
                UPDATE customers
                SET points_balance = points_balance + ?
                WHERE id = ?
                """,
                event.awardedPoints(), event.customerId());

        if (updated != 1) {
            throw new IllegalStateException(
                    "Customer missing or changed");
        }
    }
}
```

### 8.1. Vì sao ghi ledger trước, cộng balance sau?

DB transaction bao trùm cả hai writes. Nếu event đã xử lý, unique constraint khiến insert count = 0; không cộng nữa. Nếu insert thành công nhưng UPDATE balance lỗi, transaction rollback, nên ledger không được commit đơn độc.

Nếu hai consumers xử lý cùng event/order đồng thời, unique constraint trong PostgreSQL quyết định chỉ một insert thắng; transaction còn lại có thể chờ, rồi `ON CONFLICT DO NOTHING`. Cộng điểm chỉ ở transaction đã insert ledger thành công.

### 8.2. Không có Kafka offset transaction chung với PostgreSQL

Với Spring Kafka listener container thông thường, record được đánh dấu/commit offset theo acknowledgment/error-handler policy sau khi listener xử lý. `@Transactional` ở method sử dụng DB transaction manager để commit ledger/balance; nó **không tự nối offset commit của Kafka vào cùng transaction PostgreSQL**.

Nếu listener commit DB thành công nhưng process chết trước commit offset, Kafka có thể giao lại record. Đây chính là lý do business effect phải idempotent. Ngược lại, nếu error handler nuốt exception và ghi offset như đã xử lý, event có thể bị mất side effect; cần test policy recovery/DLT riêng.

### 8.3. Những giới hạn của bản mẫu

Consumer này cố ý đơn giản để test core flow. Production nên:

- Validate tenant/authorization boundaries và business relationship `orderId/customerId`;
- Kiểm tra nội dung ledger cũ khi gặp duplicate, phát cảnh báo nếu cùng ID nhưng payload khác;
- Xác định semantics cho event cùng order với event ID mới;
- Có policy retry, DLT hoặc terminal failure;
- Có metrics/tracing theo event ID;
- Không cho lỗi deserialization bị lặp vô hạn không có observability;
- Xác minh migration, exception translation, transaction proxy và offset policy trong môi trường thực.

Nếu hai events hợp lệ của cùng một order nhưng khác loại thưởng, `UNIQUE(order_id)` là quá chặt; schema phải mở rộng theo business operation type. **Dedupe key cần bám vào bất biến nghiệp vụ, không chỉ một pattern có vẻ an toàn.**

## 9. Cấu hình Spring Kafka/Testcontainers: không mock broker

Bộ test giả định Java 17+, Spring Boot có Spring Kafka, Spring JDBC, PostgreSQL driver, Flyway hoặc Liquibase và JUnit Jupiter/AssertJ/Awaitility/Testcontainers phù hợp phiên bản dự án.

### 9.1. Cấu hình serializer và deserializer

Ví dụ `application-integration.properties` hoặc properties trong class test:

```properties
app.order-events-topic=it.orders.confirmed
app.outbox.scheduler-enabled=false

spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer
spring.kafka.producer.acks=all

spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.value-deserializer=org.springframework.kafka.support.serializer.JsonDeserializer
spring.kafka.consumer.properties.spring.json.use.type.headers=false
spring.kafka.consumer.properties.spring.json.value.default.type=com.example.orders.events.OrderConfirmedEvent
spring.kafka.consumer.properties.spring.json.trusted.packages=com.example.orders.events
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
```

Các dòng property là **hình dạng minh họa**; cần bảo đảm đúng package Java, JSON type, Spring Kafka version và configuration của dự án. Không đặt `trusted.packages=*` như giải pháp mặc định để làm deserialization chạy được; giới hạn trust vào package event cần thiết và có validation schema.

### 9.2. Tạo topic trước khi listener chạy

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration(proxyBeanMethods = false)
class OrderEventTopicConfiguration {
    @Bean
    NewTopic confirmedOrdersTopic(
            @Value("${app.order-events-topic}") String topic) {
        return TopicBuilder.name(topic)
                .partitions(1)
                .replicas(1)
                .build();
    }
}
```

Topic có một partition/replica chỉ nhằm giảm độ phức tạp cho integration test local. **Không** suy ra các thuộc tính failover/replication của production từ broker một node. Nếu cần kiểm thử partition routing, consumer rebalance, multi-broker replication hoặc leader failover, dựng một test topology tương ứng ở suite chuyên biệt.

### 9.3. Tại sao tắt scheduler publisher trong test chính?

`app.outbox.scheduler-enabled=false` chỉ có hiệu lực khi production scheduling bean thực sự đọc property này (ví dụ `@ConditionalOnProperty`). Test chủ động gọi `publishOne(eventId)` để biết chính xác **khi nào** event được gửi. Nếu scheduler production vẫn chạy nền, nó có thể publish cùng event trước hoặc trong khi test đang assert, làm record count khó diễn giải và tạo contention giả.

Tắt scheduler trong **flow correctness test** không chứng minh scheduling production đúng. Hãy có scheduler trigger test riêng với clock/trigger được kiểm soát và cùng business invariant.

## 10. Test harness: PostgreSQL + Kafka Testcontainers + Spring TestContext

### 10.1. Khung class kiểm thử

```java
package com.example.orders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.time.Duration;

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
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import com.example.orders.events.OrderConfirmedEvent;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
        "app.order-events-topic=it.orders.confirmed",
        "app.outbox.scheduler-enabled=false",
        "spring.kafka.consumer.auto-offset-reset=earliest",
        "spring.kafka.listener.ack-mode=record",
        "spring.kafka.producer.acks=all",
        "spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer",
        "spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer",
        "spring.kafka.consumer.value-deserializer=org.springframework.kafka.support.serializer.JsonDeserializer",
        "spring.kafka.consumer.properties.spring.json.use.type.headers=false",
        "spring.kafka.consumer.properties.spring.json.value.default.type=com.example.orders.events.OrderConfirmedEvent",
        "spring.kafka.consumer.properties.spring.json.trusted.packages=com.example.orders.events"
})
@Import(OrderConfirmedFlowIT.IntegrationClockConfig.class)
@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class OrderConfirmedFlowIT {

    static final String TOPIC = "it.orders.confirmed";
    static final String GROUP_ID =
            "it-loyalty-" + UUID.randomUUID();
    static final Instant FROZEN =
            Instant.parse("2026-01-02T12:00:00Z");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(DockerImageName.parse(
                    "apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void supplyDependencyEndpoints(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add(
                "spring.kafka.consumer.group-id",
                () -> GROUP_ID);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class IntegrationClockConfig {
        @Bean
        @Primary
        Clock fixedIntegrationClock() {
            return Clock.fixed(FROZEN, ZoneOffset.UTC);
        }
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderConfirmationService confirmations;
    @Autowired OrderOutboxPublisher publisher;
    @Autowired KafkaTemplate<String, OrderConfirmedEvent> kafkaTemplate;

    UUID customerId;
    UUID orderId;

    @BeforeEach
    void arrangeCommittedFixture() {
        customerId = UUID.randomUUID();
        orderId = UUID.randomUUID();

        jdbc.update("""
                INSERT INTO customers(id, points_balance)
                VALUES (?, 100)
                """, customerId);
        jdbc.update("""
                INSERT INTO orders(
                    id, customer_id, status, loyalty_points)
                VALUES (?, ?, 'NEW', 40)
                """, orderId, customerId);
    }

    @AfterEach
    void cleanupOnlyOwnedRows() {
        if (orderId == null || customerId == null) return;

        jdbc.update(
                "DELETE FROM points_ledger WHERE order_id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM order_outbox WHERE order_id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM orders WHERE id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM customers WHERE id = ?",
                customerId);
    }

    // Các @Test chi tiết ở mục 11-15.
}
```

**Đây là khung tích hợp**, không phải toàn bộ source có thể build độc lập nếu chưa có ứng dụng Spring Boot, beans/service ở mục 6–9 và migrations mục 4. API/package chính xác của KafkaContainer, serializer và phiên bản Spring Kafka cần theo dependency BOM của dự án; ví dụ này chọn image/tag cụ thể để tránh `latest`.

### 10.2. Vì sao `@Execution(SAME_THREAD)` ở ví dụ?

Các method trong class dùng fixture fields và một topic/consumer group/DB container chung. `SAME_THREAD` giúp ví dụ dễ theo dõi, nhưng **không** ngăn các classes khác/CI jobs chạy cùng lúc. Nếu cho concurrent methods, chuyển fixture ownership thành per-test instance/namespace, đảm bảo mỗi method không cleanup rows của method khác, và kiểm soát group/topic/connection pool.

### 10.3. Vì sao fixture không nằm trong test-managed transaction?

`@BeforeEach` dùng `JdbcTemplate` bình thường để insert rows và để connection commit theo cấu hình DataSource. Nếu đặt `@Transactional` trên test method, fixture có thể chưa commit và Kafka listener ở thread khác không nhìn thấy. Thêm nữa, test rollback cuối method không thể rollback Kafka records. Để kiểm tra **flow thực xuyên threads**, fixture cần được commit trước khi publish.

### 10.4. Lifecycle container và Spring context phải tương thích

Với `static @Container`, Testcontainers Jupiter extension thường start/stop container theo lifecycle class. Spring có thể cache application context giữa classes cùng cấu hình; nếu context bị reuse khi container đã dừng hoặc đổi mapped port, client/datasource có thể trỏ endpoint không còn sống. Một suite thực cần:

- Class-specific context hoặc container shared có lifetime ít nhất bằng context;
- Phân biệt dynamic properties/bean configurations giữa classes;
- Dùng `@DirtiesContext` có căn cứ khi context thực sự không thể reuse;
- Không giả định Testcontainers tự xóa rows giữa test methods.

### 10.5. Consumer readiness khi Kafka group mới

Consumer group mới có thể đang khởi động/rebalance khi publisher gửi message. `auto-offset-reset=earliest` trên một topic mới giúp tránh bỏ lỡ bản ghi chưa có committed offset, nhưng không thay việc kiểm tra topic/consumer readiness trong các scenario cần ordering/latency. Với bài correctness này, chờ final DB state hữu hạn; khi cần test assignment cụ thể, dùng Spring Kafka listener container registry hoặc Kafka Admin/consumer group metadata để đợi assignment trước publish.

### 10.6. Không dùng một Docker image tag để giả định mọi version

Pin PostgreSQL/Kafka images, JDK, Spring Kafka/Testcontainers versions và migrations trong pipeline. Tag ví dụ có thể cần thay theo runtime dự án; hãy xác minh image tương thích với module Testcontainers đang pin. CI correctness nên ghi versions để có thể tái hiện khác biệt, không dùng wildcard `latest`.

## 11. Test xuyên luồng happy path: đi tới điểm thưởng đã commit

Trong class `OrderConfirmedFlowIT` ở mục 10, thêm test:

```java
import java.util.UUID;
import org.apache.kafka.clients.producer.RecordMetadata;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void confirmedOrderIsPublishedConsumedAndCreditedOnce() {
    UUID eventId = confirmations.confirm(orderId);

    String orderStatus = jdbc.queryForObject("""
            SELECT status FROM orders WHERE id = ?
            """, String.class, orderId);
    assertThat(orderStatus).isEqualTo("CONFIRMED");

    Long outboxCount = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND order_id = ?
            """, Long.class, eventId, orderId);
    assertThat(outboxCount).isEqualTo(1L);

    Long unpublished = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND published_at IS NULL
            """, Long.class, eventId);
    assertThat(unpublished).isEqualTo(1L);

    RecordMetadata brokerAck =
            publisher.publishOne(eventId);
    assertThat(brokerAck.topic()).isEqualTo(TOPIC);
    assertThat(brokerAck.partition())
            .isGreaterThanOrEqualTo(0);
    assertThat(brokerAck.offset())
            .isGreaterThanOrEqualTo(0L);

    await("loyalty effect of event " + eventId)
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                Long ledger = jdbc.queryForObject("""
                        SELECT count(*)
                        FROM points_ledger
                        WHERE event_id = ?
                          AND order_id = ?
                          AND customer_id = ?
                          AND delta_points = 40
                        """, Long.class,
                        eventId, orderId, customerId);
                assertThat(ledger).isEqualTo(1L);

                Long balance = jdbc.queryForObject("""
                        SELECT points_balance
                        FROM customers
                        WHERE id = ?
                        """, Long.class, customerId);
                assertThat(balance).isEqualTo(140L);
            });

    Long published = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND published_at IS NOT NULL
            """, Long.class, eventId);
    assertThat(published).isEqualTo(1L);
}
```

### 11.1. Ý nghĩa từng assertion

| Oracle | Ranh giới thật được kiểm tra |
| --- | --- |
| `orders.status = CONFIRMED` | Business service và PostgreSQL commit. |
| Một outbox row đúng `eventId/orderId` | Atomic business event intent. |
| Outbox pending trước publish | Không giả định publish tự xảy ra trước khi được kích hoạt. |
| `RecordMetadata(topic, partition, offset)` | Kafka producer serializer/network/broker ACK. |
| `points_ledger` có đúng event/customer/order/amount | Listener + DB transaction đã áp dụng event. |
| `points_balance = 140` | Tác dụng phụ cuối cùng đúng (không chỉ một handler được gọi). |
| `published_at IS NOT NULL` | Publisher đã ghi marker sau ACK. |

**Quan trọng:** assertion ledger và balance được thực hiện trong một vòng `untilAsserted`. Consumer phải commit trước khi test được coi là xanh. Nếu chỉ assert `published_at`, sẽ bỏ lọt trường hợp consumer không chạy.

### 11.2. Vì sao không assert ngay sau `publishOne`?

`KafkaTemplate.send(...).get()` xác nhận broker ACK; listener chạy ở thread khác và có thể chưa nhận/process xong record. Đọc balance ngay sau ACK có thể vẫn là 100 dù hệ thống hoàn toàn đúng.

**Không dùng:**

```java
publisher.publishOne(eventId);
Thread.sleep(500);
assertThat(balance(customerId)).isEqualTo(140);
```

Thay bằng bounded await trên business predicate. Nếu consumer nhanh, test hoàn tất sớm; nếu consumer hỏng, test thất bại sau deadline có chẩn đoán. `Thread.sleep` không bảo đảm thứ tự giữa broker ACK và consumer DB commit.

### 11.3. Vì sao assertion count phải filter chính xác ID?

Nếu test assert `SELECT count(*) FROM points_ledger > 0` thì một ledger row từ test trước có thể làm test pass dù event hiện tại không được xử lý. Phải assert theo `eventId`, `orderId`, `customerId` và `delta_points`. Đây vừa là isolation vừa là chất lượng oracle.

### 11.4. Điều test chưa kết luận

Test happy path với một record không chứng minh duplicate safety, DLT behavior, multi-broker failover, concurrent consumer rebalance hay provider HTTP external effect. Mỗi claim cần một scenario riêng với failure/duplicate được tạo có chủ đích.

## 12. Đọc Kafka record thực: kiểm tra key, payload và schema trên wire

Nếu muốn kiểm chứng consumer hiểu đúng dữ liệu đã được serialize, có thể dùng một **probe consumer** với group khác, không mock producer và không gọi trực tiếp listener. Probe này là công cụ quan sát; consumer ứng dụng vẫn chạy trong group `GROUP_ID`.

### 12.1. Mẫu probe consumer độc lập

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.springframework.kafka.support.serializer.JsonDeserializer;

static ConsumerRecord<String, OrderConfirmedEvent> findRecord(
        String bootstrapServers,
        String topic,
        UUID expectedEventId) {

    Map<String, Object> props = Map.of(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers,
            ConsumerConfig.GROUP_ID_CONFIG,
            "probe-" + UUID.randomUUID(),
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest",
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

    JsonDeserializer<OrderConfirmedEvent> valueDeserializer =
            new JsonDeserializer<>(
                    OrderConfirmedEvent.class, false);
    valueDeserializer.addTrustedPackages(
            "com.example.orders.events");

    try (KafkaConsumer<String, OrderConfirmedEvent> probe =
                 new KafkaConsumer<>(
                         props,
                         new StringDeserializer(),
                         valueDeserializer)) {
        probe.subscribe(List.of(topic));
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(15);

        while (System.nanoTime() < deadline) {
            ConsumerRecords<String, OrderConfirmedEvent> batch =
                    probe.poll(Duration.ofMillis(250));
            for (ConsumerRecord<String, OrderConfirmedEvent> item :
                    batch) {
                if (item.value() != null
                        && expectedEventId.equals(
                                item.value().eventId())) {
                    return item;
                }
            }
        }
    }
    throw new AssertionError(
            "Kafka event not observed: " + expectedEventId);
}
```

Test gọi:

```java
@Test
void brokerContainsEventWithExpectedKeyAndJsonContract() {
    UUID eventId = confirmations.confirm(orderId);
    RecordMetadata ack = publisher.publishOne(eventId);

    ConsumerRecord<String, OrderConfirmedEvent> record =
            findRecord(
                    kafka.getBootstrapServers(),
                    TOPIC,
                    eventId);

    assertThat(record.topic()).isEqualTo(TOPIC);
    assertThat(record.partition())
            .isEqualTo(ack.partition());
    assertThat(record.offset()).isEqualTo(ack.offset());
    assertThat(record.key()).isEqualTo(orderId.toString());
    assertThat(record.value().eventId()).isEqualTo(eventId);
    assertThat(record.value().orderId()).isEqualTo(orderId);
    assertThat(record.value().customerId())
            .isEqualTo(customerId);
    assertThat(record.value().awardedPoints()).isEqualTo(40L);
    assertThat(record.value().schemaVersion()).isEqualTo(1);

    await("consumer applied probed event")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() ->
                    assertThat(jdbc.queryForObject("""
                            SELECT points_balance
                            FROM customers WHERE id = ?
                            """, Long.class, customerId))
                            .isEqualTo(140L));
}
```

### 12.2. Probe không được “tranh” event với consumer ứng dụng

Kafka delivers each record to members of a **consumer group**, không phải chỉ một consumer toàn hệ thống. Nếu probe dùng **cùng group ID** với ứng dụng, Kafka có thể phân chia partitions giữa probe và listener, làm thay đổi flow cần kiểm chứng. Dùng group khác cho quan sát; nó nhận bản sao theo offset của chính group đó.

### 12.3. Vì sao probe dùng `earliest` và filter theo event ID?

Probe được tạo sau khi publisher đã gửi event. Nếu group mới dùng `latest`, nó có thể bỏ qua record đã publish. Dùng `earliest` để đọc lại log, nhưng topic có thể có records từ tests khác, nên **lọc chính xác `eventId`**, không assert “record đầu tiên chính là record mình muốn” trong suite dùng chung topic.

### 12.4. Typed JSON deserializer không thay wire-contract assertion ở mọi trường hợp

Đọc typed record chứng minh consumer JSON tương thích schema Java test. Nếu muốn bảo vệ **tên trường JSON, format ngày, header, schema registry subject** hoặc tương thích với consumer viết bằng ngôn ngữ khác, có thể tạo probe dùng `ByteArrayDeserializer`, kiểm tra raw bytes/headers bằng Jackson/Avro/Protobuf schema phù hợp. Typed deserializer có thể không phát hiện extra fields bị bỏ qua hoặc cấu hình mapper quá permissive.

### 12.5. Đừng biến probe thành chính listener cần kiểm tra

Probe chứng minh record có trên broker và có payload đúng. Nó **không** chứng minh listener ứng dụng đã xử lý; vẫn phải assert ledger/balance cuối như test 11. Nếu chỉ chạy probe rồi gọi thẳng `LoyaltyEventListener.on(event)`, ta bỏ mất consumer group/listener container thật.

## 13. Duplicate/redelivery: kiểm tra không nhân đôi tác dụng phụ

### 13.1. Tái gửi đúng cùng logical event

Trước tiên chạy positive flow, chờ ledger/balance đã commit. Sau đó gửi **lại cùng event ID/key/payload**:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.support.SendResult;

@Test
void redeliveryDoesNotCreditPointsTwice()
        throws Exception {
    UUID eventId = confirmations.confirm(orderId);
    publisher.publishOne(eventId);

    await("first delivery")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(jdbc.queryForObject("""
                        SELECT points_balance FROM customers
                        WHERE id = ?
                        """, Long.class, customerId))
                        .isEqualTo(140L);
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM points_ledger
                        WHERE order_id = ?
                        """, Long.class, orderId))
                        .isEqualTo(1L);
            });

    OrderConfirmedEvent same = new OrderConfirmedEvent(
            eventId, orderId, customerId, 40, 1);

    SendResult<String, OrderConfirmedEvent> duplicateAck =
            kafkaTemplate.send(
                    TOPIC, orderId.toString(), same)
                    .get(10, TimeUnit.SECONDS);

    // Quan trọng: không assert DB ngay sau ACK.
    // Chờ application group commit offset qua record duplicate
    // bằng helper ở mục 13.2.
    awaitGroupCommittedBeyond(
            GROUP_ID,
            duplicateAck.getRecordMetadata());

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE event_id = ? AND order_id = ?
            """, Long.class, eventId, orderId))
            .isEqualTo(1L);
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(140L);
}
```

### 13.2. Barrier quan sát offset group để tránh test xanh giả

Nếu send duplicate xong rồi lập tức assert balance vẫn 140, test có thể pass khi duplicate **chưa được listener xử lý**. Với listener `ack-mode=record` và group riêng, có thể chờ committed consumer offset vượt qua offset của duplicate:

```java
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.TopicPartition;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

void awaitGroupCommittedBeyond(
        String groupId, RecordMetadata lastPublished) {

    TopicPartition partition = new TopicPartition(
            lastPublished.topic(),
            lastPublished.partition());

    try (AdminClient admin = AdminClient.create(Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()))) {

        await("consumer group offset after duplicate")
                .atMost(Duration.ofSeconds(20))
                .pollInterval(Duration.ofMillis(250))
                .untilAsserted(() -> {
                    Map<TopicPartition, OffsetAndMetadata> offsets =
                            admin.listConsumerGroupOffsets(groupId)
                                    .partitionsToOffsetAndMetadata()
                                    .get(3, TimeUnit.SECONDS);
                    OffsetAndMetadata committed =
                            offsets.get(partition);
                    assertThat(committed).isNotNull();
                    assertThat(committed.offset())
                            .isGreaterThan(lastPublished.offset());
                });
    }
}
```

Committed Kafka offsets biểu diễn **next offset sẽ đọc**, nên phải lớn hơn offset record đang xác minh. Test này dùng một partition và group riêng; trong môi trường nhiều partitions/consumers phải chọn `TopicPartition` của record đúng và có correlation rõ.

**Giới hạn quan trọng:** offset đã commit chứng minh group đã tiến qua record theo chính sách ACK/recovery, **không tự chứng minh business processing thành công** nếu error handler đã recover/skip/DLT record. Vì vậy cần kết hợp assertions về ledger, balance, DLT/error metrics. Với duplicate test, business outcome mong muốn là **không tăng lần hai**; offset barrier giúp biết test đã quan sát qua lần giao lại, tránh pass sớm.

### 13.3. Có thể thay offset barrier bằng test probe không?

Một listener test observer có thể ghi `processedAttempt(eventId)` sau transaction commit qua `TransactionSynchronization`, và test đợi attempt count = 2. Nhưng nếu gắn observer sai vị trí (trước commit), callback đếm attempt dù DB transaction rollback. Hoặc nếu fake probe thay listener thật, test mất fidelity.

Chọn một barrier phù hợp kiến trúc: committed group offset, after-commit instrumentation, hoặc processed-event marker được ghi rõ. Mỗi cách có phạm vi chứng minh riêng.

### 13.4. Một event khác ID nhưng cùng order thì sao?

`points_ledger.order_id UNIQUE` là lớp bảo vệ cuối nếu outbox/publisher vô ý sinh event ID mới cho cùng confirmed order. Test mở rộng có thể gửi `eventId2` với `orderId` cũ, chờ application group tiến qua offset, assert balance vẫn 140 và ledger count vẫn 1. Đồng thời phải kiểm tra monitoring vì **hai event IDs** cho cùng business operation là anomaly; không chỉ im lặng coi nó là duplicate đúng.

## 14. Fault injection: hỏng ở từng ranh giới nhưng business effect không sai

Một integration test chỉ kiểm tra happy path có thể bỏ lọt lỗi nghiêm trọng nhất của hệ thống event-driven: broker ACK đã nhận nhưng publisher chưa mark, consumer commit DB thành công rồi crash trước offset commit, hoặc consumer ghi ledger xong nhưng update số dư thất bại.

### 14.1. Mô phỏng crash window sau broker ACK, trước outbox marker

Với implementation `publishOne` ở mục 7, Kafka ACK rồi mới update `published_at`. Để tạo kịch bản **outbox vẫn pending dù event đã được broker nhận** một cách xác định, test có thể reset marker **chỉ trong database test do mình sở hữu**, rồi gọi publisher lại:

```java
@Test
void pendingOutboxCanBeRepublishedWithoutDoubleCredit()
        throws Exception {
    UUID eventId = confirmations.confirm(orderId);
    publisher.publishOne(eventId);

    await("first credit")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() ->
                    assertThat(jdbc.queryForObject("""
                            SELECT points_balance FROM customers
                            WHERE id = ?
                            """, Long.class, customerId))
                            .isEqualTo(140L));

    // Fault setup: đại diện cho trạng thái process đã ACK broker
    // nhưng marker chưa được commit. Không mô phỏng crash thật.
    jdbc.update("""
            UPDATE order_outbox
            SET published_at = NULL
            WHERE event_id = ?
            """, eventId);

    RecordMetadata again = publisher.publishOne(eventId);
    awaitGroupCommittedBeyond(GROUP_ID, again);

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE order_id = ?
            """, Long.class, orderId))
            .isEqualTo(1L);
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(140L);
}
```

Đây là **state-based recovery simulation**: test dựng trạng thái DB sau một cửa sổ crash, không thực sự kill process đúng nanosecond. Để test crash/failover ở hạ tầng, cần fault hook/network proxy/process orchestration có kiểm soát và test suite riêng. Assertion quan trọng vẫn là **cùng eventId được resend, consumer xử lý lại nhưng ledger/balance không nhân đôi**.

### 14.2. Hỏng consumer DB update sau khi ledger được insert

Ta có thể chứng minh hai SQL writes của listener thuộc một transaction thật bằng một lỗi PostgreSQL xác định: set balance rất gần max `BIGINT` rồi yêu cầu cộng 40, khiến update số dư bị numeric overflow sau khi insert ledger:

```java
import org.springframework.dao.DataAccessException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Autowired LoyaltyEventListener loyaltyListener;

@Test
void failingBalanceUpdateRollsBackLedgerInsert() {
    long before = Long.MAX_VALUE - 10;
    jdbc.update("""
            UPDATE customers SET points_balance = ?
            WHERE id = ?
            """, before, customerId);

    UUID eventId = UUID.randomUUID();
    OrderConfirmedEvent event =
            new OrderConfirmedEvent(
                    eventId, orderId, customerId, 40, 1);

    assertThatThrownBy(() -> loyaltyListener.on(event))
            .isInstanceOf(DataAccessException.class);

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE event_id = ?
            """, Long.class, eventId))
            .isZero();
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(before);
}
```

**Ranh giới của test này phải ghi rõ:** nó gọi listener bean qua Spring proxy để kiểm chứng **DB transaction và SQL thật**, nhưng **không đi qua Kafka** ở lần gọi này. Test 11–13 là bằng chứng producer/broker/listener; test 14.2 bổ sung bằng chứng rollback khi phần DB cuối bị lỗi. Nếu dự án sử dụng transaction proxy/AOP khác, xác nhận `LoyaltyEventListener` được inject dưới bean/proxy thực và rollback xảy ra.

Lỗi `22003` thường xuất hiện ở PostgreSQL khi phép cộng vượt miền `BIGINT`; Spring có thể translate sang một subtype khác của `DataAccessException` tùy driver/version. Không ràng buộc test vào chuỗi message exception ngẫu nhiên nếu hợp đồng chỉ yêu cầu DB rollback; nếu muốn xác nhận SQLSTATE, đọc cause chain thực.

### 14.3. Có thể lỗi ngay từ outbox insert?

Để chứng minh transaction confirm:

1. Tạo order `NEW` đã commit.
2. Dùng một fault hook/test configuration **chỉ trong test này** để gây lỗi outbox insert (ví dụ constraint conflict có chủ đích).
3. Gọi `OrderConfirmationService.confirm` qua Spring bean, đợi exception.
4. Query committed `orders.status`: vẫn `NEW`.
5. Query `order_outbox` của order: vẫn không có row được commit.
6. Không có Kafka record tương ứng vì publisher không nên đọc uncommitted outbox.

Không tạo `TRIGGER` trên shared DB cho mọi tests rồi quên drop; nó có thể làm test sau fail. Nếu dùng PostgreSQL trigger/fault function, chỉ làm trong schema/container riêng và cleanup chắc chắn. Dùng test-specific fault hook sau UPDATE trước INSERT cũng được, nhưng phải tránh biến core production code thành phụ thuộc test framework.

### 14.4. Kafka unavailable không phải đơn giản là “send trả false”

`KafkaTemplate.send` là asynchronous; lỗi có thể phát sinh khi serialize, khi future hoàn tất, do timeout hoặc broker metadata/authorization. Publisher phải **không mark outbox published** nếu chưa nhận ACK theo hợp đồng. Test hạ tầng có thể dùng network proxy ngắt liên lạc Kafka hoặc broker container có lifecycle riêng; không dừng broker dùng chung trong test class rồi để consumer của tests khác trỏ endpoint chết.

Khi timeout xảy ra, **kết quả broker có thể chưa chắc chắn**: record có thể đã được append nhưng ACK đến trễ/mất. Giải pháp đúng vẫn là retry cùng stable event ID và consumer idempotency, không giả định “timeout = Kafka chắc chắn chưa nhận”.

## 15. Poison message, retry, DLT và chính sách hoàn tất offset

### 15.1. Phân biệt lỗi tạm thời với lỗi không thể xử lý

| Lỗi | Ví dụ | Chính sách thường phù hợp |
| --- | --- | --- |
| Transient database | Connection timeout/lock conflict | Retry có giới hạn, backoff, metrics. |
| Transient broker | Broker tạm unavailable | Retry producer/consumer theo policy, đừng mất outbox intent. |
| Business precondition | Customer không tồn tại, order không hợp lệ | Dừng/điều tra hoặc DLT; không retry vô hạn. |
| Unsupported schema version | `schemaVersion=99` | DLT/version handling rõ ràng. |
| Malformed JSON | Không deserialize được record | ErrorHandlingDeserializer và error handler phù hợp. |
| Duplicate event hợp lệ | Same event ID/order đã xử lý | Consumer no-op thành công; offset tiến, không tạo effect mới. |

### 15.2. Mẫu error handler cho lỗi **đã deserialize** được

Nếu consumer nhận object hợp lệ nhưng `schemaVersion` không được hỗ trợ, có thể dùng `DefaultErrorHandler` với `DeadLetterPublishingRecoverer` và backoff giới hạn:

```java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Bean
DefaultErrorHandler orderEventErrorHandler(
        KafkaTemplate<String, OrderConfirmedEvent> kafka) {
    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(
                    kafka,
                    (record, failure) ->
                            new TopicPartition(
                                    record.topic() + ".DLT",
                                    record.partition()));
    return new DefaultErrorHandler(
            recoverer, new FixedBackOff(200L, 2L));
}
```

Đây là **cấu hình minh họa** nên áp dụng trong application context/test profile riêng cho DLT scenario, cùng các topics `it.orders.confirmed` và `it.orders.confirmed.DLT` có số partitions tương ứng. Không tự động chèn một handler mới vào suite đang có policy khác; số retry attempts/cơ chế recover/commit offset phụ thuộc Spring Kafka version và cấu hình.

### 15.3. Test DLT không chỉ assert “đã ném exception”

Với event `schemaVersion=99`, acceptance contract có thể là:

```text
Given: customer=100 points, no ledger for event E
When: Kafka receives OrderConfirmedEvent E with schemaVersion 99
Then:
  listener rejects it
  error handler retries according to configured policy
  DLT topic receives E + useful failure metadata
  loyalty ledger has no row for E
  customer balance remains 100
  main consumer group can continue processing healthy records
```

Test cần:

1. Dùng KafkaTemplate thật gửi invalid version đến broker.
2. Dùng probe consumer **group khác** chờ DLT record đúng event ID.
3. Kiểm tra DLT topic, key/payload và exception information/header đã được sanitize.
4. Query committed DB để xác nhận **không có** side effect sai.
5. Phát một valid event mới, chờ final balance/ledger để chứng minh poison record không làm tê liệt group theo policy.

Đừng chỉ `assertThrows` quanh `KafkaTemplate.send`: producer có thể gửi object hợp lệ bình thường, lỗi version chỉ phát sinh **trong consumer**.

### 15.4. Malformed JSON cần xử lý ngay tầng deserializer

Nếu bytes không deserialize thành `OrderConfirmedEvent`, listener method chưa được gọi. Một `DefaultErrorHandler` thông thường không nhất thiết xử lý trực tiếp exception từ deserializer theo ý định nếu chưa cấu hình `ErrorHandlingDeserializer`. Với Spring Kafka, dùng `ErrorHandlingDeserializer` delegate phù hợp, DLT producer có thể cần serializer có khả năng ghi lại raw bytes. Test malformed bytes là một scenario **khác** so với unsupported `schemaVersion` đã deserialize được; không gộp hai loại lỗi và kết luận sai.

### 15.5. DLT không phải thùng rác để test tự xanh

Nếu error handler recover bằng cách gửi DLT và commit offset, happy path test phải thất bại khi side effect không xuất hiện dù Kafka group offset đã tiến. Production cần alert/reconciliation/operational handling cho DLT; không coi việc đưa message vào DLT là nghiệp vụ đã hoàn thành.

### 15.6. Tại sao phải chờ đến terminal state?

Trong async test, query DB ngay sau khi send invalid event và thấy chưa có ledger **không đủ chứng minh** hệ thống đã từ chối event; nó có thể chưa tới listener. Hãy đợi DLT/attempt probe/consumer offset theo policy rồi mới assert side effect không tồn tại. Điều này tránh false positive ở negative tests.

## 16. Kafka offset, transaction và thứ tự: điều gì cần kiểm tra riêng?

### 16.1. Producer ACK, consumer offset và business commit là ba tín hiệu khác nhau

```text
Producer ACK:
  Kafka accepted record under producer acks policy.

Consumer group committed offset:
  Group has advanced past record according to listener/error handler policy.

Business side effect committed:
  PostgreSQL ledger/balance actually changed as contract requires.
```

Không thay thế tín hiệu cuối bằng hai tín hiệu đầu. Một consumer có thể ACK/recover record mà không tạo ledger vì lỗi business/schema; một producer có thể ACK trước khi consumer khởi động.

### 16.2. Ordering theo aggregate và partition

Đặt Kafka key = `orderId` giúp các events của cùng order được partitioner route nhất quán trong điều kiện topic/partition count không đổi. Nhưng:

- Các orders khác nhau có thể vào partitions khác nhau, không có global order.
- Tăng số partitions có thể thay key-to-partition mapping.
- Producer retries/concurrency/transaction settings ảnh hưởng ordering guarantees.
- Listener concurrency và downstream async work có thể làm application side effect hoàn tất khác thứ tự poll.

Khi hợp đồng đòi version order, hãy gửi event version/sequence và bảo vệ DB bằng monotonic version predicate. Không chỉ `ORDER BY` khi query projection rồi tuyên bố event đã xử lý đúng thứ tự.

### 16.3. Rebalance và restart không thay thế được bằng gọi listener trực tiếp

Nếu cần kiểm tra rebalance:

1. Dùng consumer group có ít nhất hai listener instances và topic đủ partitions.
2. Publish events với keys đã biết.
3. Khởi động/dừng một instance có kiểm soát.
4. Đợi reassignment/offset progress, không dùng sleep cố định.
5. Assert cuối cùng mỗi logical event được áp dụng một lần trên ledger.

Test này tốn resources và phức tạp hơn happy path; thường đặt trong pipeline chuyên sâu. **Không** chạy nó trên một broker/listener singleton rồi khẳng định multi-consumer rebalance đã được kiểm chứng.

### 16.4. End-to-end “exactly-once” không phải tính chất từ một annotation

Một local `@Transactional` chỉ bao trùm PostgreSQL. Kafka producer transactions có phạm vi log Kafka/consumer offset nếu cấu hình đúng với Kafka processing topology, nhưng không tự bao trùm DB hoặc HTTP provider. Để đạt **business effect không lặp**, cần unique operation identity, transactional writes và idempotent consumers; để tránh mất intent cần outbox hoặc một thiết kế giao dịch phân tán có ranh giới/rủi ro được chứng minh rõ.

### 16.5. Quan sát duplicate không đồng nghĩa là bug

At-least-once có thể phát event E hai lần, và consumer được gọi hai lần. Điều sai là ledger cộng 40 hai lần nếu contract chỉ cho phép một reward. Test nên đếm:

```text
Broker records for E:       may be 1 or more (attempts)
Listener attempts for E:    may be 1 or more (attempts)
points_ledger rows for O:  exactly 1 (business effect)
Customer balance delta:    exactly +40 (business effect)
```

Tránh assert `Kafka record count == 1` trong mọi failure test nếu thiết kế cố ý hỗ trợ at-least-once redelivery. Đồng thời, nếu kiến trúc đòi không phát duplicate khi không có failure, có thể có test performance/efficiency riêng cho publisher claim/lease.

## 17. Mở rộng: tác dụng phụ cuối cùng là HTTP notification

Trong bài lõi, tác dụng phụ cuối cùng là **ledger và balance đã commit** trong PostgreSQL. Nếu hệ thống còn phải gửi email/notification qua HTTP provider, cần thêm boundary ngoài database:

```mermaid
flowchart LR
    K[("Kafka")] --> L["Loyalty consumer"]
    L --> DB[("PostgreSQL TX: ledger + balance + notification_outbox")]
    DB --> D["Notification dispatcher"]
    D --> H[("HTTP fake provider")]
    H --> J["JUnit request journal + effect ledger"]
```

### 17.1. Không gửi HTTP bên trong transaction ghi balance

Nếu listener gọi HTTP provider rồi DB transaction rollback, provider vẫn có thể đã gửi notification. Kafka redelivery có thể gửi tiếp một notification khác. Nên tạo **notification_outbox intent trong cùng DB transaction với ledger/balance**, rồi dispatcher HTTP riêng lấy intent đã commit và gửi với stable idempotency key.

Schema mở rộng:

```sql
CREATE TABLE notification_outbox (
    event_id UUID PRIMARY KEY
        REFERENCES points_ledger(event_id),
    order_id UUID NOT NULL REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    kind VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

Sau khi consumer insert ledger và update balance thành công, trong **cùng transaction** thêm:

```java
jdbc.update("""
        INSERT INTO notification_outbox (
            event_id, order_id, customer_id,
            kind, created_at, delivered_at)
        VALUES (?, ?, ?, 'POINTS_AWARDED', ?, NULL)
        ON CONFLICT (event_id) DO NOTHING
        """,
        event.eventId(), event.orderId(),
        event.customerId(),
        Timestamp.from(clock.instant()));
```

**Điều chỉnh test trước khi dùng mở rộng:** migration phải có bảng mới, consumer production/test chạy đoạn insert thật và cleanup xóa notification outbox trước points ledger. Đây là một **variant tích hợp**, không tự có trong schema/harness lõi ở mục 4 và 10.

### 17.2. Giữ HTTP client thật, fake provider ở socket boundary

Ví dụ dispatcher (rút gọn, cần bean/client configuration tương ứng):

```java
public void sendPointsAwarded(
        UUID eventId, UUID orderId, UUID customerId) {
    http.post()
            .uri("/v1/notifications")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key",
                    "points-awarded:" + eventId)
            .body(Map.of(
                    "orderId", orderId.toString(),
                    "customerId", customerId.toString(),
                    "kind", "POINTS_AWARDED"))
            .retrieve()
            .toBodilessEntity();

    jdbc.update("""
            UPDATE notification_outbox
            SET delivered_at = ?
            WHERE event_id = ?
              AND delivered_at IS NULL
            """,
            Timestamp.from(clock.instant()), eventId);
}
```

Test với MockWebServer/WireMock phải giữ `RestClient`/Jackson/HTTP request thật và assert:

```text
HTTP method = POST
Path = /v1/notifications
Content-Type = application/json
Idempotency-Key = points-awarded:<eventId>
JSON orderId/customerId/kind đúng
Provider response 202
notification_outbox.delivered_at NOT NULL sau ACK
```

### 17.3. Retry HTTP vẫn cần provider idempotency

Nếu provider thực hiện effect rồi response bị mất, dispatcher có thể gửi lại cùng request. Một HTTP fake có thể lưu business-effect ledger theo `Idempotency-Key` rồi trả 503 ở attempt đầu, 202 ở attempt hai. Test đợi **cả hai requests được xử lý**, assert attempts=2 nhưng logical notification effect=1. Chỉ có header `Idempotency-Key` không tự đảm bảo provider production sẽ dedup — cần contract/sandbox test nếu quan trọng.

### 17.4. Định nghĩa rõ “đã gửi” và “đã nhận”

HTTP 202 thường biểu thị provider **đã chấp nhận** request, không phải người nhận đã nhận email/SMS. Nếu business contract cần delivered/opened callback, phải kiểm tra callback/status query riêng, không lấy `notification_outbox.delivered_at` làm bằng chứng end-user delivery khi nó chỉ được cập nhật theo provider accept.

## 18. Mở rộng vào cổng HTTP/API: không đánh đồng response với hoàn tất async

Test 11 gọi `OrderConfirmationService` để tập trung producer → broker → consumer. Nếu muốn bao phủ API binding, validation, authentication và response format, thêm một lớp HTTP:

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderConfirmationService confirmations;

    OrderController(OrderConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @PostMapping("/{orderId}/confirm")
    ResponseEntity<Map<String, String>> confirm(
            @PathVariable UUID orderId) {
        UUID eventId = confirmations.confirm(orderId);
        return ResponseEntity.accepted().body(
                Map.of("eventId", eventId.toString()));
    }
}
```

### 18.1. Assert response rồi tiếp tục đợi business effect

```java
@Autowired MockMvc mockMvc;

@Test
void httpConfirmationEventuallyCreditsCustomer()
        throws Exception {
    MvcResult response = mockMvc.perform(
            post("/orders/{id}/confirm", orderId))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.eventId").isNotEmpty())
            .andReturn();

    String body = response.getResponse()
            .getContentAsString();
    UUID eventId = UUID.fromString(
            new ObjectMapper().readTree(body)
                    .path("eventId").asText());

    // Scheduler được tắt có chủ đích cho test flow này.
    publisher.publishOne(eventId);

    await("HTTP to final points")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(jdbc.queryForObject("""
                        SELECT status FROM orders WHERE id = ?
                        """, String.class, orderId))
                        .isEqualTo("CONFIRMED");
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM points_ledger
                        WHERE event_id = ?
                        """, Long.class, eventId))
                        .isEqualTo(1L);
                assertThat(jdbc.queryForObject("""
                        SELECT points_balance
                        FROM customers WHERE id = ?
                        """, Long.class, customerId))
                        .isEqualTo(140L);
            });
}
```

Snippet trên cần `@AutoConfigureMockMvc`, Spring MVC Test dependencies và imports của `MockMvc`/`MvcResult`/`ObjectMapper`/`post`/`status`/`jsonPath`. Nếu Spring Security filter chain yêu cầu auth, test phải gửi principal/token hợp lệ theo đúng mục tiêu; không để `401`/`403` bị diễn giải thành lỗi Kafka.

### 18.2. Khi nào cần real HTTP socket?

`MockMvc` kiểm tra servlet/filter/controller stack trong JVM, nhưng không mở HTTP socket thật. Nếu cần xác minh embedded server, connection handling hoặc proxy headers, dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` và một HTTP client thật gọi mapped port. Đường Kafka/DB phía sau vẫn được giữ thật tương tự; các assertions final effect không đổi.

### 18.3. HTTP status là trạng thái **chấp nhận** hay **hoàn tất**?

Trong kiến trúc async, `202 Accepted` phù hợp nếu endpoint chỉ đảm bảo order/outbox đã commit và workflow sẽ tiếp tục. Không trả `200 Points credited` trước khi consumer DB commit nếu hợp đồng yêu cầu “đã cộng điểm”. Test nên assert:

- Response phản ánh điều **đã xảy ra ở thời điểm trả về**;
- Sau đó, qua broker, consumer eventually tạo business effect;
- Trường hợp consumer terminal error phải có trạng thái/monitoring để phát hiện, không mãi báo workflow thành công.

### 18.4. Security và tenant isolation cũng là ranh giới tích hợp

Nếu user A không được confirm order của tenant B, API test phải xác nhận authorization trước khi event được tạo. Một request bị từ chối phải để orders/outbox/ledger không thay đổi. Đừng để tenantId do client gửi được dùng thẳng trong query nếu danh tính tenant cần lấy từ principal đã xác thực.

## 19. Cạnh tranh: hai confirmations, một outbox event, một lần cộng điểm

Một hệ thống có nhiều API replicas có thể nhận hai requests confirm cùng order gần đồng thời. `SELECT ... FOR UPDATE` + status guard + unique outbox order key bảo vệ một lần confirm.

### 19.1. Controlled concurrent test qua hai transactions thật

Trong class `OrderConfirmedFlowIT`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void simultaneousConfirmationsCreateOnlyOneOutboxEvent()
        throws Exception {

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<UUID> confirm = () -> {
        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError("Gate not reached");
        }
        return confirmations.confirm(orderId);
    };

    try {
        Future<UUID> a = pool.submit(confirm);
        Future<UUID> b = pool.submit(confirm);
        assertThat(ready.await(10, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        List<UUID> successes = new ArrayList<>();
        int expectedConflicts = 0;

        for (Future<UUID> future : List.of(a, b)) {
            try {
                successes.add(future.get(20, TimeUnit.SECONDS));
            } catch (java.util.concurrent.ExecutionException e) {
                if (e.getCause() instanceof IllegalStateException) {
                    expectedConflicts++;
                } else {
                    throw e;
                }
            }
        }

        assertThat(successes).hasSize(1);
        assertThat(expectedConflicts).isEqualTo(1);

        UUID eventId = successes.get(0);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM order_outbox
                WHERE order_id = ?
                """, Long.class, orderId))
                .isEqualTo(1L);

        publisher.publishOne(eventId);

        await("one reward after concurrent confirm")
                .atMost(Duration.ofSeconds(20))
                .untilAsserted(() ->
                        assertThat(jdbc.queryForObject("""
                                SELECT points_balance
                                FROM customers WHERE id = ?
                                """, Long.class, customerId))
                                .isEqualTo(140L));
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Mục tiêu oracle:** chỉ một request confirm được business chấp nhận, không phải hai request đều thành công nhưng may mắn vẫn một event. Controller production có thể map conflict thành `409`/`412` tùy contract; ở service test, ngoại lệ cụ thể đã định nghĩa là `IllegalStateException`.

### 19.2. Vì sao barrier phải ở trước DB lock?

Nếu cả hai workers chờ barrier **sau** `SELECT FOR UPDATE` trên cùng order, worker B có thể block trước khi tới barrier, trong khi worker A đang giữ lock và chờ B — test tự deadlock. Đặt start gate **trước** khi gọi `confirm`, để cả hai được phép tranh lock; PostgreSQL tự serializes row access.

### 19.3. Pool size không được làm test trở thành tuần tự giả

Nếu pool chỉ có một connection, một worker có thể lấy connection rồi worker kia chờ; test vẫn thấy một success/một conflict nhưng không thực sự chồng lấp transactions như dự định. Với tests muốn chứng minh lock contention cụ thể, cấu hình pool đủ lớn và có thể kiểm tra PostgreSQL `pg_backend_pid()` khác nhau khi hai transactions cùng giữ connection.

### 19.4. Thời gian thực thi không phải điều kiện đúng/sai

Đừng assert worker A nhất định thắng, hoặc confirmation phải xong trong 35 ms trên mọi CI nodes. Kết quả cho phép là “bất kỳ worker nào thắng, nhưng chỉ một successful business operation”; deadline hữu hạn để chống treo là một điều kiện harness khác với business invariant.

## 20. Điều khiển thời gian để test ổn định, vẫn giữ database và broker thật

### 20.1. Application business Clock

`Clock.fixed(FROZEN, ZoneOffset.UTC)` ở harness làm `created_at`/`applied_at` tái lập được. Ta có thể assert:

```java
Instant outboxCreated = jdbc.queryForObject("""
        SELECT created_at FROM order_outbox
        WHERE event_id = ?
        """,
        (rs, row) ->
                rs.getTimestamp("created_at").toInstant(),
        eventId);
assertThat(outboxCreated).isEqualTo(FROZEN);
```

Clock giả chỉ điều khiển thời điểm **ứng dụng đọc từ `Clock`**, không freeze Kafka broker timestamp, PostgreSQL `now()` hay network timeout. Trong test này, service/consumer dùng `Clock` cho business timestamp; phần network/async vẫn dùng real elapsed time và bounded wait.

### 20.2. Eventual consistency cần await predicate

Consumer nhận Kafka event bất đồng bộ. Dùng:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(readCommittedBalance(customerId))
            .isEqualTo(140L));
```

`readCommittedBalance` là helper query DB mới hoặc JdbcTemplate không giữ snapshot cũ. Không dùng `Thread.sleep` để đoán listener đã commit. Nếu test dùng JPA, cần tránh entity vẫn nằm trong first-level cache của test transaction khi producer/consumer đã commit ở thread khác.

### 20.3. Timeout có tầng

| Tầng | Ví dụ minh họa | Vai trò |
| --- | --- | --- |
| Kafka producer send future | 10 s | Không chờ ACK vô hạn. |
| Consumer group offset query | 3 s mỗi lần poll | Không treo AdminClient API. |
| Awaitility final effect | 20 s | Business predicate phải đạt trong ngân sách integration test. |
| Future/latch concurrency | 10–20 s | Không tự deadlock test harness. |
| JDBC statement/connection timeout | Theo kịch bản | Ngăn DB block vô hạn. |
| JUnit/CI task timeout | Dài hơn ngân sách hợp lý bên trong | Bảo vệ toàn bộ suite khi code kẹt. |

Các số là **ví dụ**, không phải SLO production. Timeout test cần được hiệu chỉnh theo CI resource budget; đừng kéo dài vô hạn để che schema/topic/consumer errors.

### 20.4. Readiness không phải port đã mở

PostgreSQL có thể mở socket trước khi migrations xong; Kafka có thể accept TCP nhưng topic/consumer group chưa ready. Testcontainers wait strategy, KafkaAdmin topic creation và listener readiness cần được thiết kế theo action cần test. Nếu producer gửi trước khi group ready, với group mới `earliest` có thể đọc lại, nhưng test vẫn nên hiểu semantics này; không dựa vào timing tình cờ khi hợp đồng đòi nhận event ngay sau startup.

### 20.5. Khi nào virtual time hữu ích?

Reactor `StepVerifier.withVirtualTime` hữu ích cho pure Reactor retry/delay pipeline khi schedulers được virtualize; nó **không** điều khiển PostgreSQL transaction, Kafka Testcontainers hay HTTP socket. Với flow thật bài này, dùng fixed business Clock + bounded real await. Không advance virtual scheduler rồi kỳ vọng broker process tự hoàn tất.

## 21. Fixture ownership và isolation khi CI chạy toàn suite hoặc song song

### 21.1. Đúng fixture cho đúng một business operation

Mỗi test nên tạo:

```text
testRunId          = UUID riêng một CI job (nếu cần)
customerId         = UUID riêng mỗi test
orderId            = UUID riêng mỗi test
eventId            = UUID do service tạo khi confirm
topic              = riêng class/suite khi cần
consumerGroupId    = riêng class/suite khi cần
external key       = namespaced theo eventId/orderId
```

Test **không cần ép UUID cố định** để lặp lại kết luận. Nó cần read/cleanup theo chính UUID đã tạo. Nếu dùng một `orderId=000...001` cho tất cả methods, test lặp hoặc parallel dễ bị unique violations hoặc pass nhờ ledger cũ.

### 21.2. Cleanup theo thứ tự foreign key

Với schema bài lõi:

```text
points_ledger (references orders/customers) -> DELETE first
order_outbox (references orders/customers)  -> DELETE second
orders (references customers)              -> DELETE third
customers                                  -> DELETE last
```

Nếu bật notification outbox mở rộng ở mục 17, xóa `notification_outbox` **trước** `points_ledger` vì nó tham chiếu `event_id` của ledger.

### 21.3. Đừng dọn dữ liệu khi listener còn xử lý

Một test gửi event rồi ngay lập tức xóa customer/order trong `@AfterEach` có thể khiến listener đang chạy gặp FK failure, retry/DLT, hoặc làm state của test sau bị nhiễm. Vì vậy:

- Đợi final committed effect **và** khi cần đợi group offset/barrier hoàn tất;
- Không để background publisher/scheduler chạy trên fixtures test sau teardown;
- Stop/cancel executor riêng trước khi cleanup;
- Cleanup riêng theo IDs, không `TRUNCATE` bảng dùng chung;
- Nếu timeout trước terminal state, giữ diagnostics và cách ly/hủy worker phù hợp trước khi xóa rows.

Không dùng `@Transactional` test rollback làm cleanup cho Kafka side effects; broker records đã được append không rollback cùng test transaction.

### 21.4. Kafka topic/group là shared resources

- Một class dùng một KafkaContainer riêng: topic cố định `it.orders.confirmed` trong class dễ quản lý.
- Nếu chia sẻ KafkaContainer giữa nhiều classes, cần namespace topic/group hoặc filter event IDs.
- Group mới với `earliest` có thể đọc lại records cũ nếu broker dùng chung; dùng group riêng **chưa đủ** nếu topic giữ events cũ và consumer xử lý event cho DB/schema mới.
- Đừng reset offsets hoặc xóa topic của suite khi test khác đang sử dụng.
- Probe consumer dùng **group khác** và phải close qua `try-with-resources`; không để probe chiếm partition của application group.

### 21.5. Spring context cache và Testcontainers lifecycle

Spring TestContext cache có thể giữ `KafkaTemplate`/`KafkaListener`/`DataSource` trỏ URL broker/DB từ container đã dừng nếu classes dùng dynamic properties/cache key chưa phù hợp. Theo dõi:

- Container static lifetime so với ApplicationContext lifetime;
- `@DynamicPropertySource` suppliers và endpoint lúc context startup;
- `@DirtiesContext` khi cần đóng context và listener resource, không dùng chỉ để xóa fixture;
- KafkaAdmin/topic creation, consumer startup, Hikari pool shutdown;
- Listeners/executors tự tạo bên ngoài Spring bean lifecycle.

### 21.6. Không tạo một global fake Clock mutable cho mọi classes

Clock immutable `Clock.fixed` ổn định cho từng test context. Nếu dùng mutable Clock để advance business time, phải có test-scoped lifecycle và tránh parallel methods thay thời gian của nhau. `Clock.fixed` không làm Kafka broker timestamp hay AdminClient timeout dừng chạy.

### 21.7. Parallel tests và connection pool

Nếu chạy 4 test classes song song, mỗi test có 2 concurrent DB transactions, pool size và PostgreSQL max connections phải đủ; nếu không, test có thể timeout vì Hikari pool starvation thay vì deadlock SQL. Tăng pool/parallelism có căn cứ, đo active/pending connections. Dùng `pg_backend_pid()` nếu cần chứng minh workers có DB sessions riêng.

### 21.8. Chạy riêng, đảo thứ tự, lặp lại

Sau khi một test flow pass:

1. Chạy method riêng.
2. Chạy cả class với cùng KafkaContainer.
3. Chạy integration suite với shared Spring context/resource topology.
4. Randomize test order theo seed có thể replay.
5. Bật parallel execution ở mức nhỏ nếu fixtures và resources đã được cô lập.
6. Lặp lại một số scenarios để tìm late writes/race.

Nếu test chỉ xanh khi chạy riêng, không sửa bằng cách nới timeouts hoặc thêm `@Order`; tìm resource bị shared/leaked.

## 22. Chẩn đoán khi producer OK nhưng side effect cuối không xuất hiện

### 22.1. Hỏi đúng câu ở từng hop

```mermaid
flowchart TD
    A["Business transaction committed?"] -->|No| A1["Check SQL/FK/rollback/transaction proxy"]
    A -->|Yes| B["Outbox event exists and pending?"]
    B -->|No| B1["Check event creation/migration"]
    B -->|Yes| C["Producer got broker ACK?"]
    C -->|No| C1["Check serializer/topic/bootstrap/ACL/timeouts"]
    C -->|Yes| D["Application consumer receives/deserializes?"]
    D -->|No| D1["Check group/offset/assignment/schema/DLT"]
    D -->|Yes| E["Ledger + balance committed?"]
    E -->|No| E1["Check transaction/constraint/retry/error policy"]
    E -->|Yes| F["Final business effect confirmed"]
```

### 22.2. Ma trận triệu chứng và bằng chứng

| Hiện tượng | Nguyên nhân cần kiểm tra | Bằng chứng hữu ích |
| --- | --- | --- |
| Order CONFIRMED nhưng không có outbox | Hai writes không cùng transaction / event chưa insert | SQL logs, transaction boundary, orderId. |
| Outbox pending lâu, broker không có record | Publisher chưa chạy hoặc send fail | Publisher log, topic, bootstrap servers, error type. |
| Kafka producer ACK nhưng ledger không có | Consumer chưa ready, wrong group/topic, deserializer lỗi | Consumer group offsets, listener errors, DLT. |
| Event trong broker, listener ném ClassCastException | ValueDeserializer type mismatch | JSON serde config, type headers, trusted packages. |
| Ledger insert thành công rồi balance vẫn cũ | Transaction rollback hoặc update=0, cache stale | SQLState, DB fresh query, customer ID. |
| Balance tăng 80 thay vì 40 | Duplicate xử lý không idempotent | Event IDs, ledger rows, unique constraints, retries. |
| Ledger có một row nhưng balance tăng hai lần | Update balance chạy ngoài điều kiện insert thắng | SQL branch, transaction code, affected row counts. |
| `published_at` có giá trị nhưng không có ledger | Publisher ACK không phải consumer commit | RecordMetadata, listener status, DLT/offset. |
| Group offset đã qua record nhưng effect vẫn thiếu | Recovery/skip/DLT hoặc listener bug | Error handler policy, DLT record, DB transaction. |
| Awaitility timeout nhưng DB có row | Sai predicate/tenant ID, JPA cache, đọc replica | Fresh JDBC query, exact IDs, replica lag. |
| Test duplicate xanh quá nhanh | Assert trước khi replay tới listener | Committed group offset > duplicate offset / after-commit probe. |
| Test chỉ CI fail | Broker readiness, resource contention, container lifecycle | Versions, Docker logs, Hikari metrics, consumer assignment. |
| HTTP side effect lặp dù ledger chỉ một | Dispatcher retry sau unknown outcome, provider không idempotent | Request journal, stable key, provider effect ledger. |

### 22.3. Structured logs không lộ thông tin nhạy cảm

Ở mỗi hop nên có correlation fields nhất quán:

```text
eventId=<uuid>
orderId=<uuid>
customerId=<test-only uuid>
topic=<topic> partition=<n> offset=<n>
consumerGroup=<group>
schemaVersion=<n>
outboxState=PENDING|PUBLISHED
ledgerApplied=true|false
balanceDelta=<points>
errorClass=<exception type>
sqlState=<if available>
elapsedMs=<duration>
```

Với dữ liệu production, order/customer IDs có thể là PII/linkable identifiers; mask/hash và quản lý quyền truy cập log. Không log Kafka credentials, JWT, payment tokens, API keys hoặc raw payload nhạy cảm vào CI artifacts.

### 22.4. SQLSTATE không phải Kafka error code

Nếu PostgreSQL trả `23505` (unique conflict), `23503` (FK violation), `22003` (numeric overflow) hoặc `40P01` (deadlock), đó là DB error. Nếu producer trả `TimeoutException`/`SerializationException` hoặc consumer gặp deserialization error, đó là tầng Kafka/serde. Đừng catch mọi exception rồi coi là “temporary broker lag”; nó che nguyên nhân và có thể retry poison event vô hạn.

### 22.5. Phân biệt producer timeout và broker chắc chắn chưa nhận

Một producer timeout có thể có outcome unknown: broker nhận record nhưng ACK mất. Outbox vẫn pending và phải cho phép resend cùng event ID. Test/kết luận không được coi timeout là bằng chứng “Kafka không có record”. Trong production, metrics/offset/probe/reconciliation giúp xác định tình huống, nhưng business idempotency vẫn là tuyến phòng vệ.

### 22.6. Giữ first failure khi test flaky

Nếu một lần chạy đỏ rồi retry JUnit lần hai xanh:

- Giữ first failure stack/seed/fixture IDs;
- Lưu Kafka broker/consumer logs và outbox/ledger snapshot;
- Kiểm tra background jobs, context cache, topic/group offset;
- Replay với cùng versions và test order;
- Không lấy kết quả xanh ở lần retry để tuyên bố đã sửa race.

## 23. CI strategy cho bài tổng hợp producer–consumer

### 23.1. Phân tầng thời gian chạy

| Lớp kiểm thử | Frequency | Boundary | Oracle |
| --- | --- | --- | --- |
| Event contract/unit | Mọi PR | Pure serialization, schema validation, business mapping | JSON fields, schemaVersion, arithmetic. |
| PostgreSQL integration | Mọi PR | Real schema/transaction/unique constraints | Outbox + ledger atomicity. |
| Kafka integration happy + duplicate | Mọi PR hoặc selective merge gate | Real producer/broker/consumer + DB | Committed effect/offset/dedupe. |
| DLT/poison/fault-recovery | PR quan trọng hoặc nightly | Error handler, broker, retry, DB | Terminal state + no wrong effect. |
| Real HTTP adapter fake provider | PR theo rủi ro | RestClient/Jackson/HTTP socket | Request journal + accepted marker. |
| Multi-broker/rebalance/chaos | Nightly/release | Topology/failover | Recovery + business invariant. |
| Provider sandbox | Scheduled/release | External provider thật | IAM/auth/idempotency/response semantics. |

### 23.2. Không dùng một suite “monolith” cho tất cả

Một flow xuyên PostgreSQL + Kafka + HTTP có thể rất chậm nếu khởi tạo containers cho từng method. Chia tests theo risk:

- Nhiều unit tests cho pure logic nhanh.
- Một số integration tests bảo vệ DB migrations/transactions.
- Một số tests bảo vệ Kafka broker/serialization/consumer end-to-end.
- Một số tests bảo vệ external adapter wire contract.
- Contract/sandbox tests cho semantics provider mà fake không chứng minh.

Độ phủ tốt không đến từ số lượng assertions lặp lại trên cùng một mock, mà từ **đúng ranh giới** và các failure modes có oracle thực.

### 23.3. Pin dependencies và môi trường

Pin JDK, Spring Boot/Spring Kafka, Testcontainers versions, PostgreSQL/Kafka images, database migration và serializer/schema. Không dùng `latest` cho images trong gate quan trọng. Ghi versions vào failure report; nếu nâng Kafka, chạy lại suite để phát hiện thay đổi policy/config.

### 23.4. Kiểm tra integration tests thực sự chạy

Gradle/Maven task có thể chỉ discover classes `*Test` mà bỏ qua `*IT`; build xanh với 0 integration tests không có ý nghĩa. Dùng JUnit XML/test report xác nhận:

- Số integration test classes/methods được executed;
- Tags/filter và task tương ứng;
- Kafka/PostgreSQL containers thực sự start;
- Không có tests bị skip do profile/assumption sai;
- Failure artifacts được giữ sau CI đỏ.

### 23.5. Giới hạn tài nguyên khi parallel

Kafka, PostgreSQL, Spring context và Docker images cần CPU/RAM/ports. Chạy quá nhiều container instances cùng lúc có thể làm CI chậm hơn hoặc timeout do resource contention. Chọn parallelism theo budget thực, tách load/soak tests khỏi correctness gate và tránh hardcode host ports.

### 23.6. Quarantine flakiness chỉ là tạm thời

Nếu test bị quarantine do không ổn định, theo dõi first failure và có kế hoạch sửa; không xóa khỏi pipeline vô thời hạn vì “Kafka test hay flaky”. Thường nguyên nhân là shared fixture, consumer group readiness/offset, missing awaits, resource leak hoặc timeout bất nhất — đều có thể kiểm soát.

## 24. Anti-pattern: đường đi trông đủ nhưng không có bằng chứng tác dụng phụ

1. **Mock `KafkaTemplate`**, verify `send` được gọi rồi gọi đó là broker integration.
2. **Mock `@KafkaListener`**, trực tiếp invoke handler rồi gọi đó là Kafka consumer integration.
3. **Assert producer future success**, không query committed ledger/balance.
4. **Assert Kafka topic có bất kỳ record nào**, không filter event ID/key.
5. **Đặt test `@Transactional`**, fixture chưa commit nên listener thread không thấy.
6. **Gọi `Thread.sleep(1000)`**, coi listener chắc chắn đã xử lý.
7. **Dùng chung `consumerGroupId` cho probe và app**, làm probe lấy mất partition.
8. **Probe dùng `latest` sau khi publish**, vô tình bỏ qua event.
9. **Không kiểm tra schema version/JSON contract**, deserialize được nhưng semantics sai.
10. **Producer sinh event ID mới mỗi retry**, khiến consumer dedupe theo event ID thất bại.
11. **Consumer cập nhật balance trước rồi mới kiểm tra duplicate**, cộng điểm hai lần.
12. **Ledger insert/balance update ở hai transactions riêng**, partial effect khi lỗi.
13. **Nuốt exception trong listener và commit offset**, mất message không có effect.
14. **Retry poison event vô hạn**, consumer group bị kẹt.
15. **Coi DLT success là business success**, bỏ qua effect chưa xảy ra.
16. **Assert balance vẫn đúng ngay sau gửi duplicate**, message thứ hai chưa được xử lý.
17. **Coi Kafka offset là chứng cứ DB commit**, bỏ qua error handler/skip.
18. **Tự tin Kafka exactly-once bao trùm PostgreSQL/HTTP**, sai transaction boundary.
19. **Gọi HTTP provider trong DB transaction**, có external effect không rollback được.
20. **Không dùng stable idempotency key cho HTTP retries**, notification nhân đôi.
21. **Coi HTTP 202 là end-user delivery**, sai semantics provider.
22. **Dùng IDs/topic/group cố định toàn suite**, bị records cũ và test khác can thiệp.
23. **Cleanup TRUNCATE bảng shared**, xóa dữ liệu tests đang chạy.
24. **Stop containers khi listener/executor còn chạy**, tạo connection refused cho tests sau.
25. **Không ghi broker/container versions**, khó replay CI failure.
26. **Dùng `@DirtiesContext` để “xóa Kafka/DB state”**, context cache không phải data cleanup.
27. **Tăng timeout vô hạn**, che serializer/schema/consumer error.
28. **Chạy 0 `*IT` rồi báo gate xanh**, test discovery sai.
29. **Chỉ có happy path**, không kiểm tra duplicate, rollback hoặc terminal error.
30. **Cho fake HTTP server trả 202 mọi request**, không assert path/header/payload.

## 25. Bài tập thực hành theo tình huống

### Tình huống A — Producer gửi thành công, consumer không tạo ledger

Team chỉ có test `assertDoesNotThrow(() -> kafkaTemplate.send(...))`. Trên CI, producer gửi được nhưng consumer không chạy vì topic trong `@KafkaListener` viết sai.

**Định hướng:** giữ Kafka Testcontainers, topic được tạo có chủ đích, producer `send().get()` lấy metadata; chờ committed ledger/balance. Nếu listener sai topic, test phải timeout **có giới hạn** và giữ logs/consumer group metadata. Không mock listener để làm test xanh.

### Tình huống B — Một event được gửi hai lần, điểm thưởng tăng hai lần

Publisher crash sau ACK broker trước marker outbox, lần restart gửi lại `eventId` cũ. Consumer chạy `UPDATE balance = balance + 40` mỗi lần mà không có ledger unique guard.

**Định hướng:** dùng ledger unique `event_id`/`order_id` và transaction `INSERT ... ON CONFLICT DO NOTHING` trước khi cộng điểm. Test gửi duplicate thật qua Kafka, đợi group tiến qua record thứ hai, assert ledger=1 và balance=140.

### Tình huống C — Ledger có row nhưng customer balance không tăng

Listener ghi ledger trong transaction A, sau đó cập nhật customer ở transaction B; B fail vì customer missing/overflow.

**Định hướng:** đặt hai SQL writes trong cùng PostgreSQL transaction; fault-inject update failure sau insert, assert ledger rollback và balance unchanged. Không suy transaction đúng chỉ từ annotation.

### Tình huống D — Broker ACK rồi outbox marker update lỗi

Event đã vào Kafka nhưng `published_at` vẫn NULL. Worker đọc pending row và publish lại sau restart.

**Định hướng:** resend **cùng event ID/payload**; consumer idempotency đảm bảo effect một lần. Test state-based recovery như mục 14, sau đó có thể kiểm thử process/network crash riêng.

### Tình huống E — Test Kafka pass nhưng sai schema JSON

Consumer cùng JVM tự đọc Java record, team không có assertion raw payload. Một consumer bên ngoài cần field `awarded_points`, nhưng producer gửi `awardedPoints`.

**Định hướng:** công bố JSON/schema contract rõ, kiểm tra raw bytes/schema registry hoặc contract test với consumer bên ngoài. Test typed `JsonDeserializer` chỉ chứng minh tương thích với Java test type, không toàn bộ wire expectations.

### Tình huống F — DLT nhận event nhưng điểm không cộng

Message có `schemaVersion=99`, consumer reject, error handler gửi DLT. Team assert offset đã tiến và kết luận order hoàn tất.

**Định hướng:** DLT là terminal **failure/recovery state**, không phải business success. Test chờ DLT event ID, assert không có ledger effect, cảnh báo được ghi, và valid event sau đó vẫn xử lý được.

### Tình huống G — Kafka listener không thấy order vừa tạo

JUnit test `@Transactional` tạo order/outbox rồi publish event trước khi test transaction commit; listener thread dùng connection khác không thấy order.

**Định hướng:** fixture commit trước publish, gọi production service qua proxy, không bọc toàn test trong rollback. Đọc committed state từ connection độc lập.

### Tình huống H — Test duplicate xanh nhưng chỉ vì consumer chưa xử lý duplicate

Team publish record thứ hai rồi lập tức query balance vẫn 140. Mọi lần test đều xanh dù listener bị sửa thành cộng trùng.

**Định hướng:** đợi committed group offset vượt record thứ hai hoặc after-commit processing probe, sau đó mới assert effect. Nếu error handler có skip/DLT, kiểm tra thêm failure state.

### Tình huống I — Cùng group ID, probe đọc mất message của app

Test tạo `KafkaConsumer` thủ công nhưng dùng `GROUP_ID` của listener ứng dụng. Kafka rebalance phân chia partitions; ứng dụng đôi khi không thấy event.

**Định hướng:** probe dùng group khác, `earliest` nếu subscribe sau publish và filter đúng event ID; hoặc dùng record interceptor/test observer không can thiệp vào consumer group sản phẩm.

### Tình huống J — Two confirm requests, two outbox rows

Hai API instances cùng đọc `status=NEW` và cùng insert event nếu service không có row lock/guard/unique constraint.

**Định hướng:** `SELECT FOR UPDATE`/conditional update trong transaction và `UNIQUE(order_id)`. Test hai concurrent transactions qua barrier trước lock; assert một success, một conflict, outbox=1 và final balance đúng.

### Tình huống K — Test message ordering tự xanh bằng sort

Event update version 2 được xử lý trước version 1, projection bị ghi đè về state cũ. Test sort rows trước khi assert nên không phát hiện.

**Định hướng:** test event sequence/permutation có chủ đích, bảo vệ update bằng version predicate và assert final version không hồi quy. Kafka key/partition ordering không tự bảo vệ downstream async writes.

### Tình huống L — Consumer sai tenant nhưng ledger vẫn có một row

Listener xử lý event có `customerId` của tenant B trong khi order thuộc tenant A; assert chỉ `ledger count=1` nên vẫn xanh.

**Định hướng:** thêm tenant context/relationship validation, assert order/customer/tenant IDs chính xác ở ledger và business effect, test unauthorized/mismatched event không cập nhật dữ liệu. Foreign key riêng lẻ không tự xác minh cross-tenant relationship.

### Tình huống M — HTTP notification bị gửi hai lần khi provider timeout

Dispatcher gửi POST với random `Idempotency-Key` mới ở mỗi retry. Provider thực thi effect ở attempt đầu nhưng response bị mất; attempt hai gửi notification lần nữa.

**Định hướng:** stable idempotency key theo logical event, fake HTTP provider có effect ledger, đợi cả hai attempts; assert logical effect một lần. Provider sandbox contract vẫn cần nếu sản phẩm phụ thuộc idempotency behavior thực.

### Tình huống N — CI Kafka container mới nhưng Spring context cũ

Test class A dừng Kafka container, class B reuse cached Spring ApplicationContext có client bootstrap URL cũ.

**Định hướng:** khớp context/container lifecycle, dynamic properties có scope phù hợp hoặc `@DirtiesContext` khi cần; không dùng test container stopped với client singleton cũ. Ghi port/container ID trong diagnostics khi lỗi.

### Tình huống O — Chạy suite song song bị FK constraint failure

Test A dọn tất cả customers bằng `TRUNCATE CASCADE` trong khi test B consumer đang ghi ledger.

**Định hướng:** cleanup theo owned customer/order/event IDs sau khi listener hoàn tất; không dọn bảng shared. Nếu worker quét global outbox, dùng schema/database riêng hoặc workload namespace theo contract.

### Tình huống P — Producer retry đổi số điểm

Order vừa confirm có loyalty_points=40. Sau đó cấu hình chương trình thưởng đổi thành 50; publisher retry tính lại số điểm theo bảng hiện tại, gửi event ID cũ nhưng value mới.

**Định hướng:** outbox lưu bất biến giá trị event tại thời điểm commit, publisher serialize lại từ outbox, không tính lại business decision. Test thay config giả lập sau confirm trước publish để bảo đảm payload vẫn 40.

### Tình huống Q — Broker có record đúng nhưng API báo hoàn tất quá sớm

Controller trả response nói “đã cộng điểm” ngay sau insert outbox, trong khi Kafka consumer chưa xử lý.

**Định hướng:** định nghĩa `202 Accepted` cho async workflow hoặc chờ effect nếu API contract yêu cầu synchronous completion. Test API response tại boundary riêng, rồi await final committed balance; không nhập hai mốc thành một.

### Tình huống R — Kafka consumer ném lỗi nhưng offset vẫn commit

Error handler recover lỗi bằng cách skip record mà không DLT/alert; group tiến qua event và không có ledger.

**Định hướng:** test gửi event có lỗi xác định, kiểm tra retry/DLT/recovery records, đo final effect và alert. Không lấy group offset như business oracle.

### Tình huống S — Cộng điểm đúng nhưng Kafka event ID không đúng

Producer tạo event ID mới mỗi lần publish, consumer hiện đang dedupe bằng order ID nên balance vẫn đúng, nhưng downstream khác dedupe theo event ID sẽ thấy hai logical events.

**Định hướng:** assert `eventId` trong Kafka record bằng ID đã lưu ở outbox, test resend giữ cùng ID và payload; chỉ balance đúng chưa đủ để bảo vệ event identity contract.

### Tình huống T — Build xanh dù không có Kafka integration test nào chạy

Gradle test task chỉ match `*Test`, còn test class đặt tên `*IT` và task integration chưa được gọi.

**Định hướng:** kiểm tra JUnit XML/test discovery, task/tag filters và số methods executed. CI gate phải fail hoặc cảnh báo rõ khi integration suite kỳ vọng nhưng test count=0.

### Bài thực hành tổng hợp — Tự chứng minh cả bốn hop

Thiết kế một suite theo các bước:

1. Tạo `customerId`/`orderId` độc lập và fixture đã commit.
2. Confirm order qua Spring service thật; assert status + outbox event trong cùng DB.
3. Publish đúng event ID qua KafkaTemplate thật; assert broker RecordMetadata.
4. Dùng probe group khác đọc record thật, so key/JSON version/amount/IDs.
5. Chờ consumer app group xử lý và query ledger/balance đã commit.
6. Gửi lại cùng event; chờ group offset đi qua duplicate; assert no double credit.
7. Giả lập marker outbox chưa commit sau ACK, resend và kiểm tra idempotency.
8. Tạo DB failure sau ledger insert, assert rollback balance+ledger.
9. Tạo invalid schema event, chờ DLT/terminal state và kiểm tra no wrong effect.
10. Kiểm tra hai confirmations concurrent, một outbox/one reward.
11. Mở rộng tạo notification intent cùng transaction rồi gửi qua HTTP fake server.
12. Fake HTTP response 503/unknown outcome, retry cùng idempotency key, đợi logical-effect ledger.
13. Chạy riêng, chạy suite, random order/parallel theo ownership và ghi seed fail.
14. Giữ diagnostics producer ACK, group offsets, SQLSTATE, outbox/ledger snapshots.
15. Xác nhận JUnit thật sự thực thi toàn bộ các `*IT` đã đăng ký.

Với mỗi test, ghi rõ **Given – When – Then**, transaction boundary, ranh giới thật/giả, operation identity, expected committed state, điều kiện chờ, thời hạn và điều **chưa** được chứng minh. Không dùng broker ACK hoặc một method verification để thay thế oracle của final business effect.

## 26. Checklist trước khi coi flow producer–broker–consumer đạt yêu cầu

### 26.1. Hợp đồng và event identity

- [ ] Đã định nghĩa business invariant của final side effect (một order, một reward).
- [ ] Event có `eventId`, `orderId`, `customerId`, amount và schemaVersion rõ ràng.
- [ ] Producer tái gửi cùng event ID/key/payload qua retries.
- [ ] Consumer kiểm tra version và business fields cần thiết.
- [ ] Kafka key/partition semantics phù hợp thứ tự cần bảo vệ.
- [ ] Không coi một random event ID mới là idempotency key hợp lệ cho cùng operation.

### 26.2. Producer và outbox

- [ ] Order state và outbox row được commit trong cùng PostgreSQL transaction.
- [ ] Có unique constraint phù hợp để tránh confirm/outbox duplicate.
- [ ] Fixture migration/DDL thật chạy trên PostgreSQL Testcontainers.
- [ ] Publisher chỉ đọc outbox đã commit.
- [ ] KafkaTemplate/serializer/network/broker thật được thực thi; không mock.
- [ ] Producer metadata topic/partition/offset được assert chính xác.
- [ ] Outbox chỉ mark published sau ACK theo policy.
- [ ] Nếu outcome send unknown, outbox cho phép resend cùng stable event ID.
- [ ] Test crash window sau ACK/before marker không nhân đôi điểm.

### 26.3. Broker và consumer

- [ ] Kafka Testcontainers thực sự start và topic được tạo đúng partitions.
- [ ] Consumer group/offset policy được cấu hình rõ.
- [ ] `@KafkaListener` chạy thật, không chỉ mock/invoke trực tiếp.
- [ ] JSON serde/headers/trusted packages đúng contract.
- [ ] Probe consumer dùng group khác, filter event ID và không làm app rebalance.
- [ ] Consumer DB transaction bao trùm ledger + balance.
- [ ] Unique ledger guard chặn duplicate theo event và business operation.
- [ ] Affected row counts/DB errors không bị nuốt rồi ACK sai.
- [ ] Negative/poison message có retry/DLT policy và không làm mất silently.
- [ ] Offset progress không bị coi là bằng chứng side effect nếu handler recover/skip.

### 26.4. Tác dụng phụ cuối cùng

- [ ] Test assert ledger đúng event/order/customer/amount.
- [ ] Test assert balance delta chính xác, không chỉ count ledger.
- [ ] Assertions đọc DB committed state qua transaction/connection phù hợp.
- [ ] Duplicate test đợi second attempt được xử lý trước khi assert effect.
- [ ] Nếu HTTP notification là phần contract, client/socket/JSON/header được test thật tới fake provider.
- [ ] HTTP retry dùng stable idempotency key và đo logical effect riêng request attempts.
- [ ] Không gọi HTTP trong local DB transaction rồi giả định rollback được external effect.
- [ ] Không coi provider `202` là end-user delivery khi contract chỉ là accept.

### 26.5. Test harness và CI

- [ ] Test tạo customer/order/event IDs độc lập, không dùng state test khác.
- [ ] Fixture đã commit trước khi Kafka listener/HTTP worker cần đọc.
- [ ] Không có outer test transaction che business commits.
- [ ] Cleanup đúng foreign-key order, chỉ trên IDs sở hữu.
- [ ] Background tasks/listener/probe không còn thao tác fixture khi teardown.
- [ ] Spring context lifetime tương thích container lifetime và dynamic ports.
- [ ] Fixed Clock không bị nhầm với Kafka/database wall clock.
- [ ] Awaitility/producer futures/AdminClient queries có deadlines hữu hạn.
- [ ] Không dùng `Thread.sleep` làm oracle cho eventual consistency.
- [ ] Có diagnostics theo event ID, group, partition, offset, SQLSTATE.
- [ ] Test chạy riêng, suite, đảo thứ tự và parallel khi resource ownership cho phép.
- [ ] Docker images/JDK/Spring/Testcontainers versions được pin/ghi nhận.
- [ ] CI report xác nhận các `*IT` thật sự executed (không phải 0).
- [ ] Lỗi first-attempt được giữ; retry JUnit không che race/failure.
- [ ] Kết luận test nêu rõ những phần production cluster/provider chưa được kiểm chứng.

## 27. Kết luận

**Producer gửi thành công chưa phải là nghiệp vụ thành công.** Muốn chứng minh luồng sự kiện tích hợp, cần đi hết bốn chặng: **producer → Kafka broker → consumer → tác dụng phụ đã commit**. Bài thực hành đã thiết lập một đường đi có observable evidence ở từng hop: PostgreSQL order/outbox transaction, KafkaTemplate broker ACK kèm topic/partition/offset, Spring Kafka listener thực, và PostgreSQL ledger/số dư cuối cùng. Trong bản mở rộng, notification HTTP được kiểm tra qua client thật và fake server ở ranh giới giao thức.

Điểm khó của event-driven integration test không chỉ là chờ dữ liệu xuất hiện, mà là **không để kết luận xanh giả**. Broker ACK không thay consumer commit; consumer offset không thay ledger assertion; việc gửi duplicate không chứng minh idempotency nếu test assert trước khi duplicate được xử lý; HTTP 202 không có nghĩa người dùng đã nhận notification. Vì Kafka và PostgreSQL không tự chia sẻ transaction, outbox bảo đảm ý định phát event bền vững, còn ledger unique guard và consumer transaction ngăn tác dụng phụ nhân đôi khi redelivery.

Cuối cùng, suite chỉ đủ tin cậy khi test dùng **fixture riêng, transaction boundaries thật, consumer group/topic ownership rõ, bounded await và diagnostics theo event ID**, đồng thời chạy được cả riêng lẻ lẫn trong CI có đảo thứ tự/parallel phù hợp. Khi một lỗi về SQL migration, serializer, topic, consumer, retry, DLT hoặc side effect xuất hiện, **test phải đỏ với bằng chứng đủ phân biệt chặng lỗi**. Đó là tiêu chuẩn thực chất của bài kiểm thử tích hợp tổng hợp, chứ không phải số lượng mocks hay số lần `verify(send)`.
