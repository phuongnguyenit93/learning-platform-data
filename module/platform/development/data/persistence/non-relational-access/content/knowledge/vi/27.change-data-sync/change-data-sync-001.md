# Đọc luồng thay đổi từ kho lưu trữ và phạm vi bảo đảm của từng cơ chế

## 1. Vì sao phải đọc thay đổi từ kho lưu trữ?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Khi một đối tượng thay đổi tại **nguồn dữ liệu có thẩm quyền**, các thành phần khác thường cần biết để cập nhật read model:

```text
Product service / MongoDB
    ├─ Product đã đổi tên → cập nhật Elasticsearch/OpenSearch index
    ├─ Product đã đổi giá → xóa/ghi đè Redis cache
    ├─ Product đã bị xóa → ẩn khỏi read model và kết quả tìm kiếm
    └─ Product mới → cập nhật quan hệ trong Neo4j

Order service / Cassandra
    ├─ Một event audit mới → chuyển sang data lake khi cần
    └─ Một trạng thái nghiệp vụ thay đổi → thông báo consumer phù hợp
```

Một cách đơn giản là sau mỗi `save()`, Java gọi lần lượt tất cả hệ liên quan. Nhưng **dual-write** có thể hỏng giữa chừng: MongoDB đã commit trong khi cache/graph/search index chưa đổi. Khi ứng dụng crash, HTTP response mất hoặc broker tạm ngừng, những thao tác không được phát lại sẽ làm projection lệch dữ liệu.

**Change Data Capture (CDC)** là nhóm kỹ thuật đọc những thay đổi đã được hệ lưu trữ ghi nhận, hoặc đọc event log được tạo đồng thời với thay đổi, rồi chuyển chúng tới consumers khác. Tuy nhiên không có một “CDC API thống nhất” cho cả MongoDB, Redis, Cassandra và Neo4j:

- Có cơ chế dựa trên **operation log/transaction log** và cho phép resume.
- Có cơ chế chỉ phát **notification tức thời**, subscriber offline là mất.
- Có cơ chế là **append-only stream do application tự ghi**, không phải tự theo dõi mọi update trong database.
- Có cơ chế chỉ phát **commit information/low-level mutation** mà chưa thành business event “OrderPaid”.
- Có cơ chế cần **connector, broker, plugin hoặc phiên bản server nhất định**.

**Luận điểm xuyên suốt:** trước khi nói “đồng bộ bằng CDC”, hãy chỉ ra chính xác **nguồn sự kiện, ranh giới commit, retention, ordering, cách lưu vị trí đã đọc, khả năng phát lại và điều gì xảy ra khi log hết hạn**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **CDC, change stream, commit log, keyspace notification, Redis Stream, transactional outbox** và business domain event.
2. So sánh phạm vi bảo đảm của **MongoDB Change Streams, Redis Pub/Sub/keyspace notifications/Streams, Cassandra CDC, Neo4j CDC**.
3. Giải thích **at-most-once, at-least-once, exactly-once ở phạm vi giới hạn**, ordering theo key/partition và **unknown outcome**.
4. Viết Java consumer có **stable event identity, resume token/checkpoint, error handling, bounded concurrency và idempotent apply**.
5. Phân biệt sự kiện **insert/update/replace/delete/invalidate** và giá trị **ảnh trước/ảnh sau**, hiểu hạn chế của fetch full document sau update.
6. Thiết kế **snapshot bootstrap + tail changes** mà không làm mất sự kiện trong giai đoạn backfill.
7. Xác định khi nào cần **outbox**, khi nào có thể dùng store-native stream và khi nào phải **reconciliation/rebuild**.
8. Kiểm thử process crash, stream disconnection, log retention expiry, duplicate delivery, reorder và delete rồi nhận event cũ.

### 1.2. Phạm vi phiên bản

Các ví dụ Java lấy **Java 17+**, MongoDB Java Reactive Streams Driver, Project Reactor/Spring Data ở các phiên bản tương thích làm nền. API MongoDB Change Streams yêu cầu topology và features phù hợp; Redis Pub/Sub/Streams có sẵn tùy server/version và client; Cassandra CDC thường đòi cấu hình và pipeline xử lý riêng; Neo4j CDC phụ thuộc **edition/phiên bản/tính năng CDC được hỗ trợ**. Không được suy rằng một tên class hoặc connector có trong mọi bản phát hành.

Hạn mức log retention, cách phân phối mutation, endpoint CDC, sự kiện trước/sau và behavior khi failover có thể khác nhau theo **server version, topology, connector và cấu hình**. Ví dụ minh họa tập trung vào các **hợp đồng và bẫy thiết kế**, không thay việc kiểm tra tài liệu của deployment cụ thể.

## 2. Bốn tầng của một luồng thay đổi

Hãy tách các tầng thay vì gọi chung là “event”:

1. **Nguồn phát sinh:** một thao tác ghi đã đến database hay chưa, có transaction không?

2. **Bản ghi thay đổi:** event nằm trong oplog/commitlog/stream hay chỉ được phát qua kênh notification tạm thời?

3. **Delivery đến consumer:** consumer nhận event qua cursor, connector, stream group, message broker nào, và có ack/offset/checkpoint không?

4. **Tác dụng ở đích:** consumer update Redis/Neo4j/search index, xử lý duplicate/out-of-order và lưu progress ra sao?

```mermaid
flowchart LR
    A[Business write] --> B[(Authoritative store)]
    B --> C[Database log / CDC feed / outbox]
    C --> D[Connector / broker / subscriber]
    D --> E[Java projector]
    E --> F[(Read model / cache / graph / search)]
    E --> G[Durable checkpoint / receipt]
    G -.resume.-> D
```

### 2.1. Sự kiện kỹ thuật khác business event

Giả sử MongoDB cập nhật:

```json
{
  "_id": "order-o-42",
  "status": "PAID",
  "revision": 21,
  "updatedAt": "2026-11-29T10:00:00Z"
}
```

Một **database change event** có thể nói “update field `status` từ giá trị nào đó sang `PAID`”. Một **business event** như `PaymentCaptured` còn cần giải thích ý nghĩa nghiệp vụ, operation ID, transaction/payment identity và các invariants được source xác nhận. Không suy rằng mọi update `status=PAID` đều tương đương “đã thu tiền thành công” nếu dữ liệu có thể đến từ migration hoặc admin correction.

| Loại thông tin | Ví dụ | Giới hạn |
|---|---|---|
| Physical/low-level mutation | Cập nhật bytes/column/field của row | Không tự có business intent |
| Database change event | Insert/Update/Replace/Delete của document | Không tự đảm bảo đầy đủ domain context |
| Outbox/domain event | OrderPaid với aggregate revision, event ID | Chỉ chính xác nếu ghi cùng transaction/invariant nguồn |
| Cache invalidation notification | Key product bị thay đổi | Không chứa full snapshot hoặc bảo đảm replay |
| Search projection command | Upsert ProductSearchDocument version 21 | Là **hành động tiêu thụ**, không phải log nguồn |

### 2.2. Sáu câu hỏi trước khi chọn công cụ

| Câu hỏi | Vì sao quan trọng? |
|---|---|
| Event được tạo **trước hay sau commit**? | Không muốn downstream thấy write đã rollback |
| Consumer offline thì **sự kiện còn không**? | Xác định log/stream retention và khả năng replay |
| Có **position/token** ổn định không? | Cần resume sau crash mà không mất đoạn |
| Có **thứ tự** trong phạm vi nào? | Ngăn revision cũ ghi đè revision mới |
| Đã xử lý event nhưng chưa checkpoint thì sao? | Quyết định idempotency và duplicate handling |
| Log retention bị vượt thì sao? | Cần bootstrap/reconciliation, không lặp retry token hết hạn mãi |

### 2.3. “Đọc liên tục” khác “đọc toàn bộ lịch sử”

Một feed cho phép subscribe từ **thời điểm hiện tại** không đồng nghĩa có thể tái dựng một bảng đã tồn tại hàng năm. Tương tự, log có replay cũng chỉ giữ records trong **cửa sổ retention**. Để tạo projection lần đầu hoặc sau outage dài, thường cần:

1. Snapshot/backfill của trạng thái nguồn.
2. Change capture từ một mốc phù hợp.
3. Catch-up/replay cho các thay đổi trong lúc backfill.
4. Chuyển sang continuous tailing.
5. Kiểm tra tính đúng bằng revision/count/sample/checksum.

## 3. Ma trận phạm vi bảo đảm: không đánh đồng mọi “stream”

| Cơ chế | Nguồn thay đổi | Có lưu sự kiện để replay? | Ordering thường có ý nghĩa | Lưu ý cốt lõi |
|---|---|---|---|---|
| **MongoDB Change Streams** | Oplog/stream thay đổi của replica set/sharded deployment | Resume **trong cửa sổ history** hợp lệ với token/operation | Theo semantics change stream; cần thận trọng tổng thứ tự khi nhiều nguồn/shards | Oplog expiration, invalidate, pre/post-images và fullDocument semantics |
| **Redis Pub/Sub** | Ứng dụng `PUBLISH` hoặc kênh Pub/Sub | **Không có durable replay** cho subscriber mất kết nối | Thông điệp theo channel/connection trong tình huống hoạt động, không bảo đảm durable global order | At-most-once delivery theo cơ chế Redis Pub/Sub, offline là mất |
| **Redis keyspace notifications** | Redis tự phát sự kiện keyspace/keyevent | **Không durable replay** | Thông báo tạm thời, không phải transaction history | Cần bật config; không phải feed đầy đủ mọi mutation có payload |
| **Redis Streams** | Application/producer gọi `XADD` | **Có lưu entries** cho đến khi bị trim/delete/expire | Thứ tự stream ID trong một stream | **Không tự CDC tất cả Redis keys**; consumer groups cần quản lý pending/ack |
| **Cassandra CDC** | Commitlog/CDC logs ở node cho tables bật CDC | Có staging/retention pipeline theo cấu hình; **không phải durable replay vô hạn** | Mutation/order theo partition/connector; không bảo đảm global total order | CDC là low-level feed, cần connector và quản lý disk/lag |
| **Neo4j CDC** | Transaction changes được tính năng CDC hỗ trợ đưa ra | Có resume/cursor trong history còn giữ theo version/config | Transaction/change ordering trong phạm vi API; phân vùng/cluster phải xét | Tính năng, edition, retention, selectors và payload tùy bản |
| **Transactional outbox** | Ứng dụng ghi event cùng transaction nguồn | Có thể lưu bền vững theo retention chính sách | Theo aggregate sequence khi thiết kế đúng | Business context rõ, phải có relay và idempotent consumer |

**Bảng này không hứa exactly-once end-to-end ở bất kỳ dòng nào.** Một API có cursor/ack không tự kết hợp commit của nguồn, checkpoint và mutation ở đích thành một giao dịch atomic xuyên datastore.

### 3.1. Ba tầng “độ bền”

1. **Write durability:** database ghi dữ liệu nguồn bền vững đến mức nào theo write concern/CL/transaction?
2. **Event durability:** record thay đổi có được giữ đủ lâu để consumer đọc lại không?
3. **Sink durability:** đích đã commit mutation chưa và có receipt/checkpoint không?

Ví dụ MongoDB Order được majority-committed không tự làm Redis Pub/Sub notification gửi đi sau đó trở thành durable. Ngược lại, Redis Stream giữ event nhưng nếu producer gọi `XADD` **sau** một transaction MongoDB và crash trước `XADD`, event vẫn có thể bị mất.

### 3.2. Các mức giao hàng theo kết quả quan sát

| Mô hình | Cách hình dung | Trade-off |
|---|---|---|
| **At-most-once** | Đánh dấu đã đọc trước hoặc không có replay; có thể mất khi lỗi | Tránh redelivery nhưng không bảo đảm đủ |
| **At-least-once** | Sau xử lý mới checkpoint/ack; crash giữa apply và ack làm đọc lại | Cần idempotent sink/dedup |
| **Exactly-once effect trong phạm vi xác định** | Mỗi logical event chỉ tạo một tác dụng nhờ transaction/condition/receipt | Cần mô tả phạm vi (cùng DB hoặc atomicity at sink), không tự là exactly-once xuyên bốn kho |

Một consumer có thể nhận message **nhiều lần** nhưng tạo **một effect** nhờ unique event ID, revision guard hoặc conditional update. Đây là mục tiêu thực dụng hơn khẩu hiệu “transport exactly once”.

## 4. Thiết kế event envelope và khóa đồng bộ

Một envelope đủ thông tin để rebuild/projection:

```json
{
  "eventId": "evt-20261129-001",
  "source": "mongo-orders",
  "namespace": "orders",
  "aggregateType": "ORDER",
  "aggregateId": "o-42",
  "tenantId": "t-7",
  "aggregateRevision": 21,
  "operation": "UPSERT",
  "schemaVersion": 2,
  "occurredAt": "2026-11-29T10:00:00Z",
  "payload": {
    "orderId": "o-42",
    "status": "PAID"
  }
}
```

Đây là **application-level event envelope**, không phải nguyên dạng của mọi MongoDB/Redis/Cassandra/Neo4j CDC event. Native stream metadata như MongoDB resume token, Redis Stream ID hoặc Neo4j CDC cursor nên được lưu **riêng** với event ID và mapping rõ ràng.

### 4.1. Business identity và event identity

- **Aggregate/business key:** `(tenantId, aggregateType, aggregateId)` xác định đối tượng dữ liệu.
- **Event ID:** xác định **một thay đổi logic**; không tạo UUID mới cho cùng event khi replay.
- **Revision:** số tăng đơn điệu trong phạm vi aggregate nếu source có thể đảm bảo; phục vụ phân giải thứ tự.
- **Cursor/offset/token:** vị trí đọc trong feed, **không luôn thay thế được event ID hoặc revision**.
- **Schema version:** để consumer phân biệt phiên bản payload và migrate/compatibility.

Nếu log chỉ có token opaque mà không có revision, cần xem nó có đủ cho yêu cầu ordering/dedup hay không. **Không tự biến byte token MongoDB hoặc Redis Stream ID thành business revision giữa hai kho**.

### 4.2. Event update khác snapshot mới nhất

Một event CDC có thể mô tả:

```json
{
  "type": "UPDATE",
  "documentKey": {"_id": "o-42"},
  "updatedFields": {"status": "PAID"},
  "removedFields": ["legacyFlag"]
}
```

Consumer dùng **delta** phải biết trạng thái trước đó và xử lý missing event/ordering. Nếu consumer chỉ cần **snapshot mới nhất**, có thể fetch authoritative document và upsert theo revision. Nhưng fetch sau đó có thể trả **trạng thái mới hơn** thay vì chính snapshot tại thời điểm event. Chọn phương pháp dựa trên contract; không trộn delta, snapshot và event timestamp tùy hứng.

### 4.3. Delete event cần tombstone và chính sách retention

Giả sử:

```text
rev21: UPDATE Order -> status PAID
rev22: DELETE Order
Delivery: rev22 rồi rev21
```

Nếu consumer delete projection sau rev22 rồi blind-upsert rev21, Order bị **hồi sinh**. Cần tombstone/ledger giữ revision xóa, hoặc fetch source và xác nhận hiện không còn Order. TTL của tombstone/receipt phải tương ứng cửa sổ retries/replay; token history của database không thay thế được business tombstone lâu dài.

### 4.4. PII, tenant và nguồn quyền

Change feed thường mang **dữ liệu nhạy cảm, thậm chí before/after images**. Không log raw events/tokens theo kiểu ai cũng đọc được, không đẩy fields dư thừa vào Redis/search/graph và không biến CDC thành kênh bypass authorization. Encrypt in transit/at rest, dùng least privilege đối với watch/streams/CDC readers và xác định retention của event log, DLQ, snapshots.

## 5. MongoDB Change Streams: thay đổi ở mức document và khả năng resume

### 5.1. Điều kiện để watch

MongoDB Change Streams đọc những sự kiện thay đổi từ deployment có hỗ trợ **replica set hoặc sharded cluster**, với driver/API tương ứng. Không giả định một MongoDB standalone được tạo để unit test luôn có hỗ trợ Change Streams như production. Các operations được phát ra trên **collection**, **database** hoặc phạm vi deployment tùy quyền/API và features.

Một logical flow:

```text
Java application
   -> MongoDB primary write
   -> oplog/change history
   -> watch() cursor
   -> Java CDC consumer
   -> destination projection
   -> checkpoint resume token
```

MongoDB change stream event có thể bao gồm `operationType`, `documentKey`, `_id` **resume token**, `ns`, `clusterTime`, `updateDescription` và tùy options là `fullDocument`/pre-/post-image fields. Cấu trúc cụ thể phụ thuộc loại operation, cấu hình và server version.

### 5.2. Các loại thay đổi thường gặp

| Operation | Dữ liệu thường có | Cách consumer nên hiểu |
|---|---|---|
| `insert` | Document key và post-image/document | Tạo projection theo identity/revision |
| `update` | Fields được thay đổi/loại bỏ; fullDocument tùy option | Không coi một delta như snapshot đầy đủ |
| `replace` | Tài liệu sau khi thay thế | Có thể upsert full projection nếu đủ schema |
| `delete` | Document key; pre-image khi có cấu hình phù hợp | Xóa/tombstone; phải giữ identity/ordering |
| `invalidate` | Tín hiệu stream/cursor bị vô hiệu khi namespace thay đổi như drop/rename theo semantics | Không retry mãi bằng cùng cursor; xử lý lifecycle namespace |
| DDL/expanded events khác | Tùy server version và option | Không giả định mọi event là CRUD document |

Ví dụ change stream event mô tả một update (rút gọn, **không phải toàn bộ BSON response**):

```json
{
  "_id": { "_data": "opaque-resume-token" },
  "operationType": "update",
  "ns": { "db": "commerce", "coll": "orders" },
  "documentKey": { "_id": "o-42" },
  "updateDescription": {
    "updatedFields": { "status": "PAID", "revision": 21 },
    "removedFields": ["legacyFlag"]
  }
}
```

**Resume token** trong `_id` của event là metadata do server cấp và có thể là BSON object với cấu trúc opaque. Không xây parser dựa vào chuỗi `_data` để suy “revision=21”, không sửa token và không giả định token có cùng ý nghĩa ở hai clusters khác nhau.

### 5.3. `fullDocument=updateLookup` không phải before/after snapshot tại thời điểm update

Khi Java bật `FullDocument.UPDATE_LOOKUP`, MongoDB có thể tra cứu phiên bản hiện tại của document sau update. Nhưng nếu document tiếp tục bị update hoặc delete trước khi lookup được thực hiện, **fullDocument có thể phản ánh trạng thái mới hơn hoặc không có document** theo semantics và race thực tế.

Ví dụ:

```text
T1  UPDATE o-42: status=PAID, revision=21
T2  UPDATE o-42: status=SHIPPED, revision=22
T3  CDC reader nhận event T1, fullDocument via updateLookup
T4  fullDocument có thể chứa revision=22
```

Vì vậy không lấy `fullDocument.revision=22` rồi tuyên bố đó là **snapshot chính xác lúc event revision 21**. Nếu yêu cầu ảnh tại thời điểm thay đổi, cần đánh giá pre-/post-images được cấu hình đúng cùng retention/cost và giới hạn của server/version, hoặc **business outbox** đã ghi snapshot cùng transaction.

### 5.4. Pre-/post-images là khả năng có điều kiện

MongoDB có tính năng change stream **pre-images/post-images** theo version/topology và cấu hình collection phù hợp. Khi bật, có thể lấy hình ảnh trước/sau thao tác trong những trường hợp được hỗ trợ, nhưng:

- Không có nghĩa mọi collection đã được bật mặc định.
- Lưu images làm tăng storage/retention responsibilities.
- Images có thể hết hạn hoặc không khả dụng khi resume muộn.
- Phải xem giới hạn kích thước change event và policy projection.
- Thông tin trước/sau không thay **business intent** của một command.

Nếu hệ cần kiểm toán chính xác việc thay đổi giá cũ→mới, domain event do source phát ra trong transaction có thể rõ nghĩa hơn một raw MongoDB field update.

### 5.5. Transaction visibility

Với các writes nằm trong MongoDB transaction được hỗ trợ, change stream phản ánh những thay đổi đã được commit theo semantics tương ứng; các writes bị rollback không nên bị consumer xem như committed changes để tạo projection. Tuy nhiên **không suy rằng một transaction nhiều document sẽ xuất hiện như một business event duy nhất**: một transaction có thể tạo nhiều change events. Consumer cần aggregate/operation ID riêng nếu nghiệp vụ yêu cầu cập nhật nhiều projections cùng một logical command.

### 5.6. Resume token được dùng khi nào?

Khi consumer đọc event và xử lý thành công, nó lưu **token của event đã xử lý** ở nơi bền vững. Sau restart:

```text
load checkpoint token T42
-> watch(resumeAfter=T42)
-> nhận các thay đổi tiếp theo khi history còn đủ
```

Các lựa chọn khởi động stream có semantics khác nhau:

| Tùy chọn | Dùng khi | Lưu ý |
|---|---|---|
| Không có token | Bắt đầu watch mới từ thời điểm phù hợp theo server | Không tự đọc lịch sử cũ đã xảy ra trước đó |
| `resumeAfter(token)` | Tiếp tục sau event được checkpoint hợp lệ | Token phải còn nằm trong history và phù hợp scope/options |
| `startAfter(token)` | Theo semantics phiên bản, có thể bắt đầu sau một event invalidate trong trường hợp được hỗ trợ | Không dùng thay cho resumeAfter vô điều kiện |
| `startAtOperationTime(time)` | Bắt đầu từ operation time phù hợp | Thời gian không luôn là định danh event duy nhất; history vẫn có giới hạn |

**Chỉ được dùng một trong các start/resume selectors tương thích trên một watch**, theo contract driver. Nếu token không còn hợp lệ do oplog đã cuốn, không có phép retry nào tự phục hồi lịch sử đã mất; phải **rebuild/reconcile**.

## 6. MongoDB Java Reactive Streams Driver: consume và checkpoint

### 6.1. Khởi tạo subscription một cách trì hoãn

Với MongoDB Reactive Streams Driver và Reactor:

```java
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Flux;

final class MongoOrderFeed {
    private final MongoCollection<Document> orders;

    MongoOrderFeed(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    Flux<ChangeStreamDocument<Document>> watchNow() {
        return Flux.defer(() ->
            Flux.from(orders.watch()
                .fullDocument(FullDocument.UPDATE_LOOKUP)));
    }
}
```

`MongoCollection<Document>` được lấy từ reactive MongoDB client dùng chung trong ứng dụng. `Flux.defer` làm rõ rằng ta **tạo/subscribe stream theo subscription**, không bắt đầu chạy một I/O bất đồng bộ ngay từ lúc khởi tạo singleton service. Driver quản lý cursor resource khi subscription được cancel/completed, nhưng vẫn cần kiểm tra đóng client và lifecycle trong integration test.

**Không tự gọi `watchNow().subscribe()` trong constructor hoặc startup bean** nếu không có supervisor quản lý disposable, retry budget, health, shutdown và checkpoint; một subscription bị lỗi rồi biến mất sẽ tạo “CDC silently stopped”.

### 6.2. Mở từ resume token BSON đã lưu

```java
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.BsonDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;

Flux<ChangeStreamDocument<Document>> resumeOrders(
        MongoCollection<Document> collection,
        BsonDocument resumeToken) {
    if (resumeToken == null) {
        throw new IllegalArgumentException("Resume token required");
    }
    return Flux.defer(() ->
        Flux.from(collection.watch().resumeAfter(resumeToken)));
}
```

Token cần được lưu **nguyên vẹn** bằng BSON hoặc representation round-trip không mất type. Không tự cắt token để lấy operation timestamp; không lấy token từ table khác/shard namespace khác rồi thử một cách vô nghĩa.

### 6.3. Checkpoint sau khi apply thành công

Định nghĩa abstraction có contract rõ:

```java
import org.bson.BsonDocument;
import reactor.core.publisher.Mono;

interface ResumeTokenStore {
    Mono<BsonDocument> load(String subscriptionId);
    Mono<Void> save(String subscriptionId, BsonDocument token);
}

interface OrderProjection {
    Mono<Void> apply(
        com.mongodb.client.model.changestream.ChangeStreamDocument<
            org.bson.Document> event);
}
```

Một pipeline xử lý **tuần tự** (không có per-event parallelism):

```java
import org.bson.BsonDocument;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<BsonDocument> consumeAndCheckpoint(
        Flux<com.mongodb.client.model.changestream.ChangeStreamDocument<
            org.bson.Document>> changes,
        OrderProjection sink,
        ResumeTokenStore checkpoints) {

    return changes.concatMap(event -> {
        BsonDocument token = event.getResumeToken();
        if (token == null) {
            return Mono.error(new IllegalStateException(
                "Change event without resume token"));
        }
        return sink.apply(event)
            .then(checkpoints.save("commerce-orders-projector", token))
            .thenReturn(token);
    });
}
```

**Điều được bảo đảm bởi thứ tự trên:** chương trình chỉ tiến checkpoint **sau khi Publisher `sink.apply(event)` báo hoàn tất**. Nhưng apply và checkpoint ở hai kho có thể **không atomic**:

```text
T1  apply event E42 vào Neo4j → thành công
T2  process crash trước khi save token E42
T3  restart từ token E41
T4  nhận lại E42
```

Do đó pipeline có **delivery/application at-least-once theo thiết kế recovery**, không phải exactly-once effect. Neo4j sink phải idempotent theo event ID/business revision, hoặc có ledger/constraint đủ mạnh. Nếu thay thứ tự và lưu token **trước** khi apply, crash sau checkpoint có thể **mất event**.

### 6.4. Không checkpoint vượt qua event đang xử lý nếu chạy song song

Phản mẫu:

```java
changes.flatMap(event ->
    sink.apply(event)
        .then(checkpoints.save(
            "orders", event.getResumeToken())),
    64);
```

Giả sử E42 xử lý chậm nhưng E43 xong trước và checkpoint E43. Nếu process crash khi E42 chưa xong, restart sau E43 có thể bỏ qua E42. Để giữ progress đúng:

1. Dùng `concatMap` cho một stream nếu throughput phù hợp.
2. Hoặc phân vùng/serialize theo aggregate key và dùng **contiguous acknowledged frontier** trước khi tiến checkpoint.
3. Không coi completion-order là source-order.
4. Nếu nguồn có nhiều partitions/shards, quản lý checkpoint đúng **đơn vị vị trí** của connector.

### 6.5. Bắt đầu với và không có checkpoint

Một logic khởi động:

```text
if checkpoint exists and is valid:
    resumeAfter(savedToken)
else if this is a brand-new projection:
    run coordinated bootstrap snapshot + catch-up
else:
    fail/rebuild/reconcile; DO NOT quietly watch from NOW
```

**Không có token** ở một consumer mới không đồng nghĩa “tất cả dữ liệu đã đồng bộ”; nếu database đã chứa Orders trước thời điểm subscribe, phải có một bước snapshot/bootstrap.

### 6.6. Driver auto-resume không thay ứng dụng quản lý state

MongoDB driver có thể tự thử resume change stream đối với một số resumable errors theo hợp đồng driver. Nhưng:

- Không thể mở lại nếu history cần thiết đã bị xóa.
- Không giải quyết lỗi mapping/data ở sink.
- Không biết event nào đã commit vào Neo4j/Redis/Cassandra.
- Không tự quản lý business revision, DLQ và cắt backlog.
- Không thể biến listener process crash thành exactly-once delivery.

Application vẫn cần **persistent checkpoint, error classification, metrics, failover/resume policy, idempotency và reconciliation**.

### 6.7. Event invalidate và thay đổi namespace

Khi collection bị drop/rename hoặc index/namespace lifecycle thay đổi theo semantics hỗ trợ, consumer có thể nhận invalidate và stream kết thúc. Không nên viết `retryWhen(retryForever)` và mong `resumeAfter` cùng token luôn thành công. Hãy quyết định:

- Namespace mới có được phép theo dõi không?
- Cần tạo collection/index lại hay đổi scope watch?
- Dữ liệu trước đó còn tồn tại theo cách nào?
- Có cần `startAfter` theo API/phiên bản?
- Phải bootstrap/rebuild nếu continuity không được bảo đảm?

Đây là sự cố **schema/lifecycle**, không chỉ là lỗi mạng tạm thời.

## 7. Redis Pub/Sub và keyspace notifications: sự kiện tức thời, không phải durable CDC

### 7.1. Redis Pub/Sub có semantics khác log lưu trữ

Redis Pub/Sub dùng `PUBLISH channel message` và `SUBSCRIBE channel`:

```text
Publisher                     Redis                 Subscriber A
   |  PUBLISH orders:update     |                         |
   +--------------------------->|------------------------>|
   |                            |                         |
   |                            | Subscriber A disconnect |
   |  PUBLISH orders:update     |     (offline)           |
   +--------------------------->|   no durable replay      |
```

Messages Pub/Sub **không được Redis lưu để consumer offline đọc lại**. Theo semantics Pub/Sub thông thường, delivery được mô tả theo hướng **at-most-once**: sự kiện có thể mất khi kết nối gián đoạn hoặc subscriber không nghe, không có consumer-group pending list để phát lại như Redis Streams.

**Không dùng Pub/Sub làm nguồn audit đáng tin cậy hoặc thay outbox** khi mỗi business event bắt buộc đến đủ. Nó phù hợp với notification tạm thời như “hãy refresh view/cache” nếu đã có fallback bằng TTL, cache miss hoặc reconciliation.

### 7.2. Keyspace notifications

Redis có thể phát **keyspace/keyevent notifications** cho các thao tác trên key khi cấu hình được bật, ví dụ một key hết hạn hoặc bị delete. Cấu hình qua `notify-keyspace-events` xác định nhóm sự kiện được phát. Tên kênh và event type phải theo cấu hình/server/cluster mode thực tế.

Ví dụ khái niệm:

```text
SET session:s-42 "..." EX 1800
...
Redis detects expiration of session:s-42
-> publish keyevent notification such as "expired"
-> active subscriber receives notification
```

Những điều **không được suy ra**:

- Expiration event đến **đúng thời điểm TTL bằng 0**. Redis phát hiện key hết hạn theo truy cập và cơ chế expiration nội bộ, có độ trễ.
- Mọi event đều chứa **giá trị key trước khi bị xóa**. Keyevent notification thường có **tên key/event**, không phải full document state.
- Subscriber offline có thể đọc lại sau. **Không**.
- Mỗi Redis Cluster node sẽ tự gửi tất cả notifications của toàn cluster tới một subscription duy nhất. Phạm vi node/cluster cần kiểm chứng; có thể phải subscribe nhiều nodes.
- Key expiry notification là “OrderCancelled” theo nghiệp vụ. **Không**; đó là tín hiệu key hết hạn.

### 7.3. Ví dụ Redis notification không đủ xây read model

Giả sử Redis cache Product có TTL và subscriber nghe `expired` để xóa Product khỏi Elasticsearch:

```text
MongoDB Product vẫn ACTIVE.
Redis cache key tự hết hạn.
Subscriber nhận expired.
Subscriber xóa Product khỏi search index.  <-- SAI.
```

Cache key hết hạn **không có nghĩa Product ở database nguồn đã bị xóa**. Các thay đổi của cache không phải nghiệp vụ nguồn. Không dùng eviction/expired events làm nguồn chính cho business deletion, payment or inventory state.

### 7.4. Trường hợp phù hợp

Pub/Sub/keyspace notifications có thể hỗ trợ:

- Báo cho nhiều instances rằng một bản cache vừa thay.
- Revalidate UI/dashboard theo tín hiệu best-effort.
- Quan sát một số sự kiện key expiration cho metrics/diagnostics.
- Làm “hint” để đọc lại nguồn, **không phải mệnh lệnh không thể thất lạc**.

Khi consumer offline, phải có cơ chế tự hồi phục: cache TTL, periodic refresh, version check hoặc durable stream/outbox khác.

### 7.5. Java reactive Redis Pub/Sub

Spring Data Redis có các abstraction reactive để subscribe Redis channels trong những phiên bản tương thích. Ví dụ minh họa ý tưởng API:

```java
import org.springframework.data.redis.connection.ReactiveSubscription;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.listener.ChannelTopic;
import reactor.core.publisher.Flux;

// Trong Spring Data Redis version có hỗ trợ API tương ứng:
Flux<ReactiveSubscription.Message<String, String>> messages =
    redisTemplate.listenTo(new ChannelTopic("product:invalidations"));
```

Kiểu message/method cụ thể và cách xử lý reconnect cần đối chiếu Spring Data Redis version. Bất kể Java framework có hỗ trợ reconnect tốt đến đâu, **Pub/Sub không trở thành durable feed** sau khi client tự reconnect; messages phát trong lúc mất kết nối vẫn không được replay.

## 8. Redis Streams: có replay nhưng **không tự là CDC**

### 8.1. Streams là append-only data structure do producer ghi

Redis Stream lưu entries khi producer gọi `XADD`. Ví dụ:

```text
XADD orders:events * type ORDER_PAID orderId o-42 revision 21
  -> 1795946400000-0
XADD orders:events * type ORDER_SHIPPED orderId o-42 revision 22
  -> 1795946400001-0
```

IDs trong ví dụ chỉ minh họa cú pháp `milliseconds-sequence`. ID có thứ tự trong một stream theo quy tắc Redis; **không phải business revision toàn hệ** và không đảm bảo ordering giữa hai streams/Redis clusters.

Nếu Product đổi trong MongoDB, **Redis không tự chạy XADD** trừ khi application/connector đã thiết kế luồng chuyển. Gọi Redis Streams là “CDC” chỉ phù hợp khi nói về **pipeline dùng Streams để chuyển những sự kiện đã được capture ở nguồn khác**, hoặc app đã ghi event trực tiếp theo transaction boundary rõ.

### 8.2. XREAD và XREADGROUP

| Cách đọc | Phạm vi | Lưu ý |
|---|---|---|
| `XREAD` với last ID | Một consumer đọc entries sau ID nhất định | Consumer phải lưu cursor/checkpoint; không tự có consumer group ack |
| `XREADGROUP` | Các consumers chia việc trong cùng consumer group | Delivered entries được theo dõi trong **Pending Entries List (PEL)** cho đến khi ack |
| `XACK` | Xác nhận entry đã xử lý trong group | **Không xóa stream entry**; chỉ gỡ pending record của group |
| `XPENDING` | Quan sát các entries đang pending | Hỗ trợ phát hiện consumer chết/chậm |
| `XCLAIM`/`XAUTOCLAIM` | Chuyển/claim công việc pending khi đủ điều kiện/version hỗ trợ | Không có nghĩa event trước đó chưa được apply tại sink |
| `XTRIM`/maxlen | Giới hạn số entries giữ lại | Có thể làm mất khả năng replay; cần tính retention |

### 8.3. Tạo consumer group từ đầu hoặc từ hiện tại

Khi tạo consumer group, điểm khởi đầu có ý nghĩa:

```text
XGROUP CREATE orders:events projectors 0 MKSTREAM
   -> group đọc lại entries từ đầu stream hiện còn.

XGROUP CREATE orders:events projectors $ MKSTREAM
   -> group bắt đầu với entries mới được thêm sau điểm hiện tại.
```

Nếu hệ đã có events mà tạo group với `$`, những entries cũ **không được tự động chuyển vào luồng xử lý mới** như thể “initial bootstrap” đã hoàn thành. Chọn start ID theo yêu cầu, runbook và cơ chế backfill.

### 8.4. Java Lettuce: producer XADD là thao tác async

Ví dụ với Lettuce client (phiên bản hỗ trợ các APIs bên dưới), connection được quản lý bởi application:

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.Map;
import reactor.core.publisher.Mono;

final class RedisStreamProducer {
    private final RedisAsyncCommands<String, String> redis;

    RedisStreamProducer(StatefulRedisConnection<String, String> connection) {
        this.redis = connection.async();
    }

    Mono<String> appendOrderEvent(
            String orderId, long revision, String eventId) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(
                redis.xadd("orders:events", Map.of(
                    "eventId", eventId,
                    "orderId", orderId,
                    "revision", Long.toString(revision),
                    "type", "ORDER_UPDATED"))));
    }
}
```

**Mục đích của `Mono.defer`** là không gửi XADD trước subscription. Nhưng nếu `appendOrderEvent()` được subscribe lại sau timeout, lệnh XADD lại có thể tạo **entry khác ID cho cùng logical event**, dù eventId trong fields giống nhau. Redis Streams **không tự áp unique constraint trên eventId của payload**. Muốn đúng một event theo eventId trong Redis, cần producer-side dedup phù hợp (chẳng hạn atomic script/ledger có retention), hoặc consumer idempotency.

### 8.5. Java Lettuce: đọc consumer group và ack sau xử lý

Một lần đọc batch từ group đã tạo:

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

interface OrderEventSink {
    Mono<Void> apply(String eventId, String orderId, long revision);
}

Flux<String> consumeNewBatch(
        RedisAsyncCommands<String, String> redis,
        OrderEventSink sink) {

    return Mono.defer(() ->
        Mono.fromCompletionStage(redis.xreadgroup(
            Consumer.from("projectors", "worker-1"),
            XReadArgs.Builder.count(100),
            XReadArgs.StreamOffset.lastConsumed("orders:events"))))
        .flatMapMany(Flux::fromIterable)
        .concatMap((StreamMessage<String, String> message) -> {
            var values = message.getBody();
            String eventId = values.get("eventId");
            String orderId = values.get("orderId");
            long revision = Long.parseLong(values.get("revision"));
            return sink.apply(eventId, orderId, revision)
                .then(Mono.defer(() ->
                    Mono.fromCompletionStage(redis.xack(
                        "orders:events", "projectors", message.getId()))))
                .thenReturn(message.getId());
        });
}
```

Đây là **một batch đọc non-blocking**, không tự chạy vòng lặp vô hạn. Một daemon consumer cần supervisor/polling (có thể dùng blocking read API với connection riêng theo contract), cancellation, shutdown và retry policy. `Lettuce` connection và các async commands có lifecycle do application quản lý, không đóng connection trước khi Publisher hoàn tất.

**Quan trọng:** Ví dụ không xử lý poison event (missing field/parse error), pending recovery, multi-consumer concurrency và broker outage. Với production:

1. Validate event schema; malformed entry → DLQ/reconciliation thay vì chặn group vĩnh viễn.
2. Sink phải idempotent theo event ID/revision.
3. Chỉ `XACK` sau khi sink xác nhận apply hoặc event đã được xác nhận stale/duplicate hợp lệ.
4. Recover PEL qua XPENDING/XAUTOCLAIM theo thời gian idle/consumer liveness policy.
5. Theo dõi trimming/retention để không mất entries chưa xử lý.

### 8.6. XACK không có nghĩa exactly-once

Timeline:

```text
T1  XREADGROUP giao entry E42 cho worker-1.
T2  Worker-1 ghi E42 vào Neo4j thành công.
T3  Worker-1 crash trước XACK.
T4  Worker-2 XAUTOCLAIM E42.
T5  Worker-2 ghi E42 lần thứ hai nếu sink không dedup.
```

**PEL + XACK hướng tới delivery/recovery**, không thay sink uniqueness hoặc atomic receipt. Ngược lại, nếu XACK trước khi sink commit, crash có thể khiến event mất khỏi pending và không được xử lý đúng.

### 8.7. Trim/retention và pending entries

Redis Stream entries có thể bị trim hoặc key bị delete/expire theo policy. PEL bookkeeping có thể còn chỉ tới entries không còn payload, và behavior của recovery APIs thay đổi theo version. Không cho rằng “đã pending thì payload được giữ vĩnh viễn”. Với một stream phục vụ audit/rebuild:

- Tính retention theo **max downtime + catch-up time + safety margin**.
- Đừng chỉ dùng `MAXLEN` không có metric consumer lag.
- Cảnh báo trước khi oldest retained ID vượt vị trí consumer còn thiếu.
- Dùng durable source khác nếu cần lưu lịch sử dài hạn.
- Khi mất đoạn, thực hiện reconciliation/snapshot; không giả lập event payload còn tồn tại.

### 8.8. Redis Cluster và consumer topology

Redis Cluster phân bố stream keys theo hash slots. Multi-key Lua/transaction và streams trên nhiều shards có giới hạn về same-slot/ordering khi dùng các APIs tương ứng. Một group thuộc **stream key cụ thể**, không tự tạo global order trên tất cả stream keys. Nếu chia stream theo tenant/partition để tăng throughput, consumer cần quản lý nhiều groups/positions và event order trong đúng key scope.

## 9. Cassandra CDC: commitlog, CDC staging và giới hạn phân tán

### 9.1. CDC Cassandra không giống watch collection của MongoDB

Apache Cassandra có khả năng CDC dựa trên **commit log** khi bảng được cấu hình để capture thay đổi theo phiên bản và settings hỗ trợ. Trên các deployment có tính năng này, commitlog segments/CDC files được lưu ở vị trí dành cho CDC (ví dụ khu vực `cdc_raw`) để connector xử lý.

**Không có nghĩa mỗi `INSERT` trong Cassandra tự tạo một JSON business event được stream tới Java client ngay.** Thông thường cần **CDC agent/connector** đọc raw mutation/log, xử lý schema và routing rồi xuất sang Kafka/Pulsar hoặc một message backbone khác.

```mermaid
flowchart LR
    A[Java CQL write] --> B[(Cassandra replicas / commitlogs)]
    B --> C[CDC raw data per node]
    C --> D[CDC agent / connector]
    D --> E[Kafka / Pulsar / durable queue]
    E --> F[Java CDC consumer]
    F --> G[(Projection / audit / search)]
    F --> H[Checkpoint / dedup]
```

Một write có thể tạo bản ghi mutation ở **nhiều replicas**. Connector phải hiểu de-duplication, timestamp, schema và topology để không phát **ba business events độc lập** chỉ vì ba replicas ghi cùng logical mutation.

### 9.2. Cấu hình bảng CDC

Ví dụ CQL minh họa cho deployment hỗ trợ:

```cql
CREATE TABLE events_by_user (
    tenant_id text,
    user_id text,
    event_time timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, user_id), event_time)
) WITH cdc = true;
```

Hoặc cấu hình CDC cho một bảng hiện có bằng lệnh tương ứng với phiên bản server. **Bật `cdc=true` không tự tạo broker topic, connector hay Java subscription.** Cluster còn cần cấu hình CDC ở cấp node/commitlog storage phù hợp và kiểm soát throughput.

### 9.3. Disk capacity và backpressure của CDC có thể ảnh hưởng writes nguồn

CDC raw storage không phải vô hạn. Nếu CDC consumer/agent chậm và CDC staging lấp đầy theo giới hạn cấp node, các bản Cassandra/điều kiện cấu hình có thể **từ chối writes cho bảng có CDC bật** thay vì tiếp tục giữ log vô hạn. Điều này có nghĩa một **downstream CDC outage** có thể trở thành **source write availability issue**.

Runbook cần đo:

- Dung lượng và độ tuổi của CDC raw segments trên từng node.
- Connector lag và số segments đã/đang xử lý.
- Producer throughput, mutation size, TTL/tombstone rate.
- Ổ đĩa, commitlog/CDC limits và disk pressure.
- Số events lỗi do schema change hoặc corrupt/incomplete segment.

Không tăng CDC retention/disk quota vô điều kiện mà quên tính tốc độ catch-up, khả năng thay node và thời gian outage dự kiến.

### 9.4. Mutation không luôn đủ dựng business event

Cassandra có:

- Inserts/updates (một số CQL updates được biểu diễn thành mutations/upserts).
- Deletes/tombstones.
- TTL expiration, compaction và các lifecycle behaviors.
- Counter mutations và conditional LWT theo semantics riêng.

**Không mặc định mỗi TTL expiration tạo một event CDC tại đúng giây hết hạn** tương đương một `DELETE` do application phát ra. Với nhiều thiết kế Cassandra, TTL/tombstone diễn ra qua cách đọc/lifecycle dữ liệu; connector có thể capture **write-time mutation/TTL metadata**, nhưng một “business expiration event” tại thời điểm thật sự hết hạn không phải mặc định.

Nếu nghiệp vụ cần `SessionExpired` lúc một thời điểm xác định, dùng scheduler/domain state machine phù hợp, không coi CDC raw log là timer.

### 9.5. Ordering trong Cassandra

Một logical partition key như `(tenantId,userId)` có thể có yêu cầu thứ tự events. Nhưng Cassandra phân tán writes đến nhiều replicas, timestamps có thể do client/server cấp và last-write-wins/reconciliation phụ thuộc semantics. CDC connector có thể có **ordering theo partition/topic key** nhưng không tự tạo total order của mọi writes trên toàn cluster.

**CQL write timestamp không phải business revision tăng đơn điệu được bảo đảm trong mọi tình huống**. Nếu source cần thứ tự theo aggregate, lưu revision theo điều kiện nghiệp vụ hoặc sử dụng mô hình event write có sequence phù hợp; phải tính tranh chấp LWT nếu tạo sequence qua conditional writes.

### 9.6. LWT và CDC có hai nhiệm vụ khác nhau

```cql
INSERT INTO order_receipts (
    tenant_id, operation_id, order_id, status
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

LWT hỗ trợ điều kiện ghi trong Cassandra theo phạm vi được hỗ trợ. CDC chỉ giúp **quan sát mutation** sau đó. Nếu ứng dụng muốn mỗi order event tạo một projection update, sink vẫn cần idempotency. Một successful CDC delivery **không chứng minh điều kiện LWT đã được áp dụng** trừ khi connector/source event contract xác định rõ dữ liệu committed.

### 9.7. Chọn connector có provenance rõ

Các lựa chọn trong hệ Cassandra thường là connector/agent thuộc hệ sinh thái, Kafka Connect/Pulsar integrations hoặc dịch vụ quản lý tương ứng. Không coi mọi sản phẩm có tên “Cassandra CDC connector” là thành phần lõi của Apache Cassandra hoặc có cùng semantics.

Trước khi chọn:

1. Xác nhận Cassandra server/distribution/version và CDC feature.
2. Xác nhận connector được **hỗ trợ** và có đường bảo trì phù hợp.
3. Xác định nơi lưu source offset/checkpoint và khi agent crash.
4. Tài liệu hóa cách xử lý duplicate từ replicas và schema evolution.
5. Kiểm tra tombstone/delete, TTL, counter và collection mutation.
6. Kiểm tra mapping CQL→event schema/Avro/JSON và schema registry.
7. Tính disk, lag, broker retention, replay và disaster recovery.

### 9.8. Java nhận Cassandra CDC qua Kafka/Reactor Kafka

Giả sử connector đã xuất **một event đã chuẩn hóa** tới topic `cassandra.orders.cdc`. Java consumer bằng Reactor Kafka (dependencies/versions phù hợp):

```java
import java.util.List;
import java.util.Properties;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.kafka.receiver.KafkaReceiver;
import reactor.kafka.receiver.ReceiverOptions;
import reactor.kafka.receiver.ReceiverRecord;

// Kafka client properties (bootstrap, group.id, deserializers,
// security settings) được truyền từ cấu hình bảo mật.
Properties properties = new Properties();
properties.putAll(kafkaSettings);

ReceiverOptions<String, String> options =
    ReceiverOptions.<String, String>create(properties)
        .subscription(List.of("cassandra.orders.cdc"));

Flux<ReceiverRecord<String, String>> records =
    KafkaReceiver.create(options).receive();

records.concatMap(record ->
    decodeAndValidate(record.value())
        .flatMap(event -> idempotentSink.apply(event))
        .doOnSuccess(ignored -> record.receiverOffset().acknowledge())
);
```

`kafkaSettings`, `decodeAndValidate` và `idempotentSink` là các abstractions do ứng dụng cung cấp; ví dụ minh họa **ack sau khi sink Publisher hoàn tất**. Trên thực tế phải **return/subscribe chain dưới sự giám sát của runtime**; đoạn này không tự chạy vì chưa có subscription. `acknowledge()` có thể chỉ đánh dấu offset để receiver commit sau đó theo policy; **không tự commit atomic cùng Neo4j/MongoDB**.

Với nhiều topic partitions, một global `concatMap` có thể làm chậm throughput; có thể xử lý **theo Kafka partition/aggregate key** với checkpoint theo partition và contiguous acknowledged frontier. Nhưng nếu muốn order chính xác theo aggregate, **message key phải được sản xuất nhất quán**; cũng phải xử lý rebalance, revoke, broker retention và duplicate delivery.

## 10. Neo4j CDC: thay đổi graph và ranh giới transaction

### 10.1. CDC Neo4j tùy thuộc phiên bản/tính năng

Neo4j có khả năng **Change Data Capture** ở các bản/edition được hỗ trợ, cho phép truy vấn changes từ transaction history bằng APIs/procedures tương ứng. Cần kiểm tra:

- Edition/tier và server version có hỗ trợ CDC không.
- Cấu hình CDC enabled, transaction log retention và database scope.
- Quyền gọi procedures, selectors và exposure của dữ liệu graph.
- Cluster/topology, database restart/failover và snapshot/rebuild.

Không áp những snippets `db.cdc.*` từ tài liệu một bản Neo4j lên mọi bản Community/Enterprise/Aura mà mặc định chạy. Ở một số hệ cũ, người dùng dựa vào **transaction event handlers, APOC triggers hoặc Kafka connectors**; chúng có trigger/rollback/replay semantics khác **CDC transaction log** chính thức.

### 10.2. Change event của graph khác event của document

Neo4j giữ nodes, relationships, labels và properties. Một transaction graph có thể:

```cypher
MATCH (a:User {uid: $userId, tenantId: $tenantId})
MATCH (b:Order {orderId: $orderId, tenantId: $tenantId})
MERGE (a)-[r:PLACED]->(b)
SET r.updatedAt = datetime();
```

CDC event liên quan có thể phản ánh **relationship create/update** và các node/property/label changes, tùy feature/selector. Nhưng consumer cần phân biệt:

- **Element/internal identifier:** có lifecycle và tính ổn định riêng, không nên dùng làm cross-store business ID.
- **Business key:** ví dụ `(tenantId,uid)`, `(tenantId,orderId)`, cần uniqueness constraints ở nguồn.
- **Relationship identity:** endpoints, relationship type và business relationship key nếu có.
- **Transaction grouping:** một transaction có nhiều changes; không tự là một domain event.

Đừng dùng một change trên `:PLACED` làm bằng chứng “OrderPaid” trừ khi domain source quy định điều đó.

### 10.3. Neo4j CDC cursor/ID và query

Trong những phiên bản Neo4j CDC hỗ trợ procedures tương ứng, mô hình sử dụng có thể là:

```cypher
// Lấy điểm bắt đầu phù hợp trước khi subscribe/tail,
// cú pháp cần xác minh với version của server:
CALL db.cdc.current() YIELD id RETURN id;

// Truy vấn changes kể từ một vị trí đã xác định:
CALL db.cdc.query($from, $selectors)
YIELD id, txId, seq, metadata, event
RETURN id, txId, seq, metadata, event;
```

Đây là cú pháp minh họa **cho các bản có những procedures này**; fields/option signatures và khả năng tail/poll có thể thay đổi. Java cần kiểm tra loại token/id, thời điểm current/earliest available, retention và selectors. Không parse `id` thành thời gian/business revision nếu API coi đó là opaque position.

### 10.4. Java Neo4j Driver: cursor chỉ có giá trị trong phạm vi DB/API

Một abstraction tốt hơn việc buộc business logic phụ thuộc trực tiếp vào tên procedure:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record GraphChange(
    String cursor,
    String transactionId,
    long sequence,
    String entityBusinessKey,
    String operationType
) {}

interface GraphChangeSource {
    Flux<GraphChange> readFrom(String cursor);
}

interface GraphChangeCheckpoint {
    Mono<String> load(String subscriptionName);
    Mono<Void> save(String subscriptionName, String cursor);
}

interface GraphProjection {
    Mono<Void> apply(GraphChange event);
}

Flux<GraphChange> projectGraphChanges(
        GraphChangeSource source,
        GraphChangeCheckpoint checkpoint,
        GraphProjection sink,
        String validCursor) {
    return source.readFrom(validCursor)
        .concatMap(change -> sink.apply(change)
            .then(checkpoint.save("graph-projector", change.cursor()))
            .thenReturn(change));
}
```

`GraphChangeSource` là adapter triển khai bằng **Neo4j Java Driver/procedures tương thích** theo version đã pin. Một CDC cursor chỉ có phạm vi đúng **database/CDC stream/history**; không tự dùng làm Kafka offset hoặc MongoDB resume token. Giống MongoDB, crash sau apply nhưng trước checkpoint sẽ redeliver, nên sink cần idempotent.

### 10.5. Transaction event handlers/triggers không thay CDC durable

Một Neo4j procedure/trigger có thể chạy logic trước/sau transaction trong phạm vi khác nhau. Nhưng:

- **Before-commit hook** không phải committed change event; có khả năng transaction rollback.
- **After-commit callback** có thể bị lỗi/crash trước khi gửi message ngoài, gây mất event nếu không có durable outbox.
- Một APOC trigger có thể có giới hạn/availability theo edition/version và thêm overhead lên write path.
- Kafka connector có thể cung cấp delivery theo cấu hình riêng, cần phân biệt snapshot mode/replay guarantees.

Nếu cần at-least-once durable delivery cho business events, hãy xem **graph-local outbox nodes** được ghi trong cùng Neo4j transaction (khi phù hợp), rồi relay/retry và cleanup; hoặc Neo4j CDC thực sự có contract phù hợp. Không phát Kafka message ngoài trong transaction callback rồi tuyên bố atomic cross-store.

### 10.6. Transaction history retention và rebuild

Neo4j CDC phụ thuộc history/transaction logs mà server còn giữ trong phạm vi hỗ trợ. Nếu projector offline lâu hơn retention:

1. Cursor cũ có thể không còn resume được.
2. Connector không thể “phát lại” log đã bị xóa chỉ bằng retry.
3. Cần backfill/snapshot graph hiện tại, thường có identity và version đủ để reconcile.
4. Bắt kịp những changes tiếp tục xảy ra trong lúc snapshot.
5. Nếu source phải giữ business history xa hơn, ghi **domain outbox/event store** riêng.

Graph snapshot còn cần xét **relationship fan-out và supernodes**, phân trang và resource limits; không load toàn bộ graph qua một Cypher query/Java list lớn vào RAM.

### 10.7. Trật tự giữa MongoDB Order và Neo4j relationship

Nếu Order authoritative ở MongoDB còn Neo4j chỉ là projection:

```text
MongoDB Order Created rev1
  -> outbox ORDER_CREATED
  -> projector MERGE User-[:PLACED]->Order
Neo4j CDC có thể phát "relationship created"
```

**Không nên tạo vòng lặp vô hạn:** Neo4j CDC consumer lại coi thay đổi projection là một business source event để ghi MongoDB Order Created mới. Cần **định nghĩa source ownership**, event origin/correlation ID, filtering và không tái phát cùng logical command theo vòng tròn giữa các stores.

## 11. Transactional outbox: khi phải giữ “commit dữ liệu + phát event” cùng nhau

### 11.1. Bài toán dual-write

Một API:

```java
// PHẢN MẪU: không có transaction chung giữa MongoDB và Redis.
mongoRepository.save(order);
redisPubSub.publish("orders:events", "ORDER_CREATED");
```

Nếu MongoDB commit xong rồi process crash trước `PUBLISH`, Order tồn tại nhưng event mất. Nếu phát Redis trước rồi MongoDB rollback, downstream có thể thấy Order chưa từng được commit.

**Transactional outbox** lưu một record sự kiện trong **cùng giao dịch của source**:

```mermaid
flowchart LR
    A[Java command handler] --> B[MongoDB source transaction]
    B --> C[Order + Outbox record]
    C --> D[Commit]
    D --> E[Outbox relay]
    E --> F[Broker / Redis Stream]
    F --> G[Java projector]
    G --> H[Neo4j / Cassandra / Redis / Search]
```

Giao dịch nguồn bảo đảm (trong phạm vi topology/version và thiết kế phù hợp) **Order và Outbox cùng commit hoặc cùng rollback**. Relay có thể đọc outbox bằng **MongoDB Change Stream**, polling theo state/index hoặc connector phù hợp.

### 11.2. Outbox schema có hợp đồng

```json
{
  "_id": "evt-20261129-001",
  "aggregateType": "ORDER",
  "tenantId": "t-7",
  "aggregateId": "o-42",
  "aggregateRevision": 21,
  "eventType": "ORDER_STATUS_CHANGED",
  "payload": {
    "status": "PAID"
  },
  "schemaVersion": 2,
  "createdAt": "2026-11-29T10:00:00Z",
  "publishedAt": null
}
```

Đặt unique index cho `_id`/business operation ID, và định nghĩa revision ordering tại source. Một outbox event chứa full business context khi cần, thay vì downstream phải suy semantics từ `status` update trong CDC.

**Không sinh event ID mới khi relay retry:** một outbox record phải giữ identity ổn định. `publishedAt` là metadata vận hành, không tự bảo đảm broker đã xử lý event đúng một lần.

### 11.3. Outbox relay vẫn có duplicate delivery

```text
T1  Relay đọc outbox evt-42.
T2  Broker xác nhận nhận evt-42.
T3  Relay crash trước khi đánh dấu publishedAt.
T4  Relay restart, phát lại evt-42.
```

Đây là **at-least-once relay** phổ biến. Sink phải idempotent theo `eventId/revision`; không xóa outbox event trước khi có durable delivery confirmation. Với broker transactions/outbox connectors, “exactly once” thường chỉ đúng trong **phạm vi broker hoặc connector được mô tả**, không tự bao gồm transaction của Redis/Neo4j/Cassandra.

### 11.4. Outbox vs native CDC

| Tiêu chí | Native Change Stream/CDC | Transactional outbox |
|---|---|---|
| Bao phủ writes từ nhiều công cụ khác nhau | Có thể bắt cả admin/import updates vào source | Chỉ phát event cho những write paths chủ động ghi outbox |
| Business intent | Cần suy từ database mutation, dễ thiếu | Explicit event type/operation ID/revision |
| Payload | Delta, image, low-level mutation tùy source | Thiết kế theo consumer contract |
| Atomic với source | Change log gắn với commit semantics của nguồn | Event record cùng source transaction |
| Replay | Bị giới hạn history/retention của feed | Có thể giữ outbox dài hơn, tùy retention và storage |
| Vận hành | Change stream/connector/cursor management | Relay, trạng thái publish, cleanup và dedup |
| Migration schema | Phụ thuộc raw source schema | Có schemaVersion và domain compatibility rõ |

Không phải mọi kho đều hỗ trợ multi-record transaction phù hợp cho outbox:

- **MongoDB:** có thể ghi document + outbox collection trong cùng transaction khi topology hỗ trợ.
- **Neo4j:** có thể lưu graph mutation + outbox node cùng transaction Neo4j nếu thiết kế hợp lý.
- **Redis:** có thể ghi state + append stream bằng script/MULTI trong cùng phạm vi Redis phù hợp, nhưng semantics của Redis persistence/failover khác source ACID khác.
- **Cassandra:** cần thiết kế theo partition/conditional/atomic batch guarantees thực tế; không tuyên bố một generic outbox table ở partition khác được commit all-or-nothing như MongoDB multi-document transaction.

### 11.5. Polling outbox và change-stream tailing

| Cách relay | Ưu điểm | Nhược điểm |
|---|---|---|
| Poll `publishedAt=null` bằng index | Dễ giải thích, ít phụ thuộc raw CDC | Query load, locking/lease, duplicate claims, polling latency |
| Watch outbox collection bằng MongoDB Change Stream | Gần thời gian thực, không scan liên tục | Cần resume token, oplog retention, bootstrap chưa phát |
| Connector đọc change log/transaction log | Managed pipeline, broker integration | Version/config/offset complexity, schema/format contract |

Một hệ quan trọng thường có **reconciliation/polling fallback** nếu change stream cursor đã mất history hoặc relay bị lỗi dài. Đừng dùng `watch()` từ hiện tại rồi giả định tất cả outbox events đã được phát.

### 11.6. Không gọi service ngoài trong callback transaction retryable

MongoDB/Neo4j transaction callbacks có thể được thực thi lại theo retry policy. Nếu callback gọi:

```text
payment.charge()
redis.incr()
email.send()
```

thì những side effects có thể xảy ra hơn một lần dù transaction database cuối cùng chỉ commit một lần. Ghi **outbox event/operation receipt** trong source transaction rồi để worker riêng thực hiện side effects theo idempotency contract.

## 12. Snapshot + CDC: khởi tạo projection khi nguồn đã có dữ liệu

### 12.1. Vì sao “subscribe rồi bắt đầu từ NOW” không đủ?

Giả sử MongoDB Orders có 3 triệu documents từ trước. Một Neo4j projection mới chỉ `watch()` từ thời điểm triển khai:

```text
Old Orders: o-1 ... o-3,000,000 -> không có sự kiện mới.
New Order o-3,000,001 -> có change event.
```

Graph sau đó chỉ biết Order mới; mọi Orders cũ **biến mất khỏi read model** dù còn trong source.

### 12.2. Quy trình “capture trước, backfill sau”

Một giải pháp thông dụng nếu connector/driver/topology cho phép giữ một điểm bắt đầu hợp lệ:

```mermaid
flowchart TD
    A[Create empty target projection v2] --> B[Establish capture point T0]
    B --> C[Start durable CDC capture from T0]
    C --> D[Backfill source snapshot in batches]
    D --> E[Replay / catch up changes since T0]
    E --> F[Compare revisions + tombstones]
    F --> G{Caught up and validated?}
    G -->|No| H[Continue catch-up / repair]
    H --> F
    G -->|Yes| I[Switch read alias / route consumers to v2]
```

**Cần bắt đầu capture đủ sớm**, trước khi đọc toàn bộ snapshot, và duy trì history trong suốt quá trình. Không lấy wall clock máy Java làm “token T0” nếu database feed chỉ hỗ trợ opaque cursor. Cần cơ chế lấy điểm CDC theo API và điều kiện đồng bộ nhất quán với source/version.

### 12.3. Race giữa snapshot và event

Ví dụ:

```text
T0  Bắt đầu capture.
T1  Snapshot worker đọc Product p-42 revision=21.
T2  Product p-42 được xóa revision=22.
T3  CDC consumer nhận Delete revision=22.
T4  Snapshot worker ghi p-42 revision=21 vào target sau đó.
```

Nếu blind upsert snapshot ở T4, Product **bị hồi sinh**. Hãy:

1. Ghi version/revision cho từng source record.
2. Khi upsert projection, chỉ áp nếu **revision mới hơn** trạng thái đã lưu.
3. Giữ tombstone/ledger cho delete revision=22.
4. Với nguồn không có revision đủ mạnh, có thể **tách giai đoạn backfill và catch-up** trên index mới, không cho writer snapshot ghi đè consumer; vẫn cần xử lý duplicates/deletes/consistency.
5. Không dùng timestamp giờ xử lý snapshot để xác định phiên bản mới nhất.

### 12.4. Snapshot không tự là một lát cắt toàn cụm

Đọc MongoDB collection, Cassandra partitions, Redis keys hoặc Neo4j graph trong nhiều giờ **không tự tạo snapshot cùng một thời điểm**. Dữ liệu có thể thay đổi giữa các pages, một record có thể được scan trước/sau mutation.

Muốn nhất quán cần thiết kế theo capabilities:

- Snapshot/read concerns hoặc backup/export mechanisms được hệ nguồn hỗ trợ.
- CDC từ mốc **không muộn hơn** các writes đang xảy ra.
- Revision guard để giải quyết race snapshot/stream.
- Dedupe cho records bị đọc lại.
- Đảm bảo log đủ retention đến khi catch-up hoàn tất.

Không gọi một query `findAll()` hay `MATCH (n) RETURN n` rồi cho rằng nó cung cấp consistent global checkpoint xuyên cluster nếu không có transaction/snapshot contract tương ứng.

### 12.5. Khi log không còn giữ T0

Nếu backfill kéo dài hơn retention của oplog/CDC files/Redis stream/trx logs:

1. Token T0 có thể không còn hợp lệ.
2. Một đoạn changes không được replay.
3. Không thể “làm cho pipeline green” chỉ bằng cách đổi cursor sang hiện tại.
4. Cần tăng retention/giảm backfill duration hoặc khởi động lại quy trình từ điểm có thể xác minh.

Vì vậy phải **estimate thời gian snapshot + catch-up và thiết lập alert cho CDC history horizon** trước khi chạy backfill lớn.

### 12.6. Cần biết “đã bắt kịp” nghĩa gì

Số event đã nhận không đủ: còn in-flight events, broker pending, queues khác và sink commit. Một cutoff đáng tin cậy có thể dựa vào:

- Source watermark/position theo cơ chế CDC hỗ trợ.
- Những partition offsets đã **apply và checkpoint** liên tục đến mốc cần.
- Không còn event revisions cũ bị pending tại consumer.
- Reconciliation sample về values/tombstones và schema.
- P95/p99 projection lag đáp ứng SLA.

Nếu consumer ghi song song nhiều shards, đừng tiến một checkpoint toàn cục chỉ vì một shard đã đến watermark.

## 13. Checkpoint, ack và transactional apply: vì sao duplicate là bình thường?

### 13.1. Hai thứ phải được lưu

**Source position:** event tới đâu đã đọc, ví dụ resume token, stream ID/group pending offset, Kafka topic-partition offset, Neo4j CDC cursor.

**Sink progress:** event/revision nào đã tạo business effect ở đích, thường là:

```text
projection_receipts:
    subscriptionId
    eventId
    aggregateKey
    aggregateRevision
    appliedAt
    resultHash
```

Source position và sink progress **không phải một**. Nếu chúng được lưu trong hai datastores khác nhau, crash giữa hai writes sẽ tạo race.

### 13.2. Bảng mọi thời điểm crash

| Crash xảy ra | Sink đã apply? | Checkpoint đã ghi? | Hành động sau restart |
|---|---|---|---|
| Trước khi xử lý event | Chưa | Chưa | Replay bình thường |
| Trong lúc request đến sink, không có ACK | **Chưa biết** | Chưa | Resolve/dedup, không giả chưa apply |
| Sau sink commit, trước checkpoint | Có | Chưa | Replay trùng; sink phải idempotent |
| Sau checkpoint ghi bền vững | Có (nếu thứ tự đúng) | Có | Resume sau event đã ghi |
| Checkpoint trước sink apply | Chưa | Có | **Mất event** nếu crash; tránh thiết kế này |

Đây là lý do **checkpoint sau apply + idempotent sink** thường là mô hình căn bản nhất của CDC consumer.

### 13.3. Idempotent projection theo revision

Giả sử một Order có revision 21. Projection có thể:

```text
IF target.currentRevision >= incomingRevision:
    recognize STALE_OR_DUPLICATE; do not overwrite
ELSE:
    update target values and storedRevision atomically
```

Điều kiện “atomically” phải được thực hiện bằng cơ chế phù hợp:

- **MongoDB sink:** conditional update/transaction+unique index theo phạm vi.
- **Redis sink:** atomic Lua/SET conditional protocol, cân nhắc cluster key slots.
- **Cassandra sink:** LWT/conditional statement khi cần, không lạm dụng cho mọi write nóng.
- **Neo4j sink:** transaction/uniqueness và update có version guard; test concurrent writers.
- **Search index sink:** version/CAS hoặc per-key serialized consumer/snapshot fetch.

Một chuỗi Java “GET revision rồi IF rồi SET” gồm **hai operations không có atomic guard** có thể race khi hai workers áp dụng revision 21/22 đồng thời. Cần database condition/transaction hoặc per-key single-writer được bảo đảm.

### 13.4. Cùng revision nhưng payload khác

Nếu nhận event E21 lần hai với **cùng revision nhưng payload khác**, không nên coi đó là duplicate hợp lệ. Đây có thể là:

- Producer sửa event payload sau khi phát.
- Hai writers phát cùng revision không có source uniqueness.
- Lỗi chuyển đổi schema/canonicalization.
- Event ID bị reuse sai.

Consumer nên lưu/hash canonical payload hoặc đối chiếu nguồn, phân loại **REVISION_CONFLICT** và cảnh báo. Chỉ “>= bỏ qua” có thể che lỗi dữ liệu quan trọng.

### 13.5. “Exactly-once” cần nêu phạm vi

Nếu sink mutation và event receipt được ghi trong **cùng transaction của một datastore** (hoặc một atomic script/conditional write phù hợp), ứng dụng có thể bảo đảm **một logical event tạo một effect** tại sink trong điều kiện cụ thể. Nhưng:

- Broker có thể gửi event nhiều lần.
- CDC reader có thể resume và thấy event trùng.
- Update ở một sink khác có thể thất bại.
- Side effect ngoài transaction (email, HTTP payment) vẫn phải có idempotency/compensation.

**Không suy ra exactly-once end-to-end** chỉ từ `XACK`, MongoDB resume token, Neo4j CDC cursor hay Kafka consumer transaction.

### 13.6. Checkpoint cần versioning

Checkpoint nên có:

```json
{
  "subscriptionId": "mongo-orders-to-neo4j-v2",
  "sourceCluster": "commerce-rs",
  "sourceNamespace": "commerce.orders",
  "pipelineVersion": 2,
  "positionType": "mongo-resume-token",
  "position": "opaque-serialized-token-reference",
  "updatedAt": "2026-11-29T12:00:00Z"
}
```

Ví dụ đặt `position` là reference/representation minh họa, **không phải token BSON có thể dùng thật**. Trong production phải lưu type chính xác/round-trip và bảo vệ quyền truy cập. Khi đổi watch pipeline, filters, namespace, index version hoặc source cluster, **token cũ có thể không còn phù hợp**; cần policy migration/rebootstrap, không gắn nhầm checkpoint v1 cho v2.

## 14. Ordering, parallelism và các xung đột ngoài thứ tự

### 14.1. Không có global order xuyên mọi kho

Một business command có thể ghi ở:

```text
MongoDB : Product price revision 41
Redis   : cache invalidation
Neo4j   : Product-category relationship
Cassandra: audit row
```

Mỗi kho có commit position và clock riêng; **không có thứ tự tuyệt đối duy nhất** có thể suy từ MongoDB resume token, Redis Stream ID, Cassandra write timestamp và Neo4j CDC cursor. Muốn phân giải conflict cần **business revision do authoritative source cấp** hoặc state machine/causal contract rõ ràng.

### 14.2. Order theo aggregate khác order theo topic/partition

Ví dụ có hai Product:

```text
Product p-42: rev20 -> rev21 -> rev22
Product p-51: rev07 -> rev08
```

Consumer có thể xử lý p-42 và p-51 **song song**, nhưng mỗi Product cần áp dụng theo revision đúng. Một broker Kafka gửi cùng aggregate key đến một partition có thể giúp ordering, song:

- Không bảo đảm aggregate events được phát đúng revision nếu producer itself out-of-order.
- Không bảo đảm global order giữa partitions.
- Khi rebalance/retry hoặc build lại sink, event cũ vẫn có thể xuất hiện.
- Nếu bỏ key hoặc đổi partitioning, order guarantee có thể mất.

Vì vậy **per-key serial processing + sink revision guard** thường an toàn hơn chỉ một trong hai.

### 14.3. Parallel apply với checkpoint liên tục

Phản mẫu:

```java
events.flatMap(event ->
    sink.apply(event)
        .then(checkpoints.advance(event.position())),
    64);
```

Nếu E104 finish trước E103, checkpoint E104 có thể làm bỏ qua E103 sau crash. Một mô hình đúng khi muốn parallelism:

1. Phân event vào các **partition lanes** theo aggregate key.
2. Đảm bảo cùng key đi vào cùng lane/ordered sequence.
3. Tại mỗi source partition, chỉ advance **largest contiguous processed offset**.
4. Các lanes không cùng progress có thể được checkpoint độc lập nếu source API cho phép.
5. Đo lag và stalled key/lane, tránh một poison event làm tắc vĩnh viễn mà không có DLQ policy.

**Không dùng một atomic long “maxSeenToken”** thay cho contiguous acknowledged frontier khi xử lý song song. Opaque MongoDB/Neo4j cursors cũng không nhất thiết hỗ trợ phép max/số học; connector cần quản lý thứ tự phát và checkpoint đúng.

### 14.4. Source timestamp không phải giải pháp tổng quát

Một event:

```text
occurredAt = 2026-11-29T10:00:00Z
```

có thể được tạo bởi client clock sai, do clock skew hoặc có cùng timestamp với event khác. Cassandra write timestamp còn có semantics conflict resolution riêng. **Không coi event time là strictly increasing revision** nếu source không cam kết tính đơn điệu.

Nếu không có revision mạnh:

- Lấy latest snapshot từ source khi consumer xử lý.
- Dùng conditional/CAS/unique constraints để phân giải.
- Theo dõi event ID cho dedup.
- Tạo business revision trong source transaction hoặc dùng event-sourced aggregate với ordering rõ.

### 14.5. Out-of-order delete vs upsert

```text
rev31 CREATE user-u42
rev32 UPDATE displayName
rev33 DELETE user-u42

Arrival order at Neo4j:
rev33 DELETE -> rev32 UPDATE -> rev31 CREATE
```

Kỳ vọng cuối cùng là **User đã xóa**, không phải tồn tại. Nếu Neo4j node đã bị hard-delete, sink không còn `revision=33` để so sánh với rev31; cần tombstone/ledger hoặc hỏi lại authoritative source. Một mô hình khác là giữ node `deleted=true` và `revision=33` trong một thời gian, nhưng không dùng cách này để trì hoãn yêu cầu xóa PII bắt buộc.

### 14.6. Event schema evolution và ordering

Một producer v2 có thể đổi field `price` từ String sang `priceMinor` Long. Consumer cũ không hiểu sẽ lỗi mapping hoặc âm thầm bỏ field. Cần:

- `schemaVersion` và compatibility policy.
- Consumer hiểu ít nhất các schema versions còn trong replay retention.
- Rolling deployment mở rộng trước, chuyển writes sau, rồi contract.
- DLQ khi payload không thể chuyển đổi, **không ack mất event**.
- Reindex/rebuild projections sau khi mapping thay đổi.

## 15. Phân loại lỗi CDC và phản ứng tương ứng

### 15.1. Những nhóm lỗi phổ biến

| Nhóm lỗi | Ví dụ | Phản ứng đề xuất |
|---|---|---|
| Network/transient | Mất kết nối MongoDB/Redis/broker, Neo4j leader failover | Retry giới hạn với backoff/jitter; giữ cursor/checkpoint |
| Cursor/history expired | MongoDB oplog không còn token; CDC transaction history đã cuốn; Redis Stream bị trim | **Dừng**, báo continuity gap, chạy snapshot/reconcile |
| Permission/config | Token không có quyền watch, Redis notifications chưa bật, Neo4j CDC unavailable | Sửa cấu hình/ACL, không retry vô hạn |
| Schema/deserialize | CQL mutation mapping sai; JSON thiếu required field | DLQ + alert + chuyển đổi schema |
| Sink overload | Redis timeout, Neo4j transaction contention, Search 429 | Backpressure, retries idempotent; không advance checkpoint |
| Domain conflict | Event revision cũ, duplicate event ID, payload hash khác | Resolve stale/duplicate hoặc cảnh báo inconsistency |
| Sink unknown outcome | Java timeout sau khi gửi write | Đối chiếu sink receipt/source, retry an toàn |
| Disk/retention pressure | Cassandra CDC raw đầy, broker retention gần hết | Mitigate capacity, giảm lag, cảnh báo mất continuity |
| Namespace invalidation | MongoDB drop/rename; CDC scope thay đổi | Reconfigure watcher và đánh giá bootstrap |
| Shutdown/rebalance | Consumer bị revoke partition khi còn in-flight | Drain/commit contiguous progress và recover pending |

### 15.2. Exponential backoff và jitter

Một policy:

```text
Attempt 1: reconnect/retry sau transient error
Attempt 2: random delay trong 0..200 ms
Attempt 3: random delay trong 0..400 ms
Attempt 4: random delay trong 0..800 ms
Attempt 5: random delay trong 0..1600 ms

Sau budget: ngừng/alert hoặc chuyển durable retry workflow.
```

Con số chỉ minh họa; thời gian phù hợp tùy SLA, socket/driver timeout, quota và lượng consumer instances. Có thể thêm circuit breaker và rate limiting khi sink đang quá tải. **Không retry một expired resume token như transient socket reset**, và không retry mãi một mapping error mà payload vẫn không hợp lệ.

### 15.3. Reactor retryWhen cần đúng scope

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

Flux<DomainEvent> supervised =
    eventSource.readFrom(checkpoint)
        .retryWhen(
            Retry.backoff(5, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(10))
                .jitter(0.5)
                .filter(this::isResumableTransientError));
```

`eventSource`/`checkpoint`/`isResumableTransientError` là abstraction ví dụ. **Vấn đề:** `checkpoint` trong code trên là giá trị capture trước khi `retryWhen`; nếu trong quá trình chạy sink đã tiến checkpoint, retry có thể resubscribe bằng **token cũ**. Điều này có thể an toàn chỉ khi sink idempotent và log retention còn, nhưng làm replay thừa và rủi ro hết history.

Một supervisor production nên **load checkpoint mới nhất khi bắt đầu mỗi attempt**:

```java
Flux<DomainEvent> restarted =
    Flux.defer(() ->
        checkpointStore.load("orders")
            .flatMapMany(token -> eventSource.readFrom(token)))
    .retryWhen(retryPolicy);
```

Khi chưa có checkpoint, nhánh bootstrap phải được thiết kế **tường minh**, không dùng một `switchIfEmpty(watchFromNow())` vô tình bỏ qua dữ liệu cũ.

### 15.4. Lỗi apply không phải lỗi read

Đừng để một sink mapping exception bị bắt chung bởi `retryWhen` ở toàn bộ stream rồi reconnect MongoDB vô hạn. Cần phân biệt:

- **Read error:** watcher/socket/token/CDC source failure.
- **Decode error:** schema compatibility/poison event.
- **Apply error:** Redis/Neo4j/Cassandra/search sink failure hoặc conflict.
- **Checkpoint error:** sink đã apply nhưng chưa thể lưu vị trí; cần replay idempotent.

Một worker robust có **error taxonomy**, retry policy theo lớp, DLQ và alert. Khi DLQ một event mà vẫn tiến source checkpoint, cần hợp đồng rõ ràng rằng **durable DLQ đang gánh trách nhiệm khôi phục**; nếu DLQ ghi thất bại, không được ack mất event.

### 15.5. Retry không có nghĩa luôn an toàn

Nếu sink operation là:

```text
Redis INCR orderCount
Cassandra counter += 1
Neo4j CREATE (u)-[:NOTIFIED]->(p)
```

thì event phát lại có thể nhân side effects. Chọn:

- Set state bằng **snapshot có version** nếu có thể.
- Dedup event ID trong sink transaction/atomic script.
- Unique constraints và conditional writes.
- Aggregate derived counts bằng replayable ledger, không bằng blind increment.

## 16. Retention, lag và khả năng phục hồi

### 16.1. Retention phải lớn hơn thời gian không đọc và thời gian catch-up

Một ước lượng sơ bộ:

\[
\text{required history window}
\;\ge\;
\text{maximum planned outage}
+\text{restore time}
+\text{catch-up time}
+\text{safety margin}.
\]

Ví dụ:

```text
Outage tối đa dự kiến:    6 giờ
Repair/restore:          2 giờ
Catch-up:                3 giờ
Safety margin:           3 giờ
=> Mục tiêu history >= 14 giờ
```

Đây là mục tiêu vận hành minh họa; **không phải quota mặc định** của MongoDB oplog, Redis Streams, Cassandra CDC hay Neo4j transaction log. Tốc độ thay đổi và kích thước log cũng quyết định tuổi dữ liệu thực sự còn lại. Một oplog 100 GB có thể chứa nhiều ngày khi write rate thấp nhưng chỉ vài giờ lúc burst.

### 16.2. Rate của connector phải lớn hơn rate nguồn sau khi hồi phục

Nếu nguồn phát 5.000 changes/s còn projector xử lý 4.000/s, backlog tăng 1.000/s vô hạn khi traffic ổn định. Nếu backlog đã là 10 triệu events, chỉ xử lý 5.000/s đúng bằng nguồn mới **không bao giờ bắt kịp**.

Thời gian catch-up lý thuyết:

\[
\text{catch-up seconds}
\approx
\frac{\text{backlog events}}{
\text{consumer sustained rate}
-\text{source event rate}
}
\]

chỉ áp dụng khi consumer rate lớn hơn source rate và các giả định ổn định. Trong hệ thật cần tính skew, partition bottlenecks, batch sizes, sink throttling và retries. Nếu consumer rate không lớn hơn source, phải scale/giảm tải hoặc thay kiến trúc.

### 16.3. Watermark và event time

Đo:

- **Source progress:** last source token/stream ID/offset processed.
- **Sink progress:** last revision applied/receipt committed.
- **Event age:** thời gian từ source commit/event time đến consumer apply.
- **Backlog:** pending entries/lag by partition/connector.
- **History horizon:** token/oldest available event có còn trước checkpoint không?
- **Data drift:** số records sai/missing/tombstone mismatch.

Một metric “last event timestamp” dựa vào client clock không luôn là watermark chính xác. Nên dùng source/connector progress metadata có hợp đồng khi có.

### 16.4. Sự cố kéo dài có thể làm nguồn ngừng ghi

Khác với Redis Pub/Sub mất event nhưng không giữ backlog, một CDC pipeline giữ raw data có thể gây áp lực storage. Cassandra CDC raw fullness là ví dụ rõ; broker/queue đầy hoặc MongoDB oplog rotation cũng có thể tạo gián đoạn/rebuild.

**Runbook phải cân bằng availability của source và continuity của feed.** Nếu tháo retention để cứu disk, cần ghi nhận continuity gap và kích hoạt reconciliation; không tuyên bố đã giữ đủ mọi event.

### 16.5. Không tắt CDC mà không dọn impact

Khi vô hiệu một connector:

1. Xác định source writes vẫn tiếp diễn không.
2. Mốc checkpoint cuối và earliest remaining history.
3. Consumer groups và pending entries.
4. Outbox/broker/CDC raw disk retention.
5. Kế hoạch bootstrap/replay sau khi bật lại.
6. Downtime/lag SLA và hành vi sản phẩm.

Đừng xóa `cdc_raw`, stream key, broker topic hoặc checkpoint để “reset lỗi” nếu chưa có kế hoạch phục hồi đầy đủ.

## 17. Thiết kế đồng bộ theo loại dữ liệu đích

### 17.1. Redis cache: invalidate thường an toàn hơn copy state

Giả sử authoritative Product nằm ở MongoDB, còn Redis giữ cache:

```text
MongoDB Product revision 41: price=1199000
MongoDB Product revision 42: price=1099000
```

Nếu hai events tới sai thứ tự và consumer dùng `SET cachedProduct = event.fullDocument` không có version guard, cache có thể trở lại revision 41. Một lựa chọn đơn giản hơn:

```text
CDC ProductChanged -> DEL redis product:{tenant}:{productId}
Next API read       -> load latest Product from MongoDB -> SET cache with TTL
```

**Invalidate có thể an toàn hơn update cache bằng event snapshot cũ**, nhưng nó cũng có race:

```text
T1  Reader cache miss, bắt đầu đọc MongoDB rev41.
T2  Source update rev42 -> CDC invalidates Redis.
T3  Reader T1 hoàn tất muộn, SET cache rev41.
```

Để xử lý, có thể lưu revision cùng cache và conditional SET chỉ khi newer, dùng versioned cache key, hoặc read-through policy with short TTL/revalidation. Một lệnh `DEL` nhận trùng thường idempotent về trạng thái key, nhưng nếu có các side effects khác vẫn cần dedup.

### 17.2. Neo4j graph: cập nhật có business identity

Một Product đổi category từ `keyboards` sang `accessories`:

```text
CDC rev21: categoryId=accessories
-> MATCH Product by (tenantId,productId)
-> remove old category relation for that Product
-> MERGE new category relation
-> SET projectionRevision=21
```

Nếu Java thực hiện `MATCH old edge → DELETE → MERGE new edge` bằng **nhiều independent requests không trong Neo4j transaction**, consumer crash có thể để graph thiếu relationship. Một graph-local transaction có thể bảo vệ unit of work **trong Neo4j**, nhưng không bảo vệ commit MongoDB nguồn. Source revision/conditional guard và uniqueness constraints vẫn cần cho duplicate/out-of-order delivery.

Không sử dụng Neo4j internal element ID làm cross-store key nếu không có hợp đồng ổn định. Dùng business IDs và có thể dùng operation ID để dedup theo event.

### 17.3. Cassandra audit timeline: append với event ID

Một audit table:

```cql
CREATE TABLE audit_by_order (
    tenant_id text,
    order_id text,
    event_time timeuuid,
    event_id text,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, order_id), event_time)
);
```

Nếu consumer tạo `event_time=timeuuid()` **mới trong mỗi retry**, một event có thể xuất hiện hai rows với SK khác nhau. Để idempotency:

- Event phải có **stable event ID và stable clustering key** được gán khi source tạo sự kiện; có thể dùng timeuuid được cấp và giữ nguyên theo event.
- Với yêu cầu unique event ID độc lập timeuuid, có thể cần một receipt table/LWT theo phạm vi đúng.
- Không dựa vào `INSERT` lặp ở một partition khác với row key thay đổi rồi kết luận không trùng.

Audit store có thể giữ events bền vững, nhưng **ordering của bản ghi CQL theo clustering key** không tự chứng minh actual business causal order nếu keys được tạo từ clocks sai hoặc producer concurrent.

### 17.4. Search index: full snapshot + revision guard

Một Java projector nhận ProductChanged và ghi Elasticsearch/OpenSearch:

```text
Source Product revision 41 -> sink _id=t-7:p-42, _source.revision=41
Source Product revision 42 -> sink _id=t-7:p-42, _source.revision=42
Late source revision 41   -> must NOT overwrite revision 42
```

Dùng:

- Stable document ID từ business key.
- Full snapshot khi Index/replace.
- External versioning/CAS hoặc serialized consumer per key đúng engine/version.
- Delete tombstones/ledger để tránh resurrect.
- Backfill+catch-up khi mapping/analyzer thay đổi.

Một search write ACK cũng **không đồng nghĩa tài liệu đã search-visible** ngay do near-real-time refresh. Sync lag metric cần phân biệt source commit, sink write ACK và search visibility.

### 17.5. Vì sao không dùng CDC làm một RPC đồng bộ?

HTTP API gọi:

```text
POST /orders -> MongoDB commit -> đợi Neo4j CDC -> đợi Redis invalidation
             -> đợi Cassandra audit -> trả 200
```

thì latency/availability phụ thuộc toàn pipeline; một projection chậm có thể làm request fail dù authoritative write thành công. Nếu nghiệp vụ cho phép eventual consistency, trả receipt/source state sau source commit, expose projection lag/status riêng.

Nếu cần xác nhận downstream trước khi hiển thị một chức năng quan trọng, thiết kế **workflow state machine** và deadline minh bạch; không gắn mơ hồ một blocking await vào mọi CDC path.

## 18. Bảo mật, quyền truy cập và quyền riêng tư của change feeds

### 18.1. CDC reader thường có quyền quan sát dữ liệu rộng

Một consumer được cấp quyền watch toàn database hoặc transaction history có thể đọc các updates/delete metadata và trong trường hợp cấu hình ảnh trước/sau, dữ liệu cá nhân mà API thông thường không trả cho người dùng.

Nguyên tắc:

1. **Least privilege:** chỉ cấp quyền đọc đúng collection/database/stream/CDC procedures cần thiết.
2. **Separate credentials:** reader CDC không tự có quyền drop database, edit role, reconfigure cluster.
3. **TLS/authentication:** bật TLS, xác minh certificates và quản lý secrets bằng vault/identity.
4. **Tenant boundaries:** filter tenant được xác thực trong projector, không chỉ trong dashboard/UI.
5. **Data minimization:** không đẩy toàn bộ before/after image tới mọi sink nếu chỉ cần một ID để invalidate.
6. **Audit:** ghi nhận ai bật CDC, đọc/replay logs và truy cập DLQ.
7. **Retention:** xác định tuổi CDC raw, stream, outbox, Kafka topic, DLQ và backup phù hợp policy.

### 18.2. Redaction và logs

Phản mẫu:

```java
log.error("Change event failed: {}", changeStreamEvent);
```

Một raw event có thể chứa tên người dùng, địa chỉ, email, token hoặc field trước khi xóa. Nên log:

```text
source=mongo-orders
operation=UPDATE
namespace=commerce.orders
eventType=ORDER_STATUS_CHANGED
aggregateKeyHash=...
errorClass=SCHEMA_MISMATCH
checkpointId=...
```

Không log nguyên `resumeToken` nếu token bị coi là dữ liệu nhạy cảm theo chính sách; nếu cần debug, lưu reference/hash và tài khoản có quyền xem token thực. Không thêm user IDs hoặc event IDs làm labels metrics vì cardinality vô hạn.

### 18.3. Hard delete và CDC retention

Xóa một document tại source không tự xóa các copies:

```text
MongoDB current state
  -> CDC history / pre-images
  -> broker topic / outbox
  -> Redis cache
  -> Neo4j projection
  -> Cassandra audit
  -> Search index
  -> backups / logs / DLQ
```

Quy trình privacy deletion phải xét **mục đích, thời hạn lưu, ngoại lệ audit/legal hold, khả năng khôi phục và quyền truy cập**. Không chỉ gửi Delete event tới Redis mà tuyên bố người dùng đã bị xóa khỏi toàn hệ.

Một số audit events có thể phải được giữ theo quy định, nhưng payload có thể cần pseudonymization/redaction; đó là quyết định chính sách, không tự phát sinh từ CDC API.

### 18.4. CDC không tự là authorization

Nếu có event:

```json
{
  "tenantId": "t-7",
  "aggregateId": "o-42",
  "operation": "UPSERT"
}
```

không thể kết luận consumer được phép ghi vào tenant khác chỉ vì event chứa tenantId. Phải xác định event có đến từ **trusted source/connector**, chống spoofing ở broker, xác minh event schema/signature khi cần, và đảm bảo sink write queries luôn scoped theo tenant/business identity.

### 18.5. Mã hóa và retention còn phụ thuộc backups

Xóa CDC entry khỏi stream hoặc nhận `XACK` không đồng nghĩa raw event đã biến mất khỏi backup/snapshot/object storage. Quy trình retention cần định nghĩa metadata và retention thực tế của từng lớp. Nếu lưu outbox events trong MongoDB rồi TTL chúng sau 7 ngày, TTL cũng có deletion lag; không dùng TTL làm cam kết xóa chính xác đến giây.

## 19. Observability: đo “đã đồng bộ đến đâu” có bằng chứng

### 19.1. Dashboard tối thiểu

| Nhóm | Chỉ số/câu hỏi |
|---|---|
| Source writes | Change events/s theo namespace và operation |
| Source history | Oldest replayable position/retention horizon |
| Consumer | Connect/reconnect count, active subscriptions, poll failures |
| Progress | Source offset/token đã nhận vs checkpoint **đã apply** |
| Lag | Event age, processing lag, end-to-end source→sink latency |
| Backpressure | In-flight records, per-partition queue, sink concurrency |
| Redis Streams | Group lag khi có metric phù hợp, PEL size/age, claims, oldest pending |
| Cassandra CDC | `cdc_raw` disk usage, agent lag, connector errors |
| Neo4j CDC | Cursor age/history availability, query latency, transaction log retention |
| MongoDB Change Streams | Oplog window, resume failures, cursor liveness |
| Sink | Apply errors, duplicate receipts, revision conflicts, p95/p99 |
| Reconciliation | Missing/stale/deleted mismatch count, repair throughput |
| DLQ | Records, oldest age, schema errors, reprocess outcomes |

Không suy latency của CDC từ **consumer processing time** đơn thuần. Nếu event đã nằm trong broker 5 giờ, Java có thể xử lý mỗi event trong 5 ms nhưng projection vẫn trễ 5 giờ. Cần theo dõi **age của event khi được apply**, nguồn commit timestamp/offset và backlog.

### 19.2. Các trạng thái tiến độ khác nhau

Một operational state machine:

```text
CAPTURED  -> CHANGE_EXPORTED -> DELIVERED
                                   |
                                   v
                               APPLYING
                                   |
                    +--------------+--------------+
                    |                             |
                    v                             v
                 APPLIED                       FAILED/UNKNOWN
                    |                             |
                    v                             v
               CHECKPOINTED                 RETRY / RECONCILE
```

Nếu broker có ack trước khi sink apply, trạng thái `DELIVERED` **không thể được báo là data synchronized**. Source `CAPTURED` cũng không đồng nghĩa change đã được đích dùng.

### 19.3. SLO và alarms

Ví dụ service SLO theo nghiệp vụ:

```text
99% Product updates:
  source commit -> search-visible within 15 seconds.

99.9% Redis invalidations:
  source commit -> invalidate applied within 5 seconds.

No acknowledged Order event:
  may be silently dropped; every unresolved event must be in
  pending retry, DLQ, or reconciliation workflow.
```

Các con số là ví dụ, **không phải SLA mặc định của các database**. Với read models không critical có thể chọn mốc dài hơn; với quyền/giá/payment, source-of-truth read/authorization cần cơ chế mạnh hơn chỉ dựa projection lag.

### 19.4. Runbook khi consumer lag tăng

1. Xác minh **source event rate** có tăng không.
2. Xem sink error/latency và quota, locks, hot partition/graph supernode.
3. Đo queue lag theo Kafka partition/Redis group/connector.
4. Kiểm tra số in-flight requests và retry storm.
5. So retention horizon với checkpoint cũ nhất.
6. Tăng throughput **đúng chỗ**: batching, concurrency, partition keys, sink capacity.
7. Không tăng concurrency mà làm hỏng per-key ordering/checkpoint.
8. Đặt cảnh báo trước khi history bị cuốn.
9. Nếu đã có gap, dừng pipeline liên quan và chuyển sang reconciliation.
10. Sau phục hồi, so revision/count/tombstone với source trước khi tuyên bố đồng bộ.

### 19.5. Runbook khi token không còn resume được

```text
Symptom: MongoDB resume error / Neo4j CDC cursor invalid /
         Redis Stream entry trimmed / Cassandra CDC history missing.
```

Không:

```text
catch (Exception e) {
    checkpoint = null;
    watchFromNow(); // Bỏ qua mọi thay đổi đã mất.
}
```

Thay vào đó:

1. Ghi nhận source/namespace/last durable checkpoint và thời điểm.
2. Xác minh gap/history loss thay vì chỉ transient network.
3. Chặn quảng bá trạng thái “fully synchronized”.
4. Khởi tạo target mới hoặc reconcile tất cả entities có thể bị ảnh hưởng.
5. Thu thập change stream từ điểm hợp lệ **trước** snapshot.
6. Rebuild/catch-up/check version/tombstones.
7. Chuyển traffic sang projection đã xác minh và lưu incident report.

### 19.6. Runbook khi duplicate gây tăng counter

1. Tìm event ID và attempts trong broker/CDC reader.
2. Xác định sink `INCR`/counter update có receipt hay không.
3. So số logical events trong nguồn với aggregate materialized.
4. Rebuild count từ durable event ledger nếu đã bị cộng sai và có dữ liệu.
5. Thêm idempotency guard trong sink có tính nguyên tử phù hợp.
6. Test crash sau apply nhưng trước ack/checkpoint.

Không “chữa” bằng cách disable retries cho mọi sự kiện: như vậy chỉ đổi lỗi duplicate thành lỗi **mất event**.

## 20. Kiểm thử CDC: chức năng, lỗi, thứ tự và continuity

### 20.1. Ma trận theo từng datastore

| Kịch bản | Môi trường | Assertion tối thiểu |
|---|---|---|
| MongoDB insert/update/delete | Replica set test với Change Streams | Event types, documentKey, token tồn tại |
| MongoDB transaction commit | Transaction được hỗ trợ | Committed mutations xuất hiện theo semantics |
| MongoDB transaction rollback | Bơm lỗi trước commit | Không tạo committed change event giả |
| MongoDB `UPDATE_LOOKUP` bị race | Update rev21 rồi rev22 rất nhanh | Không coi fullDocument rev22 là snapshot rev21 |
| MongoDB resume sau restart | Persist resume token BSON | Không bỏ mất changes còn trong history |
| MongoDB oplog retention expired | Test history gap có kiểm soát | Consumer fail/rebuild, không watch-from-now âm thầm |
| MongoDB collection drop/rename | Invalidate watch | Không retry cùng token vô hạn |
| Redis Pub/Sub disconnected | Disconnect subscriber giữa hai PUBLISH | Không có backlog replay cho message mất |
| Redis expired key notification | Bật notifications, đợi key expiry | Notification không bảo đảm đến chính xác tại TTL deadline |
| Redis Streams consumer group | XREADGROUP + XACK | Entry không được ack trước sink commit |
| Redis Streams process crash | Crash sau sink apply trước XACK | Pending/reclaim và idempotent sink |
| Redis Streams trimmed pending entry | XTRIM/retention trong test | Phát hiện payload missing, không giả đã xử lý |
| Cassandra CDC enabled table | Cassandra + agent/connector tương thích | Mutation xuất hiện trong feed sau committed write |
| Cassandra CDC raw pressure | Controlled staging disk/lag | Cảnh báo/source write availability theo cấu hình |
| Cassandra replica duplication | Connector multi-node | Không nhân một business event thành nhiều effects |
| Cassandra TTL/tombstone | Write with TTL/delete | Không giả expiration là business event timed chính xác |
| Neo4j graph transaction commit | Neo4j CDC enabled test | Change event và business IDs đúng |
| Neo4j graph transaction rollback | Bơm lỗi trước commit | Không phát committed graph event cho rollback |
| Neo4j invalid/expired CDC cursor | History retention test | Có gap handling/rebuild |
| Neo4j relationship delete | Có relationship prior | Sink projection cập nhật đúng, không chỉ node changes |

Không phải mọi test ở bảng có thể chạy bằng Docker image đơn giản. Cần đúng **server edition/version/cluster topology và feature flags** (đặc biệt Neo4j CDC, MongoDB transaction và Cassandra CDC). Nếu feature không được môi trường test hỗ trợ, phải ghi rõ coverage gap; không dùng mock để tuyên bố đã xác minh native guarantees.

### 20.2. Ma trận fault injection theo thứ tự commit/checkpoint

| Fault point | Hậu quả có thể xảy ra | Expected recovery |
|---|---|---|
| Trước database source commit | Không có source change | Không phát business event |
| Sau source commit, trước outbox relay | Outbox tồn tại chưa phát | Relay đọc lại event |
| Sau broker publish, trước relay mark sent | Publish trùng sau restart | Consumer dedup theo event ID |
| Sau CDC read, trước sink write | Event chưa apply | Replay |
| Trong lúc sink write timeout | Unknown outcome | Query receipt/revision, retry an toàn |
| Sau sink commit, trước ACK/checkpoint | Có effect, chưa checkpoint | Replay; effect phải idempotent |
| Sau checkpoint | Event đã apply theo pipeline đúng | Resume tiếp |
| Sau log retention expiry | Không còn đoạn event | Rebuild/reconcile, không silently skip |
| Trong lúc snapshot backfill | Race snapshot vs CDC | Version guard, catch-up |
| Trong lúc alias/index switch | Writers/readers split | Quy trình cutover và check revision |
| Trong lúc consumer rebalance | In-flight acks/ownership đổi | Contiguous checkpoint theo partition, idempotency |
| Trong lúc shutdown không graceful | Streams đóng đột ngột | Durable retry/receipt và resume |

### 20.3. Bài kiểm tra event out-of-order

Tạo ba events:

```json
[
  {"eventId":"e20","aggregateId":"o-42","revision":20,"status":"CREATED"},
  {"eventId":"e21","aggregateId":"o-42","revision":21,"status":"PAID"},
  {"eventId":"e22","aggregateId":"o-42","revision":22,"operation":"DELETE"}
]
```

Gửi đến projector theo các thứ tự:

```text
20, 21, 22     -> deleted
22, 20, 21     -> deleted
21, 21, 20, 22 -> deleted
20, 22, 21     -> deleted
```

Đánh giá **final authoritative projection state**, không chỉ số lần `onNext`. Với hard delete phải có tombstone/revision ledger đủ bền để những stale events không làm resurrect.

### 20.4. Unit test checkpoint ordering bằng fake sink

Ví dụ abstractions tự chứa, không buộc vào driver:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

record Change(String id, String token) {}

class CheckpointOrderTest {
    @Test
    void savesTokenOnlyAfterApply() {
        List<String> trace = new ArrayList<>();
        Flux<Change> feed = Flux.just(
            new Change("e-1", "t-1"),
            new Change("e-2", "t-2"));

        Flux<String> result = feed.concatMap(event ->
            Mono.fromRunnable(() -> trace.add("apply:" + event.id()))
                .then(Mono.fromRunnable(() ->
                    trace.add("checkpoint:" + event.token())))
                .thenReturn(event.id()));

        StepVerifier.create(result)
            .expectNext("e-1", "e-2")
            .verifyComplete();

        assertEquals(List.of(
            "apply:e-1",
            "checkpoint:t-1",
            "apply:e-2",
            "checkpoint:t-2"
        ), trace);
    }
}
```

Đây là **unit test thứ tự operators**, không chứng minh sink thực đã commit hay checkpoint persistence atomic. Cần integration test với chính database và fault injection ở ranh giới apply/ack.

### 20.5. Test “checkpoint vượt gap” khi parallelism cao

Tạo fake events E1, E2, E3; sink E2 bị chặn, E3 hoàn tất:

```text
E1 complete
E2 starts but hangs
E3 completes
Crash before E2 completes
```

Nếu checkpoint đã chuyển tới E3, test phải **fail** vì E2 bị bỏ. Nếu dùng per-partition acknowledged frontier, checkpoint phải dừng tại E1 đến khi E2 hoàn tất hoặc có durable alternate recovery path. Sau khi retry E2, mới được advance.

### 20.6. Test bootstrap với race delete

1. Khởi tạo index/search target mới trống.
2. Chốt capture point trước backfill.
3. Quét Product p-42 revision=10.
4. Trong lúc quét, source xóa p-42 revision=11.
5. Apply delete/tombstone event trước khi snapshot writer finish.
6. Snapshot writer cố ghi revision=10.
7. Assert target cuối cùng vẫn **deleted=revision11**, không resurrect.
8. Khởi động lại consumer, replay duplicate events và assert không đổi kết quả.

### 20.7. Test retention phải đo thời gian thực và tải

Đừng cấu hình broker retention 60 giây rồi kết luận log “đủ” vì test chạy hết trong 10 giây. Cần đo:

- Sustained peak writes/s và average event bytes.
- Cửa sổ retention thực tế của oplog/commitlog/stream/trx log.
- Thời gian consumer restore sau crash.
- Thời gian backfill+catch-up.
- Headroom nếu một sink throttled.

Với test tạo full history loss, không làm trên production hoặc xóa log/thao tác cluster nguy hiểm. Dùng staging được cấu hình ngắn hạn có quyền và mục tiêu rõ.

### 20.8. Kiểm thử domain invariant

Một event `ORDER_PAID` chỉ nên dẫn tới:

```text
One authoritative Order revision
At most one payment effect for that logical operation
At most one audit record by eventId
Graph projection reflects newest revision
Redis cache not older than chosen consistency policy
CDC checkpoint never skips unapplied event
```

Transport có thể deliver event nhiều lần; **điều cần kiểm chứng là effect cuối và khả năng phục hồi**, không phải “consumer callback được gọi đúng một lần”.

## 21. Các sai lầm thường gặp khi đọc change feeds

| Nhầm lẫn | Hậu quả | Cách khắc phục |
|---|---|---|
| Redis Pub/Sub có backlog giống broker | Subscriber offline không thể replay | Dùng Redis Streams hoặc durable outbox/broker |
| Keyspace notifications tự lưu mọi lần SET/DEL | Mất event, không có full payload | Chỉ dùng làm hint với fallback/reconcile |
| Redis Streams tự ghi khi MongoDB thay đổi | Không có XADD nào nếu không có producer | Viết relay/connector có contract |
| XACK xóa event khỏi Redis Stream | Nhầm PEL với stream storage | Quản lý trimming/retention riêng |
| XREADGROUP tự giao lại mọi pending sau restart | Pending cần recovery/claim phù hợp | XPENDING/XAUTOCLAIM, sink idempotency |
| MongoDB oplog là event log vô hạn | Resume token bị hết hiệu lực | Theo dõi history, snapshot/reconcile |
| updateLookup là post-image chính xác tại T của update | Có thể trả state sau update mới hơn | Pre/post images khi hỗ trợ hoặc outbox snapshot |
| Neo4j trigger luôn tương đương native durable CDC | Commit/replay semantics khác | Kiểm tra edition/version/CDC feature |
| Cassandra cdc=true tự tạo business events trong Java | Cần connector, schema conversion, broker | Thiết kế pipeline và theo dõi CDC raw |
| Cassandra TTL luôn tạo một CDC event vào đúng giờ hết hạn | Không có bảo đảm chung | Scheduler/domain event riêng khi cần |
| Resume token là business revision | Token opaque, chỉ đúng một scope | Tạo revision tăng đơn điệu ở source |
| Kafka offset tạo global order | Offset theo partition | Per-key ordering và revision guard |
| Event đến sau chắc chắn mới hơn | Late event có thể cũ hơn | So source revision, không so giờ nhận |
| Cùng event ID nhưng payload khác vẫn là duplicate hợp lệ | Che xung đột dữ liệu | Hash payload, conflict alert và đối chiếu |
| Delete xong không thể bị event cũ hồi sinh | Blind upsert tạo lại | Tombstone/ledger và version guard |
| `flatMap(64)` rồi checkpoint từng result là an toàn | Event nhanh vượt event chưa apply | Contiguous acknowledged frontier |
| MongoDB save rồi Redis PUBLISH là transaction chung | Crash gây mất/phantom event | Transactional outbox |
| Message đã delivered tức sink đã committed | Checkpoint sai | Ack sau confirmed apply |
| Checkpoint trước sink để tránh duplicate | Có thể mất event | Apply trước, checkpoint sau, dedup |
| Sink apply và checkpoint ở hai kho tự atomic | Crash giữa hai bước gây replay | Sink idempotent, receipt/CAS |
| 400 payload invalid cũng retry mãi | Poison event kẹt stream | DLQ, sửa schema, replay có kiểm soát |
| Token expired thì watch từ hiện tại | Silently skip event history | Dừng và rebuild/reconcile |
| Source CDC không cần theo dõi storage | Disk pressure và history cuốn | Capacity, lag, retention alarms |
| Dùng Redis INCR cho mọi event rồi retry tự do | Count bị tăng lặp | Event ledger/atomic idempotency |
| Tất cả projections phải cập nhật trước HTTP 200 | Availability kém, request rất chậm | Source commit receipt + async projection SLO |

### 21.1. Chọn cơ chế theo yêu cầu

| Yêu cầu | Hướng phù hợp | Tránh chọn |
|---|---|---|
| MongoDB Product → search index | Change Streams/outbox + version guard | Redis key expiration event |
| Phát event OrderPaid với business context | Transactional outbox/domain event | Raw field update khi không đủ ngữ nghĩa |
| Cache invalidation best-effort | Pub/Sub hoặc durable message tùy SLA | Pub/Sub nếu không được phép mất event nào |
| Redis-native work queue có replay | Redis Streams + consumer group/PEL | Keyspace notifications |
| Cassandra → analytics/audit | CDC agent/connector + broker/schema | Poll Scan toàn bảng không giới hạn |
| Graph changes có nguồn ở Neo4j | Neo4j CDC đúng version hoặc graph outbox | Before-commit trigger gửi side effect ngoài |
| Privacy deletion nhiều kho | Explicit workflow + reconciliation | Chỉ TTL/key expiration notification |
| Rebuild read model từ nhiều năm | Authoritative snapshot/event store + catch-up | Oplog history ngắn |
| Thanh toán/quyền truy cập hiện hành | Authoritative source + authorization | Projection eventual làm guard duy nhất |

### 21.2. Đánh đổi kiến trúc

**Native Change Streams** có thể đơn giản cho projection chỉ cần phản ánh state, nhưng **outbox** rõ business intent, operation identity và transaction boundary hơn. **Redis Streams** hữu ích cho work queue có replay, nhưng XADD gửi **sau** MongoDB commit vẫn là dual-write. **Cassandra CDC** bắt được mutations từ nhiều write paths, đổi lại cần vận hành agent, retention và xử lý replica/schema. **Neo4j CDC** phù hợp khi chính graph là authoritative source; nếu graph chỉ là projection từ MongoDB, đẩy graph CDC quay về MongoDB có thể tạo vòng lặp.

## 22. Bài tập thực hành

### Bài tập 1 — Phân biệt source CDC và durable broker

Với MongoDB, Redis, Cassandra và Neo4j:

1. Liệt kê nguồn thay đổi gốc: oplog, keyspace notification, XADD Stream, CDC commitlog, graph transaction changes.
2. Ghi cơ chế nào có durable replay trong **retention window** và cơ chế nào mất events khi subscriber offline.
3. Xác định cursor/token/offset/ack API theo store.
4. Nêu ordering guarantee **trong phạm vi nào**, không suy global total order.
5. Cho biết consumer ngắt kết nối 24 giờ sẽ phục hồi thế nào.
6. Chỉ ra trường hợp bắt buộc snapshot/rebuild.

**Đầu ra:** bảng ít nhất sáu cột: source, durability, cursor, ordering, retention, failure recovery.

### Bài tập 2 — MongoDB Change Stream Java consumer

Một MongoDB replica set giữ collection `commerce.orders`:

1. Dùng reactive driver `collection.watch()` đọc insert/update/replace/delete.
2. Log metadata cần thiết mà không log raw customer PII.
3. Lưu resume token BSON **sau khi** sink xử lý event.
4. Restart từ token và chứng minh không bỏ qua event trong oplog còn hiệu lực.
5. Thử `FullDocument.UPDATE_LOOKUP` với update rev21 rồi rev22 thật nhanh; giải thích tại sao có thể thấy state mới hơn.
6. Cho collection drop/rename để quan sát invalidation/namespace lifecycle.
7. Mô phỏng token đã quá cũ so với history; thiết kế rebuild.

### Bài tập 3 — Checkpoint khi xử lý song song

Có E40, E41, E42, trong đó E41 chậm 10 giây và E42 xong sau một giây:

1. Viết phản mẫu `flatMap(event -> apply.then(saveToken))`.
2. Chứng minh tiến checkpoint tới E42 sẽ bỏ mất E41 khi crash.
3. Sửa bằng `concatMap`, đánh giá throughput.
4. Thiết kế một **contiguous acknowledged frontier** khi xử lý song song theo partition.
5. Viết test `E41 hangs, E42 completes`.
6. Giải thích vì sao không dùng phép `max()` số học cho opaque resume tokens.

### Bài tập 4 — Redis Pub/Sub và Redis Streams

1. Dùng Pub/Sub phát thông báo ProductChanged, ngắt subscriber trong lúc publish và kiểm tra mất message.
2. Tạo Redis Stream `product:events` và `XADD` business event có ID ổn định.
3. Tạo group từ `0` rồi nhóm khác từ `$`; giải thích sự khác nhau.
4. `XREADGROUP`, apply vào sink và `XACK` sau confirmed success.
5. Crash sau sink apply trước XACK, reclaim pending và verify idempotency.
6. Trim stream trước replay một pending entry; mô tả continuity gap.
7. Giải thích vì sao SET ở MongoDB **không tự viết XADD** trong Redis.

### Bài tập 5 — Redis keyspace notification và TTL

1. Bật nhóm notifications thích hợp trên Redis test instance.
2. Ghi session key với TTL và đo thời điểm expired notification xuất hiện.
3. Xác minh event không tự chứa toàn bộ session payload.
4. Disconnect subscriber và thử phát lại event trong giai đoạn offline.
5. Vì sao expired cache key không có nghĩa Product/Order đã bị xóa ở authoritative store?
6. Thiết kế session authorization dựa trên authoritative expiresAt/revocation thay vì chờ notification.

### Bài tập 6 — Cassandra CDC pipeline

1. Bật CDC ở bảng Cassandra có primary key phù hợp với use case.
2. Chọn connector/agent và xác định nơi lưu CDC raw logs, checkpoint và broker topic.
3. Thử insert/update/delete; phân tích payload được xuất ra khác business event thế nào.
4. Xử lý duplicate từ replicas/connector theo hợp đồng.
5. Thử TTL/tombstone và giải thích vì sao expiry không tự là event đúng giờ.
6. Mô phỏng connector lag để đánh giá CDC raw disk pressure và source write availability.
7. Java consumer chỉ ack sau sink success; kiểm tra broker offset khi rebalance.
8. Migrate consumer khi CQL schema thêm một cột.

### Bài tập 7 — Neo4j CDC graph change

Cho graph:

```cypher
(:User {uid:'u-42'})-[:PLACED]->(:Order {orderId:'o-42'})
```

1. Kiểm tra edition/version Neo4j test instance có hỗ trợ CDC không.
2. Tạo/đổi property/xóa relationship trong transactions.
3. Đọc change cursor bằng API được deployment hỗ trợ.
4. Rollback một transaction và kiểm tra committed event tương ứng không được phát.
5. Map nodes/relationships bằng business IDs, không chỉ element IDs.
6. Persist cursor rồi restart projector.
7. Mô phỏng history expiry và thiết kế graph snapshot + catch-up.
8. So native CDC với APOC trigger/transaction event handler về commit, durability, replay.

### Bài tập 8 — Transactional outbox trong MongoDB

Một Order command cần ghi:

```text
orders:
    orderId, tenantId, status, revision
outbox:
    eventId, tenantId, aggregateId, revision, eventType, payload
```

1. Ghi Order và Outbox trong **cùng MongoDB transaction** hợp lệ.
2. Cố tình lỗi Outbox insert và xác minh Order rollback.
3. Dùng Change Stream watch collection outbox.
4. Relay tới Kafka/Redis Stream và chỉ checkpoint sau broker confirmation.
5. Crash relay sau publish ACK trước mark sent, quan sát duplicate.
6. Thiết kế consumer receipt với unique eventId và revision guard.
7. Khi oplog không còn token, poll/reconcile outbox tồn đọng thay vì watch-from-now.

### Bài tập 9 — Bootstrap snapshot + CDC catch-up

MongoDB có hai triệu Products và cần tạo search index v2:

1. Xác lập capture point T0 theo CDC contract trước khi bắt đầu snapshot.
2. Backfill trong batches với document ID và source revision.
3. Đúng lúc snapshot đọc p-42 rev10, source xóa p-42 rev11.
4. Chứng minh blind snapshot write sau Delete làm Product hồi sinh.
5. Thêm tombstone/revision guard để kết quả cuối vẫn là rev11 deleted.
6. Replay source changes từ T0 và checkpoint theo source position.
7. Nếu history hết trước khi catch-up, xử lý continuity gap ra sao?
8. Validate bằng revision/count/hash/tombstones rồi mới chuyển alias.

### Bài tập 10 — Đồng bộ bốn kho bằng một source có thẩm quyền

Kiến trúc:

```text
MongoDB  → Order authoritative
Redis    → Order summary cache
Cassandra → audit timeline
Neo4j    → User-Order graph
Search   → keyword/filter projection
```

1. Chọn MongoDB transaction boundary và định nghĩa outbox.
2. Thiết kế eventId, tenantId, aggregateId, aggregateRevision, schemaVersion.
3. Dùng Redis invalidate với chính sách tránh stale-cache race.
4. Dùng Neo4j MERGE relationship với uniqueness và revision guard.
5. Dùng Cassandra deterministic audit event key, không cấp timeuuid mới mỗi retry.
6. Dùng search external version/CAS hoặc per-key ordering để ngăn stale overwrite.
7. Thiết kế replay/DLQ, checkpoint, lag SLO, reconciliation.
8. Khi MongoDB commit mà Neo4j outage, HTTP response nên phản ánh điều gì?

### Bài tập 11 — Cùng event ID, payload khác

```json
[
  {"eventId":"e42","aggregateId":"p-42","revision":42,"priceMinor":1199000},
  {"eventId":"e42","aggregateId":"p-42","revision":42,"priceMinor":1299000}
]
```

1. Vì sao không thể tự nhận cả hai là duplicate bình thường?
2. Thiết kế canonical payload hash/fingerprint và event identity theo tenant.
3. Khi same revision khác payload, chọn error type và alert.
4. Đối chiếu authoritative source revision=42.
5. Viết sink receipt test conflict.
6. Thử schemaVersion khác nhưng semantic payload tương đương, xác định quy tắc canonicalization.

### Bài tập 12 — Phân tích retention và backlog

Giả sử:

```text
Source rate:      5.000 events/s
Sink capacity:    4.000 events/s
Outage duration:  6 giờ
Log retention:    khoảng 8 giờ dưới traffic bình thường
```

1. Tính số events nguồn phát trong 6 giờ.
2. Giải thích vì sao consumer 4.000/s **không thể** catch up nguồn 5.000/s.
3. Nếu traffic tăng gấp ba và retention bị giới hạn theo bytes, cửa sổ thời gian có thể thay đổi ra sao?
4. Thiết kế alert checkpoint age vs oldest replayable position.
5. Đề xuất scale/sharding/batching để sink rate vượt source rate với headroom.
6. Khi token hết hạn, lập runbook rebuild và tiêu chí tuyên bố đồng bộ trở lại.

### Bài tập 13 — Chọn công nghệ theo reliability requirement

Một nhóm đề xuất dùng Redis Pub/Sub để phát sự kiện giao dịch tài chính không được phép mất.

1. Viết đánh giá rủi ro khi subscriber disconnect.
2. Đề xuất MongoDB outbox/authoritative ledger hoặc cơ chế durable phù hợp.
3. Phân biệt *at-least-once delivery* với *exactly-once business effect*.
4. Thiết kế event receipt và duplicate handling.
5. Mô phỏng crash sau payment commit trước event ack.
6. Nêu các giới hạn còn lại dù đã dùng Kafka transactions hoặc Redis Streams.

## 23. Câu hỏi tự kiểm tra

1. CDC khác polling toàn bảng và khác một business domain event ở những điểm nào?
2. Vì sao phải phân biệt source write durability, event history durability và sink commit durability?
3. Redis Pub/Sub cung cấp durable replay cho subscriber offline không?
4. Keyspace notifications của Redis có bảo đảm phát đúng vào thời điểm key TTL hết hạn không?
5. Redis Streams khác Pub/Sub ở retention, consumer group và acknowledgment thế nào?
6. Một lệnh `SET key value` có tự tạo entry trong Redis Stream không?
7. `XACK` có xóa stream entry hay chỉ xử lý pending state của consumer group?
8. Khi consumer crash trước XACK, `XPENDING`/`XAUTOCLAIM` được dùng để làm gì?
9. Một stream bị trim có thể vẫn còn thông tin pending nhưng mất payload không?
10. MongoDB Change Streams yêu cầu loại deployment/topology nào?
11. MongoDB `resumeAfter` khác `startAfter`/`startAtOperationTime` trong những trường hợp nào?
12. Vì sao token trong `ChangeStreamDocument.getResumeToken()` phải được giữ nguyên BSON type?
13. `fullDocument=updateLookup` có thể trả state mới hơn update event không?
14. Pre-/post-images của MongoDB có tự bật trong mọi collection không?
15. Một MongoDB transaction ghi ba documents có bắt buộc xuất thành một CDC event duy nhất không?
16. Khi MongoDB collection drop hoặc rename làm invalidate stream, cần xử lý ra sao?
17. Cassandra CDC dựa trên thành phần storage nào và tại sao cần connector?
18. Khi Cassandra CDC raw storage đầy, điều gì có thể xảy ra với writes nguồn?
19. Cassandra TTL expiration có nhất thiết sinh business event “Expired” đúng giờ không?
20. Cassandra CQL timestamp có phải revision nghiệp vụ tăng đơn điệu trong mọi trường hợp không?
21. Neo4j CDC khác transaction event handler/APOC trigger ở điều gì?
22. Một graph relationship change có đủ thông tin để kết luận business event OrderPaid không?
23. Vì sao không dùng Neo4j internal element ID như khóa cross-store bền vững?
24. Tại sao cursor/offset của hai datastores không thể so sánh trực tiếp để tạo global order?
25. Vì sao checkpoint sau sink apply dẫn đến khả năng replay trùng?
26. Nếu checkpoint **trước** apply rồi process crash, chuyện gì xảy ra?
27. Tại sao dùng `flatMap` song song rồi lưu token theo completion-order có thể bỏ mất events?
28. Một event revision cũ đến sau delete có thể resurrect projection bằng cơ chế nào?
29. Chỉ lưu revision trong payload nhưng không dùng conditional write có bảo vệ lost update không?
30. Vì sao same event ID + same revision nhưng payload khác nên được xem là conflict?
31. Khi nào transactional outbox hữu ích hơn native change stream?
32. Outbox relay có tự bảo đảm chỉ publish một lần không?
33. Vì sao cần capture trước rồi backfill sau khi tạo projection cho dữ liệu nguồn đã tồn tại?
34. Khi snapshot writer và CDC consumer cùng ghi, cần điều kiện gì để chống stale overwrite?
35. Vì sao log retention phải lớn hơn downtime **cộng** restore/catch-up?
36. Consumer rate bằng source rate có thể giảm backlog tích lũy không?
37. Nếu resume token đã hết hạn do oplog rollover, retry token đó mãi có khôi phục event không?
38. Sự khác nhau giữa “event delivered”, “sink applied” và “checkpointed” là gì?
39. Nếu Redis cache key expired, có thể suy Product ở MongoDB đã bị xóa không?
40. Vì sao một Kafka offset commit không thể tạo transaction cùng Neo4j sink?
41. Khi nào nên dùng invalidate cache thay vì copy full snapshot từ event?
42. Những dữ liệu riêng tư nào có thể bị phát tán qua pre/post images, DLQ và logs?
43. Với một CDC consumer quản lý nhiều tenants, filter/authorization cần kiểm tra ở đâu?
44. Một test chỉ assert `onNextCount(1)` có chứng minh exactly-once effect tại sink không?
45. Bằng chứng nào cần có trước khi tuyên bố một projection đã được rebuild/catch-up đầy đủ?

## 24. Checklist triển khai và kết luận

### 24.1. Quy trình thiết kế từ nguồn tới đích

```mermaid
flowchart TD
    A[Chọn authoritative source và business invariants] --> B[Chọn CDC/outbox mechanism]
    B --> C[Định nghĩa event identity + revision + schema]
    C --> D[Định nghĩa source cursor và retention]
    D --> E[Snapshot/bootstrap nếu target chưa có dữ liệu]
    E --> F[Java reader + bounded concurrency]
    F --> G[Idempotent sink + conditional version guard]
    G --> H[Ack/checkpoint sau confirmed apply]
    H --> I[Error retry + DLQ + history gap policy]
    I --> J[Reconciliation + monitoring + failure tests]
    J --> K[Production rollout + SLO/runbook]
```

### 24.2. Checklist theo nguồn sự kiện

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Nguồn dữ liệu nào có thẩm quyền? | Ownership contract và business invariants |
| CDC hay outbox? | Lý do chọn và phạm vi commit/replay |
| Event đến từ committed changes không? | Test transaction commit/rollback |
| Event là mutation hay business fact? | Schema và eventType semantics rõ |
| Có stable event ID và business ID? | Contract, uniqueness/dedup tests |
| Có source revision theo aggregate? | Concurrency/ordering tests |
| Position/token thuộc phạm vi nào? | Namespace/stream/partition/DB metadata |
| History được giữ bao lâu? | Retention metrics và oldest replayable position |
| Consumer offline lâu thì sao? | Replay/resume và rebuild runbook |
| Snapshot bootstrap được tổ chức thế nào? | T0, backfill, catch-up, reconciliation |
| Delete có tombstone/revision không? | Late-event resurrection tests |
| Schema thay đổi có compatibility policy không? | Versioned events và backfill tests |

### 24.3. Checklist theo consumer và sink

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Reader có thể resume sau crash? | Persist token/offset, restart integration test |
| Checkpoint được lưu sau sink commit? | Fault injection apply→ack |
| Song song hóa có làm nhảy checkpoint? | Contiguous ack frontier test |
| Sink có idempotent effect? | Replay cùng event ID nhiều lần |
| Có version guard thật trong DB? | Concurrent stale/new update test |
| Same revision + different payload xử lý thế nào? | Conflict policy/metrics |
| Unknown outcome được resolve ra sao? | Lost ACK/timeout injection |
| Non-retryable schema/auth errors có DLQ? | Poison event test |
| DLQ có durable và bảo vệ PII? | Retention/ACL/encryption policy |
| Sink overload được backpressure? | Bounded queue, concurrency, latency |
| Có metric source→sink lag? | Dashboard + SLO |
| Khi mất history có dừng và rebuild? | Token expiry test |
| Khi rebuild có bỏ sót delete không? | Snapshot/CDC race test |
| Multi-tenant có bị trộn dữ liệu? | Identity/filter/auth tests |

### 24.4. Bảng tổng hợp một câu cho từng cơ chế

| Cơ chế | Ghi nhớ |
|---|---|
| **MongoDB Change Streams** | Đọc committed document changes qua stream/oplog history; dùng resume token đúng scope và đối phó history expiry, updateLookup race |
| **Redis Pub/Sub** | Notification tức thời; subscriber offline mất event, không có durable replay |
| **Redis keyspace notifications** | Hint về thao tác/key expiry, không phải business CDC có snapshot hoặc lịch sử |
| **Redis Streams** | Log do producer XADD; consumer groups/PEL/XACK hỗ trợ replay nhưng cần idempotency và retention |
| **Cassandra CDC** | Low-level commitlog capture qua connector, cần vận hành CDC raw, schema và replica semantics |
| **Neo4j CDC** | Graph changes từ transaction history khi version/edition hỗ trợ; cursor/history cần được kiểm soát |
| **Transactional outbox** | Business event và source state cùng transaction nguồn; relay có thể gửi trùng, sink phải idempotent |

### 24.5. Các nguyên tắc không thể bỏ qua

1. **Không gọi mọi thông báo là CDC durable.** Redis Pub/Sub/keyspace notification không có replay; Redis Streams có replay nhưng chỉ cho entries do producer ghi.
2. **Có cursor chưa đủ để chống mất event.** Phải giữ history còn hợp lệ và lưu checkpoint sau khi apply vào sink; xử lý song song cần contiguous progress.
3. **At-least-once delivery là chuyện bình thường.** Thiết kế dựa trên stable event ID, business revision, idempotent receipt và conditional/versioned sink writes.
4. **CDC event không tự là business event.** Nếu cần OrderPaid/PaymentCaptured với ngữ nghĩa rõ, dùng domain event/outbox ở authoritative source.
5. **Snapshot và stream phải được phối hợp.** Khi có dữ liệu cũ, watch từ NOW là không đủ; capture point trước backfill, catch-up và kiểm tra tombstones/revisions.
6. **Không làm mất history trong im lặng.** Nếu MongoDB oplog/Redis Stream/Cassandra CDC/Neo4j transaction logs đã hết retention, phải báo gap và rebuild/reconcile.
7. **Các kho không có một transaction chung.** Java stream connector, Kafka offset, Redis XACK và Neo4j commit không tự trở thành distributed atomic commit.
8. **Đo cả tính đúng lẫn vận hành.** Lag, oldest retained position, PEL/CDC raw, retry/DLQ, stale revision và data drift quan trọng như throughput.

**Kết luận:** Đọc luồng thay đổi trong hệ Java đa kho là một bài toán **nguồn sự kiện, tính bền vững, thứ tự, checkpoint và tác dụng tại đích**. MongoDB Change Streams, Redis Pub/Sub/Streams, Cassandra CDC, Neo4j CDC và transactional outbox đáp ứng những phạm vi khác nhau; không có cơ chế nào tự bảo đảm mọi event được xử lý đúng một lần xuyên MongoDB, Redis, Cassandra, Neo4j. Một kiến trúc đáng tin cậy cần **nguồn có thẩm quyền, event identity/revision, capture và bootstrap có thể kiểm chứng, sink idempotent, retention headroom, DLQ/reconciliation và fault-injection tests**. Khi mô tả chính xác từng guarantee và failure mode, ta có thể mở rộng hệ thống mà vẫn biết dữ liệu ở các read models được đồng bộ đến đâu và cần làm gì khi có khoảng trống lịch sử.
