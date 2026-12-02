# Thực nghiệm mất kết nối quanh publisher confirms và consumer ack

## 1. Bối cảnh, mục tiêu và kết quả phải chứng minh

Bài thuộc chương **Thực hành tổng hợp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Module hướng tới xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ: hiểu exchange, queue, binding, routing, tích hợp qua Java Client hoặc Spring AMQP; vận dụng publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, backpressure, bảo mật và vận hành cluster.

**Kịch bản:** Dịch vụ `orders-api` tạo order E-101 trong database rồi publish `orders.created` vào RabbitMQ. `orders-worker` nhận message, ghi trạng thái đã xử lý vào database và gửi consumer ACK. Mạng có thể ngắt ở bất cứ thời điểm nào:

1. Publisher ghi các AMQP frames nhưng chưa biết broker có nhận message không.
2. Broker đã ghi message và gửi confirm nhưng confirm không tới publisher.
3. Consumer đã nhận message và commit database, nhưng ACK chưa tới broker.
4. Broker đã nhận ACK, còn client gặp lỗi TCP và không thể biết ACK đã được áp dụng hay chưa.

Điều cần học không phải “cứ retry là xong”, mà là chứng minh giới hạn của các tín hiệu và xây hệ thống **at-least-once + idempotent effects**.

### 1.1. Kết quả học tập

Kết thúc bài, bạn có thể:

1. Phân biệt publisher confirm `ack`, `nack`, `basic.return` và trạng thái `UNKNOWN` khi kết nối mất.
2. Hiểu publisher confirm **không xác nhận** consumer đã xử lý nghiệp vụ.
3. Phân biệt consumer ACK, NACK/requeue, channel closure và redelivery; không nhầm delivery tag với business event ID.
4. Dựng RabbitMQ, Toxiproxy và database test; tiêm lỗi có giới hạn vào đường publisher hoặc consumer **độc lập**.
5. Chủ động tạo cửa sổ **broker nhận được message nhưng publisher chưa nhận confirm**.
6. Chủ động tạo cửa sổ **DB đã commit nhưng consumer ACK chưa gửi/không tới broker**.
7. Thiết kế transactional outbox ở phía producer và inbox/idempotency ở phía consumer.
8. Xây ma trận failure injection có checkpoint rõ và assertion **về unique event IDs**, không yêu cầu những kết quả vốn bất định phải cố định.
9. Thực hiện các ví dụ Java Client và Spring AMQP với confirm/return/ACK đúng semantics.
10. Đo recovery time, backlog, duplicates, poison retries, DLQ và điều kiện nghiệm thu.
11. Phân biệt single-node lab và quorum queue ba member; không suy HA từ một RabbitMQ container.
12. Viết runbook triển khai và rollback khi TCP reset hoặc rolling deployment.

### 1.2. Luận điểm trung tâm

> **Không nhận được publisher confirm không chứng minh publish thất bại. Không gửi được consumer ACK không chứng minh DB transaction thất bại. Cần một ID nghiệp vụ ổn định, nguồn event có thể phát lại và xử lý idempotent.**

Khái niệm “exactly once” phải gắn với phạm vi: AMQP 0-9-1 không đem lại một atomic transaction bao trùm **producer database → broker → consumer database**. Hệ thống có thể đạt **effectively-once business side effects** bằng transactional outbox, consumer inbox và unique constraints, dù vận chuyển message cho phép duplicate.

### 1.3. Phiên bản và giới hạn

- Giao thức lab: **AMQP 0-9-1**, RabbitMQ **4.4** làm mốc tham khảo.
- Java Client: API `ConnectionFactory`, `Channel`, `ConfirmListener`, `DeliverCallback`.
- Spring AMQP: `RabbitTemplate`, correlated confirms/returns, `@RabbitListener` với `MANUAL` hoặc `AUTO`.
- Toxiproxy HTTP API: dùng để điều khiển cổng TCP, delay/drop/disable từng proxy.
- Database: PostgreSQL **lab**, không chứa dữ liệu khách hàng thật.
- RabbitMQ một node đủ để học ambiguity/requeue; quorum/leader failover cần **cluster ít nhất ba nodes và member placement thực**.
- Không chạy fault injection trên production/shared broker; không xóa PVC, queue hoặc restart broker production.

## 2. Hai chiều xác nhận độc lập, một bài toán dữ liệu

### 2.1. Luồng tổng thể

```mermaid
flowchart LR
    API["Orders API"] --> DB1["Orders DB + Outbox"]
    DB1 --> PUB["Outbox publisher"]
    PUB -->|"basic.publish"| EX["Exchange orders.events"]
    EX -->|"orders.created"| Q["Queue orders.work"]
    Q -->|"basic.deliver"| CON["Orders consumer"]
    CON --> DB2["Orders DB + Inbox"]
    Q -.->|"publisher confirm"| PUB
    CON -.->|"basic.ack after DB commit"| Q
    Q -.->|"requeue / DLX"| DLQ["orders.dlq"]
```

Hai tín hiệu quan trọng đi qua hai đường kết nối khác nhau:

- **Publisher confirm:** broker gửi `basic.ack`/`basic.nack` cho publisher trên channel đã bật `confirm.select`. Tín hiệu trả lời câu hỏi broker đã nhận trách nhiệm xử lý publish tới đâu.
- **Consumer ACK:** consumer gửi `basic.ack(deliveryTag)` về broker trên đúng channel nhận delivery; nói rằng consumer không cần broker giao lại delivery đó nữa.

Cùng tên AMQP `basic.ack` nhưng **chiều truyền, sequence numbers và trách nhiệm khác nhau**. Publisher confirm ACK không hàm ý consumer DB commit; consumer ACK không cung cấp thông tin cho publisher.

### 2.2. Ma trận kết quả phía publisher

| Đầu ra quan sát | Ý nghĩa an toàn | Hành động |
| --- | --- | --- |
| `confirm ack`, routable vào queue cần thiết | Broker đã chấp nhận publish theo queue semantics; với persistent message/durable queue có điều kiện durability tương ứng | Ghi bằng chứng confirmed; **chưa** coi consumer xử lý xong |
| `confirm nack` do broker | Broker không nhận trách nhiệm cho publish | Retry theo policy, giữ eventId |
| `basic.return` với `mandatory=true` và `NO_ROUTE` | Message không tới queue nào; **có thể vẫn có confirm ack** | Chữa binding/routing; không đánh dấu delivered |
| Channel/connection đóng trước confirm | **UNKNOWN**: publish có thể đã được ghi hoặc chưa | Đưa vào hàng đối soát/retry có kiểm soát; chấp nhận duplicate |
| Publisher gọi `basicPublish` thành công | Chỉ chứng tỏ đã ghi frames vào client/socket path | **Không** dùng làm bằng chứng broker persist |
| Publish sau auto-recovery khi channel còn recovering | Có thể bị exception; Java Client không tự lưu đệm các outbound messages | Outbox quản lý retry sau recovery |

**Quan trọng:** `mandatory=true` không thay confirm mode. `mandatory` yêu cầu broker **return** khi không route được; publisher confirm có thể ACK một message **đã return**, vì exchange xác nhận đã xác định không có queue nhận. Muốn chắc chắn “routed”, cần xét **cả return và confirm**.

### 2.3. Ma trận kết quả phía consumer

| Mốc | Broker biết | Ứng dụng biết | Nếu mất kết nối ngay sau |
| --- | --- | --- | --- |
| `basic.deliver` vừa được gửi | Có outstanding delivery khi manual ack | Client có thể chưa parse frame | Redelivery có thể xảy ra |
| Consumer bắt đầu DB transaction | Chưa có bằng chứng xử lý xong | Đang xử lý | Broker requeue nếu channel mất |
| DB commit đã thành công | Broker **chưa** biết DB commit | DB biết eventId đã commit | Redelivery; consumer phải skip duplicate |
| Consumer gửi `basicAck(tag,false)` | Có thể đã hoặc chưa nhận method | Không có ACK-of-ACK ở consumer side | Kết quả **không chắc** khi TCP rớt |
| Broker đã xử lý ACK | Delivery không còn outstanding | Client có thể không phân biệt qua lỗi TCP | Không còn redelivery từ delivery ấy, trừ việc publish duplicate khác |

RabbitMQ tự **requeue các deliveries chưa ACK** khi consumer channel/connection đóng. Nó không cần biết DB đã commit hay chưa. `redelivered=true` là dấu hiệu broker đã giao message đó trước đây, không phải bằng chứng DB đã xử lý nó.

### 2.4. Timeline hai cửa sổ bất định

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as RabbitMQ
    participant C as Consumer
    participant DB as Application DB
    P->>MQ: basic.publish(E-101)
    MQ->>MQ: Accept/persist E-101
    MQ--xP: publisher confirm lost on TCP link
    Note over P: UNKNOWN, phải giữ outbox E-101
    MQ->>C: basic.deliver(E-101, tag=15)
    C->>DB: Commit eventId E-101 + business effects
    DB-->>C: COMMITTED
    C--xMQ: basic.ack(tag=15) lost/disconnect
    MQ->>MQ: Requeue outstanding delivery
    MQ->>C: Redeliver E-101 với tag mới
    C->>DB: Event E-101 đã commit -> skip duplicate
    C->>MQ: ACK delivery tag mới
```

Sơ đồ minh họa khả năng xảy ra, **không phải một thứ tự cố định** mà mọi lần fault injection đều sinh ra. Kết quả của lần ngắt TCP phụ thuộc thời điểm broker nhận frames, flush socket, client callbacks và reconnect.

## 3. Tiêu chí thành công và nguyên tắc an toàn

### 3.1. Các bất biến cần giữ

Giả sử tập `S` gồm tất cả event IDs đã được **commit vào outbox**, và `A` gồm event IDs đã hoàn thành business side effect trong consumer DB.

- **I1 — Không làm mất event nguồn:** event sau khi DB/outbox commit vẫn nằm trong outbox/journal cho đến khi có đường recovery phù hợp.
- **I2 — Không double side effect:** mỗi business `eventId` có tối đa một transaction side effect đã commit, dù có nhiều delivery attempts.
- **I3 — Event được xử lý cuối cùng:** khi broker/network phục hồi, retry policy đủ và event hợp lệ, mỗi event trong scope sẽ tiến tới processed hoặc trạng thái terminal có owner (ví dụ DLQ).
- **I4 — Không đánh đồng confirm:** trường hợp `RETURN + ACK` không được coi là routed.
- **I5 — Unknown phải được quản lý:** không mất record chỉ vì callback chưa tới; retry phải dùng cùng `eventId`.
- **I6 — Không ACK sớm:** consumer chỉ ACK sau transaction commit; nếu transaction fail, không ACK như thành công.
- **I7 — Không ACK sai channel:** delivery tag chỉ dùng trên channel nhận delivery, không đem qua recovery generation khác.
- **I8 — Có bằng chứng:** mọi kết luận dựa vào event IDs, database commits, confirm/return logs và queue state, không chỉ `Ready=0`.

### 3.2. Điều kiện dừng ngay

- Fault injection ảnh hưởng endpoint production/shared RabbitMQ hoặc database thật.
- Lab sử dụng dữ liệu khách hàng/PII thật.
- Số events vượt budget, DB/outbox/queue disk gần đầy.
- Bị mất quorum của một queue thật không nằm trong test scope.
- Producer retry storm, consumer hot requeue vô hạn hoặc DLQ tăng ngoài dự kiến.
- Test có nguy cơ gửi email, tính tiền, chuyển khoản hoặc phát side effect thật.
- Không thể xác định source event journal hoặc clean up lab an toàn.

**Cleanup:** chỉ `docker compose down -v` trong dự án lab đã được xác nhận volumes là của lab. Không chạy câu lệnh xóa volume trên workspace/prod.

### 3.3. Mẫu báo cáo đo lường

| Đại lượng | Định nghĩa | Nguồn |
| --- | --- | --- |
| `outbox_total` | Tổng unique events đã commit ở producer DB | SQL `outbox_events` |
| `confirm_acks` | Publisher nhận broker ACK | Confirm callback |
| `confirm_nacks` | Broker/framework báo NACK, cần phân biệt nguyên nhân | Confirm callback/connection logs |
| `returns_NO_ROUTE` | Messages được return vì không route | Return callback |
| `publish_unknown` | Có publish attempt nhưng không có broker confirm đáng tin trước disconnect/deadline | Outbox state |
| `deliveries_total` | Số lần consumer nhận delivery, gồm redeliveries | Consumer logs |
| `unique_commits` | Số business event IDs thực sự commit | SQL `processed_events` |
| `duplicate_skips` | Số delivery attempts bị dedupe | Consumer code/metrics |
| `acked_deliveries` | Số ACK methods đã gửi; **không chứng minh broker nhận** | Client logs |
| `messages_ready`/`messages_unacknowledged` | Queue waiting/in-flight counts | RabbitMQ monitoring |
| `recovery_elapsed_ms` | Từ faults cleared tới business processing caught up | GameDay measurements |

Không đưa raw `eventId` vào Prometheus labels (high cardinality). Với sự kiện cụ thể, dùng structured logs có quyền truy cập thích hợp.

## 4. Kiến trúc lab có hai đường proxy độc lập

### 4.1. Vì sao cần hai proxy AMQP?

```mermaid
flowchart LR
    P["Publisher Java/Spring"] -->|"localhost:8666"| PP["Toxiproxy proxy pub"]
    PP -->|"rabbitmq:5672"| R["RabbitMQ (Docker network)"]
    C["Consumer Java/Spring"] -->|"localhost:8667"| PC["Toxiproxy proxy con"]
    PC -->|"rabbitmq:5672"| R
    A["Fault controller"] -.->|"HTTP 8474"| PP
    A -.->|"HTTP 8474"| PC
    R --> DB["PostgreSQL lab"]
```

- Đóng đường **pub** mà không làm đứt đường **con** cho phép quan sát broker đã nhận message trong khi publisher không nhận confirm.
- Đóng đường **con** sau DB commit mà không ảnh hưởng publisher cho phép quan sát redelivery.
- Nếu cả hai client dùng chung một connection hoặc chung proxy, khó tách nguyên nhân, test có thể không chứng minh đúng failure window.
- Mọi AMQP client trong test phải đi qua proxy (không kết nối bypass `localhost:5672`).

### 4.2. Mẫu Docker Compose cho môi trường **chỉ lab**

Lưu ví dụ dưới thành `compose.yaml` trong **thư mục lab cá nhân** nếu tự thực hành; nội dung bài không tạo file đó thay bạn.

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab-only-password
      RABBITMQ_DEFAULT_VHOST: /lab
    ports:
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitlab-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 20

  toxiproxy:
    image: ghcr.io/shopify/toxiproxy:2.12.0
    ports:
      - "127.0.0.1:8474:8474"
      - "127.0.0.1:8666:8666"
      - "127.0.0.1:8667:8667"
    depends_on:
      - rabbitmq

  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-password
      POSTGRES_DB: orders_lab
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg-lab-data:/var/lib/postgresql/data

volumes:
  rabbitlab-data:
  pg-lab-data:
```

**Lưu ý:** Image tags chỉ minh họa một release family; pin supported patch/digest khi triển khai CI. Passwords ở đây chỉ là **giá trị giả dùng trên máy local**; không copy vào môi trường được chia sẻ. Không đưa HTTP control API của Toxiproxy ra Internet hoặc mạng chung; ai truy cập API có thể bật/tắt kết nối trong lab.

### 4.3. Khởi động lab

```bash
docker compose up -d
docker compose ps

# Chỉ kiểm tra HTTP API lab bound localhost:
curl.exe --fail http://127.0.0.1:8474/version
```

Trên Windows PowerShell, `curl.exe` là binary curl thực; `curl` có thể là alias `Invoke-WebRequest`. Trên Linux/macOS, có thể thay `curl.exe` bằng `curl`. Các lệnh ở đây chỉ là ví dụ chạy **bằng người học trong lab**, không phải thay đổi workspace module.

### 4.4. Tạo hai proxies bằng Toxiproxy HTTP API

```bash
curl.exe -sS -X POST http://127.0.0.1:8474/proxies \
  -H "Content-Type: application/json" \
  -d '{"name":"pub","listen":"0.0.0.0:8666","upstream":"rabbitmq:5672"}'

curl.exe -sS -X POST http://127.0.0.1:8474/proxies \
  -H "Content-Type: application/json" \
  -d '{"name":"con","listen":"0.0.0.0:8667","upstream":"rabbitmq:5672"}'

curl.exe -sS http://127.0.0.1:8474/proxies
```

**Ghi chú shell:** block trên dùng cú pháp tiếp dòng kiểu Bash. Nếu dùng **Windows PowerShell**, đặt từng câu lệnh `curl.exe` trên **một dòng** (PowerShell không dùng `\` để nối lệnh), hoặc dùng `Invoke-RestMethod -Method Post -ContentType application/json -Body (...)` với body JSON được tạo đúng quoting. Đừng dùng `curl` alias khi chưa kiểm tra command resolution.

Từ client chạy trên host:

- Producer AMQP endpoint: `127.0.0.1:8666`.
- Consumer AMQP endpoint: `127.0.0.1:8667`.
- Management: `http://127.0.0.1:15672` (user/pass lab).
- PostgreSQL: `127.0.0.1:5432`.

Nếu clients cũng chạy trong Docker network, phải dùng service name/port phù hợp, **không** dùng `127.0.0.1` của container khác.

### 4.5. Bật/tắt riêng một đường bằng PATCH

```bash
# Ngắt publisher link; đã tồn tại connections có thể bị đóng:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":false}'

# Mở lại publisher link:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":true}'

# Tương tự cho consumer:
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":false}'

curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

Toxiproxy ≥2.6 hỗ trợ `PATCH` cho cập nhật proxy (POST update được hỗ trợ nhưng deprecated). Khi `enabled=false`, proxy đóng các connections đang có; đó là lỗi đường mạng **client↔proxy**, không restart RabbitMQ. `curl.exe` không chạy nếu đường dẫn được copy nguyên nhiều dòng vào PowerShell; dùng một dòng như lưu ý trên.

### 4.6. Tiêm latency một chiều, hữu ích cho thử nghiệm confirm

Chỉ thêm toxic **sau khi AMQP connection đã handshake thành công**:

```bash
# Delay broker -> publisher 60 giây:
curl.exe -sS -X POST http://127.0.0.1:8474/proxies/pub/toxics \
  -H "Content-Type: application/json" \
  -d '{"name":"delay_confirms","type":"latency","stream":"downstream","toxicity":1.0,"attributes":{"latency":60000,"jitter":0}}'

# Khi kết thúc fault:
curl.exe -sS -X DELETE \
  http://127.0.0.1:8474/proxies/pub/toxics/delay_confirms
```

- `downstream` là từ RabbitMQ/server về publisher/client.
- Toxic latency không phân biệt riêng confirm frames với heartbeat/AMQP frames khác; có thể gây side effects/connection timeouts.
- Hãy cắt proxy sau vài giây và giữ quan sát độc lập qua đường consumer.
- **Không** dùng thời điểm nhận confirm làm giả định deterministic; phải assert bằng business event IDs.

### 4.7. Dọn môi trường

```bash
# Trước khi chạy, xác nhận đang ở đúng thư mục compose LAB.
docker compose down

# CHỈ khi muốn xóa tất cả dữ liệu RabbitMQ/PostgreSQL của LAB:
# docker compose down -v
```

Không gọi `docker compose down -v` khi cần tiếp tục kiểm tra event states; nó xóa lab database và RabbitMQ volumes, làm mất bằng chứng.

## 5. Topology thí nghiệm, message properties và bản ghi nguồn

### 5.1. Topology chuẩn

```text
Vhost:         /lab
Exchange:      lab.orders.events (direct, durable)
Routing key:   orders.created
Queue:         lab.orders.work (durable, classic cho lab 1 node)
DLX:           lab.orders.dlx (direct)
DLQ:           lab.orders.dlq (durable)
DLX key:       orders.failed

Publisher:
  delivery_mode = 2 (persistent)
  messageId = eventId
  headers: eventType, schemaVersion

Consumer:
  autoAck = false
  prefetch = 10 hoặc nhỏ hơn khi injection
  ACK sau COMMIT vào PostgreSQL
```

Khi cần thử quorum queues, tạo queue `x-queue-type=quorum` trên cluster ba nodes riêng và xác nhận three-member majority; **đừng** ngộ nhận quorum queue single node chịu được node failure.

### 5.2. Khai báo topology bằng Java Client

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.util.Map;

static void declareLabTopology(Channel channel) throws Exception {
    channel.exchangeDeclare("lab.orders.events", BuiltinExchangeType.DIRECT, true);
    channel.exchangeDeclare("lab.orders.dlx", BuiltinExchangeType.DIRECT, true);

    channel.queueDeclare(
        "lab.orders.dlq", true, false, false, null);
    channel.queueBind(
        "lab.orders.dlq", "lab.orders.dlx", "orders.failed");

    channel.queueDeclare(
        "lab.orders.work", true, false, false,
        Map.of(
            "x-dead-letter-exchange", "lab.orders.dlx",
            "x-dead-letter-routing-key", "orders.failed"
        ));
    channel.queueBind(
        "lab.orders.work", "lab.orders.events", "orders.created");
}
```

Đây là **method trong class lab Java**, không phải toàn bộ file standalone. Nếu đã khai báo queue với type/arguments khác, redeclare có thể gây `PRECONDITION_FAILED`; tạo vhost hoặc queue name mới để làm sạch lab, không xóa queue có data thật.

### 5.3. Sơ đồ dữ liệu PostgreSQL

```sql
-- Chạy CHỈ trên database orders_lab, không trên DB production.
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id       VARCHAR(80) PRIMARY KEY,
    payload_json   JSONB NOT NULL,
    state          VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS processed_events (
    event_id       VARCHAR(80) PRIMARY KEY,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS business_effects (
    event_id       VARCHAR(80) PRIMARY KEY,
    order_id       VARCHAR(80) NOT NULL,
    effect_type    VARCHAR(40) NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Quy tắc transaction:**

- Producer ghi event vào `outbox_events` **trong cùng DB transaction** với tạo order/event nguồn (đơn giản hóa lab có thể chỉ tạo outbox row).
- Consumer ghi `processed_events` và `business_effects` trong **cùng DB transaction**.
- Nếu `processed_events.event_id` đã tồn tại thì **không** thực thi lại side effect, nhưng vẫn có thể ACK delivery mới sau kiểm tra an toàn.
- `outbox_events.state` không chỉ là boolean “broker ACK”: cần biết `PENDING/IN_FLIGHT/CONFIRMED/UNKNOWN/RETURNED` và thời hạn retry/reconcile.
- Không xóa outbox ngay khi nhận confirm nếu business DR cần replay trong retention window; xác định retention/archival và nguồn event độc lập.

### 5.4. Seed events và invariant

```sql
INSERT INTO outbox_events (event_id, payload_json)
VALUES
  ('E-101', '{"eventId":"E-101","orderId":"O-101","type":"OrderCreated"}'),
  ('E-102', '{"eventId":"E-102","orderId":"O-102","type":"OrderCreated"}'),
  ('E-103', '{"eventId":"E-103","orderId":"O-103","type":"OrderCreated"}')
ON CONFLICT (event_id) DO NOTHING;

SELECT state, COUNT(*) FROM outbox_events GROUP BY state;
SELECT COUNT(*) AS unique_processed FROM processed_events;
SELECT COUNT(*) AS business_effects FROM business_effects;
```

**Kỳ vọng:** trước khi run publisher và consumer, outbox có ba rows, processed/effects bằng 0. Sau khi xử lý thành công (bất kể retry bao nhiêu lần), `processed_events` và `business_effects` đều có **đúng ba unique event IDs**.

## 6. Biểu diễn các trạng thái publish và settlement đúng

### 6.1. Publisher state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: event + outbox commit
    PENDING --> IN_FLIGHT: publish attempt started
    IN_FLIGHT --> CONFIRMED: broker ack + routed
    IN_FLIGHT --> RETURNED: basic.return unroutable
    IN_FLIGHT --> NEGATIVE: broker nack
    IN_FLIGHT --> UNKNOWN: disconnect / confirm timeout / client recovery
    UNKNOWN --> IN_FLIGHT: retry same eventId after backoff
    NEGATIVE --> IN_FLIGHT: policy retry
    RETURNED --> PENDING: topology fixed / explicit replay
    CONFIRMED --> [*]: archive/retention per business DR
```

Đây là logical state machine; hiện thực SQL phải hỗ trợ transaction retry, row lock/leasing và crash recovery. State `CONFIRMED` yêu cầu **không có return** đối với publish mà yêu cầu routing. Một timeout không có confirm **không phải broker NACK**.

### 6.2. Consumer state machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: basic.deliver
    RECEIVED --> PROCESSING: begin transaction
    PROCESSING --> COMMITTED: DB business + inbox commit
    PROCESSING --> FAILED: rollback
    COMMITTED --> ACK_SENT: basicAck(deliveryTag,false)
    COMMITTED --> CONNECTION_LOST: TCP closed before ACK
    ACK_SENT --> [*]: broker settles if ACK reached
    ACK_SENT --> CONNECTION_LOST: no consumer-side ack-of-ack
    CONNECTION_LOST --> REDELIVERED: broker requeues if outstanding
    REDELIVERED --> COMMITTED: eventId already present -> skip side effect
    FAILED --> RETRY_OR_DLX: policy NACK/requeue or DLX
```

Không ACK bằng một `deliveryTag` cũ trên channel mới; tag chỉ có nghĩa trong channel đã nhận delivery. Khi redelivery, lấy tag của **delivery mới**.

### 6.3. Bảng trạng thái quyết định

| Producer state | Consumer state | Ý nghĩa hợp lệ |
| --- | --- | --- |
| `UNKNOWN` | Event đã commit ở DB | Broker nhận dù confirm mất; retry có thể tạo duplicate |
| `CONFIRMED` | Chưa nhận delivery | Broker accepted, consumer chưa chắc chạy |
| `CONFIRMED` | `COMMITTED` nhưng ACK lost | Broker có thể redeliver, inbox ngăn double effect |
| `RETURNED` | Không có event ở queue | Routing lỗi, không có consumer work từ lần publish ấy |
| `NEGATIVE` | Event đã ở queue khác? | Có thể vì nhiều routes/publish attempts; đối soát eventId |
| `IN_FLIGHT` | Client socket write succeeded | Chưa có bằng chứng broker accepted |

## 7. Cách thu thập bằng chứng trước khi inject fault

### 7.1. Baseline broker

```bash
# Thực hiện trong rabbitmq container lab:
docker compose exec rabbitmq rabbitmq-diagnostics -q status
docker compose exec rabbitmq rabbitmqctl list_queues -p /lab \
  name type messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_connections name user state channels
```

Nếu topology chưa được tạo, `list_queues` không hiển thị `lab.orders.work`. Khi chạy trên Windows PowerShell, đưa những command có `\` tiếp dòng thành **một dòng**.

### 7.2. Baseline database

```bash
docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,state,attempt_count FROM outbox_events ORDER BY event_id"

docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,processed_at FROM processed_events ORDER BY event_id"

docker compose exec postgres psql -U lab -d orders_lab \
  -c "SELECT event_id,order_id FROM business_effects ORDER BY event_id"
```

Dùng cùng `eventId` ở outbox, AMQP `messageId`, consumer inbox và business effects. Một unique constraint ngăn double effect là assertion mạnh hơn việc chỉ đếm total deliveries.

### 7.3. Minimum structured log fields

```json
{
  "event": "amqp.producer.confirm",
  "eventId": "E-101",
  "attemptId": "A-101-2",
  "connectionId": "producer-session-7",
  "publishSeqNo": 12,
  "confirmOutcome": "UNKNOWN",
  "returned": false,
  "elapsedMs": 3000
}
```

Consumer:

```json
{
  "event": "amqp.consumer.settlement",
  "eventId": "E-101",
  "connectionId": "consumer-session-9",
  "deliveryTag": 7,
  "redelivered": true,
  "businessCommit": "ALREADY_COMMITTED",
  "settlementAttempt": "ACK_SENT"
}
```

Các fields trên là **application instrumentation**, không phải RabbitMQ automatic JSON format. `ACK_SENT` khác `ACK_CONFIRMED`: AMQP consumer không có ACK-of-ACK. Không đưa password, payload PII hoặc high-cardinality event IDs vào Prometheus labels.

## 8. Java Client: publisher với correlated confirms và returns

### 8.1. Nguyên tắc về channel và attempt

Một publisher dùng một `Channel` chuyên dụng, một publishing thread/serialized writer. Trước mỗi `basicPublish`:

1. Tạo `attemptId` mới nhưng **giữ cùng `eventId`** trên các lần retry.
2. Bật `channel.confirmSelect()` một lần cho mỗi channel.
3. Lấy `channel.getNextPublishSeqNo()` trước lần publish.
4. Đưa `sequenceNumber → Attempt` vào map outstanding **trước khi gửi**.
5. Gửi với `mandatory=true`, `deliveryMode=2` và `messageId=eventId`.
6. `basic.return` đánh dấu attempt **không route**; `confirm ack` chỉ hoàn tất `CONFIRMED` nếu không có return.
7. Broker `basic.nack` là `NEGATIVE`; TCP/shutdown trước confirm là `UNKNOWN`.
8. Đồng bộ callback outcomes về outbox qua writer/queue riêng; **không chạy SQL chậm trong I/O callback**.

### 8.2. Mẫu Java class thể hiện cơ chế đúng

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ConfirmCallback;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

final class ConfirmingLabPublisher implements AutoCloseable {
    enum Outcome { CONFIRMED, RETURNED, NEGATIVE, UNKNOWN }

    static final class Attempt {
        final String eventId;
        final String attemptId;
        final AtomicBoolean returned = new AtomicBoolean(false);
        final CompletableFuture<Outcome> outcome = new CompletableFuture<>();

        Attempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    private final Connection conn;
    private final Channel channel;
    private final ConcurrentNavigableMap<Long, Attempt> outstanding =
        new ConcurrentSkipListMap<>();
    private final Map<String, Attempt> byAttemptId =
        new ConcurrentHashMap<>();

    ConfirmingLabPublisher(ConnectionFactory factory) throws Exception {
        // LAB: tắt auto-recovery để kiểm soát chính xác session khi inject.
        // Production thường bật auto-recovery và có outbox riêng.
        factory.setAutomaticRecoveryEnabled(false);
        conn = factory.newConnection("publisher-lab");
        channel = conn.createChannel();
        channel.confirmSelect();

        channel.addReturnListener((replyCode, replyText, exchange,
                routingKey, properties, body) -> {
            // Correlate return tới attempt; KHÔNG dùng deliveryTag của consumer.
            Map<String, Object> headers = properties.getHeaders();
            if (headers == null) return;
            Object token = headers.get("attemptId");
            Attempt attempt = byAttemptId.get(String.valueOf(token));
            if (attempt != null) {
                attempt.returned.set(true);
                // Lab: log NO_ROUTE. Production enqueue outcome event
                // cho outbox writer, không query DB chậm trong callback.
                System.out.println("RETURN " + attempt.eventId
                    + " " + replyCode + " " + replyText);
            }
        });

        ConfirmCallback ackHandler = (seqNo, multiple) ->
            settle(seqNo, multiple, true);
        ConfirmCallback nackHandler = (seqNo, multiple) ->
            settle(seqNo, multiple, false);
        channel.addConfirmListener(ackHandler, nackHandler);

        channel.addShutdownListener(signal -> {
            // Channel lost: pending confirms chưa được quan sát.
            for (Attempt a : outstanding.values()) {
                a.outcome.complete(Outcome.UNKNOWN);
            }
            outstanding.clear();
            byAttemptId.clear();
        });
    }

    // Only one publishing thread may call this method at a time.
    synchronized Attempt publish(String eventId, String json,
                                 String routingKey) throws IOException {
        String attemptId = UUID.randomUUID().toString();
        Attempt attempt = new Attempt(eventId, attemptId);
        long seqNo = channel.getNextPublishSeqNo();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .deliveryMode(2)
            .messageId(eventId)
            .headers(Map.of("attemptId", attemptId))
            .build();

        byAttemptId.put(attemptId, attempt);
        outstanding.put(seqNo, attempt);

        try {
            channel.basicPublish(
                "lab.orders.events",
                routingKey,
                true,                 // mandatory: return if unroutable
                props,
                json.getBytes(StandardCharsets.UTF_8));
        } catch (IOException failure) {
            if (outstanding.remove(seqNo, attempt)) {
                byAttemptId.remove(attemptId, attempt);
                attempt.outcome.complete(Outcome.UNKNOWN);
            }
            throw failure;          // không kết luận chắc broker chưa nhận
        }

        return attempt;
    }

    private void settle(long seqNo, boolean multiple, boolean ack) {
        // Snapshot để không lặp trên view thay đổi từ thread khác.
        var candidates = multiple
            ? new ArrayList<>(outstanding.headMap(seqNo, true).entrySet())
            : new ArrayList<>(outstanding.subMap(seqNo, true,
                                                 seqNo, true).entrySet());

        for (var entry : candidates) {
            Attempt a = entry.getValue();
            if (outstanding.remove(entry.getKey(), a)) {
                byAttemptId.remove(a.attemptId, a);
                Outcome value = !ack ? Outcome.NEGATIVE :
                                a.returned.get() ? Outcome.RETURNED :
                                                   Outcome.CONFIRMED;
                a.outcome.complete(value);
            }
        }
    }

    static ConnectionFactory factory(int port) {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(port);
        f.setVirtualHost("/lab");
        f.setUsername("lab");
        f.setPassword("lab-only-password");
        f.setRequestedHeartbeat(30);
        return f;
    }

    static Outcome await(Attempt attempt, long timeoutMillis)
            throws Exception {
        try {
            return attempt.outcome.get(timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (TimeoutException timeout) {
            // Không coi là broker NACK. Callback có thể tới MUỘN.
            return Outcome.UNKNOWN;
        }
    }

    @Override
    public void close() throws Exception {
        channel.close();
        conn.close();
    }
}
```

**Phạm vi code:** đây là lõi Java Client của bài thực hành, không phải full production outbox implementation. Trong production, trạng thái `outbox_events` phải được cập nhật **bền vững** bằng transaction và xử lý race giữa callback muộn, timeout, application crash, lease ownership và retry. `Attempt` tương ứng một lần publish; `eventId` là identity xuyên suốt các attempt.

**Một lưu ý về order callback:** Với `mandatory=true`, RabbitMQ gửi `basic.return` trước confirm cho cùng message. Code ghi `returned` trong callback và phân loại `RETURNED` khi ACK đến. Với nhiều producers, chỉ một thread publish trên một channel; nếu cần throughput cao dùng nhiều channels với ownership rõ, không share concurrent `basicPublish` một cách tùy tiện.

**Một lưu ý về timeout:** Khi `await` trả `UNKNOWN` do deadline, attempt gốc có thể vẫn còn hoạt động và được confirm sau đó. Production dùng state transitions có attempt/version fencing: late `CONFIRMED` có thể được ghi nhận khi hợp lệ; không cho callback của attempt cũ overwrite trạng thái terminal của attempt khác theo cách sai.

### 8.3. Gọi publisher bằng event nguồn

```java
try (ConfirmingLabPublisher publisher =
         new ConfirmingLabPublisher(
             ConfirmingLabPublisher.factory(8666))) {

    var a = publisher.publish(
        "E-101",
        "{\"eventId\":\"E-101\",\"orderId\":\"O-101\"}",
        "orders.created");

    var outcome = ConfirmingLabPublisher.await(a, 3000);
    System.out.println("attempt=" + a.attemptId
        + " event=" + a.eventId
        + " outcome=" + outcome);
}
```

Trong tình huống baseline không có fault và topology hợp lệ, chờ `CONFIRMED`. Với return routing key sai, chờ `RETURNED`. Khi ngắt kết nối, `UNKNOWN` không được đổi thành “BROKER_REJECTED”; hãy giữ event nguồn trong outbox.

### 8.4. Có thực sự cần Retry ngay trong ConfirmCallback?

**Không nên publish retry trực tiếp từ RabbitMQ Java Client confirm callback** vì callbacks có thể nằm trên I/O thread. Thao tác blocking trên callback có thể cản trở network processing. Hướng an toàn là callback ghi nhẹ vào queue/dispatcher và outbox worker retry với backoff, concurrency bound, same eventId.

```text
Confirm callback:
  record outcome -> bounded event queue
  return quickly

Outbox writer:
  update SQL with attemptId + optimistic version/lease
  if UNKNOWN/NEGATIVE -> schedule retry with exponential backoff
  if RETURNED -> route fix/alert (không retry nóng)
  if CONFIRMED and routed -> maintain archive per DR retention
```

## 9. Java Client: consumer ACK sau DB commit và cơ chế dedupe

### 9.1. Transaction xử lý đúng

Một consumer **không** thể biến AMQP ACK thành một phần của SQL transaction một cách tự động. Cách thông dụng:

1. Nhận delivery và lấy `eventId` từ AMQP `messageId` hoặc payload có validation.
2. Mở DB transaction.
3. Cố insert `processed_events.event_id` với unique constraint.
4. Nếu insert mới, ghi business effect trong **cùng transaction**.
5. Nếu event ID đã tồn tại, skip side effect.
6. COMMIT thành công.
7. Gửi `basicAck(deliveryTag,false)` trên **đúng Channel**.
8. Nếu connection mất trước ACK, chờ redelivery; không ACK lại tag cũ trên channel mới.

### 9.2. Mẫu Java JDBC + RabbitMQ consumer

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import javax.sql.DataSource;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class IdempotentLabConsumer {

    private final DataSource dataSource;

    IdempotentLabConsumer(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void start() throws Exception {
        ConnectionFactory factory = ConfirmingLabPublisher.factory(8667);
        factory.setAutomaticRecoveryEnabled(false); // fault-injection LAB
        Connection conn = factory.newConnection("consumer-lab");
        Channel channel = conn.createChannel();
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            if (eventId == null || eventId.isBlank()) {
                // Permanent invalid input -> route to DLQ nếu topology hợp lệ.
                channel.basicReject(tag, false);
                return;
            }

            try {
                commitOnce(eventId);
            } catch (SQLException dbError) {
                // LAB: đưa lỗi DB vào DLQ có owner.
                // Production phân loại transient, retry bounded/backoff.
                channel.basicNack(tag, false, false);
                return;
            }

            // Không bắt IOException này rồi gửi NACK cùng tag:
            // message có thể đã được broker settle hoặc đã requeue.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
            "lab.orders.work", false, callback, consumerTag -> {});

        // Real application giữ conn/channel theo lifecycle,
        // graceful shutdown/drain; không tạo một channel mỗi delivery.
    }

    private void commitOnce(String eventId) throws SQLException {
        try (java.sql.Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                int fresh;
                try (PreparedStatement ps = db.prepareStatement(
                    "INSERT INTO processed_events(event_id) VALUES (?) "
                  + "ON CONFLICT (event_id) DO NOTHING")) {
                    ps.setString(1, eventId);
                    fresh = ps.executeUpdate();
                }

                if (fresh == 1) {
                    // LAB: effect đơn giản. Production parse/validate
                    // body và orderId trước, không dùng eventId thay orderId.
                    try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO business_effects"
                      + "(event_id,order_id,effect_type) VALUES (?,?,?)")) {
                        ps.setString(1, eventId);
                        ps.setString(2, "LAB-" + eventId);
                        ps.setString(3, "ORDER_ACCEPTED");
                        ps.executeUpdate();
                    }
                }
                db.commit();
            } catch (SQLException error) {
                db.rollback();
                throw error;
            }
        }
    }
}
```

**Lưu ý kỹ thuật:**

- `Connection` và `Channel` ở method `start()` phải được giữ qua lifecycle của application; ví dụ này chỉ tập trung vào callback và JDBC, chưa có `AutoCloseable`/shutdown hooks.
- `DataSource` được cung cấp bởi ứng dụng qua connection pool (HikariCP trong Spring Boot là một lựa chọn).
- Transaction ghi `processed_events` và `business_effects` phải atomic.
- `SQLException` do DB unavailable cần retry policy/broker NACK phù hợp, không nên mặc định dead-letter mọi lỗi transient; nhánh NACK `false` chỉ là **quyết định lab**.
- `basicAck` không có server-side response xác nhận; log `ACK_SENT`, không giả định `ACK_DURABLE_ON_BROKER`.
- Nếu consumer callback dùng threads khác, không dùng `basicAck(tag,true)` tùy tiện vì out-of-order completions có thể ACK những event chưa commit.

### 9.3. Lỗi cố ý: ACK trước commit

```java
// WRONG: demo một anti-pattern.
channel.basicAck(tag, false);
commitOnce(eventId);  // Nếu DB fail ở đây, broker không redeliver.
```

Sửa: **COMMIT trước ACK**, chấp nhận khả năng duplicate/redelivery và phòng bằng inbox.

### 9.4. Lỗi cố ý: autoAck=true

```java
// WRONG: broker coi delivery đã được xử lý khi gửi.
channel.basicConsume("lab.orders.work", true, callback, cancelTag -> {});
```

Auto-ack có semantics at-most-once đối với delivery: consumer process crash trước DB commit có thể khiến business event bị mất khỏi queue mà không có redelivery. Lab reliability nên dùng `false` (manual ACK).

## 10. Lab A — Baseline không có fault

### 10.1. Thao tác

1. Start Compose; tạo `pub` và `con` proxies.
2. Tạo `lab.orders.events`, `lab.orders.work`, `lab.orders.dlx` và DLQ.
3. Dùng SQL tạo ba bảng và seed E-101, E-102, E-103.
4. Start consumer qua `127.0.0.1:8667`, `autoAck=false`, `prefetch=10`.
5. Start publisher qua `127.0.0.1:8666`; publish từng `eventId` có confirm/return tracking.
6. Chờ confirm ACK cho ba messages, chắc chắn không có returns.
7. Consumer commit DB/inbox rồi ACK từng delivery.
8. Đọc PostgreSQL và RabbitMQ queue counts.
9. Kiểm tra không có redelivery/duplicate trong baseline.

### 10.2. Bằng chứng cần thấy

```text
outbox events:          E-101 E-102 E-103
publisher outcomes:     CONFIRMED CONFIRMED CONFIRMED
returned/unroutable:    0
consumer deliveries:    3
processed event IDs:    E-101 E-102 E-103
business effect IDs:    E-101 E-102 E-103
messages_ready:         0
messages_unacknowledged:0
DLQ:                    0
```

Dấu `CONFIRMED` không đảm bảo consumer đã xử lý; kiểm tra bảng processed/effects là bước độc lập. Nếu không có confirm, phải debug topology/publisher trước khi inject fault.

### 10.3. Acceptance SQL

```sql
SELECT event_id FROM processed_events ORDER BY event_id;
SELECT event_id FROM business_effects ORDER BY event_id;

-- Không có duplicate DB effect nhờ PRIMARY KEY:
SELECT event_id, COUNT(*) FROM business_effects
GROUP BY event_id HAVING COUNT(*) > 1;

-- Nghiệm thu xử lý tất cả event nguồn theo scope:
SELECT o.event_id
FROM outbox_events AS o
LEFT JOIN processed_events AS p ON p.event_id = o.event_id
WHERE p.event_id IS NULL;
```

Kỳ vọng truy vấn cuối **0 rows** nếu cả ba events đều được xử lý. Trong lab fault, một số rows tạm pending là bình thường nhưng phải được giải quyết hoặc chuyển terminal state có owner.

## 11. Lab B — Broker có message nhưng publisher không nhận confirm

Đây là thí nghiệm cốt lõi cho publisher ambiguity. Không cố “làm cho broker không nhận message”: ngược lại, ta tạo một trường hợp **consumer chứng minh broker đã nhận E-201** trong khi publisher chưa nhận confirm.

### 11.1. Chuẩn bị

1. Đảm bảo proxy `pub`/`con` đều enabled, không còn toxics.
2. Tạo một `eventId` mới `E-201`, chưa từng publish.
3. Start consumer độc lập qua `con` và bật structured logs.
4. Start publisher, **đợi AMQP handshake và confirm mode hoàn tất**, nhưng **chưa publish** E-201.
5. Bảo đảm có nguồn outbox/journal E-201 để retry sau sự cố.

### 11.2. Tạo độ trễ downstream

Tại T0, thêm Toxiproxy toxic `delay_confirms` trên `pub`:

```bash
curl.exe -sS -X POST http://127.0.0.1:8474/proxies/pub/toxics \
  -H "Content-Type: application/json" \
  -d '{"name":"delay_confirms","type":"latency","stream":"downstream","toxicity":1.0,"attributes":{"latency":60000,"jitter":0}}'
```

Tại T1, publisher gọi `basicPublish(...,mandatory=true,...)` cho E-201. Hệ thống đi qua hướng client→broker không bị toxic. Broker có thể nhận và deliver E-201 cho consumer ở kết nối riêng `con`.

Tại T2:

- Consumer thấy E-201 và commit DB/inbox; **đây là bằng chứng broker đã nhận message**.
- Publisher chưa thấy confirm trong timeout ngắn (ví dụ 3 giây), phân loại tạm `UNKNOWN`.
- Không được kết luận broker NACK chỉ vì publisher hết thời gian chờ.
- Nếu event được consumer xử lý trước khi publisher timeout, hai quan sát khác nhau này là **chủ đích của lab**.

Tại T3, ngắt publisher proxy:

```bash
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":false}'
```

Tại T4, xóa toxic và mở lại publisher link:

```bash
curl.exe -sS -X DELETE http://127.0.0.1:8474/proxies/pub/toxics/delay_confirms
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/pub \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

**Nếu không thấy E-201 được consumer nhận**, lần inject không rơi đúng cửa sổ cần học. Đánh dấu thử nghiệm chưa đủ bằng chứng và chạy lại với event ID khác; đừng tự tuyên bố broker đã commit chỉ từ `basicPublish` return.

### 11.3. Replay same eventId từ outbox

Publisher tạo new connection/channel (hoặc recovery path phù hợp), publish lại **E-201 cùng messageId/eventId**, nhưng `attemptId` mới.

```text
E-201 attempt A1:
  basicPublish returned locally
  no confirm observed before TCP down
  observed consumer DB commit of E-201
  producer outcome = UNKNOWN

E-201 attempt A2:
  basicPublish same eventId E-201, new attemptId
  broker confirm ack received (and no basic.return)
  producer outcome = CONFIRMED

Consumer:
  First delivery E-201 -> insert processed_events and business_effects.
  Second delivery E-201 -> duplicate inbox, skip business_effects.
  Ack each successful delivery on its own delivery tag.
```

### 11.4. Assertions chính xác

- `E-201` xuất hiện trong source journal/outbox.
- Có bằng chứng **A1 không nhận confirm trước deadline**.
- Consumer ở đường độc lập đã xử lý E-201 trước khi publisher A1 bị mất connection.
- `A2` có `eventId=E-201` nhưng `attemptId != A1`.
- `business_effects` chỉ có **một** row `E-201`, dù broker có thể deliver E-201 hai lần.
- Không có `NO_ROUTE` nếu topology còn đúng.
- `publish_attempt_count >= 2`; `duplicate_skips >= 1` khi cả hai publishes tới consumer.
- Sau recovery queue Ready/Unacked trở về 0; không có vòng retry vô hạn.

**Bài học:** publisher replay sau `UNKNOWN` là cần thiết cho data safety khi không thể phân biệt lost vs accepted. **Dedupe** làm retry an toàn. Nếu quyết định không retry để tránh duplicate, bạn có thể bỏ mất event trong nhánh broker chưa nhận.

### 11.5. Đặc điểm fault injection một chiều

Toxic downstream delay không chỉ “chặn publisher confirm”. Nó có thể trì hoãn heartbeat và các AMQP control frames khác, khiến connection timeout hoặc recovery; đây là lý do lab dùng thời gian ngắn trước khi disable proxy. Không viết test brittle kiểu “chắc chắn confirm ack phải mất ở đúng giây 3”; kết quả duy nhất cần khẳng định là **broker acceptance được chứng minh qua consumer/DB và publisher chưa quan sát confirm khi quyết định retry**.

## 12. Lab C — DB commit thành công, consumer ACK bị mất

### 12.1. Mục tiêu

Chứng minh rằng broker **không biết** consumer đã commit DB chỉ vì DB commit success. Khi channel/connection đóng với delivery còn outstanding, message được requeue và sẽ redeliver. Consumer phải xử lý duplicate idempotently.

### 12.2. Test hook ở ranh giới COMMIT → ACK

Thay vì dựa vào timing mơ hồ, cho consumer lab có test hooks:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ConsumerAckGate {
    final CountDownLatch committed = new CountDownLatch(1);
    final CountDownLatch allowAck = new CountDownLatch(1);
    volatile boolean abortBeforeAck;

    void afterBusinessCommit() throws InterruptedException {
        committed.countDown();
        if (!allowAck.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException("lab ACK gate timeout");
        }
        if (abortBeforeAck) {
            // TEST-ONLY: không gửi ACK/NACK từ callback.
            // Caller sẽ close/abort connection theo test harness.
            throw new IllegalStateException("lab forced stop before ACK");
        }
    }
}
```

Hook phải nằm **sau DB commit** và **trước `channel.basicAck(tag,false)`**. Nếu exception bị một error handler bắt rồi tự ACK/NACK, test không còn chứng minh đúng tình huống; cần test-only flow được kiểm soát và đóng channel trước khi ACK. Không thêm hook này vào production code.

### 12.3. Các bước

1. Reset trạng thái test với event mới `E-301` (không xóa DB data của lab khác).
2. Start publisher/consumer riêng qua proxies; consumer dùng `autoAck=false`.
3. Publisher gửi E-301, nhận `CONFIRMED` (no return).
4. Consumer nhận E-301 và COMMIT `processed_events` + `business_effects`, sau đó chặn tại `ConsumerAckGate`.
5. Đợi `committed` latch pass; kiểm tra DB đã có E-301 đúng một lần.
6. Kiểm tra `messages_unacknowledged=1` khi channel vẫn sống.
7. Đưa `abortBeforeAck=true`, ngắt riêng proxy `con` **hoặc** đóng consumer channel trong test harness trước khi cho phép callback gửi ACK.
8. Đảm bảo **không có consumer ACK được gửi** cho tag cũ trong lần này.
9. Mở lại `con`, tạo consumer/channel mới và nhận redelivery E-301.
10. Consumer kiểm tra unique inbox: E-301 đã commit, bỏ qua side effect và ACK **delivery tag mới**.
11. Kiểm tra số business effects vẫn bằng một, duplicate skip tăng.
12. Assert Ready/Unacked trở về 0 sau khi consumer mới ACK.

### 12.4. Ngắt/mở consumer proxy

```bash
curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":false}'

curl.exe -sS -X PATCH http://127.0.0.1:8474/proxies/con \
  -H "Content-Type: application/json" -d '{"enabled":true}'
```

Lỗi mạng có thể chưa được broker phát hiện ngay; với test deterministic, **đóng client channel/connection của lab** sau khi latch `committed` và trước ACK. Việc chỉ tắt proxy mà không đóng channel/server-side detection có thể làm test timeout do unacked chưa requeue kịp. Không chỉnh global heartbeat timeout thấp bất thường trên production chỉ để làm test nhanh.

### 12.5. Timeline mong đợi

```mermaid
sequenceDiagram
    participant P as Publisher
    participant MQ as Broker
    participant C1 as Consumer session 1
    participant DB as DB + Inbox
    participant C2 as Consumer session 2
    P->>MQ: basic.publish(E-301)
    MQ-->>P: publisher confirm ack
    MQ->>C1: basic.deliver(E-301, tag=7)
    C1->>DB: Commit E-301
    DB-->>C1: COMMIT OK
    Note over C1,MQ: LAB: drop connection before consumer basic.ack
    MQ->>MQ: Outstanding delivery requeued
    MQ->>C2: basic.deliver(E-301, NEW tag)
    C2->>DB: Check unique eventId
    DB-->>C2: E-301 already processed; no new side effect
    C2->>MQ: basic.ack(new tag)
```

### 12.6. Acceptance

```sql
SELECT COUNT(*) FROM processed_events WHERE event_id = 'E-301';
SELECT COUNT(*) FROM business_effects WHERE event_id = 'E-301';
```

Hai count đều **bằng 1**. Broker đã giao E-301 ít nhất hai lần qua hai consumer sessions. Không được gọi hai deliveries là “hai business operations”; unique DB key tách chúng.

### 12.7. Biến thể khó hơn: ngắt **ngay sau khi gửi ACK**

Trong AMQP 0-9-1, consumer `basicAck` là method một chiều, **không có broker acknowledgement ngược lại** cho chính ACK đó. Nếu disconnect xảy ra ngay sau khi client ghi ACK:

- Broker có thể đã settle delivery ⇒ không redeliver.
- Broker có thể chưa nhận method ⇒ redeliver.
- Client không thể kết luận chắc chắn từ việc `basicAck()` trả về hay IOException.

Test variant này phải chấp nhận **cả hai kết quả hợp lệ**. Assertion chung là business effect **đúng một lần**. Nếu bạn viết test bắt buộc “phải redeliver” sau mọi lần cắt mạng thì đó là một test sai semantics.

## 13. Lab D — `mandatory=true`, `NO_ROUTE` nhưng confirm ACK

### 13.1. Mục đích

Thí nghiệm này giúp phân biệt lỗi **routing** với lỗi **durability/confirm**. Nếu exchange tồn tại nhưng không có binding trùng routing key, RabbitMQ sẽ **return message** khi `mandatory=true`, rồi có thể gửi **publisher confirm ACK** trên cùng channel.

Một ứng dụng chỉ nhìn `confirm.isAck()` có thể đánh dấu outbox `SENT` sai, dù **không queue nào nhận message**.

### 13.2. Cách thực hiện

1. Giữ exchange `lab.orders.events`, queue `lab.orders.work` và binding `orders.created`.
2. Publish `E-401` với routing key **`orders.missing`**, `mandatory=true`, messageId E-401.
3. Đăng ký `ReturnListener` và `ConfirmListener` trước publish.
4. Đợi kết quả; không có matching binding, do đó mong thấy `basic.return` với `NO_ROUTE` và publisher confirm ACK.
5. Đọc queue Ready/Unacked: E-401 **không** ở `lab.orders.work`.
6. Xác nhận consumer không commit E-401.
7. Sửa routing key về `orders.created` rồi publish lại E-401.
8. Khi confirm ACK **và** không có return, consumer xử lý và DB/inbox commit E-401.

### 13.3. Kết quả mong đợi

```text
A1: eventId=E-401, routingKey=orders.missing
    basic.return: 312 NO_ROUTE
    confirm:     ACK
    derived app outcome: RETURNED (NOT CONFIRMED_ROUTED)

A2: eventId=E-401, routingKey=orders.created
    basic.return: none
    confirm:     ACK
    derived app outcome: CONFIRMED_ROUTED

DB processed_events: E-401 exactly once
```

**Lưu ý:** Nếu publish vào một **exchange không tồn tại**, broker có thể đóng channel với protocol exception; đó **không giống** publish vào exchange tồn tại nhưng unroutable, và thường không có `basic.return`. Test hai lỗi riêng.

### 13.4. Assertions

- Mỗi `attemptId` correlate được cả return và confirm;
- `RETURNED+ACK` không được đánh dấu success về routed delivery;
- Không tự retry nóng vô hạn cùng routing key sai;
- Repair topology/routing theo IaC, không xóa queue chứa dữ liệu thật;
- Sau repair, cùng `eventId` vẫn idempotent trong consumer DB.

## 14. Lab E — Mất kết nối **trước** publish, không nhầm với UNKNOWN sau send

### 14.1. Mục đích

Đối chứng với Lab B: khi client còn **chưa kết nối thành công**, không có AMQP publish attempt nào để broker nhận. RabbitMQ Java Client automatic recovery **không** xử lý lần kết nối đầu thất bại như cơ chế tự khôi phục một connection đã thiết lập.

### 14.2. Quy trình

1. Trong lab, đảm bảo publisher process chưa mở connection.
2. `PATCH /proxies/pub {"enabled":false}`.
3. Publisher cố `newConnection()` qua 8666. Kỳ vọng connection establishment fail.
4. Không đánh dấu outbox `CONFIRMED`; trạng thái event mới vẫn `PENDING`.
5. Không có consumer delivery cho event chỉ tồn tại trong outbox.
6. Mở lại proxy `pub`.
7. Client application thực hiện retry **initial connection** có backoff.
8. Sau khi kết nối và `confirmSelect` thành công, publish event; đợi broker confirm ACK.
9. Consumer xử lý event và ACK sau DB commit.

### 14.3. Khi nào không thể kết luận chắc “broker chưa nhận”?

Nếu publisher **đã có connection**, một thread gọi `basicPublish` cùng lúc proxy bị disable:

- Local `basicPublish` ném IOException hay không ném đều chưa chứng minh message đã vào broker;
- In-flight TCP frames có thể đã truyền một phần hoặc hoàn toàn;
- Broker có thể publish/confirm mà client chưa kịp đọc;
- Phải xem trạng thái là `UNKNOWN` và có nguồn event replay, không dùng exception làm bằng chứng `NOT_PUBLISHED`.

Vì vậy Lab E cố định lỗi **trước connection setup** để làm đối chứng. Không dùng kết quả deterministic đó suy cho mọi lỗi publish.

### 14.4. Tạo retry có backoff

```text
Initial connect failure:
    PENDING, log endpoint/client exception
    retry in 1s, 2s, 4s, ... with jitter and maximum delay
    only publish when a new AMQP channel is ready
    use persistent outbox event with stable eventId

Network failure after publish:
    UNKNOWN, schedule reconcilable retry with same eventId
    do not create brand-new business eventId
```

Không retry vô hạn trong request thread API. Transactional outbox worker cho phép HTTP handler commit business operation một lần và publish bất đồng bộ.

## 15. Lab F — Consumer disconnect **trước** DB commit

### 15.1. Mục đích

Lab C chứng minh **commit trước ACK** dẫn tới duplicate delivery nhưng không duplicate side effect. Lab F chứng minh **chưa commit thì broker nên giao lại**.

### 15.2. Quy trình

1. Tạo event mới `E-501`, publisher nhận confirm ACK.
2. Consumer nhận delivery tag mới với `autoAck=false`.
3. Consumer mở transaction, xử lý business nhưng **chưa commit**; dùng latch/gate trước DB commit.
4. Giữ `messages_unacknowledged=1` khi channel còn sống.
5. Ngắt đường consumer `con`, **đóng client session trong lab** và rollback DB transaction.
6. Đảm bảo chưa có `processed_events` hoặc `business_effects` row committed cho E-501.
7. Mở proxy, start consumer mới, nhận redelivery E-501 với **delivery tag mới**.
8. Consumer lần hai commit DB/inbox rồi ACK.
9. Đối soát E-501 có đúng một business effect.

### 15.3. Điều kiện quan trọng

Nếu database transaction được commit bằng một thread khác sau khi network đã cắt nhưng trước rollback, bạn không còn test “trước commit”. Vì vậy gate phải kiểm soát **transaction boundary** và xác minh DB state thật bằng một connection khác; không chỉ dựa vào log `BEGIN`.

### 15.4. So sánh Lab C và F

| Điểm cắt | Event đã commit DB? | Broker ACK đã nhận? | Sau recovery |
| --- | --- | --- | --- |
| **Lab C**: sau DB COMMIT, trước ACK | Có | Không, cố tình chưa ACK | Redelivery, inbox skip side effect |
| **Lab F**: trước DB COMMIT | Không | Không | Redelivery, worker thực hiện commit lần đầu |
| Biến thể sau `basicAck` write | Có | **Không chắc** | Có thể redeliver hoặc không; effect vẫn một lần |

Mọi outcome phải dựa trên **DB transaction thành công**, không dựa vào thời điểm in log `processing started`.

## 16. Lab G — Publish/consume 100 events dưới điều kiện mạng chập chờn

### 16.1. Mục tiêu

Một lần inject có thể chỉ ảnh hưởng một event; với 100 events cần chứng minh hệ thống xử lý tổng hợp:

- Không mất unique source eventId khi outbox đã commit.
- Không double business side effect dù client retries và broker redeliveries.
- Không loop vô hạn khi network toggles.
- Có giới hạn memory/outbox retries/prefetch.
- Hoạt động lại khi proxy normal và DB đủ capacity.

### 16.2. Seed dataset

```text
Source journal:
  E-6000 ... E-6099 = 100 unique events

Outbox states:
  PENDING -> IN_FLIGHT -> CONFIRMED / UNKNOWN / RETURNED

Consumer:
  up to 5 concurrent listeners, prefetch 10 mỗi consumer
  DB inbox keyed by eventId
  ACK after commit
```

### 16.3. Thử nghiệm theo từng pha

| Pha | Fault injection | Quan sát |
| --- | --- | --- |
| 0 — Baseline | Không fault, 20 events | Confirm/ACK/DB ổn |
| 1 — Publisher link down | Tắt `pub` giữa burst 20 events | `UNKNOWN` hoặc network failures; outbox giữ events |
| 2 — Publisher link restore | Mở `pub` | Retry cùng eventId, confirms OK |
| 3 — Consumer link down | Tắt `con` khi DB processing | Unacked requeue sau close, redelivery |
| 4 — Both links down | Tắt cả `pub` và `con` trong lab | Outbox pending, queue backlog có thể tăng/đứng |
| 5 — Restore | Mở `pub` và `con` | Backlog giảm, unique events processed đủ 100 |
| 6 — Repeat | Chạy lại fault window với random seed cố định | Không lost/duplicate DB side effects |

### 16.4. Phân biệt nhiều metrics

```text
events_in_source_outbox       = 100
publish_attempts             >= 100 (có retries)
broker_deliveries            >= 100 (có redeliveries/republished copies)
unique_processed_event_ids   = 100
business_effects             = 100
unexplained_missing_eventIds = 0
outbox_permanently_unknown   = 0 sau bounded reconciliation
unowned_DLQ_events           = 0
```

**Không** bắt buộc `publish_attempts == deliveries == 100` vì at-least-once có duplicates. Không bắt buộc mọi event đều có `redelivered=true`; một event được **publish hai lần** là hai messages riêng nên lần đầu của message thứ hai có thể `redelivered=false` dù cùng eventId.

### 16.5. Giới hạn tải

- Dùng bounded worker executor và prefetch phù hợp DB, không đẩy 100.000 attempts cùng lúc.
- Nếu PostgreSQL pool bão hòa, giảm consumer concurrency thay vì tăng retry.
- Nếu RabbitMQ disk alarm, giải quyết capacity/backpressure thay vì restart để clear alarm.
- Không nén toàn bộ logs vào một topic dễ lộ payload/credentials.
- Khi benchmark trên một broker container, không suy performance/HA cho cluster production.

## 17. Lab H — Negative ACK, DLQ và poison message trong fault injection

### 17.1. Tách ba loại negative outcome

**Publisher NACK**: Broker gửi `basic.nack` trong confirm mode khi không thể nhận trách nhiệm message. Đây là trường hợp hiếm, không nên giả định TCP timeout là NACK.

**Consumer NACK**: Client chủ động `basicNack(tag,false,requeue)` hoặc `basicReject`; nó quyết định message có requeue hay dead-letter, không nói gì về publisher confirm đã ACK hay chưa.

**Framework-generated NACK**: Spring AMQP có thể hoàn tất `CorrelationData` với negative result do channel/connection đóng, có `cause`; không được đánh đồng tất cả `nack=false` ở callback thành broker đã gửi protocol `basic.nack`.

### 17.2. Thí nghiệm DLQ

1. Publish event `E-701` có payload không hợp lệ có chủ đích.
2. Publisher nhận `CONFIRMED` (message routable, queue nhận trách nhiệm).
3. Consumer xác định lỗi permanent trước DB commit.
4. Consumer `basicNack(tag,false,false)` hoặc `basicReject(tag,false)`.
5. DLX chuyển event tới `lab.orders.dlq` nếu binding đúng.
6. Đối chiếu eventId/payload identity trong DLQ và không có business side effect.
7. Sửa lỗi ứng dụng hoặc mapping và replay theo quy trình có kiểm toán, không auto requeue poison vô hạn.

### 17.3. So sánh với connection loss

| Tình huống | Settlement | Hậu quả chính |
| --- | --- | --- |
| Consumer `basicAck(tag,false)` sau COMMIT | ACK | Broker xóa outstanding delivery |
| Consumer `basicNack(tag,false,false)` | NACK, không requeue | DLX nếu config hợp lệ; nếu không có thể discard |
| Consumer `basicNack(tag,false,true)` | NACK, requeue | Có thể redeliver nhanh, cần bounded policy |
| Consumer TCP disconnect khi còn Unacked | Không có settlement | Broker requeue outstanding delivery sau khi nhận biết close |
| Publisher broker NACK | Confirm negative | Producer giữ outbox/retry |
| Publisher `UNKNOWN` do timeout | Chưa có authoritative result | Producer retry có thể duplicate |
| Unroutable + mandatory | `basic.return` + có thể confirm ACK | Sửa routing, không coi là queue accepted |

### 17.4. Điều đặc biệt với quorum queues 4.3+

Nếu chuyển lab sang quorum queue:

- Queue Raft majority ảnh hưởng khả năng chấp nhận publish/confirm.
- RabbitMQ 4.0+ quorum queues có default delivery limit (thường 20) theo release/config.
- Với RabbitMQ 4.3+, `delivery-count` và `acquired-count` có phân biệt; **consumer channel/connection crash có thể tăng failure count**, nhưng `basic.nack`, requeue theo một số hình thức khác có thể không tính như failure.
- Quorum `consumer_timeout` hỗ trợ timeout theo queue/consumer; với AMQP 0-9-1 client có consumer cancel notify, timeout có thể cancel consumer thay vì đóng toàn channel.
- Khi lặp fault injection nhiều lần, một event có thể vào DLQ theo delivery limit và **không còn trong work queue**; test phải có assertions cho DLQ, không kết luận message “biến mất”.

Để học đúng, hãy đặt explicit delivery-limit/policy và xác minh `x-delivery-count`, `x-acquired-count`/headers theo version nếu có, không suy chung từ tài liệu RabbitMQ 3.x.

## 18. Mở rộng tùy chọn — Quorum queue ba node, leader failover

### 18.1. Điều gì khác single-node lab?

Một RabbitMQ container đơn có thể tạo durable classic queue và một quorum queue single-member để học các khái niệm, **nhưng không cung cấp node-level HA**. Muốn thực nghiệm mất node:

1. Dùng **ba RabbitMQ nodes**, three-member quorum queue `lab.orders.quorum`.
2. Đảm bảo quorum members thực sự đặt trên **ba nodes khác nhau** và running.
3. Giữ persistent volumes, node identities và Erlang cookie đúng.
4. Xác nhận cluster metadata Khepri majority 2/3 và queue majority 2/3.
5. Dùng một **client endpoint** có reconnect tới healthy nodes hoặc list addresses/LB phù hợp.
6. Không đồng thời kill hai queue members trong 3-member group.

### 18.2. Preflight read-only

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /lab lab.orders.quorum
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Đây là lệnh chạy trong **cluster test** và trên node dự định dừng khi áp dụng maintenance. Nếu queue đã thiếu majority, không inject thêm lỗi.

### 18.3. Test leader loss có kiểm soát

1. Publish tập 100 events với confirms, ghi event IDs vào outbox.
2. Xác định queue leader hiện tại.
3. Dừng **một node test** phù hợp, không drop PVC; còn 2/3 quorum members.
4. Quan sát leader election, publisher confirms pending, reconnect và consumer redeliveries.
5. Không coi việc `basicPublish` return trước leader loss là “đã confirm”.
6. Khi cluster hồi phục, outbox retry **unconfirmed/UNKNOWN** events với stable event IDs.
7. Consumer inbox đảm bảo business effects đúng một lần.
8. Khôi phục node cũ đúng data directory/identity, đợi follower catch-up.
9. Xác minh no unexplained missing events, DB/queue health và RTO.

**Đừng** dừng node bằng `docker compose down -v` hoặc xóa data directory: điều đó biến node failover test thành destructive storage recovery test khác, ngoài phạm vi bài thực hành này.

### 18.4. Không kỳ vọng số duplicate cố định

Có lần leader failover nhanh, publisher confirm đã đến trước node down; không cần retry và duplicate bằng 0. Có lần confirm chưa đến, producer phải retry và duplicate có thể xuất hiện. **Invariant về unique business effects** phải giữ trong cả hai trường hợp.

## 19. Spring Boot/Spring AMQP: cấu hình tương đương

### 19.1. Vì sao khác raw Java Client?

- `RabbitTemplate` tích hợp publisher confirms/returns, correlation data và channel caching.
- `@RabbitListener`/listener container sở hữu consumer channel lifecycle, recovery và ACK mode.
- Có thể dùng `CorrelationData.getFuture()` thay vì tự map publisher sequence numbers.
- Trong `AcknowledgeMode.AUTO`, **container tự ACK** sau listener success; không gọi manual `basicAck`.
- Trong `MANUAL`, listener nhận `Channel` và `deliveryTag` rồi settle một lần.
- Spring quản lý connection recovery; không tự mở nhiều raw Java connections và gọi manual recovery trùng lifecycle container mà không có thiết kế rõ.

### 19.2. Application YAML theo hai cổng proxies

Một ứng dụng có thể cấu hình publisher và consumer dùng **hai ConnectionFactories khác nhau** để test độc lập. Ví dụ **hai profiles/instances**:

```yaml
# Publisher process (profile lab-publisher):
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 8666
    virtual-host: /lab
    username: lab
    password: lab-only-password
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```yaml
# Consumer process (profile lab-consumer):
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 8667
    virtual-host: /lab
    username: lab
    password: lab-only-password
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 1
```

**Không đặt cả hai đoạn cùng một file rồi giả định một `CachingConnectionFactory` tự chia hai AMQP endpoints.** Dùng **hai processes/profiles** hoặc tự khai báo hai connection factories, `RabbitTemplate` và listener factory có tên riêng; mỗi fault phải đi đúng proxy của mình.

Đây là plaintext AMQP và passwords giả **chỉ cho local lab**. Trong hệ thống thật dùng AMQPS/TLS, Secret Manager, least privilege, network policy; không public broker credentials.

### 19.3. Publisher Spring với `CorrelationData`

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Service
public class SpringConfirmPublisher {
    private final RabbitTemplate template;

    public SpringConfirmPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publishOnce(String eventId, String json) throws Exception {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        template.send(
            "lab.orders.events", "orders.created", message, correlation);

        try {
            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            // Spring AMQP 3.x/4.x API: getReturned()
            // CorrelationData API khác phiên bản cũ có thể đổi tên.
            if (correlation.getReturned() != null) {
                return "RETURNED";  // basic.return có thể đi kèm confirm ACK
            }
            return confirm.isAck() ? "CONFIRMED" : "NEGATIVE_OR_CLIENT_FAILURE";
        } catch (TimeoutException timeout) {
            // Future có thể hoàn tất muộn; outbox phải reconcile theo attemptId.
            return "UNKNOWN";
        } catch (Exception connectionOrCallbackFailure) {
            // Có thể là client-synthesized nack/close, không khẳng định
            // broker chưa nhận. Giữ record cho retry/idempotency.
            return "UNKNOWN";
        }
    }
}
```

**Lưu ý triển khai:**

- `spring.rabbitmq.publisher-confirm-type=correlated` và `publisher-returns=true` cần được cấu hình; `RabbitTemplate.mandatory=true` để nhận return.
- Trong Spring AMQP hiện hành, `CorrelationData.getFuture()` trả future confirm; `getReturned()` là accessor được thể hiện trong Javadoc 3.x/4.x (một số phiên bản tài liệu có ký hiệu khác). Pin release và kiểm tra API khi build.
- `confirm.isAck() == false` có thể do broker NACK **hoặc framework tự tổng hợp result khi channel đóng**. Muốn phân biệt phải đọc `reason`/channel shutdown và evidence; đừng coi mọi false là broker từ chối receipt.
- Callback/future không thay persistent outbox; kết quả return từ method chỉ là minh họa, production ghi DB state có transaction/lease/correlation.
- `catch (Exception)` được dùng ở đây để phân loại chưa chắc, **không swallow lỗi mã hóa payload hoặc input validation**; production tách lỗi kỹ thuật cố định và kết quả AMQP.

### 19.4. Consumer Spring MANUAL với commit trước ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class SpringIdempotentConsumer {
    private final BusinessInboxService inbox;

    public SpringIdempotentConsumer(BusinessInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
        queues = "lab.orders.work",
        ackMode = "MANUAL",
        id = "orders-consumer-lab"
    )
    public void consume(
            org.springframework.amqp.core.Message message,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            inbox.commitIdempotently(eventId, message.getBody());
        } catch (PermanentBusinessException ex) {
            channel.basicReject(tag, false); // DLQ if configured
            return;
        } catch (TransientBusinessException ex) {
            // Demo: DLQ and external retry orchestration.
            channel.basicNack(tag, false, false);
            return;
        }

        // Không ACK trong finally; đừng NACK sau khi IOException ACK
        // vì broker có thể đã nhận settlement trước disconnect.
        channel.basicAck(tag, false);
    }
}
```

`BusinessInboxService`, `PermanentBusinessException`, `TransientBusinessException` là abstractions của app, không có sẵn trong Spring; chúng phải được định nghĩa/kiểm thử riêng. `commitIdempotently` cần database transaction cho inbox + business effect như SQL ở mục 5.

### 19.5. Thay bằng Spring AUTO khi không cần manual ACK

```java
@RabbitListener(queues = "lab.orders.work", ackMode = "AUTO")
public void consume(String json) {
    inbox.commitIdempotently(json);
    // Spring container ACK khi method return thành công.
    // Không gọi Channel.basicAck ở đây.
}
```

- Nếu listener throw error, `defaultRequeueRejected` và advice/recoverer quyết định requeue/DLQ.
- Nếu bạn **catch exception và return bình thường**, container có thể ACK dù DB chưa commit.
- Nếu làm async processing, dùng async return types mà Spring hỗ trợ (như `CompletableFuture`) với MANUAL completion semantics, không fire-and-forget `@Async void` trong AUTO.
- Không nhầm Spring `AUTO` là RabbitMQ `autoAck=true`; nó là container-managed acknowledgement sau listener processing.

### 19.6. Kiểm thử Spring giống Java nhưng lưu ý khác về lifecycle

- Không dùng Toxiproxy cùng một cổng cho cả Spring publisher/consumer nếu muốn fault isolation.
- Giữ `CorrelationData`/outbox state cho từng publish attempt.
- Với Spring container recovery, old consumer callback có thể kết thúc sau khi channel cũ đã đóng; không dùng old `deliveryTag` trên channel mới.
- Theo dõi connection factory/cache channel usage; không tự gọi `channel.close()` từ arbitrary listener để tạo lỗi trên production.
- Test `MANUAL` và `AUTO` trong **hai container factories** riêng, không manual-ACK trong Spring AUTO.
- Khi future confirm bị complete với client-generated negative/cause, phân loại riêng với broker negative confirm.

## 20. Tự động hóa bằng JUnit 5: kiểm soát mạng và kiểm chứng bất biến

### 20.1. Tại sao không dùng `Thread.sleep(1000)` để “đoán” lỗi?

Nếu test cố cắt mạng đúng sau `basicPublish` hoặc đúng trước `basicAck` bằng một khoảng sleep:

- CPU, scheduler và Docker network khác nhau khiến cut xảy ra trước/sau mốc mong muốn;
- Confirm có thể đến trước sleep; test “mất confirm” sẽ false-negative;
- Consumer có thể đã COMMIT/ACK trước khi proxy cut;
- CI chậm dễ sinh flaky failures;
- Timing không thể chứng minh điều broker đã thực sự persist.

Thay bằng **test hooks/latches** gắn với hành động trong ứng dụng và quan sát từ nguồn độc lập:

| Cửa sổ muốn tạo | Checkpoint xác định | Fault controller |
| --- | --- | --- |
| Publisher broker accepted, confirm chưa quan sát | Consumer bên `con` thấy/commit event; publisher `pub` downstream bị delay | Toxiproxy toxic + pub disable |
| Consumer DB COMMIT, chưa ACK | JDBC commit trả thành công, latch `committed` pass | Consumer ACK gate + close channel |
| Consumer trước DB COMMIT | DB transaction chưa commit, latch `beforeCommit` | Rollback + close channel |
| Publisher initial connection failure | Proxy disabled trước `newConnection` | Fail initial connect, retry application |
| Unroutable publish | Exchange có nhưng routing key không có binding | `mandatory=true` + return listener |

### 20.2. Java HTTP client điều khiển proxy từ test

Toxiproxy HTTP API hỗ trợ `PATCH /proxies/{name}` để bật/tắt. Có thể gọi trực tiếp bằng Java 11+:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class FaultProxyController {
    private static final HttpClient HTTP = HttpClient.newHttpClient();
    private static final String BASE = "http://127.0.0.1:8474";

    static void enabled(String name, boolean value) throws Exception {
        if (!name.equals("pub") && !name.equals("con")) {
            throw new IllegalArgumentException("only lab proxies allowed");
        }
        String body = "{\"enabled\":" + value + "}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/proxies/" + name))
            .header("Content-Type", "application/json")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(body))
            .build();

        var response = HTTP.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Toxiproxy HTTP " + response.statusCode()
                + ": " + response.body());
        }
    }

    static void resetAll() throws Exception {
        // Test-only: reset toxics và bật lại lab proxies.
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/reset"))
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

        var response = HTTP.send(
            request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Toxiproxy reset: " + response.statusCode());
        }
    }
}
```

`resetAll()` chỉ được dùng với **Toxiproxy lab instance**. Nó bật lại proxies và xóa toxics; không nên chạy trên một shared proxy server của team vì sẽ phá fault injection của người khác.

### 20.3. JUnit 5 test kiểm tra initial connection failure

```java
import com.rabbitmq.client.ConnectionFactory;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProxyConnectionIT {
    @AfterEach
    void restoreProxy() throws Exception {
        FaultProxyController.enabled("pub", true);
    }

    @Test
    void initialConnectionFailsWhilePublisherProxyIsDisabled()
            throws Exception {

        FaultProxyController.enabled("pub", false);

        ConnectionFactory factory =
            ConfirmingLabPublisher.factory(8666);

        assertThrows(Exception.class,
            () -> {
                try (var ignored =
                    factory.newConnection("lab-should-fail")) {
                    fail("initial connection should not succeed");
                }
            });
    }

    @Test
    void connectionSucceedsAfterRestoringProxy() throws Exception {
        FaultProxyController.enabled("pub", true);

        ConnectionFactory factory =
            ConfirmingLabPublisher.factory(8666);

        try (var conn = factory.newConnection("lab-after-recovery")) {
            assertTrue(conn.isOpen());
        }
    }
}
```

**Giới hạn:** `assertThrows(Exception.class)` trong demo không phân loại root exception; kiểm thử chính xác hơn nên assert `IOException`/`TimeoutException` theo Java Client release, và tách lỗi auth/config khỏi network. Điều quan trọng của test là **initial connection không thành công** khi proxy đã bị disable trước khi tạo connection.

### 20.4. JUnit fault harness cho consumer ACK gate

Khi dùng `ConsumerAckGate` ở mục 12, test cần thiết kế fixture với các phương thức:

```text
fixture.publishAndAwaitConfirm(eventId)
fixture.waitForConsumerAfterDbCommit(eventId)
fixture.terminateConsumerBeforeAck()
fixture.restartConsumer()
fixture.awaitProcessed(eventId, timeout)
fixture.getDeliveryAttempts(eventId)
fixture.getBusinessEffects(eventId)
```

Đây là **interface test harness đề xuất**, không phải các methods có sẵn trong RabbitMQ Java Client. Một bài test minh họa:

```java
// PSEUDOCODE JUnit: fixture là helper của dự án test, phải tự implement.
@Test
void dbCommitBeforeAckConnectionLossIsIdempotent() throws Exception {
    fixture.publishAndAwaitConfirm("E-301");
    fixture.waitForConsumerAfterDbCommit("E-301");
    fixture.terminateConsumerBeforeAck();

    fixture.restartConsumer();
    fixture.awaitProcessed("E-301", Duration.ofSeconds(20));

    assertTrue(fixture.getDeliveryAttempts("E-301") >= 2);
    assertEquals(1, fixture.getBusinessEffects("E-301"));
}
```

**Điểm mấu chốt:** Để test xác định delivery attempt ≥2, fixture phải **cố tình không gửi ACK** ở session cũ rồi đóng channel trước khi mở session mới. Nếu chỉ cắt mạng *sau* `basicAck`, kết quả redelivery là bất định; khi đó assertion phải chấp nhận cả không redelivery và có redelivery.

### 20.5. Eventually assertion với deadline

```java
import java.time.Duration;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.fail;

static void eventually(Duration timeout, BooleanSupplier condition)
        throws InterruptedException {

    long deadline = System.nanoTime() + timeout.toNanos();
    while (System.nanoTime() < deadline) {
        if (condition.getAsBoolean()) {
            return;
        }
        Thread.sleep(100); // Chỉ poll bounded condition, KHÔNG điều khiển fault timing
    }
    fail("condition not satisfied within " + timeout);
}
```

Phương pháp poll ở đây dùng deadline để **chờ kết quả quan sát**, không dùng sleep để “canh” thời điểm ngắt mạng. Với network/event-driven assertions, có thể dùng CountDownLatch, CompletableFuture, Awaitility hoặc testcontainers wait strategies theo công cụ của dự án.

### 20.6. Quy tắc JUnit cleanup

- Mỗi test dùng **event IDs unique** hoặc vhost/queue namespace riêng; test không phụ thuộc thứ tự.
- Reset proxies/toxics trong `@AfterEach`, kể cả khi assertion fail.
- Close Java connections/channels đúng lifecycle; dừng worker executor và join.
- Database cleanup chỉ xóa **test rows trong schema lab**, không chạy `TRUNCATE CASCADE` trên DB dùng chung.
- Thu lại stdout/stderr/logs/traces khi fail; không log credentials hoặc payload PII.
- Đặt bounded timeouts: test không được block vô hạn trên `waitForConfirmsOrDie()`/`CountDownLatch.await()`.
- Nếu test thực sự cần 3-node quorum cluster, dùng môi trường được provision riêng, không reuse one-node Compose mà kết luận về failover.

## 21. Outbox dispatcher: từ pseudocode sang retry bền vững

### 21.1. Vì sao một `ConcurrentHashMap` chưa đủ?

Ví dụ `ConfirmingLabPublisher` dùng map in-memory cho một process. Nếu process chết cùng network lúc publish:

- Map outstanding mất.
- Broker có thể đã lưu message.
- App còn không biết attempt đã tới đâu nếu không có outbox DB.
- Restart mà lấy eventId mới sẽ mất khả năng dedupe.
- Chỉ auto-reconnect không đồng nghĩa mọi publish cũ được thư viện phát lại.

**Cần persistent outbox và attempt records/lease** để phục hồi state sau app crash.

### 21.2. Bổ sung lease và attemptId

```sql
-- Chỉ chạy trên DB lab đã tạo trong mục 5.
ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS lease_until TIMESTAMPTZ;

ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS last_attempt_id VARCHAR(80);

ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS last_error VARCHAR(250);
```

Một outbox worker claim tối đa 50 events:

```sql
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE state IN ('PENDING', 'UNKNOWN')
       OR (state = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET state = 'IN_FLIGHT',
    attempt_count = attempt_count + 1,
    lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.event_id, o.payload_json, o.attempt_count;
```

**Production cần thêm:** transaction bao trùm claim, lease owner/version, jitter/backoff, retry limit, dead-letter/manual intervention và tránh lock contention. Sau claim, mỗi publish attempt có `attemptId` riêng gắn với `last_attempt_id`; DB update confirm phải check đúng attempt/lease generation.

### 21.3. Ghi attempt outcome có fencing

```sql
-- Ví dụ: update chỉ khi callback khớp attempt đang sở hữu row.
UPDATE outbox_events
SET state = 'CONFIRMED',
    lease_until = NULL,
    updated_at = now(),
    last_error = NULL
WHERE event_id = :event_id
  AND last_attempt_id = :attempt_id
  AND state = 'IN_FLIGHT';
```

Với `UNKNOWN`, `RETURNED`, `NEGATIVE` có bản ghi audit riêng để phân biệt retry reason. Nếu callback **muộn** của attempt A1 tới sau khi A2 đã claim, không cho A1 đè state của A2; nhưng vẫn lưu evidence rằng A1 có thể đã confirm. Business reconciliation phải được thiết kế khi nhiều attempts của một eventId có thể được broker nhận.

Không cập nhật `state='CONFIRMED'` chỉ vì `channel.basicPublish(...)` return, vì điều đó là sai semantics.

### 21.4. Vì sao không nhất thiết retry mọi `RETURNED`?

`RETURNED` thường là topology/routing bug hoặc policy mismatch, không phải transient network issue. Retry nhanh cùng routing key có thể gây vòng lặp vô dụng. Đưa event vào trạng thái `NEEDS_ROUTING_FIX`, alert owner, sửa exchange/binding rồi replay có kiểm soát. Với broker `NACK` hoặc `UNKNOWN`, dùng capped exponential backoff, DLQ/manual intervention khi vượt SLA.

### 21.5. Outbox retention

Nếu outbox được dọn **ngay** sau broker confirm, nhưng toàn bộ RabbitMQ cluster message data sau đó bị mất trước khi consumer DB commit, có thể không còn nguồn để replay. Vì vậy giữ event journal/archive theo business RPO/retention requirements hoặc dùng một source of truth khác. Đừng nhầm `producer CONFIRMED` với `consumer DB COMMITTED`.

## 22. Ma trận kiểm thử 60 tình huống

### 22.1. Publisher — 15 trường hợp

| ID | Injection / điều kiện | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| PUB-01 | Normal persistent publish → durable queue | Confirm ACK, no return |
| PUB-02 | Publish exchange tồn tại nhưng no binding, `mandatory=true` | Basic.return NO_ROUTE, confirm có thể ACK |
| PUB-03 | No binding, `mandatory=false` | Có thể confirm ACK nhưng message bị drop/unroutable |
| PUB-04 | Exchange không tồn tại | Channel-level error; không nhầm NO_ROUTE |
| PUB-05 | Disable proxy trước newConnection | Initial connection fails, outbox còn pending |
| PUB-06 | TCP cắt giữa `basicPublish` | UNKNOWN, không suy lost/success |
| PUB-07 | Broker nhận E, downstream confirm delay | Consumer nhận E nhưng publisher chưa thấy confirm |
| PUB-08 | Confirm delayed rồi publisher cắt link | UNKNOWN; retry E với same eventId |
| PUB-09 | Retry same eventId sau UNKNOWN | Có thể duplicate deliveries nhưng unique DB effect |
| PUB-10 | Confirm ACK nhận nhưng consumer chưa commit | Outbox evidence khác business completion |
| PUB-11 | Broker protocol NACK thực sự | NEGATIVE, retry policy; không cần force NACK destructive |
| PUB-12 | Spring future `isAck=false` do channel close | Phân biệt client-synthesized NACK vs broker NACK |
| PUB-13 | Confirm callback đến muộn sau deadline | Outbox fencing/attempt history không hỏng |
| PUB-14 | Concurrent publishes trên shared raw Channel | Test phát hiện unsafe interleaving; dùng dedicated channels |
| PUB-15 | Client automatic recovery sau TCP reset | Publish không tự được replay; outbox chịu trách nhiệm |

### 22.2. Consumer — 15 trường hợp

| ID | Injection / điều kiện | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| CON-01 | Manual ACK sau DB commit | Unique effect=1, outstanding về 0 |
| CON-02 | TCP loss trước DB commit, rollback | Redelivery, lần mới commit |
| CON-03 | TCP loss sau DB commit nhưng trước ACK | Redelivery, duplicate skip, effect=1 |
| CON-04 | TCP loss ngay sau ACK write | Có/không redelivery đều hợp lệ, effect=1 |
| CON-05 | Consumer `autoAck=true` rồi crash trước DB | Có nguy cơ mất business event |
| CON-06 | ACK trước DB commit rồi DB fail | Broker có thể không redeliver; anti-pattern |
| CON-07 | Channel đóng khi có Unacked | Broker requeue outstanding |
| CON-08 | Delivery tag từ channel cũ ACK trên channel mới | Sai protocol; cần tag mới từ redelivery |
| CON-09 | Double ACK cùng tag | PRECONDITION_FAILED unknown tag |
| CON-10 | Concurrent worker dùng `basicAck(multiple=true)` | Có thể ACK sớm lower tags, phát hiện bằng test |
| CON-11 | Prefetch cao, DB pool cạn | Unacked tăng, cần backpressure |
| CON-12 | Consumer nack `requeue=false`, DLX hợp lệ | Event đến DLQ |
| CON-13 | Consumer nack `requeue=true` vô hạn | Hot loop; phải bounded retry |
| CON-14 | Event ID đã tồn tại inbox | Skip effect, ACK new delivery |
| CON-15 | Mất ACK khi DB commit chưa rõ | DB transaction outcome phải được xác minh, không ACK mù |

### 22.3. Fault injection/network — 10 trường hợp

| ID | Injection / điều kiện | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| NET-01 | Toggle `pub` only | Consumer link unaffected |
| NET-02 | Toggle `con` only | Publisher confirms unaffected nếu broker healthy |
| NET-03 | Toxic downstream delay `pub` | Confirm/control frames bị chậm; không giả định chỉ confirm |
| NET-04 | Toxic upstream delay `pub` | `basic.publish` đến broker chậm; outcome cần quan sát |
| NET-05 | Toggle cả hai links | Outbox pending, consumer requeues, hệ thống phục hồi |
| NET-06 | Proxy cut nhưng broker chưa detect ngay | Bounded wait/explicit close trong deterministic test |
| NET-07 | Toxiproxy reset in `@AfterEach` | Test không ảnh hưởng test kế tiếp |
| NET-08 | Test có phụ thuộc `sleep` timing | Flaky; dùng barrier/latch và observer |
| NET-09 | Client kết nối bypass proxy | Fault injection không hiệu lực; test phải fail preflight |
| NET-10 | Proxy control API exposed ngoài localhost | Safety/security fail |

### 22.4. Spring AMQP — 10 trường hợp

| ID | Injection / điều kiện | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| SPR-01 | `publisher-confirm-type=correlated` | `CorrelationData` future nhận result |
| SPR-02 | `publisher-returns=true` + mandatory | Return callback/`getReturned()` có NO_ROUTE |
| SPR-03 | Confirm ACK cùng basic.return | Không đánh dấu routed success |
| SPR-04 | `RabbitTemplate.send()` return local | Không tự đánh dấu broker accepted |
| SPR-05 | Future timeout | UNKNOWN, outbox retry; callback có thể đến muộn |
| SPR-06 | Spring AUTO listener thành công | Container ACK sau method return |
| SPR-07 | Spring AUTO + raw manual ACK | Double-settle; chặn |
| SPR-08 | Spring MANUAL ACK sau DB commit | ACK đúng channel một lần |
| SPR-09 | Spring async listener future | Framework completion ACK/NACK; không double ACK |
| SPR-10 | Spring reconnect giữa commit/ACK | Inbox dedupe; channel tags không mang qua recovery |

### 22.5. Quorum/operations — 10 trường hợp

| ID | Injection / điều kiện | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| OPS-01 | Classic durable queue trên one-node broker | Test reliability cục bộ, không suy HA |
| OPS-02 | Quorum 3 members, leader loss | Còn 2/3, leader re-election và retry UNKNOWN |
| OPS-03 | Quorum mất 2 members (chỉ mô phỏng, không inject trên shared cluster) | Thiếu majority, không cố continue writes |
| OPS-04 | RabbitMQ 4.3+ quorum consumer timeout | Consumer cancel/requeue theo supported client |
| OPS-05 | Repeated channel crash và delivery-limit | Check DLQ/failure count, không suy mất message |
| OPS-06 | Broker disk alarm giữa burst | Publishers blocked; sửa capacity/ingress |
| OPS-07 | DLQ missing binding | NACK requeue=false có thể discard; test topology |
| OPS-08 | Outbox lease hết hạn trước confirm muộn | Fencing/attempt correlation vẫn đúng |
| OPS-09 | Test RTO chỉ nhìn Pod Ready | Fail; phải đo business event completion |
| OPS-10 | Recovery state sau all faults cleared | Source IDs reconciled, unique business effects, no stuck backlog |

**Tổng cộng 60 cases** (15 + 15 + 10 + 10 + 10). Bộ regression thật không nhất thiết phải chạy tất cả ở mỗi commit; chia smoke/CI/nightly/chaos drill nhưng không bỏ các test xác nhận tính toàn vẹn cốt lõi.

## 23. Thử nghiệm phải phân biệt *observed* và *inferred*

### 23.1. Các ví dụ kết luận sai

| Điều quan sát | Kết luận sai | Kết luận đúng |
| --- | --- | --- |
| `basicPublish` return | Broker chắc chắn persist | Frames đã gửi vào client path, còn cần confirm |
| Không nhận confirm trong 3 giây | Broker chắc chắn không có message | Kết quả UNKNOWN |
| `confirm ack` | Consumer chắc chắn đã commit DB | Chỉ broker accepted theo queue semantics |
| `confirm ack` + `basic.return` | Event được deliver thành công | Không route được tới queue |
| `basicAck` không throw | Broker chắc chắn nhận ACK | Consumer ACK không có ACK-of-ACK |
| `redelivered=false` | Business eventId hoàn toàn mới | Duplicate publish tạo message mới với cùng eventId |
| `messages_ready=0` | Không còn công việc | Có thể đang Unacked hoặc event chưa publish |
| `messages_unacknowledged=0` | DB đã commit hết | Có thể autoAck, early ACK, timeout/requeue |
| Unique DB row count đủ | Không có duplicate delivery | Dedupe có thể đã skip nhiều attempts |
| Có queue/exchange sau restore | Messages cũ được phục hồi | Definitions-only restore không chứa payloads |
| Connection auto-recovered | Unconfirmed publishes được phát lại | Java Client không tự buffer/retransmit |
| Không có exception trong logs | Không có data gap | Cần reconcile event IDs và business effects |

### 23.2. Nguyên tắc review

**Đo event IDs theo ba kho:**

1. **Nguồn producer**: outbox/journal committed events.
2. **RabbitMQ**: accepts/confirms, queues, DLQ, deliveries/redeliveries.
3. **Consumer business DB**: inbox/unique committed effects.

Không có cách nào dùng chỉ một kho để luôn suy ra trạng thái chính xác của cả ba qua network partitions. Thực nghiệm chỉ thành công khi nhóm học viên giải thích được các giới hạn quan sát, thay vì cố tạo con số duplicate cố định.

## 24. Runbook GameDay từ chuẩn bị đến postflight

### 24.1. Preflight: đủ điều kiện mới inject

1. **Đúng environment:** Docker Compose lab hoặc dedicated RabbitMQ test cluster, không trùng production credentials/endpoints.
2. **Đúng topology:** exchange, bindings, work queue và DLQ có tên/arguments đúng.
3. **Đúng proxies:** producer chỉ tới `pub:8666`, consumer chỉ tới `con:8667`.
4. **Đúng auth:** service user test có `write` tới exchange, `read` queue và scope vhost đúng.
5. **Đúng dữ liệu:** generated event IDs unique, không chứa PII, DB outbox/inbox schema sẵn.
6. **Đúng ACK modes:** publisher confirm mode active, `mandatory=true`; consumer manual ACK, prefetch giới hạn.
7. **Đúng logs:** eventId, attemptId, channel connection/session, confirm/return, delivery tag, DB commit được ghi.
8. **Đúng safety budget:** số events, thời gian fault, retries, disk/RAM và rollback conditions.
9. **Đúng baseline:** không có old toxics, no stale test connections/queues bị hỏng từ lần trước.
10. **Đúng trách nhiệm:** một người điều khiển fault, một người quan sát consumer/DB, một người đánh giá invariants.

### 24.2. Mẫu timeline theo vòng lặp

```text
T0  Baseline: RabbitMQ, PostgreSQL, proxies ready
T1  Outbox event E created, DB committed
T2  Producer AMQP connected, confirm.select active
T3  Inject fault (before publish / after publish / before ACK)
T4  Observe broker queues and independent consumer/DB
T5  Record publisher state CONFIRMED/RETURNED/NEGATIVE/UNKNOWN
T6  Restore proxy or reconnect client
T7  Replay pending/UNKNOWN same eventId with bounded backoff
T8  Consumer idempotent processing/ACK, DLQ triage
T9  Compare outbox IDs vs processed IDs vs business effects
T10 All settled, stop fault injection and capture report
```

Không cần ép mỗi test có đầy đủ mười bước; điểm quan trọng là **đặt mốc quan sát bên ngoài actor đang mất kết nối**, nếu không bạn không biết broker/DB thực sự đã làm gì.

### 24.3. Postflight: bắt buộc xác nhận 5 nhóm

**A — Broker và kết nối**

- RabbitMQ process ổn định, AMQP listeners hoạt động.
- Toxiproxy cả `pub` và `con` đã enabled, không còn toxic.
- Publisher/consumer connections mới đã reconnect, channels không bị 406.
- Resource alarms (disk/memory) không bị bỏ qua.

**B — Publisher**

- Mọi eventId trong outbox được classify đúng, không có `PENDING/UNKNOWN` treo quá deadline được duyệt.
- `RETURNED` có owner/routing fix, không bị đánh dấu `CONFIRMED_ROUTED`.
- Confirm ACK/NACK được correlate bằng `attemptId`, callbacks muộn không overwrite state.
- Publisher không bị retry storm do một network glitch.

**C — Consumer**

- Work queue `Ready/Unacked` đi về ngưỡng ổn định.
- Dedupe count và redeliveries được báo cáo, không biến mất không dấu vết.
- Consumer không gửi ACK trước DB commit.
- DLQ có owner, messageAge và replay plan nếu có records.

**D — Business DB**

- Tập unique `eventId` nguồn và tập processed/effects được đối soát.
- Mỗi business eventId có **tối đa một** side effect.
- Không có eventId đã commit source mà thiếu destination mãi mãi ngoài policy.
- Các event IDs không xử lý được phải có terminal state có owner, không tuyên bố đạt zero-loss.

**E — Evidence và cleanup**

- Lưu kết quả tests (pass/fail), event IDs test, logs/traces, fault timestamps.
- Ghi trường hợp “inconclusive timing” để cải thiện fixture thay vì fake PASS.
- Xóa test toxics, đóng connections, giữ DB evidence đến khi review.
- Nếu muốn reset lab hoàn toàn, xác nhận project volumes **đều thuộc lab**.

### 24.4. SQL kiểm chứng set difference

```sql
-- Events đã commit ở producer nhưng chưa có consumer inbox row:
SELECT o.event_id
FROM outbox_events o
LEFT JOIN processed_events p ON p.event_id = o.event_id
WHERE p.event_id IS NULL
ORDER BY o.event_id;

-- Effects không có corresponding source outbox row (unexpected):
SELECT b.event_id
FROM business_effects b
LEFT JOIN outbox_events o ON o.event_id = b.event_id
WHERE o.event_id IS NULL;

-- Inbox đã commit nhưng thiếu business effect (vi phạm transaction design):
SELECT p.event_id
FROM processed_events p
LEFT JOIN business_effects b ON b.event_id = p.event_id
WHERE b.event_id IS NULL;

-- Rows theo outcome cho incident timeline:
SELECT state, COUNT(*) AS n, MIN(created_at), MAX(updated_at)
FROM outbox_events
GROUP BY state
ORDER BY state;
```

**Diễn giải:** Trong kịch bản chỉ publish một phần events, query missing là expected tạm thời. Sau hết fault và sau recovery deadline, missing phải về 0 hoặc có documented terminal outcome. Trong production thực tế có thể có nhiều business endpoints, archive/retention và inbox workers; điều chỉnh query theo data contract chứ không copy nguyên.

## 25. Troubleshooting: khi kết quả khác dự kiến

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra đúng hướng |
| --- | --- | --- |
| `curl.exe /proxies` không trả JSON | Toxiproxy chưa ready hoặc cổng 8474 bị dùng | `docker compose ps` và logs |
| Tạo proxy bị duplicate name | `pub/con` đã tồn tại từ lần trước | `GET /proxies`; dùng lại hoặc reset chỉ lab |
| Publisher vẫn confirm khi đã disable `pub` | Client kết nối bypass proxy hoặc confirm đã đến trước cut | Connection endpoint, T0-T3 timeline |
| Publisher không kết nối được ngay từ baseline | Proxy chưa tạo, wrong credentials/vhost | Proxy GET, AMQP login, compose config |
| Toxic 60s làm broker disconnect ngay | Heartbeat/control frames cũng bị delay | Dùng short observation window, không suy chỉ confirm bị chặn |
| Consumer không nhận E-201 | Publisher publish chưa tới broker, wrong binding hoặc consumer off | Queue Ready, returns, independent consumer logs |
| Publisher timeout nhưng consumer đã commit E-201 | Đây là expected ambiguous result | Giữ UNKNOWN, retry same eventId |
| Producer confirm ACK mà queue Ready=0 | Consumer đã ACK hoặc message được route nơi khác | DB processed and routing metadata |
| Confirm ACK nhưng consumer chưa nhận | Consumer chưa online/backlog/DB; confirms orthogonal | Queue Ready/Unacked và listener logs |
| Return `NO_ROUTE` dù queue tồn tại | Binding/routing key không match | `list_bindings`; không chỉ `list_queues` |
| Nonexistent exchange, channel 404/406 | Protocol exception khác NO_ROUTE | Broker reply-text, topology declarations |
| Tắt consumer proxy nhưng Unacked chưa requeue | Broker chưa detect dead TCP/channel | Explicit client close trong test, heartbeat/prefetch |
| Lab C không có redelivery | ACK đã được gửi/nhận trước cut hoặc autoAck bật | Gate placement, manual ACK, event timeline |
| Lab F có DB row dù tưởng rollback | Transaction đã commit trước cut, auto-commit bật | DB isolation/connection logs, fixture latch |
| E-301 được xử lý hai lần | Inbox/check và business effect không atomic | Unique constraint + same transaction |
| `processed_events`=1, `business_effects`=0 | Inbox insert và side effect không cùng transaction | Fix DB transaction boundary |
| Có hai publish attempts nhưng deliveries=1 | Một attempt không tới broker hoặc consumer/TTL khác | Confirm/returns, source/queue logs |
| Có hai deliveries nhưng `redelivered=false` cả hai | Hai publish attempts tạo hai messages khác nhau | Dedupe theo eventId, không theo redelivered flag |
| `basicAck` return mà event vẫn requeue | ACK có thể thất lạc khi connection lost | DB idempotency, channel logs |
| Consumer `unknown delivery tag` | Double ACK, ACK sai channel, autoAck mode, `multiple=true` race | Truy lại exact channel/tag |
| Spring `isAck=false` khi connection down | Framework tổng hợp negative result | Xem cause, không gọi broker NACK chắc chắn |
| Spring `getReturned()` null dù routing sai | Mandatory/returns chưa enable hoặc wrong CorrelationData | Validate settings và unique ID |
| Spring listener AUTO vẫn gọi basicAck | Double settlement | Dùng AUTO container ACK hoặc MANUAL, không trộn |
| Worker retry tạo hàng nghìn pending futures | Bounded executor/lease/backoff thiếu | Giới hạn concurrency/prefetch |
| Connection tự phục hồi nhưng outbox rows stuck | Java Client không tự replay publishes | Dispatcher retry/reclaim leases |
| Quorum failover test vẫn còn majority? | Chỉ một member mất; metadata/queue majorities khác | `quorum_status` và cluster status |
| Quorum message sang DLQ sau nhiều crash | Delivery limit kích hoạt | Theo dõi failed/acquired counters, DLQ ownership |
| Disk alarm sau burst | Backlog, outbox replay, quorum logs | Throttle ingress, thêm capacity |
| DB đã có 100 effects nhưng test còn UNKNOWN | Outbox callbacks/leases chưa đối soát | EventId reconciliation, retry/backoff; không mark blind success |
| Compose down -v làm mất bằng chứng | Xóa lab volumes trước khi lưu report | Khôi phục/đánh dấu evidence lost; đổi cleanup workflow |

### 25.1. Lệnh quan sát an toàn trên lab

```bash
docker compose ps
docker compose logs --tail=100 rabbitmq
docker compose logs --tail=100 toxiproxy
docker compose logs --tail=100 postgres

curl.exe -sS http://127.0.0.1:8474/proxies

docker compose exec rabbitmq rabbitmqctl list_queues -p /lab \
  name messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings -p /lab \
  source_name destination_name destination_kind routing_key
```

Đừng lấy payload bằng Management “Get messages” trên queue test đang được consumer xử lý nếu không hiểu requeue/ack behavior; thao tác này có thể tạo side effects tới trạng thái queue và làm nhiễu số đo.

### 25.2. Các lệnh PowerShell-native để điều khiển proxy

Vì nhiều người phát triển Java dùng Windows, ví dụ tương đương không phụ thuộc quoting của `curl.exe`:

```powershell
$base = "http://127.0.0.1:8474"

# Disable pub:
Invoke-RestMethod -Method Patch -Uri "$base/proxies/pub" `
  -ContentType "application/json" `
  -Body (@{ enabled = $false } | ConvertTo-Json -Compress)

# Enable pub:
Invoke-RestMethod -Method Patch -Uri "$base/proxies/pub" `
  -ContentType "application/json" `
  -Body (@{ enabled = $true } | ConvertTo-Json -Compress)

# Xem cả hai proxies:
Invoke-RestMethod -Method Get -Uri "$base/proxies"
```

Trong **PowerShell**, ký tự nối dòng là backtick (được hiển thị trong code block); trong **Bash**, là backslash. Nếu copy ví dụ Bash nhiều dòng vào PowerShell mà không chuyển đổi, command có thể không chạy. Hãy chọn đúng shell để tránh nghĩ “Toxiproxy API lỗi”.

## 26. RPO, RTO và năng lực phục hồi sau mất kết nối

### 26.1. RPO trong bài thực hành

Nếu nguồn producer `outbox_events` còn nguyên, consumer có inbox idempotency và outbox đủ retention:

- Khi broker mất kết nối tạm thời, **business event source** vẫn có thể phục hồi bằng cách publish lại cùng `eventId`.
- Đây là khả năng của **toàn bộ kiến trúc**, không phải chỉ nhờ publisher confirms hay RabbitMQ durability.
- Nếu source database/outbox cũng mất và không có backup/journal khác, không thể tự tuyên bố zero data loss.
- Nếu outbox bị xóa ngay sau publisher confirm nhưng broker data mất trước consumer DB commit, có thể không còn nguồn replay.

Vì vậy đánh giá **RPA** (recovery point achieved) bằng tập `eventId` đã source-commit nhưng không thể khôi phục, thay vì chỉ nhìn lượng message trong RabbitMQ.

### 26.2. RTO không dừng ở cổng AMQP đã mở lại

```text
T0  Fault bắt đầu
T1  Broker/DB còn hoặc đã available
T2  Publisher proxy restore, client reconnect
T3  Consumer proxy restore, client reconnect
T4  All required outbox events confirmed/routed or terminally classified
T5  All required unique event IDs committed at consumer DB
T6  DLQ và lỗi còn lại được triage, business SLO đạt
```

Thời gian khôi phục thực (**RTA**) nên đo tới **T5/T6**, không chỉ T2. Client reconnect sau 1 giây nhưng outbox backlog 10.000 events mất 3 phút để xử lý thì business recovery không phải 1 giây.

### 26.3. Ước lượng tải replay

Giả sử trong lúc broker không nhận connections:

- Producer tạo **200 events/s**;
- Outage kéo dài **60 giây**;
- Payload trung bình **2 KiB**;
- Có nguồn outbox giữ events bền vững.

```text
Events cần replay ≈ 200 × 60 = 12.000 events
Payload thô      ≈ 12.000 × 2 KiB = 24.000 KiB ≈ 23,4 MiB

Nếu ghi vào quorum queue 3 members:
  Replica payload writes tương đương cỡ ~70 MiB ở cả ba members
  (chưa kể Raft metadata/log/index, retry, dead-letter, memory,
   regular traffic hoặc network replication overhead).
```

Đây chỉ là **ước lượng capacity sơ bộ**, không phải disk footprint đã đo. Giới hạn replay rate để không biến phục hồi mạng thành RabbitMQ disk alarm, DB saturation hoặc consumer retry storm.

### 26.4. Những thước đo quan trọng

| Metric | Vì sao đo |
| --- | --- |
| Publisher confirm p95/p99 | Broker acceptance latency, tăng sau fault |
| `UNKNOWN` outbox age | Phát hiện retry/reconciliation đang kẹt |
| Outbox pending/lease-expired count | Worker dead hoặc callback lost |
| Connection/channel reopen | Chẩn đoán recovery storm |
| Queue Ready/Unacked age/count | Backlog và consumer in-flight |
| Consumer processing p95/DB transaction p95 | Bottleneck downstream |
| Redeliveries/duplicate skips | At-least-once behavior sau disconnect |
| DLQ age/count | Poison/retry failures cần owner |
| Unique processed event IDs/s | Business throughput thực |
| Fault start→business caught-up | RTA chính xác của GameDay |

Không đưa mỗi `eventId` hoặc deliveryTag thành Prometheus label; các khóa này có cardinality cao. Đưa vào structured logs có privacy policy khi cần tra cứu một event.

## 27. Checklist nghiệm thu bài thực hành

### 27.1. Môi trường và an toàn

- [ ] Toxiproxy control API chỉ bind localhost/lab network.
- [ ] Producer đi qua `pub`, consumer qua `con`, không bypass.
- [ ] RabbitMQ, PostgreSQL, exchange, bindings, queues, DLX và DLQ đúng scope.
- [ ] Không dùng production credentials, business payload hoặc PII.
- [ ] Có source journal/outbox lưu unique `eventId`.
- [ ] Có controlled test hooks/latches tại commit/ACK.
- [ ] Có stop conditions về disk, CPU, retries và blast radius.
- [ ] Mọi test có deadline, cleanup và evidence.

### 27.2. Publisher

- [ ] Bật `confirmSelect`/correlated confirms.
- [ ] Persistent messages + durable queue, hiểu phạm vi guarantee.
- [ ] Bật `mandatory` và xử lý `basic.return` ngoài confirm.
- [ ] Correlate `publishSeqNo`, `attemptId` và stable `eventId`.
- [ ] `basicPublish` return không bị coi là broker ACK.
- [ ] Timeout/TCP reset trước confirm được ghi là `UNKNOWN`.
- [ ] Retry same eventId, new attemptId, bounded backoff.
- [ ] Late callbacks/lease expiration không phá event state.
- [ ] Không publish lại trực tiếp từ raw Java I/O callback.
- [ ] Spring `CorrelationData.getReturned()` được kiểm tra trước routed success.
- [ ] Không đánh đồng framework-negative result với protocol broker NACK.

### 27.3. Consumer

- [ ] `autoAck=false` với Java Client manual consumer.
- [ ] Spring AUTO và MANUAL có một ACK owner duy nhất.
- [ ] DB commit trước consumer ACK.
- [ ] Inbox unique eventId và business effect cùng DB transaction.
- [ ] Redelivery sau mất connection không double-apply.
- [ ] ACK đúng delivery tag/channel và không dùng tag cũ sau reconnect.
- [ ] Không batch-ACK lower tags chưa hoàn tất khi dùng worker pool.
- [ ] Có bounded retry/backoff và DLQ cho poison message.
- [ ] Prefetch/concurrency phù hợp DB pool, không gây Unacked vô hạn.
- [ ] `redelivered` flag không thay business dedupe.

### 27.4. Kết quả từng lab

- [ ] **Lab A:** ba events baseline đã confirm, commit và ACK.
- [ ] **Lab B:** broker nhận E-201 nhưng publisher chưa quan sát confirm, retry same eventId không double effect.
- [ ] **Lab C:** E-301 commit trước ACK lost, redelivery nhưng effect vẫn một lần.
- [ ] **Lab D:** `basic.return NO_ROUTE + confirm ACK` được phân loại RETURNED.
- [ ] **Lab E:** initial connection failure không bị nhầm với post-publish ambiguity.
- [ ] **Lab F:** lỗi trước DB commit rollback, redelivery mới commit lần đầu.
- [ ] **Lab G:** 100 unique event IDs được đối soát dưới mạng chập chờn.
- [ ] **Lab H:** phân biệt producer NACK/consumer NACK/DLQ; poison không hot loop.
- [ ] **Mở rộng quorum:** xác nhận 3 members/majority/leader health nếu có test failover.

### 27.5. Postflight

- [ ] Proxies bật lại, toxics được dọn.
- [ ] Không còn source eventId mất không giải thích được.
- [ ] Mỗi business eventId có tối đa một side effect committed.
- [ ] Pending/UNKNOWN outbox được reconcile hoặc có terminal state owner.
- [ ] Work queue Ready/Unacked và DLQ age trở về ngưỡng được duyệt.
- [ ] Publisher confirms, consumer ACK, retries, client reconnects có evidence.
- [ ] Report có RPA/RTA, quan sát thực tế, test failures và hành động cải tiến.
- [ ] Không xóa Compose volumes trước khi hoàn thành review.

## 28. Câu hỏi tự kiểm tra có đáp án

1. **Publisher confirm chứng minh consumer đã commit DB chưa?** — Chưa; confirm chỉ xác nhận broker chấp nhận publish theo semantics.
2. **Consumer ACK có thông báo cho publisher không?** — Không; hai cơ chế độc lập.
3. **`basicPublish` return có nghĩa chắc broker đã lưu message không?** — Không.
4. **Publish chưa thấy confirm sau mất TCP nên coi failed?** — Không; outcome `UNKNOWN`.
5. **Vì sao retry `UNKNOWN` có thể tạo duplicate?** — Broker có thể đã nhận message, chỉ confirm bị mất.
6. **Cách chống duplicate business side effect?** — Stable `eventId` + inbox unique constraint + transaction.
7. **Tại sao cần `attemptId` ngoài `eventId`?** — Correlate từng lần publish trong khi event identity giữ nguyên qua retry.
8. **Publisher confirm `ack` nhưng `basic.return` xảy ra nghĩa gì?** — Exchange không route tới queue theo `mandatory`; không phải routed success.
9. **`mandatory=false` với unroutable message có thể cho confirm ACK không?** — Có, nhưng message bị drop.
10. **Bật confirms bằng Java API nào?** — `channel.confirmSelect()` trên publisher channel.
11. **Publisher sequence number lấy lúc nào?** — `getNextPublishSeqNo()` trước `basicPublish`.
12. **Các producer threads nên dùng chung một raw Channel không?** — Không, nên có owner/channel riêng hoặc leased pool.
13. **Java Client automatic recovery có tự replay mọi unconfirmed publish không?** — Không; application phải quản lý outbox và retry.
14. **Initial `newConnection` fail có tự kích hoạt recovery của connection chưa tồn tại không?** — Không.
15. **Consumer ACK nên gửi trước hay sau DB commit?** — Sau commit.
16. **Mất consumer connection khi delivery Unacked làm gì?** — Broker requeue delivery sau khi xác định close/loss.
17. **DB commit rồi ACK bị mất thì sẽ thế nào?** — Có thể redelivery; inbox phải skip side effect.
18. **ACK gửi đi mà TCP mất ngay có chắc broker đã nhận không?** — Không; consumer không có ACK-of-ACK.
19. **Vì sao test variant sau ACK write không được assert redelivery luôn xảy ra?** — ACK có thể đã đến broker trước khi disconnect.
20. **Delivery tag có phải `eventId` không?** — Không, nó chỉ có ý nghĩa trên channel nhận delivery.
21. **Redelivery luôn có `redelivered=true` khi cùng business eventId xuất hiện lần thứ hai?** — Không; duplicate publish tạo message mới có thể `redelivered=false`.
22. **Tại sao dùng hai proxies?** — Fault độc lập phía publisher và consumer.
23. **`downstream` trong Toxiproxy là hướng nào?** — Broker/server → client.
24. **Delay downstream chỉ ảnh hưởng confirm frames?** — Không, còn ảnh hưởng control frames/heartbeats.
25. **Vì sao cần latch trước consumer ACK?** — Để tạo cửa sổ lỗi xác định thay vì sleep/timing ngẫu nhiên.
26. **Cách kiểm tra broker đã nhận event dù publisher không thấy confirm?** — Observer/consumer độc lập qua proxy khác và DB/eventId evidence.
27. **Một câu `messages_ready=0` có chứng minh mọi event đã xử lý không?** — Không, cần kiểm tra Unacked và source/DB states.
28. **Transaction inbox và business effect cần ở đâu?** — Cùng DB transaction.
29. **Nếu inbox insert commit nhưng effect fail sau đó thì sao?** — Có nguy cơ lost side effect; phải rollback atomic.
30. **Nếu consumer DB fail, có nên ACK như thành công không?** — Không.
31. **`basicNack(tag,false,false)` sẽ luôn đưa DLQ sao?** — Không; cần DLX/binding phù hợp, nếu không có thể discard.
32. **RabbitMQ quorum queue single-member có HA node failure không?** — Không.
33. **Quorum queue ba members chịu mất mấy members khi majority 2/3?** — Thường một.
34. **RabbitMQ 4.3+ timeout của quorum consumer có thể làm gì?** — Cancel consumer nếu hỗ trợ, hoặc channel close trong trường hợp tương ứng, rồi redeliver.
35. **Spring `AcknowledgeMode.AUTO` có phải broker autoAck=true?** — Không; Spring container ACK khi listener thành công.
36. **Spring MANUAL listener nên nhận gì?** — Channel đúng delivery và `AmqpHeaders.DELIVERY_TAG`.
37. **Spring `CorrelationData.getFuture()` để làm gì?** — Nhận confirm outcome cho publish attempt.
38. **Spring confirm future fail có luôn là broker protocol NACK không?** — Không, framework có thể tổng hợp khi connection đóng.
39. **RTO của test kết thúc khi RabbitMQ mở TCP port?** — Không; khi unique business events đã xử lý và SLO ổn.
40. **Tiêu chí pass chính của toàn bài?** — Mọi event nguồn thuộc phạm vi được xử lý hoặc terminally classified, không double business effects dù có retries/redeliveries.

## 29. Tóm tắt

Thực nghiệm cho thấy **publisher confirm** và **consumer ACK** chỉ làm giảm bất định trên từng đoạn của một hệ thống phân tán; chúng không tạo atomic transaction xuyên suốt database và broker.

- **Publisher gặp lỗi mạng quanh confirm:** nếu không thấy confirm, trạng thái là **UNKNOWN**, không phải chắc chắn failed. Retry cùng `eventId` có thể duplicate, nên phải có outbox và idempotency.
- **Consumer gặp lỗi mạng quanh ACK:** nếu DB commit trước ACK mà connection rơi, broker có thể redeliver. Consumer inbox/unique constraint ngăn xử lý nghiệp vụ lặp lại.
- **`mandatory` và returns:** confirm ACK vẫn có thể đi kèm `NO_ROUTE`, vì thế cần kiểm tra **cả confirm lẫn return** khi yêu cầu routing.
- **Java Client/Spring AMQP:** quản lý channels/ACK owner đúng, không coi auto-reconnect là tự replay publish, không ACK trước DB commit.
- **Toxiproxy/JUnit fault injection:** tạo các thời điểm quan sát cụ thể và assert **bất biến dữ liệu**, không ép kết quả phụ thuộc network timing thành một kết luận cố định.
- **Quorum và vận hành:** majority/leader failover giúp HA trong phạm vi cluster, nhưng không thay source events, outbox retention, DLQ policy, backup hoặc business reconciliation.

**Một hệ thống đáng tin cậy không nhất thiết “chỉ giao message đúng một lần”; nó phải chứng minh dù message có thể được gửi/giao lại, các side effects nghiệp vụ cần thiết vẫn được thực hiện đúng và có thể kiểm toán.**

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): hai chiều ACK độc lập, timing, mandatory returns, requeue/redelivery, publisher confirm semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): khi TCP mất, retransmit unconfirmed messages, duplicates và idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, routing, mandatory flag, publisher reliability.
- [RabbitMQ — Tutorial 7 (Java Publisher Confirms)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): confirmSelect, waitForConfirms, async callbacks, publish sequence mapping.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection/channel recovery, no publish buffering, channel thread safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): manual ACK, consumer timeout, cancellation and 4.3+ quorum-specific behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum durability, majority, delivery-limit, dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack, DLX routing và data safety.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identity, availability, networking và cluster recovery.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue Ready/Unacked, node/connection metrics, diagnostics.
- [Spring AMQP — AmqpTemplate (Publisher Confirms/Returns)](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, returns, ACK/NACK callback.
- [Spring AMQP — Asynchronous Listener Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): MANUAL acknowledgement semantics with async completion.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): AUTO/MANUAL/NONE, prefetch/concurrency/requeue.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): connection properties, listener configuration, confirms/returns.
- [Shopify — Toxiproxy](https://github.com/Shopify/toxiproxy): HTTP API, proxy enabled, one-way latency toxics, upstream/downstream semantics.
- [Testcontainers — Toxiproxy Module](https://testcontainers.com/modules/toxiproxy/): Java test network fault injection tooling.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): lifecycle, timeouts, assertions và integration tests.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locks, transaction semantics.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints/`ON CONFLICT` for consumer inbox dedupe.











