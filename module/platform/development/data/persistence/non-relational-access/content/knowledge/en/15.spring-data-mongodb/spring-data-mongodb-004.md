# Xây dựng truy vấn với Query, Criteria và Update

## 1. Đặt bài toán trong ứng dụng Java và MongoDB

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập các mô hình lưu trữ NoSQL gồm document, key-value, wide-column và graph. MongoDB là hệ **document**, bên cạnh Redis, Cassandra và Neo4j. Ở chương **Spring Data MongoDB**, mục tiêu của bài này là xây dựng truy vấn và cập nhật qua bộ ba **Query, Criteria và Update**.

Giả sử Order Service cần:

1. Trả 20 đơn PAID mới nhất của một khách, theo đúng tenant.
2. Tìm đơn có dòng hàng chứa SKU nhất định với số lượng tối thiểu.
3. Xác nhận đơn nếu nó còn ở trạng thái CREATED và phiên bản chưa thay đổi.
4. Chạy một thao tác lưu trữ nhiều document hoặc khởi tạo read model nếu chưa tồn tại.
5. Tránh cập nhật lặp sau timeout, cập nhật tràn tenant và tải quá nhiều BSON về JVM.

Spring Data MongoDB dùng:

- <code>Criteria</code>: diễn đạt predicate (equality, range, AND/OR, array, exists).
- <code>Query</code>: gói predicate với sort, limit, skip, projection.
- <code>Update</code>: mô tả phép sửa document như <code>$set</code>, <code>$inc</code>, <code>$unset</code>, <code>$push</code>.
- <code>MongoTemplate</code>: chuyển những mô tả này thành lệnh MongoDB và map kết quả.

Ví dụ đơn giản:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(
        Criteria.where("id").is("ord-1001")
                .and("status").is("CREATED"));
Update u = new Update().set("status", "CONFIRMED");

mongoTemplate.updateFirst(q, u, OrderDocument.class);
~~~

Đoạn này yêu cầu cập nhật **một document** theo filter; nó không tự tạo transaction chung với Redis, Cassandra và Neo4j.

### Kết quả cần đạt

Sau bài học, người học giải thích được đường đi của query, viết được filter đầy đủ với mapping kiểu Java/BSON, chọn đúng các API update, thiết kế chống ghi đè đồng thời và xây integration test để chứng minh tính đúng đắn cùng hiệu năng.

## 2. Query, Criteria và Update trong kiến trúc Spring

~~~mermaid
flowchart LR
    A["Java API / service"] --> B["Repository adapter"]
    B --> C["Criteria + Query / Update"]
    C --> D["MongoTemplate"]
    D --> E["MongoConverter / mapping metadata"]
    E --> F["MongoDB Java Driver"]
    F --> G[("MongoDB collection")]
~~~

| Thành phần | Chức năng | Không phải |
|---|---|---|
| <code>Criteria</code> | Mô tả điều kiện lọc BSON | Lệnh đã thực thi |
| <code>Query</code> | Filter, sort, projection, skip/limit | ResultSet hay transaction |
| <code>Update</code> | Tập toán tử sửa document | Phép ghi đã chạy |
| <code>MongoTemplate</code> | Gửi command và map entity | MongoClient mới cho từng request |
| <code>MongoConverter</code> | Chuyển property Java và BSON | Validator nghiệp vụ toàn diện |
| <code>MongoTransactionManager</code> | Quản lý transaction MongoDB khi cấu hình đúng | XA transaction tự động xuyên nhiều kho |

Các object Query/Criteria/Update được xây ở Java trước. Lệnh thực sự tới MongoDB khi gọi <code>find</code>, <code>findOne</code>, <code>updateFirst</code>, <code>upsert</code>, <code>findAndModify</code> hoặc phương thức template phù hợp.

### 2.1. Khác MongoDB Java Sync Driver thế nào?

Driver trực tiếp:

~~~java
collection.find(
    com.mongodb.client.model.Filters.eq("status", "PAID"));
~~~

Spring Data MongoDB:

~~~java
Query q = Query.query(
        Criteria.where("status").is("PAID"));
List<OrderDocument> result =
        template.find(q, OrderDocument.class);
~~~

Hai cách đều gửi filter xuống MongoDB. Spring Data bổ sung mapping, abstraction và tích hợp Spring nhưng không xóa được yêu cầu về index, timeout, consistency hay thiết kế truy vấn. Không nhầm <code>com.mongodb.client.model.Filters</code> với <code>org.springframework.data.mongodb.core.query.Criteria</code>.

## 3. Dependency, cấu hình và lifecycle

Một ứng dụng Spring Boot **đồng bộ** có thể dùng starter (ví dụ Boot 3.x):

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb</artifactId>
</dependency>
~~~

Hoặc Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-mongodb")
}
~~~

Để nhất quán phiên bản driver và Spring Data, dùng dependency management/BOM của Spring Boot đang chạy. Không coi một version trong ví dụ là phiên bản mới nhất; khi nâng major version cần kiểm tra package/configuration/compatibility.

Cấu hình local minh họa:

~~~yaml
spring:
  data:
    mongodb:
      uri: mongodb://localhost:27017
      database: shop
~~~

Cấu hình trên chỉ phù hợp môi trường local phù hợp; production cần lấy URI/credentials từ cấu hình bảo mật hoặc secret manager, bật TLS/role least privilege và timeout/connection pool theo SLA. Không commit mật khẩu thật vào repository.

Inject <code>MongoTemplate</code>:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class MongoOrderRepository {
    private final MongoTemplate template;

    public MongoOrderRepository(MongoTemplate template) {
        this.template = template;
    }
}
~~~

Spring Boot có thể tự cấu hình MongoClient/connection pool, MongoDatabaseFactory và MongoTemplate. Giữ client/template theo lifecycle ứng dụng, không tạo client trong mỗi HTTP request. Nếu dự án reactive, <code>ReactiveMongoTemplate</code> là API khác dựa trên Publisher; không gọi blocking MongoTemplate trên event-loop mà thiếu chiến lược thread phù hợp.

## 4. Mapping entity: tên property Java và field BSON

Giả sử database chứa document:

~~~javascript
{
  _id: "ord-1001",
  tenant_id: "tenant-a",
  customer_id: "cust-01",
  status: "PAID",
  created_at: ISODate("2026-11-29T03:15:30Z"),
  total_cents: NumberLong(259000),
  version: NumberLong(7),
  lines: [
    { sku: "P-101", quantity: 2 },
    { sku: "P-102", quantity: 1 }
  ]
}
~~~

Entity Java:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.Instant;
import java.util.List;

@Document("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    private String status;

    @Field("created_at")
    private Instant createdAt;

    @Field("total_cents")
    private Long totalCents;

    private Long version;
    private List<OrderLine> lines;

    public OrderDocument() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public Long getTotalCents() { return totalCents; }
    public void setTotalCents(Long value) { totalCents = value; }
    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> value) { lines = value; }
}
~~~

Và kiểu phần tử:

~~~java
public class OrderLine {
    private String sku;
    private Integer quantity;

    public OrderLine() {}

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer value) { quantity = value; }
}
~~~

Mỗi public class được đặt trong file Java riêng. Spring Data còn hỗ trợ các cách mapping constructor, immutable types hoặc records ở phiên bản phù hợp; khi dùng phải kiểm thử mapping thực.

### 4.1. Truy vấn theo tên property của entity

~~~java
Query q = Query.query(
        Criteria.where("customerId").is("cust-01"));
List<OrderDocument> orders =
        template.find(q, OrderDocument.class);
~~~

Khi dùng <code>OrderDocument.class</code>, Spring Data có thể map <code>customerId</code> thành BSON <code>customer_id</code> nhờ <code>@Field</code>, và <code>id</code> thành <code>_id</code> theo <code>@Id</code>.

Ngược lại, với raw BSON Document cần dùng tên field thực tế:

~~~java
List<org.bson.Document> raw =
        template.find(
            Query.query(
                Criteria.where("customer_id").is("cust-01")),
            org.bson.Document.class,
            "orders");
~~~

Không trộn quy ước property và BSON field tùy tiện. Đây là lỗi khiến query trả rỗng dù dữ liệu thực sự tồn tại.

### 4.2. BSON type và thời gian

BSON Date biểu diễn instant tới mili giây, không lưu tên múi giờ hoặc nano precision đầy đủ. Spring Data chuyển <code>java.time</code> theo converter/cấu hình; nên test round-trip của <code>Instant</code>, <code>Long</code>, <code>Decimal128</code>, null/missing và enum. Tránh dữ liệu legacy trộn BSON Date với String ISO nếu query range cần thứ tự chính xác.

## 5. Criteria với equality, AND, IN và range

Equality:

~~~java
Query one = Query.query(
        Criteria.where("id").is("ord-1001"));
OrderDocument order =
        template.findOne(one, OrderDocument.class);
~~~

<code>findOne</code> trả null khi không có document thỏa điều kiện; lỗi mạng hoặc authorization cần được xử lý bằng exception, không biến thành “không tồn tại”.

AND đơn giản:

~~~java
Criteria c = Criteria.where("customerId").is("cust-01")
        .and("status").is("PAID");
Query q = Query.query(c);
~~~

Hoặc nhóm rõ ràng:

~~~java
Criteria group = new Criteria().andOperator(
        Criteria.where("tenantId").is(tenantId),
        Criteria.where("customerId").is(customerId),
        Criteria.where("status").is("PAID")
);
~~~

<code>tenantId</code> phải từ ngữ cảnh xác thực đáng tin, không để caller tùy ý chọn tenant để xem hoặc sửa dữ liệu.

IN:

~~~java
Criteria statuses = Criteria.where("status")
        .in("PAID", "SHIPPED");
~~~

Range:

~~~java
import java.time.Instant;
import java.util.Date;

Instant start = Instant.parse("2026-11-01T00:00:00Z");
Instant end = Instant.parse("2026-12-01T00:00:00Z");

Criteria inNovember = Criteria.where("createdAt")
        .gte(Date.from(start))
        .lt(Date.from(end));
~~~

Khoảng <code>[start, end)</code> tránh tính ngày cuối theo “23:59:59.999”. Với entity có Instant, có thể để Spring mapping chuyển Instant theo converter đã chọn; ví dụ dùng Date để minh họa BSON Date. Cần xác minh round-trip và độ chính xác trên MongoDB thật.

## 6. Criteria logic OR/AND, null và missing

Điều kiện “FAILED hoặc PENDING quá lâu” trong đúng tenant:

~~~java
Criteria pendingOld = new Criteria().andOperator(
        Criteria.where("status").is("PENDING"),
        Criteria.where("createdAt").lt(
                Date.from(Instant.parse(
                    "2026-11-20T00:00:00Z")))
);

Criteria statusRule = new Criteria().orOperator(
        Criteria.where("status").is("FAILED"),
        pendingOld
);

Query q = Query.query(new Criteria().andOperator(
        Criteria.where("tenantId").is(tenantId),
        statusRule
));
~~~

Nếu đặt tenant condition chỉ ở nhánh PENDING, các đơn FAILED của tenant khác có thể được trả về. Cần kiểm tra dấu ngoặc logic khi chuyển yêu cầu thành Criteria.

Null và missing:

~~~java
Criteria nullOrMissing =
        Criteria.where("cancellationReason").is(null);

Criteria missing =
        Criteria.where("cancellationReason").exists(false);
~~~

Trong MongoDB, equality null có thể match **explicit null và missing field**. Không mặc định tương đương <code>Objects.equals</code> của Java. <code>ne</code> cũng có semantics liên quan missing; nếu field bắt buộc hiện diện, cần điều kiện bổ sung/schema validation.

## 7. Nested field và array bằng Criteria

Document địa chỉ:

~~~javascript
{
  _id: "ord-2001",
  shipping: { city: "Ho Chi Minh City", country: "VN" }
}
~~~

Query:

~~~java
Query q = Query.query(
        Criteria.where("shipping.city")
                .is("Ho Chi Minh City"));
~~~

Nếu field nested được map với <code>@Field</code>, dùng đúng property path và integration test. Không giả định mọi biểu thức raw path đều được map giống typed Criteria.

### 7.1. Array chứa giá trị

Với sản phẩm có <code>tags: ["java","nosql"]</code>:

~~~java
Criteria tag = Criteria.where("tags").is("nosql");
~~~

MongoDB có thể match array khi chứa phần tử "nosql"; chỉ mục trên array có thể là multikey.

### 7.2. $elemMatch bảo vệ yêu cầu “cùng phần tử”

Document:

~~~javascript
{
  _id: "ord-2002",
  lines: [
    { sku: "P-101", quantity: 1 },
    { sku: "P-102", quantity: 8 }
  ]
}
~~~

Muốn tìm dòng có SKU P-101 **và** quantity tối thiểu 5. Nếu query riêng <code>lines.sku</code> và <code>lines.quantity</code>, hai điều kiện có thể match ở hai phần tử khác nhau. Dùng:

~~~java
Criteria lineRule = Criteria.where("sku").is("P-101")
        .and("quantity").gte(5);

Query q = Query.query(
        Criteria.where("lines").elemMatch(lineRule));

List<OrderDocument> found =
        template.find(q, OrderDocument.class);
~~~

Nếu truy vấn phổ biến, đánh giá multikey index theo <code>lines.sku</code>/<code>lines.quantity</code>. Không tạo compound multikey trên parallel arrays độc lập mà không kiểm tra giới hạn MongoDB.

## 8. Projection: chỉ đọc những trường cần dùng

~~~java
Query q = Query.query(
        Criteria.where("customerId").is(customerId));

q.fields()
        .include("id")
        .include("status")
        .include("createdAt")
        .include("totalCents");

List<OrderDocument> cards =
        template.find(q, OrderDocument.class);
~~~

Projection giảm byte qua mạng và số field JVM deserialize, nhưng **không tự giảm server scan** nếu thiếu index.

Cực kỳ quan trọng: một <code>OrderDocument</code> đọc qua projection chỉ chứa vài field, các field khác có thể null/default. Không dùng <code>save()</code> để cập nhật partial entity vì có thể ghi đè những field không được tải. Dùng DTO cho đọc, <code>Update</code> cho thay đổi có mục tiêu và đảm bảo quyền đọc field phù hợp.

## 9. Sort, limit và skip

~~~java
import org.springframework.data.domain.Sort;

Query q = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(20);
~~~

Thêm <code>id</code> làm khóa phụ vì nhiều đơn có thể trùng createdAt. Điều kiện phải lọc **trước khi chọn 20 đơn**; tải 20 đơn mọi status rồi lọc PAID ở Java có thể cho danh sách thiếu kết quả.

Offset:

~~~java
q.skip(10_000).limit(20);
~~~

Trang sâu có thể vẫn phải bỏ qua rất nhiều kết quả và dễ lặp/bỏ sót khi dữ liệu thay đổi. Không coi skip là “nhảy tới dòng thứ 10001” miễn phí.

### 9.1. Keyset pagination

Với thứ tự <code>createdAt DESC, id DESC</code>, cursor trang trước là <code>lastCreatedAt,lastId</code>. Điều kiện trang sau:

~~~text
createdAt < lastCreatedAt
OR (createdAt = lastCreatedAt AND id < lastId)
~~~

Spring Data:

~~~java
Criteria cursor = new Criteria().orOperator(
        Criteria.where("createdAt")
                .lt(Date.from(lastCreatedAt)),
        new Criteria().andOperator(
                Criteria.where("createdAt")
                        .is(Date.from(lastCreatedAt)),
                Criteria.where("id").lt(lastId)
        )
);

Query next = Query.query(
        new Criteria().andOperator(
                Criteria.where("tenantId").is(tenantId),
                Criteria.where("customerId").is(customerId),
                Criteria.where("status").is("PAID"),
                cursor
        ))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(pageSize);
~~~

Cursor phải giữ đúng datatype và độ chính xác. Keyset giúp tránh offset sâu nhưng **không tự tạo snapshot nhất quán** qua nhiều lần đọc. Cần giới hạn pageSize và xác thực/bảo vệ cursor không vượt tenant scope.

## 10. Regex, collation và giới hạn filter động

Nếu người dùng tìm prefix theo tên hiển thị, tránh đưa raw regex không kiểm soát:

~~~java
import java.util.regex.Pattern;

String safePrefix = userPrefix; // Đã validate độ dài.
String expression =
        "^" + Pattern.quote(safePrefix);

Query q = Query.query(
        Criteria.where("displayName").regex(expression));
~~~

Regex có thể gây query tốn kém, đặc biệt không có anchor hoặc có pattern phức tạp; một số pattern không dùng B-tree index hiệu quả. Tìm kiếm không phân biệt hoa/thường hoặc dấu cần normalization/collation và index hợp nhu cầu. Không mặc định regex với tùy chọn case-insensitive có hiệu suất tương đương equality lookup.

Nếu API hỗ trợ filter động, whitelist tên field/operator và giới hạn input; một Query object an toàn về giá trị không tự bảo vệ khỏi việc caller chọn field nhạy cảm hoặc biểu thức rất đắt.

## 11. Update: thay đúng field thay vì thay cả document

<code>Update</code> mô tả các toán tử sửa MongoDB, giúp thay một vài field mà không cần tải toàn bộ document về Java.

| API Spring Data | Toán tử MongoDB | Mục đích |
|---|---|---|
| <code>set("status","PAID")</code> | <code>$set</code> | Gán giá trị |
| <code>inc("attempts",1)</code> | <code>$inc</code> | Tăng một field số |
| <code>unset("legacyField")</code> | <code>$unset</code> | Bỏ field |
| <code>rename("old","new")</code> | <code>$rename</code> | Migration tên field |
| <code>setOnInsert("createdAt",...)</code> | <code>$setOnInsert</code> | Đặt giá trị khi upsert tạo mới |
| <code>push("events",value)</code> | <code>$push</code> | Thêm phần tử array |
| <code>addToSet("tags",value)</code> | <code>$addToSet</code> | Thêm nếu chưa có phần tử tương đương |
| <code>pull("tags",value)</code> | <code>$pull</code> | Bỏ phần tử array phù hợp |
| <code>currentDate("updatedAt")</code> | <code>$currentDate</code> | Đặt timestamp server |
| <code>mul("amount",factor)</code> | <code>$mul</code> | Nhân field số khi hợp lý |

Ví dụ:

~~~java
Update update = new Update()
        .set("status", "PAID")
        .set("paymentMethod", "BANK_TRANSFER")
        .unset("legacyFlag")
        .currentDate("updatedAt");
~~~

<code>unset</code> khác <code>set("field", null)</code>: một bên **xóa field**, bên kia giữ field null. Điều này ảnh hưởng <code>exists</code>, unique/partial index, schema validation và mapping.

### 11.1. Array update

~~~java
Update tagOnce =
        new Update().addToSet("tags", "nosql");

Update appendAudit =
        new Update().push("auditEvents", "VIEWED");

Update removeTag =
        new Update().pull("tags", "obsolete");
~~~

<code>addToSet</code> chỉ xét phần tử tương đương đã có theo ngữ nghĩa MongoDB; nó không xóa duplicate trong array legacy và không ngăn lặp side effect ở hệ thống bên ngoài.

**Cảnh báo idempotency:** <code>$inc</code> nguyên tử với một document nhưng không idempotent. Nếu một lần tăng đã xảy ra nhưng phản hồi mất, retry tăng lại có thể biến một sự kiện nghiệp vụ thành hai lần đếm.

### 11.2. Update khác save/replacement

<code>Update.set(...)</code> thay những field được chỉ định và để nguyên field khác. <code>save()</code> trên entity tồn tại có ngữ nghĩa chèn/thay document theo mapping và version rules. Nếu entity chỉ được tải bằng projection, <code>save()</code> có thể làm mất field chưa tải. Chọn update operator khi thay một phần document.

## 12. updateFirst: cập nhật một document phù hợp

~~~java
import com.mongodb.client.result.UpdateResult;

Query query = Query.query(
        Criteria.where("id").is(orderId)
                .and("status").is("CREATED"));

Update change = new Update()
        .set("status", "CONFIRMED")
        .currentDate("updatedAt");

UpdateResult result = template.updateFirst(
        query, change, OrderDocument.class);
~~~

<code>updateFirst</code> cập nhật **một** document match query; khi không match, thao tác này thường không insert document mới. Không nhầm nó với upsert.

### 12.1. Matched count không bằng modified count

~~~java
long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
~~~

| matched | modified | Diễn giải |
|---:|---:|---|
| 0 | 0 | Không có document thỏa tất cả predicate |
| 1 | 0 | Có document match nhưng giá trị sau update có thể không đổi |
| 1 | 1 | Một document match và bị thay đổi |

Nếu filter gồm <code>tenantId</code>, ID, trạng thái và version, matched=0 có thể là ID không tồn tại, không thuộc tenant, trạng thái đã đổi hoặc version conflict. Không suy nguyên nhân duy nhất từ matched=0.

### 12.2. Không nên giả định document “đầu tiên” theo business sort

Nếu filter match nhiều document và yêu cầu là “lấy job cũ nhất rồi claim”, không dựa vào thứ tự ngẫu nhiên của <code>updateFirst</code>. Dùng <code>findAndModify</code> có filter và sort rõ ràng nếu cần chọn một document theo thứ tự rồi trả nó.

## 13. updateMulti: cập nhật hàng loạt theo filter

~~~java
Query expired = Query.query(
        Criteria.where("tenantId").is(tenantId)
                .and("status").is("EXPIRED"));

Update archive = new Update().set("archived", true);

UpdateResult result = template.updateMulti(
        expired, archive, SessionDocument.class);
~~~

<code>updateMulti</code> áp dụng update tới các document phù hợp. Nó không tự tạo transaction đa document với full isolation chỉ vì tất cả thay đổi nằm trong một lệnh template.

### 13.1. Rủi ro filter quá rộng

Nếu thiếu tenant scope, update có thể tác động lên dữ liệu người dùng khác. Với bulk update nên:

1. Kiểm tra điều kiện theo tenant/ID/range.
2. Có dry-run hoặc preflight count trong môi trường phù hợp.
3. Giới hạn tài nguyên, thời gian và blast radius.
4. Ghi lại matched/modified counts và trace operation.
5. Có kế hoạch khôi phục/rollback nghiệp vụ cho migration quan trọng.

<code>updateMulti</code> với phép <code>set("archived",true)</code> có thể cho cùng trạng thái cuối khi lặp trong điều kiện thích hợp; <code>inc("retryCount",1)</code> thì không. Mỗi cách retry phải được xét theo hiệu ứng nghiệp vụ, không chỉ theo việc driver trả timeout.

## 14. upsert: sửa nếu có, tạo nếu chưa có

~~~java
import java.time.Instant;
import java.util.Date;

Query q = Query.query(
        Criteria.where("tenantId").is("tenant-a")
                .and("externalId").is("ext-1001"));

Update change = new Update()
        .set("displayName", "Sample product")
        .set("status", "ACTIVE")
        .setOnInsert("createdAt", Date.from(Instant.now()))
        .currentDate("updatedAt");

UpdateResult result = template.upsert(
        q, change, ProductDocument.class);
~~~

Nếu query match, update các field đã chỉ định. Nếu không match, MongoDB có thể insert document mới theo semantics upsert.

### 14.1. setOnInsert và set

- <code>set</code> có thể thay field trên document cũ lẫn document vừa insert.
- <code>setOnInsert</code> chỉ áp dụng khi upsert **insert**.
- Không dùng hai operator mâu thuẫn cùng đường dẫn.
- Query có range, OR, regex không có nghĩa mọi predicate đều được copy thành field trên document mới.

### 14.2. Upsert đồng thời cần unique index

Nếu hai request đồng thời cùng business key <code>(tenantId,externalId)</code>, chỉ sử dụng upsert không nên là bằng chứng chắc chắn sẽ không có document trùng. Thiết kế unique index phù hợp cho business key và handle duplicate key/conflict. Với sharded collection, kiểm tra thêm giới hạn unique index gắn với shard key.

Đọc kết quả:

~~~java
boolean inserted = result.getUpsertedId() != null;
long matched = result.getMatchedCount();
~~~

Nếu gặp timeout/duplicate khi race, không giả định insert chưa xảy ra hay command đã hoàn tất đúng ý định. Đối chiếu theo operation ID và khóa nghiệp vụ; kiểm tra payload trước khi trả success cho retry.

## 15. findAndModify: chọn một document, sửa và trả kết quả

Nhiều worker muốn claim job <code>PENDING</code> cũ nhất. Nếu làm <code>findOne</code> rồi <code>updateFirst</code> không điều kiện, hai worker có thể cùng đọc và xử lý một job.

<code>findAndModify</code> thực hiện chọn và sửa trong một thao tác nguyên tử ở phạm vi document.

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.domain.Sort;

Query oldest = Query.query(
        Criteria.where("state").is("PENDING"))
        .with(Sort.by(
                Sort.Order.asc("createdAt"),
                Sort.Order.asc("id")));

Update claim = new Update()
        .set("state", "PROCESSING")
        .set("workerId", workerId)
        .currentDate("claimedAt");

FindAndModifyOptions options =
        new FindAndModifyOptions().returnNew(true);

JobDocument claimed = template.findAndModify(
        oldest, claim, options, JobDocument.class);
~~~

Nếu không match, kết quả có thể null. Với <code>returnNew(true)</code>, method trả document sau sửa. Sort nên có khóa phụ ổn định và index theo filter/sort để tránh scan lớn.

### 15.1. Phân biệt các API

| API | Kết quả | Mục tiêu |
|---|---|---|
| <code>updateFirst</code> | UpdateResult | Sửa một document |
| <code>updateMulti</code> | UpdateResult | Sửa nhiều document |
| <code>upsert</code> | UpdateResult | Sửa hoặc tạo |
| <code>findAndModify</code> | Document cũ/mới theo options | Chọn, sửa và trả document |

### 15.2. Claim job vẫn cần lease

Nếu worker chết sau khi chuyển job sang PROCESSING, job có thể kẹt. Thiết kế <code>leaseUntil</code>, owner/attempt ID và quy tắc reclaim phù hợp. <code>findAndModify</code> không tự đảm bảo side effect của job được xử lý đúng một lần.

## 16. Chống lost update bằng expected state và version

Hai request cùng đọc <code>version=7</code>, một muốn confirm, một muốn cancel. Nếu update chỉ theo ID, request đến sau có thể ghi đè request trước.

Cần đưa version vào **filter ghi**, không chỉ kiểm tra ở Java:

~~~java
import java.util.ConcurrentModificationException;

Query q = Query.query(
        Criteria.where("id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion));

Update change = new Update()
        .set("status", "CONFIRMED")
        .inc("version", 1L)
        .currentDate("updatedAt");

UpdateResult result = template.updateFirst(
        q, change, OrderDocument.class);

if (result.getMatchedCount() == 0) {
    throw new ConcurrentModificationException(
            "Order missing, invalid state or stale version");
}
~~~

Vì việc kiểm tra predicate và cập nhật **một document** là một thao tác nguyên tử theo semantics MongoDB, hai writer không thể cùng cập nhật thành công dựa trên cùng giá trị version cũ nếu mỗi writer tăng version đúng và filter thực sự match cùng document.

### 16.1. @Version của Spring Data MongoDB

Spring Data có cơ chế optimistic locking qua <code>@Version</code>, đặc biệt khi <code>save</code> entity dùng version đã đọc:

~~~java
import org.springframework.data.annotation.Version;

@Version
private Long version;
~~~

Khi có mismatch, đường thao tác được framework hỗ trợ có thể báo <code>OptimisticLockingFailureException</code> hoặc subtype. Cần kiểm tra write concern và semantics của phiên bản Spring Data đang dùng.

**Không trộn tùy ý** <code>@Version</code> do framework quản lý với manual <code>Update.inc("version",1)</code> cho cùng entity. Chọn một chiến lược versioning nhất quán, kiểm thử với MongoDB thật, ghi rõ thao tác nào tự tăng version.

### 16.2. Version guard khác idempotency

Version giúp ngăn hai **command khác nhau** cùng ghi trên snapshot cũ. Idempotency key giúp một **command bị retry sau timeout** không tạo hiệu ứng thứ hai. Với charge tiền, tăng counter hoặc gửi sự kiện, cần phân biệt và áp dụng hai cơ chế khi hợp lý.

Nếu matched=0, không trả thông tin “đơn tồn tại trong tenant khác” gây lộ quyền; map kết quả theo security contract.

## 17. Cập nhật một phần tử array bằng arrayFilters

Giả sử muốn tăng quantity của dòng có <code>sku=P-101</code> mà không thay toàn bộ array. Có thể dùng positional update và <code>arrayFilters</code>, kết hợp version guard:

~~~java
Query q = Query.query(
        Criteria.where("id").is(orderId)
                .and("version").is(7L)
                .and("lines.sku").is("P-101"));

Update update = new Update()
        .inc("lines.$[line].quantity", 1)
        .inc("version", 1L)
        .filterArray("line.sku", "P-101");

UpdateResult result = template.updateFirst(
        q, update, OrderDocument.class);
~~~

<code>Update.filterArray</code> biểu diễn MongoDB array filter ở các phiên bản Spring Data hỗ trợ. Lưu ý tên field trong biểu thức array filter có thể là **raw BSON path** và không được mapping tự động giống Criteria của entity; cần test với <code>@Field</code> thực tế.

Nếu một order chứa nhiều dòng cùng SKU, biểu thức có thể thay đổi **nhiều phần tử**, không chỉ một. Nếu muốn đúng một dòng, cần định danh line hoặc bảo vệ uniqueness trong schema.

### 17.1. Vì sao không đọc List rồi save toàn entity?

~~~text
T0: A và B đọc order có lines=[P101,P102]
T1: A thêm P103 rồi save
T2: B tăng quantity P101 trên snapshot cũ rồi save
Kết quả có thể mất P103 vì B ghi đè cả document.
~~~

Hãy dùng update operator trên field cụ thể, version guard hoặc transaction phù hợp; tránh lost update khi những thao tác không liên quan xảy ra đồng thời.

## 18. find/count và khi nào dùng Aggregation

~~~java
Query paid = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"));

OrderDocument first =
        template.findOne(paid, OrderDocument.class);

List<OrderDocument> list =
        template.find(paid, OrderDocument.class);

long count = template.count(
        paid, OrderDocument.class);
~~~

Nếu chỉ cần số lượng, không nên tải List rồi đếm trong Java. <code>count</code> vẫn có chi phí theo filter/index; không tự là O(1).

Khi API chỉ cần biết còn trang sau, có thể lấy <code>pageSize+1</code> record rồi xác định <code>hasNext</code>; việc tạo Page với total count có thể đòi query đếm riêng. Lệnh find và count độc lập không tự có cùng snapshot khi dữ liệu thay đổi.

Khi cần group, sum, unwind, lookup, facet hoặc biến đổi phức tạp, đánh giá **Spring Data Aggregation**:

~~~java
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.bson.Document;

Aggregation pipeline = Aggregation.newAggregation(
        Aggregation.match(
                Criteria.where("status").is("PAID")),
        Aggregation.group("customerId")
                .count().as("paidOrderCount")
);

AggregationResults<Document> summary = template.aggregate(
        pipeline, OrderDocument.class, Document.class);
~~~

Dùng typed input để mapping metadata được áp dụng theo đường thực thi. Query cơ bản không thay thế mọi phép tính aggregation, nhưng aggregation trả ít dòng cũng có thể cần scan rất nhiều document; luôn đo chi phí thực tế.

## 19. Index, query plan và chi phí truyền về

Một truy vấn Spring Data:

~~~java
Query q = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(20);
~~~

Với mapping của entity ở phần 4, index MongoDB có thể cân nhắc:

~~~javascript
db.orders.createIndex({
  customer_id: 1,
  status: 1,
  created_at: -1,
  _id: -1
});
~~~

Trong mongosh, dùng **tên field BSON** thực tế, không phải tên property Java khi có <code>@Field</code>. Index ghép theo equality rồi sort là hướng thiết kế thường hợp lý, nhưng phải kiểm tra query plan và dữ liệu thật.

~~~javascript
db.orders.find({
  customer_id: "cust-01",
  status: "PAID"
}).sort({
  created_at: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

| Metric | Cần xem |
|---|---|
| <code>IXSCAN</code>, <code>COLLSCAN</code> | Index scan hay full collection scan |
| <code>totalKeysExamined</code> | Có quét quá nhiều index keys không |
| <code>totalDocsExamined</code> | Có FETCH/xét nhiều document không |
| <code>nReturned</code> | Bao nhiêu record được trả |
| <code>SORT</code> | Có blocking sort tốn tài nguyên không |
| <code>executionTimeMillis</code> | Chi phí server trong điều kiện đo |

<code>Criteria</code> giảm số document trả về bằng filter phía server nhưng **không đồng nghĩa** server có index lookup. Một query trả 20 kết quả nhưng quét 500.000 document vẫn có thể rất đắt.

Projection giảm payload/deserialize; nếu index không chứa mọi trường trả về (ví dụ <code>total_cents</code>), engine có thể vẫn phải FETCH document. Không thêm mọi field vào index khi chưa đo write amplification, bộ nhớ và workload.

## 20. Transaction và biên nguyên tử của MongoTemplate

Nếu ứng dụng cần thay đổi Order **và** thêm outbox event trong hai document MongoDB, có thể dùng multi-document transaction khi deployment MongoDB hỗ trợ và Spring Data đã cấu hình transaction manager.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfig {
    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

Với cấu hình phù hợp, các operation MongoDB thực sự tham gia Spring transaction có thể commit/abort cùng nhau theo bảo đảm MongoDB và cấu hình transaction.

**Không được suy:** một service method có <code>@Transactional</code> rồi gọi MongoDB, Redis, Cassandra, Neo4j sẽ rollback tất cả. MongoTransactionManager không tự điều khiển commit của các driver khác.

Với side effect ngoài MongoDB, dùng transactional outbox/saga/idempotent consumers nếu cần đồng bộ có khả năng phục hồi. Không đặt charge tiền hoặc gửi email trong callback transaction có thể chạy lại dưới retry, trừ khi đã bảo vệ được idempotency.

Timeout sau ghi có thể là **unknown outcome**; lệnh đã commit nhưng phản hồi mất. Không tự retry thao tác <code>$inc</code> hoặc thanh toán không có operation ID.

## 21. Bảo mật, validation và phân loại lỗi

### 21.1. Query injection và operator injection

~~~java
// Đúng: field/operator do code quyết định, input chỉ là value.
Query q = Query.query(
        Criteria.where("customerId").is(customerIdFromAuth));
~~~

Không ghép raw JSON query từ user input hoặc cho user chọn field/operator không qua whitelist. Người dùng có thể cố truy cập field nhạy cảm, đặt filter khác tenant hoặc tạo regex/query rất đắt.

### 21.2. Giới hạn tài nguyên

- Giới hạn pageSize, độ dài string, số phần tử IN list.
- Cấu hình timeout, request deadline và connection pool.
- Đặt filter/projection/limit ở phía server.
- Tránh mass update thiếu tenant hoặc thiếu range.
- Không log secret, token hoặc raw query chứa dữ liệu cá nhân.
- Dùng schema validation/migration khi BSON type không nhất quán.

### 21.3. Các lỗi khác nhau

| Hiện tượng | Kết luận phù hợp |
|---|---|
| <code>findOne</code> trả null | Không match sau khi operation thành công |
| <code>matchedCount=0</code> | Không match toàn bộ predicate; chưa rõ lý do cụ thể |
| <code>modifiedCount=0</code> | Có thể match nhưng không thay đổi dữ liệu |
| Duplicate key | Unique constraint bị vi phạm hoặc race/upsert trùng |
| Optimistic lock error | Version mismatch theo API có hỗ trợ |
| Authorization error | Không có quyền thực hiện MongoDB command |
| Timeout | Kết quả có thể chưa xác định, nhất là với ghi |
| Codec/conversion error | Mapping property hoặc BSON type chưa đúng |
| Pool/server selection timeout | Không có connection/server phù hợp trước deadline |

Không bắt mọi exception rồi trả “document không tồn tại”. Retry phải có backoff/deadline, phân biệt transient và permanent errors, và bảo vệ idempotency.

## 22. Integration test: kiểm chứng query và update trên MongoDB thật

Mock <code>MongoTemplate</code> chỉ chứng minh mã Java gọi phương thức nào; nó không kiểm tra được:

- <code>@Field("customer_id")</code> có mapping đúng vào BSON hay không.
- Null/missing và điều kiện OR có semantics mong muốn không.
- <code>elemMatch</code> có tránh match sai giữa hai phần tử array không.
- UpdateResult, unique index, array filter, upsert và findAndModify thực thi ra sao.
- Concurrent writers có bị chặn bởi version guard không.
- Index nào được chọn và số document thực tế bị quét.

Dùng một MongoDB test instance cô lập (ví dụ Testcontainers) và Spring Data test configuration phù hợp.

### 22.1. Ví dụ JUnit 5 với @DataMongoTest

Với Spring Boot 3.x, Testcontainers version tương thích và Docker runtime:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@DataMongoTest
class OrderQueryIntegrationTest {

    @Container
    static final MongoDBContainer MONGO =
            new MongoDBContainer("mongo:7.0");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
                MONGO::getReplicaSetUrl);
    }

    @Autowired
    MongoTemplate template;

    @BeforeEach
    void reset() {
        // CHỈ chạy trên MongoDB container test.
        template.dropCollection(OrderDocument.class);
    }

    @Test
    void conditionalUpdateRejectsStaleVersion() {
        OrderDocument order = new OrderDocument();
        order.setId("ord-test-1");
        order.setTenantId("tenant-test");
        order.setCustomerId("cust-test");
        order.setStatus("CREATED");
        order.setVersion(7L);
        template.insert(order);

        Query q = Query.query(
                Criteria.where("id").is("ord-test-1")
                        .and("tenantId").is("tenant-test")
                        .and("status").is("CREATED")
                        .and("version").is(7L));

        Update change = new Update()
                .set("status", "CONFIRMED")
                .inc("version", 1L);

        var first = template.updateFirst(
                q, change, OrderDocument.class);

        var repeated = template.updateFirst(
                q, change, OrderDocument.class);

        assertEquals(1L, first.getMatchedCount());
        assertEquals(0L, repeated.getMatchedCount());

        OrderDocument actual = template.findById(
                "ord-test-1", OrderDocument.class);

        assertNotNull(actual);
        assertEquals("CONFIRMED", actual.getStatus());
        assertEquals(8L, actual.getVersion());
    }
}
~~~

Test dùng version **quản lý thủ công**. Nếu gắn <code>@Version</code> cho entity, cần kiểm tra semantics của thao tác update theo version riêng, không mặc định ví dụ manual phù hợp nguyên xi.

Tag image, dependency Testcontainers và driver cần được chọn theo yêu cầu CI; code minh họa không nói rằng MongoDB version này là lựa chọn mới nhất. Test có lệnh <code>dropCollection</code> chỉ được chạy trên database cô lập, không dùng URI production.

### 22.2. Test dữ liệu array cố ý gây nhầm

~~~text
Order A:
  lines = [
    {sku: "P-101", quantity: 1},
    {sku: "P-102", quantity: 8}
  ]
  Kỳ vọng: KHÔNG match khi tìm P-101 quantity >= 5.

Order B:
  lines = [
    {sku: "P-101", quantity: 7}
  ]
  Kỳ vọng: MATCH.
~~~

Nếu query bằng hai dot-path độc lập, A có thể match sai. Nếu dùng <code>elemMatch</code>, A không match và B match.

### 22.3. Test cập nhật song song

1. Insert một đơn <code>CREATED, version=7</code>.
2. Hai worker cùng yêu cầu cập nhật dựa trên version 7.
3. Một worker confirm, worker còn lại cancel.
4. Xác minh chỉ một thao tác có thể thắng theo filter status/version.
5. Đọc dữ liệu cuối, xác định version tăng đúng một lần.
6. Test thêm trường hợp timeout sau ghi: ứng dụng phải đối soát thay vì xem exception là rollback.

### 22.4. Test upsert, findAndModify và tenant scope

- Cho hai thread upsert cùng business key có unique index, xác minh không có hai document trùng.
- Claim một job PENDING từ hai worker cùng lúc, kiểm tra chỉ một worker có thể claim cùng job ở cùng trạng thái/lease.
- Bỏ tenant scope trong một test âm tính để chứng minh nguy cơ, sau đó xác minh code production không cho thao tác ấy.
- Tạo document thiếu field và explicit null để kiểm tra predicate.
- Tạo hai đơn cùng createdAt để test sort tie-breaker.

### 22.5. Kiểm tra độ mới và query plan

Với filter/sort/limit tương đương lệnh Java, chạy <code>explain("executionStats")</code> bằng công cụ MongoDB. Theo dõi keys/docs examined, nReturned, blocking sort, thời gian server, số byte/đối tượng Java và độ trễ p95 khi tăng concurrency.

Không dùng một lần test xanh trên vài document làm bằng chứng hiệu năng ở production. Dữ liệu test cần phản ánh tỷ lệ tenant, status, kích thước array và tần suất ghi.

## 23. Những lỗi phổ biến và cách nhận biết

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Query property Java nhưng dùng raw Document mà không map field BSON | Query trả rỗng hoặc sai | Chọn typed query hoặc tên BSON nhất quán |
| Dùng <code>is(null)</code> như phép kiểm tra chỉ explicit null | Match cả field missing | Xác định rõ null/missing và test |
| Tenant filter chỉ áp dụng một nhánh OR | Có thể đọc dữ liệu tenant khác | AND tenant với toàn bộ biểu thức OR |
| Lấy 20 bản ghi rồi Java mới lọc | Trả thiếu kết quả hợp lệ | Lọc tại server trước sort/limit |
| Sort chỉ theo timestamp | Thứ tự trang không ổn định | Thêm ID tie-breaker |
| Skip quá sâu | Tốn scan, dễ lặp/bỏ sót khi dữ liệu thay đổi | Keyset pagination nếu phù hợp |
| Dùng <code>save()</code> trên partial entity | Có thể mất field chưa tải | Dùng DTO và operator Update |
| Dùng updateMulti thay updateFirst | Sửa nhiều document ngoài ý định | Đặt scope/cardinality rõ |
| Upsert thiếu unique index business key | Race tạo hai document trùng nghiệp vụ | Unique index và idempotency |
| Cho rằng modified=0 là not found | Bỏ qua matched=1/no-op | Xem cả hai bộ đếm |
| Dùng inc khi retry không có dedupe | Counter tăng hai lần | Operation ID, CAS, outbox |
| Trộn manual version với @Version | Mapping/concurrency khó dự đoán | Một chiến lược version thống nhất |
| findAndModify claim job không có lease | Job mắc kẹt nếu worker chết | Lease/owner/attempt ID |
| Array filter dựa trên SKU không duy nhất | Có thể sửa nhiều phần tử | Line ID hoặc constraint |
| Regex người dùng trực tiếp | Query tốn tài nguyên hoặc sai nghĩa | Validate, quote, rate limit, index/search |
| Dùng @Transactional để hứa atomicity đa kho | MongoDB rollback không đảo Redis/Cassandra/Neo4j | Outbox/saga và hợp đồng nhất quán |
| Chỉ mock MongoTemplate | Bỏ sót mapping/index/array semantics | Integration test với MongoDB thật |

### 23.1. Một bộ metric tối thiểu

- Operation name cố định, không dùng orderId làm metric label.
- p50/p95/p99 của truy vấn và cập nhật.
- Matched/modified/upserted count theo loại operation.
- Retry attempts, timeout, duplicate key và optimistic conflict.
- Số row/document trả, bytes truyền nếu đo được.
- MongoDB keys/docs examined và chỉ mục sử dụng.
- Connection pool wait, server selection, throughput/CPU/GC của Java.

Tránh log raw URI chứa mật khẩu, token, dữ liệu thanh toán hoặc những giá trị có thông tin cá nhân. Cần có runbook cho lỗi mapping, query scan, write timeout và migration index.

## 24. Bài tập thực hành: xây OrderRepository với Query–Criteria–Update

**Bối cảnh:** Order Service Java có collection orders và jobs trong MongoDB. Người học triển khai truy vấn và cập nhật bằng Spring Data, không dùng Java Stream để lọc toàn collection.

### Phần A — Tạo truy vấn

~~~java
interface OrderQueryPort {
    List<OrderDocument> recentPaid(
            String tenantId,
            String customerId,
            Instant fromInclusive,
            int pageSize);

    Optional<OrderDocument> findOne(
            String tenantId,
            String orderId);

    List<OrderDocument> findWithLine(
            String tenantId,
            String sku,
            int minQuantity);
}
~~~

Yêu cầu:

1. Mọi query có tenant scope từ auth context.
2. <code>recentPaid</code> lọc customerId, status, createdAt; sort theo createdAt DESC, ID DESC; limit có giới hạn trên.
3. Dùng projection phù hợp danh sách, không lưu lại partial entity.
4. <code>findWithLine</code> dùng <code>elemMatch</code>.
5. Viết một truy vấn OR có dấu ngoặc đúng, test missing/null và range.
6. Nêu index đề xuất, đo explain và chi phí đọc.

### Phần B — Cập nhật

~~~java
interface OrderUpdatePort {
    boolean confirmIfExpected(
            String tenantId,
            String orderId,
            long expectedVersion);

    long archiveExpired(
            String tenantId, Instant cutoff);

    boolean upsertProductProjection(
            String tenantId, String externalId);

    Optional<JobDocument> claimPendingJob(
            String workerId, Instant now);
}
~~~

Chọn đúng API:

- <code>confirmIfExpected</code>: <code>updateFirst</code> với ID, tenant, status và version.
- <code>archiveExpired</code>: <code>updateMulti</code> giới hạn rõ theo tenant và thời gian.
- <code>upsertProductProjection</code>: <code>upsert</code> với <code>setOnInsert</code> và unique business key.
- <code>claimPendingJob</code>: <code>findAndModify</code> với sort và lease.

### Phần C — Tạo lỗi có chủ đích

1. Hai request cùng confirm version 7.
2. Client sửa tenantId trong request.
3. Order có SKU ở dòng 1 và quantity lớn ở dòng 2.
4. Hai upsert cùng key ở hai thread.
5. Lệnh tăng counter bị timeout sau khi server có thể đã áp dụng.
6. Job được claim rồi worker crash.
7. Trang sâu dùng skip so với keyset.
8. Query không có index và projection trả dữ liệu lớn.

### Phần D — Báo cáo

| Tiêu chí | Bằng chứng |
|---|---|
| Mapping | @Document, @Field, BSON document mẫu, test round-trip |
| Query | Equality/range/AND/OR, nested, elemMatch, null/missing |
| Page/sort | Khóa phụ ổn định, pageSize giới hạn và cursor đúng |
| Update | Chọn đúng updateFirst/updateMulti/upsert/findAndModify |
| Concurrency | Version guard, kiểm thử hai writer |
| Idempotency | Retry/timeout có operation ID |
| Security | Tenant scope, whitelist, không lộ secrets |
| Performance | Index, explain, docs/keys examined, p95 |
| Integration | Test MongoDB thật, không phá production |
| Ranh giới | Không hứa transaction chung với ba kho NoSQL còn lại |

**Tiêu chí đạt:** repository gửi đúng filter tới MongoDB, cập nhật chính xác field cần đổi, phân biệt matched/modified và hành vi upsert/claim, bảo vệ đồng thời, xử lý retry an toàn và có kết quả kiểm thử/đo đạc.

## 25. Câu hỏi tự đánh giá

1. Criteria, Query và Update khác nhau ở trách nhiệm nào?
2. Khi nào một Query mới thực sự được thực thi?
3. Với @Field("customer_id"), Criteria.where("customerId") map ra sao khi query typed entity?
4. Raw Document và mapped OrderDocument khác nhau ở đâu khi chọn tên field?
5. is(null) có phân biệt explicit null và missing không?
6. Làm sao viết tenant AND (FAILED OR PENDING cũ) cho đúng?
7. Vì sao cần elemMatch khi hai điều kiện phải thuộc cùng phần tử array?
8. Projection giảm những chi phí nào và không giảm điều gì nếu thiếu index?
9. Vì sao không save entity chỉ được tải một phần?
10. Vì sao sort createdAt cần ID làm khóa phụ?
11. Điều kiện keyset pagination với createdAt DESC và id DESC là gì?
12. updateFirst và updateMulti khác nhau ở phạm vi?
13. modifiedCount=0 có nghĩa document không tồn tại không?
14. Upsert dùng setOnInsert trong trường hợp nào?
15. Vì sao concurrent upsert vẫn cần unique index?
16. Khi nào findAndModify tốt hơn cặp find + update?
17. Vì sao job claim cần lease và idempotency?
18. Version guard ngăn lost update như thế nào?
19. @Version và manual inc(version) có thể trộn tùy ý không?
20. $inc nguyên tử có idempotent dưới retry sau timeout không?
21. unset khác set(null) thế nào?
22. Array filter theo SKU có thể sửa nhiều phần tử không?
23. MongoTransactionManager có rollback Redis và Neo4j không?
24. Khi nào nên chuyển từ Query sang Aggregation?
25. Mock MongoTemplate không kiểm tra được những ngữ nghĩa nào?
26. nReturned=20 nhưng docsExamined=500000 cho thấy điều gì?
27. Vì sao write timeout chưa chắc là rollback?
28. Regex từ người dùng có rủi ro hiệu năng/bảo mật nào?
29. Vì sao việc bỏ tenantId khỏi filter update nguy hiểm hơn một lỗi tìm kiếm thông thường?
30. Những metric nào cần theo dõi để biết query hoặc update đang suy giảm?

**Kết luận:** <code>Criteria</code> diễn đạt điều kiện; <code>Query</code> kết hợp filter, sort, projection và phân trang; <code>Update</code> điều khiển phép thay đổi document. <code>updateFirst</code>, <code>updateMulti</code>, <code>upsert</code> và <code>findAndModify</code> có **ngữ nghĩa khác nhau** và cần được chọn theo yêu cầu nghiệp vụ. Một repository MongoDB đáng tin cậy phải mapping đúng tên field/type, dùng tenant filter, sort/limit hợp lý, update có điều kiện/version, index đo được, idempotency khi retry và integration test với MongoDB thật. Những cơ chế này không tự tạo transaction đa kho với Redis, Cassandra hoặc Neo4j.
