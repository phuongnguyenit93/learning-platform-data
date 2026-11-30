# Ánh xạ tài liệu với @Document, @Id và tên trường

Trong ứng dụng Java truy cập MongoDB, một khách hàng có thể được biểu diễn bằng đối tượng **CustomerDocument** với thuộc tính **displayName**, nhưng document thật trong collection lại lưu field **display_name**. Tương tự, thuộc tính Java **id** thường được lưu dưới khóa BSON **_id**; nếu id khai báo là **String**, kiểu BSON được ghi có thể là **ObjectId** trong một số trường hợp, chứ không mặc nhiên là BSON String.

**Spring Data MongoDB** giúp ánh xạ qua lại giữa object Java và document MongoDB. Lợi ích là repository và service có thể thao tác bằng kiểu Java có ý nghĩa, nhưng người viết code phải hiểu các quy tắc mapping để tránh truy vấn không thấy dữ liệu, lưu sai kiểu ID, ghi đè trường cũ hoặc triển khai migration thiếu an toàn.

Bài thuộc chương **Spring Data MongoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong phạm vi chương trình Java truy cập các mô hình NoSQL document, key-value, wide-column và graph, đây là bài tập trung vào **document mapping**; các ví dụ kết nối đến việc chọn driver, thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi.

Sau bài học, bạn có thể:

- Giải thích vai trò của **@Document**, **@Id**, **@MongoId** và **@Field** trong Spring Data MongoDB.
- Phân biệt **tên thuộc tính Java**, **tên field BSON** và **tên collection**.
- Biết tại sao **_id** là khóa đặc biệt và tại sao kiểu Java String không luôn bảo đảm BSON String.
- Ánh xạ document với Java class/record, nested object và các kiểu dữ liệu thường gặp.
- Sử dụng **MongoRepository** và **MongoTemplate** mà không nhầm tên property với tên field trên database.
- Kiểm tra dữ liệu BSON thật, lên kế hoạch đổi tên field/schema và lựa chọn index thích hợp.
- Viết integration test phát hiện sai mapping trước khi dữ liệu đi vào production.

## 1. Mô hình ánh xạ: Java object khác BSON document

MongoDB lưu dữ liệu theo **document BSON**, tổ chức trong **collection**. Trong Java, một entity/document có thể được diễn tả bằng class hoặc record. Spring Data sử dụng metadata mapping và bộ chuyển đổi để dịch giữa hai phía.

~~~mermaid
flowchart LR
    A["Java: CustomerDocument"] --> B["Spring Data MongoDB mapping"]
    B --> C["MongoDB BSON document"]
    D["@Document"] -.-> B
    E["@Id / @MongoId"] -.-> B
    F["@Field"] -.-> B
    C --> G["Collection: customers"]
    H["MongoRepository / MongoTemplate"] --> B
~~~

Một ánh xạ đơn giản:

| Trong Java | Trong MongoDB | Vai trò |
| --- | --- | --- |
| Class hoặc record **CustomerDocument** | Một document trong **customers** | Đối tượng được lưu |
| **@Document(collection = "customers")** | Collection **customers** | Chọn nơi lưu |
| **@Id String id** | Field **_id** | Định danh document |
| **@Field("tenant_id") String tenantId** | Field **tenant_id** | Đổi tên trường giữa hai bên |
| **@Field("display_name") String displayName** | Field **display_name** | Giữ tên Java camelCase dù BSON dùng snake_case |
| **Instant createdAt** có annotation thích hợp | BSON Date ở field **created_at** | Chuyển kiểu và tên |

Các annotation là **quy tắc chuyển đổi**, không phải bản thân dữ liệu. Đổi annotation trong code không tự cập nhật những document đã được ghi trước đó. Một collection cũng có thể chứa document cũ, document thiếu field và document có giá trị khác kiểu nếu ứng dụng không kiểm soát schema.

### Cùng một khách hàng ở hai phía

Ví dụ object Java:

~~~java
CustomerDocument customer = new CustomerDocument(
    "cust-001",
    "tenant-01",
    "An Nguyen",
    java.time.Instant.parse("2026-11-29T08:00:00Z")
);
~~~

Sau khi ánh xạ, document có thể có dạng Extended JSON:

~~~json
{
  "_id": "cust-001",
  "tenant_id": "tenant-01",
  "display_name": "An Nguyen",
  "created_at": {"$date": "2026-11-29T08:00:00Z"},
  "_class": "example.CustomerDocument"
}
~~~

**_class** chỉ minh họa metadata kiểu do cấu hình Spring Data mặc định có thể ghi; tên class cụ thể, sự hiện diện của field và nội dung nó phụ thuộc converter/type mapper. Nếu ứng dụng đã tùy biến mapping, có thể không có **_class**. Đừng xem dòng _class trong ví dụ là một field nghiệp vụ luôn tồn tại.

## 2. @Document: khai báo collection và metadata của aggregate

Annotation **@Document** thuộc package **org.springframework.data.mongodb.core.mapping.Document**. Tham số thường dùng nhất là **collection**, chỉ định tên collection chứa document gốc.

~~~java
package example;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public record CustomerDocument(
    @Id String id,
    @Field("tenant_id") String tenantId,
    @Field("display_name") String displayName,
    @Field("created_at") Instant createdAt
) {}
~~~

Đây là một **record Java bất biến** làm ví dụ. Với phiên bản Spring Data MongoDB hỗ trợ record, converter có thể dùng constructor chuẩn của record để tái tạo object. Trong nhiều project, class có constructor và getter/setter cũng được hỗ trợ.

Tác dụng của **@Document(collection = "customers")**:

- Chỉ định collection MongoDB được chọn khi gọi repository/MongoTemplate với **CustomerDocument**.
- Giúp mapping context nhận dạng loại object gốc và metadata liên quan.
- Cho phép áp các annotation liên quan trên loại document, chẳng hạn cấu hình index qua các annotation được hỗ trợ.

**@Document không đồng nghĩa với CREATE TABLE.** MongoDB có thể tạo collection khi ghi dữ liệu lần đầu theo quyền và cơ chế engine, nhưng Spring Data không tự tạo đầy đủ schema, dữ liệu, index và validator chỉ nhờ annotation @Document. Đối với production, việc quản lý collection/index/validation cần kế hoạch triển khai rõ.

Nếu không ghi rõ tên collection, Spring Data có quy tắc suy ra tên mặc định theo entity; **không nên phụ thuộc tên mặc định** nếu ứng dụng cần tên ổn định xuyên refactor hoặc thay đổi class. Đổi **CustomerDocument** thành **ClientDocument** không nên âm thầm làm repository truy cập collection khác.

### Root document và object lồng nhau

Không phải class Java nào được lưu trong MongoDB đều cần @Document. Một class **Address** có thể chỉ là một object lồng bên trong document Customer; không bắt buộc nó nằm trong collection riêng.

~~~java
import org.springframework.data.mongodb.core.mapping.Field;

public record Address(
    String city,
    @Field("postal_code") String postalCode
) {}
~~~

Ví dụ root có thuộc tính:

~~~java
@Field("shipping_address")
private Address shippingAddress;
~~~

Document có thể chứa:

~~~json
{
  "shipping_address": {
    "city": "Da Nang",
    "postal_code": "550000"
  }
}
~~~

Spring Data có thể ánh xạ nested object và list của nested object vào BSON subdocument/array. Nó không phải quan hệ join tự động như JPA. Việc chọn **nhúng** hoặc **tham chiếu** phải dựa trên nhu cầu đọc, kích thước document và tần suất cập nhật.

## 3. @Id: thuộc tính Java nào trở thành _id?

Mỗi document MongoDB có trường đặc biệt **_id**. Trong Spring Data, một thuộc tính được đánh dấu **@Id** thường ánh xạ tới **_id**, dù tên Java của nó là **id**, **customerId** hay một tên khác.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String orderId;

    private String status;

    public OrderDocument() {}

    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

Với một **orderId = "order-42"**, field lưu ở MongoDB là **_id**, không phải **orderId**:

~~~json
{
  "_id": "order-42",
  "status": "PENDING"
}
~~~

**@Id không tự quyết định domain ID phải là String, UUID hay ObjectId.** Nó chỉ tham gia cách mapping chọn field định danh và chuyển kiểu. Kiểu BSON của _id cần được hiểu riêng.

### 3.1. Những vai trò của _id

- **_id** định danh document bên trong collection và có cơ chế index duy nhất tương ứng theo semantics của MongoDB.
- Truy vấn theo ID ở repository có thể dùng các API như **findById(id)**.
- Không nên sử dụng email hoặc số điện thoại làm _id nếu những thông tin đó có thể thay đổi.
- Một document không thể đơn giản cập nhật **_id** như một field mutable thông thường; thay ID đòi hỏi quy trình tạo document mới/sửa reference/migration.
- Đối với hệ đa tenant, nếu ID chỉ duy nhất trong tenant thì cần thiết kế scope rõ; _id của từng document vẫn phải tuân thủ quy tắc của collection. Có thể dùng ID toàn cục hoặc một khóa tổ hợp được mã hóa nhất quán.

**Lưu ý với sharding:** phạm vi bảo đảm duy nhất của _id và index trong collection sharded phụ thuộc quy tắc shard key/topology. Không suy rằng index _id đơn lẻ đủ để bảo đảm mọi ràng buộc business ID toàn cluster trong mọi cấu hình sharded. Cần xác minh chiến lược khóa/phân vùng trước khi phát hành.

### 3.2. @Id String và chuyển đổi ObjectId bất ngờ

Đây là lỗi rất hay gặp. Khi một entity dùng **@Id String id**, Spring Data MongoDB có thể thử chuyển giá trị String thành **BSON ObjectId** nếu nội dung là một chuỗi hex hợp lệ của ObjectId; nếu không chuyển được, giá trị có thể được ghi thành BSON String.

Ví dụ:

| Giá trị Java của id | BSON _id có thể được Spring Data ánh xạ mặc định | Vấn đề |
| --- | --- | --- |
| **"cust-001"** | BSON String | Không phải chuỗi hex ObjectId hợp lệ |
| **"507f1f77bcf86cd799439011"** | BSON ObjectId | Chuỗi 24 ký tự hex có thể bị chuyển kiểu |
| **ObjectId** Java | BSON ObjectId | Kiểu kỹ thuật rõ ràng, nhưng domain bị gắn chặt vào MongoDB |

MongoDB coi **ObjectId("507f...")** và **String "507f..."** là hai giá trị **khác kiểu**. Vì vậy một truy vấn native driver sử dụng BSON String có thể không tìm thấy document đã được Spring Data lưu với _id BSON ObjectId.

Ví dụ query bằng MongoDB Java Driver:

~~~java
import org.bson.Document;
import org.bson.types.ObjectId;
import static com.mongodb.client.model.Filters.eq;

// Trường hợp document thực sự lưu _id là ObjectId:
Document found = mongoCollection
    .find(eq("_id", new ObjectId(
        "507f1f77bcf86cd799439011"
    )))
    .first();

// Truy vấn bằng BSON String có thể không khớp cùng document:
Document notSameType = mongoCollection
    .find(eq("_id", "507f1f77bcf86cd799439011"))
    .first();
~~~

Hai đoạn trên minh họa ranh giới giữa **native driver** và **Spring Data converter**. Khi dùng MongoRepository.findById(String), Spring Data có thể áp conversion theo metadata entity; khi dùng collection native, code phải truyền đúng kiểu BSON.

Không nên suy kiểu lưu trữ chỉ bằng cách nhìn class Java. Hãy kiểm tra document thật, index và converter được cấu hình.

## 4. @MongoId: chỉ định rõ kiểu lưu trữ của ID khi cần

Spring Data MongoDB còn có annotation **@MongoId**. Khác với cách ánh xạ thông thường của @Id, nó cho phép điều khiển rõ hơn kiểu ID; cách xử lý mặc định của @MongoId và cách chỉ định **FieldType** cần kiểm tra theo phiên bản Spring Data đang dùng.

Nếu yêu cầu domain là **ID chuỗi được giữ nguyên**, có thể dùng:

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "customers")
public record CustomerWithStringId(
    @MongoId(FieldType.STRING) String id,
    String displayName
) {}
~~~

Với id **"507f1f77bcf86cd799439011"**, ý đồ ở đây là lưu **BSON String**, dù hình dạng trông giống ObjectId. Điều này hữu ích khi nhiều hệ NoSQL hoặc API đã thống nhất một dạng String và không muốn kiểu _id phụ thuộc vào nội dung chuỗi.

Ngược lại, nếu chủ động sử dụng ObjectId:

~~~java
import org.bson.types.ObjectId;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record CustomerWithObjectId(
    @Id ObjectId id,
    String displayName
) {}
~~~

Khi cần đưa ObjectId ra API JSON, adapter có thể chuyển qua **id.toHexString()** và parse ngược bằng **new ObjectId(hex)** sau khi xác thực đầu vào. Nhưng nếu nghiệp vụ dùng UUID hoặc customerCode ổn định xuyên nhiều hệ, không nhất thiết ép domain phải dùng ObjectId.

### Chọn @Id hay @MongoId?

| Yêu cầu | Lựa chọn thường hợp lý |
| --- | --- |
| Ứng dụng đã dùng Spring Data mapping mặc định và hiểu rõ kiểu _id | **@Id** |
| ID kỹ thuật thật sự là ObjectId | **@Id ObjectId** hoặc cấu hình ánh xạ ObjectId rõ |
| Chuỗi 24-hex phải giữ nguyên kiểu BSON String | **@MongoId(FieldType.STRING)** |
| Domain ID là UUID, được trao đổi như String canonical | Cân nhắc **@MongoId(FieldType.STRING) String id** và converter domain nhất quán |
| Lưu UUID thành BSON binary subtype phù hợp | Cấu hình UUID representation/converter theo phiên bản và thử round-trip |

**Không đổi kiểu BSON _id trên hệ đang chạy chỉ bằng cách thay annotation.** Nếu một collection đã có _id ObjectId và phiên bản mới tìm _id String, đường đọc có thể không tìm thấy document cũ. Đổi định dạng ID thường là migration có mapping và xử lý reference, không phải refactor một dòng.

## 5. @Field: đổi tên field BSON nhưng giữ tên property Java

Annotation **@Field** thuộc **org.springframework.data.mongodb.core.mapping.Field**. Nó cho phép chỉ định tên field hoặc cấu hình kiểu đích trên MongoDB mà không phải đổi tên thuộc tính Java.

Ví dụ:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public record CustomerNames(
    @Id String id,
    @Field("first_name") String firstName,
    @Field("last_name") String lastName,
    @Field("is_active") boolean active
) {}
~~~

Document:

~~~json
{
  "_id": "cust-002",
  "first_name": "An",
  "last_name": "Nguyen",
  "is_active": true
}
~~~

Trong repository, method được viết dựa trên **tên Java property**, không phải tên BSON đã đổi:

~~~java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerNamesRepository
        extends MongoRepository<CustomerNames, String> {
    List<CustomerNames> findByFirstNameAndActive(
        String firstName, boolean active);
}
~~~

Spring Data mapping sẽ biết **firstName** tương ứng **first_name** trong BSON khi tạo truy vấn được hỗ trợ. Nếu method dùng **findByFirst_name** theo suy đoán tên field BSON, nó không còn là cách đặt tên property theo mô hình Java thông thường và có thể không được phân tích như mong muốn.

### 5.1. MongoTemplate: Criteria dùng tên property Java

~~~java
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = new Query(
    Criteria.where("firstName").is("An")
        .and("active").is(true)
);

List<CustomerNames> matches =
    mongoTemplate.find(query, CustomerNames.class);
~~~

Khi **MongoTemplate** có metadata entity **CustomerNames**, query dùng Java property **firstName**, và converter sẽ ánh xạ theo field **first_name** khi thực thi. Đừng dùng lẫn tên Java và tên BSON tùy tiện, nhất là ở truy vấn nested field.

Trong ngược lại, khi gọi native MongoDB driver với **MongoCollection<Document>**, code không sử dụng Spring Data mapping context và cần chỉ rõ **field BSON thực tế**:

~~~java
import static com.mongodb.client.model.Filters.eq;

var nativeResult = mongoClient
    .getDatabase("app")
    .getCollection("customers")
    .find(eq("first_name", "An"))
    .first();
~~~

Sự khác nhau này là lý do cần rõ **adapter nào sở hữu quy tắc ánh xạ**, đặc biệt nếu một service đồng thời dùng Spring Data và MongoDB Java Driver.

### 5.2. Quy tắc đặt tên nên được thống nhất

| Tình huống | Quy tắc nên chốt |
| --- | --- |
| Java dùng camelCase, MongoDB dùng snake_case | Đặt **@Field** cho các field cần đổi, hoặc một **FieldNamingStrategy** được cấu hình và kiểm thử |
| Một số field có tên lịch sử | Giữ property Java có nghĩa, dùng @Field trỏ tới tên cũ trong giai đoạn tương thích |
| Rename property Java khi refactor | Nếu @Field vẫn trỏ đúng field BSON cũ, dữ liệu có thể được đọc mà không phải rename database |
| Rename tên BSON | Cần migration/backfill, tương thích phiên bản và sửa index/query native |
| Tên field bắt đầu bằng dấu **$** hoặc chứa dấu **.** | Tránh tên nhạy cảm/khó xử lý; kiểm tra quy tắc field-path của MongoDB và phiên bản |
| Mapping nested object | Kiểm tra cả tên field cha lẫn field con, không chỉ leaf property |

**@Field không tự đổi tên field đã lưu**. Nó thay cách Spring Data đọc/ghi từ thời điểm code mới chạy. Cần hiểu rõ kiểu dữ liệu cũ để migration không xóa nhầm hoặc tạo hai field cùng nghĩa trong một document.

## 6. Mapping bất biến với record và class có constructor

Trong ứng dụng Java hiện đại, **record** thích hợp cho document có cấu trúc rõ và mong muốn tránh setter. Spring Data MongoDB có thể ánh xạ record khi phiên bản framework hỗ trợ, dùng canonical constructor và các annotation trên thành phần.

~~~java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "audit_events")
public record AuditEventDocument(
    @Id String id,
    @Field("aggregate_id") String aggregateId,
    @Field("event_type") String eventType,
    @Field("occurred_at") Instant occurredAt
) {}
~~~

Với class thông thường, Spring Data cần biết cách xây dựng object khi đọc BSON: qua constructor phù hợp, constructor được chọn theo quy tắc của framework hoặc metadata như **@PersistenceCreator** khi có nhiều lựa chọn và cần chỉ định rõ. Không bắt buộc mọi entity phải có constructor mặc định cùng setter nếu mapping dùng constructor binding.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "products")
public final class ProductDocument {
    @Id
    private final String id;

    @Field("display_name")
    private final String displayName;

    @PersistenceCreator
    public ProductDocument(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
}
~~~

Ví dụ trên dùng constructor duy nhất và annotation để minh họa ý đồ rõ ràng; dự án cần bảo đảm metadata về tên tham số constructor có thể được nhận diện trong cấu hình build/phiên bản Spring Data (hoặc chọn cơ chế tương ứng).

### @Transient: thuộc tính chỉ tính trong Java

Nếu có field dùng để tính toán và không muốn lưu thành BSON, Spring Data có **@Transient**:

~~~java
import org.springframework.data.annotation.Transient;

@Transient
private String calculatedLabel;
~~~

Field như vậy không được converter lưu/đọc như thuộc tính bền vững. Đừng nhầm với một field bắt buộc trong constructor mà mapping cần để khởi tạo object. Nếu constructor yêu cầu dữ liệu không lưu, cần tính/đặt mặc định ở nơi phù hợp.

Ngoài ra, **@JsonProperty** của Jackson xử lý tên trong JSON API, không phải quy tắc đặt field BSON của Spring Data MongoDB. Một property có thể có ba tên khác nhau:

~~~text
Java property  : displayName
MongoDB BSON   : display_name       (@Field)
API JSON       : name               (@JsonProperty, nếu được cấu hình)
~~~

Các lớp mapping hoạt động ở những ranh giới khác nhau; không dùng annotation của Jackson thay cho @Field.

## 7. Ánh xạ kiểu BSON: không chỉ là tên field

BSON có kiểu cụ thể như **String**, **ObjectId**, **Date**, **Int32**, **Int64**, **Decimal128**, **Array**, **Document**, **Boolean** và **Binary**. Java cũng có kiểu tương ứng hoặc cần converter.

| Kiểu/giá trị Java | Mục tiêu BSON thường gặp | Cần lưu ý |
| --- | --- | --- |
| String | String | ID String với @Id có ngoại lệ chuyển ObjectId |
| org.bson.types.ObjectId | ObjectId | Gắn với định dạng MongoDB, thường không truyền trực tiếp vào domain xuyên hệ |
| int / Integer | Int32 | Kiểm tra tràn số/kết quả từ dữ liệu cũ |
| long / Long | Int64 | Không chuyển ID lớn qua JavaScript Number gây mất chính xác |
| boolean / Boolean | Boolean | Phân biệt null với false nếu schema cho phép |
| Instant hoặc Date | BSON Date qua codec/converter | Quy tắc múi giờ/độ chính xác và cấu hình phải được thử round-trip |
| BigDecimal | Có thể lưu String hoặc Decimal128 theo cấu hình | Không mặc định BSON luôn là Decimal128 |
| List<Address> | Array of subdocuments | Nested mapping, kích thước document và truy vấn array |
| Map<String, ...> | BSON document | Tên key cần phù hợp ràng buộc field BSON và cách query |
| Enum | Thường ánh xạ thành tên String theo converter mặc định | Đổi tên enum có thể làm dữ liệu cũ không đọc đúng |

### 7.1. BigDecimal và Decimal128

Ví dụ muốn lưu **giá tiền chính xác** dưới dạng BSON Decimal128 thay vì dựa vào mapping mặc định của BigDecimal:

~~~java
import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "products")
public record ProductPriceDocument(
    @Id String id,
    @Field(targetType = FieldType.DECIMAL128) BigDecimal price
) {}
~~~

Spring Data MongoDB có hỗ trợ chỉ định **targetType** ở @Field cho các trường hợp như Decimal128. Cần xác minh phiên bản converter, giới hạn biểu diễn, scale/rounding và kết quả đọc lại. Đừng dùng **double** cho số tiền chỉ vì MongoDB lưu được kiểu Double.

### 7.2. Instant, Date và timezone

Ví dụ document có **createdAt = Instant.parse("2026-11-29T08:00:00Z")**. Khi lưu, cần xác minh nó trở thành **BSON Date**, không phải một chuỗi text do converter tùy biến. Cơ chế ánh xạ các kiểu java.time phụ thuộc phiên bản/config (native driver JSR-310 codec và Spring Data converters có thể khác cách xử lý một số kiểu), vì vậy integration test là cần thiết.

Sử dụng **UTC Instant** cho timestamp nghiệp vụ, không lưu giờ địa phương thiếu offset. Tránh so sánh mốc thời gian bằng string nếu MongoDB thực tế lưu BSON Date.

### 7.3. Nested document và mảng

~~~java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

public record Contact(
    @Field("email_address") String emailAddress,
    String phone
) {}

@Document(collection = "customers")
public record CustomerWithContacts(
    @Id String id,
    @Field("contact_list") List<Contact> contacts
) {}
~~~

Ví dụ BSON:

~~~json
{
  "_id": "cust-003",
  "contact_list": [
    {"email_address": "an@example.com", "phone": "+84000000000"}
  ]
}
~~~

**List<Contact>** được lưu thành array có subdocument, không tự sinh collection **contacts**. Nếu liên hệ là dữ liệu lớn, thay đổi thường xuyên hoặc được dùng riêng qua nhiều aggregate, cần cân nhắc thiết kế khác thay vì nhúng mọi thứ.

**@DBRef** và **@DocumentReference** là những cơ chế tham chiếu được Spring Data hỗ trợ trong một số trường hợp, nhưng không phải join SQL tự động và có chi phí/lifecycle riêng. Nhiều hệ thống chọn lưu **ID tham chiếu** rõ ràng rồi truy vấn theo access pattern để tránh ẩn các lần đọc bổ sung.

## 8. MongoRepository: CRUD bằng entity đã ánh xạ

Với **CustomerDocument** ở mục 2:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<CustomerDocument, String> {

    List<CustomerDocument> findByTenantId(String tenantId);

    List<CustomerDocument> findByTenantIdAndDisplayName(
        String tenantId, String displayName);

    Optional<CustomerDocument> findByIdAndTenantId(
        String id, String tenantId);
}
~~~

**MongoRepository<CustomerDocument, String>** cho biết entity document và loại ID phía Java. Các phương thức như **save**, **findById**, **findAll**, **deleteById** có semantics repository, còn phương thức suy diễn từ tên như **findByTenantId** dùng property Java.

Service mẫu:

~~~java
import java.time.Instant;
import java.util.Optional;

public final class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public CustomerDocument create(
            String id, String tenantId, String name) {
        CustomerDocument doc = new CustomerDocument(
            id, tenantId, name, Instant.now());
        return repository.insert(doc);
    }

    public Optional<CustomerDocument> findForTenant(
            String id, String tenantId) {
        return repository.findByIdAndTenantId(id, tenantId);
    }
}
~~~

Trong ví dụ, **insert** thể hiện ý định tạo mới và để duplicate key được xử lý rõ; **save** thường có thể ghi lại document đang tồn tại theo semantics insert/replace của repository. Không sử dụng **save** như một “update một field” nếu cần giữ các field khác ngoài object được ánh xạ hoặc cần concurrency control.

### 8.1. Tránh vô tình ghi đè khi gọi save

Một tình huống nguy hiểm:

1. Collection có document với các field **display_name**, **loyalty_points**, **email_verified**.
2. Ứng dụng cũ chỉ ánh xạ **id** và **displayName**, không đọc các field mới.
3. Service gọi **save** cả entity để đổi displayName.
4. Tùy thao tác mapping/replace, document được ghi lại có thể mất field chưa hiện diện trong object.

Nếu mục tiêu chỉ là cập nhật một field, thường thích hợp hơn:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query query = Query.query(
    Criteria.where("id").is("cust-001")
        .and("tenantId").is("tenant-01")
);

Update patch = new Update().set(
    "displayName", "An Updated");

var result = mongoTemplate.updateFirst(
    query, patch, CustomerDocument.class);
~~~

Spring Data MongoDB ánh xạ property **id** → **_id**, **tenantId** → **tenant_id**, **displayName** → **display_name** khi thực thi với entity **CustomerDocument**. **updateFirst** tránh thay toàn document nếu chỉ cần một field, nhưng vẫn phải xác định cách kiểm soát cạnh tranh và version phù hợp.

Hướng thực hành chính là **dùng Query/Update ở Spring Data layer với property Java** và kiểm tra raw BSON sau ghi. Với MongoTemplate, hãy đọc đúng kiểu kết quả mà phương thức thực tế trả về, không đánh đồng số document khớp với số document thay đổi hoặc với mức xác nhận bền vững.

### 8.2. @Version cho optimistic locking

Spring Data có annotation **@Version** cho một số kiểu document/entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "inventory")
public class InventoryDocument {
    @Id
    private String id;

    private long quantity;

    @Version
    private Long version;

    // Constructors/getters/setters theo cấu hình mapping.
}
~~~

Với optimistic locking, repository/template có thể kèm điều kiện version để phát hiện cập nhật từ một bản cũ. Khi xung đột, code cần xử lý lỗi phù hợp, đọc lại và quyết định nghiệp vụ; không retry mù nếu thao tác không idempotent. Hiệu lực và khả năng phát hiện conflict còn phụ thuộc đường ghi thực tế, write concern, API được dùng và việc tất cả writer có tôn trọng version hay không.

## 9. Chỉ mục và uniqueness gắn với field BSON thật

**@Id** tham gia chỉ mục _id, nhưng các truy vấn khác như **findByTenantIdAndDisplayName** cần đánh giá index riêng. Với truy vấn lọc theo tenant và tên, một chỉ mục ghép có thể phù hợp:

~~~javascript
db.customers.createIndex({
  tenant_id: 1,
  display_name: 1
});
~~~

Trong Spring Data, có thể mô tả index bằng annotation:

~~~java
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
@CompoundIndex(
    name = "tenant_display_idx",
    def = "{'tenant_id': 1, 'display_name': 1}"
)
public class IndexedCustomerDocument {
    // Các field và @Field tương ứng được khai báo ở đây.
}
~~~

**Quan trọng:** annotation mô tả metadata index, nhưng việc index có tự được tạo khi khởi động còn phụ thuộc **cấu hình auto-index-creation và phiên bản Spring Data**. Trong nhiều cấu hình hiện đại, tự tạo index không được bật mặc định. Với production, ưu tiên quản lý index qua quy trình migration/triển khai, có giám sát tác động và kiểm tra index đã tồn tại đúng key/options.

### 9.1. Unique index theo tenant hay toàn collection?

Nếu **customerCode** chỉ duy nhất trong mỗi tenant, index unique phải được thiết kế theo **(tenant_id, customer_code)**, không chỉ customer_code toàn collection:

~~~javascript
db.customers.createIndex(
  {tenant_id: 1, customer_code: 1},
  {unique: true, name: "uk_tenant_customer_code"}
);
~~~

Trong môi trường sharded, quy tắc unique index phụ thuộc shard key và tính năng của MongoDB; hãy đối chiếu topology trước khi tạo ràng buộc duy nhất. Ngoài ra, unique index không thay thế kiểm tra quyền theo tenant ở mọi query.

**Index nên xuất phát từ access pattern**: filter, sort, projection, số document được xem xét và đặc tính phân phối dữ liệu. Không tự tạo index cho mọi field chỉ vì nó được đánh dấu @Field.

## 10. Thay tên field là migration, không chỉ sửa @Field

Giả sử bản cũ lưu:

~~~json
{
  "_id": "cust-001",
  "fullName": "An Nguyen"
}
~~~

Bản mới muốn dùng Java **displayName** và BSON **display_name**:

~~~java
@Field("display_name")
private String displayName;
~~~

Nếu chỉ deploy code mới, document cũ **không tự sinh ra display_name**. Khi đọc bằng converter mới, property displayName có thể là null hoặc giá trị mặc định tùy model. Sau đó nếu service lưu lại toàn document, nó có thể vô tình làm mất trường cũ hoặc thông tin chưa được ánh xạ.

Một quy trình migration an toàn hơn:

1. **Khảo sát schema thực tế:** số document có **fullName**, **display_name**, cả hai hoặc không có; ghi nhận kiểu giá trị bất thường.
2. **Xác định hợp đồng mới:** tên field BSON chính thức, kiểu, nullability, default, index và API dùng nó.
3. **Chuẩn bị giai đoạn tương thích:** ứng dụng có thể đọc cả dạng cũ và mới thông qua adapter/converter hoặc mã migration rõ ràng khi cần; xác định nguồn sự thật.
4. **Backfill theo batch:** chuyển dữ liệu cũ, có checkpoint, xử lý bản ghi lỗi và giới hạn tải ghi.
5. **Đổi đường ghi và query:** sau khi mọi phiên bản còn chạy đã tương thích, ghi đúng **display_name** và dùng index đúng field.
6. **Đối soát:** so số lượng, dữ liệu trước/sau, trường thiếu, chỉ mục và kết quả truy vấn; chuẩn bị rollback.
7. **Kết thúc hỗ trợ field cũ:** chỉ sau khi hết window tương thích, các job và event cũ không còn sử dụng nó.

Ví dụ script MongoDB Shell minh họa rename khi đã xác nhận không còn writer cũ và không có xung đột tên field:

~~~javascript
db.customers.updateMany(
  {
    fullName: {$exists: true},
    display_name: {$exists: false}
  },
  {$rename: {fullName: "display_name"}}
);
~~~

**$rename** thay đổi document trên database, khác hẳn @Field chỉ cấu hình mapping. Script minh họa chưa giải quyết transaction qua mọi document, concurrent writer, đợt triển khai mixed-version, document có cả hai field và chiến lược rollback. Với dữ liệu production, cần migration có checkpoint/batch và kiểm thử trước.

### 10.1. Chuyển _id ObjectId sang BSON String khó hơn rename field

Giá trị **_id** là định danh document, không thể đơn giản rename sang một kiểu khác bằng **$rename** như field thông thường. Nếu bản cũ dùng **ObjectId** và bản mới yêu cầu **String UUID**:

- Định nghĩa một ID mới ổn định cho mỗi document cũ; **không sinh UUID mới mỗi lần đọc**.
- Lưu ánh xạ **oldObjectId → newUuid**, có uniqueness, theo dõi tiến độ.
- Tạo document mới hoặc collection mới với _id đúng kiểu, cập nhật mọi tham chiếu và event/cache theo kế hoạch.
- Duy trì đường đọc tương thích hoặc bảng ánh xạ trong thời gian chuyển đổi.
- Đối soát dưới ghi đồng thời, lỗi mạng và rollback.

**@MongoId(FieldType.STRING)** chỉ đảm bảo cách code mới muốn lưu/đọc kiểu field; nó không tự chuyển document cũ vốn có BSON ObjectId thành BSON String.

## 11. Đọc và kiểm tra dữ liệu BSON thật trong integration test

Unit test với mock MongoRepository không chứng minh mapping chạy đúng. Integration test phải ghi entity bằng Spring Data, sau đó kiểm tra **raw document** với MongoDB Java Driver hoặc MongoTemplate collection để thấy tên field và kiểu BSON thực tế.

Ví dụ phác thảo với Spring Boot test slice:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static com.mongodb.client.model.Filters.eq;

import java.time.Instant;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.data.mongodb.core.MongoTemplate;

@DataMongoTest
class CustomerMappingTest {
    @Autowired
    MongoTemplate template;

    @Test
    void storesExpectedBsonFieldNames() {
        template.insert(new CustomerDocument(
            "cust-001", "tenant-01", "An Nguyen",
            Instant.parse("2026-11-29T08:00:00Z")
        ));

        Document raw = template.getCollection("customers")
            .find(eq("_id", "cust-001"))
            .first();

        assertThat(raw).isNotNull();
        assertThat(raw.getString("_id")).isEqualTo("cust-001");
        assertThat(raw.getString("tenant_id"))
            .isEqualTo("tenant-01");
        assertThat(raw.getString("display_name"))
            .isEqualTo("An Nguyen");
        assertThat(raw.containsKey("displayName")).isFalse();
        assertThat(raw.getDate("created_at")).isNotNull();
    }
}
~~~

**@DataMongoTest** cần kết nối tới một MongoDB test phù hợp (hoặc Testcontainers theo cấu hình dự án); annotation không tự đảm bảo mọi môi trường có database chạy sẵn. Mã này giả định collection test sạch hoặc mỗi test dùng ID duy nhất/cleanup để không đụng duplicate key.

Kiểm tra bổ sung rất quan trọng:

- Với **@Id String** có giá trị 24-hex, raw **_id** là BSON String hay ObjectId?
- Với **@MongoId(FieldType.STRING)**, raw **_id** có được giữ nguyên String?
- Truy vấn **findByTenantIdAndDisplayName(...)** có khớp document đã lưu dưới **tenant_id/display_name**?
- Khi một field BSON vắng mặt hoặc null, constructor record/class có đọc được và xử lý đúng không?
- Embedded document có đúng nested path và kiểu array không?
- Instant, BigDecimal/Decimal128, enum và ID có round-trip đúng kiểu/giá trị?
- Khi rename field trong mixed-version deployment, dữ liệu cũ và mới có đọc được không?
- Repository **save** có làm mất field không được ánh xạ trong trường hợp ứng dụng đang chạy với schema cũ/mới?

### 11.1. Một test riêng để chứng minh String ID không bị đổi kiểu

~~~java
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;

template.insert(new CustomerWithStringId(
    "507f1f77bcf86cd799439011", "An"
));

Document raw = template.getCollection("customers")
    .find(com.mongodb.client.model.Filters.eq(
        "_id", "507f1f77bcf86cd799439011"))
    .first();

if (raw == null
        || !(raw.get("_id") instanceof String)) {
    throw new AssertionError("_id phải là BSON String");
}
~~~

Đoạn này là một fragment test độc lập, giả định **template** đã có từ môi trường integration test và collection được dọn đúng cách. Nó xác minh **BSON type thực**, không chỉ việc repository có thể tìm lại entity bằng String.

## 12. Những lỗi ánh xạ phổ biến

| Hiện tượng | Nguyên nhân hay gặp | Hướng khắc phục |
| --- | --- | --- |
| Repository tìm theo id được, native find BSON String không tìm thấy | @Id String 24-hex được chuyển thành BSON ObjectId | Kiểm tra raw _id; thống nhất ID mapping hoặc dùng @MongoId đúng loại |
| MongoTemplate query theo **display_name** chạy không như mong đợi | Dùng tên BSON lẫn tên Java property trong query có mapping | Với query entity, ưu tiên property Java; với native driver, dùng BSON field |
| Thay tên class làm ứng dụng đọc collection rỗng | Phụ thuộc tên collection suy ra theo class | Dùng @Document(collection = "...") cố định và migration có chủ đích |
| Field mới trong entity luôn null khi đọc dữ liệu cũ | Document cũ chưa có field BSON mới | Backfill, dual-read/adapter compatibility, schema validation |
| Document bị mất field khác sau **save** | Save/replace toàn object trong khi model không chứa mọi field đang lưu | Dùng update theo field, version, migration và contract giữa các writer |
| **@Indexed** có nhưng query vẫn scan lớn | Index chưa được tạo hoặc chưa phù hợp query/sort | Kiểm tra actual indexes, explain và quy trình tạo index |
| BigDecimal được lưu thành String thay vì Decimal128 | Cấu hình converter/target type chưa đúng kỳ vọng | Chỉ định targetType và test raw BSON |
| Instant đọc/ghi lệch mốc thời gian | Java time/codec/timezone hoặc dữ liệu cũ không đồng nhất | Chọn UTC Instant, test round-trip và migration |
| Duplicate key khi insert | Đã có _id hoặc unique business key | Xử lý xung đột nghiệp vụ, không retry cùng thao tác vô hạn |
| Object lồng bị mất/không truy vấn đúng | @Field trên parent hoặc child khác tên thực tế | Kiểm tra raw path và mapping nested query |
| Bản ghi bị lộ giữa các tenant | findById không ràng buộc tenant/authorization | Áp filter tenant và kiểm tra quyền ở application service |
| Truy vấn quá chậm dù trả ít document | Filter/sort không dùng index, document lớn | Dùng projection, index đúng access pattern, limit và explain |

## 13. Kiến trúc Java: domain model không nhất thiết giống persistence document

Không bắt buộc lớp nghiệp vụ phải mang trực tiếp **@Document**. Với dự án có nhiều datastore hoặc cần bảo vệ domain trước thay đổi lưu trữ, có thể tách:

~~~mermaid
flowchart LR
    API["REST / Message"] --> S["CustomerService"]
    S --> P["CustomerRepositoryPort"]
    P --> A["MongoCustomerAdapter"]
    A --> SD["Spring Data MongoRepository / MongoTemplate"]
    SD --> DB["MongoDB customers"]
    M["CustomerDomain"] -.-> S
    D["CustomerDocument @Document/@Id/@Field"] -.-> A
~~~

Ví dụ:

~~~java
import java.util.UUID;

public record Customer(
    UUID id, String tenantId, String displayName
) {}
~~~

Persistence document có thể:

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.mapping.MongoId;

@Document(collection = "customers")
public record CustomerMongoDocument(
    @MongoId(FieldType.STRING) String id,
    @Field("tenant_id") String tenantId,
    @Field("display_name") String displayName
) {}
~~~

Adapter thực hiện chuyển đổi **UUID ↔ canonical String** và kiểm tra input trước khi truy cập repository. Cách tách lớp có chi phí mã mapping, nhưng giúp code nghiệp vụ không phụ thuộc ObjectId hoặc field naming của MongoDB; đặc biệt có giá trị khi module cũng khảo sát Redis, Cassandra và Neo4j.

Không phải hệ thống nào cũng cần hai model cho một entity nhỏ. Nếu ứng dụng CRUD đơn giản và mức phụ thuộc đã được chấp nhận, trực tiếp dùng Spring Data entity vẫn hợp lý. Mục tiêu là **chủ động lựa chọn ranh giới**, không thêm abstraction chỉ vì mẫu thiết kế.

## 14. Bảo mật, kiểm soát dữ liệu và vận hành

Mapping annotation không thay thế các cơ chế quan trọng sau:

- **Authorization và tenant scope:** truy vấn theo **id** có thể trả document thuộc tenant khác nếu service không kiểm tra quyền. Prefer phương thức có tenant filter hoặc policy kiểm tra rõ.
- **Validation:** field bắt buộc, định dạng email, kích thước chuỗi, range số tiền và schema không tự được bảo đảm chỉ vì có @Field. Dùng validation ở API/domain cùng collection validator khi phù hợp.
- **Chỉ mục:** @Indexed/@CompoundIndex không bảo đảm deployment đã có index; xác minh bằng metadata và explain.
- **Schema evolution:** document cũ thiếu field, field đổi kiểu, nhiều phiên bản service cùng ghi có thể phá mapping.
- **Concurrency:** @Document/@Id không tránh lost update; dùng atomic update, version/optimistic locking hoặc transaction đúng scope.
- **Durability:** save/insert trả thành công theo write concern/cấu hình; không đồng nghĩa mọi replica đã fsync hoặc backup đã có dữ liệu.
- **Log:** tránh ghi nguyên document chứa dữ liệu cá nhân, credentials hoặc trường nhạy cảm vào log khi mapping lỗi.
- **Resource lifecycle:** MongoClient và MongoTemplate dùng chung theo vòng đời ứng dụng; cursor/session phải được quản lý theo request/transaction.

### Checklist trước khi đưa một entity vào production

1. Tên collection được cố định bằng @Document khi cần?
2. ID dùng đúng kiểu BSON theo hợp đồng hệ thống, đặc biệt khi có String 24-hex?
3. Tên property Java và tên field BSON đã được phân biệt rõ trong query repository, MongoTemplate và native driver?
4. Constructor/record mapping hoạt động với document thiếu field và các version dữ liệu khác nhau?
5. Kiểu số/timestamp/enum có round-trip chuẩn?
6. Index và uniqueness thực tế đã được tạo và đúng phạm vi tenant/sharding?
7. Update theo field hay replace toàn document được chọn đúng tình huống?
8. Có kiểm soát concurrent write/version và lỗi duplicate key?
9. Có migration/backfill và rollback nếu đổi tên hoặc kiểu field?
10. Có integration test kiểm tra raw BSON, không chỉ test Java object?

## 15. Bài tập tình huống

**Tình huống 1 — @Document.** Class **CustomerDocument** không khai báo tên collection. Nhóm đổi tên class thành **ClientDocument** sau refactor. Vì sao repository có thể không nhìn thấy dữ liệu cũ? Cách tránh?

**Tình huống 2 — @Id.** Java entity có **@Id String id = "507f1f77bcf86cd799439011"**. Truy vấn native driver bằng **Filters.eq("_id", sameString)** trả rỗng. Khả năng lỗi nào cần kiểm tra đầu tiên?

**Tình huống 3 — @MongoId.** Doanh nghiệp yêu cầu mọi customerId là BSON String, kể cả chuỗi 24-hex. Nên cân nhắc annotation nào và kiểm chứng bằng test gì?

**Tình huống 4 — @Field.** Java dùng **displayName**, MongoDB lưu **display_name**. Viết annotation phù hợp và tên property trong method repository tìm theo tên.

**Tình huống 5 — MongoTemplate.** Entity có **@Field("tenant_id") String tenantId**. Vì sao code **Criteria.where("tenantId")** là một lựa chọn tự nhiên khi query bằng MongoTemplate với entity?

**Tình huống 6 — Native Driver.** Một nhóm bỏ qua MongoTemplate và dùng **MongoCollection<Document>** để tìm theo **displayName**. Vì sao có thể không thấy document thực sự lưu **display_name**?

**Tình huống 7 — Migrate field.** Document cũ có **fullName**. Version mới chỉ có **@Field("display_name") String displayName**. Vì sao field displayName bị null dù code compile?

**Tình huống 8 — Upsert/save.** Một writer mới có field **loyalty_points**, writer cũ không biết field này nhưng save lại entity đầy đủ. Rủi ro nào xảy ra và nên dùng loại update nào?

**Tình huống 9 — Nested mapping.** **Address.postalCode** Java lưu thành **postal_code**, và Customer dùng **shipping_address**. Khi dùng query native driver, field path nào cần xem xét?

**Tình huống 10 — Index.** Một class có @CompoundIndex nhưng production vẫn không có index đó. Có thể do điều kiện cấu hình/quy trình nào?

**Tình huống 11 — Precision.** **BigDecimal price** cần bảo toàn giá trị tài chính. Cần kiểm tra target type nào và vì sao **double** không thích hợp?

**Tình huống 12 — Multi-tenant.** API gọi repository.findById("cust-001") và trả document trực tiếp. Điều gì còn thiếu dù mapping @Id đã chính xác?

**Tình huống 13 — Class metadata.** Document có field **_class** mang tên class Java cũ, sau khi rename package/class converter gặp lỗi loại. Cần xem phần nào của mapping và migration?

**Tình huống 14 — Test.** Test mock MongoRepository.save trả object đúng; nhóm kết luận **_id chắc chắn được lưu dưới BSON String**. Vì sao kết luận này không được chứng minh?

### Gợi ý trả lời

1. Tên collection mặc định có thể được suy từ tên entity; refactor class có thể làm thay đổi nơi repository truy vấn. Đặt **@Document(collection = "customers")** cố định và xử lý migration chủ động.
2. **@Id String** có thể chuyển một chuỗi hex hợp lệ thành BSON ObjectId. Kiểm tra raw BSON _id và kiểu query, không suy chỉ từ giá trị text.
3. Cân nhắc **@MongoId(FieldType.STRING)**; ghi bằng Spring Data rồi đọc raw document để xác minh **_id** thật sự có BSON type String, kể cả ID 24-hex.
4. Dùng **@Field("display_name")** trên displayName; repository có thể khai báo **findByDisplayName(...)** dựa trên property Java.
5. MongoTemplate dùng mapping context của entity để chuyển Java property **tenantId** thành field BSON **tenant_id**.
6. Native driver không tự dùng annotation @Field; query raw phải dùng **display_name** hoặc áp converter thích hợp.
7. @Field chỉ thay ánh xạ code mới, không rename BSON field đang lưu; phải có kế hoạch dual-read/backfill và sửa index/query.
8. Save/replace có thể làm mất field chưa có trong model cũ. Cân nhắc **Update.set(...)** trên field cần thay đổi với version/condition phù hợp, cùng quản lý triển khai mixed-version.
9. Path BSON là **shipping_address.postal_code**, không phải **shippingAddress.postalCode** khi query raw.
10. Auto-index creation có thể bị tắt và annotation chỉ là metadata; cần triển khai tạo index, kiểm tra quyền, version và kết quả thực tế.
11. Cân nhắc **FieldType.DECIMAL128**, kiểm tra converter và raw BSON, chọn thang đo/rounding; double là số dấu phẩy động nhị phân không bảo toàn chính xác mọi giá trị thập phân.
12. **Authorization/tenant filtering**. _id xác định document nhưng không chứng minh caller có quyền đọc.
13. Kiểm tra **MappingMongoConverter**, type mapper/alias metadata (ví dụ **@TypeAlias**) và compatibility của dữ liệu cũ; cần migration nếu tên class được lưu đã thay đổi.
14. Mock không chạy Spring Data mapping hay MongoDB encoder. Cần integration test lưu thật rồi kiểm tra raw BSON _id/field types.

## Ghi nhớ

**@Document xác định collection, @Id ánh xạ định danh Java sang _id, còn @Field ánh xạ tên/kiểu field giữa Java và BSON.** Ba annotation giải quyết các phần khác nhau của document mapping. Đặc biệt, **@Id String** có thể chuyển chuỗi giống ObjectId thành BSON ObjectId; nếu hệ thống yêu cầu String ID ổn định, cần cấu hình như **@MongoId(FieldType.STRING)** và kiểm tra raw BSON. Spring Data repository/MongoTemplate thường làm việc theo **property Java**, còn native driver thấy **field BSON thực tế**. Đổi annotation không tự di chuyển dữ liệu cũ; schema migration, index, concurrency, tenant scope và integration test mới giúp ánh xạ hoạt động đúng khi ứng dụng Java phát triển và dữ liệu tăng trưởng.
