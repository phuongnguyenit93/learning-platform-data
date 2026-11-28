# Xác nhận publish, đánh dấu outbox và khả năng gửi trùng trong RabbitMQ

## 1. Bối cảnh và mục tiêu

Một hệ thống bất đồng bộ có hai dịch vụ:

- **Order Service** quản lý trạng thái đơn hàng trong PostgreSQL.
- **Billing Service** nhận `OrderPaid` từ RabbitMQ để lập hóa đơn.

Khi thanh toán thành công, Order Service phải làm **hai việc**: ghi `orders.status='PAID'` vào database và phát sự kiện `OrderPaid`. Nếu ghi DB thành công nhưng gửi message thất bại, Billing không biết phải tạo hóa đơn. Nếu gửi message thành công nhưng transaction DB rollback, Billing có thể tạo hóa đơn cho một trạng thái chưa từng tồn tại.

**Transactional outbox** giải quyết việc **tạo thay đổi nghiệp vụ và ý định phát sự kiện cùng một DB transaction**. Tuy nhiên, khi tiến trình **outbox relay** gửi sự kiện tới RabbitMQ, nó phải quyết định:

1. Khi nào message được coi là đã **publish thành công**?
2. Khi nào được chuyển outbox row sang **SENT/PUBLISHED**?
3. Điều gì xảy ra nếu RabbitMQ đã nhận nhưng publisher confirm thất lạc?
4. Điều gì xảy ra nếu broker đã confirm nhưng relay crash **trước khi đánh dấu SENT**?
5. Làm sao người nhận không tạo **hai hóa đơn** khi relay phát cùng event lần nữa?

Đó là chủ đề trực tiếp **“Xác nhận publish, đánh dấu outbox và khả năng gửi trùng”** của chương **Nhất quán nghiệp vụ**. Bài thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange/queue/binding/routing, lập trình Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, flow control, bảo mật và vận hành cụm.

### Sau khi học, bạn có thể

1. Phân biệt **DB commit**, **AMQP publisher confirm**, **mandatory/basic.return**, **outbox SENT** và **consumer ACK**.
2. Thiết kế đúng transaction **business state + outbox row**.
3. Nêu bất biến: chỉ đánh dấu outbox SENT sau khi có **bằng chứng broker chấp nhận publish** và route thỏa hợp đồng.
4. Nhận ra rằng **confirm UNKNOWN** không đồng nghĩa NACK và việc gửi lại có thể sinh bản trùng.
5. Giải thích vì sao **SENT** không phải bằng chứng người tiêu thụ đã xử lý.
6. Xây relay với `SELECT ... FOR UPDATE SKIP LOCKED`, lease, claim token và retry có backoff.
7. Viết code Java RabbitMQ client/JDBC và Spring AMQP có đối chiếu confirm/return với outbox ID.
8. Giữ nguyên **logical event ID** qua retries, recovery, resends và DLQ replay.
9. Kết hợp consumer **transactional inbox/idempotency** để đạt hiệu ứng nghiệp vụ không bị lặp.
10. Kiểm thử những điểm crash và giám sát độ trễ outbox, trạng thái UNKNOWN, duplicate ratio, route sai.

> Phạm vi: RabbitMQ AMQP 0-9-1, publisher confirms và Java/Spring AMQP. Ví dụ PostgreSQL sử dụng cơ chế giao dịch/khóa hàng cụ thể; nếu dùng DB khác, thay bằng concurrency primitive tương ứng. Không gọi đây là “exactly-once delivery”: mục tiêu là **at-least-once publish có kiểm soát + idempotent business effects**.

## 2. Dual-write problem: nguyên nhân cần transactional outbox

### 2.1. Cách sai A — commit DB rồi publish trực tiếp

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Order DB
    participant R as RabbitMQ
    API->>DB: UPDATE order status=PAID
    DB-->>API: COMMIT OK
    Note over API: Crash tại đây
    API--xR: Publish OrderPaid không xảy ra
    Note over DB,R: DB đã PAID nhưng Billing không nhận event
```

Dù dùng publisher confirms, đoạn code chưa chạy tới publish thì confirm không thể cứu được. Có thể thêm reconciliation job, nhưng bản chất là có **khoảng trống không atomic giữa DB và broker**.

### 2.2. Cách sai B — publish trước rồi commit DB

```mermaid
sequenceDiagram
    participant API as Order API
    participant R as RabbitMQ
    participant DB as Order DB
    API->>R: Publish OrderPaid
    R-->>API: Publisher confirm ACK
    API->>DB: UPDATE order
    DB-->>API: ROLLBACK / DB down
    Note over R,DB: Billing có thể nhận event cho thay đổi chưa commit
```

Publisher confirm chỉ chứng minh broker đã nhận trách nhiệm theo semantics của publish; nó **không làm DB transaction commit**.

### 2.3. Cách đúng — một DB transaction ghi business state và outbox intent

```mermaid
flowchart LR
    API["Order API"] --> TX["BEGIN DB transaction"]
    TX --> O["UPDATE orders<br/>PAID"]
    O --> OB["INSERT outbox<br/>OrderPaid(E-500)"]
    OB --> COMMIT["COMMIT cùng transaction"]
    COMMIT --> RELAY["Outbox Relay<br/>poll/claim"]
    RELAY --> P["basic.publish<br/>publisher confirm"]
    P --> SENT["Mark SENT<br/>nếu confirmed + routed"]
    P --> Q["RabbitMQ queue"]
    Q --> C["Billing Consumer<br/>idempotent"]
```

Trong một database, thay đổi `orders` và tạo outbox event **cùng commit hoặc cùng rollback**. Sau đó relay có thể phát lại outbox event bao nhiêu lần cần thiết cho đến khi biết broker đã chấp nhận, nhưng người nhận phải **lũy đẳng**.

### 2.4. Transactional outbox giải quyết và không giải quyết điều gì?

| Mục tiêu | Transactional outbox có giúp? | Điều kiện |
| --- | --- | --- |
| Không có order PAID nhưng quên tạo ý định phát event | **Có** | Cùng một DB transaction |
| Không phát event nếu order rollback | **Có** | Outbox cũng rollback |
| Khôi phục khi publisher/relay process chết | **Có** | Poll các rows chưa SENT |
| Biết broker đã nhận publish | **Cần publisher confirm** | Outbox riêng chưa đủ |
| Biết message đã route vào queue mong muốn | **Cần routing contract, returns/giám sát** | Confirm ACK một mình chưa đủ |
| Đảm bảo không publish trùng | **Không** | Crash/UNKNOWN có thể resend |
| Đảm bảo consumer không xử lý trùng | **Không** | Cần idempotent inbox/business guard |
| Giao dịch atomic giữa DB và broker | **Không** | Outbox là giải pháp recovery, không phải XA |
| Đảm bảo mọi consumer đã xử lý xong | **Không** | Consumer ACK/domain acknowledgement là luồng khác |

## 3. Năm loại “đã xác nhận” phải phân biệt

### 3.1. Một timeline có ba hệ thống

```text
T1 Order DB COMMIT
   - order PAID và outbox E-500 NEW bền trong một DB.

T2 Relay basic.publish(E-500)
   - Client gửi AMQP frames; chưa được coi thành công.

T3 RabbitMQ publisher confirm ACK
   - Broker xác nhận đã nhận trách nhiệm theo semantics
     exchange/queue và durability liên quan.

T4 Relay UPDATE outbox SET state=SENT
   - Order DB ghi đã có bằng chứng publish.
   - Có thể lỗi giữa T3 và T4.

T5 Billing consumer receives/DB commit/ACK
   - Đây là tiến trình KHÁC, có thể xảy ra sau T4.
```

**Không gộp T3, T4 và T5 thành một “ACK” duy nhất.** Publisher confirm và consumer acknowledgment hoàn toàn độc lập.

### 3.2. Bảng nghĩa của từng tín hiệu

| Sự kiện | Nơi phát sinh | Chứng minh điều gì? | **Không** chứng minh |
| --- | --- | --- | --- |
| `COMMIT` order + outbox | Order Database | Business state và publish intent bền vững | Broker đã nhận event |
| `basic.publish` call return ở Java | Publisher process | Client API đã thực hiện gọi publish | Broker accepted/durable/routed |
| Publisher confirm **ACK** | RabbitMQ broker | Broker chấp nhận publish theo loại đích và điều kiện persistence | Consumer đã commit business effect |
| Publisher confirm **NACK** | RabbitMQ broker | Broker không nhận trách nhiệm thành công cho publish | Message chắc chắn không xuất hiện ở bất cứ đâu |
| Confirm **timeout / connection lost** | Publisher observer | Chưa biết broker đã chấp nhận hay chưa | Broker chắc chắn chưa nhận |
| `basic.return` với `mandatory=true` | RabbitMQ broker | Publish không route được vào queue theo ngữ nghĩa mandatory | Chắc chắn có consumer xử lý hay không |
| Outbox `state=SENT` | Order Database | Relay có cơ sở ghi đã hoàn tất bước publish | Billing đã hoàn tất |
| Consumer `basic.ack` | Billing consumer | Broker được phép bỏ delivery đó | DB đã commit, nếu consumer code sai |
| Business `COMMIT` invoice | Billing Database | Invoice và inbox dedupe marker đã bền | Order relay chỉ gửi một physical copy |

### 3.3. “Accepted” phải đọc cùng queue type/durability

- Với **persistent message** gửi tới **durable classic queue**, publisher confirm giúp xác định broker đã nhận trách nhiệm lưu trữ theo semantics của queue và cấu hình broker.
- Với **quorum queue**, confirms gắn với việc message được replicated/committed theo quorum semantics. Cần majority hoạt động để đạt bảo đảm dự kiến.
- Với **transient message/queue non-durable**, confirm ACK không biến dữ liệu thành persisted across crashes.
- Broker còn chịu hạn chế của storage, cluster, TTL, max length và chính sách discard/dead-letter. Confirm không phải hợp đồng “message tồn tại mãi” hay “consumer sẽ thành công”.

Với sự kiện cần độ bền, hãy sử dụng **durable exchange, durable target queue thích hợp, persistent delivery mode**, cấu hình publisher confirms và vận hành RabbitMQ cluster đúng mức.

## 4. Publisher confirms hoạt động thế nào?

### 4.1. Bật confirm mode trên **channel publish**

```java
Channel channel = rabbitConnection.createChannel();
channel.confirmSelect();  // xác nhận publish trên channel này

channel.basicPublish(
    "orders.events",
    "orders.paid",
    true,          // mandatory
    properties,
    body);

channel.waitForConfirmsOrDie(10_000);
```

`confirmSelect()` bật confirm mode; broker gửi `basic.ack` hoặc `basic.nack` liên quan đến các lần publish. Một lời gọi `basicPublish` hoàn tất **không đồng nghĩa publish đã confirmed**.

### 4.2. Sequence number chỉ có phạm vi publish channel

```java
long seqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, props, body);
```

`seqNo`:

- Tăng trên publish channel đã bật confirm mode.
- Không phải `eventId` của domain.
- Không phải `deliveryTag` trên channel consumer.
- Không phải thứ tự business version hoặc outbox ID.
- Reset phạm vi khi channel mới được tạo; không lưu sequence number như business identity bền vững.

Trong relay nhiều messages inflight, cần map:

```text
publisher channel generation=G7
publishSeqNo=101 → outboxEventId=E-500
publishSeqNo=102 → outboxEventId=E-501
publishSeqNo=103 → outboxEventId=E-502
```

Khi broker xác nhận, tìm đúng outbox ID, không cập nhật nhầm row.

### 4.3. Confirm ACK/NACK không nhất thiết theo thứ tự application kỳ vọng

Broker có thể confirm asynchronously. Một confirm có `multiple=true` biểu thị xác nhận **nhiều publish sequence numbers cho tới delivery tag đó** trong channel. Nếu chỉ dùng callback bất đồng bộ, phải xử lý đúng:

```text
ACK(tag=105, multiple=true):
  xác nhận tất cả outstanding publishSeqNo <= 105
  trên ĐÚNG channel/generation,
  không phải chỉ message tại seqNo=105.

ACK(tag=108, multiple=false):
  chỉ xác nhận seqNo=108.
```

Không bao giờ lấy **thứ tự callback được nhận** làm thứ tự business events. Nhiều channels xác nhận độc lập; khi reconnect phải quản lý các outstanding chưa rõ.

### 4.4. Confirm timeout là UNKNOWN, không phải NACK

Một tình huống:

```mermaid
sequenceDiagram
    participant P as Outbox Relay
    participant R as RabbitMQ
    P->>R: basic.publish E-500
    R->>R: Chấp nhận/persist theo queue semantics
    R--xP: Publisher confirm ACK thất lạc
    Note over P: Timeout: UNKNOWN
    P->>R: Retry E-500 cùng eventId
    R->>R: Có thể lưu hai physical copies
```

**Quy tắc bắt buộc:** Khi confirm timeout/connection loss, **không mark SENT** vì thiếu bằng chứng. Relay có thể để row IN_FLIGHT chờ lease hết hạn rồi gửi lại. Nếu publish lần đầu đã thành công, duplicate là hệ quả được dự liệu.

## 5. Publisher confirm ACK vẫn có thể đi cùng `basic.return`

### 5.1. Vì sao `mandatory=true` quan trọng?

Nếu exchange tồn tại nhưng routing key không khớp **bất kỳ queue nào**, broker có thể chấp nhận publish vào exchange rồi không đưa message đến queue. Với `mandatory=false`, message unroutable thường bị drop/handled via alternate exchange mà publisher không được basic.return thông báo như mong đợi.

Ngay cả khi **message unroutable**, broker có thể gửi **publisher confirm ACK** vì nó đã xử lý publish thành công về mặt broker.

Ví dụ:

```text
Exchange: orders.events
Routing key: orders.paid
Binding đang bị thiếu.

basic.publish(mandatory=true)
    → basic.return(NO_ROUTE)
    → publisher confirm ACK

Nếu code chỉ nhìn confirm ACK:
    → mark outbox SENT
    → Billing chưa hề có event trong queue.
```

### 5.2. Hợp đồng mark SENT phải xét **confirm và routing outcome**

Một chính sách an toàn khi yêu cầu event tới ít nhất một queue:

```text
if publish-confirm ACK AND no mandatory return
   AND topology/routing contract đúng:
     mark outbox SENT
else if publish was returned:
     mark RETRY / ROUTING_ERROR (không SENT)
else if publish-confirm NACK:
     schedule retry
else if timeout / connection lost:
     UNKNOWN → retry sau lease / reconnection
```

**Lưu ý:** `mandatory=true` chỉ đảm bảo phát hiện **không có queue nào route** theo AMQP mandatory semantics; nó **không chứng minh message đã đến tất cả queue nghiệp vụ mong đợi**. Nếu exchange route ít nhất một queue (ví dụ audit), nhưng mất binding Billing, mandatory return có thể **không xảy ra**. Cần kiểm tra topology/bindings, consumer-specific SLO, audit hoặc end-to-end business confirmations khi hợp đồng yêu cầu một danh sách đích.

### 5.3. Thứ tự broker gửi return và confirm

RabbitMQ gửi `basic.return` của message không định tuyến được **trước** publisher confirm liên quan trên channel. Tuy nhiên, application callbacks cần được liên kết đúng publish/seqNo và xử lý an toàn trước khi quyết định mark SENT.

Không dùng một flag `unroutable=false` dùng chung cho hàng trăm publish cùng channel mà không có correlation. Trong mô hình asynchronous/inflight, liên kết `basic.return` với `messageId`/`CorrelationData` rồi đánh giá cùng confirm.

### 5.4. Alternate Exchange có thể thay đổi kết quả

Nếu exchange cấu hình **alternate exchange (AE)**, message không khớp binding chính có thể được định tuyến qua AE. Khi đã có queue đích qua AE, `mandatory` có thể không gửi basic.return; điều này **chưa đảm bảo** đúng queue nghiệp vụ mà bạn muốn.

Do đó:

- Dùng routing contract rõ cho business event.
- Không xem một audit/unrouted parking queue như bằng chứng đã deliver tới Billing.
- Monitor depth của alternate/unroutable queue.
- Test binding changes và alternate exchange trong staging.

## 6. Vòng đời một outbox row

### 6.1. Các trạng thái gợi ý

```mermaid
stateDiagram-v2
    [*] --> NEW: Business transaction COMMIT
    NEW --> IN_FLIGHT: Relay claim + lease
    RETRY --> IN_FLIGHT: next_attempt_at reached
    IN_FLIGHT --> SENT: confirmed ACK, routed OK, DB mark COMMIT
    IN_FLIGHT --> RETRY: returned/unroutable hoặc definite NACK
    IN_FLIGHT --> UNKNOWN: timeout, channel error, process crash
    UNKNOWN --> RETRY: lease expires / operator recovers
    IN_FLIGHT --> RETRY: lease expired / reclaim
    SENT --> [*]
```

Đây là **mô hình nghiệp vụ**, không phải bộ trạng thái RabbitMQ có sẵn. Trong database có thể không cần literal `UNKNOWN`: một row `IN_FLIGHT` có `locked_until` quá hạn thể hiện “kết quả publish chưa rõ, cần xử lý lại”.

### 6.2. Ý nghĩa chính xác

| State | Đã ghi business state? | Có bằng chứng broker nhận? | Có thể relay gửi lại? |
| --- | --- | --- | --- |
| `NEW` | Có | Chưa | Có |
| `IN_FLIGHT` | Có | Chưa có kết quả bền trong DB | Nếu lease hết hạn hoặc recover |
| `RETRY` | Có | Chưa được chấp nhận theo policy | Có, sau backoff |
| `SENT` | Có | Có confirm ACK cùng routing contract và DB đã commit mark | Thông thường không |
| `UNKNOWN` (tùy chọn) | Có | Kết quả không chắc chắn | Có, với duplicate risk |

### 6.3. Ba bất biến bất khả nhượng

**Bất biến I — DB + outbox atomic:**

> Nếu `orders.status='PAID'` đã commit do command này, phải có ý định phát `OrderPaid` tương ứng trong outbox (cùng transaction).

**Bất biến II — không mark SENT sớm:**

> Outbox `SENT` chỉ được commit sau khi có bằng chứng publish theo contract, **không chỉ sau lệnh `basicPublish` hoặc một callback bất kỳ**.

**Bất biến III — mọi logical event có danh tính ổn định:**

> Retry, relay failover và republish phải giữ cùng `outbox_id/eventId`. Consumer phải xử lý lũy đẳng để nhiều physical copies cho **tối đa một business effect hợp lệ**.

### 6.4. “SENT” chỉ là trạng thái publish, không phải trạng thái xử lý cuối

Một row `SENT` không đồng nghĩa:

- Event đã được Billing consume.
- Billing đã tạo invoice.
- Message chưa bị TTL/overflow/DLX.
- Consumer đã ACK.
- Mọi downstream subscriber nhận đủ.

Nếu cần trạng thái business end-to-end, dùng event phản hồi như `InvoiceCreated`/`InvoiceRejected`, workflow/saga state, reconciliation và metrics ở consumer, **không lạm dụng cột `outbox.status`**.

## 7. Ma trận crash: vì sao gửi trùng là điều không thể loại bỏ chỉ bằng outbox?

| Điểm sự cố | RabbitMQ có thể đã nhận? | DB outbox state | Lần relay sau | Kết quả |
| --- | --- | --- | --- | --- |
| Trước business DB COMMIT | Chưa publish | Row chưa commit | Không thấy row | Không có event mồ côi |
| Sau DB COMMIT, trước claim | Chưa publish | `NEW` | Claim và publish | Bình thường |
| Sau claim, trước `basicPublish` | Chưa | `IN_FLIGHT` | Reclaim sau lease | Có độ trễ, không mất |
| Trong khi truyền publish frames | **UNKNOWN** | `IN_FLIGHT` | Retry | Có thể gửi trùng |
| Broker nhận, confirm NACK | Có thể có side-effect trạng thái broker cần xem xét | `IN_FLIGHT/RETRY` | Retry có kiểm soát | Có thể duplicate/UNKNOWN |
| Broker nhận, confirm ACK tới relay | Có | `IN_FLIGHT` | Relay chuẩn bị mark | Chưa xong DB status |
| **Sau confirm ACK, trước UPDATE SENT** | **Có** | `IN_FLIGHT` | Retry | **Duplicate có thể xảy ra** |
| Sau UPDATE SENT nhưng trước DB COMMIT | Có | Update rollback khi crash | Retry | **Duplicate có thể xảy ra** |
| DB COMMIT SENT thành công | Có bằng chứng broker accepted | `SENT` | Không publish lại thông thường | Có thể consumer chưa xử lý |
| DB commit SENT thành công nhưng relay không thấy response | Có | Có thể `SENT` | Query DB; nếu vẫn `IN_FLIGHT` thì resend | Cần idempotency |
| Nhiều relay claim chồng lease | Có thể cả hai publish | Có thể chỉ một token cập nhật SENT | Chấp nhận duplicate, không mất | Consumer dedupe |
| Consumer commit rồi ACK thất lạc | Publish đã xong | `SENT` | Relay không liên quan | **Consumer redelivery** cũng có duplicate |

### 7.1. Cửa sổ không thể loại bỏ với hai hệ thống không chung transaction

```text
RabbitMQ broker:
  E-500 accepted, confirm ACK

Outbox relay:
  nhận ACK
  crash TRƯỚC khi mark SENT trong PostgreSQL

PostgreSQL:
  E-500 còn IN_FLIGHT/NEW/RETRY

Relay sau restart:
  không có bằng chứng bền outbox SENT
  buộc phải publish E-500 lần nữa

RabbitMQ:
  có thể có hai physical messages cùng E-500
```

Nếu chọn **không resend** để tránh duplicate, bạn có thể **mất event** trong trường hợp broker thật sự chưa nhận. Nếu chọn **resend** để tránh mất event, bạn phải chấp nhận duplicate trong trường hợp broker đã nhận.

Đây là đánh đổi cốt lõi của **at-least-once publish**. Transactional outbox **không tạo atomic commit giữa PostgreSQL và RabbitMQ**.

### 7.2. Sai lầm nguy hiểm: mark SENT trước confirm

```text
UPDATE outbox SET status='SENT'
COMMIT
basic.publish(E-500)
RabbitMQ connection refused / lost

Relay lần sau bỏ qua E-500 vì đã SENT
→ Business event có thể mất vĩnh viễn.
```

**Không đánh đổi at-least-once bằng cách đánh dấu trước**, trừ khi hệ thống chấp nhận mất event và ghi rõ contract (không phải transactional outbox đáng tin cậy).

## 8. PostgreSQL schema: outbox có identity, claim, retry và SENT

Bảng minh họa cho PostgreSQL:

```sql
CREATE TABLE orders (
    order_id           TEXT PRIMARY KEY,
    state              TEXT NOT NULL,
    version            BIGINT NOT NULL CHECK (version >= 0),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id           UUID PRIMARY KEY,
    aggregate_id       TEXT NOT NULL,
    aggregate_version  BIGINT NOT NULL,
    event_type         TEXT NOT NULL,
    exchange_name      TEXT NOT NULL,
    routing_key        TEXT NOT NULL,
    payload            JSONB NOT NULL,

    state              TEXT NOT NULL DEFAULT 'NEW'
                       CHECK (state IN ('NEW','IN_FLIGHT','RETRY','SENT')),
    claim_token        UUID,
    locked_until       TIMESTAMPTZ,
    attempts           INTEGER NOT NULL DEFAULT 0
                       CHECK (attempts >= 0),
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error         TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at            TIMESTAMPTZ,

    CONSTRAINT uq_outbox_aggregate_event
      UNIQUE (aggregate_id, aggregate_version, event_type)
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (next_attempt_at, created_at, event_id)
    WHERE state IN ('NEW','RETRY');

CREATE INDEX idx_outbox_expired_claim
    ON outbox_events (locked_until)
    WHERE state='IN_FLIGHT';

CREATE INDEX idx_outbox_sent_retention
    ON outbox_events (sent_at)
    WHERE state='SENT';
```

### 8.1. Vì sao cần những trường này?

- `event_id`: logical event identity giữ nguyên qua mọi publish attempt.
- `aggregate_id/version`: phục vụ ordering, audit và chống một business transition tạo trùng events nếu contract yêu cầu.
- `exchange_name/routing_key`: lưu destination snapshot; thay đổi routing strategy cần có version/migration.
- `payload`: nội dung bền vững; **không sửa lại event đã được sinh** khi retry nếu không có quy trình versioned correction.
- `state`: kết quả relay.
- `claim_token`: fencing token ngăn worker cũ cập nhật trạng thái của lease mới.
- `locked_until`: cho phép instance khác recover sau crash.
- `attempts`: đếm **outbox publish attempts**, không phải consumer deliveries.
- `next_attempt_at`: backoff, giảm retry storm.
- `last_error`: chẩn đoán; tránh chứa secrets/payload nhạy cảm.
- `sent_at`: khi database commit ghi nhận đã publish, không phải thời điểm consumer hoàn tất.

### 8.2. Dùng database thời gian nhất quán cho lease

Dùng `now()` trong SQL server để tính `locked_until` và `next_attempt_at`, tránh hai relay hosts có clock skew rồi cùng cho rằng lease đã hết.

**Lưu ý:** Trong PostgreSQL, `now()` là transaction start timestamp. Với một claim statement ngắn, dùng `now()` thường hợp lý; với transaction dài, cân nhắc `clock_timestamp()` hoặc giữ transaction ngắn. Không giữ lock DB trong toàn bộ thời gian chờ broker confirm.

### 8.3. Bảng orders/outbox không phải toàn bộ hệ thống

Ngoài schema này, production còn có:

- Business command idempotency (tránh caller gửi hai lệnh `PayOrder` tạo hai versions).
- Outbox relay metadata/observability.
- Rate limits, access control, schema migration và retention.
- Consumer processed-events/inbox table.
- Nếu cần nhiều downstream effects, mỗi consumer có scope dedupe và workflow state riêng.

## 9. Business transaction: ghi order PAID và outbox event **cùng COMMIT**

### 9.1. SQL minh họa

```sql
BEGIN;

UPDATE orders
SET state = 'PAID',
    version = version + 1,
    updated_at = now()
WHERE order_id = :orderId
  AND state = 'PAYMENT_PENDING'
RETURNING version;

-- Khi UPDATE trả đúng 1 row, dùng new version đó:
INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    aggregate_version,
    event_type,
    exchange_name,
    routing_key,
    payload
) VALUES (
    :stableEventId,
    :orderId,
    :newVersion,
    'order.paid.v1',
    'orders.events',
    'orders.paid',
    CAST(:eventJson AS jsonb)
);

COMMIT;
```

**Đây là pseudocode SQL có parameters**, không phải một script `psql` chạy nguyên văn vì phải lấy `RETURNING version` và truyền vào INSERT trong cùng application transaction.

### 9.2. Ràng buộc cực quan trọng

- Nếu `UPDATE` trả **0 row**, không tạo event `OrderPaid` như thể payment transition thành công. Phải kiểm tra state hiện tại/command idempotency.
- Nếu `INSERT outbox` thất bại, **ROLLBACK cả UPDATE orders**.
- Nếu commit thành công nhưng API response thất lạc, client có thể retry PayOrder; business command ID hoặc state transition guard phải tránh tạo eventId mới cho cùng transition.
- Không publish RabbitMQ ngay trong transaction để “giảm latency”: xác nhận broker và DB commit vẫn không atomic.
- `eventId` được tạo **một lần** và được lưu trong outbox; relay **không sinh UUID mới mỗi attempt**.

### 9.3. Outbox intent không đồng nghĩa mọi event cho cùng order được publish đúng thứ tự

Nếu order O-1 có events version 7 rồi 8, nhiều relay instances có thể claim hai rows và gửi version 8 trước 7. `SKIP LOCKED` tối ưu throughput, **không đảm bảo per-aggregate publish ordering**.

Nếu business yêu cầu thứ tự, cần một trong các phương án:

- Một lane/partition theo `aggregate_id`, serialize publish events của cùng key.
- Query/claim chỉ cho phép version kế tiếp nếu version trước đã được xác nhận SENT, kết hợp invariant DB.
- CDC theo DB log commit order và partitioning có hợp đồng rõ.
- Consumer `aggregateVersion` guard + durable pending inbox khi delivery tới sai thứ tự.

Outbox giúp **không bỏ sót event**, nhưng sequencing là một yêu cầu độc lập.

## 10. Claim outbox rows với nhiều relay instances

Nếu có hai workers cùng đọc:

```sql
SELECT *
FROM outbox_events
WHERE state='NEW'
ORDER BY created_at
LIMIT 1;
```

cả hai có thể chọn cùng row. **Nếu không có cơ chế claim atomically**, cùng event được publish hai lần ngay cả khi chưa có crash.

### 10.1. `FOR UPDATE SKIP LOCKED` để chia việc

```sql
WITH candidate AS (
    SELECT event_id
    FROM outbox_events
    WHERE
      (
        state IN ('NEW','RETRY')
        AND next_attempt_at <= now()
      )
      OR (
        state='IN_FLIGHT'
        AND locked_until < now()
      )
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE outbox_events o
SET state='IN_FLIGHT',
    claim_token=:newClaimToken,
    locked_until=now() + INTERVAL '120 seconds',
    attempts=o.attempts+1,
    last_error=NULL
FROM candidate
WHERE o.event_id=candidate.event_id
RETURNING o.event_id,
          o.exchange_name,
          o.routing_key,
          o.payload::text AS payload_json,
          o.aggregate_id,
          o.aggregate_version,
          o.claim_token;
```

Toàn bộ `UPDATE ... FROM candidate RETURNING` chạy **trong một database transaction ngắn** (một SQL statement ở autocommit cũng là một transaction). Rows đã bị worker khác khóa sẽ được skip.

### 10.2. Không giữ DB transaction/row lock khi chờ confirm

**Sai:**

```text
BEGIN
SELECT FOR UPDATE 100 outbox rows
basic.publish / waitForConfirms(10 seconds)
UPDATE SENT
COMMIT

→ Giữ DB locks qua network wait,
  giảm concurrency và dễ gây blocking/deadlock.
```

**Đúng:**

```text
BEGIN/short statement:
  claim row with unique claimToken
  set IN_FLIGHT, locked_until
COMMIT

Publish outside DB transaction:
  wait for broker confirm / handle returns

BEGIN/short statement:
  if claimToken still matches:
    mark SENT or RETRY
COMMIT
```

### 10.3. Vì sao cần `claim_token` (fencing)?

```text
T0 Relay A claim E-500, token=A, lease until T0+120s
T1 Relay A publish, bị pause 3 phút
T2 Lease A hết; Relay B claim E-500, token=B
T3 Relay B publish, confirm, mark SENT token=B
T4 Relay A thức dậy với confirm cũ
T5 Relay A cố UPDATE E-500 WHERE token=A
   → 0 row; không được ghi đè trạng thái mới.
```

SQL mark SENT:

```sql
UPDATE outbox_events
SET state='SENT',
    sent_at=now(),
    claim_token=NULL,
    locked_until=NULL,
    last_error=NULL
WHERE event_id=:eventId
  AND claim_token=:claimToken
  AND state='IN_FLIGHT';
```

Nếu `rowsAffected=0`, không coi là “mark thành công”: lease đã bị thay hoặc row đã được xử lý. Kiểm tra state thực tế và ghi telemetry. **Fencing bảo vệ database state**, không thể “thu hồi” một physical publish đã gửi vào RabbitMQ; hai copies vẫn có thể tồn tại.

### 10.4. Lease phải phù hợp timeout và shutdown

Ví dụ:

```text
Broker confirm timeout: 10s
Outbox claim lease:    120s
Worker shutdown grace: 20s
Retry backoff:          5..60s (+ jitter)
```

Các số chỉ minh họa. Với tải cao, batch/network latency, broker flow control hoặc disk alarms có thể khiến confirm lâu hơn. Nếu lease ngắn hơn thời gian publish/confirm thật, workers sẽ reclaim sớm, làm duplicate rate tăng. Nếu lease quá dài, recovery sau crash bị chậm. Với batch dài, dùng lease extension có token kiểm tra, hoặc chia batch nhỏ.


## 11. Java/JDBC: phát sinh outbox row trong transaction nghiệp vụ

Đây là lớp giao dịch phía **Order Service**, chạy trước outbox relay. Mục tiêu là **business transition + stable event ID + outbox intent cùng commit**.

### 11.1. Dependencies tối thiểu

Ví dụ dùng Java 17+, PostgreSQL JDBC và Jackson. Nếu dùng Spring Boot, có thể sử dụng `JdbcTemplate`/transaction manager tương ứng. Ví dụ Maven để minh họa API:

```xml
<dependencies>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.5</version>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.4</version>
  </dependency>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
  </dependency>
</dependencies>
```

Các phiên bản nêu trên minh họa cách sử dụng API, không phải cam kết phiên bản mới nhất hay bắt buộc dùng trong dự án; áp BOM và security baseline của tổ chức.

### 11.2. Lớp transaction thuần JDBC

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

public final class OrderPaidCommand {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final DataSource dataSource;

    public OrderPaidCommand(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Return event ID đã commit khi transition thực sự xảy ra.
    // Có thể return null nếu state không còn PAYMENT_PENDING;
    // caller phải đọc state và phân loại idempotent command.
    public UUID markPaid(
            String orderId,
            String paymentId,
            BigDecimal amount,
            String currency)
            throws Exception {

        if (amount == null || amount.signum() <= 0 ||
                currency == null || currency.length() != 3) {
            throw new IllegalArgumentException(
                    "Invalid payment amount/currency");
        }

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);

            try {
                Long version = null;

                try (PreparedStatement ps = db.prepareStatement(
                        "UPDATE orders " +
                        "SET state='PAID', version=version+1, " +
                        "updated_at=now() " +
                        "WHERE order_id=? " +
                        "AND state='PAYMENT_PENDING' " +
                        "RETURNING version")) {

                    ps.setString(1, orderId);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) {
                            version = rs.getLong(1);
                        }
                    }
                }

                if (version == null) {
                    // Không sinh OrderPaid event mới khi transition
                    // thực tế không được thực hiện.
                    db.commit();
                    return null;
                }

                UUID stableEventId = UUID.randomUUID();

                String payload = JSON.writeValueAsString(Map.of(
                        "eventId", stableEventId.toString(),
                        "eventType", "order.paid.v1",
                        "orderId", orderId,
                        "aggregateVersion", version,
                        "paymentId", paymentId,
                        "amount", amount,
                        "currency", currency));

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO outbox_events " +
                        "(event_id, aggregate_id, aggregate_version, " +
                        " event_type, exchange_name, routing_key, " +
                        " payload) " +
                        "VALUES (?, ?, ?, ?, ?, ?, " +
                        " CAST(? AS jsonb))")) {
                    ps.setObject(1, stableEventId);
                    ps.setString(2, orderId);
                    ps.setLong(3, version);
                    ps.setString(4, "order.paid.v1");
                    ps.setString(5, "orders.events");
                    ps.setString(6, "orders.paid");
                    ps.setString(7, payload);
                    ps.executeUpdate();
                }

                // Cả order PAID và outbox E-id đều commit.
                db.commit();
                return stableEventId;

            } catch (Exception failure) {
                db.rollback(); // cả business change và outbox intent
                throw failure;
            }
        }
    }
}
```

### 11.3. Điểm cần sửa trong production

- Phải xác thực `paymentId`, trạng thái payment thật, quyền gọi API và `orderId`.
- Nếu client retry command sau một **UNKNOWN DB COMMIT**, `markPaid` có thể trả null vì order đã PAID. API phải có **command idempotency key** và truy vấn outbox/business record để trả lại kết quả hợp lệ, không mù quáng coi null là thất bại.
- `stableEventId` được tạo trong transaction; sau khi commit, nó sống trong outbox và được dùng cho mọi publish attempts.
- Không có `rabbitTemplate.convertAndSend` hay `basicPublish` trong lớp trên: intentional để tránh dual-write.
- Outbox schema có unique `(aggregate_id,aggregate_version,event_type)`, giúp phát hiện logic tạo trùng cùng business transition.
- Nếu một command cần tạo **nhiều** events cùng aggregate version/type, thay unique business key theo contract; đừng áp uniqueness quá rộng.
- Cần transaction isolation phù hợp, database constraints, migration, timeout và metrics.
- Nếu PostgreSQL commit trả exception do connection loss, kết quả có thể là **UNKNOWN**; khi retry command nên đối soát state thay vì tự phát eventId mới.

## 12. Java RabbitMQ client: publisher confirms và mandatory returns

Một relay thuần Java phải liên kết **outbox row → publish attempt → publisher confirm → routing result**.

### 12.1. Java publisher đơn giản minh họa đường confirm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class OnePublishConfirmExample {

    public static void publishConfirmed(
            Connection rabbitConnection,
            UUID stableEventId,
            String jsonBody) throws Exception {

        try (Channel channel = rabbitConnection.createChannel()) {
            channel.confirmSelect();

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(stableEventId.toString())
                        .contentType("application/json")
                        .deliveryMode(2) // persistent
                        .build();

            channel.basicPublish(
                    "orders.events",
                    "orders.paid",
                    true, // mandatory: bật basic.return
                    properties,
                    jsonBody.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);

            // Quan trọng: code này CHỈ chứng minh confirm.
            // Chưa xử lý basic.return nên KHÔNG được đánh dấu
            // SENT chỉ vì waitForConfirmsOrDie đã return.
        }
    }
}
```

**Không copy riêng ví dụ này làm outbox relay production**: `waitForConfirmsOrDie` chỉ giúp xác định confirm ACK/NACK/timeout; cần liên kết `basic.return` để phát hiện publish unroutable. Phần Spring ở mục 14 triển khai đường an toàn bằng `CorrelationData`.

### 12.2. Nếu dùng Java client API trực tiếp

Với những người không dùng Spring, có thể đăng ký:

```java
channel.confirmSelect();

// ACK/NACK callbacks nhận publish sequence number:
channel.addConfirmListener(
    (sequenceNumber, multiple) -> {
        // Tìm outstanding theo seqNo + channel generation.
        // multiple=true: xử lý tất cả seqNo <= tag.
    },
    (sequenceNumber, multiple) -> {
        // NACK: phân loại outstanding, schedule retry.
    }
);

channel.addReturnListener(
    (replyCode, replyText, exchange, routingKey, props, body) -> {
        // Link props.getMessageId() → outbox event ID.
        // Mark ROUTING_ERROR, không SENT.
    }
);
```

Cần thiết kế **state machine cho mỗi outstanding publish**: returned/not-returned, confirm ACK/NACK, channel generation, timeout, idempotency key. Nếu batch/in-flight, không dùng một Boolean `returned` cho toàn channel.

Ngoài ra, không chia sẻ một AMQP channel cho nhiều threads **publish đồng thời** mà không có cơ chế đồng bộ, vì Java client cảnh báo frame interleaving và confirm correlation sai. Mỗi publisher worker nên sở hữu một channel riêng.

### 12.3. Trường hợp false positive thường gặp

```text
Publish E-500 mandatory=true
RabbitMQ basic.return(NO_ROUTE)
RabbitMQ publisher basic.ack(seqNo=7)

App:
  if (confirmAck) update outbox SENT

Kết quả:
  Outbox SENT nhưng không có Billing queue nhận E-500.
```

Cách tránh: cần đối chiếu return và confirm của **cùng event**. Trong Spring AMQP CorrelationData, returned message được cung cấp trước khi future confirm hoàn tất (ở phiên bản framework hỗ trợ cơ chế correlated confirms/returns). Vì vậy có thể kiểm tra đồng thời hai điều kiện một cách thuận tiện.

### 12.4. Trường hợp delayed callback/timeout

Nếu timeout chờ confirm, **không tiếp tục dùng chính outstanding seqNo đó như kết quả chắc chắn**, cũng không mark SENT. Khi channel đóng, các confirm callbacks chưa đến sẽ bị mất/unknown; publisher worker khởi tạo channel/correlation generation mới khi resend.

Đừng tạo eventId mới để “phân biệt lần retry”; nếu cần log publish attempt ID, dùng field riêng `publishAttemptId` và giữ `eventId` bất biến.

## 13. Spring AMQP: cấu hình publisher returns và correlated confirms

Spring AMQP hỗ trợ `RabbitTemplate`, publisher confirms với `CorrelationData` và returned messages.

### 13.1. Spring Boot configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Cần đảm bảo `CachingConnectionFactory` thực tế trong ứng dụng bật **correlated publisher confirms** và **publisher returns**. Nếu dùng connection factory tự tạo hoặc cơ chế khác ngoài Spring Boot auto-config, phải cấu hình tương đương trong code.

- `publisher-confirm-type=correlated` để nhận confirm cho từng publish tương ứng `CorrelationData`.
- `publisher-returns=true` để nhận returned messages.
- `mandatory=true` để broker trả về unroutable message theo semantics mandatory.
- Publisher permission phải cho phép write vào exchange; queue/bindings phải được provision.
- Không mặc định mọi deployment Spring AMQP/Boot version hỗ trợ đúng API được minh họa; kiểm tra BOM và integration test.

### 13.2. Tương quan bằng outbox event ID

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
        new CorrelationData(stableEventId.toString());
```

`correlation.getFuture()` hoàn tất với kết quả confirm; khi bật returns, Spring AMQP đặt `correlation.getReturned()` cho message bị return trước khi complete future confirm theo cơ chế tương quan được tài liệu hỗ trợ.

Phải phân biệt:

```text
CorrelationData.id
  = logical outbox event ID
  = để correlate publisher result ở ứng dụng

AMQP MessageProperties.messageId
  = stable event ID trong message metadata
  = để consumer nhận diện logical event
  = không được broker tự sinh

Publish sequence number
  = AMQP channel-local confirmation ID
  = Spring RabbitTemplate quản lý mapping khi correlated
```

### 13.3. Không tự đánh dấu SENT trong `ConfirmCallback` khi thiếu return state

Một callback đơn giản kiểu:

```java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (ack) {
        markSent(correlation.getId()); // CHƯA ĐỦ!
    }
});
```

có thể sai khi `mandatory=true` và basic.return xảy ra; chưa nói đến việc callback thread có I/O DB blocking và race với job lease khác. Hãy gom **confirm ACK + returned outcome + claim token**, rồi cập nhật database trong worker có lifecycle rõ.

## 14. Spring JDBC + RabbitTemplate: outbox relay đầy đủ theo từng row

Mục này là bản **tham chiếu thuật toán** dùng Spring JDBC, Spring AMQP và PostgreSQL. Nó nhấn mạnh correctness; bản chạy production cần pool sizing, log/metrics, graceful shutdown, scheduling, schema migration và integration tests.

### 14.1. Claim object là một snapshot immutable

```java
import java.util.UUID;

public record ClaimedOutbox(
        UUID eventId,
        String exchange,
        String routingKey,
        String payloadJson,
        UUID claimToken) {
}
```

Mỗi publish attempt đọc **payload của outbox row bền**, không tạo message mới từ live state order có thể đã thay đổi.

### 14.2. Spring JDBC repository có claim, mark SENT và RETRY

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class OutboxJdbcStore {

    private final JdbcTemplate jdbc;

    public OutboxJdbcStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<ClaimedOutbox> claimOne() {
        UUID token = UUID.randomUUID();

        String sql = """
            WITH candidate AS (
                SELECT event_id
                FROM outbox_events
                WHERE (
                    state IN ('NEW', 'RETRY')
                    AND next_attempt_at <= now()
                ) OR (
                    state='IN_FLIGHT'
                    AND locked_until < now()
                )
                ORDER BY created_at, event_id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE outbox_events o
            SET state='IN_FLIGHT',
                claim_token=?,
                locked_until=now() + INTERVAL '120 seconds',
                attempts=o.attempts+1,
                last_error=NULL
            FROM candidate
            WHERE o.event_id=candidate.event_id
            RETURNING o.event_id,
                      o.exchange_name,
                      o.routing_key,
                      o.payload::text AS payload_json
            """;

        List<ClaimedOutbox> rows = jdbc.query(
            sql,
            (rs, rowNum) -> new ClaimedOutbox(
                rs.getObject("event_id", UUID.class),
                rs.getString("exchange_name"),
                rs.getString("routing_key"),
                rs.getString("payload_json"),
                token),
            token);

        return rows.stream().findFirst();
    }

    public boolean markSent(ClaimedOutbox job) {
        int rows = jdbc.update("""
            UPDATE outbox_events
            SET state='SENT',
                sent_at=now(),
                claim_token=NULL,
                locked_until=NULL,
                last_error=NULL
            WHERE event_id=?
              AND claim_token=?
              AND state='IN_FLIGHT'
            """,
            job.eventId(), job.claimToken());

        return rows == 1;
    }

    public boolean scheduleRetry(
            ClaimedOutbox job, String reason) {

        // Cắt reason để tránh secrets/huge exception strings.
        String safeReason =
            reason == null ? "UNKNOWN" :
            reason.substring(0, Math.min(reason.length(), 150));

        int rows = jdbc.update("""
            UPDATE outbox_events
            SET state='RETRY',
                next_attempt_at=now() + INTERVAL '15 seconds',
                claim_token=NULL,
                locked_until=NULL,
                last_error=?
            WHERE event_id=?
              AND claim_token=?
              AND state='IN_FLIGHT'
            """,
            safeReason, job.eventId(), job.claimToken());

        return rows == 1;
    }
}
```

**Vì sao không dùng `@Transactional` giữ suốt `claimOne→send→markSent`?** Mỗi repository operation chạy một DB transaction ngắn. Network wait tới broker xảy ra **sau claim commit** và trước mark transaction; không giữ PostgreSQL row lock trong suốt thời gian đó.

**Vì sao `markSent` có thể trả false?** Claim token đã bị thay, lease hết hạn/worker khác claim, hoặc row state đã thay. Đừng dùng `UPDATE WHERE event_id=?` không kiểm token vì stale worker có thể ghi đè RETRY/SENT mới.

### 14.3. Publisher relay chỉ mark SENT sau **confirm ACK và không bị return**

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

@Service
public class SpringOutboxRelay {
    private final OutboxJdbcStore store;
    private final RabbitTemplate template;

    public SpringOutboxRelay(
            OutboxJdbcStore store,
            RabbitTemplate template) {
        this.store = store;
        this.template = template;
    }

    // Được gọi bởi scheduler/worker có bounded concurrency.
    public boolean publishOne() {
        Optional<ClaimedOutbox> claimed = store.claimOne();
        if (claimed.isEmpty()) {
            return false;
        }

        ClaimedOutbox job = claimed.get();

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(job.eventId().toString());
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            job.payloadJson().getBytes(StandardCharsets.UTF_8),
            properties);

        CorrelationData correlation =
            new CorrelationData(job.eventId().toString());

        try {
            // Template phải bật mandatory+publisher returns
            // và correlated publisher confirms.
            template.send(
                job.exchange(),
                job.routingKey(),
                message,
                correlation);

            // Chỉ quyết định khi đã nhận confirm cho event này.
            CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

            boolean routingFailed =
                correlation.getReturned() != null;

            if (confirm.isAck() && !routingFailed) {
                boolean updated = store.markSent(job);
                if (!updated) {
                    // Stale lease/another worker: state UNKNOWN.
                    // Không force-update không có claim token.
                    System.err.println(
                        "SENT mark skipped: stale claim for "
                        + job.eventId());
                }
            } else {
                // Return hoặc broker NACK là kết quả cần retry
                // hoặc sửa topology. KHÔNG mark SENT.
                String reason = routingFailed
                    ? "UNROUTABLE"
                    : "PUBLISHER_NACK";

                store.scheduleRetry(job, reason);
            }
            return true;

        } catch (Exception unknownPublishOrDatabaseResult) {
            // QUAN TRỌNG: Không mark SENT trên timeout,
            // channel shutdown, network failure hoặc lỗi DB.
            //
            // Giữ IN_FLIGHT: lease hết hạn sẽ được claim lại,
            // có thể publish duplicate cùng eventId.
            //
            // Production: log/alert, exponential backoff,
            // tránh retry storm, tách lỗi DB và lỗi AMQP.
            System.err.println(
                "Outbox publish outcome UNKNOWN: "
                + job.eventId() + " error="
                + unknownPublishOrDatabaseResult.getClass()
                                               .getSimpleName());
            return true;
        }
    }
}
```

### 14.4. Những đảm bảo và giới hạn của code

**Đảm bảo theo thiết kế:**

1. Chỉ worker có `claim_token` hiện hành mới mark `SENT/RETRY`.
2. `eventId` của logical event không đổi giữa attempts, kể cả sau restart.
3. `mandatory=true` và returned-message correlation được xét cùng publisher confirm.
4. `SENT` chỉ sau confirm ACK và không return.
5. Khi confirm/DB update UNKNOWN, row không bị đánh dấu SENT sớm; lease hết hạn cho phép recovery.
6. DB transaction không bị giữ khóa trong suốt thời gian chờ RabbitMQ.

**Những phần production cần bổ sung:**

- `store.scheduleRetry` đang dùng **15 giây cố định**: cần exponential backoff/jitter, attempts cap hoặc manual escalation, phân loại UNROUTABLE là lỗi topology chứ không retry nóng.
- `catch (Exception)` gộp transport errors và DB mark errors để minh họa “không mark sớm”; production phân biệt để alert chính xác.
- Nếu `markSent` DB commit thành công nhưng kết quả trả về UNKNOWN, relay khác sẽ thấy `SENT` và không gửi lại; nếu rollback thì có thể gửi lại. Idempotency vẫn bắt buộc.
- Nếu lease bị cướp trước confirm, worker cũ vẫn có thể publish nhưng không cập nhật được state; duplicate vẫn có thể xảy ra.
- Cấu hình publisher confirms/returns thực tế và Spring version phải được **integration test**; `CorrelationData.getReturned()` phải được populate trước future confirm completion theo API version đang dùng.
- Hệ thống cần kiểm tra routing contract: `no return` chỉ nói publish đã route ít nhất một queue, **không khẳng định đến mọi queue dự kiến**.
- Cấu hình `@Scheduled`, worker pool, graceful shutdown và lease extension phải giới hạn concurrency và không làm lộ secrets.
- Message expiration, queue overflow, dead-letter, quorum availability vẫn cần theo dõi riêng.

### 14.5. Tại sao relay dùng `template.send` với `Message` thay vì `convertAndSend` chuỗi JSON?

Nếu ứng dụng dùng Jackson-based converter, truyền một `String` chứa JSON vào `convertAndSend` có thể biến JSON thành **chuỗi JSON được quote/escape** lần thứ hai. Ví dụ dùng `Message` byte array và đặt content type rõ ràng giúp publish **chính payload JSON đã lưu trong outbox**.

Khi retry, không tự tái dựng payload từ entity order hiện tại: order có thể đã chuyển state lần nữa, khiến eventId cũ mang body mới.

## 15. Xử lý kết quả `CONFIRMED` / `RETURNED` / `UNKNOWN`

### 15.1. Ma trận quyết định

| Confirm | Return | Relay action | Lý do |
| --- | --- | --- | --- |
| ACK | Không | **Mark SENT**, nếu đúng topology contract | Broker accepted, routed theo mandatory semantics |
| ACK | Có | **Không SENT**, routing error/retry | Unroutable publish vẫn có thể ACK |
| NACK | Không/có | **Không SENT**, retry/alert | Broker không chấp nhận publish thành công |
| Timeout | Chưa rõ | **Không SENT**, keep lease → retry | Outcome UNKNOWN, có thể đã publish |
| Channel shutdown | Chưa rõ | **Không SENT**, recover channel → retry | Outstanding unconfirmed |
| ACK, DB mark SENT lỗi | Không | **Retry mark theo claim token** hoặc lease expiry | Broker đã nhận; có thể gửi duplicate |
| ACK, stale claim | Không | Không overwrite token mới | Worker khác có thể đang xử lý |
| Broker confirm ACK nhưng Billing consumer lỗi | Không | Outbox vẫn `SENT` | Xử lý consumer/DLQ riêng |
| Basic.return(NO_ROUTE) vì binding thiếu | Có | Không mark SENT, alert topology | Publisher phải sửa routing/contract |

### 15.2. Khi nào được mark RETRY thay vì để IN_FLIGHT?

Khi đã biết rõ kết quả **không đáp ứng publish contract** (NACK, unroutable) và worker vẫn sở hữu claim token, cập nhật `RETRY` với thời điểm thử lại hợp lý.

Khi không biết broker đã nhận hay chưa (timeout, connection reset), việc mark `RETRY` cũng có thể chấp nhận được theo at-least-once semantics **nếu cố ý chờ backoff và giữ event ID**, nhưng không được coi là “chưa gửi”. Để đơn giản và giảm nguy cơ vô tình retry quá nhanh, ví dụ để `IN_FLIGHT` đến khi lease hết hạn.

### 15.3. “UNKNOWN” là trạng thái cần được quan sát

Đừng chuyển timeout thành `NACK` trong logs:

```text
publish_attempt_result:
  CONFIRMED_ROUTED
  RETURNED_UNROUTABLE
  CONFIRM_NACK
  CONFIRM_TIMEOUT_UNKNOWN
  CHANNEL_CLOSED_UNKNOWN
  DB_MARK_SENT_UNKNOWN
  STALE_CLAIM
```

Có nhãn riêng giúp SRE hiểu duplicate risk và kiểm tra broker/DB trước khi tăng retry concurrency.

## 16. Batch publish confirms: tăng throughput nhưng tăng yêu cầu correlation

### 16.1. Ba chiến lược

| Cách | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| **Synchronous confirm từng message** | Dễ hiểu, one-in-flight | RTT overhead, throughput thấp |
| **Batch synchronous confirms** | Giảm waiting per message | Timeout khiến cả nhóm có UNKNOWN; phải quản lý correlation |
| **Asynchronous confirms + outstanding map** | Throughput cao, pipeline nhiều messages | Cần map seqNo/eventId/return, multiple ACK/NACK, channel recovery |

### 16.2. Outbox outstanding map

```text
channelGeneration=G12
publishSeqNo=301 ↔ outbox E-301, token T-301
publishSeqNo=302 ↔ outbox E-302, token T-302
publishSeqNo=303 ↔ outbox E-303, token T-303

Broker ACK(seq=302,multiple=true)
  → E-301, E-302 được confirmed
  → mỗi event cần riêng return outcome
  → mới đủ điều kiện mark SENT.

Broker NACK(seq=303,multiple=false)
  → E-303 cần retry, không mark SENT.
```

Không coi `multiple=true` là xác nhận **tất cả rows trong DB**. Nó chỉ áp dụng các sequence numbers outstanding **trên channel đó**.

### 16.3. Outbox batch cũng phải giữ transaction scope nhỏ

Không nên:

1. Claim 10.000 rows rồi giữ chúng locked.
2. Publish và chờ confirms 60 giây.
3. Mới commit DB claim.

Nên:

- Claim micro-batch với transaction ngắn và lease.
- Giới hạn **inflight count và bytes**.
- Có tương quan ack/return per event.
- Flush mark SENT với batch DB updates có **WHERE claim_token** cho từng row.
- Khi channel đóng, mọi outstanding chưa có kết quả cuối được xem UNKNOWN, không tự mark SENT.
- Có scheduler/worker pool bounded và recovery logic để không gửi tràn khi broker flow control.

### 16.4. Đo theo throughput chứ không hi sinh correctness

Một benchmark cho relay nên thử:

```text
Scenario A:
  1 channel, synchronous confirm 1 message
Scenario B:
  1 channel, batch 100 messages
Scenario C:
  1 channel, async confirms, max 500 outstanding
Scenario D:
  4 channels, mỗi channel async max 200 outstanding

Giữ giống:
  payload size, exchange/bindings, durable queue type,
  publisher confirms + mandatory returns,
  DB/schema, worker CPU/network limits.
```

Nếu C/D nhanh hơn nhưng code đánh dấu SENT khi confirm ACK của message **khác** hoặc bỏ qua returned messages, benchmark không có ý nghĩa vì đã hy sinh delivery correctness.


## 17. Đối tác bắt buộc của outbox: consumer idempotent inbox

Transactional outbox có thể bảo đảm **không mất ý định phát event**, nhưng sau confirm timeout hoặc crash sau confirm trước mark SENT, relay có thể publish cùng event nhiều lần.

Để hệ thống đạt **business consistency**, Billing consumer phải xử lý những physical copies cùng logical ID **không tạo lại business effect**.

### 17.1. Dedupe table phía Billing

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    amount NUMERIC(19,2) NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Tại sao khóa có `consumer_name`?

- Billing và Loyalty đều có thể nhận cùng `OrderPaid`.
- Một consumer đã xử lý không có nghĩa consumer khác đã xong.
- Dedupe phải scoped theo **business effect**, không dùng một global flag chặn mọi subscriber.

### 17.2. Atomic guard với business effect

```text
Receive OrderPaid(eventId=E-500)

BEGIN DB transaction

  INSERT INTO processed_events
  (consumer_name, event_id, payload_hash)
  VALUES ('billing.invoice.v1', E-500, H)
  ON CONFLICT DO NOTHING

  Nếu inserted = 0:
    đọc marker đã lưu, kiểm tra payloadHash/business fields
    nếu khớp: COMMIT no-op → ACK delivery duplicate
    nếu khác: CONTRACT ERROR → rollback / alert / DLQ

  Nếu inserted = 1:
    tạo invoice (có UNIQUE(order_id))
    cập nhật business state
    COMMIT

Sau COMMIT:
  basicAck(deliveryTag,false)
```

**Không ACK trước COMMIT.** Nếu callback ACK sớm rồi DB rollback, event bị mất ở tầng business. Ngược lại, nếu DB commit nhưng ACK không tới broker, message có thể redeliver: duplicate guard no-op rồi ACK bản mới.

### 17.3. Hai lần publish vật lý có thể đều có `redelivered=false`

```text
Relay publish E-500 attempt #1:
  broker accepted
  confirm lost → relay timeout

Relay publish E-500 attempt #2:
  broker accepted
  confirm received → mark SENT

Billing receives:
  physical copy A (redelivered=false)
  physical copy B (redelivered=false)
```

Cả hai copies **đều có thể là lần deliver đầu tiên của physical message đó**. Vì vậy đừng chỉ dedupe khi cờ `redelivered` là true; mọi delivery đều đi qua **eventId/business identity guard**.

### 17.4. Thế nào là “exactly once business effect”?

Một mục tiêu có thể kiểm thử:

```text
One logical OrderPaid event E-500
  physical publishes >= 1
  physical deliveries >= 1
  consumer handler invocations >= 1

But:
  invoices(orderId=O-1001) = 1 row
  billing processed_events(E-500) = 1 row
  payments captured for same operation = 1 (nếu có key/guard)
```

Đây là **effectively-once trong phạm vi business effect đã thiết kế**, không phải exactly-once RabbitMQ transport. Nếu Billing gọi thêm payment API/email ngoài DB transaction, cũng phải có **idempotency key/saga/reconciliation** riêng.

### 17.5. DLQ replay vẫn phải giữ event ID

Khi worker hoặc operator đưa event từ DLQ về main queue:

- Giữ `eventId` gốc, `orderId`, `aggregateVersion` và immutable business payload.
- Ghi `replayAttemptId`/`replayedBy`/`replayedAt` riêng để audit.
- Không reset dedupe history chỉ để “message chạy lại”.
- Nếu nghiệp vụ cần **reprocess có chủ đích** một event đã xử lý, tạo command/version hợp đồng riêng, không phá guard của event cũ.

## 18. Thứ tự publish và outbox không phải luôn như DB commit order

### 18.1. Hai rows cùng aggregate có thể bị relay gửi ngược

```text
Outbox O-1001:
  E-7 (version 7) created/committed before E-8 (version 8)

Relay A claims E-7, broker chậm 5s.
Relay B claims E-8, broker nhanh 20ms.

RabbitMQ enqueue E-8 trước E-7.
Billing nhận version 8 trước version 7.
```

`ORDER BY created_at` trong query claim **không tự đảm bảo publish/confirm order khi nhiều workers**. Timestamp cũng không phải full causal order cho nhiều transactions/aggregates.

### 18.2. Quy tắc giữ per-aggregate ordering

Nếu cần thứ tự version cho cùng `orderId`:

1. Producer tạo `aggregateVersion` tăng dần **trong DB transaction**.
2. Mỗi aggregate chỉ đi qua một publish lane/partition tại thời điểm gửi, hoặc relay chỉ claim version kế tiếp khi version trước đã được xác nhận SENT.
3. Có **idempotent consumer** và `lastAppliedVersion` guard.
4. Khi v8 đến trước v7, có durable pending inbox/repair thay vì ACK như đã áp dụng.
5. Khi đổi số shards, có drain/watermark/migration protocol để không chia cùng aggregate sang hai lanes.

**Lưu ý:** `SENT` của v7 mới nói broker nhận event, không chứng minh Billing đã commit v7. Nếu cần strict processing order, subscriber phải serialize hoặc dùng version guard; producer-side order một mình không đủ.

### 18.3. Không dùng tăng `prefetch` để sửa thứ tự

Prefetch lớn cho phép nhiều deliveries Unacked. Khi consumer xử lý async hoặc có nhiều replicas, version 8 có thể hoàn thành trước version 7. Không có tham số RabbitMQ duy nhất nào thay cho **business version check**.

## 19. Quorum queue, persistence và giới hạn của confirm

### 19.1. Kết hợp đúng cơ chế cho event quan trọng

```text
Order DB:
  business state + outbox committed.

Relay:
  publisher confirms enabled.
  mandatory returns checked.
  stable event ID, persistent message.

RabbitMQ:
  durable exchange and target queue.
  quorum queue khi cần replicated storage và chịu majority.
  topology policy/retention được kiểm soát.

Billing:
  manual ACK / Spring AUTO sau DB COMMIT.
  idempotent inbox.
  retry/backoff, DLX/DLQ và monitoring.
```

### 19.2. Quorum queue không loại bỏ duplicate publish

Quorum queue replication cho broker durability và availability khi còn majority. Nhưng nếu publisher confirm ACK **bị thất lạc sau broker accept**, relay vẫn ở trạng thái UNKNOWN và có thể publish lại.

Tương tự, nếu consumer ACK sau business commit bị thất lạc, quorum queue vẫn có thể redeliver. **Outbox/inbox và idempotency vẫn cần cả hai đầu**.

### 19.3. TTL, overflow và DLX có thể phá giả định “SENT là sẽ xử lý”

Một message đã được confirmed/routed có thể:

- Expire do TTL trước khi consumer kịp xử lý.
- Bị dead-letter vì reject/nack hoặc delivery-limit.
- Bị ảnh hưởng bởi queue max-length/overflow policy.
- Bị tiêu thụ và ACK sai khi business chưa commit.
- Ở DLQ lâu hơn retention rồi bị purge.
- Không tới đúng consumer nghiệp vụ vì binding/topology contract thay đổi.

SENT là **một cột trong workflow publish**, không phải kết quả xử lý business. Cần consumer-level outcome, DLQ alerts và reconciliation.

### 19.4. RabbitMQ flow control khiến xác nhận đến chậm

Broker memory/disk alarms, network congestion, storage saturation, quorum leader/majority problems có thể làm publish/confirm latency tăng. Với outbox relay:

- Giới hạn inflight bytes/messages và không để heap/DB pool bị tràn.
- Tăng confirm timeout **dựa trên số liệu thực**, không tự gắn 1 giây cho mọi broker.
- Có retry budget/backoff để tránh hàng nghìn workers resend cùng lúc.
- Quan sát publish UNKNOWN spike và latency; đừng mark SENT chỉ vì “broker chắc đang chậm”.

## 20. Lab: kiểm chứng duplicate publish sau confirm nhưng trước mark SENT

### 20.1. Mục tiêu lab

Học viên cần tạo tình huống:

1. Business transaction ghi Order PAID + outbox E-500.
2. Relay publish E-500 và nhận publisher confirm ACK.
3. **Cố ý crash relay trước khi UPDATE outbox.state='SENT'**.
4. Sau restart, lease hết hạn và relay publish lại **cùng E-500**.
5. Billing nhận hai physical copies, nhưng chỉ có **một invoice** sau khi xử lý idempotent.

**Không chạy fault injection trên cluster production.** Cần môi trường broker/vhost, DB và queue riêng, có thời hạn kiểm thử và cleanup.

### 20.2. Chuẩn bị

- PostgreSQL lab với schema `orders/outbox_events` mục 8 và `processed_events/invoices` mục 17 (ở database Billing riêng nếu mô phỏng microservices).
- RabbitMQ lab, exchange `orders.events` kiểu direct/topic bền và queue `billing.orders.q` bền với binding `orders.paid`.
- Publisher confirms và publisher returns bật, mandatory=true.
- Một relay worker với `claim lease`; trong lab có thể giảm lease để khỏi chờ quá lâu, nhưng không thay production defaults.
- Billing consumer có DB unique constraints và ACK sau commit.

### 20.3. Lệnh provision broker (ví dụ cấp quyền admin lab)

```bash
rabbitmqadmin declare exchange \
  name=orders.events type=direct durable=true

rabbitmqadmin declare queue \
  name=billing.orders.q durable=true

rabbitmqadmin declare binding \
  source=orders.events \
  destination_type=queue \
  destination=billing.orders.q \
  routing_key=orders.paid
```

**Cú pháp `rabbitmqadmin` thay đổi giữa các phiên bản**, đặc biệt v1/v2. Ví dụ mô tả topology, không cam kết chạy nguyên văn trên mọi broker. Có thể provision qua IaC hoặc AMQP admin client; không cho runtime consumer quyền `configure` nếu không cần.

### 20.4. Inject crash đúng vị trí

Với **test build only**, sau khi confirm ACK và kiểm tra no-return nhưng trước `markSent(job)`:

```java
if (testCrashAfterConfirmBeforeMarkSent) {
    // TEST-ONLY: giả lập relay chết sau broker accepted.
    Runtime.getRuntime().halt(77);
}
boolean updated = store.markSent(job);
```

Khi khởi động lại:

```text
DB outbox E-500:
  state=IN_FLIGHT (lease cũ)
  sent_at=NULL

Wait for lease expiry:
  worker mới claim E-500 với claimToken khác

Relay:
  publish E-500 với messageId/eventId giữ nguyên
  confirm ACK + no-return
  mark SENT

Billing:
  physical copies có thể là 2
  applied business effect = 1
  duplicate detected = 1
```

**Không nhất thiết hai copies cùng đến trong một thứ tự định sẵn**. Nếu consumer nhận copy đầu và ACK sớm, copy thứ hai vẫn được dedupe. Một số điều kiện broker/network khác có thể ảnh hưởng thời điểm delivery.

### 20.5. Truy vấn kiểm chứng

```sql
-- Order DB
SELECT event_id, state, attempts, claim_token,
       sent_at, last_error
FROM outbox_events
WHERE event_id=:eventId;

-- Billing DB
SELECT consumer_name, event_id, processed_at
FROM processed_events
WHERE event_id=:eventId;

SELECT order_id, COUNT(*) AS invoice_count
FROM invoices
WHERE order_id=:orderId
GROUP BY order_id;
```

**Tiêu chí đạt:**

- Outbox cuối cùng `SENT` sau successful publish.
- `attempts >= 2` khi đã cố ý crash/reclaim (nếu không có race/dedupe ở relay bên ngoài).
- Processed event của Billing đúng một marker.
- Invoice count cho order đúng một.
- Không có event bị ACK trước transaction commit ở Billing.

## 21. Các phép thử lỗi khác bắt buộc

| Case | Cách tạo lỗi trong staging | Cần quan sát |
| --- | --- | --- |
| **A. Crash trước business commit** | Kill Order API trước COMMIT | Không tồn tại outbox orphan |
| **B. Crash sau business commit trước relay claim** | Stop relay | Outbox NEW vẫn còn, recover sau restart |
| **C. Crash sau claim trước publish** | Kill relay trước basic.publish | Lease expiry và resend, không mất |
| **D. Confirm timeout UNKNOWN** | Cắt network publisher sau broker nhận | Outbox không mark sớm, eventual resend |
| **E. Return NO_ROUTE + confirm ACK** | Xóa/không tạo matching binding | Không mark SENT, routing error |
| **F. Confirm NACK** | Simulate publisher NACK qua test double hoặc broker failure test | Không mark SENT |
| **G. Crash sau confirm trước mark** | Test-only kill | Event gửi trùng, consumer dedupe |
| **H. DB UPDATE SENT rollback** | Inject DB failure sau confirm | Outbox recover; có thể duplicate |
| **I. Claim lease overlap** | Pause A, cho B reclaim và publish | Fencing không overwrite, downstream dedupe |
| **J. Confirm callback multiple=true** | Batch publish rồi nhận batched ACK | Mỗi outstanding seq map đúng outbox ID |
| **K. Channel close với outstanding** | Force close trong batch | Outstanding UNKNOWN, không mark SENT |
| **L. Billing crash sau commit trước ACK** | Kill consumer test process | Redelivery, invoice vẫn một |
| **M. Publisher returns với alternate exchange** | Route vào AE/audit queue, mất Billing binding | Không nhầm “routed somewhere” với đúng business target |
| **N. RabbitMQ quorum failover** | Kill leader trong lab có majority | Recovery, confirms, duplicate guard |
| **O. Persistent queue/TTL** | Message expire trước consumer xử lý | Outbox SENT nhưng business pending cần alert |
| **P. Consumer schema invalid** | Body sai | DLQ đúng, không silent ACK |
| **Q. Outbox retention và DLQ replay** | Replay event sau nhiều tuần | Stable ID và dedupe vẫn đúng |
| **R. Một OrderPaid được gửi đến nhiều queues** | Binding audit + Billing | Confirm không là bằng chứng mỗi subscriber hoàn tất |
| **S. Out-of-order aggregates** | Hai relay claim v7/v8 | Version guard bảo vệ Billing |
| **T. Permission denied** | Publisher thiếu write quyền exchange | Không mark SENT, alert permission |

### 21.1. Mỗi phép thử phải có deadline và cleanup

Đừng xây test “chờ đến khi message xuất hiện” không giới hạn. Dùng:

```text
max duration: 30s / case
max publish attempts: 5 / case
max messages: 100 / case
resource cleanup: queue/exchange/vhost test, DB test rows
after-test assertions: outbox/inbox/domain state
```

Giới hạn là **ví dụ an toàn**, không phải các tham số RabbitMQ cố định.

### 21.2. Không dùng số ACKs làm kết quả chính

Nếu publisher nhận hai ACK confirms và Billing nhận hai deliveries cho cùng event nhưng DB có một invoice, **đó có thể là kết quả đúng** của at-least-once + idempotency.

Ngược lại, nếu `outbox.state='SENT'` mà không có Binding Billing trong lab, hoặc Invoice count=0 khi người nhận đã ACK, bài kiểm thử phải đánh dấu **FAILED**, dù broker metrics đẹp.

## 22. Metrics phải đo hai luồng: publish relay và business consumption

### 22.1. Gợi ý chỉ số cho outbox relay

| Metric gợi ý | Ý nghĩa | Điều cần báo động |
| --- | --- | --- |
| `outbox_new_count` | Outbox chưa được claim | Tăng liên tục |
| `outbox_retry_count` | Rows chờ backoff | Tăng do broker/routing lỗi |
| `outbox_inflight_count` | Rows đang được claim | Stuck claims, capacity thiếu |
| `outbox_expired_lease_count` | Claim quá hạn | Worker chết/confirm timeout |
| `outbox_oldest_pending_age_seconds` | Tuổi event chưa SENT lâu nhất | Vượt SLA phát event |
| `outbox_sent_total` | Rows mark SENT thành công | Throughput publish thực |
| `outbox_publish_attempts_total` | Số publish attempts | Attempts/event tăng |
| `outbox_confirm_ack_total` | Broker ACK publish | Không nhầm với routing success |
| `outbox_confirm_nack_total` | Broker NACK publish | Lỗi publish cần điều tra |
| `outbox_confirm_timeout_unknown_total` | Timeout không biết outcome | Duplicate risk và latency |
| `outbox_returned_no_route_total` | Message bị basic.return | Sai binding/routing |
| `outbox_mark_sent_fail_total` | DB mark SENT lỗi hoặc false | Fencing/DB outages |
| `outbox_stale_claim_total` | Claim token không còn hợp lệ | Lease mismatch/slow relay |
| `outbox_publish_latency_p99` | Publish đến confirm | Broker/disk/quorum pressure |
| `outbox_db_claim_latency_p99` | Độ trễ claim statement | DB locks/index issues |
| `outbox_db_mark_latency_p99` | Độ trễ update SENT | DB overload |
| `outbox_inflight_bytes` | Dung lượng đang publish | Backpressure, memory |
| `outbox_retry_amplification` | Attempts / unique events | Duplicate/network issues |

Các tên này là **gợi ý instrumentation ứng dụng**, không phải metrics có sẵn nguyên dạng từ RabbitMQ exporter.

### 22.2. Chỉ số phía RabbitMQ và Billing

- RabbitMQ: publish/confirm rates, returned/unroutable, queue Ready/Unacked, consumer count, consumer capacity, DLQ size, quorum health, memory/disk alarms.
- Billing: `invoice_applied_total`, `business_duplicate_event_total`, `event_contract_conflict_total`, `business_commit_latency_p99`, `billing_oldest_unprocessed_event_age`.
- End-to-end: thời gian từ `outbox.created_at` đến Billing invoice commit.
- Audit: số logical `OrderPaid` đối soát với invoices/business results.

**Không đánh giá toàn hệ thống chỉ bằng outbox SENT rate.** Một relay có thể rất nhanh nhưng Billing đã dừng tiêu thụ, hoặc DLQ đang tăng vì schema không tương thích.

### 22.3. Structured logs không để eventId thành Prometheus label

```text
eventId=7de4abf0-b26a-4f18-9ad3-c1e497318970
aggregateRefHash=sha256:...
outboxState=IN_FLIGHT
claimTokenHash=...
publishAttempt=3
exchange=orders.events
routingKey=orders.paid
confirmResult=ACK
returned=false
dbMarkResult=SENT
publishLatencyMs=42
outcome=CONFIRMED_ROUTED_AND_MARKED
```

Event ID hữu ích trong **logs/traces**, nhưng đừng đặt mỗi event ID như một Prometheus metric label, vì tạo cardinality lớn và chi phí lưu trữ/alert. Không log full payload chứa thông tin cá nhân/secret.

### 22.4. Chẩn đoán chiều ngược từ invoice thiếu

```text
Order DB paid state?
  ↓ yes
Outbox row exists for that transition?
  ↓ yes
Outbox SENT or stuck NEW/IN_FLIGHT/RETRY?
  ↓ SENT
Publisher confirm/routing evidence?
  ↓ yes
Billing queue/DLQ/consumer healthy?
  ↓ yes
Billing inbox/eventId and business invoice state?
  ↓ missing
Investigate consumer ACK, schema, TTL/DLX, business errors.
```

Nếu outbox row **không tồn tại** dù order PAID từ transition đó, lỗi nằm ở DB transaction/command path, không phải vấn đề tăng publisher confirm timeout.

## 23. Runbook xử lý sự cố theo trạng thái outbox

### 23.1. `NEW` tăng liên tục

Kiểm tra:

1. Relay worker đang chạy không?
2. `next_attempt_at` và query claim có đúng index/filter?
3. PostgreSQL connection pool cạn, query có lock contention không?
4. Circuit breaker có đang ngừng publish do broker outage?
5. Broker username/vhost/exchange permission?
6. Outbox row size/serialization/invalid payload?

**Không sửa bằng cách mark thủ công `SENT`** khi chưa có bằng chứng broker accepted.

### 23.2. `IN_FLIGHT` quá hạn nhiều

Có thể:

- Relay process crash/hung.
- Confirm timeout quá ngắn.
- Broker connection blocked/flow control.
- Lease quá ngắn so với publish delay.
- Worker mark SENT lỗi DB.
- Số worker quá lớn và DB queue scan kém hiệu quả.

Hành động:

- Đối chiếu `locked_until`, `attempts`, last_error và logs theo eventId.
- Không force-unlock tất cả rows cùng lúc khi broker mới phục hồi — dễ tạo publish storm.
- Retry có backoff/jitter và giới hạn concurrency.
- Giữ eventId ổn định, quan sát duplicate rate ở consumer.
- Nếu lease gia hạn, chỉ worker sở hữu `claim_token` hiện hành mới được extend.

### 23.3. Confirm ACK cao nhưng outbox SENT thấp

Có thể:

- `basic.return` do routing sai.
- DB mark SENT chậm/rollback.
- Claim tokens bị thay do lease expiry.
- Listener đọc confirm ACK nhưng mapping seqNo/eventId sai.
- Spring publisher confirms/returns chưa cấu hình như dự kiến.
- Callback thread bị block làm update chậm.

Cần đối soát **confirm + return + DB update**, không chỉ broker counters.

### 23.4. Outbox SENT nhưng Billing không tạo invoice

Không tự resend outbox row đã SENT trước khi xác minh:

- Binding target queue có tồn tại lúc publish không?
- Có alternate exchange/audit queue nhận thay không?
- Message bị TTL/overflow/dead-letter và nằm ở DLQ?
- Billing consumer ACK sớm trước DB commit?
- Consumer business guard nhận eventId là duplicate vì state khác?
- Billing đang nghẽn, event vẫn Ready/Unacked?
- Outbox timestamp và queue metrics có phù hợp không?

Khi quyết định **replay có chủ đích**, dùng eventId cũ, publish metadata riêng, xác minh idempotency, rate limit và audit.

### 23.5. Publisher retries làm duplicate tăng đột biến

1. So broker confirm timeout latency với actual p99.
2. Kiểm tra disk/memory alarms, quorum majority và network stability.
3. Kiểm tra DB mark SENT transaction timeout/error.
4. Kiểm tra lease duration vs confirm latency.
5. Giới hạn số relay/channel và inflight messages.
6. Xem consumer duplicate ratio; **duplicate có xử lý đúng không?**
7. Không “sửa” bằng cách tắt publisher confirms hoặc mark SENT trước khi confirm.

## 24. Những anti-pattern phải tránh

| Anti-pattern | Hậu quả | Cách thay |
| --- | --- | --- |
| Ghi order DB rồi publish, không outbox | Crash làm mất event | Một transaction business + outbox intent |
| Publish rồi commit order DB | Consumer nhận event mồ côi | DB transaction tạo intent trước relay |
| Mark SENT ngay sau `basicPublish` | Broker có thể chưa nhận | Chờ publisher confirm |
| Mark SENT khi confirm ACK dù `basic.return` | Event không có queue đích | Correlate return + confirm |
| Coi confirm ACK đồng nghĩa Billing đã commit | Mất tầm nhìn business workflow | Consumer outcome/reconciliation |
| Coi confirm timeout là NACK chắc chắn | Gửi trùng bị giải thích sai | Outcome UNKNOWN |
| Sinh UUID mới khi resend | Dedupe downstream vô hiệu | Stable eventId/outbox_id |
| Chỉ dedupe nếu `redelivered=true` | Hai physical copies đều có thể false | Dedupe mọi delivery theo ID |
| Giữ `SELECT FOR UPDATE` trong lúc chờ broker | DB locks lâu | Claim transaction ngắn + lease |
| Không dùng claim token | Worker cũ ghi đè state mới | WHERE claim_token + state |
| Coi token là cơ chế ngăn hai publish | Dup vẫn xảy ra nếu lease overlap | Idempotent consumer |
| Tăng relay concurrency vô hạn | Broker/DB quá tải, reorder | Bounded workers/inflight |
| Không kiểm `multiple=true` confirms | Mark sai rows hoặc bỏ sót | Map seqNo và xử lý range |
| Chia sẻ channel cho threads publish concurrent | Frame interleaving, correlation sai | Một channel owner mỗi worker |
| `mandatory=false` và không monitor routing | Silent unroutable | Mandatory returns/topology contract |
| Có audit queue nên không có return | Nhầm routed-anywhere với routed-to-Billing | Validate intended bindings |
| Lưu row SENT rồi xóa ngay | Không có audit/reconcile/replay data | Retention theo SLO/DR |
| Dùng status SENT là business completion | Không biết consumer fail | Saga/inbox business state |
| Bỏ qua DLQ/TTL/overflow | Confirmed message vẫn không hoàn tất | DLQ/retention monitoring |
| Consumer ACK trước DB commit | Mất business effect | Commit rồi ACK |
| Redis dedupe key TTL quá ngắn | Replay sau TTL tạo effect trùng | Durable business uniqueness |
| Hash payload làm event ID duy nhất | Hai logical events giống body bị gộp | Stable logical ID độc lập |
| Đổi số shard không drain | Version n+1 có thể publish trước n | Ordered partition/guard |
| Retry NO_ROUTE vô hạn mỗi 1ms | Topology lỗi làm burn CPU | Backoff/alert/repair |
| Tăng confirm timeout vô hạn | Recovery chậm, hung worker | Capacity/flow control analysis |


## 25. Bài tập tình huống và đáp án

**Câu 1.** Vì sao không thể dùng “ghi DB xong rồi publish RabbitMQ ngay” thay transactional outbox?

**Đáp án:** Có cửa sổ crash sau DB commit nhưng trước publish. Business state đã bền nhưng event chưa có ở broker; outbox ghi ý định publish trong **cùng DB transaction** để relay có thể phục hồi.

**Câu 2.** Order API rollback DB nhưng broker đã publisher confirm ACK event `OrderPaid`. Điều gì sai?

**Đáp án:** Producer đã publish trước DB commit hoặc có dual write không atomic. Consumer có thể xử lý event mồ côi. Chỉ relay một outbox row **đã commit**.

**Câu 3.** `basicPublish(...)` return thành công có đủ để mark outbox SENT chưa?

**Đáp án:** Chưa. Đó không phải publisher confirm ACK. Phải theo dõi confirm và routing contract.

**Câu 4.** Publisher confirm ACK có chứng minh Billing đã tạo invoice không?

**Đáp án:** Không. Confirm nói broker nhận trách nhiệm publish; Billing có lifecycle delivery, DB commit và consumer ACK riêng.

**Câu 5.** Broker gửi `basic.return(NO_ROUTE)` trước confirm ACK. Relay nên mark SENT không?

**Đáp án:** Không. Dù confirm ACK, publish không có queue đích theo mandatory semantics. Phải sửa routing/alert và retry theo policy.

**Câu 6.** Vì sao `mandatory=true` không thể chứng minh mọi queue được yêu cầu đều nhận event?

**Đáp án:** Nó chỉ phát hiện không có queue route ở mức bắt buộc; nếu exchange route tới một audit queue nhưng mất Billing binding, publisher có thể không nhận return. Cần topology contract và consumer metrics.

**Câu 7.** Broker chấp nhận E-500, gửi confirm ACK nhưng frame ACK thất lạc. Relay thấy gì?

**Đáp án:** `UNKNOWN` do timeout/connection loss. Không mark SENT; retry với **cùng eventId**, chấp nhận có thể tạo physical copy thứ hai.

**Câu 8.** Relay đã nhận confirm ACK nhưng crash trước khi UPDATE outbox SENT. Restart nên làm gì?

**Đáp án:** Row vẫn có thể IN_FLIGHT, chờ lease hết hạn rồi publish lại E-500. Không loại bỏ row vì chưa ghi được bằng chứng bền trong DB. Consumer phải idempotent.

**Câu 9.** Vì sao mark SENT trước broker confirm gây mất event?

**Đáp án:** Nếu broker chưa nhận rồi connection chết, relay sau restart bỏ qua row đã SENT nên event không bao giờ được gửi.

**Câu 10.** Outbox `event_id` nên thay đổi thế nào khi retry publish attempt thứ ba?

**Đáp án:** **Không đổi.** Chỉ tăng `attempts` hoặc sinh `publishAttemptId` riêng để ghi log. Same logical event phải có stable ID cho consumer dedupe.

**Câu 11.** Hai physical copies của E-500 đều có `redelivered=false` có hợp lý không?

**Đáp án:** Có. Mỗi physical copy là lần delivery đầu của copy đó. `redelivered` không phải dedupe key nghiệp vụ.

**Câu 12.** `getNextPublishSeqNo()` có phải event ID bền vững không?

**Đáp án:** Không. Sequence number chỉ tồn tại trong publisher confirm channel scope. Cần map seqNo+channelGeneration tới outbox ID.

**Câu 13.** Nhận confirm `basic.ack(tag=105,multiple=true)` có nghĩa gì?

**Đáp án:** Xác nhận tất cả outstanding publish sequences **đến 105 trên cùng channel**, không chỉ publish 105. Return outcome từng message vẫn cần được xét trước mark SENT.

**Câu 14.** Hai relay instances cùng SELECT row NEW rồi publish; cần kỹ thuật gì để chia việc?

**Đáp án:** Claim atomically với `FOR UPDATE SKIP LOCKED` và cập nhật `IN_FLIGHT` bằng transaction ngắn, hoặc cơ chế lock/lease tương đương. Không chỉ `SELECT LIMIT 1`.

**Câu 15.** Tại sao không nên giữ `SELECT FOR UPDATE` trong suốt lúc chờ 10 giây broker confirm?

**Đáp án:** Giữ DB row locks/network wait lâu, tăng contention/deadlock và giảm throughput. Claim rồi commit, publish outside DB transaction, mark SENT trong transaction mới.

**Câu 16.** Relay A sở hữu claim token A, lease hết hạn; B chiếm row với token B. A nhận confirm muộn và cố mark SENT. Điều gì phải xảy ra?

**Đáp án:** `UPDATE ... WHERE claim_token=A AND state='IN_FLIGHT'` phải ảnh hưởng **0 rows**. A không được ghi đè row của B; physical publish của A có thể vẫn đã xảy ra.

**Câu 17.** Claim token/fencing có ngăn tuyệt đối hai physical publishes không?

**Đáp án:** Không. Nó bảo vệ **database state transition**. Nếu A publish trước/đang lúc B reclaim, cả hai có thể publish. Consumer idempotency vẫn bắt buộc.

**Câu 18.** Spring `CorrelationData.getFuture()` nhận confirm ACK và `getReturned()!=null`. Nên làm gì?

**Đáp án:** Không mark SENT. Đây là publish unroutable; ghi trạng thái routing error/RETRY với backoff và cảnh báo topology.

**Câu 19.** Spring relay `markSent` trả false dù confirm ACK. Có được update bằng `WHERE event_id=?` bỏ claim token không?

**Đáp án:** Không. Có thể stale claim. Phải đọc state, kiểm tra token, ghi telemetry và để recovery policy xử lý.

**Câu 20.** Publish E-500 được confirm và mark SENT, nhưng Billing queue có message ở DLQ. Outbox có được coi workflow hoàn tất không?

**Đáp án:** Không. SENT chỉ hoàn tất **đường publish**. Business effect của Billing còn phải xử lý/reconcile riêng.

**Câu 21.** Quorum queue có loại bỏ nhu cầu outbox/inbox không?

**Đáp án:** Không. Quorum tăng độ bền queue, nhưng không thực hiện transaction atomically với Order DB, cũng không ngăn publisher resend hoặc consumer redelivery.

**Câu 22.** Outbox E-7 version 7 được relay A claim trước, E-8 version 8 được relay B publish/confirm trước. Có vi phạm tính đúng không?

**Đáp án:** Có thể nếu contract yêu cầu per-order publish/process ordering. Outbox claim song song không bảo đảm thứ tự; cần lane per key và/hoặc business version guard.

**Câu 23.** Nếu consumer đã commit invoice nhưng ACK thất lạc, giải pháp là gì?

**Đáp án:** Consumer nhận lại E-500, kiểm tra processed-event key/biz uniqueness trong transaction; no-op duplicate hợp lệ, ACK delivery mới. Không tạo invoice hai lần.

**Câu 24.** `outbox.attempts=3` có nghĩa Billing đã nhận ba lần không?

**Đáp án:** Không. Đây là số lần relay cố publish; một attempt có thể không tới broker, một attempt có thể tạo one physical copy, hoặc timeout UNKNOWN dẫn đến gửi trùng.

**Câu 25.** Confirm timeout spike trên broker trong lúc disk alarm; nên mark SENT tất cả pending để giảm backlog không?

**Đáp án:** Không. Phải điều tra broker alarm, giảm in-flight/rate, điều chỉnh timeout/lease theo số liệu và retry với stable event ID; mark sớm phá at-least-once.

**Câu 26.** Một message đã confirmed tới queue durable có thể không được Billing xử lý không?

**Đáp án:** Có. Consumer có thể chết, backlog kéo dài, TTL/overflow/DLX/queue policy ảnh hưởng. Confirm không đồng nghĩa business completion.

**Câu 27.** Tại sao producer nên ghi outbox payload snapshot thay vì relay đọc current order state để build message mỗi retry?

**Đáp án:** Order có thể thay đổi sau transaction đầu. Dựng lại body mới với eventId cũ gây semantic inconsistency, làm consumer không phân biệt duplicate đúng.

**Câu 28.** Khi publisher confirm ACK tới nhưng DB UPDATE SENT bị timeout không biết commit hay chưa, relay nên làm gì?

**Đáp án:** Kiểm tra DB state sau recovery. Nếu SENT rồi thì bỏ qua; nếu vẫn IN_FLIGHT/lease hết hạn thì resend cùng eventId. Chấp nhận duplicate và dựa vào consumer idempotency.

**Câu 29.** Làm cách nào đánh giá outbox relay đúng thay vì chỉ dựa vào `confirm ACK/s`?

**Đáp án:** Đo outbox oldest pending age, confirm+returns, rows SENT, retry/unknown, binding contract và **downstream business commit/invoice count**.

**Câu 30.** Mục tiêu kỹ thuật thực tế của transactional outbox + publisher confirms + idempotent consumer là gì?

**Đáp án:** **Không mất ý định phát sự kiện từ DB transaction**, cố gắng gửi ít nhất một lần với publisher confirms và recovery, **cho phép physical duplicate**, nhưng bảo vệ **business effects** bằng stable ID/unique constraints/transaction.

## 26. Checklist cho triển khai production

### 26.1. Trước khi triển khai

- [ ] **Business state và outbox event cùng transaction**; đã test rollback ở cả hai bước?
- [ ] `eventId/outboxId` được tạo một lần, lưu bền vững và không đổi khi retry?
- [ ] Outbox snapshot gồm `eventType`, `aggregateId`, `aggregateVersion`, exchange, routing key và immutable payload?
- [ ] Có uniqueness cho một transition/domain event khi cần?
- [ ] Có command idempotency để request gửi trùng không tạo outbox events khác nhau?
- [ ] RabbitMQ exchange/queue/binding thực tế đáp ứng **routing contract**?
- [ ] Event quan trọng được publish persistent tới durable queue thích hợp?
- [ ] Publisher confirms bật và được correlation đúng với outbox row?
- [ ] `mandatory=true`/publisher returns bật và xử lý cùng confirm; có kiểm tra alternate exchange?
- [ ] Không mark SENT dựa riêng vào `basicPublish` hoặc confirm ACK khi có return?
- [ ] Confirm timeout/connection loss được gắn `UNKNOWN`, không tự giả định NACK?
- [ ] Có claim atomically, lease và `claim_token` khi nhiều relays?
- [ ] Mark SENT/RETRY dùng `WHERE claim_token=? AND state='IN_FLIGHT'`?
- [ ] Không giữ DB locks trong lúc chờ confirm?
- [ ] Có backoff/jitter/attempt budget cho lỗi publish, giới hạn storm?
- [ ] Có bounded inflight count/bytes và giới hạn số publisher channels/connections?
- [ ] Với batch confirms, có map seqNo/channel generation, xử lý `multiple=true`, NACK và returned messages?
- [ ] Với ordering requirement, có lane/partition/aggregateVersion guard độc lập?
- [ ] Consumer có unique processed-events/inbox key theo `(consumer_name,event_id)`?
- [ ] Consumer **commit DB rồi ACK**; duplicate hợp lệ no-op/ACK?
- [ ] Payment/email/external API có idempotency key hoặc reconciliation?
- [ ] DLX/DLQ, TTL/retention và retry queue được provision và kiểm chứng?
- [ ] Có dashboard outbox pending/SENT/UNKNOWN/returned, queue depth/DLQ và business outcomes?
- [ ] Có metric age p95/p99 và alert stuck claims/oldest pending?
- [ ] Có retention/archival sau SENT đủ hỗ trợ audit/reconciliation/replay?
- [ ] Có TLS, quyền vhost/DB tối thiểu, secrets management và logs không chứa PII?
- [ ] Có graceful shutdown/drain, không publish mới sau khi lease bị thu hồi?
- [ ] Đã thử crash after confirm before mark, DB commit UNKNOWN, claim race và consumer ACK loss?
- [ ] Có runbook khi broker outage, route NO_ROUTE, DLQ tăng hoặc invoice thiếu?

### 26.2. Những tình huống không được tự động sửa bằng đánh dấu SENT

Không mark SENT thủ công khi:

1. Confirm timeout và chưa biết broker accepted.
2. Có `basic.return(NO_ROUTE)` mà chưa sửa routing.
3. Chỉ có audit/alternate queue nhận, Billing destination missing.
4. Relay bị lỗi DB sau publish nhưng không xác định result.
5. Không biết outbox row có đúng immutable payload hay bị sửa.
6. Message chưa được publish nhưng operator muốn “dọn backlog”.

SENT mang nghĩa **đã có bằng chứng publish theo hợp đồng**. Nếu phải bỏ một event theo quyết định nghiệp vụ, nên có **trạng thái/correction action có audit riêng**, không giả làm event đã được publish thành công.

### 26.3. Kết quả chấp nhận được sau fault injection

```text
Order DB:
  state=PAID
  outbox event E-500 eventually SENT

RabbitMQ:
  physical copies có thể là 1,2 hoặc nhiều hơn
  nếu đã gặp UNKNOWN/lease overlap

Billing DB:
  exactly 1 invoice cho business operation hợp lệ
  exactly 1 processed-event marker theo consumer/event

Observability:
  có logs cho confirm/UNKNOWN/duplicate
  không mất event im lặng
  không ghi SENT khi unroutable
```

**“Có hai physical messages” không tự động là hệ thống lỗi** nếu đã chọn at-least-once semantics. “Có hai hóa đơn” mới là vi phạm invariant cần điều tra.

## 27. Tổng kết

**Trong transactional outbox, publisher confirms trả lời “RabbitMQ có nhận publish không?”, trạng thái SENT trả lời “relay đã lưu bằng chứng publish chưa?”, còn consumer idempotency trả lời “nếu nhận lại thì business effect có bị lặp không?”.**

Các quy tắc cốt lõi:

1. **Một transaction tạo business state + outbox event**. Không dual write DB và RabbitMQ trực tiếp.
2. **Chỉ mark SENT sau publish confirm ACK và routing outcome hợp lệ**; nếu `mandatory` trả NO_ROUTE, không mark SENT dù confirm ACK.
3. **Confirm timeout là UNKNOWN**. Broker có thể đã chấp nhận, nên resend cùng eventId có thể sinh duplicate. Không mark sớm để né duplicate.
4. **Crash sau confirm trước DB mark SENT là cửa sổ at-least-once điển hình**. Không thể loại bỏ bằng một Boolean `sent` hoặc retry loop.
5. **Claim token + lease bảo vệ multi-relay database transitions**, không loại bỏ hoàn toàn simultaneous physical publishes.
6. **Quorum queues và publisher confirms tăng tin cậy ở broker**, nhưng không thay thế transaction outbox/inbox hoặc kết quả nghiệp vụ.
7. **Consumer phải idempotent** bằng stable business ID, DB unique constraint, transaction commit trước ACK; tác động HTTP/email cần cơ chế riêng.
8. **SENT không phải DONE**. Theo dõi Billing DB commit, DLQ, TTL, ordering/version và reconciliation.
9. **Đo đúng:** outbox oldest pending age, confirm latency/UNKNOWN, mandatory returns, claim races, duplicate ratio và business invariants.

Một mô hình đáng nhớ:

```text
             Trong Order Database
  ┌─────────────────────────────────┐
  │ UPDATE Order + INSERT Outbox    │
  │       một DB COMMIT             │
  └─────────────────────────────────┘
                    │
                    ▼
      Outbox Relay claim + publish
                    │
                    ▼
       RabbitMQ confirm ACK
       + mandatory return check
                    │
          ┌─────────┴────────┐
          │                  │
   Confirmed+routed    UNKNOWN/returned
          │                  │
          ▼                  ▼
    Mark outbox SENT      Retry later
          │              (same eventId)
          └──────────┬───────┘
                     ▼
         Một hoặc nhiều physical
         copies cùng logical event
                     │
                     ▼
          Billing idempotent inbox
            + DB business COMMIT
                     │
                     ▼
             Consumer ACK
```

**Câu hỏi cuối để tự kiểm tra:** *Nếu RabbitMQ đã confirm một event, relay crash trước khi ghi SENT, rồi ba relay cùng recovery trong lúc Billing cũng mất ACK sau DB commit, bạn có thể chứng minh không mất sự kiện và không tạo hai hóa đơn không?* Thiết kế đúng phải có bằng chứng ở cả hai database, publisher/consumer confirm/ack, stable event ID và các bài kiểm thử crash windows.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide: Duplicate Messages](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers, Mandatory Returns and Routing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Exchange-to-Queue Routing](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Queues and Message Ordering](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide: Publisher Confirms and Thread Safety](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — RabbitTemplate: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html)
- [Spring AMQP — CorrelationData API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/connection/CorrelationData.html)
- [Spring AMQP — Transactions: Best Efforts One Phase Commit](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — SELECT FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)
