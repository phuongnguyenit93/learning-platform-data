# Đóng gói câu truy vấn, chuyển đổi kiểu và ánh xạ lỗi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế ranh giới truy cập dữ liệu để mã nghiệp vụ Java không phụ thuộc cú pháp MongoDB, Redis, Cassandra hoặc Neo4j.
- Đóng gói câu truy vấn theo mục đích sử dụng: khóa truy cập, giới hạn kết quả, điều kiện theo tenant, phân trang và timeout.
- Chuyển đổi có kiểm soát giữa mô hình miền và BSON document, Redis value, Cassandra row, Neo4j record.
- Phân biệt kết quả rỗng, dữ liệu sai định dạng, vi phạm ràng buộc, lỗi hạ tầng và kết quả ghi chưa xác định.
- Thiết kế chính sách retry, idempotency, logging và kiểm thử phù hợp với từng thao tác đọc/ghi.

## 1. Ba mối quan tâm cần được phân tách

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** nghiên cứu cách ứng dụng Java truy cập NoSQL theo mô hình document, key-value, wide-column và graph. Mỗi hệ thống có câu truy vấn, kiểu dữ liệu, chỉ mục và bảo đảm nhất quán riêng. Điều này đặt ra một câu hỏi kiến trúc: **Làm thế nào đổi cách lưu trữ mà vẫn giữ nguyên ý nghĩa của các thao tác nghiệp vụ?**

Giả sử API nhận yêu cầu lấy một đơn hàng thuộc cửa hàng hiện tại. Nghiệp vụ cần biết đơn nào được phép đọc và kết quả được hiểu như thế nào. MongoDB cần BSON filter; Redis cần key và codec; Cassandra cần CQL đi theo partition key; Neo4j cần Cypher và phép chiếu từ node/quan hệ. Nếu application service viết trực tiếp tất cả thao tác này, việc đổi schema hoặc driver sẽ khiến mã nghiệp vụ thay đổi lan rộng.

Ba trách nhiệm nên được tách:

1. **Đóng gói truy vấn (query encapsulation):** diễn đạt điều cần tìm/cập nhật qua hợp đồng ổn định; triển khai câu lệnh trong adapter theo từng kho.
2. **Chuyển đổi kiểu (type mapping):** chuyển BSON, row, value, key hoặc graph record thành đối tượng miền; kiểm tra schema và tính hợp lệ.
3. **Ánh xạ lỗi (error translation):** biến lỗi driver thành kết quả hoặc loại thất bại mà application service có thể xử lý nhất quán.

~~~mermaid
flowchart LR
    API[HTTP / gRPC] --> App[Application service]
    App --> Port[Query / Command Port]
    Port --> M[MongoDB adapter]
    Port --> C[Cassandra adapter]
    Port --> N[Neo4j adapter]
    App --> Cache[Cache Port]
    Cache --> R[Redis adapter]
    M --> MM[BSON mapper]
    C --> CM[Row mapper]
    N --> NM[Graph mapper]
    R --> RM[Codec / Key builder]
~~~

Trong kiến trúc **Ports and Adapters**, các interface ở phía ứng dụng mô tả ý định của use case; các adapter phụ thuộc driver. Không cần và cũng không nên buộc bốn kho hỗ trợ cùng một bộ thao tác CRUD tổng quát. Một câu lệnh hợp lý trên MongoDB có thể không tồn tại hoặc rất tốn kém trên Cassandra.

## 2. Hợp đồng truy vấn: diễn đạt ý định thay vì cú pháp

### 2.1. Dùng kiểu miền rõ nghĩa

Ví dụ sau dùng Java 17; đây là hợp đồng minh họa, chưa phụ thuộc thư viện database.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }
}

record OrderId(UUID value) {
    OrderId {
        if (value == null) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}

record OrderView(
        OrderId id, TenantId tenant, String orderNumber,
        String status, BigDecimal total, Instant createdAt) {}

record OrderSearch(
        TenantId tenant, String status,
        Instant fromInclusive, Instant toExclusive,
        int limit) {
    OrderSearch {
        if (tenant == null || fromInclusive == null
                || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid search range");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }
}

interface OrderQueryPort {
    Optional<OrderView> findById(TenantId tenant, OrderId id);
    List<OrderView> search(OrderSearch query);
}
~~~

`OrderView` là mô hình dữ liệu dành cho tính năng đọc, không phải bản sao bắt buộc của database document. `Optional.empty()` có nghĩa **truy vấn thành công nhưng không tìm thấy bản ghi**, không có nghĩa kết nối đến database thất bại.

Tenant phải được xác định bằng ngữ cảnh xác thực và phân quyền của ứng dụng. Mỗi adapter sau đó đưa tenant vào câu truy vấn hoặc key lưu trữ. Việc nhận một tham số `tenantId` từ client mà không kiểm tra quyền không đủ để ngăn đọc xuyên tenant.

### 2.2. Một query contract nên quy định gì?

| Khía cạnh | Ví dụ | Ý nghĩa thực tế |
| --- | --- | --- |
| Phạm vi | Tenant bắt buộc | Bảo vệ ranh giới dữ liệu |
| Đường truy cập | ID kỹ thuật hoặc mã đơn chuẩn hóa | Chọn đúng chỉ mục hoặc bảng truy vấn |
| Khoảng thời gian | [fromInclusive, toExclusive) | Không nhập nhằng biên và timezone |
| Giới hạn | 1–100 bản ghi | Tránh truy vấn không giới hạn |
| Thứ tự | createdAt giảm dần, orderId tăng dần | Kết quả ổn định để phân trang |
| Độ mới | Nguồn có thẩm quyền hay cache/projection | Tránh đọc nhầm dữ liệu trễ |
| Timeout | Deadline của use case và ngân sách backend | Không giữ request vô hạn |
| Kết quả không có | Optional/list rỗng | Tách absence khỏi failure |
| Chính sách lỗi | Conflict, timeout, unavailable, bad data | Hướng xử lý nhất quán |

Khi có số lượng bản ghi lớn, nên cân nhắc **keyset/cursor pagination** theo thứ tự ổn định và khóa phân biệt duy nhất. Offset sâu có thể tốn tài nguyên hoặc trả kết quả bị trôi khi dữ liệu thay đổi. Cursor phải gắn với bộ lọc, tenant và thứ tự truy vấn; nếu xuất ra ngoài, cần chống bị sửa đổi tùy tiện.

Một port chỉ nên hứa các thao tác adapter thực sự triển khai. Nếu backend chỉ cho phép truy vấn theo partition key, không nên thêm `findAll()` rồi thực hiện scan toàn bộ dữ liệu để giả vờ đáp ứng hợp đồng.

### 2.3. Tách đường đọc và đường ghi

Đường đọc có thể lấy dữ liệu từ Redis cache hoặc projection, trong khi đường ghi đi vào nguồn có thẩm quyền:

~~~java
interface OrderCommandPort {
    OrderId create(NewOrder order, String idempotencyKey);
    void changeStatus(TenantId tenant, OrderId id,
                      String expectedStatus, String newStatus);
}

record NewOrder(TenantId tenant, String orderNumber,
                BigDecimal total, Instant createdAt) {}
~~~

Tên `changeStatus(...)` cho biết điều kiện kỳ vọng trạng thái cũ. Adapter cần thực thi kiểm tra đồng thời theo khả năng của nguồn, không chỉ đọc rồi ghi mà bỏ qua khả năng một request khác đã cập nhật dữ liệu.

## 3. MongoDB: BSON filter và document mapper

### 3.1. Đặt truy vấn ở adapter

Giả định collection `orders` lưu:

~~~javascript
{
  _id: "550e8400-e29b-41d4-a716-446655440000",
  tenantId: "shop-a",
  orderNumber: "SO-2026-0052",
  orderNumberCanonical: "SO-2026-0052",
  status: "NEW",
  total: NumberDecimal("480000.00"),
  createdAt: ISODate("2026-11-29T08:00:00Z")
}
~~~

Trong ví dụ này `_id` **cố ý lưu dưới dạng string UUID**, không phải BSON ObjectId hay BSON UUID. Một adapter Java dùng MongoDB Sync Driver có thể đóng gói thao tác tìm theo ID:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.Optional;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderByIdReader {
    private final MongoCollection<Document> collection;
    private final OrderDocumentMapper mapper;

    MongoOrderByIdReader(
            MongoCollection<Document> collection,
            OrderDocumentMapper mapper) {
        this.collection = collection;
        this.mapper = mapper;
    }

    Optional<OrderView> find(TenantId tenant, OrderId id) {
        Bson filter = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()));
        Document document = collection.find(filter).first();
        return Optional.ofNullable(document).map(mapper::toView);
    }
}
~~~

Lọc cả `_id` và `tenantId` giúp thực thi scope truy cập theo hợp đồng. Việc thêm filter không tự chứng minh đã có đủ phân quyền; ứng dụng phải kiểm tra actor có quyền đối với tenant và tài nguyên.

Nếu yêu cầu tra theo mã nghiệp vụ, cần một đường đọc riêng bằng `tenantId` và `orderNumberCanonical`; index phù hợp có thể là:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNumberCanonical: 1 },
  { unique: true }
);
~~~

Chỉ mục phải được tạo ở bước migration/provisioning, không tạo trong mỗi request. Dữ liệu trùng tồn tại từ trước có thể khiến việc tạo unique index thất bại; cần làm sạch/đối soát dữ liệu trước. Không nên coi việc có unique index là bằng chứng mọi query đều hiệu quả: phải đánh giá execution plan cho mẫu truy vấn thật.

### 3.2. Mapper kiểm tra schema thay vì ép kiểu tùy tiện

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;
import org.bson.Document;
import org.bson.types.Decimal128;

final class OrderDocumentMapper {
    OrderView toView(Document d) {
        try {
            String id = requiredString(d, "_id");
            String tenant = requiredString(d, "tenantId");
            String number = requiredString(d, "orderNumber");
            String status = requiredString(d, "status");
            Decimal128 total = d.get("total", Decimal128.class);
            Date createdAt = d.getDate("createdAt");
            if (total == null || createdAt == null) {
                throw new IllegalArgumentException(
                        "Required numeric/date field is missing");
            }
            BigDecimal value = total.bigDecimalValue();
            Instant time = createdAt.toInstant();
            return new OrderView(
                    new OrderId(UUID.fromString(id)),
                    new TenantId(tenant), number, status, value, time);
        } catch (RuntimeException ex) {
            throw new StoredDataMappingException(
                    "Invalid orders document shape", ex);
        }
    }

    private static String requiredString(Document d, String field) {
        String value = d.getString(field);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Required field is missing: " + field);
        }
        return value;
    }
}

final class StoredDataMappingException extends RuntimeException {
    StoredDataMappingException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

**Điểm quan trọng khi mapping MongoDB:**

- BSON ObjectId, BSON UUID và string UUID không tương đương về kiểu lưu. Chọn một representation, một codec và một quy ước cho API.
- BSON Date có độ chính xác millisecond. Java `Instant` có thể lưu đến nanosecond; round-trip có thể mất phần nhỏ hơn millisecond.
- Tiền tệ nên dùng `BigDecimal` với scale, precision và rounding rõ ràng. Không ép sang `double` rồi coi kết quả vẫn chính xác.
- Field không tồn tại và field có giá trị BSON null là hai trạng thái có thể khác nghĩa. Nếu nghiệp vụ cần phân biệt, dùng `containsKey` hoặc schema contract rõ ràng.
- Khi document tồn tại nhưng mapping hỏng, lỗi là **BAD_DATA** hoặc vi phạm hợp đồng lưu trữ; không biến thành kết quả “không tìm thấy”.

Trong sản xuất, nên áp dụng validation có hệ thống cho enum trạng thái, giá trị tiền âm/dương và `schemaVersion`. Không ghi toàn bộ document có thông tin nhạy cảm vào log khi mapper báo lỗi.

## 4. Redis: key builder, codec và phân biệt cache miss

Redis xử lý key-value cùng nhiều cấu trúc dữ liệu, nhưng adapter cần làm rõ mỗi key giữ loại dữ liệu nào và tồn tại bao lâu. Ví dụ:

~~~text
nra:prod:orders:<tenant>:by-id:<orderId>
~~~

Các chuỗi trong dấu `<...>` là placeholder cần được thay bằng thành phần đã được chuẩn hóa/mã hóa. Trong Redis Cluster, cặp `{...}` trên key thật có ý nghĩa **hash tag** để đưa key vào cùng hash slot; không tạo hash tag vô tình, vì có thể gây hot slot.

### 4.1. Đóng gói tên key

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class CacheKeys {
    private CacheKeys() {}

    static String order(String env, TenantId tenant, OrderId id) {
        return "nra:" + part(env)
                + ":orders:" + part(tenant.value())
                + ":by-id:" + id.value();
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty key segment");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

Base64 URL-safe giúp phân tách segment không nhập nhằng; **nó không mã hóa bảo mật**. Tránh đưa email, token hoặc dữ liệu nhạy cảm vào key, vì key có thể xuất hiện trong công cụ quản trị và log.

### 4.2. Cache port có semantics khác query port

~~~java
import java.time.Duration;
import java.util.Optional;

interface OrderCachePort {
    Optional<OrderView> get(TenantId tenant, OrderId id);
    void put(OrderView order, Duration ttl);
    void evict(TenantId tenant, OrderId id);
}
~~~

`Optional.empty()` ở `get(...)` là **cache miss**, không chứng minh đơn hàng không tồn tại ở nguồn. Lỗi timeout hoặc connection refused không được lặng lẽ chuyển thành cache miss ngay trong adapter. Application service có thể chọn fallback và vẫn ghi nhận lỗi vận hành.

~~~mermaid
flowchart TD
    Q[Đọc đơn] --> R[GET Redis]
    R -->|Hit, value hợp lệ| Done[Trả dữ liệu]
    R -->|Miss| Source[Đọc nguồn]
    R -->|Redis lỗi| Decision{Cache có phải bắt buộc?}
    Decision -->|Không| Source
    Decision -->|Có| Error[Báo lỗi hạ tầng]
    Source -->|Có dữ liệu| Fill[SET cache kèm TTL]
    Fill --> Done
    Source -->|Không có| Absent[Not found]
~~~

Khi Redis lỗi và nhiều request cùng fallback, nguồn dữ liệu có thể bị dồn tải. Cần giới hạn concurrency, timeout, kết nối và cân nhắc circuit breaker. Trường hợp cache chỉ là tối ưu đọc, lỗi `put(...)` sau khi đọc nguồn thành công có thể được ghi nhận mà không nhất thiết làm thất bại phản hồi nghiệp vụ; chính sách này phải nằm ở use case, không bị che giấu hoàn toàn.

### 4.3. Codec và versioning

Giả sử lưu JSON:

~~~json
{
  "schemaVersion": 2,
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "shop-a",
  "status": "NEW",
  "total": "480000.00",
  "createdAt": "2026-11-29T08:00:00Z"
}
~~~

Giá trị `total` ở dạng chuỗi decimal để không mất độ chính xác khi qua JSON codec; `createdAt` ở dạng ISO-8601 xác định UTC. `schemaVersion` giúp xử lý giá trị cache cũ trong thời gian triển khai phiên bản mới.

Một cache value lỗi schema có thể được **vô hiệu hóa và đọc lại nguồn** sau khi đã ghi metric. Không nên trả một `OrderView` có các field mặc định tùy tiện hoặc coi payload lỗi là record hợp lệ.

Redis có các lệnh nguyên tử trên một key, ví dụ `SET key value NX EX 300`. `NX` chỉ ghi khi key chưa tồn tại, nhưng một key có TTL không thể thay unique constraint bền vững ở kho nguồn. Các thay đổi nhiều key và nhiều hệ thống không tự động nguyên tử với nhau.

## 5. Cassandra: prepared statement và truy vấn theo partition key

Cassandra tối ưu đọc/ghi theo mô hình dữ liệu hướng truy vấn. Một bảng truy cập theo ID:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    order_number text,
    status text,
    total decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Câu truy vấn hợp lệ theo partition key:

~~~sql
SELECT tenant_id, order_id, order_number, status, total, created_at
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Không nên chuyển một `search(...)` tùy ý theo status/thời gian thành `SELECT` quét dữ liệu Cassandra bằng `ALLOW FILTERING`. Nếu nghiệp vụ cần đọc theo status hoặc danh sách đơn theo ngày, hãy thiết kế bảng truy cập riêng và giới hạn kích thước partition/bucket.

### 5.1. Java Driver 4: bind giá trị, map hàng

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

final class CassandraOrderByIdReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraOrderByIdReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT tenant_id, order_id, order_number,
                   status, total, created_at
            FROM orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<OrderView> find(TenantId tenant, OrderId id) {
        BoundStatement bound = query.bind(tenant.value(), id.value());
        Row row = session.execute(bound).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(mapRow(row));
    }

    private OrderView mapRow(Row row) {
        String tenant = row.getString("tenant_id");
        UUID id = row.getUuid("order_id");
        String number = row.getString("order_number");
        String status = row.getString("status");
        var total = row.getBigDecimal("total");
        var created = row.getInstant("created_at");
        if (tenant == null || id == null || number == null
                || status == null || total == null || created == null) {
            throw new StoredDataMappingException(
                    "Invalid orders_by_id row",
                    new IllegalArgumentException("Required column is null"));
        }
        return new OrderView(new OrderId(id), new TenantId(tenant),
                number, status, total, created);
    }
}
~~~

Ví dụ dùng Java 17 và schema đúng như phần trên. Trong ứng dụng thật, hãy cấu hình request timeout, consistency level, execution profile và vòng đời `CqlSession`. Thông thường session được quản lý dùng chung trong suốt vòng đời ứng dụng thay vì tạo lại mỗi request.

Prepared statement bind **giá trị dữ liệu**, tránh nối chuỗi input thành CQL. Tên keyspace, bảng và cột là cấu trúc query; nếu cần chọn động, phải dùng cấu hình hoặc allowlist được kiểm soát, không lấy tự do từ HTTP.

### 5.2. Lỗi ghi điều kiện khác lỗi không kết nối

Ví dụ thao tác giữ chỗ mã đơn:

~~~sql
INSERT INTO order_id_by_number
    (tenant_id, order_no_canonical, order_id)
VALUES (?, ?, ?)
IF NOT EXISTS;
~~~

Lệnh **LWT** trả trạng thái điều kiện có được áp dụng không. Kết quả `[applied] = false` là **điều kiện ghi không thành công**, thường dẫn tới xung đột nghiệp vụ; nó không phải ngoại lệ do mất mạng. Một timeout của thao tác LWT sau khi gửi không cho phép kết luận chắc chắn lệnh chưa áp dụng.

Ghi vào bảng ánh xạ và bảng `orders_by_id` là những bước khác nhau; LWT trên một khóa không tự biến cả workflow nhiều bảng thành một transaction ACID chung. Cần quy định trạng thái trung gian, idempotency và cách đối soát khi chỉ hoàn thành một phần.

## 6. Neo4j: Cypher, Record và quan hệ tùy chọn

Đối với graph, một query có thể trả node, relationship, path hoặc scalar projection. Ví dụ tìm khu vực chứa thiết bị:

~~~cypher
MATCH (d:Device {tenantId: $tenantId, uid: $deviceId})
OPTIONAL MATCH (d)-[:LOCATED_IN]->(a:Area)
RETURN d.uid AS deviceId,
       d.name AS deviceName,
       a.uid AS areaId,
       a.name AS areaName;
~~~

Use case chỉ cần một kiểu dữ liệu miền:

~~~java
import java.util.Optional;

record DeviceLocationView(
        String deviceId, String deviceName,
        String areaId, String areaName) {}

interface DeviceLocationQueryPort {
    Optional<DeviceLocationView> findLocation(
            TenantId tenant, String deviceId);
}
~~~

`OPTIONAL MATCH` có thể tạo record chứa **null ở areaId và areaName** dù device tồn tại. Đây có thể là kết quả hợp lệ (thiết bị chưa gán khu vực). Nếu mô hình cho phép nhiều khu vực, query có thể trả nhiều record; port phải biểu diễn danh sách thay vì chọn ngẫu nhiên một dòng.

Driver Neo4j có `Record`, `Value`, `Node`, `Relationship` và các API session/transaction. Mapper nên chuyển những trường cần thiết thành DTO, kiểm tra `Value.isNull()` và các kiểu số, thời gian; không để `Record` hoặc `Node` rò vào application service.

### 6.1. Parameterize giá trị và giới hạn query structure

Đúng:

~~~cypher
MATCH (d:Device {tenantId: $tenantId, uid: $deviceId})
RETURN d;
~~~

Sai:

~~~java
// Không nối dữ liệu người dùng vào cú pháp Cypher.
String query = "MATCH (d:Device {uid: '" + inputId + "'}) RETURN d";
~~~

Các tham số truyền qua driver giúp tách dữ liệu khỏi cú pháp query. Nếu ứng dụng chọn label, loại quan hệ hoặc tên thuộc tính động, phải dùng cấu hình/allowlist đáng tin cậy theo khả năng phiên bản Cypher; không tự do ghép chuỗi từ client.

`MERGE` kết hợp uniqueness constraint hữu ích khi tạo/tìm node, nhưng vẫn phải xử lý lỗi constraint hoặc tranh chấp transaction. Không dùng Neo4j internal ID/element ID làm định danh tích hợp lâu dài; nên lưu `uid` ổn định cùng constraint phù hợp.

## 7. Chuyển đổi kiểu: cùng nghĩa trên nhiều kho

| Ý nghĩa | Java | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- | --- |
| ID kỹ thuật | UUID / value object | BSON UUID, ObjectId hoặc string theo schema | Segment trong key hoặc JSON | uuid | uid property theo quy ước |
| Thời điểm | Instant | BSON Date | Chuỗi ISO-8601 hoặc epoch kèm đơn vị | timestamp | Temporal property |
| Số tiền | BigDecimal | Decimal128 | Decimal string | decimal | Không có kiểu Decimal tương đương trực tiếp; cân nhắc đơn vị nguyên nhỏ nhất |
| Trạng thái | Enum/string | String field | String field | text | String property |
| Giá trị vắng mặt | Optional/nullable field | Missing hoặc null | Nil key hoặc JSON null | Null column theo schema | Null hoặc thiếu property |
| Tập hợp | List/Set | BSON array | List/Set/JSON | CQL collection khi phù hợp | List property hoặc relationships |

Không có ánh xạ 1–1 hoàn hảo. Chẳng hạn Neo4j không có kiểu decimal chính xác tương đương `BigDecimal`; với tiền tệ có thể lưu **minor units** bằng `long` kèm currency và quy định số chữ số thập phân theo đồng tiền. Redis JSON number có thể đi qua parser floating-point và mất độ chính xác; chuỗi decimal là một phương án rõ ràng hơn.

### 7.1. Null, thiếu field và version schema

Phân biệt:

- **Field bắt buộc:** thiếu hoặc sai kiểu là lỗi dữ liệu; không tự thay bằng số 0/chuỗi rỗng.
- **Field tùy chọn:** chuyển sang `Optional.empty()` hoặc nullable DTO có contract rõ ràng.
- **Field mới:** dữ liệu cũ có thể chưa được backfill; dùng mapping tương thích có version hoặc migration.
- **Field đã bỏ:** xử lý quá trình rollout khi phiên bản mới và cũ cùng đọc/ghi.

Mapper nên là hàm chuyển đổi dễ kiểm tra, ít tác động phụ. Không để mapper tự gọi network/database khác để “sửa” dữ liệu thiếu, vì dễ tạo side effect và khó xác định nguồn lỗi.

### 7.2. Timestamp và độ chính xác

~~~java
import java.time.Instant;

Instant createdAt = Instant.parse("2026-11-29T08:00:00Z");
long epochMillis = createdAt.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);
~~~

Một số định dạng lưu chỉ chính xác tới millisecond. Cần ghi rõ đơn vị của epoch và xử lý phần bị mất khi round-trip. `Instant` phù hợp biểu diễn một thời điểm toàn cục; báo cáo theo **ngày của cửa hàng** còn cần `ZoneId` để tính khoảng UTC của ngày địa phương.

### 7.3. Chuẩn hóa khóa nghiệp vụ

Mã đơn, email, mã tài sản và tenant ID không nhất thiết có cùng quy tắc chuẩn hóa. Một quy tắc như trim + uppercase chỉ nên dùng khi nghiệp vụ quy định rõ. Nếu các adapter tự chuẩn hóa khác nhau, unique index ở MongoDB và lookup key Redis có thể coi hai mã bằng nhau/khác nhau không nhất quán. Lưu mã hiển thị và mã chuẩn hóa tách biệt nếu cần.

## 8. Ánh xạ lỗi: phân loại trước khi quyết định phản ứng

### 8.1. Mô hình lỗi ở ranh giới adapter

~~~java
enum StorageErrorKind {
    CONFLICT,       // Vi phạm duy nhất hoặc điều kiện ghi
    TIMEOUT,        // Hết thời gian
    UNAVAILABLE,    // Kết nối hoặc node cần thiết không sẵn sàng
    BAD_DATA,       // Giá trị lưu không đúng schema/domain contract
    INVALID_QUERY,  // Câu query, cấu hình hoặc schema sai
    UNEXPECTED
}

final class StorageAccessException extends RuntimeException {
    private final StorageErrorKind kind;
    private final boolean outcomeUnknown;

    StorageAccessException(
            StorageErrorKind kind, boolean outcomeUnknown,
            String message, Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.outcomeUnknown = outcomeUnknown;
    }

    StorageErrorKind kind() {
        return kind;
    }

    boolean outcomeUnknown() {
        return outcomeUnknown;
    }
}
~~~

`outcomeUnknown` đặc biệt quan trọng với **ghi**: timeout hoặc mất kết nối sau khi gửi lệnh có thể xảy ra ngay cả khi database đã commit. Không được tự động khẳng định thất bại và phát lại một command không idempotent.

| Kết quả hoặc lỗi | Adapter biểu diễn | Application service quyết định |
| --- | --- | --- |
| Không có document/row/record sau query thành công | Optional/list rỗng | 404 hoặc danh sách rỗng theo API |
| Trùng khóa hoặc vi phạm điều kiện cập nhật | CONFLICT | 409/412 hoặc kết quả idempotent đã lưu |
| Dữ liệu lưu bị sai kiểu | BAD_DATA | Cảnh báo, điều tra migration; không trả 404 |
| Query/schema sai | INVALID_QUERY | Sửa cấu hình/code; không retry vô hạn |
| Timeout | TIMEOUT | Deadline, xác định mức an toàn của retry |
| Hết kết nối hoặc node/quorum cần thiết | UNAVAILABLE | Fallback, circuit breaker hoặc trả lỗi |
| Không phân loại được | UNEXPECTED | Ghi correlation ID và điều tra |

Lỗi **không có quyền** thường được xử lý ở tầng authentication/authorization và đôi khi cả database ACL. Có thể chủ động trả 404 để che sự tồn tại của tài nguyên nếu đó là chính sách API; quyết định này không nên phát sinh ngẫu nhiên từ một `catch Exception`.

### 8.2. Nhận diện theo driver

| Công nghệ | Dấu hiệu thường gặp | Cách hiểu đúng |
| --- | --- | --- |
| MongoDB | Duplicate key, mã lỗi 11000 | Xung đột unique constraint; xác định khóa gây xung đột |
| MongoDB | Timeout, socket, server selection failure | Lỗi hạ tầng; với ghi có thể chưa rõ kết quả |
| Redis | `GET` trả nil | Cache miss bình thường |
| Redis | Timeout hoặc connection error | Cache có thể fallback, nhưng phải ghi nhận lỗi |
| Cassandra | Write/read timeout, unavailable | Đánh giá consistency và trạng thái thao tác |
| Cassandra | `[applied] = false` từ LWT | Điều kiện ghi không đạt; không phải lỗi transport |
| Neo4j | Constraint violation | Xung đột quy tắc duy nhất |
| Neo4j | Transient error/service unavailable | Có thể retry đúng transaction policy |
| Neo4j | Query trả 0 record | Không tìm thấy nếu query hợp lệ |

Tên exception và mã lỗi có thể thay đổi theo client/phiên bản. Nên dựa vào **kiểu exception, error code hoặc status có cấu trúc**. Không phân loại dựa trên việc tìm chuỗi con trong thông báo lỗi, vì thông báo có thể đổi theo ngôn ngữ hoặc phiên bản.

### 8.3. Ví dụ translator cho MongoDB

~~~java
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.MongoWriteException;

final class MongoErrorTranslator {
    RuntimeException translate(
            RuntimeException ex, boolean writeOperation) {
        if (ex instanceof MongoWriteException write
                && write.getError().getCode() == 11000) {
            return new StorageAccessException(
                    StorageErrorKind.CONFLICT, false,
                    "Unique constraint violation", ex);
        }
        if (ex instanceof MongoTimeoutException) {
            return new StorageAccessException(
                    StorageErrorKind.TIMEOUT, writeOperation,
                    "MongoDB timed out", ex);
        }
        if (ex instanceof MongoSocketException) {
            return new StorageAccessException(
                    StorageErrorKind.UNAVAILABLE, writeOperation,
                    "MongoDB connection failed", ex);
        }
        if (ex instanceof MongoException) {
            return new StorageAccessException(
                    StorageErrorKind.UNEXPECTED, writeOperation,
                    "MongoDB operation failed", ex);
        }
        return ex;
    }
}
~~~

Đây là minh họa **phân loại bảo thủ**: cờ `writeOperation` chỉ nói thao tác là ghi, chưa xác định chính xác lệnh đã được gửi/commit hay chưa. Với phiên bản triển khai thật, translator cần xem error labels, giai đoạn thực thi và semantics của từng câu lệnh để đánh giá `outcomeUnknown`; không mặc nhiên xem mọi MongoException giống nhau. Adapter gọi translator quanh thao tác driver, còn lỗi mapping có thể đi theo `StoredDataMappingException` rồi được phân loại riêng thành `BAD_DATA`.

Một lỗi khác thường gặp là `catch (Exception) { return Optional.empty(); }`: hành vi này biến mất kết nối, lỗi decode và lỗi truy vấn thành “không có dữ liệu”, che lấp sự cố nghiêm trọng.

## 9. Retry, idempotency và consistency

### 9.1. Timeout không chứng minh ghi thất bại

Ba tình huống cần phân biệt:

1. Request chưa được gửi: có thể retry nếu vẫn còn ngân sách thời gian.
2. Request đã gửi nhưng chưa nhận phản hồi: database có thể đã ghi thành công; kết quả **chưa rõ**.
3. Ghi nguồn đã hoàn tất nhưng cập nhật cache/projection thất bại: dữ liệu nguồn đúng, mô hình đọc có thể cũ.

| Thao tác | Retry có an toàn không? | Điều kiện |
| --- | --- | --- |
| Đọc theo ID | Thường có thể | Deadline tổng, backoff, giới hạn lần thử |
| Đọc cache Redis | Thường có thể, hoặc fallback | Không khuếch đại tải lên nguồn |
| Upsert theo ID ổn định | Có thể | Payload và điều kiện ghi idempotent |
| Tạo đơn với UUID mới mỗi lần gọi | Không tự động | Giữ ID/idempotency key của yêu cầu ban đầu |
| Redis INCR | Không tự động | Retry có thể tăng bộ đếm hai lần |
| Cassandra LWT | Cần đối soát khi timeout | Kiểm tra kết quả hoặc đọc trạng thái |
| Neo4j transaction callback | Có thể theo driver policy | Callback không gây tác động ngoài không idempotent |
| DEL cache theo key | Thường có thể | Key và phạm vi ổn định |

**Uniqueness** và **idempotency** không đồng nghĩa. Unique constraint nói hai thực thể không được chiếm một khóa nghiệp vụ trong cùng scope. Idempotency nói gửi lại **cùng một yêu cầu** không sinh thêm tác động nghiệp vụ. Một API tạo đơn có thể lưu idempotency key cùng tenant, loại thao tác, payload fingerprint và kết quả để nhận diện lần gọi lặp.

### 9.2. Deadline và retry budget

Đặt deadline tổng ở use case rồi chia thời gian cho cache, nguồn và serialize response. Không để mỗi tầng tự thử lại nhiều lần với timeout bằng toàn bộ deadline. Một ví dụ minh họa:

~~~text
HTTP request deadline: 1500 ms
  Authentication/validation
  Redis GET: timeout ngắn
  Source DB read: phần ngân sách còn lại
  Serialization/response
~~~

Các con số thực tế cần được đo. Exponential backoff có jitter giúp tránh nhiều request cùng retry, nhưng phải giới hạn tổng lần thử. Circuit breaker và giới hạn concurrency giúp giảm hiệu ứng dây chuyền khi backend gặp sự cố.

### 9.3. Nguồn dữ liệu có thẩm quyền và mô hình đọc

Nếu MongoDB lưu đơn hàng chuẩn còn Redis là cache, thao tác cập nhật thành công tại MongoDB không bảo đảm Redis đã có giá trị mới. Nếu một use case yêu cầu **read-after-write**, nên đọc nguồn có thẩm quyền hoặc dùng cơ chế version/validation; không dựa mù quáng vào cache đang trễ.

Khi nhiều kho tham gia một workflow, giao dịch của một database không tự mở rộng sang database khác. Có thể dùng transactional outbox/CDC và worker đồng bộ projection, kết hợp consumer idempotent, theo dõi độ trễ và khả năng rebuild. Một event phải được xử lý cẩn thận khi đến lặp hoặc đảo thứ tự.

## 10. Bảo mật, hiệu năng và observability

### 10.1. Scope tenant phải đi tới query vật lý

Với MongoDB, adapter đặt `tenantId` trong filter; Redis mã hóa tenant trong key; Cassandra bind tenant trong partition key; Neo4j dùng tenant trong `MATCH` và kiểm tra quyền liên quan. Các điều kiện này bổ sung cho xác thực/ủy quyền của ứng dụng. Nếu tenant được phép truy cập không khớp, phải dừng trước khi gọi database.

Tránh:

- Đưa query tự do từ client vào MongoDB JSON, CQL hoặc Cypher.
- Cho client quyết định tên bảng, collection, label hoặc Redis prefix không kiểm soát.
- Log payload nhạy cảm, token hoặc câu query đầy đủ chứa dữ liệu người dùng.
- Dùng ID khó đoán như cơ chế phân quyền thay cho kiểm tra ACL.
- Đọc không giới hạn hoặc dùng `KEYS` trên Redis production để phục vụ truy vấn nghiệp vụ.

### 10.2. Quan sát theo operation ổn định

~~~text
operation = orders.find_by_id
backend = mongodb
result = found | not_found | failure
error_kind = timeout | unavailable | bad_data | conflict
duration_ms = ...
attempt_count = ...
correlation_id = ...
~~~

Nên đo:

- Latency p50/p95/p99, throughput, kết nối và số request chờ theo operation.
- Cache hit/miss và tỷ lệ fallback từ Redis.
- Số lỗi mapping, version không tương thích và unique conflict.
- Truy vấn chậm, index scan không phù hợp, Cassandra partition quá lớn, Redis hot key, Neo4j graph fan-out.
- Số retry, số lần ghi có kết quả chưa rõ, độ trễ đồng bộ cache/projection.

Không đưa order ID, tenant ID tự do, key hoặc dữ liệu đầu vào có cardinality cao thành nhãn metric. Với log cần đủ thông tin để chẩn đoán nhưng phải giới hạn dữ liệu nhạy cảm theo chính sách.

### 10.3. Quản lý vòng đời client và mô hình đồng bộ

MongoClient, Redis client, CqlSession và Neo4j Driver thường quản lý kết nối/pool riêng. Nên tạo ở mức ứng dụng và đóng khi shutdown, không khởi tạo cho từng request. Cần dùng execution profile, timeout và consistency phù hợp từng thao tác.

Nếu ứng dụng dùng reactive/non-blocking stack, tránh gọi driver đồng bộ trên event loop. Chọn async/reactive client hoặc cô lập blocking call vào thread pool có giới hạn, tùy yêu cầu tài nguyên và throughput. Không xây port hứa trả kết quả bất đồng bộ nhưng thực tế chặn event loop.

## 11. Kiểm chứng hợp đồng tích hợp

| Ranh giới | Tình huống cần xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Query contract | Limit vượt ngưỡng, tenant rỗng, thời gian đảo | Chặn trước khi gọi DB |
| MongoDB mapper | Thiếu createdAt, sai Decimal128, UUID không hợp lệ | BAD_DATA, không phải not found |
| MongoDB unique | Hai request tạo cùng khóa nghiệp vụ | Một thành công, một bị conflict đúng nghĩa |
| Redis codec | Miss, JSON cũ, lỗi payload, timeout | Miss khác failure; fallback có chính sách |
| Cassandra | Đọc với partition key đầy đủ | Không scan dữ liệu ngoài ý muốn |
| Cassandra LWT | Applied = false | Không báo ghi thành công |
| Neo4j | Device có hoặc không có Area | Optional hợp lệ, không sai cardinality |
| Tenant isolation | Cùng ID nhưng tenant khác | Không rò dữ liệu |
| Retry | Timeout sau khi DB đã áp dụng ghi | Không tạo tác động trùng |
| Schema rollout | Bản ghi cũ và mới cùng tồn tại | Đọc tương thích hoặc lỗi rõ ràng |

Kiểm tra mapper thuần có thể dùng dữ liệu đại diện. Những hành vi đặc thù như unique index, LWT, TTL, transaction và consistency cần được kiểm chứng với phiên bản database/driver thực, bởi mock không tái hiện đầy đủ các bảo đảm đó. Các phép đo hiệu năng nên sử dụng phân bố dữ liệu gần môi trường sản xuất.

## 12. Bài tập ứng dụng: hồ sơ thiết bị và trạng thái vận hành

Một hệ thống Java có bốn kho:

- **MongoDB:** hồ sơ thiết bị có thẩm quyền gồm `deviceId`, `tenantId`, `assetCode`, `status`.
- **Redis:** trạng thái thiết bị mới nhất, cache TTL 30 giây.
- **Cassandra:** các điểm nhiệt độ của thiết bị theo thời gian.
- **Neo4j:** quan hệ thiết bị thuộc khu vực và nhân viên phụ trách.

Người dùng cần “tìm thiết bị theo mã tài sản, lấy trạng thái mới nhất, biểu diễn nhiệt độ trong 24 giờ và tên khu vực”.

**Yêu cầu:** Thiết kế port truy cập, DTO, query filter theo tenant, quy tắc timeout và cách phản ứng trước các tình huống: Redis không kết nối, MongoDB không có thiết bị, Cassandra thiếu quorum, Neo4j thiếu quan hệ khu vực, dữ liệu MongoDB sai kiểu thời gian.

Gợi ý hợp đồng:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

record DeviceProfile(String deviceId, String assetCode, String status) {}
record DeviceState(String deviceId, String status, Instant observedAt) {}
record TemperaturePoint(Instant measuredAt, BigDecimal celsius) {}
record DeviceArea(String areaId, String areaName) {}

interface DeviceProfileQueryPort {
    Optional<DeviceProfile> findByAssetCode(
            TenantId tenant, String canonicalAssetCode);
}

interface DeviceCachePort {
    Optional<DeviceState> get(TenantId tenant, String deviceId);
}

interface DeviceMeasurementPort {
    List<TemperaturePoint> temperatureSeries(
            TenantId tenant, String deviceId,
            Instant fromInclusive, Instant toExclusive, int limit);
}

interface DeviceGraphPort {
    Optional<DeviceArea> findArea(TenantId tenant, String deviceId);
}
~~~

**Hướng xử lý:**

1. Xác thực tenant từ security context. Tìm hồ sơ bằng `(tenantId, assetCodeCanonical)` có index tương ứng tại MongoDB. Không có hồ sơ sau một truy vấn thành công là “không tìm thấy”.
2. Đọc Redis với key có namespace. Cache miss hoặc lỗi cache cho phép đọc nguồn nếu nghiệp vụ và ngân sách request cho phép; lỗi Redis phải được ghi metric, không giả thành “thiết bị không tồn tại”.
3. Đọc Cassandra theo `(tenantId, deviceId, timeBucket)` và khoảng thời gian giới hạn, tránh quét toàn bộ lịch sử hoặc partition quá lớn. Thiếu quorum là lỗi hạ tầng; có thể trả phần dữ liệu còn lại nếu API định nghĩa rõ partial result, không giả là danh sách đo rỗng.
4. Ở Neo4j, không có quan hệ Area có thể là trạng thái hợp lệ. Phân biệt với node Device không tồn tại và với lỗi kết nối Neo4j.
5. Nếu BSON lưu sai kiểu thời gian, mapper báo BAD_DATA. Không đổi thành 404 và không thay bằng thời gian hiện tại.
6. Khi MongoDB vừa đổi trạng thái còn Redis giữ giá trị cũ, chức năng cần độ mới cao nên đọc MongoDB hoặc sử dụng cơ chế version/validation. Cache đồng bộ theo sự kiện cần theo dõi lag và có chính sách vô hiệu hóa.

## Kết luận

**Đóng gói truy vấn** giữ cú pháp của MongoDB, Redis, Cassandra và Neo4j bên trong adapter, để ứng dụng chỉ biểu đạt ý định đọc/ghi. **Chuyển đổi kiểu** bảo toàn ý nghĩa của ID, thời gian, tiền tệ, giá trị vắng mặt và phiên bản schema. **Ánh xạ lỗi** giúp phân biệt kết quả không có dữ liệu với sự cố hạ tầng, bảo vệ tính đúng đắn khi retry và xử lý các lần ghi chưa rõ kết quả. Kết hợp ba lớp trách nhiệm này với phân quyền theo tenant, giới hạn truy vấn và khả năng quan sát sẽ tạo ra kiến trúc tích hợp NoSQL dễ bảo trì, có thể mở rộng và an toàn hơn cho ứng dụng Java.
