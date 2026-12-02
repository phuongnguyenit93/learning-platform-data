# Projection, aggregation và phân trang theo khả năng truy vấn

## 1. Một truy vấn MongoDB cần trả đúng dữ liệu, đúng hình dạng và đúng phạm vi

Một ứng dụng Java sử dụng Spring Data MongoDB thường bắt đầu bằng `MongoRepository<OrderDocument, String>` với các phương thức `findBy...`. Khi dữ liệu tăng, cách trả toàn bộ `OrderDocument` cho mọi màn hình sẽ dần không còn phù hợp: trang danh sách chỉ cần vài trường, dashboard cần số liệu tổng hợp, còn màn hình cuộn lịch sử không cần đếm toàn bộ đơn hàng ở mỗi request.

Trong chương **Spring Data MongoDB**, thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, mục tiêu rộng của dịch vụ là thực hành truy cập các kho NoSQL bằng Java, lựa chọn cách đọc/ghi và đánh giá index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này đi sâu vào câu hỏi:

> Khi nào dùng **projection**, khi nào dùng **aggregation**, và khi nào dùng **Page**, **Slice** hoặc **Window/keyset** để trả kết quả phù hợp với khả năng truy vấn thực tế của MongoDB?

Ba khái niệm xử lý những việc khác nhau:

- **Projection:** chọn hoặc biến đổi các trường cần trả, ví dụ từ document đơn hàng rất lớn chỉ lấy mã, ngày tạo, trạng thái và tổng tiền.
- **Aggregation:** chạy pipeline `match → unwind/group → project/sort` để tổng hợp, tính toán hoặc đổi cấu trúc dữ liệu.
- **Pagination/scrolling:** giới hạn và tiếp tục duyệt tập kết quả theo thứ tự, tránh trả cả triệu document một lần.

Một API dùng đúng `Pageable` nhưng filter sai vẫn có thể trả dữ liệu ngoài tenant; một projection chỉ trả ít field nhưng aggregation quét toàn bộ collection vẫn có thể chậm; một cursor không mang đủ sort keys có thể bỏ sót dữ liệu. Vì vậy phải thiết kế **ngữ nghĩa truy vấn, hình dạng kết quả, chỉ mục và tính nhất quán** như một hợp đồng thống nhất.

Sau bài học, bạn sẽ có khả năng xây repository projections và DTOs, viết pipeline với `MongoTemplate` hoặc `@Aggregation`, lựa chọn `Page`/`Slice`/`Window` đúng theo nhu cầu, xử lý sorting/index, triển khai Java service có validation và kiểm thử kết quả khi dữ liệu thay đổi giữa các trang.

## 2. Bài toán mẫu và MongoDB document

Giả sử nền tảng bán hàng phục vụ nhiều cửa hàng (tenant). Mỗi document trong collection `orders` chứa:

```javascript
{
  _id: "ORD-1001",
  tenantId: "SHOP-A",
  customer: {
    id: "CUS-10",
    displayName: "Minh",
    email: "minh@example.test"
  },
  status: "PAID",
  createdAt: ISODate("2026-11-20T09:15:00Z"),
  totalAmount: NumberDecimal("530000.00"),
  currency: "VND",
  delivery: {
    city: "Hồ Chí Minh",
    method: "EXPRESS"
  },
  items: [
    {
      lineId: "L-1",
      sku: "BOOK-02",
      quantity: 3,
      unitPrice: NumberDecimal("150000.00")
    },
    {
      lineId: "L-2",
      sku: "PEN-01",
      quantity: 2,
      unitPrice: NumberDecimal("40000.00")
    }
  ],
  internalNotes: ["Đã xác minh địa chỉ"],
  version: 7
}
```

Document minh họa có một phần trường nhạy cảm hoặc không cần thiết cho trang danh sách: email, ghi chú nội bộ và toàn bộ dòng hàng. Nếu client chỉ hiển thị `orderId, createdAt, status, totalAmount`, trả toàn bộ document không những tốn mạng mà còn tăng nguy cơ lộ dữ liệu.

Ví dụ ba use case độc lập:

| Use case | Đơn vị dữ liệu cần trả | Khả năng truy vấn đề xuất |
| --- | --- | --- |
| Danh sách 20 đơn mới nhất của một tenant | Một **order card**/đơn, có ID và trường hiển thị | Filter + sort + projection + giới hạn và cursor |
| Dashboard số đơn và doanh thu theo trạng thái | Một **dòng tổng hợp** cho mỗi trạng thái | Aggregation `$match` + `$group` + `$project` |
| Danh sách đơn có ít nhất một dòng SKU chỉ định | Một đơn hoặc từng **order line**, tùy UI | `$elemMatch` để lọc document; `$filter`/`unwind` nếu cần biến đổi mảng |
| Trang quản trị cần nhảy tới trang số và tổng trang | Danh sách đơn + count | `Page<T>` nếu tổng thật sự cần |
| Infinite scroll theo ngày tạo | Trang tiếp theo, không cần count | `Slice<T>` hoặc `Window<T>` keyset |

Trước khi viết code, xác định **nguồn xác thực tenant**: `tenantId` từ security principal được kiểm tra ở server, không lấy tin tưởng từ một khóa do người dùng có thể sửa trong cursor.

### 2.1. Mapping domain cho Spring Data MongoDB

Ví dụ Java 17+ dùng Spring Data MongoDB:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;
    private Instant createdAt;
    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal totalAmount;
    private String currency;
    private Customer customer;
    private Delivery delivery;
    private List<OrderLine> items;
    private List<String> internalNotes;
    private long version;

    // Constructors, getters/setters hoặc mapping configuration
    // phải phù hợp với chiến lược materialization của dự án.
}

public record Customer(
    String id, String displayName, String email
) {}

public record Delivery(
    String city, String method
) {}

public record OrderLine(
    String lineId,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}
```

Đây là mô hình minh họa, chưa phải ứng dụng hoàn chỉnh. Khi sử dụng `BigDecimal`, cần kiểm tra cách cấu hình/annotation để ánh xạ BSON Decimal128 như dữ liệu mẫu; nếu bỏ qua, kiểu BSON được ghi có thể khác kỳ vọng. Với `Instant`, hãy thống nhất vùng giờ và độ phân giải khi tạo sort key/cursor. Không mặc định mọi ngày tháng hoặc số thập phân đã lưu đều có kiểu đúng khi dữ liệu đến từ nhiều nguồn.

Nếu mô hình có field name khác tên Java (ví dụ `@Field("created_at")`), Spring Data mapping sẽ cần xử lý alias. Những pipeline tự viết bằng raw BSON phải đặc biệt chú ý **tên Java property khác tên field trong MongoDB**.

## 3. Ba tầng kết quả: document, view và aggregate

Nên giữ ba khái niệm tách biệt:

1. **Document model** (`OrderDocument`): ánh xạ cấu trúc đang lưu; phục vụ những use case cần đọc/ghi aggregate với ranh giới rõ.
2. **Read projection** (`OrderCard`, `OrderHeaderView`): mang các field cần thiết của một màn hình; có thể không chứa toàn bộ document.
3. **Aggregation result** (`RevenueByStatus`): đại diện cho kết quả tính toán từ nhiều document, không nhất thiết là một document gốc để save ngược lại.

Ví dụ:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderCard(
    String id,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}

public record RevenueByStatus(
    String status,
    long orderCount,
    BigDecimal revenue
) {}
```

Một lỗi dễ mắc là dùng `OrderDocument` để đọc projection thiếu trường, rồi gọi `save` với object không đủ dữ liệu. Việc lưu lại một entity chỉ có một phần field **có thể ghi đè hoặc làm mất dữ liệu không được tải**, tùy thao tác và mapping. Projection nên được coi là mô hình **read-only**; khi sửa ghi chú/trạng thái dùng lệnh update có điều kiện trên những field cần thay đổi, không dùng full replacement trên một partial entity.

### 3.1. Chọn thành phần Spring Data

| Nhu cầu | Công cụ thích hợp | Lưu ý |
| --- | --- | --- |
| Query cố định, lọc theo tên property | Repository query methods (`findBy...`) | Dễ đọc, nhưng method name dài khi filter phức tạp |
| Chỉ trả một tập property | Closed interface hoặc DTO projection | Cần hiểu khả năng tối ưu field selection |
| View có logic tính trên getter | Open projection với `@Value`/SpEL | Tính toán ở ứng dụng, không đồng nghĩa aggregation chạy tại MongoDB |
| Projection thay đổi theo caller | Dynamic projection `Class<T>` | Kiểm soát type được phép, tránh API trả tùy ý dữ liệu nhạy cảm |
| Filter/projection/sort linh hoạt | `MongoTemplate` + `Query`/`Criteria` | Dùng cho query phức tạp và adapter được kiểm soát |
| Nhóm, tính tổng, biến đổi mảng | `Aggregation` + `MongoTemplate` hoặc `@Aggregation` | Kiểm tra thứ tự stage và shape đầu ra |
| Cần tổng trang | `Page<T>` | Có thể cần thêm count query |
| Chỉ cần “còn trang sau?” | `Slice<T>` | Không cần tổng; vẫn là offset khi dùng `Pageable` |
| Duyệt trang sâu trên sort ổn định | `Window<T>` + `KeysetScrollPosition` hoặc keyset adapter | Sort keys không được null và phải có trong projection |

Không phải mọi tổ hợp đều hỗ trợ giống nhau: **repository method với `@Aggregation` không hỗ trợ trực tiếp return type `Page<T>`**, dù `Pageable` có thể được dùng với `Slice`. Khi thực sự cần page kèm tổng cho pipeline, phải thiết kế count riêng hoặc một pipeline có cấu trúc phù hợp.

## 4. Interface-based projection: chọn view có trường rõ ràng

Spring Data cho phép khai báo interface projection. Một **closed projection** chỉ tham chiếu property có trong domain type, giúp framework có thể tối ưu các trường cần đọc theo khả năng của query.

```java
import java.math.BigDecimal;
import java.time.Instant;

public interface OrderHeaderView {
    String getId();
    String getStatus();
    Instant getCreatedAt();
    BigDecimal getTotalAmount();
}
```

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
    extends MongoRepository<OrderDocument, String> {

    Page<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );
}
```

Phương thức trên mang ý định: tìm document theo tenant và trạng thái, trả view giới hạn các field, có thông tin tổng trang theo `Page`. Tầng service vẫn phải:

- Xác định tenant từ identity context.
- Giới hạn `pageSize` và sort được phép.
- Kiểm tra `Page` có phù hợp với SLA/chi phí count không.
- Không cho controller tùy ý dùng tên field nhạy cảm để sort/filter.
- Định nghĩa các hành vi null/field thiếu khi ánh xạ projection.

Framework có thể tối ưu field selection cho closed projections, nhưng mức tối ưu thực tế phụ thuộc cách khai báo và các property lồng nhau; **không mặc định truy vấn chắc chắn chỉ đọc đúng từng byte trong Java getter**.

### 4.1. Projection lồng nhau

Nếu muốn xem thành phố giao hàng:

```java
public interface DeliveryView {
    String getCity();
}

public interface OrderWithCityView {
    String getId();
    String getStatus();
    DeliveryView getDelivery();
}
```

Spring Data có thể tạo projection lồng nhau khi đọc một `OrderDocument`. Nhưng một nested projection có thể đòi đọc cả property con/embedded document theo mức hỗ trợ cụ thể; việc dùng nested projection **không tự hứa** truy vấn index-only hoặc tối ưu mọi trường con. Đo field projection thực tế và plan.

Đặc biệt với `items` là mảng embedded documents, một getter projection trả `List<OrderLineView>` không có nghĩa MongoDB tự lọc các **phần tử mảng** theo điều kiện query. Muốn chỉ lấy những item thỏa SKU/quantity, cần projection mảng thích hợp hoặc aggregation `$filter`.

### 4.2. Open projection dùng SpEL

```java
import org.springframework.beans.factory.annotation.Value;

public interface OrderLabelView {
    String getId();
    String getStatus();

    @Value("#{target.id + ' - ' + target.status}")
    String getLabel();
}
```

Open projection dùng biểu thức có thể truy cập nhiều property hơn những getter khai báo. Framework thường **không thể suy ra một tập field tối thiểu** như closed projection. Ngoài ra, `getLabel()` được tính phía Java từ target, **không có nghĩa database đã thực hiện `$concat` trên server**.

Hãy dùng open projection cho logic hiển thị rất nhẹ và phù hợp; với lượng dữ liệu lớn hoặc tính toán tổng hợp, ưu tiên DTO/projection đơn giản và aggregation ở database. Không dùng biểu thức SpEL tùy ý do người dùng gửi để xây query.

### 4.3. Projection không phải cơ chế phân quyền

Một `OrderHeaderView` có ít field hơn entity giúp giảm dữ liệu vô tình đưa ra ngoài, nhưng **không thay thế** kiểm tra tenant/authorization. Nếu developer lỡ trả entity ở một endpoint khác hoặc phép query không gắn tenant, hệ thống vẫn có thể lộ dữ liệu. Phân quyền phải được áp dụng khi chọn document và tại tầng ứng dụng/API.

## 5. DTO projection bằng record và dynamic projection

Nếu kết quả được dùng nhiều tầng, một Java `record` bất biến có thể thuận tiện hơn interface proxy:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListRow(
    String id,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}
```

Spring Data hỗ trợ class-based projection/DTO và dùng constructor để ánh xạ các property. Record phù hợp cho DTO vì có primary constructor rõ ràng và value semantics. Nhưng nếu tên tham số/field không khớp, kết quả có thể null hoặc không materialize được; cần integration test với mapping thực.

### 5.1. Dynamic projection

```java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProjectingOrderRepository
    extends MongoRepository<OrderDocument, String> {

    <T> List<T> findByTenantIdAndStatus(
        String tenantId, String status, Class<T> type
    );
}
```

Ứng dụng có thể gọi:

```java
List<OrderHeaderView> cards =
    repository.findByTenantIdAndStatus(
        tenantId, "PAID", OrderHeaderView.class);

List<OrderListRow> rows =
    repository.findByTenantIdAndStatus(
        tenantId, "PAID", OrderListRow.class);
```

Một dynamic projection giúp tái sử dụng filter nhưng **không nên để client quyết định trực tiếp `Class<T>` hoặc tên class**. Chọn một tập type an toàn từ server code. Nếu API cần các field nhạy cảm và công khai khác nhau, có thể tách hẳn repository method theo quyền để giảm rủi ro.

### 5.2. DTO projection và thay đổi schema

MongoDB document có thể không đồng nhất hoàn toàn, nhất là sau nhiều phiên bản phần mềm. Một record có primitive `long` có thể không biểu diễn được `null` hoặc trường thiếu một cách an toàn, trong khi boxed `Long` hoặc một model giải mã có trạng thái sẽ phù hợp hơn khi field tùy chọn.

Nếu DTO cần một property lồng nhau mà field đó bị thiếu, test phải xác định:
- Có được dùng giá trị mặc định không?
- Có cần phân biệt “missing” với “null” không?
- Có cần từ chối document sai kiểu?
- API phải đánh dấu dữ liệu thiếu thay vì suy đoán không?

Một DTO ngắn không tự đảm bảo dữ liệu đầu ra hợp lệ.

## 6. `@Query(fields=...)` và phân biệt filter với projection

Repository có thể khai báo query MongoDB tường minh:

```java
import java.util.List;
import org.springframework.data.mongodb.repository.Query;

public interface OrderSearchRepository
    extends org.springframework.data.repository.Repository<
        OrderDocument, String> {

    @Query(
        value = "{ 'tenantId': ?0, 'status': ?1 }",
        fields = "{ '_id': 1, 'status': 1, " +
                 "'createdAt': 1, 'totalAmount': 1 }"
    )
    List<OrderHeaderView> readHeaders(
        String tenantId, String status
    );
}
```

Trong annotation:

- `value` quyết định **document nào được lọc**.
- `fields` quyết định **field nào được trả**.
- Return projection interface/DTO quyết định **cách Java ánh xạ kết quả**.

Không dùng `fields` để đặt điều kiện nghiệp vụ, ví dụ “chỉ trả item có quantity ≥ 3” nếu filter vẫn chọn document theo tiêu chí khác. Với embedded array, projection của các field bên trong mảng có thể giữ **nhiều phần tử không match**. Nếu cần filter một array, phải chọn aggregation hoặc toán tử projection mảng phù hợp.

### 6.1. Cạm bẫy dot notation trên array

Xét:

```json
{
  "items": [
    { "sku": "BOOK-02", "quantity": 1 },
    { "sku": "PEN-01", "quantity": 5 }
  ]
}
```

Truy vấn:

```javascript
{
  "items.sku": "BOOK-02",
  "items.quantity": { "$gte": 3 }
}
```

có thể match vì **SKU và quantity nằm ở hai phần tử khác nhau**. Nếu bài toán là “một dòng BOOK-02 có ít nhất 3 sản phẩm”, cần:

```javascript
{
  "items": {
    "$elemMatch": {
      "sku": "BOOK-02",
      "quantity": { "$gte": 3 }
    }
  }
}
```

Spring Data `Criteria` tương đương:

```java
import org.springframework.data.mongodb.core.query.Criteria;

Criteria sameLine = Criteria.where("items").elemMatch(
    Criteria.where("sku").is("BOOK-02")
        .and("quantity").gte(3)
);
```

Khi filter document bằng `elemMatch`, **document trả về vẫn có thể chứa toàn bộ mảng items**. Để lấy **tất cả phần tử mảng** thỏa điều kiện, sử dụng `$filter` trong aggregation. Để trả một phần tử đầu tiên match, có thể nghiên cứu toán tử `$elemMatch` ở vị trí projection; hai trách nhiệm không nên trộn lẫn.

## 7. Chọn `MongoTemplate` cho truy vấn linh hoạt nhưng kiểm soát được

Khi số điều kiện thay đổi theo màn hình (trạng thái, khoảng ngày, tổng tiền, thành phố, SKU) và cần lập chỉ mục/quan sát query, một adapter dùng `MongoTemplate` có thể rõ ràng hơn hàng chục phương thức repository tên dài.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;

final class OrderCardReader {

    private final MongoTemplate mongoTemplate;

    OrderCardReader(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    List<OrderListRow> latest(
        String authenticatedTenantId,
        Instant startInclusive,
        int requestedLimit
    ) {
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Criteria predicate = Criteria.where("tenantId")
            .is(authenticatedTenantId)
            .and("createdAt")
            .gte(startInclusive);

        Query query = new Query(predicate)
            .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("_id")))
            .limit(requestedLimit);

        query.fields().include(
            "_id", "createdAt", "status", "totalAmount"
        );

        List<Document> docs = mongoTemplate.find(
            query, Document.class, "orders"
        );

        List<OrderListRow> output = new ArrayList<>();
        for (Document d : docs) {
            // Mapping minh họa: phải kiểm thử kiểu BSON thực tế.
            output.add(new OrderListRow(
                d.getString("_id"),
                d.getDate("createdAt").toInstant(),
                d.getString("status"),
                d.get("totalAmount",
                    org.bson.types.Decimal128.class)
                    .bigDecimalValue()
            ));
        }
        return List.copyOf(output);
    }
}
```

Ví dụ dùng `Document` để minh họa field projection và chuyển `Decimal128` theo dữ liệu mẫu. Nó cố ý **không** giả định dùng `OrderDocument` đã thiếu field như một entity đầy đủ. Khi BSON lưu `totalAmount` dạng string/number hoặc `createdAt` là null/sai kiểu, cách map cần xử lý đúng schema, không để một `NullPointerException` trở thành kết quả rỗng.

Với `MongoTemplate` dùng typed mapping, tên Java property và tên field lưu trữ có thể được ánh xạ theo entity metadata. Khi dùng `Document.class` và chuỗi field, tên field thường bám tên vật lý; nếu schema dùng `@Field("created_at")`, cần kiểm tra mapping thực tế và test. Đừng dùng raw query string do client nhập làm filter.

### 7.1. DTO read model không phải entity ghi

Đối với query projection, không nên gọi:

```java
OrderDocument partial = ...; // chỉ có id, status, createdAt
repository.save(partial);     // Có thể thay thế data chưa đọc!
```

Thay vào đó, khi cần đổi trạng thái, dùng thao tác có điều kiện:

```java
import org.springframework.data.mongodb.core.query.Update;
import static org.springframework.data.mongodb.core.query.Criteria.where;

var query = Query.query(
    where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("version").is(expectedVersion)
);

var update = new Update()
    .set("status", newStatus)
    .inc("version", 1);

var result = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);
```

Kiểm tra `matchedCount` và xử lý cạnh tranh. Nếu timeout sau lệnh ghi, **không** suy là “không có thay đổi”; kết quả có thể chưa xác định và cần idempotency/đối soát theo use case.

## 8. Aggregation pipeline: thay đổi đơn vị và hình dạng dữ liệu

MongoDB Aggregation Framework xử lý các stage nối tiếp. Spring Data cung cấp `Aggregation` và `AggregationResults` để diễn đạt pipeline qua `MongoTemplate`.

Ví dụ dashboard cần, với từng `status` trong một tenant, tổng số đơn và tổng tiền:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 },
      revenue: { $sum: "$totalAmount" }
    }
  },
  {
    $project: {
      _id: 0,
      status: "$_id",
      orderCount: 1,
      revenue: 1
    }
  },
  { $sort: { status: 1 } }
]);
```

Ở đây **một dòng kết quả không còn tương ứng với một document Order ban đầu**, mà là một nhóm đơn. Một số khác biệt với `find`:

- `$match` giảm tập document đầu vào.
- `$group` nhóm theo khóa và tính toán trên nhiều document.
- `$project` tạo schema đầu ra mới.
- `$sort` sắp xếp **các dòng tổng hợp** (nếu đứng sau `$group`).
- Một pipeline có `$unwind` còn có thể tăng số document trung gian, vì một document mảng tạo ra nhiều dòng pipeline.

Chọn đúng thứ tự stage ảnh hưởng cả **ngữ nghĩa** và **chi phí**. Ví dụ muốn tổng tiền cho **mọi đơn trong tenant**, hãy tính tổng trước; nếu đặt `$limit: 20` ở đầu pipeline rồi mới `$group`, bạn chỉ thống kê 20 đơn được lấy vào, không phải toàn bộ tenant.

### 8.1. Dùng builder của `Aggregation` với MongoTemplate

```java
import java.util.List;

import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.springframework.data.mongodb.core.query.Criteria;

import static org.springframework.data.mongodb.core.aggregation.Aggregation.*;

final class RevenueStatisticsReader {
    private final MongoTemplate mongoTemplate;

    RevenueStatisticsReader(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    List<RevenueByStatus> totalsByStatus(String tenantId) {
        Aggregation pipeline = newAggregation(
            match(Criteria.where("tenantId").is(tenantId)),
            group("status")
                .count().as("orderCount")
                .sum("totalAmount").as("revenue"),
            project("orderCount", "revenue")
                .and("_id").as("status"),
            sort(org.springframework.data.domain.Sort.Direction.ASC,
                "status")
        );

        AggregationResults<RevenueByStatus> results =
            mongoTemplate.aggregate(
                pipeline, "orders", RevenueByStatus.class
            );

        return List.copyOf(results.getMappedResults());
    }
}
```

Kết quả được map vào `RevenueByStatus` từ các trường được pipeline tạo ra. Cần kiểm thử alias `status`, kiểu `Decimal128` được map sang `BigDecimal` và hành vi khi giá trị thiếu/null. Nếu pipeline dùng typed aggregation với entity có `@Field` alias, phải kiểm tra ánh xạ và phạm vi nghiêm ngặt của field validation theo phiên bản Spring Data.

### 8.2. Dữ liệu tiền và số lượng

Không dùng `double` cho tiền nếu ứng dụng cần tính toán chính xác theo đơn vị tiền tệ. Dùng một quy ước lưu `Decimal128`/`BigDecimal` nhất quán và xác định cách làm tròn, thuế, hoàn tiền. Trong aggregation, `$sum` trên trường số và dữ liệu sai kiểu có thể không cho kết quả nghiệp vụ mong muốn; validation ở biên ghi quan trọng hơn việc “sửa” bằng phép convert ngầm trong báo cáo.

Nếu một tenant có nhiều loại tiền tệ, **group theo `status` duy nhất để tính tổng doanh thu là sai nghiệp vụ**. Khi đó, cần group theo cả `status` và `currency`, hoặc chuyển đổi theo tỷ giá và thời điểm được quy định rõ.

## 9. `$unwind`, `$filter` và vì sao số dòng tổng hợp dễ bị nhân lên

Giả sử cần tổng `quantity` theo SKU của những đơn đã thanh toán trong một tenant:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A", status: "PAID" } },
  { $unwind: "$items" },
  {
    $group: {
      _id: "$items.sku",
      soldQuantity: { $sum: "$items.quantity" }
    }
  },
  {
    $project: {
      _id: 0,
      sku: "$_id",
      soldQuantity: 1
    }
  },
  { $sort: { soldQuantity: -1, sku: 1 } }
]);
```

Sau `$unwind`, **mỗi dòng hàng** trở thành một document trung gian. Nếu `Order` có 5 dòng, nó có thể đóng góp 5 lần vào các nhóm SKU. Đây là điều đúng khi tính số lượng bán theo SKU, nhưng sẽ sai nếu bạn muốn đếm số **đơn hàng** mà lại dùng `$sum: 1` sau `$unwind` mà không loại trùng ID đơn.

### 9.1. Spring Data builder cho mảng

```java
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.domain.Sort;

import static org.springframework.data.mongodb.core.aggregation.Aggregation.*;

Aggregation soldPerSku = newAggregation(
    match(Criteria.where("tenantId").is(tenantId)
        .and("status").is("PAID")),
    unwind("items"),
    group("items.sku")
        .sum("items.quantity").as("soldQuantity"),
    project("soldQuantity")
        .and("_id").as("sku"),
    sort(Sort.Direction.DESC, "soldQuantity")
);
```

Khi kết quả cần giữ SKU để phân xử thứ tự ổn định, có thể thêm sort theo SKU ở cuối để tránh hai nhóm có cùng `soldQuantity` bị tráo vị trí giữa các request. Việc bổ sung sort phụ cần kiểm tra operator builder theo kiểu `Sort` hoặc dùng một `sort(Sort.by(...))` thích hợp.

### 9.2. Chỉ trả phần tử trong mảng thỏa điều kiện

Nếu cần trả mỗi đơn với `matchingItems` chỉ gồm các dòng `sku = "BOOK-02"` và `quantity ≥ 3`, có thể dùng aggregation `$filter`:

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "SHOP-A",
      items: {
        $elemMatch: {
          sku: "BOOK-02",
          quantity: { $gte: 3 }
        }
      }
    }
  },
  {
    $project: {
      _id: 1,
      status: 1,
      matchingItems: {
        $filter: {
          input: "$items",
          as: "line",
          cond: {
            $and: [
              { $eq: ["$$line.sku", "BOOK-02"] },
              { $gte: ["$$line.quantity", 3] }
            ]
          }
        }
      }
    }
  }
]);
```

`$elemMatch` trong **filter** chọn document có ít nhất một phần tử đạt điều kiện; `$filter` trong **aggregation projection** giữ **tất cả phần tử phù hợp** cho response. Nếu thay bằng projection `$elemMatch` ở `find`, chỉ phần tử đầu tiên phù hợp có thể được trả về. Những khác biệt này liên quan trực tiếp tới hợp đồng API.

### 9.3. Trường mảng thiếu/null và bẫy tính tổng

Với dữ liệu không đồng nhất:

- `$unwind` có quy tắc riêng cho mảng rỗng, thiếu/null và tùy chọn `preserveNullAndEmptyArrays`.
- `$filter` yêu cầu input là mảng, hoặc xử lý null theo ngữ nghĩa expression; input không phải mảng hợp lệ có thể gây lỗi.
- Nếu `quantity` được lưu sai kiểu (ví dụ `"3"` thay vì số), một phép `$sum` có thể bỏ qua hoặc xử lý khác kỳ vọng; không tự coi báo cáo đúng.
- Khi hiển thị số đơn có SKU, cần đếm **order ID duy nhất** sau unwind nếu một đơn có nhiều dòng cùng SKU.

Nên đặt phép thử phản ví dụ: một đơn có hai dòng `BOOK-02 ×2` nhưng không có dòng nào `BOOK-02 ×3`. Yêu cầu “một dòng tối thiểu 3” phải loại đơn; yêu cầu “tổng SKU tối thiểu 3” có thể chọn nó. Đây là hai nghiệp vụ khác nhau.

## 10. `@Aggregation` trong repository và giới hạn của return type

Với pipeline đơn giản, cố định và dễ đọc, khai báo `@Aggregation` trên repository có thể tiết kiệm code adapter.

```java
import java.util.List;
import org.springframework.data.mongodb.repository.Aggregation;
import org.springframework.data.repository.Repository;

public interface OrderAggregationRepository
    extends Repository<OrderDocument, String> {

    @Aggregation(pipeline = {
        "{ '$match': { 'tenantId': ?0 } }",
        "{ '$group': { '_id': '$status', " +
            "'orderCount': { '$sum': 1 } } }",
        "{ '$project': { '_id': 0, " +
            "'status': '$_id', 'orderCount': 1 } }"
    })
    List<OrderCountByStatusView> countByStatus(String tenantId);
}

public interface OrderCountByStatusView {
    String getStatus();
    long getOrderCount();
}
```

Đoạn annotation dùng tham số bind `?0` cho `tenantId`; không ghép chuỗi trực tiếp từ HTTP request. Nếu pipeline cần stage động, nhiều nhánh tùy filter, tổng hợp phức tạp, index hint hoặc options đặc thù, `MongoTemplate` thường rõ ràng và dễ test hơn.

**Giới hạn quan trọng:** tài liệu Spring Data MongoDB nêu phương thức repository gắn `@Aggregation` **không hỗ trợ return type `Page<T>` trực tiếp**. Có thể truyền `Pageable` để thêm `skip/limit/sort` theo khả năng được hỗ trợ và dùng `Slice<T>`. Nếu cần `totalElements` đúng với pipeline, phải xây query đếm tương ứng một cách chủ đích, không mặc định framework tự biết cách đếm các nhóm sau `$group`.

### 10.1. Sort sau aggregation phải dựa trên schema kết quả

Một pipeline:

```text
match → group(status) → project(status, orderCount) → sort
```

đã thay đổi field ở các stage trước. Khi dùng `Sort` được framework thêm **sau pipeline**, sort phải tham chiếu field của **output**, không mặc định là tên property của input `OrderDocument`.

Nếu pipeline có `status` từ `_id` nhóm, hoặc có alias như `orderCount`, cần test bản pipeline BSON thực sự được gửi tới MongoDB. Spring Data mapping có thể xử lý property name và alias khác nhau theo context và return type. Không dựa vào tên method Java để suy rằng mọi field ở mọi stage vẫn tồn tại.

### 10.2. Chọn `@Aggregation` hay `MongoTemplate`

| Tiêu chí | `@Aggregation` | `MongoTemplate.aggregate(...)` |
| --- | --- | --- |
| Pipeline cố định, ít stage | Gọn, dễ đọc ngay ở repository | Có thể dài hơn |
| Filter được cấu hình động | Khó quản lý nếu nhiều nhánh | Xây `Criteria`/stage có điều kiện |
| Tái sử dụng stage, options | Hạn chế hơn | Linh hoạt với `AggregationOptions` |
| Kiểm thử pipeline tạo ra | Cần integration test annotation/bind | Có thể xây pipeline có kiểm soát và test |
| Pagination có count đúng sau group | Không tự có Page return | Có thể xây count/Facet theo semantics |
| Đội muốn domain port ít phụ thuộc framework | Repository Spring trực tiếp | Đóng gói logic trong adapter |

Không nên chọn `@Aggregation` chỉ vì ít dòng code nếu nó làm mờ chi phí hoặc che việc `Pageable` đang phân trang **kết quả nhóm**, không phải document gốc.


## 11. `Page`, `Slice` hay `List`: đừng trả tổng khi màn hình không cần

Spring Data cung cấp nhiều kiểu kết quả cho một truy vấn có `Pageable`. Cùng bộ lọc tenant/trạng thái nhưng mỗi kiểu hứa một lượng metadata khác nhau.

| Kiểu trả | Có danh sách phần tử? | Có biết còn trang sau? | Có tổng số phần tử/trang? | Chi phí cần cân nhắc |
| --- | --- | --- | --- | --- |
| `List<T>` cùng `Pageable` | Có | Không tự bảo đảm metadata | Không | Chỉ đọc một phần kết quả, caller tự biết ngữ cảnh |
| `Slice<T>` | Có | Có, qua `hasNext()` | Không | Thường lấy thêm một phần tử để biết còn dữ liệu |
| `Page<T>` | Có | Có | Có `totalElements`, `totalPages` | Có thể cần thêm count query |
| `Window<T>` | Có | Có, theo cửa sổ/scroll position | Không | Offset hoặc keyset; phụ thuộc sort, index và khả năng tiếp tục |
| `Stream<T>` | Duyệt dần kết quả | Theo cursor của lần query | Không | Quản lý resource/cursor; không phải API pagination thay thế |

Vì `Page<T>` phải cung cấp tổng số phần tử, framework có thể cần thêm truy vấn đếm. Một số tình huống có thể tối ưu hoặc suy ra count mà không truy vấn riêng, nhưng **không nên giả định count hoàn toàn miễn phí**. Với bộ lọc phức tạp hoặc dữ liệu lớn, `countDocuments()` cùng điều kiện có thể là phần tốn kém nhất của endpoint.

### 11.1. Ví dụ repository trả `Page`

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderPageRepository
    extends MongoRepository<OrderDocument, String> {

    Page<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId, String status, Pageable pageable
    );
}
```

Service gọi:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

int pageIndex = 0; // Spring Data đánh số trang từ 0.
int pageSize = 20;

var sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

var page = repo.findByTenantIdAndStatus(
    tenantId, "PAID", PageRequest.of(pageIndex, pageSize, sort)
);

System.out.println(page.getTotalElements());
System.out.println(page.getTotalPages());
System.out.println(page.hasNext());
```

Trong `OrderDocument`, property Java `id` được ánh xạ tới `_id` trong MongoDB. Khi truy vấn qua một `Document.class` tự do không dùng mapping entity, hãy kiểm tra dùng tên field vật lý `_id` thay vì tên property `id`. Sort không khớp field có thể tạo thứ tự sai hoặc query plan không mong muốn.

`PageRequest.of(0, 20, ...)` là **trang đầu**, không phải trang số một nếu backend dùng index bắt đầu từ zero. Với API nhận page number từ người dùng bắt đầu từ 1, phải chuyển đổi và validate ở ranh giới API.

### 11.2. Ví dụ repository trả `Slice`

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderSliceRepository
    extends MongoRepository<OrderDocument, String> {

    Slice<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId, String status, Pageable pageable
    );
}
```

Đây là interface ví dụ **thay thế** cho `OrderPageRepository`, không cần định nghĩa hai phương thức cùng tên/cùng tham số nhưng khác kiểu trả trong một interface.

```java
Slice<OrderHeaderView> slice =
    sliceRepo.findByTenantIdAndStatus(
        tenantId,
        "PAID",
        PageRequest.of(
            0, 20,
            Sort.by(Sort.Order.desc("createdAt"),
                    Sort.Order.desc("id"))
        )
    );

List<OrderHeaderView> items = slice.getContent();
boolean canContinue = slice.hasNext();
```

`Slice` tránh yêu cầu phải biết tổng số trang; nó thích hợp với “Xem thêm” khi trang đầu/trang hai không quá sâu. Tuy nhiên, **Slice + Pageable vẫn thường là phân trang theo offset**. Nó giảm chi phí đếm, không giải quyết chi phí `skip` rất lớn khi người dùng cuộn qua hàng chục nghìn kết quả.

### 11.3. Khi nào phải trả `Page`?

Dùng `Page` khi **sản phẩm cần thật sự** hiển thị `“Trang 7/103”`, tổng số mục hoặc cho nhảy đến trang theo số. Cần chấp nhận hoặc quản lý:

- Count query theo đúng bộ lọc tenant/permission.
- Dữ liệu có thể đổi giữa query lấy items và query đếm total.
- Sort xác định với khóa phá hòa khi nhiều document có cùng timestamp.
- Giới hạn `pageIndex`, `size` và tổng offset; tránh người dùng gửi số page cực lớn gây tải.
- Kết quả count có thể đắt với filter bao gồm mảng hoặc pipeline aggregation.

Nếu UX không cần tổng số trang, `Slice` hoặc `Window` có thể đơn giản và hiệu quả hơn.

## 12. Offset pagination: đúng về API nhưng có thể đắt trên tập lớn

Với `PageRequest.of(500, 20)`, offset logic là `500 × 20 = 10.000` document trước khi lấy 20 kết quả tiếp theo. Trong MongoDB, `skip` sâu có thể khiến server phải đi qua nhiều index entries hoặc document, dù trang trả về nhỏ.

Ví dụ MongoDB Shell:

```javascript
db.orders.find(
  { tenantId: "SHOP-A", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.skip(10000)
.limit(20);
```

Chỉ mục:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

có thể giúp filter và sort theo trường đã khai báo; nhưng index không tự biến việc bỏ qua 10.000 mục thành miễn phí. Khi dữ liệu nhiều, hãy đo `totalKeysExamined`, `totalDocsExamined`, `nReturned` và latency bằng `explain("executionStats")`.

### 12.1. Thứ tự phải xác định

Nếu chỉ sort theo `createdAt` và hàng trăm đơn có timestamp giống nhau, hai request có thể trả các document có cùng timestamp theo thứ tự khác. Khi phân trang, điều đó gây lặp/bỏ sót không mong muốn.

Một sort đáng khảo sát:

```text
createdAt DESC, id DESC
```

`id` là khóa duy nhất, không đổi. Trong MongoDB field vật lý là `_id` khi sử dụng `@Id` mặc định. Với sort mixed direction, quan hệ so sánh ranh giới cần điều chỉnh tương ứng; không dùng công thức của hai field giảm dần cho một field tăng dần.

### 12.2. Offset không tự cung cấp snapshot

Giả sử trang đầu trả:

```text
A, B, C
```

Sau đó có document `X` mới, đứng trước `A`. Trang sau dùng offset=3 có thể trả:

```text
C, D, E
```

`C` bị lặp. Nếu một document trước ranh giới bị xóa, có thể bỏ sót phần tử chưa đọc. Spring Data `Pageable` không tự khóa toàn bộ kết quả qua nhiều HTTP request; chọn read concern hoặc transaction snapshot phải được đánh giá riêng nếu nghiệp vụ cần cùng một ảnh chụp dữ liệu.

## 13. Scrolling bằng `Window` và keyset khi cần đi sâu

Spring Data hỗ trợ scrolling với `Window<T>` và `ScrollPosition`. Có hai kiểu:

- **Offset scrolling:** tiếp tục theo vị trí số lượng bản ghi, vẫn có hạn chế `skip`.
- **Keyset scrolling:** tiếp tục từ **khóa sort của phần tử cuối**, giúp query có thể dùng điều kiện range và index phù hợp để lấy phần tiếp.

Với MongoDB, keyset thường phù hợp cho màn hình infinite scroll theo `createdAt DESC`, đặc biệt khi danh sách lớn. Khác với `Page`, `Window` không tự cung cấp tổng số mục.

### 13.1. Thiết kế repository window

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface OrderScrollRepository
    extends Repository<OrderDocument, String> {

    Window<OrderHeaderView>
    findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId,
        String status,
        ScrollPosition position
    );
}
```

Ví dụ dùng:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

ScrollPosition position = ScrollPosition.keyset();

Window<OrderHeaderView> window =
    scrollRepo.findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
        tenantId, "PAID", position
    );

for (OrderHeaderView card : window) {
    System.out.println(card.getId());
}

if (!window.isEmpty() && !window.isLast()) {
    position = window.positionAt(window.size() - 1);

    Window<OrderHeaderView> next =
        scrollRepo.findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
            tenantId, "PAID", position
        );
}
```

`position` chỉ là state nội bộ tại tầng Java, không nên gửi nguyên đối tượng framework vào public API. Với API HTTP, chuyển nó thành **opaque token** có chữ ký hoặc dùng một kiểu token ứng dụng có schema rõ và được bảo vệ; ràng buộc tenant, filter, sort và expiration.

### 13.2. Điều kiện quan trọng của keyset

Keyset cần:

1. **Sort ổn định**: `createdAt` nên là giá trị bất biến sau khi tạo đơn; `id` duy nhất để phá hòa.
2. **Không có null ở key sort**: các property tham gia sort keyset phải được lưu có giá trị so sánh được; xử lý dữ liệu cũ có field thiếu/null trước.
3. **Projection chứa đủ sort keys**: `OrderHeaderView` cần có `createdAt` và `id`, ngay cả khi UI không hiển thị ID.
4. **Index phù hợp**: ví dụ `(tenantId, status, createdAt DESC, _id DESC)`, kiểm chứng query plan.
5. **Filter không đổi giữa các lần tiếp tục**: đổi status hoặc tenant thì phải khởi tạo lại.
6. **Đồng nhất kiểu BSON**: thời gian phải có độ phân giải và kiểu được mapping thống nhất.
7. **Hạn chế thay đổi sort field**: bản ghi đổi sort key có thể xuất hiện hai lần hoặc bị bỏ qua.

Spring Data keyset có thể tự thêm primary key vào sort để đạt thứ tự duy nhất, nhưng **không bỏ qua yêu cầu phải trả đủ các field sort/primary key trong projection**. Một projection chỉ lấy `status` mà bỏ `createdAt` hoặc ID có thể làm keyset reconstruction thất bại.

### 13.3. Hiểu `ScrollPosition` là ranh giới loại trừ

Scroll position được dùng theo ngữ nghĩa **exclusive**: trang sau bắt đầu **sau** phần tử đã ghi trong position. Ví dụ `ScrollPosition.offset()` biểu diễn **vị trí bắt đầu**, khác với `ScrollPosition.offset(0)` là vị trí của phần tử đầu và lần sau sẽ bỏ qua phần tử đó.

Sự khác biệt nhỏ này gây lỗi mất item đầu nếu dùng nhầm initial offset. Với keyset, bắt đầu bằng `ScrollPosition.keyset()` theo API đã tài liệu hóa thay vì tự chế một map rỗng không rõ kiểu.

Một vòng lặp sử dụng window phải dừng khi `isLast()` hoặc `isEmpty()` để tránh gọi tiếp vô hạn khi không có dữ liệu. Nếu cần duyệt rất dài trong batch, đánh giá `WindowIterator` có sẵn trong Spring Data và xử lý tải/giới hạn tài nguyên.

### 13.4. Keyset không thay thế snapshot

Nếu một order bị **xóa**, cursor lưu sort key cuối có thể tiếp tục mà không cần đọc lại order đã xóa. Nhưng nếu `createdAt` hoặc trường sort thay đổi, một document có thể đi qua ranh giới; hoặc nếu dữ liệu bị chèn **phía sau ranh giới**, một bản ghi mới có thể xuất hiện trong các cửa sổ tiếp theo.

Do đó không hứa “đúng một lần mọi bản ghi trong tập thay đổi liên tục” chỉ từ việc dùng `KeysetScrollPosition`. Với báo cáo kiểm toán và xuất toàn bộ dữ liệu, cần hợp đồng snapshot, high-water mark, hoặc quy trình checkpoint phù hợp.

## 14. `@Aggregation` + `Pageable`: phân trang trên output, không phải input

Một pipeline tổng hợp:

```text
match tenant → group status → project summary → sort → skip/limit
```

được dùng để lấy **các nhóm**. Nếu Spring Data thêm `$skip/$limit` vào cuối pipeline khi nhận `Pageable`, ta đang phân trang **những dòng sau group**, không phải đơn hàng gốc.

Ví dụ có 2 triệu đơn nhưng chỉ 4 trạng thái. Query group tạo 4 dòng; phân trang 20 dòng gần như không có ý nghĩa. Ngược lại, một báo cáo group theo SKU/warehouse/day có thể tạo hàng trăm nghìn dòng, nên phân trang kết quả tổng hợp cần được thiết kế rõ.

**Điểm cần nhớ:** repository `@Aggregation` không hỗ trợ trực tiếp `Page<T>`, nhưng có thể dùng `Pageable` với kiểu `Slice<T>` trong các trường hợp được hỗ trợ.

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.Aggregation;
import org.springframework.data.repository.Repository;

interface StatusSummaryRepository
    extends Repository<OrderDocument, String> {

    @Aggregation(pipeline = {
        "{ '$match': { 'tenantId': ?0 } }",
        "{ '$group': { '_id': '$status', " +
            "'orderCount': { '$sum': 1 } } }",
        "{ '$project': { '_id': 0, " +
            "'status': '$_id', 'orderCount': 1 } }"
    })
    Slice<OrderCountByStatusView> summarize(
        String tenantId,
        Pageable pageable
    );
}
```

Khi dùng `Pageable` với `@Aggregation`, cần xác minh thứ tự các stage do framework thêm và **sort field sau `project`**, vì pipeline có thể đã đổi tên field. Không đặt `sort` và `skip` tùy tiện trước `$group`: làm vậy có thể tính thống kê trên một tập input bị cắt, thay vì trên toàn bộ dữ liệu.

### 14.1. `Slice` của aggregation vẫn có thể đắt

Giả sử pipeline:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  { $group: { _id: "$customer.id", orders: { $sum: 1 } } },
  { $sort: { orders: -1, _id: 1 } },
  { $skip: 100000 },
  { $limit: 20 }
]);
```

Dù chỉ trả 20 dòng, MongoDB vẫn phải xử lý các document cần thiết để tính toán `group` và sort theo metric tổng hợp; `skip` sâu trên các nhóm cũng có chi phí. `Slice` chỉ tránh yêu cầu tổng count tại API, **không biến phép group trên toàn bộ tenant thành truy vấn rẻ**.

Khi dashboard có tải truy cập cao và dữ liệu lớn, cân nhắc **materialized read model** được cập nhật từ nguồn, có watermark/lag và cơ chế rebuild. Chỉ dùng projection bất đồng bộ nếu nghiệp vụ chấp nhận độ trễ; không gọi số liệu cũ là thời gian thực.

## 15. Cần tổng số nhóm: `count` phải có cùng ngữ nghĩa với pipeline

Một lỗi thường gặp là dùng `mongoTemplate.count(Query(...), OrderDocument.class)` để tạo `Page<RevenueByStatus>`. Count đó trả **số đơn hàng**, trong khi page chứa **số nhóm trạng thái**, hoàn toàn không cùng đơn vị.

Nếu phải trả totalGroups, có hai hướng:

1. **Hai query:** query thứ nhất tính trang kết quả nhóm, query thứ hai áp dụng cùng filter/group logic rồi đếm số **nhóm**; đơn vị và filter phải tương ứng.
2. **Một aggregation có `$facet`:** pipeline tạo các nhóm, sau đó tách nhánh lấy items và nhánh đếm tổng nhóm.

Ví dụ MongoDB Shell:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  {
    $group: {
      _id: "$customer.id",
      orderCount: { $sum: 1 }
    }
  },
  {
    $facet: {
      items: [
        { $sort: { orderCount: -1, _id: 1 } },
        { $skip: 20 },
        { $limit: 20 }
      ],
      metadata: [
        { $count: "totalGroups" }
      ]
    }
  }
]);
```

Ở đây `totalGroups` là số **customer groups** sau khi lọc tenant, không phải số đơn và cũng không phải tổng customer ở tất cả tenant. Pipeline `$facet` có thể hạn chế việc lệch ngữ nghĩa giữa trang và total; song nó vẫn phải xử lý các nhóm trước khi trả kết quả, có giới hạn memory/chi phí riêng và không phải cách mặc định cho mọi endpoint.

### 15.1. Không đếm nếu không cần

Nếu UI chỉ có nút “Xem thêm nhóm khách hàng”, hãy trả kết quả và continuation phù hợp thay vì chạy `$count` chỉ để biết tổng số trang. Với tập nhóm lớn và sort theo metric thay đổi thường xuyên, keyset theo `orderCount` cũng có nguy cơ đảo vị trí khi dữ liệu cập nhật; cần xác định chính sách snapshot hoặc tính toán theo chu kỳ.

### 15.2. Tổng và dữ liệu trang có thể không thuộc cùng thời điểm

Nếu đọc items và count trong hai query độc lập, các ghi mới có thể xảy ra giữa chúng. Vì thế có thể xuất hiện trang trả 20 items nhưng total trước/sau không khớp trực giác. `Page<T>` không tự chứng minh có cùng snapshot across queries.

Nếu hợp đồng đòi cả dữ liệu và tổng phản ánh một mốc duy nhất, phải đánh giá snapshot read/transaction hoặc materialized result theo khả năng và chi phí thực tế. Không lặng lẽ khẳng định `totalElements` là chính xác tại thời điểm cùng mọi page qua nhiều HTTP request.

## 16. Triển khai một Page bằng MongoTemplate khi thật sự cần count

Khi lọc động và cần tổng số đơn, có thể kiểm soát cả query nội dung và count trong một adapter:

```java
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.bson.types.Decimal128;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

final class ManualOrderPageReader {

    private final MongoTemplate template;

    ManualOrderPageReader(MongoTemplate template) {
        this.template = template;
    }

    Page<OrderListRow> findPage(
        String authenticatedTenantId,
        String status,
        Pageable pageable
    ) {
        Criteria criteria = Criteria.where("tenantId")
            .is(authenticatedTenantId)
            .and("status").is(status);

        Query contentQuery = new Query(criteria).with(pageable);
        contentQuery.fields().include(
            "_id", "createdAt", "status", "totalAmount"
        );

        List<Document> docs = template.find(
            contentQuery, Document.class, "orders"
        );

        List<OrderListRow> rows = new ArrayList<>();
        for (Document d : docs) {
            Decimal128 decimal = d.get(
                "totalAmount", Decimal128.class
            );

            rows.add(new OrderListRow(
                d.getString("_id"),
                d.getDate("createdAt").toInstant(),
                d.getString("status"),
                decimal.bigDecimalValue()
            ));
        }

        long total = template.count(
            new Query(criteria), "orders"
        );

        return new PageImpl<>(rows, pageable, total);
    }
}
```

Ví dụ này minh họa **hai query có cùng tiêu chí lọc**; cần validate `Pageable` ở service và bảo đảm sort thực tế có trường ID để phân xử. Query `Document.class` không có domain metadata tự động cho tên Java property: nếu sort từ API chứa `"id"`, phải ánh xạ sang field BSON `"_id"` hoặc dùng một mô hình mapping thống nhất.

Có thể dùng `PageableExecutionUtils.getPage(...)` để giảm count query trong một số trường hợp khi framework có đủ thông tin suy ra tổng. Nhưng phép tối ưu ấy không thay đổi ý nghĩa `Page` hoặc loại bỏ chi phí đếm ở mọi tình huống; cần test khi nhiều filter và phân trang biến đổi.

Không map dữ liệu sai kiểu thành giá trị mặc định để tránh exception: một trang “thành công” nhưng tổng tiền bị chuyển từ Decimal128 sang null/0 là lỗi tính đúng đắn. Hãy phân loại schema mismatch riêng.

## 17. Index và `explain`: projection nhỏ không đảm bảo query rẻ

Phần lớn đường đọc danh sách ở bài này có filter theo tenant và trạng thái, sort theo ngày tạo và ID:

```javascript
db.orders.find(
  { tenantId: "SHOP-A", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Ứng viên index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Query planner có thể dùng index để filter/sort; nhưng **projection nhỏ không bảo đảm covered query**. Nếu field `totalAmount` không có trong index hoặc kế hoạch cần đọc document để trả field khác, `FETCH` có thể vẫn xuất hiện. Thêm mọi field vào index để tránh FETCH làm index to và tăng chi phí ghi; hãy thử nghiệm trước khi chọn.

### 17.1. Multikey khi lọc `items`

Nếu phải lọc theo SKU của một dòng hàng:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1
});
```

Index có thể trở thành **multikey** vì path đi qua mảng. Một order có hàng trăm items có thể tạo nhiều index entries và làm tăng chi phí update.

Khi có hai điều kiện trên **cùng phần tử** (SKU và quantity), dùng `$elemMatch` thay vì hai filter dot notation độc lập. Về index, MongoDB có quy tắc riêng cho compound multikey: những field cùng mảng `items` có thể được xét khác với việc index đồng thời hai mảng độc lập (ví dụ `tags` và `items`), vốn có thể vi phạm giới hạn parallel arrays. Không tạo compound index theo suy đoán.

### 17.2. Kiểm tra kế hoạch thực thi bằng dữ liệu đại diện

```javascript
db.orders.find({
  tenantId: "SHOP-A",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Quan sát:

| Tín hiệu | Điều cần kết luận cẩn trọng |
| --- | --- |
| `IXSCAN` | Có quét index nào, trên bounds nào? |
| `COLLSCAN` | Có quét collection do index không phù hợp không? |
| `FETCH` | Truy vấn cần đọc document để kiểm tra/trả field nào? |
| `SORT` | Có sort trung gian thay vì thứ tự từ index không? |
| `totalKeysExamined` | Số index entries phải xem xét, tăng theo offset hay multikey? |
| `totalDocsExamined` | Số document cần truy cập, lớn so với `nReturned` không? |
| `nReturned` | Bao nhiêu kết quả, có đúng đơn vị sau group/unwind? |
| `executionTimeMillis` | Đo tại điều kiện test, không thay p95 toàn API |

Đối với aggregation, cũng cần xem stage `$match` có thể dùng index trước `$group`, `$sort` có thể đẩy xuống index hay không, mức dữ liệu trung gian sau `$unwind` và trường hợp `allowDiskUse` khi pipeline cần tài nguyên lớn. **Bật `allowDiskUse` không sửa được pipeline thiếu chỉ mục hoặc group sai ngữ nghĩa**.

### 17.3. Tăng throughput với projection, nhưng đừng đo mỗi latency

Một benchmark tốt cần có document 1/10/100 dòng items, tenant lớn/nhỏ, trạng thái phổ biến/hiếm, dữ liệu timestamp trùng, dữ liệu stale do replication và đồng thời có ghi.

Đo `p50/p95/p99` end-to-end từ Java API, throughput, CPU/IO/network, kích thước response, số key/doc examined, lượng memory, số round-trip, thời gian count, và tỷ lệ exception. Một endpoint trả 20 card nhanh nhưng chạy count toàn collection mỗi lần vẫn có thể làm tải hệ thống tăng mạnh khi nhiều người dùng.

## 18. Độ mới, tính nhất quán và thao tác ghi: ba lớp không nên đánh đồng

Projection là **cách biểu diễn kết quả query**, không phải bản sao dữ liệu theo nghĩa consistency. Một interface projection đọc trực tiếp MongoDB có cùng read preference/read concern/transaction context với query đang chạy; nó không tự làm dữ liệu mới hơn hoặc cũ hơn.

Ngược lại, một **materialized projection** được cập nhật qua event ở collection hoặc database khác là **bản sao bất đồng bộ**; có replication lag và yêu cầu replay/rebuild riêng. Cần phân biệt hai khái niệm cùng tên “projection”:

| Khái niệm | Ý nghĩa | Vấn đề nhất quán |
| --- | --- | --- |
| Spring Data projection | Chọn/mapping một số field của query đang đọc | Phụ thuộc read concern và nguồn đọc của query |
| MongoDB `$project` stage | Biến đổi hình dạng document trong pipeline đang chạy | Phụ thuộc ngữ nghĩa đọc của pipeline |
| Materialized read model | Dữ liệu được lưu riêng, cập nhật từ nguồn hoặc sự kiện | Có thể trễ, cần watermark/version và đối soát |

Nếu người dùng vừa xác nhận thanh toán rồi đọc lại, một `OrderHeaderView` trên secondary chậm có thể vẫn thấy trạng thái cũ. Projection DTO không giải quyết read-your-writes. Cần chọn read preference/read concern/session phù hợp và kiểm tra mức version tối thiểu theo yêu cầu nghiệp vụ.

### 18.1. Phân trang và thay đổi dữ liệu

Khi ghi xảy ra giữa `Page`/`Slice` hoặc giữa hai `Window`, các kết quả có thể khác mốc thời gian. Những vấn đề điển hình:

- Bản ghi mới xuất hiện trước ranh giới, gây dịch vị trí offset.
- Bản ghi bị xóa, làm count giảm giữa các request.
- Sort key thay đổi, khiến keyset có thể lặp hoặc bỏ sót.
- Bộ lọc `status` thay đổi khi đơn chuyển từ PAID sang REFUNDED.
- Cache hoặc secondary khác nhau ở mỗi lần gọi, tạo cảm giác danh sách đi lùi.

Nếu sản phẩm cần “chỉ xem luồng sống”, hiển thị trạng thái cập nhật và cho reset cursor có thể phù hợp. Nếu cần xuất báo cáo tài chính chính xác, phải thiết kế snapshot/read model theo một mốc xác định, không dựa vào hai trang HTTP độc lập.

### 18.2. Partial projection không được dùng để cập nhật entity

Đọc thiếu field rồi `save` toàn bộ entity là rủi ro mất dữ liệu. Với các thao tác cập nhật trạng thái hoặc mảng, dùng `Update` có điều kiện về version, tenant, `arrayFilters` khi cần và kiểm tra matched/modified count.

Nếu MongoDB timeout sau lệnh `updateFirst` hoặc commit transaction, kết quả có thể **chưa xác định**. Không trả `false` để khẳng định không ghi; nếu thao tác có side effect nghiệp vụ, cần operation ID/idempotency và đối soát trên nguồn có thẩm quyền.

## 19. Thiết kế bảo mật và giới hạn đầu vào cho query động

Cho người dùng tự chọn filter/sort hoặc projection thông qua API có thể cần thiết, nhưng phải có danh sách được phép:

```java
import java.util.Set;

final class OrderQueryPolicy {
    private static final Set<String> ALLOWED_SORT_FIELDS =
        Set.of("createdAt", "id", "totalAmount");

    static void checkSort(String field) {
        if (!ALLOWED_SORT_FIELDS.contains(field)) {
            throw new IllegalArgumentException(
                "unsupported sort property"
            );
        }
    }

    static int checkSize(int requested) {
        if (requested < 1 || requested > 100) {
            throw new IllegalArgumentException(
                "page size must be 1..100"
            );
        }
        return requested;
    }
}
```

Trong ứng dụng thật cần whitelist cả hướng sort, filter fields, số lượng giá trị trong `$in`, khoảng ngày tối đa, số page, cardinality của group và mức phức tạp của aggregation. Đừng nhận một JSON pipeline do client đưa rồi chạy nguyên văn trên MongoDB dưới tài khoản service có quyền rộng.

Những ràng buộc cần có:

- `tenantId` lấy từ principal được xác thực; không tin vào query param hoặc token do client có thể sửa.
- Không trả `customer.email`, `internalNotes` và fields nhạy cảm trong projection công khai.
- Không cho sort/filter trên những field chưa được phép hoặc không có index trong API có tải lớn.
- Giới hạn page size và offset depth; đặt deadline và timeout cho query.
- Cursor có phiên bản, hạn dùng, chữ ký xác thực toàn vẹn và ràng buộc filter/tenant/sort.
- Không ghi nguyên query chứa PII/secret vào log công khai hoặc metric labels có cardinality cao.
- Kiểm tra quyền khi xem aggregated statistics; tổng hợp không có nghĩa không thể lộ thông tin qua các nhóm quá nhỏ.

### 19.1. Truy vấn rỗng không phải lỗi database

Khi một query không match document, repository có thể trả `Page.empty()`, `Slice` rỗng hoặc danh sách rỗng theo contract. Đó là kết quả **thành công nhưng không có dữ liệu**.

Nếu MongoDB trả timeout, lỗi server selection, thiếu quyền, lỗi mapping BSON hoặc lỗi pipeline, **không** biến exception thành danh sách rỗng:

```java
// Anti-pattern:
try {
    return repository.findByTenantIdAndStatus(
        tenantId, status, pageable
    );
} catch (Exception ex) {
    return Page.empty(pageable); // Che lỗi thực sự.
}
```

Spring Data cung cấp exception translation ở tầng dữ liệu, nhưng adapter/service vẫn cần phân loại những lỗi có thể retry, lỗi đầu vào, lỗi schema và lỗi hạ tầng, với deadline và circuit breaker phù hợp. Không retry vô hạn aggregation quét lớn chỉ vì một lỗi tạm thời.

## 20. Kiểm thử ba lớp: projection, aggregation và pagination

Unit test đơn lẻ dễ bỏ qua khác biệt giữa query ở Java và pipeline MongoDB thực tế. Nên có **integration test** với MongoDB thử nghiệm, dữ liệu có trường lồng nhau, mảng, kiểu số và nhiều tenant.

### 20.1. Ma trận test chức năng

| ID | Dữ liệu/điều kiện | Kết quả cần kiểm tra |
| --- | --- | --- |
| P1 | Order chứa email/ghi chú nội bộ | Public projection không trả những fields không cho phép |
| P2 | Closed interface projection | Getter khớp field mong muốn, có ID và sort key |
| P3 | DTO record projection | Constructor mapping đúng BSON Date, Decimal128 và null policy |
| P4 | Open projection SpEL | Giá trị label đúng; không giả định được push xuống server |
| P5 | Dynamic projection | Chỉ type được server cho phép; tenant filter không bị bỏ qua |
| A1 | Group theo status trong một tenant | `orderCount` đúng đơn vị đơn hàng |
| A2 | Group doanh thu khi có hai loại tiền tệ | Không cộng VND và USD trực tiếp |
| A3 | `$unwind` một đơn có nhiều dòng cùng SKU | Số lượng dòng/tổng theo SKU đúng, không đếm nhầm số đơn |
| A4 | `$elemMatch` cùng SKU + quantity | Không match hai điều kiện trên hai dòng khác nhau |
| A5 | `$filter` trong aggregation | Trả tất cả dòng match, không chỉ dòng đầu |
| A6 | `@Aggregation` và `Pageable` | Phân trang **sau group**, sort theo output field và không dùng Page return |
| A7 | Group + `$facet` có count | `totalGroups` là số nhóm, không phải số document gốc |
| PG1 | `Page` trang 0 và 1 | Trang đúng 0-based, total/count đúng filter tenant |
| PG2 | `Slice` cuối danh sách | `hasNext` false, không yêu cầu totalElements |
| PG3 | Hai đơn trùng `createdAt` | ID phá hòa, không mất phần tử qua keyset |
| PG4 | Keyset projection thiếu sort field | Test phát hiện lỗi extraction hoặc thiết kế không hợp lệ |
| PG5 | Sort key null/missing | Có chính sách migration/loại dữ liệu, không cho cursor sai |
| PG6 | Cursor đổi filter hoặc tenant | Bị từ chối, không truy cập chéo tenant |
| PG7 | Chèn/xóa giữa hai trang | Hành vi đúng theo chính sách live list, không hứa snapshot giả |
| E1 | Query timeout/mapper error | Không trả trang rỗng như thành công |
| E2 | Đọc partial entity rồi update | Không được mất các field không được tải |
| I1 | `explain` với index ghép và dữ liệu lớn | Đo keys/docs examined, sort và latency |

### 20.2. Dữ liệu tối thiểu để test keyset

```text
tenant SHOP-A, status PAID:
  (10:05, ORD-005)
  (10:04, ORD-004)
  (10:04, ORD-003)
  (10:03, ORD-002)
  (10:02, ORD-001)

Window size = 2:
  Window 1: ORD-005, ORD-004
  Window 2: ORD-003, ORD-002
  Window 3: ORD-001
```

Nếu cursor chỉ giữ `lastCreatedAt=10:04` rồi yêu cầu `createdAt < 10:04`, `ORD-003` sẽ bị bỏ qua. Cách keyset của framework cần có ID để phá hòa; nếu tự triển khai seek query, phải dùng điều kiện trên **cặp khóa**.

### 20.3. Kiểm thử integration thay vì mock tất cả

Mock `MongoTemplate.aggregate(...)` có thể kiểm tra service gọi đúng method, nhưng không chứng minh:

- Pipeline stage order đúng khi chạy trên MongoDB.
- `@Aggregation` bind đúng tham số.
- DTO projection map đúng `_id`/alias/Decimal128.
- `$unwind` xử lý mảng rỗng như kỳ vọng.
- Compound multikey index có thể được tạo với schema thực.
- Sort và keyset không bỏ sót khi timestamp trùng.

Nên chạy trên MongoDB thử nghiệm có phiên bản tương thích deployment, dùng `@DataMongoTest` nếu ứng dụng Spring Boot và cấu hình môi trường phù hợp, hoặc integration test container/instance được phép. Không gắn test vào database production. Với benchmark, số liệu cần đủ đại diện; test vài document chỉ kiểm tra tính đúng, không chứng minh hiệu năng production.

## 21. Một kế hoạch triển khai tối ưu có kiểm soát

Có thể làm tuần tự, tránh tối ưu mù:

1. **Chốt hợp đồng API**: màn hình cần dữ liệu nào, có cần tổng số không, sắp xếp theo field nào, dữ liệu có thể cũ bao lâu.
2. **Xác định schema, kiểu BSON và trường nhạy cảm**: entity mapping, alias, null/missing.
3. **Chọn read projection**: closed interface/DTO cho danh sách; tránh entity đầy đủ nếu không dùng.
4. **Xác định nhu cầu aggregation**: tổng/nhóm/biến đổi mảng có cần không; chọn đúng đơn vị kết quả.
5. **Chọn phân trang**: Page khi cần total, Slice cho trang không sâu, Window keyset cho duyệt sâu theo sort ổn định.
6. **Thiết kế index ứng viên**: filter equality → range/sort → các field array, kiểm tra hạn chế multikey.
7. **Xem query plan và đo tải**: explain, keys/docs examined, p95/p99 và count cost.
8. **Bảo vệ đầu vào**: tenant từ principal, whitelist filter/sort, limit/offset/deadline và cursor.
9. **Kiểm thử tính đúng**: hai dòng mảng khác nhau, tiền theo currency, timestamp trùng, sort key null, schema cũ.
10. **Kiểm thử vận hành**: replication lag, timeout, ghi đồng thời, thay đổi dữ liệu giữa trang và phục hồi lỗi.

Điều kiện kết thúc không phải “đã dùng đủ ba API `projection`, `aggregation`, `pagination`”, mà là **query trả đúng nghĩa với chi phí phù hợp SLO và có thể kiểm chứng**.

## 22. Bài thực hành: từ màn hình đơn hàng đến dashboard theo tenant

Một hệ thống quản lý đơn có:

- Collection `orders` với `tenantId`, `customer`, `items`, `createdAt`, `status`, `totalAmount`, `currency`, `version`.
- Một trang danh sách cho nhân viên, infinite scroll mặc định, mỗi lần 20 đơn mới nhất.
- Một trang quản trị cần lọc trạng thái và xem tổng số đơn, có thể nhảy trang số.
- Một dashboard cần thống kê số đơn và tổng tiền theo trạng thái, loại tiền.
- Một màn hình kho cần tìm những đơn có **một dòng** SKU `BOOK-02` số lượng từ 3 trở lên.
- Một công việc batch duyệt một lượng lớn đơn theo ngày tạo để đối soát.

**Nhiệm vụ:**

1. Thiết kế `OrderDocument` với kiểu BSON/Java và mapping hợp lệ; nêu cách đọc Decimal128, Instant và trường thiếu.
2. Viết closed projection `OrderHeaderView` hoặc record `OrderListRow` chỉ chứa những trường thật sự cần.
3. Chỉ ra vì sao open projection với SpEL không phải giải pháp tính tổng doanh thu tại database.
4. Tạo repository `Page<OrderHeaderView>` và `Slice<OrderHeaderView>` ở các interface riêng; giải thích count cost.
5. Tạo `Window<OrderHeaderView>` dùng keyset và sort theo `createdAt`, ID; xác định cách bảo vệ cursor ngoài HTTP API.
6. Viết `MongoTemplate` aggregation `match → group(status,currency) → project → sort`; đối chiếu kết quả bằng MongoDB Shell.
7. Viết `@Aggregation` trả kết quả nhóm đơn giản; giải thích giới hạn khi cần `Page<T>` và khi `Pageable` được thêm vào pipeline.
8. Viết một truy vấn có `$elemMatch` cho SKU/quantity cùng phần tử; dùng `$filter` nếu API cần toàn bộ dòng match.
9. Đề xuất ít nhất hai chỉ mục, kiểm tra ràng buộc multikey, dùng `explain("executionStats")` để so sánh.
10. Lập 10 test case về tenant isolation, currency, mảng hai dòng, tổng nhóm, timestamp trùng, count, null sort key, query timeout và data drift.

**Tiêu chí đạt:** giải pháp phải tách đúng **hình dạng dữ liệu** (projection), **phép tính trên dữ liệu** (aggregation) và **chiến lược duyệt kết quả** (pagination). Các phép tổng/đếm phải đúng đơn vị sau `$group`; cursor phải dựa vào sort không null, có ID phá hòa và được bảo vệ khỏi sửa/đổi tenant.

## 23. Checklist và tài liệu tham khảo

Trước khi phát hành một API Spring Data MongoDB:

1. **Đơn vị kết quả đúng:** document, dòng mảng, nhóm thống kê hay read model?
2. **Projection tối thiểu:** không trả email/ghi chú nội bộ khi UI không cần; không dùng partial entity để `save`.
3. **Đúng loại projection:** closed interface/DTO/dynamic hay open SpEL, hiểu chi phí mapping.
4. **Aggregation có thứ tự stage đúng:** không `$limit` trước `$group` nếu cần tổng toàn bộ tập.
5. **Đếm đúng thứ được phân trang:** số order khác số group hoặc số line sau unwind.
6. **Chọn Page/Slice/Window có lý do:** total thật sự cần mới dùng Page; offset sâu cần được đo.
7. **Sort toàn phần và keyset an toàn:** sort key không null, ID được trả trong projection, filter không đổi.
8. **Index hỗ trợ truy vấn:** filter/sort, compound multikey, không mắc parallel arrays.
9. **Có explain và benchmark:** số docs/keys examined, chi phí count và aggregation, p95/p99.
10. **Scope/tenant hợp lệ:** query và token không cho phép truy cập ngoài quyền.
11. **Tính nhất quán được công bố:** dữ liệu thay đổi giữa trang có gây lặp/bỏ sót không, có cần snapshot?
12. **Error handling không che lỗi:** trang rỗng khác timeout, lỗi mapping BSON và lỗi pipeline.
13. **Integration test chạy trên MongoDB thật của môi trường test:** query, alias, Decimal128, array và index.
14. **Giới hạn tài nguyên:** page size, offset sâu, deadline, memory/disk aggregation, kết quả mảng lớn và response size.

Tài liệu chính thức nên tra theo phiên bản đang sử dụng:

- [Spring Data MongoDB — Repository Query Methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html): repository query, aggregation, scrolling, fluent queries.
- [Spring Data — Projections](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html): interface, DTO/record, dynamic và open projections.
- [Spring Data MongoDB — Aggregation Framework](https://docs.spring.io/spring-data/mongodb/reference/mongodb/aggregation-framework.html): `Aggregation`, `MongoTemplate`, typed mapping và stages.
- [Spring Data — Query Methods Details](https://docs.spring.io/spring-data/mongodb/reference/repositories/query-methods-details.html): `Page`, `Slice`, `Window`, `Pageable` và giới hạn pagination.
- [MongoDB — Aggregation Pipeline](https://www.mongodb.com/docs/manual/core/aggregation-pipeline/): stages và hành vi ở database.
- [MongoDB — Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/): plan và thống kê thực thi.

**Kết luận:** `Projection` giúp trả đúng những trường cần thiết; `aggregation` giải quyết biến đổi và tính toán theo đúng đơn vị dữ liệu; còn `Page`, `Slice` và `Window` cho phép chọn cách duyệt theo yêu cầu UX và đặc tính của MongoDB. Một thiết kế Spring Data MongoDB tốt không chọn API vì tiện nhất, mà dựa trên **ngữ nghĩa query, chỉ mục, chi phí count/skip, độ ổn định của sort và khả năng kiểm thử khi dữ liệu thay đổi**.
