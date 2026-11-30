# Phân biệt nhiều thao tác độc lập với một thay đổi nguyên tử

## 1. Một batch 10 phần tử có một phần tử lỗi: dữ liệu đã commit hay chưa?

Giả sử ứng dụng Java nhận 10 sự kiện cập nhật đơn hàng. Để giảm chi phí gửi 10 request tới database, lập trình viên gom chúng vào một lệnh `bulkWrite` hoặc `BATCH`. Phần tử thứ năm lỗi trùng khóa. Một số phần tử trước và sau có thể đã được ghi thành công.

**Không được kết luận “cả batch rollback” chỉ vì API có chữ batch.** Batch thường là cách **nhóm nhiều operations để gửi hoặc xử lý hiệu quả**. Một thay đổi **nguyên tử (atomic change)** là cam kết **tất cả hoặc không có gì trong một phạm vi được chỉ định**, và phạm vi này phụ thuộc cơ chế thực thi cụ thể.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta học cách ứng dụng Java truy cập các mô hình NoSQL: MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời xem xét driver, chỉ mục, consistency, transaction, khả năng mở rộng và xử lý lỗi. Bài thuộc chương **Thao tác hàng loạt**, tập trung trả lời: **“Tôi đang gửi nhiều công việc độc lập, hay đang thực hiện một thay đổi nghiệp vụ phải commit cùng nhau?”**

### Mục tiêu học tập

- Phân biệt batching, pipelining, parallelism, atomicity, isolation, durability và transaction.
- Thiết kế hợp đồng partial success, checkpoint và retry riêng cho từng item.
- So sánh MongoDB `bulkWrite`, single-document atomic update và multi-document transaction.
- So sánh Redis pipeline, `MULTI/EXEC`, `WATCH` và Lua script.
- Hiểu Cassandra `LOGGED`, `UNLOGGED`, `COUNTER BATCH`, LWT và phạm vi isolation.
- So sánh Neo4j `UNWIND` trong một transaction với `CALL { ... } IN TRANSACTIONS`.
- Thiết kế outbox/saga/idempotency khi batch liên quan nhiều stores.
- Xây Java batch worker có giới hạn tài nguyên, observability, kiểm thử và phục hồi sau lỗi.

## 2. Những khái niệm không thể đánh đồng

| Khái niệm | Câu hỏi mà nó trả lời | Không tự bảo đảm |
|---|---|---|
| **Batching** | Có gom nhiều operations vào ít lời gọi hơn không? | Commit/rollback toàn bộ |
| **Pipelining** | Có thể gửi nhiều commands mà chưa chờ reply từng lệnh không? | Transaction, isolation |
| **Parallelism** | Có chạy nhiều thao tác đồng thời không? | Đúng thứ tự, exactly-once |
| **Atomicity** | Trong scope quy định, tất cả hiệu ứng hoặc không có hiệu ứng? | Không ai nhìn thấy trạng thái trung gian nếu không có isolation |
| **Isolation** | Những thao tác khác có quan sát hoặc chen giữa không? | Durability sau failover |
| **Durability** | Kết quả được xác nhận được giữ theo mức bảo đảm nào? | Tính đúng đồng thời giữa các database |
| **Idempotency** | Thực hiện lại cùng command có làm sai business effect không? | Chỉ có một network attempt |
| **Ordering** | Event v7/v8 được áp dụng theo thứ tự nào? | Không có duplicates |
| **Transaction** | Đâu là phạm vi commit/rollback của một datastore? | ACID xuyên nhiều stores |

**Đơn vị tối ưu mạng** và **đơn vị tính đúng nghiệp vụ** có thể khác hẳn. Ví dụ import 2.000 sản phẩm có thể chấp nhận 1.997 records thành công và 3 records lỗi. Ngược lại, cập nhật một Order và outbox event của chính Order cần commit cùng nhau dù chỉ có hai thao tác.

### 2.1. Bốn câu hỏi trước khi đặt tên một thao tác là batch

1. Nhóm lệnh xảy ra **ở client, network, server hay trong transaction**?
2. Đơn vị atomic nhỏ nhất là **field, document, Redis key, Cassandra partition, Neo4j transaction hay toàn job**?
3. Nếu item thứ k lỗi, những item trước/sau có thể **tiếp tục hoặc đã commit**?
4. Nếu caller timeout sau khi gửi lệnh, có **bằng chứng commit hoặc rollback** không?

Nếu không trả lời được, chưa nên dùng một boolean `batchSuccess` để mô tả trạng thái.

## 3. Chọn cách thực thi từ business invariant

~~~mermaid
flowchart TD
    A["Có nhiều thay đổi cần ghi"] --> B{"Mỗi item có thể thành công/thất bại độc lập?"}
    B -- "Có" --> C["Bulk, pipeline hoặc bounded parallel"]
    C --> D["Per-item result, checkpoint, replay"]
    B -- "Không" --> E{"Cùng atomic scope DB hỗ trợ?"}
    E -- "Có" --> F["Single atomic operation hoặc DB transaction"]
    E -- "Không" --> G["Redesign invariant / saga / outbox"]
    F --> H["Commit/rollback và xử lý unknown outcome"]
    G --> I["Workflow state, compensation và reconciliation"]
~~~

### 3.1. Ba ví dụ phân loại

**A. Import catalog:** mỗi product có stable ID riêng, lỗi một record không buộc xóa các product khác. Chọn batch độc lập, giữ failure ledger và chỉ retry những record cần thiết.

**B. Reserve stock:** muốn invariant `available >= 0` và `reserved` tăng đúng theo số đã giảm. Đặt condition và hai field updates **trong một atomic write trên cùng aggregate**, không dùng hai requests rời rồi hy vọng không ai chen vào.

**C. Order + các projections:** MongoDB là source owner, Redis cache status, Cassandra lưu timeline, Neo4j graph. Không có Java batch API làm bốn database cùng commit. Dùng transaction nguồn + outbox; các projections xử lý lại an toàn qua eventId/sourceVersion.

### 3.2. Bảng đơn vị atomic phổ biến

| Kho / thao tác | Scope chính | Điều cần chú ý |
|---|---|---|
| MongoDB `updateOne` trên một document | Atomic update document | CAS condition phải nằm trong cùng lệnh |
| MongoDB `bulkWrite` nhiều documents | Từng write atomic theo scope riêng | Batch không là transaction |
| MongoDB multi-document transaction | Các writes nằm trong transaction đã commit | Cần deployment hỗ trợ; timeout vẫn unknown outcome |
| Redis một command | Một command trên Redis execution path | Atomic command không chống business replay |
| Redis pipeline | Những commands độc lập được gộp vận chuyển | Không rollback toàn pipeline |
| Redis `MULTI/EXEC` | Commands thực thi nối tiếp không bị clients khác xen vào | Runtime error không tự rollback |
| Redis Lua/function | Script chạy nguyên tử xét về interleaving | Script lỗi sau ghi không tự undo writes đã làm |
| Cassandra một partition mutation/LWT | Theo guarantees của partition và operation | Không suy ra ACID xuyên partitions |
| Cassandra `LOGGED BATCH` | Batchlog giúp mutations eventual complete hoặc không | Không isolation như SQL transaction xuyên partitions |
| Neo4j một transaction | Các graph writes trong một commit | Retried callback cần idempotent external effects |
| Neo4j `CALL ... IN TRANSACTIONS` | Một transaction cho từng chunk | Chunk trước có thể đã commit |

## 4. Partial success phải được biểu đạt thành dữ liệu

Giả sử cùng một job có kết quả:

~~~text
Op 1, product A: APPLIED
Op 2, product B: APPLIED
Op 3, product C: DUPLICATE_KEY
Op 4, product D: APPLIED
Op 5, product E: UNKNOWN_OUTCOME (mất ACK)
~~~

Không được ghi `job.status=FAILED` rồi chạy lại mọi operations như thể chưa ai commit. Cần phân biệt:

| Trạng thái mỗi operation | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `APPLIED` | Có bằng chứng effect đã được áp dụng | Checkpoint/ACK |
| `ALREADY_APPLIED` | Replay được xác nhận cùng business operation | Checkpoint/ACK |
| `CONDITION_NOT_MET` | Guard không thỏa | Phân loại missing/stale/conflict |
| `RETRYABLE_FAILURE` | Lỗi tạm thời đã biết | Backoff theo deadline |
| `PERMANENT_FAILURE` | Validation/schema/permission lỗi | DLQ/quarantine, cần sửa |
| `UNKNOWN_OUTCOME` | Có thể đã commit nhưng caller mất phản hồi | Đối soát theo ID/version trước retry |
| `NOT_ATTEMPTED` | Operation chưa bắt đầu do ordered stop/cancel | Chạy sau nếu còn hợp lệ |

**Timeout không chứng minh rollback.** Ngay cả transaction có bảo đảm all-or-nothing có thể commit thành công rồi bị mất ACK. Điều cần biết là **effect đã xảy ra hay chưa**, không chỉ SDK có ném exception không.

### 4.1. Không chỉ dùng insertedCount

Một bulk result có thể báo số inserted/matched/modified, nhưng một update matched 1 mà modified 0 có thể đúng vì giá trị không thay đổi; một error result có thể chứa cả successes; write concern error và network failure cần xử lý riêng. Kết quả aggregate không thay cho stable `operationId` và version của từng item.

### 4.2. Một batch lớn không phải một aggregate lớn

Không nhóm 50.000 products vào một transaction chỉ vì Java nhận cùng một file CSV. File CSV là **đơn vị giao nhận**, còn product ID có thể là **đơn vị phục hồi**. Thiết kế thành các bounded chunks với checkpoint và kiểm soát tải.

## 5. MongoDB bulkWrite: ordered hay unordered đều không là transaction

MongoDB Java Sync Driver hỗ trợ `MongoCollection.bulkWrite(List<WriteModel<T>>, BulkWriteOptions)` để thực hiện các mô hình `InsertOneModel`, `UpdateOneModel`, `ReplaceOneModel` và `DeleteOneModel`.

### 5.1. Thứ tự và lỗi

| Cấu hình | Khi thao tác gặp lỗi | Điều không được suy ra |
|---|---|---|
| `ordered(true)`, mặc định | Thực hiện theo thứ tự, dừng khi gặp lỗi | Những writes trước lỗi không rollback |
| `ordered(false)` | Có thể tiếp tục các writes khác, không đảm bảo thứ tự thực thi | Không all-or-nothing, không dùng cho dependency giữa operations |

### 5.2. Ví dụ Java import nhiều sản phẩm độc lập

~~~java
import java.util.ArrayList;
import java.util.List;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

final class MongoCatalogImporter {
    private final MongoCollection<Document> collection;

    MongoCatalogImporter(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    BulkWriteResult insertIndependently(List<Document> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Empty batch");
        }
        List<WriteModel<Document>> operations = new ArrayList<>();
        for (Document document : items) {
            operations.add(new InsertOneModel<>(document));
        }
        return collection.bulkWrite(
            operations, new BulkWriteOptions().ordered(false));
    }
}
~~~

Mỗi document cần stable `_id` (ví dụ `tenantId + productId`) và validation. `ordered(false)` tốt cho các records **độc lập**; nếu operation thứ hai cần kết quả operation thứ nhất, không nên áp dụng mà thiếu guard/checkpoint.

### 5.3. Đọc partial errors đúng cách

~~~java
try {
    var result = importer.insertIndependently(documents);
    log.info("Confirmed inserted={}", result.getInsertedCount());
} catch (com.mongodb.MongoBulkWriteException failure) {
    log.warn("Confirmed inserted={}",
        failure.getWriteResult().getInsertedCount());
    for (var error : failure.getWriteErrors()) {
        int inputIndex = error.getIndex();
        log.warn("Item at index={} failed, code={}",
            inputIndex, error.getCode());
        // Map inputIndex -> stable operationId của input tương ứng.
    }
    // Xử lý cả write concern errors / outcomes chưa chắc chắn.
}
~~~

`importer`, `documents` và `log` là đối tượng đã có ở tầng gọi. Không suy `total - errors` là số đã commit chắc chắn trong mọi trường hợp lỗi. Với `ordered(false)`, thứ tự input không phải thứ tự DB thực thi. Duplicate `_id` có thể là **retry đã áp dụng** hoặc **một payload khác cùng identity**; cần đọc lại/checksum trước khi coi đã xử lý.

## 6. MongoDB: một document update atomic không cần bulk

MongoDB bảo đảm **single-document write atomicity**. Ví dụ giảm `available` và tăng `reserved` trong **cùng document** với condition:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class StockRepository {
    private final MongoCollection<Document> stock;

    StockRepository(MongoCollection<Document> stock) {
        this.stock = stock;
    }

    boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Bad quantity");
        }
        var guard = Filters.and(
            Filters.eq("_id", sku),
            Filters.gte("available", quantity));
        var change = Updates.combine(
            Updates.inc("available", -quantity),
            Updates.inc("reserved", quantity));
        return stock.updateOne(guard, change).getModifiedCount() == 1;
    }
}
~~~

Điều kiện và hai field updates được đánh giá/áp dụng trong **một write**. Nếu hai writers cùng reserve, guard giúp không oversell với giả định schema `available` được quản lý đúng. Nhưng **retry cùng yêu cầu** vẫn có thể reserve thêm lần nữa nếu stock còn; để bảo đảm mỗi `orderId` reserve một lần, cần **receipt/idempotency key**, có thể đặt vào cùng aggregate/transaction.

**Phản ví dụ:** Java `find` available=5 → tính ở client → `update` không điều kiện. Hai threads có thể đều đọc 5 và ghi đè/làm âm stock. `bulkWrite` không sửa được race của read-then-write.

## 7. MongoDB multi-document transaction: một phạm vi commit khác

Nếu business invariant yêu cầu cập nhật **hai documents/collections cùng nhau**, MongoDB hỗ trợ multi-document transactions khi deployment phù hợp. Ví dụ cập nhật Order và tạo outbox event trong cùng source database:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class MongoOrderWithOutbox {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    MongoOrderWithOutbox(
        MongoClient client,
        MongoCollection<Document> orders,
        MongoCollection<Document> outbox
    ) {
        this.client = client;
        this.orders = orders;
        this.outbox = outbox;
    }

    void markPaid(String orderId, String eventId, long fromVersion) {
        try (var session = client.startSession()) {
            session.withTransaction(() -> {
                var result = orders.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", orderId),
                        Filters.eq("version", fromVersion),
                        Filters.eq("status", "PENDING")),
                    Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.set("version", fromVersion + 1)
                    ));

                if (result.getModifiedCount() != 1) {
                    throw new IllegalStateException(
                        "Version/status condition not met");
                }

                outbox.insertOne(session, new Document("_id", eventId)
                    .append("orderId", orderId)
                    .append("sourceVersion", fromVersion + 1)
                    .append("eventType", "OrderPaid"));
                return null;
            });
        }
    }
}
~~~

**Trong transaction được commit**, Order và outbox được áp dụng cùng nhau; khi transaction abort, cả hai không được commit. Đây **không phải** một transaction chứa Redis, Cassandra hoặc Neo4j. Chỉ thêm event ngoài session/transaction sẽ phá invariant.

### 7.1. Ranh giới retry của transaction callback

`withTransaction` là callback API; driver có thể thực hiện lại callback/commit theo chính sách transient errors. Vì vậy:

- `eventId` được tạo **trước callback**, không sinh UUID mới mỗi attempt.
- Không gọi payment provider, gửi email, ghi Redis counter hoặc Kafka trong callback rồi giả định có rollback xuyên kho.
- Filter update dựa trên version/status có thẩm quyền.
- Xem xét trường hợp **commit đã thành công nhưng ACK mất**: retry với cùng eventId/condition có thể nhận business conflict, cần đối soát nguồn trước khi coi là lỗi.
- Transaction có chi phí lock, snapshot, memory và retry; **không biến mọi bulk import thành một transaction khổng lồ**.

### 7.2. Atomicity khác read isolation và write concern

MongoDB transaction sử dụng read/write concern và các ràng buộc isolation/durability theo cấu hình. `w:majority` cho một write không tự làm **nhiều writes riêng** atomic; transaction không khiến network timeout trở thành “chắc chắn abort”; snapshot/read concern lựa chọn ảnh hưởng điều những readers thấy. Hãy kiểm tra deployment, mức read/write concern và failure behavior trước khi công bố hợp đồng ACID với caller.

### 7.3. Một updateMany cũng không atomic cho cả nhiều documents

MongoDB `updateMany` có thể khớp nhiều documents trong **một lời gọi**; mỗi thay đổi document là atomic, nhưng **tổng thể thao tác không tự all-or-nothing**. Đây là ví dụ điển hình của nhầm lẫn **một call** với **một transaction**.

## 8. Redis pipeline: một đợt truyền nhiều commands, không phải một giao dịch

Redis pipelining cho phép client gửi nhiều commands **mà không cần chờ từng response**. Nó giảm round trips và socket overhead, nhưng **các commands vẫn có reply/hiệu ứng riêng**.

~~~mermaid
sequenceDiagram
    participant J as Java / Jedis
    participant R as Redis
    J->>R: SET cache:A valueA
    J->>R: SET cache:B valueB
    J->>R: SET cache:C valueC
    Note over J,R: Client không đợi RTT giữa commands
    R-->>J: Reply A
    R-->>J: Reply B
    R-->>J: Reply C
~~~

### 8.1. Java Jedis pipeline

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

final class RedisCacheBatch {
    private final JedisPool pool;

    RedisCacheBatch(JedisPool pool) {
        this.pool = pool;
    }

    void putIndependentCacheEntries() {
        try (Jedis jedis = pool.getResource()) {
            Pipeline pipeline = jedis.pipelined();
            Response<String> a = pipeline.set(
                "cache:order:O-1", "PAID");
            Response<String> b = pipeline.set(
                "cache:order:O-2", "SHIPPED");

            pipeline.sync();
            String resultA = a.get();
            String resultB = b.get();
            // Kiểm tra cả hai replies theo cache contract.
        }
    }
}
~~~

Đây là ví dụ cơ bản cho **các cache keys độc lập**. Nếu connection đứt khi đã gửi một số commands, một phần có thể đã chạy. Không dùng pipeline để chuyển hai balances giữa hai tài khoản và hy vọng all-or-nothing.

### 8.2. Hạn chế batch size

Redis giữ replies đang chờ trả; pipeline cực lớn có thể tăng bộ nhớ, network buffers và độ trễ của các clients khác. Chia thành chunks hữu hạn, đọc hết replies, đặt request timeout và limit in-flight. Gộp 10.000 commands có thể giảm RTT nhưng không chữa hot key, tổng CPU, memory hoặc network egress.

### 8.3. Redis Cluster

Pipeline nhiều keys trên Redis Cluster có routing theo hash slot/nodes và giới hạn client; một pipeline đa slot không biến chúng thành transaction chung. Đối với multi-key command/script/transaction đòi chung slot, **bảo đảm cùng hash slot** trước, không suy rằng cùng prefix là đủ.

## 9. Redis MULTI/EXEC: không xen ngang nhưng không rollback runtime errors

`MULTI` bắt đầu transaction Redis và xếp các commands vào queue; `EXEC` chạy những commands đã được queue theo thứ tự mà không có client khác chen vào giữa chúng. Có thể dùng `DISCARD` bỏ queue **trước EXEC**.

~~~redis
MULTI
INCR counters:orders
SET dashboard:lastOrder O-1024
EXEC
~~~

### 9.1. Vì sao không giống MongoDB ACID transaction?

Redis không rollback các commands đã chạy nếu **một command có lỗi lúc thực thi trong EXEC**. Ví dụ:

~~~redis
MULTI
SET sample:key "a string"
INCR sample:key
SET sample:other "still written"
EXEC
~~~

`INCR sample:key` trả lỗi kiểu dữ liệu, nhưng các `SET` khác **vẫn có thể được áp dụng**; transaction này không có SQL-style rollback. Các lỗi **khi queue commands** khác với lỗi **khi EXEC thực thi**; Redis có cơ chế từ chối EXEC cho một số lỗi queue.

**Cách diễn giải đúng:** Redis `MULTI/EXEC` cung cấp thực thi tuần tự **không bị xen giữa**, chứ không cho phép ứng dụng khẳng định “mọi command runtime error sẽ undo các command còn lại”.

### 9.2. WATCH cho optimistic concurrency

`WATCH` theo dõi key trước transaction; nếu key bị client khác thay đổi trước `EXEC`, transaction có thể bị abort và caller cần đọc lại/tiếp tục theo policy.

~~~redis
WATCH balance:{T-01}:A balance:{T-01}:B
GET balance:{T-01}:A
GET balance:{T-01}:B
MULTI
DECRBY balance:{T-01}:A 100
INCRBY balance:{T-01}:B 100
EXEC
~~~

Đây là **phác thảo giao thức**, chưa có điều kiện kiểm tra đủ tiền ở Java; trong code thực, trước `MULTI` phải kiểm tra input và balance, nếu `EXEC` abort do watched key thay đổi thì retry **có giới hạn** và đọc lại. Hai key dùng cùng hash tag `{T-01}` để cùng slot trong Redis Cluster. Không coi WATCH là khóa độc quyền hay là cơ chế phân tán transaction sang MongoDB.

### 9.3. Error/timeout sau EXEC

Nếu connection mất sau khi gửi `EXEC`, Redis có thể đã chạy transaction nhưng client mất replies. Không retry blind một lệnh `INCRBY` hay chuyển tiền; dùng business ID/receipt và reconciliation. Nếu một transaction là write cache từ source, thường dễ phục hồi hơn bằng cách **ghi lại snapshot mới nhất** thay vì đếm side effect.

## 10. Redis Lua: một thay đổi nhiều lệnh không bị xen ngang

Redis script được thực hiện **nguyên tử xét về interleaving với lệnh từ clients khác**. Có thể dùng script để kiểm tra receipt rồi tăng counter trong một lần server-side execution.

~~~lua
-- KEYS[1]: processed:{T-01}:evt-42
-- KEYS[2]: views:{T-01}:BOOK-01
-- ARGV[1]: canonical checksum của event
local old = redis.call('GET', KEYS[1])
if old then
    if old == ARGV[1] then return 0 end
    return redis.error_reply('EVENT_ID_CONFLICT')
end

-- Kiểm tra trạng thái trước khi tạo receipt.
local current = redis.call('GET', KEYS[2])
if current and not string.match(current, '^%-?%d+$') then
    return redis.error_reply('COUNTER_NOT_INTEGER')
end

redis.call('SET', KEYS[1], ARGV[1])
redis.call('INCR', KEYS[2])
return 1
~~~

Lệnh script trả `1` khi lần đầu áp dụng, `0` khi replay **cùng checksum**, và lỗi khi eventId bị dùng lại với payload khác. `KEYS[1]` và `KEYS[2]` dùng cùng hash tag ở Redis Cluster. Script cần **kiểm tra overflow và mọi precondition có thể gây lỗi trước khi ghi**; đây là skeleton cho nhận diện event và đếm, chưa là sản phẩm tài chính.

### 10.1. Script atomic không đồng nghĩa rollback khi script lỗi

Nếu script chạy `SET` xong rồi lệnh sau ném lỗi runtime, Redis **không undo** `SET`. Vì vậy “Lua atomic” ở đây chủ yếu là **không có client khác xen vào giữa các commands**; không được biến nó thành lời hứa ACID rollback mọi lỗi. Validate toàn bộ điều kiện trước khi bắt đầu mutations, đo thời gian script và tránh loop nặng làm block Redis.

### 10.2. Receipt retention là một quyết định nghiệp vụ

Nếu xóa receipt bằng TTL 10 phút, event từ broker có thể được phát lại sau 1 ngày và counter lại tăng. Chọn retention từ **replay horizon**, source-of-truth và khả năng reconciliation; không tùy tiện dùng TTL ngắn như một idempotency bảo đảm mãi mãi.

## 11. Redis pipeline và transaction có thể kết hợp, nhưng là hai chiều khác nhau

Một client có thể dùng cách gửi commands hiệu quả kết hợp một Redis transaction, tùy SDK. Không vì thấy chữ `pipeline` trong API Java mà mặc định transaction đang bật: từng thư viện có method/flag khác nhau.

| Nhu cầu | Công cụ phù hợp |
|---|---|
| Gửi 200 lệnh SET cache độc lập | Pipeline có bounded replies |
| Cần chuỗi lệnh không bị client khác chen vào | `MULTI/EXEC` hoặc Lua |
| Cần check-and-set theo version/key | `WATCH` + `MULTI/EXEC` hoặc Lua |
| Cần rollback runtime errors | Redis transaction **không** có bảo đảm như vậy; thay đổi thiết kế |
| Cần cập nhật nhiều Redis Cluster slots atomically | Không thể suy một Lua/MULTI chung; redesign key scope hoặc workflow |
| Cần cập nhật Redis và MongoDB cùng commit | Outbox/saga, không có pipeline chung |

## 12. Cassandra BATCH: tên giống transaction nhưng bảo đảm khác SQL

Apache Cassandra hỗ trợ `BEGIN BATCH ... APPLY BATCH` để nhóm các lệnh `INSERT`, `UPDATE` và `DELETE`. BATCH có ba chế độ phổ biến:

| Loại BATCH | Mục tiêu | Khi xảy ra lỗi | Điều không nên suy ra |
|---|---|---|---|
| **LOGGED** (mặc định) | Ghi batchlog để recovery bảo đảm các mutations cuối cùng được áp dụng hoặc không | Recovery có thể hoàn tất những mutations chưa đến đích | Không có SQL-style isolation xuyên partitions |
| **UNLOGGED** | Tránh overhead batchlog, thích hợp nhóm updates trong một partition khi phù hợp | Nếu batch spanning multiple partitions lỗi, có thể chỉ một phần được áp dụng | Không atomic across partitions |
| **COUNTER** | Nhóm cập nhật counter columns | Counter update có tính chất đặc biệt, replay có thể cộng lại | Không idempotent và không thay LWT |

**Cassandra docs nhấn mạnh:** logged batch có bảo đảm atomicity ở mức phục hồi eventual completion, nhưng **các thao tác chỉ được thực hiện isolated bên trong một partition**. BATCH **không là full SQL transaction**. Với many partitions, clients có thể quan sát một số updates trước những updates khác trong lúc replication đang tiến hành.

### 12.1. Ví dụ CQL

~~~sql
BEGIN LOGGED BATCH
  INSERT INTO order_events
    (tenant_id, order_id, event_id, event_type)
    VALUES ('T-01', 'O-42', 'evt-1', 'CREATED');

  INSERT INTO order_events
    (tenant_id, order_id, event_id, event_type)
    VALUES ('T-01', 'O-42', 'evt-2', 'PAID');
APPLY BATCH;
~~~

Ví dụ giả định table `order_events` có primary key phù hợp với truy vấn và định danh mỗi event. Hai rows có thể ở **cùng partition** nếu partition key là `(tenant_id,order_id)`; schema thực tế quyết định chứ không phải CQL text tự chứng minh. BATCH không tạo unique event ID theo cách SQL toàn cục; cần primary key và idempotency contract.

### 12.2. Một partition và nhiều partitions khác nhau

~~~text
Case A:
  INSERT partition=(T-01,O-42), clustering=evt-1
  INSERT partition=(T-01,O-42), clustering=evt-2
  → Cùng partition; phạm vi atomic/isolation thuận lợi hơn.

Case B:
  INSERT partition=(T-01,O-42), clustering=evt-1
  INSERT partition=(T-01,O-43), clustering=evt-3
  → Khác partitions; LOGGED BATCH dùng batchlog,
    nhưng không biến thành SQL snapshot isolation.
~~~

Nếu một business invariant cần transfer giữa hai partitions theo kiểu “mọi reader không bao giờ thấy trạng thái dở dang”, Cassandra batch không phải câu trả lời mặc định. Cân nhắc mô hình lại dữ liệu theo **aggregate/partition**, LWT cho một partition hoặc workflow eventual với compensation.

## 13. Cassandra Java Driver: BatchStatement và chuẩn bị câu lệnh

Ví dụ dùng **DataStax/Apache Cassandra Java Driver 4.x API**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraTimelineBatch {
    private final CqlSession session;
    private final PreparedStatement insertEvent;

    CassandraTimelineBatch(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare("""
            INSERT INTO order_events (
                tenant_id, order_id, event_id, event_type
            ) VALUES (?, ?, ?, ?)
            """);
    }

    void writeTwoEventsForOneOrder() {
        BoundStatement first = insertEvent.bind(
            "T-01", "O-42", "evt-1", "CREATED");
        BoundStatement second = insertEvent.bind(
            "T-01", "O-42", "evt-2", "PAID");

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.LOGGED)
                .addStatement(first)
                .addStatement(second)
                .build();

        session.execute(batch);
    }
}
~~~

Thực tế nên ưu tiên **prepared statements tái sử dụng**, có validation, bounded batch size và query design theo partition key. Hai event rows dùng stable full primary keys; ghi lại cùng values có thể có idempotent effect theo last-write-wins semantics, **nhưng timestamps, TTL, deletions và concurrent writers** có thể làm replay không đơn giản.

### 13.1. Đừng dùng LOGGED BATCH cho mọi bulk import

Gom 1.000 writes tới **1.000 partitions** vào một logged batch có thể:

- Làm coordinator chịu overhead batchlog, serialization và network fan-out.
- Làm tăng latency, timeout hoặc cảnh báo large batch.
- Không đem lại isolation kiểu SQL và không chắc tăng throughput.

Nếu mỗi record độc lập, hãy dùng **bounded asynchronous individual writes** hoặc batches hợp lý trong cùng partition. Cassandra được thiết kế để xử lý write throughput qua partitioning, không phải để mọi write phụ thuộc một coordinator batch khổng lồ.

### 13.2. UNLOGGED BATCH không tự miễn phí

`UNLOGGED` tránh batchlog nhưng vẫn có serialization, coordinator work và resource limit. Với many partitions, một response lỗi/timeout có thể để lại **partial writes**. Khi cần các records độc lập, tracking theo event ID giúp retry từng operation tốt hơn một batch mơ hồ.

### 13.3. Consistency level khác atomic batch

`LOCAL_QUORUM`, `QUORUM` và mức write consistency xác định số replicas cần phản hồi theo cấu hình/topology. Chúng **không tự biến một BATCH nhiều partitions thành một transaction ACID**, không bảo đảm tất cả readers thấy cùng lúc mọi partitions. Cần phân biệt **write acknowledgment**, **isolation** và **số mutations cuối cùng được áp dụng**.

## 14. Cassandra LWT, counter và thứ tự timestamp

### 14.1. LWT là công cụ CAS, không phải batch tăng throughput

Để tránh ghi trùng một event theo identity trong phạm vi thích hợp, Cassandra hỗ trợ **lightweight transaction** qua `IF NOT EXISTS` hoặc `IF <condition>`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

final class CassandraReceiptWriter {
    private final CqlSession session;

    CassandraReceiptWriter(CqlSession session) {
        this.session = session;
    }

    boolean createOnce(String tenantId, String eventId) {
        var result = session.execute(
            session.prepare("""
                INSERT INTO event_receipts
                    (tenant_id, event_id, processed)
                VALUES (?, ?, true) IF NOT EXISTS
                """).bind(tenantId, eventId));
        return result.wasApplied();
    }
}
~~~

Đây là ví dụ đơn giản và có thể tối ưu bằng cách prepare ở constructor. `wasApplied() == false` không phải network failure; có thể là **đã tồn tại**, cần kiểm tra payload/command ID. Một receipt ở Cassandra **không đảm bảo tác động ở Redis/Neo4j đã xảy ra** nếu cập nhật các kho này sau một thao tác khác. Chọn vị trí receipt theo **chủ sở hữu effect**.

### 14.2. Counter updates không idempotent

~~~sql
BEGIN COUNTER BATCH
  UPDATE product_views SET views = views + 1
    WHERE tenant_id='T-01' AND product_id='P-1';
  UPDATE product_views SET views = views + 1
    WHERE tenant_id='T-01' AND product_id='P-2';
APPLY BATCH;
~~~

Nếu server đã xử lý nhưng client timeout và retry cả batch, counters có thể bị tăng thêm. **COUNTER BATCH không biến increment thành exactly-once**; cần event ledger/aggregation strategy hoặc chấp nhận approximate count theo hợp đồng.

### 14.3. Thứ tự liệt kê statements không luôn là business ordering

Cassandra giải quyết xung đột bằng timestamp/write-time semantics. Trong một batch, các updates có thể chia sẻ timestamp; nếu nhiều statements chỉnh **cùng cell** với giá trị khác nhau, không suy rằng câu cuối trong text sẽ “thắng” như một chương trình tuần tự imperative. Tránh nhét nhiều writes xung đột cùng key/cell trong batch; dùng timestamp/version/conditional operation theo contract.

### 14.4. BATCH + LWT có ràng buộc về partition

Các conditional batch operations có quy tắc/giới hạn riêng, thường liên quan đến **cùng partition**, không phải “một IF bảo vệ tự do tất cả partitions”. Nếu nhu cầu của bạn là transfer xuyên partitions, không mặc định đặt tất cả vào `BEGIN BATCH ... IF` sẽ được server hỗ trợ với semantics mong muốn.

## 15. Neo4j: UNWIND nhiều rows trong một transaction

Neo4j là graph database. Một transaction có thể sửa **nhiều nodes và relationships** theo ACID semantics của database. `UNWIND` biến list thành rows cho Cypher xử lý trong **cùng query**, nhưng atomicity đến từ **transaction chứa query**, không phải cú pháp `UNWIND`.

### 15.1. Java managed transaction cho một nhóm nhỏ

~~~java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class Neo4jProductImporter {
    private final Driver driver;

    Neo4jProductImporter(Driver driver) {
        this.driver = driver;
    }

    void upsertSmallAtomicGroup(List<Map<String, Object>> rows) {
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx ->
                tx.run("""
                    UNWIND $rows AS row
                    MERGE (p:Product {
                        tenantId: row.tenantId,
                        sku: row.sku
                    })
                    SET p.title = row.title
                    """, Map.of("rows", rows)).consume()
            );
        }
    }
}
~~~

Nếu một constraint/validation error làm transaction rollback, không có chuyện **nửa transaction** được commit như bulk independent calls. Nhưng callback managed transaction có thể bị retry trên transient error; lệnh phải idempotent theo business key. Cần unique constraint cho `Product(tenantId,sku)` để tránh duplicate nodes do concurrent writers.

### 15.2. Cùng transaction có thể tạo endpoint và relationship

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MERGE (p:Product {
  tenantId: $tenantId,
  sku: $sku
})
MERGE (c)-[r:INTERESTED_IN]->(p)
SET r.updatedAt = datetime()
~~~

Nếu cùng query nằm trong một Neo4j transaction, các cập nhật này cùng commit/rollback. Nhưng `MERGE` **không tự giải bài toán replay increment**: `SET r.views = coalesce(r.views,0)+1` vẫn có thể tăng lại. Metadata `updatedAt` cũng có thể thay đổi trên retry, nên cần thiết kế revision/identity khi idempotency là yêu cầu.

## 16. Neo4j CALL { ... } IN TRANSACTIONS: chia nhỏ để commit từng chunk

Với hàng triệu rows, giữ một transaction quá lớn có thể làm tăng memory, locking và thời gian khôi phục. Neo4j hỗ trợ **`CALL { ... } IN TRANSACTIONS`** để chia công việc thành các giao dịch con có intermediate commits.

~~~cypher
UNWIND $rows AS row
CALL (row) {
  MERGE (p:Product {
    tenantId: row.tenantId,
    sku: row.sku
  })
  SET p.title = row.title
} IN TRANSACTIONS OF 200 ROWS
~~~

**Ranh giới rất quan trọng:** chunk 1 đã commit rồi chunk 2 lỗi thì chunk 1 **vẫn có thể còn nguyên**. Đây là batch processing có nhiều transactions; không phải all-or-nothing cho toàn `$rows`.

### 16.1. Chỉ dùng trong implicit/auto-commit transaction

Theo Neo4j Cypher Manual, `CALL { ... } IN TRANSACTIONS` **không được đặt trong explicit/managed transaction** như `session.executeWrite(tx -> ...)`. Khi gọi từ Java Driver, chạy query ở **implicit transaction** bằng `session.run(query, params)` và consume result đúng:

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.run("""
        UNWIND $rows AS row
        CALL (row) {
          MERGE (p:Product {
            tenantId: row.tenantId,
            sku: row.sku
          })
          SET p.title = row.title
        } IN TRANSACTIONS OF 200 ROWS
        """, Map.of("rows", rows)).consume();
}
~~~

Vì cách viết `CALL (row)` dùng cú pháp import biến của Cypher phiên bản hiện hành, cần kiểm tra **Neo4j server/driver compatibility** với triển khai cụ thể. Không tự copy query này vào `executeWriteWithoutResult` rồi mong nó chạy; đó là explicit transaction.

### 16.2. Lỗi và commit không tự đồng bộ với toàn job

Nếu server xử lý 10 chunks và chunk thứ 8 lỗi:

~~~text
Chunks 1–7: có thể đã COMMITTED
Chunk 8: failed / retryable / unknown outcome
Chunks 9–10: chưa chạy hoặc outcome tùy error policy/concurrency
~~~

Không được dùng exception cuối rồi xóa/mất checkpoint của các chunks trước. Với lựa chọn `IN CONCURRENT TRANSACTIONS` trong các phiên bản có hỗ trợ, thứ tự commit còn có thể không xác định; dùng per-row stable key, guard và status reporting để phục hồi.

### 16.3. Khác biệt với UNWIND trong một transaction

| Query | Transaction boundaries | Khi chunk/row lỗi |
|---|---|---|
| `UNWIND $rows ...` trong `executeWrite` | Một managed transaction cho toàn query | Rollback transaction đó |
| `UNWIND ... CALL {...} IN TRANSACTIONS` | Nhiều inner transactions/chunks | Chunks đã commit không rollback đồng loạt |
| Nhiều `session.executeWrite` trong loop | Một transaction mỗi lần gọi | Các lần trước có thể đã commit |

**Lựa chọn theo semantics:** batch import độc lập nên dùng chunks phục hồi được; một invariant graph cần atomic across nhiều nodes thì giữ tất cả trong **một transaction có giới hạn**, hoặc thiết kế lại scope cho phù hợp.

## 17. Neo4j managed retry và những hiệu ứng không được đưa vào callback

`executeWrite` có thể **chạy lại callback** khi driver nhận lỗi transient phù hợp. Không thực hiện side effects bên ngoài Neo4j trong callback:

~~~java
// PHẢN VÍ DỤ:
session.executeWrite(tx -> {
    tx.run(cypher, params).consume();
    paymentGateway.charge(orderId); // Có thể charge lại khi callback retry.
    return null;
});
~~~

Trong production, payment phải do owner service xử lý với provider idempotency key/receipt; Neo4j nhận event sau commit của owner để cập nhật graph projection. Nếu Neo4j là nguồn có thẩm quyền của invariant graph, vẫn cần stable business identity và constraints để tránh kết quả sai qua retries/concurrent writers.

## 18. DynamoDB: một ví dụ bổ sung về chữ “batch”

Dù trọng tâm module là MongoDB/Redis/Cassandra/Neo4j, Amazon DynamoDB cũng minh họa rõ sự khác nhau giữa **batch I/O** và **transaction**:

| API | Mục tiêu | Atomicity |
|---|---|---|
| `BatchGetItem` | Gom nhiều reads | Có thể trả `UnprocessedKeys`; không phải snapshot xuyên items |
| `BatchWriteItem` | Gom puts/deletes | **Không atomic toàn batch**; có thể trả `UnprocessedItems` |
| `TransactWriteItems` | Một transaction nhiều actions hợp lệ | All-or-nothing trong phạm vi transaction DynamoDB |
| `UpdateItem` có condition | Một conditional item write | Atomic trên item theo expression |

Theo tài liệu DynamoDB hiện hành, `TransactWriteItems` có giới hạn **100 actions, tổng 4 MiB và cùng account/Region**; cùng một item không được nhắm bởi hai actions trong cùng transaction. Nó vẫn không bao gồm Redis hoặc Neo4j.

### 18.1. BatchWriteItem trả item chưa xử lý

~~~java
import java.util.Map;
import java.util.List;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;

final class DynamoBatchWriter {
    private final DynamoDbClient client;

    DynamoBatchWriter(DynamoDbClient client) {
        this.client = client;
    }

    Map<String, List<WriteRequest>> submit(
        String tableName,
        List<WriteRequest> requests
    ) {
        var response = client.batchWriteItem(
            BatchWriteItemRequest.builder()
                .requestItems(Map.of(tableName, requests))
                .build());
        return response.unprocessedItems();
    }
}
~~~

Ví dụ giả định `requests` hợp lệ và **nằm trong giới hạn API** (BatchWriteItem hỗ trợ tối đa **25 write requests** trong một lời gọi, mỗi item có các giới hạn kích thước riêng). Caller phải xử lý `UnprocessedItems` bằng **bounded exponential backoff**, không retry cả batch thành công hoặc ACK nhầm items bị throttle. Một số high-level clients tự retry các loại batch reads, nhưng Enhanced Client cho batch writes có thể trả unprocessed items để caller xử lý.

## 19. Không có “transaction batch” xuyên MongoDB, Redis, Cassandra và Neo4j

Giả sử Order Service có quy trình:

~~~text
1. MongoDB: status=PAID
2. Redis: cache order status
3. Cassandra: append OrderPaid timeline
4. Neo4j: MERGE Customer-[:PURCHASED]->Product
~~~

Ngay cả khi Java gửi bốn futures bằng `CompletableFuture.allOf(...)` hoặc bốn `Mono` trong `Mono.when(...)`, các database **không dùng một transaction coordinator chung**.

~~~mermaid
flowchart TD
    C["Java command OrderPaid"] --> M[("MongoDB authoritative Order")]
    M --> O[("MongoDB outbox, cùng transaction")]
    O --> E["Outbox relay / broker"]
    E --> R["Redis projector: idempotent set/version"]
    E --> CA["Cassandra projector: stable eventId row"]
    E --> N["Neo4j projector: bound MERGE/version"]
    E --> S["Search projector: stable _id/version"]
    R --> P["Reconciliation / lag metrics"]
    CA --> P
    N --> P
    S --> P
~~~

**Điểm commit có thẩm quyền** của Order là MongoDB. Các stores còn lại là **read models** có thể bắt kịp sau một khoảng trễ; failure của Neo4j không tự rollback MongoDB `OrderPaid`. Nếu cần trạng thái mới nhất ngay, API nên hỏi source owner thay vì giả định mọi projection đã cập nhật.

### 19.1. Transactional outbox bảo vệ điều gì?

Khi Order transition và outbox event được ghi **trong cùng MongoDB transaction**, ta tránh tình trạng commit Order mà không ghi event **ở bước commit nguồn**. Nhưng relay publish và consumer apply vẫn có thể xảy ra **ít nhất một lần**, theo thứ tự/độ trễ khác nhau giữa stores. Vì vậy mỗi projector phải có **stable ID, version guard và replay behavior**.

### 19.2. Saga khác với “rollback toàn batch”

Nếu một nghiệp vụ gồm nhiều **owner services** với các quyết định có thẩm quyền khác nhau (ví dụ đặt hàng → giữ hàng → thanh toán), cần orchestration/choreography/saga hoặc workflow có durable state và **compensating actions**.

Compensation như “hoàn tiền” là **một nghiệp vụ mới có dấu vết**, không phải undo hoàn hảo một transaction đã được bên ngoài xác nhận. Đừng viết code catch rồi gọi các lệnh `DELETE` tùy ý để mô phỏng rollback xuyên bốn stores.

### 19.3. Một chuỗi CompletableFuture không phải transaction

~~~java
var redisFuture = updateRedisAsync();
var cassandraFuture = updateCassandraAsync();
var neo4jFuture = updateNeo4jAsync();

CompletableFuture.allOf(
    redisFuture, cassandraFuture, neo4jFuture
).join();
~~~

`updateRedisAsync` và hai methods còn lại là pseudo APIs minh họa; ở đây **cả ba operations có thể đã được khởi chạy trước `allOf`**. Nếu một future thất bại, những futures khác có thể **đã commit**. `allOf` chỉ là phép đợi/kết hợp completion, không có multi-database commit/rollback.

## 20. Idempotency: giảm số lượt gọi không giải quyết replay

Một batch có thể được gửi lại vì:

- Client/gateway timeout và retry.
- Broker deliver lại sau consumer crash trước ACK.
- Worker restart sau khi ghi một số items nhưng chưa checkpoint.
- Driver retry/transient failure.
- Operator reactive `retry`/`repeat` tạo subscription mới.
- Admin re-run import cùng file.

Do đó, với mỗi operation hãy có **một identity bền**, không phụ thuộc vào số lần chạy:

~~~json
{
  "batchId": "catalog-import-2026-11-29",
  "operationId": "import-product-T-01-BOOK-01-v8",
  "tenantId": "T-01",
  "aggregateId": "BOOK-01",
  "sourceVersion": 8,
  "operationType": "UPSERT_PRODUCT",
  "payloadChecksum": "sha256:canonical-data"
}
~~~

`payloadChecksum` ở đây là placeholder minh họa cho giá trị hash thật được tính từ payload chuẩn hóa; không dùng chuỗi trên như checksum đã được kiểm chứng. Cần phân biệt **cùng operationId và cùng payload** với **cùng ID nhưng payload khác**.

### 20.1. Bảng replay theo loại thao tác

| Thao tác | Replay có thể an toàn khi nào? | Rủi ro |
|---|---|---|
| Set trạng thái theo key + expected sourceVersion | Có guard và payload consistency | Event v7 ghi lùi v8 nếu không guard |
| MongoDB insert với stable `_id` | Duplicate được đối soát đúng nội dung | Duplicate khác payload phải báo conflict |
| Redis `INCR` | Có atomic dedup/receipt hoặc tính lại từ nguồn | Tăng hai lần |
| Cassandra INSERT cùng full key | Idempotent theo schema/timestamp/TTL contract | Timestamp conflict, counters không idempotent |
| Cassandra LWT `IF NOT EXISTS` | Check `wasApplied` và stored payload | Not-applied không nhất thiết là error |
| Neo4j MERGE immutable key | Unique constraints, scope đúng | `ON MATCH SET count+1` vẫn lặp side effect |
| Search index với external version | Stable document ID và version | Delete resurrection/đổi payload cùng version |
| External payment API | Provider idempotency key/receipt | Thu tiền hai lần |

### 20.2. Receipt phải được ghi cùng atomic scope với effect

Nếu một worker ghi receipt `processed:event42` trước khi thực hiện side effect, rồi crash, có thể **đánh dấu đã xử lý nhưng effect chưa xảy ra**. Nếu nó ghi receipt sau effect bằng request riêng, crash có thể làm effect lặp.

**Nguyên tắc:** nơi có thể, receipt và effect phải chung một atomic operation/transaction (MongoDB cùng transaction, Redis Lua đã kiểm tra đầy đủ, Neo4j cùng transaction, Cassandra LWT trong scope hợp lệ). Nếu không thể, dùng **idempotent effect từ nguồn có thẩm quyền và reconciliation**.

## 21. Checkpoint: biết chính xác phải chạy lại từ đâu

Batch job nên có hai mức tiến độ:

1. **Batch-level:** `jobId`, phase, input snapshot/watermark, total, startedAt, lastHeartbeat, desired schemaVersion.
2. **Operation-level:** `operationId`, business key, sourceVersion, attempt, outcome, error category, confirmedAt.

Ví dụ:

~~~json
{
  "jobId": "rebuild-2026-11-29-01",
  "phase": "APPLYING",
  "nextInputOffset": 2400,
  "completed": 2392,
  "pendingRetry": 5,
  "quarantined": 3,
  "unknownOutcomes": 0
}
~~~

Một global cursor chỉ an toàn nếu những operations trước cursor đã được **ACK/đối soát** và input ordering không đổi. Với unordered bulk/parallel writes, **offset lớn nhất đã nhìn thấy** không tương đương “mọi item trước offset đã hoàn tất”.

### 21.1. Checkpoint theo khoảng và frontier

Khi xử lý song song các operations `100–199`, item 150 lỗi nhưng item 199 thành công, không nên lưu `next=200` rồi quên 150. Dùng:

- **Contiguous committed frontier**: offset cao nhất mà tất cả items trước đó đã confirmed.
- **Sparse outcome ledger**: các item sau frontier đã thành công/thất bại cụ thể.
- **Pending retry queue**: những IDs cần chạy lại.

Tùy job, một durable broker với per-message ACK hoặc database progress table có thể làm nhiệm vụ này; cần rõ owner/lifetime.

### 21.2. Source snapshot phải ổn định hoặc có watermark

Nếu import được sinh từ một query đang thay đổi, retry offset 1200 có thể đọc **record khác** nếu sort/pagination không ổn định. Dùng stable key order, source snapshot/change log, resume token, watermarks hoặc input manifest được version hóa. **Không dựa vào offset phân trang không ổn định** rồi gọi đó là at-least-once recovery.

## 22. Một thiết kế Java worker có bounded chunks

Chia dữ liệu thành chunks hữu hạn để giảm memory và giảm phạm vi lỗi, nhưng **không đánh đồng một chunk với transaction**:

~~~java
import java.util.List;

record Operation(
    String operationId,
    String businessKey,
    long sourceVersion
) {}

interface BatchSink {
    void submitIndependentChunk(List<Operation> chunk);
}

final class BoundedBatchJob {
    private final BatchSink sink;

    BoundedBatchJob(BatchSink sink) {
        this.sink = sink;
    }

    void run(List<Operation> operations, int chunkSize) {
        if (chunkSize < 1 || chunkSize > 1000) {
            throw new IllegalArgumentException("Invalid chunk size");
        }

        for (int start = 0; start < operations.size();
             start += chunkSize) {
            int end = Math.min(operations.size(), start + chunkSize);
            List<Operation> chunk =
                List.copyOf(operations.subList(start, end));
            sink.submitIndependentChunk(chunk);
            // Adapter phải ghi nhận từng outcome/checkpoint.
        }
    }
}
~~~

Đây là **khung xử lý tuần tự**, chưa triển khai `BatchSink`/durable checkpoint và không là một transaction. Nếu `submitIndependentChunk` báo lỗi sau partial success, **không chạy lại mù cả chunk**: adapter phải trả/ghi per-operation outcomes để caller phục hồi. Với lượng dữ liệu lớn, dùng streaming iterator/reader theo pages thay vì truyền toàn bộ vào một `List`.

### 22.1. Chọn batch size bằng chi phí, không bằng cảm tính

Một mô hình xấp xỉ:

\[
T_{\text{total}} \approx
N_{\text{batches}}\times T_{\text{fixed-overhead}}
+N_{\text{items}}\times T_{\text{per-item}}
+T_{\text{contention/retries}}
\]

Giảm số lượng batches có thể giảm round trips, nhưng batch lớn làm tăng bytes, queuing, memory, lock duration, timeout và phạm vi đối soát. Đo throughput và **p95/p99 latency**, error rate, load của server, không chỉ benchmark “một batch chạy xong trong bao lâu”.

### 22.2. Giới hạn khác nhau theo kho

Không copy cùng `chunkSize=1000` sang mọi driver. MongoDB có giới hạn command/batch/size và driver có thể tự chia; Redis pipeline có reply buffer; Cassandra logged batch có coordinator/batchlog penalty; Neo4j transaction có locks/memory; DynamoDB `BatchWriteItem` tối đa 25 requests trong một call.

## 23. Reactive/async batching không tạo atomicity mới

Với Spring WebFlux và Reactor, có thể xử lý nhiều operations bằng `Flux.flatMap`. Nhưng `flatMap` tạo nhiều subscriptions và có thể chạy đồng thời; nó **không phải transaction coordinator**.

### 23.1. Một pipeline trả outcome riêng cho mỗi operation

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

enum WriteState {
    APPLIED, ALREADY_APPLIED, CONFLICT,
    RETRYABLE_FAILURE, PERMANENT_FAILURE, UNKNOWN_OUTCOME
}

record ItemOutcome(
    String operationId,
    WriteState state,
    String reasonCode
) {}

interface ReactiveBatchSink {
    Mono<ItemOutcome> apply(Operation operation);
    ItemOutcome classify(Operation operation, Throwable failure);
}

final class ReactiveBatchWorker {
    private final ReactiveBatchSink sink;

    ReactiveBatchWorker(ReactiveBatchSink sink) {
        this.sink = sink;
    }

    Mono<List<ItemOutcome>> applyIndependently(
        List<Operation> operations
    ) {
        return Flux.fromIterable(operations)
            .flatMap(operation ->
                Mono.defer(() -> sink.apply(operation))
                    .onErrorResume(error -> Mono.just(
                        sink.classify(operation, error))),
                8)
            .collectList();
    }
}
~~~

Mỗi item thành một `ItemOutcome`, kể cả khi lỗi. `flatMap(...,8)` giới hạn concurrency **trong một subscription**; kết quả có thể **khác thứ tự input**. Caller phải kết quả theo `operationId`, không theo list index của output. Việc `collectList` phù hợp ví dụ nhỏ, **không phù hợp với triệu records**; với job thật, lưu progress từng outcome trong durable sink rồi giải phóng memory.

### 23.2. Một subscription không đồng nghĩa một DB call

Nếu caller subscribe hai lần vào `applyIndependently(operations)`, các nguồn lạnh có thể **chạy lại toàn bộ operations**. `retryWhen` và broker redelivery cũng vậy. Sinh operation IDs ở command/event boundary; đừng tạo identity mới trong `Mono.defer` rồi kỳ vọng nó chống duplicate.

### 23.3. onErrorContinue có thể che mất item lỗi

Đừng dùng `onErrorContinue` để bỏ qua mọi exception nếu business cần kiểm toán đầy đủ. Nếu nó silently drop một item, batch có thể trả thành công nhưng thiếu records. Hãy **chuyển lỗi thành outcome có identity** và xử lý DLQ/retry đúng policy. Không đặt `retryWhen` mù ở outer Flux vì nó có thể **resubscribe vào nhiều operations đã thành công**.

### 23.4. Concurrency per subscription khác global capacity

Nếu 100 HTTP requests mỗi request dùng `flatMap(...,8)`, toàn instance có thể tạo hàng trăm DB requests đồng thời. Đặt admission control/pool/driver throttler, quota theo tenant, max in-flight theo store và overall deadline; không dùng con số 8 như một global limit.

## 24. Ordering: một batch chứa nhiều versions của cùng aggregate

Giả sử:

~~~text
Op A: Order O-42 version=7 status=PENDING
Op B: Order O-42 version=8 status=PAID
Op C: Order O-43 version=2 status=CANCELLED
~~~

Nếu chạy A/B ở unordered bulk hoặc hai workers song song, version 7 có thể hoàn tất **sau** version 8. **Đúng thứ tự trong Java List không bảo đảm đúng thứ tự thực thi ở server**.

### 24.1. Các cách xử lý

- **Per-aggregate serialization:** route events của cùng `(tenantId,orderId)` qua cùng partition/actor hoặc xử lý thứ tự, còn các aggregates khác có thể song song.
- **Server-side version guard:** chỉ áp dụng incomingVersion nếu mới hơn currentVersion.
- **Stable receipt/checksum:** cùng version/payload replay được nhận diện, cùng version khác payload bị coi là conflict.
- **Reconciliation:** khi một projection hụt event, tải canonical snapshot/version từ source và sửa bằng lệnh idempotent.

Không chỉ dùng timestamp của JVM indexer làm version, vì clock skew và network delay có thể đổi thứ tự event đến.

### 24.2. MongoDB conditional projection update

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

final class VersionedOrderProjection {
    private final MongoCollection<Document> target;

    VersionedOrderProjection(MongoCollection<Document> target) {
        this.target = target;
    }

    boolean applyNewer(
        String orderId, long incomingVersion, String status
    ) {
        var guard = Filters.and(
            Filters.eq("_id", orderId),
            Filters.lt("sourceVersion", incomingVersion));

        var change = Updates.combine(
            Updates.set("status", status),
            Updates.set("sourceVersion", incomingVersion));

        return target.updateOne(guard, change)
            .getModifiedCount() == 1;
    }
}
~~~

Code giả định projection item **đã tồn tại và sourceVersion là Number**, không xử lý trường hợp field missing/initial creation. Với upsert, phải thiết kế **unique key, initial version, concurrent create và duplicate conflict** riêng. Nếu `modifiedCount=0`, có thể stale/equal/missing; không tự trả NOT_FOUND hoặc ALREADY_APPLIED mà chưa đọc xác minh.

### 24.3. Thứ tự trong Cassandra và Neo4j

Cassandra last-write-wins/timestamp semantics khiến các statements sửa cùng cell không nhất thiết có “lệnh cuối trong batch text thắng”. Neo4j `IN CONCURRENT TRANSACTIONS` không thể dùng cho chunks có dependency theo thứ tự. Dù kho nào, hãy giữ **một định nghĩa version của source**, không để từng consumer tự suy dựa trên thời điểm hoàn tất.

## 25. Lỗi và unknown outcomes: quy tắc retry theo operation

| Tín hiệu | Cách phân loại | Retry thế nào? |
|---|---|---|
| Network timeout trước khi chắc đã gửi | Client/infrastructure error | Có thể thử lại nếu operation idempotent; xác định trạng thái nếu có nghi ngờ đã gửi |
| Timeout sau write đã gửi | `UNKNOWN_OUTCOME` | Đối soát bằng ID/version/receipt trước |
| MongoDB duplicate key | `CONDITION_NOT_MET` hoặc conflict | Đọc payload; không retry y hệt vô hạn |
| MongoDB transient transaction error | Retry transaction theo driver policy | Callback không có external side effect |
| Redis WRONGTYPE trong EXEC | Lỗi runtime của command | Kiểm tra cả replies, không giả rollback |
| Redis pipeline connection failure | Một số commands có thể đã chạy | Reconcile từng key/operation |
| Cassandra write timeout | Có thể một số replicas/mutations đã nhận | Không retry blind counters; hiểu consistency level |
| Cassandra LWT `wasApplied=false` | Điều kiện không đạt | Phân loại already exists/stale/conflict |
| Neo4j constraint violation | Conflict/invalid model | Sửa dữ liệu/identity, không retry như transient |
| Neo4j transient error | Có thể retry managed callback | Không chạy side effect ngoài transaction |
| DynamoDB `UnprocessedItems` | Chưa xử lý theo response | Retry đúng phần đó với backoff/jitter |
| Authorization/validation | `PERMANENT_FAILURE` | Quarantine/alert, không retry storm |

### 25.1. Ba ranh giới phải log riêng

1. **Request đã được gửi?** Java driver có thể chưa khởi tạo I/O nếu publisher chưa subscribe; async future có thể bắt đầu ngay khi gọi.
2. **Server đã commit chưa?** Có response/receipt/verified read hay chỉ connection reset?
3. **Business effect có đúng một lần?** Có eventId/commandId và atomic receipt/version check không?

Không dùng “SDK method đã trả exception” như bằng chứng “không có gì ở database”.

### 25.2. Retry budget phải tính cả retries của driver

Nếu application retry mỗi item 3 lần, driver cũng có internal retries, và cả batch bị broker deliver lại, số network attempts có thể cao hơn nhiều. Tạo **một deadline chung**, max attempts, exponential backoff với jitter, admission control và circuit breaker phù hợp. Tránh retry thêm ở outer batch khi chỉ vài item lỗi.

### 25.3. Một operation failed không tự quyết định toàn job failed

Với import products độc lập, có thể kết thúc job ở trạng thái **COMPLETED_WITH_ERRORS**, xuất report 997 successes và 3 quarantined records. Với chuyển tiền đòi invariant cùng transaction, một item condition failure có thể buộc **abort toàn transaction**. Cách quyết định dựa trên **business requirement**, không dựa vào việc exception class tên gì.

## 26. Hiệu năng: batch size tối ưu là một vùng, không phải lớn nhất

Batch thường giúp giảm network round trips, nhưng có nhiều ngưỡng:

- **RTT:** requests nhỏ, latency mạng cao có thể hưởng lợi từ pipeline/bulk.
- **CPU/serialization:** xây command với 100.000 items tốn heap/GC.
- **DB concurrency:** batch lớn tập trung tải lên một coordinator/partition/shard.
- **Locks/transaction time:** transaction khổng lồ tăng contention và rollback cost.
- **Response size:** giữ nhiều results/replies làm tăng memory client/server.
- **Retries:** một batch lớn timeout làm tăng số operations cần đối soát.
- **SLO:** throughput tăng không có nghĩa p99 cho request khác vẫn tốt.

### 26.1. Benchmark có kiểm soát

Thử nhiều kích thước batch (ví dụ 25, 100, 250, 500) trên **dataset đại diện**, không khẳng định trước mức tối ưu. Với mỗi cấu hình đo:

| Chỉ số | Câu hỏi |
|---|---|
| `items/sec` | Throughput đầu cuối tính cả thất bại/retries |
| `p50/p95/p99` | Batch và request khác bị ảnh hưởng ra sao |
| `server CPU/IO/lock waits` | Có gây overload không |
| `network bytes/RTT` | Có giảm round-trip overhead không |
| `GC/heap` | Có giữ quá nhiều input/results không |
| `retry rate` | Kích thước lớn có tạo timeout/retry storm không |
| `partial failure rate` | Per-item mapping/constraint failure có được phục hồi không |
| `projection lag` | Batch ingestion có làm chậm read models không |

**Không gắn raw orderId/eventId/PII làm metric label.** Theo dõi `store`, `operation`, `batchSizeBucket`, `outcome` và `tenantTier` với cardinality hữu hạn.

### 26.2. Large batch warnings phải được xử lý theo từng kho

Cassandra batchlog warning khác Redis reply buffer, MongoDB document/command size hoặc Neo4j transaction memory. Không tạo một config `maxBatchSize` duy nhất rồi dùng lại cho mọi adapter; mỗi store cần **giới hạn theo item count, bytes, duration và concurrency** riêng.

## 27. Observability và runbook khi tổng records không khớp

Metrics đề xuất:

| Metric | Ý nghĩa |
|---|---|
| `batch_jobs_started_total` | Số jobs bắt đầu |
| `batch_operations_attempted_total` | Số logical operations đã thử |
| `batch_operations_applied_total` | Effects confirmed |
| `batch_operations_already_applied_total` | Replay đã đối soát |
| `batch_operations_retried_total` | Retry attempts |
| `batch_operations_unknown_outcome_total` | Không xác định commit outcome |
| `batch_operations_quarantined_total` | Permanent failures |
| `batch_inflight_items` | Tải hiện tại theo store |
| `batch_oldest_pending_age_seconds` | Độ trễ retry/backlog |
| `batch_checkpoint_frontier_offset` | Tiến độ contiguous confirmed |
| `batch_reconciliation_mismatches_total` | Missing/stale/extra effects |

Các tên trên là **metric ứng dụng đề xuất**, không phải khẳng định driver có sẵn toàn bộ.

### 27.1. Runbook “số đầu vào 10.000, số kết quả 9.997”

~~~mermaid
flowchart TD
    A["Count output nhỏ hơn input"] --> B{"Input có duplicate IDs / filtered rows?"}
    B -- "Có" --> C["Kiểm tra expected unique identities"]
    B -- "Không" --> D{"Bulk response / per-item errors đã đọc?"}
    D -- "Chưa" --> E["Đọc audit log, checkpoint, DLQ"]
    D -- "Rồi" --> F{"Có UNKNOWN_OUTCOME hoặc unprocessed items?"}
    F -- "Có" --> G["Reconcile bằng stable key/version"]
    F -- "Không" --> H{"Có stale versions / tombstones / TTL?"}
    H -- "Có" --> I["So source ownership và ordering contract"]
    H -- "Không" --> J["Kiểm tra query/read consistency, mapping, partition"]
    C --> K["Sửa dữ liệu/transform nếu cần"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Đọc count **không đủ**: 9.997 records có thể đúng nếu input có ba duplicates, nhưng cũng có thể thiếu ba valid rows hoặc chứa ba orphan rows khác. So sánh **canonical IDs + sourceVersion + checksum** và transaction/broker outcomes khi cần.

### 27.2. Không tự động xóa tất cả để chạy lại

Một full reset có thể xóa dữ liệu do người dùng mới tạo, phá TTL/retention hoặc làm hồi sinh records đã xóa. Nếu kho đích là projection, rebuild theo **source snapshot + change log + watermark** và cutover có kiểm soát; nếu là source owner, dùng repair dựa trên domain, không coi job restart là rollback.

## 28. Kiểm thử: chứng minh ranh giới atomic và khả năng partial success

Unit test chỉ chứng minh code đã chọn API; để biết driver/server thực sự xử lý commit/rollback, cần integration test với **phiên bản kho và topology phù hợp**. Chưa có bất kỳ test nào được chạy trong bước viết bài học này.

### 28.1. MongoDB unordered bulk có thể thành công một phần

~~~java
import java.util.List;
import java.util.UUID;
import com.mongodb.MongoBulkWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class MongoBulkPartialSuccessIT {
    private MongoCollection<Document> collection; // Test fixture.

    @Test
    void unorderedBulkDoesNotRollBackOtherInserts() {
        String id = "test-bulk-" + UUID.randomUUID();
        var first = new Document("_id", id + "-A");
        var duplicate = new Document("_id", id + "-A");
        var third = new Document("_id", id + "-C");

        try {
            assertThrows(MongoBulkWriteException.class, () ->
                collection.bulkWrite(List.of(
                    new InsertOneModel<>(first),
                    new InsertOneModel<>(duplicate),
                    new InsertOneModel<>(third)
                ), new BulkWriteOptions().ordered(false))
            );
            assertNotNull(collection.find(
                new Document("_id", id + "-A")).first());
            assertNotNull(collection.find(
                new Document("_id", id + "-C")).first());
        } finally {
            collection.deleteOne(new Document("_id", id + "-A"));
            collection.deleteOne(new Document("_id", id + "-C"));
        }
    }
}
~~~

**Test skeleton:** cần inject MongoCollection với read/write concerns, unique index theo `_id` và database test cô lập. Với unordered bulk trên deployment khỏe, insert A và C có thể thành công dù B duplicate; test này minh họa **không có rollback toàn batch**. Nếu mạng mất/cluster lỗi, không thể dùng assert đó như bảo đảm mọi write chắc chắn đã hoàn tất; test riêng tình huống unknown outcome.

### 28.2. Ma trận tích hợp tối thiểu

| Kho / case | Cách gây lỗi | Kỳ vọng |
|---|---|---|
| MongoDB ordered bulk | Duplicate ở op #3 | Các writes trước #3 có thể còn; op sau không chạy theo ordered contract |
| MongoDB unordered bulk | Duplicate ở op #3 | Các writes khác có thể tiếp tục; phải đọc per-item errors |
| MongoDB `updateOne` conditional | Hai writers reserve cùng stock | Không oversell nhờ server guard |
| MongoDB transaction | Outbox insert lỗi | Cả Order update và outbox abort trong transaction |
| MongoDB transaction ACK lost | Gây timeout sau commit | Outcome không được kết luận rollback; đối soát |
| Redis pipeline | Wrongtype giữa các SET/INCR | Các commands khác có thể vẫn áp dụng |
| Redis `MULTI/EXEC` | Runtime WRONGTYPE | Lệnh khác trong EXEC vẫn có thể thực thi |
| Redis `WATCH` | Client khác thay đổi key trước EXEC | Transaction abort, caller đọc lại |
| Redis Lua | Hai workers cùng eventId | Một hiệu ứng mới; replay cùng checksum nhận diện |
| Redis Lua error sau mutation | Cố ý lỗi trong test sandbox | Mutation trước lỗi không tự rollback |
| Cassandra LOGGED batch | Coordinator failure giữa mutations | Quan sát recovery eventual completion; không suy isolation across partitions |
| Cassandra UNLOGGED multi-partition | Failure injection | Partial writes có thể xuất hiện |
| Cassandra COUNTER batch | Retry sau timeout | Counter có thể tăng nhiều lần; yêu cầu dedup |
| Cassandra LWT | Hai `IF NOT EXISTS` cùng key | Một `wasApplied=true`, bên còn lại false |
| Neo4j `UNWIND` trong 1 tx | Unique constraint failure | Transaction rollback toàn bộ |
| Neo4j `CALL IN TRANSACTIONS` | Lỗi trong chunk sau | Chunks trước có thể đã commit |
| Neo4j managed tx retry | Transient exception | Không nhân external side effect |
| DynamoDB BatchWriteItem | Throttle một số items | Có `UnprocessedItems` phải retry riêng |
| Cross-store | MongoDB commit, Neo4j down | Order vẫn commit; projection backlog tăng |
| Outbox redelivery | Crash sau projector commit trước ACK | Replay không nhân business effect |
| Unordered job checkpoint | Item 150 lỗi, 199 thành công | Không nhảy frontier qua 150 và đánh mất item đó |
| Mixed source versions | v8 hoàn tất trước v7 | Projection không ghi lùi trạng thái |

### 28.3. Thiết kế test failure injection an toàn

Không dùng database production cho test xóa/timeout/partition network. Mỗi test cần namespace/test database riêng, unique identifiers và teardown rõ; kiểm tra **trạng thái thực** sau khi thao tác lỗi, thay vì chỉ assert exception class. Với timeouts sau commit, có thể dùng test proxy/lossy network trong sandbox; **test này mang tính đối soát**, không phải cố đoán số mutations của server từ một connection reset.

### 28.4. Test một batch lớn phải có giới hạn

Kiểm thử p95/p99, throughput, heap và retry với nhiều batch sizes; nếu test dùng 10 rows nhưng production dùng 50.000 rows ở nhiều partitions, chưa đánh giá được coordinator pressure, spool memory, hot partitions hay consumer lag. Một test ACID thành công ở single-node Neo4j không tự chứng minh chất lượng chạy song song/cluster failover.

## 29. Bài tập ứng dụng: chọn batch hay atomic change

**Bối cảnh:** Java Commerce Platform có MongoDB giữ Order và outbox, Redis cache/tracking, Cassandra timeline, Neo4j graph. Đội triển khai muốn “tối ưu bằng batch” để nhập 100.000 đơn, cập nhật trạng thái thanh toán và xây read models.

### Bài A — Import catalog độc lập

Có 1.000 products, mỗi product có `tenantId + sku` duy nhất. Record 42 sai schema và record 81 trùng `sku` với payload khác.

**Yêu cầu:** chọn ordered/unordered MongoDB bulk; thiết kế stable `_id`, per-operation result, DLQ, retry và checkpoint. Có nên rollback 998 records còn lại không?

### Bài B — Reserve stock

MongoDB document:

~~~json
{
  "_id": "BOOK-01",
  "available": 5,
  "reserved": 0
}
~~~

Hai Java requests đồng thời mỗi request reserve 4. **Yêu cầu:** viết conditional `updateOne` cập nhật hai fields atomically; giải thích vì sao `get` rồi `inc` bằng hai calls không đủ và vì sao retry cùng order sau mất ACK cần receipt.

### Bài C — Redis pipeline khác MULTI/EXEC

Một pipeline gửi `SET cache:A`, `INCR counter`, `SET cache:B`. Key counter đang có String không parse được. **Yêu cầu:** nêu possible outcomes với pipeline, với `MULTI/EXEC` và với Lua script có pre-validation. Có cơ chế nào tự rollback mọi runtime error không?

### Bài D — Cassandra multi-partition batch

Job ghi 20 events cho 20 Orders khác partition, muốn dùng `BEGIN LOGGED BATCH` để “nhanh hơn 20 requests”. **Yêu cầu:** phân tích coordinator/batchlog overhead, atomic eventual completion, isolation, write consistency và lựa chọn bounded async individual writes.

### Bài E — Cassandra counter

Worker tăng `views` hai lần do timeout/retry. **Yêu cầu:** giải thích vì sao `COUNTER BATCH` không giải quyết idempotency, và chọn event receipt/source aggregate để có thể dựng lại count.

### Bài F — Neo4j import

Một graph import dùng `UNWIND $rows AS row MERGE ...` trong `executeWrite` cho 2.000 records. Một bản khác dùng `CALL (row) { MERGE ... } IN TRANSACTIONS OF 200 ROWS`. **Yêu cầu:** phân biệt commit boundary, lỗi ở row 1.501, cách resume và vì sao dạng thứ hai không đặt trong managed transaction.

### Bài G — Order và outbox

Order Service hiện:

~~~text
MongoDB.update Order -> return OK
MongoDB.insert Outbox -> publish event
~~~

Nếu JVM crash giữa hai bước, hậu quả gì? Viết lại MongoDB transaction để update Order và outbox cùng commit; giải thích tại sao Redis/Cassandra/Neo4j vẫn cần consumers idempotent.

### Bài H — Một API Java gọi bốn stores cùng lúc

Developer viết `CompletableFuture.allOf(redis, cassandra, neo4j, search)`. Nếu Neo4j fail còn Redis và Cassandra thành công thì API có rollback được không? **Yêu cầu:** thiết kế source ownership, compensation nếu domain yêu cầu, projection progress, error mapping và reconciliation.

### Bài I — Checkpoint sau unordered

Input offsets 100–199 được xử lý song song; offset 150 lỗi, offsets 151–199 thành công. **Yêu cầu:** định nghĩa contiguous frontier và sparse outcome ledger; nếu lưu `lastProcessedOffset=199` thì khi restart mất gì?

### Bài J — Test partial failure

Thiết kế một integration test chứng minh MongoDB unordered bulk không all-or-nothing, một test Redis EXEC runtime error không rollback mọi lệnh, và một test Neo4j `CALL ... IN TRANSACTIONS` giữ chunks trước. Test có thể chạy ở production không?

### Bài K — Bảo mật và giới hạn tải

Batch API nhận 100.000 records từ user và mỗi record có tenantId. **Yêu cầu:** thiết kế authorization per-tenant, size/byte limits, admission control, validation trước I/O, không log PII và loại bỏ command injection bằng parameterized queries. Nếu một item thuộc tenant không được cấp quyền thì có được ghi các items khác không?

### Bài L — Đọc dữ liệu ngay sau batch

MongoDB source đã commit 10 Orders, Redis và Neo4j projections mới có 8. **Yêu cầu:** API `GET /orders/{id}` và search/graph read nên công bố consistency nào? Vì sao tăng batch size không làm các projections commit cùng lúc?

## 30. Hướng giải và quyết định theo yêu cầu

| Bài | Đáp án trọng tâm |
|---|---|
| A | Unordered bulk cho operations độc lập; report 2 failures và phân loại, không rollback giả |
| B | Một document conditional update; event/order receipt chống retry lặp |
| C | Pipeline không atomic; MULTI không rollback runtime errors; Lua validate trước writes nhưng cũng không tự undo errors |
| D | LOGGED BATCH có batchlog, không là throughput hack xuyên partitions, không SQL isolation |
| E | Counter increments không idempotent; dedup event hoặc source aggregate |
| F | `UNWIND` trong 1 tx all-or-nothing theo tx; `CALL IN TRANSACTIONS` commit chunks, cần checkpoint |
| G | MongoDB Order + outbox cùng transaction; projectors theo at-least-once/idempotency |
| H | `allOf` chỉ đợi futures; cần saga/outbox/projection contract, không có rollback 4 stores |
| I | Frontier không vượt qua item thiếu; lưu sparse outcomes cho phần sau |
| J | Test ở sandbox với data isolation, verify DB state sau error; không phá production |
| K | Validate/auth mỗi row trước khi gửi; policy partial vs reject-all do business contract quyết định, không để unauthorized record được thực thi |
| L | Exact detail đọc owner; read models eventual và có lag/version contract |

### 30.1. Một bảng chọn công cụ nhanh

| Mong muốn | Dùng gì | Không dùng gì thay thế |
|---|---|---|
| Ít RTT với 100 Redis SET độc lập | Redis pipeline | `MULTI` chỉ vì chữ batch |
| Redis check-and-update nhiều keys cùng slot | Lua hoặc WATCH/MULTI đúng scope | Pipeline thường |
| MongoDB insert nhiều products độc lập | `bulkWrite` với per-item outcomes | Transaction khổng lồ nếu không có invariant |
| MongoDB Order và outbox cùng commit | Multi-document transaction | Hai requests riêng |
| Cassandra mutations cùng partition | Batch/statement phù hợp partition, kiểm tra semantics | Multi-partition batch để tăng throughput |
| Cassandra conditional create | LWT `IF NOT EXISTS` | Unlogged batch như CAS |
| Neo4j graph invariant nhỏ | Một `executeWrite` transaction | `CALL IN TRANSACTIONS` chia chunk |
| Neo4j backfill lớn phục hồi được | Chunk transactions + checkpoints | Một transaction vô hạn |
| Nhiều stores cùng nghiệp vụ | Source owner + outbox/saga/reconciliation | `CompletableFuture.allOf` như transaction |

### 30.2. Ba câu hỏi trong code review

1. **Scope:** tính nguyên tử đang cần tới đâu và datastore có bảo đảm đúng scope đó không?
2. **Failure:** khi phần tử thứ k lỗi hoặc ACK mất, chúng ta biết những phần nào đã được áp dụng chưa?
3. **Replay:** nếu cả batch hoặc một operation được chạy lại, business state có còn đúng không?

Nếu không trả lời được, giảm batch size không phải cách sửa correctness; phải sửa hợp đồng ghi/identity/checkpoint trước.

## 31. Checklist production cho thao tác hàng loạt

1. **Business scope:** đã chỉ ra rõ từng invariant và đơn vị atomic nhỏ nhất cần thiết?
2. **Ownership:** biết store nào là nguồn có thẩm quyền cho từng entity?
3. **Batch purpose:** gom vì throughput/RTT hay cần commit all-or-nothing?
4. **API semantics:** đã kiểm tra `bulkWrite`, pipeline, BATCH, transaction đúng tài liệu và version đang triển khai?
5. **Atomic boundary:** biết transaction bắt đầu/kết thúc ở đâu và cái gì không nằm trong nó?
6. **Isolation:** biết readers có thể thấy trạng thái trung gian trong từng partition/document/chunk không?
7. **Ordering:** các operations phụ thuộc nhau có bị sắp lại bởi unordered/parallel execution?
8. **Stable identity:** mỗi operation có `operationId`/eventId và business key ổn định qua retry?
9. **Source version:** có guard ngăn event cũ ghi đè trạng thái mới?
10. **Payload conflict:** cùng ID nhưng payload khác được phân biệt với already-applied?
11. **Partial success:** API/worker trả/stored per-item outcome thay vì một boolean chung?
12. **Unknown outcome:** timeout sau write được đưa vào đối soát, không tự coi rollback?
13. **MongoDB bulk:** ordered/unordered được dùng đúng; partial error indexes/confirmations được xử lý?
14. **MongoDB document:** invariant trong một document có server-side condition và atomic update khi phù hợp?
15. **MongoDB transaction:** Order/outbox cùng session transaction, callback không có external side effect?
16. **Redis pipeline:** replies được consume và lỗi từng command được kiểm tra?
17. **Redis MULTI:** hiểu runtime error không rollback các commands đã áp dụng?
18. **Redis Lua:** validate trước writes; keys cùng slot khi ở Redis Cluster; script bounded CPU?
19. **Redis receipts:** TTL/retention phù hợp replay window; không xóa dấu vết quá sớm?
20. **Cassandra BATCH:** hiểu logged/unlogged/counter, partition scope và coordinator overhead?
21. **Cassandra LWT:** dùng `IF` khi cần CAS, xử lý `wasApplied=false` đúng?
22. **Cassandra counter:** không blind retry increments sau unknown outcome?
23. **Neo4j transaction:** `UNWIND` trong managed tx và `CALL IN TRANSACTIONS` theo chunks có ranh giới khác nhau?
24. **Neo4j identity:** unique constraints, stable node/relationship keys và sourceVersion guard?
25. **Neo4j managed retry:** callback không charge tiền/gửi email/ghi Redis?
26. **DynamoDB:** `BatchWriteItem` unprocessed items được retry riêng, không nhầm với TransactWriteItems?
27. **Cross-store:** nguồn + outbox/CDC/broker/projectors hoặc saga được thiết kế rõ?
28. **ACK policy:** chỉ ACK event khi hiệu ứng đã confirmed/already-applied an toàn theo contract?
29. **Checkpoint:** có contiguous frontier và sparse outcome ledger cho parallel/unordered execution?
30. **Restart:** job có thể resume mà không bỏ item chưa confirmed hoặc nhân side effect?
31. **Input snapshot:** phân trang/cursor/watermark đủ ổn định khi backfill?
32. **Size limits:** max items, bytes, duration, in-flight cho từng store?
33. **Backpressure:** client/reactive pipeline không phát vô hạn operations vào DB?
34. **Timeout/retries:** overall deadline, bounded backoff/jitter và driver retry budget đã được tính?
35. **Errors:** transient, validation, auth, conflict, partial success và unknown outcome không bị gộp?
36. **Security:** tenant authorization được kiểm tra trước khi gửi batch; parameterized queries, PII redaction?
37. **Observability:** đo logical ops, attempts, confirmed effects, quarantine, retry, lag và p99?
38. **Integration tests:** test thực tế partial success, transaction rollback, timeout after commit, retry, crash giữa checkpoint?
39. **Reconciliation:** có đường xác minh canonical key/version/checksum sau thất bại?
40. **Rollback/repair:** có kế hoạch khôi phục an toàn mà không xóa dữ liệu mới hoặc tái phát event cũ?

## 32. Ghi nhớ

**“Nhiều thao tác trong một batch” và “một thay đổi nguyên tử” là hai khái niệm khác nhau.** Batch/pipeline thường tối ưu chi phí vận chuyển hoặc thực thi; atomic operation/transaction xác định một **phạm vi all-or-nothing**. Một call Java có thể chứa nhiều operations độc lập; ngược lại một invariant có thể được bảo vệ bằng **một lệnh atomic duy nhất trên một aggregate**.

Với **MongoDB**, `bulkWrite` có thể thành công một phần; single-document update có thể atomic và multi-document transaction mới có phạm vi commit/rollback phù hợp. Với **Redis**, pipeline không phải transaction; `MULTI/EXEC` chống interleaving nhưng không rollback runtime errors; Lua atomic theo execution nhưng cũng không tự undo lỗi sau mutation. Với **Cassandra**, `LOGGED BATCH` có batchlog recovery chứ không phải SQL isolation xuyên partitions, còn `UNLOGGED` và `COUNTER` có các giới hạn riêng. Với **Neo4j**, `UNWIND` trong một transaction có phạm vi rollback chung, còn `CALL { ... } IN TRANSACTIONS` commit từng chunk.

Khi dữ liệu trải qua **MongoDB, Redis, Cassandra và Neo4j**, không có một lệnh batch chung cho tất cả cùng commit. Hãy xác định **source owner**, ghi **outbox** trong transaction nguồn, xử lý downstream bằng **at-least-once + idempotent effects**, giữ **operation IDs, source versions, checkpoint và reconciliation**.

Một batch worker đáng tin phải trả lời được ba câu: **phạm vi nguyên tử thực sự nằm ở đâu, những item nào đã commit khi gặp lỗi, và sẽ làm gì nếu một operation được thực hiện lại?** Đó là nền tảng để tăng throughput mà không đánh đổi tính đúng.

### Tài liệu chính thức để đối chiếu phiên bản

- [MongoDB Java Sync Driver — Bulk Write Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/)
- [MongoDB Manual — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
- [MongoDB Manual — Transactions](https://www.mongodb.com/docs/manual/core/transactions/)
- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — Transactions, MULTI/EXEC/WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Apache Cassandra — CQL Data Manipulation and BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [DataStax Java Driver 4.x — Batch Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/batch/)
- [Apache Cassandra Java Driver — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Cypher Manual — CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [AWS DynamoDB — Batch operations and unprocessed items](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html)
- [AWS DynamoDB — Transaction APIs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
