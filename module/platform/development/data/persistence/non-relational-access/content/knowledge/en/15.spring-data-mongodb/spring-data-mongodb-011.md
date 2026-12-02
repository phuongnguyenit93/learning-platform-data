# Phân biệt save, insert và cập nhật từng phần để tránh ghi đè ngoài dự kiến

## 1. Bài toán: một lần lưu hồ sơ có thể làm mất thay đổi của người khác

Spring Data MongoDB cung cấp `MongoRepository`, `MongoTemplate` và nhiều cách ghi thuận tiện. Những tên phương thức như `save`, `insert`, `updateFirst` hoặc `upsert` nhìn qua khá giống nhau, nhưng **ý nghĩa ghi, điều kiện tồn tại và khả năng bảo vệ dữ liệu đồng thời rất khác**.

Giả sử MongoDB có tài liệu sản phẩm:

```javascript
{
  _id: "P-101",
  name: "Áo xanh",
  priceVnd: NumberLong("100000"),
  stock: 12,
  description: "Cotton",
  version: NumberLong("7")
}
```

Hai request cùng đọc version 7:

```text
T0  A đọc toàn bộ sản phẩm: name="Áo xanh", stock=12
T1  B đọc toàn bộ sản phẩm: name="Áo xanh", stock=12
T2  A đổi name="Áo navy", lưu entity đã đọc
T3  B đổi stock=11, lưu entity đã đọc với name="Áo xanh"
T4  Nếu không kiểm soát phiên bản: name có thể quay về "Áo xanh"
```

Request B chỉ có ý định trừ tồn kho, nhưng một lần lưu lại toàn bộ trạng thái cũ có thể vô tình **ghi đè tên** mà A vừa sửa. Trong thực tế, việc thiếu field ở DTO hoặc sự khác biệt giữa `null` và missing còn khiến các trường khác bị xóa/đổi ngoài ý muốn.

Bài thuộc chương **Spring Data MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát Java truy cập MongoDB, Redis, Cassandra và Neo4j cùng các vấn đề truy vấn, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này tập trung vào **chọn thao tác ghi MongoDB đúng ý định** trước khi đồng bộ thay đổi ra những kho khác.

Sau khi học, bạn có thể:

1. Phân biệt `save`, `insert`, `updateFirst`, `findAndModify`, `upsert` và thao tác thay thế tài liệu.
2. Hiểu khi nào một entity được lưu lại làm thay đổi các field mà request **không định sửa**.
3. Dùng `Update.set`, `unset`, `inc` và query điều kiện để sửa đúng những field cần thiết.
4. Áp dụng `@Version` và compare-and-set để ngăn lost update.
5. Thiết kế PATCH với ba trạng thái **không gửi field / gửi null / gửi giá trị**.
6. Xử lý duplicate, no-match, conflict, timeout không rõ commit và integration tests.

## 2. Chọn thao tác theo ý định, không theo tên quen thuộc

| Ý định nghiệp vụ | Lựa chọn thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Tạo đối tượng mới; ID phải chưa tồn tại | `insert` | `save` có thể cập nhật/thay thế đối tượng cùng ID |
| Lưu một entity hoàn chỉnh theo hợp đồng thay thế | `save` hoặc replace có kiểm soát | Tưởng đây là PATCH chỉ cập nhật các field được sửa |
| Chỉ thay đổi tên sản phẩm | `updateFirst` với `$set` ở đúng field | Đọc cả document rồi `save` một object cũ |
| Xóa giá trị một field nhưng giữ document | `Update.unset` | `save` một DTO có field null không rõ chính sách mapping |
| Tăng số lượng/counter có tính nguyên tử trên một document | `Update.inc` | Đọc số → cộng ở Java → `save` vô điều kiện |
| Sửa có điều kiện phiên bản | Filter `_id + version` và update nguyên tử | Kiểm tra version trong Java rồi ghi không điều kiện |
| Cập nhật và lấy document sau khi sửa | `findAndModify` + `returnNew(true)` | Đọc lại bằng một query rời rồi tưởng là cùng snapshot |
| Cập nhật nếu có, tạo mới nếu thiếu | `upsert` | Dùng khi thiếu field bắt buộc hoặc không có unique index |
| Tất-cả-hoặc-không cho nhiều document | Transaction MongoDB phù hợp | Tin rằng `saveAll` hoặc bulk tự tạo transaction |

**Nguyên tắc:** phương thức phải phản ánh **ý định tạo, thay thế hay sửa một tập thuộc tính**. Không chọn `save` chỉ vì nó ít dòng code.

### 2.1. Ranh giới nguyên tử là một document hay nhiều document?

MongoDB có ngữ nghĩa nguyên tử đối với một thao tác ghi trên **một document**. Vì vậy, `updateFirst` với filter và các operator trong một lệnh có thể bảo vệ điều kiện trên document đó.

Nếu nghiệp vụ phải cập nhật **hai document khác nhau** hoặc ghi outbox cùng nguồn trong một thay đổi nguyên tử, cần một transaction MongoDB được cấu hình đúng. Gọi `save` hai lần trong một method Java thông thường không tự tạo transaction.

## 3. Mô hình entity minh họa cho bài học

Dùng một lớp lưu trữ riêng để thể hiện cách Spring Data ánh xạ document:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.mapping.MongoId;

@Document("products")
public class ProductDocument {

    @MongoId(FieldType.STRING)
    private String id;

    private String name;

    @Field("price_vnd")
    private Long priceVnd;

    private Integer stock;

    private String description;

    @Version
    private Long version;

    // Constructor, getters và setters theo convention của dự án.
}
```

Các quyết định quan trọng:

- `@Document("products")` xác định collection.
- `@MongoId(FieldType.STRING)` minh họa lựa chọn giữ `_id` dạng **BSON String** cho mã sản phẩm `P-101`. Nếu schema dùng ObjectId, phải thiết kế conversion khác.
- `@Field("price_vnd")` ánh xạ Java property `priceVnd` sang BSON field `price_vnd`.
- `@Version` đánh dấu trường phục vụ **optimistic locking** trong những thao tác Spring Data hỗ trợ.
- Dùng `Long` cho version giúp phân biệt entity mới chưa có version trong Java. Giá trị version ban đầu/khả năng nhận biết entity mới phụ thuộc cơ chế is-new và loại property được Spring Data sử dụng; không tự gán bừa version ở controller.

Ví dụ giả định một cấu hình Spring Data MongoDB tương thích với annotation và API đang dùng. Các import cho `MongoTemplate`, `Query`, `Criteria`, `Update` sẽ xuất hiện theo từng ví dụ.

### 3.1. Entity khác DTO API

Không nhận nguyên một `ProductDocument` từ mọi POST/PATCH rồi lưu trực tiếp. DTO của client thường không chứa đủ mọi field của database, có thể không có version hoặc có field khách hàng không được phép sửa.

Một cấu trúc rõ hơn:

```text
HTTP DTO
   -> validation + authorization
Application command
   -> repository port / operation intent
Spring Data MongoDB adapter
   -> MongoTemplate / MongoRepository
MongoDB collection
```

Tầng adapter quyết định **những field nào được ghi**, thay vì dựa vào một phép copy toàn bộ DTO sang entity.

## 4. `insert`: tạo mới và không âm thầm ghi đè tài liệu đã tồn tại

Spring Data MongoDB có:

```java
public interface ProductRepository
        extends MongoRepository<ProductDocument, String> {
}
```

Khi tạo sản phẩm mới:

```java
ProductDocument product = new ProductDocument();
product.setId("P-101");
product.setName("Áo xanh");
product.setPriceVnd(100_000L);
product.setStock(12);

ProductDocument created = productRepository.insert(product);
```

`insert` diễn đạt ý định **chỉ thêm tài liệu mới**. Nếu `_id = "P-101"` đã tồn tại và unique index bảo vệ định danh, thao tác chèn không được đổi thành cập nhật. MongoDB báo lỗi duplicate key, thường được Spring Data dịch thành một ngoại lệ thuộc nhóm `DuplicateKeyException` hoặc exception tương ứng.

### 4.1. Khi nào ID được sinh?

Nếu entity không có `id`, tùy kiểu ID và mapping, Spring Data/driver có thể sinh ID khi insert. Đừng suy ra mọi entity với `String id = null` sẽ tự sinh **một mã nghiệp vụ dạng `P-101`**. Nếu ứng dụng yêu cầu ID theo quy tắc nghiệp vụ, tạo ID ở ranh giới phù hợp và kiểm tra uniqueness tại database.

Đối với các collection có `_id` kiểu ObjectId, nên định nghĩa policy ID rõ ràng. Việc tự chuyển String 24 ký tự hex sang ObjectId ở một mapping khác có thể tạo bất đồng loại ID; `@MongoId(FieldType.STRING)` trong ví dụ nhằm **tránh nhập nhằng** cho collection này.

### 4.2. Kiểm tra tồn tại trước insert không tránh race

Không đủ an toàn:

```java
if (!productRepository.existsById(id)) {
    productRepository.insert(newProduct);
}
```

Hai request có thể cùng thấy “chưa có” rồi cùng insert. **Unique index** vẫn là lớp bảo vệ cuối cùng. Xử lý duplicate tại adapter/service như một tình huống cạnh tranh hoặc intent trùng, thay vì dựa vào pre-check.

### 4.3. Duplicate key không nhất thiết là retry thành công

Nếu client timeout sau khi insert nhưng server đã commit, lần gửi lại cùng ID có thể nhận duplicate key. Nhưng duplicate cũng có thể do **một người khác** tạo document cùng ID.

Muốn chứng minh cùng ý định, dùng `operationId`, payload hash hoặc operation record với cơ chế nguyên tử phù hợp. Không map mọi duplicate key thành “đã tạo thành công trước đó” nếu thiếu bằng chứng.

## 5. `save`: tạo khi được xem là mới, lưu trạng thái entity khi đã có ID

`MongoRepository.save(entity)` và `MongoTemplate.save(entity)` thuận tiện cho việc lưu một đối tượng. Tuy nhiên `save` **không phải một bản vá gồm những field vừa thay đổi**.

Theo metadata và chính sách is-new của Spring Data, entity mới có thể đi qua đường insert; entity đã được nhận biết là tồn tại được lưu lại qua cơ chế ghi trạng thái mapped entity. Với entity **không có version** hoặc một số trường hợp mapping, `save` có thể mang ý nghĩa upsert/replace khi dùng ID đã có; với **`@Version`**, Spring Data sử dụng cơ chế optimistic locking và có thể từ chối lưu nếu version không khớp hoặc target không còn tồn tại.

Vì vậy không có một câu an toàn kiểu “`save` lúc nào cũng INSERT nếu ID chưa tồn tại” hoặc “`save` lúc nào cũng UPDATE đúng một field”. Phải đọc **entity newness, mapping, version và hành vi của API đang dùng**.

### 5.1. Code lưu lại entity đã đọc

```java
ProductDocument product = productRepository.findById("P-101")
    .orElseThrow(ProductNotFoundException::new);

product.setName("Áo navy");
productRepository.save(product);
```

Đây là một cách lưu **entity state**. Nếu entity được đọc từ trước và có `description`, `stock` hoặc field khác đã cũ, lưu toàn bộ state có thể ghi lại trạng thái không còn mới, trừ khi cơ chế version phát hiện xung đột.

Nếu chỉ muốn đổi tên, ứng dụng có thể dùng `Update.set("name", ...)` với filter thích hợp, để tránh vô tình mang các field khác vào thao tác.

### 5.2. `save` trên POJO không có dirty tracking kiểu JPA mặc định

Không nên suy rằng vì lập trình viên chỉ gọi `setName()`, Spring Data MongoDB sẽ tự tìm ra “chỉ name dirty” và phát `$set` đúng field đó theo cơ chế JPA persistence context.

Cơ chế lưu của Spring Data MongoDB dựa trên **trạng thái entity được mapped** và đường ghi của `save`, không phải một lời hứa phổ quát về dirty checking/field-level patch. Với `@Version`, chi tiết lệnh có thể khác cách ghi của entity không version, nhưng **mục đích vẫn là lưu trạng thái entity theo mapper**, không phải chỉ trường đã đổi trong command PATCH.

### 5.3. Một tài liệu có field chưa được entity khai báo

Ví dụ BSON chứa:

```javascript
{
  _id: "P-101",
  name: "Áo xanh",
  stock: 12,
  extraMetadata: { source: "legacy" }
}
```

Nếu Spring Data entity không có `extraMetadata`, đường lưu **thay thế document** có thể loại bỏ field này. Với đường lưu versioned và mapping đặc thù, hành vi với field không được mapped/null có thể phụ thuộc cách update document được xây.

**Đừng đặt giả định “unmapped fields chắc chắn luôn còn” hoặc “chắc chắn luôn mất” cho mọi phiên bản/cấu hình**. Nếu cần preserve field, dùng cập nhật có chọn lọc và integration test kiểm tra BSON thật sau khi ghi.

## 6. Thí nghiệm lost update với hai bản entity

Giả sử tạm thời một entity **không khai báo `@Version`**, hoặc một writer bỏ qua optimistic locking:

```java
ProductDocument a = productRepository.findById("P-101")
    .orElseThrow();

ProductDocument b = productRepository.findById("P-101")
    .orElseThrow();

a.setName("Áo navy");
productRepository.save(a);

b.setStock(11);
productRepository.save(b);
```

Đây là mẫu minh họa một lịch sử cập nhật cũ: `b` vẫn mang `name="Áo xanh"` nên việc lưu lại trạng thái `b` có thể ghi đè thay đổi của `a`.

**Cẩn trọng:** nếu entity có `@Version` và mọi writer đi qua đường optimistic locking phù hợp, lần `save(b)` với version cũ phải bị từ chối thay vì âm thầm ghi đè. Khi kiểm thử vấn đề, hãy tách rõ kịch bản **không có OCC** và kịch bản **có OCC**.

### 6.1. Vì sao `synchronized` trong service không đủ?

`synchronized` chỉ khóa những luồng cùng chia sẻ lock trong **một JVM**. Khi ứng dụng chạy trên nhiều pod hoặc có job/consumer riêng, lock đó không bảo vệ MongoDB.

Điều kiện chống lost update phải được bảo vệ **ở thao tác database** bằng version/CAS, update operator phù hợp hoặc transaction/lock theo yêu cầu.

### 6.2. Không thể sửa bằng cách đọc lại sau `save`

Đọc lại chỉ cho biết trạng thái tại một thời điểm **sau ghi**, không ngăn lần save đã ghi đè trước đó. Nếu cần tránh mất thay đổi, phải **ngăn thao tác không còn hợp lệ trước/đúng lúc commit**, không chỉ phát hiện khi đã muộn.

## 7. `@Version`: optimistic locking cho entity được lưu bởi Spring Data

`@Version` cho phép Spring Data MongoDB dùng version trong những thao tác được hỗ trợ để nhận diện entity đã thay đổi kể từ lúc được đọc.

```java
@Document("products")
public class ProductDocument {
    @MongoId(FieldType.STRING)
    private String id;

    private String name;

    @Version
    private Long version;

    // ...
}
```

Ví dụ:

```text
A đọc version=7
B đọc version=7
A save -> version được tăng theo cơ chế Spring Data
B save -> version cũ không khớp -> optimistic locking conflict
```

Khi cập nhật versioned entity theo đường `save` được hỗ trợ, Spring Data có thể ném `OptimisticLockingFailureException` nếu bản ghi đã được cập nhật bởi người khác. Khả năng phát hiện xung đột phụ thuộc **acknowledged writes** và phiên bản Spring Data/driver phù hợp; `w:0` không thích hợp khi cần xác nhận conflict.

### 7.1. Xử lý lỗi ở service

```java
try {
    productRepository.save(product);
} catch (OptimisticLockingFailureException ex) {
    throw new ProductVersionConflictException(
        "Product changed since last read", ex
    );
}
```

`ProductVersionConflictException` là exception do ứng dụng định nghĩa. REST API có thể trả `409 Conflict` hoặc `412 Precondition Failed` khi dùng HTTP `If-Match`, tùy hợp đồng.

**Không** tự bắt exception rồi đọc version mới và `save` lại toàn entity cũ nếu điều đó sẽ ghi đè ý định của request khác.

### 7.2. Version không bảo vệ đường ghi bỏ qua điều kiện

Nếu một job dùng raw MongoDB driver:

```java
productsRaw.updateOne(
    Filters.eq("_id", "P-101"),
    Updates.set("name", "Áo đen")
);
```

thì annotation `@Version` trên Java entity không tự được MongoDB server biết đến. Nó chỉ có tác dụng thông qua **đường mapping/ghi áp dụng quy tắc version**.

Tương tự, nếu gọi `MongoTemplate.updateFirst` với query chỉ có ID, ứng dụng không thể mặc định thao tác này sẽ tự từ chối khi một request khác đã sửa version. Muốn CAS, phải đưa **expectedVersion** vào filter.

### 7.3. Không gán version thủ công không kiểm soát

Đừng để client tùy ý gửi version “999999” rồi save một entity và mong Spring Data bảo vệ nghiệp vụ. Version là token kiểm soát đồng thời, không phải field tự do để người dùng tăng/giảm.

Đặt `expectedVersion` trong command, validate miền giá trị, và bảo đảm version hiện tại do nguồn dữ liệu quản lý.

## 8. `MongoTemplate.updateFirst`: sửa đúng các field cần thay đổi

Khác `save`, `updateFirst` nhận:

- `Query`: điều kiện tìm document.
- `Update`: tập operator như `$set`, `$unset`, `$inc`.
- Entity class hoặc collection name để áp dụng mapping tùy overload.

Ví dụ chỉ đổi tên:

```java
Query query = Query.query(
    Criteria.where("_id").is("P-101")
);

Update update = new Update()
    .set("name", "Áo navy");

UpdateResult result = mongoTemplate.updateFirst(
    query, update, ProductDocument.class
);
```

Câu lệnh có ý nghĩa tương tự:

```javascript
db.products.updateOne(
  { _id: "P-101" },
  { $set: { name: "Áo navy" } }
)
```

Đường update có chọn lọc giúp không gửi `stock`, `description`, `price_vnd` chỉ vì chúng có trong một entity cũ.

### 8.1. Phân biệt không match và không sửa giá trị

```java
if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "Write was not acknowledged"
    );
}

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

- `matched=0`: không có document khớp filter ở thời điểm update.
- `matched=1, modified=0`: có thể vì giá trị đặt giống giá trị đang lưu, hoặc trường hợp update không làm thay đổi BSON theo semantics MongoDB.
- `modified=1`: document đã thay đổi theo result acknowledged.

Không hiểu `modified=0` là “không có sản phẩm”; cần xem `matchedCount` và điều kiện query.

### 8.2. Lưu ý trường version

Với entity có `@Version`, Spring Data MongoDB có cơ chế **tăng version tự động cho một số update không chỉ định version** theo hành vi của `Update` và bản phát hành tương ứng. Nhưng **tăng version không giống kiểm tra expectedVersion**.

Nếu một request cần chống lost update, bạn **phải đặt version kỳ vọng vào query**, không dựa vào việc version tự tăng sau ghi. Khi tự `Update.inc("version", 1L)`, không nên đồng thời để thêm một cơ chế tăng version lần nữa mà chưa xác minh cách mapper nhận diện update.

## 9. CAS bằng `updateFirst`: chặn ghi đè dựa trên expectedVersion

Một phiên bản cập nhật tên an toàn hơn:

```java
static UpdateResult renameIfCurrent(
    MongoTemplate mongoTemplate,
    String id,
    long expectedVersion,
    String newName
) {
    if (expectedVersion < 0) {
        throw new IllegalArgumentException("Invalid version");
    }

    Query query = Query.query(
        Criteria.where("_id").is(id)
            .and("version").is(expectedVersion)
    );

    Update update = new Update()
        .set("name", newName)
        .inc("version", 1L);

    return mongoTemplate.updateFirst(
        query, update, ProductDocument.class
    );
}
```

Trong ví dụ, trường `version` được **đưa vào cả điều kiện và thao tác tăng**. Nó được thực thi trong cùng thao tác update trên document nên hai request dùng cùng `expectedVersion` không thể cùng cập nhật phiên bản đó khi các writer tuân thủ quy tắc.

Khi dùng `@Version` cùng custom updates, cần quy ước **một cách tăng version**: ở đây đã chỉ định `inc`, không để nhiều cơ chế cùng tăng ngoài dự kiến.

### 9.1. Kết quả zero match chưa phân biệt NOT_FOUND và CONFLICT

Nếu `matched=0`, có hai khả năng:

- Sản phẩm chưa tồn tại/bị xóa.
- Sản phẩm tồn tại nhưng version không còn bằng expectedVersion.

Có thể đọc lại theo ID để phân loại **ở thời điểm đọc lại**. Nhưng dữ liệu có thể đổi thêm giữa hai lệnh, nên đọc lại không phải một snapshot của thời điểm CAS bị từ chối.

```java
if (result.getMatchedCount() == 0) {
    boolean exists = mongoTemplate.exists(
        Query.query(Criteria.where("_id").is(id)),
        ProductDocument.class
    );
    // exists == false: không thấy khi kiểm tra lại
    // exists == true: khả năng version conflict.
}
```

Nếu API cần chứng minh kết quả chính xác của một intent sau lỗi mạng, phải lưu thêm operation ID/operation record thích hợp; chỉ đọc lại trạng thái hiện tại có thể chưa đủ.

### 9.2. Không tạo transaction cho mỗi CAS một document nếu không cần

Một update đơn lẻ với filter phiên bản và các update operators trên **một document** đã có ranh giới nguyên tử phù hợp. Transaction nhiều document có thể cần khi đồng thời sửa stock và ledger ở các document riêng, nhưng không phải điều kiện bắt buộc chỉ để đổi tên một document.

## 10. `findAndModify`: cập nhật và nhận document mới trong cùng thao tác

Khi service cần biết trạng thái **ngay sau chính thao tác cập nhật**, dùng `findAndModify` với tùy chọn `returnNew(true)`.

```java
Query query = Query.query(
    Criteria.where("_id").is(productId)
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("name", newName)
    .inc("version", 1L);

FindAndModifyOptions options =
    FindAndModifyOptions.options().returnNew(true);

ProductDocument updated = mongoTemplate.findAndModify(
    query,
    update,
    options,
    ProductDocument.class
);

if (updated == null) {
    // Không có document match; xử lý NOT_FOUND/CONFLICT.
} else {
    // updated là document sau thay đổi của thao tác.
}
```

Lợi ích so với `updateFirst` rồi `findById`:

- Trả về trạng thái sau update trong cùng một thao tác trên document.
- Tránh một lượt đọc riêng có thể thấy phiên bản do request khác cập nhật sau đó.
- Phù hợp với CAS yêu cầu trả version mới hoặc giá trị được server cập nhật.

**Giới hạn:** nếu query không match, trả `null` không tự phân biệt thiếu ID với conflict. Và khi client timeout sau gửi, trạng thái commit vẫn có thể chưa xác định; `findAndModify` không làm mọi lỗi mạng biến mất.

### 10.1. `returnNew` khác `upsert`

`returnNew(true)` chỉ chọn **document trả về trước hay sau update**. Nó **không** có nghĩa sẽ tự tạo mới document nếu không match. Nếu muốn tạo, phải bật `upsert(true)` có chủ ý; nếu muốn CAS không tạo dữ liệu mới, giữ upsert tắt.

### 10.2. Dữ liệu trả về phụ thuộc projection/mapping

Nếu query dùng field mapping, converter hoặc projection tùy biến, object nhận được có thể không chứa mọi BSON field. Không dùng object đó làm bằng chứng tồn tại của các field ngoài contract khi mapper bỏ qua chúng.

## 11. PATCH ba trạng thái: không gửi, null và giá trị

Một request thay đổi profile có thể là:

```json
{}
```

Nghĩa là **không động đến nickname**.

```json
{"nickname": null}
```

Có thể được hợp đồng quy định là **xóa nickname**.

```json
{"nickname": "Minh"}
```

Nghĩa là **gán nickname mới**.

MongoDB phân biệt:

- `$set: {nickname: null}`: field **tồn tại** với BSON Null.
- `$unset: {nickname: ""}`: field **không còn tồn tại**.
- Không có operator trên `nickname`: giữ nguyên field hiện tại.

**JSON PATCH semantics phải được định nghĩa ở tầng API**. Không mặc định mọi JSON null đều phải chuyển sang `$unset`; đối với JSON Merge Patch, JSON Patch hay custom PATCH, quy tắc có thể khác nhau.

### 11.1. Dùng JsonNode để giữ thông tin field presence

Ví dụ với Jackson:

```java
static Update buildNicknamePatch(JsonNode payload) {
    Update update = new Update();

    if (!payload.has("nickname")) {
        return update; // Không thay đổi nickname.
    }

    JsonNode node = payload.get("nickname");
    if (node.isNull()) {
        update.unset("nickname");
    } else if (node.isTextual()) {
        String nickname = node.asText();
        if (nickname.isBlank()) {
            throw new IllegalArgumentException(
                "Nickname cannot be blank"
            );
        }
        update.set("nickname", nickname);
    } else {
        throw new IllegalArgumentException(
            "Nickname must be string or null"
        );
    }

    return update;
}
```

Hàm chỉ tạo `Update`, **chưa gửi lệnh**. Nếu payload không có field cần đổi, nên trả “no changes” và không gọi database bằng một update rỗng. Ứng dụng cũng nên từ chối hoặc xử lý có kiểm soát các field không được hỗ trợ.

### 11.2. Vì sao DTO nullable dễ làm sai PATCH?

```java
public record ProfilePatch(String nickname) {}
```

Khi Jackson deserialize, `nickname == null` có thể đến từ **field thiếu** hoặc field có JSON null. Nếu service không giữ thông tin presence, nó không biết nên giữ hay xóa.

Có thể dùng `JsonNode`, kiểu tri-state do ứng dụng định nghĩa hoặc thư viện hỗ trợ field presence đã được kiểm chứng; không dùng `Optional` đơn thuần rồi mặc định nó giải quyết đủ ba trạng thái.

### 11.3. Chỉ update field được cho phép

Không cho client truyền:

```json
{"_id":"P-101","version":999,"isAdmin":true}
```

rồi tự động chuyển mọi property thành `Update.set(name, value)`. Điều này có thể tạo **mass assignment vulnerability** hoặc phá bất biến.

Danh sách field được phép PATCH phải được whitelist, kiểm tra quyền theo entity/tenant, validate kiểu và thực hiện conditional update nếu cần.

## 12. `Update.set`, `unset`, `inc` và các operator khác

Spring Data MongoDB `Update` là công cụ biểu diễn MongoDB update operators.

| Thao tác Spring | Tương đương MongoDB | Use case |
| --- | --- | --- |
| `new Update().set("name", "X")` | `$set` | Gán một field |
| `new Update().unset("nickname")` | `$unset` | Loại field |
| `new Update().inc("stock", -1)` | `$inc` | Điều chỉnh số nguyên/counter |
| `new Update().setOnInsert("createdAt", date)` | `$setOnInsert` | Chỉ gán khi upsert tạo mới |
| `new Update().push("tags", tag)` | `$push` | Thêm phần tử vào array |
| `new Update().addToSet("tags", tag)` | `$addToSet` | Thêm khi phần tử chưa có theo điều kiện equality |
| `new Update().pull("tags", tag)` | `$pull` | Xóa phần tử khớp khỏi array |
| `new Update().rename("oldName", "newName")` | `$rename` | Đổi tên field theo nhu cầu migration |

Đây là các operator khác nhau, không thể thay thế bằng một lần `save` mà không xét concurrency và mapping.

### 12.1. Tăng stock: đừng đọc rồi save

Rủi ro:

```java
ProductDocument product = repository.findById(id)
    .orElseThrow();

product.setStock(product.getStock() - 1);
repository.save(product);
```

Hai request có thể cùng đọc stock=12 và cùng lưu stock=11 nếu không có OCC phù hợp.

Một hướng dùng update operator nguyên tử:

```java
Query query = Query.query(
    Criteria.where("_id").is(id)
        .and("stock").gt(0)
);

Update update = new Update()
    .inc("stock", -1);

UpdateResult result = mongoTemplate.updateFirst(
    query, update, ProductDocument.class
);
```

Điều kiện `stock > 0` và `$inc` trong cùng update bảo vệ bất biến **stock không bị trừ dưới 0 bởi đường ghi này**, với giả định các writer khác tuân thủ quy tắc và stock là kiểu số hợp lệ.

### 12.2. Không hiểu `matched=0` là lỗi mạng

Nếu không có document nào match `_id` và `stock > 0`, có thể:

- ID không tồn tại.
- Stock bằng 0.
- Stock thiếu/sai kiểu.
- Một thay đổi đồng thời làm điều kiện không còn đúng.

Hãy phân loại kết quả theo nghiệp vụ; không tự retry vì “update không thành công” trong khi thực chất điều kiện đã bị từ chối.

### 12.3. `$inc` không tự làm intent idempotent

Nếu client timeout sau khi `$inc("stock",-1)` đã được server áp dụng, retry toàn use case có thể trừ **hai lần**. Muốn gắn một lần trừ với một đơn hàng, cần ID ổn định, điều kiện và/hoặc ledger tương ứng.

## 13. Cập nhật nested field và array: một đường dẫn sai có thể thay cả object

Document:

```javascript
{
  _id: "P-101",
  profile: {
    displayName: "Áo xanh",
    language: "vi",
    theme: "light"
  }
}
```

Nếu chỉ đổi `displayName`:

```java
new Update()
    .set("profile.displayName", "Áo navy");
```

sẽ nhắm vào một field lồng cụ thể.

Trong khi:

```java
new Update()
    .set("profile", Map.of("displayName", "Áo navy"));
```

gán lại **toàn bộ giá trị `profile`** theo object được serialize, có thể làm mất `language` và `theme`.

### 13.1. Dotted path không tự giải quyết mọi trường hợp

Nếu `profile` hiện tại là String hoặc kiểu khác Object, update dotted path có thể lỗi. Nếu cấu trúc array chứa nhiều phần tử cần cập nhật theo predicate, có thể cần positional operator hoặc array filters; không dùng `set("addresses", partialList)` nếu chỉ muốn cập nhật một địa chỉ.

### 13.2. Thao tác trên array thay vì save list cũ

Giả sử hai request cùng muốn thêm tag:

```text
A đọc tags = ["basic"]
B đọc tags = ["basic"]
A thêm "summer" và save -> ["basic","summer"]
B thêm "sale" và save -> ["basic","sale"]
```

Một tag có thể bị mất nếu lưu toàn bộ list theo snapshot cũ.

Với use case thêm phần tử nếu chưa có:

```java
mongoTemplate.updateFirst(
    Query.query(Criteria.where("_id").is(id)),
    new Update().addToSet("tags", "summer"),
    ProductDocument.class
);
```

Dùng `$push` khi cho phép trùng và thứ tự thêm là điều cần thiết. Để loại phần tử, `pull` phù hợp hơn ghi đè cả list. Không suy ra MongoDB array là một set nghiệp vụ hoàn chỉnh chỉ từ `addToSet`: điều kiện equality của object, thứ tự và phần tử legacy vẫn cần kiểm chứng.

## 14. `upsert`: update nếu match, tạo mới nếu không match

`MongoTemplate.upsert(query, update, EntityClass.class)` có ý nghĩa **tạo document khi không tìm thấy**. Nó khác `insert` và cũng khác `updateFirst` mặc định.

```java
Query query = Query.query(
    Criteria.where("_id").is("P-101")
);

Update update = new Update()
    .set("name", "Áo navy")
    .setOnInsert("createdAt", new Date())
    .setOnInsert("stock", 0);

UpdateResult result = mongoTemplate.upsert(
    query, update, ProductDocument.class
);
```

- Nếu document match: áp dụng update trên document đó.
- Nếu không match: MongoDB có thể tạo document mới từ điều kiện và update fields theo ngữ nghĩa upsert.
- `setOnInsert` chỉ có tác dụng ở nhánh tạo mới.
- `getUpsertedId()` có thể cho biết ID được tạo nếu nhánh upsert thành công theo mức acknowledgment.

### 14.1. Cẩn trọng: điều kiện version có thể dẫn tới upsert sai

Không nên chuyển một CAS update:

```java
Query.query(
    Criteria.where("_id").is(id)
        .and("version").is(expectedVersion)
)
```

sang `upsert` chỉ để “tránh trả no-match”. Nếu ID tồn tại nhưng version khác, query không match; nhánh upsert có thể cố **tạo tài liệu khác/cùng _id**, dẫn đến duplicate-key hoặc hành vi không mong muốn.

**CAS có mục tiêu “chỉ sửa nếu version đúng” thường phải dùng `updateFirst`/`findAndModify` với upsert tắt**, không phải tự động tạo mới.

### 14.2. Upsert cần uniqueness để chống race

Hai request cùng không tìm thấy document có thể cạnh tranh tạo mới. Unique index trên `_id` hoặc khóa nghiệp vụ phù hợp vẫn cần để bảo vệ định danh. Không dựa vào `upsert` như một transaction nguyên tử đa document hay “always only once” cho mọi ý định.

### 14.3. Không dùng upsert để tạo document thiếu field bắt buộc

Nếu entity yêu cầu `sku`, `currency`, `createdAt`, `ownerId` nhưng Update chỉ có `name`, nhánh tạo mới có thể tạo document thiếu các trường đó hoặc bị schema validation từ chối.

Thiết kế tách rõ:

- **Create command:** validate đủ dữ liệu, `insert`.
- **Update-existing command:** `updateFirst`/CAS với upsert false.
- **Create-or-update thật sự:** `upsert`, có `setOnInsert` và validation/unique index thích hợp.

## 15. `save`, `insert` và `upsert` khi tài liệu đã/không tồn tại

| Trạng thái đầu vào | `insert` | `save` | `updateFirst` | `upsert` |
| --- | --- | --- | --- | --- |
| ID chưa tồn tại | Tạo mới khi hợp lệ | Có thể tạo mới theo is-new/version/mapping | Mặc định 0 matched, không tạo | Tạo mới theo query/update |
| ID đã tồn tại | Duplicate key/unique conflict | Lưu entity state, có thể có OCC | Sửa field được chỉ định khi filter match | Sửa khi match |
| ID tồn tại nhưng version khác | Tạo mới cùng ID bị từ chối | Có `@Version`: có thể bị optimistic locking failure | Query CAS: 0 matched | Có thể rẽ nhánh tạo mới không mong muốn |
| Payload chỉ có một field | Không đủ cho schema create nếu field bắt buộc | Có nguy cơ mất/làm đổi field không gửi | Phù hợp nếu dùng `$set` chọn lọc | Cần xét đủ field cho nhánh tạo mới |
| Cần kết quả document mới | Entity insert/save được trả về | Entity được trả về theo API | Chỉ có UpdateResult | Upsert ID hoặc UpdateResult |
| Cần cập nhật rồi trả state sau | Không phải mục đích chính | Không phải một lệnh PATCH có trả document sau update | Có thể đọc lại nhưng có race | Có thể dùng `findAndModify` theo mục đích |

Bảng mô tả **ý nghĩa và hướng chọn**, không phải một đặc tả đầy đủ cho mọi phiên bản Spring Data. Khi code dùng `@Version`, custom converter hoặc transaction, phải kiểm chứng hành vi thực tế bằng integration tests.

## 16. `saveAll` không có nghĩa là transaction và không phải PATCH hàng loạt

Một phương thức quen thuộc:

```java
List<ProductDocument> saved =
    productRepository.saveAll(products);
```

Nó không hứa:

- Tất cả document cùng commit hoặc cùng rollback.
- Tất cả document được ghi bằng một lệnh duy nhất.
- Tất cả update giữ thứ tự toàn cục khi có lỗi/hệ phân tán.
- Tất cả entity được tự merge từng field.
- Mỗi item có một trạng thái conflict dễ phân biệt.

Tùy phiên bản/implementation và trạng thái is-new của entity, `saveAll` có thể có đường đi tối ưu cho các entity mới hoặc lưu từng entity. Đừng dựa vào chi tiết tối ưu nội bộ như một hợp đồng nghiệp vụ.

### 16.1. BulkOperations và per-item result

Khi cần nạp dữ liệu lớn, `MongoTemplate.bulkOps` hỗ trợ gom nhiều thao tác:

```java
BulkOperations bulk = mongoTemplate.bulkOps(
    BulkOperations.BulkMode.UNORDERED,
    ProductDocument.class
);

bulk.updateOne(
    Query.query(Criteria.where("_id").is("P-101")),
    new Update().set("name", "Áo navy")
);

BulkWriteResult result = bulk.execute();
```

Đây là **bulk update**, không phải tập `save` từng entity có đầy đủ lifecycle của repository. Trong Spring Data MongoDB, đường bulk có những giới hạn về **entity callbacks, auditing, versioning** so với các thao tác entity thông thường; không giả định `@Version` và mọi mapping callback sẽ được áp dụng y hệt `save`. Cần kiểm tra bản phát hành và ghi rõ expectedVersion trong từng filter nếu có CAS.

### 16.2. Trả kết quả từng item khó hơn số đếm tổng

Bulk result thường có số matched/modified/inserted tổng. Nếu cần kết luận **chính xác sản phẩm nào version conflict**, số matched tổng không đủ. Chọn các lời gọi conditional update có kết quả riêng, concurrency giới hạn, hoặc thiết kế operation record/đối soát có bằng chứng.

## 17. Ánh xạ field: Java property không phải lúc nào trùng BSON field

Trong entity:

```java
@Field("price_vnd")
private Long priceVnd;
```

Khi dùng Spring Data query/update theo entity class, mapping context có thể chuyển **property path** thành tên field lưu trữ:

```java
Update update = new Update()
    .set("priceVnd", 120_000L);

mongoTemplate.updateFirst(
    Query.query(Criteria.where("_id").is("P-101")),
    update,
    ProductDocument.class
);
```

Vì đã cung cấp `ProductDocument.class`, Spring Data có cơ sở áp dụng mapping metadata cho property path. Ngược lại, khi dùng **raw MongoDB Java Driver** hoặc API chỉ định collection mà không có entity metadata phù hợp, tên field cần khớp với BSON thực.

### 17.1. Đừng trộn tùy tiện hai tên

Nếu developer viết một update path sai như `"priceVnd"` trong raw `Document` trực tiếp gửi MongoDB nhưng dữ liệu thực dùng `"price_vnd"`, MongoDB có thể tạo **hai field khác nhau**. Truy vấn tiếp theo có thể trả giá cũ do mapper đọc field kia.

Nên:

- Sử dụng tên **Java property** nhất quán khi gọi các API Spring Data có entity mapping.
- Sử dụng tên **BSON thực** khi gọi raw driver/aggregation không đi qua mapping theo cách mong đợi.
- Có integration test kiểm tra document thật để phát hiện field kép/không khớp.

### 17.2. Update ở đường dữ liệu legacy

Khi đổi tên field BSON hoặc di chuyển data model, các update chọn lọc giúp hạn chế tác động không mong muốn nhưng vẫn phải có kế hoạch migration. Không dùng `save` của entity mới để “tự động sửa” mọi document legacy mà không xét field cũ có cần giữ/di trú hay không.

## 18. Null, missing và dữ liệu không được mapper biết

Đây là nhóm rủi ro thường gặp khi dùng DTO:

```text
MongoDB:
{
  _id: "P-101",
  name: "Áo xanh",
  description: "Cotton",
  promotion: { campaignId: "SUMMER" }
}

DTO PATCH:
{ "name": "Áo navy" }
```

Nếu service tạo một entity mới chỉ có `id` và `name` rồi `save`, các field `description`, `promotion` không có trong entity object. Tùy schema, converter, version và đường ghi, những field không có trong representation **có thể bị xóa hoặc không còn bảo toàn theo hợp đồng**.

**Không viết:**

```java
ProductDocument p = new ProductDocument();
p.setId(request.id());
p.setName(request.name());

repository.save(p); // Không phải PATCH.
```

**Nên biểu diễn ý định rõ:**

```java
mongoTemplate.updateFirst(
    Query.query(
        Criteria.where("_id").is(request.id())
    ),
    new Update().set("name", request.name()),
    ProductDocument.class
);
```

### 18.1. Nếu cần thay thế toàn bộ tài liệu thì sao?

Thay thế toàn bộ cũng có thể là hợp đồng hợp lệ, ví dụ một API PUT nhận **toàn bộ representation** và muốn bỏ các field không còn được phép tồn tại. Khi đó phải:

- Validate payload đủ field bắt buộc.
- Kiểm soát version/ETag và concurrency.
- Quy định null/missing/unmapped fields.
- Quy định audit fields, metadata và trường do hệ thống quản lý.
- Tránh để client thay `_id` hoặc version tùy ý.

Không có quy tắc “luôn dùng partial update”; lựa chọn là **sửa từng field theo PATCH hay thay thế state theo PUT**.

### 18.2. Converter null là một phần contract

Spring Data MongoDB có cơ chế converter/annotation/configuration và các phiên bản có thể xử lý Java null khác nhau. Việc lưu `null` có thể tạo BSON Null hoặc bỏ field theo cách serializer áp dụng.

Vì vậy bài học yêu cầu **test trên document thật**: một property Java null được lưu ra sao trong entity cụ thể? `save` có làm biến mất field không? `$set(null)` và `$unset` khác nhau như mong đợi không?

## 19. Một API POST/PUT/PATCH rõ ý nghĩa

REST có thể diễn đạt:

| Endpoint minh họa | Ý định | Hướng ghi |
| --- | --- | --- |
| `POST /products` | Tạo sản phẩm mới | `insert`, unique ID |
| `PUT /products/{id}` | Thay thế trạng thái đã được định nghĩa | `save`/replace có version, validate đủ representation |
| `PATCH /products/{id}` | Thay đổi một tập field | `updateFirst`/`findAndModify` với `$set/$unset` |
| `POST /products/{id}/reserve` | Thực hiện một nghiệp vụ điều kiện | Atomic update có filter + operation ID |
| `POST /imports` | Nhập nhiều sản phẩm độc lập | Bulk/queue có batch ID và kết quả từng phần |

Không bắt buộc mọi hệ dùng mapping HTTP này, nhưng cách chọn nên **nhất quán và được công bố**. PUT với replace nếu target không tồn tại có thể được API cho phép tạo mới hoặc phải trả 404; đó là hợp đồng HTTP/business, không chỉ quyết định mặc định của `save`.

### 19.1. ETag và `If-Match`

Ví dụ server trả:

```http
HTTP/1.1 200 OK
ETag: "product-P-101-v7"
Content-Type: application/json

{"id":"P-101","name":"Áo xanh","version":7}
```

Client gửi:

```http
PATCH /products/P-101
If-Match: "product-P-101-v7"
Content-Type: application/json

{"name":"Áo navy"}
```

Controller kiểm tra/parse ETag, ánh xạ vào `expectedVersion=7` rồi adapter dùng **query CAS**. Nếu điều kiện không còn khớp, `412 Precondition Failed` phù hợp với HTTP precondition; một API nhận version dưới dạng command nhưng không dùng precondition HTTP có thể trả `409 Conflict`.

Chỉ kiểm tra version bằng một lần `findById` trong controller rồi gọi `updateFirst` không điều kiện **vẫn có race**.

## 20. Transaction: khi một thay đổi cần nhiều document

Ví dụ đặt trước hàng:

1. Trừ stock trong tài liệu sản phẩm nếu còn hàng.
2. Tạo reservation với `reservationId` duy nhất.
3. Ghi outbox event để cập nhật Redis cache hoặc Neo4j projection.

Nếu yêu cầu các thay đổi MongoDB phải cùng commit, có thể dùng `@Transactional` với **MongoTransactionManager** được cấu hình, trên deployment MongoDB hỗ trợ transactions.

```java
@Service
public class ReservationService {

    private final MongoTemplate template;
    private final ReservationRepository reservations;

    public ReservationService(
        MongoTemplate template,
        ReservationRepository reservations
    ) {
        this.template = template;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(String productId, String reservationId) {
        Query query = Query.query(
            Criteria.where("_id").is(productId)
                .and("stock").gt(0)
        );

        UpdateResult stockUpdate = template.updateFirst(
            query,
            new Update().inc("stock", -1),
            ProductDocument.class
        );

        if (stockUpdate.getMatchedCount() != 1L) {
            throw new InsufficientStockException();
        }

        reservations.insert(
            new ReservationDocument(reservationId, productId)
        );

        // Outbox event có thể được insert trong cùng transaction
        // khi collection/transaction đáp ứng yêu cầu.
    }
}
```

`ReservationDocument`, `InsufficientStockException` là lớp do dự án định nghĩa. Đoạn mã minh họa business transaction; cần cấu hình transaction manager, các constructor/import và handle duplicate/reservation idempotency khi triển khai.

### 20.1. Không có transaction chỉ vì gắn annotation

`@Transactional` trong Spring chỉ có tác dụng khi:

- Có transaction manager phù hợp.
- Lời gọi đi qua Spring proxy hoặc cơ chế weaving tương ứng.
- MongoDB topology hỗ trợ transaction.
- Những thao tác được thực hiện với session/transaction do infrastructure gắn đúng.

Một method gọi nội bộ qua `this.reserve(...)` có thể bỏ qua AOP proxy trong cấu hình thường gặp. Đừng suy ra transaction từ annotation nếu chưa kiểm thử trên deployment thật.

### 20.2. Transaction MongoDB không bao Redis/Neo4j/Cassandra

Sau khi MongoDB commit, việc xóa Redis cache, cập nhật Neo4j graph và ghi Cassandra là **những hệ riêng**. Không đặt các external side effect bên trong transaction rồi hy vọng có rollback xuyên driver.

Với mô hình bất đồng bộ, ghi **source + outbox** trong MongoDB transaction, publisher gửi sự kiện, consumer dùng `eventId` và version để idempotent và không ghi lùi projection.

## 21. Audit fields, entity callbacks và bulk writes

Một entity có thể dùng auditing:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;
```

Thông thường cần bật auditing/cấu hình phù hợp, ví dụ `@EnableMongoAuditing` và hạ tầng để lấy auditor/time nếu dự án cần.

Nhưng **không mặc định mọi lệnh `updateFirst`, `bulkOps`, raw driver hay aggregation update đều gọi entity lifecycle callbacks giống repository.save**.

### 21.1. Khi PATCH cần cập nhật `updatedAt`

Có thể ghi timestamp theo cùng thao tác:

```java
Update update = new Update()
    .set("name", newName)
    .set("updatedAt", clock.instant())
    .inc("version", 1L);
```

Đây là một policy minh họa; nếu thời gian server là nguồn chuẩn, có thể xem operator phù hợp để lấy thời gian từ MongoDB thay vì clock Java. **Đừng để hai cơ chế cùng cập nhật một field audit ngoài ý muốn**; chọn một source of truth cho auditing trong mỗi đường ghi.

### 21.2. Event sau save không thay thế outbox bền vững

Một event listener/callback chạy sau `save` không tự đảm bảo đã publish một thông điệp bền vững khi process chết giữa commit MongoDB và gửi broker. Với yêu cầu không mất intent phát sự kiện, dùng transactional outbox hoặc cơ chế có bằng chứng tương đương.

## 22. Các lỗi thường gặp và phân loại tại adapter

| Tình huống | Trạng thái nghiệp vụ gợi ý | Điều không nên làm |
| --- | --- | --- |
| `insert` gặp duplicate `_id` | `ALREADY_EXISTS`/`CONFLICT` | Tự đổi sang `save` để ghi đè |
| `save` version cũ | `VERSION_CONFLICT` | Bắt lỗi rồi save lại toàn state cũ |
| `updateFirst` matched=0 | `NOT_FOUND`/`CONFLICT`/`PRECONDITION_FAILED` | Coi như write exception hạ tầng |
| `updateFirst` matched=1, modified=0 | Đã match điều kiện, có thể no-op | Tự coi là lỗi |
| PATCH JSON không có field | Không thao tác trên field đó | `set(null)` tự động |
| PATCH JSON null | Theo contract: `unset` hoặc explicit null | Đánh đồng với field thiếu |
| `upsert` với version mismatch | Có thể dẫn tới nhánh tạo mới sai | Dùng upsert cho CAS update-existing |
| Mapped field khác BSON name | Có thể ghi nhầm field mới | Trộn raw path và property path |
| Timeout sau gửi write | `UNKNOWN` nếu chưa rõ commit | Khẳng định chưa ghi và retry mù |
| MongoDB validation failure | `REJECTED`/data error | Retry như lỗi mạng |
| Bulk write partial failure | Kết quả từng item/chunk khi có bằng chứng | Nói toàn lô rollback |

### 22.1. `DuplicateKeyException` và `OptimisticLockingFailureException` là khác nhau

Một cái là lỗi **ràng buộc duy nhất** (thường trong insert/upsert). Cái còn lại là lỗi **điều khiển đồng thời** của entity versioned theo cơ chế Spring Data. Hai trường hợp có thể cùng HTTP 409 nhưng khác cách xử lý và message cho người dùng.

### 22.2. Không che mọi exception thành `Optional.empty()`

`Optional.empty()` phù hợp với một **kết quả đọc không tìm thấy**. Nếu query timeout, deserialization lỗi hoặc server không sẵn sàng, trả empty sẽ làm application tin rằng sản phẩm không tồn tại.

Đường ghi cũng vậy: trả `false` cho cả duplicate, conflict và network timeout sẽ khiến người gọi không biết có thể retry hay phải đối soát.

## 23. Timeout, retry và idempotency của các thao tác ghi

Một lần `save`, `insert` hoặc `updateFirst` có thể đã đến server và được áp dụng, nhưng response bị mất. Spring Data/driver có thể ném lỗi timeout; từ phía Java chưa chắc biết commit đã xảy ra hay chưa.

### 23.1. Không retry toàn service method mù

```java
@Retryable(maxAttempts = 3)
public void createProduct(CreateProductCommand command) {
    ProductDocument p = toEntity(command);
    p.setId(UUID.randomUUID().toString());
    productRepository.insert(p);
    emailService.sendCreatedEmail(command);
}
```

Đây là **anti-pattern**: nếu lần đầu insert/email đã hoàn tất rồi timeout ở một bước khác, retry tạo ID khác và gửi thêm email.

Nên có `operationId` ổn định từ ranh giới API, unique ID phù hợp, sổ kết quả/idempotency và outbox nếu có side effect bên ngoài.

### 23.2. Retry của driver không giống retry toàn workflow

MongoDB Driver có cơ chế retryable reads/writes cho các thao tác đủ điều kiện theo deployment/config. Spring Retry, Resilience4j hoặc gateway có thể thêm retry bên ngoài.

Trước khi thêm `@Retryable`, kiểm kê:

- Những thao tác nào driver đã retry?
- Một attempt Spring có phát lại toàn use case không?
- Có tạo lại ID, updatedAt hoặc event ID khác giữa attempts?
- Timeout tổng, backoff và retry budget đã tính đủ chưa?
- Nếu result là `UNKNOWN`, có cách tra cứu operation ID hay không?

### 23.3. `$inc` không idempotent theo intent

Lệnh `Update.inc("stock",-1)` là nguyên tử trên một document, nhưng **chạy hai lần** thường trừ hai đơn vị. Tính nguyên tử của một lệnh và idempotency của việc retry là **hai khái niệm khác nhau**.

Với đặt hàng, một reservation ID ổn định và transaction/operation ledger có thể dùng để ngăn cùng intent trừ stock hai lần.

## 24. Bảo mật: tránh mass assignment và cập nhật sai tenant

Khi dùng Spring Data, việc dễ convert request JSON thành entity có thể khiến developer vô tình cho phép sửa những field không thuộc quyền người gọi.

Các điểm kiểm tra:

1. Không cho client tự sửa `_id`, `version`, `ownerId`, `createdAt`, `isAdmin` hay các field nội bộ nếu không có quyền.
2. **Whitelisted patch fields**; không xây `Update.set(path, value)` từ tên field do người gọi gửi trực tiếp.
3. Đưa `tenantId` vào filter nếu data model có đa tenant.
4. Phân quyền **trước khi ghi** và làm rõ nếu document không tồn tại/không thuộc tenant cần trả 404 hay 403 theo chính sách tránh lộ thông tin.
5. Nếu cập nhật có điều kiện quyền/phạm vi, đẩy điều kiện cần thiết vào **filter nguyên tử** để tránh time-of-check/time-of-use race.
6. Không phản hồi raw MongoDB error message/stack trace chứa dữ liệu nhạy cảm.
7. Giới hạn độ dài chuỗi, kích thước array và giá trị số để tránh document/phép ghi quá lớn.

Ví dụ update trong tenant:

```java
Query query = Query.query(
    Criteria.where("_id").is(productId)
        .and("tenantId").is(tenantId)
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("name", validatedName)
    .inc("version", 1L);
```

Đặt tenant condition trong filter bảo đảm không sửa nhầm document của tenant khác ngay cả khi request song song.

## 25. Hiệu năng và chỉ mục cho update có điều kiện

Một update đẹp về mặt API vẫn có thể chậm nếu query không dùng được index phù hợp.

### 25.1. Các filter thường gặp

| Filter | Index / tác động |
| --- | --- |
| `_id = ?` | Unique `_id` index mặc định giúp nhắm một document |
| `_id = ? AND version = ?` | Thường bắt đầu từ unique ID; kiểm tra plan khi dữ liệu/thực thi phức tạp |
| `tenantId = ? AND sku = ?` | Cần unique/compound index theo identity model |
| `status = PENDING` trên nhiều document | Index phụ thuộc số bản ghi, selectivity và pattern cập nhật |
| `stock > 0` với `_id = ?` | Truy cập theo ID rồi kiểm tra điều kiện trên document |
| Bulk update theo nhiều ID | Cần batch/chunk phù hợp và mapping kết quả khi lỗi |

Không tạo hàng loạt compound indexes chỉ vì filter có nhiều field: index có chi phí ghi, RAM và storage. Dùng query explain/metrics và kế hoạch truy cập thực tế để đánh giá.

### 25.2. Query loại `updateFirst` không có sort

Nếu nhiều document khớp một filter không duy nhất, `updateFirst` cập nhật **một document** theo semantics/server plan; không chọn “document mới nhất” chỉ vì code muốn vậy. Nếu cần chính xác một đối tượng, dùng unique key/điều kiện cụ thể. Nếu cần chọn theo thứ tự, xem xét API `findAndModify` với sort phù hợp và index hỗ trợ.

### 25.3. Không chọn `updateMulti` cho thay đổi phải đúng một entity

`updateMulti`/`updateMany` cập nhật nhiều document, phù hợp với bulk policy có chủ ý. Nếu dùng sai filter, phạm vi ảnh hưởng có thể lớn. Luôn xác định cardinality và quyền truy cập; với thay đổi một sản phẩm, nên dùng ID duy nhất và một thao tác cho một document.

## 26. Kiểm thử: xác minh document thật, không chỉ mock repository

Một unit test gọi `repository.save` và xác minh mock `save` đã được gọi **không chứng minh** rằng MongoDB sẽ giữ các field không liên quan.

Cần integration test trên MongoDB tương thích với version Spring Data đang dùng, có cấu hình mapping, index, validator và transaction gần môi trường thật.

### 26.1. Ma trận test tối thiểu

| Tình huống | Điều cần chứng minh |
| --- | --- |
| `insert` ID mới | Tạo document đúng schema |
| `insert` ID tồn tại | Duplicate, không ghi đè |
| `save` entity không version đã cũ | Nhận diện nguy cơ lost update/field loss |
| `save` entity có `@Version` và version cũ | Conflict theo đường Spring Data đã chọn |
| PATCH chỉ đổi name | Stock/description/metadata không đổi |
| PATCH không có nickname | Giữ nguyên nickname |
| PATCH nickname=null với contract unset | Field không còn tồn tại trong BSON |
| PATCH nickname="X" | Field được set đúng |
| `updateFirst` có filter version đúng | Matched=1; tăng version đúng |
| `updateFirst` version sai | Matched=0; không sửa data |
| `findAndModify` returnNew | Nhận document sau chính update |
| `upsert` target thiếu | Nhánh tạo đủ field bắt buộc |
| `upsert` filter có version sai | Không vô tình tạo tài liệu trùng |
| Nested `set("profile.displayName",...)` | Giữ các sibling fields |
| `addToSet` với tags | Không làm mất tag do request đồng thời |
| `Update.inc` với stock>0 | Không có stock âm theo đường ghi |
| Field mapping `priceVnd/price_vnd` | Không tạo field kép |
| Timeout sau commit | Không retry intent thành nhiều lần |
| `saveAll`/bulk failure | Không giả định all-or-nothing |
| Transaction cấu hình đúng | Rollback cả các thay đổi MongoDB thuộc transaction |
| Nhiều tenant cùng ID/định danh | Không update sai tenant |

### 26.2. JUnit: PATCH giữ các field khác

Ví dụ bộ test có `MongoTemplate mongoTemplate` thật được inject; tên collection và mapping tương thích:

```java
@Test
void partialUpdatePreservesUnrelatedFields() {
    mongoTemplate.insert(
        new Document("_id", "P-TEST")
            .append("name", "Tên cũ")
            .append("stock", 12)
            .append("description", "Cotton"),
        "products"
    );

    mongoTemplate.updateFirst(
        Query.query(Criteria.where("_id").is("P-TEST")),
        new Update().set("name", "Tên mới"),
        "products"
    );

    Document actual = mongoTemplate.getCollection("products")
        .find(new Document("_id", "P-TEST"))
        .first();

    assertNotNull(actual);
    assertEquals("Tên mới", actual.getString("name"));
    assertEquals(12, actual.getInteger("stock"));
    assertEquals("Cotton", actual.getString("description"));
}
```

Đoạn này dùng overload truyền **collection name** để minh họa update raw field ở một collection thử nghiệm, không cần khởi tạo ProductDocument. Trong code dự án, cần cleanup/test isolation để cùng ID không bị ảnh hưởng giữa các lần chạy.

### 26.3. JUnit: hai lần CAS cùng version

```java
@Test
void conditionalUpdateRejectsStaleVersion() {
    mongoTemplate.insert(
        new Document("_id", "P-CAS")
            .append("name", "Gốc")
            .append("version", 7L),
        "products"
    );

    Query expectedSeven = Query.query(
        Criteria.where("_id").is("P-CAS")
            .and("version").is(7L)
    );

    UpdateResult first = mongoTemplate.updateFirst(
        expectedSeven,
        new Update().set("name", "A").inc("version", 1L),
        "products"
    );

    UpdateResult second = mongoTemplate.updateFirst(
        Query.query(
            Criteria.where("_id").is("P-CAS")
                .and("version").is(7L)
        ),
        new Update().set("name", "B").inc("version", 1L),
        "products"
    );

    assertEquals(1L, first.getMatchedCount());
    assertEquals(0L, second.getMatchedCount());
}
```

Test này mô phỏng request thứ hai sử dụng version cũ một cách tuần tự. Để kiểm tra cạnh tranh thực sự, chạy hai client/threads với cùng expectedVersion trên MongoDB thử nghiệm và khẳng định **không thể cả hai cùng match version 7**. Nếu có timeout/failover, phải đối soát thay vì kết luận chỉ từ số exception.

### 26.4. Test với `@Version` và entity thật

Một test bổ sung nên:

1. Insert entity versioned qua repository.
2. Đọc ra **hai bản entity độc lập**, sao cho cả hai có cùng version.
3. Save bản A qua repository và xác nhận version tiến lên theo mapping.
4. Save bản B với version cũ, xác minh optimistic locking failure.
5. Xác minh document cuối không bị B ghi đè.
6. Lặp trên cấu hình write concern acknowledged.
7. Kiểm tra những đường `MongoTemplate.updateFirst` và bulk không bị hiểu lầm là cùng cơ chế.

**Không thay test này bằng test mock `repository.save`**: hành vi version phụ thuộc MongoDB + Spring Data integration.

## 27. Khi nào chọn repository và khi nào chọn template?

| Công việc | `MongoRepository` | `MongoTemplate` |
| --- | --- | --- |
| CRUD entity đơn giản | Rất tiện với `save`, `insert`, `findById` | Có thể làm nhưng thường dài hơn |
| Tạo mới với ID duy nhất | `insert` | `insert` |
| PATCH nhiều field tùy chọn | Cần custom method/adapter khác | `Update` rõ operator và filter |
| CAS update không cần trả document | Custom code | `updateFirst` với expectedVersion |
| CAS và lấy state sau update | Custom code | `findAndModify` |
| Upsert theo điều kiện | Custom repository/adapter | `upsert` |
| Ghi nhiều operations độc lập | `saveAll` có thể tiện nhưng không đáp ứng mọi ngữ nghĩa | `bulkOps` linh hoạt, cần xử lý partial errors |
| Transaction nhiều document | Có thể tham gia transaction khi được cấu hình | Có thể tham gia cùng transaction |
| Truy vấn nâng cao/mapping update | Hạn chế hơn nếu chỉ derived methods | Chủ động query, update, aggregation |

Lựa chọn theo **mức kiểm soát cần có đối với write semantics**. Trong một dự án có thể dùng cả hai: repository cho tạo/đọc CRUD thông thường, template cho update có điều kiện và partial update.

## 28. Bài tập thực hành

### Bài tập A: SAVE làm mất field

Một tài liệu hiện có:

```javascript
{
  _id: "P-1",
  name: "Áo xanh",
  stock: 10,
  promotion: "SUMMER"
}
```

Client gửi PATCH:

```json
{"name":"Áo navy"}
```

Developer tạo `ProductDocument` mới với `id` và `name` rồi gọi `save`.

**Câu hỏi:** điều gì có thể xảy ra với `stock`, `promotion`? Sửa bằng cách nào?

**Gợi ý:** lưu state từ DTO không đầy đủ có thể làm mất hoặc đổi những field không được gửi, tùy mapping và đường ghi. Tạo update chỉ chứa `$set name`; kiểm tra version nếu cần chống ghi đè đồng thời; test BSON sau update.

### Bài tập B: chọn INSERT hay SAVE

Có request tạo mới `P-2`, nhưng ID này đã tồn tại do một request khác.

**Câu hỏi:** dùng `save` có thể gây rủi ro gì? Phương án nào diễn đạt đúng create-only?

**Gợi ý:** dùng `insert` với unique `_id`, xử lý duplicate như conflict hoặc retry intent đã biết; không cho create request ghi đè một sản phẩm đã tồn tại.

### Bài tập C: null và field thiếu

API PATCH quy định không có `nickname` nghĩa là giữ nguyên, JSON null nghĩa là xóa field.

**Yêu cầu:** phân loại ba payload và chọn operator MongoDB.

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":"Lan"}
```

**Gợi ý:** không cập nhật nickname; `$unset`; `$set("nickname","Lan")`. Không map cả hai trường hợp đầu thành `Update.set(null)`.

### Bài tập D: version conflict khi đổi giá

A và B cùng đọc version 4. A cập nhật giá và tăng thành 5; B gửi cập nhật với expectedVersion=4.

**Câu hỏi:** `Query` và `Update` của B cần gì? Kết quả expected?

**Gợi ý:** filter `_id` và `version=4`; update giá và `inc(version,1)`. B match=0; không ghi, trả conflict hoặc kiểm tra thêm NOT_FOUND. Không tự đọc lại version 5 rồi ghi đè giá của A.

### Bài tập E: nested profile

Document chứa:

```javascript
profile: {
  displayName: "A",
  language: "vi",
  theme: "dark"
}
```

**Câu hỏi:** khác nhau giữa `set("profile", Map.of("displayName","B"))` và `set("profile.displayName","B")`?

**Gợi ý:** set cả object có thể loại các sibling `language`, `theme`; dotted path sửa một field trong document lồng.

### Bài tập F: upsert nhầm vào CAS

Application muốn “chỉ sửa tên nếu product P-3 đang version 7”, nhưng dùng `mongoTemplate.upsert(Query(_id=P-3, version=7), Update.set(name,...))`.

**Câu hỏi:** nếu P-3 tồn tại version 8, kết quả/rủi ro là gì?

**Gợi ý:** query không match dù ID tồn tại, nhánh upsert có thể cố tạo mới và gặp duplicate key hoặc không đúng intent. CAS update-existing nên dùng `updateFirst`/`findAndModify` với upsert false và explicit version condition.

### Bài tập G: timeout sau decrement

Một request đặt chỗ trừ stock bằng `$inc(-1)`, server đã commit nhưng ACK mất. Spring Retry chạy toàn method.

**Yêu cầu:** nêu nguy cơ và thiết kế lại.

**Gợi ý:** có thể trừ hai lần. Gắn reservation ID/operation ID cố định, bảo vệ uniqueness/ledger và stock update trong transaction phù hợp, kiểm tra trạng thái của intent sau timeout thay vì gửi lại decrement mù.

## 29. Checklist review PR Spring Data MongoDB

Trước khi merge code ghi MongoDB, hãy kiểm tra:

1. **Ý định là create, replace hay partial update?** Phương thức đã phù hợp?
2. **Có dùng `save` từ DTO PATCH không đầy đủ không?** Có nguy cơ xóa/ghi đè field?
3. **Entity có `@Version` không?** Mọi writer quan trọng có tuân thủ version?
4. **`updateFirst` có filter expectedVersion khi cần không?** Chỉ tăng version chưa phải CAS.
5. **Dùng `insert` cho create-only không?** Unique index và duplicate được xử lý?
6. **Dùng `upsert` có chủ đích không?** Nhánh tạo mới có đủ field và index bảo vệ?
7. **PATCH phân biệt missing/null/value không?** `set(null)` khác `unset`.
8. **Có whitelist field cập nhật và kiểm tra quyền/tenant không?**
9. **Nested field/array update có dùng đúng operator không?** Không ghi đè cả object/list cũ.
10. **Entity field mapping có khớp BSON không?** `@Field`, `@MongoId`, raw driver paths?
11. **Đã xử lý `matchedCount` khác `modifiedCount` chưa?**
12. **Không tự suy per-item outcome từ `saveAll`/bulk summary chứ?**
13. **Đã xem transaction manager/topology và proxy behavior của `@Transactional` chưa?**
14. **Callback/auditing/version có khác nhau giữa repository, template và bulk không?**
15. **Timeout có thể đã commit không?** Operation ID và đối soát đã được thiết kế?
16. **Retry nhiều tầng có gây ghi trùng/ghi lùi không?**
17. **Có migration/schema validation/index phù hợp với writer hiện hành không?**
18. **Integration test đã đọc BSON thật sau save/insert/PATCH chưa?**
19. **Các đường cập nhật có được đo matched/modified/conflict/unknown và latency không?**
20. **Projection Redis/Cassandra/Neo4j có phiên bản/idempotency để không nhận dữ liệu cũ sau update nguồn không?**

## 30. Ghi nhớ

- **`insert` diễn đạt tạo mới:** nếu ID/unique key đã tồn tại, không được lặng lẽ cập nhật.
- **`save` lưu trạng thái entity theo mapping, không phải PATCH tự nhận diện field vừa đổi.** Dùng save cho entity đầy đủ theo hợp đồng và cân nhắc OCC.
- **`updateFirst` với `Update` sửa các field chỉ định**, phù hợp với PATCH, bộ đếm và điều kiện nghiệp vụ trên một document.
- **`findAndModify` có thể cập nhật và trả document sau ghi trong một thao tác**, nhưng no-match vẫn phải phân loại.
- **`upsert` chỉ dùng khi thật sự chấp nhận tạo mới nếu không match**; đừng dùng upsert để che version conflict.
- **`@Version` hữu ích với optimistic locking khi dùng đúng đường Spring Data**, nhưng raw driver và template query không có expectedVersion vẫn có thể bỏ qua yêu cầu CAS.
- **`$set: null` và `$unset` khác nhau;** HTTP PATCH phải giữ thông tin field thiếu, null và giá trị.
- **Dotted path, array operators và atomic increment** thường an toàn hơn đọc toàn bộ object/list cũ rồi save.
- **`saveAll`, bulk và nhiều lời gọi save không mặc nhiên là một transaction.** Khi cần atomicity nhiều document, cấu hình MongoDB transaction phù hợp.
- **Timeout sau gửi không chứng minh ghi chưa commit.** Idempotency/operation ID, bounded retry và reconciliation là phần của write contract.
- **Kiểm thử trên MongoDB thật** các hành vi save/insert/update, field preservation, version conflict, uniqueness, mapping và transaction; không chỉ mock repository.
