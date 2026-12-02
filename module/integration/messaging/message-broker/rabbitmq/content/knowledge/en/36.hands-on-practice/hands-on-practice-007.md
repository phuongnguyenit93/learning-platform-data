# Xử lý đơn hàng bằng outbox, inbox và nghiệp vụ lũy đẳng

> **Chương:** Thực hành tổng hợp  
> **Bài toán:** Xây dựng quy trình tạo đơn hàng và giữ hàng trong kho bằng **PostgreSQL + RabbitMQ + Java/Spring AMQP**, dùng **transactional outbox**, **inbox/idempotent consumer**, **publisher confirms**, **mandatory returns**, **ACK sau khi commit** và **retry/recovery** có kiểm soát.
>
> **Phạm vi chạy:** Docker Compose và hai tiến trình Spring Boot trên máy phát triển; nâng cao trên RabbitMQ cluster/quorum queue ở môi trường staging riêng. Mọi dữ liệu, account và event ID trong bài là **synthetic**; không triển khai các lệnh lỗi mô phỏng, xóa dữ liệu hoặc restart broker trên production.
>
> **Lưu ý phiên bản:** Ví dụ Java hướng tới JDK 17+, Spring Boot 3.x/Spring AMQP tương thích với nhau, RabbitMQ 4.x và PostgreSQL 17. Khi hiện thực hãy **pin exact patch và image digest**, kiểm tra API/config theo bản đang dùng; ví dụ không thay thế review bảo mật, performance hay DR của production.

## 1. Tại sao cần outbox và inbox?

Một yêu cầu HTTP tạo đơn hàng có ít nhất hai tác dụng:

1. Ghi đơn hàng vào database.
2. Phát event `OrderCreated` để dịch vụ kho giữ hàng.

Nếu làm bằng hai thao tác độc lập:

```java
orderRepository.save(order);              // DB COMMIT?
rabbitTemplate.convertAndSend(event);     // RabbitMQ accepted?
```

một crash có thể xảy ra **sau khi DB commit nhưng trước publish**: đơn hàng tồn tại mà dịch vụ kho không bao giờ nhận event. Nếu publish trước rồi DB transaction rollback, dịch vụ kho có thể giữ hàng cho đơn không tồn tại. Và nếu broker đã nhận message nhưng client timeout trước confirm, retry có thể tạo **hai physical deliveries**.

**Transactional outbox** ghi thay đổi nghiệp vụ và một record "cần phát" trong **cùng local DB transaction**. Một dispatcher riêng publish outbox records với RabbitMQ confirms. **Transactional inbox** ghi marker đã xử lý **cùng transaction** với thay đổi nghiệp vụ tại consumer. Nếu delivery lặp, consumer nhận biết ID và không xử lý side effect lần hai.

Mục tiêu **không phải exactly-once physical delivery**, mà là:

- Không bỏ sót ý định publish đã commit của đơn hàng, giả định DB/outbox được bảo vệ và dispatcher phục hồi được.
- Delivery giữa các hệ thống có thể **at-least-once** và **duplicate**.
- Một logical event chỉ tạo ra **một hiệu ứng nghiệp vụ trong phạm vi transaction local**.
- Có căn cứ để đối soát event IDs và điều tra trạng thái `IN_DOUBT`.
- Không cần distributed transaction/2-phase commit giữa RabbitMQ và PostgreSQL.

### Kết quả học tập

Sau bài này, người học có thể:

1. Thiết kế hai bounded contexts `orders` và `inventory` với database ownership riêng.
2. Ghi đơn hàng, idempotency key và outbox trong một PostgreSQL transaction.
3. Claim outbox có lease, `FOR UPDATE SKIP LOCKED` và chỉ mark published sau confirms + no returns.
4. Giữ cùng `eventId` khi publish retry, phân biệt attempt ID với logical ID.
5. Consume bằng manual ACK sau DB commit; ghi inbox marker và cập nhật stock cùng transaction.
6. Xử lý trùng HTTP request, trùng RabbitMQ delivery và crash ở từng điểm trong flow.
7. Tạo result event `StockReserved` hoặc `StockRejected` qua outbox để order status tiến tới kết quả.
8. Phân biệt thiếu hàng (business rejection) với lỗi hạ tầng tạm thời, không tạo retry storm.
9. Dùng DLX/DLQ/quarantine và replay có phê duyệt thay vì purge queue.
10. Kiểm chứng producer/consumer SQL invariants, queue routing, redelivery, SLO và đối soát theo event IDs.

## 2. Yêu cầu nghiệp vụ và hợp đồng xử lý

HTTP client gửi:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: web-checkout-12345

{"sku":"BOOK-1","quantity":2}
```

Kết quả đồng bộ của API là **đơn đã được tiếp nhận**, không phải đã giữ hàng xong:

```json
{
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "status": "CREATED"
}
```

Sau đó RabbitMQ xử lý bất đồng bộ:

1. `order-service` tạo bản ghi order với `status=CREATED`, outbox `OrderCreated`.
2. Dispatcher order publish event tới `orders.events`, routing key `orders.created`.
3. `inventory-service` nhận event từ `inventory.order-created.q`.
4. Trong **một inventory DB transaction**, inbox nhận `eventId` mới và giảm stock nếu đủ; tạo reservation và outbox `StockReserved`/`StockRejected`.
5. Dispatcher inventory publish kết quả tới `inventory.events`.
6. `order-service` consume kết quả từ `orders.inventory-result.q`, inbox dedup và cập nhật order `RESERVED` hoặc `REJECTED` trong một transaction.
7. Client xem `GET /orders/{orderId}` hoặc nhận notification của lớp ứng dụng (nâng cao).

**Quy tắc nghiệp vụ:** không tự động "cộng bù stock" chỉ vì kết nối RabbitMQ lỗi. Inventory transaction có thể đã commit nhưng ACK mất; lặp event được inbox và reservation uniqueness ngăn giảm tồn hai lần.

### Những điều lab KHÔNG hứa

- Không có atomic transaction bao trùm **cả hai database và broker**.
- RabbitMQ confirms không tương đương consumer database commit.
- Queue durable và message persistent không thay thế backup, cluster HA hoặc RPO.
- Một RabbitMQ node trong Compose **không có node-level HA**, kể cả queue durable.
- API idempotency chỉ áp dụng nếu caller **tái sử dụng chính xác cùng key** cho cùng request.
- Không tự giải quyết mọi business saga (thanh toán, hoàn tiền, vận chuyển, hủy sau reservation).

## 3. Kiến trúc tổng thể

```mermaid
flowchart LR
    HTTP[Checkout HTTP] --> OS[order-service]
    OS --> ODB[(ordersdb)]
    ODB --> OO[(orders outbox)]
    OO --> OD[Orders outbox dispatcher]
    OD -->|confirmed + mandatory| EX1[orders.events topic]
    EX1 --> IQ[inventory.order-created.q]
    IQ --> IS[inventory-service]
    IS --> IDB[(inventorydb)]
    IDB --> IN[inventory inbox + reservations]
    IDB --> IO[(inventory outbox)]
    IO --> ID[Inventory outbox dispatcher]
    ID -->|confirmed + mandatory| EX2[inventory.events topic]
    EX2 --> OQ[orders.inventory-result.q]
    OQ --> OS
    IQ -.-> DLX[errors.dlx + DLQs]
    OQ -.-> DLX
```

Điểm cố ý:

- **Mỗi service chỉ ghi database của chính mình.** Trong lab, hai database dùng chung PostgreSQL instance để tiết kiệm tài nguyên; đây là hai **local transactions** khác nhau, không phải một global transaction.
- Mỗi chiều messaging có **outbox** và consumer có **inbox**.
- RabbitMQ chỉ mang dữ liệu và xác nhận publish/delivery; nghiệp vụ thành công được chứng minh bằng **database commit**.
- Mỗi event có `eventId` UUID độc lập với `orderId` UUID.
- Mỗi HTTP request có `Idempotency-Key` giúp chống double order creation từ HTTP retries.
- DLQ chỉ xử lý những message không thể xử lý theo policy; DLQ chưa phải business complete.

## 4. State machines của order và outbox

### Order state

```mermaid
stateDiagram-v2
    [*] --> CREATED: HTTP request accepted
    CREATED --> RESERVED: StockReserved event processed
    CREATED --> REJECTED: StockRejected event processed
    RESERVED --> [*]
    REJECTED --> [*]
```

Không cho phép một event đến muộn đổi `RESERVED` thành `REJECTED` hoặc ngược lại. Một logical result event được inbox dedup; nếu có **hai result events khác nhau mâu thuẫn**, phải raise incident, không im lặng ghi đè trạng thái.

### Outbox state

```mermaid
stateDiagram-v2
    [*] --> PENDING: local transaction commits
    PENDING --> LEASED: worker claims a batch
    LEASED --> PUBLISHED: confirm ACK and no mandatory return
    LEASED --> PENDING: NACK, return, timeout, failure
    LEASED --> LEASED: worker lease expires, another claim
    PUBLISHED --> [*]
```

- `PENDING`: chưa có confirm thành công.
- `LEASED`: một dispatcher đang phụ trách trong thời hạn giới hạn.
- `PUBLISHED`: broker confirm đã nhận, **không có mandatory return**; consumer chưa chắc đã commit.
- Lease hết hạn hoặc DB update sau confirm thất bại có thể làm **publish lại cùng eventId**.
- Chính vì vậy cần inbox, không chỉ outbox.
- Retry cần backoff+jitter và policy giới hạn phù hợp; không xóa record chỉ vì attempts tăng.

## 5. Event envelope có định danh ổn định

Dùng hợp đồng JSON như sau:

```json
{
  "eventId": "12c22386-f061-4399-9542-156d07c9a5ae",
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "type": "OrderCreated",
  "sku": "BOOK-1",
  "quantity": 2,
  "schemaVersion": 1
}
```

Kết quả trả về dùng envelope cùng cấu trúc, chỉ khác `eventId` và `type`:

```json
{
  "eventId": "47ba92b9-a76f-45e7-8926-918733c5a98b",
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "type": "StockReserved",
  "sku": "BOOK-1",
  "quantity": 2,
  "schemaVersion": 1
}
```

| Trường | Quy tắc |
| --- | --- |
| `eventId` | UUID ổn định **trên mọi publish attempts của cùng event** |
| `orderId` | Định danh aggregate order xuyên hai services |
| `type` | `OrderCreated`, `StockReserved`, `StockRejected` |
| `sku` | SKU của đơn, dạng phi nhạy cảm trong lab |
| `quantity` | Số lượng dương |
| `schemaVersion` | Phiên bản schema để kiểm tra compatibility |
| HTTP `Idempotency-Key` | Request-level key, không thay cho `eventId` |
| Attempt/correlation ID | Có thể thay đổi mỗi lần publish; không dùng làm dedup key |

**Không** tạo `eventId` mới mỗi lần retry outbox. Nếu một order được publish hai lần nhưng có hai IDs mới, inbox sẽ coi là hai logical events; reservation uniqueness có thể ngăn over-reserve nhưng pipeline sẽ phát sinh conflict/poison không cần thiết.

## 6. Đồ nghề và điều kiện đầu vào

| Thành phần | Dùng trong lab |
| --- | --- |
| JDK | 17+; kiểm tra compatibility với Boot đang dùng |
| Spring Boot / Spring AMQP | Bản tương thích, có `spring-boot-starter-amqp` trong dòng Boot 3.x |
| Spring JDBC + PostgreSQL driver | Local transactions, SQL inventory/outbox/inbox |
| RabbitMQ | RabbitMQ 4.x, Management plugin để quan sát; một broker trong lab |
| PostgreSQL | 17 (hai database `ordersdb` và `inventorydb`) |
| Docker Compose | Broker + DB trong containers |
| Maven | Build/run hai Spring Boot services |
| curl/HTTP client | Gửi HTTP có `Idempotency-Key` |
| psql hoặc Docker exec psql | Kiểm tra invariants và queue-related SQL |
| Metrics/logs | Publisher confirm, return, retry, duplicate, inbox commits, queue ready/unacked |

Không yêu cầu cloud account, Kubernetes cluster hay secrets production. Phải bảo đảm máy có đủ RAM/disk và cổng 5432/5672/15672 chưa bị dịch vụ khác chiếm.

### Tên artifacts trong hướng dẫn

Các cấu trúc project và snippets `compose.yml`, `schema-orders.sql`, các class Java dưới đây là **mã mẫu trong bài học**, không phải file được tạo ngoài phạm vi bài được giao.

## 7. Các tệp dự kiến trong project thực hành

```text
orders-inbox-outbox-lab/
  compose.yml
  sql/
    orders.sql
    inventory.sql
  order-service/
    pom.xml
    src/main/resources/application.yml
    src/main/java/lab/orders/
      OrderApplication.java
      OrderController.java
      OrderService.java
      OrderResultListener.java
      OrderResultService.java
    src/main/java/lab/common/
      OrderEvent.java
      OutboxStore.java
      OutboxDispatcher.java
  inventory-service/
    pom.xml
    src/main/resources/application.yml
    src/main/java/lab/inventory/
      InventoryApplication.java
      InventoryListener.java
      InventoryService.java
    src/main/java/lab/common/
      OrderEvent.java
      OutboxStore.java
      OutboxDispatcher.java
  topology-provisioner/
    src/main/java/lab/topology/
      TopologyBootstrap.java
```

Trong bản mẫu đơn giản, `lab.common` được **copy có kiểm soát** vào từng service để tránh yêu cầu cấu hình Maven multi-module. Production nên đưa schema/serialization contracts vào thư viện dùng chung có version hoặc contract schemas, nhưng tránh buộc hai services deploy cùng lúc.

## 8. Docker Compose cho môi trường lab

```yaml
services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: ${PG_PASSWORD:?set PG_PASSWORD first}
      POSTGRES_DB: postgres
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg_lab_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 30

  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?set RABBITMQ_PASSWORD first}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 5s
      timeout: 5s
      retries: 30

volumes:
  pg_lab_data:
  rabbitmq_lab_data:
```

**Cảnh báo:**

- `postgres:17` và `rabbitmq:4-management` là tags minh họa của một lab. Trong production pin exact patch và digest đã kiểm tra; không dùng mutable tags.
- Bind `127.0.0.1` để không công khai plaintext AMQP/Management/PostgreSQL ra mạng bên ngoài máy lab.
- Mật khẩu được lấy từ environment của Compose; **không** commit `.env` chứa secret thật.
- RabbitMQ lab dùng user `lab`; production phải có service accounts riêng (publisher/consumer/provisioner) với permissions tối thiểu.
- `check_running` cho biết ứng dụng RabbitMQ đang chạy, **không** chứng minh queue quorum, routing hoặc business SLO.
- Không dùng `docker compose down -v` khi đang cần giữ outbox/queues để đối soát; flag `-v` **xóa volumes**.
- Một RabbitMQ node không có node-level HA; lab này kiểm chứng **logic tính đúng đắn**, không chứng minh quorum failover.

### Khởi động lab

```bash
# Linux/macOS. Tạo secrets chỉ trong session lab; không paste secrets lên ticket.
export PG_PASSWORD='replace-with-strong-lab-password'
export RABBITMQ_PASSWORD='replace-with-strong-lab-password'

docker compose up -d
docker compose ps

# Câu lệnh chỉ đọc để kiểm tra readiness tổng quát.
docker compose exec rabbitmq rabbitmq-diagnostics -q listeners
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
```

Trên Windows PowerShell, biến môi trường đặt bằng `$env:PG_PASSWORD = '...'` và `$env:RABBITMQ_PASSWORD = '...'` trong session hiện hành. Tránh ghi passwords vào command history hoặc file chia sẻ; có thể dùng secret provider của môi trường phát triển.

### Tạo hai database (một lần ở lab)

```bash
docker compose exec -T postgres \
  psql -U lab -d postgres -c 'CREATE DATABASE ordersdb;'

docker compose exec -T postgres \
  psql -U lab -d postgres -c 'CREATE DATABASE inventorydb;'
```

Hai lệnh `CREATE DATABASE` **không idempotent** nếu DB đã tồn tại; lần chạy tiếp theo không cần tạo nữa. Dùng Postgres ACL tách users/databases trong hệ thống thực.

## 9. Schema ordersdb: orders, inbox và outbox

Ví dụ `sql/orders.sql`:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_request_key TEXT NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL
      CHECK (status IN ('CREATED','RESERVED','REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
      CHECK (status IN ('PENDING','LEASED','PUBLISHED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_lease_idx
    ON outbox_events (lease_until)
    WHERE status = 'LEASED';

CREATE INDEX outbox_order_idx
    ON outbox_events (aggregate_id, created_at);
```

**Ý nghĩa bảng:**

- `orders.client_request_key` unique chống hai HTTP retries tạo hai orders.
- `inbox_events` dùng cho consumer cập nhật kết quả `StockReserved`/`StockRejected`.
- `outbox_events.id` là **eventId** được giữ nguyên khi retry.
- `LEASED` có lease expiry cho worker chết giữa chừng.
- `PUBLISHED` không được tự động purge theo tuổi mà chưa có retention/outbox reconciliation policy.
- Outbox có thể thêm payload schema hash, trace/correlation và version khi production yêu cầu.

## 10. Schema inventorydb: stock, reservations, inbox và outbox

Ví dụ `sql/inventory.sql`:

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    order_id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    result TEXT NOT NULL CHECK (result IN ('RESERVED','REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
      CHECK (status IN ('PENDING','LEASED','PUBLISHED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_lease_idx
    ON outbox_events (lease_until)
    WHERE status = 'LEASED';

INSERT INTO stock (sku, available)
VALUES ('BOOK-1', 10), ('BOOK-2', 0);
```

`stock.available >= 0` là invariant do database kiểm tra. `reservations.order_id` unique là phòng tuyến thứ hai: một order không được reserve stock hai lần ngay cả khi upstream phát duplicate có event ID khác.

### Áp schema

```bash
# Chạy khi ở thư mục project thực hành.
docker compose exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U lab -d ordersdb < sql/orders.sql

docker compose exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U lab -d inventorydb < sql/inventory.sql

# Read-only checks:
docker compose exec -T postgres \
  psql -U lab -d inventorydb -c 'TABLE stock;'
```

Lệnh `CREATE TABLE` ở mẫu chạy một lần; production nên dùng Flyway/Liquibase, migration có version, preflight và rollback/forward-fix strategy. Khi chạy lại, migration không được âm thầm xóa bảng để “cho sạch”.

## 11. Topology RabbitMQ cho hai chiều messaging

| Resource | Kiểu | Nhiệm vụ |
| --- | --- | --- |
| `orders` | Virtual host | Cô lập lab topology và identities |
| `orders.events` | Topic exchange, durable | Phát `OrderCreated` |
| `inventory.order-created.q` | Durable classic queue (lab) | Nhận order events |
| Binding `orders.created` | Topic binding | Route từ `orders.events` tới inventory queue |
| `inventory.events` | Topic exchange, durable | Phát `StockReserved` hoặc `StockRejected` |
| `orders.inventory-result.q` | Durable classic queue (lab) | Order nhận stock results |
| Binding `inventory.*` | Topic binding | Hai routing keys `inventory.reserved`/`inventory.rejected` |
| `errors.dlx` | Direct exchange, durable | Nhận rejected delivery khi có DLX config |
| `inventory.order-created.dlq` | Durable queue | Giữ messages inventory lỗi |
| `orders.inventory-result.dlq` | Durable queue | Giữ result events lỗi |

**Quyết định lab:** sử dụng durable **classic queue** trên một broker để giữ thao tác khởi động đơn giản. Khi chuyển sang staging cluster ba nodes, cân nhắc **quorum queues** với placement, majority, policies và dead-letter strategy được kiểm thử. Không coi durable classic single-node là HA.

### Quy tắc topology

- Tạo trước khi bắt đầu dispatch/consume.
- Một provisioner sở hữu declaration; tránh cả hai ứng dụng liên tục auto-declare với arguments mâu thuẫn.
- Không đổi `x-queue-type` trên queue có data bằng cách declare lại.
- DLX/DLQ phải có queue và bindings thật; chỉ đặt `x-dead-letter-exchange` chưa đủ.
- Không publish test messages vào exchange production để “kiểm tra nhanh”.

## 12. Bootstrap topology bằng Java client (chạy một lần)

Có thể dùng một Java class nhỏ với thư viện `com.rabbitmq:amqp-client`, chạy trong project lab với quyền `configure`:

```java
package lab.topology;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.HashMap;
import java.util.Map;

public final class TopologyBootstrap {
    public static void main(String[] args) throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost("localhost");
        cf.setPort(5672);
        cf.setVirtualHost("orders");
        cf.setUsername(required("RABBITMQ_USER"));
        cf.setPassword(required("RABBITMQ_PASSWORD"));

        try (Connection conn = cf.newConnection("lab-topology");
             Channel ch = conn.createChannel()) {

            ch.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            ch.exchangeDeclare(
                    "inventory.events", BuiltinExchangeType.TOPIC, true);
            ch.exchangeDeclare(
                    "errors.dlx", BuiltinExchangeType.DIRECT, true);

            Map<String, Object> invArgs = new HashMap<>();
            invArgs.put("x-queue-type", "classic");
            invArgs.put("x-dead-letter-exchange", "errors.dlx");
            invArgs.put(
                    "x-dead-letter-routing-key", "inventory.failed");

            ch.queueDeclare(
                    "inventory.order-created.q",
                    true, false, false, invArgs);
            ch.queueBind(
                    "inventory.order-created.q",
                    "orders.events",
                    "orders.created");

            Map<String, Object> orderArgs = new HashMap<>();
            orderArgs.put("x-queue-type", "classic");
            orderArgs.put("x-dead-letter-exchange", "errors.dlx");
            orderArgs.put(
                    "x-dead-letter-routing-key", "orders.failed");

            ch.queueDeclare(
                    "orders.inventory-result.q",
                    true, false, false, orderArgs);
            ch.queueBind(
                    "orders.inventory-result.q",
                    "inventory.events",
                    "inventory.*");

            ch.queueDeclare(
                    "inventory.order-created.dlq",
                    true, false, false, Map.of("x-queue-type", "classic"));
            ch.queueDeclare(
                    "orders.inventory-result.dlq",
                    true, false, false, Map.of("x-queue-type", "classic"));
            ch.queueBind(
                    "inventory.order-created.dlq",
                    "errors.dlx", "inventory.failed");
            ch.queueBind(
                    "orders.inventory-result.dlq",
                    "errors.dlx", "orders.failed");
        }

        System.out.println("Topology bootstrap complete");
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    private TopologyBootstrap() {}
}
```

**Giới hạn:** Ví dụ dùng AMQP plaintext chỉ trên `localhost` lab. Production dùng AMQPS/TLS, host verification, secret manager, configure/write/read permissions được tách, audit và CI-managed topology. Lệnh bootstrap **không xóa** queues cũ; nếu queue đã có nhưng declaration arguments khác, RabbitMQ có thể trả `PRECONDITION_FAILED`. Không purge/delete queue để làm lệnh chạy qua.

### Tách quyền production

- Topology provisioner: `configure` trên resources chính xác, có review.
- Orders publisher: `write` trên `orders.events`.
- Inventory consumer: `read` trên `inventory.order-created.q`.
- Inventory publisher: `write` trên `inventory.events`.
- Orders result consumer: `read` trên `orders.inventory-result.q`.
- Không dùng `administrator` hoặc `guest` cho mọi services trong production.

## 13. Thư viện và Spring Boot configuration

Với **Spring Boot 3.x** và JDK 17+, các dependency cần có ở **hai** service modules:

```xml
<!-- Trích đoạn pom.xml: versions lấy từ Spring Boot BOM/parent. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Order service cần thêm `spring-boot-starter-web` để nhận REST request. Kiểm tra compatibility matrix của Boot/Spring AMQP/RabbitMQ Java client và Java runtime; Spring Boot 4.x có khác biệt về starters và packaging, không copy dependency list vô điều kiện.

### Order service `application.yml`

```yaml
server:
  port: 8081
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ordersdb
    username: lab
    password: ${PG_PASSWORD}
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders
    username: lab
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
  main:
    banner-mode: "off"
app:
  outbox:
    exchange: orders.events
    poll-delay-ms: 500
```

### Inventory service `application.yml`

```yaml
server:
  port: 8082
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/inventorydb
    username: lab
    password: ${PG_PASSWORD}
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders
    username: lab
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
app:
  outbox:
    exchange: inventory.events
    poll-delay-ms: 500
```

`spring.rabbitmq.dynamic=false` giữ ứng dụng không tự tạo `AmqpAdmin` qua auto-configuration; consumer vẫn cần queue đã tồn tại để subscribe. Cần kiểm tra property trên dòng Boot đang dùng. `ackMode=MANUAL` ở code sẽ ghi đè listener default cho lab này.

**Bảo mật:** Credentials plaintext trong Compose demo chỉ phục vụ loopback; trong production dùng `ssl.enabled=true`, trust CA/hostname verification, identities least privilege, secrets injection, network policy và TLS trên cả DB và RabbitMQ.

## 14. Lắp ghép event DTO dùng ở cả hai dịch vụ

Tệp `lab/common/OrderEvent.java` (copy vào hai projects hoặc dùng shared schema module):

```java
package lab.common;

import java.util.UUID;

public record OrderEvent(
        UUID eventId,
        UUID orderId,
        String type,
        String sku,
        int quantity,
        int schemaVersion) {

    public OrderEvent {
        if (eventId == null || orderId == null) {
            throw new IllegalArgumentException("Missing event/order ID");
        }
        if (type == null || type.isBlank()) {
            throw new IllegalArgumentException("Missing event type");
        }
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order content");
        }
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion: " + schemaVersion);
        }
    }
}
```

**Không serialize entity JPA nguyên trạng** vào message. Event schema là hợp đồng giữa services, không phụ thuộc internal Java class/DB schema. Khi nâng version, consumer phải hỗ trợ compatibility hoặc route sang quarantine trước khi retry.

### Những ID không được nhầm

```text
HTTP request key:    web-checkout-12345
Order ID:            9b3e457d-bab3-4f6c-a897-dc1e1833c902
OrderCreated ID:     12c22386-f061-4399-9542-156d07c9a5ae
StockReserved ID:    47ba92b9-a76f-45e7-8926-918733c5a98b
Publish attempt #1: correlation=OrderCreated ID + random suffix
Publish attempt #2: correlation=OrderCreated ID + new random suffix
```

OrderCreated event ID **giữ nguyên qua mọi retry**; StockReserved là **event mới** nên có ID khác. HTTP Idempotency-Key giúp client lặp POST mà không tạo thêm order/outbox.


## 15. Khởi động hai ứng dụng với đúng transaction boundary

Trong `order-service`:

```java
package lab.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(scanBasePackages = "lab")
@EnableScheduling
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

Trong `inventory-service`:

```java
package lab.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(scanBasePackages = "lab")
@EnableScheduling
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

Mỗi service là **một runtime/JAR riêng**, chỉ chứa classes của nó và bản `lab.common` tương ứng. `scanBasePackages="lab"` để Spring tìm thấy `OutboxStore`/`OutboxDispatcher` trong `lab.common`. Không đóng gói cả hai `@SpringBootApplication` vào cùng một artifact mà không có cơ chế tách configuration.

### Cấu hình database transaction

Spring Boot với một `DataSource` JDBC thông thường tạo `PlatformTransactionManager` phù hợp. Code trong bài dùng `@Transactional` ở **public method của service Spring bean** và gọi từ **bean khác** để transaction proxy có hiệu lực.

**Lỗi cần tránh:** gọi `this.persistAndPublish()` từ cùng class và tưởng `@Transactional` được kích hoạt qua Spring proxy; hoặc gọi RabbitMQ publish **bên trong DB transaction** rồi mong PostgreSQL và RabbitMQ rollback cùng nhau.

## 16. Mã dùng chung: outbox record và repository

Class `lab/common/OutboxStore.java` được copy vào hai service. SQL chạy trên **database riêng của service** (ordersdb hoặc inventorydb).

```java
package lab.common;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class OutboxStore {
    private final JdbcTemplate jdbc;

    public OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record ClaimedEvent(
            UUID eventId, String routingKey, String jsonBody) {}

    @Transactional
    public List<ClaimedEvent> claimBatch(String worker, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("invalid batch limit");
        }

        // Claim is atomic inside one short local DB transaction.
        // PostgreSQL SKIP LOCKED prevents two workers claiming
        // the same row at the same instant.
        String sql = """
            WITH picked AS (
              SELECT id
              FROM outbox_events
              WHERE (status = 'PENDING'
                     AND next_attempt_at <= now())
                 OR (status = 'LEASED'
                     AND lease_until < now())
              ORDER BY created_at, id
              LIMIT ?
              FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events AS e
            SET status = 'LEASED',
                lease_owner = ?,
                lease_until = now() + interval '90 seconds',
                attempts = attempts + 1,
                updated_at = now()
            FROM picked
            WHERE e.id = picked.id
            RETURNING e.id, e.routing_key,
                      e.payload::text AS json_body
            """;

        return jdbc.query(
            sql,
            (rs, rowNum) -> new ClaimedEvent(
                    rs.getObject("id", UUID.class),
                    rs.getString("routing_key"),
                    rs.getString("json_body")),
            limit,
            worker
        );
    }

    public void markPublished(UUID eventId, String worker) {
        int updated = jdbc.update("""
            UPDATE outbox_events
            SET status = 'PUBLISHED',
                lease_owner = NULL,
                lease_until = NULL,
                published_at = now(),
                last_error_code = NULL,
                updated_at = now()
            WHERE id = ? AND status = 'LEASED'
              AND lease_owner = ?
            """, eventId, worker);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Outbox lease no longer owned: " + eventId);
        }
    }

    public void releaseForRetry(
            UUID eventId, String worker, String reason) {

        // Demo: fixed 15s delay; production should use
        // bounded exponential backoff + jitter + alert thresholds.
        jdbc.update("""
            UPDATE outbox_events
            SET status = 'PENDING',
                lease_owner = NULL,
                lease_until = NULL,
                next_attempt_at = now() + interval '15 seconds',
                last_error_code = ?,
                updated_at = now()
            WHERE id = ? AND status = 'LEASED'
              AND lease_owner = ?
            """, reason, eventId, worker);
    }
}
```

### Phân tích tính đồng thời

- `FOR UPDATE SKIP LOCKED` cho nhiều workers claim **khác rows** thay vì tranh chấp một row.
- Transaction claim **commit trước khi gọi RabbitMQ**; không khóa DB suốt thời gian chờ confirms.
- Một worker bị kill sau claim sẽ để lại `LEASED`; row được claim lại sau 90 giây.
- Nếu broker đã nhận event nhưng worker chết trước `markPublished`, event sẽ được gửi lại **với cùng eventId**.
- `lease_owner` giúp một worker cũ không tự mark thành công khi ownership đã chuyển sang worker khác.
- Claim batch nhỏ vì dispatch bên dưới chờ confirm đồng bộ. Nếu chọn batch 100 với lease 90 giây, các rows cuối có thể hết lease **trước khi được publish**.
- Trong lab đặt batch size **3**, confirm wait **8 giây**, lease **90 giây**; production cần sizing lease theo tail latency, network stalls, rollback và worker throughput.
- `PUBLISHED` nên được giữ theo retention có kiểm toán; không tự xóa khi chỉ vừa confirm.

### Một giới hạn quan trọng của SKIP LOCKED

`SKIP LOCKED` giúp nhiều workers tránh đợi row lock, **không tạo đúng-một-lần publish**. Lease hết hạn đúng lúc worker cũ vẫn publish có thể tạo duplicate physical messages. Consumer inbox/idempotency là cơ chế xử lý tình huống này.

## 17. Dispatcher dùng RabbitTemplate, correlated confirm và mandatory return

Class `lab/common/OutboxDispatcher.java`:

```java
package lab.common;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxDispatcher {
    private final RabbitTemplate rabbit;
    private final OutboxStore store;
    private final String exchange;
    private final String worker = "outbox-" + UUID.randomUUID();

    public OutboxDispatcher(
            RabbitTemplate rabbit,
            OutboxStore store,
            @Value("${app.outbox.exchange}") String exchange) {
        this.rabbit = rabbit;
        this.store = store;
        this.exchange = exchange;
    }

    @Scheduled(
        fixedDelayString = "${app.outbox.poll-delay-ms:500}")
    public void poll() {
        // Small batch so work completes well inside the 90s lease.
        for (OutboxStore.ClaimedEvent event
                : store.claimBatch(worker, 3)) {
            publishOne(event);
        }
    }

    private void publishOne(OutboxStore.ClaimedEvent event) {
        // Stable logical messageId = outbox ID.
        // Each publication attempt has its own correlation ID.
        String attempt = event.eventId()
                + ":" + UUID.randomUUID();

        CorrelationData correlation = new CorrelationData(attempt);

        Message message = MessageBuilder.withBody(
                    event.jsonBody().getBytes(StandardCharsets.UTF_8))
                .setMessageId(event.eventId().toString())
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        try {
            rabbit.send(
                exchange, event.routingKey(),
                message, correlation
            );

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(8, TimeUnit.SECONDS);

            // mandatory=true and publisher-returns=true are required
            // for a returned unroutable message to be observed here.
            if (correlation.getReturned() != null) {
                store.releaseForRetry(
                    event.eventId(), worker, "UNROUTABLE");
                return;
            }
            if (!confirm.isAck()) {
                store.releaseForRetry(
                    event.eventId(), worker, "PUBLISH_NACK");
                return;
            }

            store.markPublished(event.eventId(), worker);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            store.releaseForRetry(
                event.eventId(), worker, "INTERRUPTED");

        } catch (Exception failure) {
            // May be timeout, disconnect, DB failure while updating
            // status, or another unknown result. Log only safe codes.
            store.releaseForRetry(
                event.eventId(), worker, "IN_DOUBT");
        }
    }
}
```

### Phần thực sự tạo ra tính đúng đắn

- `send(...)` **không tự đồng nghĩa message đã được broker confirm**.
- `getFuture().get(...)` đợi correlated publish confirm ACK/NACK.
- `getReturned()` kiểm tra mandatory-return khi exchange không route message tới queue nào.
- Chỉ `ACK && not returned` mới đưa outbox row thành `PUBLISHED`.
- Timeout, connection loss, DB update failure đều là trường hợp có thể **IN_DOUBT**, nên vẫn giữ event và retry cùng `eventId`.
- Message `deliveryMode=PERSISTENT` có ích với durable queue; nó **không thay thế** broker-level HA hoặc confirms.
- `poll()` không thực hiện DB transaction bao quanh RabbitMQ call, tránh holding row locks trong lúc chờ network.
- Khi RabbitMQ down, job sẽ retry sau 15 giây; với nhiều instances cần bounded exponential backoff + jitter.

### Các giới hạn cố ý của mẫu

1. Không có metrics và distributed tracing trong snippet; bài thực hành cần bổ sung.
2. `releaseForRetry` khi DB unavailable có thể thất bại; **lease expiry** vẫn là safety net nhưng cần alert.
3. Timeout sau broker accept có thể tạo physical duplicate; inbox bắt buộc.
4. Không chạy 1000 threads đồng thời gọi cùng RabbitMQ Channel. Spring `RabbitTemplate`/connection factory quản lý channels; người học cần benchmark concurrency, confirms latency và cache.
5. `UNROUTABLE` thường là topology error; production nên alert/separate permanent misconfiguration, không retry nóng mãi.
6. Mẫu fixed-delay không giải quyết ordering strict giữa các aggregates; khi cần ordering per order, thiết kế partition/sequence hoặc single-writer theo contract.
7. Không đảm bảo close/cleanup nếu process bị `SIGKILL`; lease là recovery mechanism.

### Một lưu ý về race khi nhận return

Trong Spring AMQP bản hỗ trợ correlated returns, returned message được gắn vào `CorrelationData` trước khi confirm hoàn tất theo cơ chế framework. Điều kiện này phải được **kiểm thử bằng test unroutable** sau mỗi lần nâng Spring/RabbitMQ Java client; không giả định mọi kết hợp versions có cùng API/behavior.

## 18. Tại sao không đánh dấu PUBLISHED trước confirm?

Giả sử:

```text
T0  outbox.status = LEASED
T1  publisher sends to socket
T2  application prematurely sets status = PUBLISHED
T3  TCP connection drops before broker accepts publish

Result: event may be permanently lost from delivery flow.
```

Ngược lại, nếu đánh dấu sau confirm:

```text
T0  outbox.status = LEASED
T1  broker accepts and confirms
T2  application crashes before DB markPublished
T3  lease expires; next worker republishes same eventId

Result: duplicate delivery is possible, but inbox can dedup.
```

Chọn **at-least-once + idempotency**, không chọn "at-most-once do mất publish".

## 19. Orders API: cùng Idempotency-Key chỉ tạo một order

Code `lab/orders/OrderService.java`:

```java
package lab.orders;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.UUID;
import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public record OrderView(
            UUID orderId, String sku, int quantity, String status) {}

    @Transactional
    public OrderView create(
            String requestKey, String sku, int quantity) {

        if (requestKey == null || requestKey.isBlank()
                || requestKey.length() > 120) {
            throw new IllegalArgumentException(
                "Invalid Idempotency-Key");
        }
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid SKU or quantity");
        }

        UUID newOrderId = UUID.randomUUID();

        List<UUID> createdIds = jdbc.query("""
            INSERT INTO orders
                (id, client_request_key, sku, quantity, status)
            VALUES (?, ?, ?, ?, 'CREATED')
            ON CONFLICT (client_request_key) DO NOTHING
            RETURNING id
            """,
            (rs, n) -> rs.getObject(1, UUID.class),
            newOrderId, requestKey, sku, quantity
        );

        if (createdIds.isEmpty()) {
            OrderView existing = getByRequestKey(requestKey);
            if (!existing.sku().equals(sku)
                    || existing.quantity() != quantity) {
                throw new IllegalArgumentException(
                    "Idempotency-Key reused with different payload");
            }
            return existing;
        }

        UUID orderId = createdIds.get(0);
        OrderEvent event = new OrderEvent(
            UUID.randomUUID(),
            orderId,
            "OrderCreated",
            sku, quantity, 1
        );

        jdbc.update("""
            INSERT INTO outbox_events
              (id, aggregate_id, event_type, routing_key, payload)
            VALUES (?, ?, ?, ?, ?::jsonb)
            """,
            event.eventId(), event.orderId(), event.type(),
            "orders.created", toJson(event)
        );

        // order + outbox commit together when method returns.
        return new OrderView(orderId, sku, quantity, "CREATED");
    }

    @Transactional(readOnly = true)
    public OrderView get(UUID orderId) {
        return jdbc.queryForObject("""
            SELECT id, sku, quantity, status
            FROM orders WHERE id = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")),
            orderId
        );
    }

    private OrderView getByRequestKey(String key) {
        return jdbc.queryForObject("""
            SELECT id, sku, quantity, status
            FROM orders WHERE client_request_key = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")),
            key
        );
    }

    private String toJson(OrderEvent event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            // Runtime exception rolls back both rows.
            throw new IllegalStateException(
                "Cannot serialize event", ex);
        }
    }
}
```

### Tại sao transaction này cần UNIQUE constraint?

Nếu hai HTTP requests có **cùng key** đến đồng thời:

- PostgreSQL unique constraint/`ON CONFLICT` giúp chỉ một insert tạo order.
- Request còn lại đọc lại cùng ID/trạng thái.
- Nếu cùng key nhưng payload khác, trả lỗi conflict thay vì tạo đơn khác im lặng.
- Không cần khóa toàn bảng hay dựa vào Java `synchronized`, vốn không đủ khi scale nhiều pods.

Điều quan trọng là `OrderCreated` outbox được thêm **trong cùng DB transaction** chỉ với lần insert thành công; request retry không sinh thêm event.

## 20. Controller trả 202 Accepted, không hứa đã giữ hàng

Code `lab/orders/OrderController.java`:

```java
package lab.orders;

import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    public record CreateOrder(String sku, int quantity) {}

    @PostMapping
    public ResponseEntity<OrderService.OrderView> create(
            @RequestHeader("Idempotency-Key") String requestKey,
            @RequestBody CreateOrder request) {

        OrderService.OrderView view = orders.create(
            requestKey, request.sku(), request.quantity());

        return ResponseEntity.status(HttpStatus.ACCEPTED).body(view);
    }

    @GetMapping("/{id}")
    public OrderService.OrderView get(@PathVariable UUID id) {
        return orders.get(id);
    }
}
```

**Production API refinements:** chuyển `IllegalArgumentException` vì key-payload mismatch thành HTTP `409 Conflict`, validation errors thành `400`, unknown order thành `404` bằng `@ControllerAdvice`. Với mẫu tối thiểu, exception có thể bị Boot trả `500`; phần bài tập cần bổ sung error handling và correlation trace.

### HTTP Idempotency-Key khác eventId

Một web client bị timeout có thể gửi lại POST cùng key, server trả cùng order ID dù response trước đã mất. Nếu client tự thay key, hệ thống **không thể biết chắc** đó là cùng ý định mua hàng; đây là contract API cần ghi rõ trong tài liệu consumer.

## 21. Inventory transaction: inbox + stock + reservation + result outbox

Đây là **điểm quan trọng nhất** của bài thực hành. Một transaction tại `inventorydb` thực hiện tất cả:

1. Ghi `inbox_events` với `consumer_name + eventId` unique.
2. Giảm stock bằng **conditional UPDATE** khi số lượng đủ.
3. Tạo reservation result `RESERVED` hoặc `REJECTED`.
4. Ghi outbox result event cùng transaction.
5. Commit; **sau đó** listener mới ACK broker.

Code `lab/inventory/InventoryService.java`:

```java
package lab.inventory;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public InventoryService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public void onOrderCreated(OrderEvent event) {
        if (!"OrderCreated".equals(event.type())) {
            throw new IllegalArgumentException(
                "Unsupported event: " + event.type());
        }

        int inboxNew = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES ('inventory-created', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId()
        );

        if (inboxNew == 0) {
            // Same logical event delivered again.
            // Its previous DB business effect was already committed.
            return;
        }

        // Conditional UPDATE is atomic; concurrent orders cannot
        // reduce available below zero.
        int stockRows = jdbc.update("""
            UPDATE stock
            SET available = available - ?
            WHERE sku = ? AND available >= ?
            """,
            event.quantity(), event.sku(), event.quantity()
        );

        boolean reserved = stockRows == 1;
        String result = reserved ? "RESERVED" : "REJECTED";
        String type = reserved ? "StockReserved" : "StockRejected";
        String routingKey = reserved
                ? "inventory.reserved" : "inventory.rejected";

        // Unique order_id stops two reservations for one order.
        jdbc.update("""
            INSERT INTO reservations
                (order_id, event_id, sku, quantity, result)
            VALUES (?, ?, ?, ?, ?)
            """,
            event.orderId(),
            event.eventId(),
            event.sku(),
            event.quantity(),
            result
        );

        OrderEvent reply = new OrderEvent(
            UUID.randomUUID(),
            event.orderId(),
            type,
            event.sku(),
            event.quantity(),
            1
        );

        jdbc.update("""
            INSERT INTO outbox_events
                (id, aggregate_id, event_type, routing_key, payload)
            VALUES (?, ?, ?, ?, ?::jsonb)
            """,
            reply.eventId(),
            reply.orderId(),
            reply.type(),
            routingKey,
            toJson(reply)
        );
    }

    private String toJson(OrderEvent event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize inventory result", ex);
        }
    }
}
```

### Vì sao tránh lỗi oversell?

Giả sử stock `BOOK-1=1`, hai đơn mỗi đơn lấy 1 đến cùng lúc:

```sql
UPDATE stock
SET available = available - 1
WHERE sku = 'BOOK-1' AND available >= 1;
```

Trong PostgreSQL, UPDATE giữ row lock và điều kiện được đánh giá theo concurrency semantics thích hợp. Chỉ một transaction thành công giảm 1; transaction sau thấy `available=0` và cập nhật 0 rows → `StockRejected`. Không dùng read-then-write kiểu:

```java
int old = readAvailable(sku);
if (old >= quantity) {
    writeAvailable(sku, old - quantity);
}
```

Hai consumers có thể cùng thấy stock cũ rồi ghi đè gây oversell/lost update.

### Vì sao inbox phải ở cùng transaction?

Nếu inserter inbox commit trước và stock transaction sau đó fail, message sẽ bị đánh dấu processed nhưng stock chưa được xử lý; delivery lặp sẽ bị bỏ. Ở đây marker + stock + reservation + outbox **rollback hoặc commit cùng nhau**.

### Hết hàng không phải exception kỹ thuật

`StockRejected` là **business outcome** do `available < quantity`, không phải lỗi retry vô hạn. Consumer commit rejection + result outbox và ACK message. Nếu database bị timeout/mất kết nối thì đó mới là lỗi hạ tầng: rollback transaction rồi xử lý retry/DLQ phù hợp.

## 22. Consumer inventory: manual ACK sau khi transaction kết thúc

Code `lab/inventory/InventoryListener.java`:

```java
package lab.inventory;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import lab.common.OrderEvent;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {
    private final InventoryService inventory;
    private final ObjectMapper mapper;

    public InventoryListener(
            InventoryService inventory, ObjectMapper mapper) {
        this.inventory = inventory;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "inventory.order-created.q",
        ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), OrderEvent.class);
        } catch (Exception invalidPayload) {
            // Only works as intended if DLX/DLQ topology is verified.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // A distinct Spring bean; @Transactional commits/rolls
            // back before returning to this listener method.
            inventory.onOrderCreated(event);
        } catch (Exception technicalFailure) {
            // Demo: no immediate requeue loop.
            // Message goes to lab DLQ when DLX is correctly configured.
            channel.basicNack(tag, false, false);
            return;
        }

        // Business commit is complete, including inbox marker.
        channel.basicAck(tag, false);
    }
}
```

**Quan trọng:** `basicNack(tag,false,false)` **không tự tạo retry queue hoặc đảm bảo durable DLQ copy**. Trong lab, có DLX và DLQ đã provision; production cần đánh giá dead-lettering strategy theo queue type/version, retry controller, alert và data retention. Khi DB outage kéo dài, mọi message có thể bị đưa sang DLQ thay vì hồi phục ngay; đây là **lựa chọn mẫu để tránh hot requeue**, không phải chiến lược hoàn chỉnh.

### Crash sau commit trước ACK

```mermaid
sequenceDiagram
    participant R as RabbitMQ queue
    participant L as Inventory listener
    participant D as inventorydb
    R->>L: OrderCreated(eventId E)
    L->>D: inbox E + stock change + result outbox
    D-->>L: COMMIT success
    Note over L: Process crashes before basicAck
    R->>L: Redelivery E after connection closes
    L->>D: INSERT inbox E ON CONFLICT DO NOTHING
    D-->>L: Already present, no stock update
    L-->>R: basicAck
```

Khi re-deliver, không có reservation/outbox mới vì đã có inbox record. Đây là tính đúng đắn **nghiệp vụ lũy đẳng**: nhiều lần delivery, một lần hiệu ứng ở DB.

## 23. Orders nhận StockReserved/StockRejected và cập nhật trạng thái

Class `lab/orders/OrderResultService.java`:

```java
package lab.orders;

import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderResultService {
    private final JdbcTemplate jdbc;

    public OrderResultService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void onInventoryResult(OrderEvent event) {
        String target;
        if ("StockReserved".equals(event.type())) {
            target = "RESERVED";
        } else if ("StockRejected".equals(event.type())) {
            target = "REJECTED";
        } else {
            throw new IllegalArgumentException(
                    "Unexpected result type: " + event.type());
        }

        int firstTime = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES ('orders-inventory-result', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId()
        );

        if (firstTime == 0) {
            // Redelivery of the same result event.
            return;
        }

        int affected = jdbc.update("""
            UPDATE orders
            SET status = ?, updated_at = now()
            WHERE id = ? AND status = 'CREATED'
            """,
            target, event.orderId()
        );

        if (affected != 1) {
            // Unknown order or conflicting terminal transition:
            // rollback inbox marker and investigate via DLQ.
            throw new IllegalStateException(
                "Order missing or already terminal: " + event.orderId());
        }
    }
}
```

### Tại sao không cho trạng thái terminal bị ghi đè?

Nếu một lỗi tích hợp tạo cả `StockReserved` và `StockRejected` cho cùng order, việc dùng `UPDATE orders SET status=? WHERE id=?` sẽ cho trạng thái cuối cùng tùy message nào đến sau, không có cơ chế kiểm soát nghiệp vụ. Điều kiện `status='CREATED'` chặn ghi đè và đưa inconsistency ra luồng điều tra.

Đây là một **FSM tối giản**; workflow production có thể có các trạng thái bổ sung (paid, packed, cancelled) và cần saga compensation được thiết kế rõ.

## 24. Orders result consumer cũng dùng inbox và ACK sau commit

Code `lab/orders/OrderResultListener.java`:

```java
package lab.orders;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import lab.common.OrderEvent;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderResultListener {
    private final OrderResultService service;
    private final ObjectMapper mapper;

    public OrderResultListener(
            OrderResultService service, ObjectMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "orders.inventory-result.q",
        ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), OrderEvent.class);
        } catch (Exception invalidPayload) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Runs in a separate Spring bean transaction.
            service.onInventoryResult(event);
        } catch (Exception failure) {
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

### Inbox của hai service khác nhau

- `inventorydb.inbox_events` đánh dấu consumer `inventory-created` đã xử lý `OrderCreated`.
- `ordersdb.inbox_events` đánh dấu consumer `orders-inventory-result` đã xử lý `StockReserved`/`StockRejected`.
- Cùng một `eventId` có thể được nhiều consumer groups xử lý độc lập nếu fanout routing; khóa inbox cần cả `consumer_name` và `event_id`.
- Trong mô hình này, mỗi event type chỉ có một consumer group đại diện; không nhầm inbox toàn cluster với một bảng shared Redis không giao dịch cùng business DB.

## 25. Cấu hình JSON serializer và Spring message content type

Dispatcher gửi JSON UTF-8 và đặt `contentType=application/json`; listener sử dụng Jackson `ObjectMapper` trực tiếp trên body. Điều này tránh phụ thuộc Java serialization.

Có thể bổ sung:

- Schema registry/JSON Schema và CI compatibility rules.
- Event type whitelist (không deserializing vào arbitrary class từ `__TypeId__` headers).
- `schemaVersion`, event timestamp, correlation/causation IDs.
- Payload size limits, content type validation, PII redaction.
- Signature/integrity nếu trust boundary yêu cầu.
- Retry/quarantine khi schema không được hỗ trợ.

**Quan trọng về dependency:** Hai projects phải có Jackson JSON databind trên classpath (Spring Boot web starter thường mang theo Jackson cho order-service; inventory-service non-web phải xác minh hoặc khai báo `com.fasterxml.jackson.core:jackson-databind` theo BOM). Code JSON record cũng cần Java Time module nếu sau này thêm các trường kiểu timestamp.

## 26. Đặt các transaction boundaries cạnh nhau

| Bước | DB transaction | RabbitMQ side effect | Điều gì xảy ra khi crash? |
| --- | --- | --- | --- |
| POST create | Orders insert + outbox insert | Chưa publish | Local tx rollback cả hai hoặc commit cả hai |
| Claim outbox | Orders DB update trạng thái `LEASED` | Chưa publish | Lease timeout để worker khác claim |
| Publish | **Không giữ DB transaction** | AMQP publish + confirm | Timeout/in-doubt → retry cùng event ID |
| Mark PUBLISHED | Orders DB update | Broker có thể đã accept | Nếu DB update fail, sẽ duplicate publish |
| Inventory consume | Inbox + stock + reservation + result outbox | Delivery chưa ACK | DB tx rollback hoặc commit |
| Inventory ACK | Đã COMMIT inventory DB | `basicAck` | ACK mất → redelivery, inbox dedup |
| Publish result | Inventory outbox riêng | Broker confirms | Tương tự producer, có thể retry |
| Orders consume result | Inbox + status update | Delivery chưa ACK | Commit/rollback atomically trong orders DB |
| Orders ACK | Đã COMMIT orders DB | `basicAck` | ACK mất → redelivery, inbox dedup |

**Không có transaction nào bao phủ cả ordersdb và inventorydb.** Độ đúng được đạt qua event-driven state transitions và idempotency, không phải 2PC.

## 27. Luồng end-to-end chi tiết

```mermaid
sequenceDiagram
    participant H as HTTP client
    participant OD as ordersdb
    participant OP as Orders dispatcher
    participant R as RabbitMQ
    participant IC as Inventory listener
    participant ID as inventorydb
    participant IP as Inventory dispatcher
    participant OC as Order result listener
    H->>OD: POST with Idempotency-Key
    OD-->>H: Commit order CREATED + outbox OrderCreated
    OP->>OD: Claim outbox with SKIP LOCKED
    OP->>R: Publish OrderCreated(E1), mandatory
    R-->>OP: Confirm ACK
    OP->>OD: Mark E1 PUBLISHED
    R->>IC: Deliver E1
    IC->>ID: Tx inbox E1 + stock + reservation + outbox E2
    ID-->>IC: COMMIT
    IC-->>R: basicAck E1
    IP->>ID: Claim result E2
    IP->>R: Publish StockReserved/Rejected(E2)
    R-->>IP: Confirm ACK
    IP->>ID: Mark E2 PUBLISHED
    R->>OC: Deliver E2
    OC->>OD: Tx inbox E2 + status RESERVED/REJECTED
    OD-->>OC: COMMIT
    OC-->>R: basicAck E2
    H->>OD: GET /orders/id
    OD-->>H: Current terminal status
```

**Tính bất đồng bộ:** Sau HTTP 202, trạng thái `CREATED` có thể kéo dài nếu RabbitMQ/DB/consumer tạm không sẵn sàng. Application nên có status query/SSE/webhook riêng; tránh HTTP client polling liên tục 10 lần/giây trong production.

## 28. Những trường hợp nhất định tạo duplicate delivery

### A. Broker confirm ACK, dispatcher chết trước khi mark DB

```text
Order outbox E1 = LEASED
Publish E1 -> RabbitMQ accepted and confirmed
Dispatcher SIGKILL before markPublished
Lease expires
Another dispatcher republishes E1 with same messageId
Inventory receives E1 twice
First: inbox insert succeeds, stock/reservation/output commit
Second: inbox conflict -> no stock update; ACK
```

### B. Inventory DB COMMIT, consumer chết trước ACK

```text
Inventory inbox E1 + stock change + outbox E2 commit
Connection closes before ACK
RabbitMQ redelivers E1
Inbox already contains E1
No second stock decrement or E2 outbox
ACK duplicate
```

### C. Inventory result outbox confirm và orders consumer lặp

```text
Inventory publishes result E2, broker accepts
Confirm is lost or dispatcher markPublished fails
Inventory publishes E2 again
Orders consumes twice
First: inbox E2 + status transition commit
Second: inbox E2 conflict -> ACK without second transition
```

### D. HTTP client retry

```text
Client sends POST with Idempotency-Key K
Order DB transaction commits, response lost
Client retries POST with SAME K and SAME payload
Unique request_key finds existing order
No new order/outbox event
```

Các trường hợp A/B/C có duplicate **physical message**, D có duplicate **HTTP attempts**. Tất cả đều cần lớp lũy đẳng đúng chỗ.

## 29. Những trường hợp khiến hệ thống vẫn có thể mất dữ liệu

Outbox/inbox giảm rủi ro nhưng không phải phép màu.

- Database bị mất hoàn toàn mà không có backup/replication phù hợp → outbox và inbox có thể mất.
- TTL/overflow/drop policies loại message trước khi consume mà không có nguồn replay → mất event ở broker.
- Mất quorum/DR không đúng làm mất dữ liệu chưa được commit theo semantics.
- Queue bị purge/delete; definitions export không chứa message bodies.
- Producer mistakenly mark PUBLISHED trước confirm → đánh mất ý định publish.
- Consumer ACK sớm trước DB commit → mất nhiệm vụ nếu crash.
- Outbox cleanup xóa payload/row quá sớm → không thể replay confirmed-but-uncommitted business event.
- Message không route được nhưng return bị bỏ qua → publish marked successful dù không có queue.
- DLX không được cấu hình đúng, `basicNack(requeue=false)` có thể discard message.
- Không idempotent external API (payment/email) trong local transaction → inbox chỉ che duplicate DB, không tự undo external side effects.
- Event ID thay khi retry hoặc schema consumer thay đổi không tương thích → duplicate hoặc poison.
- Credit/backpressure/consumer concurrency không phù hợp khiến backlog/retention vượt SLO.

**Đối soát business event IDs và DR tests** vẫn là yêu cầu production.


## 30. Checklist trước khi chạy end-to-end

Sau khi tạo project và paste các snippets vào paths tương ứng:

- [ ] Java compiler/JDK version đúng với Spring Boot BOM.
- [ ] Hai projects có `postgresql`, Spring JDBC, Spring AMQP và Jackson JSON dependency.
- [ ] Order service có `spring-boot-starter-web`, inventory service không nhất thiết cần HTTP server.
- [ ] Mỗi app chỉ có **một datasource** trỏ tới database mà nó sở hữu.
- [ ] `OrderApplication`/`InventoryApplication` có `@EnableScheduling` và quét `lab.common`.
- [ ] `OutboxStore`/`OutboxDispatcher` nằm trong package được Spring scan.
- [ ] Both app `spring.rabbitmq.dynamic=false`; topology được bootstrap **một lần** bởi provisioner.
- [ ] RabbitMQ `orders` vhost đã tồn tại và topology đúng.
- [ ] Spring Boot config bật correlated publisher confirms, publisher returns và mandatory.
- [ ] Mỗi listener dùng manual ACK, chỉ ACK sau `@Transactional` service trả về.
- [ ] `ordersdb` có `orders`, `inbox_events`, `outbox_events`.
- [ ] `inventorydb` có `stock`, `reservations`, `inbox_events`, `outbox_events`.
- [ ] Chỉ sử dụng synthetic data, localhost bindings và môi trường lab.
- [ ] Không có secret thật trong code, logs hoặc Git.
- [ ] Không có message cũ với queue declaration arguments mâu thuẫn.

### Môi trường và credentials

```bash
# Linux/macOS, hai ứng dụng đọc cùng RabbitMQ lab credential.
export PG_PASSWORD='your-private-lab-db-password'
export RABBITMQ_PASSWORD='your-private-lab-amqp-password'
export RABBITMQ_USER='lab'

docker compose ps

# Chạy TopologyBootstrap trong IDE hoặc Maven exec với runtime
# classpath chứa com.rabbitmq:amqp-client.
# Đừng dán password vào command arguments.
```

Nếu sử dụng Windows PowerShell, đặt `$env:PG_PASSWORD`/`$env:RABBITMQ_PASSWORD`/`$env:RABBITMQ_USER` trong phiên terminal trước khi chạy hai processes; đảm bảo chương trình nhận đúng environment variables.

## 31. Chạy hai Spring Boot applications

Nếu đã tạo hai Maven projects Spring Boot qua IDE/Initializr:

```bash
# Terminal 1
mvn -f order-service/pom.xml spring-boot:run

# Terminal 2
mvn -f inventory-service/pom.xml spring-boot:run
```

Với shell riêng, cần truyền/tiêm secrets vào mỗi process theo môi trường. Không echo resolved secrets ra logs. Với IDE, thiết lập env vars trong run configuration được bảo vệ.

**Order service** lắng nghe HTTP trên `localhost:8081`; `inventory-service` có Rabbit listener và dispatcher, không cần HTTP server nếu project chỉ có Spring core/AMQP/JDBC.

### Kiểm tra khởi động trước request

```bash
# RabbitMQ listeners và queues đã provision:
docker compose exec rabbitmq \
  rabbitmq-diagnostics -q listeners

docker compose exec rabbitmq \
  rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Hai DB đang có đúng schema:
docker compose exec -T postgres \
  psql -U lab -d ordersdb -c '\dt'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c '\dt'
```

Phải thấy hai consumer registrations trên hai queues nếu hai ứng dụng đã start và topology đúng. Nếu `RabbitListener` không đăng ký, kiểm tra vhost, username, queue name, config and permission trước khi phát event.

## 32. Happy path: tạo đơn và giữ hai sách

Ban đầu `inventorydb.stock` có:

| SKU | Available |
| --- | ---: |
| `BOOK-1` | 10 |
| `BOOK-2` | 0 |

### Gửi một yêu cầu

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":2}'
```

Response tức thời có thể là `CREATED`. Sau đó dispatcher và consumers chạy theo lịch, cuối cùng `GET /orders/{id}` phải thấy `RESERVED`.

### Theo dõi qua database

```bash
docker compose exec -T postgres \
  psql -U lab -d ordersdb -c \
  'SELECT id, client_request_key, sku, quantity, status FROM orders;'

docker compose exec -T postgres \
  psql -U lab -d ordersdb -c \
  'SELECT id, event_type, status, attempts, published_at FROM outbox_events;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT sku, available FROM stock ORDER BY sku;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT order_id, event_id, result FROM reservations;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT consumer_name, event_id, processed_at FROM inbox_events;'
```

### Kết quả kỳ vọng

- Một order có `status=RESERVED`.
- Một `ordersdb.outbox_events` chứa `OrderCreated` `PUBLISHED`.
- Một `inventorydb.inbox_events` cho event đó.
- Một `inventorydb.reservations` cho order đó với `RESERVED`.
- `BOOK-1.available` giảm từ **10 xuống 8**, không nhỏ hơn 0.
- Một `inventorydb.outbox_events` result `StockReserved` `PUBLISHED`.
- Một `ordersdb.inbox_events` cho result event.
- RabbitMQ queues main có thể về `ready=0`/`unacked=0` sau khi xử lý xong.

**Chú ý:** `PUBLISHED` ở outbox chỉ là broker-level publish confirmation; chỉ `orders.status=RESERVED` và `inventory.reservations` mới chứng minh nghiệp vụ hoàn thành.

## 33. Request-level idempotency: gọi lại HTTP với cùng key

Gửi **cùng request**, **cùng Idempotency-Key**:

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":2}'
```

### Tiêu chí PASS

| Invariant | Kỳ vọng |
| --- | --- |
| ID của response lần hai | **Giống** lần một |
| `orders` rows cho `client_request_key` | **1** |
| `OrderCreated` outbox rows của order đó | **1** |
| Inventory reservations theo `order_id` | **1** |
| Stock `BOOK-1` | Vẫn **8**, không giảm thêm |
| Order status | `RESERVED` |

Kiểm chứng bằng SQL:

```sql
SELECT count(*) AS orders_for_key
FROM orders
WHERE client_request_key = 'checkout-book-001';

SELECT o.id, count(e.id) AS created_events
FROM orders AS o
LEFT JOIN outbox_events AS e
  ON e.aggregate_id = o.id
 AND e.event_type = 'OrderCreated'
WHERE o.client_request_key = 'checkout-book-001'
GROUP BY o.id;
```

### Gửi cùng key nhưng payload khác

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":3}'
```

Mẫu code ném `IllegalArgumentException`; sau khi bổ sung `@ControllerAdvice`, API nên trả `409 Conflict`. **Không được tự tạo order mới** vì HTTP client dùng lại key với payload mâu thuẫn.

## 34. Out-of-stock là business outcome, không phải retry exception

Gửi order `BOOK-2` đang có available=0:

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-002' \
  -d '{"sku":"BOOK-2","quantity":1}'
```

Kỳ vọng:

- API tiếp nhận `CREATED`, sau đó chuyển `REJECTED`.
- `inventorydb.stock` của `BOOK-2` vẫn **0**.
- Reservation record có `result=REJECTED`.
- Inventory outbox có `StockRejected`.
- Order inbox nhận result và order status được cập nhật `REJECTED`.
- Không có technical error spam; thiếu stock là **điều kiện nghiệp vụ** bình thường.
- Không có reason để purge queue hay retry mãi chỉ vì hết hàng.

**Nâng cao:** nếu SKU không tồn tại, ví dụ hiện tại xử lý giống "không đủ stock". Trong production, cần quyết định `UnknownSku` có phải validation failure khác `OutOfStock` và tương thích schema như thế nào.

## 35. Invariant SQL: không oversell và không tạo hai reservation

Để xem lại:

```sql
-- inventorydb
SELECT sku, available
FROM stock
ORDER BY sku;

SELECT order_id,
       count(*) AS reservations_for_order
FROM reservations
GROUP BY order_id
HAVING count(*) > 1;

SELECT event_id,
       count(*) AS inbox_duplicate_rows
FROM inbox_events
GROUP BY event_id
HAVING count(*) > 1;
```

Hai truy vấn `HAVING count(*) > 1` phải trả **0 rows** vì constraints. Chúng không tự chứng minh chỉ có một **business effect** nếu code gọi external API ngoài DB; đó là lý do cần transaction/idempotency ở chính side effect.

### Kiểm thử concurrent orders

Reset dữ liệu trong **lab disposable** theo phương pháp tạo environment mới, hoặc chọn SKU synthetic khác có available=1. Gửi hai requests khác keys cùng lúc, mỗi request quantity=1.

Kỳ vọng:

- Chỉ một `StockReserved`, một `StockRejected`.
- `stock.available` kết thúc bằng 0.
- Không có số âm hoặc hai reservations `RESERVED` khi tồn ban đầu chỉ có một.
- SQL conditional UPDATE thực thi an toàn trong transaction.

**Không** dùng `UPDATE stock SET available=1` trên production để chuẩn bị test.

## 36. Fault injection 1 — RabbitMQ down sau khi DB orders đã commit

### Mục tiêu

Chứng minh order và outbox vẫn được ghi khi broker không reachable, rồi dispatcher có thể publish sau khi broker trở lại.

### Các bước lab

1. Ghi baseline `ordersdb.outbox_events` và `orders`.
2. Chỉ trong Compose lab, tạm dừng RabbitMQ:

   ```bash
   docker compose stop rabbitmq
   ```

3. Gửi một POST mới với unique Idempotency-Key.
4. Xác minh order `CREATED` và outbox `PENDING/LEASED` còn trên ordersdb.
5. Xác minh application log ghi connection error/confirm timeout nhưng **không mất outbox row**.
6. Khởi động broker lại:

   ```bash
   docker compose start rabbitmq
   ```

7. Đợi listener/queue readiness, dispatcher tự retry.
8. Kiểm tra outbox `PUBLISHED` và order trở thành `RESERVED`/`REJECTED` theo stock.
9. Đối soát event IDs giữa outbox, inbox, reservations và order status.

### PASS khi

- Không có order đã commit mà thiếu outbox row.
- Event cuối cùng được dispatch sau broker recovery (với điều kiện DB và scheduler còn hoạt động).
- Duplicate attempts nếu có không gây stock decrement lặp.
- Không có lệnh xóa queue, PVC/volume hoặc reset cluster.

**Giới hạn:** Compose `stop`/`start` trên một broker chỉ là process availability test; nó không mô phỏng quorum failover của cluster production.

## 37. Fault injection 2 — Crash sau publisher confirm nhưng trước markPublished

Đây là bài kiểm thử trọng tâm của outbox: **broker đã nhận, DB chưa ghi nhận**.

### Hook chỉ được phép trong lab

Chèn một flag debug ngay sau confirm ACK/returns check và **trước** dòng `store.markPublished(...)`:

```java
// LAB-ONLY INJECTION, NEVER KEEP IN PRODUCTION.
if (Boolean.getBoolean("lab.crashAfterConfirm")) {
    Runtime.getRuntime().halt(72);  // abrupt process death
}
store.markPublished(event.eventId(), worker);
```

`Runtime.halt` tắt JVM ngay và không chạy shutdown hooks; đây là **mô phỏng crash có kiểm soát**, tuyệt đối không bật ở process khác lab. Chạy mỗi lần trên **một synthetic event**, không đặt global flag trong môi trường có shared business traffic.

### Các bước

1. Trong lab mới, gửi order có request key mới.
2. Bật hook chỉ ở order-service khi dispatcher gặp event test.
3. Chứng minh RabbitMQ từng nhận event (inventory inbox hoặc broker counters).
4. Order-service chết trước mark `PUBLISHED`; outbox còn `LEASED`.
5. Tắt hook, khởi động order-service lại.
6. Sau lease 90 giây, row sẽ được claim lại/publish cùng `eventId`.
7. Inventory inbox record đã tồn tại → lần hai **không** giảm stock.
8. Query `reservations` và `stock`, ghi actual duplicates trong telemetry.

### PASS khi

- Physical publish attempts của E có thể lớn hơn 1.
- `inventory.inbox_events` cho E chỉ một hàng.
- Một `reservation` cho order, số lượng stock giảm **một lần**.
- Result event outbox chỉ một logical event dù inventory nhận duplicate E.
- Không cần distributed transaction.

## 38. Fault injection 3 — Crash sau inventory DB commit nhưng trước ACK

Cửa sổ này rất phổ biến khi consumer xử lý xong DB rồi process bị kill.

### Hook minh họa

Ở `InventoryListener`, ngay sau `inventory.onOrderCreated(event)` thành công và **trước** `channel.basicAck(tag,false)`:

```java
// LAB ONLY. Trigger on one synthetic eventId, never all messages.
if (Boolean.getBoolean("lab.crashAfterInventoryCommit")) {
    Runtime.getRuntime().halt(73);
}
channel.basicAck(tag, false);
```

### Các bước

1. Dùng order test khác với ID mới, stock còn đủ.
2. Bật hook chỉ trong inventory-service lab.
3. OrderCreated được delivered; inventory transaction commit:
   - Inbox marker E.
   - Stock decrement.
   - Reservation row.
   - Result outbox E2.
4. JVM chết trước ACK. RabbitMQ thấy channel/connection đóng.
5. Khởi động lại consumer không có hook.
6. RabbitMQ redeliver E; `ON CONFLICT DO NOTHING` ở inbox trả 0.
7. Consumer ACK duplicate, không cập nhật stock, không tạo result event mới.
8. Verify stock, reservation, outbox, order final status.

### PASS khi

Trên RabbitMQ có thể ghi nhận redelivery, nhưng business ledger chỉ một processing effect. Nếu tồn kho bị giảm hai lần, **test FAIL**, cần sửa transaction/idempotency chứ không tăng retries hoặc purge queue.

## 39. Fault injection 4 — Lỗi trước transaction COMMIT

Thử tạo một exception **trong** `InventoryService.onOrderCreated` sau conditional stock update nhưng **trước** khi insert outbox result (chỉ trong lab), ví dụ:

```java
// LAB ONLY: insert just before inventory outbox INSERT.
if (Boolean.getBoolean("lab.failInsideInventoryTx")) {
    throw new IllegalStateException("lab rollback simulation");
}
```

### Kỳ vọng

- `@Transactional` rollback cả inbox marker, stock update và reservation.
- RabbitMQ consumer handler nhận exception và NACK `requeue=false` theo mẫu.
- Với DLX/DLQ cấu hình đúng, message được chuyển sang `inventory.order-created.dlq`.
- Sau khi sửa lỗi và tắt hook, message phải được **replay có kiểm soát** cùng `eventId`.
- Lần replay transaction mới commit; stock giảm một lần.
- Không ACK sớm, không dùng `autoAck=true` để “đỡ lỗi”.

**Lưu ý:** Lab chọn DLQ ngay khi technical error. Trong production cần retry tạm thời có delay, giới hạn attempts và DLQ/quarantine có độ tin cậy tương ứng. Không dùng RabbitMQ Management "get messages" ở mode ACK để “đọc thử” nếu không hiểu side effects.

## 40. Fault injection 5 — Thiếu binding và mandatory return

### Mục tiêu

Chứng minh publisher confirm ACK **không tự đảm bảo message vào queue**.

### Các bước

1. Trong vhost lab disposable, tạm bỏ binding giữa `orders.events` và `inventory.order-created.q` qua topology provisioner/UI có approval.
2. Gửi order test với key mới.
3. Dispatcher publish `mandatory=true`.
4. RabbitMQ có thể confirm ACK cho attempt **và** trả về mandatory `basic.return` vì không route.
5. Code phát hiện `correlation.getReturned() != null`, giữ outbox ở trạng thái cần retry.
6. Sửa binding chính xác, xác minh queue type và routing key.
7. Dispatcher retry cùng `eventId`.
8. Inventory xử lý và order chuyển terminal state.

### PASS khi

- Outbox **không** bị mark `PUBLISHED` trong lúc unroutable.
- Log/metric có `UNROUTABLE`, không chứa payload/secret.
- Sau sửa binding, event được route, nhận confirm và business processing hoàn thành.
- Không có purge/delete queues.

**Phạm vi:** Chỉ phá binding lab. Ở production, binding là contract dùng chung và tháo binding có thể gây mất message của services khác.

## 41. Fault injection 6 — API trả kết quả bị mất

Đây là tình huống không cần làm hỏng RabbitMQ:

1. Client gửi `POST /orders` với Idempotency-Key K.
2. Server ghi order và outbox, trả response nhưng network/client không nhận.
3. Client retry **đúng K** với cùng payload.
4. Server tìm existing order và trả cùng order ID/trạng thái.
5. Nếu thử retry với key K2 khác, đây là **một logical request mới** theo API; không thể mong server tự đoán.

### PASS khi

- Cùng key → cùng order ID.
- Không có outbox event mới cho key đã dùng.
- Data owner có quy tắc key TTL/lifecycle phù hợp.
- Key reuse với payload khác bị reject và điều tra.

Trong production, API có thể lưu **hash payload + idempotency key** và response snapshot để trả lại chính xác kết quả cũ trong một cửa sổ xác định. Demo lưu các trường sku/quantity và order status.

## 42. Fault injection 7 — Hết hàng trong hai requests đồng thời

Giả sử stock một SKU synthetic là 1, gửi hai HTTP requests với **hai keys khác nhau**, mỗi yêu cầu 1 đơn vị.

- Cả hai HTTP requests được tiếp nhận và có orders `CREATED`.
- Inventory transaction thứ nhất UPDATE stock thành 0, tạo `StockReserved`.
- Transaction thứ hai không match `available>=1`, tạo `StockRejected`.
- Các result events đưa orders tới trạng thái cuối đúng.
- Stock không âm và không có hai reservations `RESERVED` cho cùng số lượng ban đầu.

### PASS khi

```text
accepted_orders = 2
final_status_reserved = 1
final_status_rejected = 1
stock_available = 0
stock_never_negative = true
duplicate_reservation_for_order = false
```

**Lưu ý:** Concurrent request key uniqueness bảo vệ **một request**, còn conditional stock UPDATE bảo vệ **tài nguyên dùng chung**; không thể thay một cơ chế bằng cơ chế kia.

## 43. Fault injection 8 — Poison event và DLQ

Trong vhost lab, gửi một JSON event với `schemaVersion` không được hỗ trợ hoặc body không parse được tới `orders.events` routing key `orders.created`; dùng test publisher có quyền.

Kỳ vọng:

1. Consumer parse/validation fail trước xử lý.
2. `basicReject(tag,false)` không requeue.
3. Với DLX/DLQ đúng, message được dead-letter đến `inventory.order-created.dlq`.
4. Không có inventory inbox marker, reservation hoặc stock decrement.
5. DLQ có owner và retention; lỗi ghi sanitized logs.
6. Chỉ replay sau khi schema/consumer được sửa hoặc có quyết định xử lý.
7. Không purge main queue vì một poison event.

**Cảnh báo:** Classic queue DLX transfer thường không được bảo đảm at-least-once qua mọi tình huống failure. Nếu yêu cầu bảo vệ ở mức cao, kiểm tra dead-lettering semantics/quorum queue strategy của RabbitMQ version và có durable quarantine/retry/outbox phù hợp.

## 44. Fault injection 9 — Multiple outbox workers cạnh tranh

Chạy **hai instances của cùng một service** trỏ tới cùng local DB và RabbitMQ (chỉ trong lab). Dispatcher ở mỗi instance có `workerId` ngẫu nhiên.

### Kiểm thử

1. Gửi 50 orders với keys khác nhau.
2. Đo tổng events được claim và gửi bởi từng worker.
3. `FOR UPDATE SKIP LOCKED` giúp cùng một row không bị claim **đồng thời** khi cả hai chạy transaction bình thường.
4. Ngắt một worker sau claim.
5. Sau lease expiry, worker còn lại claim row đó.
6. Kiểm tra có thể duplicate physical delivery nhưng inbox idempotency vẫn đúng.
7. Đo claim/query/confirm latencies và backlog drain.

### PASS khi

- Không có outbox row bị kẹt vĩnh viễn ở `LEASED` sau khi lease đã quá hạn.
- Không có reservation/stock side effect duplicate.
- Không có starvation kéo dài do một nhóm rows luôn lỗi.
- Có alert cho outbox oldest pending age và repeated attempts.

### Cẩn thận về lease

Trong production nếu process xử lý chậm hơn lease, hai workers có thể gửi cùng event cùng lúc. Điều đó **không phá idempotency** nếu event ID ổn định, nhưng tăng tải broker và cần tuning lease/batch/concurrency, theo dõi `last_error_code` và attempts.

## 45. Fault injection 10 — Mất node trong quorum cluster

**Bài nâng cao chỉ trên staging**, không trên Compose broker một node.

1. Dựng RabbitMQ cluster ba nodes có failure domains thích hợp.
2. Tạo quorum queue với three members; xác minh bằng `rabbitmq-queues quorum_status`.
3. Test publisher confirms và consumer ACK với một node bị tắt có kiểm soát.
4. Không tắt node tiếp theo khi điều đó làm mất majority.
5. Đo reconnection, leader election, confirm latency và duplicate deliveries.
6. Phục hồi node, đợi replicas catch up.
7. Đối soát outbox/inbox/stock như bài lab.
8. Chạy load/burst test với một node thiếu để đo capacity headroom.

Quorum three members cần **majority hai members** để vận hành bình thường. Client connect thành công tới node khác không bảo đảm một quorum queue đã có majority. Không xóa PVC hoặc reset cluster để “làm sạch” fault test.

## 46. Kết quả kiểm thử mong đợi

| Test | Khi nào PASS | Khi nào FAIL |
| --- | --- | --- |
| HTTP create | Orders + outbox atomic | Có order thiếu outbox |
| HTTP duplicate | Same key → same order ID | Tạo order/outbox thứ hai |
| Payload mismatch | Reuse key khác body bị reject | Ghi đè order cũ |
| Publish confirm | PUBLISHED chỉ khi ACK + no return | Mark published khi chưa confirm |
| Broker down | Pending/lease retry sau recovery | Drop committed event |
| Confirm ACK then crash | Có thể resend, inventory dedup | Stock trừ hai lần |
| Inventory COMMIT then crash | Re-deliver, inbox dedup | Reservation/result event tạo hai lần |
| Rollback inside inventory TX | Không có half-committed inbox/stock/outbox | Marker có nhưng stock chưa cập nhật |
| Insufficient stock | REJECTED business result | Retry vô hạn hoặc stock âm |
| Missing binding | Mandatory return, outbox retry | Đánh dấu success unroutable |
| Poison payload | DLQ/quarantine có evidence | Discard không biết đường |
| Concurrent orders | Không oversell | Stock âm |
| Multiple dispatchers | Lease reclaim, stable event ID | Kẹt LEASED vô hạn |
| Quorum node loss | Majority còn, pipeline phục hồi | Reset/xóa data để chữa |
| Post-recovery | Required events explained | Có logical event ID không rõ outcome |

**Không chỉ xét queue depth về 0.** Một queue trống sau purge/TTL/drop vẫn có thể thiếu business events.

## 47. Đối soát theo event IDs, không chỉ đếm message

Với những records trong `ordersdb`, `inventorydb`:

- Mỗi `orders` row phải có đúng một `OrderCreated` outbox row ban đầu.
- Mỗi `OrderCreated` đã đến inventory và commit có đúng một inbox marker.
- Mỗi inventory processed order có một reservation result.
- Mỗi reservation result có đúng một outbox result event.
- Mỗi result event được order-service xử lý có một inbox marker.
- Mỗi order đã nhận result có status `RESERVED` hoặc `REJECTED`.
- Event có thể đang PENDING/LEASED/IN_DOUBT hoặc ở DLQ; **không coi chưa terminal = đã mất**.
- Không có stock âm hoặc hai reservations cho cùng order.
- Không có outbox `PUBLISHED` trong lúc mandatory return vẫn xảy ra mà chưa được xử lý.

### Query ordersdb

```sql
SELECT o.id, o.client_request_key, o.status,
       count(e.id) AS order_created_events
FROM orders AS o
LEFT JOIN outbox_events AS e
  ON e.aggregate_id = o.id
 AND e.event_type = 'OrderCreated'
GROUP BY o.id, o.client_request_key, o.status
ORDER BY o.id;

SELECT id, aggregate_id, event_type,
       status, attempts, next_attempt_at, published_at,
       last_error_code
FROM outbox_events
WHERE status <> 'PUBLISHED'
ORDER BY created_at;

SELECT consumer_name, count(*) AS processed_result_events
FROM inbox_events
GROUP BY consumer_name;
```

### Query inventorydb

```sql
SELECT sku, available FROM stock ORDER BY sku;

SELECT order_id, event_id, sku, quantity, result
FROM reservations ORDER BY created_at;

SELECT consumer_name, count(*) AS processed_order_events
FROM inbox_events GROUP BY consumer_name;

SELECT id, aggregate_id, event_type, status, attempts
FROM outbox_events ORDER BY created_at;
```

### Vì sao query từ hai DB chưa đủ cho 100% đối soát?

Cần nối theo `order_id`/`event_id` bằng một **read-only reconciliation job** được cấp quyền hoặc export sanitized snapshots, không tạo cross-service runtime writes. Nếu outbox đã được cleanup, phải giữ ledger/audit lâu đủ để làm đối soát. Đừng dùng bảng COUNT đơn giản để chứng minh không mất messages khi producer confirm timeout và các retries vẫn đang diễn ra.

## 48. Observability bắt buộc cho lab

Bảng metric/counter gợi ý, do ứng dụng tự instrument (không phải RabbitMQ exporter mặc định):

| Metric | Nhãn an toàn | Ý nghĩa |
| --- | --- | --- |
| `app_outbox_pending` | service/environment | Số events chưa confirmed |
| `app_outbox_oldest_age_seconds` | service/environment | Tuổi event đang chờ lâu nhất |
| `app_outbox_publish_attempts_total` | service/result | Attempts, duplicate exposure |
| `app_outbox_confirm_total` | service/ACK/NACK/return/timeout | Độ tin cậy publish |
| `app_inbox_duplicates_total` | service/consumer | Số redeliveries đã dedup |
| `app_business_results_total` | service/RESERVED/REJECTED | Kết quả nghiệp vụ |
| `app_inventory_stock_available` | sku bounded | Hàng tồn kho lab |
| `app_message_processing_seconds` | service/operation | p95/p99 processing latency |
| `rabbitmq_queue_messages_ready` | queue/vhost | Backlog broker |
| `rabbitmq_queue_messages_unacked` | queue/vhost | In-flight deliveries |

RabbitMQ exporter thực tế dùng metric names/collection modes tùy plugin/version; các tên `app_*` trong bảng là **đề xuất custom metrics**, không phải metric có sẵn.

### Chống cardinality explosion

Không dùng `eventId`, `orderId`, HTTP idempotency key, full exception message hoặc customer ID làm Prometheus labels. Đưa IDs vào database/traces có sampling/access control phù hợp.

### Các alerts đáng có

- Outbox `oldest pending age` vượt business SLO.
- `PUBLISHED` không tăng trong khi API vẫn nhận orders.
- Mandatory returns/NACK tăng.
- Inbox duplicate rate đột ngột tăng (có thể reconnect/lease issue).
- Consumer count=0 trong lúc queue backlog tăng.
- DLQ không rỗng hoặc oldest DLQ age vượt SLA.
- Inventory processing fail > error budget.
- Queue quorum reduced redundancy/majority lost (staging/production).
- Database connection pool saturation.
- Dung lượng disk thấp khi backlog tăng.

## 49. Bảo mật: không để lab patterns đi thẳng vào production

| Trong bài lab | Production cần bổ sung |
| --- | --- |
| Một tài khoản RabbitMQ `lab` | Phân quyền producer/consumer/provisioner riêng, least privilege |
| Plaintext AMQP trên 127.0.0.1 | AMQPS, CA verification, certificate rotation, network controls |
| PostgreSQL user `lab` có quyền rộng | Per-service DB users/schema ACL, TLS, migrations |
| Env password được set trong shell | Approved secrets manager/injection, audit/redaction |
| Compose single RabbitMQ node | Cluster quorum queues, node placement, DR/RPO |
| Fixed delay 15s | Backoff+jitter và retry budgets/alerts |
| Sync publisher confirm chờ từng event | Async confirms/bounded in-flight, throughput benchmark |
| Một scheduler worker mỗi service | Horizontal scale/lease sizing, fairness/worker metrics |
| Plain JSON schema v1 | Versioned contract/schema validation, compatibility |
| Simple listener catch-all → DLQ | Retry/DLQ strategy theo loại lỗi, at-least-once DLX khi cần |
| Không có authentication HTTP | API authN/authZ, rate limit, tenant isolation |
| Không có trace | Correlation/causation IDs, redaction và audit |
| Không có backup/restore | PostgreSQL/RabbitMQ backup, DR drills, event reconciliation |
| Không có payment external API | Saga compensations, external idempotency, timeout semantics |

**Cảnh báo:** Quorum queue tự nó không tạo exactly-once business delivery; nó cải thiện durability/availability trong một failure model nhất định. Inbox vẫn cần để chịu redelivery và replay.

## 50. Các phiên bản lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách điều tra |
| --- | --- | --- |
| `@RabbitListener` không start | Queue chưa tồn tại hoặc sai vhost | Topology bootstrap, permissions |
| `PRECONDITION_FAILED` | Queue declaration args/type khác | Đối chiếu resource, không purge |
| Outbox luôn `PENDING` | Scheduler chưa bật, app down | `@EnableScheduling`, bean scan |
| Outbox luôn `LEASED` | Worker crash/lease không được reclaim | Lease expiry, claim SQL, DB clock |
| Outbox luôn retry `UNROUTABLE` | Thiếu binding hoặc sai exchange | Mandatory returns, routing key |
| Outbox retry `IN_DOUBT` | RabbitMQ down, TLS/auth, confirm timeout | Broker logs, confirms, network |
| Stock giảm hai lần | Không dùng inbox trong cùng tx, eventId đổi | DB unique keys và event envelope |
| Order mãi `CREATED` | Inventory result not emitted/routed/consumed | Inventory outbox/result queue |
| Order status bị viết đè | Không check FSM terminal state | OrderResultService WHERE status |
| Inbox marker có nhưng stock chưa đổi | Inbox commit ngoài business tx | Transaction boundaries |
| DLQ không nhận message | Missing DLX/binding/consumer config | Topology & dead-letter policy |
| Poison loop | NACK requeue=true liên tục | Bounded retry/quarantine |
| Maven import không tìm `ObjectMapper` | Jackson classpath thiếu | Dependency tree/BOM |
| HTTP retry tạo hai orders | Unique key thiếu hoặc key thay đổi | Idempotency-Key API contract |
| Concurrent orders oversell | Read-then-write stock | Atomic conditional UPDATE |
| App start nhưng không tự dispatch | @Scheduled proxy/scheduling fail | Scheduler lifecycle/logs |
| Message phát đi nhưng order không cập nhật | Result listener missing, DB errors | Order inbox & result DLQ |

**Ưu tiên giữ evidence, không xóa queue/data tables để “chạy lại từ đầu” nếu đang cần kiểm chứng at-least-once behavior.**

## 51. Runbook A — Outbox bị kẹt, RabbitMQ unavailable

1. Ghi time window, order IDs, `PENDING/LEASED` count và oldest age.
2. Kiểm tra RabbitMQ listener/TLS/auth/vhost/queue topology.
3. Kiểm tra resource alarms, cluster/quorum nếu dùng HA.
4. Kiểm tra dispatcher scheduling và thread/retry logs.
5. Xác minh outbox lease expiry và retry timestamps.
6. Không đổi event ID, không xóa outbox row.
7. Khôi phục broker/network/credential, chờ publish confirms/returns.
8. Canary một event ID, đo inventory inbox và stock effect.
9. Đối soát required events và business status, xử lý DLQ/retry.
10. Đóng incident sau khi oldest pending age và business SLO hồi phục.

## 52. Runbook B — Inbox duplicate tăng, stock có nguy cơ giảm hai lần

1. Ghi duplicate event IDs, consumer name, delivery attempts.
2. Xác minh event IDs ổn định qua outbox retry.
3. Kiểm tra inbox constraint và transaction boundaries.
4. Kiểm tra stock UPDATE có ở cùng transaction với inbox marker không.
5. Kiểm tra listener ACK sau commit, không dùng AMQP autoAck.
6. Kiểm tra DB commit rồi ACK fail window qua fault injection staging.
7. Nếu có external API, kiểm tra idempotency ở API đích.
8. Không purge queue để "xóa duplicates"; queue có thể còn events hợp lệ.
9. Nếu đã double business effect, cần compensation qua business owner.
10. Thêm regression test và ID reconciliation before release.

## 53. Runbook C — Order bị CREATED mãi

1. Xác minh `ordersdb.orders` có row và `OrderCreated` outbox tương ứng.
2. Nếu outbox chưa `PUBLISHED`: kiểm tra dispatcher/confirm/return.
3. Nếu published: xem inventory queue ready/unacked/consumer.
4. Nếu inventory inbox đã có event: xem reservations và result outbox.
5. Nếu result outbox chưa published: kiểm tra inventory publisher.
6. Nếu result published: xem `orders.inventory-result.q` và result DLQ.
7. Kiểm tra `OrderResultService` có lỗi terminal state/unknown order không.
8. Đối soát event IDs giữa hai DB và RabbitMQ/metrics.
9. Không reset order status bằng SQL thủ công khi chưa rõ event sequence.
10. Khi root cause đã sửa, replay đúng ID có dedup và canary.

## 54. Runbook D — Phát hiện poison payload

1. Ghi event ID, schema version, producer source, sanitized exception.
2. Tìm message trong main queue/DLQ/quarantine theo metadata.
3. Không dùng purge để loại một poison event.
4. Xác minh retry đã bounded và không tạo requeue loop.
5. Cập nhật producer schema/validator hoặc consumer compatibility.
6. Test payload sau sửa trong staging, replay một batch nhỏ cùng event IDs.
7. Đối soát inbox/stock/reservations và order final states.
8. Ghi lại DLQ owner/retention và nguyên nhân gốc.

## 55. Bộ câu hỏi nghiệm thu thực hành

1. Vì sao ghi order vào DB rồi publish trực tiếp có dual-write gap?
2. Outbox làm atomic phần nào, không làm atomic phần nào?
3. Inbox phải nằm cùng transaction với nghiệp vụ vì sao?
4. Unique HTTP key khác unique event ID thế nào?
5. Một event có thể publish hai lần dù broker đã confirm không?
6. `PUBLISHED` outbox có đồng nghĩa order đã RESERVED không?
7. Vì sao cần `mandatory=true` ngoài correlated confirms?
8. Confirm timeout là NACK hay IN_DOUBT?
9. Vì sao giữ same eventId qua retry và đổi attempt ID?
10. `SKIP LOCKED` giải quyết vấn đề gì?
11. Lease expiry tạo ra rủi ro duplicate nào?
12. Khi worker chết sau claim, row có bị kẹt vĩnh viễn không?
13. Vì sao không giữ DB transaction mở trong lúc chờ confirm?
14. Conditional UPDATE stock phòng ngừa oversell thế nào?
15. Vì sao `reservations.order_id` phải UNIQUE?
16. Khi hết hàng, nên NACK/retry hay phát `StockRejected`?
17. Crash sau inventory COMMIT trước ACK gây điều gì?
18. Inbox duplicate thì có được tạo result outbox mới không?
19. Vì sao phải ACK sau business COMMIT?
20. NACK(requeue=false) có chắc vào durable DLQ không?
21. RabbitMQ single-node lab chứng minh HA không?
22. Quorum queue ba replicas còn mấy online members mới có majority?
23. Khi app retry POST với **key khác**, API có coi là cùng order không?
24. Vì sao một eventId không được tạo mới trong mỗi publish attempt?
25. Làm sao phân biệt publisher broker acceptance với consumer business success?
26. Nếu result event đến hai lần với cùng ID, order status thay đổi mấy lần?
27. Nếu hai result events khác nhau mâu thuẫn, code xử lý thế nào?
28. Vì sao phải xem outbox của cả hai services?
29. Một outbox được mark PUBLISHED rồi có thể xóa ngay không?
30. Có thể khôi phục message đã purge bằng definitions export không?
31. Các loại event ID/ledger nào cần đối soát để xác nhận không lost event?
32. Vì sao metrics eventId làm Prometheus label không phù hợp?
33. Khi DB mất dữ liệu, outbox có còn bảo đảm giao sự kiện không?
34. Làm thế nào mở rộng thử nghiệm lên 3-node quorum cluster?
35. Chứng cứ nào đủ để nói nghiệp vụ lũy đẳng, không chỉ connection healthy?
36. Vì sao code mẫu dùng classic queue trong lab chứ không claim HA?
37. Nếu một lỗi mạng gây duplicate, tại sao không tự động trả hàng về kho?
38. Nên dùng SQL constraints, Java synchronized hay chỉ Redis lock để giữ stock không âm?
39. HTTP request key cần retention/tenant scope và payload hash như thế nào ở production?
40. Bước nào trong thiết kế này là saga bất đồng bộ và bước nào là local ACID?

## 56. Tổng kết và tiêu chí hoàn thành

**Transactional outbox** biến ý định phát message thành dữ liệu bền vững trong cùng transaction với business write. Dispatcher publish và xác nhận RabbitMQ, nhưng giữa broker confirm và DB mark luôn có **khoảng crash tạo duplicate**. **Transactional inbox** biến duplicate delivery thành no-op tại consumer bằng unique event ID và local transaction với business state. RabbitMQ **consumer ACK chỉ được gửi sau DB COMMIT**.

Luồng hoàn chỉnh:

```text
HTTP Idempotency-Key
  -> Orders DB: order CREATED + outbox OrderCreated (atomic)
  -> RabbitMQ: publish confirm ACK + no mandatory return
  -> Inventory DB: inbox + stock/reservation + result outbox (atomic)
  -> RabbitMQ: ACK OrderCreated
  -> RabbitMQ: result publish confirm ACK + no return
  -> Orders DB: result inbox + order status terminal (atomic)
  -> RabbitMQ: ACK StockReserved/StockRejected
```

### Tiêu chí PASS bắt buộc

- [ ] Một HTTP key → đúng một order và một OrderCreated logical event.
- [ ] Order và outbox commit/rollback cùng nhau.
- [ ] Outbox không được mark PUBLISHED khi chưa có confirm ACK hoặc đã có mandatory return.
- [ ] Worker crash/lease expiry không làm mất outbox event.
- [ ] Inventory inbox marker/stock/reservation/result outbox cùng một transaction.
- [ ] Consumer ACK sau business commit, duplicate redelivery không trừ stock lần hai.
- [ ] Stock không âm ngay cả khi hai orders cạnh tranh.
- [ ] StockRejected là business outcome, không bị retry vô hạn.
- [ ] Orders result inbox và terminal state cùng một transaction.
- [ ] Missing binding/poison/DLQ được phát hiện và xử lý có owner.
- [ ] Event IDs có thể đối soát qua hai databases và RabbitMQ telemetry.
- [ ] Tests RabbitMQ down, confirm-before-mark crash, commit-before-ACK crash và concurrent orders đều PASS.
- [ ] Không dùng purge/reset/delete queue/data directory để làm tests "xanh".
- [ ] Bảo mật/TLS/HA/backup/capacity được bổ sung trước bất kỳ production deployment nào.

**Điều cần nhớ:** Outbox + inbox không tạo "exactly-once transport". Chúng giúp ứng dụng **chịu được at-least-once delivery** trong các cửa sổ crash/retry, nhằm tiến tới **một hiệu ứng nghiệp vụ duy nhất cho mỗi logical event** khi tất cả các side effects nằm trong transaction/idempotency boundary phù hợp.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [PostgreSQL — Explicit Locking and SKIP LOCKED](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL — SELECT / FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
