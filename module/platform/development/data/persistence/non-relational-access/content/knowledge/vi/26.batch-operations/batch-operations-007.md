# Đọc hoặc ghi theo luồng để giới hạn bộ nhớ

Một Java service cần chuyển năm triệu bản ghi lịch sử đơn hàng từ MongoDB sang một kho đọc chuyên dụng. Khi thử với 1.000 bản ghi, cách triển khai `find(...).into(new ArrayList<>())` rồi gọi `bulkWrite(...)` trông đơn giản. Khi khối lượng thực tăng lên, chương trình giữ hàng triệu object trong heap, GC tăng vọt, kết nối database bị giữ lâu và quá trình bị `OutOfMemoryError` trước khi ghi xong. Việc thay `List` bằng `Flux` không tự giải quyết vấn đề nếu code sau đó vẫn `collectList()` mọi phần tử.

Giải pháp là tổ chức **đường đọc và đường ghi có giới hạn tại mọi tầng**: cursor hoặc phân trang phía nguồn, từng nhóm record có kích thước/byte budget phù hợp, xử lý và ghi theo batch nhỏ, giới hạn số công việc đang chờ, chỉ checkpoint sau khi có bằng chứng hoàn tất, và cho phép chạy lại mà không nhân đôi tác dụng. **Streaming** điều khiển dữ liệu được đưa tới ứng dụng thế nào; **batching** gom thao tác để giảm overhead; cả hai đều **không tự tạo giao dịch toàn bộ tập dữ liệu**.

Bài **“Đọc hoặc ghi theo luồng để giới hạn bộ nhớ”** thuộc chương **Thao tác hàng loạt**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập NoSQL dạng document, key–value, wide-column và graph với MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá truy vấn, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Các ví dụ tập trung vào Java, MongoDB cursor/bulk write, Reactor, Cassandra paging, Neo4j Result và Redis SCAN; các driver khác có thể cung cấp ý tưởng tương đương nhưng không nhất thiết cùng API hoặc cùng bảo đảm.

**Mục tiêu học tập:** người học biết thiết kế luồng dữ liệu lớn có bộ nhớ hữu hạn, chọn batch size và fetch size dựa trên số record lẫn byte, giữ vòng đời cursor/transaction đúng, bảo vệ idempotency khi retry và partial failure, tạo checkpoint phục hồi, đánh giá tác động tới nguồn/cụm đích và kiểm thử được các tình huống OOM, timeout, cancel, mất ACK hoặc dữ liệu thay đổi trong lúc đọc.

## 1. Phải giới hạn bộ nhớ ở cả đường đọc lẫn đường ghi

Một job thường có nhiều tầng có khả năng giữ dữ liệu:

```text
MongoDB / Cassandra / Neo4j / Redis (nguồn)
          |
          | cursor, paging, SCAN hoặc Result
          v
    Driver fetch buffer
          |
          v
   Java decode / mapper
          |
          v
    bounded chunk queue
          |
          v
  Writer bulk / pipeline
          |
          v
  Target database / index
          |
          v
 durable checkpoint / metrics
```

Ngay cả khi chỉ đọc một trang tại một thời điểm, tổng bộ nhớ vẫn có thể tăng không giới hạn nếu:

- Driver fetch trước nhiều trang cùng lúc.
- `map` biến một row 2 KB thành object chứa các quan hệ lồng nhau 200 KB.
- `buffer` không có giới hạn số phần tử hoặc giữ nguyên toàn bộ `Document` thô.
- `flatMap` mở hàng trăm inner publishers; mỗi publisher lại có buffer riêng.
- Writer ghép tất cả chunks vào một list để “commit sau cùng”.
- HTTP/JSON serializer tạo một chuỗi response khổng lồ.
- Job giữ `Set` toàn bộ record ID đã xử lý để tránh trùng.

Ngược lại, giới hạn bộ nhớ phía Java **không đủ** nếu query ở database dùng `sort`, `collect`, `GROUP BY` hay traversal khiến server phải tạo state trung gian rất lớn. Cần phân biệt **bộ nhớ phía server**, **buffer của driver** và **heap của ứng dụng**.

### Nguyên tắc thiết kế

> Hệ thống chỉ được giữ một số lượng **có giới hạn** các record/chunk đang xử lý, và chỉ nhận thêm dữ liệu khi đường ghi có năng lực tiếp tục.

Đó là yêu cầu end-to-end. Tên method như `stream()`, `iterator()` hoặc `Flux` không tự bảo đảm nguyên tắc này.

## 2. Streaming, fetch size, batch size và concurrency là bốn núm điều khiển khác nhau

| Khái niệm | Kiểm soát | Không kiểm soát |
| --- | --- | --- |
| **Cursor/paged read** | Đọc dần thay vì materialize toàn tập | Server-side query plan, sort/aggregation |
| **Fetch size / page size** | Số hàng mỗi lượt driver lấy từ nguồn (tùy API) | Tổng hàng của job, tổng payload byte mỗi record |
| **Write batch size** | Số thao tác gom vào một lần ghi đích | Tính nguyên tử của mọi thao tác trừ khi API hỗ trợ |
| **Max in-flight batches** | Số chunks đang được xử lý đồng thời | Tổng giới hạn memory nếu row size không bị chặn |
| **Byte budget** | Tổng byte ước lượng của chunk/response | Java object overhead không được đo thực tế |
| **Query LIMIT / projection** | Tập hàng hoặc field server trả về | Phần việc cần duyệt/sort trước LIMIT |
| **Deadline / backpressure** | Thời gian chờ và tốc độ nhận dữ liệu | Kết quả của lệnh ghi đã được server áp dụng |

Ví dụ một service cấu hình:

```text
read fetchSize       = 256 records
write chunkSize      = 100 records
max in-flight writes = 2
mean DTO size        = 4 KiB
mean writer payload  = 5 KiB

Approximate application record buffers:
  source fetch:       256 x 4 KiB
  queued/writing:   2 x 100 x 5 KiB
  mapper/driver/JSON/GC overhead: extra

Đây là ước lượng, không phải bộ nhớ JVM được bảo đảm.
```

Phải đo phân bố kích thước **P95/P99 và maximum**; một tài liệu 8 MB phá vỡ giả định “100 records luôn nhỏ”. Với dữ liệu có giới hạn item do từng database quy định, validation ở nguồn và trước ghi vẫn cần thiết.

### Vì sao batch càng lớn không phải càng nhanh?

Batch lớn giảm round-trips nhưng cũng:

- tăng kích thước request/buffer, làm mất cân bằng RAM;
- giữ nhiều mutation chưa có kết quả khi timeout;
- tăng latency của từng chunk và thời gian retry;
- dễ vượt giới hạn request, write concern hoặc throughput;
- làm xung đột/partial failure khó phục hồi;
- gây tải đột biến cho partition/shard nóng.

Nên chọn kích thước dựa trên **throughput, latency, memory, rate limits, payload bytes và khả năng phục hồi**, không dựa trên một “con số tối ưu” dùng cho tất cả MongoDB/Redis/Cassandra/Neo4j.

## 3. Đọc một lượt rồi giữ tất cả: anti-pattern đầu tiên

Ví dụ với MongoDB Java Sync Driver:

```java
// SAI cho tập dữ liệu rất lớn: nạp tất cả document vào heap.
List<Document> all = collection.find(
        Filters.eq("tenantId", tenantId))
    .into(new ArrayList<>());

for (Document document : all) {
    process(document);
}
```

`find(...).into(list)` có thể liên tục thêm records cho đến hết cursor. Với năm triệu items, `all` tăng theo N và bộ nhớ xấp xỉ **O(N × object size)**, chưa kể decode/cache/buffers. Việc đặt `batchSize(200)` trên query không sửa anti-pattern nếu sau đó vẫn gom tất cả vào một list.

Tương tự:

```java
// MongoDB Reactive Streams / Project Reactor
Flux<Order> orders = reactiveOrders.findAll();
Mono<List<Order>> everything = orders.collectList(); // Vẫn nạp hết.

// Neo4j Java Driver
List<Record> records = tx.run(cypher, params).list(); // Không giới hạn.

// Java Stream
List<Event> events = sourceStream.collect(Collectors.toList()); // Vẫn gom hết.
```

Những method này **không sai** nếu query trả tối đa 20 hoặc 100 DTO nhỏ; điều nguy hiểm là dùng chúng trên tập không có giới hạn hoặc không biết kích thước. Review phải nhìn **mức dữ liệu tối đa** từ contract/query, không nhìn tên phương thức.

### Đọc từng phần nhưng giữ toàn bộ ở nơi khác

```java
Map<String, Order> allOrders = new HashMap<>();

while (cursor.hasNext()) {
    Order order = convert(cursor.next());
    allOrders.put(order.id(), order);
}
```

Đọc cursor theo từng record nhưng `allOrders` vẫn tăng theo tổng record. Nếu cần dedup, cân nhắc:

- unique constraint/business key ở kho đích;
- checkpoint theo key/version;
- dedup theo **mỗi chunk** nếu hợp đồng cho phép;
- một ledger bền thay vì `HashSet` vô hạn trong heap;
- sort/keyset để xử lý lại an toàn.

**Streaming thực sự** là không có bất kỳ tập hợp trung gian nào tăng không giới hạn cùng số record đã đi qua.

## 4. MongoDB Java Sync Driver: cursor, projection, batchSize và close

Với MongoDB, `find` trả về `FindIterable`; khi gọi `iterator()` có `MongoCursor` để lấy dần. Có thể kết hợp:

- **`filter`:** chỉ dữ liệu cần xử lý.
- **`projection`:** chỉ field cần dùng, giảm bytes và chi phí decode.
- **`sort`:** thứ tự ổn định hỗ trợ checkpoint, nhưng cần index/plan.
- **`batchSize`:** gợi ý số document mỗi batch được server trả (không phải memory cap tuyệt đối).
- **`try-with-resources`:** luôn đóng cursor kể cả khi xử lý/ghi lỗi.

Ví dụ đọc dữ liệu theo tenant:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.ascending;

public final class OrderCursorReader {
    private final MongoCollection<Document> source;

    public OrderCursorReader(MongoCollection<Document> source) {
        this.source = source;
    }

    public long scanTenant(String tenantId) {
        long count = 0;

        try (MongoCursor<Document> cursor = source.find(
                    eq("tenantId", tenantId))
                .projection(include(
                    "_id", "tenantId", "orderId", "version", "status"))
                .sort(ascending("_id"))
                .batchSize(256)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                String orderId = doc.getString("orderId");

                // Handle one row; do not retain every Document.
                validateOrderId(orderId);
                count++;
            }
        }
        return count;
    }

    private static void validateOrderId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalStateException("Missing orderId");
        }
    }
}
```

Phần trên cố ý chỉ đếm và validate; đây không phải phương án ghi đích. Nó minh họa rằng **cursor được sở hữu và đóng trong một method**. Trong thực tế cần validate tenant ở security boundary, index cho filter/sort và chính sách xử lý record lỗi.

### Chi tiết kỹ thuật quan trọng

- `batchSize(256)` không bảo đảm server gửi đúng 256 records trong mỗi response; giới hạn kích thước phản hồi và semantics driver vẫn áp dụng.
- Nếu mỗi Document lớn, 256 records có thể quá nặng; cần giới hạn trường bằng `projection` và đo kích thước thực.
- Cursor có thể bị timeout vì network, server cursor lifecycle, session/transaction hoặc một chunk xử lý quá lâu. Không giữ cursor mở qua tác vụ chậm tùy ý.
- Đọc từ replica hay primary theo `readPreference`/`readConcern` có consistency/freshness khác; cursor không tự là snapshot bất biến của toàn collection.
- `sort(_id)` giúp tạo thứ tự xác định theo key trong một số workflow, **không tự bảo đảm không mất/không lặp khi source đang thay đổi**.
- Không chia sẻ `MongoCursor` giữa nhiều thread nếu API/driver không cho phép; nếu cần nhiều worker, chia partition/range theo khóa với boundary không giao nhau.

### Đừng coi việc đóng cursor là rollback

Cursor chỉ phục vụ đọc; đóng nó giải phóng tài nguyên phía client/server theo khả năng hỗ trợ. Nếu trong vòng lặp có các ghi sang kho khác, đóng cursor **không hoàn tác** những ghi đã thành công.

## 5. MongoDB bulk write theo từng chunk có giới hạn

Đọc từng record không đủ nếu đường ghi tích lũy tất cả mutation đến cuối job. Một pipeline gọn là:

```text
MongoCursor reads one source Document
           |
           v
validate + map to target WriteModel
           |
           v
bounded List<WriteModel> (max 100)
           |
           v
target.bulkWrite(chunk)
           |
           +-- success -> advance checkpoint
           |
           +-- error/timeout -> reconcile, replay safely
           |
           v
clear chunk, read next records
```

Ví dụ writer dùng `ReplaceOneModel` với khóa `(tenantId, orderId)` để replay **cùng phiên bản** có thể thay lại cùng item mà không tạo bản sao:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.ReplaceOneModel;
import com.mongodb.client.model.ReplaceOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.ascending;

public final class BoundedMongoCopy {
    private final MongoCollection<Document> source;
    private final MongoCollection<Document> target;

    public BoundedMongoCopy(
            MongoCollection<Document> source,
            MongoCollection<Document> target) {
        this.source = source;
        this.target = target;
    }

    public void copyTenant(String tenantId) {
        final int maxChunk = 100;
        List<WriteModel<Document>> pending = new ArrayList<>(maxChunk);

        try (MongoCursor<Document> cursor = source
                .find(eq("tenantId", tenantId))
                .projection(include(
                    "tenantId", "orderId", "version", "status"))
                .sort(ascending("_id"))
                .batchSize(200)
                .iterator()) {

            while (cursor.hasNext()) {
                Document row = cursor.next();

                String id = row.getString("orderId");
                if (id == null || id.isBlank()) {
                    throw new IllegalStateException("Invalid order ID");
                }

                Document copy = new Document("tenantId", tenantId)
                    .append("orderId", id)
                    .append("version", row.get("version"))
                    .append("status", row.get("status"));

                pending.add(new ReplaceOneModel<>(
                    and(eq("tenantId", tenantId), eq("orderId", id)),
                    copy,
                    new ReplaceOptions().upsert(true)
                ));

                if (pending.size() == maxChunk) {
                    flush(pending);
                    pending.clear(); // Only after successful flush.
                }
            }

            if (!pending.isEmpty()) {
                flush(pending);
                pending.clear();
            }
        }
    }

    private void flush(List<WriteModel<Document>> chunk) {
        target.bulkWrite(
            chunk, new BulkWriteOptions().ordered(false));
    }
}
```

**Quan trọng:** đây là ví dụ **copy có kích thước bounded**, không phải job production có checkpoint/payload version guard. `ReplaceOneModel` cùng business key chỉ hạn chế duplicate **nếu target đã có unique compound index** tương ứng; nếu source thay đổi giữa các lượt, bản copy cũ vẫn có thể **ghi đè phiên bản mới** ở target. Muốn bảo vệ version, thiết kế conditional update hoặc một protocol generation/cutover; đừng cho rằng `upsert` tự kiểm tra version. `ordered(false)` cũng không làm toàn chunk trở thành transaction.

### Vì sao flush từng 100 bản ghi vẫn có partial failure?

Với bulk unordered, một số mutation có thể thành công và số khác gặp lỗi. Ngay cả bulk ordered, những thao tác trước điểm lỗi có thể đã có hiệu lực. Trong trường hợp driver trả `MongoBulkWriteException`, cần phân tích errors, write concern, successful operations và có thể đối soát. Nếu mất response, outcome từng thao tác có thể **không rõ**.

Không checkpoint nguyên chunk chỉ vì đã **gửi** request. Khi `flush` ném exception, ví dụ trên kết thúc và không lưu checkpoint; khi chạy lại có thể gửi trùng những item đã được áp dụng. Vì thế phải bảo vệ target bằng business keys, constraints và version protocol thích hợp.

### Không giữ record nguồn sau khi ánh xạ

Trong ví dụ, `pending` chỉ chứa tối đa 100 `WriteModel`, sau khi `bulkWrite` thành công được xóa. Không cần giữ danh sách 5 triệu `Document` hoặc mọi WriteResult. Nếu mỗi document có thể rất lớn, nên bổ sung **max chunk bytes** bên cạnh giới hạn 100 dòng.

## 6. Checkpoint phải đi theo phần ghi đã được xác nhận

Một job cần phục hồi sau crash. Nếu cursor đọc đến ID `O-5000` nhưng target mới xác nhận ghi đến `O-4900`, checkpoint không được lưu `O-5000`. Mặt khác, nếu target đã ghi `O-4900` nhưng checkpoint lưu thất bại, lần chạy lại có thể đọc và ghi lại các dòng đó.

### Hai quy tắc

1. **Lưu checkpoint sau khi sink xác nhận một đơn vị công việc thành công**, không sau khi đọc xong.
2. **Sink phải idempotent hoặc có khả năng phát hiện replay**, vì crash giữa sink ACK và checkpoint là không thể loại bỏ bằng cách đổi thứ tự hai bước nếu chúng nằm ở hai kho không có transaction chung.

```text
Read chunk [101..200]
      |
      v
Write to sink
      |
      +-- ACK -> persist checkpoint=200
      |                |
      |                +-- ACK -> next chunk [201..300]
      |
      +-- timeout -> outcome unknown; readback/retry idempotently
```

Một checkpoint có thể chứa:

```json
{
  "jobId": "export-orders-2026-11",
  "tenantId": "T-1",
  "sourceCollection": "orders",
  "sourceCutoff": "2026-11-29T00:00:00Z",
  "lastCommittedKey": "O-0200",
  "sourceVersionWatermark": 10042,
  "targetGeneration": "orders-projection-v2",
  "state": "RUNNING"
}
```

Đây là schema minh họa, không phải một driver-specific checkpoint. `lastCommittedKey` phải theo **đúng thứ tự query** và khóa không thay đổi. Nếu query sort theo `_id` nhưng checkpoint theo `orderId` có thứ tự khác, resume có thể lặp/thiếu records; cần chọn cùng một key/order semantics.

### Một protocol phục hồi

```text
1. Load checkpoint -> lastCommittedKey.
2. Read next bounded page AFTER that key, with stable filter.
3. Validate records and transform to idempotent mutations.
4. Write page; wait for a definitive acknowledgement.
5. Verify result semantics/versions when required.
6. Persist new checkpoint atomically in checkpoint store.
7. Continue until page empty and a completion check succeeds.
```

Nếu sink đã nhận trang nhưng response mất, bước 4 **không xác nhận thất bại**: cần xử lý `UNKNOWN`, đọc lại theo ID/version hoặc retry an toàn. Với source đang đổi, checkpoint key đơn thuần không tạo snapshot; phần sau giải thích watermark, change stream và generation.

## 7. Pagination theo khóa và giới hạn thời gian giữ cursor

Một cursor đơn có thể phù hợp khi scan ngắn, nhưng job chạy hàng giờ/qua đợt deploy nên ưu tiên **những trang có thể tiếp tục lại**, thay vì phụ thuộc cursor server sống lâu.

### Offset pagination và chi phí

```text
page 1: skip=0,        limit=100
page 2: skip=100,      limit=100
page 3: skip=200,      limit=100
...
page N: skip=5_000_000, limit=100
```

Ở dataset lớn, `skip` sâu có thể phải duyệt và bỏ rất nhiều records, làm query chậm; nếu có insert/delete giữa các trang, offset thay đổi gây duplicate/skip. Không coi `skip/limit` là checkpoint phù hợp cho import dài.

### Keyset/cursor theo khóa đơn điệu

Giả sử mọi order có `_id` kiểu ObjectId, và query sort `_id ASC` trong cùng tenant:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Sorts.ascending;

public final class PageByObjectId {
    private final MongoCollection<Document> orders;

    public PageByObjectId(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public void readPage(
            String tenantId, ObjectId afterId, int requestedSize) {
        int size = Math.max(1, Math.min(requestedSize, 500));

        var filter = afterId == null
            ? eq("tenantId", tenantId)
            : and(eq("tenantId", tenantId),
                  gt("_id", afterId));

        try (MongoCursor<Document> cursor = orders.find(filter)
                .sort(ascending("_id"))
                .limit(size)
                .batchSize(Math.min(size, 200))
                .iterator()) {

            while (cursor.hasNext()) {
                Document record = cursor.next();
                // Map to DTO and sink. Do not save checkpoint before ACK.
            }
        }
    }
}
```

Đây là snippet chỉ minh họa **tập trang bounded và predicate**; một job hoàn chỉnh phải trả lại bản ghi/last ID của trang và checkpoint **sau khi sink xác nhận**. Việc phân trang theo `_id` tránh chi phí offset sâu nhưng không bảo đảm `ObjectId` là thứ tự commit chính xác hay snapshot toàn bộ lịch sử; ObjectId có thành phần thời gian, không phải một global transactional sequence.

Nếu sort theo `createdAt ASC, orderId ASC`, predicate trang sau phải dùng đúng cặp khóa và tie-break; không dùng mỗi timestamp vì nhiều record có cùng thời gian. Nếu key có thể đổi trong lúc quét, cần thiết kế khác hoặc cố định view bằng snapshot/cutoff.

### Source vẫn có thể thay đổi giữa các trang

- Document mới có sort key **nhỏ hơn checkpoint** có thể bị bỏ qua.
- Document bị xóa sau page trước có thể không còn ở page sau.
- Document được cập nhật ở cùng key có thể xuất hiện với version mới trong một lượt, nhưng lượt trước đã ghi version cũ.
- Replica lag/read preference có thể khiến hai trang không có cùng mức độ mới.

Vì vậy, với copy toàn tập một lần, có thể cần **mốc cắt dữ liệu, snapshot/backup semantics phù hợp** và sau đó **tail change stream/outbox** đến khi bắt kịp. Không tự hứa cursor hoặc phân trang là một snapshot serializable dài nhiều giờ.

## 8. Reactor: từ Flux đọc nguồn đến các batch bounded

Với MongoDB Reactive Streams Driver hoặc Spring Data MongoDB Reactive, có thể biểu diễn đường đọc dưới dạng `Flux`. Để ghi theo nhóm nhỏ, dùng các operator như `buffer(n)`, `concatMap` hoặc `flatMap` có giới hạn.

Một đường xử lý độc lập theo tenant, sử dụng các abstraction application service:

```java
import java.util.List;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveOrderBatchJob {
    private final ReactiveMongoTemplate mongo;
    private final OrderChunkSink sink;

    public ReactiveOrderBatchJob(
            ReactiveMongoTemplate mongo, OrderChunkSink sink) {
        this.mongo = mongo;
        this.sink = sink;
    }

    public Mono<Void> run(String authorizedTenant) {
        Query query = Query.query(
                Criteria.where("tenantId").is(authorizedTenant))
            .with(Sort.by(Sort.Direction.ASC, "_id"));
        query.fields().include("_id")
            .include("tenantId")
            .include("orderId")
            .include("version")
            .include("status");

        Flux<OrderRow> rows = mongo.find(
                query, OrderRow.class, "orders");

        return rows
            .buffer(100)
            .concatMap(chunk -> sink.writeIdempotent(chunk))
            .then();
    }

    public record OrderRow(
        String id, String tenantId,
        String orderId, long version, String status
    ) {}

    public interface OrderChunkSink {
        Mono<Void> writeIdempotent(List<OrderRow> chunk);
    }
}
```

Đây là **ví dụ kiến trúc**: việc ánh xạ MongoDB `_id` sang `OrderRow.id` cần cấu hình Spring Data phù hợp (`@Id`/mapping) trong dự án thực; nên xác nhận schema, indexes và quy tắc conversion. `sink` không phải class của driver, mà là một adapter phải triển khai ghi có ACK/đối soát.

Ý nghĩa:

- `buffer(100)` gom tối đa 100 row vào list trước khi chuyển cho sink.
- `concatMap` xử lý một inner write publisher theo thứ tự, giúp tránh nhiều batch cùng ghi một entity; nhưng không tự bảo đảm một checkpoint bền hoặc snapshot.
- `then()` trả `Mono<Void>` kết thúc khi tất cả phần tử hoàn tất theo tín hiệu upstream/sink; nếu một chunk lỗi, lỗi được truyền downstream.
- Đây chưa phải import job resumable qua crash; một luồng từ đầu đến cuối có thể cần cải tiến theo keyset/checkpoint.

### Giới hạn số row không đồng nghĩa giới hạn heap tuyệt đối

`buffer(100)` vẫn có thể giữ 100 tài liệu cực lớn. Operator và driver có thể prefetch; một `Flux` từ server có thể có batch network riêng. Cần **byte budget**, giới hạn số record tối đa trong request, giới hạn write concurrency và kiểm tra kích thước payload.

### Buffer theo thời gian

`bufferTimeout(100, Duration.ofMillis(500))` có thể flush khi đủ 100 phần tử hoặc sau khoảng thời gian phù hợp, hữu ích với dòng liên tục. Nhưng khi không có dữ liệu, các semantics timer/flush khác nhau theo operator; không dùng nó như một cơ chế commit transaction. Nếu sự kiện đến liên tục, cần phân biệt “flush do số record” với “flush do deadline” và đảm bảo không checkpoint những sự kiện chưa được ACK.

### Vì sao không `collectList` cuối pipeline?

```java
// SAI cho tập lớn: không giới hạn List ở phía Java.
return rows.collectList()
    .flatMap(all -> sink.writeIdempotent(all));

// ĐÚNG HƯỚNG: chia chunk nhỏ và ghi khi có thể.
return rows.buffer(100)
    .concatMap(sink::writeIdempotent)
    .then();
```

Nếu `sink.writeIdempotent` có timeout không rõ outcome, cần xử lý riêng trong adapter; đừng dùng `onErrorResume(e -> Mono.empty())` để mất chunk âm thầm.

## 9. Backpressure và max in-flight: vì sao Flux chưa đủ?

Reactive Streams đưa **demand** từ downstream lên upstream qua `request(n)`. Khi sink chậm, chuỗi được thiết kế đúng có thể giảm tốc độ yêu cầu thêm record. Tuy nhiên, backpressure có giới hạn:

- Database có thể đã đọc/prefetch một batch trước khi downstream dừng.
- Driver, network hoặc adapter khác có thể không hỗ trợ cancellation của lệnh đã gửi.
- Server có thể đang sort/aggregate một tập lớn trước khi phát record đầu tiên.
- `flatMap` với concurrency cao tạo nhiều truy vấn/ghi đồng thời và mỗi inner có queue.
- Các operator như `collectList`, `buffer(Integer.MAX_VALUE)` hoặc `onBackpressureBuffer()` không có giới hạn có thể phá mục tiêu bộ nhớ.
- Một thư viện blocking được bọc bằng `Mono.just(blockingCall())` vẫn block ngay; `boundedElastic` chỉ cách ly blocking threads, không thay I/O thành non-blocking.

### Ghi có giới hạn concurrency

```java
return rows
    .buffer(100)
    .flatMap(chunk -> sink.writeIdempotent(chunk), 2)
    .then();
```

Cấu hình `flatMap(..., 2)` cho phép tối đa hai publisher ghi chunk hoạt động đồng thời theo semantics operator. Đây có thể tăng throughput nhưng **thứ tự hoàn tất không còn được bảo đảm**. Nếu hai chunks có cùng business key hoặc thứ tự sự kiện quan trọng, hai writer có thể ghi phiên bản cũ sau phiên bản mới. Khi đó ưu tiên `concatMap`, route theo partition key với một writer/aggregate hoặc bảo vệ bằng version/conditional writes ở database.

### Giới hạn theo cả byte

Pseudocode cho một bộ gom chunk an toàn:

```text
maxRecords = 100
maxBytes   = 1 MiB
chunk = []

for record in source:
    encodedBytes = estimateSerializedSize(record)

    if encodedBytes > maxBytes:
        REJECT / route to oversized-record policy

    if chunk.count == maxRecords
       OR chunk.bytes + encodedBytes > maxBytes:
        flush(chunk)
        await confirmed result
        clear(chunk)

    append(record)

flush remaining chunk
```

Size 1 MiB chỉ minh họa. Một phép ước lượng byte nên sử dụng representation thực gửi sang target hoặc upper bound đáng tin, không lấy độ dài `String` Java để suy ra BSON/CQL/Bolt bytes chính xác. Java object overhead và transient allocations vẫn cần benchmark heap.

## 10. Cassandra: paging bằng token/keyset của driver, không giữ mọi row

Apache Cassandra được thiết kế theo partition/clustering keys và access patterns. Đọc “toàn bộ bảng” thường là một thao tác tốn kém, không phù hợp đường phục vụ HTTP; một batch job nên quét **các partition hoặc bucket đã định nghĩa**, có concurrency và query budget.

Với DataStax/Apache Cassandra Java Driver 4.x, `AsyncResultSet` chứa **một trang dữ liệu hiện tại**; `currentPage()` trả Iterable rows của trang, `hasMorePages()` và `fetchNextPage()` điều phối trang tiếp.

### Ví dụ đọc partition/bucket bất đồng bộ

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraPagedEvents {
    private final CqlSession session;
    private final PreparedStatement prepared;

    public CassandraPagedEvents(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.prepared = session.prepare(
            "SELECT event_id, payload FROM events_by_tenant " +
            "WHERE tenant_id = ? AND bucket = ?");
    }

    public CompletionStage<Long> countPageByPage(
            String tenantId, int bucket) {
        BoundStatement statement = prepared
            .bind(tenantId, bucket)
            .setPageSize(256);

        return session.executeAsync(statement)
            .thenCompose(result -> visitPages(result, 0L));
    }

    private CompletionStage<Long> visitPages(
            AsyncResultSet result, long countSoFar) {
        long count = countSoFar;
        for (Row row : result.currentPage()) {
            String eventId = row.getString("event_id");
            if (eventId == null) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException("Missing event_id"));
            }
            count++;
        }

        if (!result.hasMorePages()) {
            return CompletableFuture.completedFuture(count);
        }

        final long nextCount = count;
        return result.fetchNextPage()
            .thenCompose(next -> visitPages(next, nextCount));
    }
}
```

`nextCount` là biến *effectively final* để có thể dùng trong lambda Java. Cách đếm bằng completion-stage recursion nhằm minh họa paging API; một job hàng triệu trang cần kiểm tra stack/trampoline và quản lý backpressure/throughput thay vì mặc định recursion này phù hợp vô hạn. Không gọi `toList()` trên toàn kết quả trong ứng dụng lớn.

### Paging state là gì và không phải là gì?

- Driver cung cấp **paging state** cho một số API/phiên bản, giúp tiếp tục một câu truy vấn theo điều kiện tương thích.
- Paging state không phải business checkpoint trường tồn mãi mãi; có thể phụ thuộc query, parameters, protocol/driver/version, topology và thời gian.
- Không dùng paging-state bytes như một capability token không được bảo vệ trong URL công khai.
- Với job cần phục hồi dài hạn, ưu tiên phân chia theo **partition/bucket + clustering key/event ID** hoặc lưu checkpoint phù hợp với access pattern, và xử lý replay.
- Consistency level, write timestamps, LWT, tombstones và thiết kế partition không được thay thế bằng fetch size.

### Đừng quét Cassandra bằng ALLOW FILTERING để cho “giống cursor”

`SELECT * FROM events_by_tenant WHERE tenant_id = ? AND bucket = ?` minh họa một partition key đầy đủ, phù hợp hơn việc `SELECT *` trên bảng lớn rồi lọc ở Java. Nếu access pattern cần toàn history theo thời gian, hãy thiết kế bucket/partition và clustering order từ trước, tránh một hot partition hàng triệu rows hoặc full-table scan không kiểm soát.

## 11. Neo4j: Result streaming nhưng không trả cả graph như một bản ghi

Neo4j Java Driver cho phép đọc `Result` từng `Record` trong session/transaction, nhưng `Result.list()` trên hàng triệu rows hoặc `RETURN collect(p)` vẫn có thể làm tăng bộ nhớ.

Ví dụ kết quả scalar bounded:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderPage {
    private final Driver driver;
    private final String database;

    public Neo4jOrderPage(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<String> recentIds(
            String authorizedTenant, int requestedLimit) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        try (Session session = driver.session(
                SessionConfig.builder()
                    .withDatabase(database)
                    .withFetchSize(128)
                    .build())) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {tenantId: $tenantId}) " +
                    "RETURN o.orderId AS id " +
                    "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of("tenantId", authorizedTenant,
                           "limit", limit)
                );

                List<String> ids = new ArrayList<>(limit);
                while (result.hasNext()) {
                    Record record = result.next();
                    ids.add(record.get("id").asString());
                }
                return List.copyOf(ids);
            });
        }
    }
}
```

Đặc điểm:

- `withFetchSize(128)` hướng dẫn driver pull batches, không đặt giới hạn tổng rows hoặc server-side query memory.
- `LIMIT` và projection một scalar giúp giữ danh sách nhỏ.
- Mapping diễn ra **trong transaction callback**, không trả `Result` còn streaming sau khi session đóng.
- `executeRead` có thể retry callback khi transient error; không đưa sink write không-idempotent vào callback.
- Query `ORDER BY` vẫn có thể phải sort nhiều node trước khi trả 100 records. Cần index/`EXPLAIN`/`PROFILE` và thử trên khách có degree lớn.
- Nếu cần xuất đồ thị lớn, phân trang theo business key + timestamp có tie-break hoặc job theo partition/cursor; không giữ một transaction Neo4j mở qua nhiều giờ.

### Cảnh báo với graph paths

```cypher
MATCH p=(c:Customer {tenantId: $tenantId})-[*]->(x)
RETURN collect(p) AS allPaths;
```

Đây là **anti-pattern** cho job lớn: variable-length expansion không bound có thể nổ số đường đi; `collect` giữ cả list graph. Fetch size 128 cũng không sửa được **một Record chứa một list Path khổng lồ**. Truy vấn đúng phải giới hạn loại relationship, direction, số hop, starting point và trả DTO thật sự cần.

## 12. Redis: SCAN theo cursor, không dùng KEYS để đọc toàn keyspace

Redis có `SCAN` để duyệt keyspace theo từng lượt mà không cần trả toàn bộ keys trong một response. So với `KEYS pattern` trên keyspace lớn, `SCAN` thường phù hợp hơn cho công việc bảo trì có kiểm soát. Nhưng `SCAN` có semantics riêng:

- `COUNT` là **hint**, không đảm bảo đúng số keys mỗi response.
- Một lần gọi có thể trả ít hoặc không key, dù cursor chưa kết thúc.
- Trong một vòng quét đủ trên tập tương đối ổn định, một key có thể xuất hiện **nhiều lần**; key thêm/xóa trong lúc quét có kết quả không xác định theo contract.
- `SCAN` không là snapshot. Không coi kết quả là một transaction toàn keyspace.
- Trong Redis Cluster, việc quét từng node/shard và xử lý topology riêng có thể cần thiết; một cursor trên một node không mặc nhiên bao toàn cluster.

Ví dụ với Lettuce sync API:

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisKeyScanner {
    private final RedisCommands<String, String> redis;

    public RedisKeyScanner(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    public long scanKeys(String prefix) {
        ScanArgs args = ScanArgs.Builder
            .matches(prefix + "*")
            .limit(200);

        ScanCursor cursor = ScanCursor.INITIAL;
        long seen = 0L;

        do {
            KeyScanCursor<String> page = redis.scan(cursor, args);
            for (String key : page.getKeys()) {
                // Process one key; operations must tolerate duplicates.
                seen++;
            }
            cursor = page;
        } while (!cursor.isFinished());

        return seen;
    }
}
```

Lưu ý `matches(prefix + "*")` là pattern Redis glob, **không phải escaped exact-prefix matcher**. Với tenant/caller input, không đưa pattern tùy ý vào API có quyền quét cache; prefix phải được server xác định và encode đúng. `seen` đếm **lượt xuất hiện**, không chắc là số distinct keys.

### Đọc giá trị theo chunk và giới hạn payload

Sau mỗi `SCAN` page, có thể dùng `MGET` cho các string keys hoặc pipelining có giới hạn. Nhưng:

- một key có thể hết TTL giữa `SCAN` và `GET`;
- `MGET` toàn bộ key nếu có thousands/huge values lại tăng memory;
- pipelining tối ưu round-trip, **không** phải transaction hay rollback;
- phải giới hạn số request in-flight, bytes và xử lý kết quả theo từng key;
- với Redis Cluster, `MGET` đa key có giới hạn theo hash slot/route; không tự giả định mọi keys cùng slot.

Nếu mục tiêu là xóa key lớn mà không chặn Redis event loop quá lâu, cân nhắc semantics `UNLINK` ở deployment hỗ trợ thay vì delete từng value lớn một cách đồng bộ, nhưng vẫn phải kiểm soát patterns/ủy quyền và quota. Không dùng `KEYS *` trên production cluster chỉ để có một “list cho Java duyệt”.

## 13. Bulk write, pipeline và transaction không thể thay thế nhau

| Hệ/primitive | Giúp gom gì? | Có phải transaction toàn bộ không? | Xử lý lỗi quan trọng |
| --- | --- | --- | --- |
| MongoDB `bulkWrite` | Nhiều write models, ordered/unordered | **Không mặc nhiên** toàn batch ACID | Partial writes, write errors, write concern, unknown response |
| MongoDB transaction | Các lệnh trong session/transaction hỗ trợ | Có, **trong phạm vi MongoDB** và giới hạn tương ứng | Retry/unknown commit, session, timeouts |
| Redis pipelining | Nhiều lệnh trên kết nối giảm RTT | Không | Response/lệnh có thể lỗi độc lập, unknown writes |
| Redis `MULTI/EXEC` | Nhóm lệnh với semantics Redis | Không phải SQL rollback toàn bộ khi runtime error | Error per command, failover/persistence |
| Cassandra async paging | Đọc từng trang | Không | Page fetch error, consistency và replay |
| Cassandra `BATCH` | Nhiều mutation với semantics Cassandra | Không tương đương một RDBMS transaction tổng quát | Chi phí coordinator, logged/unlogged, LWT khác nhau |
| Neo4j transaction | Nhóm graph statements | Có trong phạm vi Neo4j transaction | Commit/rollback theo server, driver retry |
| DynamoDB `BatchWriteItem` | Nhiều Put/Delete độc lập | Không | `UnprocessedItems`, retry subset |
| DynamoDB `TransactWriteItems` | Nhiều item phụ thuộc nhau | Có, trong phạm vi DynamoDB hỗ trợ | Transaction canceled, unknown outcome/token |
| Search `_bulk` | Nhiều index/delete/update actions | Không | Item-level errors, refresh/replay |

**Streaming/batching giới hạn việc nạp và gửi dữ liệu; transaction bảo vệ invariant của một ranh giới ghi.** Đừng tạo một transaction bao 5 triệu documents chỉ để “có all-or-nothing” mà không đánh giá giới hạn tài nguyên, lock, timeout, write concern, topology và tác động tới vận hành.

### Khi dùng batch kết quả từng phần

Ví dụ 100 thao tác độc lập, trong đó 97 thành công, 3 lỗi. Nếu nghiệp vụ cho phép **at-least-once + idempotent upsert**, lưu danh sách 3 lỗi hoặc replay toàn chunk an toàn. Nếu 100 thao tác phải cùng commit, thay đổi API/protocol để giao dịch hóa **đúng phạm vi hỗ trợ**, hoặc dùng một đơn vị công việc nhỏ hơn với trạng thái workflow và compensation.

Một `HTTP 200` từ bulk endpoint không tự chứng minh mọi item đều được xử lý: MongoDB bulk, DynamoDB batch, Elasticsearch bulk và một số API khác có cách báo lỗi từng phần khác nhau. Phải đọc **response semantics của chính API đang dùng**, không xử lý mọi batch giống nhau.

## 14. Cancel, timeout và kết quả chưa biết trong một job đang ghi

Giả sử worker đọc chunk 201–300, gửi sang target rồi client hoặc job supervisor hủy sau 300 ms. Có các khả năng:

```text
T0  Reader fetches chunk [201..300].
T1  Writer sends bulk request.
T2  Target applies 75 writes.
T3  Network stalls / cancellation requested.
T4  Worker receives timeout or cancellation.
T5  Remaining items may or may not have been applied.
```

**Hủy subscription/đóng cursor không rollback các thao tác đã gửi sang target.** Timeout cũng không chứng minh “75 đã ghi, 25 chưa ghi” trừ khi server trả response tin cậy có thông tin đó. Bỏ toàn chunk và tiến checkpoint lên 300 sẽ **mất dữ liệu**; tạo IDs mới khi retry sẽ **trùng dữ liệu**.

### Quy tắc phục hồi

1. Không tiến checkpoint khi chunk có outcome `UNKNOWN`.
2. Giữ stable business ID/event ID và target uniqueness/condition/version.
3. Đối soát source/target theo các keys và version tương ứng.
4. Khi có thể retry idempotently, retry có giới hạn và backoff/jitter.
5. Với lỗi vĩnh viễn (schema invalid, phân quyền, constraint conflict khác payload), đưa vào dead-letter/error queue có thông tin đủ sửa, không retry vô hạn.
6. Nếu target ghi một phần, ghi nhận rõ **số đã xác nhận, số chưa xử lý, số chưa rõ** thay vì đánh dấu toàn chunk thành công.
7. Khi shutdown, ngừng nhận thêm chunks, để in-flight operations được xử lý theo deadline graceful; nếu hết thời gian, vẫn phải phục hồi từ checkpoint.

### Reactor cancellation và callback retry

Trong Reactor, `Mono.timeout` thường cancel upstream khi hết thời hạn; `retryWhen` subscribe lại upstream khi được chọn. Nếu upstream chứa `bulkWrite` rồi update cache, retry có thể lặp cả hai bước. **Không dùng `onErrorResume(e -> Mono.empty())` cho mọi lỗi**: nó khiến chuỗi hoàn tất thành công dù một batch đã bị mất.

Các driver có thể không dừng lệnh database đã gửi khi Java Future bị cancel hoặc subscription dispose. **Cancellation là ý định tại client**, còn trạng thái commit cần được xác nhận theo hợp đồng server/driver.

## 15. Đọc và ghi xuyên nhiều kho: cần tách nguồn chuẩn với read model

Một pipeline thường gặp trong module:

```text
MongoDB authoritative Orders
     |
     +--> snapshot/backfill export job
     |       |
     |       +--> Redis cache warmup
     |       +--> Cassandra event-history projection
     |       +--> Neo4j order/customer graph
     |
     +--> Outbox / change streams (incremental changes)
             |
             +--> same consumers after snapshot watermark
             |
             +--> reconciliation / projection status
```

Không có transaction ACID chung cho MongoDB, Redis, Cassandra và Neo4j chỉ vì Java chạy trong một `for` hoặc `Flux.concatMap`. Khi đọc snapshot cũ rồi cập nhật incrementally, phải phân biệt:

- **Source-of-truth version:** version hoặc commit sequence từ nguồn.
- **Snapshot cutover/watermark:** mốc những thay đổi cần replay sau backfill.
- **Target generation/index version:** có thể tồn tại v1 và v2 trong giai đoạn rebuild.
- **Event/operation ID:** cơ sở dedup và idempotent replay.
- **Per-target progress:** Redis có thể xong trước Cassandra; Neo4j có thể chậm hoặc thất bại riêng.

### Chiến lược backfill rồi catch up

1. Ghi nhận mốc bắt đầu và cách lấy change stream/outbox sau mốc (phù hợp consistency của nguồn).
2. Quét snapshot hoặc các trang có checkpoint, ghi target generation mới.
3. Áp incremental changes có version cao hơn trạng thái point/item ở target.
4. Tiếp tục cho đến khi projection bắt kịp watermark/SLO đã chọn.
5. Verify counts, checksums, missing keys, phiên bản và các relationship quan trọng.
6. Chuyển read alias/route hoặc bật generation mới theo một bước kiểm soát.
7. Giữ đường rollback và retention hợp lệ; không xóa nguồn trước khi verify.

Không tuyên bố “snapshot tại T0” nếu cách đọc chỉ là nhiều trang thông thường không có snapshot semantics. Ngay cả change streams cũng có retention, resume-token lifetime và topology conditions; khi outage vượt cửa sổ cho phép phải có kế hoạch rebuild.

## 16. Bounded pipeline với checkpoint theo chunk: pseudocode triển khai

Một job có thể được tổ chức thành API domain tách biệt khỏi driver cụ thể:

```java
// Interfaces minh họa, không phải API MongoDB/Cassandra/Neo4j SDK.
public interface SourcePageReader<Row, Cursor> {
    Page<Row, Cursor> readAfter(
        String tenantId, Cursor after, int maxRows, long maxBytes);
}

public interface IdempotentChunkWriter<Row> {
    WriteAck write(String jobId, List<Row> records);
}

public interface CheckpointStore<Cursor> {
    Cursor load(String jobId);
    void save(String jobId, Cursor cursor);
    void markComplete(String jobId);
}

public record Page<Row, Cursor>(
    List<Row> items, Cursor nextCursor) {}

public record WriteAck(
    String operationId, boolean definitelyApplied) {}
```

Một vòng điều phối:

```java
// Pseudocode của application service có reader/writer/checkpoints.
// Không phải class Java độc lập có thể chạy ngay.
Cursor cursor = checkpoints.load(jobId);

while (true) {
    Page<Row, Cursor> page = reader.readAfter(
        authorizedTenant, cursor, 100, 1_048_576L);

    if (page.items().isEmpty()) {
        checkpoints.markComplete(jobId);
        break;
    }

    String chunkOperationId = stableChunkId(
        jobId, cursor, page.nextCursor());

    WriteAck ack = writer.write(
        chunkOperationId, page.items());

    if (!ack.definitelyApplied()) {
        throw new UnknownWriteOutcomeException(chunkOperationId);
    }

    checkpoints.save(jobId, page.nextCursor());
    cursor = page.nextCursor();
}
```

Các type `Row`, `Cursor`, `stableChunkId`, `UnknownWriteOutcomeException` là abstraction/pseudocode để biểu diễn protocol; khi triển khai cần source reader thật, sink thật và checkpoint store có khả năng ghi bền.

### Những điều còn phải thêm trước production

- **Empty page không luôn bằng EOF** với Redis SCAN hoặc những API trả trang rỗng mà cursor chưa kết thúc. `Page` nên có field `endOfStream` hoặc cursor-state tương ứng; pseudo-loop trên **chỉ phù hợp khi nguồn cam kết page rỗng là EOF**.
- **Concurrent job ownership:** dùng lease/fencing token cho checkpoint writer hoặc một job coordinator để hai worker không cùng tiến checkpoint trái thứ tự.
- **Stable chunk identity:** nếu page boundaries thay đổi do source mutation, dùng operation/row IDs và phiên bản bền thay vì chỉ hash cặp cursor mơ hồ.
- **Partial ack:** một boolean `definitelyApplied` không đủ cho bulk API có partial successes; model production cần danh sách per-item outcomes và đối soát.
- **Cancellation:** khi supervisor hủy, phải đóng cursor và ngừng nhận trang mới; in-flight chunk có thể có outcome unknown.
- **Schema/version:** mọi record phải có tenant/business ID và version. Nếu không có, chiến lược dedup và reconciliation phải được thiết kế khác.
- **Byte budget:** `maxBytes` được enforce bằng encoded bytes hoặc upper bound, không chỉ truyền qua interface mà bỏ kiểm tra.
- **Job completion:** đọc đến hết snapshot chưa đồng nghĩa event stream incremental đã bắt kịp source hoặc mọi read model đã cutover.

## 17. Ước lượng bộ nhớ, thông lượng và giới hạn vận hành

Có thể dùng một mô hình đơn giản:

\[
M_{\text{working}} \approx
M_{\text{driver-prefetch}} +
M_{\text{mapper}} +
N_{\text{in-flight-chunks}} \times M_{\text{chunk}} +
M_{\text{sink-buffers}} +
M_{\text{serialization}} +
M_{\text{overhead}}
\]

Trong đó:

\[
M_{\text{chunk}} \lesssim
\min(
\text{maxRows} \times \text{estimatedRowBytes},
\text{maxChunkBytes}
)
\]

Dấu “\(\lesssim\)” ở đây mang nghĩa ước lượng chứ không phải upper bound JVM tuyệt đối. Object overhead, byte arrays trung gian, compression, GC và driver implementation khiến kích thước thực khác nhiều. Nếu field payload cực lớn, cần hard size checks và mục xử lý riêng.

### Bốn chỉ số phải đo cùng nhau

1. **Throughput:** records/s, chunks/s, bytes/s, theo tenant/partition group phù hợp.
2. **Resource:** JVM heap live set/GC, driver pool, server memory, DB CPU/disk/network.
3. **Reliability:** chunk retries, partial failures, unknown outcomes, cursor timeouts, checkpoint lag.
4. **Quality/integrity:** missing IDs, duplicate effects, version regressions, projection lag, checksum mismatch.

### Little's law và concurrency

Nếu trung bình một chunk mất 100 ms để target xác nhận, một worker tuần tự lý tưởng xử lý gần 10 chunks/s trước overhead. Tăng concurrency lên 2 có thể tăng throughput nếu target chưa bão hòa, nhưng cũng tăng buffers, contention và write-order hazards. Đừng tăng concurrency đến hàng trăm chỉ vì máy Java còn CPU; limit thực thường nằm ở partition hot, disk I/O, pool hoặc network.

### Admission control

Một service có 10 tenants lớn cùng chạy export cần **queue và giới hạn job concurrent**, không để mỗi request tự mở một cursor toàn collection. Có thể đặt per-tenant quota, global memory budget, max open cursors, max in-flight bytes, write rate limit và deadline. Nếu không còn capacity, trả trạng thái `QUEUED` hoặc lỗi quá tải có thể retry với backoff, không mở thêm nguồn vô hạn.

## 18. Kiểm thử: chứng minh không tăng bộ nhớ theo tổng dữ liệu

Một unit test chỉ kiểm tra `buffer(100)` trả list 100 phần tử chưa chứng minh job xử lý được 5 triệu items. Cần integration/load/fault tests với database phiên bản phù hợp, distribution row size và thực tế concurrency.

| Tình huống | Thiết lập | Oracle |
| --- | --- | --- |
| MongoDB cursor 10.000 records | `batchSize=200`, mapper chỉ scalar | Heap ổn định tương đối theo chunks, không có all-record list |
| Target bulk chunk 100 | Seed 350 records | Flush 3 lần ×100 và 1 lần ×50, không mất remainder |
| Một document cực lớn | 100 nhỏ + 1 record cận giới hạn | Byte budget chặn chunk quá lớn hoặc route riêng |
| Source cursor lỗi ở trang 3 | Fault injection network/driver | Không checkpoint các record chưa ACK |
| Sink timeout sau ghi | Drop response sau apply | UNKNOWN; replay theo stable ID không nhân dữ liệu |
| Unordered MongoDB partial failure | Một item lỗi validation, số còn lại hợp lệ | Không đánh dấu toàn chunk success; có per-item repair |
| Restart sau sink ACK trước checkpoint | Kill worker ở điểm nhạy cảm | Replay an toàn và cuối cùng đúng trạng thái |
| Restart trước sink ACK | Kill worker khi request in-flight | Đối soát, không skip chunk |
| Hai worker cùng job | Chạy đồng thời với cùng checkpoint | Lease/fencing hoặc xử lý trùng có kiểm soát |
| MongoDB document update trong scan | Source có record đổi version | Không hứa snapshot nếu chưa có; có incremental catch-up |
| Cassandra nhiều pages | Partition/bucket có >1 page | Chỉ giữ page hiện tại, xử lý lỗi fetch/retry |
| Redis SCAN duplicate | Mock/Redis quét key lặp | Không double side effects |
| Redis SCAN page rỗng | Cursor vẫn chưa finished | Không dừng sớm |
| Redis Cluster | Keys phân tán nhiều nodes | Không tưởng một cursor bao toàn cluster |
| Neo4j graph fan-out | Customer có 100.000 edges | Query LIMIT/plan, không RETURN collect(allPaths) |
| Reactive 2 in-flight writes | `flatMap(...,2)` | Không hơn 2 writers, không mất ordering nếu semantics yêu cầu |
| Reactive cancellation | Cancel lúc writer gửi chunk | Cleanup, UNKNOWN handling, không báo complete |
| Client HTTP disconnect | Ngắt response sau một phần export | Resume/checkpoint contract, không coi toàn bộ thành công |
| Cross-tenant data | Hai tenant có trùng business key | Filter + authorization, không lộ/ghi chéo |
| Source-to-target lag | MongoDB mới hơn Neo4j/Redis | Watermark và reconciliation phản ánh đúng |
| High concurrency | 10 tenants, nhiều jobs | Heap/GC/pool/sink latency trong ngân sách |

### Test nhỏ kiểm tra flush remainder

```text
Input: 253 records
chunkSize: 100

Expected flushes:
  chunk 1: records 1..100
  chunk 2: records 101..200
  chunk 3: records 201..253

Assert:
  Every record in exactly one intended chunk.
  Commit checkpoint advances only after ACK for each chunk.
  If chunk 2 fails, checkpoint must not advance to 253.
```

Bài test này phải phân biệt **số lượt gọi writer** với số writes thực tế đã commit. Một writer có thể bị gọi một lần nhưng target áp dụng một phần hoặc kết quả bị mất do timeout.

### PASS, FAIL, INCONCLUSIVE

- **PASS:** số bản ghi/phiên bản đúng sau đối soát, bộ nhớ và thời gian nằm trong ngân sách đã đo, lỗi partial/unknown được xử lý không làm sai invariant.
- **FAIL:** heap tăng theo N, mất remainder, checkpoint vượt qua chunk chưa ACK, cross-tenant leak, version cũ ghi đè mới, duplicate business effect ngoài hợp đồng.
- **INCONCLUSIVE:** không tạo được fault, không có ledger để biết commit, không có watermark/snapshot để xác minh source trong lúc dữ liệu thay đổi.

Không chạy full-scan, failover hoặc test write-throttling mạnh trên production dùng chung. Dùng môi trường test với dữ liệu đại diện và công cụ đo heap/GC/server metrics.

## 19. Checklist và runbook cho job đọc/ghi hàng loạt

Khi thiết kế hoặc xử lý một job đang chạy:

1. **Scope:** source, target, tenant, business IDs, phiên bản và quyền truy cập đã rõ chưa?
2. **Query shape:** có index/partition phù hợp, projection nhỏ, sort/cursor có thể tiếp tục không?
3. **Memory budgets:** max rows, max bytes, prefetch, active chunks và số job đồng thời?
4. **Resource lifecycle:** cursor/session/future/publisher được đóng khi complete/error/cancel?
5. **Sink semantics:** batch hỗ trợ gì (ordered/unordered, per-item error, transaction, retry)?
6. **Idempotency:** cùng chunk/event được phát lại có tạo record/side effect khác không?
7. **Checkpoint:** lưu sau ACK, có thể phân biệt complete vs pending vs unknown?
8. **Source changes:** snapshot, cutoff, change stream/outbox và version protocol được thiết kế chưa?
9. **Timeout:** kết quả write không nhận response được xử lý `UNKNOWN` hay bị ghi nhầm thành FAIL?
10. **Retry:** có jitter, max attempts/deadline, loại bỏ lỗi vĩnh viễn, rate limit?
11. **Observability:** có records read, records written, chunks pending, error codes, bytes, heap, GC, pool, lag?
12. **Security:** tenant lấy từ authentication, không log raw payload, không scan ngoài quyền?
13. **Recovery:** sau crash ở từng điểm nhạy cảm, có thể resume/replay và đối soát?
14. **Completion:** chỉ công bố hoàn thành sau khi quét hết tập đúng scope và các chunk đã được xác nhận, không chỉ khi source cursor kết thúc?

### Khi heap tăng bất thường

- Xem heap profile để xác định object bị giữ (`ArrayList<Document>`, `WriteModel`, `Record`, `Path`, byte arrays).
- Tìm `collectList()`, `into(new ArrayList<>())`, `Result.list()`, `collect(p)`, `groupingBy` và cache không giới hạn.
- Đo rows/bytes mỗi fetch và mỗi chunk; giảm concurrency/batch nếu cần, nhưng không chỉ tăng JVM heap.
- Kiểm tra server query plan, sorting, graph expansion, Cassandra partition size và Redis keyspace scan.
- Đọc lại pipeline để xác định source đang đẩy nhanh hơn sink và backpressure có thực sự được truyền không.
- Khi phát hiện đang ghi dở, dừng có kiểm soát và bảo toàn checkpoint; không xóa checkpoint để “chạy lại cho chắc” nếu đích không idempotent.

## 20. Bài tập tổng hợp: chuyển 5 triệu đơn hàng với Java và ba loại kho

Một nhóm Java xây dựng job tạo read model mới:

- **MongoDB** lưu `Orders` là nguồn chuẩn, mỗi đơn có `(tenantId, orderId, version)`.
- **Cassandra** giữ lịch sử event theo `(tenantId, bucket, eventId)`, được đọc theo partition và paging.
- **Redis** cache trạng thái `OrderStatus`, được làm ấm theo nhóm key có TTL.
- **Neo4j** lưu relationship `Order-[:PLACED_BY]->Customer`, được cập nhật bằng event có ID.
- Job backfill theo tenant, có thể xử lý 5 triệu orders; trung bình mỗi record sau projection 2 KiB nhưng P99 đạt 200 KiB.
- Process có heap 512 MiB, writer có giới hạn request payload và một số tenant có số records lớn bất thường.
- Worker có thể bị kill giữa flush và checkpoint, target có thể áp dụng một phần bulk request, source có thể nhận update trong lúc copy.

**Yêu cầu thực hành:**

1. Giải thích vì sao `find().into(all)`, `Flux.collectList()` và `Result.list()` không phù hợp nếu không có giới hạn tập kết quả.
2. Viết MongoDB `find(filter).projection(...).sort(...).batchSize(...).iterator()` với `try-with-resources`; phân tích tại sao cursor không phải snapshot.
3. Tạo một writer dùng `List<WriteModel>` tối đa 100 phần tử **và** byte budget, flush remainder khi EOF; so sánh `ordered(true)`/`ordered(false)` và các dạng partial failure.
4. Thiết kế checkpoint theo đúng key sort, tiến checkpoint chỉ sau sink ACK. Thử hai điểm crash: **sau ACK trước checkpoint** và **sau gửi trước ACK**.
5. Giải thích cách dùng version/idempotency key để event cũ không ghi đè dữ liệu mới hoặc tạo Neo4j relationships trùng.
6. Viết Reactor `Flux.buffer(100).concatMap(sink::writeIdempotent)`; giải thích khi nào đổi sang `flatMap(...,2)` làm sai thứ tự.
7. Dùng Cassandra `AsyncResultSet.currentPage()/fetchNextPage()` cho một partition, không gom tất cả pages vào List.
8. Dùng Redis `SCAN` thay `KEYS`; xử lý page rỗng, duplicate keys, TTL, Redis Cluster và `COUNT` chỉ là hint.
9. Với Neo4j, trả scalar `orderId`/`customerId` thay vì `collect(allPaths)`; kiểm tra `EXPLAIN` và giới hạn query.
10. Tính sơ bộ memory từ driver prefetch + max in-flight chunks + serialization; nêu lý do phải đo P99 row size.
11. Xây các tests cho record 200 KiB, mạng timeout giữa chunk, partial write, client cancel, 2 worker cạnh tranh và tenant isolation.
12. Đề xuất snapshot/backfill + incremental outbox/change stream và checkpoint per target khi dữ liệu nguồn liên tục thay đổi.
13. Thiết kế metrics throughput, heap/GC, partial errors, retries, projection lag và memory budgets; giải thích lúc nào dừng job thay vì tiếp tục gây tải.

### Gợi ý tự đối chiếu

- **Đường đọc:** query/filter/sort/index đúng access pattern, chỉ lấy field cần, dùng cursor hoặc keyset pages. Fetch size **không** giới hạn tổng records và không ngăn server sort/collect phình bộ nhớ.
- **Đường ghi:** gom chunks nhỏ theo số lượng **và kích thước byte**, giới hạn in-flight, bảo vệ idempotency/version. Bulk write không mặc nhiên all-or-nothing; đọc per-item outcomes/unknown.
- **Checkpoint:** sau ACK, stable source cursor/key, có ledger/replay khi mất response. Không nhảy qua chunk chưa rõ hoặc đánh dấu hoàn thành khi chỉ hết một trang nguồn.
- **Bộ nhớ:** không giữ `allRows`, `allIDs`, `allGraphPaths`; đo worst-case row, buffers và concurrency. Nếu cùng một dữ liệu phải xử lý nhiều bước, chuyển theo DTO nhỏ và release references sớm.
- **Cạnh tranh:** nhiều workers cần partition/lease/fencing hoặc target conditional writes; event version, source watermark và reconciliation ngăn projection lùi về bản cũ.
- **Đa kho:** MongoDB, Redis, Cassandra, Neo4j có consistency/transaction khác nhau; `Flux` hoặc vòng `for` không cấp ACID xuyên chúng.

**Điểm cần nhớ:** **đọc hoặc ghi theo luồng để giới hạn bộ nhớ** là một **hợp đồng end-to-end**: giới hạn tập query, rows và bytes mỗi lần fetch, số records/chunk, số chunks đang chạy, trạng thái đang giữ tại mapper/sink và vòng đời cursor/transaction. Không đánh đồng streaming với `list()` cuối đường, fetch size với total limit, batch với transaction, hay cancellation với rollback. Khi có retry, partial writes và dữ liệu thay đổi, checkpoint sau ACK kết hợp business ID/version/idempotency và đối soát mới giúp job lớn **có thể dừng, phục hồi và hoàn tất mà không sai dữ liệu**.

