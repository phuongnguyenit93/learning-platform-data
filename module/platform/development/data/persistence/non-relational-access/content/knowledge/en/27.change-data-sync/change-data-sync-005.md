# Xử lý thay đổi trùng lặp và duy trì tác vụ nhận có tính idempotent

## 1. Một sự kiện được nhận hai lần: lỗi hay hành vi bình thường?

Giả sử dịch vụ Java quản lý đơn hàng lưu trạng thái `PAID` trong MongoDB, đồng thời tạo sự kiện `OrderPaid` trong outbox. Một consumer nhận sự kiện và cập nhật read model Redis/Cassandra/Neo4j. Nó đã ghi thành công nhưng **crash trước khi ACK** cho broker. Sau khi khởi động lại, broker giao lại **chính sự kiện đó**.

~~~text
10:00:01  MongoDB Order O-42 v8: PAID; outbox e-42 commit
10:00:02  Broker giao e-42 cho consumer
10:00:03  Consumer ghi Cassandra timeline thành công
10:00:04  JVM crash trước ACK
10:00:05  Broker giao lại e-42 cho consumer khác
10:00:06  Nếu handler INSERT/tăng counter mù → sai dữ liệu
~~~

Nếu consumer **chỉ cập nhật một bản ghi theo stable key**, lần thứ hai có thể là một lần ghi không gây thay đổi ý nghĩa. Nhưng nếu nó **tăng counter**, **tạo node không có unique identity**, **ghi hai event mới với ID ngẫu nhiên**, hoặc **gửi email/thanh toán**, cùng một sự kiện có thể tạo hai hiệu ứng nghiệp vụ.

**Idempotent consumer** là consumer mà việc xử lý lại **cùng một thay đổi hợp lệ** không tạo thêm hiệu ứng sai, kể cả khi broker redeliver, chương trình retry, mất ACK hoặc nhiều workers cạnh tranh. Idempotency không có nghĩa hệ thống chỉ nhận sự kiện một lần; nó có nghĩa **nhiều lần nhận không làm sai kết quả mong muốn**.

Bài thuộc chương **Thay đổi và đồng bộ** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**: học cách ứng dụng Java truy cập và đồng bộ các mô hình NoSQL (MongoDB document, Redis key–value, Cassandra wide-column, Neo4j graph), đồng thời cân nhắc driver, đọc/ghi, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung tập trung vào **xử lý trùng lặp, ordering, checkpoint và tính đúng của các bản chiếu dữ liệu**, không giả định một API có thể tự thực thi exactly-once xuyên các kho.

### Kết quả học tập

Sau bài này, người học có thể:

- Giải thích **at-most-once, at-least-once** và vì sao **exactly-once business effect** không tự xuất hiện từ broker.
- Xây event contract có `eventId`, `aggregateId`, `aggregateVersion`, `schemaVersion` và định danh tenant rõ.
- Chọn **stable key, conditional write, version guard, inbox/receipt** hoặc xử lý theo snapshot cho từng loại projection.
- Đặt **đánh dấu đã xử lý và hiệu ứng ghi** trong **cùng atomic scope** khi khả thi.
- Xử lý duplicate, event cũ, event đến sai thứ tự, event thiếu, delete/tombstone, timeout sau commit và replay dài hạn.
- Viết Java consumer/persistence adapter cho MongoDB, Redis, Cassandra, Neo4j với các ranh giới consistency được nêu rõ.
- Thiết kế checkpoint/ACK, backfill/snapshot + CDC, reconciliation, observability và test lỗi phân tán.

## 2. “Giao thông điệp” và “áp dụng hiệu ứng” không phải một việc

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Delivery** | Broker đã đưa event tới consumer bao nhiêu lần? | e-42 được giao hai lần |
| **Handler execution** | Java handler chạy bao nhiêu lần? | Hai requests/threads cùng gọi `handle(e-42)` |
| **Database attempts** | Driver đã gửi mấy commands? | MongoDB `updateOne` retry |
| **Database committed effect** | Trong database đã có bao nhiêu thay đổi? | Cassandra insert cùng full key có một row |
| **Business effect** | Người dùng bị tính phí, tăng điểm, gửi email mấy lần? | Redis `INCR` bị tăng hai lần |

**At-most-once delivery:** thường không gửi lại khi thất bại, nên có nguy cơ **mất sự kiện**.

**At-least-once delivery:** cố giao lại để không bỏ sót, đổi lại consumer phải chịu **trùng lặp**.

**Exactly-once processing:** thường được quảng bá ở **một phạm vi kỹ thuật cụ thể**, như giao dịch giữa stream state và Kafka output/topic offsets. Điều đó **không tự bao gồm commit Redis, Cassandra, Neo4j, MongoDB hoặc HTTP payment provider**. Muốn business effect không lặp, cần cơ chế ở **đích hiệu ứng**.

### 2.1. Idempotency là một thuộc tính của phép biến đổi

Với cùng một operation `f` trên state `x`, idempotent theo nghĩa toán học là:

\[
f(f(x)) = f(x)
\]

Ví dụ:

- `SET status=PAID` trên đúng entity, đúng version có thể idempotent về giá trị trạng thái.
- `INCR views` **không** idempotent: áp dụng hai lần tăng hai đơn vị.
- `INSERT event` với stable unique eventId có thể idempotent về số bản ghi, **nếu** duplicate được xác minh là cùng payload.
- `MERGE node` trên unique business key có thể tránh duplicate node, nhưng `SET points=points+10` trong cùng query **vẫn có thể lặp**.

**Quan trọng:** “state cuối giống nhau” chưa chắc đồng nghĩa “toàn bộ business effect giống nhau”. Việc ghi cùng status hai lần có thể tạo hai audit rows, hai notification hoặc thay `updatedAt` hai lần; phải xác định phạm vi idempotency ở **toàn bộ hiệu ứng cần bảo vệ**.

## 3. Tại sao sự kiện trùng xuất hiện dù producer chỉ phát một lần?

~~~mermaid
sequenceDiagram
    participant O as Order Owner / Outbox
    participant B as Durable Broker
    participant C as Java Consumer
    participant D as Target Database
    O->>B: Publish event e-42
    B->>C: Deliver e-42
    C->>D: Apply projection
    D-->>C: Commit OK
    Note over C: Crash trước ACK
    B->>C: Redeliver e-42
    C->>D: Apply lại nếu không có guard
    D-->>C: Có thể tạo hiệu ứng thứ hai
~~~

Các nguyên nhân thường gặp:

1. Consumer crash/rebalance sau commit nhưng trước ACK.
2. Broker chưa nhận ACK vì timeout hoặc đường mạng mất gói.
3. SDK/broker client retry publish; cùng logical event được publish lại.
4. CDC connector restart từ checkpoint cũ và phát lại records đã thấy.
5. Worker retry vì read/write timeout dù server đã commit.
6. Replay thủ công từ DLQ, backfill, reindex hoặc job recovery.
7. Có hai subscriptions/reactive retries cho cùng cold write pipeline.
8. Nhiều instances cùng xử lý event trong một consumer group bị chuyển ownership.

Các tình huống này **không nhất thiết là bug của broker**. Nếu ứng dụng cần at-least-once delivery, phải **thiết kế để xử lý duplicate** thay vì chờ hệ phân tán không bao giờ lặp.

### 3.1. “Đã nhận” không có nghĩa “đã áp dụng”

Một consumer có thể đã parse và log event nhưng chưa commit DB. ACK lúc này sẽ tạo nguy cơ **mất sự kiện** nếu process crash ngay sau đó. Ngược lại, ACK sau commit tránh mất event nhưng cho phép broker giao lại khi ACK bị mất. Đây là lý do cơ bản cho idempotent effect.

## 4. Kiến trúc một nguồn có thẩm quyền, nhiều tác vụ nhận

~~~mermaid
flowchart LR
    API["Java Command API"] --> M[("MongoDB Order source")]
    M --> X[("Outbox cùng source transaction")]
    X --> CDC["Outbox relay / CDC"]
    CDC --> B["Broker / changelog"]
    B --> R["Redis projector"]
    B --> C["Cassandra timeline consumer"]
    B --> N["Neo4j graph consumer"]
    B --> S["Search index consumer"]
    R --> Monitor["Lag / Inbox / Reconciliation"]
    C --> Monitor
    N --> Monitor
    S --> Monitor
~~~

Order owner quyết định sự thật nghiệp vụ; các consumer tạo **derived read models**. Một consumer khác mục tiêu có thể áp dụng e-42 ở thời điểm khác nhau. **Không có transaction đồng thời giữa bốn đích chỉ vì broker phát một event**.

### 4.1. Trách nhiệm của từng tầng

| Thành phần | Điều phải bảo đảm |
|---|---|
| Command handler | Xác thực, kiểm tra invariant, tạo stable command/event identity |
| Source database | Commit trạng thái Order và outbox event theo một atomic boundary phù hợp |
| Outbox relay/CDC | Phát lại được; checkpoint/resume; không bỏ event đã commit |
| Broker | Lưu và giao event theo cấu hình retention/delivery, có offset/ACK |
| Java consumer | Validate contract, idempotent apply, retry/ACK có kiểm soát |
| Target store | Stable key/unique/CAS hoặc transaction theo scope của đích |
| Reconciliation | Phát hiện projection thiếu/cũ/xung đột và sửa từ source |

Không đưa toàn bộ trách nhiệm “đúng một lần” cho broker hoặc một dòng `consumer.ack()`.

## 5. Event contract: ID cho lần thay đổi khác version của aggregate

Một event chuẩn hóa:

~~~json
{
  "eventId": "evt-T-01-O-42-v8",
  "eventType": "OrderPaid",
  "tenantId": "T-01",
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T09:00:00Z",
  "schemaVersion": 2,
  "payload": {
    "status": "PAID",
    "customerId": "C-71",
    "totalMinorUnits": 1250000,
    "currency": "VND"
  }
}
~~~

| Trường | Vai trò | Cảnh báo |
|---|---|---|
| `eventId` | Identity duy nhất cho **một logical event**, ổn định qua retry | Không sinh UUID mới mỗi lần consumer nhận lại |
| `tenantId` | Partition/scope bảo mật và identity | Không tin tenantId của payload mà bỏ qua authorization/source verification |
| `aggregateId` | Stable business object ID | Có thể chỉ unique **trong tenant** |
| `aggregateVersion` | Thứ tự thay đổi trên **một aggregate** | Không dùng clock Java làm version |
| `eventType` | Ý nghĩa domain/change/delete | Không tùy tiện mặc định unknown type |
| `schemaVersion` | Phiên bản cấu trúc event | Không thay thế aggregateVersion |
| `occurredAt` | Mốc sự kiện được ghi nhận | Không là transaction sequence chắc chắn |
| `payload` | Snapshot hoặc delta dữ liệu | Phải khai báo rõ là snapshot hay patch |

### 5.1. Ba loại version khác nhau

- **Aggregate version:** `Order O-42` chuyển từ v7 tới v8. Dùng để bỏ event cũ và phát hiện gap.
- **Event schema version:** mã hóa kiểu payload `schemaVersion=2`; thay đổi khi thêm/bớt field.
- **Projection schema version:** cấu trúc Redis/MongoDB/Search/Neo4j/Cassandra read model; có thể phải rebuild khi đổi.

Không gán sourceVersion mới chỉ vì vừa sửa mapper/projection code. Một event v8 được xử lý lại bằng projection schema v3 vẫn là **sự thay đổi nghiệp vụ v8**.

### 5.2. ID trong multi-tenant system

Nếu order IDs chỉ unique trong tenant, receipt nên dùng composite `(consumerName, tenantId, eventId)` hoặc một ID canonical được ràng buộc rõ. Ví dụ Java record:

~~~java
record DeliveryKey(
    String consumerName,
    String tenantId,
    String eventId
) {
    DeliveryKey {
        if (consumerName == null || consumerName.isBlank()
            || tenantId == null || tenantId.isBlank()
            || eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
    }
}
~~~

**Consumer name** quan trọng khi một event có nhiều đích độc lập: Redis projector và Cassandra projector **không dùng cùng receipt** để chặn nhau; mỗi đích phải xác nhận **effect của chính mình**. Nếu hai versions của cùng consumer dùng chung receipt nhưng mapping khác, phải có quy trình migration/reset có kiểm soát.

## 6. Ba kiểu trùng lặp cần phân biệt

| Trường hợp | Ví dụ | Hành động |
|---|---|---|
| **Exact replay** | e-42 v8 cùng payload xuất hiện hai lần | `ALREADY_APPLIED`, không nhân effect |
| **Stale event** | v7 tới sau khi target đã ở v8 | `STALE_EVENT`, không ghi lùi |
| **Identity conflict** | cùng `eventId` nhưng payload khác | `DATA_CONFLICT`, quarantine/đối soát |

Hai events **khác eventId** nhưng cùng aggregateVersion cũng cần giải thích: có thể producer tạo trùng logical event hoặc vi phạm version protocol. Không coi mọi version bằng là một duplicate hợp lệ nếu payload/event type khác.

### 6.1. Checksum payload cần chuẩn hóa

Nếu dùng checksum, tạo hash trên **canonical representation**: thứ tự fields, Unicode normalization, timezone, decimal units, sorted list khi ý nghĩa tập hợp không có thứ tự, schemaVersion. Không hash nguyên Jackson JSON string khi serializer có thể đổi field order/format khiến cùng dữ liệu sinh checksum khác.

### 6.2. Kết quả xử lý nên là một taxonomy rõ

~~~java
enum ApplyOutcome {
    APPLIED,
    ALREADY_APPLIED,
    STALE_EVENT,
    VERSION_GAP,
    DATA_CONFLICT,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN_OUTCOME
}
~~~

Trong production nên kèm `eventId`/traceId/reasonCode; không log toàn bộ payload chứa PII. `ALREADY_APPLIED` và `STALE_EVENT` có thể đều được **ACK an toàn** trong một projection trạng thái mới nhất, nhưng với consumer event-by-event cần kiểm toán từng sự kiện, việc bỏ qua v7 có thể không hợp lệ. **Delivery contract phải nêu rõ**.

## 7. Phản ví dụ: kiểm tra trùng rồi ghi ở hai lệnh rời

Một cách làm thường gặp:

~~~java
// PHẢN VÍ DỤ. Đây chỉ là pseudocode.
if (!inbox.exists(event.eventId())) {
    redis.incr("total-paid-orders");
    inbox.insert(event.eventId());
}
~~~

Có **hai loại lỗi**:

1. **Race:** worker A và B cùng thấy `exists=false`, cả hai cùng `INCR` rồi mới cố ghi inbox. Unique constraint của inbox có thể từ chối B, **nhưng counter đã tăng hai lần**.
2. **Crash window:** worker A đã `INCR` nhưng crash trước `inbox.insert`; lần nhận lại tăng thêm.

Đảo thứ tự thành “ghi receipt trước, ghi effect sau” cũng không đủ: crash sau khi tạo receipt nhưng trước khi `INCR` khiến event bị coi là processed trong khi effect **chưa áp dụng**.

### 7.1. Điều kiện cần

**Nếu effect và receipt có thể nằm trong cùng một atomic scope**, kiểm tra/tạo receipt và ghi effect phải thành **một thay đổi nguyên tử**. Ví dụ:

- MongoDB: lưu receipt và state trong cùng document atomic update hoặc một multi-document transaction.
- Redis: Lua/Redis Function với prevalidation trên keys hợp lệ, cùng hash slot nếu dùng Cluster.
- Neo4j: tạo receipt node với unique constraint và cập nhật graph trong cùng transaction.
- Cassandra: dùng conditional mutation/LWT trong phạm vi partition/model hỗ trợ; không tự coi receipt ở partition A và effect ở partition B là một transaction.

**Nếu effect ở hệ khác** (MongoDB và Redis, hoặc HTTP payment provider), không có một transaction địa phương đơn lẻ bao trùm. Cần idempotent effect tại **đích thực thi** hoặc workflow/reconciliation.

### 7.2. Inbox khác outbox

| Thành phần | Vị trí | Mục tiêu |
|---|---|---|
| **Outbox** | Cùng source transaction với domain write | Không bỏ mất thông báo về thay đổi đã commit |
| **Inbox / processed-events receipt** | Ở **đích** hoặc cùng atomic scope với effect | Không áp dụng lại cùng event tại đích |
| **Broker offset/ACK** | Broker/consumer coordination | Quản lý delivery/progress, không thay receipt DB |
| **Source version** | Canonical aggregate | Bảo vệ thứ tự và tính mới của state |

Outbox không tự ngăn consumer ghi Redis hai lần. Inbox ở Redis không thay thế source version. Broker offset được commit sau MongoDB write cũng không khiến **hai commit ở hai hệ** trở thành nguyên tử.

## 8. Hai dạng consumer: snapshot projector và event ledger

### 8.1. Projector giữ trạng thái mới nhất

Ví dụ Redis cache status của Order:

~~~text
Target key = order-status:{tenant}:{orderId}
Incoming = (status=PAID, aggregateVersion=8)
Current  = (status=PENDING, aggregateVersion=7)
~~~

Nếu event chứa **full snapshot đủ dùng**:

- v8 vào trước v7: áp dụng v8, **bỏ v7 khi đến sau**.
- v8 tới thêm lần nữa: bỏ qua hoặc xác nhận cùng payload.
- v9 tới trước v8: có thể lưu trực tiếp v9 nếu không bỏ mất một business effect khác.

Với latest-state projector, **conditional write theo version** có thể đủ; không bắt buộc một inbox row cho mọi event, nhưng phải xử lý **cùng version khác payload**.

### 8.2. Event ledger cần lưu mọi event hợp lệ

Ví dụ Cassandra timeline cần từng `OrderCreated`, `OrderPaid` và `OrderShipped`. Khi v9 đến trước v8:

- Không thể bỏ v8 nếu timeline phải đầy đủ.
- Có thể ghi event với **stable eventId/full primary key** rồi sắp theo version khi đọc.
- Hoặc buffer/reorder theo aggregateVersion; phát hiện gap và replay.

**Bài toán khác nhau:** latest-state projection có thể bỏ state cũ bị thay thế; audit ledger phải giữ mọi business fact được yêu cầu, dù event đến muộn.

### 8.3. Counter và notification cần semantics riêng

Một event có thể tăng `paidOrdersCount` hoặc gửi notification. Dù status projection đã là v8, effect phụ trợ **chưa chắc được áp dụng**. Không dùng điều kiện “status sourceVersion ≥ 8” để suy email đã gửi; cần receipt theo **loại effect** hoặc coi counter là read model có thể dựng lại.

## 9. Version guard: eventId không tự giải quyết đảo thứ tự

~~~text
Source: v7 = PENDING; v8 = PAID
Arrival: consumer receives v8 then v7
~~~

Inbox chỉ chặn **trùng eventId**. e7 và e8 khác eventId nên inbox không ngăn v7 ghi đè v8. Cần **server-side condition** so sánh incoming aggregateVersion với stored sourceVersion.

### 9.1. Read rồi write không phải CAS

~~~text
Worker A: GET sourceVersion=6
Worker B: GET sourceVersion=6
Worker A: SET version=8
Worker B: SET version=7
Result: version=7 (sai)
~~~

Kiểm tra version phải **nguyên tử cùng cập nhật**, qua MongoDB conditional update, Redis Lua, Cassandra LWT trong scope hỗ trợ, Neo4j transaction/locking đúng model hoặc search-native external versioning.

### 9.2. Khi version bằng

- Cùng normalized payload/hash: `ALREADY_APPLIED`.
- Khác payload/hash: `DATA_CONFLICT`, không chọn “bản mới theo giờ”.
- Nếu projection schema đổi: cần **rebuild/migration** có chủ đích, không tăng aggregateVersion chỉ để buộc ghi.

### 9.3. Khi version gap

Current v5, incoming v8:

- **Full snapshot projector:** có thể áp dụng v8 nếu state tự đủ.
- **Delta projector:** v8 là `ADD 3` hoặc dựa vào v7, có thể cần v6/v7. Buffer/re-fetch/replay.
- **Audit ledger:** kiểm tra e6/e7 đã được lưu nếu completeness là invariant.

Không dùng một quy tắc “incoming lớn hơn thì luôn áp dụng” cho snapshot, delta và counter.

## 10. Receipt retention phải vượt qua replay horizon

Nếu `processed:evt-42` ở Redis có TTL 10 phút, còn broker giữ events 7 ngày, một replay sau một ngày có thể **không thấy receipt** rồi tăng counter lần nữa.

### 10.1. Chọn retention theo đúng hợp đồng

- Retention của broker, outbox và DLQ.
- Khoảng thời gian reprocess/backfill thủ công.
- Khả năng client gửi lại commandId sau nhiều ngày.
- Source version guard có thể ngăn event cũ không?
- Audit/privacy policy riêng của receipt.

Receipt tài chính có thể cần giữ lâu; receipt cho latest-state projector có thể được compact khi có **source version watermark đáng tin**. TTL không chống trùng vĩnh viễn.

### 10.2. Inbox tăng vô hạn cũng cần giải pháp

Nếu lưu receipt per event mãi mãi, số rows tăng không ngừng. Có thể dùng **monotonic sourceVersion** thay receipt ở latest-state projection khi đúng, lưu **contiguous processed frontier** chỉ khi có ordering đầy đủ, archive theo consumer/period hoặc dùng source ledger để xử lý events ngoài cửa sổ. Không xóa receipt chỉ vì một job đã chạy xong.

## 11. MongoDB: transaction gắn inbox với projection effect

Giả sử collection `order_summaries` đã có một document cho mỗi `(tenantId,orderId)` với `sourceVersion`, còn `consumer_inbox` có unique `_id` làm delivery key. Đây là trường hợp **cùng một MongoDB deployment** hỗ trợ transactions.

### 11.1. Quy trình

~~~mermaid
flowchart TD
    E["OrderPaid e-42 v8"] --> T["Begin MongoDB transaction"]
    T --> I["INSERT inbox receipt with stable ID"]
    I --> U["UPDATE summary WHERE sourceVersion < 8"]
    U --> Q{"Matched / modified?"}
    Q -- "Yes" --> C["COMMIT receipt + projection"]
    Q -- "No" --> R["ABORT, inspect state and receipt"]
    I -. "Duplicate receipt" .-> R
    C --> A["ACK broker event"]
    R --> V["ALREADY_APPLIED / STALE / GAP / CONFLICT"]
~~~

### 11.2. Java driver sync: một transaction attempt

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

record OrderSnapshotEvent(
    String tenantId,
    String orderId,
    String eventId,
    long sourceVersion,
    String status,
    String payloadHash
) {
    String inboxId() {
        return tenantId.length() + ":" + tenantId
            + "|" + eventId.length() + ":" + eventId;
    }
    String projectionId() {
        return tenantId.length() + ":" + tenantId
            + "|" + orderId.length() + ":" + orderId;
    }
}

final class MongoInboxProjector {
    private final MongoClient client;
    private final MongoCollection<Document> summaries;
    private final MongoCollection<Document> inbox;

    MongoInboxProjector(
        MongoClient client,
        MongoCollection<Document> summaries,
        MongoCollection<Document> inbox
    ) {
        this.client = client;
        this.summaries = summaries;
        this.inbox = inbox;
    }

    void applyExisting(OrderSnapshotEvent event) {
        try (var session = client.startSession()) {
            session.withTransaction(() -> {
                inbox.insertOne(session, new Document(
                    "_id", event.inboxId()
                ).append("payloadHash", event.payloadHash())
                 .append("sourceVersion", event.sourceVersion()));

                var result = summaries.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", event.projectionId()),
                        Filters.lt(
                            "sourceVersion", event.sourceVersion()
                        )
                    ),
                    Updates.combine(
                        Updates.set("status", event.status()),
                        Updates.set(
                            "sourceVersion", event.sourceVersion()
                        ),
                        Updates.set(
                            "payloadHash", event.payloadHash()
                        )
                    )
                );
                if (result.getModifiedCount() != 1) {
                    throw new IllegalStateException(
                        "Projection missing, current or newer");
                }
                return null;
            });
        }
    }
}
~~~

**Giới hạn ví dụ:** chỉ xử lý update trên projection **đã tồn tại**, stored `sourceVersion` là Number và cấu trúc hợp lệ. Cần thêm validation tenant, version gap, initialize/upsert concurrency. Không chỉ thêm `upsert(true)` vào câu lệnh có version guard rồi coi mọi trường hợp cùng key là an toàn.

**Điều được bảo vệ:** trong transaction đã commit, receipt và cập nhật summary **cùng thành công hoặc cùng abort**. Nếu update không khớp, exception abort receipt. Nếu receipt duplicate, transaction không tạo effect mới. Tuy vậy exception bên ngoài vẫn phải được **phân loại**; không coi mọi duplicate hoặc `modifiedCount=0` là ALREADY_APPLIED.

### 11.3. Phân loại sau transaction

~~~text
Transaction success → APPLIED.
Duplicate inbox ID:
  read receipt and compare payloadHash/sourceVersion
  equal → ALREADY_APPLIED
  different → DATA_CONFLICT
Update condition failed:
  read target document
  target newer → STALE_EVENT for latest-state projection
  target equal + same payload → verify already-applied receipt
  target equal + different payload → DATA_CONFLICT
  target missing → initialize/recover; do not ACK prematurely
Timeout/unknown commit:
  inspect receipt + projection, then retry conditionally
~~~

Nếu receipt có nhưng target bị writer khác chỉnh sai ngoài transaction, phải đối soát **toàn invariant**, không chỉ nhìn receipt.

### 11.4. Transaction callback có thể chạy lại

Driver `withTransaction` có thể retry callback/commit theo nhãn lỗi. `eventId` và `payloadHash` phải được tạo **trước callback**; không sinh random ID bên trong. Không gửi email, charge tiền hoặc tăng Redis counter trong callback rồi kỳ vọng MongoDB rollback hiệu ứng ngoài.

### 11.5. Transaction MongoDB không bảo vệ Redis effect

Nếu receipt nằm MongoDB nhưng effect ở Redis, crash giữa hai bước vẫn làm lệch dữ liệu. Đặt guard **cùng Redis effect** hoặc chuyển effect thành một projection snapshot idempotent có thể sửa từ source.

## 12. Redis: Lua bảo vệ snapshot cập nhật theo sourceVersion

Giả sử Redis chỉ giữ **latest status** của Order. Ta muốn một lần ghi atomically:

1. So incoming version với version đang lưu.
2. Reject event cũ.
3. Với cùng version, chỉ chấp nhận đúng cùng payload checksum.
4. Với version mới hơn, set status/version/hash đồng thời.

Không chạy `HGET` trong Java rồi `HSET` riêng: hai workers có thể interleave.

### 12.1. Script server-side

~~~lua
-- KEYS[1]: order-status:{T-01}:O-42
-- ARGV[1]: sourceVersion dạng số nguyên dương an toàn
-- ARGV[2]: status chuẩn hóa
-- ARGV[3]: canonical payload hash

local incoming = tonumber(ARGV[1])
if not incoming or incoming < 1 or
   incoming > 9007199254740991 or
   incoming % 1 ~= 0 then
    return redis.error_reply('INVALID_SOURCE_VERSION')
end
if ARGV[2] == '' or ARGV[3] == '' then
    return redis.error_reply('INVALID_PAYLOAD')
end

local currentRaw = redis.call('HGET', KEYS[1], 'sourceVersion')
if currentRaw then
    local current = tonumber(currentRaw)
    if not current then
        return redis.error_reply('CORRUPTED_VERSION')
    end
    if incoming < current then return 'STALE' end
    if incoming == current then
        local oldHash = redis.call('HGET', KEYS[1], 'payloadHash')
        if oldHash == ARGV[3] then return 'ALREADY_APPLIED' end
        return redis.error_reply('VERSION_PAYLOAD_CONFLICT')
    end
end

redis.call('HSET', KEYS[1],
    'sourceVersion', ARGV[1],
    'status', ARGV[2],
    'payloadHash', ARGV[3])
return 'APPLIED'
~~~

**Phạm vi bảo đảm:** một script chạy không bị commands của clients khác xen vào trên Redis execution path; các fields trong một hash được thay đổi cùng lần xử lý. Đoạn script đã **validate trước mutation**; nếu một script thực thi lệnh gây lỗi **sau khi đã mutate**, Redis không rollback những mutations trước lỗi. Không gọi Lua “transaction ACID với rollback”.

Ví dụ dùng `tonumber` nên chỉ hỗ trợ **versions nguyên trong miền JavaScript-safe 53-bit** để tránh mất chính xác kiểu số Lua trong những triển khai dùng số thực double. Nếu hệ thống dùng `long` đầy đủ 64-bit hoặc IDs dạng timestamp có thể vượt giới hạn này, phải dùng cách biểu diễn/so sánh tương thích, ví dụ fixed-width string với contract chuẩn hoặc dữ liệu/engine phù hợp; không âm thầm làm tròn version.

### 12.2. Java Redis adapter với Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisStatusProjector {
    private final StatefulRedisConnection<String, String> connection;

    RedisStatusProjector(
        StatefulRedisConnection<String, String> connection
    ) {
        this.connection = connection;
    }

    String apply(
        String key, long version, String status,
        String canonicalHash, String script
    ) {
        if (version < 1 || version > 9_007_199_254_740_991L) {
            throw new IllegalArgumentException("Bad version");
        }
        return connection.sync().eval(
            script,
            ScriptOutputType.VALUE,
            new String[] {key},
            Long.toString(version),
            status,
            canonicalHash
        );
    }
}
~~~

`script` là **nội dung Lua phía trên**, được load/deploy bằng nguồn cấu hình tin cậy; không nhận script text từ người dùng HTTP. Trong production thường dùng `EVALSHA`/script management theo driver, TLS, auth và pool/lifecycle phù hợp. Khóa phải được tính từ **tenant/aggregate identity đã xác thực**.

Vì script chỉ thao tác **một Redis key**, nó không cần cross-slot transaction. Nếu thêm receipt key và counter key trong Redis Cluster, phải bảo đảm các keys của cùng atomic operation nằm trong **cùng hash slot**.

### 12.3. Redis counter cần receipt và effect cùng một script

Một phiên bản khác để tăng counter một lần theo eventId có thể dùng:

~~~text
KEYS[1] = processed:{T-01}:evt-42
KEYS[2] = paid-count:{T-01}
ARGV[1] = checksum

if receipt exists:
    compare checksum; return ALREADY_APPLIED or CONFLICT
validate counter type/overflow before mutation
write receipt, increment counter
return APPLIED
~~~

Đây là **pseudocode**, không phải một script đã kiểm thử mọi edge case. Phải kiểm tra giá trị, overflow, TTL/retention và chính sách restore trước khi mutation; bảo vệ keys ở cùng slot. Nếu counter chỉ là cache, việc **tính lại từ source** thường dễ khôi phục hơn duy trì receipt cho mọi increment.

### 12.4. Redis không phải source of truth cho một Order nếu kiến trúc đã chỉ định MongoDB

Redis có eviction/TTL/restart/persistence policy riêng. Nếu một status hash bị xóa, replay một event **v7** từ DLQ khi source đã là v8 có thể dựng lại dữ liệu cũ. Vì vậy cần một **source snapshot/version check** ở đường rebuild hoặc một replay protocol có watermark, không mặc định Redis sẽ giữ maxVersion mãi.

## 13. Cassandra: event ledger theo stable primary key

Với timeline append-only, một thiết kế thường phù hợp là ghi **mỗi event một row** với full primary key ổn định:

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    aggregate_version bigint,
    event_id text,
    event_type text,
    payload_hash text,
    occurred_at timestamp,
    PRIMARY KEY (
        (tenant_id, order_id),
        aggregate_version
    )
) WITH CLUSTERING ORDER BY (aggregate_version ASC);
~~~

Tính đúng phụ thuộc event protocol: **mỗi aggregateVersion có đúng một logical event** cho một order. Nếu domain cho phép nhiều events cùng aggregateVersion, cần thiết kế thêm clustering key và uniqueness/ordering contract khác; không tự nhét hai events vào cùng row.

### 13.1. Lặp INSERT cùng full key không đồng nghĩa hoàn toàn an toàn

Cassandra dùng upsert/last-write-wins trên primary key. Việc insert lại cùng full key/cùng values có thể cho **cùng logical row**, nhưng timestamps, TTL, concurrent writers và **cùng version khác payload** vẫn cần xử lý:

- Retry tự sinh timestamp khác có thể làm bản đã có bị viết lại.
- Một event ID khác nhưng cùng aggregateVersion có thể ghi đè row.
- TTL có thể được reset nếu replay, thay đổi retention semantics.
- Cùng version khác payload phải là **conflict**, không chọn last-write-wins tùy ý.

### 13.2. LWT IF NOT EXISTS để chặn identity conflict

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraEventWriter {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    CassandraEventWriter(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO order_events_by_order (
                tenant_id, order_id, aggregate_version,
                event_id, event_type, payload_hash, occurred_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    boolean insertNew(
        String tenantId,
        String orderId,
        long version,
        String eventId,
        String eventType,
        String checksum,
        java.time.Instant occurredAt
    ) {
        return session.execute(insertIfAbsent.bind(
            tenantId, orderId, version, eventId,
            eventType, checksum, occurredAt
        )).wasApplied();
    }
}
~~~

`wasApplied()=true` nghĩa conditional insert mới được chấp nhận. `false` chỉ nghĩa **row đã tồn tại tại conditional check**; muốn phân biệt replay với conflict phải đọc lại `eventId` và `payload_hash` theo consistency policy, không ACK mù. LWT/Paxos có chi phí cao hơn write thông thường, cần benchmark và giới hạn throughput.

### 13.3. Receipt riêng một partition không bảo vệ effect ở partition khác

Giả sử consumer:

~~~text
INSERT processed_events_by_tenant(tenantId, eventId) IF NOT EXISTS
INSERT order_events_by_order(tenantId, orderId, version, ...)
~~~

Hai statements trên không tự là một transaction atomic đa partition chỉ nhờ Cassandra LOGGED BATCH. Nếu crash sau receipt nhưng trước effect, replay sẽ bỏ qua một event chưa ghi timeline. Tốt hơn đặt **identity của sự kiện ngay trên row là effect**, hoặc mô hình receipt/effect trong cùng partition/invariant được bảo vệ theo semantics Cassandra hỗ trợ.

### 13.4. Với latest-state projection, dùng CAS theo version

Nếu current row có `source_version=7` và event mới v8, dùng LWT condition theo expected version hoặc mô hình update có condition phù hợp:

~~~sql
UPDATE order_latest_by_order
SET status = 'PAID', source_version = 8
WHERE tenant_id = 'T-01' AND order_id = 'O-42'
IF source_version = 7;
~~~

Nếu event v8 đến khi current đang v6, điều kiện v7 không thỏa: consumer cần xác minh **version gap** hay chọn full snapshot logic. Nếu row chưa tồn tại, phải có đường `INSERT ... IF NOT EXISTS`/initialization riêng. LWT là **conditional update trong phạm vi Cassandra**, không là transaction với Redis hoặc Neo4j.

### 13.5. Cassandra counter không chịu được blind replay

~~~sql
UPDATE product_view_counters
SET views = views + 1
WHERE tenant_id='T-01' AND product_id='BOOK-01';
~~~

Counter increment có thể lặp sau timeout. Không dùng một receipt ở key/partition khác và mong chắc chắn exactly-once. Với event statistics quan trọng, cân nhắc lưu **từng event ID** rồi aggregate idempotently hoặc tính lại count từ authoritative ledger; approximate counter phải được công bố đúng nghĩa.

## 14. Neo4j: unique receipt + graph effect trong cùng transaction

Với graph projector, có thể ghi nhận **mỗi business event** trong Neo4j bằng một receipt node có unique identity, rồi cập nhật graph **trong cùng managed transaction**.

### 14.1. Constraints cần tạo qua migration

~~~cypher
CREATE CONSTRAINT applied_event_key IF NOT EXISTS
FOR (e:AppliedEvent)
REQUIRE e.eventKey IS UNIQUE;

CREATE CONSTRAINT projected_order_key IF NOT EXISTS
FOR (o:ProjectedOrder)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Tên constraint/cú pháp cần tương thích Neo4j server đang triển khai. Receipt `eventKey` chứa scope consumer + tenant + eventId đã canonicalize, ví dụ `neo4j-order-projector|T-01|evt-42` với escaping/encoding chống va chạm.

### 14.2. Java Neo4j transaction với hai mutations

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class Neo4jOrderEventProjector {
    private final Driver driver;

    Neo4jOrderEventProjector(Driver driver) {
        this.driver = driver;
    }

    void applyNewEvent(
        String eventKey,
        String tenantId,
        String orderId,
        String payloadHash
    ) {
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    CREATE (:AppliedEvent {
                        eventKey: $eventKey,
                        payloadHash: $payloadHash
                    })
                    """, Map.of(
                        "eventKey", eventKey,
                        "payloadHash", payloadHash
                    )).consume();

                tx.run("""
                    MERGE (o:ProjectedOrder {
                        tenantId: $tenantId,
                        orderId: $orderId
                    })
                    MERGE (e:AppliedEvent {eventKey: $eventKey})
                    MERGE (e)-[:APPLIES_TO]->(o)
                    """, Map.of(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "eventKey", eventKey
                    )).consume();
            });
        }
    }
}
~~~

Đoạn code xây **event ledger và quan hệ**: nếu lần thứ hai cố `CREATE` receipt cùng `eventKey`, unique constraint chặn attempt và cả transaction đó không thêm một relationship lần nữa. Caller phải bắt constraint error **bên ngoài** và đối chiếu `payloadHash` trong receipt trước khi phân loại `ALREADY_APPLIED`/`DATA_CONFLICT`. Không coi mọi constraint violation là duplicate hợp lệ.

`executeWriteWithoutResult` có thể retry transaction callback trên transient error; giữ `eventKey` ổn định. Không gửi email, tăng Redis counter hoặc gọi payment trong callback.

### 14.3. Receipt ngăn trùng, nhưng latest-state update vẫn cần version gate

Hai events **khác eventKey**, v8 và v7, đều có thể tạo receipt hợp lệ. Nếu đồng thời cập nhật `ProjectedOrder.status`, cần **serial processing theo aggregate** hoặc một cơ chế kiểm tra/ghi sourceVersion dưới khóa/transaction có correctness được test, kèm unique constraints. Không cho rằng `MERGE` tự bảo vệ mọi business transition; `SET o.status=$status` không điều kiện vẫn có thể ghi lùi.

### 14.4. MERGE không là idempotency cho counter update

~~~cypher
MERGE (c:Customer {customerId: $customerId})
SET c.totalOrders = coalesce(c.totalOrders, 0) + 1
~~~

Lặp một event làm `totalOrders` tăng lại dù `MERGE` không nhân Customer nodes. Muốn tăng đúng một lần, gắn increment vào transaction có unique event receipt **cùng graph database**, hoặc tính lại từ relationships/events có định danh bền.

## 15. Search index: external version ngăn document cũ ghi đè bản mới

Một search document có `_id` ổn định theo `(tenantId,orderId)` và `sourceVersion`. Với Elasticsearch/OpenSearch ở phiên bản có hỗ trợ **external versioning**, indexer có thể yêu cầu engine chỉ nhận version lớn hơn version hiện có.

~~~http
PUT /orders-search/_doc/T-01%3A%3AO-42?version=8&version_type=external
Content-Type: application/json

{
  "tenantId": "T-01",
  "orderId": "O-42",
  "status": "PAID",
  "sourceVersion": 8
}
~~~

Khi event v7 đến sau, engine có thể trả `409 version conflict` thay vì ghi đè v8. Nhưng **409 không tự động là ALREADY_APPLIED**: cần phân biệt event cũ, replay cùng version và identity conflict. `external_gte` cho phép bằng version trong một số API, chỉ nên dùng khi **cùng version luôn có cùng canonical payload**; nếu không, replay có thể ghi đè bằng nội dung sai.

### 15.1. Delete và tombstone có lifetime

Một DELETE v9 được áp dụng, rồi event v8 tới muộn rất lâu sau. Search engine có thể không giữ thông tin version của document đã xóa vô hạn. Nếu tombstone/version metadata hết hạn, event cũ có nguy cơ **tái tạo document**. Với delete nghiêm ngặt, cần:

- Durable deletion ledger/tombstone hoặc policy kiểm tra source trước upsert.
- Replay từ nguồn có thông tin **deletedAt/deletionVersion** đáng tin.
- Reindex/rebuild tôn trọng mọi delete, kể cả delete trong thời gian backfill.
- Không làm lộ PII đã bị xóa khi old index/alias/snapshot còn dữ liệu.

### 15.2. Search là read model, không phải owner

Ngay cả khi indexer idempotent, search vẫn có **refresh lag** và projection lag. Một event index thành công không khiến lệnh thanh toán được xác nhận ở source. Nếu cần trạng thái nghiệp vụ mới nhất, truy vấn Order owner; không suy `search hits=0` có nghĩa Order không tồn tại.

## 16. MongoDB Change Streams: resume token không giống eventId

MongoDB change streams có thể dùng để nhận thay đổi dữ liệu; mỗi change có **resume token** dùng tiếp tục stream sau gián đoạn khi oplog/history còn đủ. Nhưng một resume token là **vị trí trong luồng thay đổi**, không nhất thiết là business eventId.

### 16.1. Hai kiểu nguồn sự kiện

| Nguồn | Mang gì? | Cảnh báo |
|---|---|---|
| **Outbox domain event** | `OrderPaid`, eventId, version, payload theo contract | Producer phải ghi outbox cùng domain change |
| **CDC từ bảng/collection** | Insert/update/delete và metadata kỹ thuật | Cần chuyển raw change sang business meaning nếu muốn domain event |
| **MongoDB change stream** | Change operation, documentKey, cluster metadata, resume token | Update event có thể chỉ mang delta; lookup fullDocument không tự là snapshot của thời điểm event |
| **Debezium envelope** | before/after/op/source metadata và connector-specific offsets | Envelope không tự thay thế eventId/domain identity |

Không dùng `resumeToken.toString()` như business event ID bền xuyên mọi migration/connector nếu chưa xác nhận encoding và lifecycle. Một event có thể được phản ánh ở nhiều logs/cursors; **business ID** phải có chủ sở hữu rõ.

### 16.2. Mô hình change-stream processor

~~~mermaid
sequenceDiagram
    participant M as MongoDB Change Stream
    participant R as Java Relay
    participant B as Broker
    participant C as Java Consumer
    participant T as Target Store
    M->>R: Change + resume token
    R->>B: Publish stable event envelope
    B-->>R: Ack publish theo durability contract
    R->>R: Persist safe source checkpoint
    B->>C: Deliver event
    C->>T: Idempotent mutation / receipt
    T-->>C: Confirmed or verified
    C->>B: Commit consumer offset / ACK
~~~

Nếu relay lưu resume token **trước** khi publish bền vào broker, crash có thể làm **mất change**. Nếu publish thành công nhưng checkpoint token chưa lưu, restart có thể publish lại, gây **duplicate** mà consumer phải chịu được. Quy tắc tương tự ở consumer: **effect an toàn trước, offset/ACK sau**.

### 16.3. Resume token chỉ hợp lệ trong retention window

Oplog/CDC retention có hạn; worker dừng quá lâu có thể không resume được từ token cũ, phải có chiến lược **snapshot/backfill + stream catch-up**. Không đọc lại tất cả source rồi phát mutations mù nếu target đã có phiên bản mới hơn hoặc delete ledger.

### 16.4. UpdateDescription và fullDocument

Một event update có thể mang **những field đã thay đổi** mà không mang toàn bộ document. Nếu consumer dựng projection từ delta, nó cần baseline đúng version và xử lý gap. Nếu connector lấy `fullDocument` bằng lookup, kết quả có thể là **document ở thời điểm lookup sau đó**, không nhất thiết state của riêng update ban đầu. Khi ghi `sourceVersion` vào target, phải gắn version **của snapshot thực sự dùng**, không gán nhầm version của envelope cho dữ liệu mới hơn.

## 17. Kafka và broker: offset commit không phải một DB transaction

Kafka consumer poll một batch, xử lý từng event rồi commit offsets. Một cách làm nguy hiểm:

~~~text
poll records [offset 10, 11, 12]
commit offset 13 ngay
write records to Redis/Cassandra/Neo4j
crash trước record 12
~~~

Sau restart, consumer có thể bắt đầu từ offset 13 và **mất effect của record 12** vì offset đã vượt qua nó.

### 17.1. Thứ tự an toàn hơn

~~~text
poll record at offset 12
validate / idempotent apply to target
confirm commit or verify already applied
commit offset 13 (next offset to consume)
~~~

Nếu crash giữa apply và commit offset, event **sẽ được giao lại**, nhưng target phải trả `ALREADY_APPLIED`/`STALE_EVENT` hoặc xử lý replay an toàn. Đây là thiết kế at-least-once thường gặp.

### 17.2. Auto-commit cần hiểu semantics

Nếu enable automatic offset commits trong một workflow có DB effects chạy bất đồng bộ, timer auto-commit có thể tiến **trước khi effect hoàn tất**. Cần quản lý ACK/offset phù hợp framework (Spring Kafka, Kafka client, Kafka Streams ...) và giới hạn concurrency. Đừng tự gọi commit từ một thread không biết item nào đã thành công.

### 17.3. Per-partition contiguous frontier

Nếu cùng partition có offsets 10,11,12:

~~~text
offset 10: APPLIED
offset 11: RETRYABLE_FAILURE
offset 12: APPLIED
~~~

Không được commit **next offset 13** nếu consumer còn cần xử lý offset 11 và không có cơ chế durable retry riêng. **Frontier** chỉ tiến qua các offsets có outcome an toàn/liên tục; một sparse outcome ledger hoặc DLQ workflow bền phải giữ record 11 trước khi cho offset tiến.

### 17.4. Rebalance và nhiều consumer instances

Trong consumer group, partition ownership có thể đổi. Worker cũ có thể vẫn hoàn tất I/O sau khi partition đã chuyển cho worker mới. **Idempotency và version guard ở target** vẫn cần thiết ngay cả khi Kafka thông thường chỉ cấp một consumer sở hữu mỗi partition tại một thời điểm. Không coi lease/partition ownership là một distributed transaction với DB.

## 18. ACK policy: những kết quả nào được phép xác nhận?

| Outcome | ACK ngay? | Điều kiện |
|---|---|---|
| `APPLIED` | Thường có | Effect đã commit/confirmed ở target |
| `ALREADY_APPLIED` | Có | Receipt/payload xác minh cùng logical event |
| `STALE_EVENT` | Có thể | Với latest-state projector có contract cho phép bỏ qua version cũ |
| `VERSION_GAP` | Không vội | Delta/event ledger cần replay hoặc source snapshot |
| `DATA_CONFLICT` | Không coi success | Quarantine/alert và cơ chế DLQ bền trước khi tiến offset |
| `RETRYABLE_FAILURE` | Không, trừ khi đã lưu durable retry ownership | Retry bounded/backoff |
| `PERMANENT_FAILURE` | Theo chính sách DLQ | Chỉ ACK sau khi event được lưu vào quarantine đáng tin |
| `UNKNOWN_OUTCOME` | Không trước khi đối soát | Kiểm tra receipt/state; timeout không chứng minh fail |

**ACK sau khi publish DLQ bền** có thể hợp lý cho một consumer cần tiếp tục các records khác; nhưng DLQ không đồng nghĩa event đã được áp dụng. Hệ thống cần owner, alert, replay tool và khả năng giải quyết từng mục.

### 18.1. Poison event không được retry vô hạn

Ví dụ event `schemaVersion=99` mà consumer chưa biết, hoặc payload status không hợp lệ. Retry lập tức 1.000 lần không làm schema trở nên tương thích. Đưa vào **quarantine với eventId, version, reasonCode và metadata redacted**, tạo cảnh báo, yêu cầu sửa/redeploy hoặc upcast. Không log toàn bộ PII.

### 18.2. Không ACK vì “đã gọi client”

`client.update(...)` trả một Future, nhưng code chưa await hoặc publisher chưa subscribe. ACK khi **mới tạo stage/publisher** có thể làm mất effect. Đợi kết quả và phân loại, bao gồm partial success của bulk.

## 19. Consumer song song: cùng event có thể chạy ở hai nơi

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant D as Target Store
    A->>D: Read receipt e-42 absent
    B->>D: Read receipt e-42 absent
    A->>D: Write effect
    B->>D: Write effect
    A->>D: Write receipt
    B->>D: Write receipt
    Note over A,B: Check-then-act race nếu không atomic
~~~

Một khóa trên JVM như `synchronized` chỉ bảo vệ **trong cùng process**; nhiều pods/instances vẫn cạnh tranh. Distributed lock có TTL/lease cũng có thể hết hạn khi worker cũ còn chạy. **Unique constraint/conditional write/transaction tại target** là lớp bảo vệ cần thiết.

### 19.1. Mỗi aggregate một partition giúp giảm reorder, không thay CAS

Broker key có thể là `tenantId + orderId` để events của cùng aggregate vào một partition (khi broker giữ được order theo producer/partition contract). Điều này giảm concurrent modifications không có thứ tự, nhưng không ngăn retries, replay từ DLQ hoặc producers phát sai version. Target vẫn cần **sourceVersion guard** nếu business correctness phụ thuộc vào độ mới.

### 19.2. Horizontal scale đòi idempotency không gắn JVM memory

Một `ConcurrentHashMap<eventId,Boolean>` hoặc cache `Mono.cache()` chỉ tồn tại trong một process. Restart, autoscale, leader change hoặc rebalancing xóa state này. Có thể dùng in-memory filter như **tối ưu nhanh**, nhưng correctness phải dựa trên durable identity/guard có phạm vi phù hợp.

## 20. Timeout, cancellation và unknown commit outcome

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant D as Target DB
    C->>D: Apply e-42 v8
    D->>D: Commit
    D--xC: Response lost
    Note over C: UNKNOWN_OUTCOME
    C->>D: Read receipt/state by stable ID
    D-->>C: e-42 already applied
    C->>C: Classify ALREADY_APPLIED
    C->>C: ACK safely
~~~

Không có guarantee “timeout nghĩa là không commit”. Một reactive `timeout()` hoặc HTTP request cancel có thể chỉ dừng nhận response; DB có thể vẫn đang xử lý. **Không gửi lệnh bù/xóa mù** chỉ vì caller hủy chờ.

### 20.1. Khôi phục sau unknown outcome

1. Giữ nguyên `eventId`/`commandId` và normalized payload hash qua retries.
2. Read receipt và target state với consistency phù hợp.
3. Nếu cùng effect đã áp dụng: `ALREADY_APPLIED`.
4. Nếu target version mới hơn: phân loại stale/compacted phù hợp.
5. Nếu target chưa áp dụng: retry có điều kiện, bounded deadline/backoff.
6. Nếu không phân biệt được: giữ `UNKNOWN_OUTCOME`, đưa vào reconciliation thay vì trả success giả.

### 20.2. Vòng retry nhiều lớp

Driver có internal retry, Reactor `retryWhen`, broker redelivery và manual DLQ replay. Các lớp này **có thể nhân số attempts**. Cấu hình retry budget chung, exponential backoff + jitter, global admission control, circuit breaker/throttling khi DB quá tải; phân biệt retry **read** với retry **write non-idempotent**.

### 20.3. “Exactly once” của Kafka không bảo đảm external DB effect

Kafka transactions/Streams có các bảo đảm cụ thể đối với Kafka topics/state/offsets trong scope cấu hình. Khi consumer gửi lệnh tới **MongoDB/Redis/Cassandra/Neo4j ngoài Kafka transaction**, vẫn có cửa sổ commit DB nhưng Kafka offset chưa commit. Để business effect không lặp, cần cơ chế **target-side idempotency** như đã trình bày.

## 21. Backfill + CDC: snapshot ban đầu và các thay đổi xảy ra trong lúc quét

Khi tạo một read model mới, chỉ đọc event stream từ “bây giờ” không đủ: cần **dữ liệu đã tồn tại trước đó**. Nhưng quét source có thể mất hàng chục phút và dữ liệu vẫn thay đổi trong lúc quét.

~~~text
09:00   Start MongoDB snapshot scan
09:10   Read Order O-42 at version 7
09:11   Source commits O-42 version 8
09:30   Snapshot scan ends
09:31   Activate read model
~~~

Nếu không bắt **change event v8 trong lúc scan**, read model dừng ở v7. Một snapshot “đã quét toàn bộ collection” không bảo đảm là một ảnh nhất quán tại một thời điểm nếu các writes vẫn tiếp tục.

### 21.1. Protocol có watermark

~~~mermaid
flowchart TD
    S["Chọn CDC offset / resume watermark"] --> B["Bắt đầu thu changes từ watermark"]
    B --> C["Scan source snapshot theo pages"]
    C --> D["Upsert read model với sourceVersion"]
    D --> E["Replay captured changes"]
    E --> F{"Backlog đạt SLO và đã reconcile?"}
    F -- "Chưa" --> E
    F -- "Có" --> G["Chuyển read alias/routing sang projection mới"]
    G --> H["Tiếp tục consume CDC liên tục"]
~~~

Một số connectors có **snapshot modes và incremental snapshot** riêng; không tự xây một protocol “đọc current timestamp rồi quét” mà không hiểu ranh giới snapshot consistency và ordering. Watermark phải gắn với **nguồn thay đổi thực** (offset/sequence/resume token), không chỉ đồng hồ máy indexer.

### 21.2. Hai lần gặp cùng thay đổi là bình thường

Ví dụ record v8 có thể được nhìn thấy **trong snapshot** rồi lại được phát trong CDC catch-up. Nếu projector dùng stable ID và version/payload guard, việc xử lý hai lần sẽ cho cùng state đúng. Nếu dùng `INSERT ... randomUUID()`, rebuild sẽ sinh hai copies.

### 21.3. Quét và replay phải cùng một contract identity

Một backfill document của Order O-42 dùng ID `T-01::O-42` trong khi realtime consumer dùng ID `O-42` sẽ tạo duplicate. Cả snapshot importer và event consumer phải dùng chung:

- Canonical key encoder.
- Projection schemaVersion.
- Normalize timestamps/decimals/strings.
- SourceVersion và checksum.
- Deleted-state/retention policy.

### 21.4. Chuyển traffic không phải bằng chứng dữ liệu đúng

Trước khi dùng read model mới:

1. So counts theo tenant/status và source watermark.
2. Lấy mẫu IDs từ source → target, so version/hash.
3. Kiểm tra missing, orphan, stale và deleted documents.
4. Test queries/indexes/ACL và latency.
5. Xác nhận CDC lag trong SLO và stream vẫn tiến.
6. Chuẩn bị rollback/catch-up; không coi alias switch là transaction trên dữ liệu.

## 22. Tombstones: xử lý delete lặp và chống hồi sinh

Một sự kiện `OrderDeleted v9` đến khi target đang v8. Projector xóa record; sau đó event `OrderPaid v8` được replay. Nếu target không giữ **deletionVersion/tombstone** và cho phép upsert khi key không tồn tại, v8 có thể **hồi sinh Order đã xóa**.

~~~text
Source: Order v9 = deleted
Target: remove Order document
Delayed consumer: upsert Order v8
Result: stale Order xuất hiện trở lại  ❌
~~~

### 22.1. Các lựa chọn chống resurrection

| Chiến lược | Ý tưởng | Đánh đổi |
|---|---|---|
| **Soft-delete tombstone** | Lưu key, deleted=true, sourceVersion=9 | Không thể giữ dữ liệu nhạy cảm vô hạn khi có yêu cầu xóa |
| **Deletion ledger** | Lưu durable key + highest deleteVersion ngoài payload | Cần retention, quyền và đồng bộ |
| **Authoritative snapshot check** | Trước khi upsert event cũ, kiểm tra source deletion | Thêm read/cost, có thể phải phân loại timeout |
| **Ordered replay + watermark** | Bảo vệ nguồn, cursor và không phát lại ngoài contract | Phải xử lý DLQ/manual replay và retention |
| **Versioned materialization** | Dùng maxVersion và guard cho delete/upsert | Tùy store, có thể không có tombstone bền |

### 22.2. Privacy deletion không chỉ là filter khỏi kết quả

Nếu người dùng yêu cầu xóa thông tin cá nhân, delete phải được truyền tới **mọi projections được quản lý**, snapshots, logs, backup/retention và reindex procedure theo chính sách. Không dùng tombstone chứa nguyên PII “để chống trùng” mà bỏ qua yêu cầu xóa. Có thể giữ **minimal non-PII identifiers/hash/version** phù hợp policy để ngăn replay mà không duy trì payload bị cấm.

### 22.3. Xử lý repeat delete

`DELETE` theo stable key thường idempotent về sự vắng mặt của record, nhưng **không tự ngăn retry của UPSERT cũ sau DELETE**. Vì vậy delete handling phải kết hợp ordering/version/deletion ledger, không chỉ vì DELETE hai lần không lỗi mà tuyên bố toàn sync pipeline idempotent.

## 23. Schema evolution: replay dữ liệu cũ bằng code mới

Consumer version 3 có thể nhận event schemaVersion 1 từ DLQ hoặc broker replay. Không phải mọi payload v1 đều có field v3 đang bắt buộc. Khi đó:

- Có **upcaster/compatibility transform** được test và version hóa.
- Default value chỉ được dùng nếu không làm sai business meaning.
- Unknown enum/eventType không được tự biến thành trạng thái an toàn giả.
- Một event v1 hợp lệ có thể đã được áp dụng bởi mapper v2; reprocessing để cập nhật index v3 là **projection rebuild**, không phải tạo business event mới.
- Thay đổi converter (Money cents ↔ decimal units, date/timezone) phải nhất quán với checksum/idempotency.

### 23.1. Java event validator và upcaster interface

~~~java
record RawChange(
    String eventId,
    int schemaVersion,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String rawPayload
) {}

record CanonicalChange(
    String eventId,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String canonicalPayloadHash
) {}

interface EventUpcaster {
    CanonicalChange validateAndUpcast(RawChange input);
}
~~~

Lớp này là contract ứng dụng, **không phải mã JSON parser đã triển khai**. Trong production, parser phải giới hạn payload size/depth, validate schema, reject unknown type an toàn, canonicalize identity và hash đúng. Không deserialize các Java classes tùy ý được chọn từ payload không đáng tin.

### 23.2. Source version khác projection rebuild version

Nếu read model schema v3 thay cho v2, cùng e-42 có thể cần được áp dụng **một lần cho mỗi projection generation**. Một receipt key chỉ gồm eventId và dùng chung tất cả versions có thể khiến rebuild v3 bỏ event vì v2 từng xử lý. Thiết kế receipt scope gồm **consumer/projection generation** hoặc tạo index/table generation mới có checkpoint độc lập.

### 23.3. Delta patch có thể không commutative

Hai thay đổi `ADD tag=A` và `REMOVE tag=A` không thể đảo thứ tự tùy ý rồi mong cùng kết quả. Tương tự tăng/giảm số lượng, audit actions hoặc state transition phụ thuộc baseline. Nếu phải xử lý at-least-once/out-of-order, cân nhắc:

1. Thay patch bằng **authoritative snapshot** có version.
2. Dùng per-aggregate ordered stream và detect gap.
3. Biểu diễn event bằng phép toán có tính giao hoán/idempotent phù hợp (ví dụ set membership với event IDs/CRDT khi thực sự cần).
4. Dùng ledger rồi tính projection theo thứ tự canonical.

Không coi mọi JSON patch là an toàn để replay.

## 24. Reactive consumers: deferred I/O và resubscription

Trong Java Reactor/Spring WebFlux, một `Mono<Void>` có thể là **cold publisher**. Khi consumer framework subscribe, DB I/O bắt đầu; một `retryWhen` hoặc consumer redelivery có thể kích hoạt lại.

### 24.1. Trả pipeline thay vì tự subscribe

~~~java
import reactor.core.publisher.Mono;

interface IdempotentChangeSink {
    Mono<ApplyOutcome> apply(CanonicalChange event);
}

final class ChangeConsumer {
    private final IdempotentChangeSink sink;

    ChangeConsumer(IdempotentChangeSink sink) {
        this.sink = sink;
    }

    Mono<ApplyOutcome> handle(CanonicalChange event) {
        return Mono.defer(() -> sink.apply(event));
    }
}
~~~

Framework/broker adapter **sở hữu subscription và ACK boundary**; không gọi `handle(event).subscribe()` rồi ACK ngay vì chưa biết kết quả. Khi retry cùng event, `Mono.defer` có thể chạy lại operation; idempotency phải do `sink`/target bảo vệ.

### 24.2. Từ Cassandra CompletableFuture sang Mono

~~~java
Mono<com.datastax.oss.driver.api.core.cql.AsyncResultSet> execute =
    Mono.fromCompletionStage(() -> session.executeAsync(statement));
~~~

`session`/`statement` là session/prepared statement của Cassandra driver. `fromCompletionStage(Supplier)` tạo asynchronous operation **theo subscription**; hai subscriptions có thể gửi hai writes. Ngược lại, `Mono.fromCompletionStage(existingStage)` bọc stage có thể đã được khởi chạy, `retry` trên nó không tự tạo RPC mới. Cả hai cách đều không thay thế sourceVersion/receipt.

### 24.3. Không ACK trên onNext trước khi giao dịch hoàn tất

Một `Mono<Void>` hoàn thành không phát `onNext` nào; việc dựa vào `doOnNext` để ACK có thể bỏ ACK hoặc ACK ở sai thời điểm. Nếu một transaction cần commit, ACK chỉ sau khi publisher signal hoàn tất **với semantics xác nhận của adapter**. `doFinally(CANCEL)` không chứng minh effect rollback.

### 24.4. Giới hạn số event đang xử lý

~~~java
Flux.fromIterable(events)
    .flatMap(event -> sink.apply(event), 8);
~~~

`flatMap(...,8)` giới hạn inner subscriptions trong **một Flux subscription**, không phải giới hạn toàn process/cluster. Nếu cùng aggregate có events v7/v8 phụ thuộc thứ tự, `flatMap` còn có thể reorder. Dùng partition key/`concatMap` theo aggregate hoặc version guards; đặt global in-flight limits, broker prefetch/backpressure, max pages/bytes và deadline.

### 24.5. Cache signal không là inbox bền

`Mono.cache()` có thể chia sẻ một signal trong lifetime của **cùng Mono object**, nhưng JVM restart, request mới hoặc worker mới không dùng cache đó. Không dùng Reactor cache, local `Set<eventId>` hoặc in-process synchronized như nền tảng exactly-once cross-process.

## 25. Bảo mật trong event/CDC pipeline

Một event có thể chứa địa chỉ, email, payment metadata và tenant identifiers. Duplication/replay không có nghĩa mọi worker được quyền đọc toàn bộ payload.

- **Least privilege:** relay chỉ đọc source/outbox cần thiết; consumer chỉ ghi target projection và inbox theo scope.
- **Tenant isolation:** identity từ nguồn đã được xác thực; kiểm tra `tenantId` khi dựng key/query, không chấp nhận event giả từ producer không tin cậy.
- **Transport:** TLS, certificate verification và auth/rotation cho MongoDB, Redis, Cassandra, Neo4j và broker.
- **Payload minimalism:** gửi fields cần cho projection, không sao chép payment secrets sang graph/cache/log.
- **DLQ/quarantine:** redact payload, mã hóa/giới hạn quyền, retention theo chính sách.
- **Replay authorization:** ai được phát lại sự kiện cũ, từ offset nào và vào projection generation nào?
- **Deletion:** privacy delete/tombstone phải được áp dụng cả cho rebuild và data retained ở indexes/backup.

### 25.1. Không để IDs thành metric labels

Đừng gắn raw eventId, customerId, email hoặc orderId vào Prometheus labels: cardinality lớn và nguy cơ lộ PII. Dùng `store`/`consumer`/`eventType`/`outcome`/`tenantTier`; chi tiết event chỉ trong trace/log được kiểm soát.

## 26. Observability: biết có nhận lại và có áp dụng lại hay không

Một dashboard có ích không chỉ đếm “messages consumed” mà phải phân biệt **delivery, attempts và effects**:

| Metric đề xuất | Mục đích |
|---|---|
| `consumer_deliveries_total` | Mỗi lần broker giao event |
| `consumer_apply_attempts_total` | Handler bắt đầu target I/O |
| `consumer_applied_total` | Effects confirmed |
| `consumer_already_applied_total` | Replay được xác minh |
| `consumer_stale_event_total` | Version cũ bị bỏ |
| `consumer_version_gap_total` | Thiếu predecessor/baseline |
| `consumer_data_conflict_total` | Cùng identity/version nhưng payload khác |
| `consumer_unknown_outcome_total` | Commit status chưa chắc chắn |
| `consumer_retry_total` | Bounded retry attempts |
| `consumer_dlq_total` | Event đã chuyển quarantine/DLQ |
| `consumer_lag_seconds` | Độ trễ giữa source commit và projection apply |
| `consumer_oldest_pending_age_seconds` | Phát hiện backlog stuck |
| `consumer_inflight_operations` | Tải tại từng target |
| `consumer_checkpoint_frontier` | Offset đã confirmed liên tục |
| `consumer_reconciliation_mismatches_total` | Source/target drift |
| `consumer_delete_sla_breaches_total` | Deletes chậm quá policy |

Đây là **tên metrics đề xuất**, không khẳng định driver có sẵn đúng các metric này. Phân tách **lag giữa source→broker**, **broker→consumer**, **consumer→target visible** khi cần; commit target không tự nghĩa search đã refresh.

### 26.1. Trace theo logical event, không theo một network request

Sử dụng correlation ID/baggage được truyền qua outbox/CDC/broker tới consumer; mỗi delivery/attempt có span riêng nhưng giữ `eventId` trong log/traces có quyền truy cập kiểm soát. Khi consumer báo `ALREADY_APPLIED`, người vận hành cần tìm được **attempt đầu đã áp dụng** và target receipt/version.

### 26.2. Không chỉ đo duplicate ratio

Duplicate ratio cao có thể do crash/rebalance, broker policy hoặc replay có chủ đích. Quan trọng hơn là **duplicated business effects** phải gần zero theo invariant, **stale updates** không được ghi lùi, **conflicts** có owner và reconciliation không có backlog vĩnh viễn.

## 27. Runbook: tại sao một event xử lý nhiều lần?

~~~mermaid
flowchart TD
    A["Event e-42 xử lý hơn một lần"] --> B{"Cùng eventId và cùng payload?"}
    B -- "Không" --> C["DATA_CONFLICT / producer identity bug"]
    B -- "Có" --> D{"Target receipt/version có đúng?"}
    D -- "Có" --> E["ALREADY_APPLIED: ACK safely"]
    D -- "Không" --> F{"Effect có thể đã commit nhưng mất ACK?"}
    F -- "Có" --> G["Reconcile source/target before retry"]
    F -- "Không" --> H{"Có lỗi schema/permission/gap?"}
    H -- "Có" --> I["Quarantine / upcast / replay missing data"]
    H -- "Không" --> J["Retry bounded with stable identity"]
    G --> K["Repair drift and inspect consumer offset"]
    J --> K
~~~

### 27.1. Trình tự điều tra

1. Xác định nguồn có thẩm quyền: event có thật, `eventId`/aggregateVersion duy nhất theo protocol?
2. Xem outbox/CDC relay có publish lại sau mất ACK/checkpoint không.
3. Xem broker offset, consumer group rebalance, DLQ replay, manual backfill.
4. Xem target receipt/sourceVersion/hash và mức read consistency.
5. Phân loại exact replay/stale/version gap/identity conflict.
6. Nếu có timeout sau write, đối soát effect; không giả định chưa commit.
7. Kiểm tra retry nhiều lớp và concurrent workers.
8. Chỉ tiến offset/ACK khi xử lý hoặc durable quarantine đã an toàn.
9. Nếu projection thiếu/cũ, sửa từ source snapshot/change log qua idempotent repair.

### 27.2. Một duplicate có thể là dấu hiệu hệ thống đang phục hồi đúng

Sau broker rebalance hoặc CDC restart, vài events được giao lại có thể là bình thường. Nếu target trả `ALREADY_APPLIED` với checksum/version đúng và consumer ACK an toàn, đó là **tín hiệu idempotency hoạt động**, không cần “loại bỏ mọi duplicate trước khi giao”.

## 28. Unit test: một mô hình idempotency có thể kiểm chứng

Một test thuần Java giúp thấy chính xác **hai event cùng identity** được xử lý thế nào, trước khi tích hợp database. Đây **không thay cho transaction/CAS của MongoDB/Redis/Cassandra/Neo4j**.

### 28.1. In-memory inbox demo

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class FakeInbox {
    private final ConcurrentHashMap<String, String> seen =
        new ConcurrentHashMap<>();
    private final AtomicInteger applied = new AtomicInteger();

    ApplyOutcome apply(
        String eventKey,
        String payloadHash
    ) {
        String existing = seen.putIfAbsent(
            eventKey, payloadHash
        );
        if (existing == null) {
            applied.incrementAndGet();
            return ApplyOutcome.APPLIED;
        }
        return existing.equals(payloadHash)
            ? ApplyOutcome.ALREADY_APPLIED
            : ApplyOutcome.DATA_CONFLICT;
    }

    int appliedCount() {
        return applied.get();
    }
}
~~~

**Cảnh báo quan trọng:** Fake này có thể fail safety nếu JVM crash **sau `seen.putIfAbsent` nhưng trước `applied.incrementAndGet`**. Trong memory, hai operations đó không có transaction chung dù `putIfAbsent` là atomic đối với map. Test chỉ chứng minh identity/filtering ở một process; production phải bảo vệ **effect + receipt** ở một DB atomic scope.

### 28.2. JUnit kiểm tra duplicate và identity conflict

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FakeInboxTest {
    @Test
    void replayDoesNotCountTwiceInOneProcess() {
        FakeInbox inbox = new FakeInbox();

        assertEquals(
            ApplyOutcome.APPLIED,
            inbox.apply("T-01|evt-42", "hash-a")
        );
        assertEquals(
            ApplyOutcome.ALREADY_APPLIED,
            inbox.apply("T-01|evt-42", "hash-a")
        );
        assertEquals(
            ApplyOutcome.DATA_CONFLICT,
            inbox.apply("T-01|evt-42", "hash-b")
        );
        assertEquals(1, inbox.appliedCount());
    }
}
~~~

Với một integration test, thay FakeInbox bằng target có unique receipt+effect và **khởi động lại process giữa hai attempts**. Một test in-memory pass không chứng minh at-least-once processing đúng khi crash/failover.

### 28.3. Bảo vệ version theo phép toán nguyên tử mô phỏng

~~~java
import java.util.concurrent.atomic.AtomicReference;

record State(long version, String status, String hash) {}

final class FakeLatestState {
    private final AtomicReference<State> current =
        new AtomicReference<>(new State(0, "UNKNOWN", ""));

    ApplyOutcome apply(State incoming) {
        for (;;) {
            State old = current.get();
            if (incoming.version() < old.version()) {
                return ApplyOutcome.STALE_EVENT;
            }
            if (incoming.version() == old.version()) {
                return incoming.hash().equals(old.hash())
                    ? ApplyOutcome.ALREADY_APPLIED
                    : ApplyOutcome.DATA_CONFLICT;
            }
            if (current.compareAndSet(old, incoming)) {
                return ApplyOutcome.APPLIED;
            }
        }
    }

    State snapshot() {
        return current.get();
    }
}
~~~

`AtomicReference.compareAndSet` mô phỏng atomic state transition trên **một JVM**. Trong production, dùng **server-side conditional writes/transactions** ở target store; local CAS không bảo vệ nhiều service replicas.

### 28.4. Test thứ tự v8 rồi v7

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LatestStateOrderTest {
    @Test
    void lateOldEventCannotOverwriteNewState() {
        FakeLatestState target = new FakeLatestState();
        assertEquals(
            ApplyOutcome.APPLIED,
            target.apply(new State(8, "PAID", "h8"))
        );
        assertEquals(
            ApplyOutcome.STALE_EVENT,
            target.apply(new State(7, "PENDING", "h7"))
        );
        assertEquals(
            ApplyOutcome.ALREADY_APPLIED,
            target.apply(new State(8, "PAID", "h8"))
        );
        assertEquals(
            ApplyOutcome.DATA_CONFLICT,
            target.apply(new State(8, "CANCELLED", "other"))
        );
        assertEquals(8, target.snapshot().version());
        assertEquals("PAID", target.snapshot().status());
    }
}
~~~

Test này chứng minh **latest snapshot semantics**. Nó không đúng với audit ledger bắt buộc lưu từng event. Với full snapshot có thể cho phép version gap; với delta phải bổ sung gap test.

## 29. Integration/failure-injection test matrix

| Tình huống | Hành động trong sandbox | Điều bắt buộc chứng minh |
|---|---|---|
| Exact replay | Gửi e-42 hai lần | Một effect đúng theo contract, lần hai ALREADY_APPLIED |
| Identity conflict | Cùng eventId, hash khác | DATA_CONFLICT và không sửa state |
| Out-of-order | Gửi v8 rồi v7 | Latest-state target không lùi v7 |
| Version gap (delta) | Chỉ nhận v8 khi thiếu v7 | Không apply delta mù |
| Đồng thời hai workers | Cùng gửi e-42 qua barrier | Atomic receipt/guard ngăn double effect |
| Crash sau receipt trước effect | Inject kill tại điểm rủi ro | Một transaction rollback hoặc recovery rõ; không false ACK |
| Crash sau effect trước ACK | Kill consumer sau DB commit | Redelivery idempotent |
| Connection reset sau commit | Proxy cắt response | UNKNOWN_OUTCOME được đối soát |
| Redis Lua duplicate | Gọi script hai lần cùng hash | Một state update, lần hai ALREADY_APPLIED |
| Redis Lua hash conflict | Cùng version khác hash | Không ghi đè payload |
| Cassandra LWT | Hai insert same PK | Một applied, một false và payload được kiểm tra |
| Cassandra counter retry | Lặp increment cố ý | Thấy nguy cơ double count khi thiếu receipt |
| Neo4j unique receipt | Hai transactions cùng eventKey | Không tạo hai receipt/graph effects |
| Neo4j v8→v7 | Hai valid eventIds | Cần version/order guard, không chỉ unique receipt |
| Source delete v9 rồi upsert v8 | Replay sau tombstone window | Không resurrect record |
| Inbox TTL hết hạn | Replay từ broker lâu ngày | Guard/retention strategy vẫn đúng |
| CDC checkpoint sớm | Crash sau lưu offset trước broker publish | Test chứng minh nguy cơ mất event và policy tránh |
| Broker ACK sớm | Crash sau ACK trước target commit | Không được mất event trong đúng implementation |
| Kafka rebalance | Kill worker giữa DB write và offset commit | Recovery/replay không nhân business effect |
| Backfill + CDC overlap | Update source trong snapshot scan | Bắt đủ change và tránh stale output |
| Schema v1 replay ở consumer v3 | Upcast/validation | Không silently default sai business state |
| Target unavailable | Redis/Cassandra/Neo4j outage | Backlog/limit/retry, source owner vẫn commit |
| DLQ replay | Sửa bug và phát lại old records | Receipt/generation scope đúng |
| Privacy delete | Delete rồi rebuild | PII không tái xuất hiện |

### 29.1. Test đúng thứ cần chứng minh

Không chỉ assert handler gọi một lần hoặc `StepVerifier.verifyComplete()`. Phải đọc **database effect thực**:

- Còn bao nhiêu documents/nodes/rows?
- Counter tăng bao nhiêu?
- Stored `sourceVersion`, checksum và event IDs đúng không?
- Có receipt dù effect không tồn tại, hoặc effect không có receipt không?
- Consumer có ACK/commit offset đúng sau effect không?

Một số DBs có consistency/replication delays; dùng polling có deadline/consistency phù hợp để tránh flaky tests, không dùng sleep cố định rồi kết luận hoàn tất.

### 29.2. Kiểm tra nhiều concurrent instances

Sử dụng hai hoặc nhiều workers/processes, inject barrier để cho cùng eventId chạy đồng thời. Một unit test với synchronized trong một JVM không đại diện cho race khi chạy Kubernetes pods. Quan sát lock/LWT/unique constraint behavior của **database triển khai thật**.

### 29.3. Không thực hiện fault injection trên production

Chaos network, kill process, xóa Redis key, reset Cassandra cluster và delete-by-query phải chạy trong sandbox/QA có isolation và quy trình được phép. Trong bước soạn Knowledge này **chưa chạy** test nào hoặc thực thi tác vụ trên hệ thật.

## 30. Bài tập tình huống: viết consumer nhận thay đổi an toàn

**Bối cảnh:** một hệ thống Java Commerce Service dùng MongoDB làm nguồn Order, outbox/CDC đẩy `OrderCreated`/`OrderPaid`/`OrderDeleted` qua Kafka. Redis giữ latest order status, Cassandra lưu timeline, Neo4j giữ quan hệ Customer–Order–Product; Elasticsearch/OpenSearch cung cấp full-text search. Producer đảm bảo mỗi Order có aggregateVersion tăng, nhưng events có thể được giao **lặp và sai thứ tự**.

### Bài A — Phân loại duplicates

~~~json
[
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"PAID","checksum":"h8"},
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"PAID","checksum":"h8"},
  {"eventId":"e7","aggregateId":"O-42","aggregateVersion":7,"status":"PENDING","checksum":"h7"},
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"CANCELLED","checksum":"bad"}
]
~~~

Nếu Redis đang ở v7 và messages đến đúng thứ tự trên, hãy phân loại `APPLIED`, `ALREADY_APPLIED`, `STALE_EVENT` và `DATA_CONFLICT`. Cùng `eventId` với payload khác có được coi là duplicate hợp lệ không?

### Bài B — Đổi thứ tự inbox/effect

Consumer kiểm tra inbox ở MongoDB, tăng Redis counter, rồi ghi inbox receipt. Có hai workers và một worker crash giữa hai thao tác.

**Yêu cầu:** vẽ hai lịch xử lý gây sai count, giải thích vì sao đảo thứ tự vẫn sai và đề xuất effect/receipt cùng Redis Lua hoặc event aggregate thay vì cross-database receipt.

### Bài C — Kafka offset

Consumer poll offsets 100,101,102. Sau khi xử lý:

~~~text
100: APPLIED
101: RETRYABLE_FAILURE
102: APPLIED
~~~

**Yêu cầu:** có được commit next offset 103 không? Nếu 101 được lưu vào một durable retry topic/queue có xác nhận, điều gì phải được lưu để không mất event khi consumer tiến offset?

### Bài D — MongoDB inbox transaction

Viết Java driver sync code cập nhật OrderSummary từ v7→v8 và insert inbox receipt e8 **trong cùng MongoDB transaction**. Hãy giải thích điều gì xảy ra nếu:

1. Receipt insert duplicate.
2. Version condition không khớp.
3. DB commit nhưng response mất.
4. Handler bị gọi lại sau broker rebalance.
5. Target summary chưa tồn tại.

### Bài E — Redis version Lua

Áp dụng script phần 12 cho Redis hash v7, rồi lần lượt gửi v8, v8 cùng hash, v7, v8 hash khác. **Yêu cầu:** ghi các outcome, kiểm tra Redis không ghi lùi, và giải thích vì sao event v9 full snapshot có thể cập nhật v7 dù thiếu v8.

### Bài F — Cassandra ledger

Thiết kế table theo `(tenant_id,order_id)` partition và `aggregate_version` clustering. Hai workers cùng nhận e8. **Yêu cầu:** dùng `IF NOT EXISTS`, kiểm tra `wasApplied()` và payload; giải thích tại sao receipt ở partition khác không bảo vệ atomicity của timeline write.

### Bài G — Neo4j projector

Một listener dùng `MERGE (o:Order {...}) SET o.totalPaid=o.totalPaid+100`. **Yêu cầu:** chỉ ra vì sao MERGE không chống lặp, thêm unique AppliedEvent receipt cùng transaction và phân biệt bảo vệ exact replay với bảo vệ ordering v8/v7.

### Bài H — Delete, replay và privacy

Order O-42 v9 đã bị xóa khỏi Search index. Sau nhiều ngày, một DLQ consumer nhận lại v8. **Yêu cầu:** giải thích rủi ro tombstone hết hạn, đề xuất deletion ledger/authoritative check và chính sách không tái lộ PII khi reindex.

### Bài I — Snapshot + CDC

Backfill quét Order v7 lúc 09:10; nguồn cập nhật v8 lúc 09:12, job kết thúc 09:30. **Yêu cầu:** chọn source watermark, bắt changes song song, dùng version guard cho overlap, xác minh index trước cutover. Điều gì sai nếu chỉ dựa vào `now()` của Java làm CDC cursor?

### Bài J — Payload schema migration

Event schemaVersion=1 chỉ có `amount=12500` (đơn vị cent), nhưng consumer v3 yêu cầu `totalMinorUnits` và `currency`. **Yêu cầu:** viết policy upcast/validation, xử lý currency missing, đảm bảo checksum không đổi vô cớ giữa retries, và phân biệt schema migration với business aggregateVersion.

### Bài K — Timeout sau commit

Consumer ghi e8 vào MongoDB nhưng mạng mất ACK. Sau restart, cùng event tới lại. **Yêu cầu:** giải thích vì sao không được tự gọi `delete` để “bù” hoặc retry tăng counter, cách đọc receipt/version và khi nào đánh dấu `UNKNOWN_OUTCOME`.

### Bài L — Thiết kế API và độ mới

Order Service trả success ngay sau MongoDB commit, còn Redis cache và Neo4j graph cập nhật trễ vài giây. **Yêu cầu:** nêu API nào đọc source owner để bảo đảm thông tin giao dịch mới nhất; API nào có thể công bố eventual consistency; cách giám sát projection lag và reconcile.

### Bài M — Cross-tenant attack

Một worker bị gửi event e8 của tenant T-02 nhưng key target bị tính thành tenant T-01. **Yêu cầu:** đề xuất validation nguồn, canonical scoped identity, least-privilege auth, chống key collisions và test không được tác động sang tenant khác.

### Bài N — Reactive retry

~~~java
Mono<Void> operation = Mono.defer(
    () -> redisTemplate.opsForValue()
        .increment("paidCount")
        .then()
);
return operation.retry(2);
~~~

**Yêu cầu:** giải thích số increments có thể xảy ra, tại sao `Mono.defer` chỉ hoãn tạo operation mà không ngăn lặp, và cách thay bằng idempotent event projection với receipt/version.

## 31. Hướng giải tham khảo và lựa chọn theo mục đích

| Bài | Kết luận cần đạt |
|---|---|
| A | v8 đầu APPLIED, v8 replay ALREADY_APPLIED, v7 STALE, cùng v8 khác hash DATA_CONFLICT |
| B | Check-then-act và crash window; receipt/effect phải cùng atomic scope hoặc effect tự idempotent |
| C | Không commit vượt qua 101 nếu chưa có durable retry ownership; next offset/frontier đúng |
| D | Receipt+effect cùng tx, duplicate/condition phải phân loại, unknown commit cần đọc lại |
| E | Lua so version+hash atomically, full snapshot có thể nhảy version theo policy |
| F | Stable primary key và LWT; false kiểm tra payload, không nhầm with network error |
| G | MERGE node không chặn phép cộng; unique receipt transaction cho exact replay, version guard cho ordering |
| H | Durable deletion ledger/source tombstone và policy privacy khi rebuild |
| I | CDC watermark + snapshot + catch-up + reconciliation, không dùng local clock làm cursor |
| J | Upcast có quy tắc, missing currency không tự đoán, checksum canonical và schemaVersion riêng |
| K | UNKNOWN_OUTCOME; đọc receipt/state, không bù/xóa mù hoặc retry non-idempotent effect |
| L | Detail/command hỏi owner; cache/graph/search có lag và metrics |
| M | Tenant scope trong identity, authorization, isolation tests và validation |
| N | Cold source resubscribe tạo requests mới; Redis increment phải dedup hoặc tính lại từ source |

### 31.1. Chọn công cụ phù hợp từng effect

| Đích và mục tiêu | Cách làm ưu tiên | Không nên dùng |
|---|---|---|
| MongoDB latest summary | Conditional update theo sourceVersion, transaction inbox nếu nhiều docs | `find` rồi `save` không CAS |
| MongoDB audit event | Stable `_id`/unique index và payload check | ID ngẫu nhiên mỗi replay |
| Redis latest state | Lua/Function version+hash hoặc idempotent SET snapshot | INCR để tính lại status |
| Redis paid count | Receipt + effect cùng Lua/same slot hoặc derive from source | GET receipt → INCR → SET receipt rời |
| Cassandra timeline | Stable full primary key, LWT nếu cần kiểm tra conflict | Counter batch hoặc timestamp tự sinh thay event ID |
| Cassandra latest state | Conditional LWT theo version/same partition | Ghi snapshot cũ bằng last-write-wins mù |
| Neo4j graph fact | Unique event receipt + graph change trong một transaction | MERGE + increment không guard |
| Search document | Stable `_id`, sourceVersion/external version, deletion policy | Unconditional index old event |
| Multi-store read models | Outbox/CDC + idempotent consumers | Một transaction tưởng tượng xuyên các stores |

### 31.2. Ba câu hỏi trong code review

1. **Identity:** một logical event được nhận bao nhiêu lần vẫn có cùng identity/payload contract chứ?
2. **Atomic boundary:** dedup check/receipt có được ràng buộc với **effect thật** không, và ranh giới đó là database nào?
3. **Recovery:** sau crash, mất ACK, gap, delete hoặc replay dài hạn, target được xác minh/sửa từ nguồn thế nào?

Nếu chưa trả lời được, một bộ nhớ cache “processed IDs” trong JVM hoặc một broker option tên “exactly-once” chưa giải quyết correctness của consumer.

## 32. Checklist production cho idempotent change consumer

1. **Ownership:** nguồn có thẩm quyền cho từng aggregate và effect đã được chỉ rõ?
2. **Consumer purpose:** đây là latest-state projection, audit ledger, counter, notification hay command?
3. **Delivery semantics:** broker/CDC có at-least-once, checkpoint/ACK/rebalance contract nào?
4. **Event ID:** mỗi logical event có stable `eventId` không đổi qua retry/replay?
5. **Aggregate identity:** tenantId + aggregateId canonical hóa, không va chạm/chồng tenant?
6. **Consumer scope:** receipt không bị dùng chung sai giữa Redis, Cassandra, Neo4j và search projectors?
7. **Source version:** có per-aggregate monotonic version hoặc thứ tự có thẩm quyền?
8. **Schema version:** tách khỏi aggregateVersion và projection-generation version?
9. **Payload:** có validation/upcaster và không tự default unknown values nguy hiểm?
10. **Payload hash:** canonicalization có ổn định với retries, Java versions và schema migration?
11. **Duplicate:** replay exact event được xác minh, không chỉ so ID?
12. **Conflict:** cùng eventId/version khác payload dẫn tới DATA_CONFLICT, không tự chọn một bản?
13. **Ordering:** late v7 không ghi đè v8 trên latest-state projection?
14. **Gap:** delta cần predecessor có bị apply mù khi thiếu v7?
15. **Effect scope:** receipt và effect nằm trong cùng atomic scope khi khả thi?
16. **MongoDB:** transaction receipt+projection có cùng session, unique constraint/conditional update?
17. **MongoDB callback:** không gửi external side effects trong callback có thể bị retry?
18. **Redis:** snapshot Lua/Function so sourceVersion + hash atomically?
19. **Redis counter:** receipt và increment không bị tách thành hai writes rời?
20. **Redis Cluster:** multi-key script/receipt có cùng hash slot nếu cần?
21. **Redis TTL:** receipt không hết hạn trước replay horizon nếu không có guard khác?
22. **Cassandra:** ledger dùng stable partition/clustering keys và không overwrite khác payload tùy ý?
23. **Cassandra LWT:** `wasApplied=false` được phân loại, không coi như lỗi mạng?
24. **Cassandra counter:** tránh blind retry counter increments?
25. **Neo4j:** unique event receipt + graph mutation trong cùng transaction?
26. **Neo4j MERGE:** không coi MERGE node là bảo đảm increment đúng một lần?
27. **Search:** document ID/version ổn định; version conflict không tự là success?
28. **Deletion:** late upsert không hồi sinh record bị xóa?
29. **Privacy:** reindex/backups/receipts tuân thủ deletion/retention policy?
30. **CDC:** resume tokens/offsets được checkpoint sau publish bền?
31. **Snapshot:** backfill và CDC overlap có watermark đủ chuẩn, không mất changes?
32. **Broker:** ACK offset chỉ sau target effect confirmed/already-applied hoặc durable quarantine?
33. **Frontier:** parallel processing không commit vượt qua gap chưa được sở hữu bền?
34. **Multi-instance:** unique/CAS/transaction bảo vệ races xuyên pods, không chỉ synchronized JVM?
35. **Unknown outcome:** timeout/cancel được đối soát bằng stable IDs trước retry?
36. **Retry policy:** backoff/jitter/deadline, SDK retry và broker redelivery budgets được tính?
37. **Backpressure:** in-flight, batch size, memory, partition fan-out và queue retention có giới hạn?
38. **DLQ:** có owner, alert, replay procedure và giới hạn PII trong quarantine?
39. **Reconciliation:** có đường so source vs target theo ID/version/hash, repair an toàn?
40. **Metrics:** deliveries, attempts, applied, replay, stale, gap, conflict, unknown và lag được đo riêng?
41. **Tenant auth:** chỉ xử lý events từ nguồn đáng tin, keys/queries có scope tenant?
42. **Testing:** integration tests có crash sau commit trước ACK, two workers, version gap, delete/rebuild?
43. **Deployment:** schema/index/unique constraints tạo trước consumer code và có migration plan?
44. **Rollback:** projection generation/receipt scope giúp rollback/rebuild mà không mất hoặc nhân events?
45. **Documentation:** API công bố độ mới/eventual consistency và cách tra source khi cần dữ liệu ngay?

## 33. Ghi nhớ

**Một event được nhận nhiều lần không phải điều bất thường trong hệ thống có retry và at-least-once delivery.** Mục tiêu thực tế không phải “ngăn tuyệt đối mọi duplicate trên đường mạng”, mà là **mọi lần thực thi lại cùng một thay đổi đều giữ đúng business invariant**.

Hãy dùng **eventId ổn định** để nhận diện một logical event, **aggregateVersion** để xử lý thay đổi đến sai thứ tự và **payload checksum** để phát hiện identity conflict. Với latest-state projection, có thể dùng **server-side version guard**; với audit ledger, cần **stable event record identity**; với counter/notification, cần receipt hoặc cách dựng lại hiệu ứng phù hợp.

**Receipt và effect chỉ an toàn nếu atomic scope thực sự bao trùm chúng.** MongoDB transaction có thể ghi inbox cùng projection; Redis Lua có thể kiểm tra version và cập nhật hash trong một server-side execution; Cassandra LWT giúp bảo vệ conditional mutation trong scope hỗ trợ; Neo4j có thể tạo unique receipt node và graph effect trong cùng transaction. **Không có cơ chế nào trong số đó tự bảo vệ một effect ở database khác**.

Với CDC/broker, **commit source/outbox trước, publish/checkpoint an toàn, apply/verify target trước, ACK consumer sau**. Nếu commit thành công nhưng ACK mất, xử lý lại phải trả `ALREADY_APPLIED` hoặc thực hiện reconciliation, không tăng counter/gửi payment lần nữa. Khi xây projection từ snapshot + change stream, phải có watermark và version guards để chịu được overlaps, gaps và replay.

**Idempotency không giải quyết mọi thứ.** Nó không thay ordering, transaction isolation, authorization, deletion/privacy, retention, backpressure, capacity, schema compatibility hay data quality. Một consumer production cần **cơ chế nhận diện → áp dụng có điều kiện → xác nhận → ACK → giám sát → sửa lệch** có thể kiểm chứng bằng fault-injection tests.

### Tài liệu tham khảo chính thức để đối chiếu API và phiên bản

- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/)
- [MongoDB — Transactions](https://www.mongodb.com/docs/manual/core/transactions/)
- [MongoDB — Atomicity of Write Operations](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
- [MongoDB — watch() / resume tokens](https://www.mongodb.com/docs/manual/reference/method/db.collection.watch/)
- [Redis — Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Transactions and WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra Java Driver — Async Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j — Constraints](https://neo4j.com/docs/cypher-manual/current/constraints/)
- [Apache Kafka — Documentation and message delivery semantics](https://kafka.apache.org/documentation/)
- [Debezium — MongoDB Connector](https://debezium.io/documentation/reference/stable/connectors/mongodb.html)
- [Elasticsearch — Index API and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Project Reactor — Error handling and retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
