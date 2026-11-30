# Ghi sự kiện nghiệp vụ nhất quán với Transactional Outbox trên Alibaba Cloud

Một người dùng thanh toán đơn hàng trong ứng dụng Spring Boot chạy trên Alibaba Cloud ACK. Backend cần **ghi trạng thái đơn hàng vào ApsaraDB RDS for MySQL**, đồng thời **phát OrderPaid đến ApsaraMQ for RocketMQ** để logistics, điểm thưởng và thông báo xử lý. Nếu ghi database thành công mà broker lỗi, sự kiện có thể mất. Nếu gửi message trước rồi transaction RDS rollback, downstream có thể giao hàng cho đơn chưa thanh toán. Đây là **dual-write problem**: hai hệ lưu trữ độc lập không nằm trong cùng một transaction ACID.

**Transactional Outbox** giải quyết bằng cách ghi **thay đổi nghiệp vụ và một bản ghi sự kiện chờ phát trong cùng local database transaction**. Một relay độc lập đọc các sự kiện đã commit rồi gửi lên broker; khi gửi thành công, relay đánh dấu/tiến hành checkpoint. Nhờ vậy, một sự kiện hợp lệ có thể được **phát cuối cùng sau khi broker phục hồi**, mà không phải kéo broker vào transaction RDS.

Tuy nhiên, Outbox thường bảo đảm **at-least-once delivery**, không phải **exactly-once side effects**: có thể xảy ra tình huống broker đã nhận message nhưng acknowledgment bị mất, relay phát lại, consumer nhận trùng. Vì vậy bài này thiết kế cả **producer outbox, relay, RocketMQ consumer idempotency, ordering, observability, reconciliation** và giới hạn vận hành.

Bài thuộc chương **Tích hợp dịch vụ trong Java** của mô-đun **CLOUD_PROVIDERS_ALIBABA**: tích hợp hệ thống Java/Spring Boot với RDS, VPC, ECS/ACK, ApsaraMQ, Data Transmission Service (DTS), RAM, SLS, ARMS và giám sát chi phí. Nội dung hướng tới triển khai an toàn, có khả năng mở rộng, khôi phục sau lỗi, kiểm thử được và không đánh đổi tính đúng đắn nghiệp vụ để có dashboard đẹp.

> **Phạm vi và mốc thông tin: 29/11/2026.** Ví dụ dùng Java 17+, Spring Boot 3.x, RDS MySQL tương thích MySQL 8, RocketMQ 5.x và một số tính năng DTS có điều kiện. Version, region, instance type, broker topic MessageType, IAM/ACL và phí phải đối chiếu sản phẩm thực tế. Các ví dụ đều dành cho **môi trường lab**, không thực thi lệnh xóa bảng, phát message sản xuất hoặc thay cấu hình RDS production khi chưa được phê duyệt.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân tích lỗi **dual-write DB → MQ** và phân biệt Outbox với gửi sự kiện trong transaction hoặc ngay sau commit.
2. Thiết kế schema Outbox có **eventId, aggregateId, aggregateVersion, payload, schemaVersion, trạng thái chuyển tiếp, attempt, lease/fencing**.
3. Ghi **orders + outbox_events** trong đúng một transaction ApsaraDB RDS qua Spring **@Transactional, JdbcTemplate/JPA**.
4. Giải thích vì sao **@TransactionalEventListener(AFTER_COMMIT)** hoặc gửi RocketMQ trong callback sau commit **không tự tạo durable Outbox**.
5. Viết relay **polling** an toàn với **SELECT ... FOR UPDATE SKIP LOCKED**, bounded batches, retry/backoff, lease và optimistic fencing.
6. Chứng minh **broker ACK lost** có thể tạo duplicate dù outbox được triển khai đúng; xây consumer idempotent bằng unique eventId.
7. Xử lý **thứ tự per aggregate** khi có nhiều publishers, hiểu vì sao SKIP LOCKED có thể làm **version 2 publish trước version 1**.
8. So sánh **application poller** với **DTS RDS MySQL → RocketMQ CDC**, hiểu binlog retention, topic type và ordering constraints.
9. Phân biệt **RocketMQ normal/ordered/transactional messages**, 5.x MessageGroup và lựa chọn phù hợp cho Outbox.
10. Thiết kế **retry, poison events, DLQ, replay, retention, reconciliation, metrics, SLO, RAM/VPC/security, cost** và fault-injection tests.

## 2. Vì sao cần Transactional Outbox?

### 2.1 Lỗi khi ghi DB trước, gửi message sau

~~~mermaid
sequenceDiagram
  participant C as Client
  participant API as Spring Boot Order API
  participant DB as RDS MySQL
  participant MQ as RocketMQ
  C->>API: Confirm payment
  API->>DB: BEGIN + UPDATE order=PAID
  DB-->>API: COMMIT OK
  API->>MQ: Send OrderPaid
  MQ--xAPI: Broker unavailable / timeout
  Note over API,DB: Order PAID persists
  Note over MQ: No reliable event handoff
~~~

Nếu process chết sau **COMMIT** nhưng trước khi send, không còn task bền vững nào yêu cầu gửi lại OrderPaid. Cơ chế retry tại thời điểm client gửi request **không đáng tin cậy**, vì có thể user đã nhận HTTP timeout và không thử lại, hoặc retry tạo side effects khác.

### 2.2 Lỗi khi gửi message trước, commit DB sau

~~~mermaid
sequenceDiagram
  participant API as Spring Boot Order API
  participant MQ as RocketMQ
  participant LOG as Logistics Consumer
  participant DB as RDS MySQL
  API->>MQ: Send OrderPaid
  MQ-->>API: Send ACK
  MQ->>LOG: Deliver OrderPaid
  LOG->>LOG: Create shipment
  API->>DB: Update order in transaction
  DB--xAPI: Rollback (deadlock / invalid invariant)
  Note over LOG: Shipment created for unpaid order
~~~

Gửi message trước commit cũng không thể bảo đảm downstream nhìn thấy dữ liệu nhất quán. Nếu consumer đọc RDS, nó có thể đọc order ở trạng thái cũ hoặc chưa thấy row.

### 2.3 Gửi MQ trong @Transactional không làm nó thuộc RDS transaction

~~~java
@Transactional
public void payOrder(String orderId) {
    orderRepository.markPaid(orderId);
    rocketMqPublisher.publishOrderPaid(orderId);
}
~~~

Annotation **@Transactional** chỉ bao phủ các tài nguyên database được transaction manager thực tế quản lý. Một client RocketMQ thông thường **không tự tham gia vào local JDBC transaction**. Ba lỗi thường gặp:

- **Broker ACK rồi DB rollback:** event rò rỉ khỏi transaction.
- **DB commit sau khi MQ send timeout:** ambiguous broker side effect và app có thể rollback DB dù broker đã nhận.
- **Network call giữ DB row locks:** transaction dài, lock wait tăng, p99 trễ, tạo cascading failures.

### 2.4 Gửi từ AFTER_COMMIT cũng có khoảng trống

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void whenPaid(OrderPaidEvent event) {
    rocketMqPublisher.send(event);
}
~~~

Callback sau commit tránh gửi sự kiện cho transaction đã rollback, **nhưng không durable**: app có thể chết sau DB commit trước callback hoặc callback/send lỗi, và payload sự kiện chỉ còn trong memory. **@Async** trên callback càng không thay một work queue bền. Dùng **Outbox row commit cùng domain write** hoặc pattern transactionally equivalent.

## 3. Kiến trúc Outbox end-to-end trên Alibaba Cloud

~~~mermaid
flowchart LR
  CLIENT["Web / Mobile"] --> API["orders-api Spring Boot on ACK/ECS"]
  API --> TX["RDS ACID transaction"]
  TX --> ORD["orders table"]
  TX --> OUT["outbox_events table"]
  OUT --> RELAY["Outbox relay: Spring Boot poller"]
  RELAY --> MQ["ApsaraMQ for RocketMQ 5.x"]
  MQ --> SHIP["shipping-consumer"]
  MQ --> POINTS["loyalty-consumer"]
  MQ --> NOTIF["notification-consumer"]
  SHIP --> DEDUP1["RDS consumer inbox / idempotent state"]
  POINTS --> DEDUP2["RDS consumer inbox / ledger"]
  NOTIF --> DEDUP3["Provider send ledger"]
  OUT -. "Optional alternative" .-> DTS["DTS CDC relay"]
  DTS -. "One path only" .-> MQ
  API -. "Traces" .-> OBS["ARMS / SLS / CloudMonitor"]
  RELAY -. "Lag, retries" .-> OBS
  MQ -. "Retries / DLQ" .-> OBS
~~~

Đường **poller** và **DTS CDC** là **hai lựa chọn relay**, không chạy song song cùng một nguồn trừ khi có thiết kế dedup/transition được kiểm soát. Nếu cả poller lẫn DTS cùng publish một outbox insert vào cùng topic, mọi event sẽ bị nhân đôi.

### 3.1 Đặc tính ở từng ranh giới

| Ranh giới | Điều được bảo đảm với điều kiện | Điều không tự được bảo đảm |
| --- | --- | --- |
| Spring Boot → RDS | UPDATE domain và INSERT outbox commit/rollback cùng transaction | Thành công của RocketMQ |
| RDS → relay | Row đã commit tồn tại để retry; nếu retention/backup đúng | Relay luôn chạy hoặc luôn đọc ngay |
| Relay → RocketMQ | Có thể retry đến khi send ACK thành công | Chính xác một lần publish |
| RocketMQ → consumer | Delivery/retry trong retention/limits của topic/consumer group | Chính xác một lần business effect |
| Consumer → RDS/downstream | Local transaction + dedup tránh lặp DB write | Chắc chắn không gửi trùng HTTP/email với hệ ngoài |
| End-to-end | Eventual consistency có deadline, kiểm soát failure modes | Distributed ACID, zero lag, global ordering |

### 3.2 Một logical event cần những định danh gì?

~~~json
{
  "eventId": "7f4f62d4-2a1f-4a77-9ab5-441b10101010",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T05:30:00Z",
  "correlationId": "req-1001",
  "causationId": "payment-confirm-1001",
  "payload": {
    "orderId": "order-1001",
    "paymentStatus": "PAID",
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

**eventId** định danh **logical event** xuyên broker retries và replays; **broker message ID** chỉ định danh một instance message và có thể khác mỗi lần relay publish. **aggregateId + aggregateVersion** giúp phát hiện out-of-order/gap; **correlationId** nối traces, không phải idempotency key của consumer.

## 4. Những bất biến nghiệp vụ cần bảo vệ

Với Order:

~~~text
PENDING --(payment confirmed)--> PAID --(shipping confirmed)--> SHIPPED

Business invariants:
  - One order cannot be charged twice for same operationId.
  - OrderPaid exists only if canonical order status became PAID.
  - Each logical state transition has stable aggregateVersion.
  - Consumers cannot apply a stale version over a newer one.
  - Notification failure must not roll back an already-paid order.
~~~

### 4.1 Một sự kiện không được xuất hiện trước khi domain state commit

Trong transaction order update, phải **tính event payload từ state đã được xác nhận**, không lấy trực tiếp fields user chưa validate. Nếu một order đang ở PAID mà client gửi paid callback lặp, không insert thêm một OrderPaid mới nếu nghiệp vụ chỉ cho phép một chuyển trạng thái.

### 4.2 Business facts và commands không giống nhau

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Domain event/fact** | OrderPaid, InventoryReserved | Một sự thật nghiệp vụ đã commit |
| **Command** | ReserveInventory, CapturePayment | Yêu cầu bên nhận thử thực hiện tác vụ |
| **Integration event** | OrderPaidV1 | Contract công khai cho consumers |
| **Audit event** | UserChangedAddress | Lịch sử có thể chứa dữ liệu nhạy cảm, retention riêng |

Một event **OrderPaid** chỉ nên phát khi nguồn sự thật xác nhận tiền đã được ghi nhận đúng. Nếu PSP response timeout sau capture, domain state có thể là **PAYMENT_RECONCILING**, không phát OrderPaid giả để “giữ tiến độ”.

### 4.3 Tính đúng đắn dựa trên nhiều lớp

**Outbox** đảm bảo không mất dấu intent publish khi domain transaction thành công. **Broker retry/retention** giúp giao đến consumer. **Inbox/dedup + state guard** bảo vệ side effects. **Reconciliation** phát hiện những lỗi vượt thời hạn retention hoặc đã trót bị skip.

Không có một annotation Spring, một cờ RocketMQ hay một database index duy nhất thay được cả bốn lớp.

## 5. Thiết kế schema ApsaraDB RDS MySQL

### 5.1 Bảng orders và request dedup

~~~sql
-- MySQL 8 lab only. Không chạy trên RDS production.
CREATE TABLE orders_demo (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  client_request_id VARCHAR(128) NOT NULL,
  status VARCHAR(24) NOT NULL,
  version BIGINT NOT NULL DEFAULT 0,
  total_minor BIGINT NOT NULL,
  currency CHAR(3) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_request (tenant_id, client_request_id),
  KEY idx_status (status)
) ENGINE=InnoDB;
~~~

**client_request_id** giảm khả năng hai HTTP POST retries tạo hai orders khác nhau; trong hệ thật cần xác thực tenant và **so sánh request spec hash** để cùng key nhưng payload khác được trả 409, không nhận như duplicate hợp lệ.

### 5.2 Bảng outbox_events

~~~sql
CREATE TABLE outbox_events_demo (
  event_id CHAR(36) COLLATE utf8mb4_bin NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  aggregate_type VARCHAR(64) NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  correlation_id VARCHAR(128) NULL,
  traceparent VARCHAR(128) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'NEW',
  attempts INT NOT NULL DEFAULT 0,
  available_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  claim_owner VARCHAR(128) NULL,
  claim_until DATETIME(6) NULL,
  fencing_version BIGINT NOT NULL DEFAULT 0,
  broker_message_id VARCHAR(128) NULL,
  last_error_code VARCHAR(80) NULL,
  last_error_summary VARCHAR(500) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  published_at DATETIME(6) NULL,
  UNIQUE KEY uq_event_version
    (tenant_id, aggregate_type, aggregate_id, aggregate_version, event_type),
  KEY idx_dispatch (status, available_at, created_at),
  KEY idx_claim (status, claim_until),
  KEY idx_aggregate_version
    (tenant_id, aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB;
~~~

**Mẫu schema này phục vụ poller**, không bắt buộc cho **CDC-only relay**. Với CDC, có thể dùng outbox **append-only** và phát trên INSERT, tránh ghi thêm trạng thái PUBLISHED làm binlog phát ra update events không mong muốn. **Unique key** theo aggregate/version/event type giả định mỗi transition phát tối đa một event của mỗi loại; nếu domain có thể phát nhiều cùng loại trên một version, thay bằng **event sequence** hoặc event ID theo business contract.

### 5.3 Trạng thái relay

| State | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| **NEW** | Row đã commit, chưa được claim | Relay lấy công việc |
| **CLAIMED** | Worker có lease/fencing | Gửi message |
| **RETRY** | Attempt thất bại/ambiguous, chờ backoff | Retry khi available_at |
| **PUBLISHED** | Relay nhận send receipt/ACK và ghi DB | Retain cho audit, rồi archive theo policy |
| **QUARANTINED** | Payload/schema/config lỗi không thể tự sửa | Operator xem và replay có approval |

**PUBLISHED không đồng nghĩa tất cả consumers đã xử lý xong.** Một consumer có thể retry hoặc vào DLQ sau khi relay đánh dấu PUBLISHED. Cần theo dõi riêng producer delivery và consumer business completion.

### 5.4 Ràng buộc transaction

- Bảng nghiệp vụ và Outbox phải nằm trong **cùng transaction manager, cùng RDS primary/transactional database**.
- Dùng InnoDB transactional tables; không ghi outbox qua **một DataSource khác** với transaction riêng mà giả là atomic.
- Không đặt outbound RocketMQ send bên trong transaction RDS.
- Payload được build/serialize trước hoặc trong transaction, nếu serialize thất bại **rollback cả domain update và outbox INSERT**.
- Tránh một transaction quá dài với remote API calls/locks; kéo dài RDS transaction làm tăng p99.
- Dùng DB permissions tối thiểu cho writer, relay và consumer inbox; hạn chế SELECT payload có PII.

## 6. Spring Boot @Transactional: ghi domain và outbox cùng một lần commit

### 6.1 Maven dependencies minh họa

~~~xml
<!-- Pom có Spring Boot parent/BOM version được pin và security review. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Nếu dùng JPA, thêm spring-boot-starter-data-jpa và đảm bảo **repository domain + outbox** dùng cùng EntityManager/transaction manager. Dùng Spring JDBC để minh họa rõ hai SQL statements. Không đưa DB password hoặc RocketMQ credentials vào pom.xml.

### 6.2 Command handler mẫu

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.Map;
import java.util.UUID;

@Service
public class PayOrderService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public PayOrderService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public String confirmPaid(String tenantId, String orderId,
                              String paymentOperationId) {
        // Business preconditions and PSP reconciliation are required
        // before calling this method; do not trust an unauthenticated callback.
        int updated = jdbc.update(
            "UPDATE orders_demo SET status='PAID', version=version+1 " +
            "WHERE tenant_id=? AND order_id=? AND status='PENDING'",
            tenantId, orderId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Order missing or not in PENDING state");
        }

        Long version = jdbc.queryForObject(
            "SELECT version FROM orders_demo WHERE tenant_id=? AND order_id=?",
            Long.class, tenantId, orderId);

        Long amountMinor = jdbc.queryForObject(
            "SELECT total_minor FROM orders_demo " +
            "WHERE tenant_id=? AND order_id=?",
            Long.class, tenantId, orderId);
        String currency = jdbc.queryForObject(
            "SELECT currency FROM orders_demo " +
            "WHERE tenant_id=? AND order_id=?",
            String.class, tenantId, orderId);

        String eventId = UUID.randomUUID().toString();
        String payload;
        try {
            payload = mapper.writeValueAsString(Map.of(
                "eventId", eventId,
                "eventType", "OrderPaid",
                "schemaVersion", 1,
                "orderId", orderId,
                "aggregateVersion", version,
                "amountMinor", amountMinor,
                "currency", currency,
                "paymentOperationId", paymentOperationId));
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Serialize event failed", e);
        }

        jdbc.update(
            "INSERT INTO outbox_events_demo " +
            "(event_id,tenant_id,aggregate_type,aggregate_id," +
            "aggregate_version,event_type,schema_version,payload_json,status) " +
            "VALUES (?,?, 'Order', ?,?,'OrderPaid',1,?,'NEW')",
            eventId, tenantId, orderId, version, payload);

        return eventId;
    }
}
~~~

**Giá trị thực tế cần cải thiện:** kiểm tra callback signature và **paymentOperationId unique** trước khi đánh dấu PAID; cập nhật idempotently khi callback lặp; kiểm tra tenant ownership/authorization. Mẫu chủ động **throw** nếu status không PENDING để cả UPDATE và INSERT rollback; production nên trả **đã xử lý trước đó** nếu cùng paymentOperationId và có đủ bằng chứng.

### 6.3 Vì sao cùng transaction thực sự atomic?

~~~text
BEGIN
  UPDATE orders_demo SET status='PAID', version=version+1 ...
  INSERT outbox_events_demo(eventId, aggregateVersion, payload, NEW)
COMMIT

If UPDATE or INSERT fails:
  ROLLBACK both.

If process crashes after COMMIT:
  Both rows are durable and relay may publish later.
~~~

**Spring @Transactional** cần được kích hoạt qua Spring proxy thật: public method gọi từ bean khác, không self-invocation, không spawn @Async thread trong cùng transaction rồi kỳ vọng context tự theo. Check cả **rollback rules**: mặc định RuntimeException/Error rollback; checked exception cần cấu hình nếu muốn rollback.

### 6.4 Payload snapshot hay chỉ aggregate ID?

| Dạng | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Event-carried state** | Consumer xử lý được từ event payload, không query DB nguồn | Schema/PII lớn, event stale khi replay |
| **Thin event (ID/version)** | Payload nhỏ, privacy tốt hơn | Consumer phải gọi API/DB, tạo coupling/latency |
| **Hybrid** | ID/version và những field đã chuẩn hóa | Cần versioning và access control |

OrderPaid nên chứa **facts cần thiết tại thời điểm commit**, ví dụ orderId, payment state, amount minor, currency, aggregateVersion; không chứa số thẻ, address đầy đủ hoặc secret. Nếu consumer phải hỏi lại trạng thái nguồn, vẫn phải xử lý **race giữa event version cũ và state mới**.

## 7. Ma trận crash points của Outbox

| Thời điểm lỗi | Domain row | Outbox row | Broker | Cách phục hồi |
| --- | --- | --- | --- | --- |
| Trước transaction | Chưa đổi | Chưa có | Chưa gửi | Client retry với request idempotency |
| Sau UPDATE, trước INSERT | Chưa commit | Chưa commit | Chưa gửi | RDS rollback cả hai |
| Sau INSERT, trước COMMIT | Chưa commit | Chưa commit | Chưa gửi | RDS rollback cả hai |
| Sau COMMIT, trước relay claim | Đã đổi | NEW durable | Chưa gửi | Relay thấy row và gửi |
| Sau relay claim, trước gửi | Đã đổi | CLAIMED | Chưa gửi | Lease hết, reclaim |
| Broker lưu message, ACK bị mất | Đã đổi | CLAIMED/RETRY | Đã nhận | Relay gửi lại; consumer dedup |
| Broker ACK, relay crash trước UPDATE | Đã đổi | CLAIMED | Đã nhận | Lease hết, gửi lại; consumer dedup |
| Relay UPDATE PUBLISHED thành công | Đã đổi | PUBLISHED | Đã nhận | Consumer xử lý hoặc retry độc lập |
| Consumer commit DB, ACK broker mất | Đã đổi | PUBLISHED | Redelivery | Consumer dedup, ACK lần sau |
| Consumer ACK rồi external email chưa gửi | Đã đổi | PUBLISHED | Không chắc redelivery | Lỗi thiết kế; cần consumer outbox hoặc ACK sau durable handoff |

**Điểm phải chấp nhận:** Outbox không thể phân biệt luôn trường hợp **broker ACK lost** với **broker chưa nhận**. Để không mất sự kiện, relay có thể gửi lại; kết quả là **duplicate delivery**, được giải quyết tại consumer bằng **eventId**.

### 7.1 At-most-once vs at-least-once

~~~text
Mark PUBLISHED before send:
  Crash between mark and send -> message LOST

Send then mark PUBLISHED:
  Crash between send and mark -> message may DUPLICATE
  No permanent loss if event retained + replay worker works

Correct outbox delivery baseline:
  Send first, persist ACK marker second, accept duplicates.
~~~

**Không đánh dấu PUBLISHED khi chỉ enqueue một Future** hoặc khi send async callback chưa xác nhận broker ACK. Nếu publish async, đợi **SendReceipt** tương ứng và xử lý timeout/exception, không suy rằng request accepted locally là broker durable.

### 7.2 Broker ACK không tương đương consumer commit

Một RocketMQ send receipt có **Message ID**, cho biết broker đã tiếp nhận message theo hợp đồng SDK/edition; không có nghĩa shipping-service đã tạo vận đơn hoặc email đã gửi. Trạng thái PUBLISHED là **producer-level**, còn **consumer state** phải được theo dõi riêng.

## 8. Relay Polling với SKIP LOCKED

### 8.1 Vì sao cần claim trước khi publish?

Nếu năm ACK replicas cùng chạy một scheduler query **status=NEW** mà không có lock/lease, tất cả có thể lấy cùng event và cùng gửi. Duplicates vẫn có thể được consumer xử lý, nhưng **tốn QPS, phí và gây contention** không cần thiết. Poller phải claim công việc có transaction ngắn, sau đó gửi broker ngoài transaction.

### 8.2 SQL chọn batch trong transaction ngắn

~~~sql
-- Poller for MySQL 8 / InnoDB. Must execute in explicit transaction.
START TRANSACTION;

SELECT event_id
FROM outbox_events_demo
WHERE
  (status IN ('NEW', 'RETRY') AND available_at <= UTC_TIMESTAMP(6))
  OR (status = 'CLAIMED' AND claim_until < UTC_TIMESTAMP(6))
ORDER BY created_at, event_id
LIMIT 50
FOR UPDATE SKIP LOCKED;

-- App loops selected event_id list, assigns same worker claim:
-- UPDATE ... SET status='CLAIMED', claim_owner=:worker,
-- claim_until=UTC_TIMESTAMP(6) + INTERVAL 30 SECOND,
-- fencing_version=fencing_version+1 WHERE event_id=:eventId;

COMMIT;
~~~

**SKIP LOCKED** tránh đợi rows đang bị worker khác giữ, thích hợp **queue-like tables** theo [MySQL SELECT reference](https://dev.mysql.com/doc/refman/8.0/en/select.html). Nhưng nó trả **inconsistent view** theo thiết kế và **không bảo đảm thứ tự FIFO**. Kiểm tra replication mode/engine version vì MySQL cảnh báo SKIP LOCKED không an toàn với statement-based replication.

### 8.3 Claim expired lease

Nếu worker crash sau claim, row không được để CLAIMED vĩnh viễn; khi **claim_until** hết, worker khác có thể claim lại **cùng eventId**. Fencing_version tăng để owner trước không ghi đè state owner mới; nhưng không huỷ được message đã gửi tới broker.

~~~sql
-- Trong transaction claim:
UPDATE outbox_events_demo
SET status = 'CLAIMED',
    claim_owner = ?,
    claim_until = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 30 SECOND),
    fencing_version = fencing_version + 1,
    attempts = attempts + 1
WHERE event_id = ?;
~~~

Trong production nên **thống nhất thời gian UTC** ở app/JDBC/RDS session. Chỉ một update hợp lệ cho row vừa SELECT ... FOR UPDATE trong transaction. Timeout lease phải dài hơn send timeout/batch duration, hoặc worker có **renewal lease** phù hợp.

### 8.4 Không giữ DB transaction trong khi chờ broker

~~~text
Claim transaction:
  SELECT FOR UPDATE SKIP LOCKED
  UPDATE lease/fence/attempts
  COMMIT (<short milliseconds>)

Outside DB transaction:
  RocketMQ send with bounded timeout

Completion transaction:
  UPDATE ... WHERE owner/fence matches
  COMMIT
~~~

Nếu giữ row lock xuyên toàn bộ TCP send, một broker outage có thể làm **RDS connections cạn và blocking SQL tăng**, lan lỗi về cả orders-api.

### 8.5 SQL hoàn tất an toàn với fencing

~~~sql
-- Sau broker send ACK; chỉ owner/lease attempt hiện tại được sửa.
UPDATE outbox_events_demo
SET status = 'PUBLISHED',
    published_at = UTC_TIMESTAMP(6),
    broker_message_id = ?,
    claim_owner = NULL,
    claim_until = NULL,
    last_error_code = NULL
WHERE event_id = ?
  AND status = 'CLAIMED'
  AND claim_owner = ?
  AND fencing_version = ?;
~~~

Nếu rowsUpdated=0, worker bị stale hoặc event đã được xử lý bởi owner mới; **không ghi đè**, ghi metric stale_claim_completion rồi để reconciler xem. Broker có thể đã nhận send từ stale worker, nên duplicate downstream vẫn có thể xảy ra.

### 8.6 Khi send lỗi hoặc timeout

~~~sql
-- Retry with backoff, conditional on same current claim.
UPDATE outbox_events_demo
SET status = 'RETRY',
    claim_owner = NULL,
    claim_until = NULL,
    available_at = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 15 SECOND),
    last_error_code = ?,
    last_error_summary = ?
WHERE event_id = ?
  AND status = 'CLAIMED'
  AND claim_owner = ?
  AND fencing_version = ?;
~~~

**15 giây chỉ là ví dụ**, không phải retry mặc định RocketMQ; app phải đặt exponential backoff + jitter, có maximum attempts/age và trạng thái **QUARANTINED** cho errors không thể tự xử lý. Khi broker trả timeout, không biết chắc message đã được lưu; **giữ eventId** trong mọi lần retry.

## 9. Spring Boot relay implementation: transaction boundaries

### 9.1 Các abstraction

~~~java
public record ClaimedOutboxEvent(
    String eventId,
    String aggregateId,
    String eventType,
    String payloadJson,
    long aggregateVersion,
    long fencingVersion,
    String claimOwner) {}

public interface EventPublisher {
    // Throws if broker receipt was not conclusively observed.
    // Timeout may still mean broker accepted the message.
    String send(ClaimedOutboxEvent event) throws Exception;
}

public interface OutboxRepository {
    java.util.List<ClaimedOutboxEvent> claimBatch(
        String workerId, int maxItems);
    boolean markPublished(ClaimedOutboxEvent event, String brokerId);
    boolean scheduleRetry(
        ClaimedOutboxEvent event, String errorCode, long delayMillis);
}
~~~

**Broker abstraction** dễ mock khi test lost ACK, và giữ tách biệt Spring JDBC transaction với RocketMQ I/O. **eventId** luôn giữ cùng giá trị; brokerId có thể khác sau mỗi publish.

### 9.2 Scheduler relay: send nằm ngoài transaction

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.List;
import java.util.UUID;

@Component
public final class OutboxRelay {
    private final String workerId = UUID.randomUUID().toString();
    private final OutboxRepository repository;
    private final EventPublisher publisher;

    public OutboxRelay(
            OutboxRepository repository, EventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "PT1S")
    public void publishPending() {
        List<ClaimedOutboxEvent> batch =
            repository.claimBatch(workerId, 50);
        for (ClaimedOutboxEvent event : batch) {
            try {
                String brokerId = publisher.send(event);
                if (!repository.markPublished(event, brokerId)) {
                    recordStaleCompletion(event.eventId());
                }
            } catch (Exception ex) {
                long delayMs = computeBoundedBackoffWithJitter(event);
                repository.scheduleRetry(
                    event, "BROKER_SEND_ERROR", delayMs);
            }
        }
    }

    private long computeBoundedBackoffWithJitter(
            ClaimedOutboxEvent event) {
        return 5000L; // Lab only; production uses persisted attempt count.
    }
    private void recordStaleCompletion(String eventId) {
        // Emit structured metric/log, without raw PII.
    }
}
~~~

**Đây là skeleton với interfaces chưa được implement**, không thể chạy độc lập. Scheduler cần **@EnableScheduling** hoặc auto-config tương ứng. Nếu một batch 50 events và mỗi send timeout 10 giây, scheduler có thể mất 500 giây; **claim lease 30 giây sẽ hết trước khi xử lý item cuối**. Production phải dùng **claim batches nhỏ/claim per item/lease renewal** và giới hạn send concurrency; không copy nguyên cấu hình trên làm production.

### 9.3 JdbcTemplate repository claim skeleton

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.support.TransactionTemplate;
import java.util.ArrayList;
import java.util.List;

@Repository
public final class OutboxClaimGateway {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public OutboxClaimGateway(
            JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    public List<String> claimIds(String owner, int limit) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid batch size");
        }
        return tx.execute(status -> {
            List<String> ids = jdbc.queryForList(
                "SELECT event_id FROM outbox_events_demo " +
                "WHERE status IN ('NEW','RETRY') " +
                "  AND available_at <= UTC_TIMESTAMP(6) " +
                "ORDER BY created_at,event_id LIMIT " + limit +
                " FOR UPDATE SKIP LOCKED",
                String.class);
            for (String id : ids) {
                jdbc.update(
                    "UPDATE outbox_events_demo " +
                    "SET status='CLAIMED', claim_owner=?, " +
                    "    claim_until=DATE_ADD(UTC_TIMESTAMP(6), " +
                    "       INTERVAL 30 SECOND), " +
                    "    attempts=attempts+1, " +
                    "    fencing_version=fencing_version+1 " +
                    "WHERE event_id=?",
                    owner, id);
            }
            return new ArrayList<>(ids);
        });
    }
}
~~~

**Đoạn này chỉ demo claim IDs**: chưa claim expired rows, chưa load đầy đủ event/fencing version trong cùng snapshot, chưa enforce production batch/lease math. Việc nối trực tiếp **limit** vào SQL chỉ an toàn ở ví dụ sau khi validate số nguyên trong range 1–50; production nên dùng SQL parameter nếu driver/dialect hỗ trợ. Khoảng 30 giây phải được tính từ **deadline thực tế** và một policy lease renewal. Trong cùng transaction, FOR UPDATE bảo vệ claim khỏi cùng DB pollers nhưng không tạo order giữa các aggregates.

### 9.4 Publisher implementation nằm ngoài domain transaction

Đặt relay trên **Deployment/worker pool riêng** hoặc service Spring Boot có scheduler. Worker chỉ cần đọc/ghi outbox và publish MQ; **không cần update orders domain table**. Tách database account và RocketMQ permissions; dùng ACK RAM Roles for Service Accounts khi tích hợp cần IAM, và secrets/ACL cho broker theo edition/protocol.

## 10. RocketMQ 5.x Java producer: eventId, topic, keys

Theo [RocketMQ 5.x Java examples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code), SDK gRPC dùng artifact **org.apache.rocketmq:rocketmq-client-java** với các lớp **ClientServiceProvider, ClientConfiguration, Producer, Message, SendReceipt**. Topic phải được tạo sẵn có đúng **MessageType**. RocketMQ 4.x SDK Remoting/HTTP có API khác.

### 10.1 Producer gRPC tối thiểu

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import java.nio.charset.StandardCharsets;

public final class RocketMqEventPublisher
        implements EventPublisher, AutoCloseable {
    private final ClientServiceProvider provider =
        ClientServiceProvider.loadService();
    private final String topic;
    private final Producer producer;

    public RocketMqEventPublisher(String endpoints, String topic)
            throws ClientException {
        this.topic = topic;
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoints)
            // Public endpoints may require a credential provider according
            // to instance auth mode; never hardcode secrets in source.
            .build();
        this.producer = provider.newProducerBuilder()
            .setClientConfiguration(config)
            .setTopics(topic)
            .build();
    }

    @Override
    public String send(ClaimedOutboxEvent event) throws ClientException {
        Message msg = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(event.eventId())
            .setTag(event.eventType())
            .setBody(event.payloadJson().getBytes(StandardCharsets.UTF_8))
            .build();
        SendReceipt receipt = producer.send(msg);
        return receipt.getMessageId().toString();
    }

    @Override
    public void close() throws Exception {
        producer.close();
    }
}
~~~

**SDK version phải được pin theo product version guide.** Đây là adapter cho **Normal message topic**, không phải FIFO. Nếu strict per-order delivery cần tạo **FIFO topic** và dùng **setMessageGroup(orderId)**, với ràng buộc production order ở mục 13. Không truyền username/password trực tiếp trong Java source; tùy endpoint/edition VPC internal access có thể dùng cơ chế authentication khác public, phải theo Console.

### 10.2 Message ID của RocketMQ không phải eventId

**setKeys(eventId)** phục vụ lookup/correlation; **eventId** phải nằm cả trong body/contract vì broker message key có thể không được consumer expose đồng nhất ở mọi SDK. Broker tạo **MessageId mới** khi relay gửi lại; consumer dedup bằng **eventId logical**.

~~~text
RDS Outbox eventId: e-1001
Broker send attempt 1: MessageId m-1 (ACK lost)
Broker send attempt 2: MessageId m-2 (ACK received)

Consumer may receive:
  m-1 with eventId=e-1001
  m-2 with eventId=e-1001

Inbox dedup key = (consumerName, e-1001)
NOT (consumerName, brokerMessageId)
~~~

### 10.3 Producer lifecycle và quotas

**Tái sử dụng Producer** xuyên nhiều sends thay vì tạo/destroy mỗi Outbox row; Alibaba Cloud RocketMQ 5.x docs khuyến cáo khởi tạo số producer tối thiểu phù hợp topic/permissions. Khi deploy trên ACK, **preStop/SIGTERM** cần ngừng claim new events, drain sends đang bay, persist kết quả có fencing, rồi close producer.

Không bật SDK auto retry nhiều tầng mà không tính **attempts × publish requests × duplicate probability**; broker retry trong producer và app relay retry đều có thể tồn tại. Nếu adapter nhận **send timeout**, coi outcome **UNKNOWN**, **không đánh dấu PUBLISHED**, cho retry same eventId theo budget.

## 11. Consumer idempotency: Inbox và giao dịch cục bộ

### 11.1 Broker redelivery là bình thường

Theo [RocketMQ 5.x Consumption Retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries), consumer nhận lại message khi xử lý thất bại/timeout, theo retry policy và consumer mode. Ngoài broker retries, còn có **producer duplicate publish, deploy/rebalance, cross-region failover và manual replay**. Vì thế **eventId phải là khóa idempotency** tại consumer, không tin broker giao đúng một lần.

### 11.2 Inbox schema và projection

~~~sql
-- RDS MySQL lab. Mỗi consumer business group tự có checkpoint riêng.
CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id CHAR(36) COLLATE utf8mb4_bin NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  applied_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id),
  KEY idx_aggregate_version (consumer_name, aggregate_id, aggregate_version)
) ENGINE=InnoDB;

CREATE TABLE order_shipping_projection_demo (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  last_applied_version BIGINT NOT NULL DEFAULT 0,
  payment_state VARCHAR(24) NOT NULL,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

**Inbox** ghi message đã xử lý; **projection** ghi tác dụng nghiệp vụ. Cả hai phải **commit trong cùng local transaction** của consumer nếu tác dụng là DB update; nếu business update xảy ra ở hệ khác, cần **consumer outbox/idempotency remote** để thu hẹp khoảng trống.

### 11.3 Consumer processor pattern

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ShippingEventHandler {
    private final JdbcTemplate jdbc;

    public ShippingEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderPaid event) {
        int inserted = jdbc.update(
            "INSERT IGNORE INTO consumed_events_demo " +
            "(consumer_name,event_id,aggregate_id,aggregate_version) " +
            "VALUES ('shipping',?,?,?)",
            event.eventId(), event.orderId(), event.aggregateVersion());

        if (inserted == 0) {
            // Duplicate logical event; previous transaction already committed.
            // In production validate prior record/body hash if conflict suspected.
            return;
        }

        // Simplified: update existing projection. If a projection can be absent,
        // create it atomically under unique key before applying.
        int updated = jdbc.update(
            "UPDATE order_shipping_projection_demo " +
            "SET payment_state='PAID', " +
            "    last_applied_version=? " +
            "WHERE order_id=? AND last_applied_version < ?",
            event.aggregateVersion(), event.orderId(),
            event.aggregateVersion());
        if (updated != 1) {
            // Transaction rolls back INSERT IGNORE as well.
            throw new IllegalStateException(
                "Projection missing or event stale/version mismatch");
        }
    }

    public record OrderPaid(
        String eventId, String orderId, long aggregateVersion) {}
}
~~~

**Đây là demo giáo dục**: INSERT IGNORE trong MySQL có thể che các cảnh báo/constraint errors ngoài duplicate; production nên dùng **strict unique constraint + phân loại DuplicateKeyException chính xác** hoặc UPSERT được kiểm chứng, và **verify payload hash/aggregate version** của event cũ. Ngoài ra version guard **last_applied_version ít hơn** chỉ loại stale, **chưa phát hiện gap**; mục 14 trình bày version sequence chặt. Phải bảo đảm row projection tồn tại và ownership đúng.

### 11.4 Vì sao INSERT inbox và UPDATE projection phải atomic?

~~~text
Wrong:
  INSERT inbox COMMIT
  UPDATE projection (fails)
  Broker redelivers
  Inbox indicates already processed -> permanently skips effect

Correct:
  BEGIN
    INSERT inbox unique marker
    APPLY projection/ledger transaction
  COMMIT
  ACK broker
~~~

Nếu UPDATE projection fail, transaction rollback khiến inbox marker cũng mất; broker retry thì consumer có thể thử lại đúng. Nếu **ACK trước DB commit**, process crash làm event bị coi là xử lý xong nhưng state chưa được lưu.

### 11.5 External side effect: email/SMS không thuộc RDS transaction

Nếu consumer ghi inbox rồi gọi SMS provider trong cùng RDS transaction:

- SMS provider gửi thành công, DB rollback → broker retry → SMS gửi trùng.
- DB commit thành công trước SMS call, process crash → SMS không gửi nhưng inbox đã đánh dấu done.

Phương án: consumer nhận OrderPaid và **ghi notification_job + inbox trong cùng transaction**, rồi notification worker gửi qua provider có **idempotency key / reconciliation**. Khi provider không hỗ trợ dedup/lookup, outcome có thể UNKNOWN và cần manual review, không hứa “email đúng một lần”.

## 12. RocketMQ 5.x PushConsumer: ACK sau business commit

### 12.1 Listener gắn adapter vào Spring service

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

public final class RocketMqShippingConsumer {
    public static PushConsumer start(
            String endpoints, String topic, String group,
            ShippingEventHandler handler,
            com.fasterxml.jackson.databind.ObjectMapper mapper)
            throws ClientException {
        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoints)
            .build();
        return provider.newPushConsumerBuilder()
            .setClientConfiguration(config)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(Collections.singletonMap(
                topic, new FilterExpression("*", FilterExpressionType.TAG)))
            .setMessageListener(view -> {
                try {
                    ByteBuffer data = view.getBody();
                    byte[] bytes = new byte[data.remaining()];
                    data.get(bytes);
                    String json = new String(bytes, StandardCharsets.UTF_8);
                    ShippingEventHandler.OrderPaid event =
                        mapper.readValue(json,
                            ShippingEventHandler.OrderPaid.class);
                    handler.apply(event);  // DB @Transactional completes here.
                    return ConsumeResult.SUCCESS;
                } catch (Exception ex) {
                    // Emit sanitized error metrics/logs. Do not ACK early.
                    return ConsumeResult.FAILURE;
                }
            })
            .build();
    }
}
~~~

Đây là **mẫu tích hợp API SDK 5.x**, phải đăng ký PushConsumer lifecycle (close khi shutdown), mapping JSON/schema và authentication theo broker endpoint. **Không gọi một Future async rồi trả SUCCESS ngay**, vì business commit có thể xảy ra sau khi broker nghĩ đã xử lý xong. Với FIFO, consumer group phải được cấu hình **ordered delivery** ở Console và xử lý tuần tự per group.

### 12.2 Retry policy và Dead Letter

Nếu handler trả **FAILURE**, RocketMQ retry theo policy 5.x. Đặc biệt theo [RocketMQ 5.x Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) (06/2026), **retention của dead-letter messages mặc định KHÔNG bật**, và messages vượt retry limit **có thể bị discard**. Vì vậy:

- Bật **Retain Dead-letter Messages** ở consumer group nếu business yêu cầu khôi phục.
- Đặt retry max/backoff theo downstream capacity, phân loại lỗi transient vs permanent.
- Quản lý DLQ topic/retention, permissions, owner và alert.
- **Replay giữ eventId gốc** dù broker tạo Message ID mới; không phát sinh business event mới.
- Không cho replay vô hạn về cùng topic nếu schema vẫn hỏng, sẽ tạo retry storm.
- Theo dõi **oldest pending/last applied aggregateVersion**, vì khi một event bị skip do hết retries, projection có thể thiếu một bước.

### 12.3 ACK semantics

~~~text
Broker -> Consumer listener
  Deserialize and validate schema
  BEGIN local DB transaction
    Check/insert inbox eventId
    Apply business effect / projection guarded by version
  COMMIT local DB transaction
  return ConsumeResult.SUCCESS

If DB commit fails:
  return FAILURE, expect retry.
~~~

Nếu **client gửi SUCCESS nhưng ACK packet thất lạc**, broker có thể redeliver; inbox loại duplicate. Consumer group processing mode/maximum retries có thể khác theo PushConsumer/SimpleConsumer/gRPC vs Remoting; không trộn cấu hình 4.x vào 5.x mà không kiểm tra.

## 13. Bảo đảm thứ tự per aggregate và bẫy SKIP LOCKED

### 13.1 Thứ tự domain và broker là hai khái niệm

Một order đi qua:

~~~text
DB commits:
  order-1001 v7 -> OrderPaid
  order-1001 v8 -> OrderShipped

Outbox rows:
  e7 aggregateVersion=7
  e8 aggregateVersion=8

Desired consumer application:
  v7 applied before v8
~~~

Nếu hai pollers claim và publish đồng thời:

~~~mermaid
sequenceDiagram
  participant RDS as RDS Outbox
  participant A as Relay A
  participant B as Relay B
  participant MQ as RocketMQ FIFO
  A->>RDS: Claim e7
  Note over A: slow network / timed out
  B->>RDS: SKIP LOCKED e7; claim e8
  B->>MQ: Publish e8 (group order-1001)
  MQ-->>B: ACK
  A->>MQ: Publish e7 (same group)
  MQ-->>A: ACK
  Note over MQ: Broker stored e8 before e7
~~~

**FIFO topic không thể sửa thứ tự gửi sai**. Theo tài liệu [RocketMQ 5.x Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1), strict production order yêu cầu **same MessageGroup, single producer và serial sending** cho cùng nhóm. Nhiều producer/threads cùng một group không bảo đảm thứ tự vào broker.

### 13.2 Các lựa chọn thiết kế

| Chiến lược | Lợi ích | Trade-off |
| --- | --- | --- |
| **Không cần strict ordering**: normal MQ + version guard | Đơn giản, throughput cao | Consumer giữ stale/gap/reconciliation |
| **Single relay** tuần tự toàn bộ events | Dễ kiểm soát publish order | Bottleneck, thấp availability |
| **Partitioned relay by aggregateId** | Song song các aggregates, tuần tự trong mỗi aggregate | Shard lease/ordering/fencing/cutover phức tạp |
| **CDC/DTS routing per aggregate** | Giảm app poller, gần DB commit stream | DTS ordering constraints, binlog retention, fees |
| **Consumer sequence guard + retry holding area** | Chống overwrite sai dù broker out-of-order | Cần pending event storage/gap recovery |

### 13.3 Một phương án production cho FIFO

1. Tính **stable shard = hash(tenantId + aggregateId) % N** khi tạo outbox event, lưu shardId.
2. Có **một shard owner với DB lease/fencing** chịu trách nhiệm tuần tự phát events trong shard.
3. Một aggregate luôn vào **cùng shard**; outbox thứ tự dựa trên **event sequence từ canonical RDS write**, không chỉ wall-clock timestamp.
4. Mỗi shard owner gửi **serially**, đợi send receipt của event trước rồi mới gửi event tiếp.
5. Với RocketMQ 5.x FIFO, mỗi event có **MessageGroup=aggregateId**; topic và consumer group đúng ordered settings.
6. Khi owner failover, owner mới **không bỏ qua event chưa confirmed**; có thể gửi duplicate e7 trước e8, consumer dedup.
7. Khi tăng/giảm shard count, phải có cutover/resharding plan; nếu hash thay đổi trong khi old owner đang send, có thể phá ordering.

**Không mặc định shard count=number of RocketMQ queues** vì broker MessageGroupHash và physical queue routing có semantics riêng. Shard ID ở relay là application coordination boundary; MessageGroup ở RocketMQ là broker ordering boundary.

### 13.4 Version guard và gap detection tại consumer

~~~text
Projection lastAppliedVersion = 7
Incoming:
  v7 same eventId -> duplicate, ACK
  v6 -> stale, skip or quarantine with evidence
  v8 -> apply if event schema/stream expects contiguous versions
  v9 -> GAP: missing v8; hold/retry, do not overwrite state
~~~

Nếu outbox chỉ phát **một phần các domain transitions** (ví dụ v8 thay đổi address không có event shipping), không thể yêu cầu version luôn tăng đúng một đơn vị ở mỗi consumer. Dùng **event stream sequence** riêng theo consumer stream hoặc **explicit expected predecessor**, và metadata về filtered events. Không tự coi mọi version gap là lỗi nếu hợp đồng event không yêu cầu liên tục.

### 13.5 Poison message và head-of-line blocking

FIFO ordered consumer có thể block các event tiếp theo cùng group trong lúc retry. Khi vượt max retries, event có thể bị skip/discard hoặc chuyển DLQ tùy policy. Phải có **inbox gap alert, DLQ owner, replay có version guard** và cách xác minh downstream projection sau khi khôi phục.

## 14. Payload contract: schema versioning và tương thích

### 14.1 Hợp đồng Integration Event

~~~json
{
  "eventId": "12dfb1da-0134-4a3f-b6fd-778bb4440099",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T05:30:00Z",
  "correlationId": "req-1001",
  "data": {
    "orderId": "order-1001",
    "paymentOperationId": "pay-1001",
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

Tách **metadata** khỏi **data** giúp consumer biết event type/schemaVersion trước khi áp business logic. Dữ liệu tài chính dùng **integer minor units + currency** hoặc decimal với hợp đồng làm tròn, tránh float/double.

### 14.2 Schema evolution

| Thay đổi | Tương thích? | Lời khuyên |
| --- | --- | --- |
| Thêm optional field với default | Thường có | Consumer bỏ qua unknown field nếu policy cho phép |
| Đổi field name/orderId type | Có thể breaking | New schemaVersion/eventType |
| Xóa field mà consumer còn dùng | Breaking | Deprecate và dual-read trước |
| Đổi ý nghĩa amount/currency | Breaking nghiêm trọng | Bản contract mới, dữ liệu quá khứ giữ nguyên |
| Thay eventId khi replay | Sai semantics | Giữ eventId logical |
| Thêm traceId/Pii | Security/retention impact | Giới hạn sensitive attributes |

**Schema registry không tự bảo đảm business compatibility**; cần contract tests giữa producer và các consumer (logistics, points, notification). Outbox rows đã được lưu có thể còn nhiều ngày và **phải đọc được sau khi deploy phiên bản mới**.

### 14.3 Immutable event payload

Không sửa **payload_json** của event NEW/RETRY mỗi khi schema thay đổi để “cập nhật mới nhất”: event là snapshot của một sự thật đã commit. Nếu phát hiện bug payload, phải **quarantine, audit, phát correction event** hoặc re-drive theo policy, không sửa lặng lẽ tạo audit gap.

### 14.4 Event time, process time và timezone

- **occurredAt**: thời điểm domain transition xảy ra, dùng UTC ISO-8601.
- **created_at/outbox time**: DB timestamp khi insert.
- **published_at**: DB ghi broker ACK; có thể trễ giờ/ngày so với occurredAt.
- **consumedAt**: thời điểm consumer commit effect.

Nếu event e7 bị retry sau một ngày, **không thay occurredAt thành giờ retry**. Dùng **eventId/aggregateVersion** để hiểu causality và **end-to-end lag** để cảnh báo.

## 15. Poller và DTS CDC: hai cách đưa Outbox từ RDS sang RocketMQ

### 15.1 So sánh

| Tiêu chí | **Application poller** | **DTS RDS → RocketMQ CDC** |
| --- | --- | --- |
| Đọc dữ liệu | SQL SELECT/claim từ Outbox | MySQL binlog qua DTS |
| Cấu hình | Spring Boot worker, DB permissions, ACK/ECS | DTS task, source/target access, mapping |
| Độ trễ | Theo poll interval, batch/load | Theo binlog stream và DTS lag |
| Dấu đã publish | UPDATE PUBLISHED/receipt trong RDS | Checkpoint DTS + broker/consumer evidence |
| Failure recovery | Lease, retry/reclaim, quarantine | DTS task restart/resume, binlog retention |
| Ordering | Cần per-aggregate publisher strategy | Chọn DTS message partition routing policy |
| Replay | RDS outbox rows được retain | CDC offsets/backfill/restore theo DTS tasks |
| Chịu tải RDS | Query/index/UPDATE có chủ đích | Binlog retention/read overhead, initial sync |
| Operational ownership | Java/SRE team | Data platform/DTS + messaging team |
| Chi phí | ECS/ACK worker + RDS queries + MQ | DTS task fees + RDS/binlog + MQ |
| Phù hợp | Cần custom delivery/retry/inspection logic | Muốn giảm app polling và tận dụng managed CDC |

**Không có phương án “đúng tuyệt đối”**. Poller phù hợp khi cần kiểm soát retry theo event và trạng thái publish tường minh; DTS phù hợp khi có đội data/operations vận hành CDC và **mapping giữa database change với integration event** rõ.

### 15.2 DTS hỗ trợ luồng nào?

Tài liệu Alibaba Cloud cập nhật 17/07/2026 xác nhận [Synchronize data from RDS for MySQL to ApsaraMQ for RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance):

- Source có thể là **ApsaraDB RDS for MySQL** hoặc self-managed MySQL được hỗ trợ.
- Destination phải là **RocketMQ instance không thuộc Serverless** đối với scenario tài liệu này.
- RocketMQ **5.x topic type Ordered Message** (trong tài liệu RocketMQ broker gọi loại FIFO/ordered); **4.x topic type Partitionally Ordered**.
- Source table cần **primary key/unique key** phù hợp.
- **binlog_row_image=FULL** là yêu cầu precheck theo docs; self-managed MySQL còn cần **binlog_format=ROW**.
- Local binlogs RDS MySQL phải giữ tối thiểu **3 ngày**, **7 ngày được khuyến nghị**; self-managed MySQL tối thiểu **7 ngày** theo trang docs.
- Phải kiểm tra region, version, DDL limits, network/VPC/whitelists và DTS task quotas.

Các điều kiện là **riêng của scenario DTS này**, không thể suy rằng mọi RocketMQ Serverless instance, mọi region hoặc mọi data type đều được hỗ trợ.

### 15.3 CDC chỉ cần theo dõi Outbox, không phải toàn bảng orders

~~~text
RDS transaction:
  UPDATE orders
  INSERT outbox_events_append_only(eventId, aggregateId, payload ...)
COMMIT

RDS binlog:
  change record for INSERT outbox event
  (other business-table updates exist, but are not subscribed here)

DTS:
  subscribe only outbox INSERT changes (where supported)
  route to appropriate ordered topic

Consumer or transformer:
  unwrap CDC envelope
  validate eventId/schemaVersion
  apply idempotently
~~~

Không đồng bộ tràn lan các bảng chứa payment PII sang RocketMQ. **Outbox CDC payload** có thể là **database row-change envelope**, chưa chắc bằng JSON Integration Event mẫu; phải test mapping hoặc đặt **transformer** để phát event contract chuẩn. Nếu table còn cập nhật PUBLISHED/RETRY, DTS có thể phát thêm UPDATE messages; dùng **append-only source** hoặc filter DML phù hợp, không coi mọi row update là một domain event mới.

### 15.4 Tập sự kiện lịch sử khi tạo DTS task

Chế độ **full initialization + incremental sync** có thể đưa các rows Outbox cũ sang destination khi tạo task, gây **backfill hàng loạt**; nếu upstream đã xử lý events trước đó sẽ thấy duplicates. Phải:

1. Chọn **start position/initial sync policy** theo tính năng thực tế DTS.
2. Đánh dấu **cutover watermark** và scope chính xác, tránh publish nhầm historical events.
3. Dùng consumer dedup bằng eventId xuyên migration.
4. So count/checksum của nguồn outbox và messages đã tới broker/consumer.
5. Giữ old poller hoặc DTS đơn tuyến trong giai đoạn chuyển đổi có kế hoạch, không để cả hai phát cùng event.

### 15.5 CDC không có nghĩa mọi row change giữ thứ tự toàn cục

Tài liệu [DTS Message ordering strategies for RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/rules-of-the-ordered-messages-delivered-to-rocketmq) (03/2026) phân biệt:

| DTS strategy | Ordering scope | Chi phí/hiệu năng |
| --- | --- | --- |
| **Unified partition 0** | Tất cả table changes/DDL theo trình tự nguồn trong một partition | Throughput có bottleneck |
| **Hash database+table** | Per-table order, không bảo đảm cross-table order | Tốt hơn single partition |
| **Hash specified column** | Per-record/key order theo column routing | Throughput cao, scope hẹp |

**Đặc biệt:** Nếu Outbox primary key = **eventId** (mỗi event khác nhau) mà DTS mặc định partition theo **primary key**, các events v7/v8 **của cùng orderId** có thể đến khác partitions và **không có per-order ordering**. Nếu cần, chọn column **aggregate_id** làm routing key khi scenario hỗ trợ; hoặc dùng application-level version guards và runbook gap. DTS docs nói **chỉ eventual consistency** và có thể đổi ordering khi thay đổi destination instance specifications.

### 15.6 DTS backfill và lỗi mất binlog

Khi DTS task bị lỗi lâu hơn local binlog retention:

- CDC source records cần thiết có thể bị xóa khỏi RDS binlog.
- Task không thể tiếp tục từ checkpoint cũ; cần resync/backfill có kiểm soát.
- Nếu ứng dụng đã xóa/archived Outbox rows, có thể không còn khả năng tái dựng integration events đầy đủ.
- Đội vận hành phải có **retention window, alert task lag và durable recovery archive** phù hợp RPO/RTO.

**Đừng xóa Outbox ngay khi thấy DTS task Running**: task Running chưa chứng minh event đã đến consumer hoặc đã được ghi downstream.

## 16. RocketMQ transactional messages so với Transactional Outbox

### 16.1 Cùng giải quyết dual-write, nhưng khác cơ chế

Alibaba Cloud ApsaraMQ for RocketMQ 5.x có **Transactional Message** với **half message**, local transaction và **transaction status checker**. Theo [RocketMQ 5.x transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) (03/2026):

~~~text
Transactional Message:
  1. Producer sends half message to RocketMQ.
  2. Broker persists half message, not visible to consumers.
  3. Producer executes local DB transaction.
  4. Producer commits/rolls back transactional message.
  5. Broker checks local transaction status if commit result is missing.

Transactional Outbox:
  1. App commits DB domain row + outbox row in one local transaction.
  2. Relay/CDC later reads committed outbox event.
  3. Relay publishes normal or ordered message.
  4. Broker/consumer retries, consumer dedups.
~~~

### 16.2 So sánh

| Tiêu chí | Outbox | RocketMQ transactional message |
| --- | --- | --- |
| Bản ghi intent durable | RDS outbox row | Broker half message + local transaction status |
| Điểm cần retry sau crash | Relay/backfill logic | Broker transaction-check callbacks |
| App cần lưu durable local status | Có, outbox | Cần dữ liệu để checker trả commit/rollback đúng |
| Áp dụng với nhiều brokers | Linh hoạt qua adapters/CDC | Gắn với RocketMQ transactional message feature |
| Tính đúng consumer | Vẫn cần idempotency | Vẫn cần idempotency |
| Observability | Outbox lag, retry, publish receipts | Half message/transaction check/commit state |
| Tích hợp vào RDS | Chỉ local transaction | Producer phải thực hiện local txn/lookup khi checker |
| Workload phù hợp | Tích hợp nhiều dịch vụ, replay/audit, không buộc MQ transaction | Producer gắn chặt RocketMQ và checker được vận hành tốt |

**Không chồng cả hai patterns vô điều kiện**: dùng transactional message để publish một outbox event vừa ghi có thể tăng complexity mà không loại được duplicate consumer effects. Cần đánh giá 5.x message type, retry semantics, SDK compatibility và operational ownership trước lựa chọn.

### 16.3 Những hạn chế cần hiểu

- Broker transactional message chỉ điều phối **broker message state và local transaction outcome** theo cơ chế của nó; không tự tạo một distributed ACID transaction cho logistics/points/SMS.
- Transaction checker phải **đọc được local commit state** sau producer crash, không dựa vào thread-local flag.
- Half message và checker retries có **limits/retention**; nếu broker không nhận được quyết định đúng thời hạn, phải kiểm tra policy/discard.
- Với Outbox, publisher có thể phát **Normal hoặc FIFO** tùy yêu cầu nghiệp vụ; không cần transactional topic mặc định.
- Với cả hai, khi consumer ghi RDS rồi ACK mất vẫn phải xử lý duplicate.

## 17. Retry, backoff, DLQ và quarantine theo từng lớp

### 17.1 Producer retry khác consumer retry

| Lớp | Đơn vị retry | Ví dụ lỗi | Cơ chế phục hồi |
| --- | --- | --- | --- |
| **API command** | HTTP request từ client | 504 sau domain commit | Idempotency-Key và kiểm tra order state |
| **Outbox relay** | Event publish attempt | Broker 503/send timeout | Same eventId, backoff, lease/fencing |
| **RocketMQ broker** | Delivery attempt | Consumer FAILURE | Retry/DLQ theo group policy |
| **Consumer local DB** | Transaction attempt | Deadlock/lock wait | Rollback, bounded retry |
| **External provider** | SMS/email/API call | Timeout với effect ambiguous | Provider idempotency/status lookup |
| **Reconciliation** | Read/check/backfill | Missing processed event | Controlled replay/correction |

Không bật vô hạn retries ở **cả 5 tầng**. Một event từ orders-api có thể phát 3 lần rồi broker deliver 16 attempts và consumer lại retry HTTP 3 lần, khiến hiệu ứng và chi phí vượt dự kiến. **Retry budget** phải được thiết kế theo correctness, latency và downstream capacity.

### 17.2 Lỗi transient và permanent

| Transient | Permanent hoặc cần review |
| --- | --- |
| Broker unavailable, 429/Throttling tạm | Unknown schemaVersion |
| TCP reset, send timeout ambiguous | JSON không parse được |
| RDS deadlock tạm | Sai tên topic/producer permissions kéo dài |
| HTTP 503 ngắn | Payload thiếu field bắt buộc |
| Redis/Tair tạm quá tải | Business state transition bất hợp lệ |
| Consumer rebalance/instance restart | EventId reused với payload khác |

Lỗi permanent nên **quarantine sau policy retry rõ** và alert owner; không tiếp tục gửi mỗi giây vĩnh viễn. Lỗi **broker send timeout ambiguous** vẫn cần retry eventId cũ; consumer dedup xử lý broker duplicate.

### 17.3 Poison message ở hai vị trí

- **Outbox poison:** producer không serialize được payload hoặc broker reject do topic/size/auth; row chuyển QUARANTINED, có alert/backfill/correction.
- **Consumer poison:** message nhận rồi nhưng schema không tương thích, data invariant fail; broker retry tới giới hạn rồi DLQ/discard theo cấu hình.

Nếu producer đánh dấu PUBLISHED nhưng consumer vào DLQ, outbox publish status vẫn đúng ở tầng relay; business state downstream chưa đạt nên cần **consumer DLQ runbook**.

### 17.4 Không để poison event làm nghẽn toàn aggregate không có người xử lý

Với strict FIFO, event v8 lỗi sẽ block v9 đến khi v8 được resolve/hết retry. Đội vận hành cần:

1. Alert theo **MessageGroup/aggregateId** nếu có business key.
2. Giữ **eventId, payload hash, schemaVersion và broker metadata** để tìm nguyên nhân.
3. Khi quá retry, nếu DLQ retention tắt có thể **discard**; production nên bật giữ DLQ khi cần.
4. Không replay v8 ngay khi v9 đã áp dụng mà chưa kiểm tra version guard.
5. Nếu event phải bỏ qua do business correction, phát **compensating/correction event** với audit, không xóa dấu vết.

### 17.5 Bounded backoff

~~~text
Illustrative relay retry schedule (not broker default):
  attempt 1: now
  attempt 2: after 2s + jitter
  attempt 3: after 5s + jitter
  attempt 4: after 15s + jitter
  attempt 5+: exponential up to bounded max, then quarantine/review

For every retry:
  Keep eventId, event type, aggregateVersion and payload immutable.
~~~

**Không dùng fixed 1ms retry** khi RocketMQ/DB đang quá tải. Thời gian hồi phục phụ thuộc SLO và retention; nếu event cần phát trong dưới 30 giây nhưng broker outage kéo dài 10 phút, phải alert business owner, không mark success giả.

## 18. Reconciliation: chứng minh event đã đến đúng nơi

### 18.1 Ba tầng kết quả

~~~text
Layer 1: Domain committed?
  RDS orders version/status + outbox row

Layer 2: Broker published?
  Outbox status=PUBLISHED / RocketMQ message trace/receipt

Layer 3: Consumer applied?
  Consumer inbox + business projection/ledger + downstream status
~~~

**Không chỉ dựa vào message broker lag=0**: một event có thể bị DLQ/discard, consumer có thể ACK trước DB commit hoặc filter bỏ message. Tạo job đối soát số lượng/tuổi/phiên bản:

| Mục kiểm tra | Nguồn | Hướng xử lý |
| --- | --- | --- |
| Order PAID không có Outbox row | RDS join orders/outbox | Bug transaction/callback, tạo correction event có approval |
| Outbox NEW/RETRY quá lâu | Outbox indexes | Relay outage, broker/network/RAM, retry |
| Outbox CLAIMED hết hạn | Lease/fencing | Reclaim same eventId |
| Outbox PUBLISHED không có consumer inbox | Broker trace + inbox | Lag, DLQ, group misconfig, replay |
| Consumer inbox có mà projection sai | RDS local transaction evidence | Lỗi code/transaction boundary, repair job |
| Aggregate version bị gap | Projection/event stream | Backfill predecessor hoặc manual correction |
| Orphan MQ message không có outbox event | Broker trace + metadata | Rogue producer, schema mismatch, audit |
| Duplicate inbox eventId với khác payload hash | Consumer logs/ledger | Security/correctness incident |

### 18.2 RDS query cho overdue outbox

~~~sql
SELECT status, COUNT(*) AS event_count,
       TIMESTAMPDIFF(SECOND, MIN(created_at), UTC_TIMESTAMP(6))
         AS oldest_age_seconds
FROM outbox_events_demo
WHERE status IN ('NEW','RETRY','CLAIMED','QUARANTINED')
GROUP BY status;
~~~

Đây là **read-only health query**, nên chạy có frequency phù hợp và index/capacity. Nếu bảng quá lớn, nhóm theo partitions/window hoặc aggregate metrics từ relay, không full-scan hàng trăm triệu rows mỗi giây.

### 18.3 Quy tắc replay

- **Replay logical event cũ giữ nguyên eventId và schemaVersion**; broker MessageId mới không đổi idempotency key.
- Nếu cần sửa nội dung, phát **correction event mới** với causationId tham chiếu original, không thay payload cũ âm thầm.
- Phân biệt **redrive to same consumer group** với **new group/backfill**; inbox key bao gồm consumerName.
- Nếu cần rebuild projection, cân nhắc **new projection version/consumer name** để đọc lịch sử và tạo state mới, không xóa inbox production tùy tiện.
- Bảo đảm lưu payload/archive đủ lâu hơn window cần replay, không chỉ dựa vào RocketMQ retention.

### 18.4 Reconciliation không phải cron xóa rác

Khi thấy một row Outbox 30 ngày tuổi, không nên xóa ngay để giảm storage nếu consumer chưa xác nhận. Cần có **retention policy, business completion evidence, consumer contracts, backup/archive, privacy policy và legal/audit hold**. Xóa outbox là thao tác quản trị phải đo và kiểm soát.

## 19. Network, RAM, ACL và bảo vệ dữ liệu

### 19.1 Sơ đồ quyền

~~~mermaid
flowchart TB
  API["orders-api Pod / ECS"] --> DBWRITE["RDS writer role: orders+outbox INSERT"]
  RELAY["relay Pod / ECS"] --> DBREAD["RDS outbox read/claim/update"]
  RELAY --> MQWRITE["RocketMQ producer identity: publish topic"]
  MQ["RocketMQ broker"] --> C["shipping consumer"]
  C --> DBTARGET["Shipping RDS inbox/projection"]
  DTS["Optional DTS task"] --> BINLOG["RDS binlog read privilege"]
  DTS --> MQWRITE
  AUTH["RAM / ACL / TLS / secrets management"] -. "govern" .-> RELAY
  AUTH -. "govern" .-> C
~~~

**Ba principal khác nhau**:

| Principal | Quyền tối thiểu | Không nên cấp |
| --- | --- | --- |
| **Order API DB account** | UPDATE orders theo workflow, INSERT outbox | DELETE arbitrary outbox history; broker admin |
| **Outbox relay DB account** | SELECT/UPDATE claim/status trong outbox | UPDATE payment ledger, DROP TABLE |
| **RocketMQ producer identity** | Publish tới đúng topic | Quản lý mọi topics/groups hoặc consume unauthorized |
| **RocketMQ consumer identity** | Consume từ đúng group/topic | Publish toàn bộ topics hoặc create cloud instance |
| **Consumer DB account** | Inbox/projection local transaction | Sửa canonical order state của owner service |
| **DTS task identity** | Binlog/change tracking source + target publish | Superuser DB/RAM roles ngoài phạm vi |
| **Operator** | Observe/replay/quarantine theo workflow approval | Admin access thường trực không audit |

Với ACK, **RAM Roles for Service Accounts (RRSA)** hoặc identity theo supported edition có thể dùng cho Alibaba Cloud APIs cần RAM; **RocketMQ gRPC client authentication** còn phụ thuộc endpoint/instance/ACL mode, **không giả định RRSA tự thay broker username/password**. Tránh tạo AccessKey dài hạn trong image hoặc Kubernetes ConfigMap.

### 19.2 VPC và kết nối

- Đặt RDS, ACK/ECS và RocketMQ trong topology VPC/region có network path được duyệt; ưu tiên **private endpoints** khi sản phẩm hỗ trợ.
- Dùng **security groups, network policies, route tables, TLS** theo endpoint; không mở RDS 3306 cho toàn Internet.
- Với DTS, precheck source/target accessibility và cấu hình **IP whitelist của DTS servers** theo docs, không mở 0.0.0.0/0 vội.
- Khi dùng public endpoint, xét **NAT/EIP, DNS, certificate verification, egress charge và secret rotation**.
- Cross-region MQ/CDC có thể tạo latency, failover/ordering complexity và phí egress; phải xác minh data residency.

### 19.3 Dữ liệu nhạy cảm

**Outbox là bản sao dữ liệu nghiệp vụ** có thể còn tồn tại lâu hơn record gốc và được đồng bộ sang broker, logs, DLQ, backup/archive. Vì vậy:

- Không chứa **PAN/card token, mật khẩu, credentials, access tokens, full addresses** nếu không bắt buộc.
- Truyền **opaque IDs + minimal facts**; consumer có thể dùng authorized API để lấy dữ liệu khác.
- Mã hóa RDS storage/backup, OSS archive và network khi cần theo compliance.
- Retention Outbox, broker topic, DLQ, SLS logs, DTS change tracking và consumer inbox phải được review cùng nhau.
- Nếu dữ liệu phải xóa theo privacy policy, cần thiết kế **event minimization hoặc cryptographic erasure** phù hợp; không hứa có thể xóa mọi historical copy ngay lập tức.
- Field **traceparent** và correlationId giúp truy vết nhưng có thể lộ topology nếu log công khai; hạn chế truy cập.

### 19.4 Ngăn event giả và replay trái phép

Producer chỉ nên được phép publish đúng business event topic. Consumer phải kiểm tra:

1. Event schema/type/version hợp lệ.
2. eventId là định danh hợp lệ và chưa bị dùng với payload khác.
3. Aggregate/tenant ownership phù hợp với context/trusted message route.
4. Business transition không vượt quyền hoặc làm sai invariant.
5. Replay operator đã được phê duyệt nếu thao tác tốn phí/gây side effect.

**Không coi message broker authentication đồng nghĩa event content được tin tuyệt đối**, vì producers nội bộ có thể bug hoặc bị compromise.

## 20. ARMS, SLS và CloudMonitor: đo độ tin cậy Outbox

### 20.1 Observability cần ba đường đo

~~~text
Producer path:
  RDS transaction duration -> outbox insert latency -> commit rate

Relay path:
  oldest NEW/RETRY age -> claim throughput -> send latency
  -> publish success/failure -> lease expirations

Consumer path:
  RocketMQ ready/inflight/retry/DLQ -> consume processing
  -> inbox dedup -> business projection commit lag
~~~

**ARMS/OTel traces** mô tả request-to-DB-to-MQ, **SLS structured logs** lưu eventId/correlation/attempt, còn **CloudMonitor/RocketMQ dashboard** đo broker state/lag và lỗi. **Business reconciliation metrics** cần instrument thêm từ RDS; không mặc định tích hợp ARMS đã biết event nào chưa apply.

### 20.2 Một structured log relay

~~~json
{
  "timestamp": "2026-11-29T05:30:11Z",
  "service": "outbox-relay",
  "environment": "staging",
  "eventId": "evt-1001",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "claimOwner": "relay-01",
  "fencingVersion": 3,
  "attempt": 2,
  "sendStatus": "UNKNOWN",
  "brokerMessageId": null,
  "elapsedMs": 812,
  "nextAction": "RETRY",
  "traceId": "trace-demo-1001"
}
~~~

**Dữ liệu trên giả định**; production tránh dùng aggregateId/eventId làm **Prometheus labels** cardinality cực cao, nhưng có thể làm **indexed fields trong logs với retention/ACL**. Không log full payload nếu chứa sensitive fields.

### 20.3 Metrics gợi ý

| Metric logic | Type | Vì sao cần |
| --- | --- | --- |
| **outbox_events_created_total** | Counter | Tốc độ phát sinh logical events |
| **outbox_claimed_total** | Counter | Throughput relay |
| **outbox_publish_success_total** | Counter | Send receipts đã được persist |
| **outbox_publish_failures_total** | Counter | Lỗi theo class/topic |
| **outbox_oldest_pending_age_seconds** | Gauge | SLO sớm khi backlog |
| **outbox_events_by_state** | Gauge | NEW/RETRY/CLAIMED/QUARANTINED |
| **outbox_claim_expired_total** | Counter | Workers crash/lease undersized |
| **outbox_stale_fence_total** | Counter | Stale DB completion prevented |
| **outbox_publish_attempts_per_event** | Histogram | Retry amplification |
| **rocketmq_consumer_lag_seconds** | Gauge | Broker delivery backlog |
| **rocketmq_dlq_messages_total** | Counter | Failed messages vượt retry |
| **consumer_duplicate_event_total** | Counter | Idempotency làm việc |
| **consumer_version_gap_total** | Counter | Out-of-order, missing predecessor |
| **business_event_end_to_end_lag_seconds** | Histogram | Commit source → target applied |
| **outbox_reconciliation_unmatched_total** | Gauge | Events thiếu tác dụng downstream |

Các tên trên là **metric đề xuất của ứng dụng**, không đảm bảo là tên CloudMonitor built-in. RocketMQ có metrics tích hợp riêng như **SendDLQMessageCountPerGidTopic** theo docs 2026; cần map dashboard theo edition và labels.

### 20.4 SLO ví dụ

~~~yaml
# Requirements YAML cho đội kỹ thuật, không phải Alibaba API payload.
flow: order-paid-to-shipping
window: 30d
objectives:
  publish_within_seconds_p99: 30
  apply_within_seconds_p99: 120
  missing_valid_order_paid_events: 0
  duplicate_business_shipments: 0
alerts:
  - oldest_outbox_pending_over_60_seconds
  - no_publish_for_5_minutes_during_active_order_traffic
  - rocketmq_dlq_positive_for_critical_event
  - consumer_inbox_version_gap
  - mismatch_between_paid_orders_and_order_paid_events
~~~

**SLO và thresholds giả định**, phải đo baseline/capacity/traffic. Đừng đặt “missing events=0” rồi chỉ kiểm tra trạng thái PUBLISHED, vì consumer có thể chưa xử lý hoặc đã skip vào DLQ.

### 20.5 Correlate traces qua async boundary

Một HTTP request tạo order thường kết thúc trước khi relay publish và consumer nhận. **Cùng trace ID parent-child không phải lúc nào cũng hợp lý xuyên thời gian dài/replay**:

- Lưu **traceparent/correlationId** trong outbox nếu cần, và dùng span links khi khởi tạo trace publish/consume.
- Không dùng traceId làm eventId hoặc global dedup key.
- Với broker redelivery, tạo consumer attempt span mới gắn cùng eventId/parent links.
- ARMS traces có retention riêng; operation ledger/outbox giữ audit eventID lâu hơn.

## 21. Backpressure, throughput và batching

### 21.1 Throughput cần tính ở cả ba tầng

Giả sử ứng dụng commit **500 events/giây** vào RDS. Một relay có **5 workers**, mỗi worker claim **50 events mỗi giây**:

~~~text
Nominal relay throughput <= 5 × 50 / 1s = 250 events/s
Incoming events: 500 events/s
Backlog growth >= 250 events/s
After 1 hour:
  250 × 3600 = 900,000 pending events
~~~

Đây là **upper bound minh họa** bỏ qua thời gian broker send, DB writes, locking, worker scheduling và retries; thực tế có thể tệ hơn. **Không tăng batch vô hạn** vì lease time, RDS transactions và RocketMQ quotas sẽ trở thành bottleneck mới.

### 21.2 Tính lease deadline

~~~text
Batch of 10 events
Per publish worst-case timeout: 5 seconds
Sequential worst-case: 10 × 5 = 50 seconds
Lease: 30 seconds

Risk:
  Claims expire before last item is even sent.
  Another worker reclaims and publishes duplicate.

Better:
  Claim smaller batches/one item near send time,
  renew leases, cap send timeout and worker concurrency.
~~~

Fencing giữ DB state đúng khi ownership thay đổi, nhưng **không tránh duplicate broker sends**. Với strict ordering, việc owner failover càng cần **per-shard serial handoff**.

### 21.3 Tối ưu RDS

- Index **(status, available_at, created_at)** và **(status, claim_until)** phù hợp query paths; xem EXPLAIN.
- Không giữ transaction mở lâu hoặc thực hiện broker I/O trong DB transaction.
- Dùng **bounded batch size**, connection pool và scheduler concurrency theo RDS CPU/IOPS/locks.
- Không để **outbox index growth** làm domain writes chậm; archive/purge đã có bảo đảm và retention.
- Tránh câu SELECT COUNT(*) trên hàng trăm triệu rows mỗi giây; dùng metrics incremental và sample queries.
- Khi dùng Multi-AZ RDS, kiểm tra failover semantics và relay crash recovery; đừng đọc outbox từ read replica lag rồi đánh dấu trạng thái trên primary theo dữ liệu cũ.

### 21.4 Tối ưu RocketMQ

- Producer/client reuse, topic type đúng, consistent authentication.
- Group consumers theo business responsibility, không share một consumer group giữa handlers với subscriptions khác nhau.
- Giới hạn retries và max in-flight phù hợp downstream RDS/HTTP capacity.
- Với FIFO, chọn MessageGroup theo aggregateId, tránh một group global làm throughput bottleneck.
- Theo dõi topic retention, lag, retry state và DLQ; tăng partitions/queues không tự giải quyết head-of-line event hoặc per-key serialized dependency.

### 21.5 Khi nào nên dùng DTS thay vì tối ưu poller?

Nếu polling gây quá nhiều **SELECT/UPDATE/locking** và latency target thấp, DTS CDC có thể giảm app-level polling. Nhưng phải trả chi phí DTS, binlog retention/IO, mapping, ordering, source/target permissions và operational ownership. Không chuyển sang CDC chỉ vì polling “cũ”; quyết định dựa trên **cost per verified delivered business event** và DR constraints.

## 22. Chi phí và retention

### 22.1 Những khoản phí

| Lớp | Động lực chi phí |
| --- | --- |
| **RDS MySQL** | Outbox storage, indexes, binlog, connections/IOPS, backup |
| **ACK/ECS relay** | CPU/memory Pods, network, autoscaling, logs |
| **RocketMQ** | Edition, messages, storage/retention, FIFO/consumer group tính phí theo loại |
| **DTS CDC** | Task instance, capacity/source/target network, synchronization |
| **ARMS/SLS** | Spans, indexed logs, storage, retention |
| **DLQ & replay** | Retained messages, replay traffic, side effects |
| **External consumers** | RDS/Tair/API gateway/HTTP provider calls |
| **Human operations** | Incident response, manual reconciliation, backfill |

Giá cụ thể theo account/region/edition và biến động; dùng Alibaba Cloud Billing/Price Calculator. Không suy ra từ số hàng Outbox rằng broker không tính phí cho duplicate: **duplicate publish là request/message mới** theo broker semantics và billing model.

### 22.2 Dự toán storage thô

~~~text
Assume:
  1,000,000 logical events/day
  Average outbox JSON + metadata payload: ~1 KiB
  Retain in RDS for 7 days

Raw payload storage:
  ~7,000,000 KiB = ~6.7 GiB (binary units)

Actual RDS footprint is larger:
  InnoDB row overhead, secondary indexes, undo/redo/binlog,
  replication, backups and disk allocation.
~~~

Đây là **ước tính đơn giản**, không phải kích thước chính xác của MySQL JSON storage. Với **multiple retries** và 3–4 UPDATE status mỗi event, redo/binlog và index churn có thể đáng kể; monitor disk growth và purging.

### 22.3 Phí của retry storm

~~~text
If broker is down and 1 million events are pending:
  Retry each event every second:
    up to 1 million send attempts/second -> disaster.

Use:
  bounded relay concurrency + circuit breaker/backoff,
  jittered next_retry_at, backlog age alerts,
  staged catch-up after broker recovery.
~~~

**Đừng tăng autoscaling vô hạn** khi lỗi broker/root cause chưa được sửa: điều đó có thể làm RDS/ALB/NAT cùng quá tải. Khi broker phục hồi, ramp-up có kiểm soát để tiêu backlog trong budget.

### 22.4 Retention policy nhiều tầng

- **Outbox active table:** giữ NEW/RETRY/CLAIMED chưa giải quyết; PUBLISHED archive theo business audit/replay window.
- **RDS backups/PITR:** phục hồi dữ liệu nguồn, có retention độc lập; khôi phục DB snapshot có thể **resurrect published outbox rows**, nên consumer dedup phải còn hiệu lực.
- **RocketMQ normal topic:** retention theo instance edition/time, không thay archive vĩnh viễn.
- **RocketMQ DLQ:** 5.x dead-letter retention mặc định có thể **off**; bật và theo dõi khi cần.
- **SLS/ARMS logs:** bảo vệ PII, retention thường ngắn hơn business record.
- **OSS event archive:** có thể giữ JSON/event envelopes phiên bản hóa và checksum, với IAM/KMS/lifecycle.

**Khi restore RDS về thời điểm trước PUBLISHED marker**, relay có thể gửi lại những events broker đã nhận. Consumer idempotency/history retention là tuyến phòng thủ quan trọng sau DR.

## 23. Deployment ACK/ECS, HA và Disaster Recovery

### 23.1 Tách API và relay

~~~yaml
# Manifest một phần cho relay lab. Không phải Deployment hoàn chỉnh.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: outbox-relay
  namespace: orders-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: outbox-relay
  template:
    metadata:
      labels:
        app: outbox-relay
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: outbox-relay
          image: YOUR_ACR_REGISTRY/outbox-relay:LAB_VERSION
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: lab
            - name: OUTBOX_MAX_BATCH
              value: "10"
~~~

**Không có DB credentials** trong YAML. App lấy secrets theo approved provider/ACK mechanisms. Liveness kiểm tra sức sống process; **không làm broker outage ngắn khiến cả relay Pods bị restart storm**. Readiness có thể kiểm tra pool/worker readiness, nhưng phải được review để không tự nhân sự cố khi MQ down.

### 23.2 Graceful shutdown

1. Khi Pod nhận SIGTERM, đặt **draining=true**, ngừng claim new events.
2. Chờ sends đang in-flight với timeout nhỏ hơn terminationGracePeriodSeconds.
3. Persist PUBLISHED/RETRY theo claim fencing; logs có eventId/attempts.
4. Close RocketMQ producer/DB connections cleanly.
5. Nếu SIGKILL trước khi hoàn thành, lease hết hạn để worker khác reclaim.
6. Kiểm thử deployment rollout, ACK node drain, HPA scale-down và consumer rebalance.

**Tăng replicas không tự tạo throughput an toàn**: nhiều workers có thể đua claim, phá FIFO per aggregate, tăng RDS pool usage và MQTT quota; topology relay ownership phải phù hợp ordering requirements.

### 23.3 RDS failover

RDS Multi-AZ có thể failover với transient connection errors, transaction uncertainty. Nếu commit response từ RDS bị mất:

~~~text
Spring JDBC commit request sent
RDS committed transaction
App loses connection before COMMIT ACK
API returns 500/timeout but orders + outbox rows exist
Client retries POST /orders
~~~

**Outbox không tự xử lý duplicate command ở ingress.** API phải có **clientRequestId/idempotency key + immutable request hash**, để retry trả về order có sẵn hoặc kiểm tra trạng thái. Nếu tạo orderId mới khi retry, có thể có **hai legitimate outbox events cho hai duplicate orders** — consumer eventId dedup không thể biết đây là cùng một ý định của khách.

### 23.4 Disaster Recovery giữa regions

Khi chuyển vùng:

- Xác định **RDS canonical primary/replica**, commit offsets/binlogs, cross-region RPO/RTO.
- **Fencing old writers/relay** trước khi mở relay ở region DR; hai regions cùng publish từ hai copies có thể phát duplicate/out-of-order.
- Đồng bộ **outbox state, consumer inbox, schemas, broker topic config và message groups**.
- Lưu **stable eventIds** qua DR/replay; đừng sinh lại ids cho events cũ.
- Nếu RocketMQ cross-region replication được dùng, kiểm tra **duplicate behavior, order guarantees, network egress, replay window**; không hứa global FIFO.
- Sau failover, chạy reconciliation từ RDS domain state đến consumer applied state trước khi tuyên bố thành công.

Không coi sao chép YAML/Kubernetes manifests qua hai regions là **exactly-once DR**; điều quan trọng là **ai được phép phát/ghi version mới**.

### 23.5 Backup restore và compensation

Nếu phục hồi RDS từ snapshot cũ:

1. Outbox marker có thể quay về NEW dù message đã publish trước restore.
2. Consumer inbox trên database đích có thể ở version mới hơn source đã restore.
3. Cần **reconciliation plan** cho source of truth và broker/consumer snapshots khác thời điểm.
4. Không replay toàn bộ rồi xóa downstream state đang phục vụ khách mà không có review.
5. Với payment/logistics, có thể cần **compensating business events** và manual review.

## 24. Runbook sự cố Transactional Outbox

### 24.1 Từng bước điều tra

~~~text
Incoming incident: Order PAID but shipping not started
    ↓
Find orderId + paymentOperationId + order version
    ↓
RDS canonical order status and outbox event?
    ├─ Missing event → inspect source transaction/callback code
    └─ Event exists
         ↓
      Outbox status?
         ├─ NEW/RETRY too old → relay/broker/network/backoff
         ├─ CLAIMED expired → crashed worker/lease math
         ├─ QUARANTINED → malformed schema/permissions
         └─ PUBLISHED → broker message trace and consumer group
              ↓
            RocketMQ Ready/Inflight/Retry/DLQ?
              ↓
            Consumer inbox + projection last version?
              ↓
            Correct retry/replay/compensation/manual review
              ↓
            Confirm business outcome, close incident
~~~

### 24.2 Runbook theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bằng chứng và hành động |
| --- | --- | --- |
| Orders PAID nhưng không có Outbox | @Transactional scope sai, separate DataSources, domain bug | Kiểm tra transaction boundary/RDS commit/audit |
| Outbox NEW nhiều giờ | Relay crash/disabled scheduler | Check Deployment, timer, DB connection, EXPLAIN |
| CLAIMED không giảm | Lease hết không reclaim, worker hung | claim_until, owner, fencing, send timeout |
| PUBLISHED thấp, failures tăng | RocketMQ endpoint/ACL/topic mismatch | Producer logs, MQ Console, VPC/TLS |
| Send ACK lost nhưng broker có message | Lost response | Same eventId replay, idempotent consumer |
| Inbox duplicate nhiều | Relay retry, consumer ACK lost, producer failover | Separate duplicate cause/volume |
| Outbox số lượng thấp sau migration DTS | Binlog retention/precheck/table scope sai | DTS task progress, source binlog, mapping |
| Event v8 trước v7 | Multi-poller SKIP LOCKED/out-of-order | Relay shard ownership, versions, FIFO topic |
| Consumer group lag=0 nhưng shipping thiếu | Message filtered/skip/DLQ/ACK early | Inbox/projection/consumer logs, replay |
| Broker DLQ empty dù retries hết | 5.x DLQ retention off | Enable retention, check discard metrics |
| RDS CPU/locks tăng sau deploy relay | Too many pollers/large batches | Query plan/indexes, cap workers |
| PUBLISHED rows phình to | Không archive/purge có điều kiện | Retention policy, indexed DELETE batches |
| Traces không nối qua MQ | Trace context chưa propagate | traceparent/correlation/span links |
| Replay tạo duplicate email | External provider không idempotent | Notification send ledger, provider lookup |
| Data khác sau RDS PITR restore | Outbox/inbox snapshots lệch | Reconcile + idempotent backfill |

### 24.3 Read-only SQL commands

~~~sql
-- Inspect one order and its outbox events.
SELECT order_id, status, version, updated_at
FROM orders_demo
WHERE order_id = 'order-1001';

SELECT event_id, event_type, aggregate_version, status, attempts,
       claim_owner, claim_until, available_at, published_at
FROM outbox_events_demo
WHERE aggregate_type = 'Order' AND aggregate_id = 'order-1001'
ORDER BY aggregate_version, created_at;

-- Find expired claims (read-only).
SELECT event_id, claim_owner, claim_until, fencing_version, attempts
FROM outbox_events_demo
WHERE status = 'CLAIMED' AND claim_until < UTC_TIMESTAMP(6)
ORDER BY claim_until LIMIT 100;
~~~

Không chạy câu lệnh thay đổi trạng thái PUBLISHED/NEW hoặc DELETE Outbox hàng loạt để “chữa” backlog. Những sửa đổi đó có thể **mất event hoặc nhân đôi delivery**. Runbook cho replay cần owner, ticket, exact eventIds, safeguards và post-verification.

### 24.4 Quy trình redrive từ DLQ

1. Kiểm tra **DLQ retention đang bật**, message còn chưa hết TTL.
2. Lấy **original eventId, schemaVersion, aggregateId/version và error cause**.
3. Fix consumer hoặc schema adapter; chạy contract test với payload thật đã redact.
4. Kiểm tra inbox/projection version để quyết định stale, gap hay chưa apply.
5. Redrive theo **stable eventId** với change ticket và rate cap.
6. Theo dõi successful applied business effects, không chỉ broker ACK.
7. Sau replay, đóng incident với số events xử lý/skip/corrected và owner.

## 25. Lab A — Atomic RDS transaction

**Mục tiêu:** xác minh **orders + outbox** cùng commit/rollback, không cần RocketMQ ở bước đầu.

### 25.1 Chuẩn bị

1. RDS MySQL lab hoặc MySQL container/test database thuộc team được phép; không dùng production.
2. Spring Boot 3.x + JDBC starter + Flyway/Liquibase migrations quản lý schema.
3. Tạo **orders_demo** và **outbox_events_demo** từ mục 5.
4. Tạo một order PENDING với version=0, total_minor test, requestId hợp lệ.
5. Cấu hình test application có một DataSource và transaction manager kiểm chứng.

### 25.2 Test commit thành công

~~~sql
INSERT INTO orders_demo
  (order_id,tenant_id,client_request_id,status,version,total_minor,currency)
VALUES
  ('order-lab-1001','tenant-lab','req-lab-1001','PENDING',0,150000,'VND');

-- Call PayOrderService.confirmPaid(tenant-lab, order-lab-1001, payment-lab-1)
-- via Spring bean (not raw SQL) then inspect:
SELECT status, version FROM orders_demo WHERE order_id='order-lab-1001';
SELECT event_id, aggregate_version, status
FROM outbox_events_demo WHERE aggregate_id='order-lab-1001';
~~~

**PASS:** order PAID version=1, đúng **một** OrderPaid NEW cùng aggregateVersion=1. Chưa có broker thì PUBLISHED chưa xuất hiện.

### 25.3 Test rollback do outbox INSERT fail

Trong transaction lab, inject lỗi khi INSERT outbox (ví dụ unique key constraint hoặc mocked exception), rồi query:

~~~text
Expected:
  orders.status remains PENDING
  orders.version remains 0
  outbox rows for that transition: 0
~~~

**Không inject lỗi bằng cách DROP TABLE trên RDS production**. Unit test sử dụng mock repository throw hoặc Testcontainers/test schema riêng. Đảm bảo kiểm thử đi qua Spring proxy @Transactional.

### 25.4 Test rollback do domain invariant

Khi order đã PAID, gọi lại confirmPaid với paymentOperationId khác:

- Update WHERE status=PENDING trả 0, method throw.
- Transaction rollback, không insert OrderPaid thứ hai.
- HTTP handler phải phân biệt **same payment callback duplicate** với **conflicting payment** để phản hồi phù hợp; chỉ ví dụ Service throw chung là chưa đủ production.

### 25.5 Evidence

| Mục | PASS khi |
| --- | --- |
| Atomic transaction | Domain + outbox cùng commit/rollback |
| Event content | eventId unique, schemaVersion/aggregateVersion đúng |
| Retry callback | Không tạo duplicate logical transition |
| Credentials | DB role least privilege, không log secret |
| Time | Transactions ngắn, không gọi broker trong RDS transaction |
| Cleanup | Test rows được dọn theo approval |

## 26. Lab B — Broker ACK lost và relay crash

**Mục tiêu:** chứng minh Outbox at-least-once và consumer idempotency, không tạo topic production.

### 26.1 Test adapter

Dùng **FakeEventPublisher** test double với các chế độ:

~~~text
send(event):
  mode = ACK_OK:
      record event in fake broker
      return messageId

  mode = DROP_ACK_AFTER_STORE:
      record event in fake broker
      throw TimeoutException

  mode = FAIL_BEFORE_STORE:
      throw ServiceUnavailable

  mode = SUCCESS_BUT_WORKER_CRASH:
      record event in fake broker
      return messageId
      [inject worker crash before markPublished]
~~~

Đây là **hợp đồng fake broker của lab**, không mô phỏng chính xác mọi broker internals. Khi kiểm thử, dùng controlled injected faults ở test adapter/namespace riêng.

### 26.2 Test matrix

| Case | Broker observation | Outbox state | Consumer expectation |
| --- | --- | --- | --- |
| Normal ACK | 1 message | PUBLISHED | 1 applied |
| Fail before store | 0 rồi retry | RETRY → PUBLISHED | 1 applied |
| Store then drop ACK | 2 broker messages có thể | RETRY → PUBLISHED | **1 applied** |
| Worker crash after send | 2 broker messages có thể | CLAIMED expired → PUBLISHED | **1 applied** |
| Consumer commit then ACK lost | Redelivery | PUBLISHED unchanged | **1 applied** |
| Consumer DB rollback | Retry | PUBLISHED unchanged | Eventually 1 applied |
| Two relay workers race | Fencing prevents stale state overwrite | One current owner | 1 applied |

**Dấu hiệu đạt:** số broker messages có thể lớn hơn số logical events, nhưng **số trạng thái nghiệp vụ đã áp dụng không vượt 1** cho cùng eventId và consumer.

### 26.3 Inject lệnh kill giữa các bước

~~~text
Point A: After RDS COMMIT, before scheduler sees NEW
Point B: After CLAIMED, before broker send
Point C: After broker stores message, before ACK received
Point D: After broker ACK, before UPDATE PUBLISHED
Point E: After consumer DB COMMIT, before ConsumeResult.SUCCESS
~~~

Test phải chạy lại process/reclaim lease và kiểm tra không mất business event. Cần dùng **fencing_version** để phát hiện stale worker update, không chỉ check claim_until.

### 26.4 Lab clean-up

Thu hồi fake messages/test DB rows và restore fault flags. Trên RocketMQ thật chỉ dùng **topic và consumer group lab**, theo region và billing đã phê duyệt; không đẩy payload giả vào business topic.

## 27. Lab C — Ordering, MessageGroup và gap detection

**Mục tiêu:** chứng minh việc chọn FIFO topic chưa đủ để xử lý đúng thứ tự event khi relay publish đồng thời.

### 27.1 Định nghĩa hai events

~~~json
{
  "eventId": "11111111-1111-4111-8111-111111111111",
  "aggregateId": "order-lab-2001",
  "aggregateVersion": 7,
  "eventType": "OrderPaid",
  "schemaVersion": 1
}
~~~

~~~json
{
  "eventId": "22222222-2222-4222-8222-222222222222",
  "aggregateId": "order-lab-2001",
  "aggregateVersion": 8,
  "eventType": "OrderShipped",
  "schemaVersion": 1
}
~~~

### 27.2 Kịch bản không an toàn

1. Relay A claim v7 rồi bị delay 3 giây trước send.
2. Relay B SKIP LOCKED v7 và claim v8 cùng order.
3. Relay B publish v8 trước với MessageGroup=order-lab-2001.
4. Relay A publish v7 sau.
5. Consumer quan sát thứ tự **v8 → v7** dù topic là ordered/FIFO.

**PASS của negative test:** hệ xác định đây là lỗi production ordering, không tuyên bố FIFO broker sai. Broker chỉ bảo đảm đúng thứ tự **đã được producer gửi và lưu** theo group.

### 27.3 Kịch bản xử lý đúng

- Partitioned relay gắn **stable shard** theo orderId, mỗi shard có một owner.
- Owner phát v7 trước và **đợi send ACK** hoặc resolve unknown send (same eventId) trước v8.
- Topic type là **FIFO/Ordered** và consumer group được cấu hình ordered delivery.
- Consumer kiểm tra **aggregateVersion/event sequence** và từ chối apply v8 nếu predecessor bắt buộc chưa được áp dụng.
- Crash/lease takeover gửi lại v7 nhưng **không tạo hai shipping operations**.

### 27.4 Điều cần đo

| Chỉ số | Kỳ vọng |
| --- | --- |
| Broker production order | v7 trước v8 ở cùng MessageGroup |
| Consumer applied order | v7 trước v8 |
| Duplicate logical v7 | Tối đa một business effect |
| Shard lease takeover | Không có hai active serial publishers sau fencing |
| Hot group | Không block unrelated order groups |
| Version gaps | Có metric/alert và runbook |

### 27.5 Bài tập mở rộng

Nếu một order có 3 loại events khác nhau cùng domain version=8, liệu unique key **(aggregateId, aggregateVersion, eventType)** còn đủ? Nếu có hai events **cùng eventType** trên cùng version, phải dùng thêm **event sequence/discriminator**. Xác định **nghiệp vụ có thật sự cần strict ordering** hay có thể dùng idempotent version-guarded projection để tránh bottleneck.

## 28. Lab D — DTS CDC RDS MySQL sang RocketMQ

**Mục tiêu:** so sánh relay polling và **managed CDC** trên tài khoản lab đã được duyệt, kiểm tra limitations thay vì dựa vào suy đoán.

### 28.1 Preflight

1. Chọn **RDS MySQL version** và **DTS supported region** theo [DTS scenario docs](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance).
2. Xác nhận RocketMQ **non-serverless destination** cho scenario này, dùng **5.x Ordered/FIFO topic** hoặc 4.x Partitionally Ordered theo instance version.
3. Kiểm tra nguồn có **primary key/unique key**, binlog_row_image=FULL, retention tối thiểu theo tài liệu và source permissions.
4. Chọn network/VPC/whitelists, bảo vệ DTS credentials và permissions.
5. Chỉ subscribe **outbox append-only table**, không lấy toàn bảng orders chứa PII.
6. Xác định **full vs incremental initialization** và cutover watermark để không publish historical events ngoài ý muốn.
7. Chọn routing strategy theo business key, kiểm tra **column aggregate_id** được hỗ trợ cho key-based ordering.
8. Có budget giới hạn DTS task và cleanup checklist.

### 28.2 Test CDC

~~~text
Transaction T1:
  INSERT domain state + outbox e7
  COMMIT

Expected:
  DTS sees committed outbox row in binlog
  RocketMQ receives a change message for e7
  CDC envelope mapped to domain integration event
  Consumer inserts inbox e7 + applies effect

Transaction T2:
  INSERT outbox e8
  ROLLBACK

Expected:
  No committed CDC event e8 is delivered
~~~

**Không giả định DTS message body = payload_json thuần**: phải inspect actual destination message envelope và implement transformation/normalization trước shipping consumer nếu cần.

### 28.3 Thử ba ordering strategies

| Strategy | Bài kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Unified partition | Outbox e7/e8 từ nhiều tables | Có thể giữ source ordering, throughput thấp |
| Hash table | Events trong một outbox table | Per-table ordering theo DTS docs, phải kiểm tra target semantics |
| Hash column aggregate_id | Hai events cùng order, nhiều orders khác nhau | Per-order order khi cấu hình/SDK hỗ trợ, các orders song song |

Nếu để default **hash primary key eventId**, hai events cùng order có thể vào partitions khác nhau; **test phải phát hiện nguy cơ** và không coi số partition cao là mặc nhiên tốt hơn.

### 28.4 Test pause DTS

Chỉ trong lab:

1. Pause DTS task hoặc mô phỏng tạm mất target connection theo supported controls.
2. Tiếp tục commit vài outbox events nhỏ.
3. Theo dõi **DTS task lag / source binlog retention window / target backlog**.
4. Resume, kiểm tra tất cả eventIds đến consumer **không thiếu hoặc applied trùng**.
5. Không giữ pause lâu hơn giới hạn binlog retention. Nếu checkpoint không còn, chạy controlled resync/backfill.

### 28.5 Kết quả lab

~~~yaml
# Phiếu nghiệm thu; không phải DTS API payload.
lab: rds-outbox-dts-cdc
source: RDS-MySQL-lab
target: RocketMQ-ordered-topic-lab
checks:
  source_key_and_binlog_precheck_pass: true
  committed_outbox_rows_delivered: true
  rolled_back_rows_not_delivered: true
  envelope_mapped_correctly: true
  duplicate_events_applied_once: true
  ordering_policy_verified: true
  task_pause_resume_reconciled: true
  cleanup_approved: true
~~~

**Một test chỉ PASS khi có evidence** DTS task logs/metrics, RocketMQ messages và consumer inbox/projection, không chỉ khi DTS Console hiện Running.

## 29. Câu hỏi tình huống và đáp án định hướng

### A. Gửi message sau COMMIT thất bại

OrderService commit RDS order=PAID rồi gọi MQ, nhận SocketTimeoutException. Một developer muốn đặt @Retryable ngay vào toàn bộ payOrder().

1. Vì sao retry toàn bộ payment operation có nguy cơ double charge?
2. Khi request đầu đã commit, cách nào khôi phục event?
3. Nên đặt Outbox insert ở đâu?
4. Client HTTP cần idempotency key không?
5. Cần kiểm tra gì để xác nhận consumer đã áp dụng event?

**Gợi ý:** Outbox INSERT trong cùng transaction với business write; relay retry eventId; client duplicate request xử lý bằng request idempotency và payment ledger.

### B. Send ACK bị mất

RocketMQ thực sự nhận OrderPaid eventId=e1, nhưng relay timeout. Relay gửi lại e1 và broker tạo MessageId mới.

1. Có nên mark PUBLISHED ngay sau timeout?
2. Consumer dedup theo broker MessageId có đúng không?
3. Điều nào xảy ra nếu consumer commit DB rồi ACK thất lạc?
4. Khi replay từ DLQ có tạo eventId mới không?
5. Monitor duplicate producer/consumer như thế nào?

**Gợi ý:** timeout = unknown publish result; retry same eventId, consumer dedup (consumerName,eventId) trong local transaction, không dùng broker messageId làm business key.

### C. Hai poller workers làm đảo event order

Worker A claim v7 nhưng gửi chậm; B claim v8 với SKIP LOCKED và publish trước. Cả hai đều dùng cùng MessageGroup.

1. FIFO topic có sửa được production order sai không?
2. SKIP LOCKED bảo đảm fairness/order không?
3. Thiết kế shard lease/serial producer thế nào?
4. Consumer làm gì khi nhận v8 trước v7?
5. Nếu version v7 thuộc event không relevant với shipping thì áp gap rule ra sao?

**Gợi ý:** producer-order là trách nhiệm relay; per aggregate serial publisher hoặc version guard/gap. Dùng **event stream sequence riêng** nếu filtered domain events làm version không liên tục.

### D. DTS destination là RocketMQ 5.x Serverless

Đội muốn dùng DTS trực tiếp RDS MySQL → RocketMQ Serverless mới mua, vì “cả hai đều là Alibaba Cloud”.

1. Scenario DTS 07/2026 có cho non-serverless hay serverless destination?
2. Topic 5.x phải chọn message type nào?
3. Cần kiểm tra binlog_row_image và retention ra sao?
4. Nếu cannot use DTS target, phương án còn lại?
5. Mapping CDC envelope sang Integration Event thế nào?

**Gợi ý:** docs yêu cầu **destination non-serverless** cho scenario này, 5.x ordered topic, source PK, binlog FULL và retention tối thiểu. Có thể dùng application poller; không suy mọi region/edition hỗ trợ DTS.

### E. Outbox publisher đánh dấu PUBLISHED trước send

Đội muốn tránh duplicate bằng cách UPDATE status=PUBLISHED rồi mới gọi RocketMQ.

1. Crash giữa hai bước gây lỗi gì?
2. Vì sao send rồi mark PUBLISHED chấp nhận duplicates lại tốt hơn?
3. Duplicate phía consumer xử lý ra sao?
4. Nếu external SMS provider không idempotent thì sao?
5. Tại sao “exactly once” phải nêu rõ layer?

**Gợi ý:** mark-before-send gây **lost event**, trái mục tiêu Outbox. Send-before-mark + consumer inbox/ledger và eventual reconciliation.

### F. Poison event bị chuyển DLQ

OrderPaidV3 đến shipping-service chưa hỗ trợ schema v3. RocketMQ retry hết nhưng operator không thấy message trong DLQ.

1. RocketMQ 5.x dead-letter retention có bật mặc định không?
2. Có thể điều gì đã xảy ra với message?
3. Đặt alerts khi nào?
4. Replay cần giữ ID/version nào?
5. Khi event sau đã xử lý, cần re-evaluate version state ra sao?

**Gợi ý:** 5.x DLQ retention mặc định có thể off; bật retention trước khi production, alert khi retries/DLQ/discard tăng, replay eventId cũ sau schema fix.

### G. Restore RDS về snapshot một giờ trước

Trước restore, 10.000 Outbox events đã PUBLISHED; sau restore, 2.000 rows xuất hiện với status=NEW.

1. Có nên xóa 2.000 rows ngay không?
2. Nếu phát lại, consumer có xử lý trùng không?
3. Nếu inbox DB cũng restore lệch thời điểm?
4. Reconciliation cần bằng chứng nào?
5. DR fencing giúp điều gì?

**Gợi ý:** source/inbox/broker checkpoints lệch; cần audit/reconcile, stable eventId, consumer dedup và manual correction. Không xóa không chứng cứ; fencings ngăn old relay phát song song.

### H. Outbox phát sự kiện không tương ứng domain row

Một @Transactional service tự gọi method khác có @Transactional, nhưng method đó chạy ngoài proxy và ghi Outbox qua DataSource thứ hai.

1. Có thật hai writes cùng transaction không?
2. Spring proxy/self-invocation tác động thế nào?
3. Test rollback phải chứng minh điều gì?
4. Có thể dùng TransactionTemplate khi nào?
5. Production nên instrument transaction boundaries ra sao?

**Gợi ý:** @Transactional trên self-invoked method có thể không áp; DataSource khác không tự tham gia. Đảm bảo một transaction manager/connection và rollback test.

### I. Cache outage gây downstream overload

Consumer ghi loyalty points vào RDS, nhưng Redis cache mất và mọi retry event đọc lại RDS. Broker retries tăng, DLQ gần đầy.

1. Cần giới hạn consumer concurrency/retry không?
2. Có nên ACK sớm để giảm lag?
3. Inbox dedup vẫn giúp gì?
4. Nên dùng bulkhead/backpressure ở đâu?
5. Khi Redis hồi phục thì catch-up ra sao?

**Gợi ý:** không ACK trước business commit, bounded concurrency và retries, worker slowdown, alert lag/retention, catch-up có điều tiết.

### J. Một tháng sau sản xuất, phí tăng

Outbox PUBLISHED rows chưa archive, broker topic retry cao, SLS lưu full event payload. Đội muốn tắt metrics và xóa cả bảng để giảm bill.

1. Những chi phí thực sự nằm ở đâu?
2. Có thể giảm duplicate sends bằng gì?
3. Retention và replay window do ai quyết?
4. Có thể xóa rows NEW/RETRY/QUARANTINED?
5. Giải pháp giảm high-cardinality logs/metrics?

**Gợi ý:** index/query tuning, archive PUBLISHED theo evidence, cap retries, dùng structured PII-redacted logs/retention, không xóa unresolved events.

## 30. Những ngộ nhận dễ gây mất event hoặc duplicate effects

| Ngộ nhận | Phân biệt đúng |
| --- | --- |
| “@Transactional bao luôn RocketMQ send.” | Chỉ JDBC/local resources theo transaction manager; MQ thường nằm ngoài |
| “Gửi message trước COMMIT là nhanh và an toàn.” | Consumer có thể nhận event cho DB transaction đã rollback |
| “Gửi message trong AFTER_COMMIT là Outbox.” | Callback không durable khi process crash sau COMMIT |
| “Outbox bảo đảm broker chỉ nhận một message.” | ACK lost có thể khiến relay phát trùng |
| “RocketMQ messageId là eventId.” | MessageId thay đổi khi republish; dùng stable logical eventId |
| “RocketMQ exactly-once delivery tự bảo đảm invoice/email đúng một lần.” | Business side effects cần inbox/idempotency/reconciliation |
| “PUBLISHED tức mọi consumer đã hoàn thành.” | Chỉ cho biết producer ghi nhận broker ACK |
| “Consumer ACK rồi mới ghi DB cho nhanh.” | Crash có thể mất business effect |
| “INSERT inbox trước, UPDATE projection sau ở hai transactions vẫn an toàn.” | Crash giữa hai commits dẫn tới permanent skip |
| “DuplicateKey là lỗi hệ thống luôn phải retry.” | Có thể là dedup success, phải kiểm tra constraint nào vi phạm |
| “Bỏ duplicate message lúc nào cũng đủ.” | eventId bị tái sử dụng với payload khác là incident |
| “Một retry event phải được cấp UUID mới.” | Replay logical event phải giữ eventId |
| “Một broker error 500 chắc chắn message chưa lưu.” | Send timeout có thể là lost ACK sau broker commit |
| “Mark PUBLISHED trước send giúp tránh duplicate hoàn toàn.” | Gây lost events khi crash |
| “Có SKIP LOCKED thì chắc chắn FIFO.” | SKIP LOCKED bỏ qua row bị lock, có thể lấy version mới trước |
| “FIFO topic sẽ sắp xếp lại aggregateVersion.” | FIFO theo **production order** nhận được, không theo business version |
| “Cùng MessageGroup từ nhiều producers cũng strict FIFO.” | RocketMQ 5.x yêu cầu single producer và serial sending cho production order |
| “Global MessageGroup an toàn nhất.” | Dễ tạo hot group/head-of-line bottleneck |
| “Cứ nhận v9 với lastApplied=7 vì v9 mới hơn.” | Có thể thiếu v8; cần gap policy theo stream contract |
| “Mọi aggregateVersion gap là lỗi.” | Stream có thể lọc out events, cần event sequence phù hợp |
| “DLQ luôn giữ message theo mặc định.” | RocketMQ 5.x dead-letter retention có thể tắt mặc định |
| “RocketMQ retry sau lỗi permanent sẽ tự sửa schema.” | Cần schema fix/quarantine/controlled replay |
| “DTS chỉ cần connect RDS và RocketMQ.” | Cần PK, binlog FULL, retention, topic type, network, quotas |
| “DTS RDS→RocketMQ hỗ trợ mọi Serverless target.” | Scenario docs yêu cầu non-serverless destination |
| “DTS hash theo eventId sẽ giữ thứ tự per orderId.” | Hash PK eventId có thể tách các versions của cùng order |
| “DTS task Running đồng nghĩa mọi consumer cập nhật.” | CDC checkpoint khác downstream applied state |
| “Tăng RocketMQ partitions không đổi ordering.” | Routing/resharding và ordering scope có thể đổi |
| “DTS full sync không ảnh hưởng lịch sử Outbox.” | Có thể replay historical rows nếu cutover sai |
| “Outbox immutable thì không thể archive.” | Có thể archive PUBLISHED theo evidence/retention; chưa xử lý phải giữ |
| “Xóa tất cả Outbox rows sau khi backup RDS là an toàn.” | Restore/replay/audit/DLQ có retention khác, cần policy |
| “Cần Redis cache cho Outbox thay vì RDS vì nhanh hơn.” | Durable atomicity với domain transaction mới là yêu cầu cốt lõi |
| “Hai DataSources với @Transactional tự tạo ACID chung.” | Không có distributed transaction nếu không cấu hình thực sự |
| “Spring self-invocation luôn kích hoạt @Transactional.” | Proxy có thể bị bypass |
| “Cứ tăng ACK replicas nếu Outbox backlog tăng.” | Có thể làm RDS/broker quá tải, phá per-key serial order |
| “Một consumer lag=0 đủ chứng minh data consistent.” | Inbox/projection có thể thiếu vì skip/ACK early |
| “MQ chỉ là transport, không cần security/data governance.” | Outbox data được sao chép tới broker, DLQ, logs, backups |
| “Saga/transactional messages làm consumer không cần idempotency.” | Redelivery và external side effects vẫn cần dedup |

## 31. Checklist production: Domain → Outbox → RocketMQ → Consumer

**Business contract và RDS transaction**

- [ ] Đã định nghĩa **domain invariant** và sự kiện chỉ xuất hiện khi business transition commit.
- [ ] Domain write và Outbox INSERT dùng **cùng RDS transactional database/transaction manager**.
- [ ] Không có outbound RocketMQ send trong RDS transaction; không coi AFTER_COMMIT là durable.
- [ ] Client HTTP/API callbacks có **idempotency key** và unique constraint, không tạo duplicate domain operations.
- [ ] Outbox có eventId stable, aggregateId, aggregateVersion hoặc event sequence, schemaVersion, occurredAt.
- [ ] Event payload là snapshot immutable, data minimization và business contract được review.
- [ ] Có guard cho duplicate domain callback/state transition; không double charge/ship.
- [ ] RDS schema có indexes phù hợp dispatch/status/lease và migration rollback plan.
- [ ] Không ghi outbox qua DataSource/transaction manager thứ hai ngoài ý muốn.
- [ ] Đã test rollback do Outbox INSERT lỗi và commit ACK lost.

**Relay và reliability**

- [ ] Relay claim trong transaction ngắn và gửi MQ **ngoài** transaction.
- [ ] Có SKIP LOCKED/lease/fencing (hoặc coordination mechanism tương đương) theo MySQL version/replication mode.
- [ ] Expired claims được reclaim; owner/fencing stale update bị ngăn.
- [ ] Mỗi send timeout có outcome **ambiguous**, không đánh dấu PUBLISHED khi chưa nhận ACK.
- [ ] Relay retry giữ **same eventId + same payload**, có backoff/jitter/max attempts và quarantine.
- [ ] Có logic **ACK lost → republish → consumer dedup** đã kiểm thử.
- [ ] Batch size và claim lease phù hợp send timeout/broker throughput; không để lease hết giữa batch.
- [ ] Producer lifecycle reuse và graceful shutdown/ACK rollout được kiểm chứng.
- [ ] Chỉ chạy **một relay mode active** cho event stream (poller hoặc CDC) trừ khi dual mode được thiết kế riêng.
- [ ] Có owner và runbook cho Outbox rows NEW/RETRY/CLAIMED/QUARANTINED quá hạn.

**Ordering và consumer**

- [ ] Đã xác định **scope thực sự cần FIFO** (per aggregate/message group) thay vì toàn topic.
- [ ] Nếu strict FIFO, relay có **single/serial producer per ordering group** và stable shard ownership.
- [ ] RocketMQ 5.x topic MessageType FIFO/Ordered và consumer group ordered delivery được cấu hình đúng.
- [ ] SKIP LOCKED không được coi là phép sắp thứ tự aggregate; có event sequence/gap policy.
- [ ] Consumer validate schemaVersion và eventId, **dedup trong local transaction** với business effect.
- [ ] ACK broker chỉ sau khi local DB transaction commit thành công.
- [ ] Consumer không ACK SUCCESS trước async future completion/durable handoff.
- [ ] Có cơ chế giải quyết external SMS/HTTP side effects ambiguous bằng provider idempotency hoặc consumer outbox.
- [ ] Broker retry, DLQ retention, replay, poison event và gap detection được test.
- [ ] Không dùng broker MessageId làm business dedup key.
- [ ] Có cách rebuild projection từ event archive/ledger khi cần, không xóa inbox production mù quáng.

**DTS CDC nếu sử dụng**

- [ ] Đã kiểm tra **RDS MySQL → RocketMQ DTS scenario** hỗ trợ region/versions/edition thực tế.
- [ ] RocketMQ destination **non-serverless** cho scenario docs 07/2026 và topic type phù hợp.
- [ ] Source tables có PK/unique key, binlog_row_image FULL và retention đủ cho outage window.
- [ ] DTS task có least-privilege source/target permissions, network/VPC/whitelist đúng.
- [ ] Chỉ capture Outbox relevant DML; không publish row UPDATE state thành domain event sai.
- [ ] Kiểm tra actual CDC message envelope và transformer/schema mapping.
- [ ] Đã chọn **partition routing** đúng per-order/cross-table ordering requirements.
- [ ] Full sync/cutover watermark không lặp historical events ngoài ý muốn.
- [ ] Có DTS task lag/retention alerts, resync/recovery procedure và pricing budget.

**Security, SLO, vận hành và chi phí**

- [ ] RAM/DB/MQ identities tách theo producer, consumer, relay, operator.
- [ ] RDS private network, TLS/ACL và secrets rotation theo supported mechanisms.
- [ ] Outbox/MQ/DLQ/logs không chứa secrets/payment card/PII không cần thiết.
- [ ] ARMS/SLS traceId/correlationId/eventId liên kết được producer, relay và consumer.
- [ ] Có metrics **oldest pending age, send retry, CLAIMED expired, DLQ, consumer version gap, business apply latency**.
- [ ] Alert có owner, escalation, runbook và bằng chứng cần để khép incident.
- [ ] Outbox retention/backup/PITR/OSS archive và RocketMQ message retention đồng bộ với replay SLO.
- [ ] Có quy trình DR/fencing old writers, tránh double publish khi failover region.
- [ ] Tính tổng cost RDS indexes/binlog, ACK worker, RocketMQ messages/retries, DTS, ARMS/SLS.
- [ ] Đã fault-test **crash before/after COMMIT, lost ACK, stale lease, consumer duplicate, out-of-order, poison event, RDS restore**.
- [ ] Mọi lab resource/topic/DB row/role được cleanup theo approval sau khi lưu evidence.

## 32. Tài liệu chính thức Alibaba Cloud và nền tảng

Các tài liệu dưới đây được đối chiếu theo nội dung công bố đến **29/11/2026**. Vì Alibaba Cloud có các dòng **RocketMQ 4.x/5.x, gRPC/Remoting/HTTP và các edition/region khác nhau**, hãy kiểm tra chính xác **topic type, Java SDK version, DTS support matrix, RAM/ACL và giá** trước khi triển khai.

### RocketMQ 5.x — delivery, ordering, SDK và DLQ

- [ApsaraMQ for RocketMQ 5.x — Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — gRPC ClientServiceProvider, Producer/PushConsumer/SimpleConsumer và SDK version guide.
- [RocketMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — same MessageGroup/single producer/serial send, ordered group, retry blocking, hot groups.
- [RocketMQ 5.x — Producers](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/producer) — reuse producers, normal vs transactional/ordered semantics.
- [RocketMQ 5.x — Message definitions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — event body, keys, tags, message types, attempts.
- [RocketMQ 5.x — Sending retry and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — ambiguous send timeout, retry duplicates và safe consumer design.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/SimpleConsumer behavior, retry/timeout/limits.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — retention mặc định off, DLQ topic/replay policies (06/2026).
- [RocketMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half messages, local transaction/checker, phân biệt với Outbox.
- [RocketMQ 5.x — Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — time-based retention và consumer backlog risks.
- [RocketMQ 5.x — SLA best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla) — idempotent consumption, failover, ambiguous send, metrics (09/2026).
- [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — quotas, retries, PushConsumer limits (2026).

### DTS / CDC từ RDS MySQL đến RocketMQ

- [DTS — Synchronize data from RDS MySQL to RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance) — destination non-serverless, 5.x Ordered/4.x Partitionally Ordered, PK/binlog FULL/retention, whitelist, limitations (07/2026).
- [DTS — Rules of ordered messages delivered to RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/rules-of-the-ordered-messages-delivered-to-rocketmq) — unified partition, table hash, column hash, eventual consistency, scaling caveats (03/2026).
- [DTS — Track changes from RDS for MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/track-data-changes-from-an-apsaradb-rds-for-mysql-instance-1) — source change tracking, binlog, table scope, permissions (09/2026).
- [DTS — MySQL synchronization guide](https://www.alibabacloud.com/help/en/dts/user-guide/mysql-source-data-synchronization-operation-guide) — region/network/precheck/object mappings, CDC task steps (08/2026).

### Spring transaction, MySQL locking và Alibaba Cloud vận hành

- [Spring Framework — Declarative transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — @Transactional scope, proxy, rollback semantics.
- [Spring Framework — Transaction-bound events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — @TransactionalEventListener phases, AFTER_COMMIT không thay durable Outbox.
- [Spring Framework — Programmatic transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — TransactionTemplate, local transaction boundaries.
- [MySQL 8 — SELECT statement](https://dev.mysql.com/doc/refman/8.0/en/select.html) — FOR UPDATE SKIP LOCKED, queue-like tables và limitations.
- [Alibaba Cloud — ApsaraDB RDS for MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-overview/) — relational transactions, backup/HA/monitoring.
- [Alibaba Cloud — Container Service for Kubernetes ACK](https://www.alibabacloud.com/help/en/ack/product-overview/what-is-ack) — microservice/worker deployment, workload security/observability.
- [Alibaba Cloud — Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — least privilege RAM roles/policies.
- [Alibaba Cloud — Simple Log Service](https://www.alibabacloud.com/help/en/sls/) — logs, retention, access/indexing.
- [Alibaba Cloud — ARMS](https://www.alibabacloud.com/help/en/arms/) — application tracing and metrics.
- [Alibaba Cloud — Pricing Calculator](https://www.alibabacloud.com/pricing-calculator) — RDS, RocketMQ, ACK, DTS, storage/network cost estimates.

**Tóm tắt thiết kế:** **Commit domain + event record trong một RDS transaction; relay/CDC gửi broker sau commit và chấp nhận duplicate; consumer xác thực/idempotent với inbox trong transaction của mình; version guard bảo vệ ordering; reconciliation và observability xử lý những phần còn lại.** Transactional Outbox là **chuỗi bảo đảm có điều kiện**, không phải lời hứa exactly-once toàn hệ thống.
