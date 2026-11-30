# Phân biệt đối tượng miền, đối tượng lưu trữ và dữ liệu trả về truy vấn

Trong ứng dụng Java truy cập NoSQL, một “đơn hàng” có thể xuất hiện dưới nhiều dạng: đối tượng Java chứa quy tắc nghiệp vụ, document BSON trong MongoDB, một dòng tổng hợp trong Cassandra, một giá trị cache ở Redis hoặc một nhóm node và relationship trong Neo4j. API lại có thể chỉ trả về mã đơn, trạng thái và tổng tiền. **Đó là các cách biểu diễn phục vụ những mục đích khác nhau**; cố gắng dùng một lớp Java duy nhất cho mọi mục đích thường khiến logic nghiệp vụ phụ thuộc vào database, làm lộ dữ liệu và khiến việc tối ưu truy vấn khó khăn.

Bài học thuộc chương **Kiến trúc tích hợp** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Mục tiêu là thiết kế ranh giới giữa nghiệp vụ, cơ chế lưu trữ và kết quả truy vấn cho ứng dụng Java có thể sử dụng MongoDB (document), Redis (key–value), Cassandra (wide-column) hoặc Neo4j (graph), đồng thời kiểm soát chỉ mục, nhất quán, giao dịch, mở rộng và lỗi truy cập dữ liệu.

Sau bài học, người học có thể:

- Nhận diện **domain object**, **persistence object** và **query result/read DTO** trong cùng một luồng xử lý.
- Xác định trách nhiệm của từng mô hình và viết mapper giữa chúng mà không đưa chi tiết lưu trữ vào quy tắc nghiệp vụ.
- Phân biệt dữ liệu dùng để **khôi phục trạng thái miền** với dữ liệu **chỉ phục vụ hiển thị hoặc báo cáo**.
- Thiết kế lớp repository và query service cho Java, kể cả trường hợp dữ liệu được nhân bản, phi chuẩn hóa hoặc lấy từ nhiều hệ NoSQL.
- Nhận diện tác động của cập nhật đồng thời, dữ liệu nhạy cảm, thay đổi schema, lỗi driver và độ trễ đồng bộ.

## 1. Ba cách nhìn một thực thể

| Cách biểu diễn | Mục đích chính | Ví dụ đối với đơn hàng | Ai nên phụ thuộc vào nó? |
| --- | --- | --- | --- |
| **Đối tượng miền** (*domain object*) | Thể hiện khái niệm, trạng thái và bất biến nghiệp vụ | `Order` có `markPaid()`, kiểm tra không thanh toán hai lần, tính tổng từ dòng hàng | Domain service, use case, repository interface |
| **Đối tượng lưu trữ** (*persistence object*) | Khớp định dạng, khóa, chỉ mục và giới hạn của một kho dữ liệu | `OrderDocument` có `_id`, `tenantId`, `schemaVersion`; hoặc row Cassandra có partition key | Adapter, driver, mapper, migration |
| **Dữ liệu trả về truy vấn** (*query result / read DTO*) | Trả đúng phần dữ liệu mà một truy vấn hoặc người tiêu dùng cần | `OrderSummary` gồm `id`, `status`, `totalVnd`, `createdAt` | Query service, application service, API presenter |

**Cùng khái niệm nghiệp vụ nhưng không nhất thiết cùng cấu trúc.** `Order` có thể chứa hành vi và quy tắc; `OrderDocument` có thêm metadata để lưu trữ; `OrderSummary` có thể chỉ mang bốn trường và không có khả năng cập nhật đơn.

Cần phân biệt thêm hai thuật ngữ thường bị gọi chung là “DTO”:

- **Projection/read DTO**: kết quả nội bộ của một truy vấn, ví dụ một bản tóm tắt lấy từ MongoDB hoặc Cassandra.
- **Response DTO**: hợp đồng dữ liệu của API HTTP/gRPC. Có thể map từ projection sang response để ổn định tên trường, định dạng thời gian, mã trạng thái, đơn vị tiền và quyền truy cập.

Trong ứng dụng nhỏ, projection và response DTO có thể trùng kiểu nếu trách nhiệm không xung đột. Khi API có phiên bản, nhiều client hoặc quy tắc bảo mật khác nhau, nên tách rõ hơn.

### Một ví dụ so sánh

Đơn hàng `O-100` có ba cách biểu diễn:

```text
DOMAIN
Order(id="O-100", status=PAID, lines=[...], version=3)
  - validateTransition(...)
  - totalVnd()
  - markPaid()

MONGODB STORAGE (ví dụ)
{
  "_id": "T-1:O-100",
  "tenantId": "T-1",
  "orderId": "O-100",
  "statusCode": "PAID",
  "lineItems": [...],
  "totalVnd": 300000,
  "createdAt": ISODate(...),
  "version": 3,
  "schemaVersion": 1
}

QUERY RESULT (ví dụ)
{
  "orderId": "O-100",
  "status": "PAID",
  "totalVnd": 300000
}
```

Trong đó `totalVnd` là dữ liệu **có thể tính được từ domain** và **có thể được lưu lặp** để tăng tốc truy vấn. Nếu lưu lặp, adapter ghi dữ liệu phải giữ giá trị này đồng bộ với dòng hàng. Không được mặc định rằng mọi dữ liệu có trong đối tượng lưu trữ đều an toàn để trả về API.

## 2. Đối tượng miền: bảo vệ ý nghĩa và bất biến nghiệp vụ

Đối tượng miền thể hiện điều mà hệ thống *biết và cho phép* về nghiệp vụ. Ví dụ:

- Đơn hàng phải có ít nhất một dòng hàng.
- Số lượng hàng phải dương, đơn giá không âm.
- Đơn chỉ được chuyển từ `CREATED` sang `PAID` theo quy tắc đã chọn.
- Tổng tiền được tính nhất quán từ các dòng hàng, không nhận một con số tùy ý từ client.

Một phiên bản Java minh họa:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum OrderStatus { CREATED, PAID, CANCELLED }

record OrderLine(String sku, int quantity, long unitPriceVnd) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("sku");
        if (quantity <= 0) throw new IllegalArgumentException("quantity");
        if (unitPriceVnd < 0) throw new IllegalArgumentException("unitPriceVnd");
    }

    long totalVnd() {
        return Math.multiplyExact(quantity, unitPriceVnd);
    }
}

final class Order {
    private final String tenantId;
    private final String id;
    private final List<OrderLine> lines;
    private final OrderStatus status;
    private final long version;
    private final Instant createdAt;

    Order(String tenantId, String id, List<OrderLine> lines,
          OrderStatus status, long version, Instant createdAt) {
        if (tenantId == null || tenantId.isBlank()) throw new IllegalArgumentException("tenant");
        if (id == null || id.isBlank()) throw new IllegalArgumentException("id");
        if (lines == null || lines.isEmpty()) throw new IllegalArgumentException("lines");
        if (version < 0) throw new IllegalArgumentException("version");
        this.tenantId = tenantId;
        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status);
        this.version = version;
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    Order markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Cannot pay from " + status);
        }
        return new Order(tenantId, id, lines, OrderStatus.PAID,
                         Math.addExact(version, 1), createdAt);
    }

    long totalVnd() {
        long sum = 0L;
        for (OrderLine line : lines) sum = Math.addExact(sum, line.totalVnd());
        return sum;
    }

    String tenantId() { return tenantId; }
    String id() { return id; }
    List<OrderLine> lines() { return lines; }
    OrderStatus status() { return status; }
    long version() { return version; }
    Instant createdAt() { return createdAt; }
}
```

Đây là ví dụ rút gọn: sản phẩm thực tế cần quy tắc về thanh toán, hoàn tiền, giá, tiền tệ và số nguyên nhỏ nhất của tiền. Việc dùng `long` phù hợp cho số tiền VND nguyên trong miền giá trị dự kiến; `Math.addExact` và `Math.multiplyExact` giúp phát hiện tràn số. Nếu hỗ trợ nhiều đồng tiền hay số thập phân, cần mô hình `Money` xác định rõ tiền tệ và scale.

**Điểm đáng chú ý:** `Order` không biết `_id`, collection, partition key, TTL hay cú pháp Cypher/CQL. Nó thực hiện nghiệp vụ ngay cả khi hệ thống đổi từ MongoDB sang một cách lưu trữ khác. Cách tách này không bắt buộc với mọi CRUD rất đơn giản; giá trị của nó tăng lên khi có bất biến và nhiều kiểu lưu trữ.

Đối tượng miền thường **không phải** đối tượng trả về HTTP: method `markPaid()` có ý nghĩa nghiệp vụ, còn các trường như giá vốn, metadata, version nội bộ hoặc thông tin nhạy cảm không mặc nhiên được phép công khai.

## 3. Đối tượng lưu trữ: phản ánh đặc tính của từng database

Đối tượng lưu trữ được thiết kế để lưu và lấy dữ liệu hiệu quả, phù hợp định dạng và giới hạn của engine. Nó có thể bao gồm:

- Khóa truy cập (`_id`, partition key, Redis key, graph node ID ứng dụng) và trường phục vụ chỉ mục.
- Trường phiên bản để chống ghi đè, `schemaVersion` để đọc dữ liệu cũ.
- Thông tin dẫn xuất như `totalVnd`, `customerNameSnapshot`, `lastUpdatedAt` để tránh join hoặc hỗ trợ lọc/sắp xếp.
- Cách nhúng/tách, chuẩn hóa/phi chuẩn hóa phù hợp thao tác đọc và ghi.
- Chuyển đổi kiểu `Instant` sang BSON datetime, UUID, số, danh sách hoặc thuộc tính graph.

Ví dụ, một đơn hàng có thể được lưu trong MongoDB theo dạng document:

```json
{
  "_id": "T-1:O-100",
  "tenantId": "T-1",
  "orderId": "O-100",
  "statusCode": "PAID",
  "lineItems": [
    {"sku": "BOOK-1", "qty": 2, "priceVnd": 150000}
  ],
  "totalVnd": 300000,
  "version": 3,
  "createdAt": {"$date": "2026-11-20T08:15:00Z"},
  "schemaVersion": 1
}
```

Cấu trúc này cố ý khác domain: `qty` và `priceVnd` là tên trường lưu trữ, `totalVnd` được vật chất hóa, `_id` kết hợp tenant và mã đơn để tránh va chạm khi ID chỉ duy nhất trong phạm vi tenant. Nếu ứng dụng dùng ID toàn cục duy nhất, có thể chọn khóa khác. Việc chọn khóa và chỉ mục phụ thuộc truy vấn thực tế.

### Adapter MongoDB chuyển giữa domain và document

Đặt mapper trong tầng hạ tầng, nơi được phép phụ thuộc vào MongoDB Java Driver:

```java
import java.util.Date;
import java.util.List;
import org.bson.Document;

final class MongoOrderMapper {
    Document toDocument(Order order) {
        List<Document> items = order.lines().stream()
            .map(line -> new Document("sku", line.sku())
                .append("qty", line.quantity())
                .append("priceVnd", line.unitPriceVnd()))
            .toList();

        return new Document("_id", order.tenantId() + ":" + order.id())
            .append("tenantId", order.tenantId())
            .append("orderId", order.id())
            .append("statusCode", order.status().name())
            .append("lineItems", items)
            .append("totalVnd", order.totalVnd())
            .append("version", order.version())
            .append("createdAt", Date.from(order.createdAt()))
            .append("schemaVersion", 1);
    }

    Order toDomain(Document stored) {
        List<Document> items = stored.getList("lineItems", Document.class);
        List<OrderLine> lines = items.stream()
            .map(item -> new OrderLine(
                item.getString("sku"),
                ((Number) item.get("qty")).intValue(),
                ((Number) item.get("priceVnd")).longValue()))
            .toList();

        return new Order(
            stored.getString("tenantId"),
            stored.getString("orderId"),
            lines,
            OrderStatus.valueOf(stored.getString("statusCode")),
            ((Number) stored.get("version")).longValue(),
            stored.getDate("createdAt").toInstant()
        );
    }
}
```

Hai phương thức trên minh họa *ranh giới chuyển đổi*. Đoạn `toDomain` giả định dữ liệu đã qua kiểm tra phiên bản schema và có đủ trường; adapter thực tế cần quy tắc cho thiếu field, giá trị `null`, trạng thái cũ/không hợp lệ, overflow, ngày tháng và migration. Nếu document bị lỗi, phải trả lỗi dữ liệu rõ ràng, không âm thầm dựng một `Order` vi phạm bất biến. Khi cập nhật, có thể chỉ `$set` những trường thay đổi hoặc thay thế có điều kiện, tùy yêu cầu và cơ chế tránh lost update.

Trong kiến trúc dùng một database, repository có thể đọc document → chuyển thành `Order` → thực hiện nghiệp vụ → ghi trạng thái hợp lệ. Nếu nhiều service dùng chung database, cần thống nhất quyền sở hữu schema và chiến lược cập nhật.

### Một miền có thể cần nhiều đối tượng lưu trữ

Một `Order` trong domain có thể có những biểu diễn phục vụ truy vấn khác:

| Hệ lưu trữ | Biểu diễn lưu trữ điển hình | Vì sao khác domain? |
| --- | --- | --- |
| **MongoDB** | Document `orders` với `_id`, `lineItems`, `version`, dữ liệu đọc cùng nhau | Nhúng phần có giới hạn; chỉ mục theo truy vấn; giới hạn kích thước BSON document |
| **Redis** | `order-summary:T-1:O-100` → JSON/hash được cache, có TTL | Key và TTL phục vụ truy cập nhanh; không lưu đầy đủ quy tắc miền |
| **Cassandra** | `orders_by_id` và `orders_by_customer_month` có partition/clustering keys riêng | Nhân bản dữ liệu theo truy vấn, có thể cần cập nhật nhiều bảng |
| **Neo4j** | `(:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(:Product)` với properties | Lưu quan hệ để duyệt đồ thị thay vì nhúng mọi liên kết vào object |

**Redis:** giá trị trong cache có thể chứa bản tóm tắt serialized và `expiresAt`, không nên coi đó là nguồn duy nhất để kiểm chứng số dư hay trạng thái thanh toán nếu hệ thống không thiết kế durability cho mục đích đó. Số lượng key, TTL, khả năng eviction và serialization đều là quyết định lưu trữ, không phải quy tắc của `Order`.

**Cassandra:** lưu theo `orders_by_customer_month` có nghĩa một dòng tóm tắt có thể chỉ gồm `customerId`, `createdAt`, `orderId`, `statusCode`, `totalVnd`. Một aggregate miền có thể được ghi ra nhiều bảng; cách ghi lặp tăng tốc đọc nhưng cần xử lý cập nhật, retry và đối soát. Partition key và clustering columns quyết định truy vấn hỗ trợ được.

**Neo4j:** domain `Order` có thể được khôi phục từ node `Order` và các relationship `CONTAINS`. Node/relationship là cách biểu diễn lưu trữ; domain không nhất thiết phải có lớp `Node` hay `Relationship`. Khi quan hệ nhiều bước là thao tác chính, adapter có thể trả luôn projection từ Cypher thay vì nạp đầy đủ aggregate.

Không cần dùng cả bốn công nghệ trong một hệ thống. Nên chọn kho và số lượng read model bằng dữ liệu tải thực tế và chi phí vận hành.

## 4. Dữ liệu trả về truy vấn: hợp đồng tối thiểu cho người sử dụng

Một màn hình danh sách đơn hàng thường không cần khôi phục toàn bộ `Order` để áp dụng bất biến. Nó chỉ cần dữ liệu cho một câu hỏi cụ thể:

```java
import java.time.Instant;

public record OrderSummary(
    String orderId,
    String status,
    long totalVnd,
    Instant createdAt
) {}
```

`OrderSummary` là read DTO: không có thao tác `markPaid()`, không sở hữu các dòng hàng và không có quyền ghi trở lại database. Nó cũng không nên chứa trường chỉ dành cho nội bộ (token, giá vốn, khóa lưu trữ, dữ liệu khách hàng nhạy cảm).

Một read adapter có thể **project trực tiếp** từ MongoDB sang DTO, không cần dựng `Order`:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;

import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;

final class MongoOrderSummaryQueries {
    private final MongoCollection<Document> collection;

    MongoOrderSummaryQueries(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    Optional<OrderSummary> find(String tenantId, String orderId) {
        String storageId = tenantId + ":" + orderId;

        Document doc = collection.find(eq("_id", storageId))
            .projection(fields(include("statusCode", "totalVnd", "createdAt")))
            .first();

        if (doc == null) return Optional.empty();

        return Optional.of(new OrderSummary(
            orderId,
            doc.getString("statusCode"),
            ((Number) doc.get("totalVnd")).longValue(),
            doc.getDate("createdAt").toInstant()
        ));
    }
}
```

Ví dụ này giả định `_id` thực sự được tạo bằng `tenantId + ":" + orderId` ở tầng ghi và dữ liệu có đúng các trường. Trong sản phẩm thực tế, cần chuẩn hóa/kiểm tra ID, tenant authorization, schema evolution, chiến lược xử lý projection thiếu trường và kiểm thử chỉ mục/truy vấn. Chỉ có `tenantId` trong tham số không thay thế bước xác thực quyền; tenant phải được xác định từ ngữ cảnh tin cậy.

**Lợi ích:** đọc ít byte hơn, số object cấp phát ít hơn và không phải hydrate những trường không dùng. Nhưng DTO không có nghĩa là được bỏ qua quy tắc bảo mật: API còn phải kiểm soát những đơn nào người gọi được xem và trường nào được hiển thị.

### Phân biệt projection từ database và response API

Một projection có thể mang mã lưu trữ `statusCode = "PAID"`, còn response cần nhãn quốc tế hóa hoặc hợp đồng khác:

```json
{
  "id": "O-100",
  "state": "paid",
  "amount": {
    "currency": "VND",
    "minorUnits": 300000
  }
}
```

Tầng trình bày có thể chuyển `OrderSummary` sang JSON phù hợp hợp đồng. Việc chuyển trạng thái thành chuỗi `paid`, thêm currency và đổi tên `orderId` thành `id` là **quyết định API**, không nên buộc schema database đổi theo mỗi lần client đổi thiết kế.

Một số truy vấn có thể trả **stream, trang kết quả hoặc tổng hợp** thay vì đối tượng đơn lẻ. Với Cassandra, DTO có thể được dựng từ từng `Row` qua `CqlSession`; với Neo4j, từ các cột `RETURN` của `Record`; với Redis, từ một hash hoặc JSON trong cache. Không nên chuyển trực tiếp `Row`, `Document`, `Record` của driver cho controller hay client bên ngoài.

## 5. Các luồng ứng dụng: khi nào cần domain, khi nào chỉ cần DTO?

```mermaid
flowchart TD
    A[HTTP command: pay order] --> B[Application use case]
    B --> C[Repository interface]
    C --> D[MongoDB adapter]
    D --> E[(Order document)]
    E --> D
    D --> F[Map document to Order domain]
    F --> G[Check business rules]
    G --> H[Conditional write with version]
    H --> E

    Q[HTTP query: order summary] --> R[Query service]
    R --> S[Read adapter]
    S --> E
    E --> S
    S --> T[Project fields to OrderSummary]
    T --> U[Map to API response]
```

**Luồng command:** ứng dụng nhận ý định đổi trạng thái, lấy aggregate bằng repository, gọi `markPaid()`, ghi kết quả theo điều kiện phiên bản, sau đó trả kết quả hoặc báo xung đột. Quy tắc chuyển trạng thái nằm ở domain; điều kiện cập nhật với driver nằm trong adapter.

**Luồng query:** ứng dụng nhận yêu cầu hiển thị, thực hiện projection, phân trang và map sang DTO/response; thường không cần `Order` đầy đủ vì không kiểm tra chuyển trạng thái.

Có ngoại lệ hợp lý. Truy vấn phục vụ một nghiệp vụ có quy tắc phức tạp có thể cần domain object. Ngược lại, CRUD đơn giản có thể dùng cùng một kiểu dữ liệu trong phạm vi hẹp. Quy tắc kiến trúc là **không để một kiểu đại diện cho những trách nhiệm xung đột**.

### Dùng repository interface để giữ ranh giới phụ thuộc

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String tenantId, String orderId);

    // Lưu trạng thái mới nếu dữ liệu hiện hành còn đúng phiên bản đã đọc.
    boolean saveIfVersion(Order updated, long expectedVersion);
}

interface OrderSummaryQueries {
    Optional<OrderSummary> find(String tenantId, String orderId);
}
```

Repository interface mô tả năng lực nghiệp vụ cần. Adapter có thể hiện thực bằng MongoDB Java Driver, thư viện Spring Data, hoặc một engine khác. `saveIfVersion` phải chuyển thành conditional update thực sự, không chỉ đọc phiên bản rồi ghi hai lệnh độc lập.

Ví dụ hướng cập nhật MongoDB:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

boolean savePaid(
        MongoCollection<Document> collection, Order original, Order paid) {
    UpdateResult result = collection.updateOne(
        and(
            eq("_id", original.tenantId() + ":" + original.id()),
            eq("tenantId", original.tenantId()),
            eq("version", original.version())
        ),
        combine(
            set("statusCode", paid.status().name()),
            set("version", paid.version())
        )
    );
    return result.getModifiedCount() == 1;
}
```

Đoạn ví dụ giả định `paid` được tạo bằng `original.markPaid()` và không thay đổi dòng hàng. Điều kiện phiên bản giúp chống **lost update** giữa hai thao tác cạnh tranh, nhưng chỉ bao phủ những đường ghi cùng tuân thủ phiên bản. Nếu cần cập nhật nhiều document/collection nguyên tử, phải đánh giá transaction phù hợp. Khi gặp timeout, không thể suy ra chắc chắn đã ghi thành công hay chưa; nên đọc lại trạng thái hoặc dùng định danh thao tác idempotent trước khi retry.

## 6. Một domain object có nhiều representation và read model

Trong hệ thống thực, quan hệ ánh xạ thường là **1–n hoặc n–1**, không nhất thiết 1–1:

```text
Order domain
   |
   +--> orders MongoDB (nguồn trạng thái)
   |
   +--> orders_by_customer Cassandra (danh sách phân trang)
   |
   +--> order_summary Redis cache (đọc nhanh theo khóa)
   |
   +--> graph relationships Neo4j (nếu có truy vấn quan hệ)

Các câu hỏi truy vấn:
  GET /orders/O-100          -> OrderDetailsResponse
  GET /customers/C-7/orders  -> Page<OrderSummaryResponse>
  GET /analytics/revenue     -> RevenueReportRow
```

Sơ đồ chỉ minh họa các khả năng triển khai; không khuyến nghị mặc định dùng bốn kho. Nếu chỉ MongoDB đã đáp ứng truy vấn và mục tiêu vận hành, projection ngay từ MongoDB có thể đủ.

**Nguồn dữ liệu chuẩn (source of truth)** là nơi quyết định trạng thái nghiệp vụ cuối cùng. Read model, cache và báo cáo là những hình ảnh dẫn xuất có thể đến chậm. Nếu có cache hoặc bản sao ở kho khác, phải làm rõ:

1. **Ai được ghi:** write owner duy nhất hay nhiều dịch vụ? Có chấp nhận sửa trực tiếp read model không?
2. **Khi nào đồng bộ:** cùng transaction, sự kiện qua outbox/CDC, cập nhật bất đồng bộ hay tái tính định kỳ?
3. **Thứ tự và trùng lặp:** mỗi thay đổi có `eventId`, `aggregateId`, `version`; consumer xử lý lại có an toàn không?
4. **Độ trễ:** người dùng vừa thanh toán có thể nhìn thấy trạng thái cũ ở danh sách trong bao lâu?
5. **Khôi phục:** khi cache mất, read table sai hoặc event bị xử lý lỗi, có cách rebuild và đối soát không?

Nếu write model ở MongoDB và bản tóm tắt ở Cassandra/Redis, việc ghi đồng thời hai kho từ Java không có bảo đảm giao dịch nguyên tử xuyên hệ. Một lựa chọn là lưu outbox cùng giao dịch với thay đổi nguồn (khi khả thi), rồi đẩy sự kiện cho consumer cập nhật các bản chiếu. Consumer phải idempotent và có cơ chế xử lý thứ tự sai. Cách này có đánh đổi về nhất quán cuối cùng; nó **không phù hợp** khi một bất biến nghiệp vụ bắt buộc được giữ nguyên tử xuyên hai kho tại thời điểm commit.

## 7. Những lỗi kiến trúc thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Trả trực tiếp `Document`/Cassandra `Row`/Neo4j `Record` ra API | Lộ khóa nội bộ, trường nhạy cảm, phụ thuộc schema database và codec | Chuyển sang response DTO, chọn trường theo quyền, kiểm thử hợp đồng API |
| Gắn chú thích lưu trữ và phụ thuộc driver vào mọi domain object | Quy tắc nghiệp vụ dính với engine, khó kiểm thử và đổi mô hình lưu trữ | Tách mapper/adapter khi độ phức tạp nghiệp vụ và nhu cầu thay đổi yêu cầu |
| Dùng `OrderSummary` để cập nhật đơn | Thiếu dòng hàng, phiên bản, bất biến; dễ ghi đè dữ liệu không tải về | Command đọc aggregate hoặc cập nhật có điều kiện với đầy đủ bất biến |
| Luôn dựng aggregate đầy đủ cho truy vấn danh sách | Đọc thừa, tốn bộ nhớ và lượt truy vấn, khó phân trang | Truy vấn projection trực tiếp, read model đúng query |
| Cho read DTO chứa `passwordHash`, token hoặc dữ liệu giá vốn | Rủi ro lộ dữ liệu cho client | Allowlist field, ủy quyền theo tenant/đối tượng và kiểm thử serialization |
| Dùng `enum.name()` làm hợp đồng API không có phiên bản | Đổi tên enum làm hỏng client hoặc dữ liệu cũ | Mã ổn định, mapper chuyển đổi và chính sách tương thích |
| Phi chuẩn hóa nhiều bảng/khóa nhưng không có cơ chế đối soát | Trạng thái hiển thị sai khi một bước ghi lỗi | Outbox/CDC, idempotency, version, replay/rebuild và giám sát lag |
| Mapper mặc định null/giá trị sai thành dữ liệu “hợp lệ” | Che giấu corruption, làm sai bất biến nghiệp vụ | Validation, migration có phiên bản, lỗi rõ ràng và cảnh báo |
| Controller tự dựng câu CQL/Cypher/Mongo query | Business logic trộn chi tiết driver, khó kiểm soát tenant/timeout | Query service + adapter chuyên biệt với truy vấn kiểm thử được |

Không phải mọi hệ thống cần ba bộ class cho mỗi entity. Sự tách lớp là công cụ giảm phụ thuộc và rủi ro khi trách nhiệm khác biệt; có thể áp dụng có chọn lọc cho aggregate phức tạp hoặc các API có cấu trúc trả về khác đáng kể.

## 8. Quyết định kỹ thuật khi hiện thực với Java và NoSQL

### 8.1. Kiểu dữ liệu, null và version

- **Identifier:** thống nhất chuỗi/UUID/long và phạm vi duy nhất; không cho client tự đoán khóa ghép tenant.
- **Tiền:** xác định minor unit, tiền tệ và kiểu lưu chính xác, tránh dùng `double` cho tổng tiền nghiệp vụ.
- **Thời gian:** lưu `Instant` theo UTC để so sánh/sắp xếp, chuyển timezone khi trình bày; cân nhắc precision khác nhau của engine.
- **Trường tùy chọn:** phân biệt `missing`, `null` và giá trị mặc định; dùng migration hoặc mapper có chủ đích.
- **Schema evolution:** gắn `schemaVersion` nếu dữ liệu tồn tại lâu; chuyển dữ liệu cũ có kiểm soát, không giả định mọi document có cùng cấu trúc.
- **Concurrent update:** dùng optimistic lock/version hoặc transaction đúng phạm vi; giữ kiểm tra bất biến ở đường command.

### 8.2. Chọn truy vấn và chỉ mục theo DTO

Thiết kế DTO xuất phát từ câu hỏi nghiệp vụ rồi suy ra truy vấn. Ví dụ một trang danh sách đơn theo khách cần `customerId`, `createdAt`, `status`, `totalVnd`; các thành phần lọc/sắp xếp quyết định index MongoDB hay partition/clustering key Cassandra. Trong Neo4j, `RETURN` chỉ lấy những thuộc tính cần thiết và bắt đầu từ node có index/constraint phù hợp. Với Redis, xác định một key có trả đủ giá trị cần dùng không hay phải ghép nhiều key.

Không thể tối ưu chỉ bằng cách giảm số trường DTO nếu query vẫn phải scan hoặc duyệt nhiều quan hệ; cần xem execution plan, partition fan-out, latency và byte đọc thực tế.

### 8.3. Phân biệt lỗi ở đúng tầng

| Tình huống | Tầng xử lý chính | Hành vi hợp lý |
| --- | --- | --- |
| Chuyển trạng thái trái nghiệp vụ | Domain | Trả lỗi nghiệp vụ cụ thể |
| Bản ghi không tồn tại | Repository/query adapter + application | `Optional.empty()` hoặc lỗi not-found có kiểm soát |
| Hai lệnh ghi cùng phiên bản | Adapter phát hiện, application quyết định | Conflict và đọc lại/retry có chủ đích |
| Database timeout hoặc mất kết nối | Adapter/infrastructure | Phân loại transient/unknown outcome, retry theo idempotency |
| Dữ liệu cũ thiếu trường hoặc codec sai | Mapper/migration | Chuyển phiên bản, ghi log/metric hoặc báo lỗi dữ liệu |
| Read model cập nhật chậm | Query service/application | Thể hiện chính sách eventual consistency, đo lag, có đường truy vấn nguồn khi cần |
| Không có quyền đọc đơn của tenant khác | Authentication/authorization ở application và query | Từ chối, không để lộ bản ghi dù biết ID |

Driver cụ thể ảnh hưởng cách ánh xạ exception, timeout, transaction, session và retry. Domain không nên phụ thuộc trực tiếp vào `MongoException`, `DriverException`, `RedisCommandTimeoutException` hay kiểu kết quả riêng của Neo4j; adapter chuyển chúng thành tín hiệu lỗi mà application có thể xử lý đúng.

## 9. Quy trình thiết kế từ một truy vấn cụ thể

Với `GET /customers/{customerId}/orders?status=PAID`, có thể đi qua chuỗi quyết định sau:

1. **Xác định điều cần trả về:** mỗi dòng có `orderId`, `createdAt`, `totalVnd`, `status`; có phân trang và sắp xếp.
2. **Xác định bất biến:** lệnh GET không đổi trạng thái đơn; không cần hydrate `Order` để gọi hành vi nghiệp vụ.
3. **Thiết kế DTO:** `CustomerOrderListItem` và `Page<...>`, không lộ địa chỉ giao hàng hay item chi tiết.
4. **Chọn biểu diễn lưu trữ:** với MongoDB, thử chỉ mục theo tenant/customer/status/createdAt; với Cassandra, cân nhắc bảng theo customer, bucket và trạng thái nếu phù hợp truy vấn; với cache, xác định chính sách làm mới.
5. **Hiện thực adapter:** truy vấn có filter, sort, page size và projection; map kết quả riêng của driver sang DTO.
6. **Kiểm tra quyền truy cập:** tenant và customerId do ngữ cảnh đáng tin cậy cung cấp, không chỉ tin tham số URL.
7. **Đo và kiểm chứng:** dữ liệu có khách hàng rất nhiều đơn; P95/P99 truy vấn, byte tải, số partition, chỉ mục, retry và trường hợp trạng thái mới chưa đồng bộ lên read model.

Bảng kiểm nhanh trước khi merge một tính năng:

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Quy tắc nghiệp vụ có nằm ngoài mapper/driver không? | Domain hoặc use case chịu trách nhiệm rõ ràng |
| Schema database có thể đổi mà không phá API? | Mapper và DTO là ranh giới chuyển đổi |
| Query chỉ trả trường cần thiết? | Projection hoặc read model có căn cứ |
| DTO có thiếu thông tin bắt buộc để cập nhật? | Không được dùng làm command model nếu thiếu bất biến |
| Có chính sách version, null, lỗi parse, timeout? | Có ví dụ và hành vi kiểm thử được |
| Nhân bản dữ liệu có cơ chế đồng bộ, idempotency, đối soát? | Có quy trình cụ thể và metric theo dõi |
| Đã kiểm tra quyền, tenant, dữ liệu nhạy cảm? | Mọi đường đọc/ghi đều áp dụng |

## 10. Bài tập vận dụng

Một dịch vụ Java quản lý bài viết có các chức năng:

- Tác giả chỉnh sửa tiêu đề và nội dung, chỉ được xuất bản khi nội dung hợp lệ.
- `GET /posts/{id}` hiển thị bài viết và tên tác giả.
- `GET /feeds?topic=java` trả 20 bài gần nhất với tiêu đề, tóm tắt, ảnh thumbnail và số lượt thích.
- Mỗi bài có thể có hàng trăm nghìn bình luận; người dùng phân trang theo thời gian.
- `GET /recommendations/{userId}` tìm bài được người mà người dùng theo dõi yêu thích.

**Nhiệm vụ:**

1. Xác định domain object và ít nhất hai bất biến của `Post`; giải thích vì sao danh sách bình luận không nên tự động nằm trong mọi `Post` aggregate.
2. Đề xuất một persistence object document cho nội dung bài, một read model cho feed và một cách lưu comment có hỗ trợ truy vấn phân trang.
3. Nêu vai trò khả dĩ của MongoDB, Redis, Cassandra và Neo4j mà không mặc định phải dùng tất cả.
4. Thiết kế DTO cho feed và cho chi tiết bài; chỉ rõ những trường nhạy cảm/nội bộ không được trả về.
5. Mô tả cách xử lý trường hợp bài đã được xuất bản nhưng feed chưa hiện bản mới.

**Gợi ý lời giải:** `Post` trong domain giữ `authorId`, nội dung, trạng thái và quy tắc xuất bản; version bảo vệ khỏi ghi đè. Document nội dung có `_id`, `authorId`, `content`, `statusCode`, `version` và index theo truy vấn. Bình luận lưu riêng theo `postId` và thời gian, tránh mảng vô hạn. `FeedItem` chỉ cần ID, tiêu đề, tóm tắt, thumbnail, thời gian, số lượt thích; feed có thể là projection MongoDB hoặc read model riêng theo chủ đề nếu tải chứng minh cần thiết. Redis có thể cache feed với TTL/invalidation; Cassandra phù hợp một số luồng ghi sự kiện hoặc read table có partition key dựa trên truy vấn; Neo4j có thể hỗ trợ duyệt quan hệ FOLLOW/LIKES nếu đề xuất dựa vào graph. Khi feed cập nhật bất đồng bộ, cần sự kiện có định danh, consumer idempotent, giám sát lag và chiến lược truy vấn nguồn nếu cần nhất quán ngay.

**Ghi nhớ:** đối tượng miền trả lời **“điều gì hợp lệ trong nghiệp vụ?”**; đối tượng lưu trữ trả lời **“dữ liệu được tổ chức để đọc/ghi hiệu quả ra sao?”**; dữ liệu trả về truy vấn trả lời **“người gọi cần biết chính xác những gì?”**. Ánh xạ rõ ba trách nhiệm là nền tảng để ứng dụng Java tích hợp NoSQL mà vẫn duy trì được bất biến, hiệu năng và khả năng thay đổi kiến trúc.

