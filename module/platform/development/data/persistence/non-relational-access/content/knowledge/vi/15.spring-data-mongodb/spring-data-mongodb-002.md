# MongoRepository và phạm vi phù hợp của truy vấn suy ra từ tên phương thức

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của **Spring Data MongoDB**, `MongoRepository<T, ID>` và cách Spring phân tích tên phương thức để sinh truy vấn MongoDB (*derived query methods*).
- Viết những method đơn giản, tường minh theo thuộc tính Java: tìm theo khóa nghiệp vụ, lọc bằng/range, kiểm tra tồn tại, đếm, lấy một số kết quả đầu, sắp xếp và phân trang.
- Phân biệt **tính đúng đắn của tên method** với **khả năng tối ưu của truy vấn trên database**; dùng compound index và `explain` để kiểm chứng.
- Nhận diện giới hạn biểu đạt: nhóm điều kiện `AND/OR`, pipeline aggregation, cập nhật nguyên tử, keyset pagination, dynamic query, transaction và logic nghiệp vụ phức tạp.
- Chọn thời điểm dùng `@Query`, `MongoTemplate`, custom repository hoặc adapter chuyên biệt thay vì kéo dài tên method.
- Thiết kế repository an toàn cho **multi-tenant**, tránh đọc/ghi dữ liệu ngoài phạm vi được phép; xử lý null, Optional, projection, `Page`/`Slice` và optimistic locking.
- Kiểm thử cả **parser của Spring Data** lẫn hành vi thực tế của MongoDB bằng integration test, không chỉ mock.

## 1. Vị trí của MongoRepository trong kiến trúc truy cập NoSQL

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java có thể dùng MongoDB cho document, Redis cho key-value/cache, Cassandra cho wide-column và Neo4j cho graph. Bài học thuộc chương **Spring Data MongoDB**, tập trung vào cách viết lớp truy cập **MongoDB** bằng Spring Data.

Một ứng dụng đặt hàng có collection `orders`. Ta thường hỏi:

1. Đơn với `tenantId + orderId` có tồn tại không?
2. Đơn `SO-2026-0117` của tenant `shop-a` là đơn nào?
3. Những đơn `PAID` của tenant này, mới nhất trước, gồm những đơn nào?
4. Một khách hàng có bao nhiêu đơn trong khoảng thời gian?
5. Khi hai request cùng chuyển trạng thái đơn, làm sao không ghi đè thay đổi của nhau?

Các câu hỏi (1)–(4) có phần lớn là **truy vấn đọc tương đối ổn định**. Spring Data có thể tạo câu truy vấn từ **tên method**. Nhưng câu (5) liên quan **conditional update** và đồng thời: không nên cố “giải quyết” chỉ bằng một tên `findBy...`.

~~~mermaid
flowchart TD
    Api[Controller / Consumer] --> Service[Application service]
    Service --> Port[Order query / command port]
    Port --> Repo[Spring Data MongoRepository]
    Port --> Custom[Custom adapter / MongoTemplate]
    Repo --> Driver[MongoDB Java Driver]
    Custom --> Driver
    Driver --> DB[(MongoDB)]
~~~

`MongoRepository` giúp giảm boilerplate với các thao tác truy vấn phổ biến. Nó **không** thay thế thiết kế query pattern, schema, index, isolation, authorization hay chiến lược cache/đồng bộ với những kho khác.

## 2. Thiết lập mô hình Java và repository tối thiểu

### 2.1. Phụ thuộc

Với ứng dụng Spring Boot dùng đường truy cập **blocking/synchronous**, starter thông dụng:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb</artifactId>
</dependency>
~~~

Phiên bản thư viện do **Spring Boot dependency management** quản lý. Không trộn tùy tiện Spring Data MongoDB, MongoDB Java Driver và Spring Boot các phiên bản không tương thích. Nếu ứng dụng dùng truy cập reactive, hãy dùng starter và abstraction reactive phù hợp (`ReactiveMongoRepository`), không giả định `MongoRepository` blocking sẽ trở thành non-blocking.

Ví dụ cấu hình kết nối phát triển:

~~~yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
~~~

Không hard-code mật khẩu/URI production trong source, log hoặc tài liệu triển khai. Quản lý credentials bằng secret manager, phân quyền tài khoản MongoDB tối thiểu và cấu hình timeout phù hợp.

### 2.2. Document entity

Một mô hình minh họa Java 17:

~~~java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;

    private String tenantId;
    private String orderNoCanonical;
    private String customerId;
    private OrderStatus status;
    private Instant createdAt;
    private long totalAmountMinor;
    private boolean deleted;

    @Version
    private Long version;

    protected OrderDocument() {
        // Dành cho cơ chế mapping.
    }

    public OrderDocument(
            String id, String tenantId,
            String orderNoCanonical, String customerId,
            OrderStatus status, Instant createdAt,
            long totalAmountMinor) {
        this.id = id;
        this.tenantId = tenantId;
        this.orderNoCanonical = orderNoCanonical;
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
        this.totalAmountMinor = totalAmountMinor;
        this.deleted = false;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderNoCanonical() {
        return orderNoCanonical;
    }
    public String getCustomerId() { return customerId; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public long getTotalAmountMinor() {
        return totalAmountMinor;
    }
    public boolean isDeleted() { return deleted; }
    public Long getVersion() { return version; }

    public void changeStatus(OrderStatus nextStatus) {
        this.status = nextStatus;
    }
}
~~~

Ví dụ dùng `_id` lưu dạng string như `"o-117"`, `createdAt` kiểu `Instant`, tiền lưu bằng **đơn vị nhỏ nhất** thay vì `double`. Với ID string trông giống ObjectId 24 ký tự hex, Spring Data có các quy tắc chuyển kiểu ID; cần kiểm tra mapping hoặc dùng `@MongoId(FieldType.STRING)` khi yêu cầu giữ BSON string chính xác.

`@Version` được dùng để hỗ trợ **optimistic locking** trong các thao tác mapping thích hợp của Spring Data. Nó **không** có nghĩa mọi lệnh cập nhật thủ công hoặc mọi hệ lưu trữ bên ngoài MongoDB tự động được kiểm tra version.

### 2.3. Kế thừa MongoRepository

~~~java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {
}
~~~

Từ `MongoRepository<OrderDocument, String>`, ta có các thao tác quen thuộc như:

| API | Mục đích | Cảnh báo |
| --- | --- | --- |
| `findById(id)` | Tra theo ID | Không tự ràng buộc `tenantId` |
| `findAll()` | Đọc tất cả document | Nguy hiểm với collection lớn hoặc đa tenant |
| `save(entity)` | Lưu thực thể mới hoặc đã có ID | Có semantics thay nội dung entity, cần xét version và dữ liệu bị bỏ sót |
| `deleteById(id)` | Xóa theo ID | Không tự kiểm tra tenant/quyền nghiệp vụ |
| `existsById(id)` | Kiểm tra tồn tại theo ID | Không chứng minh caller được quyền xem/sửa |
| `count()` | Đếm toàn collection | Không phải số lượng theo tenant |

**Quyền sử dụng một method trong code không đồng nghĩa method đó an toàn cho một API multi-tenant.** Nếu controller gọi `repository.findById(userSuppliedId)` mà không kiểm tra tenant, ứng dụng có thể làm lộ tài nguyên tenant khác.

## 3. Spring Data suy ra query từ tên method như thế nào?

### 3.1. Ý tưởng: subject và predicate

Một method:

~~~java
List<OrderDocument>
findByTenantIdAndStatus(
        String tenantId, OrderStatus status);
~~~

được Spring Data phân tích thành:

~~~text
findBy   TenantId   And   Status
^        ^                ^
subject  property         property
~~~

Trong mô hình trên, query MongoDB mang ý nghĩa:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

Các trường trong tên method là **thuộc tính của Java entity**, không nhất thiết trùng 100% với tên lưu trong BSON. Nếu có:

~~~java
@org.springframework.data.mongodb.core.mapping.Field("order_no")
private String orderNoCanonical;
~~~

thì tên method vẫn là `findByOrderNoCanonical(...)`. Spring Data mapping chuyển **property Java** sang field MongoDB `order_no`; không viết `findByOrder_no(...)` chỉ vì tên BSON có dấu gạch dưới.

### 3.2. Derived query được tạo và kiểm tra khi nào?

Spring Data tạo repository proxy và phân tích query method khi khởi tạo repository theo chế độ bootstrap/cấu hình. Khi tên property không tồn tại hoặc cấu trúc không hợp lệ, ứng dụng thường gặp lỗi tạo bean/query thay vì có một truy vấn đúng “ngẫu nhiên”.

Một cái tên **hợp cú pháp** vẫn có thể tạo query chậm hoặc sai logic nghiệp vụ. Spring chỉ giúp ánh xạ cú pháp; nó không biết rằng `status` phải chuyển theo state machine hay `tenantId` phải lấy từ principal đã xác thực.

### 3.3. Các method ví dụ

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {

    Optional<OrderDocument> findByTenantIdAndId(
            String tenantId, String id);

    Optional<OrderDocument> findByTenantIdAndOrderNoCanonical(
            String tenantId, String orderNoCanonical);

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, OrderStatus status);

    List<OrderDocument>
    findTop10ByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
            String tenantId, OrderStatus status);

    List<OrderDocument>
    findByTenantIdAndCreatedAtGreaterThanEqualAndCreatedAtLessThan(
            String tenantId, Instant fromInclusive,
            Instant untilExclusive);

    boolean existsByTenantIdAndOrderNoCanonical(
            String tenantId, String orderNoCanonical);

    long countByTenantIdAndStatus(
            String tenantId, OrderStatus status);
}
~~~

Hợp đồng mong muốn:

- `findByTenantIdAndId`: tra theo cả ID và tenant, tránh dùng `findById` trực tiếp từ request.
- `findByTenantIdAndOrderNoCanonical`: đơn theo mã nghiệp vụ. **`Optional` không bảo đảm uniqueness**; nên tạo unique compound index tại database.
- `findTop10By...OrderBy...`: giới hạn tối đa 10, sort mới nhất rồi ID tăng dần để có thứ tự xác định khi timestamps trùng.
- `findBy...GreaterThanEqual...LessThan`: diễn đạt rõ khoảng thời gian **`[fromInclusive, untilExclusive)`**, hữu ích với phân vùng ngày/tháng.
- `existsBy...`: chỉ là một lần kiểm tra tồn tại, **không tự bảo vệ** khỏi request cạnh tranh giữa kiểm tra và tạo mới.
- `countBy...`: đếm theo filter tương ứng, có chi phí truy vấn/đếm; không thay thế index hoặc bảng tổng hợp khi lượng dữ liệu lớn.

Đối với danh sách nhiều phần tử, luôn cân nhắc giới hạn kích thước. `List<OrderDocument> findByTenantIdAndStatus(...)` ở trên dùng để **giải thích cú pháp**, không nên dùng không giới hạn cho endpoint production có hàng triệu đơn.

## 4. Bộ từ khóa thường dùng và cách đọc tên

### 4.1. Equality, so sánh và tập giá trị

| Mẫu method | Điều kiện biểu đạt | Ghi chú |
| --- | --- | --- |
| `findByTenantId` | `tenantId = ?` | Equality |
| `findByTenantIdAndStatus` | Hai equality cùng đúng | Tránh thiếu tenant |
| `findByStatusIn` | Status thuộc tập truyền vào | Tập lớn gây query lớn; giới hạn input |
| `findByCreatedAtGreaterThan` | `createdAt > ?` | Dùng range có điều kiện |
| `findByCreatedAtGreaterThanEqual` | `createdAt >= ?` | Ranh giới bao gồm |
| `findByCreatedAtLessThan` | `createdAt < ?` | Ranh giới loại trừ |
| `findByTotalAmountMinorBetween` | Giá trị nằm giữa hai mốc theo parser hỗ trợ | Muốn kiểm soát biên cụ thể, ưu tiên toán tử rõ |
| `findByCustomerIdIsNull` | So khớp null theo mapping/query | MongoDB có semantics null/missing cần xem riêng |
| `findByCustomerIdIsNotNull` | Truy vấn giá trị không null theo semantics được sinh | Không tự suy rằng có field hợp lệ theo schema |

Không thể suy ra một query “đúng nghiệp vụ” chỉ từ tên keyword. Ví dụ `Between` hoặc `IsNull` có semantics cụ thể theo Spring Data và MongoDB; cần kiểm tra BSON query/fixture, nhất là khi sản phẩm yêu cầu biên thời gian hoặc phân biệt **field thiếu** với **field lưu null**.

### 4.2. Boolean và trạng thái xóa

Với `boolean deleted`:

~~~java
List<OrderDocument> findByTenantIdAndDeletedFalse(
        String tenantId);

List<OrderDocument>
findByTenantIdAndDeletedFalseAndStatus(
        String tenantId, OrderStatus status);
~~~

Ở đây `DeletedFalse` thường sinh điều kiện field `deleted` bằng `false`. Nếu dữ liệu legacy **thiếu field `deleted`**, nó không nhất thiết được chọn như trường false; phải có quy tắc migration hoặc query rõ ràng cho dữ liệu cũ.

Đừng dùng method `findByTenantIdAndStatus(...)` trong API “chỉ xem đơn đang hoạt động” nếu code đó không lọc xóa logic. Có thể đặt một **query port riêng** hoặc view repo/adapter để giảm rủi ro quên predicate.

### 4.3. Sắp xếp trong tên method

~~~java
List<OrderDocument>
findByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
        String tenantId, OrderStatus status);
~~~

Phần `OrderByCreatedAtDescIdAsc` diễn đạt thứ tự tĩnh:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

`IdAsc` trong ví dụ trỏ tới Java property `id`, ánh xạ sang `_id`. Tie-breaker ID duy nhất giúp thứ tự ổn định đối với dữ liệu không đổi.

Nhược điểm: nếu API có nhiều chế độ sort khác nhau, thêm một method với tên dài cho **mỗi tổ hợp sort** sẽ khó bảo trì. Khi đó `Pageable`/`Sort` với whitelist hoặc `MongoTemplate` có thể phù hợp hơn.

### 4.4. `Top`/`First` và uniqueness

~~~java
Optional<OrderDocument>
findFirstByTenantIdAndOrderNoCanonical(
        String tenantId, String orderNoCanonical);
~~~

`First` chỉ nói kết quả tối đa một; nó **không bảo vệ uniqueness**. Nếu có hai document trùng mã, ứng dụng có thể âm thầm chọn một thay vì phát hiện dữ liệu sai. Khi bất biến yêu cầu mã đơn duy nhất trong tenant, **database unique compound index** phải là lớp bảo vệ thực tế.

Tương tự, `findTop10...` giới hạn kết quả nhưng không bảo đảm query rẻ nếu MongoDB phải scan và sort số lượng document rất lớn do thiếu index.

### 4.5. Text, contains và ignore case

Có thể gặp những method như:

~~~java
List<OrderDocument> findByTenantIdAndCustomerIdContaining(
        String tenantId, String fragment);
~~~

Nhưng **truy vấn substring/regex và case-insensitive search** trên chuỗi có thể không tận dụng B-tree index hiệu quả, nhất là khi pattern không có tiền tố cố định. Đây là ví dụ cho thấy **method hợp lệ không đồng nghĩa query tối ưu**.

Nếu yêu cầu là tìm kiếm tự do, relevance ranking, từ đồng nghĩa hoặc tiếng Việt có tách từ, cân nhắc **text/search index chuyên biệt** thay vì nối thêm nhiều `ContainingIgnoreCase` vào một method name. Cần kiểm tra collation, escape input và query plan của giải pháp được chọn.

## 5. Khi tên method bắt đầu gây hiểu nhầm

### 5.1. AND/OR và phạm vi tenant

Giả sử yêu cầu nghiệp vụ:

> Trong một tenant, tìm đơn có trạng thái `PAID` **hoặc** thuộc khách hàng `c-21`.

Logic đúng:

\[
tenantId = T \;\land\; (status = PAID \;\lor\; customerId = C)
\]

Một method nhìn có vẻ hợp lý nhưng **nguy hiểm**:

~~~java
List<OrderDocument>
findByTenantIdAndStatusOrCustomerId(
        String tenantId,
        OrderStatus status,
        String customerId);
~~~

Cách tên method mô tả điều kiện có thể được hiểu như:

~~~text
(tenantId = T AND status = PAID)
OR
(customerId = C)
~~~

Nhánh `customerId = C` **không còn bị ràng buộc tenant**. Đây không chỉ là vấn đề dễ đọc: ở hệ đa tenant, nó có thể làm lộ dữ liệu.

Đừng kéo dài tên để cố tự biểu diễn dấu ngoặc tùy ý. Dùng `@Query`, `Criteria` hoặc tách trường hợp nghiệp vụ thành các truy vấn có scope rõ ràng.

### 5.2. `@Query` cho biểu thức nhóm điều kiện

~~~java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;

interface ScopedOrderSearchRepository
        extends MongoRepository<OrderDocument, String> {

    @Query("""
        {
          'tenantId': ?0,
          '$or': [
            { 'status': ?1 },
            { 'customerId': ?2 }
          ]
        }
        """)
    List<OrderDocument> findInTenantByStatusOrCustomer(
            String tenantId,
            OrderStatus status,
            String customerId);
}
~~~

`?0`, `?1`, `?2` là binding tham số theo vị trí qua Spring Data, không phải ghép chuỗi dữ liệu người dùng trực tiếp vào query. Với query phức tạp, hãy test cả điều kiện **nhánh OR** và tenant không được vượt scope.

Tuy vậy, `@Query` là **query tĩnh**. Nếu có hàng chục filter tùy chọn, mỗi trường có quy tắc riêng và sort động, một chuỗi JSON lớn có thể cũng khó bảo trì như tên method.

### 5.3. Vì sao derived method không biểu diễn mọi thứ?

| Bài toán | Derived method có phù hợp không? | Phương án nên cân nhắc |
| --- | --- | --- |
| `tenantId + orderNo` equality | Rất phù hợp | `findByTenantIdAndOrderNoCanonical` |
| Một vài điều kiện AND cố định | Phù hợp | Derived method + test |
| Range đơn giản và sort phổ biến | Thường phù hợp | Derived + Pageable/Sort/index |
| Nhóm OR lồng AND, tenant phức tạp | Dễ sai và dài | `@Query`, `Criteria` |
| Rất nhiều filter tùy chọn | Tên method nổ tổ hợp | `MongoTemplate`/query builder |
| Aggregation: group, sum, lookup, facet | Không phải thế mạnh derived | `@Aggregation`/MongoTemplate |
| Keyset với nhiều chiều sort hỗn hợp | Khó hoặc không gọn | `Criteria` với `$or` |
| Atomic `$inc`, `$set`, `$unset` có điều kiện | Tìm dữ liệu trước không thay ghi nguyên tử | `MongoTemplate.updateFirst`/driver |
| Bulk write và update pipeline | Không phù hợp | `MongoTemplate`/driver |
| Transaction nhiều document | Không được tạo chỉ bằng method find | Transaction API/manager có cấu hình |
| Search relevance, text score, vector | Query chuyên biệt | Search API/index, pipeline phù hợp |
| Custom collation/hint/explain | Nhiều giới hạn | Template/driver và đo plan |

**Nguyên tắc chọn abstraction:** dùng thứ **đơn giản nhất vẫn thể hiện rõ toàn bộ ý định, an toàn và có thể kiểm thử**. Không vì “repository tiện” mà kéo một use case qua nhiều vòng find rồi save khi database có thể xử lý atomically bằng một lệnh.

## 6. Projection, Pageable, Page và Slice

### 6.1. Đừng trả cả document khi màn hình chỉ cần vài field

Document có thể chứa địa chỉ giao hàng, ghi chú nội bộ hoặc thông tin nhạy cảm. Một API danh sách chỉ cần `id`, `orderNoCanonical`, `createdAt`, `totalAmountMinor`.

Spring Data hỗ trợ **interface-based projection**:

~~~java
import java.time.Instant;

interface OrderSummaryView {
    String getId();
    String getOrderNoCanonical();
    Instant getCreatedAt();
    long getTotalAmountMinor();
}
~~~

Repository có thể khai báo:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

interface OrderListRepository
        extends MongoRepository<OrderDocument, String> {

    Slice<OrderSummaryView> findByTenantIdAndDeletedFalseAndStatus(
            String tenantId, OrderStatus status, Pageable pageable);
}
~~~

Projection hạn chế dữ liệu mà repository **đưa ra interface** và trong nhiều tình huống có thể giảm các field MongoDB cần truy xuất. Nhưng việc database fetch bao nhiêu field phụ thuộc loại projection (closed/open, nested, expression), mapping và phiên bản framework; cần xem query thực và `explain` trước khi tuyên bố “đã thành covered query”.

Đối với API public, việc định nghĩa `OrderSummaryView` **không thay thế** việc map sang response DTO và kiểm soát tenant/authorization. Một open projection dùng biểu thức hoặc nested mapping có thể yêu cầu đọc nhiều dữ liệu hơn dự kiến.

### 6.2. Pageable cho sort và limit động

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

Pageable requestPage = PageRequest.of(
        0, 20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")));

Slice<OrderSummaryView> page =
        orderListRepository
            .findByTenantIdAndDeletedFalseAndStatus(
                    tenantId, OrderStatus.PAID, requestPage);
~~~

`PageRequest.of(0, 20, ...)` có **số trang bắt đầu từ 0**. `Sort` sử dụng tên thuộc tính Java (`id`, `createdAt`), và Spring Data ánh xạ sang BSON `_id`/field tương ứng.

Không cho caller tự gửi tùy ý chuỗi field sort mà backend dùng trực tiếp. Nên whitelist `createdAt`, `id`, hoặc các sort mode đã được thiết kế index; tránh để một request gây sort trên field không có index hoặc không được phép công bố.

### 6.3. `Page` hay `Slice`?

| Kiểu | Có gì hữu ích | Đánh đổi |
| --- | --- | --- |
| `List<T>` | Dễ dùng, không có metadata phân trang | Không biết còn trang; dễ đọc không giới hạn nếu không áp limit |
| `Page<T>` | Nội dung, tổng phần tử/trang theo semantics paging | Thường cần count query/chi phí tính tổng; kết quả có thể thay đổi giữa query count và query content |
| `Slice<T>` | Nội dung và chỉ dấu có trang tiếp theo | Không có tổng số trang; thích hợp “Load more” |
| Truy vấn cursor/keyset tùy chỉnh | Đi tiếp theo sort key, tránh offset sâu | Phải tự thiết kế cursor và consistency contract |

Một API “xem thêm” thường chỉ cần `Slice`. Nếu UI yêu cầu số trang và tổng số kết quả, cân nhắc `Page` và chi phí count. `Pageable` truyền thống chủ yếu biểu diễn **offset/page number**; đừng nhầm nó với keyset pagination chỉ vì có sort ổn định.

### 6.4. `Pageable` không bảo đảm dữ liệu bất biến

Giữa hai request:

~~~text
Page 0: A, B, C
Một đơn mới X được chèn lên đầu
Page 1 bằng offset: C, D, E
~~~

Item `C` có thể xuất hiện trùng do **dịch vị trí**. Dù `Page` và `Slice` có metadata tốt, chúng không tự cung cấp một snapshot MongoDB chung xuyên các HTTP request.

Khi danh sách dài, thay đổi liên tục và cần đi tuần tự, hãy xét **keyset pagination**. Phần này thường vượt khỏi phạm vi một derived method ngắn.

## 7. Thiết kế index: parser không làm thay query planner

### 7.1. Index ghép cho một mẫu truy vấn

Query:

~~~java
Slice<OrderSummaryView>
findByTenantIdAndDeletedFalseAndStatus(
        String tenantId, OrderStatus status, Pageable pageable);
~~~

với sort `createdAt DESC, id ASC`, sẽ phù hợp với một index ứng viên:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    deleted: 1,
    status: 1,
    createdAt: -1,
    _id: 1
  },
  { name: "orders_tenant_active_status_created_id" }
);
~~~

`tenantId`, `deleted`, `status` là các equality filter; `createdAt` và `_id` phục vụ thứ tự. Quy tắc equality–sort–range hữu ích nhưng không thay phân tích độ chọn lọc và thống kê dữ liệu.

Một tên method gọn không có nghĩa backend tự tạo index tương ứng. Thiếu index, truy vấn có thể phải **collection scan** hoặc sort nhiều document trước khi lấy page nhỏ.

### 7.2. Unique index cho khóa nghiệp vụ

Nếu mỗi tenant không được có hai đơn cùng `orderNoCanonical`:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { name: "ux_tenant_order_number", unique: true }
);
~~~

`existsByTenantIdAndOrderNoCanonical(...)` **không thay thế** unique index. Hai request có thể đồng thời `exists=false` rồi cùng `save`; database phải bảo vệ invariant tại bước insert/update.

Cũng có thể khai báo `@CompoundIndex` ở entity, nhưng việc tự tạo index từ annotation còn phụ thuộc cấu hình (auto-index creation không nên được coi là luôn bật) và lifecycle triển khai. Với production nên quản lý migration/index rollout có kế hoạch, kiểm tra dữ liệu trùng và kiểm thử index tồn tại trước khi mở traffic.

### 7.3. Đo bằng `explain`, không suy đoán

Một truy vấn tương đương trong mongosh:

~~~javascript
db.orders.find(
  {
    tenantId: "shop-a",
    deleted: false,
    status: "PAID"
  },
  {
    _id: 1,
    orderNoCanonical: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
).sort({
  createdAt: -1, _id: 1
}).limit(20).explain("executionStats");
~~~

Hãy xem:

- `winningPlan` và index được chọn.
- `totalKeysExamined`, `totalDocsExamined`, `nReturned`.
- Có stage sort hoặc fetch ngoài dự kiến không.
- Kết quả với tenant có nhiều dữ liệu, status phổ biến và trang sâu.
- Latency p50/p95/p99 **của cả API**, không chỉ `executionTimeMillis` của một lần explain.

`IXSCAN` không tự có nghĩa nhanh; một index scan quét hàng trăm nghìn keys để trả 20 document vẫn là tín hiệu phải điều tra. Nếu query có nhiều điều kiện OR hay dùng regex, phải đo plan riêng.

### 7.4. Index không tự xử lý sharding

Trong cluster sharded, query có thể phải gửi đến nhiều shard nếu filter không giúp target đúng shard key. Một compound secondary index vẫn có thể tăng tốc xử lý **tại từng shard**, nhưng không tự bảo đảm chỉ có một shard tham gia.

Chọn shard key, index và query pattern là các quyết định liên quan nhưng khác nhau. Phải đo **routing, scan và merge** khi triển khai phân tán.

## 8. Khi nào dùng @Query?

`@Query` phù hợp khi cấu trúc query **tĩnh và có biểu thức** mà tên method không thể diễn đạt gọn.

### 8.1. Gom AND/OR có chủ đích

~~~java
@Query("""
    {
      'tenantId': ?0,
      'deleted': false,
      '$or': [
        { 'status': ?1 },
        { 'customerId': ?2 }
      ]
    }
    """)
List<OrderDocument> findActiveInTenantMatchingStatusOrCustomer(
        String tenantId, OrderStatus status, String customerId);
~~~

Lưu ý `@Query` vẫn có thể tạo một method **trả danh sách không giới hạn**. Khi đưa vào production, bổ sung `Pageable`, query limit hoặc chính sách giới hạn kết quả phù hợp.

### 8.2. Chỉ chọn một số trường bằng `fields`

~~~java
@Query(
    value = "{ 'tenantId': ?0, 'status': ?1 }",
    fields = "{ '_id': 1, 'orderNoCanonical': 1, 'createdAt': 1 }"
)
List<OrderDocument> findLightweightOrders(
        String tenantId, OrderStatus status);
~~~

Điều **nguy hiểm** ở ví dụ này là kết quả được map thành `OrderDocument` dù chỉ có vài field. Các field không được load có thể nhận giá trị `null`/mặc định. Nếu đem những object **chỉ chứa một phần dữ liệu** đó đi `save`, ứng dụng có nguy cơ **ghi đè hoặc làm mất dữ liệu**.

Trong code production, ưu tiên một projection DTO/interface thích hợp hoặc đọc bằng `MongoTemplate` vào kiểu chuyên dùng, không tái sử dụng partial entity như aggregate đầy đủ.

### 8.3. Đừng biến @Query thành SQL string concatenation

Không nên:

~~~java
// Phản ví dụ: tự ghép query từ input không được kiểm soát.
String query = "{ 'tenantId': '" + userInput + "' }";
~~~

Dùng binding tham số và whitelist field/operator. Với dynamic query có nhiều điều kiện tùy chọn, `MongoTemplate` và `Criteria` giúp dựng BSON có cấu trúc; nhưng vẫn phải hạn chế trường được phép lọc và giới hạn chi phí truy vấn.

### 8.4. Aggregation không phải chỉ là find nhiều điều kiện

Yêu cầu “tổng số tiền theo khách hàng trong từng tháng, chỉ lấy top 10” cần `$match`, `$group`, `$sort`, `$limit` và đôi khi `$lookup`. Đây không còn là một derived `findBy...` thông thường.

Spring Data cung cấp các lựa chọn như `@Aggregation`, `Aggregation` qua `MongoTemplate`, hoặc dùng driver khi cần khả năng đặc thù. Quyết định dựa trên khả năng đọc hiểu, kiểm thử và điều kiện hiệu năng, không dựa vào số ký tự của một annotation.

## 9. Khi nào dùng MongoTemplate và custom repository?

### 9.1. Dynamic filter có cấu trúc

Giả sử API có các filter tùy chọn:

~~~text
tenantId: bắt buộc, lấy từ security context
status: tùy chọn
customerId: tùy chọn
createdAtFrom: tùy chọn
createdAtUntil: tùy chọn
maxTotalAmountMinor: tùy chọn
sort: một trong các mode được hỗ trợ
pageSize: có hard cap
~~~

Không nên tạo một derived method riêng cho từng tập con của sáu filter. Dùng `MongoTemplate`:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;

record OrderFilters(
        String tenantId,
        OrderStatus status,
        String customerId,
        Instant fromInclusive,
        Instant untilExclusive) {}

final class MongoOrderSearchAdapter {
    private final MongoTemplate mongo;

    MongoOrderSearchAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    List<OrderDocument> search(OrderFilters f, int limit) {
        if (f.tenantId() == null || f.tenantId().isBlank()) {
            throw new IllegalArgumentException("Tenant required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Limit 1..100");
        }

        Criteria c = Criteria.where("tenantId")
                .is(f.tenantId())
                .and("deleted").is(false);

        if (f.status() != null) {
            c.and("status").is(f.status());
        }
        if (f.customerId() != null) {
            c.and("customerId").is(f.customerId());
        }
        if (f.fromInclusive() != null
                || f.untilExclusive() != null) {
            Criteria range = c.and("createdAt");
            if (f.fromInclusive() != null) {
                range.gte(f.fromInclusive());
            }
            if (f.untilExclusive() != null) {
                range.lt(f.untilExclusive());
            }
        }

        Query query = Query.query(c)
                .with(Sort.by(
                        Sort.Order.desc("createdAt"),
                        Sort.Order.asc("id")))
                .limit(limit);

        return mongo.find(query, OrderDocument.class);
    }
}
~~~

Ở code này, `tenantId` và `deleted=false` **luôn** nằm trong query; các filter tùy chọn chỉ làm hẹp thêm kết quả. Không được lấy `tenantId` từ raw request khi chưa xác thực, hoặc cho client truyền tên property tùy ý để tránh query ngoài hợp đồng.

### 9.2. Keyset/seek pagination không gọn với derived method

Với sort:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

Đứng sau cursor `(createdAt=T, _id=I)` nghĩa là:

\[
(createdAt < T)
\;\lor\;
(createdAt = T \land \_id > I)
\]

Kết hợp **tenant AND status AND OR nhóm** là một ví dụ điển hình mà `Criteria` dễ đọc hơn tên method.

~~~java
import java.time.Instant;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

record SeekCursor(Instant createdAt, String id) {}

static Query buildSeekQuery(
        String tenantId, OrderStatus status,
        SeekCursor after, int limit) {

    if (tenantId == null || tenantId.isBlank()
            || status == null || limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid query");
    }

    Criteria scope = Criteria.where("tenantId").is(tenantId)
            .and("deleted").is(false)
            .and("status").is(status);

    Criteria c = scope;
    if (after != null) {
        Criteria afterPoint = new Criteria().orOperator(
                Criteria.where("createdAt").lt(after.createdAt()),
                new Criteria().andOperator(
                        Criteria.where("createdAt").is(after.createdAt()),
                        Criteria.where("id").gt(after.id())));
        c = new Criteria().andOperator(scope, afterPoint);
    }

    return Query.query(c)
            .with(Sort.by(
                    Sort.Order.desc("createdAt"),
                    Sort.Order.asc("id")))
            .limit(limit + 1);
}
~~~

Trong `Query` mapping theo `OrderDocument`, Java property `id` được ánh xạ sang BSON `_id`. Nếu dùng `MongoTemplate` với `Document.class` thuần, hãy kiểm tra field thực tế và dùng `_id` khi thích hợp. Ở đây giả định ID được lưu nhất quán là string và `createdAt` là BSON Date.

Query đọc **`limit+1`** để biết có thêm trang; trả tối đa `limit` và tạo cursor từ **item cuối đã trả**, không phải phần tử sentinel. Cursor nên gắn với tenant, status, sort mode, thời gian và được ký hoặc lưu server-side để ngăn sửa đổi.

**Lưu ý quan trọng:** keyset tốt hơn offset sâu cho các danh sách dài có thứ tự, nhưng **không tạo snapshot** giữa các request. Document thay đổi sort key hoặc status có thể di chuyển vị trí; ứng dụng cần định nghĩa rõ mức nhất quán mong muốn.

### 9.3. Update nguyên tử phải đưa điều kiện vào câu lệnh ghi

Để chuyển `NEW -> PAID` chỉ khi version đang là 7:

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class MongoOrderUpdateAdapter {
    private final MongoTemplate mongo;

    MongoOrderUpdateAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    boolean markPaid(
            String tenantId, String orderId,
            long expectedVersion) {

        Query filter = Query.query(
                Criteria.where("id").is(orderId)
                        .and("tenantId").is(tenantId)
                        .and("status").is(OrderStatus.NEW)
                        .and("version").is(expectedVersion));

        Update update = new Update()
                .set("status", OrderStatus.PAID)
                .inc("version", 1L);

        UpdateResult result = mongo.updateFirst(
                filter, update, OrderDocument.class);
        return result.getMatchedCount() == 1;
    }
}
~~~

Đây là **một update nguyên tử trên một document**. Tình huống hai request cùng expectedVersion: chỉ request có filter còn khớp mới cập nhật.

`false` không đủ để nói “đơn không tồn tại”: có thể sai tenant, đã chuyển trạng thái hoặc version cũ. Application service phải phân loại theo security và hợp đồng HTTP. Với lệnh tự xây `Update`, khi đã **tăng version tường minh**, không được vô tình tăng lần thứ hai; phải hiểu mapping/version behavior của phiên bản Spring Data đang dùng. Cũng cần phân loại timeout sau write là kết quả có thể chưa rõ, không tự retry mù quáng.

### 9.4. Custom repository fragment

Khi application muốn một interface nghiệp vụ rõ ràng nhưng implementation dùng Template, có thể tách một **repository fragment**:

~~~java
interface OrderAdvancedQueries {
    // Được ứng dụng chọn gọi khi query vượt khỏi derived methods.
    OrderPageSlice seekPaidOrders(
            String tenantId, SeekCursor after, int pageSize);
}

interface OrderRepository extends
        MongoRepository<OrderDocument, String>,
        OrderAdvancedQueries {
    // Các derived method đơn giản ở đây.
}
~~~

Trong implementation, dùng convention `OrderAdvancedQueriesImpl` hoặc cấu hình repository fragment tương ứng theo phiên bản Spring Data. Không ném một chuỗi raw `Query`/`Criteria` qua application service nếu muốn giữ ranh giới domain; port nên mô tả **ý định truy vấn**, adapter chịu trách nhiệm cách thực hiện.

`OrderPageSlice` trong ví dụ là **kiểu kết quả của ứng dụng** cần được định nghĩa (items, nextCursor, hasMore); đây là interface thiết kế, không phải một class có sẵn trong Spring Data.

## 10. `save`, `@Version` và giới hạn của repository khi ghi

### 10.1. `save` không đồng nghĩa PATCH từng field

Ví dụ hai request đọc cùng một `OrderDocument`:

~~~text
A đọc version=7, muốn sửa note.
B đọc version=7, muốn đổi status.
A save(entity snapshot)
B save(entity snapshot)
~~~

Nếu save thay thế document theo snapshot cũ và không có concurrency control, một thay đổi có thể bị ghi đè. `save` trên mapped entity **không có nghĩa** chỉ cập nhật field mà UI vừa sửa.

Spring Data MongoDB có thể dùng **optimistic locking** với `@Version`:

~~~java
@Version
private Long version;
~~~

Khi Spring Data save một entity có version không còn khớp, nó có thể ném `OptimisticLockingFailureException` thay vì âm thầm ghi đè. Yêu cầu thao tác ghi có **acknowledged write concern** để nhận biết kết quả. Cơ chế và đường code cụ thể phải được kiểm tra bằng integration test ở phiên bản Spring Data/MongoDB triển khai.

### 10.2. Code ứng dụng khi optimistic conflict

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

enum UpdateStatusOutcome {
    APPLIED, CONFLICT
}

UpdateStatusOutcome changeStatusWithLoadedEntity(
        OrderDocument order,
        OrderStatus nextStatus,
        OrderRepository repository) {

    order.changeStatus(nextStatus);
    try {
        repository.save(order);
        return UpdateStatusOutcome.APPLIED;
    } catch (OptimisticLockingFailureException ex) {
        return UpdateStatusOutcome.CONFLICT;
    }
}
~~~

Đây là ví dụ **đơn giản hóa** cách xử lý một optimistic conflict khi save entity đã có. Application còn cần kiểm tra trạng thái chuyển đổi, quyền sửa, ID và tenant, missing entity, timeout hoặc error khác. Không dùng catch tất cả `DataAccessException` rồi báo `CONFLICT`: lỗi kết nối và lỗi mapping không phải xung đột version.

**Khi nào không dùng save?** Khi yêu cầu là `$inc` bộ đếm, `$unset` field, cập nhật chỉ vài field, CAS trên trạng thái cũ hoặc update nhiều document, `MongoTemplate`/driver thường diễn đạt đúng và giảm rủi ro hơn read–modify–write qua entity snapshot.

### 10.3. Transaction không tự xuất hiện khi gọi nhiều repository method

~~~java
repository.save(order);
otherRepository.save(payment);
~~~

Hai lời gọi độc lập **không tự động** trở thành một transaction ACID đa document. Nếu use case cần cùng thành công hoặc cùng rollback, phải cấu hình MongoDB transactions, `MongoTransactionManager`/session phù hợp với topology được hỗ trợ và đặt transaction boundary đúng.

Ngay cả khi có transaction nội bộ MongoDB, cập nhật Redis cache hay bảng Cassandra/Neo4j sau đó **không nằm trong transaction MongoDB**. Cần dùng outbox/CDC hoặc workflow đối soát khi đồng bộ nhiều kho.

### 10.4. `@Version` không thay thế idempotency

Giả sử một request cộng điểm đã commit nhưng response bị mất; client retry bằng entity mới được tải lại và tiếp tục cộng điểm. `@Version` có thể không phát hiện đây là **cùng một nghiệp vụ đã chạy hai lần**. Muốn tránh tác động kép cần **operation ID/idempotency key** và logic dedup ở nguồn có thẩm quyền.

Đừng đánh đồng:

| Bảo đảm | Cơ chế tiêu biểu |
| --- | --- |
| Không ghi đè snapshot cũ | Version/CAS |
| Không tạo duplicate business key | Unique index |
| Không thực hiện hai lần cùng command | Idempotency key/sổ operation |
| Không thấy dữ liệu cache quá cũ khi quyết định | Đường đọc/consistency phù hợp |
| Nhiều document cùng commit/rollback | Transaction được cấu hình và hỗ trợ |

## 11. Null, Optional, thuộc tính nested và mapping

### 11.1. Optional biểu thị vắng kết quả, không phải lỗi truy vấn

~~~java
Optional<OrderDocument> result =
        repository.findByTenantIdAndId("shop-a", "o-117");
~~~

`Optional.empty()` khi query thành công nói rằng **không có document khớp filter ở lần đọc đó**. Nó không có nghĩa:

- MongoDB bị timeout.
- Người gọi được quyền đọc tất cả tenant.
- Document không tồn tại ở mọi replica và mọi thời điểm.
- Redis cache chắc chắn có/không có cùng dữ liệu.

Lỗi truy vấn hoặc hạ tầng cần được truyền dưới dạng exception/outcome riêng. Đừng catch một exception rồi trả `Optional.empty()`.

### 11.2. Null trong MongoDB có semantics riêng

Trong MongoDB, điều kiện equality với `null` thường có thể khớp **field BSON null và field không tồn tại**. Nếu use case cần phân biệt:

- `field` vắng mặt.
- `field` tồn tại nhưng là BSON `null`.
- `field` tồn tại với giá trị cụ thể.

thì các method kiểu `findBySomeFieldIsNull` không nhất thiết biểu đạt đủ. Dùng query rõ ràng với `$exists`, `$type`, kiểm tra schema và test dữ liệu có cả hai trường hợp.

Ví dụ:

~~~javascript
// Field không tồn tại.
db.orders.find({ note: { $exists: false } });

// Field tồn tại và có BSON null.
db.orders.find({
  note: { $exists: true, $type: "null" }
});
~~~

Chú ý: nếu dùng DTO chỉ chứa một phần field, Java `null` của field **không tự tiết lộ** BSON field bị thiếu hay bị lưu null; mapping có thể mất thông tin presence.

### 11.3. Nested property path và tên method

Giả sử:

~~~java
class DeliveryAddress {
    private String city;
}

class OrderDocument {
    private DeliveryAddress deliveryAddress;
}
~~~

Một tên method có thể diễn đạt truy vấn property lồng nhau, ví dụ:

~~~java
List<OrderDocument> findByDeliveryAddressCity(String city);
~~~

Khi tên nhiều tầng trở nên mơ hồ với property khác trùng prefix, Spring Data hỗ trợ cú pháp **dấu gạch dưới để tách traversal point** trong query method, ví dụ `findByDeliveryAddress_City(...)`. Tuy nhiên, ưu tiên tên thuộc tính Java rõ ràng và test bootstrap/query thay vì dựa vào parser giải quyết mọi trường hợp mơ hồ.

Không truy vấn sâu qua nhiều object lồng nhau chỉ vì tên method có thể biểu diễn: hãy cân nhắc schema document, multikey index, cardinality và mức chi phí của truy vấn thực tế.

### 11.4. Enum, Instant và kiểu BSON

Spring Data mapping có thể chuyển enum `OrderStatus.PAID` sang giá trị BSON theo converter cấu hình. `Instant` thường ánh xạ sang BSON Date với độ chính xác tương ứng. Không nên tự xây raw BSON query so chuỗi `"PAID"` nếu hệ đang dùng converter khác hoặc dữ liệu legacy không thống nhất.

Với `_id`, kiểm tra mapping của `String`, `ObjectId`, UUID/Binary. Một query được suy ra đúng theo tên property **vẫn trả 0 document** nếu kiểu BSON của giá trị filter không khớp dữ liệu lưu.

## 12. Xử lý lỗi, hiệu năng và quan sát

### 12.1. Ánh xạ lỗi kỹ thuật đúng loại

| Tình huống | Dấu hiệu | Cách ứng dụng xử lý |
| --- | --- | --- |
| Document không có trong filter | `Optional.empty()` | Not found theo scope/consistency contract |
| Duplicate business key | `DuplicateKeyException` hoặc mã lỗi phù hợp | Conflict, hoặc đối soát idempotency |
| Stale entity save có `@Version` | `OptimisticLockingFailureException` | Conflict, đọc lại và tái đánh giá |
| Query timeout | Spring `DataAccessException`/driver cause phù hợp | Dependency timeout, không giả thành empty |
| Dữ liệu lưu sai schema | Mapping/conversion error | Internal data error, không phải 404 |
| MongoDB write đã gửi nhưng ACK bị mất | Timeout/write concern error | Outcome chưa rõ, đối soát trước retry |
| Kết quả unbounded quá lớn | Áp lực bộ nhớ/latency cao | Giới hạn kết quả, stream/page và index |

Spring Data thường có **exception translation** sang các kiểu thuộc họ `DataAccessException`. Đừng quyết định hoàn toàn theo tên exception chung; cần biết thao tác nào đã được gửi, driver đã tự retry chưa, và nghiệp vụ có idempotent không.

### 12.2. `existsBy...` trước `save` vẫn có race

~~~java
if (!repository.existsByTenantIdAndOrderNoCanonical(tenant, no)) {
    repository.save(order);
}
~~~

Hai request đồng thời có thể cùng thấy `false`, rồi cả hai cùng tạo. **Unique index** là bảo vệ cuối; application bắt duplicate và diễn giải theo operation/payload. Cách này cũng là ví dụ vì sao tên method tốt không thay thế **transaction/constraint semantics**.

### 12.3. Các metric nên quan sát

| Metric | Mục đích |
| --- | --- |
| `repository_query_duration` p50/p95/p99 | Nhìn latency theo query pattern |
| `mongo_keys_examined_per_result` | Có scan nhiều index key không |
| `mongo_docs_examined_per_result` | Có fetch nhiều document không |
| `repository_page_size` | Người dùng đang gọi các page lớn đến đâu |
| `mongo_duplicate_key_total` | Tần suất xung đột unique |
| `mongo_optimistic_conflict_total` | Contention của update |
| `mongo_read_timeout_total` | Đọc thất bại vì timeout |
| `mongo_write_unknown_total` | Lần ghi cần đối soát |

Không gắn raw tenant ID, user ID, order ID hoặc query chứa dữ liệu nhạy cảm vào metric label cardinality cao. Dùng operation name ổn định, backend, outcome và query shape.

### 12.4. Chọn method theo chi phí thực tế

Một repository có 5 method ngắn có thể tạo 5 loại query với nhu cầu index khác nhau. Mỗi index làm tăng chi phí ghi và disk/RAM. Vì vậy khi thêm method mới:

1. Ghi mẫu filter/sort/projection/limit và tần suất gọi.
2. Xác định có index nào phục vụ query chưa.
3. Chạy `explain` với dữ liệu có phân bố tương đương production.
4. Đo latency end-to-end và tải đồng thời.
5. Cân nhắc một đường đọc riêng nếu truy vấn khác biệt lớn.
6. Đặt giới hạn dữ liệu trả về và quy định timeout.

**Thêm một method trong interface không có nghĩa đã hoàn thành thiết kế truy vấn.**

## 13. Kiểm thử repository suy ra truy vấn

### 13.1. Unit test cho service, integration test cho repository

Unit test với mock repository có thể kiểm tra:

- Tenant lấy đúng từ security context.
- Service truyền status, time bounds và Pageable đúng.
- Mapping `Optional.empty()` sang not found được thực hiện theo hợp đồng.
- Xung đột optimistic locking được chuyển thành mã lỗi ổn định.

Nhưng mock **không** chứng minh rằng `findByTenantIdAndStatusOrderByCreatedAtDescIdAsc` được Spring parse đúng hoặc MongoDB trả kết quả đúng. Muốn kiểm tra query thực, cần chạy integration test với MongoDB và Spring Data repository thật.

### 13.2. Ví dụ integration test với @DataMongoTest

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;

@DataMongoTest
class OrderRepositoryIntegrationTest {
    @Autowired
    private OrderRepository repository;

    @BeforeEach
    void clean() {
        // Chỉ dùng database/collection test cô lập.
        repository.deleteAll();
    }

    @Test
    void methodNameFiltersTenantAndSortsDeterministically() {
        Instant t = Instant.parse("2026-11-29T08:00:00Z");

        repository.save(new OrderDocument(
                "o-b", "shop-a", "SO-B", "c-1",
                OrderStatus.PAID, t, 5000L));
        repository.save(new OrderDocument(
                "o-a", "shop-a", "SO-A", "c-1",
                OrderStatus.PAID, t, 4000L));
        repository.save(new OrderDocument(
                "o-c", "shop-b", "SO-C", "c-1",
                OrderStatus.PAID, t, 9000L));

        var results = repository
                .findTop10ByTenantIdAndStatusOrderByCreatedAtDescIdAsc(
                        "shop-a", OrderStatus.PAID);

        assertThat(results)
                .extracting(OrderDocument::getId)
                .containsExactly("o-a", "o-b");
    }
}
~~~

`@DataMongoTest` cấu hình slice test cho Spring Data MongoDB, nhưng bản thân nó **không bảo đảm MongoDB server tồn tại**. Test cần môi trường MongoDB độc lập được provision rõ ràng (ví dụ Testcontainers hoặc test database có vòng đời xác định). Không chạy `deleteAll` trên database thật hoặc dùng chung với dữ liệu của worker khác.

Với các test cần transaction, failover hoặc replica lag, topology test phải tương ứng điều kiện MongoDB yêu cầu; chỉ có mock hoặc MongoDB standalone không đủ chứng minh các khả năng cluster.

### 13.3. Bộ test bắt buộc

| Kịch bản | Kỳ vọng |
| --- | --- |
| Hai đơn cùng thời điểm, ID khác | Sort có tie-breaker xác định |
| Hai tenant có cùng `orderNoCanonical` | Tra theo tenant trả đúng, không rò dữ liệu |
| Unique index theo `(tenantId, orderNoCanonical)` | Hai insert trùng trong cùng tenant bị chặn |
| `DeletedFalse` với field legacy bị thiếu | Behavior được xác nhận, có migration nếu cần |
| Một trường null và một trường thiếu | Truy vấn `IsNull` được test theo contract |
| Status `PAID` và `SHIPPED` | Method lọc đúng enum |
| Khoảng `[from, until)` | Biên đầu có, biên cuối không |
| Pageable page size nhỏ | Trang được giới hạn, thứ tự đúng |
| Projection DTO | Không lộ field nội bộ |
| Nhiều filter OR | Không thoát phạm vi tenant |
| `save` entity stale có `@Version` | Optimistic conflict phù hợp |
| `MongoTemplate.updateFirst` version stale | MatchedCount=0, không ghi đè |
| MongoDB timeout | Không chuyển thành not found |
| Query keyset nhiều timestamp trùng | Không bỏ/lặp trong dữ liệu cố định |
| Tải lớn, status phổ biến | Query dùng index phù hợp, latency có kiểm soát |

### 13.4. Test query plan và schema không phải unit test

Một repository method có thể trả đúng dữ liệu trong test 20 document nhưng **rất chậm** với một tenant có triệu bản ghi. Đó là lý do cần:

- Test index đã được tạo ở môi trường triển khai.
- Theo dõi query shape và `explain`.
- Seed dữ liệu đại diện, kể cả tenant lớn và phân bố status lệch.
- Test cùng phiên bản MongoDB, driver, Spring Data thích hợp.
- Kiểm tra mapping ID/Instant/enum và schema legacy, không chỉ dữ liệu tạo bằng code mới.

Đừng suy ra hiệu năng từ việc `@DataMongoTest` chạy xanh với một collection nhỏ.

## 14. Tình huống tổng hợp: dịch vụ quản lý thiết bị

Một ứng dụng Java quản lý thiết bị của nhiều nhà máy. MongoDB lưu:

~~~json
{
  "_id": "pump-07",
  "tenantId": "factory-a",
  "siteId": "site-2",
  "status": "ACTIVE",
  "installedAt": "2026-09-15T09:00:00Z",
  "critical": true,
  "deleted": false,
  "version": 5
}
~~~

Yêu cầu:

1. Tra một thiết bị theo `tenantId + id`.
2. Liệt kê 30 thiết bị `ACTIVE` của tenant, theo `installedAt DESC, id ASC`.
3. Kiểm tra có thiết bị `ACTIVE` ở một site không.
4. Tìm thiết bị theo `(status=ACTIVE OR critical=true)` nhưng **bắt buộc** thuộc tenant hiện tại và chưa xóa.
5. Người quản trị đổi trạng thái từ `ACTIVE` sang `MAINTENANCE` chỉ nếu version không thay đổi.
6. Cho phép một bộ filter động gồm site, status, installedAt range, critical và nhiều mode sort.
7. Phân trang qua hơn một triệu thiết bị, hạn chế scan/offset sâu.

### 14.1. Phân loại công cụ phù hợp

| Yêu cầu | Công cụ nên dùng | Tại sao |
| --- | --- | --- |
| (1) Tra theo tenant + ID | Derived `findByTenantIdAndId` | Equality đơn giản, scope rõ |
| (2) Liệt kê một status/sort tĩnh | Derived + `Pageable`/`Slice` hoặc `Top` | Dễ đọc, cần compound index |
| (3) Kiểm tra tồn tại | Derived `existsByTenantIdAndSiteIdAndStatus` | Query existence đơn giản |
| (4) Nhóm OR trong AND tenant/deleted | `@Query` hoặc `Criteria` | Tránh hở scope do precedence |
| (5) Cập nhật có version | `MongoTemplate.updateFirst` hoặc entity `@Version` tùy nghiệp vụ | Bảo vệ điều kiện nguyên tử |
| (6) Dynamic filter và sort mode | `MongoTemplate`/custom adapter | Tránh nổ tổ hợp method names |
| (7) Deep pagination | Keyset qua Criteria + cursor ổn định | Tránh offset sâu; xác định limit và index |

### 14.2. Các derived method minh họa

~~~java
interface DeviceRepository
        extends MongoRepository<DeviceDocument, String> {

    Optional<DeviceDocument> findByTenantIdAndId(
            String tenantId, String deviceId);

    Slice<DeviceSummary> findByTenantIdAndDeletedFalseAndStatus(
            String tenantId, DeviceStatus status, Pageable pageable);

    boolean existsByTenantIdAndSiteIdAndStatus(
            String tenantId, String siteId, DeviceStatus status);
}
~~~

`DeviceDocument`, `DeviceStatus`, `DeviceSummary` trong snippet là **các kiểu miền giả định của bài tập**, cần định nghĩa theo schema thiết bị nếu hiện thực. Đừng copy trực tiếp đoạn này thành một chương trình hoàn chỉnh khi chưa khai báo các kiểu đó.

### 14.3. Gợi ý thiết kế index

Đối với (2):

~~~javascript
db.devices.createIndex(
  { tenantId: 1, deleted: 1, status: 1,
    installedAt: -1, _id: 1 },
  { name: "devices_tenant_status_install_id" }
);
~~~

Đối với lookup theo ID, `_id` đã có unique index mặc định; filter tenant vẫn cần để bảo mật. Nếu `deviceId` là khóa nghiệp vụ riêng khác `_id`, hãy cân nhắc compound index theo `(tenantId, deviceId)`. Đối với filter `siteId + status`, đánh giá có cần index riêng theo mức thường xuyên của query (3) hay không.

### 14.4. Câu hỏi tự đánh giá

1. Vì sao `findById(id)` từ controller không phải lựa chọn an toàn mặc định trong multi-tenant?
2. `findTop30By...` có bảo đảm query nhanh trên một triệu document không?
3. Vì sao `findByTenantIdAndStatusOrCriticalTrue` có thể nguy hiểm?
4. Khi nào `Page` kém phù hợp hơn `Slice`?
5. Một `@Query` chỉ chọn vài trường nhưng trả về entity đầy đủ có thể gây vấn đề gì nếu `save` lại?
6. Vì sao `@Version` và unique index xử lý **hai** vấn đề khác nhau?
7. Một endpoint sửa thiết bị với filter động có nên tạo 32 derived methods cho mọi tổ hợp hay không?
8. Keyset pagination có đảm bảo danh sách là snapshot khi người dùng sửa `status` giữa các trang không?

### 14.5. Đáp án gợi ý

- **Câu 1:** `findById` không tự bảo đảm tenant scoping và có thể lộ dữ liệu tenant khác nếu service bỏ kiểm tra quyền.
- **Câu 2:** không; MongoDB vẫn cần index phù hợp với filter/sort và limit, cùng đo kế hoạch thực thi.
- **Câu 3:** nhánh `critical=true` có thể không bị ràng buộc tenant nếu tên method biểu đạt `(tenant AND status) OR critical`. Dùng nhóm OR tường minh trong query.
- **Câu 4:** khi UI chỉ cần “xem thêm” mà không cần tổng số trang; `Slice` có thể tránh công việc count đầy đủ.
- **Câu 5:** các field không được load có thể là null/mặc định; lưu lại partial entity có nguy cơ ghi đè/mất dữ liệu.
- **Câu 6:** `@Version` phát hiện snapshot cũ trong update phù hợp; unique index ngăn tạo nhiều document có cùng khóa nghiệp vụ.
- **Câu 7:** không; dùng builder có cấu trúc với whitelist filter/sort.
- **Câu 8:** không; keyset chỉ xác định vị trí tương đối theo sort key, không tự khóa snapshot xuyên request.

## 15. Checklist trước khi thêm một derived query method

1. **Query có thật sự đơn giản?** Một vài điều kiện AND, equality/range và sort tĩnh là ứng viên tốt.
2. **Tên method có đọc nhanh được không?** Nếu phải đếm nhiều nhóm AND/OR, dừng lại và viết query rõ.
3. **Có tenant scoping bắt buộc không?** Đừng để nhánh OR thoát điều kiện tenant.
4. **Thuộc tính trong tên là thuộc tính Java?** Kiểm tra mapping qua `@Field` và `_id`.
5. **Có xử lý null/missing, soft delete và schema cũ đúng không?**
6. **Kết quả có giới hạn không?** Với danh sách lớn, dùng `Top`, `Pageable`, `Slice` hoặc cursor.
7. **Sort có tie-breaker duy nhất không?** Đặc biệt khi phân trang.
8. **Có index phục vụ filter và sort không?** Đo plan, không đoán qua tên method.
9. **`Optional` và exception có được tách đúng nghĩa không?** Không biến timeout thành empty.
10. **Có dùng projection/DTO phù hợp không?** Không trả raw entity chứa thông tin nhạy cảm.
11. **Có tránh `save` partial entity không?** Query projection dùng cho đọc, không làm aggregate nguồn.
12. **Ghi có điều kiện đã được bảo vệ atomically chưa?** Không thay bằng find rồi save vô điều kiện.
13. **Unique constraint đã có trong MongoDB chưa?** `existsBy` không phải bảo vệ race.
14. **Phân biệt `Page`, `Slice`, keyset và tổng count?** Chọn theo hợp đồng API.
15. **Unit và integration test có đủ không?** Mock chỉ kiểm tra service, không kiểm tra query parser/index/driver.
16. **Version của Spring Data/MongoDB đã được kiểm tra?** Một số tính năng nâng cao và mapping có thể thay đổi theo phiên bản.
17. **Có quan sát latency, scan, conflict và retry không?** Method mới là đường tải mới lên cluster.

## Kết luận

`MongoRepository` và **truy vấn suy ra từ tên phương thức** phù hợp nhất với các đường đọc MongoDB **đơn giản, ổn định, có filter rõ và có thể kiểm thử**, chẳng hạn tra theo tenant/ID, khóa nghiệp vụ, một vài điều kiện AND, range, sort và giới hạn kết quả. Tên method ngắn giúp giảm boilerplate nhưng **không tự tạo index, không bảo đảm uniqueness, không xử lý phân quyền tenant và không thay thế atomic update**. Khi yêu cầu có nhóm `AND/OR`, nhiều filter tùy chọn, keyset pagination, aggregation hay ghi có điều kiện, hãy chủ động chuyển sang `@Query`, `MongoTemplate` hoặc custom repository. Dù dùng abstraction nào, ứng dụng Java vẫn cần hiểu mapping BSON, consistency, version/idempotency, chi phí query và hành vi lỗi; chỉ như vậy repository mới là một ranh giới truy cập dữ liệu rõ ràng và an toàn trong hệ thống NoSQL vận hành thực tế.
