# Sequence number và kiểm tra thông điệp đến sai thứ tự

**Chương:** Thứ tự và ưu tiên  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP; liên hệ publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một dịch vụ đặt hàng phát các sự kiện liên tiếp cho cùng một đơn hàng:

```text
Order O-1001
  version=1  → OrderCreated
  version=2  → OrderPaid
  version=3  → OrderCancelled
```

Giả sử ứng dụng nhận `OrderCancelled(version=3)` trước `OrderPaid(version=2)`. Nếu handler cập nhật trạng thái đơn hàng theo kiểu “message nào tới trước thì ghi trước”, đơn hàng có thể chuyển từ `CANCELLED` về `PAID` — một lỗi nghiệp vụ nghiêm trọng. Việc dùng durable queue, publisher confirms và manual consumer ACK **không tự ngăn** lỗi này.

Một phương án là gắn **sequence number** cho từng sự kiện cùng một thực thể nghiệp vụ, đồng thời để consumer so sánh với phiên bản đã xử lý:

- **Version tiếp theo:** xử lý bình thường.
- **Version cũ hoặc trùng:** kiểm tra idempotency và bỏ qua side effect lặp.
- **Version nhảy cóc:** phát hiện *gap*, chưa áp dụng tác động phụ thuộc vào sự kiện bị thiếu.

> **Ý chính:** RabbitMQ có bảo đảm thứ tự **trong phạm vi thích hợp của giao thức**, nhưng **sequence number của nghiệp vụ** phải do ứng dụng định nghĩa và kiểm chứng. Delivery tag, publisher confirm sequence và timestamp không thể thay thế phiên bản của đơn hàng/tài khoản.

Bài này hướng dẫn xây dựng tiêu chí phát hiện sai thứ tự, xử lý gap và duplicate, chọn cách lưu trữ an toàn, viết Java/Spring AMQP, kiểm thử lỗi và lập runbook vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **business sequence/aggregate version**, producer-local sequence, publisher confirm sequence, consumer delivery tag và stream offset.
2. Xác định đơn vị cần giữ thứ tự: toàn hệ thống, theo queue, theo topic hay **theo aggregateId**.
3. Thiết kế message envelope chứa `eventId`, `aggregateId`, `aggregateVersion`, `eventType` và schema version.
4. Cấp phát phiên bản nghiệp vụ **có kiểm soát tranh chấp** trong database transaction.
5. Viết bộ kiểm tra `incomingVersion == lastAppliedVersion + 1` và phân loại **NEXT / DUPLICATE_OR_STALE / GAP / CONFLICT**.
6. Giải thích vì sao ACK một message gap đang giữ **chỉ trong RAM** có thể làm mất tác vụ khi consumer chết.
7. Thiết kế **durable inbox** lưu message trước ACK, sau đó áp dụng liên tiếp các version đã có.
8. Phân biệt lỗi schema vĩnh viễn với gap có thể hồi phục; tránh `requeue=true` vô hạn.
9. Chạy Java RabbitMQ lab với input cố ý gửi lệch thứ tự `1,3,2,2,5,4,6` và kiểm chứng business apply order `1..6`.
10. Tổ chức Spring AMQP listener để ACK sau transaction lưu bền và xử lý chính sách retry/DLQ.
11. Đánh giá vai trò của Single Active Consumer, prefetch, sharding, outbox và các consumer cạnh tranh.
12. Lập bộ kiểm thử gồm duplicate publish, redelivery, mất version, timeout, poison message và race giữa nhiều instances.

## 2. Vì sao thông điệp có thể đến không đúng business order?

Trong điều kiện cơ bản, RabbitMQ enqueue message publish **tuần tự trên một channel** theo thứ tự publish tại các queue đích. Nhưng nhiều producer/channel có thể xen kẽ; priority, competing consumers, requeue và các cơ chế khác có thể thay đổi thứ tự xử lý quan sát được. <https://www.rabbitmq.com/docs/queues>

```mermaid
flowchart LR
    A["Order API<br/>v1 Created"] --> C1["Channel A"]
    B["Payment Worker<br/>v2 Paid"] --> C2["Channel B"]
    D["Cancellation Worker<br/>v3 Cancelled"] --> C3["Channel C"]
    C1 --> Q[("orders.events")]
    C2 --> Q
    C3 --> Q
    Q --> Consumer["Order projection consumer"]
    Consumer --> DB[("Business state")]
```

Một lịch hợp lệ khi nhiều channels gửi độc lập:

```text
Business order:   v1 → v2 → v3
Publish arrival:  v1 → v3 → v2
Queue enqueue:    v1 → v3 → v2
Consumer receive: v1 → v3 → v2
```

RabbitMQ không “sắp xếp sai” trong ví dụ trên: **nguồn phát đã không chuyển phiên bản nghiệp vụ thành một chuỗi publish tuần tự duy nhất**.

Ngay cả khi queue enqueue `v1,v2,v3`, hai consumers có thể hoàn tất khác thứ tự:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Projection DB

    Q->>C1: Deliver v1
    Q->>C2: Deliver v2
    C2->>DB: Commit v2 nhanh
    C1->>DB: Commit v1 chậm
    Note over DB: Nếu không kiểm version,<br/>trạng thái có thể bị ghi lùi
```

### 2.1. Những nguyên nhân cần phân biệt

| Nguyên nhân | Vị trí | Biểu hiện | Sequence checker giúp gì? |
|---|---|---|---|
| Nhiều producer channels | Publish/enqueue | v3 có thể được enqueue trước v2 | Phát hiện gap, không áp v3 ngay |
| Nhiều consumer active | Delivery/processing | v2 commit trước v1 | Khóa/CAS version chống ghi sai |
| Handler async trong executor | Processing | Future v3 hoàn tất trước v2 | Apply dưới lock theo version |
| `basic.nack` requeue | Delivery lại | Message cũ xuất hiện lần nữa | Idempotency và nhận diện stale |
| Publisher retry sau mất confirm | Publish attempt mới | Hai copies cùng eventId/version | Deduplicate theo eventId và version |
| Message priority | Delivery | Message priority cao vượt qua message cũ | Kiểm version, tránh kỳ vọng strict FIFO |
| TTL/overflow/DLX | Retention | Thiếu hẳn một version | Gap timeout và recovery workflow |
| Outbox relay chạy song song | Nguồn phát | v2 gửi trước v1 | Claim/partition đúng key |
| Thay số sharding queues | Routing | v2 và v3 vào hai shards khác nhau | Version gate và migration plan |

Không đổ mọi trường hợp sai thứ tự cho cùng một nguyên nhân. **Gap** là tín hiệu bất biến nghiệp vụ không được đáp ứng tại thời điểm nhận; nó **không tự chứng minh** broker làm mất message.

## 3. Năm loại số thường bị gọi nhầm là “sequence”

### 3.1. Business sequence / aggregate version

Đây là số **ứng dụng cấp** trong một phạm vi nghiệp vụ như `orderId=O-1001`. Nếu thứ tự nghiệp vụ là v1 → v2 → v3, consumer nên áp lần lượt theo version.

```json
{
  "eventId": "evt-order-1001-v3",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 3,
  "eventType": "OrderCancelled"
}
```

`aggregateVersion=3` **không có nghĩa** đây là message thứ ba trong toàn RabbitMQ cluster. Nó chỉ có nghĩa đây là version thứ ba **trong chuỗi được định nghĩa cho O-1001**.

### 3.2. Producer-local sequence

Một process có thể ghi `producerId=orders-api-3` và `producerSeq=1087`. Số này giúp debug thứ tự mà một producer instance phát; nó có thể reset sau restart hoặc khác giữa hai pods.

**Không dùng producerSeq làm version cho cùng aggregate nếu hai producers cùng có quyền cập nhật aggregate ấy.**

### 3.3. Publisher-confirm publish sequence

Khi gọi `channel.confirmSelect()`, Java client có `getNextPublishSeqNo()` để biết sequence tiếp theo của **publish trên channel đó**:

```java
channel.confirmSelect();
long nextPublishSeqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, props, body);
```

Số sequence này:

- Bắt đầu trong phạm vi **mỗi channel confirm mode**.
- Dùng để map ACK/NACK từ broker tới publish attempt.
- Có thể xuất hiện `seq=1` trên nhiều channels khác nhau.
- Không mô tả aggregateVersion hoặc processing order.
- Không giữ nguyên sau khi ứng dụng mở channel khác để reconnect/retry.

Publisher ACK là broker xác nhận publish, **không phải** consumer đã xử lý sự kiện. <https://www.rabbitmq.com/docs/confirms>

### 3.4. Consumer delivery tag

Một delivery AMQP 0.9.1 có `deliveryTag`:

```java
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(deliveryTag, false);
```

Tag này chỉ dùng để ACK/NACK/reject **đúng delivery trên receiving channel**. Một message được giao lại có thể mang **delivery tag mới**, và hai channels có thể cùng tag 1.

**Không lưu delivery tag vào database như thứ tự nghiệp vụ.** ACK trên channel khác có thể dẫn đến `PRECONDITION_FAILED - unknown delivery tag`.

### 3.5. RabbitMQ Stream offset

RabbitMQ Streams là append-only log; offset xác định vị trí **trong stream** và hỗ trợ đọc lại. Offset là thứ tự append của stream, **không tự biết causal order** giữa hai producers cập nhật cùng orderId.

Nếu cần replay dài hạn hoặc log-style processing, stream là lựa chọn đáng xem xét, nhưng vẫn phải định nghĩa business version/partition key. <https://www.rabbitmq.com/docs/streams>

### 3.6. Bảng phân biệt

| Loại ID/số | Ai cấp phát? | Phạm vi | Có giữ sau reconnect? | Dùng để |
|---|---|---|---|---|
| `aggregateVersion` | Nguồn nghiệp vụ/DB | Một aggregate/partition nghiệp vụ | **Có** nếu transaction bền | Kiểm tra business order |
| `eventId` | Ứng dụng | Một logical event | **Có**, giữ nguyên khi retry | Idempotency |
| `publishAttemptId` | Publisher | Một lần gửi | Có thể lưu log | Truy vết retry |
| Publisher sequence | Client channel confirm mode | Một publishing channel | Không được xem là bền across channel | Map confirms |
| Delivery tag | Broker receiving channel | Một consumer channel | **Không** | ACK/NACK |
| `redelivered` flag | Broker | Một lần delivery | Thay đổi theo attempt | Tín hiệu giao lại, không phải counter |
| Stream offset | RabbitMQ stream | Một stream/partition | Có theo retention | Đọc lại/vị trí log |
| `occurredAt` | Producer clock | Mốc thời gian | Có trong payload | Audit, không là nguồn thứ tự tuyệt đối |

## 4. Định nghĩa phạm vi sequence trước khi viết code

Một sequence chỉ có ý nghĩa nếu trả lời được các câu hỏi:

1. **Theo thực thể nào?** `orderId`, `accountId`, `deviceId` hay một projection global?
2. **Ai được phép cấp số tiếp theo?** Database transaction, một sequencer service hay một nguồn log đơn nhất?
3. **Bắt đầu ở đâu?** Version 0 là chưa có sự kiện; version đầu tiên là 1, hay chuỗi bắt đầu từ giá trị khác?
4. **Có cho phép khoảng trống chủ đích?** Một số nguồn sequence có thể bỏ số khi transaction rollback hoặc event filter.
5. **Lúc nào tăng version?** Khi business state commit; không phải khi consumer được giao message.
6. **Nếu nhiều nguồn cùng tạo event thì đồng bộ ra sao?** Lock, optimistic concurrency hoặc một sequencer được điều phối.
7. **Khi backfill/replay, thứ tự nào là nguồn tin cậy?** Version và state đã commit, không phải thời gian đọc queue.

Ví dụ khác nhau:

```text
Order O-1001:    1,2,3,4
Order O-1002:    1,2

Global queue arrival:
  O-1002/v1, O-1001/v1, O-1001/v2,
  O-1002/v2, O-1001/v3, O-1001/v4
```

Đây là thứ tự hoàn toàn hợp lệ nếu yêu cầu chỉ là **thứ tự trong từng orderId**. Không được báo gap của O-1001 chỉ vì đã nhìn thấy O-1002/v2.

### 4.1. Sequence liên tục và sequence có lỗ hổng hợp lệ

Quy tắc `v == last+1` chỉ đúng khi nguồn cam kết **version liên tục cho mọi event cần thiết đối với consumer đó**.

Nếu application lọc một số event trước khi gửi, hoặc subscription chỉ nhận hai trong năm event của aggregate, consumer có thể quan sát `1,3,5` dù không có message bị mất. Trong trường hợp ấy, cần:

- Định nghĩa **sequence riêng cho subscription/projection**, hoặc
- Gửi cả các event không tác động projection nhưng vẫn cho phép tăng cursor, hoặc
- Dùng `previousVersion`/`causationVersion` hay quy tắc so sánh phù hợp, hoặc
- Chuyển sang mô hình “version lớn hơn hiện tại có thể áp dụng” **chỉ khi nghiệp vụ thật sự cho phép**.

**Không áp đặt contiguous sequence khi contract của producer không cấp nó.**

### 4.2. Multi-tenant và nhiều streams

Nếu event IDs có thể trùng giữa tenants, khóa cần gồm tenant:

```text
orderingKey = (tenantId, aggregateType, aggregateId)
sequence    = aggregateVersion trong orderingKey
```

Trong DB nên có constraint tương ứng. Không gộp hai đơn hàng của hai tenants chỉ vì trùng chuỗi `orderId`.

## 5. Message envelope đủ thông tin để phát hiện sai thứ tự

Một contract minh họa:

```json
{
  "eventId": "evt-8b26b3bd",
  "tenantId": "tenant-a",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 3,
  "eventType": "OrderCancelled",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T08:35:00Z",
  "producer": "order-service",
  "causationId": "cmd-cancel-9912",
  "payload": {
    "reason": "customer_request"
  }
}
```

Ý nghĩa các trường:

| Trường | Mục đích | Quy tắc cần xác thực |
|---|---|---|
| `eventId` | Idempotency/trace theo logical event | Bắt buộc, ổn định qua retry |
| `tenantId` | Tách dữ liệu/phạm vi key | Bắt buộc nếu multi-tenant |
| `aggregateType` | Phân biệt Order/Account/... | Enum/string có kiểm tra |
| `aggregateId` | Key để quyết định chuỗi | Không rỗng |
| `aggregateVersion` | Phiên bản tăng theo aggregate | Số nguyên dương theo contract |
| `eventType` | Phép biến đổi nghiệp vụ | Nằm trong schema được hỗ trợ |
| `schemaVersion` | Chọn deserializer/adapter | Xử lý version không hỗ trợ |
| `occurredAt` | Audit/sự kiện phát sinh | Không dùng làm ordering oracle |
| `causationId` | Truy vết quan hệ nhân quả | Không thay aggregateVersion |
| `payload` | Dữ liệu nghiệp vụ | Validate kiểu, giới hạn kích thước |

Trong AMQP message properties, có thể đặt `messageId=eventId` và `contentType=application/json`. Nhưng **RabbitMQ không tự deduplicate theo messageId** và không tự áp business ordering chỉ vì một header chứa version.

### 5.1. Envelope version là hợp đồng, không phải counter UI

Một dashboard có thể hiển thị queue length, number of consumers và publisher confirm sequence, nhưng **không** thể dựa vào những chỉ số đó để suy aggregateVersion của sự kiện. Business sequence phải sống trong payload hoặc metadata được ứng dụng hiểu và validate.

### 5.2. Nguy cơ eventId và version xung đột

Hai message cùng `(tenantId,aggregateId,aggregateVersion=3)` nhưng **khác eventId/payload** không nên được lặng lẽ coi là duplicate lành tính.

Ví dụ:

```text
Event E-A: O-1001 version=3, type=OrderCancelled
Event E-B: O-1001 version=3, type=OrderPaid

=> CONFLICT: hai kết quả khác nhau cạnh tranh một version.
=> Cần quarantine và điều tra lỗi producer/serialization.
```

Consumer nên dùng unique constraint và đối chiếu eventId/hash khi phát hiện cùng version. Đừng chỉ kiểm `version<=last` rồi ACK mọi thứ mà không có audit đối với xung đột.

## 6. Cấp phát version tại nguồn sao cho đúng

Không cấp version bằng biến `AtomicLong` riêng trên mỗi pod nếu các pods cùng tạo event cho một aggregate. Với concurrency, một event version có thể bị cấp hai lần hoặc thứ tự commit khác thứ tự publish.

### 6.1. Optimistic concurrency trong database

Ví dụ khái niệm kiểu PostgreSQL; giả sử hàng `orders` đã tồn tại với `version=1`:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 'O-1001'
  AND version = 1
RETURNING version;

-- Yêu cầu đúng 1 row được cập nhật và trả version=2.
-- Nếu 0 row, rollback; đọc version mới rồi quyết định retry.

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, payload, status
) VALUES (
    'evt-order-1001-v2', 'Order', 'O-1001',
    2, 'OrderPaid',
    '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

**Trong ứng dụng thật**, chỉ chạy `INSERT outbox` khi `UPDATE ... RETURNING` thành công; hai thao tác phải cùng DB transaction. Cần unique constraint `(aggregate_type, aggregate_id, aggregate_version)` hoặc tương đương trong outbox.

Nếu commit transaction thất bại, không phát event version mới.

### 6.2. Transactional outbox tránh dual-write gap

```mermaid
flowchart LR
    API["Business command"] --> DB[("DB transaction:<br/>Order state + Outbox")]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"publish with confirms"| EX{"Exchange"}
    EX --> Q[("Queue / shard")]
    Q --> C["Ordered consumer"]
    C --> PROJ[("Projection / Inbox")]
```

Outbox bảo vệ event giữa DB commit và publish. Nhưng **outbox không tự sắp xếp khi có nhiều relay workers**. Nếu worker R1 claim v2 còn R2 claim v3, v3 vẫn có thể được publish trước v2.

Cần thêm quy tắc:

- Mỗi aggregate có một relay owner/lease tại một thời điểm, **hoặc**
- Chỉ publish event có version ngay sau version đã xử lý/confirm trong chuỗi, **hoặc**
- Cho phép publish song song nhưng consumers sử dụng durable inbox và version gate.
- Nếu chia shards theo aggregateId, giữ mapping ổn định qua migration.
- Giữ `eventId` không đổi khi publisher retry sau timeout/NACK.

### 6.3. Không nhầm source order với publish order

`UPDATE orders version=3` commit sau version=2 không có nghĩa hai outbox rows được publish lên RabbitMQ theo thứ tự đó nếu relay xử lý nhiều threads/channels. Trường hợp ấy không nhất thiết làm mất event, nhưng tạo gap tạm thời tại consumer.

Bộ kiểm tra sequence là **lớp bảo vệ cuối**, không phải lý do bỏ qua việc làm đúng thứ tự ở producer khi điều đó khả thi.

## 7. Thuật toán phân loại message tại consumer

Định nghĩa:

- `k`: ordering key, ví dụ `(tenantId,Order,O-1001)`.
- `last(k)`: version lớn nhất đã **áp dụng liên tiếp và commit** cho k.
- `v`: version trong message đang nhận.
- `id`: eventId của message.

```mermaid
flowchart TD
    R["Nhận event (k,v,id)"] --> VALID{"Envelope/schema hợp lệ?"}
    VALID -->|"Không"| DLQ["Reject/quarantine + alert"]
    VALID -->|"Có"| LOAD["Đọc lastApplied(k) và event identity"]
    LOAD --> CMP{"So sánh v với last"}
    CMP -->|"v = last+1"| APPLY["Apply + commit version mới"]
    CMP -->|"v ≤ last"| OLD{"Cùng eventId/version đã xử lý?"}
    OLD -->|"Có"| DUP["Duplicate/stale: không lặp side effect"]
    OLD -->|"Không"| CONFLICT["Stale khác identity: điều tra/triage"]
    CMP -->|"v > last+1"| GAP["Phát hiện gap"]
    GAP --> STORE["Giữ bền hoặc dừng retry có kiểm soát"]
    APPLY --> DRAIN["Kiểm tra các version tiếp theo đang chờ"]
    DRAIN --> ACK["ACK sau commit/handoff bền"]
    DUP --> ACK
    STORE --> HOFF["ACK chỉ nếu đã lưu trong durable inbox"]
```

### 7.1. Bảng trạng thái

Giả sử `lastAppliedVersion=4`:

| Incoming version | Phân loại | Hành động |
|---:|---|---|
| 5 | **NEXT** | Validate, áp business effect, commit last=5, ACK |
| 4 | **DUPLICATE/STALE** | Đối chiếu eventId/version, bỏ qua side effect trùng, ACK |
| 3 | **STALE** | Kiểm identity/history; không ghi lùi state |
| 6 | **GAP** | Thiếu v5; giữ an toàn và chờ/resync |
| 8 | **GAP** | Thiếu v5,v6,v7; không áp v8 |
| 0 hoặc âm | **INVALID** | Reject/quarantine theo schema policy |
| 5 với conflict eventId trong DB | **CONFLICT** | Không silently overwrite; quarantine/alert |

**Điểm quyết định:** nếu v=4 nhưng message mô tả dữ liệu khác version=4 đã commit, không ACK lặng lẽ như duplicate bình thường; ghi nhận **xung đột dữ liệu**.

### 7.2. Trạng thái đơn giản bằng ký hiệu

\[
\operatorname{classify}(v,last)=
\begin{cases}
\text{NEXT}, & v=last+1,\\
\text{STALE/DUPLICATE}, & v\le last,\\
\text{GAP}, & v>last+1.
\end{cases}
\]

Khi kết quả là NEXT:

\[
last' = v
\]

chỉ **sau khi business transaction commit thành công**. Với GAP, không được tự đặt `last'=v` chỉ vì đã nhìn thấy event v.

### 7.3. Khác biệt duplicate với stale

- **Duplicate:** cùng eventId đã xử lý trước; có thể do publisher retry hoặc broker redelivery.
- **Stale:** version thấp hơn state hiện tại; có thể là duplicate hợp lệ của event trước đó hoặc nguồn dữ liệu cũ không còn cần áp.
- **Conflict:** cùng version nhưng payload/identity không khớp với lịch sử nguồn tin cậy.

Về side effect, duplicate/stale thường được **bỏ qua**, nhưng về auditing chúng có nguyên nhân và mức độ nghiêm trọng khác nhau.

### 7.4. Vì sao việc so sánh và cập nhật phải atomic?

Hai consumer threads nhận v5 và v6 đồng thời, cả hai đọc last=4. Nếu không khóa:

```text
Thread A đọc last=4, quyết định áp v5
Thread B đọc last=4, tưởng v6 là gap
Thread A commit v5
Thread B retry không cần thiết
```

Trường hợp khác nguy hiểm hơn: hai event cùng v5 được xử lý song song, cả hai đều cho rằng chưa xử lý rồi thực hiện cùng side effect.

Cần `SELECT ... FOR UPDATE` theo aggregate, optimistic CAS `WHERE last_applied_version = v-1` với kiểm row count, unique constraints và transaction DB. Chỉ khóa mutex trong JVM **không đủ** khi có nhiều pods.

## 8. Một chuỗi sai thứ tự hoàn chỉnh

Consumer bắt đầu với `last=0`, nhận:

```text
1, 3, 2, 2, 5, 4, 6
```

Diễn tiến:

| Bước | Message | Last trước | Phân loại | Hành động | Last sau |
|---:|---:|---:|---|---|---:|
| 1 | v1 | 0 | NEXT | Áp v1 | 1 |
| 2 | v3 | 1 | GAP | Giữ v3, đang thiếu v2 | 1 |
| 3 | v2 | 1 | NEXT | Áp v2, sau đó áp v3 đang giữ | 3 |
| 4 | v2 | 3 | DUPLICATE | Bỏ qua side effect; ACK | 3 |
| 5 | v5 | 3 | GAP | Giữ v5, thiếu v4 | 3 |
| 6 | v4 | 3 | NEXT | Áp v4, sau đó áp v5 | 5 |
| 7 | v6 | 5 | NEXT | Áp v6 | 6 |

Kết quả mong muốn:

```text
Received:              1,3,2,2,5,4,6
Applied to business:   1,2,3,4,5,6
Duplicates suppressed: 1
Gap detections:        2
Pending gap buffer:    empty
Last applied version:  6
```

**Không phải RabbitMQ đảm bảo tự sắp lại** thành `1,2,3,4,5,6`. Chính **consumer** phân loại và hoãn các phiên bản chưa đủ điều kiện.

### 8.1. Áp version khi gap đã được lấp

Một event v3 đã được giữ từ trước. Khi v2 đến và commit:

1. Last chuyển từ 1 thành 2.
2. Tìm pending event với v3.
3. Apply v3, commit last=3.
4. Tìm pending v4; nếu chưa có, dừng.
5. ACK v3 **chỉ sau** business commit hoặc durable handoff tương ứng.

Cơ chế này gọi là **drain contiguous prefix**: chỉ giải phóng một dải version liên tiếp từ last+1.

### 8.2. Có thể có nhiều aggregates xen kẽ

```text
Received:
  O-1001/v1
  O-1002/v3
  O-1001/v2
  O-1002/v1
  O-1002/v2

State:
  O-1001 last=2
  O-1002 last=3 after buffering v3 and applying v1,v2
```

Không dùng một biến `lastVersion` global nếu yêu cầu thứ tự **theo orderId**. Nếu vậy v3 của O-1002 có thể bị so nhầm với v2 của O-1001.

## 9. Xử lý GAP an toàn: đừng biến RAM thành nguồn dữ liệu duy nhất

**GAP** không tự nói message trước đó đã mất; nó có thể đang ở broker, đang xử lý chậm, còn trong outbox hoặc bị DLQ. Phản ứng phải phù hợp.

### 9.1. Cách A — Giữ delivery Unacked tạm thời

Consumer có thể giữ delivery v3 chưa ACK trong lúc tiếp tục nhận v2 (nếu có đủ credit và không bị logic callback chặn).

Ưu điểm: nếu channel chết, broker sẽ có cơ hội redeliver v3.

Nhược điểm:

- `prefetch=1` có thể khiến v3 chiếm hết credit, v2 không được giao cho consumer đó.
- Với listener xử lý tuần tự, giữ callback chờ v2 có thể tạo **head-of-line blocking**.
- Consumer acknowledgement timeout có thể đóng channel khi giữ quá lâu.
- Một queue chứa nhiều keys có thể bị ảnh hưởng bởi một key thiếu version.
- Không thích hợp cho gap có thể kéo dài hàng giờ/ngày.

**Chỉ dùng chiến lược này cho gap ngắn có timeout và số pending bounded**, kèm crash test.

### 9.2. Cách B — Reject/NACK và retry có delay

Consumer có thể yêu cầu message gap đi qua retry pipeline với TTL, DLX hoặc scheduler. Khi quay lại, v2 có thể đã tới.

**Không** lặp `basicNack(tag,false,true)` liên tục mà không delay: đó có thể tạo requeue loop, gây CPU/network churn và làm nghẽn message hợp lệ.

Ngoài ra, với RabbitMQ quorum queue từ 4.3, `basic.reject` requeue và `basic.nack` requeue có cách tính failed-delivery count khác nhau; không dùng poison-message delivery limit như một scheduler cho gap.

Hạn chế của retry queue: nếu nhiều keys thiếu version khác nhau, delay cố định có thể làm latency cao hoặc tạo nhiều attempts; cần bounded retries và cuối cùng chuyển triage.

### 9.3. Cách C — Durable inbox (khuyến nghị cho gap dài hoặc quan trọng)

Consumer ghi event nhận được vào **một bảng inbox bền**, rồi ACK RabbitMQ **sau khi transaction ghi inbox đã commit**. Một worker đọc inbox và áp các version liên tiếp.

```mermaid
flowchart LR
    Q[("orders.work")] --> C["AMQP consumer"]
    C --> IN[("Durable inbox<br/>eventId, key, version, payload")]
    C -.->|"ACK sau inbox commit"| Q
    IN --> G["Version-gated worker<br/>per aggregate"]
    G --> PROJ[("Business projection<br/>lastAppliedVersion")]
    G --> ALERT["Gap timeout / conflicts<br/>monitoring"]
```

Ưu điểm:

- Đã chuyển trách nhiệm lưu giữ từ broker sang database **trước khi ACK**.
- Consumer có thể ACK cả message v3 bị gap mà không làm mất nó khi JVM crash.
- Không phụ thuộc prefetch lớn để giữ message gap trong RAM.
- Inbox có thể lập chỉ mục, quota, retention và gap-age alert.
- Worker xử lý theo key, kiểm soát version bằng DB transaction, phù hợp nhiều pods.

Đánh đổi:

- Thêm DB write/storage và công đoạn xử lý bất đồng bộ.
- Phải thiết kế worker scanning, locks, indexes, recovery và cleanup.
- ACK của RabbitMQ giờ nghĩa **đã lưu bền vào inbox**, **chưa chắc business effect đã hoàn tất**; SLO end-to-end phải theo dõi inbox pending/applied riêng.

### 9.4. Sai lầm: ACK gap sau khi chỉ lưu vào Map

```java
// KHÔNG AN TOÀN trong production:
pendingInMemory.put(event.version(), event);
channel.basicAck(deliveryTag, false);

// Nếu JVM chết ở đây, v3 bị mất khỏi RabbitMQ
// và cũng biến mất khỏi RAM.
```

Nếu muốn ACK sớm, phải có **durable handoff** đúng trách nhiệm; không xem `ConcurrentHashMap` hoặc executor queue trong JVM là durable storage.

### 9.5. Quota và giới hạn gap

Ngay cả durable inbox cũng phải có giới hạn:

- Max pending events theo aggregate và theo tenant.
- Max gap age; cảnh báo khi thiếu v2 quá lâu.
- Giới hạn payload bytes, retention, storage budget.
- Rate limit/retry cho một key đang bị lỗi.
- Backpressure với publisher/outbox nếu backlog kéo dài.
- Quarantine cho version conflict, schema lỗi, payload vượt giới hạn.
- Hướng dẫn replay đúng eventId/version để tránh nhân đôi tác động.

Đừng giữ mọi event gap vĩnh viễn và gọi đó là “đảm bảo không mất”; dung lượng hữu hạn và quy trình phục hồi phải được định nghĩa.

## 10. Durable inbox: cấu trúc dữ liệu và giao dịch

Một schema PostgreSQL **minh họa** cho một consumer subscription:

```sql
CREATE TABLE order_projection (
    tenant_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    last_applied_version BIGINT NOT NULL DEFAULT 0,
    status VARCHAR(50) NOT NULL,
    PRIMARY KEY (tenant_id, aggregate_id)
);

CREATE TABLE order_inbox (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    payload JSONB NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'RECEIVED',
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    applied_at TIMESTAMPTZ,
    PRIMARY KEY (subscription, event_id),
    UNIQUE (
        subscription, tenant_id,
        aggregate_id, aggregate_version
    ),
    CHECK (aggregate_version > 0)
);

CREATE INDEX order_inbox_pending_by_key
ON order_inbox (
    subscription, tenant_id, aggregate_id, aggregate_version
)
WHERE state = 'RECEIVED';
```

Điểm cần chú ý:

- Primary key `(subscription,eventId)` ngăn một subscription lưu cùng logical event hai lần.
- Unique `(subscription,tenantId,aggregateId,aggregateVersion)` ngăn hai event khác nhau cùng một business version.
- Khi unique conflict xảy ra, **kiểm tra identity/payload hash**; không im lặng `ON CONFLICT DO NOTHING` với mọi trường hợp.
- `order_projection.last_applied_version` chỉ tăng sau khi các side effects của version đó commit.
- Không tự động xóa hàng inbox đã APPLIED quá sớm nếu cần kiểm tra duplicate lâu dài hoặc replay audit.

### 10.1. Ingress: ghi vào inbox trước khi ACK

Một transaction logic:

```text
Receive RabbitMQ delivery with (key, version, eventId)
BEGIN DB TRANSACTION
  Validate envelope and schema
  INSERT inbox row if truly new
  On duplicate eventId:
      compare existing key/version/hash
      if matches: accept as duplicate
      else: conflict → rollback/quarantine
  On same key/version with different eventId:
      conflict → rollback/quarantine
COMMIT DB TRANSACTION

Only now:
  basicAck(deliveryTag, false)
```

Khi DB commit thành công nhưng consumer chết trước ACK, broker có thể redeliver. Lần sau inbox unique constraint nhận ra duplicate và ACK mà không lưu hai bản.

### 10.2. Worker: áp dụng contiguous versions dưới lock

```text
For each (subscription, tenantId, aggregateId):
  BEGIN DB TRANSACTION
    SELECT order_projection ... FOR UPDATE
    expected = lastAppliedVersion + 1

    WHILE inbox row exists with version = expected AND state=RECEIVED:
        validate domain transition
        apply business effect
        mark inbox row APPLIED
        update order_projection.lastAppliedVersion = expected
        expected = expected + 1
        stop at maxBatchSize
  COMMIT
```

**Yêu cầu:** lock phải tồn tại tại **database** (ví dụ row lock/optimistic CAS), không chỉ mutex trong một instance. Hai workers của hai pods không được cùng áp một version.

Nếu áp business side effect bên ngoài DB (email/payment/API), không thể bảo đảm atomic chỉ với DB lock: cần idempotency key hoặc **outbox** cho external side effects.

### 10.3. Vì sao không đánh dấu inbox APPLIED trước business commit?

Nếu state APPLIED được ghi bền trước khi business update thành công, worker crash có thể khiến event bị bỏ qua vĩnh viễn. Trạng thái inbox/projection/business effects phải được commit **cùng transaction** khi chúng cùng DB.

### 10.4. Mẫu optimistic CAS thay cho lock dài

Khi tính được expected version, consumer có thể:

```sql
UPDATE order_projection
SET last_applied_version = :incoming_version,
    status = :new_status
WHERE tenant_id = :tenant_id
  AND aggregate_id = :aggregate_id
  AND last_applied_version = :incoming_version - 1;
```

Nếu row count là 0, phải **re-read state và phân loại lại**: có thể có worker khác áp v đó, hoặc còn gap. Chỉ commit side effects nếu CAS và các thao tác liên quan đều được quản lý trong cùng transaction.

Không dùng CAS mà cập nhật một external API trước, vì CAS thất bại không thể tự rollback external API call.

## 11. Bài lab Java: phát hiện gap, giữ delivery rồi drain theo sequence

Bài lab dùng RabbitMQ Java client AMQP 0.9.1, một queue riêng và một consumer test. Nó thực hiện đầy đủ các bước:

1. Tạo queue lab mới, không priority và không có consumer khác.
2. Publish message persistent theo chuỗi **cố ý sai thứ tự**: `1,3,2,2,5,4,6`.
3. Đợi publisher confirms.
4. Reader dùng `basicGet(autoAck=false)` để đọc đúng thứ tự các message **đã enqueue**.
5. Với NEXT, áp version và ACK riêng delivery.
6. Với GAP, **giữ delivery Unacked trong RAM** cho tới khi version thiếu đến.
7. Khi gap được lấp, drain version tiếp theo và ACK những delivery đã xử lý.
8. Với duplicate đã xử lý, không lặp side effect, chỉ ACK.
9. Assert apply order bằng `1,2,3,4,5,6`.

**Giới hạn có chủ đích:** Đây là lab mô phỏng business state **in-memory** và dùng `basicGet` để kiểm chứng state machine; **không** thay cho durable inbox hay push consumer production. Lab tự gửi thứ tự lệch để test thuật toán, không tuyên bố broker đã tự reorder một chuỗi publish tuần tự.

### 11.1. Chuẩn bị môi trường

Yêu cầu JDK 17+, RabbitMQ AMQP 0.9.1 tại `localhost:5672` và Java client.

Ví dụ container chỉ dành cho lab cô lập:

```bash
docker run -d --name rabbitmq-sequence-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Nếu cổng đã được sử dụng, đổi host port hoặc dùng broker lab hiện có theo chính sách nhóm. Không thay thế/dừng/xóa volume broker sản xuất hoặc của người khác. Credentials mẫu **không dùng cho production**.

Dependency Maven minh họa:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Ví dụ hướng đến Java client 5.x; dự án thực tế phải chọn release phù hợp với JDK và broker đang vận hành.

### 11.2. Mã Java đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;
import java.util.UUID;

public final class SequenceGapLab {
    private static final String ORDER_ID = "O-1001";
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queueName = "lab.sequence."
                + UUID.randomUUID().toString().substring(0, 8);

        try (Connection connection =
                     factory.newConnection("sequence-gap-lab");
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Queue hoàn toàn mới, classic không bật priority.
            Map<String, Object> queueArgs =
                    Map.of("x-queue-type", "classic");
            setup.queueDeclare(
                    queueName, true, false, false, queueArgs);

            publisher.confirmSelect();

            // Đây là thứ tự TEST CỐ Ý khác business version order;
            // không phải broker tự đảo thứ tự một channel tuần tự.
            List<Long> sentVersions = Arrays.asList(
                    1L, 3L, 2L, 2L, 5L, 4L, 6L);

            for (long version : sentVersions) {
                String eventId = "E-" + ORDER_ID + "-v" + version;
                String text = ORDER_ID + "|" + version + "|" + eventId;

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2) // persistent
                                .build();

                publisher.basicPublish(
                        "",                  // Default exchange
                        queueName,           // Routing key = queue
                        properties,
                        text.getBytes(StandardCharsets.UTF_8));
            }

            publisher.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

            int ready = consumer.queueDeclarePassive(queueName)
                    .getMessageCount();
            require(ready == sentVersions.size(),
                    "Queue must contain 7 messages before reading");

            VersionGate gate = new VersionGate();

            for (int i = 0; i < sentVersions.size(); i++) {
                GetResponse delivery =
                        consumer.basicGet(queueName, false);
                require(delivery != null,
                        "Expected message at index " + i);

                Event event = Event.decode(delivery);

                require(ORDER_ID.equals(event.orderId),
                        "Unknown ordering key: " + event.orderId);
                require(
                        Objects.equals(
                                event.eventId,
                                delivery.getProps().getMessageId()),
                        "Body eventId differs from AMQP messageId");

                gate.accept(event, delivery, consumer);
            }

            require(gate.pending.isEmpty(),
                    "No unresolved gap allowed in this lab");
            require(gate.lastApplied == 6L,
                    "Last applied version must be 6");
            require(
                    gate.applyOrder.equals(
                            Arrays.asList(1L, 2L, 3L, 4L, 5L, 6L)),
                    "Business apply order is incorrect");
            require(gate.duplicateCount == 1,
                    "Exactly one duplicate should be suppressed");
            require(gate.gapCount == 2,
                    "Two temporary gaps should be detected");

            // RPC trên cùng receiving channel sau các ACK frames.
            // getMessageCount chỉ đếm Ready, không đếm Unacked.
            int finalReady = consumer
                    .queueDeclarePassive(queueName)
                    .getMessageCount();
            require(finalReady == 0, "Expected Ready=0");

            System.out.println("Received: " + sentVersions);
            System.out.println("Applied:  " + gate.applyOrder);
            System.out.println("Gaps:     " + gate.gapCount);
            System.out.println("Duplicates ignored: "
                    + gate.duplicateCount);
            System.out.println("PASS: versions applied in order");
            System.out.println("Queue to clean up: " + queueName);

            // Durable queue vẫn tồn tại sau khi connection đóng.
            // Chỉ xóa queue có đúng tên vừa in khi đã ghi kết quả.
        }
    }

    private static final class Event {
        final String orderId;
        final long version;
        final String eventId;

        Event(String orderId, long version, String eventId) {
            this.orderId = orderId;
            this.version = version;
            this.eventId = eventId;
        }

        static Event decode(GetResponse delivery) {
            String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            String[] parts = text.split("\\|", -1);

            if (parts.length != 3) {
                throw new IllegalArgumentException(
                        "Invalid event body: " + text);
            }
            return new Event(
                    parts[0],
                    Long.parseLong(parts[1]),
                    parts[2]);
        }
    }

    private static final class Held {
        final Event event;
        final GetResponse delivery;

        Held(Event event, GetResponse delivery) {
            this.event = event;
            this.delivery = delivery;
        }
    }

    private static final class VersionGate {
        long lastApplied = 0;
        int gapCount = 0;
        int duplicateCount = 0;

        final List<Long> applyOrder = new ArrayList<>();
        final Map<Long, String> appliedIds = new HashMap<>();
        final NavigableMap<Long, Held> pending = new TreeMap<>();

        void accept(
                Event event, GetResponse delivery, Channel channel)
                throws Exception {

            if (event.version <= lastApplied) {
                String appliedId = appliedIds.get(event.version);
                require(Objects.equals(appliedId, event.eventId),
                        "Conflicting event for version "
                                + event.version);

                duplicateCount++;
                channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(),
                        false);
                System.out.println("DUPLICATE v" + event.version);
                return;
            }

            if (event.version > lastApplied + 1) {
                Held prior = pending.putIfAbsent(
                        event.version, new Held(event, delivery));
                require(prior == null,
                        "Second pending event with same version");

                // KHÔNG ACK message này: mới chỉ ở RAM.
                gapCount++;
                System.out.println("GAP on v" + event.version
                        + "; waiting for v" + (lastApplied + 1));
                return;
            }

            applyAndAck(event, delivery, channel);

            // Sau khi áp v2, thử drain v3 đã giữ trước đó.
            // Sau khi áp v4, thử drain v5.
            while (pending.containsKey(lastApplied + 1)) {
                Held next = pending.remove(lastApplied + 1);
                applyAndAck(next.event, next.delivery, channel);
            }
        }

        private void applyAndAck(
                Event event, GetResponse delivery, Channel channel)
                throws Exception {

            require(event.version == lastApplied + 1,
                    "Cannot apply non-consecutive version");

            // CHỈ MÔ PHỎNG business effect in-memory trong lab.
            // Production: DB commit version + side effect trước ACK.
            applyOrder.add(event.version);
            appliedIds.put(event.version, event.eventId);
            lastApplied = event.version;

            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            System.out.println("APPLY v" + event.version);
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

### 11.3. Kết quả dự kiến

```text
APPLY v1
GAP on v3; waiting for v2
APPLY v2
APPLY v3
DUPLICATE v2
GAP on v5; waiting for v4
APPLY v4
APPLY v5
APPLY v6
Received: [1, 3, 2, 2, 5, 4, 6]
Applied:  [1, 2, 3, 4, 5, 6]
Gaps:     2
Duplicates ignored: 1
PASS: versions applied in order
```

Nếu có consumer khác hoặc queue policy làm thay đổi thông điệp, bài lab có thể không đạt giả định. Mỗi lần chạy dùng queue có suffix ngẫu nhiên để tránh ảnh hưởng dữ liệu cũ.

### 11.4. Tại sao có thể ACK v3 sau v2 dù v3 nhận trước?

Delivery tags có thể là `tag=2` cho v3 và `tag=3` cho v2. Consumer **không bắt buộc ACK theo thứ tự tag**. Nó có thể xử lý v2 rồi v3 và ACK riêng:

```java
channel.basicAck(tagOfV2, false);
channel.basicAck(tagOfV3, false);
```

`multiple=false` đảm bảo chỉ ACK delivery đã xử lý. **Không** dùng `basicAck(tagOfV2,true)` để ACK mọi tag thấp hơn vì có thể vô tình ACK v3 trước khi business effect hoàn tất.

### 11.5. Nếu chỉ nhận v1 rồi v3 mãi mãi?

Trong Java lab, v3 vẫn Unacked và nằm trong RAM; khi channel/connection đóng, RabbitMQ có thể redeliver. Nhưng nếu consumer giữ channel mở vô hạn, nó có thể bị acknowledgement timeout và ảnh hưởng khả năng xử lý.

Đó là lý do **production không nên đợi mãi trong Map**. Dùng durable inbox với gap timeout, hoặc retry queue có delay và chính sách rõ ràng.

### 11.6. Những giới hạn của chương trình

- `basicGet` dùng để quan sát một queue đứng yên; RabbitMQ khuyên dùng **push consumers** cho production strict ordering.
- Chương trình cố ý gửi lệch thứ tự; nó **không mô phỏng đầy đủ** nhiều producer channels hoặc network race.
- Mô hình business effect ở đây chỉ là `List<Long>`/`Map` trong memory; không chứng minh durability sau JVM crash.
- Chỉ có **một ordering key**. Production cần state riêng theo `tenantId + aggregateId`.
- Queue durable và persistent message giúp lab minh họa properties, nhưng đầy đủ độ bền cần publisher confirms, broker/queue settings và failure model phù hợp.
- `queueDeclarePassive(...).getMessageCount()` chỉ đếm **Ready**, không phải business commits hay mọi Unacked.
- Quản lý channel/connection và pending redeliveries cần được bổ sung khi xây consumer thực.

## 12. Spring AMQP: ingest bền và kiểm tra sequence

Một listener Spring tốt cho công việc quan trọng có thể chia thành hai bước:

1. **Ingest:** đọc, validate envelope, lưu vào durable inbox trong DB transaction; ACK RabbitMQ khi lưu bền thành công.
2. **Apply:** worker riêng đọc inbox, apply các version liên tiếp với row lock/unique constraint; cập nhật projection và trạng thái inbox trong transaction.

### 12.1. Cấu hình listener mẫu

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password từ SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Các consumer có thể nhận các version của cùng key song song; **DB transaction/locking** chịu trách nhiệm phân giải race khi ghi inbox và áp version. `concurrency=2` không tự bảo đảm xử lý đúng business order.

### 12.2. Listener ghi inbox rồi ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedEventInboxListener {
    private final OrderedInboxService inbox;

    public OrderedEventInboxListener(OrderedInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Service phải dùng DB transaction bền, validate
            // eventId / ordering key / version / schema.
            // Trả về chỉ khi transaction đã commit thành công.
            inbox.persistValidatedEvent(message.getBody());

        } catch (InvalidEventEnvelopeException invalid) {
            // Payload không thể sửa bằng retry; yêu cầu DLQ.
            channel.basicReject(tag, false);
            return;

        } catch (RuntimeException infrastructureFailure) {
            // Ví dụ này giả định orders.work có retry/DLX
            // được cấu hình: requeue=false chuyển tới DLX.
            // Nếu không có DLX, message có thể bị discard.
            channel.basicNack(tag, false, false);
            return;
        }

        // ĐÃ LƯU BỀN VÀO INBOX, không chỉ vào Map/Executor RAM.
        channel.basicAck(tag, false);
    }
}
```

`OrderedInboxService` và `InvalidEventEnvelopeException` là **thành phần ứng dụng phải tự triển khai**. Lời gọi `persistValidatedEvent` phải commit transaction trước khi trở về.

Nếu cần retry khi database outage, phải có **DLX/retry routing thực sự**, không dùng `requeue=false` mà quên khai báo DLX. Một listener thường cũng cần chính sách dành riêng cho **CONFLICT**, tách khỏi schema invalid và lỗi tạm thời.

**Lưu ý code:** exception xảy ra khi gửi `basicAck` không được đưa vào `catch` rồi NACK lại cùng delivery; việc ACK có thể đã tới broker, outcome có thể UNKNOWN. Code mẫu tách lệnh ACK khỏi `try` nghiệp vụ nhằm tránh double acknowledgement.

### 12.3. Chuyển trạng thái ngay trong inbox transaction

Pseudocode cho service apply:

```java
@Transactional
public int applyContiguous(String tenantId, String orderId) {
    // 1. SELECT projection FOR UPDATE theo (tenantId, orderId)
    ProjectionState state = repository.lockProjection(tenantId, orderId);

    int processed = 0;
    while (processed < 50) {
        long next = state.lastAppliedVersion() + 1;
        InboxEvent event =
                inboxRepository.findReceived(tenantId, orderId, next);

        if (event == null) {
            break;
        }

        domainService.apply(event); // DB side effect trong cùng tx
        inboxRepository.markApplied(event.eventId());
        repository.advanceVersion(tenantId, orderId, next);

        state = state.withLastAppliedVersion(next);
        processed++;
    }
    return processed;
}
```

**Đây là pseudocode phụ thuộc domain.** `ProjectionState`, `InboxEvent` và repository APIs không được định nghĩa trong ví dụ; application phải cài đặt. Khi nhiều pods chạy, row lock/CAS bảo đảm **chỉ một** worker apply một version trong cùng aggregate, không chỉ dùng synchronized trong JVM.

Nếu batch 50 events có transaction quá dài, giảm batch size và commit từng đoạn contiguous. Phải đo lock duration, DB log growth và throughput.

### 12.4. Spring AUTO có thay thế kiểm tra sequence không?

Không. Spring `AcknowledgeMode.AUTO` có thể ACK khi listener method return thành công; nó **không kiểm tra business version** giúp bạn.

Nếu listener chỉ `executor.submit(event)` rồi return, AUTO có thể ACK **trước khi task async hoàn tất**. Dùng listener async return có cơ chế ACK đúng version Spring, hoặc thiết kế durable inbox như trên.

### 12.5. Lưu vào inbox rồi ACK có làm giảm bảo đảm không?

Nó chuyển ranh giới trách nhiệm:

```text
RabbitMQ chịu trách nhiệm giao event tới inbox writer.
Inbox DB chịu trách nhiệm giữ và apply event về sau.
Business projection cuối cùng phải theo đúng version.
```

Nếu inbox đã commit và RabbitMQ ACK được xử lý, message có thể biến mất khỏi queue **trước khi side effect hoàn tất** — điều này **đúng theo thiết kế** khi inbox bền và có worker/monitor/retry để xử lý tiếp. Ngược lại, nếu inbox bị purge mà không có backup, end-to-end guarantee đã bị phá.

## 13. Nhiều consumers, prefetch và Single Active Consumer

### 13.1. Prefetch không phải sequence check

`prefetch=1` giới hạn delivery Unacked trên **mỗi consumer**, không định nghĩa aggregateVersion. Nếu có bốn consumer, vẫn có bốn events đang xử lý đồng thời, có thể thuộc cùng key.

```text
Consumer A: O-1001/v2
Consumer B: O-1001/v3
Consumer C: O-1002/v1

DB last(O-1001)=1
=> chỉ v2 có thể apply; v3 phải chờ.
```

### 13.2. Single Active Consumer giúp giảm reorder ở downstream

Một queue có `x-single-active-consumer=true` chỉ cho một consumer active nhận message trong một thời điểm; standby nhận vai trò khi active rời.

```java
Map<String, Object> args = Map.of(
        "x-queue-type", "classic",
        "x-single-active-consumer", true);

channel.queueDeclare(
        "orders.shard.0", true, false, false, args);
```

Nếu handler active xử lý tuần tự, SAC giúp bảo toàn thứ tự xử lý theo **enqueue order**. Nhưng nó **không sửa** v3 đã enqueue trước v2 từ nhiều publisher channels. Vì thế vẫn cần aggregate version.

Khi active consumer chết, Unacked deliveries có thể redeliver; eventId/idempotency vẫn cần thiết.

### 13.3. Prefetch=1 và gap có thể gây chặn

Nếu queue enqueue v3 rồi v2, một consumer với prefetch=1 nhận v3:

- Nếu handler chỉ **giữ Unacked và chờ v2**, broker có thể chưa cấp v2 tới consumer đó.
- Nếu handler **requeue v3 ngay**, có nguy cơ hot loop hoặc lặp giao lại v3.
- Nếu handler **lưu v3 vào durable inbox rồi ACK**, broker có thể giao v2 và inbox worker xử lý theo version.

Đây là một lý do thực tế để tách **ingest** khỏi **apply** khi nguồn publish có thể out-of-order.

## 14. Partition-by-key: giữ thứ tự theo aggregate mà vẫn song song

Không phải mọi business events đều cần một global sequence. Thường chỉ cần mỗi `orderId` hoặc `accountId` nhất quán.

### 14.1. Shard theo aggregateId

Ví dụ:

```text
stableHash("O-1001") mod 4 → shard.2
stableHash("O-1002") mod 4 → shard.0
stableHash("O-1003") mod 4 → shard.2

orders.shard.0 → consumer group / SAC
orders.shard.1 → consumer group / SAC
orders.shard.2 → consumer group / SAC
orders.shard.3 → consumer group / SAC
```

Cùng aggregate nên giữ trong cùng shard khi version/routing epoch không đổi. Các aggregate độc lập có thể xử lý song song ở nhiều shards.

RabbitMQ 4.4 hỗ trợ `x-modulus-hash` exchange type tích hợp; việc thay số shard/bindings có thể thay đổi mapping của keys, nên cần migration. Không nhầm nó với Consistent Hash Exchange plugin. <https://www.rabbitmq.com/docs/modulus-hash-exchange>

### 14.2. Sharding không thay việc cấp version đúng nguồn

Giả sử v3 được publish trước v2 vào **cùng shard** vì hai relay threads chạy song song. Queue có thể enqueue v3 trước v2. SAC có thể bảo toàn thứ tự này, tức **vẫn sai business order**.

Để tránh, bạn cần một ordered relay theo aggregate, hoặc consumer version gate như bài này.

### 14.3. Đổi số shard là sự kiện cần kiểm soát

Nếu v2 còn ở old shard nhưng v3 đã được route sang new shard, hai consumers có thể xử lý version cùng aggregate đồng thời.

Cần:

1. Đánh dấu routing epoch/version.
2. Drain hoặc đảm bảo old shard đã hoàn tất cho affected keys.
3. Phát new versions theo routing epoch mới có kiểm soát.
4. Tại consumer, validate version/idempotency trong nguồn bền.
5. Có rollback plan khi mapping mới tạo gap hàng loạt.

Không coi `hash(aggregateId) mod N` là stable nếu `N` thay đổi.

## 15. Retry, dead-letter và poison messages khi thiếu version

### 15.1. Gap tạm thời

v3 đến trước v2 vì producer v2 đang retry. Nếu v2 cuối cùng đến, inbox worker có thể drain và tiếp tục.

Phản ứng:

- Ghi `gapDetectedAt` và expected version.
- Tiếp tục nhận/giữ bền message gap.
- Khi v2 đến, xử lý v2 rồi v3.
- Xóa cảnh báo nếu gap hết trong SLO.
- Không retry nóng v3 qua queue chính.

### 15.2. Gap vĩnh viễn

v2 không bao giờ đến vì producer lỗi, outbox bị bỏ, TTL hết hạn hoặc payload bị DLQ.

Khi gap age vượt ngưỡng:

- Kiểm tra outbox của producer và publish-confirm outcome.
- Kiểm tra queue retention, DLX/DLQ, overflow và topology.
- Xác minh v2 có thực sự tồn tại trong source-of-truth.
- Chạy replay **đúng logical eventId/version** nếu có nguồn bền.
- Nếu v2 chưa từng được tạo theo contract, sửa nguồn hoặc tạo **quy tắc reconciliation** có audit; không tự chế một event giả v2.
- Không “nhảy” lastApplied từ 1 lên 3 chỉ để queue xanh.

### 15.3. Payload sai schema khác GAP

Nếu v2 có mặt nhưng không parse được, v3 sẽ bị gap cho tới khi xử lý v2 hoặc có quyết định nghiệp vụ thay thế.

Cần tách hai incident:

- **INVALID_SCHEMA:** message v2 không hợp lệ → quarantine, sửa producer/replay theo policy.
- **GAP:** v3 hợp lệ nhưng đang thiếu v2 → pending, alert theo age.
- **CONFLICT:** hai event cạnh tranh cùng version → điều tra dữ liệu.
- **DEPENDENCY_FAILURE:** DB/API lỗi tạm thời → retry có delay/backoff.

Không được coi cả bốn trường hợp là `basicNack(requeue=true)` vô hạn.

### 15.4. Quorum delivery-limit không giải quyết ordering

Quorum queue có cơ chế xử lý poison message/delivery-limit. **Từ RabbitMQ 4.3**, `basic.reject(requeue=true)` báo failed processing để tăng bộ đếm tương ứng, còn `basic.nack(requeue=true)` không tăng failure count theo semantics mới. Cơ chế này **không tự phát minh v2 đang thiếu**.

Nếu liên tục reject/requeue một v3 gap, nó có thể bị đưa vào DLQ/loại bỏ khi quá giới hạn, khiến ordering càng khó phục hồi. Nên có chính sách gap tách biệt khỏi lỗi xử lý thật sự. <https://www.rabbitmq.com/docs/quorum-queues>

## 16. Kiểm thử có kiểm soát: ma trận tình huống

| ID | Input / fault | Kỳ vọng phân loại | Oracle |
|---|---|---|---|
| **S-01** | `1,2,3` cùng key | NEXT ×3 | Applied `1,2,3` |
| **S-02** | `1,3,2` | GAP v3, rồi drain | Applied `1,2,3` |
| **S-03** | `1,2,2,3`, cùng eventId v2 | Duplicate | V2 chỉ có 1 business effect |
| **S-04** | `1,3,4`, thiếu v2 lâu dài | GAP chưa giải quyết | lastApplied vẫn 1, pending giữ bền |
| **S-05** | v2 và v2' cùng version nhưng khác eventId | CONFLICT | Không silently ACK như duplicate |
| **S-06** | Consumer chết sau inbox COMMIT trước ACK | Redelivery | Inbox có 1 logical row, ACK được lần sau |
| **S-07** | Consumer chết trước inbox COMMIT | Delivery chưa xử lý | Broker có thể redeliver, không mất event |
| **S-08** | Publisher retry v2 sau confirm mất | Hai publish attempts | Một business effect theo eventId/version |
| **S-09** | Hai consumers nhận v2,v3 cùng lúc | Contention/race | DB chỉ commit contiguous version |
| **S-10** | Prefetch=1, v3 đến trước v2 | Có thể chặn nếu chỉ giữ Unacked | Durable inbox hoặc retry có delay |
| **S-11** | Event v3 priority cao hơn v2 | Delivery out-of-order | Version gate chống ghi lùi |
| **S-12** | v2 trong DLQ, v3 trong inbox | Gap không tự hết | Alert, replay/triage đúng nguồn |
| **S-13** | Subscription lọc v2 chủ đích | Version gap theo global aggregate | Cần per-subscription sequence contract |
| **S-14** | Hai aggregate A/B xen kẽ | Không có global gap | State riêng theo key |
| **S-15** | Rebalance key sang shard khác | Có thể xử lý song song ngược version | Migration + version check |
| **S-16** | Consumer đã áp v3, nhận v2 khác eventId | Stale/conflict | Không ghi lùi projection |
| **S-17** | Event version 0 hoặc âm | Invalid envelope | Reject/quarantine |
| **S-18** | Queue TTL xóa v2 trước khi apply | Gap kéo dài | Retention alert + source replay |
| **S-19** | ACK mất sau DB commit | Redelivery | Idempotency, no duplicate effect |
| **S-20** | External payment API timeout | Outcome không rõ | External idempotency key/compensation |

### 16.1. Oracle đo đúng cái gì?

Không chỉ assert RabbitMQ queue Ready=0. Một queue rỗng có thể do message đã ACK, bị discard, hết TTL hoặc đi DLQ.

Một oracle có ý nghĩa:

```text
For ordering key O-1001:
  sourceCommittedVersions = [1,2,3,4,5,6]
  inboxReceivedEventIds   = all expected logical IDs
  appliedVersions         = [1,2,3,4,5,6]
  lastAppliedVersion      = 6
  duplicateEffects        = 0
  unresolvedGaps          = 0 after convergence
```

Nếu chỉ có `appliedVersions=[1,3,2]` nhưng final state tình cờ đúng, test vẫn phải FAIL khi contract yêu cầu **thứ tự side effect**.

### 16.2. Fail-injection đúng boundary

Muốn test S-06: cần hook **sau khi inbox DB COMMIT và trước consumer ACK**. Không chỉ `sleep(100)` rồi kill process ngẫu nhiên; test có thể dừng ở điểm khác.

Muốn test S-09: chạy hai consumers thực sự, dùng barrier để họ cùng đọc/claim version của cùng key, kiểm tra row lock/CAS và unique constraints.

Muốn test S-04: đừng “đợi mãi”; đặt deadline và assert alert/pending state, rồi hồi phục bằng version v2 để thấy drain.

## 17. Quan sát, cảnh báo và runbook

### 17.1. Những metric cần có

| Metric gợi ý | Ý nghĩa |
|---|---|
| `sequence_gap_detected_total` | Số gap mới được ghi nhận |
| `sequence_gap_pending_keys` | Số ordering keys còn thiếu version |
| `sequence_gap_oldest_age_seconds` | Gap lâu nhất còn mở |
| `sequence_duplicate_suppressed_total` | Số duplicate không lặp effect |
| `sequence_conflict_total` | Cùng key/version nhưng khác identity |
| `sequence_out_of_order_received_total` | Số incoming version vượt last+1 |
| `inbox_received_total` / `inbox_applied_total` | Ingest so với apply |
| `inbox_pending_messages` | Tổng event đang đợi apply |
| `inbox_storage_bytes` | Chi phí lưu pending |
| `publisher_confirm_unknown_total` | Sự kiện outcome publish chưa rõ |
| `consumer_redelivery_total` | Delivery lại do ACK mất/connection close |
| `dlq_messages_ready` | Events bị reject hoặc expired |
| `business_version_cas_conflict_total` | Race bị DB phát hiện |
| `outbox_oldest_unsent_age_seconds` | Producer có giữ event cũ không |
| `processing_latency_seconds` | Latency ingest và apply tách riêng |

Đây là **tên metric gợi ý để ứng dụng instrument**, không khẳng định RabbitMQ exporter có sẵn nguyên tên này. Không đưa `aggregateId`/`eventId` vào Prometheus labels vì cardinality cao; lưu chúng trong structured logs/traces có kiểm soát.

### 17.2. Log một gap cần những trường nào?

```json
{
  "scenario": "sequence_gap",
  "consumer": "order-projector",
  "tenantId": "tenant-a",
  "aggregateId": "O-1001",
  "lastAppliedVersion": 1,
  "expectedVersion": 2,
  "incomingVersion": 3,
  "eventId": "evt-order-1001-v3",
  "publisherAttemptId": "publish-204",
  "queue": "orders.work",
  "redelivered": false,
  "action": "persisted_to_inbox"
}
```

Không log toàn bộ payload chứa PII/secrets. Đồng hồ chỉ giúp điều tra, không thay thế sequence để so sánh.

### 17.3. Runbook khi gap kéo dài

1. **Khoanh phạm vi:** tenant, aggregateId, expectedVersion và consumer subscription.
2. **Kiểm nguồn:** aggregate state, outbox rows v2/v3, producer transaction/version allocation.
3. **Kiểm đường publish:** confirms/returns, routing key, alternate exchange, queue bindings.
4. **Kiểm broker:** Ready/Unacked, DLX/DLQ, TTL/overflow, quorum availability, connection errors.
5. **Kiểm consumer:** inbox row tồn tại chưa, version lock/CAS, poison event, manual ACK/timeout.
6. **Xác định thiếu thật hay chỉ chậm:** v2 có thể ở retry queue hoặc đang được handler khác xử lý.
7. **Phục hồi có audit:** replay v2 với eventId/version chuẩn hoặc quyết định reconciliation được phê duyệt.
8. **Drain và xác minh:** appliedVersion tăng liên tiếp, business invariant đúng, pending gap giải quyết.
9. **Ghi nguyên nhân gốc:** double version assignment, lost outbox row, routing migration hay retention.
10. **Đặt regression test:** biến incident thành S-xx có fault boundary rõ ràng.

**Không sửa trực tiếp `lastAppliedVersion=3`** để “bỏ qua lỗi” nếu chưa xác định tác động nghiệp vụ của v2; đó có thể khiến projection sai vĩnh viễn.

## 18. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Delivery tag tăng dần chính là business sequence” | Delivery tag theo receiving channel và lần giao, không bền |
| “Publisher seq=5 nghĩa đây là version 5 của order” | Publisher sequence theo publishing channel |
| “Cùng messageId thì RabbitMQ tự dedup” | Hai publish attempts cùng messageId vẫn có thể vào queue |
| “Timestamp sớm hơn thì message phải xử lý trước” | Clock skew/network/scheduler không tạo causal ordering |
| “Queue FIFO giải quyết mọi producer concurrency” | Multi-channel interleaving vẫn tồn tại |
| “SAC biết v2 phải trước v3” | SAC chỉ giảm concurrency downstream, không hiểu domain version |
| “Prefetch=1 đảm bảo hết gap” | Có thể chặn v2 nếu đang giữ Unacked v3 |
| “ACK sau put vào HashMap là đủ” | JVM chết làm mất dữ liệu đã ACK |
| “GAP luôn nghĩa message bị RabbitMQ mất” | Nó có thể đang ở outbox, retry, Unacked hoặc đang xử lý |
| “Đợi v2 mãi là an toàn” | Có ack timeout, backlog, RAM và liveness failure |
| “Duplicate version luôn có thể ACK ngay” | Cần xác minh eventId/hash, phát hiện conflict |
| “Một mutex trong JVM đủ cho 10 pods” | Cần DB lock/CAS hoặc partition ownership |
| “Outbox tự giữ đúng version order” | Relay nhiều workers có thể publish lệch thứ tự |
| “Requeue nóng sẽ sửa gap nhanh” | Có thể thành retry storm/poison message |
| “ACK event nghĩa projection đã update” | Với durable inbox, ACK chỉ chứng minh handoff đã commit |
| “Version v3 thấy được thì last có thể nhảy lên 3” | Chỉ tăng khi tất cả version bắt buộc trước đó đã áp dụng |
| “Queue Ready=0 nghĩa hệ thống hoàn tất” | Unacked, inbox pending và DLQ vẫn có thể chứa công việc |

## 19. Bài tập thực hành và đáp án gợi ý

### Bài A — Phân loại chuỗi

`last=4`. Lần lượt nhận `v7, v5, v6, v6, v8`. Hãy ghi trạng thái sau mỗi bước nếu consumer lưu bền gap và áp contiguous versions.

**Đáp án:**

- v7 → GAP, pending v7, last=4.
- v5 → APPLY, last=5, pending v7.
- v6 → APPLY, rồi drain v7, last=7.
- v6 duplicate/stale → không lặp side effect.
- v8 → APPLY, last=8.

### Bài B — Hai orders xen kẽ

Input:

```text
O-A/v1, O-B/v2, O-A/v3, O-B/v1, O-A/v2
```

Cả hai keys ban đầu `last=0`. Hãy viết apply order **theo từng key**.

**Đáp án:** O-A áp 1, sau khi v2 đến drain 2 rồi 3; O-B giữ v2, khi v1 đến áp 1 rồi 2. Không có một global lastVersion.

### Bài C — Vì sao giữ Unacked có thể bế tắc?

Queue enqueue `v3,v2`. Một consumer `prefetch=1` giữ v3 Unacked và chờ v2. Vì sao v2 có thể không được giao? Đề xuất hai cách tránh: durable inbox rồi ACK, hoặc retry có delay và timeout đủ rõ.

### Bài D — Same version, different event

Hai event `E-A` và `E-B` đều là `O-42/version=5`, nhưng payload khác nhau. Tại sao không được dùng mỗi điều kiện `v<=last` để bỏ qua E-B khi E-A đã áp? Thiết kế unique constraint/audit để phát hiện.

### Bài E — Crash giữa các mốc

Một listener ghi inbox v3 thành công, sau đó connection chết trước `basicAck`. Broker redeliver v3. Cần assert điều gì?

**Gợi ý:** inbox có một logical row cho eventId; duplicate được đối chiếu identity; ACK lại sau xác minh; business effect không lặp.

### Bài F — ACK quá sớm

So sánh:

```java
// Sai khi chỉ lưu RAM:
pending.put(version, message);
channel.basicAck(tag, false);

// Đúng khi chuyển trách nhiệm bền:
inboxService.persistAndCommit(message);
channel.basicAck(tag, false);
```

Nêu failure window của mỗi phương án khi JVM chết sau ACK.

### Bài G — SQL concurrency

Hai pods cùng xử lý v5 của O-1001. Mỗi pod đọc `last=4`. Tại sao cả hai không được commit side effect? Viết phương án dùng `SELECT ... FOR UPDATE` hoặc `UPDATE ... WHERE last=4` với kiểm row count.

### Bài H — Producer sequence và publisher confirm

Một channel publisher có sequence=6; một consumer nhận delivery tag=27; event trong payload có aggregateVersion=3. Trong ba con số, cái nào được lưu làm version của order? Vì sao?

**Đáp án:** 3 (nếu được cấp phát hợp lệ ở business source); 6 và 27 chỉ có phạm vi giao thức/channel.

### Bài I — Thay số shard

Một aggregate có v2 ở shard cũ, v3 ở shard mới sau khi tăng số queues. Cần cơ chế nào để không apply v3 trước v2? Liệt kê thay đổi ở routing, relay và consumer gate.

### Bài J — Mất version thật sự

Outbox producer có v1,v3 nhưng không có v2. Consumer treo gap lâu. Có nên tự tạo một event `NO_OP/v2` để tiến lên? **Không**, trừ khi domain contract/chủ sở hữu hệ thống quy định reconciliation chính thức, có audit và đã đánh giá side effects. Trình bày quy trình điều tra.

### Bài K — Thiết kế một test tự động

Viết integration test:

1. Tạo queue mới và publisher confirm mode.
2. Publish `1,3,2,2,5,4,6`.
3. Ghi các transitions NEXT/GAP/DUPLICATE.
4. Assert applied versions luôn liên tiếp từ 1 đến 6.
5. Lặp với crash sau inbox commit trước ACK.
6. Ghi rõ test chỉ chứng minh business ordering trong failure model được dựng, không chứng minh multi-node quorum failover nếu lab chỉ có một broker.

## 20. Checklist production

- [ ] Có tài liệu giải thích **ordering key** và **sequence contract** của từng event family.
- [ ] Sequence được cấp phát atomically khi business state commit, không từ đồng hồ hoặc counter theo pod.
- [ ] `eventId` ổn định qua retries; không tạo eventId mới cho cùng logical event.
- [ ] Có unique constraint cho eventId và `(subscription,orderingKey,version)` phù hợp.
- [ ] Message envelope có `aggregateId`, `aggregateVersion`, `schemaVersion` và loại sự kiện.
- [ ] Consumer validate version dương, key hợp lệ và event identity/hash.
- [ ] NEXT chỉ apply khi version ngay sau lastApplied; state advance sau DB commit.
- [ ] STALE/DUPLICATE không lặp side effect; CONFLICT không bị ACK im lặng.
- [ ] GAP được lưu bền hoặc retry có giới hạn; không ACK khi chỉ giữ trong RAM.
- [ ] Không giữ delivery Unacked mãi; có deadline, prefetch/ack timeout và liveness policy.
- [ ] Durable inbox commit trước RabbitMQ ACK nếu dùng handoff.
- [ ] Inbox worker có lock/CAS theo aggregate khi chạy nhiều pods.
- [ ] Projection update, processed marker và inbox APPLIED được commit atomically khi cùng DB.
- [ ] External side effects có idempotency key hoặc outbox riêng.
- [ ] Outbox relay không vô tình phát version ngược do parallel claiming.
- [ ] Có xử lý publisher timeout/UNKNOWN, confirm ACK và mandatory returns.
- [ ] Requeue/DLX/retry không tạo hot loop hoặc discard version cần thiết.
- [ ] Single Active Consumer/prefetch chỉ được dùng trong đúng phạm vi; không thay version gate.
- [ ] Shard mapping ổn định; đổi số shard có migration và regression tests.
- [ ] Metrics đo gap count/age, inbox pending, duplicate, conflicts, applied versions.
- [ ] Runbook cho gap vĩnh viễn, poison message, retry và replay có audit.
- [ ] Test fault injection sau inbox commit trước consumer ACK.
- [ ] Test multiple consumers/instances với DB locking thật.
- [ ] Không dùng queue production hoặc phá cluster để thử ACK/network failures.
- [ ] Không lưu passwords/payload nhạy cảm trong logs; metrics không label eventId/aggregateId.

## 21. Tổng kết và tài liệu tham khảo

**Sáu kết luận quan trọng:**

1. **Sequence number trong bài này là version nghiệp vụ theo aggregate**, không phải publisher-confirm sequence, delivery tag hay timestamp. Các con số giao thức có phạm vi channel và mục đích khác.
2. **Bộ kiểm tra cần phân loại NEXT, DUPLICATE/STALE, GAP và CONFLICT.** Chỉ apply version tiếp theo sau lastApplied đã commit; gap không được tự “nhảy qua”.
3. **Out-of-order không nhất thiết do RabbitMQ lỗi.** Nhiều producer channels, competing consumers, priority, redelivery và publisher retry đều có thể thay đổi thứ tự quan sát.
4. **ACK chỉ sau khi đã thực hiện business commit hoặc durable handoff.** ACK một gap đang giữ trong RAM có thể làm mất dữ liệu; durable inbox là giải pháp tốt khi gap kéo dài.
5. **Outbox, partition-by-key và Single Active Consumer giúp giảm reorder**, nhưng vẫn phải cấp version đúng nguồn và kiểm soát concurrency ở database/consumer.
6. **Kiểm thử phải chứng minh thứ tự business effects**, không chỉ nhìn queue Ready hay thứ tự callback. Cần test duplicate, missing version, crash, reconnection và gap timeout.

Tài liệu chính thức cần đối chiếu theo RabbitMQ/Spring AMQP version đang dùng:

1. [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): per-channel enqueue ordering, interleaving multi-channel, priority, multiple consumers, requeue và Single Active Consumer.
2. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): thứ tự và requeue semantics trong AMQP 0.9.1.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher sequence, consumer delivery tags, ACK, NACK, redelivery và độ tin cậy.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread-safety, confirms, consumer callbacks và recovery.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, prefetch và acknowledgement timeout.
6. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery Unacked và nguy cơ head-of-line blocking.
7. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, delivery limit, retry và failure semantics.
8. [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream offsets, replay và ordering trong append-only log.
9. [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange): partition-by-key với `x-modulus-hash`.
10. [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener configuration, manual/AUTO ack và dispatch.
11. [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK sau khi xử lý bất đồng bộ hoàn tất.
12. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): giao dịch AMQP, synchronization với DB và các giới hạn.
13. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, mandatory returns và gửi qua channels.

Khi gắn **aggregateVersion** từ nguồn tin cậy và xây consumer có **version gate**, bạn biến “thông điệp đôi khi đến sai thứ tự” thành các trạng thái xử lý có thể đo, kiểm thử và phục hồi. Điều quan trọng không phải buộc mọi RabbitMQ message trong hệ thống có một global order, mà là **giữ đúng thứ tự tác động nghiệp vụ cho từng key**, phát hiện thiếu phiên bản sớm và không đánh đổi an toàn dữ liệu để làm cho queue trông như đã hết việc.
