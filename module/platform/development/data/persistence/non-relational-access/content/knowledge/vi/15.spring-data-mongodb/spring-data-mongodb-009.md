# Quản lý chỉ mục có chủ đích và tránh giả định được tạo tự động

Một lập trình viên Java nhìn thấy `@Indexed(unique = true)` trên entity Spring Data MongoDB và kết luận: “MongoDB đã chặn trùng email”. Kết luận này **có thể sai**. Annotation là **khai báo metadata về chỉ mục mong muốn**; chỉ mục chỉ thực sự bảo vệ dữ liệu khi được tạo thành công trong đúng collection và có đặc tính mong đợi. Nếu ứng dụng không bật cơ chế tạo index tự động, không có migration tạo index, hoặc việc tạo index thất bại, các lệnh `save()` vẫn có thể ghi hai document với cùng email.

Bài thuộc chương **Spring Data MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, vốn hướng dẫn ứng dụng Java truy cập document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j. Tại đây ta tập trung vào **quản lý chỉ mục trong Spring Data MongoDB một cách có chủ đích**: thiết kế theo truy vấn, sử dụng annotation đúng ngữ nghĩa, tự động so với lập trình tạo index, kiểm tra trạng thái thực trên database, lập kế hoạch migration và kiểm soát hiệu năng/độ bền/nhất quán. Những nguyên tắc về ràng buộc dữ liệu và bảo vệ truy vấn vẫn hữu ích khi đánh giá các hệ NoSQL khác, nhưng API và khả năng tạo index của chúng **không giống** MongoDB.

> **Nguyên tắc cốt lõi:** `@Indexed` hay `@CompoundIndex` không phải bằng chứng rằng index đã tồn tại. **Database index đang hoạt động** mới là cơ sở để mong đợi unique constraint và tối ưu truy vấn. Cả việc tồn tại index lẫn truy vấn thực sự **sử dụng** index đều cần được kiểm chứng riêng.

## 1. Chỉ mục là một phần của hợp đồng lưu trữ, không chỉ là tối ưu

MongoDB có index mặc định trên `_id`. Các index khác phục vụ hai nhu cầu:

1. **Tìm dữ liệu nhanh hơn:** lọc theo `tenantId`, `status`, `createdAt` và sắp xếp đơn hàng mới nhất.
2. **Bảo vệ bất biến:** không cho hai tài khoản đang hoạt động trong cùng tenant dùng cùng `emailNormalized`.

Hai nhu cầu đó liên quan nhưng không thể thay thế nhau. Nếu bỏ index tìm kiếm, API vẫn có thể trả kết quả đúng nhưng phải quét nhiều document. Nếu bỏ **unique index** mà ứng dụng trông cậy để bảo vệ khóa nghiệp vụ, hai request chạy đồng thời có thể tạo dữ liệu **sai**.

| Mục tiêu | Ví dụ truy vấn/bất biến | Index gợi ý | Rủi ro khi không có |
| --- | --- | --- | --- |
| Tra cứu theo ID | `findById("u42")` | `_id` (MongoDB tạo mặc định) | Không có đối tượng theo ID là tình huống nghiệp vụ; không nên tự tạo thêm index trùng `_id` |
| Tìm hồ sơ tenant | `tenantId=t1, active=true` | Index ghép theo access pattern | Quét nhiều hồ sơ và lọc |
| Danh sách đơn mới nhất | `tenantId=t1,status=PAID`, sort `placedAt DESC,_id DESC` | `{tenantId:1,status:1,placedAt:-1,_id:-1}` | Sort tốn tài nguyên, offset sâu chậm |
| Email duy nhất theo tenant | Mỗi tenant tối đa một user `active=true` cho một email | Unique compound + partial filter nếu đúng chính sách | Race tạo hai tài khoản trùng |
| Xóa hồ sơ theo thời hạn | `purgeAfter` xác định ngày đủ điều kiện xóa | TTL trên một trường BSON Date | Không tự purge, hoặc hiểu sai thời điểm xóa |
| Truy vấn vị trí / full text | Tìm gần vị trí / tìm từ khóa | 2dsphere / text index khi được hỗ trợ | Lệnh có thể lỗi hoặc không đạt hiệu năng yêu cầu |

**Không phải càng nhiều index càng tốt.** Mỗi insert, update hoặc delete có thể phải bảo trì thêm các index liên quan; index chiếm bộ nhớ và đĩa, làm tăng công việc tạo bản sao, backup và migration. Thiết kế index phải xuất phát từ **truy vấn thật, dữ liệu thật và bất biến nghiệp vụ**.

## 2. Ba lớp cần phân biệt trong Spring Data MongoDB

```mermaid
flowchart TD
    A["Java entity: @Document, @Indexed, @CompoundIndex"] --> B["Spring Data mapping metadata / IndexResolver"]
    B --> C{"Có quy trình tạo index được kích hoạt?"}
    C -->|Có| D["Gửi createIndexes/createIndex tới MongoDB"]
    C -->|Không| E["Chỉ có metadata trong mã nguồn"]
    D --> F{"Server tạo/thừa nhận index thành công?"}
    F -->|Có| G["Index hiện diện trong collection"]
    F -->|Lỗi| H["Index không đạt hợp đồng; sửa và kiểm chứng"]
    G --> I["Kiểm tra getIndexes/getIndexInfo"]
    I --> J["Dùng explain đo kế hoạch của truy vấn"]
```

**Lớp 1 — Metadata trên entity:** `@Indexed` và `@CompoundIndex` mô tả mong muốn. Chúng không phải lời gọi trực tiếp tới database mỗi khi bạn gọi `save`.

**Lớp 2 — Quy trình tạo/chỉnh index:** có thể là tính năng tự động khi đã bật, `IndexOperations` được gọi có chủ đích, migration job, hoặc tập lệnh vận hành. Nhiều ứng dụng production chọn migration độc lập để kiểm soát thời điểm tạo và tải.

**Lớp 3 — Trạng thái thực tế và đường thực thi:** `getIndexes()` xác minh index tồn tại; `explain` giúp biết MongoDB có chọn nó cho một truy vấn cụ thể không. Một index tồn tại vẫn có thể không được dùng vì bộ lọc, thứ tự sort, collation, mức chọn lọc hoặc shard routing không phù hợp.

Không bao giờ suy từ `findByEmail(...)` trên repository rằng Spring tự tạo index cho trường email. **Tên phương thức repository mô tả cách xây truy vấn**, không phải DDL.

## 3. Từ Spring Data MongoDB 3.0: auto-index creation mặc định tắt

Theo tài liệu Spring Data MongoDB, từ **3.0** việc tạo index dựa trên annotation **phải được bật tường minh**; mặc định là **tắt**. Mục đích là tránh tác động không được kiểm soát của việc tạo index lên vòng đời collection và hiệu năng. Khi được bật, Spring Data có thể tạo index cho tập entity `@Document` ban đầu lúc ứng dụng khởi động và khi một loại entity được truy cập lần đầu. Cơ chế này không được xem là công cụ migration đầy đủ.

### 3.1. Cấu hình trong Spring Boot

Ví dụ `application.yml` khi đội dự án quyết định **không** tự tạo index ở runtime:

```yaml
spring:
  data:
    mongodb:
      auto-index-creation: false
```

Đây là cấu hình rõ chủ đích, phù hợp khi index được quản lý bằng một quy trình migration độc lập. Nếu môi trường phát triển thật sự muốn Spring Data tự tạo index để thử nghiệm, có thể chủ động bật:

```yaml
spring:
  data:
    mongodb:
      auto-index-creation: true
```

**Nhưng bật trong development không có nghĩa nên bật trong production.** Nếu nhiều instance khởi động đồng thời, có thể cùng thử kiểm tra/tạo index, làm migration trở thành một side effect của quá trình deploy. Tạo unique index trên collection đã chứa dữ liệu trùng sẽ thất bại. Việc tạo index trên collection lớn còn có chi phí và điều kiện vận hành riêng.

Tên property và cơ chế tự cấu hình phải được xác nhận với **phiên bản Spring Boot/Spring Data đang dùng**, đặc biệt nếu ứng dụng tự định nghĩa `MongoMappingContext`, `MongoTemplate` hoặc cấu hình thay thế auto-configuration.

### 3.2. Tự cấu hình MongoDB bằng Java

Khi dùng `AbstractMongoClientConfiguration`, có thể override:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.config.AbstractMongoClientConfiguration;

@Configuration
public class MongoConfiguration extends AbstractMongoClientConfiguration {
    @Override
    protected String getDatabaseName() {
        return "learning";
    }

    @Override
    protected boolean autoIndexCreation() {
        return false;
    }

    // MongoClient, credentials, URI, TLS và các thiết lập khác
    // do cấu hình môi trường/tầng hạ tầng quản lý.
}
```

Nếu dự án có cơ chế cấu hình `MongoClient` và mapping khác, chỉ cần kiểm tra đúng đường cấu hình của dự án; **không** tạo thêm một configuration thứ hai gây trùng bean để “bật index”. Với ví dụ cấu hình này, `false` thể hiện rằng index được tạo **ngoài cơ chế annotation tự động**.

### 3.3. Tại sao không thể chỉ dựa vào auto-index?

Tài liệu Spring Data nêu rõ cơ chế tự động không bảo đảm tự tạo lại index cho collection bị xóa rồi tạo lại **trong lúc ứng dụng vẫn chạy**. Hơn nữa, quy trình tự động không giải quyết đầy đủ:

- Migration từ index cũ sang index mới có tên, key, collation hoặc options khác.
- Làm sạch dữ liệu trùng trước khi bật unique index.
- Lập kế hoạch index build cho collection lớn ở nhiều replica/shard.
- Giám sát tiến độ, rollback và điều kiện sẵn sàng trước khi traffic tăng.
- Bảo đảm tất cả môi trường triển khai có **cùng đặc tả index** được phê duyệt.

Vì vậy, auto-index có thể hữu ích cho bài tập hoặc một số ứng dụng nhỏ, nhưng production nên có một **hợp đồng vận hành và kiểm chứng rõ ràng**.

## 4. Khai báo index trên entity: đọc annotation đúng ngữ nghĩa

Giả sử dịch vụ quản lý hồ sơ người học. Chính sách: email đã chuẩn hóa phải duy nhất cho **tài khoản đang hoạt động trong cùng tenant**; tài khoản xóa mềm có thể giữ dữ liệu để phục hồi theo thời hạn.

```java
import java.time.Instant;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.Indexed;

@Document(collection = "users")
@CompoundIndex(
    name = "uq_active_email_by_tenant_v1",
    def = "{ 'tenantId': 1, 'emailNormalized': 1 }",
    unique = true,
    partialFilter = "{ 'active': true }"
)
public class UserDocument {
    @MongoId(FieldType.STRING)
    private String id;

    private String tenantId;
    private String emailNormalized;
    private String displayName;
    private boolean active;
    private long version;
    private Instant createdAt;
    private Instant deletedAt;

    @Indexed(name = "idx_user_purge_after_v1", expireAfter = "0s")
    private Instant purgeAfter;

    // Constructor, accessor và mapping conventions tùy dự án.
}
```

Đây là ví dụ **entity metadata**, không chứng minh index đã được tạo. Có một số điểm cần đọc kỹ:

- `@Document(collection = "users")` xác định collection sử dụng cho entity, đồng thời giúp Spring Data nhận diện loại persistent entity để xử lý metadata.
- `@MongoId(FieldType.STRING)` yêu cầu `id` lưu dưới dạng BSON string ở `_id`, tránh những nhầm lẫn chuyển kiểu khi sử dụng ID là chuỗi. Nếu dùng `@Id` hoặc `ObjectId`, phải thống nhất schema và codec tương ứng.
- `@CompoundIndex` khai báo một chỉ mục ghép theo `tenantId` và `emailNormalized`. `unique=true` làm MongoDB từ chối các giá trị index trùng trong tập được ràng buộc.
- `partialFilter` giới hạn **những tài liệu được đưa vào index** ở `active: true`; nó không phải điều kiện lọc tự động cho mọi câu query repository.
- `@Indexed(expireAfter = "0s")` trên `purgeAfter` mô tả TTL index tại **thời điểm lưu trong field** (nếu field được ánh xạ thành BSON Date hợp lệ). TTL monitor xóa document đủ điều kiện theo lịch, **không đúng mili-giây** và không tự kiểm tra legal hold hay cleanup dữ liệu bên ngoài MongoDB.

### 4.1. Khóa chính `_id` đã có unique index

Không cần thêm `@Indexed(unique = true)` cho một trường đã được ánh xạ thành `_id` chỉ để “đảm bảo duy nhất”: MongoDB đã tạo unique index `_id` mặc định. Tạo thêm index trùng chỉ thêm độ phức tạp.

Ngược lại, khóa nghiệp vụ `tenantId+emailNormalized` **không** tự duy nhất chỉ vì entity có `@Id`. Cần unique index trên đúng tập field, đúng collection và đúng điều kiện.

### 4.2. Không quên trạng thái mặc định trong partial unique index

Nếu `active` là primitive boolean và bản ghi cũ không có field `active`, Spring khi đọc có thể cho một giá trị mặc định khác mục tiêu nghiệp vụ; còn MongoDB partial index chỉ xét dữ liệu **đang lưu trên server**. Những document thiếu `active` **không nằm** trong `{active:true}`, và có thể có email trùng mà không bị index này cản.

Trước khi dựa vào partial unique index:
1. Backfill/chuẩn hóa `active` cho dữ liệu cũ.
2. Bảo đảm mọi đường tạo user chủ động ghi `active:true`.
3. Đánh giá restore tài khoản xóa mềm khi email đã được tái sử dụng.
4. Kiểm tra query thực tế có lọc `active:true` khi muốn sử dụng index đó.

Nếu chính sách **không cho** tái sử dụng email sau xóa mềm, không nên dùng partial index để vô tình nới lỏng ràng buộc. Khi đó một unique compound index không partial có thể phù hợp hơn.

### 4.3. Mapping tên field có thể khác tên property Java

`@Field("email_normalized")` ánh xạ property Java `emailNormalized` sang tên BSON `email_normalized`. Phải hiểu liệu định nghĩa index, query template và script migration đang dùng **tên property** hay **tên field được lưu**. Với các API Spring Data có mapping metadata, tên thường được ánh xạ; nhưng lệnh `mongosh` chạy trực tiếp cần dùng **tên field BSON thực tế**. Cách an toàn là xác nhận `getIndexes()` và một document thật sau khi áp dụng schema mapping.

Không đổi annotation `@Field` mà không migration cả **dữ liệu lưu, index và truy vấn** tương ứng.

## 5. Những loại annotation index khác và khi nào nên dùng

Không nên phủ `@Indexed` lên mọi property để “phòng trường hợp cần tìm kiếm”. Hãy phân biệt các loại được Spring Data MongoDB hỗ trợ:

| Khai báo | Tính chất | Dùng khi |
| --- | --- | --- |
| `@Indexed` | Index theo một property, có tùy chọn unique/partial/TTL | Truy vấn thực sự thường lọc theo một field |
| `@CompoundIndex` | Index ghép nhiều field và hướng sắp xếp | Lọc theo tenant/status rồi sort theo thời gian |
| `@TextIndexed` | Đưa field vào text index của collection | Dùng khả năng text search cổ điển phù hợp MongoDB |
| `@GeoSpatialIndexed` | Geo index theo kiểu dữ liệu/địa lý | Truy vấn khoảng cách/vùng hình học |
| `@HashIndexed` | Hashed index trên field | Một số access pattern/shard key dùng hashed |
| `@WildcardIndexed` | Index theo cấu trúc field động | Trường metadata có cấu trúc thay đổi, cần đánh đổi dung lượng và chi phí |

Một số lưu ý:

- MongoDB có **giới hạn về text index theo collection**; đừng đánh dấu nhiều field rồi kỳ vọng nhiều text index độc lập cho cùng collection. Nên xem use case full-text cụ thể và khả năng tìm kiếm chuyên dụng nếu cần.
- Hashed index phù hợp một số cách phân bố khóa, **không** biến thành unique index cho bất biến nghiệp vụ và có giới hạn đối với các kiểu truy vấn range.
- Wildcard index không phải biện pháp “đánh index hết để query gì cũng nhanh”, cũng không tự giải quyết compound sort và uniqueness cho mọi field.
- Với property kiểu `Map` có key động, `IndexResolver` thường **bỏ qua** mapping map nếu không có `@WildcardIndexed` vì không biết tên key tĩnh cần tạo index. Một annotation trên một property khác không thể bảo đảm các key động đều có index phù hợp.
- Index trên field ở embedded document có thể cần prefix/nested path; kiểm tra tên index và path thực tại database.

## 6. Chỉ mục ghép được thiết kế từ truy vấn, không phải từ số field

Ví dụ collection `orders` phục vụ API:

```text
GET /tenants/t1/orders?status=PAID&limit=20
Sort: placedAt giảm dần, _id giảm dần
```

Query MongoDB sau khi Spring Data mapping:

```javascript
db.orders.find({
  tenantId: "t1",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20);
```

Một ứng viên index:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, placedAt: -1, _id: -1 },
  { name: "idx_order_feed_tenant_status_time_id_v1" }
);
```

Dùng `@CompoundIndex`:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
@CompoundIndex(
    name = "idx_order_feed_tenant_status_time_id_v1",
    def = "{ 'tenantId': 1, 'status': 1, 'placedAt': -1, '_id': -1 }"
)
public class OrderDocument {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private Instant placedAt;
    // Các field đơn hàng khác...
}
```

**Thứ tự field có ý nghĩa.** Bộ lọc equality theo `tenantId` và `status` thường hợp với các field prefix; phần `placedAt, _id` hỗ trợ thứ tự khi cùng filter. Nhưng nếu API cần lọc `customerId`, một index không chứa field đó có thể không tối ưu. Hãy đo với các tập giá trị phổ biến, ít phổ biến, tenant lớn và tenant nhỏ.

**Không nhầm index được tạo với index được dùng:** nếu query dùng expression biến đổi, sort khác thứ tự, collation không khớp hoặc bộ tối ưu thấy scan rẻ hơn, plan có thể không chọn index này. Tối ưu truy vấn là hoạt động riêng sau migration.

### 6.1. `LIMIT 20` không đảm bảo chỉ đọc 20 tài liệu

Nếu thiếu index hỗ trợ sort, MongoDB có thể phải đọc rất nhiều đơn rồi sắp xếp để tìm 20 đơn mới nhất. Với index phù hợp, đường truy cập có thể ngắn hơn nhiều. Để đánh giá cần xem `explain("executionStats")`, tổng `keysExamined`, `docsExamined`, các bước `SORT` và latency thực.

Index còn có **chi phí ghi**; một collection ghi hàng trăm nghìn event/phút có thể không phù hợp với hàng chục index ít được sử dụng.

## 7. Tạo index có chủ đích bằng `MongoTemplate` và `IndexOperations`

Ngoài annotation, Spring Data cung cấp `IndexOperations` để tạo, liệt kê và quản lý index. Đối với code hiện đại, `createIndex(IndexDefinition)` là API phù hợp; `ensureIndex(...)` vẫn xuất hiện trong nhiều tài liệu/bản cũ nhưng đã **bị deprecated từ Spring Data MongoDB 4.5** và được thay bằng `createIndex(...)`.

Ví dụ dưới dùng **Spring Data MongoDB 4.5+ / 5.x** và giả định có `MongoTemplate` được Spring cấu hình, entity `OrderDocument` với collection `orders`:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.Index;
import org.springframework.data.mongodb.core.index.IndexOperations;

public final class OrderIndexDefinitions {
    private OrderIndexDefinitions() {}

    public static String createOrderFeedIndex(MongoTemplate template) {
        IndexOperations indexOps = template.indexOps(OrderDocument.class);

        Index definition = new Index()
            .on("tenantId", Sort.Direction.ASC)
            .on("status", Sort.Direction.ASC)
            .on("placedAt", Sort.Direction.DESC)
            .on("_id", Sort.Direction.DESC)
            .named("idx_order_feed_tenant_status_time_id_v1");

        return indexOps.createIndex(definition);
    }
}
```

**Điều chương trình này không làm:**

- Không phân tích mọi query hiện hữu và tự thiết kế index tối ưu.
- Không tự xóa index thừa hoặc đổi options của index cũ.
- Không đảm bảo tạo thành công khi collection đã chứa dữ liệu vi phạm uniqueness.
- Không đảm bảo rằng chỉ vì `createIndex` trả tên index thì mọi query cần thiết sẽ dùng nó.
- Không tự giới hạn chi phí index build nếu lệnh chạy ngay lúc API bắt đầu nhận tải.

Với các ứng dụng Spring Data cũ hơn, API `ensureIndex(...)` có ngữ nghĩa tạo index nếu chưa có; hãy chọn API theo **phiên bản thư viện thực tế**, không copy nguyên ví dụ mà không kiểm tra dependency.

### 7.1. Tạo unique partial index bằng Java

Ví dụ dùng API programmatic, với index cho email của tài khoản active:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;
import org.springframework.data.mongodb.core.index.PartialIndexFilter;
import org.springframework.data.mongodb.core.query.Criteria;

String indexName = mongoTemplate.indexOps(UserDocument.class).createIndex(
    new Index()
        .on("tenantId", Sort.Direction.ASC)
        .on("emailNormalized", Sort.Direction.ASC)
        .unique()
        .partial(PartialIndexFilter.of(Criteria.where("active").is(true)))
        .named("uq_active_email_by_tenant_v1")
);
```

Nếu entity cũng có `@CompoundIndex` khai báo **chính xác cùng một index**, không nhất thiết phải gọi **cả cơ chế auto và cơ chế thủ công** ở mỗi lần startup. Một nguồn định nghĩa rõ ràng giúp tránh drift và va chạm tên/options. Dù MongoDB xử lý nhiều yêu cầu tạo cùng đặc tả theo cơ chế riêng, không nên dùng hành vi này để thay thế migration có kiểm soát.

**Không kết hợp partial index và sparse index mà không kiểm tra giới hạn MongoDB/Spring Data**; hai thuộc tính đó có các hạn chế kết hợp. Với index partial, filter phải phù hợp logic nghiệp vụ và query muốn dùng index cần đáp ứng điều kiện mà planner có thể chứng minh.

### 7.2. TTL index qua API

Giả sử `purgeAfter` là BSON Date và chỉ được đặt khi user đã đủ điều kiện purge:

```java
import java.time.Duration;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;

mongoTemplate.indexOps(UserDocument.class).createIndex(
    new Index()
        .on("purgeAfter", Sort.Direction.ASC)
        .expire(Duration.ZERO)
        .named("idx_user_purge_after_v1")
);
```

TTL với `expire(Duration.ZERO)` tương đương yêu cầu xóa sau khi thời điểm trong field đã qua theo quy tắc của MongoDB. Nhưng TTL monitor **không phải timer chính xác**. Nó chỉ xóa document trong collection, không tự xóa cache Redis, feed Cassandra, node Neo4j hoặc các bản backup. Một trường hợp có legal hold phải được xử lý ở **chính sách dữ liệu** trước khi đặt thời điểm purge.

**Không dùng TTL compound index tùy ý** để mong một index vừa hỗ trợ nhiều field lọc vừa thực hiện TTL. MongoDB có giới hạn cụ thể về cấu trúc index TTL; thường cần index riêng trên field Date và index ghép riêng cho truy vấn đọc.

## 8. Tận dụng metadata annotation bằng `IndexResolver` nhưng vẫn kiểm soát lúc chạy

Khi muốn dùng annotation làm **nguồn định nghĩa** nhưng không bật auto-index theo lifecycle mặc định, Spring Data cung cấp `MongoPersistentEntityIndexResolver`:

```java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.IndexOperations;
import org.springframework.data.mongodb.core.index.IndexResolver;
import org.springframework.data.mongodb.core.index.MongoPersistentEntityIndexResolver;
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;
import org.springframework.data.mapping.context.MappingContext;

public final class UserIndexCreator {
    public static void createDeclaredIndexes(MongoTemplate template) {
        MappingContext<? extends MongoPersistentEntity<?>,
                       MongoPersistentProperty> mappingContext =
            template.getConverter().getMappingContext();

        IndexResolver resolver =
            new MongoPersistentEntityIndexResolver(mappingContext);

        IndexOperations operations = template.indexOps(UserDocument.class);
        resolver.resolveIndexFor(UserDocument.class)
            .forEach(operations::createIndex);
    }
}
```

Ý nghĩa:

1. Spring mapping context biết các entity và mapping annotation.
2. Resolver chuyển metadata annotation thành các `IndexDefinition` tương ứng.
3. `IndexOperations` thực hiện lời gọi tạo index ở database.
4. Ứng dụng phải tự **chọn thời điểm** chạy và kiểm tra kết quả/exception.

Có thể kích hoạt ở một pha deploy hoặc trong một migration process sau khi môi trường được chuẩn bị. Spring Data cũng đưa ví dụ tạo sau `ContextRefreshedEvent`; nhưng **“sau khi context sẵn sàng” không đồng nghĩa “trước mọi request”** trong mọi kiến trúc. Nếu yêu cầu không được nhận traffic khi index còn thiếu, cần ràng buộc readiness/rollout cho đúng môi trường.

### 8.1. IndexResolver không hiểu mọi field động

Đối với property kiểu `Map<String, Object>` với key tùy ý, resolver không thể suy ra tên index tĩnh cho mọi key. Theo tài liệu Spring Data, nó có thể bỏ qua các property map trừ khi có `@WildcardIndexed`. Vì vậy “entity có map metadata + @Document” không tự tạo index cho `metadata.level`, `metadata.region` và mọi khóa khác.

Nếu nghiệp vụ có một vài field cụ thể hay lọc, có thể mô hình hóa schema hoặc tạo index cho các field cần thiết bằng migration. Wildcard index phải được đo: chi phí ghi/đĩa và khả năng hỗ trợ sort/constraint không tương đương index ghép được thiết kế cho một truy vấn cụ thể.

## 9. Chiến lược production: migration index thay vì tạo ngầm khi mở service

Đối với hệ thống có nhiều instance, auto-index trên runtime chứa những bất định: thứ tự khởi động, thời gian xây index, thay đổi options, tạo collection động, quyền DDL và lỗi có dữ liệu trùng. Một phương án minh bạch:

```mermaid
flowchart LR
    A["Định nghĩa access pattern + index spec"] --> B["Preflight dữ liệu, quota và topology"]
    B --> C["Chạy migration/DBA job có owner"]
    C --> D["Xác nhận index keys/options trên server"]
    D --> E["Đo explain/latency trên workload"]
    E --> F["Rollout ứng dụng phụ thuộc index"]
    F --> G["Giám sát, rollback có kế hoạch"]
```

Ví dụ kế hoạch thay index phục vụ list đơn hàng:

| Bước | Công việc | Tiêu chí hoàn tất |
| --- | --- | --- |
| 1. Thiết kế | Ghi rõ query, index key, hướng sort, tên, options | Được review cả hiệu năng lẫn write overhead |
| 2. Kiểm tra dữ liệu | Kiểm tra bản ghi thiếu field/null, trùng email, kích thước collection | Có kế hoạch sửa dữ liệu vi phạm |
| 3. Chuẩn bị | Kiểm tra quyền DDL, dung lượng, topology replica/shard, tải | Đủ tài nguyên và lịch triển khai |
| 4. Tạo | Chạy create index với tên versioned, không từ mỗi app replica | Theo dõi job và error từ MongoDB |
| 5. Kiểm chứng | Đọc `getIndexes()`/`getIndexInfo()`; kiểm tra key, unique, partial filter, TTL, collation | Index hiện diện đúng **đặc tả**, không chỉ đúng tên |
| 6. Đo truy vấn | `explain("executionStats")` trên query thật và test tải | Plan/latency có lợi, không gây thoái hóa write |
| 7. Phát hành | Bật code phụ thuộc index; theo dõi error rate và resource | Không phát sinh duplicate hoặc timeout bất thường |
| 8. Dọn index cũ | Sau quan sát đủ thời gian, xác nhận không còn query sử dụng | Có rollback plan, tránh drop index đang được dùng |

**Không coi migration có trạng thái “đã chạy” là bằng chứng thành công** nếu DDL thất bại giữa chừng hoặc target collection khác. Lưu schema/index version và kết quả kiểm chứng; nếu phát hiện thiếu index duy nhất quan trọng, lựa chọn **fail-fast/readiness không đạt** thường an toàn hơn nhận traffic và tạo dữ liệu sai.

### 9.1. Vì sao “tự tạo index trên mỗi instance lúc startup” dễ gây sự cố?

Giả sử 30 instance Java cùng khởi động sau một lần deploy. Nếu mỗi instance cố tạo unique index trên collection hàng chục triệu document:

- Các yêu cầu DDL cạnh tranh và tăng công việc kiểm tra/index build.
- Lỗi do trùng dữ liệu có thể làm nhiều instance cùng fail startup.
- Traffic mới bắt đầu trong lúc index chưa được xác minh có thể vi phạm bất biến nghiệp vụ.
- Rollback ứng dụng không tự làm rollback index một cách an toàn.
- Thay option trên annotation không đồng nghĩa MongoDB tự sửa index cũ.

Cách tốt hơn là **phân tách migration khỏi thời điểm ứng dụng phục vụ request** hoặc thực thi một bước migration có leader/lock phù hợp, theo dõi kết quả và chặn rollout khi chưa đáp ứng precondition.

### 9.2. “Tạo lại index cùng tên” không phải cách nâng cấp options

MongoDB không tự cập nhật mọi option của một index chỉ vì client gọi tạo index lại cùng tên/key với định nghĩa mới. Trường hợp options không tương thích có thể gây lỗi; muốn thay một số option có thể cần cơ chế `collMod` khi được hỗ trợ hoặc chiến lược **tạo index mới rồi chuyển traffic/drop index cũ** theo khả năng của phiên bản và loại index.

Đặc biệt, đừng đổi `unique=false` thành `unique=true` trên annotation và chờ hệ thống âm thầm chuyển đổi: dữ liệu có thể đã trùng và phải kiểm tra, sửa trước. **Drop index cũ** có thể mở cửa cho dữ liệu trùng hoặc khiến query mất index phục vụ, nên phải có kế hoạch và thẩm quyền triển khai rõ ràng.

## 10. Xác minh index thực tế từ MongoDB và Java

Công cụ trực tiếp nhất ở MongoDB shell:

```javascript
db.users.getIndexes();

db.orders.getIndexes();
```

Kết quả thường chứa tên, key pattern và các options như `unique`, `partialFilterExpression`, `expireAfterSeconds` hoặc `collation` khi liên quan.

Java với `IndexOperations`:

```java
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.index.IndexInfo;

List<IndexInfo> indexes =
    mongoTemplate.indexOps(UserDocument.class).getIndexInfo();

for (IndexInfo info : indexes) {
    System.out.println("Index name: " + info.getName());
    // Bản production cần so sánh cả keys/options từ metadata,
    // không chỉ kiểm tra tên.
}
```

**Lưu ý:** `getIndexInfo()` chỉ cho biết index metadata đã đọc được tại một thời điểm. Với unique index quan trọng, phải so khớp cả key, uniqueness, partial filter, TTL và collation theo **định nghĩa mục tiêu**; nếu API mapping không trình bày đủ options, có thể dùng lệnh đọc index spec trực tiếp bằng công cụ MongoDB/driver phù hợp.

Không yêu cầu người vận hành đọc code annotation rồi đánh dấu migration PASS. **Bản đã triển khai trong database** là nguồn sự thật cho trạng thái index, còn **bản khai báo đã được phê duyệt** là nguồn sự thật cho index mong muốn.

### 10.1. Kiểm tra kế hoạch truy vấn bằng `explain`

```javascript
db.orders.find({
  tenantId: "t1",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
```

Đọc các tín hiệu:

| Tín hiệu | Cách diễn giải |
| --- | --- |
| `IXSCAN`/bước dùng index | Có đường truy cập qua index; còn phải xem số entry và fetch |
| `COLLSCAN` | Có nhánh quét collection; có thể hợp lý với collection nhỏ nhưng nguy hiểm với dữ liệu lớn/API nóng |
| `totalKeysExamined` | Số index entry cần xem |
| `totalDocsExamined` | Số document cần đọc/kiểm tra |
| `nReturned` | Số document trả về, không tự phản ánh chi phí tổng |
| `SORT`/bước sắp xếp blocking | Có thể phải sort lượng lớn dữ liệu chưa được index hỗ trợ |
| `winningPlan`, shard routing | Planner đang chọn đường nào; query có đi tới nhiều shard không? |

**Có index không bảo đảm planner dùng nó.** Đối với partial index `{active:true}`, query bỏ điều kiện `active:true` có thể không dùng index vì dùng nó sẽ loại dữ liệu không được index và làm sai kết quả. Với collation, query phải dùng điều kiện so sánh phù hợp; với sort, thứ tự field/hướng cũng quan trọng. `hint` có thể phục vụ thử nghiệm có kiểm soát, nhưng không nên áp `hint` cứng cho mọi request nếu chưa đo và có kế hoạch khi index thay đổi.

### 10.2. “Không có index” và “index không giúp” là hai chẩn đoán khác nhau

- Không có index: cần xem quy trình migration/auto-index có thật sự được thực thi và thành công không.
- Có index nhưng không được dùng: xem predicate, selectivity, sort, collation, query plan và shard key.
- Có index được dùng nhưng chậm: xem `keysExamined/docsExamined`, fetch, hot tenant, pool, replica lag, group/sort tốn tài nguyên và yêu cầu consistency.
- Có index nhưng ghi chậm: xem số index, pattern cập nhật, khóa nóng, kích thước index và tài nguyên replication.

Phân loại đúng giúp tránh tạo thêm index bừa bãi khi nguyên nhân là *query pattern* hoặc phân bố dữ liệu.

## 11. Unique index, null, sparse và partial filter: bài học về dữ liệu thật

Các lỗi migration khó nhất không nằm ở Java annotation mà ở **dữ liệu đã tồn tại**. Giả sử một triệu user, có hàng nghìn tài khoản chưa có email, nhiều tài khoản xóa mềm và một số tài khoản có email trùng do import cũ.

### 11.1. `unique` không đồng nghĩa “bắt buộc có trường”

Unique index bảo vệ không trùng theo **giá trị index**. Nó không tự thực hiện toàn bộ schema validation, không bảo đảm mọi document có email hay email hợp lệ. Với single-field unique index, trường thiếu/null có ngữ nghĩa index đặc biệt và có thể khiến việc tạo index thất bại khi nhiều tài liệu cùng thiếu trường. Với unique compound index, tính duy nhất được đánh giá trên **tổ hợp** các giá trị, gồm trường thiếu/null theo quy tắc BSON.

Vì vậy, trước khi tạo index, phải **quyết định chính sách missing/null** thay vì bật `unique=true` trên dữ liệu chưa chuẩn hóa.

### 11.2. `sparse` và `partialFilter` không giống nhau

- **Sparse index:** thường bỏ qua tài liệu thiếu field được index, nhưng có quy tắc riêng cho null/multi-field; không diễn đạt đầy đủ “chỉ tài khoản active”.
- **Partial index:** chỉ index tài liệu thỏa `partialFilterExpression`, ví dụ `{active:true}`. Dùng nó khi ràng buộc thật sự chỉ áp dụng trên một tập con.

Spring Data có `@Indexed(sparse = true)` và `partialFilter`, nhưng **không trộn hai option bị hạn chế kết hợp** theo tài liệu API. Đừng tự suy từ việc index là sparse rằng mọi null sẽ không bị ràng buộc.

### 11.3. Migration từ email chưa chuẩn hóa

Ví dụ preflight tìm các nhóm email bị trùng theo tenant và trạng thái active (minh họa, cần chạy có kiểm soát trên collection lớn):

```javascript
db.users.aggregate([
  { $match: { active: true } },
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        emailNormalized: "$emailNormalized"
      },
      count: { $sum: 1 },
      ids: { $push: "$_id" }
    }
  },
  { $match: { count: { $gt: 1 } } }
]);
```

**Cẩn trọng:** `$push` giữ mảng ID có thể tốn nhiều bộ nhớ nếu nhóm trùng rất lớn. Trong production có thể chỉ đếm hoặc lấy mẫu có giới hạn, phân vùng theo tenant và chạy ngoài thời gian cao điểm. Không tự xóa các tài khoản trùng chỉ để migration “chạy xanh”: cần quyết định chủ sở hữu, audit và chính sách hợp nhất dữ liệu.

Sau khi giải quyết trùng, tạo unique index và **kiểm tra nó đã xây thành công** trước khi mở đường ghi dựa trên uniqueness.

### 11.4. Unique index không bảo đảm mọi trường hợp sharding

Trên sharded collection, MongoDB có **giới hạn về unique index và shard key**. Một chỉ mục duy nhất hợp lệ trên collection không sharding không mặc nhiên được hỗ trợ như uniqueness toàn cluster khi shard key không phù hợp. Trước khi chọn `{tenantId,emailNormalized}` unique, phải kiểm tra shard key của collection, phiên bản MongoDB và chính sách định tuyến.

Không thay thế điều kiện unique ở DB bằng `findByEmail` rồi `save`: hai instance có thể cùng đọc “chưa có” trước khi insert. Với race create, database phải là hàng rào ràng buộc cuối cùng; adapter Java xử lý duplicate key thành conflict hoặc đối soát request đã được thực hiện.

## 12. TTL index có thể xóa dữ liệu thật: cần kiểm soát vòng đời

Một annotation `@Indexed(expireAfter = "0s")` trên `purgeAfter` thường bị xem là chi tiết cấu hình. Trên thực tế, nó có thể trở thành **chính sách xóa document** khi index được tạo và thời điểm `purgeAfter` đã qua.

Giả sử:

```javascript
{
  _id: "u42",
  active: false,
  deletedAt: ISODate("2026-11-29T00:00:00Z"),
  purgeAfter: ISODate("2026-12-29T00:00:00Z")
}
```

Nếu có TTL index expireAfterSeconds = 0 trên `purgeAfter`, document sẽ đủ điều kiện bị MongoDB TTL monitor xóa khi đến hạn, theo lịch và tải hệ thống. **Không dùng TTL làm biện pháp khóa quyền ngay**: từ lúc `active=false`, ứng dụng phải chặn đăng nhập/ghi dữ liệu, không chờ document biến mất.

Bất kỳ quy tắc **legal hold**, yêu cầu kiểm toán hoặc thời hạn khôi phục nào phải được thiết kế trước khi đặt `purgeAfter`. TTL không biết một tác vụ đồng bộ Redis/Cassandra/Neo4j đã hoàn thành hay chưa; nó không tự xóa bản sao trong backup.

### 12.1. Đổi TTL không phải chỉ sửa một dòng Java

Thay `expireAfter = "30d"` thành `expireAfter = "0s"` có thể thay đổi hành vi xóa dữ liệu **rất lớn**. Không được deploy thay đổi này như sửa annotation thông thường mà không migration review, backup/retention policy và kế hoạch rollback. Cần xét loại index, options hiện tại, khả năng điều chỉnh bằng lệnh quản trị được hỗ trợ và hậu quả xóa ngay các tài liệu đã quá hạn.

**Lưu ý quan trọng:** MongoDB có thể giữ vùng lưu trữ để tái sử dụng sau xóa; việc TTL purge không có nghĩa file trên đĩa giảm ngay hoặc mọi snapshot đã được xóa.

## 13. Lỗi tạo index: ứng dụng nên làm gì?

Một index DDL có thể thất bại do dữ liệu trùng, thiếu quyền, cấu hình key/option không tương thích, topology, tài nguyên hoặc mất kết nối. Đây là lỗi **triển khai/schema**, khác với lỗi một request `find` thông thường.

| Kịch bản | Tín hiệu | Phản ứng phù hợp |
| --- | --- | --- |
| Unique index trên dữ liệu trùng | Duplicate key trong lúc index build | Dừng rollout phụ thuộc index; sửa dữ liệu theo thẩm quyền rồi chạy lại |
| Tên index đã dùng cho đặc tả khác | Index options/key conflict | So sánh desired vs actual; lập kế hoạch migration, không ép ghi đè |
| Quyền user MongoDB không cho tạo index | Authorization error | Điều chỉnh quyền cho migration principal; không mở quyền DDL rộng cho app nếu không cần |
| Không đủ tài nguyên/đĩa | Index build chậm, thất bại hoặc gây áp lực | Lập lịch, capacity plan và giám sát cluster |
| Mất phản hồi khi tạo index | Trạng thái DDL chưa rõ | Đọc index spec thực tế trước khi retry/quyết định tiếp |
| Auto-index tắt | Không có hoạt động tạo index từ metadata | Kích hoạt migration chủ động hoặc cấu hình được phê duyệt |
| Collection bị drop/recreate khi app đang chạy | Index không còn | Bước quản lý collection phải tạo/xác minh lại index trước khi phục vụ |
| Index tồn tại nhưng sai collation/partial filter | Unique/query semantics khác kỳ vọng | Không công nhận PASS chỉ dựa vào tên index |

**Không** bắt mọi exception từ `createIndex` rồi chỉ log warning và tiếp tục khởi động, nếu hệ thống dựa vào unique index để bảo vệ dữ liệu. Ngược lại, với một index chỉ tối ưu một báo cáo không thiết yếu, có thể có chính sách degraded riêng **nếu** đã xác định rõ ràng chi phí truy vấn khi thiếu index và giới hạn tải.

### 13.1. Cách ly quyền DDL khỏi tài khoản ứng dụng

Một nguyên tắc vận hành hữu ích: ứng dụng phục vụ HTTP request có quyền CRUD cần thiết, còn migration runner hoặc DBA có quyền quản lý index theo thời điểm kiểm soát. Khi làm vậy, auto-index trên runtime phải được tắt, tránh startup cố tạo index bằng principal không có quyền.

Điều này giúp giảm ảnh hưởng của một lỗi cấu hình hoặc một phiên bản ứng dụng mới vô tình tạo index tốn kém. Không có nghĩa mọi đội đều cần một công cụ migration phức tạp; cần **owner, lịch, preflight, xác minh và rollback** tương xứng rủi ro.

## 14. Đo chi phí index và phân tán: một index đúng chưa chắc đã đủ

Với một hệ thống multi-tenant có hàng triệu đơn hàng, cần đánh giá đồng thời:

- **Read latency:** `p50/p95/p99`, `docsExamined`, `keysExamined`, sort, số round-trip.
- **Write amplification:** insert/update phải cập nhật bao nhiêu index, tỷ lệ write conflict/duplicate key.
- **Dung lượng:** `totalIndexSize`/index sizes, cache hit, tốc độ tăng dữ liệu, headroom khi index build.
- **Sharding:** filter có shard key phù hợp không? Index ở từng shard không tự loại scatter-gather.
- **Replica:** secondary có độ trễ nhân bản; truy vấn dùng index tốt vẫn có thể trả bản dữ liệu cũ.
- **Giao dịch:** trong multi-document transaction, read/write concern và snapshot là vấn đề riêng; index không tự đảm bảo repeatable read/serializable.
- **Lỗi:** timeout sau ghi có thể có unknown outcome; unique index giúp ngăn trùng nhưng không tự xác định request cũ đã hoàn thành chưa.

Một index có thể giảm CPU đọc nhưng tăng chi phí ghi. Trên workload ghi nhiều hơn đọc, giữ ít index phù hợp có thể tốt hơn tạo thêm nhiều index theo mỗi method repository. Khi query mới xuất hiện, cần đo xem có thể tận dụng **prefix của index ghép hiện hữu** hay phải thêm index riêng.

### 14.1. Khi chỉ mục không đáp ứng được bài toán

Một truy vấn báo cáo aggregation tính tổng doanh thu theo khách có thể phải đọc nhiều đơn trước khi `$group`, cho dù `$match` sử dụng index. Một index trên document gốc không tự cung cấp field `revenue` vừa được tính sau grouping. Nếu báo cáo chạy liên tục trên lượng dữ liệu lớn, có thể cần materialized read model theo tenant/tháng hoặc một luồng sự kiện cập nhật số liệu có kiểm soát.

Tương tự, nếu yêu cầu là cache lookup theo ID, Redis có cơ chế key lookup tự nhiên; nếu ghi event time-series quy mô lớn, Cassandra cần partition key theo access pattern; nếu duyệt quan hệ bạn học, Neo4j cần index cho node bắt đầu và giới hạn traversal. **Spring Data MongoDB index không thay thế việc chọn đúng mô hình NoSQL**.

## 15. Bài tập: kiểm soát index cho nền tảng học tập Java

Ứng dụng Spring Boot lưu hai collection:

- `users`: `_id`, `tenantId`, `emailNormalized`, `active`, `createdAt`, `purgeAfter`.
- `lesson_events`: `_id`, `tenantId`, `userId`, `courseId`, `eventType`, `occurredAt`.

Hợp đồng:

1. Trong một tenant, không có **hai user active** cùng email đã chuẩn hóa.
2. `GET /users/{id}` đọc một hồ sơ theo `_id` và kiểm tra `active`.
3. `GET /users/{id}/events?courseId=c17&limit=20` lấy 20 event mới nhất theo `occurredAt DESC, _id DESC`.
4. User xóa mềm không còn đăng nhập; sau hạn giữ có thể purge nếu không có legal hold.
5. Production có nhiều instance Java, không muốn mỗi instance tự build index lúc startup.

**Yêu cầu thực hành:**

1. Chỉ ra index nào MongoDB đã có sẵn, index nào phải được định nghĩa thêm. Tại sao `@Id` không chứng minh unique email?
2. Thiết kế `@CompoundIndex` cho email active theo tenant và dùng `partialFilter` phù hợp. Điều gì xảy ra nếu dữ liệu cũ thiếu `active`?
3. Viết index ghép cho `lesson_events` dựa vào `tenantId, userId, courseId` và thứ tự thời gian. Vì sao `limit 20` không tự làm truy vấn rẻ?
4. Dùng `MongoTemplate.indexOps(YourEntity.class)` và `IndexOperations.createIndex(...)` để tạo một trong các index trên.
5. Phân biệt `getIndexInfo()`/`db.collection.getIndexes()` và `explain("executionStats")`. Vì sao chỉ một trong hai không đủ?
6. Mô phỏng collection có hai user active cùng email trước khi tạo unique index. Migration sẽ gặp điều gì và cần giải quyết dữ liệu thế nào?
7. Nếu service triển khai thành 20 instance, tại sao không nên mặc định bật auto-index production?
8. Nếu entity đổi `@Field("occurred_at")`, bạn sẽ kiểm tra stored field và đặc tả index hiện tại bằng cách nào?
9. Thiết kế workflow thêm index mới, deploy query mới, quan sát rồi loại index cũ. Điều gì có thể xảy ra nếu drop index cũ trước khi code mới được rollout?
10. Nếu MongoDB failover sau khi Java thử tạo index hoặc ghi user, kết quả chưa rõ phải được xác minh bằng đường nào?

**Gợi ý đối chiếu:** `_id` đã được index mặc định; email cần unique compound partial index nếu chính sách cho tái sử dụng ở tài khoản inactive; event feed cần index dạng `{tenantId:1,userId:1,courseId:1,occurredAt:-1,_id:-1}` theo query cụ thể. Tắt auto-index production và tạo bằng migration riêng, xác minh đủ tên/key/options trên server, sau đó đo plan với query thật. Lỗi index build không được bỏ qua khi index bảo vệ bất biến. Để xử lý soft delete, không chỉ đặt TTL; cần lọc active và bảo vệ quyền ngay lập tức.

### 15.1. Bảng kiểm thử tối thiểu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Auto-index tắt, entity có `@Indexed` | Chỉ annotation **không đủ** để khẳng định index hiện hữu |
| Migration chạy trên collection mới | Index được tạo và có key/options đúng |
| Migration chạy lại cùng đặc tả | Không tạo index trùng ngoài ý muốn; kiểm tra compatibility |
| Migration thay options dưới tên cũ | Báo lỗi/xung đột hoặc cần thủ tục thay thế, không tự âm thầm sửa |
| Hai Java instance tạo email active giống nhau | Unique index ngăn bất biến sai; adapter phân loại duplicate key |
| Hai user cùng email nhưng khác tenant | Hợp lệ nếu chính sách và unique compound index cho phép |
| User inactive và user active trùng email | Hợp lệ theo chính sách partial index đã chọn; restore phải xử lý conflict |
| Thiếu `active` ở dữ liệu cũ | Không tự suy record đã nằm trong partial index; cần migration chuẩn hóa |
| TTL `purgeAfter` đã đến hạn | Document đủ điều kiện bị xóa theo lịch; không kỳ vọng xóa đúng tích tắc |
| Đổi tên stored field `@Field` | Index migration và query mapping được kiểm chứng |
| Truy vấn không có điều kiện partial filter | Planner không được ép dùng index làm mất dữ liệu hợp lệ |
| Dữ liệu lớn và high-write load | Đo latency, keys/docs examined, index size và ảnh hưởng write |

## 16. Checklist triển khai index đáng tin cậy

1. **Hợp đồng:** Mỗi index phục vụ query hoặc bất biến nào? Có owner?
2. **Khóa:** Index key, thứ tự field, hướng sort, tên và version rõ ràng chưa?
3. **Ngữ nghĩa:** Unique/null/partial/sparse/collation/TTL có đúng chính sách dữ liệu và lifecycle không?
4. **Annotation:** Có `@Document` và metadata hợp lệ? Có hiểu auto-index đang bật hay tắt không?
5. **Quy trình:** Index được tạo bởi ai, khi nào, trên collection nào? Có làm trước khi nhận traffic không?
6. **Dữ liệu cũ:** Có duplicate hoặc document thiếu field không? Có migration/backfill an toàn không?
7. **Production:** Index build có kế hoạch capacity, topology và giờ triển khai không?
8. **Xác minh:** Có kiểm tra index key/options thực tế, không chỉ annotation hoặc tên index không?
9. **Plan:** Truy vấn có dùng index theo `explain` không? `docsExamined`/`keysExamined` và sort có đúng kỳ vọng không?
10. **Đổi phiên bản:** Có quy trình thêm index mới, chuyển query và drop index cũ với rollback không?
11. **Phân tán:** Unique index có tương thích shard key; read/write concern có đáp ứng yêu cầu không?
12. **Bảo mật:** Chỉ migration principal có quyền DDL cần thiết; app có quyền tối thiểu?
13. **Lỗi:** Nếu index build fail/unknown, ứng dụng có chặn đường ghi phụ thuộc uniqueness không?
14. **Quan sát:** Index size, create errors, duplicate key rate, query p95/p99 và write overhead có được giám sát không?

## 17. Kết luận

**Quản lý chỉ mục có chủ đích nghĩa là phân biệt mô tả, triển khai và kiểm chứng.** Annotation `@Indexed`/`@CompoundIndex` nói điều ứng dụng **muốn**; cấu hình auto-index hoặc một migration được phép chạy quyết định liệu lệnh tạo index **có được gửi**; metadata trên MongoDB xác nhận index **đã tồn tại đúng đặc tả**; còn `explain` và phép đo tải cho biết index **thật sự có ích** với query.

Với Spring Data MongoDB từ 3.0, đừng mặc định annotation tạo index vì auto-index creation **tắt theo mặc định**. Trong production, ưu tiên quy trình schema/index migration có owner, kiểm tra dữ liệu trước unique build, kiểm tra options sau create và kiểm thử concurrency/failover. Một index thiếu có thể không chỉ làm ứng dụng chậm mà còn khiến khóa nghiệp vụ bị trùng; một index sai TTL có thể xóa dữ liệu quá sớm. Tính đúng đắn, hiệu năng và vòng đời dữ liệu đều bắt đầu từ **hợp đồng chỉ mục được triển khai và xác minh, không phải từ một annotation trông có vẻ đúng**.

### Tài liệu tham khảo chính thức

- Spring Data MongoDB — [Index Creation](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping-index-management.html): auto-index, `IndexResolver`, metadata và vòng đời collection.
- Spring Data MongoDB — [IndexOperations API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/index/IndexOperations.html): `createIndex`, `ensureIndex` (deprecated ở các bản mới), `getIndexInfo`.
- Spring Data MongoDB — [Indexed annotation API](https://docs.spring.io/spring-data/mongodb/reference/api/java/org/springframework/data/mongodb/core/index/Indexed.html): `unique`, `partialFilter`, `expireAfter`.
- MongoDB Manual — [Create an Index](https://www.mongodb.com/docs/manual/core/indexes/create-index/): index build, tác động đến ghi và giới hạn vận hành.
- MongoDB Manual — [Manage Indexes](https://www.mongodb.com/docs/manual/tutorial/manage-indexes/): quan sát, thay đổi và kiểm tra trạng thái index.
