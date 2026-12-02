# Tạo chỉ mục tìm kiếm hoặc mô hình đọc từ nguồn lưu trữ chính

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL gồm document, key-value, wide-column và graph; thực hành lựa chọn driver, thiết kế đọc/ghi với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Thay đổi và đồng bộ. Bài này hướng dẫn xây dựng **search index** và **read model/projection** từ một **nguồn lưu trữ chính (source of truth)**: thiết kế dữ liệu đích, lấy snapshot ban đầu, theo dõi thay đổi bằng outbox/CDC, xử lý event trùng hoặc sai thứ tự, đồng bộ thao tác xóa, kiểm tra độ mới và phục hồi dữ liệu khi pipeline gặp sự cố.

Ứng dụng thương mại điện tử Java lưu dữ liệu sản phẩm trong MongoDB. Người mua cần tìm kiếm toàn văn theo tên, lọc danh mục và xem danh sách sản phẩm nhanh; ứng dụng chọn Elasticsearch/OpenSearch làm search index, Redis giữ cache chi tiết, Cassandra làm bảng truy cập theo mẫu truy vấn khác và Neo4j mô tả quan hệ sản phẩm–danh mục. Khi người bán đổi tên hoặc thu hồi một sản phẩm, làm thế nào các bản sao dùng để đọc được cập nhật mà **không làm MongoDB và mọi kho đích trở thành một distributed transaction khó vận hành**?

Nếu Java thực hiện tuần tự:

```text
1. Ghi MongoDB -> thành công.
2. Ghi Elasticsearch -> ứng dụng crash trước khi gọi.
3. Redis vẫn trả giá/tên cũ, Neo4j vẫn có quan hệ cũ.
```

thì “ghi MongoDB thành công” chưa đồng nghĩa mọi hệ đọc đã đồng bộ. Ngược lại, nếu gọi search trước rồi mới ghi MongoDB, có thể xảy ra tình trạng search hiển thị sản phẩm mà nguồn chưa lưu thành công. Cần thiết kế **hợp đồng dữ liệu**, **cơ chế phát thay đổi có thể phục hồi**, **consumer idempotent** và **đối soát**.

**Nguyên tắc cốt lõi:** Search index hoặc read model là một **bản chiếu có thể tái dựng** từ nguồn dữ liệu chính, không phải nguồn quyết định tính đúng đắn của mọi nghiệp vụ. Phải phân biệt **source commit**, **event được ghi nhận**, **projection được ghi nhận** và **projection đã sẵn sàng cho truy vấn**. Tính nhất quán cuối cùng (eventual consistency) chỉ có ý nghĩa khi hệ thống có cách **bảo đảm tiến độ, phát hiện sai lệch và khôi phục**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **source of truth**, **search index**, **materialized read model**, **cache** và **event log** theo trách nhiệm và tính nhất quán.
2. Thiết kế một projection phục vụ truy vấn cụ thể, bao gồm document ID, tenant, quyền truy cập, version, schema, khóa và dữ liệu được phép sao chép.
3. So sánh **dual write**, **transactional outbox**, **change data capture (CDC)**, polling và snapshot định kỳ; chỉ ra điều kiện nào giúp không bỏ sót sự kiện.
4. Xây dựng pipeline `source → event/CDC → consumer/indexer → search/read model` có checkpoint và retry.
5. Thực hiện **initial backfill** với event capture/catch-up để không có khoảng trống giữa snapshot và cập nhật trực tuyến.
6. Xử lý **at-least-once delivery**, duplicate event, out-of-order event, timeout mất ACK và event version/tombstone.
7. Dùng Java MongoDB driver trong một **MongoDB transaction** để cập nhật dữ liệu nguồn và ghi outbox cùng ranh giới atomic khi deployment hỗ trợ.
8. Hiểu cách Java gửi bulk index, đọc per-item outcomes, giới hạn batch/concurrency và bảo vệ source version ở Elasticsearch/OpenSearch.
9. Thiết kế mô hình đọc cho Redis, Cassandra, Neo4j hoặc vector index từ cùng nguồn với quyền truy cập và consistency boundary thích hợp.
10. Định nghĩa độ trễ đồng bộ, SLO, reconciliation, rebuild/cutover và các bài kiểm thử failure/recovery đáng tin.

## 2. Mô hình tư duy: một nguồn ghi, nhiều đường đọc

Một hệ CQRS/read model đơn giản:

```mermaid
flowchart LR
    U["Java command API"] --> M["MongoDB\nNguồn dữ liệu chính"]
    M --> O["Outbox hoặc CDC"]
    O --> T["Transport / durable queue"]
    T --> C["Java projection workers"]
    C --> S["Search index\nFull-text/filter"]
    C --> R["Redis cache\nChi tiết nhanh"]
    C --> K["Cassandra read model\nTheo access pattern"]
    C --> N["Neo4j graph model\nQuan hệ"]
    Q["Java query API"] --> S
    Q --> R
    Q --> K
    Q --> N
    Q --> M
```

**Command path** là nơi cập nhật trạng thái authoritative. **Query path** chọn read model theo mục tiêu truy vấn: toàn văn, danh sách theo key, quan hệ đồ thị hay tra cứu chính xác.

Không phải ứng dụng nào cũng cần bốn kho đích. Thêm một projection nghĩa là thêm **độ trễ, chi phí vận hành, chính sách truy cập, chiến lược rebuild và cơ chế phát hiện drift**. Chỉ nên tạo projection khi có bài toán query hoặc hiệu năng cụ thể.

### 2.1. Bảng phân vai

| Thành phần | Vai trò chính | Có thể lỗi thời? | Có nên dùng để quyết định nghiệp vụ? |
| --- | --- | --- | --- |
| MongoDB source | Product data có version/trạng thái authoritative | Phụ thuộc chính sách read concern và replica | Có, theo giao dịch/quy tắc nghiệp vụ |
| Elasticsearch/OpenSearch | Full-text, ranking, filters, aggregations | Có: event lag + refresh lag | Không cho giá thanh toán, tồn kho hoặc authorization quan trọng |
| Redis read cache | Đọc nhanh key/value hoặc danh sách ngắn | Có: TTL/invalidation lag | Không nếu cache không phải nguồn authoritative |
| Cassandra projection | Đọc theo partition/clustering key | Có: CDC lag, consistency level | Tùy domain, nhưng phải nêu rõ source-of-truth boundary |
| Neo4j graph projection | Traversal và liên kết đa hop | Có: thiếu cạnh/edge mới xóa | Không mặc định có transaction chung với MongoDB |
| Outbox/CDC | Đường chứng minh thay đổi không bị bỏ sót | Có backlog và retention limits | Là evidence/event stream, không thay trạng thái nguồn |
| Worker checkpoint | Tiến độ đã áp dụng cho target | Có thể tụt sau crash | Dùng cho recovery và đo độ trễ |

“Read model có thể lỗi thời” **không có nghĩa được phép trả dữ liệu không có quyền**. Dữ liệu nhạy cảm cần kiểm tra authorization đáng tin theo chính sách của hệ, ngay cả khi search index còn tài liệu bị thu hồi.

## 3. Search index khác một bản sao MongoDB nguyên xi

Một bản ghi nguồn:

```json
{
  "_id": "tenant-a|SKU-42",
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím cơ A",
  "description": "Bàn phím dùng switch...",
  "priceMinor": 1599000,
  "stock": 27,
  "categoryIds": ["cat-keyboards"],
  "published": true,
  "deleted": false,
  "sourceVersion": 17,
  "updatedAt": "2026-11-29T08:00:00Z",
  "internalSupplierCost": 900000
}
```

Search document có thể chỉ gồm:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím cơ A",
  "description": "Bàn phím dùng switch...",
  "categoryIds": ["cat-keyboards"],
  "published": true,
  "deleted": false,
  "sourceVersion": 17,
  "sourceUpdatedAt": "2026-11-29T08:00:00Z"
}
```

Search index **không cần** chứa `internalSupplierCost` hoặc các bí mật vì chúng không thuộc hợp đồng tìm kiếm. `priceMinor` và `stock` có thể được hiển thị ở danh sách nếu sản phẩm chấp nhận sự cũ tạm thời, nhưng **checkout phải kiểm tra tại nguồn authoritative**. Đừng biến `_source` của search index thành nguồn quyết định tồn kho hoặc authorization.

### 3.1. Thiết kế theo truy vấn chứ không sao chép mù

Hỏi:

- Query cần full-text trên `name/description`, filter `tenantId/published/categoryIds` hay sort theo gì?
- Người dùng có thể nhìn field nào? Document thuộc tenant nào?
- Có cần một search document trên **mỗi sản phẩm** hay trên **mỗi biến thể/chunk**?
- Khi danh mục/tên chủng loại thay đổi, bao nhiêu products phải được reindex?
- Có cần embedding/vector search? Vector có model version, dimension và pipeline riêng.
- SLO về thời gian hiển thị thay đổi là bao lâu?
- Có thể dựng lại toàn bộ projection bằng cách đọc lại source không?

**Read model là một hợp đồng truy vấn được version hóa**, không phải bảng dữ liệu thứ hai để nhận mọi write vô điều kiện.

### 3.2. Khóa ổn định và ranh giới tenant

Ví dụ document ID:

```text
searchDocumentId = tenantId + "|" + productId
                  = tenant-a|SKU-42
```

ID ổn định giúp replay cùng một entity không sinh duplicate. Nhưng ID ổn định **không đủ** để chống sự kiện cũ ghi đè bản mới; vẫn cần sourceVersion và cơ chế bảo vệ khi cập nhật.

## 4. Search document và các mô hình đọc khác nhau

Ví dụ một Product sinh ra ba projection:

| Projection | Key/shape | Truy vấn nó tối ưu |
| --- | --- | --- |
| `ProductSearch` | `tenantId + productId`, name text, tags, category filter | “Tìm bàn phím cơ, lọc theo nhãn” |
| `ProductCardCache` | `product-card:{tenantId}:{productId}` → JSON nhỏ | “Vẽ thẻ sản phẩm vừa nhìn thấy” |
| `ProductsByCategory` | Partition `(tenantId, categoryId)`, clustering theo rank/productId | “Liệt kê sản phẩm của danh mục” |
| `CategoryGraph` | Node Product/Category, relationship `IN_CATEGORY` | “Sản phẩm gần các danh mục liên quan” |

Một thay đổi category có thể yêu cầu:

- **Search:** cập nhật `categoryIds` trên document.
- **Redis:** invalidation hoặc ghi lại cache card.
- **Cassandra:** xóa dòng ở partition danh mục cũ và tạo dòng ở partition mới.
- **Neo4j:** xóa quan hệ cũ và tạo quan hệ mới.

Các thao tác đó **không có ACID transaction tự động xuyên bốn stores**. Java cần định nghĩa source state version, sự kiện đủ thông tin hoặc cách tải state mới nhất, trình tự xử lý, idempotency và reconciliation cho từng projection.

### 4.1. Tránh cập nhật incremental khi không thể làm an toàn

Với read model kiểu `categoryCount += 1`, xử lý duplicate event sẽ đếm hai lần, còn out-of-order delete/insert có thể đếm sai. Nếu domain không bắt buộc latency thấp, một phương án đơn giản hơn là **tính lại count từ source/authoritative snapshot**, hoặc duy trì ledger/transactional dedupe để mỗi event chỉ làm delta đúng một lần trong ranh giới store tương ứng.

“Ghi lại trạng thái mới nhất của Product” thường dễ idempotent hơn “cộng thêm 1 vào một counter” khi consumer có thể nhận event nhiều lần.

## 5. Bốn cách ghi nguồn và cập nhật projection

### 5.1. Dual write trực tiếp

```java
productRepository.save(product);  // MongoDB
searchClient.index(searchDoc);    // Elasticsearch
```

Ưu điểm: đơn giản để demo hoặc công cụ nội bộ chấp nhận sửa thủ công. Nhược điểm: có cửa sổ crash/lỗi giữa hai calls, commit khác nhau, timeout không rõ outcome, và không có transaction chung. Đổi thứ tự hai lời gọi **không loại bỏ cửa sổ lỗi**.

### 5.2. Transactional outbox

Trong **cùng transaction của nguồn dữ liệu**:

```text
BEGIN TRANSACTION
  UPDATE Product V17 -> V18
  INSERT Outbox event ProductChanged(V18)
COMMIT
```

Sau commit, worker chuyển outbox event sang search/read models. Nếu worker chết, event vẫn ở outbox để đọc lại. Nếu worker đã ghi search rồi chết trước ACK outbox, event có thể được xử lý lại: consumer phải idempotent.

**Điều kiện cốt lõi:** Outbox và business write phải nằm trong **cùng atomic transaction thực sự được source store hỗ trợ**. MongoDB multi-document transactions đòi deployment/cấu hình transaction thích hợp; một Java method đặt `@Transactional` nhưng sử dụng hai nguồn session khác nhau không chứng minh hai writes atomic.

### 5.3. CDC/change streams

Một CDC connector hoặc Java client theo dõi change log của nguồn, chuyển insert/update/delete thành event. Với MongoDB có Change Streams trên topology hỗ trợ; việc resume phụ thuộc resume token/oplog history và sự kiện hệ thống. Với Cassandra/Redis/Neo4j, khả năng capture phụ thuộc tính năng và cấu hình/connector cụ thể, không coi mọi database có một CDC API đồng nhất.

Ưu điểm: giảm nhu cầu sửa command path để viết explicit outbox. Nhược điểm: cần lưu position/resume token, có thể thiếu đủ **ngữ cảnh nghiệp vụ** (actor, reason, before-image), và phải xử lý retention/lỗi resume. Với document delete, dữ liệu đầy đủ thường không còn trong event nếu không có pre-image hoặc soft delete/tombstone đã thiết kế.

### 5.4. Polling theo updatedAt hoặc rebuild định kỳ

Một worker có thể query:

```text
WHERE updatedAt > lastSeen
ORDER BY updatedAt, _id
LIMIT 1000
```

Nhưng polling watermark như vậy **không an toàn tuyệt đối** nếu timestamp có độ chính xác không đủ, clock skew, update đến muộn, query phân trang không ổn định hoặc bản ghi **bị hard delete** trước khi được quét. Cần overlap window, tie-breaker, dedupe, tombstones và reconciliation; ngay cả như vậy phải chứng minh không bỏ sót theo write semantics.

Snapshot/rebuild định kỳ có thể phù hợp với dữ liệu nhỏ, thay đổi ít hoặc khi không có CDC/outbox. Nó giảm độ mới và tăng chi phí quét nguồn; không phải thay thế mặc định cho change log khi cần đồng bộ liên tục.

### 5.5. So sánh quyết định

| Cơ chế | Không bỏ sót khi crash? | Độ phức tạp | Phù hợp |
| --- | --- | --- | --- |
| Dual write không transaction | **Không bảo đảm** | Thấp ban đầu, cao khi phục hồi | Demo/projection có thể rebuild thủ công |
| Transactional outbox | Có thể thiết kế đáng tin nếu source+outbox cùng transaction | Trung bình–cao | Domain events có ngữ cảnh, cần durability |
| CDC/change stream | Có thể đáng tin với checkpoint, retention và recovery | Trung bình–cao | Đồng bộ biến đổi nguồn tự động |
| Polling updatedAt | Cần chứng minh điều kiện không bỏ sót | Trung bình | Dữ liệu nhỏ, soft delete, mức tươi vừa phải |
| Periodic full rebuild | Kết quả cuối có thể khớp tại một thời điểm nếu scan đầy đủ | Chi phí scan/cutover | Index dễ tái dựng, có maintenance window |

**Không có hàng nào tự cấp exactly-once xuyên nhiều hệ.** Thiết kế thực tế thường chấp nhận **at-least-once delivery + idempotent sink + reconciliation**.

## 6. Transactional outbox: hợp đồng event tối thiểu

Một sự kiện nên có identity và version rõ:

```json
{
  "eventId": "evt-tenant-a-SKU-42-v18",
  "eventType": "ProductChanged",
  "aggregateType": "Product",
  "tenantId": "tenant-a",
  "aggregateId": "SKU-42",
  "aggregateVersion": 18,
  "operation": "UPSERT",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T08:00:01Z",
  "traceId": "trace-472",
  "payload": {
    "name": "Bàn phím cơ A Pro",
    "published": true,
    "deleted": false,
    "categoryIds": ["cat-keyboards"]
  }
}
```

Phân biệt:

- `eventId`: định danh **một logical event**, giữ ổn định khi retry.
- `aggregateId`: khóa Product cần ghi projection.
- `aggregateVersion`: version tăng đơn điệu **trên cùng aggregate**, không phải thứ tự toàn cục giữa mọi Products.
- `operation`: UPSERT/DELETE/UNPUBLISH hoặc sự kiện nghiệp vụ khác.
- `occurredAt`: metadata quan sát; **không dùng thời gian đồng hồ làm CAS duy nhất**.
- `schemaVersion`: version của định dạng event, khác với version của Product hay version embedding.
- `payload`: có thể là **snapshot đầy đủ** hoặc **delta**; cần ghi rõ contract.

### 6.1. Event snapshot và event delta

**Snapshot event:**

```text
ProductChanged(version=18, completeSearchState={...})
```

Nếu xử lý trùng V18, ghi lại cùng search document có thể an toàn khi có version guard và không tạo external side effect. Nếu V17 đến sau V18, sink có thể từ chối V17.

**Delta event:**

```text
ProductPriceIncreasedBy(+10000, version=18)
```

Không thể bỏ qua V17 chỉ vì đã thấy V18 nếu V18 là delta phụ thuộc vào trạng thái V17. Consumer cần **phát tuần tự**, lưu processed event IDs/ledger hoặc rebuild từ nguồn. Đừng dùng chung một policy “giữ mỗi version lớn nhất” cho cả snapshot và delta.

### 6.2. Event chỉ chứa ID + version

Một lựa chọn tối giản là `ProductInvalidated(productId, version)`. Worker đọc lại bản Product hiện tại từ source rồi dựng projection mới. Cách này phù hợp read model **chỉ cần trạng thái mới nhất**, nhưng:

- State đọc được có thể ở version **cao hơn** event.
- Đọc lại source tạo thêm tải và có thể làm trễ pipeline.
- Nếu Product đã hard delete, worker cần tombstone/ledger để biết trạng thái bị xóa.
- Nếu projection cần audit lịch sử từng thay đổi, “chỉ đọc latest” **không** bảo đảm đủ mọi event.

Phải quyết định projection cần **latest-state semantics** hay **event-by-event semantics** trước khi chọn event envelope.

## 7. Java MongoDB: ghi Product và outbox trong một transaction

Đây là ví dụ **MongoDB Java Sync Driver**, với `Product` được lưu ở collection `products` và event ở `product_outbox` trong **cùng MongoDB deployment có hỗ trợ multi-document transactions**. Java service dùng một session cho cả hai writes và chỉ xem thay đổi đã thành công khi transaction commit thành công theo contract.

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.TransactionOptions;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

final class ProductCommandService {
    private final MongoClient mongo;
    private final MongoCollection<Document> products;
    private final MongoCollection<Document> outbox;

    ProductCommandService(
        MongoClient mongo,
        MongoCollection<Document> products,
        MongoCollection<Document> outbox
    ) {
        this.mongo = mongo;
        this.products = products;
        this.outbox = outbox;
    }

    void renameProduct(
        String tenantId, String productId,
        long expectedVersion,
        String newName,
        String stableEventId
    ) {
        String id = tenantId + "|" + productId;
        long nextVersion = expectedVersion + 1;

        var txOptions = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .build();

        try (ClientSession session = mongo.startSession()) {
            session.withTransaction(() -> {
                UpdateResult updated = products.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", id),
                        Filters.eq("sourceVersion", expectedVersion)
                    ),
                    Updates.combine(
                        Updates.set("name", newName),
                        Updates.set("sourceVersion", nextVersion),
                        Updates.set("updatedAt", Date.from(Instant.now()))
                    )
                );

                if (updated.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Product version conflict or missing"
                    );
                }

                Document event = new Document()
                    .append("_id", stableEventId)
                    .append("eventType", "ProductChanged")
                    .append("tenantId", tenantId)
                    .append("aggregateId", productId)
                    .append("aggregateVersion", nextVersion)
                    .append("operation", "UPSERT")
                    .append("status", "PENDING")
                    .append("createdAt", Date.from(Instant.now()));

                outbox.insertOne(session, event);
                return null;
            }, txOptions);
        }
    }
}
```

**Quan trọng:**

1. `products` và `outbox` dùng **chính cùng ClientSession/transaction**, không phải hai calls độc lập.
2. Product có `_id` định danh ổn định và `sourceVersion` để optimistic concurrency control.
3. Outbox `_id=stableEventId` là unique; cùng logical request không được tạo event ID mới khi HTTP retry chưa biết outcome.
4. `withTransaction` có thể retry transaction callback theo các transient error labels; **không gọi Elasticsearch, gửi email hoặc publish broker** bên trong callback, vì chúng không thuộc MongoDB transaction và có thể được gọi nhiều lần.
5. Nếu callback ném lỗi version conflict, transaction không được xem là thành công. Caller phải phân loại conflict và đối soát khi kết quả commit chưa rõ; không retry vô điều kiện với `expectedVersion` cũ.
6. `ReadConcern.SNAPSHOT` và `WriteConcern.MAJORITY` ở đây là lựa chọn có chủ đích trong điều kiện deployment hỗ trợ, **không** tự tạo bảo đảm end-to-end cho search index; read/write concern và topology phải được xác minh.
7. Khi event chỉ lưu ID/version, worker cần đọc lại Product hoặc dựng projection từ một event payload đáng tin. Ví dụ ưu tiên sự đơn giản và durability của outbox, chưa bao gồm dispatcher, lease, idempotent delivery hoặc reconciliation.

### 7.1. Tại sao commit nguồn + outbox là một điểm tựa?

```mermaid
sequenceDiagram
    participant API as Java command API
    participant M as MongoDB tx
    participant O as Outbox worker
    participant S as Search index
    API->>M: Update Product V18 + Insert Event V18
    M-->>API: Commit acknowledged
    Note over M,O: Event tồn tại bền vững nếu transaction commit
    O->>M: Claim/Read pending event
    O->>S: Index projected document V18
    S-->>O: Index ACK
    O->>M: Mark event processed / advance checkpoint
```

Nếu worker crash trước khi index, event còn lại. Nếu worker crash **sau khi index nhưng trước khi mark processed**, event sẽ chạy lại. Đây là lý do projection writer phải idempotent/version-aware. Khi mark processed, cũng phải phân biệt **index ACK** với **search refresh visibility**.

## 8. Đưa outbox vào worker và chuyển event an toàn

Một dispatcher đáng tin phải xử lý:

- **Claim/lease:** nhiều instances không cùng tự cho rằng mình sở hữu một event; dùng atomic claim hoặc broker group ownership.
- **Lease timeout:** worker chết thì job được lấy lại.
- **Retry attempts + nextAttemptAt:** lỗi transient thì backoff và jitter.
- **Poison event:** lỗi schema/permission cần quarantine/DLQ có tracking, không chặn cả partition vô thời hạn.
- **Per-aggregate ordering/version:** một event đến muộn không được ghi đè version mới.
- **Checkpoint/ACK:** chỉ xác nhận theo hợp đồng sau khi target đã nhận write hoặc đã xử lý conflict/dedupe có bằng chứng.
- **Capacity control:** batch size, bytes, queue depth, rate, in-flight và tenant fairness.

### 8.1. Sơ đồ trạng thái tối thiểu

```text
PENDING
  -> LEASED
      -> APPLIED (target ACK or verified already-newer state)
      -> RETRY_LATER (transient, retryable)
      -> UNKNOWN (lost response, must reconcile)
      -> QUARANTINED (terminal/schema conflict)
  -> PENDING after expired lease / recovery
```

**Không** gọi `APPLIED` chỉ vì Java đã *gửi* HTTP request. Nếu source event cần tạo 3 projections và yêu cầu “đồng bộ đủ 3” thì theo dõi **outcome theo từng target** thay vì một Boolean chung.

### 8.2. Một schema tiến độ cho nhiều đích

```json
{
  "eventId": "evt-tenant-a-SKU-42-v18",
  "productVersion": 18,
  "targets": {
    "search": {"status": "APPLIED", "attempts": 1},
    "redisCard": {"status": "PENDING", "attempts": 0},
    "cassandraCategory": {"status": "RETRY_LATER", "attempts": 2},
    "neo4jEdges": {"status": "APPLIED", "attempts": 1}
  }
}
```

Không nhất thiết lưu chính xác JSON này vào một DB. Nó là **hợp đồng tiến độ** giúp retry từng target, đo độ trễ và phát hiện sourceVersion bị tụt. Không bao giờ lấy “3/4 target xong” làm bằng chứng toàn workflow đã complete nếu business yêu cầu đủ bốn.

## 9. CDC: không bỏ sót position và không lấy latest state làm event lịch sử

Nếu dùng MongoDB Change Streams, cần hiểu:

- Change stream theo dõi các thay đổi được ghi nhận trên topology hỗ trợ; bắt đầu/resume theo **resume token** hoặc cơ chế start position tương ứng với driver/server.
- Lưu resume token/checkpoint vào một kho **bền vững** và gắn với target progress.
- Một worker crash sau khi index nhưng trước checkpoint sẽ nhận lại event: sink phải idempotent.
- Nếu checkpoint trước khi index thành công, worker crash sẽ làm **mất thay đổi**.
- Resume token không tồn tại vô hạn; oplog history/retention có thể không đủ, trường hợp không resume được cần **rebuild/reconciliation**, không chỉ thử mãi.
- Khi dùng chế độ `fullDocument: updateLookup`, document đầy đủ được tra cứu **tại thời điểm lookup**, có thể là trạng thái mới hơn event đang xử lý; không coi đó là before/after snapshot bất biến của thời điểm thay đổi.
- Delete event thường có key mà không có body hiện tại; muốn xử lý xóa chính xác phải giữ identity/tombstone hoặc cơ chế pre-images nếu được hỗ trợ và retention phù hợp.
- Change stream có thể bị invalidate do thay đổi collection/drop/rename tùy trường hợp; phải thiết kế path xử lý theo API/provider.

### 9.1. Mẫu thuật toán CDC consumer

```text
resumeToken = loadDurableCheckpoint()
stream = openChangeStream(resumeToken or validStartPosition)

for change in stream:
    eventId = stableIdentity(change._id/resumeToken)
    projectedMutation = normalizeChange(change)

    applyToTargetIdempotently(projectedMutation)
    persistDurableCheckpoint(change.resumeToken)

on exception:
    classify transient vs permanent vs resume-history-lost
    if transient: retry with backoff from last durable checkpoint
    if history lost: re-snapshot/reconcile, never silently skip gap
```

Đây là **giả mã**, không phải quy trình đủ cho mọi MongoDB transaction/sharding/topology. Khi nhiều source partitions/shards hoặc nhiều target consumers, checkpoint phải phản ánh chính xác ordering/ownership tương ứng. Nếu cần atomicity checkpoint+sink nhưng hai hệ không có transaction chung, dùng **idempotent application** để chịu được replay.

### 9.2. Event nguồn cần phân biệt “latest state” và “mỗi thay đổi”

Một search index thường cần phiên bản Product **mới nhất**. Nếu nhận event V18 rồi đọc nguồn đã thành V21, index trực tiếp V21 có thể hợp lệ cho latest-state projection. Nhưng nếu một read model đếm số lần thay đổi trạng thái hoặc lưu chuỗi lịch sử, bỏ V19/V20 là sai. Không dùng chung pipeline bỏ qua intermediate events cho mọi đích.

## 10. Định nghĩa trạng thái đồng bộ và SLO trước khi triển khai

Một thao tác đổi tên có thể đi qua:

```text
t0  MongoDB source commit Product V18
t1  Outbox/CDC event sẵn sàng cho consumer
t2  Consumer nhận/claim event
t3  Search index ACK ghi document V18
t4  Search refresh làm V18 visible cho truy vấn
t5  Redis cache invalidated/refreshed
t6  UI/browser không còn sử dụng kết quả cũ
```

Với search:

\[
L_{\text{source-to-index}} = t_3-t_0
\]

\[
L_{\text{index-to-search-visible}} = t_4-t_3
\]

\[
L_{\text{source-to-search-visible}} = t_4-t_0
\]

Mốc `t4` cần phép đo search thực tế theo document ID/version/query scope hoặc telemetry tương thích, không suy rằng nó bằng `t3` chỉ vì index ACK. Những timestamp được ghi trên nhiều máy cần xử lý **clock skew** khi tính độ trễ. SLO có thể là “99% product updates searchable trong 10 giây kể từ source commit”, nhưng con số chỉ là ví dụ và phải đánh giá với workload/thực tế.

### 10.1. Hợp đồng API thân thiện với eventual consistency

```json
{
  "productId": "SKU-42",
  "sourceVersion": 18,
  "writeStatus": "COMMITTED",
  "searchProjectionStatus": "PENDING"
}
```

Đây là **API contract minh họa**, không phải response chuẩn MongoDB/Elasticsearch. Nếu client cần read-your-writes ngay sau save, có thể:

- Trả Product DTO mới ngay từ command response.
- Đọc chi tiết từ source of truth theo consistency policy thích hợp.
- Hiển thị trạng thái “đang cập nhật tìm kiếm”.
- Dùng operation/version status để xác nhận projection đã bắt kịp.
- Chỉ khi thật sự cần synchronous search visibility, cân nhắc barrier theo target/request với deadline và chi phí được chấp nhận.

Không biến mọi thao tác update thành **“đợi toàn bộ các projections của mọi store”** nếu UI không cần; điều đó mở rộng failure domain và làm latency command API phụ thuộc hệ tìm kiếm/cache.

## 11. Xây dựng initial backfill mà không làm mất thay đổi trực tuyến

Thách thức lớn nhất không phải copy 100.000 documents; mà là **đảm bảo những documents thay đổi trong khi copy không bị ghi đè hoặc bỏ sót**.

### 11.1. Cách sai: quét xong rồi mới mở CDC

```text
10:00:00 bắt đầu full scan MongoDB
10:00:05 Product A được quét, version=8
10:00:06 Product A update thành version=9
10:05:00 full scan hoàn tất
10:05:01 BẮT ĐẦU CDC từ đây
=> Product A V9 có thể không bao giờ được index.
```

Khoảng giữa snapshot/scan và start CDC tạo **gap mất event**.

### 11.2. Cách an toàn về ý tưởng: capture position trước, rồi snapshot và catch-up

Một quy trình:

1. **Thiết lập CDC position hợp lệ trước khi bắt đầu backfill**, hoặc bảo đảm event capture đã chạy và lưu position bền vững. Không chỉ nhớ timestamp trong RAM.
2. Tạo index/read-model đích **mới**, chưa cutover vào đường đọc production.
3. Quét source theo phân trang/partition có checkpoint; ghi projection snapshot với `sourceVersion` và ID ổn định.
4. Trong suốt thời gian quét, giữ đủ change-log events **từ position đã chốt**, không để retention xóa khoảng cần replay.
5. Replay/catch-up mọi events từ mốc đó, xử lý duplicate/out-of-order với version guard hoặc thứ tự nhất quán.
6. Khi backlog giảm dưới ngưỡng và index/read model đã đạt mức completeness/freshness yêu cầu, thực hiện validation.
7. **Cutover** query routing/alias có kiểm soát; tiếp tục consumer realtime và theo dõi lag.
8. Giữ phương án rollback/rebuild nếu phát hiện sai lệch.

```mermaid
flowchart TD
    A["Bắt đầu durable change capture\nlưu position P0"] --> B["Tạo index đích mới"]
    B --> C["Backfill source snapshots\nIDs + sourceVersion"]
    A --> D["Thu thập events từ P0\nkhông để retention hết"]
    C --> E["Replay / catch-up events\nidempotent & version-aware"]
    D --> E
    E --> F["Verify completeness,\nversion, tenant/ACL"]
    F --> G{"Lag và sai lệch đạt SLO?"}
    G -->|Có| H["Cutover read alias / routing"]
    G -->|Không| I["Fix/replay/reconcile"]
    I --> E
    H --> J["Continue live CDC\n+ alert + reconciliation"]
```

**Điểm tinh tế:** Không phải mọi source cung cấp một **transactionally consistent snapshot + log position** mặc định. Khi scan đang chạy có thể đọc từng document ở thời điểm khác nhau. Vì vậy quy trình phải chứng minh khả năng catch-up bằng log trước snapshot, bảo vệ version khi ghi và điều kiện khi chuyển target. Với MongoDB, cần chọn chiến lược snapshot/read concern, stream position, topology và oplog retention theo API thực tế; không gắn nhãn “exact snapshot” chỉ vì đã gọi `find()` một lần.

### 11.3. Khi event V9 đến trước snapshot V8

```text
CDC worker index Product A V9.
Backfill worker quét trễ và index Product A V8.

Nếu index writes unconditional:
  source cuối V9, search cuối V8  -> SAI.
```

Hai phương án:

- Dùng **atomic version guard** tại target để V8 không thể ghi đè V9.
- Hoặc thiết kế **phase barrier**: backfill hoàn tất trước khi replay V9, và không để live indexer cạnh tranh cùng document cho tới khi handoff an toàn. Vẫn cần chống replay duplicate/late events sau cutover.

### 11.4. Hard delete trong khi backfill

```text
Source có Product X ở lúc P0.
X bị hard-delete lúc backfill đang quét.
Scanner có thể từng ghi X vào index.
Nếu không replay DELETE từ log P0:
  index chứa phantom X mãi.
```

Một source chỉ cung cấp updatedAt polling mà không có tombstone/change log có thể **không phát hiện hard deletes**. Cần soft delete, deletion journal hoặc reconciliation full-key diff theo chính sách phù hợp.

## 12. Version và thứ tự: bảo vệ read model trước event cũ

Ví dụ event đến đích theo thứ tự:

```text
Product A V20 UPSERT
Product A V22 UPSERT
Product A V21 UPSERT (đến muộn)
```

Nếu sink unconditional upsert, V21 có thể ghi đè V22. **At-least-once delivery** cũng có thể phát lại V20/22.

### 12.1. Version guard đúng là một phép cập nhật atomic

Một policy cho **snapshot events**:

```text
if incomingVersion > storedVersion:
    apply replacement + store incomingVersion atomically
else if incomingVersion == storedVersion:
    verify same logical payload/event or classify duplicate
else:
    ignore stale event / record observation
```

Không an toàn nếu Java làm:

```text
GET currentVersion
if incomingVersion > currentVersion:
    unconditional PUT(newState)
```

Hai workers có thể cùng đọc version cũ, worker version thấp PUT sau worker version cao. Cần **condition tại server**, **single-writer per key**, hoặc **transaction/lock** có phạm vi phù hợp.

### 12.2. Version theo aggregate, không phải clock toàn hệ

`aggregateVersion=21` của Product A không được so với version 21 của Product B như một total order. Nếu một read model ghép Product–Category, phải xác định version của **hai aggregate** và chính sách eventual merge/reconciliation. Không coi `occurredAt` của hai JVMs là nguồn thứ tự đủ tin cậy cho concurrent writes.

### 12.3. DynamoDB/Cassandra/Redis/Neo4j có cơ chế khác nhau

| Đích | Cơ chế bảo vệ phiên bản cần cân nhắc | Giới hạn |
| --- | --- | --- |
| MongoDB read model | `updateOne` có filter version/atomic CAS theo document | Khi upsert thiếu item, cần thiết kế uniqueness/race |
| DynamoDB | `ConditionExpression` trên `PutItem/UpdateItem` | `BatchWriteItem` không hỗ trợ per-item condition |
| Redis | Lua/Functions hoặc thao tác atomic có kiểm tra version trong phạm vi key/shard | Không có atomic transaction xuyên các stores |
| Cassandra | LWT conditional update nếu cần CAS | Cost/consistency/partition scope cần đánh giá |
| Neo4j | Transaction+constraint và phiên bản node/quan hệ | Cần hiểu lock/transaction conflict/retry |
| Elasticsearch/OpenSearch | External versioning hoặc `if_seq_no/if_primary_term` theo API/version | External version và hard-delete retention có nuance riêng |

Đừng tự tạo một API `upsertIfNewer` giả định mọi store có semantics giống nhau. Adapter mỗi target phải tài liệu hóa điều kiện được áp và cách xử lý conflict/replay.

## 13. Elasticsearch/OpenSearch: projection phục vụ truy vấn

Một index mới có thể được tạo với mapping phù hợp:

```http
PUT /products-v2
Content-Type: application/json

{
  "settings": {
    "index": {
      "refresh_interval": "1s"
    }
  },
  "mappings": {
    "properties": {
      "tenantId": {"type": "keyword"},
      "sku": {"type": "keyword"},
      "name": {"type": "text"},
      "description": {"type": "text"},
      "categoryIds": {"type": "keyword"},
      "published": {"type": "boolean"},
      "deleted": {"type": "boolean"},
      "sourceVersion": {"type": "long"},
      "sourceUpdatedAt": {"type": "date"}
    }
  }
}
```

- `tenantId`, `sku`, `categoryIds` dùng exact filter nên kiểu `keyword` thường thích hợp; `name` và `description` dùng text analyzer.
- `sourceVersion` là thông tin **theo Product**, giúp điều tra projection lag/order. Nó không tự tạo CAS nếu sink bỏ qua.
- `deleted` hoặc `published` giúp loại Product khỏi search result, nhưng index có thể trễ; với quyền truy cập nghiêm ngặt, kiểm tra nguồn authoritative trước khi trả nội dung.
- Tên index `products-v2` là ví dụ **versioned physical index**; query nên đi qua **read alias** được vận hành cẩn thận.
- `refresh_interval=1s` chỉ là cấu hình minh họa, không bảo đảm mọi cập nhật visible sau đúng 1 giây.

### 13.1. Query có filter tenant

```http
POST /products-read/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        {"match": {"name": "bàn phím cơ"}}
      ],
      "filter": [
        {"term": {"tenantId": "tenant-a"}},
        {"term": {"published": true}},
        {"term": {"deleted": false}}
      ]
    }
  },
  "size": 20
}
```

Query minh họa được thực thi trên read alias `products-read` sau khi alias được cấu hình trỏ đúng physical index. Java không nhận `tenantId` từ body rồi tin ngay; lấy từ authenticated principal/trusted policy. Authorization nhạy cảm cần kiểm tra thêm ở nguồn/policy trong trường hợp projection chưa bắt kịp lệnh thu hồi.

### 13.2. Index ACK, refresh và search-visible là ba mốc khác

```text
t0 MongoDB source commit V18
t1 Search engine ACK index document V18
t2 Refresh làm V18 visible cho _search
```

Với Elasticsearch/OpenSearch, response index thành công **không mặc định** có nghĩa mọi `_search` ngay sau đó đã nhìn thấy thay đổi nếu refresh chưa chạy. `GET _doc/id` có đường đọc realtime theo API, khác với search; nó không đo chính xác search visibility. Một số request hỗ trợ `refresh=wait_for` hoặc `refresh=true`; dùng có chủ đích vì ảnh hưởng latency/throughput, đặc biệt khi chạy bulk/rebuild.

### 13.3. Mapping/version thay đổi cần rebuild

Đổi analyzer, field type hoặc embedding dimension có thể cần tạo index mới rồi reindex. Đừng sửa mapping bừa trên live index và coi một update `sourceVersion` sẽ khắc phục mọi khác biệt. Thiết kế schemaVersion của projection, chạy dual-read validation, rồi cutover alias khi target đạt tiêu chí.

## 14. Java: ghi search projection có version do nguồn cấp

Ví dụ một **snapshot projection** dùng Elasticsearch Java API Client kiểu 8.x/9.x tương thích. Tên package/enum và request options cần pin theo client/server version được sử dụng. Mã minh họa việc **đưa phiên bản nguồn vào thao tác ghi**, thay vì đọc version rồi index unconditional.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

record ProductSearchDoc(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion,
    java.time.Instant sourceUpdatedAt
) {
    String documentId() {
        return tenantId + "|" + sku;
    }
}

final class ProductProjectionWriter {
    private final ElasticsearchClient search;

    ProductProjectionWriter(ElasticsearchClient search) {
        this.search = search;
    }

    IndexResponse writeSnapshot(ProductSearchDoc doc)
            throws Exception {
        if (doc.sourceVersion() < 1L) {
            throw new IllegalArgumentException(
                "Expected positive sourceVersion"
            );
        }

        return search.index(i -> i
            .index("products-write")
            .id(doc.documentId())
            .version(doc.sourceVersion())
            .versionType(VersionType.External)
            .document(doc)
        );
    }
}
```

**Diễn giải:** Với external versioning kiểu `external`, một document write thường chỉ được chấp nhận khi phiên bản incoming **lớn hơn** version mà engine đang giữ cho ID ấy. Nếu V18 đã áp mà consumer replay V18, write có thể trả **version conflict** thay vì silent success. Nếu V17 đến sau V18, nó cũng có thể conflict. **Không xử lý mọi HTTP 409 là “đã xử lý thành công”**: phải đối soát ID/version/payload hoặc áp policy xác nhận có phiên bản bằng/cao hơn khi invariant cho phép.

Các giới hạn:

- `sourceVersion` phải tăng đơn điệu trên **cùng document ID**, trong phạm vi số phiên bản mà engine hỗ trợ.
- External versioning và `if_seq_no/if_primary_term` là **hai cơ chế khác nhau**; không trộn hoặc sử dụng số version của MongoDB làm seq_no Elasticsearch.
- Để chống late upsert sau delete, nên giữ **logical tombstone document** với `deleted=true` và version mới hơn, ít nhất trong khoảng replay/rebuild policy. Hard delete có cơ chế version retention/garbage collection riêng, không bảo vệ mọi replay cũ vô thời hạn.
- Một HTTP/network timeout có thể xảy ra **sau khi index thành công**; retry cùng version có thể conflict. Phải phân biệt conflict do duplicate với conflict thực sự cần điều tra.
- Index write ACK không có nghĩa search visibility ngay; nếu cần xác nhận bằng query, dùng kiểm tra search-visible theo document ID/version và deadline.
- Client OpenSearch dùng package/version API riêng; ví dụ này **không** phải lời hứa có thể thay Elasticsearch Client bằng OpenSearch Client mà không đổi code.

**Đối với sink không hỗ trợ version guard:** Có thể serialize writes theo ID bằng key-partitioned consumer, dùng transaction/conditional write của sink, hoặc giữ authoritative projection ledger. Nhưng “worker A đã đọc version mới rồi PUT” không an toàn nếu writer khác cũng có thể ghi cùng ID.

## 15. Java bulk indexing: kiểm tra từng item, không chỉ HTTP response

Khi backfill hàng trăm nghìn Product, gửi từng document qua một HTTP request thường tốn nhiều round-trip. Bulk API gom nhiều actions và phù hợp với worker ingestion, nhưng có một bẫy: **HTTP 200 của bulk không đồng nghĩa mọi item thành công**.

Ví dụ payload rút gọn của Elasticsearch/OpenSearch:

```http
POST /_bulk?refresh=false
Content-Type: application/x-ndjson

{"index":{"_index":"products-v2","_id":"tenant-a|SKU-42"}}
{"tenantId":"tenant-a","sku":"SKU-42","name":"Bàn phím A Pro","sourceVersion":18,"deleted":false}
{"index":{"_index":"products-v2","_id":"tenant-a|SKU-43"}}
{"tenantId":"tenant-a","sku":"SKU-43","name":"Chuột B","sourceVersion":7,"deleted":false}
```

Body Bulk API là **NDJSON** (mỗi dòng một JSON object, có newline đúng quy tắc), không phải một mảng JSON. Một item có thể thành công, item khác có thể bị 429 do quá tải hoặc 400 do mapping/schema; Java phải kiểm tra từng kết quả.

### 15.1. Elasticsearch Java API Client: đối chiếu từng item

Đoạn dưới dùng **Elasticsearch Java API Client**, *không* dùng AWS SDK DynamoDB hay MongoDB driver để gọi Bulk API. Mục tiêu là minh họa tương quan **input operation → response item**; tên types/options cần kiểm chứng theo phiên bản client đang dùng.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;

import java.util.List;

record IndexAction(ProductSearchDoc document) {}

static void sendBulk(
    ElasticsearchClient client,
    List<IndexAction> actions
) throws Exception {
    BulkRequest.Builder builder = new BulkRequest.Builder();

    for (IndexAction action : actions) {
        ProductSearchDoc doc = action.document();
        builder.operations(op -> op.index(i -> i
            .index("products-write")
            .id(doc.documentId())
            .document(doc)
            .version(doc.sourceVersion())
            .versionType(VersionType.External)
        ));
    }

    BulkResponse response = client.bulk(builder.build());

    if (response.items().size() != actions.size()) {
        throw new IllegalStateException(
            "Unexpected bulk result cardinality"
        );
    }

    for (int i = 0; i < response.items().size(); i++) {
        var item = response.items().get(i);
        IndexAction original = actions.get(i);

        if (item.error() == null) {
            recordApplied(original);
        } else if (item.status() == 429 ||
                   item.status() == 503) {
            scheduleRetry(original);  // Backoff, budget, idempotency.
        } else if (item.status() == 409) {
            verifyCurrentVersionAndClassify(original);
        } else {
            quarantine(original, item.error());
        }
    }
}
```

Trong ví dụ, `recordApplied`, `scheduleRetry`, `verifyCurrentVersionAndClassify` và `quarantine` là **các methods của worker cần triển khai**, có durable state theo operation ID. Chúng không phải methods của Elasticsearch SDK.

**Những điều phải làm thêm trong production:**

- Giới hạn số actions, kích thước bytes, in-flight bulk calls và deadline.
- Nếu **cả bulk call mất response**, không có danh sách per-item outcomes đáng tin: đánh dấu `UNKNOWN` và đối soát hoặc replay theo contract version-safe.
- Không retry mapping error, unauthorized error hay document vượt giới hạn như thể chúng là throttling.
- Với version conflict 409, kiểm tra target đang ở version bằng/cao hơn hay có conflict thực sự. Không xem tất cả conflicts là success.
- Lưu checkpoint chỉ sau khi item được xác nhận applied, được xác minh đã superseded an toàn, hoặc có durable recovery state.
- Cần cân nhắc `refresh=false` cho ingestion throughput; index ACK và search-visible vẫn là hai mốc khác nhau.
- Mã sử dụng API theo kiểu tham chiếu; không coi code là đã build/test trên dependency thực vì bài này không chạy build theo bước soạn nội dung.

### 15.2. Kết quả partial và retry tập con

```text
Bulk input:
  [A V8, B V7, C V2, D V6]

Bulk response:
  A -> success
  B -> 429 (retryable)
  C -> 400 mapping error (terminal until schema fixed)
  D -> 409 external version conflict

Next:
  không gửi lại A
  retry B có backoff
  C -> quarantine + alert
  D -> verify target version / mark superseded nếu hợp lệ
```

Không tạo một vòng `retryAll(actions)` chỉ vì `response.errors()==true`. Ngoài chi phí, việc phát lại unconditional writes có thể làm đảo ngược phiên bản dữ liệu mới hơn.

### 15.3. Một index ACK không bảo đảm kết quả search xuất hiện ngay

Search engine thường gần thời gian thực: đã nhận và xử lý index request nhưng `_search` có thể chỉ nhìn thấy thay đổi sau một lần **refresh**. Với use case “vừa lưu và tìm thấy ngay” có thể cân nhắc `refresh=wait_for` trên đường ghi cần thiết, nhưng không đặt `refresh=true` lên **mọi bulk trong backfill** để khỏi làm giảm throughput và tăng segment overhead.

## 16. Bản dịch nguồn → projection phải xác định và kiểm chứng được

Một **projector** nhận Product/source event rồi tạo target document. Nếu cùng một `Product V18` được xử lý lại, nó nên tạo cùng một logical projection.

Ví dụ Java mapping:

```java
record SourceProduct(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion
) {}

record SearchProduct(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion
) {}

static SearchProduct toSearchProduct(SourceProduct source) {
    return new SearchProduct(
        source.tenantId(),
        source.sku(),
        source.name(),
        source.description(),
        java.util.List.copyOf(source.categoryIds()),
        source.published(),
        source.deleted(),
        source.sourceVersion()
    );
}
```

**Properties quan trọng:**

- **Deterministic:** cùng source snapshot/version cho cùng giá trị projection theo schemaVersion.
- **Pure mapping:** không gửi email/publish broker/ghi DB ngay trong mapper.
- **Field allowlist:** chỉ copy field cần để search, không vô tình sao chép bí mật.
- **Stable ID:** tenant + product ID; các retries không sinh duplicate.
- **Version-aware:** không đọc event V17 nhưng gắn nguồn V18 vào document nửa cũ nửa mới.
- **Schema migration:** có version hóa projector và khả năng rebuild khi mapping mới.
- **Locale/normalization:** quy tắc chuẩn hóa tên/tags/ngôn ngữ nhất quán với analyzer/query.

### 16.1. Phụ thuộc dữ liệu danh mục: join có thể làm projection không ổn định

Giả sử Product V18 có `categoryId=C`, còn tên Category cũng có version. Projector đọc Category.name từ một hệ khác để nhúng vào search document:

```text
Product V18  -> Category C version 7, name="Keyboard"
Product V18  -> Category C version 8, name="Mechanical keyboard"
```

Hai lần replay Product V18 có thể tạo **hai projection khác nhau** nếu mapper fetch danh mục hiện hành. Muốn deterministic hơn, có thể:

1. Chỉ index `categoryId`, đọc tên hiển thị qua source/read model riêng.
2. Ghi thêm `categoryVersion` vào event hoặc snapshot dữ liệu phụ trợ theo source.
3. Khi Category thay đổi, phát sự kiện **reproject affected products** có thể backfill/reconcile.
4. Chấp nhận eventual consistency có chủ đích, nhưng định nghĩa cách phát hiện/ràng buộc freshness.

Không gọi một phép join từ MongoDB sang Neo4j/Redis trong worker là “đọc nhất quán xuyên kho”; đó là một tập các reads theo consistency riêng.

### 16.2. Một event thay đổi có thể ảnh hưởng nhiều documents

Nếu Category đổi tên và 20.000 Product search documents nhúng `categoryName`, chỉ reindex bản thân Category sẽ **không** làm các Product tự cập nhật. Event cần kích hoạt fan-out có giới hạn hoặc thiết kế index không denormalize field đó. Fan-out phải có queue/checkpoint, bounded concurrency và tránh hot partitions.

## 17. Redis read model: cập nhật cache không đồng nghĩa bảo vệ dữ liệu

Redis có thể giữ `product-card:{tenant}:{sku}` cho chi tiết sản phẩm. Có hai chiến lược cơ bản:

- **Invalidate:** Khi Product đổi, xóa cache key. Lần đọc tiếp theo load từ MongoDB authoritative rồi cache lại.
- **Update projection:** Worker ghi `ProductCard V18` vào cache, giảm miss traffic nhưng cần version/ordering guard.

### 17.1. Invalidate có thể đơn giản hơn ghi giá trị mới

```text
MongoDB Product V18 commit
Outbox event V18
Consumer DELETE product-card key
Next read -> MongoDB V18 -> fill cache
```

Nhưng race vẫn tồn tại:

```text
Reader bắt đầu đọc MongoDB V17
Consumer invalidates cache
Reader hoàn thành và SET cache V17
=> cache lại stale sau invalidation
```

Muốn loại rủi ro khi cần freshness nghiêm ngặt, dùng **versioned cache write** hoặc cache-aside protocol có kiểm tra sourceVersion; TTL một mình chỉ giới hạn thời gian stale chứ không ngăn race.

### 17.2. Atomic version check theo một key

Với Redis hash, có thể dùng Lua/Function thực hiện kiểm tra `sourceVersion` và ghi các fields trong **một thao tác atomic** trên key phù hợp:

```lua
-- KEYS[1]: product-card key
-- ARGV[1]: incomingVersion; ARGV[2]: name
-- Ví dụ đào tạo: version trong phạm vi số nguyên
-- mà Lua number so sánh chính xác, không dùng cho
-- version vượt giới hạn biểu diễn số nguyên an toàn.
local existing = redis.call("HGET", KEYS[1], "sourceVersion")
if existing and tonumber(existing) >= tonumber(ARGV[1]) then
  return 0
end
redis.call(
  "HSET", KEYS[1],
  "sourceVersion", ARGV[1],
  "name", ARGV[2]
)
return 1
```

**Không** sao chép script này như lời giải hoàn chỉnh cho mọi model: cần xử lý TTL, các fields còn lại, schema, kiểm tra type, errors và Redis Cluster slot constraints. Khi key hết TTL, version guard cũng biến mất; một event cũ còn lưu trong queue có thể **tái tạo cache cũ** nếu consumer không có version ledger khác. Đặt chính sách retention/ordering và cân nhắc invalidate + refetch authoritative khi đơn giản hơn.

### 17.3. Cache stampede sau invalidate hàng loạt

Nếu 100.000 Products bị invalidated cùng lúc, hàng nghìn requests có thể đồng thời đọc MongoDB để refill. Dùng request coalescing/single-flight, TTL jitter, bounded refresh concurrency và rate limiting; không chuyển quá tải từ Redis sang MongoDB.

## 18. Cassandra read model: một thay đổi có thể yêu cầu xóa dòng cũ và chèn dòng mới

Với query “liệt kê Product theo Category”, bảng denormalized minh họa:

```sql
CREATE TABLE products_by_category (
    tenant_id text,
    category_id text,
    product_id text,
    product_name text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, category_id), product_id)
);
```

Một Product chuyển `categoryId=A → B`:

```text
Old:
  partition (tenant-a, A) có product X

New:
  partition (tenant-a, B) có product X

Projection cần:
  DELETE X ở partition A
  INSERT/UPDATE X ở partition B
```

Nếu event chỉ chứa category mới mà không có old category hoặc không đọc được state cũ an toàn, worker có thể **bỏ sót xóa dòng ở A**. Nếu duplicate/misordered events, product có thể còn ở cả A và B.

### 18.1. Những cách xử lý thay đổi khóa projection

- Event mang **before/after category IDs** hoặc một snapshot đầy đủ giúp worker biết dòng cần xóa.
- Duy trì **projection ledger** cho mỗi Product để biết những partition rows đã tạo trước đó.
- Dùng transaction/LWT trong phạm vi Cassandra hỗ trợ khi cần bảo vệ một điều kiện cụ thể; không giả định transaction ACID xuyên nhiều partitions như một RDBMS.
- Nếu dùng tombstone/delete, đánh giá compaction và resurrection khi writes đến sai thứ tự.
- Chạy reconciliation định kỳ để loại **orphan rows** và bổ sung rows còn thiếu.

**Lưu ý:** CQL `BATCH` không phải công cụ tự động giúp batch cross-partition tăng throughput hoặc tạo distributed transaction xuyên MongoDB và Cassandra. Cần hiểu write timestamps, consistency level, TTL và idempotent statement behavior khi retry.

### 18.2. Đồng bộ không biến bảng Cassandra thành full-text search

Cassandra projection tốt cho **query có partition key và clustering pattern rõ**. Nếu người dùng tìm một cụm từ tự nhiên trên toàn danh mục, cần search engine hoặc index thích hợp. Không thêm một bảng Cassandra denormalized mà hy vọng nó tự thay Elasticsearch.

## 19. Neo4j graph projection: danh tính node và tính đúng đắn của cạnh

Trong Neo4j, Product và Category có thể được biểu diễn:

```cypher
MERGE (p:Product {tenantId: $tenantId, productId: $productId})
SET p.name = $name,
    p.sourceVersion = $sourceVersion

MERGE (c:Category {tenantId: $tenantId, categoryId: $categoryId})
MERGE (p)-[:IN_CATEGORY]->(c)
```

Đây chỉ là ví dụ **upsert cấu trúc**; nếu Product đã rời danh mục cũ, việc chỉ `MERGE` cạnh mới sẽ để lại **cạnh cũ**. Ngoài ra, nếu event cũ đến sau, `SET p.sourceVersion` unconditional có thể ghi ngược sourceVersion và thêm quan hệ cũ.

Một projection graph đúng cần:

- Constraint/index cho khóa node và tính duy nhất phù hợp (ví dụ tenantId + productId).
- Một **write transaction** cập nhật node cùng các cạnh liên quan ở phạm vi được hỗ trợ.
- Version guard hoặc per-product sequencer, không chỉ câu lệnh `MERGE`.
- Biết **tập category IDs mong muốn** để xóa những cạnh không còn hợp lệ một cách có chủ đích, tránh `DETACH DELETE` nhầm các quan hệ khác.
- Quy tắc khi xóa Product, Category hoặc thay quyền truy cập.
- Integration tests với duplicate và out-of-order event, cùng constraints để ngăn duplicated nodes/edges.

**Không suy ra** nếu MongoDB đã commit thì Neo4j transaction của projection đã commit. Mỗi đích có ACK/lag riêng.

### 19.1. Quan hệ nhiều-bên khiến sourceVersion không đơn giản

Một edge giữa Product và Category có thể do Product.categoryIds thay đổi, hoặc do Category bị xóa/ẩn. Worker cần xác định **nguồn quyết định của edge** và version của aggregate liên quan. Nếu hai nguồn thay đổi cùng lúc, không có một số Product.sourceVersion duy nhất đủ để diễn đạt toàn bộ trạng thái đồ thị mà chưa có thêm quy tắc hợp nhất.

## 20. Delete, unpublish, TTL và quyền truy cập

**Delete thường khó hơn insert/update** trong pipeline đồng bộ.

### 20.1. Soft delete và logical tombstone

Một lựa chọn:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "deleted": true,
  "published": false,
  "sourceVersion": 23
}
```

Worker gửi tombstone V23 vào search index để:

- Truy vấn lọc `deleted=false` không trả Product.
- Giữ version V23 ngăn event UPSERT V22 đến muộn tái tạo Product.
- Dễ đối soát trạng thái nguồn với projection.

Nhưng một tombstone cũng phải có retention/cleanup, index size và privacy policy. Nếu yêu cầu xóa dữ liệu nhạy cảm **ngay** khỏi search index, cần quy trình erasure riêng kèm chặn truy cập ở nguồn; không giữ dữ liệu nhạy cảm trong tombstone chỉ vì tiện versioning.

### 20.2. Hard delete và cửa sổ replay

```text
V22 UPSERT Product X
V23 DELETE Product X
V22 đến lại sau khi hard delete
```

Nếu target đã xóa hẳn và **không lưu version/tombstone**, V22 có thể được coi là insert hợp lệ. Khi dùng external versioning cùng hard delete, phải hiểu thời gian giữ thông tin phiên bản cho deleted document của engine; đó **không** là version ledger vô hạn.

Các lựa chọn: logical tombstone không chứa nội dung nhạy cảm, operation ledger được giữ đủ lâu, source authoritative check hoặc một quy trình rebuild có thể loại bỏ orphan.

### 20.3. Thu hồi quyền: độ trễ projection là vấn đề bảo mật

Nếu Product/tài liệu bị thu hồi quyền ở source V23 nhưng search vẫn giữ V22 trong vài giây, truy vấn search có thể còn trả ID/title/snippet cũ. Tùy tính nhạy cảm:

- Query API phải lọc tenant bằng danh tính đã xác minh, không dùng giá trị client nhập làm authority.
- Với nội dung nhạy cảm, **kiểm tra ACL/visibility trên authoritative state** trước khi trả full content/snippet hoặc đưa vào LLM/reranker.
- Nếu luật sản phẩm đòi thu hồi quyền gần tức thì, thiết kế denylist/cổng quyền độc lập với độ trễ search, hoặc thay đường phục vụ nội dung.
- Tách lệnh “unpublish không xuất hiện ở catalog” khỏi lệnh “xóa/ẩn nội dung nhạy cảm” nếu SLO khác nhau.
- Không log PII/ACL raw payload tại worker khi retry hoặc DLQ không có quyền truy cập phù hợp.

“Eventual consistency” không phải lý do hợp lệ để bỏ qua quyền truy cập.

## 21. Idempotency, at-least-once và kết quả ghi chưa rõ

Một thực tế:

```text
1. Consumer đọc event E18 từ queue.
2. Search index nhận document V18 và ACK.
3. Consumer crash trước khi ACK queue/checkpoint.
4. Event E18 được nhận lại.
```

Nếu sink dùng ID ổn định và version gate, event E18 có thể được phân loại **đã áp/superseded** an toàn. Nhưng không nên khẳng định đã áp chỉ vì lần ghi thứ hai trả 409; cần bằng chứng target version, payload hoặc contract cho phép bỏ qua event cũ.

### 21.1. Ba trạng thái phải khác nhau

| Trạng thái | Ý nghĩa | Điều kiện phục hồi |
| --- | --- | --- |
| **PENDING** | Chưa gửi hoặc chưa được dịch vụ nhận xử lý | Có thể gửi với retry policy |
| **PARTIAL** | Một nhóm actions có kết quả từng item rõ, còn tập chưa xong | Chỉ retry subset cần thiết |
| **UNKNOWN** | Gửi rồi mất response, không biết server đã làm gì | Đối soát hoặc replay dựa trên idempotency/version |
| **APPLIED** | Target đã xác nhận áp phiên bản phù hợp | Advance target checkpoint |
| **SUPERSEDED** | Phiên bản mới hơn đã hiện diện và projection chỉ cần latest state | Có thể bỏ event cũ nếu policy cho phép |
| **QUARANTINED** | Schema/logic conflict không thể tự xử lý | Alert và điều tra, không retry vô hạn |

### 21.2. Không phải delta event nào cũng được bỏ nếu superseded

Với **latest-state snapshot projection**, nếu Product V23 đã index thì Product V22 có thể được bỏ. Với **read model cộng tổng tiền/đếm sự kiện**, bỏ qua một delta có thể khiến kết quả sai; phải có processed-event ledger/atomic idempotency hoặc rebuild từ authoritative state.

### 21.3. Broker exactly-once không biến multi-store writes thành transaction

Một broker có thể cung cấp các tính năng exactly-once trong **phạm vi log/transaction của broker**, nhưng MongoDB, Elasticsearch, Redis, Cassandra và Neo4j không tự tham gia cùng một ACID transaction. Đầu ra “effectively once” thường đạt nhờ **operation ID + transactional local write/conditional version + at-least-once delivery + reconciliation**, với invariant được kiểm chứng cho từng target.

## 22. Retry, throttling và dead-letter khi tạo projection

Khi nhiều projection consumers cùng bùng tải, chúng có thể làm quá tải MongoDB source hoặc Elasticsearch sink. Phải kiểm soát **offered load**, không chỉ số workers.

Một policy:

```text
Batch size                 = 250 documents (ví dụ, còn giới hạn bytes)
Max in-flight bulk calls  = 4 per worker
Overall attempt budget    = 5 attempts
Base backoff              = 100 ms
Max backoff               = 2 s
Jitter                    = full jitter
Per-job deadline          = configurable
DLQ                      = schema/permission/terminal errors
Durable progress          = per event / per target
```

Các số chỉ để **thảo luận và benchmark**, không phải khuyến nghị áp thẳng cho mọi cluster.

### 22.1. Lỗi retryable khác lỗi terminal

| Lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Transient throttle | 429, queue/rejection/capacity tạm thời | Backoff+jitter, giảm concurrency/rate |
| Transient network | Kết nối gián đoạn trước/sau request | Xác định outcome, retry idempotent |
| Mapping/type error | `sourceVersion` là string thay vì long | Quarantine, sửa schema/rebuild |
| Invalid document | Vi phạm dimension/required key | Quarantine/fix source data |
| Version conflict | Incoming V22, target V23 | Phân loại stale/superseded theo contract |
| Auth/permission | Worker thiếu quyền index | Fix credentials/policy, không retry mù |
| CDC history loss | Resume token không còn hợp lệ | Re-snapshot/catch-up, không skip gap |
| Source read overload | Worker đọc MongoDB quá nhanh | Throttle backfill, phân chia scan hợp lý |

### 22.2. Retry budget tổng

SDK có thể tự retry lỗi HTTP, ứng dụng retry bulk item, broker re-deliver event và outbox dispatcher retry. Nếu mỗi tầng thử nhiều lần, **số requests trên mạng** có thể tăng mạnh. Giới hạn attempts và deadline tổng, đo retry amplification và phân phối jitter ở nhiều workers.

### 22.3. Backfill phải nhường tài nguyên cho giao dịch chính

Khi chạy full scan trên MongoDB và index vào search, cần rate limiting ở cả **source reads** và **sink writes**. Không để backfill chiếm pool, hot partition hoặc shard capacity khiến command API của người dùng bị chậm. Dùng pause/resume/checkpoints và ưu tiên work tương tác khi thích hợp.

## 23. Reconciliation: bằng chứng rằng projection không drift

Chỉ theo dõi “queue lag = 0” chưa đủ. Consumer có thể xử lý nhầm mapping, bỏ item do lỗi hoặc ghi vào sai alias. Cần **đối soát** giữa nguồn và đích.

### 23.1. Các cấp độ kiểm tra

1. **Count by scope:** Số Products đang published trong tenant/category tại nguồn và số documents trong read model. Count lệch báo hiệu vấn đề, count bằng nhau **không** chứng minh chính xác.
2. **ID set diff:** Tìm missing/orphan document IDs ở source và target. Cần phân trang/bucket để không tải tất cả vào RAM.
3. **Version comparison:** So `sourceVersion` của từng Product; target thấp hơn nghĩa là lag/drift, target cao bất thường có thể do query sai target hoặc dữ liệu lỗi.
4. **Canonical checksum:** Hash trên một schema field allowlist đã chuẩn hóa deterministic (không chỉ hash JSON tùy thứ tự fields).
5. **Semantic checks:** Search mapping/analyzer có đúng? Cassandra row có nằm đúng category? Neo4j edges có thừa/thiếu?
6. **Permission tests:** Không lộ documents tenant khác; trạng thái thu hồi quyền được tôn trọng.

### 23.2. Reconciliation cần snapshot/watermark có ý nghĩa

Nếu nguồn liên tục thay đổi, count ở thời điểm A so với index ở thời điểm B có thể lệch **do độ trễ hợp lệ**. Đối soát nên:

- Ghi mốc snapshot/CDC watermark hoặc sourceVersion đang đánh giá.
- Cho một cửa sổ catch-up theo SLO trước khi kết luận drift.
- Đếm/so sánh theo stable identity và tenant.
- Kiểm tra sai lệch lặp lại trước khi reindex một cách tốn kém.
- Không chạy full scans vô hạn khiến source overload.

### 23.3. Repair có điều kiện

```text
Source Product X V25
Target Product X V23

Repair:
  đọc source V25
  upsert target X V25 bằng version guard
  đo lại search-visible status

Target có orphan Product Y:
  xác minh source đã xóa/chưa tồn tại
  áp tombstone/delete theo deletion policy
```

Repair worker cũng có thể race với live CDC worker; vì vậy **phải dùng cùng version/ordering contract**. Không dùng unconditional repair PUT khiến bản sửa nguồn mới hơn bị ghi đè.

## 24. Rebuild và chuyển alias không ngắt dịch vụ

Khi search mapping đổi, muốn xây lại index mà không chặn người dùng:

```text
products-v1  <- read alias products-read (đang phục vụ)
products-v2  <- backfill target mới
```

Quy trình gợi ý:

1. Định nghĩa target schema/mapping mới và query contract.
2. Tạo physical index `products-v2`, chưa đưa vào read alias.
3. Chốt CDC/outbox position P0 hợp lệ trước backfill.
4. Chạy backfill vào v2 với stable IDs và sourceVersion; xử lý partial bulk errors.
5. Catch-up events từ P0 đến gần live watermark; tránh event cũ ghi ngược.
6. Kiểm tra count, ID set, version sample, tenant filters, query relevance và search visibility.
7. Định nghĩa tiêu chí cutover: backlog/freshness, error rate, p95/p99, tính đầy đủ và nguồn quyền.
8. Chuyển **read alias** từ v1 sang v2 bằng thao tác quản lý alias được engine hỗ trợ; chú ý write alias/indexer routing vẫn phải chỉ tới đúng target.
9. Giám sát sau cutover; tiếp tục đồng bộ v2 và giữ phương án rollback/replay.
10. Chỉ xóa v1 sau thời gian retention/rollback được chấp nhận.

### 24.1. Alias atomic không tạo distributed transaction

Một số search engines hỗ trợ cập nhật nhiều alias actions atomically trong cluster theo API, nhưng đó **không** phải distributed commit giữa MongoDB và search. Ngay sau alias switch, những source commits mới vẫn có thể đang trong queue; cần version/freshness contract, không hứa “v2 luôn bằng MongoDB đến từng mili giây”.

### 24.2. Nếu worker vẫn ghi vào v1 sau cutover

```text
Search API đọc products-v2
Indexer vẫn ghi products-v1
=> v2 dần stale dù source liên tục thay đổi
```

Cần điều phối worker routing/version: **write alias** có thể được chuyển cùng kế hoạch, hoặc dual-index một thời gian với event offsets và checkpoints tách biệt. Không xem “backfill xong v2” là hoàn tất cho tới khi **live updates vẫn tiếp tục đến v2**.

### 24.3. Rollback không chỉ là đổi alias ngược

Nếu v1 không còn cập nhật sau cutover, rollback về v1 sẽ làm read model lỗi thời. Muốn rollback an toàn, giữ v1 bắt kịp events trong window rollback hoặc có phương án replay từ nguồn; theo dõi offset và chặn dữ liệu stale nếu vượt SLO.

## 25. Đo độ mới, tiến độ và chi phí vận hành

| Metric / tín hiệu | Nó nói gì? | Không tự chứng minh điều gì? |
| --- | --- | --- |
| `outbox_pending_count` | Số sự kiện đang chờ | Projection đã cập nhật đúng |
| `outbox_oldest_age_s` | Event cũ nhất chưa xong | Search-visible latency |
| `cdc_checkpoint_age_s` | Worker tụt bao xa theo thời gian | Có xử lý hết mọi item? |
| `cdc_resume_failures_total` | Số lỗi resume | Data drift thực tế |
| `projector_apply_latency_ms` | Thời gian xử lý từng event | Nguồn commit đến search-visible |
| `projection_bulk_partial_errors` | Số item lỗi trong bulk | Số logic events bị mất |
| `projection_conflicts_total` | Version conflicts | Tất cả conflicts đều hợp lệ |
| `projection_unknown_outcomes` | Mất ACK/timeout chưa đối soát | Thao tác chắc chắn chưa ghi |
| `projection_source_to_ack_ms` | Source commit → target ACK | Query có thấy document chưa |
| `projection_source_to_visible_ms` | Source commit → query thấy version | Quyền nguồn đã được tôn trọng |
| `projection_version_lag` | Source vs target version trên cùng ID | Các field mapping có chính xác |
| `projection_reconciliation_mismatches` | Drift phát hiện qua đối soát | Nguyên nhân drift |
| `projection_repair_success_total` | Repair có xác nhận | Repair không gây stale overwrite |
| `projection_queue_depth` | Số messages đang chờ trong transport | End-to-end goodput |
| `projection_target_throttle_ratio` | Sink báo overload | Source read còn headroom |
| `projection_job_completion_p99` | Thời gian hoàn tất workflow theo contract | Tính nguyên tử xuyên stores |

Tên trên là **metrics đề xuất tại tầng ứng dụng**, không khẳng định tất cả có sẵn trong MongoDB/Elasticsearch/Prometheus. Bên cạnh p50/p95/p99, nên quan sát **age của event cũ nhất**, error/DLQ và mức độ bao phủ (coverage), tránh bỏ các failed events ra khỏi mẫu đo làm đẹp SLO.

### 25.1. Log có đủ thông tin mà không lộ dữ liệu nhạy cảm

```text
eventId=evt-tenant-a-SKU-42-v18
aggregateIdHash=...
sourceVersion=18
schemaVersion=1
projection=products-search
targetIndex=products-v2
sourceCommitAt=...
consumerStartedAt=...
indexAckAt=...
visibleVersion=18
attempt=2
outcome=APPLIED
```

Không đưa raw product description, customer PII, access tokens hoặc document chứa bí mật vào metrics labels hay logs chưa được kiểm soát. Log event IDs có thể là dữ liệu nhạy cảm tùy tổ chức; dùng hash/tracing ID và retention phù hợp.

## 26. Quy trình điều tra một tài liệu bị thiếu hoặc cũ

Giả sử user báo sản phẩm `SKU-42` đã sửa nhưng search vẫn hiển thị tên cũ:

1. **Xác minh source:** MongoDB đã commit version mới chưa? Query theo đúng tenant/key/read concern.
2. **Xác minh event:** Outbox/CDC có event version mới? Nó có schema hợp lệ không?
3. **Xác minh vận chuyển:** Event đang trong queue, DLQ, lease timeout hay checkpoint nào?
4. **Xác minh worker:** Đã claim/ACK chưa, retry bao nhiêu lần, có lỗi mapping/authorization không?
5. **Xác minh target write:** Bulk per-item status, external version conflict, target concrete index và document ID.
6. **Xác minh ordering:** Event cũ có ghi đè? Có duplicate/replay? Có hard delete/tombstone?
7. **Xác minh search visibility:** GET realtime khác `_search`; refresh và index alias có đúng?
8. **Xác minh query:** Tenant filter, published/deleted status, analyzer, keyword/text và pagination.
9. **Xác minh cache/UI:** Redis/CDN/browser có giữ kết quả cũ không?
10. **Khắc phục:** Replay chính event/snapshot còn thiếu theo version guard; sửa mapping/alias; reconciliation nếu có gap; chỉ tăng refresh khi đúng nguyên nhân.

Nếu event đã **mất vì retention/oplog gap**, không được giả vờ rằng retry event ID cũ vẫn có thể đọc được. Bắt đầu một **rebuild/catch-up từ position hợp lệ** và ghi rõ phạm vi ảnh hưởng.

## 27. Kịch bản tổng hợp: chuyển danh mục khi đang rebuild search

**Bối cảnh:** MongoDB Product `SKU-42` từ category `A` sang `B`, version V18; hệ đang backfill index `products-v2` và cập nhật Cassandra `products_by_category`.

```text
10:00:00 CDC capture checkpoint P0 được lưu.
10:00:01 Backfill đọc Product V17, category=A.
10:00:02 MongoDB transaction commit Product V18, category=B
         và outbox event V18.
10:00:03 Live indexer gửi V18 vào search-v2.
10:00:04 Backfill ghi V17 vào search-v2.
10:00:05 Cassandra worker tạo row ở category=B.
10:00:06 Cassandra worker phải xóa row cũ ở category=A.
```

### 27.1. Sai lầm nếu không bảo vệ version

Nếu indexer/backfill đều unconditional, V17 ở 10:00:04 ghi đè V18. Nếu Cassandra worker chỉ INSERT vào B mà không DELETE ở A, một Product hiển thị ở hai danh mục. Nếu outbox event V18 bị đọc hai lần, một read model đếm danh mục bằng `count += 1` có thể sai.

### 27.2. Hợp đồng xử lý đúng

- **Search:** stable ID + external sourceVersion hoặc serialization/barrier phù hợp; V17 không ghi đè V18.
- **Cassandra:** event/snapshot đủ old/new category hoặc ledger để xác định row cũ; thao tác remove/upsert có idempotency/version policy.
- **Outbox:** V18 tồn tại cùng source commit, không mất khi worker crash; event ID không đổi khi replay.
- **Backfill:** đã capture từ P0 trước scan, catch-up V18 và những events khác trước cutover.
- **Validation:** source V18/category B; search V18/category B; Cassandra có B và không có A; read alias trỏ v2 sau cutover.
- **API:** người dùng có thể thấy category mới ở chi tiết trước khi danh sách search bắt kịp, theo SLO được công bố.

## 28. Kiểm thử tích hợp và fault injection

Unit test mapper không đủ; cần kiểm tra transaction, event delivery, sink version conflicts, refresh visibility và recovery trên môi trường phù hợp.

| Kịch bản | Cách tạo tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Source write + outbox commit | Cập nhật Product V18 trong transaction | Cả Product V18 và outbox V18 cùng commit |
| Transaction abort | Ném lỗi giữa update và insert outbox | Không tồn tại Product V18/outbox V18 commit một nửa |
| Version conflict | Hai writers cùng expectedVersion=17 | Một update thắng; conflict được phân loại |
| Dispatcher crash trước index | Claim event rồi kill worker | Lease hết hạn, event được lấy lại |
| Dispatcher crash sau index ACK | Kill trước checkpoint | Event replay an toàn, không duplicate document |
| Bulk partial response | Một action 429, một mapping error | Retry đúng action 429, quarantine mapping |
| Bulk timeout | Chặn response sau server xử lý | Outcome UNKNOWN, đối soát/replay version-safe |
| Duplicate event | Phát lại V18 nhiều lần | Không tạo duplicate IDs/side effects |
| Out-of-order event | Index V19 rồi V18 | V18 không ghi đè V19 |
| Snapshot vs live event | Backfill V17 hoàn tất sau event V18 | Target cuối vẫn V18 |
| Snapshot/CDC gap | Bắt CDC sau scan | Test phát hiện thiếu event, không xem là an toàn |
| Resume token hết hạn | Cho log retention không đủ | Rebuild/reconcile, không bỏ qua khoảng mất |
| Hard delete trong backfill | Xóa X sau P0, trước cuối scan | Target cuối không còn X |
| Logical delete | UPSERT V22, tombstone V23, replay V22 | Không tái tạo dữ liệu đã xóa |
| Category changed | Product chuyển A→B | Cassandra row A bị loại; row B tồn tại |
| Graph relationship changed | Category cũ→mới | Neo4j không có edge mồ côi |
| Redis invalidate race | Reader load V17, invalidate rồi SET V17 | Version guard/refetch ngăn stale cache theo policy |
| ACL revocation | Source thu hồi quyền, search chưa cập nhật | API không trả nội dung trái quyền |
| Wrong alias | Worker ghi products-v2, query products-v1 | Phát hiện target mismatch |
| Refresh lag | Index ACK trước search visible | SLO đo đúng source→visible, không dựa GET |
| Rebuild cutover | v2 bắt kịp P0+, validate, switch alias | Query đọc đúng index, live updates tiếp tục |
| Reconcile drift | Cố ý xóa một target document | Repair có version guard và audit trail |
| High CDC rate | Backfill và updates đồng thời | Không mất event, queue age trong SLO |
| Per-tenant scoping | Product ID trùng giữa hai tenants | Không ghi đè/rò lẫn dữ liệu |
| Event schema change | Consumer cũ nhận schema mới | Quarantine/compatibility rõ, không drop im lặng |
| Full replay | Reprocess outbox từ checkpoint cũ | Projection vẫn đúng latest state |
| Multi-target partial | Search ACK, Neo4j fail | Progress riêng từng target, không báo toàn bộ xong |

### 28.1. Test bắt buộc: không tạo gap khi backfill

```text
Given:
  CDC capture đã mở từ P0
  Product X V5 tồn tại

When:
  Backfill quét X V5
  Source commit X V6 giữa scan
  Event V6 được consumer nhận
  Backfill V5 và event V6 cố tình đến sink ngược thứ tự

Then:
  Search projection cuối là X V6
  Checkpoint vượt event V6 chỉ sau khi sink xử lý an toàn
  Không báo cutover khi còn gap/mismatch
```

### 28.2. Test bắt buộc: duplicate và delta

```text
Given:
  CategoryCount read model = 10
  Event "ProductAddedToCategory" E1 đến

When:
  E1 được gửi lại hai lần do worker crash sau commit

Then:
  CategoryCount tăng đúng một lần theo idempotency ledger,
  hoặc read model được rebuild từ authoritative source
  => không thành 12 chỉ vì redelivery.
```

Không dùng `sourceVersion >= currentVersion` kiểu snapshot để kết luận đã xử lý mọi **delta events** nếu logic của từng delta ảnh hưởng kết quả tổng.

### 28.3. Test bắt buộc: source authorization trong cửa sổ lag

```text
Given:
  Product/document đang public V10 tại search
  MongoDB thu hồi quyền ở V11
  Outbox V11 chưa được index

When:
  User không còn được phép tải nội dung

Then:
  Search hit stale không làm lộ nội dung qua detail API/LLM
  Authorization từ nguồn đáng tin chặn truy cập
  Sau catch-up, search query cũng không còn trả item
```

## 29. Bài tập thực hành

**Bối cảnh:** Xây ứng dụng Java quản lý catalog. MongoDB giữ Product authoritative, Elasticsearch phục vụ tìm kiếm, Redis lưu ProductCard cache, Cassandra tối ưu danh sách theo Category, Neo4j phục vụ traversal Product–Category. Yêu cầu sản phẩm mới searchable trong vài giây, không rò giữa tenants, worker phải phục hồi khi mất kết nối và có kế hoạch rebuild index.

### Bài tập A — Chọn kiến trúc truyền thay đổi

So sánh dual write, transactional outbox, MongoDB Change Streams và polling `updatedAt`. Với từng phương án, mô tả:

1. Khoảnh khắc có thể mất event khi process crash.
2. Cách lưu offset/checkpoint.
3. Cách phát hiện hard delete.
4. Độ phức tạp khi có multi-document source transaction.
5. Điều kiện giúp rebuild không bỏ sót cập nhật trực tuyến.

Nêu lý do chọn một phương án cho Product và một phương án dự phòng khi history CDC hết retention.

### Bài tập B — Cài đặt outbox bằng Java

Dùng MongoDB Java driver hoặc Spring Data MongoDB:

- `renameProduct(expectedVersion, newName)` phải cập nhật Product và insert outbox trong cùng transaction.
- Stable `eventId`, business key, aggregateVersion, schemaVersion, tenant.
- Hai concurrent updates cùng expectedVersion chỉ một được chấp nhận.
- Test abort transaction không để lại nửa kết quả.
- Dispatcher có lease/retry/cancellation và durable checkpoint.
- Không publish email/search/index bên trong callback transaction.

### Bài tập C — Xây initial index và catch-up

Corpus có 1.000.000 Products, updates chạy liên tục:

```text
P0: CDC capture begins
Scan: 10 phút
Events during scan: 80.000
Cutover target: products-v2
```

Hãy thiết kế các bước snapshot/backfill, chunking, checkpoint, replay, version guard, verification và switch read alias. Kiểm thử event V19 đến trước snapshot V18 và hard delete giữa scan. Nêu điều kiện retention/oplog khiến quy trình không thể hoàn thành như dự định.

### Bài tập D — Redis, Cassandra và Neo4j projections

Product X chuyển `category A → B` và trở thành `published=false`. Mỗi kho cần:

- Redis: cache invalidate/update không ghi ngược sau reader race.
- Cassandra: xóa row A và tạo row B theo partition key.
- Neo4j: cập nhật node/edge, không giữ cạnh cũ.
- Search: cập nhật category, published/deleted, ngăn late event ghi đè.

Thiết kế event payload hoặc cách tải authoritative snapshot đủ cho mỗi target, cùng tiêu chí reconciliation.

### Bài tập E — Xử lý partial bulk và timeout

Bulk 4 actions:

```text
A -> success
B -> HTTP 429 item error
C -> mapping error
D -> version conflict 409
```

Chỉ rõ operations nào retry, operations nào cần quarantine, operations nào phải đối soát. Sau đó cho **mất toàn bộ bulk response** và giải thích vì sao không thể dùng danh sách per-item ở lần đó; đề xuất replay/version-safe strategy.

### Bài tập F — Delete và thu hồi quyền

V22 UPSERT, V23 DELETE/UNPUBLISH, rồi V22 đến muộn. Đề xuất logical tombstone, external version/ledger, thời gian giữ version và mô hình authorization ở source. Viết test để user không thể truy cập nội dung đã thu hồi ngay cả khi search index còn stale.

### Bài tập G — SLO và reconciliation

Định nghĩa ba metric:

```text
source_to_index_ack
source_to_search_visible
reconciliation_mismatch_rate
```

Tạo dashboard theo tenant/category với cardinality labels hợp lý, alert khi oldest outbox event vượt SLO, mapping errors tăng hoặc index version thấp hơn source kéo dài. Viết một job sửa missing/orphan documents có version guard, không phá dữ liệu mới hơn.

### Bài tập H — Tình huống phỏng vấn kiến trúc

Trả lời: “Vì sao API không ghi Elasticsearch ngay sau MongoDB và coi cả hai đã được commit nếu không có exception?” Hãy mô tả ít nhất ba cửa sổ failure, phương án outbox/CDC, semantics at-least-once, chiến lược rebuild và trade-off với latency/complexity.

**Tiêu chí chấm:** Bài làm cần bảo vệ được **không mất thay đổi**, **không ghi ngược phiên bản**, **xóa/thu hồi quyền đúng**, **rebuild không tạo gap**, **không báo success giả sau partial/unknown outcome** và có **bằng chứng đối soát** giữa source và projections.

## 30. Những sai lầm thường gặp

1. **Dual write hai DB rồi gọi là transaction.** Không có atomic commit chung.
2. **Ghi search trước, MongoDB sau để “an toàn”.** Chỉ đổi hướng cửa sổ lỗi.
3. **Đánh dấu outbox processed ngay khi HTTP request được gửi.** Crash/mất ACK làm mất sự kiện.
4. **Checkpoint CDC trước khi sink xử lý.** Có thể bỏ qua event sau crash.
5. **Cho rằng CDC token luôn còn hợp lệ mãi.** History retention có hạn.
6. **Dùng updateLookup như ảnh chụp bất biến tại thời điểm event.** Có thể đọc phiên bản mới hơn.
7. **Quét toàn nguồn xong rồi mới mở CDC.** Tạo gap giữa scan và live updates.
8. **Rebuild vào live index không version guard.** Snapshot cũ ghi đè event mới.
9. **Chỉ xem số lượng documents bằng nhau.** Có thể thiếu và thừa cùng số lượng.
10. **Không xử lý hard delete.** Orphan document còn trong index.
11. **Hard delete search rồi replay UPSERT cũ.** Có thể resurrect khi version history không còn.
12. **Dùng source timestamp làm thứ tự business duy nhất.** Clock skew và concurrent commits gây sai.
13. **Lưu sourceVersion trong JSON nhưng ghi unconditional.** Không có CAS.
14. **Coi mọi version conflict là thành công.** Có thể là lỗi khác hoặc dữ liệu hỏng.
15. **Bỏ delta event vì đã thấy version mới hơn.** Làm mất count/ledger effects.
16. **Bulk HTTP 200 là “mọi item đã index”.** Phải đọc per-item status.
17. **Index ACK là search-visible ngay.** Refresh là ranh giới khác.
18. **Bỏ qua tenant filter khi reindex/migrate.** Có thể lộ dữ liệu.
19. **Dùng search làm source of truth cho tồn kho hoặc quyền truy cập.** Projection có thể stale.
20. **Không quản lý schemaVersion.** Consumer có thể đọc sai event format.
21. **Chỉ cập nhật category mới, không xóa danh mục cũ.** Cassandra/Neo4j còn dữ liệu mồ côi.
22. **Redis invalidate xong chắc chắn không stale.** Reader có thể refill dữ liệu cũ sau invalidate.
23. **Coi MongoDB change stream như event log vô hạn.** Oplog retention và invalidation phải xử lý.
24. **Không giới hạn throughput khi backfill.** Source và sink bị quá tải.
25. **Scale consumer theo backlog dù bottleneck là sink.** Retry storm và latency tăng.
26. **Quarantine mapping error mà không có cảnh báo/repair.** Projection thiếu vĩnh viễn.
27. **Không theo dõi progress riêng từng target.** Một projection lỗi nhưng job báo hoàn tất.
28. **Đổi read alias mà quên write routing.** Index mới stale ngay sau cutover.
29. **Rollback alias về index cũ không bắt kịp live events.** Trả dữ liệu đã lỗi thời.
30. **Không có reconciliation vì tin at-least-once.** At-least-once không bảo đảm mapper và routing đúng.
31. **Lưu cả secrets/PII trong search index cho tiện query.** Mở rộng bề mặt rò rỉ dữ liệu.
32. **Không thử crash/timeout/out-of-order trong integration tests.** Happy path không chứng minh tính đúng đắn.

## 31. Checklist trước khi đưa search index hoặc read model vào production

- [ ] Đã chỉ rõ nguồn authoritative cho từng business field và quyền truy cập.
- [ ] Có query/access pattern thực sự cần projection thay vì dùng source trực tiếp.
- [ ] Document/read-model ID ổn định, có tenant scope và không tạo duplicate do retry.
- [ ] Mapping chỉ chứa fields cần thiết, không sao chép nhầm bí mật/PII.
- [ ] Có `sourceVersion`, `schemaVersion` và event/operation ID theo contract.
- [ ] Đã chọn outbox hoặc CDC có khả năng replay sau crash, không dựa vào dual write như transaction.
- [ ] Outbox được commit **cùng** source mutation trong transaction được hỗ trợ.
- [ ] CDC position/resume token được lưu bền vững và xử lý history retention/invalidation.
- [ ] Checkpoint không advance trước khi sink xử lý hoặc có durable recovery phù hợp.
- [ ] Có strategy bảo vệ duplicate, out-of-order và timeout không rõ outcome.
- [ ] Target write dùng version guard/conditional update hoặc single-writer per key có bằng chứng.
- [ ] Delta read model có dedupe ledger/atomic state hoặc nguồn rebuild đáng tin.
- [ ] Mọi bulk response được kiểm tra từng item; retry đúng subset lỗi transient.
- [ ] Mapping/schema errors không retry vô hạn và có quarantine/alert/owner.
- [ ] Batch bytes, rate, in-flight, queue length và deadline được giới hạn.
- [ ] Initial backfill bắt đầu từ CDC position hợp lệ và không tạo snapshot→stream gap.
- [ ] Backfill và live CDC không để snapshot cũ ghi đè event mới.
- [ ] Khi xóa/thu hồi quyền, có tombstone/ledger và source authorization policy.
- [ ] Trường hợp hard delete được xử lý cả khi replay event cũ hoặc rebuild.
- [ ] Cập nhật read models theo old/new key khi partition/category/relationship đổi.
- [ ] Cache invalidation không để stale refill race gây sai dữ liệu lâu dài.
- [ ] Phân biệt source commit, target index ACK và search refresh visibility.
- [ ] Có freshness SLO theo p95/p99/oldest event age và tiêu chí query thực tế.
- [ ] Có đối soát count/ID/version/hash có scope và watermark phù hợp.
- [ ] Repair/replay dùng cùng version guard với live consumer.
- [ ] Rebuild vào physical index mới, validate rồi cutover read alias có kế hoạch rollback.
- [ ] Sau cutover, write routing và live consumer vẫn tiếp tục cập nhật index đang phục vụ.
- [ ] Outbox/CDC, indexer và targets có metrics, tracing, DLQ và alert.
- [ ] Có integration tests: transaction abort, duplicate, out-of-order, partial bulk, lost ACK, deletes, rebuild/cutover.
- [ ] Có kiểm thử cách ly tenant và thu hồi quyền trong cửa sổ projection lag.
- [ ] Chưa coi nội dung hoàn thành ở bước soạn này là đã qua kiểm định học thuật/production validation.

**Tiêu chí hoàn thành:** Khi được yêu cầu “tạo chỉ mục tìm kiếm hoặc mô hình đọc từ nguồn lưu trữ chính”, bạn phải giải thích được **(1)** vì sao cần source of truth và projection riêng, **(2)** cách bắt thay đổi bằng outbox/CDC mà không bỏ sót khi crash hoặc snapshot→live handoff, **(3)** cách Java xử lý duplicate/out-of-order/timeout bằng ID/version/conditional write, **(4)** cách đồng bộ insert/update/delete sang Elasticsearch, Redis, Cassandra hoặc Neo4j theo access pattern, và **(5)** cách đo freshness, đối soát và rebuild/cutover an toàn. Một search index được gọi là đáng tin cậy không phải vì mọi thao tác luôn đồng bộ tức thì, mà vì hệ thống có **hợp đồng nhất quán rõ ràng, tiến độ quan sát được và con đường phục hồi có thể chứng minh**.


