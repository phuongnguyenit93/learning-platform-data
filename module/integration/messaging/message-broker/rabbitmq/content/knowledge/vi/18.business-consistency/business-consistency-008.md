# Bảo toàn thứ tự theo thực thể khi phát sự kiện từ outbox

Hãy tưởng tượng một dịch vụ Đơn hàng phát các sự kiện theo thứ tự nghiệp vụ:

```text
Order(order-42):
  E1 = OrderCreated           (sequence = 1)
  E2 = PaymentAuthorized      (sequence = 2)
  E3 = OrderPacked            (sequence = 3)
  E4 = OrderShipped           (sequence = 4)
```

Service Billing và Shipping cần quan sát cùng một đơn hàng theo thứ tự E1 → E2 → E3 → E4; nhưng các đơn hàng khác nhau có thể tiến triển đồng thời. Một thiết kế thông dụng là lưu business state và **transactional outbox** trong cùng database transaction, sau đó chạy một relay để publish outbox events lên RabbitMQ.

Tuy nhiên, nếu hai relay instances cùng đọc bảng outbox bằng `ORDER BY created_at LIMIT 100 FOR UPDATE SKIP LOCKED`, relay A có thể giữ E1 trong khi relay B lấy E2, publish thành công E2 trước E1. Cả hai event vẫn được lưu đúng trong DB, cả hai lần publish có thể nhận publisher confirm ACK, **nhưng thứ tự quan sát ở phía subscriber đã sai**.

Bài thuộc chương **Nhất quán nghiệp vụ**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng tới xây hệ thống RabbitMQ bất đồng bộ với exchange, queue, binding và routing trong Java/Spring AMQP; thực hành publisher confirms, consumer ACK, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Ở đây, mục tiêu là **bảo toàn thứ tự theo cùng một thực thể/aggregate xuyên qua các bước ghi DB → lưu outbox → relay → RabbitMQ → consumer commit**, không nhầm với việc thiết lập một thứ tự toàn cục cho mọi message.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa đúng **thứ tự sự kiện theo thực thể** và phân biệt thứ tự transaction commit, outbox row, publish, enqueue, delivery và business commit.
2. Tạo `eventSequence` tăng đơn điệu, **không có lỗ hổng giữa các event cần phát**, bằng transaction bảo vệ aggregate.
3. Lưu business mutation và outbox event **nguyên tử trong cùng DB transaction**; giải thích lý do không dùng `created_at`, UUID hay global ID để suy thứ tự commit.
4. Chỉ ra vì sao `ORDER BY` kết hợp `FOR UPDATE SKIP LOCKED` **không đủ** khi nhiều relay cùng tranh event của một aggregate.
5. Thiết kế **per-aggregate cursor/lease/fencing** hoặc fixed partition ownership để chỉ một relay điều phối các event của cùng khóa ở một thời điểm.
6. Chỉ advance cursor sau **publisher confirm ACK và kiểm tra returned/unroutable**; xử lý ACK mất, NACK, timeout, reconnect và duplicate.
7. Dùng **routing key theo aggregateId** và queue partitions phù hợp để tránh consumer cạnh tranh làm đảo thứ tự xử lý.
8. Áp dụng **consumer idempotency + expected sequence gate** để chặn side effect nếu E3 đến khi E2 chưa commit.
9. Viết minh họa PostgreSQL, RabbitMQ Java Client và Spring AMQP, cùng runbook, bài lab và các chỉ số đo tính nhất quán end-to-end.

## 2. Hợp đồng đúng: thứ tự của một aggregate, không phải toàn bộ hệ thống

Giả sử hai orders độc lập:

```text
Order A: A1 -> A2 -> A3
Order B: B1 -> B2 -> B3
```

Ta cần:

\[
\operatorname{apply}(A_1)<\operatorname{apply}(A_2)<\operatorname{apply}(A_3)
\]

và tương tự cho B; **không cần** A1 trước B1 hay A3 trước B2. Ký hiệu `apply` nghĩa là **commit side effect nghiệp vụ hợp lệ tại subscriber**, không chỉ log “received”.

### Những tầng thứ tự khác nhau

| Tầng | Sự kiện “đúng thứ tự” nghĩa là gì? | Tình huống làm sai |
| --- | --- | --- |
| **Business mutation** | Lần thay đổi của cùng aggregate được tuần tự hóa | Hai transaction cùng đọc version cũ rồi ghi đè |
| **Event sequence** | E1, E2, E3 có sequence 1, 2, 3 | Dùng sequence toàn cục/DB timestamp hoặc có transaction bỏ sót event |
| **Outbox persistence** | Business state và event cùng commit | Ghi business DB trước rồi publish hoặc insert outbox ở transaction khác |
| **Relay selection** | E1 được chọn và hoàn tất publish hợp lệ trước E2 | Nhiều pollers dùng `SKIP LOCKED` bỏ qua E1 đang lock |
| **RabbitMQ routing** | E1, E2 của cùng khóa vào cùng ordering lane | Hash sai key/đổi số partitions/khác routing version |
| **Queue delivery** | Broker lấy message theo thứ tự dự kiến | Nhiều channels/publishers, priority, retry, requeue |
| **Consumer execution** | Không commit E2 trước E1 | Nhiều competing consumers, async threads, delayed retry |
| **Subscriber DB** | `lastAppliedSequence` chỉ tăng từ k lên k+1 | Consumer không kiểm tra version hoặc ACK sớm |

**Kết luận:** transactional outbox là **nền tảng atomic write**, không phải cơ chế đảm bảo mọi tầng thứ tự. Cần một **chuỗi bất biến được thực thi từ producer đến subscriber**.

### “Thực thể” nên được hiểu thế nào?

- Một đơn hàng: `(tenantId, "Order", orderId)`.
- Một tài khoản: `(tenantId, "Account", accountId)`.
- Một saga: `(tenantId, "Saga", sagaId)`.
- Một thiết bị: `(tenantId, "Device", deviceId)`.

Không dùng `eventId` để làm khóa tuần tự: mỗi sự kiện thường có event ID mới, nên chúng sẽ bị phân tán ngẫu nhiên. Với multi-tenant, `order-42` ở hai tenant có thể là hai thực thể **khác nhau**; tránh gom tất cả chỉ theo `orderId` hoặc làm lộ tenant ID trên routing/log.

## 3. Vì sao outbox không tự bảo đảm ordering?

Transactional outbox xử lý một bài toán **dual write**:

```text
Không an toàn:
  UPDATE orders SET status='PAID' ...;
  COMMIT DB;
  basic.publish(OrderPaid);
  // Process crash giữa COMMIT và publish: DB đã cập nhật,
  // nhưng không có event ở broker.

Với outbox:
  BEGIN;
  UPDATE orders SET status='PAID' ...;
  INSERT INTO outbox_events (..., event_type='OrderPaid', ...);
  COMMIT;
  // Relay có thể gửi lại sau crash.
```

Một relay riêng lấy các bản ghi outbox để publish. Nhưng khi relay chạy nhiều instances, một lệnh `ORDER BY` chỉ sắp các **dòng mà query trả về**, không hứa mọi worker sẽ publish theo đúng thứ tự của **toàn bộ aggregate**.

### Phản ví dụ hai pollers

```mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant A as Relay A
    participant B as Relay B
    participant Q as RabbitMQ queue
    DB-->>A: Claim E1(order-42,seq=1)
    Note over A: Network chậm/await publisher confirm
    DB-->>B: SKIP LOCKED bỏ E1, claim E2(seq=2)
    B->>Q: Publish E2
    Q-->>B: Confirm ACK E2
    A->>Q: Publish E1
    Q-->>A: Confirm ACK E1
    Note over Q: Thứ tự enqueue quan sát: E2, E1
```

**Hai điều đều đúng nhưng vẫn không đủ:** E1 có `created_at` nhỏ hơn E2; mỗi relay đều dùng `ORDER BY created_at`. `SKIP LOCKED` chính là cho phép bỏ qua hàng bị khóa, nên nó không đưa ra hợp đồng về thứ tự theo aggregate.

### Những cách sắp thứ tự dễ sai

| Cách sắp | Vì sao không đủ? |
| --- | --- |
| `ORDER BY created_at` | Clock/timestamp không phải commit order, hai transaction có thể dùng timestamp trùng nhau |
| `ORDER BY outbox_id` kiểu UUID | UUID ngẫu nhiên không có ý nghĩa thứ tự business |
| `ORDER BY BIGSERIAL id` toàn cục | ID có thể được cấp trước khi transaction commit, transaction commit theo thứ tự khác |
| `ORDER BY aggregateVersion` nhưng nhiều pollers | Một poller khác vẫn có thể publish version sau trước version trước |
| Một exchange direct với cùng routing key | Exchange route đúng queue, nhưng **thứ tự publish đầu vào đã sai** |
| Một consumer với `prefetch=1` | Consumer xử lý tuần tự **thứ tự queue đang có**, không sửa được E2 đến trước E1 |
| Publisher confirms bật cho mọi channel | Xác nhận kết quả gửi trên từng attempt, không tự điều phối thứ tự giữa channels |

## 4. Định nghĩa sequence event theo thực thể

Mỗi event cần ít nhất:

```json
{
  "eventId": "a01c3f23-11d7-4502-b117-516b03ad11ea",
  "aggregateType": "Order",
  "aggregateId": "order-42",
  "tenantId": "tenant-a",
  "eventSequence": 3,
  "aggregateVersion": 7,
  "eventType": "OrderPacked",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:30:00Z"
}
```

**Phân biệt `eventSequence` và `aggregateVersion`:** không phải mọi update business đều tạo một public event. Ví dụ aggregate version 5 thay đổi một trường nội bộ **không phát event**; eventSequence vẫn phải tăng liên tục giữa các **event bắt buộc được relay**. Nếu hệ thống lấy aggregateVersion 5, 7, 10 làm eventSequence rồi consumer đòi `k+1`, nó sẽ tưởng nhầm đang thiếu events.

Hai lựa chọn hợp lệ:

1. Mỗi mutation luôn phát **đúng một event** và aggregateVersion tăng đúng một lần tương ứng → có thể dùng aggregateVersion làm sequence sau khi ràng buộc này được chứng minh.
2. Không phải mutation nào cũng phát, hoặc một mutation tạo nhiều events → dùng **`eventSequence` riêng**, cấp và lưu atomically trong aggregate transaction.

**Không lấy clock của JVM, `System.currentTimeMillis`, timestamp insert hoặc distributed UUID làm số thứ tự nghiệp vụ**. Cần một thao tác update/version có tính nguyên tử ở **nguồn sự thật**.

### Kiểu version nào thích hợp?

- **Monotonic liên tục** với từng `(tenant,aggregateType,aggregateId)`: 1, 2, 3... cho mỗi event cần phát.
- Không tái sử dụng sequence cho hai business events khác nhau.
- Dùng kiểu số đủ lớn (`BIGINT`), có unique constraints ở DB.
- Nếu thực thể bị xóa rồi tạo lại cùng ID, cần **generation/epoch** hoặc namespace ID khác để tránh nhầm event cũ và event mới.
- Nếu event **nhiều lần đổi schema**, giữ `schemaVersion` riêng; không dùng schemaVersion làm eventSequence.

## 5. Transactional outbox và cursor theo aggregate: schema PostgreSQL

Đây là thiết kế minh họa trên PostgreSQL. Các câu SQL có thể được điều chỉnh cho database khác, nhưng **hợp đồng transaction và thứ tự** phải giữ nguyên.

```sql
CREATE TABLE orders (
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    state            TEXT NOT NULL,
    version          BIGINT NOT NULL DEFAULT 0,
    event_sequence   BIGINT NOT NULL DEFAULT 0,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type       TEXT NOT NULL,
    schema_version   INTEGER NOT NULL,
    payload          JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    publish_status   TEXT NOT NULL DEFAULT 'PENDING',
    published_at     TIMESTAMPTZ,
    CONSTRAINT uq_outbox_aggregate_seq
        UNIQUE (tenant_id, aggregate_type, aggregate_id, event_sequence),
    CONSTRAINT ck_outbox_sequence_positive CHECK (event_sequence > 0)
);

CREATE INDEX ix_outbox_pending
    ON outbox_events (publish_status, tenant_id, aggregate_type,
                      aggregate_id, event_sequence);

CREATE TABLE outbox_dispatch_cursor (
    tenant_id             TEXT NOT NULL,
    aggregate_type        TEXT NOT NULL,
    aggregate_id          TEXT NOT NULL,
    last_confirmed_seq    BIGINT NOT NULL DEFAULT 0,
    lease_owner           TEXT,
    lease_epoch           BIGINT NOT NULL DEFAULT 0,
    lease_until           TIMESTAMPTZ,
    routing_version       INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, aggregate_type, aggregate_id)
);
```

**Ràng buộc quan trọng:** `last_confirmed_seq` là sequence đã được relay **ghi nhận bằng bằng chứng publish**, **không phải** sequence subscriber đã commit nghiệp vụ. Không nên đặt tên `lastAppliedVersion` cho cursor này vì sẽ gây nhầm lẫn giữa broker confirm và business commit.

Mỗi aggregate phải có một cursor với `last_confirmed_seq=0` (hoặc checkpoint khởi tạo có chứng cứ nếu migration). Nếu chưa tạo cursor và một poller tự quét `outbox_events` không qua cursor, cơ chế bảo vệ bị bỏ qua.

### Một transaction tạo event theo đúng thứ tự

```sql
BEGIN;

-- Lock chính aggregate row, không khóa toàn bộ orders table.
SELECT version, event_sequence, state
FROM orders
WHERE tenant_id = 'tenant-a' AND order_id = 'order-42'
FOR UPDATE;

-- Ứng dụng kiểm tra chuyển trạng thái hợp lệ và tính newSequence.
UPDATE orders
SET state = 'PAID',
    version = version + 1,
    event_sequence = event_sequence + 1,
    updated_at = now()
WHERE tenant_id = 'tenant-a' AND order_id = 'order-42'
RETURNING version, event_sequence;

-- Ở ví dụ, giả sử UPDATE trả về version=7, event_sequence=3.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_type, aggregate_id,
    event_sequence, aggregate_version, event_type,
    schema_version, payload
)
VALUES (
    'a01c3f23-11d7-4502-b117-516b03ad11ea',
    'tenant-a', 'Order', 'order-42',
    3, 7, 'PaymentAuthorized', 1,
    '{"eventId":"a01c3f23-11d7-4502-b117-516b03ad11ea",
      "aggregateId":"order-42","eventSequence":3,
      "eventType":"PaymentAuthorized"}'::jsonb
);

INSERT INTO outbox_dispatch_cursor (
    tenant_id, aggregate_type, aggregate_id, last_confirmed_seq)
VALUES ('tenant-a', 'Order', 'order-42', 0)
ON CONFLICT (tenant_id, aggregate_type, aggregate_id) DO NOTHING;

COMMIT;
```

**Không chạy trực tiếp ví dụ với số sequence cố định trên database thật.** Trong ứng dụng, `event_sequence` được đọc/trả về từ thao tác update, rồi bind qua prepared statement trong **cùng transaction**. Các literal 3/7 trong SQL chỉ minh họa output của lần update. Thêm business validation, authorization, optimistic locking hoặc `SELECT FOR UPDATE`; không xây SQL bằng string interpolation từ payload.

Nếu cùng transaction phát **hai events** của một aggregate, ứng dụng cần cấp **hai sequence liên tiếp** và insert hai rows với thứ tự đã định nghĩa, vẫn trong cùng transaction. Nếu transaction rollback, **cả cập nhật state lẫn outbox rows đều rollback** — không được tạo “event không có business commit”.

### Quan hệ giữa lock và commit order

Khi các transaction cùng khóa row `orders(tenant-a, order-42)` bằng `FOR UPDATE`, transaction thứ hai không thể thay đổi cùng row trước khi transaction thứ nhất commit/rollback. Vì vậy thao tác cấp eventSequence cho **cùng aggregate** được tuần tự hóa theo transaction. Hai aggregate khác nhau vẫn có thể cập nhật song song, đúng mục tiêu per-entity ordering.

Với optimistic locking thay `FOR UPDATE`, dùng `UPDATE ... WHERE version = expectedVersion RETURNING ...` và retry toàn bộ transaction nếu không update được row; không cố phát event cho một optimistic update đã thất bại.

## 6. Lỗi phổ biến nhất của nhiều outbox relay workers

Một mẫu code trông có vẻ hợp lý:

```sql
-- ANTI-PATTERN khi cần strict per-aggregate publish order.
BEGIN;
SELECT event_id, aggregate_id, event_sequence
FROM outbox_events
WHERE publish_status = 'PENDING'
ORDER BY created_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
-- Publish từng dòng được chọn, rồi đổi status.
COMMIT;
```

Vấn đề nằm ở chỗ **thứ tự chọn dòng không phải là khóa tuần tự hóa aggregate**. Hai transaction workers có thể chạy như sau:

```text
T0  E1(Order A,seq=1), E2(Order A,seq=2) đã có trong outbox.
T1  Worker W1: lock E1, chưa publish xong.
T2  Worker W2: SELECT ... SKIP LOCKED -> bỏ qua E1.
T3  Worker W2: claim E2 và publish confirm ACK.
T4  Worker W1: publish E1 sau đó.
T5  RabbitMQ có thể enqueue E2 trước E1.
```

**Một queue có FIFO cũng không thể tự sửa thứ tự đầu vào sai**. Nếu client nối tới hai channels/connections khác nhau, RabbitMQ có thể interleave các publishing streams; publisher confirms trên mỗi channel không tự tạo một total ordering giữa hai channels.

### Những cách sửa chưa đầy đủ

- **Chỉ tăng `ORDER BY aggregate_id, event_sequence`:** vẫn cho W2 bỏ qua E1 đang locked.
- **Chỉ thêm `UNIQUE(aggregate_id,event_sequence)`:** tránh event sequence bị trùng, không điều phối relay.
- **Chỉ dùng distributed lock theo instance:** phải xử lý lease expiry và stale publisher.
- **Chỉ hash theo `orderId` vào một queue:** E2 có thể đã được publish trước E1.
- **Chỉ bật Single Active Consumer:** xử lý tuần tự queue order, không bảo đảm queue order đã đúng.
- **Chỉ đợi publisher confirm theo batch:** confirm không tự thay thế cursor per-aggregate.

Muốn giữ thứ tự phát, phải **không cho E2 vượt E1 tại relay**; muốn giữ thứ tự tác động nghiệp vụ, thêm **sequence gate ở subscriber**.

## 7. Cơ chế per-aggregate dispatch cursor

Giả sử `outbox_dispatch_cursor` lưu:

```text
(tenant-a,Order,order-42)
    last_confirmed_seq = 2
    lease_owner        = null
    lease_epoch        = 11
    lease_until        = null

outbox_events:
    E1 seq=1 -> CONFIRMED
    E2 seq=2 -> CONFIRMED
    E3 seq=3 -> PENDING
    E4 seq=4 -> PENDING
```

Relay chỉ được chọn **E3**, vì `E3.sequence == cursor.last_confirmed_seq + 1`. E4 **chưa đủ điều kiện** dù đã commit trong outbox. Khi E3 được confirm và routing đã được xác minh, relay advance cursor từ 2 lên 3; E4 mới trở thành candidate.

### Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: Claim cursor/lease/epoch
    CLAIMED --> PUBLISHING: Publish next eventSequence
    PUBLISHING --> CONFIRMED: Broker confirm ACK, not returned
    PUBLISHING --> RETRY: NACK/RETURNED/UNKNOWN/connection lost
    RETRY --> CLAIMED: Reclaim after lease/retry budget
    CONFIRMED --> ADVANCED: DB transaction CAS cursor + mark event
    ADVANCED --> PENDING: Cho phép sequence kế tiếp
    RETRY --> QUARANTINE: Permanent configuration/data error
    QUARANTINE --> CLAIMED: Manual resolution/replay
```

Đây là **state machine ứng dụng**, không phải trạng thái RabbitMQ có sẵn. `CONFIRMED` ở đây là confirm của **lần publish**: event đã được broker xác nhận theo semantics, **không có nghĩa consumer đã commit**.

### Cấp lease theo cursor, không theo event row

Với PostgreSQL, có thể claim **một cursor cho mỗi aggregate** thay vì dùng `SKIP LOCKED` trên chính các hàng event:

```sql
-- Minh họa: mỗi lần claim nhận một nhóm CURSORS cho các aggregates khác.
-- Dùng thời gian của database để tránh clock lệch giữa workers.
BEGIN;

WITH ready_cursor AS (
    SELECT c.tenant_id, c.aggregate_type, c.aggregate_id
    FROM outbox_dispatch_cursor AS c
    WHERE (c.lease_until IS NULL
           OR c.lease_until <= clock_timestamp())
      AND EXISTS (
          SELECT 1
          FROM outbox_events AS e
          WHERE e.tenant_id = c.tenant_id
            AND e.aggregate_type = c.aggregate_type
            AND e.aggregate_id = c.aggregate_id
            AND e.event_sequence = c.last_confirmed_seq + 1
            AND e.publish_status = 'PENDING'
      )
    ORDER BY c.tenant_id, c.aggregate_type, c.aggregate_id
    LIMIT 10
    FOR UPDATE OF c SKIP LOCKED
)
UPDATE outbox_dispatch_cursor AS c
SET lease_owner = :worker_id,
    lease_epoch = c.lease_epoch + 1,
    lease_until = clock_timestamp() + interval '30 seconds'
FROM ready_cursor AS r
WHERE c.tenant_id = r.tenant_id
  AND c.aggregate_type = r.aggregate_type
  AND c.aggregate_id = r.aggregate_id
RETURNING
    c.tenant_id, c.aggregate_type, c.aggregate_id,
    c.lease_epoch, c.lease_owner, c.lease_until,
    c.routing_version, c.last_confirmed_seq + 1 AS next_event_seq;

COMMIT;
```

`:worker_id` là parameter do driver bind, không phải PostgreSQL literal có thể chạy nguyên văn trong psql. Trong production cần thêm retry schedule, fair scheduling giữa tenants, giới hạn số claims per worker và indexes phù hợp; câu SQL minh họa **invariant claim**, không phải thành phẩm đã benchmark.

**Điểm cốt lõi:** những cursor cùng aggregate bị serialize qua **một row lock**; `SKIP LOCKED` có thể bỏ qua **aggregate đang có owner**, nhưng **không nhảy sang event tiếp theo của chính aggregate ấy**. Trong khi W1 giữ Order A, W2 vẫn có thể nhận Order B, C... và publish song song.

### Sau claim, relay phải làm gì?

1. Đọc `outbox_events` có `event_sequence = next_event_seq` đúng khóa aggregate.
2. Kiểm tra `eventId`/payload/schema đầy đủ; không tự sinh ID mới khi retry.
3. Publish vào exchange/routing key đã xác định với **persistent message**, `mandatory=true` và publisher confirms/returns.
4. Nếu confirm ACK và **không returned**, ghi nhận kết quả publish với transaction **fencing**.
5. Nếu NACK/RETURNED/UNKNOWN, **không advance cursor**; giữ retry state/release lease/đợi lease expiry theo chính sách.
6. Khi retry lại một event UNKNOWN, dùng **cùng event ID/sequence**, chấp nhận broker có thể đã nhận attempt trước.

### Advance cursor và event status trong cùng DB transaction

```sql
BEGIN;

-- Chỉ worker vẫn sở hữu lease/epoch, chưa hết hạn, được advance.
UPDATE outbox_dispatch_cursor
SET last_confirmed_seq = :confirmed_seq,
    lease_owner = NULL,
    lease_until = NULL
WHERE tenant_id = :tenant_id
  AND aggregate_type = :aggregate_type
  AND aggregate_id = :aggregate_id
  AND lease_owner = :worker_id
  AND lease_epoch = :lease_epoch
  AND lease_until > clock_timestamp()
  AND last_confirmed_seq = :confirmed_seq - 1
RETURNING last_confirmed_seq;

-- Nếu UPDATE trên trả về KHÔNG dòng: ROLLBACK, báo stale/lease conflict.
-- Nếu có đúng một dòng, thực hiện trong cùng transaction:
UPDATE outbox_events
SET publish_status = 'CONFIRMED',
    published_at = clock_timestamp()
WHERE tenant_id = :tenant_id
  AND aggregate_type = :aggregate_type
  AND aggregate_id = :aggregate_id
  AND event_sequence = :confirmed_seq
  AND publish_status = 'PENDING';

-- Nếu UPDATE thứ hai không trả đúng một dòng: ROLLBACK,
-- giữ nguyên cursor để đối soát, không tự coi là thành công.
COMMIT;
```

**Không split hai UPDATE thành hai database transactions**: nếu cursor advance rồi event status ghi thất bại, relay có thể bỏ qua event chưa được ghi nhận. Ứng dụng phải kiểm tra row count, commit/rollback như một thao tác logic và xử lý lỗi connection. PostgreSQL có thể dùng CTE hoặc stored procedure để thực thi invariant này atomically.

### Tại sao `lease_epoch` cần thiết?

Khi W1 giữ lease epoch 11, process có thể bị GC pause quá 30 giây. W2 nhận lại lease epoch 12. Nếu W1 tỉnh dậy, một UPDATE chỉ kiểm tra `lease_owner` (hoặc không kiểm tra gì) có thể advance cursor trái phép. **Fencing token `lease_epoch`** ngăn một worker đã lỗi thời **ghi DB state**.

Nhưng có một giới hạn không được che giấu: **RabbitMQ không tự kiểm tra lease epoch từ database**. Một W1 đã stale nhưng chưa bị terminate vẫn có thể gửi `basic.publish`; broker có thể nhận bản E3 cũ sau khi W2 đã gửi E4. Do đó:

- Tắt/đóng channel của lease owner cũ khi phát hiện mất quyền nếu có thể.
- Chỉ permit publish khi lease còn hợp lệ, renew nếu cần xử lý lâu.
- Đảm bảo không có in-flight publish chưa xử lý khi chuyển ownership, hoặc chấp nhận duplicate window.
- Gửi `eventId`, `eventSequence` và `producerEpoch` để điều tra; **không tin epoch do payload truyền như một broker-level fencing mechanism**.
- **Consumer sequence gate và idempotency** là tuyến phòng thủ cuối cho business commit.

### Không giữ DB transaction mở khi gọi RabbitMQ

Tránh làm:

```text
BEGIN; SELECT order FOR UPDATE;
RabbitMQ basic.publish(...);
waitForConfirms(30s);
COMMIT;
```

Giữ DB lock trong suốt thời gian chờ network/confirm khiến business transaction và các orders writers bị chặn, tăng deadlocks, connection pool exhaustion và latency. Đúng hơn: **transaction ngắn để claim lease → publish ngoài transaction → transaction ngắn để CAS/advance**. Cửa sổ giữa hai transaction được quản lý bằng lease/epoch/retry/idempotency, chứ không giả định distributed two-phase commit.

## 8. Có thể dùng partition-owner thay cho mỗi khóa một lease không?

Nếu có hàng triệu aggregate IDs, một row cursor/lease mỗi aggregate có thể gây chi phí indexing/cleanup đáng kể. Một lựa chọn khác là **cố định ownership theo partition**:

```text
partition = stableHash(tenantId + aggregateType + aggregateId) mod N

Partition 0 -> Dispatcher lane 0 (duy nhất owner active)
Partition 1 -> Dispatcher lane 1
...
Partition N-1 -> Dispatcher lane N-1
```

Mỗi lane duy trì queue công việc và **không có hai active publishers cùng lúc cho một lane**; các aggregate khác lane publish song song. Trong một lane, cần bảo đảm E1 trước E2 cho cùng aggregate, còn các aggregate độc lập có thể được interleave.

| Cách | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| **Per-aggregate cursor + lease** | Song song giữa keys, dễ biểu diễn expected sequence | Nhiều cursors/leases, recovery/fairness phức tạp |
| **Fixed partition ownership** | Ít owners hơn, dễ lập topology queue tương ứng | Một hot key có thể chặn lane; rebalancing cần fencing |
| **Một relay instance duy nhất toàn service** | Dễ suy thứ tự nếu code publish tuần tự | Throughput thấp, SPOF logic nếu không có standby |
| **CDC/outbox stream keyed by aggregate** | Có thể tận dụng commit log và partition ordering | Phải xem semantics connector/stream và mapping sang RabbitMQ |

**Chú ý:** nếu chọn ownership theo `hash(key) mod N`, thay N=8 thành N=16 làm một số keys chuyển lane. Trong rolling deployment, old/new dispatchers có thể cùng phát một aggregate sang hai lanes/queues. Cần **routing version, drain/checkpoint và fencing**; không chỉ đổi config rồi restart dần.

### CDC có tự giữ thứ tự RabbitMQ không?

Change Data Capture có thể đọc transaction log theo commit order và dùng aggregate ID làm key khi đưa vào một partitioned stream. Nhưng nếu sau đó có **hai bridge workers** từ stream sang RabbitMQ publish cùng aggregate trên hai channels, thứ tự vẫn có thể sai ở RabbitMQ. Bất biến per-key phải tồn tại xuyên mọi cầu nối.

Đừng nhầm thứ tự của **Kafka partition** (nếu sử dụng Debezium Outbox Event Router) với thứ tự của **RabbitMQ queue**; đây là hai hệ thống và hai quy tắc định tuyến khác nhau. Nếu kiến trúc chỉ có RabbitMQ, vẫn cần thiết kế relay giống mục 7.

## 9. RabbitMQ topology: cùng aggregate vào cùng ordering lane

Giữ đúng outbox publish order vẫn chưa đủ khi events của một aggregate đi vào **nhiều queue có active consumers khác nhau**. Để giữ thứ tự tại subscriber, có thể chia thành một tập partition queues hữu hạn và route theo khóa ổn định:

```mermaid
flowchart LR
    DB[("Order DB + outbox")] --> RELAY["Per-aggregate sequenced relay"]
    RELAY --> H["StableHash(tenant,Order,orderId) mod 8"]
    H --> E["orders.by-key / direct exchange"]
    E -->|"orders.p00"| Q0[("orders.partition.00")]
    E -->|"orders.p01"| Q1[("orders.partition.01")]
    E -->|"orders.p02"| Q2[("orders.partition.02")]
    E -->|"..."| QX[("orders.partition.03..07")]
    Q0 --> C0["Active consumer 00"]
    Q1 --> C1["Active consumer 01"]
    Q2 --> C2["Active consumer 02"]
    QX --> CX["Other partition consumers"]
    C0 --> S[("Subscriber DB / version gate")]
    C1 --> S
    C2 --> S
    CX --> S
```

Mọi event của `(tenant-a, Order, order-42)` dùng cùng **routing version**, cùng hàm hash và cùng số partitions → đi vào **cùng một queue**. Có thể dùng direct exchange với một routing key `orders.pNN` bind vào một queue. **Đừng nhầm exchange type với bảo đảm thứ tự**: direct exchange không tự tuần tự hóa nhiều publisher instances.

### Cần những điều kiện gì ở queue/consumer?

| Yếu tố | Khuyến nghị | Lý do |
| --- | --- | --- |
| **Routing key** | StableHash trên khóa aggregate chuẩn hóa | Không phát tán các version cùng aggregate ra các queues khác nhau |
| **Partition count** | Cố định/phiên bản hóa trong một epoch | Thay `N` có thể chuyển key sang queue khác |
| **Queue type** | Durable; quorum khi cần replication phù hợp | Reliability, không phải phép màu exactly-once |
| **Consumer concurrency** | Một business processing lane tại mỗi partition | Hai consumers xử lý cùng queue có thể commit lệch thứ tự |
| **Single Active Consumer** | `x-single-active-consumer=true` nếu cần standby | Broker chỉ có một active consumer nhận delivery mới trên queue |
| **Prefetch** | `basic.qos(1)` hoặc container prefetch 1 để dễ kiểm chứng | Giảm đồng thời nhiều delivery cùng queue |
| **Async handling** | Không fire-and-forget cùng partition | Callback một consumer vẫn có thể tạo nhiều concurrent side effects |
| **Message priority/requeue** | Không dùng để biểu diễn event sequence | Có thể làm thay đổi effective order |
| **Subscriber DB** | Unique event ID + expected eventSequence | Ngăn đảo thứ tự commit/duplicate cuối cùng |

### Topology Java Client ví dụ 8 partitions

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;

import java.util.Locale;
import java.util.Map;

public final class OrderedEventsTopology {
    public static void declare(Channel channel, int partitions)
            throws java.io.IOException {
        channel.exchangeDeclare(
                "orders.by-key", BuiltinExchangeType.DIRECT, true);

        for (int i = 0; i < partitions; i++) {
            String queue = String.format(
                    Locale.ROOT, "orders.partition.%02d", i);
            String key = String.format(
                    Locale.ROOT, "orders.p%02d", i);

            channel.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "quorum",
                           "x-single-active-consumer", true));
            channel.queueBind(queue, "orders.by-key", key);
        }
    }
}
```

Ví dụ Java 11+ dùng `Map.of`. Cần provision topology trên vhost lab/qua quản trị trước traffic; redeclare queue đã tồn tại với `x-queue-type` hay arguments khác có thể gây `PRECONDITION_FAILED`. Một cụm một-node không thể dùng để chứng minh độ sẵn sàng của replicated quorum khi một node mất.

### Hàm routing phải ổn định đa ngôn ngữ

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;

public final class AggregateRouter {
    private final int partitionCount;

    public AggregateRouter(int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("invalid partitionCount");
        }
        this.partitionCount = partitionCount;
    }

    public String routingKey(
            String tenantId, String aggregateType, String aggregateId) {
        try {
            // Dùng các phần tử có length-prefix để tránh collision do
            // nối chuỗi mơ hồ, ví dụ (ab,c) vs (a,bc).
            String canonical = encode(tenantId) +
                    encode(aggregateType) + encode(aggregateId);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            int hash = ByteBuffer.wrap(digest).getInt();
            int partition = Math.floorMod(hash, partitionCount);
            return String.format(
                    Locale.ROOT, "orders.p%02d", partition);
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private String encode(String value) {
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("key component missing");
        }
        // Length của Java String là UTF-16 code units.
        // Contract cross-language phải ghi rõ cách encode này
        // hoặc đổi sang length theo UTF-8 bytes rồi viết test vectors.
        return value.length() + ":" + value;
    }
}
```

**Lưu ý compatibility:** ví dụ encode length bằng Java `String.length()` (UTF-16 code units), nên service Go/Python cần test vectors để tái tạo chính xác, hoặc thay contract sang UTF-8 byte length. Mọi publisher và outbox relay phải dùng **cùng một hàm hash/canonicalization/routingVersion**. Không dùng `hashCode()` ở ngôn ngữ khác rồi mặc định kết quả giống Java.

## 10. Java Client: phát một outbox event và đợi confirm đúng cách

Đoạn Java sau biểu diễn **một publish attempt** trong một channel dành riêng, **không có message khác outstanding trên channel ấy**. Nó giúp relay phân biệt `CONFIRMED_AND_ROUTED`, `RETURNED`, `NACKED` và `UNKNOWN` trước khi quyết định có advance cursor hay không.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ReturnListener;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OrderedOutboxPublisher {

    public record Event(
            String eventId, String tenantId,
            String aggregateType, String aggregateId,
            long eventSequence, String routingKey, String jsonBody) {}

    public enum Result { CONFIRMED_AND_ROUTED, RETURNED, NACKED }

    public static Result sendOne(Channel channel, Event event)
            throws java.io.IOException,
                   InterruptedException, TimeoutException {

        // Contract: chỉ MỘT publish in-flight trên channel này.
        // confirmSelect phải gọi trước basicPublish.
        channel.confirmSelect();

        AtomicBoolean returned = new AtomicBoolean(false);
        ReturnListener returnListener = (replyCode, replyText,
                exchange, routingKey, props, body) -> {
            returned.set(true);
        };
        channel.addReturnListener(returnListener);

        try {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId())
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // Persistent.
                            .headers(Map.of(
                                    "aggregateId", event.aggregateId(),
                                    "eventSequence", event.eventSequence()))
                            .build();

            channel.basicPublish(
                    "orders.by-key",
                    event.routingKey(),
                    true, // mandatory: báo khi không route tới queue nào
                    props,
                    event.jsonBody().getBytes(StandardCharsets.UTF_8));

            boolean ack = channel.waitForConfirms(10_000L);
            if (!ack) {
                return Result.NACKED;
            }
            // Với mandatory unroutable, basic.return đến trước confirm.
            if (returned.get()) {
                return Result.RETURNED;
            }
            return Result.CONFIRMED_AND_ROUTED;

        } finally {
            channel.removeReturnListener(returnListener);
        }
    }
}
```

Đoạn code dùng Java 17+ vì `record`. `Event` chỉ là DTO minh họa; production phải validate tenant, eventId, schema và routing key. Khi chỉ một message outstanding trên một channel, return listener không cần correlation phức tạp; khi **nhiều events song song trên cùng channel**, phải correlate return/confirm theo message/channel sequence chính xác, không dùng một `AtomicBoolean` chung cho nhiều events.

### Ranh giới của `CONFIRMED_AND_ROUTED`

Với `mandatory=true` và exchange không route tới bất kỳ queue nào, RabbitMQ gửi `basic.return` **trước** publisher confirm ACK. Vì vậy ACK **một mình** chưa đủ; phải kiểm tra return. Với message persistent tới durable/quorum queue phù hợp, confirm ACK là bằng chứng broker đã tiếp nhận theo cơ chế queue đó. Nó **không chứng minh đã route đến đúng queue theo business contract** nếu topology bind nhầm sang queue khác — cần topology validation và synthetic tests.

**Khi `waitForConfirms` timeout hoặc channel/connection mất**, phương thức có thể ném exception. Relay phải coi lần gửi là **UNKNOWN**, vì broker có thể đã nhận và lưu message nhưng confirm thất lạc. Không ghi `CONFIRMED` và không advance cursor chỉ dựa trên “đã gọi `basicPublish`”. Sau recovery, retry **cùng event ID và sequence**; consumer xử lý duplicate.

### Relay kết hợp Java Client và cursor

```text
loop:
  claim one aggregate cursor with (owner, epoch, expectedSeq)
  read outbox event expectedSeq
  validate owner/epoch/lease and route version

  try:
    result = sendOne(dedicatedChannel, event)
    if result == CONFIRMED_AND_ROUTED:
      DB transaction:
        CAS cursor(lastConfirmed=expectedSeq-1,
                   owner, epoch, unexpired lease)
        mark event CONFIRMED
      COMMIT
    else:
      schedule retry or alert; DO NOT advance

  catch timeout/IO/connection failure:
    record UNKNOWN attempt if possible
    release/recover lease according to policy; DO NOT advance

  always:
    bound retry frequency, respect downstream/broker alarms
```

Không dùng `basicPublish` của một stale relay sau khi lease đã hết; nếu event đã rời network trước khi phát hiện hết lease thì chỉ consumer idempotency/version gate mới bảo vệ kết quả nghiệp vụ.

## 11. Spring Boot: ghi business state và outbox cùng transaction

Ví dụ minh họa với `JdbcTemplate`, Spring transaction management và Jackson. Để cô lập logic quan trọng, sample chỉ cập nhật **một order đã tồn tại**, cấp eventSequence dưới row lock và insert outbox trước commit.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Map;
import java.util.UUID;

@Service
public class OrderEventWriter {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderEventWriter(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public UUID authorizePayment(String tenantId, String orderId) {
        Long previousSeq = jdbc.queryForObject(
                "SELECT event_sequence FROM orders " +
                "WHERE tenant_id=? AND order_id=? FOR UPDATE",
                Long.class, tenantId, orderId);
        if (previousSeq == null) {
            throw new IllegalStateException("Order not found");
        }

        // Ở production kiểm tra trạng thái, permission, invariants
        // và chỉ tăng sequence cho event thật sự được phát.
        long nextSeq = previousSeq + 1;
        int updated = jdbc.update(
                "UPDATE orders SET state='PAID', version=version+1," +
                "event_sequence=?, updated_at=now() " +
                "WHERE tenant_id=? AND order_id=?",
                nextSeq, tenantId, orderId);
        if (updated != 1) {
            throw new IllegalStateException("Order update failed");
        }

        Long newVersion = jdbc.queryForObject(
                "SELECT version FROM orders " +
                "WHERE tenant_id=? AND order_id=?",
                Long.class, tenantId, orderId);

        UUID eventId = UUID.randomUUID();
        String payload;
        try {
            payload = json.writeValueAsString(Map.of(
                    "eventId", eventId.toString(),
                    "tenantId", tenantId,
                    "aggregateType", "Order",
                    "aggregateId", orderId,
                    "eventSequence", nextSeq,
                    "eventType", "PaymentAuthorized"));
        } catch (JsonProcessingException e) {
            // Runtime exception làm Spring rollback mặc định.
            throw new IllegalStateException("Cannot encode event", e);
        }

        jdbc.update(
                "INSERT INTO outbox_events " +
                "(event_id,tenant_id,aggregate_type,aggregate_id," +
                "event_sequence,aggregate_version,event_type," +
                "schema_version,payload) " +
                "VALUES (?,?, 'Order', ?,?,?, 'PaymentAuthorized'," +
                "1, ?::jsonb)",
                eventId, tenantId, orderId, nextSeq, newVersion, payload);

        jdbc.update(
                "INSERT INTO outbox_dispatch_cursor " +
                "(tenant_id,aggregate_type,aggregate_id,last_confirmed_seq) " +
                "VALUES (?, 'Order', ?, 0) " +
                "ON CONFLICT (tenant_id,aggregate_type,aggregate_id) DO NOTHING",
                tenantId, orderId);

        return eventId;
    }
}
```

**Tính atomic:** tất cả các `JdbcTemplate` calls phải dùng **cùng datasource và transaction manager**. `@Transactional` không bảo vệ nếu code gọi sang một DB khác ngoài transaction hoặc nếu phương thức được tự gọi qua `this.method()` làm proxy không áp dụng theo cấu hình. Test phải chứng minh khi insert outbox fail, cập nhật state cũng rollback.

**Không gọi `RabbitTemplate.convertAndSend` trực tiếp trong transaction business rồi tin DB/broker commit nguyên tử.** Outbox relay phải chạy **sau commit**, chịu trách nhiệm publish/retry riêng. Nếu gọi RabbitMQ ngay trong transaction rồi DB rollback, subscriber có thể nhận event mà business state **không bao giờ được commit**.

## 12. Spring AMQP: publisher confirms/returns cho relay

Cấu hình mẫu:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sau khi **relay đã claim cursor**, có thể publish một event với `CorrelationData`:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Component
public final class SpringOutboxSender {
    private final RabbitTemplate rabbitTemplate;

    public SpringOutboxSender(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean sendOne(
            String eventId, String routingKey, String payload)
            throws Exception {
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                "orders.by-key",
                routingKey,
                payload.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        // Returned message có thể tới trước positive publisher confirm.
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

Đây là **một publish attempt**, không phải toàn bộ relay. Spring AMQP `CorrelationData.getReturned()` được cung cấp trong những release hỗ trợ correlated returns; xác minh API theo version đang dùng. Với config `publisher-returns=true` và `mandatory=true`, kết quả returned là tín hiệu message unroutable. `correlation.getFuture().get(...)` timeout hoặc throw không được hiểu là “broker không nhận” — phải ghi **UNKNOWN** và thử lại cùng event ID khi phù hợp.

**Vấn đề quan trọng ở Spring code:** method trả `true` **chỉ cho phép relay bắt đầu database CAS/advance** như mục 7. `false` không được advance. Nếu CAS thất bại do hết lease hoặc exception DB, broker có thể đã nhận event; relay mới phải chấp nhận khả năng message trùng khi publish lại. Đó là lý do consumer idempotency là bắt buộc.

### Vì sao không dùng `@Async` cho nhiều outbox events của cùng key?

```java
// Anti-pattern:
for (OutboxEvent e : sortedEvents) {
    asyncPublisher.publish(e); // chạy song song, không giữ per-key order
}
```

`sortedEvents` chỉ sắp trước lúc submit. Thread pool có thể dispatch E2 nhanh hơn E1; các publisher channels nhận confirms khác thứ tự. Nếu tối ưu song song, chỉ gửi **nhiều aggregate độc lập** cùng lúc, và giữ **một in-flight event cho từng aggregate** hoặc một ordered lane có checkpoint/fencing tương đương.

## 13. Tại sao consumer vẫn cần sequence gate?

Giả sử relay publish E1, broker nhận E1 nhưng confirm bị mất. Relay gửi lại E1 cùng eventId và nhận confirm ACK, sau đó publish E2. Nếu một worker cũ còn sót gửi bản E1 muộn, queue có thể nhận:

```text
E1 (attempt đầu) -> E1 (retry) -> E2 -> E1 (stale relay)
```

Đó là **duplicate**, không phải event business mới; consumer phải nhận diện bằng `eventId`. Trong những trường hợp phức tạp hơn (sai routing version, migration, stale publisher), E2 còn có thể tới trước E1. **Không dựa vào queue arrival order làm tiêu chí commit nghiệp vụ duy nhất.**

### Subscriber DB: projection và processed events

```sql
CREATE TABLE subscriber_projection (
    subscriber       TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    last_applied_seq BIGINT NOT NULL DEFAULT 0,
    business_state   TEXT NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, tenant_id, aggregate_type, aggregate_id)
);

CREATE TABLE subscriber_processed_events (
    subscriber       TEXT NOT NULL,
    event_id         UUID NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    payload_hash     TEXT NOT NULL,
    processed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, event_id),
    CONSTRAINT uq_subscriber_stream_sequence
        UNIQUE (subscriber, tenant_id, aggregate_type,
                aggregate_id, event_sequence)
);

CREATE TABLE subscriber_gap_inbox (
    subscriber       TEXT NOT NULL,
    event_id         UUID NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    payload          JSONB NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, event_id),
    CONSTRAINT uq_gap_stream_sequence
        UNIQUE (subscriber, tenant_id, aggregate_type,
                aggregate_id, event_sequence)
);
```

**Đây là schema cho một stream/subscriber có đúng một event ở mỗi eventSequence.** Nếu business model phát nhiều event hợp lệ cùng số sequence, cần thay contract trước khi áp unique constraints. `payload_hash` phải tính từ một dạng payload/canonicalization ổn định để phát hiện `eventId` trùng nhưng nội dung bị đổi.

`subscriber_gap_inbox` là **tùy chọn**. Nếu không có hệ thống inbox/reconciliation đủ tin cậy, một hướng đơn giản hơn là **pause partition, giữ/replay event nguồn** và xử lý gap theo runbook. Inbox cho phép ACK một message đã được lưu **bền vững để xử lý sau**, nhưng lúc đó **ACK không còn biểu thị “business effect hoàn tất”**; phải theo dõi trạng thái buffered riêng.

### Thuật toán trong một transaction

```text
applyOrBuffer(event):
  BEGIN DB TRANSACTION

  ensure projection row for (subscriber, tenant, type, aggregate)
  SELECT projection FOR UPDATE
  read lastAppliedSeq

  if processed_events contains same eventId:
      verify payloadHash + sequence + aggregate match
      COMMIT
      return VERIFIED_DUPLICATE

  if eventSequence == lastAppliedSeq + 1:
      validate business state transition
      persist side effect and projection.lastAppliedSeq
      insert subscriber_processed_events(eventId, seq, hash)
      COMMIT
      return APPLIED

  if eventSequence > lastAppliedSeq + 1:
      insert subscriber_gap_inbox(eventId, seq, payload)
      COMMIT
      return BUFFERED_WITH_GAP

  if eventSequence <= lastAppliedSeq but eventId not recorded:
      ROLLBACK
      raise UNVERIFIED_OLD_EVENT
      // Không tự ACK một event lạ với sequence cũ.
```

**Chốt bảo toàn thứ tự:** subscriber không bao giờ commit side effect cho E3 khi `lastAppliedSeq=1`; E3 phải **được lưu chờ bền vững** hoặc bị tạm dừng, rồi chỉ áp dụng sau khi E2 đã commit. Những event đã xử lý được giao lại có thể ACK an toàn **sau khi kiểm tra ID/sequence/hash**.

### Reconcile những event đang chờ

Một job phục hồi chạy theo aggregate row lock:

1. Đọc `expected = lastAppliedSeq + 1`.
2. Tìm event `expected` trong `subscriber_gap_inbox` hoặc từ **nguồn replay đáng tin cậy** (producer outbox/event store).
3. Kiểm tra event ID/payload/schema và business transition.
4. Apply + insert processed-event + update projection + xóa inbox entry tương ứng trong **một transaction**.
5. Tiếp tục event tiếp theo trong một batch **có giới hạn**, không giữ row lock quá lâu.
6. Nếu không tìm được expected event, giữ trạng thái gap và cảnh báo; **không tự nhảy lastAppliedSeq sang E5 chỉ để dọn backlog**.

Với một số nghiệp vụ cho phép dùng snapshot/correction thay thế các event lịch sử, phải có hợp đồng tái đồng bộ và audit riêng, không gọi việc đó là “giữ FIFO tuyệt đối”.

## 14. Spring AMQP: ACK sau commit hoặc durable inbox handoff

Giả sử có một listener cho `orders.partition.03`. Lớp `OrderedApplyService` thực hiện **DB transaction** của mục 13 và trả về kết quả chỉ sau khi transaction đã commit.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class OrderedPartitionListener {
    private final ObjectMapper mapper;
    private final OrderedApplyService applyService;
    private final GapAlertService alerts;

    public OrderedPartitionListener(
            ObjectMapper mapper,
            OrderedApplyService applyService,
            GapAlertService alerts) {
        this.mapper = mapper;
        this.applyService = applyService;
        this.alerts = alerts;
    }

    public record EventEnvelope(
            String eventId, String tenantId,
            String aggregateType, String aggregateId,
            long eventSequence, String eventType) {}

    @RabbitListener(
            queues = "orders.partition.03",
            concurrency = "1",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        EventEnvelope event = mapper.readValue(
                message.getBody(), EventEnvelope.class);

        // Trả về sau transaction đã commit:
        // APPLIED, VERIFIED_DUPLICATE, hoặc BUFFERED_WITH_GAP.
        ApplyResult result = applyService.applyOrBuffer(
                event, message.getBody());

        if (result == ApplyResult.BUFFERED_WITH_GAP) {
            try {
                alerts.notifyGap(event.aggregateId(),
                        event.eventSequence());
            } catch (RuntimeException alertFailure) {
                // Gap đã được lưu bền vững trong DB.
                // Monitoring/reconciler phải quét gap inbox để phát hiện
                // cả khi hệ thống cảnh báo tức thời thất bại.
            }
        }

        // ACK chỉ sau business commit hoặc inbox durable commit.
        channel.basicAck(tag, false);
    }
}
```

`OrderedApplyService`, `ApplyResult`, `GapAlertService` là các kiểu/contract ứng dụng cần tự xây; mã này minh họa **ranh giới ACK**, không bao gồm đầy đủ persistence implementation. `alerts.notifyGap` phải có lỗi được cách ly khỏi đường ACK (ví dụ ghi outbox alert trong DB transaction hoặc best-effort async có lỗi riêng), vì một alert HTTP lỗi **sau khi đã lưu inbox** không được vô tình gây hot requeue.

### Những lưu ý với callback và exception

- Nếu parse JSON thất bại, không gọi `basicAck`; dùng **fatal-schema/quarantine policy** chứ không để requeue true vô hạn.
- Nếu DB transaction fail, không ACK; dùng container error handling, pause/backoff hoặc retry hữu hạn đã thiết kế.
- Nếu đã commit DB rồi ACK mất do network, RabbitMQ có thể redeliver. `processed_events` hoặc `gap_inbox` unique key ngăn side effect/inbox trùng.
- Một listener concurrency=1 trên **mỗi partition** không biến nhiều queues trở thành một global ordered stream.
- `prefetch=1` giúp đơn giản hóa thứ tự delivery, nhưng chỉ là backpressure; không tự chữa thứ tự producer sai.
- Nếu muốn SAC failover, queue phải được khai báo với `x-single-active-consumer=true`. SAC giới hạn active consumer; **không fence process cũ đã thực hiện side effect bên ngoài broker**.
- Không dùng `@Async` fire-and-forget rồi return listener: container có thể ACK trước khi task thực sự commit.

Ví dụ Spring Boot cấu hình:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

Kiểm tra listener container factory thực tế: mỗi pod có thể đăng ký cùng queue; không bật SAC thì nhiều pods là **competing consumers**, dù mỗi pod riêng có concurrency=1. Với SAC, nhiều standby có thể tồn tại nhưng chỉ một active nhận deliveries mới; vẫn cần projection version gate.

## 15. Ma trận failure: bảo toàn thứ tự khi nào?

| Điểm lỗi | Điều có thể xảy ra | Phản ứng đúng |
| --- | --- | --- |
| Transaction cập nhật order rollback | Event outbox cùng transaction rollback | Không publish event không có business commit |
| Commit DB thành công, service crash trước publish | Outbox PENDING còn trong DB | Relay sau restart gửi theo sequence |
| W1 claim E1 rồi crash | Lease hết hạn, cursor vẫn ở seq cũ | W2 claim và retry E1, không nhảy E2 |
| W1 publish E1, broker nhận, confirm ACK mất | W1 không biết có accepted hay chưa | UNKNOWN, retry cùng eventId, consumer dedup |
| RabbitMQ confirm NACK | Broker không nhận trách nhiệm publish attempt | Không advance cursor; retry theo budget |
| `mandatory=true` nhận `basic.return` | Event không route tới queue đích | Không advance, sửa topology/retry |
| Broker confirm ACK nhưng route nhầm queue | Có thể đã nhận vào **queue không mong muốn** | Topology validation, audit; confirm không xác nhận đúng business destination |
| W1 publish ACK, DB advance transaction fail | Event có thể đã ở broker, cursor chưa tăng | Retry E1, duplicate hợp lệ |
| Lease W1 hết, W2 takeover | W1 stale có thể vẫn publish | Fencing DB + stop stale channel + subscriber version gate |
| W1/W2 lệch `routing_version` | E2 có thể vào queue khác E1 | Block rollout, drain/migrate, version routing |
| Subscriber commit E1 rồi ACK mất | E1 được giao lại | Idempotent processed-event record, ACK duplicate |
| E3 đến trước E2 | Queue order đã sai hoặc có gap | Store durable inbox/pause; không commit E3 |
| E2 bị TTL expire/DLX/retry | E3 có thể tới nhưng E2 thiếu | Sequence gap alert/reconcile, không coi expiry là applied |
| Quorum target mất majority | Publisher confirm có thể trễ/NACK/UNKNOWN | Không advance; retry sau recovery |
| Outbox retention xóa E2 khi E1 đang kẹt | Không có E2 để gửi sau | Quarantine/cảnh báo; không tự advance cursor |
| Event ID trùng nhưng body khác | Producer bug hoặc dữ liệu bị biến đổi | Hash/schema validation; không “ACK duplicate” mù |

### Tại sao publisher confirms không tạo exactly-once?

Một relay không thể nguyên tử commit **hai nguồn sự thật độc lập**: “RabbitMQ đã nhận event” và “PostgreSQL cursor đã advance”. Nếu broker đã nhận nhưng ứng dụng chưa ghi được `CONFIRMED` vào DB trước khi crash, cùng event có thể được publish lại. Mô hình thực tế là:

\[
\text{Transactional Outbox} +
\text{At-least-once Publish} +
\text{Consumer Idempotency} +
\text{Sequence Gate}
\]

Kết quả có thể đạt **hiệu ứng nghiệp vụ đúng một lần theo transaction** trong phạm vi DB subscriber nếu được thiết kế chặt, chứ không phải “RabbitMQ vật lý chỉ giao mỗi message đúng một lần”.

### Side effect đi ra HTTP/payment API

Nếu consumer commit projection DB rồi gọi API thanh toán **không có idempotency key**, redelivery có thể tạo hai charges dù DB chống trùng tốt. Khi side effect vượt ngoài DB transaction, cần:

- Dùng **idempotency key** do provider đích chấp nhận, ổn định theo business operation/event ID.
- Hoặc ghi **consumer transactional outbox** để một worker riêng gọi API và lưu kết quả.
- Có trạng thái `UNKNOWN` và phép đối soát ở provider trước khi retry.
- Dùng fencing/lease nếu có nhiều workers cùng thực hiện một operation dài.

RabbitMQ SAC, prefetch và publisher confirms **không cung cấp distributed transaction với HTTP API**. Không nhận trách nhiệm “exactly-once end-to-end” nếu bên đích không hỗ trợ idempotency/reconciliation.

## 16. Bảo toàn thứ tự với nhiều subscribers

Một event `OrderPacked` có thể được **fan out** tới Billing, Email và Analytics. Chúng có tốc độ xử lý và SLA khác nhau:

```text
Orders producer:
  E1 -> E2 -> E3    (cùng aggregateId)

Billing subscriber:
  lastAppliedSeq = 3
Email subscriber:
  lastAppliedSeq = 2  (E3 chưa commit)
Analytics subscriber:
  lastAppliedSeq = 1  (đang replay)
```

Đây có thể là trạng thái hoàn toàn hợp lệ của hệ thống **eventual consistency**. Mỗi subscriber có **processed-event ledger và lastAppliedSeq riêng**, không lấy Billing đã xử lý E3 làm bằng chứng Email cũng đã xử lý.

Nếu fanout sang nhiều queue groups, mỗi nhóm phải tự đảm bảo **key-based routing và ordering lane** phù hợp. Không bind cùng partition key tới hai queues cùng thuộc một subscriber rồi kỳ vọng exactly-once processing; RabbitMQ sẽ có thể sao chép cùng event tới hai queues.

### Khi nào cần global ordering?

Nếu yêu cầu “Tất cả giao dịch của mọi account phải commit theo một thứ tự toàn cục”, per-aggregate partitioning **không đủ**. Cần một transactional sequencer/global log và đánh giá bottleneck, failure recovery, throughput và nhất quán liên aggregate. Không hứa tổng thứ tự toàn cục từ outbox sequence riêng của mỗi aggregate.

## 17. Các chính sách retry, DLX và TTL có thể phá thứ tự

Nếu E2 xử lý lỗi và bị chuyển sang retry queue có TTL, consumer chính có thể tiếp tục nhận E3. Khi E3 quay vào subscriber DB với `lastAppliedSeq=1`, sequence gate phải **không cho apply E3**.

```mermaid
flowchart LR
    P["Relay: E1 -> E2 -> E3"] --> Q[("orders.partition.03")]
    Q -->|"E1 applied"| DB[("Subscriber DB: lastSeq=1")]
    Q -->|"E2 lỗi tạm"| DELAY[("Retry queue / TTL")]
    Q -->|"E3 đến"| GATE{"Expected seq = 2?"}
    GATE -->|"E3 > 2"| BUFFER[("Durable gap inbox")]
    DELAY -->|"E2 quay lại"| Q
    Q -->|"E2 applied"| DB2[("lastSeq=2")]
    BUFFER -->|"Replay E3 có thứ tự"| DB3[("lastSeq=3")]
```

Những hướng lựa chọn:

1. **Strict partition pause:** dừng toàn bộ partition cho tới khi E2 xong, tránh E3 tiếp tục tiến. Đánh đổi là những aggregates khác cùng queue cũng bị chặn (*head-of-line blocking*).
2. **Per-aggregate durable gap buffer:** cho phép nhận E3 nhưng lưu bền vững, ACK sau durable handoff, chỉ apply khi E2 đã commit. Tăng độ phức tạp của inbox/reconciler.
3. **Application command/snapshot design:** một số business events có phép merge/commutative operation, có thể xử lý khác thứ tự theo hợp đồng rõ ràng. **Không gọi đây là strict ordered event application** nếu chấp nhận xử lý vượt.

**Không gọi `basic.nack(requeue=true)` liên tục để “chờ E2”**: điều đó tạo hot requeue loop, tốn CPU và có thể kích hoạt quorum delivery limits/poison handling. Dùng pause, delayed retry hoặc durable buffer và một runbook có owner.

## 18. Hot aggregate, fairness và giới hạn tải của relay

Giữ thứ tự theo thực thể tạo một **giới hạn song song có chủ đích**: cùng một `orderId` không thể vừa publish E5 trước E4, vừa hứa thứ tự E4 → E5. Nếu một customer/account cực nóng tạo 50.000 events/phút và relay bắt buộc **một in-flight event per aggregate**, event sequence của chính account đó có thể trở thành bottleneck.

Một hệ thống relay tốt cần phân biệt:

- **Song song giữa các aggregates độc lập:** tăng số cursor claims/lanes, mỗi key vẫn tuần tự.
- **Không song song tùy ý trong cùng aggregate:** muốn tăng throughput phải thay đổi event model/invariant, không đơn giản tăng threads.
- **Fairness:** một hot aggregate không chiếm hết publisher channels/confirm window và làm những aggregate nhỏ chờ lâu.
- **Byte budget:** nếu có payload lớn, không chỉ giới hạn số events đang in-flight mà cả số bytes.
- **Graceful shutdown:** ngừng claim mới, drain publish đã gửi, giữ trạng thái UNKNOWN cho những confirm không rõ và để lease expiry takeover an toàn.
- **Backpressure:** broker báo resource alarms/blocked connection, giảm inflight/rate và kéo dài retry schedule; không tạo hàng nghìn publish attempts đồng thời.

### Một ví dụ ước lượng capacity

Giả sử:

- 200 aggregates hoạt động.
- Mỗi aggregate cần trung bình 5 ms để nhận publisher confirm khi gửi tuần tự.
- Có 10 worker lanes độc lập, mỗi lane chỉ có một outstanding publish tại một thời điểm.

Ở điều kiện lý tưởng, giới hạn thô của relay là khoảng:

\[
\operatorname{throughput}_{\text{ideal}}
\approx \frac{10}{0.005}=2000\ \text{events/s}
\]

Đây là ước lượng **chỉ xét thời gian confirm**, không tính DB lease/transaction, broker disk/quorum replication, TLS, payload size, network RTT hay hot keys. Không áp công thức này làm capacity guarantee. Đo theo **p95/p99 confirm latency, pending age, bytes/s và fairness theo partition**.

### Batching có làm mất thứ tự?

Không nhất thiết, nếu batch **chỉ gộp các events của những aggregates khác nhau** hoặc nếu trong cùng aggregate có ordered publish/confirm semantics được kiểm soát. Nhưng một batch confirm có thể xác nhận một tập messages trong khi **một event riêng** được returned/NACKed hoặc timeout:

1. Cần ánh xạ **publish sequence number của channel → eventId/aggregate/sequence**.
2. Với `multiple=true`, xử lý đúng mọi outstanding sequence ≤ deliveryTag.
3. Chỉ advance **cursor của aggregate có event được xác nhận và route đúng**.
4. Nếu E3 của cùng key đang chờ E2 thì không mark E3 published chỉ vì batch khác đã được confirm.
5. Khi timeout/connection loss, xác định những attempts chưa có kết quả và retry có kiểm soát.

Nếu cần một phiên bản đầu tiên dễ suy luận, dùng **một in-flight event trên mỗi aggregate**, song song giữa các aggregate keys. Tối ưu batching là bước sau, không thay đổi bất biến đúng.

## 19. Outbox retention, replay và snapshot

Một lỗi vận hành nghiêm trọng: dọn các outbox rows ở trạng thái `CONFIRMED` ngay sau khi broker ACK, rồi sau một tháng phát hiện subscriber đã bị thiếu E2 do cấu hình TTL/DLX hoặc bị purge nhầm. Source DB đã không còn event để replay.

**Publisher confirm ACK không đồng nghĩa mọi subscriber đã commit**. Retention có thể dựa trên:

- Yêu cầu của doanh nghiệp về thời gian có thể đối soát.
- Nhu cầu khôi phục sau consumer outage/DR.
- Bản sao CDC/event log lưu bền vững nếu outbox chính được dọn.
- Subscription checkpoints/snapshot đã được chứng minh và consent/retention policy.
- Quy định bảo mật và giảm thiểu dữ liệu nhạy cảm.

### Không xoá event đang tạo gap

```text
Cursor: lastConfirmedSeq = 7
Outbox: E8=PENDING, E9=PENDING, E10=PENDING

Sai:
  Delete E8 vì created_at đã quá 7 ngày.
  Relay chỉ biết expected seq=8, không còn row => bị kẹt.

Đúng:
  Đánh dấu stalled gap/retention violation.
  Khôi phục E8 từ nguồn hợp lệ hoặc correction theo hợp đồng.
  Chỉ tiếp tục khi expected event được giải quyết bền vững.
```

Không được tự sửa `last_confirmed_seq=10` chỉ vì các bản E8/E9 đã bị xóa, nếu chưa chứng minh những business obligations tương ứng thực sự được xử lý hoặc được phép skip. Cần audit nếu dùng snapshot/reconciliation để chuyển trạng thái.

### Event source và subscriber retention khác nhau

`outbox_events` ở producer có thể được nén/archive sau một khoảng thời gian; `subscriber_processed_events` có thể có retention khác. Nếu consumer đã xóa dedup history của E2 nhưng một bản E2 đến muộn, chỉ `eventSequence < lastApplied` **không đủ để ACK như duplicate** khi không thể xác minh event ID/payload. Có thể cần snapshot checkpoint, replay watermark và chính sách xử lý old events phù hợp.

### Quy trình replay một khoảng event

1. Xác định **tenant, aggregateType, aggregateId** và khoảng `eventSequence` cần phục hồi.
2. Đối soát nguồn event/transaction, schema và payload hash.
3. Giữ **eventId gốc**; chỉ publish attempt ID là mới.
4. Không replay song song với regular relay cho cùng aggregate nếu chưa có fencing/ownership.
5. Đảm bảo route cùng ordering partition version hoặc dùng một luồng repair riêng có sequence gate ở subscriber.
6. Giới hạn rate và số outstanding, tránh làm sập broker/subscriber.
7. Ghi operator, timestamp, lý do, event range, kết quả confirms và business commits.
8. Chỉ đóng incident sau khi không còn gaps, không có duplicate side effects và checkpoints đúng.

## 20. Reshard/migration và sự thay đổi routing version

Nếu dùng `stableHash(key) mod 8` rồi nâng lên `mod 16`, cùng order có thể đổi queue:

```text
Trước:
  order-42 E7 -> orders.v1.partition.03
Sau:
  order-42 E8 -> orders.v2.partition.11

Hai queues có consumers độc lập:
  E8 có thể được commit trước khi E7 hoàn tất.
```

Do đó thay số partitions hoặc hash function là **migration consistency**, không chỉ scaling config.

### Cutover có drain và checkpoint

1. Provision exchange/queue partitions v2 trên cùng vhost/cluster được phép, không redeclare queue v1 thành type khác.
2. Dừng **new dispatch claims** vào topology v1; business transactions vẫn có thể ghi outbox PENDING.
3. Drain mọi v1 publisher inflight, confirmed/unroutable/UNKNOWN attempts, lease ownership và retry paths.
4. Chờ consumer business checkpoints xử lý đến watermark/cursor phù hợp; kiểm tra `unacked` và gap inbox, **không chỉ `messages_ready=0`**.
5. Ghi routing version v2 vào cursor trong transaction và update producer config một cách nhất quán.
6. Resume dispatch theo stableHash v2, bắt đầu từ `last_confirmed_seq+1`.
7. Đối soát aggregate sequences và subscriber lastAppliedSeq; quan sát duplicate/gap sau cutover.
8. Chỉ dọn v1 khi có bằng chứng không còn event cần phục hồi.

**Zero-downtime migration** cần cơ chế per-key handoff, ownership epochs và fencing xuyên cả broker route; thiết kế và test riêng, không coi `rolling deployment` là bằng chứng an toàn.

## 21. Quan sát theo aggregate: những metrics thật sự cần

| Metric/tín hiệu | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `outbox_pending_events` | Producer DB | Số event cần publish |
| `outbox_oldest_pending_age_seconds` | Producer DB | Event cũ nhất chưa được confirm |
| `outbox_expected_sequence_gap_total` | Relay DB | Cursor đang chờ seq nhưng không có outbox row |
| `outbox_claim_conflict_total` | Relay | Nhiều workers tranh cursor/lease |
| `outbox_lease_expired_total` | Relay | Workers timeout/recovery/failover |
| `outbox_stale_epoch_attempt_total` | Relay | Có worker mất quyền nhưng còn hoạt động |
| `outbox_confirm_ack_total` | RabbitMQ publisher | Publish attempts broker ACK |
| `outbox_publish_returned_total` | RabbitMQ publisher | Mandatory message không route được |
| `outbox_publish_nack_total` | RabbitMQ publisher | Broker không chấp nhận trách nhiệm |
| `outbox_publish_unknown_total` | Publisher/outbox | Timeout/connection loss |
| `outbox_confirm_latency_seconds` | Publisher | p95/p99 confirm latency |
| `per_partition_publish_lag_seconds` | Relay/queue | Tìm hot partition/backpressure |
| `subscriber_sequence_gap_total` | Subscriber DB | E3 đến trước E2 hoặc bị thiếu E2 |
| `subscriber_gap_oldest_age_seconds` | Subscriber DB | Khoảng thiếu kéo dài |
| `subscriber_duplicate_events_total` | Subscriber DB | Redelivery/publisher retry |
| `subscriber_invalid_commit_total` | Subscriber DB audit | **Phải bằng 0** nếu version gate hoạt động |
| `subscriber_business_completion_total` | Subscriber DB | Kết quả cuối, không chỉ publish |
| `routing_version_in_use` | Producer/relay | Phát hiện v1/v2 config drift |

Tên metrics có prefix `outbox_`/`subscriber_` là **đề xuất cho ứng dụng**, không mặc nhiên là tên exporter RabbitMQ. RabbitMQ Management/Prometheus có thể cung cấp queues, rates, consumer count, delivery/unacked, resource alarms và quorum health. **Thứ tự commit theo aggregate không thể suy trực tiếp từ queue depth**; phải đo bằng DB/inbox/checkpoints nghiệp vụ.

### SLI về ordering

\[
\operatorname{orderingViolationRate}
=
\frac{\#\text{commit có eventSequence không hợp lệ}}
{\#\text{commit business event của ordered aggregates}}
\]

Với strict sequence gate, tử số kỳ vọng bằng 0. Nếu không có audit hoặc transaction check, metric “0” chỉ có thể có nghĩa **chưa ghi nhận**, không chứng minh đúng.

**Không dùng `aggregateId`/`eventId` làm Prometheus labels** nếu cardinality lớn; dùng partition, service, eventType, result, tenant tier ở mức giới hạn. Với các ID cụ thể, dùng logs/tracing/DB audit có phân quyền, masking và retention. Không dump toàn bộ payload chứa PII chỉ để debug ordering.

## 22. Runbook: subscriber nhận E5 khi đã apply tới E3

Kịch bản: `(tenant-a, Order, order-42)` có `lastAppliedSeq=3` nhưng queue/consumer thấy E5, chưa thấy E4.

1. **Không áp dụng E5.** Ghi durable gap inbox hoặc pause partition theo contract; không ACK E5 như đã xử lý thành công.
2. **Kiểm tra source order DB**: version hiện tại, eventSequence cuối, event E4 đã commit trong outbox chưa.
3. **Kiểm tra outbox rows** E3/E4/E5: event IDs, trạng thái PENDING/CONFIRMED, createdAt và publishedAt; đặc biệt cursor `last_confirmed_seq`.
4. **Kiểm tra cursor ownership:** `lease_owner`, `lease_epoch`, `lease_until` và lịch sử takeover.
5. **Kiểm tra publisher attempts:** confirm ACK, RETURNED, NACKED, UNKNOWN; có W1 cũ publish sau khi mất lease không.
6. **Kiểm tra routing:** exchange/queue binding, `routing_version`, partition hashing và vhost. Có hai code versions cùng phát cùng aggregate không?
7. **Kiểm tra RabbitMQ:** quorum availability, queue ready/unacked, consumer count/SAC, prefetch, retry/DLX và TTL. E4 có bị dead-letter/expire hay nằm ở queue khác?
8. **Kiểm tra subscriber processed_event ledger:** E4 có thể đã commit nhưng ACK mất; hoặc E5 thực tế là duplicate/corrupted.
9. **Khôi phục E4 có kiểm soát** từ outbox/event log nếu cần, cùng event ID/sequence, qua repair lane có fencing/idempotency.
10. **Áp dụng E4 rồi mới E5**, flush buffered gap inbox trong transaction đúng thứ tự; kiểm tra business state và sequence.
11. **Giám sát sau phục hồi:** gap age, duplicate attempts, pending age, business completion; xử lý nguyên nhân gốc.
12. **Cập nhật incident record:** nguyên nhân, quyền owner, thay đổi routing/lease và các test chống tái diễn.

### Các lệnh RabbitMQ chỉ để quan sát

```bash
# Ví dụ dùng vhost /; thay bằng vhost được phép.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_queues -p / \
  name type arguments consumers messages_ready messages_unacknowledged
rabbitmqctl list_consumers -p /

# Trạng thái node/quorum:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Cú pháp CLI/các cột có thể khác theo RabbitMQ release. **Không purge queue hoặc xóa DLQ production để “khôi phục thứ tự”**; điều đó có thể làm mất E4 vĩnh viễn, khiến gap không thể sửa nếu nguồn replay đã hết retention.

## 23. Bảng các quyết định kiến trúc

| Nhu cầu | Lựa chọn | Điều phải kiểm soát |
| --- | --- | --- |
| Không được bỏ event sau DB commit | Transactional outbox | Cùng DB transaction, relay retry, retention |
| Một aggregate có nhiều thay đổi cạnh tranh | Row lock/optimistic version + eventSequence | Không cấp sequence bằng wall clock |
| Relay nhiều instances | Per-aggregate cursor/lease hoặc fixed partition owner | Không để E2 vượt E1, fencing, failover |
| Hàng triệu aggregates | Partition ownership + cursor/checkpoint optimization | Hot keys, key migration, fairness |
| RabbitMQ publish reliable | Publisher confirms + mandatory returns | UNKNOWN/duplicates, topology validation |
| Giữ thứ tự subscriber | Stable partition routing + serial lane + version gate | Retry/requeue/multiple consumers |
| Nhiều subscribers độc lập | Subscription-specific checkpoints/processed events | Eventual consistency, fanout queues |
| Long-running external side effect | Durable workflow/outbox + idempotency key | Không giữ RabbitMQ delivery unacked vô hạn |
| Sửa số partitions | Versioned topology, drain/handoff | Không dual-route cùng aggregate |
| E4 mất trong retry/DLQ | Durable gap inbox + replay/repair | Không tự skip event bắt buộc |
| Muốn global transaction order | Explicit global sequencer/log | Chi phí throughput và failure recovery |

## 24. Kiểm thử theo tầng

### Lab A — Business/outbox atomic commit

1. Tạo aggregate Order synthetic và outbox PostgreSQL.
2. Trong cùng transaction, cập nhật status và insert eventSequence=1.
3. Cố tình làm insert outbox fail bằng unique constraint.
4. Xác minh **business state cũng rollback**.
5. Đưa vào test CI để không tái tạo lỗi dual write.

### Lab B — Hai business transactions cùng aggregate

1. Chạy hai DB sessions cùng update `order-42`.
2. Dùng `SELECT FOR UPDATE` hoặc optimistic version.
3. Xác minh events có sequence **liên tục, duy nhất và commit tương thích**.
4. So sánh với cách cấp BIGSERIAL toàn cục trước commit.

### Lab C — `SKIP LOCKED` anti-pattern

1. Insert E1 và E2 cho cùng `order-42`.
2. W1 lock E1 và cố ý chậm publish.
3. W2 chạy `ORDER BY ... FOR UPDATE SKIP LOCKED`, quan sát có thể lấy E2.
4. Publish E2 trước E1 trên hai channels.
5. Chứng minh RabbitMQ queue nhận sai thứ tự dù DB rows có sequence đúng.

### Lab D — Cursor claim đúng

1. Tạo cursor `last_confirmed_seq=0` và E1,E2.
2. Hai workers đồng thời chạy claim cursor (mục 7).
3. Xác minh chỉ một worker claim được `order-42` tại một thời điểm.
4. Worker khác vẫn được claim một aggregate B độc lập.
5. Chỉ advance sau publisher confirm hợp lệ.

### Lab E — Publisher confirm bị mất

1. Với outbox E1, publish message rồi mô phỏng connection loss trước confirm được client ghi nhận.
2. Để cursor chưa advance.
3. Retry **cùng eventId/seq**, xác minh queue có thể nhận duplicate.
4. Subscriber chỉ apply business effect một lần và ACK duplicate đã xác minh.

### Lab F — `mandatory` và wrong binding

1. Khai báo direct exchange nhưng cố tình thiếu binding cho một partition trong vhost lab.
2. Publish E1 với `mandatory=true` và confirms.
3. Quan sát `basic.return` có thể xuất hiện trước confirm ACK.
4. Xác minh relay **không advance cursor** dù có ACK.
5. Sửa binding và retry E1, sau đó mới E2.

### Lab G — DB CAS fail sau publish ACK

1. Publish E3 và nhận confirm ACK.
2. Giả lập database outage trước transaction advance.
3. Lease hết hạn, worker mới retry E3 cùng eventId.
4. Consumer idempotency giữ một business effect.
5. Xác minh cursor không nhảy E4 trước khi hoàn thành E3.

### Lab H — Stale publisher / lease epoch

1. W1 claim lease epoch=11 rồi bị pause lâu.
2. W2 takeover epoch=12.
3. Cho W1 tỉnh lại và thử CAS; phải **thất bại**.
4. Trong lab, mô phỏng một publish cũ của W1 vẫn tới RabbitMQ.
5. Chứng minh consumer version gate ngăn commit sai thứ tự/trùng.

### Lab I — Stable routing theo aggregate

1. Tạo 8 partition queues và direct exchange.
2. Publish 100 events cho 10 orders.
3. Chứng minh mọi events của một aggregate tới cùng queue.
4. Cho consumers xử lý một lane tuần tự, các lanes khác song song.
5. Thử đổi `N` trong lab để thấy rủi ro reshard khi không handoff.

### Lab J — Subscriber gap inbox

1. Giao E1 rồi cố tình giao E3 trước E2.
2. Xác minh E1 được apply, E3 được **buffer bền vững**, không áp dụng.
3. Replay E2; reconciler apply E2 và E3.
4. Gửi lại E3 và xác minh không tạo side effect trùng.
5. Tắt/restart subscriber giữa lúc gap và kiểm tra inbox vẫn tồn tại.

### Lab K — TTL/DLX retry và thứ tự

1. Làm E2 thất bại rồi chuyển sang retry queue có TTL.
2. Cho E3 đến work queue trước E2.
3. Sequence gate phải phát hiện gap và giữ E3.
4. Kiểm thử DLX thiếu binding trong vhost lab để xem E2 có thể không quay về.
5. Khôi phục từ outbox/repair lane, không chạy hot NACK loop.

### Lab L — Spring listener và async anti-pattern

1. Dùng `@RabbitListener(concurrency="1")` với consumer ACK sau commit.
2. So sánh với listener return ngay sau `@Async` submit.
3. Mô phỏng crash trước khi async task hoàn tất.
4. Chứng minh ACK sớm có thể làm mất business work.
5. Khôi phục code dùng transaction + ACK đúng ranh giới.

### Lab M — Migration 8 → 16 partitions

1. Provision topology v1/v2 trên cluster lab.
2. Freeze dispatch claims, drain v1, ghi checkpoints.
3. Chuyển `routing_version=2`, rồi resume.
4. Kiểm tra không có eventSequence commit vượt khi key đổi queue.
5. So sánh với rolling change N trực tiếp để giải thích nguy cơ.

### Lab N — Hot aggregate và fairness

1. Sinh 10.000 events cho một account nóng và 1.000 events cho 100 accounts nhẹ.
2. Đo pending age/confirm latency/bytes khi dùng global single relay.
3. Chuyển sang per-aggregate cursor/partition lanes có rate cap.
4. Đo fairness và business completion, không chỉ publish/s.
5. Không phá strict order của account nóng để “đẩy nhanh” throughput.

### Lab O — End-to-end failure matrix

Chạy các lỗi có kiểm soát: DB rollback, broker down, mandatory return, ACK mất, relay crash sau confirm, subscriber commit trước ACK rồi crash, retry E2 qua DLX, stale relay takeover. Với mỗi lỗi, ghi `last_confirmed_seq`, `lastAppliedSeq`, outbox status, event IDs và business effects. Hệ thống PASS nếu không mất business obligation và **không commit một version vượt expected**.

## 25. Câu hỏi tự kiểm tra

1. Transactional outbox giải quyết lỗi dual write thế nào và điều gì vẫn chưa được bảo đảm?
2. Giữ thứ tự **theo thực thể** khác yêu cầu thứ tự toàn cục như thế nào?
3. Vì sao `ORDER BY created_at` không phải bằng chứng thứ tự transaction commit?
4. `BIGSERIAL` tăng dần có tự đại diện cho commit order của các transactions không?
5. Tại sao `FOR UPDATE SKIP LOCKED` trên outbox events có thể làm E2 được publish trước E1?
6. `UNIQUE(aggregateId,eventSequence)` giải quyết lỗi nào và không giải quyết lỗi nào?
7. Nếu có mutation không phát event, tại sao cần `eventSequence` riêng với `aggregateVersion`?
8. Nếu một transaction phát ba events, phải cấp sequence như thế nào để consumer không thấy gap giả?
9. Làm sao `SELECT FOR UPDATE`/optimistic locking bảo đảm hai transactions không cấp trùng sequence cho cùng aggregate?
10. Vì sao update business row và insert outbox phải cùng DB transaction?
11. Vì sao không nên gọi `basic.publish` bên trong transaction business rồi giả định broker và DB commit atomically?
12. Trong bảng `outbox_dispatch_cursor`, `last_confirmed_seq` khác `lastAppliedSeq` thế nào?
13. Cursor chọn event nào khi `last_confirmed_seq=4` và E5,E6 đều PENDING?
14. Vì sao claim **aggregate cursor row** thay vì claim **event row** có thể ngăn W2 lấy E2 khi W1 đang gửi E1?
15. Lease TTL và fencing epoch có tác dụng gì khi W1 bị GC pause rồi W2 takeover?
16. Fencing trong PostgreSQL có tự ngăn W1 stale gửi `basic.publish` tới RabbitMQ không?
17. Khi relay timeout chờ publisher confirm, có nên đánh dấu event gửi thất bại chắc chắn không?
18. Tại sao retry publish phải giữ **cùng event ID/sequence** nhưng có thể dùng publish attempt ID khác?
19. `mandatory=true` và `basic.return` bổ sung điều gì cho publisher confirm ACK?
20. Confirm ACK có chứng minh message đã đi tới **đúng queue theo business contract** không?
21. Nếu broker confirm ACK nhưng transaction advance cursor fail, relay recovery có thể gửi event trùng không?
22. Vì sao nhiều producer channels có thể interleave các events dù từng channel gửi tuần tự?
23. Lý do route bằng `aggregateId` thay vì `eventId` là gì?
24. Đổi `hash(key) mod 8` thành `hash(key) mod 16` trong rolling deployment có thể phá thứ tự thế nào?
25. Single Active Consumer và `prefetch=1` giúp điều gì, chưa giúp điều gì?
26. Consumer nên làm gì nếu nhận E5 khi `lastAppliedSeq=3`?
27. Tại sao không tự ACK một event seq=2 có event ID lạ khi DB đã tới seq=5?
28. Điều gì cần commit cùng nhau trong subscriber DB để việc ACK sau commit an toàn?
29. ACK một message **đã được lưu durable gap inbox** có đồng nghĩa business event đã áp dụng không?
30. Vì sao retry E2 qua TTL/DLX có thể khiến E3 đến trước E2?
31. Nếu business effect đi tới payment API ngoài DB, cần cơ chế gì để tránh charge trùng sau redelivery?
32. Nếu publisher xác nhận E3, có thể kết luận mọi subscribers đã xử lý E3 không?
33. Có nên xóa outbox rows đã CONFIRMED ngay lập tức khi subscriber cần replay 30 ngày không?
34. Khi E4 bị mất và E5 đang chờ, có thể set `lastAppliedSeq=5` cho hết báo động không?
35. Những metrics nào đo **business ordering** thay vì chỉ queue depth và publish rate?
36. Tại sao một hot aggregate có thể là nút nghẽn không thể chữa bằng tăng concurrency của cùng aggregate?
37. Trong batch publish, cần xử lý `multiple=true` confirms theo channel sequence thế nào?
38. Khi tăng số partitions, cần drain/checkpoint những trạng thái nào ngoài `messages_ready`?
39. Debezium/Kafka keyed ordering có tự bảo đảm RabbitMQ bridge không reorder không?
40. Hãy mô tả ba lớp chính ngăn **business commit đảo thứ tự** khi có stale relay và duplicate delivery.

## 26. Tài liệu tham khảo

- [Transactional Outbox Pattern — microservices.io](https://microservices.io/patterns/data/transactional-outbox): atomic business update/outbox, message relay và yêu cầu phát đúng thứ tự cho cùng aggregate dù nhiều service instances.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): FIFO semantics, thứ tự publish trên một channel so với nhiều channels/connections, tác động của priority và redelivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, publisher confirms, mandatory return trước confirm ACK và giới hạn của confirmations.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing strategies, batching, confirm handlers và recoverability.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct exchanges, routing keys, bindings và alternate exchanges.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer và giới hạn của consumer failover.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK, không phải business sequencing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, leader failover, poison handling và các giới hạn queue-level.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, redelivery, publisher recovery và idempotency.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, retry loops, rủi ro mất/trùng khi chuyển giữa queues.
- [Spring AMQP — AmqpTemplate/RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returns, `CorrelationData` và channels.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, concurrency, consumer ACK mode và error handling.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locks và bảo đảm khi nhiều transactions cạnh tranh.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE` và `SKIP LOCKED`, vốn hữu ích cho queue-like tables nhưng không tự bảo đảm thứ tự toàn aggregate.
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html): aggregate ID làm key để hỗ trợ partition order; không tự bảo đảm RabbitMQ downstream bridge order.

## 27. Ghi nhớ

**Transactional outbox bảo đảm business state và event được ghi nguyên tử, nhưng không tự bảo đảm thứ tự relay.** Nếu nhiều workers dùng `ORDER BY ... FOR UPDATE SKIP LOCKED` trên các event rows, một worker có thể lấy E2 khi E1 đang bị worker khác giữ, rồi publish E2 trước E1. Queue FIFO, direct exchange, publisher confirms và Single Active Consumer **không tự sửa được thứ tự publish đã sai**.

Để bảo toàn thứ tự theo **một thực thể**, hãy cấp **eventSequence đơn điệu, liên tục và duy nhất** khi commit business transaction; dùng **per-aggregate dispatch cursor/lease/fencing hoặc ordered partition ownership** để chỉ phát sequence kế tiếp sau khi sequence trước được confirm và route hợp lệ; publish với **eventId ổn định, publisher confirms và mandatory returns**. Khi confirm bị mất hoặc relay crash sau publish nhưng trước khi advance cursor, **cho phép retry cùng event ID** và chấp nhận duplicate có kiểm soát.

**Subscriber là lớp bảo vệ cuối cùng:** routing cùng `aggregateId` tới cùng lane, xử lý tuần tự, dùng **expected-sequence gate + idempotent processed-event ledger** trong cùng transaction với side effect. Nếu E3 đến khi đang chờ E2, **không commit E3**; lưu bền vững để reconcile hoặc pause lane, rồi phục hồi E2 từ nguồn tin cậy. Retry, DLX, quorum replication, SAC và fencing DB hỗ trợ hệ thống nhưng không thay thế lớp kiểm tra này.

Khi thiết kế được cả ba tầng **atomic outbox write → per-key ordered relay → subscriber version gate**, hệ thống có thể tăng concurrency giữa các aggregates độc lập mà vẫn giữ đúng thứ tự những thay đổi có quan hệ nhân quả trong từng thực thể. Mức hoàn thành được chứng minh bằng **business commit sequence và khả năng khôi phục sau sự cố**, không phải chỉ bằng việc broker nhận ACK hay queue nhìn thấy trống.
