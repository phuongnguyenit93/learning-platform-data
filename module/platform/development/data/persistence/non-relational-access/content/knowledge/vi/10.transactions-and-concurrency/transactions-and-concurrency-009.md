# Outbox, quy trình bù trừ và điều phối khi cần cập nhật nhiều nơi

## 1. Bài toán: một hành động nghiệp vụ nhưng nhiều nơi phải thay đổi

Giả sử một ứng dụng Java xử lý yêu cầu thanh toán đơn hàng. Hệ thống sử dụng:

- **MongoDB:** lưu đơn hàng và trạng thái có thẩm quyền.
- **Redis:** cache trạng thái đơn để màn hình tra cứu nhanh.
- **Cassandra:** lưu dòng thời gian sự kiện cho nghiệp vụ phân tích.
- **Neo4j:** lưu quan hệ khách hàng–sản phẩm phục vụ gợi ý.
- **Dịch vụ thanh toán và tồn kho:** các hệ độc lập có quyền quyết định riêng.

Khi một đơn được xác nhận, nhiều nơi cần biết sự thay đổi. Nhưng gọi liên tiếp năm API hoặc lệnh database từ một phương thức Java **không biến chúng thành một transaction duy nhất**.

~~~java
// Phản ví dụ: KHÔNG nguyên tử xuyên nhiều hệ thống.
orderStore.markPaid(orderId);      // MongoDB: thành công
cache.putPaid(orderId);            // Redis: có thể thất bại
timeline.appendPaid(orderId);      // Cassandra: có thể thất bại
graph.recordPurchase(orderId);     // Neo4j: có thể thất bại
~~~

Nếu MongoDB đã commit nhưng Redis timeout, trả lỗi HTTP không làm MongoDB tự rollback. Nếu retry toàn bộ từ đầu, lệnh thanh toán hoặc ghi sự kiện có thể xảy ra hai lần.

Trong chương **Giao dịch và đồng thời** thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài này tập trung vào hai giải pháp khác nhau nhưng thường phối hợp:

1. **Transactional outbox:** giữ **ý định phát sự kiện** cùng một transaction với thay đổi nguồn có thẩm quyền, để relay có thể gửi sự kiện sau commit một cách phục hồi được.
2. **Saga và quy trình bù trừ:** điều phối **nhiều giao dịch cục bộ** thuộc các dịch vụ có quyền sở hữu riêng, xác định bước tiếp theo và việc phải làm khi một bước thất bại.

Bạn sẽ học các ranh giới chính xác, ví dụ Java với MongoDB/Spring, cách cập nhật projection vào Redis/Cassandra/Neo4j, kiểm soát cạnh tranh, retry, idempotency, thời gian chờ và quan sát vận hành. **Mục tiêu không phải hứa “exactly once” một cách chung chung**, mà là thiết kế hành vi có thể kiểm chứng khi lệnh hoặc thông điệp bị lặp, chậm, mất phản hồi hoặc đảo thứ tự.

## 2. Điều gì không được bảo đảm bởi transaction cục bộ?

### 2.1. Phân biệt bốn khái niệm

| Khái niệm | Bảo đảm hoặc mục tiêu | Không có nghĩa |
|---|---|---|
| **Local transaction** | Một tập thao tác được commit/rollback trong phạm vi một hệ lưu trữ hỗ trợ | Mọi lời gọi khác kho tự được commit cùng nhau |
| **Transactional outbox** | Thay đổi nguồn và bản ghi mô tả sự kiện được lưu cùng transaction | Broker đã nhận sự kiện ngay tại thời điểm commit nguồn |
| **Idempotent consumer** | Nhận lại cùng event không tạo tác dụng không mong muốn | Broker không bao giờ gửi sự kiện trùng |
| **Saga/compensation** | Phối hợp bước nghiệp vụ cục bộ và hành động bù có điều kiện | Khôi phục vật lý hệ thống về trạng thái chưa từng có giao dịch |

**Atomicity**, **isolation**, **durability** và **read consistency** cũng là những thuộc tính riêng. Ví dụ: ghi MongoDB với một transaction hợp lệ không bảo đảm Redis đã cập nhật; đọc từ MongoDB secondary vẫn chịu chính sách read concern/read preference. Trong Cassandra, `BATCH` hoặc LWT có phạm vi khác transaction MongoDB; trong Neo4j, graph transaction không ôm luôn thao tác gửi email hay thanh toán ngoài database.

### 2.2. Tình huống lỗi của dual write

Giả sử Java vừa sửa `orders` vừa publish message lên broker:

| Thứ tự thực hiện | Điểm lỗi | Hậu quả |
|---|---|---|
| Ghi DB rồi publish | DB commit, process chết trước publish | Có trạng thái mới nhưng **không có sự kiện** để cập nhật projection |
| Publish rồi ghi DB | Message tới consumer, ghi DB thất bại | Bên đọc thấy sự kiện cho thay đổi **chưa commit** |
| Ghi DB, publish, trả HTTP | Broker nhận sự kiện nhưng ACK bị mất | Producer không biết đã gửi; retry có thể tạo **sự kiện trùng** |
| Ghi nhiều database tuần tự | Kho đầu commit, kho sau timeout | Trạng thái **không đồng bộ**; rollback Java exception không có tác dụng xuyên kho |

Không thể khắc phục mọi khoảng hở này bằng cách đổi API từ synchronous sang `CompletableFuture` hay Reactor `Mono`. Chuyển mô hình I/O chỉ thay cách chờ/kết hợp thao tác, không thay ranh giới commit.

~~~mermaid
sequenceDiagram
    participant API as Java Service
    participant DB as MongoDB
    participant B as Broker
    API->>DB: Commit order = PAID
    DB-->>API: Success
    Note over API: Process crash ở đây
    API--xB: Không thể publish OrderPaid
    Note over DB,B: DB đã đổi, broker chưa biết
~~~

## 3. Transactional outbox: lưu thay đổi và ý định phát sự kiện cùng nhau

**Transactional outbox** bổ sung một bảng/collection `outbox` trong **chính nguồn có khả năng giao dịch cùng dữ liệu nghiệp vụ**. Một command cập nhật đơn và thêm bản ghi outbox **trong một local transaction**.

~~~mermaid
flowchart LR
    CMD["Java command handler"] --> TX["Transaction nguồn"]
    TX --> O[("MongoDB orders")]
    TX --> X[("MongoDB outbox")]
    X --> RELAY["Outbox relay / CDC"]
    RELAY --> BROKER["Event broker"]
    BROKER --> R[("Redis summary")]
    BROKER --> C[("Cassandra timeline")]
    BROKER --> G[("Neo4j projection")]
~~~

Khi transaction **commit**, đồng thời tồn tại:

- Trạng thái mới tại nguồn, ví dụ `Order.status=PAID`, `version=8`.
- Bản ghi `OrderStatusChanged` trong outbox, đủ thông tin để một tiến trình khác xuất bản sau này.

Khi transaction **rollback**, cả hai không được xuất hiện như thay đổi đã commit. Đây là bảo đảm quan trọng nhất của outbox.

**Outbox không tạo giao dịch phân tán giữa nguồn và broker.** Relay vẫn có thể publish trùng sau khi broker đã nhận nhưng trước lúc outbox được đánh dấu gửi thành công. Vì vậy phía nhận phải xử lý **at-least-once và idempotency**.

### 3.1. Dữ liệu một bản ghi outbox

~~~json
{
  "_id": "evt-01JABC",
  "eventType": "OrderStatusChanged",
  "eventSchemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "commandId": "cmd-77",
  "occurredAt": "2026-11-29T09:00:00Z",
  "payload": {
    "orderId": "O-42",
    "status": "PAID",
    "version": 8
  },
  "deliveryStatus": "PENDING",
  "attempts": 0
}
~~~

Các trường cần suy nghĩ:

| Trường | Mục đích | Lưu ý |
|---|---|---|
| `_id` / `eventId` | Danh tính ổn định của một sự kiện, phục vụ dedup | Không tạo ID mới mỗi lần relay retry |
| `commandId` | Tương quan lệnh nghiệp vụ với event | Nên có chính sách duy nhất cho command có tác dụng nhạy cảm |
| `aggregateId` | Phân vùng, xử lý theo từng đơn | Không dùng ID này làm secret |
| `aggregateVersion` | Sắp thứ tự trong **một aggregate** | Không phải global timestamp hay total order toàn hệ |
| `eventType`, `eventSchemaVersion` | Consumer biết cách diễn giải payload | Có chiến lược tương thích schema trước khi thay đổi |
| `payload` | Dữ liệu tối thiểu cần cho projection | Tránh đưa toàn bộ thông tin nhạy cảm/PII không cần thiết |
| `deliveryStatus`, `attempts` | Điều phối relay, retry, theo dõi | Khóa/lease để nhiều relay không tranh chấp vô hạn |

Đây là schema **minh họa**; broker và database có thể yêu cầu thêm metadata như `traceId`, `tenantId`, `partitionKey`, `leaseOwner`, `leaseUntil`, `publishedAt`. Không đưa token, mật khẩu, private key hoặc toàn bộ dữ liệu cá nhân vào event.

### 3.2. Sự kiện nên là điều đã xảy ra

Một event sau commit như `OrderPaid` có nghĩa **trạng thái đơn đã được nguồn có thẩm quyền xác nhận theo policy của nó**. Nó không nên ngầm chứa lời hứa `RedisSynced`, `TimelineStored` hoặc `GraphUpdated` nếu các bước đó chưa xảy ra.

Phân biệt:

- **Command:** `PayOrder` – yêu cầu hành động, có thể bị từ chối.
- **Domain event:** `OrderPaid` – sự kiện nguồn đã chấp nhận.
- **Integration event:** thông điệp công bố ra ngoài, có contract/schema/version.
- **Projection:** bản sao phục vụ đọc, có thể đang trễ.

Một command có thể tạo nhiều event, hoặc một domain event được chuyển thành integration event. Đừng dùng tên event để thay thế ràng buộc về thời điểm commit và mức nhất quán.

## 4. Ví dụ Java: MongoDB transaction ghi trạng thái và outbox

Giả sử `orders` là collection có `_id`, `status` và `version`. Spring Data MongoDB cấu hình **`MongoTransactionManager`** cùng `MongoTemplate`; môi trường MongoDB phải hỗ trợ transactions và đã bật cấu hình topology phù hợp.

Đoạn ví dụ dưới dùng `TransactionTemplate` để thể hiện ranh giới transaction một cách rõ ràng:

~~~java
import com.mongodb.client.result.UpdateResult;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.transaction.support.TransactionTemplate;

record OrderReceipt(String orderId, String status,
                    long version, String eventId) {}

final class MongoOrderCommandService {
    private final MongoTemplate mongo;
    private final TransactionTemplate transactions;

    MongoOrderCommandService(
        MongoTemplate mongo, TransactionTemplate transactions
    ) {
        this.mongo = mongo;
        this.transactions = transactions;
    }

    OrderReceipt markPaid(
        String orderId, long expectedVersion, String commandId
    ) {
        // commandId phải có danh tính ổn định qua các lần retry.
        return Objects.requireNonNull(transactions.execute(status -> {
            Query predicate = Query.query(
                Criteria.where("_id").is(orderId)
                    .and("version").is(expectedVersion)
                    .and("status").is("PENDING")
            );
            Update change = new Update()
                .set("status", "PAID")
                .inc("version", 1);

            UpdateResult updated = mongo.updateFirst(
                predicate, change, "orders"
            );
            if (updated.getMatchedCount() != 1L) {
                // Throw để transaction rollback.
                throw new IllegalStateException(
                    "Order absent, status invalid or version conflict"
                );
            }

            long newVersion = expectedVersion + 1;
            // Minh họa dùng commandId làm eventId để hỗ trợ dedup.
            Document event = new Document("_id", commandId)
                .append("eventType", "OrderStatusChanged")
                .append("eventSchemaVersion", 1)
                .append("aggregateId", orderId)
                .append("aggregateVersion", newVersion)
                .append("commandId", commandId)
                .append("occurredAt", Date.from(Instant.now()))
                .append("deliveryStatus", "PENDING")
                .append("attempts", 0)
                .append("payload", new Document("orderId", orderId)
                    .append("status", "PAID")
                    .append("version", newVersion));

            mongo.insert(event, "outbox");
            return new OrderReceipt(
                orderId, "PAID", newVersion, commandId
            );
        }));
    }
}
~~~

**Giới hạn cần hiểu trước khi dùng vào production:**

1. `MongoTemplate` và `TransactionTemplate` phải tham gia **cùng MongoDB transaction manager/session**. Nếu cấu hình sai, hai lệnh có thể commit độc lập; chỉ thấy annotation hoặc tên biến không chứng minh transaction có hiệu lực.
2. Transaction ở đây bao phủ **hai collection trong MongoDB**: `orders` và `outbox`. Không có Redis/Cassandra/Neo4j hay broker trong transaction.
3. `commandId` phải được tạo từ đầu ở client/service và **giữ nguyên** qua retry. `_id` duy nhất của outbox giúp không commit hai event cùng ID; nếu command bị gửi lại, application phải có logic **tra cứu trạng thái command đã xử lý** để trả lại kết quả trước đó thay vì báo conflict mơ hồ.
4. Ví dụ ném `IllegalStateException` cho 404/409 để minh họa rollback; ứng dụng thực nên phân biệt **NOT_FOUND, INVALID_TRANSITION, VERSION_CONFLICT và UNKNOWN_OUTCOME**.
5. Nếu commit bị timeout hoặc driver trả lỗi kiểu **unknown commit result**, không được tự kết luận “chưa ghi”. Cần retry theo semantics của transaction driver và/hoặc tra cứu `commandId`.
6. Việc một lệnh cập nhật và insert outbox commit cùng nhau **không chứng minh** một callback bên ngoài đã chạy thành công. Đừng gửi email/thu tiền trực tiếp bên trong transaction có thể retry.

Khi dùng `@Transactional` thay `TransactionTemplate`, cùng các điều kiện vẫn áp dụng: proxy/method boundary, transaction manager được chọn, không tạo một subscription async tách khỏi ngữ cảnh transaction.

### 4.1. Các chỉ mục cần thiết

- `orders._id` là khóa định danh duy nhất; `version` và `status` nằm trong điều kiện CAS để bảo vệ transition.
- `outbox._id` duy nhất, bảo vệ event/command ID ở phạm vi đã định.
- Một index phục vụ relay có thể theo `deliveryStatus, nextAttemptAt, occurredAt`; **chọn thứ tự index sau khi đã biết chính xác predicate và sort của relay**.
- Nếu cần tìm lại command, có thể đặt unique constraint/index theo `commandId` và phạm vi `tenantId` phù hợp. Không giả định uniqueness toàn hệ khi command ID thực tế chỉ duy nhất theo tenant.

**Không dùng TTL index xóa outbox ngay khi vừa đánh dấu đã gửi** nếu chưa biết chính sách retention, khả năng replay, audit và tốc độ consumer. Outbox có thể tăng nhanh: cần lưu trữ, dọn dẹp và phân quyền phù hợp.

## 5. Outbox relay: từ bản ghi bền vững đến broker

Relay chịu trách nhiệm đọc các event chưa gửi từ outbox, publish tới broker hoặc dịch vụ nhận, rồi đánh dấu tiến độ.

~~~mermaid
sequenceDiagram
    participant TX as MongoDB outbox
    participant R as Relay
    participant B as Broker
    participant C as Consumer
    R->>TX: Claim event e8 (lease)
    TX-->>R: e8
    R->>B: Publish e8, key=Order/O-42
    B-->>R: ACK
    R->>TX: Mark published
    B->>C: Deliver e8
    C->>C: Idempotent apply / ack
~~~

**Thứ tự và điểm xác nhận rất quan trọng:** relay chỉ nên coi event đã publish sau **ACK có ý nghĩa rõ ràng** từ broker. Nhưng nếu broker đã lưu event và ACK không đến được relay, relay phải gửi lại; do đó consumer phải chịu được duplicate.

### 5.1. Polling, CDC và log tailing

| Phương án | Cơ chế | Ưu điểm | Điều cần quản lý |
|---|---|---|---|
| **Polling publisher** | Định kỳ query outbox pending, claim/lease, publish, cập nhật trạng thái | Dễ hiểu; chủ động batching và retry | Tần suất poll, chỉ mục, lease, contention, backlog, thứ tự |
| **CDC/log-based relay** | Theo dõi thay đổi outbox từ change stream/oplog/log khi được hỗ trợ | Có thể giảm polling và bám sát commit log | Resume token/offset, hạn chế lưu trữ log, restart, event lặp, bảo mật connector |
| **Kết hợp** | CDC phục vụ realtime, polling/reconciliation phát hiện lỗ hổng | Tăng khả năng phục hồi | Không cho hai đường tạo sai thứ tự hoặc phát trùng ngoài hợp đồng |

Với MongoDB, **change streams** có thể cung cấp thay đổi sau commit ở topology được hỗ trợ. Tuy nhiên, change stream **không phải** một message queue bền vô hạn: cần quản lý resume token, độ dài retention log, sự cố consumer chậm và replay/backfill. Khi mất cửa sổ resume, phải có cơ chế rà soát outbox ở nguồn nếu kiến trúc yêu cầu.

### 5.2. Claim/lease khi nhiều relay cùng chạy

Một relay production thường cần trạng thái:

~~~text
PENDING -> IN_FLIGHT (leaseOwner, leaseUntil)
IN_FLIGHT -> PUBLISHED (sau broker ACK)
IN_FLIGHT -> PENDING/RETRY (thất bại có backoff)
IN_FLIGHT (lease hết hạn) -> được claim lại
~~~

Việc **claim** phải là thao tác có điều kiện/nguyên tử ở nguồn (ví dụ `findOneAndUpdate`/find-and-modify phù hợp), không phải “SELECT pending → xử lý → UPDATE” một cách không khóa khi nhiều relay đọc cùng bản ghi. Cần token sở hữu lease để một worker đã hết hạn **không ghi đè trạng thái** của worker mới.

~~~text
for each claimed event with lease token:
    try:
        publish(event, partitionKey=aggregateId)
        wait for broker's durable acknowledgement
        markPublishedIfLeaseStillOwned(eventId, leaseToken)
    catch retryableError:
        record failure and schedule bounded exponential backoff
    catch permanentError:
        quarantine / alert / resolve explicitly
~~~

Đây là **pseudocode thiết kế**, không phải API thư viện. Một lease có thể hết hạn trong lúc publish đang diễn ra, khiến hai relay cùng gửi một event; idempotency ở consumer vẫn bắt buộc.

### 5.3. Bảo đảm thứ tự theo aggregate

Ví dụ cùng một đơn phát `OrderCreated(v1)`, `OrderPaid(v2)`, `OrderShipped(v3)`. Nếu relay publish `v3` trước `v2`, read model “latest state” có thể dùng version để **không lùi về dữ liệu cũ**, nhưng timeline cần giữ cả ba sự kiện đúng ngữ nghĩa.

Để bảo vệ thứ tự khi cần:

- Ghi `aggregateVersion` trong nguồn cùng transaction.
- Sử dụng partition key theo `aggregateId` cho broker có tính thứ tự **trong cùng partition**.
- Tổ chức relay tránh publish đồng thời các version của cùng aggregate theo thứ tự tùy ý.
- Consumer có cơ chế phát hiện **gap** (`v1` rồi `v3` khi cần `v2`) và chính sách chờ, nạp lại snapshot hoặc reconciliation.

**Không có total order toàn hệ** chỉ vì mỗi aggregate có version. Nếu invariant liên quan hai đơn, hai khách hoặc hai kho, cần một cơ chế điều phối mạnh hơn thay vì so version khác aggregate.

## 6. Consumer: nhận ít nhất một lần nhưng chỉ áp dụng hiệu ứng phù hợp

Sau relay là các consumer độc lập:

- **Redis:** cập nhật `order:O-42:summary` hoặc xóa/invalidate key cache.
- **Cassandra:** lưu event vào timeline theo khóa phân vùng và thời gian, với `eventId` tránh bản ghi lặp.
- **Neo4j:** cập nhật quan hệ mua hàng theo event, có constraint/transaction thích hợp.

Nếu consumer xử lý xong rồi chết **trước khi ACK** broker, cùng event có thể được gửi lại. Vì vậy:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant P as Projection DB
    B->>C: Deliver e8
    C->>P: Apply e8 atomically or deduplicate
    P-->>C: Success
    Note over C: Consumer crash before ACK
    B->>C: Redeliver e8
    C->>P: Detect already applied / ignore safely
    P-->>C: No additional business effect
    C->>B: ACK
~~~

### 6.1. Trạng thái hiện tại và timeline không có cùng chính sách

**Latest-state projection** giữ `sourceVersion`: chỉ ghi event mới hơn theo cùng aggregate. Event v7 tới sau v8 không được hạ trạng thái về v7.

**Event timeline** giữ mọi sự kiện hợp lệ theo `eventId` và thứ tự logic; không thể bỏ toàn bộ event v7 chỉ vì đã nhìn thấy v8, nếu audit cần đầy đủ các bước. Có thể deduplicate theo event ID, xử lý thiếu khoảng version và dùng reconciliation.

| Đích | Danh tính chống lặp | Đối phó event sai thứ tự | Thao tác phù hợp |
|---|---|---|---|
| Redis latest state | Aggregate key + `sourceVersion` | Chỉ nhận version mới hơn bằng thao tác nguyên tử | Lua script hoặc CAS trong một phạm vi Redis |
| Cassandra timeline | `eventId` hoặc event key có uniqueness rõ | Lưu lịch sử và kiểm tra gap/version theo thiết kế | Primary key event; LWT khi thật sự cần conditional insert |
| Neo4j graph projection | Event marker độc nhất + constraint | Tính toán trạng thái quan hệ theo version/semantics | Transaction graph và constraint chống lặp |
| Hệ gửi email | Notification ID / event ID | Tránh gửi email trùng nếu có thể; xác nhận ngoài DB có thể không rõ | Idempotency tại provider hoặc lưu ý định và trạng thái gửi |

**Chỉ ghi marker `processed(eventId)` rồi thực hiện effect ở ngoài transaction** không đủ bảo đảm: crash sau marker trước effect khiến event bị coi là xử lý xong. Nếu marker và effect ở **cùng kho có transaction**, hãy ghi trong cùng transaction. Nếu effect ở hệ ngoài, cần giao thức xử lý unknown outcome và đối soát.

### 6.2. Redis latest-state bằng Lua

Ví dụ một Redis Hash chứa `status` và `sourceVersion`. Script sau kiểm tra và cập nhật **trong cùng lệnh server**:

~~~lua
-- KEYS[1] = "order:O-42:summary"
-- ARGV[1] = newVersion, ARGV[2] = newStatus
local old = redis.call('HGET', KEYS[1], 'sourceVersion')
local incoming = tonumber(ARGV[1])
if incoming == nil then
    return redis.error_reply('invalid version')
end
if old ~= false and tonumber(old) >= incoming then
    return 0
end
redis.call('HSET', KEYS[1],
    'sourceVersion', ARGV[1],
    'status', ARGV[2])
return 1
~~~

Với dữ liệu version hợp lệ, duplicate hoặc event cũ không sửa projection. Đây là ví dụ cho **latest state**, không phải lịch sử. Nếu cache có TTL, việc đặt lại TTL cần cùng chính sách với thao tác này (có thể thêm lệnh `EXPIRE` trong script); nếu key bị eviction, consumer phải có đường nạp lại từ nguồn/replay.

Redis script có tính nguyên tử **trong phạm vi thực thi Redis phù hợp**, không có transaction với MongoDB, Cassandra hay Neo4j. Redis Cluster có quy tắc key slot nếu script truy cập nhiều key.

### 6.3. Cassandra: idempotency theo event ID

Để lưu timeline, có thể thiết kế khóa:

~~~sql
CREATE TABLE order_events_by_order (
    order_id text,
    event_id text,
    source_version bigint,
    event_type text,
    occurred_at timestamp,
    PRIMARY KEY ((order_id), event_id)
);
~~~

Với schema này, một `event_id` cố định trên **cùng `order_id`** xác định row; ghi lại cùng ID có thể trở thành upsert vào cùng row khi dữ liệu đồng nhất. Tuy nhiên, nếu yêu cầu **phân biệt “đã có sự kiện” trước khi thực thi một tác dụng phụ khác**, hoặc bảo vệ chính xác bất biến, cần cân nhắc `INSERT ... IF NOT EXISTS` (LWT) theo chi phí và scope.

Thiết kế timeline theo thứ tự thời gian cần xem lại **clustering key**: bảng ví dụ chỉ ưu tiên dedup/lookup theo event ID, **không tối ưu truy vấn trang theo thời gian**. Một bảng `order_events_by_time` hoặc materialized projection riêng có thể cần thiết. Nếu ghi sang hai bảng Cassandra, đừng suy chúng luôn là một transaction ACID tổng quát; kiểm soát event replay và đối soát.

**Không dùng Cassandra counter làm hiệu ứng “đếm đúng một lần”** chỉ vì message có event ID: retry phép cộng counter có thể tăng hai lần. Cần mô hình idempotency ở nguồn hoặc phép tổng hợp từ các event duy nhất.

### 6.4. Neo4j: marker và graph change cùng transaction

Nếu consumer tạo quan hệ `(:Customer)-[:BOUGHT]->(:Product)`, cần biết event `OrderPaid` đã được xử lý chưa và có thể chạy đồng thời không. Phương án thường gặp:

1. Tạo uniqueness constraint cho danh tính `ProcessedEvent.id`, `Customer.id`, `Product.id`.
2. Trong **một Neo4j transaction**, xác định/claim event ID; nếu đã có marker thành công thì bỏ qua.
3. Cập nhật/tạo quan hệ theo khóa nghiệp vụ và phiên bản; ghi marker sau khi hiệu ứng đã được thực hiện **trong cùng transaction**.
4. Commit rồi mới ACK broker.

Nếu hai consumer cùng tranh xử lý event, uniqueness constraint và transaction/locking phải làm một bên xử lý thành công, bên kia quan sát kết quả đã xử lý hoặc conflict/retry an toàn. `MERGE` đơn lẻ **không chứng minh** toàn bộ cơ chế exactly-once, nhất là khi quan hệ và marker có nhiều điều kiện.

## 7. Outbox không giải quyết mọi cập nhật nhiều nơi: khi nào cần saga?

**Outbox** bảo đảm không thất lạc ý định công bố một thay đổi nguồn đã commit. Nó rất phù hợp khi Redis/Cassandra/Neo4j là **projection** có thể cập nhật sau.

Nhưng nếu nhiều thành phần **đều có quyền quyết định nghiệp vụ độc lập**, ví dụ:

- Inventory Service phải giữ chỗ hàng.
- Payment Service phải xác nhận hoặc từ chối ủy quyền thanh toán.
- Shipping Service phải nhận yêu cầu tạo vận đơn.
- Order Service chỉ được xác nhận đơn nếu các điều kiện cần thiết đã đạt.

Khi đó, một transaction cục bộ tại Order Service không thể ép Payment Service và Inventory Service commit cùng lúc. **Saga** là một chuỗi **giao dịch cục bộ** được điều phối, có trạng thái tiến trình và chiến lược bù trừ/tiếp tục khi có lỗi.

### 7.1. Ví dụ saga đặt đơn

~~~mermaid
flowchart TD
    A["Create order PENDING"] --> B["Reserve inventory"]
    B --> C{"Đã giữ hàng?"}
    C -- "Không" --> X["Reject order"]
    C -- "Có" --> D["Authorize payment"]
    D --> E{"Payment authorized?"}
    E -- "Không" --> F["Release reservation"]
    F --> G["Cancel order"]
    E -- "Có" --> H["Confirm order"]
    H --> I["Outbox: OrderConfirmed"]
    I --> J["Update cache/timeline/graph eventually"]
~~~

Các bước là ví dụ, không phải thứ tự bắt buộc cho mọi hệ thống thanh toán. Có thể cần quy trình **authorize → capture** hoặc giữ hàng trước/sau tùy mô hình rủi ro. Mỗi bước phải có ID duy nhất, timeout, trạng thái, cách xác nhận đã thực hiện và hành vi bù khi thất bại.

**Một saga không giữ transaction database mở xuyên nhiều lời gọi mạng**. Thay vào đó nó commit từng bước, lưu tiến độ và chịu được việc toàn bộ process Java restart giữa chừng.

### 7.2. Bù trừ không phải rollback ACID

| Hành động đã hoàn tất | Bù trừ khả dĩ | Vì sao không phải rollback tức thời |
|---|---|---|
| Giữ chỗ 2 sản phẩm | Giải phóng đúng reservation ID còn hiệu lực | Có thể đã hết hạn hoặc chuyển thành giao hàng |
| Ủy quyền thanh toán | Void/release authorization | Provider có thời gian xử lý, trạng thái pending |
| Đã capture tiền | Refund theo chính sách | Refund có thời gian, phí và audit; khách vẫn có thể thấy giao dịch trước đó |
| Tạo vận đơn | Hủy vận đơn nếu chưa bàn giao | Nếu hàng đã giao cho đơn vị vận chuyển có thể cần quy trình trả hàng |
| Gửi email | Gửi thông báo đính chính | Không thể “thu hồi” email người nhận đã đọc |
| Ghi sự kiện vào timeline audit | Thêm sự kiện điều chỉnh | Không nên xóa mất dấu vết nghiệp vụ đã xảy ra |

Bù trừ cần được định nghĩa theo **nghĩa nghiệp vụ**, không phải một lệnh `DELETE` đối xứng với `INSERT`. Một bước có thể **không thể đảo ngược hoàn toàn**, nên saga đôi khi phải dùng **forward recovery**: tiếp tục hoặc xử lý thủ công thay vì cố quay lại trạng thái ban đầu.

## 8. Orchestration hay choreography?

Hai cách điều phối phổ biến:

**Orchestration:** một **orchestrator** giữ state của quy trình, gửi command tới từng service và nhận phản hồi/event để quyết định bước tiếp theo.

**Choreography:** các service phản ứng với event; không có một bộ điều phối tập trung giữ toàn bộ luồng dưới dạng một state machine duy nhất.

### 8.1. So sánh

| Tiêu chí | Orchestration | Choreography |
|---|---|---|
| Biết bước kế tiếp | Orchestrator | Quy ước event/consumer của các service |
| Quan sát trạng thái saga | Tập trung hơn, có workflow ID và step status | Cần tracing/correlation xuyên nhiều service |
| Quy trình phức tạp, bù nhiều bước | Dễ thể hiện thứ tự, timeout và chính sách bù | Dễ trở thành chuỗi event khó theo dõi |
| Mức phụ thuộc | Service phụ thuộc contract command; orchestrator biết workflow | Service phụ thuộc contract event và ý nghĩa thời điểm publish |
| Khả năng thay đổi | Sửa workflow tập trung nhưng dễ thành điểm quản lý lớn | Các service tương đối tự trị, thay đổi event contract có thể lan rộng |
| Sự cố điều phối | Cần lưu state bền, retry và khả năng HA của orchestrator | Cần mọi consumer bền, không bỏ event, ngăn vòng lặp và kiểm soát thứ tự |

Không có lựa chọn luôn tối ưu. Với một quy trình thanh toán–tồn kho nhiều nhánh bù, **orchestration thường dễ kiểm toán và khôi phục**. Với một sự kiện `OrderPaid` chỉ kích hoạt các projection độc lập, **choreography qua integration events** thường tự nhiên hơn.

### 8.2. Khi choreography biến thành “điều phối ngầm”

Ví dụ:

~~~text
OrderCreated
  -> InventoryReserved
     -> PaymentAuthorized
        -> ShipmentCreated
           -> OrderConfirmed
~~~

Nếu mỗi service phải biết phản ứng với mọi sự kiện và tự đoán bước tiếp, việc thêm một bước kiểm tra gian lận có thể ảnh hưởng nhiều consumer. Các vòng phản ứng và retry có thể tạo **event storm** nếu không có correlation ID/state transition guard.

Một orchestrator bền có thể được tự xây dựng với một bảng/workflow store hoặc sử dụng workflow engine phù hợp. Dù chọn cách nào, **nguồn có thẩm quyền của từng bước** vẫn ở service sở hữu nghiệp vụ; orchestrator không nên cập nhật trực tiếp database nội bộ của mọi service để bỏ qua API/contract.

## 9. Thiết kế một saga state machine an toàn trước concurrency

### 9.1. Trạng thái phải được lưu bền

Một saga đặt đơn có thể lưu:

~~~json
{
  "sagaId": "saga-O-42",
  "orderId": "O-42",
  "state": "PAYMENT_AUTHORIZATION_PENDING",
  "version": 5,
  "inventoryReservationId": "res-42",
  "paymentCommandId": "pay-O-42-v1",
  "deadlineAt": "2026-11-29T09:05:00Z",
  "lastCompletedStep": "RESERVE_INVENTORY",
  "nextRetryAt": "2026-11-29T09:02:00Z"
}
~~~

Cần phân biệt:

- **Workflow ID / saga ID:** một instance quy trình.
- **Command ID:** danh tính ổn định cho một lời gọi có tác dụng phụ, giữ nguyên qua retry.
- **Event ID:** danh tính message phát ra từ một bước đã commit.
- **Aggregate version:** bảo vệ trạng thái đơn và thứ tự cập nhật.
- **Step attempt:** số lần thử để giám sát/backoff, **không phải một payment mới**.

### 9.2. Quy tắc chuyển trạng thái

| Trạng thái hiện tại | Tín hiệu | Trạng thái tiếp theo | Hành động |
|---|---|---|---|
| `PENDING` | `InventoryReserved` | `PAYMENT_PENDING` | Gửi `AuthorizePayment` với command ID cố định |
| `PENDING` | `InventoryRejected` | `CANCELLING` | Hủy đơn theo điều kiện |
| `PAYMENT_PENDING` | `PaymentAuthorized` | `CONFIRMING` | Xác nhận đơn |
| `PAYMENT_PENDING` | `PaymentRejected` | `RELEASING` | Giải phóng reservation đúng ID |
| `CONFIRMING` | `OrderConfirmed` | `COMPLETED` | Kết thúc workflow, phát integration event |
| `RELEASING` | `InventoryReleased` | `CANCELLED` | Kết thúc bù trừ |

Mọi transition phải có **guard**: event đến lặp, quá hạn hoặc từ một workflow khác không được làm state nhảy lùi. Dùng CAS/optimistic locking trên `saga.version` hoặc một cơ chế serialize theo `sagaId` để tránh hai worker cùng xử lý bước kế tiếp. Sự kiện tới sai thứ tự có thể được lưu/chờ/đối soát, thay vì tự động áp dụng.

### 9.3. Bù trừ cũng cần idempotency

Giả sử `ReleaseInventory(res-42)` đã giải phóng chỗ, nhưng ACK tới orchestrator bị mất. Retry phải **không giải phóng thêm số hàng khác**. Inventory Service cần nhận `reservationId`, kiểm tra trạng thái và trả kết quả nhất quán cho những lần gọi trùng.

Tương tự, payment provider có thể trả `PENDING` sau timeout; orchestrator cần **query trạng thái theo provider idempotency key/reference** trước khi quyết định void/refund hoặc tạo thanh toán mới.

## 10. Ví dụ Java: port và orchestrator mô tả saga

Nên tách quyết định nghiệp vụ khỏi cách gửi HTTP/event:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;

record SagaId(String value) {}
record ReservationId(String value) {}
record PaymentReference(String value) {}

enum OrderSagaState {
    PENDING, INVENTORY_RESERVED, PAYMENT_PENDING,
    CONFIRMING, COMPLETED, RELEASING, CANCELLED, MANUAL_REVIEW
}

record OrderSaga(
    SagaId id,
    String orderId,
    OrderSagaState state,
    long version,
    Optional<ReservationId> reservation,
    Optional<PaymentReference> payment
) {}

interface SagaStore {
    Optional<OrderSaga> load(SagaId id);

    // Chỉ thay đổi state nếu expectedVersion còn đúng.
    boolean compareAndSet(OrderSaga next, long expectedVersion);
}

interface InventoryPort {
    CompletionStage<ReservationId> reserve(
        String orderId, String reservationCommandId
    );
    CompletionStage<Void> release(
        ReservationId reservationId, String releaseCommandId
    );
}

interface PaymentPort {
    CompletionStage<PaymentReference> authorize(
        String orderId, String paymentCommandId
    );
    CompletionStage<Void> voidAuthorization(
        PaymentReference reference, String voidCommandId
    );
}
~~~

Đây là **hợp đồng minh họa**, không phải một orchestrator hoàn chỉnh. Dù `CompletionStage` biểu diễn I/O bất đồng bộ, code vẫn cần một **workflow store bền** và cơ chế phục hồi sau restart. Nếu dùng event-driven commands, các lệnh gửi ra từ orchestrator cũng có thể dùng **outbox của workflow store** để tránh lỗi “state đã chuyển nhưng command chưa gửi”.

### 10.1. Cách tổ chức một bước bền vững

Một bước như “đã giữ hàng, cần authorize payment” nên được điều phối theo nguyên tắc:

~~~text
1. Load saga, kiểm tra đang ở INVENTORY_RESERVED.
2. Trong local transaction của saga store:
     - CAS state -> PAYMENT_PENDING, version + 1.
     - Ghi outbox command AuthorizePayment với paymentCommandId cố định.
3. Commit.
4. Relay publish command từ outbox.
5. Payment Service idempotently xử lý command, lưu kết quả và event.
6. Orchestrator nhận event có sagaId + commandId, kiểm tra guard và
   đưa state sang CONFIRMING hoặc RELEASING.
~~~

Nếu process chết sau bước 3, outbox vẫn còn để phát command. Nếu command bị publish hai lần, Payment Service phải deduplicate. Nếu hai orchestrator worker cạnh tranh, CAS ngăn state bị cập nhật trái thứ tự; worker thua có thể reload saga rồi quyết định lại.

### 10.2. Không block event loop bằng lời gọi đồng bộ

Trong Java, có thể thực hiện command handler bằng Spring MVC và MongoDB transaction **đồng bộ**, còn relay dùng async client. Hoặc hệ thống có thể dùng Reactor/WebFlux và reactive driver nếu hỗ trợ transaction tương thích.

**Async/reactive không thay đổi khả năng atomic của hai kho khác nhau.** Nếu dùng WebFlux mà adapter vẫn blocking, hãy chọn ranh giới scheduling/driver phù hợp và giới hạn concurrency; không gọi `.block()` trên event loop để “đợi cho chắc đã commit”. Tính bền của workflow đến từ **giao dịch và dữ liệu lưu trữ**, không đến từ một callback còn nằm trong RAM.

## 11. Lỗi nào cần retry, bù trừ hay can thiệp thủ công?

Không phải mọi lỗi nên được xử lý giống nhau:

| Loại sự cố | Ví dụ | Hướng xử lý |
|---|---|---|
| **Transient infrastructure** | Timeout ngắn, mất kết nối, leader đổi | Retry bounded + backoff/jitter nếu thao tác idempotent hoặc có command ID |
| **Business rejection** | Hết tồn kho, thẻ bị từ chối | Chuyển trạng thái hợp lệ, kích hoạt bù trừ phù hợp |
| **Unknown outcome** | Provider đã nhận payment nhưng ACK mất | Query theo idempotency/reference, reconciliation; không tạo payment mới ngay |
| **Permanent configuration** | Sai credential, schema event không tương thích | Dừng retry vô hạn, cảnh báo, sửa cấu hình/schema |
| **Poison event** | Payload hỏng, không deserializable | Quarantine/DLQ có quyền truy cập giới hạn, sửa và replay có kiểm soát |
| **Compensation failed** | Payment void API không khả dụng | Giữ saga ở trạng thái chờ/bù, retry hoặc manual review |
| **Irreversible step** | Hàng đã giao, tiền đã settlement | Forward recovery, hoàn tiền/trả hàng theo quy trình, audit |

**Không đánh đồng lỗi HTTP với thất bại thực tế của command**. HTTP 504 có thể xuất hiện sau khi downstream đã commit. Một saga cần `UNKNOWN` hoặc `PENDING_RECONCILIATION` thay vì suy diễn “chưa làm”.

### 11.1. Retry có giới hạn và thời gian chờ tổng

Ba lần retry mỗi lần timeout 5 giây có thể khiến workflow chờ ít nhất 15 giây, chưa kể backoff, trong khi đơn hết hạn giữ hàng sau 10 giây. Phải lập **deadline theo nghiệp vụ**, timeout từng bước và giới hạn retry phù hợp.

Đối với retry:

- Phân loại lỗi retryable; lỗi quyền, schema và business rejection không nên retry như lỗi mạng.
- Dùng **exponential backoff có jitter**, giới hạn số lần và thời gian tối đa.
- Đưa quá tải vào chính sách **circuit breaker, rate limiting, bounded concurrency**.
- Giữ nguyên command ID; nếu tạo ID mới mỗi lần, mất đi khả năng chống tác dụng lặp.
- Sau khi hết ngưỡng, chuyển sang pending/manual review hoặc DLQ theo chính sách.

### 11.2. Bù trừ phải kiểm tra trạng thái hiện tại

Trước khi bù trừ, hỏi:

1. Bước gốc đã thành công chắc chắn chưa hay còn **unknown**?
2. Tác dụng đã được bù trước đó chưa?
3. Có nghiệp vụ mới sử dụng kết quả của bước gốc chưa (đã giao hàng, đã capture)?
4. Hành động bù có điều kiện và idempotency key riêng không?
5. Nếu bù cũng lỗi, ai chịu trách nhiệm retry/đối soát và khi nào chuyển manual?

**Không tự động xóa dữ liệu audit** để “rollback” một saga. Hãy ghi trạng thái/corrective event và giữ dấu vết có kiểm soát.

## 12. Cạnh tranh và thứ tự: nhiều command tới cùng một aggregate

### 12.1. Ví dụ: thanh toán và hủy đơn đến gần nhau

~~~mermaid
sequenceDiagram
    participant P as Pay handler
    participant O as Order source
    participant C as Cancel handler
    P->>O: Update WHERE status=PENDING AND version=7
    C->>O: Update WHERE status=PENDING AND version=7
    O-->>P: APPLIED -> version=8
    O-->>C: CONFLICT (matchedCount=0)
    Note over C,O: Reload và xử lý theo luật sau thanh toán
~~~

Khi mọi writer dùng **CAS/version và transition guard**, chỉ một lệnh trên cùng phiên bản thắng. Writer còn lại phải reload và quyết định lại theo nghiệp vụ. Một lock ứng dụng hoặc Redis key không thay cho ràng buộc nguồn khi có failover, clock skew hoặc lock hết hạn.

### 12.2. Orchestrator xử lý event đến lặp và đảo thứ tự

Ví dụ `InventoryReserved` tới sau `OrderCancelled`:

- Không được tự chuyển `CANCELLED → PAYMENT_PENDING`.
- Kiểm tra `sagaId`, `commandId`, nguồn phát, expected step và phiên bản.
- Nếu reservation thực sự đã được tạo nhưng saga hủy, cần **release reservation** như bước bù phù hợp, thay vì bỏ event rồi để hàng bị giữ.
- Khi hai saga cùng cạnh tranh lượng tồn, Inventory Service phải giữ invariant ở **kho có thẩm quyền của tồn kho**, không dựa vào thứ tự event ở Order Service.

### 12.3. Bounded concurrency

Broker có thể đưa về hàng nghìn event trong lúc Cassandra chậm. Relay và consumer cần:

- Giới hạn **in-flight**, connection pool và batch size.
- Backpressure hoặc durable backlog thay vì buffer RAM không giới hạn.
- Partition theo `aggregateId` nếu cần bảo vệ thứ tự theo aggregate.
- Đo lag, oldest pending age, redelivery và queue growth.

Một `Flux.flatMap(..., concurrency=16)` chỉ giới hạn **các inner publisher của pipeline**, không bảo đảm nguồn/broker hoặc database có cùng giới hạn. Với event-driven system, ACK/offset phải tiến triển **sau khi side effect được xác nhận** theo hợp đồng.

## 13. Khi nào dùng transaction, outbox, saga hay two-phase commit?

~~~mermaid
flowchart TD
    A["Một thay đổi nghiệp vụ"] --> B{"Mọi bất biến nằm trong một nguồn có transaction phù hợp?"}
    B -- "Có" --> C["Local transaction hoặc atomic conditional write"]
    B -- "Không" --> D{"Các đích còn lại chỉ là cache / read projection?"}
    D -- "Có" --> E["Source transaction + outbox + idempotent consumers"]
    D -- "Không" --> F{"Nhiều service có quyền quyết định độc lập?"}
    F -- "Có" --> G["Saga: orchestration hoặc choreography"]
    F -- "Không" --> H["Xem lại ownership và kiến trúc"]
    G --> I["Local transactions + outboxes + compensation"]
    E --> J["SLO lag, replay, reconciliation"]
    C --> K["Test concurrency, failure, durability"]
    H --> K
    I --> K
    J --> K
~~~

**Two-phase commit (2PC)** là cơ chế giao dịch phân tán có coordinator và các participant hỗ trợ protocol phù hợp. Về lý thuyết có thể đạt commit phối hợp, nhưng làm tăng độ phức tạp, blocking/availability tradeoffs và yêu cầu hạ tầng cùng hỗ trợ. **Không giả định MongoDB + Redis + Cassandra + Neo4j + payment provider có một 2PC chung được triển khai chỉ vì tất cả đều có driver Java.**

Trong nhiều hệ microservices và polyglot persistence:

- Dùng **local transaction** khi dữ liệu có thể thuộc cùng nguồn.
- Dùng **outbox** khi cần phát thông tin đáng tin cậy về thay đổi đã commit.
- Dùng **saga** khi các dịch vụ có trạng thái và quyết định cục bộ độc lập.
- Dùng **reconciliation** khi có sự cố kéo dài, unknown outcome hoặc trường hợp không thể đảm bảo việc xử lý hoàn chỉnh chỉ bằng retry.

Saga thường **sử dụng outbox bên trong từng participant**, chứ không phải lựa chọn thay thế độc lập hoàn toàn. Outbox giải quyết “sự kiện/lệnh có thể mất giữa DB và broker”; saga giải quyết “quy trình gồm nhiều quyết định cục bộ phải tiến hoặc bù thế nào”.

## 14. Nhất quán dữ liệu và trải nghiệm người dùng

### 14.1. Đừng gọi eventual consistency là transaction

Người dùng có thể trả tiền thành công, nhưng màn hình đọc Redis còn thấy `PENDING` trong thời gian ngắn. API phải công bố trạng thái:

- Response của command trả **trạng thái/version vừa được nguồn commit** theo write concern phù hợp.
- Read model lưu **sourceVersion** và có thể hỗ trợ `minVersion`.
- GET yêu cầu `minVersion=8` chỉ trả projection nếu đã tới 8; nếu chưa, có thể đợi có giới hạn hoặc fallback về nguồn.
- Với sự kiện dài, có thể dùng trạng thái `PROCESSING`, `CONFIRMED`, `COMPENSATING`, `FAILED_MANUAL_REVIEW` thay cho một boolean “thành công/thất bại”.

**Sự thành công của `OrderPaid` không đồng nghĩa `ShipmentCreated`.** Nếu toàn workflow chưa xong, cần phân biệt kết quả **đã chấp nhận yêu cầu**, **đã thực hiện bước cục bộ** và **đã hoàn tất saga**.

### 14.2. Khi đích không được phép trễ

Một số quyết định không thể dựa trên bản sao eventual:

- Giảm tồn kho bán được hoặc xác nhận giữ chỗ.
- Thu hồi quyền truy cập nhạy cảm.
- Xác nhận giao dịch tài chính hoặc giới hạn rủi ro.
- Chuyển trạng thái không được phép lặp.

Với các trường hợp này, đưa invariant về **nguồn có thẩm quyền với primitive/transaction đủ mạnh**; projection chỉ hiển thị/tra cứu. Nếu nhiều nguồn cùng sở hữu các điều kiện, saga phải xác định rõ trạng thái trung gian và hành vi bù, chứ không dùng bản sao trễ để ra quyết định cuối.

## 15. Bảo mật, version schema và vòng đời dữ liệu

Outbox và event có thể lưu dữ liệu nhạy cảm **lâu hơn** dự định nếu chỉ chăm chú vào retry. Cần:

1. **Giảm payload:** gửi ID và những trường thực sự cần, không copy toàn bộ hồ sơ.
2. **Phân quyền:** giới hạn quyền đọc collection outbox, broker topic, DLQ và dashboard vận hành.
3. **Bảo vệ đường truyền và dữ liệu lưu:** TLS, encryption-at-rest khi yêu cầu, secret management.
4. **Schema evolution:** `eventSchemaVersion`, quy tắc tương thích giữa producer/consumer và cách nâng cấp.
5. **Retention và deletion:** thời gian giữ outbox, lịch sử, DLQ, event archive; chính sách xóa dữ liệu cá nhân áp dụng cho bản sao.
6. **Replaying an toàn:** replay phải tôn trọng idempotency và phân biệt event domain với command có side effect.
7. **Audit:** giữ correlation ID, saga ID, trạng thái và kết quả bù mà không ghi password/token hay payload nhạy cảm vào log.

**Xóa outbox PUBLISHED** không nhất thiết xóa mọi bản sao event trong broker, Cassandra timeline hoặc Neo4j. Phải thiết kế vòng đời dữ liệu xuyên các đích và có khả năng đối soát việc xóa/ẩn khi nghiệp vụ hoặc pháp lý yêu cầu.

## 16. Quan sát và vận hành

### 16.1. Bộ chỉ số cho outbox

| Metric | Ý nghĩa |
|---|---|
| `outbox_pending_count` | Số event chưa publish theo chính sách |
| `outbox_oldest_pending_age` | Event chờ lâu nhất; phát hiện relay bị kẹt |
| `outbox_publish_latency_p95/p99` | Thời gian từ commit nguồn tới broker ACK |
| `outbox_publish_retry_total` | Lỗi broker, timeout, retry storm |
| `outbox_lease_expired_total` | Relay crash/hết lease hoặc quá chậm |
| `outbox_quarantine_count` | Event cần xử lý khác retry thông thường |

### 16.2. Bộ chỉ số cho consumer và saga

| Metric | Ý nghĩa |
|---|---|
| `projection_lag_p95/p99` | Độ trễ từ event nguồn tới bản sao |
| `consumer_duplicate_detected_total` | Tín hiệu redelivery hoặc duplicate |
| `consumer_backlog_oldest_age` | Consumer đang theo kịp hay tụt hậu |
| `saga_active_count` | Số workflow chưa kết thúc |
| `saga_stuck_age` | Workflow không tiến trong ngưỡng thiết kế |
| `saga_compensation_total` | Bước bù đang diễn ra/thất bại |
| `saga_manual_review_count` | Các trường hợp không tự phục hồi được |
| `unknown_outcome_total` | Timeout sau khi gửi command nhưng chưa biết kết quả |

Tập metric nên có nhãn giá trị hữu hạn: `service`, `eventType`, `operation`, `outcome`, `step`. **Không gắn `orderId`, `eventId` hoặc `sagaId` vào label metrics** vì cardinality lớn; dùng chúng trong trace/log có kiểm soát truy cập và retention.

### 16.3. SLO và hành động khi vi phạm

Một SLO ví dụ: “99% event cập nhật Redis summary trong vòng 3 giây sau khi Order transaction commit”. Khi vi phạm:

- Xác định điểm nghẽn: nguồn ghi outbox, relay claim, broker ACK, consumer, connection pool hay Redis.
- Nếu lag tăng, có thể giảm tốc độ nhận event hoặc mở rộng consumer có kiểm soát, **không cứ tăng retry vô hạn**.
- Nếu nguồn cung cấp `minVersion` read, API có thể fallback cho request cần dữ liệu mới.
- Nếu event bị poison, đưa vào quarantine/DLQ và có quy trình sửa/replay đúng chuẩn.
- Khi phát hiện lệch dữ liệu, chạy reconciliation từ nguồn có thẩm quyền để phục hồi read models.

## 17. Kiểm thử lỗi có chủ đích

Một test “happy path đặt đơn thành công” chưa chứng minh outbox/saga an toàn. Cần kiểm tra trạng thái cuối, event ID, số lần side effect và khả năng phục hồi sau restart.

| Điểm gây lỗi | Bảo đảm mong đợi |
|---|---|
| Throw trước commit order + outbox | Cả hai cùng rollback |
| Process chết ngay sau commit MongoDB | Outbox còn để relay publish sau restart |
| Broker nhận event nhưng ACK relay bị mất | Relay có thể gửi lại; consumer không áp dụng side effect trùng |
| Consumer commit projection rồi chết trước ACK | Redelivery không làm lùi version/tăng counter lần hai |
| Relay lease hết hạn khi đang publish | Worker mới có thể gửi trùng; không vi phạm business effect |
| Event v3 tới trước v2 | Latest state không bị hạ về v2; timeline xử lý gap theo hợp đồng |
| Payment timeout sau khi provider authorize | Orchestrator tra cứu theo idempotency key; không authorize mới vô điều kiện |
| Reserve inventory thành công rồi payment từ chối | Release đúng reservation ID, cập nhật saga state |
| Release reservation timeout | Bù trừ còn pending, có retry/đối soát, không xóa dấu vết |
| Hai orchestrator cùng xử lý một saga | CAS/transition guard ngăn phát hai command mới khác ID |
| Consumer bị ngừng nhiều giờ | Backlog được quản lý bền, có replay/reconciliation |
| MongoDB/Redis/Cassandra/Neo4j chuyển node | Timeout/failover không làm nhầm UNKNOWN thành NOT_APPLIED |

**Cách thử:** với môi trường kiểm thử cô lập, kiểm soát lỗi bằng fault injection/network delay, dừng container/worker tại các điểm cụ thể, thay đổi thứ tự event và tạo concurrency trên cùng order. Đo cả **tính đúng theo lịch sử thao tác** lẫn p95/p99, backlog và thời gian hội tụ; không chỉ nhìn giá trị cuối của một request.

## 18. Bài tập: xây quy trình đặt đơn đa hệ

**Bối cảnh:** một website Java có Order Service dùng MongoDB, Inventory Service giữ tồn kho, Payment Service xử lý ủy quyền, Redis cache tóm tắt, Cassandra timeline và Neo4j phục vụ gợi ý. Người dùng có thể bấm thanh toán hai lần; broker và network có thể mất ACK; các consumer có thể xử lý sự kiện lặp hoặc chậm.

**Yêu cầu thực hành:**

1. Vẽ luồng `PayOrder` từ HTTP đến MongoDB transaction **đơn + outbox**, relay, broker và ba projection.
2. Thiết kế JSON event có `eventId`, `commandId`, `aggregateId`, `aggregateVersion`, `eventSchemaVersion` và payload tối thiểu.
3. Viết hàm Java cập nhật `status=PENDING→PAID` bằng CAS và thêm outbox trong cùng transaction MongoDB. Giải thích khi `matchedCount=0`.
4. Mô tả hai tình huống: process chết **trước** commit và **sau** commit nhưng trước publish. Event xuất hiện ở đâu?
5. Thiết kế cơ chế claim lease và publish ACK cho hai relay đang chạy cùng lúc.
6. Viết logic Redis chỉ chấp nhận update `sourceVersion` mới hơn; nêu cách làm nếu cache key bị eviction.
7. Phân biệt consumer Cassandra **timeline** với Redis **latest state** khi sự kiện đến v3 trước v2.
8. Vẽ saga có `ReserveInventory → AuthorizePayment → ConfirmOrder`, kèm hai nhánh bù cho hết hàng và từ chối thanh toán.
9. Thử trường hợp `AuthorizePayment` đã thành công nhưng timeout; chọn query trạng thái, retry cùng idempotency key hay refund.
10. Thiết kế bộ metric/alert để phát hiện outbox backlog, projection lag và saga stuck.

### Hướng giải gợi ý

- **Order + outbox** là một local MongoDB transaction. Bản ghi outbox tồn tại nếu transaction commit, kể cả Java process chết ngay sau đó. Relay có thể publish lại sau restart.
- **Broker ACK mất:** không có cách an toàn nào vừa luôn tránh resend vừa luôn bảo đảm đã gửi trong mô hình này; consumer phải idempotent.
- **Redis:** dùng CAS/script cập nhật `sourceVersion` và `status` trong một key. Khi key mất, nạp lại nguồn hoặc replay có kiểm soát; cache không là nơi quyết định đơn đã thanh toán.
- **Cassandra:** timeline phải giữ những event hợp lệ; dedup theo event ID và có cách phát hiện thiếu event; không dùng quy tắc “chỉ nhận version lớn nhất” rồi bỏ lịch sử.
- **Neo4j:** ghi processed-event marker cùng graph effect trong transaction và dùng constraint ID; có cơ chế retry nếu contention.
- **Saga:** mỗi service giữ dữ liệu có thẩm quyền của mình; orchestrator lưu state và dùng outbox để gửi command. Bù `ReleaseInventory` theo reservation ID và `VoidAuthorization`/refund tùy trạng thái payment.
- **Timeout payment:** không đồng nghĩa chưa ủy quyền. Tra cứu theo idempotency key/reference và đối soát trước khi tạo bước mới.

**Thử mở rộng:** giả sử nghiệp vụ đã tạo vận đơn và hàng đã giao trước khi phát hiện lỗi thanh toán. Lúc này `CancelShipment` có thể không còn hợp lệ. Hãy thiết kế **forward recovery** (thu hồi công nợ, quy trình trả hàng, can thiệp thủ công) và trạng thái saga/audit phù hợp.

## 19. Checklist ra quyết định trước production

1. **Nguồn có thẩm quyền:** mỗi bất biến nghiệp vụ thuộc service/database nào? Có đang ghi trực tiếp vào DB của service khác không?
2. **Phạm vi transaction:** những lệnh nào commit cùng nhau; có session/transaction manager đúng không?
3. **Outbox:** ghi nguồn và event trong một transaction; event ID/command ID có ổn định và duy nhất trong phạm vi quy định không?
4. **Relay:** có claim nguyên tử, lease, ACK, bounded retry, replay, log/quarantine và retention không?
5. **Order:** cần thứ tự theo aggregate hay total order? Partition key/version có được duy trì không?
6. **Consumer:** marker/dedup và side effect có cùng phạm vi nguyên tử khi có thể không? Có chịu được redelivery không?
7. **Saga:** có state machine bền, transition guard, deadline, correlation ID, idempotent commands và bù trừ không?
8. **Unknown outcome:** khi timeout sau gửi/commit, có thể tra cứu hoặc đối soát mà không nhân đôi tác dụng không?
9. **Read consistency:** projection được phép trễ bao lâu; có version/minVersion và fallback khi cần không?
10. **Operations:** theo dõi outbox age, projection lag, saga stuck, DLQ, timeout, manual review và lỗi recovery?
11. **Security/data lifecycle:** event chỉ chứa dữ liệu cần thiết; có chính sách TLS, quyền, retention, xóa và schema version?
12. **Testing:** đã thử crash giữa các bước, ACK mất, xử lý lặp, đảo thứ tự và failover dưới concurrency chưa?

## 20. Ghi nhớ

Khi cần cập nhật nhiều nơi, **không có phép màu từ một phương thức Java, một annotation transaction hay một API reactive** để biến mọi database và dịch vụ ngoài thành một giao dịch chung. Hãy đặt **bất biến** tại nguồn có thẩm quyền với local transaction/conditional update phù hợp.

**Transactional outbox** giúp thay đổi nguồn và ý định phát sự kiện **được lưu cùng nhau**, nhưng delivery vẫn có thể lặp; cần relay có phục hồi, consumer idempotent và quan sát lag. **Saga** điều phối nhiều giao dịch cục bộ, ghi bền tiến độ và dùng **bù trừ hoặc forward recovery** khi có bước không thể hoàn tất. Outbox thường là một thành phần của saga, chứ không phải đối thủ của saga.

Trong hệ thống Java dùng **MongoDB, Redis, Cassandra và Neo4j**, lựa chọn đúng là lựa chọn ghi rõ **phạm vi commit, danh tính command/event, quy tắc thứ tự, timeout không rõ kết quả, ranh giới dữ liệu và cách đối soát**. Nhờ vậy hệ thống có thể tiếp tục đúng sau mất kết nối, retry, crash và failover, thay vì chỉ thành công trong kịch bản thuận lợi.
