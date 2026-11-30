# Tránh truy vấn lặp kiểu N+1 và gom thao tác khi có lợi

## 1. Một trang theo dõi vận đơn có thể vô tình gọi database hàng trăm lần

Giả sử Java API trả 100 vận đơn của một khách hàng. Mỗi vận đơn cần:
- Thông tin cơ bản trong MongoDB.
- Trạng thái theo thời gian thực được cache ở Redis.
- Sự kiện quét mới nhất trong Cassandra.
- Hub tiếp theo theo graph Neo4j.

Một cách viết dễ hiểu nhưng nguy hiểm:

```java
List<ShipmentDto> result = new ArrayList<>();

for (Shipment shipment : pageOfShipments) {
    String status = redis.getStatus(shipment.id());
    ScanEvent lastScan = cassandra.latest(shipment.id());
    String nextHub = neo4j.nextHub(shipment.id());

    result.add(new ShipmentDto(
        shipment.id(), status, lastScan, nextHub
    ));
}
```

Nếu lấy danh sách ban đầu mất **một** query, rồi mỗi bản ghi sinh ba queries phụ, số lần truy cập có thể lên tới:

\[
Q(N) = 1 + 3N
\]

Với `N=100`, tổng cộng **301 operations** từ một HTTP request. Độ trễ và tải tăng theo độ rộng trang dù bản thân mỗi query có vẻ nhanh. Khi lượng người dùng đồng thời tăng, hàng nghìn truy vấn nhỏ có thể làm cạn connection pools hoặc quá tải coordinator của kho NoSQL.

Bài **“Tránh truy vấn lặp kiểu N+1 và gom thao tác khi có lợi”** thuộc chương **Hiệu năng**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j; thực hành chọn driver, thiết kế đọc/ghi và đánh giá chỉ mục, consistency, transactions, mở rộng và xử lý lỗi.

**Mục tiêu học tập:**
1. Nhận diện N+1 trong service, mapper, GraphQL resolver, ORM-like repository và per-item writes.
2. Đo chi phí thực tế bằng query count, round-trip time (RTT), bytes, CPU, p95/p99 và connection pool pressure.
3. Giảm số truy cập qua **multi-get, keyset fetch, projection, precomputed read model, bounded parallelism và batching**.
4. Biết vì sao batching **không luôn tốt hơn**, đặc biệt với query không selective, key phân tán hoặc transaction lớn.
5. Viết Java ghép kết quả theo khóa, giữ thứ tự, xử lý duplicates, missing và tenant isolation.
6. Phân biệt `bulkWrite`, Redis `MGET`/pipelining, Cassandra `BATCH`/async fan-out, Neo4j `UNWIND`/`collect`.
7. Thiết kế timeout, retry, partial failure, idempotency, backpressure và benchmark trước khi tối ưu.
8. Tạo bài thực hành và tests chứng minh hệ thống đúng dữ liệu, không chỉ giảm query count.

**Nguyên tắc xuyên suốt:** tránh N+1 là tối ưu **access pattern và chi phí đầu-cuối**, không chỉ ghép càng nhiều câu lệnh vào một request càng tốt.

## 2. Định nghĩa chính xác N+1 và các biến thể

N+1 xảy ra khi thao tác lấy một tập `N` phần tử lại kích hoạt `N` lần truy cập bổ sung theo từng phần tử, thường nằm sâu trong mapper, callback hoặc repository.

```mermaid
flowchart TD
    A[HTTP GET list of 100 shipments] --> B[MongoDB find 100 shipments]
    B --> C{for each shipment}
    C --> D[Redis GET status]
    C --> E[Cassandra SELECT latest scan]
    C --> F[Neo4j lookup next hub]
    D --> G[Assemble ShipmentDto]
    E --> G
    F --> G
    G --> H[HTTP response]
```

Một số biến thể:

| Mẫu | Triệu chứng | Thường gặp ở |
| --- | --- | --- |
| **Read hydration N+1** | Lấy list IDs, rồi `findById` từng ID | MongoDB, Redis, Neo4j |
| **Nested resolver N+1** | Mỗi field resolver gọi DB riêng | GraphQL, REST mappers |
| **Write N+1** | `save()` hoặc `updateOne()` tuần tự trong vòng lặp | Migrations, backfill, import |
| **Nested graph N+1** | Đọc nodes rồi query neighbors từng node | Neo4j graph endpoints |
| **Partition fan-out** | Query từng Cassandra partition để trả một trang chung | Cassandra, wide-column |
| **Cache lookup N+1** | `GET` từng key dù có `MGET` hoặc pipeline | Redis |
| **Duplicate-key amplification** | Cùng ID xuất hiện 100 lần gây 100 queries giống hệt | Mọi loại kho |
| **Hidden lazy loading** | Truy cập thuộc tính làm phát sinh I/O mà caller không thấy | Mapper, persistence wrappers |
| **Recursive N+1** | Một query cha tạo N query con, rồi mỗi con sinh M query nữa | Graph/recursive service |

Một request có thể có **nhiều tầng N+1**. Nếu mỗi shipment có 20 line items và service query SKU cho từng item, tổng có thể là `1 + N + N × 20` thay vì một vài phép lookup theo lô.

### 2.1. N+1 không phải mọi trường hợp có N queries

Có workload phải đọc **N partitions độc lập** vì Cassandra partition model không hỗ trợ gộp thành một query tốt. Khi đó mục tiêu có thể là **bounded asynchronous concurrency** thay vì một `IN` khổng lồ. Không gọi mọi fan-out hợp lệ là lỗi cần xóa bằng bất cứ giá nào.

N+1 đáng chú ý khi:
- Truy vấn lặp phát sinh **từ cấu trúc vòng lặp của ứng dụng** thay vì một nhu cầu nghiệp vụ được đo.
- Có cách lấy/gom phù hợp mà giữ đúng semantics.
- Số queries tăng cùng kích thước input và đang đóng góp lớn vào latency/tải.
- Batch/prefetch/read model có thể giảm RTT/connection overhead **mà không tạo chi phí khác lớn hơn**.

### 2.2. Chuyển từ tuần tự sang song song chưa làm mất N+1

```text
Sequential:
GET key1 -> wait -> GET key2 -> wait -> ... -> GET key100

Parallel:
launch 100 GET calls at once -> await all
```

Mô hình song song có thể giảm **latency của một request**, nhưng vẫn là 100 commands, 100 kết quả và có thể 100 in-flight operations. Nếu 500 HTTP requests cùng lúc, ta có thể tạo **50.000 operations** và làm backend nghẽn.

Giải pháp đúng phụ thuộc việc có multi-key command hợp lệ, phân vùng/slot, index, giới hạn concurrent work và tính nhất quán mong muốn.

## 3. Mô hình chi phí: giảm round-trip không có nghĩa tối ưu tuyệt đối

Tạm mô hình một lời gọi tới DB:

\[
T_{\text{call}} \approx T_{\text{RTT}} + T_{\text{server}} + T_{\text{transfer}} + T_{\text{client}}
\]

Nếu `N` queries chạy tuần tự và có một query danh sách ban đầu:

\[
T_{\text{sequential}} \approx T_{\text{initial}} + \sum_{i=1}^{N} T_i
\]

Nếu có thể thực hiện một multi-get hợp lệ:

\[
T_{\text{batch}} \approx T_{\text{RTT}} + T_{\text{server-batch}} + T_{\text{transfer-all}} + T_{\text{decode-all}}
\]

Lợi ích khi batching cao nếu **RTT/overhead per request lớn so với xử lý server**, và số phần tử đủ vừa để server xử lý hiệu quả. Nhưng nếu batch làm tăng `T_server-batch`, transfer/JSON/GC hoặc gây lock contention, `T_batch` có thể lớn hơn cách cũ.

### 3.1. Ví dụ tính toán minh họa, không phải benchmark

Giả định RTT cố định `4 ms` và phần CPU/DB mỗi key `0,2 ms`:

| Phương án | Ước lượng lý tưởng hóa |
| --- | --- |
| 100 GET tuần tự | `100 × (4 + 0,2) = 420 ms` |
| 1 MGET 100 keys | `4 + 100 × 0,2 = 24 ms` |
| 100 GET song song, concurrency 10 | Ít nhất khoảng `10 × 4,2 = 42 ms` nếu đủ capacity |
| MGET rất lớn, server 100.000 keys | Có thể tăng CPU, memory, response bytes và tail latency; chưa thể suy từ phép tính trên |

Đây là mô hình đơn giản để hiểu cơ chế, **không được xem là số đo của MongoDB/Redis/Cassandra/Neo4j**. Các yếu tố thực tế gồm serialization, packet size, network jitter, disk cache, server queue, node distribution và in-flight contention.

### 3.2. Ba đại lượng không nên nhầm lẫn

- **Latency**: thời gian một request hoặc một DB operation hoàn tất (đặc biệt p95/p99).
- **Throughput**: số requests hoặc items xử lý mỗi giây dưới một mức tải.
- **Efficiency**: CPU/IO/heap/network/connection cost cho mỗi operation/business transaction.

Một thay đổi có thể giảm latency của một HTTP request nhưng **giảm throughput toàn hệ** vì đồng thời bắn nhiều queries. Đánh giá cả ba, kèm error rate và correctness.

### 3.3. Query count là tín hiệu, không phải mục tiêu duy nhất

Một `JOIN/$lookup` hoặc `UNWIND` quét quá nhiều dữ liệu có thể tốn hơn 100 queries có index. Giảm query count từ 101 còn 1 mà tăng p99 từ 100ms lên 1.500ms **không phải thành công**.

## 4. Phát hiện N+1 từ traces và metrics

Một trace hợp lý:

```text
HTTP GET /shipments?limit=100
  MongoDB find tenant=SHOP-A limit=100             12 ms
  Redis GET status:S-1                               4 ms
  Cassandra SELECT latest scan S-1                   7 ms
  Neo4j MATCH next hub S-1                           9 ms
  Redis GET status:S-2                               5 ms
  Cassandra SELECT latest scan S-2                   8 ms
  Neo4j MATCH next hub S-2                          10 ms
  ...
  300 child storage spans
```

Cần gắn `requestId` / trace context an toàn để đếm queries per HTTP request, không log nguyên dữ liệu cá nhân hoặc secrets trong span attributes.

| Metric | Giúp phát hiện gì? |
| --- | --- |
| `db_calls_per_request` | N+1 trực tiếp; phân phối p50/p95/max |
| `db_calls_by_operation` | Loại query lặp nhiều nhất |
| `db_unique_keys_per_request` | Có duplicate keys có thể dedup không? |
| `db_batch_keys_requested/returned` | Hiệu quả batch và số missing |
| `db_batch_bytes` | Request/response có quá lớn? |
| `db_read_amplification` | Rows examined/returned, bytes scanned/returned |
| `db_connection_pool_in_use/wait` | Có saturation vì fan-out không? |
| `db_query_latency_p95/p99` | Tail latency tăng do batch? |
| `request_latency_p95/p99` | Ảnh hưởng lên người dùng |
| `db_errors/timeouts/retries` | Mức độ thất bại khi tải tăng |
| `JVM heap/GC/event_loop_blocking` | Tổn phí memory/thực thi |
| `cache_hit/miss/eviction` | Lookup nào nên cache? |
| `partition_hotspot/throttling` | Gom vào một partition/hub quá tải |

Một truy vấn lặp **cùng fingerprint** nhiều lần trong một trace, khác tham số ID, là dấu hiệu mạnh của N+1. Nhưng fingerprint có thể chứa tên collection/table/cypher và không được ghi raw query có PII hoặc parameters nhạy cảm.

### 4.1. Làm rõ ngưỡng theo use case

Ví dụ: endpoint list tối đa 100 shipments có budget `<= 5 nhóm storage operations` trong đường bình thường; không phải hard rule cho mọi endpoint. Với Cassandra cần nhiều partitions, budget có thể là `<= 100 async reads nhưng concurrency <= 16`; khi đó phải đo bottleneck và cân nhắc read model.

Đặt ngưỡng theo API và workload, không áp một con số chung “tối đa ba query” cho mọi kho.

## 5. Chiến lược xử lý N+1 theo thứ tự ưu tiên

1. **Giảm nhu cầu dữ liệu**: API chỉ fetch những fields thật sự cần, không hydrate mọi relation.
2. **Đổi read model**: denormalize/document embed/materialized projection theo access pattern nếu có thể giữ được độ mới và quản lý updates.
3. **Gom keys**: dedup IDs rồi đọc qua multi-get, filter `$in`, UNWIND/collect hoặc batch loader tương ứng.
4. **Giảm round-trip**: pipeline lệnh độc lập, không làm nó thành transaction nếu không có.
5. **Bound fan-out khi không thể batch**: Cassandra partitions khác nhau, graph queries đặc thù; giới hạn concurrency, timeout và queue.
6. **Cache request-scope/hot data**: tránh lặp cùng key; có invalidation/TTL/tenant isolation.
7. **Đổi endpoint**: pagination/cursor, stream events hoặc thêm read index khi đòi tập quá lớn.
8. **Benchmark và kiểm chứng**: query plan, CPU, p99, memory và lỗi trước/sau thay đổi.

| Kiểu nhu cầu | Công cụ ưu tiên | Không nên tự động dùng |
| --- | --- | --- |
| N Mongo documents theo IDs | `$in` trên indexed key + projection hoặc bulk read trong slices | Một `$in` chứa hàng trăm nghìn IDs |
| N Redis string keys cùng slot | `MGET`, có thể `HMGET` trong một hash | `KEYS *` trên production |
| N Redis commands độc lập | Pipeline theo batch hữu hạn | Xem pipeline là atomic transaction |
| N Cassandra partitions | Bounded async reads/token-aware driver | Một logged `BATCH` khổng lồ để tăng tốc |
| N Neo4j nodes/relationships | Một `MATCH WHERE id IN` hoặc `UNWIND $rows` có index | Hàng nghìn query theo từng node |
| N nested GraphQL resolvers | Request-scoped DataLoader/bulk endpoint | Cache toàn cục không scope tenant |
| N writes cùng collection | MongoDB `bulkWrite` có giới hạn và error mapping | Giả định mọi ops atomic một lần |
| Large ETL | Chunk/page/cursor + checkpoint & idempotency | `collectList()` toàn bộ vào RAM |

## 6. Gom lookup phải giữ đúng identity, thứ tự, missing và isolation

Sau khi thay `N` calls bằng một bulk lookup, một lỗi hay gặp là **ghép nhầm kết quả**. Database thường **không bảo đảm trả theo thứ tự IDs đầu vào**, trừ khi API nói rõ hoặc ta chủ động sắp xếp.

Giả sử list yêu cầu `[S-1, S-2, S-1, S-3]`:
- Dedup để đọc `[S-1, S-2, S-3]` một lần.
- Map kết quả theo `shipmentId` (và `tenantId`).
- Duy trì thứ tự/duplicates trong response đầu ra nếu contract cần.
- Xử lý `S-2` missing theo domain policy.
- Không dùng giá trị trả của tenant khác dù trùng `shipmentId`.

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

record Shipment(
    String tenantId,
    String shipmentId,
    String status
) {}

interface BulkShipmentReader {
    // Returns matching shipments for the authenticated tenant.
    // Does not promise ordering; must have bounded input.
    List<Shipment> findByIds(
        String authenticatedTenantId,
        List<String> ids
    );
}

final class OrderedHydration {
    static List<Shipment> loadPreservingInputOrder(
        BulkShipmentReader reader,
        String tenantId,
        List<String> requestedIds
    ) {
        if (requestedIds == null
            || requestedIds.size() > 100) {
            throw new IllegalArgumentException("too many IDs");
        }

        Set<String> distinct = new LinkedHashSet<>();
        for (String id : requestedIds) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("invalid ID");
            }
            distinct.add(id);
        }

        if (distinct.isEmpty()) {
            return List.of();
        }

        List<Shipment> rows = reader.findByIds(
            tenantId, List.copyOf(distinct)
        );

        Map<String, Shipment> byId = rows.stream()
            .peek(row -> {
                if (!tenantId.equals(row.tenantId())
                    || !distinct.contains(row.shipmentId())) {
                    throw new SecurityException(
                        "Unexpected tenant or ID in result"
                    );
                }
            })
            .collect(Collectors.toMap(
                Shipment::shipmentId,
                Function.identity(),
                (first, second) -> {
                    throw new IllegalStateException(
                        "Duplicate source key"
                    );
                }
            ));

        List<Shipment> ordered = new ArrayList<>();
        for (String id : requestedIds) {
            Shipment row = byId.get(id);
            if (row != null) {
                ordered.add(row);
            }
        }
        return List.copyOf(ordered);
    }
}
```

**Hợp đồng trong ví dụ:** IDs không có kết quả được **bỏ qua**. Một API khác có thể phải trả `List<Optional<Shipment>>` cùng chiều dài input hoặc lỗi 404; cần chọn có chủ ý. Không âm thầm gán `status="UNKNOWN"` cho một lỗi database timeout.

### 6.1. Không gom key trùng namespace nếu tenant khác nhau

Nếu shipment ID chỉ unique trong tenant, khóa cache/batch phải là `(tenantId, shipmentId)`, không chỉ `shipmentId`. Một cache/DataLoader dùng chung toàn hệ và key chỉ theo ID có nguy cơ trả dữ liệu tenant A cho tenant B.

### 6.2. Kích thước batch phải có mức chặn

Từ `100` IDs đi lên `10.000` hoặc `1.000.000`, nên **chia slices** theo số keys, bytes và response budget. Một bulk call quá lớn có thể vượt giới hạn BSON/RESP/request payload, timeouts hoặc GC. API nào nhận list IDs từ client phải validate số phần tử **trước** khi tạo batch.


## 7. MongoDB: dùng `$in` trên khóa có index thay vì `findById` trong vòng lặp

Giả sử cần trạng thái của 100 vận đơn. Một truy vấn có thể nhận tập IDs:

```javascript
db.shipments.find(
  {
    tenantId: "SHOP-A",
    shipmentId: { $in: ["S-101", "S-102", "S-103"] }
  },
  {
    _id: 0,
    tenantId: 1,
    shipmentId: 1,
    status: 1,
    sourceVersion: 1
  }
);
```

Index gợi ý cho mẫu này:

```javascript
db.shipments.createIndex(
  { tenantId: 1, shipmentId: 1 },
  { unique: true }
);
```

Một lệnh `$in` có thể thay cho 100 lần `findOne`, nhưng không tự bảo đảm nhanh nếu không có index phù hợp, nếu tập IDs quá lớn, hoặc phải đọc toàn document. Dùng `explain("executionStats")` để đo `totalKeysExamined`, `totalDocsExamined`, index/collection scan, số docs trả và latency.

### 7.1. Java MongoDB sync driver: đọc theo danh sách có giới hạn

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import org.bson.Document;

final class MongoBulkShipmentReader {
    private final MongoCollection<Document> collection;

    MongoBulkShipmentReader(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    List<Document> findByIds(
        String authenticatedTenantId,
        Collection<String> ids
    ) {
        if (ids == null || ids.size() > 200) {
            throw new IllegalArgumentException("too many IDs");
        }

        List<String> distinct = List.copyOf(
            new LinkedHashSet<>(ids)
        );
        if (distinct.isEmpty()) {
            return List.of();
        }

        return collection.find(Filters.and(
                Filters.eq("tenantId", authenticatedTenantId),
                Filters.in("shipmentId", distinct)
            ))
            .projection(Projections.fields(
                Projections.include(
                    "tenantId", "shipmentId",
                    "status", "sourceVersion"
                ),
                Projections.excludeId()
            ))
            .into(new ArrayList<>());
    }
}
```

**Lưu ý:**
- Phải validate tất cả IDs khác `null` trước `List.copyOf` và trước khi gọi DB; ví dụ này tập trung vào hạn mức và driver API.
- Lấy tenant từ authentication context đã xác minh; không dùng raw user input làm quyền truy cập.
- Thứ tự response của `$in` **không cam kết** trùng input; cần map theo ID như phần 6.
- Một `$in` rất lớn vẫn tiêu tốn BSON bytes, parse/planning/query memory và response bandwidth; chia thành nhiều slices khi vượt request budget.
- Sử dụng projection chỉ lấy fields cần thiết; có thể đạt covered query khi tất cả conditions/returned fields được index phù hợp.
- Không đồng nhất `empty result` với timeout/authorization failure.
- `MongoCollection` và `MongoClient` nên được quản lý vòng đời ở cấp ứng dụng, tránh khởi tạo client cho từng item.

### 7.2. `$lookup` giúp gom nhưng vẫn có thể tạo fan-out nặng trên server

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A", status: "ACTIVE" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 50 },
  {
    $lookup: {
      from: "tracking_latest",
      let: { tid: "$tenantId", sid: "$shipmentId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$tid"] },
                { $eq: ["$shipmentId", "$$sid"] }
              ]
            }
          }
        },
        { $project: { _id: 0, status: 1 } }
      ],
      as: "tracking"
    }
  }
]);
```

`$lookup` đưa công việc join về server, **không làm phép join miễn phí**. Phải đo explain plan, index ở foreign collection, số lookup candidates, chi phí memory/sharding và độ phình kết quả. Giới hạn page trước lookup khi semantics cho phép.

Nếu chỉ cần event mới nhất nhưng một shipment có hàng triệu events, tránh lookup tất cả rồi `get(0)` trong Java. Cân nhắc pipeline sort/limit được index hỗ trợ hoặc tạo projection `tracking_latest` cập nhật bằng CDC.

### 7.3. Batching không tạo distributed snapshot

Gom 100 MongoDB reads thành một `$in` vẫn cần read concern/transaction phù hợp khi business yêu cầu. Ghép kết quả với Redis/Cassandra/Neo4j là các reads khác thời điểm; không tạo transaction cross-store bằng cách gọi song song hoặc gom IDs. Có thể dùng sourceVersion, watermark và reconciliation nếu response chấp nhận eventual consistency.


## 8. MongoDB `bulkWrite`: giảm round-trip khi các lệnh ghi có thể gom

Một vòng lặp ghi từng event thường tạo nhiều requests:

```java
for (EventInput event : events) {
    collection.insertOne(toDocument(event));
}
```

Với **immutable event records** có deterministic IDs, có thể gom thành bounded bulk:

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

record EventInput(
    String eventId,
    String tenantId,
    String status
) {}

final class MongoEventBulkWriter {
    private final MongoCollection<Document> collection;

    MongoEventBulkWriter(
        MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    void writeChunk(List<EventInput> events) {
        if (events == null || events.size() > 500) {
            throw new IllegalArgumentException(
                "chunk too large"
            );
        }
        if (events.isEmpty()) {
            return;
        }

        List<WriteModel<Document>> ops = new ArrayList<>();
        for (EventInput event : events) {
            // Immutable insert-if-absent example.
            // Ensure _id is unique within the relevant namespace.
            Document onInsert = new Document()
                .append("tenantId", event.tenantId())
                .append("status", event.status());

            ops.add(new UpdateOneModel<>(
                Filters.eq("_id", event.eventId()),
                new Document("$setOnInsert", onInsert),
                new UpdateOptions().upsert(true)
            ));
        }

        collection.bulkWrite(
            ops,
            new BulkWriteOptions().ordered(false)
        );
    }
}
```

Ví dụ chỉ phù hợp với **insert-if-absent cho event bất biến**; không dùng để “cập nhật trạng thái mới nhất” mà bỏ qua `sourceVersion`, và không dùng một eventId có thể trùng giữa tenants nếu dữ liệu nằm chung collection. `matchedCount` trên record có cùng ID nhưng payload khác có thể che corruption; hệ thống cần kiểm tra conflict theo payload/version khi contract yêu cầu.

### 8.1. Ordered và unordered không giống nhau

| Chế độ | Khi lệnh lỗi | Khi nên dùng |
| --- | --- | --- |
| `ordered(true)` (mặc định) | Dừng các operations phía sau theo hợp đồng khi gặp write error | Có sự phụ thuộc thứ tự |
| `ordered(false)` | Tiếp tục các operations hợp lệ; server có thể reorder/chạy song song | Các operations độc lập, có idempotency |
| Bulk trong transaction hỗ trợ | Có transaction semantics theo backend/phiên bản | Cần atomicity đã được đo chi phí và giới hạn |

**`bulkWrite` không mặc nhiên là transaction atomic của toàn batch**. Nếu unordered có partial error, một phần đã commit, một phần chưa. Một retry toàn chunk có thể tạo double effects nếu dùng `$inc`, push events hoặc gửi external notification.

MongoDB có giới hạn `maxWriteBatchSize`, request BSON bytes và driver splitting; mức tối đa của server **không phải** cỡ chunk khuyến nghị cho mọi ứng dụng. Thường bắt đầu với batch vừa đủ theo bytes/latency rồi benchmark.

### 8.2. Không để unordered thay thứ tự nghiệp vụ

```text
Operation 1: SET shipment.status=IN_TRANSIT
Operation 2: SET shipment.status=DELIVERED
```

Nếu operations có thể reorder, status có thể bị ghi lùi. Dùng conditional version predicate/atomic update hoặc serialize theo entity khi cần. Nếu update status từ cùng event version cần idempotency key và last-applied state, `bulkWrite` chỉ là cách gửi commands.

### 8.3. Phải xử lý cả write errors và write-concern errors

Một bulk có thể trả lỗi ở operation cụ thể hoặc lỗi write concern/failover. Mạng mất ACK sau khi server commit khiến outcome **chưa xác định**. Với ETL resumable, chỉ checkpoint qua **contiguous prefix** có effect đã xác nhận; với unordered bulk có lỗ hổng ở E453 nhưng E454 đã commit, checkpoint không được nhảy qua E453.

Chọn ordered hay unordered theo correctness và latency, không dựa đơn thuần vào benchmark cao nhất.


## 9. Redis: `MGET`, `HMGET` và pipelining không cùng semantics

Một màn hình cần 100 statuses nếu dùng 100 `GET` tuần tự sẽ mất rất nhiều RTT. Redis hỗ trợ các phương pháp khác nhau:

| Nhu cầu | Giải pháp | Lưu ý |
| --- | --- | --- |
| N string keys | `MGET key1 ... keyN` | Trả giá trị đúng thứ tự input, `nil` cho missing |
| N fields của **một hash** | `HMGET hash field1 ... fieldN` | Không dùng HMGET lấy 100 hashes khác nhau |
| N commands khác loại/độc lập | Pipelining hữu hạn | Giảm RTT, **không tự atomic** |
| Nhóm commands cần ngăn xen lệnh khách khác | `MULTI/EXEC` hoặc Lua khi phù hợp | Transaction semantics và cluster slot riêng |
| N keys ở Redis Cluster | Same-slot `MGET` hoặc client scatter/gather có giới hạn | `CROSSSLOT` cho multi-key cross-slot |
| Quét keyspace để audit | `SCAN` theo cursor | Không phải snapshot, có thể trùng key |

### 9.1. `MGET` giữ vị trí, nhưng nil là một phần kết quả

```redis
SET tracking:{SHOP-A}:S-101 DELIVERED
SET tracking:{SHOP-A}:S-103 IN_TRANSIT
MGET tracking:{SHOP-A}:S-101 tracking:{SHOP-A}:S-102 tracking:{SHOP-A}:S-103
```

Kết quả có ba vị trí theo thứ tự yêu cầu:

```text
["DELIVERED", nil, "IN_TRANSIT"]
```

Không lọc `nil` rồi zip các values vào danh sách IDs theo index: làm vậy gán `IN_TRANSIT` của S-103 cho S-102. Trong Java client thường có API trả values theo key order hoặc `KeyValue` pairs; cần đối chiếu driver release và xử lý missing đúng.

`MGET` là lệnh multi-key thực hiện tại Redis server, khác việc gửi 100 lệnh `GET` trong pipeline. Redis Cluster thông thường yêu cầu multi-key command ở **cùng hash slot**. Hash tag `{SHOP-A}` giúp các keys vào cùng slot nhưng có thể tạo **hot slot** cho tenant lớn; không “dồn mọi key cùng tenant vào slot” nếu đo được hotspot nghiêm trọng.

### 9.2. Pipelining giảm round-trip, không phải transaction

```text
Không pipeline:
client GET A -> wait -> GET B -> wait -> GET C -> wait

Pipeline:
client GET A
client GET B
client GET C
server replies in order, client consumes replies
```

Pipelining gửi nhiều commands mà không phải chờ reply từng lệnh. Nó giúp giảm chi phí mạng và socket, nhưng:
- Không tự cung cấp atomicity hay rollback nếu command thứ hai lỗi.
- Một pipeline 1.000.000 commands có thể làm Redis và client giữ rất nhiều replies/buffer memory.
- Redis Cluster có routing theo hash slot; pipeline raw tới một connection không tự fan-out đúng mọi nodes.
- Khi network mất giữa pipeline, **không được suy toàn bộ lệnh chưa thực hiện**.
- Lệnh `INCR` replay không idempotent như `SET` cùng dữ liệu/version.

Trong ứng dụng Java, chọn bounded pipeline batch và đo `p95 latency`, bytes, server memory, blocked clients, connection pool và errors. Nếu cần atomic state mutation, dùng transaction/script đúng contract và đọc kỹ cluster/TTL semantics thay vì bật pipeline.

### 9.3. Cache miss không giống backend error

Nếu Redis là cache optional:
- `MGET` trả `nil` cho 3 trong 100 keys: chỉ fallback authoritative DB cho 3 keys, không fetch lại 100.
- Redis timeout: không tự gán tất cả 100 key là missing; phải phân loại lỗi và áp degraded-mode policy.
- Một entry có `sourceVersion` thấp hơn yêu cầu: reject/refill theo read-your-writes policy.
- Với TTL/eviction, cache miss có thể hoàn toàn bình thường.
- Không dùng Redis `KEYS *` để lấy hàng nghìn keys phục vụ một request realtime.

### 9.4. Redis Cluster: nhóm theo slot khi có ích

Với multi-key same-slot commands, có thể đặt hash tags trên các keys có **quan hệ nghiệp vụ mạnh** như `tracking:{S-101}:status` và `tracking:{S-101}:eta`; chúng nằm cùng slot, còn các shipment khác có thể nằm ở slot khác.

Nếu endpoint cần 100 shipments khác nhau, dùng cluster-aware client để nhóm commands theo node/slot và pipelining có giới hạn. Không ép toàn bộ tenant về một hot slot chỉ để dùng một `MGET`.


## 10. Cassandra: nhiều partitions thường cần async fan-out có giới hạn, không phải `BATCH` khổng lồ

Cassandra được thiết kế quanh **partition key và mẫu truy vấn định trước**. Giả sử mỗi shipment có partition riêng:

```sql
CREATE TABLE latest_scan_by_shipment (
    tenant_id text,
    shipment_id text,
    event_id text,
    status_code text,
    PRIMARY KEY ((tenant_id, shipment_id))
);
```

Truy vấn một shipment rất đơn giản:

```sql
SELECT event_id, status_code
FROM latest_scan_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?;
```

Nếu HTTP request cần trạng thái của 100 shipments, thực tế có thể phải đọc **100 partitions**. Cố chuyển thành một `IN` lớn trên partition keys hoặc một CQL `BATCH` nhiều partition chưa chắc tốt hơn. CQL `BATCH` là nhóm **mutations**, không phải lệnh gom nhiều SELECT; các logged batches xuyên nhiều partitions có coordination/batchlog overhead và thường không nên dùng làm mẹo tăng throughput.

### 10.1. Một ứng dụng có thể cải thiện read pattern thay vì gom queries

- Nếu UI thường lấy events **theo một shipment**, partition theo `(tenantId, shipmentId)` là hợp lý.
- Nếu UI thường lấy 100 shipments trong một tenant cùng lúc, cân nhắc read model khác (ví dụ projection theo page/group) với giới hạn partition size/hotspot và khả năng cập nhật.
- Không tạo một mega-partition tenant với hàng triệu shipments chỉ để một `SELECT` phục vụ trang list.
- Với query nhiều partitions nhưng mỗi query có partition key đầy đủ, dùng **bounded asynchronous reads**, theo dõi pool saturation và coordinator distribution.
- Nếu cần danh sách per-tenant, phân trang danh sách từ một nguồn/index phù hợp trước, rồi chỉ lookup các partitions tương ứng **với page đã chốt**.

### 10.2. Java Cassandra Driver 4.x: một cửa sổ tối đa 16 concurrent reads

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

record ShipmentKey(String tenantId, String shipmentId) {}

record LastScan(String eventId, String statusCode) {}

final class CassandraLatestScanReader {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraLatestScanReader(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            SELECT event_id, status_code
            FROM latest_scan_by_shipment
            WHERE tenant_id = ?
              AND shipment_id = ?
            """);
    }

    CompletionStage<List<Optional<LastScan>>> readWindow(
        List<ShipmentKey> keys
    ) {
        if (keys == null || keys.size() > 16) {
            throw new IllegalArgumentException(
                "max 16 partitions per window"
            );
        }
        List<CompletableFuture<Optional<LastScan>>> futures =
            new ArrayList<>();

        for (ShipmentKey key : keys) {
            BoundStatement bound = statement.bind(
                key.tenantId(), key.shipmentId()
            );

            CompletableFuture<Optional<LastScan>> one =
                session.executeAsync(bound)
                    .thenApply(result -> {
                        Row row = result.one();
                        return row == null
                            ? Optional.<LastScan>empty()
                            : Optional.of(new LastScan(
                                row.getString("event_id"),
                                row.getString("status_code")
                            ));
                    })
                    .toCompletableFuture();

            futures.add(one);
        }

        CompletableFuture<Void> all =
            CompletableFuture.allOf(
                futures.toArray(new CompletableFuture[0])
            );

        return all.thenApply(ignored ->
            futures.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }
}
```

**Điều code minh họa:** tối đa 16 async reads trong **một lần gọi `readWindow`**, giữ thứ tự theo `keys` nhờ danh sách futures, biểu diễn missing bằng `Optional.empty`; không block thread caller trong lúc đợi I/O.

**Giới hạn phải xử lý ở tầng ứng dụng:** 100 keys phải được chia thành nhiều windows, thực thi theo quota toàn hệ; nếu 1.000 HTTP requests đồng thời gọi `readWindow(16)`, tổng requests có thể là 16.000. Cần bulkhead/semaphore/inflight budget **toàn service**, driver pooling và backpressure. `allOf` giữ 16 kết quả trong memory và lỗi một inner stage làm stage tổng lỗi; phải xác định partial-result policy.

Đừng làm parse/CPU-heavy trong `thenApply` chạy trên driver I/O threads; dùng executor phù hợp nếu mapping tốn CPU. `CqlSession` được tái sử dụng theo cluster và đóng khi ứng dụng shutdown, không tạo per row.

### 10.3. Cassandra `BATCH` không dành để tối ưu mọi write

```sql
BEGIN BATCH
  INSERT INTO scan_events_by_shipment (
      tenant_id, shipment_id, sequence_no, event_id
  ) VALUES ('SHOP-A', 'S-101', 1, 'E1');
  INSERT INTO scan_events_by_shipment (
      tenant_id, shipment_id, sequence_no, event_id
  ) VALUES ('SHOP-A', 'S-102', 1, 'E2');
APPLY BATCH;
```

Nếu S-101 và S-102 là các partitions khác nhau, logged batch thêm overhead coordinator/batchlog. Cassandra docs nhấn mạnh **multiple-partition BATCH thường là performance anti-pattern** khi mục tiêu chỉ là throughput; thường tốt hơn gửi prepared async statements tới partitions khác nhau với giới hạn concurrency.

BATCH cùng partition có thể hợp lý khi cần **nhóm mutations liên quan** với isolation semantics theo Cassandra. Nhưng không suy từ tên `BATCH` thành SQL transaction có arbitrary read-before-write hoặc rollback đa partition. Unlogged batch cross-partition có thể có partial effects khi lỗi.

### 10.4. Paging là một vấn đề khác batch fan-out

`AsyncResultSet.currentPage()` chỉ cung cấp rows của trang hiện tại; `fetchNextPage()` tải trang tiếp theo một cách bất đồng bộ. Tăng page size không làm N+1 biến mất nếu vẫn truy vấn 100 partitions. Với một partition có triệu events, paging tránh materialize tất cả; với 100 partitions, bounded async scatter mới trực tiếp giải quyết fan-out latency.

## 11. Neo4j: `UNWIND`, parameterized lookup và trả đủ thông tin trong một query

Một mã Java lặp qua 100 shipments rồi thực thi `MATCH (s)-[:CURRENT_AT]->(h)` cho từng ID có thể tạo N+1. Trong Neo4j, gom danh sách IDs vào một truy vấn Cypher giúp giảm round trips.

### 11.1. Đọc nhiều nodes và relationships theo input request

Giả định `:ShipmentProjection` có unique key trên `(tenantId, shipmentId)` và `:Hub` có identity rõ:

```cypher
UNWIND $requests AS req
OPTIONAL MATCH (s:ShipmentProjection {
    tenantId: $tenantId,
    shipmentId: req.shipmentId
})
OPTIONAL MATCH (s)-[:CURRENT_AT]->(h:Hub)
RETURN
    req.position AS position,
    req.shipmentId AS shipmentId,
    s.status AS status,
    collect(DISTINCT h.hubId) AS hubIds
ORDER BY position;
```

`$requests` có dạng:

```json
[
  { "position": 0, "shipmentId": "S-101" },
  { "position": 1, "shipmentId": "S-102" },
  { "position": 2, "shipmentId": "S-101" }
]
```

Một số lưu ý:
- `UNWIND` tạo rows từ danh sách, giảm số **truy vấn client-server**, không bảo đảm số DB lookups nội bộ giảm tương ứng.
- `OPTIONAL MATCH` giữ vị trí của IDs không tồn tại, `status=null` khi không có node (nếu query có kết quả theo contract); không loại missing rồi ghép sai thứ tự.
- `collect(DISTINCT h.hubId)` giúp gom quan hệ; nếu dữ liệu có hàng nghìn edges per shipment, response vẫn lớn.
- `ORDER BY position` giữ thứ tự result; `UNWIND` tự nó không bảo đảm ordering.
- Nếu input chứa ID trùng thì query vẫn xử lý lặp. Nên dedup trước khi gọi rồi map lại input order khi việc xử lý IDs trùng không cần thiết.
- Đặt tenant isolation ở **cả** node và relationship/hub khi domain yêu cầu. Ví dụ trên không tự chặn edge tới hub của tenant khác.
- Index/constraint phải đúng và đo `PROFILE`; UNWIND 100.000 rows trong một transaction không tự nhẹ hơn N small queries.

### 11.2. Java Neo4j Driver: một transaction đọc, parameter hóa

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

record HubLookup(int position, String shipmentId) {}

record ShipmentHub(
    int position,
    String shipmentId,
    String status,
    List<String> hubIds
) {}

final class Neo4jBatchLookup {
    private final Driver driver;
    private final String database;

    Neo4jBatchLookup(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    List<ShipmentHub> lookup(
        String tenantId, List<HubLookup> input
    ) {
        if (input == null || input.size() > 100) {
            throw new IllegalArgumentException("too many IDs");
        }
        if (input.isEmpty()) {
            return List.of();
        }

        List<Map<String, Object>> params = input.stream()
            .map(item -> Map.<String, Object>of(
                "position", item.position(),
                "shipmentId", item.shipmentId()
            ))
            .toList();

        String cypher = """
            UNWIND $rows AS row
            OPTIONAL MATCH (s:ShipmentProjection {
                tenantId: $tenantId,
                shipmentId: row.shipmentId
            })
            OPTIONAL MATCH (s)-[:CURRENT_AT]->(h:Hub)
            RETURN row.position AS pos,
                   row.shipmentId AS shipmentId,
                   s.status AS status,
                   collect(DISTINCT h.hubId) AS hubIds
            ORDER BY pos
            """;

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx ->
                tx.run(cypher, Map.of(
                    "rows", params,
                    "tenantId", tenantId
                )).list(record ->
                    new ShipmentHub(
                        record.get("pos").asInt(),
                        record.get("shipmentId").asString(),
                        record.get("status").isNull()
                            ? null
                            : record.get("status").asString(),
                        record.get("hubIds")
                            .asList(value -> value.asString())
                    )
                )
            );
        }
    }
}
```

Đây là một **bounded request-scope lookup**. `Session.executeRead` có thể retry callback khi transient error; callback chỉ đọc/mapping, không gửi email hoặc thao tác ghi Redis bên trong. Phải đóng session sau khi materialize result; đừng trả raw `Result` object ra ngoài transaction đã đóng.

### 11.3. Neo4j `UNWIND` cho writes phải tách batch nhỏ

```cypher
UNWIND $rows AS row
MERGE (s:ShipmentProjection {
    tenantId: row.tenantId,
    shipmentId: row.shipmentId
})
SET s.status = row.status;
```

Cách này giảm số query từ Java, nhưng:
- Cần unique constraints, version guard và idempotency khi retry.
- Một list rất lớn tiêu tốn transaction heap/locks và làm tăng latency.
- Có thể dùng `CALL { ... } IN TRANSACTIONS OF n ROWS` để chia thành các **inner commits** theo support của server; phải chạy qua **implicit/auto-commit transaction**, không trong explicit managed transaction.
- Các inner batches đã commit không tự rollback khi batch sau lỗi. Cần checkpoint/replay/receipts, không hứa atomicity của toàn dataset.

`UNWIND` hữu ích khi schema và query plan cho phép server xử lý nhiều rows rẻ; nhưng một graph traversal sâu không có bound vẫn có thể nổ số paths dù chỉ gửi một query.

## 12. GraphQL/DataLoader: gom theo request-scope, tránh cache làm lộ tenant

GraphQL resolvers thường có hình dạng:

```text
shipments(pageSize=50)
  shipment 1 -> resolver currentHub -> Neo4j
  shipment 2 -> resolver currentHub -> Neo4j
  ...
  shipment 50 -> resolver currentHub -> Neo4j
```

Nếu mỗi resolver gọi `findHub(id)`, rất dễ sinh N+1. Một DataLoader gom keys trong cùng dispatch cycle rồi gọi `loadMany(keys)` một lần, đồng thời cache những keys lặp **trong phạm vi request**.

Hợp đồng một loader:

```java
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletionStage;

record TenantShipmentKey(
    String tenantId, String shipmentId
) {}

interface AsyncHubBatchLookup {
    CompletionStage<Map<TenantShipmentKey, String>> lookup(
        Set<TenantShipmentKey> distinctKeys
    );
}
```

Khi resolver gọi `load(K1)`, `load(K2)`, `load(K1)`, loader có thể gộp thành `lookup({K1,K2})`; kết quả từ map được trả cho đúng key. Đây là mô hình interface minh họa, không phải implementation cụ thể của một DataLoader library.

**Rủi ro cần tránh:**
- Tạo singleton DataLoader có cache giữa requests mà chỉ dùng `shipmentId` làm key: nguy cơ rò dữ liệu tenant.
- Gộp keys quá nhiều từ pagination lớn; phải có max batch size/bytes.
- Batch loader trả list không giữ đúng vị trí khi missing.
- `load` trong callback bị chờ đồng bộ ngay khiến loader không có cơ hội dispatch batches.
- Không gắn trace context/authorization cho mỗi key.
- Cache `null`/failed results vô hạn trong khi nguồn thay đổi; xác định TTL và invalidation.

Nếu API không dùng GraphQL, cùng nguyên lý áp dụng cho service-level request-scope memoization và bulk lookup: **đưa I/O ra khỏi vòng lặp** rồi hydrate DTO trong memory.


## 13. Fan-out nhiều tầng: gom theo đồ thị phụ thuộc, không gom bừa

Một endpoint có thể cần:
1. Lấy 50 orders từ MongoDB.
2. Lấy các shipment IDs duy nhất.
3. Lấy latest status từ Redis.
4. Với những status bị miss, đọc authoritative MongoDB.
5. Lấy route/hub relationships từ Neo4j cho các shipment còn hợp lệ.
6. Nếu chi tiết mở rộng được bật, tải scan history Cassandra **chỉ cho 10 shipment được chọn**.

```mermaid
flowchart LR
    A[Request 50 shipments] --> B[MongoDB get page]
    B --> C[Dedup shipment IDs]
    C --> D[Redis MGET cache]
    D --> E{Misses?}
    E -->|Only missing keys| F[MongoDB authoritative lookup]
    E -->|Hits| G[Merge by key]
    F --> G
    C --> H[Neo4j bounded UNWIND]
    H --> I[Merge by key]
    G --> J[Assemble response]
    I --> J
```

Một số phép đọc có thể chạy song song khi **không phụ thuộc** nhau; một số phải đợi IDs hoặc authoritative result. Việc gom tốt làm giảm requests, nhưng không thể làm mọi bước chạy trong một transaction xuyên bốn kho.

### 13.1. Đầu tiên loại bỏ lookup không cần thiết

Nếu endpoint trả 50 shipment summaries nhưng client chưa yêu cầu scan history, **không tự đọc Cassandra history cho cả 50**. Tránh N+1 hiệu quả nhất đôi khi là **không truy vấn trường ấy**.

Một API hỗ trợ `include=route,history` hoặc tách detail endpoint có thể giảm load đáng kể. Nhưng contract phải rõ, không bỏ field mà UI vẫn cần và biến latency thành thêm 50 HTTP requests khác.

### 13.2. Đừng chuyển N+1 từ server xuống client

Giả sử Java API đã tránh N+1 bằng cách trả chỉ shipment IDs; frontend sau đó gọi `GET /shipments/{id}` 100 lần. Tổng số round trips client-server có thể còn tệ hơn. Nên thiết kế bulk endpoint hoặc DTO summary phù hợp để **tối ưu cả đường request**, không chỉ số queries trong service.

### 13.3. Chọn ranh giới batching theo ownership và consistency

Nếu MongoDB sở hữu shipment status nhưng Redis chỉ là cache, status ở MongoDB là fallback authoritative. Nếu Neo4j chứa graph projection eventual, không được coi “một batch UNWIND” bảo đảm graph đã theo kịp MongoDB version. Chọn read-your-writes/version watermark khi cần, và báo rõ độ mới của read model cho client.

## 14. Dùng document embedding/denormalized read model khi đó là access pattern chính

Đôi khi N+1 lặp lại trong mọi request vì mô hình dữ liệu được chuẩn hóa cho writes mà không phục vụ cách đọc.

| Giải pháp | Lợi ích | Chi phí |
| --- | --- | --- |
| Embed small related fields vào MongoDB document | Một lần đọc trả đủ summary | Update amplification, document growth, consistency |
| Tạo `latest_scan_by_shipment` từ Cassandra events | Tránh đọc/aggregate history để tìm latest | Dữ liệu dẫn xuất cần CDC/repair/TTL |
| Redis cache status/ETA | Giảm latency cho hot keys | TTL, invalidation, cross-slot/hot keys |
| Neo4j graph read projection | Một query lấy các quan hệ cần thiết | Projection lag, index/graph traversal cost |
| Materialized API read model | Một query trả DTO summary theo UI | Fan-out chuyển sang pipeline write, cần đối soát |
| Bulk lookup per request | Giảm RTT mà không đổi ownership | Giới hạn số keys và payload |

### 14.1. Embedding không phù hợp mọi tập quan hệ

Một shipment có **3 fields nhỏ** thường đọc cùng nhau có thể hợp lý để embed. Nhưng nhúng một danh sách **5 triệu scan events** vào MongoDB document sẽ gặp vấn đề kích thước document, update costs và read amplification.

Một quan hệ graph nhiều-đến-nhiều thay đổi thường xuyên có thể không phù hợp để embed vào từng MongoDB order; Neo4j với indexed identity và bounded traversal có thể hợp lý hơn.

### 14.2. Read model phải có đường sửa sai lệch

Nếu chuyển `latestScan` từ Cassandra history thành một projection cập nhật theo event, phải định nghĩa:
- Source event ID/version và ordering.
- Duplicate events và late events.
- Delete/TTL/tombstone semantics.
- Backfill/snapshot + CDC no-gap khi xây mới.
- Repair/reconciliation nếu consumer bị lỡ sự kiện.
- Freshness SLO/watermark cho UI.

Đọc nhanh nhưng **trả latest scan sai** không phải thành công hiệu năng.

## 15. Kích thước batch: có điểm tối ưu chứ không tăng vô hạn

Batch quá nhỏ vẫn trả overhead RTT; batch quá lớn làm tăng CPU, memory, response bytes và thời gian giữ connection/transaction.

Một mô hình gần đúng:

\[
T(B) \approx R + Bc + \text{serverOverhead}(B) + \text{serialization}(B)
\]

với `R` là RTT cố định, `B` là số items, `c` là chi phí mỗi item. Khi `B` tăng, phần RTT **trên mỗi item** giảm nhưng `serverOverhead(B)` và serialization có thể tăng không tuyến tính.

### 15.1. Thiết kế một phép thử batch size

Chọn các cỡ để benchmark trong môi trường đại diện: `B = 1, 8, 32, 64, 128, 256, 512` (không phải giá trị tối ưu được khuyên dùng cho mọi hệ).

Với mỗi `B`, đo:
- p50/p95/p99 latency cho **toàn HTTP request**, không chỉ driver call.
- Throughput (requests/s và items/s).
- CPU, heap, GC và request/response bytes.
- `keysExamined/docsExamined` (MongoDB), slot/node routing (Redis), coordinator pressure (Cassandra), DB hits/traversal (Neo4j).
- Connection pool wait, timeouts, throttling, error rate.
- Khả năng gặp partial errors và chi phí retry nguyên chunk.
- Tail latency của các workloads **khác** cùng dùng backend.

Đặt **cả max keys và max bytes**. Với những items kích thước không đồng đều, `batchSize=100` chưa đủ bảo vệ khỏi một request 100 × 2 MB.

### 15.2. Adaptive batching có thể tốt nhưng phải giữ giới hạn

Một hệ thống có thể giảm batch khi p99 hoặc errors tăng, tăng dần khi backend rảnh. Nhưng controller/adaptive algorithm cần:
- Không làm dao động (oscillation) khi nhiều clients cùng tự tăng.
- Có global concurrency cap và min/max per-store.
- Giữ đúng tính nhất quán khi chia chunk.
- Không để một tenant lớn độc chiếm batching queue.
- Có fallback giá trị đã benchmark nếu metric thiếu hoặc bị lỗi.

Đây là tùy chọn nâng cao, không phải yêu cầu bắt buộc để xóa N+1.

### 15.3. Chi phí của batch response cũng quan trọng

Một MongoDB `$in` trả 1.000 documents lớn có thể tiêu tốn heap/GC và JSON serialization dù còn đúng một database call. Nếu client chỉ cần 20 items, **giới hạn ở page dữ liệu trước**, không gộp mọi ID trong tenant rồi cắt response sau.

## 16. Bounded concurrency: khi không có batch command tốt

Không nên bắt buộc Cassandra/Neo4j/Redis đi qua một mega-batch nếu data model không hỗ trợ. Có thể giảm thời gian chờ bằng **concurrency có giới hạn**:

```mermaid
flowchart LR
    A[100 keys] --> B[Deduplicate & split]
    B --> C[Max 8 in-flight reads]
    C --> D[Driver connection pool]
    D --> E[Database partitions]
    E --> F[Join results by key]
    F --> G[Response page]
```

Ví dụ Reactor với repository asynchronous thật:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Key(String tenantId, String id) {}

interface ReactiveStatusReader {
    Mono<String> readStatus(Key key);
}

final class BoundedFanout {
    Flux<String> read(
        Flux<Key> input,
        ReactiveStatusReader reader
    ) {
        return input
            .take(100)
            .flatMap(reader::readStatus, 8);
    }
}
```

`flatMap(...,8)` giới hạn số inner subscriptions tại operator, nhưng **không bảo đảm thứ tự input** khi kết quả từ các partitions hoàn tất đảo thứ tự. Nếu cần giữ identity, trả `record(key,result)` rồi ghép theo key; nếu cần thứ tự đầu ra, dùng `concatMap` hoặc `flatMapSequential` có cân nhắc buffering.

### 16.1. Reactive không miễn chi phí backend

`Flux` hoặc `CompletionStage` không tự chuyển một truy vấn Cassandra không có partition key thành nhanh, không tạo index MongoDB và không hạn chế số DB calls toàn hệ. Nếu cần 100 partitions, vẫn có 100 read operations, chỉ giảm **thời gian caller chờ tuần tự**.

### 16.2. Blocking driver phải được cô lập khỏi event-loop

```java
Mono<String> status = Mono.fromCallable(() ->
        blockingStatusReader.findStatus(key)
    )
    .subscribeOn(
        reactor.core.scheduler.Schedulers.boundedElastic()
    );
```

Ví dụ bridge này chỉ giúp **không block event-loop**; một worker thread vẫn chờ I/O. Không dùng `Mono.just(blockingCall())` vì lời gọi đã chạy trước khi Mono được tạo. Scheduler/queue phải có quota; virtual threads Java 21+ là một lựa chọn khác khi phù hợp, nhưng vẫn cần connection/DB concurrency caps.

## 17. Bulkhead toàn service: giới hạn `flatMap` cục bộ chưa đủ

Giả sử mỗi HTTP request có `flatMap(concurrency=8)`, nhưng 1.000 requests chạy cùng lúc. Lý thuyết có thể gửi tới `8.000` operations đồng thời, vượt capacity DB.

Cần nhiều tầng bảo vệ:

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Per-request | Giới hạn IDs và fields | Max 100 IDs, max 500 KB |
| Per-batch | Giới hạn keys/bytes | 64 keys hoặc 256 KB |
| Per-query | Deadline, rate/size/consistency | 500ms và index/partition predicate |
| Per-service | Tổng in-flight DB requests | Semaphore/bulkhead/circuit breaker |
| Per-tenant | Fairness | 20 concurrent reads, quota theo plan |
| Driver | Connection pool/request queues | Pool max và acquisition timeout |
| Backend | Resource limits | CPU/IO/quotas, slow query log |
| Retries | Chống storm | Bounded attempts/jitter/total deadline |

### 17.1. Không mở hàng nghìn futures rồi mới chờ từng nhóm

Một anti-pattern:

```java
List<CompletableFuture<Row>> pending =
    ids.stream()
        .map(id -> startAsyncDbRead(id).toCompletableFuture())
        .toList();

// Đã khởi động tất cả reads ngay tại đây.
for (int i = 0; i < pending.size(); i += 16) {
    waitForNext16(pending, i);
}
```

Dù chờ theo nhóm 16, hàng nghìn requests **đã được gửi** khi tạo danh sách `pending`. Muốn giới hạn thật, **chỉ khởi tạo tối đa 16 reads**, đợi hoàn tất hoặc dùng asynchronous semaphore/bounded queue rồi mới gửi thêm.

Một circuit breaker giúp ngăn requests khi backend unhealthy; nó không thay quota/backpressure và không tự bảo đảm data correctness khi fallback.

## 18. Trang kết quả và streaming: tránh N+1 bằng cách không hydrate vô hạn

Với API `GET /shipments?limit=100`, nên:
1. Lấy **một page ổn định** 100 shipment identities, có sorting/keyset.
2. Dedup keys cần hydrate trong page.
3. Gom các lookups có khả năng batch; fan-out async bounded cho phần không gom được.
4. Join theo key (không tin thứ tự của mỗi backend).
5. Chỉ trả đúng fields/relations client yêu cầu.
6. Không tạo thêm lookup cho items ngoài page.
7. Trả cursor/next token đúng semantics và giới hạn response bytes.

Một API export hàng triệu records không nên `collectList()` tất cả DTO vào RAM trước khi trả. Dùng streaming, chunks, checkpoint/idempotency và bounded queues, với resource cleanup khi client cancel.

### 18.1. Offset sâu và graph expansion làm chi phí tăng

Dùng `skip(100000)` ở MongoDB hay `SKIP 100000` trong Neo4j có thể bắt engine xét nhiều records trước khi trả trang. Nếu thứ tự khóa ổn định và domain cho phép, dùng keyset/cursor; với Cassandra dùng partition/clustering paging đúng contract.

Graph traversal có thể tăng số paths **rất nhanh** theo depth. Một query `UNWIND` gộp 100 roots mà mỗi root nở hàng triệu paths không phải giải pháp hiệu năng. Giới hạn depth, relation types, kết quả và dùng `PROFILE` để đánh giá.

### 18.2. Quyết định shape dữ liệu trước khi truy vấn

Một list endpoint thường chỉ cần summary; một detail endpoint có thể yêu cầu toàn history hoặc graph. Không hydrate cả history để sau đó chỉ lấy status. Thiết kế read model/API fields theo access pattern là bước giảm N+1 bền vững hơn chỉ tối ưu vòng lặp.


## 19. Batching phải giữ tính đúng của dữ liệu, không chỉ giảm số câu lệnh

Một thao tác gom từ nhiều kho có thể nhanh hơn nhưng **khác nghĩa** nếu:
- MongoDB trả sourceVersion v18, Redis cache vẫn v17.
- Lệnh Redis pipeline timeout nhưng đã áp một phần updates.
- MongoDB `bulkWrite(ordered=false)` chạy hai cập nhật cùng entity đảo thứ tự.
- Neo4j `UNWIND` trả nhiều relationships cho một shipment, trong khi DTO chỉ cho phép một hub.
- Cassandra đọc các partitions ở các consistency levels khác nhau.
- Một page đã thay đổi giữa lúc lấy IDs và lúc hydrate.

### 19.1. Đồng thời không tạo snapshot liên kho

`Mono.zip(mongo, redis, neo4j)` hoặc `CompletionStage.thenCombine` có thể giúp overlap I/O nhưng không tạo **distributed transaction**. Với dữ liệu quan trọng, phải chỉ rõ store authoritative, read concern/consistency và source version hoặc watermark.

Nếu cần read-your-writes, có thể yêu cầu projection/cache đã áp version tối thiểu; nếu chưa, đọc authoritative store hoặc trả trạng thái chưa hội tụ. Không trả một status cũ như status mới chỉ vì nó đến sớm hơn.

### 19.2. Idempotency khi retry batch

Nếu bulk write hoặc pipeline mất ACK, server có thể đã thực thi một phần. Retry cùng payload:
- Thường dễ an toàn hơn với immutable insert-if-absent hoặc conditional upsert theo deterministic key/version.
- Nguy hiểm với `$inc`, Redis `INCR`, append duplicate events, gửi email hoặc tạo thanh toán.
- Có thể ghi lùi trạng thái khi event cũ được replay sau event mới.
- Cần operation ID, version predicate, receipt/checkpoint và kiểm tra hậu điều kiện.

Khi batch chỉ còn 1 command thay vì 100, **chưa** có nghĩa semantics của 100 effects đã trở thành atomic.

## 20. Partial failure: quản lý per-item outcome trước khi checkpoint

Giả sử batch 100 writes có 97 thành công, 2 validation errors, 1 timeout. Không được báo 100/100 chỉ vì server đã nhận batch. Cũng không retry toàn bộ như thể mọi operation chắc chắn chưa chạy.

| Trạng thái | Hành động |
| --- | --- |
| Success ACK | Đánh dấu effect hoàn tất theo durability contract |
| Not found | Áp domain missing policy, không nhầm backend timeout |
| Validation error | DLQ/quarantine hoặc reject; không retry vô hạn |
| Transient unavailable | Retry bounded, exponential backoff và jitter |
| Unknown write outcome | Reconcile receipt hoặc retry cùng idempotency key |
| Unordered partial success | Theo dõi indices/IDs, checkpoint chỉ phần đã xác nhận |
| Rate limit | Giảm concurrency, điều chỉnh batch size |
| Lease/checkpoint conflict | Worker dừng hoặc reclaim, không ghi lùi tiến độ |

### 20.1. Chỉ lưu checkpoint qua một prefix hoàn tất liên tiếp

```text
E451 DONE
E452 DONE
E453 FAILED
E454 DONE
E455 DONE

Last completed contiguous key: E452
```

Nếu checkpoint E455, sau khi restart E453 bị bỏ sót. Có thể lưu receipts cho những items hoàn tất out-of-order, nhưng một `lastCompleted` đơn chỉ có thể tăng qua **prefix không có lỗ hổng**.

### 20.2. Batch quá lớn tạo retry amplification

Một batch bị timeout rồi retry ba lần có thể gây nhiều work hơn cách chia lô nhỏ. Khi backend đang throttle, **giảm batch size/concurrency** có thể tăng throughput thành công dù tăng round trips. Giữ max attempts và tổng retry deadline.

## 21. Cache và batch bổ trợ nhau nhưng giải quyết bài toán khác

Cache giảm số lần đọc cùng key qua nhiều requests; batching giảm số round trips cho nhiều keys trong cùng request.

```text
Page IDs [A,B,C,D,E]
   |
   v
Redis MGET or request cache
   |
   +-- hits A,B,D
   +-- misses C,E
          |
          v
MongoDB indexed bulk get [C,E]
          |
          v
Optional cache fill
          |
          v
Join results by requested key
```

Không fetch lại toàn bộ `[A,B,C,D,E]` nếu chỉ có C,E miss. Nhưng nếu Redis **lỗi mạng** thì đó là `UNAVAILABLE`, không phải năm cache misses bình thường.

### 21.1. Cache stampede tạo N+1 liên request

500 HTTP requests đồng thời cache miss `S-101` có thể phát 500 truy vấn MongoDB. Có thể dùng request-scope memoization, bounded cross-request single-flight, TTL jitter, refresh-ahead hoặc stale-while-revalidate **khi business freshness cho phép**.

Một distributed lock thiếu fencing và TTL hợp lý không bảo vệ mọi race; đừng xem lock là phép thay thế idempotent write.

### 21.2. Tránh cache chéo tenant và cache lỗi thành missing

Cache key cần tenant/permission scope và schema/freshness version. Request-scope DataLoader nên tạo theo từng authenticated request; singleton loader dùng `shipmentId` đơn lẻ có thể leak dữ liệu.

Nếu authoritative MongoDB timeout, không ghi vào negative cache như một 404 thật. Phân biệt `MISS`, `STALE` và `UNAVAILABLE`; negative caching chỉ có thể dùng khi nguồn xác nhận absence, với TTL/permissions phù hợp.


## 22. Dùng query plan để tránh thay N+1 nhỏ thành một truy vấn khổng lồ

Một phép gom có thể chỉ còn **một DB command**, nhưng DB server vẫn phải thực hiện nhiều lookups/traversals. Cần quan sát đúng công cụ cho từng kho:

| Backend | Công cụ | Điều cần đo |
| --- | --- | --- |
| MongoDB | `explain("executionStats")`, profiler | `IXSCAN` vs `COLLSCAN`, examined/returned, stage costs |
| Redis | `INFO commandstats`, `SLOWLOG`, latency/pool metrics | MGET size, pipelined replies, slot hotspots |
| Cassandra | Driver/cluster metrics, query tracing chọn lọc | Coordinator distribution, tombstones, hot partitions, pool waits |
| Neo4j | `EXPLAIN`, `PROFILE`, query log | DB hits, cardinality, expansion, memory, time |
| Java | OpenTelemetry, JVM/GC/executor metrics | DB calls per request, in-flight, p95/p99, bytes |

### 22.1. Một truy vấn nhưng scan nhiều hơn

Ví dụ cũ là 50 MongoDB `findById` có index; cách mới một `$lookup` trên collection không index khiến server đọc hàng trăm nghìn documents. Query count 50 → 1, nhưng CPU/IO và p99 có thể xấu đi. Cần đo examined/returned và plan, không chỉ trace spans.

### 22.2. Graph expansion không tự có bound

`UNWIND` gộp 100 roots nhưng Cypher đi theo path độ sâu 10 qua graph dày đặc có thể tạo nhiều combinations. `LIMIT 100` sau expansion không tự làm work rẻ. Giới hạn depth/relationship types, dùng uniqueness/constraints và `PROFILE` với dữ liệu đúng cardinality.

### 22.3. Cassandra partition model quan trọng hơn CQL ngắn

Một SELECT có `IN` quá nhiều partition keys hoặc có `ALLOW FILTERING` có thể kéo nhiều coordinators/replicas tham gia. Tối ưu bắt đầu bằng partition+clustering keys theo mẫu đọc và bounded fan-out, không ép mọi loại query thành một CQL command.

## 23. Benchmark A/B theo tải thực tế và giữ nguyên tính đúng dữ liệu

Muốn so N+1 tuần tự, async bounded, multi-get và materialized read model, phải dùng **cùng dữ liệu, cùng trả kết quả nghiệp vụ** và cùng điều kiện tải.

| Biến thể | Đường đọc | Câu hỏi cần trả lời |
| --- | --- | --- |
| A | 1 + 3N queries tuần tự | Baseline latency/load là gì? |
| B | 3N queries nhưng concurrency 8 | p95 giảm nhưng pool có quá tải không? |
| C | MongoDB indexed `$in` + map | Giảm RTT mà examined/bytes vẫn tốt chứ? |
| D | Redis MGET/pipeline theo slots | Cache miss, node hotspots và p99 ra sao? |
| E | Neo4j UNWIND 50 roots | DB hits/relationship expansion có giảm? |
| F | Read projection cho shipment summary | Có đáng write amplification, lag và cost? |

### 23.1. Dataset phải đại diện

Nên cố định:
- Page size 10/50/100, số duplicate IDs.
- Bản ghi nhỏ/lớn và tỷ lệ missing, TTL.
- Cache hit rate 0/50/95%.
- Số tenants, phân bố hot keys, number of partitions/shards.
- Neo4j relationship fan-out 1/10/1000 edges per node.
- Cassandra hot partitions, tombstones, TTL.
- MongoDB indexes và data distribution.
- Cold/warm cache, network RTT và storage limits.

Một benchmark chỉ có 10 documents trên localhost không thể đại diện cho 100 requests đồng thời qua network vài millisecond.

### 23.2. Đo cả throughput và chi phí lên hệ khác

Cùng một `RPS` thử các mức concurrency; ghi p50/p95/p99 HTTP latency, successful throughput, DB CPU/IO, connection wait, queue length, error/timeouts, heap/GC và query count. Theo dõi backend load của tenants khác: biến thể B có thể làm endpoint thử nghiệm nhanh nhưng gây p99 tăng cho mọi người dùng còn lại.

### 23.3. Tránh sai lệch benchmark

- Đừng so đường cũ cold cache với đường mới warm cache.
- Đừng chỉ đo thời gian `CompletionStage` được tạo, bỏ qua lúc stage completed.
- Đừng đổi đồng thời index, payload size và batching rồi quy hết cho batching.
- Đừng so kết quả khác nhau (lỡ bỏ missing IDs hoặc mất tenant filter) rồi kết luận nhanh hơn.
- Có warm-up, nhiều lượt đo, thời gian steady-state và sample size.
- Không tự tạo tải nguy hiểm trên production; dùng môi trường được phép.
- Báo driver/server version, CPU/network và cấu hình pool/timeout.
- Dừng thử khi error rate tăng đột biến hoặc backend có dấu hiệu quá tải.

Khi lợi ích không rõ, **giữ giải pháp đơn giản, dễ xác minh** thay vì thêm pipeline/loader phức tạp.

## 24. Những anti-pattern dễ gặp

| Sai lầm | Hậu quả | Phương án |
| --- | --- | --- |
| Gọi DB ngay trong DTO mapper | N+1 | Collect keys, bulk lookup, join |
| Giả định batch result cùng thứ tự IDs | Sai ánh xạ khi missing/reorder | Join by stable key |
| `MGET` cross-slot trên Redis Cluster | `CROSSSLOT` | Same-slot grouping hoặc bounded cluster fan-out |
| Dồn mọi keys tenant vào một hash tag | Hot slot | Chia theo workload |
| Redis pipeline như transaction | Partial effects | MULTI/Lua hoặc idempotent operations |
| `CompletableFuture` khởi chạy hàng triệu lệnh trước khi giới hạn | Cạn pool/bộ nhớ | Lazy bounded fan-out |
| `flatMap(concurrency=100)` và nghĩ còn một query | DB load vẫn cao | Bulk read/read model hoặc quota |
| Cassandra BATCH nhiều partitions để tăng throughput | Batchlog/coordinator bottleneck | Bounded async writes |
| Cassandra query thiếu partition key | Read amplification | Data model/query theo partition |
| Neo4j UNWIND không limit list | Transaction memory lớn | Slice batches |
| Graph traversal không bound depth | Path explosion | Bounded graph query |
| MongoDB `$lookup` không index | Scan/CPU tăng | Explain, indexes, read projection |
| Unordered bulk cập nhật cùng entity không version | Status bị ghi lùi | CAS/version/serial per entity |
| Retry bulk non-idempotent | Double effects | Stable operation ID, receipt |
| `collectList` hàng triệu rows | OOM | Cursor/pages/stream |
| Redis timeout bị coi như cache miss | Che sự cố backend | Distinguish MISS/ERROR |
| DataLoader singleton cache theo ID | Cross-tenant leak | Request-scope và composite key |
| Cache một 404 từ backend timeout | Stale negative cache | Retry/error mapping đúng |
| Một `IN` với 100.000 IDs | BSON/planning/heap pressure | Chunk và bytes budget |
| Tối ưu bằng query count duy nhất | Có thể tăng CPU/p99 | End-to-end benchmark |
| Batch lẫn queries khác SLA/consistency | Dữ liệu sai thời điểm | Tách theo contract |
| Chỉ chạy unit tests | Không chứng minh server plan/cluster behavior | Integration/load tests |


## 25. Ma trận kiểm thử N+1, batching và lỗi khi chạy thật

Cần ba lớp:
1. **Unit tests** chứng minh gom keys, mapping, order, missing, tenant isolation, dedup, chunk size.
2. **Integration tests** với MongoDB/Redis/Cassandra/Neo4j thật để xác minh query plan, cluster/slot/partition behavior và partial errors.
3. **Load/failure tests** đo p95/p99, pool/heap, throttling, failover và hiệu ứng retry trên môi trường test.

| ID | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| P01 | Một trang 100 shipments với 3 lookups mỗi item | Đếm đúng 1+3N calls baseline |
| P02 | Dedup IDs [A,B,A,C] | Bulk reader chỉ nhận A,B,C |
| P03 | Source trả thứ tự [C,A] | DTO output theo input keys, không phụ thuộc server order |
| P04 | Source trả thiếu B | Missing được xử lý theo domain, không bị gán nhầm |
| P05 | DB timeout trong bulk lookup | Không biến timeout thành danh sách empty/404 |
| P06 | Tenant A yêu cầu ID của tenant B | Query filter/auth context từ chối leak |
| P07 | Hai tenants có cùng shipmentId | Cache/DataLoader key có tenant scope |
| P08 | 101 keys khi max=100 | Validation trước DB call |
| P09 | Input 100 keys nhưng payload rất lớn | Max request/response bytes bảo vệ heap |
| P10 | 100 requests mỗi request concurrency=8 | Global bulkhead giới hạn in-flight |
| P11 | `CompletableFuture` khởi chạy 10000 calls rồi chờ theo chunk | Test phát hiện fan-out không thực sự bounded |
| P12 | `flatMap` concurrency=8 | Không hơn 8 inner subscriptions tại operator |
| P13 | `flatMap` trả result đảo thứ tự | Join bằng key đúng, không dựa thứ tự hoàn tất |
| P14 | `concatMap` theo thứ tự | Giữ order khi semantics yêu cầu |
| P15 | `collectList` trên stream lớn | Limit/paging/chunk bảo vệ memory |
| P16 | MongoDB `$in` có index | Explain cho thấy plan/keysExamined hợp lý |
| P17 | MongoDB `$in` không có index | Performance regression được phát hiện |
| P18 | MongoDB `$in` 10.000 IDs | Chia batches theo keys/bytes, không vượt budget |
| P19 | MongoDB `$lookup` với fan-out lớn | Measured docsExamined/response size, không nở vô hạn |
| P20 | MongoDB `$lookup` chỉ cần latest record | Không hydrate toàn bộ history |
| P21 | MongoDB bulk ordered gặp lỗi giữa danh sách | Operations sau lỗi không được mặc định đã chạy |
| P22 | MongoDB bulk unordered partial failure | Per-item outcomes/IDs và idempotent replay |
| P23 | MongoDB unordered writes cùng entity | Version guard ngăn ghi lùi |
| P24 | Bulk timeout sau khi server đã commit | Outcome reconciliation, không lặp side effect |
| P25 | Redis MGET [A,B,C] với B missing | Giữ slot B `nil`, không dịch index |
| P26 | Redis MGET gặp key non-string | `nil` có thể che wrong-type theo MGET contract |
| P27 | Redis Cluster MGET cross-slot | Báo CROSSSLOT hoặc client xử lý theo capability |
| P28 | Redis same-slot tag cho tenant lớn | Đo hot slot và p99, không chỉ query count |
| P29 | Redis pipeline 100 GET | Giảm RTT, vẫn không là atomic transaction |
| P30 | Redis pipeline chứa INCR bị retry | Không cho double increment không có receipt |
| P31 | Redis pipeline rất lớn | Buffer memory và latency bounded |
| P32 | Redis cache miss vs cache timeout | Phân loại MISS/UNAVAILABLE chính xác |
| P33 | 500 requests cùng miss một key | Single-flight/bulkhead ngăn stampede nếu được chọn |
| P34 | Cassandra 100 partitions độc lập | Async bounded concurrency, không dùng logged BATCH mù quáng |
| P35 | Cassandra `executeAsync` callbacks tốn CPU | Không chặn driver I/O threads |
| P36 | Cassandra multi-partition BATCH | Quan sát batchlog/coordinator overhead |
| P37 | Cassandra same-partition BATCH | Đúng atomic/isolation contract, batch không quá lớn |
| P38 | Cassandra query thiếu partition key | Chặn hoặc phát hiện read amplification |
| P39 | Cassandra `AsyncResultSet` có trang sau | Không tự kéo toàn dataset vào heap |
| P40 | Cassandra read error ở một partition | Phản ứng partial result policy rõ |
| P41 | Neo4j UNWIND 50 IDs với missing node | OPTIONAL MATCH giữ input row/position |
| P42 | Neo4j UNWIND trùng ID | Dedup khi phù hợp để giảm repeated work |
| P43 | Neo4j một shipment nhiều hubs | `collect` và business cardinality policy rõ |
| P44 | Neo4j relationship cross-tenant | Filter/constraint chặn leak |
| P45 | Neo4j UNWIND write hàng triệu rows | Chia chunk, memory/locks bounded |
| P46 | Neo4j CALL IN TRANSACTIONS trong explicit tx | Không dùng sai transaction mode |
| P47 | Neo4j inner batch 1 đã commit, batch 2 lỗi | Không giả toàn write atomic, có checkpoint |
| P48 | Graph traversal depth không bound | PROFILE phát hiện path explosion |
| P49 | GraphQL resolver tạo DataLoader per request | Không N lookup cho N keys trùng |
| P50 | GraphQL DataLoader singleton cache ID | Test cross-tenant leak/invalid reuse |
| P51 | Cache hit rate thay đổi 0/50/95% | Benchmark và fallback đúng số misses |
| P52 | Batch size tăng 8→512 | Đo p95/p99, CPU, heap, partial errors |
| P53 | Concurrent user traffic khi benchmark | Không cải thiện một API bằng cách làm hại API khác |
| P54 | Query count giảm 100→1 nhưng COLLSCAN | Từ chối tối ưu giả vì server work tăng |
| P55 | Read model mới và sourceVersion cũ | Chặn stale result theo consistency policy |
| P56 | Batch request có client cancel | Cleanup connection/cursor; write outcome vẫn có thể unknown |
| P57 | Throttle/connection pool exhaustion | Retry budget và global concurrency cap |
| P58 | Large pages qua HTTP response | Payload budget, compression/serialization và GC |
| P59 | Canary rollout của batching | So sánh đúng dữ liệu/latency/error trước-sau |
| P60 | Source data thay đổi giữa hai stores | Response có metadata watermark/authority đúng contract |

### 25.1. Unit test chứng minh dedup và giữ thứ tự

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

final class OrderedHydrationTest {
    @Test
    void deduplicatesQueriesButKeepsInputOrder() {
        AtomicInteger calls = new AtomicInteger();

        BulkShipmentReader reader = (tenantId, ids) -> {
            calls.incrementAndGet();
            assertEquals(
                List.of("S-1", "S-2", "S-3"), ids
            );

            // Backend intentionally returns out of order.
            return List.of(
                new Shipment(tenantId, "S-3", "DELIVERED"),
                new Shipment(tenantId, "S-1", "IN_TRANSIT")
            );
        };

        List<Shipment> result =
            OrderedHydration.loadPreservingInputOrder(
                reader,
                "SHOP-A",
                List.of("S-1", "S-2", "S-1", "S-3")
            );

        assertEquals(1, calls.get());
        assertEquals(
            List.of("S-1", "S-1", "S-3"),
            result.stream().map(Shipment::shipmentId).toList()
        );
    }

    @Test
    void neverAcceptsAnotherTenantInBatchResult() {
        BulkShipmentReader wrongTenant = (tenant, ids) ->
            List.of(new Shipment(
                "SHOP-B", "S-1", "PRIVATE"
            ));

        assertThrows(SecurityException.class, () ->
            OrderedHydration.loadPreservingInputOrder(
                wrongTenant,
                "SHOP-A",
                List.of("S-1")
            )
        );
    }
}
```

Bộ unit tests chỉ chứng minh logic Java đã tách I/O ra khỏi vòng lặp và map đúng ID. Nó **không** chứng minh MongoDB dùng index hay Redis Cluster MGET hoạt động với nhiều hash slots. Integration tests phải xác minh những behavior ấy trên server thật.

### 25.2. Benchmark kiểm chứng hiệu quả chứ không chỉ tính đúng

Một phép thử đáng tin:
1. Tạo 100.000 shipment IDs phân bố nhiều tenants/shards; record sizes khác nhau.
2. Dùng 10/50/100 IDs mỗi HTTP request, có 0/50/95% cache hits.
3. Chạy baseline N+1 và các biến thể batch/async/read model dưới cùng tải.
4. Kiểm tra **từng response** có cùng IDs/status/tenant theo contract.
5. Đo query counts, DB CPU/IO, p95/p99 latency, bytes, queue/pool waits, GC.
6. Tiêm vài lỗi Redis/Mongo/Cassandra/Neo4j, xác minh partial responses/retries đúng.
7. Tăng concurrency cho đến SLO/resource budget, so successful throughput.
8. So cả tác động tới những workloads khác dùng cùng backend.
9. Ghi lại driver versions, indexes, network RTT, dữ liệu và kích thước batch.
10. Chọn điểm cân bằng, không đơn thuần phương án có ít query nhất.


## 26. Bài thực hành: tối ưu trang theo dõi vận đơn có 4 kho dữ liệu

Một dịch vụ Java phục vụ `GET /tracking/shipments?limit=100`:

- MongoDB làm nguồn có thẩm quyền cho vận đơn.
- Redis cache status và ETA, có TTL/eviction.
- Cassandra lưu lịch sử scan theo partition của shipment.
- Neo4j giữ các quan hệ hub, tuyến đường.
- HTTP API trả danh sách status và hub tóm tắt; người dùng có thể yêu cầu mở rộng history theo từng shipment.

Phiên bản ban đầu lấy 100 shipments, rồi tuần tự gọi Redis, Cassandra và Neo4j cho từng ID. Với một query list ban đầu, đường bình thường có thể sinh khoảng **301 storage calls** và p99 cao khi requests đồng thời.

### 26.1. Nhiệm vụ triển khai

1. Vẽ call graph của endpoint và tính số lần truy cập theo `N`.
2. Đặt metric `db_calls_per_request` và traces tách từng driver.
3. Chứng minh vì sao khởi tạo 300 futures cùng lúc không thật sự loại bỏ số operations.
4. Chỉ ra fields cần thiết cho list UI và fields chỉ nên đọc ở detail/expand.
5. Dedup list IDs rồi kiểm tra trường hợp cùng một ID xuất hiện nhiều lần.
6. Tạo MongoDB index `(tenantId, shipmentId)`, dùng `$in` và field projection.
7. So `explain("executionStats")` giữa `N findOne` và một `$in` theo page.
8. Thử MongoDB `$lookup` với read projection có index; đo `docsExamined` và memory.
9. Thiết kế Redis MGET same-slot hoặc cluster-aware pipelining cho statuses.
10. Thử Redis key missing ở giữa list, chứng minh không ghép lệch.
11. Thử Redis timeout và cache TTL/eviction, không coi cả hai là cùng trạng thái.
12. Đo Redis Cluster hot slots khi nhóm keys theo tenant hash tag.
13. Tạo Cassandra `latest_scan_by_shipment` có partition key và prepared statement.
14. Đọc 16 partitions bằng `CompletionStage` trong một cửa sổ, rồi chia 100 IDs thành windows có quota.
15. Phân tích vì sao Cassandra CQL `BATCH` nhiều partitions không phải cách gom SELECT hoặc tối ưu bulk insert thông thường.
16. Viết Neo4j `UNWIND` để đọc hub relationships trong một query, trả đủ cases missing node.
17. Đo Cypher `PROFILE` ở 1/10/100 relationships per shipment.
18. Nếu có GraphQL, dùng DataLoader request-scope; giải thích rủi ro singleton cache giữa tenants.
19. Viết Java mapper ghép kết quả theo key, giữ thứ tự input và optional fields.
20. Thêm max IDs, max bytes, global DB bulkhead, per-tenant quota và deadline.
21. Viết cache single-flight chống nhiều requests cùng cache miss một hot key.
22. Thử MongoDB bulk ordered/unordered partial failures và idempotent replay.
23. Mô tả consistency của response khi MongoDB version 18 nhưng cache/graph version 17.
24. Benchmark A/B với trang 10/50/100, cache hits 0/50/95% và concurrent HTTP requests.
25. Phát hiện phương án giảm query count nhưng tăng CPU/p99 hoặc hotspot; giải thích lý do.
26. Đề xuất có nên tạo một read model shipment-summary phục vụ list và cơ chế CDC/reconciliation của nó.
27. Viết ít nhất 15 integration/failure tests từ ma trận P01–P60.
28. Lập báo cáo end-to-end gồm correctness, query count, successful RPS, p95/p99, DB load, memory và chi phí.

**Tiêu chí đạt:** endpoint không còn phát sinh storage calls tuyến tính cho những lookup có thể gom một cách hợp lý; với Cassandra partitions phải fan-out, concurrency có giới hạn và đo được; kết quả luôn đúng tenant, thứ tự, missing/error semantics; throughput và tail latency tốt hơn **theo benchmark**, không chỉ theo số lệnh.

## 27. Checklist trước khi đưa tối ưu batching vào production

1. **Chứng minh N+1:** có trace/query-count baseline.
2. **Xác định access pattern:** list, detail, export hay stream.
3. **Không overfetch:** chỉ đọc fields/relations cần thiết.
4. **Dedup keys:** tránh lookup cùng ID nhiều lần.
5. **Khóa tenant đúng:** composite key theo authorization.
6. **Thứ tự trả đúng:** join theo key, không tin driver result order.
7. **Missing khác error:** không biến timeout thành null/404.
8. **Bound page:** max IDs, request/response bytes và deadline.
9. **MongoDB `$in`:** indexed, không quá lớn.
10. **MongoDB `$lookup`:** kiểm tra foreign index/fan-out bằng explain.
11. **MongoDB `bulkWrite`:** ordered/unordered, partial success và write concern.
12. **MongoDB write retry:** idempotent/conditional, không cộng lại tùy tiện.
13. **Redis MGET:** đúng value type, nil và cluster slot.
14. **Redis HMGET:** fields trong một hash, không nhầm nhiều hashes.
15. **Redis pipeline:** giảm RTT nhưng không phải atomic transaction.
16. **Redis Cluster:** hash tag phải cân bằng load, tránh hot slot.
17. **Redis cache:** hit, miss, stale và unavailable tách biệt.
18. **Cassandra:** query theo partition key và prepared statements.
19. **Cassandra BATCH:** không dùng across-partition vì “nghĩ sẽ nhanh”.
20. **Cassandra async:** giới hạn fan-out cả per request lẫn toàn service.
21. **Cassandra paging:** không materialize toàn bộ partition khi không cần.
22. **Neo4j UNWIND:** batch theo input page có giới hạn.
23. **Neo4j PROFILE:** DB hits, expanding paths và output cardinality.
24. **Neo4j write transactions:** dùng đúng mode cho `CALL IN TRANSACTIONS`, có checkpoint.
25. **DataLoader:** request-scoped, không leak cache giữa tenants.
26. **Reactor:** `flatMap` concurrency không thay global bulkhead.
27. **Không block event-loop:** bridge blocking qua scheduler đúng.
28. **Không `collectList` vô hạn:** dùng cursor/page/stream.
29. **Retry có ngân sách:** backoff/jitter và unknown outcome.
30. **Consistency rõ:** batch/async không tạo transaction đa kho.
31. **Read model có provenance:** version/watermark/reconciliation.
32. **Batch size được đo:** không chọn theo giới hạn tối đa server.
33. **Metrics end-to-end:** p95/p99, throughput, errors và query count.
34. **Kiểm tra backend work:** CPU/IO, keys/docs examined, DB hits, tombstones.
35. **Load tests an toàn:** dùng môi trường test đại diện, không phá production.
36. **Tối ưu có rollback:** canary, regression threshold và feature flag khi phù hợp.
37. **Không tối ưu bằng query count duy nhất:** giữ tính đúng và hiệu quả toàn hệ.
38. **Giải pháp đơn giản nhất đủ tốt:** bulk khi có lợi, bounded fan-out khi cần.

## 28. Tài liệu kỹ thuật theo sản phẩm và phiên bản

- [MongoDB `$in`](https://www.mongodb.com/docs/manual/reference/operator/query/in/): membership query và lưu ý hiệu năng.
- [MongoDB `$lookup`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/): aggregation join và pipeline options.
- [MongoDB `explain`](https://www.mongodb.com/docs/manual/reference/command/explain/): query plan/execution statistics.
- [MongoDB `bulkWrite`](https://www.mongodb.com/docs/manual/reference/method/db.collection.bulkWrite/): ordered/unordered, partial errors và write batches.
- [Redis MGET](https://redis.io/docs/latest/commands/mget/): nhiều string keys, missing và cluster behavior.
- [Redis Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/): giảm RTT và bounded pipeline buffer.
- [Redis Multi-Key Operations](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/): slots, hash tags và cluster restrictions.
- [Redis CROSSSLOT](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/): yêu cầu same-slot cho multi-key operations.
- [Apache Cassandra BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): semantics của CQL batches.
- [Cassandra Driver Async](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/): `CompletionStage` và driver callback threads.
- [Cassandra Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `AsyncResultSet` và paging state.
- [Neo4j UNWIND ingestion](https://neo4j.com/docs/data-ingestion-guide/ingestion-methods/unwind/): gom records vào parameterized Cypher.
- [Neo4j CALL IN TRANSACTIONS](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/): inner transactions và implicit mode.
- [Neo4j Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/): session, managed transaction và retry.
- [Project Reactor Core](https://projectreactor.io/docs/core/release/reference/): `flatMap`, concurrency, schedulers và backpressure.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/): traces và metrics phục vụ phân tích fan-out.

**Lưu ý phiên bản:** các driver, Redis Cluster distributions, Cassandra query engines, Neo4j Cypher syntax và MongoDB bulk APIs có giới hạn khác nhau theo release. Mã Java trong bài minh họa access pattern và kiểm soát lỗi; phải xác minh bằng integration/load tests trên hệ thực, không xem bảng RTT giả định là benchmark.

**Kết luận:** tránh N+1 là tối ưu **luồng truy cập dữ liệu**, không chỉ gộp càng nhiều câu lệnh càng tốt. MongoDB `$in`/`bulkWrite`, Redis `MGET`/pipeline, Neo4j `UNWIND` và Cassandra async fan-out đều hữu ích khi dùng đúng partition/index và business contract. Bài toán được giải quyết khi **độ trễ/tài nguyên giảm nhưng identity, thứ tự, tenant isolation, consistency và xử lý lỗi vẫn đúng** — thay vì chỉ biến 100 requests thành một request quá lớn.
