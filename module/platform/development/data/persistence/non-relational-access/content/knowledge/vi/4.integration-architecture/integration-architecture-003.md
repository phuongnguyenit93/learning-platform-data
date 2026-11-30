# Repository theo khả năng nghiệp vụ thay vì ép mọi kho vào một giao diện CRUD

## 1. Vấn đề: một giao diện CRUD chưa đủ để diễn đạt nghiệp vụ

Trong ứng dụng Java, các phương thức `save()`, `findById()`, `findAll()` và `deleteById()` thường là điểm khởi đầu thuận tiện để xây dựng tầng truy cập dữ liệu. Tuy nhiên, khi ứng dụng cần đọc/ghi ở **MongoDB, Redis, Cassandra và Neo4j**, cách tạo một `GenericRepository<T, ID>` rồi buộc mọi kho triển khai như nhau dễ che khuất các khả năng và giới hạn khác biệt.

Chẳng hạn, một hệ thống bán hàng có những nhu cầu sau:

- Xem **20 đơn hàng mới nhất của một khách**, phân trang theo thời gian.
- **Giữ tồn kho nếu còn đủ hàng**, ngay cả khi nhiều yêu cầu đến đồng thời.
- Đọc **giỏ hàng tạm thời** theo khóa khách hàng và thời hạn hết hạn.
- Tìm **đường liên kết** giữa tài khoản, thiết bị và phương thức thanh toán.
- Ghi **sự kiện theo khóa phân vùng**, với lưu lượng lớn và thứ tự theo thời gian.

Nếu tất cả chỉ được biểu diễn bằng `findAll()` hoặc `save(entity)`, các điều kiện quan trọng biến mất khỏi hợp đồng: cần chỉ mục nào, phân vùng nào, cập nhật có điều kiện ra sao, giao dịch bao trùm đến đâu, dữ liệu có thể cũ hay không và thao tác nào có thể retry an toàn.

**Nguyên tắc của bài:** thiết kế repository/port theo **khả năng nghiệp vụ cần cung cấp**; adapter của từng kho chịu trách nhiệm chuyển khả năng đó thành truy vấn, khóa và giao dịch phù hợp với công nghệ.

Bài thuộc chương **Kiến trúc tích hợp** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Mục tiêu là giúp bạn tổ chức mã Java truy cập document, key-value, wide-column và graph theo đúng yêu cầu nghiệp vụ, đồng thời nhìn rõ đánh đổi về chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.

Sau bài học, bạn có thể thiết kế hợp đồng truy cập dữ liệu rõ nghĩa, chọn phạm vi repository, triển khai adapter cho các kho khác nhau và kiểm thử chúng theo cùng một hành vi quan sát được.

## 2. Vì sao ép mọi kho vào một CRUD chung gây vấn đề?

Xem một giao diện có vẻ tiện lợi:

```java
interface GenericRepository<T, ID> {
    T save(T entity);
    java.util.Optional<T> findById(ID id);
    java.util.List<T> findAll();
    void deleteById(ID id);
}
```

Các câu hỏi xuất hiện ngay khi dùng trong thực tế:

| Khả năng bị ẩn | Vấn đề khi chỉ có CRUD |
| --- | --- |
| Truy vấn theo khóa phân vùng | `findAll()` có thể đòi quét nhiều phân vùng của Cassandra |
| Lọc, sắp xếp, phân trang | `findById()` không mô tả truy vấn lịch sử theo khách và thời gian |
| Ghi có điều kiện | `save()` không nói được “chỉ giảm tồn nếu còn đủ” |
| TTL và hết hạn | `deleteById()` không thể hiện vòng đời tự hết hạn của một giỏ hàng trong Redis |
| Duyệt đường đi | `findAll()` không biểu diễn “tìm nút liên quan trong tối đa 3 bước” trên Neo4j |
| Độ mới dữ liệu | `findById()` không cho biết có thể đọc từ cache hoặc replica trễ không |
| Giao dịch và retry | `save()` không chỉ rõ ranh giới nguyên tử, trùng lặp hay timeout sau commit |

Vấn đề không nằm ở bản thân CRUD. Khi nghiệp vụ thực sự chỉ cần tạo, lấy, sửa và xóa một thực thể theo khóa, CRUD có thể đủ. Vấn đề xuất hiện khi **giao diện hứa một mô hình thao tác rộng hơn khả năng được thiết kế và kiểm chứng của kho bên dưới**.

Ví dụ, `findAll()` không có giới hạn trả về có thể hoạt động trong bản demo với 100 đối tượng nhưng gây đọc tràn bộ nhớ khi dữ liệu tăng tới hàng triệu bản ghi. Một API `save()` trả về đối tượng được ghi cũng không mặc nhiên xác nhận rằng mọi bản ghi phụ thuộc đã được commit nhất quán.

### 2.1. Hai mục đích khác nhau thường bị trộn lẫn

Cần tách:

1. **Mô hình nghiệp vụ:** người dùng cần thực hiện hành động gì và hệ thống phải bảo vệ bất biến nào?
2. **Cơ chế lưu trữ:** MongoDB dùng document/index thế nào, Redis lưu theo key/TTL ra sao, Cassandra phân vùng theo truy vấn nào, Neo4j duyệt quan hệ bằng Cypher thế nào?

Repository/port là một cách đặt **ranh giới giữa hai mục đích**. Mô hình nghiệp vụ có thể được diễn đạt bằng Java interface; adapter thực hiện chi tiết driver, truy vấn, ánh xạ dữ liệu và xử lý lỗi liên quan đến công nghệ.

Tuy nhiên, trừu tượng hóa cần thành thật. Nếu nghiệp vụ yêu cầu một phép duyệt đồ thị hoặc đòi kết quả có thể trễ một thời gian, hợp đồng phải thể hiện điều đó. Không nên cố xóa đi tính chất quan trọng của nguồn dữ liệu chỉ vì muốn dùng cùng một interface.

## 3. Đi từ use case đến hợp đồng repository

Một phương pháp thiết kế đơn giản:

1. **Viết hành động nghiệp vụ:** “khách xem lịch sử đơn”, “giữ hai sản phẩm còn tồn”, “tìm các tài khoản có thiết bị dùng chung”.
2. **Ghi dữ liệu vào và ra:** khóa định danh, bộ lọc, thứ tự, giới hạn, hình dạng kết quả.
3. **Xác định bất biến:** điều gì phải đúng sau khi thao tác thành công, kể cả khi có đồng thời?
4. **Xác định mức đảm bảo:** điểm xác nhận ghi, độ mới khi đọc, phạm vi nguyên tử, dữ liệu tồn tại qua sự cố.
5. **Quy định lỗi:** không tìm thấy, xung đột, timeout, từ chối tạm thời, kết quả không rõ đã ghi hay chưa.
6. **Chọn tên và chữ ký phương thức** phản ánh thao tác nghiệp vụ; sau đó mới thiết kế adapter.

Một bảng ánh xạ minh họa:

| Use case | Hợp đồng phù hợp | Điều cần đảm bảo |
| --- | --- | --- |
| Khách xem đơn mới nhất | `OrderHistoryQuery.latestFor(customerId, cursor, limit)` | Chỉ đơn của khách; thứ tự và phân trang ổn định |
| Kiểm tra và giữ tồn kho | `InventoryReservation.tryReserve(sku, qty, requestId)` | Không giữ vượt tồn; không lặp hiệu ứng |
| Lấy giỏ đang hoạt động | `ActiveCartStore.load(customerId)` | Có thể rỗng do hết hạn; chính sách lưu bền rõ ràng |
| Tìm quan hệ rủi ro | `AccountConnectionFinder.pathsFrom(accountId, maxDepth, limit)` | Giới hạn duyệt, lọc quan hệ và phân quyền |
| Xem lịch sử thiết bị | `DeviceEventHistory.recent(deviceId, before, limit)` | Truy vấn đúng partition/bucket và thứ tự |

**Tên phương thức là một phần của thiết kế.** `tryReserve` gợi ý khả năng thất bại có kiểm soát; `latestFor` gợi ý thứ tự; `pathsFrom` diễn đạt phép duyệt quan hệ. Đây là thông tin nghiệp vụ sẽ mất nếu mọi hành động đều bị gọi là `save` hoặc `findAll`.

## 4. Phân biệt port nghiệp vụ với adapter lưu trữ

Một bố cục theo kiểu ports and adapters có thể như sau:

```mermaid
flowchart TB
    API[REST API / Handler] --> UC[Application use cases]
    UC --> H[OrderHistoryQuery]
    UC --> R[InventoryReservation]
    UC --> C[ActiveCartStore]
    UC --> G[AccountConnectionFinder]
    H --> M[MongoDB adapter]
    H --> S[SQL adapter nếu phù hợp]
    R --> I[Adapter bảo vệ tồn kho]
    C --> K[Redis adapter]
    G --> N[Neo4j adapter]
    M --> MD[(Document store)]
    S --> RD[(Relational store)]
    I --> AD[(Nguồn tồn kho có thẩm quyền)]
    K --> KV[(Key-value store)]
    N --> GD[(Graph store)]
```

Các interface được đặt gần tầng ứng dụng hoặc domain tùy quy ước thiết kế. Tầng này quy định **cần làm gì**. Adapter là chi tiết triển khai, phụ thuộc driver và hạ tầng; tầng nghiệp vụ không phải import `MongoCollection`, `RedisTemplate`, `CqlSession` hoặc `Driver` của Neo4j.

Ví dụ: cùng một hợp đồng `OrderHistoryQuery` có thể có hai adapter, một dùng MongoDB và một dùng SQL. Điều đó **không có nghĩa** mọi loại kho đều phù hợp để đáp ứng hợp đồng: adapter chỉ được dùng khi có cách triển khai chính xác, hiệu quả và kiểm chứng được.

Lợi ích của ranh giới này là:

- Thay đổi công nghệ khi yêu cầu phát triển mà hạn chế ảnh hưởng đến use case.
- Có thể kiểm thử quy tắc nghiệp vụ mà không cần khởi động mọi cơ sở dữ liệu.
- Đặt các kiểm thử hợp đồng (*contract tests*) chung cho những adapter hứa cùng hành vi.
- Cho phép một hệ thống có nhiều khả năng lưu trữ, với trách nhiệm và độ mới dữ liệu được giải thích rõ.

Ranh giới không miễn trừ việc mô hình nghiệp vụ phải hiểu các giới hạn vận hành: ví dụ, một API không giới hạn kết quả sẽ vẫn là thiết kế tồi ngay cả khi được giấu sau interface đẹp.

## 5. Ví dụ Java: interface đi từ ngữ nghĩa nghiệp vụ

Giả sử ứng dụng quản lý đơn hàng có các model đơn giản:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
        if (value.isBlank()) throw new IllegalArgumentException("blank customerId");
    }
}

record OrderId(String value) {}

record OrderSummary(
    OrderId id,
    Instant createdAt,
    String status,
    long totalAmountMinorUnits
) {}

record OrderPage(
    List<OrderSummary> items,
    String nextCursor
) {
    OrderPage {
        items = List.copyOf(items);
    }
}

interface OrderHistoryQuery {
    // Hợp đồng: chỉ đơn của khách, mới nhất trước, tối đa 'limit'.
    // cursor là token do hệ thống cấp, không phải SQL/CQL/Cypher của client.
    OrderPage latestFor(CustomerId customerId, String cursor, int limit);
}
```

Ở đây, `OrderPage` và `OrderSummary` là **dữ liệu mà màn hình cần**, không phải bản sao một document MongoDB hoặc row Cassandra. `nextCursor` được phát từ hệ thống và cần được kiểm tra/cấp phát theo một quy tắc nhất quán. Nên giới hạn `limit` bằng cấu hình ứng dụng (ví dụ 1–100) và xác thực quyền đọc trước khi gọi repository.

Với nghiệp vụ giữ tồn kho, không dùng `save(Inventory)` vì người gọi có thể đọc một giá trị cũ rồi ghi đè khi có cập nhật cạnh tranh:

```java
record ReservationId(String value) {}

record ReservationResult(
    ReservationId reservationId,
    boolean accepted,
    String reason
) {}

interface InventoryReservation {
    // Một requestId được xử lý lặp phải có kết quả nhất quán.
    // accepted=true chỉ khi lượng hàng được giữ theo bất biến nghiệp vụ.
    ReservationResult tryReserve(
        String sku,
        int quantity,
        String requestId
    );
}
```

Hợp đồng cần được mô tả thêm trong tài liệu: `quantity` phải dương, `requestId` bắt buộc và duy nhất theo phạm vi đã định, việc ghi đã thành công có bền theo cam kết không, và khi nhận timeout thì client có thể tra cứu kết quả bằng `requestId` như thế nào.

**Chữ ký Java không tự bảo đảm các thuộc tính đó**. Adapter phải thực hiện đúng bằng cơ chế cập nhật có điều kiện, ràng buộc duy nhất hoặc giao dịch thích hợp; kiểm thử cạnh tranh và retry là bắt buộc.

### 5.1. Tách command và query khi nhu cầu khác nhau

Đọc lịch sử đơn hàng và đặt một đơn mới có ràng buộc rất khác nhau. Thay vì một interface lớn với mọi phương thức, có thể chia:

```java
record PlaceOrderCommand(
    CustomerId customerId,
    List<String> productIds
) {}

record PlaceOrderReceipt(OrderId orderId, String status) {}

interface OrderPlacement {
    PlaceOrderReceipt submit(PlaceOrderCommand cmd, String idempotencyKey);
}

interface OrderDetailsQuery {
    java.util.Optional<OrderSummary> findVisibleOrder(
        OrderId orderId,
        CustomerId requestingCustomer
    );
}
```

`OrderPlacement` là khả năng thực hiện hành động có bất biến; `OrderDetailsQuery` là khả năng truy vấn dữ liệu được phép hiển thị. Việc tách này chỉ thực sự hữu ích nếu tránh được interface quá rộng hoặc giúp diễn đạt chính xác hành vi. Không cần tạo hàng chục interface nhỏ cho những thao tác vốn cùng một trách nhiệm rõ ràng.

## 6. Thiết kế hợp đồng gắn với mô hình truy cập dữ liệu

Mỗi kho dữ liệu có những thao tác thuận lợi, nhưng repository phải được suy ra từ **câu hỏi nghiệp vụ**, rồi kiểm tra xem kho có triển khai phù hợp không.

### 6.1. Document / MongoDB: truy vấn theo trường và hình dạng đối tượng

Trường hợp phù hợp: danh sách đơn hàng theo `customerId` và thời gian; chi tiết một đơn có các dòng hàng cần đọc cùng nhau. Adapter có thể tổ chức dữ liệu đơn thành mỗi document một đơn và chỉ mục ghép hỗ trợ truy vấn lịch sử.

Ví dụ *minh họa truy vấn cho trang đầu*, giả sử mọi đơn có `orderId` kiểu string:

```javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1,
  orderId: -1
});

db.orders.find(
  { customerId: "customer-101" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1, totalAmountMinorUnits: 1 }
).sort({ createdAt: -1, orderId: -1 }).limit(20);
```

Chỉ mục và điều kiện truy vấn phải được kiểm tra bằng `explain` với dữ liệu thực tế. Nếu dùng cursor cho trang sau, điều kiện phải dựa trên cặp khóa sắp xếp `(createdAt, orderId)` và được xử lý nhất quán khi nhiều đơn có cùng `createdAt`.

Adapter MongoDB có thể sử dụng Java driver với `MongoCollection<Document>`; ví dụ dưới chỉ triển khai thao tác trang đầu để làm rõ vị trí ánh xạ:

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.*;

final class MongoLatestOrders {
    private final MongoCollection<Document> collection;

    MongoLatestOrders(MongoCollection<Document> collection) {
        this.collection = Objects.requireNonNull(collection);
    }

    List<OrderSummary> firstPage(CustomerId customerId, int requestedLimit) {
        if (requestedLimit < 1) throw new IllegalArgumentException("limit");
        int limit = Math.min(requestedLimit, 100);
        List<OrderSummary> result = new ArrayList<>();

        for (Document row : collection.find(eq("customerId", customerId.value()))
                .sort(orderBy(descending("createdAt"), descending("orderId")))
                .limit(limit)) {
            result.add(new OrderSummary(
                new OrderId(row.getString("orderId")),
                row.getDate("createdAt").toInstant(),
                row.getString("status"),
                row.getLong("totalAmountMinorUnits")
            ));
        }
        return result;
    }
}
```

Ví dụ sử dụng lớp adapter này chỉ để minh họa cách cô lập chi tiết BSON, truy vấn và ánh xạ bên trong tầng hạ tầng. Khi triển khai đầy đủ `OrderHistoryQuery`, cần thêm phân trang, xác thực cursor, xử lý lỗi và hợp đồng độ mới dữ liệu. Các trường BSON phải có đúng kiểu như đã quy định khi ghi; nếu không, phép ánh xạ phải kiểm tra và xử lý schema cũ.

**Ranh giới chính:** use case không cần biết cấu trúc `Document`; adapter hiểu cách thực hiện truy vấn để bảo đảm dữ liệu đúng, đủ và có thứ tự.

### 6.2. Key-value / Redis: cache, phiên và TTL là khả năng rõ nghĩa

Một interface `ActiveCartStore` biểu diễn giỏ hàng đang hoạt động có thể thiết kế như sau:

```java
import java.time.Duration;
import java.util.Optional;

record CartSnapshot(
    CustomerId owner,
    List<String> itemSkus,
    Instant lastUpdatedAt
) {}

interface ActiveCartStore {
    Optional<CartSnapshot> load(CustomerId customerId);

    // Lưu giỏ với thời gian sống do nghiệp vụ cho phép.
    void put(CartSnapshot cart, Duration ttl);

    void evict(CustomerId customerId);
}
```

Với Redis, adapter có thể ánh xạ `customerId` thành khóa có namespace, ví dụ `cart:v1:customer-101`, serialize dữ liệu và thiết lập TTL. Một cache miss hoặc hết hạn không nhất thiết là “khách hàng chưa từng có giỏ hàng”; đó là trạng thái **không có bản sao đang hoạt động** theo cam kết của store.

Nếu Redis chỉ là **cache** cho dữ liệu bền từ kho khác, nên phân biệt hợp đồng:

```java
interface ProductCache {
    Optional<ProductView> getIfPresent(String productId);
    void put(String productId, ProductView product, Duration ttl);
    void invalidate(String productId);
}

interface ProductCatalog {
    ProductView getAvailableProduct(String productId);
}
```

`ProductCatalog` là khả năng nghiệp vụ trả dữ liệu sản phẩm; `ProductCache` là cơ chế hỗ trợ có thể trượt và cần fallback. Tầng ứng dụng cần xác định dữ liệu giá, tồn kho hoặc quyền hạn có được phép phục vụ từ cache chậm cập nhật hay không. Không thể dùng TTL như lời bảo đảm rằng dữ liệu luôn mới.

Điểm cần kiểm chứng với Redis: giá trị hết hạn, eviction khi đầy bộ nhớ, dữ liệu lúc restart, cache stampede, hot key và chính sách đồng bộ với nguồn có thẩm quyền.

### 6.3. Wide-column / Cassandra: repository gắn với partition và truy vấn

Cassandra thường yêu cầu thiết kế bảng theo mẫu truy vấn. Hợp đồng:

```java
record ShipmentEvent(
    String shipmentId,
    Instant occurredAt,
    String eventId,
    String status
) {}

interface ShipmentEventHistory {
    // Truy cập theo shipmentId và giới hạn thời gian, có phân trang.
    List<ShipmentEvent> recent(
        String shipmentId,
        Instant beforeExclusive,
        int limit
    );
}
```

Ví dụ CQL cho một cách lưu theo kiện hàng:

```sql
CREATE TABLE shipment_events_by_shipment (
    shipment_id text,
    occurred_at timestamp,
    event_id uuid,
    status text,
    PRIMARY KEY ((shipment_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Trong một partition `shipment_id`, các hàng được sắp xếp theo clustering columns. Adapter dùng Java driver và câu lệnh chuẩn bị sẵn (*prepared statement*) để truy cập đúng khóa phân vùng. Khi truy vấn tăng theo thời gian, một kiện hàng có lịch sử rất dài có thể làm partition quá lớn; lúc đó cần đánh giá bucket theo thời gian hoặc phương án tổ chức dữ liệu khác.

Ví dụ:

```sql
SELECT occurred_at, event_id, status
FROM shipment_events_by_shipment
WHERE shipment_id = ?
  AND occurred_at < ?
LIMIT ?;
```

Câu truy vấn chỉ mô tả trang đầu hoặc một cửa sổ dữ liệu; thực tế cần thiết kế cursor/phân trang nhất quán với thứ tự và cách driver cung cấp paging state. Không đưa thẳng paging state hoặc CQL query do người dùng tự tạo vào public API mà không kiểm soát.

Nếu có use case “tìm mọi sự kiện của tất cả kiện hàng có trạng thái ERROR”, đó là **mẫu truy cập khác**. Không nên thêm `findAllByStatus` vào repository trên rồi mong Cassandra tự tìm nhanh trên toàn bộ partition. Hãy thiết kế bảng/projection cho mẫu truy cập mới, hoặc cân nhắc kho tìm kiếm/phân tích thích hợp nếu yêu cầu cho phép.

### 6.4. Graph / Neo4j: phép duyệt là hành vi, không phải CRUD của nút

Khi nghiệp vụ hỏi “từ tài khoản A, tìm chuỗi tài khoản có liên hệ qua thiết bị chung trong tối đa 3 bước”, giao diện hợp lý là phép duyệt được giới hạn:

```java
record ConnectionPath(List<String> accountIds) {}

interface AccountConnectionFinder {
    List<ConnectionPath> findPaths(
        String startAccountId,
        int maxHops,
        int maxResults
    );
}
```

Adapter Neo4j có thể dùng Cypher, nhưng phải kiểm tra quyền và giới hạn số cạnh duyệt. Ví dụ cố định độ sâu tối đa 3 để minh họa:

```cypher
MATCH (start:Account {id: $startId})
MATCH p = (start)-[:SHARED_DEVICE*1..3]-(other:Account)
WHERE other.id <> $startId
RETURN [node IN nodes(p) | node.id] AS accountIds
LIMIT $limit
```

Không được nội suy tùy ý biểu thức Cypher từ đầu vào người dùng. Các tham số `startId` và `limit` phải được ràng buộc, `limit` được chặn trên. Nếu nghiệp vụ cho chọn độ sâu linh hoạt, adapter cần kiểm soát cú pháp và giới hạn một cách an toàn, đồng thời đo kế hoạch truy vấn.

Các bài toán quan hệ có thể dùng Neo4j khi cần duyệt nhiều bước, nhưng không vì vậy mà mọi phép `findById` đơn giản đều phải chuyển sang graph database. Đối với đồ thị có nút bậc cao, truy vấn số bước nhỏ vẫn có thể mở rộng rất nhiều quan hệ; cần profile truy vấn và giới hạn ngân sách.

## 7. Repository cần nói rõ quyền và trách nhiệm dữ liệu

Một interface có thể bị dùng sai nếu không công bố những điều kiện ngoài kiểu Java. Với mỗi phương thức, tài liệu cần thể hiện:

| Thuộc tính hợp đồng | Câu hỏi phải trả lời |
| --- | --- |
| Identity | Đầu vào định danh cá thể hay một tập? Ai được phép đọc/ghi? |
| Query shape | Bộ lọc, sort, projection, phân trang và giới hạn nào được bảo đảm? |
| Missing result | Không tồn tại, hết hạn và chưa đồng bộ được phân biệt như thế nào? |
| Mutation semantics | Tạo mới, thay thế, append, compare-and-set hay cập nhật từng phần? |
| Idempotency | Gọi hai lần với cùng mã yêu cầu có gây thêm hiệu ứng không? |
| Consistency | Đọc sau ghi, concurrent write và replica lag được xử lý ra sao? |
| Durability | Khi trả thành công, dữ liệu được xác nhận ghi ở mức nào? |
| Atomic scope | Một khóa, một document, một partition, nhiều bản ghi hay một giao dịch? |
| Failure | Timeout, kết quả chưa rõ, conflict, unavailable có diễn đạt được không? |
| Bounds | Có giới hạn số kết quả, thời gian, kích thước, độ sâu duyệt và tải không? |

Phân quyền thường nằm ở biên ứng dụng hoặc domain service, nhưng repository tuyệt đối không được trở thành đường đi bỏ qua kiểm soát dữ liệu. Ví dụ, thay vì `findById(orderId)` rồi quên kiểm tra chủ sở hữu, có thể dùng `findVisibleOrder(orderId, requestingCustomer)` và buộc điều kiện sở hữu được kiểm tra ở một ranh giới đáng tin cậy. Với quyền phức tạp, cần phối hợp chính sách ứng dụng và lọc dữ liệu tại nguồn; tên phương thức không thay thế kiểm tra thực tế.

## 8. Tránh rò rỉ chi tiết hạ tầng ra tầng nghiệp vụ

Dấu hiệu trừu tượng hóa chưa tốt:

```java
// Ví dụ nên tránh tại tầng ứng dụng:
MongoCollection<Document> getOrderCollection();
Object runRawCql(String query);
String executeCypher(String cypher);
void setRedisKey(String key, String payload);
```

Khi use case gọi những API này, nó phải tự quyết định cấu trúc document, cách đặt key, CQL/Cypher, TTL, paging, retry và quyền truy cập. Khi thay đổi kho, gần như toàn bộ mã nghiệp vụ có thể phải thay.

Một adapter hợp lý thực hiện các công việc cụ thể:

1. **Dịch yêu cầu** từ value objects và DTO nghiệp vụ thành thao tác driver.
2. **Ánh xạ dữ liệu** từ BSON/Redis payload/CQL row/graph record sang kiểu Java của hợp đồng.
3. **Bảo vệ giới hạn**: số kết quả, kích thước payload, cursor, deadline và concurrency.
4. **Xử lý ngoại lệ**: chuyển lỗi kỹ thuật thành lỗi có ý nghĩa để use case quyết định retry/hiển thị.
5. **Gắn quan sát**: metric, trace và log có phân loại thao tác, kết quả, mức trễ và mã lỗi.

Điều này không yêu cầu giấu mọi tính chất công nghệ. Nếu nghiệp vụ thực sự cần **đọc dữ liệu có thể cũ trong 5 giây**, hợp đồng có thể có tên thể hiện điều đó, ví dụ `ProductSearchProjection`; nhưng không nên trả một tùy chọn driver thô như `ReadPreference` ra API nghiệp vụ nếu chính sách đọc đã được xác định bởi use case.

## 9. Nhiều nguồn dữ liệu: xác định nơi có thẩm quyền và mức đồng bộ

Một ứng dụng có thể dùng nhiều kho vì mỗi kho phục vụ một khả năng khác nhau. Tuy nhiên, cùng một giá trị nghiệp vụ không nên có nhiều “nguồn sự thật” mà không có quy tắc rõ ràng.

Ví dụ: đơn hàng được ghi ở nguồn có thẩm quyền, Redis chỉ giữ bản sao đọc nhanh và Neo4j có một projection các quan hệ phục vụ phân tích.

```mermaid
flowchart LR
    C[Checkout use case] --> P[OrderPlacement port]
    P --> A[(Kho đơn có thẩm quyền)]
    A --> O[Transactional outbox / event publishing]
    O --> E[Event consumer]
    E --> R[(Redis cache / read model)]
    E --> G[(Neo4j relationship projection)]
    Q[OrderHistoryQuery] --> A
    V[Product or relation query] --> R
    V --> G
```

Đây là **một phương án kiến trúc**, không phải mẫu bắt buộc cho mọi ứng dụng. Có trường hợp một kho đáp ứng đủ các mẫu truy cập; việc thêm kho thứ hai chỉ tăng chi phí đồng bộ, sao lưu, bảo mật và phục hồi.

Khi có bản sao/projection, cần xác định:

- **Ai là nguồn có thẩm quyền?** Khi dữ liệu lệch nhau, nguồn nào quyết định trạng thái đúng?
- **Làm sao truyền thay đổi?** Sự kiện từ đâu, đảm bảo phát ra thế nào, có thể đến trễ hoặc đến lặp không?
- **Độ mới được phép là bao lâu?** Luồng nào chấp nhận dữ liệu cuối cùng sẽ đồng bộ, luồng nào phải đọc trực tiếp từ nguồn ghi?
- **Khi đồng bộ thất bại?** Có retry, dead-letter, cảnh báo, replay và rebuild projection không?
- **Khi thay đổi schema?** Phiên bản sự kiện và backfill có được quản lý không?

Nếu cùng một transaction của nguồn có thẩm quyền cần ghi dữ liệu và công bố sự kiện, cách **transactional outbox** thường đáng khảo sát: lưu thay đổi nghiệp vụ và bản ghi outbox trong cùng một giao dịch của nguồn hỗ trợ giao dịch, rồi chuyển giao sự kiện bất đồng bộ. Việc này giảm nguy cơ “ghi dữ liệu thành công nhưng mất sự kiện” so với hai lệnh độc lập. Tuy nhiên, consumer vẫn phải chịu được sự kiện trùng hoặc gửi lại; hệ thống không tự có giao dịch nguyên tử xuyên MongoDB, Redis, Cassandra, Neo4j chỉ vì thêm outbox.

### 9.1. CQRS là lựa chọn kiến trúc, không phải điều kiện để dùng repository

Có thể dùng một mô hình đọc riêng để tối ưu `latestFor` trong khi mô hình ghi bảo vệ bất biến nghiệp vụ. Đó là một dạng tách luồng đọc/ghi (*CQRS*). Nhưng nếu cùng một model và cùng một kho đã đáp ứng nhu cầu, không cần dựng pipeline chỉ để “đúng mẫu kiến trúc”.

Quyết định tách đọc/ghi nên dựa trên bằng chứng: truy vấn đọc phức tạp, tải đọc lớn, yêu cầu chỉ mục khác hẳn ghi hoặc khả năng chấp nhận độ trễ đồng bộ.

## 10. Transaction, nhất quán và lỗi thuộc về hợp đồng

Chọn repository theo khả năng không dừng ở đặt tên phương thức. Người sử dụng cần hiểu thao tác hứa gì khi có lỗi.

### 10.1. Phạm vi nguyên tử

- **Một document** ở MongoDB, **một thao tác trên key** ở Redis, **một cập nhật theo mô hình Cassandra** hay **một transaction** ở Neo4j có các phạm vi bảo đảm khác nhau theo thao tác và cấu hình.
- Một use case như “đặt hàng + trừ tồn + thanh toán” đi qua nhiều dịch vụ không thể suy ra có giao dịch nguyên tử chỉ từ việc mỗi repository có `save()`.
- Nếu bắt buộc bảo vệ bất biến xuyên nhiều thực thể, chọn nguồn có thẩm quyền và chiến lược phù hợp: giao dịch tại một kho, cập nhật có điều kiện, reservation, hoặc phối hợp bất đồng bộ với bù trừ nơi nghiệp vụ cho phép.

Repository nên **không** tự hứa “giao dịch toàn hệ thống” nếu không thể kiểm chứng. Các điều kiện phải nằm trong hợp đồng hoặc trong use case phối hợp nhiều port.

### 10.2. Timeout không đồng nghĩa thao tác chưa thực hiện

Ví dụ client Java gọi `tryReserve` và nhận timeout sau 2 giây. Có ba khả năng: lệnh chưa tới server; server đã từ chối; server đã giữ hàng nhưng phản hồi thất lạc.

Hành vi phù hợp có thể là:

1. Tạo `requestId` duy nhất từ đầu.
2. Ghi và tra cứu kết quả theo `requestId` ở nguồn có thẩm quyền.
3. Nếu phản hồi bị mất, truy vấn lại trạng thái yêu cầu trước khi quyết định gửi lệnh gây tác dụng phụ.
4. Chỉ retry theo chính sách phù hợp với tính lặp an toàn và giới hạn số lần thử.

Nếu contract không quy định trạng thái chưa rõ, tầng ứng dụng có thể trả “thất bại” trong khi hàng đã được giữ, hoặc tự thực hiện một lần giữ mới. Đây là lỗi nghiệp vụ, không chỉ lỗi kết nối.

### 10.3. Phân loại lỗi ở biên adapter

Một tập kết quả/ngoại lệ minh họa:

| Trạng thái | Ý nghĩa nghiệp vụ | Hành vi thường thấy |
| --- | --- | --- |
| `NotFound` | Không có dữ liệu theo điều kiện đã định | Trả rỗng/404 phù hợp với use case |
| `Conflict` | Yêu cầu không còn hợp lệ với phiên bản/trạng thái hiện tại | Đọc lại, thông báo xung đột, thử lại có điều kiện |
| `Unavailable` | Dịch vụ lưu trữ đang tạm không đáp ứng | Thử lại có giới hạn, circuit breaker hoặc trả lỗi tạm thời |
| `UnknownWriteOutcome` | Không xác nhận được thao tác đã commit hay chưa | Tra cứu theo idempotency key; tránh retry mù |
| `DataCorruptionOrMappingError` | Dữ liệu lưu không khớp schema/hợp đồng | Cảnh báo và xử lý có kiểm soát; không coi là không tìm thấy |

Không nên dịch **mọi** exception thành `Optional.empty()`; làm vậy sẽ biến mất kết nối thành “không có đơn hàng” và gây dữ liệu hiển thị sai. Ngược lại, không nên để tầng ứng dụng phân nhánh theo hàng chục loại exception riêng của MongoDB/Redis/Cassandra/Neo4j nếu các loại lỗi đó cùng một ý nghĩa với use case.

## 11. Tránh interface phình to và abstraction sai

Hai thái cực thường gặp:

**Interface quá rộng:**

```java
interface UniversalStore<T, ID> {
    T save(T value);
    T upsert(T value);
    T findById(ID id);
    List<T> findAll();
    List<T> search(String expression);
    List<T> traverse(String startId, int depth);
    void expire(ID id, long seconds);
    void beginTransaction();
    void commit();
}
```

Chỉ một số kho có thể triển khai hợp lý một số phương thức; những adapter khác phải ném `UnsupportedOperationException` hoặc lén quét toàn bộ dữ liệu. Đây là dấu hiệu hợp đồng đang mô tả một tập chức năng tưởng tượng, không phải một khả năng nghiệp vụ nhất quán.

**Interface quá vụn:**

```java
interface FindOrderById { /* ... */ }
interface FindOrderByCustomer { /* ... */ }
interface CountOrdersByCustomer { /* ... */ }
interface FindOrderByStatus { /* ... */ }
```

Chia nhỏ từng câu lệnh SQL/CQL có thể tạo rất nhiều interface mà không giúp mô hình nghiệp vụ rõ hơn. Hãy nhóm những thao tác phục vụ **cùng một trách nhiệm và cùng một ranh giới nhất quán**, rồi tách khi có lý do thật sự như tốc độ phát triển, kiểm thử, quyền hạn hoặc triển khai khác nhau.

Một cách kiểm tra nhanh: “Nếu thay đổi nơi lưu trữ nhưng không đổi hành vi nghiệp vụ, tôi có phải sửa use case không?” Nếu câu trả lời là có vì use case phải biết key, query syntax, cursor thô hoặc exception driver, ranh giới có thể đang bị rò rỉ.

## 12. Kiểm thử repository theo hợp đồng, không chỉ mock

Mock giúp kiểm thử quy tắc application service, nhưng không chứng minh adapter thực sự đảm bảo nguyên tử, chỉ mục, TTL, đồng bộ hay cách phân trang. Nên kết hợp hai lớp kiểm thử:

1. **Unit test/use case test:** thay port bằng fake để kiểm tra luồng nghiệp vụ, trường hợp thiếu dữ liệu, xung đột và quyết định hiển thị.
2. **Contract/integration test:** chạy adapter với kho phù hợp hoặc môi trường kiểm thử đại diện; xác nhận hành vi quan sát được của port. Đối với concurrency, retry và tính nhất quán, cần phép thử có cạnh tranh thật.

Ví dụ bộ tình huống cho `InventoryReservation`:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Còn 5 sản phẩm, giữ 2 | Thành công; lượng còn lại đúng |
| Còn 1 sản phẩm, giữ 2 | Từ chối; không ghi một phần làm âm tồn |
| Hai yêu cầu khác nhau cùng giữ 4 khi chỉ còn 5 | Không thể cùng thành công nếu bất biến cấm vượt tồn |
| Gửi lại cùng `requestId` | Không tạo một reservation mới hay trừ tồn lần thứ hai |
| Timeout sau khi commit | Có thể xác định trạng thái bằng mã yêu cầu hoặc quy trình đối soát |
| Khởi động lại thành viên trong lúc ghi | Hành vi phù hợp với cam kết độ bền và trạng thái lỗi |

Đối với `OrderHistoryQuery`, bộ test cần xem thứ tự giảm dần, phân trang khi có cùng timestamp, lọc quyền sở hữu, giới hạn kết quả, dữ liệu đến trong lúc phân trang, và cách cursor hết hạn hoặc không hợp lệ.

Đối với `AccountConnectionFinder`, kiểm thử đường đi đúng, node nhiều cạnh, vòng lặp, độ sâu lớn nhất, số kết quả, truy cập trái quyền và timeout. Một adapter vượt bài test đồ thị nhỏ chưa đủ cho tải thật: cần benchmark với phân bố quan hệ đại diện.

**Contract test không có nghĩa mọi adapter phải cho cùng số millisecond**. Nó xác nhận cùng ý nghĩa nghiệp vụ; hiệu năng và khả năng mở rộng cần tiêu chí đo riêng cho từng phương án.

## 13. Đánh giá hiệu năng và quan sát theo use case

Khi các repository có tên nghiệp vụ, việc đo lường cũng rõ ràng hơn. Thay vì chỉ giám sát “database query latency”, có thể ghi:

- `OrderHistoryQuery.latestFor`: p50/p95/p99, số trang, số dòng đọc, tình trạng sử dụng chỉ mục.
- `InventoryReservation.tryReserve`: tỷ lệ thành công, xung đột, retry, kết quả không xác định, số lần vi phạm bất biến (mục tiêu bằng 0).
- `ActiveCartStore.load`: cache hit/miss, TTL, độ trễ, mất kết nối.
- `ShipmentEventHistory.recent`: partition được truy cập, kích thước dữ liệu và chi phí lấy trang tiếp.
- `AccountConnectionFinder.findPaths`: độ sâu, số nút/cạnh được duyệt, mức phân nhánh và phân vị độ trễ.

Một trace có thể nối `HTTP request → use case → repository port → adapter → driver`. Log không nên ghi nội dung dữ liệu nhạy cảm, toàn bộ query có bí mật hoặc thông tin nhận dạng khi không cần thiết. Trường metric nên có số chiều hợp lý; không gắn từng `customerId` hoặc `orderId` vào nhãn metric làm nổ cardinality.

Đánh giá chỉ có ý nghĩa khi dùng dataset và workload tương ứng nghiệp vụ: cache miss, khách có lịch sử cực dài, hot partition, nút đồ thị nhiều cạnh, sự cố replica, retry và dữ liệu mới cập nhật. Kết quả benchmark của một thao tác `findById` đơn giản không được dùng để kết luận toàn bộ hệ thống đáp ứng yêu cầu.

## 14. Lộ trình chuyển từ repository CRUD đang có

Không cần viết lại toàn bộ tầng persistence trong một lần. Có thể cải tiến theo từng use case quan trọng:

1. **Thống kê cách sử dụng hiện tại:** tìm các nơi gọi `findAll`, `save` và những truy vấn đặc biệt; đối chiếu với hành động nghiệp vụ.
2. **Chọn đường truy cập rủi ro cao:** ví dụ cập nhật tồn kho cạnh tranh, lịch sử đơn hàng phân trang, cache của dữ liệu nhạy cảm.
3. **Định nghĩa port theo khả năng:** mô tả đầu vào/đầu ra, bất biến, mức nhất quán, timeout và quyền truy cập.
4. **Viết adapter bọc cơ chế cũ nếu đáp ứng được:** chuyển use case sang port mà không cần thay kho ngay.
5. **Thêm contract tests và đo tải:** kiểm tra tính đúng đắn, khả năng retry, độ trễ và dữ liệu lớn.
6. **Loại đường truy cập thô đã thay thế:** khi tất cả caller liên quan đã dùng port mới, gỡ phương thức chung đang khuyến khích cách truy vấn sai.

Trong quá trình chuyển đổi, hai đường ghi cũ/mới cùng tồn tại có thể dẫn tới cập nhật không nhất quán. Cần kiểm soát thời điểm đổi luồng, xác định nguồn có thẩm quyền và tránh để một use case vô tình ghi hai nơi.

### Ví dụ trước và sau

**Trước** — use case phải biết cách lấy tất cả đơn rồi lọc trong bộ nhớ:

```java
List<Order> orders = genericRepository.findAll();
List<Order> mine = orders.stream()
    .filter(o -> o.customerId().equals(customerId))
    .sorted(/* sắp xếp theo ngày tạo */)
    .limit(20)
    .toList();
```

**Sau** — use case yêu cầu đúng mẫu truy cập và adapter lo truy vấn có giới hạn tại nguồn:

```java
OrderPage page = orderHistoryQuery.latestFor(
    customerId,
    cursor,
    20
);
```

Ví dụ trước còn có thể làm lộ dữ liệu giữa khách hàng nếu có nhầm lẫn phân quyền; ví dụ sau chỉ thực sự an toàn khi caller đã được xác thực và adapter thực hiện đúng kiểm tra chủ sở hữu/hợp đồng truy cập. Interface là công cụ giúp đặt ranh giới, không thay thế cơ chế bảo vệ dữ liệu.

## 15. Bài thực hành thiết kế

Một ứng dụng Java quản lý khóa học có bốn chức năng:

1. Sinh viên xem **20 bài học đã hoàn thành gần nhất**.
2. Hệ thống ghi nhận **một lần hoàn thành duy nhất cho mỗi học viên/bài học**, kể cả khi thiết bị gửi lại sự kiện.
3. Trang chủ hiển thị **danh sách gợi ý tạm thời** và chấp nhận dữ liệu cũ trong tối đa 2 phút.
4. Tìm **chuỗi môn học tiên quyết** trong tối đa 5 bước, có thể có nhiều nhánh.

Hãy thực hiện:

- Viết một interface Java cho từng khả năng hoặc nhóm khả năng có trách nhiệm thống nhất. Tên phương thức phải mô tả đầu vào, kết quả và ý nghĩa nghiệp vụ.
- Với từng interface, nêu ranh giới nguyên tử, yêu cầu idempotency, độ mới, phân trang/độ sâu và lỗi có thể xảy ra.
- Chọn ứng viên MongoDB, Redis, Cassandra, Neo4j hoặc một kho quan hệ; giải thích bằng cách truy cập dữ liệu và bất biến, không chỉ bằng tên sản phẩm.
- Viết hai tình huống contract test cho hành vi đúng, một tình huống cạnh tranh hoặc retry, một tình huống hiệu năng với dữ liệu cực trị.
- Nếu dùng nhiều kho, xác định nguồn dữ liệu có thẩm quyền, projection/cache, cách cập nhật và cách khôi phục.

**Gợi ý tự đánh giá:** thao tác “hoàn thành bài học” cần một cơ chế tránh tạo hiệu ứng trùng, không thể được chứng minh chỉ bằng `save(Progress)`; danh sách gợi ý có thể cache nếu việc cũ 2 phút được phép; chuỗi tiên quyết là phép duyệt cần giới hạn, có thể đánh giá graph store; lịch sử hoàn thành cần được thiết kế theo khóa học viên và thứ tự thời gian.

## 16. Checklist trước khi chốt một repository

| Câu hỏi kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Phương thức có tên theo hành động nghiệp vụ? | Người đọc biết dùng để làm gì, không cần biết kho dữ liệu |
| Kết quả có đúng hình dạng use case cần? | DTO/value object rõ nghĩa, tránh trả đối tượng driver |
| Có giới hạn truy vấn? | Limit, cursor, time range hoặc max depth rõ ràng |
| Có hợp đồng đúng đắn? | Bất biến, idempotency, quyền truy cập và độ mới được xác định |
| Có lỗi phân loại rõ? | Missing, conflict, unavailable, unknown outcome được xử lý |
| Adapter dùng đúng khả năng kho? | MongoDB index, Redis key/TTL, Cassandra partition, Neo4j traversal được chứng minh |
| Có test và số đo? | Contract tests, concurrency, retry, benchmark theo tải thực tế |
| Nếu nhiều kho thì đã rõ nguồn có thẩm quyền? | Có quy trình đồng bộ, xử lý trùng, replay và khôi phục |

Repository không bắt buộc phải là một interface cho mỗi bảng/collection, cũng không phải một lớp bao trùm mọi tính năng của một database. **Ranh giới hữu ích là nhóm khả năng nghiệp vụ có cùng cam kết**. Khi interface thể hiện rõ việc đọc gì, ghi gì và điều gì phải đúng, ứng dụng Java có thể khai thác điểm mạnh của MongoDB, Redis, Cassandra hoặc Neo4j mà vẫn giữ cấu trúc mã dễ hiểu và có thể kiểm chứng.
