# MongoTemplate cho các thao tác cần điều khiển chi tiết

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần truy cập nhiều mô hình NoSQL: document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Ở chương **Spring Data MongoDB**, câu hỏi không chỉ là “làm sao tạo một repository để lưu document?”, mà còn là: **khi yêu cầu đọc/ghi phức tạp hơn CRUD theo ID, làm sao điều khiển chính xác filter, projection, sort, update, điều kiện cạnh tranh và ranh giới transaction?**

Spring Data MongoDB cung cấp hai cách làm thường gặp:

- **`MongoRepository`** với các phương thức sẵn có, query methods và `@Query`, tiện cho thao tác ổn định, dễ diễn đạt qua tên phương thức hoặc annotation.
- **`MongoTemplate`**, một API imperative ở mức thấp hơn repository, cho phép xây dựng **`Query`, `Criteria`, `Update`, `Aggregation`**, lựa chọn collection, đọc/ghi có điều kiện và truy cập nhiều thao tác đặc thù MongoDB một cách tường minh.

`MongoTemplate` **không phải một loại database khác** và cũng không tự làm truy vấn nhanh hơn: cả hai cách cuối cùng đều dựa trên MongoDB Java Driver và MongoDB Server. Template hữu ích khi cần **kiểm soát hình dạng câu lệnh** và kết quả trả về mà derived query hoặc `save()` không thể hiện rõ ràng.

Bài này xây dựng một `Order` làm ví dụ xuyên suốt, rồi đi từ query/projection tới optimistic concurrency, cập nhật mảng, upsert, bulk writes, aggregation và transaction. Mỗi đoạn Java đều nêu rõ giả định và điều kiện để không vô tình biến **không tìm thấy**, **xung đột** hoặc **lỗi hạ tầng** thành cùng một kết quả.

## 1. Khi nào chọn MongoTemplate thay vì MongoRepository?

Giả sử ứng dụng có API:

~~~text
GET   /orders/{id}
GET   /customers/{customerId}/orders?status=NEW&before=...&limit=20
PATCH /orders/{id}/status
POST  /orders/{id}/items/{sku}/increase
POST  /orders/rebuild-projections
~~~

`findById(id)` hoặc `save(order)` có thể phù hợp cho thao tác đơn giản, nhưng các trường hợp khác cần quyết định tường minh:

| Nhu cầu | Repository tiện khi | MongoTemplate hữu ích khi |
| --- | --- | --- |
| Đọc theo khóa | `findById` hoặc query method đã đủ rõ | Phải kết hợp tenant, condition, projection, collation, hint |
| Lọc/sắp xếp/phân trang | Query method hoặc `Pageable` đáp ứng và chi phí chấp nhận được | Filter động, sort ổn định, keyset cursor, chỉ lấy trường cần thiết |
| Sửa một vài field | `@Query`/`@Update` rõ ràng và ổn định | Muốn `$set`/`$inc`/`arrayFilters` trong **một atomic update** |
| Cập nhật có điều kiện | Có quy ước repository và `@Version` phù hợp | Filter chứa version/status/tenant; cần xem `matchedCount` |
| Upsert/idempotent create | Save/insert đã đủ theo identity contract | Cần phân biệt insert và update, `$setOnInsert`, unique key |
| Aggregation | Aggregation method hoặc `@Aggregation` ngắn gọn | Pipeline động, nhiều stage, mapping kết quả tùy biến |
| Bulk/migration | Dữ liệu ít, từng thao tác độc lập | Muốn batch nhiều `UpdateOneModel`/`InsertOneModel` tương đương |
| Driver-specific operations | Repository API đã đủ | Muốn truy cập `MongoCollection` qua callback trong giới hạn rõ ràng |

**Không nhất thiết phải chọn một trong hai cho toàn dự án.** Một `OrderRepository` có thể giữ CRUD thường dùng, còn `OrderCustomRepository` dùng `MongoTemplate` cho các đường truy cập cần kiểm soát. Vấn đề là **trách nhiệm**: không để cùng một use case được cập nhật bằng hai đường ghi khác nhau mà không dùng chung invariant.

### 1.1. MongoTemplate làm gì ở phía dưới?

~~~mermaid
flowchart TD
    A["REST / Application Service"] --> B["Domain rule, authorization"]
    B --> C["Custom Mongo adapter"]
    C --> D["MongoTemplate: Query / Update / Aggregation"]
    D --> E["MappingMongoConverter"]
    E --> F["MongoDB Java Driver"]
    F --> G["MongoDB server / replica set / sharded cluster"]
~~~

`MappingMongoConverter` ánh xạ giữa Java object và BSON document, xử lý `@Id`, `@Field`, kiểu thời gian, nested object và converter tùy biến. **Cách viết `Criteria` ở Java không thay thế việc thiết kế index, write concern, read concern hoặc topology**. Để hiểu hiệu năng và consistency, vẫn phải xem kết quả thực thi tại server.

### 1.2. Imperative và reactive là hai mô hình khác nhau

Trong bài này dùng **`MongoTemplate`** (imperative, blocking API). Nếu ứng dụng dùng reactive stack, Spring Data có **`ReactiveMongoTemplate`** và các kết quả kiểu `Mono`/`Flux` với quy tắc scheduling, cancellation và transaction khác. Không bọc một `MongoTemplate` blocking call vào reactive handler rồi kỳ vọng tự động non-blocking.

## 2. Thiết lập mapping, bean và cấu hình Java

Trong Spring Boot, starter Spring Data MongoDB thích hợp với **phiên bản Boot được chọn** thường cung cấp auto-configuration cho `MongoClient`, `MongoDatabaseFactory`, converter và `MongoTemplate`. Nếu không dùng Spring Boot, có thể tự tạo các bean tương ứng theo tài liệu Spring Data MongoDB.

Trong môi trường Boot sử dụng cấu hình `spring.data.mongodb.uri`, ví dụ minh họa:

~~~yaml
# Ví dụ cho dòng cấu hình Spring Boot có hỗ trợ property này.
spring:
  data:
    mongodb:
      uri: "${MONGODB_URI}"
      database: "orders_db"
~~~

Đây là **mẫu cấu hình**, không phải file phải tạo trong workspace. Tên thuộc tính có thể thay đổi theo dòng Spring Boot; cần kiểm tra tài liệu đúng version/BOM đang dùng. Không ghi username/password thực vào bài học hoặc source control, và không cho rằng chỉ một URI đã cấu hình sẵn connection pool, timeout hay TLS theo yêu cầu production.

### 2.1. Định nghĩa document để minh họa mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import java.time.Instant;
import java.util.List;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;          // Mapped to MongoDB _id.

    @Field("tenantId")
    private String tenantId;

    private String customerId;
    private String status;
    private long version;       // CAS thủ công trong ví dụ.
    private Instant createdAt;
    private Instant updatedAt;
    private List<OrderItem> items;

    public OrderDocument() {}
    // Getters/setters/constructors đầy đủ được lược bỏ cho ngắn gọn.
}

public class OrderItem {
    private String sku;
    private int quantity;
    public OrderItem() {}
    // Getters/setters tương ứng.
}
~~~

Trong code dự án thật, các class thường được tách thành file Java riêng, đặt modifier/accessor thích hợp và có unit test mapping. Ví dụ này tập trung vào Spring Data annotations. Nếu dùng `record` hoặc immutable aggregate, cần tuân theo cơ chế constructor mapping được Spring Data hỗ trợ.

**Lựa chọn version:** trong ví dụ CAS phía dưới, `version` chỉ là field `long` thông thường do update tăng thủ công. Spring Data cũng hỗ trợ `@Version` để quản lý **optimistic locking** cho các entity operations như `save`. Không tùy tiện trộn cơ chế `@Version` tự động với một logic `$inc("version", 1)` khác mà không kiểm tra ngữ nghĩa của API update đang dùng và viết test concurrent.

### 2.2. Inject template tại adapter, không để controller chứa query

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class MongoOrderAdapter {
    private final MongoTemplate template;

    public MongoOrderAdapter(MongoTemplate template) {
        this.template = template;
    }

    // Các phương thức truy cập DB được trình bày ở các mục sau.
}
~~~

Service nên làm **authorization, validation và business rules**, còn adapter chịu trách nhiệm chuyển input hợp lệ thành `Query`/`Update`, ánh xạ kết quả MongoDB và lỗi hạ tầng. Không truyền trực tiếp một tên collection, property path hoặc `Criteria` do client tự tạo tới adapter.

## 3. Đọc chính xác một document với Criteria và Query

Tạo một query từ các điều kiện:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("_id").is("order-91")
            .and("tenantId").is("shop-a")
);

OrderDocument order = template.findOne(
    query, OrderDocument.class
);
~~~

Khi `findOne` không có bản ghi khớp, kết quả là **`null`**. Một lỗi connection/timeout/auth/codec **không phải** một lần “không thấy record” hợp lệ và cần được xử lý qua exception.

Ở đây `_id` là BSON ID của document, giả định stored dạng String; nếu ứng dụng lưu ObjectId/Binary UUID thì kiểu input phải khớp. Đừng suy rằng một String có hình dạng UUID/ObjectId sẽ luôn tự được converter xử lý giống cách ứng dụng mong muốn; cần kiểm thử round-trip.

### 3.1. Dùng Optional tại boundary của adapter

~~~java
import java.util.Optional;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

Optional<OrderDocument> findOrder(
        MongoTemplate template, String tenantId, String orderId) {
    Query query = Query.query(Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId));

    return Optional.ofNullable(
        template.findOne(query, OrderDocument.class)
    );
}
~~~

`Optional.empty()` ở đây **chỉ biểu diễn query hoàn tất nhưng không có document khớp**. Không dùng:

~~~java
try {
    return Optional.ofNullable(template.findOne(query, OrderDocument.class));
} catch (Exception ignored) {
    return Optional.empty(); // SAI: timeout bị biến thành NotFound.
}
~~~

Trong ứng dụng đa tenant, `tenantId` phải lấy từ **ngữ cảnh xác thực/ủy quyền đáng tin cậy** hoặc được kiểm chứng, không chỉ tin parameter người dùng gửi.

### 3.2. Filter tùy chọn: xây query có kiểm soát

Giả sử API hỗ trợ optional status và createdFrom:

~~~java
import java.time.Instant;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query recentOrdersQuery(
        String tenantId, String customerId,
        String optionalStatus, Instant optionalCreatedFrom) {

    Criteria criteria = Criteria.where("tenantId").is(tenantId)
        .and("customerId").is(customerId);

    if (optionalStatus != null) {
        criteria.and("status").is(optionalStatus);
    }
    if (optionalCreatedFrom != null) {
        criteria.and("createdAt").gte(optionalCreatedFrom);
    }
    return Query.query(criteria);
}
~~~

Trước khi gọi, **allowlist** status/enum, validate ngày và giới hạn phạm vi. Nếu query builder bị cho phép gắn bất kỳ field/operator nào từ request, người dùng có thể tạo truy vấn tốn kém hoặc không đúng quyền.

Không nên lấy tất cả document `template.find(new Query(), OrderDocument.class)` rồi lọc bằng Java `stream().filter(...)`. Làm vậy chuyển công việc lọc sang application, gây tốn network/memory và bỏ qua index của MongoDB.

## 4. Projection: lấy đúng trường cần dùng

MongoDB document thường chứa nhiều field; danh sách đơn hàng chỉ cần ID, trạng thái và thời gian. `MongoTemplate` cho phép chọn các trường trả về:

~~~java
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

Query q = Query.query(Criteria.where("tenantId").is("shop-a"));
q.fields()
    .include("_id")
    .include("status")
    .include("createdAt");

var documents = template.find(q, org.bson.Document.class, "orders");
~~~

Trong ví dụ, kết quả là các BSON `Document`, phù hợp khi không muốn map một entity thiếu field. Lưu ý `_id` thường được bao gồm mặc định trong projection trừ khi loại riêng.

### 4.1. Projection không đồng nghĩa dữ liệu gốc thiếu field

Khi query projection không lấy `customerId`, Java không được suy rằng document gốc không có customer. Nếu map một partial document sang `OrderDocument`, các property không được trả về có thể thành `null`/giá trị mặc định; nếu sau đó gọi `save(partialOrder)`, có nguy cơ **ghi đè/làm mất dữ liệu không được tải**, tùy mapping và API.

Tốt hơn là tách kiểu đọc:

~~~java
record OrderSummary(
    String id,
    String status,
    Instant createdAt
) {}
~~~

Có thể sử dụng mapped projection DTO hoặc `Document` rồi chuyển đổi tường minh sau khi đã kiểm chứng field mapping. Không cho DTO “danh sách” quay lại con đường `save` của aggregate đầy đủ.

### 4.2. Projection tốt phải khớp index và query

Projection giảm dữ liệu truyền qua mạng; nhưng **covered query** còn phụ thuộc index có chứa đủ các field của filter/sort/projection và server có sử dụng được nó hay không. Không thêm tất cả field vào index chỉ để tránh đọc document nếu chi phí index bảo trì lớn hơn lợi ích.

Khi dùng `@Field("db_name")`, Spring Data mapping có thể dịch Java property path sang BSON field thực. Nếu dùng raw `Document` hoặc driver callback, **khả năng tự mapping có thể khác**. Khi debug hãy kiểm tra query BSON cuối cùng và index thực trong MongoDB.

## 5. Sort và phân trang: page nhỏ không đồng nghĩa query rẻ

Để lấy 20 đơn mới nhất của một khách:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
            .and("customerId").is("customer-12")
);
q.with(Sort.by(Sort.Direction.DESC, "createdAt", "_id"));
q.limit(20);

var ordersPage = template.find(q, OrderDocument.class);
~~~

Thứ tự **`createdAt DESC, _id DESC`** dùng `_id` làm tie-breaker khi nhiều đơn có cùng thời điểm tạo. Nếu chỉ sort theo timestamp, không có bảo đảm thứ tự ổn định cho những document trùng thời gian.

Index MongoDB ứng viên:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
});
~~~

**Thứ tự trường trong compound index có ý nghĩa.** Với equality prefix cho tenant/customer và sort theo createdAt/ID, index phù hợp có thể giảm scan và bước sort riêng; vẫn phải xác minh bằng `explain` và đo với dữ liệu thực.

### 5.1. Offset pagination và giới hạn của skip

~~~java
q.skip(100_000L);
q.limit(20);
~~~

`skip` sâu có thể khiến server phải đi qua lượng lớn index entries trước khi lấy 20 kết quả. Trong dữ liệu liên tục được chèn/xóa, trang theo offset cũng có nguy cơ dịch vị trí giữa các request.

Với danh sách lớn, **keyset pagination** giữ cursor từ bản ghi cuối trang trước:

~~~text
sort = (createdAt DESC, _id DESC)
cursor = (lastCreatedAt, lastId)

Trang sau chỉ xét record thỏa:
  createdAt < lastCreatedAt
  OR (createdAt = lastCreatedAt AND _id < lastId)
~~~

Ví dụ Spring Data `Criteria`:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;
import java.time.Instant;

Query pageAfter(String tenantId, String customerId,
                Instant lastAt, String lastId, int requestedLimit) {
    int pageSize = Math.min(Math.max(requestedLimit, 1), 100);
    Criteria scope = Criteria.where("tenantId").is(tenantId)
        .and("customerId").is(customerId);

    Criteria older = new Criteria().orOperator(
        Criteria.where("createdAt").lt(lastAt),
        new Criteria().andOperator(
            Criteria.where("createdAt").is(lastAt),
            Criteria.where("_id").lt(lastId)
        )
    );

    Query q = Query.query(new Criteria().andOperator(scope, older));
    q.with(Sort.by(Sort.Direction.DESC, "createdAt", "_id"));
    return q.limit(pageSize);
}
~~~

Ví dụ giả định `_id` lưu **String** và cursor chứa chính xác `Instant`/`String` của lần đọc trước, dùng cùng filter và sort. Nếu `_id` thực là `ObjectId` hoặc Binary UUID, cần cursor và `Criteria` cùng kiểu; nếu có status filter, cursor phải ràng buộc status tương ứng. Keyset pagination **không tự bảo đảm snapshot nhất quán** nếu dữ liệu thay đổi giữa các trang.

Không lấy `limit` không giới hạn từ request. Với endpoint tương tác, giới hạn số record, số field và thời gian truy vấn là một phần quan trọng của chính sách bảo vệ database.

## 6. Insert, save và update: ba ý nghĩa khác nhau

Trong Spring Data MongoDB, các thao tác ghi phổ biến:

~~~java
template.insert(order);       // Yêu cầu insert document mới.
template.save(order);         // Lưu entity theo định danh; có thể thay thế bản có sẵn.
template.updateFirst(query, update, OrderDocument.class);
~~~

**`insert`** là lựa chọn khi ý định rõ ràng là **tạo mới**; nếu khóa định danh đã tồn tại, MongoDB có thể báo duplicate key. **`save`** thuận tiện cho entity persistence, nhưng đối với bản ghi đã tồn tại, semantics liên quan tới replacement và optimistic locking của mapped entity; không dùng nó như một phép PATCH mọi field tự động. **`updateFirst`** chỉ sửa những field được chỉ định bởi `Update` và cho phép quan sát `matchedCount`.

Trong API cập nhật một phần, hãy tránh:

~~~java
OrderDocument partial = new OrderDocument();
// Chỉ set id và status theo request.
template.save(partial); // Có nguy cơ làm mất các field chưa tải.
~~~

Tốt hơn là `Update.set("status", ...)` cùng filter đúng định danh/tenant/version.

### 6.1. Cập nhật một số trường và timestamp

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(Criteria.where("_id").is("order-91")
    .and("tenantId").is("shop-a"));

Update u = new Update()
    .set("status", "PACKING")
    .currentDate("updatedAt")
    .inc("version", 1L);

UpdateResult result = template.updateFirst(q, u, OrderDocument.class);
~~~

MongoDB cập nhật **một document** nguyên tử, gồm cả status, updatedAt và version. Nếu chỉ có `_id` mà không có tenant trong filter, một API multi-tenant có thể sửa nhầm dữ liệu tenant khác; luôn kiểm tra quyền tại service và ràng buộc scope trong query thích hợp.

### 6.2. Matched count và modified count

~~~java
if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write unacknowledged");
}
long matched = result.getMatchedCount();
long modified = result.getModifiedCount();

if (matched == 0) {
    // Không có document khớp TẤT CẢ điều kiện filter.
} else if (modified == 0) {
    // Có document khớp, nhưng thao tác không làm thay đổi dữ liệu.
}
~~~

`matchedCount=0` có thể do **NotFound, khác tenant, version đã đổi hoặc status không còn thỏa**. `modifiedCount=0` không nhất thiết là thất bại: `$set` cùng giá trị hiện tại thường là no-op. Trong ví dụ `inc("version", 1L)`, nếu điều kiện khớp thì version thường thay đổi, nên hãy phân tích kết quả dựa trên chính update đang thực hiện.

`UpdateResult` chỉ nên được sử dụng để đọc counters khi ghi có acknowledgement. Một lỗi write concern hoặc timeout không được quy thành `matchedCount=0` vì client có thể không biết thao tác server đã commit hay chưa.

### 6.3. Dùng updateMulti với trách nhiệm rõ ràng

~~~java
Query q = Query.query(Criteria.where("tenantId").is("shop-a")
    .and("status").is("ARCHIVED"));

Update u = new Update().set("rebuildRequested", true);
UpdateResult result = template.updateMulti(q, u, OrderDocument.class);
~~~

`updateMulti` có thể sửa nhiều document. Từng update document là nguyên tử, nhưng **toàn bộ tập nhiều document không tự trở thành một transaction nguyên tử**. Nếu giữa đợt ghi có sự cố, một số document có thể đã đổi, một số chưa. Vì vậy job migration/rebuild cần khả năng chạy lại, checkpoint và đối soát, không giả định tất cả thành công hoặc tất cả rollback.

## 7. Cập nhật có điều kiện và optimistic concurrency với MongoTemplate

Khi hai request cùng sửa một Order, `save` không có version guard hoặc `updateFirst` thiếu điều kiện dễ dẫn tới lost update.

~~~text
Order ban đầu: status=NEW, version=7

Client A đọc version=7          Client B đọc version=7
Client A muốn PACKING            Client B muốn CANCELLED
            |                               |
     UPDATE WHERE version=7         UPDATE WHERE version=7
            |                               |
     thắng và version=8             không khớp -> conflict
~~~

### 7.1. CAS: filter định danh + trạng thái + version

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

UpdateResult transitionStatus(
        MongoTemplate template,
        String tenantId,
        String orderId,
        long expectedVersion,
        String nextStatus) {

    Query q = Query.query(
        Criteria.where("_id").is(orderId)
            .and("tenantId").is(tenantId)
            .and("version").is(expectedVersion)
            .and("status").is("NEW")
    );

    Update u = new Update()
        .set("status", nextStatus)
        .inc("version", 1L)
        .currentDate("updatedAt");

    return template.updateFirst(q, u, OrderDocument.class);
}
~~~

Các điều kiện `status=NEW` và `version=expectedVersion` được MongoDB kiểm tra tại **thời điểm áp dụng update** trên document. Nếu A đã sửa trước, B sẽ nhận kết quả không khớp, **không ghi đè** bản mới. Tầng service phải phân loại kết quả và kiểm tra xem transition sau cập nhật còn hợp lệ hay không.

Đừng cho client truyền thẳng `nextStatus` tùy ý rồi ghi: phải có **state machine**, quyền chuyển trạng thái và các điều kiện về thanh toán/kho được service xác thực trước; nếu điều kiện cần bảo vệ khỏi race, đặt chúng vào **filter cùng update** hoặc transaction thích hợp.

### 7.2. @Version và CAS thủ công khác nhau

Spring Data MongoDB có annotation `@Version` và hỗ trợ optimistic locking cho một số thao tác entity như `save`, thông thường ném `OptimisticLockingFailureException` khi version đã khác trong trường hợp phù hợp.

~~~java
import org.springframework.data.annotation.Version;

@Version
private Long version;
~~~

Trong bài này, các ví dụ dùng field `version` thông thường và tự cập nhật `$inc`. **Không thêm `@Version` vào cùng field mà vẫn mặc định mọi update sẽ tăng version đúng một lần**: các API mapped update có cơ chế quản lý version riêng khi version property không được ghi trực tiếp. Cần chọn một quy ước nhất quán và viết concurrency test cho đường `save`, `updateFirst` và các bulk writes đang dùng.

Nếu áp dụng `@Version`, nên dùng acknowledgement write concern phù hợp; optimistic-locking signal chỉ có ý nghĩa nếu client có thể nhận và đọc kết quả viết. Với những thao tác update trực tiếp qua driver, cần kiểm tra xem Spring Data callback/version mapping có được áp dụng hay không.

### 7.3. Một ví dụ giữ số tồn không âm

Giả sử `Inventory` là một document theo `(tenantId, sku)`, có field `available` (Long). Giữ chỗ `quantity` phải được thực hiện trong một update có điều kiện:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

long requested = 3L;
if (requested <= 0) throw new IllegalArgumentException("Invalid quantity");

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
        .and("sku").is("SKU-01")
        .and("available").gte(requested)
);
Update u = new Update().inc("available", -requested);

var result = template.updateFirst(q, u, InventoryDocument.class);
if (result.getMatchedCount() == 0L) {
    // Không thấy SKU trong tenant hoặc không đủ hàng.
}
~~~

`InventoryDocument` là mapped class tương ứng; ví dụ tập trung vào điều kiện ghi. Nếu có hai request tranh số tồn cuối, mỗi request không thể tự dựa trên giá trị **đọc cũ** và bỏ qua điều kiện `available >= requested`. Tuy nhiên **timeout sau khi đã trừ** là trường hợp chưa xác định: retry lệnh `$inc(-requested)` một lần nữa có thể trừ lặp. Cần operation ID và dedupe/decision ledger nếu thao tác giữ chỗ phải exactly-once theo ý định nghiệp vụ.

### 7.4. Không đánh đồng matchedCount=0 với HTTP 404

Nếu filter chứa cả tenant, version và status, `matchedCount=0` chỉ cho biết **không có document thỏa toàn bộ filter**, không chỉ ra riêng nguyên nhân. Một quy trình:

1. Nếu muốn phản hồi chính xác, đọc lại bằng khóa `(tenantId, orderId)`.
2. Không có document trong nguồn có thẩm quyền: `NotFound`.
3. Document tồn tại nhưng version khác: `VersionConflict`; có thể trả `409` hoặc `412` theo hợp đồng HTTP.
4. Document tồn tại nhưng transition trái business rule: `BusinessConflict`.
5. Nếu có bằng chứng operation ID cũ đã commit: trả **kết quả đã quyết định**, không tạo tác động mới.

Nếu đọc lại cũng timeout, **không được đổi thành NotFound**. Nếu cần nhất quán đọc sau ghi, phải xét read preference/concern, session và topology MongoDB, không chỉ dựa vào mã Java.

## 8. Cập nhật mảng và arrayFilters

Giả sử `items` là danh sách các item trong Order. Thay cả mảng bằng `Update.set("items", newItems)` có thể làm mất các item do request khác vừa thêm. Spring Data `Update` có nhiều toán tử:

~~~java
Update pushTag = new Update().push("tags", "vip");
Update addTag = new Update().addToSet("tags", "vip");
Update removeTag = new Update().pull("tags", "vip");
~~~

`push` cho phép trùng; `addToSet` chỉ tránh thêm giá trị trùng theo so sánh BSON, **không dọn trùng có sẵn**; `pull` xóa **mọi** phần tử khớp điều kiện. Với mảng document, `addToSet` không tự hiểu uniqueness theo riêng `sku`.

### 8.1. Cập nhật một item với positional `$`

~~~java
Query q = Query.query(
    Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")
        .and("items").elemMatch(
            Criteria.where("sku").is("SKU-01")
                .and("quantity").gte(1)
        )
);
Update u = new Update()
    .inc("items.$.quantity", -1)
    .inc("version", 1L);

var result = template.updateFirst(q, u, OrderDocument.class);
~~~

`$` tham chiếu **phần tử đầu tiên của mảng thỏa điều kiện query**. `elemMatch` buộc `sku` và `quantity` được kiểm tra trên **cùng một item**, không để hai phần tử khác nhau thỏa riêng từng điều kiện. Nếu nhiều item có cùng SKU, đây vẫn không bảo đảm có một item duy nhất; cần thiết kế identity cho dòng hàng.

### 8.2. Cập nhật tất cả phần tử bằng `$[]`

~~~java
Update u = new Update().set("items.$[].reviewed", false);
template.updateFirst(
    Query.query(Criteria.where("_id").is("order-91")),
    u,
    OrderDocument.class
);
~~~

MongoDB thực hiện thao tác lên mọi phần tử phù hợp trong mảng của document được tìm thấy. Nếu mảng rất lớn, chi phí ghi vẫn lớn dù update là một atomic operation trên document. Không dùng array không giới hạn kích thước để lưu event log dài hạn.

### 8.3. Filtered positional operator `$[line]`

Khi cần tăng quantity ở mọi item có `sku` cụ thể:

~~~java
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

String sku = "SKU-01";
Query q = Query.query(
    Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")
        .and("items.sku").is(sku)
);

Update u = new Update()
    .inc("items.$[line].quantity", 1)
    .inc("version", 1L)
    .filterArray("line.sku", sku);

var result = template.updateFirst(q, u, OrderDocument.class);
~~~

Spring Data `Update.filterArray(identifier, expression)` chuyển điều kiện array filter xuống driver; biểu thức **không nhất thiết được mapping Java property name sang tên BSON field** theo cách một `Query` mapped thông thường làm. Nếu `@Field("product_code")` đổi tên property, điều kiện `line.sku` có thể không khớp dữ liệu thật. Hãy dùng **tên BSON thực tế** ở filter khi API yêu cầu và kiểm thử với document đã ghi.

Điều kiện `items.sku` trong query giúp chỉ nhận document có SKU, nhưng `arrayFilters` quyết định **phần tử nào** được sửa. Nếu query chỉ tìm `_id`, document có thể khớp nhưng không phần tử nào thay đổi. `matchedCount` là **số document**, không phải số phần tử đã sửa.

Nếu chỉ muốn đúng một item theo ID, nên có một `itemId` ổn định hoặc cấu trúc dữ liệu bảo đảm uniqueness, thay vì giả định SKU luôn duy nhất. Toán tử filtered positional có thể sửa **nhiều phần tử** trong cùng document nếu nhiều phần tử thỏa filter.

## 9. findAndModify: đọc và sửa trong một thao tác

Một bài toán cần **trả lại trạng thái sau khi cập nhật**:

~~~text
Đổi status NEW -> PACKING
Nếu thành công, trả lại version và updatedAt thực sự sau update.
~~~

Nếu thực hiện `updateFirst(...)` rồi `findOne(...)` bằng hai round trips, một writer khác có thể thay document giữa hai thao tác; bản đọc sau không nhất thiết là trạng thái trực tiếp do chính update đó tạo.

`findAndModify` cho phép tìm, sửa và trả document trong cùng thao tác:

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(Criteria.where("_id").is("order-91")
    .and("tenantId").is("shop-a")
    .and("status").is("NEW")
    .and("version").is(7L));

Update u = new Update()
    .set("status", "PACKING")
    .inc("version", 1L)
    .currentDate("updatedAt");

OrderDocument updated = template.findAndModify(
    q,
    u,
    FindAndModifyOptions.options()
        .returnNew(true)
        .upsert(false),
    OrderDocument.class
);

if (updated == null) {
    // Không có document thỏa toàn bộ filter.
}
~~~

`returnNew(true)` yêu cầu document **sau update**; mặc định của một số overload là trả bản **trước update**. `upsert(false)` tránh âm thầm tạo order mới khi chỉ có ý định chuyển trạng thái.

Để cập nhật “hàng đầu tiên trong queue”, có thể kết hợp sort với một filter phù hợp; nhưng phải kiểm tra tiêu chí chọn và index để tránh lấy document ngoài ý định. `findAndModify` không phải giải pháp transaction cho nhiều document hay nhiều kho dữ liệu.

### 9.1. findAndRemove khi cần lấy rồi xóa

`MongoTemplate.findAndRemove(query, Entity.class)` có thể tìm một document, trả về nội dung và xóa trong thao tác tương ứng. Nó phù hợp một số queue/work-unit đơn giản, nhưng khi triển khai queue bền và worker retry, phải thiết kế lease/visibility timeout, idempotency và khôi phục khi worker crash. **Xóa khỏi queue ngay trước khi thực hiện side effect** có thể làm mất công việc khi worker chết.

## 10. Upsert và $setOnInsert: tránh tạo trùng không mong muốn

`upsert` cho phép cập nhật nếu đã có document khớp, hoặc tạo một document mới khi không khớp. Khi cần giá trị chỉ được gán lúc tạo, dùng `setOnInsert`:

~~~java
import java.time.Instant;
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
        .and("sku").is("SKU-01")
);

Update u = new Update()
    .setOnInsert("available", 0L)
    .setOnInsert("createdAt", Instant.now())
    .currentDate("updatedAt");

UpdateResult result = template.upsert(q, u, InventoryDocument.class);

if (result.getUpsertedId() != null) {
    // Tạo document mới.
} else if (result.getMatchedCount() == 1L) {
    // Document đã có và khớp điều kiện.
}
~~~

`InventoryDocument` là mapped class đã định nghĩa trong dự án (ví dụ có tenantId, sku, available). `Instant.now()` lấy thời gian ở JVM, không giống `Update.currentDate` lấy theo server. Nếu muốn thời gian từ cùng một nguồn, hãy thiết kế nhất quán.

### 10.1. Unique index là nền tảng của upsert concurrent

Một unique index ứng viên trên MongoDB:

~~~javascript
db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "inventory_identity" }
);
~~~

Nếu hai client cùng upsert một khóa, các điều kiện để MongoDB có thể xử lý race phụ thuộc query/index và hình dạng update. Unique index phù hợp **ngăn hai document cùng khóa logic**; nhưng một client có thể nhận duplicate key exception hoặc phải đối soát dữ liệu hiện có. Không catch `DuplicateKeyException` rồi luôn trả success: có thể command khác đã tạo một record với quyết định hoặc giá trị khác.

Nếu upsert chứa `$inc`, thao tác gọi lại sau khi ACK mất có nguy cơ **tăng lặp**. `$setOnInsert` chỉ chạy khi insert, nhưng **không tự khiến toàn bộ workflow idempotent**. Nguồn gốc của tính đúng đắn là khóa nghiệp vụ, operation ID, constraint và hợp đồng ghi.

### 10.2. Khi không nên upsert

`PATCH /orders/{id}/status` thường **không được phép tạo Order mới** khi không thấy ID; nó cần trả NotFound/Conflict. Với update nhạy cảm như trừ tồn kho, upsert có thể tạo document mới không đủ thông tin và gây sai nghiệp vụ. Chỉ bật upsert khi tạo mới là một phần **được cho phép và kiểm soát** của use case.

## 11. BulkOperations: nhiều lệnh ghi, không đồng nghĩa một transaction

Khi cần cập nhật hàng nghìn document cho migration/projection, việc gọi `updateFirst` theo từng bản ghi tạo nhiều round trips. `MongoTemplate.bulkOps` giúp gom nhiều thao tác ghi thành một đợt:

~~~java
import com.mongodb.bulk.BulkWriteResult;
import org.springframework.data.mongodb.core.BulkOperations;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

BulkOperations bulk = template.bulkOps(
    BulkOperations.BulkMode.UNORDERED,
    OrderDocument.class
);

bulk.updateOne(
    Query.query(Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")),
    new Update().set("projectionVersion", 2)
);
bulk.updateOne(
    Query.query(Criteria.where("_id").is("order-92")
        .and("tenantId").is("shop-a")),
    new Update().set("projectionVersion", 2)
);

BulkWriteResult result = bulk.execute();
~~~

`BulkMode.ORDERED` và `BulkMode.UNORDERED` thể hiện cách yêu cầu server/driver xử lý thứ tự và lỗi của các write models, không phải một cam kết “cả batch hoặc không batch”. Trong một ordered bulk, một lỗi có thể làm dừng những thao tác tiếp theo theo ngữ nghĩa tương ứng; unordered bulk có thể cố xử lý những thao tác khác, và không được giả định thứ tự thực thi.

**Điểm cần lưu ý:**

- Bulk write **không tự động là transaction nguyên tử cho nhiều document**.
- Một số thao tác có thể thành công trước khi bulk gặp lỗi; cần đọc `BulkWriteResult`, thông tin write errors và biết cách retry idempotent.
- Các entity lifecycle callbacks, optimistic locking/version auto-handling và mapping có thể khác những đường `save` entity-level; không giả định bulk tự áp dụng mọi quy tắc `@Version`.
- Bulk lớn tốn RAM và có thể gây quá tải; chia thành các batch có kích thước hợp lý, checkpoint và metrics.
- Với **upsert trong bulk**, cần có unique indexes cho identity; không đánh đồng duplicate key với “đã hoàn thành đúng command”.

### 11.1. Thiết kế job bulk có thể chạy lại

Ví dụ rebuild một field tính toán cho các đơn cũ:

~~~text
Job ID + schema version
      |
      v
Đọc một batch theo key ổn định
      |
      v
Bulk update với điều kiện version/scheme
      |
      v
Ghi checkpoint sau khi xác minh kết quả
      |
      +-- còn batch? tiếp tục
      |
      v
Đối soát số lượng + checksum/biểu thức nghiệp vụ
~~~

Nếu process chết giữa batch, job chạy lại không được nhân đôi một `$inc` hoặc append event; các thay đổi dạng `set(value)` theo version cố định thường dễ replay hơn. Nhưng **idempotent set** vẫn cần kiểm tra rằng không ghi đè bản mới của giao dịch nghiệp vụ. Một filter theo `schemaVersion`, update có điều kiện hoặc migration watermark giúp định nghĩa đúng phạm vi.

Không dùng bulk để thay thế transaction nếu yêu cầu tất cả document phải đổi cùng lúc và không thể chấp nhận trạng thái dở dang.

## 12. Aggregation với MongoTemplate: thống kê ngay ở database

`MongoTemplate.aggregate` cho phép xây dựng aggregation pipeline bằng Spring Data API, giúp đẩy phép lọc/group/sort về database thay vì tải mọi `OrderDocument` lên JVM rồi thống kê.

Ví dụ đếm đơn theo status trong một tenant:

~~~java
import org.bson.Document;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.springframework.data.mongodb.core.query.Criteria;

Aggregation pipeline = Aggregation.newAggregation(
    Aggregation.match(Criteria.where("tenantId").is("shop-a")),
    Aggregation.group("status").count().as("orders"),
    Aggregation.sort(Sort.Direction.DESC, "orders")
);

AggregationResults<Document> stats = template.aggregate(
    pipeline,
    OrderDocument.class,
    Document.class
);

for (Document doc : stats.getMappedResults()) {
    System.out.println(doc.get("_id") + ": " + doc.get("orders"));
}
~~~

`group("status")` tạo group key `_id` trong output MongoDB, cùng một field `orders` là số lượng. Với API thật nên map kết quả sang projection DTO rõ kiểu và kiểm thử mapping, thay vì truyền thẳng `Document` của database ra HTTP.

### 12.1. Thứ tự các stage thay đổi chi phí

Một pipeline điển hình:

~~~text
$match theo tenant và khoảng ngày
       |
$project các field cần thiết
       |
$group theo status
       |
$sort kết quả thống kê
       |
$limit số nhóm hiển thị
~~~

`$match` sớm có thể giúp index giảm số document cần xử lý. Tuy nhiên cách MongoDB optimizer sắp xếp lại stage, dùng index, memory và disk spill phụ thuộc pipeline/phiên bản. **Không kết luận pipeline nhanh chỉ vì Java có ít dòng code**; cần đo query plan, số document examined, thời gian và memory.

Các stage như `$lookup` (join trong MongoDB), `$unwind`, `$facet` và `$group` có thể làm số bản ghi trung gian phình lớn; hãy cân nhắc đường truy cập, kích thước arrays và khi nào precompute read model tốt hơn.

### 12.2. Kết quả aggregate không còn là OrderDocument

Một `$group` trả record tổng hợp, không phải entity `OrderDocument` đầy đủ. Không gọi `template.save(...)` lên projection chỉ có `_id` và `orders` như thể đó là Order; nguy cơ ghi đè dữ liệu hoặc sai ID rất lớn.

Khi dữ liệu đầu ra là báo cáo tổng tiền, cân nhắc Decimal128/`BigDecimal`, timezone của bucket ngày, biến động dữ liệu trong lúc aggregate và yêu cầu snapshot. Một aggregation đọc qua replica trễ không nhất thiết cho con số tức thời chính xác theo nghĩa nghiệp vụ.

## 13. Streaming và memory khi kết quả lớn

`find(Query, Entity.class)` trả một List; nếu query trả hàng triệu document, đưa toàn bộ vào memory JVM có thể làm tăng GC hoặc gây `OutOfMemoryError`. `MongoTemplate.stream` cung cấp iterator đóng được để xử lý từng document:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.util.CloseableIterator;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
);
q.cursorBatchSize(500);

try (CloseableIterator<OrderDocument> cursor =
         template.stream(q, OrderDocument.class)) {
    while (cursor.hasNext()) {
        OrderDocument order = cursor.next();
        // Xử lý/ghi output theo batch nhỏ.
    }
}
~~~

Cursor phải được **đóng**, kể cả khi parse dữ liệu lỗi hoặc worker bị hủy. Batch size là gợi ý cho cách server/driver gửi dữ liệu, không phải giới hạn tổng số record. Đặt deadline, quyền truy cập, backpressure và theo dõi việc cursor sống quá lâu.

### 13.1. Streaming không thay cho phân trang có checkpoint

Một job migration kéo dài 2 giờ có thể bị mất kết nối và cursor không tiếp tục được ở đúng vị trí. Với công việc cần phục hồi, dùng **keyset/checkpoint** theo ID hoặc thời gian+ID, ghi checkpoint sau mỗi batch được xác nhận và xử lý idempotent. Đừng mặc định giữ một cursor mở suốt nhiều giờ sẽ an toàn với node failover, session timeout hoặc topology sharding.

Nếu chỉ cần “trang kế tiếp” cho người dùng, hãy dùng pagination với bound; không mở stream server dài hạn cho mỗi request HTTP mà không cân nhắc pooling.

## 14. Transaction: điều khiển nhiều document trong phạm vi MongoDB

Các update một document của MongoDB là nguyên tử, nhưng đôi khi nghiệp vụ cần hai document cùng commit, ví dụ chuyển quyền sở hữu một tài sản giữa hai bản ghi. MongoDB hỗ trợ multi-document transaction ở những deployment phù hợp; Spring Data MongoDB tích hợp qua **`MongoTransactionManager`**.

### 14.1. Khai báo MongoTransactionManager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfiguration {

    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

Ví dụ service dùng transaction:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Update;

@Service
class OrderTransferService {
    private final MongoTemplate template;

    OrderTransferService(MongoTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void transfer(String fromId, String toId) {
        var from = template.updateFirst(
            Query.query(Criteria.where("_id").is(fromId)),
            new Update().inc("balance", -1L),
            AccountDocument.class
        );
        var to = template.updateFirst(
            Query.query(Criteria.where("_id").is(toId)),
            new Update().inc("balance", 1L),
            AccountDocument.class
        );
        if (from.getMatchedCount() != 1 || to.getMatchedCount() != 1) {
            throw new IllegalStateException("Account missing");
        }
    }
}
~~~

Đây là **ví dụ về ranh giới transaction**, không phải implementation chuyển tiền an toàn: nó chưa xác minh số dư không âm, chưa kiểm tra tenant, chưa có operation ID/idempotency và chưa xử lý đầy đủ lỗi commit. Nếu triển khai nghiệp vụ tài chính, cần thêm conditional balance check, quyền truy cập, decision ledger và kiểm thử rollback/failover.

**Những giới hạn cần nhớ:**

- MongoDB multi-document transactions cần **deployment và phiên bản hỗ trợ**, session và cấu hình phù hợp; không mặc định một standalone server thử nghiệm có tất cả tính năng này.
- `@Transactional` chỉ áp dụng qua proxy/Spring transaction boundary phù hợp; gọi method nội bộ cùng class có thể không kích hoạt proxy theo cơ chế mặc định.
- Spring transaction manager chỉ bao bọc **những thao tác tham gia cùng MongoDB transaction**. Nó **không tự commit nguyên tử** với Redis, Cassandra, Neo4j, Kafka hoặc payment HTTP.
- Transaction có chi phí phối hợp, memory/lock contention và thời gian; tránh giữ transaction mở khi gọi API bên ngoài hoặc xử lý lâu.
- Một retry của transaction có thể chạy lại các lệnh bên trong; side effect như gửi email phải đặt sau commit/outbox hoặc được chống lặp.

### 14.2. Transaction rollback không sửa workflow xuyên kho

~~~text
@Transactional MongoDB
  update Order
  call payment gateway   <-- đã tác động ra ngoài MongoDB
  update Inventory
  throw error            <-- MongoDB rollback, payment có thể vẫn thành công
~~~

Thay vì gọi dịch vụ ngoài trong transaction, nên có **một nguồn quyết định có thẩm quyền** và outbox/event để consumer thực hiện side effect theo command ID ổn định; consumer cần idempotency và khả năng đối soát. Điều này không biến tất cả bước thành exactly-once tự động, nhưng giúp phục hồi và biết bên nào chịu trách nhiệm.

### 14.3. Xử lý lỗi transient và kết quả commit mơ hồ

MongoDB có các nhóm lỗi transaction cần phân biệt, ví dụ dấu hiệu `TransientTransactionError` và `UnknownTransactionCommitResult` theo semantics driver. Có tình huống nên **thực hiện lại toàn bộ transaction**, có tình huống cần **retry commit/đối soát kết quả**; không retry mù quáng toàn bộ business workflow sau khi không biết commit đã xảy ra chưa.

Không bắt mọi `DataAccessException` rồi tự chạy lại `@Transactional` vô giới hạn. Cần giới hạn attempts, deadline, idempotency và theo dõi driver có thể đã retry bên dưới. Với quyết định quan trọng, lưu operation ID/unique constraint phù hợp để tra lại sau timeout.

## 15. Khi cần đi xuống driver: MongoTemplate.execute

Một số chức năng chuyên biệt chưa được trình bày đầy đủ qua các builder ở version Spring Data đang dùng. `MongoTemplate.execute` cung cấp callback tới driver collection, nhưng cần nhận thức rằng đây là **cấp thấp hơn** và có thể không áp dụng cùng cơ chế mapping của entity classes.

~~~java
import com.mongodb.client.model.Filters;

Long countRaw = template.execute(
    "orders",
    collection -> collection.countDocuments(
        Filters.eq("tenantId", "shop-a")
    )
);
~~~

Trong callback, `collection` là `MongoCollection<Document>`/driver collection tương ứng. Tên field cần là **tên BSON thực**, không trông chờ converter tự dịch mọi property alias. Nếu thao tác phụ thuộc session/transaction/codec tùy biến, cần kiểm tra lifecycle và API tương ứng; không giữ collection hoặc callback state để dùng tùy tiện bên ngoài.

### 15.1. Khi nào không nên dùng callback driver?

Nếu `MongoTemplate.updateFirst`, `findAndModify` hoặc `aggregate` đã diễn đạt rõ nhu cầu, hãy giữ API mapped của Spring Data. Dùng callback raw cho thao tác chuyên biệt khiến code dễ bỏ qua schema converter, conventions, exception boundary hoặc metric interceptors của tầng ứng dụng. **Một đường thấp hơn không tự nhanh hơn**, và có thể khiến chi phí bảo trì tăng.

Đường native driver còn cần cân nhắc **BSON types**, mapping `@Id`/`@Field` và việc dùng đúng MongoDB session; thử nghiệm chỉ trên dữ liệu String đơn giản có thể không phát hiện lỗi với Decimal128, UUID Binary, ZonedDateTime hoặc các embedded documents.

## 16. Index, query plan và kiểm soát chi phí

`MongoTemplate` giúp viết query chính xác nhưng **không tự tạo một index tối ưu** cho mọi truy vấn. Một filter tenant/customer và sort theo thời gian trên collection vài triệu bản ghi cần xem lại cấu trúc dữ liệu và compound index thực tế.

### 16.1. Tạo index có chủ đích

MongoDB có index `_id` mặc định. Với danh sách đơn của một khách mới nhất trước:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;

String indexName = template.indexOps(OrderDocument.class)
    .ensureIndex(
        new Index()
            .on("tenantId", Sort.Direction.ASC)
            .on("customerId", Sort.Direction.ASC)
            .on("createdAt", Sort.Direction.DESC)
            .on("_id", Sort.Direction.DESC)
    );
~~~

Trong nhiều ứng dụng production, việc tạo index nên do **migration/deployment plan** điều phối thay vì mỗi instance ứng dụng tự tạo index ở startup. Cần chọn index name, theo dõi trạng thái build, đánh giá chi phí I/O và bảo đảm backward compatibility khi nhiều phiên bản ứng dụng cùng chạy.

Annotations như `@Indexed` và `@CompoundIndex` có thể khai báo index trên mapped entity, nhưng **khai báo annotation không đồng nghĩa index luôn được tạo tự động** trong mọi cấu hình Spring Data. Cần xác minh cơ chế auto index creation/index migration theo phiên bản Spring Data đang triển khai.

### 16.2. Đọc execution stats để biết truy vấn thật

Từ MongoDB shell, có thể kiểm tra truy vấn tương đương:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-12"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Quan sát `totalKeysExamined`, `totalDocsExamined`, `nReturned`, plan dùng index hay collection scan, có bước sort riêng không, và latency trong dữ liệu thực tế. Một query trả 20 document nhưng duyệt 200.000 entries vẫn có thể rất tốn tài nguyên.

Khi truy vấn phát sinh từ Spring Data mapping, **không suy từ tên Java field** rằng BSON key trên server giống hệt. Xem log command ở mức an toàn, profiler hoặc công cụ giám sát thích hợp; tránh log đầy đủ filter chứa thông tin cá nhân.

### 16.3. Những trường hợp cần cân nhắc ngoài index

| Dấu hiệu | Nguyên nhân có thể | Điều cần làm |
| --- | --- | --- |
| Nhiều `COLLSCAN` | Không có index khớp filter hoặc scan được planner đánh giá rẻ hơn | Kiểm tra query plan và tỷ lệ khớp |
| Sort chậm/memory cao | Index không hỗ trợ thứ tự, nhiều record trung gian | Chọn compound index/filter phù hợp, keyset pagination |
| Một Order có mảng item rất lớn | Document lớn, multikey index và hot aggregate | Cân nhắc tách item/event thành collection khác |
| Update latency p99 cao | Hot key, transaction contention, I/O | Đo contention, giới hạn concurrency, đổi mô hình |
| Sharded query chạm nhiều shard | Filter không hỗ trợ định tuyến theo shard key | Đánh giá shard key và targeted operations |
| Thêm index làm write chậm | Mỗi update duy trì thêm index entries | Đo tradeoff của toàn workload, loại index dư |
| Dữ liệu đọc cũ sau ghi | Read preference/concern, replica lag hoặc projection | Thiết kế freshness/causal reading, không chỉ thêm index |

### 16.4. Query object phải có giới hạn an toàn

Một endpoint filter động cần kiểm soát `limit`, range thời gian, sort fields, số toán tử `$or` và loại dữ liệu đầu vào. Một query không có giới hạn từ client có thể khiến MongoDB tốn CPU/RAM và cạnh tranh tài nguyên với các request quan trọng.

Với export/report dài hạn, cân nhắc job bất đồng bộ có checkpoint thay vì cho HTTP handler giữ một kết nối và cursor dài. Với các thao tác write/admin lớn, cần giới hạn batch size và rate để không gây write amplification đột ngột.

## 17. Phân loại lỗi, retry và hành vi API

Spring Data chuyển nhiều lỗi từ MongoDB Driver sang các subtype trong họ **`org.springframework.dao.DataAccessException`**, giúp tầng service có boundary tương đối ổn định. Nhưng không phải mọi subtype đều có nghĩa nên thử lại.

| Kết quả/tình huống | Tín hiệu thường gặp | Cách xử lý đúng |
| --- | --- | --- |
| Query hoàn tất không có document | `findOne(...) == null` | `Optional.empty()`/NotFound theo hợp đồng |
| Update filter không khớp | `matchedCount=0` | Phân loại NotFound, version conflict, status conflict |
| Unique index từ chối | `DuplicateKeyException` hoặc lỗi tương ứng | Đối soát identity/operation ID; không tự coi là success |
| `@Version` thay đổi khi save | `OptimisticLockingFailureException` trong điều kiện API hỗ trợ | Đọc lại và đánh giá business rules; bounded retry |
| Kết nối/timeout/cluster unavailable | Data access/resource/timeout error được dịch tương ứng | Trả lỗi hạ tầng hoặc trạng thái chưa xác định khi write |
| Mapping/codec không tương thích | Mapping/conversion exception | Sửa schema/serializer, không trả NotFound |
| Đọc projection chưa cập nhật | Có thể không tìm thấy trên read model | Xác định nguồn có thẩm quyền/freshness, không kết luận vội |

Không viết:

~~~java
try {
    template.updateFirst(query, update, OrderDocument.class);
} catch (Exception ignored) {
    // SAI: Database outage không có nghĩa order không tồn tại.
    return false;
}
~~~

Các lỗi cần retry phải được phân loại theo **loại thao tác và khả năng replay an toàn**. Với query chỉ đọc, retry có giới hạn thường đơn giản hơn. Với `$inc`, `$push`, upsert hoặc transaction có side effect, timeout có thể xảy ra **sau khi update đã commit**.

### 17.1. Operation ID là điều kiện của retry nghiệp vụ

Một hợp đồng:

~~~java
import java.util.UUID;

record ConfirmOrder(
    UUID operationId,
    String tenantId,
    String orderId,
    long expectedVersion
) {}

sealed interface ConfirmOutcome
    permits ConfirmOutcome.Committed,
            ConfirmOutcome.Rejected,
            ConfirmOutcome.Indeterminate {

    record Committed(UUID operationId) implements ConfirmOutcome {}
    record Rejected(String reason) implements ConfirmOutcome {}
    record Indeterminate(UUID operationId) implements ConfirmOutcome {}
}
~~~

**Có UUID chưa đủ tạo idempotency**. Backend phải có unique constraint/decision record cùng ranh giới ghi phù hợp và biết trả lại quyết định đã có khi caller retry cùng ID. Nếu một `UPDATE` tăng số lượng thành công rồi server mất response, client không được gửi một request mới với operation ID khác.

Khi cùng một operation ID được dùng với payload khác, phải có cách phát hiện và từ chối. Với dữ liệu gốc, bản ghi quyết định có thể được lưu cùng aggregate hoặc command ledger trong phạm vi transaction phù hợp; retention phải ít nhất phù hợp thời hạn retry và đối soát.

### 17.2. HTTP phản ánh kết quả trung thực

- `200 OK`/`204 No Content`: update đã xác nhận theo hợp đồng và không cần nói “chưa biết”.
- `404 Not Found`: đã xác định không có document có thể truy cập theo scope; không trả 404 cho database timeout.
- `409 Conflict`: business transition không hợp lệ; `412 Precondition Failed` nếu API dùng `If-Match`/ETag và điều kiện không còn đúng.
- `400 Bad Request`: input sai kiểu hoặc vượt giới hạn.
- `503 Service Unavailable` hoặc 5xx thích hợp khi MongoDB không sẵn sàng.
- Với **ambiguous commit**, đưa ra operation ID và đường tra cứu quyết định thay vì khẳng định sai là đã thất bại hoặc đã thành công.

Chính sách timeout/retry phải có **overall deadline**, giới hạn attempts và backoff khi thích hợp. Driver, Spring Retry và API gateway có thể đều có retry riêng; nếu không kiểm soát, số lần thử thực tế bị nhân lên, gây thêm tải trên cluster đang gặp sự cố.

## 18. Kiểm thử MongoTemplate và tính đúng đắn khi concurrency

Những điểm cần kiểm chứng không chỉ là Java code gọi đúng method, mà là **MongoDB thực sự ghi đúng BSON, đúng index và đúng điều kiện**. Mock `MongoTemplate` giúp unit test nhánh service, nhưng không đủ để chứng minh transaction/CAS/arrayFilters trên server.

### 18.1. Unit test và integration test có vai trò khác nhau

| Mức kiểm thử | Mục tiêu | Không thể thay thế |
| --- | --- | --- |
| **Unit service** | Authorization, business rules, retry classification, mapping kết quả thành domain | Query planner, BSON converter, atomic behavior |
| **`@DataMongoTest` hoặc slice test có server thật** | Mapping entity, `Query`/`Update`, converters, schema/index | Tất cả hành vi failover/cluster nếu chỉ dùng một server |
| **Testcontainers/MongoDB replica set** | Integration với server/driver tương thích, transaction, retry và concerns | Mạng đa AZ thật nếu topology không tương đương |
| **Fault injection trong staging** | Lost ACK, election, timeout, partial bulk, replica lag | Cần failure model được thiết kế và an toàn |
| **Load test** | p95/p99 read/write, lock contention, index/write amplification | Tính đúng đắn của business invariant nếu không có assertions |

Không giả định `@DataMongoTest` tự có MongoDB server embedded. Theo stack đang dùng, test có thể cần MongoDB service/Testcontainers và cấu hình kết nối riêng. Với transaction, server cần topology hỗ trợ session/multi-document transaction.

### 18.2. Ví dụ test hai người cùng cập nhật version

Đoạn ví dụ sử dụng `org.bson.Document` để giữ setup ngắn; các API Spring Data gọi vào MongoDB thực (được test fixture cấp):

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.bson.Document;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

// Seed một document trong database test cô lập trước khi chạy.
template.insert(new Document("_id", "test-order-91")
    .append("tenantId", "shop-a")
    .append("status", "NEW")
    .append("version", 7L), "orders");

CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

Callable<Long> attempt = () -> {
    start.await();
    Query q = Query.query(
        Criteria.where("_id").is("test-order-91")
            .and("tenantId").is("shop-a")
            .and("status").is("NEW")
            .and("version").is(7L)
    );
    Update u = new Update().set("status", "PAID")
        .inc("version", 1L);
    return template.updateFirst(q, u, "orders").getMatchedCount();
};

try {
    Future<Long> a = pool.submit(attempt);
    Future<Long> b = pool.submit(attempt);
    start.countDown();

    long winners = a.get() + b.get();
    if (winners != 1L) {
        throw new AssertionError("Expected exactly one CAS winner");
    }
} finally {
    pool.shutdown();
}
~~~

`MongoTemplate` thường được dùng như bean dùng chung trong application; mỗi operation có query/update object riêng nên đoạn test không chia sẻ state mutable của builder giữa hai thread. Phải chạy trong **test database cô lập** với dữ liệu seed được dọn trước/sau. Bài test chỉ chứng minh CAS theo một document với một server/topology cụ thể; không mô phỏng network partition hay timeout sau commit.

### 18.3. Bảng kiểm thử bắt buộc cho đường MongoTemplate chi tiết

| Trường hợp | Assertion quan trọng |
| --- | --- |
| `findOne` không có ID | Trả empty, không biến timeout thành empty |
| Tenant A yêu cầu order tenant B | Không đọc/sửa được order của B |
| Projection chỉ có ba field | DTO summary đúng; không save partial entity |
| Sort trùng timestamp | Thứ tự có tie-breaker ổn định, cursor không lặp/bỏ khi dữ liệu không đổi |
| Hai CAS cùng version | Chỉ một người thắng; version tăng đúng một lần |
| Upsert song song | Unique index chặn duplicate; exception được phân loại |
| Array có hai item cùng SKU | `$[line]` có thể sửa nhiều; test nêu rõ đó có phải ý định không |
| `$push` và `$addToSet` | Phân biệt cho phép trùng và không thêm trùng mới |
| `findAndModify` trả giá trị | `returnNew(true)` trả bản sau cập nhật |
| `bulkOps` lỗi giữa batch | Không giả định cả batch rollback; job có checkpoint/replay |
| Transaction rollback | Hai document cùng rollback khi exception trong transaction phù hợp |
| Lost response sau ghi | Không nhân đôi side effect; đối soát theo operation ID |
| Codec/schema cũ | Decimal128/UUID/Instant và field aliases round-trip đúng |
| Replica đọc chậm | Kiểm chứng read preference/read concern/freshness contract |

## 19. Bài tập thực hành: xây OrderCustomRepository

Giả sử ứng dụng Java dùng MongoDB là **nguồn có thẩm quyền** cho Order; Redis cache OrderView; Cassandra lưu read model lịch sử và Neo4j lưu graph Customer–Order. Cần xây `OrderCustomRepository` dựa trên `MongoTemplate`, chỉ cho phép đọc/ghi dữ liệu của tenant đã xác thực.

**Yêu cầu:**

1. Tạo `@Document("orders")` với `id`, `tenantId`, `customerId`, `status`, `version`, `createdAt` và mảng `items`. Ghi rõ BSON type của ID, timestamp, quantity và tiền.
2. Viết `findByKey(tenantId, orderId)` dùng `Query`/`Criteria`; phân biệt không tìm thấy với DataAccessException.
3. Viết `findRecentOrders(customerId, status?, cursor?, limit)` có giới hạn `limit<=100`, projection summary và sort `createdAt DESC, _id DESC`.
4. Đề xuất compound index hỗ trợ đường đọc; kiểm chứng bằng `explain("executionStats")` và giải thích vì sao `limit(20)` không bảo đảm chỉ xét 20 record.
5. Viết `changeStatus(orderId, expectedVersion, NEW -> PACKING)` có filter tenant/status/version và `Update.set`/`inc`/`currentDate` trong một thao tác.
6. Viết `increaseItemQuantity(orderId, sku)` dùng `$` hoặc `$[line]` và giải thích hành vi nếu mảng có nhiều phần tử cùng SKU.
7. Viết `findAndModify` trả Order mới sau cập nhật; chứng minh không cần query thứ hai để nhận giá trị từ chính atomic update.
8. Thiết kế `upsert` tạo Inventory default bằng `setOnInsert` và unique index; thử concurrency và kiểm tra duplicate.
9. Viết bulk migration cho field `projectionVersion`, có checkpoint và idempotency; giải thích vì sao bulk không tự là transaction.
10. Viết aggregation đếm đơn theo status và thử streaming dữ liệu lớn; đo memory và cursor lifetime.
11. Tạo một transaction cập nhật hai MongoDB documents; chỉ ra những gì `@Transactional` **không** bao phủ ở Redis, Cassandra, Neo4j và payment gateway.
12. Kiểm thử hai request cùng version, timeout sau commit, codec đổi kiểu và migration trong lúc có ghi mới.

Một lời giải tốt có **ràng buộc quyền truy cập và invariant trong query/update**, không phụ thuộc vào việc đọc một snapshot trước rồi ghi mù quáng. Cần trình bày được kết quả matched/modified/upserted, điều kiện sử dụng transaction và quy trình recovery khi commit chưa chắc chắn.

## 20. Nguyên tắc vận dụng và tài liệu tham khảo

`MongoTemplate` phù hợp khi một use case đòi hỏi **điều khiển chính xác filter, projection, sort, update, mảng, upsert, aggregation, bulk operations hoặc transaction**. Hãy dùng repository cho CRUD đủ đơn giản, dùng template cho truy vấn/ghi có hình dạng cần kiểm soát, và tách những quyết định nghiệp vụ khỏi adapter.

Khi thiết kế, ghi nhớ:

- **Đọc:** query đúng tenant/ID, lọc/sắp xếp tại server, chỉ projection những field cần dùng, phân trang có tie-breaker và giới hạn truy vấn.
- **Ghi:** điều kiện phải nằm trong chính thao tác atomic update; hiểu `matchedCount` khác `modifiedCount`, không dùng `save` partial document như PATCH.
- **Mảng:** `$` tìm phần tử đầu tiên, `$[]` sửa mọi phần tử, `$[identifier]` lọc các phần tử; tránh mảng vô hạn và field name không tin cậy.
- **Cạnh tranh:** version/CAS, unique index, operation ID và bounded retry phục vụ các invariant khác nhau; timeout sau commit không chứng minh lệnh thất bại.
- **Phân tán:** transaction MongoDB không commit cùng Redis/Cassandra/Neo4j; cache và projection cần outbox/event replay và idempotent consumers khi phù hợp.
- **Vận hành:** đọc plan, đo latency/throughput, thử failover và restore, giám sát driver/server version và kiểm chứng hành vi bằng MongoDB thật.

Tài liệu nên đối chiếu theo **phiên bản Spring Data MongoDB, Spring Boot, Java Driver và MongoDB Server** đang sử dụng:

- [Spring Data MongoDB Reference — MongoTemplate và CRUD](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html).
- [Spring Data MongoDB Reference — Query Operations](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-query-operations.html).
- [Spring Data MongoDB Reference — Aggregation Framework](https://docs.spring.io/spring-data/mongodb/reference/mongodb/aggregation-framework.html).
- [Spring Data MongoDB Reference — Transactions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html).
- [MongoDB Manual — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).
- [MongoDB Manual — Update Operators](https://www.mongodb.com/docs/manual/reference/operator/update/).

**Điều khiển chi tiết có giá trị khi nó làm rõ tính đúng đắn của câu lệnh và hậu quả của cạnh tranh**, không phải chỉ vì code có nhiều API hơn. Sử dụng `MongoTemplate` hiệu quả nghĩa là hiểu rõ **document nào được đọc, field nào được sửa, điều kiện nào bảo vệ ghi, kết quả nào đã được xác nhận và lỗi nào vẫn cần đối soát**.
