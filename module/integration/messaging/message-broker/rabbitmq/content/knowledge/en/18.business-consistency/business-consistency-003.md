# Bảng inbox và ràng buộc duy nhất trong cơ sở dữ liệu

> **Chương:** Nhất quán nghiệp vụ  
> **Bài học:** Bảng inbox và ràng buộc duy nhất trong cơ sở dữ liệu  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing; gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập và bài toán

Giả sử một consumer RabbitMQ nhận sự kiện `points.awarded`: cộng 100 điểm thưởng vào tài khoản thành viên. Transaction PostgreSQL đã **COMMIT**, nhưng ứng dụng crash trước khi gửi `basicAck`, hoặc ACK đã gửi nhưng không tới broker. RabbitMQ có thể **giao lại cùng message**. Nếu handler cứ cộng 100 điểm cho mỗi delivery, tài khoản nhận **200 điểm** dù chỉ có một sự kiện nghiệp vụ.

Đó là một trường hợp điển hình của **at-least-once delivery**: có thể giao lặp để tránh bỏ sót, còn ứng dụng phải bảo vệ trạng thái nghiệp vụ khỏi tác động trùng. Một cách phổ biến là **transactional inbox** — lưu dấu sự kiện đã xử lý bằng một bảng database có **unique constraint**, ghi dấu đó **trong cùng transaction** với cập nhật nghiệp vụ.

Sau bài này, bạn có thể:

1. Phân biệt **message delivery**, **consumer ACK**, **database COMMIT** và **business effect**; hiểu vì sao không có giao dịch nguyên tử tự nhiên giữa RabbitMQ và database.
2. Thiết kế bảng inbox với **khóa duy nhất `(handler_name, event_id)`** để một event chỉ được xử lý một lần trong phạm vi một handler.
3. Phân biệt **producer message ID**, **event ID nghiệp vụ**, **delivery tag**, **redelivered flag** và **idempotency key**.
4. Dùng PostgreSQL `INSERT ... ON CONFLICT DO NOTHING RETURNING` để phát hiện event mới/đã xử lý dưới cạnh tranh đồng thời.
5. Đặt thao tác **insert inbox marker** và **thay đổi business state** trong **cùng một DB transaction**; nếu có lỗi thì rollback cả hai.
6. Kiểm tra **payload hash / contract fingerprint** khi cùng event ID xuất hiện với nội dung khác, không nhầm với duplicate hợp lệ.
7. Chọn consumer ACK **sau COMMIT** và xử lý các cửa sổ crash/lost ACK bằng inbox deduplication.
8. Thực hành **Java 17 + RabbitMQ Java Client + PostgreSQL JDBC**: publish, receive, duplicate, rollback, crash trước ACK, duplicate collision và quarantine.
9. Tích hợp với **Spring AMQP** và `@Transactional` đúng proxy boundary, transaction manager, exception policy, listener ACK mode.
10. Phân tích retention, partitioning, multi-consumer concurrency, event ordering, monitoring, security và giới hạn khi có HTTP API bên ngoài.

**Tiêu chí nghiệm thu:** Publish cùng `eventId` hai lần và nhận đủ hai deliveries: bảng `loyalty_points` **chỉ tăng đúng một lần**; bảng `consumer_inbox` chỉ có **một dòng** cho cặp `(handler,eventId)`. Nếu process đã COMMIT mà bị kill trước ACK, message redeliver và handler nhận diện duplicate rồi ACK, **không cộng điểm lần thứ hai**. Nếu cùng event ID nhưng payload khác, consumer **không** coi là duplicate hợp lệ mà chuyển sang quarantine để điều tra.

> **Nguyên tắc:** RabbitMQ có thể bảo đảm việc chuyển delivery theo cơ chế ACK/requeue và publisher confirms theo điều kiện, nhưng **không tự biết PostgreSQL đã COMMIT tác dụng phụ của handler hay chưa**. Ràng buộc duy nhất trong database mới là chốt chống tác động lặp ngay tại nơi dữ liệu được ghi.

## 2. Ba ranh giới xác nhận không phải một giao dịch

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL
    P->>R: basic.publish(eventId = E1)
    R-->>P: publisher confirm ACK
    R->>C: basic.deliver(E1, deliveryTag = 7)
    C->>DB: BEGIN, INSERT inbox E1
    C->>DB: UPDATE business state
    DB-->>C: COMMIT thành công
    Note over C,R: Crash trước consumer basicAck
    R->>C: Redelivery E1 (tag mới)
    C->>DB: INSERT inbox E1 ON CONFLICT DO NOTHING
    DB-->>C: Đã tồn tại, payload phù hợp
    C-->>R: basicAck(tag mới)
```

**Các sự kiện khác nhau:**

| Sự kiện | Nó chứng minh gì? | Nó KHÔNG chứng minh gì? |
|---|---|---|
| Publisher confirm ACK | Broker đã xác nhận publish theo semantics của queue/route. | Consumer đã chạy; database đã ghi; event đã hoàn tất nghiệp vụ. |
| Broker giao delivery | Consumer đã có thông điệp để xử lý. | Handler đã commit hoặc message chưa bao giờ được giao trước đó. |
| DB COMMIT | Những thay đổi **trong transaction đó** đã commit vào DB. | RabbitMQ đã nhận consumer ACK. |
| Consumer `basicAck(tag,false)` | Consumer báo broker có thể settle delivery đó. | Bản ghi trong DB luôn đúng nếu handler đã ACK trước commit. |
| `redelivered=true` | Broker đánh dấu delivery có lịch sử giao lại. | Tất cả duplicate publish đều có flag này; không phải business ID. |

### 2.1 “Exactly once” cần phát biểu đúng phạm vi

**Đúng:** với một `eventId` ổn định, unique constraint `(handler,eventId)` và **mọi business writes cần bảo vệ đều nằm trong cùng DB transaction**, handler có thể đạt **effectively once** cho tác dụng phụ ở chính database đó dù broker giao nhiều lần.

**Sai:** “Có bảng inbox là RabbitMQ chỉ giao đúng một lần” hoặc “một transaction PostgreSQL bao luôn RabbitMQ ACK và HTTP API”.

- RabbitMQ vẫn có thể giao nhiều lần.
- Consumer vẫn cần ACK trên đúng channel sau COMMIT.
- Một API ngoài DB (email/payment) **không tự trở thành atomic** với inbox; cần outbox, idempotency key, reconciliation hoặc saga.
- Nếu nghiệp vụ được cập nhật ở **hai database khác nhau**, một transaction cục bộ chỉ bao trùm DB của nó.

### 2.2 Tại sao không ACK ngay khi đọc?

```text
Rủi ro mất nghiệp vụ:
  nhận E1 → ACK → process crash → DB chưa COMMIT

Rủi ro trùng nếu không có inbox:
  nhận E1 → DB COMMIT → crash trước ACK
  → broker redeliver E1 → DB UPDATE lần nữa

Thiết kế đúng:
  nhận E1 → BEGIN
          → INSERT UNIQUE inbox marker
          → UPDATE business data
          → COMMIT
          → ACK
  redelivery E1 → marker tồn tại → không UPDATE nữa → ACK
```

Không thể làm biến mất hoàn toàn “COMMIT xong nhưng ACK chưa tới”. Thay vì cố biến RabbitMQ ACK và PostgreSQL COMMIT thành một transaction giả, ta **thiết kế để redelivery không gây side effect trùng**.

## 3. Chọn khóa idempotency: `eventId` cần ổn định theo logical event

Một message minh họa:

```json
{
  "eventId": "evt-points-2026-0001",
  "eventType": "points.awarded",
  "schemaVersion": 1,
  "accountId": "acct-1001",
  "points": 100
}
```

| Định danh | Ai gán? | Dùng để làm gì? |
|---|---|---|
| `eventId` trong payload/metadata contract | Producer tại lúc tạo **logical event**. | Khóa chống tác dụng phụ trùng, ổn định qua publish retry và consumer redelivery. |
| AMQP `BasicProperties.messageId` | Publisher. | Correlation, logging; nên mang cùng `eventId` theo contract nhưng broker không tự kiểm tra unique. |
| `deliveryTag` | Broker, theo **mỗi channel**. | Chỉ dùng `basicAck`/`basicNack`/`basicReject` đúng channel. Không dùng làm inbox key. |
| `redelivered` | Broker. | Tín hiệu bổ trợ cho diagnostics; không đáng tin để quyết định có xử lý lần đầu hay không. |
| `correlationId` | Producer/workflow. | Trace request hoặc saga; có thể bao nhiều events, không nhất thiết unique event. |
| `operationId`/idempotency key bên ngoài | Ứng dụng/nhà cung cấp. | Chống lặp HTTP side effect theo hợp đồng provider; scope khác inbox. |

### 3.1 Vì sao không chỉ unique `eventId` trên toàn hệ thống?

Một message `points.awarded` có thể được **hai handlers hợp lệ** tiêu thụ riêng:

- `loyalty-points-v1` cộng điểm.
- `engagement-analytics-v1` thống kê điểm.

Cả hai **đều cần chạy một lần** cho cùng `eventId`. Nếu chia sẻ một inbox unique duy nhất theo `event_id` mà không có scope handler, handler thứ hai có thể bị coi là duplicate của handler thứ nhất và bỏ qua nghiệp vụ. Vì vậy thiết kế minh họa dùng **composite primary key `(handler_name, event_id)`**.

**Phạm vi scope là quyết định nghiệp vụ:** có thể dùng `(consumer_group, eventId)`, `(subscriberId,eventId)`, hoặc `(handlerId,eventId,projectionVersion)` khi rebuild projection. Thay đổi tên handler để chạy lại **không** phải cách chữa lỗi duplicate tùy tiện; cần quy trình replay/schema migration và lý do rõ ràng.

### 3.2 Stable ID qua retry và redrive

Khi publisher timeout trước confirm, **không tự tạo UUID mới** cho cùng logical event trong mỗi lần thử. Hai messages có event IDs khác nhau sẽ vượt qua unique constraint và được cộng điểm hai lần.

Nếu **business event thật sự mới** (ví dụ một lần thưởng điểm khác), phải có `eventId` mới. Không dùng `accountId` một mình làm inbox key: một tài khoản có thể nhận nhiều event cộng điểm hợp lệ.

## 4. Schema PostgreSQL: khóa chính và audit nằm ở đâu?

Lab thiết kế ba bảng, tất cả nằm trong **một PostgreSQL database**:

```mermaid
erDiagram
    CONSUMER_INBOX {
      varchar handler_name PK
      varchar event_id PK
      char payload_sha256
      timestamptz processed_at
    }
    LOYALTY_POINTS {
      varchar account_id PK
      bigint total_points
    }
    POINTS_LEDGER {
      varchar handler_name PK
      varchar event_id PK
      varchar account_id
      bigint points
      timestamptz applied_at
    }
    CONSUMER_INBOX ||--|| POINTS_LEDGER : "đã xử lý / audit"
    LOYALTY_POINTS ||--o{ POINTS_LEDGER : "được cộng điểm từ"
```

### 4.1 DDL đầy đủ

```sql
CREATE TABLE IF NOT EXISTS consumer_inbox (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    payload_sha256  char(64) NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE IF NOT EXISTS loyalty_points (
    account_id      varchar(100) PRIMARY KEY,
    total_points    bigint NOT NULL DEFAULT 0
                    CHECK (total_points >= 0)
);

CREATE TABLE IF NOT EXISTS points_ledger (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    account_id      varchar(100) NOT NULL,
    points          bigint NOT NULL CHECK (points > 0),
    applied_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE INDEX IF NOT EXISTS idx_consumer_inbox_processed_at
    ON consumer_inbox(processed_at);

CREATE INDEX IF NOT EXISTS idx_points_ledger_account_time
    ON points_ledger(account_id, applied_at);
```

**Điểm cốt lõi:** `PRIMARY KEY(handler_name,event_id)` tạo **unique index được PostgreSQL thực thi nguyên tử** — kể cả nhiều consumers/instances cùng xử lý E1 đồng thời. Một map Java cục bộ hay Redis GET-then-SET không cùng transaction DB **không** thay thế được unique constraint.

### 4.2 Vì sao cả inbox và ledger đều có khóa chính?

- `consumer_inbox` là **dấu handler đã xử lý event** và nơi lưu payload hash để kiểm tra duplicate/collision.
- `points_ledger` là **dấu tác động nghiệp vụ**/audit; PK của nó là một lớp bảo vệ phụ và giúp đối soát.
- `loyalty_points` là aggregate được cập nhật cộng dồn.

Cả ba **phải được ghi trong cùng transaction**. Nếu ứng dụng insert inbox trước trong một transaction riêng rồi mới cộng điểm sau, crash ở giữa sẽ tạo **dấu đã xử lý nhưng business effect chưa có**; lần redelivery thấy inbox và bỏ qua sai.

### 4.3 Inbox nên ghi `PROCESSED` hay `PROCESSING`?

Ở mẫu **single transaction** này, dòng inbox được INSERT ngay đầu transaction **nhưng chưa visible** đối với transaction khác cho tới khi transaction COMMIT. Vì vậy chỉ nên coi sự hiện diện dòng đã commit là **processed**. Không cần trạng thái `PROCESSING` bền vững.

Ở mô hình **long-running asynchronous job**, có thể cần trạng thái `RECEIVED/PROCESSING/PROCESSED/FAILED`, claim lease, expiration và recovery worker. Khi đó **không** được ACK chỉ vì có dòng `PROCESSING`: record đó phải chứng minh một **durable handoff** và có worker tiếp tục hoàn thành. Đây là một kiến trúc khác với transaction inbox đơn giản trong bài này.

## 5. Thuật toán transaction: insert inbox trước, hiệu ứng nghiệp vụ sau

### 5.1 Pseudocode

```text
onMessage(delivery):
    parse + validate eventId, schema, accountId, points
    digest = SHA256(raw_message_bytes)
    BEGIN database transaction
        INSERT consumer_inbox(handler, eventId, digest)
        ON CONFLICT (handler, eventId) DO NOTHING
        RETURNING eventId

        if INSERT succeeded:
            INSERT points_ledger(handler, eventId, accountId, points)
            UPSERT loyalty_points(accountId, increment points)
            COMMIT
            basicAck(deliveryTag)

        else:
            SELECT payload_sha256 FROM consumer_inbox
                WHERE handler = ? AND eventId = ?
            if existing hash equals digest:
                COMMIT (no new business change)
                basicAck(deliveryTag)
            else:
                ROLLBACK
                quarantine as EVENT_ID_COLLISION
    on database transient failure:
        ROLLBACK
        delayed retry / bounded NACK
    on permanent invalid payload:
        reject requeue=false to quarantine DLX
```

**Bắt buộc:** không tách `INSERT consumer_inbox` và cập nhật nghiệp vụ qua **hai transactions**. Nếu business write lỗi, rollback phải loại luôn marker để redelivery có thể xử lý lại sau khi lỗi được khắc phục.

### 5.2 SQL dùng `ON CONFLICT DO NOTHING RETURNING`

```sql
BEGIN;

INSERT INTO consumer_inbox (
    handler_name, event_id, payload_sha256
)
VALUES (
    'loyalty-points-v1',
    'evt-points-2026-0001',
    '9f5a...demo-hash...'
)
ON CONFLICT (handler_name, event_id) DO NOTHING
RETURNING event_id;

-- Nếu trả 1 row: event mới → thực hiện business writes.
-- Nếu 0 row: cần SELECT digest cũ, so sánh;
--             KHÔNG cộng điểm nữa nếu đúng duplicate.

COMMIT;
```

`9f5a...demo-hash...` chỉ là placeholder giải thích. Khi thực thi phải dùng **SHA-256 hex 64 ký tự thực** và JDBC prepared statement; đừng paste SQL này vào production như một transaction hoàn chỉnh.

### 5.3 Cạnh tranh giữa hai consumers không phá tính duy nhất

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant DB as PostgreSQL (unique index)
    A->>DB: BEGIN; INSERT inbox (handler,E1)
    B->>DB: BEGIN; INSERT inbox (handler,E1)
    Note over DB: B chờ quyết định conflict của A
    A->>DB: UPDATE business + COMMIT
    DB-->>A: COMMIT OK, E1 đã xử lý
    DB-->>B: ON CONFLICT DO NOTHING → 0 rows
    B->>DB: SELECT digest cũ, verify
    B->>DB: COMMIT (no business write)
    Note over A,B: Cả hai có thể ACK delivery riêng
```

Trong PostgreSQL, unique index phối hợp khóa/transaction để một `INSERT` có thể **chờ transaction cạnh tranh COMMIT/ROLLBACK**. Nếu A **ROLLBACK**, B có thể INSERT thành công và trở thành người thực hiện nghiệp vụ. Vì vậy “0 rows” không nên tự suy trước khi biết transaction xung đột đã resolved; SQL statement sẽ tuân ngữ nghĩa concurrency của DB.

**Isolation:** ví dụ dùng PostgreSQL mặc định `READ COMMITTED`. Với transaction ở `REPEATABLE READ`/`SERIALIZABLE` hoặc lock timeout, có thể gặp serialization errors/visibility subtleties; cần **retry toàn bộ transaction** theo SQLSTATE thích hợp chứ không nhảy thẳng tới ACK.

### 5.4 Hash/identity: duplicate cùng nội dung khác JSON formatting

Mẫu lưu `SHA-256(raw message bytes)` dễ làm lab nhưng có giới hạn: JSON

```json
{"eventId":"E1","accountId":"A1","points":100}
```

và

```json
{
  "points": 100,
  "accountId": "A1",
  "eventId": "E1"
}
```

có thể **cùng ý nghĩa** nhưng hash bytes khác. Một contract production có thể hash **canonical payload** (normalize key order, numeric format, encoding), hoặc so sánh các trường nghiệp vụ bất biến + event type/schema version.

**Không** bỏ hẳn collision check để “xử lý duplicate dễ hơn”. Khi producer tái sử dụng cùng event ID cho **hai sự kiện khác nội dung**, việc âm thầm ACK cái sau có thể che giấu lỗi integrity nghiêm trọng.

## 6. Cửa sổ lỗi và hành động đúng

| Thời điểm xảy ra lỗi | Database | Trạng thái RabbitMQ | Điều handler phải làm |
|---|---|---|---|
| Crash trước khi BEGIN | Chưa đổi | Delivery chưa ACK; có thể redeliver | Xử lý như event mới. |
| Crash sau inbox INSERT nhưng **trước COMMIT** | Transaction rollback (kể cả marker và business write) | Redelivery | INSERT lại, xử lý bình thường. |
| Lỗi business SQL; rollback thành công | Marker cũng rollback | Chưa ACK | Retry có backoff/budget, không đánh dấu processed. |
| **COMMIT thành công** nhưng crash trước ACK | Marker + effect đã commit | Broker có thể redeliver | Conflict + hash match → ACK không cộng thêm. |
| `basicAck` gửi nhưng connection chết | COMMIT rồi | ACK có thể đến hoặc mất | Nếu redelivery, dedupe; không assume duplicate bất khả thi. |
| DB timeout ở `COMMIT` (outcome chưa rõ) | Có thể đã commit hoặc rollback | Chưa ACK | Reconcile bằng unique key/DB state; không tạo event ID mới. |
| Message malformed | Chưa ghi DB | Reject requeue=false | Quarantine với DLX/binding hợp lệ. |
| Same event ID nhưng digest khác | Giữ effect cũ | Reject/incident | Không cộng lần hai; điều tra producer conflict. |
| DLX/target không khả dụng lúc reject | DB chưa ghi | Với at-most-once dead-lettering có thể mất bản | Quản trị topology, DLQ capacity, cân nhắc quorum at-least-once. |
| Quorum delivery-limit đạt trước khi handler sửa lỗi | Có thể chưa commit | Dead-letter/drop theo DLX | Đối chiếu version/limit và inbox, không mặc định payload poison. |

### 6.1 DB COMMIT outcome UNKNOWN

Nếu JDBC `commit()` ném connection error, **không** chắc chắn DB rollback. Consumer có thể dừng và để broker redeliver (hoặc NACK sau khi đóng transaction connection theo policy); lần sau kiểm tra inbox/ledger. Nếu marker đã commit cùng business effect, duplicate path ACK; nếu chưa, xử lý như mới.

**Không** ACK chỉ vì JDBC timeout “có lẽ DB đã lưu”, cũng không cố ghi thêm cùng event ID bằng một đường không qua unique constraint.

### 6.2 RabbitMQ delivery tag không phải durable marker

Ack tag=7 trên channel A rồi chuyển sang channel B để ACK tag=7 là sai. RabbitMQ đóng channel nếu ACK tag không hợp lệ; message chưa settle có thể requeue. Bảng inbox cần được thiết kế cho **redelivery qua nhiều channels, processes và nodes**, không phụ thuộc tag.

## 7. Thiết kế SQL bảo vệ aggregate và audit

### 7.1 Cộng điểm bằng UPSERT nguyên tử

```sql
INSERT INTO loyalty_points(account_id, total_points)
VALUES (:accountId, :points)
ON CONFLICT (account_id)
DO UPDATE SET total_points =
    loyalty_points.total_points + EXCLUDED.total_points;
```

Trong cùng DB transaction, một event mới đã insert inbox có thể cộng điểm rồi ghi ledger. PostgreSQL phối hợp row locks ở `loyalty_points` để hai **sự kiện khác nhau** cùng cộng điểm một account không làm mất update theo kiểu read-modify-write ở application.

**Không làm:** đọc `total_points` về Java, cộng rồi `UPDATE total_points=?` không có locking/version check dưới concurrent consumers. Hai sự kiện khác nhau có thể ghi đè nhau dù inbox của từng event là unique.

### 7.2 Ledger là nguồn đối soát

```sql
INSERT INTO points_ledger(
    handler_name, event_id, account_id, points
)
VALUES (
    :handler, :eventId, :accountId, :points
);
```

Primary key của ledger cũng là `(handler_name,event_id)`, giúp phát hiện data corruption ngoài inbox. Có thể so sánh `SUM(points_ledger.points)` với `loyalty_points.total_points` theo account khi toàn bộ điểm đều do luồng này tạo, sau khi xét điều chỉnh/trừ điểm theo domain.

### 7.3 Không dùng database unique constraint để bảo đảm thứ tự events

Hai events khác nhau `E1` và `E2` đều được phép xử lý một lần, nhưng **không** có nghĩa E1 xử lý trước E2. Nếu domain cần ordering theo account/order, cần sequence per aggregate, optimistic locking, routing theo key/partition, single-active-consumer theo điều kiện phù hợp, hoặc state machine xử lý event out-of-order.

Inbox giải quyết **duplicate side effect**, không giải quyết **ordering** hoặc **distributed transaction**.

## 8. Lab end-to-end: RabbitMQ + PostgreSQL + Java 17

Lab xử lý event `points.awarded`. Hai deliveries cùng `eventId` phải cùng dẫn tới **một** dòng inbox, **một** dòng ledger và **một** lần cộng `loyalty_points`.

### 8.1 Topology và trách nhiệm từng thành phần

```mermaid
flowchart LR
    P["Publisher Java\nmessageId=eventId\nconfirm ACK/NACK"] --> W[("lab.inbox.003.points.q\nclassic, durable")]
    W --> C["Java consumer\nmanual ACK"]
    C -->|"BEGIN + unique inbox\nledger + points, COMMIT"| DB[("PostgreSQL\nconsumer_inbox\npoints_ledger\nloyalty_points")]
    C -->|"ACK sau COMMIT/dedupe"| W
    C -->|"Invalid ID / collision\nREJECT requeue=false"| X{"lab.inbox.003.dead.x"}
    X -->|"key=invalid"| D[("lab.inbox.003.dead.q\nquarantine")]
```

| Tài nguyên | Tên / setting | Vai trò |
|---|---|---|
| Source queue | `lab.inbox.003.points.q`, classic durable | Nhận events; chỉ giao cho một consumer lab mỗi lần. |
| DLX | `lab.inbox.003.dead.x`, direct durable | Định tuyến invalid event/collision ra ngoài work queue. |
| DLQ | `lab.inbox.003.dead.q`, durable | Giữ message cần kiểm tra; không tự sửa lỗi. |
| PostgreSQL | `inbox_lab` | Giữ inbox/ledger/points trong **một transaction**. |
| `consumer_inbox` | PK `(handler_name,event_id)` | Chặn duplicate effects. |
| `points_ledger` | PK `(handler_name,event_id)` | Audit. |
| `loyalty_points` | PK `account_id` | Tổng điểm thưởng. |

**Tại sao dùng classic queue?** Bài này minh họa inbox/ACK và không phụ thuộc semantics đặc thù quorum delivery-limit. Cùng thuật toán inbox vẫn hữu ích cho **quorum queue**, nhưng nếu dùng quorum, cần kiểm tra RabbitMQ version, delivery limit và DLX strategy để không làm mất poison messages ngoài ý muốn.

### 8.2 Các command của lab

| Mode | Hành động |
|---|---|
| `setup` | Declare DLX, DLQ, source và ba bảng PostgreSQL. |
| `publish <eventId> <accountId> <points>` | Publish JSON hợp lệ, message persistent, publisher confirm. |
| `publish-bad <eventId>` | Publish JSON hỏng có message ID hợp lệ. |
| `receive-once` | Nhận một delivery, validate → atomic inbox + business writes → ACK, hoặc quarantine/requeue. |
| `receive-fail-before-commit` | Tạo lỗi giả lập **sau insert inbox nhưng trước cập nhật business**; rollback, NACK requeue=true một lần. |
| `receive-hold-after-commit` | COMMIT trước, rồi chờ Enter **trước ACK**; Ctrl+C để mô phỏng crash. |
| `inspect` | Passive queue stats, đọc inbox/ledger và aggregate điểm. |
| `inspect-dead` | Nhận một DLQ delivery, in `x-death` và NACK requeue=true để giữ lại; có tác dụng lên delivery state. |

### 8.3 Môi trường và phiên bản

- Java 17+, Maven 3.9+.
- RabbitMQ AMQP endpoint truy cập được từ môi trường test, vhost riêng nếu có thể.
- PostgreSQL 15/16 hoặc tương đương có `INSERT ON CONFLICT`.
- User RabbitMQ có configure/read/write đối với lab queues/exchanges.
- User PostgreSQL có quyền tạo schema/bảng trong **database test** và insert/select/update vào ba bảng.
- Không có consumer khác đọc source queue trong khi chạy các test theo thứ tự.

**Không dùng dữ liệu điểm thưởng thật.** Lab không bật HTTPS/TLS để làm gọn lệnh chạy trên localhost. Production phải dùng TLS/secret manager, pooling, timeouts, quota, alert và topology quản trị riêng.

### 8.4 PostgreSQL test qua Docker (tùy chọn)

Nếu chưa có PostgreSQL lab, một ví dụ Docker CLI với volume bền vững:

```bash
# Dùng terminal riêng; không lưu password thật trong tài liệu.
export PG_PASSWORD='CHOOSE_A_LOCAL_TEST_PASSWORD'

docker run -d --name inbox-003-postgres \
  -e POSTGRES_DB=inbox_lab \
  -e POSTGRES_USER=lab_user \
  -e POSTGRES_PASSWORD="$PG_PASSWORD" \
  -p 127.0.0.1:15432:5432 \
  -v inbox003_pgdata:/var/lib/postgresql/data \
  postgres:16

export PG_URL='jdbc:postgresql://127.0.0.1:15432/inbox_lab'
export PG_USER='lab_user'
```

**Windows PowerShell:**

```powershell
$env:PG_PASSWORD = Read-Host "PostgreSQL lab password"
$env:PG_URL = "jdbc:postgresql://127.0.0.1:15432/inbox_lab"
$env:PG_USER = "lab_user"

docker run -d --name inbox-003-postgres -e POSTGRES_DB=inbox_lab -e POSTGRES_USER=lab_user -e POSTGRES_PASSWORD=$env:PG_PASSWORD -p "127.0.0.1:15432:5432" -v inbox003_pgdata:/var/lib/postgresql/data postgres:16
```

Đây là *lựa chọn thực hành*, không phải yêu cầu cài Docker trên máy production. Database password chỉ là mật khẩu lab; tránh hardcode trong `pom.xml`, source code, logs và shell history production. Nếu container đã có tên đó, không chạy lại `docker run`; dùng PostgreSQL lab hiện hữu có sự cho phép.

Đợi PostgreSQL sẵn sàng bằng `docker logs inbox-003-postgres` hoặc:

```bash
docker exec inbox-003-postgres \
  pg_isready -U lab_user -d inbox_lab
```

**Lưu ý:** container có volume giữ dữ liệu qua restart; lần sau bảng inbox/ledger/points vẫn tồn tại. Muốn chạy một vòng hoàn toàn sạch, dùng **database/vhost lab mới**, không tự xóa các bảng đang chứa dữ liệu của người khác.

### 8.5 Kết nối RabbitMQ qua environment

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ test password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ test password"
```

RabbitMQ user `guest` thường chỉ được đăng nhập từ localhost. Java lab **yêu cầu** `PG_PASSWORD` và `RABBITMQ_PASS` không rỗng, thay vì nhúng credentials vào file nguồn.

## 9. Maven project

### 9.1 Cấu trúc

```text
rabbitmq-inbox-consistency-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── InboxConsistencyLab.java
```

### 9.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-inbox-consistency-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.19.2</version>
        </dependency>

        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>42.7.5</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Đây là các phiên bản minh họa cho cách sử dụng thư viện. Production nên dùng dependency BOM/platform constraints và kiểm tra CVEs/support policy. Bản Markdown này **chưa chạy biên dịch Java/Maven** trong module; code được cung cấp để người học tạo project lab riêng.

## 10. Mã Java phần 1 — kết nối, topology và validate

Nối các khối Java ở **mục 10–12** liên tiếp, không thêm `package` giữa chừng, vào **một file** `src/main/java/demo/InboxConsistencyLab.java`. Khối ở mục 10 mở class, khối cuối ở mục 12 đóng class.

### 10.1 Imports, constants và ConnectionFactory

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class InboxConsistencyLab {

    private static final String WORK =
            "lab.inbox.003.points.q";
    private static final String DLX =
            "lab.inbox.003.dead.x";
    private static final String DEAD =
            "lab.inbox.003.dead.q";
    private static final String DEAD_KEY = "invalid";

    private static final String HANDLER = "loyalty-points-v1";
    private static final ObjectMapper JSON = new ObjectMapper();

    private record Award(
            String eventId, String accountId, long points) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String reason) {
            super(reason);
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required env variable: " + key);
        }
        return value;
    }

    private static ConnectionFactory rabbitFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "lab-admin"));
        cf.setPassword(required("RABBITMQ_PASS"));
        cf.setRequestedHeartbeat(30);
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection dbConnection()
            throws SQLException {

        return DriverManager.getConnection(
                env("PG_URL",
                    "jdbc:postgresql://127.0.0.1:15432/inbox_lab"),
                env("PG_USER", "lab_user"),
                required("PG_PASSWORD"));
    }

    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
                DEAD, true, false, false,
                Map.of("x-queue-type", "classic"));

        ch.queueBind(DEAD, DLX, DEAD_KEY);

        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (java.sql.Connection db = dbConnection();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS consumer_inbox (
                    handler_name varchar(100) NOT NULL,
                    event_id varchar(128) NOT NULL,
                    payload_sha256 char(64) NOT NULL,
                    processed_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS loyalty_points (
                    account_id varchar(100) PRIMARY KEY,
                    total_points bigint NOT NULL DEFAULT 0
                                 CHECK (total_points >= 0)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS points_ledger (
                    handler_name varchar(100) NOT NULL,
                    event_id varchar(128) NOT NULL,
                    account_id varchar(100) NOT NULL,
                    points bigint NOT NULL CHECK (points > 0),
                    applied_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (handler_name, event_id)
                )
                """);
        }

        System.out.println(
                "Ready: RabbitMQ work/DLX/DLQ + PostgreSQL schema.");
    }

    private static void validateId(
            String label, String value) {

        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new InvalidEvent(
                    label + " INVALID_ID");
        }
    }

    private static Award parseEvent(
            byte[] body, String messageId) {

        final JsonNode root;

        try {
            root = JSON.readTree(body);
        } catch (JsonProcessingException e) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception e) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()) {
            throw new InvalidEvent("INVALID_JSON_OBJECT");
        }
        if (!"points.awarded".equals(
                root.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_EVENT_TYPE");
        }
        if (root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent("UNSUPPORTED_SCHEMA");
        }

        String eventId = root.path("eventId").asText("");
        String accountId = root.path("accountId").asText("");
        long points = root.path("points").asLong(-1);

        validateId("eventId", eventId);
        validateId("accountId", accountId);

        if (points < 1 || points > 1_000) {
            throw new InvalidEvent("INVALID_POINTS");
        }
        if (!eventId.equals(messageId)) {
            throw new InvalidEvent(
                    "MESSAGE_ID_EVENT_ID_MISMATCH");
        }

        return new Award(eventId, accountId, points);
    }

    private static String sha256(byte[] body) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(body));
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 not available", impossible);
        }
    }
```

**Lưu ý về dữ liệu:** Với validation, broker `messageId` phải khớp `eventId` trong payload; RabbitMQ không tự bảo đảm điều này. Phần `sha256` tính trên **raw bytes**, vì vậy format/whitespace JSON khác sẽ có hash khác, dù business fields có thể giống. Đây là lựa chọn minh họa rõ ràng; một hợp đồng production có thể canonicalize payload và validate signature/schema trước khi tính fingerprint.

### 10.2 Publisher với publisher confirms và mandatory routing

```java
    private static void publish(
            com.rabbitmq.client.Connection connection,
            String eventId,
            String accountId,
            long points,
            boolean malformed) throws Exception {

        validateId("eventId", eventId);
        validateId("accountId", accountId);

        if (!malformed && (points < 1 || points > 1_000)) {
            throw new IllegalArgumentException(
                    "points must be 1..1000");
        }

        String payload = malformed
                ? "{\"eventId\":"
                : """
                    {"eventId":"%s","eventType":"points.awarded",
                     "schemaVersion":1,
                     "accountId":"%s","points":%d}
                    """.formatted(
                        eventId, accountId, points).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .type("points.awarded")
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        try (Channel ch = connection.createChannel()) {
            ch.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            ch.addReturnListener((replyCode, replyText,
                    exchange, routingKey, properties, body) -> {

                returned.set(true);
                System.err.println(
                        "BASIC.RETURN reason=" + replyText
                        + " messageId=" + properties.getMessageId());
            });

            ch.basicPublish(
                    "",      // default exchange
                    WORK,    // queue name là routing key
                    true,    // mandatory
                    props,
                    payload.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish unroutable, not success.");
            }

            System.out.println(
                    "PUBLISH CONFIRMED eventId=" + eventId
                    + " accountId=" + accountId
                    + " points=" + points
                    + " malformed=" + malformed);
        }
    }
```

**Hạn chế:** Publisher lab gửi từng message và chờ confirm tuần tự. Khi ứng dụng publish throughput cao, cần bounded outstanding confirms và mapping sequence/correlation ID; `AtomicBoolean` dùng cho **một in-flight publish** ở đây không đủ khi gửi song song. Confirm ACK nghĩa broker đã xác nhận publish ban đầu, **không** nghĩa consumer đã commit hoặc DLX đã chuyển thành công sau này.

## 11. Mã Java phần 2 — atomic inbox transaction và xử lý delivery

### 11.1 Transaction PostgreSQL với unique constraint

```java
    private static boolean applyOnce(
            Award award,
            byte[] raw,
            boolean simulateFailureBeforeCommit)
            throws SQLException {

        String fingerprint = sha256(raw);

        try (java.sql.Connection db = dbConnection()) {
            db.setAutoCommit(false);

            try {
                boolean isNew;

                // Unique key phải được PostgreSQL bảo vệ.
                // Không tự SELECT trước rồi INSERT vì race condition.
                try (PreparedStatement insert = db.prepareStatement("""
                        INSERT INTO consumer_inbox (
                            handler_name, event_id, payload_sha256
                        ) VALUES (?, ?, ?)
                        ON CONFLICT (handler_name, event_id)
                        DO NOTHING
                        RETURNING event_id
                        """)) {

                    insert.setString(1, HANDLER);
                    insert.setString(2, award.eventId());
                    insert.setString(3, fingerprint);

                    try (ResultSet rs = insert.executeQuery()) {
                        isNew = rs.next();
                    }
                }

                if (isNew) {
                    if (simulateFailureBeforeCommit) {
                        // Test: inbox INSERT CHƯA commit;
                        // rollback phải loại cả marker.
                        throw new SQLException(
                                "Synthetic failure before commit",
                                "08006");
                    }

                    // Lưu audit effect trong CÙNG transaction.
                    try (PreparedStatement ledger =
                                 db.prepareStatement("""
                                    INSERT INTO points_ledger(
                                        handler_name,
                                        event_id,
                                        account_id,
                                        points
                                    ) VALUES (?, ?, ?, ?)
                                    """)) {

                        ledger.setString(1, HANDLER);
                        ledger.setString(2, award.eventId());
                        ledger.setString(3, award.accountId());
                        ledger.setLong(4, award.points());
                        ledger.executeUpdate();
                    }

                    // UPSERT cộng dồn nguyên tử:
                    // không read-modify-write bằng Java.
                    try (PreparedStatement balance =
                                 db.prepareStatement("""
                                    INSERT INTO loyalty_points(
                                        account_id, total_points
                                    ) VALUES (?, ?)
                                    ON CONFLICT (account_id)
                                    DO UPDATE
                                    SET total_points =
                                        loyalty_points.total_points
                                        + EXCLUDED.total_points
                                    """)) {

                        balance.setString(1, award.accountId());
                        balance.setLong(2, award.points());
                        balance.executeUpdate();
                    }

                } else {
                    // Event này đã có marker COMMITTED bởi
                    // worker trước hoặc transaction cạnh tranh.
                    String oldHash;

                    try (PreparedStatement query =
                                 db.prepareStatement("""
                                    SELECT payload_sha256
                                    FROM consumer_inbox
                                    WHERE handler_name=?
                                      AND event_id=?
                                    """)) {

                        query.setString(1, HANDLER);
                        query.setString(2, award.eventId());

                        try (ResultSet rs = query.executeQuery()) {
                            if (!rs.next()) {
                                // Trường hợp isolation/visibility
                                // bất thường: retry, KHÔNG ACK.
                                throw new SQLException(
                                        "Inbox marker not visible",
                                        "40001");
                            }
                            oldHash = rs.getString(1).trim();
                        }
                    }

                    if (!fingerprint.equals(oldHash)) {
                        throw new InvalidEvent(
                                "EVENT_ID_COLLISION");
                    }

                    // Đối chiếu thêm ledger làm guardrail:
                    // inbox đã commit phải đi với effect.
                    try (PreparedStatement check =
                                 db.prepareStatement("""
                                    SELECT account_id, points
                                    FROM points_ledger
                                    WHERE handler_name=?
                                      AND event_id=?
                                    """)) {

                        check.setString(1, HANDLER);
                        check.setString(2, award.eventId());

                        try (ResultSet rs = check.executeQuery()) {
                            if (!rs.next()) {
                                throw new InvalidEvent(
                                        "MISSING_BUSINESS_LEDGER");
                            }

                            if (!award.accountId().equals(
                                    rs.getString(1))
                                    || award.points()
                                    != rs.getLong(2)) {

                                throw new InvalidEvent(
                                        "BUSINESS_EFFECT_CONFLICT");
                            }
                        }
                    }

                    // Không chạy lại ledger / UPSERT points.
                }

                db.commit();
                return isNew;

            } catch (SQLException | RuntimeException failure) {

                // Rollback inbox và business effect cùng lúc.
                // Nếu commit outcome mơ hồ, rollback ở đây
                // KHÔNG chứng minh commit chưa xảy ra.
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            }
        }
    }
```

### 11.2 Vì sao đây không phải `SELECT` rồi `INSERT`?

Một cách phổ biến nhưng sai dưới concurrency:

```java
// SAI: hai consumers có thể cùng thấy chưa có event.
if (!existsInInbox(eventId)) {
    creditPoints(accountId, points);
    insertInbox(eventId);
}
```

Cả A/B có thể cùng `exists=false` trước khi bất kỳ transaction nào INSERT. Unique constraint có thể làm **một transaction rollback** nếu mọi thao tác ở cùng transaction; nhưng code check trước vẫn không giải quyết đúng race/identity. Phải để **INSERT có unique constraint làm operation claim đầu tiên** bên trong transaction; sau khi biết `isNew` mới áp business update.

### 11.3 Xử lý delivery và consumer ACK

```java
    private static void receiveOne(
            Channel channel,
            boolean simulateFailureBeforeCommit,
            boolean holdAfterCommit) throws Exception {

        GetResponse delivery = channel.basicGet(
                WORK, false); // NO autoAck

        if (delivery == null) {
            System.out.println("No Ready message on work queue.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "DELIVERY messageId=" + messageId
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver()
                + ", tag=" + tag);

        try {
            Award award = parseEvent(
                    delivery.getBody(), messageId);

            boolean newEffect = applyOnce(
                    award,
                    delivery.getBody(),
                    simulateFailureBeforeCommit);

            System.out.println(
                    "PostgreSQL COMMIT OK; new business effect="
                    + newEffect + ", eventId=" + award.eventId());

            if (holdAfterCommit) {
                System.out.println(
                    "AFTER DB COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Press Ctrl+C NOW to simulate crash "
                    + "and force redelivery.");
                System.out.println(
                    "Or press Enter to allow normal ACK.");

                int input = System.in.read();
                if (input < 0) {
                    // Non-interactive terminal:
                    // chưa ACK, đóng connection để redeliver.
                    throw new IllegalStateException(
                            "Interactive input required");
                }
            }

            // ACK CHỈ sau khi commit/dedupe thành công.
            channel.basicAck(tag, false);
            System.out.println("ACK after commit/dedupe.");

        } catch (InvalidEvent invalid) {
            // Collision hoặc invalid contract: không
            // tự ghi thêm điểm, cách ly để điều tra.
            System.err.println(
                    "QUARANTINE messageId=" + messageId
                    + " errorCode=" + invalid.getMessage());

            channel.basicReject(tag, false);

        } catch (SQLException dbFailure) {
            // 1 lệnh/1 delivery trong lab, không hot loop.
            // Nếu COMMIT outcome UNKNOWN, lần tới
            // unique key + ledger sẽ đối soát.
            System.err.println(
                    "DATABASE FAILED/UNKNOWN messageId="
                    + messageId
                    + ", sqlState=" + dbFailure.getSQLState());

            channel.basicNack(tag, false, true);

            System.err.println(
                    "Requeued once; production needs "
                    + "bounded delayed retry/backoff.");
        }
    }
```

**Lưu ý:** `channel.basicReject(tag,false)` chỉ đảm bảo source queue cố gắng dead-letter theo DLX; classic at-most-once DLX **không** bảo đảm target đã nhận khi exchange/binding/target lỗi. Production quan trọng cần giám sát và chọn durability/at-least-once quorum DLX khi đáp ứng yêu cầu.

### 11.4 Không ACK khi status chưa chắc chắn

Nếu `db.commit()` throw vì mất kết nối, marker có thể đã commit mà client chưa nhận response. Code ở lab NACK requeue một lần để broker có cơ hội redeliver; **trước lần business write kế tiếp** vẫn đi qua unique insert/ledger check. Production nên phân loại SQLSTATE cụ thể, DB/connection health, đặt retry budget/backoff, và có thể ngắt listener/pause khi database outage diện rộng để tránh retry storm.

Đừng bắt mọi RuntimeException rồi `basicAck` cho qua; điều đó biến DB inconsistency thành message loss. Những exception chưa xác định **không tự động đồng nghĩa poison**.

## 12. Mã Java phần 3 — quan sát và command line

### 12.1 Inspect RabbitMQ + PostgreSQL

```java
    private static void inspect(Channel channel)
            throws Exception {

        for (String q : new String[] {WORK, DEAD}) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(q);

            System.out.printf(
                    "%s Ready=%d, consumer subscriptions=%d%n",
                    q,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db = dbConnection();
             Statement statement = db.createStatement()) {

            try (ResultSet rs = statement.executeQuery("""
                    SELECT handler_name, event_id,
                           payload_sha256, processed_at
                    FROM consumer_inbox
                    ORDER BY processed_at DESC
                    LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "INBOX handler=%s eventId=%s hash=%s%n",
                            rs.getString(1),
                            rs.getString(2),
                            rs.getString(3).trim());
                }
            }

            try (ResultSet rs = statement.executeQuery("""
                    SELECT account_id, total_points
                    FROM loyalty_points
                    ORDER BY account_id LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "BALANCE accountId=%s points=%d%n",
                            rs.getString(1),
                            rs.getLong(2));
                }
            }

            try (ResultSet rs = statement.executeQuery("""
                    SELECT handler_name, event_id,
                           account_id, points
                    FROM points_ledger
                    ORDER BY applied_at DESC LIMIT 20
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                            "LEDGER eventId=%s accountId=%s "
                            + "points=%d handler=%s%n",
                            rs.getString(2),
                            rs.getString(3),
                            rs.getLong(4),
                            rs.getString(1));
                }
            }
        }

        System.out.println(
                "Passive queue count is Ready only. "
                + "For Unacked/Total use Management UI/CLI.");
    }

    private static void inspectDead(Channel channel)
            throws Exception {

        // Đây KHÔNG phải read-only peek:
        // basicGet + NACK requeue lại delivery.
        GetResponse delivery = channel.basicGet(
                DEAD, false);

        if (delivery == null) {
            System.out.println("DLQ has no Ready message.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "QUARANTINE messageId="
                    + delivery.getProps().getMessageId());

            System.out.println(
                    "Synthetic body="
                    + new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8));

            Map<String, Object> headers =
                    delivery.getProps().getHeaders();

            if (headers != null) {
                System.out.println(
                        "x-death=" + headers.get("x-death"));
                System.out.println(
                        "x-first-death-reason="
                        + headers.get("x-first-death-reason"));
                System.out.println(
                        "x-first-death-queue="
                        + headers.get("x-first-death-queue"));
            }

        } finally {
            // Giữ lại message điều tra.
            channel.basicNack(tag, false, true);
        }
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  InboxConsistencyLab setup
                  InboxConsistencyLab publish <eventId> <accountId> <points>
                  InboxConsistencyLab publish-bad <eventId>
                  InboxConsistencyLab receive-once
                  InboxConsistencyLab receive-fail-before-commit
                  InboxConsistencyLab receive-hold-after-commit
                  InboxConsistencyLab inspect
                  InboxConsistencyLab inspect-dead
                """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 4) {
            usage();
            return;
        }

        String mode = args[0];

        boolean isPublish = mode.equals("publish");
        boolean isBad = mode.equals("publish-bad");

        if ((isPublish && args.length != 4)
                || (isBad && args.length != 2)
                || (!isPublish && !isBad
                    && args.length != 1)) {
            usage();
            return;
        }

        try (com.rabbitmq.client.Connection broker =
                     rabbitFactory().newConnection();
             Channel channel = broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "publish" -> publish(
                        broker,
                        args[1],
                        args[2],
                        Long.parseLong(args[3]),
                        false);

                case "publish-bad" -> publish(
                        broker, args[1], "not-used", 0, true);

                case "receive-once" -> receiveOne(
                        channel, false, false);

                case "receive-fail-before-commit" ->
                        receiveOne(channel, true, false);

                case "receive-hold-after-commit" ->
                        receiveOne(channel, false, true);

                case "inspect" -> inspect(channel);
                case "inspect-dead" -> inspectDead(channel);

                default -> usage();
            }
        }
    }
}
```

### 12.2 Những giới hạn đã biết của lab

- **Đơn process/lần chạy:** đây là minh họa; PostgreSQL unique index cho phép bảo vệ concurrent processing, nhưng lab không tự khởi chạy một consumer pool/load generator để kiểm thử race.
- **Không dùng production credentials/data:** command in số điểm và event ID giả lập; chỉ dùng tài khoản lab/vhost test.
- **Không có publisher outbox:** mode `publish` chờ confirm nhưng không lưu event vào DB trước publish. Production muốn atomic business write → publish cần transactional outbox riêng.
- **Không có DB connection pool:** dùng `DriverManager` để dễ đọc, production nên dùng `DataSource` + pooling + timeout.
- **Không có robust DLQ transfer:** source classic queue và DLX mặc định at-most-once; khi target thiếu không thể khẳng định message được giữ.
- **Không có distributed transaction RabbitMQ+PostgreSQL:** consumer inbox làm business effects idempotent trong DB, còn ACK vẫn độc lập.
- **Không có retry delay tự động:** `receive-fail-before-commit` làm NACK requeue=true cho đúng một delivery và process kết thúc; production dùng backoff, retry budget, circuit breaker/pause.
- **Không phải read-only:** `inspect-dead` thay đổi delivery state dù requeue=true. Đừng dùng trên quarantine production.
- **Không thay đổi schema/handler version động:** nếu cần reprocess toàn bộ lịch sử, phải lên kế hoạch handler scope và data migration thay vì tự đổi `HANDLER` mỗi lần chạy.

## 13. Thực hành và quan sát từng trường hợp

### 13.1 Tạo topology và schema

Từ thư mục Maven project:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=setup
```

Sau khi `setup` thành công, chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Trong một database/vhost mới, không có message, `consumer_inbox`/`points_ledger`/`loyalty_points` chưa có dữ liệu; các queue Ready=0. Nếu đã chạy trước, các bảng vẫn giữ dữ liệu nên không được mặc định chúng phải trống.

**Cần kiểm tra source queue effective arguments:** `x-dead-letter-exchange=lab.inbox.003.dead.x`, `x-dead-letter-routing-key=invalid`. DLX direct phải có binding `invalid` tới `lab.inbox.003.dead.q`.

### 13.2 Kịch bản A: event đầu tiên, chỉ cộng một lần

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Kỳ vọng log:

```text
PUBLISH CONFIRMED eventId=evt-points-0001 ...
DELIVERY messageId=evt-points-0001 redelivered=false ...
PostgreSQL COMMIT OK; new business effect=true
ACK after commit/dedupe.
INBOX handler=loyalty-points-v1 eventId=evt-points-0001 ...
BALANCE accountId=acct-1001 points=100
LEDGER eventId=evt-points-0001 accountId=acct-1001 points=100 ...
```

**PASS:** có một inbox marker và một ledger row của `evt-points-0001`, aggregate điểm account tăng 100.

### 13.3 Kịch bản B: publisher gửi duplicate cùng event ID/payload

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once
```

Kỳ vọng:

```text
PostgreSQL COMMIT OK; new business effect=false
ACK after commit/dedupe.
```

`loyalty_points.total_points` vẫn **100** nếu chưa có những events khác. `consumer_inbox`/`points_ledger` vẫn có một dòng cho `(loyalty-points-v1,evt-points-0001)`.

**Không dùng `redelivered` để quyết định duplicate:** đây là một *message mới được publisher publish lại*, có thể có `redelivered=false` nhưng mang cùng event ID.

### 13.4 Kịch bản C: event ID collision

Cố tình publish cùng event ID nhưng amount khác:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-0001 acct-1001 777"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect-dead
```

Kỳ vọng:

```text
QUARANTINE messageId=evt-points-0001
errorCode=EVENT_ID_COLLISION
x-first-death-reason=rejected
```

**PASS:** không cộng thêm 777 điểm, business record đầu vẫn giữ nguyên, message collision được cách ly để điều tra producer contract. `x-death.reason=rejected` chỉ là lý do RabbitMQ technical, không thay thế error code application.

### 13.5 Kịch bản D: lỗi DB giữa inbox insert và business write

Dùng một event ID **chưa từng xử lý**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-rollback-001 acct-1001 50"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-fail-before-commit

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Kỳ vọng sau lệnh fail:

```text
DATABASE FAILED/UNKNOWN messageId=evt-points-rollback-001
sqlState=08006
Requeued once; production needs bounded delayed retry/backoff.
```

SQL transaction rollback: **chưa có** marker/ledger cho `evt-points-rollback-001`; account chưa tăng 50. Work queue có thể Ready trở lại nếu không có consumer khác. Chạy lại `receive-once`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once
```

Lần sau thành công, account tăng 50 một lần và inbox row xuất hiện. **PASS:** không có “marker xử lý thành công” bị commit trong khi business write rollback.

### 13.6 Kịch bản E: crash sau COMMIT nhưng trước ACK

Dùng event mới:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish evt-points-crash-001 acct-1001 25"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-hold-after-commit
```

Sau khi console in:

```text
PostgreSQL COMMIT OK; new business effect=true
AFTER DB COMMIT, BEFORE RabbitMQ ACK.
Press Ctrl+C NOW to simulate crash and force redelivery.
Or press Enter to allow normal ACK.
```

**Nhấn Ctrl+C** khi chương trình đang chờ, **không nhấn Enter**. Khi connection/channel được broker đóng hoặc xác định mất, delivery chưa ACK được requeue. Sau đó chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect
```

Kỳ vọng:

```text
DELIVERY messageId=evt-points-crash-001 redelivered=true ...
PostgreSQL COMMIT OK; new business effect=false
ACK after commit/dedupe.
```

**PASS:** account chỉ tăng 25 một lần, inbox/ledger mỗi bảng có một row cho event. Nếu broker chưa thấy connection closed, message có thể vẫn Unacked một lúc; đợi broker xác định connection mất và kiểm tra Ready/Unacked trước khi kết luận.

**Nếu `System.in.read()` gặp stdin không tương tác:** chương trình có thể ném exception trước ACK và đóng connection thay vì dừng ở prompt. Dùng terminal tương tác để quan sát trạng thái chính xác; không kết luận demo thất bại chỉ vì môi trường IDE/CI không hỗ trợ input.

### 13.7 Kịch bản F: JSON hỏng không tạo inbox

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args="publish-bad evt-points-bad-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=receive-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.InboxConsistencyLab \
  -Dexec.args=inspect-dead
```

Kỳ vọng `INVALID_JSON` và message vào DLQ với `x-death.reason=rejected`; database không có marker/ledger cho event đó. Đừng tiếp tục retry JSON hỏng vô hạn; phải điều tra producer serialization.

### 13.8 PowerShell commands

PowerShell trên Windows: với giá trị chứa khoảng trắng, truyền `"-Dexec.args=..."` như một argument được quote:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=publish evt-points-0001 acct-1001 100"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=receive-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=publish evt-points-crash-001 acct-1001 25"

mvn -q compile exec:java "-Dexec.mainClass=demo.InboxConsistencyLab" "-Dexec.args=receive-hold-after-commit"
```

### 13.9 SQL kiểm tra bằng psql (read-only)

Với container từ mục 8.4:

```bash
docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT handler_name,event_id,processed_at FROM consumer_inbox ORDER BY processed_at;"

docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT account_id,total_points FROM loyalty_points ORDER BY account_id;"

docker exec inbox-003-postgres \
  psql -U lab_user -d inbox_lab \
  -c "SELECT handler_name,event_id,account_id,points FROM points_ledger ORDER BY event_id;"
```

Chỉ xem dữ liệu trong database/vhost lab của riêng bạn. Những lệnh này là **SELECT**, không purge/delete. Nếu account có những events khác đã được cộng từ trước, dùng ledger theo event ID để tính delta thay vì khẳng định aggregate phải bằng chính xác 100/125/150.

### 13.10 Bảng nghiệm thu

| Scenario | Inbox row cho event | Ledger effect | Loyalty balance | RabbitMQ |
|---|---:|---:|---|---|
| New E1 +100 | +1 | +1 | +100 | ACK sau COMMIT. |
| E1 replay +100 | **0 thêm** | **0 thêm** | **+0** | ACK duplicate. |
| E1 collision +777 | 0 thêm | 0 thêm | +0 | REJECT(false) → quarantine. |
| New E2 simulated error trước COMMIT | 0 | 0 | +0 | NACK(true) một lần; Ready lại. |
| E2 retry sau khôi phục | +1 | +1 | +50 | COMMIT → ACK. |
| New E3 COMMIT/crash trước ACK | +1 | +1 | +25 | Unacked → redelivery. |
| E3 redelivery | 0 thêm | 0 thêm | +0 | Conflict + hash match → ACK. |
| Malformed JSON | 0 | 0 | +0 | REJECT(false) → quarantine. |

**Điều kiện:** không có consumer khác, queue nguồn không có backlog khác, PostgreSQL schema và DLX hợp lệ. Đặc biệt, **RabbitMQ Ready=0 không chứng minh tất cả business effects đã commit**; phải đối chiếu inbox, ledger và aggregate.

## 14. Spring AMQP: đặt transaction ở service, ACK ở listener

Trong Spring Boot/Spring AMQP, nên tách trách nhiệm:

- **`@RabbitListener`** nhận delivery, parse/validate, gọi service và ACK/NACK/REJECT.
- **`@Transactional` service** thực hiện atomic inbox + business writes trong PostgreSQL, có thể dùng `JdbcTemplate`/JPA.
- **`RabbitTemplate`/publisher** đảm trách gửi, confirms và returns; không tự gộp vào PostgreSQL transaction.
- **Topology** được provision ở RabbitMQ, có thể dùng `QueueBuilder`/RabbitAdmin hoặc IaC.

### 14.1 Cấu hình MANUAL ACK, prefetch và concurrency

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InboxListenerConfiguration {

    @Bean("inboxManualContainerFactory")
    SimpleRabbitListenerContainerFactory inboxFactory(
            ConnectionFactory rabbitConnectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(rabbitConnectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);

        return factory;
    }
}
```

`prefetchCount(10)` và concurrency=2 là **minh họa**, không phải best default. Một consumer/connection có thể có nhiều in-flight Unacked deliveries; transaction time và DB connection pool quyết định throughput. Tăng prefetch không làm cùng một `eventId` có thể được cộng hai lần nếu unique constraint đúng, nhưng vẫn có thể làm tăng lock contention, retry, memory và latency.

### 14.2 Service `@Transactional` cùng bảng inbox và nghiệp vụ

Giả sử `AwardEvent` được validate, chứa `eventId, accountId, points`. Có thể triển khai transaction đơn giản bằng `JdbcTemplate`:

```java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record AwardEvent(
        String eventId, String accountId, long points) {}

class EventCollisionException extends RuntimeException {
    EventCollisionException(String message) {
        super(message);
    }
}

@Service
public class LoyaltyInboxService {

    private static final String HANDLER = "loyalty-points-v1";
    private final JdbcTemplate jdbc;

    public LoyaltyInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(
            AwardEvent event, String fingerprint) {

        int inserted = jdbc.update("""
                INSERT INTO consumer_inbox(
                    handler_name, event_id, payload_sha256
                ) VALUES (?, ?, ?)
                ON CONFLICT (handler_name, event_id)
                DO NOTHING
                """,
                HANDLER,
                event.eventId(),
                fingerprint);

        if (inserted == 0) {
            List<String> known = jdbc.query("""
                    SELECT payload_sha256
                    FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """,
                    (rs, row) -> rs.getString(1).trim(),
                    HANDLER,
                    event.eventId());

            if (known.size() != 1) {
                throw new IllegalStateException(
                        "Inbox conflict row not visible");
            }

            if (!fingerprint.equals(known.get(0))) {
                throw new EventCollisionException(
                        "EVENT_ID_COLLISION");
            }

            // Nếu production cần strict integrity,
            // đối chiếu thêm ledger với event fields.
            return false;
        }

        jdbc.update("""
                INSERT INTO points_ledger(
                    handler_name,event_id,account_id,points
                ) VALUES (?,?,?,?)
                """,
                HANDLER,
                event.eventId(),
                event.accountId(),
                event.points());

        jdbc.update("""
                INSERT INTO loyalty_points(
                    account_id,total_points
                ) VALUES (?,?)
                ON CONFLICT (account_id)
                DO UPDATE SET total_points =
                    loyalty_points.total_points
                    + EXCLUDED.total_points
                """,
                event.accountId(),
                event.points());

        return true;
    }
}
```

**Vì sao `@Transactional` phải ở service được gọi qua Spring proxy?** Nếu listener đặt `@Transactional` trên method riêng rồi tự gọi `this.applyOnce()`, Spring AOP proxy có thể bị bypass, làm mất transaction. Với cách trên, `@RabbitListener` gọi một **bean service khác**, Spring transaction interceptor COMMIT thành công **trước khi `applyOnce` trả về**.

**Bắt buộc kiểm tra actual transaction manager:** Spring Boot có thể có nhiều `DataSource` hoặc `PlatformTransactionManager`; cần chỉ định đúng manager cho database chứa inbox và business tables. `@Transactional` chỉ có hiệu lực nếu transaction management và bean/proxy được cấu hình đúng.

### 14.3 Listener ACK sau khi service trả về

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
public class PointsListener {

    private final LoyaltyInboxService service;
    private final AwardPayloadDecoder decoder;

    public PointsListener(
            LoyaltyInboxService service,
            AwardPayloadDecoder decoder) {

        this.service = service;
        this.decoder = decoder;
    }

    @RabbitListener(
            queues = "lab.inbox.003.points.q",
            containerFactory = "inboxManualContainerFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag =
                message.getMessageProperties().getDeliveryTag();

        try {
            AwardEvent event = decoder.decodeAndValidate(
                    message.getBody(),
                    message.getMessageProperties().getMessageId());

            String sha256 = decoder.fingerprint(
                    message.getBody());

            boolean applied =
                    service.applyOnce(event, sha256);

            // Transaction proxy đã COMMIT trước khi
            // service.applyOnce() trả về thành công.
            channel.basicAck(tag, false);

        } catch (EventCollisionException
                 | PermanentPayloadException permanent) {

            // DLX/quarantine được cấu hình trên SOURCE.
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // Demo: requeue lần này; production cần
            // backoff/budget và circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`AwardPayloadDecoder` và `PermanentPayloadException` là những thành phần **cần được ứng dụng định nghĩa**; đoạn listener này là skeleton kiến trúc, **không phải một ứng dụng Spring Boot đã hoàn chỉnh**. Cần handling cho exception ngoài hai nhóm catch, error handlers cho MANUAL mode, retry strategy và monitoring. Không copy thẳng vào production khi chưa có integration test cho transaction proxy và container error behavior.

### 14.4 Spring `AUTO` và Java Client `autoAck=true` không giống nhau

- Spring `AcknowledgeMode.AUTO`: container thường ACK **sau listener thành công** theo semantics Spring AMQP.
- Spring `AcknowledgeMode.MANUAL`: code tự ACK/NACK theo delivery tag.
- Spring `AcknowledgeMode.NONE`: no-ack mode, broker không đợi ứng dụng xử lý xong.
- Java Client `autoAck=true`: broker không yêu cầu manual ACK, không phù hợp nếu phải có DB COMMIT trước khi settle.

Dù dùng Spring AUTO sau transaction, vẫn phải **đặt unique constraint và transaction đúng**. Không nên lấy container ACK mode làm bằng chứng transaction DB chắc chắn đã commit nếu service không thực sự được Spring transaction proxy quản lý.

### 14.5 Consumer exceptions và redelivery

Khi `DataAccessException` xảy ra trước COMMIT, Spring rollback transaction, marker không được giữ. Khi lỗi phát sinh **sau COMMIT nhưng trước/during ACK**, RabbitMQ có thể redeliver và `applyOnce` tìm thấy marker đã commit.

**Không coi mọi `DataAccessException` là recoverable vô hạn:** schema migration lỗi hoặc SQL constraint cố định có thể yêu cầu incident thay vì hot requeue. Phân loại theo SQLSTATE/exception cause, đặt retry budget, điều tiết consumer và quarantine có audit.

## 15. Cạnh tranh thật: hai consumers cùng event ID

### 15.1 Unique index là điểm đồng bộ

Giả sử producer publish hai bản E1 cùng lúc; Consumer A và Consumer B đều xử lý:

```text
T1 / Consumer A                  T2 / Consumer B
BEGIN                            BEGIN
INSERT inbox E1 → thành công     INSERT inbox E1 → chờ unique conflict
INSERT ledger E1
UPSERT account +100
COMMIT                           ON CONFLICT → 0 rows
ACK A                            SELECT hash + ledger
                                 COMMIT không có business write
                                 ACK B
```

**Điểm đúng:** không cần lock toàn queue bằng mutex Java; unique index **dùng chung bởi mọi instances của handler**. Thực tế PostgreSQL có thể xảy ra deadlock/serialization failure/statement timeout nếu transactions phức tạp; cần retry transaction có kiểm soát.

### 15.2 Khi A rollback, B có quyền xử lý

```text
T1 / Consumer A                  T2 / Consumer B
BEGIN                            BEGIN
INSERT inbox E1                 INSERT inbox E1 → chờ
UPDATE business fail
ROLLBACK                         INSERT được E1 sau rollback
                                 UPDATE business +100
                                 COMMIT
```

**Điểm đúng:** marker không bị commit sớm, B trở thành handler của event sau khi A thất bại. Nếu marker được insert bằng một database autocommit riêng, B có thể bỏ qua event dù A chưa ghi business effect — lỗi thiết kế.

### 15.3 Transaction duration và contention

**Không giữ transaction mở trong lúc gọi HTTP bên ngoài.** Một DB transaction dài giữ locks/unique conflict chờ lâu, tăng deadlock, connection pool exhaustion, latency và ảnh hưởng throughput. Với external API, sử dụng inbox + outbox để **bàn giao ý định bền vững**, commit, ACK RabbitMQ, rồi dispatcher gọi API sau.

Khi business write cần nhiều rows, cân nhắc lock ordering nhất quán, index và transaction isolation đúng; unique constraint cho inbox chỉ bảo vệ **một logical event**, không tự giải quyết tất cả database concurrency anomalies.

### 15.4 Multi-tenant scope

Nếu `eventId` chỉ unique **trong mỗi tenant**, khóa nên có tenant scope:

```sql
CREATE TABLE tenant_consumer_inbox (
    tenant_id varchar(100) NOT NULL,
    handler_name varchar(100) NOT NULL,
    event_id varchar(128) NOT NULL,
    payload_sha256 char(64) NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, handler_name, event_id)
);
```

Tuy nhiên, chỉ đưa `tenantId` từ payload vào khóa khi đã xác thực **publisher identity/authorization**, tránh để một client cố ý đổi tenantId nhằm vượt dedupe. Cần thiết kế consistent event ID namespace và mapping tenant trên broker routes/vhost theo security model.

## 16. Khi nghiệp vụ có external HTTP/API: inbox không đủ

### 16.1 Bài toán không thể atomic với DB local

```mermaid
flowchart TD
    Q[("RabbitMQ delivery")] --> C["Consumer"]
    C --> DB[("PostgreSQL inbox + business state")]
    C --> API["External HTTP API"]
    API -->|"200 rồi response thất lạc"| U["Outcome UNKNOWN"]
    U --> R["Có thể gọi trùng nếu retry"]
```

Nếu consumer làm:

```text
BEGIN SQL
INSERT inbox E1
HTTP POST /charge
COMMIT SQL
ACK RabbitMQ
```

thì vẫn có cửa sổ nguy hiểm: external API đã charge thành công nhưng network timeout, SQL transaction rollback; redelivery có thể POST lần thứ hai. **Đừng giữ DB transaction mở để hy vọng HTTP call tự tham gia transaction**.

### 16.2 Inbox + outbox trong cùng DB transaction

Mẫu được dùng rộng rãi:

```mermaid
flowchart LR
    Q[("RabbitMQ")] --> C["Consumer"]
    C --> TX[("One DB transaction\ninbox + business + outbox intent")]
    TX -->|"COMMIT"| A["ACK RabbitMQ"]
    TX --> O["Outbox dispatcher\nstable operationId"]
    O --> H["External API"]
    H -->|"Confirmed or reconciled"| M["Mark outbox DONE"]
```

Thêm bảng outbox minh họa:

```sql
CREATE TABLE IF NOT EXISTS external_outbox (
    operation_id varchar(128) PRIMARY KEY,
    event_id varchar(128) NOT NULL,
    operation_type varchar(80) NOT NULL,
    payload_json jsonb NOT NULL,
    status varchar(24) NOT NULL DEFAULT 'PENDING',
    attempt_count integer NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING', 'IN_PROGRESS', 'DONE', 'NEEDS_REVIEW'
    ))
);
```

**Consumer chỉ ACK sau khi** đã atomic commit `consumer_inbox` và **outbox intent**. Dispatcher có trách nhiệm nhận operation bền vững rồi gọi API với **stable idempotency key**, phân loại outcome, reconcile khi timeout và ghi DONE. Đừng coi HTTP 202 Accepted như external side effect đã hoàn tất nếu provider xử lý bất đồng bộ.

### 16.3 Không nhầm hai bảng “inbox” ở hai hệ thống

Một ứng dụng vừa là consumer RabbitMQ vừa publish event mới có thể có:

- **Consumer inbox**: chống xử lý lại **event đến**.
- **Publisher outbox**: bảo đảm **event phát đi/operation gọi ngoài** không mất sau DB commit.

Tên gần nhau nhưng chức năng khác. Có inbox mà không có outbox vẫn có thể mất event outbound nếu crash sau business DB COMMIT trước publish. Có outbox mà không có inbox vẫn có thể lặp business effect inbound nếu nhận trùng.

### 16.4 Cần idempotency ngoài DB nữa

Khi dispatcher POST thanh toán/gửi email/tạo ticket:

1. Gửi **operationId** cố định theo logical operation qua header/idempotency contract provider.
2. Không tạo key mới cho mỗi retry khi kết quả UNKNOWN.
3. Kiểm tra thời hạn provider giữ idempotency keys và request body consistency.
4. Nếu provider không hỗ trợ idempotency, cần status query/reconciliation hoặc saga/compensation và **không tuyên bố exactly-once side effect**.
5. Bảo vệ outbox claim/lease dưới concurrency để tránh hai dispatchers gọi cùng operation trùng dù inbox đã chống duplicate inbound.

## 17. Retention và vòng đời của bảng inbox

### 17.1 Đừng xóa marker quá sớm

Inbox marker là “ký ức đã xử lý event” giúp chống **redelivery, republish và manual redrive**. Nếu xóa marker sau 1 ngày nhưng queue/DLQ/publisher outbox có thể replay một event sau 30 ngày, event sẽ trông như mới và business effect có thể được áp lần nữa.

**Retention dedupe phải bao phủ tối đa thời gian event có thể quay lại**, bao gồm:

- Message TTL/retry window và maximum broker redelivery.
- DLQ quarantine retention và thời điểm operator có thể manual redrive.
- Producer outbox replay/backup restore.
- Disaster recovery/cluster failover và delayed/retry queues.
- Khoảng thời gian consumer/handler có thể bị tắt rồi chạy lại.
- Luật audit/đối soát nghiệp vụ (nếu điểm thưởng/tiền/kho nhạy cảm).

Không có một TTL inbox mặc định an toàn cho mọi domain. Nếu không biết maximum replay horizon, cần **giữ marker lâu hơn** hoặc có một durable domain ledger/monotonic sequence làm nguồn dedupe mạnh hơn.

### 17.2 Archive, partition và unique constraint

Với hàng triệu events/ngày, inbox có thể lớn. Các lựa chọn:

- **Index phù hợp**: PK `(handler_name,event_id)`, index `processed_at` để dọn/archiving theo thời gian.
- **Batch deletion** có rate limit; không xóa diện rộng làm khóa bảng lớn/disk spike.
- **Archive** hoặc external durable identifier ledger nếu business replay horizon dài.
- **Partition PostgreSQL** theo thời gian/tenant khi cần; nhưng PostgreSQL yêu cầu **unique constraint trên partitioned table phải gồm tất cả partition keys** trong các kiểu partitioning phổ biến. Do đó partition by processed_at rồi đặt unique chỉ `(handler,event_id)` **không bảo vệ globally unique event ID qua mọi partitions**.
- **Đúng scope**: nếu dedupe cần global theo handler/event, có thể giữ bảng keys nhỏ **unpartitioned** với PK đó, còn logs/details tách partition theo thời gian.

Đừng thay một unique index ở DB bằng Bloom filter/cache chưa xác nhận chỉ để giảm lưu trữ: cache có TTL/eviction và false positives, không thay thế bằng chứng transactional.

### 17.3 Khi muốn reprocess cùng event một cách có chủ đích

Ví dụ projection analytics v2 cần build lại từ lịch sử, nhưng inbox `analytics-v1` đã có marker cho mọi event. Có thể khai báo **handler scope `analytics-v2`** và lưu kết quả sang projection v2 theo quy trình rebuild:

1. Xác định rõ nghiệp vụ này có được phép xử lý lại **độc lập** không.
2. Tạo projection/output riêng hoặc reset có migration plan.
3. Không dùng v2 handler scope cho **payment/loyalty credit** nếu hành động phải xảy ra một lần duy nhất.
4. Đánh dấu thời điểm begin/end replay và cutover, kiểm tra ordering/versions.
5. Giám sát duplicates/side effects trước khi cho traffic thật.

**Đổi `handler_name` là đổi phạm vi deduplication**, không phải thay đổi vô hại của logging.

## 18. Giám sát, đối soát và bảo mật

### 18.1 Theo dõi RabbitMQ và PostgreSQL như hai nguồn bằng chứng

| Tín hiệu cần theo dõi | Ý nghĩa | Phản ứng |
|---|---|---|
| `rabbitmq_work_ready` / `unacked` | Backlog delivery chờ/đã giao. | Tìm DB locks, consumer lag, prefetch, retry. |
| `consumer_inbox_new_total` | Sự kiện mới thật sự được áp dụng trong DB. | So với publisher confirmed và business ledger count. |
| `consumer_inbox_duplicate_total` | Deliveries bị phát hiện trùng. | Sau broker failover/ACK loss có thể tăng; kiểm tra nguyên nhân. |
| `consumer_inbox_collision_total` | Cùng ID, nội dung khác. | Alert integrity ngay; không ACK như duplicate. |
| `consumer_db_commit_latency_seconds` | Transaction duration và lock waits. | Tối ưu SQL/index, reduce transaction scope, connection pool. |
| `postgres_unique_conflict_wait_seconds` | Contention khi cùng event ID đến đồng thời. | Theo dõi producer retries và concurrent consumers. |
| `postgres_deadlock_total` / `serialization_failure_total` | Transaction concurrency anomalies. | Retrying transaction, lock ordering và isolation. |
| `consumer_commit_outcome_unknown_total` | JDBC timeout khi COMMIT. | Reconcile inbox/ledger; không mù quáng ACK. |
| `consumer_ack_failure_total` | ACK gửi bị lỗi/channel closed. | Dedupe redelivery, kiểm tra channel/connection stability. |
| `consumer_quarantine_total{reason}` | Invalid payload/collision, không phải DB outage chung. | Điều tra producer contract/permissions. |
| `inbox_rows_total` / `inbox_oldest_age` | Dung lượng và retention. | Archive/cleanup có kiểm soát theo replay horizon. |
| `ledger_balance_discrepancy_total` | Audit không khớp aggregate. | Ngừng redrive tự động, điều tra integrity. |
| `outbox_pending_age_seconds` | Nếu có external outbox, backlog riêng. | Dispatcher capacity, provider status, idempotency window. |

Các metric names này là **gợi ý đặt tên ứng dụng/dashboard**, không khẳng định RabbitMQ/PostgreSQL phát sẵn mọi tên chính xác. Dùng Prometheus exporters đã hỗ trợ, custom application metrics và structured logs; không gắn `eventId`/`accountId` vào Prometheus label vì cardinality cao và rủi ro riêng tư.

### 18.2 Phân biệt duplicate hợp lệ và lỗi producer

Một lượng `consumer_inbox_duplicate_total` tăng sau connection reset có thể là **kết quả bình thường của at-least-once delivery**; quan trọng là `points_ledger`/balance **không tăng theo duplicates**.

Ngược lại, `consumer_inbox_collision_total > 0` chứng tỏ cùng scope + event ID được sử dụng cho payload khác. Cần điều tra producer ID generation, serialization/version và event sourcing semantics; không được chỉ tăng retryCount rồi lờ đi.

### 18.3 Đối soát bằng truy vấn SQL

Ví dụ read-only:

```sql
-- Inbox có marker nhưng thiếu ledger:
SELECT i.handler_name, i.event_id
FROM consumer_inbox i
LEFT JOIN points_ledger l
  ON l.handler_name = i.handler_name
 AND l.event_id = i.event_id
WHERE l.event_id IS NULL;

-- Ledger có record nhưng không có inbox marker:
SELECT l.handler_name, l.event_id
FROM points_ledger l
LEFT JOIN consumer_inbox i
  ON i.handler_name = l.handler_name
 AND i.event_id = l.event_id
WHERE i.event_id IS NULL;

-- Tổng điểm theo ledger của một account:
SELECT account_id, SUM(points) AS ledger_points
FROM points_ledger
GROUP BY account_id
ORDER BY account_id;
```

Trong lab chỉ có một loại `points.awarded` và không có transaction trừ điểm, vì vậy có thể so `SUM(points)` với `loyalty_points.total_points`. Trong production có bonus reversal, expiry, manual adjustment, migration hoặc nhiều sources, cần dùng **domain-defined reconciliation**; không tự kết luận mismatch khi thiếu các loại bút toán hợp lệ.

### 18.4 Security và privacy

- `eventId`, `accountId` và payload hash vẫn có thể là metadata nhạy cảm; log theo policy, access control và retention.
- Tài khoản PostgreSQL runtime nên được cấp SELECT/INSERT/UPDATE **chỉ các tables cần thiết**, không nên dùng schema owner/admin thường xuyên.
- Tài khoản RabbitMQ runtime nên được cấp read source và quyền publish/exchange phù hợp, không cần Management admin.
- Khi quarantine payload collision/malformed, chỉ nhóm điều tra được xem body; không ghi token, PII hoặc password vào logs/shared chat.
- Nếu dùng HMAC fingerprint để kiểm tra integrity across trust boundaries, quản lý keys/rotation; SHA-256 đơn thuần **không** là chữ ký xác thực producer.
- Với multi-tenant, xác thực tenant scope ngoài message body và audit mọi manual redrive.
- Kết nối PostgreSQL và RabbitMQ bằng TLS trong production, secrets qua secret manager, không hardcode credentials vào `application.yml` commit lên Git.

## 19. Bảng chẩn đoán: inbox đúng nhưng kết quả vẫn sai?

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cộng điểm hai lần cho cùng event | Unique key không gồm đúng scope; marker insert ngoài transaction; publish retry tạo ID mới. | PK `(handler,eventId)`, atomic transaction, stable event ID. |
| Hai consumers đều thấy `SELECT not exists` rồi cập nhật | Check-then-insert race. | `INSERT ON CONFLICT` claim trước business writes, unique DB index. |
| Inbox marker tồn tại nhưng ledger không có | Marker COMMIT riêng trước business; người vận hành xóa ledger/bug transaction. | Cùng transaction và đối soát; không ACK khi integrity mismatch. |
| Ledger có effect nhưng inbox thiếu | Transaction tách rời/cleanup quá sớm. | Atomic write và dedupe retention đủ dài. |
| DB timeout lúc COMMIT, consumer ACK rồi | Đoán commit outcome không rõ. | Không ACK khi UNKNOWN; để redelivery đối soát bằng PK. |
| DB COMMIT rồi message lại đến | Consumer ACK thất lạc/crash. | Expected at-least-once; duplicate path ACK không update. |
| `redelivered=false` nhưng payload đã xử lý | Publisher đã publish message mới với cùng event ID. | Dedupe bằng business ID, không dùng redelivered flag. |
| Inbox conflict nhiều nhưng DB vẫn chậm | Concurrent identical events chờ unique-lock, transaction kéo dài. | Giảm transaction duration, producer retry burst, lock monitoring. |
| Different event IDs cùng account mất một update | App read-modify-write without lock/upsert. | Atomic `ON CONFLICT DO UPDATE`, optimistic locking khi phù hợp. |
| Event ID cũ sau archive được cộng lại | Đã xóa marker trước maximum redrive horizon. | Retention, durable audit keys hoặc archive check. |
| Handler mới không chạy cùng event | Khóa inbox chỉ eventId không có scope handler. | Composite handler/consumerGroup + eventId. |
| Handler mới vô tình chạy lại payment | Đổi `handler_name` và xem mọi events là mới. | Không tái xử lý business side effect nếu domain không cho phép. |
| Hash khác cho JSON cùng business fields | Hash trên raw bytes khác whitespace/property order. | Canonicalization/fingerprint contract; không bỏ collision audit. |
| Same hash nhưng nhiều semantics hợp lệ | Hash chưa bao contract/schema/context hoặc event ID bị tái sử dụng. | Validate event type/version, tenant scope, semantic fingerprint. |
| Outbox gửi 2 email dù inbox unique | Outbound API ngoài DB transaction, dispatcher retry. | Stable external idempotency key, outbox claim/lease và reconciliation. |
| Outbox intent không được dispatch | Không có worker/recovery, ACK sau handoff nhưng không monitor outbox. | Giám sát `PENDING/NEEDS_REVIEW`, dispatcher SLO. |
| Quarantine không có collision | DLX thiếu exchange/binding/permission; default at-most-once mất message. | Kiểm tra topology, target availability, strategy. |
| `406 PRECONDITION_FAILED` lúc setup | Queue cùng tên đã tồn tại với x-arguments khác. | Vhost/test prefix mới hoặc migration, không purge production. |
| SQLSTATE `40001` / `40P01` tăng | Serialization/deadlock under contention. | Retry **toàn bộ** DB transaction, not partial SQL fragment, với backoff. |
| PostgreSQL unique conflict timeout | Transaction cùng event ID đang giữ lock lâu. | Timeout, commit promptly, tránh HTTP call trong transaction. |
| Spring `@Transactional` không rollback | Self-invocation, wrong transaction manager, service không qua proxy. | Integration test, separate bean service, đúng DataSource/tx manager. |
| Spring listener ACK dù DB chưa commit | ACK trong listener trước service transaction hoàn tất hoặc async work chưa bền vững. | COMMIT trước ACK, durable handoff nếu xử lý async. |
| Quorum delivery-limit làm message vào DLQ dù inbox chưa có | Repeated failures/crashes đạt limit, prefetch/in-flight group. | Version-aware retry config, DLQ, phân biệt poison/infra outage. |
| Hệ thống ghi hai DB cùng lúc và inbox chỉ ở một DB | Không có atomic transaction xuyên hai DB. | Outbox/saga/compensation, tránh tuyên bố exactly once global. |
| Queue Ready=0 nhưng vẫn có công việc chưa hoàn tất | Message Unacked, outbox pending hoặc đã ACK sai. | Check RabbitMQ Unacked và DB/outbox state. |

### 19.1 Điều tra theo thứ tự ưu tiên

```mermaid
flowchart TD
    A["Phát hiện duplicate / mất effect"] --> B{"Inbox marker?"}
    B -->|"Không"| C{"Delivery chưa ACK?"}
    C -->|"Có"| D["Kiểm tra DB rollback/retry\nvà DLQ"]
    C -->|"Không"| E["Có thể ACK quá sớm\nhoặc cleanup marker"]
    B -->|"Có"| F{"Ledger / business effect?"}
    F -->|"Có và đúng"| G["Duplicate bình thường\nACK idempotent"]
    F -->|"Thiếu/sai"| H["Transaction boundary / corruption\nincident integrity"]
    F -->|"External API ngoài DB"| I["Đối soát outbox/provider\nstable operationId"]
```

**Chốt trách nhiệm:** khi một transaction marker/ledger/balance ở cùng DB đúng nhưng broker redeliver, đó là cơ chế bình thường cần idempotency. Nếu marker đã commit mà ledger không có, không thể giải thích bằng “RabbitMQ gửi trùng”; phải xem atomicity hoặc có thao tác ngoài transaction/cleanup sai.

## 20. Checklist triển khai production

### 20.1 Thiết kế idempotency contract

- [ ] Producer tạo `eventId` **một lần mỗi logical event**, giữ khi publish/retry/redrive.
- [ ] AMQP message ID và eventId được liên hệ rõ, không sử dụng delivery tag làm identity.
- [ ] Handler/subscriber scope trong unique key là đúng; không vô tình chặn handler khác.
- [ ] Validation schema/version/account/points xảy ra trước business effect.
- [ ] Có collision/fingerprint policy; không silent ACK nếu cùng ID mang nội dung trái ngược.
- [ ] Có plan để producer không tạo event ID mới cho cùng external operation khi timeout.
- [ ] Multi-tenant event ID namespace được xác thực từ identity/route đáng tin cậy.

### 20.2 Atomic database transaction

- [ ] `consumer_inbox` có PK/unique constraint đúng; không dựa vào check-then-insert.
- [ ] Inbox insert + ledger + aggregate update **cùng một transaction**.
- [ ] Rollback marker khi business write thất bại.
- [ ] PostgreSQL isolation/lock order/timeouts và SQLSTATE retry đã được đánh giá.
- [ ] Không giữ transaction mở khi gọi HTTP/email/payment hoặc chờ nhiều phút.
- [ ] DB commit outcome UNKNOWN → reconcile từ unique key và effect, không ACK theo phỏng đoán.
- [ ] Unique conflict cạnh tranh giữa hai consumers đã có integration test.
- [ ] Có transaction tracing/metrics giúp thấy lock wait và database pool saturation.

### 20.3 RabbitMQ acknowledgement và failure routing

- [ ] Publisher confirms/mandatory returns dùng cho outbound publish thích hợp.
- [ ] Consumer manual ACK **sau commit hoặc durable handoff**; không ACK trước business effect.
- [ ] Broker redelivery sau connection/channel crash đã được test.
- [ ] Duplicate same hash/meaning → ACK mới, không update business.
- [ ] Permanent invalid/collision → quarantine có DLX exchange + target binding + monitoring.
- [ ] Transient DB errors dùng bounded retry/backoff/circuit breaker, không NACK nóng vô hạn.
- [ ] Queue type/version (classic/quorum) và delivery limit/DLX reliability đã được kiểm tra.
- [ ] Không kỳ vọng RabbitMQ ACK + PostgreSQL COMMIT là một transaction nguyên tử.

### 20.4 Vòng đời và vận hành

- [ ] Inbox retention dài hơn maximum redrive/replay horizon của toàn pipeline.
- [ ] Archival/partitioning không phá uniqueness scope cần bảo vệ.
- [ ] Có đối soát inbox/ledger/aggregate theo domain.
- [ ] Có alert event ID collision, missing ledger, unacked age, database commit timeouts.
- [ ] Quarantine/read/replay có RBAC và audit.
- [ ] External effects có outbox/operationId/idempotency/reconciliation nếu cần.
- [ ] Schema upgrades/rebuild handlers có migration plan và không làm lặp financial effects.
- [ ] Database HA/backup/restore không làm mất inbox markers nhưng giữ business effect.
- [ ] Stress test nhiều consumer, broker failover, DB failover, ACK loss, retry storm.
- [ ] Secrets/TLS, least privilege, log sanitization và retention phù hợp.

## 21. Bài tập vận dụng

### Bài tập A — Một event được gửi hai lần

Dùng lab Java:

1. `setup` trong database/vhost test.
2. Publish `evt-lab-A1` cho `acct-A` +100; `receive-once`.
3. Publish **lại y hệt** `evt-lab-A1`; `receive-once`.
4. Kiểm tra `consumer_inbox`, `points_ledger` và `loyalty_points`.
5. Ghi event ID, hash và các câu log `new business effect=true/false`.

**PASS:** số điểm chỉ tăng +100, inbox và ledger mỗi bảng một row cho event ID.

### Bài tập B — Cùng event ID nhưng payload khác

1. Sau bài A, publish `evt-lab-A1` cho `acct-A` nhưng points=500.
2. Nhận message; kiểm tra `EVENT_ID_COLLISION`.
3. Xem DLQ và `x-death.reason`.
4. Giải thích vì sao **không** coi event này là một duplicate hợp lệ.
5. Đề xuất incident investigation: producer code, ID generation, audit và redrive approval.

**PASS:** aggregate không tăng +500 và message được cách ly, không tự retry vô hạn.

### Bài tập C — Rollback inbox và business write cùng lúc

1. Publish `evt-lab-rollback-001` cho `acct-A` +50.
2. Chạy `receive-fail-before-commit`.
3. Chạy SQL `SELECT` kiểm tra chưa có marker/ledger của event đó.
4. Dùng `receive-once` sau khi bỏ lỗi giả lập.
5. Đối chiếu chỉ một lần cộng 50 và một inbox marker committed.

**PASS:** không có “processed marker nhưng thiếu business effect” sau rollback.

### Bài tập D — Crash COMMIT trước ACK

1. Publish `evt-lab-crash-001` +25.
2. Chạy `receive-hold-after-commit` bằng terminal tương tác.
3. Sau khi thấy `COMMIT OK`, nhấn Ctrl+C trước ACK.
4. Chờ broker redeliver và chạy `receive-once`.
5. Giải thích vì sao record tồn tại dù RabbitMQ gửi lại message.
6. Chứng minh aggregate chỉ tăng một lần.

**PASS:** lần xử lý thứ hai là dedupe, `new business effect=false`.

### Bài tập E — Concurrent consumers

Dùng hai processes cùng gọi `receive-once` trên hai bản `eventId=E2` (publisher gửi hai lần) hoặc triển khai integration test nhiều workers:

1. Đo hai transactions cùng cố `INSERT ON CONFLICT`.
2. Xác nhận một bên INSERT thành công, bên kia thấy conflict.
3. Cho worker đầu rollback để kiểm tra worker thứ hai có thể xử lý.
4. Đo unique index conflict wait, DB commit latency và số ledger rows.
5. Giải thích vì sao `exists()` rồi `insert` dễ bị race.

**PASS:** một effect committed với cùng `(handler,E2)` dưới concurrency; không dùng mutex process-local làm chốt duy nhất.

### Bài tập F — Hai handlers hợp lệ

Cùng E3 được gửi tới queue của `loyalty-points-v1` và `analytics-projection-v1`.

- Nếu unique chỉ theo `event_id`, lỗi gì xảy ra?
- Composite key nên gồm những gì?
- Phân biệt hai nghiệp vụ xử lý hợp lệ với duplicate cùng handler.
- Khi rebuild analytics v2, có thể đổi handler scope không? Vì sao không được áp cùng mẹo với payment/loyalty credit?

**PASS:** biết xác định idempotency scope theo handler/subscriber và domain side effect.

### Bài tập G — Retention và partitioning

Producer có thể replay outbox sau 14 ngày; DLQ có thể được redrive trong 90 ngày; legal audit yêu cầu ledger 2 năm.

1. Chọn inbox retention tối thiểu có cơ sở.
2. Giải thích vì sao TTL inbox=7 ngày là nguy hiểm.
3. Nếu muốn partition theo `processed_at`, làm sao bảo vệ global unique `(handler,eventId)`?
4. Khi archive markers, thành phần nào kiểm tra duplicate trước khi cộng điểm?
5. Viết migration/cleanup plan không purge table trong giờ cao điểm.

**PASS:** không làm mất dedupe evidence trong toàn bộ thời gian replay có thể xảy ra; uniqueness vẫn được enforce.

### Bài tập H — External API không atomic

Consumer nhận sự kiện cần gửi điểm sang một partner API có side effect.

- Thiết kế inbox + outbox cùng transaction.
- Chọn operationId và idempotency key.
- Khi provider xử lý nhưng response lost, phải làm gì?
- ACK RabbitMQ ở bước nào?
- Vì sao không thể tuyên bố exactly-once toàn hệ thống chỉ vì có inbox?

**PASS:** ACK sau durable handoff, dispatcher retry/reconcile idempotently, provider-specific contract được kiểm tra.

### Bài tập I — Debug Spring `@Transactional`

Một listener gọi `this.applyOnce()` trên method cùng class có `@Transactional`, sau đó ACK. Trong test, inbox marker tồn tại nhưng aggregate không tăng khi exception xảy ra.

Yêu cầu:

1. Tìm nguyên nhân `self-invocation` có thể bypass Spring proxy.
2. Sửa thành service bean riêng được Spring quản lý.
3. Xác minh cả inbox và business writes thuộc cùng transaction manager/database.
4. Viết integration test fault injection giữa insert marker và UPSERT balance.
5. Kiểm tra ACK không chạy trước service COMMIT.

**PASS:** transaction boundary thực sự hoạt động qua proxy, không chỉ có annotation.

### Mẫu biên bản kiểm thử

```text
Ngày giờ / environment:
RabbitMQ version / vhost / queue name / type:
PostgreSQL version / isolation / schema:
Handler scope và eventId:
Message ID / payload fingerprint:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer delivery tag / redelivered:
Inbox row before / after:
Ledger row before / after:
Account balance before / after:
DB BEGIN / COMMIT / ROLLBACK / UNKNOWN:
Consumer ACK/NACK/reject:
Quarantine x-death reason:
Parallel consumers? transaction wait:
Outbox pending/done (nếu có):
Inbox retention và replay horizon:
Bằng chứng UI/CLI/PostgreSQL/logs:
PASS/FAIL, nguyên nhân và next action:
```

## 22. Tự kiểm tra kiến thức

1. Tại sao RabbitMQ có thể redeliver dù PostgreSQL đã COMMIT?
2. Publisher confirm ACK có chứng minh consumer COMMIT không?
3. Consumer `basicAck` có tham gia transaction của PostgreSQL không?
4. Inbox table giải quyết mục tiêu gì?
5. Vì sao `eventId` phải ổn định qua publisher retry?
6. Tại sao không dùng `deliveryTag` làm unique key?
7. `redelivered=false` có bảo đảm event mới về mặt nghiệp vụ không?
8. Khóa `PRIMARY KEY(handler_name,event_id)` bảo vệ điều gì?
9. Khi nào cần thêm `tenant_id` vào scope của khóa?
10. Vì sao unique chỉ `event_id` có thể cản handler thứ hai?
11. Tại sao `SELECT EXISTS` rồi `INSERT` chưa đủ dưới concurrency?
12. `INSERT ON CONFLICT DO NOTHING RETURNING` giúp phân biệt điều gì?
13. Nếu hai transactions insert cùng PK, PostgreSQL xử lý conflict thế nào?
14. Nếu transaction A rollback, transaction B có thể INSERT cùng event không?
15. Vì sao marker và business update phải cùng transaction?
16. Lỗi sau marker insert trước COMMIT cần làm gì?
17. Nếu DB commit thành công nhưng ACK thất lạc, lần nhận tiếp xử lý sao?
18. Tại sao hash raw JSON khác nhau dù business meaning giống nhau?
19. Khi cùng event ID nhưng payload khác, ACK như duplicate có an toàn không?
20. Tại sao lưu `points_ledger` ngoài inbox?
21. Cập nhật `loyalty_points` bằng UPSERT giúp tránh race nào?
22. Inbox có bảo đảm event E1 xử lý trước E2 không?
23. Khi JDBC `commit()` timeout, có thể coi chắc chắn rollback không?
24. Khi DB COMMIT outcome UNKNOWN, cách an toàn là gì?
25. Spring `@Transactional` bị bypass trong trường hợp nào?
26. Listener nên ACK trước hay sau khi service transactional trả về thành công?
27. Spring `AcknowledgeMode.AUTO` có tương đương Java Client `autoAck=true` không?
28. Vì sao timeout HTTP ngoài DB không được giải quyết chỉ bằng inbox?
29. Publisher outbox khác consumer inbox thế nào?
30. OperationId bên external API cần thay đổi qua mỗi retry không?
31. Inbox retention phải so với những replay windows nào?
32. Xóa inbox marker quá sớm gây hậu quả gì?
33. Partition PostgreSQL theo thời gian có thể làm unique global bị phá thế nào?
34. Inbox duplicate metric tăng sau broker restart luôn là lỗi không?
35. Metric nào cho thấy event ID collision?
36. Quarantine message collision có tự chứng minh DLX đã chuyển thành công không?
37. Khi nhiều consumers nhận duplicate, lock/unique index góp phần thế nào?
38. Vì sao không giữ transaction DB mở khi gọi HTTP API chậm?
39. Khi muốn rebuild analytics-v2, có thể dùng handler scope mới không?
40. Có thể áp dụng handler scope mới để cộng lại payment reward cũ không?
41. Nếu source queue Ready=0, đã đủ chứng minh business hoàn tất chưa?
42. Một consumer có inbox đúng nhưng vẫn gây double email bằng cách nào?
43. Tại sao secondary ledger unique constraint hữu ích?
44. Lỗi `MISSING_BUSINESS_LEDGER` nên được giải thích ra sao?
45. Điểm quan trọng nhất của mẫu `INSERT inbox → business writes → COMMIT → ACK` là gì?

**Đáp án gợi ý:** (1) ACK chưa tới broker/crash. (2) Không. (3) Không. (4) Chống business side effect trùng khi at-least-once. (5) Để dedupe cùng logical event. (6) Tag per channel. (7) Không, producer có thể publish duplicate mới. (8) Một effect cho mỗi handler-event khi transaction đúng. (9) Khi event ID namespace chỉ unique per tenant, tenant đã xác thực. (10) Hai handlers hợp lệ dùng cùng event. (11) Race check-then-insert. (12) Insert mới hay conflict. (13) Điều phối unique conflict, transaction cạnh tranh có thể chờ COMMIT/ROLLBACK. (14) Có. (15) Tránh marker-only commit. (16) Rollback cả hai, retry. (17) Hash/ledger match → ACK không áp lại. (18) Raw bytes khác do whitespace/order. (19) Không, điều tra collision. (20) Audit/đối soát business effect. (21) Lost update của các events khác nhau trên cùng account. (22) Không, cần ordering/sequence riêng. (23) Không, outcome UNKNOWN. (24) Đối soát key/ledger và redelivery idempotent. (25) Self-invocation/wrong manager hoặc bean không qua proxy. (26) Sau COMMIT. (27) Không, Spring AUTO có container settle sau listener thành công. (28) Side effect ngoài transaction, outcome unknown. (29) Inbound dedupe vs outbound durable delivery. (30) Không, stable theo logical operation. (31) Broker redelivery, DLQ redrive, outbox retry/DR/replay. (32) Event cũ bị xử lý lại. (33) Unique partitioned key phải bao partition keys; có thể không enforce global handler/event. (34) Không, thường là bình thường nếu business dedupe. (35) `consumer_inbox_collision_total`. (36) Không, phải monitor DLX target. (37) Cho một transaction nhận claim, bên kia conflict/đợi. (38) Lock/connection exhaustion và HTTP không atomic. (39) Có khi projection business cho phép rebuild độc lập. (40) Không tùy tiện. (41) Không, còn Unacked/outbox/ACK sai. (42) Gọi external API trước commit, retry mà không có idempotency/outbox. (43) Defense-in-depth và reconciliation. (44) Integrity inconsistency, không ACK như duplicate vô hại. (45) Atomic marker + effect, ACK sau COMMIT.

## 23. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — sự khác nhau giữa producer confirms và consumer ACK, redelivery/requeue, delivery tag.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — failures, publisher confirms và consumer acknowledgements.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue types, message ordering, redelivery, queue properties.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject requeue=false, DLX policy/x-arguments, failure modes và quarantine.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — delivery limit, at-least-once dead-lettering, version-dependent semantics.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declaration, manual ACK, basic.get và connection handling.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, ACK modes, RabbitTemplate và exception handling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — proxy-based `@Transactional`, transaction managers và rollback.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — atomic conflict handling, `DO NOTHING`, `RETURNING`.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — atomic COMMIT/ROLLBACK.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — concurrency, visibility và serialization.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — unique constraints và primary keys.
- [PostgreSQL — Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html) — uniqueness constraints trên partitioned tables.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — transactional dedupe trong consumer.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — durable outbound messaging/external operations sau DB commit.

> **Ghi nhớ:** **Inbox không ngăn RabbitMQ gửi trùng; inbox ngăn một handler áp cùng business effect nhiều lần.** Dùng `PRIMARY KEY(handler_name,event_id)` (hoặc scope phù hợp), **`INSERT ... ON CONFLICT` trong cùng transaction với business ledger/aggregate**, rollback đồng thời nếu thất bại và **chỉ ACK RabbitMQ sau DB COMMIT**. Crash hoặc mất ACK sau COMMIT vẫn có thể redelivery, nhưng transaction sau nhận ra marker đã commit và không làm side effect lần hai. Với HTTP/API ngoài database, cần thêm **outbox, stable idempotency key và reconciliation** — không hứa exactly-once chỉ vì có inbox.









